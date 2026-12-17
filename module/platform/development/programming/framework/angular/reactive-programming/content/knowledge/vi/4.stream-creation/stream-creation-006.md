# Chuyển callback thành Observable có teardown phù hợp

Nhiều API cũ không trả về `Observable`: chúng yêu cầu truyền một hàm callback, ví dụ `onMessage(message => ...)`, `search(query, onSuccess, onError)` hoặc `watch(listener)`. Trong Angular, nếu gọi các API này trực tiếp từ nhiều component, mã xử lý thường bị phân tán: nơi đăng ký không rõ ai sẽ gỡ listener, callback cũ có thể cập nhật sai màn hình, và việc kiểm thử hủy trở nên khó khăn.

Giải pháp là xây một **adapter** chuyển giao diện callback sang `Observable` của RxJS. Adapter phải giữ đúng ngữ nghĩa nguồn gốc: callback phát một lần hay nhiều lần, lúc nào hoàn tất, lỗi được chuyển đi đâu, và **teardown phải giải phóng chính tài nguyên được cấp phát khi đăng ký**. Đây là phần của chương **Nguồn và tạo luồng** trong module **ANGULAR_REACTIVE_PROGRAMMING**, nơi Signals, RxJS và NgRx phối hợp để tổ chức trạng thái, sự kiện đồng bộ/bất đồng bộ, hủy yêu cầu lỗi thời và kiểm thử chuyển đổi trạng thái.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện kiểu callback của thư viện ngoài và quyết định khi nào nên dùng `fromEvent`, `fromEventPattern`, `new Observable` hoặc `from(Promise)`.
2. Tạo `Observable` có kiểu dữ liệu rõ ràng bằng cách đăng ký callback **khi có subscriber**, chuyển `next`/`error`/`complete` đúng thời điểm.
3. Cài đặt hàm teardown để tháo listener, hủy timer, gọi hàm `unsubscribe`/`cancel` hoặc giải phóng handle do API cung cấp.
4. Phân biệt việc **ngừng nhận kết quả** với khả năng **dừng tác vụ gốc** của SDK; nhận biết vấn đề callback đồng bộ, callback đến trễ và nhiều subscriber.
5. Ghép adapter với `switchMap`, `AsyncPipe`, `toSignal`, `takeUntilDestroyed` và kiểm thử chính xác lúc tài nguyên được thu hồi.

## 2. Khảo sát hợp đồng callback trước khi chuyển đổi

Không nên thấy một callback rồi mặc định viết `subscriber.next(value)`. Trước tiên, hãy hỏi API gốc những điều sau:

| Câu hỏi | Vì sao quan trọng? | Ví dụ |
| --- | --- | --- |
| Callback phát **một lần hay nhiều lần**? | Quyết định có gọi `complete()` sau `next()` hay không. | Tra cứu dữ liệu một lần so với lắng nghe WebSocket liên tục. |
| Callback báo **thành công, lỗi, kết thúc** theo cách nào? | Cần ánh xạ `next`, `error`, `complete` nhất quán. | `onSuccess`, `onError`, `onClose`. |
| Khi nào hoạt động bắt đầu? | Cần biết đăng ký có tạo thêm request/listener mỗi lần hay chỉ nối vào nguồn dùng chung. | `sdk.search(...)` tạo một request; `bus.on(...)` nối vào bus chung. |
| API trả về cách dọn dẹp nào? | Không thể tự hủy tài nguyên nếu SDK không cung cấp khả năng hủy tương ứng. | `off(listener)`, `unlisten()`, `handle.cancel()`, `clearWatch(id)`. |
| Callback có thể chạy **ngay trong hàm đăng ký** không? | Teardown phải đúng kể cả khi nguồn hoàn tất trước lúc hàm đăng ký trả về. | Cache đồng bộ gọi `onSuccess(data)` ngay. |
| Đối tượng nguồn có được chia sẻ không? | Một consumer hủy lắng nghe không được đóng tài nguyên của consumer khác. | Socket được giữ bởi service cấp ứng dụng. |

Ba trường hợp phổ biến:

| Dạng API gốc | Ngữ nghĩa Observable thường phù hợp | Teardown tương ứng |
| --- | --- | --- |
| Sự kiện `addEventListener`/`removeEventListener` | Mỗi sự kiện gọi `next`; luồng tiếp tục cho tới khi consumer hủy. | Gỡ đúng handler đã gắn. |
| Đăng ký SDK `onMessage(handler) -> unlisten` | Mỗi thông điệp gọi `next`; có thể có thêm callback `error` hoặc `close`. | Gọi chính `unlisten` của lần đăng ký đó. |
| Hàm một lần `lookup(query, onSuccess, onError) -> cancel` | Thành công: `next(result)` rồi `complete()`; lỗi: `error(reason)`. | Nếu còn đang chạy: gọi `cancel` khi consumer hủy. |

**Chú ý:** Một callback được gọi không có nghĩa là công việc đã hoàn tất. Với các event listener, gọi `complete()` sau thông điệp đầu tiên sẽ khiến các thông điệp sau bị bỏ qua. Ngược lại, adapter cho tác vụ chỉ trả một kết quả nên hoàn tất sau thành công để thể hiện đúng vòng đời hữu hạn.

## 3. Vòng đời adapter: thiết lập khi subscribe, dọn khi kết thúc

`new Observable<T>(subscriber => { ... })` nhận một hàm khởi tạo được RxJS gọi khi có subscription. Bên trong, ta đăng ký callback của SDK, chuyển dữ liệu thành sự kiện RxJS và **trả về một hàm teardown**.

```mermaid
flowchart TD
    A[Consumer subscribe] --> B[Observable đăng ký callback với SDK]
    B --> C[SDK phát callback]
    C --> D[subscriber.next / error / complete]
    D --> E{Subscription đã kết thúc?}
    E -->|Chưa| C
    E -->|Có| F[RxJS chạy teardown]
    G[Consumer unsubscribe] --> F
    F --> H[SDK off / unlisten / cancel]
    H --> I[Không giữ listener hoặc tác vụ của subscription này]
```

Mẫu đơn giản cho API đăng ký nhiều sự kiện:

```ts
import { Observable } from 'rxjs';

interface Notice {
  id: string;
  text: string;
}

interface LegacyNoticeFeed {
  /** Trả về hàm dừng lắng nghe cho đúng lần đăng ký này. */
  onNotice(handler: (notice: Notice) => void): () => void;
}

function noticeStream$(feed: LegacyNoticeFeed): Observable<Notice> {
  return new Observable<Notice>(subscriber => {
    const unlisten = feed.onNotice(notice => {
      subscriber.next(notice);
    });

    // RxJS thực thi khi unsubscribe, complete hoặc error.
    return () => unlisten();
  });
}
```

Adapter này **không tự đăng ký** khi gọi `noticeStream$(feed)`; mỗi lần `subscribe()` mới gọi `feed.onNotice(...)`. Ví dụ:

```ts
const notices$ = noticeStream$(feed);
const first = notices$.subscribe(notice => console.log('A', notice.text));
const second = notices$.subscribe(notice => console.log('B', notice.text));

first.unsubscribe();  // Tháo handler A.
second.unsubscribe(); // Tháo handler B.
```

`feed` là đối tượng thực thi `LegacyNoticeFeed` được truyền từ bên ngoài. Hai subscription trên có hai handler độc lập; `unsubscribe()` một subscription chỉ phải gỡ handler của chính nó. Nếu service quản lý một kết nối socket chung, `unlisten()` chỉ tháo listener, không tùy tiện đóng socket đang phục vụ consumer khác.

### Vì sao đặt đăng ký callback bên trong `new Observable`?

Xét cách viết không phù hợp:

```ts
// Sai ngữ nghĩa: SDK bắt đầu lắng nghe ngay khi module/service khởi tạo.
let latest: Notice | undefined;
const unlisten = feed.onNotice(value => { latest = value; });

const stream$ = new Observable<Notice>(subscriber => {
  if (latest) subscriber.next(latest);
  // Không có cách liên kết subscription này với listener đã tạo trước.
});
```

Ở đây `unlisten` không thuộc một subscription cụ thể, việc tạo Observable không kiểm soát được vòng đời nguồn, và giá trị mới cũng không được phát cho subscriber. Đặt đăng ký callback bên trong hàm producer giúp định nghĩa một cặp **setup → teardown** cho mỗi lần đăng ký.

Nếu nguồn thực sự cần sống lâu hơn component, hãy để service sở hữu nó có chủ đích, rồi cung cấp một Observable chia sẻ cho các consumer; không biến việc tạo trước thành hành vi vô tình.

## 4. Chọn công cụ tạo luồng phù hợp

### 4.1. Sự kiện DOM: dùng `fromEvent` khi có sẵn

