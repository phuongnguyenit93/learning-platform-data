# Giới hạn buffer, replay và cache theo nhu cầu thực tế

Trong Angular, một luồng dữ liệu có thể chạy rất lâu: người dùng gõ tìm kiếm, WebSocket gửi trạng thái liên tục, danh sách thông báo tăng dần, hoặc nhiều component cùng đọc kết quả HTTP. Nếu cứ giữ mọi sự kiện, replay toàn bộ lịch sử hoặc cache mọi tham số truy vấn, ứng dụng có thể tăng bộ nhớ, phát lại dữ liệu cũ và khó xác định khi nào cần tải lại.

Bài thuộc chương **Hiệu năng và chẩn đoán** của module **ANGULAR_REACTIVE_PROGRAMMING**. Trọng tâm là chọn mức lưu giữ **vừa đủ nhu cầu sử dụng** khi phối hợp **RxJS, Angular Signals và NgRx**, đồng thời kiểm soát đăng ký/hủy đăng ký, request bất đồng bộ và kiểm thử thay đổi trạng thái.

Một nguyên tắc xuyên suốt: **buffer, replay và cache giải quyết ba nhu cầu khác nhau**. Phải xác định người dùng muốn xem *lô sự kiện*, *một phần lịch sử gần nhất* hay *dữ liệu đã tải theo khóa* trước khi chọn cơ chế.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt `bufferTime`, `bufferCount`, `ReplaySubject`, `shareReplay` và cache theo khóa.
2. Ước lượng lượng dữ liệu được giữ trong bộ nhớ và xác định giới hạn theo số lượng, thời gian, dung lượng và vòng đời.
3. Tránh replay không giới hạn trên stream dài hạn và tránh giữ subscription nền khi không có consumer.
4. Thiết kế cache HTTP có giới hạn số entry, TTL, phân biệt request đang chạy với dữ liệu đã hoàn thành, cùng cơ chế làm mới.
5. Giải thích vì sao `windowTime` của `shareReplay` **không tự biến thành TTL cho HTTP**.
6. Viết test khẳng định giới hạn replay, chia sẻ HTTP và thay đổi cache khi hết hạn.

## 1. Ba khái niệm khác nhau

| Cơ chế | Câu hỏi giải quyết | Ví dụ | Rủi ro khi không giới hạn |
| --- | --- | --- | --- |
| **Buffer** | Gom những event vừa phát thành từng lô để xử lý | Gom log trong 250 ms để cập nhật UI | Mỗi lô quá lớn, xử lý tốn CPU, backlog |
| **Replay** | Consumer đến sau cần nhận lại bao nhiêu event cũ? | Header cần 1 trạng thái gần nhất; panel cần 50 thông báo gần nhất | Giữ mọi event cũ và replay quá nhiều |
| **Cache** | Cùng khóa dữ liệu, có thể dùng lại kết quả đã tải bao lâu? | `GET /api/products?page=1` được nhiều widget dùng chung | Dữ liệu cũ, nhiều khóa chiếm bộ nhớ, chia sẻ sai ngữ cảnh |

Cùng một ứng dụng có thể dùng cả ba:

```mermaid
flowchart LR
    WS["WebSocket / luồng sự kiện"] --> B["bufferTime: lô có giới hạn"]
    B --> H["scan: giữ 50 event cuối"]
    H --> S["toSignal: recentEvents"]
    S --> UI["Angular template"]

    API["HttpClient GET"] --> R["shareReplay: 1 response"]
    R --> C["Cache theo khóa, TTL, tối đa 20 mục"]
    C --> P["Nhiều consumer"]
```

Sơ đồ này mô tả hai nhánh ví dụ độc lập: nhánh event chạy liên tục và nhánh HTTP trả kết quả theo truy vấn. Không nên áp dụng cùng một chính sách lưu trữ cho cả hai.

## 2. Bắt đầu từ nhu cầu và ngân sách bộ nhớ

Trước khi chọn toán tử, hãy xác nhận nhu cầu thực tế:

- **Giá trị mới nhất:** Một đồng hồ, nhiệt độ hiện tại hoặc trạng thái kết nối thường cần đúng **một** giá trị gần nhất.
- **Lịch sử ngắn:** Panel thông báo có thể chỉ cần **50 sự kiện** mới nhất trong **30 giây**.
- **Gom lô:** Biểu đồ có thể cập nhật mỗi **250 ms** thay vì render theo từng sample.
- **Dữ liệu HTTP:** Danh sách phân trang có thể cần cache **tối đa 20 khóa**, mỗi khóa trong **30 giây**, làm mới sau thao tác sửa dữ liệu.
- **Lịch sử bắt buộc đầy đủ:** Audit, giao dịch hoặc ghi nhận telemetry không được xóa tùy ý. Dữ liệu này cần cơ chế lưu trữ bền vững ở server/database hoặc pipeline xử lý riêng; bộ nhớ của component không phải kho lịch sử đáng tin cậy.

Ước lượng sơ bộ:

```text
Dung lượng payload xấp xỉ
  = tốc độ event (event/giây)
  × số giây giữ lại
  × dung lượng trung bình mỗi event (byte)

Ví dụ: 200 event/giây × 300 giây × 300 byte/event
      = 18.000.000 byte ≈ 18 MB payload (≈ 17,2 MiB)
```

