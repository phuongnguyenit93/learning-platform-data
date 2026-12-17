# Phân biệt dữ liệu canonical, optimistic state và dữ liệu đang đồng bộ

> **Chương:** Nhất quán dữ liệu  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Một ứng dụng cho thuê thiết bị hiển thị nút **Theo dõi đơn thuê**. Khi người dùng nhấn nút, giao diện cần phản hồi ngay, dù API có thể mất vài trăm mili giây mới xác nhận. Ta có thể tạm hiển thị nút ở trạng thái “Đang theo dõi”, nhưng nếu backend từ chối vì xung đột dữ liệu thì giao diện phải sửa lại. Vấn đề phát sinh khi ta ghi giá trị lạc quan này đè luôn lên bản dữ liệu đã được server xác nhận, rồi không còn biết phải hoàn nguyên về đâu.

Để tránh đó, cần phân biệt ba khái niệm:

1. **Canonical data:** bản dữ liệu đã được nguồn có thẩm quyền xác nhận, thường là snapshot mới nhất mà client **biết** từ server.
2. **Optimistic state:** ý định thay đổi đã được hiển thị **tạm thời** trước khi server xác nhận.
3. **Syncing/pending state:** thông tin một thao tác đang được gửi, đang thử lại, chờ xác nhận hoặc cần đối soát. Đây là **trạng thái vòng đời**, không đồng nghĩa dữ liệu hiển thị đã được lưu thành công.

Bài học kết hợp Angular Signals, NgRx Store, RxJS Effects và kiểm thử để giải thích cách giữ ba tầng đúng trách nhiệm: UI phản hồi nhanh, kết quả cũ không ghi đè kết quả mới, lỗi không bị biến thành “thành công”, còn client không tự nhận mình là nguồn sự thật cuối cùng khi nhiều người cùng sửa dữ liệu.

## 1. Trả lời nhanh: canonical, optimistic và syncing khác nhau ra sao?

| Khái niệm | Câu hỏi trả lời | Ví dụ nút theo dõi | Có chắc server đã lưu? |
| --- | --- | --- | --- |
| Canonical snapshot | “Server đã xác nhận điều gì **mà client biết gần nhất**?” | `watching=false, version=7` | Có tại thời điểm xác nhận; vẫn có thể lỗi thời |
| Optimistic overlay | “User muốn thấy điều gì **ngay bây giờ**?” | `desiredWatching=true` | **Chưa** |
| Pending/syncing metadata | “Thao tác nào đang chờ, thử lại hay cần xác minh?” | `opId=op-21, baseVersion=7` | **Chưa** |
| Effective/display value | “UI sẽ hiển thị gì từ canonical và overlay?” | `true` nếu overlay đang active | Phụ thuộc trạng thái; không phải canonical |
| Error/conflict state | “Có vấn đề gì khi cố đồng bộ?” | `CONFLICT, version lỗi thời` | Không xác nhận thao tác mới |

**Lưu ý chữ “canonical”:** Với hệ thống server-authoritative, snapshot trong browser là **bản gần nhất đã được server xác nhận mà client nhận được**. Nó không có nghĩa browser luôn biết trạng thái hiện tại của server ngay lúc này. Một người khác có thể vừa thay đổi dữ liệu, hoặc client có thể đang offline. Tính “canonical” trong Store là **quy ước về mức độ xác nhận**, không phải bảo đảm cập nhật thời gian thực.

### 1.1. Phép kết hợp dữ liệu hiển thị

Đối với một trường `watching` kiểu boolean:

```text
canonical.watching = false
pending.desiredWatching = true

visibleWatching = pending?.desiredWatching
               ?? canonical.watching
               = true

isSyncing = pending !== null
          = true
```

Đây là cách tính *optimistic overlay*. Nó **không cần** một bản sao writable của cả rental mang nhãn “optimisticRental”. Khi backend xác nhận, ta đưa response hợp lệ vào canonical rồi xóa overlay. Khi thất bại rõ ràng, ta xóa overlay và trở về giá trị canonical đã biết, đồng thời hiển thị lỗi.

### 1.2. Các trường hợp cần tách khỏi ba khái niệm trên

- **Draft chưa submit:** nội dung FormControl hoặc input người dùng đang gõ. Draft **không tự động** là optimistic mutation; nó chưa chắc đã được gửi đến server.
- **Server-side derived value:** giá cuối cùng, chính sách giảm giá, quyền truy cập hay trạng thái kho thực tế do backend tính. Không được tự xem dự đoán của client là canonical.
- **Cache data:** bản response đã lưu ở client để giảm GET; cache có TTL/version riêng, có thể đã stale.
- **Background refresh:** đang GET để đối soát, không nhất thiết đang gửi mutation.
- **Offline queue:** một hoặc nhiều lệnh chưa gửi; chúng chưa được server xác nhận dù UI có thể đã phản ánh ý định.

## 2. Vì sao trộn ba loại dữ liệu sẽ gây lỗi?

Xét một thiết kế dễ viết nhưng nguy hiểm:

```ts
// Anti-pattern: một field duy nhất vừa là server data,
// vừa là giá trị UI tạm thời, vừa là dấu hiệu sync.
interface BadWatchState {
  watching: boolean;
}

// User bấm -> lập tức sửa watching=true.
// HTTP 409 -> không còn snapshot watching=false
// để rollback đúng.
```

Người viết code phải nhớ giá trị cũ ở closure, một biến component khác hoặc localStorage. Nếu người dùng bấm tiếp, route đổi, hoặc GET refresh đến trong lúc PUT đang chờ, giá trị cũ đó có thể không còn phù hợp. Một boolean duy nhất cũng không nói được:

- UI đang hiển thị giá trị đã xác nhận hay chưa?
- Có request nào đang chờ không?
- Nếu lỗi, có nên hoàn nguyên hay chờ reconcile?
- Một response thuộc lần click nào?
- Bản server đang ở revision/version nào?

Một anti-pattern khác là lưu:

```ts
interface DuplicatedState {
  confirmedRental: Rental;
  optimisticRental: Rental;
  displayedRental: Rental;
  isSaving: boolean;
}
```

Khi cả ba object đều có thể ghi, application phải đồng bộ chúng thủ công và dễ xuất hiện trạng thái bất khả thi như `isSaving=false` nhưng `optimisticRental` vẫn khác `confirmedRental`. Nếu chỉ cần đổi một trường, lưu một **pending operation nhỏ** và dẫn xuất display từ canonical + pending sẽ ít mâu thuẫn hơn.

## 3. Sơ đồ trạng thái và vòng đời một thao tác

Với một mutation lạc quan **chỉ cho phép một yêu cầu đang chờ trên một entity**, vòng đời thường là:

```mermaid
stateDiagram-v2
    [*] --> NoData
    NoData --> Ready: server snapshot
    Ready --> Pending: user requests mutation
    Pending --> Ready: server success + canonical update
    Pending --> Failed: clear overlay + safe failure
    Failed --> Pending: retry/new operation
    Failed --> Ready: refresh/reconcile
    Ready --> Ready: newer server snapshot
```

Một action/state phù hợp:

```text
T0 Server xác nhận:
   canonical = { id:"R-105", watching:false, version:7 }
   pending = null
   UI hiển thị: false

T1 User bật theo dõi:
   canonical = { id:"R-105", watching:false, version:7 }
   pending = { opId:"op-21", desiredWatching:true, baseVersion:7 }
   UI hiển thị: true, nhãn "Đang đồng bộ"

T2a Server trả 200, version=8, watching=true:
   canonical = { id:"R-105", watching:true, version:8 }
   pending = null
   UI hiển thị: true, đã xác nhận

T2b Hoặc server trả xung đột 409:
   canonical vẫn là snapshot gần nhất đã biết
   pending = null
   error = CONFLICT
   UI quay về canonical, gợi ý tải lại bản server mới nhất
```

T2a và T2b là **hai nhánh độc lập**, không nối tiếp nhau. Không cộng dồn version hay trạng thái từ nhánh thành công sang nhánh thất bại.

### 3.1. “Đang đồng bộ” là metadata, không phải kết quả

Một biểu thức:

```ts
const isSyncing = computed(() => pending() !== null);
```

chỉ trả lời việc có một pending operation. Nó **không xác nhận** `visibleWatching()` đã được ghi lên server. Nếu UI cần trạng thái nhiều mức như `queuedOffline`, `sending`, `uncertain` hay `conflict`, nên mô hình hóa chúng tường minh; đừng gộp tất cả thành `isSaved=true/false` dễ hiểu sai.

## 4. Chọn optimistic hay pessimistic theo hậu quả

Không phải thao tác nào cũng phù hợp optimistic update:

| Thao tác | Chính sách thường thích hợp | Tại sao? |
| --- | --- | --- |
| Bật/tắt theo dõi một đơn | Có thể optimistic | Hậu quả nhỏ, dễ đưa UI về trạng thái đã xác nhận |
| Đổi nhãn hiển thị | Có thể optimistic | Có snapshot để reconcile, không ảnh hưởng tồn kho |
| Đổi bộ lọc/sort local | **Không phải server mutation** | Chỉ là state UI, không cần gọi API |
| Đặt giữ chỗ thiết bị cuối cùng | Thường cần server xác nhận | Tranh chấp tồn kho giữa nhiều người |
| Xác nhận thanh toán | **Không giả thành công trước xác nhận** | Độ tin cậy tài chính và idempotency cao |
| Duyệt quyền truy cập | Server-authoritative | UI không quyết định authorization |
| Tạo đơn hàng có số hiệu server cấp | Cần thiết kế optimistic ID và reconciliation riêng | Server có thể gán ID, giá, trạng thái khác |

**Nguyên tắc:** optimistic update nên phản ánh **ý định tạm thời**, không tuyên bố nghiệp vụ đã thành công. Ví dụ nút Theo dõi có thể đổi biểu tượng ngay nhưng vẫn hiển thị spinner/nhãn “Đang đồng bộ”; không hiển thị thông báo “Đã lưu trên server” khi request còn chờ.