```ts
import { fromEvent, map } from 'rxjs';

const clicks$ = fromEvent<MouseEvent>(buttonElement, 'click').pipe(
  map(event => ({ x: event.clientX, y: event.clientY })),
);

const subscription = clicks$.subscribe(position => console.log(position));
subscription.unsubscribe();
```

`buttonElement` là phần tử HTML được cung cấp ở nơi gọi. `fromEvent` tự dùng cơ chế đăng ký và tháo listener tương ứng; viết lại vòng đời `addEventListener`/`removeEventListener` bằng tay chỉ làm tăng rủi ro. `fromEvent` cũng có thể làm việc với nhiều đối tượng có giao diện sự kiện tương thích, tùy API gốc.

### 4.2. API có cặp `on/off`: dùng `fromEventPattern`

```ts
import { fromEventPattern, Observable } from 'rxjs';

interface Reading { sensorId: string; value: number; }

interface LegacySensorBus {
  onReading(handler: (reading: Reading) => void): void;
  offReading(handler: (reading: Reading) => void): void;
}

function sensorReadings$(bus: LegacySensorBus): Observable<Reading> {
  return fromEventPattern<Reading>(
    handler => bus.onReading(handler),
    handler => bus.offReading(handler),
  );
}
```

RxJS giữ **chính tham chiếu handler đã đăng ký** để gọi lại `offReading(handler)` khi teardown. Điều này quan trọng vì nhiều hệ thống quản lý listener theo danh tính hàm; một arrow function khác dù có cùng thân hàm vẫn là handler khác.

Nếu `onReading(handler)` trả về một *token* để gỡ listener, callback loại bỏ của `fromEventPattern` nhận thêm giá trị mà hàm đăng ký trả về:

```ts
const readings$ = fromEventPattern<Reading>(
  handler => busWithToken.onReading(handler),
  (_handler, token) => (token as { dispose(): void }).dispose(),
);
```

Đoạn này giả định `busWithToken.onReading` trả `{ dispose(): void }`. Với API đăng ký trả sẵn hàm `unlisten`, mẫu `new Observable` ở mục trước thường trực quan hơn. Dùng `fromEventPattern` khi API thật sự có kiểu thiết lập/gỡ callback theo cặp.

### 4.3. Callback không phù hợp với event pattern: dùng `new Observable`

Chọn `new Observable` nếu API có nhiều callback như `onSuccess`/`onError`/`onEnd`, cần ánh xạ error và complete, cần handle hủy hoặc phải giải phóng nhiều tài nguyên. Đây là cách giữ được đầy đủ hợp đồng của SDK mà không giấu bước xử lý lỗi vào nơi gọi `subscribe()`.

### 4.4. API đã trả Promise

Nếu SDK chỉ trả `Promise<T>`, `from(promise)` có thể phát kết quả rồi hoàn tất:

```ts
import { from } from 'rxjs';

const value$ = from(loadValueAsPromise());
```

Nhưng **unsubscribe khỏi `from(Promise)` không hủy được Promise hoặc tác vụ bên dưới**. Nó ngăn consumer nhận kết quả sau khi subscription kết thúc. Nếu API thật sự hỗ trợ hủy qua `AbortSignal` hoặc `cancel()`, cần đưa quyền hủy vào adapter riêng, không suy rằng Promise tự có teardown làm dừng công việc. Với `fetch`, RxJS còn có `fromFetch` (`rxjs/fetch`) hỗ trợ việc abort phù hợp với vòng đời subscription.

## 5. Chuyển callback một lần sang Observable có quyền hủy

Giả sử hệ thống cũ có một SDK tìm sản phẩm: truyền từ khóa và hai callback; SDK trả handle để **hủy tác vụ nếu vẫn còn chạy**.

```ts
import { Observable } from 'rxjs';

interface Product { id: number; name: string; }

interface CancelHandle { cancel(): void; }

interface LegacyProductSdk {
  search(
    query: string,
    onSuccess: (products: Product[]) => void,
    onError: (reason: unknown) => void,
  ): CancelHandle;
}

function searchProducts$(
  sdk: LegacyProductSdk,
  query: string,
): Observable<Product[]> {
  return new Observable<Product[]>(subscriber => {
    let settled = false;

    const task = sdk.search(
      query,
      products => {
        settled = true;
        subscriber.next(products);
        subscriber.complete();
      },
      reason => {
        settled = true;
        subscriber.error(reason);
      },
    );

    return () => {
      // Theo hợp đồng SDK: chỉ gọi cancel nếu tác vụ còn đang chạy.
      if (!settled) task.cancel();
    };
  });
}
```

