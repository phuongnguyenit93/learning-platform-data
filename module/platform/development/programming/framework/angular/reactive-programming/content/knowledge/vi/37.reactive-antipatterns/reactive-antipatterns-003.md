# Dùng switchMap cho thao tác ghi cần bảo toàn mọi yêu cầu

Trong **ANGULAR_REACTIVE_PROGRAMMING**, Angular phối hợp **Signals, RxJS và NgRx** để tổ chức trạng thái và luồng sự kiện, kết hợp xử lý đồng bộ/bất đồng bộ, quản lý vòng đời subscription, hủy yêu cầu lỗi thời và kiểm thử các chuyển đổi trạng thái. Ở chương **Mẫu và lỗi thường gặp**, một anti-pattern có hậu quả nghiệp vụ nghiêm trọng là **dùng `switchMap` cho thao tác ghi mà mọi yêu cầu đã nhận đều phải được xử lý và có kết quả xác nhận**.

Trong tìm kiếm, người dùng nhập “áo” rồi “áo xanh”, thường chỉ cần **kết quả của truy vấn mới nhất**. `switchMap` phù hợp vì nó unsubscribe request cũ để nhận request mới. Nhưng khi người dùng bấm **Lưu**, **Tạo đơn hàng**, **Ghi nhận thanh toán**, **Phê duyệt**, **Đăng ký lịch sử giao dịch** hoặc **Gửi sự kiện kiểm toán** hai lần, mỗi thao tác có thể là **một command có ý nghĩa riêng**. Nếu request B làm hủy subscription của request A, phía client không còn chờ kết quả A; **không có bảo đảm server đã ngừng hoặc rollback A**. Người dùng có thể thấy “chỉ B được lưu” trong UI dù backend đã thực hiện A, hoặc A bị bỏ trước khi tới server.

> **Nguyên tắc cốt lõi:** Không chọn flattening operator theo thói quen hoặc theo HTTP method. Hãy xác định trước **yêu cầu nào được phép bỏ, phải thực hiện, có thể chạy song song, phải giữ thứ tự và ai chịu trách nhiệm ACK/retry**. `switchMap` là công cụ đúng cho **latest-only**, nhưng có thể sai khi dùng cho **must-preserve commands**.

Bài học này đi từ trace thời gian, cách nhận diện anti-pattern, giải pháp `concatMap`/`mergeMap`/hàng đợi theo khóa, contract idempotency và versioning, cho đến kiểm thử bằng **`TestScheduler.run`, `HttpTestingController`, Jasmine/TestBed và NgRx Effects**. Ví dụ minh họa sử dụng Angular hiện đại cùng RxJS 7/NgRx; khi áp dụng cần kiểm tra phiên bản thư viện và API backend thực tế.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nêu rõ **vì sao `switchMap` unsubscribe thao tác ghi trước** khi action mới tới, và tại sao unsubscribe không đồng nghĩa server rollback.
2. Phân biệt **“phải giữ mọi event/command”** với **“chỉ cần trạng thái nháp cuối cùng”** và **“chỉ một thao tác được phép chạy khi bận”**.
3. So sánh `switchMap`, `concatMap`, `mergeMap` và `exhaustMap` bằng hành vi **cancel, queue, parallel, drop** với cùng timeline.
4. Chọn `concatMap` cho command cần xử lý tuần tự, `mergeMap` cho các command độc lập, và quyết định khi nào cần queue **theo entity key**.
5. Thiết kế action có **`commandId`**, snapshot/intent, `entityId`, `expectedVersion` và result ACK/failure liên kết với command gốc.
6. Giải thích tại sao **`concatMap` chưa đủ** để bảo đảm đúng thứ tự commit ở server, không mất command khi app tắt hoặc vượt qua conflict revision.
7. Đặt `catchError` **trong inner** để một request lỗi không khiến các command còn lại trong pipeline bị mất.
8. Kiểm tra một lệnh ghi bị hủy **ở client** bằng subscription marbles và `TestRequest.cancelled`, không suy diễn trạng thái backend.
9. Kiểm tra một queue đúng bằng assertions: B chưa subscribe khi A active, B subscribe sau ACK/failure A, và mỗi command có terminal result riêng.
10. Đề xuất chính sách **idempotency, retry, conflict resolution, optimistic UI và lifecycle ownership** cho thao tác ghi quan trọng.
11. Nhận diện bẫy debounce/throttle/exhaustMap, retry sau timeout, nested subscription và auto-save bị mất các bản cập nhật bắt buộc.
12. Viết bài kiểm thử tích hợp NgRx/Signals/ComponentStore phù hợp từng tầng: stream, HTTP, reducer, UI và backend contract.

## 2. Bài toán: hai thao tác Save đến gần nhau

Giả sử người dùng sửa một bản ghi công việc:

- **Command A**: đặt tiêu đề thành “Chuẩn bị báo cáo”, mã `cmd-A`.
- **Command B**: đánh dấu hoàn tất, mã `cmd-B`.
- Mỗi command là một **yêu cầu nghiệp vụ cần có kết quả xác nhận riêng**.
- API trả Observable từ `HttpClient.patch`; response A có thể đến chậm hơn response B.

Nếu dùng:

```ts
// Anti-pattern: cứ có lệnh mới thì hủy việc theo dõi lệnh trước.
saveCommands$.pipe(
  switchMap(command => api.save(command))
);
```

thì pipeline có semantics:

```text
Thời gian ────────────────────────────────────────────────>

Command:       A          B
               │          │
switchMap:     subscribe  unsubscribe A + subscribe B
               │          │
HTTP A:        ├──────────╳ (client ngừng lắng nghe A)
HTTP B:                   ├──────────────► ACK B

Server A:      ? có thể CHƯA nhận
               ? có thể ĐÃ nhận
               ? có thể ĐÃ COMMIT
               ? có thể commit sau khi client unsubscribe
```

**Điểm nguy hiểm không phải chỉ là “A bị mất”.** Thực tế có **nhiều khả năng không đồng nhất**:

| Điều có thể xảy ra với A | Kết quả |
| --- | --- |
| A bị unsubscribe **trước khi** request tới backend | A có thể không được thực hiện. |
| Backend đã nhận A và đang xử lý | Client bỏ ACK; backend vẫn có thể commit. |
| Backend đã commit A trước lúc B tới | Client có thể không còn biết A đã thành công. |
| A và B sửa cùng entity, không có revision guard | Trạng thái cuối phụ thuộc cách backend xử lý/ghi đè. |
| A đã commit, client tự retry A như lệnh mới | Có nguy cơ thực hiện trùng, đặc biệt với thao tác không idempotent. |

### 2.1. `unsubscribe` có hủy lệnh nghiệp vụ không?

Trong Angular, unsubscribe Observable của `HttpClient` thường khiến phía client **ngừng nhận response** và có thể abort việc gửi/đọc HTTP qua transport. Nhưng **không có hợp đồng tổng quát** rằng server sẽ rollback một transaction đã nhận. Backend có thể đã hoàn tất trước khi nhận tín hiệu ngắt kết nối.

Vì thế:

- **RxJS subscription**: vòng đời một lượt lắng nghe phía client.
- **HTTP request**: một tương tác qua mạng, có thể thất bại/mất response.
- **Backend command**: một thao tác có quy tắc commit/authorization/idempotency riêng.
- **ACK/result action**: thông tin client đã nhận được về kết quả, không phải điều kiện bắt buộc để server đã thực hiện.

Khi các khái niệm này bị đồng nhất, lỗi “người dùng lưu hai lần nhưng chỉ thấy một lần” rất khó điều tra.

### 2.2. Dấu hiệu dễ nhận biết anti-pattern

```ts
// Không an toàn nếu mọi click Save phải được xử lý.
saveClicks$.pipe(
  switchMap(() => http.post('/api/orders', orderDraft()))
);

// Cũng tương tự trong NgRx Effect:
createEffect(() => actions$.pipe(
  ofType(saveRequested),
  switchMap(action => api.save(action).pipe(
    map(result => saveSucceeded({ result }))
  ))
));
```

Trong hai ví dụ, **action sau có thể làm mất subscription của action trước**. Ngoài ra, ví dụ đầu **đọc draft tại lúc callback chạy** và chưa có command snapshot/ID; điều này còn dễ khiến payload thay đổi không theo đúng ý định tại thời điểm click.

## 3. Phân loại nghiệp vụ trước khi chọn operator

Không phải mọi PATCH/POST đều bắt buộc giữ nguyên từng request, và không phải mọi GET đều latest-only. Phân loại theo **ý nghĩa business**:

| Hợp đồng | Ví dụ | Hành vi khi B tới trước khi A hoàn tất |
| --- | --- | --- |
| **Latest-only result** | Tìm kiếm, preview, mở tab khác | A có thể bỏ; chỉ B còn cần hiển thị. |
| **Must-process every command** | Đơn hàng, ghi sổ, từng bước phê duyệt | **Không được bỏ B hoặc A chỉ vì có action mới.** |
| **Ordered commands** | Các bước chỉnh sửa cần thứ tự | B phải chờ A có terminal outcome theo policy. |
| **Independent commands** | Lưu hai entity không liên quan | Có thể chạy song song; từng command có ACK riêng. |
| **Busy-only admission** | Click Submit dư được phép bỏ | Khi A active có thể bỏ B **nếu hợp đồng cho phép**. |
| **Coalesced final draft** | Đồng bộ bản nháp liên tục, trung gian không quan trọng | Có thể bỏ các snapshot trung gian, nhưng phải bảo đảm snapshot cuối được persist/ACK. |

### 3.1. “Mọi yêu cầu” nghĩa là gì?

Trước khi code, hãy trả lời:

1. **Một click** là một command độc lập hay chỉ báo “snapshot cuối đã thay đổi”?
2. Có được bỏ **A** nếu **B** thay thế A không? Có được bỏ **B** nếu A đang bận không?
3. Mỗi action cần **một ACK/failure** riêng, hay chỉ cần xác nhận revision cuối?
4. Có cần giữ **thứ tự** giữa A/B, hay chỉ cần giữ **đủ kết quả**?
5. Nếu app đóng tab, command chưa ACK có được phép mất không?
6. Retry có thể gây tác vụ trùng? Backend có dedup theo `commandId` không?
7. Nếu B gửi sau A nhưng dựa trên version trước A, làm sao xử lý **conflict**?

**Phạm vi của bài:** khi đề bài yêu cầu “bảo toàn mọi yêu cầu”, ta mặc định **mọi command đã được nhận vào luồng phải có một kết quả terminal được theo dõi** trong thời gian owner còn sống; nếu còn yêu cầu tồn tại sau reload/crash, phải bổ sung **persistent queue/transport/server protocol** — một operator RxJS trong bộ nhớ là chưa đủ.

### 3.2. Quyết định dựa trên dữ liệu, không dựa trên HTTP verb

- Một **GET analytics** có thể phải thực thi đầy đủ để phục vụ đối soát, dù dùng GET.
- Một **PUT gửi snapshot thay thế toàn bộ** có thể được **coalesce** nếu hợp đồng cho phép; vẫn cần xử lý revision và ACK của snapshot cuối.
- Một **PATCH tăng số lượng thêm 1** không thể tùy tiện bỏ giữa chuỗi nếu mỗi +1 mang nghĩa nghiệp vụ.
- Một **POST tạo lệnh thanh toán** càng không thể được coi là “cancel vì có click mới”.

Lựa chọn operator phải được giải thích bằng **tính chất command**, không chỉ bằng tên method HTTP.

## 4. Bốn flattening operators trên cùng timeline

Giả sử outer stream nhận A tại frame 1, B tại frame 3, mỗi request cold phát ACK sau 4 frame và complete sau 5 frame kể từ khi subscribe:

```text
Outer actions: -a-b-----|
              0 1 2 3 4 5 6 7 8 9

switchMap:    -------b-|    A bị unsubscribe t3; chỉ B ACK t7.
concatMap:    -----a----b|  A ACK t5, complete t6; B ACK t10.
mergeMap:     -----a-b-|    A/B subscribe song song; cả hai ACK.
exhaustMap:   -----a---|    B bị bỏ vì A chưa xong.
```

| Operator | A khi B tới | B | Giữ đủ hai commands? | Giữ thứ tự client? |
| --- | --- | --- | --- | --- |
| `switchMap` | Unsubscribe A | B chạy ngay | **Không** cho A nếu overlap | Không phù hợp must-preserve. |
| `concatMap` | Giữ A | B **queue** | Có trong lifetime pipeline, nếu các inner có terminal outcome | Có theo subscription order. |
| `mergeMap` | Giữ A | B chạy song song | Có trong lifetime pipeline, nếu error được cô lập | **Không** bảo đảm ACK order. |
| `exhaustMap` | Giữ A | B **drop** | **Không** cho B nếu overlap | Không có queue B. |

**Hai phân biệt quan trọng:**

- `concatMap` **queue B**, khác `exhaustMap` **bỏ B vĩnh viễn**; ngay sau khi B được dispatch, cả hai có thể chưa tạo HTTP B. Hãy đợi A complete rồi test lại.
- `mergeMap` giữ cả A/B, nhưng **ACK B có thể đến trước ACK A**. Nếu hai commands sửa cùng state, cần version/ordering contract riêng.

### 4.1. “Chọn concatMap” không đồng nghĩa đã bảo toàn tuyệt đối

`concatMap` chỉ bảo toàn/tuần tự các emissions được nhận bởi **subscription đang sống**. Nó không tự:

- Lưu commands ra ổ đĩa để sống qua reload.
- Retry an toàn khi server đã commit nhưng mất ACK.
- Đảm bảo A complete nếu HTTP treo hoặc retry vô hạn.
- Sửa conflict version cho B sau A.
- Bảo vệ unauthorized writes.
- Đảm bảo server commit theo thứ tự toàn hệ thống khi còn writers khác.

Đây là **bộ điều phối client**, không phải transaction manager hay message broker bền vững.

### 4.2. Khi nào `switchMap` vẫn có thể dùng quanh luồng ghi?

Một thao tác **preview không ghi** có thể dùng `switchMap`, còn command **Save** đi qua queue riêng. Trong hệ thống autosave theo “latest snapshot”, có thể coalesce **input draft** để giảm request, nhưng *không nên suy rằng unsubscribe một write đang active là rollback*. Cần protocol bảo đảm **revision cuối cùng được lưu** và reconciliation khi ACK đến muộn; phần này sẽ được tách rõ ở mục 19.

