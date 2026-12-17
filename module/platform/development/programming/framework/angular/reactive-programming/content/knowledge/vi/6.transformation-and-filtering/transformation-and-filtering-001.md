# Biến đổi giá trị bằng `map` và giữ pipeline có kiểu rõ ràng

Trong **ANGULAR_REACTIVE_PROGRAMMING**, dữ liệu đi từ API, biểu mẫu, sự kiện giao diện và NgRx Store thường có hình dạng khác với dữ liệu mà component cần hiển thị. Bài học thuộc chương **Biến đổi và lọc** này tập trung vào toán tử `map` của **RxJS**: biến đổi **từng giá trị được Observable phát ra** thành một giá trị khác, đồng thời giữ kiểu dữ liệu dễ theo dõi từ đầu đến cuối pipeline. Đây là kỹ năng nền để phối hợp dữ liệu đồng bộ, bất đồng bộ, Signals và NgRx, quản lý subscription, loại bỏ request cũ và kiểm thử chuyển đổi trạng thái.

## 1. Mục tiêu

Học xong bài này, bạn có thể:

1. Giải thích chữ ký và hành vi của `map` trong RxJS; phân biệt nó với `Array.prototype.map` và các toán tử *flattening* như `switchMap`.
2. Xây dựng pipeline `Observable<Input> → Observable<Output>` với TypeScript suy luận kiểu chính xác, kể cả khi trường dữ liệu có thể là `null`.
3. Chuyển DTO từ `HttpClient` thành view model rõ ràng mà không làm thay đổi dữ liệu gốc hoặc đánh mất kiểu.
4. Kết hợp `map` với `filter`, `distinctUntilChanged`, `switchMap`, Signals và NgRx theo đúng vai trò.
5. Kiểm tra cả giá trị đầu ra lẫn việc hoàn thành, phát lỗi và vòng đời subscription.

## 2. `map` trong RxJS thực hiện điều gì?

`map` nhận một hàm *projection* và áp dụng hàm đó **đồng bộ cho mỗi thông báo `next`** từ Observable nguồn:

```ts
import { Observable, map, of } from 'rxjs';

const source$: Observable<number> = of(1, 2, 3);

const labels$: Observable<string> = source$.pipe(
  map(value => `Mã #${value}`)
);

labels$.subscribe({
  next: label => console.log(label),
  complete: () => console.log('Hoàn thành')
});

// Mã #1
// Mã #2
// Mã #3
// Hoàn thành
```

Có thể đọc kiểu theo sơ đồ:

```text
Observable<number>     map(number => string)     Observable<string>
   1 ────────────────────────────────►              "Mã #1"
   2 ────────────────────────────────►              "Mã #2"
   3 ────────────────────────────────►              "Mã #3"
complete ────────────────────────────►            complete
```

Về mặt kiểu, `map` có thể hiểu bằng chữ ký rút gọn sau:

```ts
import type { OperatorFunction } from 'rxjs';

// Chữ ký minh họa để học, không cần khai báo lại trong ứng dụng.
declare function map<T, R>(
  project: (value: T, index: number) => R
): OperatorFunction<T, R>;
```

Ở đây `OperatorFunction<T, R>` biến một `Observable<T>` thành `Observable<R>`. Thực tế bạn chỉ cần `import { map } from 'rxjs'` và để TypeScript suy luận `T`, `R`. Tham số `index` là số thứ tự lần phát, bắt đầu từ `0` trong **mỗi subscription**:

```ts
import { from, map } from 'rxjs';

from(['A', 'B', 'C']).pipe(
  map((value, index) => `${index + 1}. ${value}`)
).subscribe(console.log);

// 1. A
// 2. B
// 3. C
```

Các đặc tính cần nhớ:

- `map` giữ nguyên **số lần `next`** và **thứ tự** khi hàm projection chạy thành công; nó không tự lọc, thêm, đợi hoặc phát lại giá trị.
- Với một lần `next` từ nguồn, projection chạy đồng bộ và giá trị kết quả được phát xuống subscriber ngay trong cùng quá trình xử lý thông báo. Tuy nhiên nguồn có thể phát bất đồng bộ, ví dụ HTTP hoặc sự kiện người dùng.
- `map` chuyển tiếp tín hiệu `complete` và `error` từ nguồn; nếu chính projection ném exception, Observable kết quả phát `error` và dừng subscription.
- Tạo `source$.pipe(map(...))` **không tự đăng ký**. Đối với nguồn cold như `HttpClient.get()`, công việc thường bắt đầu khi có subscriber (`AsyncPipe`, `toSignal()` hoặc `subscribe()`).

`map` không thay đổi bản chất hot/cold của nguồn. Nó chỉ mô tả việc biến đổi từng thông báo, còn producer và cách chia sẻ phụ thuộc nguồn cùng các operator khác.

## 3. Phân biệt `map` của Observable với `map` của mảng

Hai thao tác có tên giống nhau nhưng xử lý **hai cấp dữ liệu** khác nhau:

| Biểu thức | Đầu vào của callback | Kết quả |
| --- | --- | --- |
| `[1, 2, 3].map(x => x * 2)` | Từng phần tử của mảng tại thời điểm gọi hàm. | Một mảng mới `[2, 4, 6]`. |
| `of(1, 2, 3).pipe(map(x => x * 2))` | Từng lần phát `1`, `2`, `3`. | Một Observable phát `2`, `4`, `6`. |
| `of([1, 2, 3]).pipe(map(values => values.map(x => x * 2)))` | **Cả mảng** `[1, 2, 3]` được phát một lần. | Observable phát **một mảng** `[2, 4, 6]`. |
| `from([1, 2, 3]).pipe(map(x => x * 2))` | Từng phần tử vì `from(array)` phát chúng riêng lẻ. | Observable phát ba giá trị `2`, `4`, `6`. |

Ví dụ với API trả về danh sách sản phẩm:

```ts
import { HttpClient } from '@angular/common/http';
import { map } from 'rxjs';