Đây là adapter **cold**: mỗi subscriber tạo một lần gọi `sdk.search`. Theo hợp đồng giả định, SDK tự giải phóng tài nguyên khi callback thành công/lỗi được gửi; `cancel()` chỉ có ý nghĩa với tác vụ còn chờ. Nếu SDK thực tế yêu cầu gọi `dispose()` cho handle ở cả trường hợp kết thúc thành công, teardown phải gọi thêm `dispose()` theo tài liệu của SDK, bất kể `settled`.

Diễn tiến chính:

| Sự kiện | Adapter thực hiện | Tác động lên SDK |
| --- | --- | --- |
| Consumer subscribe | Gọi `sdk.search(...)` để tạo tác vụ | Bắt đầu tìm kiếm một lần. |
| SDK báo thành công | Phát `next(products)`, sau đó `complete()` | Tác vụ đã hoàn tất; teardown không gọi `cancel()` vì `settled = true`. |
| SDK báo lỗi | Gọi `subscriber.error(reason)` | Subscription kết thúc; teardown chạy. |
| Consumer unsubscribe khi đang chờ | RxJS chạy hàm teardown | Gọi `task.cancel()`, nếu SDK hỗ trợ hủy. |
| SDK vẫn gọi callback sau khi unsubscribe vì race | `subscriber` đã đóng, không chuyển giá trị đến consumer | Cần xem SDK có thực sự dừng tài nguyên hay không. |

**Trường hợp callback đồng bộ:** Một SDK có thể lấy dữ liệu cache và gọi `onSuccess` **ngay trong** `sdk.search`, trước khi trả về `task`. RxJS vẫn xử lý đúng: sau khi `new Observable` trả hàm teardown, RxJS thấy subscription đã đóng nên thực thi teardown đó. Trong ví dụ này `settled` đã là `true`, vì thế không cần gọi `task.cancel()`. Không nên lưu handle vào biến toàn cục hoặc buộc callback phải bất đồng bộ chỉ để né tình huống đó.

**Giới hạn quan trọng:** Một SDK có thể không cung cấp handle hủy. Khi đó adapter chỉ kiểm soát luồng phát tới người đăng ký; nó **không tự tạo ra khả năng hủy hoạt động gốc**. Cần mô tả rõ giới hạn này trong giao diện service và cân nhắc request ID hoặc kiểm tra phiên bản khi kết quả cũ có thể đến trễ. Đối với lệnh ghi dữ liệu, `cancel()` ở client cũng không bảo đảm backend hoàn tác lệnh đã nhận.

## 6. Callback lỗi, kết thúc và ngoại lệ khi thiết lập

Không phải callback nào cũng đại diện cho giá trị thành công. Nếu SDK có ba tín hiệu độc lập `onData`, `onError`, `onClosed`, cách ánh xạ thường là:

```ts
import { Observable } from 'rxjs';

interface EventFeed<T> {
  listen(handlers: {
    onData(data: T): void;
    onError(reason: unknown): void;
    onClosed(): void;
  }): () => void;
}

function fromLegacyFeed<T>(feed: EventFeed<T>): Observable<T> {
  return new Observable<T>(subscriber => {
    const unlisten = feed.listen({
      onData: data => subscriber.next(data),
      onError: reason => subscriber.error(reason),
      onClosed: () => subscriber.complete(),
    });

    return () => unlisten();
  });
}
```

`onClosed` là tín hiệu SDK đã kết thúc nguồn, còn `unsubscribe()` do consumer chủ động thực hiện **không tự gọi `complete` callback**. Cả complete, error và unsubscribe đều khiến RxJS chạy teardown khi callback gốc được gắn vào một subscription.

Nếu việc đăng ký callback có thể ném ngoại lệ, cần bảo đảm tài nguyên đã cấp phát được thu hồi. RxJS chuyển ngoại lệ phát sinh từ hàm producer sang error của subscription. Tuy nhiên, nếu SDK đã gắn một listener rồi **ném lỗi trước khi trả về handle**, Observable không thể tự biết cách gỡ listener đó. Adapter nên tuân theo một hợp đồng đăng ký nguyên tử hoặc dùng API của SDK để đảm bảo rollback khi thiết lập thất bại.

