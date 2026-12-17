# Kiểm thử thứ tự phản hồi đảo ngược và thất bại một phần

Một màn hình Angular gửi hai yêu cầu đọc cùng một nhiệm vụ: yêu cầu **A** được gửi trước, yêu cầu **B** được gửi sau. B trả về trong 80 ms; A trả về sau 400 ms. Nếu component hoặc store chỉ nhận bất kỳ response nào đến rồi ghi đè state, dữ liệu từ **A cũ** sẽ thay thế dữ liệu **B mới**, mặc dù UI đã hiển thị B trước đó. Cùng màn hình đó gửi một batch cập nhật năm nhiệm vụ; máy chủ xác nhận ba nhiệm vụ thành công, một nhiệm vụ xung đột phiên bản và một nhiệm vụ chưa rõ kết quả vì timeout. Nếu reducer chuyển cả batch thành `success` hoặc `failed`, nó có thể đánh mất ba thành công thật, hoặc báo đã lưu cho hai thao tác chưa được xác nhận.

Hai tình huống này là trọng tâm của bài **“Kiểm thử thứ tự phản hồi đảo ngược và thất bại một phần”**, thuộc chương **Nhất quán dữ liệu** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**. Phạm vi module là tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp nguồn đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Bài tập trung vào câu hỏi: **khi response đến không theo thứ tự, lỗi chỉ xảy ra ở một phần công việc, hoặc một kết quả không rõ đã được server commit hay chưa, làm thế nào chứng minh trạng thái client vẫn đúng?**

**Nguyên tắc xuyên suốt:** **thứ tự kết quả về mạng không phải thứ tự ý định**, và **kết quả của batch không mặc nhiên là một boolean thành công/thất bại**. Test đáng tin cậy phải chủ động tạo response về đảo thứ tự, phân loại từng outcome, xác nhận phần thành công không bị rollback nhầm, phần thất bại không được đánh dấu confirmed, và các callback sai phiên/sai request không được ghi state.

Sau bài, bạn có thể:

- Phân biệt **arrival order**, **intent order**, **commit order**, **server version** và **freshness**; xác định từng loại cần bất biến nào.
- Thiết kế test **B trả trước A** mà không dùng delay thật hoặc phụ thuộc tốc độ mạng.
- Kiểm tra `switchMap` hủy inner cũ, `mergeMap` xử lý công việc độc lập, `concatMap` giữ thứ tự những writes phải tuần tự.
- Phân biệt client unsubscribe với server rollback; dùng `requestId`/`generation`, `entityId`, `sessionEpoch` và **version** để kiểm soát quyền commit.
- Viết `HttpTestingController` tests cho **hai request cùng URL**, request bị cancel và hai entities độc lập.
- Viết marble tests kiểm tra cả output lẫn **subscription timeline**.
- Biểu diễn **partial success**, **partial failure**, **unknown outcome**, 409/412 conflict và retry chọn lọc thay vì “thành công toàn bộ” hoặc “hủy toàn bộ”.
- Dùng state rõ ràng cho **confirmed**, **optimistic overlay** và **pending operations**, rollback đúng operation.
- Kiểm thử Angular SignalStore và NgRx reducer/effect bằng các case đảo thứ tự và thất bại một phần.
- Xây bộ negative tests có khả năng phát hiện stale overwrite, double apply, lost success, leak và replay dữ liệu của phiên cũ.

## 1. Bốn loại thứ tự dễ bị đánh đồng

Ví dụ người dùng xem nhiệm vụ `task-42`:

~~~text
t=0 ms    Người dùng yêu cầu refresh A (requestId=101).
t=20 ms   Người dùng yêu cầu refresh B (requestId=102).
t=80 ms   B trả: task-42, serverVersion=9, title="Mới".
t=400 ms  A trả: task-42, serverVersion=8, title="Cũ".

Thứ tự gửi:     A → B
Thứ tự nhận:    B → A
Thứ tự version: 8 < 9
Ý định UI:      B là lượt refresh hiện hành.
~~~

Để giữ đúng UI, có thể dùng một hoặc nhiều cơ chế:

1. **Latest request wins**: chỉ kết quả của `requestId=102` mới được ghi vào state cho *lượt đọc cùng scope*.
2. **Monotonic server version**: không cho dữ liệu phiên bản 8 ghi đè phiên bản 9 đã được xác nhận.
3. **Lifecycle/scope guard**: nếu người dùng đã chuyển tenant/session, cả 101 và 102 thuộc phiên cũ có thể đều không còn quyền commit.
4. **Cancellation**: nếu dùng `switchMap` với `HttpClient.get`, unsubscribe inner A khi B đến, giảm công việc không cần nữa.

Không được coi bốn cơ chế là hoàn toàn thay thế nhau. Một request B mới hơn có thể nhận dữ liệu **server version thấp hơn** do replica/cache; khi đó chỉ “latest request wins” có thể làm state **đi lùi về dữ liệu cũ**. Ngược lại, chỉ so version không ngăn response từ **tenant A** xuất hiện trong giao diện **tenant B** nếu key không chứa scope.

### 1.1. Nguyên tắc với từng loại thao tác

| Tình huống | Thứ tự nào quan trọng? | Chính sách thường hợp lý |
|---|---|---|
| Autocomplete query A rồi B | Ý định UI mới nhất | `switchMap`/request token; không commit A sau B |
| Refresh cùng một entity | Request identity và server version | Latest token + không giảm version |
| Đọc nhiều entity A/B độc lập | Đúng entity key | `mergeMap(..., n)`; ghép theo ID, không theo vị trí response |
| Hai PATCH cùng entity | Thứ tự command và server commit | `concatMap` theo key + backend CAS/version |
| Hai PATCH khác entity | Per-entity correctness | Có thể xử lý song song; kết quả per operation |
| Một batch cập nhật nhiều items | Outcome riêng từng operation | Apply success riêng, giữ failure/unknown riêng |
| Thao tác qua nhiều tab/user | Server serialization/version | Backend transaction/idempotency, không tin queue client |
| Đổi tenant/logout | Ranh giới phiên | Invalidate dữ liệu và callbacks phiên cũ ngay |

## 2. Ba loại “thất bại” phải biểu diễn khác nhau

Một test chỉ có `success` và `error` là chưa đủ. Với request hoặc batch write, ta cần ít nhất:

- **Confirmed success**: server đã xác nhận operation, trả dữ liệu/version đủ để cập nhật nguồn sự thật.
- **Confirmed failure**: server trả kết quả rõ cho *đúng operation*, chẳng hạn validation fail, forbidden hoặc 409/412 conflict.
- **Unknown outcome**: client mất kết nối/timeout sau khi request có thể đã được gửi; **không biết server đã commit hay chưa**.

Ví dụ batch:

~~~text
Batch X gửi 5 operations:
  op-1 / task-A → SUCCESS, version 8
  op-2 / task-B → SUCCESS, version 5
  op-3 / task-C → FAILED_CONFLICT, serverVersion 11
  op-4 / task-D → SUCCESS, version 2
  op-5 / task-E → UNKNOWN, không có kết quả cuối

Client cần biết:
  confirmed = {A, B, D}
  failed    = {C}
  unresolved= {E}

Không thể biểu diễn toàn batch bằng success=true/false.
~~~

**Cẩn trọng:** một HTTP response `200 OK` không mặc định có nghĩa **mọi operation trong JSON payload thành công**. Ngược lại, một HTTP transport error của request batch không đủ chứng minh rằng **không operation nào được server áp dụng**. Backend phải công bố protocol partial-results, acknowledgements và cách truy vấn trạng thái operation.

### 2.1. Một ví dụ “partial success” khác

Khi tải dashboard có ba dữ liệu độc lập:

~~~text
GET tasks       → thành công
GET members     → HTTP 503
GET permissions → thành công

Outcome:
  tasks vẫn hiển thị được;
  members có trạng thái lỗi riêng;
  permissions vẫn được áp dụng;
  không coi toàn trang ready nếu members là bắt buộc.
~~~

Đối với **read aggregation**, thành phần UI nào có thể tiếp tục hoạt động khi một request lỗi là **quy tắc nghiệp vụ**. Đối với **write batch**, không được rollback các writes server đã xác nhận chỉ vì một operation khác lỗi. Hai tình huống có cùng tên “partial failure” nhưng **nghĩa của data consistency khác nhau**.

## 3. Đặt hợp đồng dữ liệu và các invariants trước khi viết test

Để các ví dụ kiểm thử thống nhất, bài dùng một domain nhỏ:

~~~typescript
// task.model.ts
export interface Task {
  readonly id: string;
  readonly version: number; // Tăng đơn điệu theo backend contract.
  readonly title: string;
  readonly done: boolean;
}

export interface DataScope {
  readonly tenantId: string;
  readonly userId: string;
  readonly sessionEpoch: number;
}

export interface ReadRequest {
  readonly id: string;
  readonly requestId: number;
  readonly scope: DataScope;
}

export interface WriteOperation {
  readonly operationId: string;
  readonly taskId: string;
  readonly expectedVersion: number;
  readonly changes: Readonly<Partial<Pick<Task, 'title' | 'done'>>>;
}

export type OperationResult =
  | {
      readonly kind: 'success';
      readonly operationId: string;
      readonly taskId: string;
      readonly task: Task;
    }
  | {
      readonly kind: 'failure';
      readonly operationId: string;
      readonly taskId: string;
      readonly code: 'CONFLICT' | 'VALIDATION' | 'FORBIDDEN';
      readonly serverVersion?: number;
    };

export interface BatchResponse {
  readonly batchId: string;
  readonly results: readonly OperationResult[];
}
~~~

Trong bài, `version` là một số tăng theo hợp đồng server cho **từng task**; không suy rằng mọi backend đều có version hoặc version giữa hai tasks có thể so với nhau. `operationId` là định danh ổn định của một **ý định ghi**, không thay đổi khi retry cùng một logical operation. `requestId` nhận dạng một **lượt đọc**; nó không phải business id và không thay backend `ETag`.

### 3.1. Bộ invariants cần bảo vệ

| Mã | Bất biến | Test âm tính cần FAIL nếu... |
|---|---|---|
| I1 | Response sai `requestId` không ghi vào view latest-only | A đến sau B và ghi đè B |
| I2 | Response sai `scope` không ghi dữ liệu phiên trước | A@epoch10 cập nhật B@epoch11 |
| I3 | Entity ở version 9 không bị hạ xuống 8 | response version 8 commit sau 9 |
| I4 | Response của task-A không làm thay task-B | dùng index thay ID khi apply |
| I5 | Một operation success chỉ được confirmed đúng một lần | duplicate ACK tạo update/lỗi thêm |
| I6 | Partial failure không làm mất các successes độc lập | fail C khiến A/B/D bị rollback |
| I7 | Failure C không được đánh dấu thành công | C bị xóa lỗi nhưng không có confirmed ACK |
| I8 | Missing ACK không tự biến thành failure hoặc success | E bị đánh dấu completed dù chưa biết |
| I9 | Rollback optimistic chỉ hủy overlay của **đúng operation** | fail A làm mất optimistic B |
| I10 | Sau destroy/logout, callback cũ không còn quyền commit | request cũ ghi state mới |
| I11 | Mutation với expectedVersion cũ không được overwrite bản mới ở server | 409/412 bị bỏ qua |
| I12 | Retry không tạo thêm một logical operation | operationId đổi mỗi lần retry |

### 3.2. Cách quyết định oracle

**Oracle** là kết quả đúng **được định nghĩa trước** khi chạy code cần test, chứ không phải kết quả code mới đang trả. Với mỗi case, cần ghi:
- **Given**: state ban đầu, scope, server versions, pending requests/operations.
- **When**: thứ tự phát intent, thứ tự response, lỗi/timeout, logout/destroy.
- **Then**: state đã confirmed, UI projection, pending statuses và side effects HTTP.
- **Not**: các điều **không** được xảy ra, chẳng hạn request A commit sau B, hoặc retry thành công của C áp dụng lại A/B.

Không dùng test chỉ assert “không throw” hoặc “số request bằng 2”; một luồng có thể gửi đúng hai request nhưng cập nhật state sai sau khi phản hồi đảo thứ tự.

## 4. Một response về muộn có thể sai theo nhiều cách

~~~mermaid
flowchart TD
  A["Response đến từ HTTP/SDK"] --> B{"Scope còn hợp lệ?"}
  B -->|Không| X["Bỏ kết quả, không patch state"]
  B -->|Có| C{"Đúng request/operation hiện hành?"}
  C -->|Không| X
  C -->|Có| D{"Đúng entity ID?"}
  D -->|Không| E["Protocol error; không commit"]
  D -->|Có| F{"Version hợp lệ?"}
  F -->|Không| G["Giữ confirmed mới hơn; reconcile"]
  F -->|Có| H["Commit confirmed state"]
~~~

Đây là **một mô hình policy** cho read latest-only. Với write success ACK đã được server xác nhận, **không bỏ qua toàn bộ ACK cũ chỉ vì một request mới đã bắt đầu**: phải kiểm tra operation và reconcile state. Nếu ACK op-A thuộc version 8, nhưng entity đã confirmed version 9 từ op-B, có thể xác nhận op-A để kết thúc pending mà **không hạ canonical version**.

### 4.1. Đừng dùng thứ tự array response làm key

Một anti-pattern với hai GET song song:

~~~typescript
// SAI: completion order không tương ứng input order.
const requestedIds = ['A', 'B'];
let position = 0;

results$.subscribe((task) => {
  entities[requestedIds[position++]] = task;
});
~~~

Nếu B về trước A, app sẽ ghi task B vào key A. Test cần cố tình cho B trả trước, kiểm tra `entities['A'].id==='A'` và `entities['B'].id==='B'`. Luôn dùng **entity ID từ request/validated response**, không index emission.

### 4.2. Đừng dùng “lượt phát cuối” để thay backend version

~~~typescript
// SAI nếu chỉ xét global request time:
state.set(newResponse);
~~~

Latest intent không chứng minh response mới hơn về **dữ liệu server**. Với cache/replica lag, request B mới nhất có thể nhận version 8 dù state hiện tại version 9. Trong case đó, chính sách “không giảm version” cần ưu tiên, đồng thời đánh dấu stale/revalidate nếu sản phẩm yêu cầu.

## 5. Thiết kế tập dữ liệu tối thiểu nhưng đủ bắt lỗi

Một bộ fixtures chủ động đảo thứ tự nên bao gồm cả **cùng entity** lẫn **entity độc lập**:

| Case | Request đầu | Request sau | Kết quả về trước | Oracle |
|---|---|---|---|---|
| R1 | GET task-42 #101 | GET task-42 #102 | #102 v9 | State giữ v9 sau #101 v8 |
| R2 | GET task-A | GET task-B | B thành công | Ghi B theo ID, A ghi sau không làm mất B |
| R3 | GET tenant-A@e10 | GET tenant-B@e11 | B thành công | Response A cũ không xuất hiện trong B |
| R4 | GET task-42 #101 | GET task-42 #102 | #102 thất bại | Policy có thể hiển thị error cho #102; A không tự ghi lại |
| R5 | GET task-42 v9 từ cache mới | GET task-42 v8 từ replica | v8 về sau | Không hạ confirmed v9 |
| R6 | GET task-A | GET task-B | B lỗi 503 | A success vẫn được commit, B error riêng |
| W1 | PATCH task-A op1 | PATCH task-B op2 | op2 thành công trước | Confirm B trước, A vẫn pending |
| W2 | Batch A/B/C | Một response có 2 success + 1 failure | A/B success; C conflict | Không rollback A/B |
| W3 | Batch A/B/C | Response thiếu ACK của C | A/B success; C unknown | Không tự suy C failed |
| W4 | ACK op-old | ACK op-new cùng task | op-new v9 trước op-old v8 | Không hạ version; gắn ACK đúng op |
| W5 | Mutation POST timeout | Retry với same operationId | Retry response về | Không nhân logical operation |
| W6 | Batch toàn HTTP error | Server có thể đã commit vài operations | Không có ACK | Mark unknown, reconciliation |

**Điểm trọng yếu:** nếu một test suite chỉ có R1 mà không có R2/R6/W2/W3, nó bảo vệ stale response ở một nơi nhưng **không bao phủ partial failure hay mapping theo ID**.

## 6. Test phải điều khiển thời gian, không phỏng đoán tốc độ mạng

Tránh dùng:

~~~typescript
// DỄ FLAKY:
await new Promise((resolve) => setTimeout(resolve, 200));
expect(store.task()?.title).toBe('Mới');
~~~