interface ProductDto {
  id: number;
  name: string;
  priceVnd: number;
}

function loadProductNames(http: HttpClient) {
  return http.get<readonly ProductDto[]>('/api/products').pipe(
    // Một response là một mảng; Array.map biến đổi từng phần tử bên trong.
    map(products => products.map(product => product.name))
  );
}

// Kiểu suy ra: Observable<string[]>.
```

`HttpClient.get<readonly ProductDto[]>()` mặc định phát **một response là mảng** rồi hoàn thành. RxJS `map` ở bên ngoài xử lý một lần phát đó; `products.map` ở bên trong xử lý từng sản phẩm. Nhầm hai cấp này thường dẫn đến code như `map(product => product.name)` trong khi `product` thực sự có kiểu `readonly ProductDto[]`.

## 4. Thiết kế pipeline có kiểu rõ ràng từ DTO đến view model

Giả sử API trả về sản phẩm theo cấu trúc dành cho truyền dữ liệu; giao diện cần tên đã chuẩn hóa, nhãn giá và thông tin còn hàng. Tách kiểu API và kiểu hiển thị sẽ giúp nhận ra thay đổi hợp đồng dữ liệu khi biên dịch.

```ts
// product-models.ts
export interface ProductDto {
  id: number;
  name: string | null;
  priceVnd: number;
  availableQuantity: number;
  category: 'book' | 'course' | 'tool';
}

export interface ProductCardVm {
  id: number;
  title: string;
  priceLabel: string;
  availability: 'in-stock' | 'out-of-stock';
  categoryLabel: string;
}

const numberFormat = new Intl.NumberFormat('vi-VN', {
  style: 'currency',
  currency: 'VND'
});

export function toProductCard(dto: ProductDto): ProductCardVm {
  const categoryLabels: Record<ProductDto['category'], string> = {
    book: 'Sách',
    course: 'Khóa học',
    tool: 'Công cụ'
  };

  return {
    id: dto.id,
    title: dto.name?.trim() || 'Sản phẩm chưa có tên',
    priceLabel: numberFormat.format(dto.priceVnd),
    availability: dto.availableQuantity > 0 ? 'in-stock' : 'out-of-stock',
    categoryLabel: categoryLabels[dto.category]
  };
}
```

Phép biến đổi `ProductDto → ProductCardVm` là một hàm thuần theo dữ liệu đầu vào (định dạng số sử dụng locale/currency cố định). Không sửa `dto`, không phụ thuộc component và không gọi HTTP. `Record<ProductDto['category'], string>` buộc ánh xạ phải khai báo đủ ba loại; nếu API bổ sung một loại mới vào union, TypeScript có thể yêu cầu bổ sung nhãn tương ứng.

Đặt pipeline trong Angular service:

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, map, shareReplay } from 'rxjs';
import { ProductCardVm, ProductDto, toProductCard } from './product-models';

@Injectable({ providedIn: 'root' })
export class ProductsService {
  private readonly http = inject(HttpClient);

  readonly cards$: Observable<readonly ProductCardVm[]> = this.http
    .get<readonly ProductDto[]>('/api/products')
    .pipe(
      map(products => products.map(toProductCard)),
      shareReplay({ bufferSize: 1, refCount: true })
    );
}
```

Đọc luồng từ trái sang phải:

```text
HttpClient
  │  Observable<readonly ProductDto[]>
  ▼
map(products => products.map(toProductCard))
  │  Observable<ProductCardVm[]>
  ▼
shareReplay({ bufferSize: 1, refCount: true })
  │  Observable<readonly ProductCardVm[]>
  ▼
AsyncPipe / toSignal / một subscriber khác
```

Khai báo `cards$: Observable<readonly ProductCardVm[]>` ở ranh giới service giúp người sử dụng biết rõ kiểu và hạn chế việc vô tình sửa mảng từ phía ngoài. Kết quả của `Array.map` là một mảng mới, tương thích với `readonly ProductCardVm[]`. `shareReplay` trong ví dụ chỉ nhằm dùng chung **một Observable instance** giữa nhiều consumer và phát lại response gần nhất; nó không làm thay đổi phép biến đổi của `map`. Việc làm mới cache khi dữ liệu thay đổi vẫn cần được thiết kế riêng.