### 4.1. Ba kiểu phản hồi thường gặp

1. **Pessimistic:** giữ UI ở canonical cho đến response thành công. Đơn giản nhất, phù hợp tác vụ quan trọng.
2. **Optimistic + rollback:** hiển thị overlay ngay; nếu lỗi được xác nhận, xóa overlay và hiển thị lỗi.
3. **Optimistic + reconciliation:** ngoài rollback còn biết server có version/giá trị mới, tải lại hoặc merge theo quy tắc nghiệp vụ. Cần thiết nếu đa người dùng, offline hoặc concurrent edits.

Chọn chính sách một cách có ý thức, không thêm optimistic vào mọi request chỉ vì muốn giao diện “nhanh”.

## 5. Hợp đồng dữ liệu: phiên bản và định danh thao tác

Ví dụ server trả snapshot:

```json
{
  "id": "R-105",
  "watching": false,
  "version": 7
}
```

Một yêu cầu cập nhật mang thông tin:

```json
{
  "watching": true,
  "expectedVersion": 7,
  "clientMutationId": "op-21"
}
```

Backend ví dụ **được giả định** hỗ trợ:

- **Atomic compare-and-set:** chỉ áp dụng mutation nếu version hiện hành khớp `expectedVersion`; nếu không, trả lỗi conflict theo contract.
- **Version mới sau ghi:** trả entity đã xác nhận, ví dụ `version=8`.
- **Idempotency theo clientMutationId:** nếu client gửi lại cùng một thao tác vì không biết response trước có về hay không, server nhận diện để không thực hiện tác dụng ghi trùng. Đây là **hành vi phải được server triển khai**, không tự tồn tại chỉ vì client thêm trường vào JSON.
- **Authorization:** server xác minh tài khoản hiện hành có quyền theo dõi/chỉnh sửa đơn tương ứng.

Nếu API dùng ETag và `If-Match` thay vì một `expectedVersion` trong body, phải tuân theo semantics ETag: `If-Match` không phải nơi đặt tùy ý một số version trần. HTTP `412 Precondition Failed` thường dùng khi `If-Match` không khớp; API có thể dùng `409 Conflict` cho xung đột nghiệp vụ. **Chọn mã theo hợp đồng backend, không áp đặt mọi conflict là 409.**

### 5.1. Vì sao cần hai khóa: opId và version?

| Trường | Giải quyết điều gì? | Không tự giải quyết |
| --- | --- | --- |
| `opId` | Kết quả này thuộc thao tác UI nào? | Không bảo đảm dữ liệu server mới nhất |
| `baseVersion` | Người dùng sửa dựa trên snapshot nào? | Không tự hủy request cũ |
| `server.version` | Thứ tự phiên bản đã xác nhận | Không tự xác minh quyền hoặc tính hợp lệ |
| `clientMutationId` server biết | Có thể dedup một thao tác lặp | Chỉ hữu ích nếu backend thực thi idempotency |

**Một operation ID không thay thế version.** Hai người cùng sửa một entity có thể dùng hai ID hoàn toàn khác nhau; nếu backend không kiểm version hoặc ràng buộc nghiệp vụ, cập nhật sau có thể âm thầm ghi đè cập nhật trước (*lost update*).

## 6. State mẫu: chỉ giữ canonical và pending overlay

Ta mô hình hóa **một đơn thuê đang được xem**. Điều này giúp quan sát trạng thái rõ ràng; mở rộng cho danh sách nhiều entity sẽ xét ở phần sau.

```ts
// watch.models.ts
export interface WatchItem {
  readonly id: string;
  readonly watching: boolean;
  readonly version: number;
}

export interface PendingWatchChange {
  readonly opId: string;
  readonly rentalId: string;
  readonly desiredWatching: boolean;
  readonly baseVersion: number;
}

export type WatchFailureCode =
  | 'NETWORK_UNCERTAIN'
  | 'CONFLICT'
  | 'FORBIDDEN'
  | 'VALIDATION'
  | 'INVALID_RESPONSE'
  | 'SERVER'
  | 'UNKNOWN';

export interface WatchFailure {
  readonly code: WatchFailureCode;
  readonly message: string;
  readonly httpStatus: number | null;
}

export interface WatchState {
  readonly canonical: WatchItem | null;
  readonly pending: PendingWatchChange | null;
  readonly failure: WatchFailure | null;
}

export const initialWatchState: WatchState = {
  canonical: null,
  pending: null,
  failure: null
};
```

Tại sao không có `optimisticItem`, `visibleItem` hoặc `isSyncing` trong state?

- `canonical` đã là dữ liệu xác nhận.
- `pending` chỉ chứa **delta/ý định** cộng với metadata cần cho request.
- `visibleWatching` có thể suy ra từ hai nguồn trên.
- `isSyncing` có thể suy ra bằng `pending !== null`.
- `failure` là dữ liệu về lần lỗi đã xảy ra, **không thể suy ra từ canonical** nên được giữ riêng.

Việc tối thiểu hóa writable state giảm tổ hợp trạng thái sai. Nếu bài toán phức tạp hơn có offline queue, `pending` có thể trở thành danh sách thao tác có trạng thái rõ; khi đó cần luật rebase/replay thay vì coi mọi pending đơn giản như một boolean.

### 6.1. Những bất biến cần giữ

1. Nếu `pending !== null`, nó phải gắn với một `canonical.id` hợp lệ của cùng item trong ví dụ.
2. Một lượt ghi có `opId` duy nhất trong phạm vi những thao tác có thể tranh chấp cùng Store.
3. Khi gửi, `baseVersion` lấy từ canonical tại **lúc bắt đầu thao tác**, không đọc lại version tùy tiện khi HTTP về.
4. Một success/failure chỉ được áp dụng nếu `opId` trùng pending hiện hành.
5. Canonical chỉ nhận dữ liệu đã được nguồn có thẩm quyền xác nhận và đã được validate; không lấy `desiredWatching` tự gán thành canonical trước response.
6. Version của canonical cho cùng một entity không bị giảm vì một response chậm, nếu backend cung cấp revision đơn điệu trên cùng hệ quy chiếu.
7. Khi pending được giải quyết, UI dựa lại vào canonical hoặc snapshot server mới hơn.

Các điều kiện trên là **invariant kiến trúc** có thể test được, không chỉ là quy ước tên.

## 7. Actions: ý định, thành công, thất bại và snapshot server

```ts
// watch.actions.ts
import { createAction, props } from '@ngrx/store';
import {
  WatchItem, WatchFailure
} from './watch.models';

export const watchSnapshotReceived = createAction(
  '[Rental API] Watch Snapshot Received',
  props<{ item: WatchItem }>()
);

export const watchChangeRequested = createAction(
  '[Rental Detail] Watch Change Requested',
  props<{
    opId: string;
    desiredWatching: boolean;
  }>()
);

export const watchChangeSucceeded = createAction(
  '[Rental API] Watch Change Succeeded',
  props<{
    opId: string;
    item: WatchItem;
  }>()
);

export const watchChangeFailed = createAction(
  '[Rental API] Watch Change Failed',
  props<{
    opId: string;
    failure: WatchFailure;
  }>()
);
```

`watchSnapshotReceived` dùng khi GET, refresh hoặc push update cung cấp snapshot server đã xác thực. Trong ứng dụng thật, phải xác định **nguồn snapshot có được phép cập nhật canonical khi pending đang chờ hay không**, cùng chính sách version. Ở ví dụ này, snapshot revision cao hơn được giữ, còn overlay vẫn tồn tại cho tới khi thao tác hiện hành hoàn tất.

`watchChangeRequested` cố ý **không** mang toàn bộ bản object. State đã chứa ID và version được xác nhận; reducer sẽ ghi một bản pending có các trường cần thiết. Effect chỉ gửi API nếu reducer **đã chấp nhận** thao tác đó.

### Vì sao không dùng event “click” như bằng chứng thành công?

`Watch Change Requested` chỉ nói rằng một user đã đề nghị thay đổi. Nó chưa nói server có đồng ý hay không. `Watch Change Succeeded` chỉ được phát sau khi API trả phản hồi thành công **và decoder xác thực** nội dung response. Tránh đặt action dạng `Watch Updated` ngay khi người dùng click nếu action đó có nghĩa “server đã ghi thành công”.

## 8. Reducer: canonical chỉ thay đổi khi nhận dữ kiện đã xác nhận

Reducer dưới đây hỗ trợ một pending operation tại một thời điểm cho **một entity**. Một request thứ hai khi pending vẫn tồn tại sẽ **không được chấp nhận**, không lặng lẽ ghi đè pending thứ nhất.

```ts
// watch.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  initialWatchState, WatchState
} from './watch.models';
import {
  watchSnapshotReceived,
  watchChangeRequested,
  watchChangeSucceeded,
  watchChangeFailed
} from './watch.actions';

export const watchReducer = createReducer(
  initialWatchState,

  on(watchSnapshotReceived, (state, { item }): WatchState => {
    const old = state.canonical;
    // Trong ví dụ này một feature chỉ theo dõi một rental.
    if (old !== null && old.id !== item.id) return state;
    if (old !== null && item.version < old.version) return state;

    return {
      ...state,
      canonical: { ...item },
      // Snapshot tải lại thành công giúp gỡ lỗi cần đối soát.
      failure: state.pending === null ? null : state.failure
    };
  }),

  on(watchChangeRequested,
    (state, { opId, desiredWatching }): WatchState => {
      const item = state.canonical;
      if (item === null ||
          state.pending !== null ||
          item.watching === desiredWatching) {
        return state; // Không chấp nhận thao tác trùng/không hợp lệ.
      }

      return {
        ...state,
        pending: {
          opId,
          rentalId: item.id,
          desiredWatching,
          baseVersion: item.version
        },
        failure: null
      };
    }
  ),

  on(watchChangeSucceeded, (state, { opId, item }): WatchState => {
    const pending = state.pending;
    if (pending === null || pending.opId !== opId) {
      return state; // Kết quả của thao tác lỗi thời.
    }

    if (item.id !== pending.rentalId) {
      // Response sai entity: không chuyển canonical sang entity lạ.
      return {
        ...state,
        pending: null,
        failure: {
          code: 'INVALID_RESPONSE',
          httpStatus: null,
          message: 'Phản hồi của máy chủ không khớp đơn thuê.'
        }
      };
    }

    const current = state.canonical;
    const canonical =
      current === null || item.version >= current.version
        ? { ...item }
        : current;

    return {
      ...state,
      canonical,
      pending: null,
      failure: null
    };
  }),

  on(watchChangeFailed, (state, { opId, failure }): WatchState => {
    if (state.pending?.opId !== opId) {
      return state; // Lỗi cũ không được phá một request mới.
    }

    return {
      ...state,
      pending: null,
      failure: { ...failure }
    };
  })
);
```

