# Xây dựng luồng HTTP từ bộ lọc, phân trang và thao tác làm mới

Một màn hình danh sách trong Angular thường có ba nguồn thay đổi: **bộ lọc** (từ khóa, danh mục), **phân trang** (trang hiện hành) và **thao tác làm mới** (người dùng nhấn Tải lại ngay cả khi mọi tham số vẫn như cũ). Cả ba cùng quyết định khi nào ứng dụng phải gửi HTTP GET, nhưng chúng không có cùng ngữ nghĩa:

- Đổi bộ lọc thường phải **quay lại trang 1**.
- Chuyển trang phải **giữ nguyên bộ lọc đã áp dụng**.
- Bấm Làm mới phải **tạo lượt tải mới dù bộ lọc và số trang không đổi**.

Nếu viết mỗi nguồn thay đổi thành một `subscribe()` riêng gọi `http.get()`, rất dễ tạo request trùng, sử dụng nhầm bộ lọc/trang, để kết quả cũ ghi đè kết quả mới, hoặc làm luồng tìm kiếm chết sau lỗi mạng.

Bài thuộc chương **HTTP phản ứng** của module **ANGULAR_REACTIVE_PROGRAMMING**. Ta sẽ thiết kế một pipeline RxJS có **một nơi quyết định yêu cầu HTTP**, một state truy vấn nhất quán và một view-model hiển thị bằng `AsyncPipe`. Cuối bài sẽ đối chiếu cách dùng Angular Signals, `toObservable`, `toSignal` và NgRx, cùng các kiểm thử chuyển trạng thái, hủy yêu cầu và vòng đời subscription.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **trạng thái truy vấn** (filter, page) và **event cần xử lý mỗi lần** (refresh).
2. Biến sự kiện từ `FormControl.valueChanges`, nút chuyển trang và nút Tải lại thành một **luồng action có kiểu**.
3. Dùng `scan` tạo state truy vấn mới theo quy tắc: **filter đổi → page = 1**, **page đổi → giữ filter**, **refresh → giữ params nhưng tải lại**.
4. Dùng `debounceTime` và `distinctUntilChanged` đúng nơi để giảm request nhưng không nuốt thao tác refresh hợp lệ.
5. Dùng `switchMap` để chỉ giữ **kết quả GET mới nhất** và hủy đăng ký request lỗi thời.
6. Biểu diễn `loading/ready/empty/error` rõ ràng, đặt `catchError` để lần lỗi không làm chết các lần tìm kiếm sau.
7. Sử dụng một `AsyncPipe`/view-model và chính sách chia sẻ subscription phù hợp, tránh HTTP lạnh bị subscribe hai lần.
8. Kiểm thử phân trang, reset khi filter đổi, refresh cùng params, debounce, cancellation, lỗi và cleanup khi component bị hủy.

## 1. Tại sao không nên tạo ba subscription HTTP riêng?

Mẫu viết vội thường như sau:

~~~ts
// Chỉ để minh họa anti-pattern:
this.searchControl.valueChanges.subscribe(term => {
  this.loadProducts(term, this.page);
});

this.pageChanges.subscribe(page => {
  this.loadProducts(this.searchControl.value, page);
});

this.refreshClicks.subscribe(() => {
  this.loadProducts(this.searchControl.value, this.page);
});
~~~

Các vấn đề có thể xảy ra:

- Khi bộ lọc đổi, code quên đưa page về 1 và tải một trang không còn hợp lệ.
- Nếu code **đặt page = 1 rồi phát pageChanges**, có thể gửi **hai GET**: một từ filter, một từ page.
- Một GET cũ trả về sau GET mới có thể **ghi đè** danh sách đang hiển thị.
- Nếu một callback HTTP báo lỗi, luồng tổng hợp state/loading khó giữ nhất quán.
- Mỗi subscription cần có vòng đời riêng; nếu thiếu cleanup, việc vào/ra màn hình có thể nhân listener.
- Chuyển các subscription vào service không tự sửa các vấn đề trên: **nguyên nhân nằm ở cách tổ chức luồng**.

Mục tiêu của bài là chuyển từ ba nơi “ra lệnh gọi HTTP” sang **một state machine truy vấn** và **một pipeline HTTP**.

### 1.1. Quy tắc nghiệp vụ cần chốt trước

Giả sử API minh họa:

~~~text
GET /api/products?q=<term>&category=<category>&page=<page>&pageSize=<size>
~~~

API trả JSON:

~~~json
{
  "items": [
    { "id": "p1", "name": "Angular căn bản" }
  ],
  "total": 23
}
~~~

Quy ước:

- `term` là chuỗi đã `trim()`.
- `category` là `all`, `books` hoặc `software`.
- `page` đánh số **từ 1**, không phải 0.
- `pageSize` là **10** sản phẩm/trang.
- `total` là số sản phẩm khớp bộ lọc **trên tất cả các trang**, không chỉ số sản phẩm trong `items`.
- Server chịu trách nhiệm xác thực params, áp dụng lọc và phân trang. Mã TypeScript ở đây giả định response tuân thủ hợp đồng đó.
- GET là truy vấn đọc, chỉ cần kết quả mới nhất. Chính sách này **không tự áp dụng** cho POST thanh toán hay lệnh ghi phải thực hiện mọi lần.

### 1.2. Ba kiểu thay đổi, một kết quả HTTP

| Hành động | Bộ lọc mới | Trang tiếp theo | Có tạo GET? |
| --- | --- | --- | --- |
| Khởi tạo màn hình | Mặc định | 1 | Có, một lượt ban đầu |
| Nhập từ khóa khác sau debounce | Từ khóa mới | **1** | Có |
| Đổi danh mục | Danh mục mới | **1** | Có |
| Chọn trang 3 khi đang ở trang 2 | Giữ nguyên | 3 | Có |
| Chọn lại trang hiện tại | Giữ nguyên | Không đổi | **Không cần** |
| Bấm Làm mới | Giữ nguyên | Giữ nguyên | **Có**, dù params giống |
| Xóa khoảng trắng không làm thay term đã chuẩn hóa | Không đổi | Không đổi | Không cần |
| HTTP cũ chưa xong, một truy vấn mới bắt đầu | Truy vấn mới | Theo action | Hủy subscription GET cũ, tạo GET mới |

Điểm đáng chú ý: **refresh khác state change**. Một bộ lọc không đổi vẫn có thể có nhiều yêu cầu làm mới.

## 2. Nền tảng: cold Observable và quan hệ với subscription

`HttpClient.get()` thường trả về một **cold Observable**. Request được khởi động khi có subscription; hai subscription độc lập vào cùng một cold Observable thường gây **hai HTTP request**.

~~~ts
import { HttpClient } from '@angular/common/http';

const request$ = http.get('/api/products', {
  params: { page: 1 },
});

// Hai subscription: thông thường hai GET.
const sub1 = request$.subscribe();
const sub2 = request$.subscribe();

sub1.unsubscribe();
sub2.unsubscribe();
~~~

Đặt kết quả vào `readonly products$ = http.get(...)` không tự làm nguồn được chia sẻ. Và hai vị trí `products$ | async` trong template có thể tạo hai subscription khác nhau.

Đối với pipeline HTTP trong bài, mục tiêu là:

1. **Chỉ tạo một property view-model Observable ổn định**.
2. **Chỉ dùng một `AsyncPipe` ở phần template cần hiển thị**.
3. Nếu sau này có nhiều consumer thật sự, chia sẻ upstream **có chủ đích** bằng `shareReplay` hoặc chuyển state sang service phù hợp.

### 2.1. `switchMap` hủy subscription, không hoàn tác server

Khi luồng yêu cầu phát truy vấn B, `switchMap` unsubscribe inner Observable của truy vấn A đang hoạt động rồi subscribe inner mới. Với `HttpClient`, unsubscribe thường hủy request phía client và bỏ khả năng response A cập nhật consumer.

**Nhưng** nếu A đã tới backend, server có thể tiếp tục xử lý; cancellation phía client không đồng nghĩa rollback. Với GET tìm kiếm, chính sách “mới nhất thắng” thường hợp lý. Với lệnh ghi, cần hợp đồng khác.

## 3. Tách state và event trước khi nối luồng

Một bộ lọc và trang hiện hành tạo thành **state truy vấn**:

~~~ts
type Category = 'all' | 'books' | 'software';

interface CatalogFilters {
  term: string;
  category: Category;
}

interface CatalogQuery extends CatalogFilters {
  page: number;
  requestVersion: number;
}
~~~

`requestVersion` không phải tham số API; nó là số biểu diễn **lượt yêu cầu** trong state. Nhờ vậy:

- `term/category/page` giống nhau vẫn có thể sinh lượt tải mới khi refresh.
- Chọn lại cùng trang hoặc nhập cùng bộ lọc có thể trả **chính state cũ**, tránh request thừa.
- Có thể ghi log/đối chiếu lượt yêu cầu mà không sửa tham số GET.

### 3.1. Định nghĩa action có kiểu

~~~ts
type CatalogAction =
  | { kind: 'filters'; filters: CatalogFilters }
  | { kind: 'page'; filters: CatalogFilters; page: number }
  | { kind: 'refresh'; filters: CatalogFilters };
~~~

Tại sao `page` và `refresh` cũng mang theo `filters`?

Trong giao diện có `debounceTime`, người dùng có thể **vừa gõ từ khóa mới, vừa bấm chuyển trang hoặc refresh trước khi hết debounce**. Nếu action chỉ mang số trang và pipeline chỉ đọc bộ lọc *đã emit trước đó*, một GET trung gian có thể sử dụng từ khóa cũ.

Ở đây, các action từ nút đều mang **snapshot đồng bộ của FormControl tại thời điểm người dùng thao tác**. Reducer có thể áp dụng bộ lọc mới và đặt lại page trong **một lần chuyển trạng thái nguyên tử**.