Đây mới là payload, **không** gồm overhead của object JavaScript, mảng, chuỗi, closure, Subscription và view. Kết quả heap thực có thể lớn hơn đáng kể. Với cùng tốc độ, giữ một giờ đã khoảng **216 MB payload**. Nếu UI chỉ cần 50 event gần nhất, lưu toàn bộ một giờ không có ý nghĩa.

Đừng chỉ đặt giới hạn theo thời gian. Một luồng có thể bùng phát hàng nghìn event trong một giây. Một giới hạn tốt thường phối hợp:

- `maxItems` — số phần tử tối đa.
- `maxAge` hoặc `windowTime` — tuổi dữ liệu tối đa khi cần.
- `maxEntries` / số khóa — số mục cache được giữ.
- `maxPayload` / phân trang — kích thước từng response.
- `lifecycle` — khi nào subscription, service và cache được giải phóng.

Các giới hạn mang tính **hợp đồng ứng dụng**: ví dụ 50 event trong panel, không phải con số mặc định phù hợp với mọi sản phẩm.

## 3. Buffer: gom sự kiện thành lô có kiểm soát

`bufferCount(n)` gom một số event thành array; `bufferTime(ms)` gom các event trong khoảng thời gian. Chúng phục vụ **đơn vị xử lý tiếp theo** chứ không tự tạo cache để consumer đến sau đọc dữ liệu cũ.

```ts
import { bufferCount, bufferTime, Subject } from 'rxjs';

const events$ = new Subject<number>();

events$.pipe(bufferCount(3)).subscribe(batch => {
  console.log('Theo so luong', batch);
});

events$.next(1);
events$.next(2);
events$.next(3); // Phat [1, 2, 3] cho subscriber
```

Nếu luồng không bao giờ đạt đủ ba phần tử, lô có thể tiếp tục chờ cho tới khi nguồn complete; việc hiển thị "cập nhật theo thời gian thực" có thể bị trễ nếu chọn `bufferCount` không phù hợp.

### Buffer theo thời gian có giới hạn số phần tử

`bufferTime(250)` gom trong 250 ms, nhưng nếu tần suất event tăng đột biến, mỗi batch có thể rất lớn. Trong RxJS 7, tham số thứ ba `maxBufferSize` giúp đóng batch sớm khi đã đủ số phần tử:

```ts
import { bufferTime, filter, Subject } from 'rxjs';

interface FeedEvent {
  seq: number;
  message: string;
  timestamp: number;
}

const incoming$ = new Subject<FeedEvent>();

const batches$ = incoming$.pipe(
  bufferTime(250, undefined, 100),
  filter(batch => batch.length > 0),
);

// Trong moi batch: toi da 100 event, hoac dong khi het 250 ms.
const subscription = batches$.subscribe(batch => {
  console.log('Xu ly batch:', batch.length);
});

// Khi ket thuc pham vi su dung:
subscription.unsubscribe();
```

Cách này có thể giảm số lần cập nhật UI và hạn chế kích thước **mỗi batch**. Tuy nhiên, nếu downstream xử lý chậm hơn tốc độ producer, việc gom lô **không tạo backpressure** tự động; event vẫn có thể tích tụ ở hàng đợi hoặc các phần khác của hệ thống.

### Không cần mọi event? Dùng sample/audit thay vì giữ toàn bộ

Với giá trị như phần trăm tiến độ hoặc số đo nhiệt độ chỉ cần hiển thị mới nhất:

```ts
import { auditTime, distinctUntilChanged } from 'rxjs';

const displayedTemperature$ = temperature$.pipe(
  auditTime(100),          // Lay gia tri moi nhat trong khoang 100 ms
  distinctUntilChanged(), // Bo gia tri lien tiep bang nhau
);
```

Ví dụ giả định `temperature$` là `Observable<number>` đã được service cung cấp. `auditTime` có thể bỏ qua giá trị trung gian; **không dùng để xử lý giao dịch, audit hay sự kiện phải lưu đủ**. Khi mọi event đều quan trọng, hãy xử lý đủ ở tầng lưu trữ, còn UI dùng dữ liệu đã tổng hợp hoặc chỉ đọc một cửa sổ ngắn.

## 4. Tạo lịch sử ngắn cho Signal mà không tăng vô hạn

Một panel chẩn đoán Angular chỉ hiển thị **50 event mới nhất**. Thay vì giữ toàn bộ `scan((all, item) => [...all, item], [])`, hãy cắt lịch sử ở mọi lần cập nhật.

Ví dụ thuần RxJS, dùng lại `FeedEvent` và `incoming$` của phần trước:

```ts
import { bufferTime, filter, scan } from 'rxjs';

const MAX_HISTORY = 50;

const recentEvents$ = incoming$.pipe(
  bufferTime(250, undefined, 100),
  filter(batch => batch.length > 0),
  scan(
    (history, batch) =>
      [...history, ...batch].slice(-MAX_HISTORY),
    [] as FeedEvent[],
  ),
);
```

Mỗi emission từ `recentEvents$` là một array **tối đa 50** phần tử. Dùng toán tử `scan` ở đây phục vụ state hiện tại, khác `ReplaySubject` vốn giữ lịch sử các **emission**. Nếu `recentEvents$` được multicast với replay một array, cần giới hạn cả số array snapshot được lưu lại: 10 snapshot × 50 event có thể giữ nhiều tham chiếu hơn một snapshot.

