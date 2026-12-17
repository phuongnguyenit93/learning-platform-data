# Đánh giá bộ nhớ khi replay dữ liệu lớn hoặc nhiều khóa

> **Chương:** Chia sẻ và cache  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx; kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

`shareReplay` và `ReplaySubject` giúp một người đăng ký mới nhận lại dữ liệu đã phát, tránh tải lại dữ liệu và làm giao diện phản hồi nhanh hơn. Tuy nhiên, **số lượng giá trị replay nhỏ không đồng nghĩa mức dùng bộ nhớ nhỏ**: một giá trị có thể là mảng hàng chục nghìn bản ghi, và mỗi khóa cache có thể sở hữu một bộ đệm riêng. Trong ứng dụng Angular có nhiều tài khoản, bộ lọc, trang hoặc luồng thời gian thực, bộ nhớ còn có thể bị giữ bởi service, Signal và NgRx Store sau khi component biến mất.

Bài này hướng dẫn xác định **dữ liệu nào còn được tham chiếu**, ước lượng chi phí theo kích thước và số khóa, thiết kế giới hạn hợp lý, rồi đo kiểm bằng công cụ thực tế. Trọng tâm là khả năng giải thích *vì sao* bộ nhớ tăng và *khi nào* có thể được giải phóng.

## 1. Replay thực sự giữ những gì?

Một luồng RxJS có thể phát ra các giá trị rất khác nhau:

```ts
type EventItem = { id: string; text: string };

// Mỗi next() mang một bản ghi.
const event$ = new Subject<EventItem>();

// Mỗi next() mang cả một mảng có thể chứa hàng nghìn bản ghi.
const eventList$ = new Subject<readonly EventItem[]>();
```

Với `shareReplay({ bufferSize: 1, refCount: true })`, bộ đệm giữ **một lần phát gần nhất**. Nếu lần phát đó là mảng lớn, mọi phần tử được tham chiếu từ mảng có thể tiếp tục nằm trong heap. Với `bufferSize: 3`, ba mảng khác nhau có thể được giữ đồng thời; nếu các mảng dùng chung đối tượng, phần bộ nhớ trùng nhau không bị nhân ba nhưng các phần khác nhau vẫn còn sống.

```mermaid
flowchart LR
    A[HTTP hoặc luồng sự kiện] --> B[Observable được share]
    B --> C[ReplaySubject và bộ đệm]
    D[Service Map theo khóa] --> B
    C --> E[AsyncPipe hoặc toSignal]
    C --> F[Subscriber khác]
```

Cần phân biệt bốn nơi có thể giữ tham chiếu:

| Nơi giữ dữ liệu | Ví dụ | Điều kiện thường để giải phóng |
| --- | --- | --- |
| Bộ đệm replay | `ReplaySubject(3)`, `shareReplay(1)` | Giá trị bị loại khỏi buffer, bộ đệm được reset, hoặc chính chuỗi tham chiếu đến Observable/bộ đệm được thu hồi |
| Cache theo khóa | `Map<string, Observable<Data>>` trong singleton service | `delete`, `clear`, chính sách loại bỏ, hoặc service không còn được tham chiếu |
| Người tiêu thụ | `AsyncPipe`, `toSignal`, subscription thủ công | Hủy subscription và giải phóng các tham chiếu đến dữ liệu được giữ riêng ở người tiêu thụ |
| Trạng thái ứng dụng | Signal, `BehaviorSubject`, NgRx Store/entities | Ghi đè/xóa trạng thái hoặc phá hủy phạm vi sở hữu phù hợp |

JavaScript dùng **garbage collection dựa trên khả năng còn truy cập**. Gọi `unsubscribe()` ngăn subscriber tiếp tục nhận giá trị và có thể ngắt nguồn dữ liệu, nhưng không tự xóa `Map`, bộ đệm của luồng HTTP đã hoàn thành, hay dữ liệu đã sao chép vào Store. Ngược lại, một heap tăng trong lúc tải dữ liệu rồi giảm sau garbage collection chưa đủ để kết luận có rò rỉ.

## 2. Ước lượng rủi ro theo ba chiều

Hãy xác định:

- **`K` — số khóa sống đồng thời:** người dùng, tenant, bộ lọc, trang, tham số truy vấn hoặc tổ hợp của chúng.
- **`B` — số lần phát được giữ cho mỗi khóa:** `bufferSize`; với một snapshot mảng, `B = 1` vẫn có thể rất lớn.
- **`P` — kích thước heap của một giá trị được giữ:** tính cả phần tử, chuỗi, đối tượng lồng nhau và các tham chiếu mà giá trị kéo theo.

Ước lượng sơ bộ trong trường hợp mỗi khóa và mỗi lần phát giữ dữ liệu độc lập:

\[
M_{\text{replay}} \approx K \times B \times P + M_{\text{subjects/cache/subscribers}}
\]

Đây là **mô hình ra quyết định**, không phải công thức đo heap chính xác. Kết quả JSON gửi qua mạng, số ký tự của `JSON.stringify`, dung lượng trên đĩa và kích thước đối tượng trong V8 không giống nhau. Các snapshot có thể chia sẻ tham chiếu; các phép `map`/spread có thể lại tạo mảng hoặc đối tượng mới. Hãy lấy `P` từ phép đo thực tế trên bộ dữ liệu đại diện.

**Ví dụ:** Một màn hình lưu danh sách có retained size đo được xấp xỉ **2 MiB/khóa**. Với 40 khóa và `bufferSize: 1`, riêng các payload độc lập đã khoảng **80 MiB**. Nếu giữ 4 phiên bản độc lập cho mỗi khóa, con số có thể tiến tới **320 MiB**, chưa tính cache, component và các cấu trúc khác. Dùng `bufferSize: 1` giảm hệ số `B` nhưng không giải quyết số khóa `K` không giới hạn.

Ngoài mức dùng bộ nhớ ổn định, cần đo **đỉnh bộ nhớ** khi có dữ liệu cũ, phản hồi HTTP mới và mảng biến đổi cùng tồn tại. Một thao tác `map(items => items.map(...))` có thể tạm giữ cả danh sách gốc lẫn danh sách kết quả. Thiết bị cấu hình thấp dễ gặp dừng do GC hoặc tab bị đóng trước khi biểu đồ cho thấy một trạng thái ổn định.

## 3. Những cấu hình dễ khiến heap tăng

### 3.1. Replay vô hạn

```ts
const unsafe$ = source$.pipe(
  shareReplay() // Không giới hạn bufferSize khi bỏ toàn bộ tham số.
);

const alsoUnsafe = new ReplaySubject<EventItem>(); // Buffer không giới hạn.
```

Với một stream dài hạn, số giá trị tích lũy tăng theo thời gian. Khi không có nhu cầu phát lại lịch sử, hãy dùng `share()`; khi cần một trạng thái gần nhất, cân nhắc `shareReplay({ bufferSize: 1, refCount: true })`. Nếu nghiệp vụ cần lịch sử `N` phần tử, giới hạn `N` theo yêu cầu sản phẩm và kiểm thử với kích thước phần tử lớn nhất hợp lý.

### 3.2. Một buffer cho mỗi khóa nhưng Map không bao giờ xóa

```ts
@Injectable({ providedIn: 'root' })
export class UnboundedCatalogCache {
  private readonly http = inject(HttpClient);
  private readonly byQuery = new Map<string, Observable<Product[]>>();

  get(query: string): Observable<Product[]> {
    const existing = this.byQuery.get(query);
    if (existing) return existing;

    const result$ = this.http
      .get<Product[]>('/api/products', { params: { query } })
      .pipe(shareReplay({ bufferSize: 1, refCount: true }));

    this.byQuery.set(query, result$);
    return result$;
  }
}
```

Vì service có scope `root`, `byQuery` có thể sống suốt phiên ứng dụng. Người dùng gõ hàng trăm chuỗi tìm kiếm sẽ tạo hàng trăm khóa. **`refCount: true` không đặt giới hạn số phần tử của `Map`**; hơn nữa, `shareReplay` thường giữ kết quả của nguồn HTTP **đã hoàn thành** để phát lại cho subscription đến sau, dù subscriber cũ đã hủy. Hủy subscription của component không làm mất cache của service.

