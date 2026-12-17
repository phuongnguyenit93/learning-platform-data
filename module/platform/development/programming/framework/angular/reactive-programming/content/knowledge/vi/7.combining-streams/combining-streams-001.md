# combineLatest và yêu cầu mỗi nguồn có giá trị ban đầu

Một màn hình Angular hiển thị danh sách sản phẩm theo **từ khóa**, **trạng thái còn hàng** và **danh sách tải từ API**. Khi người dùng đổi một bộ lọc, giao diện cần tính lại danh sách theo giá trị mới nhất của tất cả đầu vào. RxJS cung cấp `combineLatest` đúng cho nhu cầu này, nhưng có một điều kiện dễ bị bỏ qua: **`combineLatest` không phát kết quả cho đến khi từng nguồn đầu vào đã phát ít nhất một giá trị**.

Điều kiện đó làm phát sinh lỗi rất thực tế. `FormControl` đã có `value` nhưng `valueChanges` vẫn chưa phát, nên kết hợp với HTTP có thể khiến giao diện chờ mãi cho tới lần tương tác đầu tiên. Một nguồn `EMPTY` hoàn tất trước khi phát còn khiến cả kết quả kết hợp hoàn tất mà không phát giá trị nào.

Bài học nằm trong chương **Kết hợp luồng** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và sự kiện Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát subscription, hủy request cũ và kiểm thử chuyển đổi trạng thái. Mục tiêu của bài là hiểu chính xác **rào chắn giá trị đầu tiên** (*initial emission barrier*) của `combineLatest` và thiết kế nguồn đầu vào có trạng thái ban đầu hợp lệ.

Sau bài này, bạn có thể giải thích thời điểm `combineLatest` phát dữ liệu, xử lý đầu vào chưa từng `next`, xây dựng pipeline Angular có `startWith`/`BehaviorSubject`, phân biệt với `forkJoin` và `withLatestFrom`, đồng thời viết kiểm thử cho các tình huống rỗng, lỗi và thay đổi nhanh.

## 1. combineLatest giải quyết bài toán gì?

Giả sử có hai nguồn:

- `quantity$` phát số lượng sản phẩm người dùng chọn.
- `price$` phát đơn giá mới nhất từ trạng thái ứng dụng.

Tổng tiền hiển thị phải là **số lượng mới nhất nhân với giá mới nhất**. Mỗi khi một nguồn thay đổi, tổng tiền được tính lại dựa trên giá trị gần nhất đã biết của nguồn còn lại.

~~~typescript
import { Subject, combineLatest, map } from 'rxjs';

const quantity$ = new Subject<number>();
const price$ = new Subject<number>();

const total$ = combineLatest([quantity$, price$]).pipe(
  map(([quantity, price]) => quantity * price)
);

const subscription = total$.subscribe((total) => {
  console.log('Tổng tiền:', total);
});

quantity$.next(2); // Chưa có kết quả: price$ chưa từng phát.
price$.next(100);  // Tổng tiền: 200.
quantity$.next(3); // Tổng tiền: 300.
price$.next(120);  // Tổng tiền: 360.

subscription.unsubscribe();
quantity$.complete();
price$.complete();
~~~

`combineLatest([quantity$, price$])` giữ giá trị gần nhất **cho từng nguồn**. Nó không yêu cầu các nguồn phát cùng thời điểm và cũng không cần chúng cùng tốc độ. Sau khi mỗi nguồn đã phát lần đầu, **bất cứ nguồn nào phát tiếp** đều có thể tạo một giá trị kết hợp mới.

Hãy hình dung:

~~~text
Thời gian  t0     t1     t2     t3     t4     t5
quantity$  -      2      -      3      -      -
price$     -      -     100     -     120     -
combined   -      -   [2,100] [3,100] [3,120] -

Ở t1: đã có quantity=2 nhưng chưa có price nên KHÔNG phát.
Ở t2: có đủ hai giá trị lần đầu, phát [2,100].
Ở t3 và t4: chỉ một nguồn thay đổi cũng tạo tổ hợp mới.
~~~

**Điều kiện then chốt:** để phát một giá trị kết hợp có đủ vị trí, RxJS phải biết **giá trị gần nhất của mọi nguồn đầu vào**. Khi một nguồn chưa từng phát, không có gì để đặt vào vị trí của nguồn đó.

## 2. Có giá trị trong form khác với đã phát trên valueChanges

Một `FormControl` Angular có thể đã giữ dữ liệu khởi tạo:

~~~typescript
import { FormControl } from '@angular/forms';

const query = new FormControl('angular', { nonNullable: true });

console.log(query.value); // "angular"
~~~

Tuy nhiên, `query.valueChanges` không được bảo đảm tự phát lại giá trị hiện tại khi một consumer subscribe. Nó chủ yếu phát **các lần thay đổi** theo hợp đồng của Angular Forms. Vì thế, đoạn code sau có thể chưa phát gì:

~~~typescript
import { combineLatest, of } from 'rxjs';

const query = new FormControl('angular', { nonNullable: true });
const products$ = of(['Angular Guide', 'RxJS Reference']);

const filtered$ = combineLatest([
  products$,
  query.valueChanges,
]);

filtered$.subscribe(([products, value]) => {
  console.log(value, products);
});

// Chưa có console.log ở thời điểm subscribe,
// vì query.valueChanges chưa có lần phát nào.
~~~

`products$` đã phát mảng và complete, nhưng `combineLatest` vẫn chờ từ khóa của `valueChanges`. Nếu người dùng không thay đổi ô tìm kiếm thì việc chờ có thể kéo dài trong toàn bộ vòng đời màn hình.

Đây là một loại “giao diện trắng” dễ nhầm với lỗi HTTP: request đã thành công, không có exception, nhưng pipeline cuối cùng **chưa đáp ứng điều kiện phát đầu tiên**.

Bảng sau phân biệt một số nguồn thường gặp:

| Nguồn | Có giá trị sẵn lúc tạo? | Đảm bảo phát khi subscribe? | Ảnh hưởng tới `combineLatest` |
|---|---|---|---|
| `of(1)` | Có dữ liệu khai báo | Có, phát đồng bộ | Hoàn thành điều kiện đầu tiên |
| `BehaviorSubject(0)` đang hoạt động | Có giá trị khởi tạo | Có, phát current value | Hoàn thành điều kiện đầu tiên |
| `Subject()` chưa gọi `next` | Chưa | Không | Kết quả phải chờ |
| `FormControl.valueChanges` | Control có thể có `value` | Không tự replay `value` hiện tại | Kết quả có thể chờ đến lần đổi |
| `HttpClient.get()` thông thường | Chưa có response | Phát khi request hoàn thành thành công | Kết quả chờ HTTP, hoặc gặp nhánh lỗi |
| `NEVER` | Không | Không bao giờ | Kết quả không phát và không tự complete |
| `EMPTY` | Không | Chỉ complete, không phát | Kết quả không thể phát tổ hợp |
| `signal(0)` | Có trạng thái hiện tại | Signal không phải Observable | Cần interop nếu dùng cùng RxJS |

