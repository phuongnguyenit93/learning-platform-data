# Đọc state kèm action bằng operator phù hợp và tránh dữ liệu stale

Trong một ứng dụng Angular, người dùng đang sửa bản nháp giỏ hàng **D-7**. Họ nhấn **Xem báo giá** khi số lượng là 2. Request A bắt đầu. Trước khi A trả về, người dùng đổi số lượng thành 3 rồi nhấn Xem báo giá lần nữa để tạo request B. Nếu response A đến muộn, màn hình không được hiển thị giá của 2 sản phẩm dưới bản nháp đang có 3 sản phẩm. Tình huống còn nghiêm trọng hơn nếu người dùng **đăng xuất**, một tài khoản khác đăng nhập, và response thuộc tài khoản trước bất ngờ xuất hiện trong Store mới.

Để xử lý chính xác, một **NgRx Effect** thường phải đọc **action đang xử lý** cùng với **state Store hiện hành**: bản nháp nào, phiên bản sửa nào, phiên đăng nhập nào, request ID nào. NgRx/RxJS có hai công cụ thường bị nhầm:

- `withLatestFrom` của RxJS: subscribe nguồn bổ sung **ngay khi pipeline Effect được subscribe**, rồi dùng giá trị mới nhất khi action phát.
- `concatLatestFrom` của NgRx: tạo và subscribe nguồn bổ sung **khi có action**, có thể tạo selector phụ thuộc payload của action; đặc biệt phù hợp khi kết hợp **Actions** với **Store.select(...)** phát đồng bộ.

Cả hai đều chỉ kết hợp **các emission**, **không làm dữ liệu bên ngoài luôn tươi**, **không biến API bất đồng bộ thành snapshot đồng bộ**, và **không tự chặn response HTTP đến muộn**. Cần phân định ba lớp: **lấy snapshot state lúc xử lý action**, **hủy công việc bất đồng bộ không còn liên quan**, và **kiểm tra kết quả trước khi ghi state**.

Bài thuộc chương **NgRx Effects** của module **ANGULAR_REACTIVE_PROGRAMMING**, với phạm vi tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm bài này là **đọc state kèm action bằng operator phù hợp và tránh dữ liệu stale**, từ semantics của operator tới kiến trúc Effects/Reducers, auth boundary và kiểm thử.

> **Giả định kỹ thuật:** ví dụ dùng Angular standalone, NgRx Store/Effects và RxJS phiên bản hiện đại. `concatLatestFrom` được import từ `@ngrx/operators` như các dự án NgRx mới; codebase cũ có thể import/re-export từ `@ngrx/effects` tùy phiên bản, nên đối chiếu các package thực cài. Các mã bản nháp, SKU, giá VND và thời gian trong bài đều là **dữ kiện mô phỏng phục vụ học tập**, không đại diện một dịch vụ thật.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Diễn giải thứ tự **action → reducer → Store state mới → Effect quan sát action** trong NgRx.
2. Chọn `concatLatestFrom` khi cần đọc state Store phụ thuộc vào action, biết vì sao selector factory được tạo **lazily**.
3. Giải thích `withLatestFrom` vẫn có thể đúng với selector đồng bộ, nhưng subscription của nguồn phụ là **eager** và có hệ quả với nguồn lạnh/đắt tiền.
4. Hiểu rằng cả hai operator đều yêu cầu nguồn bổ sung **đã phát** để tạo tuple; `concatLatestFrom` **không đợi HTTP** trả dữ liệu.
5. Phân biệt **snapshot khi action tới**, **state hiện hành khi HTTP trả**, và **dữ liệu đã được cache**.
6. Chọn vị trí đặt operator trước/sau `switchMap`/`concatMap` theo thời điểm cần đọc state.
7. Dùng `requestId`, `draftRevision`, `scopeKey` và `sessionGeneration` để chặn stale response.
8. Thiết kế Effect dùng `switchMap` để cancel request xem trước mới nhất, đồng thời hủy khi bản nháp hoặc phiên đăng nhập đổi.
9. Viết reducer thuần, guard kết quả không khớp và tách outcome API khỏi intent từ UI.
10. Phân biệt `switchMap` với `concatMap`/`mergeMap`/`exhaustMap` khi xử lý mutation bắt buộc hoàn thành.
11. Tách selector thuần, Effect có IO, reducer cập nhật state và Signal/AsyncPipe render trong Angular.
12. Kiểm thử việc đọc state đúng thời điểm, subscription eager/lazy, lỗi HTTP, cancellation, replay và chuyển session.

## 2. Ba nghĩa khác nhau của “state cũ”

Khi nói một Effect “đọc stale state”, cần hỏi **cái gì cũ**:

| Loại stale | Mô tả | Ví dụ | Biện pháp |
| --- | --- | --- | --- |
| **State đọc sai thời điểm** | Đọc trước khi reducer xử lý, hoặc sau một khoảng delay không phù hợp | Action sửa quantity xong nhưng lấy quantity cũ từ một biến component | Dựa vào Store selector ở điểm đã xác định; hiểu vị trí operator |
| **Snapshot đã hết giá trị** | Lúc bắt đầu request là đúng, nhưng người dùng đã đổi dữ kiện trong lúc HTTP chạy | GET quote A cho quantity=2, hiện tại quantity=3 | Cancel qua `switchMap` khi nguồn thay đổi; guard revision/request ở reducer |
| **Dữ liệu từ nguồn ngoài stale** | Response/cache đã lỗi thời so với backend | Giá/tồn kho đổi trên server dù quantity không đổi | TTL/revalidation/invalidation và backend kiểm tra lại |
| **Sai scope** | State hoặc response của user/tenant trước bị dùng trong session mới | Quote user A hiện dưới tài khoản B | Clear private Store/cache, hủy request, key theo scope/generation, guard outcome |

**Một tuple `[action, latestStoreState]` không bảo đảm response HTTP sau đó vẫn hợp lệ.** “Latest” chỉ mô tả trạng thái ở **thời điểm kết hợp**. Nó không tạo một subscription tự cập nhật snapshot đã được capture và không thực hiện revalidation server.

### 2.1. Vẽ ba mốc thời gian

```text
t0  dispatch PreviewRequested(A), draft revision=7, quantity=2
t1  reducer chuyển quoteStatus=loading, activeRequestId=A
t2  Effect đọc latest Store → snapshot (revision=7, qty=2)
t3  HTTP A bắt đầu
t4  DraftReplaced(revision=8, qty=3)
t5  Effect hủy A và reducer xóa active request/quote
t6  PreviewRequested(B) → snapshot (revision=8, qty=3)
t7  HTTP B trả báo giá 385.000 VND
t8  Reducer nhận success(B) vì ID/revision/scope khớp
t9  Server A có thể vẫn hoàn tất; client KHÔNG nhận A vào UI
```

Nếu t5 không hủy request, guard ở reducer vẫn phải từ chối `success(A,revision=7)`. Nếu A nằm trong cache không có revision/scope, chính cache cũng cần quy tắc invalidation độc lập.

## 3. NgRx Effect quan sát action sau reducer

Trong luồng dispatch NgRx Store thông thường:

```mermaid
sequenceDiagram
    participant UI as Component
    participant S as Store/Reducer
    participant E as NgRx Effect
    participant A as API
    UI->>S: dispatch Preview Requested(A)
    S->>S: reducer cập nhật activeRequestId=A
    S-->>UI: selector/Signal thấy loading(A)
    S->>E: Actions phát Preview Requested(A)
    E->>S: selector đọc state hiện hành
    S-->>E: draft + loading(A) + session
    E->>A: GET preview cho snapshot
    A-->>E: quote/error
    E->>S: Success/Failed(A, revision, scope)
    S->>S: reducer kiểm tra ID/revision/scope
    S-->>UI: selector/Signal thấy success/error hoặc bỏ outcome
```

NgRx `Actions` stream mà Effect inject phản ánh những action đã được Store xử lý qua reducer. Vì vậy, nếu reducer của `Preview Requested` vừa ghi `activeRequestId=A`, selector được Effect đọc ngay trong nhánh action thường nhìn thấy **A**, không phải ID trước đó.

**Không suy rộng thành một bảo đảm cho mọi observable tùy ý.** Một stream action tự tạo trước Store, một form `valueChanges`, WebSocket, hoặc một `Subject` tự phát không có cùng thứ tự dispatch/reducer. Ngoài ra, nếu Effect **delay action** trước khi đọc selector, state có thể đã đổi trong khoảng delay. Vị trí `concatLatestFrom` trong pipeline quyết định thời điểm snapshot được lấy.

### 3.1. Reducer không được đọc state bằng HTTP

```ts
// PHẢN VÍ DỤ: không đưa IO vào reducer.
on(QuotePageActions.previewRequested, state => {
  this.api.preview(state.draft!).subscribe(...);
  return state;
});
```

Reducer phải là hàm thuần của `previousState` và `action`. Effect tổ chức IO; selector đọc Store; outcome action báo kết quả; reducer kiểm tra và ghi state mới.

### 3.2. Action cần đủ thông tin cho correlation

```text
[Quote Page] Preview Requested { draftId: "D-7", requestId: "A" }
[Quote API] Preview Succeeded  {
  draftId: "D-7",
  requestId: "A",
  draftRevision: 7,
  scopeKey: "A/T1",
  sessionGeneration: 3,
  preview: { quoteId: "Q-101", totalVnd: 265000 }
}
```

Ở request, các dữ kiện `quantity` và `zone` đã nằm trong Store draft. Effect đọc snapshot và tạo HTTP params. Kết quả phải mang **thông tin tương quan lúc request được bắt đầu**, không đọc lại revision/scope mới rồi gắn lên response cũ.

## 4. `withLatestFrom`: eager subscription và latest value

`withLatestFrom(other$)` subscribe `other$` khi pipeline subscribe. Mỗi lần **nguồn chính** phát, nếu nguồn phụ đã có ít nhất một emission, nó tạo tuple `[mainValue, latestOtherValue]`.

```ts
import { Subject, withLatestFrom } from 'rxjs';

const action$ = new Subject<{ type: string }>();
const quantity$ = new Subject<number>();
const seen: Array<[string, number]> = [];

const sub = action$.pipe(
  withLatestFrom(quantity$)
).subscribe(([action, quantity]) => {
  seen.push([action.type, quantity]);
});

action$.next({ type: 'PREVIEW_A' });
// Chưa có quantity từ quantity$ → không emit.

quantity$.next(2);
action$.next({ type: 'PREVIEW_B' });
// seen = [['PREVIEW_B', 2]]

quantity$.next(3);
action$.next({ type: 'PREVIEW_C' });
// seen = [['PREVIEW_B', 2], ['PREVIEW_C', 3]]

sub.unsubscribe();
```

**Quan trọng:** `withLatestFrom` chỉ phát khi **main source** là `action$` phát. `quantity$.next(3)` tự nó không khiến downstream thực hiện request, dù nó cập nhật latest value.