### 3.3. Nhầm `windowTime` với thời hạn dữ liệu

`shareReplay({ bufferSize: 1, windowTime: 60_000, refCount: true })` giới hạn **tuổi của phần tử trong bộ đệm replay**, không tự thực hiện một HTTP GET mới sau 60 giây. Với luồng HTTP đã complete, subscriber đến muộn có thể nhận luồng complete mà không có giá trị nếu phần tử cũ đã hết hạn. Muốn chính sách *cache TTL → gọi lại API*, phải quản lý TTL và việc tạo Observable mới ở tầng cache.

### 3.4. Nhóm luồng theo quá nhiều khóa

`groupBy(event => event.accountId)` hoặc nhiều `ReplaySubject` trong dictionary có thể tạo nhiều nhóm đang sống. Khi tập khóa liên tục mở rộng, số nhóm và subscription tăng; cần định nghĩa thời điểm đóng nhóm bằng duration/lifecycle, hoặc dùng cache hữu hạn nếu mục tiêu chỉ là lấy snapshot gần nhất. Với feed không cần replay, việc lưu cả lịch sử sự kiện chỉ để dựng UI thường là không cần thiết.

## 4. Thiết kế cache hữu hạn cho dữ liệu HTTP

Một cache theo khóa nên trả lời được: **khóa được tạo thế nào, khi nào hết hạn, tối đa bao nhiêu khóa, khi nào xóa vì thay đổi phiên/ngữ cảnh, và xử lý lỗi ra sao?** Dưới đây là ví dụ Angular sử dụng TTL và LRU đơn giản. Những subscriber cùng khóa chia sẻ request; kết quả thành công được replay; cache loại khóa hết hạn, khóa lâu không được dùng, và khóa gặp lỗi.

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, catchError, shareReplay, throwError } from 'rxjs';

interface Order {
  id: string;
  total: number;
}

interface CacheEntry {
  stream$: Observable<readonly Order[]>;
  expiresAt: number;
  token: symbol;
}

@Injectable({ providedIn: 'root' })
export class OrdersCache {
  private readonly http = inject(HttpClient);
  private readonly entries = new Map<string, CacheEntry>();
  private readonly ttlMs = 5 * 60_000;
  private readonly maxEntries = 20;

  get(accountId: string): Observable<readonly Order[]> {
    const now = Date.now();
    this.evictExpired(now);

    const cached = this.entries.get(accountId);
    if (cached) {
      // Map giữ thứ tự chèn: đưa khóa vừa dùng về cuối để thực hiện LRU.
      this.entries.delete(accountId);
      this.entries.set(accountId, cached);
      return cached.stream$;
    }

    const token = Symbol(accountId);
    const stream$ = this.http
      .get<readonly Order[]>('/api/orders', { params: { accountId } })
      .pipe(
        catchError(error => {
          // Chỉ xóa entry thuộc đúng request đang lỗi, tránh xóa bản mới.
          if (this.entries.get(accountId)?.token === token) {
            this.entries.delete(accountId);
          }
          return throwError(() => error);
        }),
        shareReplay({ bufferSize: 1, refCount: true })
      );

    this.entries.set(accountId, {
      stream$,
      expiresAt: now + this.ttlMs,
      token
    });
    this.evictOverflow();
    return stream$;
  }

  invalidate(accountId: string): void {
    this.entries.delete(accountId);
  }

  clear(): void {
    this.entries.clear();
  }

  private evictExpired(now: number): void {
    for (const [key, entry] of this.entries) {
      if (entry.expiresAt <= now) this.entries.delete(key);
    }
  }

