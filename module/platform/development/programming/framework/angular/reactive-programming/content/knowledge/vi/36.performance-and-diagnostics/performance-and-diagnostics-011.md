# Thu thập kịch bản tái hiện cho race condition khó quan sát

Một lỗi giao diện Angular thường được mô tả bằng câu: “Thỉnh thoảng bấm tìm kiếm hai lần thì kết quả nhảy về cái cũ”. Nhưng “thỉnh thoảng” không phải một điều kiện kiểm thử. Để sửa được lỗi, ta cần biết **những sự kiện nào đã xảy ra, thứ tự nào cho phép lỗi xuất hiện, giá trị nào thuộc request/phiên nào, và điều gì lẽ ra phải xảy ra**.

Đây là chủ đề **Hiệu năng và chẩn đoán** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp đồng bộ/bất đồng bộ, kiểm soát subscription, hủy yêu cầu cũ và kiểm thử chuyển trạng thái. Bài tập trung vào quy trình **thu thập, tối giản và tự động hóa một kịch bản tái hiện race condition**, không chỉ hướng dẫn thêm `console.log` hoặc tăng `debounceTime` cho hết thấy lỗi.

Ta sẽ điều tra một feature **tra cứu tình trạng thiết bị thuê**. Đây là dữ liệu giả lập để học tập: tenant A là `T-10`, tenant B là `T-20`, thiết bị `E-14`/`E-31`/`E-42`, giá hiển thị không được suy là giao dịch thuê đã được chấp thuận. Mọi ví dụ cần được điều chỉnh theo phiên bản Angular, RxJS và NgRx thực tế của dự án. Các đoạn code giả định TypeScript strict, RxJS 7, Angular standalone và cách viết test Jasmine-style.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **race condition**, lỗi logic tuần tự, dữ liệu cũ hợp lệ, trễ render và lỗi cache.
2. Thu thập một báo cáo tái hiện gồm **điều kiện ban đầu, hành động, interleaving, kết quả quan sát, kết quả mong đợi**.
3. Gán **`requestId`, `scopeEpoch`, `queryKey` và `traceId`** để nối event từ UI, RxJS, HTTP, reducer và DOM.
4. Lập **timeline bằng số thứ tự sự kiện** và mốc tương đối, không phụ thuộc vào timestamp wall-clock làm bằng chứng duy nhất.
5. Ghi lifecycle `subscribe/next/error/complete/unsubscribe` mà không nhầm `finalize` với một lỗi hay một lần hủy do người dùng.
6. Thu thập đúng mức để chẩn đoán nhưng **không log token, dữ liệu cá nhân hoặc payload riêng tư**.
7. Biến một bug ngẫu nhiên thành một lịch A/B có thể điều khiển bằng `Subject`, `HttpTestingController` và `TestScheduler`.
8. Xác định **điểm linearization**: khi nào intent được chấp nhận, khi nào kết quả được commit, và request nào phải bị từ chối.
9. Kiểm thử riêng **RxJS cancellation**, **Signal stabilization**, **NgRx reducer/effect ordering** và **DOM OnPush**.
10. Phân tích giới hạn: unsubscribe client **không chứng minh** tác vụ ở backend đã bị hủy.
11. Tạo một hồ sơ tối giản để người khác tái hiện lỗi trên máy khác hoặc CI.
12. Thiết kế regression test chứng minh cả điều **phải xảy ra** và điều **không được phép xảy ra**.

## 2. Race condition trong một feature reactive là gì?

Race condition xảy ra khi kết quả của hệ thống phụ thuộc không đúng vào **thứ tự hoặc thời điểm tương đối** của các hoạt động có thể chồng lắp. Trong ứng dụng Angular, chúng có thể là:

- Hai HTTP GET được kích hoạt cho hai query, response về ngược thứ tự gửi.
- User đổi tenant trong khi một request của tenant trước vẫn pending.
- Một subscription bị teardown, nhưng callback từ SDK/Promise khác vẫn cập nhật state.
- Một Signal bị cập nhật nhiều lần trước lượt stabilization, trong khi code tưởng Observable sẽ phát từng lần.
- Một Effect NgRx nhận action đã bị reducer từ chối nhưng vẫn mở/hủy request.
- Một request thành công và state đã đổi, nhưng DOM `OnPush` chưa được kiểm tra ở thời điểm assertion.

Ví dụ lỗi:

```text
T0: UI chọn E-14, gửi GET A
T1: UI chọn E-31, gửi GET B
T2: GET B trả "unavailable", UI hiển thị E-31
T3: GET A trả "available", UI ghi đè thành E-14  ← SAI
```

Khi yêu cầu mới nhất là E-31, **response của E-14 không còn quyền đổi view model hiện hành**. Thứ tự HTTP trả kết quả không được quyết định “thiết bị hiện hành” nếu hợp đồng UX là *latest wins*.

### Không phải bất kỳ sự chậm trễ nào cũng là race

| Hiện tượng | Có nhất thiết là race? | Phải xác minh |
|---|---|---|
| Tìm kiếm chậm nhưng vẫn đúng E-14 | Không | Latency, loading UX |
| GET E-14 trả sau E-31 và ghi đè UI | Có thể | Request identity, policy |
| UI thấy giá cũ vì cache TTL | Chưa chắc | Key, invalidation, quyền |
| Click rồi test đọc DOM trước change detection | Có thể là test timing | `fixture.detectChanges`/stability |
| Một Promise resolve sau logout rồi ghi data tenant A | Có thể | Epoch guard, điểm commit |
| Một HTTP POST đã bị unsubscribe nhưng backend vẫn tạo đơn | Không phải bằng chứng của rollback | Idempotency/transaction server |

**Chẩn đoán bắt đầu bằng hợp đồng mong đợi**, không bằng cảm giác một operator nào đó “có vấn đề”.

## 3. Ca xuyên suốt và dữ kiện cố định

Feature **EquipmentStatusPanel** cho phép người dùng đã xác minh chọn thiết bị và đọc `availability` từ API. Hai phiên minh họa:

| Trường | Phiên A | Phiên B |
|---|---|---|
| User | `U-01` | `U-02` |
| Tenant | `T-10` | `T-20` |
| Epoch | `7` | `8` |
| Thiết bị | `E-14`, `E-31` | `E-42` |
| Query 1 | `E-14` | `E-42` |
| Query 2 | `E-31` | — |
| Kết quả ví dụ | E-14 available; E-31 unavailable | E-42 available |

API giả:

```text
GET /api/tenants/T-10/equipment/E-14/status
GET /api/tenants/T-10/equipment/E-31/status
GET /api/tenants/T-20/equipment/E-42/status
```

Các kết quả là **những snapshot độc lập**, không phải ba giao dịch cần tổng hợp. Mỗi test sẽ ghi rõ nó đang ở **phiên nào, request nào**. Khi đổi A → B, kết quả A cũ không được hiển thị dưới B, ngay cả khi A response đúng về mặt HTTP.

### Hợp đồng tính đúng

- **C1 – Latest wins:** sau khi query B được chấp nhận, response A không được commit vào state hiện hành.
- **C2 – Scope isolation:** sau `scopeEpoch=8`, payload từ epoch 7 không được xuất hiện trong VM của epoch 8.
- **C3 – Cancel:** hủy GET dừng subscription client; không tự chuyển `cancelled` thành `error`.
- **C4 – Result contract:** response phải khớp `tenantId + equipmentId` và schema được kiểm tra runtime.
- **C5 – UI:** DOM hiển thị trạng thái của request **được chấp nhận cuối cùng**, không chỉ response đến cuối cùng.
- **C6 – Lifecycle:** khi component owner bị destroy, subscription liên quan được dọn.

Các tiêu chí này là **oracle kiểm thử**: nếu chưa viết được chúng, một log dài vẫn không nói được trạng thái nào đúng.

## 4. Một bug report đủ tái hiện cần những gì?

Một báo cáo tốt phải giúp người khác chạy lại **cùng điều kiện ban đầu** và **cùng thứ tự liên quan**, thay vì dựa vào may mắn.

| Mục | Phải ghi | Không cần/không nên ghi |
|---|---|---|
| Môi trường | Angular/RxJS/NgRx version, browser, chế độ dev/prod, network throttle | Toàn bộ extension/private profile |
| Điểm bắt đầu | Route, feature owner, auth scope giả lập, state ban đầu | Tên thật hoặc token của user |
| Input | Query/ID test đã ẩn danh, event source | Payload nhạy cảm nguyên văn |
| Thứ tự | Event sequence, request start, response/cancel, state commit | Chỉ một ảnh chụp cuối |
| Tương quan | `traceId`, `requestId`, `epoch`, key đã chuẩn hóa | Access token, session cookie |
| Mong đợi | State/DOM cần hiển thị và outcome bị từ chối | “UI không được lỗi” chung chung |
| Quan sát | State snapshot **đã lọc**, HTTP count, lifecycle | `console.log` toàn Store |
| Tần suất | 1/10, 3/50 hoặc chưa xác định; số lần thử | Khẳng định 100% không có bằng chứng |
| Test tối thiểu | Lịch response A/B điều khiển được | Bắt chạy trên mạng thật để may ra trúng |

### Mẫu mô tả lỗi ngắn

```text
Tiêu đề: E-14 ghi đè E-31 khi GET A trả sau GET B
Điều kiện: Tenant giả T-10 / epoch7 / EquipmentStatusPanel mounted
Các bước:
  1. Chọn E-14, kích hoạt GET A (requestId=r1).
  2. Khi A vẫn pending, chọn E-31, kích hoạt GET B (r2).
  3. Cho B thành công trước A.
  4. Cho A hoàn tất sau B (hoặc kích hoạt callback muộn giả).
Kỳ vọng: View luôn hiển thị E-31/unavailable; A không commit.
Quan sát: View đổi ngược về E-14/available.
Điểm nghi ngờ: mergeMap/subscribe lồng, state commit không so requestId.
Chứng cứ: trace sự kiện có seq và correlation ID, test lịch A/B.
```

Chỉ cần một lịch interleaving cụ thể **có điều kiện khởi tạo** đã giúp giảm đáng kể thời gian tìm lỗi.

## 5. Vẽ đường đi của dữ liệu trước khi gắn log

```mermaid
flowchart LR
  UI["UI intent"] --> CMD["Command/Action"]
  CMD --> RED["Reducer/Signal state: loading"]
  CMD --> RX["RxJS operator"]
  RX --> HTTP["HttpClient GET"]
  HTTP --> OUT["Outcome success/error"]
  OUT --> GUARD{"scope + requestId hợp lệ?"}
  GUARD -->|Có| RED
  GUARD -->|Không| DROP["stale ignored"]
  RED --> VM["computed / NgRx selector"]
  VM --> DOM["OnPush DOM"]
```

**Mỗi mũi tên cần ít nhất một dữ kiện quan sát được** khi debug:

- UI phát intent gì? Đã chấp nhận hay bị từ chối?
- HTTP bắt đầu cho key nào, từ scope nào?
- Request nào bị unsubscribe, vì sao?
- Outcome nào được tạo và outcome nào bị guard bỏ?
- State nào thật sự được commit?
- DOM đã chạy change detection và đang hiển thị state nào?

Chỉ log `console.log(response)` ở cạnh HTTP→Outcome sẽ bỏ mất phần lớn thông tin cần tìm.

## 6. Timeline có hai thứ tự cần phân biệt

1. **Thứ tự logic**: event `seq=1,2,3,…` do một recorder phát khi code đi qua các điểm instrument.
2. **Thời gian tương đối**: `elapsedMs` từ một đồng hồ đơn điệu, có ích để nhận diện khoảng cách nhưng không tự chứng minh quan hệ nhân quả.

```text
seq   +ms   event              req  epoch  detail
001     0   session.accepted    —      7   T-10
002    15   intent.accepted     r1     7   E-14
003    17   http.started        r1     7   E-14
004    41   intent.accepted     r2     7   E-31
005    42   http.unsubscribed   r1     7   replaced
006    43   http.started        r2     7   E-31
007    61   http.next           r2     7   unavailable
008    62   state.committed     r2     7   success
009    98   callback.late       r1     7   E-14
010    99   outcome.ignored     r1     7   request mismatch
```

Đây là một trace **đúng**: callback cũ có thể xảy ra, nhưng không được commit. Trace **sai** sẽ có dòng `state.committed r1` sau `state.committed r2`. Ta không cần biết ngày/giờ thật để kiểm tra bất biến.

### Khi đồng hồ đánh lừa

`Date.now()` có thể bị chỉnh bởi đồng bộ hệ thống và các log từ tab/worker/backend có clock riêng. `performance.now()` phù hợp để đo khoảng thời gian **trong một runtime**, nhưng hai runtime không tự chia sẻ origin. `seq` từ cùng recorder cho ta thứ tự quan sát **trong recorder đó**, không phải một thứ tự tổng thể tự động giữa browser và server.

Muốn ghép log nhiều process, cần correlation ID qua request header (khi được phép), server trace ID, và mô tả rõ **độ lệch clock/nguồn**. Đừng sắp log nhiều hệ thống chỉ theo millisecond rồi kết luận cái nào xảy ra trước một cách chắc chắn.

## 7. Không ghi dữ liệu nhạy cảm để “tái hiện nhanh”

Một trace có thể vô tình chứa:

- Access/refresh token, cookie, CSRF secret.
- Tên, email, số điện thoại, thông tin thanh toán, địa chỉ chi tiết.
- JSON response chứa giá riêng, ghi chú hợp đồng, dữ liệu tenant khác.
- Toàn bộ NgRx Store hoặc Signal snapshot của người dùng.
- URL có query secret hoặc header Authorization.