**Ý nghĩa của mã:**

- Khi `Requested` được chấp nhận, chỉ `pending` thay đổi. Canonical vẫn là bản server-confirmed ban đầu.
- Khi `Succeeded` đúng ID/version, canonical nhận response server. Server có thể trả giá trị được chuẩn hóa **khác** dự đoán; dùng **response**, không dùng ý định cũ để ghi canonical.
- Khi `Failed` đúng opId, overlay được xóa; UI sẽ hiển thị lại canonical. Lỗi được lưu dưới dạng code/message an toàn.
- Nếu snapshot revision cao hơn tới trong lúc pending, một success revision thấp hơn **không được ghi lùi** canonical.
- Nếu result cũ có opId khác, reducer trả lại state cũ, không tạo state mới không cần thiết.

### 8.1. Một giới hạn của mô hình tối giản

Ví dụ không có queue thao tác thứ hai, không có nhiều entity trong một Store và không có trạng thái “kết quả chưa xác định”. Với HTTP mất kết nối, server có thể đã áp dụng PUT nhưng response không về. Reducer chuyển về snapshot canonical **gần nhất client biết**, nhưng không được tuyên bố “server chắc chắn chưa lưu”. Đó là lý do mã lỗi `NETWORK_UNCERTAIN` và bước reconcile ở phần 16 rất quan trọng.

### 8.2. Tại sao reducer không tạo opId hoặc đọc thời gian?

`Date.now()`/`Math.random()` trong reducer làm phép chuyển state không xác định theo input, gây khó test/replay. Tạo opId ở façade/component/ID service có owner; đưa opId vào action. Tương tự, `server.version` đến từ response, không được reducer tự tăng rồi gọi đó là phiên bản đã được server xác nhận.

## 9. Selectors: hiển thị optimistic nhưng vẫn biết confirmed value

```ts
// watch.selectors.ts
import {
  createFeatureSelector, createSelector
} from '@ngrx/store';
import { WatchState, WatchFailure } from './watch.models';

export const selectWatchState =
  createFeatureSelector<WatchState>('watch');

export const selectCanonicalWatchItem = createSelector(
  selectWatchState,
  state => state.canonical
);

export const selectPendingWatchChange = createSelector(
  selectWatchState,
  state => state.pending
);

export const selectWatchFailure = createSelector(
  selectWatchState,
  state => state.failure
);

export interface WatchVm {
  readonly rentalId: string;
  readonly confirmedWatching: boolean;
  readonly displayedWatching: boolean;
  readonly isSyncing: boolean;
  readonly confirmedVersion: number;
  readonly failure: WatchFailure | null;
}

export const selectWatchVm = createSelector(
  selectWatchState,
  (state): WatchVm | null => {
    const item = state.canonical;
    if (item === null) return null;

    return {
      rentalId: item.id,
      confirmedWatching: item.watching,
      displayedWatching:
        state.pending?.desiredWatching ?? item.watching,
      isSyncing: state.pending !== null,
      confirmedVersion: item.version,
      failure: state.failure
    };
  }
);
```

Selector chỉ đọc state; nó không gọi HTTP, không tự dispatch retry và không gán optimistic value vào canonical. Component có thể dùng `store.select(selectWatchVm)` với `AsyncPipe` hoặc `store.selectSignal(selectWatchVm)` với Angular Signals nếu phiên bản NgRx đang dùng hỗ trợ.

### 9.1. Tính hiển thị không phải là nghiệp vụ đã hoàn tất

Khi pending:

```text
confirmedWatching = false
displayedWatching = true
isSyncing = true
confirmedVersion = 7
```

Khi response thành công:

```text
confirmedWatching = true
displayedWatching = true
isSyncing = false
confirmedVersion = 8
```

Khi server từ chối:

```text
confirmedWatching = false
displayedWatching = false
isSyncing = false
failure = CONFLICT
```

Tách hai trường `confirmedWatching/displayedWatching` trong **view model** giúp template thể hiện đúng nhãn và cảnh báo, nhưng không phải hai bản writable source state.

## 10. API adapter: không tin raw JSON và không tự tạo “thành công”

Ta giả định server hỗ trợ endpoint:

```text
PUT /api/rentals/R-105/watch
Body: { watching:true, expectedVersion:7, clientMutationId:"op-21" }
Success: { id:"R-105", watching:true, version:8 }
Conflict: HTTP 409 hoặc 412 theo contract
```

Mã adapter sau dùng `HttpClient.get<unknown>`/`put<unknown>` để nhấn mạnh JSON runtime phải được kiểm tra, ngay cả khi TypeScript đã có generic.

```ts
// watch.api.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { map, Observable } from 'rxjs';
import { WatchItem } from './watch.models';

export class InvalidWatchResponseError extends Error {
  constructor() {
    super('Watch response does not match contract');
  }
}

function decodeWatchItem(
  raw: unknown,
  expectedId: string
): WatchItem {
  if (raw === null ||
      typeof raw !== 'object' ||
      Array.isArray(raw)) {
    throw new InvalidWatchResponseError();
  }

  const item = raw as Record<string, unknown>;
  if (item['id'] !== expectedId ||
      typeof item['watching'] !== 'boolean' ||
      typeof item['version'] !== 'number' ||
      !Number.isSafeInteger(item['version']) ||
      item['version'] < 0) {
    throw new InvalidWatchResponseError();
  }

  return {
    id: expectedId,
    watching: item['watching'],
    version: item['version']
  };
}

@Injectable({ providedIn: 'root' })
export class WatchApi {
  private readonly http = inject(HttpClient);

  setWatching(
    rentalId: string,
    desiredWatching: boolean,
    baseVersion: number,
    opId: string
  ): Observable<WatchItem> {
    const url = '/api/rentals/' +
      encodeURIComponent(rentalId) + '/watch';

    return this.http.put<unknown>(url, {
      watching: desiredWatching,
      expectedVersion: baseVersion,
      clientMutationId: opId
    }).pipe(map(raw => decodeWatchItem(raw, rentalId)));
  }
}
```

Ví dụ chỉ định nghĩa **PUT mutation**. Một GET ban đầu có thể tải snapshot rồi dispatch `watchSnapshotReceived({ item })`; loader cụ thể không cần thiết để giải thích optimistic write nhưng phải có owner ở ứng dụng thực tế. Nếu đổi route từ rental A sang B, feature đơn-entity phải reset hoặc thay instance; reducer hiện tại cố ý **không nhận** snapshot khác ID để không vô tình trộn entity giữa hai route.

### 10.1. Decoder bảo vệ điều gì?

- Server không được trả `watching: "true"` kiểu string rồi bị tin là boolean.
- Response không được đổi từ rental R-105 sang ID khác.
- Version phải là số nguyên không âm trong hợp đồng minh họa.
- Action Succeeded chỉ mang một object thuần, nhỏ và có kiểu.

**Decoder không thay thế backend validation**: server vẫn phải kiểm quyền, áp dụng compare-and-set, không cho client tự tăng version hoặc ghi dữ liệu thuộc người khác.

## 11. Chuẩn hóa lỗi thành dữ liệu an toàn

Đừng dispatch trực tiếp nguyên `HttpErrorResponse` vào Store hoặc hiện `error.message` thô cho người dùng. Nó có thể chứa thông tin kỹ thuật, không phù hợp với UI hoặc không serializable theo quy ước dự án.

```ts
// watch.failure.ts
import { HttpErrorResponse } from '@angular/common/http';
import { WatchFailure } from './watch.models';
import {
  InvalidWatchResponseError
} from './watch.api';

export function toWatchFailure(error: unknown): WatchFailure {
  if (error instanceof InvalidWatchResponseError) {
    return {
      code: 'INVALID_RESPONSE',
      httpStatus: null,
      message: 'Máy chủ trả dữ liệu chưa hợp lệ.'
    };
  }

  if (!(error instanceof HttpErrorResponse)) {
    return {
      code: 'UNKNOWN',
      httpStatus: null,
      message: 'Không thể xác nhận thay đổi.'
    };
  }

  if (error.status === 0) {
    return {
      code: 'NETWORK_UNCERTAIN',
      httpStatus: 0,
      message: 'Mất kết nối; cần xác minh trạng thái mới nhất.'
    };
  }

  if (error.status === 409 || error.status === 412) {
    return {
      code: 'CONFLICT',
      httpStatus: error.status,
      message: 'Dữ liệu đã thay đổi. Hãy tải lại trước khi sửa.'
    };
  }

  if (error.status === 401 || error.status === 403) {
    return {
      code: 'FORBIDDEN',
      httpStatus: error.status,
      message: 'Bạn không có quyền thực hiện thay đổi.'
    };
  }

  if (error.status === 400 || error.status === 422) {
    return {
      code: 'VALIDATION',
      httpStatus: error.status,
      message: 'Thay đổi không hợp lệ.'
    };
  }

  return {
    code: 'SERVER',
    httpStatus: error.status,
    message: 'Máy chủ chưa xác nhận thay đổi.'
  };
}
```

Lỗi `NETWORK_UNCERTAIN` không tương đương “server chắc chắn chưa xử lý”. Nếu response bị mất sau khi server commit, client không biết kết quả. Cách đúng là **reconcile** bằng GET hoặc retry có idempotency key **đã được server hỗ trợ**, không mặc định gửi một mutation mới có thể gây tác dụng phụ trùng.