Vì response có thể về trước/sau thời điểm ngủ tùy CI, máy ảo và số tiến trình. Hãy thay bằng:
- `HttpTestingController`: giữ từng GET pending và quyết định **flush B trước A**.
- `TestScheduler.run`: điều khiển chính xác emissions và subscription frames.
- `Subject`/`ReplaySubject` fake gateway: phát success/error theo đúng thứ tự test.
- Deferred Promise: ép `Promise B` resolve trước `Promise A` khi SDK không hỗ trợ cancellation.
- `fakeAsync/tick`: điều khiển `debounceTime`/timers trong Angular test nơi phù hợp.

### 6.1. Hai tầng assertion khác nhau

Test **state**:
- sau B success, confirmed là v9;
- sau A success muộn, confirmed vẫn là v9;
- lỗi C không xóa confirmed A/B;
- missing ACK D vẫn ở unresolved.

Test **network/lifecycle**:
- đã tạo bao nhiêu requests, đúng URL/body hay chưa;
- GET A có bị `cancelled` khi B bắt đầu không;
- owner destroy đã unsubscribe inner chưa;
- retry chỉ gửi operation C/unknown với cùng operationId hay không.

Một test state có thể xanh dù GET A bị leak; một test cancellation có thể xanh nhưng state commit sai từ callback SDK. Cần cả hai lớp.

## 7. Thiết kế một SignalStore có guard theo request, scope và version

Ta tạo store đọc nhiều nhiệm vụ độc lập, đồng thời giữ **chỉ một request hiện hành cho mỗi task ID**. Nó làm rõ ba điều:
- Task A và B được đọc song song; success B không ngăn success A.
- Hai lượt đọc **cùng task A**: lượt mới thay lượt cũ, response cũ không được ghi.
- Khi scope/phiên thay đổi, mọi request cũ bị hủy; không giữ entity cache private của phiên trước.

### 7.1. Contract API và trạng thái đọc

~~~typescript
// task-reader.ts
import { Observable } from 'rxjs';
import { DataScope, Task } from './task.model';

export abstract class TaskReader {
  abstract read(
    scope: DataScope,
    id: string
  ): Observable<Task>;
}
~~~

~~~typescript
// task-read-state.ts
import { DataScope, Task } from './task.model';

export type ReadPhase =
  | 'loading'
  | 'ready'
  | 'error'
  | 'stale';

export interface ReadSlot {
  readonly requestId: number;
  readonly phase: ReadPhase;
  readonly errorCode?: string;
}

export interface TaskReadState {
  readonly scope: DataScope | null;
  readonly entities: Record<string, Task>;
  readonly slots: Record<string, ReadSlot>;
}

export const initialTaskReadState: TaskReadState = {
  scope: null,
  entities: {},
  slots: {},
};

export function sameScope(
  a: DataScope | null,
  b: DataScope
): boolean {
  return a !== null
    && a.tenantId === b.tenantId
    && a.userId === b.userId
    && a.sessionEpoch === b.sessionEpoch;
}
~~~

`slots` lưu trạng thái **per task/request**, không dùng một boolean `isLoading` toàn màn hình. Nếu task A đang loading nhưng B đã ready, một boolean toàn cục sẽ khó phân biệt partial progress. Khi user đổi tenant, store reset cả `entities` lẫn `slots`.

### 7.2. SignalStore với một writer rõ ràng

~~~typescript
// task-read.store.ts
import { inject } from '@angular/core';
import {
  Subscription,
} from 'rxjs';
import {
  patchState,
  signalStore,
  withHooks,
  withMethods,
  withState,
} from '@ngrx/signals';

import { DataScope, Task } from './task.model';
import { TaskReader } from './task-reader';
import {
  TaskReadState,
  initialTaskReadState,
  sameScope,
} from './task-read-state';

export const TaskReadStore = signalStore(
  withState<TaskReadState>(initialTaskReadState),

  withMethods((store, reader = inject(TaskReader)) => {
    const activeById = new Map<string, Subscription>();
    let nextRequestId = 0;
    let disposed = false;

    function cancelAll(): void {
      for (const sub of activeById.values()) {
        sub.unsubscribe();
      }
      activeById.clear();
    }

    function canCommit(
      scope: DataScope,
      id: string,
      requestId: number
    ): boolean {
      return !disposed
        && sameScope(store.scope(), scope)
        && store.slots()[id]?.requestId === requestId;
    }

    return {
      setScope(scope: DataScope): void {
        if (disposed) return;

        // Thay một trong user/tenant/epoch phải xóa private data.
        cancelAll();
        patchState(store, {
          scope,
          entities: {},
          slots: {},
        });
      },

      load(id: string): void {
        if (disposed) return;
        const scope = store.scope();
        if (scope === null) return;

        const requestId = ++nextRequestId;
        activeById.get(id)?.unsubscribe();
        activeById.delete(id);

        patchState(store, (state) => ({
          slots: {
            ...state.slots,
            [id]: { requestId, phase: 'loading' as const },
          },
        }));

        const subscription = reader.read(scope, id).subscribe({
          next: (task: Task) => {
            if (!canCommit(scope, id, requestId)) return;

            if (task.id !== id) {
              patchState(store, (state) => ({
                slots: {
                  ...state.slots,
                  [id]: {
                    requestId,
                    phase: 'error' as const,
                    errorCode: 'WRONG_ENTITY',
                  },
                },
              }));
              return;
            }

            const existing = store.entities()[id];

            if (existing && task.version < existing.version) {
              // Response đã được nhận nhưng server version cũ.
              // Không xóa confirmed newer entity.
              patchState(store, (state) => ({
                slots: {
                  ...state.slots,
                  [id]: { requestId, phase: 'stale' as const },
                },
              }));
              return;
            }

            patchState(store, (state) => ({
              entities: {
                ...state.entities,
                [id]: task,
              },
              slots: {
                ...state.slots,
                [id]: { requestId, phase: 'ready' as const },
              },
            }));
          },

          error: () => {
            if (!canCommit(scope, id, requestId)) return;

            patchState(store, (state) => ({
              slots: {
                ...state.slots,
                [id]: {
                  requestId,
                  phase: 'error' as const,
                  errorCode: 'READ_FAILED',
                },
              },
            }));
          },
        });

        activeById.set(id, subscription);
      },

      release(): void {
        if (disposed) return;
        disposed = true;
        cancelAll();
      },
    };
  }),

  withHooks({
    onDestroy(store) {
      store.release();
    },
  })
);
~~~

**Các điểm thiết kế cần đọc kỹ:**

1. `TaskReader` trừu tượng hóa network; test có thể cung cấp fake, production dùng `HttpClient`.
2. `Map<string,Subscription>` có scope theo **một instance store**; khi `setScope`, `cancelAll` dọn requests cũ.
3. `requestId` tăng với mỗi `load`; hai requests cùng ID nhưng khác lượt được phân biệt. Một response A đến sau response B không còn quyền commit nếu A không còn là request hiện hành.
4. `sameScope` so tenant, user và epoch; đồng nhất entity ID không đủ để cho phép ghi.
5. `task.version < existing.version` được từ chối. Nếu B đã confirmed v9 rồi request mới C trả v8, state vẫn v9.
6. Status `error` hoặc `stale` nằm ở **task tương ứng**, không làm xóa task khác đã confirmed.
7. `onDestroy` dọn active subscriptions theo DI owner. Nếu store được provide ở root thì root destroy mới gọi hook; **logout phải gọi `setScope`/reset** qua auth coordinator, không chờ destroy.

**Giới hạn của bản mẫu:** `reader.read` được giả định là Observable cold, dùng network response hữu hạn. Với Observable phát đồng bộ và complete ngay, `activeById` có thể lưu một `Subscription.closed` cho đến lần load hoặc release sau; điều này không giữ inner work đang active nhưng production có thể dọn Map entry khi finalize bằng kỹ thuật phù hợp với synchronous completion. Mẫu không tự retry, không xử lý cache TTL, không validate JSON schema ở runtime. `setScope` đang chủ động reset cả cache kể cả khi gọi lặp lại cùng scope; nếu ứng dụng muốn bảo toàn cache khi không đổi scope, phải ghi thành rule khác và test riêng.

## 8. Fake reader để cố định thứ tự response mà không cần delay

Để test store trực tiếp, dùng một fake giữ các `Subject` tương ứng từng lượt request. Nó cho phép chủ động phát success, error hoặc complete từ phía test.

~~~typescript
// controllable-task-reader.ts
import {
  Observable,
  Subject,
} from 'rxjs';

import { DataScope, Task } from './task.model';
import { TaskReader } from './task-reader';

export interface ReadCall {
  readonly id: string;
  readonly scope: DataScope;
  readonly source: Subject<Task>;
  activeSubscribers: number;
  teardownCount: number;
}

export class ControllableTaskReader extends TaskReader {
  readonly calls: ReadCall[] = [];

  read(scope: DataScope, id: string): Observable<Task> {
    const call: ReadCall = {
      id,
      scope,
      source: new Subject<Task>(),
      activeSubscribers: 0,
      teardownCount: 0,
    };
    this.calls.push(call);

    return new Observable<Task>((observer) => {
      call.activeSubscribers++;

      const inner = call.source.subscribe(observer);

      return () => {
        inner.unsubscribe();
        call.activeSubscribers--;
        call.teardownCount++;
      };
    });
  }

  succeed(callIndex: number, task: Task): void {
    const call = this.calls[callIndex];
    if (!call) throw new Error('Không có read call.');
    call.source.next(task);
    call.source.complete();
  }

  fail(callIndex: number, error: unknown): void {
    const call = this.calls[callIndex];
    if (!call) throw new Error('Không có read call.');
    call.source.error(error);
  }
}
~~~

Một số assertions quan trọng:
- `calls[0].activeSubscribers===0` sau khi load lại cùng ID hoặc đổi scope.
- `calls[1].activeSubscribers===1` nếu B vẫn pending.
- `calls[0].source.next(...)` sau khi không còn subscribers không được làm đổi state.
- `teardownCount` tăng khi complete, error **hoặc** unsubscribe; muốn phân biệt nguyên nhân, cần theo dõi thêm cờ `cancelled`/notification.

Không dùng `ReplaySubject` cho fake này nếu không chủ đích muốn replay kết quả tới late subscribers. Một fake replay sai có thể tạo failure không có trong HTTP thật.

## 9. Test SignalStore: B trả trước A trên hai entity độc lập

Khi A và B thuộc **hai entities khác nhau**, cả hai success phải được giữ, dù phản hồi đảo thứ tự. Đó là test khác với “latest-only cùng ID”.

~~~typescript
// task-read.store.spec.ts
import { TestBed } from '@angular/core/testing';
import { TaskReader } from './task-reader';
import { TaskReadStore } from './task-read.store';
import { ControllableTaskReader } from './controllable-task-reader';

const scopeA = {
  tenantId: 'tenant-A',
  userId: 'user-1',
  sessionEpoch: 10,
} as const;

const taskA = {
  id: 'A', title: 'Alpha', done: false, version: 3,
} as const;

const taskB = {
  id: 'B', title: 'Beta', done: true, version: 7,
} as const;

describe('TaskReadStore reverse responses', () => {
  let reader: ControllableTaskReader;

  beforeEach(() => {
    reader = new ControllableTaskReader();
    TestBed.configureTestingModule({
      providers: [
        TaskReadStore,
        { provide: TaskReader, useValue: reader },
      ],
    });
  });

  it('B thành công trước A nhưng cả hai đều được giữ đúng ID', () => {
    const store = TestBed.inject(TaskReadStore);
    store.setScope(scopeA);

    store.load('A');
    store.load('B');

    expect(reader.calls.map((c) => c.id)).toEqual(['A', 'B']);
    expect(store.slots()['A'].phase).toBe('loading');
    expect(store.slots()['B'].phase).toBe('loading');

    // Đảo chiều phản hồi: B trước, A sau.
    reader.succeed(1, taskB);

    expect(store.entities()['B']).toEqual(taskB);
    expect(store.entities()['A']).toBeUndefined();
    expect(store.slots()['B'].phase).toBe('ready');
    expect(store.slots()['A'].phase).toBe('loading');

    reader.succeed(0, taskA);

    expect(store.entities()['A']).toEqual(taskA);
    expect(store.entities()['B']).toEqual(taskB);
    expect(Object.keys(store.entities()).sort())
      .toEqual(['A', 'B']);
  });
});
~~~

**Test này sẽ fail** nếu implementation cập nhật một `currentTask` duy nhất bất kể entity ID, hoặc dùng index của response. Nó sẽ **không** fail nếu cùng-entity request mới bị response cũ ghi đè, vì A và B là hai entities khác nhau. Hai tình huống phải có **hai tests**.

### 9.1. So sánh theo keys, không dựa object insertion order

`Record<string,Task>` dùng các keys để lookup. Nếu UI cần thứ tự danh sách A/B ổn định, cần một `ids` array hoặc sort policy được công bố độc lập. Test hash map đúng key chưa chứng minh thứ tự trình bày trên DOM đúng. Đừng dùng thứ tự `Object.values(entities)` như một contract trừ khi được thiết kế rõ.

## 10. Test SignalStore: cùng ID, request mới thay request cũ

~~~typescript
it('cùng ID: B là current, A cũ không thể commit sau B', () => {
  const store = TestBed.inject(TaskReadStore);
  store.setScope(scopeA);

  store.load('A'); // Request 1.
  const requestA = reader.calls[0];

  store.load('A'); // Request 2, hủy 1.
  const requestB = reader.calls[1];

  expect(requestA.activeSubscribers).toBe(0);
  expect(requestA.teardownCount).toBe(1);
  expect(requestB.activeSubscribers).toBe(1);

  reader.succeed(1, {
    id: 'A',
    version: 9,
    title: 'Task A mới',
    done: true,
  });

  expect(store.entities()['A'].version).toBe(9);
  expect(store.entities()['A'].title).toBe('Task A mới');

  // Cố tình phát kết quả phiên cũ sau khi B xong.
  // Subject A đã mất subscriber nên không ghi vào store.
  reader.succeed(0, {
    id: 'A',
    version: 8,
    title: 'Task A cũ',
    done: false,
  });

  expect(store.entities()['A'].version).toBe(9);
  expect(store.entities()['A'].title).toBe('Task A mới');
  expect(store.slots()['A'].phase).toBe('ready');
});
~~~

**Điểm cần trung thực:** fake `Subject` đã unsubscribe A, nên event A muộn **không đi tới callback**. Test này chứng minh **cancellation và state không đổi**, nhưng nó chưa chứng minh guard xử lý đúng với một **Promise không thể hủy** hoặc một SDK gọi callback trực tiếp sau destroy. Ta sẽ có test riêng dùng deferred Promise ở mục 15.

### 10.1. Request mới thất bại: không hồi sinh request cũ

~~~typescript
it('B lỗi, A cũ không được dùng như kết quả thay thế', () => {
  const store = TestBed.inject(TaskReadStore);
  store.setScope(scopeA);

  store.load('A'); // Old A.
  store.load('A'); // New B, replaces A.

  reader.fail(1, new Error('503'));

  expect(store.slots()['A'].phase).toBe('error');
  expect(store.slots()['A'].errorCode).toBe('READ_FAILED');

  reader.succeed(0, {
    id: 'A', title: 'Cũ', done: false, version: 1,
  });

  expect(store.entities()['A']).toBeUndefined();
  expect(store.slots()['A'].phase).toBe('error');
});
~~~

Điều đó **không** có nghĩa ứng dụng không bao giờ được hiển thị stale cache. Nếu business policy cho phép `stale-while-revalidate`, nó phải hiển thị cache với nhãn `stale` rõ ràng, không lặng lẽ chuyển response A cũ thành **confirmed current result B**.

## 11. Test version monotonic: B mới hơn A nhưng data cũ hơn

Trong test R5, ta cần thêm một request mới **sau khi đã có confirmed v9**, rồi cho gateway trả v8.

~~~typescript
it('không hạ confirmed version 9 xuống 8', () => {
  const store = TestBed.inject(TaskReadStore);
  store.setScope(scopeA);

  store.load('A');
  reader.succeed(0, {
    id: 'A', title: 'V9', done: true, version: 9,
  });

  expect(store.entities()['A'].version).toBe(9);

  // Request mới được mở hợp lệ, nhưng replica trả bản cũ.
  store.load('A');

  reader.succeed(1, {
    id: 'A', title: 'V8 từ replica', done: false, version: 8,
  });

  expect(store.entities()['A'].version).toBe(9);
  expect(store.entities()['A'].title).toBe('V9');
  expect(store.slots()['A'].phase).toBe('stale');
});
~~~

Kết quả `phase:'stale'` khác `phase:'error'`: backend đã phản hồi một bản dữ liệu đọc được nhưng **không đáp ứng yêu cầu freshness** theo version contract. UI có thể hiển thị confirmed v9 và cảnh báo cache stale; đừng ghi đè v9 bằng v8 rồi đánh dấu ready.

### 11.1. Response trả sai entity ID

