# Đối chiếu cập nhật từ API với cache hoặc optimistic state

Trong **ANGULAR_REACTIVE_PROGRAMMING**, Angular kết hợp **Signals, RxJS và NgRx** để tổ chức trạng thái, kết nối dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy request lỗi thời và kiểm thử các chuyển đổi trạng thái. Khi giao diện lưu **entity state** (danh sách sản phẩm, công việc, đơn hàng...), một tình huống đặc biệt khó xuất hiện: **giao diện đã có dữ liệu trong cache hoặc vừa cập nhật lạc quan, trong khi API trả về một bản dữ liệu khác**.

Ví dụ: task `t-7` có tiêu đề “Đang làm”, phiên bản server `revision=4`. Người dùng đổi thành “Đã làm”; UI hiển thị ngay trước khi PATCH hoàn tất. Trong lúc đó, một GET cũ trả về bản `revision=3`. Nếu reducer nạp response bằng `setAll` hoặc `upsertMany` mà không kiểm tra độ mới, UI **giật trở lại dữ liệu cũ**. Nếu PATCH thất bại, UI phải bỏ thay đổi chưa được xác nhận. Nếu một GET mới hơn trả `revision=6`, rollback không được phục hồi snapshot `revision=4` rồi ghi đè bản đã được server xác nhận.

**Đối chiếu (reconciliation)** là thiết kế quy tắc để xác định dữ liệu nào được giữ, dữ liệu nào được áp dụng, dữ liệu nào chỉ là dự đoán của client và hành động tiếp theo khi server không đồng ý. Trong chương **Entity state**, ta sẽ xây dựng một mô hình **NgRx Entity cache + optimistic overlay**, gắn mỗi response với **workspace, request ID, mutation ID và revision**. Từ đó, selector tạo read model cho Angular mà không tạo thêm nguồn sự thật writable.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **server-authoritative entity**, **client cache**, **optimistic state**, **pending command**, **draft chưa lưu** và **derived view**.
2. Giải thích vì sao **thời điểm response đến** không đủ xác định response nào mới hơn về nghiệp vụ.
3. Thiết kế normalized entity state với `@ngrx/entity`, giữ một cache bản đã xác nhận và một **overlay pending** tách biệt.
4. Viết reducer chỉ nhận snapshot API khi đúng **scope** và không cũ hơn phiên bản đang giữ; không làm mất optimistic edit còn chờ.
5. Đối chiếu `PATCH success` bằng `mutationId` và `revision`; xử lý `failure/conflict` bằng rollback có kiểm soát.
6. Phân biệt **rollback về cache mới nhất** với **khôi phục snapshot cũ**, tránh đè dữ liệu cập nhật từ nguồn khác.
7. Chọn RxJS flattening (`switchMap` cho GET latest-only, chính sách riêng cho mutation) và owner subscription phù hợp.
8. Xử lý các trường hợp thực tế: **ID tạm**, DELETE, dữ liệu phân trang, xung đột `409/412`, logout/đổi workspace và retry không rõ ACK.
9. Kiểm thử một **chuỗi action có race** thay vì chỉ nhìn kết quả cuối, sử dụng Jasmine, selector projector và `HttpTestingController`.

## 2. Năm khái niệm cần tách ra trước khi viết reducer

| Khái niệm | Ai sở hữu? | Có phải dữ liệu server đã xác nhận? | Ví dụ |
| --- | --- | --- | --- |
| **Server state** | Backend | Có, theo revision và quyền tương ứng | Task `t-7` revision 4. |
| **Client entity cache** | NgRx Store/repository | Bản sao đã biết, có thể stale | Task `t-7` revision 4 trong `entities`. |
| **Optimistic update** | Client pending operation | **Chưa** | Hiển thị “Đã làm” trong khi PATCH đang chờ. |
| **Local draft** | Form/Signal theo màn hình | Chưa; thậm chí chưa yêu cầu lưu | Người dùng đang nhập “Đã làm”. |
| **Derived view** | Selector/`computed` | Phép tính từ các nguồn trên | Task hiển thị = cache + patch pending. |

**Hai ranh giới quan trọng:**

- **Nhập form** không tự động đồng nghĩa **đã dispatch lưu**. Nhiều form nên giữ `FormGroup` hoặc Signal cho draft, chỉ gửi command khi người dùng chọn Save.
- **Optimistic view** không đồng nghĩa **server state**. Nó cần trạng thái pending và chính sách xử lý ACK/failure. Nếu chép giá trị optimistic đè lên canonical cache mà không giữ đủ metadata để rollback, rất dễ mất dấu dữ liệu nào đã được xác nhận.

### 2.1. Mô hình ba lớp dữ liệu

```text
Backend (authority)
    │ GET / PATCH response
    ▼
NgRx Entity cache (confirmed)
  entities: { "t-7": { revision: 4, title: "Đang làm" } }
    │
    ├────────────────────┐
    │                    ▼
    │              pendingById:
    │                "t-7": { patch: { title: "Đã làm" },
    │                         mutationId: "m-1",
    │                         baseRevision: 4 }
    │                    │
    └───── selector ◄─────┘
                │
                ▼
         Display model:
           { id: "t-7", title: "Đã làm",
             revision: 4, isPending: true }
                │
                ▼
         Angular template
```

Trong ví dụ, `revision:4` ở display model là **revision đã xác nhận của cache**, không phải “revision ảo” của optimistic patch. `isPending:true` cho biết một số trường hiển thị vẫn chưa được server chấp nhận.

### 2.2. Các bất biến cần được bảo toàn

Ta sẽ xây mô hình với những quy tắc:

- **I1 — Cache canonical:** `entities[id]` chỉ chứa snapshot từ server đã được chấp nhận, không chứa thay đổi chưa ACK.
- **I2 — Tính đơn điệu theo entity:** Với một ID, snapshot có `revision` **nhỏ hơn hoặc bằng** revision hiện có không được ghi đè dữ liệu mới (theo hợp đồng server mỗi lần thay đổi làm revision tăng).
- **I3 — Một mutation pending trên mỗi entity:** Demo này chỉ chấp nhận một edit chưa ACK cho cùng ID; các entity khác có thể sửa song song.
- **I4 — ACK đúng command:** `editSucceeded/editFailed` chỉ được áp dụng nếu `mutationId` khớp pending của entity cùng scope.
- **I5 — Rollback đúng:** Failure loại optimistic overlay, **không** phục hồi một bản canonical cũ khi cache đã nhận snapshot mới hơn.
- **I6 — Scope cô lập:** Response của workspace A không được sửa cache đang thuộc workspace B.
- **I7 — Derived view:** View hiển thị là phép tính từ cache và pending, không phải một bản sao writable thứ ba.
- **I8 — Bất biến reducer:** Không mutate state/action đầu vào; mọi action payload phải là plain serializable data.

Các invariant này là **hợp đồng của bài minh họa**. Với hệ thống cho phép nhiều mutation đang chờ trên cùng entity, cần mô hình **pending queue/operation log** và thuật toán rebase phức tạp hơn; không thể chỉ bỏ điều kiện I3 rồi hy vọng logic rollback vẫn đúng.

## 3. Vì sao “response đến sau là mới hơn” là giả định sai?

Hai request GET có thể được gửi và hoàn thành theo thứ tự khác:

```text
t0  GET A được gửi khi task revision=4
t1  PATCH được server xác nhận → revision=5
t2  GET B được gửi và đọc revision=5
t3  GET B trả về revision=5        [mới]
t4  GET A trả về revision=4        [đến muộn nhưng CŨ]
```

Nếu reducer dùng:

```ts
// KHÔNG NÊN nếu chỉ nhìn thời điểm action đến.
on(loadSucceeded, (state, { tasks }) =>
  adapter.setAll(tasks, state)
);
```

GET A đến sau có thể xóa giá trị revision 5. `switchMap` giải quyết trường hợp **GET A và GET B thuộc cùng một latest-only pipeline**, nhưng không bảo vệ mọi nguồn khác: một cache service, WebSocket hoặc Effect khác vẫn có thể phát action nhận dữ liệu cũ.

### 3.1. Phân biệt ba loại “độ mới”

1. **Request ID** xác định một lượt tải mà UI hiện hành đang quan tâm. Nó không chứng minh response chứa revision mới nhất.
2. **Entity revision** do backend quản lý, cho biết thứ tự phiên bản **của cùng một entity**; không nên tự suy ra thứ tự giữa hai ID khác nhau.
3. **Workspace/user scope** xác định **dữ liệu thuộc ai**. Response có revision cao nhưng sai scope vẫn phải bỏ.

Không dùng `Date.now()` từ client để quyết định snapshot nào “mới hơn” nếu backend không cam kết đồng hồ và cách so sánh đáng tin. Tương tự, `updatedAtIso` dùng cho hiển thị không nhất thiết là một concurrency token đủ mạnh. Ví dụ dùng `revision` nguyên, tăng đơn điệu theo ID và được backend bảo đảm.

### 3.2. Bảng quyết định khi nhận snapshot

| Tình huống | Hành động phù hợp |
| --- | --- |
| Entity chưa có trong cache, scope đúng, DTO hợp lệ | Thêm snapshot canonical. |
| Response revision 7, cache revision 5 | Cập nhật canonical lên 7. |
| Response revision 5, cache revision 7 | Bỏ response cũ. |
| Response revision 7, cache revision 7 | Trong hợp đồng revision bất biến, không cần ghi đè; nếu payload khác nhau, ghi nhận vi phạm API. |
| Workspace không khớp | Bỏ action, không thay scope hiện tại. |
| Đang có optimistic edit | Cập nhật canonical nếu response đủ mới, **giữ overlay** cho tới ACK/failure của đúng mutation. |
| Dữ liệu không thuộc trang API hiện tại | Không tự xóa entity cache chỉ vì response trang đó không chứa ID. |

## 4. Tình huống mẫu và API giả định

Giả sử một bảng công việc được chia theo **workspace**. API cung cấp:

```text
GET   /api/workspaces/:workspaceId/tasks
PATCH /api/workspaces/:workspaceId/tasks/:taskId

Request PATCH:
  JSON body: { title?: string, done?: boolean }
  If-Match: "<baseRevision>"   (hợp đồng minh họa)

Response GET:
  TaskDto[]  (bản ghi có revision)

Response PATCH thành công:
  TaskDto    (revision đã tăng)

Response PATCH xung đột:
  HTTP 409 hoặc 412
```

Trong HTTP thật, `If-Match` thường dùng **ETag** theo định dạng API quy định, không mặc nhiên là chuỗi số nguyên revision. Ở đây backend **giả định chấp nhận chuỗi revision** như concurrency token; nếu server dùng ETag opaque, thay bằng `etag` thực và không tự xây token.

### 4.1. Ví dụ dữ liệu server

```json
[
  {
    "id": "t-7",
    "workspaceId": "w-alpha",
    "title": "Đang làm",
    "done": false,
    "revision": 4
  },
  {
    "id": "t-8",
    "workspaceId": "w-alpha",
    "title": "Kiểm thử",
    "done": true,
    "revision": 2
  }
]
```

Client có thể hiển thị hai task, sửa một task trước ACK, nhận GET reload trong khi PATCH chờ, hoặc chuyển workspace trước khi response đến.

### 4.2. Phạm vi đơn giản hóa của code

Để tập trung vào reconciliation, phiên bản có thể triển khai dưới đây:

- Chỉ hỗ trợ **edit `title/done`** của entity đã có; không xử lý optimistic CREATE/DELETE trong reducer chính.
- Mỗi entity chỉ có **một edit pending**; action edit tiếp theo cho ID đó bị từ chối theo policy no-op, **không được xếp hàng ngầm**.
- Các entity khác nhau có thể cập nhật song song; Effect cần giới hạn concurrency và xử lý scope theo kiến trúc thực.
- API bảo đảm mỗi sửa đổi thành công tạo revision mới tăng cho đúng entity và workspace.
- GET response dùng làm **merge snapshot**; không xem absence trong response là lệnh delete.
- Backend chịu trách nhiệm xác thực quyền, validation và concurrency; TypeScript types **không thay thế** runtime schema validation.

Những giới hạn này rất quan trọng: thay đổi một giả định (ví dụ cho phép hai PATCH đang chờ cùng ID) cần thay cả state machine và bộ test.

## 5. Dữ liệu typed và normalized NgRx Entity state

`@ngrx/entity` quản lý danh sách IDs cùng dictionary entity theo khóa. Lợi ích chính là **tránh lưu trùng cùng object ở nhiều nơi**, cập nhật từng entity có cấu trúc nhất quán, và có selector dễ dùng.

### 5.1. Model

```ts
// tasks.models.ts
import { EntityState } from '@ngrx/entity';

export interface TaskDto {
  readonly id: string;
  readonly workspaceId: string;
  readonly title: string;
  readonly done: boolean;
  readonly revision: number;
}

export interface TaskPatch {
  readonly title?: string;
  readonly done?: boolean;
}

export interface PendingEdit {
  readonly mutationId: string;
  readonly baseRevision: number;
  readonly patch: TaskPatch;
}

export type EditFailureReason =
  | 'conflict'
  | 'validation'
  | 'network'
  | 'unknown';

export type LoadStatus = 'idle' | 'loading' | 'success' | 'error';

export interface TasksExtraState {
  readonly workspaceId: string | null;
  readonly activeLoadId: string | null;
  readonly loadStatus: LoadStatus;
  readonly pendingById: Readonly<Record<string, PendingEdit>>;
  readonly errorsById: Readonly<Record<string, EditFailureReason>>;
}

export type TasksState = EntityState<TaskDto> & TasksExtraState;

export interface TaskView extends TaskDto {
  readonly isPending: boolean;
  readonly editError: EditFailureReason | null;
}
```