Nếu hợp đồng API trả mã xung đột riêng khác 409/412, hãy map theo contract thực, không suy mã lỗi chỉ từ bài học.

## 12. Effect: chỉ gửi request đã được reducer chấp nhận

Đây là một chi tiết dễ bỏ qua khi kết hợp optimistic reducer và NgRx Effects. Reducer có thể **bỏ qua** một action `watchChangeRequested` vì đang có pending. Tuy nhiên, **action đó vẫn đi qua Actions stream**. Nếu Effect chỉ viết `ofType(watchChangeRequested) → api.setWatching(...)` thì request bị từ chối ở reducer **vẫn có thể được gửi tới server**.

Ta cần bảo đảm:

1. Reducer nhận action, quyết định có tạo pending cho opId đó hay không.
2. Effect đọc state đã reduce và chỉ gửi HTTP khi pending opId **khớp** action.
3. Một entity trong ví dụ chỉ có **một PUT đang chạy**; click tiếp khi pending không được biến thành GET/PUT mới.
4. Kết quả thành công/thất bại luôn mang lại opId để reducer biết nó thuộc thao tác nào.

Tài liệu NgRx mô tả `Actions` của Effects là stream các action **sau khi state đã được reduce**. Điều này cho phép Effect đối chiếu pending vừa được tạo bởi reducer. Ở đây dùng `withLatestFrom()` của RxJS để ghép state hiện hành; khi ứng dụng dùng `concatLatestFrom()` của NgRx, phải xác minh import/signature theo version đang cài.

```ts
// watch.effects.ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { Store } from '@ngrx/store';
import {
  catchError,
  defer,
  exhaustMap,
  filter,
  map,
  of,
  withLatestFrom
} from 'rxjs';
import { WatchApi } from './watch.api';
import {
  watchChangeRequested,
  watchChangeSucceeded,
  watchChangeFailed
} from './watch.actions';
import { selectWatchState } from './watch.selectors';
import { toWatchFailure } from './watch.failure';

@Injectable()
export class WatchEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly api = inject(WatchApi);

  readonly persist$ = createEffect(() =>
    this.actions$.pipe(
      ofType(watchChangeRequested),

      // Actions được quan sát sau reducer; xem pending vừa được
      // chấp nhận thay vì gửi mọi Requested một cách mù quáng.
      withLatestFrom(this.store.select(selectWatchState)),
      filter(([action, state]) =>
        state.pending?.opId === action.opId
      ),

      // Mô hình demo có MỘT item và MỘT pending mutation.
      exhaustMap(([_action, state]) => {
        const pending = state.pending!;

        return defer(() =>
          this.api.setWatching(
            pending.rentalId,
            pending.desiredWatching,
            pending.baseVersion,
            pending.opId
          )
        ).pipe(
          map(item =>
            watchChangeSucceeded({
              opId: pending.opId,
              item
            })
          ),
          catchError((error: unknown) =>
            of(watchChangeFailed({
              opId: pending.opId,
              failure: toWatchFailure(error)
            }))
          )
        );
      })
    )
  );
}
```

**Tại sao dùng `exhaustMap`, không phải `switchMap`?**

- `exhaustMap` bỏ trigger mới trong khi inner Observable đang hoạt động. Nó phù hợp với **demo một entity, không cho ghi chồng**, phối hợp với điều kiện reducer chỉ một pending.
- `switchMap` unsubscribe PUT trước khi bắt đầu PUT sau. Tuy nhiên, **unsubscribe không đảm bảo server đã hủy mutation**: request trước có thể được backend hoàn tất và ghi dữ liệu. Vì vậy không dùng `switchMap` cho mutation chỉ vì muốn “latest wins”.
- `concatMap` sẽ xếp hàng ý định, nhưng trong bài này reducer **không cho phép** pending thứ hai. Nếu cần queue, phải mô hình hóa hàng đợi và baseVersion/rebase tương ứng trước khi đổi operator.
- `mergeMap` cho phép nhiều request cùng lúc. Hợp lý cho **những entity độc lập**, nhưng phải có pending/version guard theo **từng entity**, không dùng một pending chung rồi cho chúng chạy song song.

**Chú ý với `exhaustMap` toàn Effect:** Nếu tính năng quản lý nhiều rental, một PUT chờ của R-105 sẽ khiến Effect global bỏ cả mutation R-106. Phải thiết kế concurrency theo khóa entity hoặc per-entity store/queue. Không sao chép nguyên cách chọn toán tử này cho một tập lớn rồi kết luận đã hỗ trợ cập nhật song song.

### 12.1. Vì sao có `defer()` và `catchError()` ở inner stream?

`defer()` trì hoãn lời gọi adapter cho tới khi inner Observable được subscribe và đưa cả exception đồng bộ từ adapter vào error channel. `catchError()` đặt **bên trong** `exhaustMap` để:

1. Tạo action Failed có correlation và lỗi an toàn.
2. Kết thúc đúng **một** thao tác lỗi.
3. Để Effect tiếp tục nghe những thao tác mới sau đó.

Nếu đặt `catchError()` ngoài toàn pipeline rồi trả `of(Failed)`, luồng Effect có thể complete sau lỗi đầu. Nếu trả `EMPTY` mà không cập nhật error state, UI có thể kẹt ở pending mãi.

### 12.2. Tại sao không dispatch bên trong `tap()`?

Khi dùng `createEffect()` mặc định, NgRx dispatch **action mà Observable Effect phát ra**. Ở đây chỉ cần `map(...)` và `catchError(... of(Failed))`. Không vừa gọi `store.dispatch(Succeeded)` trong `tap()`, vừa return action `Succeeded` ở `map()`, vì có thể phát hai success cho cùng thao tác.

### 12.3. Guard theo state không thay thế idempotency backend

Nếu cùng `opId` bị dispatch trùng trong lúc request trước vẫn chờ, `exhaustMap` bỏ trigger sau. Nhưng **client không thể bảo đảm exactly-once processing ở backend** trong các tình huống reconnect, refresh hoặc app restart. Backend phải định nghĩa idempotency hoặc ràng buộc version; không dùng `exhaustMap` như một lời hứa giao dịch phân tán.

## 13. Đăng ký Store/Effects và component Angular

Đối với ví dụ NgRx Store độc lập (không phải ComponentStore/SignalStore), root standalone có thể cấu hình:

```ts
// app.config.ts
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { watchReducer } from './watch.reducer';
import { WatchEffects } from './watch.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore({ watch: watchReducer }),
    provideEffects(WatchEffects)
  ]
};
```

Khi ứng dụng đã có root Store, đăng ký feature ở scope thích hợp; không tạo hai root Store. Đảm bảo Effect chỉ được đăng ký một lần trong phạm vi cần dùng. Ví dụ dùng một `watch` feature toàn ứng dụng nhưng **chỉ một rental hiện hành**; nếu route thay đổi, phải thiết kế reset/load identity rõ trước khi render entity khác.

### 13.1. Component hiển thị optimistic value và nhãn chưa đồng bộ

```ts
// rental-watch.component.ts
import { Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { watchChangeRequested } from './watch.actions';
import {
  selectWatchVm, WatchVm
} from './watch.selectors';

@Component({
  selector: 'app-rental-watch',
  standalone: true,
  template: `
    @if (vm(); as view) {
      <p>Đơn: {{ view.rentalId }}</p>

      <button
        type="button"
        [disabled]="
          view.isSyncing ||
          view.failure?.code === 'CONFLICT' ||
          view.failure?.code === 'NETWORK_UNCERTAIN'
        "
        (click)="toggle(view)">
        {{ view.displayedWatching ? 'Bỏ theo dõi' : 'Theo dõi' }}
      </button>

      @if (view.isSyncing) {
        <p role="status">Đang đồng bộ với máy chủ...</p>
      } @else {
        <p>
          Server đã xác nhận:
          {{ view.confirmedWatching ? 'Theo dõi' : 'Chưa theo dõi' }}
        </p>
      }

      @if (view.failure; as failure) {
        <p role="alert">{{ failure.message }}</p>
        @if (failure.code === 'CONFLICT' ||
             failure.code === 'NETWORK_UNCERTAIN') {
          <p>Tải lại dữ liệu server trước khi thao tác tiếp.</p>
        }
      }
    } @else {
      <p>Chưa có snapshot đơn thuê từ máy chủ.</p>
    }
  `
})
export class RentalWatchComponent {
  private readonly store = inject(Store);
  private seq = 0;
  readonly vm = this.store.selectSignal(selectWatchVm);

  toggle(view: WatchVm): void {
    if (view.isSyncing ||
        view.failure?.code === 'CONFLICT' ||
        view.failure?.code === 'NETWORK_UNCERTAIN') {
      return;
    }

    // ID minh họa dành cho một owner trong một vòng đời.
    const opId = 'watch-demo-' + ++this.seq;
    this.store.dispatch(watchChangeRequested({
      opId,
      desiredWatching: !view.displayedWatching
    }));
  }
}
```

Mã component đơn giản cố ý sử dụng counter cục bộ: chỉ hợp lệ cho **một owner/demo trong một phiên đang chạy**. Nếu nhiều components, tab hoặc tiến trình cùng ghi, cần một **OperationId service** có tính duy nhất trong phạm vi backend idempotency yêu cầu (thường là UUID), và phải dùng **cùng ID khi retry cùng một thao tác chưa rõ kết quả**. Không tạo opId trong reducer.

**Quan trọng:** Khi xảy ra `CONFLICT` hoặc `NETWORK_UNCERTAIN`, component khóa nút và yêu cầu reload để đối soát. Mã ví dụ chưa triển khai GET loader; ứng dụng thực cần action/facade GET snapshot và dispatch `watchSnapshotReceived` sau khi adapter xác thực response. Reducer hiện tại gỡ lỗi khi nhận snapshot hợp lệ không cũ hơn và không có pending. Đừng bỏ cảnh báo rồi cho click tiếp với baseVersion đã nghi ngờ lỗi thời.