### 3.2. Một hàm so sánh bộ lọc

~~~ts
function sameFilters(
  a: CatalogFilters,
  b: CatalogFilters,
): boolean {
  return a.term === b.term &&
    a.category === b.category;
}
~~~

So sánh đúng các trường có ý nghĩa nghiệp vụ. Không dùng so sánh tham chiếu `a === b` nếu mỗi lần chụp snapshot bạn tạo object mới, vì hai object có cùng nội dung vẫn khác identity.

### 3.3. Phân biệt page và requestVersion

Ví dụ đang ở:

~~~ts
{
  term: 'angular',
  category: 'books',
  page: 2,
  requestVersion: 7
}
~~~

Bấm Làm mới:

~~~ts
{
  term: 'angular',
  category: 'books',
  page: 2,
  requestVersion: 8
}
~~~

HTTP GET có cùng params nhưng **được gửi lại**. Ngược lại, bấm nút “Trang 2” khi đã ở trang 2 sẽ giữ nguyên cả state và không tạo request khác.

## 4. Dùng `scan` như một reducer cho state truy vấn

`scan` của RxJS nhận state trước và action mới rồi trả state tiếp theo. Nó phù hợp khi nhiều loại event phải cùng tuân theo một số invariant.

~~~ts
function reduceCatalogQuery(
  current: CatalogQuery,
  action: CatalogAction,
): CatalogQuery {
  const changedFilters = !sameFilters(current, action.filters);

  switch (action.kind) {
    case 'filters': {
      if (!changedFilters) return current;

      return {
        ...action.filters,
        page: 1,
        requestVersion: current.requestVersion + 1,
      };
    }

    case 'page': {
      // Bộ lọc ở FormControl đã đổi nhưng debounce chưa emit:
      // ưu tiên áp dụng bộ lọc mới, reset trang = 1.
      if (changedFilters) {
        return {
          ...action.filters,
          page: 1,
          requestVersion: current.requestVersion + 1,
        };
      }

      if (
        !Number.isInteger(action.page) ||
        action.page < 1 ||
        action.page === current.page
      ) {
        return current;
      }

      return {
        ...current,
        page: action.page,
        requestVersion: current.requestVersion + 1,
      };
    }

    case 'refresh': {
      // Refresh là event nên luôn làm requestVersion thay đổi.
      // Nếu draft filter đã đổi, áp dụng filter và reset trang.
      return {
        ...action.filters,
        page: changedFilters ? 1 : current.page,
        requestVersion: current.requestVersion + 1,
      };
    }
  }
}
~~~

Hàm `reduceCatalogQuery` **thuần**: không HTTP, không `subscribe()`, không gán vào component field và không gọi analytics. Đây là lý do reducer có thể được unit test rất dễ.

### 4.1. Invariant sau mọi action

- `page` luôn là số nguyên từ 1 trở lên đối với dữ liệu do method kiểm soát.
- Filter thay đổi → `page === 1`.
- Không đổi filter và chọn page đang đứng → state giữ tham chiếu cũ.
- Refresh → `requestVersion` tăng, ngay cả khi HTTP params vẫn giống.
- Một action quyết định **một state truy vấn mới**, chứ không phát filter trước rồi page reset sau tạo hai GET.

### 4.2. Vì sao reset trang trong reducer, không gọi hai setter liên tiếp?

Anti-pattern:

~~~ts
filters$.subscribe(filters => {
  currentFilters = filters; // Có thể khiến GET với page cũ.
  page.set(1);              // Lại phát GET với page mới.
});
~~~

Nếu pipeline HTTP dùng `combineLatest` của filter và page, có thể quan sát hai snapshot:

~~~text
{ term: "rxjs", page: 5 }   <-- GET thừa, trang của filter cũ
{ term: "rxjs", page: 1 }   <-- GET đúng
~~~

Khi dùng một reducer, thay filter tạo **trực tiếp**:

~~~text
{ term: "rxjs", page: 1, requestVersion: +1 }
~~~

Sự khác biệt cốt lõi là **chuyển trạng thái nguyên tử** chứ không phải “cố hủy request thật nhanh sau khi đã gửi”.

## 5. Mô hình thời gian: debounce cho filter, không debounce refresh

Mục đích của `debounceTime(300)` là chờ người dùng ngừng gõ trước khi tìm. Nhưng nếu áp debounce trên **toàn bộ luồng action**, các thao tác trang và refresh có thể bị trễ hoặc bị nuốt.

~~~ts
// Không phù hợp nếu muốn refresh phản hồi ngay:
merge(termChanges$, pageClicks$, refreshClicks$).pipe(
  debounceTime(300),
);
~~~

Thay vào đó, đặt debounce **chỉ trên luồng thay đổi từ khóa**:

~~~ts
const termChanges$ = searchControl.valueChanges.pipe(
  debounceTime(300),
);

const categoryChanges$ = categoryControl.valueChanges;
// Danh mục có thể áp dụng ngay.
~~~

Sau đó merge các nguồn thay đổi để tạo `CatalogAction`.

### 5.1. Chụp cả hai control vào một filter snapshot

Nếu nguồn category đổi khi người dùng còn đang gõ từ khóa, ta muốn request dùng **category mới và term mới nhất**. Trong ví dụ chính, cả hai nguồn filter đều được ánh xạ bằng cách đọc **cả hai FormControl** ngay lúc action được xử lý:

~~~ts
const filterChanged$ = merge(
  searchControl.valueChanges.pipe(debounceTime(300)),
  categoryControl.valueChanges,
).pipe(
  map(() => ({
    kind: 'filters' as const,
    filters: {
      term: searchControl.value.trim(),
      category: categoryControl.value,
    },
  })),
  distinctUntilChanged((a, b) =>
    sameFilters(a.filters, b.filters),
  ),
);
~~~

Sự khác biệt với việc chỉ ghép `valueChanges` thành `combineLatest`:

- Luồng từ khóa được debounce; luồng danh mục phát ngay.
- Ở thời điểm danh mục đổi, callback chụp **giá trị hiện tại của cả hai input**.
- Khi lần debounce từ khóa cũ phát tiếp nhưng snapshot vẫn không đổi, `distinctUntilChanged` bỏ qua action trùng.
- Reducer vẫn kiểm tra lại bộ lọc, nên dù một action trùng thoát qua, nó cũng không tạo state truy vấn mới.

Cách này mô tả chính sách UX cụ thể. Nếu ứng dụng đòi **chỉ gửi khi nhấn nút Áp dụng**, thay filter-change tự động bằng command `applyFilters` lấy snapshot, còn draft `FormControl` được giữ độc lập.

### 5.2. `distinctUntilChanged` ở đúng vị trí

Có hai tầng so sánh hữu ích:

1. **Filter snapshot:** so sánh `term/category` để bỏ action filter trùng.
2. **Query state sau `scan`:** vì reducer trả **cùng object** cho no-op, có thể so sánh tham chiếu `a === b` để không đi vào HTTP.

Không dùng `distinctUntilChanged` theo `term/category/page` sau reducer mà **bỏ qua requestVersion**: làm vậy mọi lần refresh với cùng params sẽ bị nuốt.

## 6. Ví dụ Angular hoàn chỉnh: CatalogComponent

Ta triển khai một standalone component, không cần service state riêng để tập trung vào luồng HTTP. Sau này có thể chuyển reducer và HTTP pipeline sang một feature service mà **không đổi hợp đồng hành động**.

### 6.1. Kiểu response và view-model

~~~ts
interface Product {
  readonly id: string;
  readonly name: string;
}

interface CatalogPage {
  readonly items: readonly Product[];
  readonly total: number;
}

type CatalogVm =
  | { kind: 'loading'; query: CatalogQuery }
  | { kind: 'ready'; query: CatalogQuery; data: CatalogPage }
  | { kind: 'empty'; query: CatalogQuery; data: CatalogPage }
  | { kind: 'error'; query: CatalogQuery; message: string };
~~~

Ở đây, `CatalogVm` dùng discriminated union theo `kind` để template phân biệt rõ:

- `loading`: đang chờ HTTP.
- `ready`: request thành công và trang có ít nhất một item.
- `empty`: request thành công nhưng trang không có item.
- `error`: request thất bại; UI có thể thử lại đúng snapshot.
  
Nếu API trả `total=23` nhưng `items=[]` ở một trang vượt giới hạn, trạng thái `empty` có nghĩa **trang đó không có item**, không nhất thiết toàn bộ bộ lọc không có kết quả. Ứng dụng thật nên có quy tắc xử lý page out-of-range, ví dụ quay về trang hợp lệ cuối sau khi server xác nhận tổng.

### 6.2. Component: nguồn event, reducer và một pipeline HTTP

~~~ts
import { AsyncPipe } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  Subject,
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  merge,
  of,
  scan,
  shareReplay,
  startWith,
  switchMap,
} from 'rxjs';

type Category = 'all' | 'books' | 'software';

interface CatalogFilters {
  term: string;
  category: Category;
}

interface CatalogQuery extends CatalogFilters {
  page: number;
  requestVersion: number;
}

type CatalogAction =
  | { kind: 'filters'; filters: CatalogFilters }
  | { kind: 'page'; filters: CatalogFilters; page: number }
  | { kind: 'refresh'; filters: CatalogFilters };

interface Product {
  readonly id: string;
  readonly name: string;
}

interface CatalogPage {
  readonly items: readonly Product[];
  readonly total: number;
}

type CatalogVm =
  | { kind: 'loading'; query: CatalogQuery }
  | { kind: 'ready'; query: CatalogQuery; data: CatalogPage }
  | { kind: 'empty'; query: CatalogQuery; data: CatalogPage }
  | { kind: 'error'; query: CatalogQuery; message: string };