**Không phải mọi nguồn đều cần `startWith`.** Chỉ cần bảo đảm mỗi đầu vào **có ít nhất một emission** trước khi kỳ vọng kết quả đầu tiên; cơ chế đáp ứng điều kiện này phụ thuộc hợp đồng từng nguồn.

## 3. Cách 1: startWith cung cấp giá trị khởi đầu

Toán tử `startWith(initialValue)` phát giá trị được cung cấp khi có subscriber mới, **trước** các emission từ nguồn phía sau. Với Angular Forms, giá trị khởi đầu hợp lý thường chính là `control.value`.

~~~typescript
import { FormControl } from '@angular/forms';
import { combineLatest, map, of, startWith } from 'rxjs';

const query = new FormControl('angular', { nonNullable: true });

const products$ = of([
  { id: 1, name: 'Angular Guide' },
  { id: 2, name: 'RxJS Reference' },
]);

const visibleProducts$ = combineLatest([
  products$,
  query.valueChanges.pipe(startWith(query.value)),
]).pipe(
  map(([products, text]) => {
    const normalized = text.trim().toLowerCase();
    return products.filter((product) =>
      product.name.toLowerCase().includes(normalized)
    );
  })
);

visibleProducts$.subscribe(console.log);
// Phát ngay một mảng chứa "Angular Guide", dù chưa gõ lần nào.
~~~

`startWith(query.value)` làm cho nguồn filter **có emission tại lúc subscribe**. Lúc này `of(products)` cũng phát đồng bộ, nên `combineLatest` có đầy đủ hai giá trị và tạo kết quả đầu tiên ngay.

Lưu ý thời điểm lấy `query.value`: trong biểu thức trên, tham số của `startWith` được tính **lúc xây dựng pipeline**. Nếu bạn giữ Observable để subscribe sau rất lâu, trong lúc đó `query.value` đã đổi bằng `setValue(..., { emitEvent: false })`, giá trị seed có thể cũ.

Khi cần lấy giá trị **tại thời điểm mỗi subscription bắt đầu**, có thể dùng `defer`:

~~~typescript
import { defer, startWith } from 'rxjs';

const query$ = defer(() =>
  query.valueChanges.pipe(startWith(query.value))
);
~~~

`defer` chạy hàm tạo Observable mỗi lần subscribe, từ đó chụp `query.value` tại đúng thời điểm subscription của consumer đó. Đổi lại, vẫn cần hiểu `setValue(..., { emitEvent: false })` cố ý không phát `valueChanges`; seed không thay thế cơ chế đồng bộ khi code có chủ đích tắt emission.

### Không dùng giá trị khởi đầu giả làm dữ liệu thật

`startWith(0)` hợp lý nếu đơn giá hay số lượng thật sự bắt đầu bằng 0. Nhưng với dữ liệu người dùng chưa đăng nhập, khởi tạo `userId = ''` có thể bị hiểu nhầm là tài khoản rỗng hợp lệ. Với HTTP chưa tải, `startWith([])` có thể khiến UI kết luận “không có sản phẩm” trước khi có response.

Nên dùng mô hình trạng thái:

~~~typescript
type LoadState<T> =
  | { status: 'loading' }
  | { status: 'success'; value: T }
  | { status: 'error'; message: string };
~~~

Sau đó khởi đầu bằng `{ status: 'loading' }` và chỉ hiển thị trạng thái dữ liệu rỗng khi đã có `success` thật sự.

## 4. Cách 2: BehaviorSubject lưu current value

`BehaviorSubject<T>` bắt buộc có giá trị khởi tạo và phát **current value** đồng bộ cho subscriber mới khi đang hoạt động. Đây là lựa chọn tự nhiên nếu một service cần sở hữu trạng thái thay đổi nhiều lần mà các consumer RxJS mới phải biết ngay trạng thái hiện tại.

~~~typescript
import { BehaviorSubject, combineLatest, map } from 'rxjs';

const quantity$ = new BehaviorSubject<number>(1);
const price$ = new BehaviorSubject<number>(150_000);

const total$ = combineLatest([quantity$, price$]).pipe(
  map(([quantity, price]) => quantity * price)
);

const subscription = total$.subscribe((total) => {
  console.log(total); // 150000 ngay khi subscribe.
});

quantity$.next(2); // 300000.
price$.next(120_000); // 240000.

subscription.unsubscribe();
quantity$.complete();
price$.complete();
~~~

So với `Subject` thuần túy, không phải chờ một lời gọi `next` sau subscription để có tổ hợp đầu tiên. Dù vậy, `BehaviorSubject` **không biến một dữ liệu chưa biết thành dữ liệu hợp lệ**: giá trị ban đầu vẫn phải phản ánh sự thật nghiệp vụ hoặc dùng trạng thái `idle/loading/unknown` rõ ràng.

Một service Angular nên giữ quyền ghi ở bên trong:

~~~typescript
import { Injectable } from '@angular/core';
import { BehaviorSubject } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class CurrencySettings {
  private readonly currencySubject =
    new BehaviorSubject<'VND' | 'USD'>('VND');

  readonly currency$ = this.currencySubject.asObservable();

  changeCurrency(currency: 'VND' | 'USD'): void {
    this.currencySubject.next(currency);
  }
}
~~~

Consumer có thể dùng `currency$` trong `combineLatest` nhưng không được gọi `next` trực tiếp, giúp duy trì một nguồn trạng thái rõ trách nhiệm.

**Các phương án khác:** `of(initial)` phù hợp nguồn hữu hạn không thay đổi; `ReplaySubject(1)` có thể phát lại giá trị cuối cho subscriber đến muộn sau khi đã từng có emission, nhưng **không tự cung cấp giá trị ban đầu** khi chưa ai phát `next`. `shareReplay(1)` cũng không tạo ra dữ liệu trước lần phát đầu của nguồn, nên không phải cách sửa chung cho một `valueChanges` chưa phát.

## 5. Theo dõi chính xác trình tự phát của nhiều nguồn

Ví dụ ba nguồn có tốc độ khác nhau:

~~~typescript
import { Subject, combineLatest } from 'rxjs';

const a$ = new Subject<string>();
const b$ = new Subject<number>();
const c$ = new Subject<boolean>();

