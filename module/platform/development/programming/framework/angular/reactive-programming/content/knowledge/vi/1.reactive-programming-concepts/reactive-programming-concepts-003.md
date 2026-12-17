# Phân biệt giá trị hiện tại, sự kiện và chuỗi giá trị theo thời gian

Trong lập trình phản ứng (reactive programming), ba câu hỏi nghe có vẻ giống nhau nhưng dẫn tới ba cách mô hình hóa khác nhau:

- **Giá trị hiện tại (current value/state):** *Bây giờ dữ liệu là gì?*
- **Sự kiện (event):** *Điều gì vừa xảy ra?*
- **Chuỗi giá trị theo thời gian (stream):** *Những giá trị hoặc thông báo nào xuất hiện, theo thứ tự nào, tại những thời điểm nào?*

Phân biệt đúng ba khái niệm giúp chọn **Angular Signals** để biểu diễn trạng thái hiện tại và giá trị suy ra, **RxJS** để xử lý chuỗi thông báo đồng bộ hoặc bất đồng bộ, và **NgRx** khi cần tổ chức hành động, trạng thái cùng các chuyển đổi có thể kiểm soát và kiểm thử. Đây là nền tảng cho việc quản lý đăng ký (subscription), hủy yêu cầu cũ và tránh làm mất những sự kiện quan trọng.

## 1. Một tình huống, ba góc nhìn

Giả sử người dùng đang tìm sản phẩm trong một ô nhập liệu:

1. Lúc mở trang, ô tìm kiếm chứa chuỗi rỗng `""`.
2. Người dùng gõ `r`, sau đó gõ tiếp thành `rx`.
3. Người dùng tiếp tục thêm `j` để thành `rxj`.

Có thể quan sát cùng hoạt động đó theo ba cách:

| Góc nhìn | Dữ liệu quan tâm | Câu hỏi được trả lời |
|---|---|---|
| Giá trị hiện tại | `query = "rxj"` tại thời điểm đang đọc | Ô tìm kiếm đang chứa gì? |
| Sự kiện | Một lần nhập liệu vừa xảy ra, có thể mang theo giá trị mới | Người dùng vừa làm gì? |
| Chuỗi theo thời gian | `"r" → "rx" → "rxj"`, kèm thứ tự và thời điểm phát ra | Từ lúc bắt đầu theo dõi, các giá trị đến như thế nào? |

Một dòng thời gian minh họa:

```text
Thời điểm                  t0           t1           t2           t3
Sự kiện nhập liệu           —        nhập "r"    nhập "rx"   nhập "rxj"
Giá trị query hiện tại     ""           "r"          "rx"         "rxj"
Các giá trị được phát ra    —            "r"          "rx"         "rxj"
                                         └──────── stream ─────────┘
```

Tại `t3`, đọc trạng thái chỉ cho ta `"rxj"`; bản thân trạng thái **không kể lại** đã có các bước `"r"` và `"rx"`. Một sự kiện tại `t2` nói rằng *đã xảy ra một lần nhập liệu*; nó không mặc nhiên mô tả toàn bộ trạng thái ứng dụng. Còn stream cho phép xử lý từng thông báo theo thời gian.

Ba khái niệm **không phải ba loại dữ liệu loại trừ nhau**. Một sự kiện có thể mang giá trị; một stream có thể phát các sự kiện; một stream khác có thể phát các ảnh chụp trạng thái; và mỗi lần đọc Signal là lấy giá trị hiện tại của một trạng thái có khả năng thay đổi.

## 2. Giải nghĩa từng khái niệm

### 2.1. Giá trị hiện tại: một câu trả lời tại thời điểm đọc

Giá trị hiện tại là thông tin có ý nghĩa *ở thời điểm này*, chẳng hạn:

- Tổng tiền giỏ hàng hiện là `250000` đồng.
- Người dùng hiện đã đăng nhập hay chưa.
- Từ khóa tìm kiếm hiện là `"Angular"`.
- Trạng thái tải dữ liệu hiện là `"loading"`, `"success"` hoặc `"error"`.

Một biến JavaScript thông thường có thể lưu một giá trị; **Signal** của Angular còn cho phép Angular theo dõi nơi đọc giá trị đó và cập nhật các phần phụ thuộc khi giá trị thay đổi:

```ts
import { computed, signal } from '@angular/core';

const quantity = signal(1);
const unitPrice = signal(50_000);
const total = computed(() => quantity() * unitPrice());

console.log(quantity()); // 1: giá trị hiện tại
console.log(total());    // 50000: giá trị suy ra hiện tại

quantity.set(2);
console.log(total());    // 100000
```

- `quantity()` đọc **giá trị hiện tại** của Signal; `quantity.set(...)` hoặc `quantity.update(...)` thay đổi nó.
- `computed(...)` mô tả giá trị suy ra từ những Signal được đọc trong hàm tính. Angular tự theo dõi phụ thuộc và làm mới kết quả khi cần.
- Signal không tự lưu toàn bộ lịch sử `1 → 2 → ...`. Nếu cần lịch sử, phải mô hình hóa và lưu riêng.
- Theo cơ chế so sánh mặc định của Signal (tương đương `Object.is`), gán lại cùng giá trị không được xem là thay đổi để thông báo cho các phần phụ thuộc.

**Cảnh báo về từ “hiện tại”:** `quantity()` là giá trị hiện tại mỗi lần gọi; còn `const snapshot = quantity()` chỉ là **bản chụp** ở thời điểm câu lệnh chạy. Biến `snapshot` không tự cập nhật khi Signal thay đổi.

### 2.2. Sự kiện: một lần xảy ra, kể cả khi dữ liệu không đổi

Sự kiện là một **lần phát sinh hành động hoặc sự việc có ý nghĩa**: nhấn nút Lưu, kết nối mất, đơn hàng được xác nhận, bộ đếm thời gian phát tín hiệu, hoặc server gửi thông báo mới.

Ví dụ người dùng nhấn **Lưu** hai lần khi nội dung biểu mẫu không hề thay đổi:

```text
Thời điểm:           t0           t1               t2
Nội dung form:     "Bản A"      "Bản A"          "Bản A"
Sự kiện lưu:          —      SaveRequested    SaveRequested
Số lần yêu cầu:       0            1                2
```

Hai lần nhấn tạo **hai sự kiện riêng biệt**, mặc dù giá trị hiện tại của biểu mẫu giống hệt nhau. Nếu dùng một `signal("Bản A")` để biểu diễn mỗi lần bấm, lần bấm thứ hai có thể không gây ra thay đổi Signal và bị bỏ sót về mặt ngữ nghĩa.

Trong Angular, một nút có thể phát sự kiện ra component cha:

```ts
import { Component, output } from '@angular/core';

@Component({
  selector: 'app-save-button',
  standalone: true,
  template: `<button type="button" (click)="saveRequested.emit()">Lưu</button>`
})
export class SaveButtonComponent {
  readonly saveRequested = output<void>();
}
```

Mỗi lần bấm gọi `emit()`, dù nội dung được lưu có thay đổi hay không. Sự kiện có thể mang `payload`, chẳng hạn `{ orderId: 'A01' }`, nhưng **payload không biến sự kiện thành nơi lưu trạng thái hiện tại**. Cần phân biệt một lần “đơn hàng A01 đã được thanh toán” với câu hỏi “đơn hàng A01 hiện ở trạng thái nào?”.

### 2.3. Stream: một luồng thông báo có thứ tự theo thời gian

Stream là cách xem dữ liệu như **một chuỗi thông báo đến theo thời gian**. Trong Angular, RxJS `Observable<T>` là một mô hình quan trọng cho luồng này.

```ts
import { fromEvent, map } from 'rxjs';

const input = document.querySelector<HTMLInputElement>('#search')!;

const queryChanges$ = fromEvent<InputEvent>(input, 'input').pipe(
  map(() => input.value)
);

const subscription = queryChanges$.subscribe(query => {
  console.log('Giá trị vừa phát ra:', query);
});

// Khi không còn cần theo dõi:
// subscription.unsubscribe();
```

Ở đây:

- `fromEvent(...)` chuyển những lần phát sinh DOM event thành một Observable.
- `map(...)` biến mỗi sự kiện thành giá trị trong ô nhập liệu.
- `subscribe(...)` đăng ký xử lý từng giá trị được phát; `unsubscribe()` ngừng đăng ký.
- Dấu `$` cuối tên biến là quy ước thường dùng cho Observable, không phải cú pháp bắt buộc của JavaScript.