  private evictOverflow(): void {
    while (this.entries.size > this.maxEntries) {
      const oldest = this.entries.keys().next().value;
      if (oldest === undefined) break;
      this.entries.delete(oldest);
    }
  }
}
```

**Phạm vi của ví dụ:** `accountId` đại diện cho khóa đã bao gồm đúng phạm vi dữ liệu được phép truy cập. Trong ứng dụng thực, nếu phản hồi còn phụ thuộc người dùng, tenant, phân trang, bộ lọc hoặc quyền truy cập, khóa phải phân biệt đủ các tham số đó; gọi `clear()` khi đăng xuất/đổi tài khoản, và `invalidate()` khi cập nhật dữ liệu. TTL trên đây được tính từ thời điểm tạo entry, được kiểm tra trong lần `get()` tiếp theo; nó **không hẹn giờ tự xóa khi ứng dụng không truy cập cache**. Giới hạn 20 khóa giúp bộ cache vẫn có cận ngay cả khi người dùng ngừng truy cập.

`delete()`/`clear()` bỏ tham chiếu của **Map** đến Observable. Nếu subscriber khác vẫn giữ luồng hoặc dữ liệu, bộ nhớ tương ứng chưa chắc thu hồi ngay. `refCount: true` giúp nguồn HTTP đang chạy bị hủy khi không còn subscriber, nhưng không có nghĩa hủy request của người đang dùng dữ liệu ngay lúc entry bị loại. Nếu sản phẩm yêu cầu dừng cả request khi chuyển tài khoản, phải phối hợp hủy luồng ở phía consumer (`switchMap`, `takeUntilDestroyed`) và dọn state mang dữ liệu cũ.

### Khi không cần cache kết quả đã complete

Nếu mục tiêu chỉ là dùng chung một luồng **đang hoạt động** và cho phép tạo nguồn mới sau khi complete, có thể điều khiển reset qua `share`:

```ts
import { ReplaySubject, share } from 'rxjs';

const sharedWhileActive$ = source$.pipe(
  share({
    connector: () => new ReplaySubject<Snapshot>(1),
    resetOnError: true,
    resetOnComplete: true,
    resetOnRefCountZero: true
  })
);
```

Cấu hình này phục vụ vòng đời khác với cache HTTP giữ kết quả sau hoàn thành: subscription sau khi nguồn complete có thể kích hoạt nguồn mới. Cần quyết định theo nghiệp vụ, bởi request mới làm tăng lưu lượng mạng và thời gian chờ.

## 5. Giảm kích thước payload trước khi replay

Ngay cả cache tối đa 20 khóa cũng có thể quá lớn nếu mỗi khóa chứa một báo cáo vài trăm nghìn bản ghi. Thay đổi mô hình dữ liệu thường đem lại hiệu quả lớn hơn điều chỉnh `bufferSize`:

| Nhu cầu giao diện | Dữ liệu nên giữ | Điều cần tránh |
| --- | --- | --- |
| Danh sách nhiều trang | Chỉ trang hiện tại hoặc một số trang gần nhất | Cache toàn bộ các trang cho mọi tổ hợp bộ lọc |
| Bảng tổng quan | Các trường hiển thị và số liệu tổng hợp | Replay toàn bộ đối tượng API có nhiều trường không dùng |
| Feed thời gian thực | Trạng thái hiện tại hoặc `N` sự kiện gần nhất | `ReplaySubject` giữ toàn bộ sự kiện từ lúc mở app |
| Dữ liệu theo tài khoản | Vài khóa vừa sử dụng, có TTL và giới hạn kích thước | `Map` không giới hạn, giữ dữ liệu tài khoản đã rời |

Ví dụ luồng sự kiện chỉ cần 50 mục mới nhất:

```ts
import { scan, shareReplay } from 'rxjs';

interface UiEvent {
  id: string;
  message: string;
}

const recentEvents$ = events$.pipe(
  scan<UiEvent, readonly UiEvent[]>(
    (recent, event) => [...recent.slice(-49), event],
    []
  ),
  shareReplay({ bufferSize: 1, refCount: true })
);
```

Replay giữ **một mảng tối đa 50 mục**. Việc copy mảng ở mỗi sự kiện có chi phí CPU và cấp phát tạm; phù hợp cho feed nhỏ nhưng cần đo lại với tốc độ phát cao. Nếu chỉ cần đếm sự kiện hoặc một phần thống kê, hãy `scan` thành trạng thái tổng hợp thay vì tạo mảng lịch sử. Nếu người dùng cần tìm kiếm trong dữ liệu lớn, cân nhắc phân trang phía server thay vì kéo tất cả vào heap trình duyệt.

## 6. Các lớp trạng thái Angular cũng có thể giữ tham chiếu

Trong `ANGULAR_REACTIVE_PROGRAMMING`, một payload có thể đi qua cả RxJS, Signals và NgRx:

```text
HTTP response
  -> shareReplay(1) trong service
  -> toSignal(...) trong component
  -> NgRx action/store hoặc Signal state
  -> computed/selector/view model