## 5. Thiết kế dữ liệu có danh tính và kết quả command

Để kiểm thử “không mất thao tác”, cần **ID ổn định** cho từng command và phân biệt rõ những state sau: **đang chờ**, **đang gửi**, **ACK thành công**, **thất bại vĩnh viễn/cần xử lý**, **không rõ server đã commit**.

### 5.1. Các kiểu TypeScript xuyên suốt

```ts
// save.models.ts
export interface Task {
  readonly id: string;
  readonly title: string;
  readonly done: boolean;
  readonly version: number;
}

export interface TaskDraft {
  readonly title: string;
  readonly done: boolean;
}

export interface SaveCommand {
  readonly commandId: string;
  readonly taskId: string;
  readonly draft: TaskDraft;
  readonly expectedVersion: number;
}

export interface SaveAck {
  readonly commandId: string;
  readonly task: Task;
}

export type SaveOutcome =
  | { readonly kind: 'succeeded'; readonly ack: SaveAck }
  | {
      readonly kind: 'failed';
      readonly commandId: string;
      readonly message: string;
    };
```

### 5.2. Tạo command snapshot tại thời điểm user gửi

```ts
// Fragment trong component/facade đã có taskId, currentVersion và form.
const command: SaveCommand = {
  commandId: createCommandId(),
  taskId,
  expectedVersion: currentVersion,
  draft: {
    title: String(form.controls.title.value ?? '').trim(),
    done: Boolean(form.controls.done.value)
  }
};

dispatchSave(command);
```

`createCommandId` và `dispatchSave` là **dependencies ứng dụng** chưa triển khai trong fragment trên: dùng generator ID đảm bảo uniqueness cho các logical commands, giữ nguyên ID khi retry **cùng một command**, và truyền snapshot bất biến vào pipeline. Không tạo ID mới mỗi lần HTTP retry, vì backend sẽ không nhận diện được đó là cùng logical operation.

### 5.3. Vì sao phải giữ `commandId` đến ACK?

Một queue có thể trả ACK theo thứ tự, nhưng reducer hoặc UI vẫn cần biết **ACK thuộc lệnh nào**. Nếu chỉ phát `saveSucceeded(task)`, người dùng có thể không biết command A đã được xác nhận hay chưa, hoặc bị nhầm khi cùng entity được lưu nhiều lần.

```text
SaveRequested(cmd-A) ─────────┐
                            ▼
                       PATCH A
                            │
                       SaveSucceeded(cmd-A, task-v5)

SaveRequested(cmd-B) ─────────┐
                            ▼
                       PATCH B
                            │
                       SaveFailed(cmd-B, conflict)
```

Không thể báo “đã lưu cả hai” chỉ vì ACK của A thành công; kết quả của B phải được theo dõi độc lập.

## 6. Anti-pattern trong NgRx Effect: ghi dữ liệu bằng `switchMap`

NgRx Effects là nơi dễ gặp lỗi này vì cấu trúc GET và PATCH trông rất giống nhau:

```ts
// bad-save.effects.ts — VÍ DỤ CỐ Ý SAI.
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, map, of, switchMap } from 'rxjs';
import { SaveApi } from './save-api.service';
import {
  saveRequested, saveSucceeded, saveFailed
} from './save.actions';

@Injectable()
export class BadSaveEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(SaveApi);

  readonly save$ = createEffect(() => this.actions$.pipe(
    ofType(saveRequested),
    switchMap(({ command }) =>
      this.api.save(command).pipe(
        map(ack => saveSucceeded({ ack })),
        catchError(() => of(saveFailed({
          commandId: command.commandId,
          message: 'Không nhận được xác nhận lưu'
        })))
      )
    )
  ));
}
```

**Đây là anti-pattern khi mọi command cần được theo dõi**, dù phần `catchError` đã đặt đúng ở inner. Lỗi chính không nằm ở bắt lỗi, mà là **`switchMap` cắt subscription của Save A ngay khi Save B tới**.

### 6.1. Timeline của lỗi

```text
t=0     Action SaveRequested(cmd-A) tới Effect.
t=1     Effect subscribe HTTP PATCH A.
t=2     Action SaveRequested(cmd-B) tới.
t=2     switchMap unsubscribe PATCH A; subscribe PATCH B.
t=3     Backend có thể vẫn hoàn tất A.
t=4     PATCH B trả ACK → SaveSucceeded(cmd-B).

Store chỉ nhìn thấy cmd-B success.
Không có SaveSucceeded/SaveFailed(cmd-A) từ Effect này.
```

**Hậu quả:** hệ thống thiếu thông tin xác nhận command A, dù A có thể đã được thực hiện. Nếu client hiển thị “A thất bại” chỉ vì mất subscription, đó là **kết luận không có bằng chứng**. Nếu tự resend A như command mới, có thể phát sinh side effect trùng.

### 6.2. Phản ví dụ không đủ để bảo vệ concurrency

```ts
// Test kiểu này dễ pass với cả implementation sai.
const result$ = of(commandA).pipe(
  switchMap(command => api.save(command))
);
```

Chỉ có **một command** nên không có sự cạnh tranh. Tương tự, nếu mock `api.save` trả `of(ack)` và source phát A rồi B **đồng bộ**, A có thể đã complete trước khi B xuất hiện; `switchMap` sẽ phát cả hai ACK, làm anti-pattern bị che.

**Muốn kiểm thử lỗi thật, phải giữ PATCH A pending trong lúc B tới.**

## 7. NgRx actions cho command lifecycle

Định nghĩa action creators có metadata để test và reducer theo dõi **đúng từng command**:

```ts
// save.actions.ts
import { createAction, props } from '@ngrx/store';
import { SaveAck, SaveCommand } from './save.models';

export const saveRequested = createAction(
  '[Task Editor] Save Requested',
  props<{ readonly command: SaveCommand }>()
);

export const saveSucceeded = createAction(
  '[Task API] Save Succeeded',
  props<{ readonly ack: SaveAck }>()
);

export const saveFailed = createAction(
  '[Task API] Save Failed',
  props<{
    readonly commandId: string;
    readonly message: string;
  }>()
);
```

### 7.1. Mỗi command cần một terminal outcome theo contract

Khi mọi yêu cầu phải được bảo toàn **trong lifetime queue**, test mong đợi:

```text
Requested(A) ──► Succeeded(A) hoặc Failed(A)/NeedsReconciliation(A)
Requested(B) ──► Succeeded(B) hoặc Failed(B)/NeedsReconciliation(B)
```

**Không nên hiểu `saveFailed` là “backend chắc chắn không commit”.** Trong các trường hợp mất ACK/timeout, result client nên mang nghĩa **không nhận được xác nhận**, hoặc dùng action riêng `saveOutcomeUnknown` để bắt đầu đối soát. Action name/payload trong ví dụ đơn giản; production cần contract rõ tùy loại lỗi.

### 7.2. Không cập nhật một boolean `saved` chung cho mọi command

```ts
// Anti-pattern reducer:
on(saveSucceeded, state => ({
  ...state,
  saved: true
}));
```

Nếu A success nhưng B vẫn pending, `saved:true` toàn cục có thể làm UI báo “mọi thay đổi đã lưu” sai. Nên lưu kết quả **theo command ID** hoặc theo revision/entity với nghĩa rõ ràng.

## 8. API service cho thao tác ghi và hợp đồng server

Ví dụ API PATCH giả định backend:

- Nhận `Idempotency-Key` ổn định cho từng logical command.
- Dùng `If-Match` hoặc revision token để kiểm tra optimistic concurrency.
- Trả ACK có `commandId` và entity version mới.
- Xử lý authorization và dedup ở server.

Những điều này là **giả định thiết kế cho bài**, không mặc định mọi backend đều hỗ trợ.

```ts
// save-api.service.ts
import { Injectable, inject } from '@angular/core';
import {
  HttpClient, HttpHeaders
} from '@angular/common/http';
import { Observable } from 'rxjs';
import { SaveAck, SaveCommand } from './save.models';

@Injectable({ providedIn: 'root' })
export class SaveApi {
  private readonly http = inject(HttpClient);

  save(command: SaveCommand): Observable<SaveAck> {
    const headers = new HttpHeaders({
      'Idempotency-Key': command.commandId,
      // Backend của ví dụ nhận version ở header này.
      'If-Match': String(command.expectedVersion)
    });

    return this.http.patch<SaveAck>(
      '/api/tasks/' + encodeURIComponent(command.taskId),
      command.draft,
      { headers }
    );
  }
}
```

Generic `patch<SaveAck>` **chỉ giúp TypeScript** và không kiểm tra JSON runtime. Trong ứng dụng thực, cần validate response: `ack.commandId===command.commandId`, `ack.task.id===command.taskId`, version đúng hợp đồng, các trường đúng kiểu. Nếu backend dùng HTTP ETag chuẩn, `If-Match` cần là **ETag phù hợp**, không tùy tiện dùng số phiên bản đơn thuần; header ở ví dụ là **hợp đồng API giả định**.

### 8.1. Đừng tự cấp mới command ID khi retry HTTP

```ts
// SAI nếu tạo một ID mới trong mỗi subscription/retry:
return defer(() =>
  http.patch('/api/tasks/1', draft, {
    headers: { 'Idempotency-Key': createCommandId() }
  })
).pipe(retry({ count: 2 }));
```

Mỗi lần retry có thể thành một logical command mới theo góc nhìn backend. **Tạo ID một lần khi user gửi command**, dùng lại ID và payload trong tất cả attempts của command đó. Backend phải dedup có lưu cả fingerprint/payload, không chỉ tin client.

### 8.2. URL theo khóa entity, không theo mutable UI state

Không lấy `selectedTaskId()` bên trong mỗi retry/subscribe sau khi user đã chuyển task khác. Snapshot `taskId` nằm trong `SaveCommand` khiến request gắn đúng entity tại thời điểm phát.

## 9. Cách sửa trực tiếp: `concatMap` cho queue tuần tự

Với yêu cầu “mọi command đã nhận phải được thử **theo thứ tự**”, sửa Effect từ `switchMap` sang `concatMap`:

```ts
// save.effects.ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, concatMap, map, of } from 'rxjs';
import { SaveApi } from './save-api.service';
import {
  saveRequested, saveSucceeded, saveFailed
} from './save.actions';

@Injectable()
export class SaveEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(SaveApi);

  readonly save$ = createEffect(() => this.actions$.pipe(
    ofType(saveRequested),
    concatMap(({ command }) =>
      this.api.save(command).pipe(
        map(ack => saveSucceeded({ ack })),
        catchError(() => of(saveFailed({
          commandId: command.commandId,
          message: 'Không nhận được xác nhận lưu'
        })))
      )
    )
  ));
}
```

### 9.1. Sửa được điều gì?

Với A rồi B:

1. Effect nhận A, subscribe PATCH A.
2. B tới khi A pending: `concatMap` **queue B**, chưa subscribe PATCH B.
3. PATCH A có response: phát `saveSucceeded(A)` rồi inner A complete; nếu HTTP lỗi, catch phát `saveFailed(A)` rồi inner complete.
4. Effect bắt đầu PATCH B và tiếp tục xử lý kết quả riêng.
5. Một failure A **không tự làm outer Effect chết** vì catch ở trong inner.

`concatMap` giữ **thứ tự subscription** trong pipeline và không bỏ B chỉ vì A đang bận. Đây là bước sửa quan trọng đối với must-preserve commands, nhưng còn cần test conflict, retry và lifecycle.

### 9.2. Giới hạn: một A không complete sẽ chặn B

Nếu A là inner stream **không bao giờ complete**, `concatMap` chờ mãi và B không chạy. Ví dụ:

```ts
// Anti-pattern: queue command nhưng mỗi inner là stream dài hạn.
saveCommands$.pipe(
  concatMap(() => socketMessages$) // socketMessages$ không complete.
);
```

Đối với HTTP one-shot, thường có terminal result khi nhận response/error. Nhưng network có thể treo, retry không giới hạn có thể kéo dài, và component/feature có thể bị destroy. Cần **deadline có nghĩa nghiệp vụ**, timeout/unknown outcome handling, retry budget, queue visibility và xử lý đóng tab.

### 9.3. B là snapshot hay intent?

Giả sử A và B cùng sửa task:

```text
A: expectedVersion=4, title="Bản A"
B: expectedVersion=4, done=true

Server ACK A: version 5
B vẫn mang expectedVersion=4 → có thể 409/412.
```

`concatMap` không tự thay `expectedVersion` của B. Nếu B được tạo trước ACK A, bạn cần:

- **Xác nhận conflict** với người dùng, không im lặng ghi đè.
- Hoặc queue lưu **intent** và tính payload/version phù hợp sau ACK A theo contract rõ.
- Hoặc server cung cấp sequenced commands/conditional patch với idempotency.

**Không tự động sửa version của B mà không biết B dựa trên dữ liệu nào**; điều đó có thể làm mất cập nhật từ writer khác.

## 10. Khi không cần serial toàn cục: `mergeMap` cho commands độc lập

Nếu hai commands sửa **hai entity độc lập**, không yêu cầu thứ tự toàn cục, `mergeMap` có thể giữ cả hai mà không bắt B chờ A:

```ts
// save-parallel.effects.ts — lựa chọn thay thế, không đăng ký cùng SaveEffects.
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, map, mergeMap, of } from 'rxjs';
import { SaveApi } from './save-api.service';
import {
  saveRequested, saveSucceeded, saveFailed
} from './save.actions';

@Injectable()
export class ParallelSaveEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(SaveApi);

  readonly save$ = createEffect(() => this.actions$.pipe(
    ofType(saveRequested),
    mergeMap(({ command }) =>
      this.api.save(command).pipe(
        map(ack => saveSucceeded({ ack })),
        catchError(() => of(saveFailed({
          commandId: command.commandId,
          message: 'Không nhận được xác nhận lưu'
        })))
      ),
      3 // Tối đa 3 HTTP inner đang active trong Effect này.
    )
  ));
}
```

### 10.1. Giữ đủ nhưng có thể trả kết quả đảo thứ tự

`mergeMap` giữ cả A/B subscriptions nhưng nếu B nhanh hơn A, kết quả là:

```text
Action:       A -------- B ----------------->
HTTP A:      ├------------------------ ACK A
HTTP B:                ├--- ACK B
Result:                  B             A
```

Reducer không được suy `saveSucceeded(B)` đồng nghĩa A đã ACK. Phải cập nhật đúng `commandId/taskId/version`, không dựa vào thứ tự mảng result.

