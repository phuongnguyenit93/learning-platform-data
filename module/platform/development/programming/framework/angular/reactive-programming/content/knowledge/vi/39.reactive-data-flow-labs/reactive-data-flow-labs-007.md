# Quản lý entity, cache và optimistic update có rollback

Khi người dùng đánh dấu một công việc là hoàn thành, giao diện có thể cập nhật ngay thay vì chờ HTTP phản hồi. Cảm giác thao tác nhanh hơn, nhưng phát sinh câu hỏi: **nếu server từ chối cập nhật, làm sao trả đúng dữ liệu cũ, giữ nguyên các thay đổi không liên quan và không làm hỏng cache?**

Trong Angular Reactive Programming, bài toán này kết hợp **trạng thái đồng bộ** (danh sách entity, trạng thái đang lưu, lỗi), **luồng bất đồng bộ** (`HttpClient`/RxJS), quản lý đăng ký và hủy yêu cầu, cùng kiểm thử chuyển đổi trạng thái. Bài thuộc chương **Thực hành tổng hợp** của module **ANGULAR_REACTIVE_PROGRAMMING**, triển khai một phòng lab tự chứa về:

- Chuẩn hóa dữ liệu bằng `ids` và `entities`, tránh các bản sao entity dễ lệch nhau.
- Cache danh sách theo thời gian sống (TTL), không tải lặp khi dữ liệu còn mới.
- Cập nhật giao diện lạc quan (*optimistic update*) ngay lúc người dùng tương tác.
- Xác nhận dữ liệu từ server, hoặc **rollback đúng entity** khi HTTP thất bại.
- Ngăn hai yêu cầu ghi đè nhau cho cùng một entity và tránh GET làm mất optimistic state.
- Kiểm thử số HTTP, trạng thái tạm thời, thành công, lỗi và hành vi cache bằng `HttpTestingController`.

**Giới hạn có chủ đích của lab:** Ta dùng **một danh sách công việc** có endpoint GET và PATCH, một store ở phạm vi component/feature và **mỗi entity chỉ được có một mutation đang chờ**. Sau khi nắm vững mô hình này, bạn có thể mở rộng sang nhiều query, tạo/xóa entity, hoặc NgRx Store/SignalStore. Không giả định rằng optimistic update phù hợp với mọi nghiệp vụ.

## 1. Đề bài và hợp đồng nghiệp vụ

Một màn hình quản lý công việc có dữ liệu ban đầu:

| ID | Tiêu đề | Hoàn thành | Version phía server |
| --- | --- | --- | ---: |
| `t1` | Viết kiểm thử | Chưa | 3 |
| `t2` | Cập nhật tài liệu | Rồi | 7 |

Người dùng có thể bấm checkbox để đảo `completed`. Khi bấm, UI đổi ngay và hiện nhãn “Đang lưu”. Server nhận PATCH và trả lại toàn bộ entity đã được xác nhận.

### API giả định cho lab

**GET `/api/tasks`**

```json
[
  {"id":"t1","title":"Viết kiểm thử","completed":false,"version":3},
  {"id":"t2","title":"Cập nhật tài liệu","completed":true,"version":7}
]
```

**PATCH `/api/tasks/t1`**, request body:

```json
{"completed":true,"expectedVersion":3}
```

**Thành công HTTP 200** trả entity authoritative:

```json
{"id":"t1","title":"Viết kiểm thử","completed":true,"version":4}
```

**Thất bại HTTP 409** (hoặc `412` khi dùng điều kiện HTTP) biểu thị conflict phiên bản. Lỗi `500`/mạng là thất bại tạm thời. Trong cả hai trường hợp, UI phải phục hồi đúng trạng thái đã có **trước lần thao tác đang chờ**.

Server được giả định **kiểm tra `expectedVersion` một cách nguyên tử** trước khi chấp nhận PATCH và trả entity đã lưu (bao gồm version mới). Chỉ gửi version mà backend không kiểm tra sẽ không ngăn *lost update* khi nhiều tab hoặc người dùng sửa cùng một bản ghi.

### Các bất biến phải giữ

1. Một task có đúng một bản ghi đang được đọc trong `entities[id]`; `ids` chỉ giữ thứ tự.
2. Ngay sau khi bấm, trạng thái hiển thị có thể khác server, nhưng task phải được đánh dấu `pending`.
3. Với **cùng ID**, không tạo yêu cầu PATCH thứ hai khi lần đầu còn chờ.
4. Thành công: thay optimistic entity bằng **entity server trả về**; không tự đoán `version`.
5. Thất bại: khôi phục snapshot **chỉ của ID bị lỗi**, không đảo ngược chỉnh sửa của task khác.
6. Trong lúc có mutation pending, không cho một GET toàn danh sách ghi đè dữ liệu optimistic.
7. Khi một mutation đã kết thúc, cache được coi là cần kiểm tra lại ở lần load tiếp theo.
8. Lỗi của một PATCH không làm hỏng khả năng tải danh sách hoặc sửa task ở lần sau.

## 2. Bản đồ luồng dữ liệu

```mermaid
flowchart LR
  U["Checkbox thay đổi"] --> G{"Task tồn tại, đã sẵn sàng và chưa pending?"}
  G -->|Không| X["Bỏ qua thao tác"]
  G -->|Có| O["Lưu snapshot trước; patch entity tại chỗ trong store theo cách immutable"]
  O --> P["Đánh dấu pending[taskId]"]
  P --> H["HTTP PATCH với expectedVersion"]
  H -->|200| C["Ghi entity từ server; xóa pending; invalid cache"]
  H -->|Lỗi| R["Rollback riêng entity; xóa pending; ghi lỗi; invalid cache"]
  C --> UI["computed tasks → Angular template"]
  R --> UI
```

Ở đây cụm “patch entity” nói về **tạo bản sao trạng thái với field mới**, không phải mutate object đang nằm trong Signal. Mỗi phép cập nhật tạo map mới và entity mới cho task thay đổi.

Ba dòng thời gian cần phân biệt:

- **Thời gian UI:** ngay khi bấm, `completed` đổi trước khi HTTP hoàn tất.
- **Thời gian mạng:** server có thể trả success, error, conflict hoặc không trả do hủy subscription.
- **Thời gian cache:** GET có TTL riêng; mutation thành công/thất bại phải xác định lúc nào cache cũ không còn đáng tin.

## 3. Chuẩn hóa entity và chia tách state

Thay vì lưu cùng task trong nhiều array như `allTasks`, `completedTasks` và `selectedTasks` rồi tự đồng bộ, dùng một bản map và derive danh sách.

