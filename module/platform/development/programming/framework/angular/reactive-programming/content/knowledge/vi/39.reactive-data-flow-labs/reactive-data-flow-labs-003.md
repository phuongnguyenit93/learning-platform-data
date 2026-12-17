# Thiết kế form tự lưu có thứ tự, xử lý lỗi và trạng thái chờ

Một người dùng chỉnh sửa bản nháp tài liệu Angular. Họ đổi tiêu đề, nhập thêm ba đoạn, dừng lại một lúc rồi tiếp tục sửa khi HTTP lưu trước chưa hoàn tất. Yêu cầu tưởng như đơn giản: **tự lưu nội dung sau khi người dùng ngừng nhập**, hiển thị **“Đang chờ lưu”**, **“Đang lưu”**, **“Đã lưu”** hoặc **“Lưu thất bại”**, và không làm mất thứ tự dữ liệu. Nhưng nếu dùng **switchMap** cho mọi lần lưu, request trước có thể bị unsubscribe dù server đã nhận dữ liệu; nếu dùng **mergeMap**, bản nháp cũ có thể hoàn tất sau bản nháp mới và ghi đè; nếu dùng **concatMap** mà không bắt lỗi trong từng request, một lần HTTP 503 có thể làm chết toàn bộ luồng tự lưu. Nếu chỉ báo “Đã lưu” khi bất kỳ request nào thành công, người dùng có thể tin rằng ký tự mới nhất đã được lưu trong khi nó vẫn còn ở hàng chờ.

Bài **“Thiết kế form tự lưu có thứ tự, xử lý lỗi và trạng thái chờ”** thuộc chương **Thực hành tổng hợp** trong module **ANGULAR_REACTIVE_PROGRAMMING**. Nội dung kết hợp **Angular Signals**, **Reactive Forms**, **RxJS** và cách suy nghĩ về **NgRx Store/Effects** khi ứng dụng mở rộng. Mục tiêu của module là tổ chức trạng thái và luồng sự kiện đồng bộ/bất đồng bộ, kiểm soát subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Bài thực hành này dùng một trình soạn thảo bản nháp làm tình huống thống nhất để bạn có thể thực hiện từ mô hình dữ liệu tới unit test và HTTP integration test. **SPECIAL_NOTE rỗng**, không có dữ kiện thực hành khác cần thêm.

Các ví dụ giả định Angular hiện đại, typed Reactive Forms, Angular Signals, RxJS 7, HttpClient, Jasmine và HttpTestingController. Mã TypeScript/Angular là hướng dẫn triển khai, cần đối chiếu phiên bản đang cài khi tích hợp. Tất cả đường dẫn trong khối mã là tên file minh họa; phạm vi công việc của bước này chỉ là một tài liệu Markdown.

## 1. Kết quả học tập

Sau bài, bạn phải có thể:

1. Mô tả chính xác những trạng thái **idle, waiting, queued, saving, saved, invalid, error** thay vì dùng một boolean isSaving.
2. Phân biệt **giá trị form hiện tại**, **snapshot đã xếp hàng**, **snapshot đang gửi HTTP** và **phiên bản đã được server xác nhận**.
3. Dùng **debounceTime** để giảm số lần lưu khi gõ nhanh nhưng không làm mất thay đổi phát sinh trong lúc HTTP đang chạy.
4. Chọn **concatMap** khi các thao tác ghi cần được gửi tuần tự; giải thích trade-off hàng chờ có thể dài.
5. Tránh dùng **switchMap** hoặc **mergeMap** như lựa chọn mặc định cho việc lưu bản nháp theo thứ tự.
6. Giữ nội dung chưa được xác nhận khi có lỗi HTTP; dừng thực thi hàng chờ và cho phép retry có kiểm soát.
7. Phân biệt **lỗi mạng chưa rõ kết quả server**, **conflict phiên bản**, **unauthorized** và **lỗi protocol response**.
8. Xây **pending status** bằng Signals dẫn xuất từ số bản sửa, số bản được ACK, request đang chạy, số mục chờ và debounce còn chạy.
9. Thiết kế **API idempotency/monotonic sequence contract** cho một editor session, đồng thời hiểu giới hạn với nhiều người cùng sửa.
10. Kiểm thử thứ tự A → B → C, lỗi A rồi retry bản mới nhất, request đang chờ, dirty after success, destroy khi HTTP pending và không tạo GET/PUT thừa.
11. Đối chiếu cách tổ chức local component-scoped store với NgRx Effects/Actions nếu nhiều màn hình cần cùng một bản nháp.
12. Biết điều kiện để tuyên bố **“đã lưu”**: chỉ khi version hiện hành đã được ACK, không có thay đổi chưa gửi và không còn request in flight.

## 2. Đề bài thực hành và các giả định bắt buộc

Ta xây **Draft Editor** có hai trường: **title** và **body**, cả hai là chuỗi. Người dùng sửa một bản nháp được định danh bằng **draftId**. Phiên chỉnh sửa được định danh bằng **editorSessionId** dạng opaque ID do tầng ứng dụng/backend cung cấp. Mỗi thay đổi nội dung khác nhau làm tăng **clientSeq**, bắt đầu từ 1; mọi lần lưu gửi **toàn bộ snapshot** của hai trường, không gửi bản vá từng ký tự.

Các giả định cho lab:

| Thuộc tính | Giá trị/quy tắc |
| --- | --- |
| Debounce | **400 ms** từ valueChanges cuối cùng |
| Max title | **120 ký tự**, kiểm tra đồng bộ |
| Max body | **20.000 ký tự**, kiểm tra đồng bộ |
| Payload | Toàn bộ **DraftSnapshot** tại một version |
| Order | Chỉ một request save đang được subscribe trong một editor session |
| Lưu khi đang có request | Bản snapshot mới được **xếp hàng**, không cancel request cũ |
| HTTP success | Server trả **ACK** có đúng editorSessionId và clientSeq |
| HTTP error | Tạm **pause** quá trình lưu, giữ latest snapshot, hiện error |
| Retry | Người dùng chủ động yêu cầu retry bản **mới nhất**, khi đang không debounce/in-flight |
| Conflict 409/412 | Không retry mù; cần reload/merge/reconcile với server |
| Unauthorized 401/403 | Dừng, xử lý lại session/quyền |
| Draft đầu vào | Đã được load và hydrate Form im lặng trước khi kết nối autosave |
| Editor lifetime | Store được provide ở **component** để tự hủy HTTP khi editor bị destroy |
| Nhiều người cùng sửa | Chưa hỗ trợ trong core lab; cần ETag/revision conflict contract riêng |

**Vì sao phải nói rõ server contract?** Client concatMap chỉ bảo đảm **thứ tự subscriptions ở client**. Nếu request A gặp lỗi mạng sau khi server đã nhận, server có thể vẫn áp dụng A muộn hơn request B. Backend phải có cơ chế chống write cũ, ví dụ **sequence đơn điệu theo editor session + idempotency**; với đa tác giả, thêm server revision/If-Match, khóa hoặc merge conflict. Client không thể dùng RxJS để bảo đảm thứ tự commit trên server khi đường truyền bị lỗi.

### 2.1. Tiêu chí chấp nhận

- Ba ký tự gõ trong vòng 400 ms tạo **một save proposal** của snapshot cuối.
- Khi A đang saving, B đã debounce xong thì B **queued**; HTTP B chưa được mở.
- Khi A ACK, B mới bắt đầu. Nếu C đã queued sau B, thứ tự gửi là **A → B → C**.
- ACK của A khi form đã thay sang C **không** làm UI hiện “Đã lưu”.
- Khi B bị lỗi, không thực thi C tự động. Người dùng thấy lỗi và latest snapshot vẫn tồn tại để thử lại.
- Sau khi người dùng bấm retry, request mới mang latest snapshot và version mới nhất, không phát ngược Form.valueChanges.
- Khi title/body không hợp lệ, không gửi PUT; phải hiển thị trạng thái invalid và vẫn giữ nội dung trong Form.
- Khi editor bị destroy, pending subscription HTTP được dọn; không có ACK giả sau destroy.
- Một save thành công phải trả ACK khớp session/seq; ACK sai **không** được coi là saved.
- Nếu user chỉ sửa rồi trở về giá trị cũ trước 400 ms, snapshot cuối được lưu theo hợp đồng **mỗi thay đổi có version** của lab; tối ưu bỏ no-op so với server snapshot có thể làm sau.
- Các ca đo đếm trong bài là **ca độc lập**. Không cộng số PUT ở những bài tập khác nhau thành một kết quả.

## 3. Bốn loại thời điểm cần tách biệt

~~~text
t0 User nhập A
   form = A, clientSeq = 1, waiting = true

t1 User nhập AB (chưa hết 400 ms)
   form = AB, clientSeq = 2, waiting = true
   A không được xếp vào queue

t2 400 ms không thay đổi
   queue += {seq:2, draft:AB}
   waiting = false, inFlightSeq = 2
   PUT(seq:2, AB)

t3 User nhập ABC khi seq:2 vẫn pending
   form = ABC, clientSeq = 3, waiting = true
   vẫn chỉ có PUT(seq:2) đang mở

t4 debounce hết
   queue += {seq:3, draft:ABC}
   waiting = false, queueLength = 1
   seq:3 chưa mở HTTP vì seq:2 chưa hoàn tất

t5 ACK seq:2
   ackSeq = 2; form vẫn ABC/seq:3 -> CHƯA được báo Saved
   PUT(seq:3, ABC) mới bắt đầu

t6 ACK seq:3
   ackSeq = 3, clientSeq = 3, không in-flight/queued/waiting
   status = saved
~~~

**Phân biệt:** time t3 là **dirty**, t4 là **queued**, t5 đang **saving** bản mới; t6 mới **saved**. UI có thể hiển thị một dòng **“Đang lưu · vẫn còn thay đổi chưa lưu”** nếu cần, nhưng không được che một latest version chưa ACK chỉ vì có request cũ trả 200.

### 3.1. Các biến trạng thái cần thiết

| Biến | Ý nghĩa | Không được nhầm với |
| --- | --- | --- |
| latestSeq | Version của thay đổi Form mới nhất | Server revision |
| ackSeq | Version mới nhất đã ACK đúng | Số HTTP thành công tổng cộng |
| inFlightSeq | Version đang được gửi | Version của Form hiện tại |
| queuedCount | Số snapshot đã debounce xong chờ gửi | Số ký tự đang gõ |
| waitingDebounce | Đang có edit chưa được enqueue | HTTP pending |
| latestSnapshot | Bản nội dung mới nhất từ Form | Snapshot đang gửi |
| failedSeq | Version lỗi gần nhất | Mọi version trong queue |
| paused | Ngăn tự gửi tiếp sau lỗi | Form bị khóa |
| invalid | Form vi phạm validation | Network error |
| status | Derived UX trạng thái | Nguồn dữ liệu phải ghi thủ công |

### 3.2. Không dùng một boolean cho mọi trạng thái

~~~typescript
// Quá ít thông tin:
const isSaving = signal(false);

// Với nhiều edits, false có thể nghĩa là:
// - Form chưa đổi
// - đang debounce
// - queued nhưng HTTP chưa bắt đầu
// - vừa lỗi và đang pause
// - saved hoàn toàn
~~~

Thay vì ghi **status** từ nhiều callbacks (dễ race), lưu các facts và **computed()** tạo status theo ưu tiên có thể kiểm thử. Đây là ưu thế của Signals trong việc kết hợp dữ liệu đồng bộ với state của RxJS HTTP.

## 4. Vì sao chọn concatMap cho ghi dữ liệu có thứ tự?

| Operator | Khi B đến lúc A đang saving | Đúng với autosave FIFO? | Rủi ro |
| --- | --- | --- | --- |
| **switchMap** | Unsubscribe A, bắt đầu B | Không theo mặc định | Server có thể đã nhận A; không bảo đảm rollback |
| **mergeMap** | A và B song song | Không | B có thể commit trước A rồi A ghi đè |
| **exhaustMap** | B bị bỏ trong khi A pending | Không | Mất snapshot mới nếu không có latest-pending buffer |
| **concatMap** | B đợi A hoàn tất rồi mới subscribe | Có | Queue có thể dài khi mạng chậm |
| **concatMap + coalescing** | Chỉ giữ snapshot mới nhất đang đợi | Có với thuật toán bổ sung | Cần thiết kế buffer/status rõ |

### 4.1. Ví dụ sai khi dùng switchMap

~~~typescript
form.valueChanges.pipe(
  debounceTime(400),

  switchMap((draft) => api.save(draft)),
);
~~~

Khi người dùng sửa B, RxJS unsubscribe request A để subscribe B. Với GET search, hành vi **latest wins** thường hợp lý. Với PUT/POST save, A có thể đã được server xử lý dù client hủy; nó có thể hoàn tất commit muộn hơn B nếu backend không bảo vệ thứ tự.

### 4.2. Ví dụ sai khi dùng mergeMap

~~~typescript
form.valueChanges.pipe(
  debounceTime(400),

  mergeMap((draft) => api.save(draft)),
);
~~~

Giả sử server ghi toàn bộ draft:
- A gửi tại 0 ms, server xử lý lâu.
- B gửi tại 100 ms và hoàn tất trước.
- A hoàn tất sau B.

Dữ liệu cuối trên server có thể trở về A **mặc dù Form đang là B**. Việc dùng **full snapshot + concatMap** loại trừ thứ tự commit đảo trong kết nối client bình thường, nhưng vẫn cần backend monotonic/version contract khi lỗi mạng hoặc đa client.

### 4.3. Vì sao exhaustMap làm mất edits?

~~~typescript
form.valueChanges.pipe(
  exhaustMap((draft) => api.save(draft)),
);
~~~

Nếu A pending, B và C đều bị bỏ. Sau A ACK, không có gì buộc RxJS nhớ B/C. ExhaustMap chỉ đúng khi **đã có bộ nhớ latest pending riêng** và trigger để drain sau khi A hoàn tất; tự exhaustMap không tạo queue.

### 4.4. concatMap không tự giải quyết mọi lỗi

~~~typescript
form.valueChanges.pipe(
  debounceTime(400),

  concatMap((draft) => api.save(draft)),
);
~~~

Nếu API error propagate ra **outer stream**, toàn bộ subscription ngừng và mọi edit tương lai có thể không được lưu. Phải bắt lỗi **trong từng inner**; đồng thời quyết định có tiếp tục queue, pause hay reconcile. Core lab chọn **fail-stop**: error làm pause và chặn những snapshot còn xếp hàng để người dùng xử lý trạng thái chưa rõ của server.

## 5. Domain types, phép so sánh và validation

### 5.1. Snapshot bất biến khi enqueue

~~~typescript
// draft.model.ts
export interface DraftSnapshot {
  readonly title: string;
  readonly body: string;
}

export interface SaveCommand {
  readonly seq: number;
  readonly snapshot: DraftSnapshot;
}