Trong component, `AsyncPipe` giữ subscription theo vòng đời view:

```ts
import { Component, inject } from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { ProductsService } from './products.service';

@Component({
  selector: 'app-product-list',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    @if (cards$ | async; as cards) {
      @for (card of cards; track card.id) {
        <article>
          <h3>{{ card.title }}</h3>
          <p>{{ card.priceLabel }} · {{ card.categoryLabel }}</p>
          <small>{{ card.availability }}</small>
        </article>
      }
    }
  `
})
export class ProductListComponent {
  readonly cards$ = inject(ProductsService).cards$;
}
```

Khi DTO thay đổi cấu trúc, lỗi TypeScript trong `toProductCard` giúp xác định chính xác ranh giới cần sửa. Tách hàm chuyển đổi khỏi UI cũng giúp unit test và tái sử dụng dễ hơn.

## 5. Suy luận kiểu, annotation và kiểm soát `null`

Không cần khai báo `<T, R>` cho mọi lần gọi `map`: khi upstream đã có kiểu, TypeScript tự suy ra kiểu của tham số `value` và kiểu giá trị trả về.

```ts
import { Observable, map, of } from 'rxjs';

const quantities$: Observable<number> = of(1, 2, 3);

const availability$ = quantities$.pipe(
  map(quantity => quantity > 0)
);
// Observable<boolean>.

const descriptions$: Observable<string> = quantities$.pipe(
  map((quantity): string => `Số lượng: ${quantity}`)
);
```

Annotation kiểu trả về `: string` ở callback là tùy chọn nhưng hữu ích ở những phép chuyển đổi nghiệp vụ dài: nếu ai đó vô tình trả `number | undefined`, trình biên dịch báo ngay tại callback. Đối với dữ liệu API chưa đáng tin cậy, generic của `HttpClient.get<T>()` **chỉ khai báo kiểu với TypeScript**, không kiểm tra JSON runtime. Cần validation/decoder tại biên dữ liệu nếu API có thể trả cấu trúc không đúng hợp đồng.

### 5.1. `map` không tự loại bỏ `null`

```ts
import { filter, map, of } from 'rxjs';

const raw$ = of('42', 'không hợp lệ', '0');

const parsed$ = raw$.pipe(
  map(text => {
    const value = Number(text);
    return Number.isFinite(value) ? value : null;
  })
);
// Observable<number | null>.

const validNumbers$ = parsed$.pipe(
  filter((value): value is number => value !== null)
);
// Observable<number>, phát 42 và 0.
```

`map` quyết định **giá trị của mỗi lần phát**; `filter` quyết định **giữ hay loại lần phát**. `filter(Boolean)` tuy ngắn nhưng có thể loại giá trị hợp lệ `0`, `false` hoặc chuỗi rỗng, đồng thời không diễn đạt rõ type guard mong muốn. Khi cần bỏ riêng `null`, hãy viết điều kiện chính xác và dùng type predicate như ví dụ.

Với trường tùy chọn, phép biến đổi nên chỉ rõ giá trị dự phòng:

```ts
interface AccountDto {
  id: number;
  displayName?: string | null;
}

interface AccountVm {
  id: number;
  label: string;
}

const toAccountVm = (account: AccountDto): AccountVm => ({
  id: account.id,
  label: account.displayName?.trim() || 'Chưa đặt tên'
});
```

Chọn `||` ở đây có chủ ý: chuỗi rỗng sau `trim()` cũng cần đổi thành tên dự phòng. `??` chỉ thay thế `null`/`undefined` và sẽ giữ nguyên `''`. Cần phân biệt hai hành vi trước khi quyết định.

### 5.2. Tránh `any`, ép kiểu và cast không cần thiết

```ts
// Tránh: mất khả năng kiểm tra kiểu dữ liệu thực tế.
const unsafe$ = of({ count: 1 } as any).pipe(
  map(value => value.count.toFixed(2))
);

// Nên: kiểu nguồn rõ, callback được kiểm tra đầy đủ.
interface CounterEvent { count: number }

const safe$ = of<CounterEvent>({ count: 1 }).pipe(
  map(event => event.count.toFixed(2))
);
// Observable<string>.
```

Không cần viết `map(value => value as TargetType)` để buộc dữ liệu “đúng kiểu”. Ép kiểu không biến đổi cấu trúc runtime và có thể che giấu lỗi hợp đồng API. Hãy tạo `TargetType` thật bằng một hàm mapper hoặc kiểm tra dữ liệu rồi mới thu hẹp kiểu.

## 6. Ghép `map` với các operator khác theo từng trách nhiệm

Một pipeline rõ ràng cho phép nhìn vào mỗi bước và biết nó chuyển kiểu hay điều phối sự kiện. Ví dụ nguồn từ biểu mẫu đã có kiểu `string`:

```ts
import { FormControl } from '@angular/forms';
import { debounceTime, distinctUntilChanged, map, startWith } from 'rxjs';