```

Cùng một đối tượng có thể được chia sẻ giữa các lớp, nhưng việc copy, ánh xạ hay chuẩn hóa sẽ tạo thêm cấu trúc. Hãy xác định **ai là chủ sở hữu dữ liệu lâu dài**; tránh lưu cùng một danh sách lớn vào nhiều cache độc lập khi chỉ cần một nguồn sự thật.

- **`AsyncPipe`:** tự quản lý subscription theo vòng đời view. Điều này không xóa cache của service và không xóa giá trị đã đưa vào Store.
- **`toSignal(observable$)`:** đăng ký Observable ngay khi tạo và giữ giá trị gần nhất; thông thường subscription được dọn theo `DestroyRef` của injection context. Nên tạo Signal một lần ở phạm vi phù hợp, không gọi `toSignal` lặp lại trong template/getter. Với singleton service, phạm vi sống có thể dài hơn component.
- **`takeUntilDestroyed()`:** xử lý subscription thủ công hoặc luồng tương tác khi context bị hủy. Nếu nguồn được cache ở service, vẫn cần chính sách eviction riêng.
- **NgRx Store/entities/selectors:** state có thể giữ bản ghi ngay khi tất cả component đã unmount; selector memoization cũng có thể giữ kết quả gần đây. Cần reset đúng slice khi đổi phạm vi dữ liệu và tránh lưu một tập dữ liệu lớn vừa ở Store vừa trong cache service nếu không cần.
- **`switchMap`:** giúp hủy subscription/request cũ khi khóa tìm kiếm thay đổi. Nếu kết quả cũ còn trong `Map` hoặc state, `switchMap` một mình không giải phóng những tham chiếu đó.

Đặc biệt lưu ý **ranh giới tài khoản/quyền truy cập**: một khóa cache thiếu thông tin phiên có thể khiến người dùng sau thấy dữ liệu của người trước. Đây là lý do cần `clear()` khi đăng xuất bên cạnh việc giảm bộ nhớ.

## 7. Đo heap thay vì suy luận từ số lượng subscription

Để kiểm chứng, dùng Chrome/Edge DevTools với bản build và tập dữ liệu đại diện, chạy cùng một kịch bản nhiều lần. Trong tab **Memory**, Heap snapshot cho biết đối tượng còn sống, *retained size* và đường tham chiếu giữ chúng (*retainers*). Allocation instrumentation giúp xác định giai đoạn nào cấp phát; tab **Performance** giúp thấy GC và khoảng dừng giao diện.

Quy trình đo đề xuất:

1. **Chuẩn bị:** mở trang, đăng nhập vào ngữ cảnh thử nghiệm, chờ dữ liệu ban đầu ổn định, chủ động thu gom rác trong DevTools và lưu snapshot nền `S0`.
2. **Làm tải tăng có kiểm soát:** lần lượt truy cập 1, 10, 20, 50 khóa khác nhau; với mỗi khóa nhận dữ liệu có kích thước đã biết. Ghi cả `JS heap used`, lượng request và số entry cache.
3. **Rời màn hình:** hủy component/subscription bằng điều hướng thật, thu gom rác và chụp `S1`. Chênh lệch với `S0` cho biết phần còn được giữ sau vòng đời view.
4. **Kích hoạt eviction:** truy cập thêm khóa để vượt giới hạn, hết TTL qua đồng hồ kiểm thử hoặc gọi `clear()` ở bước có kiểm soát; sau GC chụp `S2`. Kiểm tra đường tham chiếu từ `Map`, `ReplaySubject`, Signal hoặc Store.
5. **Lặp lại chu kỳ:** tải → điều hướng → xóa cache nhiều lần. Một cache hữu hạn nên tiến tới vùng ổn định theo số khóa tối đa; đường tăng liên tục sau GC cần điều tra.

| Đại lượng | Cách ghi nhận | Điều cần kết luận |
| --- | --- | --- |
| Heap sau GC (`S0`, `S1`, `S2`) | Snapshot cùng kịch bản, cùng môi trường | Dữ liệu vẫn được giữ sau unmount/eviction hay không |
| Retained size và retainer path | Heap snapshot, tìm `Array`, `ReplaySubject`, `Map` và kiểu entity | Đối tượng nào đang giữ payload, vì sao GC chưa thu hồi |
| Số entry và tổng kích thước payload | Đếm khóa, đo đại diện từng loại payload | Tăng do số khóa hay do giá trị quá lớn |
| Subscription/HTTP request | Angular DevTools, Network, log/test có kiểm soát | Chia sẻ có giảm request và có hủy request cũ không |
| GC pause/độ trễ thao tác | Performance profiling | Người dùng có bị khựng khi tải hoặc chuyển bộ lọc không |

**Lưu ý cách đọc số đo:** trình duyệt có thể giữ heap đã cấp phát để dùng lại dù đối tượng đã được GC; vì vậy dung lượng tiến trình chưa giảm không tự chứng minh rò rỉ. Chênh lệch heap giữa hai snapshot cũng bị ảnh hưởng bởi DevTools, JIT, cache nội bộ và tải khác. Hãy so sánh sau GC, giữ điều kiện thử nghiệm cố định và đối chiếu **retainer path**. Dữ liệu 2 MiB JSON không nhất thiết chiếm 2 MiB heap.

## 8. Kiểm thử hành vi cache bằng Angular HTTP testing

Không nên chỉ kiểm thử rằng component đã `unsubscribe()`. Với cache chia sẻ dữ liệu, ít nhất cần chứng minh: hai subscriber cùng khóa có một request; subscriber mới nhận kết quả cache; hết TTL hoặc vượt giới hạn tạo request mới; lỗi không khóa cứng entry; đăng xuất xóa dữ liệu; luồng cũ bị hủy khi đổi điều kiện tìm kiếm.

Ví dụ kiểm tra việc **dùng chung request và replay kết quả HTTP** cho `OrdersCache`:

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';

describe('OrdersCache', () => {
  let cache: OrdersCache;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        OrdersCache,
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
    cache = TestBed.inject(OrdersCache);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => httpMock.verify());

  it('chia sẻ một GET và phát lại dữ liệu cho subscriber muộn', () => {
    const first: string[] = [];
    const second: string[] = [];
    const late: string[] = [];

    cache.get('account-a').subscribe(rows => first.push(rows[0].id));
    cache.get('account-a').subscribe(rows => second.push(rows[0].id));

    const request = httpMock.expectOne(req =>
      req.url === '/api/orders' &&
      req.params.get('accountId') === 'account-a'
    );
    request.flush([{ id: 'order-1', total: 100 }]);

    cache.get('account-a').subscribe(rows => late.push(rows[0].id));
    httpMock.expectNone(req => req.url === '/api/orders');

    expect(first).toEqual(['order-1']);
    expect(second).toEqual(['order-1']);
    expect(late).toEqual(['order-1']);
  });
});
```

