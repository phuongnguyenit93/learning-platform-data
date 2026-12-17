# Xử lý dữ liệu đến từ polling, push và yêu cầu trực tiếp

> **Chương:** Nhất quán dữ liệu  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Một dashboard Angular hiển thị tiến độ xử lý các công việc (job). Ứng dụng nhận dữ liệu từ **ba đường độc lập**: cứ một khoảng thời gian nó **poll** API để bù sự kiện, WebSocket **push** các thay đổi gần thời gian thực, và khi người dùng mở một công việc, component gửi **GET trực tiếp** để tải chi tiết. Các phản hồi **không đến theo thứ tự** mà chúng được khởi tạo:

~~~text
t=00 ms: Poll request được gửi; backend lấy snapshot job J42/rev=7
t=10 ms: WebSocket đẩy J42/rev=9, status=done
t=45 ms: HTTP poll mới trả J42/rev=7
t=60 ms: GET chi tiết cũ trả J42/rev=8

Nếu cứ "response nào về sau thì ghi đè Store":
UI: done(rev9) → running(rev7) → running(rev8)  (SAI)
~~~

Nhìn theo thời gian client, poll ở t=45 và GET ở t=60 **đến sau**, nhưng dữ liệu của chúng **cũ hơn** event push. Ngược lại, push cũng có thể đến trễ hoặc được phát lại sau reconnect. Do đó **thời điểm Observable emit không phải bằng chứng về độ mới của dữ liệu nghiệp vụ**.

Bài học xây dựng một thiết kế mà các nguồn cùng đi qua **một owner cập nhật state**, dùng phiên bản dữ liệu và định danh bối cảnh để quyết định event có được áp dụng hay không. RxJS quản lý *khi nào và bao nhiêu request được chạy*; NgRx reducer giữ *state nào được phép xuất hiện*; Signals/selectors cung cấp ViewModel đồng bộ cho Angular template.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **polling**, **push**, **direct request**, tính mới của response, và server authoritative revision.
2. Giải thích vì sao dùng `merge` các Observables **không tự tạo nhất quán dữ liệu**.
3. Thiết kế hợp đồng API với revision theo entity, cursor tăng dần cho polling, định danh scope/tenant và deletion event.
4. Chuẩn hóa ba nguồn thành các event có type, validation và correlation; chọn duy nhất một chủ sở hữu writable entity state.
5. Viết pure reducer monotonic merge: nhận bản mới, bỏ bản cũ, chống response đến muộn và chống thực thể bị xóa xuất hiện lại.
6. Sử dụng `switchMap` cho GET trực tiếp latest selection, `exhaustMap` cho poll không chồng request, và kết nối push có lifecycle/reconnect rõ.
7. Phân biệt **cursor polling đã xác nhận**, sequence push, `revision` entity và timestamp client; không dùng lẫn.
8. Bảo vệ bối cảnh khi chuyển tenant/user, ngắt WebSocket, lỗi HTTP, xóa entity và refetch.
9. Tạo selectors/`selectSignal` để render loading, stale, offline và consistency warnings mà không nhân đôi entity vào writable Signal.
10. Kiểm thử trace out-of-order, duplicate, tombstone, polling gap, request cancellation, server contract và 10 bài tập có đáp án.

## 1. Ba nguồn dữ liệu: cùng entity, khác đặc tính

| Nguồn | Kích hoạt | Thế mạnh | Rủi ro |
| --- | --- | --- | --- |
| **Polling** | Timer, visibility, reconnect, manual sync | Bù event bị lỡ, kiểm tra trạng thái định kỳ | Lãng phí request, response stale, overlap, giới hạn cursor |
| **Push** | Server phát event WebSocket/SSE | Độ trễ cập nhật thấp | Mất kết nối, duplicate, replay, out-of-order, thiếu event khi offline |
| **Direct request** | Người dùng mở ID/nhấn Reload | Có dữ liệu đúng nhu cầu UI | Race khi đổi selection, GET từ replica/cache cũ, response đến sau push |

Đây không phải ba nguồn sự thật có quyền ngang nhau. Trong thiết kế minh họa, **server là nguồn authoritative**, còn ba phương thức chỉ là **ba kênh quan sát** state từ server. Một event mới hay cũ được đánh giá theo revision do server bảo đảm, không theo nguồn mang nó đến.

### 1.1. Tên nguồn không quyết định quyền ghi đè

Các quy tắc sau **không an toàn**:

~~~text
"Direct GET luôn mới hơn polling."
"Push luôn mới hơn GET."
"Response nào về cuối cùng thì là mới nhất."
"Date.now() của client lớn hơn thì ghi đè."
"WebSocket là realtime nên không bao giờ gửi event cũ."
~~~

Một HTTP GET có thể được phục vụ bởi replica chưa đồng bộ; WebSocket có thể replay event cũ sau reconnect; polling có thể đang xử lý snapshot bắt đầu từ vài giây trước.

Thứ có thể đem so sánh là **revision cùng phạm vi, cùng entity, do server có contract rõ**. Nếu server không có versioning, cần một chiến lược đối soát/canonical fetch hoặc hạn chế bảo đảm nhất quán; không thể dùng RxJS operator để tự tạo phiên bản mà server chưa cung cấp.

### 1.2. Hai loại thời gian khác nhau

- **Thời gian sự kiện nghiệp vụ**: phiên bản/sequence do server cấp khi commit thay đổi.
- **Thời gian quan sát tại client**: khi subscription nhận một giá trị; có thể trễ do cache, network, scheduler.

`receivedAt = Date.now()` có ích để hiển thị “Lần đồng bộ gần đây”, nhưng **không thể dùng làm thứ tự thật** giữa hai payload ở các nguồn khác nhau.

### 1.3. Một update phải có owner duy nhất

Không làm:

~~~ts
// Anti-pattern: ba nơi tự ghi vào ba bản sao state.
poll$.subscribe(jobs => this.jobsSignal.set(jobs));
push$.subscribe(job => this.jobsStore.upsert(job));
detail$.subscribe(job => this.selectedJob.set(job));
~~~

Các bản sao có thể mang revision khác nhau. Thay vào đó:

~~~text
Polling response ───────┐
Push event ─────────────┼─► Actions / validated events
Direct GET ─────────────┘            │
                                    ▼
                        Pure merge reducer (revision/scope)
                                    │
                               NgRx EntityState
                                    │
                        Selectors / read-only Signals
                                    │
                           Components / templates
~~~

## 2. Hợp đồng dữ liệu: phải đủ bằng chứng để so sánh

Trong các ví dụ, dashboard xem job theo **một tenant đang hoạt động**.

### 2.1. Entity và quy tắc version

~~~ts
export type JobStatus =
  | 'queued'
  | 'running'
  | 'done'
  | 'failed';

export interface Job {
  id: string;
  title: string;
  status: JobStatus;
  revision: number;
}
~~~

Server bảo đảm các giả định minh họa:

1. Trong **cùng tenant và cùng logical job generation**, mỗi thay đổi đã commit của job nhận `revision` nguyên an toàn, tăng nghiêm ngặt.
2. DELETE phát event `deleted` mang revision **mới hơn** revision trước đó của job.
3. Không tái sử dụng cùng ID sau deletion mà không có **restore/generation protocol** minh bạch. Bài này **chưa hỗ trợ restore cùng ID**.
4. Push và polling đều có thể cung cấp event đã xác thực cùng revision; direct GET trả snapshot Job có revision theo cùng contract.
5. Dữ liệu đến từ một tenant không được nhập sang entity map của tenant khác.
6. Authorization vẫn được server kiểm tra ở mọi endpoint; mọi thứ trong Store chỉ là cache client.

Nếu server chỉ trả `updatedAt` không bảo đảm unique/monotonic, hoặc nhiều replica có revision không so sánh được, mô hình cần thay bằng server-generated commit version/ETag/generation hoặc giải pháp conflict resolution thích hợp.

### 2.2. Hai dạng event được chia sẻ giữa poll và push

~~~ts
export type JobChange =
  | {
      kind: 'upsert';
      job: Job;
      sequence: number;
    }
  | {
      kind: 'deleted';
      jobId: string;
      revision: number;
      sequence: number;
    };
~~~

`sequence` là số thứ tự **global trong stream thay đổi của tenant**; nó **khác** `job.revision`, vốn chỉ có ý nghĩa khi so sánh các phiên bản **cùng một job**.

Ví dụ:

~~~text
tenant=T1, sequence 101: job A rev3
tenant=T1, sequence 102: job B rev9
tenant=T1, sequence 103: delete A rev4
~~~

Không được so `revision 9 của B` với `revision 4 của A`; chúng là hai entity khác nhau. Ngược lại, `sequence` có thể giúp endpoint polling xác định một đoạn event hoàn chỉnh trên toàn tenant.

### 2.3. Polling theo cursor để bù các sự kiện bị lỡ

API giả định:

~~~text
GET /api/tenants/T1/job-changes?since=100

HTTP 200:
{
  "cursor": 103,
  "changes": [
    { "kind": "upsert",  "sequence": 101, "job": { "id": "A", ..., "revision": 3 } },
    { "kind": "upsert",  "sequence": 102, "job": { "id": "B", ..., "revision": 9 } },
    { "kind": "deleted", "sequence": 103, "jobId": "A", "revision": 4 }
  ]
}
~~~

Đây là **giao ước ví dụ**: server cam kết phản hồi đầy đủ các thay đổi trong đoạn `(since, cursor]`, không bỏ sót, và hỗ trợ cursor còn nằm trong retention. Bài không giả định mọi REST API mặc nhiên hỗ trợ delta cursor.

**Quan trọng:** nếu server không thể replay từ cursor vì event đã hết hạn, API phải báo “cursor expired/gap”; client cần **re-snapshot authoritative có version/cut rõ** chứ không giả vờ rằng không có thay đổi.

### 2.4. Vì sao push không được tự nâng poll cursor?

Giả sử poll cursor đã đối soát là 100. WebSocket vừa nhận sequence 105, nhưng 101–104 có thể đã mất khi kết nối đứt.

~~~text
pollCursor = 100
Push received = 105
Sai: pollCursor = 105 -> bỏ qua 101..104
Đúng: pollCursor vẫn 100; lần polling tiếp theo hỏi since=100
~~~

Push event 105 có thể áp dụng ngay **nếu hợp lệ theo từng entity**, nhưng không chứng minh chuỗi sự kiện 101–104 đã được nhìn thấy. Cursor polling chỉ tiến khi API poll trả một đoạn **đầy đủ và validated**. Có thể xây hệ thống advanced theo contiguous push acknowledgement, nhưng **không** dùng max sequence đã quan sát làm cursor hoàn chỉnh.

### 2.5. Không xóa entity vì vắng mặt trong một poll list

Một endpoint trả danh sách `jobs: Job[]` có thể chỉ chứa job active, một page phân trang hoặc những job có thay đổi. Nếu P42 **không xuất hiện**, không thể mặc định nó đã bị xóa:

~~~text
Poll trả 20 job mới nhất, không có P42.
Điều này không chứng minh DELETE P42 đã xảy ra.
~~~

Trong ví dụ, deletion đi qua event `{kind:'deleted', revision}`. Nếu dùng **full snapshot**, cần hợp đồng rằng snapshot đầy đủ trong phạm vi nào, tại watermark nào, cách xác nhận deletion và phân trang nhất quán ra sao. Không trộn một trang phân trang với toàn bộ entity map rồi remove các ID vắng mặt.

## 3. Thiết kế luồng quan sát và các thứ tự cạnh tranh

~~~mermaid
flowchart LR
  TIMER["Polling timer"] --> P["GET changes since cursor"]
  SOCKET["WebSocket push"] --> V["Parse + validate"]
  UI["Selected job ID"] --> D["GET job by ID"]
  P --> V
  D --> V2["Validate direct response"]
  V --> A["Source-specific Actions"]
  V2 --> A
  A --> R["Reducer monotonic merge"]
  R --> ES["EntityState + tombstones + cursor"]
  ES --> S["Memoized selectors"]
  S --> G["selectSignal / Angular UI"]
~~~

### 3.1. Một dòng thời gian thực tế

~~~text
server job J42:
  rev7 running
  rev8 running (progress changed)
  rev9 done

Client events:
  t10 poll started from cursor200, includes J42/rev7
  t20 direct GET J42 started
  t30 push J42/rev9 arrives
  t40 poll response with rev7 arrives
  t50 direct response with rev8 arrives

Store should stay:
  J42/rev9/done from t30 onward.
~~~

Một cách merge thuần:

~~~ts
function newestJob(
  previous: Job | undefined,
  incoming: Job
): Job {
  if (!previous) return incoming;
  return incoming.revision > previous.revision
    ? incoming
    : previous;
}
~~~

Đây mới là phần lõi cho **upserts trong cùng generation chưa bị xóa**. Production cần thêm scope, runtime validation, tombstone và delete event; phần sau xây đủ các guard ấy.

### 3.2. Kết quả API chưa chắc hợp lệ chỉ vì HTTP 200

Một JSON thiếu `revision` hoặc sai `tenantId` không được vào reducer dưới một type ép buộc. Cần kiểm tra dữ liệu trước action result. Một event cùng ID, cùng revision nhưng khác payload có thể là **mâu thuẫn hợp đồng**, không phải trường hợp “ai đến cuối thắng”.

### 3.3. Không dùng một `switchMap` toàn cục cho cả ba nguồn

Nếu dùng `switchMap` trên dòng đã `merge(pollTrigger$, pushEvent$, directTrigger$)`, mỗi push có thể vô tình hủy một direct GET và mỗi polling tick có thể hủy push connection. Ba kênh có **lifecycle và concurrency khác nhau**:

- Poll: một request cho một scope tại một thời điểm, không overlap.
- Push: connection lâu sống, reconnect và resume/catch-up.
- Direct: GET mới thay GET cũ khi người dùng đổi selection.

Nên tách **producer/Effects** và hợp nhất bằng **quy tắc pure merge của Store**, thay vì coi mọi trigger là cùng một công việc.

## 4. State model: normalized jobs, tombstone, cursor và chi tiết

Ta xây một NgRx feature duy nhất sở hữu dữ liệu Job. Các nguồn chỉ có thể **đề xuất** update qua actions; reducer quyết định cuối cùng.

### 4.1. EntityAdapter và trạng thái bổ sung

~~~ts
// jobs.models.ts
import { EntityState, createEntityAdapter } from '@ngrx/entity';

export interface ActiveScope {
  scopeId: string;
  tenantId: string;
}

export type DetailView =
  | { kind: 'idle' }
  | {
      kind: 'loading';
      jobId: string;
      requestId: string;
    }
  | {
      kind: 'ready';
      jobId: string;
      requestId: string;
    }
  | {
      kind: 'deleted';
      jobId: string;
      requestId: string;
    }
  | {
      kind: 'unavailable';
      jobId: string;
      requestId: string;
      message: string;
    };

export type PollHealth =
  | { kind: 'never' }
  | { kind: 'ok'; receivedAt: number }
  | { kind: 'error'; message: string };

export type PushHealth =
  | { kind: 'disconnected' }
  | { kind: 'connected' }
  | { kind: 'degraded'; message: string }
  | { kind: 'reconnecting'; message: string };

export interface JobsState extends EntityState<Job> {
  scope: ActiveScope | null;
  // Chỉ tăng sau một poll response được validated,
  // KHÔNG tăng dựa trên push.
  pollCursor: number;
  // High-watermark deletion theo job ID.
  tombstones: Readonly<Record<string, number>>;
  details: DetailView;
  poll: PollHealth;
  push: PushHealth;
  // Chỉ để diagnostics, không dùng làm pollCursor.
  maxPushSequenceSeen: number;
}

export const jobsAdapter = createEntityAdapter<Job>({
  selectId: job => job.id
});

export const initialJobsState: JobsState =
  jobsAdapter.getInitialState({
    scope: null,
    pollCursor: 0,
    tombstones: {},
    details: { kind: 'idle' },
    poll: { kind: 'never' },
    push: { kind: 'disconnected' },
    maxPushSequenceSeen: 0
  });
~~~

**Không phải mọi field đều là entity data.** `pollCursor` là trạng thái đồng bộ của protocol; `details` là trạng thái view/request; `tombstones` là bằng chứng xóa; `push` là trạng thái transport. Chúng **không được** trộn thành các thuộc tính `job.isPolling` hay `job.socketConnected`, vì đó không phải sự thật thuộc về từng Job.

### 4.2. Invariant về state

~~~text
I1. state.scope === null ⇒ không có entity của tenant trước.
I2. Mỗi id trong state.ids có state.entities[id] hợp lệ.
I3. state.details.kind === ready
      ⇒ state.entities[state.details.jobId] tồn tại.
I4. Không có ID vừa thuộc tombstones vừa có entity active.
I5. pollCursor không giảm khi vẫn cùng scope.
I6. maxPushSequenceSeen không quyết định pollCursor.
I7. Result mang scopeId khác current scope ⇒ state không đổi.
I8. Entity revision thấp hơn active revision không ghi đè.
I9. Delete revision thấp hơn active revision không remove.
I10. Sau confirmed deletion, direct/poll/push upsert cũ
     không hồi sinh entity nếu chưa có restore protocol.
~~~

Đây là **invariant vận hành** của ví dụ, không phải thuộc tính tự có của EntityAdapter. `getInitialState` giúp giữ shape map; các ràng buộc domain về revision và scope phải được code/test riêng.

### 4.3. Vì sao details giữ requested ID?

Route vẫn có thể là `/jobs/J42` sau khi server xóa J42. Nếu ViewModel chỉ giữ `selectedJobId` rồi truy cập `entities[selectedJobId]!`, UI dễ crash. Union `DetailsView` cho phép:

- `loading(J42,R1)` khi GET pending.
- `ready(J42,R1)` chỉ khi entity có trong map.
- `deleted(J42,R1)` nếu có deletion event confirmed.
- `unavailable(J42,R1)` khi HTTP trả lỗi/404 nhưng chưa có deletion revision.

Một ID trong `deleted` chỉ là **ID người dùng yêu cầu**, không phải reference bắt buộc tồn tại trong map.

### 4.4. Định danh context phải tách tenant và vòng đời

`tenantId='T1'` chỉ định domain; `scopeId='scope-202'` là ID của **lần kích hoạt context hiện hành**. Khi logout rồi login lại tenant T1, phải tạo scope ID mới để response từ session cũ không được phép upsert vào Store mới.

Trong production, tạo scope ID bằng service phù hợp với lifecycle/session; một bộ đếm component reset sau mỗi mount có thể không đủ nếu Store vẫn tồn tại. Ngoài ra, API backend vẫn xác thực tenant/permission, không tin hoàn toàn tenantId trong URL.

## 5. Actions: nguồn dữ liệu có ngữ nghĩa, nhưng chỉ một điểm merge

Mỗi producer có hợp đồng action riêng để debug nguồn, correlation và status. **Cùng payload entity có thể đến qua nhiều nguồn**, nhưng phải được xử lý bởi cùng pure merge helper.

~~~ts
// jobs.actions.ts
import { createAction, props } from '@ngrx/store';

export const scopeActivated = createAction(
  '[Session] Jobs Scope Activated',
  props<{ scopeId: string; tenantId: string }>()
);

export const scopeCleared = createAction(
  '[Session] Jobs Scope Cleared',
  props<{ scopeId: string }>()
);

export const pollBatchArrived = createAction(
  '[Jobs Poll API] Batch Arrived',
  props<{
    scopeId: string;
    requestedCursor: number;
    cursor: number;
    changes: readonly JobChange[];
    receivedAt: number;
  }>()
);

export const pollBatchFailed = createAction(
  '[Jobs Poll API] Batch Failed',
  props<{ scopeId: string; message: string }>()
);

export const pushJobChangeObserved = createAction(
  '[Jobs Push] Change Observed',
  props<{ scopeId: string; change: JobChange }>()
);

export const pushConnected = createAction(
  '[Jobs Push] Connected',
  props<{ scopeId: string }>()
);

export const pushDisconnected = createAction(
  '[Jobs Push] Disconnected',
  props<{ scopeId: string; message: string }>()
);

export const pushIntegrityWarning = createAction(
  '[Jobs Push] Invalid Event',
  props<{ scopeId: string; message: string }>()
);

export const jobDetailsRequested = createAction(
  '[Jobs Details Page] Requested',
  props<{
    scopeId: string;
    jobId: string;
    requestId: string;
  }>()
);

export const jobDetailsClosed = createAction(
  '[Jobs Details Page] Closed',
  props<{ scopeId: string; requestId: string }>()
);

export const jobDirectLoadSucceeded = createAction(
  '[Jobs API] Direct Load Succeeded',
  props<{
    scopeId: string;
    requestId: string;
    job: Job;
  }>()
);

export const jobDirectLoadUnavailable = createAction(
  '[Jobs API] Direct Load Unavailable',
  props<{
    scopeId: string;
    requestId: string;
    jobId: string;
    message: string;
  }>()
);
~~~

### 5.1. Không dispatch riêng một action để cập nhật `count`

`pollBatchArrived` có thể chứa nhiều upsert/delete. Reducer giảm chúng thành một JobsState mới; selector `selectTotalJobs` tự tính số entity active. Không cần:

~~~ts
this.store.dispatch(jobBatchReceived(...));
this.store.dispatch(jobCountRecalculated());
this.store.dispatch(jobLoadingStopped());
this.store.dispatch(jobDetailsRevalidated());
~~~

Những cập nhật được dẫn xuất hoặc thuộc cùng transition nên để reducer/selector xử lý.

### 5.2. Source-specific actions không có nghĩa source-specific state owners

Tên `[Jobs Push] Change Observed` và `[Jobs Poll API] Batch Arrived` khác nhau để biết **sự kiện đã được quan sát ở đâu**. Chúng không được dẫn tới hai dictionary khác nhau cùng giữ `Job`. Một `source='push'` chỉ là metadata chẩn đoán, **không tự tăng quyền ghi đè** so với một poll response có revision cao hơn.

### 5.3. Direct request không phải lúc nào cũng phải ghi đè

HTTP GET một job trả `revision=8` khi Store đã có `revision=9`. Action `jobDirectLoadSucceeded` vẫn là một **HTTP success có thật**, nhưng reducer nên **giữ entity revision9**. “HTTP success” khác “payload được chấp nhận làm phiên bản mới nhất”.

## 6. Runtime parser: dữ liệu bên ngoài chưa phải action typed an toàn

`http.get<Job>()` chỉ gán TypeScript type ở compile time, không biến JSON xấu thành dữ liệu đúng. Mọi producer nên kiểm tra shape, scope và version trước khi dispatch action domain.

### 6.1. Các helper type guard

~~~ts
function isRecord(
  raw: unknown
): raw is Record<string, unknown> {
  return typeof raw === 'object' &&
    raw !== null &&
    !Array.isArray(raw);
}

function safeNonnegativeInteger(value: unknown): value is number {
  return typeof value === 'number' &&
    Number.isSafeInteger(value) &&
    value >= 0;
}

function parseJob(raw: unknown): Job | null {
  if (!isRecord(raw)) return null;

  const id = raw['id'];
  const title = raw['title'];
  const status = raw['status'];
  const revision = raw['revision'];

  if (typeof id !== 'string' || !id.trim() ||
      typeof title !== 'string' ||
      !safeNonnegativeInteger(revision) ||
      (status !== 'queued' &&
       status !== 'running' &&
       status !== 'done' &&
       status !== 'failed')) {
    return null;
  }

  return { id, title, status, revision };
}

function parseJobChange(raw: unknown): JobChange | null {
  if (!isRecord(raw) ||
      !safeNonnegativeInteger(raw['sequence'])) {
    return null;
  }

  if (raw['kind'] === 'upsert') {
    const job = parseJob(raw['job']);
    return job === null
      ? null
      : { kind: 'upsert', sequence: raw['sequence'], job };
  }

  if (raw['kind'] === 'deleted' &&
      typeof raw['jobId'] === 'string' &&
      raw['jobId'].trim() &&
      safeNonnegativeInteger(raw['revision'])) {
    return {
      kind: 'deleted',
      sequence: raw['sequence'],
      jobId: raw['jobId'],
      revision: raw['revision']
    };
  }

  return null;
}
~~~

Với một ứng dụng production, có thể dùng runtime schema library và các quy tắc domain chặt hơn (độ dài, tenant, generation, status transition). Parser ví dụ chỉ đủ cho **các trường thuộc hợp đồng giả định**.

### 6.2. Poll batch phải được kiểm tra nguyên vẹn

~~~ts
export interface PollBatch {
  cursor: number;
  changes: readonly JobChange[];
}

function parsePollBatch(
  raw: unknown,
  requestedCursor: number
): PollBatch | null {
  if (!safeNonnegativeInteger(requestedCursor) ||
      !isRecord(raw) ||
      !safeNonnegativeInteger(raw['cursor']) ||
      raw['cursor'] < requestedCursor ||
      !Array.isArray(raw['changes'])) {
    return null;
  }

  const cursor = raw['cursor'];
  const changes: JobChange[] = [];
  let previousSequence = requestedCursor;

  for (const item of raw['changes']) {
    const change = parseJobChange(item);
    if (!change ||
        change.sequence <= previousSequence ||
        change.sequence > cursor) {
      return null;
    }
    changes.push(change);
    previousSequence = change.sequence;
  }

  return { cursor, changes };
}
~~~

Parser kiểm tra **shape, khoảng sequence và thứ tự** trong mảng. Nó không thể tự chứng minh server đã gửi đủ mọi event trong đoạn, nếu có sequence bị bỏ do lỗi server hoặc retention. **Tính đầy đủ và tính nhất quán snapshot/cursor vẫn là hợp đồng backend**; phía client phải xử lý response gap/expired và chạy integration contract tests.

### 6.3. Không nuốt mất một phần batch rồi vẫn nhảy cursor

Đây là anti-pattern nguy hiểm:

~~~ts
const parsed = raw.changes
  .map(parseJobChange)
  .filter(Boolean);
this.store.dispatch(pollBatchArrived({
  scopeId,
  requestedCursor,
  cursor: raw.cursor,
  changes: parsed,
  receivedAt: Date.now()
}));
~~~

Nếu một deletion event có JSON không hợp lệ bị filter bỏ nhưng cursor vẫn tiến qua sequence của nó, client có thể **không bao giờ nhận lại deletion**. Thiết kế minh họa **từ chối cả batch** khi một item sai, giữ cursor cũ và báo lỗi/đối soát thay vì âm thầm bỏ dữ liệu.

Với push event sai shape, parser có thể bỏ event đó và đánh dấu connection cần đối soát; **không** tự nâng poll cursor từ push. Cách xử lý malformed push phải đảm bảo có đường replay/catch-up, không chỉ ghi log rồi quên.

## 7. Pure merge helper: phiên bản cao hơn thắng, deletion có tombstone

Đây là nơi quyết định **dữ liệu nào được phép trở thành state mới**. Ba producer không dùng `jobsAdapter.upsertOne` trực tiếp từ component hoặc Effect; chúng dispatch action có nghĩa rồi đi qua các helper thuần dưới đây.

### 7.1. Tìm version hiện hành của cùng một ID

~~~ts
function currentRevision(
  state: JobsState,
  jobId: string
): number {
  const active = state.entities[jobId]?.revision ?? -1;
  const deleted = state.tombstones[jobId] ?? -1;
  return Math.max(active, deleted);
}
~~~

Phải phân biệt **revision đã bị xóa** với bản entity active. Nếu deletion revision 10 đã được xác nhận, một GET trả revision 9 không thể upsert lại job.

### 7.2. Merge upsert từ poll, push hoặc direct

~~~ts
function applyJobUpsert(
  state: JobsState,
  incoming: Job
): JobsState {
  if (parseJob(incoming) === null) return state;

  // Contract bài này: ID đã tombstone không được tự
  // restore bằng một GET/upsert bất kỳ.
  if (state.tombstones[incoming.id] !== undefined) {
    return state;
  }

  const previous = state.entities[incoming.id];
  if (previous && incoming.revision <= previous.revision) {
    // Bản cũ hoặc duplicate. Nếu cùng revision nhưng
    // khác payload, xem là protocol conflict cần telemetry,
    // không cho "response đến sau" ghi đè.
    return state;
  }

  const updated = jobsAdapter.upsertOne(incoming, state);
  const details = state.details;

  if (details.kind !== 'idle' &&
      details.jobId === incoming.id &&
      (details.kind === 'loading' ||
       details.kind === 'ready')) {
    // Poll/push có thể cung cấp job khi direct GET
    // còn pending. View chuyển sang ready mà không
    // đợi GET trùng lặp, vì model Job có đủ dữ liệu.
    return {
      ...updated,
      details: {
        kind: 'ready',
        jobId: incoming.id,
        requestId: details.requestId
      }
    };
  }

  return updated;
}
~~~

Tất cả nguồn có cùng một chính sách: **incoming revision phải cao hơn active revision; tombstone chặn upsert cho tới restore protocol riêng**.

Trong hệ thống thật, Job summary từ polling có thể **không đủ fields** của Job detail. Khi đó **không được** dùng một object summary để thay full detail; cần DTO riêng hoặc trường version/partial patch rõ. Ví dụ ở đây chọn cùng một schema Job hoàn chỉnh để tập trung vào consistency.

### 7.3. Merge deletion đã xác nhận

~~~ts
function applyJobDelete(
  state: JobsState,
  jobId: string,
  revision: number
): JobsState {
  if (!jobId.trim() ||
      !safeNonnegativeInteger(revision) ||
      revision <= currentRevision(state, jobId)) {
    return state;
  }

  const withoutEntity = jobsAdapter.removeOne(jobId, state);
  const details = state.details;

  const nextDetails: DetailView =
    details.kind !== 'idle' && details.jobId === jobId
      ? {
          kind: 'deleted',
          jobId,
          requestId: details.requestId
        }
      : details;

  return {
    ...withoutEntity,
    tombstones: {
      ...state.tombstones,
      [jobId]: revision
    },
    details: nextDetails
  };
}
~~~

Một deletion có revision thấp hơn active revision **bị bỏ**, dù event push vừa mới đến. Một confirmed deletion mới hơn sẽ **cùng lúc remove entity, tạo tombstone và chuyển details** nếu đang xem ID đó.

### 7.4. Dispatcher thuần cho sự kiện chung

~~~ts
function applyJobChange(
  state: JobsState,
  change: JobChange
): JobsState {
  const validated = parseJobChange(change);
  if (validated === null) return state;

  return validated.kind === 'upsert'
    ? applyJobUpsert(state, validated.job)
    : applyJobDelete(
        state,
        validated.jobId,
        validated.revision
      );
}
~~~

Một stream event từ polling hay push đều có thể đi qua `applyJobChange`. Sequence phục vụ **catch-up protocol**, còn revision quyết định **chấp nhận cập nhật theo entity**.

### 7.5. Điều gì xảy ra nếu hai payload khác nhau có cùng revision?

Giả sử:

~~~text
Push: J42 rev9 status=done
Poll: J42 rev9 status=running
~~~

Đây là **mâu thuẫn hợp đồng versioning**, vì cùng generation và revision không được đại diện cho hai state khác nhau. Reducer mẫu **giữ bản đang có, không ghi đè bằng bản đến sau**. Production nên ghi metric/consistency warning đã được redact, buộc đối soát qua endpoint authoritative và sửa lỗi server/cache. Không thể quyết định đúng chỉ bằng thứ tự arrival.

## 8. Reducer: hợp nhất dữ liệu và tiến cursor một cách thận trọng

### 8.1. Một reducer cho ba nguồn

~~~ts
// jobs.reducer.ts
import { createReducer, on } from '@ngrx/store';

function isCurrentScope(
  state: JobsState,
  scopeId: string
): boolean {
  return state.scope?.scopeId === scopeId;
}

export const jobsReducer = createReducer(
  initialJobsState,

  on(scopeActivated, (
    state,
    { scopeId, tenantId }
  ): JobsState => {
    if (!scopeId.trim() || !tenantId.trim()) return state;
    if (state.scope?.scopeId === scopeId) return state;

    // Một context mới không được kế thừa entity/cache/ids
    // của context tenant hoặc phiên đăng nhập cũ.
    return {
      ...initialJobsState,
      scope: { scopeId, tenantId }
    };
  }),

  on(scopeCleared, (state, { scopeId }): JobsState =>
    isCurrentScope(state, scopeId)
      ? initialJobsState
      : state
  ),

  on(pollBatchArrived, (
    state,
    { scopeId, requestedCursor, cursor, changes, receivedAt }
  ): JobsState => {
    if (!isCurrentScope(state, scopeId) ||
        requestedCursor !== state.pollCursor ||
        !safeNonnegativeInteger(receivedAt)) {
      return state;
    }

    // Bảo vệ lần nữa tại reducer, kể cả nếu action do
    // nguồn khác dispatch mà không đi qua API parser.
    const batch = parsePollBatch(
      { cursor, changes },
      requestedCursor
    );
    if (!batch) return state;

    let next = state;
    for (const change of batch.changes) {
      next = applyJobChange(next, change);
    }

    return {
      ...next,
      pollCursor: batch.cursor,
      poll: { kind: 'ok', receivedAt }
    };
  }),

  on(pollBatchFailed, (
    state,
    { scopeId, message }
  ): JobsState => (
    isCurrentScope(state, scopeId)
      ? { ...state, poll: { kind: 'error', message } }
      : state
  )),

  on(pushJobChangeObserved, (
    state,
    { scopeId, change }
  ): JobsState => {
    if (!isCurrentScope(state, scopeId)) return state;
    const validated = parseJobChange(change);
    if (!validated) return state;

    const next = applyJobChange(state, validated);
    return {
      ...next,
      maxPushSequenceSeen: Math.max(
        state.maxPushSequenceSeen,
        validated.sequence
      )
      // KHÔNG sửa pollCursor ở đây!
    };
  }),

  on(pushConnected, (
    state,
    { scopeId }
  ): JobsState => (
    isCurrentScope(state, scopeId)
      ? { ...state, push: { kind: 'connected' } }
      : state
  )),

  on(pushDisconnected, (
    state,
    { scopeId, message }
  ): JobsState => (
    isCurrentScope(state, scopeId)
      ? { ...state, push: { kind: 'reconnecting', message } }
      : state
  )),

  on(pushIntegrityWarning, (
    state,
    { scopeId, message }
  ): JobsState => (
    isCurrentScope(state, scopeId)
      ? { ...state, push: { kind: 'degraded', message } }
      : state
  )),

  on(jobDetailsRequested, (
    state,
    { scopeId, jobId, requestId }
  ): JobsState => {
    if (!isCurrentScope(state, scopeId) ||
        !jobId.trim() || !requestId.trim()) {
      return state;
    }

    const details: DetailView =
      state.tombstones[jobId] !== undefined
        ? { kind: 'deleted', jobId, requestId }
        : state.entities[jobId]
          ? { kind: 'ready', jobId, requestId }
          : { kind: 'loading', jobId, requestId };

    return { ...state, details };
  }),

  on(jobDetailsClosed, (
    state,
    { scopeId, requestId }
  ): JobsState => {
    const details = state.details;
    if (!isCurrentScope(state, scopeId) ||
        details.kind === 'idle' ||
        details.requestId !== requestId) {
      return state;
    }
    return { ...state, details: { kind: 'idle' } };
  }),

  on(jobDirectLoadSucceeded, (
    state,
    { scopeId, requestId, job }
  ): JobsState => {
    if (!isCurrentScope(state, scopeId) ||
        parseJob(job) === null) return state;

    const details = state.details;
    if (details.kind === 'idle' ||
        details.requestId !== requestId ||
        details.jobId !== job.id ||
        (details.kind !== 'loading' &&
         details.kind !== 'ready')) {
      return state;
    }

    const next = applyJobUpsert(state, job);
    const resolved = next.entities[job.id];
    return {
      ...next,
      details: resolved
        ? { kind: 'ready', jobId: job.id, requestId }
        : { kind: 'deleted', jobId: job.id, requestId }
    };
  }),

  on(jobDirectLoadUnavailable, (
    state,
    { scopeId, requestId, jobId, message }
  ): JobsState => {
    if (!isCurrentScope(state, scopeId)) return state;
    const details = state.details;
    if (details.kind === 'idle' ||
        details.requestId !== requestId ||
        details.jobId !== jobId ||
        details.kind === 'deleted') {
      return state;
    }

    // Một GET 404/network error không tự chứng minh
    // entity đã bị xóa. Nếu cached entity còn hợp lệ,
    // giữ view ready và không ghi tombstone giả.
    if (state.entities[jobId]) {
      return {
        ...state,
        details: { kind: 'ready', jobId, requestId }
      };
    }

    return {
      ...state,
      details: {
        kind: 'unavailable',
        jobId,
        requestId,
        message
      }
    };
  })
);
~~~