```ts
export interface Task {
  readonly id: string;
  readonly title: string;
  readonly completed: boolean;
  readonly version: number;
}

type LoadStatus = 'idle' | 'loading' | 'ready' | 'error';

export interface TasksState {
  readonly ids: readonly string[];
  readonly entities: Readonly<Record<string, Task>>;
  readonly status: LoadStatus;
  readonly fetchedAt: number | null;
  readonly listError: string | null;

  // id -> ma yeu cau, cho phep nhan dien callback cu.
  readonly pending: Readonly<Record<string, number>>;

  // id -> thong bao loi cuoi cung cua thao tac ghi, neu co.
  readonly updateErrors: Readonly<Record<string, string | null>>;
}
```

Ví dụ state sau khi tải thành công:

```json
{
  "ids": ["t1", "t2"],
  "entities": {
    "t1": {"id":"t1","title":"Viết kiểm thử","completed":false,"version":3},
    "t2": {"id":"t2","title":"Cập nhật tài liệu","completed":true,"version":7}
  },
  "status": "ready",
  "fetchedAt": 1760000000000,
  "listError": null,
  "pending": {},
  "updateErrors": {}
}
```

`fetchedAt` ở đây chỉ là ví dụ một timestamp mili giây, **không phải thời gian cố định phải dùng trong ứng dụng**.

Ưu điểm của cấu trúc chuẩn hóa:

- Cập nhật task theo ID không cần duyệt mọi array và viết lại các bản sao.
- Có thể giữ thứ tự danh sách bằng `ids`.
- Derived state như “số việc hoàn thành” được tính trực tiếp từ entity hiện có.
- Rollback riêng task A không làm mất optimistic change của task B.
- Dễ chuyển sang `@ngrx/entity` hoặc entity feature của SignalStore về sau.

`Readonly` trong TypeScript giúp thể hiện ý định không sửa trực tiếp; nó **không tự đóng băng object ở runtime**. Vẫn cần quy ước immutable update và kiểm thử.

## 4. Tách API service khỏi store

Service API chỉ biết giao thức HTTP. Nó không tự quyết định khi nào cần optimistic update, loading hoặc cache.

```ts
// tasks.api.ts
import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

export interface Task {
  readonly id: string;
  readonly title: string;
  readonly completed: boolean;
  readonly version: number;
}

@Injectable({ providedIn: 'root' })
export class TasksApi {
  private readonly http = inject(HttpClient);

  list(): Observable<Task[]> {
    return this.http.get<Task[]>('/api/tasks');
  }

  saveCompleted(
    id: string,
    completed: boolean,
    expectedVersion: number,
  ): Observable<Task> {
    return this.http.patch<Task>(
      '/api/tasks/' + encodeURIComponent(id),
      { completed, expectedVersion },
    );
  }
}
```

Đây là **hợp đồng giả định của lab**, không phải API có sẵn của Angular. Nếu backend của dự án dùng `If-Match`/ETag, payload riêng, hoặc trả `204 No Content`, phải điều chỉnh code đồng bộ với hợp đồng thực tế.

Đặc biệt, ví dụ store ở phần sau yêu cầu PATCH thành công trả **một Task đầy đủ**. Nếu API trả `204`, không được gán response `null` vào `entities[id]`: cần xác nhận optimistic value theo quy tắc server hoặc gửi GET chi tiết để đồng bộ authoritative state.

## 5. Cài đặt store bằng Angular Signals và RxJS

Ở lab này, một `@Injectable()` service được provide trong component quản lý task. Store tồn tại cùng màn hình; `DestroyRef` cho phép hủy các subscription HTTP khi feature bị hủy.

### Trạng thái, selectors và cache TTL

```ts
// tasks.store.ts — phan 1/2
import {
  computed,
  DestroyRef,
  inject,
  Injectable,
  signal,
} from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Task, TasksApi } from './tasks.api';

type LoadStatus = 'idle' | 'loading' | 'ready' | 'error';

interface TasksState {
  readonly ids: readonly string[];
  readonly entities: Readonly<Record<string, Task>>;
  readonly status: LoadStatus;
  readonly fetchedAt: number | null;
  readonly listError: string | null;
  readonly pending: Readonly<Record<string, number>>;
  readonly updateErrors: Readonly<Record<string, string | null>>;
}

const initialState: TasksState = {
  ids: [],
  entities: {},
  status: 'idle',
  fetchedAt: null,
  listError: null,
  pending: {},
  updateErrors: {},
};

@Injectable()
export class TasksStore {
  private readonly api = inject(TasksApi);
  private readonly destroyRef = inject(DestroyRef);
  private readonly ttlMs = 30_000;
  private nextMutationId = 0;

  private readonly _state = signal<TasksState>(initialState);

  readonly status = computed(() => this._state().status);
  readonly loading = computed(() => this._state().status === 'loading');
  readonly listError = computed(() => this._state().listError);

  readonly tasks = computed(() => {
    const state = this._state();
    return state.ids
      .map(id => state.entities[id])
      .filter((item): item is Task => item !== undefined);
  });

  readonly completedCount = computed(
    () => this.tasks().filter(task => task.completed).length,
  );

  readonly anyPending = computed(
    () => Object.keys(this._state().pending).length > 0,
  );

  isPending(id: string): boolean {
    return this._state().pending[id] !== undefined;
  }

  updateError(id: string): string | null {
    return this._state().updateErrors[id] ?? null;
  }

  load(force = false): boolean {
    const current = this._state();

    // Khong nap de GET ghi de mutation dang pending.
    if (current.status === 'loading' || this.anyPending()) {
      return false;
    }

    const fresh =
      current.status === 'ready' &&
      current.fetchedAt !== null &&
      Date.now() - current.fetchedAt < this.ttlMs;

    if (!force && fresh) return false;

    this._state.update(state => ({
      ...state,
      status: 'loading',
      listError: null,
    }));

    this.api.list()
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: rows => {
          // Hop dong API: task.id la duy nhat trong danh sach.
          const ids = [...new Set(rows.map(task => task.id))];
          const entities = Object.fromEntries(
            rows.map(task => [task.id, task]),
          ) as Record<string, Task>;

          this._state.update(state => ({
            ...state,
            ids,
            entities,
            status: 'ready',
            fetchedAt: Date.now(),
            listError: null,
            updateErrors: {}, // Da dong bo moi: xoa loi ghi truoc do.
          }));
        },
        error: () => {
          // Giu du lieu cu neu co, nhung bao ro la khong tai moi duoc.
          this._state.update(state => ({
            ...state,
            status: 'error',
            fetchedAt: null,
            listError: 'Không tải được danh sách. Hãy thử lại.',
          }));
        },
      });

    return true; // Da bat dau mot lan nap moi.
  }

  // Phan 2/2: toggleCompleted nam o block tiep theo.
}
```

