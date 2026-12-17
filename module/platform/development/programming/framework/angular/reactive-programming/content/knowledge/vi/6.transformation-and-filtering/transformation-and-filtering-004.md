# Tích lũy trạng thái qua scan và phân biệt với reduce

## 1. Vì sao cần tích lũy trạng thái trong luồng phản ứng?

Trong giao diện Angular, mỗi thao tác của người dùng có thể được mô tả thành một **sự kiện**: thêm sản phẩm, giảm số lượng, xóa giỏ hàng, nhận dữ liệu API hoặc nhận lỗi. Để quyết định màn hình hiển thị điều gì sau một sự kiện mới, đôi khi không thể chỉ nhìn vào sự kiện đó; ứng dụng phải biết **trạng thái trước đó**.

Ví dụ, với một giỏ hàng chỉ xét tổng số đơn vị:

| Sự kiện | Số lượng trước | Số lượng sau |
| --- | ---: | ---: |
| Khởi tạo | — | 0 |
| Thêm một sản phẩm | 0 | 1 |
| Thêm một sản phẩm | 1 | 2 |
| Bớt một sản phẩm | 2 | 1 |
| Xóa giỏ hàng | 1 | 0 |

Tư duy phản ứng mô hình hóa thay đổi bằng:

```text
State(n + 1) = transition(State(n), Event(n + 1))
```

Hàm `transition` nhận trạng thái hiện hành và sự kiện để tạo trạng thái kế tiếp. Toán tử RxJS **`scan`** áp dụng quy tắc đó trên từng giá trị của một Observable: mỗi khi nguồn phát một sự kiện, `scan` cập nhật bộ tích lũy rồi phát kết quả trung gian.

Toán tử **`reduce`** cũng dùng bộ tích lũy nhưng phục vụ một nhu cầu khác: đợi **nguồn hoàn thành**, sau đó mới phát kết quả tổng hợp cuối cùng. Sự khác biệt này quyết định cách chọn toán tử khi xây dựng trạng thái UI và khi xử lý một tập dữ liệu hữu hạn.

Đối với module **ANGULAR_REACTIVE_PROGRAMMING**, bài học liên kết các phép biến đổi trong RxJS với Signals và NgRx: tổ chức trạng thái từ luồng sự kiện, xử lý dữ liệu đồng bộ và bất đồng bộ, kiểm soát vòng đời subscription, bảo vệ khỏi phản hồi API cũ và kiểm thử chuyển đổi.

Sau bài học, bạn cần có thể:

1. Viết `scan(accumulator, seed)` để phát trạng thái sau từng sự kiện và giải thích vì sao `seed` chưa tự được phát.
2. Phân biệt khi nào dùng `scan` cho dữ liệu sống liên tục và khi nào dùng `reduce` cho nguồn hữu hạn có điểm kết thúc.
3. Thiết kế hàm chuyển trạng thái thuần túy, không sửa trực tiếp trạng thái cũ.
4. Kết nối kết quả `scan` với Angular template qua `toSignal()` hoặc `async` pipe, biết khi nào cần giữ trạng thái trong service hay NgRx.
5. Kiểm thử giá trị trung gian, giá trị cuối, nguồn rỗng, lỗi, việc hủy subscription và phản hồi HTTP đến muộn.

## 2. Đọc `scan` như một vòng lặp tích lũy có phát kết quả

Cú pháp thông dụng:

```ts
source$.pipe(
  scan((accumulator, value) => nextAccumulator, initialValue),
);
```

- `source$`: Observable phát ra các sự kiện hoặc giá trị mới.
- `accumulator`: trạng thái được lưu từ lần tính trước.
- `value`: giá trị mới do nguồn phát ra.
- `nextAccumulator`: trạng thái sau khi áp dụng giá trị mới.
- `initialValue`, còn gọi là `seed`: trạng thái khởi đầu dùng **trước emission đầu tiên**.

Ví dụ tính tổng tăng dần:

```ts
import { of, scan } from 'rxjs';

const numbers$ = of(2, 3, 5);

const runningTotal$ = numbers$.pipe(
  scan((sum, value) => sum + value, 0),
);

runningTotal$.subscribe(value => console.log(value));
// 2
// 5
// 10
```

Thứ tự tính toán:

| Lần phát | `value` | `accumulator` trước | `accumulator` sau | Kết quả `scan` phát |
| --- | ---: | ---: | ---: | ---: |
| Bắt đầu | — | 0 | 0 | Chưa phát |
| 1 | 2 | 0 | 2 | 2 |
| 2 | 3 | 2 | 5 | 5 |
| 3 | 5 | 5 | 10 | 10 |

**Điểm dễ nhầm:** truyền `seed = 0` vào `scan` **không khiến nó tự phát 0**. Seed chỉ là đầu vào ban đầu cho phép tính khi nguồn phát giá trị thứ nhất.

