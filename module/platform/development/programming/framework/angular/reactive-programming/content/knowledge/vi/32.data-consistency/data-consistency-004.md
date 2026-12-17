# Xử lý nhiều thao tác ghi trên cùng thực thể

Một người dùng mở màn hình chi tiết nhiệm vụ trong Angular. Họ đổi tiêu đề, bấm **Lưu**, rồi lập tức đánh dấu **Hoàn thành**. Trong lúc đó, một thành viên khác cũng sửa cùng nhiệm vụ từ tab hoặc máy tính khác. Nếu ứng dụng gửi nhiều HTTP PATCH thiếu kiểm soát, phản hồi có thể về không theo thứ tự gửi và bản cập nhật cũ có thể ghi đè bản cập nhật mới. Nếu ứng dụng chỉ dùng `switchMap` để “hủy request cũ”, backend vẫn có thể đã lưu cả hai request. Nếu ứng dụng cập nhật UI lạc quan nhưng rollback không xét đúng operation, một lỗi của thao tác A còn có thể làm mất kết quả thành công của thao tác B.

**Mục tiêu của bài này** là thiết kế một luồng ghi có **ngữ nghĩa tuần tự/xung đột rõ ràng** cho từng thực thể, vừa bảo vệ UI Angular khỏi callback lỗi thời, vừa yêu cầu backend thực thi điều kiện cập nhật nguyên tử. Đây là bài **“Xử lý nhiều thao tác ghi trên cùng thực thể”**, thuộc chương **Nhất quán dữ liệu** trong mô-đun **ANGULAR_REACTIVE_PROGRAMMING** — tổ chức trạng thái và luồng sự kiện bằng Signals, RxJS và NgRx; phối hợp dữ liệu đồng bộ/bất đồng bộ, quản lý subscription, hủy lượt yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Sau bài học, bạn có thể:

- Nhận diện **lost update**, **stale response**, **double submit**, **write skew** và khác biệt giữa chúng.
- Đặt hợp đồng cập nhật thực thể bằng `expectedVersion` hoặc HTTP `If-Match`/ETag với kiểm tra **nguyên tử ở backend**.
- Phân biệt **entity ID**, **request/operation ID**, **server version**, **auth/session epoch** và **idempotency key**.
- Chọn `concatMap`, `exhaustMap`, `mergeMap`, `switchMap` đúng loại ghi và phạm vi mà chúng thực sự kiểm soát.
- Thiết kế trạng thái `confirmed`, `draft`, `pending`, `error/conflict`; biết khi nào dùng optimistic overlay.
- Cài đặt một ví dụ Angular NgRx SignalStore + RxJS tuần tự hóa thao tác ghi cho **một task editor**.
- Mở rộng chính sách sang NgRx Store/Effects, nhiều thực thể và nhiều consumer mà không tạo “global queue” vô tình.
- Xử lý HTTP 409/412, refresh/rebase/merge, đổi phiên người dùng và Promise trả muộn.
- Viết test chứng minh thao tác B chỉ gửi sau A, version được nâng đúng, conflict không bị “nuốt” và UI không bị response cũ ghi đè.

## 1. Một thực thể, nhiều thao tác ghi: vấn đề thực tế

Giả sử server đang lưu:

~~~json
{
  "id": "task-42",
  "title": "Thiết kế bộ lọc",
  "done": false,
  "version": 7
}
~~~

Hai thay đổi có ý nghĩa khác nhau:

- **A:** đổi `title` thành `"Thiết kế bộ lọc nâng cao"`.
- **B:** đổi `done` thành `true`.

Người dùng thường mong đợi kết quả cuối: **title mới** và **done=true**. Nhưng mong muốn đó không tự bảo đảm nếu gửi đồng thời hai yêu cầu PUT chứa **toàn bộ bản ghi cũ**.

~~~text
t=0    UI đọc {title:"Thiết kế bộ lọc", done:false, version:7}

t=10   Request A gửi PUT {
         title:"Thiết kế bộ lọc nâng cao", done:false
       }
t=20   Request B gửi PUT {
         title:"Thiết kế bộ lọc", done:true
       }

t=100  Server xử lý A -> title mới, done:false
t=150  Server xử lý B -> title cũ, done:true
Kết quả: thay đổi title của A bị mất.
~~~

Đó là **lost update**: một write dựa trên snapshot cũ ghi đè phần thay đổi của write khác. Ngay cả khi hai client sửa các field khác nhau, cách gửi **full replacement** cũng có thể làm mất cập nhật nếu không có điều kiện version.

Ngược lại, nếu cả hai yêu cầu gửi **PATCH chỉ trường đã thay** và backend cập nhật trường đúng cách, A/B có thể cùng tồn tại khi các trường độc lập. Nhưng **PATCH không tự giải quyết mọi xung đột**: hai yêu cầu cùng sửa title vẫn tranh nhau; một nghiệp vụ có quy tắc tổng hợp giữa các field có thể đòi transaction/version ngay cả khi field khác nhau.

### Ba loại “thứ tự” cần phân biệt

| Thứ tự | Ai kiểm soát? | Điều được bảo đảm |
|---|---|---|
| Người dùng phát ý định A rồi B | Component/command boundary | Chỉ biết thứ tự sự kiện UI |
| Client gửi HTTP A rồi B | RxJS/HTTP caller | Thứ tự gửi ở một client, **chưa chắc** thứ tự commit server |
| Server commit A rồi B nếu version hợp lệ | Backend transaction/conditional update | Tính đúng của dữ liệu server theo quy tắc concurrency |

**RxJS chỉ điều phối ở client**. Một client A khác, tab khác, service worker hoặc worker backend vẫn có thể sửa cùng task. Vì vậy một hàng đợi `concatMap` ở browser không thay cho kiểm tra tranh chấp nguyên tử ở server.

## 2. Ngữ nghĩa nhất quán cần xác định trước khi chọn toán tử

Không phải hệ thống nào cũng cần hoặc nên “last write wins”. Hãy hỏi:

1. Hai thao tác ghi có **thể hoán đổi thứ tự** mà vẫn ra cùng kết quả không?
2. Mỗi thao tác có **phải dựa trên phiên bản đã đọc** hay có thể độc lập?
3. Xung đột được **từ chối** hay có thể tự merge an toàn?
4. Backend có thể **idempotent** khi retry mạng không?
5. Khi mất mạng sau khi gửi, client có biết chắc thao tác đã commit không?
6. Có cần hiển thị **dự đoán optimistic** hay chỉ hiển thị dữ liệu server đã xác nhận?
7. Phạm vi chỉ một editor, một tab, một entity, một người dùng hay toàn hệ thống?

Ví dụ:

| Nghiệp vụ | Chính sách thường thích hợp | Rủi ro nếu chọn sai |
|---|---|---|
| Đổi title task | Conditional PATCH theo version, báo conflict nếu cạnh tranh | Title mới bị bản cũ ghi đè |
| Toggle `done` | Gửi **giá trị mong muốn** `done:true/false` thay vì “đảo trạng thái” tùy ý | Retry toggle có thể đảo hai lần |
| Tăng bộ đếm lượt xem | Server atomic increment hoặc event idempotent | Read-modify-write làm mất increment |
| Gửi bình luận | Command ID/idempotency, thứ tự theo server | Retry có thể tạo bình luận trùng |
| Lưu bản nháp | Debounce/coalesce và version policy | Lưu bản nháp cũ đè bản mới |
| Chuyển tiền/tạo đơn | Server transaction + idempotency + reconciliation | Hủy subscription bị hiểu là rollback |
| Sắp xếp thủ công nhiều task | Command reorder có version của collection | Hai người sắp xếp làm trật thứ tự của nhau |
| Sửa trường độc lập theo patch | Có thể merge field-level nếu hợp đồng cho phép | Hai field nhìn độc lập nhưng invariant kết hợp bị phá |

**Quy tắc nền:** đừng suy “đã tuần tự ở client” tức là “không bao giờ có conflict trên server”; đừng suy “server ghi thành công” tức là “kết quả callback ấy vẫn thuộc màn hình/phiên hiện hành”.

## 3. Năm định danh hay bị nhầm khi quản lý thao tác ghi

~~~typescript
interface WriteContext {
  readonly entityId: string;       // task-42
  readonly operationId: string;    // op-a, op-b
  readonly expectedVersion: number;// 7, sau thành công -> 8
  readonly sessionEpoch: number;   // phiên client đã xác minh
  readonly idempotencyKey: string; // key nghiệp vụ nếu API hỗ trợ
}
~~~

| Trường | Mục đích | Không dùng thay thế cho |
|---|---|---|
| `entityId` | Chọn thực thể cần ghi | Operation ID hoặc auth |
| `operationId` | Ghép request, callback, optimistic overlay và lịch sử retry | Server entity version |
| `expectedVersion` | Điều kiện concurrency: chỉ sửa nếu bản server còn đúng revision | Xác thực quyền truy cập |
| `sessionEpoch` | Ngăn callback của phiên cũ commit vào state phiên mới | Backend auth |
| `idempotencyKey` | Retry cùng một **command nghiệp vụ** mà không tạo tác dụng kép nếu server hỗ trợ | Version/concurrency conflict detection |

`operationId` có thể sinh ở command boundary bằng một ID generator. **Không sinh trong reducer** vì reducer phải là hàm thuần. `expectedVersion` phải đến từ dữ liệu server đã xác nhận (hoặc optimistic concurrency protocol được định nghĩa rõ). `sessionEpoch` nên do auth coordinator cập nhật, không lấy từ input do user tự gõ.

Một điểm quan trọng: **version có thể là số tăng dần hoặc opaque ETag**. Nếu backend dùng ETag, client không được tự tạo ETag từ `Date.now()` hoặc `version++`; phải dùng token server trả. Hai hợp đồng có thể tương đương về mục tiêu nhưng khác wire format.

## 4. Cần chống xung đột ở backend bằng cập nhật có điều kiện

Một API giả định:

~~~http
PATCH /api/tasks/task-42
Content-Type: application/json

{
  "changes": {
    "title": "Thiết kế bộ lọc nâng cao"
  },
  "expectedVersion": 7
}
~~~

Backend phải làm **atomic compare-and-swap** trong cùng transaction: đọc/so điều kiện version và ghi row mới **như một thao tác không cho write khác chen vào khoảng giữa**.

~~~sql
-- Pseudocode SQL: API đã validate changes, auth, domain rules.
UPDATE tasks
SET title = :new_title,
    version = version + 1
WHERE id = :task_id
  AND workspace_id = :workspace_id
  AND version = :expected_version
RETURNING id, title, done, version;
~~~

Nếu không update được row nào, backend phải phân biệt “không tồn tại/không có quyền” với “version conflict” theo security policy, rồi trả kết quả thích hợp. Nó **không** được âm thầm coi `0 rows affected` là success. Với một update hợp lệ, server trả **bản ghi canonical mới** và version mới.

Cơ chế này bảo vệ **nhiều client cùng lúc**, không riêng một tab. Nếu cùng expectedVersion 7 có hai request tranh chấp, chỉ một request thắng và tăng version lên 8; request kia bị từ chối, thay vì ghi đè lên version 8.

### HTTP If-Match và ETag

Khi API dùng HTTP conditional requests:

~~~http
GET /api/tasks/task-42
ETag: "task42-rev7"

PATCH /api/tasks/task-42
If-Match: "task42-rev7"
Content-Type: application/merge-patch+json

{"title":"Thiết kế bộ lọc nâng cao"}
~~~

ETag là một **validator do server cung cấp**, thường có dấu ngoặc kép trong wire format. Client gửi **nguyên giá trị** qua `If-Match` khi được API hỗ trợ. Nếu precondition sai, HTTP **412 Precondition Failed** thường được sử dụng; HTTP **428 Precondition Required** có thể dùng khi server yêu cầu điều kiện mà client không gửi. Một API dùng `expectedVersion` trong body có thể chọn **409 Conflict** theo contract. Không viết client dựa trên giả định “mọi API đều trả 409”, hãy chuẩn hóa error theo hợp đồng thực tế.

