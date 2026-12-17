# Đặt finalize ở đúng cấp để quản lý trạng thái đang tải

Một màn hình Angular thường phải xử lý nhiều lần tải dữ liệu nối tiếp nhau. Người dùng nhập từ khóa A, sau đó đổi sang B khi request A chưa hoàn tất. Nếu **loading** được bật ở luồng sự kiện bên ngoài nhưng lại được tắt trong **finalize** của request bên trong, yêu cầu A bị hủy có thể tắt spinner của yêu cầu B. Lỗi này rất khó nhận ra khi chỉ thử một request, nhưng thường xuất hiện khi người dùng thao tác nhanh.

**finalize** là một toán tử RxJS đăng ký hàm dọn dẹp, được gọi khi subscription mà nó gắn vào **complete**, **error**, hoặc bị **unsubscribe**. Vì một Observable bậc cao có **luồng ngoài** và nhiều **luồng trong**, vị trí đặt finalize quyết định **vòng đời nào** kích hoạt callback.

Bài học thuộc chương **Luồng bậc cao** của module **ANGULAR_REACTIVE_PROGRAMMING**. Phạm vi của module là tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy request cũ và kiểm thử chuyển đổi trạng thái. Ở đây, ta sử dụng **switchMap**, **concatMap**, **mergeMap**, **exhaustMap** để hiểu vị trí finalize, từ đó mô hình hóa loading theo đúng phạm vi tác vụ.

Sau bài này, bạn có thể:

- Giải thích chính xác sự khác nhau giữa **complete**, **error** và **unsubscribe**, và vì sao cả ba đều kích hoạt finalize.
- Phân biệt finalize ở **inner Observable** với finalize của **outer subscription** sau toán tử flattening.
- Chỉ ra race condition khi bật loading trước switchMap nhưng tắt loading trong finalize của request cũ.
- Cài đặt Angular với **Signal biểu diễn trạng thái**, RxJS giải quyết hủy request cũ, còn finalize phục vụ teardown/đo thời gian.
- Quản lý **nhiều request đồng thời** bằng trạng thái theo request hoặc bộ đếm có kiểm soát, không dùng một cờ global thiếu ngữ nghĩa.
- Viết test chứng minh loading đúng khi success, error, cancel, replace, destroy và khi request trả kết quả đồng bộ.

## 1. finalize làm gì và không làm gì?

Cú pháp cơ bản:

~~~typescript
import { finalize, of } from 'rxjs';

const source$ = of(10, 20);

source$.pipe(
  finalize(() => console.log('Dọn subscription')),
).subscribe({
  next: (value) => console.log('Giá trị:', value),
  complete: () => console.log('Complete'),
});

// Giá trị: 10
// Giá trị: 20
// Complete
// Dọn subscription
~~~

**finalize** không chuyển đổi giá trị nguồn và không tự phát thêm một **next**. Nó cũng không nhận tham số cho biết luồng kết thúc vì success, error hay cancellation. Callback finalize chỉ có nghĩa rằng **subscription tương ứng đã được teardown**.

| Cách kết thúc subscription | Callback finalize? | Có đủ điều kiện kết luận nghiệp vụ thành công? |
| --- | --- | --- |
| Nguồn **complete** bình thường | Có | Chưa chắc; nguồn có thể complete rỗng hoặc chưa tạo kết quả hợp lệ |
| Nguồn **error** | Có | Không |
| Chủ động **unsubscribe** | Có | Không |
| **switchMap** thay inner cũ | Có, nếu finalize đặt trên inner bị hủy | Không; đây là hủy vì yêu cầu mới |
| **takeUntilDestroyed** hủy khi component bị destroy | Có trên phần subscription bị teardown | Không; component rời màn hình |
| Nguồn đang sống, chưa kết thúc/hủy | Chưa | Không thể suy luận trạng thái hoàn tất |

Ví dụ hủy sớm:

~~~typescript
import { finalize, interval } from 'rxjs';

const subscription = interval(1000).pipe(
  finalize(() => console.log('Finalized')),
).subscribe((value) => console.log('Tick:', value));

// Ở một thời điểm khác:
subscription.unsubscribe();

// Có 'Finalized' dù Observable chưa bao giờ complete.
~~~

Nếu đặt **state.status = 'success'** trong finalize, bạn có nguy cơ coi cả lỗi và hủy là thành công. Tương tự, dùng finalize để xóa thông báo lỗi có thể khiến thông tin lỗi biến mất ngay khi nguồn thất bại.

### finalize không tương đương complete handler

~~~typescript
import { finalize, throwError } from 'rxjs';

throwError(() => new Error('Không truy cập được API')).pipe(
  finalize(() => console.log('Cleanup')),
).subscribe({
  error: (error) => console.log('Error:', error.message),
  complete: () => console.log('Complete'),
});

// Error: Không truy cập được API
// Cleanup
// Không có 'Complete'
~~~

Với lỗi, **error callback** chạy, **complete callback** không chạy, nhưng **finalize callback** vẫn chạy. Nếu chỉ cần dọn timer hoặc ghi log kết thúc subscription, finalize rất phù hợp. Nếu cần phân loại kết quả, hãy xử lý **next/error** hoặc chuyển kết quả thành trạng thái có kiểu.

## 2. Hai cấp vòng đời trong Observable bậc cao

Observable bậc cao là nguồn có thể tạo ra các Observable khác. Ví dụ, **query$** phát các từ khóa, mỗi từ khóa tạo một HTTP Observable:

~~~typescript
import { Subject, switchMap } from 'rxjs';

const query$ = new Subject<string>();

const result$ = query$.pipe(
  switchMap((query) => api.search(query)),
);
~~~

Ở đây, **api.search(query)** là hàm minh họa trả về Observable:

- **Outer source**: **query$**, sống cho đến khi chính nó complete/error hoặc subscription tổng hợp bị hủy.
- **Inner source**: HTTP Observable được tạo cho **một** từ khóa, có thể complete/error hoặc bị switchMap hủy khi có từ khóa mới.
- **Result subscription**: subscription mà người dùng tạo bằng **result$.subscribe(...)**, có thể sống qua nhiều inner.

**Một lần inner kết thúc không đồng nghĩa outer kết thúc.** Đây là nền tảng để đặt finalize.

### finalize nằm trong switchMap

~~~typescript
const result$ = query$.pipe(
  switchMap((query) =>
    api.search(query).pipe(
      finalize(() => console.log('INNER kết thúc:', query)),
    ),
  ),
);
~~~