### 4.1. Với `store.select(...)`, `withLatestFrom` có sai không?

Không tự động sai. `Store.select(selector)` thường phát state hiện hành **đồng bộ khi subscribe**, nên:

```ts
// HỢP LỆ khi selector cố định, đồng bộ và subscription eager được chấp nhận.
this.actions$.pipe(
  ofType(QuotePageActions.previewRequested),
  withLatestFrom(this.store.select(sessionFeature.selectSessionState)),
  // ... xử lý tuple [action, session]
);
```

Selector luôn được subscribe ngay từ lúc Effect kích hoạt, kể cả lúc chưa có `Preview Requested`. Với một selector nhỏ trong Store, chi phí thường không đáng kể và latest value vẫn đúng ở mỗi action. Tuy nhiên:

- Subscription phụ sống lâu theo Effect và có thể có chi phí không cần thiết.
- Không thuận tiện khi selector **phụ thuộc ID trong action**.
- Nếu `other$` là cold HTTP/nguồn có side effect, nó có thể được khởi động quá sớm.
- Nếu nguồn phụ chưa emit, action đầu có thể bị bỏ qua.

**Vấn đề của eager ≠ luôn là stale.** Stale của response đến muộn là vấn đề concurrency sau khi HTTP bắt đầu.

### 4.2. Sai mẫu: tưởng selector phụ thuộc action được dựng từ ngoài

```ts
// SAI về mục đích: action chưa tồn tại ở lúc xây pipeline.
withLatestFrom(
  this.store.select(selectDraftById(action.draftId))
);
```

`action` ở đây không có binding trong scope. Có thể dùng `switchMap(action => store.select(...).pipe(take(1)))`, nhưng NgRx có `concatLatestFrom` dành riêng cho trường hợp snapshot selector phụ thuộc action.

## 5. `concatLatestFrom`: lazy factory dành cho action + Store

`concatLatestFrom` nhận **factory**: hàm có thể xem action vừa phát rồi tạo một hoặc nhiều Observable phụ. Factory được gọi khi action tới; với `Store.select(...)`, selector emit đồng bộ, và action được ghép với snapshot đó.

```ts
import { concatLatestFrom } from '@ngrx/operators';
import { Actions, ofType } from '@ngrx/effects';
import { Store } from '@ngrx/store';

// Trong NgRx Effect đã inject actions$ và store:
this.actions$.pipe(
  ofType(QuotePageActions.previewRequested),
  concatLatestFrom(action =>
    this.store.select(selectDraftById(action.draftId))
  ),
  // Tuple: [previewRequestedAction, draftForThatId]
);
```

**Điểm khác biệt** nằm ở **thời điểm subscribe nguồn bổ sung** và khả năng sử dụng **payload của action**. Tên `concatLatestFrom` **không có nghĩa nó thực hiện tuần tự các HTTP requests như `concatMap`**.

### 5.1. Factory theo payload

```ts
import { createSelector } from '@ngrx/store';

const selectDraftById = (draftId: string) =>
  createSelector(
    quotePreviewFeature.selectDraft,
    draft => draft?.draftId === draftId ? draft : null
  );
```

Khi action mang `draftId='D-7'`, factory tạo selector đọc D-7; khi action D-8 đến, nó tạo selector tương ứng D-8. Đây là quan hệ rõ ràng **action ID → selector dữ liệu thuộc ID đó**.

Với feature chỉ giữ một draft, có thể tránh tạo factory cho mỗi action bằng cách dùng `quotePreviewFeature.selectDraft` rồi kiểm tra `draft.draftId===action.draftId` trong Effect. Với hàng nghìn entity, selector factory cần lifecycle/memoization policy rõ ràng; không tự tạo một Map lưu mãi mọi selector từng dùng.

### 5.2. Kết hợp nhiều selector đồng bộ

```ts
this.actions$.pipe(
  ofType(QuotePageActions.previewRequested),
  concatLatestFrom(() => [
    this.store.select(quotePreviewFeature.selectQuotePreviewState),
    this.store.select(sessionFeature.selectSessionState)
  ]),
  // [action, quoteFeatureState, sessionState]
);
```

Factory có thể trả một mảng selectors. Tuple giữ hành động gốc ở vị trí đầu, các snapshot Store ở các vị trí sau. Hãy đặt biến có tên rõ để không nhầm `scopeKey` với `requestId` hoặc `draftRevision`.

### 5.3. `concatLatestFrom` không phải một API có khả năng chờ

**Điều kiện ẩn cần nhớ:** selector do factory trả phải cung cấp **giá trị khi action cần ghép**. `Store.select` thường là nguồn đồng bộ, nên phù hợp. Nếu factory trả một HTTP Observable chưa emit khi subscribe, `concatLatestFrom` có thể **không phát tuple cho action ấy**.

```ts
// PHẢN VÍ DỤ: cold HTTP không emit đồng bộ.
this.actions$.pipe(
  ofType(QuotePageActions.previewRequested),
  concatLatestFrom(action =>
    this.http.get('/api/drafts/' + action.draftId)
  ),
  // Khi action tới, HTTP mới bắt đầu;
  // tại khoảnh khắc ghép, chưa có "latest" → action có thể mất.
);
```

**Cách đúng khi thật sự cần đợi I/O** là dùng một higher-order operator:

```ts
this.actions$.pipe(
  ofType(QuotePageActions.previewRequested),
  switchMap(action =>
    this.http.get<DraftDto>(
      '/api/drafts/' + encodeURIComponent(action.draftId)
    ).pipe(
      map(draft => ({
        action,
        draft
      }))
    )
  )
);
```

Ở ví dụ này, request GET chỉ thuộc **lần yêu cầu mới nhất**; trong production thêm `catchError` bên trong và outcome action. Nếu phải xử lý đủ mọi command, thay `switchMap` bằng operator tương ứng. Không dùng `concatLatestFrom` thay cho việc **await asynchronous source**.

## 6. Bảng quyết định operator: khác nhau ở đâu?

| Câu hỏi | `withLatestFrom` | `concatLatestFrom` | `switchMap`/`concatMap` |
| --- | --- | --- | --- |
| Subscribe nguồn phụ khi nào? | Khi pipeline được subscribe | Khi action phát và factory được gọi | Khi main action được flatten theo chính sách |
| Có nhận action làm tham số để tạo nguồn phụ? | Không trực tiếp | Có | Có |
| Có đợi cold HTTP nguồn phụ trả về? | Chỉ ghép nếu HTTP đã có latest trước action; không “đợi” | **Không**: cold HTTP vừa subscribe thường chưa có latest | **Có**: có thể chờ inner phát/complete theo operator |
| Đọc Store selector đồng bộ? | Được | **Rất phù hợp** | Được, nhưng thường nhiều code hơn |
| Hủy HTTP chính khi action mới tới? | Không tự động | Không tự động | `switchMap` hủy inner cũ; `concatMap` xếp hàng |
| Phù hợp khi selector theo action ID? | Khó, cần biến đổi stream | **Có** | Có |
| Giữ được các write commands bắt buộc xử lý đủ? | Không quyết định | Không quyết định | Cần chọn `concatMap`/`mergeMap` theo contract |
| Tự bảo vệ response cũ khác session? | Không | Không | Không hoàn toàn; reducer vẫn guard |

**Quy tắc chọn nhanh:** để lấy snapshot của **NgRx Store** theo một action, ưu tiên `concatLatestFrom`. Khi cần **chờ API**, dùng `switchMap`/`concatMap`/`mergeMap`/`exhaustMap` theo nghiệp vụ. Có thể dùng `withLatestFrom` nếu nguồn phụ là hot/replaying stream và việc subscribe ngay từ đầu là chủ ý.

### 6.1. Không chọn theo tên operator

`concatLatestFrom` chứa chữ “concat” nhưng không phải queue command. `withLatestFrom` chứa chữ “latest” nhưng không bảo đảm server đang có dữ liệu mới. `switchMap` chứa chữ “switch” nhưng client unsubscribe không có nghĩa server đã rollback mutation. Hãy viết timeline đầu vào, output, teardown và guard trước khi chọn.

## 7. Thời điểm lấy snapshot phụ thuộc vị trí operator

Ngay cả khi operator đúng, đặt nó **sau một bước async/delay** có thể khiến dữ liệu đọc đã khác lúc action vừa dispatch.

```ts
// A: Snapshot ngay lúc action được xử lý.
this.actions$.pipe(
  ofType(QuotePageActions.previewRequested),
  concatLatestFrom(() =>
    this.store.select(quotePreviewFeature.selectDraft)
  ),
  // [action, draftSnapshotAtThisPoint]
  switchMap(([action, draft]) => {
    // API dùng draft snapshot đã capture.
    return doPreview(action, draft);
  })
);
```

```ts
// B: Một thao tác được xếp hàng trước lúc đọc state.
this.actions$.pipe(
  ofType(QuotePageActions.previewRequested),
  concatMap(action =>
    waitForGateToOpen$().pipe(
      take(1),
      concatLatestFrom(() =>
        this.store.select(quotePreviewFeature.selectDraft)
      ),
      map(([, draft]) => ({ action, draft }))
    )
  )
);
```

Ở B, `concatLatestFrom` chạy **khi gate phát**, có thể vài giây sau action. Nó đọc draft **lúc gate mở**, không phải lúc người dùng nhấn Preview. Nếu nghiệp vụ cần snapshot đúng ở thời điểm intent, **đọc trước khi queue/delay** rồi giữ snapshot bất biến kèm action.

Ngược lại, nếu yêu cầu là “khi thực sự thực thi lệnh thì lấy state mới nhất” (ví dụ một coordinator muốn dùng quyền hiện hành ngay trước side effect), đọc sau gate có thể đúng. Không có một quy tắc thời điểm cho mọi use case.

### 7.1. `take(1)` không biến một stream rỗng thành đồng bộ

Đoạn B giả định `waitForGateToOpen$()` sẽ phát. `take(1)` chỉ kết thúc sau giá trị đầu tiên, không tự tạo giá trị, timeout hay retry. Nếu gate không emit, `concatMap` có thể kẹt và các action sau sẽ chờ mãi. Thiết kế timeout/fallback theo contract, không chọn `concatMap` chỉ vì muốn “đảm bảo chắc”.

### 7.2. Snapshot lúc request và guard lúc response là hai việc

```text
snapshotAtStart = {revision:7, qty:2, scope:A}
               ↓ gọi API
currentAtResponse = {revision:8, qty:3, scope:A}
               ↓
Reducer phải reject outcome(revision:7),
dù snapshotAtStart vốn đúng ở thời điểm request.
```

Nếu chỉ đọc latest state lúc **kết quả** trả mà không mang `revision` ban đầu trong action, Effect có thể vô tình gắn revision mới lên response cũ, làm reducer tưởng outcome hợp lệ. Luôn phân biệt dữ liệu **được capture trước HTTP** và **state đang tồn tại khi nhận outcome**.