**Chính sách an toàn:** log các **mã giả**, **mã lý do**, kích thước, stage và correlation ID. Nếu resource ID cũng nhạy cảm, dùng alias `asset-A`/`asset-B` hoặc mã đã hash với chính sách phù hợp; không log cả raw và hashed ID cùng lúc. Ưu tiên trace được bật **có thời hạn, có sampling, có kiểm soát quyền**, không bật vô hạn trong production.

Ví dụ log không phù hợp:

```ts
// CHỐNG MẪU — không đưa vào production.
tap(response => console.log('user', session, 'token', token, response));
```

Ví dụ đúng mục tiêu hơn:

```ts
trace.record({
  event: 'http.completed',
  traceId,
  requestId,
  epoch,
  resourceAlias: 'asset-A',
  result: 'success',
});
```

`traceId` phải là mã không chứa token/quyền truy cập; server phải tự xác minh quyền ngay cả khi client đã gửi đúng correlation metadata.

## 8. Thiết kế schema trace có thể ghép và so sánh

Đừng chỉ lưu một chuỗi tự do `"request started"`. Ta cần một schema có thể lọc theo trace, so sánh các lượt thử và tự động kiểm tra invariant.

```ts
// race-trace.models.ts
export type DiagnosticStage =
  | 'session.accepted'
  | 'session.ignored'
  | 'intent.accepted'
  | 'intent.ignored'
  | 'http.subscribed'
  | 'http.next'
  | 'http.error'
  | 'http.complete'
  | 'http.teardown'
  | 'outcome.accepted'
  | 'outcome.ignored'
  | 'state.committed'
  | 'view.observed';

export type TeardownReason =
  | 'completed'
  | 'errored'
  | 'unsubscribed-before-terminal';

export interface TraceEntry {
  readonly seq: number;
  readonly elapsedMs: number;
  readonly event: DiagnosticStage;
  readonly traceId: string;
  readonly requestId?: string;
  readonly scopeEpoch?: number;
  readonly resourceAlias?: string;
  readonly phase?: string;
  readonly outcome?: string;
  readonly reasonCode?: string;
  readonly teardownReason?: TeardownReason;
}

export type TraceInput = Omit<TraceEntry, 'seq' | 'elapsedMs'>;
```

Từng trường có công dụng:

| Trường | Dùng để | Lưu ý |
|---|---|---|
| `seq` | Thứ tự recorder đã thấy event | Chỉ có ý nghĩa trong recorder |
| `elapsedMs` | Khoảng cách tương đối | Không dùng ghép order đa process tuyệt đối |
| `event` | Lớp đang quan sát | Tên ổn định, không lẫn string tự do |
| `traceId` | Gom một phiên điều tra | Không dùng token làm ID |
| `requestId` | Nối command, HTTP, outcome | Một **lượt tải**, không phải resource ID |
| `scopeEpoch` | Phân biệt phiên A→B→A | Correlation, không phải quyền |
| `resourceAlias` | Định danh resource đã ẩn danh | Không cần raw payload |
| `phase` | State snapshot sau transition | Chỉ log phase, tránh serialize state đầy đủ |
| `reasonCode` | Vì sao bỏ outcome/intent | Giá trị enum cố định |
| `teardownReason` | Vì sao kết thúc subscription | **Không suy “user cancelled” từ finalize** |

Nếu module có nhiều nơi ghi trace, dùng **một quy ước tên stage** và một cách tạo request ID duy nhất trong phạm vi feature. Các event thiếu `requestId` không nhất thiết sai (ví dụ `session.accepted`), nhưng một `http.next` thiếu request correlation thì gần như không giúp điều tra race A/B.

## 9. Bounded trace recorder với đồng hồ có thể thay thế

Một recorder hữu ích cần **giới hạn bộ nhớ**, có snapshot không bị sửa qua bên ngoài và có thể thay đồng hồ trong test.

```ts
// race-trace.recorder.ts
import { Injectable, InjectionToken, inject } from '@angular/core';

export interface MonotonicClock {
  now(): number;
}

export const TRACE_CLOCK = new InjectionToken<MonotonicClock>(
  'Relative-time clock for local diagnostics',
  {
    providedIn: 'root',
    factory: () => ({
      now: () => typeof performance !== 'undefined'
        ? performance.now()
        : Date.now(),
    }),
  },
);

@Injectable()
export class BoundedTraceRecorder {
  private readonly clock = inject(TRACE_CLOCK);
  private readonly maxEntries = 400;
  private origin = this.clock.now();
  private sequence = 0;
  private entries: TraceEntry[] = [];

  record(entry: TraceInput): void {
    const next: TraceEntry = {
      ...entry,
      seq: ++this.sequence,
      elapsedMs: Math.round(
        (this.clock.now() - this.origin) * 100,
      ) / 100,
    };

    this.entries.push(next);
    if (this.entries.length > this.maxEntries) {
      this.entries.shift();
    }
  }

  snapshot(): readonly TraceEntry[] {
    return this.entries.map(entry => ({ ...entry }));
  }

  reset(): void {
    this.entries = [];
    this.sequence = 0;
    this.origin = this.clock.now();
  }
}
```

`TRACE_CLOCK` dùng `performance.now()` khi runtime có hỗ trợ; nhánh `Date.now()` chỉ là fallback để tránh crash khi môi trường không có `performance`. Nếu cần bảo đảm đồng hồ đơn điệu trong SSR, hãy cung cấp clock phù hợp với platform tại DI boundary. Mỗi recorder có giới hạn **400 dòng**, không giữ payload lớn và chỉ export snapshot khi có mục đích được phép.

### Cảnh báo về `reset()`

`reset()` làm `seq` và thời gian tương đối bắt đầu lại. Nếu nhiều traces được nối, phải dùng **`traceId` khác** hoặc ghi rõ phiên bản của recorder để tránh trùng khóa. Không xem `seq` trong hai lần reset là một total order.

### Unit test recorder

```ts
import { TestBed } from '@angular/core/testing';

describe('BoundedTraceRecorder', () => {
  it('đánh số event và ghi thời gian tương đối xác định', () => {
    let now = 100;
    TestBed.configureTestingModule({
      providers: [
        BoundedTraceRecorder,
        {
          provide: TRACE_CLOCK,
          useValue: { now: () => now },
        },
      ],
    });
    const recorder = TestBed.inject(BoundedTraceRecorder);

    recorder.record({ traceId: 'case-A', event: 'intent.accepted' });
    now = 105.25;
    recorder.record({ traceId: 'case-A', event: 'http.subscribed' });

    expect(recorder.snapshot().map(r => [r.seq, r.elapsedMs]))
      .toEqual([[1, 0], [2, 5.25]]);
  });
});
```

Với đồng hồ fake, test không cần sleep hoặc timer thật. Trong production, collector chỉ là công cụ quan sát, **không thay thế state machine** và không được là nơi quyết định request thành công.

## 10. Đặt điểm đo ở những ranh giới có ý nghĩa

Trong một luồng reactive, `tap()` đặt ở vị trí khác nhau có thể kể một câu chuyện khác:

```ts
source$.pipe(
  tap(() => trace('before-filter')),
  filter(isValid),
  tap(() => trace('after-filter')),
  switchMap(command => getQuote$(command).pipe(
    tap({
      next: () => trace('http-next'),
      error: () => trace('http-error'),
      complete: () => trace('http-complete'),
    }),
    finalize(() => trace('inner-teardown')),
  )),
);
```

Nếu log `before-filter` có 10 dòng nhưng HTTP chỉ có 3 request, điều đó **không chứng minh** 7 request bị rơi: có thể 7 command không hợp lệ được `filter` bỏ có chủ đích. Muốn biết chính xác, cần thêm `intent.ignored` kèm reason code ở boundary quyết định.

### Những nhầm lẫn phổ biến

- `subscribe` của **component** khác với subscribe tới **HTTP upstream** sau `shareReplay`.
- `tap(next)` không chạy khi stream chỉ `complete` hoặc `error`.
- `finalize` chạy sau **complete, error hoặc unsubscribe**; nó không cho biết nguyên nhân nếu không quan sát các terminal notifications khác.
- `switchMap` thay inner khi có emission mới; nó không biết business event nào là “hủy bởi user” nếu ta không model event ấy.
- `distinctUntilChanged` có thể bỏ emissions giống nhau; log trước và sau comparator mới giải thích được vì sao.
- `toObservable(signal)` có scheduling/stabilization; số `signal.set()` không nhất thiết bằng số next nhận được ở Observable.

Thêm instrumentation theo lớp, sau đó **đối chiếu hai lớp liền nhau**. Đừng log cùng lúc hàng nghìn dòng từ toàn ứng dụng khiến bug càng khó quan sát.

## 11. Phân biệt lifecycle, trạng thái và nguyên nhân

Ví dụ một request A bị GET B thay thế:

```text
intent.accepted r1
http.subscribed r1
intent.accepted r2
http.teardown r1 reason=unsubscribed-before-terminal
http.subscribed r2
http.next r2
http.complete r2
http.teardown r2 reason=completed
state.committed r2 phase=success
```

Không có dòng `state.cancelled r1` vì người dùng **không bấm Cancel**; họ **đổi query**. Ngược lại, khi user bấm Cancel:

```text
intent.accepted r3
http.subscribed r3
intent.accepted r3 action=user-cancel
state.committed r3 phase=cancelled
http.teardown r3 reason=unsubscribed-before-terminal
```

**Một teardown reason không đủ nói “người dùng đã hủy”.** Chỉ có event `user-cancel` do UI phát mới cho biết ý nghĩa nghiệp vụ. `finalize` không tự có ngữ cảnh ấy.

### Đặt tên reason codes đủ rõ

Sử dụng các giá trị hữu hạn như `NEW_QUERY`, `USER_CANCEL`, `SCOPE_CHANGED`, `HTTP_ERROR`, `INVALID_RESPONSE`, `STALE_REQUEST_ID`, `STALE_EPOCH`. Nếu trace công khai, không ghi tên user hay dữ liệu HTTP trong reason message.

## 12. Khi nào cần một trace đã ẩn danh thay vì HAR đầy đủ?

HAR/network export rất hữu ích để kiểm tra URL, request timing và status code, nhưng có thể chứa cookie/header/query và body riêng tư. Với mục tiêu tái hiện race, thường chỉ cần:

```text
requestId=r1  epoch=7  key=asset-A  subscribe=12ms
requestId=r2  epoch=7  key=asset-B  subscribe=43ms
r1 unsubscribe=44ms
r2 HTTP status=200  next=65ms
r2 accepted=true
```

Nếu buộc phải chia sẻ HAR để điều tra network, thực hiện qua quy trình nội bộ được phê duyệt, **loại bỏ secrets và dữ liệu định danh**, và kiểm tra cả redirect/cookies/query strings. Đừng chép HAR nguyên vẹn vào issue công khai.

**Lời khuyên cho người tái hiện:** ghi được **một trace nhỏ liên hệ đầy đủ từ intent đến commit** có giá trị hơn 100 lần xuất log không biết request nào tương ứng với action nào.

## 13. Tái hiện lỗi nhỏ nhất: hai subscribe độc lập ghi cùng state

Đây là chống mẫu thường gặp khi code tiến hóa từ một request đơn giản:

```ts
// Chống mẫu cố tình có race, không dùng trong production.
@Injectable()
class UnsafeEquipmentFacade {
  private readonly http = inject(HttpClient);
  readonly current = signal<EquipmentStatus | null>(null);

  load(tenantId: string, equipmentId: string): void {
    this.http.get<EquipmentStatus>(
      '/api/tenants/' + tenantId + '/equipment/'
      + equipmentId + '/status',
    ).subscribe(result => {
      this.current.set(result); // Không kiểm tra request hiện hành.
    });
  }
}
```

Khi gọi `load('T-10','E-14')` rồi `load('T-10','E-31')`, code mở **hai subscriptions độc lập**. Nếu E-31 trả trước E-14, lời gọi `set(result)` cuối cùng thuộc E-14, mặc dù UI đang chọn E-31.

Lỗi không phải “Angular render ngẫu nhiên”; đó là **thiếu điều kiện commit**. Bằng chứng tối thiểu là:

```text
load E-14 → GET r1 pending
load E-31 → GET r2 pending
flush r2(E-31) → current E-31
flush r1(E-14) → current E-14  ← violation
```

Test này có thể luôn xanh nếu response E-14 được flush trước E-31. Muốn tái hiện race, **phải cố ý đảo thứ tự response**.

## 14. Viết test tái hiện lỗi trước khi sửa

```ts
// unsafe-equipment.facade.spec.ts — test cố tình chứng minh bug.
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

const e14: EquipmentStatus = {
  tenantId: 'T-10',
  equipmentId: 'E-14',
  availability: 'available',
};

const e31: EquipmentStatus = {
  tenantId: 'T-10',
  equipmentId: 'E-31',
  availability: 'unavailable',
};

describe('unsafe facade — reproduce the bug', () => {
  it('shows how an old response overwrites the newer query', () => {
    TestBed.configureTestingModule({
      providers: [
        UnsafeEquipmentFacade,
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
    const facade = TestBed.inject(UnsafeEquipmentFacade);
    const http = TestBed.inject(HttpTestingController);

    facade.load('T-10', 'E-14');
    const oldRequest = http.expectOne(
      '/api/tenants/T-10/equipment/E-14/status'
    );

    facade.load('T-10', 'E-31');
    const newRequest = http.expectOne(
      '/api/tenants/T-10/equipment/E-31/status'
    );

    newRequest.flush(e31);
    expect(facade.current()?.equipmentId).toBe('E-31');

    oldRequest.flush(e14);
    // Assertion này ghi lại BUG ĐANG CÓ, KHÔNG phải tiêu chí pass.
    expect(facade.current()?.equipmentId).toBe('E-14');
    http.verify();
  });
});
```