### 8.2. Các bảo vệ trong reducer và lý do

| Guard | Bảo vệ khỏi |
| --- | --- |
| `isCurrentScope` | Response của tenant/session cũ |
| `requestedCursor === state.pollCursor` | Poll response không còn theo đúng cursor đang theo dõi |
| `parsePollBatch` | Bước nhảy cursor qua dữ liệu sai shape/sequence |
| `incoming.revision > cached.revision` | Stale GET, replay push và poll response cũ |
| Tombstone | Entity đã xóa xuất hiện lại từ upsert cũ |
| `details.requestId/jobId` | HTTP của route trước chiếm màn hiện tại |
| Một owner EntityState | Ba nguồn cập nhật chung một model nhất quán |

`pollBatchArrived` áp dụng một mảng thay đổi **trong một reducer transition**, rồi mới ghi `pollCursor`. Nếu batch không hợp lệ, nó trả lại state cũ. Không dispatch một action cập nhật cursor riêng trước khi dữ liệu được merge.

### 8.3. State của direct GET có thể được làm giàu bởi push/poll

Khi `details=loading(J42,R1)` mà push mang Job J42/rev9 trước khi GET R1 hoàn tất, `applyJobUpsert` có thể đưa view sang `ready(J42,R1)` ngay. Khi HTTP R1 trả J42/rev8, reducer vẫn nhận result đúng request R1 nhưng **giữ entity rev9**.

Đó là cách tiếp nhận dữ liệu sớm mà không tạo writable `selectedJob` riêng biệt. Nếu model detail cần những field không có trong push/poll, phải tách `summary` và `detail`, không coi summary như full detail để chuyển ready.

### 8.4. Không có exactly-once delivery mặc định

Reducer chấp nhận **at-least-once events** và xử lý duplicate idempotently bằng revision. Nhưng duplicate action có thể vẫn gây side effects nếu Effects lắng nghe hành động này để gửi HTTP. Vì vậy mỗi đường Effect phải có admission, concurrency và operation ID riêng khi cần; reducer idempotent **không đồng nghĩa server không bị gọi trùng**.

## 9. API adapters: polling và direct GET không biết cách sửa Store

### 9.1. HTTP adapter trả về dữ liệu chưa được tin

~~~ts
// jobs.api.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class JobsApi {
  private readonly http = inject(HttpClient);

  pollChanges(
    tenantId: string,
    sinceCursor: number
  ): Observable<unknown> {
    return this.http.get<unknown>(
      '/api/tenants/' +
      encodeURIComponent(tenantId) +
      '/job-changes',
      { params: { since: String(sinceCursor) } }
    );
  }

  getJob(
    tenantId: string,
    jobId: string
  ): Observable<unknown> {
    return this.http.get<unknown>(
      '/api/tenants/' +
      encodeURIComponent(tenantId) +
      '/jobs/' +
      encodeURIComponent(jobId)
    );
  }
}
~~~

`JobsApi` không dispatch, không `removeOne` và không tự chọn revision winner. Nó là adapter của giao thức HTTP; khi response trở lại, Effect parse/validate rồi phát action có nghĩa.

### 9.2. Adapter cho push stream

~~~ts
// jobs-push.source.ts
import { Observable } from 'rxjs';

export type PushNotification =
  | { kind: 'connected' }
  | { kind: 'disconnected'; message: string }
  | { kind: 'data'; raw: unknown };

export abstract class JobsPushSource {
  abstract observe(
    tenantId: string
  ): Observable<PushNotification>;
}
~~~

Đây là một **dependency boundary**, không phải class socket được triển khai đầy đủ. Ứng dụng cần provide một adapter thực sự, ví dụ:

~~~ts
{
  provide: JobsPushSource,
  useClass: AuthenticatedJobsPushAdapter
}
~~~

`AuthenticatedJobsPushAdapter` là tên minh họa cho implementation do dự án cung cấp; nó cần xử lý **đúng auth context, socket close, reconnect/backoff, server replay và cleanup**, thay vì nối WebSocket toàn cục không phân tenant. Các đoạn code Effects dưới đây giả định dependency ấy đã được provide.

### 9.3. Không bắt đầu cả ba producer từ component theo ba cách khác nhau

Để dễ quản lý lifecycle, một coordinator phát `scopeActivated` khi màn hình/dashboard vào đúng session/tenant; Effects sở hữu timer/socket; một component chi tiết chỉ phát `jobDetailsRequested`. Khi logout/scope không còn, `scopeCleared` làm reset state và hủy producer thuộc scope.

Không để ba components tự `setInterval`, mở socket và gọi HTTP chung mà không có người sở hữu cleanup/correlation.

## 10. Polling Effect: timer + exhaustMap, không chồng GET

### 10.1. Lọc context transitions đã được reducer chấp nhận

Một tác dụng phụ rất dễ bỏ sót: **một action bị reducer từ chối vẫn xuất hiện trong Actions stream**. Nếu scope T1 đang active, action `scopeCleared(scopeId của T0)` đến muộn không được hủy polling T1.

Ta tạo Observable dùng chung cho các Effects:

~~~ts
// Bên trong JobsEffects
private readonly acceptedScopeEvents$ = this.actions$.pipe(
  ofType(scopeActivated, scopeCleared),
  concatLatestFrom(() => this.store.select(selectJobsScope)),
  filter(([action, current]) => {
    if (action.type === scopeActivated.type) {
      return current?.scopeId === action.scopeId;
    }
    // Với action Clear hợp lệ, reducer đã reset scope.
    return current === null;
  }),
  // Không phát lại Activate khi scopeId vẫn là một scope cũ
  // và chưa có Clear/Activate khác xen giữa.
  distinctUntilChanged(([previous], [current]) =>
    previous.type === scopeActivated.type &&
    current.type === scopeActivated.type &&
    previous.scopeId === current.scopeId
  )
);
~~~

`selectJobsScope` là selector ở mục 13. Ví dụ kiểm tra bằng state **sau reducer**: activation hợp lệ đã đặt current scope; clear hợp lệ đã reset về null. Một old clear bị reducer từ chối trong khi T1 active sẽ không đi qua filter này.

Trong implementation nhiều coordinators, một sự kiện Clear có thể cần thêm **generation token** hoặc riêng admission event, đặc biệt nếu nhiều actions đồng thời có cùng ID. Ví dụ chọn scopeId duy nhất theo lần kích hoạt và một owner chịu trách nhiệm phát Activate/Clear.

### 10.2. Poll dùng đúng cursor đã đối soát

~~~ts
// jobs.effects.ts — fragment trong JobsEffects
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { concatLatestFrom } from '@ngrx/operators';
import { Store } from '@ngrx/store';
import {
  catchError,
  distinctUntilChanged,
  EMPTY,
  exhaustMap,
  filter,
  map,
  of,
  switchMap,
  timer
} from 'rxjs';

@Injectable()
export class JobsEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly api = inject(JobsApi);
  private readonly pushSource = inject(JobsPushSource);

  private readonly acceptedScopeEvents$ =
    this.actions$.pipe(
      ofType(scopeActivated, scopeCleared),
      concatLatestFrom(() =>
        this.store.select(selectJobsScope)
      ),
      filter(([action, current]) =>
        action.type === scopeActivated.type
          ? current?.scopeId === action.scopeId
          : current === null
      ),
      // Duplicate Activate của cùng scope không được tự
      // reset timer/socket đang hoạt động.
      distinctUntilChanged(([previous], [current]) =>
        previous.type === scopeActivated.type &&
        current.type === scopeActivated.type &&
        previous.scopeId === current.scopeId
      )
    );

  readonly polling$ = createEffect(() =>
    this.acceptedScopeEvents$.pipe(
      switchMap(([action]) => {
        if (action.type === scopeCleared.type) {
          return EMPTY;
        }

        const { scopeId, tenantId } = action;

        return timer(0, 30_000).pipe(
          concatLatestFrom(() =>
            this.store.select(selectJobsPollCursor)
          ),
          // Một poll pending thì tick kế tiếp bị bỏ.
          exhaustMap(([, requestedCursor]) =>
            this.api.pollChanges(
              tenantId,
              requestedCursor
            ).pipe(
              map(raw => {
                const batch = parsePollBatch(
                  raw,
                  requestedCursor
                );
                if (batch === null) {
                  throw new Error('Invalid polling batch');
                }

                return pollBatchArrived({
                  scopeId,
                  requestedCursor,
                  cursor: batch.cursor,
                  changes: batch.changes,
                  receivedAt: Date.now()
                });
              }),
              catchError(() =>
                of(pollBatchFailed({
                  scopeId,
                  message: 'Không đồng bộ được jobs qua polling.'
                }))
              )
            )
          )
        );
      })
    )
  );

  // Push + direct Effects ở các mục tiếp theo.
}
~~~

### 10.3. Tại sao `exhaustMap` hợp lý cho timer polling?

Giả sử poll t0 chưa xong khi timer t30 giây phát tick mới:

~~~text
t=0s:  GET changes since=100 bắt đầu
t=30s: GET cũ pending → tick bị bỏ (không tạo GET overlap)
t=32s: GET trả cursor=108 → Store merge rồi pollCursor=108
t=60s: GET changes since=108 bắt đầu
~~~

Vì polling là **kiểm tra định kỳ trạng thái**, bỏ một tick khi đang bận thường không làm mất sự kiện nếu endpoint hỗ trợ catch-up từ cursor. Ngược lại, dùng `mergeMap` cho mỗi tick có thể tạo hai HTTP bắt đầu từ **cùng requestedCursor** rồi trả đảo thứ tự, buộc giải quyết phức tạp hơn.

`concatMap` giữ các tick trong queue có thể tạo backlog nếu API quá chậm; `switchMap` từ timer có thể **hủy mãi** một GET chậm trước khi nó hoàn tất, khiến cursor không tiến. `exhaustMap` được chọn ở **scope polling timer**, không phải nguyên tắc cho mọi command.

### 10.4. `catchError` ở trong inner để poll tiếp theo còn chạy

Nếu một GET bị 503:

~~~text
Poll tick 1 → HTTP 503 → Poll Batch Failed, cursor giữ nguyên
Poll tick 2 → HTTP 200 → parse/merge → cursor tiến
~~~

Lỗi poll không nên làm stream timer/Actions chết hẳn. Với request tốn tài nguyên, ứng dụng production còn cần exponential backoff, jitter, visibility/battery policy và giới hạn rate; không nên cố định 30 giây cho mọi loại dữ liệu.

### 10.5. Đổi scope phải hủy cả timer và GET đang pending

`switchMap` ngoài cùng thay **toàn bộ polling session** khi scope khác được chấp nhận. ScopeCleared trả `EMPTY`; HTTP GET cũ bị unsubscribe và event cũ nếu lọt qua một adapter khác vẫn bị reducer lọc bởi `scopeId`.

**Lưu ý:** hủy GET client không chứng minh backend ngừng xử lý ngay; ở đây GET đọc dữ liệu nên không cần rollback. Với POST/PUT, không được suy ngược như vậy.

### 10.6. Cursor expired hoặc dữ liệu bị đứt đoạn

Nếu API trả 410 (hoặc error code riêng) cho cursor đã quá thời hạn retention:

- Không tự nâng cursor lên giá trị push lớn nhất đã nhìn thấy.
- Không bỏ deletion events vì “đang có các entity trong cache rồi”.
- Chuyển feature sang trạng thái **cần đối soát**.
- Gọi authoritative resnapshot endpoint có version/cut và tombstones/deletion semantics, hoặc replay từ checkpoint hợp lệ theo contract.
- Chỉ commit cursor mới sau khi snapshot được kiểm tra và áp dụng.

Effect trên **mới minh họa happy path và recoverable HTTP error**, chưa thực hiện workflow resnapshot cho cursor expired. Nếu backend cho phép cursor expiry, ứng dụng production phải thêm action/coordinator và tests cho nhánh này; không coi việc log lỗi rồi tiếp tục polling cùng cursor mãi là giải pháp hoàn chỉnh.

## 11. Push Effect: WebSocket có thể replay, duplicate và mất kết nối

Push có đặc tính khác polling: nó là một **stream lâu sống**, không phải một HTTP GET lặp theo timer. Nó có thể phát rất nhanh, đứt rồi reconnect, phát lại event cũ hoặc thiếu một đoạn sequence.

### 11.1. Effect chuyển notification thành action hợp lệ

~~~ts
// Fragment bổ sung trong JobsEffects.
import { catchError, EMPTY, mergeMap, of, switchMap } from 'rxjs';

readonly push$ = createEffect(() =>
  this.acceptedScopeEvents$.pipe(
    switchMap(([action]) => {
      if (action.type === scopeCleared.type) {
        return EMPTY;
      }

      const { scopeId, tenantId } = action;
      return this.pushSource.observe(tenantId).pipe(
        mergeMap(notification => {
          if (notification.kind === 'connected') {
            return of(pushConnected({ scopeId }));
          }

          if (notification.kind === 'disconnected') {
            return of(pushDisconnected({
              scopeId,
              message: notification.message
            }));
          }

          const change = parseJobChange(notification.raw);
          if (change === null) {
            return of(pushIntegrityWarning({
              scopeId,
              message:
                'Push event không hợp lệ, cần đối soát.'
            }));
          }

          return of(pushJobChangeObserved({
            scopeId,
            change
          }));
        }),
        catchError(() =>
          of(pushDisconnected({
            scopeId,
            message: 'Push stream đã lỗi, cần kết nối lại.'
          }))
        )
      );
    })
  )
);
~~~

`mergeMap` ở đây chỉ chuyển **mỗi notification đồng bộ thành một action Observable ngắn**. Nó không mở thêm HTTP requests hay đồng nghĩa yêu cầu chạy hàng loạt side effects. Những hành vi mới/old/duplicate của Job được xử lý ở reducer bằng revision.

### 11.2. Reconnect phải thuộc trách nhiệm của nguồn push hoặc coordinator

Adapter `JobsPushSource.observe` của ví dụ được giả định **tự phát `connected/disconnected` khi mở/mất kết nối và có chiến lược reconnect/replay phù hợp**. Nếu implementation chỉ phát một terminal `error` rồi hoàn tất, đoạn `catchError` trong Effect tạo action Disconnected một lần nhưng **không tự kết nối lại**. Production phải bổ sung `retry` có backoff/jitter trong adapter hoặc một coordinator retry có cancellation theo scope.

Không đặt một `retry()` vô hạn, không delay cho socket gây vòng reconnect nóng. Phải hủy reconnect timer khi logout hoặc tenant đổi; không giữ socket của tenant cũ.

### 11.3. Push sequence phát hiện khả năng mất event, không bảo đảm đã nhận đủ

Giả sử client thấy sequence 201 rồi 205:

~~~text
push seq201 → Job A rev3
push seq205 → Job B rev6
~~~

Nếu server contract sequence liên tục cho **job change stream**, gap 202–204 báo nguy cơ mất event; cần catch-up từ poll cursor, không tự xóa trạng thái. Nếu sequence dùng chung nhiều loại event không được gửi đến kênh này, gap có thể hợp lệ; chỉ đánh giá theo giao ước stream.

Trong reducer mẫu, `maxPushSequenceSeen=205` chỉ là **diagnostic maximum**; nó không chứng minh 202–204 có mặt, và không tăng `pollCursor`. Một adapter nâng cao có thể lưu expected next sequence, phát `Push Gap Detected` và trigger poll catch-up, nhưng vẫn cần server cursor protocol để lấp khoảng thiếu.

### 11.4. Malformed push và consistency warning

Nếu một push message thiếu revision, Effect phát `pushIntegrityWarning`. Reducer đánh dấu `push.kind='degraded'`; nó **không** upsert payload không hợp lệ và không nhảy poll cursor. Lần polling sau dùng cursor cũ để bù thay đổi.

Việc có thể bù hay không vẫn phụ thuộc server retention, cursor endpoint và auth. Nếu poll cũng liên tục lỗi, UI phải cho biết dữ liệu **có thể stale**, không tiếp tục tuyên bố “đang realtime” như không có vấn đề.