const keywordControl = new FormControl('', { nonNullable: true });

const normalizedKeyword$ = keywordControl.valueChanges.pipe(
  startWith(keywordControl.value),           // phát giá trị hiện tại khi subscribe
  map(text => text.trim().toLowerCase()),   // string → string
  debounceTime(300),                       // đợi đầu vào yên lặng
  distinctUntilChanged()                   // bỏ giá trị liên tiếp không đổi
);
// Observable<string>.
```

Đặt `map` chuẩn hóa **trước** `distinctUntilChanged` giúp các biến thể `' Angular '`, `'angular'` được xem như cùng một từ khóa; nếu so sánh trước khi chuẩn hóa thì hai chuỗi này không bằng nhau. Đặt `debounceTime` sau `map` giúp giảm các lần phát chuẩn hóa tới downstream mà không thay đổi ý nghĩa biến đổi. `startWith` phát giá trị đang có trong form khi subscription bắt đầu; `valueChanges` riêng lẻ không tự phát giá trị ban đầu.

| Operator | Câu hỏi mà nó giải quyết | Ảnh hưởng lên giá trị và số lần phát |
| --- | --- | --- |
| `map(project)` | Giá trị đầu ra được tính từ một đầu vào thế nào? | Một giá trị cho mỗi `next` đầu vào nếu không phát lỗi. |
| `filter(predicate)` | Giá trị này có nên đi tiếp không? | Có thể bỏ một số lần phát. |
| `distinctUntilChanged(compare?)` | Giá trị này có trùng với giá trị ngay trước không? | Bỏ các lần phát liên tiếp trùng theo bộ so sánh. |
| `debounceTime(ms)` | Nguồn đã yên lặng đủ lâu chưa? | Hoãn và có thể bỏ các lần phát khi sự kiện dồn dập. |
| `tap(effect)` | Cần quan sát/log một thông báo ở đây? | Giữ nguyên giá trị; dùng cho side effect có chủ đích. |
| `switchMap(project)` | Một giá trị mới có khởi chạy một Observable mới và hủy Observable cũ không? | Mỗi giá trị nguồn tạo inner Observable; chỉ inner mới nhất còn được theo dõi. |

### 6.1. `map` khác `switchMap` ở kiểu kết quả

Giả sử `userId$` có kiểu `Observable<number>` và `http` là `HttpClient`:

```ts
import { HttpClient } from '@angular/common/http';
import { Observable, map, switchMap } from 'rxjs';

interface UserDto { id: number; name: string }

function demonstrate(userId$: Observable<number>, http: HttpClient) {
  const nested$: Observable<Observable<UserDto>> = userId$.pipe(
    map(id => http.get<UserDto>(`/api/users/${id}`))
  );

  const flattened$: Observable<UserDto> = userId$.pipe(
    switchMap(id => http.get<UserDto>(`/api/users/${id}`))
  );

  return { nested$, flattened$ };
}
```

`map(id => http.get(...))` **chỉ tạo ra các Observable con** và phát những Observable này, không tự subscribe vào chúng để thực hiện request. `switchMap` subscribe vào inner Observable và hủy subscription của inner trước khi có ID mới. Nhờ vậy nó thường phù hợp với tra cứu theo lựa chọn mới nhất; `concatMap`, `mergeMap`, `exhaustMap` có chính sách xử lý inner khác và được chọn theo yêu cầu nghiệp vụ.

Nếu callback trả `Promise`, `map(async value => ...)` tạo `Observable<Promise<R>>` chứ không tự chờ Promise để phát `R`. Khi cần gộp công việc bất đồng bộ, dùng operator flattening thích hợp, chẳng hạn `switchMap(value => from(fetchSomething(value)))` với lưu ý **Promise/fetch có thể đã bắt đầu khi được tạo** và việc unsubscribe khỏi `from(Promise)` không tự abort request gốc.

### 6.2. Ví dụ tìm kiếm có hủy request cũ và biến đổi DTO

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { FormControl } from '@angular/forms';
import {
  Observable, catchError, debounceTime, distinctUntilChanged,
  map, of, shareReplay, startWith, switchMap
} from 'rxjs';

interface SearchHitDto {
  id: number;
  title: string | null;
  score: number;
}

interface SearchHitVm {
  id: number;
  label: string;
  relevancePercent: number;
}

function toSearchHitVm(hit: SearchHitDto): SearchHitVm {
  return {
    id: hit.id,
    label: hit.title?.trim() || '(Không có tiêu đề)',
    relevancePercent: Math.round(hit.score * 100)
  };
}

@Injectable()
export class SearchState {
  private readonly http = inject(HttpClient);
  readonly query = new FormControl('', { nonNullable: true });

  readonly hits$: Observable<readonly SearchHitVm[]> = this.query.valueChanges.pipe(
    startWith(this.query.value),
    map(value => value.trim().toLowerCase()),
    debounceTime(300),
    distinctUntilChanged(),
    switchMap(keyword => {
      if (keyword.length < 2) {
        return of([] as readonly SearchHitVm[]);
      }

      return this.http.get<readonly SearchHitDto[]>('/api/search', {
        params: { q: keyword }
      }).pipe(
        map(results => results.map(toSearchHitVm)),
        // Đặt bắt lỗi trong inner để lần tìm tiếp theo vẫn hoạt động.
        catchError(() => of([] as readonly SearchHitVm[]))
      );
    }),
    shareReplay({ bufferSize: 1, refCount: true })
  );
}
```