export interface SaveRequest {
  readonly editorSessionId: string;
  readonly clientSeq: number;
  readonly draft: DraftSnapshot;
}

export interface SaveAck {
  readonly editorSessionId: string;
  readonly clientSeq: number;
  readonly serverRevision: number;
}

export type SaveErrorCode =
  | 'NETWORK'
  | 'SERVER'
  | 'CONFLICT'
  | 'UNAUTHORIZED'
  | 'PROTOCOL'
  | 'UNKNOWN';

export type SaveUiStatus =
  | 'idle'
  | 'waiting'
  | 'queued'
  | 'saving'
  | 'saved'
  | 'invalid'
  | 'error';
~~~

**Snapshot phải được copy** tại thời điểm enqueue. Đừng chuyền object FormGroup mutable rồi để những thay đổi sau làm dữ liệu đang xếp hàng bị sửa ngầm. Full snapshot của mỗi version khiến một save thành công mới hơn có thể supersede thay đổi cũ khi backend chấp nhận monotonic sequence.

### 5.2. Giữ nguyên body như người dùng đã nhập

~~~typescript
// draft.utils.ts
import type { DraftSnapshot } from './draft.model';

export function copySnapshot(
  source: DraftSnapshot,
): DraftSnapshot {
  return {
    title: source.title,
    body: source.body,
  };
}

export function sameDraft(
  a: DraftSnapshot,
  b: DraftSnapshot,
): boolean {
  return a.title === b.title &&
    a.body === b.body;
}
~~~

Trong editor, **whitespace/newlines của body có ý nghĩa**. Không tự trim body hay lower-case title chỉ để giảm PUT. Nếu nghiệp vụ muốn chuẩn hóa title, cần hợp đồng UI/server rõ và bài test riêng.

### 5.3. Typed Reactive Form

~~~typescript
// draft.form.ts
import {
  FormControl,
  FormGroup,
  Validators,
} from '@angular/forms';
import type { DraftSnapshot } from './draft.model';

export type DraftForm = FormGroup<{
  title: FormControl<string>;
  body: FormControl<string>;
}>;

export function createDraftForm(
  initial: DraftSnapshot,
): DraftForm {
  return new FormGroup({
    title: new FormControl(initial.title, {
      nonNullable: true,
      validators: [
        Validators.required,
        Validators.maxLength(120),
      ],
    }),
    body: new FormControl(initial.body, {
      nonNullable: true,
      validators: [
        Validators.maxLength(20_000),
      ],
    }),
  });
}
~~~

Với **Validators.required**, title chỉ toàn dấu cách vẫn có thể được coi là không rỗng; nếu muốn cấm whitespace-only title, thêm validator rõ. Vì body có thể chứa xuống dòng/space có nghĩa, lab không trim body.

## 6. Giao kèo HTTP để việc xếp hàng có ý nghĩa

### 6.1. API adapter thật

~~~typescript
// draft.api.ts
import { Injectable, inject } from '@angular/core';
import {
  HttpClient,
  HttpErrorResponse,
} from '@angular/common/http';
import { Observable } from 'rxjs';

import type {
  SaveAck,
  SaveErrorCode,
  SaveRequest,
} from './draft.model';

@Injectable({ providedIn: 'root' })
export class DraftApi {
  private readonly http = inject(HttpClient);

  save(
    draftId: string,
    request: SaveRequest,
  ): Observable<SaveAck> {
    return this.http.put<SaveAck>(
      '/api/drafts/' + encodeURIComponent(draftId),
      request,
    );
  }
}

export function toSaveErrorCode(
  error: unknown,
): SaveErrorCode {
  if (!(error instanceof HttpErrorResponse)) {
    return 'UNKNOWN';
  }

  if (error.status === 0) return 'NETWORK';
  if (error.status === 401 || error.status === 403) {
    return 'UNAUTHORIZED';
  }
  if (error.status === 409 || error.status === 412) {
    return 'CONFLICT';
  }
  if (error.status >= 500) return 'SERVER';

  return 'UNKNOWN';
}
~~~

API sử dụng PUT với **full snapshot** và trả ACK theo clientSeq. Một generic của HttpClient không validate JSON runtime; core store sẽ kiểm tra tối thiểu ACK fields trước khi nhận Saved. Production nên validate toàn schema cùng dữ liệu server revision, xử lý auth và bảo vệ endpoint.

### 6.2. Server contract tối thiểu phải được xác nhận

**Với cùng draftId và editorSessionId**, giả định backend:

1. Nhận request có **clientSeq tăng** và full snapshot.
2. Áp dụng nội dung chỉ khi sequence mới hơn sequence đã chấp nhận; không để một request seq thấp đến muộn ghi đè sequence cao.
3. Khi nhận lại cùng seq và cùng payload, trả ACK idempotent tương ứng; nếu cùng seq nhưng payload khác, trả conflict/protocol error, không âm thầm ghi đè.
4. ACK trả **editorSessionId, clientSeq và serverRevision** đúng request đã được chấp nhận.
5. Authentication/authorization được kiểm tra **ở server cho từng request**; editorSessionId không phải secret hay credential.
6. Nếu có người khác sửa bản nháp, server áp dụng **revision/ETag conflict policy** hoặc chiến lược merge hợp lệ thay vì coi clientSeq từ các sessions là thứ tự toàn cục.

Nếu backend **không bảo đảm các điều này**, client cần một giao thức khác (server revision và conditional update, đọc lại server sau lỗi chưa rõ, khóa optimistic concurrency...). Không thể hứa “không bao giờ mất dữ liệu” chỉ nhờ concatMap.

### 6.3. Phân biệt các nhóm lỗi

| Lỗi | Điều đã biết | Hướng xử lý |
| --- | --- | --- |
| **NETWORK** | Có thể request chưa tới hoặc đã được commit nhưng mất ACK | Pause; retry idempotent/reconcile |
| **SERVER** | 5xx; trạng thái commit có thể chưa chắc chắn | Pause; retry có giới hạn sau khi kiểm tra |
| **CONFLICT** | Revision/session/seq không chấp nhận | Không retry mù; reload/merge |
| **UNAUTHORIZED** | Thiếu quyền hoặc hết session | Dừng, yêu cầu xác thực/phân quyền lại |
| **PROTOCOL** | ACK không khớp hoặc thiếu fields | Dừng; chẩn đoán adapter/server |
| **UNKNOWN** | Lỗi không phân loại | Dừng, hiển thị lỗi an toàn |

Không đưa raw server error, token, tên tài liệu nhạy cảm, body hay stack trace vào global Store hoặc telemetry. UI chỉ nên nhận **safe error code** và thông báo chung phù hợp.


## 7. Signals: tính status từ facts thay vì nhiều callback ghi status

Ta tạo một **component-scoped DraftAutosaveStore**. Nó **không thay thế FormControl**: Form là nguồn dữ liệu đang chỉnh sửa, store chỉ sở hữu metadata về quá trình lưu. Các facts có thể thay đổi bởi RxJS là latestSeq, ackSeq, waiting, queued, inFlight, invalid, paused và errorCode. **status là computed**, không được set từ từng callback riêng.

### 7.1. Thứ tự ưu tiên status

~~~text
Form invalid?           -> invalid
Lưu đang paused?        -> error
Có HTTP in flight?      -> saving
Có snapshot queued?     -> queued
Đang debounce edit?     -> waiting
Có version chưa ACK?    -> waiting (fallback dirty)
Có version đã ACK?      -> saved
Chưa có edit nào?       -> idle
~~~

Nếu A đang HTTP và user đã sửa B, UI có thể hiện **saving** nhưng phải kèm **hasPendingChanges=true** để biết B chưa ACK. “Saving” không có nghĩa **mọi nội dung hiện hành** đã được gửi.

### 7.2. Các fact Signals

~~~typescript
// Các members bên trong DraftAutosaveStore:
private readonly _latestSeq = signal(0);
private readonly _ackSeq = signal(0);
private readonly _inFlightSeq = signal<number | null>(null);
private readonly _queuedCount = signal(0);
private readonly _waiting = signal(false);
private readonly _invalid = signal(false);
private readonly _paused = signal(false);
private readonly _errorCode = signal<SaveErrorCode | null>(null);

readonly latestSeq = this._latestSeq.asReadonly();
readonly ackSeq = this._ackSeq.asReadonly();
readonly inFlightSeq = this._inFlightSeq.asReadonly();
readonly queuedCount = this._queuedCount.asReadonly();
readonly errorCode = this._errorCode.asReadonly();

readonly hasPendingChanges = computed(() =>
  this._latestSeq() > this._ackSeq(),
);

readonly isFullySaved = computed(() =>
  this._latestSeq() > 0 &&
  this._latestSeq() === this._ackSeq() &&
  this._inFlightSeq() === null &&
  this._queuedCount() === 0 &&
  !this._waiting() &&
  !this._invalid() &&
  !this._paused(),
);

readonly status = computed<SaveUiStatus>(() => {
  if (this._invalid()) return 'invalid';
  if (this._paused()) return 'error';
  if (this._inFlightSeq() !== null) return 'saving';
  if (this._queuedCount() > 0) return 'queued';
  if (this._waiting()) return 'waiting';
  if (this._latestSeq() > this._ackSeq()) return 'waiting';
  return this._latestSeq() > 0 ? 'saved' : 'idle';
});
~~~

Đây là phần tách ý, class hoàn chỉnh xuất hiện ngay sau. **asReadonly() không deep-freeze object**, do vậy phải copy DraftSnapshot khi xếp vào queue và không để code ngoài mutate bản tham chiếu được trao ra.

### 7.3. Vì sao không dùng Angular effect() để ghi status?

~~~typescript
// PHẢN VÍ DỤ:
effect(() => {
  if (this.inFlightSeq() !== null) {
    this.status.set('saving');
  }
});

// Callback nhận ACK cũ có thể cũng set status='saved'.
// Hai writers của cùng status gây tranh chấp.
~~~

**computed** kết hợp các fact theo thứ tự ưu tiên ổn định. Signals giải quyết phần state đồng bộ; RxJS giải quyết **timing, queue và subscription HTTP**.

## 8. Store hoàn chỉnh: debounceTime + concatMap + fail-stop

Đây là core implementation của lab: **FIFO cho mọi snapshot đã qua debounce**, **dừng gửi sau lỗi**, **retry latest snapshot theo yêu cầu**, và **tự hủy request khi component-scoped store bị destroy**.

### 8.1. DraftAutosaveStore

~~~typescript
// draft-autosave.store.ts
import {
  DestroyRef,
  Injectable,
  computed,
  inject,
  signal,
} from '@angular/core';
import {
  EMPTY,
  Subject,
  catchError,
  concatMap,
  debounceTime,
  defer,
  distinctUntilChanged,
  filter,
  finalize,
  map,
  merge,
  skip,
  startWith,
  tap,
} from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

import type { DraftForm } from './draft.form';
import type {
  DraftSnapshot,
  SaveAck,
  SaveCommand,
  SaveErrorCode,
  SaveUiStatus,
} from './draft.model';
import {
  copySnapshot,
  sameDraft,
} from './draft.utils';
import {
  DraftApi,
  toSaveErrorCode,
} from './draft.api';

class InvalidSaveAck extends Error {
  constructor() {
    super('Save ACK mismatch');
  }
}

@Injectable()
export class DraftAutosaveStore {
  private readonly api = inject(DraftApi);
  private readonly destroyRef = inject(DestroyRef);
  private readonly retryCommands$ = new Subject<SaveCommand>();

  private connected = false;

  private readonly _latestDraft = signal<DraftSnapshot>({
    title: '',
    body: '',
  });

  private readonly _latestSeq = signal(0);
  private readonly _ackSeq = signal(0);
  private readonly _serverRevision = signal<number | null>(null);
  private readonly _inFlightSeq = signal<number | null>(null);
  private readonly _queuedCount = signal(0);
  private readonly _waiting = signal(false);
  private readonly _invalid = signal(false);
  private readonly _paused = signal(false);
  private readonly _failedSeq = signal<number | null>(null);
  private readonly _errorCode = signal<SaveErrorCode | null>(null);

  readonly latestSeq = this._latestSeq.asReadonly();
  readonly ackSeq = this._ackSeq.asReadonly();
  readonly serverRevision = this._serverRevision.asReadonly();
  readonly inFlightSeq = this._inFlightSeq.asReadonly();
  readonly queuedCount = this._queuedCount.asReadonly();
  readonly failedSeq = this._failedSeq.asReadonly();
  readonly errorCode = this._errorCode.asReadonly();

  readonly hasPendingChanges = computed(() =>
    this._latestSeq() > this._ackSeq(),
  );

  readonly isFullySaved = computed(() =>
    this._latestSeq() > 0 &&
    this._latestSeq() === this._ackSeq() &&
    this._inFlightSeq() === null &&
    this._queuedCount() === 0 &&
    !this._waiting() &&
    !this._invalid() &&
    !this._paused(),
  );

  readonly status = computed<SaveUiStatus>(() => {
    if (this._invalid()) return 'invalid';
    if (this._paused()) return 'error';
    if (this._inFlightSeq() !== null) return 'saving';
    if (this._queuedCount() > 0) return 'queued';
    if (this._waiting()) return 'waiting';
    if (this._latestSeq() > this._ackSeq()) return 'waiting';
    return this._latestSeq() > 0 ? 'saved' : 'idle';
  });

  readonly canRetry = computed(() =>
    this._paused() &&
    !this._invalid() &&
    !this._waiting() &&
    this._queuedCount() === 0 &&
    this._inFlightSeq() === null &&
    (this._errorCode() === 'NETWORK' ||
     this._errorCode() === 'SERVER'),
  );

  constructor() {
    this.destroyRef.onDestroy(() => {
      this.retryCommands$.complete();
    });
  }

