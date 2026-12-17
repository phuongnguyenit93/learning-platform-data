# Kết hợp bộ lọc đồng bộ với dữ liệu từ xa theo một mô hình nhất quán

Một màn hình Angular thường có hai nhóm dữ liệu thay đổi theo nhịp khác nhau: **bộ lọc ngay trên giao diện** (từ khóa, checkbox, kiểu sắp xếp) và **danh sách tải từ API**. Bộ lọc có thể đổi trong từng lần gõ phím; HTTP lại hoàn tất sau một khoảng trễ, có thể lỗi hoặc bị hủy khi người dùng đổi ngữ cảnh. Nếu mỗi thay đổi được xử lý riêng bằng nhiều `subscribe()` và biến cờ rời rạc, màn hình dễ hiển thị kết quả từ cửa hàng A dưới tiêu đề cửa hàng B, tiếp tục hiện dữ liệu cũ khi đang tải, hoặc coi lỗi mạng là “không có sản phẩm”.

Bài thuộc chương **Kết hợp luồng** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và sự kiện Angular bằng Signals, RxJS và NgRx, kết hợp dữ liệu đồng bộ và bất đồng bộ, quản lý đăng ký, hủy yêu cầu lỗi thời và kiểm thử các lần chuyển trạng thái. Mục tiêu là xây **một mô hình trạng thái hiển thị duy nhất** từ nguồn lọc và nguồn dữ liệu từ xa, với quy tắc nhất quán cho cả thời điểm, khóa dữ liệu và vòng đời.

## 1. Sau bài học, bạn có thể

1. Phân biệt dữ liệu gốc từ backend, bộ lọc đồng bộ do UI sở hữu và view model được dẫn xuất.
2. Chọn `combineLatest` khi muốn tính lại giao diện mỗi khi **bất kỳ đầu vào hiện tại** thay đổi.
3. Bảo đảm từng nguồn có giá trị ban đầu thích hợp; không để màn hình chờ vì một nguồn chưa phát.
4. Dùng `switchMap` để gắn mỗi kết quả HTTP vào đúng khóa ngữ cảnh, hủy yêu cầu cũ và không trộn kết quả của hai cửa hàng.
5. Biểu diễn `loading`, `ready`, `error` và thiếu khóa một cách loại trừ lẫn nhau, tránh những tổ hợp cờ mâu thuẫn.
6. Biến đổi, lọc và sắp xếp bất biến mà không sửa mảng dữ liệu dùng chung.
7. Hiểu khi nào nên kết hợp bằng Signals/`computed` hoặc NgRx selector và khi nào cần hủy ở Effect.
8. Kiểm thử lọc tại client không tạo thêm HTTP, đổi khóa hủy request cũ và lỗi một request không làm chết cả luồng.

## 2. Ba lớp dữ liệu: nguồn từ xa, bộ lọc cục bộ, kết quả hiển thị

Giả sử trang `/shops/A/products` tải sản phẩm của cửa hàng A, sau đó người dùng có thể nhập từ khóa, bật “chỉ còn hàng” và chọn sắp xếp theo tên hoặc giá. Người dùng còn có thể chuyển sang cửa hàng B khi A chưa tải xong.

Thiết kế chia thành ba lớp:

| Lớp | Nguồn sự thật | Khi nào thay đổi? | Có cần HTTP mới không? |
| --- | --- | --- | --- |
| Ngữ cảnh tải dữ liệu | `shopId` lấy từ Router | Khi chuyển cửa hàng | **Có**: dữ liệu A và B là hai tập khác nhau. |
| Bộ lọc cục bộ | Angular `FormGroup` hoặc Signal do UI sở hữu | Khi nhập, chọn checkbox hoặc sort | **Không** nếu API đã trả đủ tập dữ liệu để lọc tại client. |
| Kết quả từ xa | Response của API theo `shopId` | Sau khi gửi request, thành công hoặc lỗi | Được tải theo khóa ngữ cảnh hoặc lệnh refresh. |
| View model | Hàm thuần kết hợp trạng thái API + bộ lọc hiện tại | Khi một trong hai đầu vào thay đổi | Không tự gây HTTP; chỉ tính toán lại phép lọc/hiển thị. |

**Nguồn sự thật** của sản phẩm vẫn là backend; nguồn sự thật của lựa chọn lọc hiện tại là form hoặc state quản lý lựa chọn của người dùng. Danh sách đang hiển thị là **dữ liệu dẫn xuất**, không cần `BehaviorSubject` riêng để sao chép.

Một hợp đồng nhất quán nên trả lời đủ:

- **Đúng khóa:** kết quả được gắn với `shopId` đã tạo request. Dữ liệu A không được xuất hiện như dữ liệu B.
- **Đúng phiên bản yêu cầu:** request cũ mất hiệu lực khi khóa tải thay đổi.
- **Đúng bộ lọc hiện tại:** khi response đến, dùng bộ lọc mới nhất, không giữ closure với bộ lọc ở thời điểm gửi request.
- **Đúng trạng thái:** phân biệt chưa tải, đang tải, thành công rỗng, thành công có dữ liệu và lỗi.
- **Đúng vòng đời:** consumer rời trang thì ngừng subscription và request còn chờ nếu nguồn hỗ trợ hủy.

## 3. Các operator liên quan và khác biệt ngữ nghĩa