Một Observable **không nhất thiết nắm sẵn một “giá trị hiện tại” để đọc trực tiếp**. Ví dụ, `FormControl.valueChanges` phát giá trị khi có cập nhật, nhưng bản thân Observable đó không phải API để đọc ngay giá trị form; muốn đọc ngay, dùng `formControl.value`. Tương tự, Observable từ một yêu cầu HTTP thường phát kết quả rồi hoàn tất, trong khi Observable từ sự kiện click có thể phát liên tục.

Observable có các thông báo `next` (giá trị), `error` (lỗi) và `complete` (hoàn tất). Lỗi hoặc hoàn tất kết thúc một subscription tương ứng. Cũng cần phân biệt **nguồn cold** (thường bắt đầu công việc riêng cho mỗi subscription, như `HttpClient.get`) và **nguồn hot** (nhiều người cùng quan sát một nguồn sự kiện như DOM hoặc `Subject`). Một số cấu trúc đặc biệt như `BehaviorSubject` có lưu giá trị mới nhất, nhưng đặc tính đó không đúng với mọi Observable.

## 3. Bảng đối chiếu để chọn mô hình

| Tiêu chí | Giá trị hiện tại | Sự kiện | Stream theo thời gian |
|---|---|---|---|
| Câu hỏi cốt lõi | “Bây giờ là gì?” | “Điều gì vừa xảy ra?” | “Những thông báo nào đã/đang đến?” |
| Đơn vị ý nghĩa | Giá trị ở một thời điểm | Một lần xảy ra | Chuỗi lần phát theo thời gian |
| Có thể lặp cùng dữ liệu? | Có thể giữ nguyên, không tạo thay đổi mới | Có; hai sự kiện vẫn là hai lần | Có; hai lần `next` có thể có cùng giá trị |
| Có tự giữ lịch sử? | Không | Không, nếu không ghi lại | Không mặc định; người đăng ký chỉ thấy thông báo theo chính sách của nguồn |
| Có đọc ngay được không? | Có, nếu có nơi lưu trạng thái | Không; sự kiện chỉ có nghĩa khi xảy ra | Không nói chung; phụ thuộc nguồn và cơ chế lưu/phát lại |
| Ví dụ Angular | `signal`, `computed`, `store.selectSignal(...)` | DOM `click`, `output()`, NgRx action | `valueChanges`, `HttpClient.get(...)`, `store.select(...)`, `actions$` |
| Lỗi thiết kế thường gặp | Dùng cùng một giá trị không đổi để báo nhiều lần xảy ra | Coi payload là toàn bộ trạng thái | Tưởng mọi Observable đều có giá trị hiện tại hoặc tự hủy khi không cần |

Điểm mấu chốt: **Signal nhấn mạnh việc đọc giá trị hiện tại**; **event nhấn mạnh sự xuất hiện của từng lần xảy ra**; **Observable nhấn mạnh quá trình phát và nhận thông báo**. NgRx kết hợp các góc nhìn đó ở quy mô quản lý trạng thái ứng dụng.

## 4. Áp dụng trong Angular: chọn Signals, RxJS hay NgRx?

### 4.1. Dùng Signals cho trạng thái giao diện và giá trị suy ra

Giả sử một giỏ hàng chỉ cần hiển thị số lượng và thành tiền:

```ts
import { Component, computed, signal } from '@angular/core';

@Component({
  selector: 'app-cart',
  standalone: true,
  template: `
    <p>Số lượng: {{ quantity() }}</p>
    <p>Thành tiền: {{ total() }} đồng</p>
    <button type="button" (click)="increase()">Thêm một sản phẩm</button>
  `
})
export class CartComponent {
  readonly quantity = signal(1);
  readonly unitPrice = signal(50_000);
  readonly total = computed(() => this.quantity() * this.unitPrice());

  increase(): void {
    this.quantity.update(value => value + 1);
  }
}
```