Nếu giao diện cần hiển thị trạng thái ngay cả trước sự kiện đầu tiên, thêm `startWith(seed)` ở **sau** `scan`:

```ts
import { of, scan, startWith } from 'rxjs';

const runningTotalWithInitial$ = of(2, 3, 5).pipe(
  scan((sum, value) => sum + value, 0),
  startWith(0),
);

runningTotalWithInitial$.subscribe(console.log);
// 0, 2, 5, 10
```

`startWith(0)` ở cuối pipeline phát một giá trị khởi tạo cho subscriber, còn accumulator bên trong `scan` vẫn khởi đầu từ 0. Nếu đưa `startWith(0)` lên trước `scan`, giá trị 0 trở thành một **sự kiện đầu vào bổ sung**, có thể dẫn tới hành vi khác với reducer xử lý action.

### `scan` không seed thì sao?

Với một phép tính trên giá trị cùng kiểu, có thể bỏ seed:

```ts
of(2, 3, 5).pipe(
  scan((sum, value) => sum + value),
).subscribe(console.log);
// 2, 5, 10
```

Khi không có seed, giá trị nguồn đầu tiên được dùng làm trạng thái ban đầu và được phát như kết quả đầu tiên. Với mô hình `Event → State`, hai kiểu dữ liệu thường khác nhau nên **nên khai báo seed tường minh**. Nếu nguồn rỗng, `scan` không phát giá trị nào, kể cả khi đã truyền seed; có thể thêm `startWith` nếu consumer cần trạng thái ban đầu.

## 3. `reduce` chỉ phát khi nguồn hoàn thành

`reduce` có công thức accumulator tương tự nhưng phát một kết quả **cuối cùng**, sau tín hiệu `complete()` của nguồn:

```ts
import { of, reduce } from 'rxjs';

const finalTotal$ = of(2, 3, 5).pipe(
  reduce((sum, value) => sum + value, 0),
);

finalTotal$.subscribe({
  next: value => console.log('Tổng cuối:', value),
  complete: () => console.log('Hoàn tất'),
});

// Tổng cuối: 10
// Hoàn tất
```

Cùng dữ liệu, `scan` và `reduce` khác nhau ở **thời điểm phát**:

```text
Nguồn:              2 ------ 3 ------ 5 ------ |

scan(seed = 0):      2 ------ 5 ------ 10 ----- |

reduce(seed = 0):   --------------------------- (10|)
                                                  ^ phát khi complete
```

`reduce` phù hợp với một tập dữ liệu **hữu hạn**, chẳng hạn tổng hợp một loạt giao dịch đã được tải xong hoặc tính tổng từ một mảng chuyển thành Observable. `scan` phù hợp khi giao diện cần quan sát **trạng thái trung gian** liên tục, chẳng hạn số lượng giỏ hàng thay đổi theo từng thao tác.

### Khi nguồn không bao giờ hoàn thành

`Subject` lắng nghe sự kiện UI, luồng WebSocket sống lâu và `interval()` không có điều kiện dừng thường **không tự complete**. Khi dùng `reduce` trên nguồn như vậy, bộ tích lũy vẫn thay đổi bên trong nhưng subscriber **không nhận kết quả cuối** vì chưa có `complete`.

```ts
import { interval, map, reduce, scan, take } from 'rxjs';

const ticks$ = interval(1_000).pipe(
  map(index => index + 1),
);

const running$ = ticks$.pipe(
  scan((sum, tick) => sum + tick, 0),
);
// Nếu subscribe: phát 1, 3, 6, 10, ... theo từng giây.

const finalThree$ = ticks$.pipe(
  take(3),
  reduce((sum, tick) => sum + tick, 0),
);
// Nếu subscribe: đợi đủ 3 tick rồi phát 6 và complete.
```

`take(3)` biến luồng tick thành nguồn hữu hạn có điểm hoàn thành để `reduce` phát kết quả. Mỗi `subscribe()` lên `ticks$` trong ví dụ tạo bộ đếm thời gian riêng, do đó hai luồng minh họa là các ví dụ tiêu thụ độc lập; không phải cùng chia sẻ một đồng hồ khi chưa có cơ chế multicast.

### Bảng lựa chọn nhanh

| Tiêu chí | `scan` | `reduce` |
| --- | --- | --- |
| Phát kết quả | Sau **mỗi** emission nguồn (kết quả trung gian). | Một lần khi nguồn **complete**. |
| Cần nguồn hoàn thành để consumer thấy kết quả? | Không. | Có. |
| Nguồn không phát giá trị, có seed | Không tự phát seed; dùng `startWith` nếu cần. | Phát seed khi complete. |
| Nguồn không phát giá trị, không seed | Không phát kết quả. | Không có kết quả tích lũy để phát. |
| Nguồn lỗi trước khi complete | Những giá trị `scan` đã phát vẫn có thể được consumer nhận trước khi nhận lỗi. | Chưa có kết quả cuối; subscriber nhận lỗi. |
| Dùng cho trạng thái giao diện phát triển theo thời gian | Rất phù hợp. | Thường không phù hợp. |
| Dùng cho một tổng hợp sau khi đọc xong tập hữu hạn | Dùng được nhưng phát cả các bước trung gian. | Phù hợp hơn khi chỉ cần kết quả cuối. |