### 10.2. Concurrency limit không phải per-entity ordering

`mergeMap(project,3)` đảm bảo tối đa ba inner active **trong instance Effect này**, không bảo đảm hai commands cùng `taskId` không overlap. Nếu A/B cùng sửa một entity, hãy dùng **hàng đợi theo khóa**, queue domain hoặc server concurrency guard. Ngay cả hai entity khác nhau vẫn có thể không độc lập nếu một invariant toàn cục gắn chúng với nhau (ví dụ tổng ngân sách).

### 10.3. Vì sao không dùng `exhaustMap`?

`exhaustMap` **bỏ B** khi A đang active. Nó chỉ phù hợp nếu nghiệp vụ công khai rằng “click khi đang xử lý có thể bỏ” (ví dụ chặn double-submit của **cùng một ý định**, đồng thời UI vô hiệu nút). Nó **không** phù hợp khi A và B là hai edits khác nhau cần được xử lý, kể cả B tới trong lúc A pending.

## 11. Marble testing: chứng minh `switchMap` bỏ ACK A

`TestScheduler.run` cho phép test timeline ảo, không dùng network thật hay `setTimeout`. Trong ví dụ, actions là **hot Observable**, HTTP là **cold Observable**, và mỗi inner phát ACK sau bốn frame:

```text
Action$ hot : -a-b-----|
HTTP A cold: ----x|
HTTP B cold: ----x|

Thời điểm:    0 1 2 3 4 5 6 7 8 9 ...
Action A:       ^
Action B:           ^
ACK A dự kiến:        t5 (nhưng bị cancel t3)
ACK B:                   t7
```

### 11.1. Test anti-pattern: output mất A, subscription A bị hủy

```ts
// switchmap-write-antipattern.spec.ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('switchMap is wrong for must-preserve writes', () => {
  it('unsubscribes command A when B arrives', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({
      hot, cold, expectObservable, expectSubscriptions
    }) => {
      const commands$ = hot('-a-b-----|', {
        a: 'cmd-A',
        b: 'cmd-B'
      });
      const writeA$ = cold('----x|', { x: 'ACK-A' });
      const writeB$ = cold('----x|', { x: 'ACK-B' });

      const result$ = commands$.pipe(
        switchMap(command =>
          command === 'cmd-A' ? writeA$ : writeB$
        )
      );

      expectObservable(result$).toBe(
        '-------b-|',
        { b: 'ACK-B' }
      );
      expectSubscriptions(writeA$.subscriptions)
        .toBe('-^-!');      // Subscribe t1, cancel t3.
      expectSubscriptions(writeB$.subscriptions)
        .toBe('---^----!'); // Subscribe t3, complete t8.
    });
  });
});
```

**Đây là một test âm tính có chủ đích:** nó **chứng minh hành vi không phù hợp** với hợp đồng must-preserve, không có nghĩa nên triển khai `switchMap`. Đổi operator sang `concatMap` phải thay expected subscriptions/output theo mục 12.

### 11.2. Vì sao phải assert subscriptions?

Chỉ thấy output cuối là `ACK-B` chưa phân biệt được:

- A đã được unsubscribe bởi `switchMap`.
- A vẫn chạy nhưng được **reducer guard** bỏ result sau đó.
- A bị server từ chối vì conflict.
- A chưa bắt đầu do `exhaustMap` hay một filter phía trước.

`expectSubscriptions` chứng minh cụ thể **lúc nào inner Observable bắt đầu và kết thúc subscription**. Từ đó test mới liên kết được operator với nguy cơ mất ACK.

### 11.3. Một test chỉ có response đồng bộ sẽ không bắt được lỗi

```ts
import { of, switchMap } from 'rxjs';

const commands$ = of('cmd-A', 'cmd-B');
const result$ = commands$.pipe(
  switchMap(command => of('ACK:' + command))
);

// Kết quả có thể gồm cả ACK:A và ACK:B,
// vì inner của A complete đồng bộ trước khi B tới.
```

Hãy giữ inner A pending đủ lâu để action B đến **khi A còn active**. Đây là điều kiện tiền đề của lỗi.

## 12. Marble testing: `concatMap` giữ cả hai và bảo toàn thứ tự

Đổi đúng **một toán tử**:

```ts
// concatmap-write-queue.spec.ts
import { concatMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('concatMap preserves ordered write attempts', () => {
  it('queues B until A completes; both emit ACK', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({
      hot, cold, expectObservable, expectSubscriptions
    }) => {
      const commands$ = hot('-a-b-----|', {
        a: 'cmd-A',
        b: 'cmd-B'
      });
      const writeA$ = cold('----x|', { x: 'ACK-A' });
      const writeB$ = cold('----x|', { x: 'ACK-B' });

      const result$ = commands$.pipe(
        concatMap(command =>
          command === 'cmd-A' ? writeA$ : writeB$
        )
      );

      expectObservable(result$).toBe(
        '-----a----b|',
        { a: 'ACK-A', b: 'ACK-B' }
      );
      expectSubscriptions(writeA$.subscriptions)
        .toBe('-^----!');       // A t1..t6.
      expectSubscriptions(writeB$.subscriptions)
        .toBe('------^----!');  // B t6..t11.
    });
  });
});
```

### 12.1. Đọc từng frame để tránh nhầm

| Mốc | Sự kiện |
| --- | --- |
| t1 | A đến, subscribe A. |
| t3 | B đến, **queue B**, không subscribe B. |
| t5 | A phát ACK. |
| t6 | A complete, B mới subscribe. |
| t9 | Outer Actions complete, nhưng inner B vẫn active. |
| t10 | B phát ACK. |
| t11 | B complete, output mới complete. |

Test bảo vệ **hai điều khác nhau**: cả A/B có result terminal và B không bắt đầu trước khi A complete. Nếu chỉ assert array ACKs cuối, code `mergeMap` cũng có thể pass khi API tình cờ trả đúng thứ tự.

### 12.2. Queue không tự sửa lỗi nghiệp vụ

Ngay khi test trên PASS, vẫn phải test riêng:

- A lỗi hoặc timeout: B có được thử theo chính sách không?
- B dùng version đã lỗi thời: backend trả conflict đúng không?
- Component/feature bị destroy: lệnh đang chờ có bị mất không?
- A ACK thành công nhưng result action bị mất: có cơ chế đối soát không?
- A và B thuộc scopes/users khác nhau: có nên queue chung không?

`concatMap` bảo đảm **điều phối subscriptions**, không bảo đảm end-to-end exactly-once processing.

## 13. Marble testing: `mergeMap` không bỏ command nhưng ACK đảo thứ tự

Nếu A và B sửa **hai task độc lập**, `mergeMap` cho phép chạy song song:

```ts
// mergemap-write-parallel.spec.ts
import { mergeMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('mergeMap emits B ACK before A when B is faster', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const commands$ = hot('-a-b-----|', {
      a: 'cmd-A', b: 'cmd-B'
    });
    const writeA$ = cold('------x|', { x: 'ACK-A' });
    const writeB$ = cold('-x|', { x: 'ACK-B' });

    const result$ = commands$.pipe(
      mergeMap(command =>
        command === 'cmd-A' ? writeA$ : writeB$
      )
    );

    expectObservable(result$).toBe(
      '----b--a-|',
      { b: 'ACK-B', a: 'ACK-A' }
    );
    expectSubscriptions(writeA$.subscriptions)
      .toBe('-^------!');   // A t1..t8.
    expectSubscriptions(writeB$.subscriptions)
      .toBe('---^-!');      // B t3..t5.
  });
});
```

**Cả hai ACK tồn tại**, nhưng **result order B rồi A**. Reducer nên cập nhật **đúng commandId/entityId**, không dùng “ACK cuối luôn là bản mới nhất” như một quy tắc không điều kiện.

### 13.1. Concurrency giới hạn N không đảm bảo ordering

`mergeMap(project, 2)` giới hạn tối đa hai inner subscriptions trong pipeline, nhưng vẫn có A/B overlap và response đảo thứ tự. Khi cần nhiều parallel writes mà không quá tải backend, nên test **số inner active tối đa** và **mỗi command có outcome**; khi cần bảo đảm thứ tự cùng entity, áp dụng queue theo khóa hoặc server protocol.

## 14. Marble testing: `exhaustMap` bỏ command B, không queue

`exhaustMap` có thể phù hợp cho double-click submit nếu B **được phép bỏ**. Nó **không** sửa anti-pattern phải giữ mọi yêu cầu.

```ts
// exhaustmap-write-drop.spec.ts
import { exhaustMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('exhaustMap drops B while A active', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const commands$ = hot('-a-b-----|', {
      a: 'cmd-A', b: 'cmd-B'
    });
    const writeA$ = cold('----x|', { x: 'ACK-A' });
    const writeB$ = cold('----x|', { x: 'ACK-B' });

    const result$ = commands$.pipe(
      exhaustMap(command =>
        command === 'cmd-A' ? writeA$ : writeB$
      )
    );

    expectObservable(result$).toBe(
      '-----a---|',
      { a: 'ACK-A' }
    );
    expectSubscriptions(writeA$.subscriptions)
      .toBe('-^----!');
    expectSubscriptions(writeB$.subscriptions)
      .toBe([]);           // B không được subscribe.
  });
});
```

`exhaustMap` **không lưu B để chạy lại sau A complete**. Test cần khẳng định B không tạo HTTP cả trước lẫn sau khi A hoàn tất; chỉ một **action C mới** sau A mới được nhận.

### 14.1. Bảng đối chiếu expected behavior

| Operator | Result marble | A subscription | B subscription | Kết luận với must-preserve |
| --- | --- | --- | --- | --- |
| `switchMap` | `-------b-\|` | `-^-!` | `---^----!` | Sai: A không còn ACK. |
| `concatMap` | `-----a----b\|` | `-^----!` | `------^----!` | Phù hợp queue tuần tự. |
| `mergeMap` | `-----a-b-\|` với inner bằng độ trễ | `-^----!` | `---^----!` | Phù hợp command độc lập. |
| `exhaustMap` | `-----a---\|` | `-^----!` | Rỗng | Sai: B bị bỏ. |

Tất cả các marbles mô tả hành vi **subscription ở client**, không mô phỏng transaction hay rollback trên server.

## 15. Test NgRx Effects với typed actions và `provideMockActions`

Test operator thuần chứng minh semantics của RxJS; một test **Effect thật** phải dùng typed actions và kiểm tra output mang `commandId` đúng.

### 15.1. Setup isolated Effect test

```ts
// save.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import { Action } from '@ngrx/store';
import { provideMockActions } from '@ngrx/effects/testing';
import { Observable } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';
import { SaveApi } from './save-api.service';
import { SaveEffects } from './save.effects';
import { SaveAck, SaveCommand } from './save.models';
import {
  saveRequested, saveSucceeded, saveFailed
} from './save.actions';

describe('SaveEffects: do not lose commands', () => {
  let actions$: Observable<Action>;
  let api: jasmine.SpyObj<SaveApi>;
  let scheduler: TestScheduler;

  const commandA: SaveCommand = {
    commandId: 'cmd-A',
    taskId: 't-1',
    expectedVersion: 3,
    draft: { title: 'Báo cáo', done: false }
  };
  const commandB: SaveCommand = {
    commandId: 'cmd-B',
    taskId: 't-2',
    expectedVersion: 6,
    draft: { title: 'Kiểm tra', done: true }
  };
  const ackA: SaveAck = {
    commandId: 'cmd-A',
    task: {
      id: 't-1', title: 'Báo cáo', done: false, version: 4
    }
  };
  const ackB: SaveAck = {
    commandId: 'cmd-B',
    task: {
      id: 't-2', title: 'Kiểm tra', done: true, version: 7
    }
  };

  beforeEach(() => {
    scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });
    api = jasmine.createSpyObj<SaveApi>('SaveApi', ['save']);
    TestBed.configureTestingModule({
      providers: [
        SaveEffects,
        provideMockActions(() => actions$),
        { provide: SaveApi, useValue: api }
      ]
    });
  });

  it('queues command B until A completes', () => {
    scheduler.run(({
      hot, cold, expectObservable, expectSubscriptions
    }) => {
      const a = saveRequested({ command: commandA });
      const b = saveRequested({ command: commandB });
      actions$ = hot('-a-b-----|', { a, b });

      const writeA$ = cold<SaveAck>('---x|', { x: ackA });
      const writeB$ = cold<SaveAck>('-x|', { x: ackB });
      api.save.and.callFake(command =>
        command.commandId === 'cmd-A' ? writeA$ : writeB$
      );

      const effects = TestBed.inject(SaveEffects);
      expectObservable(effects.save$).toBe(
        '----a-b--|',
        {
          a: saveSucceeded({ ack: ackA }),
          b: saveSucceeded({ ack: ackB })
        }
      );
      expectSubscriptions(writeA$.subscriptions).toBe('-^---!');
      expectSubscriptions(writeB$.subscriptions).toBe('-----^-!');
    });

    expect(api.save).toHaveBeenCalledTimes(2);
    expect(api.save).toHaveBeenCalledWith(commandA);
    expect(api.save).toHaveBeenCalledWith(commandB);
  });
});
```

**Giải timeline:** A subscribe t1, ACK t4, complete t5; B tới t3 nhưng **chỉ subscribe t5**, ACK t6, complete t7; outer Actions complete t9. Kết quả có đủ hai success actions với command IDs tương ứng.

### 15.2. Vì sao không dùng `provideEffects(SaveEffects)` ở đây?

Test trên **chủ động subscribe `effects.save$`** qua `expectObservable`. Nếu đồng thời cung cấp NgRx Effects runner (`provideEffects`), có thể có **consumer thứ hai** subscribe cùng Effect và tạo requests/ACK trùng trong test. Với unit Effect test, một consumer là đủ. Với integration Store test, hãy để Effects runner sở hữu subscription và assert Store state thay vì subscribe thêm.

### 15.3. Test lỗi A nhưng B vẫn được thử

Ngay cả khi A trả lỗi, **B vẫn phải có terminal outcome** nếu đó là contract:

```ts
it('A fails but B is still processed', () => {
  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    actions$ = hot('-a-b-----|', {
      a: saveRequested({ command: commandA }),
      b: saveRequested({ command: commandB })
    });
    const writeA$ = cold<SaveAck>('---#'); // A lỗi t4.
    const writeB$ = cold<SaveAck>('-x|', { x: ackB });
    api.save.and.callFake(command =>
      command.commandId === 'cmd-A' ? writeA$ : writeB$
    );

    const effects = TestBed.inject(SaveEffects);
    expectObservable(effects.save$).toBe(
      '----ab---|',
      {
        a: saveFailed({
          commandId: 'cmd-A',
          message: 'Không nhận được xác nhận lưu'
        }),
        b: saveSucceeded({ ack: ackB })
      }
    );

    expectSubscriptions(writeA$.subscriptions).toBe('-^--!');
    expectSubscriptions(writeB$.subscriptions).toBe('----^-!');
  });
});
```

A lỗi t4, catch ở inner biến lỗi thành failure action và complete **ngay t4**, nên B trong queue bắt đầu t4, ACK t5. Nếu `catchError` nằm **ngoài toàn bộ `concatMap`**, whole Effect có thể complete và B bị mất.

### 15.4. Không giả định test fake HTTP chứng minh persistence

Ở đây `writeA$`/`writeB$` là các cold Observables nhân tạo, không phải backend thực. Test chỉ chứng minh Effect giữ đúng output và subscriptions theo policy. Backend cần contract test riêng cho idempotency/version/ACK.

## 16. Test HTTP thực ở phía Angular client: nhìn thấy request bị hủy

`HttpTestingController` là nơi xác minh endpoint, headers, request count và `TestRequest.cancelled` — đủ để tái hiện nguy cơ của `switchMap` mà không cần server thật.

### 16.1. Test anti-pattern với PATCH A pending

```ts
// bad-save-http.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { Action } from '@ngrx/store';
import { provideMockActions } from '@ngrx/effects/testing';
import { Subject } from 'rxjs';
import { BadSaveEffects } from './bad-save.effects';
import { SaveAck, SaveCommand } from './save.models';
import {
  saveRequested, saveSucceeded
} from './save.actions';

it('anti-pattern: PATCH A cancelled when B arrives', () => {
  const actions$ = new Subject<Action>();
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      BadSaveEffects,
      provideMockActions(() => actions$)
    ]
  });

  const http = TestBed.inject(HttpTestingController);
  const effects = TestBed.inject(BadSaveEffects);
  const outputs: Action[] = [];
  const subscription = effects.save$.subscribe(action => {
    outputs.push(action);
  });

  const commandA: SaveCommand = {
    commandId: 'cmd-A',
    taskId: 't-1',
    expectedVersion: 1,
    draft: { title: 'Đầu tiên', done: false }
  };
  const commandB: SaveCommand = {
    commandId: 'cmd-B',
    taskId: 't-2',
    expectedVersion: 1,
    draft: { title: 'Thứ hai', done: true }
  };

  actions$.next(saveRequested({ command: commandA }));
  const patchA = http.expectOne(req =>
    req.method === 'PATCH' &&
    req.url === '/api/tasks/t-1'
  );
  expect(patchA.cancelled).toBeFalse();

  actions$.next(saveRequested({ command: commandB }));
  expect(patchA.cancelled).toBeTrue(); // Anti-pattern được tái hiện.

  const patchB = http.expectOne(req =>
    req.method === 'PATCH' &&
    req.url === '/api/tasks/t-2'
  );
  const ackB: SaveAck = {
    commandId: 'cmd-B',
    task: {
      id: 't-2', title: 'Thứ hai', done: true, version: 2
    }
  };
  patchB.flush(ackB);

  expect(outputs).toEqual([saveSucceeded({ ack: ackB })]);
  subscription.unsubscribe();
  actions$.complete();
  http.verify({ ignoreCancelled: true });
  // Không flush PATCH A đã bị client hủy.
});
```

**Đây là một reproduction test của lỗi**, không phải kiểm thử “chấp nhận được” cho must-preserve business. `patchA.cancelled===true` xác nhận request A bị unsubscribe **ở client**. Nó không xác định backend A đã commit hay chưa.

### 16.2. Test phải được giữ khi sửa anti-pattern

Sau khi chuyển sang `SaveEffects` dùng `concatMap`, test cần đổi semantics:

- Khi B tới, `patchA.cancelled===false` vì Effect vẫn subscribe A.
- `PATCH B` **chưa** tồn tại cho tới khi A có response/error terminal.
- A hoàn tất → B bắt đầu.
- Có **hai result actions** gắn đúng command IDs.

Không nên chỉ thay expected output cuối mà bỏ assertion về request lifecycle.

## 17. Test HTTP cho `concatMap`: B thật sự chờ ACK A

### 17.1. Setup một consumer Effect và HTTP testing backend

```ts
// save-queue-http.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { Action } from '@ngrx/store';
import { provideMockActions } from '@ngrx/effects/testing';
import { Subject } from 'rxjs';
import { SaveEffects } from './save.effects';
import { SaveAck, SaveCommand } from './save.models';
import {
  saveRequested, saveSucceeded, saveFailed
} from './save.actions';

describe('SaveEffects queue with HttpTestingController', () => {
  let actions$: Subject<Action>;
  let http: HttpTestingController;
  let effects: SaveEffects;
  let outputs: Action[];
  let subscription: { unsubscribe(): void };

  const commandA: SaveCommand = {
    commandId: 'cmd-A',
    taskId: 't-1',
    expectedVersion: 1,
    draft: { title: 'Bản A', done: false }
  };
  const commandB: SaveCommand = {
    commandId: 'cmd-B',
    taskId: 't-2',
    expectedVersion: 5,
    draft: { title: 'Bản B', done: true }
  };

  const ackA: SaveAck = {
    commandId: 'cmd-A',
    task: {
      id: 't-1', title: 'Bản A', done: false, version: 2
    }
  };
  const ackB: SaveAck = {
    commandId: 'cmd-B',
    task: {
      id: 't-2', title: 'Bản B', done: true, version: 6
    }
  };

  beforeEach(() => {
    actions$ = new Subject<Action>();
    outputs = [];
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        SaveEffects,
        provideMockActions(() => actions$)
      ]
    });
    effects = TestBed.inject(SaveEffects);
    http = TestBed.inject(HttpTestingController);
    subscription = effects.save$.subscribe(action => {
      outputs.push(action);
    });
  });

  afterEach(() => {
    subscription.unsubscribe();
    actions$.complete();
    http.verify();
  });

  it('does not issue PATCH B until A is acknowledged', () => {
    actions$.next(saveRequested({ command: commandA }));
    const patchA = http.expectOne(req =>
      req.method === 'PATCH' &&
      req.url === '/api/tasks/t-1'
    );

    expect(patchA.request.body).toEqual(commandA.draft);
    expect(patchA.request.headers.get('Idempotency-Key'))
      .toBe('cmd-A');
    expect(patchA.request.headers.get('If-Match')).toBe('1');

    actions$.next(saveRequested({ command: commandB }));

    expect(patchA.cancelled).toBeFalse();
    http.expectNone(req =>
      req.method === 'PATCH' &&
      req.url === '/api/tasks/t-2'
    );

    patchA.flush(ackA);
    expect(outputs).toEqual([saveSucceeded({ ack: ackA })]);

    // B bắt đầu ngay sau inner A complete.
    const patchB = http.expectOne(req =>
      req.method === 'PATCH' &&
      req.url === '/api/tasks/t-2'
    );
    expect(patchB.request.body).toEqual(commandB.draft);
    expect(patchB.request.headers.get('Idempotency-Key'))
      .toBe('cmd-B');

    patchB.flush(ackB);
    expect(outputs).toEqual([
      saveSucceeded({ ack: ackA }),
      saveSucceeded({ ack: ackB })
    ]);
  });
});
```

### 17.2. Đây là test **queue**, không phải test network thực

`HttpTestingController` intercept client HTTP, giúp giữ PATCH A pending rồi chủ động `flush`. Backend thật không tham gia. Mọi assertions ở đây chứng minh **client dispatch và order**; idempotency/revision vẫn cần kiểm tra trên server.

### 17.3. Test A lỗi: B vẫn phải được thử

Đặt thêm vào `describe` của mục 17.1 để dùng các biến và setup chung:

```ts
it('A fails but B is still sent and acknowledged', () => {
  actions$.next(saveRequested({ command: commandA }));
  const patchA = http.expectOne('/api/tasks/t-1');

  actions$.next(saveRequested({ command: commandB }));
  http.expectNone('/api/tasks/t-2');

  patchA.flush('Validation failed', {
    status: 422,
    statusText: 'Unprocessable Entity'
  });
  expect(outputs).toEqual([
    saveFailed({
      commandId: 'cmd-A',
      message: 'Không nhận được xác nhận lưu'
    })
  ]);

  const patchB = http.expectOne('/api/tasks/t-2');
  patchB.flush(ackB);

  expect(outputs).toEqual([
    saveFailed({
      commandId: 'cmd-A',
      message: 'Không nhận được xác nhận lưu'
    }),
    saveSucceeded({ ack: ackB })
  ]);
});
```

Nếu A lỗi 422 và policy cho phép B tiếp tục, `catchError` trong inner xử lý A rồi giải phóng queue. **Một số domain có thể cần dừng queue sau A thất bại** (ví dụ B phụ thuộc kết quả A); khi ấy phải thiết kế failure policy/compensation thay vì để queue tiếp tục theo mặc định. Điều quan trọng là **quy tắc này phải explicit và có test**.

### 17.4. Test B không bị drop hay gửi trước

Hai assertions đặc biệt đáng giá:

```ts
// Trước ACK A: B chưa tạo HTTP request.
http.expectNone('/api/tasks/t-2');

// Sau ACK A: B phải tạo đúng một request.
const patchB = http.expectOne('/api/tasks/t-2');
```

Nếu chỉ test “B chưa có request trước ACK A”, cả `concatMap` và `exhaustMap` đều có thể pass. **Phải test thêm rằng B thật sự chạy sau A** để phân biệt **queue** với **drop**.

## 18. Queue toàn cục hay theo entity? Chọn đúng phạm vi ordering

`concatMap` trong `SaveEffects` tạo một queue **toàn bộ `saveRequested` mà Effect nhìn thấy**. Nếu task t-1 bị treo, task t-999 cũng bị chặn dù chúng độc lập. Ở ứng dụng có nhiều tabs, users, tasks, điều này có thể không cần thiết.

### 18.1. Ba mô hình ordering

| Mô hình | A/B cùng task | A/B khác task | Rủi ro |
| --- | --- | --- | --- |
| **Global `concatMap`** | Tuần tự | Cũng tuần tự | Head-of-line blocking, backlog dài. |
| **Global `mergeMap`** | Có thể song song | Có thể song song | Race trên cùng task nếu không có revision guard. |
| **Per-task queue + parallel giữa keys** | Tuần tự theo mỗi `taskId` | Có thể song song | Phải xử lý nhóm/lifetime, conflict backend. |

Nếu invariants của domain **liên kết nhiều tasks** (ví dụ tổng số slot có giới hạn), queue theo task ID có thể không đủ; cần lock/transaction/backend policy theo phạm vi thực.

### 18.2. Mô hình hóa bằng `groupBy` với source hữu hạn

```ts
// per-entity-queue.spec.ts
import { concatMap, groupBy, mergeMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

interface Command {
  readonly id: string;
  readonly taskId: string;
}

it('serializes same task; allows independent tasks in parallel', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const actions$ = hot('-abc------|', {
      a: { id: 'A', taskId: 't-1' } as Command,
      b: { id: 'B', taskId: 't-1' } as Command,
      c: { id: 'C', taskId: 't-2' } as Command
    });
    const a$ = cold('----x|', { x: 'ACK-A' });
    const b$ = cold('----x|', { x: 'ACK-B' });
    const c$ = cold('--x|', { x: 'ACK-C' });

    const request = (command: Command) => {
      if (command.id === 'A') return a$;
      if (command.id === 'B') return b$;
      return c$;
    };

    const result$ = actions$.pipe(
      groupBy(command => command.taskId),
      mergeMap(group$ => group$.pipe(
        concatMap(command => request(command))
      ))
    );

    // A subscribe t1, complete t6.
    // B thuộc t-1 tới t2 nhưng subscribe t6, ACK t10.
    // C thuộc t-2 subscribe t3, ACK t5.
    // A và C cùng ACK t5; B ACK t10; output complete t11.
    expectObservable(result$).toBe(
      '-----(ac)-b|',
      {
        a: 'ACK-A',
        c: 'ACK-C',
        b: 'ACK-B'
      }
    );
    expectSubscriptions(a$.subscriptions).toBe('-^----!');
    expectSubscriptions(b$.subscriptions).toBe('------^----!');
    expectSubscriptions(c$.subscriptions).toBe('---^--!');
  });
});
```

Với simultaneous notifications, ký hiệu `(ac)` biểu diễn A/C trong cùng frame. **Nhóm `(ac)` dài bốn ký tự**, do đó ký hiệu `-` **sau dấu đóng nhóm** trong expected marble đưa timeline từ t9 đến t10 trước khi phát B. Nội dung quan trọng là **A và C đều nhận ACK tại t5**, B nhận ACK t10, đồng thời B vẫn đợi A complete.

### 18.3. Cảnh báo khi dùng `groupBy` trong root Effects

`groupBy` trên nguồn `Actions` dài hạn có thể giữ các group cho tới khi nguồn complete; trong app có nhiều task IDs, số nhóm có thể tăng rất lớn. Một triển khai production phải có **lifecycle/duration cho group**, policy khi entity bị đóng và giới hạn backlog:

- `duration` gắn với event đóng scope, nếu có thể hủy queue hợp lệ.
- Ownership theo component/feature nơi queue có lifetime rõ.
- Một queue service có map keyed workers, cleanup khi terminal/idle, không dựa vào group tồn tại mãi.
- Backend queue/command processing nếu cần durability.

**Không dùng `takeUntil` để tự động xóa các commands chưa ACK chỉ vì UI đóng**, khi hợp đồng bắt buộc giữ mọi yêu cầu. Đóng scope cần một quyết định rõ: tiếp tục dưới owner dài hạn, persist rồi replay hoặc chặn điều hướng với trạng thái pending.

### 18.4. Kiểm thử bất biến theo khóa

Một regression suite cần ít nhất:

1. A/B cùng `taskId`: B không subscribe trước khi A complete.
2. A task t-1 và C task t-2: có thể overlap nếu domain cho phép.
3. A task t-1 lỗi: B cùng task vẫn được xử lý theo failure policy.
4. Group/owner bị đóng: không silent drop commands đã được accepted.
5. App restart/offline: policy durability được thể hiện bên ngoài RxJS memory queue.