Một lần click **là sự kiện**; `increase()` chuyển nó thành **cập nhật trạng thái**; `quantity()` và `total()` trả lời câu hỏi “hiện tại là bao nhiêu?”. Mỗi lần click được xử lý để cộng thêm một đơn vị, nhưng người dùng giao diện thường chỉ cần thấy tổng mới nhất.

Không cần tự tạo subscription chỉ để tính `total`: `computed` đã mô tả quan hệ phụ thuộc giữa các trạng thái.

### 4.2. Dùng RxJS để xử lý chuỗi nhập liệu và yêu cầu bất đồng bộ

Một ô tìm kiếm sản phẩm thường cần các bước nối tiếp: nhận giá trị, chờ người dùng tạm dừng gõ, bỏ qua từ khóa trùng, gọi API và **bỏ theo dõi yêu cầu cũ** khi có từ khóa mới.

```ts
import { HttpClient } from '@angular/common/http';
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { catchError, debounceTime, distinctUntilChanged, map, of, switchMap } from 'rxjs';

interface Product {
  id: string;
  name: string;
}

@Component({
  selector: 'app-product-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <input [formControl]="queryControl" placeholder="Tìm sản phẩm" />
    <ul>
      @for (product of results(); track product.id) {
        <li>{{ product.name }}</li>
      }
    </ul>
  `
})
export class ProductSearchComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  readonly queryControl = new FormControl('', { nonNullable: true });
  readonly results = signal<Product[]>([]);

  constructor() {
    this.queryControl.valueChanges.pipe(
      map(value => value.trim()),
      debounceTime(300),
      distinctUntilChanged(),
      switchMap(query =>
        query
          ? this.http.get<Product[]>('/api/products', { params: { q: query } }).pipe(
              catchError(() => of([] as Product[]))
            )
          : of([] as Product[])
      ),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(products => this.results.set(products));
  }
}
```

Ví dụ giả định ứng dụng đã cấu hình `HttpClient` bằng `provideHttpClient()` và có API `GET /api/products?q=...` trả về mảng sản phẩm. Kết quả rỗng khi lỗi chỉ để ví dụ ngắn gọn; ứng dụng thực tế nên có trạng thái lỗi riêng.

Nhìn theo ba khái niệm:

1. **Sự kiện:** Mỗi thay đổi của `FormControl` là một lần cập nhật; DOM input là một nguồn sự kiện khi người dùng nhập.
2. **Stream:** `valueChanges` phát chuỗi các giá trị form. `map` chuẩn hóa dữ liệu, `debounceTime(300)` chờ 300 ms yên lặng, `distinctUntilChanged()` lọc các giá trị liên tiếp giống nhau.
3. **Stream bất đồng bộ:** `switchMap` đăng ký Observable HTTP mới; khi *giá trị mới đi qua các bước debounce/lọc và đến `switchMap`*, subscription HTTP trước bị hủy. Với `HttpClient`, việc hủy subscription có thể hủy yêu cầu đang diễn ra ở phía client, giúp kết quả cũ không ghi đè kết quả mới.
4. **Giá trị hiện tại:** `results` lưu danh sách sản phẩm mới nhất để template đọc qua `results()`.
5. **Vòng đời:** `takeUntilDestroyed(this.destroyRef)` dừng subscription thủ công khi component bị hủy, kể cả khi luồng chưa tự hoàn tất.

Lưu ý: `switchMap` **không giữ mọi kết quả của mọi lần tìm kiếm**; nó ưu tiên Observable mới nhất. Đối với bài toán phải xử lý **từng lần thanh toán hoặc từng yêu cầu lưu**, tự động thay thế tác vụ cũ có thể làm mất công việc cần thiết. Lúc đó phải cân nhắc `concatMap` (xếp hàng), `mergeMap` (cho phép song song), hoặc `exhaustMap` (bỏ qua yêu cầu mới khi đang xử lý), tùy yêu cầu nghiệp vụ.

### 4.3. NgRx: action là lần xảy ra, Store là trạng thái

Với ứng dụng nhiều màn hình, NgRx giúp tách thông điệp **“đã có hành động gì”** khỏi **“trạng thái sau khi xử lý là gì”**.

```ts
import {
  createAction, createFeatureSelector, createReducer,
  createSelector, on, props
} from '@ngrx/store';