### Các tình huống cần xử lý tường minh

- **SDK gọi callback nhiều lần sau khi thành công:** Với tác vụ một lần, `complete()` khóa subscriber; giá trị sau đó không được phát. Nhưng adapter cũng phải kiểm tra liệu SDK có đang giữ tài nguyên vì lỗi thiết kế của SDK hay không.
- **Callback đến trễ sau `unsubscribe()`:** RxJS không gửi `next` tới subscriber đã đóng; việc chặn xử lý ở upstream cần được thực hiện bằng `off`/`cancel` nếu API hỗ trợ.
- **SDK gọi lỗi sau khi hoàn tất:** Observer không nhận hai tín hiệu kết thúc; ghi log những lỗi hệ thống ở nơi thích hợp, không cố gọi lại `error` trên subscription đã đóng.
- **Callback quá dày:** `Observable` không tự thêm backpressure cho API callback; có thể dùng `throttleTime`, `auditTime` hoặc `sampleTime` phù hợp với nghiệp vụ trước khi đưa vào change detection.
- **Nhiều tham số callback:** Đóng gói chúng thành một object có kiểu rõ ràng, ví dụ `{ id, timestamp, payload }`, thay vì phát một tuple khó đọc hoặc ép `any` xuyên suốt ứng dụng.

## 7. Ghép adapter vào luồng trạng thái Angular

Sau khi adapter có hợp đồng hủy, component chỉ cần xử lý **trạng thái hiển thị**. Ví dụ trang tìm kiếm dùng SDK ở mục 5. Mỗi khi từ khóa ổn định thay đổi, yêu cầu cũ trở nên lỗi thời và `switchMap` sẽ unsubscribe inner Observable cũ.

```ts
import { AsyncPipe } from '@angular/common';
import { Component, InjectionToken, inject } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { Observable, of } from 'rxjs';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  startWith,
  switchMap,
} from 'rxjs/operators';

// LegacyProductSdk, Product và searchProducts$ được định nghĩa ở mục 5.
export const LEGACY_PRODUCT_SDK =
  new InjectionToken<LegacyProductSdk>('LEGACY_PRODUCT_SDK');

type SearchState =
  | { status: 'idle' }
  | { status: 'loading'; query: string }
  | { status: 'ready'; query: string; products: Product[] }
  | { status: 'error'; query: string; message: string };

@Component({
  selector: 'app-product-search',
  standalone: true,
  imports: [AsyncPipe, ReactiveFormsModule],
  template: `
    <input [formControl]="query" placeholder="Tìm sản phẩm" />
    @if (state$ | async; as state) {
      @switch (state.status) {
        @case ('idle') { <p>Nhập từ khóa.</p> }
        @case ('loading') { <p>Đang tìm {{ state.query }}...</p> }
        @case ('error') { <p>{{ state.message }}</p> }
        @case ('ready') {
          <p>Có {{ state.products.length }} kết quả.</p>
          @for (product of state.products; track product.id) {
            <p>{{ product.name }}</p>
          }
        }
      }
    }
  `,
})
export class ProductSearchComponent {
  private readonly sdk = inject(LEGACY_PRODUCT_SDK);
  readonly query = new FormControl('', { nonNullable: true });

  readonly state$: Observable<SearchState> = this.query.valueChanges.pipe(
    startWith(this.query.value),
    map(value => value.trim()),
    debounceTime(250),
    distinctUntilChanged(),
    switchMap(query => {
      if (!query) return of<SearchState>({ status: 'idle' });

      return searchProducts$(this.sdk, query).pipe(
        map((products): SearchState => ({
          status: 'ready', query, products,
        })),
        catchError(() => of<SearchState>({
          status: 'error', query, message: 'Không thể tải kết quả.',
        })),
        startWith({ status: 'loading', query } as SearchState),
      );
    }),
  );
}
```

Ứng dụng cần khai báo provider ánh xạ `LEGACY_PRODUCT_SDK` tới instance SDK thật. Adapter nằm ở tầng tích hợp với thư viện cũ; component không trực tiếp giữ handle `cancel()` hoặc callback. `AsyncPipe` đăng ký khi template hiển thị và unsubscribe khi view bị hủy, khiến teardown của inner request đang chạy được gọi.