Khi viết regression test **sau khi sửa**, thay oracle bằng “sau r2, không có outcome cũ nào đổi E-31”. Đừng giữ assertion `E-14` rồi tuyên bố feature đã sửa chỉ vì test xanh.

### Hai cách tái hiện một race

1. **Black-box client test:** flush response B trước A trên hai GET vẫn đang active, rồi kiểm tra state.
2. **White-box reducer test:** nếu code đã hủy GET A bằng `switchMap`, không cần/cũng không nên flush một `TestRequest` đã bị cancel; chủ động gửi một event stale vào reducer để chứng minh guard.

Hai cách kiểm tra **hai ranh giới khác nhau**. Một cách chứng minh lỗi trong source không cancel; cách còn lại chứng minh state an toàn cả trước outcome đến từ nguồn không cancel được.

## 15. Phân biệt query identity và request identity

Hai request cùng E-14 cũng có thể đến ngược thứ tự:

```text
r1: E-14, epoch7, GET bắt đầu lúc 10 ms
r2: E-14, epoch7, GET refresh bắt đầu lúc 50 ms
r2 trả availability=unavailable lúc 70 ms
r1 trả availability=available lúc 90 ms
```

Nếu guard chỉ so `equipmentId` thì **cả hai response đều khớp E-14**. Cần có `requestId` (r1/r2), và khi quyền thay đổi còn phải có `scopeEpoch`.

Định nghĩa:

- **`queryKey`:** những tham số quyết định nội dung câu hỏi, ví dụ `T-10/E-14/status`.
- **`requestId`:** một lượt thực thi riêng của chính query đó, ví dụ `r1` và `r2`.
- **`scopeEpoch`:** một thế hệ phiên đã xác minh, tăng khi login/logout/switch tenant.
- **`traceId`:** nhóm sự kiện thuộc một lần điều tra/reproduction.

Các ID ấy **không thay thế nhau**. `queryKey` giúp tìm request lặp; `requestId` giúp chặn outcome cũ; `scopeEpoch` giúp cách ly quyền; `traceId` chỉ dùng để nối log.

## 16. State machine có outcome guard

```ts
// equipment-status.machine.ts
export interface VerifiedScope {
  readonly epoch: number;
  readonly tenantId: string;
}

export interface EquipmentStatus {
  readonly tenantId: string;
  readonly equipmentId: string;
  readonly availability: 'available' | 'unavailable';
}

export type StatusError =
  | 'NOT_FOUND'
  | 'NETWORK_OR_SERVER'
  | 'INVALID_RESPONSE';

export type StatusPhase =
  | { readonly kind: 'idle' }
  | {
      readonly kind: 'loading';
      readonly requestId: string;
      readonly equipmentId: string;
    }
  | {
      readonly kind: 'success';
      readonly requestId: string;
      readonly equipmentId: string;
      readonly data: EquipmentStatus;
    }
  | {
      readonly kind: 'error';
      readonly requestId: string;
      readonly equipmentId: string;
      readonly code: StatusError;
    }
  | {
      readonly kind: 'cancelled';
      readonly requestId: string;
      readonly equipmentId: string;
    };

export interface StatusFeatureState {
  readonly epoch: number;
  readonly scope: VerifiedScope | null;
  readonly phase: StatusPhase;
}

export const initialStatusState: StatusFeatureState = {
  epoch: 0,
  scope: null,
  phase: { kind: 'idle' },
};

export type StatusEvent =
  | {
      readonly type: 'scopeChanged';
      readonly scope: VerifiedScope | null;
      readonly epoch: number;
    }
  | {
      readonly type: 'loadRequested';
      readonly epoch: number;
      readonly requestId: string;
      readonly equipmentId: string;
    }
  | {
      readonly type: 'loadSucceeded';
      readonly epoch: number;
      readonly requestId: string;
      readonly data: EquipmentStatus;
    }
  | {
      readonly type: 'loadFailed';
      readonly epoch: number;
      readonly requestId: string;
      readonly code: StatusError;
    }
  | {
      readonly type: 'cancelRequested';
      readonly epoch: number;
      readonly requestId: string;
    };
```

`StatusPhase` là **discriminated union**: data chỉ xuất hiện trong `success`, error code chỉ trong `error`. Điều đó giúp trace theo dõi một `kind` thật, thay vì tự suy từ nhiều boolean `isLoading/isError/isSuccess` có thể mâu thuẫn.

### Điều kiện chuyển trạng thái

| State | Event | Guard | Kết quả |
|---|---|---|---|
| Bất kỳ | `scopeChanged` | Epoch mới **lớn hơn** | Reset về `idle` |
| `idle/success/error/cancelled/loading` | `loadRequested` | Scope xác minh, ID hợp lệ | `loading` của request mới |
| `loading` | `loadSucceeded` | Epoch + request ID + tenant/equipment khớp | `success` |
| `loading` | `loadFailed` | Epoch + request ID khớp | `error` |
| `loading` | `cancelRequested` | Epoch + request ID khớp | `cancelled` |
| Bất kỳ | Outcome cũ | Sai epoch/ID hoặc không còn loading | **Giữ nguyên state** |

Khi `scopeChanged` đặt `scope=null`, không có GET nào được khởi tạo cho đến khi auth xác minh một scope hợp lệ mới.

## 17. Transition thuần để test không phụ thuộc timing Angular

```ts
export function transitionStatus(
  state: StatusFeatureState,
  event: StatusEvent,
): StatusFeatureState {
  if (event.type === 'scopeChanged') {
    if (!Number.isSafeInteger(event.epoch)
      || event.epoch <= state.epoch
      || (
        event.scope !== null
        && event.scope.epoch !== event.epoch
      )) {
      return state;
    }
    return {
      epoch: event.epoch,
      scope: event.scope,
      phase: { kind: 'idle' },
    };
  }

  if (event.type === 'loadRequested') {
    const id = event.equipmentId.trim();
    if (state.scope === null
      || state.epoch !== event.epoch
      || id.length === 0
      || event.requestId.trim().length === 0) {
      return state;
    }

    if (state.phase.kind === 'loading'
      && state.phase.requestId === event.requestId) {
      return state;
    }

    return {
      ...state,
      phase: {
        kind: 'loading',
        requestId: event.requestId,
        equipmentId: id,
      },
    };
  }

  const phase = state.phase;
  const isCurrent =
    state.scope !== null
    && phase.kind === 'loading'
    && state.epoch === event.epoch
    && phase.requestId === event.requestId;

  if (!isCurrent || phase.kind !== 'loading') {
    return state;
  }

  switch (event.type) {
    case 'cancelRequested':
      return {
        ...state,
        phase: {
          kind: 'cancelled',
          requestId: phase.requestId,
          equipmentId: phase.equipmentId,
        },
      };

    case 'loadFailed':
      return {
        ...state,
        phase: {
          kind: 'error',
          requestId: phase.requestId,
          equipmentId: phase.equipmentId,
          code: event.code,
        },
      };

    case 'loadSucceeded': {
      const data = event.data;
      if (data.tenantId !== state.scope!.tenantId
        || data.equipmentId !== phase.equipmentId
        || (
          data.availability !== 'available'
          && data.availability !== 'unavailable'
        )) {
        return {
          ...state,
          phase: {
            kind: 'error',
            requestId: phase.requestId,
            equipmentId: phase.equipmentId,
            code: 'INVALID_RESPONSE',
          },
        };
      }

      return {
        ...state,
        phase: {
          kind: 'success',
          requestId: phase.requestId,
          equipmentId: phase.equipmentId,
          data,
        },
      };
    }
  }
}
```

Reducer trả **chính reference cũ** nếu event không hợp lệ. Unit test có thể dùng `toBe(previous)` để chứng minh outcome stale bị bỏ. Hàm không gọi HTTP, clock, `console.log` hoặc tạo ID mới; instrumentation sẽ nằm ở boundary gọi reducer.

## 18. Tái hiện race bằng event thuần trong 10 dòng

```ts
const scopeA: VerifiedScope = { epoch: 7, tenantId: 'T-10' };
let s = transitionStatus(initialStatusState, {
  type: 'scopeChanged', epoch: 7, scope: scopeA,
});
s = transitionStatus(s, {
  type: 'loadRequested', epoch: 7,
  equipmentId: 'E-14', requestId: 'r1',
});
s = transitionStatus(s, {
  type: 'loadRequested', epoch: 7,
  equipmentId: 'E-31', requestId: 'r2',
});
s = transitionStatus(s, {
  type: 'loadSucceeded', epoch: 7, requestId: 'r2', data: e31,
});
const afterB = s;
s = transitionStatus(s, {
  type: 'loadSucceeded', epoch: 7, requestId: 'r1', data: e14,
});
expect(s).toBe(afterB);
```

Test này tái hiện **lịch kết quả B trước A** mà không có mạng, timer hay DOM. Bằng chứng: reducer chỉ commit r2 và bỏ r1. Nhưng nó **không chứng minh request r1 đã được unsubscribe**; cần test RxJS và HTTP riêng.

## 19. Bảng chuyển từ quan sát tự nhiên sang một test

| Báo cáo ban đầu | Câu hỏi làm rõ | Test tất định |
|---|---|---|
| “Kết quả thỉnh thoảng quay về cũ” | Query nào được chấp nhận cuối? | B response trước A, A về muộn |
| “Đổi tenant vẫn thấy danh sách cũ” | Scope/epoch đổi lúc nào? | A pending → scope B → outcome A |
| “Nhấn Hủy mà vẫn thành công” | Cancel state và unsubscribe đã xảy ra? | Cancel → late success injected |
| “Chỉ lỗi trên máy chậm” | Điều kiện là latency hay order? | Giữ A pending, flush B rồi A |
| “Effect chạy hai lần” | Có hai instances hay hai subscriptions? | Assert subscription count/DI owner |
| “DOM chưa cập nhật” | State đã commit chưa, view đã stable chưa? | State assertion → fixture stability → DOM |

**Mục tiêu của thu thập kịch bản:** tìm một **thứ tự tối thiểu** vẫn tái hiện lỗi. Càng ít phụ thuộc vào mạng và timing thật, càng dễ viết regression test ổn định.

## 20. Data-access adapter: chặn JSON sai trước khi trace “success”

Ghi `http.next` không có nghĩa JSON đã hợp lệ. Dùng `unknown` và parser ở ranh giới API:

```ts
// equipment-status.api.ts
import { Injectable, inject } from '@angular/core';
import {
  HttpClient,
  HttpErrorResponse,
} from '@angular/common/http';
import { Observable, map } from 'rxjs';

export class StatusContractError extends Error {
  constructor() {
    super('Equipment status response violates the contract');
    this.name = 'StatusContractError';
  }
}

export function parseStatus(
  raw: unknown,
  scope: VerifiedScope,
  equipmentId: string,
): EquipmentStatus {
  if (typeof raw !== 'object' || raw === null) {
    throw new StatusContractError();
  }
  const value = raw as Record<string, unknown>;
  const tenant = value['tenantId'];
  const equipment = value['equipmentId'];
  const availability = value['availability'];

  if (tenant !== scope.tenantId
    || equipment !== equipmentId
    || (
      availability !== 'available'
      && availability !== 'unavailable'
    )) {
    throw new StatusContractError();
  }

  return {
    tenantId: scope.tenantId,
    equipmentId,
    availability,
  };
}

export function statusErrorCode(error: unknown): StatusError {
  if (error instanceof StatusContractError) {
    return 'INVALID_RESPONSE';
  }
  if (error instanceof HttpErrorResponse && error.status === 404) {
    return 'NOT_FOUND';
  }
  return 'NETWORK_OR_SERVER';
}

@Injectable({ providedIn: 'root' })
export class EquipmentStatusApi {
  private readonly http = inject(HttpClient);

  lookup(
    scope: VerifiedScope,
    equipmentId: string,
  ): Observable<EquipmentStatus> {
    const path =
      '/api/tenants/' + encodeURIComponent(scope.tenantId)
      + '/equipment/' + encodeURIComponent(equipmentId)
      + '/status';

    return this.http.get<unknown>(path).pipe(
      map(raw => parseStatus(raw, scope, equipmentId)),
    );
  }
}
```

**Nguồn quyền vẫn ở backend:** xác thực user và tenant là việc của server, không phải một field `epoch` do client gửi. Parser giúp ngăn dữ liệu sai schema/sai resource được hiển thị, chứ không cấp quyền cho request.

## 21. Nguồn phiên được xác minh và lệnh tải

Để có test A → B và logout, facade nhận một stream snapshot phiên hiện hành:

```ts
// equipment-status.facade.contracts.ts
import { InjectionToken } from '@angular/core';
import { Observable } from 'rxjs';

export interface ScopeSnapshot {
  readonly epoch: number;
  readonly scope: VerifiedScope | null;
}

export const VERIFIED_SCOPE$ =
  new InjectionToken<Observable<ScopeSnapshot>>(
    'Current verified scope with monotonically increasing epoch',
  );

export type StatusWorkCommand =
  | {
      readonly kind: 'load';
      readonly scope: VerifiedScope;
      readonly requestId: string;
      readonly equipmentId: string;
    }
  | { readonly kind: 'stop' };
```

Ví dụ:

```ts
const signedOut: ScopeSnapshot = { epoch: 0, scope: null };
const tenantA: ScopeSnapshot = {
  epoch: 7,
  scope: { epoch: 7, tenantId: 'T-10' },
};
const tenantB: ScopeSnapshot = {
  epoch: 8,
  scope: { epoch: 8, tenantId: 'T-20' },
};
```