Mỗi truy vấn tạo **một finalize riêng**. Callback được gọi khi HTTP của truy vấn đó trả xong, lỗi, hoặc bị switchMap hủy bởi truy vấn mới. Đây là nơi hợp lý cho **dọn tài nguyên thuộc một request**, ví dụ dừng bộ đo thời gian theo request, kết thúc một span theo dõi, hay giảm bộ đếm số request đang hoạt động nếu đã được tăng đúng cách.

### finalize nằm sau switchMap

~~~typescript
const result$ = query$.pipe(
  switchMap((query) => api.search(query)),
  finalize(() => console.log('OUTER subscription đã kết thúc')),
);
~~~

finalize này thuộc về **subscription của toàn chuỗi**. Nó thường chỉ chạy khi outer source complete và các inner liên quan đã kết thúc, outer error, hoặc **result$** bị unsubscribe. Nó **không chạy mỗi khi một inner HTTP hoàn tất** trong khi outer vẫn còn lắng nghe truy vấn mới.

### Cả hai vị trí cùng lúc

~~~typescript
const result$ = query$.pipe(
  switchMap((query) =>
    api.search(query).pipe(
      finalize(() => console.log('inner:', query)),
    ),
  ),
  finalize(() => console.log('outer: toàn chuỗi')),
);
~~~

Ví dụ dòng thời gian:

~~~text
t0: subscribe result$  ─────────────────────── subscription ngoài
t1: query$ phát A      ── HTTP A hoạt động
t2: query$ phát B      ── hủy HTTP A → finalize inner A
                       └─ HTTP B hoạt động
t3: HTTP B complete    ── finalize inner B
t4: query$ phát C      ── HTTP C hoạt động
t5: unsubscribe result$ ─ hủy HTTP C → finalize inner C
                         └─ finalize outer

Trong quá trình t1..t4, outer chưa bị kết thúc.
~~~

Chú ý: nếu **query$ complete** trong lúc HTTP cuối còn chạy, với switchMap, luồng kết quả có thể đợi HTTP cuối kết thúc rồi mới complete. Không được cho rằng outer source complete sẽ hủy inner ngay lập tức; hành vi phụ thuộc toán tử.

## 3. Lỗi phổ biến: bật loading trước switchMap, tắt trong finalize của inner

Xem mẫu sai:

~~~typescript
import { Subject, finalize, switchMap, tap } from 'rxjs';

const queries$ = new Subject<string>();

queries$.pipe(
  tap(() => loading.set(true)),
  switchMap((query) =>
    api.search(query).pipe(
      finalize(() => loading.set(false)),
    ),
  ),
).subscribe((items) => results.set(items));
~~~

Đoạn này có thể chạy đúng khi chỉ có một yêu cầu. Nhưng khi có yêu cầu B trong lúc A đang chạy, trình tự của một lần **queries$.next('B')** là:

1. **tap** bên ngoài switchMap gọi **loading.set(true)**.
2. **switchMap** hủy subscription của inner A.
3. **finalize A** gọi **loading.set(false)**.
4. switchMap đăng ký inner B, nhưng trong nhánh B không còn thao tác bật loading.

Kết quả: **HTTP B vẫn đang chạy nhưng loading lại bằng false**.

~~~text
t0: query A  -> tap bật true -> HTTP A chạy       loading = true
t1: query B  -> tap bật true
               -> hủy HTTP A, finalize A tắt      loading = false
               -> HTTP B chạy                     loading vẫn false
t2: HTTP B xong -> finalize B tắt                 loading = false
~~~

Đây là một lỗi **thứ tự teardown**, không chỉ là hiện tượng spinner nhấp nháy. Mỗi inner có quyền dọn chính nó, nhưng một inner cũ **không được tự quyết định trạng thái của request mới**.

### Cách sửa hẹp nhất khi chỉ có một request hoạt động

Đưa thao tác bật loading vào cùng scope với inner, **sau khi switchMap đã hủy inner cũ**:

~~~typescript
queries$.pipe(
  switchMap((query) => {
    loading.set(true);

    return api.search(query).pipe(
      finalize(() => loading.set(false)),
    );
  }),
).subscribe((items) => results.set(items));
~~~

Trong cơ chế thực thi của switchMap, inner trước được unsubscribe trước khi callback tạo inner kế tiếp được gọi. Vì vậy, **finalize A** tắt loading trước, rồi callback của B mới bật loading. Mẫu này hợp lý nếu có **một luồng duy nhất** quản lý một request tại một thời điểm và không có subscription khác dùng chung cờ loading.

Tuy nhiên, ở ứng dụng lớn, một boolean chung vẫn dễ bị sai nếu những luồng khác cũng cập nhật nó, hoặc nếu bạn muốn phân biệt **loading**, **success**, **empty**, **error**, **refreshing**. Giải pháp ổn định hơn là mô hình hóa **trạng thái của request hiện hành** và chỉ dùng finalize cho teardown.

## 4. Dùng trạng thái có kiểu thay cho boolean tắt/bật mơ hồ

Với tìm kiếm, trạng thái thường có các nhánh:

~~~typescript
type SearchState<T> =
  | { status: 'idle' }
  | { status: 'loading'; query: string }
  | { status: 'success'; query: string; items: readonly T[] }
  | { status: 'empty'; query: string }
  | { status: 'error'; query: string; message: string };
~~~

Ý nghĩa của từng nhánh:

| Trạng thái | Khi nào chuyển tới? | UI hiển thị |
| --- | --- | --- |
| idle | Chưa có truy vấn hợp lệ | Hướng dẫn nhập từ khóa |
| loading | Yêu cầu hiện tại bắt đầu | Skeleton/spinner cho truy vấn hiện hành |
| success | Request mới nhất thành công và có dữ liệu | Danh sách kết quả |
| empty | Request mới nhất thành công nhưng danh sách rỗng | Thông báo không tìm thấy |
| error | Request mới nhất thất bại | Lỗi và cơ chế retry |

Với cách này, **loading là dữ liệu của state**, không cần một hàm finalize chung để “xóa loading”. Khi có success, empty hoặc error, nhánh state được thay thế; khi request cũ bị hủy, nó không có quyền chuyển state về trạng thái đã lỗi thời.

### Mẫu RxJS với startWith và catchError nằm ở inner