**Không** thêm `displayTasks` hay `optimisticTasks` thành writable state thứ hai. `TaskView` là kết quả dẫn xuất. `PendingEdit.patch` chỉ chứa những trường người dùng muốn thay đổi; `baseRevision` là phiên bản canonical tại thời điểm chấp nhận command.

### 5.2. Adapter và initial state

```ts
// tasks.state.ts
import { createEntityAdapter } from '@ngrx/entity';
import {
  TaskDto, TasksExtraState, TasksState
} from './tasks.models';

export const tasksAdapter = createEntityAdapter<TaskDto>({
  selectId: task => task.id,
  sortComparer: false
});

export const initialTasksState: TasksState =
  tasksAdapter.getInitialState<TasksExtraState>({
    workspaceId: null,
    activeLoadId: null,
    loadStatus: 'idle',
    pendingById: {},
    errorsById: {}
  });
```

Một ví dụ state sau khi tải:

```json
{
  "ids": ["t-7", "t-8"],
  "entities": {
    "t-7": {
      "id": "t-7",
      "workspaceId": "w-alpha",
      "title": "Đang làm",
      "done": false,
      "revision": 4
    },
    "t-8": {
      "id": "t-8",
      "workspaceId": "w-alpha",
      "title": "Kiểm thử",
      "done": true,
      "revision": 2
    }
  },
  "workspaceId": "w-alpha",
  "activeLoadId": null,
  "loadStatus": "success",
  "pendingById": {},
  "errorsById": {}
}
```

Đây là một **normalized cache** cho một workspace đang hoạt động, không phải cơ sở dữ liệu toàn ứng dụng. Khi đổi workspace, demo chủ động reset dữ liệu để không hiển thị entity của workspace trước. Nếu cần nhiều workspace cache cùng lúc, phải phân vùng dictionary theo scope/feature key và đặt selector đúng workspace.

## 6. Action creators: tách load, optimistic edit và kết quả xác nhận

Ta đặt tên action theo **ý định** và **sự kiện đã xảy ra**:

- `workspaceOpened`: scope của read model đã đổi.
- `loadTasksRequested`: người dùng/hệ thống muốn GET snapshot.
- `loadTasksSucceeded/Failed`: kết quả GET; có `requestId` để loại kết quả không còn thuộc lượt tải hiện hành.
- `editTaskRequested`: ý định optimistic, có `mutationId` để định danh.
- `editTaskSucceeded/Failed`: PATCH được server chấp nhận hoặc báo lỗi; có cùng `mutationId` để đối chiếu.

### 6.1. Khai báo action typed

```ts
// tasks.actions.ts
import { createAction, props } from '@ngrx/store';
import {
  EditFailureReason, TaskDto, TaskPatch
} from './tasks.models';

export const workspaceOpened = createAction(
  '[Workspace] Opened',
  props<{ workspaceId: string }>()
);

// Khi logout/đổi session, reset cả cache dù workspace ID không đổi.
export const tasksSessionReset = createAction(
  '[Auth] Tasks Session Reset'
);

export const loadTasksRequested = createAction(
  '[Tasks Page] Load Requested',
  props<{ workspaceId: string; requestId: string }>()
);

export const loadTasksSucceeded = createAction(
  '[Tasks API] Load Succeeded',
  props<{
    workspaceId: string;
    requestId: string;
    tasks: readonly TaskDto[];
  }>()
);

export const loadTasksFailed = createAction(
  '[Tasks API] Load Failed',
  props<{ workspaceId: string; requestId: string }>()
);

export const editTaskRequested = createAction(
  '[Task Editor] Edit Requested',
  props<{
    workspaceId: string;
    id: string;
    mutationId: string;
    patch: TaskPatch;
  }>()
);

export const editTaskSucceeded = createAction(
  '[Tasks API] Edit Succeeded',
  props<{
    workspaceId: string;
    id: string;
    mutationId: string;
    task: TaskDto;
  }>()
);

export const editTaskFailed = createAction(
  '[Tasks API] Edit Failed',
  props<{
    workspaceId: string;
    id: string;
    mutationId: string;
    reason: EditFailureReason;
  }>()
);
```

Các payload dùng plain objects, primitives và arrays, phù hợp với NgRx runtime checks/DevTools. Không dispatch nguyên `HttpErrorResponse`/`Error`, `Date`, `Promise` hoặc instance `FormGroup` vào Store.

**Thứ tự xử lý:** Với NgRx Store/Effects thông thường, reducer nhận và xử lý `editTaskRequested`, sau đó Effect quan sát action đã được xử lý qua `Actions`. Vì vậy Effect có thể đọc pending mutation từ Store để biết yêu cầu nào đã được reducer **chấp nhận**; ta sẽ kiểm tra `mutationId` trong Effect thay vì gửi HTTP cho mọi ý định bị reducer no-op.

### 6.2. Vì sao cần cả `requestId` và `mutationId`?

| Khóa | Thuộc tác vụ nào | Công dụng |
| --- | --- | --- |
| `requestId` | GET snapshot | Chỉ lượt tải UI mới nhất được phép kết thúc loading; không đánh đồng với entity revision. |
| `mutationId` | PATCH optimistic | Chỉ ACK/failure của edit đang chờ mới được phép giải phóng overlay. |
| `workspaceId` | Cả GET và PATCH | Chặn dữ liệu phiên/workspace cũ ghi vào workspace mới. |
| `revision` | Từng entity từ backend | Chọn snapshot canonical mới hơn, ngăn stale response overwrite. |

Một `requestId` mới không làm cho dữ liệu response mới hơn về nghiệp vụ. Một `revision` mới cũng không cấp quyền tự động ghi vào workspace khác. Đây là **bốn chiều kiểm tra khác nhau**, không phải bốn cách đặt tên cho cùng một timestamp.

## 7. Các hàm thuần hỗ trợ reducer

Để giữ reducer ngắn và có thể kiểm thử, tách xác thực patch, sao chép dictionary và chọn snapshot mới.

### 7.1. Validation patch và thao tác xóa key bất biến

```ts
// tasks.logic.ts
import {
  TaskDto, TaskPatch, TasksState
} from './tasks.models';

export function isValidTaskId(id: string): boolean {
  return /^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$/.test(id);
}

export function isValidPatch(patch: TaskPatch): boolean {
  const keys = Object.keys(patch);
  if (keys.length === 0) return false;
  if (keys.some(key => key !== 'title' && key !== 'done')) {
    return false;
  }
  if (
    'title' in patch &&
    (
      typeof patch.title !== 'string' ||
      patch.title.trim().length === 0 ||
      patch.title.length > 100
    )
  ) {
    return false;
  }
  if ('done' in patch && typeof patch.done !== 'boolean') {
    return false;
  }
  return true;
}

export function omitKey<T>(
  source: Readonly<Record<string, T>>,
  key: string
): Readonly<Record<string, T>> {
  const next = { ...source };
  delete next[key];
  return next;
}

export function isSameTaskPatch(
  current: TaskDto,
  patch: TaskPatch
): boolean {
  return (
    (patch.title === undefined || patch.title === current.title) &&
    (patch.done === undefined || patch.done === current.done)
  );
}

// Chọn nhiều nhất một snapshot mới hơn cho mỗi ID trong một batch.
export function getFreshSnapshots(
  state: TasksState,
  incoming: readonly TaskDto[]
): readonly TaskDto[] {
  const latestById = new Map<string, TaskDto>();

  for (const task of incoming) {
    if (
      task.workspaceId !== state.workspaceId ||
      !isValidTaskId(task.id) ||
      !Number.isSafeInteger(task.revision) ||
      task.revision < 0
    ) {
      continue;
    }

    const cachedRevision = state.entities[task.id]?.revision ?? -1;
    const batchRevision = latestById.get(task.id)?.revision ?? -1;
    if (task.revision > Math.max(cachedRevision, batchRevision)) {
      latestById.set(task.id, { ...task });
    }
  }

  return [...latestById.values()];
}
```

Ở `getFreshSnapshots`, một batch có thể chứa nhiều bản cho cùng ID, nên ta **giữ bản revision cao nhất**, không để thứ tự phần tử trong response quyết định “bản cuối”. Nếu revision bằng nhau nhưng nội dung khác, dữ liệu API đã vi phạm hợp đồng về revision bất biến; cần log/điều tra ở adapter, không tự đoán bằng đồng hồ client.

`getFreshSnapshots` là một **hàm thuần**: nó không sửa input và không gọi HTTP. Code chỉ kiểm tra một số điều kiện vì giả định DTO đã qua validation tại biên API. Nếu gọi trực tiếp hàm với JSON tùy ý có `task=null` hoặc sai kiểu title/done, cần schema validation trước (mục 12).

### 7.2. Vì sao `isSameTaskPatch` quan trọng?

Nếu người dùng bấm Lưu nhưng giá trị không thay đổi so với canonical cache, demo **không tạo optimistic mutation mới**. Điều này tránh gửi PATCH không cần thiết và một trạng thái pending vô nghĩa.

Trong ứng dụng có tác vụ audit bắt buộc ghi nhận mỗi lần nhấn Lưu, có thể vẫn cần một **command event** ngay cả khi nội dung không đổi. Khi đó không dùng check no-op làm “bằng chứng người dùng chưa thao tác”; event log và entity snapshot là hai trách nhiệm khác nhau.

## 8. Reducer đối chiếu cache với optimistic overlay

Ta sẽ dùng một reducer thống nhất để quản lý **canonical data**, **pending mutations**, **load request** và **edit errors**.

### 8.1. Code reducer hoàn chỉnh

```ts
// tasks.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  editTaskFailed, editTaskRequested, editTaskSucceeded,
  loadTasksFailed, loadTasksRequested,
  loadTasksSucceeded, tasksSessionReset, workspaceOpened
} from './tasks.actions';
import { TasksExtraState, TasksState } from './tasks.models';
import { initialTasksState, tasksAdapter } from './tasks.state';
import {
  getFreshSnapshots, isSameTaskPatch,
  isValidPatch, isValidTaskId, omitKey
} from './tasks.logic';

export const tasksReducer = createReducer(
  initialTasksState,

  // Auth/session boundary phải xóa cache và pending.
  on(tasksSessionReset, (): TasksState => initialTasksState),

  // Một workspace được xem là owner của một slice state này.
  on(workspaceOpened, (state, { workspaceId }): TasksState => {
    if (state.workspaceId === workspaceId) return state;

    const fresh: TasksExtraState = {
      workspaceId,
      activeLoadId: null,
      loadStatus: 'idle',
      pendingById: {},
      errorsById: {}
    };
    return tasksAdapter.getInitialState<TasksExtraState>(fresh);
  }),

  on(loadTasksRequested, (
    state, { workspaceId, requestId }
  ): TasksState => {
    if (state.workspaceId !== workspaceId) return state;
    return {
      ...state,
      activeLoadId: requestId,
      loadStatus: 'loading'
    };
  }),

  on(loadTasksSucceeded, (
    state, { workspaceId, requestId, tasks }
  ): TasksState => {
    if (
      state.workspaceId !== workspaceId ||
      state.activeLoadId !== requestId
    ) return state;

    // GET có thể đến muộn, nhưng không được làm revision lùi.
    const freshTasks = getFreshSnapshots(state, tasks);
    return tasksAdapter.upsertMany(freshTasks, {
      ...state,
      activeLoadId: null,
      loadStatus: 'success'
      // pendingById vẫn còn nguyên.
    });
  }),

  on(loadTasksFailed, (
    state, { workspaceId, requestId }
  ): TasksState => {
    if (
      state.workspaceId !== workspaceId ||
      state.activeLoadId !== requestId
    ) return state;
    return {
      ...state,
      activeLoadId: null,
      loadStatus: 'error'
      // Giữ cache và pending để UI có thể biết dữ liệu stale.
    };
  }),

  on(editTaskRequested, (
    state, { workspaceId, id, mutationId, patch }
  ): TasksState => {
    if (
      state.workspaceId !== workspaceId ||
      !isValidTaskId(id) ||
      mutationId.trim().length === 0 ||
      !isValidPatch(patch) ||
      state.pendingById[id] !== undefined
    ) return state;

    const confirmed = state.entities[id];
    if (
      !confirmed ||
      confirmed.workspaceId !== workspaceId ||
      isSameTaskPatch(confirmed, patch)
    ) return state;

    return {
      ...state,
      pendingById: {
        ...state.pendingById,
        [id]: {
          mutationId,
          baseRevision: confirmed.revision,
          patch: { ...patch }
        }
      },
      errorsById: omitKey(state.errorsById, id)
    };
  }),

  on(editTaskSucceeded, (
    state, { workspaceId, id, mutationId, task }
  ): TasksState => {
    const pending = state.pendingById[id];
    if (
      state.workspaceId !== workspaceId ||
      !pending ||
      pending.mutationId !== mutationId ||
      task.id !== id ||
      task.workspaceId !== workspaceId ||
      !Number.isSafeInteger(task.revision) ||
      task.revision <= pending.baseRevision
    ) return state;

    const cleaned: TasksState = {
      ...state,
      pendingById: omitKey(state.pendingById, id),
      errorsById: omitKey(state.errorsById, id)
    };
    // Có thể một GET/push đã cập nhật cache còn mới hơn ACK.
    return tasksAdapter.upsertMany(
      getFreshSnapshots(cleaned, [task]),
      cleaned
    );
  }),

  on(editTaskFailed, (
    state, { workspaceId, id, mutationId, reason }
  ): TasksState => {
    const pending = state.pendingById[id];
    if (
      state.workspaceId !== workspaceId ||
      !pending ||
      pending.mutationId !== mutationId
    ) return state;

    return {
      ...state,
      pendingById: omitKey(state.pendingById, id),
      errorsById: {
        ...state.errorsById,
        [id]: reason
      }
      // KHÔNG khôi phục một snapshot cũ vào entities.
    };
  })
);
```