## 8. Mô hình nghiệp vụ xuyên suốt: báo giá theo bản nháp

Giả định ứng dụng có **một bản nháp đang mở** trong một feature Store và một session hiện hành. Backend cho GET **xem trước báo giá**, không ghi đơn hàng. Request GET có ba tham số `sku`, `quantity`, `zone`; backend đọc giá và phí hiện hành rồi trả `quoteId` và `totalVnd`.

Các dữ kiện học tập:

| Trường | Giá trị ban đầu | Ý nghĩa |
| --- | --- | --- |
| `draftId` | `D-7` | Bản nháp đang xem |
| `sku` | `BOOK-1` | Mã sản phẩm |
| `quantity` | `2` | Số lượng chọn |
| `zone` | `north` | Khu vực giao |
| `revision` | `7` | Phiên bản **local draft**; tăng khi sửa |
| `scopeKey` | `ACCOUNT-A/TENANT-1` | Phạm vi đã xác thực; **không phải token** |
| `sessionGeneration` | `3` | Tăng khi đổi phiên/login/logout |
| `requestId` | `A`, `B`, ... | Mỗi lần preview có ID riêng |

Bảng giá **chỉ phục vụ đối chiếu bài tập**: BOOK-1 có giá 120.000 VND/sản phẩm, phí giao `north=25.000` và `south=20.000`. Backend trong demo tính:

```text
totalVnd = quantity × 120000 + shippingByZone
quantity=2, zone=north -> 265000 VND
quantity=3, zone=north -> 385000 VND
quantity=3, zone=south -> 380000 VND
```

**Không tính số tiền chính thức ở reducer.** Đây là một preview; giá/tồn kho/thuế/ưu đãi thật do backend quyết định. Frontend lưu `totalVnd` từ API outcome để hiển thị, và chỉ coi là còn phù hợp nếu draft revision, request ID và session scope khớp.

### 8.1. Đồ thị nguồn và owner

```mermaid
flowchart LR
  UI["User: chọn qty, zone"] --> ACT["Draft Replaced"]
  ACT --> DRAFT["Store: draft/revision"]
  USER["User: click preview"] --> REQ["Preview Requested(id)"]
  REQ --> RED["Reducer: loading + activeRequestId"]
  REQ --> EFF["Effect: concatLatestFrom draft+session"]
  DRAFT --> EFF
  SESS["Store: session/scope/generation"] --> EFF
  EFF --> GET["GET /api/quotes/preview"]
  GET --> OUT["Succeeded/Failed + snapshot metadata"]
  OUT --> RED
  RED --> STATE["Store: quote/status"]
  STATE --> SEL["Selector VM"]
  SEL --> VIEW["Store.selectSignal / template"]
```

## 9. Type và actions: dữ kiện tối thiểu nhưng đủ

### 9.1. Models

```ts
// quote.models.ts
export type DeliveryZone = 'north' | 'south';

export interface QuoteDraft {
  readonly draftId: string;
  readonly sku: string;
  readonly quantity: number;
  readonly zone: DeliveryZone;
  readonly revision: number;
}

export interface QuotePreview {
  readonly quoteId: string;
  readonly totalVnd: number;
}

export type QuoteStatus = 'idle' | 'loading' | 'success' | 'error';
export type QuoteErrorCode =
  | 'network'
  | 'forbidden'
  | 'invalid_response';

export interface QuoteFeatureState {
  readonly scopeKey: string | null;
  readonly sessionGeneration: number;
  readonly draft: QuoteDraft | null;
  readonly status: QuoteStatus;
  readonly activeRequestId: string | null;
  readonly preview: QuotePreview | null;
  readonly errorCode: QuoteErrorCode | null;
}

export interface SessionState {
  readonly scopeKey: string | null;
  readonly generation: number;
}

export const initialQuoteState: QuoteFeatureState = {
  scopeKey: null,
  sessionGeneration: 0,
  draft: null,
  status: 'idle',
  activeRequestId: null,
  preview: null,
  errorCode: null
};

export const initialSessionState: SessionState = {
  scopeKey: null,
  generation: 0
};
```

State giữ những facts cần để reducer quyết định. Không lưu hai bản sao `isLoading` và `status`, không lưu `totalFromClient` cạnh response quote. Không lưu `Subscription`/`Observable` hoặc HttpResponse object trong Store.

### 9.2. Action creators

```ts
// quote.actions.ts
import {
  createActionGroup,
  props
} from '@ngrx/store';
import {
  QuoteDraft,
  QuoteErrorCode,
  QuotePreview
} from './quote.models';

export const SessionActions = createActionGroup({
  source: 'Session',
  events: {
    'Changed': props<{
      scopeKey: string | null;
      generation: number;
    }>()
  }
});

export const DraftActions = createActionGroup({
  source: 'Quote Draft',
  events: {
    'Replaced': props<{
      scopeKey: string;
      draft: QuoteDraft;
    }>()
  }
});

export const QuotePageActions = createActionGroup({
  source: 'Quote Page',
  events: {
    'Preview Requested': props<{
      draftId: string;
      requestId: string;
    }>()
  }
});

export const QuoteApiActions = createActionGroup({
  source: 'Quote API',
  events: {
    'Preview Succeeded': props<{
      draftId: string;
      requestId: string;
      draftRevision: number;
      scopeKey: string;
      sessionGeneration: number;
      preview: QuotePreview;
    }>(),
    'Preview Failed': props<{
      draftId: string;
      requestId: string;
      draftRevision: number;
      scopeKey: string;
      sessionGeneration: number;
      errorCode: QuoteErrorCode;
    }>()
  }
});
```

**Vì sao action `Preview Requested` chỉ mang `draftId/requestId`?** Nó là **ý định thao tác**; draft, revision và auth scope thuộc state đang được Store quản lý. Effect chụp snapshot những field ấy khi xử lý action. Outcome phải mang lại **correlation metadata của snapshot lúc gửi**, không đọc lại state lúc HTTP trả rồi tự đoán.

**Giới hạn:** nếu nghiệp vụ yêu cầu **tái phát action để khôi phục đúng payload HTTP đã gửi ở thời điểm xa trong quá khứ**, chỉ có `draftId/requestId` chưa đủ nếu state lịch sử không được lưu. Cần replay từ đúng state/actions hoặc outcome/snapshot versioned. NgRx DevTools không tự động tạo sổ chứng cứ backend.

## 10. Reducers: chặn stale ngay tại ranh giới ghi state

### 10.1. Session reducer

```ts
// quote.reducers.ts
import { createReducer, on } from '@ngrx/store';
import {
  DraftActions,
  QuoteApiActions,
  QuotePageActions,
  SessionActions
} from './quote.actions';
import {
  QuoteFeatureState,
  SessionState,
  initialQuoteState,
  initialSessionState
} from './quote.models';

export const sessionReducer = createReducer(
  initialSessionState,
  on(
    SessionActions.changed,
    (_state, { scopeKey, generation }): SessionState => ({
      scopeKey,
      generation
    })
  )
);
```

`SessionActions.changed` phải được phát bởi **auth coordinator đáng tin**. `generation` nên tăng khi chuyển danh tính/tenant/quyền hoặc khởi tạo phiên mới, theo contract trong app; không lấy `generation` từ query param để giả phiên hợp lệ.

### 10.2. Quote reducer

```ts
export const quoteReducer = createReducer(
  initialQuoteState,

  on(
    SessionActions.changed,
    (_state, { scopeKey, generation }): QuoteFeatureState => ({
      ...initialQuoteState,
      scopeKey,
      sessionGeneration: generation
    })
  ),

  on(
    DraftActions.replaced,
    (state, { scopeKey, draft }): QuoteFeatureState => {
      if (
        !scopeKey ||
        state.scopeKey !== scopeKey ||
        !Number.isSafeInteger(draft.revision) ||
        draft.revision < 0 ||
        !Number.isSafeInteger(draft.quantity) ||
        draft.quantity < 1 ||
        draft.quantity > 10 ||
        !['north', 'south'].includes(draft.zone) ||
        draft.draftId.length === 0 ||
        draft.sku.length === 0
      ) {
        return state;
      }

      if (
        state.draft?.draftId === draft.draftId &&
        draft.revision <= state.draft.revision
      ) {
        return state; // Không nhận lần sửa cũ hơn.
      }

      return {
        ...state,
        draft: { ...draft },
        status: 'idle',
        activeRequestId: null,
        preview: null,
        errorCode: null
      };
    }
  ),

  on(
    QuotePageActions.previewRequested,
    (state, { draftId, requestId }): QuoteFeatureState => {
      if (
        state.scopeKey === null ||
        state.draft?.draftId !== draftId ||
        requestId.length === 0
      ) {
        return state;
      }

      return {
        ...state,
        status: 'loading',
        activeRequestId: requestId,
        preview: null,
        errorCode: null
      };
    }
  ),

  on(
    QuoteApiActions.previewSucceeded,
    (
      state,
      {
        draftId,
        requestId,
        draftRevision,
        scopeKey,
        sessionGeneration,
        preview
      }
    ): QuoteFeatureState => {
      if (
        state.status !== 'loading' ||
        state.activeRequestId !== requestId ||
        state.scopeKey !== scopeKey ||
        state.sessionGeneration !== sessionGeneration ||
        state.draft?.draftId !== draftId ||
        state.draft.revision !== draftRevision
      ) {
        return state;
      }

      return {
        ...state,
        status: 'success',
        activeRequestId: null,
        preview: { ...preview },
        errorCode: null
      };
    }
  ),

  on(
    QuoteApiActions.previewFailed,
    (
      state,
      {
        draftId,
        requestId,
        draftRevision,
        scopeKey,
        sessionGeneration,
        errorCode
      }
    ): QuoteFeatureState => {
      if (
        state.status !== 'loading' ||
        state.activeRequestId !== requestId ||
        state.scopeKey !== scopeKey ||
        state.sessionGeneration !== sessionGeneration ||
        state.draft?.draftId !== draftId ||
        state.draft.revision !== draftRevision
      ) {
        return state;
      }

      return {
        ...state,
        status: 'error',
        activeRequestId: null,
        preview: null,
        errorCode
      };
    }
  )
);
```

**Tại sao guard cả bốn chiều?**

- `requestId`: request A không thắng B.
- `draftRevision`: quote cho quantity 2 không thay quote của revision 8 có quantity 3.
- `scopeKey`: user/tenant A không hiển thị quote dưới B.
- `sessionGeneration`: ngay cả khi account/tenant ID được sử dụng lại, phiên mới không tự dùng outcome thuộc phiên cũ.

**Quan trọng:** một reducer có thể bỏ qua outcome stale ngay cả khi Effect chưa kịp cancel; đây là **lớp bảo vệ ghi state**. Hiệu ứng cancel ở Effect giúp giải phóng tài nguyên và tránh phát outcome không liên quan, nhưng không thay thế guard ở reducer.