  connect(
    form: DraftForm,
    draftId: string,
    editorSessionId: string,
  ): void {
    if (this.connected) {
      throw new Error('DraftAutosaveStore.connect can run once');
    }

    if (!draftId || !editorSessionId) {
      throw new Error('Missing draft/editor session identity');
    }

    this.connected = true;

    // Dữ liệu ban đầu đã được load và hydrate im lặng.
    this._latestDraft.set(copySnapshot(form.getRawValue()));
    this._invalid.set(form.invalid);

    const debouncedEdits$ = form.valueChanges.pipe(
      map(() => copySnapshot(form.getRawValue())),

      // Baseline initial Form đã hydrate từ server.
      // Không save khi valueChanges phát cùng nội dung ban đầu.
      startWith(copySnapshot(form.getRawValue())),
      distinctUntilChanged(sameDraft),
      skip(1),

      // NGAY khi user edit: UI đã pending trước debounce.
      tap((snapshot) => {
        this._latestDraft.set(snapshot);
        this._latestSeq.update((seq) => seq + 1);
        this._waiting.set(true);
        this._invalid.set(form.invalid);
      }),

      debounceTime(400),

      map((): SaveCommand => ({
        seq: this._latestSeq(),
        snapshot: copySnapshot(this._latestDraft()),
      })),

      tap(() => this._waiting.set(false)),

      // Invalid không gửi HTTP, Form vẫn giữ data.
      filter(() => !this._invalid()),
    );

    merge(debouncedEdits$, this.retryCommands$).pipe(
      // Những commands đã qua debounce hoặc user retry.
      tap(() => this._queuedCount.update((n) => n + 1)),

      concatMap((command) =>
        defer(() => {
          this._queuedCount.update((n) => n - 1);

          // Sau một lỗi, skip queued snapshots nhưng giữ
          // latestSnapshot trong memory, không mất Form edit.
          if (this._paused() || this._invalid()) {
            return EMPTY;
          }

          this._inFlightSeq.set(command.seq);

          return defer(() => this.api.save(draftId, {
            editorSessionId,
            clientSeq: command.seq,
            draft: copySnapshot(command.snapshot),
          })).pipe(
            map((ack) => {
              this.assertAck(ack, command, editorSessionId);
              return ack;
            }),

            tap((ack) => {
              this._ackSeq.update((current) =>
                Math.max(current, ack.clientSeq),
              );
              this._serverRevision.set(ack.serverRevision);
              this._failedSeq.set(null);
              this._errorCode.set(null);
            }),

            // Inner catchError: outer Form stream còn sống.
            catchError((error: unknown) => {
              this._paused.set(true);
              this._failedSeq.set(command.seq);
              this._errorCode.set(
                error instanceof InvalidSaveAck
                  ? 'PROTOCOL'
                  : toSaveErrorCode(error),
              );
              return EMPTY;
            }),

            // finalize chạy cả complete/error/unsubscribe.
            finalize(() => {
              this._inFlightSeq.set(null);
            }),
          );
        }),
      ),

      // Đặt SAU concatMap: dọn cả HTTP inner khi destroy.
      takeUntilDestroyed(this.destroyRef),
    ).subscribe();
  }

  retryLatest(): void {
    if (!this.connected || !this.canRetry()) return;

    // Retry snapshot hiện hành cùng seq, không tạo edit giả.
    this._paused.set(false);
    this._errorCode.set(null);

    this.retryCommands$.next({
      seq: this._latestSeq(),
      snapshot: copySnapshot(this._latestDraft()),
    });
  }

  private assertAck(
    ack: SaveAck,
    command: SaveCommand,
    expectedSessionId: string,
  ): void {
    if (
      !ack ||
      ack.editorSessionId !== expectedSessionId ||
      ack.clientSeq !== command.seq ||
      !Number.isSafeInteger(ack.serverRevision) ||
      ack.serverRevision < 0
    ) {
      throw new InvalidSaveAck();
    }
  }
}
~~~

### 8.2. Đọc pipeline theo đúng thời điểm

1. **valueChanges** phát khi Form đổi; startWith(initial) + distinctUntilChanged(sameDraft) + skip(1) bảo đảm cùng snapshot ban đầu không tạo PUT, và bỏ các emissions trùng liền nhau.
2. **tap trước debounceTime** tăng latestSeq ngay, không đợi 400 ms mới đánh dấu dirty.
3. **debounceTime(400)** chỉ enqueue snapshot cuối sau một khoảng im lặng.
4. **concatMap** bảo đảm những command đã vào queue được thực thi theo thứ tự.
5. **defer** chỉ chạy logic bắt đầu HTTP khi command thực sự đến lượt; defer bọc cả API adapter để lỗi throw đồng bộ cũng đi vào inner catchError.
6. **API Observable** có tối đa một subscription in-flight trong một store instance.
7. **ACK** cập nhật ackSeq bằng seq đã được xác thực; không tự nâng ACK lên latestSeq.
8. **catchError inner** giữ outer stream sống nhưng đánh dấu paused để chặn queue.
9. **finalize** xóa inFlight; tuyệt đối không dùng finalize để báo “đã lưu”.
10. **takeUntilDestroyed sau concatMap** hủy cả inner API khi component owner bị destroy.

### 8.3. Vì sao copySnapshot ở enqueue?

Khi snapshot A đã chờ, Form có thể đổi sang B. Command A phải giữ **dữ liệu ở thời điểm nó được tạo**, không đọc Form mutable tại lúc API bắt đầu. Hai fields title/body đều là strings nên bản copy nông đã an toàn. Với data lồng sâu, mảng hoặc File objects, cần thiết kế immutable snapshot/deep clone phù hợp.

### 8.4. Vì sao paused chặn queue?

A đang saving, B/C đã queued. A gặp lỗi mạng: client không thể biết server đã commit A hay chưa. Core lab chọn **fail-stop** dù backend có monotonic sequence: để UI hiển thị lỗi và người dùng quyết định tiếp tục. Những commands B/C được concatMap dequeue nhưng **không gọi API** khi paused=true. Form vẫn giữ snapshot C và latestSeq. Retry sẽ gửi **latest snapshot C**, không cần gửi các snapshot trung gian đã bỏ.

### 8.5. CatchError ở outer có thể làm chết autosave

~~~typescript
// SAI: lỗi làm whole pipeline complete.
form.valueChanges.pipe(
  debounceTime(400),
  concatMap((draft) => api.save(draft)),
  catchError(() => EMPTY),
).subscribe();

// ĐÚNG về operator placement:
concatMap((command) =>
  api.save(command).pipe(
    catchError((error) => {
      markPaused(error);
      return EMPTY;
    }),
  ),
);
~~~

Hai đoạn là **minh họa operator**, không thay thế class đầy đủ (phải có version/ACK checks/queue/error policy). catchError nằm trong inner giúp người dùng còn có thể chỉnh sửa Form sau lỗi và tự retry, thay vì đăng ký lại toàn bộ stream.

### 8.6. Một instance store cho đúng một editor session

Store dùng connected guard và provider scope của editor. Nếu chuyển sang draftId khác trong cùng component, không gọi connect lần hai; cần destroy old owner rồi tạo instance mới hoặc thiết kế explicit reconnect/reset với generation token. Nhiều draft/editor sessions độc lập không được dùng chung một FIFO mà không có resource key và ownership.


## 9. Angular component + template: phản ánh đúng trạng thái chờ

Component nhận draftId, editorSessionId và snapshot ban đầu từ một parent/container đã load dữ liệu. Khi hydrate Form từ server, **emitEvent:false** bảo đảm không tạo HTTP PUT chỉ vì UI hiển thị bản nháp được load.

### 9.1. Standalone editor component

~~~typescript
// draft-editor.component.ts
import {
  Component,
  OnInit,
  inject,
  input,
} from '@angular/core';
import { ReactiveFormsModule } from '@angular/forms';

import { DraftAutosaveStore } from './draft-autosave.store';
import { createDraftForm } from './draft.form';
import type { DraftSnapshot } from './draft.model';

@Component({
  standalone: true,
  selector: 'app-draft-editor',
  imports: [ReactiveFormsModule],
  providers: [DraftAutosaveStore],
  templateUrl: './draft-editor.component.html',
})
export class DraftEditorComponent implements OnInit {
  readonly draftId = input.required<string>();
  readonly editorSessionId = input.required<string>();
  readonly initialDraft = input.required<DraftSnapshot>();

  readonly autosave = inject(DraftAutosaveStore);

  readonly form = createDraftForm({
    title: '',
    body: '',
  });

  ngOnInit(): void {
    // Hydration không được bị hiểu là user edit.
    this.form.setValue(this.initialDraft(), {
      emitEvent: false,
    });

    this.autosave.connect(
      this.form,
      this.draftId(),
      this.editorSessionId(),
    );
  }

  retry(): void {
    this.autosave.retryLatest();
  }
}
~~~

**Không đặt DraftAutosaveStore ở providedIn:root trong core lab.** Hai cửa sổ editor độc lập cần hai queues, hai status và hai session scopes. Nếu nghiệp vụ cần autosave sống qua route changes, hãy thiết kế owner rộng hơn và persistence/generation riêng thay vì vô tình tăng scope.

### 9.2. Template có ARIA live status và retry

~~~html
<!-- draft-editor.component.html -->
<form [formGroup]="form" novalidate>
  <label for="draft-title">Tiêu đề</label>
  <input
    id="draft-title"
    type="text"
    formControlName="title"
    maxlength="120"
  >

  <label for="draft-body">Nội dung</label>
  <textarea
    id="draft-body"
    formControlName="body"
    maxlength="20000"
  ></textarea>
</form>

<div role="status" aria-live="polite">
  @switch (autosave.status()) {
    @case ('idle') {
      <span>Không có thay đổi mới</span>
    }
    @case ('waiting') {
      <span>Đang chờ tự lưu…</span>
    }
    @case ('queued') {
      <span>Đã xếp hàng, đang đợi lượt lưu</span>
    }
    @case ('saving') {
      <span>Đang lưu…</span>
    }
    @case ('saved') {
      <span>Đã lưu mọi thay đổi</span>
    }
    @case ('invalid') {
      <span>Dữ liệu chưa hợp lệ, chưa thể lưu</span>
    }
    @case ('error') {
      <span>Không thể lưu. Thay đổi còn trong trình soạn thảo.</span>
    }
  }
</div>

@if (autosave.hasPendingChanges()) {
  <p>Còn thay đổi chưa được máy chủ xác nhận.</p>
}

@if (autosave.status() === 'error') {
  <p>Mã lỗi: {{ autosave.errorCode() }}</p>
  <button
    type="button"
    [disabled]="!autosave.canRetry()"
    (click)="retry()"
  >
    Thử lưu lại
  </button>
}
~~~

**Một trạng thái saving và hasPendingChanges có thể cùng đúng.** Khi đang gửi seq2 nhưng Form mới nhất là seq3, spinner vẫn có ý nghĩa, đồng thời dòng “còn thay đổi chưa được xác nhận” báo đúng thực tế.

### 9.3. UX cho Conflict, Unauthorized và Protocol

Khi errorCode là CONFLICT, UNAUTHORIZED hoặc PROTOCOL, canRetry=false. Ứng dụng cần một đường hành động **khác** thay vì để nút Retry bị khóa mà không giải thích: tải lại phiên bản từ server, merge, xác thực lại hoặc báo sự cố. Lưu ý **người dùng chưa mất dữ liệu khỏi Form trong phiên hiện tại** nhưng việc đóng tab có thể làm mất nếu chưa có local persistence.

### 9.4. Đóng tab không bảo đảm autosave xong

Khi component bị destroy, takeUntilDestroyed unsubscribe HTTP và làm ngừng timer/queue. Nó không bảo đảm server rollback PUT, cũng không bảo đảm bản mới nhất đã được gửi trước khi tab đóng. Nếu không được phép mất bản nháp khi trình duyệt crash, cần chiến lược local durable storage có chính sách bảo mật/retention phù hợp. **beforeunload hoặc ngOnDestroy không phải bảo đảm giao dịch thành công.**

## 10. Timeline: phân biệt waiting, queued, saving và saved

Với một phiên độc lập, ban đầu Form đã load, latestSeq=0 và ackSeq=0:

| Mốc | Event | latestSeq | ackSeq | inFlight | queued | waiting | status |
| --- | --- | ---: | ---: | --- | ---: | --- | --- |
| T0 | Editor mở | 0 | 0 | — | 0 | false | idle |
| T1 | Sửa title A | 1 | 0 | — | 0 | true | waiting |
| T2 | Sau 400 ms mở PUT A | 1 | 0 | 1 | 0 | false | saving |
| T3 | Sửa body B | 2 | 0 | 1 | 0 | true | saving |
| T4 | Sau debounce B đã queued | 2 | 0 | 1 | 1 | false | saving |
| T5 | ACK A, bắt đầu PUT B | 2 | 1 | 2 | 0 | false | saving |
| T6 | ACK B | 2 | 2 | — | 0 | false | saved |

Ở T4, **saving** có ưu tiên cao hơn queued, nhưng queuedCount=1 vẫn cho biết B đang đợi. Nếu muốn UI hiển thị “1 phiên bản chờ”, dùng queuedCount() bổ sung, không đổi status thành saved chỉ vì ACK A.

### 10.1. ACK của A không xác nhận version B

~~~typescript
// SAI:
api.save(snapshotA).subscribe(() => {
  status.set('saved');
});

// ĐÚNG về nguyên tắc:
ackSeq = Math.max(ackSeq, acknowledgedSeq);

isFullySaved =
  latestSeq === ackSeq &&
  noInFlight &&
  noQueued &&
  noDebounce &&
  noError &&
  formValid;
~~~

**Đã lưu là một invariant**. Nếu người dùng gõ khi A pending, latestSeq tăng trước debounce nên ACK A không thể làm isFullySaved=true.

### 10.2. Form draft khác server ACK trong một khoảng là bình thường

Ở thời điểm user vừa sửa B nhưng A còn HTTP, Form hiển thị B và server có thể còn giữ phiên bản trước A. Không cần Signal effect sao chép ngược ACK A vào Form vì sẽ **xóa sửa đổi B**. Backend ACK cập nhật **metadata đã xác nhận**, không được tự ghi đè nội dung đang gõ.

## 11. Hàng chờ FIFO: ưu điểm và vấn đề backlog

Core lab chọn **gửi mọi snapshot đã qua debounce**. A đang được gửi, B và C đã debounce xong: thứ tự queue là [B,C], không có HTTP B/C cho tới khi A complete.

~~~text
Snapshot input after debounce: A(seq1), B(seq2), C(seq3)

Active: A
Queue:  [B, C]

ACK A -> Active B, Queue [C]
ACK B -> Active C, Queue []
ACK C -> Saved nếu form chưa có seq4
~~~

FIFO dễ chứng minh bằng expectOne của HttpTestingController và bảo toàn thứ tự nguồn ở client. **Nhược điểm:** Nếu mỗi PUT mất nhiều giây mà người dùng tạo hàng chục snapshot, queue có thể dài, phải gửi nhiều phiên bản trung gian. Có thể thêm metrics như queuedCount/oldestWait và chính sách cảnh báo UX.

### 11.1. Nâng cao: một active + latest pending snapshot

Nếu server chỉ cần **full snapshot mới nhất**, có thể thiết kế **single-flight + latest-pending buffer**:

~~~text
Active = A
pendingLatest = none

B qua debounce -> pendingLatest = B
C qua debounce -> pendingLatest = C (thay B, KHÔNG hủy A)

ACK A -> gửi C, clear pendingLatest
ACK C -> Saved nếu không có edit mới
~~~

Đây **không** phải switchMap hủy A. Nó cũng không phải exhaustMap thuần, vì exhaustMap sẽ bỏ B/C nếu không có buffer riêng. Cần state machine và tests cho race: khi A complete cùng frame C tới, pendingLatest phải được drain đúng một lần; khi A lỗi, pendingLatest không bị xóa; khi destroy, không mở GET/PUT sau.