const subscription = combineLatest([a$, b$, c$]).subscribe({
  next: ([a, b, c]) => console.log({ a, b, c }),
  complete: () => console.log('complete'),
});

a$.next('A1');     // Chưa phát.
a$.next('A2');     // Chưa phát: chỉ ghi nhớ A2.
b$.next(1);        // Chưa phát: chưa có c.
c$.next(false);    // Phát { a: 'A2', b: 1, c: false }.
b$.next(2);        // Phát { a: 'A2', b: 2, c: false }.
c$.next(true);     // Phát { a: 'A2', b: 2, c: true }.

subscription.unsubscribe();
a$.complete();
b$.complete();
c$.complete();
~~~

Trước khi đủ mọi nguồn, `combineLatest` vẫn cập nhật giá trị ghi nhớ của các nguồn đã có emission. **Khi nguồn cuối cùng phát lần đầu**, output dùng *giá trị mới nhất lúc ấy* của tất cả nguồn; nó không phát lại mọi tổ hợp trung gian bị thiếu đầu vào.

| Bước | A gần nhất | B gần nhất | C gần nhất | Output |
|---|---|---|---|---|
| A phát `A1` | A1 | Chưa có | Chưa có | Chưa phát |
| A phát `A2` | A2 | Chưa có | Chưa có | Chưa phát |
| B phát `1` | A2 | 1 | Chưa có | Chưa phát |
| C phát `false` | A2 | 1 | false | `[A2, 1, false]` |
| B phát `2` | A2 | 2 | false | `[A2, 2, false]` |
| C phát `true` | A2 | 2 | true | `[A2, 2, true]` |

Vì vậy, `combineLatest` thích hợp cho **tổng hợp state mới nhất**. Nếu yêu cầu là bảo đảm xử lý *mỗi sự kiện* của một nguồn, kể cả khi nguồn khác chưa có dữ liệu, phải mô hình hóa điều kiện đó hoặc dùng cơ chế phối hợp khác; không nên hiểu `combineLatest` là hàng đợi lưu mọi sự kiện.

## 6. Ví dụ Angular hoàn chỉnh: API, từ khóa và bộ lọc còn hàng

Giả sử backend có `GET /api/products` trả JSON dạng `Product[]`. Màn hình cần hiển thị danh sách theo từ khóa và checkbox “Chỉ sản phẩm còn hàng”. Dữ liệu API được tải **một lần cho phiên hiển thị component**; thay đổi bộ lọc chỉ lọc mảng ở client, không gửi lại HTTP.

Chúng ta có ba nguồn:

1. `productsState$`: HTTP hữu hạn được chuyển thành trạng thái `loading/success/error`, có seed `loading`.
2. `query$`: `FormControl.valueChanges` với seed là `query.value`.
3. `onlyAvailable$`: `FormControl.valueChanges` với seed là `onlyAvailable.value`.

Mỗi nguồn có emission ngay từ đầu, nên `combineLatest` có thể tạo **view model trạng thái loading** trước khi API trả về.

~~~typescript
import { AsyncPipe } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  catchError,
  combineLatest,
  distinctUntilChanged,
  map,
  of,
  startWith,
} from 'rxjs';

interface Product {
  id: number;
  name: string;
  available: boolean;
}

type LoadState =
  | { status: 'loading' }
  | { status: 'success'; products: Product[] }
  | { status: 'error'; message: string };

type ProductViewModel =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'success'; products: Product[] };