**Điểm cốt lõi:** `editTaskRequested` **không sửa `entities[id]`**, mà chỉ tạo một overlay `pendingById[id]`. Do đó, một GET mới có thể cập nhật cache canonical mà không làm mất ý định optimistic. `editTaskFailed` xóa overlay và thêm lỗi, selector sẽ nhìn thấy canonical **mới nhất đang giữ**, không phải cố “undo” về snapshot cũ.

### 8.2. Giải thích từng transition

| Action | Canonical cache | Pending overlay | Điều kiện chấp nhận |
| --- | --- | --- | --- |
| `workspaceOpened(wB)` | Reset theo scope | Reset | Scope thực sự đổi. |
| `loadTasksRequested(r2)` | Giữ nguyên | Giữ nguyên | Workspace đang active. |
| `loadTasksSucceeded(r2)` | Upsert bản revision cao hơn | Giữ nguyên | Đúng workspace và active request. |
| `loadTasksSucceeded(r1)` sau r2 | Không thay | Không thay | Bị từ chối do requestId cũ. |
| `editTaskRequested(m1)` | Giữ nguyên | Thêm patch cho ID | Entity tồn tại, patch hợp lệ, chưa có pending cùng ID. |
| `editTaskSucceeded(m1)` | Upsert ACK nếu mới hơn cache | Xóa m1 | Đúng ID/scope/mutationId, ACK revision > base. |
| `editTaskFailed(m1)` | **Giữ nguyên** | Xóa m1, ghi error | Đúng pending mutation. |
| `editTaskSucceeded(m0)` đến muộn | Không thay | Không thay | mutationId không còn khớp. |

### 8.3. Tại sao không dùng `adapter.setAll` cho mọi GET?

`setAll` có ngữ nghĩa **thay thế toàn bộ tập entity** trong state. Nó phù hợp khi response là **snapshot đầy đủ, authoritative, đúng scope**, có cơ chế xử lý entity biến mất và tính nhất quán của snapshot được chứng minh. Nhưng một GET danh sách theo filter, trang, hoặc response cache cũ không phải bằng chứng mọi entity không xuất hiện đã bị xóa.

Ví dụ GET trang 1 chỉ có `t-7`; nếu dùng `setAll([t7],state)` lên cache đang có `t-7` và `t-8` từ trang 2, bạn có thể vô tình xóa `t-8`. `upsertMany` giữ dữ liệu ngoài response, nhưng đổi lại **không tự xóa entity đã bị server delete**. Xử lý delete và full-snapshot coverage cần protocol riêng (mục 15).

### 8.4. Cần quan tâm khả năng PATCH được nhận nhưng reducer no-op

Reducer có thể no-op một `editTaskRequested` do patch trống, entity không có, hoặc entity đang pending. **Effects vẫn nhìn thấy action được dispatch**. Nếu Effect gửi HTTP cho mọi action yêu cầu mà không kiểm tra đã được chấp nhận, UI và server sẽ lệch. Mục 11 dùng kiểm tra `mutationId` trong Store ngay trước khi tạo HTTP, để chỉ những mutation nằm trong pending mới được thực hiện.

## 9. Selector ghép cache canonical và optimistic overlay

Không cần ghi kết quả optimistic đè lên `entities` để giao diện cập nhật ngay. Một **selector thuần** có thể xây `TaskView` từ hai nguồn:

```ts
// tasks.selectors.ts
import {
  createFeatureSelector, createSelector
} from '@ngrx/store';
import { TaskView, TasksState } from './tasks.models';
import { tasksAdapter } from './tasks.state';

export const selectTasksState =
  createFeatureSelector<TasksState>('tasks');

export const {
  selectAll: selectCanonicalTasks,
  selectEntities: selectCanonicalEntities
} = tasksAdapter.getSelectors(selectTasksState);

export const selectTaskViews = createSelector(
  selectCanonicalTasks,
  selectTasksState,
  (tasks, state): readonly TaskView[] =>
    tasks.map(task => {
      const pending = state.pendingById[task.id];
      return {
        ...task,
        ...(pending?.patch ?? {}),
        // revision giữ nguyên của cache canonical.
        isPending: pending !== undefined,
        editError: state.errorsById[task.id] ?? null
      };
    })
);

export const selectPendingCount = createSelector(
  selectTasksState,
  state => Object.keys(state.pendingById).length
);

export const selectDoneCount = createSelector(
  selectTaskViews,
  views => views.filter(task => task.done).length
);

export const selectLoadStatus = createSelector(
  selectTasksState,
  state => state.loadStatus
);
```

**Chú ý:** `selectDoneCount` trong ví dụ phản ánh **optimistic view**. Nếu một báo cáo nghiệp vụ phải đếm **chỉ task đã được server xác nhận**, hãy xây selector từ `selectCanonicalTasks` thay vì `selectTaskViews`. Hai con số có thể khác nhau trong lúc đang có PATCH pending, và sự khác nhau đó **có ý nghĩa**.

### 9.1. Ví dụ hiển thị theo ba thời điểm

```text
t0  Cache:
      { title: "Đang làm", done: false, revision: 4 }
    Pending: none
    View:    "Đang làm"  isPending=false

t1  editRequested(m1, { title: "Đã làm" })
    Cache:   { title: "Đang làm", done: false, revision: 4 }
    Pending: { m1, baseRevision: 4, patch: { title: "Đã làm" } }
    View:    "Đã làm"    isPending=true

t2  API success(m1, task revision=5, title="Đã làm")
    Cache:   { title: "Đã làm", done: false, revision: 5 }
    Pending: none
    View:    "Đã làm"    isPending=false
```

Giao diện có thể không đổi chữ ở t2 nhưng **thay đổi trạng thái xác nhận** (bỏ spinner “Đang lưu”). Đây chính là mục đích optimistic UI: giảm độ trễ cảm nhận nhưng vẫn cho biết lệnh chưa được server ACK.

### 9.2. Lỗi thì rollback cái gì?

Nếu ở t2 API báo lỗi, reducer **xóa pending m1**:

```text
Cache:   { title: "Đang làm", revision: 4 }
Pending: none
Error:   conflict | network | validation | unknown
View:    "Đang làm"    isPending=false
```

Nếu trong lúc chờ PATCH có một GET/push cập nhật cache lên revision 6, rollback **hiển thị revision 6**, không quay về revision 4. Đây là ưu điểm quan trọng so với cách lưu `previousTask` rồi `setOne(previousTask)` trong failure handler.

## 10. Validate DTO và phân loại lỗi ở biên HTTP

Generic của `HttpClient.get<TaskDto[]>` chỉ hỗ trợ **kiểu TypeScript tại compile-time**. Nó không chứng minh JSON server có đúng field, revision nguyên, workspace hay không. Nếu API là nguồn không đáng tin hoặc có rủi ro đổi schema, nên **validate runtime trước khi dispatch action success**.

### 10.1. Parser cho response API

```ts
// tasks.api-model.ts
import { HttpErrorResponse } from '@angular/common/http';
import {
  EditFailureReason, TaskDto
} from './tasks.models';
import { isValidTaskId } from './tasks.logic';

export function parseTask(
  raw: unknown,
  expectedWorkspaceId: string
): TaskDto {
  if (raw === null || typeof raw !== 'object' || Array.isArray(raw)) {
    throw new Error('Task DTO phải là object');
  }

  const value = raw as Record<string, unknown>;
  if (
    typeof value['id'] !== 'string' ||
    !isValidTaskId(value['id']) ||
    value['workspaceId'] !== expectedWorkspaceId ||
    typeof value['title'] !== 'string' ||
    value['title'].trim().length === 0 ||
    value['title'].length > 100 ||
    typeof value['done'] !== 'boolean' ||
    typeof value['revision'] !== 'number' ||
    !Number.isSafeInteger(value['revision']) ||
    value['revision'] < 0
  ) {
    throw new Error('Task DTO không hợp lệ hoặc sai workspace');
  }

  return {
    id: value['id'],
    workspaceId: expectedWorkspaceId,
    title: value['title'],
    done: value['done'],
    revision: value['revision']
  };
}

export function parseTasks(
  raw: unknown,
  expectedWorkspaceId: string
): readonly TaskDto[] {
  if (!Array.isArray(raw)) {
    throw new Error('Danh sách tasks phải là array');
  }
  return raw.map(value => parseTask(value, expectedWorkspaceId));
}

export function classifyEditFailure(
  error: unknown
): EditFailureReason {
  if (error instanceof HttpErrorResponse) {
    if (error.status === 409 || error.status === 412) {
      return 'conflict';
    }
    if (error.status === 400 || error.status === 422) {
      return 'validation';
    }
    if (error.status === 0) {
      return 'network';
    }
  }
  return 'unknown';
}
```

`parseTask` trả object plain mới, chỉ chứa các field đã xác thực. Những dữ liệu ngoài như text bí mật, tokens hoặc stack traces không cần đưa vào Store. `classifyEditFailure` trả mã lỗi đơn giản, không dispatch nguyên `HttpErrorResponse`.

**Phân loại trạng thái HTTP:** `status=0` thường là lỗi mạng/transport trong môi trường browser, nhưng không cho biết server **đã nhận hoặc commit** request hay chưa. Với mutation có tác động bên ngoài, `network` là trạng thái **chưa rõ kết quả**; nếu nghiệp vụ không cho phép retry mù, cần tra cứu server bằng command ID/idempotency key thay vì chỉ rollback rồi khẳng định chưa lưu.

### 10.2. Backend revision phải có tính chất gì?

Các hàm trong bài dựa trên hợp đồng:

1. Revision là số nguyên an toàn, không âm.
2. Với **cùng một task ID và workspace**, mỗi thay đổi được server chấp nhận làm revision **tăng nghiêm ngặt**.
3. Cùng revision xác định một snapshot canonical duy nhất, không có hai payload khác nhau cùng phiên bản.
4. Response PATCH chỉ được coi ACK hợp lệ khi thuộc đúng task/workspace và revision tăng so với `baseRevision` của command.

Nếu backend dùng ETag opaque, timestamp không đảm bảo thứ tự hoặc version vector, phải thay logic so sánh bằng quy tắc tương ứng. **Không tự tăng revision trên client như thể server đã xác nhận**.

## 11. NgRx Effects: GET latest-only và PATCH có ACK riêng

Hai luồng có **ngữ nghĩa khác nhau**:

- **GET list:** Khi người dùng tải lại cùng màn hình, request mới có thể thay thế kết quả request trước ⇒ `switchMap` phù hợp với latest-only.
- **PATCH edit:** Hai entity khác nhau có thể được chỉnh độc lập, nhưng không được lặng lẽ hủy mutation chỉ vì một action edit khác đến ⇒ `mergeMap` với concurrency có giới hạn, kết hợp **mỗi ID một pending mutation**.

### 11.1. Effects triển khai

```ts
// tasks.effects.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { Store } from '@ngrx/store';
import {
  EMPTY, catchError, filter, map, mergeMap,
  of, switchMap, take, withLatestFrom
} from 'rxjs';
import {
  editTaskFailed, editTaskRequested, editTaskSucceeded,
  loadTasksFailed, loadTasksRequested, loadTasksSucceeded
} from './tasks.actions';
import {
  classifyEditFailure, parseTask, parseTasks
} from './tasks.api-model';
import { selectTasksState } from './tasks.selectors';

@Injectable()
export class TasksEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);
  private readonly store = inject(Store);

  // Chỉ kết quả GET active mới cần chuyển thành load success.
  readonly load$ = createEffect(() => this.actions$.pipe(
    ofType(loadTasksRequested),
    // Chỉ xử lý request reducer thực sự chấp nhận.
    withLatestFrom(this.store.select(selectTasksState)),
    filter(([action, state]) =>
      state.workspaceId === action.workspaceId &&
      state.activeLoadId === action.requestId
    ),
    switchMap(([{ workspaceId, requestId }]) =>
      this.http.get<unknown>(
        '/api/workspaces/' + encodeURIComponent(workspaceId) +
        '/tasks'
      ).pipe(
        map(raw => loadTasksSucceeded({
          workspaceId,
          requestId,
          tasks: parseTasks(raw, workspaceId)
        })),
        catchError(() => of(loadTasksFailed({
          workspaceId, requestId
        })))
      )
    )
  ));

  // Các entity khác nhau có thể cập nhật song song, tối đa 4.
  readonly edit$ = createEffect(() => this.actions$.pipe(
    ofType(editTaskRequested),
    mergeMap(action =>
      // Chỉ khi có slot concurrency, đọc pending hiện hành.
      this.store.select(selectTasksState).pipe(
        take(1),
        switchMap(state => {
          const pending = state.pendingById[action.id];
          if (
            state.workspaceId !== action.workspaceId ||
            !pending ||
            pending.mutationId !== action.mutationId
          ) {
            return EMPTY; // Reducer đã no-op hoặc scope đã đổi.
          }

          return this.http.patch<unknown>(
            '/api/workspaces/' +
              encodeURIComponent(action.workspaceId) +
              '/tasks/' + encodeURIComponent(action.id),
            pending.patch,
            {
              // Hợp đồng API demo: server chấp nhận revision
              // dạng chuỗi làm If-Match token.
              headers: {
                'If-Match': String(pending.baseRevision)
              }
            }
          ).pipe(
            map(raw => {
              const task = parseTask(raw, action.workspaceId);
              if (
                task.id !== action.id ||
                task.revision <= pending.baseRevision
              ) {
                throw new Error('ACK không đúng task/revision');
              }
              return editTaskSucceeded({
                workspaceId: action.workspaceId,
                id: action.id,
                mutationId: action.mutationId,
                task
              });
            }),
            catchError((error: unknown) => of(editTaskFailed({
              workspaceId: action.workspaceId,
              id: action.id,
              mutationId: action.mutationId,
              reason: classifyEditFailure(error)
            })))
          );
        })
      ),
      4
    )
  ));
}
```