~~~typescript
it('request A không được nhận payload của B', () => {
  const store = TestBed.inject(TaskReadStore);
  store.setScope(scopeA);

  store.load('A');
  reader.succeed(0, {
    id: 'B', title: 'Sai đối tượng', done: false, version: 4,
  });

  expect(store.entities()['A']).toBeUndefined();
  expect(store.entities()['B']).toBeUndefined();
  expect(store.slots()['A'].phase).toBe('error');
  expect(store.slots()['A'].errorCode).toBe('WRONG_ENTITY');
});
~~~

Test này chống lỗi gateway hoặc mapper làm lệch ID. Trong ứng dụng thực, còn phải validate schema/authorization; TypeScript generic của `HttpClient` không xác thực JSON runtime.

## 12. Angular HttpTestingController: chủ động flush B trước A

`HttpTestingController` rất thích hợp khi thực implementation dùng `HttpClient`. Thay vì test ngủ rồi chờ mạng, ta **giữ hai HTTP requests chưa hoàn tất** và gọi `flush` theo thứ tự muốn tái hiện.

### 12.1. HTTP adapter implements TaskReader

~~~typescript
// http-task-reader.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

import { Task, DataScope } from './task.model';
import { TaskReader } from './task-reader';

@Injectable()
export class HttpTaskReader extends TaskReader {
  private readonly http = inject(HttpClient);

  read(scope: DataScope, id: string): Observable<Task> {
    return this.http.get<Task>(
      '/api/tasks/' + encodeURIComponent(id),
      {
        headers: {
          'X-Tenant-Context': scope.tenantId,
        },
      }
    );
  }
}
~~~

**Đây là HTTP adapter học tập.** Header tenant chỉ minh họa request context, không phải authentication; backend phải xác định quyền từ session/token đã được chứng thực. `get<Task>` chỉ gán kiểu TypeScript, **không** bảo đảm payload hợp lệ tại runtime. Một gateway production nên validate schema, identity, version và error codes trước khi commit.

### 12.2. Host component sở hữu đúng một SignalStore instance

~~~typescript
// task-read-host.component.ts
import {
  Component,
  inject,
} from '@angular/core';
import { TaskReadStore } from './task-read.store';

@Component({
  selector: 'app-task-read-host',
  standalone: true,
  providers: [TaskReadStore],
  template: '',
})
export class TaskReadHostComponent {
  readonly store = inject(TaskReadStore);
}
~~~

Điểm quan trọng: **store được provide ở component**, vì vậy test tạo fixture và lấy `fixture.componentInstance.store`, không gọi `TestBed.inject(TaskReadStore)` như thể store được root-provided.

### 12.3. Hai entities song song, B flush trước A

~~~typescript
// task-read-http.spec.ts
import { TestBed } from '@angular/core/testing';
import {
  provideHttpClient,
} from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

import { TaskReader } from './task-reader';
import { HttpTaskReader } from './http-task-reader';
import { TaskReadHostComponent } from './task-read-host.component';

it('HTTP: B về trước A, store vẫn giữ hai entity đúng ID', () => {
  TestBed.configureTestingModule({
    imports: [TaskReadHostComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      HttpTaskReader,
      {
        provide: TaskReader,
        useExisting: HttpTaskReader,
      },
    ],
  });

  const fixture = TestBed.createComponent(TaskReadHostComponent);
  const store = fixture.componentInstance.store;
  const http = TestBed.inject(HttpTestingController);

  store.setScope(scopeA);
  store.load('A');
  store.load('B');

  const requestA = http.expectOne('/api/tasks/A');
  const requestB = http.expectOne('/api/tasks/B');

  expect(requestA.request.method).toBe('GET');
  expect(requestB.request.method).toBe('GET');
  expect(requestA.request.headers.get('X-Tenant-Context'))
    .toBe('tenant-A');

  // Chủ động đảo thứ tự trả về:
  requestB.flush({
    id: 'B', version: 7, title: 'B mới', done: true,
  });

  expect(store.entities()['B'].version).toBe(7);
  expect(store.entities()['A']).toBeUndefined();

  requestA.flush({
    id: 'A', version: 3, title: 'A hoàn tất sau', done: false,
  });

  expect(store.entities()['A'].version).toBe(3);
  expect(store.entities()['B'].version).toBe(7);

  fixture.destroy();
  http.verify();
});
~~~

Đây là test R2. Hai requests đang active, `expectOne` tìm đúng từng URL, B được `flush` trước. Không cần `fakeAsync` vì không có debounce/timer ở pipeline này.

### 12.4. Cùng URL: request A bị cancel khi B thay thế

~~~typescript
it('HTTP cùng ID: request đầu bị cancel, request sau thắng', () => {
  // TestBed cấu hình y như mục 12.3, mỗi it có injector mới.
  const fixture = TestBed.createComponent(TaskReadHostComponent);
  const store = fixture.componentInstance.store;
  const http = TestBed.inject(HttpTestingController);

  store.setScope(scopeA);

  store.load('A');
  const old = http.expectOne('/api/tasks/A');

  store.load('A');
  expect(old.cancelled).toBeTrue();

  const current = http.expectOne('/api/tasks/A');
  expect(current.cancelled).toBeFalse();

  current.flush({
    id: 'A',
    version: 9,
    title: 'Hiện hành',
    done: true,
  });

  expect(store.entities()['A'].version).toBe(9);

  fixture.destroy();
  http.verify({ ignoreCancelled: true });
});
~~~

**Lưu ý về test code:** snippet 12.4 giả định có `beforeEach` chung đã cấu hình TestBed như 12.3. Khi chép vào file `.spec.ts` riêng, cần chuyển phần `TestBed.configureTestingModule` vào `beforeEach` hoặc lặp lại trong test. Không viết `old.flush(...)` sau khi `old.cancelled===true`: Angular testing transport có thể từ chối flush request đã bị cancel, và cách đó không mô phỏng một SDK Promise bỏ qua unsubscribe. Để kiểm tra callback đến muộn **bất chấp cancel**, dùng deferred Promise ở mục 15.

### 12.5. Owner destroy khi request vẫn pending

~~~typescript
it('destroy component hủy GET đang chờ', () => {
  const fixture = TestBed.createComponent(TaskReadHostComponent);
  const store = fixture.componentInstance.store;
  const http = TestBed.inject(HttpTestingController);

  store.setScope(scopeA);
  store.load('A');

  const pending = http.expectOne('/api/tasks/A');
  expect(pending.cancelled).toBeFalse();

  fixture.destroy();

  expect(pending.cancelled).toBeTrue();
  http.verify({ ignoreCancelled: true });
});
~~~

Đây là test vòng đời **component owner**; nếu store bị chuyển lên root, `fixture.destroy()` không nhất thiết làm store bị hủy. Bởi vậy `pending.cancelled===true` là regression test hữu ích cho provider scope.

### 12.6. `verify()` và `verify({ignoreCancelled:true})` không có cùng ý nghĩa

- `http.expectOne`/`match` lấy requests khỏi tập chưa matched.
- `http.verify()` xác nhận không còn requests chưa được xử lý/matched theo tiêu chí controller.
- Khi một testcase **cố ý cancel** HTTP, `verify({ignoreCancelled:true})` có thể phù hợp.
- Nhưng `ignoreCancelled:true` **không thay assertion `TestRequest.cancelled`**. Nếu dùng nó khắp suite, bạn có thể bỏ sót việc một request bị hủy ngoài ý muốn.

Nên để những assertions trực tiếp về request count, URL, body, headers và cancellation là bằng chứng chính, sau đó `verify` làm bước vệ sinh.

## 13. HTTP error ở một entity không được xóa entity thành công khác

Một test partial read failure cơ bản có B thành công, A lỗi 503:

~~~typescript
it('GET A lỗi 503, B đã ready vẫn giữ dữ liệu', () => {
  const fixture = TestBed.createComponent(TaskReadHostComponent);
  const store = fixture.componentInstance.store;
  const http = TestBed.inject(HttpTestingController);

  store.setScope(scopeA);
  store.load('A');
  store.load('B');

  const requestA = http.expectOne('/api/tasks/A');
  const requestB = http.expectOne('/api/tasks/B');

  requestB.flush({
    id: 'B', version: 7, title: 'Beta', done: true,
  });

  requestA.flush(
    { code: 'TEMPORARY_ERROR' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  expect(store.entities()['B'].version).toBe(7);
  expect(store.entities()['A']).toBeUndefined();

  expect(store.slots()['B'].phase).toBe('ready');
  expect(store.slots()['A'].phase).toBe('error');
  expect(store.slots()['A'].errorCode).toBe('READ_FAILED');

  fixture.destroy();
  http.verify();
});
~~~

**Test này phải fail** nếu code:
- Khi A lỗi, `patchState({entities:{}})` xóa B đã confirmed.
- Dùng một `status:'error'` toàn feature làm UI ẩn mọi dữ liệu đã tải thành công dù nghiệp vụ cho phép partial.
- Coi A lỗi là một `Task` rỗng rồi ghi state ready.
- Kết thúc outer command stream sau một lỗi khiến các requests hợp lệ về sau không còn xử lý.

Nếu UI thực sự yêu cầu **all-or-nothing read** (ví dụ cần cả permissions và data mới được mở trang), phải viết hợp đồng riêng; đừng áp partial-ready cho dữ liệu phụ thuộc bảo mật.

## 14. Marble test: chứng minh mergeMap có thể đảo thứ tự, switchMap loại cũ

`TestScheduler.run` dùng virtual frames. Sau đây là một kịch bản có A được outer phát trước B, nhưng B phản hồi trước A:

~~~text
Outer:   -a-b----|
          A@1 B@3 complete@8

Inner A: ------a|  (emit sau 6 frames; A result @7)
Inner B: -b|       (emit sau 1 frame; B result @4)

mergeMap output:   B@4, A@7
switchMap output:  B@4 (A unsubscribe @3)
~~~

### 14.1. mergeMap: A và B đều được quan sát

~~~typescript
// reverse-order.marble.spec.ts
import {
  mergeMap,
  switchMap,
} from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('mergeMap nhận B trước A dù outer A trước B', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions,
  }) => {
    const outer$ = hot('-a-b----|');
    const a$ = cold('------a|');
    const b$ = cold('-b|');

    const result$ = outer$.pipe(
      mergeMap((id) => id === 'a' ? a$ : b$)
    );

    expectObservable(result$).toBe('----b--a|');
    expectSubscriptions(a$.subscriptions).toBe('-^------!');
    expectSubscriptions(b$.subscriptions).toBe('---^-!');
  });
});
~~~

Trong kịch bản này, A phát ở frame 7 trong khi B đã phát ở frame 4; nếu subscriber set `state.task=response`, state cuối sẽ là A **dù ý định B mới hơn**. `mergeMap` không sai cho hai **entities độc lập**; sai là dùng kết quả không gắn identity để cập nhật một slot “hiện hành”.

### 14.2. switchMap: request A bị unsubscribe khi B đến

~~~typescript
it('switchMap chỉ nhận B và hủy inner A ở frame 3', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions,
  }) => {
    const outer$ = hot('-a-b----|');
    const a$ = cold('------a|');
    const b$ = cold('-b|');

    const result$ = outer$.pipe(
      switchMap((id) => id === 'a' ? a$ : b$)
    );

    expectObservable(result$).toBe('----b---|');
    expectSubscriptions(a$.subscriptions).toBe('-^-!');
    expectSubscriptions(b$.subscriptions).toBe('---^-!');
  });
});
~~~

`expectObservable` chứng minh chỉ B đi ra; `expectSubscriptions` chứng minh A unsubscribe **ngay frame 3**. Nếu chỉ kiểm tra output, một pipeline có thể không commit A nhờ guard nhưng vẫn bỏ quên subscription A, gây phí network và memory.

### 14.3. Khi nào concatMap mới phù hợp?

Với **lệnh ghi cần tuần tự**, `concatMap` giữ một inner active mỗi lúc, bắt đầu command B sau khi command A hoàn tất. Đó là semantics khác **latest-only read**; không đổi `concatMap(PATCH)` thành `switchMap(PATCH)` chỉ để né phản hồi đảo thứ tự. Muốn giữ mọi lệnh ghi mà vẫn có concurrency giữa **các entity khác nhau**, thiết kế per-entity serialization và global budget có hạn, kèm version/CAS từ backend.

### 14.4. Đừng lầm marble test với HTTP integration test

Marble kiểm tra hành vi RxJS theo clock ảo; nó không tự chứng minh HTTP URL, headers, injector owner hay backend transaction đúng. `HttpTestingController` ở mục 12–13 kiểm tra các ranh giới đó. Hai loại test nên song hành, không chọn một thay cho tất cả.

## 15. Deferred Promise: test kết quả muộn không bị unsubscribe

`switchMap` rất hữu ích với Observable của `HttpClient`, nhưng một SDK có thể trả native `Promise` đã bắt đầu và **không thể thật sự hủy công việc**. Dù bọc Promise bằng `from(promise)` làm subscriber không nhận emission sau unsubscribe, side effect hoặc callback trực tiếp của SDK vẫn có thể diễn ra. Với nguồn không tuân RxJS cancellation, cần bảo vệ ngay tại **điểm commit state**.

### 15.1. Loader có generation + scope guard

~~~typescript
// guarded-task-loader.ts
import { signal } from '@angular/core';

import { Task, DataScope } from './task.model';
import { sameScope } from './task-read-state';

export function createGuardedTaskLoader() {
  const scope = signal<DataScope | null>(null);
  const task = signal<Task | null>(null);

  let generation = 0;
  let disposed = false;

  return {
    scope: scope.asReadonly(),
    task: task.asReadonly(),

    changeScope(next: DataScope | null): void {
      if (disposed) return;
      generation++;
      scope.set(next);
      task.set(null);
    },

    async load(
      id: string,
      fetch: () => Promise<Task>,
    ): Promise<void> {
      if (disposed || scope() === null) return;

      const capturedScope = scope()!;
      const myGeneration = ++generation;
      task.set(null);

      try {
        const result = await fetch();

        if (
          disposed
          || myGeneration !== generation
          || !sameScope(scope(), capturedScope)
          || result.id !== id
        ) {
          return;
        }

        const current = task();
        if (current && result.version < current.version) return;

        task.set(result);
      } catch {
        // Trong ví dụ, giữ task null.
        // Production cần public error state cho đúng request.
      }
    },

    release(): void {
      if (disposed) return;
      disposed = true;
      generation++;
      scope.set(null);
      task.set(null);
    },
  };
}
~~~

**Giới hạn cố ý:** loader này bảo vệ **một slot task hiện hành**, không phải cache nhiều entities. Vì `load` reset `task` ngay, kiểm tra version so với `task()` chỉ hữu ích nếu có write/refresh state trong cùng lượt trước callback; để bảo vệ monotonic cache xuyên nhiều loads, phải lưu confirmed version riêng như `TaskReadStore` ở mục 7. Nó cũng chưa expose error status; mục 15 chỉ minh họa callback cancellation guard.

### 15.2. Deferred helper và test B resolve trước A

~~~typescript
function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (error: unknown) => void;

  const promise = new Promise<T>((ok, fail) => {
    resolve = ok;
    reject = fail;
  });

  return { promise, resolve, reject };
}

it('Promise A đến muộn không ghi đè B', async () => {
  const loader = createGuardedTaskLoader();
  loader.changeScope(scopeA);

  const A = deferred<Task>();
  const B = deferred<Task>();

  const pendingA = loader.load('A', () => A.promise);
  const pendingB = loader.load('B', () => B.promise);

  B.resolve({
    id: 'B', version: 9, title: 'Mới', done: true,
  });
  await pendingB;

  expect(loader.task()?.id).toBe('B');

  A.resolve({
    id: 'A', version: 8, title: 'Cũ', done: false,
  });
  await pendingA;

  expect(loader.task()?.id).toBe('B');
  expect(loader.task()?.version).toBe(9);
});
~~~

Không cần `setTimeout`; test kiểm soát chính xác thứ tự resolve. Khi A resolve, **generation đã đổi** từ lúc load B, nên A bị bỏ trước `task.set`.

### 15.3. Test đổi tenant và release trước khi Promise xong

~~~typescript
it('callback tenant A không ghi sang tenant B', async () => {
  const loader = createGuardedTaskLoader();
  const A = deferred<Task>();

  loader.changeScope(scopeA);
  const pendingA = loader.load('A', () => A.promise);

  const scopeB: DataScope = {
    tenantId: 'tenant-B',
    userId: 'user-2',
    sessionEpoch: 11,
  };

  loader.changeScope(scopeB);

  A.resolve({
    id: 'A', version: 3, title: 'Private A', done: false,
  });
  await pendingA;

  expect(loader.scope()).toEqual(scopeB);
  expect(loader.task()).toBeNull();
});