Khi đưa vào dự án, **ghép phần 1 và phần 2 thành cùng một class `TasksStore`**, không tạo hai class trùng tên. `tasks` và `completedCount` là derived Signals; không cần lưu thêm bản sao writable của danh sách hay tổng số hoàn thành.

Chính sách cache trong `load`:

- Một request GET đang chờ: gọi `load` lần nữa không tạo GET thứ hai.
- Một danh sách đã sẵn sàng và còn trong TTL: `load()` tái sử dụng dữ liệu.
- `load(true)` yêu cầu GET mới, **trừ khi** đang có GET hoặc mutation pending.
- TTL bắt đầu **sau khi nhận GET thành công** (`fetchedAt = Date.now()`), không tính từ lúc bấm tải.
- Lỗi GET không xóa toàn bộ entity cũ, nhưng đánh dấu `status = 'error'` để UI không nhầm dữ liệu cũ là vừa tải thành công.
- Không làm mới nền bằng timer. TTL chỉ được kiểm tra ở **lần gọi `load` tiếp theo**.

Ở màn hình thực tế, cần xác định UI có giữ và ghi nhãn dữ liệu cũ khi GET lỗi hay không. Lab chọn giữ dữ liệu nhưng khóa thao tác ghi khi `status !== 'ready'`.

### Optimistic PATCH và rollback theo ID

Bổ sung phương thức dưới đây **vào trong class `TasksStore` ngay trước dấu `}` đóng class** ở đoạn trên:

```ts
// tasks.store.ts — phan 2/2; method nam ben trong TasksStore
toggleCompleted(id: string): boolean {
  const currentState = this._state();
  const before = currentState.entities[id];

  // Chinh sach lab: khi GET dang chay/loi, khong cho mutate.
  if (
    currentState.status !== 'ready' ||
    before === undefined ||
    currentState.pending[id] !== undefined
  ) {
    return false;
  }

  const mutationId = ++this.nextMutationId;
  const optimistic: Task = {
    ...before,
    completed: !before.completed,
  };

  // UI doi ngay; pending la danh dau du lieu chua duoc server xac nhan.
  this._state.update(state => ({
    ...state,
    entities: { ...state.entities, [id]: optimistic },
    pending: { ...state.pending, [id]: mutationId },
    updateErrors: { ...state.updateErrors, [id]: null },
  }));

  this.api.saveCompleted(
    id,
    optimistic.completed,
    before.version,
  ).pipe(
    takeUntilDestroyed(this.destroyRef),
  ).subscribe({
    next: saved => {
      this._state.update(state => {
        // Bo qua callback khong con thuoc mutation hien hanh.
        if (state.pending[id] !== mutationId) return state;

        const { [id]: ignored, ...pending } = state.pending;

        return {
          ...state,
          entities: { ...state.entities, [id]: saved },
          pending,
          fetchedAt: null, // Lan load ke tiep se kiem tra server.
          updateErrors: { ...state.updateErrors, [id]: null },
        };
      });
    },

    error: (error: unknown) => {
      const isConflict =
        error instanceof HttpErrorResponse &&
        (error.status === 409 || error.status === 412);

      this._state.update(state => {
        if (state.pending[id] !== mutationId) return state;

        const { [id]: ignored, ...pending } = state.pending;

        return {
          ...state,
          // Chi rollback task bi loi; khong restore toan bo state.
          entities: { ...state.entities, [id]: before },
          pending,
          fetchedAt: null,
          // Conflict can dong bo server truoc lan sua tiep.
          status: isConflict ? 'error' : state.status,
          listError: isConflict
            ? 'Có xung đột dữ liệu. Tải lại danh sách trước khi sửa.'
            : state.listError,
          updateErrors: {
            ...state.updateErrors,
            [id]: isConflict
              ? 'Dữ liệu đã thay đổi trên server. Tải lại trước khi sửa.'
              : 'Không lưu được; đã khôi phục giá trị trước đó.',
          },
        };
      });
    },
  });

  return true; // Da chap nhan mot optimistic mutation.
}
```

Trong đoạn code:

- `before` là snapshot của **riêng task hiện hành**. Vì mọi update đều immutable, bản ghi này không bị sửa khi tạo `optimistic`.
- `mutationId` là token nội bộ để callback chỉ tác động đến mutation còn đang được theo dõi. Chính sách chặn hai mutation cùng ID làm token ít khi cần trong demo, nhưng nó vẫn diễn tả đúng nguyên tắc chống callback cũ.
- Dòng `const { [id]: ignored, ...pending } = state.pending` tạo map mới đã bỏ khóa ID, không mutate `pending` cũ.
- Trên success, dùng **`saved` từ server** để nhận đúng `version` mới và mọi chuẩn hóa mà server thực hiện.
- Trên error, restore `before` cho đúng ID; giữ nguyên mọi field và trạng thái của task khác.
- Với conflict `409/412`, store chuyển `status` sang `error` để chặn sửa tiếp cho đến khi GET tải lại authoritative state. Lỗi tạm thời vẫn cho phép thao tác retry khi trạng thái còn `ready`.
- `fetchedAt: null` báo cache cần xác nhận lại. **Không tự gọi GET trong callback**, nên kiểm thử và luồng mạng có thứ tự rõ ràng. UI có thể cung cấp nút tải lại hoặc điều phối refresh khi không còn mutation nào đang chờ.

Đoạn mã **không** dùng `finalize(() => loading.set(false))` cho một Boolean chung. Trạng thái pending được gắn với từng ID và xóa tại đúng nhánh kết quả của request đó.

### Tại sao không rollback cả state snapshot?

Giả sử task A và B đang được sửa đồng thời:

```text
t0: A=false, B=true
t1: Optimistic A=true; pending[A]
t2: Optimistic B=false; pending[A], pending[B]
t3: PATCH A thất bại
t4: PATCH B thành công
```

Nếu ở `t1` lưu toàn bộ `TasksState` và tại `t3` gọi `state.set(snapshotAtT1)`, bạn sẽ xóa mất B đang pending và thay B thành giá trị cũ. **Rollback phải có phạm vi đúng với mutation**. Lab giới hạn một mutation trên cùng ID, nhưng cho phép các ID khác nhau cập nhật song song.