Core lab giữ **concatMap FIFO** để học thứ tự; chiến lược coalescing là bài mở rộng, không thay operator một cách máy móc.

### 11.2. Coalescing chỉ an toàn nếu payload biểu diễn đầy đủ

Khi mỗi SaveCommand có **full DraftSnapshot**, C có thể thay B trong latest-pending buffer. Nếu API lưu **incremental patches** phụ thuộc vào patch trước, việc bỏ B có thể làm C không còn áp dụng đúng. Khi đó phải gộp patch có phép toán đúng hoặc giữ strict FIFO.

## 12. Error policy: fail-stop, giữ Form và retry latest

Giả sử A đang saving, B queued, C là nội dung Form mới nhất. HTTP A trả 503:

~~~text
A in flight -> HTTP 503
    |
    +-- catchError inner
    |     paused = true
    |     errorCode = SERVER
    |     failedSeq = seq(A)
    |
    +-- finalize -> inFlight = null
    |
    +-- B queued bị dequeue nhưng không gọi PUT vì paused
    +-- C debounce xong cũng bị skip vì paused
    |
    +-- Form vẫn giữ C; latestSeq là seq(C)
    +-- UI status = error
    |
    +-- User retry sau khi không còn debounce:
          paused = false
          retryLatest => PUT(seq(C), full snapshot C)
~~~

### 12.1. Tại sao không tiếp tục tự lưu khi một request bị lỗi?

Một network failure có thể xảy ra **sau khi server đã nhận A** nhưng trước khi client nhận ACK. Nếu ngay lập tức gửi B/C, những requests có thể đến server theo thứ tự không còn chắc chắn. Core lab pause và yêu cầu retry; server cũng phải dùng **monotonic sequence/idempotency** để một A đến muộn không ghi đè C.

### 12.2. Retry không thay đổi Form

Nút Retry đẩy một SaveCommand vào retryCommands$, không gọi form.setValue, không tự tăng clientSeq. Vì vậy retry **không giả vờ có user edit mới**, không mở timer debounce mới và không làm mất snapshot cuối. Khi retry tiếp tục lỗi, paused trở lại true; không tạo vòng retry vô hạn.

### 12.3. Các lỗi không cho retry trực tiếp

- **CONFLICT:** phải reload/merge theo server revision, không retry mù.
- **UNAUTHORIZED:** phải xử lý lại quyền/phiên.
- **PROTOCOL:** ACK sai, không được coi là Saved.
- **UNKNOWN:** xác định lỗi trước khi cho phép gửi lại.
- **NETWORK/SERVER:** có thể cho phép retry thủ công khi server đáp ứng idempotency contract.

### 12.4. Giữ dữ liệu trong Form không phải durable persistence

Không gọi form.reset sau lỗi, không xóa snapshot và không set lại initialDraft. Nhưng dữ liệu vẫn chỉ ở memory; khi tab bị đóng hoặc browser crash, dữ liệu chưa ACK có thể mất. Nếu sản phẩm yêu cầu khôi phục sau crash, cần IndexedDB/local draft storage cùng chính sách bảo mật, expiry, encrypt-at-rest nếu phù hợp, và reconciliation với server.


## 13. Setup kiểm thử HTTP: mô phỏng chính xác từng lần PUT

Một autosave implementation dễ vượt qua test với **of(...)** nhưng lại sai khi request còn pending. Vì thế bộ test chính phải dùng **HttpTestingController** để giữ một PUT đang mở, kiểm tra **request thứ hai chưa tồn tại**, rồi mới flush ACK. Jasmine/fakeAsync cho phép điều khiển debounce 400 ms mà không sleep theo thời gian thật.

### 13.1. Suite thử nghiệm cho DraftAutosaveStore

~~~typescript
// draft-autosave.store.spec.ts
import {
  TestBed,
  fakeAsync,
  tick,
} from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  TestRequest,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

import { DraftAutosaveStore } from './draft-autosave.store';
import { DraftForm, createDraftForm } from './draft.form';

describe('DraftAutosaveStore (HTTP)', () => {
  let form: DraftForm;
  let store: DraftAutosaveStore;
  let http: HttpTestingController;

  function nextPut(): TestRequest {
    return http.expectOne((request) =>
      request.method === 'PUT' &&
      request.url === '/api/drafts/D-1',
    );
  }

  function flushAck(
    request: TestRequest,
    seq: number,
    serverRevision = seq,
  ): void {
    request.flush({
      editorSessionId: 'ES-1',
      clientSeq: seq,
      serverRevision,
    });
  }

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        DraftAutosaveStore,
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    form = createDraftForm({
      title: 'Initial',
      body: 'Hi',
    });

    store = TestBed.inject(DraftAutosaveStore);
    http = TestBed.inject(HttpTestingController);

    store.connect(form, 'D-1', 'ES-1');
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  // Mỗi it(...) ở các phần sau thuộc suite này.
});
~~~

**Provider order quan trọng:** provideHttpClient() trước provideHttpClientTesting(). Không dùng HTTP thật và không cần fake backend server ngoài TestBed. Mỗi spec có form/store mới; không reuse queue hoặc counters giữa các tests.

### 13.2. Vì sao không chỉ spy DraftApi.save?

Spy method **save(...)** đo số lần API adapter được gọi, nhưng một HTTP cold Observable có thể được subscribe nhiều lần, retry hoặc bị cancel. HttpTestingController cho biết **request thực sự được subscribe**, nội dung body và trạng thái canceled. Với một client-sequential queue, **độ dài hàng chờ được đo qua store.queuedCount()**, không được suy luận từ số requests đã mở.

### 13.3. Bảng phép đo tối thiểu

| Điều cần đo | Assertion |
| --- | --- |
| Chưa có PUT trước debounce | http.expectNone(predicate) |
| PUT A được mở tại 400 ms | http.expectOne(predicate) |
| PUT B chưa mở khi A pending | http.expectNone(predicate sau khi đã match A) |
| B chỉ mở sau ACK A | Flush ACK A → expectOne B |
| ACK đúng identity | body.clientSeq, body.editorSessionId và response |
| Error không tự tiếp tục queue | Flush 503 A → expectNone B |
| Retry gửi latest snapshot | nextPut().request.body đúng latest seq/data |
| Destroy hủy PUT pending | request.cancelled === true |
| Chưa được Saved sớm | store.isFullySaved() === false |

**Không dùng http.verify({ignoreCancelled:true}) để thay cho assert cancellation.** verify chỉ kiểm soát leftover requests; muốn chứng minh teardown phải kiểm tra **TestRequest.cancelled** rõ ràng.

## 14. Test debounce, initial hydration và waiting status

### 14.1. Không tự PUT khi Form vừa hydrate

~~~typescript
it('initial Form đã load không tự tạo PUT', fakeAsync(() => {
  expect(form.getRawValue()).toEqual({
    title: 'Initial',
    body: 'Hi',
  });

  expect(store.status()).toBe('idle');
  expect(store.latestSeq()).toBe(0);
  expect(store.ackSeq()).toBe(0);

  tick(1000);

  http.expectNone((r) => r.method === 'PUT');
  expect(store.isFullySaved()).toBeFalse();
}));
~~~

**idle** ở đây nghĩa là chưa có user edits trong phiên; không hàm ý bản server đầu chưa được load (giả định Form đã hydrate trước connect). Một sản phẩm có thể hiển thị “Bản gốc đã đồng bộ” thay cho idle.

### 14.2. setValue không làm thay nội dung thì không PUT

~~~typescript
it('cùng snapshot ban đầu không tạo edit version', fakeAsync(() => {
  form.controls.title.setValue('Initial');
  tick(1000);

  expect(store.latestSeq()).toBe(0);
  http.expectNone((r) => r.method === 'PUT');
}));
~~~

Đây là lý do core store dùng **startWith(initial) + distinctUntilChanged(sameDraft) + skip(1)**. Nếu không có baseline, một form.setValue cùng nội dung ban đầu vẫn là first emission của stream và có thể bị hiểu là edit mới.

### 14.3. Ba edits nhanh tạo đúng một PUT cho snapshot cuối

~~~typescript
it('debounce 400 ms gom burst thành một PUT', fakeAsync(() => {
  form.controls.title.setValue('I');
  expect(store.latestSeq()).toBe(1);
  expect(store.status()).toBe('waiting');

  tick(100);
  form.controls.title.setValue('In');

  tick(100);
  form.controls.title.setValue('Intro');

  expect(store.latestSeq()).toBe(3);
  expect(store.hasPendingChanges()).toBeTrue();

  tick(399);
  http.expectNone((r) => r.method === 'PUT');

  tick(1);

  const request = nextPut();

  expect(request.request.body).toEqual({
    editorSessionId: 'ES-1',
    clientSeq: 3,
    draft: {
      title: 'Intro',
      body: 'Hi',
    },
  });

  expect(store.inFlightSeq()).toBe(3);
  expect(store.status()).toBe('saving');

  flushAck(request, 3);

  expect(store.ackSeq()).toBe(3);
  expect(store.isFullySaved()).toBeTrue();
  expect(store.status()).toBe('saved');
}));
~~~

**Kiểm tra thời gian:** edits tại t0, t100, t200; tick(399) đến t599 (< t200+400), chưa PUT; tick(1) đến t600, mở một PUT. Không cần setTimeout thật hoặc đợi “khoảng một giây”.

### 14.4. Không báo Saved chỉ vì ACK của version cũ

~~~typescript
it('ACK A khi form đã đổi B không báo saved', fakeAsync(() => {
  form.controls.title.setValue('A');
  tick(400);

  const requestA = nextPut();

  form.controls.body.setValue('B');

  expect(store.latestSeq()).toBe(2);
  expect(store.ackSeq()).toBe(0);
  expect(store.hasPendingChanges()).toBeTrue();

  // B còn đang debounce, A nhận ACK.
  flushAck(requestA, 1);

  expect(store.ackSeq()).toBe(1);
  expect(store.latestSeq()).toBe(2);
  expect(store.isFullySaved()).toBeFalse();
  expect(store.status()).toBe('waiting');

  tick(400);

  const requestB = nextPut();
  expect(requestB.request.body.clientSeq).toBe(2);

  flushAck(requestB, 2);

  expect(store.isFullySaved()).toBeTrue();
}));
~~~

Nếu ai đó thay code thành “subscribe success → status saved”, test này sẽ fail. Sau ACK A, B chưa qua debounce, nên **waiting** là trạng thái đúng.

## 15. Test thứ tự A → B → C khi HTTP A chậm

### 15.1. A pending và B đã enqueue

~~~typescript
it('B không mở HTTP cho đến khi A ACK', fakeAsync(() => {
  form.controls.title.setValue('A');
  tick(400);

  const requestA = nextPut();

  expect(store.inFlightSeq()).toBe(1);

  form.controls.body.setValue('B');
  tick(400);

  expect(store.latestSeq()).toBe(2);
  expect(store.queuedCount()).toBe(1);
  expect(store.inFlightSeq()).toBe(1);

  // A đã được nextPut match; nếu có B sớm, test này fail.
  http.expectNone((r) =>
    r.method === 'PUT' &&
    r.body?.clientSeq === 2,
  );

  flushAck(requestA, 1);

  const requestB = nextPut();
  expect(requestB.request.body.clientSeq).toBe(2);
  expect(requestB.request.body.draft).toEqual({
    title: 'A',
    body: 'B',
  });

  expect(store.ackSeq()).toBe(1);
  expect(store.isFullySaved()).toBeFalse();

  flushAck(requestB, 2);

  expect(store.queuedCount()).toBe(0);
  expect(store.ackSeq()).toBe(2);
  expect(store.status()).toBe('saved');
}));
~~~

**Đây là kiểm chứng quan trọng nhất của concatMap:** B đã được tạo thành SaveCommand nhưng API subscription của B **chưa xuất hiện** khi A pending. Một mock dùng of(...) cho A sẽ complete ngay và không chứng minh được điều đó.

### 15.2. Ba snapshots queued: thứ tự network chính xác

~~~typescript
it('thực thi A, B, C tuần tự', fakeAsync(() => {
  form.controls.title.setValue('A');
  tick(400);
  const requestA = nextPut();

  form.controls.title.setValue('B');
  tick(400);

  form.controls.title.setValue('C');
  tick(400);

  expect(store.queuedCount()).toBe(2);

  http.expectNone((r) =>
    r.method === 'PUT' &&
    r.body?.clientSeq !== 1,
  );

  flushAck(requestA, 1);
  const requestB = nextPut();

  expect(requestB.request.body.clientSeq).toBe(2);
  expect(requestB.request.body.draft.title).toBe('B');

  flushAck(requestB, 2);
  const requestC = nextPut();

  expect(requestC.request.body.clientSeq).toBe(3);
  expect(requestC.request.body.draft.title).toBe('C');

  flushAck(requestC, 3);

  expect(store.ackSeq()).toBe(3);
  expect(store.latestSeq()).toBe(3);
  expect(store.queuedCount()).toBe(0);
  expect(store.inFlightSeq()).toBeNull();
  expect(store.isFullySaved()).toBeTrue();
}));
~~~

**Expected HTTP = 3** trong tình huống này vì có ba **khoảng chỉnh sửa cách nhau ít nhất 400 ms**. Đó không phải duplicate request bug. Nếu cả ba edits đều trong cùng một khoảng 400 ms, expected HTTP chỉ là 1. So với **thời gian** chứ không chỉ số chữ đã gõ.

### 15.3. Snapshot A phải bất biến trong lúc chờ B/C

~~~typescript
it('PUT A giữ dữ liệu A dù Form đã là C', fakeAsync(() => {
  form.controls.title.setValue('A');
  tick(400);

  const requestA = nextPut();

  form.controls.title.setValue('C');

  expect(requestA.request.body.draft.title).toBe('A');
  expect(form.controls.title.value).toBe('C');

  flushAck(requestA, 1);
  tick(400);

  const requestC = nextPut();
  expect(requestC.request.body.draft.title).toBe('C');
  flushAck(requestC, 2);
}));
~~~

Nếu code xếp một reference mutable thay vì snapshot, request A có thể bất ngờ chứa C hoặc một batch queued bị thay dữ liệu trước lúc gửi. Luôn kiểm tra body của **mỗi request**, không chỉ request cuối.

## 16. Test HTTP error, pause, retry latest và tính sống của stream

### 16.1. Lỗi A không làm tự chạy B trong queue