`reduce` không thay thế `scan` trong việc dựng state cho một component đang tương tác. Nếu sự kiện còn đến nhưng nguồn chưa kết thúc, template dùng kết quả `reduce` có thể không hiển thị gì.

## 4. Thiết kế hàm chuyển trạng thái thuần túy trước khi dùng `scan`

Hãy mô hình hóa bộ đếm số lượng trong giỏ hàng với ba action:

- `add`: tăng một đơn vị.
- `remove`: giảm một đơn vị, nhưng không để số lượng âm.
- `clear`: xóa giỏ hàng và đưa số lượng về 0.

Định nghĩa kiểu và hàm chuyển trạng thái:

```ts
export type QuantityAction =
  | { type: 'add' }
  | { type: 'remove' }
  | { type: 'clear' };

export function quantityReducer(
  quantity: number,
  action: QuantityAction,
): number {
  switch (action.type) {
    case 'add':
      return quantity + 1;
    case 'remove':
      return Math.max(0, quantity - 1);
    case 'clear':
      return 0;
  }
}
```

Một hàm chuyển trạng thái nên có các đặc tính:

1. **Xác định:** với cùng trạng thái trước và cùng action, cho cùng trạng thái sau.
2. **Không có tác dụng phụ:** không gọi HTTP, không cập nhật DOM, không sửa một Signal hay Subject ở nơi khác trong lúc tính.
3. **Bảo toàn bất biến:** ví dụ `quantity >= 0` sau mọi action.
4. **Kiểm thử độc lập:** có thể gọi hàm với dữ liệu thuần mà không cần TestBed hay subscription.

`scan` áp dụng reducer này theo thứ tự action đến:

```ts
import { from, scan, startWith } from 'rxjs';

const actions: QuantityAction[] = [
  { type: 'add' },
  { type: 'add' },
  { type: 'remove' },
  { type: 'clear' },
];

const quantity$ = from(actions).pipe(
  scan(quantityReducer, 0),
  startWith(0),
);

quantity$.subscribe(console.log);
// 0, 1, 2, 1, 0
```

Chú ý không tự gọi `quantityReducer(0, action)` cho mọi action: mỗi lần tính phải nhận **kết quả của lần trước** làm accumulator. Đó là việc `scan` làm thay cho một vòng lặp có biến lưu trạng thái.

### Với object state, tránh sửa trực tiếp accumulator

Giả sử cần giữ cả số lượng và danh sách action gần đây:

```ts
interface QuantityState {
  readonly quantity: number;
  readonly recentActions: readonly QuantityAction[];
}

const initialState: QuantityState = {
  quantity: 0,
  recentActions: [],
};

const state$ = from(actions).pipe(
  scan((state: QuantityState, action): QuantityState => ({
    quantity: quantityReducer(state.quantity, action),
    recentActions: [...state.recentActions.slice(-4), action],
  }), initialState),
  startWith(initialState),
);
```

Mỗi bước tạo **object mới và mảng mới**, không `push()` trực tiếp vào `state.recentActions`. Việc tạo giá trị mới giúp tránh sửa lịch sử đã phát và phù hợp với chiến lược phát hiện thay đổi dựa trên tham chiếu trong Angular hoặc selectors.

Trong ví dụ này, `recentActions` chỉ giữ tối đa 5 action. Nếu viết `[...state.recentActions, action]` trên một luồng kéo dài hàng giờ, bộ nhớ có thể tăng vô hạn. `scan` không tự giới hạn kích thước accumulator; người viết reducer phải đặt giới hạn theo nghiệp vụ.

## 5. Tích hợp `scan` với Angular Signals và template

Một component có thể dùng `Subject` riêng để nhận action, dùng `scan` tạo state rồi đưa Observable đó về Signal bằng `toSignal()`. Ví dụ dưới đây hoàn chỉnh trong phạm vi component; chỉ bao gồm số lượng giỏ hàng, không lưu sản phẩm thực tế.

```ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { Subject, scan, startWith } from 'rxjs';

type QuantityAction =
  | { type: 'add' }
  | { type: 'remove' }
  | { type: 'clear' };

function quantityReducer(
  current: number,
  action: QuantityAction,
): number {
  switch (action.type) {
    case 'add': return current + 1;
    case 'remove': return Math.max(0, current - 1);
    case 'clear': return 0;
  }
}

@Component({
  selector: 'app-cart-quantity',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p>Giỏ hàng: {{ quantity() }} sản phẩm</p>

    <button type="button" (click)="add()">Thêm</button>
    <button
      type="button"
      [disabled]="!canRemove()"
      (click)="remove()"
    >
      Bớt
    </button>
    <button
      type="button"
      [disabled]="!canRemove()"
      (click)="clear()"
    >
      Xóa giỏ
    </button>
  `,
})
export class CartQuantityComponent {
  private readonly actions = new Subject<QuantityAction>();