it('release chặn commit của Promise đang chờ', async () => {
  const loader = createGuardedTaskLoader();
  const taskPromise = deferred<Task>();

  loader.changeScope(scopeA);
  const pending = loader.load('A', () => taskPromise.promise);

  loader.release();
  taskPromise.resolve({
    id: 'A', version: 3, title: 'Muộn', done: false,
  });
  await pending;

  expect(loader.task()).toBeNull();
  expect(loader.scope()).toBeNull();
});
~~~

**Lưu ý về test coverage:** hai tests này chứng minh guard của **helper**. Để chứng minh Angular provider thực sự gọi `release` ở `withHooks.onDestroy`/`DestroyRef.onDestroy`, hãy có integration test tạo fixture, destroy, rồi resolve Promise. Không suy “helper pass” thành “DI lifecycle pass”.

## 16. Mô hình batch write: một ACK cho mỗi operation, không phải một boolean

Đối với writes, nguồn sự thật cuối cùng là **server-confirmed state**. Client có thể hiển thị optimistic overlay, nhưng không được nhập nhằng “đã nhận để gửi” với “server đã xác nhận”. Ta xây state mẫu có **tối đa một pending operation trên mỗi task**. Chính sách này có chủ đích để tránh phải giải quyết chuỗi writes cùng entity trong cùng một ví dụ; cách serialize nhiều writes theo task sẽ được trình bày ở mục 21.

### 16.1. Tách confirmed, pending và failure

~~~typescript
// task-write-state.ts
import {
  BatchResponse,
  OperationResult,
  Task,
  WriteOperation,
} from './task.model';

export type PendingPhase = 'inFlight' | 'unknown';

export interface PendingWrite {
  readonly operation: WriteOperation;
  readonly phase: PendingPhase;
}

export interface WriteFailure {
  readonly operationId: string;
  readonly code: 'CONFLICT' | 'VALIDATION' | 'FORBIDDEN';
  readonly serverVersion?: number;
}

export interface TaskWriteState {
  readonly confirmed: Record<string, Task>;
  readonly pendingByTask: Record<string, PendingWrite>;
  readonly failuresByTask: Record<string, WriteFailure>;
  readonly protocolErrors: readonly string[];
}
~~~

Một `TaskWriteState` tại thời điểm có hai operations:

~~~text
confirmed:
  task-A v1 title="A trên server"
  task-B v4 title="B trên server"

pendingByTask:
  task-A → {operationId:"op-1", expectedVersion:1, title:"A mới"}
  task-B → {operationId:"op-2", expectedVersion:4, done:true}

visible UI (có optimistic overlay):
  task-A title="A mới" (badge: Đang lưu)
  task-B done=true     (badge: Đang lưu)

confirmed vẫn là v1/v4 cho tới ACK.
~~~

`failuresByTask` giữ lỗi đã xác nhận để UI hiển thị và người dùng quyết định retry/reconcile. `protocolErrors` ghi tình huống response không đáp ứng hợp đồng (wrong ID, duplicate ACK, sai version) thay vì lặng lẽ ghi đè canonical state.

### 16.2. Hàm đọc view với optimistic overlay

~~~typescript
export function visibleTask(
  state: TaskWriteState,
  taskId: string
): Task | null {
  const confirmed = state.confirmed[taskId];
  if (!confirmed) return null;

  const pending = state.pendingByTask[taskId];
  if (!pending) return confirmed;

  return {
    ...confirmed,
    ...pending.operation.changes,
  };
}

export function writeStatus(
  state: TaskWriteState,
  taskId: string
): 'confirmed' | 'pending' | 'unknown' | 'failed' {
  const pending = state.pendingByTask[taskId];

  if (pending?.phase === 'unknown') return 'unknown';
  if (pending) return 'pending';
  if (state.failuresByTask[taskId]) return 'failed';

  return 'confirmed';
}
~~~

Một overlay `unknown` ở đây vẫn có thể hiển thị giá trị user vừa thao tác, **nhưng phải có nhãn “Chưa rõ đã lưu”**, không được báo “Đã lưu”. Một sản phẩm khác có thể chọn ẩn optimistic overlay khi unknown; đó là business policy cần được test. Bài chọn giữ overlay với trạng thái `unknown` để phân biệt view draft và confirmed.

## 17. Nhận một operation vào queue không đồng nghĩa đã confirmed

Trước khi gửi network, kiểm tra operation hợp lệ và tránh hai pending writes trên cùng task:

~~~typescript
// task-write-transitions.ts
import {
  TaskWriteState,
  PendingWrite,
} from './task-write-state';
import {
  WriteOperation,
  OperationResult,
  BatchResponse,
} from './task.model';

export function beginWrite(
  state: TaskWriteState,
  operation: WriteOperation
): TaskWriteState {
  const task = state.confirmed[operation.taskId];

  if (!task) {
    throw new Error('Task không tồn tại trong confirmed cache.');
  }

  if (state.pendingByTask[operation.taskId]) {
    throw new Error('Task đã có write pending; cần serialize.');
  }

  if (Object.values(state.pendingByTask).some((entry) =>
    entry.operation.operationId === operation.operationId
  )) {
    throw new Error('operationId đã được dùng cho một task khác.');
  }

  if (operation.expectedVersion !== task.version) {
    throw new Error('ExpectedVersion không trùng confirmed version.');
  }

  return {
    ...state,
    pendingByTask: {
      ...state.pendingByTask,
      [operation.taskId]: {
        operation,
        phase: 'inFlight',
      },
    },
    failuresByTask: Object.fromEntries(
      Object.entries(state.failuresByTask)
        .filter(([id]) => id !== operation.taskId)
    ),
  };
}
~~~

`Object.fromEntries` trả object có các key từ danh sách entries; với các codebase TypeScript target cũ cần hỗ trợ ES2019+ hoặc viết immutable omit helper. Khi dùng state chuẩn hóa, nên tránh copy toàn bộ map quá nhiều ở một batch cực lớn; ví dụ tập trung vào correctness và dễ kiểm thử.

### 17.1. Chỉ operation được chấp nhận mới có overlay

Nếu `beginWrite` throw do version mismatch hoặc đang có pending cùng task, UI phải báo lỗi/đợi chứ không được tự đánh dấu “đang lưu”. Nếu nguồn event phát nhanh, xếp hàng `concatMap` có giới hạn hoặc từ chối minh bạch theo policy; việc một click vào `Subject` không bảo đảm lệnh đã bền trên server.

### 17.2. Một operationId phải duy trì qua retry

Ví dụ user click Save một lần tạo `operationId='op-123'`. Nếu request timeout rồi retry, vẫn cần dùng **cùng operationId** (khi backend có idempotency contract). Nếu mỗi retry tạo `op-124`, backend có thể xem đó là một thao tác nghiệp vụ mới, làm tăng version hoặc tạo duplicate audit.

## 18. Apply ACK: đúng operation, đúng task, version hợp lệ

Hàm xử lý một server ACK phải bảo đảm:

1. ACK thuộc **pending operation ID hiện hành** của task.
2. ID task của ACK khớp với task trong pending.
3. Một success có payload task đúng ID và version hợp lệ.
4. ACK cũ không làm giảm confirmed version.
5. Failure xóa **chỉ overlay tương ứng**, giữ confirmed task và failures của những task khác.
6. Duplicate ACK không áp dụng lại sau khi operation đã resolved.

### 18.1. Pure transition xử lý một result

~~~typescript
// task-write-transitions.ts (tiếp)
export function applyOperationResult(
  state: TaskWriteState,
  result: OperationResult
): TaskWriteState {
  const pending = state.pendingByTask[result.taskId];
  if (
    !pending
    || pending.operation.operationId !== result.operationId
  ) {
    // Duplicate ACK hoặc response thuộc operation đã bị thay.
    // Telemetry có thể ghi nhận, nhưng không patch state.
    return state;
  }

  const taskId = result.taskId;
  const operation = pending.operation;

  if (result.kind === 'success') {
    const confirmed = state.confirmed[taskId];

    const invalidPayload =
      result.task.id !== taskId
      || result.task.version <= operation.expectedVersion
      || (
        confirmed !== undefined
        && result.task.version < confirmed.version
      );

    if (invalidPayload) {
      return {
        ...state,
        pendingByTask: {
          ...state.pendingByTask,
          [taskId]: { ...pending, phase: 'unknown' },
        },
        protocolErrors: [
          ...state.protocolErrors,
          'ACK_INVALID:' + result.operationId,
        ],
        // Không xóa pending; cần reconcile với server.
      };
    }

    const { [taskId]: _pending, ...restPending } =
      state.pendingByTask;

    const { [taskId]: _oldError, ...restFailures } =
      state.failuresByTask;

    return {
      ...state,
      confirmed: {
        ...state.confirmed,
        [taskId]: result.task,
      },
      pendingByTask: restPending,
      failuresByTask: restFailures,
    };
  }

  // result.kind === 'failure' là thất bại đã xác nhận.
  const { [taskId]: _pending, ...restPending } =
    state.pendingByTask;

  return {
    ...state,
    pendingByTask: restPending,
    failuresByTask: {
      ...state.failuresByTask,
      [taskId]: {
        operationId: result.operationId,
        code: result.code,
        serverVersion: result.serverVersion,
      },
    },
  };
}
~~~

**Về rule version:** bài giả định mọi mutation được server xác nhận tăng version theo từng task, vì thế yêu cầu `task.version > operation.expectedVersion` là hợp lý **trong hợp đồng học tập này**. Một API cho phép no-op success mà không tăng version cần **đổi invariant có chủ đích**, không sao chép rule mà không xem giao thức. Nếu confirmed version hiện tại cao hơn ACK success, hàm không cho ACK làm hạ canonical data, nhưng cũng **giữ pending để reconcile**; không âm thầm coi đó là success/failure.

### 18.2. Hàm đánh dấu unknown không tự rollback

~~~typescript
export function markUnknown(
  state: TaskWriteState,
  taskId: string,
  operationId: string
): TaskWriteState {
  const current = state.pendingByTask[taskId];

  if (
    !current
    || current.operation.operationId !== operationId
  ) {
    return state;
  }

  return {
    ...state,
    pendingByTask: {
      ...state.pendingByTask,
      [taskId]: {
        ...current,
        phase: 'unknown',
      },
    },
  };
}
~~~

`unknown` nghĩa là **chưa có kết luận server-confirmed**. Một HTTP timeout/connection reset có thể được xử lý bằng `markUnknown`. Không dùng `applyOperationResult({kind:'failure', code:'CONFLICT'})` nếu server chưa thực sự xác nhận xung đột.

### 18.3. Vì sao không dùng boolean trên toàn batch?

Nếu code như sau:

~~~typescript
// SAI khi batch cho phép partial results:
if (response.ok) {
  pending.forEach((item) => markSaved(item));
} else {
  pending.forEach((item) => rollback(item));
}
~~~

Nó làm mất khả năng biết A/B đã được server xác nhận trong khi C conflict. Khi retry toàn batch sau một lỗi đơn, nó có thể gửi lại A/B/D không cần thiết, phá idempotency và tăng tải.

## 19. Kết quả cuối của batch: xử lý từng result và cả ACK bị thiếu

Giao thức học tập quy định: `BatchResponse` là **response cuối cùng** cho một `batchId`, chứa `results` cho các operations mà server có outcome xác định. Nếu không có result cho một operation đã submit, trạng thái operation đó là **unknown**; không tự suy ra “success” hay “failure”.

### 19.1. Hàm apply batch có xác nhận identity

~~~typescript
// task-write-transitions.ts (tiếp)
export function applyFinalBatch(
  state: TaskWriteState,
  expectedBatchId: string,
  submitted: readonly WriteOperation[],
  response: BatchResponse,
): TaskWriteState {
  if (response.batchId !== expectedBatchId) {
    return {
      ...state,
      protocolErrors: [
        ...state.protocolErrors,
        'WRONG_BATCH:' + response.batchId,
      ],
    };
  }

  const acceptedIds = new Set(
    submitted.map((op) => op.operationId)
  );

  const expectedTaskByOp = new Map(
    submitted.map((op) => [op.operationId, op.taskId])
  );

  const seen = new Set<string>();
  let next = state;

  for (const result of response.results) {
    if (
      !acceptedIds.has(result.operationId)
      || seen.has(result.operationId)
      || expectedTaskByOp.get(result.operationId) !== result.taskId
    ) {
      next = {
        ...next,
        protocolErrors: [
          ...next.protocolErrors,
          'UNEXPECTED_DUPLICATE_OR_MISMATCHED_ACK:'
            + result.operationId,
        ],
      };
      continue;
    }

    seen.add(result.operationId);
    next = applyOperationResult(next, result);
  }

  // Bản phản hồi đã kết thúc nhưng không ACK một operation.
  // Operation chưa rõ kết quả, giữ pending để reconcile.
  for (const op of submitted) {
    if (!seen.has(op.operationId)) {
      next = markUnknown(next, op.taskId, op.operationId);
    }
  }

  return next;
}
~~~

**Giới hạn của hàm mẫu:** nếu `submitted` có hai operations cùng `taskId` và dự án cho phép writes đồng thời, state `pendingByTask` của bài không đủ biểu diễn. Chính sách `beginWrite` đã **cấm** điều đó. Hàm cũng không tự thực hiện API call; phần API writer chịu trách nhiệm gửi batch, timeout, verify identity của batch và query operation statuses cho unknown.

### 19.2. Cách xử lý response lạ hoặc thiếu

| Response | Ý nghĩa trong hợp đồng bài | Ứng xử |
|---|---|---|
| Đúng batch ID, ACK success op1 | Server xác nhận op1 | Commit version/payload đúng op1 |
| Đúng batch ID, failure op2 | Server từ chối op2 | Xóa overlay op2, giữ confirmed, gắn lỗi |
| Đúng batch ID nhưng thiếu op3 | Outcome op3 không rõ | Giữ op3 pending, phase unknown |
| ACK duplicate op1 trong một response | Vi phạm protocol/đầu ra trùng | Không apply hai lần, ghi protocol error |
| ACK op không thuộc submitted | Response sai scope/batch hoặc mapping | Không apply, báo protocol error |
| Sai batch ID | Không phải kết quả của lượt này | Không apply results |
| Success task ID không khớp | Payload không đáng tin cậy | Không commit, yêu cầu reconcile |
| Success version cũ hơn confirmed | Stale ACK / protocol race | Không hạ version, reconcile |

Ngay cả nếu server trả `HTTP 200`, app vẫn phải đọc **từng result**. Và nếu server trả `HTTP 207 Multi-Status` (chỉ khi API đã công bố giao thức đó), vẫn không được mặc định ý nghĩa của từng entry: parse/validate schema theo contract chính thức.

## 20. Test batch: A/B/D thành công, C conflict, E unknown

Ta khởi tạo confirmed cache có năm tasks và một operation pending cho mỗi task. Response đến với **thứ tự khác thứ tự gửi**, và một ACK bị thiếu:

~~~typescript
// task-write-transitions.spec.ts
import {
  beginWrite,
  applyFinalBatch,
  applyOperationResult,
  markUnknown,
} from './task-write-transitions';

import { TaskWriteState } from './task-write-state';
import {
  Task,
  WriteOperation,
  BatchResponse,
} from './task.model';

const confirmed: Record<string, Task> = {
  A: { id: 'A', title: 'A gốc', done: false, version: 1 },
  B: { id: 'B', title: 'B gốc', done: false, version: 4 },
  C: { id: 'C', title: 'C gốc', done: false, version: 10 },
  D: { id: 'D', title: 'D gốc', done: false, version: 1 },
  E: { id: 'E', title: 'E gốc', done: false, version: 2 },
};

const operations: WriteOperation[] = [
  {
    operationId: 'op-1', taskId: 'A',
    expectedVersion: 1, changes: { title: 'A mới' },
  },
  {
    operationId: 'op-2', taskId: 'B',
    expectedVersion: 4, changes: { done: true },
  },
  {
    operationId: 'op-3', taskId: 'C',
    expectedVersion: 10, changes: { done: true },
  },
  {
    operationId: 'op-4', taskId: 'D',
    expectedVersion: 1, changes: { title: 'D mới' },
  },
  {
    operationId: 'op-5', taskId: 'E',
    expectedVersion: 2, changes: { title: 'E local' },
  },
];

function initialWriteState(): TaskWriteState {
  return {
    confirmed: { ...confirmed },
    pendingByTask: {},
    failuresByTask: {},
    protocolErrors: [],
  };
}

function withAllPending(): TaskWriteState {
  return operations.reduce(
    (state, op) => beginWrite(state, op),
    initialWriteState()
  );
}