## 6. Tạo giao diện Angular dùng store

Một component standalone provide store riêng, tải dữ liệu một lần khi khởi tạo, và chỉ cho phép sửa task khi danh sách ở trạng thái `ready`.

```ts
// tasks-page.component.ts
import { Component, inject, OnInit } from '@angular/core';
import { TasksStore } from './tasks.store';

@Component({
  selector: 'app-tasks-page',
  standalone: true,
  providers: [TasksStore],
  template: `
    <h1>Công việc</h1>

    <button
      type="button"
      (click)="store.load(true)"
      [disabled]="store.loading() || store.anyPending()"
    >
      Tải lại từ server
    </button>

    @if (store.loading()) {
      <p role="status">Đang tải danh sách...</p>
    }

    @if (store.listError(); as message) {
      <p role="alert">{{ message }}</p>
    }

    <p>Đã hoàn thành: {{ store.completedCount() }}</p>

    @for (task of store.tasks(); track task.id) {
      <label>
        <input
          type="checkbox"
          [checked]="task.completed"
          [disabled]="store.status() !== 'ready' || store.isPending(task.id)"
          (change)="store.toggleCompleted(task.id)"
        />
        {{ task.title }}
      </label>

      @if (store.isPending(task.id)) {
        <small role="status">Đang lưu...</small>
      }

      @if (store.updateError(task.id); as error) {
        <p role="alert">{{ error }}</p>
      }
    }
  `,
})
export class TasksPageComponent implements OnInit {
  readonly store = inject(TasksStore);

  ngOnInit(): void {
    this.store.load();
  }
}
```

Trong vòng đời component:

1. `ngOnInit` gọi GET; template hiển thị loading.
2. Khi GET thành công, `tasks()` render entity theo `ids`.
3. Người dùng click checkbox: store cập nhật optimistic và khóa checkbox đúng task.
4. Server trả success: giá trị được xác nhận và version mới được lưu.
5. Server trả lỗi: checkbox trở lại trạng thái trước đó, hiện thông báo.
6. Khi component bị hủy, `takeUntilDestroyed` dọn subscription thuộc store instance này.

Lưu ý: component provide store theo instance. Nếu hai trang khác nhau phải chia sẻ cùng state, bạn phải chủ động thay đổi phạm vi DI và chính sách vòng đời/cache. **Đưa store lên root có nghĩa là dữ liệu có thể sống lâu hơn một màn hình**, đặc biệt cần xem xét logout/đổi user.

## 7. Hiểu đúng ba loại “rollback”

Không phải lỗi nào cũng nên được xử lý bằng một lệnh đặt lại tương tự nhau.

| Tình huống | Phạm vi phục hồi | Hành vi phù hợp |
| --- | --- | --- |
| PATCH A trả `500`/mất mạng | A | Khôi phục A, ghi lỗi, cho phép thử lại |
| PATCH A trả `409/412` | A rồi đồng bộ lại | Khôi phục optimistic value, thông báo conflict; tải dữ liệu mới trước khi sửa tiếp |
| PATCH A thành công nhưng server chuẩn hóa kết quả | A | Dùng entity server trả, không dùng object optimistic tự đoán |
| PATCH A thất bại khi PATCH B cũng pending | Chỉ A | B giữ optimistic và pending, không reset toàn bộ state |
| Người dùng rời màn hình trong lúc PATCH đang chờ | Theo hợp đồng mutation | Dọn subscription ở client; không giả định server đã rollback |

Một lưu ý quan trọng với `500` và mất mạng: phía client **không luôn biết server đã ghi dữ liệu hay chưa**. Rollback là cách phục hồi **trạng thái UI**, không phải đảm bảo cơ sở dữ liệu đã quay lại trạng thái trước. Trong ứng dụng yêu cầu tính nhất quán cao, nên refetch hoặc tra trạng thái mutation bằng ID sau lỗi không xác định.

Đối với thao tác như thanh toán, chuyển tiền, đặt hàng, xóa không thể phục hồi hoặc đổi quyền truy cập, có thể **không nên** optimistic update. Cần kiểm tra mức độ an toàn, tính idempotent và khả năng xác nhận server trước khi quyết định UI có được phép hiển thị kết quả ngay.

## 8. Cache: freshness, phạm vi và invalidation

Lab dùng cache đơn giản của **một collection**:

- Dữ liệu đọc gần nhất nằm trong `ids` và `entities`.
- `fetchedAt` là lúc GET cuối cùng thành công.
- TTL 30 giây, kiểm tra khi `load(false)` được gọi.
- `load(true)` bỏ qua TTL khi không có request đang chờ.
- PATCH thành công hoặc thất bại đặt `fetchedAt = null`.
- Lỗi GET vẫn giữ dữ liệu cũ nhưng gắn trạng thái lỗi; không dùng nó như dữ liệu vừa xác nhận.

Đừng nhầm **có cache** với **được phép dùng mãi**. Khi người dùng thực hiện mutation, đổi account, đổi tenant, hoặc server thông báo dữ liệu đã thay đổi, cache cần chính sách mới.

### Vì sao `shareReplay({ bufferSize: 1 })` chưa giải quyết hết cache?

`shareReplay` hữu ích để nhiều consumer chia sẻ một subscription cold và nhận emission gần nhất, nhưng:

- Chỉ chia sẻ trong cùng một **Observable instance**; tạo lại pipeline trong mỗi lời gọi vẫn có thể có HTTP trùng.
- `windowTime` giới hạn tuổi emission được replay, **không tự phát HTTP mới** khi cache HTTP đã complete.
- `refCount: true` điều phối vòng đời upstream khi subscription còn hoạt động, không định nghĩa TTL hay invalidation theo nghiệp vụ.
- Cache theo query cần key chính xác gồm filter/page/user context, giới hạn số entry và thời điểm loại bỏ.

Trong lab, `load` chỉ có **một luồng GET** và chặn khi `status === 'loading'`; không bắt buộc thêm `shareReplay`. Nếu mở rộng thành API trả Observable cho nhiều consumer, có thể cân nhắc multicast ở **một pipeline dùng chung**.

### Nâng cấp lên cache nhiều truy vấn

Khi có `GET /api/tasks?status=open&page=1` và `?status=done&page=1`, nên tách:

```ts
interface QueryEntry {
  readonly ids: readonly string[];
  readonly fetchedAt: number;
}

// Entity van chuan hoa o mot noi.
interface QueryCache {
  readonly entities: Readonly<Record<string, Task>>;
  readonly queries: Readonly<Record<string, QueryEntry>>;
}
```