Đưa pipeline này vào một service chung để các component không tự tạo buffer và lịch sử độc lập:

```ts
import { Injectable } from '@angular/core';
import { Subject, bufferTime, filter, scan, shareReplay } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class FeedService {
  private readonly incoming = new Subject<FeedEvent>();

  readonly recentEvents$ = this.incoming.pipe(
    bufferTime(250, undefined, 100),
    filter(batch => batch.length > 0),
    scan(
      (history, batch) => [...history, ...batch].slice(-50),
      [] as FeedEvent[],
    ),
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  receive(event: FeedEvent): void {
    this.incoming.next(event);
  }
}
```

`FeedEvent` là interface được khai báo ở phần 3. Mã bên ngoài (ví dụ adapter WebSocket) gọi `receive` khi có event mới. Service chỉ thu thập lịch sử **trong thời gian có consumer**; khi không còn subscriber, `refCount` ngắt pipeline và lịch sử trong `scan` có thể được tạo lại ở lần subscribe sau. Đây là chính sách phù hợp với một panel quan sát tạm thời, còn màn hình cần lịch sử trước khi mở phải truy vấn nguồn lưu trữ hoặc duy trì state ở phạm vi khác.

Khi đưa vào Angular Signals:

```ts
import { Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-recent-events',
  standalone: true,
  template: `
    <p>Đang hiển thị {{ count() }} sự kiện gần nhất</p>
    @for (event of recent(); track event.seq) {
      <p>{{ event.message }}</p>
    }
  `,
})
export class RecentEventsComponent {
  // FeedService cung cap recentEvents$ da gioi han 50 phan tu.
  private readonly feed = inject(FeedService);

  readonly recent = toSignal(this.feed.recentEvents$, {
    initialValue: [] as FeedEvent[],
  });

  readonly count = computed(() => this.recent().length);
}
```

`toSignal` subscribe một lần khi được tạo trong injection context và mặc định dọn subscription cùng vòng đời của context. Component chỉ đọc Signal trong template/computed: đọc lại không tạo HTTP hay ReplaySubject mới. Nếu nhiều component cần chia sẻ một luồng xử lý, đặt `recentEvents$` (và cơ chế multicast phù hợp) trong một service có phạm vi chung, không tạo lại toàn bộ pipeline cho từng component.

**Một biến thể không sử dụng `bufferTime`:** Với tốc độ thấp, state có thể cập nhật trực tiếp:

```ts
import { signal } from '@angular/core';

const recent = signal<FeedEvent[]>([]);
function append(event: FeedEvent): void {
  recent.update(previous => [...previous.slice(-49), event]);
}
```

Với tốc độ cao, hàm này tạo một array mới **mỗi event**, có thể phát sinh quá nhiều render. Cân nhắc gom lô rồi cập nhật Signal một lần mỗi batch.

## 5. Replay: consumer đến sau cần thấy bao nhiêu lịch sử?

`ReplaySubject` lưu một số emission gần nhất để đưa lại cho subscriber mới. Nếu tạo `new ReplaySubject<T>()` không chỉ rõ giới hạn, buffer size và time window có thể là vô hạn: đây là rủi ro lớn với luồng không kết thúc.

```ts
import { ReplaySubject } from 'rxjs';

// Rui ro: stream dai han va subject ton tai lau
const unbounded = new ReplaySubject<number>();

// Co gioi han ro rang: toi da 50 gia tri, cua so 30 giay
const bounded = new ReplaySubject<number>(50, 30_000);
```

`windowTime` dựa trên thời điểm emission; dữ liệu quá tuổi sẽ không được replay cho subscriber đến sau. `bufferSize` giới hạn số event giữ lại, rất cần ngay cả khi đã có `windowTime` để phòng các đợt tăng đột biến. Việc loại bỏ phần tử hết hạn thường diễn ra trong lúc `next`/subscribe, không nên xem `windowTime` là một tiến trình dọn dẹp chính xác từng mili giây chạy nền.

**Lưu ý:** Bản thân `ReplaySubject` là nguồn hot. Nó không tự subscribe HTTP thay cho bạn; muốn các consumer chia sẻ HTTP phải có Observable multicast phù hợp.

### So sánh `Subject`, `BehaviorSubject` và `ReplaySubject`

| Loại | Khi subscriber mới đăng ký | Bộ nhớ về emission cũ |
| --- | --- | --- |
| `Subject<T>` | Chỉ nhận emission sau khi subscribe | Không lưu lịch sử để replay |
| `BehaviorSubject<T>` | Nhận giá trị hiện tại (cần giá trị khởi tạo) | Một giá trị hiện tại |
| `ReplaySubject<T>(1)` | Nhận tối đa một emission gần nhất (nếu đã có) | Tối đa một |
| `ReplaySubject<T>(50, 30_000)` | Nhận tối đa 50 emission còn trong cửa sổ thời gian | Tối đa 50, có điều kiện thời gian |
| `ReplaySubject<T>()` | Có thể nhận toàn bộ emission đã lưu | Không có giới hạn hữu hạn mặc định |

`BehaviorSubject` và `ReplaySubject` không tự bảo đảm tính bất biến của object được lưu. Nếu emission chứa một array/object rồi bị mutate tại chỗ, consumer đến sau có thể thấy dữ liệu đã bị sửa ngoài ý muốn. Hãy phát bản sao bất biến phù hợp khi trạng thái có thể thay đổi.