  private readonly quantity$ = this.actions.pipe(
    scan(quantityReducer, 0),
    startWith(0),
  );

  readonly quantity = toSignal(this.quantity$, {
    requireSync: true,
  });

  readonly canRemove = computed(() => this.quantity() > 0);

  add(): void {
    this.actions.next({ type: 'add' });
  }

  remove(): void {
    this.actions.next({ type: 'remove' });
  }

  clear(): void {
    this.actions.next({ type: 'clear' });
  }
}
```

Đọc từ phía giao diện:

1. Người dùng nhấn nút → component gọi `actions.next(action)`.
2. `scan` đọc action và trạng thái trước, tính trạng thái sau.
3. `toSignal()` giữ **giá trị mới nhất đã phát** để template đọc bằng `quantity()`. Việc dùng `requireSync: true` hợp lệ vì `startWith(0)` phát đồng bộ ngay khi subscribe.
4. `canRemove = computed(...)` suy ra khả năng thao tác từ `quantity`; không cần thêm một biến cờ được cập nhật trong từng handler.
5. Khi component bị hủy, `toSignal()` mặc định hủy subscription theo injection context của component; luồng không tiếp tục cập nhật state ở component đã bị hủy.

Ở ví dụ này, việc chuyển thành Signal phù hợp để đọc trạng thái hiện hành. Nếu luồng đã được cung cấp sẵn cho template, `async` pipe cũng có thể quản lý subscription và hiển thị giá trị; không bắt buộc phải chuyển mọi Observable thành Signal.

### Một lựa chọn thay thế: dùng Signal thuần túy

Với trạng thái chỉ là số đếm trong một component, Angular Signals có thể còn ngắn gọn hơn:

```ts
import { signal } from '@angular/core';

const quantity = signal(0);
quantity.update(current => current + 1);
quantity.update(current => Math.max(0, current - 1));
```

**Không cần dùng `scan` cho mọi cập nhật trạng thái.** `scan` hữu ích nhất khi đầu vào vốn là một **luồng nhiều sự kiện** cần được tích lũy theo thời gian, hoặc khi muốn tổ chức các chuyển đổi state bằng một reducer có thể kiểm thử. Với tương tác nhỏ và thuần đồng bộ, `signal().update()` có thể đủ rõ ràng.

## 6. Bất đồng bộ: `scan` tích lũy trạng thái, `switchMap` xử lý yêu cầu cũ

Ví dụ nâng cao: trang tìm kiếm sản phẩm có các sự kiện:

- Bắt đầu tải một từ khóa.
- Nhận danh sách sản phẩm thành công.
- Nhận lỗi từ API.

Trong trường hợp này, `scan` dùng để tích lũy trạng thái UI từ các sự kiện kết quả; **nó không tự hủy HTTP request**. Muốn tránh kết quả truy vấn cũ ghi đè truy vấn mới, phải điều phối yêu cầu với một toán tử như `switchMap`.

### Mô hình event và state rõ ràng

```ts
interface Product {
  id: string;
  name: string;
}

type SearchEvent =
  | { type: 'started'; query: string }
  | { type: 'succeeded'; query: string; products: readonly Product[] }
  | { type: 'failed'; query: string; message: string };

interface SearchState {
  readonly query: string;
  readonly status: 'idle' | 'loading' | 'success' | 'error';
  readonly products: readonly Product[];
  readonly dataQuery: string | null;
  readonly error: string | null;
}

const initialSearchState: SearchState = {
  query: '',
  status: 'idle',
  products: [],
  dataQuery: null,
  error: null,
};

function searchReducer(
  state: SearchState,
  event: SearchEvent,
): SearchState {
  switch (event.type) {
    case 'started':
      return {
        ...state,
        query: event.query,
        status: 'loading',
        error: null,
      };

    case 'succeeded':
      // Phòng vệ nếu event không còn thuộc truy vấn hiện hành.
      if (event.query !== state.query) return state;
      return {
        ...state,
        status: 'success',
        products: event.products,
        dataQuery: event.query,
        error: null,
      };

    case 'failed':
      if (event.query !== state.query) return state;
      return {
        ...state,
        status: 'error',
        error: event.message,
      };
  }
}
```

`SearchState` lưu cả `query` hiện đang yêu cầu và `dataQuery` của dữ liệu đã tải thành công. Khi chuyển từ khóa, ví dụ này **giữ dữ liệu cũ** trong `products` nhưng chuyển `status` sang `loading`; template có thể hiển thị “Đang cập nhật” kèm nhãn truy vấn cũ hoặc ẩn danh sách. Không được ghi nhãn dữ liệu cũ như kết quả của truy vấn mới.

### Xây dựng pipeline RxJS

Đây là một hàm tạo trạng thái từ luồng từ khóa. Giả định `query$` là Observable do một form input cung cấp và `GET /api/products?q=...` trả về mảng `Product[]`. Ứng dụng Angular phải cấu hình `HttpClient`, chẳng hạn qua `provideHttpClient()`.

```ts
import { HttpClient } from '@angular/common/http';
import {
  Observable,
  catchError,
  distinctUntilChanged,
  map,
  of,
  scan,
  startWith,
  switchMap,
  timer,
} from 'rxjs';