**Vì sao kiểm tra pending bên trong `mergeMap`?** Reducer có thể từ chối một request trùng ID nhưng Effect vẫn thấy action. Nếu mỗi action lập tức gọi HTTP, một lần nhấn bị UI từ chối lại có thể được server xử lý. Ở đây, trước khi bắt đầu PATCH, Effect lấy **snapshot state hiện tại** bằng `take(1)` và chỉ gửi request khi `mutationId` còn đúng trong pending.

Lưu ý `mergeMap(...,4)` có thể buffer action khi bốn slot bận. Đọc Store **khi action được lấy ra từ buffer để subscribe**, thay vì chụp pending ngay lúc enqueue, giúp bỏ những request mà scope hoặc pending đã thay đổi trong thời gian chờ. Một PATCH **đã gửi** trước lúc đổi workspace có thể vẫn tiếp tục trên server; response của nó bị reducer scope guard từ chối, nhưng điều đó không tương đương rollback server (xem mục 16).

### 11.2. Đăng ký Store và Effects

```ts
// app.config.ts
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { tasksReducer } from './tasks.reducer';
import { TasksEffects } from './tasks.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore(
      { tasks: tasksReducer },
      {
        runtimeChecks: {
          strictStateImmutability: true,
          strictActionImmutability: true,
          strictStateSerializability: true,
          strictActionSerializability: true
        }
      }
    ),
    provideEffects(TasksEffects)
  ]
};
```

`'tasks'` phải trùng tên feature selector `createFeatureSelector<TasksState>('tasks')`. Nếu ứng dụng đăng ký feature trong lazy route qua `provideState`/`provideEffects`, scope và teardown cần được thiết kế cho vòng đời tương ứng.

### 11.3. Không nhầm cancellation GET với command ghi

`switchMap` của `load$` ngắt subscription GET cũ khi có một `loadTasksRequested` **đã được reducer chấp nhận**. `withLatestFrom` và `filter` ngăn một action load sai workspace tự hủy GET hợp lệ hiện hành. Nếu response cũ từ một nguồn khác vẫn dispatch action, `requestId` reducer guard từ chối. Đây là **latest-only read**.

`edit$` không dùng `switchMap`, vì một edit của task B **không được hủy** edit task A. `mergeMap` cho các entity độc lập chạy song song; một pending per ID ngăn hai edit cùng ID chồng lên nhau trong demo. Nhưng không có toán tử RxJS nào tự chứng minh:

- Server chưa commit khi client ngắt subscription.
- Một PATCH được thực hiện chính xác một lần khi retry.
- Hai tab không cùng sửa một entity.
- Một PATCH cũ không thắng một thao tác từ thiết bị khác.

Cần **If-Match/ETag, revision, idempotency và xử lý conflict** ở backend để có hợp đồng đúng xuyên client/server.

## 12. Chuỗi reconciliation quan trọng cần kiểm thử

Đừng chỉ kiểm tra màn hình cuối “đã hiện chữ mới”. Cần tạo những chuỗi action trong đó GET, optimistic edit và PATCH ACK đến ở thứ tự khó:

| Bước | Sự kiện | Canonical cache | Pending | View |
| --- | --- | --- | --- | --- |
| 0 | Mở workspace A | Trống | Trống | Trống |
| 1 | GET trả `t-7` rev 4, “Đang làm” | Rev 4 | Trống | “Đang làm” |
| 2 | Edit m1 đổi title “Đã làm” | **Rev 4** | m1 | “Đã làm” *(pending)* |
| 3 | GET khác trả rev 3 | **Vẫn rev 4** | **Vẫn m1** | “Đã làm” *(pending)* |
| 4 | GET trả rev 6, “Bản từ server” | **Rev 6** | **Vẫn m1** | “Đã làm” *(pending)* |
| 5a | PATCH m1 lỗi conflict | **Rev 6** | Trống | “Bản từ server”, báo conflict |
| 5b | Hoặc PATCH m1 ACK rev 7 | **Rev 7** | Trống | Giá trị canonical ACK |

Ở bước 4, optimistic overlay tạm thời có thể che một bản server mới hơn. Đây là **chính sách UX của ví dụ**: giữ ý định người dùng cho tới khi biết kết quả PATCH. Nếu dữ liệu như phân quyền, trạng thái khóa hoặc quyền edit bị thay đổi ở rev 6, ứng dụng cần xét lại chính sách (có thể kết thúc optimistic edit sớm/hiển thị conflict), chứ không chỉ merge các field.

### 12.1. Vì sao không rollback bằng snapshot trước khi sửa?

Cách dễ nghĩ ra:

```ts
// Anti-pattern: giữ snapshot cũ rồi ghi đè khi API lỗi.
// const previousTask = state.entities[id];
// optimistic update trực tiếp vào state.entities[id]
// PATCH failed:
// adapter.setOne(previousTask, state); // Có thể ghi lùi revision.
```

Giả sử `previousTask` là rev 4 nhưng GET đã cập nhật cache lên rev 6. Khi failure, `setOne(previousTask)` có thể đưa cache **lùi về rev 4**, mất thay đổi của server. Với **canonical + overlay**, rollback chỉ là **loại pending m1**, còn cache rev 6 không bị động đến.

### 12.2. Khi ACK thấp hơn cache hiện hành

Giả sử PATCH m1 được server ACK rev 5, nhưng trước khi ACK action tới reducer, một sync khác đã đưa canonical lên rev 6. Reducer sẽ:

1. Xác nhận ACK **đúng m1** và revision 5 **lớn hơn baseRevision 4**.
2. Xóa pending m1 vì command đó đã được xác nhận.
3. **Không** ghi đè rev 6 bằng rev 5, vì `getFreshSnapshots` chỉ nhận revision cao hơn.

Điều này tránh giật lùi canonical. Tuy nhiên để diễn giải chính xác **m1 đã tác động ra sao** trong thế giới có edit đồng thời, cần backend contract về revision, event ordering và conflict resolution.

### 12.3. ACK sai mutation hoặc sai workspace

Nếu user đổi workspace từ A sang B, hoặc một mutation cũ m0 gửi success sau khi pending m1 đã được thay bằng m2, reducer **không cho ACK đó xóa pending hiện hành**. Hai kiểm tra `workspaceId` và `mutationId` bảo vệ điều này.

## 13. Unit test reducer: từ optimistic edit đến ACK

Với reducer thuần, dùng trực tiếp action creator và selector projector. Không cần Angular TestBed hoặc server.

### 13.1. Fixtures và helper tạo state

```ts
// tasks.reducer.spec.ts
import {
  editTaskFailed, editTaskRequested, editTaskSucceeded,
  loadTasksRequested, loadTasksSucceeded, workspaceOpened
} from './tasks.actions';
import { TaskDto, TasksState, TaskView } from './tasks.models';
import { initialTasksState } from './tasks.state';
import { tasksReducer } from './tasks.reducer';
import { selectTaskViews } from './tasks.selectors';

const taskV4: TaskDto = {
  id: 't-7',
  workspaceId: 'w-alpha',
  title: 'Đang làm',
  done: false,
  revision: 4
};
const taskV6: TaskDto = {
  ...taskV4, title: 'Bản từ server', revision: 6
};

function loadInitialTask(): TasksState {
  let state = tasksReducer(
    initialTasksState,
    workspaceOpened({ workspaceId: 'w-alpha' })
  );
  state = tasksReducer(state, loadTasksRequested({
    workspaceId: 'w-alpha', requestId: 'r-1'
  }));
  return tasksReducer(state, loadTasksSucceeded({
    workspaceId: 'w-alpha',
    requestId: 'r-1',
    tasks: [taskV4]
  }));
}

function views(state: TasksState): readonly TaskView[] {
  const canonical = state.ids.map(id => state.entities[id]!);
  // Projector nhận hai dependency của selectTaskViews.
  return selectTaskViews.projector(canonical, state);
}
```

Hàm `loadInitialTask` tạo state xuất phát đúng từ action workflow, không tự gán thẳng dữ liệu vào dictionary. `views` gọi projector với **canonical tasks** và state để kiểm tra chính phép ghép overlay, không cần TestBed.

### 13.2. Kiểm thử optimistic edit không làm bẩn cache canonical

```ts
describe('Tasks reconciliation', () => {
  it('editRequested chỉ tạo overlay, không đổi canonical', () => {
    const before = loadInitialTask();
    const oldEntity = before.entities['t-7'];
    const action = editTaskRequested({
      workspaceId: 'w-alpha',
      id: 't-7',
      mutationId: 'm-1',
      patch: { title: 'Đã làm' }
    });
    const actionSnapshot = JSON.stringify(action);

    const after = tasksReducer(before, action);

    expect(after.entities).toBe(before.entities);
    expect(after.entities['t-7']).toBe(oldEntity);
    expect(oldEntity?.title).toBe('Đang làm');
    expect(after.pendingById['t-7']).toEqual({
      mutationId: 'm-1',
      baseRevision: 4,
      patch: { title: 'Đã làm' }
    });
    expect(views(after)[0]).toEqual({
      ...taskV4,
      title: 'Đã làm',
      isPending: true,
      editError: null
    });
    expect(JSON.stringify(action)).toBe(actionSnapshot);
  });

  it('ACK đúng mutation chốt canonical và bỏ pending', () => {
    const optimistic = tasksReducer(
      loadInitialTask(),
      editTaskRequested({
        workspaceId: 'w-alpha', id: 't-7',
        mutationId: 'm-1', patch: { title: 'Đã làm' }
      })
    );

    const acknowledged: TaskDto = {
      ...taskV4, title: 'Đã làm', revision: 5
    };
    const committed = tasksReducer(optimistic, editTaskSucceeded({
      workspaceId: 'w-alpha', id: 't-7',
      mutationId: 'm-1', task: acknowledged
    }));

    expect(committed.entities['t-7']).toEqual(acknowledged);
    expect(committed.pendingById['t-7']).toBeUndefined();
    expect(views(committed)[0]).toEqual({
      ...acknowledged,
      isPending: false,
      editError: null
    });
    expect(optimistic.entities['t-7']?.revision).toBe(4);
  });
});
```

Hai test đầu kiểm tra **vòng đời một mutation**: pending không ghi vào canonical, còn success có ACK mới hơn thì xóa overlay và đưa canonical về bản server xác nhận.

### 13.3. Stale GET không được làm revision lùi

```ts
it('snapshot cũ đến sau không ghi lùi revision', () => {
  const afterInitial = loadInitialTask();
  const afterNewLoad = tasksReducer(afterInitial, loadTasksRequested({
    workspaceId: 'w-alpha', requestId: 'r-2'
  }));
  const afterRev6 = tasksReducer(afterNewLoad, loadTasksSucceeded({
    workspaceId: 'w-alpha', requestId: 'r-2',
    tasks: [taskV6]
  }));
  expect(afterRev6.entities['t-7']?.revision).toBe(6);

  // GET mới theo requestId vẫn có thể chứa snapshot revision cũ.
  const loadingR3 = tasksReducer(afterRev6, loadTasksRequested({
    workspaceId: 'w-alpha', requestId: 'r-3'
  }));
  const afterStaleData = tasksReducer(loadingR3, loadTasksSucceeded({
    workspaceId: 'w-alpha', requestId: 'r-3',
    tasks: [{ ...taskV4, revision: 3 }]
  }));

  expect(afterStaleData.entities['t-7']).toBe(
    afterRev6.entities['t-7']
  );
  expect(afterStaleData.entities['t-7']?.title)
    .toBe('Bản từ server');
  expect(afterStaleData.loadStatus).toBe('success');
});
```

Test này đặc biệt quan trọng: **requestId r-3 mới hơn r-2 nhưng entity revision 3 lại cũ hơn revision 6**. Vì vậy kiểm tra requestId chỉ quyết định **load lifecycle**, còn revision quyết định **canonical data**.

### 13.4. Một batch có nhiều revision của cùng ID

```ts
it('trong một response, giữ revision cao nhất mỗi ID', () => {
  const initial = loadInitialTask();
  const loading = tasksReducer(initial, loadTasksRequested({
    workspaceId: 'w-alpha', requestId: 'r-batch'
  }));

  const after = tasksReducer(loading, loadTasksSucceeded({
    workspaceId: 'w-alpha',
    requestId: 'r-batch',
    tasks: [
      { ...taskV4, title: 'Rev 7', revision: 7 },
      { ...taskV4, title: 'Rev 5', revision: 5 },
      { ...taskV4, title: 'Rev 6', revision: 6 }
    ]
  }));

  expect(after.entities['t-7']?.revision).toBe(7);
  expect(after.entities['t-7']?.title).toBe('Rev 7');
});
```

Không dựa vào thứ tự array JSON để chọn bản cuối của một ID khi response/collation chứa duplicates; nếu backend **không được phép gửi duplicates**, nên báo lỗi dữ liệu ở API adapter thay vì âm thầm cho qua. Ví dụ test minh họa cơ chế chọn max revision.

### 13.5. Failure phải rollback về canonical mới nhất