### Chọn số replay theo trải nghiệm

- **Trạng thái kết nối:** `bufferSize: 1`; consumer chỉ cần online/offline gần nhất.
- **Danh sách thông báo rút gọn:** có thể replay 20–50 sự kiện nếu cần lịch sử ban đầu.
- **Biểu đồ 5 phút:** tránh replay từng điểm vĩnh viễn; lưu cửa sổ thời gian có độ phân giải phù hợp, có thể tổng hợp trên server.
- **Event audit:** giữ bền vững ở backend; truy vấn phân trang theo thời điểm. ReplaySubject trong trình duyệt không phải hệ thống lưu trữ audit.

Không nhầm số replay emission với số phần tử dữ liệu: `shareReplay(1)` trên stream phát **một array chứa 10.000 item** vẫn có thể giữ nguyên 10.000 item trong cache.

## 6. `shareReplay`: vừa chia sẻ subscription vừa replay kết quả

`shareReplay` thường dùng để nhiều consumer cùng nhận kết quả từ một nguồn, nhất là HTTP cold. Ví dụ:

```ts
import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { shareReplay } from 'rxjs';

interface Product {
  id: number;
  title: string;
}

@Injectable({ providedIn: 'root' })
export class ProductDataService {
  private readonly http = inject(HttpClient);

  // Chi tao mot Observable instance trong service instance.
  readonly products$ = this.http.get<Product[]>('/api/products').pipe(
    shareReplay({
      bufferSize: 1,
      refCount: true,
    }),
  );
}
```

Trong một service instance, các consumer cùng subscribe vào `products$` khi request còn chạy có thể dùng chung **một** lần HTTP. Consumer đến sau có thể nhận lại response đã được replay.

Điều kiện quan trọng: **chính cùng một Observable instance** phải được sử dụng. Nếu mỗi lần gọi hàm đều tạo `http.get(...).pipe(shareReplay(...))` mới, mỗi caller có một cache riêng và vẫn có thể có HTTP trùng.

### `refCount` ảnh hưởng vòng đời nguồn

Với nguồn dài hạn như WebSocket/interval:

```ts
const sharedLive$ = liveEvents$.pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

`refCount: true` giúp ngắt subscription nguồn khi không còn consumer, nếu nguồn đang hoạt động. Với `refCount: false`, subscription phía nguồn có thể tiếp tục sống sau khi mọi consumer đã unsubscribe. Nếu nguồn là stream vô hạn, nó có thể giữ CPU/network/tài nguyên mà không ai còn dùng.

Tuy vậy, **`refCount: true` không có nghĩa mọi cache sẽ tự biến mất khi không còn subscriber**. Với một HTTP stream đã complete, `shareReplay` thường vẫn giữ response để phát lại miễn là Observable/cache instance còn được tham chiếu. Không suy ra cache TTL chỉ từ `refCount`.

Nếu yêu cầu của sản phẩm là "không có consumer thì ngắt WebSocket" và "consumer mới sau khi quay lại phải thiết lập lại kết nối", cần test chính vòng đời thực tế.

### Cảnh báo: `windowTime` không phải HTTP cache TTL

Đoạn sau có vẻ như "cache HTTP tối đa 30 giây":

```ts
const products$ = http.get<Product[]>('/api/products').pipe(
  shareReplay({
    bufferSize: 1,
    windowTime: 30_000,
    refCount: true,
  }),
);
```

Nhưng `windowTime` chỉ giới hạn **tuổi emission được replay**. Nó **không chủ động gọi lại HTTP** khi hết 30 giây. Nếu nguồn HTTP đã complete và buffer replay hết hạn, subscriber mới có thể chỉ thấy `complete` mà không nhận response mới. Đây là bẫy quan trọng khi dùng `shareReplay` làm cache HTTP có TTL.

Muốn cache HTTP hết hạn thì **đặt thời gian hiệu lực ở lớp quản lý cache**, thay Observable cache khi hết hạn, hoặc dùng trigger refresh làm nguồn phát request mới.

## 7. Cache HTTP: giới hạn khóa, thời gian và phạm vi

Một trang sản phẩm có bộ lọc `category` và `page`. Người dùng đổi qua lại giữa vài trang; muốn tránh tải lại trong thời gian ngắn, nhưng không giữ hàng nghìn query khác nhau mãi.

Thiết kế cache minh họa:

- Mỗi entry ứng với một khóa `[category, page, pageSize]`.
- Tối đa **20 khóa** trong một service instance.
- Mỗi entry có TTL **30 giây tính từ lúc tạo entry**.
- Nhiều consumer gọi cùng khóa trước TTL nhận **cùng Observable**.
- Khi cache đầy, loại bỏ khóa ít được sử dụng gần đây nhất (LRU đơn giản bằng thứ tự trong `Map`).
- Khi thay đổi dữ liệu, gọi `invalidate` cho khóa bị ảnh hưởng hoặc `clear` để xóa toàn bộ.
- Lưu tối đa **một response gần nhất cho mỗi khóa**, không giữ toàn bộ các lần refresh.

```ts
import { HttpClient, HttpParams } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable, shareReplay } from 'rxjs';

interface Product {
  id: number;
  title: string;
}

interface CacheEntry<T> {
  expiresAt: number;
  value$: Observable<T>;
}