function buildSearchState(
  query$: Observable<string>,
  http: HttpClient,
): Observable<SearchState> {
  const events$: Observable<SearchEvent> = query$.pipe(
    map(value => value.trim()),
    distinctUntilChanged(),
    switchMap(query =>
      timer(300).pipe(
        switchMap(() =>
          http.get<readonly Product[]>('/api/products', {
            params: { q: query },
          }),
        ),
        map((products): SearchEvent => ({
          type: 'succeeded',
          query,
          products,
        })),
        catchError(() =>
          of<SearchEvent>({
            type: 'failed',
            query,
            message: 'Không thể tải kết quả tìm kiếm.',
          }),
        ),
        startWith({ type: 'started', query } as SearchEvent),
      ),
    ),
  );

  return events$.pipe(
    scan(searchReducer, initialSearchState),
    startWith(initialSearchState),
  );
}
```

Luồng có hai tầng trách nhiệm:

```mermaid
flowchart LR
    Q["query$"] --> SW["switchMap: hủy truy vấn cũ"]
    SW --> T["timer(300)"]
    T --> H["HttpClient GET"]
    H --> E["SearchEvent: succeeded/failed"]
    SW --> L["SearchEvent: started"]
    E --> SC["scan(searchReducer)"]
    L --> SC
    SC --> ST["SearchState$"]
    ST --> UI["async pipe / toSignal / template"]
```

`switchMap` ở ngoài nhánh chờ 300 ms nên khi đầu vào mới phát ra, subscription của nhánh truy vấn cũ bị hủy **ngay**; kể cả lúc đang chờ hoặc khi HTTP còn chạy. `startWith(started)` bên trong nhánh phát sự kiện tải cho mỗi truy vấn được chấp nhận. `catchError()` nằm bên trong để một HTTP lỗi không làm chết toàn bộ luồng từ khóa.

Sau khi mỗi `SearchEvent` được tạo, `scan(searchReducer, initialSearchState)` diễn giải event thành **trạng thái UI tiếp theo**. Hàm reducer có thể kiểm soát việc giữ dữ liệu cũ, đưa `status` về `loading`, gắn lỗi với truy vấn và bỏ qua event không còn khớp `query`.

**Giới hạn:** `switchMap` quản lý subscription và ngăn kết quả Observable đã hủy đi vào chuỗi hiện hành. Việc unsubscribe khỏi `HttpClient` thường hủy yêu cầu ở phía client; nó không bảo đảm mọi công việc đã khởi động ở máy chủ bị hoàn tác. Với thao tác ghi dữ liệu quan trọng, chọn chiến lược điều phối riêng (chẳng hạn `concatMap` hoặc cơ chế chống gửi trùng), không xem `scan` là công cụ giải quyết tính nhất quán mạng.

### Khi nào không cần `scan` cho trạng thái HTTP?

Nếu mọi sự kiện đã chứa **toàn bộ trạng thái mới**, không cần nhìn vào trạng thái trước, `map()` có thể đủ. Trong ví dụ này, `scan` có ích vì `started` giữ lại danh sách thành công trước đó, `failed` cập nhật lỗi mà không đánh mất dữ liệu cũ, và reducer kiểm tra `event.query` với truy vấn hiện hành.

Nếu chỉ cần một union `loading | success | error` mà không giữ dữ liệu trước, việc ánh xạ trực tiếp từng phản hồi thành union có thể đơn giản hơn. Đừng thêm accumulator chỉ vì luồng có nhiều sự kiện.

## 7. `scan` chạy ở vị trí nào trong chuỗi multicast?

Một điểm thiết kế quan trọng là **mỗi subscription có bộ tích lũy riêng hay nhiều consumer dùng một trạng thái tích lũy chung**.

Với một Observable lạnh (*cold Observable*) thông thường, mỗi lần `subscribe()` tạo một lượt chạy riêng của pipeline. Vì vậy:

```ts
import { from, scan } from 'rxjs';

const source$ = from([1, 2, 3]);
const totals$ = source$.pipe(
  scan((sum, value) => sum + value, 0),
);

totals$.subscribe(value => console.log('A:', value));
// A: 1, A: 3, A: 6