### 10.3. Nguyên tắc immutable và deterministic

Reducer không sửa `state.draft.quantity` trực tiếp, không gọi `Date.now()`, không truy vấn API, không đọc `localStorage` hoặc Router. Với cùng `previousState` và `action`, reducer cho cùng state kế tiếp, thuận tiện khi test/replay.

Một entry quote từ server có thể cần validate runtime trước khi dispatch. Demo sẽ kiểm tra dữ liệu ở `QuotePreviewApi` thay vì tin generic TypeScript trên `HttpClient.get`.

## 11. Feature selectors: chọn snapshot đồng bộ có scope

`createFeature` tạo các selectors nguồn có kiểu; `createSelector` kết hợp chúng thành VM.

```ts
// quote.selectors.ts
import {
  createFeature,
  createSelector
} from '@ngrx/store';
import {
  quoteReducer,
  sessionReducer
} from './quote.reducers';

export const quotePreviewFeature = createFeature({
  name: 'quotePreview',
  reducer: quoteReducer
});

export const sessionFeature = createFeature({
  name: 'session',
  reducer: sessionReducer
});

export const selectQuoteVm = createSelector(
  quotePreviewFeature.selectQuotePreviewState,
  sessionFeature.selectSessionState,
  (quote, session) => {
    const isSameScope =
      session.scopeKey !== null &&
      quote.scopeKey === session.scopeKey &&
      quote.sessionGeneration === session.generation;

    return {
      scopeKey: session.scopeKey,
      draft: isSameScope ? quote.draft : null,
      status: session.scopeKey === null
        ? 'signedOut' as const
        : isSameScope
          ? quote.status
          : 'idle' as const,
      preview: isSameScope && quote.status === 'success'
        ? quote.preview
        : null,
      errorCode: isSameScope && quote.status === 'error'
        ? quote.errorCode
        : null,
      canRequest:
        isSameScope &&
        quote.draft !== null &&
        quote.status !== 'loading'
    };
  }
);
```

`Store.select(selector)` cung cấp Observable theo state hiện hành, còn `Store.selectSignal(selector)` cho Angular Signal để render. Trong Effect đang cần ghép action với state, `store.select(...)` là nguồn tương thích tự nhiên với `concatLatestFrom`.

Không gọi `selectQuoteVm.projector` trong Effect để “lấy data mới nhất”; projector là phép tính thuần dùng cho selector/test. Effect sử dụng `store.select(...)` hoặc `selectSignal(...)()` có chủ đích, không tự dựng một bản sao writable.

### 11.1. Selector theo action ID nếu Store có nhiều bản nháp

```ts
export const selectDraftForId = (draftId: string) =>
  createSelector(
    quotePreviewFeature.selectDraft,
    draft => draft?.draftId === draftId ? draft : null
  );

// Một phần pipeline Effect khi có nhiều draft:
this.actions$.pipe(
  ofType(QuotePageActions.previewRequested),
  concatLatestFrom(action =>
    this.store.select(selectDraftForId(action.draftId))
  )
);
```

Với feature nhiều draft thật sự, state có thể là `entities`/`ids` từ `@ngrx/entity` thay cho một `draft`; selector factory trả đúng entity. **Không** giả định selector factory tự tạo cache TTL hoặc tự đồng bộ dữ liệu backend.

## 12. API: trả quote đã được validate, không trả raw HTTP vào action

### 12.1. Typed request input và response kiểm tra ở runtime

```ts
// quote.api.ts
import { Injectable, inject } from '@angular/core';
import {
  HttpClient,
  HttpErrorResponse
} from '@angular/common/http';
import { map, Observable } from 'rxjs';
import {
  DeliveryZone,
  QuoteErrorCode,
  QuotePreview
} from './quote.models';

export interface PreviewInput {
  readonly sku: string;
  readonly quantity: number;
  readonly zone: DeliveryZone;
}

function parseQuoteResponse(raw: unknown): QuotePreview {
  if (typeof raw !== 'object' || raw === null) {
    throw new Error('invalid_response');
  }

  const obj = raw as Record<string, unknown>;

  if (
    typeof obj['quoteId'] !== 'string' ||
    obj['quoteId'].length === 0 ||
    typeof obj['totalVnd'] !== 'number' ||
    !Number.isSafeInteger(obj['totalVnd']) ||
    obj['totalVnd'] < 0
  ) {
    throw new Error('invalid_response');
  }

  return {
    quoteId: obj['quoteId'],
    totalVnd: obj['totalVnd']
  };
}

@Injectable({ providedIn: 'root' })
export class QuotePreviewApi {
  private readonly http = inject(HttpClient);

  preview(input: PreviewInput): Observable<QuotePreview> {
    return this.http.get<unknown>(
      '/api/quotes/preview',
      {
        params: {
          sku: input.sku,
          quantity: input.quantity,
          zone: input.zone
        }
      }
    ).pipe(map(parseQuoteResponse));
  }
}

export function classifyQuoteError(
  error: unknown
): QuoteErrorCode {
  if (
    error instanceof Error &&
    error.message === 'invalid_response'
  ) {
    return 'invalid_response';
  }

  if (
    error instanceof HttpErrorResponse &&
    error.status === 403
  ) {
    return 'forbidden';
  }

  return 'network';
}
```

`HttpClient.get<QuotePreview>` **không tự validate JSON**. Khi một dữ kiện ngoài có thể ảnh hưởng state/UI, nên kiểm tra schema ở boundary hoặc dùng schema validator hiện có.

**Bảo mật:** auth interceptor/backend quyết định quyền truy cập; `scopeKey` ở action chỉ là correlation/guard phía client, **không phải token** và không được gửi như bằng chứng quyền. Với private quote, backend/cache cần `Cache-Control` và chính sách tránh chia sẻ response giữa account/tenant theo hợp đồng.

### 12.2. GET preview không phải đặt hàng

Endpoint GET ví dụ là **xem ước tính**; `switchMap` latest-only là chính sách phù hợp. Nếu chuyển thành **POST tạo đơn, giữ hàng hay thanh toán**, không được hủy client A rồi coi server chắc chắn đã rollback. Khi đó cần chọn flattening khác, idempotency key và receipt/đối soát ở backend.

## 13. Effect hoàn chỉnh: đọc Store đúng lúc, hủy theo cả draft và session

Đây là đoạn code trọng tâm. Mỗi `Preview Requested` tạo một tuple với snapshot **sau reducer**; nếu `Draft Replaced` hoặc `Session Changed` đến, Effect lập tức hủy preview hiện hành. Nếu request B đến khi A còn chạy, B thay A. Outcome mang **metadata chụp lúc bắt đầu**, không lấy revision mới khi HTTP trả.

```ts
// quote.effects.ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { concatLatestFrom } from '@ngrx/operators';
import { Store } from '@ngrx/store';
import {
  EMPTY,
  catchError,
  map,
  of,
  switchMap
} from 'rxjs';
import {
  DraftActions,
  QuoteApiActions,
  QuotePageActions,
  SessionActions
} from './quote.actions';
import {
  quotePreviewFeature,
  sessionFeature
} from './quote.selectors';
import {
  QuotePreviewApi,
  classifyQuoteError
} from './quote.api';

@Injectable()
export class QuotePreviewEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly api = inject(QuotePreviewApi);

  readonly preview$ = createEffect(() =>
    this.actions$.pipe(
      // Các event này có cùng quyền cắt bỏ request hiện hành.
      ofType(
        QuotePageActions.previewRequested,
        DraftActions.replaced,
        SessionActions.changed
      ),

      switchMap(action => {
        // Draft/session đổi: switchMap đã unsubscribe inner trước.
        if (
          action.type !== QuotePageActions.previewRequested.type
        ) {
          return EMPTY;
        }

        return of(action).pipe(
          concatLatestFrom(() => [
            this.store.select(
              quotePreviewFeature.selectQuotePreviewState
            ),
            this.store.select(
              sessionFeature.selectSessionState
            )
          ]),

          switchMap(([request, quote, session]) => {
            const draft = quote.draft;

            if (
              draft === null ||
              draft.draftId !== request.draftId ||
              !session.scopeKey ||
              quote.scopeKey !== session.scopeKey ||
              quote.sessionGeneration !== session.generation ||
              quote.activeRequestId !== request.requestId
            ) {
              return EMPTY;
            }

            // Capture snapshot TRƯỚC HTTP:
            const meta = {
              draftId: draft.draftId,
              requestId: request.requestId,
              draftRevision: draft.revision,
              scopeKey: session.scopeKey,
              sessionGeneration: session.generation
            };

            const input = {
              sku: draft.sku,
              quantity: draft.quantity,
              zone: draft.zone
            };

            return this.api.preview(input).pipe(
              map(preview =>
                QuoteApiActions.previewSucceeded({
                  ...meta,
                  preview
                })
              ),
              catchError(error =>
                of(QuoteApiActions.previewFailed({
                  ...meta,
                  errorCode: classifyQuoteError(error)
                }))
              )
            );
          })
        );
      })
    )
  );
}
```

### 13.1. Vì sao `concatLatestFrom` nằm ở đây?

- Chỉ action `Preview Requested` đi vào nhánh tạo snapshot.
- Factory selectors được gọi **sau khi action đã qua reducer**; `activeRequestId` tương ứng action.
- `Store.select` phát giá trị sync khi subscribe nên tuple có giá trị ngay, không cần “đợi” HTTP.
- Cả quote state và session state đều từ cùng Store runtime; guard từ chối snapshot không nhất quán.
- `meta` là một object bất biến theo lượt request, giúp outcome mang đúng `revision/scope/generation` ban đầu.

### 13.2. Vì sao `switchMap` nằm ngoài và trong?

`switchMap` **ngoài** là nơi quản lý một preview request hiện hành theo dòng `Requested/Replaced/Session Changed`. Nó giải phóng inner HTTP khi action mới có nghĩa hủy xuất hiện.

`switchMap` **trong** biến tuple đồng bộ `[request, quote, session]` thành HTTP Observable. Vì `of(action)` tạo đúng một tuple và complete, ở đây cũng có thể dùng `mergeMap` trong. Chọn `switchMap` trong ví dụ để giữ code trực quan; **ngữ nghĩa hủy do outer switchMap quyết định**.

### 13.3. Nếu request không đủ điều kiện?

Reducer `Preview Requested` chỉ chuyển `loading` nếu đang có draft, scope và ID phù hợp. Effect kiểm tra thêm session, generation và activeRequestId. Nếu trạng thái lạ khiến Effect trả `EMPTY` dù reducer đang loading, một hệ thống production nên có outcome `Preview Rejected`/reset và logging có kiểm soát để không mắc spinner vô hạn. Với invariants của demo, trạng thái ấy không xuất hiện khi mọi thay đổi được phát qua action đúng contract.