### 13.2. Giao diện “đã lưu” không được dựa vào displayed value

`displayedWatching=true` chỉ là giá trị UI. Điều kiện xác nhận là `isSyncing=false`, không có failure liên quan và canonical phản ánh response server mới nhất đã biết. Với API trả object đã được chuẩn hóa, canonical có thể khác optimistic value (ví dụ backend không chấp nhận một lựa chọn theo business rules). **Tin response hợp lệ hơn dự đoán của client.**

## 14. Kiểm thử reducer: snapshot không bị optimistic update ghi đè

Test reducer là cách nhanh nhất chứng minh canonical và overlay không bị trộn. Các test sau sử dụng Jasmine và chỉ cần các hàm thuần NgRx.

```ts
// watch.reducer.spec.ts
import {
  watchReducer
} from './watch.reducer';
import {
  initialWatchState, WatchItem
} from './watch.models';
import {
  watchSnapshotReceived,
  watchChangeRequested,
  watchChangeSucceeded,
  watchChangeFailed
} from './watch.actions';
import {
  selectWatchVm
} from './watch.selectors';

const serverV7: WatchItem = Object.freeze({
  id: 'R-105',
  watching: false,
  version: 7
});

function loadedState() {
  return watchReducer(
    initialWatchState,
    watchSnapshotReceived({ item: serverV7 })
  );
}

function begin(opId = 'op-21') {
  return watchReducer(
    loadedState(),
    watchChangeRequested({
      opId,
      desiredWatching: true
    })
  );
}

describe('Watch reducer - canonical vs optimistic', () => {
  it('không ghi optimistic value vào canonical', () => {
    const before = loadedState();
    const pending = watchReducer(before, watchChangeRequested({
      opId: 'op-21',
      desiredWatching: true
    }));

    expect(pending.canonical?.watching).toBe(false);
    expect(pending.canonical?.version).toBe(7);
    expect(pending.pending).toEqual({
      opId: 'op-21',
      rentalId: 'R-105',
      desiredWatching: true,
      baseVersion: 7
    });

    const view = selectWatchVm({ watch: pending });
    expect(view?.confirmedWatching).toBe(false);
    expect(view?.displayedWatching).toBe(true);
    expect(view?.isSyncing).toBe(true);
  });

  it('success chuyển snapshot server vào canonical', () => {
    const result = watchReducer(
      begin(),
      watchChangeSucceeded({
        opId: 'op-21',
        item: {
          id: 'R-105',
          watching: true,
          version: 8
        }
      })
    );

    expect(result.canonical?.watching).toBe(true);
    expect(result.canonical?.version).toBe(8);
    expect(result.pending).toBeNull();
    expect(result.failure).toBeNull();
  });

  it('thất bại xóa overlay, giữ canonical gần nhất', () => {
    const result = watchReducer(
      begin(),
      watchChangeFailed({
        opId: 'op-21',
        failure: {
          code: 'CONFLICT',
          httpStatus: 409,
          message: 'Dữ liệu đã thay đổi.'
        }
      })
    );

    expect(result.canonical?.watching).toBe(false);
    expect(result.pending).toBeNull();
    expect(result.failure?.code).toBe('CONFLICT');
    expect(selectWatchVm({ watch: result })?.displayedWatching)
      .toBe(false);
  });

  it('bỏ result có opId khác request hiện hành', () => {
    const current = begin('op-22');
    const oldSuccess = watchChangeSucceeded({
      opId: 'op-21',
      item: { id: 'R-105', watching: true, version: 8 }
    });
    const oldFailure = watchChangeFailed({
      opId: 'op-21',
      failure: {
        code: 'SERVER', httpStatus: 503,
        message: 'Lỗi server.'
      }
    });

    expect(watchReducer(current, oldSuccess)).toBe(current);
    expect(watchReducer(current, oldFailure)).toBe(current);
  });

  it('không chấp nhận request thứ hai khi đang pending', () => {
    const first = begin('op-21');
    const second = watchReducer(
      first,
      watchChangeRequested({
        opId: 'op-22',
        desiredWatching: false
      })
    );

    expect(second).toBe(first);
    expect(second.pending?.opId).toBe('op-21');
  });

  it('không ghi lùi canonical khi snapshot mới đã có', () => {
    const pending = begin('op-21');
    const withNewSnapshot = watchReducer(
      pending,
      watchSnapshotReceived({
        item: { id: 'R-105', watching: false, version: 9 }
      })
    );

    const oldAck = watchReducer(
      withNewSnapshot,
      watchChangeSucceeded({
        opId: 'op-21',
        item: { id: 'R-105', watching: true, version: 8 }
      })
    );

    expect(oldAck.canonical?.version).toBe(9);
    expect(oldAck.canonical?.watching).toBe(false);
    expect(oldAck.pending).toBeNull();
  });

  it('load snapshot giúp kết thúc cảnh báo conflict', () => {
    const conflicted = watchReducer(
      begin(),
      watchChangeFailed({
        opId: 'op-21',
        failure: {
          code: 'CONFLICT', httpStatus: 409,
          message: 'Dữ liệu đã thay đổi.'
        }
      })
    );
    const refreshed = watchReducer(
      conflicted,
      watchSnapshotReceived({
        item: { id: 'R-105', watching: true, version: 9 }
      })
    );

    expect(refreshed.failure).toBeNull();
    expect(refreshed.canonical?.version).toBe(9);
    expect(refreshed.canonical?.watching).toBe(true);
  });
});
```

Những test này không dùng HTTP và không cần Angular TestBed. Chúng chứng minh **bất biến dữ liệu**: optimistic update không ghi thẳng canonical, response chỉ được nhận khi correlation đúng, snapshot mới hơn không bị response cũ làm giảm version, và server-confirmed value là nguồn hiển thị khi pending kết thúc.

### 14.1. Điều gì test này chưa chứng minh?

Test reducer không tự chứng minh Effect có gửi PUT đúng request, không tự chứng minh backend hỗ trợ atomic version check, không kiểm tra mutation bị gửi hai lần từ một action reducer đã bỏ. Các nội dung đó cần test Effect/HTTP và contract API.

### 14.2. Vì sao không assert “sau Failed server chắc chắn trở về false”?

Test có thể assert **canonical trong client** vẫn là `false` và overlay được xóa. Nhưng với lỗi mạng, backend có thể đã ghi `true`. Cần phân biệt **kết quả reducer trong browser** với **sự thật server**; muốn kết luận về server, phải thực hiện GET đối soát hoặc nhận response xác nhận theo giao thức.

## 15. Kiểm thử tích hợp: chỉ mutation đã được chấp nhận mới phát PUT

NgRx Store, Effects và Angular HTTP testing có thể được cấu hình cùng nhau để kiểm chứng từ action cho tới request và lại về state.

```ts
// watch.integration.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { provideEffects } from '@ngrx/effects';
import { provideStore, Store } from '@ngrx/store';
import { WatchApi } from './watch.api';
import { WatchEffects } from './watch.effects';
import { watchReducer } from './watch.reducer';
import {
  watchSnapshotReceived,
  watchChangeRequested
} from './watch.actions';
import { selectWatchVm } from './watch.selectors';

describe('Watch consistency - Store + Effects + HTTP', () => {
  let store: Store;
  let httpMock: HttpTestingController;

  const url = '/api/rentals/R-105/watch';

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        WatchApi,
        provideStore({ watch: watchReducer }),
        provideEffects(WatchEffects)
      ]
    });

    store = TestBed.inject(Store);
    httpMock = TestBed.inject(HttpTestingController);
    store.dispatch(watchSnapshotReceived({
      item: { id: 'R-105', watching: false, version: 7 }
    }));
  });

  afterEach(() => httpMock.verify());

  it('optimistic UI trước HTTP, canonical sau response', () => {
    const vm = store.selectSignal(selectWatchVm);
    expect(vm()?.displayedWatching).toBe(false);
    httpMock.expectNone(url);

    store.dispatch(watchChangeRequested({
      opId: 'op-21',
      desiredWatching: true
    }));

    // Đã optimistic ngay, nhưng server chưa xác nhận.
    expect(vm()?.displayedWatching).toBe(true);
    expect(vm()?.confirmedWatching).toBe(false);
    expect(vm()?.isSyncing).toBe(true);

    const request = httpMock.expectOne({
      method: 'PUT',
      url
    });
    expect(request.request.body).toEqual({
      watching: true,
      expectedVersion: 7,
      clientMutationId: 'op-21'
    });

    request.flush({
      id: 'R-105',
      watching: true,
      version: 8
    });

    expect(vm()?.confirmedWatching).toBe(true);
    expect(vm()?.displayedWatching).toBe(true);
    expect(vm()?.confirmedVersion).toBe(8);
    expect(vm()?.isSyncing).toBe(false);
  });

  it('request thứ hai không được gửi khi pending cũ còn chờ', () => {
    store.dispatch(watchChangeRequested({
      opId: 'op-21',
      desiredWatching: true
    }));
    const first = httpMock.expectOne({
      method: 'PUT',
      url
    });

    store.dispatch(watchChangeRequested({
      opId: 'op-22',
      desiredWatching: false
    }));
    httpMock.expectNone({ method: 'PUT', url });

    first.flush({
      id: 'R-105', watching: true, version: 8
    });

    expect(store.selectSignal(selectWatchVm)()
      ?.confirmedWatching).toBe(true);
  });

  it('HTTP conflict hoàn nguyên visible value, giữ lỗi', () => {
    store.dispatch(watchChangeRequested({
      opId: 'op-21',
      desiredWatching: true
    }));

    httpMock.expectOne({ method: 'PUT', url }).flush(
      { code: 'VERSION_CONFLICT' },
      { status: 409, statusText: 'Conflict' }
    );

    const vm = store.selectSignal(selectWatchVm)();
    expect(vm?.displayedWatching).toBe(false);
    expect(vm?.confirmedWatching).toBe(false);
    expect(vm?.isSyncing).toBe(false);
    expect(vm?.failure?.code).toBe('CONFLICT');
  });

  it('lỗi mạng đánh dấu kết quả chưa chắc chắn', () => {
    store.dispatch(watchChangeRequested({
      opId: 'op-21',
      desiredWatching: true
    }));

    httpMock.expectOne({ method: 'PUT', url })
      .error(new ProgressEvent('network-error'));

    const vm = store.selectSignal(selectWatchVm)();
    expect(vm?.failure?.code).toBe('NETWORK_UNCERTAIN');
    expect(vm?.displayedWatching).toBe(false);
    // KHÔNG assert server chắc chắn chưa lưu.
  });
});
```