### 11.5. Push delete là event độc lập với UI

Khi user đang xem J42 và push báo:

~~~ts
pushJobChangeObserved({
  scopeId: 'scope-T1',
  change: {
    kind: 'deleted',
    jobId: 'J42',
    revision: 10,
    sequence: 205
  }
});
~~~

Reducer chạy `applyJobDelete`: xóa entity và đặt `details.kind='deleted'` cho J42. Không đợi component dispatch `clearSelection`. Poll/direct GET với revision9 đến sau bị tombstone chặn.

### 11.6. Khi source push phát event lặp

~~~text
Push J42 rev9     → áp dụng nếu trước đó là rev8.
Push J42 rev9     → bỏ duplicate.
Poll J42 rev8     → bỏ stale.
Push J42 rev10    → áp dụng.
Push delete rev11 → remove + tombstone11.
Push J42 rev10    → bỏ, không hồi sinh.
~~~

Sự kiện lặp không làm tăng count hai lần vì EntityAdapter lưu theo ID, nhưng còn phải tránh **side effect** lặp nếu một Effect khác nghe event và tạo POST. Với nghiệp vụ ghi, cần operation ID/idempotency ở phía server riêng với pure reducer.

## 12. Direct GET Effect: latest selection thắng nhưng revision vẫn quyết định

Người dùng mở J42, rồi nhanh chóng chuyển sang J41. GET J42 có thể trả muộn. Với một **màn hình chi tiết tại một thời điểm**, `switchMap` giúp hủy subscription GET cũ. Tuy nhiên kết quả từ các kênh khác vẫn có thể đến, nên reducer cần kiểm tra `requestId/scope/revision`.

### 12.1. Pipeline gồm Requested, Closed và đổi scope

~~~ts
// Fragment bổ sung trong JobsEffects.
readonly directDetails$ = createEffect(() =>
  this.actions$.pipe(
    ofType(
      jobDetailsRequested,
      jobDetailsClosed,
      scopeActivated,
      scopeCleared
    ),
    concatLatestFrom(() => [
      this.store.select(selectJobsScope),
      this.store.select(selectJobDetailsView)
    ]),
    // Lọc action không được reducer chấp nhận TRƯỚC
    // switchMap, nếu không một event sai có thể hủy GET đúng.
    filter(([action, scope, details]) => {
      if (action.type === scopeActivated.type) {
        return scope?.scopeId === action.scopeId;
      }
      if (action.type === scopeCleared.type) {
        return scope === null;
      }
      if (action.type === jobDetailsClosed.type) {
        return scope?.scopeId === action.scopeId &&
          details.kind === 'idle';
      }
      return scope?.scopeId === action.scopeId &&
        details.kind !== 'idle' &&
        details.requestId === action.requestId &&
        details.jobId === action.jobId;
    }),
    switchMap(([action, scope, details]) => {
      // Close/context changes cancel the previous inner.
      if (action.type !== jobDetailsRequested.type ||
          details.kind === 'deleted' ||
          scope === null) {
        return EMPTY;
      }

      const { scopeId, jobId, requestId } = action;
      return this.api.getJob(scope.tenantId, jobId).pipe(
        map(raw => {
          const job = parseJob(raw);
          if (job === null || job.id !== jobId) {
            throw new Error('Invalid direct Job response');
          }
          return jobDirectLoadSucceeded({
            scopeId,
            requestId,
            job
          });
        }),
        catchError(() =>
          of(jobDirectLoadUnavailable({
            scopeId,
            requestId,
            jobId,
            message: 'Không thể tải dữ liệu chi tiết.'
          }))
        )
      );
    })
  )
);
~~~

Đoạn này dùng `scope.tenantId` đã được selector xác minh, không lấy tenant từ input tùy ý của component. Với một ứng dụng thực sự có **nhiều detail panes độc lập**, một `switchMap` toàn cục sẽ hủy nhầm GET của pane khác; cần state/request theo `paneId` hoặc owner riêng.

### 12.2. Request không hợp lệ không được hủy request đúng

Ví dụ GET J42/R1 đang chạy; action `jobDetailsRequested` rỗng bị reducer từ chối. Nếu nó vẫn đi tới `switchMap`, GET R1 có thể bị unsubscribe dù UI vẫn là `loading(J42,R1)` và kẹt mãi.

Ở Effect mẫu, `concatLatestFrom` đọc state sau reducer, sau đó `filter` xác minh `scopeId/jobId/requestId` của yêu cầu còn đúng trong `details`. Một action bị từ chối không đạt điều kiện và **không tác động tới subscription đang chạy**.

Tương tự, `jobDetailsClosed` mang `requestId` của view owner. Nếu một component cũ phát Close cho request R1 sau khi component mới mở R2, reducer không reset R2 và Effect không hủy GET R2.

### 12.3. Một GET thành công nhưng payload không nhất thiết mới hơn

~~~text
Route J42/R1 mở; GET J42 bắt đầu.
Push J42/rev9 đến, details trở thành ready(J42,R1).
GET J42/R1 trả rev8, đúng requestId nhưng stale.
Reducer:
  xác nhận result thuộc request R1.
  applyJobUpsert từ chối rev8.
  details vẫn ready(J42,R1), entities J42 vẫn rev9.
~~~

`requestId` chứng minh response thuộc **đúng yêu cầu UI**; `revision` chứng minh payload có **mới hơn entity hiện hành**. Không bỏ guard nào trong hai guard ấy chỉ vì đã có guard kia.

### 12.4. HTTP 404 không tự chứng minh deletion revision

`jobDirectLoadUnavailable` biểu diễn không thể xác minh chi tiết. Nếu Store đã có J42/rev9 qua push/poll, reducer mẫu giữ view ready trên cache; ở ứng dụng có yêu cầu bảo mật/độ mới cao, có thể tạm ẩn cached data và chuyển sang trạng thái cần xác minh.

Nếu chưa có cache, view thành `unavailable`. Không ghi tombstone với revision đoán từ một HTTP 404. Một số API trả 404 để che quyền truy cập hoặc do replica lag. Nếu API có **authoritative delete acknowledgement** kèm revision, hãy parse thành event deletion có chứng cứ thay vì tự suy.

### 12.5. Chọn hiển thị cache ngay hay chờ GET

Trong reducer mẫu, `jobDetailsRequested`:

- Entity chưa có: `details=loading`; Effect GET.
- Entity đã có: `details=ready` ngay trên cache; Effect vẫn GET revalidate.
- ID đã tombstone: `details=deleted`; Effect không GET vì bài chọn policy không restore.

Đây là một biến thể *stale-while-revalidate*. Nó nâng trải nghiệm khi mạng chậm, nhưng một cached entity có thể **không còn mới nhất**. Với dữ liệu nhạy cảm hoặc thao tác có hệ quả pháp lý, UI có thể yêu cầu xác minh với server trước khi cho submit.

### 12.6. Hủy GET khi chuyển scope khác với hủy thao tác ghi

`scopeActivated` mới hoặc `scopeCleared` hợp lệ đi vào pipeline và trả `EMPTY`, khiến inner GET cũ bị unsubscribe. Khi dữ liệu từ adapter khác vẫn đến muộn, reducer còn kiểm tra `scopeId`.

Đây là HTTP GET không có side effect; nếu đang POST/PUT một command nghiệp vụ, client unsubscribe không bảo đảm server rollback. Các write workflows cần logical operation ID, idempotency/version và đối soát riêng.

## 13. Selectors và ViewModel: một nguồn sự thật cho Angular

Phía component không nên biết polling, push hay direct HTTP vừa thắng. Nó chỉ cần đọc **entity phiên bản mới nhất đã được reducer chấp nhận**, cộng trạng thái health để hiển thị độ tin cậy của dữ liệu.

### 13.1. Selectors cho scope/cursor và entity map

~~~ts
// jobs.selectors.ts
import {
  createFeatureSelector,
  createSelector
} from '@ngrx/store';

export const selectJobsState =
  createFeatureSelector<JobsState>('jobs');

const entitySelectors = jobsAdapter.getSelectors(
  selectJobsState
);

export const selectAllJobs = entitySelectors.selectAll;
export const selectJobEntities = entitySelectors.selectEntities;
export const selectTotalJobs = entitySelectors.selectTotal;

export const selectJobsScope = createSelector(
  selectJobsState,
  state => state.scope
);

export const selectJobsPollCursor = createSelector(
  selectJobsState,
  state => state.pollCursor
);

export const selectJobDetailsView = createSelector(
  selectJobsState,
  state => state.details
);
~~~

`selectTotalJobs` là số entity hiện **active trong cache**; không phải số job toàn bộ server nếu client chỉ tải một phần event/snapshot. Một dashboard cần tổng số authoritative phải có metric từ backend, không tự gán `selectTotalJobs` bằng “total jobs” nếu cache chưa đủ.

### 13.2. ViewModel không dereference entity thiếu

~~~ts
export type JobDetailsVm =
  | { kind: 'idle' }
  | { kind: 'loading'; jobId: string }
  | { kind: 'ready'; job: Job }
  | { kind: 'deleted'; jobId: string }
  | {
      kind: 'unavailable';
      jobId: string;
      message: string;
    };

function deriveJobDetailsVm(
  state: JobsState
): JobDetailsVm {
  const details = state.details;
  if (details.kind === 'idle') return { kind: 'idle' };

  if (details.kind === 'loading') {
    return { kind: 'loading', jobId: details.jobId };
  }

  if (details.kind === 'deleted') {
    return { kind: 'deleted', jobId: details.jobId };
  }

  if (details.kind === 'unavailable') {
    return {
      kind: 'unavailable',
      jobId: details.jobId,
      message: details.message
    };
  }

  const job = state.entities[details.jobId];
  if (!job) {
    // Defensive fallback nếu có hydration hoặc reducer bug.
    return {
      kind: 'unavailable',
      jobId: details.jobId,
      message: 'Dữ liệu chi tiết không còn khả dụng.'
    };
  }

  return { kind: 'ready', job };
}

export const selectJobDetailsVm = createSelector(
  selectJobsState,
  deriveJobDetailsVm
);
~~~

`JobDetailsVm` cho template một union mà nhánh `ready` **chắc chắn có Job** theo type. Nếu state bị corrupt và details ready trỏ vào key không còn, selector trả unavailable thay vì để template crash; đồng thời unit tests/invariant checker vẫn cần bắt bug ở owner.

### 13.3. Trạng thái kết nối không quyết định revision của từng entity

~~~ts
export const selectJobsSyncVm = createSelector(
  selectJobsState,
  state => ({
    pollCursor: state.pollCursor,
    poll: state.poll,
    push: state.push,
    maxPushSequenceSeen: state.maxPushSequenceSeen,
    hasScope: state.scope !== null,
    // Không suy "all data fresh" chỉ từ socket connected.
    needsAttention:
      state.poll.kind === 'error' ||
      state.push.kind === 'degraded' ||
      state.push.kind === 'reconnecting' ||
      state.push.kind === 'disconnected'
  })
);
~~~

Kết nối socket thành công không chứng minh mọi event đã được nhận, và poll 200 không tự chứng minh server cursor không có gap. `needsAttention` chỉ là **cảnh báo kỹ thuật sơ bộ**, không phải một “chứng nhận nhất quán tuyệt đối”.

### 13.4. Tính freshness có thể hiển thị, nhưng không dùng để merge

`poll.receivedAt` trong ví dụ là thời điểm client nhận một batch hợp lệ. UI có thể hiển thị “Đồng bộ lần cuối lúc ...” hay độ trễ theo đồng hồ, nhưng:

- Không dùng `receivedAt` để thay revision.
- Không kết luận toàn bộ entity là mới nhất vì một batch empty vừa về.
- Không gọi `Date.now()` bên trong selector projector để tính thời gian trôi, vì selector nên thuần; nếu muốn nhãn “N giây trước”, dùng clock Signal/Observable bên ngoài với lifecycle và nhịp cập nhật phù hợp.

## 14. Angular component: Signals đọc Store, Form/route phát intent

Component không tự mở thêm socket hoặc subscribe polling HTTP. Scope owner kích hoạt đúng provider; component dùng Store và route để điều phối **yêu cầu xem chi tiết**.

### 14.1. Request ID factory theo application lifetime

~~~ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class JobRequestIds {
  private nextValue = 0;

  next(scopeId: string): string {
    this.nextValue += 1;
    return scopeId + ':job-request-' + this.nextValue;
  }
}
~~~

Factory minh họa tạo ID duy nhất **trong một app runtime** khi scope ID là duy nhất theo session. Trong hệ thống đa-tab, SSR hoặc có retry persist qua reload, cần ID generator và operation protocol mạnh hơn. Đây **không phải** mã định danh bảo mật.

### 14.2. Component theo dõi route và context

~~~ts
// job-details.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  inject
} from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { Store } from '@ngrx/store';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  combineLatest,
  distinctUntilChanged,
  map
} from 'rxjs';