**Đừng tự biến `version=7` thành ETag `"7"`** nếu server không cam kết như vậy. ETag có thể là token opaque, có thể phản ánh nhiều field; ETag yếu và mạnh cũng có khác biệt khi làm `If-Match`. Trong ví dụ lập trình phía sau, ta chọn body `expectedVersion` để đơn giản hóa.

## 5. Ba trạng thái khác nhau: bản server, bản nháp và thao tác đang chờ

Một editor có thể cần:

~~~typescript
interface Task {
  readonly id: string;
  readonly title: string;
  readonly done: boolean;
  readonly version: number;
}

interface TaskChanges {
  readonly title?: string;
  readonly done?: boolean;
}

interface PendingSave {
  readonly operationId: string;
  readonly expectedVersion: number;
  readonly changes: TaskChanges;
}

interface EditorState {
  readonly confirmed: Task | null;
  readonly draft: TaskChanges;
  readonly pending: PendingSave | null;
  readonly status: 'idle' | 'ready' | 'saving'
    | 'conflict' | 'error';
}
~~~

- **Confirmed:** dữ liệu canonical cuối cùng mà client biết server đã xác nhận.
- **Draft:** thay đổi chưa commit do user chỉnh trong form; không nhất thiết giống server.
- **Pending:** lệnh đã được gửi/đang đợi kết quả hoặc đang nằm trong queue; không phải thành công.
- **Conflict:** server từ chối vì version cũ; người dùng có thể cần xem phiên bản hiện tại và quyết định merge.
- **Optimistic projection:** UI có thể tạm trình bày confirmed + pending/draft, nhưng phải ghi rõ đây là giá trị dự đoán.

~~~mermaid
flowchart LR
  C["Confirmed v7"] --> D["Draft hoặc intent A"]
  D --> P["Pending A: expected v7"]
  P -->|server success v8| C2["Confirmed v8"]
  P -->|409 / 412| X["Conflict, không ghi đè v8"]
  P -->|network ambiguous| U["Unknown / cần reconcile"]
  C2 --> N["Intent B: expected v8"]
  N --> P2["Pending B"]
~~~

Không cập nhật `confirmed.version` thành 8 ngay khi bấm Save nếu server chưa xác nhận, trừ khi một optimistic protocol đã xác định cách giữ **baseVersion, operation order, rollback/rebase**. **Pending không phải committed**.

### Bản nháp cần được tách khỏi “save cùng field” đến muộn

Nếu người dùng sửa title thành A, bấm Save, rồi trong lúc A đang gửi họ tiếp tục gõ title B, callback success của A không được **ép FormControl về A** và làm mất chữ B mới gõ. Vì vậy các app nhập liệu thường cần `draftRevision`/`editEpoch` hoặc so khớp giá trị tại thời điểm save trước khi đồng bộ form từ server.

**Trong bài**, ta sẽ cài một *command processor* cho một task, nhận các `TaskChanges` được tạo tại thời điểm bấm Save. Form draft riêng có thể thay đổi tiếp mà không bị callback tự ý ghi đè. Phần mở rộng về optimistic overlay và FormControl sẽ ở các mục sau.

## 6. Chọn flattening operator theo **ý nghĩa của write**

RxJS có bốn toán tử thường được cân nhắc khi một stream phát nhiều ý định và mỗi ý định tạo một Observable HTTP:

| Toán tử | Hành vi khi A đang chạy và B đến | Có phù hợp với write? |
|---|---|---|
| `concatMap` | **Xếp B chờ** A hoàn tất, rồi mới subscribe B | Hợp lý khi cần ghi tuần tự; phải dùng **version mới** cho B |
| `exhaustMap` | **Bị bỏ B** cho tới khi A xong | Hợp lý với double-submit mà thao tác B thực sự không được nhận |
| `mergeMap` | Cho A, B chạy đồng thời; phản hồi/commit có thể khác thứ tự | Hợp khi các ghi **độc lập**; nguy hiểm với cùng entity không có concurrency control |
| `switchMap` | Unsubscribe inner A, chỉ theo dõi B | Hợp với GET latest-only, **không tự rollback mutation A đã gửi** |

### 6.1. concatMap: tuần tự trong **một subscription**, không phải toàn hệ thống

~~~typescript
import { concatMap } from 'rxjs';

saveIntents$.pipe(
  concatMap((intent) =>
    api.save(intent)
  )
).subscribe();
~~~

Đây là mẫu rất sơ lược. Nếu mỗi `intent` chụp `expectedVersion=7` lúc click, dù B được gửi **sau** A, B vẫn mang baseVersion 7, nên server có thể trả conflict sau khi A đã tăng version 8.

**Điều cần thêm:** tại **thời điểm inner của B bắt đầu**, lấy version đã xác nhận từ A, rồi mới xây HTTP B. Nếu A thất bại/conflict, không tự giả định A đã hoàn tất và cứ gửi B với dữ liệu cũ. Nên có policy **dừng queue, báo conflict, reconcile**, hoặc tự rebase khi nghiệp vụ cho phép.

### 6.2. exhaustMap: phải đồng bộ với state/UI

~~~typescript
saveClicks$.pipe(
  exhaustMap(() => api.submitOnce())
);
~~~

Nếu B bị `exhaustMap` bỏ, UI không được đánh dấu “đang lưu B” rồi chờ mãi. Command boundary hoặc reducer phải **không nhận B là pending** nếu policy là chỉ cho một thao tác tại một thời điểm. Phù hợp nút Submit một lần; thường **không phù hợp** với người dùng liên tục cập nhật title/done vì ý định B sẽ mất.

### 6.3. mergeMap: song song không đồng nghĩa an toàn

Hai write cùng task chạy qua `mergeMap` có thể commit theo thứ tự khác lúc click. Ngay cả khi mỗi callback UI có operation ID, server vẫn cần version/transaction. `mergeMap` có thể rất hợp khi ghi **hai entity độc lập** và backend xác nhận chúng không có invariant liên quan.

### 6.4. switchMap cho mutation là bẫy phổ biến

~~~text
A: PATCH task-42 title="A" được gửi
B: PATCH task-42 title="B" đến
switchMap unsubscribe A ở client
Server vẫn có thể commit A sau B.
UI chỉ nhận callback B, nhưng bản server cuối có thể là A.
~~~

Không mô tả `switchMap` là “hủy ghi cũ trên server”. Nó chỉ đổi subscription. Với mutation cần **server version/CAS, idempotency và kết quả được xác nhận**. Nếu phải chỉ lưu bản nháp mới nhất, có thể debounce **trước khi gửi** và xây protocol autosave có version/serialization/coalescing; không áp switchMap vào POST rồi xem là xong.

## 7. Chọn phạm vi hàng đợi: một editor hay nhiều thực thể?

Một `concatMap` duy nhất trong **root Effect** sẽ tuần tự hóa **mọi** entity cùng đi qua pipeline:

~~~text
Task A: save a1 ---> 2 giây
Task B: save b1 ----> phải đợi A dù không liên quan
Task C: save c1 ----> phải đợi B
~~~

Đó có thể là chính sách phù hợp cho một quy trình tuần tự toàn cục, nhưng thường không cần đối với các task độc lập.

Các phương án:

1. **Một editor = một SignalStore được provide tại component**, quản lý đúng một task. Một `concatMap` của instance ấy chỉ tuần tự hóa write trong editor đó. Đây là ví dụ triển khai chính trong bài.
2. **Root store, queue theo entity ID:** xây executor có per-entity queue, cho phép task A và B chạy song song nhưng a1/a2 cùng A được tuần tự. Cần lifecycle của từng queue, giới hạn tài nguyên, identity, logout và cleanup.
3. **Single write in-flight cho mỗi entity:** dùng `exhaustMap`/busy gate khi nghiệp vụ muốn **không nhận** thao tác thứ hai.
4. **Coalescing draft updates:** chỉ giữ phiên bản draft mới nhất **chưa gửi** trong queue; không xóa một server write đã phát và tưởng nó chưa commit.

NgRx `groupBy(entityId)` kết hợp `concatMap` trong từng group là một lựa chọn nâng cao, **nhưng có rủi ro group lâu sống/cached group tăng vô hạn** nếu không thiết kế `duration`/eviction và scope teardown. Không giới thiệu nó như một “one-liner chắc chắn đúng” cho root application.

## 8. Hợp đồng mẫu: Task Editor lưu tuần tự, server kiểm tra version

Ta xây một **component-scoped NgRx SignalStore** chuyên xử lý **một task đang mở**. Đây là một workflow xác định:

- Backend trả `TaskRecord` gồm `id/title/done/version`.
- Mỗi Save gửi **field changes** và `expectedVersion`.
- Server cập nhật bằng conditional write nguyên tử rồi trả `TaskRecord` canonical với version mới.
- Nếu khác version, server trả HTTP 409 (theo contract của API ví dụ).
- Cùng editor: **lệnh A hoàn tất trước khi bắt đầu gửi B**; nếu A conflict/error, queue **không tự gửi B** trên base đã nghi ngờ.
- Đổi task hoặc phiên: reset state, cancel subscription còn pending, vô hiệu hóa mọi intent đã xếp hàng của context trước.
- Không tự giữ một optimistic copy trong state canonical. UI có thể dùng form draft riêng.

### 8.1. Model và interface API

~~~typescript
// task-edit.models.ts
export interface TaskRecord {
  readonly id: string;
  readonly title: string;
  readonly done: boolean;
  readonly version: number;
}

export interface TaskChanges {
  readonly title?: string;
  readonly done?: boolean;
}

export interface EditorScope {
  readonly taskId: string;
  readonly tenantId: string;
  readonly userId: string;
  readonly sessionEpoch: number;
}

export type SaveState =
  | 'idle'
  | 'ready'
  | 'saving'
  | 'conflict'
  | 'error';

export interface TaskEditorState {
  readonly scope: EditorScope | null;
  readonly confirmed: TaskRecord | null;
  readonly status: SaveState;
  readonly activeOperationId: string | null;
  readonly errorMessage: string | null;
}

export const initialTaskEditorState: TaskEditorState = {
  scope: null,
  confirmed: null,
  status: 'idle',
  activeOperationId: null,
  errorMessage: null,
};

export interface SaveIntent {
  readonly contextToken: number;
  readonly operationId: string;
  readonly scope: EditorScope;
  readonly changes: TaskChanges;
}
~~~

**Ngữ nghĩa của trạng thái:** `confirmed` luôn đến từ snapshot được backend chấp nhận; `status='conflict'` nghĩa là phải lấy dữ liệu mới/giải quyết xung đột trước khi tự động gửi tiếp. Trong ví dụ, trạng thái `error` cũng chặn queue tự chạy tiếp do request có thể đã commit nhưng mất response.

### 8.2. API service minh họa

~~~typescript
// task-api.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { TaskChanges, TaskRecord } from './task-edit.models';

@Injectable({ providedIn: 'root' })
export class TaskApi {
  private readonly http = inject(HttpClient);

  update(
    tenantId: string,
    taskId: string,
    changes: TaskChanges,
    expectedVersion: number,
  ): Observable<TaskRecord> {
    const url = '/api/tenants/'
      + encodeURIComponent(tenantId)
      + '/tasks/'
      + encodeURIComponent(taskId);

    return this.http.patch<TaskRecord>(url, {
      changes,
      expectedVersion,
    });
  }

  get(tenantId: string, taskId: string): Observable<TaskRecord> {
    const url = '/api/tenants/'
      + encodeURIComponent(tenantId)
      + '/tasks/'
      + encodeURIComponent(taskId);

    return this.http.get<TaskRecord>(url);
  }
}
~~~