Mỗi key đại diện đầy đủ cho `status`, `page`, `pageSize`, sort và ngữ cảnh dữ liệu có ý nghĩa. Entity dùng chung theo ID, còn mỗi truy vấn chỉ giữ **danh sách ID, thời gian tải**. Sau mutation:

- Nếu thay đổi `completed` làm task chuyển từ bộ lọc `open` sang `done`, một hoặc nhiều danh sách ID cached có thể không còn đúng.
- Cần **invalidate các query liên quan** rồi tải lại, hoặc cập nhật chỉ số theo quy tắc được kiểm thử.
- Cache phải có giới hạn số key/TTL và phạm vi phiên, không giữ vô hạn tất cả bộ lọc người dùng từng thử.
- Một response GET cũ không được ghi đè entity optimistic đang pending; cần chặn, hòa giải theo version hoặc kiểm tra generation.

Trong lab chỉ có một danh sách, nên dùng quy tắc bảo vệ đơn giản: **không tải GET khi bất kỳ mutation nào còn pending, và không cho mutation bắt đầu khi GET đang chạy**. Chính sách này có thể gây chờ lâu trong ứng dụng lớn; nó là một điểm cần mở rộng bằng request-versioning hoặc quản lý server cache theo thư viện thích hợp khi yêu cầu UX thay đổi.

## 9. Các race condition cần nhận diện

### Race A: PATCH của cùng entity chồng nhau

```text
A: completed false -> optimistic true  (PATCH #1)
B: completed true  -> optimistic false (PATCH #2)
PATCH #2 thành công trước
PATCH #1 trả lỗi sau
```

Nếu rollback #1 về `false` mà không có request identity, UI có thể ghi đè trạng thái của #2. Lab **chặn request #2 khi entity đang pending**. Nếu sản phẩm cần cho phép người dùng bấm nhanh nhiều lần, có thể:

- Xếp hàng thao tác theo ID bằng `concatMap`, hoặc
- Hủy ý định trước để chỉ gửi intent cuối cùng khi còn an toàn, hoặc
- Cho phép song song với mutation ID, version và logic hòa giải/rollback dựa trên lịch sử thay đổi.

**Không coi `switchMap` hủy PATCH là cách rollback nghiệp vụ tự động.** HTTP đã được gửi có thể vẫn được server thực thi dù client unsubscribe.

### Race B: GET tải về dữ liệu cũ giữa optimistic update

```text
GET A bắt đầu trước PATCH
UI optimistic task t1=true
GET A trả task t1=false từ snapshot cũ
Nếu setAll(GET A) => UI mất optimistic state
```

Lab giải quyết bằng **chặn toggle khi GET đang tải** và **chặn GET mới khi có PATCH pending**. Một triển khai cho phép GET/PATCH song song phải kiểm tra `pending[id]` khi merge, hoặc đánh dấu response/generation và chỉ ghi những dữ liệu hợp lệ.

### Race C: hai entity cùng mutation

```text
t1 optimistic true, PATCH t1 pending
t2 optimistic false, PATCH t2 pending
PATCH t1 lỗi
PATCH t2 success
```

Giải pháp là snapshot và pending **theo ID**. Test phải xác nhận rollback t1 không đụng t2.

### Race D: dữ liệu thay đổi từ tab/người dùng khác

Version ở server có thể tăng từ 3 lên 4 trước khi PATCH của client đến. API trả conflict, UI phục hồi snapshot cũ, hiển thị thông báo và yêu cầu reload. **Snapshot trước mutation không nhất thiết là phiên bản mới nhất trên server**; không nên tuyên bố rollback đã đồng bộ tuyệt đối. Trong hệ thống quan trọng, có thể dùng ETag/`If-Match`, request id, idempotency key hoặc reconciliation ở server.

## 10. Kiểm thử bằng `HttpTestingController`

Test quan trọng nhất là **kiểm tra trạng thái trước khi PATCH trả lời**. Chỉ assert giao diện sau khi `flush` success sẽ bỏ sót việc UI không cập nhật tức thì, hoặc một GET đè optimistic state.

Dưới đây là các test dành cho `TasksStore` và `TasksApi` đã định nghĩa ở các phần trên. Chúng dùng Angular TestBed và Jasmine.

### Cấu hình test và dữ liệu chuẩn

```ts
// tasks.store.spec.ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Task, TasksApi } from './tasks.api';
import { TasksStore } from './tasks.store';

describe('TasksStore - entity, cache, optimistic rollback', () => {
  let store: TasksStore;
  let httpMock: HttpTestingController;

  const initial: Task[] = [
    { id: 't1', title: 'Viết kiểm thử', completed: false, version: 3 },
    { id: 't2', title: 'Cập nhật tài liệu', completed: true, version: 7 },
  ];

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        TasksApi,
        TasksStore,
      ],
    });

    store = TestBed.inject(TasksStore);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  function loadInitial(): void {
    expect(store.load()).toBeTrue();
    const request = httpMock.expectOne('/api/tasks');
    expect(request.request.method).toBe('GET');
    request.flush(initial);

    expect(store.status()).toBe('ready');
    expect(store.tasks()).toEqual(initial);
  }

  // Dat cac it(...) o cac block tiep theo vao describe nay.
});
```

Các block test sau được **chèn vào cùng `describe`**, sử dụng `store`, `httpMock`, `initial` và `loadInitial()` ở trên. Không tạo thêm test suite không có phần setup.

### Test 1: GET đang chờ không bị gửi trùng và cache còn TTL

```ts
it('khong tao GET trung khi loading; dung cache den khi het TTL', () => {
  let now = 1_000;
  spyOn(Date, 'now').and.callFake(() => now);

  expect(store.load()).toBeTrue();
  expect(store.loading()).toBeTrue();

  // Khi GET dang pending, goi them khong tao HTTP moi.
  expect(store.load()).toBeFalse();
  const first = httpMock.expectOne('/api/tasks');
  first.flush(initial);

  expect(store.loading()).toBeFalse();
  expect(store.completedCount()).toBe(1);

  // Trong 30s tinh tu khi GET thanh cong.
  now = 30_999;
  expect(store.load()).toBeFalse();
  httpMock.expectNone('/api/tasks');

  // Qua TTL => GET moi o lan goi tiep theo.
  now = 31_001;
  expect(store.load()).toBeTrue();
  const refreshed = httpMock.expectOne('/api/tasks');
  refreshed.flush(initial);
});
```