Đây là **dữ liệu test**. Trong production, provider `VERIFIED_SCOPE$` phải kết nối với auth/session adapter đáng tin, không tạo scope từ query parameter hoặc local storage chưa xác minh.

### Vì sao dùng `Subject` cho command?

Một command Load/Cancel là **sự kiện cần được nhận theo thứ tự**, không phải chỉ một state snapshot mới nhất. `Subject<StatusWorkCommand>` cho phép RxJS nhận từng `next` đồng bộ. Nếu chuyển chuỗi command thành một Signal rồi dùng `toObservable`, nhiều lần `set` liên tiếp có thể bị gộp trước stabilization; dùng như event queue sẽ dễ bỏ mất intent.

## 22. Facade an toàn có trace ở đúng điểm giao nhau

Facade minh họa dùng **Signal giữ state**, **Subject giữ command**, **`switchMap` hủy GET cũ**, và reducer kiểm tra outcome. Trace ghi các stage/ID nhưng không chứa response payload.

```ts
// equipment-status.facade.ts
import {
  DestroyRef,
  Injectable,
  computed,
  inject,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  EMPTY,
  Subject,
  catchError,
  defer,
  finalize,
  map,
  of,
  switchMap,
  tap,
} from 'rxjs';

@Injectable()
export class EquipmentStatusFacade {
  private readonly api = inject(EquipmentStatusApi);
  private readonly scope$ = inject(VERIFIED_SCOPE$);
  private readonly destroyRef = inject(DestroyRef);
  private readonly trace = inject(BoundedTraceRecorder);
  private readonly commands$ = new Subject<StatusWorkCommand>();
  private readonly _state = signal(initialStatusState);
  private requestSequence = 0;

  // Dùng ID giả cố định trong lab; production tạo ID không nhạy cảm
  // cho mỗi phiên ghi trace, không dùng user token.
  private readonly traceId = 'repro-equipment-status';

  readonly state = this._state.asReadonly();
  readonly vm = computed(() => {
    const state = this._state();
    const phase = state.phase;
    return {
      phase: phase.kind,
      scopeEpoch: state.scope?.epoch ?? null,
      equipmentId: phase.kind === 'idle'
        ? null
        : phase.equipmentId,
      availability: phase.kind === 'success'
        ? phase.data.availability
        : null,
      canCancel: phase.kind === 'loading',
      canRetry: state.scope !== null && phase.kind === 'error',
    };
  });

  constructor() {
    this.commands$.pipe(
      switchMap(command => {
        if (command.kind === 'stop') return EMPTY;

        const { scope, equipmentId, requestId } = command;
        let terminal: TeardownReason | null = null;

        return defer(() => {
          this.log('http.subscribed', requestId, scope.epoch);
          return this.api.lookup(scope, equipmentId);
        }).pipe(
          tap({
            next: () => this.log('http.next', requestId, scope.epoch),
            error: () => {
              terminal = 'errored';
              this.log('http.error', requestId, scope.epoch);
            },
            complete: () => {
              terminal = 'completed';
              this.log('http.complete', requestId, scope.epoch);
            },
          }),
          map((data): StatusEvent => ({
            type: 'loadSucceeded',
            epoch: scope.epoch,
            requestId,
            data,
          })),
          catchError((error: unknown) => of<StatusEvent>({
            type: 'loadFailed',
            epoch: scope.epoch,
            requestId,
            code: statusErrorCode(error),
          })),
          finalize(() => {
            this.trace.record({
              traceId: this.traceId,
              event: 'http.teardown',
              requestId,
              scopeEpoch: scope.epoch,
              teardownReason:
                terminal ?? 'unsubscribed-before-terminal',
            });
          }),
        );
      }),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(outcome => {
      this.apply(outcome);
    });

    // Subscribe command processor trước scope source:
    // auth có thể phát snapshot đồng bộ từ BehaviorSubject.
    this.scope$.pipe(
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(snapshot => {
      const accepted = this.apply({
        type: 'scopeChanged',
        epoch: snapshot.epoch,
        scope: snapshot.scope,
      });

      if (accepted) {
        // Reset state trước, unsubscribe GET sau.
        this.commands$.next({ kind: 'stop' });
      }
    });
  }

  load(equipmentId: string): void {
    const state = this._state();
    if (state.scope === null || equipmentId.trim() === '') {
      this.log('intent.ignored', undefined, state.epoch,
        'INVALID_OR_UNVERIFIED_QUERY');
      return;
    }

    const requestId = 'r' + (++this.requestSequence);
    const normalizedId = equipmentId.trim();
    const accepted = this.apply({
      type: 'loadRequested',
      epoch: state.epoch,
      requestId,
      equipmentId: normalizedId,
    });

    if (!accepted) return;

    this.commands$.next({
      kind: 'load',
      scope: state.scope,
      requestId,
      equipmentId: normalizedId,
    });
  }

  cancel(): void {
    const state = this._state();
    if (state.phase.kind !== 'loading') return;

    if (this.apply({
      type: 'cancelRequested',
      epoch: state.epoch,
      requestId: state.phase.requestId,
    })) {
      this.commands$.next({ kind: 'stop' });
    }
  }

  retry(): void {
    const phase = this._state().phase;
    if (phase.kind === 'error') {
      this.load(phase.equipmentId);
    }
  }

  private apply(event: StatusEvent): boolean {
    const before = this._state();
    const after = transitionStatus(before, event);
    const accepted = after !== before;
    const requestId = 'requestId' in event
      ? event.requestId
      : undefined;
    const epoch = event.epoch;

    const category = event.type === 'scopeChanged'
      ? accepted ? 'session.accepted' : 'session.ignored'
      : event.type === 'loadRequested'
        || event.type === 'cancelRequested'
        ? accepted ? 'intent.accepted' : 'intent.ignored'
        : accepted ? 'outcome.accepted' : 'outcome.ignored';

    this.log(category, requestId, epoch,
      accepted ? undefined : 'TRANSITION_GUARD');

    if (accepted) {
      this._state.set(after);
      this.trace.record({
        traceId: this.traceId,
        event: 'state.committed',
        requestId,
        scopeEpoch: after.epoch,
        phase: after.phase.kind,
      });
    }
    return accepted;
  }

  private log(
    event: DiagnosticStage,
    requestId?: string,
    scopeEpoch?: number,
    reasonCode?: string,
  ): void {
    this.trace.record({
      traceId: this.traceId,
      event,
      requestId,
      scopeEpoch,
      reasonCode,
    });
  }
}
```

### Đọc trace của facade

Ở lần A rồi B, thứ tự dự kiến là:

```text
intent.accepted r1       → state.committed loading
http.subscribed r1
intent.accepted r2       → state.committed loading
http.teardown r1         → unsubscribed-before-terminal
http.subscribed r2
http.next r2
outcome.accepted r2      → state.committed success
http.complete r2
http.teardown r2         → completed
```

Nếu `r1` phát outcome cũ qua một đường bên ngoài subscription đã hủy, reducer trả lại state cũ và recorder ghi `outcome.ignored`. Trong request HTTP bình thường đã unsubscribe đúng, không có `http.next r1` từ subscription cũ sau teardown.

Trong đoạn instrumentation này, `http.next` được quan sát **sau** khi `EquipmentStatusApi` đã parse JSON. Vì vậy response HTTP 200 nhưng sai contract sẽ đi vào `http.error` của Observable API (với `INVALID_RESPONSE` ở state), không phải `http.next`. Nếu cần phân biệt HTTP transport 200 và lỗi runtime parser, instrument thêm ở adapter/interceptor nhưng chỉ ghi status code/metadata cho phép, không serialize payload.

### Tại sao phân biệt `session.accepted` và `session.ignored`?

Một auth source có thể replay snapshot epoch hiện hành khi subscriber đến muộn. Trong ví dụ này, snapshot không làm state đổi được ghi thành `session.ignored`; chỉ transition có reference mới mới được ghi `session.accepted` và `state.committed`. Nhờ vậy trace không lẫn **sự kiện được nghe thấy** với **sự kiện đã làm state đổi**. Nếu cần phân biệt scope lặp và scope sai thứ tự, bổ sung reason codes tường minh tại auth boundary.

## 23. Không dùng recorder làm nguồn điều khiển side effect

Trace phải có tính **quan sát**, không thay đổi nghiệp vụ:

- Không đặt `setTimeout` chỉ để log “đúng thứ tự”; thao tác ấy thay đổi scheduler, có thể **che race**.
- Không chờ gửi trace qua network trước khi mở HTTP.
- Không mutate state trong `tap` chẩn đoán.
- Không serialize một payload lớn hoặc gọi `JSON.stringify` trên Store mỗi emission.
- Không giả định console logging là free: log dày có thể làm thay đổi timing và giảm xác suất gặp lỗi.
- Không dùng toàn bộ recorder làm persistence lâu dài hoặc audit của người dùng.

Một kỹ thuật tốt là **rút trace tối thiểu từ instrumentation trong code debug**, rồi dùng test có lịch chính xác để xác nhận. Sau khi fix, có thể bỏ instrumentation tạm hoặc giữ nó ở mức sampling/metadata phù hợp.

## 24. Marble test cho chính sách latest-wins

Để bắt lỗi thứ tự mà không cần mạng thật, dùng `TestScheduler.run`. Dùng nguồn hot cho command và các inner cold streams có lịch rõ ràng:

```ts
// status-concurrency.spec.ts
import { TestScheduler } from 'rxjs/testing';
import { switchMap } from 'rxjs';

function makeScheduler(): TestScheduler {
  return new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });
}

describe('GET latest-wins', () => {
  it('B thay A trước khi A kịp phát result', () => {
    makeScheduler().run(({
      hot, cold, expectObservable, expectSubscriptions,
    }) => {
      const commands$ = hot('-a--b------|', {
        a: 'asset-A',
        b: 'asset-B',
      });
      const requestA$ = cold('-----x|', { x: 'old A' });
      const requestB$ = cold('--y|', { y: 'new B' });

      const result$ = commands$.pipe(
        switchMap(key =>
          key === 'asset-A' ? requestA$ : requestB$
        ),
      );

      expectObservable(result$).toBe('------y----|', {
        y: 'new B',
      });
      expectSubscriptions(requestA$.subscriptions)
        .toBe('-^--!');
      expectSubscriptions(requestB$.subscriptions)
        .toBe('----^--!');
    });
  });
});
```

Đọc timeline:

| Frame | Sự kiện | Hệ quả |
|---:|---|---|
| 1 | Command A | Subscribe A |
| 4 | Command B | Unsubscribe A, subscribe B |
| 6 | A lẽ ra next | Không còn subscriber từ A |
| 6 | B next | Chỉ phát `new B` |
| 11 | Outer complete | `result$` complete |

**Assert cả emission và subscription.** Chỉ nhìn đầu ra `new B` chưa chứng minh A đã được unsubscribe đúng lúc; có thể một source khác vẫn chạy ngầm rồi output bị filter sau đó.

### Một bug tương tự khi dùng `mergeMap`

Thay `switchMap` bằng `mergeMap` trong test trên, output không còn tuân theo expected “chỉ B”. Đó không phải lỗi operator: `mergeMap` có semantics cho phép **nhiều inner cùng tồn tại**. Nó sai **so với hợp đồng latest-wins của feature**, không sai với mọi bài toán.

## 25. Test Scheduler cho Cancel riêng với chuyển query

```ts
import { EMPTY, switchMap } from 'rxjs';

it('user-cancel phải làm inner unsubscribe', () => {
  makeScheduler().run(({
    hot, cold, expectObservable, expectSubscriptions,
  }) => {
    const commands$ = hot('-a--c------|', {
      a: 'load',
      c: 'cancel',
    });
    const request$ = cold('-----x|', { x: 'late' });

    const result$ = commands$.pipe(
      switchMap(command =>
        command === 'cancel' ? EMPTY : request$
      ),
    );

    expectObservable(result$).toBe('-----------|');
    expectSubscriptions(request$.subscriptions).toBe('-^--!');
  });
});
```

Đây là test operator/lifecycle, **không tự kiểm tra state `cancelled`**. Trong workflow đầy đủ, cần thêm reducer test khẳng định `cancelRequested` chuyển phase sang `cancelled`, không phải `error`.

## 26. Test reducer cho callback cũ, không cần chạy Angular

```ts
describe('transitionStatus stale-outcome guard', () => {
  const A: VerifiedScope = { epoch: 7, tenantId: 'T-10' };
  const B: VerifiedScope = { epoch: 8, tenantId: 'T-20' };

  it('không commit r1 sau khi r2 được chấp nhận', () => {
    let state = transitionStatus(initialStatusState, {
      type: 'scopeChanged', epoch: 7, scope: A,
    });
    state = transitionStatus(state, {
      type: 'loadRequested', epoch: 7,
      requestId: 'r1', equipmentId: 'E-14',
    });
    state = transitionStatus(state, {
      type: 'loadRequested', epoch: 7,
      requestId: 'r2', equipmentId: 'E-31',
    });
    state = transitionStatus(state, {
      type: 'loadSucceeded', epoch: 7,
      requestId: 'r2', data: e31,
    });

    const beforeLate = state;
    const afterLate = transitionStatus(state, {
      type: 'loadSucceeded', epoch: 7,
      requestId: 'r1', data: e14,
    });
    expect(afterLate).toBe(beforeLate);
    expect(afterLate.phase.kind).toBe('success');
    if (afterLate.phase.kind === 'success') {
      expect(afterLate.phase.equipmentId).toBe('E-31');
    }
  });

  it('không commit response A dưới epoch B', () => {
    let state = transitionStatus(initialStatusState, {
      type: 'scopeChanged', epoch: 7, scope: A,
    });
    state = transitionStatus(state, {
      type: 'loadRequested', epoch: 7,
      requestId: 'r1', equipmentId: 'E-14',
    });
    state = transitionStatus(state, {
      type: 'scopeChanged', epoch: 8, scope: B,
    });
    const beforeLate = state;
    const afterLate = transitionStatus(state, {
      type: 'loadSucceeded', epoch: 7,
      requestId: 'r1', data: e14,
    });
    expect(afterLate).toBe(beforeLate);
    expect(afterLate.phase.kind).toBe('idle');
    expect(afterLate.scope?.tenantId).toBe('T-20');
  });

  it('cancel rồi success cũ phải giữ cancelled', () => {
    let state = transitionStatus(initialStatusState, {
      type: 'scopeChanged', epoch: 7, scope: A,
    });
    state = transitionStatus(state, {
      type: 'loadRequested', epoch: 7,
      requestId: 'r1', equipmentId: 'E-14',
    });
    state = transitionStatus(state, {
      type: 'cancelRequested', epoch: 7, requestId: 'r1',
    });
    const cancelled = state;
    state = transitionStatus(state, {
      type: 'loadSucceeded', epoch: 7,
      requestId: 'r1', data: e14,
    });
    expect(state).toBe(cancelled);
    expect(state.phase.kind).toBe('cancelled');
  });
});
```