## 19. Autosave: “latest snapshot” không đồng nghĩa “mọi command”

Khi user liên tục gõ, không phải mỗi phím là một transaction bắt buộc. Một autosave có thể chọn mục tiêu **persist revision cuối cùng** thay vì lưu mọi snapshot trung gian. Nhưng cần tuyên bố rõ hợp đồng này.

### 19.1. Hai loại event khác nhau

```text
DraftChanged("A")   → state nháp mới, không phải Save command đã accept.
DraftChanged("AB")  → state nháp mới hơn.
Debounce 500 ms     → chỉ snapshot cuối được gửi vào Save queue.

SaveRequested(cmd-7, snapshot="AB") → command đã được nhận,
                                      phải có ACK/failure/unknown outcome.
```

**Điểm thiết kế quan trọng:** coalesce **draft changes trước khi** biến thành command. **Đừng coalesce bằng cách hủy tùy tiện một PATCH đã được server nhận**.

### 19.2. Pipeline tách input nháp và queue command

```ts
// autosave-intent.ts — fragment áp dụng trong facade/service có owner.
import {
  debounceTime, distinctUntilChanged, map
} from 'rxjs';

const stabilizedDraft$ = draftChanges$.pipe(
  map(draft => ({
    title: draft.title.trim(),
    done: draft.done
  })),
  distinctUntilChanged((a, b) =>
    a.title === b.title && a.done === b.done
  ),
  debounceTime(500)
);

// Khi stabilizedDraft$ phát, facade tạo SaveCommand có commandId,
// sau đó dispatch saveRequested({command}) vào queue bảo toàn lệnh.
```

`draftChanges$` là dependency của UI; fragment này chỉ tạo các snapshot **ứng viên** sau debounce. Một hệ thống autosave đúng còn cần:

- Revision/bản nháp cuối cùng (ví dụ `draftVersion`), ACK đang chờ và trạng thái “đang lưu”.
- Nếu bản nháp thay đổi **trong lúc Save A đang chạy**, đảm bảo sau ACK A còn có Save B cho snapshot mới nhất.
- Khi người dùng rời trang, phải có chính sách đối với snapshot chưa qua debounce và command chưa ACK.
- Dùng backend revision/ETag để không ghi đè bản mới bằng ACK hoặc request cũ.

### 19.3. `switchMap` có thể phù hợp cho validation/preview

```ts
// Đúng nếu API chỉ kiểm tra/preview, không tạo side effect.
draftChanges$.pipe(
  debounceTime(300),
  switchMap(draft => api.preview(draft))
);
```

Nếu `api.preview` **thực sự ghi** một audit record hoặc thay entity ở server, tên method “preview” không biến thao tác đó thành read-only. Phải xét **contract thực**, không xét nhãn UI.

### 19.4. “Latest wins” cũng cần chống response/commit đảo thứ tự

Giả sử Save A sửa title thành X, Save B sửa thành Y. Nếu cho chạy song song và backend hoàn tất A **sau** B, dữ liệu cuối trên server có thể là X, dù UI muốn Y. Chỉ kiểm tra **ACK B về sau** không đủ. Cần:

- Serialize writes cho cùng entity, **hoặc**
- Conditional update theo revision/version do server kiểm soát, **hoặc**
- Protocol latest-revision-wins có thứ tự phiên bản monotonic do backend áp dụng.

**Không coi `switchMap` ở client là một cơ chế last-write-wins ở database.**

## 20. Retry, timeout và idempotency khi outcome chưa rõ

Khi Save A trả HTTP 503 trước khi server xử lý, retry có thể hợp lý. Nhưng khi client timeout/mất ACK **sau commit**, retry cùng payload có thể tạo duplicate nếu operation không idempotent.

### 20.1. Ba trạng thái lỗi cần phân biệt

| Tình huống | Client biết chắc điều gì? | Chính sách an toàn hơn |
| --- | --- | --- |
| Validation 422 với error contract rõ | Backend từ chối payload | Fail, sửa input, không retry y nguyên. |
| Conflict 409/412 | Version/invariant không còn hợp lệ | Resolve conflict, rebase/review, không ghi đè mù. |
| Timeout, mất kết nối, 502/503 không rõ commit | **Có thể không biết** server đã commit hay chưa | Query status theo commandId hoặc retry idempotent có dedup. |

Không nên map mọi lỗi thành “command chắc chắn chưa thực hiện”. Nếu operation có side effect, một timeout chỉ là **mất xác nhận**, cần xử lý trạng thái unknown khi không có bằng chứng.

### 20.2. Retry phải giữ cùng commandId

```ts
// retry-policy.ts — minh họa sau khi backend có idempotency contract.
import {
  Observable, retry, throwError, timer
} from 'rxjs';
import { HttpErrorResponse } from '@angular/common/http';
import { SaveAck, SaveCommand } from './save.models';
import { SaveApi } from './save-api.service';

function mayRetryTransient(error: unknown): boolean {
  return error instanceof HttpErrorResponse &&
    [0, 408, 429, 502, 503, 504].includes(error.status);
}

export function saveWithBoundedRetry(
  api: SaveApi,
  command: SaveCommand
): Observable<SaveAck> {
  // command.commandId không đổi trong mọi attempts.
  return api.save(command).pipe(
    retry({
      count: 2,
      delay: (error, attemptNumber) => {
        if (!mayRetryTransient(error)) {
          return throwError(() => error);
        }
        const delayMs = Math.min(
          200 * (2 ** (attemptNumber - 1)),
          1_500
        );
        return timer(delayMs);
      }
    })
  );
}
```

Đây là **policy minh họa**, chỉ an toàn cho thao tác ghi khi **backend thực sự deduplicate cùng command ID + payload** và các trường hợp retry được cho phép theo contract. `count:2` là **hai lần retry sau attempt đầu**, tối đa ba attempts. Backoff ở ví dụ là 200 ms rồi 400 ms; production nên xét `Retry-After`, jitter, max elapsed time và queue fairness.

### 20.3. Retry sau timeout không được coi là request mới

```text
Logical command: cmd-17, payload P
Attempt 1: PATCH(cmd-17,P) → server commit → client mất ACK
Attempt 2: PATCH(cmd-17,P) → backend dedup → trả lại cùng kết quả
```

Chính backend phải đảm bảo attempt 2 **không commit P lần nữa**. Nếu client tạo `cmd-18` trong attempt 2, backend có thể coi là command mới và commit lần hai.

### 20.4. Test cần đo số attempts lẫn số logical commands

Một retry effect có thể tạo **ba HTTP requests nhưng chỉ một logical command ID**. Vì vậy:

- `HttpTestingController`: assert có 1/2/3 HTTP attempts theo policy.
- Action/reducer: assert **một commandId** đang được theo dõi, chỉ terminal outcome tương ứng.
- Backend contract: assert cùng commandId được dedup, không tạo nhiều transactions.
- UI: không hiển thị “đã lưu” trước ACK/status lookup được xác nhận.

Không suy “một success action” nghĩa là “chỉ có một HTTP attempt”.

## 21. Reducer: theo dõi từng command thay vì một cờ saved toàn cục

Một Effect đúng chỉ đảm bảo phát actions phù hợp; reducer vẫn phải giữ **đúng terminal outcome của từng command**. Với hai commands A/B, ACK A không được chuyển B từ pending sang succeeded.

### 21.1. State phân biệt pending và outcome

```ts
// save.reducer.ts
import { createReducer, on } from '@ngrx/store';
import { Task } from './save.models';
import {
  saveRequested, saveSucceeded, saveFailed
} from './save.actions';

export type CommandStatus =
  | 'pending'
  | 'acknowledged'
  | 'needsAttention';

export interface SaveState {
  readonly statusByCommand: Readonly<
    Record<string, CommandStatus>
  >;
  readonly messageByCommand: Readonly<
    Record<string, string>
  >;
  readonly tasksById: Readonly<Record<string, Task>>;
}

export const initialSaveState: SaveState = {
  statusByCommand: {},
  messageByCommand: {},
  tasksById: {}
};

export const saveReducer = createReducer(
  initialSaveState,

  on(saveRequested, (state, { command }): SaveState => ({
    ...state,
    statusByCommand: {
      ...state.statusByCommand,
      [command.commandId]: 'pending'
    }
  })),

  on(saveSucceeded, (state, { ack }): SaveState => {
    if (state.statusByCommand[ack.commandId] !== 'pending') {
      return state; // Unknown/duplicate/late ACK theo policy mẫu.
    }
    return {
      ...state,
      statusByCommand: {
        ...state.statusByCommand,
        [ack.commandId]: 'acknowledged'
      },
      tasksById: {
        ...state.tasksById,
        [ack.task.id]: { ...ack.task }
      }
    };
  }),

  on(saveFailed, (state, { commandId, message }): SaveState => {
    if (state.statusByCommand[commandId] !== 'pending') {
      return state;
    }
    return {
      ...state,
      statusByCommand: {
        ...state.statusByCommand,
        [commandId]: 'needsAttention'
      },
      messageByCommand: {
        ...state.messageByCommand,
        [commandId]: message
      }
    };
  })
);
```

`needsAttention` **không khẳng định server chắc chắn không commit**. Với lỗi mơ hồ, UI nên hiển thị “Chưa xác nhận kết quả, cần đối soát”. Logic sản xuất cần phân loại 422/409/timeout riêng, cũng như kiểm tra `ack.commandId/task.id/version`. Ví dụ reducer không thay thế API validation.

### 21.2. Test hai commands có outcomes độc lập

```ts
// save.reducer.spec.ts
import {
  saveReducer, initialSaveState
} from './save.reducer';
import {
  saveRequested, saveSucceeded, saveFailed
} from './save.actions';

describe('saveReducer: per-command state', () => {
  const a = {
    commandId: 'cmd-A',
    taskId: 't-1',
    expectedVersion: 1,
    draft: { title: 'A', done: false }
  };
  const b = {
    commandId: 'cmd-B',
    taskId: 't-2',
    expectedVersion: 1,
    draft: { title: 'B', done: true }
  };

  it('ACK A không làm B hết pending', () => {
    const pendingA = saveReducer(
      initialSaveState,
      saveRequested({ command: a })
    );
    const pendingAB = saveReducer(
      pendingA,
      saveRequested({ command: b })
    );

    const afterAckA = saveReducer(
      pendingAB,
      saveSucceeded({
        ack: {
          commandId: 'cmd-A',
          task: {
            id: 't-1', title: 'A', done: false, version: 2
          }
        }
      })
    );

    expect(afterAckA.statusByCommand['cmd-A'])
      .toBe('acknowledged');
    expect(afterAckA.statusByCommand['cmd-B'])
      .toBe('pending');

    const afterFailureB = saveReducer(
      afterAckA,
      saveFailed({
        commandId: 'cmd-B',
        message: 'Version conflict'
      })
    );
    expect(afterFailureB.statusByCommand['cmd-A'])
      .toBe('acknowledged');
    expect(afterFailureB.statusByCommand['cmd-B'])
      .toBe('needsAttention');
    expect(afterFailureB.tasksById['t-1'].version).toBe(2);
  });

  it('duplicate ACK cùng command không commit lần thứ hai', () => {
    const started = saveReducer(
      initialSaveState,
      saveRequested({ command: a })
    );
    const successAction = saveSucceeded({
      ack: {
        commandId: 'cmd-A',
        task: {
          id: 't-1', title: 'A', done: false, version: 2
        }
      }
    });
    const first = saveReducer(started, successAction);
    const second = saveReducer(first, successAction);

    expect(second).toBe(first);
    expect(second.statusByCommand['cmd-A'])
      .toBe('acknowledged');
  });
});
```

**Giới hạn quan trọng:** reducer ignore duplicate ACK **không bảo đảm** backend đã dedup side effect. Dữ liệu server phải được bảo vệ bằng idempotency/uniqueness/revision ở tầng server.

### 21.3. Hai commands cùng task và response đảo thứ tự

Với `mergeMap`, ACK B có thể đến trước ACK A cho cùng `taskId`. Nếu reducer cứ upsert `tasksById[id]=ack.task`, ACK cũ có thể ghi đè version mới. Một chính sách bảo vệ entity cache là chỉ chấp nhận version không thấp hơn:

```ts
// Fragment minh họa trong reducer, khi backend version tăng đơn điệu.
const current = state.tasksById[ack.task.id];
if (current && ack.task.version < current.version) {
  // Không ghi đè entity đã có version mới hơn.
  return state;
}
```

**Điều kiện:** backend phải định nghĩa `version` tăng đơn điệu và nhất quán theo entity. Không tự suy version từ thời điểm ACK đến. Nếu concurrency liên quan thay đổi cùng entity, vẫn cần version conflict handling ngoài việc giữ cache đúng.

## 22. Signals/ComponentStore: anti-pattern vẫn tồn tại ngoài NgRx

Không chỉ NgRx Effects; bất kỳ Observable pipeline nào nhận **command stream** đều có nguy cơ nếu dùng `switchMap` không đúng.

### 22.1. Service queue với Signals làm read model

```ts
// local-save-queue.service.ts
import {
  DestroyRef, Injectable, inject, signal
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  Subject, catchError, concatMap, map, of
} from 'rxjs';
import { SaveApi } from './save-api.service';
import {
  SaveCommand, SaveOutcome
} from './save.models';

@Injectable()
export class LocalSaveQueue {
  private readonly api = inject(SaveApi);
  private readonly destroyRef = inject(DestroyRef);
  private readonly commands$ = new Subject<SaveCommand>();

  readonly outcomes = signal<readonly SaveOutcome[]>([]);

  constructor() {
    this.commands$.pipe(
      concatMap(command =>
        this.api.save(command).pipe(
          map((ack): SaveOutcome => ({
            kind: 'succeeded', ack
          })),
          catchError(() => of<SaveOutcome>({
            kind: 'failed',
            commandId: command.commandId,
            message: 'Chưa nhận được xác nhận lưu'
          }))
        )
      ),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(outcome => {
      this.outcomes.update(current => [...current, outcome]);
    });
  }

  enqueue(command: SaveCommand): void {
    this.commands$.next(command);
  }
}
```

### 22.2. Scope quyết định có giữ command khi rời view không