**Ý nghĩa:** cache không làm HTTP tự xuất hiện khi đồng hồ vượt TTL. Nó chỉ khiến lần gọi `load()` tiếp theo phải fetch lại. Assert số request bảo vệ khỏi HTTP duplicate khi nhiều consumer cùng gọi.

### Test 2: optimistic update xuất hiện trước HTTP response

```ts
it('optimistic ngay, success xac nhan version tu server', () => {
  loadInitial();
  const before = store.tasks()[0];

  expect(store.toggleCompleted('t1')).toBeTrue();

  const during = store.tasks()[0];
  expect(during.completed).toBeTrue();
  expect(during).not.toBe(before);
  expect(before.completed).toBeFalse();
  expect(store.isPending('t1')).toBeTrue();

  const patch = httpMock.expectOne('/api/tasks/t1');
  expect(patch.request.method).toBe('PATCH');
  expect(patch.request.body).toEqual({
    completed: true,
    expectedVersion: 3,
  });

  // Server tra entity authoritative, gom version tang len 4.
  patch.flush({
    id: 't1',
    title: 'Viết kiểm thử',
    completed: true,
    version: 4,
  });

  expect(store.isPending('t1')).toBeFalse();
  expect(store.tasks()[0].completed).toBeTrue();
  expect(store.tasks()[0].version).toBe(4);
  expect(store.updateError('t1')).toBeNull();

  // Mutation da invalidate cache: load() se fetch lai.
  expect(store.load()).toBeTrue();
  httpMock.expectOne('/api/tasks').flush([
    { id: 't1', title: 'Viết kiểm thử', completed: true, version: 4 },
    initial[1],
  ]);
});
```

Trong test, `before` vẫn giữ `completed: false` sau optimistic update; đây là bằng chứng đã cập nhật immutable. `version` chỉ tăng khi server xác nhận.

### Test 3: rollback sau lỗi, đồng thời có thông báo

```ts
it('rollback rieng task khi PATCH loi', () => {
  loadInitial();
  const before = store.tasks()[0];

  expect(store.toggleCompleted('t1')).toBeTrue();
  expect(store.tasks()[0].completed).toBeTrue();

  const patch = httpMock.expectOne('/api/tasks/t1');
  patch.flush(
    { message: 'Service unavailable' },
    { status: 503, statusText: 'Service Unavailable' },
  );

  expect(store.isPending('t1')).toBeFalse();
  expect(store.tasks()[0]).toEqual(before);
  expect(store.tasks()[0].version).toBe(3);
  expect(store.updateError('t1')).toContain('đã khôi phục');

  // Nguoi dung duoc phep thu lai sau khi server hoat dong.
  expect(store.toggleCompleted('t1')).toBeTrue();
  httpMock.expectOne('/api/tasks/t1').flush({
    id: 't1',
    title: 'Viết kiểm thử',
    completed: true,
    version: 4,
  });
  expect(store.updateError('t1')).toBeNull();
});
```

Nếu lỗi là `409`, `updateError` phải báo conflict và hướng dẫn tải lại:

```ts
it('phan biet conflict 409 voi loi mang tam thoi', () => {
  loadInitial();
  store.toggleCompleted('t1');

  httpMock.expectOne('/api/tasks/t1').flush(
    { message: 'Version conflict' },
    { status: 409, statusText: 'Conflict' },
  );

  expect(store.tasks()[0].completed).toBeFalse();
  expect(store.updateError('t1')).toContain('thay đổi trên server');
  expect(store.status()).toBe('error');
  expect(store.toggleCompleted('t1')).toBeFalse();

  // Phai tai lai state authoritative moi duoc tiep tuc sua.
  expect(store.load()).toBeTrue();
  httpMock.expectOne('/api/tasks').flush([
    { id: 't1', title: 'Viết kiểm thử', completed: true, version: 4 },
    initial[1],
  ]);
  expect(store.status()).toBe('ready');
  expect(store.updateError('t1')).toBeNull();
});
```

### Test 4: chặn PATCH thứ hai trên cùng ID

```ts
it('khong gui PATCH thu hai cho ID dang pending', () => {
  loadInitial();

  expect(store.toggleCompleted('t1')).toBeTrue();
  expect(store.toggleCompleted('t1')).toBeFalse();

  const pending = httpMock.match('/api/tasks/t1');
  expect(pending.length).toBe(1);

  pending[0].flush({
    id: 't1',
    title: 'Viết kiểm thử',
    completed: true,
    version: 4,
  });
  expect(store.isPending('t1')).toBeFalse();
});
```

Điều này xác nhận cả **guard ở store** và kết quả thực tế ở tầng HTTP. Disable checkbox trong template giúp UX rõ hơn nhưng không thay thế guard nghiệp vụ ở store.

### Test 5: rollback A không xóa optimistic B

```ts
it('rollback A khong lam mat mutation B', () => {
  loadInitial();

  expect(store.toggleCompleted('t1')).toBeTrue();
  expect(store.toggleCompleted('t2')).toBeTrue();

  const requestA = httpMock.expectOne('/api/tasks/t1');
  const requestB = httpMock.expectOne('/api/tasks/t2');

  expect(store.tasks()[0].completed).toBeTrue();  // A optimistic
  expect(store.tasks()[1].completed).toBeFalse(); // B optimistic

  // GET toan danh sach bi chan khi mutation dang pending.
  expect(store.load(true)).toBeFalse();
  httpMock.expectNone('/api/tasks');

  requestA.flush(
    { message: 'Server error' },
    { status: 500, statusText: 'Server Error' },
  );

  expect(store.tasks()[0].completed).toBeFalse(); // A rollback
  expect(store.tasks()[1].completed).toBeFalse(); // B van optimistic
  expect(store.isPending('t1')).toBeFalse();
  expect(store.isPending('t2')).toBeTrue();

  requestB.flush({
    id: 't2',
    title: 'Cập nhật tài liệu',
    completed: false,
    version: 8,
  });

  expect(store.isPending('t2')).toBeFalse();
  expect(store.tasks()[1].version).toBe(8);
});
```

Đây là test quan trọng để phát hiện anti-pattern `state.set(fullSnapshotBeforeA)`, vì cách đó sẽ làm B biến mất khỏi pending hoặc quay về giá trị trước mutation B.

## 11. Kiểm tra ở tầng component

Một test chỉ đo state chưa chứng minh giao diện hiển thị optimistic value và rollback. Có thể thêm test DOM sau khi đã chạy test store.