~~~typescript
import {
  Subject,
  catchError,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';

type Item = { id: number; name: string };
type State =
  | { status: 'loading'; query: string }
  | { status: 'success'; query: string; items: readonly Item[] }
  | { status: 'empty'; query: string }
  | { status: 'error'; query: string; message: string };

const queries$ = new Subject<string>();

const state$ = queries$.pipe(
  switchMap((query) =>
    api.search(query).pipe(
      map((items): State =>
        items.length
          ? { status: 'success', query, items }
          : { status: 'empty', query },
      ),
      catchError(() =>
        of<State>({
          status: 'error',
          query,
          message: 'Không tải được dữ liệu.',
        }),
      ),
      startWith({ status: 'loading', query } as State),
      finalize(() => console.log('Đã dọn request:', query)),
    ),
  ),
);
~~~

Mỗi ý định tìm kiếm tạo một inner stream có trình tự **loading → success/empty/error**. Khi query mới đến, switchMap teardown inner trước và chỉ phát trạng thái của inner mới. Callback finalize chỉ làm nhiệm vụ ghi log/dọn tài nguyên; **không ghi đè state kết quả**.

**Vị trí catchError cũng là một ranh giới quan trọng**: đặt catchError bên trong inner biến lỗi HTTP thành một trạng thái lỗi nhưng giữ outer **queries$** tiếp tục lắng nghe các truy vấn sau. Nếu đặt catchError bên ngoài và Observable ngoài đã kết thúc vì lỗi, luồng tìm kiếm có thể ngừng phục vụ các lần nhập tiếp theo.

### finalize không phải chỗ để báo success

Ví dụ sau không hợp lệ về mặt ngữ nghĩa:

~~~typescript
api.search(query).pipe(
  finalize(() => state.set({ status: 'success' })),
).subscribe();
~~~

**finalize** cũng chạy khi HTTP lỗi hoặc bị hủy do chuyển route. Chỉ nên phát **success** khi nhận được một **kết quả hợp lệ** từ nguồn theo hợp đồng của API. Nếu một nguồn có thể complete rỗng, cần xử lý tình huống ấy riêng, không suy diễn từ việc finalize đã chạy.


## 5. Ví dụ Angular: tìm kiếm có loading đúng theo truy vấn hiện hành

Ví dụ xây dựng màn hình tìm sản phẩm với ba yêu cầu:

- Từ khóa mới phải hủy việc chờ hoặc HTTP của từ khóa cũ.
- Mỗi truy vấn có trạng thái **loading → success/empty/error**; từ khóa rỗng trở về **idle**.
- **finalize** ghi nhận thời điểm request kết thúc để kiểm tra vòng đời, không ghi đè state của truy vấn mới.

Giả định ứng dụng đã cấu hình **provideHttpClient()** và API **GET /api/products?q=...** trả **Product[]**.

### Service truy cập API

~~~typescript
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

export type Product = {
  id: number;
  name: string;
};

@Injectable({ providedIn: 'root' })
export class ProductsApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<readonly Product[]> {
    return this.http.get<readonly Product[]>('/api/products', {
      params: { q: query },
    });
  }
}
~~~

### Component chứa một nguồn state

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  Subject,
  catchError,
  distinctUntilChanged,
  finalize,
  map,
  of,
  startWith,
  switchMap,
  timer,
} from 'rxjs';
import { ProductsApi, Product } from './products-api';

type SearchState =
  | { status: 'idle' }
  | { status: 'loading'; query: string }
  | {
      status: 'success';
      query: string;
      products: readonly Product[];
    }
  | { status: 'empty'; query: string }
  | {
      status: 'error';
      query: string;
      message: string;
    };