Nguyên tắc kiểm thử Angular: `provideHttpClient()` phải xuất hiện **trước** `provideHttpClientTesting()`; dùng `expectOne()` để assert đúng một request và `verify()` để xác nhận không còn request ngoài dự kiến. Đối với cấu hình Angular/NgRx có scheduling đặc thù, có thể cần công cụ đồng bộ task của phiên bản đang chạy trước khi assert; tránh dùng timeout thật để đoán Effects đã khởi động.

### 15.1. Test này bảo vệ bug tinh vi nào?

Thao tác thứ hai bị **reducer bỏ qua**, nhưng nếu Effect vẫn gửi PUT cho mọi `Requested` thì `httpMock.expectNone({method:'PUT',url})` sẽ thất bại. Bộ test này xác nhận không chỉ correctness của reducer mà còn correctness của **đường điều phối từ action sang side effect**.

### 15.2. Không test mutation bằng cách `switchMap`-hủy rồi tin server rollback

Nếu dùng `HttpTestingController`, request bị unsubscribe có thể được đánh dấu `cancelled`, và test backend không cho `flush()` request đã hủy. Điều đó chỉ kiểm tra cancellation **ở phía client**, không chứng minh server chưa xử lý PUT. Với mutation quan trọng, test backend idempotency/version và reconcile riêng.

## 16. Reconciliation: làm gì khi không còn biết server đang ở trạng thái nào?

**Rollback UI** và **reconciliation với server** là hai thao tác khác nhau:

- **Rollback overlay** là xóa pending để giao diện trở về canonical **mà client đang biết**.
- **Reconciliation** là lấy hoặc nhận dữ liệu đủ tin cậy từ nguồn có thẩm quyền để cập nhật canonical và quyết định có cần lặp lại ý định chưa hoàn tất hay không.

Nếu PUT đã được server commit nhưng mạng đứt ngay trước khi trả response, client thấy `NETWORK_UNCERTAIN`, không thể kết luận commit thất bại. Khi đó:

```mermaid
flowchart TD
    A[PUT mất response] --> B[Client: NETWORK_UNCERTAIN]
    B --> C[GET snapshot có version]
    C --> D{Server đang ở trạng thái nào?}
    D -->|Đúng giá trị mong muốn| E[Chấp nhận canonical mới]
    D -->|Khác giá trị mong muốn| F[Thông báo khác biệt]
    F --> G{Người dùng còn muốn ghi?}
    G -->|Không| H[Dừng và dùng snapshot server]
    G -->|Có| I[Tạo thao tác mới trên version mới]
```

Đối với hệ thống hỗ trợ idempotency, một lựa chọn khác là **retry cùng mutation ID** theo chính sách backend thay vì ngay lập tức tạo mutation ID mới. Mục tiêu là không nhân đôi tác dụng ghi khi client không rõ server đã xử lý lần đầu hay chưa. Cách đối soát nào phù hợp phụ thuộc API và nghiệp vụ, không có một chiến lược áp dụng cho mọi mutation.

### 16.1. GET đối soát cần thuộc đúng entity và người dùng

Giả sử cần bổ sung vào `WatchApi`:

```ts
getSnapshot(rentalId: string): Observable<WatchItem> {
  const url = '/api/rentals/' +
    encodeURIComponent(rentalId) + '/watch';
  return this.http.get<unknown>(url).pipe(
    map(raw => decodeWatchItem(raw, rentalId))
  );
}
```

Đoạn này là method minh họa **thêm trong class `WatchApi` ở phần 10**, không phải một hàm toàn cục độc lập. Một Effect/facade có owner riêng nhận ý định refresh, gọi `getSnapshot()` rồi phát `watchSnapshotReceived({ item })`.

Đối với hệ thống có nhiều đơn/tài khoản, cần correlation của **GET refresh** nữa: nếu user chuyển R-105 sang R-106 khi GET R-105 còn chờ, response R-105 không được ghi vào state của R-106. Có thể dùng `switchMap` cho GET latest-wins hoặc kiểm ID/key trong reducer, không dùng request-cancellation của PUT để suy rằng giao dịch server đã bị hủy.

### 16.2. Không phải lúc nào “server wins” cũng là lựa chọn tốt nhất

Khi xảy ra conflict, có nhiều policy:

| Chính sách | Cách làm | Phù hợp |
| --- | --- | --- |
| **Server wins** | Lấy snapshot server mới nhất, bỏ optimistic overlay | Toggle đơn giản, dữ liệu nhạy cảm hoặc server authoritative |
| **Client wins có điều kiện** | Tải version mới, hỏi user, gửi lại intent trên baseVersion mới | Trường ghi chú hoặc tùy chọn mà user muốn giữ |
| **Merge theo field** | Chỉ gộp các field không tranh chấp, kiểm version khi ghi | Form nhiều trường độc lập |
| **Manual conflict resolution** | Hiển thị bản của tôi và bản server để người dùng chọn | Nội dung quan trọng, có rủi ro mất chỉnh sửa |
| **CRDT/operational transform** | Dùng cấu trúc/hợp đồng hợp nhất chuyên biệt | Biên tập cộng tác real-time; không áp dụng tùy tiện cho số dư hoặc inventory |

Không tự động “client wins” cho thao tác giữ chỗ thiết bị cuối cùng, thanh toán hay thay đổi quyền truy cập: backend phải là nguồn có thẩm quyền. Đối với form, tránh overwrite cả object server chỉ vì người dùng sửa một field nhỏ; giữ snapshot ban đầu và danh sách field đã thay đổi để có thể nhận biết conflict theo field.

### 16.3. Version là thứ tự của dữ liệu, không phải thời gian mạng

Không dùng “HTTP response nào đến cuối thì mới nhất” như định nghĩa canonical. Một request bắt đầu sớm có thể về muộn, một event push có thể mang version mới hơn. Khi server có revision **đơn điệu cho cùng entity**, so sánh revision giúp bảo vệ state:

```ts
function newerCanonical(
  current: WatchItem,
  incoming: WatchItem
): WatchItem {
  if (current.id !== incoming.id) return current;
  return incoming.version >= current.version
    ? incoming
    : current;
}
```

Đừng so revision của hai entity khác nhau, hai tài khoản khác nhau hoặc các nguồn có hệ phiên bản không tương thích. Nếu API chỉ có timestamp client, đồng hồ máy người dùng có thể lệch; cần contract version/ETag phù hợp hoặc server timestamp có ngữ nghĩa rõ.

## 17. Race conditions khi mutation và server push cùng xảy ra

Ví dụ:

```text
T0  canonical: watching=false, version=7
T1  User yêu cầu true với op-21, baseVersion=7
T2  Một push từ server đến: watching=false, version=9
T3  HTTP response của op-21 mới đến: watching=true, version=8
```

Nếu reducer luôn tin **response đến cuối**, nó ghi từ version 9 về version 8. Thiết kế phần 8 đã **không nhận** dữ liệu có version thấp hơn canonical hiện có.

Tại T2, canonical mới có version 9 nhưng pending vẫn có desiredWatching=true: giao diện tiếp tục hiển thị optimistic value trong khi đang chờ kết quả. Tới T3, pending được giải quyết và UI dựa vào canonical version 9. Điều đó có thể khiến UI đổi từ true về false, nhưng phản ánh **bản server mới hơn** đã biết. Nếu muốn quyết định chính xác tại sao giá trị khác mong muốn, cần lưu thông tin conflict/operation status hoặc tải lại theo quy tắc nghiệp vụ.

### 17.1. Nếu version bằng nhau mà nội dung khác nhau?

Trong hệ thống chuẩn, cùng entity cùng version phải biểu diễn một trạng thái tương thích theo hợp đồng. Nếu hai response cùng version nhưng mâu thuẫn, đó là dấu hiệu phiên bản không đủ mạnh hoặc có nguồn dữ liệu thiếu nhất quán. Không giải quyết bằng cách “lấy cái đến cuối” một cách im lặng; cần hợp đồng backend rõ hơn (ETag, revision, event sequence) và test.

### 17.2. Nếu server không trả revision?

Vẫn có thể bảo vệ một số race **trong phạm vi client** bằng opId/requestId để bỏ callbacks lỗi thời. Tuy nhiên không thể biết hai response đã được server commit theo thứ tự nào. Khi một entity bị ghi đồng thời từ nhiều client, cần cơ chế concurrency trên server hoặc chấp nhận rõ chính sách last-write-wins theo business contract. **Client-only requestId không tạo transactional consistency cho backend.**

## 18. Nhiều entity: pending phải theo ID, không phải một cờ chung

Ví dụ hiện tại quản lý một rental. Trong danh sách hàng trăm đơn, người dùng có thể bật theo dõi R-105 và R-106 độc lập. Một state toàn feature như:

```ts
// Không phù hợp cho nhiều item độc lập:
interface TooSmallState {
  readonly isSaving: boolean;
  readonly pending: PendingWatchChange | null;
}
```

…có thể khóa cả danh sách chỉ vì một mutation chờ. Mô hình mở rộng:

```ts
interface ManyWatchState {
  readonly entities: Readonly<
    Record<string, WatchItem>
  >;
  readonly pendingById: Readonly<
    Record<string, PendingWatchChange | undefined>
  >;
  readonly errorsById: Readonly<
    Record<string, WatchFailure | undefined>
  >;
}

function displayedWatchingById(
  state: ManyWatchState,
  id: string
): boolean | null {
  const canonical = state.entities[id];
  if (canonical === undefined) return null;
  return state.pendingById[id]?.desiredWatching ??
    canonical.watching;
}
```