| Operator | Khi nào phát kết quả? | Phù hợp với bài toán nào? |
| --- | --- | --- |
| `combineLatest([a$, b$])` | Sau khi **cả hai** đã phát ít nhất một giá trị; sau đó phát khi **bất kỳ** nguồn nào phát tiếp. | Bộ lọc hiện tại + kết quả hiện tại; nhiều bộ lọc UI phối hợp. |
| `withLatestFrom(b$)` | Chỉ khi **nguồn chính** phát và `b$` đã có giá trị; đính kèm giá trị mới nhất của `b$`. | Người dùng bấm “Xuất báo cáo”, lấy bộ lọc mới nhất **ngay lúc bấm**. |
| `forkJoin([a$, b$])` | Phát một lần sau khi **mọi nguồn hoàn tất**, nếu mỗi nguồn có giá trị phù hợp. | Ghép vài request HTTP một lần, không dùng trực tiếp với `valueChanges` dài hạn. |
| `zip(a$, b$)` | Ghép emission thứ nhất với thứ nhất, thứ hai với thứ hai… | Cặp sự kiện theo thứ tự, không phải bộ lọc “mới nhất”. |
| `switchMap(project)` | Mỗi giá trị ngoài tạo một inner Observable; giá trị ngoài mới **unsubscribe inner cũ**. | Đổi cửa hàng, đổi truy vấn server, yêu cầu “mới nhất thắng”. |
| `startWith(initial)` | Phát giá trị khởi đầu ngay lúc đăng ký, rồi nhận emission thực tế. | Giúp `combineLatest` có dữ liệu ban đầu; biểu diễn `loading`. |
| `distinctUntilChanged(compare)` | Chỉ chuyển giá trị nếu khác giá trị trước theo comparator. | Tránh lọc lại hoặc tải lại khi khóa/bộ lọc thực chất không đổi. |
| `shareReplay({ bufferSize: 1, refCount: true })` | Chia sẻ subscription upstream và replay emission gần nhất cho consumer mới. | Nhiều nơi cùng tiêu thụ một view model, tránh lặp tác vụ khi đang có consumer. |

### 3.1. Vì sao `combineLatest` cần emission khởi đầu?

`combineLatest` **không phát** cho đến khi từng nguồn đầu vào đã phát ít nhất một lần.

```ts
import { combineLatest, Subject, startWith } from 'rxjs';

const remoteCount$ = new Subject<number>();
const localOnlyAvailable$ = new Subject<boolean>();

const values: Array<[number, boolean]> = [];

const sub = combineLatest([
  remoteCount$,
  localOnlyAvailable$.pipe(startWith(false)),
]).subscribe(value => values.push(value));

remoteCount$.next(12);         // [12, false]
localOnlyAvailable$.next(true); // [12, true]

console.log(values); // [[12, false], [12, true]]
sub.unsubscribe();
```

Nếu bỏ `startWith(false)`, lần phát `remoteCount$.next(12)` chưa đủ để tạo output vì `localOnlyAvailable$` chưa phát. Với form Angular, `valueChanges` cũng không tự phát giá trị hiện tại ngay khi subscribe; nếu cần trạng thái đầu tiên, hãy tạo emission từ giá trị form ban đầu. Với remote HTTP, có thể phát một state `loading` khi bắt đầu request.

Không dùng giá trị mặc định giả như danh sách `[]` nếu mục đích là phân biệt “**chưa có dữ liệu**” với “**đã tải xong và kết quả rỗng**”.

### 3.2. `withLatestFrom` không tự phản ứng với thay đổi bộ lọc

```ts
const export$ = exportClick$.pipe(
  withLatestFrom(currentFilters$),
  map(([, filters]) => buildExportCommand(filters)),
);
```

Ví dụ giả định `exportClick$`, `currentFilters$` và `buildExportCommand` đã có sẵn. `export$` chỉ phát khi người dùng bấm xuất. Đổi filter mà chưa bấm xuất sẽ không tạo command; đó là đúng cho hành động, nhưng sai nếu ta dùng nó để giữ bảng dữ liệu **liên tục** đồng bộ với mọi thay đổi filter.

### 3.3. `forkJoin` và nguồn không hoàn tất

`forkJoin` thường không tạo kết quả nếu một nguồn dài hạn như `FormControl.valueChanges` không hoàn tất. Ngay cả khi nguồn HTTP hoàn tất, ghép trực tiếp nó với sự kiện UI bằng `forkJoin` thường khiến trang không hiển thị. Với một luồng trạng thái liên tục, ưu tiên `combineLatest` hoặc dẫn xuất `computed` của Signals.

## 4. Lỗi kiến trúc: ghép kết quả A với lựa chọn B

Giả sử mã có hai stream độc lập:

```ts
// Ví dụ mang tính cảnh báo, không phải giải pháp.
const shopId$ = route.paramMap.pipe(
  map(params => params.get('shopId')),
);

const products$ = someIndependentRemoteCache$;

const view$ = combineLatest([shopId$, products$, filters$]).pipe(
  map(([shopId, products, filters]) => ({
    shopId,
    visible: filterProducts(products, filters),
  })),
);
```

Nếu `shopId$` đã chuyển sang B nhưng `products$` vẫn giữ danh sách A từ cache hoặc response trước, `combineLatest` có thể phát `{ shopId: 'B', visible: productsOfA }`. Đây là **ghép hai phiên bản dữ liệu không cùng ngữ cảnh**.

Một số thiết kế còn gọi API bên trong `subscribe()` trên mỗi sự kiện bộ lọc, dẫn tới request lặp không cần thiết và nhiều subscription lồng nhau:

```ts
// Anti-pattern: filter tại client lại tạo HTTP ở mỗi lần thay đổi.
filters$.subscribe(filters => {
  api.getForShop(currentShopId).subscribe(products => {
    visibleProducts = filterProducts(products, filters);
  });
});
```

Nhược điểm: kết quả HTTP có thể về sai thứ tự, `filters` được chụp ở thời điểm request cũ, khó dọn subscription và trạng thái `loading`/`error` rời rạc.

**Cách thiết kế:** dùng **khóa ngoài** `shopId$` và `switchMap` để tạo một **phạm vi dữ liệu từ xa theo đúng khóa**. Bên trong phạm vi đó, kết hợp remote state của khóa đang xét với bộ lọc local hiện tại. Khi khóa đổi, cả inner subscription cũ bị hủy; inner mới phát trạng thái `loading` ngay.

```mermaid
flowchart TD
    A[Router phát shopId] --> B[switchMap: phạm vi theo shopId]
    B --> C[HTTP của shopId hiện tại]
    C --> D[RemoteState: loading / ready / error]
    E[FormGroup: từ khóa, tồn kho, sort] --> F[Filters$: giá trị hiện tại]
    D --> G[combineLatest trong phạm vi shopId]
    F --> G
    G --> H[Hàm lọc và sắp xếp bất biến]
    H --> I[ViewState duy nhất]
    I --> J[AsyncPipe / toSignal]
    A -. shopId mới .-> K[Hủy inner trước]
    K -.-> B
```