Đọc pipeline theo hợp đồng kiểu:

```text
FormControl<string>  →  valueChanges: Observable<string>
    └─ map chuẩn hóa → Observable<string>
    └─ debounce / distinct → Observable<string>
    └─ switchMap HTTP → Observable<readonly SearchHitVm[]>
          └─ HttpClient → Observable<readonly SearchHitDto[]>
          └─ map DTO[] → VM[]
          └─ catchError nội bộ → VM[] rỗng khi thất bại
    └─ shareReplay → Observable<readonly SearchHitVm[]>
```

`map` xuất hiện ở **hai mục đích khác nhau**: chuẩn hóa một từ khóa `string` và chuyển một mảng DTO thành mảng view model. `switchMap` chịu trách nhiệm hủy subscription HTTP cũ khi từ khóa mới đến; `shareReplay` giúp những subscriber cùng dùng một `hits$` instance tránh kích hoạt hai pipeline tìm kiếm riêng. Ví dụ gộp lỗi thành danh sách rỗng để ngắn gọn; ứng dụng thực tế thường cần lưu riêng **loading**, **empty** và **error**, vì dữ liệu rỗng không đồng nghĩa request thành công mà không tìm thấy kết quả.

**Lưu ý về hủy yêu cầu:** Khi dùng `HttpClient`, unsubscribe request chưa hoàn thành thường hủy request ở tầng client. Điều đó không bảo đảm server chưa nhận/xử lý request. Với API ghi dữ liệu hoặc nghiệp vụ không được bỏ dở, phải chọn chính sách flattening phù hợp thay vì mặc định dùng `switchMap`.

## 7. Hàm biến đổi thuần, bất biến và xử lý lỗi

Một mapper dễ kiểm thử thường chỉ phụ thuộc tham số, trả một đối tượng mới và không tạo side effect:

```ts
interface CartLineDto { productId: number; quantity: number; unitPriceVnd: number }
interface CartLineVm { productId: number; totalVnd: number }

const toCartLineVm = (line: CartLineDto): CartLineVm => ({
  productId: line.productId,
  totalVnd: line.quantity * line.unitPriceVnd
});
```

Không nên dùng `map` để âm thầm sửa nguồn:

```ts
import { map, of, tap } from 'rxjs';

const source$ = of({ count: 1 });

// Không nên: sửa trực tiếp object nhận được, gây khó kiểm soát trạng thái.
const mutated$ = source$.pipe(
  map(record => {
    record.count += 1;
    return record;
  })
);

// Nên: tạo object mới, giữ nguyên record nguồn.
const immutable$ = source$.pipe(
  map(record => ({ ...record, count: record.count + 1 }))
);

// Nếu chỉ cần log, dùng tap thay vì mượn map cho side effect.
const observed$ = source$.pipe(
  tap(record => console.log('Nguồn:', record))
);
```

Tương tự, tránh `.sort()` trực tiếp trên mảng dùng chung vì `Array.sort()` sửa mảng gốc. Có thể tạo bản sao trước khi sắp xếp:

```ts
const sortedProducts$ = products$.pipe(
  map(products => [...products].sort((a, b) => a.priceVnd - b.priceVnd))
);
```

Ở ví dụ này `products$` được hiểu là `Observable<readonly ProductDto[]>` đã khai báo ở phạm vi sử dụng. `map` không tự sao chép cấu trúc sâu; với object lồng nhau, cần lựa chọn cách tạo dữ liệu mới phù hợp để tránh sửa trạng thái mà nơi khác đang dùng.

### 7.1. Nếu projection ném lỗi thì sao?

```ts
import { catchError, map, of } from 'rxjs';

of('10', 'bad', '30').pipe(
  map(text => {
    const result = Number(text);
    if (!Number.isFinite(result)) {
      throw new Error(`Giá trị không hợp lệ: ${text}`);
    }
    return result;
  }),
  catchError(error => {
    console.error(error.message);
    return of(-1);
  })
).subscribe(console.log);

// 10
// (-1 được phát từ Observable dự phòng; 30 không được xử lý.)
// -1
```

Một exception trong callback `map` làm luồng phía trước **lỗi và kết thúc**; `catchError` ở đây thay thế bằng một Observable dự phòng, không “tiếp tục” phát các phần tử sau vị trí gây lỗi trong nguồn cũ. Nếu muốn bỏ từng bản ghi hỏng mà vẫn xử lý phần tử tiếp theo, hãy chuyển từng bản ghi sang kiểu kết quả có trạng thái hợp lệ/không hợp lệ, rồi dùng `filter` hoặc xử lý lỗi riêng cho từng tác vụ con. Với API bên ngoài, cần tách lỗi dữ liệu, lỗi mạng và thông báo UI nếu có yêu cầu tương ứng.