Unit test xác nhận **ngữ nghĩa request/cache**, không đo kích thước heap thực. Để kiểm thử chính sách TTL/LRU có tính quyết định, nên tiêm clock (`now()`) và các giới hạn vào service hoặc dùng đồng hồ giả; sau đó kiểm tra `get()` tạo request mới khi TTL hết, khóa ít dùng nhất bị đẩy ra sau khi vượt cận, và `clear()` không trả dữ liệu cũ. Mức bộ nhớ còn giữ cần được xác minh bằng profiling và kịch bản trình duyệt.

## 9. Tình huống thực hành: 60 khóa báo cáo

Giả sử một dashboard Angular hiển thị báo cáo theo `accountId`:

- Người dùng có thể chuyển qua **60 tài khoản** trong một phiên.
- Mỗi phản hồi chứa một danh sách mà khi đo bằng Heap snapshot có retained size xấp xỉ **3 MiB** nếu độc lập với danh sách khác.
- Cách cũ dùng `Map<accountId, Observable<Report[]>>` không có eviction; mỗi Observable dùng `shareReplay({ bufferSize: 1, refCount: true })`.
- Thiết kế mới giới hạn **12 khóa** và chỉ giữ trường cần thiết; giả sử sau phép chiếu, retained size mỗi khóa còn **0,8 MiB**.