## 5. Mô hình dữ liệu tách biệt nhưng nhất quán

Dùng một kiểu phân biệt trường hợp để tránh nhiều boolean có thể mâu thuẫn:

```ts
export type Product = Readonly<{
  id: string;
  name: string;
  price: number;
  available: boolean;
}>;

export type SortBy = 'name' | 'price';

export type Filters = Readonly<{
  term: string;
  onlyAvailable: boolean;
  sortBy: SortBy;
}>;

export type RemoteState =
  | Readonly<{ status: 'loading' }>
  | Readonly<{ status: 'ready'; products: readonly Product[] }>
  | Readonly<{ status: 'error'; message: string }>;

export type ViewState =
  | Readonly<{ kind: 'missing-shop' }>
  | Readonly<{ kind: 'loading'; shopId: string; filters: Filters }>
  | Readonly<{ kind: 'error'; shopId: string; filters: Filters; message: string }>
  | Readonly<{
      kind: 'ready';
      shopId: string;
      filters: Filters;
      totalProducts: number;
      visible: readonly Product[];
    }>;
```

Khi `kind === 'ready'`, view chắc chắn có `visible` và `totalProducts`. Khi `kind === 'error'`, không giả vờ có danh sách rỗng; khi `kind === 'loading'`, không cần giữ lại kết quả của cửa hàng trước như thể đã thuộc cửa hàng hiện tại. Nếu UX thực sự muốn hiển thị dữ liệu cũ trong lúc refresh, hãy mô hình hóa nó bằng trạng thái riêng như `refreshing` kèm khóa dữ liệu cũ, thay vì dùng ngầm state `ready`.

### 5.1. Hàm lọc thuần: đầu vào bất biến, đầu ra được dẫn xuất

```ts
export function normalizeFilters(input: {
  term: string;
  onlyAvailable: boolean;
  sortBy: SortBy;
}): Filters {
  return {
    term: input.term.trim().toLocaleLowerCase('vi'),
    onlyAvailable: input.onlyAvailable,
    sortBy: input.sortBy,
  };
}

export function sameFilters(a: Filters, b: Filters): boolean {
  return a.term === b.term
    && a.onlyAvailable === b.onlyAvailable
    && a.sortBy === b.sortBy;
}

export function selectVisible(
  products: readonly Product[],
  filters: Filters,
): readonly Product[] {
  const matching = products.filter(product => {
    const matchesTerm = product.name
      .toLocaleLowerCase('vi')
      .includes(filters.term);

    return matchesTerm && (!filters.onlyAvailable || product.available);
  });

  // Array.filter() đã tạo mảng mới, vì vậy sort() không sửa input.
  return matching.sort((a, b) =>
    filters.sortBy === 'price'
      ? a.price - b.price || a.name.localeCompare(b.name, 'vi')
      : a.name.localeCompare(b.name, 'vi'),
  );
}
```

Hai điểm cần bảo vệ:

- `selectVisible` chỉ đọc `products` và từng `Product`. Nó gọi `sort` trên **mảng mới** do `filter` tạo ra. Nếu viết `products.sort(...)`, mọi subscriber đang chia sẻ danh sách gốc có thể bị tác động.
- `sameFilters` so sánh **giá trị đã chuẩn hóa**. Người dùng gõ thêm khoảng trắng cuối hoặc nhập lại cùng từ khóa không nhất thiết làm phát ra view state mới. Nếu chuyển đổi thứ tự giá, bộ lọc mới phải phát và danh sách được tính lại.

Kiểu `Readonly` bảo vệ ở mức kiểm tra kiểu của TypeScript; nó không tự đóng băng payload runtime. Tầng producer phải tránh mutate object nguồn, còn consumer không được chỉnh sửa dữ liệu đã nhận.

## 6. Ví dụ hoàn chỉnh: Angular kết hợp form và API theo khóa

Giả sử Router có tham số `shopId`; API trả **đủ sản phẩm của một cửa hàng** để có thể lọc và sắp xếp tại client. Điều kiện này quan trọng: nếu backend chỉ trả trang đầu của kết quả phân trang, lọc tại client chỉ lọc **trang đã nhận**, không phải toàn bộ kho hàng.

### 6.1. Service nhận dữ liệu từ xa

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class ProductsApi {
  private readonly http = inject(HttpClient);

  getForShop(shopId: string): Observable<readonly Product[]> {
    return this.http.get<readonly Product[]>(
      '/api/shops/' + encodeURIComponent(shopId) + '/products',
    );
  }
}
```

Ứng dụng cần cấu hình `provideHttpClient()` khi khởi tạo. Đường dẫn `/api/shops/.../products` chỉ là contract ví dụ; backend thực tế phải xác nhận schema và quyền truy cập. `Product` từ phần trước là kiểu dữ liệu minh họa cho response đã được ánh xạ/kiểm tra ở ranh giới API.

### 6.2. Component và luồng `view$`

```ts
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { FormControl, FormGroup, ReactiveFormsModule } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { combineLatest, Observable, of } from 'rxjs';
import {
  catchError,
  distinctUntilChanged,
  map,
  shareReplay,
  startWith,
  switchMap,
} from 'rxjs/operators';

// Product, Filters, RemoteState, ViewState, SortBy,
// ProductsApi, normalizeFilters, sameFilters và selectVisible
// được định nghĩa trong cùng feature như các phần trên.