- Nếu `LocalSaveQueue` có `providers:[LocalSaveQueue]` **trên component**, destroy component dọn subscription. **Các commands pending/active có thể bị mất theo owner lifetime.**
- Nếu service được provide ở **root/application**, navigation khỏi component không tự destroy queue; queue có thể tiếp tục khi app đang sống.
- Nếu phải sống qua **reload/crash**, root singleton vẫn chưa đủ; cần durable outbox/persistence/remote command acceptance.

**Không nên chỉ đổi `switchMap` thành `concatMap` rồi tuyên bố “không bao giờ mất yêu cầu”**. Queue chỉ giữ commands trong bộ nhớ của active subscription.

### 22.3. Test owner teardown đúng nghĩa

```ts
// Pseudocode test logic; sử dụng fixture injector thực khi implement:
// 1. Tạo host với providers:[LocalSaveQueue].
// 2. queue.enqueue(A), bắt PATCH A pending.
// 3. queue.enqueue(B); PATCH B chưa được tạo.
// 4. fixture.destroy().
// 5. Xác nhận PATCH A bị cancel ở client.
// 6. Không có PATCH B mới từ owner đã bị destroy.
// 7. Kết luận: component-scoped queue KHÔNG đạt yêu cầu
//    persist commands qua navigation.
```

Đây là một **negative test bắt kiến trúc sai**, không phải acceptance test cho must-preserve across navigation. Nếu nghiệp vụ đòi giữ B sau khi view đóng, owner phải dài hạn hơn; test lại tại **đúng owner** và kiểm chứng B vẫn có terminal result.

### 22.4. ComponentStore/SignalStore có cùng câu hỏi

Với NgRx ComponentStore `this.effect` hoặc SignalStore `rxMethod`, việc chọn `switchMap`/`concatMap` vẫn quyết định **inner Observable lifecycle**. Cần hỏi:

- Store được provide ở component/route/root?
- Effect/rxMethod có bị hủy khi store owner destroy?
- Pending commands là state durable hay chỉ nằm trong pipeline?
- Result actions/Signal outcome được gắn ID nào?
- Có bị hai view cùng đưa lệnh vào một queue toàn cục không?

Signals phản ánh **snapshot state**; chúng không tự làm một queue command trở nên durable hay exactly-once.

## 23. Vòng đời: component đóng nhưng yêu cầu nghiệp vụ còn phải hoàn thành

Một ứng dụng có thể phải cho phép người dùng điều hướng sang màn hình khác trong khi Save vẫn đang chạy.

### 23.1. Hai hợp đồng khác nhau

| Yêu cầu | Owner nên cân nhắc | Test phải chứng minh |
| --- | --- | --- |
| Tắt dialog = hủy preview/query | Component-scoped owner | Request bị cancel khi component destroy. |
| Đóng editor nhưng Save vẫn tiếp tục khi app sống | Root/feature owner dài hạn hơn | Destroy editor **không cancel** Save queue. |
| Đóng tab/reload mà vẫn phải bảo toàn command | Durable outbox/server acceptance | Command được phục hồi hoặc được server xử lý sau reload. |
| Logout/đổi tenant khi Save pending | Auth-scoped coordinator | Policy rõ: chặn chuyển, hoàn tất trước hoặc chuyển ownership an toàn. |

Nếu queue gắn với editor component, `takeUntilDestroyed` hoạt động **đúng thiết kế của Angular** khi hủy queue. Sai nằm ở **chọn owner**, không phải ở operator.

### 23.2. Đừng dùng `takeUntil(routeLeft$)` trên must-preserve write một cách vô thức

```ts
// Có thể sai: navigaton làm hủy PATCH trước ACK.
saveCommands$.pipe(
  concatMap(command => api.save(command)),
  takeUntil(routeLeft$)
);
```

`takeUntil` trên queue **hủy toàn pipeline**, gồm active inner và commands đang chờ. Nếu nghiệp vụ bắt buộc xử lý mọi command đã accept, điều này **mâu thuẫn hợp đồng**. Cần chuyển ownership sang coordinator dài hạn, hoặc đợi/persist trước khi rời view.

### 23.3. Bền vững qua reload: outbox pattern

```text
UI tạo logical command có commandId + immutable payload
             │
             ▼
Ghi vào durable outbox (client/server theo kiến trúc)
             │
             ▼
Worker/coordinator gửi command đến backend có idempotency
             │
             ▼
ACK được đối soát theo commandId
             │
             ▼
Outbox đánh dấu acknowledged / needs reconciliation
```

**Durability là một cam kết sản phẩm và bảo mật**, không phải một operator RxJS. Một local outbox có thể cần IndexedDB, retry có kiểm soát, xử lý logout, bảo vệ dữ liệu nhạy cảm và quy định xóa dữ liệu. Không tự ghi thông tin nhạy cảm vào local storage không được bảo vệ chỉ để “giữ command”.

### 23.4. NgRx root Effect cũng không phải queue durable

Một Effects runner root sống lâu hơn component nhưng vẫn chết khi tab/browser/app chết. Nếu nghiệp vụ cần end-to-end delivery, backend acknowledgment và persistence là tầng bắt buộc. Test client chỉ kiểm tra đúng **lifetime đã thiết kế**, không hứa quá phạm vi đó.

## 24. Hợp đồng backend cho command cần bảo toàn

Đổi `switchMap` thành `concatMap` chỉ là bước đầu. Để tăng độ tin cậy end-to-end, cần làm rõ API contract.

### 24.1. Các bảo đảm tối thiểu cần đối chiếu

| Bảo đảm | Trách nhiệm chính | Bằng chứng kiểm thử |
| --- | --- | --- |
| `commandId` duy nhất cho logical command | Client/domain coordinator | Cùng ID qua retries, khác ID cho commands khác nhau. |
| Backend idempotency | Backend | Gửi lại cùng ID + payload không thực hiện side effect lần hai. |
| Payload fingerprint | Backend | Cùng key nhưng payload khác bị từ chối/đối soát rõ. |
| Authorization | Backend | Không thể ghi entity/tenant ngoài quyền bằng cách sửa taskId. |
| Optimistic concurrency | Backend | `If-Match`/version cũ bị 409/412, không mất update. |
| ACK có command ID | API contract | ACK liên kết đúng command và entity/version. |
| Status lookup khi mất ACK | Backend/coordinator | Có thể truy vấn kết quả theo command ID. |
| Retry budget/backoff | Client/worker | Không retry vô hạn, không tạo request storm. |
| Durable acceptance | Outbox/server | Không mất command đã accept sau restart theo phạm vi cam kết. |

### 24.2. Một ví dụ backend idempotency contract

```text
POST /commands
Idempotency-Key: cmd-9
Body: { "taskId": "t-1", "operation": "markDone" }

Lần gửi đầu:
  202 Accepted / 200 OK, lưu commandId và kết quả.

Lần gửi lại cùng ID + cùng payload:
  Trả lại trạng thái/kết quả đã biết,
  KHÔNG thực thi markDone lần thứ hai.

Lần gửi lại cùng ID nhưng payload khác:
  Trả conflict do key bị tái sử dụng sai.
```

Đây là **một contract minh họa**, không phải HTTP standard tự vận hành. Backend thực tế có thể dùng response/status khác nhưng phải giữ **ngữ nghĩa dedup và truy vấn** ổn định.

### 24.3. “Exactly once” không xuất hiện chỉ nhờ RxJS

Trong hệ phân tán, có thể mất response sau commit, retry trùng lệnh và nhiều replicas. Ta có thể thiết kế **effectively-once business semantics** thông qua idempotency + transaction/unique constraint + outbox/inbox; không thể chứng minh tính đúng đó chỉ bằng `concatMap` hoặc marbles phía client.

### 24.4. Phân loại kết quả “thất bại” cẩn thận

- **422 validation:** có bằng chứng từ server rằng payload bị từ chối theo contract.
- **409/412 conflict:** cần reconcile version/intent.
- **Timeout/status 0:** có thể là **unknown outcome**, không thể khẳng định backend chưa làm.
- **5xx:** có thể chưa commit hoặc đã commit trước khi lỗi; xem API contract.
- **User cancel trước gửi:** có thể không gửi, nhưng nếu request đã vào mạng thì vẫn cần xem kết quả/đối soát.

Hiển thị UI “Lưu thất bại, không có thay đổi nào” sau timeout mà không có evidence có thể làm người dùng gửi lặp.

## 25. Optimistic UI và ACK: nhìn thấy thay đổi không có nghĩa đã lưu

Một UI có thể cập nhật ngay khi người dùng nhấn Save, rồi gửi command bất đồng bộ. Đây là **optimistic update**, khác với **persistence confirmed**.

### 25.1. Ba lớp state nên tách

```text
Draft đang chỉnh ──────────────────────────► Local view
     │
     ▼
Command cmd-42 accepted vào queue ────────► Pending indicator
     │
     ▼
Backend ACK cmd-42 + version mới ─────────► Confirmed state
     │
     └─ error/unknown ────────────────────► Conflict/reconcile/attention
```

Ví dụ:

- User thấy nút chuyển sang “Đã đánh dấu hoàn tất” **ngay khi click**.
- `SaveCommand(cmd-42)` được đưa vào queue.
- API chưa ACK nên **không được coi UI là đã persist**.
- Nếu ACK đến, commit confirmed version.
- Nếu conflict, có thể rollback **có chọn lọc** hoặc hiển thị diff/reconcile.

### 25.2. Bẫy khi ACK A đến sau người dùng đã tạo draft B

```text
t1  User draft A → Optimistic view A, queue Save A.
t2  User sửa tiếp thành B → Optimistic view B, queue Save B.
t3  ACK A đến → Nếu reducer gán view=ACK A, UI có thể giật về A.
t4  ACK B đến → View mới lại chuyển sang B.
```

**Không overwrite draft hiện hành bằng ACK của command cũ** chỉ vì ACK đến sau. Có thể tách `draftVersion` và `confirmedVersion`, hoặc giữ pending operation log để áp dụng result theo đúng revision/commandId.

### 25.3. Rollback không được ghi đè một thao tác mới hơn

Nếu A thất bại, B đã được người dùng chỉnh tiếp, rollback toàn bộ state về snapshot trước A có thể làm mất B. Chính sách đúng cần xét:

- A và B có phụ thuộc nhau không?
- B đã được accepted/ACK chưa?
- Lỗi là 422 chắc chắn từ chối, 409 conflict hay timeout unknown?
- Có thể rollback riêng effect của A mà giữ B không?
- Backend version nào là confirmed truth?

Một optimistic reducer chỉ lưu `previousState` rồi restore vô điều kiện khi A lỗi có thể sai. Test với **hai commands overlap và một failure đến muộn** là cần thiết.

### 25.4. Test UI phải phân biệt pending và acknowledged

Khi có hai saves A/B:

1. Sau dispatch A/B, UI hiển thị **2 pending** hoặc trạng thái tương ứng.
2. Sau ACK A, UI không được báo toàn bộ form đã lưu khi B còn pending.
3. Sau ACK B, UI mới có thể báo tất cả các commands đã xác nhận.
4. Nếu ACK A mất, UI hiển thị **needs reconciliation**, không khẳng định server chưa commit.

NgRx selectors/Signals có thể dẫn xuất số pending từ `statusByCommand`; không cần một writable boolean `isEverythingSaved` được cập nhật độc lập.

## 26. Ma trận kiểm thử từ RxJS đến backend

Một bài kiểm thử anti-pattern đủ mạnh phải có ít nhất một ca **overlap**, một ca **error**, một ca **lifecycle** và một ca **server ambiguity**. Dưới đây là ma trận thực hành:

| Cấp test | Kịch bản | Assertion quan trọng |
| --- | --- | --- |
| Pure RxJS | `switchMap` A/B overlap | A unsubscribe tại B, không phát ACK A. |
| Pure RxJS | `concatMap` A/B overlap | B subscribe sau A complete, có ACK A/B. |
| Pure RxJS | `mergeMap` A chậm/B nhanh | Hai inner overlap, ACK B trước A. |
| Pure RxJS | `exhaustMap` A/B overlap | B không bao giờ subscribe. |
| Pure RxJS | `mergeMap(project,2)` với A/B/C | C chờ slot; không có ba inner active cùng lúc. |
| Pure RxJS | Per-entity A/B cùng task | B chỉ start sau A complete. |
| Pure RxJS | Per-entity C task khác | C có thể overlap A. |
| Effect | Typed `saveRequested` A/B | Không mất commandId nào. |
| Effect | A lỗi, B pending | `saveFailed(A)` rồi B được thử. |
| HTTP client | Dùng sai `switchMap` với PATCH | `TestRequest.cancelled===true` cho A. |
| HTTP client | Queue đúng `concatMap` | PATCH B chưa tạo trước khi A.flush. |
| HTTP client | Queue đúng sau A | PATCH B được tạo sau ACK/failure A. |
| HTTP client | Request headers | `Idempotency-Key`/If-Match/payload đúng. |
| Reducer | A ACK, B pending | B vẫn pending, không “all saved”. |
| Reducer | ACK trùng command | Không commit state lần thứ hai. |
| Reducer | ACK khác entity ID | Reject/không ghi nhầm scope. |
| Reducer | ACK cũ version thấp | Không ghi đè version mới hơn. |
| UI | Optimistic B, ACK A đến muộn | Draft B không bị giật về A. |
| Retry | 503 rồi success | Một logical command ID, giới hạn attempts. |
| Retry | Lỗi 422 | Không retry payload y nguyên. |
| Retry | Timeout sau server commit | Status lookup/dedup backend. |
| Lifecycle | Destroy component-scoped queue | Test chứng minh pending writes có thể bị hủy. |
| Lifecycle | Destroy editor, root queue còn sống | Queue tiếp tục khi app còn sống theo policy. |
| Persistence | Reload với outbox pending | Command được resume/đối soát theo contract. |
| Security | Ghi task khác tenant | Backend từ chối, không chỉ frontend filter. |
| Backend | Gửi lại cùng command ID + payload | Không thực hiện side effect hai lần. |
| Backend | Cùng key khác payload | Conflict/validation rõ. |
| Backend | Version cũ | 409/412 hoặc response theo contract. |

### 26.1. Vì sao test output cuối thường không đủ?

Hai pipelines cùng trả `ACK B` cuối:

- `switchMap` hủy A, bỏ ACK A.
- `mergeMap` vẫn nhận cả A/B nhưng reducer bỏ A theo version guard.

UI cuối có thể giống nhau, nhưng resource usage và **khả năng theo dõi lệnh A** hoàn toàn khác. Phải assert **subscriptions/requests** và **outcomes theo command ID**.