## 8. Kết hợp với Signals và NgRx

### 8.1. RxJS `map` và Signal `computed`

Signal mô tả **giá trị trạng thái hiện tại** được đọc đồng bộ; Observable mô tả **luồng phát thông báo theo thời gian**. Khi chỉ cần giá trị suy ra từ một Signal, dùng `computed` là trực tiếp nhất:

```ts
import { computed, signal } from '@angular/core';

const quantity = signal(2);
const unitPriceVnd = signal(150_000);

const totalVnd = computed(() => quantity() * unitPriceVnd());

console.log(totalVnd()); // 300000
quantity.set(3);
console.log(totalVnd()); // 450000
```

`computed` cache kết quả tính toán và cập nhật phụ thuộc theo cơ chế của Signals; nó không phát từng `next` như Observable. Không cần tạo `toObservable(quantity).pipe(map(...))` chỉ để tính tổng đơn giản từ hai Signal.

Ngược lại, khi đầu vào có bản chất sự kiện/asynchronous stream và cần `debounceTime`, `switchMap`, `catchError`, bạn có thể biến đổi trong RxJS trước khi đưa kết quả vào Signal:

```ts
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ProductsService } from './products.service';
import { ProductCardVm } from './product-models';

@Component({
  selector: 'app-product-count',
  standalone: true,
  template: `<p>Có {{ cards().length }} sản phẩm</p>`
})
export class ProductCountComponent {
  private readonly products = inject(ProductsService);

  readonly cards = toSignal(this.products.cards$, {
    initialValue: [] as readonly ProductCardVm[]
  });
}
```

`toSignal()` **đăng ký vào Observable ngay khi được tạo** trong injection context; với nguồn HTTP cold, thao tác này có thể kích hoạt HTTP tại thời điểm khởi tạo component. Subscription được dọn theo vòng đời injection context khi dùng cấu hình mặc định. Đừng tạo nhiều `toSignal` không cần thiết trong các hàm được gọi lặp lại; hãy xác định rõ quyền sở hữu stream và cache.

### 8.2. Biến đổi dữ liệu trong NgRx selector

Với trạng thái trong NgRx Store, thông tin để hiển thị có thể được suy ra bằng selector; không cần ghi mọi nhãn hiển thị trở lại Store:

```ts
import { createSelector } from '@ngrx/store';

interface CartLine {
  productId: number;
  quantity: number;
  unitPriceVnd: number;
}

interface CartState {
  lines: readonly CartLine[];
}

interface AppState {
  cart: CartState;
}

const selectCart = (state: AppState) => state.cart;

export const selectCartTotalVnd = createSelector(
  selectCart,
  cart => cart.lines.reduce(
    (total, line) => total + line.quantity * line.unitPriceVnd,
    0
  )
);
// MemoizedSelector<AppState, number> (kiểu cụ thể được suy luận).
```

Trong component dùng Store:

```ts
// Giả sử store đã được inject là Store<AppState>.
const total$ = store.select(selectCartTotalVnd); // Observable<number>

const totalLabel$ = total$.pipe(
  map(amount => `${amount.toLocaleString('vi-VN')} ₫`)
); // Observable<string>
```

NgRx selector có cơ chế memoization cho phép tính suy ra từ Store. RxJS `map` tiếp tục hữu ích khi consumer cần hình thức trình bày cụ thể. Nên đặt phép biến đổi **thuộc nghiệp vụ và dùng chung** trong hàm/selector có kiểu rõ; phép định dạng riêng cho view có thể nằm ở tầng trình bày. Tránh tạo side effect trong cả selector lẫn callback `map`.

## 9. Kiểm thử phép biến đổi và hợp đồng kiểu

Nên kiểm thử hàm mapper thuần riêng và kiểm thử ít nhất một pipeline RxJS thực tế. Kiểu TypeScript được kiểm tra lúc biên dịch; giá trị đúng và thứ tự thông báo cần được xác minh bằng test runtime.

### 9.1. Unit test mapper và pipeline đồng bộ

```ts
import { firstValueFrom, map, of, toArray } from 'rxjs';
import { toProductCard } from './product-models';

describe('map DTO thành view model', () => {
  it('đổi tên rỗng thành nhãn dự phòng mà không sửa DTO', () => {
    const dto = {
      id: 7,
      name: '  ',
      priceVnd: 120_000,
      availableQuantity: 0,
      category: 'book' as const
    };

    const vm = toProductCard(dto);

    expect(vm.id).toBe(7);
    expect(vm.title).toBe('Sản phẩm chưa có tên');
    expect(vm.availability).toBe('out-of-stock');
    expect(dto.name).toBe('  ');
  });

  it('map giữ thứ tự và phát đúng số phần tử', async () => {
    const values = await firstValueFrom(
      of(2, 4, 6).pipe(
        map(value => value * 3),
        toArray()
      )
    );

    expect(values).toEqual([6, 12, 18]);
  });
});
```