@Component({
  selector: 'app-shop-products',
  standalone: true,
  imports: [AsyncPipe, ReactiveFormsModule],
  template: `
    <section [formGroup]="filterForm">
      <input formControlName="term" placeholder="Lọc theo tên" />
      <label>
        <input type="checkbox" formControlName="onlyAvailable" />
        Chỉ còn hàng
      </label>
      <select formControlName="sortBy">
        <option value="name">Tên</option>
        <option value="price">Giá tăng dần</option>
      </select>
    </section>

    @if (view$ | async; as view) {
      @switch (view.kind) {
        @case ('missing-shop') {
          <p>Chưa có mã cửa hàng hợp lệ.</p>
        }
        @case ('loading') {
          <p>Đang tải cửa hàng {{ view.shopId }}...</p>
        }
        @case ('error') {
          <p>{{ view.message }}</p>
        }
        @case ('ready') {
          <p>{{ view.visible.length }}/{{ view.totalProducts }} sản phẩm.</p>
          @for (product of view.visible; track product.id) {
            <p>{{ product.name }} — {{ product.price }}</p>
          } @empty {
            <p>Không có sản phẩm khớp bộ lọc hiện tại.</p>
          }
        }
      }
    }
  `,
})
export class ShopProductsComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly api = inject(ProductsApi);

  readonly filterForm = new FormGroup({
    term: new FormControl('', { nonNullable: true }),
    onlyAvailable: new FormControl(false, { nonNullable: true }),
    sortBy: new FormControl<SortBy>('name', { nonNullable: true }),
  });

  readonly filters$: Observable<Filters> = this.filterForm.valueChanges.pipe(
    // FormControl.valueChanges không tự phát giá trị ban đầu.
    startWith(this.filterForm.getRawValue()),
    map(() => normalizeFilters(this.filterForm.getRawValue())),
    distinctUntilChanged(sameFilters),
  );

  readonly view$: Observable<ViewState> = this.route.paramMap.pipe(
    map(params => params.get('shopId')),
    distinctUntilChanged(),
    switchMap(shopId => {
      if (!shopId) {
        return of<ViewState>({ kind: 'missing-shop' });
      }

      const remote$: Observable<RemoteState> =
        this.api.getForShop(shopId).pipe(
          map((products): RemoteState => ({
            status: 'ready',
            products,
          })),
          catchError(() => of<RemoteState>({
            status: 'error',
            message: 'Không tải được sản phẩm.',
          })),
          startWith({ status: 'loading' } as RemoteState),
        );

      return combineLatest([remote$, this.filters$]).pipe(
        map(([remote, filters]): ViewState => {
          switch (remote.status) {
            case 'loading':
              return { kind: 'loading', shopId, filters };
            case 'error':
              return {
                kind: 'error',
                shopId,
                filters,
                message: remote.message,
              };
            case 'ready':
              return {
                kind: 'ready',
                shopId,
                filters,
                totalProducts: remote.products.length,
                visible: selectVisible(remote.products, filters),
              };
          }
        }),
      );
    }),
    shareReplay({ bufferSize: 1, refCount: true }),
  );
}
```

Ở đây cả `remote$` và `filters$` đều phát giá trị ban đầu: remote phát `loading`, form phát snapshot hiện tại. Vì vậy, `combineLatest` có thể tạo `ViewState` ngay khi trang có `shopId` hợp lệ.

Nếu form đã được đồng bộ từ URL hoặc state trước đó, cần đảm bảo snapshot khởi đầu được thiết lập **trước lúc đăng ký** hoặc cập nhật form sau đó để phát ra giá trị mới. `getRawValue()` bao gồm cả control bị disable; trong ứng dụng chỉ muốn lấy control đang active, hãy định nghĩa quy tắc thay thế rõ ràng.

### 6.3. Vì sao vị trí `switchMap` quan trọng?

`switchMap` đặt **bên ngoài** hai nguồn trong phạm vi cửa hàng. Khi `shopId` đổi từ A sang B:

1. Subscription inner của A (bao gồm `remote$` và lần đăng ký `filters$` tương ứng) bị hủy.
2. Nếu HTTP của A còn chờ, unsubscribe từ `HttpClient` thường hủy request phía client.
3. Subscription inner mới theo B được tạo; `remote$` của B phát `loading` ngay.
4. `filters$` phát bộ lọc hiện tại từ form, nên loading của B dùng bộ lọc mới nhất.
5. Response của B (nếu thành công) được lọc bằng **bộ lọc còn hiệu lực ngay lúc kết quả đến**.
6. Kết quả đến trễ của A không còn được đưa vào view stream đã chuyển sang B.

Bởi vậy, output `ready` luôn mang `shopId` đúng với request đã tạo dữ liệu. Ngược lại, khi người dùng đổi mỗi `term` hay `onlyAvailable`, **không có `shopId` mới**: `switchMap` không chạy lại, chỉ `combineLatest` và `selectVisible` tính toán view model từ danh sách đang có.

`catchError` nằm **bên trong** request theo cửa hàng: lỗi của A chuyển thành `ViewState.error(A)`; khi sau đó chuyển sang B, luồng router vẫn còn sống để tạo request mới. Nếu để lỗi HTTP phá vỡ toàn bộ observable ngoài cùng, màn hình có thể ngừng phản ứng với việc đổi cửa hàng.

`shareReplay({ bufferSize: 1, refCount: true })` ở ngoài cùng cho phép nhiều consumer đồng thời chia sẻ một subscription của `view$`. Khi consumer cuối cùng rời đi, upstream bị unsubscribe. Trong template này chỉ có một `AsyncPipe`, vì vậy `shareReplay` hữu ích nếu sau này có thêm người đọc nhưng không bắt buộc cho chính template hiện tại. Cache sau hoàn tất và nguồn sống lâu cần được xác định riêng theo lifecycle; không coi `shareReplay` là Store bền vững.

### 6.4. Các bước thực tế

| Mốc | Sự kiện | Remote request | View state |
| --- | --- | --- | --- |
| `t0` | Vào cửa hàng A, form mặc định | Bắt đầu HTTP A | `loading(A, filters=default)` |
| `t1` | Gõ “bàn” trong lúc HTTP A chưa xong | **Không tạo HTTP mới** | `loading(A, filters.term='bàn')` |
| `t2` | HTTP A trả 20 sản phẩm | HTTP A hoàn thành | `ready(A)` với danh sách lọc theo “bàn” mới nhất |
| `t3` | Bật “chỉ còn hàng” | **Không tạo HTTP mới** | `ready(A)` được lọc lại từ 20 sản phẩm |
| `t4` | Chuyển sang B | Bắt đầu HTTP B | `loading(B)`, không hiển thị danh sách A dưới tên B |
| `t5` | HTTP B trả 8 sản phẩm | HTTP B hoàn thành | `ready(B)` với bộ lọc local đang có |

Nếu chuyển sang B **trước `t2`**, HTTP A đang chờ sẽ được unsubscribe tại `t4`. Một request server đã nhận không nhất thiết dừng xử lý khi client unsubscribe; quyền hủy client chỉ đảm bảo kết quả cũ không còn hợp lệ với consumer và thường giải phóng hoạt động mạng phía client.

## 7. Khi nào bộ lọc phải đẩy xuống server?

Bài toán trên dùng **lọc cục bộ**: API tải đủ tập dữ liệu. Khi danh sách hàng trăm nghìn bản ghi, cần phân trang, hoặc quyền xem dữ liệu phụ thuộc truy vấn, phải phân chia lại đầu vào:

- **Server criteria:** tham số làm thay đổi tập dữ liệu mà API cần lấy, như cửa hàng, trang, từ khóa full-text server, bộ lọc bảo mật hoặc điều kiện phân trang.
- **Local presentation filters:** lựa chọn chỉ biến đổi tập kết quả **đã tải hợp lệ**, như sắp xếp nhỏ tại client, ẩn/hiện cột hoặc lọc trong trang đang xem.
- **View state:** chứa khóa/truy vấn thực tế của response; không gắn kết quả server của truy vấn cũ với nhãn truy vấn mới.

Ví dụ khung RxJS khi **từ khóa được xử lý tại server**:

```ts
const serverCriteria$ = combineLatest([
  routeShopId$,
  serverTerm$.pipe(
    debounceTime(250),
    distinctUntilChanged(),
  ),
]);