@Injectable({ providedIn: 'root' })
export class ProductPageCache {
  private readonly http = inject(HttpClient);
  private readonly entries =
    new Map<string, CacheEntry<Product[]>>();

  private readonly ttlMs = 30_000;
  private readonly maxEntries = 20;
  private readonly pageSize = 50;

  getPage(category: string, page: number): Observable<Product[]> {
    const key = this.keyFor(category, page);
    const now = Date.now();
    const cached = this.entries.get(key);

    if (cached && now < cached.expiresAt) {
      // Dua key len cuoi Map: vua su dung gan day.
      this.entries.delete(key);
      this.entries.set(key, cached);
      return cached.value$;
    }

    // Entry het han hoac chua ton tai.
    this.entries.delete(key);

    const params = new HttpParams()
      .set('category', category)
      .set('page', page)
      .set('pageSize', this.pageSize);

    const value$ = this.http.get<Product[]>(
      '/api/products',
      { params },
    ).pipe(
      shareReplay({ bufferSize: 1, refCount: true }),
    );

    this.entries.set(key, {
      expiresAt: now + this.ttlMs,
      value$,
    });

    if (this.entries.size > this.maxEntries) {
      const oldest = this.entries.keys().next().value;
      if (oldest !== undefined) {
        this.entries.delete(oldest);
      }
    }

    return value$;
  }

  invalidate(category: string, page: number): void {
    this.entries.delete(this.keyFor(category, page));
  }

  clear(): void {
    this.entries.clear();
  }

  private keyFor(category: string, page: number): string {
    return JSON.stringify([category, page, this.pageSize]);
  }
}
```

**Điều đã bảo đảm trong ví dụ:**

1. Trong vòng 30 giây kể từ khi tạo entry, cùng một bộ tham số có thể tái sử dụng Observable. Nếu hai subscription cùng đến khi HTTP chưa hoàn tất, `shareReplay` chia sẻ request đang chạy.
2. Nếu HTTP đã complete, consumer mới trong TTL thường nhận response được replay.
3. Sau TTL, lần **gọi `getPage` tiếp theo** tạo Observable mới. Không có bộ hẹn giờ tự refresh một subscription đang mở.
4. Khi quá 20 khóa, chỉ 20 entry gần đây nhất còn trong Map. Loại bỏ entry khỏi Map **không tự hủy** subscription của consumer đã giữ Observable cũ.

**Giới hạn chưa tự bảo đảm:** Map tối đa 20 entry không có nghĩa heap bị giới hạn cứng theo byte. Mỗi response có thể rất lớn nếu server bỏ qua `pageSize`, và các component vẫn có thể giữ tham chiếu tới response/Observable đã evict. Cần giới hạn payload ở API, phân trang/virtual scroll, và kiểm tra bằng profiling khi dữ liệu lớn.

### Phân biệt TTL, invalidation và refresh

- **TTL:** lần đọc cache sau hạn lấy nguồn mới. Tính từ lúc tạo entry trong ví dụ; nếu HTTP chậm, một phần TTL đã trôi qua trước khi có response.
- **Invalidation:** sau khi sửa/xóa/tạo sản phẩm, xóa những khóa không còn hợp lệ; lần `getPage` sau tải mới.
- **Refresh chủ động:** UI cần hiển thị dữ liệu mới **ngay khi bấm Làm mới**. Chỉ xóa Map chưa cập nhật Signal đã subscribe Observable cũ; phải kích hoạt một **lần subscribe mới** vào nguồn mới hoặc xây pipeline `refresh$.pipe(switchMap(...))`.
- **Logout/đổi tài khoản hoặc tenant:** cần phân tách cache theo ngữ cảnh người dùng và hủy/đổi luồng đang theo dõi. `clear()` chỉ xóa index trong Map, **không tự hủy các request đang được consumer giữ**. Không để response của phiên cũ hiển thị ở phiên mới.

Nếu cần **TTL bắt đầu sau khi nhận response**, cache cả trạng thái loading/success/error và ghi thời điểm hoàn thành; ví dụ trên cố ý chọn TTL từ lúc khởi tạo để cấu trúc dễ quan sát.

### Khi chỉ muốn gộp request đang chạy, không giữ kết quả lâu

Đối với dữ liệu thay đổi nhanh, có thể chỉ quản lý map request **đang chạy** và xóa khóa sau khi hoàn tất/hủy. Khi đó consumer đồng thời được dùng chung HTTP, còn consumer tới sau bắt đầu HTTP mới.

Một triển khai có thể lưu Observable được `shareReplay(1)` vào `inFlight`, rồi đặt `finalize(() => inFlight.delete(key))` **trước** `shareReplay` để chỉ chạy khi subscription upstream kết thúc. Cần so sánh chính xác instance hiện tại khi xóa, đề phòng kết quả cũ xóa nhầm request mới. Đây là chính sách khác với cache response 30 giây; chọn theo yêu cầu độ tươi dữ liệu.

## 8. Áp dụng cho Signals và NgRx

**Signals** nắm giữ trạng thái hiện tại; `computed` tính lại dựa vào dependency. Signal chứa một array lớn vẫn giữ toàn bộ array đó dù `computed` chỉ đọc `array.length`. Muốn giới hạn dữ liệu, hãy cắt ngay tại nơi cập nhật:

```ts
import { signal } from '@angular/core';

interface Notification {
  id: string;
  text: string;
}

const MAX_NOTIFICATIONS = 30;
const notifications = signal<Notification[]>([]);