~~~typescript
it('503 A pause, skip B, giữ latest draft để retry', fakeAsync(() => {
  form.controls.title.setValue('A');
  tick(400);
  const requestA = nextPut();

  form.controls.title.setValue('B');
  tick(400);

  expect(store.queuedCount()).toBe(1);

  requestA.flush(
    { message: 'Temporary failure' },
    { status: 503, statusText: 'Unavailable' },
  );

  expect(store.status()).toBe('error');
  expect(store.errorCode()).toBe('SERVER');
  expect(store.failedSeq()).toBe(1);
  expect(store.latestSeq()).toBe(2);
  expect(store.ackSeq()).toBe(0);

  // B đã bị bỏ khỏi queue vì fail-stop; không mở HTTP.
  expect(store.queuedCount()).toBe(0);
  http.expectNone((r) => r.method === 'PUT');

  expect(form.controls.title.value).toBe('B');
  expect(store.canRetry()).toBeTrue();

  store.retryLatest();

  const retry = nextPut();
  expect(retry.request.body.clientSeq).toBe(2);
  expect(retry.request.body.draft.title).toBe('B');

  flushAck(retry, 2);

  expect(store.errorCode()).toBeNull();
  expect(store.isFullySaved()).toBeTrue();
}));
~~~

**Sau 503, không tự xử lý B** dù B đã xếp hàng, vì core lab chọn fail-stop. Nội dung B vẫn tồn tại trong Form/Signal latestSnapshot. Retry B là một request mới theo intent người dùng, và ACK B theo server monotonic contract xác nhận snapshot mới nhất.

### 16.2. Retry cùng seq nếu Form không thay đổi

~~~typescript
it('retry sau network error không tạo clientSeq mới', fakeAsync(() => {
  form.controls.title.setValue('A');
  tick(400);

  const first = nextPut();

  first.error(new ProgressEvent('network error'));

  expect(store.errorCode()).toBe('NETWORK');
  expect(store.latestSeq()).toBe(1);
  expect(store.canRetry()).toBeTrue();

  store.retryLatest();

  const retried = nextPut();
  expect(retried.request.body.clientSeq).toBe(1);
  expect(retried.request.body.draft.title).toBe('A');

  flushAck(retried, 1, 8);

  expect(store.serverRevision()).toBe(8);
  expect(store.latestSeq()).toBe(1);
  expect(store.ackSeq()).toBe(1);
  expect(store.status()).toBe('saved');
}));
~~~

**Network error không cho biết request đầu đã commit chưa.** Retry cùng session/seq cần backend idempotency. Nếu backend không có idempotency/revision semantics, bài test client vẫn xanh nhưng chưa đủ bảo đảm an toàn dữ liệu.

### 16.3. Chỉnh sửa trong lúc paused rồi retry bản mới nhất

~~~typescript
it('edits sau lỗi được giữ; retry latest mới nhất', fakeAsync(() => {
  form.controls.title.setValue('A');
  tick(400);

  const failed = nextPut();
  failed.flush(
    {},
    { status: 503, statusText: 'Unavailable' },
  );

  form.controls.title.setValue('AB');

  expect(store.latestSeq()).toBe(2);
  expect(store.status()).toBe('error');

  // Chưa hết debounce thì không cho Retry,
  // tránh gửi cùng seq hai lần do queued edit sau đó.
  expect(store.canRetry()).toBeFalse();

  tick(400);

  http.expectNone((r) => r.method === 'PUT');
  expect(store.canRetry()).toBeTrue();

  store.retryLatest();

  const retry = nextPut();
  expect(retry.request.body).toEqual({
    editorSessionId: 'ES-1',
    clientSeq: 2,
    draft: {
      title: 'AB',
      body: 'Hi',
    },
  });

  flushAck(retry, 2);

  expect(store.status()).toBe('saved');
}));
~~~

**Cảnh báo:** Nếu người dùng sửa thêm một lần sau khi đã nhấn Retry, bản mới ấy có version cao hơn và sẽ tiếp tục được xếp hàng/đợi theo policy, không được tính là đã ACK cùng lượt retry cũ.

### 16.4. HTTP Error không giết outer Form stream

~~~typescript
it('sau failed request vẫn nhận form valueChanges', fakeAsync(() => {
  form.controls.title.setValue('A');
  tick(400);

  nextPut().flush(
    {},
    { status: 503, statusText: 'Unavailable' },
  );

  const before = store.latestSeq();

  form.controls.body.setValue('After error');

  expect(store.latestSeq()).toBe(before + 1);
  expect(store.hasPendingChanges()).toBeTrue();
  expect(form.controls.body.value).toBe('After error');

  tick(400);
  http.expectNone((r) => r.method === 'PUT');

  expect(store.status()).toBe('error');
}));
~~~

Nếu catchError nằm ở cấp **outer**, form.valueChanges subscription có thể complete sau lỗi và latestSeq không tăng ở những edits kế tiếp. Test này giúp phân biệt **paused nhưng còn sống** với **pipeline đã chết**.


## 17. Validation, conflict, unauthorized và ACK sai

### 17.1. Invalid Form giữ edits nhưng không gửi PUT

~~~typescript
it('title invalid không gửi PUT', fakeAsync(() => {
  form.controls.title.setValue('');

  expect(form.invalid).toBeTrue();
  expect(store.latestSeq()).toBe(1);
  expect(store.status()).toBe('invalid');

  tick(400);

  http.expectNone((r) => r.method === 'PUT');
  expect(store.hasPendingChanges()).toBeTrue();

  // User tự sửa lỗi validation.
  form.controls.title.setValue('Valid title');

  expect(form.valid).toBeTrue();
  tick(400);

  const request = nextPut();
  expect(request.request.body.clientSeq).toBe(2);
  expect(request.request.body.draft.title)
    .toBe('Valid title');

  flushAck(request, 2);

  expect(store.status()).toBe('saved');
}));
~~~

**Không gọi form.reset sau khi invalid.** Người dùng vẫn có toàn bộ nội dung để sửa. Validator đồng bộ của lab sẽ được tính khi setValue phát event. Nếu dùng async validators, cần thiết kế thêm cách thức save khi status từ PENDING chuyển VALID mà không có valueChanges mới; chỉ filter ở time debounce không đủ cho một validator bất đồng bộ.

### 17.2. ACK không khớp session/seq là lỗi protocol

~~~typescript
it('ACK sai clientSeq không được hiển thị Saved', fakeAsync(() => {
  form.controls.title.setValue('A');
  tick(400);

  const request = nextPut();

  request.flush({
    editorSessionId: 'ES-1',
    clientSeq: 999,
    serverRevision: 8,
  });

  expect(store.ackSeq()).toBe(0);
  expect(store.errorCode()).toBe('PROTOCOL');
  expect(store.status()).toBe('error');
  expect(store.canRetry()).toBeFalse();
  expect(store.isFullySaved()).toBeFalse();
}));
~~~

Một response HTTP 200 **không phải ACK hợp lệ** nếu nó xác nhận sai version. Đây là test chống lỗi server adapter/backend hoặc dữ liệu trộn giữa những editor sessions.

### 17.3. Conflict không được retry mù

~~~typescript
it('HTTP 409 chuyển Conflict, khóa retry trực tiếp', fakeAsync(() => {
  form.controls.title.setValue('New title');
  tick(400);

  nextPut().flush(
    { serverRevision: 20 },
    { status: 409, statusText: 'Conflict' },
  );

  expect(store.errorCode()).toBe('CONFLICT');
  expect(store.status()).toBe('error');
  expect(store.canRetry()).toBeFalse();
  expect(form.controls.title.value).toBe('New title');

  store.retryLatest();
  http.expectNone((r) => r.method === 'PUT');
}));
~~~

Một conflict có thể cần tải phiên bản server mới rồi chọn **merge / keep mine / discard mine**, có phân quyền và revision mới. Core store chưa có hành vi giải quyết conflict; đó là một luồng tác vụ riêng, không mở PUT lặp chỉ vì người dùng bấm Retry.

### 17.4. Unauthorized: giữ Form nhưng yêu cầu xử lý phiên

~~~typescript
it('401 không tự retry bằng phiên cũ', fakeAsync(() => {
  form.controls.title.setValue('Private draft');
  tick(400);

  nextPut().flush(
    {},
    { status: 401, statusText: 'Unauthorized' },
  );

  expect(store.errorCode()).toBe('UNAUTHORIZED');
  expect(store.canRetry()).toBeFalse();
  expect(form.controls.title.value).toBe('Private draft');
}));
~~~

EditorSessionId chỉ là **correlation/ordering identity**, không thay auth token, không cho quyền ghi. Dữ liệu riêng tư không được đem sang user mới sau logout nếu cache/local recovery chưa kiểm tra session scope.

### 17.5. Không cần chạy HTTP để kiểm tra validation rules

~~~typescript
it('maxlength 120 được kiểm tra đồng bộ', () => {
  const draft = createDraftForm({
    title: 'OK',
    body: '',
  });

  draft.controls.title.setValue('x'.repeat(121));

  expect(draft.controls.title.hasError('maxlength')).toBeTrue();
  expect(draft.invalid).toBeTrue();
});
~~~

Những validator tests nên là unit tests thuần không có HttpClient để dễ xác định nguyên nhân. Store test ở phần 17.1 xác minh **validation ảnh hưởng hành vi tự lưu**, còn test này xác minh rule.

## 18. Test owner destroy: request pending phải unsubscribe

TestBed inject một store vào root testing injector không giống một store được provide ở component. Để kiểm tra lifetime thật, tạo host component có **providers:[DraftAutosaveStore]**, rồi destroy fixture khi HTTP chưa được flush.

### 18.1. Host component cho teardown tests

~~~typescript
// draft-autosave-lifecycle.spec.ts
import {
  Component,
  OnInit,
  inject,
  input,
} from '@angular/core';
import {
  TestBed,
  fakeAsync,
  tick,
} from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

import { DraftAutosaveStore } from './draft-autosave.store';
import { createDraftForm } from './draft.form';

@Component({
  standalone: true,
  selector: 'app-autosave-test-owner',
  providers: [DraftAutosaveStore],
  template: '',
})
class AutosaveTestOwner implements OnInit {
  readonly draftId = input.required<string>();
  readonly sessionId = input.required<string>();

  readonly store = inject(DraftAutosaveStore);

  readonly form = createDraftForm({
    title: 'Initial',
    body: 'Hi',
  });

  ngOnInit(): void {
    this.store.connect(
      this.form,
      this.draftId(),
      this.sessionId(),
    );
  }
}

describe('DraftAutosaveStore component scope', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [AutosaveTestOwner],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('destroy owner hủy HTTP đang pending', fakeAsync(() => {
    const fixture = TestBed.createComponent(AutosaveTestOwner);

    fixture.componentRef.setInput('draftId', 'D-X');
    fixture.componentRef.setInput('sessionId', 'ES-X');
    fixture.detectChanges();

    const http = TestBed.inject(HttpTestingController);

    fixture.componentInstance.form.controls.title
      .setValue('Edited');

    tick(400);

    const pending = http.expectOne((request) =>
      request.method === 'PUT' &&
      request.url === '/api/drafts/D-X',
    );

    expect(pending.cancelled).toBeFalse();

    fixture.destroy();

    expect(pending.cancelled).toBeTrue();
    http.verify({ ignoreCancelled: true });
  }));

  it('hai owners có hai queues độc lập', fakeAsync(() => {
    const a = TestBed.createComponent(AutosaveTestOwner);
    const b = TestBed.createComponent(AutosaveTestOwner);

    a.componentRef.setInput('draftId', 'D-A');
    a.componentRef.setInput('sessionId', 'ES-A');
    b.componentRef.setInput('draftId', 'D-B');
    b.componentRef.setInput('sessionId', 'ES-B');

    a.detectChanges();
    b.detectChanges();

    const http = TestBed.inject(HttpTestingController);

    a.componentInstance.form.controls.title
      .setValue('Title A');
    b.componentInstance.form.controls.title
      .setValue('Title B');

    tick(400);

    const requests = http.match((request) =>
      request.method === 'PUT' &&
      request.url.startsWith('/api/drafts/'),
    );

    expect(requests.length).toBe(2);

    const bySession = Object.fromEntries(
      requests.map((r) => [
        r.request.body.editorSessionId,
        r,
      ]),
    );

    expect(bySession['ES-A'].request.body.draft.title)
      .toBe('Title A');

    expect(bySession['ES-B'].request.body.draft.title)
      .toBe('Title B');

    bySession['ES-A'].flush({
      editorSessionId: 'ES-A',
      clientSeq: 1,
      serverRevision: 1,
    });

    bySession['ES-B'].flush({
      editorSessionId: 'ES-B',
      clientSeq: 1,
      serverRevision: 1,
    });

    expect(a.componentInstance.store.isFullySaved()).toBeTrue();
    expect(b.componentInstance.store.isFullySaved()).toBeTrue();

    a.destroy();
    b.destroy();

    http.verify();
  }));
});
~~~

**Lưu ý chạy test:** Trường input.required được set trước fixture.detectChanges. Hai editor khác draft/session có thể có **hai PUT song song**, vì chỉ yêu cầu **FIFO trong mỗi editor session**. Đây là hành vi đúng, không phải phá vỡ chính sách serialization.

### 18.2. Destroy không bảo đảm server rollback

TestRequest.cancelled chứng minh **client-side unsubscribe**, không khẳng định server đã dừng ghi dữ liệu. Nếu PUT đã tới server trước khi tab đóng, server vẫn có thể commit. Chính sách idempotency/version phải chịu trách nhiệm cho request đến muộn.

### 18.3. Những thứ không nên assert sau destroy

Store component-scoped đã bị destroy, nên không cần yêu cầu queuedCount tự về 0 hoặc status đổi thành idle sau teardown; component không còn UI consumer. Điều cần assert là **không tiếp tục gửi PUT mới hoặc xử lý ACK như một editor còn sống**, và không giữ external subscriptions không cần thiết.

## 19. TestScheduler: chứng minh concatMap bằng subscription marbles

HttpTestingController tiện cho Angular, nhưng TestScheduler cho phép chứng minh **thời điểm bắt đầu/kết thúc subscriptions** bằng thời gian ảo. Test này độc lập với TestBed; nó kiểm tra nguyên tắc nối hàng của RxJS.

### 19.1. A chậm, B/C chờ

~~~typescript
// rxjs-sequential-save.spec.ts
import { concatMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('concatMap subscribe từng save theo thứ tự', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot,
    cold,
    expectObservable,
    expectSubscriptions,
  }) => {
    // A ở frame 0, B ở 4, C ở 8.
    const edits$ = hot('a---b---c----|', {
      a: 'A',
      b: 'B',
      c: 'C',
    });

    // Cold timeline tính từ mỗi lúc subscribe.
    const saveA$ = cold('----------x|', {
      x: 'ACK-A',
    });

    const saveB$ = cold('---y|', {
      y: 'ACK-B',
    });

    const saveC$ = cold('--z|', {
      z: 'ACK-C',
    });

    const sequential$ = edits$.pipe(
      concatMap((value) => {
        if (value === 'A') return saveA$;
        if (value === 'B') return saveB$;
        return saveC$;
      }),
    );

    // A ACK frame 10, complete frame 11.
    // B subscribe frame 11, ACK 14, complete 15.
    // C subscribe frame 15, ACK 17, complete 18.
    expectObservable(sequential$).toBe(
      '----------x---y--z|',
      {
        x: 'ACK-A',
        y: 'ACK-B',
        z: 'ACK-C',
      },
    );

    expectSubscriptions(saveA$.subscriptions)
      .toBe('^----------!');

    expectSubscriptions(saveB$.subscriptions)
      .toBe('-----------^---!');

    expectSubscriptions(saveC$.subscriptions)
      .toBe('---------------^--!');
  });
});
~~~