`toArray()` thu toàn bộ các lần phát vào một mảng **khi nguồn hoàn thành**. Nó phù hợp ở đây vì `of` hữu hạn; với `interval()` vô hạn mà không giới hạn bằng `take`, `toArray()` sẽ không bao giờ phát kết quả.

### 9.2. Test pipeline RxJS theo timeline

```ts
import { map } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('map không thay đổi vị trí phát hoặc thời điểm hoàn thành', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('-a-b-|', { a: 2, b: 5 });
    const transformed$ = source$.pipe(map(value => value * 10));

    expectObservable(transformed$).toBe('-x-y-|', {
      x: 20,
      y: 50
    });
  });
});
```

Marble `-a-b-|` biểu diễn hai thông báo giá trị rồi hoàn thành; `map` đổi nội dung thông báo thành `20`, `50` nhưng giữ mốc thời gian. Có thể thêm test `filter` để xác nhận trường hợp một lần phát bị loại, hoặc test `switchMap` để xác nhận kết quả request cũ bị bỏ khi đầu vào mới đến.

### 9.3. Kiểm thử HTTP mapping trong Angular

Với `ProductsService` ở mục 4, dùng `provideHttpClient()` và `provideHttpClientTesting()` trong `TestBed`; đăng ký vào `cards$`, gọi `HttpTestingController.expectOne('/api/products')`, `flush()` một mảng DTO rồi xác nhận giá trị view model thu được. Kiểm tra `verify()` để bảo đảm không còn request HTTP bất ngờ. Có thể tạo hai subscription vào cùng `cards$` trước khi `flush()` để xác minh chỉ có một request nhờ `shareReplay`.

Ví dụ khung kiểm thử:

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ProductsService } from './products.service';

it('chuyển response HTTP thành cards có kiểu xác định', () => {
  TestBed.configureTestingModule({
    providers: [provideHttpClient(), provideHttpClientTesting()]
  });

  const service = TestBed.inject(ProductsService);
  const controller = TestBed.inject(HttpTestingController);
  const emitted: string[][] = [];

  service.cards$.subscribe(cards => emitted.push(cards.map(card => card.title)));

  controller.expectOne('/api/products').flush([
    {
      id: 1,
      name: '  Angular  ',
      priceVnd: 100_000,
      availableQuantity: 3,
      category: 'course'
    }
  ]);

  expect(emitted).toEqual([['Angular']]);
  controller.verify();
});
```

Test xác nhận DTO có khoảng trắng được chuyển thành nhãn không thừa khoảng trắng và request được xử lý; không phụ thuộc giao diện cụ thể. Khi pipeline tăng thêm chính sách loading/error, mở rộng test để bao quát các trạng thái đó.

## 10. Những lỗi thiết kế thường gặp

| Biểu hiện | Vì sao xảy ra | Cách khắc phục |
| --- | --- | --- |
| TypeScript báo `Property 'name' does not exist on type ProductDto[]`. | RxJS `map` đang nhận **cả mảng response**, không nhận từng phần tử. | Dùng `map(items => items.map(item => item.name))`. |
| Kết quả có kiểu `Observable<Observable<T>>`. | Callback `map` trả một Observable. | Dùng `switchMap`/`concatMap`/`mergeMap`/`exhaustMap` theo chính sách bất đồng bộ. |
| Kết quả có kiểu `Observable<Promise<T>>`. | Callback `map(async ...)` trả Promise. | Chuyển Promise thành inner Observable và dùng flattening phù hợp. |
| Pipeline lan truyền `any` và runtime lỗi thuộc tính. | Kiểu nguồn không rõ hoặc dùng cast thay validation. | Khai báo DTO/VM cụ thể; kiểm tra dữ liệu runtime khi cần. |
| `filter(Boolean)` làm mất `0`. | Truthiness không tương đương với kiểm tra `null`. | Dùng type guard `value !== null` hoặc predicate nghiệp vụ tường minh. |
| Sau `map` một phần khác của ứng dụng thấy object bị sửa. | Mapper mutate object/mảng nguồn. | Trả object/mảng mới; giữ phép biến đổi thuần. |
| Hai consumer tạo request trùng. | Hai subscription vào nguồn cold hoặc tạo hai pipeline khác nhau. | Giữ cùng một Observable instance, cân nhắc `shareReplay` và lifecycle/cache. |
| Từ khóa cũ ghi đè kết quả tìm kiếm mới. | Dùng `map` hoặc subscribe lồng nhau để gọi HTTP. | Dùng `switchMap` điều phối request và `map` cho dữ liệu response. |
| Luồng ngừng sau một bản ghi lỗi. | Callback `map` ném exception. | Mô hình hóa giá trị không hợp lệ bằng kiểu kết quả hoặc xử lý lỗi ở scope phù hợp. |
| Giá trị giao diện thay đổi nhưng selector không cập nhật như mong muốn. | Trạng thái bị mutate tại chỗ, làm mất ý nghĩa tham chiếu/memoization. | Tuân thủ bất biến của NgRx/Signals và tạo giá trị mới ở ranh giới thích hợp. |

## 11. Bài tập tự luyện

### Bài 1 — Dự đoán kiểu và kết quả

Cho đoạn mã:

```ts
import { map, of } from 'rxjs';