const remote$ = serverCriteria$.pipe(
  switchMap(([shopId, term]) =>
    api.search(shopId, term).pipe(
      map((products): RemoteSearchState => ({
        status: 'ready',
        shopId,
        term,
        products,
      })),
      catchError(() => of<RemoteSearchState>({
        status: 'error',
        shopId,
        term,
        message: 'Không tìm được dữ liệu.',
      })),
      startWith({
        status: 'loading',
        shopId,
        term,
      } as RemoteSearchState),
    ),
  ),
);
```

Đây là khung minh họa; `routeShopId$`, `serverTerm$`, `api.search` và union `RemoteSearchState` được giả định do feature định nghĩa. Hai nguồn tiêu chí phải phát giá trị đầu để `combineLatest` bắt đầu; với `FormControl.valueChanges`, thường cần `startWith` giá trị đã khởi tạo.

**Điểm chú ý với debounce:** Trong 250 ms khi người dùng đang gõ nhưng tiêu chí mới chưa qua `debounceTime`, request cũ có thể vẫn hoàn tất. Nếu UX đòi hỏi ngay khi gõ là phải xóa hoặc vô hiệu hóa kết quả trước, cần phát tín hiệu invalidation từ input thô (hoặc giữ phiên bản truy vấn và chỉ hiển thị khi khớp), thay vì cho rằng debounce tự hủy request tại lần gõ đầu tiên.

Nếu người dùng thay đổi `sort` mà sort cũng là tham số server, nó phải nằm trong `serverCriteria$`; nếu sort chỉ áp dụng cho các dòng đã tải và backend tuyên bố bộ dữ liệu hoàn chỉnh, mới hợp lý để sort local. **Không dùng filter local để suy ra tổng số bản ghi trên server** khi dữ liệu đang được phân trang: total từ backend và số hiển thị trên trang là hai đại lượng khác nhau.

## 8. Một mô hình kết quả nhất quán về thời gian

`combineLatest` luôn lấy giá trị **mới nhất từ từng nguồn tại thời điểm emission**, nhưng nó không tự đảm bảo các giá trị thuộc cùng một phiên bản nghiệp vụ. Chúng ta phải đưa **khóa tương quan** vào model.

Giả sử tách remote và route thành các stream độc lập, dùng cache data có `shopId`:

```ts
type ShopPayload = Readonly<{
  shopId: string;
  products: readonly Product[];
}>;

// Nếu buộc phải kết hợp các luồng độc lập, kiểm tra khóa trước khi
// cho phép trạng thái ready xuất hiện.
const correlated$ = combineLatest([currentShopId$, cachedPayload$]).pipe(
  map(([shopId, payload]) =>
    payload.shopId === shopId
      ? { kind: 'ready' as const, shopId, products: payload.products }
      : { kind: 'loading' as const, shopId },
  ),
);
```

Đoạn này giả định `currentShopId$` và `cachedPayload$` có emission khởi đầu theo contract. Nó minh họa **kiểm tra khóa**, chưa thay thế logic hủy request, lỗi hoặc phiên bản refresh khi hai request có cùng shopId. Nếu một shop được refresh nhiều lần, có thể cần `requestId`/sequence để nhận diện kết quả mới nhất ngay cả khi `shopId` không đổi.

Khi thay đổi filter local cùng lúc với response HTTP, `combineLatest` có thể tạo một vài emission trung gian theo thứ tự sự kiện. Hành vi đó bình thường với stream phản ứng. Nếu nghiệp vụ cần một phép cập nhật nguyên tử nhiều trường, hãy gom thay đổi vào một action/reducer hoặc một snapshot state do một producer sở hữu; đừng giả định `combineLatest` tạo transaction.

### 8.1. Có nên giữ dữ liệu trong lúc loading?

Có hai lựa chọn UX hợp lệ nhưng cần biểu diễn rõ:

| Chính sách | View model | Lưu ý |
| --- | --- | --- |
| **Clear while loading** | `loading(shopId)`, không hiển thị dữ liệu từ khóa cũ | Đơn giản, ngăn nhầm cửa hàng; dùng trong ví dụ chính. |
| **Stale while revalidating** | `refreshing({ requestedShopId, previousData, previousShopId })` | Phải ghi rõ dữ liệu đang hiển thị thuộc khóa cũ; thao tác trên dữ liệu cũ có thể cần bị khóa. |

Không đặt `status = 'ready'` với dữ liệu A rồi thay label thành B trước khi B trả về. Mọi dòng hiển thị cần có **nguồn gốc rõ ràng** và phù hợp với trạng thái tương ứng.

## 9. Angular Signals: `computed` kết hợp đầu vào đồng bộ

Nếu backend state đã được cung cấp dưới dạng Signal với vòng đời rõ, việc lọc cục bộ có thể dùng `computed`:

```ts
import { Injectable, computed, signal } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class ProductsState {
  private readonly remoteState = signal<RemoteState>({
    status: 'loading',
  });
  private readonly filtersState = signal<Filters>({
    term: '',
    onlyAvailable: false,
    sortBy: 'name',
  });

  readonly remote = this.remoteState.asReadonly();
  readonly filters = this.filtersState.asReadonly();

  readonly visible = computed(() => {
    const remote = this.remote();
    if (remote.status !== 'ready') {
      return [] as readonly Product[];
    }
    return selectVisible(remote.products, this.filters());
  });

  updateFilters(filters: Filters): void {
    this.filtersState.set(filters);
  }

  // Hàm này chỉ minh họa cập nhật sau khi dữ liệu đã được xác thực.
  acceptRemote(products: readonly Product[]): void {
    this.remoteState.set({ status: 'ready', products });
  }
}
```

Ở đây `computed` kết hợp **hai giá trị đồng bộ hiện tại** và tính lại khi dependency thay đổi. Khi gọi API thật, cần một producer/Effect chịu trách nhiệm đưa state `loading`, `ready` hoặc `error` vào `remoteState` và **gắn đúng khóa hoặc requestId** để tránh chấp nhận kết quả của request cũ. Không đặt lệnh HTTP bất đồng bộ trực tiếp bên trong `computed`.

Một cách khác là giữ toàn bộ ví dụ RxJS ở mục 6 và chỉ chuyển `view$` sang signal tại component:

```ts
import { toSignal } from '@angular/core/rxjs-interop';