Test này có thể tiêm trực tiếp outcome cũ dù request HTTP tương ứng đã bị unsubscribe. Đây là **feature-level correctness**: bất kể outcome đến từ HTTP, Promise, NgRx Effect hay mock callback, reducer đều phải từ chối kết quả không còn hiện hành.

## 27. Thiết lập TestBed cho integration test HTTP và trace

Tạo một test suite sử dụng **facade thật + HTTP testing + auth snapshot giả**, không mock phương thức `load`.

```ts
// equipment-status.facade.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { BehaviorSubject } from 'rxjs';

const statusA: EquipmentStatus = {
  tenantId: 'T-10',
  equipmentId: 'E-14',
  availability: 'available',
};
const statusSecond: EquipmentStatus = {
  tenantId: 'T-10',
  equipmentId: 'E-31',
  availability: 'unavailable',
};
const statusB: EquipmentStatus = {
  tenantId: 'T-20',
  equipmentId: 'E-42',
  availability: 'available',
};

describe('EquipmentStatusFacade integration', () => {
  let scopeSource: BehaviorSubject<ScopeSnapshot>;
  let facade: EquipmentStatusFacade;
  let trace: BoundedTraceRecorder;
  let http: HttpTestingController;

  beforeEach(() => {
    scopeSource = new BehaviorSubject<ScopeSnapshot>({
      epoch: 0, scope: null,
    });

    TestBed.configureTestingModule({
      providers: [
        EquipmentStatusFacade,
        BoundedTraceRecorder,
        EquipmentStatusApi,
        provideHttpClient(),
        provideHttpClientTesting(),
        {
          provide: VERIFIED_SCOPE$,
          useValue: scopeSource.asObservable(),
        },
        {
          provide: TRACE_CLOCK,
          useValue: { now: () => 100 },
        },
      ],
    });
    facade = TestBed.inject(EquipmentStatusFacade);
    trace = TestBed.inject(BoundedTraceRecorder);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    // Những test có hủy request đã assert cancelled rõ ràng.
    http.verify({ ignoreCancelled: true });
    scopeSource.complete();
  });

  // Các it(...) từ mục 28–31 đặt trong describe này.
});
```

`TRACE_CLOCK` cố định làm `elapsedMs=0` trong test; đây là chủ đích để test **thứ tự `seq`** mà không phụ thuộc vào thời gian. Khi cần kiểm tra khoảng cách latency, cung cấp clock fake có thể tăng. Test runtime HTTP và state vẫn diễn ra theo hành động `flush` rõ ràng.

## 28. Integration test: GET mới làm GET cũ bị hủy

```ts
it('Load r2 thay r1; trace có teardown r1 trước subscribe r2',
   () => {
  scopeSource.next({
    epoch: 7,
    scope: { epoch: 7, tenantId: 'T-10' },
  });

  facade.load('E-14');
  const first = http.expectOne(
    '/api/tenants/T-10/equipment/E-14/status'
  );
  expect(facade.vm().phase).toBe('loading');
  expect(first.cancelled).toBeFalse();

  facade.load('E-31');
  expect(first.cancelled).toBeTrue();
  const second = http.expectOne(
    '/api/tenants/T-10/equipment/E-31/status'
  );
  second.flush(statusSecond);

  expect(facade.vm().phase).toBe('success');
  expect(facade.vm().equipmentId).toBe('E-31');
  expect(facade.vm().availability).toBe('unavailable');

  const events = trace.snapshot();
  const at = (stage: DiagnosticStage, requestId: string) =>
    events.find(row =>
      row.event === stage && row.requestId === requestId
    )?.seq ?? -1;

  expect(at('http.teardown', 'r1')).toBeGreaterThan(0);
  expect(at('http.subscribed', 'r2'))
    .toBeGreaterThan(at('http.teardown', 'r1'));
  expect(events.some(row =>
    row.event === 'state.committed'
    && row.requestId === 'r1'
    && row.phase === 'success'
  )).toBeFalse();

  const teardown = events.find(row =>
    row.event === 'http.teardown'
    && row.requestId === 'r1'
  );
  expect(teardown?.teardownReason)
    .toBe('unsubscribed-before-terminal');
});
```

Đây là test **ca đã sửa**. Không `flush` r1 sau khi `first.cancelled === true` để giả lập một response mà HttpClient không deliver tới subscription cũ. Nếu muốn kiểm chứng một outcome đến từ đường callback khác vẫn bị từ chối, dùng reducer test mục 26.

## 29. Integration test: Cancel và 503 có hai trace khác nhau

```ts
it('user Cancel: state cancelled và HTTP teardown', () => {
  scopeSource.next({
    epoch: 7,
    scope: { epoch: 7, tenantId: 'T-10' },
  });
  facade.load('E-14');
  const pending = http.expectOne(
    '/api/tenants/T-10/equipment/E-14/status'
  );

  facade.cancel();
  expect(pending.cancelled).toBeTrue();
  expect(facade.vm().phase).toBe('cancelled');

  const rows = trace.snapshot();
  expect(rows.some(row =>
    row.event === 'state.committed'
    && row.phase === 'cancelled'
  )).toBeTrue();
  expect(rows.some(row =>
    row.event === 'http.teardown'
    && row.teardownReason === 'unsubscribed-before-terminal'
  )).toBeTrue();
});

it('HTTP 503: state error, teardownReason errored, Retry hoạt động',
   () => {
  scopeSource.next({
    epoch: 7,
    scope: { epoch: 7, tenantId: 'T-10' },
  });
  facade.load('E-14');
  http.expectOne('/api/tenants/T-10/equipment/E-14/status')
    .flush({ message: 'offline' }, {
      status: 503,
      statusText: 'Service Unavailable',
    });

  expect(facade.vm().phase).toBe('error');
  expect(facade.vm().canRetry).toBeTrue();
  expect(trace.snapshot().some(row =>
    row.event === 'http.teardown'
    && row.teardownReason === 'errored'
  )).toBeTrue();

  facade.retry();
  http.expectOne('/api/tenants/T-10/equipment/E-14/status')
    .flush(statusA);
  expect(facade.vm().phase).toBe('success');
});
```

Ở cả Cancel và HTTP error, `finalize` chạy. Nhưng **reason code khác nhau** nhờ recorder theo dõi `tap({error,complete})` của inner upstream. Vì vậy chỉ đếm `finalize` để tính “số Cancel do user” là sai.

## 30. Integration test: response sai tenant và đổi scope khi pending

```ts
it('JSON HTTP 200 sai tenant không được commit success', () => {
  scopeSource.next({
    epoch: 7,
    scope: { epoch: 7, tenantId: 'T-10' },
  });
  facade.load('E-14');
  http.expectOne('/api/tenants/T-10/equipment/E-14/status')
    .flush({ ...statusA, tenantId: 'T-20' });

  expect(facade.vm().phase).toBe('error');
  expect(facade.vm().availability).toBeNull();
});

it('epoch8/T-20 loại kết quả GET của epoch7/T-10', () => {
  scopeSource.next({
    epoch: 7,
    scope: { epoch: 7, tenantId: 'T-10' },
  });
  facade.load('E-14');
  const first = http.expectOne(
    '/api/tenants/T-10/equipment/E-14/status'
  );

  scopeSource.next({
    epoch: 8,
    scope: { epoch: 8, tenantId: 'T-20' },
  });
  expect(first.cancelled).toBeTrue();
  expect(facade.vm().phase).toBe('idle');
  expect(facade.vm().scopeEpoch).toBe(8);

  facade.load('E-42');
  http.expectOne('/api/tenants/T-20/equipment/E-42/status')
    .flush(statusB);
  expect(facade.vm().phase).toBe('success');
  expect(facade.vm().equipmentId).toBe('E-42');
  expect(facade.vm().availability).toBe('available');

  const accepted = trace.snapshot()
    .filter(row => row.event === 'state.committed');
  expect(accepted.some(row =>
    row.scopeEpoch === 8
    && row.phase === 'success'
    && row.requestId === 'r1'
  )).toBeFalse();
});
```

**Cẩn thận với request ID:** request sequence trong cùng facade không reset khi đổi scope; sau r1 thuộc epoch7, request mới cho B thường là **r2**, không phải r1. Test cuối khẳng định không có `success(epoch8,r1)`; test UI còn cần xác nhận payload B để loại mọi kết quả A.

## 31. Integration test: destroy owner phải unsubscribe

Nếu facade được provide trong component, `DestroyRef` thuộc injector của component. Khi component bị destroy, các subscriptions được dọn:

```ts
// Test này cần TestBed tạo component có provider facade,
// thay vì TestBed.inject(facade) ở root như mục 27.
const fixture = TestBed.createComponent(EquipmentStatusPanel);
const facade = fixture.debugElement.injector
  .get(EquipmentStatusFacade);
const http = TestBed.inject(HttpTestingController);

scopeSource.next({
  epoch: 7,
  scope: { epoch: 7, tenantId: 'T-10' },
});
facade.load('E-14');
const pending = http.expectOne(
  '/api/tenants/T-10/equipment/E-14/status'
);
fixture.destroy();
expect(pending.cancelled).toBeTrue();
http.verify({ ignoreCancelled: true });
```

Đây là **mẫu test bổ sung** với component `EquipmentStatusPanel` sẽ được khai báo ở mục 34. Không đặt trực tiếp snippet này vào `describe` ở mục 27 vì ở đó facade được provide tại TestBed root injector và destroy một component bất kỳ **không** đồng nghĩa destroy root facade.

## 32. Race có thể do Signal stabilization, không phải HTTP

Angular Signals biểu diễn **snapshot hiện hành**. Nếu một Signal được `set` nhiều lần trước khi ứng dụng ổn định, các effect/Observable cầu nối có thể chỉ quan sát **giá trị cuối** của lượt cập nhật.

```ts
const query = signal('E-14');
query.set('E-31');
query.set('E-42');

// Đọc Signal trực tiếp ở đây cho E-42.
console.log(query());
```

Khi chuyển Signal qua `toObservable`, không được mặc định rằng nó là một hàng đợi phát mọi lần `set`:

```ts
import { toObservable } from '@angular/core/rxjs-interop';

// Đoạn này phải chạy trong Angular injection context.
const query$ = toObservable(query);

// toObservable dùng Angular effect để quan sát Signal.
// Nó phản ánh giá trị sau stabilization, không là event log.
```

Điều quan trọng khi điều tra:

- **State update order**: `query.set(A)`, `query.set(B)`, `query.set(C)`.
- **Observable notification order**: các `next` thực sự xuất hiện từ `toObservable(query)`.
- **HTTP request order**: những `next` nào đi qua `switchMap` và thực sự subscribe GET.

Ba chuỗi không nhất thiết có số lượng phần tử bằng nhau. Nếu mục tiêu là chỉ tìm kiếm theo **query cuối đã ổn định**, việc gộp có thể đúng. Nếu mục tiêu là xử lý **mỗi command**, `Signal → toObservable` không phải event queue thích hợp.

### Một phép đo có thể chạy trong TestBed

```ts
// Test ý nghĩa trạng thái cuối; thời điểm effect có thể khác theo version.
import { Component, signal } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

@Component({
  standalone: true,
  template: `<span>{{ query() }}</span>`,
})
class QueryProbe {
  readonly query = signal('E-14');
  readonly seen: string[] = [];
  readonly query$ = toObservable(this.query);

  constructor() {
    this.query$.pipe(takeUntilDestroyed()).subscribe(
      value => this.seen.push(value),
    );
  }
}

it('đọc giá trị cuối sau khi Angular ổn định', async () => {
  const fixture = TestBed.createComponent(QueryProbe);
  fixture.detectChanges();
  await fixture.whenStable();

  fixture.componentInstance.query.set('E-31');
  fixture.componentInstance.query.set('E-42');
  await fixture.whenStable();
  fixture.detectChanges();

  expect(fixture.componentInstance.query()).toBe('E-42');
  expect(fixture.nativeElement.textContent).toContain('E-42');
  expect(fixture.componentInstance.seen.at(-1)).toBe('E-42');
  fixture.destroy();
});
```

Test **không** assert `seen` có bắt buộc phát `E-31`. Điều đó sẽ biến implementation detail của scheduling thành hợp đồng sai. Khi cần phân tích chi tiết, ghi timeline `Signal set`, `toObservable next`, `HTTP subscribed` ở ba điểm khác nhau; dùng API đồng bộ hóa thích hợp với phiên bản Angular đang chạy (`fixture.whenStable()`, hoặc test utilities tương ứng), không chèn `setTimeout` để đoán.