Đừng “chữa” mismatch bằng cách bỏ hết guard. Có thể thiết kế action `Preview Rejected({requestId,reason})` và reducer đưa state về idle/error nếu có yêu cầu hiển thị lỗi policy.

### 13.4. `catchError` phải nằm trong HTTP inner

Nếu GET lỗi, `catchError` đổi thành `Preview Failed` cho đúng request. **Outer Actions stream vẫn sống** và nhận action B sau đó. Nếu đặt `catchError` ngoài toàn bộ `switchMap` rồi return `of(failed)`, stream Effect thường complete sau fallback và không xử lý các lần preview tiếp theo như dự kiến.

### 13.5. Một giới hạn cần biết về đồng bộ dữ liệu

Nếu backend thay giá/tồn kho sau khi preview được trả, Store không tự biết kết quả đã stale. `concatLatestFrom` và `switchMap` không cung cấp TTL/invalidations. Với tính giá nhạy cảm, cần expiration, revalidation, phiên bản báo giá từ server và kiểm tra ở bước đặt hàng cuối.

## 14. Angular: đăng ký feature, đọc Signal và dispatch intent

### 14.1. Standalone providers

```ts
// app.config.ts
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import {
  provideStore,
  provideState
} from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import {
  quotePreviewFeature,
  sessionFeature
} from './quote.selectors';
import { QuotePreviewEffects } from './quote.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore(),
    provideState(sessionFeature),
    provideState(quotePreviewFeature),
    provideEffects(QuotePreviewEffects)
  ]
};
```

Nếu Store/Effects chỉ dành cho một flow, có thể cân nhắc `Route.providers` thay root; tuy nhiên vòng đời route injector **không luôn trùng component**. Hãy kiểm tra provider scope, route reuse và chính sách logout/clear riêng thay vì giả định rời route thì root data tự xóa.

### 14.2. Component đọc VM qua `selectSignal`

```ts
// quote-page.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject
} from '@angular/core';
import { Store } from '@ngrx/store';
import {
  DraftActions,
  QuotePageActions
} from './quote.actions';
import { selectQuoteVm } from './quote.selectors';

@Component({
  selector: 'app-quote-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (vm(); as m) {
      @if (m.status === 'signedOut') {
        <p>Đăng nhập để xem báo giá.</p>
      } @else if (m.draft; as draft) {
        <h1>Báo giá bản nháp {{ draft.draftId }}</h1>
        <p>Số lượng: {{ draft.quantity }}</p>
        <p>Revision: {{ draft.revision }}</p>

        <button (click)="changeQuantity(draft.quantity + 1)">
          Tăng số lượng
        </button>

        <button
          [disabled]="!m.canRequest"
          (click)="requestPreview()"
        >Xem báo giá</button>

        @if (m.status === 'loading') {
          <p>Đang tải báo giá...</p>
        } @else if (m.status === 'error') {
          <p role="alert">Không thể xem báo giá.</p>
        } @else if (m.status === 'success' && m.preview) {
          <p>
            Báo giá {{ m.preview.quoteId }}:
            {{ m.preview.totalVnd }} VND
          </p>
        }
      } @else {
        <p>Chưa có bản nháp.</p>
      }
    }
  `
})
export class QuotePageComponent {
  private readonly store = inject(Store);
  private nextRequestId = 0;

  readonly vm = this.store.selectSignal(selectQuoteVm);

  requestPreview(): void {
    const model = this.vm();
    if (!model.canRequest || !model.draft) return;

    this.nextRequestId++;

    this.store.dispatch(
      QuotePageActions.previewRequested({
        draftId: model.draft.draftId,
        requestId: 'preview-' + this.nextRequestId
      })
    );
  }

  changeQuantity(next: number): void {
    const model = this.vm();
    if (
      !model.scopeKey ||
      !model.draft ||
      !Number.isSafeInteger(next) ||
      next < 1 ||
      next > 10
    ) {
      return;
    }

    this.store.dispatch(DraftActions.replaced({
      scopeKey: model.scopeKey,
      draft: {
        ...model.draft,
        quantity: next,
        revision: model.draft.revision + 1
      }
    }));
  }
}
```

**Lưu ý ID:** bộ đếm component ở đây chỉ giúp demo có ID khác nhau trong **một component instance**. Trong ứng dụng có nhiều component dispatch cùng request và root Effect chung, ID có thể va chạm; hãy dùng một request ID generator có scope đủ rộng hoặc UUID từ boundary, dễ mock trong test. **Không** sinh random/clock bên trong reducer. Request ID cũng không thay authz hoặc idempotency server.

Component không cần tự subscribe nhiều Store selectors rồi `signal.set`. `Store.selectSignal` cho một projection; reducer vẫn là nơi thay state.

### 14.3. Source của draft phải rõ

Demo giả định một coordinator đã dispatch `Session Changed` và `Draft Replaced` cho draft ban đầu. Với app thật, form input/route param cần đi qua action có chủ ý và validation, không dùng hai effect để tự đồng bộ FormControl ↔ writable Signal ↔ Store rồi tạo vòng phản hồi.

## 15. Timeline chi tiết: action, snapshot, request và reducer guard

Các giá và scope dưới đây là dữ kiện minh họa ở mục 8.

| Mốc | Store trước action / event | Effect làm gì? | Store/VM kỳ vọng |
| --- | --- | --- | --- |
| T0 | Session A, generation=3, draft D-7 rev=7 qty=2, north | Chưa có preview | idle, chưa có quote |
| T1 | Preview Requested(D-7,A) | `concatLatestFrom` lấy rev7, qty2, scope A; GET A | loading(A) |
| T2 | Draft Replaced(D-7,rev8,qty3) | Outer `switchMap` hủy GET A | idle, preview null |
| T3 | Preview Requested(D-7,B) | Lấy rev8, qty3; GET B | loading(B) |
| T4 | API B trả Q-B=385.000 VND | Success(B,rev8,scope A,generation3) | success với 385.000 |
| T5 | Một nguồn khác dispatch Success(A,rev7) muộn | Không phải output của subscription A đang active | Reducer bỏ qua A, giữ Q-B |
| T6 | User sửa zone thành south, rev9 | Cancel nếu đang request; reset quote | idle, không giữ Q-B |
| T7 | Preview Requested(D-7,C) | GET C cho qty3, south | loading(C) |
| T8 | User A logout → Session Changed(null,4) | Hủy C ngay; clear private Store | signedOut |
| T9 | User B login → Session Changed(B,5) | Chưa có draft B | idle, chưa có quote |
| T10 | Một outcome C scope A/gen3 tới muộn | Reducer so scope, generation, request, revision | Bỏ; không hiện quote A |

### 15.1. Phân tích T1 và T2

T1, reducer xử lý Preview Requested(A) trước khi Effect lấy Store. Vì thế `activeRequestId===A`, còn `draft.revision===7`. Effect có đủ facts để gọi GET đúng cho số lượng 2.

T2, `Draft Replaced` làm reducer cập nhật draft rev8, xóa quote/status/active request. Effect cũng nhận action này qua `ofType` và outer `switchMap`; subscription A bị hủy ngay, thay vì để inner A tiếp tục đến khi HTTP hoàn tất.

### 15.2. Vì sao T5 vẫn cần reducer guard?

Một outcome cũ có thể đến từ một Effect khác, cache, hệ thống push, hoặc test dispatch trực tiếp; không được tin rằng `switchMap` là lớp bảo vệ duy nhất. Reducer kiểm tra `activeRequestId`, `revision` và scope, nên outcome không đúng không thay state.

### 15.3. T8–T10: guard phiên quan trọng hơn “cùng URL”

User B có thể mở cùng route `/quotes/D-7` nhưng không có quyền xem draft D-7 của user A. URL, cache key chỉ chứa draftId và “latest” theo route **không đủ**. Tại auth boundary phải clear Store/cache, cancel streams và tăng session generation; backend phải xác minh quyền ở request.

## 16. Snapshot hay luôn lấy state mới nhất lúc response?

Một lỗi đặc biệt nguy hiểm là dùng response A nhưng gắn metadata B bằng cách đọc Store **sau HTTP**:

```ts
// PHẢN VÍ DỤ: gắn revision hiện tại vào response cũ.
this.actions$.pipe(
  ofType(QuotePageActions.previewRequested),
  switchMap(action =>
    this.api.preview(oldDraftInput).pipe(
      concatLatestFrom(() =>
        this.store.select(quotePreviewFeature.selectDraft)
      ),
      map(([preview, currentDraft]) =>
        QuoteApiActions.previewSucceeded({
          draftId: action.draftId,
          requestId: action.requestId,
          draftRevision: currentDraft!.revision, // CÓ THỂ ĐÃ ĐỔI!
          scopeKey: currentScopeKey,
          sessionGeneration: currentGeneration,
          preview
        })
      )
    )
  )
);
```

Nếu request dùng rev7 nhưng user đã đổi rev8, code trên có thể báo outcome rev8 và **qua mặt guard** của reducer. Không được “tự chữa stale” bằng cách gắn nhãn mới cho payload cũ.

**Cách đúng:** capture metadata lúc tạo request rồi giữ nguyên cho outcome; reducer so với current state:

```ts
const snapshot = {
  requestId,
  draftId,
  draftRevision: draft.revision,
  scopeKey,
  sessionGeneration
};