totals$.subscribe(value => console.log('B:', value));
// B: 1, B: 3, B: 6 (tích lũy lại từ đầu)
```

Với `Subject` là nguồn sự kiện nóng (*hot*), nếu consumer đăng ký sau khi các action trước đã phát, consumer **không nhận lại** action cũ. Nếu đặt `scan` ngay trong từng consumer, người đến muộn có thể thiếu lịch sử và tính trạng thái khác:

```ts
import { Subject, scan, startWith } from 'rxjs';

const actions$ = new Subject<number>();
const total$ = actions$.pipe(
  scan((sum, delta) => sum + delta, 0),
  startWith(0),
);

const first = total$.subscribe(value => console.log('A:', value));
actions$.next(1);  // A nhận 1

const second = total$.subscribe(value => console.log('B:', value));
// B bắt đầu ở 0, không tự biết action +1 trước đó.

actions$.next(2);  // A nhận 3, B nhận 2
first.unsubscribe();
second.unsubscribe();
```

Điều này không phải lỗi RxJS. Nó phản ánh việc mỗi subscription có một phép tích lũy riêng và nguồn nóng không replay các event cũ. Nếu các màn hình phải đọc **cùng một trạng thái giỏ hàng**, ứng dụng cần có một nơi sở hữu trạng thái, chẳng hạn service dùng Signal, store hoặc pipeline trạng thái được chia sẻ đúng vòng đời.

Ví dụ chia sẻ state trong khi còn subscriber:

```ts
import { shareReplay } from 'rxjs';