## 33. Thứ tự `OnPush` render khác thứ tự state commit

Một lần `Signal.set` có thể cập nhật state **đồng bộ**, nhưng DOM được cập nhật trong lượt kiểm tra view của Angular. Vì vậy:

```text
seq=10 state.committed success(r2)
seq=11 test đọc DOM ngay, chưa detectChanges → DOM cũ
seq=12 fixture.detectChanges()/Angular render
seq=13 view.observed success(r2)
```

Nếu tester chỉ thấy DOM cũ ở `seq=11` rồi gọi đó là “HTTP A ghi đè B”, giả thuyết có thể hoàn toàn sai. Tách hai câu hỏi:

1. **Current state có sai không?** Đọc trực tiếp Signal hoặc NgRx selector sau action/outcome.
2. **DOM có sai sau khi view ổn định không?** Dùng `fixture.detectChanges()`/`fixture.whenStable()` ở test hoặc cơ chế render của app.

### Không log DOM từ một lần đọc chưa ổn định rồi gọi là state hiện hành

Trong test, ghi các stage riêng:

```ts
// Trích đoạn minh họa bên trong Angular component test.
expect(facade.vm().phase).toBe('success'); // State hiện hành.
await fixture.whenStable();
fixture.detectChanges();
expect(root.textContent).toContain('E-31'); // Render đã kiểm tra.
```

Nếu state đúng nhưng DOM sai sau stabilization, kiểm tra template binding, `OnPush` dependency, `track` key, stale local field, `AsyncPipe` subscription và view ownership. Đừng sửa `switchMap` khi chứng cứ chỉ ra lỗi nằm ở template.

## 34. Component nhỏ để tái hiện bug ở DOM

```ts
// equipment-status.panel.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
  signal,
} from '@angular/core';

@Component({
  selector: 'app-equipment-status-panel',
  standalone: true,
  providers: [
    EquipmentStatusFacade,
    BoundedTraceRecorder,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section>
      <label for="equipment">Mã thiết bị</label>
      <input
        id="equipment"
        #equipment
        [value]="draftId()"
        (input)="draftId.set(equipment.value)"
      />
      <button type="button" (click)="facade.load(draftId())">
        Tải trạng thái
      </button>

      @if (facade.vm(); as vm) {
        @switch (vm.phase) {
          @case ('idle') {
            <p role="status">Chưa tải.</p>
          }
          @case ('loading') {
            <p role="status">Đang tải {{ vm.equipmentId }}...</p>
            <button type="button" (click)="facade.cancel()">
              Hủy
            </button>
          }
          @case ('success') {
            <p>
              Thiết bị {{ vm.equipmentId }}:
              {{ vm.availability }}
            </p>
          }
          @case ('error') {
            <p role="alert">Không tải được thiết bị.</p>
            <button type="button" (click)="facade.retry()">
              Thử lại
            </button>
          }
          @case ('cancelled') {
            <p role="status">Đã hủy tải.</p>
          }
        }
      }
    </section>
  `,
})
export class EquipmentStatusPanel {
  readonly facade = inject(EquipmentStatusFacade);
  readonly draftId = signal('');
}
```

Component không subscribe HTTP trực tiếp; nó chỉ truyền **intent**, còn facade điều phối side effect. `providers` tại component làm owner dễ teardown. Nếu feature thực có một shell dùng chung nhiều child, provider có thể chuyển lên shell, nhưng test lifecycle phải thay đổi theo owner mới.

## 35. DOM test: bắt đúng trạng thái sau HTTP và logout

```ts
// equipment-status.panel.spec.ts
describe('EquipmentStatusPanel UI reproduction', () => {
  it('r2 success hiển thị E-31 và xóa E-14 sau logout',
     async () => {
    const scopeSource = new BehaviorSubject<ScopeSnapshot>({
      epoch: 0, scope: null,
    });
    TestBed.configureTestingModule({
      imports: [EquipmentStatusPanel],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        {
          provide: VERIFIED_SCOPE$,
          useValue: scopeSource.asObservable(),
        },
      ],
    });

    const fixture = TestBed.createComponent(EquipmentStatusPanel);
    const http = TestBed.inject(HttpTestingController);
    const facade = fixture.debugElement.injector
      .get(EquipmentStatusFacade);
    const root = fixture.nativeElement as HTMLElement;
    fixture.detectChanges();

    scopeSource.next({
      epoch: 7,
      scope: { epoch: 7, tenantId: 'T-10' },
    });

    facade.load('E-14');
    const first = http.expectOne(
      '/api/tenants/T-10/equipment/E-14/status'
    );
    facade.load('E-31');
    expect(first.cancelled).toBeTrue();
    http.expectOne('/api/tenants/T-10/equipment/E-31/status')
      .flush(statusSecond);
    await fixture.whenStable();
    fixture.detectChanges();

    expect(root.textContent).toContain('E-31');
    expect(root.textContent).toContain('unavailable');
    expect(root.textContent).not.toContain('Thiết bị E-14');

    scopeSource.next({ epoch: 8, scope: null });
    await fixture.whenStable();
    fixture.detectChanges();
    expect(root.textContent).toContain('Chưa tải');
    expect(root.textContent).not.toContain('unavailable');

    fixture.destroy();
    http.verify({ ignoreCancelled: true });
    scopeSource.complete();
  });
});
```

Đây là test DOM **có scope reset**. Nó không khẳng định response HTTP A có thể đến sau khi bị unsubscribe rồi đổi state; trường hợp ấy được kiểm tra bằng reducer direct-stale test. Nhưng nó chứng minh thứ người dùng cuối cùng thấy là **E-31** trước logout và **không có dữ liệu cũ** sau logout.

### Không làm lộ dữ liệu bằng trace UI

Trong production, khi ghi `view.observed`, chỉ cần `phase='success'`, `requestId='r2'`, `scopeEpoch=7` và một alias nếu được phép. Không lấy `root.innerHTML` hoặc toàn bộ DOM rồi upload lên telemetry: DOM có thể chứa thông tin người dùng và input nhạy cảm.

## 36. NgRx: Action được gửi không đồng nghĩa reducer đã chấp nhận

NgRx đưa mọi dispatched action vào luồng xử lý, nhưng reducer có thể trả **state cũ** khi action không hợp lệ. Một Effect lắng nghe mọi `loadRequested` rồi `switchMap` ngay có thể vô tình hủy một GET hợp lệ khi nhận **action sai epoch**.

```ts
// Lược đồ vấn đề:
loadRequested(r1, epoch7) → reducer accepted → Effect GET r1
loadRequested(rX, epoch6) → reducer ignored
                           → Effect vẫn thấy action rX
                           → switchMap hủy GET r1  ← SAI
```

Muốn chẩn đoán, instrument:

1. `action.dispatched` (chỉ metadata action).
2. `reducer.accepted/ignored` (so state trước/sau ở điểm đo được phép).
3. `effect.http.subscribed` với `requestId/epoch`.
4. `outcome.dispatched`, `outcome.accepted/ignored`.
5. `selector.emitted`, `view.observed` khi cần.

Không cần log toàn bộ NgRx state hoặc action payload. Một **real Store + Effects test** mới chứng minh action bị reducer bỏ không tạo/hủy request; `MockStore` test đơn lẻ chỉ kiểm tra logic Effect ở một mock snapshot.

### Một hướng thiết kế dễ đo

Với GET latest-wins, Effect có thể quan sát **identity của request `loading` đã vào Store**, thay vì dựa vào mọi command:

```ts
type ActiveRequest = {
  epoch: number;
  requestId: string;
  equipmentId: string;
  tenantId: string;
};

function selectActiveRequest(
  state: StatusFeatureState,
): ActiveRequest | null {
  if (state.scope === null || state.phase.kind !== 'loading') {
    return null;
  }
  return {
    epoch: state.epoch,
    requestId: state.phase.requestId,
    equipmentId: state.phase.equipmentId,
    tenantId: state.scope.tenantId,
  };
}
```

Khi reducer từ chối action, active request không đổi → Effect không phải hủy GET hiện hành. Khi reducer chuyển sang `cancelled` hoặc `idle`, active request trở thành `null` → Effect có thể unsubscribe. **Cần tránh hai Effect instances hoặc hai HTTP owners**, và test chính sách DI khi route thay đổi.

## 37. Kịch bản race khi retry và khi có request bị lỗi

Một lỗi 503 có thể khiến stream dài hạn dừng nếu `catchError` đặt sai:

```ts
// Chống mẫu:
commands$.pipe(
  switchMap(command => api.lookup(command.scope, command.equipmentId)),
  catchError(() => EMPTY),
);
```

Nếu cả outer stream chuyển sang `EMPTY` sau lỗi, những lệnh Load tiếp theo có thể không còn người nhận. Race khó quan sát lúc này là “sau lần timeout đầu, một số click sau không làm gì”.

Đặt `catchError` **bên trong inner HTTP**:

```ts
commands$.pipe(
  switchMap(command =>
    command.kind === 'stop'
      ? EMPTY
      : api.lookup(command.scope, command.equipmentId).pipe(
          map(data => ({ kind: 'ok' as const, data })),
          catchError(error => of({
            kind: 'failed' as const,
            code: statusErrorCode(error),
          })),
        )
  ),
);
```

Test tối thiểu: GET A trả 503, state error, user nhấn Retry tạo r2, GET r2 trả success. Trace phải có `http.error r1`, `state.committed error(r1)`, `intent.accepted r2`, `state.committed success(r2)`. Không gọi thao tác retry là một phần của request r1: với GET nó là **một lượt thực thi mới**.

## 38. “Heisenbug”: instrumentation có thể thay đổi xác suất lỗi

Race timing-sensitive đôi khi biến mất khi mở DevTools, bật breakpoint hoặc log nhiều dữ liệu. Nguyên nhân có thể là:

- `console.log` và `JSON.stringify` payload lớn làm chậm main thread.
- Browser DevTools throttling khiến thứ tự response khác.
- Breakpoint giữ một task lại, làm Promise/microtask chạy ở thời điểm khác.
- Test dùng `fakeAsync` hoặc zone khác với production.
- Tab background làm browser throttle timers.
- Build dev/prod khác nhau về change detection scheduling và debug checks.

### Cách giảm tác động của phép đo

1. Đặt **ít điểm instrument có ý nghĩa** thay vì log mọi emission.
2. Giới hạn trace trong ring buffer, export **khi lỗi xuất hiện**.
3. Không sửa scheduler, không thêm `delay` chỉ để debug.
4. Dùng fake API/virtual time tạo lịch tất định thay vì cố tái hiện bằng network throttle.
5. Chạy lại một test không bật instrumentation sau khi đã sửa, để chắc không chỉ “hết lỗi vì log”.
6. Khi cần đo performance, sử dụng công cụ profiler phù hợp và ghi rõ **điều kiện đo**, không xem trace debug là benchmark.

**Một race không tái hiện khi bật log vẫn có thể là race thật.** Hãy tìm một schedule tối thiểu có thể điều khiển, không dừng ở “không thấy nữa”.

## 39. Ma trận interleaving cần thu thập trước khi khẳng định đã sửa

Không nhất thiết chạy mọi tổ hợp vô hạn. Hãy chọn các lịch rủi ro cao:

| Mã | Lịch sự kiện | Kỳ vọng | Test trọng tâm |
|---|---|---|---|
| R01 | A bắt đầu → A success | Hiện A | Basic success |
| R02 | A bắt đầu → B bắt đầu → B success | Chỉ B | Latest wins |
| R03 | A bắt đầu → B bắt đầu → A kết quả muộn | Không commit A | Stale guard |
| R04 | A bắt đầu → user Cancel → A outcome cũ | `cancelled`, không success | Cancel + reducer |
| R05 | A bắt đầu → logout epoch8 | `idle`, không data A | Scope + HTTP cancel |
| R06 | A bắt đầu → tenant B epoch8 → A outcome cũ | B không thấy A | Auth isolation |
| R07 | A success epoch7 → B epoch8 → A epoch9 | Tải A mới, không replay A cũ | Cache/epoch |
| R08 | A 503 → Retry r2 → success | Stream tiếp tục | Error recovery |
| R09 | A 404 | `error/NOT_FOUND` | HTTP parser/policy |
| R10 | A HTTP 200, JSON sai tenant | `error/INVALID_RESPONSE` | Runtime contract |
| R11 | Hai lần Load cùng E-14 | Request mới thắng request cũ | Request ID, không chỉ query |
| R12 | Component destroy khi GET pending | Unsubscribe GET client | `DestroyRef` |
| R13 | `signal.set(A)`, `set(B)` trước stabilization | Snapshot cuối hợp lệ, không giả event log | Signals |
| R14 | NgRx action sai epoch khi GET hợp lệ pending | Không hủy GET hợp lệ | Real Store/Effects |
| R15 | Response đã commit, DOM chưa detectChanges | State đúng; DOM đúng sau render | `OnPush` |
| R16 | Tab chuyển background hoặc network throttle | Không sai result identity | Resilience |

### Các biến độc lập đáng theo dõi

- Thứ tự response A/B: A trước B, B trước A, A lỗi, B lỗi.
- Auth: không đổi scope, logout, A→B, A→B→A.
- Intent: Load, Cancel, Retry, double-click, query giống nhau lặp.
- Vòng đời: component active, component destroyed, root owner vẫn active.
- Render: trước stabilization, sau stabilization, zoned/zoneless tùy cấu hình.
- Cache: cold GET, shared request, replay sau complete, invalidation khi scope đổi.

**Không chạy tổ hợp tàn bạo không mục đích.** Bắt đầu bằng lịch tái hiện thực tế, sau đó thêm những biến thể mà cùng root cause có thể làm sai.

## 40. Thu nhỏ lỗi bằng “delta debugging”

Một issue thực tế có thể mô tả 20 thao tác: login, mở dashboard, đổi tab, lọc theo giá, thay tenant, quay lại danh sách, nhấn Refresh. Để tạo regression test:

1. **Giữ lại kết quả sai và oracle**: E-14 cũ ghi đè E-31 mới.
2. Bỏ thao tác không đổi state liên quan, kiểm tra lỗi còn không.
3. Bỏ animation, routing, những component không sở hữu request.
4. Thay backend bằng **hai HTTP requests có `flush` chủ động**.
5. Giữ lại duy nhất thứ tự A→B→B trả→A trả.
6. Nếu lỗi biến mất khi bỏ auth, thêm lại scope/epoch và kiểm tra A→B.
7. Nếu reducer test vẫn sai, sửa logic ở reducer; nếu reducer đúng nhưng integration sai, kiểm tra operator/lifetime.
8. Khi có test tối thiểu đỏ ổn định, sửa và chạy lại cùng test.

### Ví dụ giảm từ 20 bước xuống 4 bước

```text
Trước:
  Login → mở sidebar → sửa filter → đi tới route khác
  → quay lại → đổi tenant → search → sửa query
  → click Refresh → mạng chậm → UI hiện kết quả cũ.