// Trong field initializer của component có injection context:
readonly view = toSignal(this.view$, { initialValue: null });

// Template dùng view() và xử lý null trước khi có emission.
```

`toSignal` subscribe ngay khi được tạo và mặc định cleanup cùng injection context. Không vừa tạo `toSignal(view$)` vừa thêm nhiều `AsyncPipe` trên một cold stream nếu không chủ động quản lý chia sẻ và vòng đời subscription. Mục tiêu là **một nguồn sự thật, nhiều phép dẫn xuất**, không phải sao chép dữ liệu liên tục qua nhiều kho trạng thái.

## 10. Khi trạng thái thuộc NgRx Store

Nếu ứng dụng đã dùng NgRx, nguồn sự thật của dữ liệu từ xa có thể là feature Store; filter UI có thể được lưu trong Store nếu nhiều màn hình cần chia sẻ, hoặc giữ local trong component nếu chỉ một màn hình cần. Tránh duy trì hai bản sao độc lập của cùng filter.

Với Store quản lý cả hai nguồn:

```ts
// Các selector ví dụ do feature NgRx cung cấp:
const remoteState$ = this.store.select(selectShopRemoteState);
const filters$ = this.store.select(selectProductFilters);

readonly view$ = combineLatest([remoteState$, filters$]).pipe(
  map(([remote, filters]) => projectShopView(remote, filters)),
  distinctUntilChanged(viewStateEquals),
);
```

Các tên `selectShopRemoteState`, `selectProductFilters`, `projectShopView` và `viewStateEquals` được giả định định nghĩa trong feature; `projectShopView` phải là hàm thuần, giữ nguyên payload đầu vào và kiểm tra `shopId`/request key. Thay vì ghép selector bằng `combineLatest` ngay ở component, cũng có thể dùng `createSelector` kết hợp hai selector thành một derived selector memoized.

Về async, component dispatch action như `shopOpened({ shopId })`; Effect dùng `switchMap` cho request mà chỉ kết quả mới nhất được phép thay thế; reducer nhận `loadStarted`, `loadSucceeded`, `loadFailed` và ghi state kèm khóa. Khi rời feature, nếu Effect còn chạy ở scope rộng, cần action hủy hoặc quy tắc lifecycle phù hợp. Component chỉ đọc selector thông qua `AsyncPipe` hoặc `store.selectSignal(...)`. Việc đổi filter client có thể dispatch `filterChanged` rồi selector tính lại danh sách từ state đã có mà không tạo HTTP.

**Vấn đề tương quan vẫn còn:** selector combine thuần không tự biết payload A có thuộc route B hay không nếu store không ghi khóa. Tính nhất quán phải được thiết kế ở action, effect, reducer và view model.

## 11. Kiểm thử: trạng thái, hủy request và không gọi HTTP dư

Kiểm thử nên xác nhận kết quả theo thời điểm; chỉ kiểm tra danh sách cuối cùng có thể bỏ sót một trạng thái trung gian sai.

### 11.1. Hàm lọc không mutate đầu vào

```ts
describe('selectVisible', () => {
  it('lọc và sắp xếp trên mảng mới, giữ nguyên dữ liệu gốc', () => {
    const products: readonly Product[] = Object.freeze([
      Object.freeze({ id: 'p2', name: 'Chuột', price: 40, available: true }),
      Object.freeze({ id: 'p1', name: 'Bàn phím', price: 100, available: false }),
      Object.freeze({ id: 'p3', name: 'Bàn làm việc', price: 300, available: true }),
    ]);

    const visible = selectVisible(products, {
      term: 'bàn',
      onlyAvailable: false,
      sortBy: 'price',
    });

    expect(visible.map(p => p.id)).toEqual(['p1', 'p3']);
    expect(products.map(p => p.id)).toEqual(['p2', 'p1', 'p3']);
    expect(visible).not.toBe(products);
  });

  it('phân biệt kết quả lọc rỗng với lỗi mạng', () => {
    const products: readonly Product[] = [
      { id: 'p1', name: 'Chuột', price: 40, available: true },
    ];

    expect(selectVisible(products, {
      term: 'không có',
      onlyAvailable: false,
      sortBy: 'name',
    })).toEqual([]);
    // [] là kết quả hợp lệ của hàm lọc, không phải RemoteState.error.
  });
});
```

`Object.freeze` trong test giúp phát hiện sớm một số thao tác sửa mảng hoặc phần tử tại chỗ. Freeze ở đây chỉ một cấp đối với mỗi `Product` minh họa; với model lồng sâu, cần chiến lược bảo vệ các cấp có thể bị mutate.

### 11.2. Kiểm thử Angular HTTP: A đang chờ, chuyển sang B

Ví dụ dưới giả định component và API ở mục 6 được cấu hình trong project Angular có Jasmine:

```ts
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { ActivatedRoute, convertToParamMap, ParamMap } from '@angular/router';
import { Subject } from 'rxjs';