**Điểm quan trọng:** Expected B subscription không bắt đầu ở frame 4 (lúc user edit B) mà **frame 11** (lúc A complete). Expected C subscribe frame 15 sau B. Kết quả cuối đúng nhưng nguồn B/C thực thi song song vẫn có thể gây lỗi server; expectSubscriptions chứng minh không có overlap.

### 19.2. Debounce bằng thời gian ảo

~~~typescript
import { debounceTime } from 'rxjs';

it('debounce chỉ emit khi im lặng đủ thời gian ảo', () => {
  const scheduler = new TestScheduler((a, b) => {
    expect(a).toEqual(b);
  });

  scheduler.run(({ hot, expectObservable }) => {
    const edits$ = hot('a-b---c--------|', {
      a: 'A',
      b: 'B',
      c: 'C',
    });

    // A frame 0 bị B frame 2 thay thế;
    // B emit frame 5, C frame 6 emit ở frame 9.
    const result$ = edits$.pipe(
      debounceTime(3, scheduler),
    );

    expectObservable(result$).toBe(
      '-----b---c-----|',
      {
        b: 'B',
        c: 'C',
      },
    );
  });
});
~~~

Với RxJS TestScheduler.run, một dấu '-' trong marble là một frame ảo. Các tests component dùng **fakeAsync/tick(400)** vì phụ thuộc Angular TestBed; tests operator thuần dùng marbles vì không cần Angular.

### 19.3. Nếu chuyển sang switchMap, test này phải fail

Nếu thay concatMap bằng switchMap, A sẽ bị unsubscribe tại frame 4 khi B đến. expectSubscriptions(saveA$.subscriptions) không còn là khoảng 0–11. Đây là regression test hữu ích: nó bảo vệ **business semantics của việc ghi tuần tự**, không chỉ bảo vệ output sau cùng.

## 20. Một state machine rõ ràng cho pending status

Status có thể được vẽ thành các chuyển đổi, nhưng dữ liệu có **nhiều chiều**. Một edit có thể đến trong lúc saving, khiến cả **inFlight=true** và **hasPendingChanges=true**. Đừng ép tất cả facts vào một enum rồi làm mất thông tin.

~~~mermaid
flowchart TD
  I["idle: form đã load"] -->|"user edit"| W["waiting: debounce"]
  W -->|"edit tiếp"| W
  W -->|"400 ms + valid"| S["saving: HTTP"]
  W -->|"invalid"| V["invalid: giữ form"]
  V -->|"user sửa hợp lệ"| W
  S -->|"edit mới qua debounce"| Q["saving + queued"]
  Q -->|"ACK active"| S
  S -->|"ACK latest + queue rỗng"| D["saved"]
  S -->|"HTTP error"| E["error: paused"]
  Q -->|"HTTP error"| E
  E -->|"retry latest"| S
  D -->|"user edit"| W
~~~

Đây là **sơ đồ giao diện khái niệm**, không phải nguồn sự thật duy nhất cho status. Trong triển khai, Signals facts xác định status; NgRx/HTTP lifecycle không trực tiếp gọi một setStatus tùy tiện.

### 20.1. Bất biến dễ kiểm tra sau mỗi event

~~~text
I1: 0 <= ackSeq <= latestSeq
I2: inFlightSeq != null -> có tối đa một HTTP active trong store
I3: queuedCount >= 0
I4: isFullySaved -> !hasPendingChanges, không waiting/inFlight/queue
I5: status=error -> paused=true (nếu Form valid)
I6: status=invalid -> Form invalid, chưa enqueue HTTP invalid
I7: ACK(seq) chỉ nâng ackSeq tới seq đã xác thực
I8: PUT(seq) có snapshot thuộc đúng phiên clientSeq đó
I9: sau paused không có PUT mới trừ explicit retry/reconcile
I10: destroy editor -> no new network requests do owner này
~~~

Khi test một action sequence dài, assert các invariant **sau từng sự kiện**, không chỉ sau ACK cuối. Một trạng thái sai tạm thời có thể bị success tiếp theo che mất.

### 20.2. Phép tính số lượng PUT kỳ vọng

Với **FIFO sau debounce** và **không có lỗi**:

~~~text
Số PUT = số snapshot khác nhau vượt qua debounce
          (không bao gồm invalid và các event giống hệt trước)

Không phải:
Số PUT = số phím gõ
Số PUT = số form.valueChanges thô
Số PUT = số subscribers/AsyncPipe
~~~

Khi lỗi xảy ra, **số commands queued** có thể nhiều hơn số HTTP thật; core lab skip queued commands khi paused. Khi có Retry, một snapshot cùng seq có thể được gửi nhiều attempts, nên **logical edits, save attempts, successful ACKs** phải được đếm riêng.

## 21. NgRx Store/Effects: khi nào cần nâng autosave khỏi component?

Không phải autosave nào cũng cần global Store. Với một editor panel độc lập, DraftAutosaveStore component-scoped giữ **form draft, queue và status** gần owner nhất. Nếu nhiều routes cùng sửa một draft, cần lịch sử thao tác tập trung, undo/redo xuyên màn hình hoặc telemetry business từ nhiều feature, NgRx có thể phù hợp.

### 21.1. Phân trách nhiệm khi dùng NgRx

~~~text
Angular Form
  -> valueChanges, validate, debounce, snapshot
  -> DraftActions.saveRequested(draftId,sessionId,seq,snapshot)
  -> NgRx Effect serialize per resource
  -> DraftApi PUT
  -> SaveSucceeded / SaveFailed
  -> reducer guard currentSeq, update ACK/error
  -> selector / selectSignal -> UI
~~~

**Đừng vừa giữ component queue gọi PUT, vừa tạo NgRx Effect nghe saveRequested để gọi PUT lần hai.** Chọn **một owner I/O**. Nếu đã chuyển queue lên NgRx, component chỉ phát command; Effect chỉ gọi API, reducer quản metadata.

### 21.2. Action groups cho một phiên

~~~typescript
// draft-save.actions.ts — biến thể NgRx, không dùng cùng core store.
import {
  createActionGroup,
  props,
} from '@ngrx/store';

import type {
  DraftSnapshot,
  SaveErrorCode,
} from './draft.model';

export const DraftSaveActions = createActionGroup({
  source: 'Draft Autosave',
  events: {
    'Save Requested': props<{
      draftId: string;
      editorSessionId: string;
      seq: number;
      snapshot: DraftSnapshot;
    }>(),
    'Save Succeeded': props<{
      draftId: string;
      editorSessionId: string;
      seq: number;
      serverRevision: number;
    }>(),
    'Save Failed': props<{
      draftId: string;
      editorSessionId: string;
      seq: number;
      code: SaveErrorCode;
    }>(),
  },
});
~~~

### 21.3. NgRx Effect tối thiểu để thấy concatMap

~~~typescript
// draft-save.effects.ts — MINIMAL VARIANT.
import { Injectable, inject } from '@angular/core';
import {
  Actions,
  createEffect,
  ofType,
} from '@ngrx/effects';
import {
  catchError,
  concatMap,
  defer,
  map,
  of,
} from 'rxjs';

import { DraftSaveActions } from './draft-save.actions';
import { DraftApi, toSaveErrorCode } from './draft.api';

@Injectable()
export class DraftSaveEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(DraftApi);

  readonly save$ = createEffect(() =>
    this.actions$.pipe(
      ofType(DraftSaveActions.saveRequested),

      concatMap((action) =>
        defer(() => this.api.save(action.draftId, {
          editorSessionId: action.editorSessionId,
          clientSeq: action.seq,
          draft: action.snapshot,
        })).pipe(
          map((ack) =>
            DraftSaveActions.saveSucceeded({
              draftId: action.draftId,
              editorSessionId: action.editorSessionId,
              seq: ack.clientSeq,
              serverRevision: ack.serverRevision,
            }),
          ),

          catchError((error) =>
            of(DraftSaveActions.saveFailed({
              draftId: action.draftId,
              editorSessionId: action.editorSessionId,
              seq: action.seq,
              code: toSaveErrorCode(error),
            })),
          ),
        ),
      ),
    ),
  );
}
~~~

**Đây là phiên bản tối thiểu để minh họa operator, KHÔNG thay thế production core store hoàn chỉnh.** Nó còn thiếu ACK validation, pause/retry policy, permission/generation guard, per-draft serialization và lifecycle. Một concatMap trên global action stream sẽ **xếp hàng toàn bộ drafts**, làm draft B chờ draft A dù hai resources độc lập. Với nhiều drafts, cần queue **theo draftId+session key** hoặc một owner riêng cho mỗi draft, có teardown và eviction rõ.

### 21.4. Cảnh báo về groupBy trong Effects

Dùng groupBy(key) rồi concatMap trong mỗi group có thể cấp hàng chờ riêng nhưng cũng tạo **group streams sống lâu** nếu không có owner lifecycle. Nếu keys đến từ draftId/userId và không có eviction, groupBy có thể giữ nhiều groups. Phải thiết kế **duration selector, owner completion và security/session isolation**, không chỉ chèn groupBy để tăng concurrency.

### 21.5. NgRx reducer chỉ nhận ACK khi đúng current version

Một SaveSucceeded của seq5 không được đánh dấu **all saved** nếu Store đã ghi nhận edit seq6. Nên giữ các facts latestSeq/ackSeq/inFlight/paused hoặc một state-machine reducer nhất quán; reducer cũng phải phân vùng theo draftId/session. Khi xóa draft hoặc logout, clear queue/state và không replay ACK của session cũ.


## 22. Những anti-pattern thường làm autosave sai hoặc mất dữ liệu

| Anti-pattern | Vì sao nguy hiểm? | Test hoặc biện pháp phù hợp |
| --- | --- | --- |
| Mọi Form change mở PUT ngay | Gửi HTTP trên từng ký tự | fakeAsync debounce, 3 edits → 1 PUT |
| Đặt debounce sau concatMap | HTTP được enqueue trước khi giảm tần suất | Assert no PUT trước 400 ms |
| Dùng switchMap cho PUT | Client unsubscribe không phải server rollback | Test race A/B và server contract |
| Dùng mergeMap | A có thể commit sau B | expectSubscriptions không overlap |
| Dùng exhaustMap thuần | B/C có thể bị bỏ vĩnh viễn | Test edit khi A pending |
| Dùng concatMap nhưng catchError ở outer | Lỗi đầu ngừng cả stream | Test lỗi rồi edit mới |
| ACK bất kỳ làm status Saved | ACK cũ không xác nhận latest | Assert latestSeq vs ackSeq |
| Không tăng latestSeq cho tới sau debounce | Báo Saved sai trong 400 ms user đang nhập | Assert waiting ngay sau setValue |
| Dùng Form value mutable làm command | Command queued đổi theo Form mới | Assert PUT A giữ snapshot A |
| Không có initial baseline | setValue cùng dữ liệu ban đầu bị coi là edit mới | Test no-op initial |
| Form hydration emitEvent:true | Load draft tạo PUT giả hoặc loop | emitEvent:false và initial test |
| Không kiểm tra Form.invalid | Lưu title/body sai policy | Invalid → zero PUT |
| Bị lỗi nhưng vẫn drain queue | Server commit chưa rõ, có thể đảo version | Fail-stop/reconcile test |
| HTTP error khiến xóa Form | Người dùng mất nội dung chưa ACK | Test Form vẫn giữ latest |
| Infinite retry khi offline | Chiếm network/battery, status giả | Retry giới hạn/manual trigger |
| Retry cùng seq nhưng khác payload | Vi phạm idempotency contract | Snapshot identity test/server 409 |
| Retry theo version cũ khi Form đã mới | Có thể ghi data cũ thành latest | retryLatest đúng seq/snapshot |
| Save callback dùng form.value tại lúc response | ACK A có thể gắn dữ liệu B | Command snapshot+seq bất biến |
| Bỏ ACK validation | HTTP 200 với seq sai vẫn báo Saved | Test PROTOCOL |
| Coi conflict 409 là 500 | Retry vô hạn và che xung đột | canRetry=false, merge UX |
| Coi 401 là lỗi mạng | Lặp request khi không có quyền | Auth recovery flow |
| Root service giữ mọi editor queue | Hai drafts ảnh hưởng nhau | Component provider/per-key queue |
| groupBy draftId không teardown | Giữ groups và memory lâu dài | Duration/eviction tests |
| finalize luôn set Saved | finalize chạy cả cancel/error | isFullySaved computed |
| asReadonly được coi là deep freeze | Object reference còn mutable | Copy snapshot và immutable API |
| LocalStorage giữ bản nháp nhạy cảm vô hạn | Rò rỉ dữ liệu khi đổi user | Retention/encryption/session scope |
| Chỉ test Success bằng of(...) | Không lộ overlap/queue race | Subject, HTTP pending, marbles |
| Test chỉ đếm API method calls | Không thấy multiple cold subscriptions | HttpTestingController / teardown |
| Unsubscribe PUT được coi là rollback | Server vẫn có thể commit | Server ordering/idempotency |
| Một retry làm tăng seq bất kể Form không đổi | Duplicated logical edits | Retry same seq test |
| Reset flags ngay khi ACK A | Có thể xóa dirty của B | Signal latestSeq/ackSeq facts |
| Không phân biệt waiting vs queued | UI báo “đang lưu” dù request chưa mở | Assert queuedCount/inFlightSeq |
| Chỉ có pending boolean | Không mô tả invalid/error/saved | Status computed từ facts |
| Một global switchMap cho nhiều drafts | Sửa draft B hủy draft A | Queue per draft/session |
| Không cleanup timer/subscriptions | Component destroy vẫn có PUT | Fixture destroy tests |

### 22.1. Một lỗi “đã lưu” đặc biệt nguy hiểm

~~~typescript
// PHẢN VÍ DỤ:
form.valueChanges.pipe(
  debounceTime(400),
  concatMap((draft) => api.save(draft)),
).subscribe(() => {
  status.set('saved');
});
~~~

Nếu người dùng đã sửa B khi A đang HTTP, callback thành công của A vẫn set saved và có thể làm họ đóng tab, mất B. Đây là lý do tính **isFullySaved** từ version đã ACK, không gắn nhãn trực tiếp từ response.

### 22.2. Một lỗi tương tự ở NgRx reducer

~~~typescript
// PHẢN VÍ DỤ:
on(DraftSaveActions.saveSucceeded, (state) => ({
  ...state,
  status: 'saved',
}));
~~~