Sau:
  scope T-10/epoch7
  Load E-14 (r1)
  Load E-31 (r2)
  B trả trước A
  → r1 không được ghi đè r2.
```

Nếu lịch sau **không tái hiện**, đừng tự khẳng định đã tìm đúng nguyên nhân. Có thể bug phụ thuộc route reuse, auth switch, cache root hoặc bridge Signal; thêm lại từng yếu tố cho tới khi tìm được **điều kiện cần**.

## 41. Các bằng chứng giúp phân biệt nhóm nguyên nhân

| Bằng chứng trong trace | Nguyên nhân nên kiểm tra | Không vội kết luận |
|---|---|---|
| R1/R2 đều HTTP active | `mergeMap`/subscribe độc lập | “Backend trả sai” |
| R1 teardown trước r2 subscribe | `switchMap` đúng, xem stale callback khác | “Không hủy được GET” |
| R1 outcome đến sau r2 nhưng state giữ nguyên | Reducer guard đúng | “DOM nhảy do race request” |
| State `success(r2)`, DOM vẫn E-14 sau ổn định | Binding/local cache/OnPush | “RxJS không cancel” |
| `signal.set` nhiều nhưng `toObservable` chỉ phát cuối | Stabilization semantics | “Mất HTTP response” |
| Event HTTP success đúng tenant nhưng parser lỗi | Contract mismatch/schema | “Thứ tự response gây ra” |
| Auth epoch8 đã được commit nhưng success epoch7 xuất hiện | Guard/cached data owner | “Chỉ cần debounce” |
| Một action tạo hai `http.subscribed` | Hai Effect instances hoặc hai pipelines | “HTTP tự retry” |
| Sau 503 không còn `http.subscribed` khi Retry | Outer stream complete/owner destroyed | “Mạng vẫn lỗi” |
| DevTools bật thì lỗi biến mất | Heisenbug/timing-sensitive | “Lỗi đã hết” |

**Phân lớp chứng cứ:** state trace → subscription trace → HTTP trace → DOM. Nếu một lớp đã xác minh đúng, chuyển sự chú ý đến ranh giới kế tiếp thay vì liên tục thay operator ở lớp trước.

## 42. “Đã sửa” phải chứng minh điều không được xảy ra

Một test chỉ assert `success E-31` ngay sau response B chưa đủ: A có thể vẫn hoàn tất và ghi đè sau đó.

Regression test nên có:

1. **Positive:** GET B được subscribe; B result được commit; VM/DOM hiện B.
2. **Negative:** GET A bị unsubscribe **hoặc** outcome A bị guard bỏ; không có `state.committed success(r1)` sau r2.
3. **Scope:** khi epoch đổi, data cũ bị reset và old outcome không được chấp nhận.
4. **Lifecycle:** destroy owner không còn subscription GET không cần thiết.
5. **Recovery:** HTTP error không giết command stream, Retry vẫn chạy.

### Một assertion kết hợp

```ts
const phases = recorder.snapshot()
  .filter(row => row.event === 'state.committed')
  .map(row => ({
    phase: row.phase,
    requestId: row.requestId,
    epoch: row.scopeEpoch,
  }));

expect(phases).toContain(jasmine.objectContaining({
  phase: 'success',
  requestId: 'r2',
  epoch: 7,
}));
expect(phases).not.toContain(jasmine.objectContaining({
  phase: 'success',
  requestId: 'r1',
  epoch: 7,
}));
```

Đoạn test này nằm trong **môi trường có biến `recorder` do test thiết lập**; không phải lệnh chạy độc lập. Lưu ý khi dùng Jasmine `toContain(jasmine.objectContaining(...))`, các phiên bản matcher khác nhau có thể yêu cầu cách viết `some(row => ...)` để so khớp object. Trong test quan trọng nhất, `some` với ba trường cụ thể là cách ít phụ thuộc matcher.

## 43. Đo hiệu năng mà không làm sai kết luận về race

Race và performance liên quan nhưng không đồng nhất. Có thể đo:

- **Time to first loading:** từ accepted intent đến state loading.
- **Network wait:** từ HTTP subscribe đến next/error.
- **Commit latency:** từ response đã parse đến state committed.
- **Render latency:** từ state committed đến DOM observed sau render.
- **Cancelled upstream count:** GET đã unsubscribe trước terminal.
- **Stale outcome rejected count:** kết quả bị guard từ chối.

Nhưng không dùng những số đo này thay cho correctness oracle. Một `commit latency = 0.1 ms` vẫn sai nếu commit thuộc tenant cũ.

### Dùng công cụ Performance khi cần

Trong môi trường browser được cho phép, có thể dùng `performance.mark()/measure()` hoặc Performance panel để quan sát khoảng thời gian. Nhưng:

- Không gửi resource URL/query private vào tên mark.
- Dọn marks/measures khi không cần.
- Phân biệt **thời gian mạng** và **thời gian từ response đến render**.
- Ghi rõ tác động của `OnPush`/`AsyncPipe`/Signals scheduler khi so dev và prod.
- Không dùng số đo không có cùng clock origin để sắp thứ tự event cross-process.

```ts
// Minh họa với tên mark không chứa dữ liệu private.
performance.mark('equipment-load-start');
// ...sau khi state success được commit:
performance.mark('equipment-load-commit');
performance.measure(
  'equipment-load-to-commit',
  'equipment-load-start',
  'equipment-load-commit',
);
performance.clearMarks('equipment-load-start');
performance.clearMarks('equipment-load-commit');
performance.clearMeasures('equipment-load-to-commit');
```

Với nhiều requests song song, tên mark phải có **alias/correlation key riêng cho mỗi request** để tránh ghi đè mốc. Code trên chỉ minh họa một request, không phải một trace multi-request hoàn chỉnh.

## 44. SSR, hydration, cache và scope khiến race rộng hơn một component

Một kết quả cũ có thể đến từ:

- Root service giữ `shareReplay` cache đã complete từ tenant trước.
- NgRx slice không reset khi logout/switch tenant.
- `toSignal` được tạo trong singleton vẫn giữ subscription.
- Router reuse kéo dài đời component/route providers.
- SSR giữ cache ở biến module/process thay vì request-scoped.
- Hydration đưa data đã serialize từ server vào client trong phiên khác.

Trong trường hợp ấy, HTTP client của component mới có thể **không gửi request nào** nhưng UI vẫn hiện data cũ. Trace “không thấy `http.subscribed`” là manh mối quan trọng: hãy tìm **cache owner**, không bọc thêm `switchMap` ở UI.

### Checklist SSR

1. Cache/tracing recorder thuộc **SSR request injector** hay process-global singleton?
2. Có log/trace của user A xuất hiện trong response HTML hoặc hydration của B không?
3. Có `TransferState` private cần key/validation theo verified scope không?
4. Có một `traceId` được tái dùng giữa nhiều HTTP requests không?
5. Có test hai SSR requests của hai users trên cùng process không?

Không mặc định `providedIn:'root'` luôn là một process singleton trong mọi cấu hình SSR, nhưng **cũng không giả định mọi cache module-level đều request-scoped**. Cần kiểm tra bootstrap/render thực tế. Tracing phải không trở thành nguồn rò dữ liệu mới.

## 45. Trace trong production: lấy đủ chứng cứ nhưng giới hạn rủi ro

Một chiến lược an toàn tương đối:

1. **Feature flag hoặc sampling** có phê duyệt để bật cho một nhóm nhỏ.
2. **Ring buffer có giới hạn**, ví dụ 400 dòng như bài.
3. **Chỉ metadata allowlist**: phase, event, request ID, epoch, reason code, resource alias được duyệt.
4. **Không thu secrets/payload**, không log PII vào query/url.
5. **Thời hạn lưu rõ** và đường export qua kênh nội bộ có quyền.
6. **Xóa buffer khi session logout** nếu chính sách cần; không giữ trace riêng tư xuyên phiên.
7. **Không chặn UI hoặc network** để chờ gửi trace.
8. **Giới hạn kích thước và tốc độ** để instrumentation không tạo thêm performance bug.
9. **Kiểm thử redaction** bằng dữ liệu giả cố tình có token/header rồi assert output không chứa chúng.
10. **Tắt hoặc giảm telemetry** sau khi đã có regression test tất định.

### Vì sao không upload toàn NgRx State?

Một Store có thể chứa profile, thông tin thanh toán, quyền tenant, dữ liệu hợp đồng. Replay/DevTools snapshot không phải một bản ghi chẩn đoán được phép tự động gửi đi. Chỉ trích xuất **các field có trong schema trace allowlist**; nếu muốn audit hoặc lưu hành vi nhạy cảm, cần quy trình bảo mật khác.

## 46. Báo cáo sự cố: mẫu mà người khác có thể tái hiện

Sau khi thu thập chứng cứ, viết thành một tài liệu nhỏ:

```text
INCIDENT: RACE-EQUIPMENT-01
Feature: EquipmentStatusPanel, GET availability
Version: Angular/RxJS/NgRx phiên bản dự án tại commit <hash>
Observed in: Browser X / build Y / mode Z
Initial:
  verified tenant: T-10, epoch7 (fixture, không phải user thật)
  state: idle; no in-flight GET
Schedule:
  seq 01: Load E-14, request r1
  seq 02: Load E-31, request r2, r1 còn pending
  seq 03: Complete r2 → unavailable
  seq 04: Complete r1 → available (buggy implementation)
Expected:
  State/DOM vẫn hiển thị E-31/unavailable; r1 không được commit.
Observed:
  State/DOM chuyển lại E-14/available.
Suspected boundary:
  Two independent subscribe() callbacks without request guard.
Evidence:
  Sanitized trace rows seq/request/epoch, HTTP test reproduction
Minimal test:
  Start r1; start r2; flush r2; flush r1; assert r2 remains.
Fix acceptance:
  switchMap GET + reducer epoch/requestId guard; no stale commit.
Non-goals:
  Không kết luận backend rollback hay có giao dịch thuê.