return api.preview({
  sku: draft.sku,
  quantity: draft.quantity,
  zone: draft.zone
}).pipe(
  map(preview =>
    QuoteApiActions.previewSucceeded({
      ...snapshot,
      preview
    })
  )
);
```

Nếu nghiệp vụ yêu cầu **thông tin được xác minh tại thời điểm response**, phải có một bước validation/revalidation riêng với current state hoặc server revision; không giả mạo metadata.

### 16.1. Khi nào chủ động đọc state tại lúc response?

Một số Effect cần biết sau HTTP xem kết quả có nên dẫn navigation hay không. Có thể đọc Store **sau khi HTTP trả**, nhưng phải dùng vào một quyết định được định nghĩa rõ (ví dụ “session hiện tại còn là session của request không?”) và giữ riêng metadata request ban đầu:

```ts
return api.preview(input).pipe(
  concatLatestFrom(() =>
    this.store.select(sessionFeature.selectSessionState)
  ),
  map(([preview, currentSession]) => ({
    preview,
    stillSameScope:
      currentSession.scopeKey === requestMeta.scopeKey &&
      currentSession.generation === requestMeta.sessionGeneration,
    requestMeta
  }))
);
```

Ở đây inner HTTP **đã emit** nên `concatLatestFrom` với Store selector đồng bộ có thể lấy current session lúc response. Nhưng nếu output dùng để ghi Store, reducer vẫn nên kiểm tra scope/request/revision lần cuối. Với hành vi logout/đổi scope, proactive cancel ở outer Effect giúp ít request thừa hơn.

## 17. Sự khác biệt giữa các flattening operators sau khi đọc state

`concatLatestFrom` **chỉ chọn snapshot**; operator sau nó mới quyết định concurrency.

| Operator sau tuple | Khi action B tới trong lúc A chạy | Use case | Điều kiện cần |
| --- | --- | --- | --- |
| `switchMap` | Hủy subscription A; dùng B | Preview/GET latest-only | Guard request/revision nếu outcome cũ vẫn có thể lọt qua |
| `concatMap` | Xếp hàng B sau A | Lệnh ghi phải xử lý tuần tự | Timeout, giới hạn backlog, idempotency |
| `mergeMap` | Chạy A/B song song, có thể giới hạn concurrency | Upload/lệnh độc lập | Tương quan ID và xử lý kết quả đảo thứ tự |
| `exhaustMap` | Bị bỏ khi A active | Single-flight submit | Bỏ click là chính sách đúng, không làm mất command bắt buộc |

### 17.1. Vì sao thứ tự đặt `concatLatestFrom` quan trọng khi queue?

```ts
// Snapshot được chụp NGAY khi action tới, trước hàng đợi.
actions$.pipe(
  ofType(DraftActions.saveRequested),
  concatLatestFrom(action =>
    store.select(selectDraftById(action.draftId))
  ),
  concatMap(([action, snapshot]) =>
    api.save(snapshot)
  )
);
```

Với `concatMap`, action B có thể chờ A lâu. Khi B thực sự gửi, nó vẫn dùng **snapshot lúc B đến**, không nhất thiết là state mới nhất lúc gửi. Điều này có thể đúng nếu command có nghĩa “lưu chính phiên bản đã được user bấm” nhưng cần revision/optimistic concurrency phía server.

Nếu nghiệp vụ muốn lúc đến lượt B mới đọc state, đặt selector snapshot **bên trong** `concatMap` sau thao tác chờ. Tuy nhiên như vậy B có thể thấy dữ liệu đã thay so với lúc user bấm, phải được định nghĩa rõ. Không nói “luôn dùng concatLatestFrom trước concatMap” mà không xét contract.

### 17.2. Đừng lạm dụng `switchMap` cho mutation

Client unsubscribe POST/PUT không đảm bảo server chưa ghi. Nếu Effect bắt buộc giữ mọi command, dùng policy queue/concurrency và server idempotency. Nếu mục tiêu là chống double-click, `exhaustMap` có thể thích hợp với submit single-flight nhưng phải giải thích hành vi bỏ event đang bận.

### 17.3. Lỗi phải được xử lý ở inner

```ts
actions$.pipe(
  ofType(QuotePageActions.previewRequested),
  switchMap(action =>
    api.preview(inputFromSnapshot).pipe(
      map(preview =>
        QuoteApiActions.previewSucceeded({
          ...requestMeta,
          preview
        })
      ),
      catchError(error =>
        of(QuoteApiActions.previewFailed({
          ...requestMeta,
          errorCode: classifyQuoteError(error)
        }))
      )
    )
  )
);
```

Đoạn rút gọn giả định `inputFromSnapshot` và `requestMeta` được dựng an toàn trước inner như mục 13. Không mang raw exception/headers vào action chỉ vì dùng `catchError`; chuẩn hóa lỗi và tránh lộ dữ liệu nhạy cảm.

## 18. Kiểm thử reducer: stale response và bất biến state

Reducer là phép tính thuần nên test trực tiếp, không cần Angular TestBed hoặc HTTP.

### 18.1. Hàm tạo state ready để test

```ts
// quote.reducer.spec.ts
import {
  DraftActions,
  QuoteApiActions,
  QuotePageActions,
  SessionActions
} from './quote.actions';
import {
  quoteReducer,
  sessionReducer
} from './quote.reducers';
import { initialQuoteState } from './quote.models';

const draft7 = {
  draftId: 'D-7',
  sku: 'BOOK-1',
  quantity: 2,
  zone: 'north' as const,
  revision: 7
};

function readyDraft7() {
  const scoped = quoteReducer(
    initialQuoteState,
    SessionActions.changed({
      scopeKey: 'ACCOUNT-A/TENANT-1',
      generation: 3
    })
  );

  return quoteReducer(scoped, DraftActions.replaced({
    scopeKey: 'ACCOUNT-A/TENANT-1',
    draft: draft7
  }));
}
```

### 18.2. Action đã qua reducer, request ID được lưu

```ts
it('Preview Requested lưu ID để Effect đọc post-reducer state', () => {
  const after = quoteReducer(
    readyDraft7(),
    QuotePageActions.previewRequested({
      draftId: 'D-7',
      requestId: 'A'
    })
  );

  expect(after.status).toBe('loading');
  expect(after.activeRequestId).toBe('A');
  expect(after.draft?.revision).toBe(7);
  expect(after.draft?.quantity).toBe(2);
});
```

### 18.3. Response cũ bị bỏ ngay cả nếu được dispatch

```ts
it('success rev7 không ghi đè draft rev8', () => {
  const loadingA = quoteReducer(
    readyDraft7(),
    QuotePageActions.previewRequested({
      draftId: 'D-7',
      requestId: 'A'
    })
  );

  const afterEdit = quoteReducer(
    loadingA,
    DraftActions.replaced({
      scopeKey: 'ACCOUNT-A/TENANT-1',
      draft: {
        ...draft7,
        quantity: 3,
        revision: 8
      }
    })
  );

  const lateA = quoteReducer(
    afterEdit,
    QuoteApiActions.previewSucceeded({
      draftId: 'D-7',
      requestId: 'A',
      draftRevision: 7,
      scopeKey: 'ACCOUNT-A/TENANT-1',
      sessionGeneration: 3,
      preview: {
        quoteId: 'Q-A',
        totalVnd: 265_000
      }
    })
  );

  expect(lateA).toBe(afterEdit);
  expect(lateA.status).toBe('idle');
  expect(lateA.preview).toBeNull();
});
```

### 18.4. Session generation chặn kết quả cũ

```ts
it('logout và login mới không nhận outcome generation cũ', () => {
  const loadingA = quoteReducer(
    readyDraft7(),
    QuotePageActions.previewRequested({
      draftId: 'D-7',
      requestId: 'A'
    })
  );

  const signedOut = quoteReducer(
    loadingA,
    SessionActions.changed({
      scopeKey: null,
      generation: 4
    })
  );

  const signedInAgain = quoteReducer(
    signedOut,
    SessionActions.changed({
      scopeKey: 'ACCOUNT-A/TENANT-1',
      generation: 5
    })
  );

  const oldResult = quoteReducer(
    signedInAgain,
    QuoteApiActions.previewSucceeded({
      draftId: 'D-7',
      requestId: 'A',
      draftRevision: 7,
      scopeKey: 'ACCOUNT-A/TENANT-1',
      sessionGeneration: 3,
      preview: {
        quoteId: 'Q-OLD',
        totalVnd: 265_000
      }
    })
  );

  expect(oldResult).toBe(signedInAgain);
  expect(oldResult.preview).toBeNull();
  expect(oldResult.sessionGeneration).toBe(5);
});
```

Cùng `scopeKey` nhưng khác generation vẫn là **phiên khác**; không reuse outcome cũ chỉ vì user đăng nhập lại bằng cùng account.

### 18.5. Success rỗng, lỗi và schema

`QuotePreview` của bài phải có `quoteId` và `totalVnd` hợp lệ. Nếu backend trả thiếu/âm/không phải số, API adapter phát `Preview Failed({errorCode:'invalid_response'})`. Không tạo một quote `totalVnd=0` giả rồi coi như success trừ khi server đã trả 0 hợp lệ kèm quoteId.

## 19. Test Effect với Store thật: đọc đúng snapshot và hủy HTTP

Trong Effect test, **một Subject giả cho Actions không tự chạy reducer**. Nếu muốn kiểm chứng đúng thứ tự post-reducer state, ta cần **dispatch action vào Store trước**, rồi phát action ấy vào fake `Actions`. Đây là cách test thủ công mô phỏng thứ tự runtime; một integration test đăng ký Effects thật là lựa chọn khác.

### 19.1. Setup

```ts
// quote.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import {
  HttpClient,
  provideHttpClient
} from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { Action, provideStore, Store } from '@ngrx/store';
import { provideMockActions } from '@ngrx/effects/testing';
import { Subject } from 'rxjs';

import { QuotePreviewApi } from './quote.api';
import { QuotePreviewEffects } from './quote.effects';
import {
  quoteReducer,
  sessionReducer
} from './quote.reducers';
import {
  DraftActions,
  QuoteApiActions,
  QuotePageActions,
  SessionActions
} from './quote.actions';