```ts
it('failure bỏ overlay, không restore snapshot cũ rev 4', () => {
  const confirmed = loadInitialTask();
  const optimistic = tasksReducer(confirmed, editTaskRequested({
    workspaceId: 'w-alpha', id: 't-7',
    mutationId: 'm-1', patch: { title: 'Đã làm' }
  }));

  const loading = tasksReducer(optimistic, loadTasksRequested({
    workspaceId: 'w-alpha', requestId: 'r-2'
  }));
  const withNewerServer = tasksReducer(loading, loadTasksSucceeded({
    workspaceId: 'w-alpha', requestId: 'r-2',
    tasks: [taskV6]
  }));

  expect(withNewerServer.entities['t-7']?.revision).toBe(6);
  expect(views(withNewerServer)[0].title).toBe('Đã làm');
  expect(views(withNewerServer)[0].isPending).toBeTrue();

  const failed = tasksReducer(withNewerServer, editTaskFailed({
    workspaceId: 'w-alpha', id: 't-7',
    mutationId: 'm-1', reason: 'conflict'
  }));

  expect(failed.entities['t-7']?.revision).toBe(6);
  expect(failed.pendingById['t-7']).toBeUndefined();
  expect(failed.errorsById['t-7']).toBe('conflict');
  expect(views(failed)[0]).toEqual({
    ...taskV6,
    isPending: false,
    editError: 'conflict'
  });
});
```

Nếu dùng cách “restore `previousTask`” trong failure reducer, test này có thể lộ lỗi vì canonical quay về rev 4. Trong mô hình overlay, rollback không sửa entity.

### 13.6. ACK lỗi thời không xóa mutation đang chờ

```ts
it('ACK sai mutationId hoặc scope là no-op', () => {
  const optimistic = tasksReducer(
    loadInitialTask(),
    editTaskRequested({
      workspaceId: 'w-alpha', id: 't-7',
      mutationId: 'm-current',
      patch: { done: true }
    })
  );

  const wrongMutation = tasksReducer(optimistic, editTaskSucceeded({
    workspaceId: 'w-alpha', id: 't-7',
    mutationId: 'm-old',
    task: { ...taskV4, done: true, revision: 5 }
  }));
  expect(wrongMutation).toBe(optimistic);

  const wrongScope = tasksReducer(optimistic, editTaskFailed({
    workspaceId: 'w-beta', id: 't-7',
    mutationId: 'm-current', reason: 'conflict'
  }));
  expect(wrongScope).toBe(optimistic);
  expect(optimistic.pendingById['t-7']?.mutationId)
    .toBe('m-current');
});
```

### 13.7. Cùng ID chỉ một pending; khác ID được phép song song

```ts
it('từ chối edit trùng ID khi đang pending', () => {
  const initial = loadInitialTask();
  const first = tasksReducer(initial, editTaskRequested({
    workspaceId: 'w-alpha', id: 't-7',
    mutationId: 'm-1', patch: { done: true }
  }));
  const duplicate = tasksReducer(first, editTaskRequested({
    workspaceId: 'w-alpha', id: 't-7',
    mutationId: 'm-2', patch: { title: 'Lệnh thứ hai' }
  }));

  expect(duplicate).toBe(first);
  expect(duplicate.pendingById['t-7']?.mutationId).toBe('m-1');
  expect(views(duplicate)[0].done).toBeTrue();
});
```

Đây là một **quyết định policy** chứ không phải hạn chế cố hữu của NgRx Entity. Nếu UX muốn giữ thao tác thứ hai, thay no-op bằng **queue theo ID** hoặc **coalesce patch**; cần thiết kế lại cách rebase/rollback và ACK của chuỗi mutation, không chỉ sửa điều kiện `pendingById[id]` trong reducer.

### 13.8. Scope mới không nhận ACK workspace cũ

```ts
it('đổi workspace reset cache và từ chối ACK cũ', () => {
  const optimistic = tasksReducer(
    loadInitialTask(),
    editTaskRequested({
      workspaceId: 'w-alpha', id: 't-7',
      mutationId: 'm-1', patch: { done: true }
    })
  );

  const changed = tasksReducer(optimistic, workspaceOpened({
    workspaceId: 'w-beta'
  }));

  expect(changed.workspaceId).toBe('w-beta');
  expect(changed.ids).toEqual([]);
  expect(changed.pendingById).toEqual({});

  const lateAck = tasksReducer(changed, editTaskSucceeded({
    workspaceId: 'w-alpha', id: 't-7',
    mutationId: 'm-1',
    task: { ...taskV4, done: true, revision: 5 }
  }));

  expect(lateAck).toBe(changed);
});
```

**Giới hạn:** Test chứng minh Store của workspace B không bị ghi bởi ACK A. Nó **không** chứng minh PATCH A đã bị hủy, cũng không chứng minh không có side effect trên backend workspace A. Đó là vấn đề owner của command và hợp đồng HTTP.

## 14. Integration test Store + Effects + HttpTestingController

Test reducer không chứng minh Effect tạo HTTP khi nào, có hủy GET cũ hay bỏ edit bị từ chối. Với `TestBed`, ta có thể dùng NgRx Store thật, Effect thật và backend HTTP giả để kiểm chứng **ràng buộc qua nhiều tầng**.

### 14.1. Setup chung

```ts
// tasks.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { provideStore, Store } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import {
  editTaskRequested, loadTasksRequested,
  loadTasksSucceeded, workspaceOpened
} from './tasks.actions';
import { TasksEffects } from './tasks.effects';
import { tasksReducer } from './tasks.reducer';
import {
  selectTaskViews, selectTasksState
} from './tasks.selectors';
import { TaskDto } from './tasks.models';

describe('TasksEffects: API/cache/optimistic reconciliation', () => {
  let store: Store;
  let http: HttpTestingController;

  const serverTask: TaskDto = {
    id: 't-7',
    workspaceId: 'w-alpha',
    title: 'Đang làm',
    done: false,
    revision: 4
  };

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore({ tasks: tasksReducer }),
        provideEffects(TasksEffects),
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
    store = TestBed.inject(Store);
    http = TestBed.inject(HttpTestingController);
    store.dispatch(workspaceOpened({ workspaceId: 'w-alpha' }));
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  function seedCache(): void {
    // Đi qua Effect/HttpTestingController để khởi tạo cache
    // theo đúng đường request → response → reducer production.
    store.dispatch(loadTasksRequested({
      workspaceId: 'w-alpha',
      requestId: 'seed-r1'
    }));
    http.expectOne('/api/workspaces/w-alpha/tasks')
      .flush([serverTask]);
  }

  it('GET mới hủy GET cũ và chấp nhận response mới', () => {
    store.dispatch(loadTasksRequested({
      workspaceId: 'w-alpha',
      requestId: 'r1'
    }));
    const oldGet = http.expectOne(
      '/api/workspaces/w-alpha/tasks'
    );

    store.dispatch(loadTasksRequested({
      workspaceId: 'w-alpha',
      requestId: 'r2'
    }));

    expect(oldGet.cancelled).toBeTrue();
    http.expectOne('/api/workspaces/w-alpha/tasks')
      .flush([{ ...serverTask, revision: 6 }]);

    const state = store.selectSignal(selectTasksState)();
    expect(state.activeLoadId).toBeNull();
    expect(state.entities['t-7']?.revision).toBe(6);
  });

  it('edit hợp lệ tạo PATCH; ACK đối chiếu pending', () => {
    seedCache();

    store.dispatch(editTaskRequested({
      workspaceId: 'w-alpha',
      id: 't-7',
      mutationId: 'm1',
      patch: { title: 'Đã làm' }
    }));

    const optimisticView = store.selectSignal(selectTaskViews)()[0];
    expect(optimisticView.title).toBe('Đã làm');
    expect(optimisticView.isPending).toBeTrue();

    const request = http.expectOne(req =>
      req.method === 'PATCH' &&
      req.url === '/api/workspaces/w-alpha/tasks/t-7'
    );
    expect(request.request.headers.get('If-Match')).toBe('4');
    expect(request.request.body).toEqual({ title: 'Đã làm' });

    request.flush({
      ...serverTask,
      title: 'Đã làm',
      revision: 5
    });

    const current = store.selectSignal(selectTasksState)();
    expect(current.entities['t-7']?.revision).toBe(5);
    expect(current.pendingById['t-7']).toBeUndefined();
    expect(store.selectSignal(selectTaskViews)()[0].isPending)
      .toBeFalse();
  });

  it('edit trùng cùng ID bị reducer no-op và KHÔNG gửi PATCH B', () => {
    seedCache();

    store.dispatch(editTaskRequested({
      workspaceId: 'w-alpha', id: 't-7',
      mutationId: 'm1', patch: { done: true }
    }));
    const firstPatch = http.expectOne(
      '/api/workspaces/w-alpha/tasks/t-7'
    );

    store.dispatch(editTaskRequested({
      workspaceId: 'w-alpha', id: 't-7',
      mutationId: 'm2', patch: { title: 'Lần thứ hai' }
    }));

    http.expectNone(req =>
      req.method === 'PATCH' &&
      req.url === '/api/workspaces/w-alpha/tasks/t-7'
    );
    expect(
      store.selectSignal(selectTasksState)()
        .pendingById['t-7']?.mutationId
    ).toBe('m1');

    firstPatch.flush({
      ...serverTask, done: true, revision: 5
    });
    expect(
      store.selectSignal(selectTasksState)()
        .pendingById['t-7']
    ).toBeUndefined();
  });

  it('server conflict 412 bỏ optimistic overlay và ghi error', () => {
    seedCache();

    store.dispatch(editTaskRequested({
      workspaceId: 'w-alpha', id: 't-7',
      mutationId: 'm1', patch: { title: 'Đã làm' }
    }));

    http.expectOne('/api/workspaces/w-alpha/tasks/t-7')
      .flush('Revision conflict', {
        status: 412,
        statusText: 'Precondition Failed'
      });

    const state = store.selectSignal(selectTasksState)();
    expect(state.entities['t-7']?.title).toBe('Đang làm');
    expect(state.pendingById['t-7']).toBeUndefined();
    expect(state.errorsById['t-7']).toBe('conflict');
    expect(store.selectSignal(selectTaskViews)()[0].title)
      .toBe('Đang làm');
  });
});
```

Trong `seedCache`, action `loadTasksRequested` tạo GET thật do Effect xử lý, và `HttpTestingController.flush` kích hoạt `loadTasksSucceeded` qua pipeline. Vì vậy các test Edit bắt đầu với **cache đã được server “trả về”** theo cùng đường production, không tự giả một Store khác.

**Tránh hiểu sai kết quả test:**

- `oldGet.cancelled===true` chỉ xác nhận **consumer client unsubscribe**, không chứng minh server dừng xử lý.
- `expectNone` kiểm tra không có **request chưa match mới** sau lần PATCH đầu; nó không thay thế kiểm thử backend chặn duplicate writes.
- `status=412` là **xung đột revision** theo hợp đồng API giả định. Tầng UI cần hiển thị conflict, làm mới task và quyết định giữ draft hay yêu cầu người dùng chỉnh lại.

### 14.2. Test HTTP không nên dựa vào thứ tự completion thuận lợi

Với hai edit **khác entity**, `mergeMap` cho phép GET/PATCH hoàn tất đảo thứ tự. Test nên giữ hai `TestRequest` đang chờ rồi flush request B trước A. Assertions phải gắn kết quả vào đúng `id` và `mutationId`. Nếu state chỉ có một field `currentEditedTask` để chứa ACK mà không gắn entity, response B trước A có thể làm UI ghi nhầm.

Một test bổ sung có thể dispatch `workspaceOpened(w-beta)` trong khi PATCH A đã bắt đầu, sau đó flush ACK A. Cần assert Store của B không thay; đồng thời phải ghi rõ **backend A có thể đã commit** — việc reducer bỏ action vì scope khác không phải một transaction rollback.

## 15. Một Angular component đọc optimistic view bằng Signals

Với NgRx Store làm owner của canonical cache và pending state, component nên dùng `store.selectSignal` để đọc selector, không tạo một writable `displayTasks` độc lập rồi dùng effect để đồng bộ.

```ts
// tasks-board.component.ts
import {
  Component, Input, OnChanges, SimpleChanges, inject
} from '@angular/core';
import { Store } from '@ngrx/store';
import {
  editTaskRequested, loadTasksRequested, workspaceOpened
} from './tasks.actions';
import { TaskView } from './tasks.models';
import {
  selectLoadStatus, selectPendingCount, selectTaskViews
} from './tasks.selectors';

@Component({
  selector: 'app-tasks-board',
  standalone: true,
  template: `
    <h2>Công việc: {{ workspaceId }}</h2>
    <button type="button" (click)="reload()">Tải lại</button>
    <p>Đang lưu: {{ pendingCount() }}</p>

    @if (loadStatus() === 'loading') {
      <p role="status">Đang tải danh sách...</p>
    }
    @if (loadStatus() === 'error') {
      <p role="alert">
        Không tải được bản mới; có thể đang hiển thị cache cũ.
      </p>
    }

    @for (task of tasks(); track task.id) {
      <article>
        <strong>{{ task.title }}</strong>
        <span>— revision {{ task.revision }}</span>
        @if (task.isPending) {
          <span role="status">Chưa được xác nhận</span>
        }
        @if (task.editError) {
          <span role="alert">
            Lưu thất bại: {{ task.editError }}
          </span>
        }
        <button
          type="button"
          [disabled]="task.isPending"
          (click)="rename(task)"
        >
          Đổi tiêu đề
        </button>
      </article>
    } @empty {
      <p>Chưa có task trong cache hiện tại.</p>
    }
  `
})
export class TasksBoardComponent implements OnChanges {
  @Input({ required: true }) workspaceId = '';

  private readonly store = inject(Store);
  private sequence = 0;

  readonly tasks = this.store.selectSignal(selectTaskViews);
  readonly loadStatus = this.store.selectSignal(selectLoadStatus);
  readonly pendingCount = this.store.selectSignal(selectPendingCount);

  ngOnChanges(changes: SimpleChanges): void {
    if (changes['workspaceId'] && this.workspaceId) {
      this.store.dispatch(workspaceOpened({
        workspaceId: this.workspaceId
      }));
      this.reload();
    }
  }

  reload(): void {
    if (!this.workspaceId) return;
    this.store.dispatch(loadTasksRequested({
      workspaceId: this.workspaceId,
      requestId: this.makeId('load')
    }));
  }

  rename(task: TaskView): void {
    if (task.isPending) return;
    this.store.dispatch(editTaskRequested({
      workspaceId: this.workspaceId,
      id: task.id,
      mutationId: this.makeId('edit'),
      patch: { title: task.title + ' (đã sửa)' }
    }));
  }

  private makeId(prefix: string): string {
    this.sequence += 1;
    return prefix + '-' + this.sequence;
  }
}
```