### 26.2. Thế nào là test có ý nghĩa về bảo toàn command?

Một test phải kiểm tra:

1. **Hai commands thực sự được dispatch khi A chưa complete**, không phải sau khi A đã xong.
2. **B được nhận** và không bị rơi khỏi queue.
3. **Mỗi command có terminal outcome** hoặc trạng thái unknown cần reconciliation.
4. **ACK đến sai thứ tự** vẫn không làm state sai.
5. **Owner end/reload** xử lý pending commands theo đúng phạm vi cam kết.

### 26.3. Kế hoạch kiểm thử từ đơn vị đến tích hợp

**Unit/operator:** `TestScheduler` cho timeline, subscription và completion. **Effect:** `provideMockActions` với typed actions, kiểm tra result. **HTTP:** `HttpTestingController` kiểm tra request lifecycle, headers, server error được mock. **Reducer:** kiểm tra command status/version invariants. **Component/Signals:** kiểm tra pending/confirmed UI. **Backend/contract:** kiểm tra commit, idempotency, conflict, persistence và authorization.

Không ép tất cả assertions vào một E2E duy nhất; mỗi cấp test nên có trách nhiệm rõ và dễ chẩn đoán khi fail.

## 27. Triệu chứng và anti-pattern thường gặp

| Triệu chứng | Nguyên nhân điển hình | Cách sửa/kiểm thử |
| --- | --- | --- |
| Click Save A rồi B, chỉ thấy ACK B | `switchMap` hủy subscription A. | `concatMap` nếu phải giữ thứ tự; test A/B pending. |
| Server log có A nhưng client chỉ thấy B | A có thể commit sau unsubscribe. | Đối soát theo commandId; đừng suy rollback. |
| A hoàn tất, B chưa từng được gửi | `exhaustMap` drop B. | `concatMap`; test B xuất hiện sau A. |
| B được gửi trước ACK A dù cần serial | `mergeMap` chạy song song. | Queue theo domain key, test order HTTP. |
| Save B lỗi 412 sau A thành công | B mang expectedVersion cũ. | Resolve/rebase version, không chỉ đổi operator. |
| Lưu B vào task sai sau khi đổi tab | Payload lấy từ Signal/task ID mutable lúc subscribe. | Snapshot taskId/draft ở thời điểm dispatch. |
| Một click tạo hai PATCH | Effect subscribe hai lần hoặc hai Effects xử lý cùng action. | Chỉ một owner/consumer, kiểm tra request count. |
| 503 đầu làm Effect chết, B không chạy | `catchError` ở outer. | Catch trong inner, test A error rồi B ACK. |
| B chờ mãi sau A | A không complete hoặc retry vô hạn. | Deadline/terminal policy, observability backlog. |
| Queue các task độc lập chậm theo A | Global `concatMap` head-of-line blocking. | Per-task ordering + parallel giữa keys. |
| Per-task `groupBy` dùng lâu gây leak | Nhóm không có lifecycle trên root Actions. | Duration/cleanup/feature owner. |
| B được nhận nhưng version cuối là A | Parallel same-entity writes out of order. | Server version guard/serial queue. |
| ACK A làm UI báo “đã lưu” dù B còn pending | Một boolean saved toàn cục. | Per-command state, selector pending count. |
| Rollback A làm mất edit B | Optimistic rollback vô điều kiện. | Reconcile/rollback theo commandId/revision. |
| Save timeout rồi gửi lại tạo duplicate | Thiếu idempotency backend. | Giữ ID qua retries + backend dedup. |
| Retry tạo key mới trên mỗi attempt | ID generator trong `defer` hoặc request factory. | Tạo ID khi accept command, không khi retry. |
| Mutation cùng reference không cập nhật view | Signal state bị mutate tại chỗ. | Immutable updates và DOM test. |
| Test `exhaustMap` không bao giờ drop | Mock `of(ack)` complete đồng bộ. | Giữ inner A pending bằng Subject/HTTP. |
| Unit test pass nhưng request vẫn bị cancel khi đóng view | Queue component-scoped, `takeUntilDestroyed`. | Đúng owner; test fixture destroy. |
| Root queue vẫn mất commands sau reload | RxJS queue chỉ trong bộ nhớ. | Durable outbox/backend acceptance. |
| Test HTTP hiển thị duplicate despite ACK guard | Reducer guard không thay backend dedup. | Contract idempotency ở server. |
| Catch 422 rồi tự tiếp tục B phụ thuộc A | Queue policy không xét dependencies. | Explicit stop/reconcile policy. |
| Action đến sau logout vẫn ghi entity cũ | Scope/auth reset không rõ. | Auth-scoped command coordinator/server auth. |
| API response đúng nhưng UI pending mãi | Không ghép ACK theo commandId hoặc thiếu result action. | Per-command result mapping và tests. |

### 27.1. Anti-pattern 1 — Cancel mọi PATCH khi input mới

```ts
commands$.pipe(
  switchMap(command => api.save(command))
);
```

**Chỉ đúng khi được phép bỏ lệnh trước theo một protocol cụ thể**, không phải mặc định với must-preserve writes.

### 27.2. Anti-pattern 2 — “Sửa” bằng `exhaustMap` mà không hỏi nghiệp vụ

```ts
commands$.pipe(
  exhaustMap(command => api.save(command))
);
```

`exhaustMap` giữ A nhưng **bỏ B**. Không đáp ứng yêu cầu “bảo toàn mọi yêu cầu” nếu B là một command độc lập cần xử lý.

### 27.3. Anti-pattern 3 — Catch error ở ngoài queue

```ts
commands$.pipe(
  concatMap(command => api.save(command)),
  catchError(() => EMPTY)
);
```

Nếu A error, whole queue có thể complete và B pending không chạy. Đặt `catchError` **trong `api.save(...).pipe`** theo policy và trả result/failure cho command tương ứng.

### 27.4. Anti-pattern 4 — Save A/B cùng task nhưng dùng `mergeMap` bừa bãi

```ts
commands$.pipe(
  mergeMap(command => api.save(command))
);
```

Giữ A/B nhưng không bảo đảm ordering, revision và commit. Nếu domain cần tuần tự per-task, queue theo khóa hoặc dùng backend conditional writes.

### 27.5. Anti-pattern 5 — Chỉ đổi operator, không đổi test

Một test chỉ assert `expect(result).toEqual(lastSavedTask)` có thể pass dưới nhiều operators. Test mới phải assert **B chưa subscribe khi A active và thật sự được subscribe sau A**, cùng ACK/failure IDs.

### 27.6. Anti-pattern 6 — Tin rằng root Effect sống mãi

Root Effects runner chỉ sống **trong đời sống app/browser tương ứng**. Không bảo đảm commands pending sống qua crash/reload. Nếu hệ thống yêu cầu bảo toàn bền vững, cần outbox/remote acknowledgment và có test recovery.

## 28. Bài tập thực hành

Hãy tự trả lời và thử viết test trước khi mở phần đáp án ở mục 29. Các bài là tình huống **độc lập** trừ khi đề yêu cầu dùng cùng dữ kiện. Với marble test, một frame bằng một đơn vị thời gian ảo trong `TestScheduler.run`.

### Bài 1 — Xác định anti-pattern

Một nút “Tạo đơn” phát `createRequested(A)` rồi `createRequested(B)` khi A đang gửi. Effect dùng `switchMap`. Chỉ output B được quan sát. Nêu **hai tình trạng server khác nhau** có thể xảy ra với A và vì sao không được báo “A chắc chắn chưa tạo”.

### Bài 2 — So sánh bốn operator

Với A đến khi không có request active, B đến trong lúc A chưa complete, mô tả chính xác hành vi của `switchMap`, `concatMap`, `mergeMap` và `exhaustMap` đối với A/B.

### Bài 3 — Tính marble `switchMap`

Cho `commands$='-a-b-----|'`, `writeA$=cold('----x|')`, `writeB$=cold('----x|')`. Viết expected output và subscription marbles cho A/B khi dùng `switchMap`. ACK A có xuất hiện không?

### Bài 4 — Tính marble `concatMap`

Cùng nguồn bài 3, tính frame ACK A, frame ACK B, frame complete của output và subscription marbles A/B khi dùng `concatMap`.

### Bài 5 — `mergeMap` đảo thứ tự ACK

A action t1, B t3. Request A mất 6 frame đến next, request B mất 1 frame đến next. Hãy tính thứ tự ACK. Nếu hai requests sửa cùng entity, điều gì cần bảo vệ ngoài việc có đủ hai ACK?

### Bài 6 — `exhaustMap` bỏ command B

Người dùng bấm hai nút Save mang ý nghĩa khác nhau; B đến khi A pending. Một developer thay `switchMap` bằng `exhaustMap`. Đã giải quyết yêu cầu “mọi command phải được thử” chưa? Viết test B không được subscribe.

### Bài 7 — Phân biệt queue với drop bằng HTTP

Sau dispatch A/B, `http.expectNone(PATCH B)` đúng. Tại sao assertion này **không phân biệt được `concatMap` và `exhaustMap`**? Cần bước tiếp theo gì?

### Bài 8 — Fake API đồng bộ che lỗi

Một unit test sử dụng `of(ackA)` và `of(ackB)` cho mọi lệnh, rồi dispatch A/B trong một call stack. Vì sao test có thể pass với `switchMap` dù production mất ACK A?

### Bài 9 — NgRx Effect đúng tầng catchError

Save A lỗi 503, B đã queue. Nếu `catchError(() => EMPTY)` nằm **ngoài `concatMap`**, điều gì có thể xảy ra? Viết vị trí bắt lỗi và result actions mong đợi khi B tiếp tục.

### Bài 10 — Save B cùng task, version cũ

A/B cùng `taskId='t-1'` và đều dùng `expectedVersion=4`. A ACK version5. B được gửi sau A nhờ `concatMap`. Vì sao B vẫn có thể trả 409/412? Nêu hai policy xử lý conflict hợp lệ.

### Bài 11 — Per-entity queue

A/B sửa task t-1, C sửa task t-2. Muốn B chờ A nhưng C có thể chạy song song A. Chọn architecture RxJS/domain phù hợp. Cần test subscriptions nào?

### Bài 12 — Lifetime của `groupBy`

Một root Effect partition command theo `taskId` bằng `groupBy` mà không có lifetime/duration. Sau nhiều tháng và hàng nghìn task IDs, điều gì có thể xảy ra? Nêu hai phương án xử lý.

### Bài 13 — Autosave và coalescing

Người dùng gõ chữ A, AB, ABC trong 300ms. Product requirement chỉ cần lưu **draft cuối ABC**, không cần gửi từng phím. Có nên phát ba `saveRequested` rồi dùng `switchMap` hủy hai PATCH đầu không? Hãy thiết kế cách khác.

### Bài 14 — ACK A đến sau khi user đã sửa draft B

UI đang hiển thị draft B nhưng server trả ACK của command A. Nếu reducer gán `draft=ackA.task` vô điều kiện, người dùng thấy gì? Cách phân biệt confirmed state và draft state?

### Bài 15 — Retry mất ACK

POST command `cmd-9` đã được backend commit nhưng client timeout. Retry dùng `cmd-10` thay vì giữ `cmd-9`. Có nguy cơ gì? Backend cần hỗ trợ điều gì để retry an toàn?

### Bài 16 — Tính số attempts

`retry({count:2})` trên một HTTP Observable cold luôn lỗi. Có tối đa bao nhiêu HTTP attempts? Nếu commandId mới được tạo **trên mỗi attempt**, logical command count theo backend có thể là bao nhiêu?

### Bài 17 — Phân loại lỗi

So sánh các responses 422 validation, 412 version conflict và client timeout sau khi gửi POST. Với mỗi loại, nên trả UI message/retry/reconcile theo hướng nào? Loại nào không thể kết luận server chưa commit?

### Bài 18 — Kiểm thử reducer theo commandId

Hai commands A/B pending. ACK A đến trước. Reducer có được chuyển toàn UI thành `saved=true` không? Viết assertion giữ B pending và xử lý duplicate ACK A.

### Bài 19 — Cùng entity, ACK về không theo version

ACK B có `version=7`, ACK A tới sau mang `version=6`. Nếu entity cache cùng task, có được ghi version6 đè version7 không? Điều kiện cần để so version có ý nghĩa?

### Bài 20 — Queue component-scoped

`LocalSaveQueue` nằm trong `providers` của editor component. A đang gửi, B đang chờ. User đóng editor. `takeUntilDestroyed` làm gì với A/B? Nếu requirement là Save vẫn hoàn tất sau navigation, phải đổi owner thế nào?

### Bài 21 — Queue root-scoped nhưng browser reload

Người dùng đã enqueue B, app reload trước khi B được gửi. Root service có bảo toàn B qua reload không? Hãy vẽ các bước của một outbox architecture phù hợp.

### Bài 22 — Test HttpTestingController

Viết test A/B với `SaveEffects` + `concatMap`, trong đó A pending, B chờ. Nêu assertions về `patchA.cancelled`, `expectNone(PATCH B)` trước ACK, `expectOne(PATCH B)` sau ACK, và kết quả từng command.

### Bài 23 — Một Effect bị subscribe hai lần

Test vừa dùng `provideEffects(SaveEffects)` vừa subscribe `effects.save$` trực tiếp. Có thể xảy ra tình trạng nào với HTTP PATCH? Nên tổ chức unit Effect test và integration Store test ra sao?

### Bài 24 — Command theo tenant/scope

User chuyển từ tenant X sang tenant Y khi một Save X còn pending. Vì sao chỉ check `taskId` hoặc queue theo task ID chưa đủ? Hãy đề xuất scope, authorization và UI policy.

### Bài 25 — Bảo đảm “mọi yêu cầu” end-to-end

Hãy lập một ma trận **ít nhất 8 test cases** gồm RxJS operator, HTTP request lifecycle, reducer, retry, conflict, lifecycle, outbox và backend idempotency. Với mỗi test, ghi **assertion quan trọng** và điều test **không chứng minh**.

### Bài 26 — Chọn operator theo nghiệp vụ

Chọn một policy cho từng yêu cầu: (a) GET preview chỉ cần kết quả mới nhất; (b) hai approval commands đều bắt buộc thử theo thứ tự; (c) upload hai file độc lập có thể song song tối đa hai; (d) một nút “Gửi” chỉ nhận click đầu khi request active. Nêu một giới hạn của mỗi lựa chọn.