Reducer này bỏ qua clientSeq, session và latest draft version. Nếu UI đã có seq3 nhưng ACK seq2 đến, nó vẫn báo saved. Reducer đúng phải guard current resource key và **ackSeq === latestSeq**, hoặc duy trì facts để selector computed status chính xác.

### 22.3. Diagnostics có thể tự làm sai phép đo

Đừng tạo một subscription thứ hai vào cold HTTP chỉ để console.log dữ liệu; điều đó có thể mở PUT lần hai. Nếu cần đo, dùng tap trong **chính pipeline I/O**, hoặc HttpTestingController/Network intercept ở boundary, không thêm owner ngầm.

## 23. Chẩn đoán và đánh giá hiệu năng của autosave

Một bài autosave tốt cần đo cả **tính đúng** lẫn **chi phí**. Giảm số PUT không có giá trị nếu người dùng mất edits hoặc UI báo “đã lưu” sai.

### 23.1. Metric theo đúng mẫu số

| Metric | Ý nghĩa | Ví dụ điển hình |
| --- | --- | --- |
| **User edits** | Những lần Form phát snapshot mới | 10 edits |
| **Debounced proposals** | Những lần im lặng 400 ms đủ lâu | 3 snapshots |
| **Queued commands** | Proposals đang chờ HTTP | 2 khi A pending |
| **HTTP attempts** | Những PUT thật sự mở | 3 PUT khi không lỗi |
| **ACKs** | Responses hợp lệ khớp session+seq | 2 nếu request thứ ba lỗi |
| **Active inFlight** | Số subscriptions PUT tại thời điểm đo | 0 hoặc 1 mỗi owner |
| **Queue wait time** | Thời gian một snapshot chờ trước khi bắt đầu HTTP | Có thể tăng khi server chậm |
| **Time to fully saved** | Từ edit cuối đến isFullySaved=true | Debounce + queue + latency |
| **Errors** | Các failures thuộc từng version | Không cộng theo UI renders |
| **Retries** | Intent người dùng gửi lại một version | Không đồng nghĩa edit mới |
| **Canceled requests** | Subscriptions bị teardown do owner destroy | Không đồng nghĩa rollback |

### 23.2. Trace an toàn và hữu ích

~~~text
time  event                seq  queue  inFlight  ackSeq
0     FORM_EDIT             1      0     -         0
400   PUT_START             1      0     1         0
600   FORM_EDIT             2      0     1         0
1000  COMMAND_QUEUED        2      1     1         0
1500  ACK                   1      1     1         1
1501  PUT_START             2      0     2         1
1800  ACK                   2      0     -         2
~~~

**Đây là trace giả định minh họa, không phải kết quả profiling thực.** Không log nội dung title/body, token hoặc full HTTP response vào devtools production. Khi cần correlation, dùng opaque ID không làm lộ phiên hoặc người dùng; log dạng version/scope hash an toàn theo chính sách hệ thống.

### 23.3. Backlog capacity và cảnh báo người dùng

Nếu latency tăng, queuedCount có thể tăng không giới hạn dưới FIFO. Có thể đo **maxQueueLength**, **oldestPendingAge** và **timeToSaved p95**. Một UX phù hợp có thể hiển thị “Nhiều thay đổi đang chờ”; khi mạng quá chậm, cân nhắc chuyển sang **latest-pending buffer** hoặc local persistence. Tuy nhiên phải nâng cấp thuật toán và tests; không cắt ngẫu nhiên hàng chờ khi payload là patch tương đối.

### 23.4. Không tự động lưu nhiều lần từ nhiều nguồn

Một người có thể bấm “Save now” trong lúc autosave đang queue. Nếu nút này gọi API trực tiếp ngoài DraftAutosaveStore, thứ tự bị phá vỡ. **Save now phải gửi command qua cùng queue** (có thể bỏ debounce cho snapshot cuối) hoặc tạm dừng autosave và dùng một protocol được kiểm tra. Không có hai writers/queues độc lập cho cùng draft/session.

### 23.5. Ngừng quan sát và cleanup

Khi editor bị destroy, RxJS subscription dừng; nếu có autosave retry timer, WebSocket hoặc IndexedDB writer khác, chúng cũng phải được owner quản lý. Một rooted service không được giả định rằng component destroy sẽ tự đóng mọi nguồn; kiểm tra scope bằng tests.


## 24. Bài tập thực hành: tính trạng thái, thứ tự PUT và sửa bug

**Hướng dẫn làm:** Mỗi bài A–X là **một ca độc lập** với counters/version bắt đầu từ 0, trừ khi đề bài nêu khác. Không cộng các ca vào nhau. Với mỗi ca, hãy ghi rõ **latestSeq, ackSeq, queuedCount, inFlightSeq, status, số PUT** và lý do chọn operator. Bài có số liệu thời gian đều dùng debounce **400 ms** của lab.

### 24.1. Phần đề bài — tự giải trước

**Bài A — Ba lần nhập nhanh.** User sửa title tại t=0, t=100 ms và t=200 ms thành các giá trị khác nhau, rồi ngừng nhập. Form hợp lệ; không có HTTP trước đó. Hỏi số PUT, clientSeq của request và thời điểm bắt đầu sớm nhất?

**Bài B — Hydrate ban đầu.** Editor vừa load title="Initial", body="Hi". Component gọi setValue cùng nội dung ban đầu; không có edit khác. Hỏi latestSeq và số PUT sau 1 giây?

**Bài C — B chờ A.** A được edit tại t=0 và PUT A mở ở t=400 ms. Tại t=500 ms, user sửa B; debounce B hết ở t=900 ms. PUT A vẫn pending đến t=1000 ms rồi ACK. Hỏi ở t=950 ms có bao nhiêu inFlight/queued? PUT B bắt đầu khi nào?

**Bài D — A/B/C đều qua debounce.** A, B, C là ba snapshots khác nhau, mỗi snapshot đã qua debounce; A vẫn pending khi B/C vào queue. Hỏi thứ tự PUT và số request tối đa hoạt động đồng thời?

**Bài E — ACK cũ khi user đang nhập.** A có seq1 đang PUT. User sửa thành B, latestSeq=2, chưa qua debounce. ACK A(seq1) đến. Hỏi isFullySaved có được true không, UI status nên là gì nếu không còn HTTP nào?

**Bài F — 503 khi còn B queued.** A(seq1) pending, B(seq2) đã queued. A trả HTTP 503. Hỏi queue, status, latestSeq và lần PUT nào được gửi khi user bấm Retry sau khi pipeline ổn định?

**Bài G — Mất response sau khi server có thể đã commit.** PUT(seq1) bị network error. User chưa sửa thêm. Hỏi retry nên dùng clientSeq nào, vì sao cần idempotency?

**Bài H — ACK không khớp.** PUT(seq1, ES-1) nhận HTTP 200 với ACK clientSeq=99, editorSessionId=ES-1. Hỏi state có được đánh dấu saved không và error code là gì?

**Bài I — HTTP conflict.** Server trả 409 cho snapshot mới. Hỏi có nên tự retry vô hạn không? UX cần làm gì?

**Bài J — Title rỗng.** User xóa title thành chuỗi rỗng, chờ hơn 400 ms. Hỏi có PUT không? Nếu sau đó nhập title hợp lệ, phiên bản được gửi là bao nhiêu?

**Bài K — Status khi có A in-flight và B queued.** A(seq1) đang PUT; B(seq2) đã qua debounce, queuedCount=1; ackSeq=0. Hỏi status và hasPendingChanges?

**Bài L — Destroy khi PUT pending.** Editor được destroy lúc PUT A chưa trả response. Hỏi TestRequest.cancelled và server rollback có được chứng minh không?

**Bài M — Hai editor khác nhau.** Editor của draft D-A/session ES-A và editor của draft D-B/session ES-B đều sửa rồi hết debounce ở cùng thời điểm. Hỏi có được mở hai PUT song song không?

**Bài N — mergeMap và response đảo thứ tự.** PUT A gửi trước, PUT B gửi sau; B hoàn tất rồi A hoàn tất. Hỏi nguy cơ ghi dữ liệu cuối; toán tử nào phù hợp với FIFO?

**Bài O — switchMap trên PUT.** Khi B xuất hiện, client unsubscribe PUT A. Hỏi có thể kết luận server không ghi A nữa không?

**Bài P — exhaustMap bỏ edit.** A đang saving, B mới debounce xong. Không có buffer pending. Hỏi B có được gửi sau A không?

**Bài Q — catchError ở outer.** Một PUT HTTP 503 đi qua catchError ngoài concatMap, handler trả EMPTY. Sau đó user tiếp tục sửa Form. Hỏi điều gì có thể xảy ra?

**Bài R — Bản cũ ACK, bản mới đang đợi.** ACK A(seq2) đến trong khi Form đã ở seq4. Hỏi nguyên tắc để biết tất cả thay đổi đã được lưu?

**Bài S — Chỉnh sửa sau lỗi.** A gặp 503 và paused=true. User sửa Form thêm hai lần rồi dừng nhập; latestSeq tăng, nhưng không có HTTP. Hỏi đó là bug mất stream hay behavior được thiết kế?

**Bài T — Queue tăng quá dài.** Server mất 6 giây mỗi PUT, user liên tục tạo nhiều snapshots đã qua debounce. Hỏi FIFO có nhược điểm gì; tối ưu nào phù hợp nếu API lưu full snapshot?

**Bài U — MaxLength.** Title có 121 ký tự và body hợp lệ. Hỏi validator status và HTTP behavior?

**Bài V — Retry có số attempts.** Một logical SaveRequested được retry tối đa 2 lần sau attempt đầu tiên (không có edit mới). Nếu cả ba attempts đều thực hiện, có bao nhiêu logical edits, HTTP attempts và terminal outcome nếu lần cuối thành công?

**Bài W — Duplicate idempotency key với nội dung khác.** Server đã chấp nhận ES-1/seq7 với draft A. Client gửi lại ES-1/seq7 nhưng payload là draft B. Hỏi server phải xử lý thế nào theo hợp đồng lab?

**Bài X — Hai người cùng sửa một draft.** Session ES-A và ES-B đều có clientSeq=4, nhưng cùng sửa draft D-1 trên các thiết bị khác nhau. Hỏi clientSeq đơn điệu theo session có đủ giải quyết xung đột không, cần bổ sung gì?

### 24.2. Phần tự đối chiếu — chỉ xem sau khi làm

**Đáp án A:** **Một PUT** mang clientSeq=3 và snapshot cuối, bắt đầu tại **t=600 ms** (400 ms sau edit cuối t=200). latestSeq tăng theo mỗi edit có nội dung mới, nhưng debounce chỉ enqueue cuối.

**Đáp án B:** latestSeq=0, **zero PUT**. Form đã hydrate im lặng, và startWith(initial)+distinctUntilChanged(sameDraft)+skip(1) bỏ event cùng snapshot ban đầu.

**Đáp án C:** Tại t=950 ms: **một request A in-flight và một command B queued**, không mở PUT B. B bắt đầu **khi A hoàn tất tại t=1000 ms**, giả định ACK bình thường; không bắt đầu t=900 chỉ vì debounce đã xong.

**Đáp án D:** Thứ tự PUT là **A → B → C**. Số active HTTP tối đa **1 trong cùng editor session**; queuedCount có thể lên tới 2 khi A pending. Nếu đổi thành mergeMap, thuộc tính này không còn đúng.

**Đáp án E:** isFullySaved **false** vì latestSeq=2 > ackSeq=1. Nếu A đã xong và B vẫn debounce, status là **waiting**; không được set Saved từ callback A.

**Đáp án F:** Sau lỗi, paused=true, status=error (Form valid), latestSeq=2, queued B bị skip khi drain, queuedCount trở về 0. Retry gửi **snapshot B/seq2**; không cần gửi lại A hay giữ mọi snapshot trung gian, với điều kiện server monotonic/idempotent.

**Đáp án G:** Retry cùng **seq1 + đúng payload cũ** để backend nhận diện request idempotent. Nếu response bị mất sau commit, retry không được tạo version 2 một cách tùy tiện. Không có server contract thì phải reconcile trạng thái trước khi hứa an toàn.

**Đáp án H:** Không Saved; ACK không khớp command seq nên báo **PROTOCOL**, ackSeq không tăng, canRetry=false cho tới khi xử lý vấn đề contract.

**Đáp án I:** Không retry mù; đánh dấu **CONFLICT**, giữ nội dung Form, yêu cầu load phiên bản server mới và merge/reconcile (hoặc lựa chọn overwrite có quyền và audit). Conflict là vấn đề dữ liệu, không chỉ lỗi mạng tạm thời.

**Đáp án J:** Không PUT khi title rỗng; status=invalid. Việc xóa title tăng latestSeq thành 1. Khi nhập title hợp lệ là một edit mới, nếu không có edit khác, PUT tiếp theo mang **seq2** sau debounce.

**Đáp án K:** status **saving** vì đang có inFlight, queuedCount=1 và hasPendingChanges=true. Có thể hiển thị thêm “1 phiên bản đang chờ”, nhưng không Saved.

**Đáp án L:** TestRequest.cancelled **true** nếu đang pending và owner destroy unsubscribe HttpClient. Điều đó chỉ chứng minh client cancellation, **không chứng minh server rollback**.

**Đáp án M:** Có. Hai queues độc lập có thể mở **hai PUT song song** do có hai store instances/resource scopes. Yêu cầu FIFO chỉ áp dụng **trong từng session**, không khóa toàn hệ thống.

**Đáp án N:** A có thể commit sau B và ghi đè dữ liệu mới nếu server không guard version. Dùng **concatMap** cho FIFO trong một session; thêm server monotonic/idempotency để chống stale commits khi lỗi mạng.

**Đáp án O:** Không. Unsubscribe chỉ ảnh hưởng subscription/client transport; request A có thể đã tới server và commit. Với mutation, cần server contract, không suy diễn rollback từ switchMap.

**Đáp án P:** Không. ExhaustMap **bỏ B khi A đang hoạt động** và không tự enqueue lại sau khi A complete. Muốn chỉ giữ latest pending phải có buffer/trigger riêng.

**Đáp án Q:** Outer stream có thể complete và **không lắng nghe Form edits mới**. Cần inner catchError, bảo toàn outer stream, đồng thời set paused/error state.

**Đáp án R:** Chỉ fully saved khi **ackSeq == latestSeq**, không có inFlight/queued/waiting/error/invalid. ACK seq2 với latestSeq4 không đáp ứng bất biến, cho dù server trả 200.

**Đáp án S:** **Được thiết kế trong fail-stop** nếu latestSeq vẫn tăng và Form giữ edits. Không gửi PUT khi paused; sau khi hết debounce, người dùng có thể retry latest (nếu lỗi thuộc nhóm cho retry). Nếu latestSeq không tăng sau lỗi thì có thể pipeline đã chết.