describe('ShopProductsComponent', () => {
  let routeParams$: Subject<ParamMap>;
  let fixture: ComponentFixture<ShopProductsComponent>;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    routeParams$ = new Subject<ParamMap>();
    TestBed.configureTestingModule({
      imports: [ShopProductsComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        {
          provide: ActivatedRoute,
          useValue: { paramMap: routeParams$.asObservable() },
        },
      ],
    });

    fixture = TestBed.createComponent(ShopProductsComponent);
    httpMock = TestBed.inject(HttpTestingController);
    fixture.detectChanges(); // AsyncPipe bắt đầu subscribe view$.
  });

  afterEach(() => {
    fixture.destroy();
    httpMock.verify();
  });

  it('hủy A, bắt đầu B và không hiển thị A dưới khóa B', () => {
    routeParams$.next(convertToParamMap({ shopId: 'A' }));
    fixture.detectChanges();

    const requestA = httpMock.expectOne('/api/shops/A/products');

    routeParams$.next(convertToParamMap({ shopId: 'B' }));
    fixture.detectChanges();

    expect(requestA.cancelled).toBeTrue();
    const requestB = httpMock.expectOne('/api/shops/B/products');

    expect(fixture.nativeElement.textContent).toContain('Đang tải cửa hàng B');
    requestB.flush([
      { id: 'b1', name: 'Sản phẩm của B', price: 90, available: true },
    ]);
    fixture.detectChanges();

    const text = fixture.nativeElement.textContent as string;
    expect(text).toContain('Sản phẩm của B');
    expect(text).not.toContain('Đang tải cửa hàng A');
  });
});
```

Test chứng minh request A được unsubscribe tại client và UI sau cùng thuộc B. Nó không chứng minh server đã hoàn tác request A: server có thể đã nhận và xử lý tác vụ trước khi client hủy.

### 11.3. Thay bộ lọc cục bộ không gửi thêm HTTP

Bổ sung trong cùng `describe` trên:

```ts
it('thay local filter chỉ tính lại view từ dữ liệu đã tải', () => {
  routeParams$.next(convertToParamMap({ shopId: 'A' }));
  fixture.detectChanges();

  const request = httpMock.expectOne('/api/shops/A/products');
  request.flush([
    { id: 'p1', name: 'Bàn phím', price: 100, available: true },
    { id: 'p2', name: 'Chuột', price: 40, available: true },
  ]);
  fixture.detectChanges();

  fixture.componentInstance.filterForm.controls.term.setValue('bàn');
  fixture.detectChanges();

  const text = fixture.nativeElement.textContent as string;
  expect(text).toContain('Bàn phím');
  expect(text).not.toContain('Chuột');

  // Không có request mới khi chỉ đổi filter client.
  httpMock.expectNone('/api/shops/A/products');
});
```

Đây là một hợp đồng hữu ích khi review: thay `term`, checkbox hoặc sort **không** trigger HTTP nếu đặc tả định nghĩa chúng là bộ lọc local.

### 11.4. Ma trận trạng thái cần kiểm tra

| Tình huống | Hành vi mong đợi |
| --- | --- |
| Route chưa có `shopId` | `missing-shop`; không gửi HTTP. |
| Vào A, chưa có response | `loading(A)`; không hiển thị `ready` của ngữ cảnh khác. |
| Đổi filter trong lúc A đang tải | Vẫn `loading(A)`, giữ bộ lọc mới; không gửi thêm request A. |
| A trả response thành công rỗng | `ready(A, visible=[])`; hiển thị thông báo không có sản phẩm, không phải lỗi. |
| A trả lỗi | `error(A)`; đổi sang B vẫn cho phép bắt đầu request B. |
| A đang tải, chuyển B | Request A bị hủy phía client; không có `ready(A)` phát sau khi đã chuyển B. |
| Thay sort sau khi B thành công | Tính lại thứ tự từ danh sách B; không mutate dữ liệu response. |
| Hủy component giữa request | `AsyncPipe` ngừng subscription; request đang chờ bị hủy nếu transport hỗ trợ. |
| Nhiều consumer cùng đọc `view$` | Upstream được chia sẻ theo cấu hình `shareReplay`; không phát sinh request bất ngờ. |
| Response của cùng một khóa nhưng phiên request cũ | Nếu có refresh đồng thời, requestId hoặc chính sách `switchMap` phải ngăn kết quả cũ ghi đè. |

Test thời gian phức tạp có thể dùng `TestScheduler` với marble test để xác định chính xác thứ tự emissions. Nên kiểm tra riêng thao tác **hủy nguồn** và thao tác **tính view model** vì hai lớp có invariant khác nhau.

## 12. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Kết hợp `shopId$` mới với một cache products không mang khóa | Dữ liệu A bị gắn nhãn B. | Keyed remote state hoặc `switchMap` theo shopId, có trạng thái loading khi đổi khóa. |
| Dùng `combineLatest` nhưng một `valueChanges` chưa từng emit | UI không có view state ban đầu. | `startWith` với giá trị form hiện tại; remote có state loading. |
| Dùng `forkJoin` cho form sống lâu | Luồng có thể không bao giờ emit vì form không complete. | `combineLatest`/`computed` cho trạng thái liên tục. |
| Dùng `withLatestFrom` để render bảng liên tục | Đổi filter không cập nhật UI nếu nguồn chính không emit. | `combineLatest` cho bảng, `withLatestFrom` cho thao tác kích hoạt theo event. |
| Gọi API trong `subscribe` của từng filter | Request trùng, race, khó dọn subscription. | Phân chia server criteria và client filters; dùng higher-order operator theo ý nghĩa. |
| `catchError` ngoài toàn bộ chuỗi route | Một lỗi có thể kết thúc phản ứng với shopId mới. | Bắt lỗi trong inner request, chuyển lỗi thành state. |
| Coi `[]` là cả loading, error và ready-empty | UI mất thông tin lỗi và tiến trình. | Union state phân biệt các trường hợp. |
| `sort` trực tiếp mảng response trong `map` | Mutate dữ liệu dùng chung giữa subscriber. | Tạo mảng mới rồi sort, dùng DTO immutable. |
| Chỉ dùng `takeUntilDestroyed` mà tưởng đã hủy request khi đổi shop | Request cũ vẫn còn trong lúc component sống. | `switchMap` cho đổi khóa, cleanup theo destroy cho toàn chuỗi. |
| Dùng `shareReplay` như state store mặc định | Cache/vòng đời có thể lệch nhu cầu sản phẩm. | Xác định thời hạn cache, ownership, refCount và refresh rõ ràng. |
| Tính filter local cho tập server phân trang rồi ghi “tổng kết quả” | Số lượng hiển thị không đại diện toàn bộ backend. | Tách tổng từ server và số mục hiển thị trong tập đã tải. |
| Dùng `switchMap` cho mọi lệnh ghi bất đồng bộ | Hủy subscription không bảo đảm hoàn tác thao tác server. | Chọn chiến lược `concatMap`, `exhaustMap` hoặc idempotency theo nghiệp vụ. |

## 13. Bài thực hành: danh sách kho của hai chi nhánh

Một dashboard Angular xem sản phẩm của chi nhánh `north` hoặc `south`. Bộ lọc UI gồm `term`, checkbox `onlyAvailable` và `sortBy = name | price`. Mỗi lần đổi chi nhánh, API tải lại **toàn bộ danh sách của chi nhánh đó**; đổi bộ lọc local không gọi API.

Dữ liệu trả thành công cho `north` (giá là đơn vị minh họa thống nhất):

| id | name | price | available |
| --- | --- | ---: | --- |
| `N-01` | Bàn phím | 120 | true |
| `N-02` | Chuột | 75 | true |
| `N-03` | Bàn nâng | 300 | false |
| `N-04` | Màn hình | 500 | true |

Dữ liệu cho `south`:

| id | name | price | available |
| --- | --- | ---: | --- |
| `S-01` | Bàn gấp | 160 | true |
| `S-02` | Bàn làm việc | 450 | false |
| `S-03` | Ghế | 200 | true |

Các request của hai chi nhánh là **hai tác vụ độc lập theo ngữ cảnh**. Không cộng gộp danh sách north và south thành một tập dữ liệu.

**Yêu cầu thực hành:**

1. Vẽ đường dữ liệu từ `shopId$`, `filterForm.valueChanges`, HTTP tới `ViewState`. Ghi rõ điểm phát initial value và điểm hủy request khi shopId đổi.
2. Viết `selectVisible(products, filters)` không mutate input. Với `north`, `term='bàn'`, `onlyAvailable=true` và `sortBy='price'`, xác định danh sách hiển thị. Với `south` và cùng bộ lọc, xác định danh sách hiển thị.
3. Nêu chính xác state khi người dùng đổi từ north sang south trước khi north trả dữ liệu; giải thích vì sao không thể hiển thị sản phẩm north dưới label south.
4. Nêu trường hợp HTTP south trả lỗi rồi người dùng đổi lại north: luồng có tiếp tục tải hay đã hoàn tất? Đặt `catchError` ở vị trí phù hợp.
5. Viết ít nhất bốn kiểm thử: initial loading, thay local filter không thêm HTTP, đổi chi nhánh hủy request cũ, trả response rỗng khác lỗi.
6. Mở rộng thiết kế cho API phân trang server: chọn filter nào phải trở thành server criteria và mô tả sự khác nhau giữa `visible.length` với tổng số dòng từ backend.

### Gợi ý tự đối chiếu

Với `north` và bộ lọc trên, chỉ còn **N-01 (Bàn phím, 120)**; N-03 bị loại vì `available=false`. Với `south`, chỉ còn **S-01 (Bàn gấp, 160)**; S-02 bị loại vì hết hàng. Hai kết quả không được trộn. `combineLatest` nên dùng bộ lọc mới nhất khi remote state hiện tại thay đổi; `switchMap` hủy request không còn hợp lệ khi chi nhánh đổi. Trạng thái `loading` và `error` phải được biểu diễn riêng, không nhập vào danh sách rỗng `ready([])`. Khi có phân trang, việc lọc client chỉ áp dụng cho trang đã nhận; nếu yêu cầu lọc toàn kho, chuyển điều kiện đó thành tham số server.

## 14. Checklist review mô hình kết hợp luồng

- [ ] Đã xác định rõ nguồn sự thật của ngữ cảnh, bộ lọc UI và dữ liệu từ xa.
- [ ] Mọi nguồn đầu vào cho `combineLatest` đều có emission ban đầu khi cần hiển thị ngay.
- [ ] Kết quả từ xa gắn với khóa ngữ cảnh/requestId; không kết hợp nhầm dữ liệu cũ với label mới.
- [ ] `switchMap` hoặc cơ chế tương đương hủy/loại bỏ tác vụ không còn hợp lệ.
- [ ] Đổi filter local không gọi HTTP nếu backend đã trả đủ tập cần lọc.
- [ ] Không dùng filter client để suy ra toàn bộ dữ liệu server khi có phân trang.
- [ ] State `loading`, `ready`, `error` và thiếu khóa được phân biệt bằng kiểu rõ ràng.
- [ ] Phép lọc và sắp xếp không mutate dữ liệu source hoặc cache dùng chung.
- [ ] Lỗi một request không làm mất khả năng nhận ngữ cảnh và request tiếp theo.
- [ ] `AsyncPipe`/`toSignal`/NgRx selector có chủ subscription và vòng đời rõ ràng.
- [ ] Có kiểm thử phản ứng tức thời với bộ lọc, đến trễ của HTTP, hủy request, trạng thái lỗi và danh sách rỗng.

**Ghi nhớ:** Bộ lọc đồng bộ thay đổi nhanh và remote response đến chậm, nhưng màn hình chỉ nên có **một sự thật hiển thị**: dữ liệu thuộc đúng khóa, được biến đổi bằng bộ lọc hiện tại, với trạng thái tải/lỗi rõ ràng. `combineLatest` giải quyết “giá trị mới nhất của các nguồn”, `switchMap` giải quyết “yêu cầu nào còn hiệu lực”, còn hàm projection bất biến bảo đảm các subscriber không sửa lẫn dữ liệu của nhau.