const partialResponse: BatchResponse = {
  batchId: 'batch-X',
  results: [
    {
      kind: 'success',
      operationId: 'op-4',
      taskId: 'D',
      task: { id: 'D', title: 'D mới', done: false, version: 2 },
    },
    {
      kind: 'failure',
      operationId: 'op-3',
      taskId: 'C',
      code: 'CONFLICT',
      serverVersion: 11,
    },
    {
      kind: 'success',
      operationId: 'op-2',
      taskId: 'B',
      task: { id: 'B', title: 'B gốc', done: true, version: 5 },
    },
    {
      kind: 'success',
      operationId: 'op-1',
      taskId: 'A',
      task: { id: 'A', title: 'A mới', done: false, version: 2 },
    },
    // Không có op-5: phải coi E là unknown.
  ],
};

it('apply partial result theo từng operation, không rollback toàn bộ', () => {
  const before = withAllPending();
  const next = applyFinalBatch(
    before, 'batch-X', operations, partialResponse
  );

  expect(next.confirmed['A'].version).toBe(2);
  expect(next.confirmed['B'].version).toBe(5);
  expect(next.confirmed['D'].version).toBe(2);

  // C failed: giữ bản confirmed cũ, gắn lỗi riêng.
  expect(next.confirmed['C'].version).toBe(10);
  expect(next.failuresByTask['C']).toEqual({
    operationId: 'op-3',
    code: 'CONFLICT',
    serverVersion: 11,
  });
  expect(next.pendingByTask['C']).toBeUndefined();

  // E thiếu ACK, KHÔNG tự xác nhận hay rollback.
  expect(next.confirmed['E'].version).toBe(2);
  expect(next.pendingByTask['E'].phase).toBe('unknown');
  expect(next.pendingByTask['E'].operation.operationId)
    .toBe('op-5');

  // A/B/D được giải quyết nên không còn pending.
  expect(next.pendingByTask['A']).toBeUndefined();
  expect(next.pendingByTask['B']).toBeUndefined();
  expect(next.pendingByTask['D']).toBeUndefined();

  // Không sửa state đầu vào: pure immutable transition.
  expect(before.confirmed['A'].version).toBe(1);
  expect(before.pendingByTask['A'].phase).toBe('inFlight');
});
~~~

### 20.1. Đảo thứ tự các ACK mà không đổi kết quả domain

~~~typescript
it('đảo thứ tự ACK các task độc lập không làm đổi outcome', () => {
  const before = withAllPending();

  const normal = applyFinalBatch(
    before, 'batch-X', operations, partialResponse
  );

  const reversed = applyFinalBatch(
    before,
    'batch-X',
    operations,
    {
      ...partialResponse,
      results: [...partialResponse.results].reverse(),
    }
  );

  expect(reversed.confirmed).toEqual(normal.confirmed);
  expect(reversed.failuresByTask).toEqual(normal.failuresByTask);
  expect(reversed.pendingByTask).toEqual(normal.pendingByTask);
});
~~~

Với một operation pending mỗi task, kết quả các **tasks độc lập** là commutative theo thứ tự xử lý ACK. Nếu test này fail, implementation có thể đang áp kết quả theo array index, xóa tất cả pending trong mỗi ACK, hoặc cập nhật dựa trên “last batch result”.

### 20.2. Hiển thị optimistic overlay nhưng phân biệt confirmed

~~~typescript
it('E unknown vẫn là overlay, không bị báo confirmed', () => {
  const next = applyFinalBatch(
    withAllPending(), 'batch-X', operations, partialResponse
  );

  expect(next.confirmed['E'].title).toBe('E gốc');
  expect(visibleTask(next, 'E')?.title).toBe('E local');
  expect(writeStatus(next, 'E')).toBe('unknown');

  expect(visibleTask(next, 'C')?.done).toBeFalse();
  expect(writeStatus(next, 'C')).toBe('failed');

  expect(writeStatus(next, 'A')).toBe('confirmed');
  expect(writeStatus(next, 'B')).toBe('confirmed');
  expect(writeStatus(next, 'D')).toBe('confirmed');
});
~~~

Để chạy snippet, import `visibleTask` và `writeStatus` từ file `task-write-state.ts`. Đây là **test domain/view projection**, không cần Angular TestBed.

## 21. Test ACK trùng, ACK sai, retry và xung đột phiên bản

Test partial-success sẽ chưa đủ nếu một ACK có thể đến **hai lần**, bị gắn sai task, hoặc có server version thấp hơn confirmed version. Một reducer an toàn phải có tính **idempotent về mặt áp dụng state**: xử lý lại cùng ACK không được tạo thêm một mutation trong state client, dù backend vẫn cần idempotency thực sự cho lệnh ghi.

### 21.1. ACK thành công bị replay sau khi đã resolved

~~~typescript
it('duplicate success ACK không apply hai lần', () => {
  const before = beginWrite(
    initialWriteState(), operations[0]
  );

  const ack: OperationResult = {
    kind: 'success',
    operationId: 'op-1',
    taskId: 'A',
    task: {
      id: 'A', title: 'A mới', done: false, version: 2,
    },
  };

  const once = applyOperationResult(before, ack);
  const twice = applyOperationResult(once, ack);

  expect(once.pendingByTask['A']).toBeUndefined();
  expect(twice).toBe(once); // Không tạo state update thứ hai.
  expect(twice.confirmed['A'].version).toBe(2);
});
~~~

Điểm cần hiểu: `twice===once` chỉ là kết quả thiết kế của **pure transition** đã viết; trong một store/adapter khác có thể tạo object mới mà domain state không đổi. Bất biến quan trọng là **không apply operation hai lần** và không làm version/side effects tăng. Đừng dùng reference identity như acceptance duy nhất cho toàn feature.

### 21.2. ACK từ sai batch ID không được thay trạng thái

~~~typescript
it('sai batchId: không commit thành công từ response lạ', () => {
  const before = withAllPending();
  const next = applyFinalBatch(
    before,
    'batch-X',
    operations,
    {
      ...partialResponse,
      batchId: 'batch-Y',
    }
  );

  expect(next.confirmed).toEqual(before.confirmed);
  expect(next.pendingByTask).toEqual(before.pendingByTask);
  expect(next.protocolErrors).toContain('WRONG_BATCH:batch-Y');
});
~~~

### 21.3. ACK đúng operationId nhưng sai taskId phải bị từ chối

~~~typescript
it('op-1 không được ACK thay task B', () => {
  const before = withAllPending();

  const next = applyFinalBatch(
    before,
    'batch-X',
    operations,
    {
      batchId: 'batch-X',
      results: [{
        kind: 'success',
        operationId: 'op-1',
        taskId: 'B', // Sai: op-1 thuộc task A.
        task: {
          id: 'B', title: 'Sai operation', done: true, version: 50,
        },
      }],
    }
  );

  expect(next.confirmed['B'].version).toBe(4);
  expect(next.confirmed['A'].version).toBe(1);
  expect(next.protocolErrors.length).toBeGreaterThan(0);
  expect(next.pendingByTask['A'].phase).toBe('unknown');
});
~~~

Test này phải fail nếu code chỉ lookup pending theo **ID được response cung cấp** rồi cập nhật một task khác. Cần tra cứu **operationId→taskId từ request đã gửi**, không tin hoàn toàn request body/response payload đến từ một network/source khác.

### 21.4. Success ACK nhưng version thấp hơn expectedVersion

~~~typescript
it('success ACK có version cũ không làm mất confirmed', () => {
  const before = beginWrite(
    initialWriteState(), operations[0]
  );

  const next = applyOperationResult(before, {
    kind: 'success',
    operationId: 'op-1',
    taskId: 'A',
    task: {
      id: 'A', title: 'Version không hợp lệ',
      done: true, version: 1,
    },
  });

  expect(next.confirmed['A'].version).toBe(1);
  expect(next.pendingByTask['A'].phase).toBe('unknown');
  expect(next.protocolErrors).toContain('ACK_INVALID:op-1');
});
~~~

Chỉ khi backend contract nói no-op success vẫn giữ version thì test kỳ vọng trên mới cần điều chỉnh. **Không** chuyển một ACK sai giao thức thành failure `CONFLICT` nếu server chưa xác nhận conflict; giữ unknown/reconcile.

### 21.5. Retry chỉ những operations được phép

Sau partial batch X ở mục 20:

| Operation | Kết quả | Có tự retry ngay không? |
|---|---|---|
| op-1 A | Confirmed success | **Không**; đã xác nhận |
| op-2 B | Confirmed success | **Không** |
| op-3 C | 409 conflict | **Không retry mù**; GET/version reconciliation, quyết định user/merge |
| op-4 D | Confirmed success | **Không** |
| op-5 E | Unknown | **Không tạo operation mới**; query status bằng op-5 hoặc retry cùng idempotency key theo backend contract |

Một lỗi 503 **đã xác nhận rõ rằng server không áp lệnh** có thể cho phép retry; nhưng HTTP 503/timeout chung thường **không đủ** để chứng minh điều đó sau khi mutation đã rời client. Policy cần dựa trên endpoint contract và operation status. Với 401/403, không tự retry đổi token/tenant một cách mù để “cứu” operation.

### 21.6. Batch response có duplicate ACK ở cùng body

Nếu response chứa `op-1` hai lần, hàm `applyFinalBatch` dùng `seen` để không apply lần thứ hai và ghi `protocolErrors`. Mục tiêu không chỉ chống tăng version giả, mà còn phát hiện **server protocol drift** hoặc mapper vô tình tạo duplicates. Với hệ thống xử lý event at-least-once, duplicate delivery có thể là bình thường nhưng **idempotent apply** vẫn bắt buộc; log mức độ phù hợp, tránh làm nghẽn UI vì duplicate vô hại.

## 22. HTTP batch response 200 nhưng có thất bại một phần

`HttpTestingController` cho phép trả một HTTP 200 chứa **results chi tiết**. Test không được coi status 200 là tất cả items đã thành công.

### 22.1. API writer

~~~typescript
// task-batch-writer.ts
import {
  Injectable,
  inject,
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

import {
  BatchResponse,
  WriteOperation,
} from './task.model';

@Injectable()
export class TaskBatchWriter {
  private readonly http = inject(HttpClient);

  submit(
    batchId: string,
    operations: readonly WriteOperation[],
  ): Observable<BatchResponse> {
    return this.http.post<BatchResponse>(
      '/api/tasks/batch',
      { batchId, operations }
    );
  }
}
~~~

Trong production, `TaskBatchWriter` cần credentials/auth/scope, schema validation, timeout policy và idempotency contract. Một response 200 có kiểu TypeScript `BatchResponse` **không đồng nghĩa** body đã qua runtime validation.

### 22.2. Test 200 partial response: phản hồi đúng batch nhưng sai toàn phần

~~~typescript
// task-batch-http.spec.ts
import {
  TestBed,
} from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

it('HTTP 200 partial: A/B/D saved, C failed, E unknown', () => {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      TaskBatchWriter,
    ],
  });

  const writer = TestBed.inject(TaskBatchWriter);
  const http = TestBed.inject(HttpTestingController);

  let state = withAllPending();

  writer.submit('batch-X', operations).subscribe({
    next: (response) => {
      state = applyFinalBatch(
        state, 'batch-X', operations, response
      );
    },
  });

  const req = http.expectOne('/api/tasks/batch');
  expect(req.request.method).toBe('POST');

  expect(req.request.body.batchId).toBe('batch-X');
  expect(req.request.body.operations).toEqual(operations);

  // HTTP thành công, nhưng 1 op failure và 1 op missing.
  req.flush(partialResponse);

  expect(state.confirmed['A'].version).toBe(2);
  expect(state.confirmed['B'].version).toBe(5);
  expect(state.confirmed['D'].version).toBe(2);

  expect(state.confirmed['C'].version).toBe(10);
  expect(state.failuresByTask['C'].code).toBe('CONFLICT');

  expect(state.confirmed['E'].version).toBe(2);
  expect(state.pendingByTask['E'].phase).toBe('unknown');

  http.verify();
});
~~~

Nếu code chỉ làm `if (response) markAllSuccess()`, test sẽ FAIL vì C/E không thể được xác nhận. Nếu code làm `if (anyFailed) rollbackEverything()`, A/B/D sẽ mất confirmed versions mới; test cũng FAIL.

### 22.3. HTTP batch 503/timeout: các operations có thể là unknown