Đây là một **component demo**: nút “Đổi tiêu đề” thêm hậu tố để thấy optimistic update ngay. Ứng dụng thật nên dùng form nhập nội dung và **command ID có phạm vi đủ duy nhất**. Counter local `edit-1` có thể trùng giữa nhiều component instances khi dùng một Store chung; dùng một ID factory ở facade owner hoặc UUID theo môi trường/hợp đồng thích hợp.

Nút được disable trong lúc pending để giảm duplicate actions, nhưng **UI disable không phải quy tắc domain**: reducer/Effect vẫn phải từ chối lệnh trùng; backend vẫn phải kiểm tra revision/permission. Khi muốn người dùng tiếp tục chỉnh sửa trong lúc lưu, hãy chuyển sang **draft riêng + queue/operation log** thay vì mở khóa hai PATCH cùng ID mà không đổi chính sách.

### 15.1. Store, Signals và RxJS có vai trò khác nhau

```text
Component Form/Signal
    │ draft người dùng đang nhập
    ▼
editTaskRequested
    │
    ├─ reducer → pending overlay
    │             └─ selectTaskViews → store.selectSignal → UI
    │
    └─ Effect/RxJS → PATCH + If-Match
                      ├─ success → canonical cache update + clear pending
                      └─ failure → clear pending + error
```

Một Signal local cho **form draft trước khi bấm lưu** là hợp lệ; nó mang ý nghĩa khác với optimistic patch đang chờ ACK. Không nên tạo thêm một Signal writable bản sao toàn bộ `entities` từ Store rồi tự đồng bộ hai chiều bằng `effect`.

## 16. Conflict `409/412`: không phải cứ “retry” là xong

Giả sử hai người cùng chỉnh một task:

```text
Server: task t-7 revision 4, title="Đang làm"

Client A: optimistic title="A sửa", If-Match=4
Client B: gửi PATCH trước, server commit → revision 5

Client A: PATCH với If-Match=4
          → 412 Precondition Failed
```

Trong tình huống này, **server đúng khi từ chối A**, vì A đang sửa dựa trên phiên bản đã cũ. Reducer của bài sẽ:

1. Nhận `editTaskFailed({reason:'conflict',mutationId:'m1'})`.
2. Kiểm tra đúng m1, xóa overlay optimistic m1.
3. Giữ cache canonical hiện có; nếu chưa biết revision 5, UI có thể đang xem revision 4.
4. Hiển thị conflict để người dùng biết bản sửa chưa được chấp nhận.

### 16.1. Quy trình xử lý sau conflict

Một workflow hợp lý:

```text
PATCH failed (412)
        │
        ▼
  Lưu lại user draft nếu UX cần
        │
        ▼
 GET detail mới nhất (revision 5)
        │
        ▼
 So sánh base revision 4
 với server revision 5
        │
        ├─ User bỏ thay đổi → dùng bản server
        │
        ├─ User sửa lại trên rev 5 → PATCH If-Match=5
        │
        └─ Domain hỗ trợ merge an toàn → rebase có kiểm soát
```

**Không** tự gửi lại cùng PATCH với header If-Match bị xóa để “ép lưu”. Nếu backend cho phép last-write-wins, thao tác đó có thể mất thay đổi của người khác. Với dữ liệu quan trọng, cần quy tắc merge ở domain layer, xét **field nào xung đột**, hiển thị so sánh và chỉ retry sau khi có base revision mới.

### 16.2. Giữ draft khác với giữ optimistic overlay

Demo xóa optimistic overlay khi PATCH failure; vì vậy nếu người dùng cần sửa lại cùng nội dung, **form draft nên được giữ ở owner của editor** thay vì chỉ phụ thuộc `pendingById[id].patch`. Có thể duy trì:

```text
Server canonical rev 5 (Store)
Local form draft "A sửa" (FormGroup)
Optimistic pending: none sau conflict
Conflict state: người dùng cần review và resubmit
```

Với quy trình này, UI biết rõ đâu là **dữ liệu server đã xác nhận** và đâu là **ý định người dùng chưa commit**, không đánh đồng cả hai như một `TaskDto` duy nhất.

### 16.3. Network timeout khác conflict

Lỗi mạng không rõ server đã commit hay chưa. Nếu PATCH được server nhận và commit rev 5 nhưng ACK mất, client có thể rollback overlay về cache rev 4. Đây chỉ là **trạng thái client tạm thời**, không phải khẳng định backend vẫn ở rev 4.

Nếu command có tác động quan trọng:

- Dùng **idempotency key** theo mutation ID nếu backend hỗ trợ, và giữ key ổn định cho cùng logical operation.
- Có API tra cứu trạng thái command hoặc GET lại entity để đối chiếu.
- Không tự tạo mutation mới vô hạn trong `retry`.
- Sau khi xác minh server đã commit, cập nhật cache bằng snapshot canonical mới.

**Policy trong bài:** `reason:'network'` được lưu để UI hiển thị trạng thái chưa rõ và cho phép refresh/reconcile; không diễn giải nó là “chắc chắn server chưa sửa”.

## 17. Optimistic CREATE: từ ID tạm sang ID thật

Đối với edit, entity đã có ID server. Với CREATE, server có thể cấp ID sau khi nhận POST:

```text
CreateRequested(clientTempId="tmp-m1")
    │
    ▼
Optimistic row: tmp-m1, title="Task mới", isPending=true
    │
    ▼
POST /tasks → 201 Created, server task id="t-93", revision=1
    │
    ▼
Reconcile:
  xóa optimistic row tmp-m1
  thêm confirmed entity t-93
  thay tất cả references tmp-m1 → t-93
  clear pending mutation m1
```

### 17.1. Những nơi phải remap trong cùng transition

- Danh sách IDs đang render.
- `selectedTaskId` nếu đang chọn ID tạm.
- Parent/child references dùng ID tạm, nếu hợp đồng cho phép.
- Pending UI operations phụ thuộc entity mới (nếu được xếp hàng).
- Navigation URL hoặc route param nếu đang chứa temp ID.

**Nếu chỉ upsert task thật `t-93` mà không xóa row `tmp-m1`, UI sẽ có hai dòng**. Nếu xóa temp nhưng quên sửa `selectedTaskId`, selection trở nên mồ côi.

### 17.2. Pseudocode chuyển ID có kiểm tra

Ví dụ độc lập sau minh họa thao tác immutable trong một state đơn giản; nó **không phải** reducer `TasksState` ở mục 8 (vì demo chính chỉ hỗ trợ edit entity đã tồn tại).

```ts
interface NewTask {
  readonly id: string;
  readonly title: string;
}

interface SimpleListState {
  readonly ids: readonly string[];
  readonly entities: Readonly<Record<string, NewTask>>;
  readonly selectedId: string | null;
}

function replaceTemporaryId(
  state: SimpleListState,
  tempId: string,
  confirmed: NewTask
): SimpleListState {
  if (!Object.prototype.hasOwnProperty.call(state.entities, tempId)) {
    return state;
  }
  if (
    confirmed.id !== tempId &&
    Object.prototype.hasOwnProperty.call(
      state.entities, confirmed.id
    )
  ) {
    throw new Error('Server ID đã tồn tại; cần reconcile conflict');
  }

  const entities: Record<string, NewTask> = {
    ...state.entities
  };
  delete entities[tempId];
  entities[confirmed.id] = { ...confirmed };

  return {
    ...state,
    ids: state.ids.map(id =>
      id === tempId ? confirmed.id : id
    ),
    entities,
    selectedId: state.selectedId === tempId
      ? confirmed.id
      : state.selectedId
  };
}
```

Trong tính năng thật, cần kiểm tra `mutationId` của CREATE ACK trước khi remap, đồng thời bảo vệ trạng thái scope và xử lý trường hợp server trả một ID trùng dữ liệu đã có. Khi CREATE thất bại, xóa optimistic temp entity hoặc giữ draft retry theo UX, không cho reducer giả vờ đã có ID server.

### 17.3. Temp ID không nên được gửi nhầm vào API khác

Nếu người dùng nhấn Edit/Delete một row còn temp ID và component ngay lập tức gửi `PATCH /tasks/tmp-m1`, server sẽ không biết entity đó. Có thể:

- Disable các command phụ thuộc cho tới CREATE ACK.
- Queue command theo temp ID rồi **remap** khi server trả ID thật.
- Gộp dữ liệu edit vào payload CREATE khi chưa gửi request.

Đây là vấn đề **phụ thuộc giữa các command**; một `mergeMap` vô điều kiện không bảo đảm CREATE hoàn thành trước PATCH.

## 18. Optimistic DELETE, tombstone và nguy cơ “hồi sinh” entity

DELETE khó hơn UPDATE vì sau khi xóa entity khỏi cache, ta **mất revision của entity đó** nếu không giữ metadata:

```text
t0  Cache t-7 revision 4
t1  DELETE t-7 được server xác nhận revision 5
t2  Reducer xóa t-7 khỏi entities
t3  GET cũ trả t-7 revision 4
t4  upsertMany(...) thêm lại t-7       ← HỒI SINH DỮ LIỆU CŨ
```

### 18.1. Tombstone bảo vệ việc xóa đã xác nhận

Một mô hình mở rộng thêm:

```ts
interface DeleteMetadata {
  readonly tombstonesById: Readonly<Record<string, number>>;
}

// Sau server DELETE ACK t-7 ở revision 5:
// tombstonesById['t-7'] = 5
//
// Khi nhận snapshot t-7 rev 4:
// 4 <= tombstonesById['t-7'] → bỏ.
//
// Khi API cho phép restore t-7 ở rev 6:
// 6 > tombstone rev 5 → có thể chấp nhận theo domain policy.
```

Tombstone phải thuộc **cùng revision domain** với entity (ví dụ version tăng cho cả delete/restore). Nếu server chỉ trả HTTP 204 không có delete revision và cache không có cơ chế event ordering, client không thể tự tạo ra version authoritative bằng cách tăng số locally. Cần API trả version/ETag hoặc một full-snapshot protocol có coverage và thế hệ snapshot rõ.

### 18.2. Optimistic delete trước ACK

Trước khi server xác nhận, có thể giữ:

```text
pendingDeletes["t-7"] = { mutationId:"m-del-1", baseRevision:4 }
selector hide task t-7 while pending
entities vẫn giữ confirmed t-7 rev4
```

- DELETE success: xóa canonical entity, ghi tombstone/revision, clear pending delete.
- DELETE failure: clear pending delete, selector lại hiện entity canonical mới nhất.
- GET giữa chừng: có thể cập nhật canonical theo revision nhưng selector vẫn ẩn khi pending delete còn hiệu lực.

**Không thể áp dụng trực tiếp reducer edit chính cho DELETE**: phải bổ sung pending loại operation, tombstones và rule liên quan selection. Lợi ích của cách overlay vẫn giống nhau: rollback chủ yếu **bỏ pending**, không phải khôi phục object cũ bằng cách ghi đè canonical.

## 19. Pagination, filter và query cache key

NgRx Entity thường lưu entity **theo ID**, còn kết quả tìm kiếm/phân trang có thêm một quan hệ độc lập: **danh sách ID thuộc query nào và theo thứ tự nào**.

```text
entities:
  "t-7"  → task revision 6
  "t-8"  → task revision 2
  "t-93" → task revision 1

pagesByKey:
  "w-alpha|done=false|page=1|sort=title":
       { ids: ["t-7", "t-93"], total: 24, loadedAt: ... }
  "w-alpha|done=true|page=1|sort=title":
       { ids: ["t-8"], total: 8, loadedAt: ... }
```

Nếu response chỉ là **trang 1**, việc gọi `adapter.setAll(page1.items)` sẽ xóa entity của trang 2 hoặc query khác. Thay vào đó:

1. Upsert bản ghi theo ID/revision vào entity cache.
2. Cập nhật `pageIdsByKey[queryKey]` bằng **danh sách ID đúng thứ tự server trả**.
3. Khi render trang đó, selector lấy IDs tương ứng và map sang entities/optimistic view.
4. Quyết định cache TTL/invalidation sau mutation cho **từng query key**.

### 19.1. Query key phải chứa mọi chiều làm thay đổi response

Ví dụ:

```ts
interface TaskQuery {
  readonly workspaceId: string;
  readonly done: boolean | null;
  readonly page: number;
  readonly sort: 'title' | 'updated';
}

function taskQueryKey(query: TaskQuery): string {
  // JSON array giữ thứ tự trường cố định, tránh key va chạm.
  return JSON.stringify([
    query.workspaceId,
    query.done,
    query.page,
    query.sort
  ]);
}
```

Nếu backend trả dữ liệu theo tenant/user role, locale, currency hoặc filter khác, query key phải phản ánh scope ảnh hưởng response. Đặc biệt **không dùng chung cache giữa các phiên người dùng** khi quyền khác nhau.

### 19.2. Sort thay đổi sau optimistic edit

Nếu list được **server sort theo title**, optimistic đổi title có thể làm task đổi vị trí theo thứ tự sắp xếp. Chỉ đổi entity content trong cache mà không cập nhật `pageIdsByKey` sẽ giữ vị trí cũ.

Có hai policy:

- **Optimistic local reorder:** tính lại thứ tự client cho tập đã tải, đánh dấu pending; không khẳng định đó là thứ tự của toàn bộ danh sách server khi có pagination.
- **Giữ vị trí cho tới ACK, rồi invalidate/refetch page:** tránh việc client sort từng trang khiến thứ tự toàn cục sai.