| Thời điểm | Sự kiện | Kết quả và quyền hủy |
| --- | --- | --- |
| `t0` | Nhập `ang`; sau 250 ms ổn định | `switchMap` mở request `ang`, phát `loading(ang)`. |
| `t1` | Nhập tiếp `angular`; sau 250 ms ổn định | Inner request `ang` bị unsubscribe; adapter gọi `cancel()` nếu chưa hoàn tất; mở request mới. |
| `t2` | Callback của `ang` đến trễ | Subscriber cũ đã đóng nên không phát `ready(ang)`. |
| `t3` | Request `angular` thành công | Phát `ready(angular, products)` rồi `complete` inner. |
| `t4` | Rời trang khi có request đang chạy | `AsyncPipe` ngắt subscription ngoài, làm teardown request còn hoạt động. |

`debounceTime(250)` trì hoãn việc đổi từ khóa đi tới `switchMap`; request cũ **chỉ bị hủy khi từ khóa mới đi qua debounce**, không phải ngay khi gõ phím tiếp theo. Nếu yêu cầu là vô hiệu hóa mọi kết quả cũ ngay tại lần nhấn phím đầu tiên, cần bổ sung chính sách hủy dựa trên sự kiện đầu vào thô.

Nếu UI sử dụng Signals, có thể chuyển một lần từ `state$` sang signal bằng `toSignal(this.state$, { initialValue: { status: 'idle' } as SearchState })` tại field initializer trong injection context. `toSignal` đăng ký ngay lúc được gọi và mặc định dọn khi context bị hủy. Nếu code phải `subscribe()` vì side effect khác render, dùng `takeUntilDestroyed(destroyRef)` theo scope consumer. **Không cần** cả `AsyncPipe` lẫn `toSignal` cùng subscribe vào một Observable lạnh chỉ để đọc hai kiểu giá trị, vì làm vậy có thể tạo hai tác vụ SDK độc lập.

Trong NgRx, nên bọc callback thành Observable ở service/adaptor rồi dùng trong Effect; NgRx runtime quản lý subscription của Effect, còn `switchMap` hoặc action hủy tường minh quản lý tác vụ con. Đừng gọi `.subscribe()` riêng trong `createEffect` chỉ để kích hoạt SDK, vì điều đó tách việc hủy khỏi luồng action.

## 8. Một hay nhiều subscriber: trách nhiệm chia sẻ

Với `noticeStream$(feed)` hoặc `searchProducts$(sdk, query)`, **mỗi lần subscribe có một lần đăng ký SDK**. Nếu hai widget cần cùng dữ liệu đang chạy, cần lựa chọn có chủ đích giữa hai kiểu:

- **Độc lập:** mỗi widget có subscription và handle riêng, gỡ của widget A không tác động widget B. Phù hợp khi từng widget có bộ lọc hoặc chính sách hủy riêng.
- **Chia sẻ:** nhiều widget nghe một subscription upstream, ví dụ `share()` hoặc `shareReplay({ bufferSize: 1, refCount: true })`; khi người nghe cuối cùng unsubscribe, upstream được ngắt và teardown chạy. Phù hợp với một nguồn cần tiết kiệm tài nguyên hoặc một request dùng chung.

```ts
import { shareReplay } from 'rxjs/operators';

// Hai consumer đồng thời dùng chung một lần gọi SDK.
const sharedResults$ = searchProducts$(sdk, 'angular').pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);

const widgetA = sharedResults$.subscribe();
const widgetB = sharedResults$.subscribe();

widgetA.unsubscribe(); // Widget B còn dùng kết quả.
widgetB.unsubscribe(); // Upstream có thể được ngắt nếu vẫn đang chạy.
```

Ở đây `sdk` là `LegacyProductSdk` đã có sẵn. `shareReplay` cũng có ngữ nghĩa cache sau khi nguồn hoàn tất; việc gọi lại subscribe sau thành công không nhất thiết tạo request mới. Hãy ghi rõ **thời hạn cache** và nhu cầu làm mới dữ liệu, thay vì cho rằng `refCount` đồng nghĩa luôn tạo lại request. Nếu đó là kết nối socket dài hạn được service sở hữu, việc hủy subscription của một component không được đóng socket chung nếu service còn consumer hoặc nghĩa vụ khác.

## 9. Kiểm thử adapter: quan sát callback và teardown

Các kiểm thử nên xác minh **sự kiện đăng ký/gỡ/hủy thực tế**, không chỉ giá trị cuối cùng. Có thể làm hoàn toàn bằng fake SDK để không phụ thuộc timer hay mạng thật.