**Mỗi ID có invariant riêng:**

- Một mutation cho R-105 không được ghi `pendingById['R-106']`.
- Success R-105 chỉ cập nhật entity R-105 nếu opId đúng.
- Error R-106 không xóa overlay R-105.
- Nếu pending R-105 vẫn chờ, có thể cho phép gửi R-106 song song.

### 18.1. Concurrency ở đúng độ hạt

| Trường hợp | Chính sách RxJS thường phù hợp | Điều kiện bổ sung |
| --- | --- | --- |
| Một item, không cho double submit | `exhaustMap` hoặc điều kiện khóa trước gửi | Reducer/Effect cùng kiểm accepted op |
| Nhiều item độc lập | `mergeMap` theo từng item | PendingById, idempotency và version per entity |
| Nhiều edits cùng item phải giữ thứ tự | Queue theo entity/`concatMap` trên group tương ứng | Rebase version sau mỗi success |
| Gõ tìm kiếm GET query mới nhất | `switchMap` | Cancellation GET, request key |
| Ghi thay đổi mới nhất cho một field | Không mặc định dùng `switchMap` cho PUT | Backend phải quy định thứ tự/phiên bản ghi |

Khi dùng `groupBy(id)` để tạo luồng riêng theo entity, cần quản lý **vòng đời group**, tránh giữ vô hạn group cho mọi ID từng xuất hiện. Với phần lớn UI, state/Effect có guard theo ID và giải pháp queue đơn giản rõ ràng có thể dễ test hơn pipeline RxJS quá phức tạp.

### 18.2. Bấm toggle liên tiếp trước khi save xong

Có ít nhất ba chiến lược, mỗi chiến lược có semantics khác nhau:

1. **Khóa tạm thời:** disable nút tới khi thao tác hoàn tất. Bài demo chọn cách này.
2. **Queue mọi click:** lưu ý định A, B… rồi gửi lần lượt. Cần cập nhật baseVersion theo success trước và biết có bỏ lệnh đảo trạng thái nào không.
3. **Coalesce theo giá trị mong muốn cuối:** UI cho đổi nhiều lần, chỉ giữ intent cuối, nhưng request đã gửi có thể vẫn commit. Cần logic commit/reconcile, không chỉ `switchMap`.

Ví dụ user bật rồi tắt rất nhanh. Nếu server đã nhận “bật” nhưng client unsubscribe để gửi “tắt”, thứ tự commit tại backend có thể khác thứ tự click. Mô hình client latest-wins **không tự bảo đảm** server latest-wins. Một API với atomic version check hoặc một hàng đợi serialize theo entity có thể giải quyết tốt hơn.

## 19. Offline-first và trạng thái “đã gửi” khác “đã lưu”

Khi mất mạng, có thể dùng outbox để giữ một số thao tác tạm thời:

```ts
type SyncPhase =
  | 'queuedOffline'
  | 'sending'
  | 'awaitingConfirmation'
  | 'conflict'
  | 'uncertain';

interface OutboxOperation {
  readonly opId: string;
  readonly entityId: string;
  readonly baseVersion: number;
  readonly desiredWatching: boolean;
  readonly phase: SyncPhase;
}
```

Những trạng thái này **không cần thiết** trong demo chỉ có một request online, nhưng cần thiết nếu UX hứa sẽ giữ thao tác khi offline.

| Sync phase | Ý nghĩa với user | Có thể khẳng định server đã lưu? |
| --- | --- | --- |
| `queuedOffline` | Đã lưu ý định **trên thiết bị**, chưa gửi | Không |
| `sending` | Đang gửi request | Không |
| `awaitingConfirmation` | Chưa nhận xác nhận cuối | Không |
| `conflict` | Server không chấp nhận theo version cũ | Không |
| `uncertain` | Không biết server đã xử lý chưa | Không |
| Không pending + canonical mới | Có response/snapshot server xác nhận | Có theo snapshot đã biết |

**Không được gọi `queuedOffline` là “đã lưu thành công trên server”.** Nếu ứng dụng lưu outbox vào IndexedDB, cần tự thiết kế bảo vệ dữ liệu cá nhân, partition theo tài khoản, migration schema, giới hạn dung lượng và reset khi logout. Client-side outbox cũng không phải bằng chứng backend sẽ xử lý chắc chắn: phải có chính sách retry, xác thực lại quyền và kiểm soát xung đột.

### 19.1. Khi mạng trở lại

Một chính sách thận trọng:

1. Kiểm tra session/tài khoản vẫn hợp lệ.
2. Tải snapshot canonical mới nếu thao tác dựa trên version cũ.
3. Phân loại thao tác có thể replay và thao tác cần user xác nhận.
4. Gửi với idempotency ID theo hợp đồng server.
5. Áp dụng response đã kiểm tra vào canonical; xóa outbox item khi đã được xác nhận.
6. Nếu conflict, giữ thông tin đủ để người dùng quyết định; không spam retry vô hạn.

Không phát mọi mutation từ outbox cùng lúc bằng `mergeMap` nếu cùng entity có ràng buộc thứ tự. Với lệnh độc lập, có thể chạy song song **sau khi** đã phân vùng/kiểm quyền.

## 20. Tách optimistic state khỏi form draft và derived state

Một form đổi ghi chú đơn thuê có thể tồn tại ba lớp dữ liệu:

```text
canonical.note
  "Giao buổi sáng"  ← Server đã xác nhận

draftNote
  "Giao sau 17h"    ← User đang gõ, chưa Submit

pendingNoteChange
  { opId, desiredNote:"Giao sau 17h", baseVersion:7 }
                     ← Đã Submit, chờ server xác nhận
```

Nếu user tiếp tục gõ sau khi Submit, `draftNote` có thể khác pending intent. Không tự ghi những ký tự mới này vào request đang chờ hoặc canonical. Chính sách phổ biến:

- Snapshot nội dung form **tại lúc submit** thành pending operation.
- Giữ bản draft mới cho lần submit tiếp theo nếu UX cho phép.
- Khi server xác nhận, cập nhật canonical bằng nội dung server trả.
- Nếu conflict, cân nhắc hiển thị **draft**, **base version** và **server version** để giải quyết ba chiều (*three-way merge*).

Một object copy dạng `optimisticRental` lưu toàn bộ fields là không cần thiết nếu chỉ thay `note`; nhưng nếu một mutation có nhiều field liên quan và cần apply cùng lúc, overlay có thể là **patch có cấu trúc** thay vì chỉ một boolean. Vẫn giữ nguyên tắc không trộn nó vào canonical trước khi server xác nhận.

### 20.1. Derived total và optimistic price

Giả sử một trang có hai đơn thuê:

| Đơn | Đơn giá xác nhận (VND/ngày) | Số ngày | Thành tiền |
| --- | ---: | ---: | ---: |
| R-201 | 180.000 | 2 | 360.000 |
| R-202 | 95.000 | 1 | 95.000 |

Tổng tiền canonical **trên trang đã tải** là **455.000 VND**. Nếu user dự định sửa ngày của R-202 thành 2 nhưng chưa được backend xác nhận, UI có thể hiển thị **ước tính tạm 550.000 VND**, nhưng phải ghi rõ đó là **dự kiến**, không phải số tiền đã được chốt. Backend có thể tính phí bổ sung, thuế hoặc giới hạn số ngày khác.

**Không dùng optimistic tổng tiền làm canonical doanh thu, không xuất hóa đơn/thanh toán dựa chỉ vào phép tính UI.** Nếu backend phân trang, hai bản ghi của trang càng không thể suy ra tổng tiền của mọi đơn trong hệ thống.

## 21. Những lỗi thiết kế phổ biến

| Anti-pattern | Vì sao sai? | Cách sửa |
| --- | --- | --- |
| Ghi `desiredWatching` vào canonical trước response | Mất dấu phân biệt confirmed/pending | Canonical + optimistic overlay |
| Lưu ba object `canonical/optimistic/displayed` đều writable | Dễ lệch khi API update | Dẫn xuất display từ canonical + pending |
| Dùng `isSaving=false` để khẳng định mutation thành công | “Không đang gửi” không đồng nghĩa “đã lưu” | Thành công phải gắn response xác nhận |
| Hiển thị “Đã lưu” ngay khi user click | Nói quá kết quả server | Nhãn tạm + syncing |
| Effect gửi mọi Requested dù reducer từ chối | PUT ngoài ý muốn | Effect đọc pending và kiểm opId |
| Chỉ so queryKey/ID entity, không so operation ID | Hai lần sửa cùng entity dễ race | opId/requestId per operation |
| Dùng `switchMap` cho PUT rồi coi request cũ đã rollback | Backend vẫn có thể commit | Serialize/idempotency/version |
| Dùng `exhaustMap` toàn bộ danh sách độc lập | R-106 bị chặn do R-105 đang ghi | Concurrency theo entity |
| Dùng `Date.now()` trong reducer để tạo revision | Không phải server version, không deterministic | Revision server trong response/action |
| Nhận mọi snapshot theo thời điểm đến | Response cũ đè version mới | Version/ETag + stale guard |
| Lỗi mạng = chắc chắn server không ghi | Response có thể mất sau commit | Unknown outcome + reconcile |
| Retry mutation với ID mới mà không xét idempotency | Có thể nhân đôi tác động | Dùng backend idempotency + cùng key khi replay |
| Client tự tăng version và gọi đó là xác nhận | Không có thẩm quyền | Chỉ lưu server-confirmed version |
| Treat HTTP 409/412 giống 500 và retry vô hạn | Conflict không tự biến mất | Refresh, giải quyết xung đột |
| Ẩn mọi lỗi vào `EMPTY` | UI có thể kẹt pending | Phát Failed hoặc trạng thái kết thúc rõ |
| Lưu nguyên `HttpErrorResponse`/stack/token trong Store | Rủi ro serialization/bảo mật | Safe error code/message |
| `computed()` gọi HTTP để bù dữ liệu thiếu | Tính dẫn xuất tạo side effect | Effect/service có owner |
| Persist offline queue không phân tài khoản | Rò dữ liệu chéo session | Partition, clear, revalidate auth |
| Coi `draft` và `pending` là một | Người dùng gõ tiếp sẽ làm request khó kiểm soát | Snapshot draft lúc submit |
| Optimistic đặt chỗ/thanh toán như toggle | UI tuyên bố thành công trái sự thật | Pessimistic/confirmed workflow |