`HttpClient.patch<TaskRecord>` chỉ gắn **kiểu TypeScript**, không tự validate response JSON runtime. Production nên parse/validate `unknown` theo schema API (ID, version, title/done, tenant) trước khi cập nhật `confirmed`. Backend phải kiểm tra auth/tenant từ credential; tham số tenant trong URL **không phải bằng chứng quyền truy cập**.

### 8.3. Vì sao body dùng expectedVersion thay cho If-Match?

Để người học nhìn rõ số version trong test. Nếu backend công bố ETag, `TaskApi.update` có thể dùng `HttpHeaders({ 'If-Match': etag })` với token do GET trả, và map HTTP 412 thành conflict. Hai cách cùng hướng tới conditional update; không gửi cả hai tùy tiện nếu backend không có hợp đồng thống nhất.

## 9. SignalStore: tách queue của một editor khỏi state canonical

Mỗi instance `TaskEditorStore` nhận intents và giữ một queue RxJS. Ta dùng `rxMethod` và `concatMap`; ở mỗi lượt **bắt đầu inner HTTP**, mới đọc `store.confirmed().version` để có phiên bản được server xác nhận gần nhất.

~~~typescript
// task-editor.store.ts — ví dụ một editor/instance hoàn chỉnh
import { inject } from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { EMPTY, Subject, concatMap, map, pipe, takeUntil } from 'rxjs';
import {
  patchState,
  signalStore,
  withHooks,
  withMethods,
  withState,
} from '@ngrx/signals';
import { rxMethod } from '@ngrx/signals/rxjs-interop';
import { tapResponse } from '@ngrx/operators';
import {
  EditorScope,
  TaskChanges,
  TaskEditorState,
  TaskRecord,
  SaveIntent,
  initialTaskEditorState,
} from './task-edit.models';
import { TaskApi } from './task-api.service';

function sameScope(
  a: EditorScope | null,
  b: EditorScope,
): boolean {
  return a !== null
    && a.taskId === b.taskId
    && a.tenantId === b.tenantId
    && a.userId === b.userId
    && a.sessionEpoch === b.sessionEpoch;
}

function isValidConfirmed(
  response: TaskRecord,
  expectedId: string,
  previousVersion: number,
): boolean {
  return response.id === expectedId
    && Number.isSafeInteger(response.version)
    && response.version > previousVersion
    && typeof response.title === 'string'
    && typeof response.done === 'boolean';
}

export const TaskEditorStore = signalStore(
  withState<TaskEditorState>(initialTaskEditorState),

  withMethods((store, api = inject(TaskApi)) => {
    // Một store instance tương ứng một editor.
    const contextChanged$ = new Subject<void>();
    let contextToken = 0;
    let operationCounter = 0;
    let disposed = false;

    const isCurrent = (intent: SaveIntent): boolean =>
      !disposed
      && intent.contextToken === contextToken
      && sameScope(store.scope(), intent.scope);

    const processWrite = rxMethod<SaveIntent>(
      pipe(
        concatMap((intent) => {
          const confirmed = store.confirmed();

          // Những lệnh của phiên/editor cũ bị bỏ qua.
          // Sau conflict/error, KHÔNG gửi lệnh kế tiếp mù quáng.
          if (
            !isCurrent(intent)
            || !confirmed
            || confirmed.id !== intent.scope.taskId
            || store.status() !== 'ready'
          ) {
            return EMPTY;
          }

          const baseVersion = confirmed.version;

          patchState(store, {
            status: 'saving',
            activeOperationId: intent.operationId,
            errorMessage: null,
          });

          return api.update(
            intent.scope.tenantId,
            intent.scope.taskId,
            intent.changes,
            baseVersion,
          ).pipe(
            map((serverTask) => {
              if (!isValidConfirmed(
                serverTask,
                intent.scope.taskId,
                baseVersion
              )) {
                throw new Error('Invalid server confirmation');
              }
              return serverTask;
            }),
            tapResponse({
              next: (serverTask) => {
                if (
                  !isCurrent(intent)
                  || store.activeOperationId() !== intent.operationId
                ) {
                  return;
                }

                patchState(store, {
                  confirmed: serverTask,
                  status: 'ready',
                  activeOperationId: null,
                  errorMessage: null,
                });
              },

              error: (error: unknown) => {
                if (
                  !isCurrent(intent)
                  || store.activeOperationId() !== intent.operationId
                ) {
                  return;
                }

                const conflict =
                  error instanceof HttpErrorResponse
                  && (error.status === 409 || error.status === 412);

                patchState(store, {
                  status: conflict ? 'conflict' : 'error',
                  activeOperationId: null,
                  errorMessage: conflict
                    ? 'Thực thể đã thay đổi ở nơi khác.'
                    : 'Chưa xác nhận được kết quả lưu.',
                });
              },
            }),
            // Scope đổi/hủy editor: ngừng theo dõi HTTP pending.
            takeUntil(contextChanged$),
          );
        })
      )
    );

    return {
      openTask(scope: EditorScope, task: TaskRecord): void {
        if (disposed) return;
        if (
          task.id !== scope.taskId
          || !Number.isSafeInteger(task.version)
          || task.version < 0
        ) {
          throw new Error('Invalid initial task snapshot');
        }

        // Ngay cả khi mở lại cùng task/phiên, context mới
        // cũng vô hiệu hóa intents/callbacks của lần trước.
        contextToken += 1;
        contextChanged$.next();
        patchState(store, {
          scope,
          confirmed: task,
          status: 'ready',
          activeOperationId: null,
          errorMessage: null,
        });
      },

      save(changes: TaskChanges): string | null {
        const scope = store.scope();
        const current = store.confirmed();
        const status = store.status();

        if (
          disposed || !scope || !current
          || (status !== 'ready' && status !== 'saving')
          || (changes.title === undefined
              && changes.done === undefined)
        ) {
          return null;
        }

        // ID này chỉ dùng để ghép callback trong editor.
        // Không mặc định đủ unique làm server idempotency key.
        const operationId = 'task-edit-' + (++operationCounter);

        processWrite({
          contextToken,
          operationId,
          scope,
          changes: { ...changes },
        });
        return operationId;
      },

      close(): void {
        if (disposed) return;
        contextToken += 1;
        contextChanged$.next();
        patchState(store, initialTaskEditorState);
      },

      dispose(): void {
        if (disposed) return;
        disposed = true;
        contextToken += 1;
        contextChanged$.next();
        contextChanged$.complete();
      },
    };
  }),

  withHooks({
    onDestroy(store) {
      store.dispose();
    },
  })
);
~~~

**Ý nghĩa của các guard:**

- `contextToken` là thế hệ của **một lần mở editor**, giúp bỏ intent cũ khi mở lại cùng entity/tenant/session.
- `operationId` ghép callback với lượt ghi hiện hành trong editor.
- `store.confirmed().version` được đọc **lúc bắt đầu inner**, không chụp sẵn cho mọi lệnh từ lúc click.
- `status==='ready'` trước khi bắt đầu write làm queue dừng xử lý command tiếp nếu write trước bị conflict/error; theo chính sách ví dụ, command kế tiếp bị **bỏ** và phải được người dùng gửi lại sau reconcile.
- `takeUntil(contextChanged$)` unsubscribe HTTP đang chạy khi editor đổi context; callback `next/error` vẫn guard để phòng kết quả đến từ nguồn khác không tuân thủ teardown.
- `rxMethod` quản lý subscription pipeline theo lifecycle của injection owner trên các phiên bản hỗ trợ. `withHooks.onDestroy` phía sau dùng để giải phóng `Subject` và vô hiệu hóa context rõ ràng.

**Đây là một editor store hoàn chỉnh về luồng ghi**: `openTask` nhận snapshot đã được backend xác nhận, `save` xếp intent vào queue, `close` vô hiệu hóa mọi lệnh của context cũ, còn `onDestroy` gọi `dispose`. Cần bổ sung import/providers và kiểm tra schema/auth đúng môi trường ứng dụng trước khi đưa vào production.

## 10. Cách dùng editor store trong Angular Reactive Forms

Component chỉ giữ **bản nháp UI**; SignalStore chịu trách nhiệm xếp lệnh ghi, đọc version và hiển thị confirmed data. Ứng dụng thật nên tải snapshot từ API/query service có scope rõ rồi chuyển vào `openTask`, thay vì cho component tự bịa version.

~~~typescript
// task-editor.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  Input,
  OnChanges,
  SimpleChanges,
  inject,
} from '@angular/core';
import {
  FormControl,
  FormGroup,
  ReactiveFormsModule,
} from '@angular/forms';
import { TaskEditorStore } from './task-editor.store';
import {
  EditorScope,
  TaskRecord,
} from './task-edit.models';