export interface SearchState {
  query: string;
}

const initialState: SearchState = { query: '' };

export const queryChanged = createAction(
  '[Search] Query Changed',
  props<{ query: string }>()
);

export const searchReducer = createReducer(
  initialState,
  on(queryChanged, (state, { query }) => ({ ...state, query }))
);

export const selectSearchState =
  createFeatureSelector<SearchState>('search');

export const selectQuery = createSelector(
  selectSearchState,
  state => state.query
);
```

Giả sử reducer đã được đăng ký với khóa `search` (chẳng hạn `provideStore({ search: searchReducer })`). Trong một component:

```ts
import { inject } from '@angular/core';
import { Store } from '@ngrx/store';

// Trong thân class component:
private readonly store = inject(Store);

readonly currentQuery = this.store.selectSignal(selectQuery);
readonly query$ = this.store.select(selectQuery);

onQueryInput(query: string): void {
  this.store.dispatch(queryChanged({ query }));
}
```

- `queryChanged({ query })` là **action**, đại diện cho mỗi lần phát thông điệp thay đổi từ khóa. Dispatch hai lần có nghĩa là có hai action được gửi.
- `searchReducer` tạo trạng thái mới từ trạng thái cũ và action. Reducer phải đồng bộ và thuần, không gọi HTTP tại đây.
- `currentQuery()` là **giá trị hiện tại** của selector dưới dạng Signal.
- `query$` là **stream** các giá trị được selector phát theo thời gian; nó có thể không phát lại khi giá trị được chọn vẫn bằng giá trị trước.
- `Actions` kết hợp `ofType(queryChanged)` có thể dùng để theo dõi các action tương ứng trong NgRx Effects. Tác vụ HTTP bất đồng bộ thường được xử lý trong Effect bằng toán tử RxJS phù hợp.

Vì vậy, **hai action cùng payload không nhất thiết tạo ra hai lần cập nhật hiển thị**. Một action được ghi nhận là một lần xảy ra; selector chỉ phản ánh dữ liệu trạng thái được chọn sau các lần xử lý.

## 5. Chuyển giữa Observable và Signal: giữ đúng ngữ nghĩa

Angular cung cấp các tiện ích tương tác giữa RxJS và Signals trong `@angular/core/rxjs-interop`.

```ts
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { FormControl } from '@angular/forms';

// Trong class component, trong ngữ cảnh Angular injection:
readonly queryControl = new FormControl('', { nonNullable: true });

// Observable thay đổi form -> Signal lưu giá trị mới nhất:
readonly currentQuery = toSignal(this.queryControl.valueChanges, {
  initialValue: this.queryControl.value
});

// Signal -> Observable phát khi giá trị Signal được ghi nhận:
readonly query$ = toObservable(this.currentQuery);
```

Khi dùng hai chiều chuyển đổi, cần nhớ:

- `toSignal(observable$, { initialValue })` đăng ký theo dõi Observable và giữ **giá trị mới nhất**. `initialValue` cung cấp giá trị để đọc trước khi nguồn phát lần đầu. Khi tạo trong ngữ cảnh Angular injection, subscription mặc định được dọn khi ngữ cảnh đó bị hủy.
- `toObservable(signal)` biến việc quan sát Signal thành Observable. Việc phát các cập nhật phụ thuộc vào cơ chế ổn định của Signal/effect; **nhiều lần `set()` đồng bộ liên tiếp có thể chỉ tạo một lần phát giá trị cuối cùng**.
- Vì vậy, không dùng `toObservable(signal)` như một “nhật ký sự kiện” phải bảo toàn từng lần click. Nếu cần đếm hay xử lý mọi click, hãy giữ nguồn sự kiện riêng.
- Không gọi `toSignal(...)` lặp đi lặp lại chỉ để đọc giá trị trong template hoặc trong hàm xử lý; nên tạo một lần, giữ tham chiếu Signal và đọc qua `()`.

Sơ đồ quan hệ khái niệm:

```mermaid
flowchart LR
  E["Sự kiện: input/click/action"] --> O["Stream: Observable"]
  O --> P["Toán tử RxJS: lọc, đợi, chuyển đổi, hủy"]
  P --> S["Trạng thái hiện tại: Signal hoặc NgRx Store"]
  S --> V["Giao diện đọc giá trị hiện tại"]
  S -. "toObservable: quan sát trạng thái" .-> O