**Đáp án T:** FIFO có **backlog/memory/network amplification** khi server chậm. Với full snapshots, có thể dùng **one active + latest-pending buffer** để bỏ snapshots trung gian, nhưng phải test không mất latest và đúng ACK/status. Không áp dụng tùy tiện cho incremental patches.

**Đáp án U:** Title **maxlength invalid** vì 121 > 120; status invalid và **zero PUT**. Form vẫn giữ nội dung để user sửa.

**Đáp án V:** **Một logical edit**, **tối đa ba HTTP attempts** (attempt đầu + 2 retries), và **một terminal Success outcome** nếu lần cuối thành công. Không gọi đó là ba user edits; retry policy phải có delay/limit và phân loại lỗi.

**Đáp án W:** Backend phải trả **conflict/protocol error** hoặc tương đương; cùng session+seq mà payload khác không được silently overwrite. Một idempotency key phải đại diện cho **cùng một logical payload**.

**Đáp án X:** **Không đủ**. Sequence chỉ đơn điệu trong từng session, không tạo total order giữa hai tác giả. Cần server revision/ETag+If-Match, optimistic concurrency, merge/CRDT hoặc chính sách khóa phù hợp với nghiệp vụ.


## 25. Checklist hoàn thành lab trước khi dùng trong sản phẩm

### A. Form và bản snapshot

1. **DraftSnapshot** có đầy đủ các trường được backend lưu chưa?
2. Có phân biệt **Form đang gõ** với **snapshot đã enqueue** không?
3. Snapshot có được copy khi enqueue để tránh mutate ngoài ý muốn không?
4. Có tránh trim/lowercase body khi whitespace mang ngữ nghĩa không?
5. Dữ liệu ban đầu có được hydrate bằng emitEvent:false trước khi connect không?
6. Có test initial load **không mở PUT** không?
7. Có baseline initial snapshot để sự kiện setValue cùng giá trị không tạo version giả không?
8. Có **typed Reactive Form** và nonNullable fields không?
9. Có kiểm tra required/maxLength đồng bộ đúng policy không?
10. Form invalid có giữ nội dung và không enqueue HTTP không?
11. Nếu có async validators, có cơ chế save khi PENDING chuyển VALID không?
12. Có tránh dùng Form.value trực tiếp thay vì getRawValue khi disabled fields cần được lưu không?
13. Có thử reversion từ edit trở về giá trị ban đầu trước debounce và quyết định policy rõ không?
14. Có phân biệt một user edit với một lần code patchValue dùng để hydrate UI không?

### B. Time và hàng chờ RxJS

15. debounceTime có nằm trước lúc enqueue HTTP không?
16. latestSeq có tăng ngay khi edit có nội dung mới, trước debounce không?
17. waiting status có xuất hiện khi vừa gõ, không đợi 400 ms không?
18. Ba edits nhanh trong một burst có tạo đúng một PUT không?
19. Edits cách nhau hơn debounce có tạo đúng số proposals không?
20. Có dùng concatMap để serialize PUT trong một editor session không?
21. Có test A pending, B queued nhưng PUT B chưa được mở không?
22. Có test A → B → C được gửi theo thứ tự không?
23. Có dùng Subject/HttpTestingController để giữ A pending thay vì chỉ of(...) không?
24. Có test A ACK rồi B mới được subscribe không?
25. queuedCount có phản ánh những commands đã chờ đúng không?
26. Có tránh dùng exhaustMap thuần làm mất bản B/C không?
27. Có tránh switchMap cho writes khi server không có rollback/version contract không?
28. Có tránh mergeMap làm writes song song đảo thứ tự không?
29. Với nhiều draft owners, có đảm bảo mỗi draft/session có queue riêng không?
30. Nếu muốn coalescing, có latest-pending buffer và test race/teardown không?
31. Có chứng minh payload full snapshot mới được phép thay snapshot pending cũ không?
32. Có giới hạn/giám sát queue backlog khi mạng quá chậm không?

### C. Server identity, ACK và tính nhất quán

33. Mỗi editor session có editorSessionId hợp lệ từ tầng owner không?
34. Request có draftId, editorSessionId, clientSeq và snapshot đầy đủ không?
35. Server có bảo vệ **monotonic seq** theo đúng session không?
36. Server có trả idempotent ACK cho retry cùng session+seq+payload không?
37. Server có từ chối cùng session+seq nhưng payload khác không?
38. ACK có được kiểm tra sessionId và seq đúng request không?
39. serverRevision có được kiểm tra là số hợp lệ không?
40. Có test ACK sai tạo PROTOCOL thay vì Saved không?
41. ackSeq có chỉ tăng từ ACK hợp lệ, không lấy theo latestSeq không?
42. Có test ACK A khi user đã sửa B không báo Saved không?
43. Có test server request bị lỗi/response mất có thể đã commit không?
44. Có chiến lược reconciliation nếu backend không có idempotency contract không?
45. Với nhiều tác giả, có ETag/If-Match hoặc conflict resolution phù hợp không?
46. Có server authorization cho từng PUT, không tin editorSessionId là permission không?

### D. Error và retry

47. catchError có nằm **trong concatMap inner** không?
48. Sau một lỗi, form.valueChanges có còn được theo dõi không?
49. Fail-stop có pause trước khi xử lý queued commands tiếp theo không?
50. Có test 503 A với B queued không mở PUT B tự động không?
51. Có giữ Form/last snapshot khi gặp lỗi không?
52. Có phân biệt NETWORK, SERVER, CONFLICT, UNAUTHORIZED, PROTOCOL và UNKNOWN không?
53. Có tránh lưu raw server error/HTTP body nhạy cảm vào global state không?
54. Retry có dùng latestSeq và latest snapshot thay vì snapshot lỗi cũ không?
55. Retry có tránh tạo form.valueChanges và tăng seq mới khi dữ liệu không đổi không?
56. canRetry có bị khóa khi đang debounce hoặc inFlight không?
57. Có tránh retry mù khi HTTP 409/412 conflict không?
58. Có tránh retry 401/403 với credential cũ không?
59. Có tránh retry vô hạn khi offline không?
60. Có hiểu HTTP 200 không mặc định là ACK đúng không?
61. Có test network error rồi retry cùng idempotency key không?
62. Có một UX rõ cho lỗi không retry được: reload/merge/login/support không?
63. Có cơ chế không làm mất dữ liệu khi tab đóng nếu sản phẩm yêu cầu durable drafts không?

### E. Signals, UI và component lifecycle

64. status có được dẫn xuất bằng computed thay vì nhiều callback set thủ công không?
65. hasPendingChanges có đúng khi latestSeq > ackSeq không?
66. isFullySaved có bắt buộc **không inFlight/queued/waiting/error/invalid** không?
67. saving và hasPendingChanges có thể cùng hiển thị rõ ràng không?
68. Có status waiting riêng với saving và queued không?
69. UI có role=status/aria-live phù hợp và không spam thông báo không?
70. Có tránh gây feedback loop khi phản hồi ACK cập nhật Form không?
71. Store có được provide theo component hoặc owner đúng scope không?
72. Có test hai editor instances không trộn state/queue không?
73. Có test fixture.destroy hủy HTTP đang pending không?
74. Có đặt takeUntilDestroyed **sau concatMap** để hủy inner không?
75. Có tránh hiểu client cancellation là server rollback không?
76. Có tránh dùng một root queue cho nhiều tenant/user sessions không?
77. Khi logout/xóa draft, có cleanup/revoke local cache và response cũ không?
78. Có test ngOnInit hydration không tạo autosave loop không?

### F. Testability, monitoring và bảo mật

79. Có dùng fakeAsync/tick hoặc TestScheduler thay cho sleep không?
80. Có dùng HttpTestingController để kiểm tra request body, thứ tự và count không?
81. Có dùng expectSubscriptions khi chứng minh non-overlap bằng marbles không?
82. Có test ít nhất một negative path: invalid, 503, ACK mismatch hoặc conflict không?
83. Có test retryLatest và status sau ACK mới không?
84. Có so đúng **logical edits**, **save commands**, **HTTP attempts** và **ACKs** không?
85. Có assert invariant sau từng state transition chứ không chỉ cuối không?
86. Có kiểm tra số subscriptions không tăng sau nhiều lần mount/unmount không?
87. Có tránh log raw title/body, session token, full draft hoặc PII không?
88. Có giới hạn metric/tracing buffer để profiling không tự gây memory leak không?
89. Có chạy integration tests với provider scope của app, không chỉ spy API method không?
90. Có kiểm tra hành vi phù hợp phiên bản Angular/RxJS/NgRx và backend contract thật không?

## 26. Quy trình triển khai theo từng lát cắt kiểm thử được

Một cách tránh triển khai quá nhiều lớp trước khi có bằng chứng:

~~~text
Lát 1 — Form có validation
  - typed FormGroup
  - baseline snapshot
  - sameDraft / copySnapshot
  - unit tests cho validation/no-op

Lát 2 — Save sau debounce
  - form.valueChanges
  - latestSeq tăng ngay
  - debounceTime(400)
  - HttpTestingController: chưa PUT trước 400 ms

Lát 3 — Serialize writes
  - concatMap
  - A pending, B queued
  - request B chỉ mở sau ACK A
  - test A/B/C và snapshot bất biến

Lát 4 — Signals status
  - latestSeq, ackSeq, queuedCount, inFlightSeq, waiting
  - computed status và isFullySaved
  - ACK A không báo Saved khi B dirty

Lát 5 — Error policy
  - catchError inner
  - pause/skip queued
  - preserve latest snapshot
  - manual retry latest, same seq

Lát 6 — Backend protocol
  - editorSessionId, clientSeq
  - monotonic write + idempotency
  - ACK verification, conflict/revision
  - 409/401/protocol tests

Lát 7 — Owner lifecycle và production UX
  - component providers
  - takeUntilDestroyed sau concatMap
  - destroy pending PUT
  - offline UX, conflict, tab close
  - backlog metrics / privacy
~~~

### 26.1. Một bảng acceptance test bàn giao cho reviewer

| ID | Input/timeline | Expected HTTP | Expected UI/state |
| --- | --- | --- | --- |
| AC-01 | Hydrate initial | 0 PUT | idle |
| AC-02 | 3 edits trong 400 ms | 1 PUT latest seq | waiting → saving → saved |
| AC-03 | A PUT pending, B qua debounce | Chỉ A active, B queued | saving + pending |
| AC-04 | ACK A sau khi B dirty | PUT B sau khi A complete | chưa Saved cho tới ACK B |
| AC-05 | A/B/C 3 bursts | PUT theo A→B→C | ackSeq cuối=latestSeq |
| AC-06 | Title invalid | 0 PUT | invalid; Form giữ data |
| AC-07 | A 503, B queued | Không tự PUT B | error; retry latest |
| AC-08 | Retry latest sau 503 | Một PUT mới cùng seq latest | saved nếu ACK đúng |
| AC-09 | ACK sai seq/session | Không coi là saved | PROTOCOL; canRetry=false |
| AC-10 | HTTP 409 | Không tự retry | conflict UX |
| AC-11 | Component destroy khi PUT pending | HTTP subscription canceled | không phát save mới |
| AC-12 | Hai editor owners độc lập | 2 PUT song song, mỗi owner FIFO | không trộn status |
| AC-13 | API latency dài/queue lớn | FIFO đúng thứ tự | backlog được quan sát |
| AC-14 | Server response mất, retry idempotent | Theo contract server | không stale overwrite |

Mỗi hàng là **một test scenario độc lập**. Không cộng số PUT giữa AC-01 và AC-14. Reviewer cần xem cả **code thực của API/backend contract** khi đánh giá các bảo đảm về idempotency và concurrency.

## 27. Kết luận: autosave đúng phải vừa có thứ tự vừa trung thực về trạng thái

~~~text
Form edits
    |
    +-- latestSeq tăng ngay, Form vẫn là source of truth
    |
    v
debounceTime(400)
    |
    v
SaveCommand(seq, immutable full snapshot)
    |
    v
concatMap FIFO --------------------> queuedCount
    |
    +-- one active PUT
    |     |
    |     +-- Valid ACK(seq) -> ackSeq tăng
    |     |                       |
    |     |                       +-- latestSeq==ackSeq?
    |     |                               |
    |     |                               +-- No -> vẫn pending
    |     |                               +-- Yes + no queue -> Saved
    |     |
    |     +-- Error -> paused, preserve latest
    |                        |
    |                        +-- user Retry latest seq
    |
    v
takeUntilDestroyed -> HTTP teardown khi editor owner biến mất
~~~

**Năm kết luận quan trọng:**

1. **Không lấy HTTP success làm câu trả lời duy nhất.** ACK phải khớp session và clientSeq; Saved chỉ đúng khi **latestSeq đã được ACK** và không còn công việc chờ.
2. **Debounce và serialization giải quyết hai vấn đề khác nhau.** Debounce giảm tần suất khi gõ, còn concatMap giữ thứ tự request đã tạo. Một cái không thay cái kia.
3. **CatchError phải đi cùng chính sách lỗi.** Bắt lỗi trong inner để outer Form stream còn sống, nhưng phải quyết định tiếp tục, pause hoặc reconcile; lab chọn fail-stop và manual retry latest.
4. **Client order không thay server correctness.** Cần idempotency/monotonic sequence và conflict contract. Unsubscribe không phải rollback; đặc biệt khi nhiều thiết bị cùng sửa.
5. **Ownership và tests là phần của thiết kế.** Component-scoped store không trộn nhiều editor sessions; TestScheduler, HttpTestingController, Signals invariants và fixture destroy tests chứng minh thực thi đúng.

### Nguồn chính thức để đối chiếu theo phiên bản dự án

- [Angular Reactive Forms](https://angular.dev/guide/forms/reactive-forms)
- [Angular FormGroup API](https://angular.dev/api/forms/FormGroup)
- [Angular FormControl API](https://angular.dev/api/forms/FormControl)
- [Angular Signals](https://angular.dev/guide/signals)
- [Angular RxJS Interop và takeUntilDestroyed](https://angular.dev/ecosystem/rxjs-interop)
- [Angular HttpClient Testing](https://angular.dev/guide/http/testing)
- [RxJS concatMap](https://rxjs.dev/api/operators/concatMap)
- [RxJS debounceTime](https://rxjs.dev/api/operators/debounceTime)
- [RxJS TestScheduler](https://rxjs.dev/api/testing/TestScheduler)
- [NgRx Effects](https://ngrx.io/guide/effects)
- [NgRx Store](https://ngrx.io/guide/store)

**Phạm vi của bước viết:** Mã và test ở đây là bài thực hành tự chứa. Bước này **chưa chạy build, test suite, load test hay Content QA học thuật**; để đưa vào hệ thống thật cần xác nhận hợp đồng backend, cấu hình version, quyền lưu dữ liệu và các yêu cầu bảo mật/offline của dự án.