## 22. Bài thực hành: theo dõi đơn thuê và xử lý xung đột

Một ứng dụng Angular quản lý trạng thái theo dõi của một đơn thuê. Server cung cấp:

```json
{
  "id": "R-105",
  "watching": false,
  "version": 7
}
```

Người dùng bấm Theo dõi và frontend tạo:

```json
{
  "opId": "op-21",
  "desiredWatching": true,
  "baseVersion": 7
}
```

Server có hợp đồng kiểm version atomic và trả trạng thái sau ghi, hoặc lỗi conflict. UI phải phản hồi ngay nhưng vẫn nói rõ việc đồng bộ chưa hoàn thành.

### Nhiệm vụ

1. Định nghĩa types canonical `WatchItem`, optimistic overlay `PendingWatchChange` và failure. Giải thích vì sao `isSyncing` có thể suy từ pending đối với chính sách một mutation.
2. Xây action Requested/Succeeded/Failed với `opId` và action nhận snapshot server.
3. Viết reducer cập nhật pending khi user yêu cầu, không sửa canonical cho tới success, và bảo vệ result lỗi thời.
4. Viết selector trả riêng `confirmedWatching`, `displayedWatching`, `isSyncing` và thông điệp lỗi.
5. Viết Effect kiểm tra Requested **đã được reducer chấp nhận** trước khi gọi PUT; dùng toán tử phù hợp cho **một entity** và xử lý lỗi inner Observable.
6. Mô phỏng HTTP 200 trả `watching=true, version=8` và xác nhận canonical được cập nhật, pending được xóa.
7. Mô phỏng HTTP 409. Nêu cách rollback UI, cách lấy snapshot server mới nhất và lúc nào user có thể thử lại trên version mới.
8. Mô phỏng mất mạng sau khi server có thể đã commit. Giải thích vì sao không khẳng định backend đã rollback và cách đối soát bằng GET/idempotency.
9. Mô phỏng push snapshot version 9 đến trước HTTP success version 8. Assert canonical không giảm về version 8.
10. Viết test dispatch hai Requested trong khi pending; đảm bảo Effect chỉ tạo **một** PUT.
11. Mở rộng sang hai rental R-105/R-106 có thể ghi đồng thời, chọn cấu trúc `pendingById` và concurrency per entity.
12. Phân biệt user đang gõ một thay đổi **draft** với thao tác **pending** đã submit.

### Tự đối chiếu theo từng nhánh độc lập

| Nhánh | Dữ liệu và sự kiện | Kết quả cần có |
| --- | --- | --- |
| A — đang gửi | canonical false/v7; pending op-21 muốn true | display true, syncing true, canonical false/v7 |
| B — thành công | Bắt đầu từ A; server success true/v8 | canonical true/v8, pending null, display true |
| C — conflict | Bắt đầu từ A; HTTP 409 | pending null, display false theo canonical v7, error CONFLICT; cần refresh |
| D — server mới | Sau conflict C; GET true/v9 | canonical true/v9, gỡ conflict, display true |
| E — race | A đang pending; push false/v9; success cũ true/v8 | canonical giữ false/v9, pending được giải quyết |
| F — mất mạng | Bắt đầu từ A; HTTP status 0 | UI trở về canonical gần nhất, error NETWORK_UNCERTAIN; phải xác minh server |

Các nhánh **B, C, E và F là các tình huống thay thế**, không phải một chuỗi liên tiếp. Không lấy version 9 của nhánh E làm đầu vào cho nhánh C nếu đề bài không nói vậy.

### Câu hỏi mở rộng

Giả sử user nhấn “Bỏ theo dõi” sau khi request “Theo dõi” đầu tiên vẫn đang pending. So sánh:

1. Khóa nút tới khi pending kết thúc.
2. Lưu một desired value mới để gửi sau khi success (queue theo entity).
3. Gửi PUT mới ngay và dùng `switchMap`.

Chỉ rõ vì sao lựa chọn 3 **không đủ** nếu backend có thể áp dụng hai PUT theo thứ tự khác thứ tự click. Hãy đề xuất test với response đến ngược thứ tự và server version có conflict. Đừng coi thay đổi optimistic UI là một giao dịch đã commit.

## 23. Checklist review tính nhất quán

1. **Đã xác định nguồn có thẩm quyền?** Server/DB, hay state cục bộ hoàn toàn không có backend?
2. **“Canonical” được hiểu là last-known server-confirmed?** Không tuyên bố client biết server realtime.
3. **Có phân biệt draft, pending và canonical?** Không biến draft chưa submit thành committed data.
4. **Optimistic chỉ là overlay?** Không ghi đè snapshot rồi mất điểm rollback.
5. **Display là derived state?** Tránh ba writable copies của cùng entity.
6. **Syncing có nghĩa rõ?** Pending/queued/uncertain không đồng nghĩa đã lưu.
7. **Có một owner cho mỗi mutation?** Không gửi trùng từ nhiều widgets/effects.
8. **Requested bị reducer từ chối có bị Effect gửi?** Test accepted-op guard.
9. **Có correlation opId?** Result của request cũ không phá request mới.
10. **Có backend version/ETag?** Bảo vệ lost updates giữa nhiều clients.
11. **Có phân biệt opId và revision?** ID thao tác khác phiên bản dữ liệu.
12. **Có đúng idempotency contract?** Không mặc định có dedup chỉ vì client gửi key.
13. **Operator RxJS hợp nghiệp vụ?** Latest GET khác PUT có side effect.
14. **CatchError ở inner stream?** Một lỗi không làm Effect ngừng nhận request sau.
15. **Success lấy dữ liệu server trả?** Không ghi giá trị optimistic thành canonical theo suy đoán.
16. **Có xử lý response sai ID/schema?** Decoder và reducer guard.
17. **Có guard version không giảm?** Không ghi lùi canonical bằng response lỗi thời.
18. **Có chính sách conflict rõ?** Server wins, user confirm, merge hay manual resolution.
19. **Có xử lý unknown outcome?** Mất response không có nghĩa mutation chưa chạy.
20. **Có chính sách retry?** Có giới hạn, cùng idempotency key khi cần, không spam 409.
21. **Có trạng thái success-empty và error độc lập khi tải snapshot?** Không suy từ `items=[]`.
22. **Có policy cho server push trong lúc pending?** Phiên bản mới/overlay chưa xử lý.
23. **Có tách per-entity pending khi nhiều item?** Một request không khóa cả danh sách tùy tiện.
24. **Có bảo vệ dữ liệu offline?** Account partition, cleanup, auth refresh và giới hạn outbox.
25. **Có test state transitions thuần?** Pending, commit, rollback, stale ack và newer snapshot.
26. **Có test request count?** Không HTTP khi chỉ đọc selector; chỉ accepted op tạo PUT.
27. **Có test HTTP 409/412 và status 0?** Không chỉ test 200.
28. **Có test response đến sai thứ tự?** Cả opId lẫn version guard.
29. **Có tính đúng cả giá trị tạm và giá trị chốt?** Không phát hóa đơn dựa trên dự đoán.
30. **Có kiểm tra phiên bản Angular/NgRx thực tế?** Tránh dựa mù quáng vào API của docs bản khác.

## Kết luận

**Canonical data, optimistic state và syncing state không phải ba tên gọi cho cùng một giá trị.** Canonical là snapshot đã được server xác nhận mà client biết gần nhất. Optimistic là **ý định tạm hiển thị trước khi commit**. Syncing là **vòng đời của thao tác đang được gửi, thử lại hoặc cần đối soát**. Giữ canonical riêng với pending overlay rồi dẫn xuất giá trị hiển thị bằng selector/computed giúp Angular Signals, RxJS và NgRx hoạt động nhất quán mà không cần sao chép writable state.

Trong mô hình NgRx, reducer quyết định thao tác nào được chấp nhận; Effect chỉ gửi HTTP cho thao tác có correlation hợp lệ; API adapter kiểm tra response; action thành công cập nhật canonical; action thất bại giải quyết pending và lưu lỗi có cấu trúc. Tuy nhiên **UI rollback không chứng minh backend rollback**. Khi có nhiều clients, network failure, retry hoặc phiên bản server thay đổi, cần thêm revision/ETag, idempotency và reconciliation. Bằng việc kiểm thử từ state transitions đến số lượng HTTP requests và response đến sai thứ tự, ứng dụng đạt được cả phản hồi nhanh cho user lẫn tính toàn vẹn của dữ liệu thực sự.

## Tài liệu tham khảo

- NgRx — [Store](https://ngrx.io/guide/store): state, actions, reducers và selectors.
- NgRx — [Actions](https://ngrx.io/guide/store/actions): payload sự kiện và correlation metadata.
- NgRx — [Reducers](https://ngrx.io/guide/store/reducers): state transitions thuần và cập nhật bất biến.
- NgRx — [Effects](https://ngrx.io/guide/effects): action stream sau reducer, flattening operators và xử lý lỗi.
- NgRx — [Selectors](https://ngrx.io/guide/store/selectors): dẫn xuất display state và memoization.
- Angular — [Signals](https://angular.dev/guide/signals): `signal()`/`computed()` và dependency tracking.
- Angular — [HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController`, `expectOne()`, `expectNone()` và response giả.
- RxJS — [exhaustMap](https://rxjs.dev/api/operators/exhaustMap): bỏ trigger mới khi inner đang active.
- RxJS — [switchMap](https://rxjs.dev/api/operators/switchMap): thay thế inner Observable, đặc biệt cho truy vấn latest-wins.
- HTTP Semantics — [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html): `409 Conflict`, `412 Precondition Failed` và conditional requests với `If-Match`.