### 9.1. Kiểm thử listener được gỡ đúng lần đăng ký

```ts
describe('noticeStream$', () => {
  class FakeFeed implements LegacyNoticeFeed {
    readonly handlers = new Set<(notice: Notice) => void>();
    unlistenCount = 0;

    onNotice(handler: (notice: Notice) => void): () => void {
      this.handlers.add(handler);
      return () => {
        this.unlistenCount++;
        this.handlers.delete(handler);
      };
    }

    emit(notice: Notice): void {
      for (const handler of this.handlers) handler(notice);
    }
  }

  it('gỡ mỗi handler khi subscriber tương ứng hủy', () => {
    const feed = new FakeFeed();
    const a: string[] = [];
    const b: string[] = [];
    const stream$ = noticeStream$(feed);

    const subA = stream$.subscribe(value => a.push(value.id));
    const subB = stream$.subscribe(value => b.push(value.id));
    expect(feed.handlers.size).toBe(2);

    feed.emit({ id: '1', text: 'hello' });
    subA.unsubscribe();
    expect(feed.handlers.size).toBe(1);

    feed.emit({ id: '2', text: 'world' });
    subB.unsubscribe();

    expect(a).toEqual(['1']);
    expect(b).toEqual(['1', '2']);
    expect(feed.handlers.size).toBe(0);
    expect(feed.unlistenCount).toBe(2);
  });
});
```

Test này cũng chứng minh hai subscriber là hai đăng ký tách biệt và việc hủy một người nghe không làm mất dữ liệu của người còn lại.

### 9.2. Kiểm thử hủy yêu cầu cũ, tránh callback đến trễ

```ts
import { Subject, switchMap } from 'rxjs';

it('hủy request A trước khi tạo kết quả cho B', () => {
  type Request = {
    query: string;
    succeed: (items: Product[]) => void;
    fail: (error: unknown) => void;
    cancel: jasmine.Spy;
  };

  const requests: Request[] = [];
  const sdk: LegacyProductSdk = {
    search(query, onSuccess, onError) {
      const request: Request = {
        query,
        succeed: onSuccess,
        fail: onError,
        cancel: jasmine.createSpy('cancel'),
      };
      requests.push(request);
      return { cancel: request.cancel };
    },
  };

  const query$ = new Subject<string>();
  const received: string[] = [];
  const subscription = query$.pipe(
    switchMap(query => searchProducts$(sdk, query)),
  ).subscribe(items => received.push(items[0]?.name ?? 'empty'));

  query$.next('A');
  query$.next('B');
  expect(requests[0].cancel).toHaveBeenCalledTimes(1);

  // Giả lập SDK vẫn phát callback A dù đã nhận lệnh cancel.
  requests[0].succeed([{ id: 1, name: 'stale' }]);
  requests[1].succeed([{ id: 2, name: 'fresh' }]);

  expect(received).toEqual(['fresh']);
  expect(requests[1].cancel).not.toHaveBeenCalled();

  subscription.unsubscribe();
});
```

`cancel()` là spy của fake SDK, nên test chứng minh **adapter đã gọi lệnh hủy**. Nó chưa chứng minh một SDK hoặc server thật đã dừng tác vụ; bằng chứng đó cần kiểm thử tích hợp tương ứng.

### 9.3. Ma trận kiểm thử bổ sung

| Trường hợp | Kết quả cần xác nhận |
| --- | --- |
| Callback thành công một lần | Phát đúng một giá trị rồi `complete`; không gọi `cancel` sau khi đã hoàn tất theo hợp đồng SDK ở mục 5. |
| Callback lỗi | Phát `error`, không phát `complete`; component có thể dùng `catchError` để chuyển thành state lỗi. |
| Consumer hủy trước callback | Hàm `cancel`/`unlisten` được gọi; không còn giá trị được chuyển tới consumer. |
| SDK phát callback đồng bộ trong hàm đăng ký | Không bỏ sót giá trị; teardown vẫn được xét sau khi setup trả về. |
| `on(...)` trả token hoặc `off(handler)` | Token/tham chiếu handler được sử dụng chính xác khi gỡ đăng ký. |
| Nhiều consumer đăng ký | Teardown của subscription A không giải phóng nhầm tài nguyên của B. |
| SDK không hỗ trợ cancel | Observable không tiếp tục emit sau unsubscribe nhưng phải ghi nhận tác vụ gốc có thể còn chạy. |