function addNotification(next: Notification): void {
  notifications.update(current =>
    [...current, next].slice(-MAX_NOTIFICATIONS),
  );
}
```

Khi truyền data từ RxJS sang Signal bằng `toSignal`, nên tạo conversion **một lần** cho nguồn dùng chung; nhiều conversion độc lập từ một HTTP cold có thể sinh nhiều subscription và request. Nếu dữ liệu từ stream vô hạn, cần phối hợp vòng đời subscription, batch/sampling và giới hạn state.

Với **NgRx**, các selector chỉ đọc state; đọc thêm selector không tự tăng kích thước cache. Nhưng nếu reducer tích lũy event vô hạn kiểu `[...state.events, action.event]`, store vẫn lớn dần. Reducer có thể giới hạn:

```ts
import { createReducer, on } from '@ngrx/store';

interface LogState {
  recent: FeedEvent[];
}

const initialState: LogState = { recent: [] };

export const logReducer = createReducer(
  initialState,
  on(LogActions.received, (state, { event }) => ({
    ...state,
    recent: [...state.recent, event].slice(-50),
  })),
);
```

Đoạn reducer giả định `LogActions.received` đã được định nghĩa là action có payload `{ event: FeedEvent }`. Khi cần lịch sử đầy đủ, lưu ở server và phân trang; reducer chỉ giữ cửa sổ dữ liệu phục vụ màn hình.

Nếu NgRx effect tải các trang HTTP, quyết định cache còn liên quan tới trạng thái `loading/loaded/error`, khóa truy vấn và action refresh. `exhaustMap`, `switchMap`, `concatMap` và `mergeMap` quyết định cạnh tranh/hủy request, **không** tự giới hạn dữ liệu đã được lưu trong store.

## 9. Chẩn đoán memory, subscription và dữ liệu cũ

Đặt ba nhóm giả thuyết riêng khi phân tích:

| Dấu hiệu | Nguyên nhân có thể | Điểm kiểm tra |
| --- | --- | --- |
| Heap tăng đều khi luồng chạy lâu | `ReplaySubject()` không giới hạn, `scan` tích lũy vô hạn, array trong Signal/store tăng | Snapshot heap, xem retained arrays/subjects và độ dài state |
| Không còn view nhưng stream vẫn chạy | `shareReplay` với `refCount: false` trên nguồn vô hạn, subscription thủ công chưa hủy | Subscription lifecycle, log `finalize` ở upstream |
| Người dùng quay lại màn hình thấy giá trị cũ | HTTP response được replay từ cache hoàn tất | TTL, invalidation, lần phát HTTP mới |
| Qua `windowTime` rồi subscriber không nhận gì | HTTP đã complete, buffer replay hết hạn | Không dùng `windowTime` thay TTL |
| Tìm kiếm nhiều bộ lọc khiến heap tăng | Cache Map không giới hạn khóa hoặc response | Đếm `entries.size`, maxEntries, pageSize |
| Hai widget vẫn gửi hai HTTP | Mỗi widget tạo Observable/`shareReplay` riêng | Đếm subscription tới `HttpClient` |
| Hủy component nhưng backend vẫn xử lý request | Request đã được gửi trước khi client hủy | Phân biệt cancellation ở client với server processing |

**Cách đo thực tế:**

1. Mở DevTools **Memory** và ghi heap snapshot trước/sau một đợt tương tác lặp; so sánh khi quay về cùng trạng thái (sau GC nếu có thể).
2. Dùng **Performance** để xem scripting/render, nhất là khi mỗi event tạo array mới hoặc cập nhật view lớn.
3. Đếm số consumer/subscription tại nơi tạo nguồn bằng `defer` hoặc log khi subscribe/unsubscribe; tránh log mỗi `tap` phía sau `shareReplay` rồi tưởng là có thêm HTTP.
4. Với HTTP, dùng Network xem method, query, status, initiator; phân biệt retry/cancel/refresh có chủ đích với trùng vô ý.
5. Với cache, instrument các chỉ số `hit`, `miss`, `eviction`, `entries.size` và độ tuổi response. Không log dữ liệu nhạy cảm hay toàn bộ payload.
6. Tái hiện bằng test với dữ liệu/số consumer cố định để bảo vệ mức giới hạn trước khi tối ưu sâu hơn.

Một lưu ý về đo lường: heap JavaScript không nhất thiết giảm ngay sau khi xóa entry do cơ chế garbage collector. Việc một object còn được consumer giữ cũng làm nó chưa thể thu hồi; vì vậy hãy đọc **retainer/reference path**, không chỉ nhìn con số heap tức thời.

## 10. Kiểm thử giới hạn replay bằng RxJS

Kiểm thử đầu tiên xác nhận `ReplaySubject` không phát lại vượt quá số lượng cho subscriber đến sau.

```ts
// replay-limits.spec.ts
import { ReplaySubject } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('Replay limits', () => {
  it('chi replay 2 emission moi nhat', () => {
    const subject = new ReplaySubject<number>(2);

    subject.next(1);
    subject.next(2);
    subject.next(3);

    const seen: number[] = [];
    subject.subscribe(value => seen.push(value));

    expect(seen).toEqual([2, 3]);
  });

  it('khong replay emission qua cua so thoi gian', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });
    const subject = new ReplaySubject<number>(5, 100, scheduler);
    const seen: number[] = [];

    scheduler.schedule(() => subject.next(1), 0);
    scheduler.schedule(() => subject.next(2), 50);
    scheduler.schedule(() => subject.next(3), 160);
    scheduler.schedule(() => {
      subject.subscribe(value => seen.push(value));
    }, 170);

    scheduler.flush();

    // O moc 170: event 1 (0) va 2 (50) qua 100 don vi.
    expect(seen).toEqual([3]);
  });
});
```

Trong test scheduler, các mốc `0, 50, 160, 170` dùng cùng đơn vị thời gian ảo của scheduler. Phép kiểm tra đảm bảo consumer đến sau chỉ nhận dữ liệu trong giới hạn. Nó không đủ để kết luận mọi chi phí bộ nhớ của app đã được chặn: cần thêm test giới hạn array/snapshot và quan sát heap khi stream chạy thật.

## 11. Kiểm thử cache HTTP: chia sẻ, TTL và tải lại

Với `ProductPageCache` ở phần 7, dùng Angular `HttpTestingController` để chứng minh hai consumer cùng khóa tạo đúng một request và lần gọi sau TTL tạo request mới.

```ts
// product-page-cache.spec.ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