@Component({
  standalone: true,
  selector: 'app-product-search',
  templateUrl: './product-search.html',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ProductSearchComponent {
  private readonly api = inject(ProductsApi);
  private readonly queries = new Subject<string>();

  private readonly state$ = this.queries.pipe(
    map((query) => query.trim()),
    distinctUntilChanged(),

    // Ý định mới hủy toàn bộ xử lý của ý định trước ngay lập tức.
    switchMap((query) => {
      if (!query) {
        return of<SearchState>({ status: 'idle' });
      }

      return timer(250).pipe(
        switchMap(() =>
          this.api.search(query).pipe(
            map((products): SearchState =>
              products.length
                ? { status: 'success', query, products }
                : { status: 'empty', query },
            ),
            catchError(() =>
              of<SearchState>({
                status: 'error',
                query,
                message: 'Không tải được sản phẩm.',
              }),
            ),
          ),
        ),
        startWith({ status: 'loading', query } as SearchState),

        // Dọn vòng đời của đúng một ý định tìm kiếm.
        // Không set loading=false ở đây.
        finalize(() => console.debug('Kết thúc ý định:', query)),
      );
    }),
  );

  readonly state = toSignal(this.state$, {
    initialValue: { status: 'idle' } as SearchState,
  });

  onQueryChanged(value: string): void {
    this.queries.next(value);
  }
}
~~~

**toSignal** tự quản lý đăng ký theo vòng đời của component khi được tạo trong injection context. Component dùng **Subject** nhận ý định nhập, **switchMap** để xử lý ý định mới nhất, và **Signal** lưu trạng thái hiện tại cho template.

### Template

~~~html
<label for="keyword">Tên sản phẩm</label>
<input
  id="keyword"
  #keyword
  type="search"
  (input)="onQueryChanged(keyword.value)"
/>

@let view = state();

@switch (view.status) {
  @case ('idle') {
    <p>Nhập từ khóa để tìm sản phẩm.</p>
  }
  @case ('loading') {
    <p role="status">Đang tìm theo: {{ view.query }}</p>
  }
  @case ('success') {
    <ul>
      @for (product of view.products; track product.id) {
        <li>{{ product.name }}</li>
      }
    </ul>
  }
  @case ('empty') {
    <p>Không có sản phẩm phù hợp.</p>
  }
  @case ('error') {
    <p role="alert">{{ view.message }}</p>
  }
}
~~~

Ở thiết kế này, mỗi lần nhập truy vấn mới lập tức loại trạng thái cũ và chuyển tới **loading** của truy vấn mới, sau đó tạo HTTP sau khoảng chờ 250 ms. Nếu người dùng nhập tiếp trong 250 ms, cả timer và tác vụ của truy vấn trước bị hủy. Nếu đã có HTTP chạy, switchMap hủy đăng ký HTTP cũ.

Cách đặt **timer bên trong switchMap** có ý nghĩa: nếu đặt **debounceTime(250)** bên ngoài rồi mới gọi switchMap, truy vấn cũ có thể tiếp tục chạy trong thời gian debounce của từ khóa mới. Khi yêu cầu nghiệp vụ là **hủy ngay sau ý định mới**, hãy đặt ranh giới hủy ở sự kiện nhập thật, rồi mới trì hoãn việc gọi API bên trong.

**finalize** có thể chạy do HTTP thành công, lỗi hoặc do người dùng sửa từ khóa trước khi timer kết thúc. Vì nó chỉ ghi log, trạng thái **loading** vẫn do **startWith/success/empty/error** quyết định; kết quả cũ không thể tắt spinner của truy vấn mới.

### Vì sao toSignal giúp tránh nhiều subscription?

**toSignal** đăng ký Observable để chuyển giá trị sang Signal và hủy subscription khi component bị hủy. Nếu cùng một **HttpClient Observable cold** được gọi **subscribe** hai lần độc lập, nó có thể tạo hai HTTP request. Giữ một nguồn state qua **toSignal** giúp template đọc dữ liệu đồng bộ mà không tự đăng ký thêm ở mỗi lần render.

Tuy nhiên, **toSignal** không tự biến luồng tìm kiếm thành cache dùng chung toàn ứng dụng; hai instance component độc lập vẫn có vòng đời và state riêng.

## 6. Khi vẫn cần boolean loading: gắn trạng thái với đúng request

Có những component nhỏ chỉ cần một spinner, không cần toàn bộ kiểu union. Khi chắc chắn chỉ có một request hiện hành trong một scope, có thể đặt **set(true)** ngay khi inner mới được tạo và **set(false)** khi chính inner đó teardown, như mẫu sửa ở phần 3.

Nếu trạng thái có thể bị điều khiển bởi nhiều nhánh, hãy gắn thêm **requestId** và xác định ai có quyền đổi trạng thái.

~~~typescript
import { finalize, switchMap } from 'rxjs';

let currentRequestId = 0;

const subscription = queries$.pipe(
  switchMap((query) => {
    const id = ++currentRequestId;

    loading.set(true);

    return api.search(query).pipe(
      finalize(() => {
        // Chỉ request hiện hành được tắt loading.
        if (id === currentRequestId) {
          loading.set(false);
        }
      }),
    );
  }),
).subscribe((products) => results.set(products));
~~~

Khi có thêm một nguồn khác cùng cập nhật loading, **requestId** phải thuộc cùng một bộ điều phối trạng thái. Ví dụ trên minh họa quyền sở hữu theo request; nó không tự giải quyết mọi trường hợp chạy song song. Với UI có nhiều trạng thái, việc dùng **state union** vẫn rõ nghĩa hơn.

**Lưu ý về thứ tự với switchMap:** requestId được tăng trong callback tạo inner sau khi inner cũ đã bị hủy. Vì vậy, bản thân thứ tự hủy cũ rồi tạo mới cũng giúp loading đúng. Khi có nhiều loại công việc đồng thời hoặc các callback bên ngoài RxJS có thể hoàn tất muộn, việc kiểm tra quyền sở hữu trước khi cập nhật state càng quan trọng.

Nếu dùng requestId cho response bất đồng bộ ngoài Observable (Promise hoặc callback không hủy được), kiểm tra **id trước khi áp dụng kết quả**. Chỉ lưu id trong biến mà không dùng nó để đối chiếu không ngăn được kết quả cũ ghi đè.

## 7. mergeMap: nhiều inner đang hoạt động và bộ đếm request

**mergeMap** cho phép nhiều inner hoạt động đồng thời. Nếu hai request A và B cùng đang chạy và cả hai đều dùng:

~~~typescript
loading.set(true);

return api.load(id).pipe(
  finalize(() => loading.set(false)),
);
~~~

thì khi A hoàn tất, nó sẽ tắt spinner dù B vẫn đang tải. Với **mergeMap**, một boolean đơn lẻ không biểu diễn đúng số tác vụ đang hoạt động.

Cần xác định câu hỏi UI đang trả lời: **“Có bất kỳ request nào đang chạy không?”** hay **“Request của thẻ sản phẩm nào đang chạy?”**.

### Mẫu đếm số tác vụ đang chạy

~~~typescript
import { computed, DestroyRef, Injectable, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  Subject,
  catchError,
  defer,
  finalize,
  mergeMap,
  of,
} from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

@Injectable()
export class BatchLoader {
  private readonly destroyRef = inject(DestroyRef);
  private readonly http = inject(HttpClient);
  private readonly requests = new Subject<string>();

  private readonly activeCount = signal(0);
  readonly isBusy = computed(() => this.activeCount() > 0);

  constructor() {
    this.requests.pipe(
      mergeMap((id) =>
        defer(() => {
          this.activeCount.update((n) => n + 1);

          return this.http.get<{ id: string; name: string }>(
            '/api/products/' + encodeURIComponent(id),
          ).pipe(
            catchError((error) => {
              console.error('Không tải được', id, error);
              return of(null);
            }),
            finalize(() => this.activeCount.update((n) => n - 1)),
          );
        }),
      ),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe();
  }

  load(id: string): void {
    this.requests.next(id);
  }
}
~~~

Service minh họa này sử dụng **@Injectable()** và cần được cung cấp tại injector thích hợp (chẳng hạn **providers: [BatchLoader]** của component), cùng cấu hình **provideHttpClient()**. Nhờ vậy, **inject(DestroyRef)** có vòng đời của đúng injector sở hữu service. Đường dẫn API và kiểu trả về là dữ liệu ví dụ.

Các bất biến của bộ đếm:

- Mỗi lần **đăng ký thực sự** vào một công việc, tăng **activeCount** đúng một lần.
- Mỗi công việc kết thúc bằng complete, error hoặc unsubscribe, giảm đúng một lần trong finalize tương ứng.
- **isBusy** chỉ false khi **activeCount = 0**, tức không còn công việc đang được theo dõi.
- Nếu error của một inner không được xử lý, cả luồng mergeMap có thể kết thúc và các inner còn lại bị hủy; cần xác định chính sách lỗi theo nghiệp vụ.
- Khi component/service bị hủy, **takeUntilDestroyed** đặt **sau mergeMap** hủy các inner còn hoạt động, chạy finalize của từng inner và đưa bộ đếm về 0.

Trong ví dụ, **catchError** nằm trong từng inner nên lỗi của một request được xử lý riêng và outer vẫn nhận những yêu cầu mới.

Có thể thay bộ đếm bằng **Set<requestId>** hoặc một bản đồ state theo ID nếu cần biết cụ thể request nào đang chạy. Bộ đếm trả lời được câu hỏi “còn request không?” nhưng không nêu được cái nào đã lỗi hay cái nào cần hủy.

### Không giảm bộ đếm hai lần

Một lỗi thường gặp là giảm trong **next/error** và lại giảm trong **finalize**. Đối với tác vụ có thể phát nhiều next, việc giảm trong next càng dễ dẫn tới số âm. Chọn một chỗ có trách nhiệm dọn mỗi lượt đăng ký. Nếu dùng finalize, giữ invariant **tăng đúng một lần khi đăng ký, giảm đúng một lần khi teardown** và kiểm thử khi request lỗi/hủy.

## 8. So sánh vị trí finalize với bốn toán tử flattening

| Toán tử | Chính sách inner | finalize ở inner chạy khi nào? | Hệ quả đối với loading |
| --- | --- | --- | --- |
| **switchMap** | Hủy inner cũ khi outer phát giá trị mới | Complete, error hoặc bị thay bởi inner mới | Không để finalizer của request bị thay ghi đè state request mới |
| **concatMap** | Xếp hàng inner, xử lý lần lượt | Khi inner tương ứng kết thúc hoặc cả chuỗi bị hủy | Có thể giữ spinner xuyên suốt hàng đợi; cần rõ đó là trạng thái hàng đợi hay request đang chạy |
| **mergeMap** | Cho nhiều inner đồng thời | Từng inner có vòng đời riêng | Boolean chung dễ sai; dùng bộ đếm hoặc trạng thái theo ID |
| **exhaustMap** | Bỏ outer emission mới khi có inner đang chạy | Khi inner đang chạy kết thúc/hủy | Event bị bỏ qua không tạo inner và không có finalize tương ứng |

### concatMap: phân biệt đang tải với đang chờ

~~~typescript
const actions$ = new Subject<string>();

actions$.pipe(
  concatMap((id) =>
    api.save(id).pipe(
      finalize(() => console.log('Đã xong lượt save:', id)),
    ),
  ),
).subscribe();
~~~

Nếu save A chưa hoàn tất khi B đến, B được đưa vào hàng đợi và **chưa tạo subscription inner B**. Finalizer B chỉ chạy sau khi B thực sự bắt đầu rồi kết thúc/hủy. Nếu UI muốn hiển thị “đang xử lý hàng đợi” trong suốt A và B, state phải tính cả các tác vụ đang chờ. Một finalizer theo inner chỉ biết vòng đời từng request, không tự biết độ dài queue.

### exhaustMap: lần bấm bị bỏ qua không có finalizer

~~~typescript
clicks$.pipe(
  exhaustMap(() =>
    api.submit().pipe(
      finalize(() => console.log('Lượt submit đã kết thúc')),
    ),
  ),
).subscribe();
~~~

Khi submit đang chạy, lần bấm tiếp theo bị **exhaustMap** bỏ qua. Không có inner mới cho lần bấm đó nên cũng không có finalize mới. Điều này phù hợp với hành động “không gửi trùng khi đang bận”.

### mergeMap có thể giới hạn đồng thời

~~~typescript
items$.pipe(
  mergeMap(
    (item) =>
      api.process(item).pipe(
        finalize(() => console.log('Dọn item:', item.id)),
      ),
    3,
  ),
).subscribe();
~~~

Tham số **3** giới hạn tối đa ba inner đồng thời. Các item còn lại sẽ đợi slot; nếu cần hiển thị cả “đang đợi”, phải mô hình hóa hàng đợi riêng. Đừng đồng nhất **active HTTP count** với **số công việc chưa hoàn tất** khi đã có queue.


## 9. finalize trước hay sau catchError, retry, shareReplay?

Vị trí finalize so với các toán tử khác cũng quyết định chính xác phạm vi của nó. Cùng một tên toán tử nhưng đặt trước hay sau một ranh giới khôi phục/chia sẻ có thể làm callback chạy khác số lần.

### 9.1. Trước và sau catchError

~~~typescript
import { catchError, finalize, of, throwError } from 'rxjs';

const source$ = throwError(() => new Error('API lỗi'));

const recovered$ = source$.pipe(
  finalize(() => console.log('Nguồn gốc kết thúc')),
  catchError(() => of('dữ liệu dự phòng')),
  finalize(() => console.log('Cả chuỗi khôi phục kết thúc')),
);

recovered$.subscribe(console.log);

// 'dữ liệu dự phòng' được phát ra.
// Finalizer gần source thuộc vòng đời nguồn lỗi.
// Finalizer ngoài thuộc vòng đời chuỗi đã được khôi phục.
~~~

Finalizer **trước catchError** gắn với subscription của nguồn mà catchError đang xử lý. Finalizer **sau catchError** gắn với toàn bộ nhánh đã bao gồm phương án fallback. Với nguồn lỗi đồng bộ, thứ tự log của callback teardown và emission fallback có thể chịu ảnh hưởng cách RxJS tiến hành unsubscribe/subscription; **điều cần kiểm tra là phạm vi và số lần gọi**, không viết business logic dựa trên thứ tự log ngẫu nhiên.

Một trường hợp dễ sai:

~~~typescript
api.getData().pipe(
  finalize(() => loading.set(false)),
  catchError(() => of([])),
).subscribe((items) => results.set(items));
~~~

Nếu **[]** là fallback có ý nghĩa, luồng vẫn có thể phát dữ liệu dự phòng sau khi nguồn lỗi được xử lý. Khi cần spinner phản ánh **toàn bộ quá trình có fallback**, hãy định nghĩa rõ phạm vi tác vụ, thường đặt finalizer **sau nhánh recovery**; đồng thời tách thông tin **có phải fallback hay không** nếu UI cần phân biệt trạng thái. Với state union, có thể map lỗi thành **error** thay vì biến nó thành kết quả thành công rỗng.

### 9.2. Trước và sau retry

~~~typescript
import { finalize, retry } from 'rxjs';

const retrying$ = api.getData().pipe(
  finalize(() => console.log('Một lần thử kết thúc')),
  retry({ count: 2 }),
  finalize(() => console.log('Toàn bộ chuỗi retry kết thúc')),
);
~~~

Nếu lần thứ nhất và thứ hai lỗi, lần thứ ba thành công, callback **trước retry** chạy **ba lần** (mỗi subscription thử), còn callback **sau retry** chạy **một lần** khi toàn bộ chuỗi kết thúc. Nếu chỉ cần một spinner cho toàn bộ quá trình thử lại, việc tắt spinner trong finalizer của **mỗi attempt** sẽ khiến spinner tắt trong khi chuỗi retry vẫn đang chạy.

Nếu có **retry({ count: 2, delay: 500 })**, còn có khoảng chờ giữa các lần thử. Finalizer theo attempt kết thúc từng thử riêng; finalizer sau retry bao phủ toàn bộ chờ và các attempt. Lựa chọn vị trí phụ thuộc vào việc UI muốn thể hiện **một lần gọi HTTP** hay **một giao dịch gồm nhiều lần thử**.

### 9.3. finalize trước và sau shareReplay

Giả sử một Observable HTTP cold được chia sẻ cho nhiều subscriber:

~~~typescript
import { finalize, shareReplay } from 'rxjs';

const shared$ = api.getData().pipe(
  finalize(() => console.log('Teardown nguồn được chia sẻ')),
  shareReplay({ bufferSize: 1, refCount: true }),
);

const first = shared$.pipe(
  finalize(() => console.log('Consumer A rời đi')),
).subscribe();

const second = shared$.pipe(
  finalize(() => console.log('Consumer B rời đi')),
).subscribe();
~~~

Finalizer đặt **trước shareReplay** theo dõi subscription **upstream** tới nguồn HTTP được chia sẻ. Các finalizer **sau shareReplay** theo dõi từng subscription consumer. Nếu A unsubscribe nhưng B vẫn cần nguồn, teardown nguồn dùng chung thường chưa xảy ra; finalizer của A vẫn chạy. Với **refCount: true**, khi không còn consumer và nguồn chưa complete, upstream có thể bị hủy. Chính sách cache sau complete cần xem theo cấu hình và yêu cầu dữ liệu mới/cũ của ứng dụng.

Không nên để một consumer **tắt global loading của toàn bộ nguồn chia sẻ** chỉ vì chính consumer ấy đã rời đi. Chọn đúng owner của loading: từng component, từng request, hay một nguồn shared của service.

## 10. takeUntilDestroyed đặt ở đâu để hủy toàn bộ luồng?

Đối với luồng sự kiện lâu dài trong Angular, **takeUntilDestroyed** xử lý việc dọn subscription khi injector/component bị hủy. Vị trí của toán tử này so với switchMap đặc biệt đáng chú ý.

### Mẫu có thể giữ inner còn chạy

~~~typescript
query$.pipe(
  takeUntilDestroyed(this.destroyRef),
  switchMap((query) => this.http.get('/api/search', {
    params: { q: query },
  })),
).subscribe();
~~~

Khi component bị hủy, **takeUntilDestroyed** ở đây hoàn tất **outer source** đối với switchMap. Nhưng **switchMap khi outer complete có thể đợi inner hiện hành tự complete**. Vì vậy, HTTP inner đang chạy có thể tiếp tục sau destroy. Đây là lỗi bố trí toán tử, đặc biệt khó thấy với HTTP chậm hoặc Observable inner vô hạn.

### Mẫu hủy cả outer lẫn inner

~~~typescript
query$.pipe(
  switchMap((query) => this.http.get('/api/search', {
    params: { q: query },
  })),
  takeUntilDestroyed(this.destroyRef),
).subscribe();
~~~

Khi destroy xảy ra, toán tử đặt **sau switchMap** hủy subscription tới **toàn bộ chuỗi**, bao gồm inner đang chạy. Finalizer bên trong HTTP (nếu có) cũng chạy.

Nếu dùng **toSignal** hoặc **AsyncPipe** làm nơi quản lý subscription cuối, Angular đã có cơ chế dọn theo vòng đời tương ứng. Điều quan trọng là biết **subscription nào** đang sở hữu các inner để tránh unsubscribe chỉ một nửa chuỗi.

Một cách tự kiểm chứng: tạo inner bằng Observable trả về teardown, giả lập destroy khi inner chưa complete, và kiểm tra callback teardown chạy ngay; không chỉ kiểm tra kết quả cuối cùng.

## 11. Nhiệm vụ của finalize khi có cancel, refresh và requestId

Một màn hình có tính năng làm mới thường muốn **giữ dữ liệu cũ trong lúc refresh**. Khi đó **loading** và **refreshing** không có cùng ý nghĩa:

- **loading**: chưa có dữ liệu hợp lệ cho truy vấn hiện tại.
- **refreshing**: đang tải lại cùng truy vấn, còn dữ liệu trước đó để hiển thị.
- **success**: yêu cầu mới nhất hoàn tất với dữ liệu.
- **empty**: yêu cầu thành công, kết quả rỗng hợp lệ.
- **error**: yêu cầu thất bại; có thể giữ snapshot cũ nhưng phải đánh dấu là dữ liệu cũ.

Nếu mỗi lần bắt đầu refresh đều xóa dữ liệu và bật spinner toàn màn hình, UI nhấp nháy không cần thiết. Không nên dùng finalize để tự quyết định khi nào xóa dữ liệu cũ; đó là **quy tắc nghiệp vụ của state**.

Một mô hình theo khóa truy vấn:

~~~typescript
type Snapshot<T> = {
  data: readonly T[];
  loadedAt: number;
};

type ResourceState<T> =
  | { status: 'idle' }
  | { status: 'loading'; key: string }
  | {
      status: 'success';
      key: string;
      data: readonly T[];
      loadedAt: number;
    }
  | {
      status: 'refreshing';
      key: string;
      stale: Snapshot<T>;
    }
  | {
      status: 'error';
      key: string;
      message: string;
      stale?: Snapshot<T>;
    };
~~~

Một request bị hủy vì người dùng đổi **key** không nên được ghi là **error** của key mới. Nếu bạn cần ghi lại **canceled** cho nghiệp vụ, hãy ghi theo **requestId/key** của chính yêu cầu bị hủy, và tránh gửi state canceled cũ để ghi đè loading mới.

Với **Signals**, thành phần giao diện chỉ cần các **computed** dẫn xuất từ state (ví dụ đang tải lần đầu hay đang refresh). Với **NgRx**, reducer nhận action **loadRequested**, **loadSucceeded**, **loadFailed**, **refreshRequested**, và có thể kiểm tra requestId trước khi áp dụng kết quả. Trong effect, **finalize** thích hợp cho theo dõi vòng đời request; hành vi thành công/thất bại phải được phản ánh bằng các action tương ứng, không nên dispatch **loadSucceeded** từ finalize.

## 12. Lỗi thực tế thường gặp

| Mẫu lỗi | Vì sao sai? | Cách sửa |
| --- | --- | --- |
| **tap(() => loading.set(true))** trước switchMap, **finalize(() => loading.set(false))** ở inner | Inner cũ có thể tắt loading ngay sau khi tap của truy vấn mới bật nó | Đưa start vào scope inner mới hoặc dùng state stream |
| **finalize** đặt sau switchMap để tắt spinner từng HTTP | Finalize đó chỉ chạy khi subscription toàn chuỗi kết thúc | Dùng inner finalize nếu thật sự cần teardown từng request |
| **finalize** dispatch action success | Error và cancellation cũng kích hoạt finalize | Map kết quả hợp lệ vào success; lỗi thành failed |
| **finalize** ở mỗi attempt trước retry | Spinner tắt khi chỉ một attempt kết thúc, dù retry còn tiếp | Đặt quản lý toàn phiên sau retry |
| Dùng một boolean cho nhiều inner mergeMap | Một inner kết thúc có thể tắt spinner khi còn inner khác | Dùng activeCount, Set ID hoặc state riêng từng request |
| **takeUntilDestroyed** đặt trước switchMap | Outer complete nhưng inner có thể chưa bị hủy | Đặt cơ chế hủy ở cuối toàn chuỗi |
| Bắt lỗi ở ngoài switchMap rồi hoàn tất outer | Một lỗi làm luồng sự kiện dừng nhận yêu cầu mới | Bắt lỗi trong inner, hoặc chủ động tái đăng ký theo chính sách |
| Finalizer của consumer xóa loading nguồn shareReplay | Consumer rời đi không đồng nghĩa upstream đã kết thúc | Chọn owner và scope loading phù hợp |
| Dùng finalize để reset state về idle | Có thể xóa success/error hợp lệ ngay sau khi phát | State kết quả phải được giữ cho tới sự kiện nghiệp vụ mới |

Nguyên tắc thiết kế: **mỗi cập nhật state phải có chủ sở hữu và điều kiện hợp lệ**. Finalizer của request cũ không có quyền xác nhận kết quả hay trạng thái của request mới.

## 13. Kiểm thử thứ tự hủy bằng TestScheduler

Kiểm thử chỉ một request thành công không đủ để phát hiện lỗi đặt finalize sai cấp. Cần ít nhất một test mà **request mới đến trước khi request cũ kết thúc**.

Ví dụ sau kiểm tra hai inner A và B, kết quả chỉ lấy B, và thứ tự finalize theo vòng đời:

~~~typescript
import { finalize, switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('finalize với switchMap', () => {
  it('dọn inner cũ khi có truy vấn mới', () => {
    const finalized: string[] = [];

    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ hot, cold, expectObservable }) => {
      const queries$ = hot('--a---b-----|');
      const a$ = cold('---------x|');
      const b$ = cold('---y|');

      const result$ = queries$.pipe(
        switchMap((query) =>
          (query === 'a' ? a$ : b$).pipe(
            finalize(() => finalized.push('inner:' + query)),
          ),
        ),
        finalize(() => finalized.push('outer')),
      );

      // A bị hủy trước khi kịp phát x.
      // B phát y, nhưng outer chỉ complete khi queries$ complete.
      expectObservable(result$).toBe('---------y--|');
    });

    expect(finalized).toEqual([
      'inner:a',
      'inner:b',
      'outer',
    ]);
  });
});
~~~

Trong marble test, truy vấn A xuất hiện tại frame 2 và B tại frame 6. Inner A cần chín frame mới phát x, nên bị hủy trước lúc phát. Inner B phát y sau ba frame, ở frame 9. Outer complete tại frame 12 sau khi B hoàn tất, vì thế finalizer ngoài chỉ chạy ở cuối toàn chuỗi.

### Bảng ca kiểm thử về loading

| Kịch bản | Hành động | Bất biến cần xác minh |
| --- | --- | --- |
| Thành công một yêu cầu | load(A) → HTTP A trả dữ liệu | loading(A) → success(A), không reset thành idle từ finalize |
| Kết quả rỗng | load(A) → HTTP A trả [] | loading(A) → empty(A); không coi complete là error |
| HTTP lỗi | load(A) → HTTP error | loading(A) → error(A); luồng ngoài vẫn nhận yêu cầu mới |
| Hủy cũ | load(A) → load(B) khi A còn chạy | A finalize; trạng thái cuối lúc B chạy là loading(B) |
| Phản hồi đảo thứ tự | A trả muộn hơn B | Kết quả A không ghi đè success(B) |
| Hủy khi chờ debounce | load(A) → load(B) trước timer | Timer A bị hủy; không gửi HTTP A |
| Destroy component | HTTP đang chạy → destroy | Teardown HTTP được gọi; không cập nhật UI sau destroy |
| Nhiều request đồng thời | mergeMap A, B; A complete trước B | activeCount còn 1; isBusy vẫn true |
| Retry | attempt 1 lỗi → attempt 2 thành công | Finalizer per-attempt chạy hai lần, finalizer toàn phiên chạy một lần |
| Nguồn đồng bộ | of(result) complete ngay | Loading/cleanup đúng, không kẹt spinner |

### Test Angular với HttpTestingController

Với component dùng **HttpClient**, có thể kiểm tra yêu cầu cũ bị hủy:

~~~typescript
// Mẫu rút gọn bên trong một test đã cấu hình TestBed,
// provideHttpClient() và provideHttpClientTesting().
component.onQueryChanged('angular');
tick(250);

const oldRequest = httpTesting.expectOne(
  (request) => request.params.get('q') === 'angular',
);

component.onQueryChanged('rxjs');

expect(oldRequest.cancelled).toBeTrue();
expect(component.state().status).toBe('loading');

tick(250);
const currentRequest = httpTesting.expectOne(
  (request) => request.params.get('q') === 'rxjs',
);

currentRequest.flush([{ id: 1, name: 'RxJS' }]);

expect(component.state().status).toBe('success');
~~~

Đoạn này là **phần thân minh họa** của test Angular, không phải test độc lập có thể chạy nguyên văn. **component**, **httpTesting** và **tick** phải được cấp từ fixture/TestBed và môi trường **fakeAsync**; cần tạo component thực sự và kết thúc fixture ở cuối test. Điểm cần kiểm tra là **oldRequest.cancelled** và state hiện hành ngay sau khi đổi truy vấn.

Không nên kiểm tra chỉ mỗi câu “finalize đã được gọi” rồi kết luận spinner đúng: callback finalize có thể chạy đúng mà vẫn sửa **sai request**. Test phải kiểm tra **state đang hiển thị và quyền sở hữu của request** tại từng thời điểm.

## 14. Bài tập tình huống và tự đối chiếu

### Bài tập A — Sửa lỗi loading khi thay truy vấn

Có đoạn mã:

~~~typescript
queries$.pipe(
  tap(() => loading.set(true)),
  switchMap((query) =>
    api.search(query).pipe(
      finalize(() => loading.set(false)),
    ),
  ),
).subscribe();
~~~

Truy vấn A đến lúc 0 ms, truy vấn B đến lúc 20 ms, request A dự kiến hoàn tất lúc 100 ms, request B hoàn tất lúc 150 ms.

**Yêu cầu:** Xác định giá trị loading ngay sau khi B bắt đầu. Sửa code để spinner vẫn hoạt động trong lúc B đang tải. Giải thích vì sao không thể chỉ đổi callback finalize sang complete handler để giải quyết tổng quát.

**Tự đối chiếu:** **tap** của B bật true, **switchMap** hủy A, **finalize A** tắt false, vì thế B đang chạy nhưng spinner false. Đưa thao tác bật true vào callback tạo inner của B hoặc dùng **startWith({ status: 'loading', query })** trong luồng state. Thay finalize bằng complete handler không xử lý lỗi, cancel và trạng thái kết quả đúng nghĩa; cần phân biệt rõ vòng đời với thành công.

### Bài tập B — Ba request đồng thời

Các request A, B, C bắt đầu cùng lúc bằng mergeMap, và kết thúc như sau:

- A complete ở 100 ms.
- B error ở 140 ms nhưng được catchError xử lý riêng.
- C complete ở 200 ms.

Ban đầu **activeCount = 0**; khi subscribe từng request, bộ đếm tăng một; khi từng inner finalize, bộ đếm giảm một.

**Yêu cầu:** Xác định activeCount ở các mốc 0, 100, 140 và 200 ms. Khi nào isBusy được phép chuyển thành false?

**Tự đối chiếu:** Sau khi ba request cùng bắt đầu, activeCount = 3. Sau A complete còn 2; sau B error còn 1; sau C complete còn 0. **isBusy** chỉ false tại mốc cuối nếu không có request khác. Nếu lỗi B chưa được catch ở inner và khiến toàn bộ mergeMap teardown, hai request còn lại có thể bị hủy, làm thay đổi dòng thời gian và cần được kiểm thử theo hợp đồng thực tế.

### Bài tập C — Retry và finalize

Một Observable HTTP được cấu hình **retry({ count: 2 })**: attempt 1 thất bại, attempt 2 thất bại, attempt 3 thành công.

**Yêu cầu:** Finalizer đặt trước retry chạy bao nhiêu lần? Finalizer sau retry chạy bao nhiêu lần? Nên đặt việc tắt spinner của **toàn bộ phiên tải** ở đâu?

**Tự đối chiếu:** Finalizer trước retry chạy ba lần; finalizer sau retry chạy một lần. Spinner của toàn bộ phiên nên được gắn với trạng thái toàn phiên, hoặc finalizer sau retry nếu chỉ cần cleanup cho phiên, không gắn với từng attempt.

### Bài tập D — Hủy component

Component dùng **query$.pipe(takeUntilDestroyed(destroyRef), switchMap(...))** và bị destroy khi request đang chạy.

**Yêu cầu:** Vì sao request có thể vẫn hoạt động? Đề xuất vị trí takeUntilDestroyed và cách xác minh bằng test.

**Tự đối chiếu:** Đặt takeUntilDestroyed trước switchMap chỉ làm outer complete; switchMap có thể còn chờ inner hiện hành. Đặt takeUntilDestroyed **sau switchMap** để unsubscribe cả kết quả và inner. Trong test, kiểm tra teardown của inner/request bị gọi ngay lúc destroy.

## 15. Checklist đặt finalize đúng cấp

Trước khi dùng finalize với Observable bậc cao trong Angular, hãy trả lời:

1. **Subscription nào** sở hữu tài nguyên mà bạn định dọn: một HTTP inner, toàn bộ chuỗi sự kiện, một lần retry hay một consumer shared?
2. Finalize hiện tại nằm **trước hay sau** switchMap/mergeMap/concatMap/exhaustMap?
3. Callback có chạy khi request bị **hủy hoặc lỗi** không? Nếu có, đã tránh dùng nó để báo success chưa?
4. Khi event mới đến, finalizer của request cũ có thể **ghi đè loading của request mới** không?
5. Với nhiều inner đồng thời, đã có **activeCount hoặc trạng thái theo ID** chưa?
6. **catchError** được đặt tại scope đúng để một lỗi HTTP không giết luồng tương tác dài hạn chưa?
7. Có retry hoặc fallback không, và loading muốn phản ánh **một attempt** hay **toàn bộ phiên**?
8. Nếu chia sẻ nguồn qua shareReplay, ai là chủ của loading: upstream hay mỗi consumer?
9. Khi component bị hủy, cơ chế cleanup có unsubscribe **toàn bộ inner đang chạy** không?
10. Loading có được dẫn xuất từ **state hiện hành** thay vì cập nhật bằng nhiều cờ boolean dễ mâu thuẫn không?
11. Các test đã bao phủ **complete, error, cancel, replace, retry, concurrent và destroy** chưa?

**finalize là điểm dọn của một subscription, không phải tín hiệu thành công của nghiệp vụ.** Đặt nó **bên trong toán tử bậc cao** khi muốn dọn từng request, **bên ngoài** khi muốn dọn cả vòng đời chuỗi, và đặt quanh retry/chia sẻ theo đúng phạm vi thực tế. Với Angular, cho **Signals hoặc NgRx** sở hữu trạng thái hiển thị, còn **RxJS** quyết định thứ tự và hủy các request, là cách đáng tin cậy để spinner luôn phản ánh đúng công việc đang diễn ra.