@Component({
  selector: 'app-job-details',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @let details = detailsVm();
    @let sync = syncVm();

    @if (sync.needsAttention) {
      <p role="status">
        Dữ liệu có thể chưa đồng bộ hoàn toàn.
      </p>
    }

    @switch (details.kind) {
      @case ('idle') {
        <p>Chưa chọn công việc.</p>
      }
      @case ('loading') {
        <p role="status">
          Đang tải công việc {{ details.jobId }}...
        </p>
      }
      @case ('ready') {
        <h1>{{ details.job.title }}</h1>
        <p>Trạng thái: {{ details.job.status }}</p>
        <p>Phiên bản: {{ details.job.revision }}</p>
      }
      @case ('deleted') {
        <p role="status">
          Công việc {{ details.jobId }} đã bị xóa.
        </p>
      }
      @case ('unavailable') {
        <p role="alert">{{ details.message }}</p>
      }
    }
  `
})
export class JobDetailsComponent {
  private readonly store = inject(Store);
  private readonly route = inject(ActivatedRoute);
  private readonly destroyRef = inject(DestroyRef);
  private readonly ids = inject(JobRequestIds);

  private currentRequestId: string | null = null;
  private currentScopeId: string | null = null;

  readonly detailsVm = this.store.selectSignal(
    selectJobDetailsVm
  );
  readonly syncVm = this.store.selectSignal(
    selectJobsSyncVm
  );

  constructor() {
    const routeId$ = this.route.paramMap.pipe(
      map(params => params.get('id') ?? '')
    );
    const scope$ = this.store.select(selectJobsScope);

    combineLatest([routeId$, scope$]).pipe(
      map(([jobId, scope]) => ({
        jobId,
        scopeId: scope?.scopeId ?? null
      })),
      distinctUntilChanged((a, b) =>
        a.jobId === b.jobId &&
        a.scopeId === b.scopeId
      ),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(({ jobId, scopeId }) => {
      // Scope mới/reset tự hủy producer cũ tại Effects.
      if (!scopeId) {
        this.currentRequestId = null;
        this.currentScopeId = null;
        return;
      }

      if (!jobId.trim()) {
        this.closeCurrent();
        return;
      }

      const requestId = this.ids.next(scopeId);
      this.currentRequestId = requestId;
      this.currentScopeId = scopeId;
      this.store.dispatch(jobDetailsRequested({
        scopeId,
        jobId,
        requestId
      }));
    });
  }

  private closeCurrent(): void {
    const scopeId = this.currentScopeId;
    const requestId = this.currentRequestId;
    if (scopeId && requestId) {
      this.store.dispatch(jobDetailsClosed({
        scopeId,
        requestId
      }));
    }
    this.currentScopeId = null;
    this.currentRequestId = null;
  }
}
~~~

`combineLatest` đảm bảo nếu route param đến trước khi scope được kích hoạt, component vẫn mở job khi scope xuất hiện. `distinctUntilChanged` tránh phát lại cùng ID/context khi selector phát object mới nhưng ý nghĩa không đổi.

**Giới hạn:** ví dụ trên không tự gọi `closeCurrent()` trong `ngOnDestroy` vì một component cũ phát Close muộn có thể reset view mới trong Store singleton. Khi cần close lúc rời route, dùng một **route owner/coordinator có session ID** để phát sự kiện đúng thứ tự và chỉ tác động request của chính mình. `takeUntilDestroyed` chỉ cleanup subscription route/Store của component, không tự hủy Effects root scope đã bắt đầu GET.

### 14.3. Đăng ký Store/Effects ở đúng scope

~~~ts
// app.config.ts — ví dụ standalone app
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore({ jobs: jobsReducer }),
    provideEffects(JobsEffects),
    {
      provide: JobsPushSource,
      useClass: AuthenticatedJobsPushAdapter
    }
  ]
};
~~~

`AuthenticatedJobsPushAdapter` là **dependency giả định** từ dự án, không phải export của Angular/NgRx. Trước khi dùng đoạn app config này cần tạo implementation đúng hợp đồng `JobsPushSource`. Không đăng ký `JobsEffects` hai lần ở root và route nếu không muốn timer/socket/HTTP chạy trùng.

### 14.4. Một Signal ghi được không nên sao chép entity map

~~~ts
// Khi Store là owner:
readonly jobs = this.store.selectSignal(selectAllJobs);

// Anti-pattern:
// readonly localJobs = signal([...this.jobs()]);
// poll trực tiếp set localJobs, push lại update Store...
~~~

Muốn tính danh sách job đang chạy, dùng selector:

~~~ts
export const selectRunningJobs = createSelector(
  selectAllJobs,
  jobs => jobs.filter(job => job.status === 'running')
);
~~~

Một Signal chỉ đọc từ `store.selectSignal` giúp template cập nhật theo reducer nhưng không tạo thêm nguồn ghi có thể stale.

## 15. Timeline: ba nguồn cạnh tranh và một state đúng

### 15.1. Push rev9 đến trước polling rev7

~~~text
Initial: J42/rev6/queued; pollCursor=100.
t0: Poll since=100 bắt đầu; response sẽ chứa upsert J42/rev7.
t1: Push J42/rev9/done, sequence=105.
    Reducer: upsert J42/rev9; maxPushSequenceSeen=105.
    pollCursor vẫn 100.
t2: Poll batch (cursor=104, requestedCursor=100) về,
    có J42/rev7/running.
    Reducer: không ghi đè rev9 bằng rev7;
    pollCursor tiến lên 104 vì batch 101..104 đầy đủ.
t3: GET direct J42/rev8 về đúng requestId.
    Reducer: không ghi đè rev9.
Final: J42/rev9/done; pollCursor=104; maxPushSeq=105.
~~~

Đây không phải lỗi do RxJS `merge` tạo ra; vấn đề là **thứ tự phản hồi không tương đương thứ tự commit**. Version guard mới quyết định payload nào có thể ghi Store.

### 15.2. Poll mới hơn push cũ

~~~text
Initial: J42/rev4.
t1: Poll batch nhận J42/rev8/running.
t2: WebSocket reconnect, replay J42/rev6/queued.
Final: J42/rev8/running.
~~~

Nguồn “realtime” không được ưu tiên mặc định. Push rev6 bị bỏ vì nó là **bản cũ**; nếu push cùng revision8 và payload khác poll, đó là protocol conflict phải đối soát.

### 15.3. Push delete đến trước GET cũ

~~~text
Initial: J42/rev9.
t0: Route detail J42/R1 mở; GET đang chạy.
t1: Push deleted(J42,revision10,sequence205).
    applyJobDelete -> entity J42 bị remove;
    tombstones.J42=10; details=deleted(J42,R1).
t2: GET J42/R1 trả Job rev9 từ replica cũ.
    Reducer: details không còn loading/ready;
    và tombstone chặn upsert.
Final: J42 không hồi sinh, details vẫn deleted.
~~~

Nếu domain có restore cùng ID, phải có **event restore/generation mới được server xác minh**, không được phục hồi chỉ vì một GET mang revision lớn hơn. Ví dụ này chọn policy không tái sử dụng ID.

### 15.4. Hai job độc lập không được chặn nhau

~~~text
Initial: J41/rev4, J42/rev7.
Push delete(J42,rev8) -> remove J42, tombstone8.
Poll upsert(J41,rev5) -> update J41.
Direct GET J41/rev3 -> bỏ stale.
Final: J41/rev5, J42 deleted.
~~~

Version được so **theo từng ID**. Không dùng một `latestRevision=8` toàn feature rồi từ chối J41/rev5 vì 5 nhỏ hơn 8; revision của hai jobs **không so sánh trực tiếp với nhau**.

### 15.5. Push sequence cao không đồng nghĩa poll đã catch-up

~~~text
pollCursor=100
Push seq105 event J42/rev9
Push seq106 event J41/rev3

Poll lần kế tiếp phải gọi since=100.
Poll trả cursor=106 + toàn bộ changes 101..106.

Sau khi batch được parse và reduce hợp lệ:
  pollCursor=106.
  duplicate seq105/106 về mặt entity version bị bỏ.
~~~

Áp dụng duplicate để giữ cursor và dữ liệu nhất quán không phải lỗi. Mục tiêu là **at-least-once replay với idempotent state merge**, không phải ép mỗi message chỉ có thể được nhận một lần.

### 15.6. Poll thất bại không rollback dữ liệu push đã cập nhật

~~~text
Push J42/rev10 được áp dụng.
Poll GET 503.
State:
  J42 vẫn rev10.
  pollCursor giữ nguyên.
  poll.kind='error'.
~~~

Không được reset entity map về snapshot cũ chỉ vì một Poll Failed. Lỗi kết nối cho biết **không kiểm tra được thêm**, không phải server đã quay lại dữ liệu trước đó.

### 15.7. Direct request sai scope sau logout

~~~text
scope S1 / tenant T1:
  GET J42/R1 đang chạy.
User logout, scopeCleared(S1) -> Store reset.
User login tenant T2, scopeActivated(S2,T2).
Một result J42/R1/S1 đến từ adapter cũ.
Reducer: S1 != S2 -> bỏ toàn bộ event.
~~~

Không lấy chỉ `jobId='J42'` làm bằng chứng an toàn. Hai tenants có thể dùng cùng ID mà nội dung và quyền truy cập khác nhau.

## 16. Các kiểu nhất quán: có thể hứa điều gì với người dùng?

### 16.1. Monotonic read trên cache không phải strong consistency với server

Reducer đảm bảo **một job không lùi revision trong cùng scope/generation**, nếu server version contract đúng và mọi producer đều đi qua reducer. Nó **không bảo đảm client luôn có revision mới nhất** ngay khi server commit; mạng có thể chậm hoặc mất kết nối.

Phân biệt:

| Thuộc tính | Có thể bảo đảm bằng ví dụ? | Điều kiện |
| --- | --- | --- |
| Không ghi đè entity rev9 bằng rev7 | Có | Per-entity revision monotonic |
| Không hồi sinh entity đã tombstone | Có theo policy ví dụ | Delete version và không reuse ID |
| Poll cursor không nhảy do push | Có | Chỉ poll validated batch mới nâng cursor |
| Không hiển thị dữ liệu cross-tenant từ response cũ | Có ở reducer | ScopeId khác nhau và cleanup đúng |
| Luôn thấy mọi event vừa commit ngay | Không | Cần delivery/latency guarantee ngoài reducer |
| Exactly-once delivery từ WebSocket | Không mặc định | Phụ thuộc protocol |
| Server xử lý write đúng một lần | Không do client reducer | Backend idempotency/transactions |
| Đầy đủ mọi event khi polling | Phụ thuộc backend | Cursor replay/retention/snapshot contract |

### 16.2. Một batch 200 không tự chứng minh đầy đủ

JSON có thể có `cursor=106` nhưng thiếu deletion sequence104 vì bug backend. Parser nhìn thấy sequence tăng và thuộc range, song không có đủ ngữ cảnh để biết server đã làm mất event. Muốn **bảo đảm đầy đủ**, server cần protocol snapshot/cursor và contract tests; có thể có checksum, contiguous sequence, page token hoặc high-watermark được xác minh.

**Không chuyển lỗi server thành trạng thái “đã đồng bộ chắc chắn” chỉ vì JSON parse thành công.**

### 16.3. Độ mới và quyền truy cập là hai ranh giới

Một Job rev20 vẫn có thể **không được phép hiển thị** sau khi quyền user bị thu hồi. Revision cao không thay authorization. Khi tenant/user/logout thay đổi, phải:

- Hủy các producers thuộc scope cũ.
- Reset/partition EntityState theo auth/tenant.
- Bỏ mọi action cũ bằng scopeId.
- Xác thực socket mới và cache snapshot.
- Để backend kiểm tra quyền đọc/ghi trên mọi endpoint.

Với production, HTTP 403 có thể đòi evict cached sensitive data và hiển thị forbidden, không dùng `jobDirectLoadUnavailable` chung rồi giữ cache nếu chính sách bảo mật yêu cầu xóa dữ liệu.

### 16.4. Kết quả từ thao tác ghi cần mô hình riêng

User click “Dừng job J42” có thể gửi POST. Nếu HTTP timeout sau khi server đã nhận, không thể suy chắc job chưa dừng; action `Stop Failed` không phải lúc nào cũng chính xác.

Một workflow ghi cần:

- Operation ID/Idempotency-Key theo backend contract.
- Expected revision hoặc conditional write nếu cần.
- Trạng thái requested/accepted/succeeded/rejected/unconfirmed.
- API tra cứu operation để đối soát unknown result.
- Event push/poll là bằng chứng state job, nhưng **không tự chứng minh toàn bộ side effects của command** nếu không mang correlation.

Bài này tập trung **đồng bộ dữ liệu đọc từ ba nguồn**; nó không áp dụng `switchMap` hủy POST như thể hủy client là rollback server.

### 16.5. Việc xử lý sự kiện cùng revision nhưng trái nội dung

Một API có thể phát:

~~~text
J42 rev9 status=done qua push
J42 rev9 status=running qua polling
~~~

Vì payload không thể cùng đúng dưới contract monotonic version, một hệ thống production nên phát consistency metric/warning, lấy authoritative snapshot hoặc báo lỗi cho vận hành. Không tự dùng priority “push > poll” hoặc wall clock để sửa một vi phạm hợp đồng.

## 17. Polling, push và visibility/reconnect policy trong sản phẩm thật

### 17.1. Không poll bằng timer ở mọi nơi

Polling không cần chạy cùng cadence khi:

- Tab không visible và sản phẩm không yêu cầu background updates.
- Thiết bị yếu pin hoặc mạng đắt.
- Server rate limit hoặc overload.
- Một request cũ vẫn pending.
- Đang reconnect hoặc cần resnapshot khác thường.

Trong Angular, có thể đưa visibility/network policy vào một service điều phối và kích hoạt polling phù hợp. Nếu dùng browser APIs trong SSR, cần guard platform và lifecycle; không tự đặt `window.setInterval` trong từng component rồi quên cleanup.

### 17.2. Cần có trigger catch-up sau reconnect

Một source push vừa kết nối lại có thể:

1. Cố resume từ server cursor nếu push protocol cho phép.
2. Hoặc trigger một poll ngay với **pollCursor đã xác nhận**, không dùng lastPushSequence.
3. Nếu cursor expired, thực hiện resnapshot có version/cut.
4. Khi đã catch-up, đánh dấu health tương ứng; không tuyên bố consistent chỉ vì socket mở lại.

Timer polling 30 giây trong ví dụ có thể bù event khi tick tới; sản phẩm cần low latency có thể thêm action `CatchUp Requested` để chạy poll sớm **trong cùng một poll coordinator**. Không mở một HTTP poll thứ hai tùy tiện gây overlap/cursor race.

### 17.3. Backoff và recovery không được tự tạo vòng retry nóng

Ví dụ policy:

~~~text
Poll 503 → giữ cursor, health=error.
Tiếp tục theo backoff có giới hạn + jitter.
Sau vài lỗi liên tiếp → hiển thị degraded/stale.
Khi hồi phục → poll since=cursor cũ.
Nếu 410 expired → chuyển sang reconciliation workflow.
~~~

Đừng dùng `catchError(() => EMPTY)` trên toàn stream khiến polling ngừng vĩnh viễn mà UI vẫn nghĩ mọi thứ bình thường. `catchError` ở từng HTTP inner để timer/coordinator còn sống.

### 17.4. WebSocket duplication không thay đổi entity count nhiều lần

Nếu push gửi ba lần `upsert J42 rev9`, `jobsAdapter.upsertOne` theo ID và version guard sẽ không tạo ba rows. Nhưng nếu một subscriber khác phát analytics/payment cho mỗi raw event, side effects vẫn có thể chạy trùng. Cần phân biệt **idempotent state merge** với **idempotent external commands**.

### 17.5. Cursor và tombstone có retention

Tombstone có thể cần tồn tại cho đến khi không còn producer nào gửi version cũ; poll cursor chỉ hợp lệ trong cửa sổ retention server. Khi mất checkpoint:

- Không tự reset `pollCursor=0` rồi bỏ qua các ràng buộc deletion/tenant.
- Không tự dọn tombstone theo một timer tùy ý nếu còn GET/push cũ có thể đến.
- Dùng snapshot/epoch/generation có contract để tạo baseline mới, có thể reset cache atomically khi đổi epoch.

Nếu job ID được tái sử dụng sau delete, phải có generation/identity mới; một tombstone vĩnh viễn theo ID cũ sẽ chặn entity mới, còn xóa tombstone không điều kiện sẽ cho phép hồi sinh entity cũ.

## 18. Pure reducer tests: revision, cursor, deletion và scope

### 18.1. Dữ liệu dùng cho test

~~~ts
const J42_R7: Job = {
  id: 'J42',
  title: 'Tổng hợp báo cáo',
  status: 'running',
  revision: 7
};

const J42_R8: Job = {
  ...J42_R7,
  revision: 8
};

const J42_R9: Job = {
  ...J42_R7,
  status: 'done',
  revision: 9
};

const J41_R3: Job = {
  id: 'J41',
  title: 'Đồng bộ đối tác',
  status: 'queued',
  revision: 3
};

function inScope(): JobsState {
  return jobsReducer(
    initialJobsState,
    scopeActivated({
      scopeId: 'S1',
      tenantId: 'T1'
    })
  );
}
~~~

### 18.2. Invariant checker có thể chạy sau mọi event

~~~ts
function jobsInvariantErrors(state: JobsState): string[] {
  const errors: string[] = [];
  const ids = new Set(state.ids.map(id => String(id)));

  for (const rawId of state.ids) {
    const id = String(rawId);
    const entity = state.entities[id];
    if (!entity || entity.id !== id) {
      errors.push('ids/entities mismatch: ' + id);
    }
  }

  for (const [id, entity] of Object.entries(state.entities)) {
    if (entity && (!ids.has(id) || entity.id !== id)) {
      errors.push('entities/ids mismatch: ' + id);
    }
  }

  if (state.details.kind === 'ready' &&
      !state.entities[state.details.jobId]) {
    errors.push('details.ready points to absent entity');
  }

  for (const [id, revision] of Object.entries(
    state.tombstones
  )) {
    if (state.entities[id]) {
      errors.push('tombstoned entity is active: ' + id);
    }
    if (!safeNonnegativeInteger(revision)) {
      errors.push('invalid tombstone revision: ' + id);
    }
  }

  if (!safeNonnegativeInteger(state.pollCursor)) {
    errors.push('invalid pollCursor');
  }

  if (state.scope === null && state.ids.length > 0) {
    errors.push('entities present without active scope');
  }

  return errors;
}
~~~

Hàm checker là **công cụ học tập/test**, không thay runtime validation của HTTP raw JSON. Production có thể bật invariant diagnostics trong development và dùng property-based model tests để phát hiện các trace lỗi.

### 18.3. Poll rev7 đến sau push rev9 không rollback Job

~~~ts
it('không ghi đè rev9 bằng rev7 từ polling', () => {
  let state = inScope();

  state = jobsReducer(state,
    pushJobChangeObserved({
      scopeId: 'S1',
      change: {
        kind: 'upsert',
        sequence: 105,
        job: J42_R9
      }
    })
  );

  expect(state.entities['J42']).toEqual(J42_R9);
  expect(state.maxPushSequenceSeen).toBe(105);
  expect(state.pollCursor).toBe(0);

  state = jobsReducer(state,
    pollBatchArrived({
      scopeId: 'S1',
      requestedCursor: 0,
      cursor: 104,
      receivedAt: 12345,
      changes: [
        {
          kind: 'upsert',
          sequence: 101,
          job: J42_R7
        }
      ]
    })
  );

  expect(state.entities['J42']).toEqual(J42_R9);
  expect(state.pollCursor).toBe(104);
  expect(jobsInvariantErrors(state)).toEqual([]);
});
~~~

Poll batch được chấp nhận như một đoạn cursor hợp lệ theo contract; **từng upsert** có thể bị bỏ vì stale mà cursor vẫn tiến. Điều này đúng: đã nhận và xử lý batch không đồng nghĩa mỗi event trong đó phải thay entity.

### 18.4. Push rev cũ không ghi đè poll rev mới

~~~ts
it('push replay cũ không làm lùi phiên bản', () => {
  let state = inScope();
  state = jobsReducer(state, pollBatchArrived({
    scopeId: 'S1',
    requestedCursor: 0,
    cursor: 102,
    receivedAt: 1000,
    changes: [{
      kind: 'upsert',
      sequence: 102,
      job: J42_R9
    }]
  }));

  const afterPush = jobsReducer(state,
    pushJobChangeObserved({
      scopeId: 'S1',
      change: {
        kind: 'upsert',
        sequence: 100,
        job: J42_R7
      }
    })
  );

  expect(afterPush.entities['J42']).toEqual(J42_R9);
  expect(afterPush.pollCursor).toBe(102);
  expect(afterPush.maxPushSequenceSeen).toBe(100);
});
~~~

Không yêu cầu toàn bộ `JobsState` cùng reference khi push duplicate vì diagnostic `maxPushSequenceSeen` có thể đổi. Điều quan trọng là **entity revision** và **pollCursor** không bị lùi.

### 18.5. Direct GET rev8 không ghi đè push rev9

~~~ts
it('direct response stale vẫn có thể kết thúc view ready', () => {
  let state = inScope();
  state = jobsReducer(state, jobDetailsRequested({
    scopeId: 'S1',
    jobId: 'J42',
    requestId: 'R1'
  }));

  state = jobsReducer(state, pushJobChangeObserved({
    scopeId: 'S1',
    change: {
      kind: 'upsert',
      sequence: 105,
      job: J42_R9
    }
  }));
  expect(state.details.kind).toBe('ready');

  state = jobsReducer(state, jobDirectLoadSucceeded({
    scopeId: 'S1',
    requestId: 'R1',
    job: J42_R8
  }));

  expect(state.entities['J42']).toEqual(J42_R9);
  expect(state.details).toEqual({
    kind: 'ready',
    jobId: 'J42',
    requestId: 'R1'
  });
});
~~~

Trong ví dụ cùng schema Job, push có thể làm view sẵn sàng trước GET. Với full detail schema riêng, cần bảo đảm payload push có đủ fields trước khi chuyển ready.

### 18.6. Deletion tombstone chặn mọi upsert cũ

~~~ts
it('delete rev10 không bị hồi sinh bằng rev9', () => {
  let state = inScope();
  state = jobsReducer(state, pushJobChangeObserved({
    scopeId: 'S1',
    change: {
      kind: 'upsert',
      sequence: 105,
      job: J42_R9
    }
  }));

  state = jobsReducer(state, jobDetailsRequested({
    scopeId: 'S1',
    jobId: 'J42',
    requestId: 'R1'
  }));

  state = jobsReducer(state, pushJobChangeObserved({
    scopeId: 'S1',
    change: {
      kind: 'deleted',
      sequence: 106,
      jobId: 'J42',
      revision: 10
    }
  }));

  expect(state.entities['J42']).toBeUndefined();
  expect(state.details.kind).toBe('deleted');
  expect(state.tombstones['J42']).toBe(10);

  const late = jobsReducer(state, jobDirectLoadSucceeded({
    scopeId: 'S1',
    requestId: 'R1',
    job: J42_R9
  }));

  expect(late).toBe(state);
  expect(jobsInvariantErrors(late)).toEqual([]);
});
~~~

Kể cả khi direct result đến từ adapter khác sau khi Effect đã unsubscribe, reducer vẫn bảo vệ Store.

### 18.7. Version cao của job A không chặn job B

~~~ts
it('revision theo entity, không phải global max', () => {
  let state = inScope();
  state = jobsReducer(state, pushJobChangeObserved({
    scopeId: 'S1',
    change: {
      kind: 'upsert',
      sequence: 10,
      job: J42_R9
    }
  }));
  state = jobsReducer(state, pushJobChangeObserved({
    scopeId: 'S1',
    change: {
      kind: 'upsert',
      sequence: 11,
      job: J41_R3
    }
  }));

  expect(state.entities['J42']?.revision).toBe(9);
  expect(state.entities['J41']?.revision).toBe(3);
  expect(jobsInvariantErrors(state)).toEqual([]);
});
~~~

### 18.8. Poll cursor không nhảy từ push hoặc batch sai

~~~ts
it('push seq105 không biến pollCursor thành 105', () => {
  const state = jobsReducer(inScope(),
    pushJobChangeObserved({
      scopeId: 'S1',
      change: {
        kind: 'upsert',
        sequence: 105,
        job: J42_R9
      }
    })
  );

  expect(state.maxPushSequenceSeen).toBe(105);
  expect(state.pollCursor).toBe(0);

  // Batch hứa cursor104 nhưng có event seq105 → invalid.
  const invalid = jobsReducer(state, pollBatchArrived({
    scopeId: 'S1',
    requestedCursor: 0,
    cursor: 104,
    receivedAt: 100,
    changes: [{
      kind: 'upsert',
      sequence: 105,
      job: J41_R3
    }]
  }));

  expect(invalid).toBe(state);
  expect(invalid.pollCursor).toBe(0);
  expect(invalid.entities['J41']).toBeUndefined();
});
~~~

### 18.9. Old scope events không được nhập sang session mới

~~~ts
it('bỏ mọi result thuộc scope cũ', () => {
  let state = inScope(); // S1 / T1
  state = jobsReducer(state,
    scopeActivated({ scopeId: 'S2', tenantId: 'T2' })
  );

  const afterOldPush = jobsReducer(state,
    pushJobChangeObserved({
      scopeId: 'S1',
      change: {
        kind: 'upsert',
        sequence: 99,
        job: J42_R9
      }
    })
  );
  expect(afterOldPush).toBe(state);

  const afterOldPoll = jobsReducer(state,
    pollBatchArrived({
      scopeId: 'S1',
      requestedCursor: 0,
      cursor: 100,
      receivedAt: 1000,
      changes: [{
        kind: 'upsert',
        sequence: 100,
        job: J41_R3
      }]
    })
  );
  expect(afterOldPoll).toBe(state);
  expect(afterOldPoll.ids).toEqual([]);
  expect(afterOldPoll.scope?.tenantId).toBe('T2');
});
~~~

### 18.10. Hai payload khác nhau cùng revision không được ghi đè

~~~ts
it('same revision with conflicting payload không dùng last-arrival', () => {
  let state = inScope();
  state = jobsReducer(state, pushJobChangeObserved({
    scopeId: 'S1',
    change: {
      kind: 'upsert',
      sequence: 101,
      job: J42_R9
    }
  }));

  const conflicting: Job = {
    ...J42_R9,
    status: 'running' // cùng revision9, khác dữ liệu
  };

  const after = jobsReducer(state,
    pushJobChangeObserved({
      scopeId: 'S1',
      change: {
        kind: 'upsert',
        sequence: 102,
        job: conflicting
      }
    })
  );

  expect(after.entities['J42']).toEqual(J42_R9);
  expect(after.maxPushSequenceSeen).toBe(102);
});
~~~

Production nên bổ sung telemetry/reconciliation cho conflict cùng revision; unit test chỉ xác nhận **không lặng lẽ ghi đè**.

## 19. Marble tests: polling không overlap, direct GET latest wins

RxJS TestScheduler mô phỏng thời gian chủ động, phù hợp để xác minh **subscription history** của từng loại công việc. Test một kết quả cuối đúng **chưa đủ** để nói request cũ đã được hủy.

### 19.1. `exhaustMap` bỏ polling tick khi inner pending

~~~ts
import { exhaustMap, map } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('polling tick không tạo HTTP thứ hai khi đang pending', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });
  const accepted: string[] = [];

  scheduler.run(({ hot, cold, expectObservable }) => {
    const ticks$ = hot('-a-b----c---|', {
      a: 'poll-A',
      b: 'poll-B',
      c: 'poll-C'
    });

    const completed$ = ticks$.pipe(
      exhaustMap(tick => {
        accepted.push(tick);
        return cold('---r|').pipe(map(() => tick));
      })
    );

    expectObservable(completed$).toBe('----a------c|', {
      a: 'poll-A',
      c: 'poll-C'
    });
  });

  expect(accepted).toEqual(['poll-A', 'poll-C']);
});
~~~

Tick B đến khi GET A còn pending nên bị bỏ; C tới sau A hoàn tất nên được nhận. Đây là test **chính sách polling**, không có nghĩa mọi command của người dùng được phép bỏ khi bận.

### 19.2. `switchMap` unsubscribe GET của selection cũ

~~~ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('chuyển J42 sang J41 hủy GET của J42', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const requested$ = hot('-a-b-----|', {
      a: 'J42',
      b: 'J41'
    });

    const oldGet$ = cold('----x|', { x: 'J42-result' });
    const newGet$ = cold('--y|', { y: 'J41-result' });

    const response$ = requested$.pipe(
      switchMap(id =>
        id === 'J42' ? oldGet$ : newGet$
      )
    );

    expectObservable(response$).toBe('-----y---|', {
      y: 'J41-result'
    });
    expectSubscriptions(oldGet$.subscriptions).toBe('-^-!');
    expectSubscriptions(newGet$.subscriptions).toBe('---^--!');
  });
});
~~~

Subscription J42 bắt đầu ở frame 1; J41 đến frame 3 nên J42 bị unsubscribe **trước khi payload dự kiến của J42 xuất hiện**. Nếu GET cũ được hủy bằng RxJS, vẫn cần reducer guard chống result cũ từ nguồn khác/replay.

### 19.3. Scope exit hủy pipeline

~~~ts
import { EMPTY, switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('scope clear ngừng nhận result từ work cũ', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const events$ = hot('-a-c----|', {
      a: { kind: 'activate' as const },
      c: { kind: 'clear' as const }
    });
    const work$ = cold('----x|', { x: 'old-job' });

    const results$ = events$.pipe(
      switchMap(event =>
        event.kind === 'clear' ? EMPTY : work$
      )
    );

    expectObservable(results$).toBe('--------|');
    expectSubscriptions(work$.subscriptions).toBe('-^-!');
  });
});
~~~

Test mô phỏng cancellation **trong Observable**, chưa bảo đảm một WebSocket adapter khác không dispatch event sai scope. Reducer guard `scopeId` là tuyến bảo vệ tiếp theo.

### 19.4. Marble test không thay server contract

`expectSubscriptions` có thể chứng minh GET đã unsubscribe hoặc polling không tạo work thứ hai; nó **không thể** chứng minh:

- Server đã cung cấp đầy đủ events trong đoạn cursor.
- Một DELETE/POST server đã rollback sau client cancellation.
- Mọi event WebSocket đến đúng thứ tự giữa nhiều replicas.
- Revision server là monotonic và unique cho mỗi generation.

Những điều này thuộc backend integration/contract tests, không chỉ RxJS.

## 20. Integration tests với NgRx và HttpTestingController

### 20.1. Mock PushSource và cấu hình TestBed

~~~ts
import { HttpTestingController } from '@angular/common/http/testing';
import {
  provideHttpClient
} from '@angular/common/http';
import {
  provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  TestBed,
  fakeAsync,
  tick,
  discardPeriodicTasks
} from '@angular/core/testing';
import { provideStore, Store } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { Observable, Subject } from 'rxjs';

class FakeJobsPushSource extends JobsPushSource {
  readonly input = new Subject<PushNotification>();

  observe(_tenantId: string): Observable<PushNotification> {
    return this.input.asObservable();
  }
}

function setupJobsIntegration(): {
  store: Store;
  httpMock: HttpTestingController;
  push: FakeJobsPushSource;
} {
  const push = new FakeJobsPushSource();

  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      provideStore({ jobs: jobsReducer }),
      provideEffects(JobsEffects),
      { provide: JobsPushSource, useValue: push }
    ]
  });

  return {
    store: TestBed.inject(Store),
    httpMock: TestBed.inject(HttpTestingController),
    push
  };
}

function pollRequest(httpMock: HttpTestingController) {
  return httpMock.expectOne(req =>
    req.method === 'GET' &&
    req.url === '/api/tenants/T1/job-changes'
  );
}
~~~

Mỗi test tạo TestBed mới/được teardown đúng cách. Các ví dụ dùng `fakeAsync/tick` vì polling bắt đầu bằng `timer(0,30_000)`; cần đóng scope hoặc hủy periodic tasks để không để timer rò sang test khác.

### 20.2. Push rev9 trước Poll rev7 và Direct rev8

~~~ts
it('ba nguồn về đảo thứ tự nhưng Store giữ rev9', fakeAsync(() => {
  const { store, httpMock, push } = setupJobsIntegration();
  const state = store.selectSignal(selectJobsState);

  store.dispatch(scopeActivated({
    scopeId: 'S1',
    tenantId: 'T1'
  }));
  tick(0);

  const poll = pollRequest(httpMock);
  expect(poll.request.params.get('since')).toBe('0');

  // Push rev9 đến trong lúc poll HTTP còn pending.
  push.input.next({
    kind: 'data',
    raw: {
      kind: 'upsert',
      sequence: 105,
      job: J42_R9
    }
  });
  expect(state().entities['J42']).toEqual(J42_R9);
  expect(state().pollCursor).toBe(0);

  poll.flush({
    cursor: 104,
    changes: [
      { kind: 'upsert', sequence: 101, job: J42_R7 }
    ]
  });
  expect(state().pollCursor).toBe(104);
  expect(state().entities['J42']).toEqual(J42_R9);

  store.dispatch(jobDetailsRequested({
    scopeId: 'S1',
    jobId: 'J42',
    requestId: 'R1'
  }));
  const direct = httpMock.expectOne(
    '/api/tenants/T1/jobs/J42'
  );
  direct.flush(J42_R8);

  expect(state().entities['J42']).toEqual(J42_R9);
  expect(state().details.kind).toBe('ready');
  expect(jobsInvariantErrors(state())).toEqual([]);

  store.dispatch(scopeCleared({ scopeId: 'S1' }));
  httpMock.verify();
  discardPeriodicTasks();
}));
~~~

HTTP polling thành công có thể nâng cursor, dù một entity event trong batch không làm thay đổi bản rev9 đã có. Direct GET thành công nhưng stale cũng không rollback phiên bản hiện hành.

### 20.3. Timer tick khi poll đang pending không gửi HTTP thứ hai

~~~ts
it('polling exhaustMap tránh overlap', fakeAsync(() => {
  const { store, httpMock } = setupJobsIntegration();
  const state = store.selectSignal(selectJobsState);

  store.dispatch(scopeActivated({
    scopeId: 'S1',
    tenantId: 'T1'
  }));
  tick(0);
  const first = pollRequest(httpMock);

  tick(30_000); // Tick kế tiếp khi first vẫn pending.
  httpMock.expectNone(req =>
    req.method === 'GET' &&
    req.url === '/api/tenants/T1/job-changes'
  );

  first.flush({
    cursor: 101,
    changes: [{
      kind: 'upsert',
      sequence: 101,
      job: J42_R7
    }]
  });
  expect(state().pollCursor).toBe(101);

  tick(30_000);
  const second = pollRequest(httpMock);
  expect(second.request.params.get('since')).toBe('101');
  second.flush({ cursor: 101, changes: [] });

  store.dispatch(scopeCleared({ scopeId: 'S1' }));
  httpMock.verify();
  discardPeriodicTasks();
}));
~~~

Test không chỉ đo state cuối; nó kiểm tra **không có GET chồng nhau** và GET tiếp theo bắt đầu từ cursor đã đối soát.

### 20.4. Direct GET J42 bị hủy khi chọn J41

~~~ts
it('direct GET latest selection wins', fakeAsync(() => {
  const { store, httpMock } = setupJobsIntegration();
  const state = store.selectSignal(selectJobsState);

  store.dispatch(scopeActivated({
    scopeId: 'S1',
    tenantId: 'T1'
  }));
  tick(0);
  pollRequest(httpMock).flush({ cursor: 0, changes: [] });

  store.dispatch(jobDetailsRequested({
    scopeId: 'S1',
    jobId: 'J42',
    requestId: 'R1'
  }));
  const oldGet = httpMock.expectOne(
    '/api/tenants/T1/jobs/J42'
  );

  store.dispatch(jobDetailsRequested({
    scopeId: 'S1',
    jobId: 'J41',
    requestId: 'R2'
  }));
  const newGet = httpMock.expectOne(
    '/api/tenants/T1/jobs/J41'
  );

  expect(oldGet.cancelled).toBeTrue();
  newGet.flush(J41_R3);

  expect(state().details).toEqual({
    kind: 'ready',
    jobId: 'J41',
    requestId: 'R2'
  });
  expect(state().entities['J42']).toBeUndefined();

  store.dispatch(scopeCleared({ scopeId: 'S1' }));
  httpMock.verify({ ignoreCancelled: true });
  discardPeriodicTasks();
}));
~~~

Nếu một adapter khác dispatch result R1 sau đó, reducer vẫn bỏ nó vì request ID/view ID không còn khớp R2.

### 20.5. Invalid direct command không được hủy GET hợp lệ

~~~ts
it('action mở detail sai ID không cancel R1', fakeAsync(() => {
  const { store, httpMock } = setupJobsIntegration();
  const state = store.selectSignal(selectJobsState);

  store.dispatch(scopeActivated({
    scopeId: 'S1',
    tenantId: 'T1'
  }));
  tick(0);
  pollRequest(httpMock).flush({ cursor: 0, changes: [] });

  store.dispatch(jobDetailsRequested({
    scopeId: 'S1',
    jobId: 'J42',
    requestId: 'R1'
  }));
  const first = httpMock.expectOne('/api/tenants/T1/jobs/J42');

  store.dispatch(jobDetailsRequested({
    scopeId: 'S1',
    jobId: '',
    requestId: 'bad'
  }));

  expect(first.cancelled).toBeFalse();
  expect(state().details).toEqual({
    kind: 'loading',
    jobId: 'J42',
    requestId: 'R1'
  });

  first.flush(J42_R7);
  expect(state().details.kind).toBe('ready');

  store.dispatch(scopeCleared({ scopeId: 'S1' }));
  httpMock.verify();
  discardPeriodicTasks();
}));
~~~

Nếu action invalid đi vào `switchMap` trước khi admission guard chạy, GET R1 bị unsubscribe dù reducer vẫn giữ loading(R1). Đây là một race do **Effect và reducer không thống nhất điều kiện chấp nhận**.

### 20.6. Poll HTTP lỗi nhưng cursor không lùi và timer vẫn sống

~~~ts
it('poll 503 rồi poll tick sau vẫn hoạt động', fakeAsync(() => {
  const { store, httpMock } = setupJobsIntegration();
  const state = store.selectSignal(selectJobsState);

  store.dispatch(scopeActivated({
    scopeId: 'S1',
    tenantId: 'T1'
  }));
  tick(0);

  pollRequest(httpMock).flush(
    { message: 'unavailable' },
    { status: 503, statusText: 'Service Unavailable' }
  );
  expect(state().poll.kind).toBe('error');
  expect(state().pollCursor).toBe(0);

  tick(30_000);
  const recovered = pollRequest(httpMock);
  expect(recovered.request.params.get('since')).toBe('0');
  recovered.flush({
    cursor: 101,
    changes: [{
      kind: 'upsert',
      sequence: 101,
      job: J42_R7
    }]
  });

  expect(state().poll.kind).toBe('ok');
  expect(state().pollCursor).toBe(101);
  expect(state().entities['J42']).toEqual(J42_R7);

  store.dispatch(scopeCleared({ scopeId: 'S1' }));
  httpMock.verify();
  discardPeriodicTasks();
}));
~~~

`catchError` phải nằm trong HTTP poll inner. Nếu HTTP lỗi khiến outer timer Effect hoàn tất, lần tick sau sẽ không hoạt động như test yêu cầu.

### 20.7. Đổi scope hủy GET cũ và chặn late event

~~~ts
it('old tenant response không thể nhập vào scope mới', fakeAsync(() => {
  const { store, httpMock, push } = setupJobsIntegration();
  const state = store.selectSignal(selectJobsState);

  store.dispatch(scopeActivated({
    scopeId: 'S1',
    tenantId: 'T1'
  }));
  tick(0);
  const oldPoll = pollRequest(httpMock);

  store.dispatch(scopeActivated({
    scopeId: 'S2',
    tenantId: 'T2'
  }));
  tick(0);

  expect(oldPoll.cancelled).toBeTrue();
  const newPoll = httpMock.expectOne(req =>
    req.url === '/api/tenants/T2/job-changes' &&
    req.params.get('since') === '0'
  );
  newPoll.flush({ cursor: 0, changes: [] });

  store.dispatch(pushJobChangeObserved({
    scopeId: 'S1',
    change: {
      kind: 'upsert',
      sequence: 100,
      job: J42_R9
    }
  }));

  expect(state().scope).toEqual({
    scopeId: 'S2',
    tenantId: 'T2'
  });
  expect(state().entities['J42']).toBeUndefined();

  // Fake push thuộc source mới; không cấp event của T1
  // một quyền ghi vào S2.
  push.input.next({ kind: 'connected' });
  expect(state().push.kind).toBe('connected');

  store.dispatch(scopeCleared({ scopeId: 'S2' }));
  httpMock.verify({ ignoreCancelled: true });
  discardPeriodicTasks();
}));
~~~

Test chỉ chứng minh client scope handling; server vẫn phải enforce auth/tenant trên từng endpoint và socket.

### 20.8. Push delete trong lúc direct GET pending

~~~ts
it('push delete chặn direct GET stale hồi sinh job', fakeAsync(() => {
  const { store, httpMock, push } = setupJobsIntegration();
  const state = store.selectSignal(selectJobsState);

  store.dispatch(scopeActivated({
    scopeId: 'S1',
    tenantId: 'T1'
  }));
  tick(0);
  pollRequest(httpMock).flush({ cursor: 0, changes: [] });

  store.dispatch(jobDetailsRequested({
    scopeId: 'S1',
    jobId: 'J42',
    requestId: 'R1'
  }));
  const get = httpMock.expectOne('/api/tenants/T1/jobs/J42');

  push.input.next({
    kind: 'data',
    raw: {
      kind: 'deleted',
      sequence: 108,
      jobId: 'J42',
      revision: 10
    }
  });

  expect(state().details.kind).toBe('deleted');
  expect(state().tombstones['J42']).toBe(10);

  // Effect mẫu không nghe push để tự hủy direct GET;
  // reducer phải chặn payload khi request hoàn tất.
  get.flush(J42_R9);
  expect(state().entities['J42']).toBeUndefined();
  expect(jobsInvariantErrors(state())).toEqual([]);

  store.dispatch(scopeCleared({ scopeId: 'S1' }));
  httpMock.verify();
  discardPeriodicTasks();
}));
~~~

Phân biệt **state consistency** với **network efficiency**. Một tối ưu nâng cao có thể đưa confirmed deletion vào cancellation policy của direct GET, nhưng phải đối chiếu đúng scope/ID/revision; reducer vẫn cần guard.

### 20.9. Một message push lỗi không được nâng poll cursor

~~~ts
it('malformed push chỉ đánh dấu degraded', fakeAsync(() => {
  const { store, httpMock, push } = setupJobsIntegration();
  const state = store.selectSignal(selectJobsState);

  store.dispatch(scopeActivated({
    scopeId: 'S1',
    tenantId: 'T1'
  }));
  tick(0);
  pollRequest(httpMock).flush({ cursor: 0, changes: [] });

  push.input.next({
    kind: 'data',
    raw: {
      kind: 'deleted',
      sequence: 101,
      jobId: 'J42'
      // Thiếu revision authoritative.
    }
  });

  expect(state().push.kind).toBe('degraded');
  expect(state().pollCursor).toBe(0);
  expect(state().tombstones['J42']).toBeUndefined();

  store.dispatch(scopeCleared({ scopeId: 'S1' }));
  httpMock.verify();
  discardPeriodicTasks();
}));
~~~

Nếu parser lọc message sai rồi tự tăng cursor, một deletion có thể bị bỏ vĩnh viễn. Lỗi integrity phải có đường catch-up/reconciliation thay vì bị giấu.

### 20.10. Điều gì chưa được chứng minh bởi những test này?

Các tests ở trên chưa đủ cho production nếu server có:

- Cursor expiry/gap và resnapshot workflow.
- Phân trang delta không atomic, snapshot cut không nhất quán.
- Restore cùng ID hoặc generation mới.
- Lỗi auth/tenant, cache leak hoặc account switching ở nhiều tabs.
- Quyền dữ liệu thay đổi trong khi socket còn mở.
- Server-issued revision không thật sự monotonic.

Cần backend contract/integration tests, protocol verification và test reconnection trên transport thật. Một bộ client unit tests hoàn chỉnh không thể sửa một hợp đồng server mâu thuẫn.

## 21. Anti-pattern khi kết hợp polling, push và direct GET

| Dấu hiệu | Vì sao sai/rủi ro | Thay thế phù hợp |
| --- | --- | --- |
| Response cuối cùng ghi đè Store | Arrival time không phải commit order | Server revision per entity |
| “Push luôn ưu tiên cao nhất” | Push có thể replay event cũ | Revision guard như mọi nguồn |
| “GET chi tiết luôn mới hơn list” | HTTP có thể từ cache/replica lag | Dùng cùng revision contract |
| So `revision` của job A với B | Revision theo từng entity | Key theo ID/generation |
| Dùng `Date.now()` làm version | Đồng hồ client/network không xác định thứ tự server | Server commit revision |
| `merge(poll$,push$,direct$)` rồi `scan` lấy emission cuối | Không có conflict resolution | Pure reducer có scope/version/tombstone |
| Ba writable Signals/Stores giữ cùng Job | Nhiều nguồn sự thật | Một owner EntityState, read-only selectors |
| Polling list thiếu ID thì `removeOne` | Danh sách có thể là page/delta | Explicit deletion hoặc full snapshot contract |
| Push seq105 làm `pollCursor=105` | Có thể mất events 101–104 | Cursor chỉ tiến sau poll contiguous/complete |
| Poll batch parse bỏ item sai nhưng vẫn tiến cursor | Mất event vĩnh viễn | Reject batch/repair |
| Poll API không trả cursor/version, UI vẫn tuyên bố synced | Không chứng minh completeness | Contract hoặc hiển thị eventual/stale |
| `mergeMap` cho mọi poll tick | HTTP chồng, cursor race/backlog | Poll coordinator + `exhaustMap`/policy |
| `switchMap` theo timer chậm liên tục | GET có thể bị hủy mãi | `exhaustMap` cho polling |
| `concatMap` queue mọi tick vô hạn | Backlog khi server chậm | Bỏ tick trùng hoặc rate/backpressure |
| `switchMap` toàn cục trên poll + push + direct | Kênh này hủy nhầm kênh kia | Ba producer Effects riêng |
| Push lỗi là clear toàn bộ entity map | Mất cache đã xác minh | Connection health riêng, catch-up |
| Poll 503 là reset data về bản cũ | Biến network failure thành rollback | Giữ cache, báo health lỗi |
| Socket connected nghĩa data fully fresh | Có thể thiếu một đoạn sequence | Cursor catch-up/replay |
| Parse raw socket event rồi ép `as Job` | Dữ liệu không validated | Runtime parse trước dispatch |
| Cùng revision nhưng payload khác và “đến sau thắng” | Protocol conflict bị che | Giữ state, metric, đối soát |
| Delete push chỉ `removeOne`, giữ detail ready | Dangling reference | remove + tombstone + view transition |
| Delete confirmed nhưng GET cũ lại upsert | Resurrection | Tombstone + request/revision guard |
| Tombstone bị xóa theo timer bất kỳ | Event cũ có thể phục hồi entity | Cleanup theo epoch/generation protocol |
| Restore theo một GET mới hơn | Không có event restore authoritative | Explicit restore/generation event |
| Direct request thiếu requestId | Response route trước chiếm view mới | Correlation theo view |
| Một invalid Requested vẫn vào `switchMap` | Hủy request hợp lệ khi reducer từ chối | Admission filter trước flatten |
| Scope cleared cũ hủy socket tenant mới | Kết nối khác session bị dừng | Scope ID và accepted transition |
| Component destroy nghĩa root Effect tự hủy | Lifecycle owner khác | Scope clear/route owner/provider lifetime |
| Cùng job ID ở hai tenant trong một map | Cross-tenant leak | Reset/partition, compound keys |
| 404 tự tạo deletion revision | Có thể not-found/forbidden/replica lag | Authoritative delete evidence |
| HTTP timeout được coi chắc là write failure | Server có thể commit | Unconfirmed + operation reconciliation |
| `switchMap` cho POST ghi rồi coi unsubscribe là rollback | Không bảo đảm server dừng | Idempotency/version và operation policy |
| Logger/DevTools chứa nguyên payload nhạy cảm | Lộ dữ liệu | Redact, retention và access controls |
| Test chỉ chụp UI latest state | Không chứng minh cancel/server contract | Reducer + marble + HTTP + backend tests |

### 21.1. Quy trình đọc một lỗi dữ liệu “nhảy lùi”

Khi UI J42 từ `done` trở lại `running`:

1. Truy action trail: event từ poll/push/direct nào vừa được nhận? Có `scopeId/jobId/revision` không?
2. Xem trước đó Store giữ revision nào; event mới có lớn hơn thật không?
3. Nếu cùng revision nhưng payload khác, đánh dấu contract conflict.
4. Kiểm tra GET được phục vụ từ replica/cache, push có replay hay poll từ cursor cũ.
5. Kiểm tra reducer có dùng chung merge helper, hay một component/Effect ghi thẳng entity map.
6. Viết unit trace tái hiện thứ tự, rồi integration test HTTP/subscriptions.
7. Nếu backend không phát version có thể so sánh, **không tự gán độ mới từ timestamp client**; cần nâng contract.

### 21.2. Tại sao lưu source metadata vẫn có ích?

Source tag giúp diagnostics: “revision9 đến từ push, revision7 đến từ poll”. Nó giúp tìm lỗi cache, retry hoặc pipeline, nhưng **không được là quyền ưu tiên bất biến**. Dữ liệu nguồn ngoài domain có thể lưu trong logs có kiểm soát, không nhất thiết làm một field writable trên mọi Job.

### 21.3. Đánh giá ưu tiên các vấn đề

- **Correctness trước:** không lùi revision, không hồi sinh deletion, không trộn tenant.
- **Completeness tiếp theo:** cursor gap, lost push và recovery.
- **Liveness sau đó:** polling vẫn tiếp tục sau lỗi, reconnect không bị kẹt.
- **Hiệu năng cuối cùng:** giảm request thừa, debounce/manual refresh, backoff, visibility và cache.

Không tối ưu bằng cách loại bỏ guard hoặc bỏ polling vì “đã có WebSocket” nếu hệ thống còn cần bù event bị lỡ.

## 22. Bài tập thực hành

Mỗi bài **độc lập** trừ các bước nối tiếp được nêu trong bài ấy. Không mang cursor, revision hay tenant từ bài trước sang bài sau. Mọi bài giả định server phát revision tăng nghiêm ngặt **theo job**, deletion có revision mới hơn, poll cursor có replay đầy đủ theo contract đã nêu ở mục 2 và Store chỉ quản lý một active scope.

### 22.1. Bài A — Ba nguồn trả đảo thứ tự

Job J42 ban đầu:

~~~ts
{ id: 'J42', title: 'Xuất báo cáo',
  status: 'queued', revision: 6 }
~~~

Các event theo **thứ tự client nhận**:

1. Poll GET bắt đầu ở t0, snapshot J42/rev7/status=running.
2. Push đến t20: J42/rev9/status=done, sequence 105.
3. Poll trả t40: batch `requestedCursor=100,cursor=104`, chứa J42/rev7 ở sequence101; giả định đoạn đầy đủ theo API.
4. Direct GET trả t60: J42/rev8/status=running, đúng request ID màn hình hiện hành.

**Yêu cầu:** sau mỗi event, xác định J42 revision/status, `pollCursor` và `maxPushSequenceSeen`. Vì sao t60 không được rollback status về running?

### 22.2. Bài B — Poll cursor và push gap

`pollCursor=200`. WebSocket nhận sequence **201** rồi **205**. Các entity trong hai event đều hợp lệ. Một tick polling sau đó gọi API.

**Yêu cầu:**

1. Có được đặt `pollCursor=205` chỉ từ push không?
2. Poll request phải gửi `since` bao nhiêu?
3. Nếu poll trả cursor205 và đầy đủ changes201–205 thì cursor cuối là gì?
4. Nếu response thiếu một change bắt buộc nhưng JSON vẫn parse được, ai phải bảo đảm completeness?
5. Nếu server trả lỗi “cursor expired”, client nên làm gì?

### 22.3. Bài C — Delete tombstone chống hồi sinh

Ban đầu J42/rev9 đang được xem ở `details.ready(J42,R1)`. Push nhận deletion J42/rev10. Sau đó direct GET R1 trả Job J42/rev9 từ replica cũ; poll sau đó có upsert J42/rev8.

**Yêu cầu:** mô tả entity map, tombstone và details sau từng event. Có được phép upsert lại J42 không? Khi nào restore cùng ID có thể hợp lệ?

### 22.4. Bài D — Poll không overlap

Timer polling mỗi 30 giây, scope S1:

~~~text
t=0:  Poll since100 bắt đầu, chưa trả.
t=30: Timer tick mới.
t=32: Poll đầu trả batch cursor108.
t=60: Timer tick mới.
~~~

**Yêu cầu:** dùng `exhaustMap` thì bao nhiêu HTTP được tạo? Tham số `since` cho request ở t60 là gì? Nếu dùng `mergeMap` hoặc `switchMap` theo timer có rủi ro gì? Vì sao không cần queue tick bị bỏ?

### 22.5. Bài E — Cùng revision, payload khác

Store có Job J42/rev12/status=done. Sau đó push replay một event J42/rev12/status=running; một direct GET từ replica khác cũng trả J42/rev11/status=running.

**Yêu cầu:** reducer xử lý hai payload thế nào? Có thể dùng “source priority” hoặc `receivedAt` để quyết định đúng không? Cần ghi nhận/đối soát điều gì?

### 22.6. Bài F — Scope đổi tenant

Ở scope `S1/T1`, một poll GET và direct GET J42/R1 đang pending. User logout và activate `S2/T2`. Sau đó một adapter cũ dispatch:

~~~ts
jobDirectLoadSucceeded({
  scopeId: 'S1', requestId: 'R1',
  job: { id:'J42', title:'T1 secret',
         status:'done', revision: 10 }
});
~~~

**Yêu cầu:** Effects phải làm gì khi scope chuyển; reducer phải làm gì với event cũ; state của T2 được bảo vệ bằng trường nào; vì sao chỉ dùng jobId không đủ?

### 22.7. Bài G — Invalid batch và tiến cursor

Poll GET since100 trả:

~~~json
{
  "cursor": 103,
  "changes": [
    { "kind": "upsert", "sequence": 101,
      "job": { "id": "J41", "title": "A",
               "status": "running", "revision": 4 } },
    { "kind": "deleted", "sequence": 102,
      "jobId": "J42" },
    { "kind": "upsert", "sequence": 103,
      "job": { "id": "J43", "title": "B",
               "status": "done", "revision": 8 } }
  ]
}
~~~

**Yêu cầu:** parser có nên bỏ item sequence102 rồi áp dụng 101/103 và ghi cursor103 không? Trạng thái/cursor nên ra sao? Nếu item xóa bị bỏ vĩnh viễn, hậu quả gì?

### 22.8. Bài H — Mất kết nối và lỗi trực tiếp

Socket của tenant T1 mất kết nối lúc t0; poll cursor hiện là 350, cached J42/rev9. Poll tiếp theo trả HTTP 503; sau đó người dùng mở detail J42, GET trả 404 từ một replica. Không có confirmed delete event/revision.

**Yêu cầu:** có được remove J42 và tạo tombstone không? Health state nào cần được hiển thị? Có thể hiển thị cached Job theo policy nào và phải cảnh báo điều gì? Làm sao phục hồi khi mạng trở lại?

### 22.9. Bài I — Hai panels cùng mở chi tiết

Một dashboard có panel A mở J41 và panel B mở J42 **đồng thời**. Cả hai cần GET riêng, có thể nhận response độc lập; poll và push vẫn dùng cùng entity cache. Một Effect hiện có dùng `switchMap` toàn cục theo mọi `jobDetailsRequested`.

**Yêu cầu:** sự kiện A rồi B tác động thế nào tới GET A? Vì sao sai yêu cầu? Đề xuất state ownership/paneId, concurrency per pane và guard reducer thích hợp. Có thể chỉ thêm `mergeMap` toàn cục rồi bỏ request ID không?

### 22.10. Bài J — Thiết kế bộ kiểm thử

Liệt kê **mức test** và assertion quan trọng cho các yêu cầu:

1. Push revision9 đến trước poll revision7; Store không rollback.
2. Push seq105 không nâng pollCursor100.
3. Poll batch invalid không áp dụng một nửa và nhảy cursor.
4. Direct J42 bị hủy khi mở J41.
5. Poll tick mới khi request cũ pending không tạo GET overlap.
6. Poll HTTP lỗi rồi tick sau vẫn chạy.
7. Tombstone rev10 chặn GET rev9.
8. Old scope S1 không thay đổi Store S2.
9. Server thật bảo đảm cursor replay đầy đủ, revision monotonic và auth.
10. Component render trạng thái degraded mà không dereference entity không tồn tại.

**Yêu cầu:** phân biệt pure reducer, TestScheduler marble, NgRx + HttpTestingController, Angular component TestBed và backend contract tests. Vì sao một screenshot UI cuối cùng không đủ?

## 23. Gợi ý đáp án và tự đối chiếu

### 23.1. Bài A — Revision quyết định, không phải response arrival

Giả định lúc đầu `pollCursor=100`, `maxPushSequenceSeen=0`, cached J42/rev6/queued.

| Mốc | Entity J42 sau mốc | pollCursor | maxPushSequenceSeen |
| --- | --- | ---: | ---: |
| Ban đầu | rev6 / queued | 100 | 0 |
| Poll gửi t0 | rev6 / queued; request đang pending | 100 | 0 |
| Push t20 | rev9 / done | 100 | 105 |
| Poll trả t40 | Vẫn rev9 / done; rev7 bị bỏ | 104 | 105 |
| Direct trả t60 | Vẫn rev9 / done; rev8 bị bỏ | 104 | 105 |

Poll batch hợp lệ có thể làm cursor tiến lên104 dù payload J42/rev7 là stale. Direct response R1 đúng về **request identity**, nhưng rev8 nhỏ hơn rev9 nên không được rollback job. Nếu muốn theo dõi “lần đồng bộ gần nhất”, ghi `receivedAt` riêng; không dùng nó để chọn status thắng.

### 23.2. Bài B — Push gap không cho phép nhảy cursor

1. Không. Push sequence205 **không chứng minh** đã nhận đủ các events 202–204.
2. Poll phải gọi `since=200`, là cursor cuối đã được đối soát.
3. Nếu API thực sự trả đoạn đầy đủ qua cursor205 và batch parse hợp lệ, `pollCursor=205` sau khi reducer áp dụng.
4. **Backend cursor/snapshot contract** phải bảo đảm completeness; client parser kiểm tra shape/range/order nhưng không thể tự biết một event bị server làm mất.
5. Cursor expired cần workflow **authoritative resnapshot/replay từ checkpoint hợp lệ**, không tự set cursor bằng max push seq hoặc reset map bằng dữ liệu chưa xác minh.

Các push events đã nhận có thể được merge ngay theo entity revision; không cần đợi polling để hiển thị, nhưng không được dùng chúng như bằng chứng cho những event chưa nhìn thấy.

### 23.3. Bài C — Tombstone quyết định trạng thái sau deletion

| Mốc | entities['J42'] | tombstones.J42 | details |
| --- | --- | ---: | --- |
| Ban đầu | J42/rev9 | Không có | ready(J42,R1) |
| Push delete rev10 | undefined | 10 | deleted(J42,R1) |
| Direct GET rev9 | Vẫn undefined | 10 | deleted(J42,R1) |
| Poll upsert rev8 | Vẫn undefined | 10 | deleted(J42,R1) |

Không được `upsertOne` từ GET/poll cũ. Nếu backend cho restore cùng ID, cần server event restore được xác minh với **generation/version** mới và transition tường minh để bỏ tombstone. “GET trả ra object” không đủ chứng minh restore.

### 23.4. Bài D — Poll không overlap

Với `exhaustMap`:

~~~text
t0:  GET since=100 bắt đầu.
t30: Tick bị bỏ vì GET t0 còn pending.
t32: GET trả cursor108, Store apply batch rồi cursor=108.
t60: GET since=108 bắt đầu.
~~~

Có **2 HTTP requests**, không phải 3. `mergeMap` có thể chồng requests với cùng cursor100 và trả đảo thứ tự; `switchMap` từ timer có thể liên tục hủy GET chậm trước khi nó hoàn tất. Không cần xếp hàng tick t30 vì polling cursor endpoint bảo đảm lần t60 có thể đọc tất cả events kể từ cursor108 (hoặc từ cursor cũ nếu request trước lỗi).

### 23.5. Bài E — Conflict cùng revision

Push J42/rev12/status=running bị bỏ vì **revision bằng** active revision12 nhưng payload mâu thuẫn. Direct GET J42/rev11 cũng bị bỏ vì **stale**. Store giữ J42/rev12/status=done.

Không dùng priority “push > GET” hoặc `Date.now()` để quyết định. Cần **consistency warning/metric**, kiểm tra server contract và đối soát qua authoritative endpoint. Nếu cùng revision có thể hợp lệ cho nhiều patch độc lập theo thiết kế backend, phải thay model sang **field-level version hoặc operation ordering**, không tự ép một revision object duy nhất.

### 23.6. Bài F — Đổi tenant

Khi chuyển S1/T1 sang S2/T2:

- Reducer nhận scopeActivated S2, reset/partition entities, tombstones, cursor và view.
- Polling/push/direct Effects đổi scope, unsubscribe producers thuộc S1, mở đúng producers của S2.
- `jobDirectLoadSucceeded(S1,R1,J42)` đến muộn bị reducer từ chối vì `scopeId='S1'` khác active `S2`.
- J42 trong T1 **không** được nhập vào map T2 dù trùng ID, vì ID không mang auth context.

Ngoài client guard, backend phải enforce quyền theo tenant và user session trên cả HTTP lẫn WebSocket.

### 23.7. Bài G — Invalid batch

Item sequence102 thiếu deletion `revision` nên `parseJobChange` trả null. `parsePollBatch` từ chối **toàn bộ batch**; reducer giữ state, không áp dụng item101/103, không tăng cursor qua sequence102.

~~~text
Trước poll: pollCursor = 100
Batch invalid: no accepted updates
Sau poll: pollCursor = 100
Health: báo lỗi parse/protocol, cần retry/reconcile
~~~

Nếu lọc bỏ item102 rồi ghi cursor103, polling lần sau gọi `since=103` và có thể **mất vĩnh viễn deletion J42**; một GET/push cũ có thể làm Store tiếp tục hiển thị entity đã bị server xóa.

### 23.8. Bài H — Offline và 404 không có deletion revision

Socket disconnect ⇒ `push.kind='reconnecting'` hoặc degraded theo lifecycle adapter. Poll 503 ⇒ `poll.kind='error'` và `pollCursor=350`, không reset entity J42/rev9.

Direct GET 404 từ replica **không phải** event deletion authoritative; không tự `removeOne` hoặc tạo tombstone. Với cached J42/rev9, ứng dụng có thể tiếp tục hiển thị cached state với cảnh báo **“không xác minh được dữ liệu mới nhất”**, hoặc ẩn nó nếu quyền/bảo mật đòi hỏi. Ví dụ reducer giữ ready nếu entity còn trong map.

Khi mạng hồi phục, push reconnect có kiểm soát và polling lại từ cursor350; nếu cursor expired, resnapshot có version/cut. Không tự tuyên bố J42 đã bị xóa hoặc đang chắc chắn còn tồn tại trên server chỉ dựa trên network error/404 không đủ contract.

### 23.9. Bài I — Hai detail panes

Một `switchMap` toàn cục sẽ unsubscribe GET A khi action của panel B tới, dù A/B độc lập. Điều đó sai yêu cầu hai panes đều tải được data.

Thiết kế phù hợp:

- ViewState map theo `paneId`, mỗi pane có `jobId/requestId/status` riêng.
- EntityState Job vẫn là **cache chung duy nhất**, merge theo revision/tombstone.
- Effect dùng concurrency **theo paneId** (per-pane coordinator hoặc grouping có cleanup), không dùng một switchMap trên tất cả panels.
- Result phải mang `paneId/requestId/scopeId/jobId`; reducer xác minh đúng pane hiện hành trước khi update ViewState và merge entity.
- Khi đóng pane A, chỉ cancel GET A; không cancel B.

Chỉ thay bằng `mergeMap` toàn cục và bỏ request ID chưa đủ: nó có thể cho hai GET của **cùng pane** chạy đồng thời, và response cũ của pane ấy chiếm màn hình mới. Policy cần cả **scope concurrency lẫn correlation**.

### 23.10. Bài J — Ma trận kiểm thử

| Yêu cầu | Mức test | Assertion quyết định |
| --- | --- | --- |
| 1. Push rev9, poll rev7 | Pure reducer trace và integration | J42 vẫn rev9/done sau cả hai |
| 2. Push seq105 không nâng cursor100 | Pure reducer | pollCursor vẫn 100, maxPushSequenceSeen=105 |
| 3. Batch invalid không half-apply | Parser/reducer unit | Same state reference, cursor giữ 100 |
| 4. Chọn J41 hủy GET J42 | TestScheduler + HttpTestingController | old subscription unsub / request.cancelled=true |
| 5. Poll tick khi pending | Marble + NgRx/HTTP | Không có GET chồng, tick sau từ cursor mới |
| 6. Poll 503 rồi recovery | NgRx/HTTP | Health error → ok; cursor không mất |
| 7. Tombstone rev10 chặn rev9 | Pure reducer/model sequence | entity absent, details deleted, tombstone10 |
| 8. Old scope S1 không cập nhật S2 | Reducer + NgRx/HTTP | action cũ bị bỏ, HTTP old canceled |
| 9. Backend replay/revision/auth | Backend integration/contract | Cursor completeness, monotonic version, quyền đúng |
| 10. Render degraded an toàn | Angular component TestBed | Không crash với missing entity, có warning |

Một screenshot chỉ chứng minh **cái UI đang hiển thị ở một thời điểm**. Nó không chứng minh GET cũ đã unsubscribe, poll không overlap, batch không bị bỏ một sự kiện, request scope cũ đã bị chặn hay server thật sự giữ hợp đồng revision/cursor. Vì thế cần test **từng ranh giới sở hữu trách nhiệm**.

## 24. Checklist review và thiết kế tham chiếu

### 24.1. Checklist về mô hình và hợp đồng server

| Câu hỏi review | Điều kiện đạt |
| --- | --- |
| **Ai là nguồn dữ liệu authoritative?** | Server/domain source được xác định, client cache chỉ phản ánh |
| **Mỗi entity có revision so sánh được không?** | Có contract monotonic theo ID/generation |
| **Revision so giữa hai ID khác nhau được không?** | Không, trừ khi dùng global sequence theo đúng contract |
| **Có deletion event mang version không?** | Có, hoặc có full snapshot/deletion protocol tương đương |
| **Có restore/reuse ID không?** | Nếu có, phải có generation/restore event cụ thể |
| **Một response direct GET có thể stale không?** | Có; không được ưu tiên tuyệt đối |
| **Push có replay/duplicate không?** | Reducer chấp nhận at-least-once và idempotent merge |
| **Push có thể mất events khi disconnect không?** | Có catch-up qua cursor/replay hoặc snapshot |
| **Polling response là full hay delta?** | Có hợp đồng rõ về scope, paging và deletion |
| **Cursor tăng khi nào?** | Chỉ sau validated, complete poll batch/snapshot |
| **Có dùng maxPushSequence làm cursor không?** | Không, trừ protocol contiguous-ack được chứng minh |
| **Cursor expired xử lý sao?** | Resnapshot/replay có version/cut, không silent skip |
| **JSON sai shape thì sao?** | Reject/mark integrity, không half-apply batch rồi nhảy cursor |
| **Cùng revision nhưng payload khác?** | Coi là contract conflict cần đối soát |

### 24.2. Checklist về state, reducer và view

| Câu hỏi review | Điều kiện đạt |
| --- | --- |
| **Có bao nhiêu writable entity owners?** | Một canonical EntityState cho mỗi context |
| **Ba nguồn có dùng chung merge helper không?** | Có, không upsert trực tiếp từ Effect/component |
| **Entity mới được chấp nhận khi nào?** | Revision cao hơn và không bị tombstone chặn |
| **Delete mới được chấp nhận khi nào?** | Revision cao hơn active/tombstone |
| **Xóa entity đang được chọn thì sao?** | View ready→deleted/missing cùng transition |
| **Có non-null assertion vào entity map không?** | Template/selector kiểm tra dữ liệu tồn tại |
| **Result từ route cũ thì sao?** | Request ID/selection guard |
| **Result từ tenant/session cũ thì sao?** | Scope ID guard và cache isolation |
| **Poll lỗi thì state data ra sao?** | Giữ cache, status lỗi, cursor không giảm |
| **Health push có là dữ liệu Job không?** | Không, transport health riêng |
| **“Socket connected” có nghĩa mọi data fresh không?** | Không, còn phụ thuộc replay/catch-up |
| **Count hiển thị là gì?** | Count cache khác total authoritative server |
| **Cache được hiển thị khi direct GET pending?** | Có stale-while-revalidate policy minh bạch |

### 24.3. Checklist về RxJS Effects và lifecycle

| Câu hỏi review | Điều kiện đạt |
| --- | --- |
| **Polling có overlap không?** | `exhaustMap`/coordinator giới hạn một in-flight |
| **Polling lỗi có chết cả stream không?** | Catch error trong inner, có recovery |
| **Push có reconnect và cleanup đúng scope không?** | Adapter có backoff, hủy reconnect khi scope đổi |
| **Direct GET theo selection gì?** | `switchMap` latest wins trong scope một pane |
| **Có nhiều detail panes không?** | Nếu có, concurrency phải theo pane ID |
| **Action invalid có thể hủy GET hợp lệ không?** | Admission filter trước `switchMap` |
| **Scope Clear cũ có thể hủy scope mới không?** | Không, guard accepted scope transition |
| **Effect có đọc tenant từ một nguồn an toàn không?** | Scope selector/coordinator, server kiểm quyền |
| **Có nested subscribe HTTP không?** | Observable chain owns subscriptions |
| **Component destroy hủy root Effect không?** | Không giả định; owner lifecycle rõ |
| **Thao tác ghi có bị switchMap hủy mù không?** | Không; operation ID/idempotency/đối soát |
| **Có retry nóng/không giới hạn không?** | Backoff, jitter, caps và pause policy |

### 24.4. Checklist về kiểm thử và vận hành

| Câu hỏi review | Điều kiện đạt |
| --- | --- |
| **Đã thử push mới trước poll cũ?** | Rev cao không bị rollback |
| **Đã thử poll mới trước push cũ?** | Replay không ghi đè |
| **Đã thử GET cũ sau deletion?** | Tombstone chặn resurrection |
| **Đã thử batch invalid?** | Cursor giữ nguyên, không half-apply |
| **Đã thử poll timeout?** | Health error rồi tick sau recovery |
| **Đã thử overlap polling?** | Request count đúng |
| **Đã thử đổi route nhanh?** | Old GET canceled, view đúng request |
| **Đã thử đổi tenant?** | Cache reset, old events rejected |
| **Đã thử malformed push?** | Degraded/catch-up không lost cursor |
| **Đã thử cùng revision khác payload?** | Không last-arrival wins, có diagnostics |
| **Đã thử backend cursor expiry?** | Resnapshot protocol và tests |
| **Đã thử server auth/retention/version?** | Backend integration/contract, không chỉ UI |
| **Có telemetry về lag/gap/conflict?** | Redacted metrics có correlation, không PII thừa |

### 24.5. Mẫu mô tả ngắn trong pull request

~~~text
Feature: Jobs dashboard / data consistency
Scope: tenantId + session-unique scopeId
Canonical owner: NgRx JobsState (EntityAdapter)
Server version: per-job revision, no implicit ID reuse
Deletion: explicit deleted event + revision + tombstone
Polling: GET changes since pollCursor; timer + exhaustMap
Cursor rule: advance only after validated complete batch
Push: authenticated stream + reconnect, may replay events
Push sequence: diagnostics; never blindly advances pollCursor
Direct GET: latest selection via switchMap + requestId
Merge: applyJobUpsert/applyJobDelete in pure reducer
Stale policy: ignore incoming revision <= current
Scope policy: reset and cancel old sources on activation/clear
View: selectSignal from Store; no writable entity mirror
Health: poll/push separate from entity data freshness
Recovery: retry poll from cursor; resnapshot on expired/gap
Limitations: one detail pane; no restore; backend contract assumed
Tests: pure reducer, marble, HTTP integration, backend contract
~~~

### 24.6. Bốn câu hỏi để tự kiểm tra thiết kế

1. **Phiên bản nào thật sự mới hơn?** → Dựa trên revision/generation do server bảo đảm, không phải khi RxJS emit.
2. **Một nguồn đã thấy đủ lịch sử chưa?** → Poll cursor chỉ chứng minh đoạn complete nếu backend contract đúng; push sequence riêng không thay thế.
3. **Event có còn thuộc context hiện tại không?** → Tenant/session scope, pane/request ID và tombstone guard.
4. **Khi một nguồn lỗi, dữ liệu có bị gán ý nghĩa sai không?** → Transport health, unknown outcome và stale warning riêng; không reset dữ liệu hay tuyên bố thành công/xóa khi thiếu bằng chứng.

**Kết luận:** Kết hợp polling, push và direct GET trong Angular không chỉ là nối ba Observables. Mỗi nguồn có **lifecycle, độ trễ, khả năng mất event và chính sách concurrency khác nhau**, nhưng tất cả phải đi qua **một bộ quy tắc cập nhật state chung**. Với NgRx EntityAdapter, revision theo entity quyết định upsert có mới hơn không; tombstone bảo vệ deletion; request ID/scope ID chặn kết quả không thuộc view hoặc phiên hiện hành. Polling cursor chỉ tiến sau khi batch được xác minh là đầy đủ theo hợp đồng server, còn push giúp giảm độ trễ nhưng không được dùng để nhảy qua phần lịch sử chưa đối soát. RxJS `exhaustMap` giữ polling không overlap, `switchMap` xử lý direct GET latest wins và vòng đời scope quản lý socket/timer; selectors và Signals chỉ **đọc** canonical state. Kết quả cần đạt không phải “UI luôn realtime”, mà là **không lùi dữ liệu, không hồi sinh thực thể đã xóa, không trộn tenant, có đường phục hồi khi mất kết nối, và có test chứng minh từng ranh giới nhất quán**.