~~~typescript
it('transport 503 không tự chứng minh cả batch chưa commit', () => {
  // TestBed có writer và HTTP providers như ở mục 22.2.
  const writer = TestBed.inject(TaskBatchWriter);
  const http = TestBed.inject(HttpTestingController);

  let state = withAllPending();

  writer.submit('batch-X', operations).subscribe({
    next: (response) => {
      state = applyFinalBatch(
        state, 'batch-X', operations, response
      );
    },
    error: () => {
      for (const op of operations) {
        state = markUnknown(
          state, op.taskId, op.operationId
        );
      }
    },
  });

  const req = http.expectOne('/api/tasks/batch');
  req.flush(
    { code: 'SERVICE_UNAVAILABLE' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  for (const op of operations) {
    expect(state.pendingByTask[op.taskId].phase)
      .toBe('unknown');
  }

  expect(state.confirmed).toEqual(confirmed);
  http.verify();
});
~~~

**Tùy giao thức backend:** có API cam kết transaction atomic all-or-nothing, trong đó một 503 cụ thể có nghĩa không commit; lúc đó policy có thể khác. Không suy từ **mã HTTP 503 chung** rằng server đã rollback tất cả khi chưa đọc contract. Với một batch xử lý từng phần, 503 có thể xảy ra **sau** khi server commit một số operations nhưng trước khi gửi đầy đủ response.

### 22.4. Thất bại một phần trên hai requests riêng biệt

Khi mỗi PATCH là một HTTP request riêng, test có thể điều khiển:
- POST/PATCH B trả success trước A, A vẫn pending.
- PATCH C trả 409 và không làm B rollback.
- PATCH A trả success sau cùng, confirmed A được cập nhật đúng op.
- Request E bị timeout, state E **unknown** thay vì failed.

Nguyên tắc test vẫn là **correlation theo operationId/entityId**, không theo thứ tự completion. Không dùng một global `saving=false` khi request B vừa xong mà A/C/E vẫn chưa xử lý.

## 23. NgRx Store reducer: dùng cùng pure transitions để bảo vệ invariants

NgRx reducer là một chỗ thích hợp để test **thứ tự ACK đảo ngược và partial outcome**: reducer phải pure, nên ta gọi `reducer(state, action)` theo từng event mà không cần Angular TestBed.

### 23.1. Actions mô tả sự kiện đúng nghĩa

~~~typescript
// task-batch.actions.ts
import {
  createActionGroup,
  props,
} from '@ngrx/store';

import {
  BatchResponse,
  WriteOperation,
} from './task.model';

export const BatchActions = createActionGroup({
  source: 'Task Batch',
  events: {
    'Submitted': props<{
      batchId: string;
      operations: readonly WriteOperation[];
    }>(),

    'Final Response': props<{
      batchId: string;
      operations: readonly WriteOperation[];
      response: BatchResponse;
    }>(),

    'Outcome Unknown': props<{
      operations: readonly WriteOperation[];
    }>(),
  },
});
~~~

Dùng events tách biệt vì `Final Response` là **có response hợp lệ**, còn `Outcome Unknown` là lỗi transport hoặc không có ACK cuối rõ ràng. Không dispatch `All Success` hoặc `All Failed` chỉ từ status code.

### 23.2. Reducer xử lý từng operation

~~~typescript
// task-batch.reducer.ts
import {
  createReducer,
  on,
} from '@ngrx/store';

import { BatchActions } from './task-batch.actions';
import {
  TaskWriteState,
} from './task-write-state';
import {
  beginWrite,
  applyFinalBatch,
  markUnknown,
} from './task-write-transitions';

export const initialBatchState: TaskWriteState = {
  confirmed: {},
  pendingByTask: {},
  failuresByTask: {},
  protocolErrors: [],
};

export const batchReducer = createReducer(
  initialBatchState,

  on(BatchActions.submitted, (state, { operations }) =>
    operations.reduce(
      (next, op) => beginWrite(next, op),
      state
    )
  ),

  on(
    BatchActions.finalResponse,
    (state, { batchId, operations, response }) =>
      applyFinalBatch(state, batchId, operations, response)
  ),

  on(BatchActions.outcomeUnknown, (state, { operations }) =>
    operations.reduce(
      (next, op) => markUnknown(
        next, op.taskId, op.operationId
      ),
      state
    )
  )
);
~~~

**Điểm quan trọng:** `beginWrite` trong bài cố ý throw nếu pending/version không hợp lệ. Trong production, **reducer không nên ném exception vì command người dùng không hợp lệ**; command validation/admission phải chạy trước khi dispatch `submitted` hoặc reducer trả một trạng thái rejection có chủ đích. Ví dụ dùng reducer để minh họa một tập commands đã được validate bởi owner. Không đưa `HttpClient` hay `console.log` vào reducer.

### 23.3. Test reducer với response đảo thứ tự

~~~typescript
it('NgRx reducer bảo toàn successes khi một op conflict', () => {
  const loaded = {
    ...initialBatchState,
    confirmed: { ...confirmed },
  };

  const submitting = batchReducer(
    loaded,
    BatchActions.submitted({
      batchId: 'batch-X',
      operations,
    })
  );

  expect(submitting.pendingByTask['A']).toBeDefined();

  const finalState = batchReducer(
    submitting,
    BatchActions.finalResponse({
      batchId: 'batch-X',
      operations,
      response: partialResponse,
    })
  );

  expect(finalState.confirmed['A'].version).toBe(2);
  expect(finalState.confirmed['B'].version).toBe(5);
  expect(finalState.confirmed['D'].version).toBe(2);
  expect(finalState.failuresByTask['C'].code).toBe('CONFLICT');
  expect(finalState.pendingByTask['E'].phase).toBe('unknown');

  // State input không bị mutate.
  expect(submitting.confirmed['A'].version).toBe(1);
});
~~~

### 23.4. Effect không được đổi toàn batch sang “failed” vì một HTTP error

~~~typescript
// task-batch.effects.ts — hình thức minh họa
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  catchError,
  concatMap,
  map,
  of,
} from 'rxjs';

@Injectable()
export class TaskBatchEffects {
  private readonly actions$ = inject(Actions);
  private readonly writer = inject(TaskBatchWriter);

  readonly submit$ = createEffect(() =>
    this.actions$.pipe(
      ofType(BatchActions.submitted),

      concatMap(({ batchId, operations }) =>
        this.writer.submit(batchId, operations).pipe(
          map((response) =>
            BatchActions.finalResponse({
              batchId,
              operations,
              response,
            })
          ),
          catchError(() =>
            of(BatchActions.outcomeUnknown({ operations }))
          )
        )
      )
    )
  );
}
~~~

`concatMap` ở đây chạy **các batches tuần tự trong một effect instance**; đó là chính sách học tập cho batch writes, không đồng nghĩa toàn hệ thống không có write cạnh tranh từ browser/tab khác. Nếu backend cho phép nhiều batches song song, thiết kế concurrency theo entity/operation thay vì tự thay `concatMap` bằng `mergeMap` không hạn chế. Ngoài ra, auth/logout cần guard để không cho Effect dispatch ACK của phiên cũ vào state phiên mới.

## 24. SignalStore dùng cùng domain transitions, không định nghĩa lại nghiệp vụ

Một cách giữ consistency khi di trú từ NgRx Store sang SignalStore là đặt **pure transitions** ở nơi dùng chung để các tests không phải kiểm tra hai bộ quy tắc hoàn toàn khác.

~~~typescript
// task-batch-signal.store.ts
import {
  patchState,
  signalStore,
  withMethods,
  withState,
} from '@ngrx/signals';

import { TaskWriteState } from './task-write-state';
import {
  BatchResponse,
  WriteOperation,
} from './task.model';
import {
  beginWrite,
  applyFinalBatch,
  markUnknown,
} from './task-write-transitions';

export const TaskBatchSignalStore = signalStore(
  withState<{ writes: TaskWriteState }>({
    writes: {
      confirmed: {},
      pendingByTask: {},
      failuresByTask: {},
      protocolErrors: [],
    },
  }),

  withMethods((store) => ({
    beginValidatedBatch(operations: readonly WriteOperation[]): void {
      patchState(store, (state) => ({
        writes: operations.reduce(
          (next, op) => beginWrite(next, op),
          state.writes
        ),
      }));
    },

    acceptFinalResponse(
      batchId: string,
      operations: readonly WriteOperation[],
      response: BatchResponse,
    ): void {
      patchState(store, (state) => ({
        writes: applyFinalBatch(
          state.writes, batchId, operations, response
        ),
      }));
    },

    markBatchUnknown(operations: readonly WriteOperation[]): void {
      patchState(store, (state) => ({
        writes: operations.reduce(
          (next, op) => markUnknown(
            next, op.taskId, op.operationId
          ),
          state.writes
        ),
      }));
    },
  }))
);
~~~

**Không có HTTP trong SignalStore mẫu này**: nó là state owner thuần với command methods. Một controller/service/`rxMethod` có thể nối `TaskBatchWriter` vào methods; khi làm, phải chọn owner lifecycle và operator phù hợp với semantics của writes. Test state transitions không thay thế test HTTP Effect cancellation/session scope.

### 24.1. Test parity giữa NgRx reducer và SignalStore methods

Với cùng confirmed fixtures và cùng operations/partialResponse:

1. Nạp confirmed state vào **hai owners độc lập** theo test setup rõ ràng.
2. NgRx reducer xử lý `submitted` rồi `finalResponse`.
3. SignalStore xử lý `beginValidatedBatch` rồi `acceptFinalResponse`.
4. So `confirmed`, `pendingByTask`, `failuresByTask` và `protocolErrors` theo domain.
5. Đảo thứ tự `results`, lặp lại đối chiếu; không sửa expected oracle.
6. Bổ sung các case duplicate ACK, wrong batch ID, unknown, stale version.

Đừng tạo cả reducer và SignalStore cùng **ghi một source of truth trong production** để test parity. Test chạy trong hai contexts riêng; runtime chỉ chọn một writer.

## 25. Partial failure của dashboard reads: forkJoin và settled outcomes

Một lỗi thường gặp không phải writes mà là một màn hình cần tải nhiều nguồn độc lập. `forkJoin` mặc định **error toàn observable** nếu một inner error, điều này có thể khiến UI không nhận các kết quả còn lại dù server đã trả chúng.

~~~typescript
// Nếu members lỗi 503, forkJoin error toàn result:
const wrong$ = forkJoin({
  tasks: api.getTasks(),
  members: api.getMembers(),
  permissions: api.getPermissions(),
});
~~~

Nếu business contract cho phép hiển thị phần dữ liệu sẵn có, cần **settle từng inner** trước khi gom.

### 25.1. Kiểu kết quả có lỗi riêng

~~~typescript
import {
  Observable,
  forkJoin,
  of,
} from 'rxjs';
import {
  catchError,
  map,
} from 'rxjs';

export type Settled<T> =
  | { readonly kind: 'success'; readonly data: T }
  | { readonly kind: 'failure'; readonly code: string };

export function settle<T>(
  source$: Observable<T>,
  code: string,
): Observable<Settled<T>> {
  return source$.pipe(
    map((data): Settled<T> => ({
      kind: 'success', data,
    })),
    catchError(() =>
      of<Settled<T>>({ kind: 'failure', code })
    )
  );
}

export const dashboard$ = forkJoin({
  tasks: settle(api.getTasks(), 'TASKS_UNAVAILABLE'),
  members: settle(api.getMembers(), 'MEMBERS_UNAVAILABLE'),
  permissions: settle(api.getPermissions(), 'PERMISSIONS_UNAVAILABLE'),
});
~~~

Mỗi inner HTTP GET thường emit rồi complete. `forkJoin` đợi **tất cả** complete và trả một snapshot có result từng nguồn. Nếu một nguồn là **WebSocket không complete**, `forkJoin` không emit; cần `take(1)` hoặc cấu trúc aggregation khác đúng nghiệp vụ.

### 25.2. Test member failure không che tasks success

~~~typescript
import {
  Subject,
  throwError,
  of,
} from 'rxjs';

it('dashboard giữ tasks và permissions khi members lỗi', () => {
  const tasks$ = new Subject<readonly Task[]>();
  const permissions$ = new Subject<readonly string[]>();

  const result: unknown[] = [];

  forkJoin({
    tasks: settle(tasks$, 'TASKS_UNAVAILABLE'),
    members: settle(
      throwError(() => new Error('503')),
      'MEMBERS_UNAVAILABLE'
    ),
    permissions: settle(
      permissions$, 'PERMISSIONS_UNAVAILABLE'
    ),
  }).subscribe((state) => result.push(state));

  // Đảo thứ tự: permissions xong trước tasks.
  permissions$.next(['CAN_READ']);
  permissions$.complete();

  tasks$.next([taskB, taskA]);
  tasks$.complete();

  expect(result).toEqual([{
    tasks: {
      kind: 'success',
      data: [taskB, taskA],
    },
    members: {
      kind: 'failure',
      code: 'MEMBERS_UNAVAILABLE',
    },
    permissions: {
      kind: 'success',
      data: ['CAN_READ'],
    },
  }]);
});
~~~

`taskA`/`taskB` là fixtures ở mục 9, hoặc được khai báo trong file spec. **Quan trọng:** một permissions request thành công hay thất bại có thể là **hard authorization gate**, không được chỉ vì settled result mà hiển thị dữ liệu chưa được phép. Cơ chế settled giúp bảo toàn từng outcome, còn **business logic** vẫn quyết định phần nào được render, phần nào bị khóa.

### 25.3. Các rủi ro còn lại của `forkJoin`

- Một inner complete mà **không emit giá trị** có thể khiến `forkJoin` complete mà không phát snapshot kết quả. Nếu API cho phép empty completion, quy định default rõ.
- Nếu một nguồn phải cập nhật liên tục, `combineLatest` hoặc state machine có thể phù hợp hơn, nhưng phải xử lý lúc một nguồn chưa emit.
- `forkJoin` có thể đợi lâu vì nguồn chậm; không tự cung cấp loading/progress per data source. Khi yêu cầu hiển thị từng phần **ngay khi một source xong**, quản lý independent loading/error slots thay vì chờ batch cuối.
- Nếu một request đã lỗi từ phiên A, không replay error/data vào phiên B chỉ vì `shareReplay` cache cũ.

## 26. ACK đến từng phần: không dọn pending của task khác

Một backend có thể phát ACK riêng cho mỗi operation thay vì một `BatchResponse` cuối. Nếu B hoàn tất trước A, chỉ B được confirmed; A vẫn phải ở trạng thái pending.

~~~typescript
it('ACK B trước A chỉ giải quyết pending B', () => {
  let state = initialWriteState();
  state = beginWrite(state, operations[0]); // A / op-1.
  state = beginWrite(state, operations[1]); // B / op-2.

  state = applyOperationResult(state, {
    kind: 'success',
    operationId: 'op-2',
    taskId: 'B',
    task: {
      id: 'B', title: 'B gốc', done: true, version: 5,
    },
  });

  expect(state.confirmed['B'].version).toBe(5);
  expect(state.pendingByTask['B']).toBeUndefined();

  // A chưa có ACK, không được xóa pending A.
  expect(state.confirmed['A'].version).toBe(1);
  expect(state.pendingByTask['A'].operation.operationId)
    .toBe('op-1');

  state = applyOperationResult(state, {
    kind: 'success',
    operationId: 'op-1',
    taskId: 'A',
    task: {
      id: 'A', title: 'A mới', done: false, version: 2,
    },
  });

  expect(state.confirmed['A'].version).toBe(2);
  expect(state.confirmed['B'].version).toBe(5);
  expect(state.pendingByTask['A']).toBeUndefined();
  expect(state.pendingByTask['B']).toBeUndefined();
});
~~~

**Test này phải fail** nếu reducer dùng một `saving=false` hoặc `pending=null` toàn màn hình khi ACK B về. Cần assert **ngay sau ACK B**, không chỉ kiểm tra state cuối khi A/B đều resolved.

### 26.1. Failure C phải rollback đúng optimistic overlay C

~~~typescript
it('C conflict chỉ xóa optimistic overlay C', () => {
  const before = withAllPending();

  expect(visibleTask(before, 'C')?.done).toBeTrue();
  expect(before.confirmed['C'].done).toBeFalse();

  const next = applyOperationResult(before, {
    kind: 'failure',
    operationId: 'op-3',
    taskId: 'C',
    code: 'CONFLICT',
    serverVersion: 11,
  });

  expect(visibleTask(next, 'C')?.done).toBeFalse();
  expect(next.confirmed['C'].version).toBe(10);
  expect(writeStatus(next, 'C')).toBe('failed');

  for (const id of ['A', 'B', 'D', 'E']) {
    expect(next.pendingByTask[id]).toBeDefined();
    expect(writeStatus(next, id)).toBe('pending');
  }
});
~~~

`catchError(() => patchState({pendingByTask:{}}))` là anti-pattern khi một item lỗi còn những items khác đang gửi. Nó làm mất correlation IDs và có thể khiến UI hiển thị một số lệnh đang lưu như đã xong.

### 26.2. E unknown được xác nhận bởi ACK đến muộn

~~~typescript
it('unknown E có thể reconcile thành success với cùng ID', () => {
  const before = withAllPending();
  const unknown = markUnknown(before, 'E', 'op-5');

  expect(writeStatus(unknown, 'E')).toBe('unknown');

  const settled = applyOperationResult(unknown, {
    kind: 'success',
    operationId: 'op-5',
    taskId: 'E',
    task: {
      id: 'E', title: 'E local', done: false, version: 3,
    },
  });

  expect(settled.confirmed['E'].version).toBe(3);
  expect(settled.pendingByTask['E']).toBeUndefined();
  expect(writeStatus(settled, 'E')).toBe('confirmed');
});
~~~

Điều kiện là **operationId không đổi** và ACK thuộc đúng scope/owner đang được phép xử lý. Nếu user B đăng nhập trong khi ACK của user A về, không đưa ACK A vào state B; phải xử lý theo account/session boundary.

## 27. Writes cùng entity cần serialize, writes độc lập không cần global order

Cho hai PATCH cùng `task-42` dùng chung `expectedVersion=7` và được gửi đồng thời, cả hai có thể tranh chấp, kể cả khi client nhận response theo thứ tự gửi. `concatMap` giúp một executor chạy A rồi B, nhưng phải dùng **confirmed version của A** khi B bắt đầu.

### 27.1. Test B chỉ bắt đầu sau A và dùng server version mới

~~~typescript
import {
  Observable,
  Subject,
  concatMap,
  tap,
} from 'rxjs';

interface SaveCommand {
  readonly taskId: string;
  readonly desiredTitle: string;
}

interface SaveApi {
  save(
    command: SaveCommand,
    expectedVersion: number,
  ): Observable<Task>;
}

it('concatMap serialize đúng và lấy fresh confirmed version', () => {
  const commands$ = new Subject<SaveCommand>();

  const first$ = new Subject<Task>();
  const second$ = new Subject<Task>();
  const expectedVersions: number[] = [];

  let confirmedVersion = 7;

  const api: SaveApi = {
    save(_command, expectedVersion) {
      expectedVersions.push(expectedVersion);
      return expectedVersions.length === 1 ? first$ : second$;
    },
  };

  const received: Task[] = [];

  const sub = commands$.pipe(
    concatMap((command) =>
      api.save(command, confirmedVersion).pipe(
        tap((task) => {
          confirmedVersion = task.version;
        })
      )
    )
  ).subscribe((task) => received.push(task));

  commands$.next({ taskId: '42', desiredTitle: 'Lần A' });
  commands$.next({ taskId: '42', desiredTitle: 'Lần B' });

  expect(expectedVersions).toEqual([7]); // B chưa bắt đầu.

  first$.next({
    id: '42', title: 'Lần A', done: false, version: 8,
  });
  first$.complete();

  expect(expectedVersions).toEqual([7, 8]);

  second$.next({
    id: '42', title: 'Lần B', done: false, version: 9,
  });
  second$.complete();

  expect(received.map((task) => task.version)).toEqual([8, 9]);
  sub.unsubscribe();
});
~~~

**Bẫy:** nếu `SaveCommand` đã chứa sẵn `expectedVersion=7` khi được tạo, `concatMap` **không tự nâng version** sau A. Phải tính expectedVersion khi executor bắt đầu công việc hoặc reconcile server version sau ACK A.

### 27.2. Điều client không thể tự bảo đảm

- Tab khác có thể ghi task 42 giữa A và B.
- Backend phải thực thi compare-and-swap/`If-Match` atomically; client serialize không thay transaction.
- Nếu A timeout ở trạng thái unknown, B chưa có confirmed version mới để gửi an toàn.
- Nếu queue mất vì reload, những commands chưa được server nhận có thể mất.
- Với nhiều tasks độc lập, serialize tất cả vào một queue gây head-of-line blocking; có thể tổ chức per-entity queues với global concurrency budget hữu hạn.

## 28. Đổi user/tenant: response đúng ID nhưng sai phiên

Trong hệ thống nhiều tenants, `taskId='42'` có thể xuất hiện ở cả tenant A và B. Cùng một user đăng nhập lại cũng tạo **sessionEpoch khác**. Vì vậy response phải gắn với owner/scope đã được xác minh, không chỉ một global `taskId`.

### 28.1. Guard ở boundary trước khi apply ACK

~~~typescript
export function canApplyForScope(
  current: DataScope | null,
  incoming: DataScope,
): boolean {
  return current !== null && sameScope(current, incoming);
}

export function acceptScopedBatch(
  currentState: TaskWriteState,
  activeScope: DataScope | null,
  incomingScope: DataScope,
  expectedBatchId: string,
  operations: readonly WriteOperation[],
  response: BatchResponse,
): TaskWriteState {
  if (!canApplyForScope(activeScope, incomingScope)) {
    return currentState;
  }

  return applyFinalBatch(
    currentState,
    expectedBatchId,
    operations,
    response,
  );
}
~~~

### 28.2. Test late ACK của tenant A không chạm dữ liệu B

~~~typescript
it('ACK tenant A không ghi vào state B đang active', () => {
  const scopeB: DataScope = {
    tenantId: 'tenant-B',
    userId: 'user-2',
    sessionEpoch: 11,
  };

  const stateB: TaskWriteState = {
    confirmed: {
      'B-only': {
        id: 'B-only',
        title: 'Dữ liệu riêng tenant B',
        done: false,
        version: 20,
      },
    },
    pendingByTask: {},
    failuresByTask: {},
    protocolErrors: [],
  };

  const result = acceptScopedBatch(
    stateB,
    scopeB,
    scopeA,
    'batch-X',
    operations,
    partialResponse,
  );

  expect(result).toBe(stateB);
  expect(Object.keys(result.confirmed)).toEqual(['B-only']);
  expect(result.confirmed['A']).toBeUndefined();
});
~~~

**Auth rule:** nếu user A đã logout, không dùng session/token của user B để truy vấn trạng thái write của A. Operation A phải được xử lý trong một workflow có quyền phù hợp khi A quay lại hoặc qua backend reconciliation được phép. Không log dữ liệu A trong UI/telemetry của B.

### 28.3. Component destroy, route reuse và root logout là ba sự kiện khác nhau

- Destroy một component dọn subscriptions của **component-scoped** SignalStore.
- Router có thể reuse component khi `:taskId` thay; phải có command đổi context/cancel nguồn cũ.
- Root SignalStore hoặc NgRx feature state có thể sống qua logout; phải explicit invalidate/cache clear.
- Unsubscribe HTTP không làm server PATCH đã gửi bị rollback.
- Cần test scope B mà component/store **vẫn cùng instance**, không chỉ test fixture mới cho B.

## 29. Permutation tests: đảo mọi thứ tự ACK độc lập

Với bốn ACK thuộc bốn tasks độc lập, có **4! = 24** thứ tự. Test tất cả permutations của tập nhỏ này rất nhanh và có thể phát hiện lỗi mapping response theo array position.

~~~typescript
function permutations<T>(items: readonly T[]): T[][] {
  if (items.length === 0) return [[]];

  return items.flatMap((item, index) =>
    permutations([
      ...items.slice(0, index),
      ...items.slice(index + 1),
    ]).map((tail) => [item, ...tail])
  );
}

it('24 thứ tự của bốn ACK cho cùng domain outcome', () => {
  const allOrders = permutations(partialResponse.results);
  expect(allOrders.length).toBe(24);

  const baseline = applyFinalBatch(
    withAllPending(), 'batch-X', operations, partialResponse
  );

  for (const order of allOrders) {
    const actual = applyFinalBatch(
      withAllPending(),
      'batch-X',
      operations,
      { ...partialResponse, results: order }
    );

    expect(actual.confirmed).toEqual(baseline.confirmed);
    expect(actual.pendingByTask).toEqual(baseline.pendingByTask);
    expect(actual.failuresByTask).toEqual(baseline.failuresByTask);
    expect(actual.protocolErrors).toEqual(baseline.protocolErrors);
  }
});
~~~

**Giới hạn:** tính chất hoán đổi này chỉ áp dụng cho các operations **độc lập theo task ID** trong model; không tự áp dụng với hai writes cùng entity, nơi server phải serialize và version có thể làm thay đổi outcome theo thứ tự. Với nhiều hơn vài operations, không tạo giai thừa permutations trong CI; dùng property-based tests có seed tái hiện.

### 29.1. Những tính chất đáng kiểm thử thêm

- **Duplicate ACK:** apply hai lần tương đương một lần.
- **Missing ACK:** chỉ operation bị thiếu chuyển `unknown`, operations khác giữ outcome.
- **Wrong task ID:** ACK bị từ chối, không cập nhật task khác.
- **Wrong batch ID:** không commit response.
- **Version monotonic:** response v8 không hạ confirmed v9.
- **Scope isolation:** callback epoch10 không ghi vào epoch11.
- **Error isolation:** failure C không xóa success A/B.
- **Destroy:** sau hủy owner không còn active subscription.
- **Retry correlation:** cùng logical operation giữ operationId; không tạo duplicate commands.

## 30. Cách đánh dấu “đã xong” phụ thuộc giao thức partial-result

Một điểm rất dễ gây bug là thời điểm client có quyền kết luận một ACK **không bao giờ đến**.

### 30.1. Phân biệt ba hình thức server phản hồi

| Kiểu giao thức | Thông tin client nhận | Có thể kết luận thiếu ACK chưa? |
|---|---|---|
| **Final batch response** | Một HTTP 200/207 với `batchId` và danh sách result cuối | **Có:** theo contract của bài, operation thiếu result = unknown |
| **Streaming partial ACK** | SSE/WebSocket/HTTP stream gửi ACK theo từng operation | **Chưa:** phải chờ end-of-batch marker, deadline hoặc query status |
| **Per-operation requests** | Nhiều POST/PATCH độc lập, mỗi cái một response | **Chưa với request pending:** mỗi operation có trạng thái riêng |

Trong `applyFinalBatch`, chữ **Final** là điều kiện rất quan trọng. Nếu server mới gửi “4/5 ACK đã có” và còn xử lý E, không được gọi `applyFinalBatch` rồi đánh dấu E unknown chỉ vì **một đợt partial event** thiếu E.

### 30.2. Phải có terminal signal hoặc reconciliation API

~~~text
Batch X gồm op-1 .. op-5:

t0:    Bắt đầu, cả năm inFlight.
t60:   ACK op-4 success.
t90:   ACK op-2 success.
t120:  ACK op-3 conflict.
t150:  ACK op-1 success.
t200:  SERVER FINAL / END-OF-BATCH: chưa có ACK op-5.
       => op-5 unknown, không tự failed.
t300:  Query status(op-5) hoặc late authenticated ACK.
       => nếu server xác nhận success, commit op-5.
~~~

Nếu server không có end marker/status endpoint, client cần chính sách deadline/unknown và thông báo rõ “chưa thể xác nhận” thay vì hiển thị saved. Không có bằng chứng server không commit thì không thể tự rollback **nghĩa giao dịch**; chỉ có thể điều chỉnh optimistic UI và reconcile.

### 30.3. Mapping lỗi transport khác mapping lỗi domain

- **HTTP 409/412 từ một operation có correlation rõ:** có thể là confirmed conflict, cần fresh version và giải quyết.
- **Một batch response 200 chứa `kind:'failure'` cho C:** confirmed failure **của C**, không phải failure của A/B/D.
- **HTTP 503 chung khi batch có thể đã bắt đầu xử lý:** outcome của các operations có thể unknown.
- **Client hủy request:** không có nghĩa backend transaction đã rollback.
- **ACK trễ sau logout:** không được áp vào UI khác; chỉ reconcile dưới scope được phép.
- **Duplicate event delivery:** giảm tác dụng lặp ở reducer qua operationId, backend vẫn phải bảo vệ idempotency.

### 30.4. UI status không được tự chuyển ngược

Một state machine của từng operation:

~~~mermaid
stateDiagram-v2
    [*] --> InFlight: Command được nhận
    InFlight --> Confirmed: Success ACK đúng ID/version
    InFlight --> Failed: Confirmed failure
    InFlight --> Unknown: Timeout/thiếu final ACK
    Unknown --> Confirmed: Status query xác nhận commit
    Unknown --> Failed: Status query xác nhận reject
    Failed --> [*]: User xử lý lỗi / operation kết thúc
    Confirmed --> [*]: Operation kết thúc
~~~

Đây không phải một bộ luật chuyển trạng thái bắt buộc cho mọi API, nhưng giúp xác định **những test phải có**: `unknown` không được tự chuyển thành `confirmed` chỉ vì timer chạy hết; `failed` không được tự thành success nếu không có xác nhận mới.

## 31. Bài thực hành tổng hợp: đảo thứ tự và thất bại một phần

Các ca A–F dưới đây **độc lập**. Mỗi ca có đủ dữ kiện để giải; không cộng dồn server versions hoặc events giữa các ca. Với tất cả bài tập, phân biệt rõ **confirmed**, **optimistic visible state**, **pending/unknown**, và **giao tiếp HTTP**.

### Ca A — Cùng task, GET B về trước A

Scope ban đầu `tenant-A/user-1/epoch10`. Cả hai requests thuộc `task-42`:

| Thời điểm | Sự kiện |
|---:|---|
| t=0 ms | Gửi GET A, `requestId=101` |
| t=20 ms | Gửi GET B, `requestId=102` |
| t=80 ms | B trả `{id:'42',version:9,title:'Mới',done:true}` |
| t=400 ms | A trả `{id:'42',version:8,title:'Cũ',done:false}` |

Giả định UI chỉ cần lượt đọc mới nhất; network Observable có khả năng unsubscribe.

**Câu hỏi A:**
1. Request nào là current intent sau t=20?
2. Với `switchMap`, request A có còn subscriber khi t=400?
3. Nếu dùng `mergeMap` nhưng guard requestId, response A có được commit không?
4. Confirmed state sau t=80 và t=400 là gì?
5. Nếu một GET C được gửi t=500, nhưng trả version 8 sau khi confirmed v9, kết quả phải xử lý thế nào?
6. Nếu đây là **hai tasks độc lập** `A` và `B` thay vì hai lượt đọc task 42, có được bỏ success của A chỉ vì B trả trước không?

### Ca B — Partial batch năm operations

Confirmed ban đầu:

| Task | Version | Title | Done |
|---|---:|---|---|
| A | 1 | A gốc | false |
| B | 4 | B gốc | false |
| C | 10 | C gốc | false |
| D | 1 | D gốc | false |
| E | 2 | E gốc | false |

Commands đều được admit, một pending operation per task:

| Operation | Task | ExpectedVersion | Thay đổi |
|---|---|---:|---|
| op-1 | A | 1 | title=A mới |
| op-2 | B | 4 | done=true |
| op-3 | C | 10 | done=true |
| op-4 | D | 1 | title=D mới |
| op-5 | E | 2 | title=E local |

Response cuối của `batch-X` có **bốn** ACK, theo thứ tự **op-4, op-3, op-2, op-1**:
- op-4 success: D version 2.
- op-3 confirmed failure: `CONFLICT`, serverVersion 11.
- op-2 success: B version 5.
- op-1 success: A version 2.
- **Không có op-5**, mặc dù response được ghi là **final**.

**Câu hỏi B:**
1. Confirmed versions của A/B/C/D/E ngay sau apply final response?
2. Pending operations còn lại là gì? Phase gì?
3. Failure nào hiển thị, thuộc đúng task nào?
4. Có nên rollback A/B/D vì C conflict không?
5. Visible optimistic title của E là gì và UI status nên nói gì?
6. Nếu ACK op-5 tới muộn với E version 3, title `E local`, nó cần match những identity nào?
7. Nếu response result array bị đảo thứ tự hoàn toàn, confirmed/failure/pending outcome có đổi không?
8. Nếu response có ACK `op-1` hai lần, nên xử lý ra sao?

### Ca C — GETs độc lập với một lỗi HTTP 503

Màn hình phát đồng thời GET task-A, GET task-B và GET task-C. Backend trả:
- B thành công trước: `B v7`.
- C trả HTTP 503.
- A thành công sau: `A v3`.

**Câu hỏi C:**
1. Những entities nào được ghi confirmed?
2. `slots[A/B/C]` có phases gì?
3. Có nên reset cả `entities` khi C lỗi không?
4. Nếu quyền hiển thị A/B phụ thuộc vào C là permission request, partial-render policy có được giữ nguyên không?
5. Viết một `HttpTestingController` test chủ động flush B success, C 503, rồi A success.

### Ca D — Hai writes cùng entity và server conflict

Task 42 ở server version 7. User tạo hai commands A1 sửa title và A2 sửa done. Tab khác B cũng có thể sửa task này. Client A dùng một executor với `concatMap`.

**Câu hỏi D:**
1. Khi A1 chưa có ACK, A2 có được gửi ngay không?
2. Nếu A1 confirmed v8, A2 nên lấy expectedVersion nào?
3. Nếu tab B đã đẩy server lên v9 trước khi A2 đến, server phản hồi gì theo conditional write?
4. Nếu A1 timeout/unknown, có được gửi lại A1 dưới operationId mới và tiếp tục A2 không?
5. Nếu response cho A2 về trước A1 trong một implementation dùng `mergeMap`, chỉ nhìn final title/done đã đủ phát hiện lỗi ordering chưa?

### Ca E — Logout và Promise đến muộn

Một root store có dữ liệu private của `tenant-A@epoch10`. Đang có Promise tải task 42. Tại t=100 user A logout, sau đó user B đăng nhập `tenant-B@epoch11`; Promise A resolve t=500 với task ID cũng là 42.

**Câu hỏi E:**
1. Có được chỉ dựa vào root store `onDestroy` để dọn A không?
2. Cần những key/identities nào để reject callback A?
3. Nếu hủy Observable HTTP client A, có thể khẳng định server không đã xử lý PATCH A không?
4. UI và cache của B có được chứa Task 42 của A không?
5. Nếu operation ghi A thực sự commit sau logout, phần reconciliation thuộc quyền của phiên nào?

### Ca F — Kiểm thử regression bằng cách cố tình đưa bug vào

Giả sử nhóm cố ý thực hiện từng thay đổi:
- **F1:** xóa `requestId` guard cho GET cùng ID.
- **F2:** dùng `entities[index]` thay vì `entities[task.id]`.
- **F3:** khi một operation failed thì clear toàn `pendingByTask`.
- **F4:** response batch final không có E vẫn đánh dấu E confirmed.
- **F5:** retry unknown E với operationId mới mà không hỏi server.
- **F6:** chuyển `catchError` per-inner ra outer và ngừng stream sau một 503.
- **F7:** bỏ `sessionEpoch` khỏi scope guard.
- **F8:** bỏ version check, cho response v8 ghi đè confirmed v9.

Hãy chỉ ra **test nào trong bài phải FAIL** khi đưa từng lỗi vào. Nếu suite vẫn xanh, hãy mô tả **assertion bổ sung** (cụ thể thời điểm/value) để phát hiện lỗi.

### 31.1. Yêu cầu nộp của bài thực hành

Tạo một bộ tests có thể chạy không cần mạng thực:
- Một test HTTP B→A cùng ID, có `cancelled` assertion.
- Một test HTTP B→A khác IDs, hai entities vẫn tồn tại.
- Một marble test A/B có `expectSubscriptions`.
- Một test deferred Promise A resolve sau B.
- Một test batch partial với A/B/D success, C conflict, E unknown.
- Một test repeated ACK + wrong operationId/taskId.
- Một test rollback đúng operation và giữ các pending khác.
- Một test session A→B/epoch change.
- Ít nhất một test unknown→confirmed sau authenticated status query.
- Một test property/permutation cho các ACK độc lập.

**Tiêu chí đạt:** những tests này phải thất bại nếu code bị thay bằng “last response wins”, “all success/all failed” hoặc “unconditional rollback” mà không có operation correlation.

## 32. Đáp án tự đối chiếu các ca A–F

### Ca A — Request cùng task, B về trước A

| Mốc | Expected |
|---:|---|
| t=0 | A bắt đầu, requestId 101 |
| t=20 | B trở thành current intent, requestId 102; A bị unsubscribe nếu dùng `switchMap` |
| t=80 | B confirmed: task 42 version 9, title “Mới”, done=true |
| t=400 | A không commit; task vẫn version 9 |
| t=500+ | Nếu C là GET mới mà trả v8, không hạ confirmed v9 |

Nếu dùng `mergeMap` và guard requestId ở commit boundary, callback A có thể vẫn tới nhưng **không được commit**. Cần test subscription/lifecycle riêng để xác nhận A đã được unsubscribe. Nếu A/B là **hai tasks độc lập**, cả hai successes phải được lưu đúng entity key, không bỏ A chỉ vì B về trước.

### Ca B — Partial batch năm operations

| Task | Confirmed version | Pending | Failure | Visible |
|---|---:|---|---|---|
| A | **2** | Không | Không | A mới, confirmed |
| B | **5** | Không | Không | done=true, confirmed |
| C | **10** | Không | **CONFLICT**, server v11 | done=false confirmed cũ |
| D | **2** | Không | Không | D mới, confirmed |
| E | **2** | **unknown op-5** | Chưa có failure xác nhận | Có thể hiện E local, nhãn “Chưa rõ đã lưu” |

Không rollback A/B/D. ACK op-5 muộn chỉ được nhận khi đúng operationId, taskId, batch/session scope, với E v3 hợp lệ. Bốn ACK thuộc tasks độc lập có thể đảo mọi thứ tự mà không đổi outcome. ACK op-1 lặp không apply hai lần, không làm version tăng giả.

### Ca C — GET B thành công, C lỗi 503, A thành công

A confirmed v3, B confirmed v7; C không có confirmed entity mới. Các slots: `A=ready`, `B=ready`, `C=error`. Không reset B khi C lỗi nếu nghiệp vụ là partial-ready của ba tasks độc lập.

~~~typescript
it('B success, C error, A success vẫn giữ hai entities', () => {
  // TestBed đã có HTTP providers như mục 12.3.
  const fixture = TestBed.createComponent(TaskReadHostComponent);
  const store = fixture.componentInstance.store;
  const http = TestBed.inject(HttpTestingController);

  store.setScope(scopeA);
  store.load('A');
  store.load('B');
  store.load('C');

  const a = http.expectOne('/api/tasks/A');
  const b = http.expectOne('/api/tasks/B');
  const c = http.expectOne('/api/tasks/C');

  b.flush({ id: 'B', title: 'Beta', done: true, version: 7 });

  c.flush(
    { code: 'TEMP_UNAVAILABLE' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  a.flush({ id: 'A', title: 'Alpha', done: false, version: 3 });

  expect(store.entities()['A'].version).toBe(3);
  expect(store.entities()['B'].version).toBe(7);
  expect(store.entities()['C']).toBeUndefined();
  expect(store.slots()['A'].phase).toBe('ready');
  expect(store.slots()['B'].phase).toBe('ready');
  expect(store.slots()['C'].phase).toBe('error');

  fixture.destroy();
  http.verify();
});
~~~

Nếu C thực ra là **permissions request** và A/B chỉ được phép hiển thị sau khi C thành công, partial-render là không hợp lệ về bảo mật. Tách bài toán tải dữ liệu độc lập khỏi authorization gate.

### Ca D — Writes cùng entity

A2 phải đợi ACK A1 trong workflow `concatMap`. Nếu A1 confirmed v8, A2 dùng `expectedVersion=8`, không phải 7 đã chụp lúc click. Tab khác có thể đẩy version lên 9; server atomic CAS/If-Match sẽ trả 409/412 nếu A2 dùng version cũ.

Nếu A1 timeout và outcome unknown, không gửi lại dưới operationId mới hoặc tự suy A1 đã thất bại. Cần query operation status, idempotency và version reconciliation. Test final title/done **chưa đủ** chứng minh ordering: cần assert thời điểm phát request B và expectedVersion trong payload.

### Ca E — Logout và callback Promise

Root store thường vẫn sống khi user logout. Phải invalidate private state A ngay; callback `tenant-A@epoch10` bị chặn bởi verified userId, tenantId, sessionEpoch, request/generation token và owner lifetime. Không đưa Task 42 của A vào UI B dù ID trùng.

Client unsubscribe HTTP không chứng minh backend PATCH rollback. Nếu operation của A vẫn commit sau logout, chỉ phiên A với quyền được xác minh lại hoặc một backend reconciliation workflow có thẩm quyền mới được kiểm tra trạng thái đó; không dùng token B để đọc private operation A.

### Ca F — Nối regression bug với test

| Bug | Test tương ứng | Assertion buộc phải fail |
|---|---|---|
| F1 thiếu requestId guard | Deferred Promise mục 15 / R1 | B/v9 không bị A/v8 đè |
| F2 ghi theo index | R2 mục 9, HTTP mục 12 | `entities[A].id===A` và `entities[B].id===B` |
| F3 clear toàn pending khi C lỗi | Mục 26.1 | A/B/D/E vẫn pending sau C conflict |
| F4 missing E ACK nhưng mark confirmed | Mục 20/22 | E vẫn unknown và confirmed v2 |
| F5 retry với operationId mới | Retry correlation mục 21 | Retry giữ `op-5` hoặc query status |
| F6 catchError ngoài inner | Partial GET mục 13/25 | Sau 503, source và các jobs sau còn chạy |
| F7 bỏ epoch guard | Mục 15.3 và 28.2 | Callback e10 không cập nhật state e11 |
| F8 bỏ version guard | Mục 11 | Confirmed v9 không hạ v8 |

**Giới hạn coverage:** nếu `HttpClient` đã được `switchMap` unsubscribe, xóa `requestId` guard có thể chưa đủ làm test HTTP fail vì callback cũ không tới. Để bảo vệ guard độc lập, dùng deferred Promise hoặc test pure predicate với requestId cũ. Mỗi negative test phải chạm đúng cơ chế nó muốn kiểm tra.

## 33. Lỗi thường gặp khi kiểm thử phản hồi đảo ngược và partial failure

| Dấu hiệu | Nguyên nhân khả dĩ | Cách xác nhận và sửa |
|---|---|---|
| Task cũ xuất hiện sau refresh | A response về muộn, thiếu token guard | Flush B trước A, assert version và title |
| Đã cancel nhưng test vẫn cố `flush` A | Nhầm `HttpTestingController` với SDK Promise không cancel | Assert `cancelled`, dùng deferred Promise cho callback muộn |
| B success khiến A bị mất pending | Một status/pending object chung | Assert pending A ngay sau ACK B |
| Confirmed v9 trở về v8 | Chỉ dùng latest request guard, thiếu server version check | Test bản v8 từ replica sau v9 |
| Tenant B thấy item của A | Cache hoặc callback không phân vùng theo scope | Test logout, epoch mismatch, same ID hai tenants |
| HTTP 503 của C xóa B | Error handler clear cả entities | Partial GET tests B success/C error/A success |
| `forkJoin` error cả trang | Không settle từng inner | `catchError` per source khi partial phù hợp |
| `forkJoin` không emit | Inner không complete hoặc complete không có value | Finite HTTP, `take(1)` hoặc empty policy |
| HTTP 200 nhưng UI hiện “đã lưu hết” | Chỉ xét status code | Parse `OperationResult` từng item |
| Conflict C rollback mọi optimistic writes | Global `pending={}` khi lỗi | Rollback chỉ đúng operationId/taskId |
| ACK E thiếu tự thành failure | Nhầm không có ACK với server reject | Mark unknown, status query |
| ACK E muộn cập nhật B | Correlation theo array index | Operation ID + task ID + scope |
| Duplicate ACK apply hai lần | Không dedupe resolved operation | Pure reducer idempotence tests |
| ACK đúng op ID nhưng sai task ID được nhận | Tin response payload không kiểm chứng | Map submitted op→task, reject mismatch |
| ACK từ batch Y vào batch X | Không so batchId | Wrong batch test và protocolErrors |
| Success ACK task.id khác request | Thiếu identity guard | Từ chối commit, unknown/reconcile |
| Success ACK version thấp hơn confirmed | Không kiểm tra monotonic version | Test v8 không hạ v9 |
| Operation timeout retry hai lần khác key | Mỗi retry sinh operationId mới | Idempotency + stable operationId |
| A2 PATCH chạy trước A1 confirmed | `mergeMap` cho same entity writes | `concatMap` per key, fresh expectedVersion |
| C conflict mà UI báo saved | Trộn optimistic với confirmed | Pending/failed/confirmed tách biệt |
| E unknown mà UI nói failed | Coi transport error là confirmed failure | Unknown UI, status reconciliation |
| Batch ACK đảo thứ tự làm sai mapping | Dùng response array position | 24 permutation tests khi bốn task độc lập |
| Component destroy vẫn có GET | Provider scope sai hoặc quên cleanup | `fixture.destroy()` + `req.cancelled` |
| Root state còn A sau logout | Chờ root `onDestroy` | Explicit auth invalidation |
| NgRx và SignalStore tính outcome khác nhau | Dùng hai bộ state logic | Cùng pure transitions + parity fixtures |
| State test xanh dù network leak | Không assert subscriptions | TestScheduler `expectSubscriptions` |
| HTTP test xanh nhưng SDK ghi state sai | SDK callback không theo RxJS unsubscribe | Deferred Promise + generation guard |
| Test timing flaky | Dùng `setTimeout` thay clock ảo | TestScheduler, `fakeAsync`, HttpTestingController |
| Retry conflict 409 vô hạn | Nhầm confirmed conflict với transient error | GET version, reconcile, user decision |
| UI báo saved ngay khi click | Nhầm accepted/pending với ACK | State inFlight/unknown/confirmed rõ ràng |
| API response sai JSON nhưng TS compile | Generic type không runtime validate | Gateway schema/identity validation |
| Duplicate ACK tăng logs vô hạn | At-least-once delivery nhưng telemetry không bounded | Dedupe, metrics có retention/throttle |
| Permissions lỗi nhưng dữ liệu vẫn hiển thị | Áp partial-ready vào hard auth gate | Kiểm thử quyền riêng, fail closed |
| ACK cũ còn xuất hiện sau đổi route | Router reuse component, không invalidate source | Test same component, route param đổi |
| Timeout batch 503 biến thành “không có ghi nào” | Suy rollback từ HTTP status | Mark unknown và query server operations |

### 33.1. Quy trình gỡ lỗi một race theo chiều dữ liệu

1. Viết timeline tuyệt đối: intent A/B, `requestId`, `scope`, version và mốc trả response.
2. Xác định A/B **cùng entity** hay **khác entity**; chúng cần latest-only hay cùng được giữ?
3. Xác định loại outcome: confirmed success, confirmed failure hay unknown.
4. Kiểm tra operator (`switchMap/mergeMap/concatMap`) và subscription timeline.
5. Kiểm tra key: task ID, operation ID, batch ID, tenant/user/session epoch.
6. Kiểm tra version guard ngay trước `patchState`/NgRx reducer commit.
7. Kiểm tra từng slot/pending status thay vì boolean toàn màn hình.
8. Kiểm tra error handling đặt bên trong inner hay vô tình giết outer.
9. Kiểm tra HTTP timeout/missing ACK không bị tự suy server rollback.
10. Chạy lại testcase với responses đảo thứ tự và thêm một failure độc lập.
11. Kiểm tra provider owner destroy/logout và private cache.
12. Chuyển phát hiện thành regression tests ở pure reducer + HTTP boundary phù hợp.

## 34. Checklist bàn giao bài kiểm thử nhất quán dữ liệu

- [ ] Đã phân biệt thứ tự ý định, thứ tự đến của response, server commit order và version?
- [ ] Hợp đồng latest-only hay per-entity independent được ghi rõ?
- [ ] Có test B đến trước A cho **cùng task ID**?
- [ ] Có test B đến trước A cho **hai task IDs khác nhau**?
- [ ] Có test request mới lỗi và old response không tự trở thành current?
- [ ] Có requestId/generation guard khi nguồn không hủy được?
- [ ] Có version guard để v8 không hạ confirmed v9?
- [ ] Response ID có được validate trước khi ghi?
- [ ] Scope userId/tenantId/sessionEpoch có được kiểm tra trước commit?
- [ ] Có test cùng task ID tồn tại ở hai tenants?
- [ ] Có test logout và route reuse mà store vẫn sống?
- [ ] Có deferred Promise test A resolve sau B?
- [ ] Có TestBed + HttpTestingController flush B trước A?
- [ ] Với cùng URL, GET cũ có `cancelled===true` khi lượt mới đến?
- [ ] Có test fixture destroy hủy active GET đúng provider scope?
- [ ] Marble test có `expectSubscriptions` bên cạnh `expectObservable`?
- [ ] Lỗi một GET không xóa entity thành công khác?
- [ ] Có phân biệt partial-ready với quyền truy cập bắt buộc?
- [ ] Đã xác định giao thức batch final response hay streaming partial ACK?
- [ ] Mỗi logical write có operationId ổn định?
- [ ] Không có operationId trùng giữa những operations đang pending?
- [ ] Có pending/confirmed/failed/unknown state riêng?
- [ ] Optimistic overlay không tự biến thành saved trước server ACK?
- [ ] Failure C rollback đúng overlay C, không clear pending A/B/D/E?
- [ ] Có test HTTP 200 partial với successes, failures và ACK bị thiếu?
- [ ] Có test transport 503 batch làm unresolved operations unknown?
- [ ] Có test sai batch ID không commit result?
- [ ] Có test ACK đúng operation ID nhưng sai task ID bị reject?
- [ ] Có test payload task ID không khớp request bị từ chối?
- [ ] Có test duplicate ACK idempotence?
- [ ] Có test version không hợp lệ không overwrite confirmed?
- [ ] Có test chỉ operation thiếu ACK mới unknown?
- [ ] Có test unknown→confirmed sau một authenticated late ACK/status query?
- [ ] Có test partial failure không rollback confirmed successes?
- [ ] Có test same-entity writes dùng version confirmed mới?
- [ ] Backend có atomic CAS/ETag/version integration tests?
- [ ] Có phân biệt client unsubscribe với server mutation rollback?
- [ ] Có retry policy riêng cho 409, validation, forbidden và unknown?
- [ ] Retry một logical write giữ cùng operationId?
- [ ] Có status query khi timeout không có terminal ACK?
- [ ] Có permutation/property tests cho các ACK độc lập?
- [ ] Tests không phụ thuộc sleep và tốc độ CI/mạng thật?
- [ ] Fake gateway không chứa dữ liệu production nhạy cảm?
- [ ] NgRx reducer và SignalStore dùng cùng domain oracle khi di trú?
- [ ] Có đếm pending/unknown/failed/confirmed và duplicate ACK metrics?
- [ ] Có negative tests xóa guard/rollback all/commit missing ACK?
- [ ] Backend verify authorization của request, không tin tenant header client?
- [ ] UI có nhãn “Chưa rõ đã lưu” cho unknown thay vì báo saved hoặc failed tùy tiện?

**Kết luận:** Kiểm thử nhất quán dữ liệu trong Angular không dừng ở việc HTTP đã trả kết quả hay component cuối cùng có một object hợp lệ. Ta phải tạo được **thứ tự phản hồi đảo ngược có kiểm soát** và **thất bại một phần**, rồi chứng minh các bất biến: response cũ không ghi đè ý định mới, server version không đi lùi, các entity độc lập không làm mất nhau, success đã confirmed được giữ, failure rollback đúng operation, unknown không bị tự suy là thành công/thất bại, và dữ liệu phiên A không lọt vào B. `HttpTestingController`, `TestScheduler`, deferred Promise, pure reducer và SignalStore tests bổ sung lẫn nhau; backend version/transaction/idempotency vẫn là lớp bảo đảm cuối cho mutations.

## 35. Tài liệu tham khảo

- [Angular — Signals](https://angular.dev/guide/signals)
- [Angular — Dependency injection](https://angular.dev/guide/di)
- [Angular — Hierarchical dependency injection](https://angular.dev/guide/di/hierarchical-dependency-injection)
- [Angular — Component lifecycle](https://angular.dev/guide/components/lifecycle)
- [Angular — DestroyRef](https://angular.dev/api/core/DestroyRef)
- [Angular — takeUntilDestroyed](https://angular.dev/api/core/rxjs-interop/takeUntilDestroyed)
- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests)
- [Angular — Testing HTTP requests](https://angular.dev/guide/http/testing)
- [Angular — HttpTestingController](https://angular.dev/api/common/http/testing/HttpTestingController)
- [Angular — TestRequest](https://angular.dev/api/common/http/testing/TestRequest)
- [Angular — TestBed](https://angular.dev/api/core/testing/TestBed)
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store)
- [NgRx — SignalStore RxJS integration](https://ngrx.io/guide/signals/rxjs-integration)
- [NgRx — Store](https://ngrx.io/guide/store)
- [NgRx — Reducers](https://ngrx.io/guide/store/reducers)
- [NgRx — Effects](https://ngrx.io/guide/effects)
- [NgRx — Store testing](https://ngrx.io/guide/store/testing)
- [RxJS — Observable](https://rxjs.dev/guide/observable)
- [RxJS — Subscription](https://rxjs.dev/guide/subscription)
- [RxJS — mergeMap](https://rxjs.dev/api/operators/mergeMap)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)
- [RxJS — concatMap](https://rxjs.dev/api/operators/concatMap)
- [RxJS — catchError](https://rxjs.dev/api/operators/catchError)
- [RxJS — forkJoin](https://rxjs.dev/api/index/function/forkJoin)
- [RxJS — TestScheduler](https://rxjs.dev/api/testing/TestScheduler)
- [RxJS — Marble testing](https://rxjs.dev/guide/testing/marble-testing)
- [MDN — HTTP 409 Conflict](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/409)
- [MDN — HTTP 412 Precondition Failed](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/412)
- [MDN — ETag](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/ETag)
- [MDN — If-Match](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/If-Match)
- [MDN — AbortController](https://developer.mozilla.org/en-US/docs/Web/API/AbortController)