const sharedTotal$ = actions$.pipe(
  scan((sum, delta) => sum + delta, 0),
  startWith(0),
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

Trong lúc có subscriber, `shareReplay` chia sẻ **một phép tích lũy** và phát lại trạng thái gần nhất cho subscriber đến muộn. Tuy nhiên `refCount: true` cho phép ngắt subscription nguồn khi không còn consumer; với nguồn sự kiện không hoàn thành như `Subject`, lần đăng ký sau có thể bắt đầu phép tích lũy mới từ seed. Nếu nghiệp vụ đòi trạng thái tồn tại qua nhiều lần đóng/mở màn hình, cần xác định nơi lưu state có vòng đời dài hơn, không mặc định rằng một cache tạm trong pipeline luôn là nguồn sự thật bền vững.

Trong ứng dụng lớn, **NgRx Store** tổ chức rõ quan hệ này: action mô tả sự kiện, reducer dùng trạng thái cũ + action để tạo state mới, selector lấy dữ liệu cần hiển thị, effect xử lý tác dụng phụ. Ý tưởng accumulator của `scan` tương tự tư duy reducer nhưng **không đồng nghĩa NgRx Store triển khai bằng chính một `scan` đơn giản** hay có vòng đời cache giống ví dụ trên.

## 8. Lỗi thường gặp khi tích lũy dữ liệu

### 8.1. Dùng `reduce` trên luồng UI chưa hoàn thành

Nếu form phát `valueChanges` liên tục và không có tín hiệu `complete` rõ ràng, `reduce` không cập nhật UI trong lúc người dùng thao tác. Đừng mặc định rằng `valueChanges` sẽ tự hoàn thành khi component bị hủy. Dùng `scan` để hiển thị trạng thái sau từng thay đổi, hoặc sử dụng Signal cho trạng thái hiện tại.

### 8.2. Coi `seed` là giá trị đầu tiên đã được phát

`scan(reducer, initialState)` chưa tự phát initialState. Trong UI cần hiển thị ngay trạng thái mặc định, có thể dùng `startWith(initialState)` sau `scan` hoặc cấu hình `toSignal(..., { initialValue: initialState })` tùy nhu cầu. **`startWith` đặt sai chỗ có thể đưa dữ liệu sai kiểu vào reducer.**

### 8.3. Mutate trực tiếp object hoặc array accumulator

```ts
import { Subject, scan } from 'rxjs';

interface Item {
  id: string;
}

const itemEvents$ = new Subject<Item>();

// Không khuyến khích: sửa cùng một mảng đã phát trước đây.
const bad$ = itemEvents$.pipe(
  scan((items, item) => {
    items.push(item);
    return items;
  }, [] as Item[]),
);
```

Mọi emission trả về cùng tham chiếu mảng. Một consumer giữ giá trị đã phát có thể thấy nó thay đổi ngầm sau emission tiếp theo; `distinctUntilChanged()` dùng so sánh tham chiếu cũng có thể bỏ các cập nhật cần thiết. Giải pháp:

```ts
// Sử dụng itemEvents$ đã khai báo trong ví dụ ngay trên.
const good$ = itemEvents$.pipe(
  scan((items, item) => [...items, item], [] as readonly Item[]),
);
```

Hai đoạn dùng cùng `itemEvents$` phát `Item` để so sánh cách tích lũy. Với trạng thái lớn, cần xem xét cấu trúc dữ liệu và chi phí copy; nguyên tắc cốt lõi là **không sửa đối tượng trạng thái cũ mà consumer đang nắm giữ**.

### 8.4. Lưu tất cả lịch sử mà không giới hạn

`scan((history, event) => [...history, event], [])` trên nguồn có hàng nghìn sự kiện mỗi phút sẽ tăng bộ nhớ và chi phí copy. Nếu chỉ cần N sự kiện gần nhất:

```ts
const MAX_EVENTS = 20;

const recent$ = event$.pipe(
  scan(
    (history, next) => [...history.slice(-(MAX_EVENTS - 1)), next],
    [] as readonly EventData[],
  ),
);
```

`event$` ở đây là luồng `EventData`. Đặt giới hạn theo nghiệp vụ và kích thước mỗi item; với lịch sử dài cần truy vấn và phân trang, không biến accumulator trong bộ nhớ thành cơ sở dữ liệu.

### 8.5. Cho rằng `scan` tự xử lý lỗi hoặc hủy yêu cầu cũ

`scan` chạy trên mỗi emission mà nó nhận; nó không tự biến HTTP error thành state, không tự retry và không hủy request trước khi có request mới. Nếu Observable nguồn `error`, chuỗi `scan` cũng kết thúc bằng lỗi trừ khi có cơ chế `catchError` phù hợp. Đặt việc bắt lỗi và hủy ở **đúng nhánh bất đồng bộ** trước khi event được đưa vào reducer; xác định rõ thời điểm dọn subscription của component.

### 8.6. Gọi tác dụng phụ bên trong reducer

Một reducer chứa `http.post()`, `router.navigate()` hoặc `subject.next()` khác sẽ khó dự đoán và khó kiểm thử. Hãy tách **sự kiện và tác dụng phụ**: pipeline HTTP/Effect làm công việc bên ngoài, còn reducer chỉ tính state kế tiếp. Điều này đặc biệt cần thiết khi nhiều nguồn có thể phát cùng lúc.

## 9. Kiểm thử `scan` và `reduce` bằng thời gian ảo

Với dữ liệu hữu hạn, kiểm tra đơn giản bằng mảng có thể đủ. Khi cần kiểm tra thời điểm phát chính xác, dùng `TestScheduler` của RxJS để viết **marble test**, không phải chờ đồng hồ thật.

### Test sự khác biệt về thời điểm phát

```ts
import { TestScheduler } from 'rxjs/testing';
import { reduce, scan } from 'rxjs';

describe('scan và reduce', () => {
  it('scan phát từng tổng, reduce chỉ phát khi complete', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ cold, expectObservable }) => {
      const source$ = cold('-a-b-c-|', {
        a: 2,
        b: 3,
        c: 5,
      });

      expectObservable(
        source$.pipe(scan((sum, value) => sum + value, 0)),
      ).toBe('-x-y-z-|', {
        x: 2,
        y: 5,
        z: 10,
      });

      expectObservable(
        source$.pipe(reduce((sum, value) => sum + value, 0)),
      ).toBe('-------(z|)', { z: 10 });
    });
  });
});
```

Ký hiệu `a`, `b`, `c` là những lần phát; dấu `-` biểu thị một khung thời gian ảo, `|` là hoàn thành. Cụm `(z|)` nghĩa là phát giá trị cuối và complete trong cùng khung thời gian. Kết quả kiểm tra điều quan trọng nhất: `scan` phát x/y/z trước khi nguồn đóng, còn `reduce` chỉ phát z ở thời điểm complete.

### Kiểm thử nguồn rỗng và giá trị khởi tạo

```ts
import { EMPTY, reduce, scan, startWith } from 'rxjs';

const scanned: number[] = [];
EMPTY.pipe(
  scan((sum: number, value: number) => sum + value, 0),
).subscribe(value => scanned.push(value));
// scanned = []

const withInitial: number[] = [];
EMPTY.pipe(
  scan((sum: number, value: number) => sum + value, 0),
  startWith(0),
).subscribe(value => withInitial.push(value));
// withInitial = [0]

const reduced: number[] = [];
EMPTY.pipe(
  reduce((sum: number, value: number) => sum + value, 0),
).subscribe(value => reduced.push(value));
// reduced = [0] vì nguồn đã complete và có seed.
```

Các trường hợp nên kiểm tra trong ứng dụng:

| Ca kiểm thử | Điều cần chứng minh |
| --- | --- |
| Hai action liên tiếp | `scan` dùng state mới nhất làm accumulator cho action tiếp theo. |
| Action `remove` ở số lượng 0 | State không âm; reducer tuân thủ bất biến. |
| Action `clear` | State trở về 0 ở lần phát tương ứng. |
| Nguồn không phát giá trị | `scan` không phát seed nếu thiếu `startWith`; `reduce` có seed phát khi hoàn tất. |
| Nguồn liên tục chưa hoàn thành | `scan` tiếp tục phát; `reduce` chưa có kết quả cuối. |
| Nguồn lỗi | Đường lỗi được xử lý rõ ràng, không giả vờ có một giá trị cuối hợp lệ. |
| Người đăng ký đến muộn | Xác định state có được chia sẻ/lưu giữ hay tích lũy lại từ seed. |
| Truy vấn A đến muộn sau B | Kết quả A không thay thế state của truy vấn B đang có hiệu lực. |
| Hủy component | Subscription được giải phóng theo vòng đời; không tiếp tục cập nhật UI đã hủy. |

Với ví dụ HTTP, có thể mock `HttpClient`, chủ động giữ phản hồi A, phát từ khóa B và xác minh yêu cầu A bị unsubscribe trước khi B hoàn thành. Việc thử cả thứ tự phản hồi bình thường lẫn đảo ngược giúp phát hiện lỗi mà dữ liệu tĩnh không thể hiện.

## 10. Bài tập: bộ đếm giỏ hàng kết hợp tìm kiếm từ máy chủ

**Bối cảnh:** Người dùng tìm sản phẩm, chọn mục cần thêm và theo dõi số lượng đang có trong giỏ. Kết quả tìm kiếm đi qua HTTP với độ trễ có thể khác nhau; sự kiện thêm/bớt/xóa giỏ đến từ nút bấm.

**Dữ kiện:**

- Số lượng ban đầu là 0, không được âm.
- Chuỗi action để tự kiểm tra: `add → add → remove → clear → add`.
- Một lượt tìm kiếm A được phát trước B, nhưng giả lập phản hồi A đến sau khi người dùng đã đổi sang B.
- Component có thể bị hủy khi đang chờ HTTP.

**Yêu cầu:**

1. Viết `quantityReducer` thuần túy và dùng `scan(reducer, 0)` để tạo trạng thái sau từng action; hiển thị giá trị đầu tiên 0 bằng `startWith(0)` hoặc chiến lược khởi tạo tương ứng.
2. Chỉ ra dãy số lượng sau chuỗi action trên. Kiểm tra `remove` ở 0 không làm số âm.
3. Tạo thêm luồng dùng `reduce` để tính tổng các giá trị trong một mảng số hữu hạn; giải thích vì sao không dùng luồng này để cập nhật trực tiếp số lượng UI sau từng action.
4. Xây dựng trạng thái tìm kiếm `loading/success/error` theo luồng bất đồng bộ. Chọn toán tử để loại yêu cầu cũ khi có từ khóa mới, đồng thời giải thích vai trò của `scan` nếu cần giữ dữ liệu của truy vấn trước.
5. Kết nối trạng thái giỏ với Angular template qua `toSignal()` hoặc `async` pipe; đảm bảo subscription được dọn khi component bị hủy.
6. Viết hai kiểm thử: một test reducer với chuỗi action và một test trong đó phản hồi của A cố đến sau B nhưng không thể ghi đè màn hình.

**Tự đối chiếu:**

- Dãy số lượng mong đợi là **0 (khởi tạo) → 1 → 2 → 1 → 0 → 1**.
- `scan` là phần tích lũy **state**, `switchMap` là phần điều phối **subscription của yêu cầu bất đồng bộ**.
- `reduce` chỉ phát sau khi luồng hữu hạn kết thúc; nếu nguồn sự kiện UI không complete, không thể dựa vào nó để cập nhật giao diện liên tục.
- Việc hủy subscription phải gắn với vòng đời component hoặc service sở hữu luồng, không nằm ngẫu nhiên trong từng lần xử lý action.

## 11. Tổng kết và quy tắc lựa chọn

1. **Dùng `scan` khi muốn thấy trạng thái sau mỗi sự kiện.** Mỗi emission nguồn là một lần chạy accumulator; kết quả được phát ngay theo lịch của nguồn.
2. **Dùng `reduce` khi chỉ cần kết quả cuối của nguồn hữu hạn.** Không có `complete` thì thường không có giá trị tổng hợp cuối.
3. **Seed là đầu vào tính toán, không phải emission.** Nếu UI cần trạng thái trước mọi sự kiện, phải phát giá trị khởi tạo riêng hoặc cấu hình consumer nhận giá trị ban đầu.
4. **Reducer cần thuần túy và bảo toàn bất biến.** Không mutate trạng thái đã phát, không đặt HTTP hoặc điều hướng vào phép tích lũy.
5. **Quản lý kích thước state.** Tích lũy mảng lịch sử không có giới hạn có thể làm tăng bộ nhớ theo thời gian.
6. **Tách xử lý bất đồng bộ và chuyển đổi trạng thái.** `switchMap`/toán tử phù hợp quyết định yêu cầu nào còn hiệu lực; `scan` diễn giải các sự kiện đã đến thành state.
7. **Chú ý vòng đời và multicast.** Mỗi subscription có thể có accumulator riêng; nếu nhiều component cần state chung, cần mô hình sở hữu và chia sẻ trạng thái rõ ràng.
8. **Kiểm thử cả giá trị lẫn thời điểm.** Kiểm thử emission trung gian, complete, nguồn rỗng, kết quả cũ đến trễ và việc giải phóng subscription.