```ts
// tasks-page.component.spec.ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { TasksPageComponent } from './tasks-page.component';

it('checkbox optimistic va quay lai khi server tu choi', () => {
  TestBed.configureTestingModule({
    imports: [TasksPageComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(TasksPageComponent);
  const httpMock = TestBed.inject(HttpTestingController);

  fixture.detectChanges(); // ngOnInit -> GET
  httpMock.expectOne('/api/tasks').flush([
    { id: 't1', title: 'Viết kiểm thử', completed: false, version: 3 },
  ]);
  fixture.detectChanges();

  const checkbox = fixture.nativeElement.querySelector(
    'input[type="checkbox"]',
  ) as HTMLInputElement;

  expect(checkbox.checked).toBeFalse();

  checkbox.click(); // (change) -> toggleCompleted
  fixture.detectChanges();
  expect(checkbox.checked).toBeTrue();

  httpMock.expectOne('/api/tasks/t1').flush(
    { message: 'fail' },
    { status: 500, statusText: 'Server Error' },
  );
  fixture.detectChanges();

  expect(checkbox.checked).toBeFalse();
  expect(
    (fixture.nativeElement as HTMLElement).textContent,
  ).toContain('đã khôi phục');

  httpMock.verify();
  fixture.destroy();
});
```

Với các phiên bản Angular có cách tự lập lịch change detection khác nhau, `fixture.detectChanges()` ở đây làm rõ thời điểm kiểm tra DOM. Nếu dùng các luồng được lên lịch bất đồng bộ, cần `whenStable()` hoặc fake time theo đúng cấu hình test. Không chỉ assert “cuối cùng checkbox đúng”: hãy assert **ngay khi click, trước khi PATCH được flush**.

## 12. Chuyển cùng nguyên tắc sang NgRx và SignalStore

Mô hình ở lab **không phụ thuộc** vào việc state được giữ bằng một service. Với NgRx, các khái niệm tương đương:

| Lab service Signals | NgRx Store / `@ngrx/entity` | NgRx SignalStore |
| --- | --- | --- |
| `ids` + `entities` | `EntityState<Task>`, entity adapter | Entity feature hoặc `withState` chứa ids/entities |
| `toggleCompleted` | Action optimistic + reducer | Method + `patchState` |
| `pending[id]`, `mutationId` | Request identity trong state/action | Pending map trong store |
| `TasksApi.saveCompleted` | Effect gọi API | `rxMethod`/service gọi API |
| Success ghi entity server | Action success + `adapter.upsertOne` | `patchState`/entity updater |
| Failure rollback entity trước | Action failure + reducer guarded | Method/error handler guarded |
| `fetchedAt` và TTL | State metadata/selectors/effects | State metadata/computed/method |

Ví dụ cấu trúc entity adapter:

```ts
import { createEntityAdapter, EntityState } from '@ngrx/entity';

interface TaskEntityState extends EntityState<Task> {
  pending: Record<string, number>;
  fetchedAt: number | null;
}

const taskAdapter = createEntityAdapter<Task>({
  selectId: task => task.id,
});

const initialEntityState: TaskEntityState =
  taskAdapter.getInitialState({
    pending: {},
    fetchedAt: null,
  });
```

Trong reducer, **không lưu toàn bộ state cũ rồi restore khi error**; lưu `before` theo ID/request ID, và chỉ `updateOne` hoặc `upsertOne` cho entity cần rollback. Nếu request cùng ID được phép chồng nhau, reducer phải kiểm tra token; nếu không, một failure action đến muộn có thể rollback mutation mới đã thành công.

Với SignalStore, phương thức optimistic tạo bản sao entity và gọi `patchState`, sau đó effect/RxJS xử lý PATCH và commit/rollback. `rxMethod` có thể tổ chức input bất đồng bộ, nhưng **không tự thiết kế chính sách cạnh tranh thay bạn**. Nếu dùng `switchMap` để hủy PATCH, nhớ rằng unsubscribe ở client không đảm bảo server chưa áp dụng mutation. Với mutation quan trọng, phải xem xét queue, idempotency hoặc server version.

Bất kể công nghệ nào, hợp đồng test giống nhau: **UI đổi trước response; success nhận entity server; error rollback đúng ID; hai consumer không làm phát HTTP thừa; stale cache được invalidate**.

## 13. Những lỗi thiết kế thường gặp

### 13.1. Mutate trực tiếp entity

```ts
// SAI: sua object cu trong Signal, co the khong invalidates computed.
store.state().entities['t1'].completed = true;
```

Code ở trên chỉ minh họa một anti-pattern; trong store của lab, `_state` là private nên component không được truy cập trực tiếp. Cách đúng là gọi method cập nhật tạo state/entity mới; như vậy dependency và snapshot cũ vẫn đúng.

### 13.2. Rollback bằng toàn bộ snapshot

```ts
const beforeAll = state();
state.update(s => optimisticPatch(s, id));
api.save(...).subscribe({
  error: () => state.set(beforeAll), // SAI neu entity khac da doi.
});
```

Một snapshot toàn bộ có thể dùng trong trường hợp update transaction độc lập được khóa toàn phần, nhưng **không phù hợp** khi cho phép nhiều entity update song song như lab. Rollback theo ID hoặc inverse patch có điều kiện.

### 13.3. Optimistic update nhưng không ghi pending

Nếu UI không biết dữ liệu đang chờ, người dùng có thể bấm liên tiếp, mở chỉnh sửa chồng lên nhau hoặc tưởng đã lưu thành công. Pending map giúp chặn cùng ID và cung cấp trạng thái UX minh bạch.

### 13.4. Giả định HTTP cancel là rollback phía server

Một PATCH bị unsubscribe có thể đã được server xử lý. Với server mutation, chỉ dựa vào `switchMap` là không đủ để bảo đảm “lần bấm cuối cùng thắng” ở database. Cần hợp đồng backend: version checks, idempotency, serialization hoặc xác minh sau mutation.

### 13.5. Dùng cache TTL nhưng quên invalidation

Ngay cả khi PATCH thành công, GET cache của danh sách lọc hoặc trang phân trang có thể tiếp tục chứa dữ liệu cũ. Cần invalidate key liên quan và tải lại theo UX; đừng dùng `windowTime` của `shareReplay` làm cơ chế làm mới HTTP tự động.

### 13.6. Không phân biệt lỗi mạng và conflict