const values$ = of([1, 2], [3]);
const result$ = values$.pipe(
  map(items => items.map(item => `#${item}`))
);

result$.subscribe(console.log);
```

Hãy xác định kiểu của `result$`, số lần phát và nội dung từng lần phát. Giải thích vì sao kết quả không phải ba chuỗi riêng lẻ.

### Bài 2 — Bảo toàn `0` khi lọc

Một luồng nhận các chuỗi `['0', '5', 'N/A', '12']`. Hãy viết pipeline chuyển chuỗi hợp lệ thành `number`, bỏ riêng chuỗi không chuyển được và bảo đảm `0` vẫn được giữ. Khai báo kiểu cuối là `Observable<number>`.

### Bài 3 — Chuyển đổi response HTTP có kiểu

API trả `Observable<readonly OrderDto[]>` với:

```ts
interface OrderDto {
  orderId: string;
  totalVnd: number;
  paid: boolean;
}

interface OrderRowVm {
  id: string;
  totalLabel: string;
  state: 'paid' | 'unpaid';
}
```

Viết hàm `toOrderRow(dto: OrderDto): OrderRowVm` và pipeline `map` tạo `Observable<readonly OrderRowVm[]>`. Không sửa DTO và không dùng `any`. Nếu hai component cùng cần danh sách, bạn đặt stream chia sẻ ở đâu?

### Bài 4 — Chọn operator đúng vai trò

Người dùng chọn `customerId` mới trước khi request tải khách hàng cũ hoàn thành. Muốn chỉ hiển thị dữ liệu của khách hàng được chọn mới nhất, nên dùng `map` hay `switchMap` ở bước gọi HTTP? `map` còn dùng vào bước nào sau khi nhận response? Làm thế nào để kiểm thử yêu cầu cũ không cập nhật UI?

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. `Observable<string[]>`: hai lần phát là `['#1', '#2']` và `['#3']`. `of([1, 2], [3])` phát **hai mảng**; RxJS `map` xử lý từng mảng và `Array.map` xử lý từng phần tử trong mảng đó.
2. Dùng `from(['0', '5', 'N/A', '12']).pipe(map(text => { const n = Number(text); return Number.isFinite(n) ? n : null; }), filter((n): n is number => n !== null))`. Kết quả lần lượt `0`, `5`, `12`.
3. Mapper trả `{ id: dto.orderId, totalLabel: new Intl.NumberFormat('vi-VN', { style: 'currency', currency: 'VND' }).format(dto.totalVnd), state: dto.paid ? 'paid' : 'unpaid' }`. Pipeline `orders$.pipe(map(items => items.map(toOrderRow)))` có đầu ra `Observable<OrderRowVm[]>`, tương thích với `Observable<readonly OrderRowVm[]>`. Để dùng chung, tạo/giữ một instance có `shareReplay` ở service hoặc scope phù hợp và thiết kế làm mới dữ liệu.
4. Dùng `switchMap(id => http.get<CustomerDto>(...))` để hủy subscription request cũ, sau đó `map(toCustomerVm)` để chuyển dữ liệu cho UI. Trong test phát hai ID liên tiếp, hoàn thành response mới và xác nhận response cũ không còn thay đổi giá trị hiển thị; với Angular có thể kiểm tra trạng thái request hủy bằng `HttpTestingController`.

</details>

## 12. Checklist khi viết một pipeline `map`

Trước khi chấp nhận một phép biến đổi, hãy kiểm tra: **kiểu nguồn có đúng với giá trị phát ra ở runtime không; callback nhận một phần tử hay một mảng; kiểu đầu ra đã diễn tả đủ `null`/`undefined` chưa; phép biến đổi có thuần và không mutate dữ liệu không; thao tác này chỉ biến đổi giá trị hay còn tạo công việc bất đồng bộ; subscription thuộc về ai; những tình huống lỗi đã được mô hình hóa và kiểm thử chưa?**

Một pipeline có kiểu rõ ràng không chỉ giúp IDE gợi ý tốt hơn: nó cho biết **hợp đồng của từng chặng dữ liệu**, đặt đúng ranh giới giữa DTO và trạng thái dùng cho Angular, đồng thời làm lộ lỗi điều phối request ngay khi bạn vô tình tạo `Observable<Observable<T>>` thay cho `Observable<T>`. `map` làm một việc đơn giản và có thể dự đoán; kết hợp nó với `filter` cho điều kiện giữ giá trị, `switchMap` cho bất đồng bộ và Signals/NgRx cho trạng thái giúp ứng dụng dễ đọc, dễ bảo trì và dễ kiểm thử hơn.