```

Thay `<hash>` bằng commit/build định danh thực tế trong báo cáo của dự án; bài này không có sẵn một mã commit thực. Không đưa token/cookie hoặc data user thật vào phần Evidence.

### Ba vật chứng hữu ích nhất

- **Một timeline đã ẩn danh** thể hiện thứ tự accepted intent, HTTP lifecycle, state commit.
- **Một test đỏ trước fix, xanh sau fix**, không dùng timeout mạng thật.
- **Một giải thích ngắn về cơ chế**: “r1 được ghi đè vì thiếu identity guard” thay vì “đã thêm `debounceTime` nên hết”.

## 47. Checklist trước khi đóng một issue race condition

| Hạng mục | Điều kiện đạt | Bằng chứng |
|---|---|---|
| Oracle | Viết rõ cái gì phải/không được xảy ra | C1–C6 |
| Điều kiện ban đầu | Cùng scope, state, owner, version | Fixture và setup |
| Lịch tái hiện | Có ít nhất một interleaving cụ thể | A→B→B trả→A trả |
| Correlation | Mỗi request có ID, epoch, trace ID | Trace schema |
| Lifecycle | Biết subscribe, next, error, complete, teardown | Trace/expectSubscriptions |
| Commit guard | Stale request không sửa state | Reducer direct-event test |
| HTTP cancellation | GET cũ bị unsubscribe khi latest wins | `TestRequest.cancelled` |
| Scope isolation | A→B không replay A | Test auth switch |
| Signals | Không nhầm stabilization với event loss | Test after stability |
| NgRx | Action bị bỏ không kích hoạt side effect sai | Real Store/Effects |
| DOM | State và view đều đúng sau render | OnPush integration |
| Error recovery | 503 rồi retry còn hoạt động | Inner catchError test |
| DI lifecycle | Component destroy dọn GET theo owner | DestroyRef test |
| Data privacy | Trace không chứa secrets/raw payload | Redaction test |
| Regressions | Test đỏ trước fix, xanh sau fix | CI artifact |
| Trade-off | Không đổi sai policy POST/GET | Design note |

**Không bắt buộc mọi feature dùng cả Signals lẫn NgRx**. Chỉ kiểm tra công nghệ thực tế có trong đường dữ liệu của feature ấy. Đừng tạo một bộ test trùng lặp cho một subsystem không tồn tại chỉ để đánh dấu checklist.

### Quy trình phối hợp trong nhóm

1. Người thấy lỗi cung cấp **kết quả quan sát, expected và điều kiện thiết bị/phiên**; không cần tự đoán operator lỗi.
2. Người chẩn đoán tạo trace metadata đã ẩn danh và thử dựng lịch tối thiểu.
3. Người sở hữu state machine xác nhận **request nào có quyền commit**.
4. Người sở hữu data-access xác nhận **subscription/cancellation/HTTP parse**.
5. Người sở hữu UI xác nhận **DOM sau stabilization**, không chỉ state.
6. Reviewer kiểm tra scope và bảo mật, đặc biệt A→B→A và cache.
7. Test được đưa vào regression suite; instrumentation tạm được dọn hoặc giới hạn.

Một root cause được mô tả tốt không nên là “chậm mạng”. Chậm mạng chỉ làm cửa sổ race rộng hơn; **điều kiện sai** là state được ghi bởi một outcome không còn hợp lệ.

## 48. Bài tập thực hành: tự tạo hồ sơ tái hiện

Các câu dưới đây đều dựa vào feature **EquipmentStatusPanel** và mô hình code trong bài. Mỗi kịch bản là **một test độc lập**; không ghép các response của các tenant thành một giao dịch.

### Dữ liệu bài tập

| Ký hiệu | Scope | Request | Response giả |
|---|---|---|---|
| A1 | T-10, epoch7 | `r1` cho E-14 | `available` |
| A2 | T-10, epoch7 | `r2` cho E-31 | `unavailable` |
| B1 | T-20, epoch8 | `r3` cho E-42 | `available` |
| A trở lại | T-10, epoch9 | `r4` cho E-14 | Có thể đã đổi trạng thái |
| Logout | context null, epoch8 trong ca logout riêng | Không GET | Không giữ data A |

`r1…r4` được dùng như định danh **mỗi lượt tải** trong một trace minh họa. Trong test khác, nếu facade được tạo mới, request counter có thể bắt đầu lại; chỉ cần unique trong owner cùng scope và đối chiếu đúng `epoch`.

### Nhóm A — Nhận diện race và viết oracle

1. Mô tả chính xác một race khi r1(E-14) và r2(E-31) chạy chồng lắp, r2 trả trước r1.
2. Vì sao “UI chậm” không đủ để kết luận có race?
3. Viết **expected** và **observed** cho case r1 ghi đè r2.
4. Tạo một lịch chỉ có bốn hành động để tái hiện case A1/A2.
5. Nếu r1/r2 cùng hỏi E-14 nhưng ở hai thời điểm khác nhau, chỉ so `equipmentId` có đủ không?
6. Giải thích vai trò khác nhau của `traceId`, `requestId`, `scopeEpoch` và `queryKey`.
7. Khi auth chuyển A→B rồi quay lại A, vì sao epoch phải tăng?
8. Mô tả một trường hợp nhìn giống race nhưng thực chất là DOM chưa chạy change detection.

### Nhóm B — Thiết kế và phân tích trace

9. Đề xuất schema trace tối thiểu để nối `intent.accepted` → `http.subscribed` → `state.committed`.
10. Vì sao nên có cả `seq` và `elapsedMs`? Trường nào thể hiện thứ tự quan sát trong một recorder?
11. Có thể dùng timestamp browser và server để sắp tất cả event theo một thứ tự chắc chắn không? Vì sao?
12. Ghi một trace cho trường hợp Load A, Load B, A bị unsubscribe, B success.
13. Phân biệt `http.teardown` do complete, error và unsubscribe. `finalize` có cho biết user bấm Cancel không?
14. Một trace có 20 lần `intent.accepted` nhưng 10 lần `http.subscribed`. Nêu hai giả thuyết cần kiểm chứng trước khi gọi là “mất request”.
15. Vì sao không dùng `console.log` nguyên JSON response/token để debug?
16. Khi trace đã đạt 400 dòng, recorder nên làm gì? Nó còn là audit log không?
17. Tại sao bật DevTools hoặc log dày có thể làm lỗi biến mất?

### Nhóm C — Chuyển bug thành test tất định

18. Viết unit test reducer cho r2 success rồi r1 success muộn; assertion quan trọng nhất là gì?
19. Viết marble timeline A frame1, B frame4, A sẽ phát frame6, B phát frame6; emission nào được nhận nếu dùng `switchMap`?
20. Viết `expectSubscriptions` khẳng định r1 unsubscribe ở frame4.
21. Trong `HttpTestingController`, đã thấy `pendingA.cancelled=true`. Có nên `flush` request A để giả một late HTTP next không?
22. Làm thế nào kiểm tra callback đến muộn **mà không cần** flush một request đã cancel?
23. Viết test khi A đang pending rồi auth phát epoch8/T-20. HTTP A và state phải thay đổi thế nào?
24. Viết test sau 503 vẫn Retry được. `catchError` nên ở inner hay outer stream?
25. Khi response status=200 nhưng `tenantId='T-20'` trong request T-10, đây là HTTP success hay feature success?
26. Thế nào là một test DOM `OnPush` đáng tin sau Signal state update?
27. Nếu action NgRx sai epoch bị reducer từ chối nhưng Effect vẫn nhận và `switchMap` hủy GET đúng, instrumentation nên nằm ở những ranh giới nào?

### Nhóm D — Điều tra nâng cao và bảo mật

28. `toObservable(signal)` có bắt buộc phát đủ từng `set` trước stabilization không? Nếu dùng Signal làm command bus sẽ có rủi ro gì?
29. Một user B thấy data A nhưng không có GET mới. Nêu ít nhất ba cache/owner cần kiểm tra.
30. Nếu bug chỉ thấy trên tab background, nên thu thập điều kiện nào và không nên sửa bằng cách gì ngay lập tức?
31. Nếu root `toSignal` vẫn subscribe sau khi component destroy, test lifecycle cần diễn giải thế nào?
32. Vì sao unsubscribe POST không đồng nghĩa backend rollback? Điều đó ảnh hưởng gì đến test race của lệnh tạo đơn thuê?
33. Viết tối thiểu ba điều kiện một production trace phải đáp ứng về dữ liệu cá nhân, giới hạn bộ nhớ và thời gian lưu.
34. Phân biệt `HTTP request count`, `state commit count` và `DOM render count`; vì sao ba số này không bắt buộc bằng nhau?
35. Viết một đoạn incident report 8–12 dòng: điều kiện ban đầu, lịch, expected, observed, chứng cứ, root cause giả định và test regression.

## 49. Đáp án và tiêu chí tự đối chiếu

### A — Oracle và identity (1–8)

1. Race: r1 cho E-14 còn pending; r2 cho E-31 được chấp nhận; r2 trả success rồi r1 đến muộn; code sai cho r1 ghi đè state r2.
2. Chậm chỉ là latency. Race đòi hỏi có **interleaving ảnh hưởng trái hợp đồng** đến kết quả.
3. Expected: chỉ E-31/unavailable được hiển thị sau r2; r1 không được commit. Observed: E-14/available xuất hiện lại sau response r1.
4. `Load E-14 → Load E-31 → flush r2 → flush r1` trong implementation bị lỗi; với implementation đã cancel đúng, dùng reducer test để giả outcome cũ.
5. Không. Hai request cùng query có **request identity khác nhau**; r1 cũ không được ghi đè refresh r2.
6. `traceId` gom log một lần điều tra; `requestId` phân biệt lượt thực thi; `scopeEpoch` phân biệt thế hệ phiên; `queryKey` biểu thị tham số câu hỏi.
7. A→B→A có thể có thay đổi quyền/availability, do đó cùng tenant cũ vẫn là **generation mới**; outcome epoch7 không được vào epoch9.
8. Signal state đã success(r2) nhưng test đọc HTML trước `fixture.detectChanges()/whenStable`; lỗi là thời điểm quan sát view, không nhất thiết HTTP order.

### B — Trace và lifecycle (9–17)

9. Schema tối thiểu: `seq,elapsedMs,event,traceId,requestId,scopeEpoch,phase/reasonCode`; có alias resource nếu cần, không có token hay raw response.
10. `seq` cho **thứ tự trong recorder**, `elapsedMs` cho khoảng thời gian tương đối. Không suy causal order đa process từ hai con số này.
11. Không chắc, vì clock origins/offsets khác nhau; cần correlation và chính sách đồng bộ clock riêng.
12. Ví dụ: `intent r1 → http.subscribe r1 → intent r2 → teardown r1 → subscribe r2 → next r2 → commit success r2`.
13. `finalize` chạy sau complete/error/unsubscribe; cần observer terminal notifications và event business để biết lý do. Không đếm mọi finalize thành user cancel.
14. Có thể bị validation filter, `distinctUntilChanged`, debounce/stabilization, active request gate, hoặc pipeline bị complete do lỗi. Tìm nơi accepted/ignored trước và sau operator.
15. Payload/headers có thể chứa token/PII hoặc data tenant khác; instrumentation còn làm chậm app và thay đổi lịch race.
16. Ring buffer bỏ những dòng cũ vượt giới hạn; nó không phải event store/audit có độ bền, không đảm bảo giữ toàn lịch sử.
17. Log/breakpoint làm đổi scheduler/latency, thay thứ tự response hoặc giảm xác suất trúng cửa sổ race.

### C — Tests tất định (18–27)

18. Sau success r2, inject `loadSucceeded(r1)` và `expect(after).toBe(before)`; vẫn là E-31, không có commit r1.
19. Chỉ B phát tại frame6. A đã bị `switchMap` unsubscribe ở frame4.
20. Với source A subscribe frame1, unsubscribe frame4: marble `'-^--!'`. Với B frame4→frame7: `'----^--!'`.
21. Không. Một `TestRequest` đã cancel không phải đường truyền next hợp lệ đến HttpClient subscriber cũ.
22. Dùng reducer test với event stale, hoặc fake SDK/callback kiểm tra guard ngay trước commit.
23. Khi epoch8/T-20 được xác minh, state về `idle`, xóa payload A; GET A bị unsubscribe nếu thuộc owner đang active; outcome epoch7 bị guard loại.
24. `catchError` ở **inner HTTP**; lỗi 503 thành `error` nhưng outer command stream sống, retry r2 mở GET mới rồi thành công.
25. HTTP có thể trả 200, nhưng parser phải từ chối JSON sai tenant: không được commit feature `success`; đi đến `INVALID_RESPONSE`.
26. Assert Signal/state trước, chờ framework ổn định ở boundary phù hợp, chạy `fixture.detectChanges()`, rồi assert DOM sau render; không chỉ ảnh chụp DOM ngay sau event.
27. Đo `action.dispatched`, `reducer.accepted/ignored`, `effect.http.subscribed`, `outcome.dispatched`, `state.committed`. Cần real Store+Effect integration để xác nhận action bị từ chối không hủy GET hợp lệ.

### D — Khó quan sát và quyền dữ liệu (28–35)

28. Không. `toObservable` dựa trên Signal effect/stabilization, có thể chỉ phát giá trị ổn định cuối; dùng làm command queue có thể mất các intent trung gian.
29. Kiểm tra root `shareReplay` HTTP cache, NgRx slice/Entity cache, root `toSignal`/.service Subject, Router reuse và SSR/TransferState nếu có.
30. Ghi browser/throttle/timer mode/tab visibility, HTTP order và scheduler; không thêm `setTimeout` vô căn cứ để “chữa” lỗi.
31. Destroy một child không hủy root owner; phải test `DestroyRef` đúng scope hoặc có auth invalidation/teardown riêng.
32. Client unsubscribe không đảm bảo backend chưa tạo/đã hủy giao dịch. POST cần server idempotency/reconciliation và test nghiệp vụ riêng; không dùng GET latest-wins để kết luận transaction rollback.
33. Metadata allowlist và redaction; ring buffer/max size/sampling; retention/ACL/export được kiểm soát, không lưu secrets hoặc payload private.
34. Có thể hai accepted commands, một HTTP upstream do sharing/filter; hoặc một HTTP result tạo một state commit nhưng nhiều DOM renders. Mỗi lớp có cơ chế scheduling/multicasting riêng.
35. Một incident report đạt phải nói rõ **initial scope**, **A/B schedule**, **observed vs expected**, **trace correlation**, **root-cause hypothesis có kiểm chứng** và **regression test**. Có thể dùng mẫu ở mục 46, không chèn dữ liệu user thật.

## 50. Tổng kết

**Thu thập kịch bản tái hiện race condition** là biến một hiện tượng “thỉnh thoảng lỗi” thành một chuỗi có thể phát lại:

```text
Điều kiện ban đầu
  → Intent được chấp nhận
  → Request/subscription được tạo
  → Các tác vụ chồng lắp
  → Outcome được/không được chấp nhận
  → State commit
  → DOM sau render
  → Invariant được kiểm tra
```

Hãy đo đúng **thứ tự, identity và owner**: `traceId` để nối log, `requestId` cho từng lượt tải, `scopeEpoch` để cách ly phiên, stage/sequence để biết outcome bị bỏ ở đâu. **`switchMap` bảo vệ subscription GET latest-wins**, nhưng reducer/guard vẫn cần thiết để chặn callback hoặc action đến muộn. **Signal stabilization, NgRx Effects và OnPush render** có lịch riêng; không nên diễn giải chúng như một event log đồng bộ duy nhất.

Cuối cùng, mục tiêu không phải tạo nhiều log nhất, mà là **một lịch tối thiểu tái hiện được, một test đỏ trước fix, một regression test xanh sau fix**, và trace đủ chứng cứ nhưng không làm lộ dữ liệu người dùng. Khi có đủ ba điều ấy, một race condition khó quan sát trở thành một lỗi có thể kiểm soát và bảo trì.