Với các giả định đó, ước lượng phần payload có thể được giữ là:

| Cấu hình | Phép tính | Payload ước lượng |
| --- | --- | ---: |
| Cũ: 60 khóa, 1 bản/khóa | `60 × 1 × 3 MiB` | **180 MiB** |
| Chỉ giảm số khóa còn 12 | `12 × 1 × 3 MiB` | **36 MiB** |
| Giới hạn 12 khóa và rút gọn payload | `12 × 1 × 0,8 MiB` | **9,6 MiB** |

Đây là phép tính để lựa chọn và đặt mục tiêu đo, **không bảo đảm** heap của ứng dụng giảm đúng 170,4 MiB: subscriber, Store và dữ liệu tạm có thể vẫn giữ tham chiếu; các phiên bản có thể dùng chung đối tượng; GC thu hồi theo thời điểm riêng.

Hãy thực hiện trên dữ liệu thử nghiệm: mở 60 tài khoản, rời dashboard, chụp heap, gọi `clear()` và chụp lại sau GC. Trong snapshot, truy dấu phần tử lớn qua `Map`, buffer replay, Signal và NgRx Store. Nếu heap vẫn tăng theo mỗi vòng lặp sau khi cache đã xóa, kiểm tra những nơi giữ dữ liệu khác trước khi tăng giới hạn cache hoặc quy lỗi cho RxJS.

## 10. Tiêu chí lựa chọn cấu hình

| Trường hợp | Gợi ý khởi điểm | Cần xác minh |
| --- | --- | --- |
| HTTP nhỏ, nhiều subscriber cùng màn hình | `shareReplay({ bufferSize: 1, refCount: true })` | Có dùng chung request và không tạo nhiều cache theo khóa vô hạn |
| HTTP lớn, nhiều khóa | Cache hữu hạn + TTL/invalidate + giảm payload/phân trang | Heap ổn định sau vượt giới hạn và sau đổi tài khoản |
| Luồng realtime chỉ cần trạng thái hiện tại | `share()` hoặc `shareReplay(1)` theo nhu cầu phát lại | Không giữ lịch sử vô hạn, giải phóng nguồn khi hết consumer |
| Muốn tái kết nối/tải lại sau nguồn complete | `share` với chính sách `resetOnComplete` phù hợp | Subscription mới có thực sự cần khởi động lại nguồn |
| Dữ liệu lưu trong Signal hoặc NgRx | Chỉ một nơi sở hữu lâu dài, có hành động reset/invalidate | Retainer path không còn giữ dữ liệu ngoài vòng đời nghiệp vụ |

Không có một `bufferSize`, TTL hay số khóa tối ưu cho mọi hệ thống. Chọn theo khối lượng dữ liệu thực, thiết bị mục tiêu, tỷ lệ truy cập lại và chi phí gọi API. Ghi rõ *giới hạn bộ nhớ mong muốn*, *điều kiện dữ liệu phải mới* và *điểm kết thúc vòng đời cache* để có thể kiểm thử.

## Kết luận

Khi đánh giá replay, hãy nhìn đồng thời **kích thước của từng emission (`P`)**, **số emission được giữ (`B`)** và **số khóa còn sống (`K`)**. `refCount` quản lý subscription của nguồn, nhưng không thay thế eviction; `windowTime` giới hạn tuổi replay, nhưng không phải TTL tải lại HTTP; `AsyncPipe`/`takeUntilDestroyed` quản lý người tiêu thụ, nhưng không xóa dữ liệu đã lưu trong service, Signal hay NgRx Store. Thiết kế cache có cận, xóa đúng theo phiên và đo retained size sau GC là cách đáng tin cậy để cân bằng tốc độ, bộ nhớ và tính đúng đắn của ứng dụng Angular.