Chọn policy theo UX và API. Không dùng một selector `items.sort(...)` trực tiếp trên array state vì `sort` mutate nguồn; nếu sort client, tạo mảng mới trước.

### 19.3. Cache refetch và `shareReplay`

Một repository có thể chia sẻ GET bằng `shareReplay({bufferSize:1,refCount:true})`, nhưng nó **không tự có TTL**. Nếu giữ một Observable đã complete trong cache theo key, subscriber mới có thể tiếp tục nhận dữ liệu cũ cho tới khi chủ động invalidate.

Sau PATCH ACK, cần xác định:

- Detail cache của task nào phải invalidated?
- Những list/filter/sort query nào có thể thay đổi membership hoặc thứ tự?
- View hiện đang mở có cần refetch ngay không?
- Có revision/ETag giúp revalidate thay vì tải toàn bộ không?

Đây là **chính sách dữ liệu** nằm trên hoặc cạnh entity reducer. `switchMap` không tự làm mới một cache đã bị giữ; `upsertMany` không tự giải quyết danh sách phân trang.

## 20. Khi nào chọn optimistic, pessimistic hoặc invalidate-and-refetch?

Không phải thao tác nào cũng nên cập nhật lạc quan. Cân nhắc **mức độ rủi ro nếu server từ chối**, tần suất xung đột, chi phí rollback và yêu cầu cảm giác phản hồi nhanh.

| Chiến lược | Luồng | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| **Pessimistic update** | Gửi PATCH → ACK → cập nhật view | Dễ giữ UI khớp server; ít rollback | UI có thể chậm; cần loading state. |
| **Optimistic overlay** | Ghi pending → selector ghép view → ACK/rollback | UI phản hồi nhanh, canonical cache sạch | Cần mutation ID, xử lý failure/conflict và các thao tác tiếp theo. |
| **Optimistic mutate + undo log** | Ghi trực tiếp canonical → lưu inverse/snapshot → undo khi lỗi | Có thể tương thích kiến trúc hiện hữu | Rollback dễ ghi đè thay đổi mới, cần rebase/versioning phức tạp. |
| **Invalidate-and-refetch** | Gửi mutation → ACK → đánh dấu cache stale, GET mới | Dựa vào response server để xác nhận | Thêm round-trip; vẫn cần bảo vệ stale request và cache key. |
| **Event/operation log** | Lưu các operation, tính view từ base + pending ops | Hỗ trợ nhiều pending và offline tốt hơn | Khó nhất: ordering, rebase, conflict, dedup/ACK, persistence. |

### 20.1. Một nguyên tắc lựa chọn thực dụng

- Với toggle yêu thích hoặc đổi tên ít xung đột: optimistic overlay thường hợp lý.
- Với thanh toán, chuyển tiền, thao tác cần phân quyền chặt hoặc khó rollback: ưu tiên thông báo pending rõ và chờ **server ACK** trước khi khẳng định thành công.
- Với chỉnh sửa nhiều người trên cùng tài liệu: revision/ETag, merge/conflict UX có thể quan trọng hơn cảm giác update tức thì.
- Với dữ liệu chỉ đọc hoặc tổng hợp từ nhiều hệ thống: invalidate/refetch và TTL thường dễ kiểm soát hơn optimistic data tự tạo.

**Nguyên tắc:** Hãy chọn **chiến lược nhất quán**, rồi chọn toán tử RxJS/NgRx phục vụ nó. Không bắt đầu bằng “dùng `switchMap` hay `mergeMap`?” khi chưa biết một command có được phép hủy hoặc bỏ hay không.

## 21. Ownership, lifecycle và bảo mật

### 21.1. Scope của Store khác scope của HTTP request

Một Effect đăng ký ở root có thể sống lâu hơn component đang xem workspace. Khi người dùng chuyển sang workspace khác:

- Reducer ví dụ **reset state** và từ chối response cũ vì `workspaceId` không khớp.
- GET cũ có thể bị `switchMap` hủy khi GET mới bắt đầu.
- PATCH cũ **không nhất thiết bị hủy**: vì mutation đã được gửi, server có thể tiếp tục xử lý. Điều này có thể đúng nếu nghiệp vụ yêu cầu save tiếp tục khi rời view.

Nếu logout hoặc đổi tài khoản, phải xác định:

1. Những consumer nào cần unsubscribe ngay?
2. Những command nào vẫn phải được xử lý tới ACK?
3. Token/auth context của request đã gửi có còn hợp lệ không?
4. Store/cache/query pages có được reset theo user/tenant không? Trong demo, dispatch `tasksSessionReset()` khi logout; lần `workspaceOpened` tiếp theo khởi tạo dữ liệu sạch ngay cả khi ID workspace trùng phiên trước.
5. Có thể nhận event/ACK cũ sau khi scope mới mở không, và reducer có guard không?

Đừng dùng cách “bỏ response cũ ở reducer” làm giải pháp duy nhất cho rủi ro **đang gửi lệnh ghi dưới danh tính phiên cũ**. Các command quan trọng cần service owner và chính sách bảo mật/teardown phù hợp.

### 21.2. Cache theo ID không phải phân quyền

Ngay cả khi Store chia theo workspace, backend vẫn phải kiểm tra quyền trên **mỗi GET/PATCH/DELETE**. Không tin client chỉ vì action có `workspaceId='w-alpha'`. HTTP responses chứa dữ liệu cá nhân cũng không nên được log/đưa vào DevTools hoặc persist tùy tiện chỉ vì chúng là plain serializable DTO.

### 21.3. Không dùng giá trị server bị chốt cũ cho nghiệp vụ nhạy cảm

Giả sử một ứng dụng bán hàng dùng optimistic state cho `priceVnd` hoặc `stockQuantity`. Các con số hiển thị ở client có thể được cache/optimistic, nhưng **checkout và tồn kho phải do backend xác nhận**. Việc UI hiển thị “còn hàng” không bảo đảm command đặt hàng đã được nhận.

### 21.4. Nếu cần offline edit

Một pending overlay nằm trong RAM **không phải durable command queue**. Reload trang có thể mất PATCH chưa ACK. Hệ thống offline-first cần thêm:

- Operation log có định danh và timestamp hợp lệ.
- Storage phù hợp, schema version và chính sách bảo vệ dữ liệu.
- Retry với cùng logical operation ID/idempotency key.
- Rebase với revision mới và xử lý conflict.
- Cơ chế xóa log sau ACK được xác nhận.

Đó là một kiến trúc khác rộng hơn demo một pending edit mỗi entity; không thể đạt offline reliability chỉ bằng `shareReplay` hoặc `localStorage.setItem(JSON.stringify(store))`.

## 22. Các triệu chứng và nguyên nhân thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Sau PATCH, tiêu đề mới hiện rồi nhảy về cũ. | GET stale overwrite canonical/optimistic cùng một field. | Tách cache và overlay; guard revision; selector ghép. |
| Failure rollback làm mất update người khác. | Restore snapshot trước edit vào cache. | Xóa overlay, giữ canonical mới nhất. |
| ACK mutation cũ xóa pending mới. | Reducer chỉ so ID, không so mutationId. | So `workspaceId + id + mutationId`. |
| GET request mới có dữ liệu revision cũ vẫn được áp dụng. | Nhầm requestId mới với version entity mới. | Kiểm tra cả active requestId lẫn entity revision. |
| Chuyển workspace vẫn thấy task của workspace trước. | Cache không reset/partition theo scope. | Reset theo workspace hoặc keyed store, reducer guard. |
| Reducer no-op nhưng API vẫn nhận PATCH. | Effect gửi HTTP cho mọi editRequested. | Kiểm tra accepted pending/mutationId trong Effect. |
| Hai lần nhấn Save cùng ID tạo hai PATCH. | Không có pending policy hoặc không dedupe. | Một pending/ID hoặc queue theo entity có ACK. |
| Conflict 412 nhưng UI báo thành công. | Không xử lý If-Match/revision; success chỉ dựa vào việc dispatch. | Failure action, refresh, merge/retry có điều kiện. |
| Timeout báo “chưa lưu” dù server đã commit. | Đồng nhất network error với rollback server. | Trạng thái chưa rõ, GET/reconcile hoặc idempotency key. |
| Sau CREATE có cả ID tạm và ID thật. | Upsert server ID nhưng quên remove/remap temp ID. | Reconcile atomically, update selection/references. |
| DELETE xong entity xuất hiện lại. | GET cũ upsert entity đã delete. | Tombstone/delete revision hoặc snapshot generation. |
| GET trang 1 làm mất trang 2. | Dùng `setAll` cho partial page response. | Entity upsert + `pageIdsByKey`. |
| Filter đúng nhưng thứ tự không đúng sau edit title. | Optimistic đổi entity mà không reconcile query membership/sort. | Invalidate/refetch hoặc local reorder có giới hạn. |
| Cache giữ giá trị cũ sau PATCH thành công. | Không invalidate repository cache/`shareReplay`. | Invalidate key và kích hoạt watcher refetch. |
| Một entity xuất hiện nhiều lần trong batch. | Dedupe sai, dùng phần tử cuối bất kể revision. | Chọn max revision/kiểm tra lỗi hợp đồng server. |
| Selector hiện revision 4 nhưng title đã sửa. | Selector đang overlay pending, chưa có ACK. | Hiển thị `isPending` rõ; revision đó là canonical. |
| GET cũ bị unsubscribe nhưng server vẫn log request. | Hiểu `switchMap` là rollback server. | Phân biệt client cancellation và server execution. |
| Data từ hai tài khoản trộn nhau. | Cache key không có scope hoặc owner chưa teardown. | Reset/partition theo auth scope, backend authorization. |
| Test pass trong mạng nhanh nhưng race fail. | Chỉ test happy path cuối cùng. | Trace có GET/PATCH đảo thứ tự, ACK sai ID và conflict. |
| State có object `Date`/`HttpErrorResponse` khó serialize. | Dispatch runtime object vào action. | Chuẩn hóa DTO/viết lỗi thành reason code plain. |

## 23. Bài tập thực hành

### Bài 1 — Chỉ ra ba lớp dữ liệu

Server có task `t-7` revision 4, title “Đang làm”. Client vừa nhận GET và người dùng sửa title thành “Đã làm” nhưng PATCH chưa trả ACK. Hãy vẽ **canonical entity**, **pending overlay** và **derived view**. Revision trên view nên được hiểu thế nào?

### Bài 2 — Vì sao request mới không đồng nghĩa entity mới?

Client cache `t-7` revision 8. GET r2 mới được tạo nhưng server/cache trung gian trả revision 6. Có nên áp dụng response vì r2 là request mới nhất? Nêu vai trò riêng của `requestId` và `revision`.

### Bài 3 — Chọn snapshot từ một batch

Cache có `t-7` revision 4. Một response chứa ba record cùng ID với revision `7, 5, 6` theo thứ tự đó. `getFreshSnapshots` sẽ giữ revision nào? Vì sao lấy “phần tử cuối” là sai?

### Bài 4 — Optimistic edit và GET tới giữa chừng

Ban đầu cache title A revision 3. Người dùng sửa title thành B, pending m1. GET khác trả title C revision 4 trong khi PATCH chưa xong. Hãy mô tả cache, pending và view sau GET. Nếu m1 thất bại, view thành gì?

### Bài 5 — ACK thấp hơn cache đang có

Một PATCH m1 dựa trên revision 4, server ACK revision 5. Nhưng trước lúc ACK action vào reducer, cache đã được đồng bộ lên revision 6. Reducer nên xử lý pending m1 và cache thế nào?

### Bài 6 — ACK sai mutation

Task t-7 đang có pending m2. Một action `editTaskSucceeded(m1)` đến muộn, mang revision 5. Có được xóa pending m2 không? Tại sao cần `mutationId` ngoài `id`?

### Bài 7 — Hai action edit cùng ID

Reducer chọn chính sách **một pending mutation/ID**. Khi m1 còn chờ, user dispatch m2 cho cùng ID. Hãy mô tả hành vi reducer và điều kiện Effect cần kiểm tra để không lỡ tạo HTTP m2.

### Bài 8 — API conflict 412

Client A dựa trên revision 4 sửa title X. Client B đã commit title Y revision 5; server từ chối A với HTTP 412. Hãy mô tả chuyển trạng thái trong Store, cách giữ draft và quy trình retry an toàn.

### Bài 9 — Network timeout chưa rõ commit

PATCH m1 timeout, nhưng server đã nhận request trước khi mất ACK. Vì sao không thể kết luận “chưa lưu”? Bạn sẽ dùng commandId, idempotency và GET/reconcile thế nào?

### Bài 10 — Test rollback không ghi lùi revision

Viết test reducer với chuỗi: GET rev4 → edit m1 title B → GET rev6 title C → failure m1. Sau từng bước assert cache, pending và view; cuối cùng không được quay về rev4.

### Bài 11 — Test HTTP không gửi lệnh bị từ chối

Store đã có pending m1 cho t-7. Dispatch `editTaskRequested(m2)` cùng ID. Dùng `HttpTestingController` và kiểm tra chỉ có PATCH m1; reducer đã no-op nhưng Effect vẫn thấy m2. Vì sao Effect phải đọc pending theo `mutationId`?

### Bài 12 — Chuyển workspace giữa request

Mở workspace A, đang có GET r1 và PATCH m1. User mở workspace B. Hãy giải thích yêu cầu với cache, pending, GET response, PATCH ACK, và điều gì **không thể** kết luận về PATCH A trên backend.

### Bài 13 — CREATE optimistic với ID tạm