## 29. Đáp án và hướng dẫn tự đối chiếu

<details>
<summary>Mở hướng dẫn đáp án cho 26 bài tập</summary>

**Bài 1.** A có thể chưa tới backend và không được tạo; hoặc A đã tới backend, thậm chí đã commit, nhưng client unsubscribe nên không nhận ACK. Không được khẳng định “server không tạo A” chỉ vì không có `saveSucceeded(A)` trong Effect. Cần status lookup/dedup theo commandId để biết trạng thái thực.

**Bài 2.** `switchMap` unsubscribe A, subscribe B; `concatMap` giữ A và queue B; `mergeMap` giữ A/B chạy song song; `exhaustMap` giữ A và drop B. Với must-preserve, `switchMap` và `exhaustMap` có thể mất outcome/command; chọn serial hoặc parallel theo dependency.

**Bài 3.** A subscribe t1, cancel t3 vì B tới. B subscribe t3, ACK t7, complete t8; outer complete t9. Output `-------b-|`; A `-^-!`; B `---^----!`. Không có ACK A trong pipeline vì A bị unsubscribe trước next t5.

**Bài 4.** A ACK t5, complete t6; B chờ từ t3, chỉ subscribe t6, ACK t10, complete t11. Outer complete t9 nhưng output complete t11. Expected `-----a----b|`; A `-^----!`; B `------^----!`.

**Bài 5.** A subscribe t1, ACK t7; B subscribe t3, ACK t4. Result B trước A. Nếu cùng entity, reducer cần version/command guard, backend phải kiểm soát optimistic concurrency hoặc serialize thao tác; đừng lấy response đến sau làm version mới hơn.

**Bài 6.** Chưa. `exhaustMap` bỏ B hoàn toàn khi A active; test `expectSubscriptions(writeB$.subscriptions).toBe([])` chứng minh không có request B. Nếu cả hai cần xử lý, dùng `concatMap` hoặc `mergeMap` có policy theo entity.

**Bài 7.** Cả `concatMap` (B đang queue) và `exhaustMap` (B đã drop) đều không tạo HTTP B ngay. Sau A.flush/complete, với `concatMap` phải `expectOne(PATCH B)`, với `exhaustMap` vẫn `expectNone(PATCH B)`. Đây là assertion phân biệt queue và drop.

**Bài 8.** `of(ackA)` complete đồng bộ trước khi B được xử lý, nên `switchMap` chưa có inner A pending để hủy. Muốn tái hiện race, dùng cold Observable delayed, Subject giữ pending hoặc `HttpTestingController` không flush A trước khi dispatch B.

**Bài 9.** Outer catch có thể khiến toàn bộ queue complete, B pending bị mất. Đặt `catchError` **trong `api.save(command).pipe(...)`** nằm bên trong `concatMap`; map lỗi A thành `saveFailed(cmd-A)`, inner A complete, B bắt đầu và có `saveSucceeded(cmd-B)` hoặc failure riêng.

**Bài 10.** B vẫn mang version4 nhưng server đã lên version5, nên conditional write có thể trả 409/412. Hai policy: (1) dừng B và hiển thị conflict cho user review; (2) lưu intent B rồi tính lại payload/revision sau ACK A theo protocol đã thiết kế, kiểm tra dữ liệu nền và thay đổi từ writers khác. Không lặng lẽ bỏ `If-Match`.

**Bài 11.** Partition theo `taskId`, `concatMap` trong mỗi queue key, `mergeMap` giữa các keys (hoặc worker queue service per-task). Test A/B cùng t-1: B subscribe sau A complete; test A/C khác task: subscriptions overlap và cả hai có ACK. Nếu invariant liên entity, per-task concurrency có thể không an toàn.

**Bài 12.** `groupBy` trên root Actions dài hạn có thể giữ các group tới khi outer complete và tăng bộ nhớ. Có thể dùng duration/close group theo owner, hoặc kiến trúc worker queue keyed có cleanup khi idle/terminal; nếu yêu cầu durable, đưa queue vào backend/outbox. Đừng cleanup bằng cách làm mất accepted commands.

**Bài 13.** Không nên phát ba logical Save commands rồi hủy các PATCH bằng `switchMap` khi backend có thể đã commit. Debounce/gom **draft changes trước khi accept Save command**, chỉ tạo command cho ABC; nếu có command đang chạy, queue/reconcile phiên bản mới nhất sau ACK theo protocol.

**Bài 14.** UI có thể giật từ draft B về A dù user đang chỉnh B. Tách **current draft** khỏi **last confirmed snapshot/revision** và pending commands; ACK A chỉ cập nhật confirmed A/status A, không overwrite draft B. Test B vẫn visible sau ACK A.

**Bài 15.** Gửi lại bằng key mới có thể làm backend coi là **logical command thứ hai**, gây tạo hai đơn/thanh toán/side effect. Retry cùng `commandId=cmd-9` và immutable payload; backend phải dedup key + payload, trả lại result/status của command đã biết.

**Bài 16.** `retry({count:2})` có tối đa **3 HTTP attempts** (1 đầu + 2 retry). Nếu tạo ID mới mỗi attempt và backend coi mỗi ID là command khác nhau, có thể bị xử lý như **3 logical commands**. Đó là lý do commandId phải ổn định.

**Bài 17.** 422: sửa dữ liệu, không retry payload y nguyên. 412: xử lý conflict/version, không tự overwrite. Timeout sau POST: **unknown outcome**, tra status hoặc retry idempotent theo backend contract; không khẳng định server chưa commit. Các status đều cần policy domain cụ thể.

**Bài 18.** Không. ACK A chỉ đổi `statusByCommand['cmd-A']` thành `acknowledged`, B vẫn `pending`. Test nhận duplicate ACK A phải giữ state reference không đổi hoặc không phát second commit. UI “đã lưu tất cả” chỉ khi **không còn pending/unknown commands** theo contract.

**Bài 19.** Không được upsert version6 đè version7 nếu server bảo đảm version tăng đơn điệu cho cùng entity. Guard `incoming.version < current.version` thì bỏ kết quả cũ; đồng thời xử lý ACK cho command riêng. Không dùng so version nếu backend không định nghĩa version đúng nghĩa hoặc các versions thuộc scopes khác nhau.

**Bài 20.** Với queue component-scoped, destroy editor unsubscribe PATCH A và làm B pending không được gửi trong queue đã hủy. Nếu Save phải tiếp tục sau navigation, đặt queue ở owner root/feature dài hạn hơn, test destroy editor không cancel request; nếu cần sống qua reload, thêm outbox.

**Bài 21.** Root service là bộ nhớ của app đang chạy, **không** sống qua reload. Outbox: (1) tạo ID+snapshot, (2) persist command bền vững theo phạm vi bảo mật, (3) coordinator gửi/retry cùng ID, (4) backend dedup/ACK/status, (5) mark/remove outbox sau confirmed outcome, (6) recover pending và reconcile sau reload.

**Bài 22.** Sau A dispatch, bắt `PATCH A` pending; sau B dispatch, `patchA.cancelled===false`, `expectNone(PATCH B)`; sau `patchA.flush(ackA)`, `expectOne(PATCH B)`; sau `patchB.flush(ackB)`, kiểm tra hai `saveSucceeded` đúng IDs và headers/payload, `http.verify()`. Không dùng `switchMap` cho flow đó.

**Bài 23.** Có thể **hai consumers** khiến một action tạo hai PATCH và duplicate side effects trong test. Unit Effect: `provideMockActions` + một `expectObservable`/subscription vào Effect, không dùng runner. Integration Store: dùng `provideEffects` cho runner, dispatch vào Store và assert reducer/selectors, không subscribe Effect lần thứ hai.

**Bài 24.** Task IDs có thể trùng giữa tenants, và một client-side queue theo task ID không thay authorization. Command nên có auth/tenant scope theo contract, backend xác thực quyền và chống cross-tenant access, UI quyết định chặn chuyển tenant, đợi Save, hoặc đưa command vào auth-scoped durable coordinator. Test logout/tenant-switch khi A pending.

**Bài 25.** Một ví dụ 10 tests: (1) `switchMap` A/B overlap → A canceled [không chứng minh backend rollback]; (2) `concatMap` A/B → B chỉ subscribe sau A [không chứng minh durable]; (3) HTTP PATCH queue → body/headers/count đúng [không có server thật]; (4) A lỗi, B vẫn được thử [không bảo đảm B commit]; (5) reducer ACK A giữ B pending [không kiểm tra network]; (6) ACK B trước A cùng entity giữ version mới [cần backend monotonic version]; (7) retry giữ command ID [chưa chứng minh dedup]; (8) backend cùng ID+payload dedup [không chứng minh UI render]; (9) root queue rời editor không bị hủy [không sống qua reload]; (10) outbox reload và replay pending [không chứng minh conflict resolution]; (11) 412/conflict được báo [không tự rebase]; (12) auth sai tenant bị từ chối [không đo ordering RxJS].

**Bài 26.** (a) `switchMap` cho GET preview: request cũ bị hủy khi query mới đến, nhưng không dùng cho writes. (b) `concatMap` cho approval commands: giữ thứ tự, nhưng queue có thể bị treo/backlog và cần durability nếu app tắt. (c) `mergeMap(project,2)` cho uploads độc lập: tối đa hai inner active, ACK order không cố định và uploads có thể phải có owner dài hạn. (d) `exhaustMap` cho click trùng được phép bỏ: B không được queue; phải chắc B không là ý định nghiệp vụ khác.

</details>

## 30. Checklist review khi thấy `switchMap` quanh thao tác ghi

1. **Hợp đồng nghiệp vụ:** Mỗi event là command bắt buộc hay chỉ là draft snapshot có thể coalesce?
2. **Bảo toàn:** Có được phép **bỏ A** khi B tới? Có được phép **bỏ B** khi A đang bận?
3. **Đúng operator:** `switchMap` có được dùng cho operation mà server có thể commit side effect không? Nếu có, contract nào khiến nó an toàn?
4. **Queue:** Với `concatMap`, A có thể hoàn tất/error đúng cách không? B có được tạo sau A không?
5. **Parallel:** Với `mergeMap`, các commands có thật sự độc lập? Có concurrency limit N không?
6. **Scope:** Queue toàn app, theo entity, theo tenant hay theo component? Có head-of-line blocking hoặc cross-tenant leakage không?
7. **Action identity:** Có `commandId` ổn định cho logical operation, `taskId` và immutable snapshot/intent?
8. **Retry:** Có giữ ID/payload qua attempts và giới hạn count/backoff; 422/412 có bị retry mù không?
9. **Backend:** Có idempotency/dedup/authorization/version, ACK và status lookup khi mất response không?
10. **API validation:** Response được parse/đối chiếu commandId/entityId/version trước khi ghi state không?
11. **Error isolation:** `catchError` trong inner, một failure không tự làm chết whole queue?
12. **Failure dependencies:** Nếu A lỗi, B phụ thuộc A có được dừng/reconcile đúng policy không?
13. **Latest draft:** Autosave có coalesce **trước khi** phát must-preserve commands?
14. **ACK tracking:** Reducer lưu trạng thái theo command ID, không chỉ một boolean `saved`?
15. **Optimistic UI:** ACK A tới sau draft B có làm UI bị overwrite hoặc rollback B không?
16. **Version:** ACK cũ có ghi đè version mới hơn? Backend version có monotonic semantics không?
17. **Test overlap:** Test có giữ HTTP A pending trước khi dispatch B, không dùng `of(ack)` hoàn tất đồng bộ?
18. **Test subscriptions:** Có `expectSubscriptions` phân biệt cancel, queue, parallel, drop?
19. **HTTP tests:** Có `HttpTestingController.expectNone` trước ACK A và `expectOne` sau ACK A?
20. **Request cancellation:** Có phân biệt `TestRequest.cancelled` phía client với server commit không?
21. **NgRx runner:** Unit test Effect có tránh hai consumers làm duplicate PATCH không?
22. **Lifecycle:** Component destroy/logout/route leave có làm mất commands cần bảo toàn không? Queue có đúng owner?
23. **Durability:** Requirement “sau reload vẫn còn” có outbox/server acceptance và recovery test không?
24. **Telemetry:** Có theo dõi commandId, retry count, pending age, unknown outcomes, conflict và duplicate detection mà không ghi dữ liệu nhạy cảm?
25. **Trạng thái người dùng:** UI có phân biệt “đang lưu”, “đã xác nhận” và “chưa xác định kết quả” không?
26. **Bằng chứng end-to-end:** Operator/HTTP/reducer tests có được bổ sung backend contract tests cho commit/dedup không?

## 31. Tổng kết

**Dùng `switchMap` cho thao tác ghi cần bảo toàn mọi yêu cầu** là một anti-pattern vì action mới sẽ **unsubscribe inner Observable cũ** khi request trước vẫn đang active. Điều đó có thể khiến client **không nhận ACK của command A**, nhưng không thể kết luận backend đã rollback hoặc chưa thực hiện A. Với các thao tác ghi quan trọng, “request bị cancel” và “command không được thực hiện” là hai mệnh đề hoàn toàn khác nhau.

Khi **mọi command phải được thử và cần giữ thứ tự trong pipeline**, dùng `concatMap` cùng **terminal outcome riêng, command ID, failure policy và queue owner phù hợp**. Khi các commands **thật sự độc lập**, `mergeMap` có giới hạn concurrency có thể phù hợp; `exhaustMap` chỉ đúng nếu được phép **bỏ input lúc busy**; `switchMap` vẫn rất hữu ích cho **read/preview/latest-only**, không phải mặc định cho writes. Autosave “chỉ cần snapshot cuối” nên **coalesce thay đổi nháp trước khi tạo logical command**, không dựa vào việc hủy PATCH đã có thể đến server.

Để bảo vệ thiết kế, test **`TestScheduler.run`/`expectSubscriptions`** nhằm chứng minh cancel/queue/parallel/drop; test **NgRx Effects với `provideMockActions`** và **`HttpTestingController`** để xác nhận số requests, headers và ACK; test **reducer/Signals** theo `commandId` và versions; và test backend cho **idempotency, authorization, conflict, persistence và status lookup**. Chỉ khi phân biệt rõ **subscription của client, ACK quan sát được và kết quả command tại server**, hệ thống Angular Reactive Programming mới tránh được tình trạng mất yêu cầu, lưu trùng hoặc báo “đã lưu” khi chưa đủ bằng chứng.