## 10. Bài thực hành: adapter callback của dịch vụ giao hàng

Ứng dụng Angular có SDK giao hàng cũ với hai API:

```ts
interface DeliveryPoint {
  orderId: string;
  latitude: number;
  longitude: number;
}

interface LegacyDeliverySdk {
  watchLocation(
    orderId: string,
    onPoint: (point: DeliveryPoint) => void,
    onError: (reason: unknown) => void,
  ): { stop(): void };

  getLatestLocation(
    orderId: string,
    onSuccess: (point: DeliveryPoint) => void,
    onError: (reason: unknown) => void,
  ): { cancel(): void };
}
```

**Tình huống:** Màn hình mở đơn `A`, sau đó chuyển sang đơn `B` khi SDK của `A` còn đang phát vị trí. Người dùng có thể đóng màn hình giữa chừng. Trong cùng ứng dụng, thanh trạng thái khác có thể đang nghe vị trí của một đơn riêng.

**Yêu cầu:**

1. Viết `watchLocation$(sdk, orderId): Observable<DeliveryPoint>` phát nhiều lần, dùng `onPoint`/`onError`, và gọi đúng `stop()` trong teardown. Có nên `complete()` sau vị trí đầu tiên không? Giải thích.
2. Viết `getLatestLocation$(sdk, orderId): Observable<DeliveryPoint>` chỉ phát một lần thành công rồi hoàn tất; nếu consumer hủy khi còn chờ thì gọi `cancel()`.
3. Tạo luồng chọn đơn `selectedOrderId$` bằng `switchMap` để việc chọn `B` ngừng consumer của `A`. Xác định ai sở hữu subscription khi dữ liệu được đọc trong template bằng `AsyncPipe`.
4. Đề xuất kiểm thử phát vị trí `A1`, đổi sang `B`, cố tình gọi callback `A2` đến trễ, sau đó hủy màn hình; xác nhận `A2` không được hiển thị và các handle được dọn đúng.

**Gợi ý tự đối chiếu:** `watchLocation` là nguồn nhiều sự kiện, nên không `complete` sau một vị trí; `getLatestLocation` hữu hạn và nên `next` rồi `complete` sau thành công. Mỗi lời gọi hàm SDK tạo một handle phải được teardown của subscription tương ứng quản lý. `switchMap` hủy phần lắng nghe đơn cũ khi ID đổi. `AsyncPipe` chịu trách nhiệm kết thúc subscription khi view bị hủy. Nếu SDK dùng kết nối mạng chung, cần phân biệt handle lắng nghe của từng đơn với quyền đóng kết nối toàn cục.

## 11. Checklist trước khi đưa adapter vào ứng dụng

- [ ] Đã xác định callback phát một lần hay nhiều lần và điểm kết thúc hợp lệ.
- [ ] Đã ánh xạ callback thành `next`, `error`, `complete` đúng ý nghĩa API.
- [ ] Đăng ký callback xảy ra tại thời điểm subscribe, trừ khi nguồn dùng chung được sở hữu rõ ràng.
- [ ] Có teardown cho mọi tài nguyên cấp phát bởi lần đăng ký: listener, timer, handle, request.
- [ ] Teardown dùng đúng handler hoặc token mà API gốc cấp cho lần đăng ký đó.
- [ ] Đã xử lý callback đến trễ, callback đồng bộ và trường hợp SDK không thực sự hỗ trợ cancel.
- [ ] Component dùng `AsyncPipe`, `toSignal` hoặc `takeUntilDestroyed` theo vòng đời tiêu thụ.
- [ ] Có chính sách hủy khi đầu vào thay đổi (`switchMap` hoặc tương đương), độc lập với hủy khi view biến mất.
- [ ] Nếu chia sẻ nguồn, đã ghi rõ consumer cuối cùng nào được dừng upstream và chính sách cache.
- [ ] Fake SDK trong test xác nhận các lệnh `off`, `stop`, `cancel` thực sự được gọi.

**Nguyên tắc ghi nhớ:** Adapter callback → Observable có hai nửa bắt buộc đi cùng nhau: **đăng ký callback khi bắt đầu lắng nghe** và **trả tài nguyên về đúng API gốc khi kết thúc lắng nghe**. Chỉ khi cả hai nửa được thiết kế rõ, Angular mới có thể sử dụng Signals, RxJS hoặc NgRx để thay đầu vào, hủy yêu cầu cũ và kiểm thử trạng thái một cách dự đoán được.