Lỗi `409/412` thường yêu cầu tải lại authoritative state trước khi thử lại. Lỗi mạng có thể cho phép retry nhưng cũng có tình huống kết quả server chưa xác định. Gộp tất cả thành “bấm thử lại” có thể gây cập nhật sai hoặc thao tác trùng.

### 13.7. Cache dùng chung vượt phạm vi phiên

Một store provide ở root có thể sống qua nhiều route; khi logout/đổi tài khoản, entity và cache trước đó không được phép tiếp tục xuất hiện. Cần reset đúng phạm vi, hủy subscription/nguồn phù hợp và phân tách cache theo user/tenant khi có nhu cầu.

## 14. Bài thực hành mở rộng

Bắt đầu từ hai task t1 và t2 ở đầu bài. Mỗi ca chạy **độc lập từ trạng thái ban đầu**.

**Ca A — một mutation thành công:** Người dùng bật `completed` cho t1; PATCH trả Task t1 với `version: 4`. Hãy viết trạng thái UI trước response, sau response và đánh dấu thời điểm cache trở nên stale.

**Ca B — server conflict:** Người dùng bật t1 nhưng server đã nâng version thành 4 ở tab khác; PATCH với `expectedVersion: 3` trả `409`. Hãy chỉ ra dữ liệu nào được rollback, thông báo nào xuất hiện và bước đồng bộ nào cần làm trước khi sửa lại.

**Ca C — hai mutation song song trên hai ID:** T1 đang optimistic `true`, t2 đang optimistic `false`; PATCH t1 lỗi, PATCH t2 thành công với version 8. Hãy liệt kê `pending` và `entities` sau từng response. Vì sao restore toàn bộ state cũ là sai?

**Ca D — cache TTL:** GET thành công ở `t = 10.000 ms`, TTL 30 giây. Người dùng gọi `load(false)` ở `t = 39.999 ms` và `t = 40.001 ms`. Khi nào HTTP mới được phát? Nếu vừa có PATCH success ở `t = 15.000 ms` thì kết quả có thay đổi không?

**Ca E — mở rộng:** Đưa thêm bộ lọc `completed=false` và phân trang. Một task chuyển sang completed=true có làm thay đổi `ids` của cache query `completed=false` không? Hãy đề xuất chiến lược invalidate phù hợp và test số HTTP.

### Đáp án tự đối chiếu

| Ca | Kết quả và lý do |
| --- | --- |
| A | Ngay khi bấm: t1.completed=true, pending[t1]; version vẫn 3. Sau 200: dùng entity version 4 từ server, xóa pending[t1], `fetchedAt=null`. |
| B | Rollback **t1** về completed=false/version 3, xóa pending[t1], ghi lỗi conflict; cần GET authoritative state mới trước khi thử lại. |
| C | Sau t1 lỗi: t1=false, t2 vẫn optimistic=false và còn pending[t2]. Sau t2 thành công: t2=false/version 8, không còn pending. Không rollback t2 theo snapshot của t1. |
| D | Nếu không có mutation, `39.999 − 10.000 = 29.999 ms` nên cache còn hiệu lực; `40.001 − 10.000 = 30.001 ms` đã hết TTL, gọi load phát GET mới. Nếu PATCH thành công lúc 15.000 ms đã đặt `fetchedAt=null`, lần `load` tiếp theo có thể fetch ngay khi không còn pending. |
| E | Task có thể không còn thỏa query `completed=false`, nên index IDs cached của bộ lọc đó đã stale. Invalidate các query chịu ảnh hưởng hoặc tính lại index theo hợp đồng; test đảm bảo lần đọc sau refresh trả danh sách đúng. |

Bài nâng cao: Viết thêm test khi GET đang pending, người dùng cố toggle task cũ. Với chính sách lab, method trả `false` và không tạo PATCH; sau GET hoàn tất, thao tác mới được chấp nhận. Nếu sản phẩm yêu cầu chỉnh sửa ngay cả khi background refresh, hãy thiết kế quy tắc merge theo `version`/pending để thay thế guard này, rồi chứng minh bằng test rằng GET cũ không đè optimistic value.

## 15. Checklist hoàn thành lab

- [ ] Entity có ID ổn định, version và một nguồn lưu chuẩn hóa.
- [ ] Derived state đọc từ `entities`, không có array writable trùng quyền sở hữu.
- [ ] GET cache có TTL rõ ràng; request đang chờ được gộp hoặc chặn trùng.
- [ ] Optimistic update xảy ra **trước khi** HTTP trả kết quả.
- [ ] Pending được gắn theo entity và có chính sách khi thao tác trùng ID.
- [ ] Snapshot cũ không bị mutate; rollback chỉ sửa entity có request thất bại.
- [ ] Thành công dùng response authoritative của server, không tự nâng version.
- [ ] Cache được invalidate sau mutation và khi phiên/ngữ cảnh dữ liệu thay đổi.
- [ ] Request cũ không thể ghi đè mutation mới hoặc entity khác.
- [ ] Conflict/version mismatch có thông báo và đường đồng bộ lại rõ ràng.
- [ ] Test cover GET trùng, TTL, optimistic success, rollback, conflict, khóa cùng ID, hai ID song song và DOM.
- [ ] Vòng đời subscription được xử lý, không coi hủy phía client là rollback phía server.

## Kết luận

Quản lý entity, cache và optimistic update là **bài toán nhất quán trạng thái theo thời gian**. Entity normalization giúp mỗi bản ghi có một nơi lưu rõ ràng; cache giữ kết quả đọc trong một giới hạn có chủ đích; optimistic update cải thiện cảm nhận tốc độ nhưng buộc phải có **snapshot, pending, xác nhận server và rollback theo đúng phạm vi**.

Trong Angular, Signals phù hợp cho state đồng bộ và derived UI, RxJS/`HttpClient` đảm nhiệm công việc bất đồng bộ; NgRx Store hoặc SignalStore có thể áp dụng cùng quy tắc khi feature lớn hơn. Điều cần bảo vệ qua mọi công nghệ là **dữ liệu đúng, request không trùng vô ích, callback cũ không phá state mới, và lỗi được xử lý có thể kiểm chứng bằng test**.

**Tài liệu tham khảo:**

- [Angular — Signals](https://angular.dev/guide/signals)
- [Angular — RxJS interop with Signals](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests)
- [Angular — Test requests](https://angular.dev/guide/http/testing)
- [Angular — Dependency injection](https://angular.dev/guide/di)
- [NgRx — Entity](https://ngrx.io/guide/entity)
- [NgRx — Store](https://ngrx.io/guide/store)
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)