```

Mũi tên nét đứt chỉ việc **quan sát sự thay đổi trạng thái**, không có nghĩa khôi phục được những sự kiện gốc trước đó.

## 6. Những nhầm lẫn thường gặp

**“Signal là stream vì nó đổi theo thời gian.”** Signal có thể được quan sát một cách phản ứng, nhưng API đọc cốt lõi của Signal là `signal()`, trả về giá trị hiện tại. Nó không tự biểu diễn tất cả lần phát như một nhật ký sự kiện. Khi cần xử lý thời gian, hủy, gom hoặc phối hợp nguồn bất đồng bộ, Observable thường phù hợp hơn.

**“Mọi Observable đều là luồng sự kiện người dùng.”** Không đúng. `HttpClient.get(...)` phát dữ liệu trả về từ HTTP; `store.select(...)` phát trạng thái được chọn; `interval(...)` phát số theo nhịp thời gian; `fromEvent(...)` mới là ví dụ trực tiếp của luồng sự kiện DOM. Tất cả có thể là Observable nhưng ý nghĩa từng giá trị khác nhau.

**“Đăng ký Observable là luôn nhận được giá trị mới nhất ngay lập tức.”** Tùy nguồn. `BehaviorSubject` lưu một giá trị hiện tại và phát cho subscriber mới; `Subject` thường không phát lại giá trị cũ; `FormControl.valueChanges` không phát giá trị ban đầu chỉ vì vừa subscribe. Có thể dùng `startWith(control.value)` nếu luồng xử lý cần cả trạng thái form lúc khởi tạo.

**“Lần nhập nào cũng phải gọi API.”** Với tìm kiếm, có thể giảm số lần gọi bằng `debounceTime`, lọc trùng bằng `distinctUntilChanged` và thay thế yêu cầu cũ bằng `switchMap`. Với nghiệp vụ phải lưu mọi thao tác, quy tắc lựa chọn toán tử sẽ khác.

**“Đã unsubscribe thì trạng thái UI tự quay lại trước đó.”** Không. Unsubscribe dừng nhận thông báo từ subscription; trạng thái đã ghi vào Signal/Store không tự được khôi phục. Muốn có rollback, phải xây dựng chuyển đổi trạng thái tương ứng.

**“Effect dùng thay computed để tính mọi giá trị phụ thuộc.”** Với trạng thái suy ra thuần túy, nên dùng `computed`. Angular `effect` phù hợp cho đồng bộ với hệ thống ngoài hoặc tác dụng phụ cần thiết; không nên dùng để nối các lần ghi state qua nhiều effect khi có thể diễn đạt bằng quan hệ suy ra.

## 7. Bài tập phân loại và tự đối chiếu

### Bài tập A — Phân biệt nguồn và ý nghĩa

Với các biểu thức sau, hãy chọn góc nhìn chính: **giá trị hiện tại**, **sự kiện**, hay **stream**.

| Ký hiệu | Biểu thức hoặc hiện tượng |
|---|---|
| A | `cartTotal()` với `cartTotal` là một Signal |
| B | Người dùng nhấn nút “Đặt hàng” hai lần |
| C | `emailControl.valueChanges` |
| D | `store.select(selectCartTotal)` |
| E | `store.selectSignal(selectCartTotal)()` |
| F | NgRx `actions$.pipe(ofType(orderSubmitted))` |

Thử trả lời trước khi xem phần đối chiếu.

<details>
<summary>Đáp án và giải thích</summary>

- **A — giá trị hiện tại:** đọc kết quả Signal ngay lúc gọi.
- **B — hai sự kiện:** hai lần nhấn cần được xem xét riêng dù giỏ hàng không thay đổi.
- **C — stream:** Observable của các giá trị FormControl khi được cập nhật.
- **D — stream:** Observable các giá trị được selector chọn qua thời gian.
- **E — giá trị hiện tại:** đọc kết quả selector dưới dạng Signal tại thời điểm gọi.
- **F — stream của sự kiện/action:** từng thông báo trong stream là một action phù hợp bộ lọc.

</details>

### Bài tập B — Xem điều gì bị giữ lại

Cho trạng thái giỏ hàng khởi đầu là `quantity = 1`, lần lượt xảy ra ba lần click “Thêm sản phẩm”. Mỗi click gọi `quantity.update(n => n + 1)`.

1. Có bao nhiêu **sự kiện** click?
2. Đọc `quantity()` sau cùng cho giá trị nào?
3. Chỉ đọc `quantity()` có biết chính xác số lần click trước đó không?
4. Nếu cần gửi **mọi lần** nhấn “Thanh toán” lên hệ thống nghiệp vụ, có nên chuyển mọi click thành `paymentSignal.set('requested')` rồi chỉ quan sát sự thay đổi Signal đó không?

<details>
<summary>Đáp án và giải thích</summary>

1. Có **3** sự kiện click.
2. `quantity()` trả về **4**.
3. **Không.** Giá trị 4 có thể đến từ nhiều chuỗi thao tác khác nhau, kể cả cập nhật trực tiếp hoặc khôi phục từ dữ liệu đã lưu.
4. **Không nên.** Các lần gọi `set('requested')` giống nhau không phản ánh đúng số lần yêu cầu. Cần giữ từng sự kiện và chọn cách xử lý bất đồng bộ bảo đảm yêu cầu nghiệp vụ.

</details>

### Bài tập C — Lựa chọn toán tử

Một ô tìm kiếm phát `"a"`, `"an"`, `"ang"` rất nhanh. API cho `"a"` phản hồi chậm hơn API cho `"ang"`. Mục tiêu giao diện là chỉ hiển thị kết quả tương ứng với từ khóa mới nhất sau khi người dùng dừng gõ.

Gợi ý: ghép `debounceTime`, `distinctUntilChanged` và `switchMap`. Giải thích vì sao chỉ lưu từ khóa vào Signal chưa đủ để tự giải quyết thứ tự trả về HTTP.

<details>
<summary>Đối chiếu</summary>

`debounceTime` đợi khoảng lặng giữa các lần nhập, `distinctUntilChanged` bỏ các từ khóa liên tiếp trùng nhau, và `switchMap` hủy subscription của yêu cầu cũ khi từ khóa mới đi tới nó. Signal giữ được **kết quả hiện tại**, nhưng nếu hai callback HTTP độc lập lần lượt cập nhật Signal thì phản hồi cũ vẫn có thể đến sau và ghi đè kết quả mới. Cần kiểm soát luồng bất đồng bộ trước khi ghi trạng thái.

</details>

## 8. Quy tắc chọn nhanh khi thiết kế

Khi gặp một yêu cầu mới, tự hỏi theo thứ tự:

1. **Chỉ cần biết hiện tại là gì?** Dùng Signal hoặc selector trạng thái của NgRx; dùng `computed` cho các giá trị suy ra.
2. **Mỗi lần xảy ra đều quan trọng?** Mô hình hóa thành event hoặc NgRx action. Không giả định dữ liệu mới phải khác dữ liệu cũ.
3. **Cần điều phối nhiều lần xảy ra theo thời gian?** Dùng Observable và toán tử RxJS; xác định rõ yêu cầu nào phải hoàn tất, yêu cầu nào có thể bỏ, và subscription kết thúc khi nào.
4. **Kết quả bất đồng bộ cần hiển thị?** Chuyển dữ liệu đến trạng thái hiện tại (Signal/Store), đồng thời mô hình hóa loading, lỗi, giá trị rỗng nếu giao diện cần phân biệt.
5. **Cần kiểm thử?** Kiểm thử sự kiện được phát đúng số lần, trạng thái sau reducer/update đúng giá trị, và trường hợp phản hồi cũ đến muộn không được ghi đè kết quả mới.

Ghi nhớ xuyên suốt: **sự kiện nói chuyện gì đã xảy ra; stream nói thông báo đi qua thời gian như thế nào; trạng thái trả lời bây giờ ứng dụng đang ở đâu**. Tổ chức rõ ba lớp này giúp mã Angular dễ đọc, dễ hủy tác vụ không còn phù hợp và dễ kiểm tra các chuyển đổi trạng thái.