describe('ProductPageCache', () => {
  let cache: ProductPageCache;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    jasmine.clock().install();
    jasmine.clock().mockDate(new Date('2026-01-01T00:00:00Z'));

    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        ProductPageCache,
      ],
    });

    cache = TestBed.inject(ProductPageCache);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
    jasmine.clock().uninstall();
  });

  it('dung chung request va replay trong TTL, tai lai sau TTL', () => {
    const first = jasmine.createSpy('first');
    const second = jasmine.createSpy('second');

    cache.getPage('angular', 1).subscribe(first);
    cache.getPage('angular', 1).subscribe(second);

    const req1 = httpMock.expectOne(req =>
      req.url === '/api/products' &&
      req.params.get('category') === 'angular' &&
      req.params.get('page') === '1',
    );
    expect(req1.request.method).toBe('GET');

    req1.flush([{ id: 1, title: 'Signals' }]);

    expect(first).toHaveBeenCalledTimes(1);
    expect(second).toHaveBeenCalledTimes(1);

    // Subscriber den sau HTTP complete nhung chua het TTL.
    const late = jasmine.createSpy('late');
    cache.getPage('angular', 1).subscribe(late);

    expect(late).toHaveBeenCalledTimes(1);
    httpMock.expectNone(req =>
      req.url === '/api/products' &&
      req.params.get('category') === 'angular' &&
      req.params.get('page') === '1',
    );

    // TTL tinh tu luc entry duoc tao.
    jasmine.clock().tick(30_001);

    const afterExpiry = jasmine.createSpy('afterExpiry');
    cache.getPage('angular', 1).subscribe(afterExpiry);

    const req2 = httpMock.expectOne(req =>
      req.url === '/api/products' &&
      req.params.get('category') === 'angular' &&
      req.params.get('page') === '1',
    );

    req2.flush([{ id: 2, title: 'RxJS' }]);

    expect(afterExpiry).toHaveBeenCalledWith([
      { id: 2, title: 'RxJS' },
    ]);
  });

  it('invalidation cho phep request moi truoc TTL', () => {
    cache.getPage('angular', 1).subscribe();
    const original = httpMock.expectOne(req =>
      req.url === '/api/products' &&
      req.params.get('category') === 'angular' &&
      req.params.get('page') === '1',
    );
    original.flush([{ id: 1, title: 'Old' }]);

    cache.invalidate('angular', 1);

    cache.getPage('angular', 1).subscribe();
    const refreshed = httpMock.expectOne(req =>
      req.url === '/api/products' &&
      req.params.get('category') === 'angular' &&
      req.params.get('page') === '1',
    );
    refreshed.flush([{ id: 1, title: 'Updated' }]);
  });
});
```

Trong một số môi trường, so khớp URL nguyên chuỗi có thể phụ thuộc thứ tự query param; tiêu chí theo `req.url` và `req.params.get(...)` rõ ràng và ít giòn hơn. Nếu dự án thêm interceptor, nên match các trường có ý nghĩa nghiệp vụ và xác minh số request phát sinh thay vì phụ thuộc một URL được format tình cờ.

Các test cần bổ sung ở hệ thống thực:

- Đọc hơn 20 khóa: khóa bị evict sẽ tạo request mới ở lần gọi sau.
- Gọi một khóa hai lần trước TTL: không tạo HTTP thứ hai.
- Sau mutation sản phẩm: invalidation dẫn đến response mới.
- Thay user/tenant: không tái sử dụng cache của phiên cũ; subscription cũ được xử lý phù hợp.
- Hủy hết consumer khi HTTP còn đang chờ: với `refCount: true`, request có thể bị canceled và lần subscribe kế tiếp sẽ thực hiện request mới.
- Request lỗi: cách hiển thị lỗi, retry và trạng thái cache được kiểm tra rõ, tránh tự động coi lỗi là dữ liệu rỗng hợp lệ.

## 12. Bài tập tình huống

Ứng dụng dashboard có ba khu vực:

1. **Header:** chỉ hiển thị trạng thái kết nối mới nhất.
2. **Panel log:** chỉ hiển thị **50 log mới nhất**; tốc độ khoảng **200 event/giây**, mỗi event có payload trung bình **300 byte**.
3. **Danh sách sản phẩm:** dùng HTTP theo cặp khóa `(category, page)`; nhiều widget đọc chung kết quả, dữ liệu thay đổi không thường xuyên. Mục tiêu giữ tối đa **20 trang**, TTL **30 giây**.

Hãy chọn cách lưu dữ liệu và viết các assertion tối thiểu. Trả lời thêm:

- Nếu dùng `new ReplaySubject<FeedEvent>()` cho log và dashboard mở trong 5 phút, payload lý thuyết có thể tích lũy bao nhiêu?
- Nếu dùng `shareReplay({ bufferSize: 1, windowTime: 30_000 })` cho HTTP một lần rồi complete, sau phút đầu subscriber mới có chắc tạo HTTP mới không?
- Nếu user bấm "Sửa sản phẩm", phải thao tác gì để các widget không tiếp tục dùng cache cũ?
- Tại sao 20 entry cache vẫn chưa phải giới hạn bộ nhớ tuyệt đối?

### Đáp án tự đối chiếu

**Header:** `BehaviorSubject<ConnectionStatus>` nếu cần một giá trị khởi tạo, hoặc `ReplaySubject<ConnectionStatus>(1)` nếu chỉ phát sau lần kết nối đầu tiên. Trong component, có thể cung cấp một Signal trạng thái hiện tại. Không cần giữ mọi thay đổi kết nối.

**Panel log:** Dùng `bufferTime(250, undefined, 100)` để tạo batch nhỏ, sau đó `scan` giữ 50 log gần nhất; hoặc `ReplaySubject<FeedEvent>(50, windowMs)` khi từng consumer mới thực sự cần nhận lại từng event. Nếu cả panel chỉ cần trạng thái danh sách, giữ một array tối đa 50 là trực tiếp hơn.

Với 5 phút: `200 × 300 × 300 = 18.000.000 byte`, khoảng **18 MB payload**, chưa tính overhead. Giữ 50 log cỡ **15.000 byte payload**, chênh lệch rất lớn; batch tạm thời và object JS vẫn cần tính thêm.

**Danh sách sản phẩm:** Một Observable HTTP chia sẻ trên mỗi khóa cùng chính sách TTL 30 giây, tối đa 20 entry; nếu sửa dữ liệu, **invalidate các khóa ảnh hưởng** và kích hoạt refresh/re-subscribe tại các consumer đang hiển thị. `windowTime` của replay **không tự tạo HTTP mới** sau khi nguồn đã complete.

20 entry chỉ giới hạn **số entry trong Map**; mỗi response có thể lớn, mỗi component có thể giữ tham chiếu riêng, và request cũ có thể còn đang chạy. Cần kiểm soát cả payload, lifecycle và khóa ngữ cảnh.

## 13. Checklist lựa chọn trước khi triển khai

- [ ] Đã xác định consumer cần giá trị mới nhất, một số event gần nhất, toàn bộ lịch sử hay dữ liệu theo khóa.
- [ ] Batch có giới hạn **thời gian và số phần tử** khi stream có thể bùng phát.
- [ ] Stream liên tục không dùng `ReplaySubject()` hoặc `shareReplay()` không giới hạn khi không có lý do rõ ràng.
- [ ] `bufferSize` được chọn theo số emission; payload trong **mỗi emission** cũng đã được giới hạn.
- [ ] Luồng dài hạn có cơ chế unsubscribe/`refCount` phù hợp với vòng đời consumer.
- [ ] Cache HTTP có giới hạn **số khóa, TTL, ngữ cảnh, payload**, chiến lược eviction và làm mới.
- [ ] Không xem `shareReplay.windowTime` là cơ chế HTTP TTL tự động.
- [ ] Không tái sử dụng dữ liệu sau khi đổi user, tenant hoặc quyền truy cập; quản lý request còn đang chạy.
- [ ] Unit test khóa được số replay, số HTTP, TTL/invalidation và tình huống consumer đến sau.
- [ ] Đã quan sát heap/Network trong kịch bản sử dụng kéo dài; kết quả đo phản ánh phạm vi cần tối ưu.

## Kết luận

Giới hạn bộ nhớ trong Angular Reactive Programming phải xuất phát từ **dữ liệu mà người dùng thực sự cần**. `bufferTime` và `bufferCount` giúp gom lô; `ReplaySubject` và `shareReplay` quyết định lịch sử được phát lại và chia sẻ subscription; cache theo khóa quản lý thời gian sống của dữ liệu HTTP. Mỗi cơ chế cần giới hạn riêng về số lượng, thời gian, phạm vi và cách hủy. Cách kiểm chứng tốt nhất là kết hợp test RxJS/`HttpTestingController` với số liệu Network và heap, đồng thời bảo đảm không đánh đổi tính đúng đắn của dữ liệu để giảm số request.

**Tài liệu tham khảo:**

- [Angular — Signals](https://angular.dev/guide/signals)
- [Angular — RxJS interop with Signals](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — Testing HTTP requests](https://angular.dev/guide/http/testing)
- [RxJS — ReplaySubject](https://rxjs.dev/api/index/class/ReplaySubject)
- [RxJS — shareReplay](https://rxjs.dev/api/operators/shareReplay)
- [RxJS — bufferTime](https://rxjs.dev/api/operators/bufferTime)
- [NgRx — Store](https://ngrx.io/guide/store)