UI thêm task với temp ID `tmp-m1`, người dùng chọn nó. POST trả task server ID `t-93`. Những danh sách ID, entity dictionary, selection và references nào phải cập nhật? Nếu ACK muộn hoặc ID thật đã tồn tại thì sao?

### Bài 14 — DELETE và tombstone

Server xác nhận xóa task t-7 ở revision 6; client loại entity khỏi cache. Một GET cũ trả t-7 revision 5. Vì sao `upsertMany` có thể làm task hồi sinh? Hãy đề xuất metadata và điều kiện để bỏ response cũ.

### Bài 15 — Phân trang/filter

GET trang 1 chỉ trả t-1 và t-2, trong khi cache có t-3 từ trang 2. Dùng `adapter.setAll(page1)` có thể gây ra lỗi gì? Hãy đề xuất normalized entities kết hợp `pageIdsByKey`.

### Bài 16 — Phân biệt con số optimistic và canonical

Cache có 5 task done, người dùng optimistic toggle một task chưa done thành done. `selectDoneCount` từ optimistic view có giá trị bao nhiêu? Còn confirmed count từ canonical cache? Khi PATCH failure, hai count trở về thế nào?

### Bài 17 — Chọn một chiến lược update

So sánh optimistic overlay và pessimistic update cho (a) đổi tên task thông thường, (b) quyết định thanh toán, (c) editor nhiều người cùng sửa. Nêu ít nhất một điều kiện backend quan trọng với từng tình huống.

### Bài 18 — Query cache key

Một danh sách task có workspace, filter done, page, sort. Hãy thiết kế query key tránh va chạm và xét trường hợp người dùng đổi quyền/tenant. Vì sao cache key chỉ có page là không đủ?

### Bài 19 — Dữ liệu từ server có revision bằng nhau nhưng payload khác

Cache có t-7 revision 5 title X. GET khác trả t-7 revision 5 title Y. Reducer demo nên làm gì? Đây là tình huống bình thường để dùng last-write-wins hay một dấu hiệu vi phạm hợp đồng revision?

### Bài 20 — Thiết kế test theo từng tầng

Phân loại các kiểm thử sau: validation DTO; chọn max revision; rollback optimistic; GET cũ bị cancel; PATCH 412; hai tabs sửa cùng task; logout và cache theo user. Bài nào test pure reducer/helper, bài nào cần HttpTestingController, bài nào cần API/contract/e2e?

## 24. Gợi ý đáp án để tự đối chiếu

<details>
<summary>Mở đáp án và cách kiểm tra cho 20 bài tập</summary>

**Bài 1.** Canonical `{id:'t-7',title:'Đang làm',revision:4}`. Pending `{mutationId:'m1',baseRevision:4,patch:{title:'Đã làm'}}`. Derived view `{title:'Đã làm',revision:4,isPending:true}`. Revision 4 là **bản đã được server xác nhận**, không phải phiên bản được tạo bởi optimistic edit.

**Bài 2.** Không áp dụng revision 6 đè cache revision 8. `requestId=r2` xác định GET nào được phép kết thúc load hiện hành; `revision` xác định độ mới **trong cùng entity**. Request mới vẫn có thể đọc từ replica/cache cũ.

**Bài 3.** Giữ revision **7**. Hàm so mỗi snapshot với revision hiện có và revision lớn nhất đã thấy trong batch. Lấy phần tử cuối (rev6) sẽ bỏ mất rev7 và làm cache lùi không đúng.

**Bài 4.** Cache trở thành C/rev4 nếu response đúng scope và mới hơn, pending m1 với patch B vẫn tồn tại, view tiếp tục hiển thị B/isPending=true. Nếu m1 thất bại, xóa pending; view hiển thị C/rev4/isPending=false và lỗi edit.

**Bài 5.** ACK m1 hợp lệ vì rev5 lớn hơn base4. Xóa pending m1 để kết thúc operation, nhưng **giữ canonical rev6**, không upsert ACK rev5 vì đó là snapshot cũ hơn cache.

**Bài 6.** Không. ACK m1 không thuộc pending m2, nên reducer phải **no-op**. ID chỉ xác định entity; `mutationId` xác định **lần ghi cụ thể**. Nếu thiếu mutationId, ACK lỗi thời có thể xóa optimistic patch mới.

**Bài 7.** Reducer thấy `pendingById['t-7']` đã tồn tại nên no-op m2, giữ m1. Effect vẫn quan sát `editTaskRequested(m2)`, phải kiểm tra pending hiện hành có `mutationId===m2` trước khi tạo PATCH; nếu không khớp thì trả `EMPTY`. Demo không queue m2. Nếu cần giữ m2, phải thiết kế queue/rebase.

**Bài 8.** `editTaskFailed({reason:'conflict',mutationId:'m1'})` xóa overlay, giữ cache canonical đã biết, ghi error. Giữ **form draft X** riêng để người dùng không mất ý định. GET lại task revision 5/title Y, cho người dùng so sánh/merge hoặc sửa lại dựa trên rev5. Retry có If-Match=5; không bỏ header để ép ghi đè.

**Bài 9.** Một HTTP timeout không chứng minh backend rollback. Client có thể xem GET mới nhất, tra cứu mutation status hoặc retry với **cùng idempotency key** theo backend contract. Nếu backend đã commit, cập nhật cache bằng snapshot/revision thật; nếu chưa, quyết định retry/hiển thị trạng thái chưa rõ.

**Bài 10.** Sau GET rev4: cache A/rev4, pending trống, view A. Sau edit m1: cache vẫn A/rev4, pending m1(B), view B pending. Sau GET rev6: cache C/rev6, pending m1(B), view B pending. Sau failure: cache C/rev6, pending trống, view C và error. Bất biến quan trọng là **không quay về rev4**.

**Bài 11.** Với PATCH m1 đã match bằng `http.expectOne(...)`, dispatch m2 và dùng `http.expectNone(...)` để xác nhận không phát PATCH thứ hai trong lúc m1 chờ. Reducer chỉ no-op state, **không chặn action tới Effects**. Effect đọc pending khi bắt đầu request và so mutationId; khác thì bỏ.

**Bài 12.** WorkspaceOpened(B) reset cache/pending của A, GET/ACK A phải bị reducer bỏ khi scope B đang active. GET A nên được hủy khi load B thay thế hoặc lifecycle kết thúc, nhưng một PATCH A đã gửi có thể **vẫn commit ở server A**. Owner/auth/teardown phải có chính sách riêng; không đồng nhất client discard với server rollback.

**Bài 13.** Reconcile cần xóa temp entity `tmp-m1`, thêm confirmed `t-93`, thay ID trong list/selection và mọi references liên quan trong một transition. Chỉ làm khi ACK khớp mutation và scope. Nếu ID thật đã tồn tại, xử lý dedup/conflict theo domain, không tạo hai entity hoặc âm thầm ghi đè.

**Bài 14.** Sau DELETE, dictionary không còn revision cũ để so, nên GET rev5 có thể bị upsert và làm task hồi sinh. Ghi `tombstonesById['t-7']=6` hoặc có snapshot generation, bỏ mọi response có revision ≤6 cho ID đó. Chỉ nhận restore rev mới hơn nếu backend cho phép.

**Bài 15.** `setAll(page1)` xóa t-3 của trang 2 dù server không hề delete. Dùng `upsertMany` để cập nhật entity theo revision; lưu `pageIdsByKey[queryKey]` cho danh sách ID/ordering của từng trang, có invalidation và query scope rõ.

**Bài 16.** Optimistic count có thể là **6**, canonical count vẫn **5**. Khi PATCH failure, overlay biến mất nên optimistic count trở lại **5**. Nếu PATCH success, confirmed count mới lên **6** khi nhận snapshot server đã ACK.

**Bài 17.** (a) Đổi tên task: optimistic overlay giúp UI phản hồi nhanh, backend vẫn kiểm tra revision. (b) Thanh toán: dùng pending rõ, chỉ báo success sau server ACK; cần idempotency/authorization. (c) Editor nhiều người: cần revision/ETag và merge/conflict UX, có thể kết hợp optimistic view nhưng không bỏ concurrency control.

**Bài 18.** Key có thể là `JSON.stringify([workspaceId,done,page,sort,userScope])` với thứ tự field cố định. Nếu chỉ dùng page, trang 1 của hai workspace hoặc filter khác nhau sẽ va chạm, có thể hiển thị dữ liệu sai hoặc lẫn phân quyền. Reset/partition theo auth scope.

**Bài 19.** Với hợp đồng mỗi revision đại diện một snapshot canonical duy nhất, hai payload khác nhau cùng revision là **vi phạm dữ liệu/API**. Reducer demo bỏ bản revision bằng cache, giữ payload trước; API adapter/telemetry nên phát hiện và điều tra. Không tự chọn theo arrival time như last-write-wins nếu không có contract.

**Bài 20.** Validation DTO và chọn max revision thuộc **pure helper tests**; rollback optimistic thuộc **pure reducer/selector tests**; GET cancellation và PATCH 412 mapping thuộc **HttpTestingController + Effects/Store integration**; hai tabs sửa cùng entity cần **backend concurrency/API contract**; logout/cache theo user cần **integration/e2e** phối hợp auth/Store/cache, có unit tests bổ sung cho scope guard.

</details>

## 25. Checklist thiết kế reconciliation

Trước khi phát triển hoặc review entity state, kiểm tra các câu hỏi sau:

1. **Authority:** Field nào đến từ backend, field nào là draft local và field nào là optimistic chưa ACK?
2. **Canonical cache:** Có giữ bản server confirmed tách biệt với pending edits không? Hay optimistic update đang viết đè dữ liệu cần rollback?
3. **Entity identity:** ID có scope workspace/tenant không? Có nguy cơ trùng giữa nhiều user hoặc ID tạm/ID thật?
4. **Request identity:** Response GET có requestId để xác định load hiện hành? GET cũ bị hủy có thể vẫn phát action từ nguồn khác không?
5. **Mutation identity:** PATCH ACK/failure có mutationId để đối chiếu đúng pending operation không?
6. **Revision:** Backend cung cấp revision/ETag đáng tin? Có guard không cho snapshot cũ hơn ghi đè?
7. **Một hay nhiều pending per ID:** Đã chọn policy no-op, queue, coalesce hay operation log? Mọi tầng có cùng quy tắc không?
8. **Rollback:** Failure chỉ xóa overlay hay đang phục hồi snapshot cũ có thể làm mất server update mới hơn?
9. **Conflict:** HTTP 409/412 được phân biệt với network/validation? Có refetch và UX merge/retry đúng base revision không?
10. **ACK không rõ:** Timeout có bị hiểu sai là server chưa commit? Mutation có idempotency key và cách tra cứu kết quả không?
11. **Entity collection:** Dùng `setAll` chỉ khi có snapshot đầy đủ đúng scope? Response partial page có bị hiểu nhầm thành delete không?
12. **Deletion:** Có tombstone/delete version hoặc snapshot coverage để tránh stale GET hồi sinh entity đã xóa không?
13. **Creation:** Temp ID có được remap atomically trong IDs, entities, selection và references sau ACK không?
14. **Query cache:** Key có filter/page/sort/workspace/user scope? Sau mutation có invalidate/refetch những danh sách bị ảnh hưởng không?
15. **Selectors:** Template đọc `selectTaskViews`/`selectSignal`, không tạo bản sao writable thứ ba?
16. **HTTP ownership:** GET latest-only và PATCH phải xử lý đủ đã chọn toán tử đúng? Rời route/logout có chính sách teardown và ACK chưa?
17. **Validation:** API DTO được validate runtime, action chỉ mang plain serializable data, backend vẫn kiểm tra quyền?
18. **Tests:** Đã test stale GET, ACK thấp hơn cache, rollback sau GET mới hơn, wrong mutationId, wrong workspace, duplicate edit và 412 chưa?
19. **Performance:** Entity cache có giới hạn kích thước/TTL/invalidation? Selector overlay có đang làm việc quá lớn ở mỗi thay đổi không?
20. **Business truth:** UI có nói rõ “đang chờ”, “lỗi”, “xung đột” và “đã xác nhận” thay vì dùng một `success=true` thiếu ý nghĩa không?

## 26. Tổng kết

**Đối chiếu cập nhật từ API với cache hoặc optimistic state** nghĩa là thiết kế **quan hệ nhất quán giữa dữ liệu server đã xác nhận, cache canonical và ý định client đang chờ ACK**. Với NgRx Entity, normalized `ids/entities` giữ snapshot authoritative đã biết; `pendingById` giữ optimistic patch theo `mutationId/baseRevision`; selector kết hợp chúng thành read model để Angular hiển thị tức thì nhưng vẫn đánh dấu `isPending`.

Khi response đến, reducer không nên dùng **thời điểm nhận** làm bằng chứng dữ liệu mới. `requestId` bảo vệ lượt GET, `revision` bảo vệ thứ tự snapshot của cùng entity, `mutationId` bảo vệ ACK đúng operation và `workspaceId` bảo vệ scope. PATCH success xóa pending và nhận snapshot server nếu mới hơn; PATCH failure xóa overlay để quay về **canonical mới nhất**, không restore một bản cũ rồi ghi lùi cache. Những tình huống CREATE/DELETE, phân trang, retry và conflict cần protocol bổ sung như **temp ID remap, tombstones, query cache keys, If-Match và idempotency**.

Trong Angular, **RxJS Effects** sở hữu HTTP/cancellation và phát action kết quả; **NgRx Store/reducer** quản lý những chuyển đổi bất biến; **selectors/Signals** dẫn xuất giao diện từ cache và pending. Khi được kiểm thử bằng **chuỗi action có race**, **HttpTestingController** và các invariant theo ID/revision/scope, ứng dụng có thể phản hồi nhanh mà vẫn phân biệt chính xác điều gì **đã được server xác nhận** và điều gì **chỉ đang được client dự đoán**.