@Component({
  selector: 'app-task-editor',
  standalone: true,
  imports: [ReactiveFormsModule],
  providers: [TaskEditorStore],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <form [formGroup]="form" (ngSubmit)="saveTitle()">
      <label>
        Tiêu đề:
        <input formControlName="title" />
      </label>
      <button type="submit" [disabled]="!form.valid">
        Yêu cầu lưu tiêu đề
      </button>
    </form>

    <label>
      <input
        type="checkbox"
        [formControl]="form.controls.done"
      />
      Đã hoàn thành
    </label>
    <button type="button" (click)="saveDone()">
      Yêu cầu lưu trạng thái
    </button>

    @switch (store.status()) {
      @case ('idle') {
        <p>Chưa mở nhiệm vụ.</p>
      }
      @case ('saving') {
        <p role="status">
          Có thao tác đang gửi; các yêu cầu tiếp theo
          có thể đang chờ trong queue.
        </p>
      }
      @case ('conflict') {
        <p role="alert">
          Nhiệm vụ đã được sửa ở nơi khác.
          Hãy tải bản mới và xử lý xung đột.
        </p>
      }
      @case ('error') {
        <p role="alert">
          Chưa thể xác nhận kết quả lưu.
          Hãy đối chiếu lại với máy chủ.
        </p>
      }
    }

    @if (store.confirmed(); as task) {
      <p>
        Phiên bản đã xác nhận: {{ task.version }}.
        Trạng thái server: {{ task.done ? 'Xong' : 'Chưa xong' }}.
      </p>
    }
  `,
})
export class TaskEditorComponent implements OnChanges {
  readonly store = inject(TaskEditorStore);

  @Input({ required: true }) scope!: EditorScope;
  @Input({ required: true }) taskSnapshot!: TaskRecord;

  readonly form = new FormGroup({
    title: new FormControl('', {
      nonNullable: true,
    }),
    done: new FormControl(false, {
      nonNullable: true,
    }),
  });

  ngOnChanges(changes: SimpleChanges): void {
    // Cha chỉ truyền snapshot cho context mới hoặc
    // sau khi đã resolve/reconcile với server.
    if (
      changes['scope']
      || changes['taskSnapshot']
    ) {
      this.store.openTask(this.scope, this.taskSnapshot);
      this.form.setValue({
        title: this.taskSnapshot.title,
        done: this.taskSnapshot.done,
      }, { emitEvent: false });
    }
  }

  saveTitle(): void {
    this.store.save({
      title: this.form.controls.title.value,
    });
  }

  saveDone(): void {
    this.store.save({
      done: this.form.controls.done.value,
    });
  }
}
~~~

### 10.1. Form draft không được tự động reset theo mọi response

Nếu có Angular `effect` đọc `store.confirmed()` và `form.setValue(...)` mỗi khi server response mới về, người dùng đang sửa tiêu đề B trong form có thể bị một callback success của thao tác A đặt lại title A. Trong mẫu này, form chỉ được hydrat hóa khi **input snapshot/context thay đổi có chủ đích**. Callback `SaveSucceeded` **không tự sửa form**.

Một ứng dụng cho phép Refresh từ server trong khi form đang dirty cần chính sách “giữ draft”, “hỏi xác nhận”, hoặc “merge thông minh” dựa trên `baseSnapshot/draftRevision`. Không trộn với automatic form-to-Store mirroring.

### 10.2. Queue có thể nhận nhiều ý định, nhưng UI cần báo rõ

`save` trả operation ID khi intent đã được tiếp nhận vào pipeline, **không phải bằng chứng đã lưu**. Ví dụ status chỉ nói “đang gửi” cho một operation; nếu muốn UX chính xác cho 3 thao tác đang chờ, nên mở rộng state thêm `queuedCount` hoặc `queuedOperations` với trạng thái `queued/inFlight/confirmed/failed/dropped`.

Trong bài, nếu A conflict, B đã xếp hàng **sẽ không tự gửi**. Bản nháp vẫn nằm trong form để người dùng quyết định sau khi reconcile, nhưng UI nên thông báo rõ các thay đổi chưa lưu. Không âm thầm hiện thông báo “Đã lưu B” khi B chưa từng đến backend.

### 10.3. Input taskSnapshot phải có lifecycle ổn định

Nếu cha cứ tạo một object `{...task}` mới rồi truyền vào `taskSnapshot` ở mỗi lần change detection, `ngOnChanges` có thể gọi `openTask` và **cancel request đang chạy** ngoài ý muốn. Parent nên chỉ truyền snapshot có ý nghĩa khi task/scope đổi hoặc khi user chủ động refresh/reconcile. Trong app dùng router, có thể chuyển logic setup sang `setContext(...)` rõ thay vì dựa trên object reference của input.

## 11. Phân loại kết quả HTTP và chính sách sau failure

Một hệ thống ghi có version không nên gom mọi lỗi thành “vui lòng thử lại”. Bởi cùng cách retry có thể an toàn với GET nhưng không với một lệnh tạo tác dụng kép.

| Kết quả | Điều client có thể kết luận | Hướng xử lý |
|---|---|---|
| HTTP 200 + TaskRecord mới hợp lệ | Server đã xác nhận cập nhật theo contract | Update confirmed và version; xử lý intent kế |
| HTTP 204 theo contract riêng | Server nhận success, nhưng không có bản record | Có thể cần GET để biết version mới trước B |
| HTTP 409/412 | Base version/precondition không còn thỏa | Dừng auto queue; fetch canonical mới và resolve conflict |
| HTTP 428 | Request thiếu precondition mà server yêu cầu | Sửa contract client, không retry vô điều kiện |
| HTTP 400/422 | Payload/domain validation không đạt | Giữ draft, hiển thị lỗi field/domain |
| HTTP 401/403 | Không xác thực/không có quyền | Ngừng write theo session; auth flow, không retry mù |
| HTTP 404 | Không tìm thấy trong scope, hoặc policy ẩn tài nguyên | Không tự tái tạo entity; theo hợp đồng backend |
| HTTP 429/503 | Quá tải hoặc tạm lỗi | Có thể retry hạn chế, nhưng phải xét ambiguity/idempotency |
| Network timeout/mất kết nối | **Không biết chắc** server có commit không | Query lại entity/operation status trước khi tự gửi lại |
| Response version không tăng/ID không khớp | Server contract/data sai, hoặc endpoint khác semantics | Không cập nhật confirmed; báo lỗi và điều tra |

**Nhấn mạnh:** đoạn `tapResponse` ở mục 9 phân 409/412 thành `conflict` và các lỗi còn lại thành `error` để giữ ví dụ gọn. Production nên có typed failure codes như `validation`, `unauthorized`, `notFound`, `temporary` và `unknownOutcome`, không ép mọi vấn đề thành một toast duy nhất.

### 11.1. Reconcile sau conflict

Giả sử local A muốn title mới nhưng backend đã lên version 8 vì người khác đổi `done`. Một quy trình an toàn:

1. **Dừng auto queue** của task đó.
2. GET task hiện hành từ server, nhận `TaskRecord v8`.
3. So **base snapshot v7**, **local draft** và **remote v8**.
4. Nếu các trường sửa không xung đột và nghiệp vụ cho phép, **rebase** patch local lên remote v8.
5. Tạo **một operation ID mới** cho ý định lưu sau khi user/xử lý domain xác nhận.
6. Gửi conditional PATCH với `expectedVersion=8`.
7. Nếu lại conflict, lặp giới hạn/quy trình hỏi user; **không retry vô hạn**.

Một hàm kiểm tra trường sửa có thể dùng các tập field thay đổi:

~~~typescript
interface SimpleTask {
  readonly title: string;
  readonly done: boolean;
}

type TaskField = keyof SimpleTask;

function changedFields(
  before: SimpleTask,
  after: SimpleTask,
): ReadonlySet<TaskField> {
  const fields = new Set<TaskField>();

  if (before.title !== after.title) fields.add('title');
  if (before.done !== after.done) fields.add('done');

  return fields;
}

function canAutoRebase(
  base: SimpleTask,
  draft: SimpleTask,
  remote: SimpleTask,
): boolean {
  const localChanged = changedFields(base, draft);
  const remoteChanged = changedFields(base, remote);

  // Chỉ xét overlap field đơn giản.
  for (const field of localChanged) {
    if (remoteChanged.has(field)) return false;
  }

  return true;
}
~~~

**Đây chỉ là điều kiện cần cho một loại auto-merge đơn giản**, không phải bằng chứng mọi update không chồng trường đều an toàn. Quy tắc domain có thể liên hệ title/done, hoặc cùng phiên bản còn phụ thuộc các bản ghi khác; backend vẫn phải validate invariant và check version khi commit.

### 11.2. Hai người cùng sửa title: không tự chọn người thắng

~~~text
Base v7:   title="Thiết kế bộ lọc"
User A:    title="Thiết kế bộ lọc nâng cao"
User B:    title="Thiết kế hệ thống lọc"

Server đã nhận B -> v8.
A PATCH expected v7 -> conflict.
~~~

Không được tự “A là người bấm sau nên thắng” nếu domain không quy định last-write-wins. UI có thể hiển thị cả hai phiên bản và cho người dùng chọn **giữ bản server, ghi đè có xác nhận, hoặc chỉnh lại**. Nếu cho ghi đè, nó vẫn phải gửi version v8 và trải qua điều kiện kiểm tra mới — tránh “force update” bỏ mọi concurrency guard.

### 11.3. Kể cả response thành công, phải xác định nó còn thuộc phiên nào

Nếu user chuyển sang tenant khác hoặc editor chuyển sang task khác trong khi A pending, success A không nên xuất hiện trong state của editor mới. `contextToken + tenantId/userId/sessionEpoch/taskId + operationId` guard ở client giúp lọc phản hồi này; backend vẫn xác minh quyền trong từng request.

## 12. Optimistic UI: đừng rollback bằng snapshot cũ một cách mù quáng

Optimistic UI có thể làm thao tác như toggle `done` trông tức thời, nhưng càng có nhiều pending writes cùng entity, rollback càng dễ phá tính đúng.

### 12.1. Phản ví dụ: A thất bại và ghi đè B

~~~text
t=0    confirmed v7: {title:"X", done:false}
t=10   optimistic A: done=true
t=20   optimistic B: title="Y"  -> UI {title:"Y", done:true}
t=80   B thành công và confirmed có title="Y"
t=100  A thất bại
       Code rollback A bằng snapshot v7
       -> UI trở về {title:"X",done:false}  SAI: mất B
~~~

Rollback kiểu `state = snapshotBeforeA` là sai khi có một operation B khác đã được xác nhận hoặc pending sau A. Cần quản lý overlay **theo operation ID** và tái tính projection từ nguồn canonical mới.

### 12.2. Confirmed + pending overlays = visible projection

~~~typescript
import { computed, signal } from '@angular/core';

interface OptimisticWrite {
  readonly operationId: string;
  readonly changes: TaskChanges;
}

const confirmed = signal<TaskRecord | null>(null);
const pendingWrites = signal<readonly OptimisticWrite[]>([]);

const visible = computed(() => {
  const base = confirmed();
  if (!base) return null;

  return pendingWrites().reduce<TaskRecord>(
    (task, pending) => ({
      ...task,
      ...pending.changes,
      // Giữ version của confirmed, KHÔNG bịa version mới
      // từ projection optimistic.
      version: base.version,
    }),
    base
  );
});
~~~

Đây là **projection đọc**, không phải một bản record canonical mới có quyền lưu độc lập. Một implementation production còn phải xử lý:

- **Thứ tự overlay** khi hai changes cùng trường; operation nào được phép thắng trong UI.
- **Xác nhận:** cập nhật confirmed từ server, rồi gỡ đúng overlay của operation đã xác nhận.
- **Từ chối:** gỡ/đánh dấu overlay thất bại, giữ các overlay khác còn hợp lệ.
- **Conflict:** tạm dừng áp các overlay dựa trên base lỗi thời và yêu cầu rebase.
- **Logout/đổi task:** xóa overlays theo scope, không replay từ người dùng trước.
- **Retry:** cùng idempotent command hay command mới? Phải định nghĩa, không lấy một operation đã hỏng để gửi lặp vô hạn.

### 12.3. Bản nháp FormControl không phải pending write

User gõ từ “A” sang “AB” là chỉnh draft. Nó chưa nhất thiết là một HTTP mutation. Nếu autosave:

~~~text
Draft revision d1 -> "A"
Draft revision d2 -> "AB"
Draft revision d3 -> "ABC"

Trước khi gửi, có thể chỉ lưu d3.
Sau khi đã gửi một write, không được giả định
hủy Observable làm backend quên write đó.
~~~

Tối ưu coalescing **những changes chưa gửi** khác với hủy writes đã phát. Đừng dùng `effect` theo dõi form rồi gửi PATCH mỗi lần Store updated, gây vòng lặp “response → update form → autosave → response”.

## 13. Timeout, double submit và idempotency không phải cùng vấn đề

**Concurrency conflict** hỏi “Có ai sửa entity kể từ version mà tôi dựa vào không?”. **Idempotency** hỏi “Nếu gửi lại cùng một lệnh, backend có thực hiện tác dụng hai lần không?”. Hai tính chất có thể cùng cần nhưng không thay thế nhau.

Ví dụ bấm “Tạo thanh toán”:

~~~text
t=0   Client gửi CreatePayment(command-1, idempotency-key K)
t=60  Server commit thanh toán, nhưng response bị mất.
t=100 Client timeout.
t=140 Client retry đúng command-1 với cùng K.
t=160 Server trả kết quả đã lưu, không tạo thanh toán thứ hai.
~~~

Điều này chỉ đúng **nếu backend thực thi idempotency theo hợp đồng** và lưu kết quả/khóa trong thời hạn phù hợp. Client tự gửi header `Idempotency-Key` mà server không hiểu **không có tác dụng bảo đảm**.

Đối với Save task có expectedVersion, nếu response success bị mất, client có thể GET lại task trước khi retry. Gửi lại y nguyên expectedVersion cũ có thể nhận 409 dù write đầu **đã commit thành công**, vì version đã tăng. Không tự coi mọi 409 sau retry là “người khác đã thay đổi”; cần đối chiếu version/content/operation record theo API.

### Double-click Save

Chặn nút Save khi `saving` là cách giảm double-submit đơn giản. Nhưng nếu sản phẩm cho phép xếp nhiều ý định (như A đổi title, B đổi done), vô hiệu hóa toàn bộ form có thể không phù hợp. Chính sách UI cần nhất quán với executor: **bỏ**, **xếp hàng**, **gộp bản nháp chưa gửi** hay **từ chối với thông báo**.

### 401/403 không phải retry vô hạn

Nếu token hết hạn hoặc mất quyền, không retry mutation 5 lần chỉ vì `retry(5)` có sẵn. Làm mới xác thực theo contract, invalidation session/scope và chỉ retry khi có idempotency/version-safe policy. Backend vẫn là nơi quyết định authorization; guard client bảo vệ consistency, không thay security.

## 14. NgRx Store và Effects: cùng nguyên tắc, khác chỗ giữ state

NgRx SignalStore phù hợp một editor theo component. Với một feature dùng **NgRx Store toàn cục**, ý định có thể được mô hình hóa thành action:

~~~typescript
// task-edit.actions.ts
import { createActionGroup, props } from '@ngrx/store';
import {
  EditorScope,
  TaskChanges,
  TaskRecord,
} from './task-edit.models';

export const TaskEditActions = createActionGroup({
  source: 'Task Edit',
  events: {
    'Save Requested': props<{
      scope: EditorScope;
      operationId: string;
      changes: TaskChanges;
    }>(),
    'Save Succeeded': props<{
      scope: EditorScope;
      operationId: string;
      task: TaskRecord;
    }>(),
    'Save Failed': props<{
      scope: EditorScope;
      operationId: string;
      code: 'conflict' | 'validation' | 'unknown';
    }>(),
    'Scope Changed': props<{
      tenantId: string | null;
      sessionEpoch: number;
    }>(),
  },
});
~~~

Reducer nên lưu state **theo entity ID hoặc editor ID**, tùy nhiều editor có thể tồn tại đồng thời. Một `activeOperationId` duy nhất ở toàn feature sẽ gây lỗi khi task A và task B cùng lưu: callback A có thể bị bỏ sai khi B bắt đầu. Nếu ứng dụng cần đồng thời nhiều entity, dùng `pendingById`/queue per entity; auth/session scope phải được đưa vào khóa khi cần.

### Reducer chỉ nhận sự kiện của operation đúng

~~~typescript
interface Pending {
  readonly operationId: string;
  readonly entityId: string;
  readonly sessionEpoch: number;
}

// Pseudocode trong on(TaskEditActions.saveSucceeded,...):
const pending = state.pendingByEntityId[task.id];

if (
  !pending
  || pending.operationId !== operationId
  || pending.sessionEpoch !== scope.sessionEpoch
  || pending.entityId !== task.id
  || state.tenantId !== scope.tenantId
) {
  return state; // Callback không thuộc lượt hiện hành.
}

// Sau guard và validation version:
// cập nhật EntityAdapter hoặc entity dictionary bất biến.
// Xóa pending của đúng entity, không xóa các pending khác.
~~~

**Một chi tiết quan trọng:** nếu một entity có nhiều queued operation, `pendingByEntityId` chỉ theo dõi **in-flight**. Phải có danh sách queued intents riêng hoặc executor/facade quản lý queue, không để reducer đánh dấu B là active ngay khi B mới được xếp hàng và khiến success A bị loại.

### Effects vẫn cần read latest version khi bắt đầu thao tác

Một Effect dùng `concatMap` cho chuỗi SaveRequested phải bảo đảm version của B được lấy **sau khi A đã được xác nhận và state cập nhật theo đúng thứ tự**. Nếu implementation phụ thuộc ngầm vào lịch dispatch giữa Effects và reducers, hãy kiểm chứng bằng integration tests. Một command executor/facade chuyên biệt per entity có thể giữ quy tắc tuần tự rõ ràng hơn.

**Không dùng `mergeMap` global và chỉ thêm `requestId` guard ở reducer để “sửa” lost update:** guard chỉ ngăn UI nhận callback cũ; không thể hoàn tác một write đã commit sai trên backend. Server conditional update mới là lớp bảo vệ xuyên client.

## 15. Máy trạng thái của editor: request → confirm → conflict/reconcile

Một ứng dụng có nhiều pending writes cần transition được mô hình hóa rõ, thay vì ba boolean `isLoading/isError/isSaved` có thể đồng thời đúng. Với editor demo, state chính:

~~~mermaid
stateDiagram-v2
  [*] --> idle
  idle --> ready: openTask(confirmed)
  ready --> saving: next queued command
  saving --> ready: success + canonical task
  saving --> conflict: 409 / 412
  saving --> error: failure/unknown outcome
  conflict --> ready: GET latest + resolve/reopen
  error --> ready: reconcile + reopen
  ready --> idle: close / scope changed
  saving --> idle: close / scope changed
  conflict --> idle: close / scope changed
  error --> idle: close / scope changed
~~~

### 15.1. Bảng chuyển trạng thái

| Trạng thái hiện tại | Sự kiện | State tiếp | Điều phải đúng |
|---|---|---|---|
| `idle` | `openTask(scope,v7)` | `ready(v7)` | Snapshot có ID/version hợp lệ, scope xác minh |
| `ready(v7)` | `save(A)` | `saving(A,v7)` | A thành in-flight, expectedVersion=7 |
| `saving(A)` | `save(B)` | Vẫn `saving(A)` | B **queued**, không thành active ngay |
| `saving(A)` | Server A success v8 | `ready(v8)` (rất ngắn) | Cập nhật confirmed từ response A |
| `ready(v8)` và B queued | Executor bắt đầu B | `saving(B,v8)` | B gửi expectedVersion=8 |
| `saving(A)` | A conflict 409 | `conflict` | Không commit A; các queued B không tự gửi |
| `saving(A)` | A network unknown | `error` hoặc `unknown` | Không tuyên bố A chắc chắn thất bại |
| `saving(A)` | `close`/scope changed | `idle` | Hủy subscription, vô hiệu hóa B cũ |
| Bất kỳ state | Callback khác context | Giữ nguyên state | Guard contextToken/ID/session |
| `conflict/error` | GET mới + quyết định của user | `ready(vCurrent)` | Reconcile trước khi phát lệnh mới |

Cần ghi nhớ: **`ready(v8)` giữa A và B có thể chỉ tồn tại trong một lượt xử lý đồng bộ rất ngắn**. Nếu UI cần “đã lưu A” dù B đã bắt đầu, thiết kế thêm operation outcomes/notifications riêng thay vì chỉ đọc `status` hiện tại.

### 15.2. Hàng đợi không được nói dối về accepted vs confirmed

`save(changes)` trả ID khi đã **enqueue**, không chứng minh nó đã đi tới backend. Nếu A conflict và B bị bỏ, ứng dụng thật nên phát một outcome `droppedAfterConflict`/`needsResubmit` cho B hoặc giữ B trong danh sách draft chưa lưu. Trong ví dụ rút gọn, form của user giữ thay đổi và hiển thị conflict; queue chủ động không tự gửi B.

Một cách nâng cấp:

~~~typescript
type OperationState =
  | 'queued'
  | 'inFlight'
  | 'confirmed'
  | 'conflict'
  | 'failedUnknown'
  | 'dropped'
  | 'cancelledLocally';

interface OperationView {
  readonly operationId: string;
  readonly taskId: string;
  readonly state: OperationState;
  readonly expectedVersion: number | null;
}
~~~

Có thể hiển thị “2 thay đổi chưa được xác nhận” thay vì toast “Lưu thành công”. Không cần đưa toàn bộ operation history vào global Store nếu chỉ một dialog nhỏ cần; dùng scope phù hợp và giới hạn retention.

## 16. Cùng thực thể: ghi không chỉ là hai PATCH độc lập

Nhiều thao tác ghi có quan hệ nghiệp vụ vượt khỏi hai field title/done.

### 16.1. Hai nút tăng số lượng

~~~text
Server hiện quantity=5.
Tab A đọc 5, gửi PATCH quantity=6.
Tab B cũng đọc 5, gửi PATCH quantity=6.
Nếu backend nhận cả hai, cuối chỉ 6.
Ý định tăng hai lần lẽ ra thành 7.
~~~

Cách giải quyết tùy nghiệp vụ:

- Server command `IncrementQuantity(+1)` thực hiện tăng nguyên tử và idempotent khi retry.
- Hoặc client PATCH expectedVersion, A thắng v6; B conflict rồi rebase từ quantity=6 thành 7 nếu nghiệp vụ cho phép.
- Không gửi `quantity = clientSnapshot + 1` không có concurrency control.

### 16.2. Chuyển trạng thái theo luật

Một task có thể chỉ được chuyển `todo → doing → done`; chuyển `done → todo` có thể cần quyền đặc biệt. Khi user bấm done và một client khác archive task, hai thao tác có thể **không giao hoán**, dù cập nhật hai trường khác nhau.

Backend phải kiểm tra transition trong cùng transaction với version:

~~~text
Expected v7, status = doing, archived=false
Command: CompleteTask

Server atomic:
  if version != 7 -> conflict
  if archived -> domain error
  if transition không hợp lệ -> domain error
  else status=done; version=8
~~~

Mỗi thao tác ghi nên được mô tả bằng **command semantics**, không phải “một JSON patch tùy ý” nếu domain có invariant cần giữ. NgRx reducer/SignalStore chỉ thể hiện kết quả đã xác nhận, không biến một business rule thành điều kiện client mà backend không kiểm tra.

### 16.3. Hai thao tác sửa hai entity nhưng cùng invariant

Ví dụ hai task cùng thuộc một nhóm có **tối đa 1 leader**. Client A set leader cho task A; client B set leader cho task B. Nếu mỗi API chỉ kiểm tra version của **một row**, cả hai có thể thành công và phá invariant group.

Đây là dạng **write skew**/invariant nhiều row. Cần constraint/transaction hoặc khóa/serializable isolation phù hợp ở backend, không chỉ một EntityState adapter hay một queue trên từng task.

| Vấn đề | Cấp bảo vệ cần xét |
|---|---|
| Hai PATCH cùng task | Per-entity server version/CAS |
| Hai task cạnh tranh vị trí leader | Transaction/constraint trên phạm vi group |
| Tạo cùng tên unique | DB unique constraint hoặc atomic create |
| Hai thanh toán cùng ví | Transaction/balance reservation/idempotency |
| UI nhận response cũ | Operation ID/session guard ở client |
| User gửi quá nhiều saves | Queue/backpressure UX ở client |

**Không đánh đồng “đã bảo vệ từng entity” với “mọi invariant đa thực thể đều đúng”.**

## 17. Một server transaction đúng quan trọng hơn lịch chạy RxJS

Một lỗi phổ biến ở backend là kiểm tra version và update trong **hai bước không nguyên tử**:

~~~text
Thread A: SELECT version -> 7
Thread B: SELECT version -> 7
Thread A: UPDATE title = "A", version = 8
Thread B: UPDATE title = "B", version = 8
Hai thread cùng “pass” check, update sau ghi đè trước.
~~~

Cách tốt hơn là ràng buộc version ngay trong `UPDATE WHERE version = expectedVersion` hoặc transaction/locking phù hợp. Nếu ORM dùng optimistic locking, cần hiểu chính xác điều kiện mà nó tạo; không coi việc client gửi `expectedVersion` là đủ nếu backend bỏ qua nó.

### 17.1. Điều kiện cập nhật không bảo vệ khỏi retry tạo tác dụng kép

Một request “tăng view count 1” có thể được xử lý rồi mất response. Gửi retry có expectedVersion cũ sẽ conflict; điều này ngăn ghi trùng tùy triển khai nhưng **không cho biết lệnh đầu đã thành công hay chưa**. Với event có tác dụng kép, cần idempotency/operation ledger hoặc API đọc trạng thái để reconcile.

### 17.2. ETag, Last-Modified và timestamp

Dùng `If-Match`/ETag thường phù hợp cập nhật resource HTTP. Dùng `If-Unmodified-Since` dựa trên timestamp có độ chính xác và ngữ nghĩa khác; nếu hai updates trong cùng đơn vị thời gian, timestamp thô có thể không phát hiện conflict. Đừng thay server version bằng `Date.now()` từ trình duyệt rồi kỳ vọng an toàn trước lệch đồng hồ.

Một server version tăng đơn điệu, opaque ETag hoặc transaction token có thể tốt hơn cho write conflict detection, tùy API. Cần thống nhất giữa GET, PATCH, response errors và cache invalidation.

### 17.3. Locking và lease không phải lựa chọn mặc định

Một số workflow cần “người dùng A đang chỉnh sửa document này” nên server cho thuê lock có TTL hoặc phiên edit. Nhưng lock cũng đòi xử lý mất mạng, hết hạn, tab chết, quyền giành lại và retry. Với nhiều form đơn giản, **optimistic concurrency** thường nhẹ và dễ mở rộng hơn; chọn lock khi nghiệp vụ thực sự cần chặn người khác từ lúc mở, không phải chỉ để khỏi viết code conflict UI.

## 18. Offline, reconnect và queue tồn tại qua nhiều phiên

Khi mất kết nối, ứng dụng có thể lưu intents vào bộ nhớ hoặc persisted storage để gửi lại. Đây là một workflow phức tạp hơn `concatMap` trong một component đang mở.

### 18.1. Một queue offline cần những thông tin gì?

~~~typescript
interface OfflineWrite {
  readonly operationId: string;
  readonly entityId: string;
  readonly userId: string;
  readonly tenantId: string;
  readonly sessionEpoch: number;
  readonly baseVersion: number;
  readonly changes: TaskChanges;
  readonly createdAtIso: string;
  readonly state: 'queued' | 'sending'
    | 'needsReconcile' | 'confirmed';
}
~~~

- **Identity** để không replay vào user/tenant khác.
- **Version tại thời điểm soạn** và chính sách rebase khi reconnect.
- **Idempotency key** nếu API hỗ trợ retry an toàn.
- **Thứ tự** và dependency nếu nhiều operations cùng entity.
- **Retention/expiry/security** vì persisted queue có thể chứa dữ liệu riêng tư.
- **Xác nhận từ backend** trước khi xóa permanent record khỏi queue.

### 18.2. Không tự replay queue của A cho B

~~~text
Offline dưới user A:
  task-42 / tenant alpha / baseVersion 7 / intent A

Logout
Login user B / tenant beta
App online lại
-> TUYỆT ĐỐI không gửi A bằng credential của B.
~~~

Dùng auth coordinator để invalidate/pause queue theo scope. Với một hệ thống cho phép tiếp tục offline sau logout, cần thiết kế mã hóa, key separation và xử lý revoke rõ; không chỉ lưu JSON vào localStorage rồi retry mọi thứ khi `navigator.onLine===true`.

### 18.3. Reconnect không có nghĩa được phát lại tất cả ngay

Nếu A được gửi trước mất mạng nhưng server đã commit, trạng thái của A là **unknown**. Có thể phải GET resource/operation status trước khi gửi lại. Nếu A chưa từng gửi, có thể gửi có điều kiện. Nếu user đã tạo thêm B offline, B cần được xử lý sau khi A được xác nhận/rebase, không giả định `baseVersion` của B vẫn đúng.

Với dữ liệu hợp tác thời gian thực, đôi khi cần mô hình event sourcing, CRDT hoặc operational transformation thay vì một scalar version; đó là quyết định miền bài toán khác. **Đừng mặc định đưa CRDT vào CRUD form** nếu server version/conditional PATCH đáp ứng đủ.

## 19. Backpressure, batching và chính sách giới hạn queue

`concatMap` lưu các ý định đến trong khi request cũ chưa hoàn tất. Nếu user hoặc component phát 1.000 events trong vài giây mà mỗi request mất 2 giây, queue có thể tăng rất lớn. Ngay cả khi thứ tự đúng, UX và tài nguyên vẫn không chấp nhận được.

### 19.1. Tách “draft input” và “save command”

- Người dùng gõ: cập nhật `FormControl`/local Signal, **không tự tạo command cho từng phím**.
- Người dùng bấm Save: tạo một command có ID, snapshot draft và policy queue.
- Autosave: dùng `debounceTime` để **coalesce giá trị chưa gửi**, đánh dấu draft revision.
- Khi đã có in-flight request: định nghĩa giữ một **latest pending draft** hoặc xếp có giới hạn, không bỏ command nghiệp vụ đã được user xác nhận.
- Nếu có nhiều thao tác không thể bỏ, UI có thể khóa thêm save hoặc hiển thị hàng đợi rõ ràng.

### 19.2. Coalescing không đúng cho mọi loại command

Có thể bỏ các bản autosave trung gian “tiêu đề A” và “tiêu đề AB” nếu chỉ trạng thái cuối có ý nghĩa. **Không được coalesce “Tăng số lượng +1” ba lần thành một +1**, hoặc gộp ba lần gửi bình luận thành một bình luận. Hãy hiểu command là **set desired state** hay **perform occurrence**, rồi chọn policy.

### 19.3. Giới hạn từng entity

Một policy minh họa:

~~~text
Một editor:
  inFlight <= 1
  queuedWrites <= 3
  on queue full:
    - báo người dùng rằng yêu cầu mới chưa được nhận
    - hoặc coalesce các draft overwrite chưa gửi, theo contract
    - KHÔNG âm thầm trả "success" cho command bị bỏ

Nhiều editors:
  mỗi entity có executor riêng
  global HTTP concurrency limit nếu cần
  server vẫn dùng version/CAS cho cross-client
~~~

Nếu chọn nhiều queue theo entity, cần cleanup khi không còn pending và không còn consumer; root `Map<entityId, queue>` không có eviction sẽ giữ references vô hạn. Cần đo hiệu năng thực tế trước khi tối ưu quá mức.

### 19.4. Ghi log để giải thích race mà không lộ dữ liệu

Một chuỗi log hữu ích có `entityId` (khi không nhạy cảm), `operationId`, `expectedVersion`, `confirmedVersion`, `sessionEpoch`, `statusCode` và thời điểm enqueue/start/settle. **Không log access token, nội dung bản nháp có PII, body thanh toán hoặc toàn bộ entity nhạy cảm**. Production telemetry nên có sampling/redaction và correlation ID server để truy vết xung đột đúng mức.

## 20. Kiểm thử HTTP: thao tác B phải đợi A và dùng version mới

Không chỉ kiểm tra `store.status()==='saving'`. Cần dùng `HttpTestingController` chứng minh **request B chưa được gửi** khi A đang pending. Cấu hình test dành cho `TaskEditorStore` được provide trong TestBed:

~~~typescript
// task-editor.store.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

import { TaskEditorStore } from './task-editor.store';
import {
  EditorScope,
  TaskRecord,
} from './task-edit.models';

const scope: EditorScope = {
  taskId: 'task-42',
  tenantId: 'tenant-alpha',
  userId: 'user-a',
  sessionEpoch: 5,
};

const initialTask: TaskRecord = {
  id: 'task-42',
  title: 'Thiết kế bộ lọc',
  done: false,
  version: 7,
};

const url = '/api/tenants/tenant-alpha/tasks/task-42';

describe('TaskEditorStore sequential write contract', () => {
  let store: InstanceType<typeof TaskEditorStore>;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        TaskEditorStore,
      ],
    });

    store = TestBed.inject(TaskEditorStore);
    http = TestBed.inject(HttpTestingController);
    store.openTask(scope, initialTask);
  });

  afterEach(() => {
    // Những test chủ động cancel đã match request trước đó.
    // Suite tách riêng có thể dùng verify strict.
    http.verify();
  });

  // Các test bên dưới viết trong describe này.
});
~~~

`InstanceType<typeof TaskEditorStore>` dùng type của injectable class do `signalStore` tạo. Nếu dự án dùng cách type alias khác được NgRx version hỗ trợ, có thể thay mà không đổi logic test.

### 20.1. A thành công v8 rồi B mới gửi expectedVersion=8

~~~typescript
it('ghi tuần tự A rồi B với version 7 -> 8 -> 9', () => {
  const opA = store.save({
    title: 'Thiết kế bộ lọc nâng cao',
  });
  expect(opA).toBeTruthy();

  const a = http.expectOne(url);
  expect(a.request.method).toBe('PATCH');
  expect(a.request.body).toEqual({
    changes: {
      title: 'Thiết kế bộ lọc nâng cao',
    },
    expectedVersion: 7,
  });

  const opB = store.save({ done: true });
  expect(opB).toBeTruthy();
  expect(opB).not.toBe(opA);

  // expectOne đã match A, B chưa hề được subscribe.
  http.expectNone(url);

  a.flush({
    ...initialTask,
    title: 'Thiết kế bộ lọc nâng cao',
    version: 8,
  });

  const b = http.expectOne(url);
  expect(b.request.body).toEqual({
    changes: { done: true },
    expectedVersion: 8,
  });

  b.flush({
    ...initialTask,
    title: 'Thiết kế bộ lọc nâng cao',
    done: true,
    version: 9,
  });

  expect(store.status()).toBe('ready');
  expect(store.confirmed()).toEqual({
    id: 'task-42',
    title: 'Thiết kế bộ lọc nâng cao',
    done: true,
    version: 9,
  });
});
~~~

Test chứng minh **một editor** điều phối A/B đúng. Nó không chứng minh server có CAS nguyên tử giữa hai browser — đó là bài test riêng.

### 20.2. Nếu A conflict, B xếp hàng không được gửi

~~~typescript
it('A conflict làm B chờ bị bỏ, không commit dữ liệu cũ', () => {
  store.save({ title: 'Sửa từ A' });
  const a = http.expectOne(url);

  store.save({ done: true });

  a.flush(
    { code: 'VERSION_CONFLICT' },
    { status: 409, statusText: 'Conflict' }
  );

  expect(store.status()).toBe('conflict');
  expect(store.confirmed()).toEqual(initialTask);
  http.expectNone(url); // Không gửi B dùng baseVersion v7.

  // Demo chặn thêm Save trước khi resolve conflict.
  expect(store.save({ done: false })).toBeNull();
});
~~~

Với `tapResponse`, lỗi HTTP được xử lý trong inner, queue tiếp tục xem intent nhưng **kiểm tra status=conflict để bỏ lệnh B**. Đây là một policy, không phải API RxJS mặc định. Trong sản phẩm thật, hiển thị rõ “B chưa được lưu” và giữ draft để user xử lý lại sau khi GET canonical version mới.

### 20.3. HTTP 503 và response sai contract

~~~typescript
it('503 không được báo saved và không tự retry PATCH', () => {
  store.save({ done: true });
  const a = http.expectOne(url);

  a.flush(
    { code: 'TEMPORARY_UNAVAILABLE' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  expect(store.status()).toBe('error');
  expect(store.confirmed()).toEqual(initialTask);
  http.expectNone(url);
});

it('response version không tăng không được nhận', () => {
  store.save({ title: 'A' });
  const a = http.expectOne(url);

  a.flush({
    ...initialTask,
    title: 'A',
    version: 7, // Hợp đồng ví dụ yêu cầu server tăng version.
  });

  expect(store.status()).toBe('error');
  expect(store.confirmed()).toEqual(initialTask);
});
~~~

Một server thực có thể trả `204 No Content` hoặc giữ version khi patch no-op, nhưng đó là **hợp đồng khác** và cần đổi validation/GET của editor. Với contract đang học, server luôn trả TaskRecord có version lớn hơn.

## 21. Scope đổi, hủy component và response đến muộn

### 21.1. Close context hủy request và làm queued B mất hiệu lực

~~~typescript
it('đóng editor hủy A, không gửi queued B', () => {
  store.save({ title: 'A old' });
  const a = http.expectOne(url);
  store.save({ done: true });

  store.close();

  expect(a.cancelled).toBeTrue();
  expect(store.status()).toBe('idle');
  expect(store.confirmed()).toBeNull();

  // Context token đã đổi, queued B không chạy.
  http.expectNone(url);
});
~~~

Ở đây `TestRequest.cancelled` chứng minh client unsubscribe HTTP còn pending, **không chứng minh server chưa commit A**. Mở lại cùng task nên GET canonical state mới nếu A đã được gửi thật.

### 21.2. Mở lại cùng task ở phiên mới

~~~typescript
it('queued intent epoch 5 không chạy trong epoch 6', () => {
  store.save({ title: 'A old' });
  const oldRequest = http.expectOne(url);
  store.save({ done: true });

  store.openTask(
    { ...scope, sessionEpoch: 6 },
    { ...initialTask, version: 10 }
  );

  expect(oldRequest.cancelled).toBeTrue();
  expect(store.confirmed()?.version).toBe(10);
  http.expectNone(url);

  store.save({ title: 'A new' });
  const fresh = http.expectOne(url);

  expect(fresh.request.body.expectedVersion).toBe(10);

  fresh.flush({
    ...initialTask,
    title: 'A new',
    version: 11,
  });
  expect(store.confirmed()?.version).toBe(11);
});
~~~

`contextToken` tăng mỗi lần `openTask` và `close`. Cùng task ID không thể tái sử dụng intent của lần mở cũ.

### 21.3. Component destroy phải cleanup store theo provider scope

~~~typescript
// Đặt trong test suite MỚI, không tái cấu hình TestBed
// sau khi injector của suite bên trên đã khởi tạo.
import { Component, inject } from '@angular/core';

@Component({
  standalone: true,
  template: '',
  providers: [TaskEditorStore],
})
class EditorHost {
  readonly store = inject(TaskEditorStore);
}

it('destroy host ngắt HTTP pending của local SignalStore', () => {
  TestBed.configureTestingModule({
    imports: [EditorHost],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(EditorHost);
  const scoped = fixture.componentInstance.store;
  scoped.openTask(scope, initialTask);
  scoped.save({ done: true });

  const http = TestBed.inject(HttpTestingController);
  const request = http.expectOne(url);

  fixture.destroy();
  expect(request.cancelled).toBeTrue();

  http.verify();
});
~~~

Trường hợp root SignalStore khác: hủy một component consumer **không destroy root store**. Khi logout cần một method reset/invalidate scope chủ động, như quy tắc của chương Reactive Programming; không đợi `onDestroy` của root.

### 21.4. Promise không tôn trọng cancellation

Dù `HttpClient` và `switchMap` có thể unsubscribe, một Promise độc lập hoặc callback external API vẫn có thể resolve muộn. Trước mọi `patchState`/NgRx `SaveSucceeded`, so `entityId`, `operationId`, `sessionEpoch` và generation/context token. Nếu chỉ so `taskId`, việc mở lại cùng task trong session khác có thể nhận nhầm kết quả cũ.

## 22. Test tranh chấp xuyên hai client thuộc backend

Không một bài test `HttpTestingController` nào chứng minh backend cập nhật nguyên tử. Cần integration test backend với DB/transaction thật:

~~~text
Arrange:
  task-42 đang version=7.

Act: đồng thời từ hai clients độc lập:
  A PATCH expectedVersion=7, title="A"
  B PATCH expectedVersion=7, title="B"

Assert:
  - Đúng một request thành công nếu hai request hợp lệ
    và không có writer thứ ba.
  - Request còn lại trả 409 hoặc 412 theo API contract.
  - Row cuối version=8, title của request thắng.
  - GET canonical trả nội dung/version tương ứng.
  - Muốn thử lại loser phải reconcile và dùng version mới.
~~~

Nếu cả A và B được server trả success mà row cuối chỉ có một title, backend đang có nguy cơ lost update dù Angular UI hiển thị đẹp. Kiểm tra lại điều kiện version nằm **trong transaction/update nguyên tử**.

### Test thêm về quyền và invariant đa thực thể

- User không có quyền không thể update dù biết đúng taskId/expectedVersion.
- Hai tenant có thể có ID trùng nhưng không thể ghi chéo.
- Nhiều tác vụ cùng đòi vai trò leader phải tuân thủ constraint/transaction của group.
- Retry một lệnh thanh toán cùng idempotency key không được tạo hai giao dịch.
- Backend trả cùng canonical version cho dữ liệu đã commit và dữ liệu client sau reconcile.

## 23. Bài thực hành: hai thao tác trong một editor, hai thao tác từ hai tab

Đây là **một chuỗi kịch bản cộng dồn**, với dữ liệu giả định đủ để tính kết quả. Không cần API thực hoặc tài liệu khác để giải.

### Bối cảnh

Task trong hệ thống quản lý công việc:

~~~json
{
  "id": "task-42",
  "title": "Thiết kế bộ lọc",
  "done": false,
  "version": 7
}
~~~

Backend có hợp đồng:

- `PATCH /api/tenants/alpha/tasks/task-42` với `{changes,expectedVersion}`.
- Chỉ cập nhật nếu `expectedVersion` khớp version hiện tại **trong update nguyên tử**.
- Success trả **toàn bộ TaskRecord mới**, tăng version đúng 1.
- Nếu version không khớp trả **409 Conflict**.
- Các PATCH trong ví dụ sửa **chỉ những field có trong `changes`**.
- Backend xác thực user/tenant trước mọi write.
- Editor chính thuộc user A, `sessionEpoch=5` và chỉ xử lý một task.
- Tab khác cũng có thể sửa task; queue trong editor A **không điều phối** các tab khác.
- Không có mutation hoặc writer khác ngoài các sự kiện được liệt kê.

### Phần A — Hai ý định trong cùng một editor

| Mốc | Sự kiện |
|---|---|
| t=0 ms | Editor A mở snapshot v7 |
| t=10 ms | A phát `Save(op-1,{title:'Thiết kế bộ lọc nâng cao'})` |
| t=20 ms | A phát `Save(op-2,{done:true})` trong lúc op-1 pending |
| t=80 ms | Backend xác nhận op-1 thành công |
| t=120 ms | Backend xác nhận op-2 thành công |

**Câu hỏi:**

1. Với `concatMap`, ở t=20 ms có được gửi HTTP op-2 chưa?
2. Op-1 dùng `expectedVersion` bao nhiêu?
3. Op-2 dùng `expectedVersion` bao nhiêu **sau** khi op-1 thành công?
4. State canonical cuối t=120 ms là gì?
5. Nếu UI dùng `switchMap`, việc unsubscribe op-1 có chứng minh backend không commit op-1 không?
6. Nếu op-1 trả 409 ở t=80 ms, editor demo có tự gửi op-2 không?
7. Vì sao cần phân biệt `operationId` với `TaskRecord.version`?

### Phần B — Hai tab khác nhau cùng đọc v9

Tiếp tục từ kết quả cuối phần A:

| Mốc | Sự kiện |
|---|---|
| t=130 ms | Tab C và tab D cùng GET task v9 |
| t=150 ms | Tab C gửi PATCH `{title:'Bộ lọc dashboard'}` expectedVersion=9 |
| t=155 ms | Tab D gửi PATCH `{done:false}` expectedVersion=9 |
| t=180 ms | **Server xử lý D trước**, trả success |
| t=200 ms | Server xử lý C, thấy expectedVersion đã cũ, trả 409 |
| t=220 ms | Tab C GET lại canonical và xem xét merge |
| t=250 ms | User C đồng ý giữ title mong muốn, gửi PATCH theo version vừa GET |
| t=290 ms | Server xác nhận PATCH của C |

**Câu hỏi:**

1. Tại t=180 ms, bản server có title/done/version nào?
2. Tại t=200 ms, server có được âm thầm áp title của C không?
3. Base v9 của C khác remote hiện tại ở những field nào?
4. Local draft của C khác base ở field nào?
5. Theo thuật toán kiểm tra overlap đơn giản mục 11, có thể đề xuất rebase không? Vì sao vẫn cần xác nhận domain/user?
6. C phải gửi `expectedVersion` nào ở t=250 ms?
7. State cuối t=290 ms là gì?
8. Việc Tab C và Tab D mỗi bên dùng `concatMap` riêng có tránh được 409 không?

### Phần C — Chuyển phiên khi còn request pending

Tiếp tục sau t=290 ms. User A thuộc tenant alpha có `sessionEpoch=5`, nhưng logout rồi một phiên khác được mở:

| Mốc | Sự kiện |
|---|---|
| t=300 ms | A gửi op-3 cập nhật title trên bản v11 |
| t=310 ms | User A logout, editor `close()` |
| t=320 ms | User B login tenant beta, `sessionEpoch=6` |
| t=350 ms | Callback op-3 thuộc A xuất hiện từ một nguồn async cũ |
| t=380 ms | B mở một task khác nhưng trùng chuỗi ID `task-42` |

**Câu hỏi:**

1. `close()` cần làm gì với request đang chạy và những intents còn trong queue?
2. Guard trước `patchState` cần so những trường gì?
3. Có được coi op-3 đã rollback ở backend khi A unsubscribe không?
4. B có được dùng cache/optimistic overlay của tenant alpha nếu ID task trùng không?
5. `contextToken` có tác dụng gì khi mở lại cùng task ID?

### Phần D — Thử nghiệm các toán tử

Chọn đúng chính sách cho từng trường hợp:

| Tình huống | Cần đề xuất |
|---|---|
| 2 Save liên tiếp lên cùng entity, không được bỏ ý định | Queue có version guard |
| Nút Submit một lần, double-click cần bỏ lượt sau | Skip while pending |
| GET search autocomplete, chỉ muốn query mới nhất | Thay inner request |
| Hai entity độc lập có thể cập nhật song song | Concurrent requests với backend checks |
| Autosave gõ 5 ký tự trước khi gửi | Coalesce draft |
| Command Increment(+1) ba lần | Không gộp thành một +1 |
| HTTP POST đã gửi rồi user bấm Cancel | Không tự coi rollback |
| Hai writes cùng version từ hai browser | Server CAS/ETag |
| Hai entity cùng tranh slot leader duy nhất | Transaction/constraint phạm vi nhóm |

Giải thích vì sao **một flattening operator không thể thay thế toàn bộ hợp đồng concurrency**.

### Phần E — Bộ kiểm thử cần viết

Tối thiểu:

1. A gửi PATCH expectedVersion=7; B chưa có `TestRequest` khi A pending.
2. A success v8 → B bắt đầu với expectedVersion=8; B success v9.
3. A fail 409 → B không gửi và UI giữ bản confirmed v7.
4. Response 200 nhưng version không tăng → state error, không commit.
5. Close editor khi request pending → `cancelled=true` trên TestRequest; queued intents không gửi.
6. Reopen cùng task ID với context/epoch mới → không nhận callback/intent cũ.
7. Form draft B không bị callback success của A tự sửa.
8. Backend integration: hai clients cùng base v9, chỉ một write được chấp nhận; request còn lại conflict.
9. Lỗi 401/403 phải chặn retry mù và reset/cập nhật auth scope.
10. Optimistic rollback operation A không làm mất operation B đã confirmed.
11. Queue overflow có chính sách từ chối rõ, không “accepted” giả.
12. Nếu có logout, private cache/queue của A không replay dưới user B.

### Đáp án tự đối chiếu — Phần A

- Op-2 **được xếp hàng**, chưa có HTTP khi op-1 pending.
- Op-1 gửi `expectedVersion=7`; server xác nhận v8 với `title='Thiết kế bộ lọc nâng cao'`, `done=false`.
- Op-2 bắt đầu **sau** v8 và gửi `expectedVersion=8`; server xác nhận v9.
- Cuối t=120 ms:

~~~json
{
  "id": "task-42",
  "title": "Thiết kế bộ lọc nâng cao",
  "done": true,
  "version": 9
}
~~~

- `switchMap` không chứng minh server chưa commit op-1.
- Nếu op-1 bị 409, editor demo giữ `conflict`, **không tự gửi op-2**, vì dữ liệu base không còn đáng tin; form draft vẫn có thể giữ ý định.
- `operationId` xác định lượt ghi ở client; `version` là điều kiện/trạng thái canonical được server xác nhận. Không thể dùng hai trường thay nhau.

### Đáp án tự đối chiếu — Phần B

- t=180 ms: D cập nhật `done=false` trên v9, server trả:

~~~json
{
  "id": "task-42",
  "title": "Thiết kế bộ lọc nâng cao",
  "done": false,
  "version": 10
}
~~~

- t=200 ms: C gửi expectedVersion=9 trong khi server đã v10 → **409**, không được silent overwrite.
- C so bản base v9 và remote v10: remote chỉ đổi `done`; local C chỉ đổi `title`. Hai tập changed-fields không giao nhau, **có thể đề nghị rebase** trong domain CRUD đơn giản này.
- User/domain vẫn phải xác nhận không có invariant liên trường bị ảnh hưởng; backend vẫn kiểm tra version.
- t=250 ms: C gửi PATCH `{title:'Bộ lọc dashboard'}` với `expectedVersion=10`.
- Cuối t=290 ms, server trả:

~~~json
{
  "id": "task-42",
  "title": "Bộ lọc dashboard",
  "done": false,
  "version": 11
}
~~~

- Hai tab mỗi bên xếp queue riêng không đồng bộ với nhau; **server CAS** mới ngăn lost update trên cùng thực thể.

### Đáp án tự đối chiếu — Phần C

- `close()` vô hiệu hóa context cũ, cancel subscription đang chờ và reset confirmed/pending scope của editor.
- Guard cần `taskId`, `tenantId`, `userId`, `sessionEpoch`, `contextToken` và `operationId`. Tùy API, cần thêm auth/cache scope ở các nguồn khác.
- Hủy subscription **không xác nhận backend chưa commit op-3**; nếu mở lại alpha, cần GET/reconcile.
- Tenant beta không được đọc private drafts/overlays của alpha dù task ID giống nhau.
- `contextToken` tăng theo mỗi lần mở/đóng editor để một callback của lần mở trước không được ghi state của lần mở sau.

**Không cộng dồn các kịch bản thay thế ở Phần D/E vào timeline**; chúng là câu hỏi thiết kế và kiểm thử độc lập, không thêm writes ngoài các dữ kiện A/B/C.

## 24. Bảng lỗi thường gặp khi xử lý nhiều writes cùng thực thể

| Triệu chứng | Nguyên nhân phổ biến | Hướng sửa |
|---|---|---|
| Title cũ ghi đè title mới | PUT full snapshot cũ, thiếu concurrency control | Conditional PATCH/ETag + version |
| B được gửi trước khi A kết thúc | `mergeMap` hoặc tạo HTTP ngoài executor | `concatMap` đúng owner |
| B đợi A nhưng vẫn 409 | B chụp expectedVersion v7 khi click | Đọc confirmed version khi bắt đầu B |
| A conflict, B vẫn tự gửi | Queue không dừng theo failure state | Conflict/reconcile rồi mới cho write mới |
| UI báo “đã lưu” ngay sau click | Enqueued bị coi là confirmed | Theo dõi operation outcome và server response |
| GET B đến muộn làm form mất chữ đang gõ | Auto set FormControl từ mọi confirmed signal | Draft revision và chính sách hydration rõ |
| 409 bị retry vô hạn | Retry không lấy server version mới | GET latest + rebase/merge có giới hạn |
| 412 bị coi là lỗi mạng | Không phân loại If-Match failure | Map precondition failure thành conflict |
| 428 làm client retry như cũ | Bỏ qua precondition bắt buộc | Sửa request contract, gửi ETag/version |
| Response A tới sau khi editor đổi task | Không có context/session guard | Operation + contextToken + scope guard |
| Root store còn dữ liệu user A sau logout | Đợi `onDestroy` root | Reset scope/cache/queue ngay |
| Abort POST nhưng server vẫn tạo đơn | Nhầm unsubscribe với rollback | Reconcile/idempotency/server confirmation |
| Retry thanh toán tạo trùng | Sinh idempotency key mới cho từng retry | Cùng key cho cùng logical command theo contract |
| Hai browser cùng được 200 trên v7 | Backend compare và write không nguyên tử | CAS/transaction ở backend |
| Có hai group leaders dù từng task check version | Invariant nằm trên nhiều rows | Transaction/unique constraint của group |
| Optimistic A fail làm mất success B | Rollback bằng snapshot Before A | Recompute confirmed + overlays theo ID |
| RequestId đúng nhưng server version cũ | Chỉ guard callback, không validate version | Backend version guard + response validation |
| Form autosave tạo nghìn HTTP | Mỗi valueChanges → save | Debounce/coalesce draft trước gửi |
| Queue toàn cục làm Task B chờ Task A | Root `concatMap` chung mọi ID | Per-entity executor hoặc concurrency policy |
| GroupBy giữ cache vô hạn | Không có duration/eviction | Scope group/queue theo owner/lifecycle |
| Browser offline replay intents A cho user B | Không partition queue theo auth | Invalidate/scope-aware persisted queue |
| Lỗi 503 mà UI coi write chắc chắn thất bại | Không xét trường hợp response mất sau commit | GET/operation status reconcile |
| Version dùng Date.now từ client | Lệch clock/không atomic | Version/ETag do server cấp |
| EntityAdapter được dùng như DB transaction | Nhầm reducer immutable với atomic server write | Backend constraints/transactions |
| Submit B bị exhaustMap bỏ nhưng UI loading B | State đánh dấu pending trước khi B bị skip | Gate command acceptance và UI outcome |
| Backend trả version không tăng, UI vẫn nhận | Không validate confirmation | Contract checking trước confirmed |
| Test chỉ assert spinner | Không kiểm tra HTTP request order/version | HttpTestingController + backend race test |

**Gỡ lỗi theo tầng:** kiểm tra (1) UI tạo intent đúng không; (2) queue có gửi/giữ thứ tự không; (3) HTTP request mang version và scope nào; (4) server có CAS thật không; (5) response có còn thuộc operation/context hiện hành không; (6) reducer/SignalStore có cập nhật confirmed/overlay đúng không. Không “vá” bằng `setTimeout` để đợi hai response tự về đúng thứ tự.

## 25. Checklist thiết kế và bàn giao

- [ ] Đã định nghĩa **đơn vị tính nhất quán**: một entity, một collection hay invariant đa thực thể?
- [ ] Phân biệt **set desired value** với command có tác dụng xảy ra một lần?
- [ ] Write gửi field changes hay full replacement; có biết rủi ro lost update?
- [ ] Backend có conditional update nguyên tử theo version/ETag hoặc transaction phù hợp?
- [ ] API trả canonical entity/version sau success hoặc có cách GET lại?
- [ ] Conflict 409/412/428 được xử lý theo hợp đồng, không gộp tất cả vào network error?
- [ ] Server xác thực quyền truy cập trên từng write, không tin tenant/user do client tùy ý gửi?
- [ ] Có operation ID cho mỗi intent và request/context identity cho callback?
- [ ] Session epoch và tenant scope được guard khi logout/đổi người dùng?
- [ ] Có idempotency key và policy retry cho command gây tác dụng kép?
- [ ] Khi mất response, có phân biệt **unknown outcome** với confirmed failure?
- [ ] Chọn `concatMap/exhaustMap/mergeMap/switchMap` theo chính sách write đúng?
- [ ] Không xem `switchMap` unsubscribe như rollback mutation server?
- [ ] Nếu concatMap, đọc version **lúc bắt đầu inner B**, sau confirmation của A?
- [ ] Sau A conflict/error, B có được chặn/rebase thay vì gửi mù quáng?
- [ ] Queue có owner và scope rõ, không vô tình tuần tự hóa mọi entity?
- [ ] Có giới hạn queue/backpressure hoặc policy coalesce cho autosave?
- [ ] UI phân biệt queued/inFlight/confirmed/conflict/unknown; không báo saved quá sớm?
- [ ] Confirmed entity chỉ lấy từ dữ liệu backend được xác nhận?
- [ ] Form draft không bị mỗi response save tự động ghi đè khi user đang gõ tiếp?
- [ ] Optimistic overlay gắn operation ID, rollback một operation không xóa success khác?
- [ ] Concurrency khi hai tab/browser cùng write được backend xử lý, không chỉ client?
- [ ] Invariant nhiều entity có transaction/constraint riêng, không chỉ per-entity version?
- [ ] Hủy/reset context bỏ queued intents cũ và unsubscribe pending HTTP?
- [ ] Sau hủy PATCH, nếu kết quả không chắc chắn, có GET/reconcile khi mở lại?
- [ ] Retry 401/403 và lỗi xác thực không vô hạn?
- [ ] Offline queue được scope/partition theo user/tenant và có invalidation khi logout?
- [ ] Không log bản nháp chứa dữ liệu nhạy cảm, token hoặc body giao dịch?
- [ ] Test Angular chứng minh B chưa gửi khi A pending, B gửi đúng version mới?
- [ ] Test conflict chứng minh B không tự ghi và UI giữ draft?
- [ ] Test stale callback/route/session change không sửa state mới?
- [ ] Test backend race hai clients cùng version, chỉ một được chấp nhận?
- [ ] Có kiểm tra schema response và version không tăng trước khi update confirmed?
- [ ] Đã xác nhận version NgRx/Angular/RxJS trong dự án hỗ trợ `rxMethod`/`tapResponse`?

**Kết luận:** Khi nhiều thao tác ghi cùng thực thể, **client cần điều phối ý định và vòng đời callback**, còn **server cần ngăn ghi đè bằng cập nhật có điều kiện nguyên tử**. `concatMap` có thể xếp hàng A → B trong một editor, nhưng B phải dùng version mới đã được xác nhận từ A; nếu A conflict, phải dừng/reconcile thay vì tiếp tục trên dữ liệu cũ. `switchMap` hữu ích với GET latest-only, không thể tự rollback POST/PATCH. Tách confirmed/draft/pending, guard operation + session, xử lý optimistic overlay theo ID và kiểm thử cả client lẫn backend là nền tảng của **nhất quán dữ liệu** trong Angular với Signals, RxJS và NgRx.

### Tài liệu tham khảo

- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store)
- [NgRx — Signals RxJS integration](https://ngrx.io/guide/signals/rxjs-integration)
- [NgRx — Effects](https://ngrx.io/guide/effects)
- [NgRx — Store Actions](https://ngrx.io/guide/store/actions)
- [NgRx — Store Reducers](https://ngrx.io/guide/store/reducers)
- [NgRx — Entity](https://ngrx.io/guide/entity)
- [Angular — Signals](https://angular.dev/guide/signals)
- [Angular — Reactive Forms](https://angular.dev/guide/forms/reactive-forms)
- [Angular — HTTP requests](https://angular.dev/guide/http/making-requests)
- [Angular — HTTP testing](https://angular.dev/guide/http/testing)
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — DestroyRef](https://angular.dev/api/core/DestroyRef)
- [RxJS — concatMap](https://rxjs.dev/api/operators/concatMap)
- [RxJS — exhaustMap](https://rxjs.dev/api/operators/exhaustMap)
- [RxJS — mergeMap](https://rxjs.dev/api/operators/mergeMap)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)
- [RxJS — takeUntil](https://rxjs.dev/api/operators/takeUntil)
- [RxJS — catchError](https://rxjs.dev/api/operators/catchError)
- [MDN — HTTP conditional requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Conditional_requests)
- [MDN — If-Match](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/If-Match)
- [MDN — ETag](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/ETag)
- [MDN — HTTP 409 Conflict](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/409)
- [MDN — HTTP 412 Precondition Failed](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/412)
- [MDN — HTTP 428 Precondition Required](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/428)
- [MDN — AbortController](https://developer.mozilla.org/en-US/docs/Web/API/AbortController)