@Component({
  selector: 'app-product-catalog',
  standalone: true,
  imports: [AsyncPipe, ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="query">Tìm sản phẩm</label>
    <input id="query" type="search" [formControl]="query" />

    <label>
      <input type="checkbox" [formControl]="onlyAvailable" />
      Chỉ sản phẩm còn hàng
    </label>

    @if (vm$ | async; as vm) {
      @switch (vm.status) {
        @case ('loading') {
          <p role="status">Đang tải sản phẩm...</p>
        }
        @case ('error') {
          <p role="alert">{{ vm.message }}</p>
        }
        @case ('success') {
          <p>{{ vm.products.length }} sản phẩm phù hợp</p>
          <ul>
            @for (product of vm.products; track product.id) {
              <li>{{ product.name }}</li>
            } @empty {
              <li>Không có sản phẩm phù hợp.</li>
            }
          </ul>
        }
      }
    }
  `,
})
export class ProductCatalogComponent {
  private readonly http = inject(HttpClient);

  readonly query = new FormControl('', { nonNullable: true });
  readonly onlyAvailable = new FormControl(false, {
    nonNullable: true,
  });

  private readonly query$ = this.query.valueChanges.pipe(
    startWith(this.query.value),
    map((value) => value.trim().toLowerCase()),
    distinctUntilChanged()
  );

  private readonly onlyAvailable$ = this.onlyAvailable.valueChanges.pipe(
    startWith(this.onlyAvailable.value),
    distinctUntilChanged()
  );

  private readonly productsState$ =
    this.http.get<Product[]>('/api/products').pipe(
      map((products): LoadState => ({
        status: 'success',
        products,
      })),
      startWith<LoadState>({ status: 'loading' }),
      catchError(() =>
        of<LoadState>({
          status: 'error',
          message: 'Không tải được danh sách sản phẩm.',
        })
      )
    );

  readonly vm$ = combineLatest({
    productsState: this.productsState$,
    query: this.query$,
    onlyAvailable: this.onlyAvailable$,
  }).pipe(
    map(({ productsState, query, onlyAvailable }): ProductViewModel => {
      if (productsState.status === 'loading') {
        return { status: 'loading' };
      }
      if (productsState.status === 'error') {
        return {
          status: 'error',
          message: productsState.message,
        };
      }

      const products = productsState.products.filter((product) =>
        product.name.toLowerCase().includes(query)
        && (!onlyAvailable || product.available)
      );

      return { status: 'success', products };
    })
  );
}
~~~

Ứng dụng cần cấu hình `provideHttpClient()` trong application providers. Endpoint và kiểu `Product` ở đây là ví dụ độc lập; khi tích hợp cần khớp với hợp đồng API thực tế.

### Diễn tiến tại thời điểm mở màn hình

~~~mermaid
flowchart TD
    Q["query.valueChanges
    + startWith('')"] --> C["combineLatest"]
    A["onlyAvailable.valueChanges
    + startWith(false)"] --> C
    H["HTTP productsState$
    + startWith(loading)"] --> C
    C --> VM["Tính ProductViewModel
    loading / error / success"]
    VM --> T["Angular template
    AsyncPipe"]
    H --> R["HTTP trả Product[]
    nguồn phát success"]
    R --> C
~~~

- **Tại subscription đầu:** `query$` phát `''`, `onlyAvailable$` phát `false`, `productsState$` phát `loading`. Khi cả ba đã phát, `vm$` có thể phát trạng thái `loading`, ngay cả trước phản hồi mạng.
- **Khi HTTP thành công:** `productsState$` phát `success` với danh sách. `combineLatest` ghép danh sách với bộ lọc hiện tại rồi render kết quả.
- **Khi người dùng đổi từ khóa:** `query$` phát giá trị mới; bộ lọc chạy lại trên danh sách đã tải. Không có request HTTP mới chỉ vì bộ lọc client thay đổi.
- **Khi HTTP lỗi:** `catchError` trong nguồn sản phẩm chuyển lỗi thành một trạng thái `error`. UI nhận output có thể hiển thị lỗi; việc cập nhật bộ lọc sau đó vẫn có thể tạo view model từ trạng thái lỗi hiện tại.

Điểm quan trọng là **giá trị seed phản ánh trạng thái nghiệp vụ**. Nếu chỉ `startWith([])` cho HTTP, màn hình có thể nhầm dữ liệu chưa tải với API trả mảng rỗng thành công. Với `LoadState`, hai trường hợp đó khác nhau.

### Vì sao không đặt subscribe thủ công trong component?

`AsyncPipe` tự subscribe, cập nhật giao diện và unsubscribe khi view bị hủy. Điều này có ý nghĩa vì `query$` và `onlyAvailable$` là các luồng dài hạn; chúng không tự complete sau một lần thay đổi. Một Observable HTTP thông thường hoàn tất sau response, nhưng **kết quả `combineLatest` vẫn tồn tại** khi các nguồn form tiếp tục sống.

Nếu template sử dụng `vm$ | async` ở nhiều vị trí độc lập, có thể tạo nhiều subscription; nếu nguồn cold HTTP cũng nằm trong pipeline, có thể dẫn đến tải lặp. Trong ví dụ chỉ có **một `AsyncPipe`** và một biến `vm` trong toàn bộ vùng template.

## 7. Khi API chưa có dữ liệu: chờ HTTP hay phát loading?

Có hai thiết kế hợp lệ, tùy yêu cầu giao diện.

### Lựa chọn A: Chờ phản hồi thật

~~~typescript
import { combineLatest, map, startWith } from 'rxjs';

// products$: Observable<Product[]> từ HttpClient.
// query: FormControl<string>.

const visible$ = combineLatest([
  products$,
  query.valueChanges.pipe(startWith(query.value)),
]).pipe(
  map(([products, keyword]) =>
    products.filter((item) =>
      item.name.toLowerCase().includes(keyword.toLowerCase())
    )
  )
);
~~~

`query$` có seed, nhưng `products$` chỉ phát khi HTTP trả về. Do đó `visible$` **chưa phát gì khi đang tải**. Nếu template cần phân biệt đang tải với lỗi, phải xử lý điều đó ở nơi khác.

### Lựa chọn B: Phát trạng thái loading trước

~~~typescript
import {
  catchError,
  combineLatest,
  map,
  of,
  startWith,
} from 'rxjs';

type FetchState<T> =
  | { kind: 'loading' }
  | { kind: 'ready'; data: T }
  | { kind: 'failed'; message: string };

const productsState$ = products$.pipe(
  map((data): FetchState<Product[]> => ({ kind: 'ready', data })),
  startWith<FetchState<Product[]>>({ kind: 'loading' }),
  catchError(() =>
    of<FetchState<Product[]>>({
      kind: 'failed',
      message: 'API gặp lỗi.',
    })
  )
);

const combined$ = combineLatest([
  productsState$,
  query.valueChanges.pipe(startWith(query.value)),
]);
~~~

Nguồn HTTP lúc này phát ngay một trạng thái có ý nghĩa: “đang tải”. `combineLatest` có thể phát output lập tức. Giá trị `ready` chỉ xuất hiện khi API thật sự hoàn tất thành công.

**Chú ý:** việc thêm seed cho từng nguồn không đồng nghĩa tất cả giá trị đầu tiên phải là dữ liệu cuối cùng; seed có thể là trạng thái tạm thời hợp lệ. Trước khi thêm `startWith`, cần xác định rõ consumer xử lý loading/unknown thế nào.

## 8. Ngữ nghĩa completion, nguồn rỗng và nguồn không bao giờ phát

`combineLatest` theo dõi cả **giá trị phát** lẫn **trạng thái kết thúc**. Các tình huống này quyết định có nhận kết quả hay không.

### Một nguồn hoàn tất trước khi phát bất kỳ giá trị nào

~~~typescript
import { EMPTY, combineLatest, of } from 'rxjs';

combineLatest([EMPTY, of(1)]).subscribe({
  next: (value) => console.log('value', value),
  complete: () => console.log('completed without result'),
});
~~~

`EMPTY` complete mà chưa `next`. Vì không thể tìm ra giá trị của nguồn đầu tiên, `combineLatest` **complete mà không phát tổ hợp**. Đây khác với một tổ hợp chứa mảng rỗng: `of([])` **vẫn đã phát một giá trị là mảng rỗng**, còn `EMPTY` chưa phát giá trị nào.

~~~typescript
import { combineLatest, of } from 'rxjs';

combineLatest([of([]), of(1)]).subscribe(console.log);
// Phát [[], 1] rồi complete.
~~~

### Một nguồn không bao giờ phát và không bao giờ hoàn tất

~~~typescript
import { NEVER, combineLatest, of } from 'rxjs';

const result$ = combineLatest([NEVER, of(1)]);
// result$ không next và không tự complete/error.
~~~

`NEVER` khiến output phải chờ vô hạn nếu không có teardown/timeout ở nơi tiêu thụ. Không nên dùng `lastValueFrom(result$)` và mong có kết quả nếu không có điều kiện kết thúc rõ ràng.

### Một nguồn đã phát rồi complete

~~~typescript
import { combineLatest, of, Subject } from 'rxjs';

const updates$ = new Subject<number>();
const combined$ = combineLatest([of('VND'), updates$]);

const subscription = combined$.subscribe(console.log);

updates$.next(1); // ['VND', 1].
updates$.next(2); // ['VND', 2].
// of('VND') đã complete, nhưng giá trị 'VND' vẫn được giữ.

updates$.complete(); // Lúc này mọi nguồn đã complete.
subscription.unsubscribe();
~~~

Khi một nguồn đã phát ít nhất một giá trị rồi complete, `combineLatest` vẫn giữ **giá trị cuối** của nguồn đó và tiếp tục phát khi các nguồn khác thay đổi. Output thường complete khi **tất cả nguồn** đã complete.

### Một nguồn phát lỗi

Theo mặc định, nếu một nguồn `error`, `combineLatest` cũng `error` và tháo các subscription còn lại. Nếu sự cố của một HTTP request là điều UI cần hiển thị rồi tiếp tục tương tác, hãy chuyển lỗi thành **state** bằng `catchError` bên trong nguồn HTTP, như ví dụ Angular ở trên. Không nên đặt `catchError(() => of([]))` một cách tùy tiện nếu mảng rỗng bị hiểu thành “đã tải thành công nhưng không có dữ liệu”.

### Trường hợp không có nguồn nào

~~~typescript
import { combineLatest } from 'rxjs';

const emptyCombination$ = combineLatest([]);
// Complete ngay, không phát mảng [].
~~~

Nếu danh sách nguồn được tạo động và có thể rỗng, cần quyết định rõ kết quả mong muốn. Khi nghiệp vụ muốn kết quả `[]` cho trường hợp không có nguồn, dùng nhánh riêng như `of([])`.

## 9. combineLatest có phù hợp để gọi HTTP mỗi lần đổi bộ lọc không?

`combineLatest` ghép các **giá trị gần nhất**, không tự hủy các công việc bất đồng bộ trước đó. Với bài toán tìm kiếm phía server, nên kết hợp **bộ lọc trước**, rồi dùng `switchMap` để thực hiện request mới nhất.

~~~typescript
import { HttpClient } from '@angular/common/http';
import { FormControl } from '@angular/forms';
import {
  catchError,
  combineLatest,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';

interface Order {
  id: string;
  status: 'open' | 'closed';
}

type OrderSearchState =
  | { status: 'loading' }
  | { status: 'success'; orders: Order[] }
  | { status: 'error'; message: string };

// Giả sử http đã được inject vào component/service:
const query = new FormControl('', { nonNullable: true });
const status = new FormControl<'all' | 'open' | 'closed'>(
  'all',
  { nonNullable: true }
);

const query$ = query.valueChanges.pipe(
  startWith(query.value),
  map((value) => value.trim()),
  debounceTime(300),
  distinctUntilChanged()
);

const status$ = status.valueChanges.pipe(
  startWith(status.value),
  distinctUntilChanged()
);

const filters$ = combineLatest({
  query: query$,
  status: status$,
});

const ordersState$ = filters$.pipe(
  switchMap(({ query, status }) =>
    http.get<Order[]>('/api/orders', {
      params: { query, status },
    }).pipe(
      map((orders): OrderSearchState => ({
        status: 'success',
        orders,
      })),
      startWith<OrderSearchState>({ status: 'loading' }),
      catchError(() =>
        of<OrderSearchState>({
          status: 'error',
          message: 'Không tìm được đơn hàng.',
        })
      )
    )
  )
);
~~~

Luồng hoạt động:

1. `query$` và `status$` đều có seed, nên `filters$` có thể phát tổ hợp đầu tiên. Vì `debounceTime(300)` đặt sau `startWith(query.value)`, **query seed cũng bị trì hoãn 300 ms**; đây là lựa chọn hợp lý nếu muốn giãn nhịp mọi truy vấn, kể cả truy vấn đầu.
2. Khi một bộ lọc đổi, `combineLatest` phát cặp giá trị mới nhất. Một thay đổi của `status$` trong lúc query mới còn đang debounce có thể dùng giá trị query đã được phát **trước đó**; nếu cần tính đồng bộ bộ lọc theo một lần xác nhận, hãy thiết kế trigger riêng.
3. `switchMap` xử lý tổ hợp mới. Khi tổ hợp tiếp theo tới, nó unsubscribe request trước và bắt đầu request mới. Với `HttpClient`, việc unsubscribe thường khiến Angular hủy request phía client nếu còn chạy.
4. `startWith` phía trong HTTP biểu diễn `loading` cho **từng request**; `catchError` cũng nằm trong request con để một lần lỗi không kết thúc stream bộ lọc ở ngoài.
5. Consumer có thể dùng `AsyncPipe` hoặc `toSignal` để hiển thị `ordersState$` trong Angular.

**Không nhầm hai trách nhiệm:** `combineLatest` quyết định **khi nào có bộ đầu vào mới nhất**; `switchMap` quyết định **làm gì với công việc bất đồng bộ đang chạy** khi có bộ đầu vào mới. Với thao tác ghi quan trọng, `switchMap` có thể không phù hợp vì unsubscribe phía client không đồng nghĩa backend hoàn tác giao dịch.

## 10. Cách dùng với Angular Signals và NgRx

### Signals và computed cho dữ liệu đồng bộ

Nếu dữ liệu đã nằm trong Signals, tính toán từ nhiều giá trị hiện tại thường được thực hiện dễ hiểu hơn bằng `computed`, không cần tạo Observable chỉ để kết hợp hai giá trị:

~~~typescript
import { computed, signal } from '@angular/core';

const quantity = signal(2);
const unitPrice = signal(100_000);

const total = computed(() => quantity() * unitPrice());

console.log(total()); // 200000.
quantity.set(3);
console.log(total()); // 300000.
~~~

`computed` đọc ngay trạng thái Signal hiện có và suy ra giá trị; không có quy tắc “mỗi Observable phải từng phát” vì ở đây **không có Observable**.

Khi cần RxJS để debounce, kết hợp với HTTP hoặc dùng toán tử thời gian, `toObservable` chuyển Signal thành nguồn Observable; `toSignal` chuyển kết quả về dạng giá trị để template đọc.

~~~typescript
import { Component, computed, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { combineLatest, map } from 'rxjs';

@Component({
  selector: 'app-price-summary',
  standalone: true,
  template: `<p>Tổng tiền: {{ total() }} VND</p>`,
})
export class PriceSummaryComponent {
  readonly quantity = signal(1);
  readonly price = signal(100_000);

  // Đối với tính toán đồng bộ thuần túy, dùng computed:
  readonly total = computed(() => this.quantity() * this.price());

  // Ví dụ khi cần kết hợp trong pipeline RxJS khác:
  readonly totalFromRx = toSignal(
    combineLatest([
      toObservable(this.quantity),
      toObservable(this.price),
    ]).pipe(
      map(([quantity, price]) => quantity * price)
    ),
    { initialValue: this.quantity() * this.price() }
  );
}
~~~

**Phân biệt seed ở hai tầng:**

- `toSignal(combined$, { initialValue: ... })` cấp **giá trị ban đầu cho Signal kết quả**, để template có thể đọc trước khi `combined$` phát lần đầu.
- Nó **không làm các Observable đầu vào của `combineLatest` tự phát**. Nếu một nguồn bên trong mãi chưa `next`, `combined$` vẫn chưa có tổ hợp mới; Signal kết quả chỉ giữ giá trị `initialValue` đã cấp.

Ngoài ra, `toObservable(signal)` dựa trên cơ chế effect của Angular, nên các cập nhật Signal sát nhau có thể được ổn định và phản ánh giá trị cuối; đừng dùng nó như một nhật ký cam kết phát đủ mọi lần `set()`. Khi biến một Observable thành Signal với `toSignal`, cần tạo trong injection context hoặc truyền Injector theo API phù hợp và bảo đảm nguồn được xử lý lỗi/teardown theo phạm vi sử dụng.

### Trạng thái NgRx

`store.select(selector)` là Observable của trạng thái được chọn. Trong một ứng dụng NgRx Store đang hoạt động, selector thường có thể phát **trạng thái hiện tại** khi subscribe; điều này khác với một `Subject` sự kiện chưa phát. Tuy nhiên, khi kết hợp selector với `FormControl.valueChanges`, nguồn form **vẫn cần emission ban đầu** nếu muốn output có ngay.

~~~typescript
import { combineLatest, map, startWith } from 'rxjs';

// Giả định:
// selectedProducts$: Observable<Product[]> từ Store selector.
// searchControl: FormControl<string>.

const visible$ = combineLatest([
  selectedProducts$,
  searchControl.valueChanges.pipe(
    startWith(searchControl.value)
  ),
]).pipe(
  map(([products, text]) =>
    products.filter((item) =>
      item.name.toLowerCase().includes(text.toLowerCase())
    )
  )
);
~~~

Với NgRx SignalStore hoặc `Store.selectSignal(...)`, nếu chỉ cần tính từ trạng thái đồng bộ, `computed` cũng là cách tổ chức phù hợp. Khi có I/O hay action bất đồng bộ, RxJS/Effects giúp xử lý thời điểm, lỗi và yêu cầu cũ. Không cần chép dữ liệu qua nhiều writable Signal, BehaviorSubject và Store chỉ để dùng `combineLatest`.

## 11. So sánh combineLatest, withLatestFrom, forkJoin và zip

Các toán tử cùng nhận nhiều nguồn nhưng trả lời **những câu hỏi khác nhau**.

| Toán tử | Khi nào phát? | Có yêu cầu mỗi nguồn phát trước? | Dùng khi |
|---|---|---|---|
| `combineLatest([a$, b$])` | Sau lần phát đầu từ **mọi** nguồn; tiếp tục phát khi **bất cứ** nguồn nào đổi | Có | Tính lại trạng thái tổng hợp mới nhất |
| `a$.pipe(withLatestFrom(b$))` | Chỉ khi **a$ phát**, sau khi `b$` đã có giá trị | Có, với b$; a$ là trigger | Click lưu form với bộ state mới nhất |
| `forkJoin([a$, b$])` | Một lần sau khi **mọi nguồn complete** và có giá trị | Phải có giá trị và completion | Đợi nhiều API hữu hạn |
| `zip([a$, b$])` | Ghép theo **thứ tự emission tương ứng** của từng nguồn | Chờ đủ giá trị theo từng vị trí | Ghép cặp sự kiện thứ nhất, thứ hai, ... |

Ví dụ `withLatestFrom`:

~~~typescript
import {
  Subject,
  BehaviorSubject,
  withLatestFrom,
} from 'rxjs';

const saveClicks$ = new Subject<void>();
const formState$ = new BehaviorSubject({ title: 'Bản nháp' });

saveClicks$.pipe(
  withLatestFrom(formState$)
).subscribe(([, formState]) => {
  console.log('Lưu:', formState.title);
});

formState$.next({ title: 'Bản đã sửa' });
// Không phát vì saveClicks$ chưa phát.

saveClicks$.next();
// Phát "Lưu: Bản đã sửa".
~~~

Nếu dùng `combineLatest([saveClicks$, formState$])`, sau click đầu tiên, **mỗi lần form đổi** cũng phát tổ hợp mới, có thể vô tình kích hoạt thao tác lưu dù không có click mới. Chọn toán tử theo **nguồn nào là trigger**.

Với `forkJoin`, một nguồn như `valueChanges` hoặc WebSocket không hoàn tất có thể khiến kết quả **không bao giờ phát**; `combineLatest` không yêu cầu completion để phát, chỉ yêu cầu có emission đầu tiên từ mỗi nguồn.

Với `zip`, nếu A phát 3 lần trước khi B phát 1 lần, `zip` chỉ ghép được **cặp thứ nhất** ngay lúc ấy, còn `combineLatest` lấy giá trị mới nhất của A tại thời điểm B phát. Vì vậy `zip` phù hợp ghép theo thứ tự hơn là tính snapshot mới nhất.

## 12. Những lỗi thường gặp và cách xác định nguyên nhân

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| HTTP trả data nhưng `combineLatest` chưa `next` | `valueChanges` chưa phát lần nào | `startWith(control.value)` hoặc nguồn state có current value |
| Giao diện trắng khi mở trang | Không có view model đầu tiên | Xem từng input có emission; seed loading/unknown có ý nghĩa |
| “Không có sản phẩm” xuất hiện trong lúc đang tải | Dùng `startWith([])` làm giả response trống | Mô hình hóa `loading/success/error` |
| Pipeline complete mà không có dữ liệu | Một input là `EMPTY` hoặc complete trước `next` | Quyết định fallback hợp lệ; phân biệt rỗng với lỗi |
| Pipeline không phát và không complete | Input `NEVER` hoặc nguồn đang chờ vô hạn | Xác định contract nguồn, timeout/teardown khi cần |
| Component mới subscribe không biết state hiện tại | Dùng `Subject` không replay cho state | `BehaviorSubject`, Signal, Store hoặc seed từ nguồn thật |
| Dữ liệu bị API gọi lại nhiều lần | Nhiều subscription vào cold HTTP | Dùng một `AsyncPipe`, chia sẻ/cache có chủ đích |
| Lỗi một HTTP làm toàn bộ kết hợp ngừng hẳn | Lỗi truyền ra ngoài `combineLatest` | Xử lý lỗi cục bộ thành state hoặc thiết kế retry hợp lý |
| Bấm “Lưu” một lần nhưng form đổi lại gọi lưu | Dùng `combineLatest` cho trigger thao tác | Dùng `withLatestFrom` để chỉ click phát lệnh |
| Kết quả API cũ ghi đè API mới | Chỉ kết hợp filter, request chạy độc lập | `switchMap` cho tra cứu mới nhất |
| Số lần phát lớn ngoài dự kiến | Nhiều nguồn phát đồng bộ; mỗi thay đổi tạo tổ hợp | `distinctUntilChanged` hoặc cơ chế batch theo nhu cầu |
| Dữ liệu của FormGroup có vẻ lệch so với control con | Đọc parent `value` trong callback của child `valueChanges` quá sớm | Quan sát `FormGroup.valueChanges` hoặc `FormGroup.events` phù hợp |

**Cách chẩn đoán nhanh:** đặt `tap` ở **từng đầu vào trước `combineLatest`** để xác minh nguồn nào đã phát, rồi đặt một `tap` sau `combineLatest` để xem thời điểm đầu tiên có đủ giá trị. Không nên chỉ đặt log sau output và suy đoán lỗi nằm ở API.

~~~typescript
import { combineLatest, tap } from 'rxjs';

const combined$ = combineLatest([
  a$.pipe(tap((value) => console.log('A:', value))),
  b$.pipe(tap((value) => console.log('B:', value))),
]).pipe(
  tap((tuple) => console.log('COMBINED:', tuple))
);
~~~

Đây là mã minh họa với `a$` và `b$` đã có sẵn; hãy loại bỏ log chi tiết ở môi trường sản xuất nếu có dữ liệu riêng tư hoặc phát rất thường xuyên.

## 13. Vòng đời subscription và tránh nhân đôi luồng

`combineLatest` subscribe vào **các nguồn thành viên** khi consumer subscribe vào kết quả. Nếu một nguồn là HTTP cold, mỗi subscription mới vào toàn bộ pipeline có thể làm request mới.

Trong Angular:

- Dùng `AsyncPipe` cho Observable hiển thị trên template để Angular tự subscribe/unsubscribe cùng view.
- Dùng `toSignal` trong injection context khi giao diện muốn đọc một Signal thay vì Observable; tạo `toSignal` một lần cho nguồn cần thiết.
- Dùng `takeUntilDestroyed(destroyRef)` nếu phải `subscribe()` thủ công trong component cho một side effect thật sự.
- Với nguồn chia sẻ giữa nhiều component, cân nhắc service/cache hoặc `shareReplay` có chính sách `refCount` và refresh rõ ràng, không đơn thuần bọc toàn bộ pipeline bằng `Subject`.
- Với HTTP hoặc stream kéo dài, quyết định rõ thời điểm kết thúc/timeout và cách hủy nếu consumer rời màn hình.

`combineLatest` bản thân **không hủy request cũ** khi input mới đến; nó chỉ tính snapshot. Nếu muốn thay request dựa trên input mới, đặt `switchMap` ở luồng sau khi kết hợp bộ lọc, với lưu ý về tác vụ ghi đã gửi cho backend.

## 14. Kiểm thử rào chắn emission ban đầu

Một kiểm thử tốt cần xác minh **chưa có output trước khi đủ nguồn**, **có output ngay khi nguồn cuối phát lần đầu**, và **giữ giá trị mới nhất** ở các lần phát sau. Có thể kiểm thử đồng bộ hoàn toàn bằng Subject:

~~~typescript
import {
  BehaviorSubject,
  Subject,
  combineLatest,
  startWith,
} from 'rxjs';

describe('combineLatest initial emission', () => {
  it('chờ đến khi tất cả nguồn đã next', () => {
    const a$ = new Subject<number>();
    const b$ = new Subject<string>();
    const values: Array<[number, string]> = [];

    const subscription = combineLatest([a$, b$]).subscribe(
      (pair) => values.push(pair)
    );

    a$.next(1);
    a$.next(2);
    expect(values).toEqual([]);

    b$.next('ready');
    expect(values).toEqual([[2, 'ready']]);

    a$.next(3);
    expect(values).toEqual([
      [2, 'ready'],
      [3, 'ready'],
    ]);

    subscription.unsubscribe();
    a$.complete();
    b$.complete();
  });

  it('startWith tạo tổ hợp ban đầu rồi tiếp tục cập nhật', () => {
    const subtotal$ = new Subject<number>();
    const shipping$ = new Subject<number>();
    const values: Array<[number, number]> = [];

    const subscription = combineLatest([
      subtotal$.pipe(startWith(0)),
      shipping$.pipe(startWith(20)),
    ]).subscribe((pair) => values.push(pair));

    expect(values).toEqual([[0, 20]]);

    subtotal$.next(100);
    shipping$.next(10);

    expect(values).toEqual([
      [0, 20],
      [100, 20],
      [100, 10],
    ]);

    subscription.unsubscribe();
    subtotal$.complete();
    shipping$.complete();
  });

  it('BehaviorSubject phát current value cho tổ hợp đầu', () => {
    const page$ = new BehaviorSubject(1);
    const size$ = new BehaviorSubject(20);
    const values: Array<[number, number]> = [];

    const subscription = combineLatest([page$, size$])
      .subscribe((pair) => values.push(pair));

    expect(values).toEqual([[1, 20]]);
    page$.next(2);
    expect(values).toEqual([[1, 20], [2, 20]]);

    subscription.unsubscribe();
    page$.complete();
    size$.complete();
  });
});
~~~

Kiểm thử theo thời gian với `TestScheduler` giúp xác nhận thứ tự khi các nguồn phát ở mốc khác nhau:

~~~typescript
import { combineLatest } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('combineLatest marble', () => {
  it('chỉ phát khi nguồn thứ hai có giá trị đầu', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ cold, expectObservable }) => {
      const letters$ = cold('-a-b|', {
        a: 'A',
        b: 'B',
      });
      const numbers$ = cold('--1---2|', {
        1: 1,
        2: 2,
      });

      expectObservable(
        combineLatest([letters$, numbers$])
      ).toBe('--xy--z|', {
        x: ['A', 1],
        y: ['B', 1],
        z: ['B', 2],
      });
    });
  });
});
~~~

Ở ví dụ marble: `letters$` phát A trước nhưng chưa có numbers, nên output đầu tiên chỉ xuất hiện khi numbers phát 1. Sau đó letters phát B thì output dùng số 1 gần nhất; numbers phát 2 thì output dùng chữ B gần nhất. Kết quả chỉ complete sau khi cả hai nguồn complete.

Các trường hợp nên kiểm thử thêm khi tích hợp Angular:

1. Có giá trị `FormControl.value` ban đầu nhưng chưa `valueChanges`: pipeline có seed phải render view model đầu tiên.
2. HTTP trả mảng rỗng thành công: UI hiển thị “không có kết quả”, phân biệt với `loading` hoặc `error`.
3. HTTP lỗi: UI nhận trạng thái lỗi, không hoàn toàn mất luồng tương tác nếu thiết kế cần cho phép thử lại.
4. Đổi filter nhanh: output phải dùng tổ hợp mới nhất; với API mới trên mỗi filter, request cũ không ghi đè request mới.
5. Một source complete mà chưa phát, hoặc không bao giờ phát: xác nhận đúng behavior để tránh test treo.
6. Hủy component: các subscription dài hạn của form/route được dọn.

## 15. Bài thực hành tự đối chiếu

Giả sử một màn hình quản lý tài khoản có:

- `account$`: HTTP lấy thông tin tài khoản, phát một lần rồi complete nếu thành công.
- `keywordControl.valueChanges`: nguồn tìm kiếm lịch sử giao dịch, ban đầu `keywordControl.value === ''`.
- `onlyFailedControl.valueChanges`: checkbox lọc giao dịch lỗi, ban đầu `onlyFailedControl.value === false`.
- `currency$`: `BehaviorSubject<'VND' | 'USD'>` có giá trị khởi tạo `'VND'`.
- `refresh$`: `Subject<void>` chỉ phát khi người dùng bấm nút “Làm mới”.

**Yêu cầu:**

1. Nếu kết hợp trực tiếp `combineLatest([account$, keywordControl.valueChanges, onlyFailedControl.valueChanges, currency$])` rồi subscribe ngay khi màn hình mở, có chắc nhận output đầu tiên sau HTTP không? Giải thích.
2. Bổ sung seed đúng cho hai `valueChanges` để có output không cần thao tác. Khi HTTP chưa trả, màn hình nên phân biệt loading và “không có giao dịch” thế nào?
3. Nếu dùng `combineLatest([refresh$, account$])` để phát lệnh refresh, chuyện gì xảy ra trước lần bấm đầu tiên? Sau lần bấm đầu, liệu một emission mới từ `account$` có thể kích hoạt thêm output dù không có click mới không?
4. Nếu `account$ = EMPTY`, kết quả sẽ ra sao? Nếu `account$ = NEVER`, có giống nhau không?
5. Viết một kiểm thử cho điều kiện output chỉ có sau khi mọi nguồn đã phát ít nhất một lần; một kiểm thử cho checkbox có seed từ `false`.
6. Với nhu cầu “bấm Làm mới và dùng cấu hình tiền tệ hiện tại”, nên dùng `withLatestFrom` theo click hay `combineLatest`? Vì sao?

### Gợi ý tự đối chiếu

1. **Không chắc**: HTTP và `currency$` có thể đã phát, nhưng hai `valueChanges` chưa phát cho subscriber mới, nên `combineLatest` còn chờ.
2. Dùng `keywordControl.valueChanges.pipe(startWith(keywordControl.value))` và `onlyFailedControl.valueChanges.pipe(startWith(onlyFailedControl.value))`. Để UI có output sớm hơn HTTP, có thể chuyển dữ liệu API thành union state `loading/success/error` rồi `startWith({ status: 'loading' })`.
3. Trước click đầu tiên, `refresh$` chưa có emission nên `combineLatest` chờ. Sau click đầu, `combineLatest` sẽ phát khi **bất kỳ** nguồn nào đổi; nếu account phát tiếp có thể tạo output dù không có click mới. Cho thao tác do click kích hoạt, nên dùng `refresh$.pipe(withLatestFrom(accountOrConfig$))` sau khi xác định rõ yêu cầu về thời điểm sẵn sàng của nguồn phụ.
4. `EMPTY` complete không có giá trị khiến kết quả kết hợp complete không phát. `NEVER` không có emission và không complete nên kết quả có thể chờ mãi.
5. Dùng hai `Subject` và xác nhận không có output sau một emission từ nguồn thứ nhất; khi nguồn thứ hai phát, phải có cặp giá trị gần nhất. Dùng `startWith(false)` để xác nhận có tổ hợp ngay khi nguồn khác có giá trị.
6. Với click là **trigger duy nhất**, `withLatestFrom` phù hợp hơn. `combineLatest` hợp khi cần tính lại kết quả từ mọi nguồn đổi, chẳng hạn danh sách giao dịch hiển thị sau khi đổi bộ lọc.

## 16. Checklist khi dùng combineLatest trong Angular

- [ ] Liệt kê **mọi nguồn** được đưa vào `combineLatest`.
- [ ] Mỗi nguồn đã từng `next` khi nào? Có nguồn nào không tự phát current value lúc subscribe không?
- [ ] Nếu là `valueChanges`, đã chọn seed hợp lệ bằng `startWith(control.value)` hoặc luồng state tương đương chưa?
- [ ] Nếu có HTTP chưa tải, đã phân biệt `loading` với mảng rỗng `success` chưa?
- [ ] Nếu một input có thể `EMPTY`, `NEVER` hoặc `error`, output và UI phải xử lý gì?
- [ ] Output cần phát khi **bất kỳ** nguồn nào đổi, hay chỉ khi một trigger rõ ràng xảy ra?
- [ ] Nếu kết quả dẫn đến HTTP, đã dùng flattening operator đúng với chính sách hủy/chờ/song song chưa?
- [ ] Có nhiều subscriber vào một cold HTTP không? Cần chia sẻ/cache theo phạm vi nào?
- [ ] Observable dài hạn có teardown theo component/service không?
- [ ] Đã kiểm thử emission đầu tiên, thay đổi tiếp theo, rỗng, lỗi và request cạnh tranh chưa?

Nhớ nguyên tắc: **`combineLatest` chỉ có thể tính “giá trị mới nhất của mỗi nguồn” sau khi đã nhận ít nhất một giá trị từ tất cả nguồn**. Hãy tạo seed từ **trạng thái nghiệp vụ thực sự** thay vì điền giá trị giả, và chọn operator phù hợp với câu hỏi: tính lại snapshot, kích hoạt theo click hay đợi toàn bộ tác vụ hoàn tất.

### Tài liệu tham khảo

- [RxJS — combineLatest](https://rxjs.dev/api/index/function/combineLatest)
- [RxJS — startWith](https://rxjs.dev/api/operators/startWith)
- [RxJS — withLatestFrom](https://rxjs.dev/api/operators/withLatestFrom)
- [RxJS — forkJoin](https://rxjs.dev/api/index/function/forkJoin)
- [RxJS — zip](https://rxjs.dev/api/index/function/zip)
- [Angular — Reactive Forms](https://angular.dev/guide/forms/reactive-forms)
- [Angular — AbstractControl.valueChanges](https://angular.dev/api/forms/AbstractControl)
- [Angular — RxJS interop with Signals](https://angular.dev/ecosystem/rxjs-interop)
- [NgRx — Store selectors](https://ngrx.io/guide/store/selectors)