function sameFilters(
  a: CatalogFilters,
  b: CatalogFilters,
): boolean {
  return a.term === b.term && a.category === b.category;
}

function reduceCatalogQuery(
  current: CatalogQuery,
  action: CatalogAction,
): CatalogQuery {
  const filtersChanged = !sameFilters(current, action.filters);

  switch (action.kind) {
    case 'filters':
      return filtersChanged
        ? {
            ...action.filters,
            page: 1,
            requestVersion: current.requestVersion + 1,
          }
        : current;

    case 'page':
      if (filtersChanged) {
        // Có draft mới chưa qua debounce: áp dụng filter trước.
        return {
          ...action.filters,
          page: 1,
          requestVersion: current.requestVersion + 1,
        };
      }

      if (
        !Number.isInteger(action.page) ||
        action.page < 1 ||
        action.page === current.page
      ) {
        return current;
      }

      return {
        ...current,
        page: action.page,
        requestVersion: current.requestVersion + 1,
      };

    case 'refresh':
      return {
        ...action.filters,
        page: filtersChanged ? 1 : current.page,
        requestVersion: current.requestVersion + 1,
      };
  }
}

@Component({
  selector: 'app-catalog',
  standalone: true,
  imports: [AsyncPipe, ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="term">Từ khóa sản phẩm</label>
    <input
      id="term"
      type="search"
      [formControl]="termControl"
    />

    <label for="category">Danh mục</label>
    <select
      id="category"
      [formControl]="categoryControl"
    >
      <option value="all">Tất cả</option>
      <option value="books">Sách</option>
      <option value="software">Phần mềm</option>
    </select>

    <button type="button" (click)="refresh()">
      Làm mới
    </button>

    @if (vm$ | async; as vm) {
      <p>
        Bộ lọc đã áp dụng:
        "{{ vm.query.term }}" / {{ vm.query.category }}
        — Trang {{ vm.query.page }}
      </p>

      @switch (vm.kind) {
        @case ('loading') {
          <p role="status">Đang tải sản phẩm...</p>
        }

        @case ('ready') {
          <p>
            Đang hiển thị {{ vm.data.items.length }}
            trong tổng số {{ vm.data.total }} sản phẩm.
          </p>

          <ul>
            @for (product of vm.data.items; track product.id) {
              <li>{{ product.name }}</li>
            }
          </ul>

          <button
            type="button"
            [disabled]="vm.query.page <= 1"
            (click)="goToPage(vm.query.page - 1)"
          >
            Trang trước
          </button>

          <button
            type="button"
            [disabled]="vm.query.page * pageSize >= vm.data.total"
            (click)="goToPage(vm.query.page + 1)"
          >
            Trang sau
          </button>
        }

        @case ('empty') {
          <p>Trang hiện tại không có sản phẩm.</p>
          @if (vm.query.page > 1) {
            <button
              type="button"
              (click)="goToPage(vm.query.page - 1)"
            >
              Quay lại trang trước
            </button>
          }
        }

        @case ('error') {
          <p role="alert">{{ vm.message }}</p>
          <button type="button" (click)="refresh()">
            Thử lại
          </button>
        }
      }
    }
  `,
})
export class CatalogComponent {
  private readonly http = inject(HttpClient);

  readonly pageSize = 10;

  readonly termControl = new FormControl('', {
    nonNullable: true,
  });

  readonly categoryControl = new FormControl<Category>('all', {
    nonNullable: true,
  });

  private readonly pageSelected = new Subject<number>();
  private readonly refreshClicked = new Subject<void>();

  private readonly initialQuery: CatalogQuery = {
    term: this.termControl.value.trim(),
    category: this.categoryControl.value,
    page: 1,
    requestVersion: 0,
  };

  // Phát một action khi bộ lọc hiệu lực thay đổi.
  private readonly filterChanged$ = merge(
    this.termControl.valueChanges.pipe(debounceTime(300)),
    this.categoryControl.valueChanges,
  ).pipe(
    map(() => ({
      kind: 'filters' as const,
      filters: this.readFilters(),
    })),
    distinctUntilChanged((a, b) =>
      sameFilters(a.filters, b.filters),
    ),
  );

  // Khi chuyển trang/refresh, chụp cả hai control tức thì.
  private readonly actions$ = merge(
    this.filterChanged$,
    this.pageSelected.pipe(
      map(page => ({
        kind: 'page' as const,
        filters: this.readFilters(),
        page,
      })),
    ),
    this.refreshClicked.pipe(
      map(() => ({
        kind: 'refresh' as const,
        filters: this.readFilters(),
      })),
    ),
  );

  readonly vm$ = this.actions$.pipe(
    // Chuyển mọi action thành một trạng thái truy vấn.
    scan(
      (query, action) => reduceCatalogQuery(query, action),
      this.initialQuery,
    ),

    // Một GET khi AsyncPipe đăng ký lần đầu.
    startWith(this.initialQuery),

    // No-op reducer trả cùng object, không cần GET.
    distinctUntilChanged((a, b) => a === b),

    // GET mới nhất thắng; request cũ bị unsubscribe.
    switchMap(query =>
      this.http.get<CatalogPage>('/api/products', {
        params: {
          q: query.term,
          category: query.category,
          page: query.page,
          pageSize: this.pageSize,
        },
      }).pipe(
        map((data): CatalogVm =>
          data.items.length === 0
            ? { kind: 'empty', query, data }
            : { kind: 'ready', query, data },
        ),
        catchError(() => of<CatalogVm>({
          kind: 'error',
          query,
          message: 'Không tải được sản phẩm. Hãy thử lại.',
        })),
        startWith({
          kind: 'loading' as const,
          query,
        }),
      ),
    ),

    // Dùng chung upstream giữa các subscriber đồng thời nếu có.
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  goToPage(page: number): void {
    this.pageSelected.next(page);
  }

  refresh(): void {
    this.refreshClicked.next();
  }

  private readFilters(): CatalogFilters {
    return {
      term: this.termControl.value.trim(),
      category: this.categoryControl.value,
    };
  }
}
~~~

Đây là ví dụ tự chứa về **logic component**; ứng dụng cần cấu hình `provideHttpClient()`. Các kiểu, hàm `sameFilters` và `reduceCatalogQuery` được khai báo ngoài component để có thể kiểm thử trực tiếp.

### 6.3. Tại sao pipeline này chỉ gửi một GET cho mỗi state truy vấn?

**Một luồng state:** tất cả action đi qua một `scan` duy nhất, không có subscription HTTP riêng ở từng nút.

**Khởi tạo:** `startWith(initialQuery)` đặt sau `scan` phát một state ban đầu, tạo GET đầu tiên. Không cần một `Subject` refresh phát ban đầu theo cách có thể trùng với sự kiện khởi tạo control.

**No-op:** reducer trả `current` nếu filter và trang không đổi; `distinctUntilChanged((a,b)=>a===b)` bỏ state đó.

**Refresh:** tạo object state mới với `requestVersion` tăng. Dù `q/category/page` giống nhau, nó vẫn đi qua `switchMap` và phát GET mới.

**Cập nhật filter:** reducer đặt trang 1 cùng lúc thay filter, tránh request trung gian dùng page cũ.

**Gửi HTTP:** chỉ `switchMap` được phép tạo `http.get`. `catchError` nằm trong inner request nên outer action stream vẫn nhận lệnh về sau.

**Hiển thị:** template dùng **một `vm$ | async`** rồi alias `vm` cho mọi chỗ. Đây là một tiêu thụ rõ ràng; `shareReplay` chỉ là lựa chọn mở rộng nếu có nhiều consumer đồng thời, không phải điều kiện bắt buộc để một alias hoạt động.

### 6.4. Khi bấm nút trong lúc vừa gõ mà chưa hết debounce

Giả sử đang hiển thị `term='angular', page=4`; người dùng vừa nhập `rxjs` nhưng còn trong 300 ms debounce và bấm **Trang sau**:

1. `goToPage(5)` phát action kèm snapshot `term='rxjs'`.
2. Reducer phát hiện filter khác state đã áp dụng.
3. Nó **ưu tiên filter mới và reset trang về 1**, thay vì gửi request `angular/page5` hoặc `rxjs/page5`.
4. Khi emission debounce từ khóa đến sau đó, filter đã giống state hiện tại nên không tạo GET thứ hai.

Nếu bấm **Làm mới**, action cũng đọc snapshot hiện tại. Khi filter đã đổi, refresh áp dụng filter và reset page1; khi filter không đổi, refresh giữ trang hiện tại rồi tăng requestVersion.

Đây là chính sách UX có chủ đích. Nếu muốn chuyển trang chỉ hoạt động trên **bộ lọc đã xác nhận** và bỏ qua draft, có thể thay đổi hợp đồng `page`, nhưng phải thể hiện rõ trong UI và test.

### 6.5. Nếu có nhiều field filter?

Có thể mở rộng `CatalogFilters`:

~~~ts
interface CatalogFilters {
  term: string;
  category: Category;
  sort: 'name' | 'newest';
  inStockOnly: boolean;
}
~~~

Khi thêm field, cập nhật **cả `readFilters()` và `sameFilters()`**. Nếu quên so sánh field mới, thay đổi filter đó có thể không tạo GET. Với mô hình lớn, có thể dùng helper normalize/filter equality chuyên dụng và test contract, không dựa vào so sánh identity của object mới.

## 7. Diễn tiến một phiên sử dụng

Giả sử trang trả 10 item/trang, và dữ liệu có đủ kết quả cho các trang được yêu cầu.

| Mốc | Sự kiện | Query sau reducer | HTTP |
| --- | --- | --- | --- |
| T0 | View tạo, `AsyncPipe` subscribe | `term='', category='all', page=1, v0` | GET 1 |
| T1 | Nhập `angular`, chờ debounce | `term='angular', category='all', page=1, v1` | GET 2 |
| T2 | Bấm trang 2 | `term='angular', category='all', page=2, v2` | GET 3 |
| T3 | Đổi category `books` | `term='angular', category='books', page=1, v3` | GET 4 |
| T4 | Bấm Làm mới | Cùng filter/page, `v4` | GET 5 |
| T5 | Bấm lại trang 1 | Không đổi, vẫn `v4` | Không có GET mới |
| T6 | Thêm dấu cách cuối `angular ` | Trim không đổi | Không có GET mới |
| T7 | Đổi term thành `rxjs` | `term='rxjs', category='books', page=1, v5` | GET 6 |

Nếu GET 4 chưa hoàn tất khi T4 xảy ra, `switchMap` hủy subscription GET 4 và tạo GET 5. Nếu GET 4 đã complete, không có inner đang chạy để “hủy”; GET 5 đơn giản là một request mới.

### 7.1. Sơ đồ nguồn sự kiện

~~~mermaid
flowchart TD
  A[termControl.valueChanges] --> B[debounceTime 300ms]
  C[categoryControl.valueChanges] --> D[Filter snapshot]
  B --> D
  D --> E[Action filters]
  F[goToPage] --> G[Action page + snapshot filters]
  H[refresh] --> I[Action refresh + snapshot filters]
  E --> J[merge actions]
  G --> J
  I --> J
  J --> K[scan: QueryState]
  K --> L[distinct no-op + initial query]
  L --> M[switchMap HTTP GET]
  M --> N[loading / ready / empty / error]
  N --> O[shareReplay]
  O --> P[AsyncPipe một lần]
  P --> Q[Angular template]
~~~

Điểm cốt lõi: **không có mũi tên nào từ từng control đi thẳng vào HTTP**. Mọi đường đều qua một state truy vấn thống nhất.

## 8. Tại sao `combineLatest` không phải lúc nào cũng đủ?

`combineLatest` hữu ích khi muốn tổ hợp **những state source độc lập**. Một phiên bản đơn giản:

~~~ts
const filters$ = combineLatest([
  term$,
  category$,
]);

const query$ = combineLatest([
  filters$,
  page$,
]);
~~~

Nó đúng khi mọi source thực sự độc lập và mọi tổ hợp đều hợp lệ. Nhưng với phân trang, **page không còn độc lập**: filter thay đổi kéo theo quy tắc reset page1.

Nếu luồng emit filter mới trước khi luồng page reset, `combineLatest` có thể phát:

~~~text
[filters mới, page cũ]    -> không hợp lệ theo quy tắc nghiệp vụ
[filters mới, page = 1]   -> hợp lệ
~~~

`switchMap` có thể hủy GET trung gian, nhưng **request đã được tạo**. Tốt hơn là thiết kế state để snapshot không hợp lệ **không bao giờ được phát ra**.

### 8.1. Khi nào vẫn dùng `combineLatest`?

- Ghép các source thật sự độc lập và mỗi tổ hợp đều có nghĩa.
- Suy diễn state chỉ đọc, chẳng hạn `canSubmit$` từ `isValid$` và `isSaving$`.
- Tạo bộ lọc hiệu lực rồi dùng reducer cho quan hệ filter/page.
- Khi các source có initial value rõ ràng: `combineLatest` thường chờ **mỗi nguồn phát ít nhất một lần**, nên cần `startWith` cho các nguồn chưa có giá trị.

Cách “dùng ít operator hơn” không quan trọng bằng cách **giữ invariant truy vấn đúng**.

### 8.2. `withLatestFrom` cho nút làm mới

Nếu ứng dụng chỉ tải khi người dùng nhấn nút, `withLatestFrom` có thể phù hợp:

~~~ts
const reload$ = refreshClicks.pipe(
  withLatestFrom(queryState$),
  switchMap(([, query]) => api.load(query)),
);
~~~

Trong ví dụ này, **refresh** là nguồn quyết định thời điểm phát. Nhưng nó **không tự tải khi filter/page đổi**. Ngoài ra, secondary `queryState$` cần đã phát ít nhất một lần trước khi `withLatestFrom` có thể cung cấp snapshot.

Với component đang dùng FormControl, nếu refresh phải dùng **giá trị tức thì vừa được người dùng nhập** ngay cả trước debounce, một handler đọc đồng bộ FormControl hoặc Signal có thể chính xác hơn việc lấy “latest đã emit” từ Observable.

## 9. Loading, error, empty và khả năng thử lại

Một view-model có các trạng thái loại trừ nhau giúp tránh các tổ hợp mâu thuẫn:

~~~ts
type CatalogVm =
  | { kind: 'loading'; query: CatalogQuery }
  | { kind: 'ready'; query: CatalogQuery; data: CatalogPage }
  | { kind: 'empty'; query: CatalogQuery; data: CatalogPage }
  | { kind: 'error'; query: CatalogQuery; message: string };
~~~

### 9.1. Tạo loading cho từng HTTP inner

Trong ví dụ chính:

~~~ts
switchMap(query =>
  http.get<CatalogPage>('/api/products', {
    params: { q: query.term, page: query.page },
  }).pipe(
    map(data => ({ kind: 'ready' as const, query, data })),
    catchError(() => of({
      kind: 'error' as const,
      query,
      message: 'Không tải được dữ liệu',
    })),
    startWith({ kind: 'loading' as const, query }),
  ),
);
~~~

`startWith` nằm **trong inner** nên mỗi lần action tạo request mới, UI nhận loading của **đúng query**. Khi request B thay request A, loading B được phát ngay theo luồng đó; callback `finalize` của A không nên đi sửa một cờ loading dùng chung.

### 9.2. Bắt lỗi ở đâu?

Đúng:

~~~ts
actions$.pipe(
  switchMap(query =>
    api.load(query).pipe(
      catchError(() => of({ kind: 'error' as const })),
    ),
  ),
);
~~~

Ngược lại, nếu `catchError` đặt ở **ngoài `switchMap`** rồi trả một Observable hữu hạn như `of(errorVm)`, toàn luồng đã subscribe `actions$` có thể complete sau lỗi đầu. Khi người dùng bấm Retry, **không còn subscriber nhận action**.

### 9.3. Không biến HTTP error thành mảng rỗng

~~~ts
// Dễ che lỗi mạng:
catchError(() => of({ items: [], total: 0 }))
~~~

Nếu HTTP trả thành công dữ liệu rỗng, đó là **empty**. Nếu HTTP báo `500`, đó là **error**. Hai tình huống cần có thông điệp UX và chính sách retry khác nhau.

### 9.4. Nếu muốn giữ dữ liệu cũ trong lúc refresh?

Ví dụ dùng `startWith(loading)` sẽ thay state ready hiện tại bằng loading, không giữ danh sách cũ trong `CatalogVm`. Nếu yêu cầu là **stale-while-revalidate**, hãy định nghĩa rõ:

~~~ts
type CatalogVm =
  | { kind: 'loading'; query: CatalogQuery; previous?: CatalogPage }
  | { kind: 'ready'; query: CatalogQuery; data: CatalogPage }
  | { kind: 'empty'; query: CatalogQuery; data: CatalogPage }
  | { kind: 'error'; query: CatalogQuery; message: string; previous?: CatalogPage };
~~~

Nhưng không dùng lại dữ liệu cũ của `term='angular'` cho `term='rxjs'` mà không gắn nhãn; đó có thể gây nhầm dữ liệu thuộc bộ lọc khác. Nếu giữ cache theo query, key phải bao gồm filter và page; cân nhắc thời gian hết hạn và phiên người dùng.

Mẫu này chỉ mô tả **thiết kế kiểu**; ví dụ chính cố tình không giữ dữ liệu cũ để đơn giản và nhất quán.

## 10. Chính sách hủy HTTP và sự khác biệt giữa GET và POST

`switchMap` phù hợp cho **GET latest-only**:

~~~text
GET A đang chạy
  |
  +-- người dùng yêu cầu B
        |
        +-- unsubscribe A
        +-- subscribe B
        +-- chỉ dữ liệu B được theo dõi
~~~

Điều này có nghĩa ở phía client, A không còn quyền cập nhật view-model khi B đã trở thành query hiện hành.

### 10.1. Hủy phía client không chắc hủy server

`HttpClient` có thể hủy HTTP request khi subscription bị unsubscribe, nhưng:

- Server có thể đã nhận request.
- Một backend job có thể tiếp tục chạy.
- Nếu request thay đổi dữ liệu, việc hủy subscription không bảo đảm rollback.

Vì vậy, không chuyển tất cả nút bấm qua `switchMap` chỉ vì muốn “không trùng”.

### 10.2. Chọn toán tử theo nghiệp vụ

| Tác vụ | Chính sách | Gợi ý |
| --- | --- | --- |
| GET tìm kiếm, filter/page thay nhanh | Chỉ nhận kết quả mới nhất | `switchMap` |
| Autosave mỗi thay đổi đã được chấp nhận phải gửi theo thứ tự | Xếp hàng | `concatMap`, kèm version/idempotency |
| Submit form trong khi đang xử lý | Bỏ click mới khi bận | `exhaustMap` |
| Upload nhiều tệp độc lập | Song song có giới hạn | `mergeMap(project, concurrency)` |
| Thông báo realtime | Lắng nghe dài hạn, teardown đúng scope | Observable có cleanup/`takeUntilDestroyed` |

### 10.3. `finalize` và cờ loading

`finalize` chạy khi Observable complete, error **hoặc unsubscribe**. Nếu request A bị hủy do B bắt đầu, `finalize` của A cũng chạy.

Không nên viết:

~~~ts
// Có thể tắt loading của B khi A được hủy:
finalize(() => loading.set(false))
~~~

nếu `loading` là một cờ chung không gắn với request ID. Thay vào đó, tạo view-model cho từng `query` ở bên trong `switchMap`, hoặc có token phiên để tránh callback của A sửa state của B.

## 11. Phân trang phía server: total, pageSize và thay đổi dữ liệu

Phân trang không chỉ là tăng `page + 1`. Cần xác định hợp đồng giữa client và API.

### 11.1. Total là tổng của tất cả trang

Nếu `pageSize = 10` và `total = 23`:

| Page | Số item tối đa | Có trang sau? |
| --- | ---: | --- |
| 1 | 10 | Có |
| 2 | 10 | Có |
| 3 | 3 | Không |

Điều kiện nút Trang sau:

~~~ts
const canNext = page * pageSize < total;
~~~

Điều kiện này đúng khi `total` phản ánh bộ lọc hiện hành. Nếu API chỉ trả `items` mà không trả total, có thể dùng `hasNext` từ server, cursor hoặc cách khác; **không suy rằng cứ đủ pageSize là chắc chắn còn trang sau** nếu server không cung cấp hợp đồng.

### 11.2. API có thể dùng đánh số từ 0

Ví dụ dùng page1-based. Nếu API dùng offset hoặc page0-based, phải quy đổi có chủ đích:

~~~ts
const offset = (page - 1) * pageSize;
~~~

Đừng vừa gửi `page=1` cho API 0-based vừa hiển thị Trang 1 như client 1-based: kết quả sẽ bắt đầu từ trang thứ hai trên server.

### 11.3. Filter làm số trang hợp lệ thay đổi

Giả sử đang ở trang 5 khi xem tất cả sản phẩm. Người dùng đổi danh mục chỉ có 8 sản phẩm. Nếu giữ trang 5, kết quả có thể rỗng dù danh mục không rỗng.

Do đó quy tắc **filter đổi → page1** không phải tối ưu phụ; nó là một invariant UX thiết yếu.

Nếu trong lúc đang ở trang 5, server xóa bớt sản phẩm khiến trang 5 không còn hợp lệ, reducer không tự biết vì đây là thay đổi dữ liệu server. Xử lý bằng chính sách API: trả trang được clamp, mã lỗi out-of-range, hoặc response với total rồi điều hướng về trang hợp lệ và tải lại có kiểm soát. Tránh lặp vô hạn do mỗi response rỗng lại reset sai.

### 11.4. Cursor-based pagination

Một số API dùng `cursor` thay vì page number. Khi filter đổi, **cursor phải được reset**, không thể sử dụng cursor của query khác. Có thể thay `page:number` bằng `cursor:string|null` trong reducer và lưu stack cursor nếu cần Trang trước.

Ý tưởng lõi vẫn không đổi: **filter, vị trí phân trang và refresh phải được điều phối như một trạng thái truy vấn nhất quán**.

## 12. Vòng đời subscription: AsyncPipe, shareReplay và service

Trong ví dụ chính, `vm$` là một **Observable ổn định**. Template dùng:

~~~html
@if (vm$ | async; as vm) {
  <p>{{ vm.kind }}</p>
  <!-- Các binding khác đều dùng alias vm -->
}
~~~

Cách này tạo một consumer `AsyncPipe` cho toàn khối hiển thị. `AsyncPipe` tự unsubscribe khi view chứa pipe bị destroy.

### 12.1. Hai AsyncPipe trên cùng nguồn vẫn có thể subscribe hai lần

~~~html
<p>{{ (vm$ | async)?.kind }}</p>
<p>{{ (vm$ | async)?.kind }}</p>
~~~

Hai instance của pipe có thể tạo hai subscription. Với pipeline cold, điều đó có thể dẫn đến hai subscription `actions$` và hai GET. `shareReplay({bufferSize:1,refCount:true})` trong ví dụ cho phép các consumer đồng thời chia sẻ một upstream, nhưng alias vẫn là cách đơn giản và dễ kiểm soát hơn trong một view.

### 12.2. Vì sao đặt shareReplay cuối pipeline?

~~~ts
const vm$ = actions$.pipe(
  scan(...),
  switchMap(...),
  shareReplay({ bufferSize: 1, refCount: true }),
);
~~~

Nếu hai consumer đồng thời subscribe, một `scan`/`switchMap` upstream được chia sẻ. Consumer đến sau có thể thấy VM gần nhất nhờ replay.

`refCount:true` giúp upstream kết thúc khi không còn subscriber, có ích với nguồn `FormControl.valueChanges`/`Subject` vốn không tự complete. Khi view bị destroy và không còn consumer, HTTP pending bị unsubscribe.

Nhưng nếu view được tạo lại, pipeline có thể đăng ký lại từ đầu và phát `initialQuery`, gọi HTTP mới. Đó là hệ quả của **lifetime theo view** trong ví dụ, không phải bug. Nếu cần giữ page/filter qua điều hướng, đưa state vào feature service có scope dài hơn, hoặc persist có chủ đích.

### 12.3. Cache có thể làm dữ liệu cũ

`shareReplay` lưu giá trị đã phát để subscriber mới nhận lại; nó không tự hiểu rằng backend đã thay đổi. Với nguồn HTTP hoàn tất, cache có thể tiếp tục replay dữ liệu cũ, tùy cách cấu trúc pipeline và scope. Cần có **refresh/invalidation policy** thay vì mặc định cache là luôn mới.

### 12.4. Nếu service là root?

Đặt pipeline trong root service và tự subscribe lâu dài có thể làm listener tồn tại xuyên các màn hình. Điều này có thể đúng cho state toàn ứng dụng, nhưng không phải mặc định cho filter tạm của một màn hình.

**Chọn scope ngắn nhất đủ chia sẻ:** component hoặc feature provider nếu đó là danh sách thuộc một route; root nếu state thật sự toàn app và đã có quy tắc logout/cache.

## 13. Kiểm thử reducer thuần trước khi kiểm thử HTTP

Một lợi ích lớn của kiến trúc action → reducer → HTTP là bạn có thể kiểm tra luật filter/page/refresh **không cần Angular TestBed**.

### 13.1. Đổi filter reset page

~~~ts
it('đổi filter luôn quay về trang 1', () => {
  const before: CatalogQuery = {
    term: 'angular',
    category: 'all',
    page: 4,
    requestVersion: 7,
  };

  const after = reduceCatalogQuery(before, {
    kind: 'filters',
    filters: {
      term: 'rxjs',
      category: 'all',
    },
  });

  expect(after).toEqual({
    term: 'rxjs',
    category: 'all',
    page: 1,
    requestVersion: 8,
  });
});
~~~

### 13.2. Refresh cùng params vẫn tăng version

~~~ts
it('refresh cùng filter và page vẫn tạo lượt mới', () => {
  const before: CatalogQuery = {
    term: 'rxjs',
    category: 'books',
    page: 2,
    requestVersion: 3,
  };

  const after = reduceCatalogQuery(before, {
    kind: 'refresh',
    filters: { term: 'rxjs', category: 'books' },
  });

  expect(after).toEqual({
    term: 'rxjs',
    category: 'books',
    page: 2,
    requestVersion: 4,
  });

  expect(after).not.toBe(before);
});
~~~

### 13.3. Chuyển tới page hiện tại là no-op

~~~ts
it('chọn lại trang hiện tại không tạo state mới', () => {
  const before: CatalogQuery = {
    term: '',
    category: 'all',
    page: 2,
    requestVersion: 1,
  };

  const after = reduceCatalogQuery(before, {
    kind: 'page',
    filters: { term: '', category: 'all' },
    page: 2,
  });

  expect(after).toBe(before);
});
~~~

`toBe(before)` chứng minh reducer trả **cùng object reference**, nên `distinctUntilChanged((a,b)=>a===b)` có thể bỏ lượt phát no-op.

### 13.4. Page action mang filter draft mới

~~~ts
it('filter chưa qua debounce được áp dụng trước page', () => {
  const before: CatalogQuery = {
    term: 'angular',
    category: 'books',
    page: 4,
    requestVersion: 10,
  };

  const after = reduceCatalogQuery(before, {
    kind: 'page',
    page: 5,
    filters: { term: 'rxjs', category: 'books' },
  });

  expect(after.page).toBe(1);
  expect(after.term).toBe('rxjs');
  expect(after.requestVersion).toBe(11);
});
~~~

Đây là một test cho **hợp đồng UX** đã chọn: thay filter đang chờ debounce ưu tiên reset về trang đầu, không phát request dùng filter mới với page cũ.

## 14. Test Angular HTTP: initial request chỉ có một

`HttpTestingController` giúp kiểm tra request thật được tạo bởi `HttpClient`. Test nên cung cấp `provideHttpClient()` trước `provideHttpClientTesting()`.

~~~ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

it('initial render chỉ tạo một GET', () => {
  TestBed.configureTestingModule({
    imports: [CatalogComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(CatalogComponent);
  const http = TestBed.inject(HttpTestingController);

  // AsyncPipe subscribe vm$, startWith phát initialQuery.
  fixture.detectChanges();

  const request = http.expectOne(req =>
    req.url === '/api/products' &&
    req.method === 'GET' &&
    req.params.get('q') === '' &&
    req.params.get('category') === 'all' &&
    req.params.get('page') === '1' &&
    req.params.get('pageSize') === '10',
  );

  request.flush({
    items: [{ id: 'p1', name: 'Sách Angular' }],
    total: 1,
  });

  fixture.detectChanges();

  expect(fixture.nativeElement.textContent)
    .toContain('Sách Angular');

  http.verify();
  fixture.destroy();
});
~~~

`http.expectOne(predicate)` xác nhận **đúng một request** phù hợp điều kiện. Nếu hai AsyncPipe/truy vấn khởi tạo tạo hai GET trùng, test sẽ báo lỗi.

### 14.1. Phân biệt URL với URL bao gồm params

Để kiểm tra không có request nào vào endpoint, nên dùng predicate:

~~~ts
http.expectNone(req => req.url === '/api/products');
~~~

Dùng string matcher `'/api/products'` có thể không khớp `urlWithParams` chứa query string. Predicate theo `req.url` giúp assertion phản ánh đúng **endpoint bất kể query params**.

## 15. Test debounce và reset page sau khi filter đổi

Với `debounceTime(300)`, dùng thời gian ảo của `fakeAsync`/`tick` trong môi trường Angular test phù hợp:

~~~ts
import { fakeAsync, tick } from '@angular/core/testing';

it('chỉ tải term sau debounce', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [CatalogComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(CatalogComponent);
  const component = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);

  fixture.detectChanges();

  const first = http.expectOne(req =>
    req.url === '/api/products' &&
    req.params.get('page') === '1',
  );

  first.flush({ items: [], total: 0 });
  fixture.detectChanges();

  component.termControl.setValue('a');
  tick(100);

  component.termControl.setValue('ang');

  tick(299);
  http.expectNone(req => req.url === '/api/products');

  tick(1);

  const request = http.expectOne(req =>
    req.url === '/api/products' &&
    req.params.get('q') === 'ang' &&
    req.params.get('page') === '1',
  );

  request.flush({ items: [], total: 0 });

  http.verify();
  fixture.destroy();
}));
~~~

Bài test chứng minh hai lần gõ trong khoảng debounce chỉ tạo request cho term cuối. **Không** tạo request cho từng ký tự trung gian.

### 15.1. Test đổi bộ lọc sau khi đã ở trang 3

Một kịch bản riêng:

1. Tải initial page1 và flush response có `total=50`.
2. Gọi `goToPage(3)`, kiểm tra GET page3 rồi flush.
3. Đổi `categoryControl` sang `books`.
4. Kiểm tra GET mới dùng `category=books`, **page=1**.
5. Đảm bảo **không** có GET `category=books&page=3`.

~~~ts
component.goToPage(3);

const page3 = http.expectOne(req =>
  req.params.get('page') === '3',
);

page3.flush({ items: [], total: 50 });

component.categoryControl.setValue('books');

const resetPage = http.expectOne(req =>
  req.params.get('category') === 'books' &&
  req.params.get('page') === '1',
);

resetPage.flush({ items: [], total: 4 });
~~~

Đây là **đoạn trong một test đầy đủ** với `component` và `http` đã khởi tạo, không phải bài test độc lập có thể copy vào bất kỳ file nào. Test này đặc biệt quan trọng vì lọc và phân trang là **state phụ thuộc lẫn nhau**.

## 16. Test refresh khi params không đổi

Lỗi thường gặp là đặt `distinctUntilChanged` trên toàn bộ bộ ba filter/page rồi làm nút Tải lại không hoạt động.

Test:

~~~ts
it('refresh cùng query vẫn gửi HTTP mới', () => {
  TestBed.configureTestingModule({
    imports: [CatalogComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(CatalogComponent);
  const component = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);

  fixture.detectChanges();

  const first = http.expectOne(req =>
    req.url === '/api/products' &&
    req.params.get('page') === '1',
  );

  first.flush({
    items: [{ id: 'p1', name: 'Sản phẩm cũ' }],
    total: 1,
  });

  component.refresh();

  const second = http.expectOne(req =>
    req.url === '/api/products' &&
    req.params.get('page') === '1' &&
    req.params.get('q') === '',
  );

  second.flush({
    items: [{ id: 'p2', name: 'Sản phẩm mới' }],
    total: 1,
  });

  fixture.detectChanges();

  expect(fixture.nativeElement.textContent)
    .toContain('Sản phẩm mới');

  http.verify();
  fixture.destroy();
});
~~~

Điều cần chứng minh không phải số `requestVersion` cụ thể hiện trên UI, mà là **hai request tách biệt** cho hai lần tải cùng params.

### 16.1. Refresh khi draft vừa được sửa

Trong ví dụ chính, `refresh()` chụp filter trực tiếp từ FormControl. Nếu term đang chờ debounce, refresh lập tức áp dụng term hiện tại và reset page nếu cần.

Một test bổ sung:

~~~ts
component.termControl.setValue('rxjs');
component.refresh();

// Không cần chờ 300 ms cho action refresh.
const request = http.expectOne(req =>
  req.url === '/api/products' &&
  req.params.get('q') === 'rxjs' &&
  req.params.get('page') === '1',
);
~~~

Sau đó trong test dùng `fakeAsync`, cho đồng hồ đi qua 300 ms rồi xác nhận không có request trùng từ emission filter đã được áp dụng. Đây là cách bắt lỗi “refresh dùng query cũ rồi debounce tạo GET thứ hai”.

## 17. Test `switchMap` hủy request A khi B đến

Một request cũ phải bị hủy **khi request mới thực sự bắt đầu**, không chỉ bị bỏ kết quả lúc render.

~~~ts
it('hủy GET cũ khi query mới hiệu lực', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [CatalogComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(CatalogComponent);
  const component = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);

  fixture.detectChanges();

  const initial = http.expectOne(req =>
    req.url === '/api/products' &&
    req.params.get('q') === '',
  );

  initial.flush({ items: [], total: 0 });

  component.termControl.setValue('angular');
  tick(300);

  const requestA = http.expectOne(req =>
    req.url === '/api/products' &&
    req.params.get('q') === 'angular',
  );

  // Giữ A pending, phát query B.
  component.termControl.setValue('rxjs');
  tick(300);

  expect(requestA.cancelled).toBe(true);

  const requestB = http.expectOne(req =>
    req.url === '/api/products' &&
    req.params.get('q') === 'rxjs',
  );

  requestB.flush({
    items: [{ id: 'r1', name: 'Học RxJS' }],
    total: 1,
  });

  fixture.detectChanges();

  expect(fixture.nativeElement.textContent)
    .toContain('Học RxJS');

  http.verify({ ignoreCancelled: true });
  fixture.destroy();
}));
~~~

`requestA.cancelled === true` chứng minh HTTP subscription phía Angular đã bị unsubscribe. Nó không chứng minh server production chưa nhận A. Và vì request A đã bị cancel, không nên cố `flush` response A sau đó như thể HTTP chưa hủy.

### 17.1. Trong thời gian debounce, request A có thể hoàn tất

`switchMap` chỉ hủy A **khi query B đã được phát vào switchMap**. Nếu B đang chờ `debounceTime(300)`, A vẫn có thể hoàn tất và tạm thời hiển thị kết quả của query đang áp dụng trước đó. Đây không phải race “A ghi đè B sau khi B đã bắt đầu”, vì B chưa được phát đến pipeline.

Nếu UX yêu cầu ẩn ngay kết quả A kể từ lúc người dùng **bắt đầu gõ B**, có thể hiển thị trạng thái “bộ lọc đang chỉnh sửa” theo draft, hoặc tạo event cancel tức thời riêng. **Debounce giảm request** và **cancel tại thời điểm input đổi** là hai chính sách khác nhau, không được mặc định là một.

## 18. Test lỗi rồi làm mới: luồng vẫn sống

HTTP thất bại phải tạo error state, nhưng không làm mất khả năng refresh:

~~~ts
it('lỗi một GET không chấm dứt luồng actions', () => {
  TestBed.configureTestingModule({
    imports: [CatalogComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(CatalogComponent);
  const component = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);

  fixture.detectChanges();

  const failed = http.expectOne(req =>
    req.url === '/api/products',
  );

  failed.flush('Server error', {
    status: 503,
    statusText: 'Service Unavailable',
  });

  fixture.detectChanges();

  expect(fixture.nativeElement.textContent)
    .toContain('Không tải được sản phẩm');

  component.refresh();

  const retried = http.expectOne(req =>
    req.url === '/api/products' &&
    req.params.get('page') === '1',
  );

  retried.flush({
    items: [{ id: 'ok', name: 'Thành công' }],
    total: 1,
  });

  fixture.detectChanges();

  expect(fixture.nativeElement.textContent)
    .toContain('Thành công');

  http.verify();
  fixture.destroy();
});
~~~

Kịch bản **error → refresh → ready** bắt được lỗi phổ biến: đặt `catchError` sai cấp khiến outer action stream complete sau thất bại đầu tiên.

### 18.1. Không đánh đồng `retry` tự động với nút Thử lại

`retry({ count: 2 })` có thể tự thực hiện thêm HTTP request cho **một lượt load**. Nút Thử lại là một **command mới** sau khi người dùng quyết định. Khi kết hợp cả hai, cần giới hạn số lần retry, phân loại lỗi (network, 429, 401, validation) và xác định khi nào loading/error được hiển thị.

Không retry vô điều kiện lệnh ghi không idempotent: nếu response lỗi nhưng server đã xử lý, retry có thể gây hành động trùng.

## 19. Test lifecycle khi view bị hủy

Ở ví dụ chính, `AsyncPipe` quản lý subscription vào `vm$` theo view. Với `shareReplay({ bufferSize: 1, refCount: true })`, khi không còn consumer, upstream có thể được unsubscribe.

~~~ts
it('destroy view hủy HTTP đang pending', () => {
  TestBed.configureTestingModule({
    imports: [CatalogComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(CatalogComponent);
  const http = TestBed.inject(HttpTestingController);

  fixture.detectChanges();

  const pending = http.expectOne(req =>
    req.url === '/api/products',
  );

  fixture.destroy();

  expect(pending.cancelled).toBe(true);

  http.verify({ ignoreCancelled: true });
});
~~~

Test này chứng minh **subscription HTTP do view hiện tại sở hữu** bị hủy khi view destroy. Nếu pipeline được chuyển sang **root service** đã tự subscribe, việc destroy component có thể chỉ dọn consumer mà không dừng upstream. Do đó test teardown phải dựa vào **DI/subscription owner thực tế**.

### 19.1. `shareReplay(refCount: false)` có thể làm thay đổi hủy upstream

~~~ts
const shared$ = http.get('/api/products').pipe(
  shareReplay({
    bufferSize: 1,
    refCount: false,
  }),
);
~~~

Một subscriber downstream unsubscribe không luôn khiến upstream HTTP dừng ngay, vì shareReplay vẫn có thể giữ subscription nguồn cho tới khi nguồn hoàn tất. Điều này có thể đúng cho cache muốn tải tới cùng, nhưng sai nếu màn hình yêu cầu “rời trang thì hủy GET pending”.

Trong pipeline chính, `refCount:true` phản ánh mục tiêu **không có consumer thì không duy trì subscription upstream** khi còn hoạt động.

## 20. Đối chiếu với Angular Signals và `rxResource`

Một component hiện đại có thể lưu bộ lọc và page dưới dạng Signals:

~~~ts
import { computed, signal } from '@angular/core';

const filters = signal<CatalogFilters>({
  term: '',
  category: 'all',
});

const page = signal(1);

const effectiveQuery = computed(() => ({
  ...filters(),
  page: page(),
}));
~~~

Đây là **state hiện tại**. Nếu đổi filter cần reset page, vẫn phải thiết kế một command **nguyên tử theo nghiệp vụ**:

~~~ts
function applyFilters(next: CatalogFilters): void {
  filters.set(next);
  page.set(1);
}
~~~

Với hai Signal riêng, một consumer bất đồng bộ không nên giả định có thể nhận mọi trạng thái trung gian thành request riêng; Angular có cơ chế stabilization. Đối với việc cần bảo đảm một snapshot thống nhất mà không phụ thuộc scheduling, có thể **gom thành một Signal**:

~~~ts
const query = signal<CatalogQuery>({
  term: '',
  category: 'all',
  page: 1,
  requestVersion: 0,
});

function applyFilters(next: CatalogFilters): void {
  query.update(current =>
    reduceCatalogQuery(current, {
      kind: 'filters',
      filters: next,
    }),
  );
}
~~~

### 20.1. Dùng `toObservable` và `switchMap`

Có thể chuyển query Signal sang RxJS:

~~~ts
import { toObservable, toSignal } from '@angular/core/rxjs-interop';

const state = toSignal(
  toObservable(query).pipe(
    switchMap(current =>
      http.get<CatalogPage>('/api/products', {
        params: {
          q: current.term,
          category: current.category,
          page: current.page,
        },
      }),
    ),
  ),
  { initialValue: null as CatalogPage | null },
);
~~~

Mẫu này minh họa chuyển đổi, chưa có đầy đủ loading/error như ví dụ chính. `toObservable` sử dụng effect, nên nhiều `signal.set` liên tiếp có thể được gom theo trạng thái ổn định. Nếu phải xử lý **mỗi event refresh cùng tham số**, dùng event stream riêng hoặc cập nhật một version rõ và hiểu chính sách timing.

`toSignal` subscribe ngay khi được tạo trong injection context, thường dọn theo `DestroyRef`. Nó khác `AsyncPipe` (subscribe theo view) về thời điểm bắt đầu và owner.

### 20.2. Dùng `rxResource` khi bài toán thật sự là tải dữ liệu theo params

~~~ts
import { rxResource } from '@angular/core/rxjs-interop';

const products = rxResource({
  params: () => ({
    term: query().term,
    category: query().category,
    page: query().page,
  }),
  stream: ({ params }) =>
    http.get<CatalogPage>('/api/products', {
      params: {
        q: params.term,
        category: params.category,
        page: params.page,
      },
    }),
});
~~~

`rxResource` cung cấp mô hình tham số phản ứng và resource status/value/error/reload. **API `rxResource` và cấu hình có thể khác theo phiên bản Angular**, cần đối chiếu version dự án. Khi nguồn tham số đổi và lượt tải mới được tạo, resource có thể unsubscribe nguồn cũ, phù hợp GET latest-only.

Nhưng `rxResource` cũng không thay thế hợp đồng action: **filter đổi reset page**, **refresh cùng params cần tải lại**, **command ghi không thể bị bỏ tùy tiện**. Quy tắc này phải được đặt ở tầng state/command, cho dù cách tiêu thụ HTTP là RxJS thuần hay resource.

## 21. Liên hệ NgRx: reducer cho query, Effect cho HTTP

Khi filter/page/refresh là state và event xuyên nhiều component, NgRx giúp tách:

- **Actions:** `filtersChanged`, `pageChanged`, `refreshRequested`.
- **Reducer:** tạo `QueryState` theo cùng invariant như `reduceCatalogQuery`.
- **Selector:** đọc query/filter/page và dữ liệu hiện tại.
- **Effect:** thực hiện HTTP theo chính sách concurrency.
- **Component:** dispatch actions, đọc selectors/Signals, không tự tạo nhiều HTTP subscriptions.

### 21.1. Một nét phác thảo Effect

~~~ts
import { createEffect, ofType, Actions } from '@ngrx/effects';
import { map, switchMap, catchError, of } from 'rxjs';

// Trong class Effects đã inject actions$ và api:
readonly load$ = createEffect(() =>
  this.actions$.pipe(
    ofType(
      CatalogActions.queryChanged,
      CatalogActions.refreshRequested,
    ),
    switchMap(({ query }) =>
      this.api.list(query).pipe(
        map(page =>
          CatalogActions.loadSucceeded({ query, page }),
        ),
        catchError(() => of(
          CatalogActions.loadFailed({ query }),
        )),
      ),
    ),
  ),
);
~~~

Đây là mã **minh họa cấu trúc**, không phải đoạn standalone có thể biên dịch nếu thiếu định nghĩa actions, API và class Effects. Trong kiến trúc thật, có thể reducer cập nhật query và effect đọc selector bằng cơ chế latest-state phù hợp (ví dụ `concatLatestFrom` trong NgRx); cần đảm bảo snapshot query đi kèm action/selector nhất quán.

**Điểm cần giữ:** nếu reducer phát riêng `filtersChanged` và `pageReset` khiến Effect tải từ cả hai actions, vẫn có thể tạo GET trung gian. Hãy định nghĩa action/transition để reducer tạo **một query state hợp lệ**, rồi Effect theo dõi đúng loại sự kiện yêu cầu tải.

### 21.2. Đừng biến hai command refresh thành một state set trùng

NgRx action là **event**. Hai `refreshRequested` liên tiếp là hai action; tuy nhiên một Effect có thể chọn bỏ, xếp hàng hoặc hủy tác vụ theo operator và nghiệp vụ. Nếu chỉ ghi `refreshSignal.set(true)` hai lần mà không đổi giá trị, không thể coi đó là hai action tương đương.

## 22. Các lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| Đổi bộ lọc khi đang ở trang 5 thì không có kết quả | Quên reset page | Reducer filter action đặt page1 |
| Một lần đổi filter gửi hai GET | Filter phát trước rồi page reset phát sau | Tạo một snapshot query nguyên tử |
| Tới trang mới nhưng dùng bộ lọc cũ | Action page đọc latest Observable đã debounce, chưa phát draft mới | Chụp FormControl/Signal đồng bộ lúc click hoặc xác định chính sách applied filter |
| Bấm refresh không gửi GET | So sánh chỉ filter/page và loại emission trùng | Model refresh như event/`requestVersion` |
| Gõ một chuỗi tạo quá nhiều GET | Không debounce term | `debounceTime` riêng luồng gõ |
| Bấm refresh bị trì hoãn 300 ms | Debounce đặt sau merge mọi action | Chỉ debounce text changes |
| Response cũ ghi đè response mới | Subscribe HTTP độc lập hoặc dùng `mergeMap` không có guard | `switchMap` cho GET latest-only |
| Sau HTTP 503 không thể retry | `catchError` sai cấp làm complete outer | Catch lỗi trong inner |
| UI hiện “không có sản phẩm” khi server lỗi | `catchError(() => of([]))` | State error riêng |
| Loading của B bị tắt khi A bị hủy | `finalize` của A sửa cờ chung | Loading gắn với query/request |
| Hai GET giống nhau khi render | Hai `AsyncPipe` hoặc hai subscriptions vào cold Observable | Một alias và/hoặc `shareReplay` có chủ đích |
| Rời màn hình vẫn giữ listener | Pipeline được subscribe bởi owner dài hơn view | Chọn scope đúng, `AsyncPipe`/`takeUntilDestroyed` |
| Cache giữ dữ liệu cũ | `shareReplay` không có invalidation | Refresh/cache policy theo query/người dùng |
| HTTP GET nhận page 0 khi API đòi page 1 | Khác quy ước phân trang | Chuẩn hóa page/cursor tại biên API |
| Query mới có page vượt tổng trang | Không xử lý thay đổi số lượng kết quả | Reset khi filter đổi; clamp/recover khi total thay đổi |
| Test không phát hiện request trùng | Chỉ assert DOM cuối | `HttpTestingController.expectOne` và `expectNone` predicate |
| Cứ unsubscribe là server hoàn tác | Nhầm client cancellation với rollback | Chọn operator theo nghiệp vụ và idempotency server |

## 23. Checklist trước khi hoàn thành màn hình HTTP phản ứng

1. **Nguồn dữ liệu là state hay event?** Filter/page là state; refresh là event cần xử lý mỗi lần.
2. **Initial request đến từ đâu?** Có đúng một trigger ban đầu, không duplicate `startWith`/`combineLatest`?
3. **Bộ lọc được chuẩn hóa thế nào?** Trim/case/category có so sánh theo ngữ nghĩa không?
4. **Filter đổi có reset trang cùng một transition không?** Không phát snapshot trung gian sai.
5. **Page action có nhận đúng filter hiện tại không?** Xử lý cả khi draft đang chờ debounce.
6. **Refresh cùng params có tạo request mới không?** Không bị distinct operator loại.
7. **Debounce áp ở đâu?** Không trì hoãn nút Refresh/Trang nếu UX muốn tức thì.
8. **HTTP nằm trong một `switchMap` duy nhất không?** Có subscription phụ nào gọi API trùng?
9. **Lỗi có bị bắt ở từng inner không?** Sau lỗi vẫn nhận actions mới?
10. **Loading/ready/empty/error có cùng query không?** Không để callback của request cũ sửa state mới.
11. **Pagination metadata có đầy đủ không?** total/pageSize/index/cursor theo API.
12. **Ai sở hữu subscription?** View/AsyncPipe, component service hay root?
13. **Có cần cache hoặc chia sẻ không?** `shareReplay` có `refCount` và invalidation rõ?
14. **Nút Retry dùng query nào?** Bộ lọc hiện tại hay snapshot request thất bại?
15. **Khi GET cũ bị hủy, test có kiểm tra `cancelled` không?** Không chỉ assert response cuối.
16. **Khi view destroy, request pending được dọn không?** Kiểm thử teardown theo owner.
17. **Với POST/PUT, có khác chính sách GET không?** Idempotency và xác nhận server.
18. **Đã kiểm thử cả chuỗi chuyển trạng thái chưa?** Filter → page → category → refresh → error → retry.

### 23.1. Bộ test tối thiểu nên có

| Test | Hành vi bắt buộc |
| --- | --- |
| Initial GET | Một request page1, filter mặc định |
| Debounced term | Chỉ request cho từ khóa hiệu lực cuối |
| Category change | Reset page về 1 và đúng category |
| Page next | Giữ filter, đổi page |
| Page no-op | Không gửi thêm GET |
| Refresh cùng params | Có GET mới |
| Refresh khi draft đang gõ | Dùng snapshot theo chính sách đã chọn, không request trùng sau debounce |
| Request A → B | A bị cancel khi B được bắt đầu |
| Error → refresh | Request mới hoạt động và UI phục hồi |
| Component destroy | Unsubscribe GET pending |
| Server total thay đổi | Không giữ pagination sai vô thời hạn |

Đừng chỉ đo “đã có bao nhiêu sản phẩm trong DOM”. Số request, params chính xác, hủy tài nguyên và khả năng phục hồi là những hợp đồng khác nhau cần test độc lập.

## 24. Bài tập thực hành

**Bài 1 — Tìm request thừa.** Có hai `BehaviorSubject` là `filters$` và `page$`. Code dùng `combineLatest([filters$, page$])` rồi `switchMap` HTTP. Khi filter đổi, code gọi `filters$.next(newFilters)` rồi `page$.next(1)`. Nếu page trước là 5, những request nào có thể được tạo? Sửa thiết kế để chỉ có một state query hợp lệ.

**Bài 2 — Reducer.** Từ state `{term:'angular',category:'books',page:4,requestVersion:2}`, áp lần lượt: (a) đổi term sang `rxjs`, (b) bấm trang 2, (c) bấm refresh, (d) bấm lại trang 2. Ghi state sau từng bước và số GET mong đợi.

**Bài 3 — Debounce.** Người dùng nhập `a`, sau 100 ms nhập `an`, sau 100 ms nhập `ang`. Với `debounceTime(300)` đặt chỉ trên text changes, khi nào mới có action filter? Nếu ngay sau khi nhập `ang` người dùng bấm Refresh, cần áp dụng snapshot nào?

**Bài 4 — Phân trang.** API trả `total=47` và `pageSize=10`. Có bao nhiêu trang? Nút Trang sau ở page4 và page5 có nên được bật? Nếu đổi filter chỉ còn 7 sản phẩm khi đang ở page4, query tiếp theo phải có page nào?

**Bài 5 — Refresh.** Hãy giải thích vì sao `distinctUntilChanged((a,b)=>a.term===b.term && a.page===b.page)` đặt sau reducer có thể làm mất event Refresh. Viết cách dùng `requestVersion` hoặc action để giữ mỗi lần refresh.

**Bài 6 — HTTP cancellation.** Giữ GET A pending rồi đổi query sang B. Viết test dùng `HttpTestingController` kiểm tra `requestA.cancelled` và response B. Có thể suy ra server chắc chắn chưa xử lý A không?

**Bài 7 — Error recovery.** HTTP đầu trả `503`. UI phải chuyển trạng thái gì? Sau đó người dùng bấm Làm mới với cùng filter/page. Viết test bảo đảm HTTP mới được gửi và state thành ready nếu request sau thành công.

**Bài 8 — Lifecycle.** Template có hai lần `vm$ | async` và nguồn trước `shareReplay` là HTTP cold. Điều gì có thể xảy ra? Hãy sửa bằng một alias; khi nào vẫn nên dùng `shareReplay({bufferSize:1,refCount:true})`?

**Bài 9 — Signals.** Thiết kế `signal<CatalogQuery>` có lệnh `applyFilters`, `goToPage` và `refresh` gọi chung reducer. Chuyển query thành Observable để GET latest-only. Nếu refresh phải xử lý đủ mọi lần nhấn rất nhanh, nên cân nhắc gì về scheduling của `toObservable`?

**Bài 10 — Concurrency.** Một ứng dụng có GET tìm kiếm và POST xác nhận đơn hàng. Chọn `switchMap`/`concatMap`/`exhaustMap` cho hai loại công việc theo yêu cầu nghiệp vụ. Nêu lý do unsubscribe POST ở client không thể được coi là hoàn tác đơn.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Có thể có GET `newFilters/page5` rồi `newFilters/page1`. Dùng một reducer/Signal query chứa cả filter và page để filter action tạo ngay page1.
2. (a) `rxjs/books/page1/v3`, (b) `rxjs/books/page2/v4`, (c) cùng params/v5, (d) không đổi/v5. Ba lượt GET mới cho (a), (b), (c); (d) không có.
3. Sau 300 ms kể từ lần gõ cuối nếu không có input khác, action filter cho `ang` được phát. Trong chính sách bài này, refresh đọc đồng bộ FormControl nên dùng `ang` ngay, không phải chờ debounce hay dùng term trước.
4. Có 5 trang: page4 còn trang5, page5 không có trang6. Đổi filter phải reset page1.
5. Vì refresh không đổi term/page, comparator đó coi truy vấn trùng và bỏ emission. Tăng requestVersion hoặc model refresh như event khác biệt, so sánh đầy đủ theo hợp đồng.
6. `switchMap` unsubscribe HTTP A khi B bắt đầu; `cancelled === true` chứng minh client unsubscribe, không chứng minh server chưa nhận/đã dừng request A.
7. State `error` với thông báo và nút Retry. `catchError` ở inner HTTP; refresh tạo GET mới và response hợp lệ đưa về `ready`.
8. Hai pipe có thể tạo hai subscriber và request trùng nếu pipeline không share; dùng `@if (vm$ | async; as vm) { ... }`. `shareReplay` có ích khi nhiều consumer đồng thời cần chung upstream và chấp nhận replay/cache phù hợp.
9. Dùng `query.update(s => reduceCatalogQuery(s, action))`. `toObservable` có thể gộp các thay đổi Signal rất gần nhau; nếu phải bảo toàn mọi event refresh, dùng `Subject`/action stream thay vì chỉ dựa vào từng `set` của Signal.
10. GET latest-only thường dùng `switchMap`. POST cần xử lý theo hợp đồng: `exhaustMap` để bỏ click khi bận hoặc `concatMap` để xếp hàng; cần idempotency và xác nhận server vì unsubscribe không rollback.

</details>

## Ghi nhớ

- **Bộ lọc, phân trang và làm mới không phải ba HTTP subscriptions độc lập.** Chúng là ba loại action cùng điều khiển một trạng thái truy vấn.
- **Filter đổi → reset page1 trong cùng transition.** Tránh GET trung gian dùng bộ lọc mới với trang cũ.
- **Refresh là event**, vì cùng filter/page vẫn cần tải lại. Có thể biểu diễn bằng `requestVersion` hoặc một action được xử lý tường minh.
- **Chỉ debounce nguồn gõ**; không vô tình trì hoãn hoặc nuốt nút chuyển trang/refresh.
- **`switchMap` cho GET latest-only** hủy subscription của request lỗi thời, nhưng không cam kết server hoàn tác công việc.
- **`catchError` nên nằm trong từng inner HTTP** để lỗi một lượt không giết luồng nhận action.
- **Một view-model typed** với `loading/ready/empty/error` làm UI nhất quán; một `AsyncPipe` với alias giúp tránh subscribe lặp.
- **Phân trang cần hợp đồng với API** về total, pageSize, page1-based/cursor và xử lý trang vượt giới hạn.
- **Test cả HTTP params, số request, cancellation, retry và teardown**, không chỉ HTML cuối cùng.

Thiết kế luồng HTTP phản ứng tốt bắt đầu từ một câu hỏi: **“Với mỗi hành động người dùng, trạng thái truy vấn hợp lệ tiếp theo là gì?”** Khi câu trả lời nằm trong một reducer rõ ràng, việc gửi HTTP, hủy request cũ, cập nhật giao diện và kiểm thử trở nên dễ dự đoán hơn, dù bạn tổ chức ứng dụng bằng RxJS, Angular Signals hay NgRx.