describe('QuotePreviewEffects', () => {
  let actions$: Subject<Action>;
  let store: Store;
  let effects: QuotePreviewEffects;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    actions$ = new Subject<Action>();

    TestBed.configureTestingModule({
      providers: [
        provideStore({
          quotePreview: quoteReducer,
          session: sessionReducer
        }),
        QuotePreviewEffects,
        QuotePreviewApi,
        provideMockActions(() => actions$),
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    store = TestBed.inject(Store);
    effects = TestBed.inject(QuotePreviewEffects);
    httpMock = TestBed.inject(HttpTestingController);
  });

  // send() cố ý mô phỏng thứ tự reducer trước Effect.
  function send(action: Action): void {
    store.dispatch(action);
    actions$.next(action);
  }

  function initialize(): void {
    send(SessionActions.changed({
      scopeKey: 'ACCOUNT-A/TENANT-1',
      generation: 3
    }));

    send(DraftActions.replaced({
      scopeKey: 'ACCOUNT-A/TENANT-1',
      draft: {
        draftId: 'D-7',
        sku: 'BOOK-1',
        quantity: 2,
        zone: 'north',
        revision: 7
      }
    }));
  }

  afterEach(() => {
    httpMock.verify({ ignoreCancelled: true });
  });

  // Các it(...) sau sử dụng send, initialize,
  // effects và httpMock trong cùng describe.
});
```

`provideMockActions` không tự dispatch vào Store, vì nó chỉ cấp Observable nguồn action cho Effect. Do đó helper `send()` không phải chi tiết thừa: nếu chỉ gọi `actions$.next(previewRequested)`, selector activeRequestId trong Store sẽ chưa được reducer cập nhật và Effect có thể trả `EMPTY`.

### 19.2. GET dùng đúng snapshot trước khi bản nháp bị sửa

```ts
it('preview A dùng quantity 2 của draft rev7', () => {
  const emitted: Action[] = [];
  const sub = effects.preview$.subscribe(a => emitted.push(a));

  initialize();
  send(QuotePageActions.previewRequested({
    draftId: 'D-7',
    requestId: 'A'
  }));

  const reqA = httpMock.expectOne(req =>
    req.method === 'GET' &&
    req.url === '/api/quotes/preview' &&
    req.params.get('sku') === 'BOOK-1' &&
    req.params.get('quantity') === '2' &&
    req.params.get('zone') === 'north'
  );

  reqA.flush({
    quoteId: 'Q-A',
    totalVnd: 265_000
  });

  expect(emitted).toEqual([
    QuoteApiActions.previewSucceeded({
      draftId: 'D-7',
      requestId: 'A',
      draftRevision: 7,
      scopeKey: 'ACCOUNT-A/TENANT-1',
      sessionGeneration: 3,
      preview: {
        quoteId: 'Q-A',
        totalVnd: 265_000
      }
    })
  ]);

  sub.unsubscribe();
});
```

Trong test Effect này, outcome `emitted` **không được tự dispatch lại vào Store** vì chúng ta chỉ subscribe output. Điều đó đủ để kiểm tra payload mà Effect phát; các test reducer đã kiểm tra action outcome khi được dispatch. Integration test end-to-end có thể đăng ký Effect chạy thật để kiểm tra toàn đường.

### 19.3. Draft sửa trong khi A pending: A phải cancel

```ts
it('sửa draft hủy A, B dùng revision 8', () => {
  const emitted: Action[] = [];
  const sub = effects.preview$.subscribe(a => emitted.push(a));

  initialize();
  send(QuotePageActions.previewRequested({
    draftId: 'D-7',
    requestId: 'A'
  }));

  const reqA = httpMock.expectOne(req =>
    req.url === '/api/quotes/preview' &&
    req.params.get('quantity') === '2'
  );

  send(DraftActions.replaced({
    scopeKey: 'ACCOUNT-A/TENANT-1',
    draft: {
      draftId: 'D-7',
      sku: 'BOOK-1',
      quantity: 3,
      zone: 'north',
      revision: 8
    }
  }));

  expect(reqA.cancelled).toBeTrue();

  send(QuotePageActions.previewRequested({
    draftId: 'D-7',
    requestId: 'B'
  }));

  const reqB = httpMock.expectOne(req =>
    req.url === '/api/quotes/preview' &&
    req.params.get('quantity') === '3'
  );

  reqB.flush({
    quoteId: 'Q-B',
    totalVnd: 385_000
  });

  expect(emitted).toEqual([
    QuoteApiActions.previewSucceeded({
      draftId: 'D-7',
      requestId: 'B',
      draftRevision: 8,
      scopeKey: 'ACCOUNT-A/TENANT-1',
      sessionGeneration: 3,
      preview: {
        quoteId: 'Q-B',
        totalVnd: 385_000
      }
    })
  ]);

  sub.unsubscribe();
});
```

Predicate `httpMock.expectOne(req => ...)` nhận **HttpRequest**: đọc `req.url`/`req.params`. Sau khi match, `reqA` là **TestRequest** có field `cancelled` và method `flush`. Không viết nhầm `req.request.params` trong predicate.

### 19.4. Logout hủy request và outcome phiên cũ

```ts
it('logout hủy HTTP của scope A', () => {
  const emitted: Action[] = [];
  const sub = effects.preview$.subscribe(a => emitted.push(a));

  initialize();
  send(QuotePageActions.previewRequested({
    draftId: 'D-7',
    requestId: 'A'
  }));

  const reqA = httpMock.expectOne(
    '/api/quotes/preview?sku=BOOK-1&quantity=2&zone=north'
  );

  send(SessionActions.changed({
    scopeKey: null,
    generation: 4
  }));

  expect(reqA.cancelled).toBeTrue();
  expect(emitted).toEqual([]);

  sub.unsubscribe();
});
```

Ở một số test backend, `HttpParams` có thể serialize thứ tự param theo thứ tự tạo, nhưng đừng để test phụ thuộc thứ tự query string khi không cần. Trong test production nên match bằng predicate `req.url` và `req.params.get(...)` như mục 19.3. Đoạn trên nhắc rằng `expectOne(fullUrl)` có thể rất giòn nếu API đổi thứ tự params.

### 19.5. HTTP error không làm chết Effect

```ts
it('HTTP 503 thành failed action; request sau vẫn hoạt động', () => {
  const emitted: Action[] = [];
  const sub = effects.preview$.subscribe(a => emitted.push(a));

  initialize();
  send(QuotePageActions.previewRequested({
    draftId: 'D-7',
    requestId: 'A'
  }));

  const reqA = httpMock.expectOne(req =>
    req.url === '/api/quotes/preview'
  );
  reqA.flush(
    { message: 'Service unavailable' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  send(QuotePageActions.previewRequested({
    draftId: 'D-7',
    requestId: 'B'
  }));
  const reqB = httpMock.expectOne(req =>
    req.url === '/api/quotes/preview'
  );
  reqB.flush({
    quoteId: 'Q-B',
    totalVnd: 265_000
  });

  expect(emitted.length).toBe(2);
  expect(emitted[0].type)
    .toBe(QuoteApiActions.previewFailed.type);
  expect(emitted[1].type)
    .toBe(QuoteApiActions.previewSucceeded.type);

  sub.unsubscribe();
});
```

Với test chỉ subscribe Effect output, reducer sẽ không tự xử lý `Preview Failed(A)`, nên Store vẫn ở loading(A) cho tới khi `Preview Requested(B)` thay ID. Điều đó **không** có nghĩa runtime thật không dispatch kết quả: NgRx Effects runtime thực sẽ dispatch outcome cho Store. Đây là khác biệt có chủ đích giữa **unit test Effect** và **wiring integration test**.

## 20. Test ngữ nghĩa lazy subscription và “nguồn chưa emit”

Một test RxJS thuần giúp chỉ ra rằng `concatLatestFrom` không tự chờ Promise/HTTP.

### 20.1. Eager vs lazy side effects

```ts
import { Observable, Subject, withLatestFrom } from 'rxjs';
import { concatLatestFrom } from '@ngrx/operators';

it('withLatestFrom eager, concatLatestFrom tạo nguồn khi action tới', () => {
  const actions$ = new Subject<string>();
  let eagerSubscriptions = 0;
  let lazySubscriptions = 0;

  const eagerState$ = new Observable<number>(subscriber => {
    eagerSubscriptions++;
    subscriber.next(2);
  });

  const lazyStateFactory = () =>
    new Observable<number>(subscriber => {
      lazySubscriptions++;
      subscriber.next(2);
      subscriber.complete();
    });

  const eagerSub = actions$.pipe(
    withLatestFrom(eagerState$)
  ).subscribe();

  const lazySub = actions$.pipe(
    concatLatestFrom(lazyStateFactory)
  ).subscribe();

  expect(eagerSubscriptions).toBe(1);
  expect(lazySubscriptions).toBe(0);

  actions$.next('PREVIEW');

  expect(eagerSubscriptions).toBe(1);
  expect(lazySubscriptions).toBe(1);

  eagerSub.unsubscribe();
  lazySub.unsubscribe();
});
```

Test chỉ minh họa **thời điểm subscribe**, không đo performance thực của NgRx selector. Với `Store.select` đơn giản, eager subscription thường không gây lỗi correctness, nhưng việc factory theo action làm `concatLatestFrom` rõ nghĩa hơn.

### 20.2. Cold async source có thể làm action bị bỏ

```ts
import {
  Subject,
  concatMap,
  map,
  of,
  delay,
  switchMap
} from 'rxjs';
import { concatLatestFrom } from '@ngrx/operators';

it('concatLatestFrom không đợi một source async mới subscribe', () => {
  const actions$ = new Subject<number>();
  const seen: number[] = [];

  const sub = actions$.pipe(
    concatLatestFrom(() => of(10).pipe(delay(0)))
  ).subscribe(([action, state]) => seen.push(action + state));

  actions$.next(2);
  // Source phụ chưa emit đồng bộ khi action được ghép.
  expect(seen).toEqual([]);

  sub.unsubscribe();
});
```

Ví dụ này cố tình **không** có scheduler ảo; trong bộ test lớn nên dùng `TestScheduler`/fake timers để kiểm soát thời điểm thay vì đoán `setTimeout`. Điều cần rút ra là `concatLatestFrom` không mang cơ chế “đợi inner” của `switchMap`.

Nếu thực sự muốn chờ, viết:

```ts
const combined$ = actions$.pipe(
  switchMap(action =>
    getAsyncValue$(action).pipe(
      map(value => ({ action, value }))
    )
  )
);
```

Nếu `getAsyncValue$` có thể không phát/không complete, cần timeout/error policy. Đừng nhét một cold HTTP vào `concatLatestFrom` rồi thắc mắc tại sao action không tạo output.

## 21. Các anti-pattern thường gây stale data

### 21.1. `withLatestFrom` mặc định sai trong mọi Effect

**Không đúng.** Với Store selector đồng bộ, `withLatestFrom` vẫn đọc latest state ở action emission. Sự khác biệt chính là eager subscription và khả năng phụ thuộc payload action; lựa chọn operator theo nhu cầu, không theo khẩu hiệu.

### 21.2. `concatLatestFrom` luôn chờ nguồn phụ trả về

**Sai.** Nó không thay thế `switchMap/concatMap` để await cold HTTP. Khi source phụ chưa phát, action có thể không có tuple output.

### 21.3. Chỉ đọc latest state lúc HTTP trả rồi gắn vào outcome

Đó có thể là gắn nhãn revision mới cho response của revision cũ. Lưu metadata từ snapshot lúc request, rồi dùng reducer guard với current state khi outcome được dispatch.

### 21.4. Đặt `concatLatestFrom` sau queue nhưng tưởng snapshot lúc click

Đọc sau `concatMap` chờ có thể là state muộn hơn; đọc trước queue nếu command cần data lúc user phát ý định. Chọn thời điểm theo contract.

### 21.5. Chỉ lọc signed-in trước `switchMap`

```ts
// PHẢN VÍ DỤ:
session$.pipe(
  filter(session => session !== null),
  switchMap(session => api.loadPrivate(session))
);
```

Khi logout phát `null`, event đó bị lọc, nên HTTP phiên A không bị hủy bởi thay đổi nguồn. Thay bằng `switchMap(session => session ? api.loadPrivate(session) : of({kind:'signedOut'}))` hoặc kết hợp action logout trong flattening controller. Với NgRx Effect mẫu, `Session Changed` trực tiếp làm outer switchMap cắt request.

### 21.6. Chỉ reset reducer, quên hủy producer

Reducer guard chặn stale write nhưng HTTP/WebSocket cũ vẫn tốn tài nguyên hoặc giữ callback. Mỗi owner cần cancellation/lifecycle policy; root Effects có thể sống lâu hơn component.

### 21.7. Chỉ hủy HTTP, quên guard reducer

Một outcome cũ vẫn có thể bị dispatch từ layer khác, hoặc stale cache ghi vào Store trước khi cancel. Kiểm tra request ID/revision/scope/generation tại reducer.

### 21.8. `catchError` bao ngoài toàn Effect

Một lỗi HTTP có thể khiến Effect stream ngừng xử lý hành động sau. Bắt lỗi ở inner, phát failure action có correlation metadata, không nuốt lỗi thành mảng rỗng success nếu không có contract fallback.

### 21.9. Đọc `Store.selectSignal` rồi đồng bộ hai chiều bằng Angular `effect`

`Store.selectSignal` là projection chỉ đọc; không tạo writable Signal thứ hai làm source of truth rồi dùng `effect()` để dispatch action khi Store selector đổi vô điều kiện. Điều đó có thể tạo vòng `action → reducer → selector → Angular effect → action`.

### 21.10. Cache key thiếu tenant/user hoặc bản nháp

Nếu quote cache theo `sku` mà bỏ `quantity/zone/account/tenant/permission`, request B có thể nhận dữ liệu A dù code RxJS chính xác. Cache cần key, TTL/invalidation, auth scope và policy riêng; selector memoization không phải cache HTTP.

### 21.11. Dùng `switchMap` cho đặt hàng POST mà tin client hủy là rollback

Server có thể đã nhận và commit POST A. Chọn queue/single-flight/concurrent policy theo nghiệp vụ ghi và idempotency server; chỉ dùng latest-only như demo cho preview GET không có tác dụng ghi.

### 21.12. Giả định Effect action stream luôn phát trước reducer

Trong NgRx Effects thông thường, action đã được reducer xử lý khi Effects quan sát. Một test chỉ phát `provideMockActions` mà không dispatch Store sẽ **không mô phỏng** điều đó; phải setup Store hoặc fake selector state rõ ràng.

## 22. Bài thực hành: ghép action với state trong lúc bản nháp đổi

Một người dùng A ở tenant T1 sửa bản nháp D-7 (SKU BOOK-1). Ban đầu:

- `session.scopeKey='ACCOUNT-A/TENANT-1'`, `generation=3`.
- `draft.revision=7`, `quantity=2`, `zone='north'`.
- Demo backend tính BOOK-1 giá **120.000 VND**/sản phẩm.
- Phí giao `north=25.000`, `south=20.000`.
- GET preview chỉ đọc dữ liệu; không đặt hàng, không thay đổi backend.
- Mỗi preview có `requestId` khác; request cũ phải bị hủy khi có bản nháp mới, preview mới, hoặc session thay đổi.
- Reducer nhận outcome chỉ nếu `requestId`, `draftRevision`, `scopeKey` và `sessionGeneration` khớp.

### 22.1. Timeline bài tập

| Mốc | Sự kiện |
| --- | --- |
| T0 | State A/gen3, draft D-7 rev7 qty2 north, chưa preview |
| T1 | `Preview Requested(D-7,A)`; API A chưa trả |
| T2 | `Draft Replaced(D-7,rev8,qty3,north)` |
| T3 | `Preview Requested(D-7,B)` |
| T4 | API B trả quote Q-B theo giá demo |
| T5 | Một nguồn khác dispatch `Preview Succeeded(A,rev7,scope A,gen3)` muộn |
| T6 | `Draft Replaced(D-7,rev9,qty3,south)` |
| T7 | `Preview Requested(D-7,C)` |
| T8 | `Session Changed(scope=null,generation=4)` khi C chưa trả |
| T9 | `Session Changed(scope='ACCOUNT-B/TENANT-1',generation=5)` |
| T10 | Một outcome C thuộc A/gen3 tới muộn |

### 22.2. Câu hỏi

1. Tại T1, `concatLatestFrom` được gọi **trước hay sau reducer** của `Preview Requested` trong NgRx Effect thông thường? `activeRequestId` nó đọc là gì?
2. Những field nào nên nằm trong payload action `Preview Requested`, field nào lấy từ Store, field nào phải capture trong outcome?
3. Tại sao `withLatestFrom(store.select(fixedSelector))` **có thể đúng** mà vẫn nên cân nhắc `concatLatestFrom`?
4. Khi selector cần `draftId` từ action, viết `concatLatestFrom` factory như thế nào?
5. Nếu factory trả `http.get(...)`, action đầu có thể bị bỏ không? Nên dùng operator nào để đợi?
6. T2, vì sao chỉ đổi revision trong reducer **chưa đủ** để dừng request A? Outer Effect cần xử lý action nào?
7. T4, total Q-B là bao nhiêu VND theo công thức đã cho?
8. T5, reducer phải so những field nào để từ chối response A dù nó đã được dispatch từ nguồn khác?
9. T6–T7, total preview C là bao nhiêu nếu server trả đúng bảng giá demo?
10. T8–T10, vì sao cùng route/draftId không cho phép reuse response của A cho B?
11. Nếu `concatLatestFrom` nằm **sau** một queue đợi 5 giây, state được đọc lúc click hay lúc tới lượt?
12. Viết test Effect bằng `provideMockActions` và Store thật: phải làm gì để mô phỏng đúng thứ tự reducer/Effects?
13. Viết test `HttpTestingController` xác minh sửa draft hủy request A và GET B dùng quantity=3.
14. Viết test reducer loại outcome rev7 sau khi state đã lên rev8.
15. Chọn flattening cho một lệnh **POST thanh toán**; vì sao không mặc định sao chép `switchMap` từ preview GET?
16. Nếu backend đổi giá/tồn kho nhưng local revision không đổi, các operator đang học có tự phát hiện stale không? Cần lớp policy nào khác?

### 22.3. Tự đối chiếu

| Mốc | Kết quả đúng |
| --- | --- |
| T0 | `status=idle`, `preview=null` |
| T1 | Reducer đặt loading(A); Effect đọc snapshot rev7, qty2, scope A/gen3 |
| T2 | Draft rev8, qty3, quote reset; outer `switchMap` hủy GET A |
| T3 | Reducer loading(B); Effect GET B theo qty3/north/rev8 |
| T4 | B thành công, `totalVnd=3×120000+25000=385000 VND` |
| T5 | Outcome A rev7 không khớp active request/revision nên bỏ |
| T6 | Draft rev9, zone south; quote B không còn áp dụng và phải reset |
| T7 | Preview C dùng qty3/south; quote theo demo **380.000 VND** nếu trả về |
| T8 | Logout A hủy C, clear Store private, state signedOut |
| T9 | Login B gen5, chưa có draft/quote B; không reuse private cache A |
| T10 | Outcome C thuộc A/gen3 bị reducer bỏ vì scope/generation/request không khớp |

**Chọn operator:** `concatLatestFrom` là lựa chọn phù hợp để snapshot **Store selectors đồng bộ** tại action; `withLatestFrom` cũng đọc latest nhưng subscribe eager; `switchMap`/`concatMap` là lựa chọn **đợi I/O/điều phối concurrent**. Với HTTP result, **luôn giữ metadata gốc** để reducer so với state hiện tại.

**Kiểm thử đúng tầng:** reducer pure tests cho guard; Effect tests cho output/cancellation; HttpTestingController cho GET params và `cancelled`; Store integration cho wiring thực; test đổi session/tenant cho privacy. Không coi một test render Q-B đơn lẻ là bằng chứng đã chặn mọi stale response.

## 23. Checklist review và tài liệu tham khảo

Trước khi merge một Effect cần đọc Store theo action, hãy hỏi:

- Action từ đâu tới và reducer đã xử lý trước Effect quan sát hay chưa?
- Ngữ nghĩa cần **snapshot lúc action**, **lúc thực thi lệnh**, hay **lúc response**?
- Selector có phụ thuộc payload action (`entityId/draftId`) không?
- `concatLatestFrom` factory trả `Store.select` đồng bộ hay vô tình trả cold HTTP chưa emit?
- Nếu dùng `withLatestFrom`, việc subscribe nguồn phụ từ lúc Effect init có chủ ý và chấp nhận được?
- Có nhầm `concatLatestFrom` với `concatMap` để queue actions?
- Có nhầm “latest store state” với “fresh server data”?
- `catchError` đặt ở inner để các action tiếp theo vẫn hoạt động?
- Có dùng `switchMap` latest-only trên GET/preview hợp lý, không sao chép vào mutation ghi?
- Những event nào phải cancel request đang chạy: action mới, draft edited, logout, tenant changed?
- Có để nguồn logout phát qua flattening, không filter mất rồi giữ request user cũ?
- Outcome mang `requestId`, `revision`, `scopeKey`, `sessionGeneration` **được capture trước HTTP**?
- Reducer có guard tất cả chiều liên quan và trả nguyên state nếu outcome stale?
- Cache GET có key đủ query/auth scope và TTL/invalidation riêng?
- Có giữ Store/feature state private qua logout hoặc route detach không? Đã clear đúng owner?
- API adapter có validate JSON runtime trước khi phát result action?
- Component đọc qua `Store.selectSignal`/`AsyncPipe`, không nhân bản writable state và vòng effect?
- Test Effect fake Actions có mô phỏng **Store dispatch trước actions$.next** nếu đang dùng selector thật?
- Test HTTP có kiểm tra `req.cancelled` và params thay vì dựa vào response cuối duy nhất?
- Test có bao gồm lỗi API, kết quả cũ, revision thay đổi, logout/login và session generation?
- Với SSR, có đảm bảo Store/cache private được scope theo request/user và không truy cập browser global vô guard?
- Version NgRx thực cài có cung cấp `concatLatestFrom` ở import path và typed tuple mong đợi không?

### Tài liệu học thêm

- [NgRx — Effects overview](https://ngrx.io/guide/effects).
- [NgRx — Operators / concatLatestFrom](https://ngrx.io/guide/operators/operators).
- [NgRx — Effects testing](https://ngrx.io/guide/effects/testing).
- [NgRx — Store selectors](https://ngrx.io/guide/store/selectors).
- [NgRx — Actions](https://ngrx.io/guide/store/actions).
- [NgRx — Reducers](https://ngrx.io/guide/store/reducers).
- [NgRx — createFeature](https://ngrx.io/guide/store/feature-creators).
- [RxJS — withLatestFrom](https://rxjs.dev/api/operators/withLatestFrom).
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap).
- [Angular — HttpClient requests](https://angular.dev/guide/http/making-requests).
- [Angular — HTTP testing](https://angular.dev/guide/http/testing).
- [Angular — Signals](https://angular.dev/guide/signals).

**Ghi nhớ:** trong NgRx Effect, hãy xác định **thời điểm cần đọc state** trước khi chọn operator. `withLatestFrom` subscribe nguồn phụ sớm; `concatLatestFrom` tạo selector khi action tới và phù hợp nhất với **Store selector đồng bộ**, đặc biệt selector theo payload action. **Không dùng nó để đợi HTTP**. Một snapshot đúng lúc action đến vẫn có thể **stale lúc response**, nên cần cancel theo event nghiệp vụ và bảo vệ reducer bằng `requestId`/`revision`/`scope`/`sessionGeneration`. Cách làm đúng là phối hợp operator, lifecycle, outcome metadata và kiểm thử — không trông cậy vào một chữ “latest” trong tên hàm.
