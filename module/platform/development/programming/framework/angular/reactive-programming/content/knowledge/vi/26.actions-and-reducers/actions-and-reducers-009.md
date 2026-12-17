# Xử lý reset và thay đổi ngữ cảnh người dùng

## 1. Khi nào “reset” chỉ là trở về bộ lọc mặc định, khi nào phải xóa dữ liệu?

Trong một ứng dụng Angular quản lý công việc của nhiều workspace, người dùng đang xem workspace **W-A**. Màn hình lưu danh sách công việc, bộ lọc, mục đang chọn, trạng thái tải và lỗi HTTP. Sau đó người dùng chuyển sang **W-B**, đăng xuất hoặc đăng nhập lại cùng một workspace trong một phiên mới.

Nếu reducer chỉ thay `currentWorkspaceId` mà giữ nguyên `items`, giao diện có thể hiển thị công việc của W-A dưới nhãn W-B. Nếu một GET của W-A hoàn tất sau khi W-B đã được chọn, dữ liệu cũ có thể quay trở lại ngay cả khi ta đã xóa danh sách lúc đổi workspace. Ngược lại, nếu mỗi lần người dùng nhấn **Đặt lại bộ lọc** đều xóa cả dữ liệu, ứng dụng sẽ gửi GET thừa và gây nhầm lẫn giữa hành động giao diện với ranh giới bảo mật.

Đây là bài học về **Action và reducer** trong module **ANGULAR_REACTIVE_PROGRAMMING**, nơi ta tổ chức trạng thái và luồng sự kiện Angular bằng Signals, RxJS, NgRx, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển trạng thái. Trọng tâm không phải “gọi `store.dispatch(reset())` là xong”, mà là xác định **đúng phạm vi reset, chủ sở hữu ngữ cảnh, và điều kiện chấp nhận kết quả bất đồng bộ**.

**Mục tiêu học tập:**

1. Phân biệt *soft reset* của view với *hard reset* khi đổi người dùng, workspace hoặc phiên.
2. Xác định action mang nghĩa nghiệp vụ rõ ràng và reducer bất biến cho mỗi ranh giới reset.
3. Thiết kế `generation` (phiên bản ngữ cảnh) và `requestId` để từ chối response lỗi thời.
4. Kết hợp reducer guard với RxJS `switchMap` để vừa hủy công việc client không còn cần thiết, vừa bảo vệ Store khi có action từ nguồn khác.
5. Giữ state chung và state riêng đúng scope; không đưa token hay thông tin nhạy cảm vào action/log.
6. Tạo selector/Angular consumer theo trạng thái hiện hành, không render dữ liệu của phiên trước.
7. Kiểm thử chuỗi thao tác đăng nhập → tải → lọc → reset → chuyển workspace → response cũ → đăng xuất.
8. Hiểu giới hạn của reset với persistence, browser history, cache HTTP, SSR và side effect đã xảy ra ở server.

## 2. Bốn thao tác tưởng giống nhau nhưng có hợp đồng khác nhau

| Sự kiện | Điều cần reset | Điều thường phải giữ | Vì sao |
| --- | --- | --- | --- |
| **Đặt lại bộ lọc** | Query, checkbox lọc, lựa chọn đang mở. | Ngữ cảnh đăng nhập, danh sách đã tải, request đang chạy. | Chỉ thay ý định hiển thị, không phải chuyển danh tính. |
| **Tải lại dữ liệu** | Lỗi cũ, trạng thái tải; active request ID đổi. | Ngữ cảnh, bộ lọc, có thể giữ dữ liệu trước trong cache. | Bắt đầu một lượt GET mới với tham số hiện hành. |
| **Chuyển workspace / tài khoản** | Dữ liệu workspace, lựa chọn, bộ lọc riêng, lỗi, request ID. | Các thiết lập toàn ứng dụng không gắn với người dùng, nếu chính sách cho phép. | Không để dữ liệu từ ngữ cảnh cũ xuất hiện trong ngữ cảnh mới. |
| **Đăng xuất** | Toàn bộ state/cache riêng của phiên, tham chiếu request, thông báo lỗi chứa dữ liệu cũ. | Theme hoặc ngôn ngữ **không mang dữ liệu nhạy cảm**, nếu được thiết kế độc lập. | Chấm dứt quyền truy cập của phiên cũ trong ứng dụng. |

Một thao tác **đổi access token khi refresh** chưa chắc là đổi ngữ cảnh người dùng. Nếu cùng một phiên, cùng workspace và cùng quyền truy cập, không nên tự reset danh sách chỉ vì chuỗi token được làm mới. Ngược lại, việc đăng nhập lại **cùng một người dùng** sau logout vẫn là **phiên mới**: không thể so sánh riêng `userId` rồi giả định response của phiên cũ được chấp nhận.

### Nguyên tắc phân tách ownership

```text
Session/Auth Coordinator
        │
        ├── xác nhận user/workspace/tenant + generation mới
        ▼
SessionActions.contextChanged(...)
        │
        ▼
NgRx Feature Reducer ──────> Workspace state đã reset
        │                           │
        │                           ├── Selectors -> Angular Signals / AsyncPipe
        ▼                           │
NgRx Effects -> HTTP GET ----------┘
        │
        └── phát loadStarted / loadSucceeded / loadFailed có generation + requestId
```

**Nguồn phát `contextChanged`** là bộ điều phối phiên sau khi xác thực/chọn workspace được xác nhận, không phải một textbox cho phép tự đặt `generation`. Backend phải kiểm tra quyền truy cập workspace **độc lập** với mọi state ở client.

## 3. Tình huống mẫu và các bất biến cần duy trì

Ta dùng một danh sách công việc:

| Workspace | ID | Tiêu đề | Trạng thái |
| --- | --- | --- | --- |
| W-A | A01 | Chuẩn bị bản phát hành | Đang mở |
| W-A | A02 | Kiểm thử thiết bị | Đã đóng |
| W-B | B01 | Viết tài liệu | Đang mở |
| W-B | B02 | Đánh giá phản hồi | Đã đóng |

Quy ước trong bài:

- Ngữ cảnh ứng dụng gồm `workspaceId` và `generation`. `workspaceId` là định danh workspace, **không phải thông tin xác thực**; `generation` là số tăng đơn điệu do Session Coordinator cấp khi đổi phạm vi/phiên.
- `generation` **không tăng khi refresh token trong cùng phiên**; tăng khi logout rồi login, chuyển account/tenant/workspace hoặc một chuyển đổi làm mất hiệu lực dữ liệu trước.
- Dữ liệu GET trả về là **toàn bộ danh sách** của workspace được chọn trong ví dụ, không phải một trang. Server vẫn phải xác thực người dùng có quyền đọc workspace ấy.
- Bộ lọc gồm từ khóa `query` và `openOnly`; mục chọn `selectedId` phải nằm trong tập đang hiển thị khi trạng thái `ready`.
- Đặt lại bộ lọc sẽ giữ danh sách và context, nhưng bỏ query, checkbox và selection.
- Tải lại có thể giữ mảng cũ trong state để cache nhưng template **không hiển thị nó như kết quả đã xác nhận** khi `loading` hoặc `failed`.
- Khi chuyển context hoặc logout, **reset hoàn toàn** dữ liệu gắn với context cũ trong feature: `items=[]`, filter mặc định, selection `null`, trạng thái `idle`, lỗi `null`, request ID `null`.
- Mỗi response phải mang cả `generation` và `requestId`; reducer chỉ nhận kết quả khi **đúng ngữ cảnh và đúng lượt GET còn hoạt động**.

### Bất biến cốt lõi

Gọi `S` là `WorkspaceState`. Sau mọi action hợp lệ:

1. Nếu `S.context === null` thì `S.items=[]`, `S.selectedId===null`, `S.activeRequestId===null`, `S.status==='idle'`, `S.error===null`.
2. Nếu `S.status==='loading'` thì `activeRequestId` khác `null`.
3. Nếu `S.status==='ready'` hoặc `'failed'` thì `activeRequestId===null`.
4. Nếu `S.selectedId!==null` thì `status==='ready'` và ID đó có trong `selectVisibleItems`.
5. Một action kết quả của `generation` hoặc `requestId` không còn active **không được làm thay đổi state**.
6. Bộ lọc được reset không làm thay đổi `context`, `items` hoặc `activeRequestId`.
7. Mọi reducer trả state mới **bất biến**, không mutate object/array của state trước.

Các bất biến này được chọn cho màn hình ví dụ. Ứng dụng dùng *stale-while-revalidate* hoặc selection toàn ứng dụng có thể có bất biến khác, nhưng phải định nghĩa ranh giới an toàn giữa dữ liệu phiên cũ và dữ liệu hiện hành rõ ràng.

## 4. Mô hình state và phiên bản ngữ cảnh

```ts
// workspace.model.ts
export interface WorkspaceContext {
  readonly workspaceId: string;
  readonly generation: number;
}

export interface WorkItem {
  readonly id: string;
  readonly title: string;
  readonly open: boolean;
}

export type LoadStatus = 'idle' | 'loading' | 'ready' | 'failed';

export interface WorkspaceState {
  readonly context: WorkspaceContext | null;
  readonly items: readonly WorkItem[];
  readonly query: string;
  readonly openOnly: boolean;
  readonly selectedId: string | null;
  readonly status: LoadStatus;
  readonly error: string | null;
  readonly activeRequestId: string | null;
}

export const INITIAL_WORKSPACE_STATE: WorkspaceState = {
  context: null,
  items: [],
  query: '',
  openOnly: false,
  selectedId: null,
  status: 'idle',
  error: null,
  activeRequestId: null,
};

export const ITEMS_A: readonly WorkItem[] = [
  { id: 'A01', title: 'Chuẩn bị bản phát hành', open: true },
  { id: 'A02', title: 'Kiểm thử thiết bị', open: false },
];

export const ITEMS_B: readonly WorkItem[] = [
  { id: 'B01', title: 'Viết tài liệu', open: true },
  { id: 'B02', title: 'Đánh giá phản hồi', open: false },
];

export function sameContext(
  a: WorkspaceContext | null,
  b: WorkspaceContext | null,
): boolean {
  if (a === null || b === null) return a === b;
  return a.workspaceId === b.workspaceId &&
    a.generation === b.generation;
}
```

**Tại sao cần `generation` dù đã có `workspaceId`?** Giả sử người dùng ở W-A thế hệ 7, logout, rồi login W-A ở thế hệ 9. Response của W-A thế hệ 7 có cùng `workspaceId` nhưng **không còn quyền đưa dữ liệu vào Store** thế hệ 9. So sánh cả `generation` chặn tình huống “A → B → A” và “logout → login cùng user” mà chỉ so ID sẽ bỏ sót.

**`generation` không phải token bảo mật.** Nó là bộ đếm phiên bản do tầng điều phối tin cậy của ứng dụng cấp. Request vẫn phải được backend xác thực/phân quyền. Không cho client không tin cậy dùng một số `generation` trong URL để yêu cầu dữ liệu người khác.

### State nào không thuộc feature này?

Theme, locale hoặc tùy chọn trợ năng độc lập với account có thể sống ở một feature/app service riêng và **không bị reset** khi chuyển workspace. Token, refresh credential hoặc bí mật phiên **không được lưu** trong `WorkspaceState` để tránh rò qua Redux DevTools, log hoặc snapshot. Session Coordinator/Auth service nắm quyền sở hữu thông tin xác thực.

## 5. Action phải diễn đạt ý định reset và biến cố thay đổi ngữ cảnh

Đừng dùng một action chung chung `resetEverything()` cho mọi lý do. Một màn hình có những sự kiện với ý nghĩa và phạm vi khác nhau:

```ts
// workspace.actions.ts
import {
  createActionGroup,
  emptyProps,
  props,
} from '@ngrx/store';
import type { WorkItem, WorkspaceContext } from './workspace.model';

export const SessionActions = createActionGroup({
  source: 'Session Coordinator',
  events: {
    'Context Changed': props<{
      context: WorkspaceContext | null;
    }>(),
  },
});

export const WorkspacePageActions = createActionGroup({
  source: 'Workspace Page',
  events: {
    'Search Changed': props<{ query: string }>(),
    'Open Only Changed': props<{ enabled: boolean }>(),
    'Item Selected': props<{ itemId: string }>(),
    'View Reset': emptyProps(),
    'Reload Clicked': emptyProps(),
  },
});

export const WorkspaceApiActions = createActionGroup({
  source: 'Workspace API',
  events: {
    'Load Started': props<{
      generation: number;
      requestId: string;
    }>(),
    'Load Succeeded': props<{
      generation: number;
      requestId: string;
      items: readonly WorkItem[];
    }>(),
    'Load Failed': props<{
      generation: number;
      requestId: string;
      message: string;
    }>(),
  },
});
```

Ví dụ sự kiện hợp lệ:

```ts
SessionActions.contextChanged({
  context: { workspaceId: 'W-A', generation: 7 },
});
WorkspacePageActions.viewReset();
WorkspacePageActions.reloadClicked();
WorkspaceApiActions.loadSucceeded({
  generation: 7,
  requestId: 'req-101',
  items: ITEMS_A,
});
SessionActions.contextChanged({ context: null }); // Đăng xuất.
```

Các dòng trên là ví dụ tạo action trong module đã import `ITEMS_A`, chưa phải một chuỗi dispatch hoàn chỉnh. `Load Succeeded` chỉ hợp lệ khi `req-101` đã được đặt active bằng `Load Started` cùng `generation`.

### Sự khác biệt quan trọng giữa event và command

- `Context Changed` là thông báo **ngữ cảnh đã được Session Coordinator xác nhận**; reducer có thể xóa dữ liệu cũ ngay.
- `View Reset` là ý định người dùng muốn đưa các bộ lọc về mặc định; không có quyền thay workspace hoặc xóa token.
- `Reload Clicked` là ý định bắt đầu một GET mới; reducer không giả định request thành công chỉ vì người dùng bấm.
- `Load Started`/`Load Succeeded`/`Load Failed` mô tả các giai đoạn của **một lượt** có ID tương ứng.

**Không dispatch action từ reducer.** Reducer chỉ tính state mới; Effects có thể phản ứng với `Context Changed` hoặc `Reload Clicked` và phát các action trạng thái tải. Action payload nên chứa dữ liệu serializable và không chứa raw exception, Observable, callback hay secret.

## 6. Bộ lọc dẫn xuất và điều kiện chọn ID hợp lệ

Đưa phép chuẩn hóa và kiểm tra membership vào các **hàm thuần** để reducer/test/selector có thể dùng cùng một định nghĩa.

```ts
// workspace.rules.ts
import type { WorkItem } from './workspace.model';

export function normalizeSearchQuery(query: string): string {
  return query.trim().slice(0, 80);
}

export function filterItems(
  items: readonly WorkItem[],
  query: string,
  openOnly: boolean,
): readonly WorkItem[] {
  const normalized = normalizeSearchQuery(query).toLocaleLowerCase('vi');
  return items.filter(item =>
    (!openOnly || item.open) &&
    item.title.toLocaleLowerCase('vi').includes(normalized),
  );
}

export function selectable(
  items: readonly WorkItem[],
  query: string,
  openOnly: boolean,
  itemId: string,
): boolean {
  return filterItems(items, query, openOnly).some(item => item.id === itemId);
}
```

Mặc định không chọn sản phẩm bằng ID bất kỳ được dispatch từ component. Reducer phải xác minh item thuộc bộ dữ liệu hợp lệ hiện hành, trạng thái ready và bộ lọc đang áp dụng. Dù UI không render nút cho ID không tồn tại, một action vẫn có thể đến từ code khác, DevTools hoặc một bug tương tác.

**Lưu ý Unicode:** `toLocaleLowerCase('vi')` hỗ trợ chuyển chữ hoa/chữ thường theo locale, **không tự bỏ dấu**. Nếu sản phẩm muốn tìm kiếm không dấu, phải bổ sung chuẩn hóa có test riêng. Quy tắc này lọc **cục bộ trên dữ liệu đã tải**, không thay thế chính sách truy vấn/server search khi dữ liệu quá lớn.

## 7. Reducer: tách reset mềm và reset cứng, bảo vệ response lỗi thời

`createReducer` và `on(...)` biến action thành transition bất biến. Hai điểm quan trọng nhất là:

1. `contextChanged` xóa **mọi field thuộc ngữ cảnh cũ** một cách nguyên tử.
2. `loadSucceeded`/`loadFailed` chỉ được áp dụng khi **cùng `generation` và `requestId`** với lượt active.

```ts
// workspace.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  INITIAL_WORKSPACE_STATE,
  sameContext,
} from './workspace.model';
import type { WorkspaceState } from './workspace.model';
import { selectable, normalizeSearchQuery } from './workspace.rules';
import {
  SessionActions,
  WorkspacePageActions,
  WorkspaceApiActions,
} from './workspace.actions';

function isCurrentResult(
  state: WorkspaceState,
  generation: number,
  requestId: string,
): boolean {
  return state.context !== null &&
    state.context.generation === generation &&
    state.activeRequestId === requestId;
}

export const workspaceReducer = createReducer(
  INITIAL_WORKSPACE_STATE,

  on(SessionActions.contextChanged, (state, { context }): WorkspaceState => {
    if (sameContext(state.context, context)) return state;

    // Hard reset: kể cả login lại vào cùng workspace với generation mới.
    return {
      ...INITIAL_WORKSPACE_STATE,
      context,
    };
  }),

  on(WorkspacePageActions.searchChanged, (state, { query }): WorkspaceState => {
    if (state.context === null) return state;
    const normalized = normalizeSearchQuery(query);
    if (normalized === state.query) return state;

    return {
      ...state,
      query: normalized,
      selectedId: null, // Selection không còn gắn với view mới.
    };
  }),

  on(WorkspacePageActions.openOnlyChanged, (state, { enabled }): WorkspaceState => {
    if (state.context === null || state.openOnly === enabled) return state;
    return {
      ...state,
      openOnly: enabled,
      selectedId: null,
    };
  }),

  on(WorkspacePageActions.itemSelected, (state, { itemId }): WorkspaceState => {
    if (state.status !== 'ready') return state;
    if (!selectable(state.items, state.query, state.openOnly, itemId)) {
      return state;
    }
    return itemId === state.selectedId
      ? state
      : { ...state, selectedId: itemId };
  }),

  on(WorkspacePageActions.viewReset, (state): WorkspaceState => {
    if (!state.query && !state.openOnly && state.selectedId === null) {
      return state;
    }
    // Soft reset: giữ context, items, status, activeRequestId.
    return {
      ...state,
      query: '',
      openOnly: false,
      selectedId: null,
    };
  }),

  on(WorkspaceApiActions.loadStarted, (
    state, { generation, requestId },
  ): WorkspaceState => {
    if (state.context?.generation !== generation) return state;
    return {
      ...state,
      status: 'loading',
      error: null,
      activeRequestId: requestId,
      selectedId: null, // Không chọn một item stale trong lúc đang tải.
    };
  }),

  on(WorkspaceApiActions.loadSucceeded, (
    state, { generation, requestId, items },
  ): WorkspaceState => {
    if (!isCurrentResult(state, generation, requestId)) {
      return state; // Phản hồi cũ hoặc khác ngữ cảnh: bỏ qua.
    }

    return {
      ...state,
      items: [...items],
      status: 'ready',
      error: null,
      activeRequestId: null,
      // selectedId đã được xóa khi bắt đầu tải.
    };
  }),

  on(WorkspaceApiActions.loadFailed, (
    state, { generation, requestId, message },
  ): WorkspaceState => {
    if (!isCurrentResult(state, generation, requestId)) {
      return state;
    }
    return {
      ...state,
      status: 'failed',
      error: message,
      activeRequestId: null,
    };
  }),
);
```

### Từng action bảo toàn bất biến như thế nào?

**Hard reset:** `{...INITIAL_WORKSPACE_STATE, context}` thay toàn bộ feature snapshot, vì vậy dù W-A có `selectedId='A01'`, `error='...'` hay một request cũ đang loading, sau khi chọn W-B, state không chứa dữ liệu W-A. Nếu `context=null`, toàn bộ feature trở về trạng thái ban đầu.

**Soft reset:** `viewReset` chỉ đổi bộ lọc và selection. Nó **không tự gọi HTTP**, không xóa dữ liệu đã tải và không làm mất `activeRequestId` của một GET đang chờ. Vì `openOnly`/query là bộ lọc local, có thể tính lại danh sách ngay khi state thay đổi.

**Request mới:** `loadStarted` đặt ID active và loading. Nó giữ mảng cũ trong cache nhưng template chỉ render dữ liệu khi `ready`. Giữ mảng cũ *trong cùng context* khác với giữ mảng của người dùng trước; đổi context xóa mảng ngay.

**Request hoàn tất:** reducer so cả `generation` và `requestId`. Nếu B đã active, một action success của A dù đến sau **không ghi đè B**. Nếu user logout, `context=null` làm mọi success cũ bị bỏ qua.

**Không có token hay thông tin xác thực** trong feature state. `generation` là phiên bản logic, không phải bằng chứng quyền truy cập.

### Một lưu ý về nguồn phát `Load Started`

Trong thiết kế này, `Load Started` là action do Effect/coordinator đáng tin phát ra, không phải một hành động trực tiếp từ UI. Nếu nhiều producer được quyền phát nó, một producer cũ có thể chiếm lại `activeRequestId` trong cùng generation; cần thêm chính sách điều phối/sequence tại owner. `requestId` chặn **kết quả sai lượt**, nhưng không phải cơ chế xác thực quyền phát action. Bài này chọn **một Effect sở hữu GET của feature**.

### Tại sao không viết reducer “reset bằng mutation”?

```ts
// Sai: phá tính bất biến và có thể khiến selector không nhận state mới.
const wrongReset = (state: WorkspaceState) => {
  (state.items as WorkItem[]).length = 0;
  (state as { selectedId: string | null }).selectedId = null;
  return state; // Vẫn là reference cũ.
};
```

Không dùng đoạn sai này trong ứng dụng. `readonly` và runtime checks giúp phát hiện một số lỗi, nhưng chỉ khi reducer thực sự trả object mới thì selector/Signal có cơ sở nhận diện thay đổi đúng.

## 8. Selector: chỉ đưa dữ liệu của ngữ cảnh hiện hành tới consumer

`createFeature` tạo các selector dựa trên field của feature `workspace`. Ta dẫn xuất danh sách đã lọc và ViewModel từ một nguồn state thống nhất.

```ts
// workspace.selectors.ts
import { createFeature, createSelector } from '@ngrx/store';
import { workspaceReducer } from './workspace.reducer';
import { filterItems } from './workspace.rules';
import type {
  LoadStatus,
  WorkItem,
  WorkspaceContext,
} from './workspace.model';

export const workspaceFeature = createFeature({
  name: 'workspace',
  reducer: workspaceReducer,
});

// Các selector được feature tạo:
// workspaceFeature.selectWorkspaceState
// workspaceFeature.selectContext
// workspaceFeature.selectItems
// workspaceFeature.selectQuery
// workspaceFeature.selectOpenOnly
// workspaceFeature.selectSelectedId
// workspaceFeature.selectStatus
// workspaceFeature.selectError
// workspaceFeature.selectActiveRequestId

export const selectVisibleItems = createSelector(
  workspaceFeature.selectItems,
  workspaceFeature.selectQuery,
  workspaceFeature.selectOpenOnly,
  (items, query, openOnly): readonly WorkItem[] =>
    filterItems(items, query, openOnly),
);

export const selectSelectedItem = createSelector(
  selectVisibleItems,
  workspaceFeature.selectSelectedId,
  (items, selectedId): WorkItem | null =>
    selectedId === null
      ? null
      : items.find(item => item.id === selectedId) ?? null,
);

export interface WorkspaceVm {
  readonly context: WorkspaceContext | null;
  readonly items: readonly WorkItem[];
  readonly selectedItem: WorkItem | null;
  readonly query: string;
  readonly openOnly: boolean;
  readonly status: LoadStatus;
  readonly error: string | null;
}

export const selectWorkspaceVm = createSelector(
  workspaceFeature.selectContext,
  selectVisibleItems,
  selectSelectedItem,
  workspaceFeature.selectQuery,
  workspaceFeature.selectOpenOnly,
  workspaceFeature.selectStatus,
  workspaceFeature.selectError,
  (context, items, selectedItem, query, openOnly, status, error): WorkspaceVm => ({
    context,
    items,
    selectedItem,
    query,
    openOnly,
    status,
    error,
  }),
);
```

**Selector là hàm dẫn xuất, không phải bộ lọc bảo mật.** Nếu state đã chứa dữ liệu workspace không được phép, việc ẩn ở template hoặc `selectVisibleItems` không sửa được lỗi rò rỉ. Bảo vệ chính vẫn phải ở server authorization, reset feature khi context thay đổi và reducer từ chối action lỗi thời.

### Vì sao state có thể giữ dữ liệu cũ khi reload nhưng UI không được lộ?

Sau `loadStarted` trong **cùng workspace**, `items` còn dữ liệu từ lần trước để có thể tái sử dụng hoặc chuyển sang chính sách *stale-while-revalidate*. Nhưng template trong bài chỉ render danh sách khi `status==='ready'`. Nếu chọn hiển thị cache cũ trong lúc loading, phải hiển thị **nhãn “dữ liệu cũ đang cập nhật”** và xác minh cache cùng context.

Sau `contextChanged(W-B)`, reducer xóa `items` của W-A **trước khi** Effect bắt đầu GET W-B. Không được dùng cache W-A cho W-B ngay cả khi hai workspace có item ID trùng.

### Memoization và reset

`createSelector` thường ghi nhớ kết quả theo input. Hard reset trả mảng `items=[]` và context mới, nên các selector liên quan có đầu vào khác và consumer có thể cập nhật. Trả cùng state reference khi `contextChanged` trùng `generation` giúp không phát update dư; tuy nhiên **Effect cũng phải tránh tải lại vô ích khi coordinator phát trùng sự kiện** (xem phần 10).

## 9. HTTP adapter và quyền sở hữu request

Trong bài, auth interceptor quản lý credential bên ngoài Store. Adapter nhận `workspaceId` hiện hành và tạo GET; nó **không** tự chọn workspace từ một biến global thay đổi âm thầm giữa các lần subscribe.

```ts
// workspace.api.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import type { WorkItem } from './workspace.model';

@Injectable({ providedIn: 'root' })
export class WorkspaceApi {
  private readonly http = inject(HttpClient);

  list(workspaceId: string): Observable<readonly WorkItem[]> {
    const url = '/api/workspaces/' +
      encodeURIComponent(workspaceId) + '/items';
    return this.http.get<readonly WorkItem[]>(url);
  }
}
```

**Điều kiện bắt buộc ở server:** API phải xác thực session hiện hành, kiểm tra người dùng có quyền đọc `workspaceId` và áp dụng tenant isolation. Việc Angular tạo URL bằng ID lấy từ Session Coordinator **không** đủ chứng minh request được phép.

`HttpClient.get` trả Observable lạnh: Effect subscribe để thực hiện request. Nếu Effect unsubscribe một GET chưa hoàn tất, transport phía client thường được hủy; **server có thể vẫn đã nhận request**. Do đó ta dùng **hai lớp bảo vệ**: hủy theo luồng mới nhất và reducer guard khi một action kết quả bằng cách nào đó vẫn được phát.

## 10. Effect xử lý chuyển context, logout và reload

Một lỗi kiến trúc dễ gặp là chỉ lắng nghe action `Reload Clicked`, trong khi `Context Changed` chỉ reset reducer. Khi đổi workspace, dữ liệu cũ bị xóa nhưng GET mới **không bao giờ được khởi động**. Ở chiều ngược lại, nếu Effect chỉ lắng nghe context không rỗng, nó có thể **không hủy GET cũ khi logout**.

Ta cần coi cả `Context Changed` (bao gồm `null`) lẫn `Reload Clicked` là các sự kiện điều phối request. Tuy nhiên `null` có nghĩa **hủy mọi GET hiện hành và không bắt đầu GET khác**.

### 10.1. Hàm điều phối thuần dễ kiểm thử

```ts
// workspace.effects.ts
import { Injectable, inject } from '@angular/core';
import type { Action } from '@ngrx/store';
import { Store } from '@ngrx/store';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { concatLatestFrom } from '@ngrx/operators';
import {
  EMPTY,
  Observable,
  catchError,
  concat,
  defer,
  distinctUntilChanged,
  map,
  merge,
  of,
  switchMap,
} from 'rxjs';

import type {
  WorkItem,
  WorkspaceContext,
} from './workspace.model';
import { sameContext } from './workspace.model';
import { workspaceFeature } from './workspace.selectors';
import { WorkspaceApi } from './workspace.api';
import {
  SessionActions,
  WorkspacePageActions,
  WorkspaceApiActions,
} from './workspace.actions';

export function buildWorkspaceLoadActions(
  contexts$: Observable<WorkspaceContext | null>,
  load: (workspaceId: string) => Observable<readonly WorkItem[]>,
  nextRequestId: () => string,
): Observable<Action> {
  return contexts$.pipe(
    switchMap(context => {
      // Quan trọng: null vẫn đi tới switchMap để hủy inner trước.
      if (context === null) return EMPTY;

      const generation = context.generation;
      const requestId = nextRequestId();

      return concat(
        of(WorkspaceApiActions.loadStarted({ generation, requestId })),
        defer(() => load(context.workspaceId)).pipe(
          map(items => WorkspaceApiActions.loadSucceeded({
            generation,
            requestId,
            items,
          })),
          catchError(() => of(WorkspaceApiActions.loadFailed({
            generation,
            requestId,
            message: 'Không thể tải công việc của workspace.',
          }))),
        ),
      );
    }),
  );
}

@Injectable({ providedIn: 'root' })
export class RequestIdFactory {
  private nextValue = 0;

  next(): string {
    this.nextValue += 1;
    return 'work-req-' + this.nextValue;
  }
}

export const loadWorkspace = createEffect(
  (
    actions$ = inject(Actions),
    store = inject(Store),
    api = inject(WorkspaceApi),
    ids = inject(RequestIdFactory),
  ) => {
    const contextChanges$ = actions$.pipe(
      ofType(SessionActions.contextChanged),
      distinctUntilChanged(
        (a, b) => sameContext(a.context, b.context),
      ),
    );

    const reloadClicks$ = actions$.pipe(
      ofType(WorkspacePageActions.reloadClicked),
    );

    const currentContextRequests$ = merge(
      contextChanges$,
      reloadClicks$,
    ).pipe(
      // Effects xử lý action sau reducer: lấy context đã commit.
      concatLatestFrom(() => store.select(workspaceFeature.selectContext)),
      map(([, context]) => context),
    );

    return buildWorkspaceLoadActions(
      currentContextRequests$,
      workspaceId => api.list(workspaceId),
      () => ids.next(),
    );
  },
  { functional: true },
);
```

### Tại sao dùng `switchMap` ở cả sự kiện logout?

Giả sử `contexts$` phát W-A, rồi `null`:

```text
context W-A --> loadStarted(A, req-1) --> subscribe GET A
context null --> switchMap unsubscribe GET A
                 --> EMPTY (không gửi GET mới)
```

Nếu viết `filter(context => context !== null)` **trước** `switchMap`, sự kiện logout không tới toán tử này; GET A vẫn có thể sống đến khi trả response. Reducer guard vẫn chặn dữ liệu cũ, nhưng Effect tốn request và tài nguyên không cần thiết. Để hủy đúng theo lifecycle, `null` phải là một **event chuyển inner sang EMPTY**, chứ không bị lọc bỏ sớm.

### `Load Started` được phát khi nào?

`concat(of(loadStarted), defer(() => load(...)).pipe(...))` bảo đảm action loading được phát **trước khi** một response đồng bộ của fake HTTP có thể thành công. Effect phát `Load Started`; reducer nhận action này và đặt `activeRequestId`. Sau đó mới subscribe GET để nhận kết quả. Nhờ vậy response success có thể vượt guard `requestId` ngay cả trong test dùng `of(items)` phát tức thì.

### Tại sao dùng `defer`?

`defer(() => load(workspaceId))` gọi adapter **khi inner thực sự được subscribe**, nằm dưới `catchError`. Nếu adapter fake hoặc code tích hợp lỡ ném lỗi đồng bộ, lỗi ấy được đưa vào luồng error của Observable và chuyển thành `loadFailed` thay vì làm hỏng toàn bộ Effect. API production vẫn nên trả Observable đúng hợp đồng, không tự ném lỗi theo đường imperative.

### Tại sao cần `concatLatestFrom`?

Reducer đã xử lý `SessionActions.contextChanged` trước khi Effects nhận action. `concatLatestFrom` lấy state đã áp dụng từ selector `selectContext` tại lúc action được xử lý bởi Effect. Nó không dùng giá trị mutable global không liên quan đến Store.

`RequestIdFactory` minh họa một coordinator **một instance** phát ID không lặp trong vòng đời ấy. Production có thể dùng ID theo phiên, UUID hoặc sequence number có owner rõ; không tạo requestId trong reducer/selector vì cần giữ tính thuần và tái hiện được của chúng.

### Đã xử lý event context trùng chưa?

`distinctUntilChanged(sameContext)` chỉ áp dụng cho chuỗi **`Context Changed`**, vì vậy coordinator lỡ phát hai sự kiện cùng workspace/generation liên tiếp không gây hai lượt tải. `Reload Clicked` vẫn đi qua nhánh riêng và **luôn** bắt đầu lượt mới, kể cả context giống hệt.

Điều kiện để chiến lược này đúng: **generation phải tăng khi phạm vi/phiên bị thay thế**. Nếu một coordinator phát lại cùng `workspaceId/generation` sau logout nhưng muốn coi đó là phiên mới, lỗi nằm ở hợp đồng cấp generation; reducer và Effect không thể đoán được ý định từ một payload không phân biệt được.

### Vì sao vẫn cần reducer guard nếu `switchMap` đã hủy?

`switchMap` quản lý **một subscription** trong Effect. Nhưng một action `loadSucceeded` cũ còn có thể đến từ websocket, replay, cache, một Effect khác hoặc một luồng chưa được hủy đúng. Reducer guard là tuyến bảo vệ cuối trước khi state bị ghi.

**Không xem reducer guard là kiểm tra quyền truy cập.** Nếu backend trả dữ liệu người dùng không có quyền, reducer không thể tự biến nó thành an toàn. Server phải enforce authorization; client guard bảo vệ tính nhất quán của UI và ngăn action lỗi thời.

## 11. Đăng ký Store/Effects và giới hạn scope

Với standalone Angular, đăng ký Store và feature/Effects một lần tại scope phù hợp:

```ts
// app.config.ts
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore, provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { workspaceFeature } from './workspace.selectors';
import { loadWorkspace } from './workspace.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore(),
    provideState(workspaceFeature),
    provideEffects({ loadWorkspace }),
  ],
};
```

Ví dụ dùng NgRx Store + functional Effects phiên bản hỗ trợ `provideEffects` và `concatLatestFrom`. Trước khi copy vào dự án, kiểm tra sự tương thích của Angular/NgRx/RxJS và vị trí import `@ngrx/operators` trong phiên bản NgRx đang chạy.

**Tại sao ở root?** Vì `Session Coordinator` có thể dispatch `Context Changed` trước khi một route workspace được mở. Feature reducer và Effects cần đã được đăng ký để tiếp nhận action ấy. Nếu đăng ký feature tại route lazy, action xảy ra **trước khi feature tồn tại** có thể bị bỏ lỡ ở tầng feature; khi route kích hoạt, cần một action **khởi tạo từ session context hiện hành** hoặc cơ chế hydration có kiểm soát, không giả định NgRx tự replay mọi action cũ.

### Có nên đăng ký lại feature khi chuyển tài khoản?

Không. Thay account/workspace bằng một **action đổi context** thường an toàn hơn việc unregister/register reducer khi người dùng đổi phiên. Đăng ký đúng scope, rồi reset dữ liệu riêng có ý thức. Nếu route bị destroy, nhớ xem lại ownership của subscription/cache ở service root và effect; **destroy component không xóa Store root**.

## 12. Component Signals: render theo Store, không giữ bản sao dữ liệu cũ

Một component dùng `store.selectSignal(selectWorkspaceVm)` để đọc state hiện hành. FormControl chỉ giữ **bản nháp tìm kiếm**, còn bộ lọc đã áp dụng nằm trong Store.

```ts
// workspace-page.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { Store } from '@ngrx/store';

import { workspaceFeature, selectWorkspaceVm } from './workspace.selectors';
import { WorkspacePageActions } from './workspace.actions';
import { sameContext } from './workspace.model';
import type { WorkspaceContext } from './workspace.model';

@Component({
  selector: 'app-workspace-page',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h1>Công việc trong workspace</h1>

    @if (vm().context === null) {
      <p>Chưa chọn workspace hoặc phiên đã kết thúc.</p>
    } @else {
      <form (submit)="applySearch($event)">
        <label for="work-query">Tìm công việc</label>
        <input
          id="work-query"
          type="search"
          [formControl]="queryDraft"
        />
        <button type="submit">Tìm</button>
      </form>

      <label>
        <input
          id="open-only"
          type="checkbox"
          [checked]="vm().openOnly"
          (change)="toggleOpenOnly($event)"
        />
        Chỉ hiển thị việc đang mở
      </label>

      <button type="button" id="reset-view" (click)="resetView()">
        Đặt lại bộ lọc
      </button>
      <button type="button" id="reload" (click)="reload()">
        Tải lại dữ liệu
      </button>

      @if (vm(); as view) {
        @switch (view.status) {
          @case ('idle') {
            <p>Chưa bắt đầu tải danh sách.</p>
          }
          @case ('loading') {
            <p role="status">Đang tải công việc...</p>
          }
          @case ('failed') {
            <p role="alert">{{ view.error }}</p>
          }
          @case ('ready') {
            @if (view.items.length === 0) {
              <p>Không có công việc phù hợp.</p>
            } @else {
              <ul>
                @for (item of view.items; track item.id) {
                  <li>
                    <button
                      type="button"
                      [attr.data-item-id]="item.id"
                      [attr.aria-pressed]="view.selectedItem?.id === item.id"
                      (click)="selectItem(item.id)"
                    >{{ item.title }}</button>
                  </li>
                }
              </ul>
            }
          }
        }
        @if (view.status === 'ready') {
          @if (view.selectedItem; as selected) {
            <aside aria-label="Chi tiết công việc">
              <strong>{{ selected.title }}</strong>
            </aside>
          }
        }
      }
    }
  `,
})
export class WorkspacePageComponent {
  private readonly store = inject(Store);
  private lastContext: WorkspaceContext | null = null;
  private lastAppliedQuery = '';

  readonly vm = this.store.selectSignal(selectWorkspaceVm);
  readonly queryDraft = new FormControl('', { nonNullable: true });

  constructor() {
    // Context đổi PHẢI xóa draft cũ, kể cả khi query applied vẫn là ''.
    // Query applied đổi cũng phải đồng bộ, không phát form event giả.
    this.store.select(workspaceFeature.selectWorkspaceState).pipe(
      takeUntilDestroyed(),
    ).subscribe(state => {
      const contextChanged = !sameContext(this.lastContext, state.context);
      const queryChanged = state.query !== this.lastAppliedQuery;
      if (contextChanged || queryChanged) {
        this.queryDraft.setValue(state.query, { emitEvent: false });
      }
      this.lastContext = state.context;
      this.lastAppliedQuery = state.query;
    });
  }

  applySearch(event: Event): void {
    event.preventDefault();
    this.store.dispatch(WorkspacePageActions.searchChanged({
      query: this.queryDraft.value,
    }));
  }

  toggleOpenOnly(event: Event): void {
    const input = event.target as HTMLInputElement;
    this.store.dispatch(WorkspacePageActions.openOnlyChanged({
      enabled: input.checked,
    }));
  }

  selectItem(itemId: string): void {
    this.store.dispatch(WorkspacePageActions.itemSelected({ itemId }));
  }

  resetView(): void {
    // Xóa cả draft chưa commit; reducer có thể no-op nếu applied query là ''.
    this.queryDraft.setValue('', { emitEvent: false });
    this.store.dispatch(WorkspacePageActions.viewReset());
  }

  reload(): void {
    this.store.dispatch(WorkspacePageActions.reloadClicked());
  }
}
```

**Cách hoạt động:**

1. Component **không** dispatch `contextChanged`: ngữ cảnh do tầng xác thực/chọn workspace quyết định.
2. Khi context là `null`, template không hiển thị danh sách hoặc bộ lọc riêng.
3. Khi context đổi, reducer xóa dữ liệu cũ ngay; Signal VM phản ánh state mới theo cơ chế Angular change detection, sau đó Effect mới tải dữ liệu.
4. `View Reset` chỉ thay filter/selection; component không phát GET vì nút reset không đồng nghĩa reload.
5. `Reload Clicked` tạo một ý định tải khác với context hiện hành; Effect đặt `loading` qua `Load Started`.
6. `AsyncPipe` hoặc `selectSignal` có thể dùng cho consumer Store. Ở đây `selectSignal` tránh việc tự subscribe rồi chép VM sang WritableSignal khác.

**Hai lưu ý về ngữ nghĩa UI:**

- `FormControl` giữ bản nháp cho đến khi bấm Tìm. Nếu user đang gõ một từ dài, reducer không trim sau từng phím để làm mất dấu cách cuối hoặc vị trí con trỏ.
- Tách bản nháp (form) và applied query (Store) là chủ đích. Khi một actor khác reset query trong Store, subscription với `emitEvent:false` đồng bộ form. **Phải quan sát cả context**: nếu W-A và W-B đều có applied query `''`, chỉ subscribe `selectQuery` sẽ bỏ sót lần chuyển phiên và để lộ bản nháp W-A chưa submit. `View Reset` cũng xóa draft trực tiếp để xử lý ca reducer không đổi state vì filter đã mặc định. Nếu UX muốn giữ draft qua một số thay đổi không liên quan, cần chính sách “draft đang chỉnh” riêng và test chuyển ngữ cảnh.

### Điều kiện template an toàn

Trong Angular control-flow template, khi cần truy cập `selectedItem` có thể `null`, hãy guard trước và đặt alias cho giá trị đã có:

```html
@if (vm().status === 'ready') {
  @if (vm().selectedItem; as item) {
    <aside aria-label="Chi tiết công việc">
      {{ item.title }}
    </aside>
  }
}
```

Đoạn nested `@if` này cũng đã được sử dụng trong template đầy đủ phía trên. Nó giúp Angular có kiểu `item` đã được narrow rõ ràng trước khi đọc `title`.

## 13. Reset state ở nhiều feature và giới hạn của meta-reducer

Trong ứng dụng lớn, logout có thể cần xóa cùng lúc `workspace`, giỏ hàng, thông báo riêng, cache feature và dữ liệu phân quyền. Có hai cách tổ chức phổ biến:

| Cách | Điểm mạnh | Lưu ý |
| --- | --- | --- |
| **Mỗi feature reducer xử lý chung `SessionActions.contextChanged`** | Thấy rõ field nào bị xóa/giữ; dễ test, phù hợp policy khác nhau theo feature. | Cần rà soát để không bỏ sót feature riêng khi thêm mới. |
| **Meta-reducer ở root reset một nhóm state khi logout** | Có một điểm chặn chung cho nhiều feature; hữu ích với reset rộng. | Nếu reset *toàn bộ* không kiểm soát, có thể xóa cả settings công khai hoặc context auth mới; dễ gây circular policy và vấn đề rehydration. |

Với module đang học về **Action và reducer**, ưu tiên bắt đầu từ **feature reducer tường minh**, chỉ dùng meta-reducer sau khi xác định các phạm vi reset và vòng đời feature.

### Ý tưởng meta-reducer, không áp dụng mù quáng

```ts
// Phác thảo cho một root reducer đã có AppState,
// minh họa chứ không phải cấu hình cần copy vào app ở trên.
import type { Action, ActionReducer } from '@ngrx/store';
import { SessionActions } from './workspace.actions';

function resetRootOnLogout<State>(
  reducer: ActionReducer<State>,
): ActionReducer<State> {
  return (state, action: Action) => {
    if (action.type === SessionActions.contextChanged.type) {
      const changed = action as ReturnType<
        typeof SessionActions.contextChanged
      >;
      if (changed.context === null) {
        return reducer(undefined, action);
      }
    }
    return reducer(state, action);
  };
}
```

**Không nên dùng nguyên mẫu này trong production mà không thiết kế lại:** nó reset **tất cả reducer được wrap**, kể cả settings công khai; nếu action logout đồng thời cần cập nhật một feature auth theo cách riêng, trình tự reducer có thể quan trọng. Với một số ứng dụng có router state, SSR, persistence và lazy features, reset toàn bộ root không phải hợp đồng đúng. Ngoài ra, action `contextChanged(W-B)` cũng cần xóa state riêng nhưng không phải `null`; meta-reducer mẫu chỉ xử lý logout. Hãy viết test với cả *switch account* và *logout*, không chỉ test thao tác logout.

### Không chỉ Store cần reset

Một hard reset thực tế còn phải xem xét:

- Cache HTTP/resource/`shareReplay` ở service root gắn với user/tenant.
- In-flight request và retry/backoff timers do component hoặc Effect sở hữu.
- IndexedDB/localStorage/sessionStorage chứa dữ liệu phiên cũ.
- FormControl và Signal cục bộ của component **đang sống**.
- Một tab khác dùng cùng tài khoản/session.
- Service worker/offline cache và các nguồn dữ liệu được phép tồn tại sau logout.

Reducer reset **không** tự xóa những nơi lưu trữ này. Ownership và trách nhiệm cleanup cần được phân chia cho các service/cache/controller tương ứng. Nếu UI cần bảo đảm không hiện dữ liệu phiên cũ, test phải quan sát **từng nguồn dữ liệu có thể đưa nội dung cũ trở lại**.

## 14. Timeline quan trọng: cùng workspace nhưng khác phiên

Xét chuỗi:

```text
T0 Session xác nhận W-A, generation=7
   -> contextChanged(W-A,7)
   -> reducer hard reset, context=(W-A,7), items=[]
   -> Effect loadStarted(7,req-1), GET A pending

T1 Người dùng logout
   -> contextChanged(null)
   -> reducer xóa items/filter/selection/requestId
   -> Effect unsubscribe GET A, không phát GET mới

T2 Người dùng login lại W-A, generation=8
   -> contextChanged(W-A,8)
   -> reducer reset và giữ context mới
   -> Effect loadStarted(8,req-2), GET A của phiên mới

T3 Một nguồn khác dispatch:
   loadSucceeded(7,req-1,[A01,A02])
   -> reducer bỏ qua vì 7 !== 8

T4 GET mới thành công:
   loadSucceeded(8,req-2,[A01])
   -> reducer nhận, state.ready với [A01]
```

Nếu reducer chỉ so `workspaceId === 'W-A'`, action T3 có thể được chấp nhận sai. Nếu chỉ dùng `switchMap`, T3 từ một Effect khác hoặc cache có thể vượt qua vì không thuộc cùng subscription. Nếu chỉ dùng guard mà không unsubscribe, HTTP cũ vẫn tốn tài nguyên; **kết hợp cả hai** cho tính nhất quán và quản lý vòng đời tốt hơn.

### Vì sao logout vẫn phải là action dù không còn context?

`contextChanged(null)` không phải “không có sự kiện”. Nó là **sự kiện kết thúc ngữ cảnh**, có nhiệm vụ hủy GET đang chờ và làm feature rỗng. Nếu middleware lọc `null` trước luồng điều phối, Effect sẽ bỏ qua tín hiệu cleanup. Nhánh `switchMap(() => EMPTY)` ở phần 10 xử lý đúng ý nghĩa này.

## 15. Unit test reducer: soft reset không được xóa dữ liệu

Reducer có tính thuần, nên bước kiểm tra đầu tiên **không cần Angular TestBed, HttpClient hay clock**. Ta viết helper dựng state đúng theo chuỗi action đã được xác nhận:

```ts
// workspace.reducer.spec.ts
import {
  INITIAL_WORKSPACE_STATE,
  ITEMS_A,
  ITEMS_B,
} from './workspace.model';
import type { WorkspaceState } from './workspace.model';
import { workspaceReducer } from './workspace.reducer';
import {
  SessionActions,
  WorkspacePageActions,
  WorkspaceApiActions,
} from './workspace.actions';
import { filterItems } from './workspace.rules';

const CTX_A = { workspaceId: 'W-A', generation: 7 } as const;
const CTX_B = { workspaceId: 'W-B', generation: 8 } as const;

function readyA(): WorkspaceState {
  let state = workspaceReducer(
    INITIAL_WORKSPACE_STATE,
    SessionActions.contextChanged({ context: CTX_A }),
  );
  state = workspaceReducer(state,
    WorkspaceApiActions.loadStarted({
      generation: 7,
      requestId: 'req-A',
    }),
  );
  return workspaceReducer(state,
    WorkspaceApiActions.loadSucceeded({
      generation: 7,
      requestId: 'req-A',
      items: ITEMS_A,
    }),
  );
}

function assertStateInvariant(state: WorkspaceState): void {
  if (state.context === null) {
    expect(state).toEqual(INITIAL_WORKSPACE_STATE);
    return;
  }

  if (state.status === 'loading') {
    expect(state.activeRequestId).not.toBeNull();
  } else {
    expect(state.activeRequestId).toBeNull();
  }

  if (state.selectedId !== null) {
    expect(state.status).toBe('ready');
    expect(filterItems(
      state.items,
      state.query,
      state.openOnly,
    ).some(item => item.id === state.selectedId)).toBeTrue();
  }
}

describe('workspaceReducer: reset và ngữ cảnh', () => {
  it('reset view giữ nguyên dữ liệu đã tải và ngữ cảnh', () => {
    let state = readyA();
    state = workspaceReducer(state,
      WorkspacePageActions.searchChanged({ query: 'Chuẩn' }),
    );
    state = workspaceReducer(state,
      WorkspacePageActions.itemSelected({ itemId: 'A01' }),
    );
    expect(state.selectedId).toBe('A01');

    const itemsBeforeReset = state.items;
    const next = workspaceReducer(state, WorkspacePageActions.viewReset());

    expect(next.query).toBe('');
    expect(next.openOnly).toBeFalse();
    expect(next.selectedId).toBeNull();
    expect(next.context).toBe(CTX_A);
    expect(next.items).toBe(itemsBeforeReset);
    expect(next.status).toBe('ready');
    expect(next.activeRequestId).toBeNull();
    assertStateInvariant(next);
  });

  it('reset view không hủy một lượt GET đang tải', () => {
    let state = readyA();
    state = workspaceReducer(state,
      WorkspacePageActions.searchChanged({ query: 'Chuẩn' }),
    );
    state = workspaceReducer(state, WorkspaceApiActions.loadStarted({
      generation: 7,
      requestId: 'req-reload',
    }));

    const next = workspaceReducer(state, WorkspacePageActions.viewReset());
    expect(next.query).toBe('');
    expect(next.status).toBe('loading');
    expect(next.activeRequestId).toBe('req-reload');
    expect(next.items).toBe(state.items);
    assertStateInvariant(next);
  });

  it('reset khi đã mặc định là no-op, giữ cùng state reference', () => {
    const ready = readyA();
    const next = workspaceReducer(ready,
      WorkspacePageActions.viewReset(),
    );
    expect(next).toBe(ready);
  });

  it('chọn item không tồn tại hoặc nằm ngoài bộ lọc thì không đổi', () => {
    let state = readyA();
    state = workspaceReducer(state,
      WorkspacePageActions.openOnlyChanged({ enabled: true }),
    );
    expect(workspaceReducer(state,
      WorkspacePageActions.itemSelected({ itemId: 'A02' }),
    )).toBe(state); // A02 là việc đã đóng.

    const selected = workspaceReducer(state,
      WorkspacePageActions.itemSelected({ itemId: 'A01' }),
    );
    expect(selected.selectedId).toBe('A01');
    expect(selected.items).toBe(state.items);
    assertStateInvariant(selected);
  });

  it('đổi query xóa selection dù GET không đổi', () => {
    let state = readyA();
    state = workspaceReducer(state,
      WorkspacePageActions.itemSelected({ itemId: 'A01' }),
    );
    const next = workspaceReducer(state,
      WorkspacePageActions.searchChanged({ query: 'Thiết bị' }),
    );
    expect(next.query).toBe('Thiết bị');
    expect(next.selectedId).toBeNull();
    expect(next.items).toBe(state.items);
    expect(next.status).toBe('ready');
    assertStateInvariant(next);
  });
});
```

**Những bài test này phân biệt reset view với hard reset**: mảng dữ liệu đang sở hữu ở workspace hiện hành được giữ, active GET không bị mất chỉ vì người dùng đưa bộ lọc về mặc định, và reducer vẫn giữ tất cả bất biến selection/filter.

### Vì sao không để reducer tự dispatch GET khi reset?

Vì reducer là hàm thuần và theo hợp đồng của bài, lọc được áp dụng **trên danh sách đã tải**. Nếu ứng dụng thực hiện server-side filtering, `View Reset` có thể đồng thời là ý định thay query của GET; khi đó Effect cần nhận action tương ứng hoặc một action tìm kiếm riêng, nhưng không được gọi HTTP **ngay trong reducer**.

## 16. Unit test hard reset: không có dữ liệu W-A sau khi đổi W-B

Ta phải kiểm tra cả dữ liệu, bộ lọc, selection, lỗi, active request ID và status, **không chỉ mỗi `context.workspaceId`**.

```ts
describe('workspaceReducer: hard reset', () => {
  it('chuyển workspace xóa dữ liệu/bộ lọc/lựa chọn cũ', () => {
    let state = readyA();
    state = workspaceReducer(state,
      WorkspacePageActions.searchChanged({ query: 'Chuẩn' }),
    );
    state = workspaceReducer(state,
      WorkspacePageActions.itemSelected({ itemId: 'A01' }),
    );
    expect(state.selectedId).toBe('A01');

    state = workspaceReducer(state, SessionActions.contextChanged({
      context: CTX_B,
    }));

    expect(state).toEqual({
      ...INITIAL_WORKSPACE_STATE,
      context: CTX_B,
    });
    expect(state.items).toEqual([]);
    expect(state.query).toBe('');
    expect(state.openOnly).toBeFalse();
    expect(state.selectedId).toBeNull();
    expect(state.status).toBe('idle');
    expect(state.error).toBeNull();
    expect(state.activeRequestId).toBeNull();
    assertStateInvariant(state);
  });

  it('logout reset về trạng thái ban đầu ngay khi còn GET pending', () => {
    let state = readyA();
    state = workspaceReducer(state, WorkspaceApiActions.loadStarted({
      generation: 7,
      requestId: 'req-pending',
    }));

    const loggedOut = workspaceReducer(
      state,
      SessionActions.contextChanged({ context: null }),
    );
    expect(loggedOut).toEqual(INITIAL_WORKSPACE_STATE);
    assertStateInvariant(loggedOut);
  });

  it('đổi context cùng workspace nhưng generation mới vẫn reset', () => {
    const ready = readyA();
    const newGeneration = workspaceReducer(
      ready,
      SessionActions.contextChanged({
        context: { workspaceId: 'W-A', generation: 9 },
      }),
    );

    expect(newGeneration.items).toEqual([]);
    expect(newGeneration.status).toBe('idle');
    expect(newGeneration.context).toEqual({
      workspaceId: 'W-A',
      generation: 9,
    });
    assertStateInvariant(newGeneration);
  });

  it('cùng workspace và generation thật sự không đổi thì giữ state', () => {
    const ready = readyA();
    const repeated = workspaceReducer(
      ready,
      SessionActions.contextChanged({
        context: { workspaceId: 'W-A', generation: 7 },
      }),
    );

    expect(repeated).toBe(ready);
  });
});
```

Test **đổi W-A thế hệ 7 sang W-A thế hệ 9** là ca không thể bỏ qua: nếu viết reducer chỉ so `workspaceId` mà quên generation, dữ liệu cũ có thể vượt qua ranh giới đăng xuất/đăng nhập lại.

### Test lỗi cũng cần xóa khi hard reset

Lỗi HTTP của W-A có thể chứa thông báo đặc thù. Dù message đã được chuyển sang chuỗi an toàn, nó vẫn gắn với context. Kiểm tra chuỗi:

```ts
let state = readyA();
state = workspaceReducer(state, WorkspaceApiActions.loadStarted({
  generation: 7, requestId: 'req-fail',
}));
state = workspaceReducer(state, WorkspaceApiActions.loadFailed({
  generation: 7,
  requestId: 'req-fail',
  message: 'Không thể tải công việc của workspace.',
}));
expect(state.status).toBe('failed');
expect(state.error).not.toBeNull();

const next = workspaceReducer(state, SessionActions.contextChanged({
  context: CTX_B,
}));
expect(next.error).toBeNull();
expect(next.status).toBe('idle');
```

Các biến `CTX_B` và helper đã có từ khối unit test trước. Không dùng raw `HttpErrorResponse.message` có thể chứa dữ liệu ngoài dự kiến làm message hiển thị trực tiếp cho người dùng.

## 17. Guard kết quả: khác generation hoặc sai requestId phải là no-op

Việc reset state ngay khi đổi context bảo vệ **thời điểm chuyển**, còn response cũ cần được từ chối ở **thời điểm nhận kết quả**.

```ts
describe('workspaceReducer: chặn action kết quả cũ', () => {
  it('không nhận success của W-A sau khi đã chuyển sang W-B', () => {
    let state = workspaceReducer(
      INITIAL_WORKSPACE_STATE,
      SessionActions.contextChanged({ context: CTX_A }),
    );
    state = workspaceReducer(state, WorkspaceApiActions.loadStarted({
      generation: 7, requestId: 'req-A',
    }));

    state = workspaceReducer(state, SessionActions.contextChanged({
      context: CTX_B,
    }));
    const afterSwitch = state;

    state = workspaceReducer(state, WorkspaceApiActions.loadSucceeded({
      generation: 7,
      requestId: 'req-A',
      items: ITEMS_A,
    }));
    expect(state).toBe(afterSwitch); // Kể cả reference không đổi.
    expect(state.items).toEqual([]);
    assertStateInvariant(state);
  });

  it('sai requestId trong cùng generation cũng bị bỏ qua', () => {
    let state = workspaceReducer(
      INITIAL_WORKSPACE_STATE,
      SessionActions.contextChanged({ context: CTX_A }),
    );
    state = workspaceReducer(state, WorkspaceApiActions.loadStarted({
      generation: 7, requestId: 'req-1',
    }));
    state = workspaceReducer(state, WorkspaceApiActions.loadStarted({
      generation: 7, requestId: 'req-2',
    }));

    const active = state;
    const stale = workspaceReducer(state,
      WorkspaceApiActions.loadSucceeded({
        generation: 7,
        requestId: 'req-1',
        items: ITEMS_A,
      }),
    );
    expect(stale).toBe(active);
    expect(stale.status).toBe('loading');
    expect(stale.activeRequestId).toBe('req-2');

    const ready = workspaceReducer(stale,
      WorkspaceApiActions.loadSucceeded({
        generation: 7,
        requestId: 'req-2',
        items: ITEMS_A,
      }),
    );
    expect(ready.items.map(item => item.id)).toEqual(['A01', 'A02']);
    expect(ready.status).toBe('ready');
    expect(ready.activeRequestId).toBeNull();
    assertStateInvariant(ready);
  });

  it('lỗi của request cũ không làm hỏng request mới', () => {
    let state = workspaceReducer(
      INITIAL_WORKSPACE_STATE,
      SessionActions.contextChanged({ context: CTX_A }),
    );
    state = workspaceReducer(state, WorkspaceApiActions.loadStarted({
      generation: 7, requestId: 'req-A',
    }));
    state = workspaceReducer(state, WorkspaceApiActions.loadStarted({
      generation: 7, requestId: 'req-B',
    }));

    const afterNewStart = state;
    state = workspaceReducer(state, WorkspaceApiActions.loadFailed({
      generation: 7,
      requestId: 'req-A',
      message: 'Lỗi cũ',
    }));
    expect(state).toBe(afterNewStart);
    expect(state.error).toBeNull();

    state = workspaceReducer(state, WorkspaceApiActions.loadSucceeded({
      generation: 7,
      requestId: 'req-B',
      items: ITEMS_A,
    }));
    expect(state.status).toBe('ready');
    assertStateInvariant(state);
  });

  it('sau logout, cả success lẫn failed của lượt cũ đều bị bỏ', () => {
    const loggedOut = workspaceReducer(
      readyA(),
      SessionActions.contextChanged({ context: null }),
    );
    const afterSuccess = workspaceReducer(loggedOut,
      WorkspaceApiActions.loadSucceeded({
        generation: 7, requestId: 'req-A', items: ITEMS_A,
      }),
    );
    const afterFailure = workspaceReducer(afterSuccess,
      WorkspaceApiActions.loadFailed({
        generation: 7, requestId: 'req-A', message: 'Không thành công',
      }),
    );
    expect(afterSuccess).toBe(loggedOut);
    expect(afterFailure).toBe(loggedOut);
  });
});
```

**Điểm cốt lõi:** không chỉ success, **failure của request cũ cũng phải bị loại**. Nếu không, một lỗi 503 của W-A có thể xuất hiện như lỗi của W-B, khiến UI hiển thị thông báo sai hoặc vô tình kết thúc trạng thái loading mới.

## 18. Kiểm thử selector: data reset và no-op emission

Reducer đã đúng không có nghĩa selector/consumer được nối đúng. Selector có thể vô tình chọn từ một cache toàn cục thay vì feature state mới.

```ts
// workspace.selectors.spec.ts
import {
  selectVisibleItems,
  selectSelectedItem,
  selectWorkspaceVm,
} from './workspace.selectors';
import { INITIAL_WORKSPACE_STATE, ITEMS_A } from './workspace.model';
import type { WorkspaceState } from './workspace.model';
import { workspaceReducer } from './workspace.reducer';
import { SessionActions, WorkspaceApiActions } from './workspace.actions';

function readyA(): WorkspaceState {
  let state = workspaceReducer(
    INITIAL_WORKSPACE_STATE,
    SessionActions.contextChanged({
      context: { workspaceId: 'W-A', generation: 7 },
    }),
  );
  state = workspaceReducer(state, WorkspaceApiActions.loadStarted({
    generation: 7, requestId: 'selector-test',
  }));
  return workspaceReducer(state, WorkspaceApiActions.loadSucceeded({
    generation: 7, requestId: 'selector-test', items: ITEMS_A,
  }));
}

describe('workspace selectors', () => {
  it('chỉ dẫn xuất item khớp query và trạng thái mở', () => {
    const state = {
      ...readyA(),
      query: 'Chuẩn',
      openOnly: true,
      selectedId: 'A01',
    };
    const root = { workspace: state };

    expect(selectVisibleItems(root).map(item => item.id))
      .toEqual(['A01']);
    expect(selectSelectedItem(root)?.id).toBe('A01');

    const vm = selectWorkspaceVm(root);
    expect(vm.context?.workspaceId).toBe('W-A');
    expect(vm.items.map(item => item.id)).toEqual(['A01']);
    expect(vm.selectedItem?.id).toBe('A01');
    expect(vm.status).toBe('ready');
  });

  it('khi hard reset, consumer không nhìn thấy dữ liệu cũ', () => {
    const root = {
      workspace: {
        ...readyA(),
        context: null,
        items: [],
        query: '',
        openOnly: false,
        selectedId: null,
        status: 'idle' as const,
        error: null,
        activeRequestId: null,
      },
    };

    const vm = selectWorkspaceVm(root);
    expect(vm.context).toBeNull();
    expect(vm.items).toEqual([]);
    expect(vm.selectedItem).toBeNull();
  });
});
```

Helper `readyA` được định nghĩa ngay trong `workspace.selectors.spec.ts` để đoạn test **tự chứa**, không cần import file tiện ích ngoài ví dụ. Trong dự án thực, nếu các spec dùng chung helper, có thể chuyển nó vào test utilities do dự án sở hữu; đây không phải yêu cầu tạo tệp trong tác vụ bài học.

Một selector test không thể thay thế unit test reducer: nếu test tự tạo root giả có `items=[]` mà không đi qua `contextChanged`, nó chỉ chứng minh selector đã đọc đúng root giả. Kết hợp với reducer sequence test mới chứng minh **hành động reset thực sự tạo ra nguồn dữ liệu mới**.

## 19. Integration test Store thật: reset đi tới Observable consumer

Không cần Effect hoặc HTTP để kiểm tra luồng đồng bộ **dispatch → reducer → selector → Store consumer**:

```ts
// workspace.store.spec.ts
import { TestBed } from '@angular/core/testing';
import { Store, provideState, provideStore } from '@ngrx/store';
import { workspaceFeature, selectVisibleItems } from './workspace.selectors';
import {
  SessionActions,
  WorkspacePageActions,
  WorkspaceApiActions,
} from './workspace.actions';
import { ITEMS_A } from './workspace.model';

describe('Store reset sequence (không có Effects)', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore(),
        provideState(workspaceFeature),
      ],
    });
  });

  it('consumer nhận dữ liệu A, rồi xóa ngay khi chuyển context', () => {
    const store = TestBed.inject(Store);
    const seen: string[] = [];
    const sub = store.select(selectVisibleItems).subscribe(items => {
      seen.push(items.map(item => item.id).join(','));
    });

    store.dispatch(SessionActions.contextChanged({
      context: { workspaceId: 'W-A', generation: 7 },
    }));
    store.dispatch(WorkspaceApiActions.loadStarted({
      generation: 7, requestId: 'req-A',
    }));
    store.dispatch(WorkspaceApiActions.loadSucceeded({
      generation: 7, requestId: 'req-A', items: ITEMS_A,
    }));
    expect(seen.at(-1)).toBe('A01,A02');

    store.dispatch(WorkspacePageActions.searchChanged({ query: 'Chuẩn' }));
    expect(seen.at(-1)).toBe('A01');

    store.dispatch(WorkspacePageActions.viewReset());
    expect(seen.at(-1)).toBe('A01,A02');

    store.dispatch(SessionActions.contextChanged({
      context: { workspaceId: 'W-B', generation: 8 },
    }));
    expect(seen.at(-1)).toBe(''); // Không còn A01/A02.

    store.dispatch(WorkspaceApiActions.loadSucceeded({
      generation: 7, requestId: 'req-A', items: ITEMS_A,
    }));
    expect(seen.at(-1)).toBe(''); // Kết quả stale không quay lại.

    sub.unsubscribe();
  });
});
```

**Giới hạn:** không đăng ký Effects nên action `Context Changed` chỉ được reducer xử lý. Test dùng `Load Started`/`Load Succeeded` do chính test dispatch để tập trung kiểm tra state và consumer. Test này không chứng minh request bị hủy ở HTTP; phần tiếp theo kiểm tra điều đó.

## 20. Marble test cho Effect: logout thật sự hủy lượt GET đang chờ

Hàm `buildWorkspaceLoadActions` nhận luồng context, hàm GET và bộ sinh request ID nên có thể được kiểm thử bằng `TestScheduler` mà không cần tạo Angular component hoặc truy cập server.

### Case A: W-A → logout → W-B, kết quả W-A không được phát

```ts
// workspace.effects.spec.ts
import { TestScheduler } from 'rxjs/testing';
import {
  buildWorkspaceLoadActions,
} from './workspace.effects';
import { WorkspaceApiActions } from './workspace.actions';
import { ITEMS_A, ITEMS_B } from './workspace.model';

describe('buildWorkspaceLoadActions', () => {
  it('logout hủy request A và phiên B chỉ nhận kết quả B', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({
      hot,
      cold,
      expectObservable,
      expectSubscriptions,
    }) => {
      const ctxA = { workspaceId: 'W-A', generation: 7 };
      const ctxB = { workspaceId: 'W-B', generation: 8 };
      const contexts$ = hot('-a----n----b----|', {
        a: ctxA,
        n: null,
        b: ctxB,
      });

      const requestA$ = cold('--------x|', { x: ITEMS_A });
      const requestB$ = cold('--y|', { y: ITEMS_B });
      let counter = 0;

      const output$ = buildWorkspaceLoadActions(
        contexts$,
        workspaceId => workspaceId === 'W-A'
          ? requestA$
          : requestB$,
        () => 'req-' + (++counter),
      );

      expectObservable(output$).toBe('-s---------t-u--|', {
        s: WorkspaceApiActions.loadStarted({
          generation: 7, requestId: 'req-1',
        }),
        t: WorkspaceApiActions.loadStarted({
          generation: 8, requestId: 'req-2',
        }),
        u: WorkspaceApiActions.loadSucceeded({
          generation: 8,
          requestId: 'req-2',
          items: ITEMS_B,
        }),
      });

      // A: subscribe frame 1, logout ở frame 6.
      expectSubscriptions(requestA$.subscriptions).toBe('-^----!');
      // B: subscribe frame 11, complete ở frame 14.
      expectSubscriptions(requestB$.subscriptions)
        .toBe('-----------^--!');
    });
  });
});
```

**Đọc mốc thời gian:**

```text
Frame 1:  Context W-A/7 -> loadStarted(7, req-1), subscribe A
Frame 6:  Context null  -> unsubscribe A, không có GET khác
Frame 9:  A đáng lẽ phát, nhưng subscription đã đóng
Frame 11: Context W-B/8 -> loadStarted(8, req-2), subscribe B
Frame 13: B thành công  -> loadSucceeded(8, req-2, ITEMS_B)
Frame 16: contexts$ hoàn tất
```

Vì Effect **không phát** `loadSucceeded` cho A, ta bảo vệ được hành vi latest-wins tại nguồn. Nhưng reducer guard ở phần 7 vẫn cần thiết để đối phó những action kết quả được phát **ngoài Effect này**.

### Case B: GET lỗi rồi request mới vẫn chạy

```ts
it('HTTP lỗi của A không làm dừng Effect cho lượt B', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable }) => {
    const contexts$ = hot('-a----b------|', {
      a: { workspaceId: 'W-A', generation: 7 },
      b: { workspaceId: 'W-B', generation: 8 },
    });
    const requestA$ = cold('--#', undefined, new Error('HTTP 503'));
    const requestB$ = cold('--y|', { y: ITEMS_B });
    let counter = 0;

    const output$ = buildWorkspaceLoadActions(
      contexts$,
      id => id === 'W-A' ? requestA$ : requestB$,
      () => 'req-' + (++counter),
    );

    expectObservable(output$).toBe('-s-f--t-r----|', {
      s: WorkspaceApiActions.loadStarted({
        generation: 7, requestId: 'req-1',
      }),
      f: WorkspaceApiActions.loadFailed({
        generation: 7,
        requestId: 'req-1',
        message: 'Không thể tải công việc của workspace.',
      }),
      t: WorkspaceApiActions.loadStarted({
        generation: 8, requestId: 'req-2',
      }),
      r: WorkspaceApiActions.loadSucceeded({
        generation: 8, requestId: 'req-2', items: ITEMS_B,
      }),
    });
  });
});
```

Nếu `catchError` nằm sai ở **ngoài `switchMap`** rồi trả một `of(loadFailed)` hoàn tất, một lỗi GET A có thể làm toàn Effect ngừng theo dõi các context sau đó. B sẽ không tải được dù reducer đã reset. Việc bắt lỗi **ở inner `defer(...).pipe(...)`** giữ luồng context sống.

### Case C: `null` không được lọc trước `switchMap`

Khi test dùng `contexts$ = hot('-a----n----|')` với A là workspace hợp lệ và n là null, hãy xác nhận subscription của GET A kết thúc **ở frame n**, và không có GET mới sau n. Nếu chuyển `contexts$.pipe(filter(Boolean), switchMap(...))`, test cancellation sẽ đỏ vì logout không được truyền vào switchMap.

## 21. HTTP integration: Store thật + Effects thật + `HttpTestingController`

Marble test cho biết subscription đúng theo RxJS. Bài kiểm thử tích hợp cho biết adapter `HttpClient` thực sự tạo/hủy GET và Store đi qua đúng state.

```ts
// workspace.http.spec.ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideEffects } from '@ngrx/effects';
import { Store, provideState, provideStore } from '@ngrx/store';

import { workspaceFeature } from './workspace.selectors';
import { loadWorkspace } from './workspace.effects';
import { SessionActions, WorkspacePageActions, WorkspaceApiActions }
  from './workspace.actions';
import { ITEMS_A, ITEMS_B } from './workspace.model';
import type { WorkspaceState } from './workspace.model';

describe('Store + workspace Effect + HttpClient', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideStore(),
        provideState(workspaceFeature),
        provideEffects({ loadWorkspace }),
      ],
    });
  });

  it('W-A pending -> chuyển W-B -> GET A bị hủy -> chỉ nhận B', () => {
    const store = TestBed.inject(Store);
    const backend = TestBed.inject(HttpTestingController);
    const states: WorkspaceState[] = [];
    const sub = store.select(workspaceFeature.selectWorkspaceState)
      .subscribe(state => states.push(state));

    store.dispatch(SessionActions.contextChanged({
      context: { workspaceId: 'W-A', generation: 7 },
    }));
    const requestA = backend.expectOne('/api/workspaces/W-A/items');
    expect(states.at(-1)?.status).toBe('loading');
    expect(states.at(-1)?.items).toEqual([]);

    store.dispatch(SessionActions.contextChanged({
      context: { workspaceId: 'W-B', generation: 8 },
    }));
    expect(requestA.cancelled).toBeTrue();
    const requestB = backend.expectOne('/api/workspaces/W-B/items');

    requestB.flush(ITEMS_B);

    const state = states.at(-1)!;
    expect(state.context).toEqual({
      workspaceId: 'W-B', generation: 8,
    });
    expect(state.status).toBe('ready');
    expect(state.items.map(item => item.id)).toEqual(['B01', 'B02']);
    expect(state.selectedId).toBeNull();

    sub.unsubscribe();
    backend.verify({ ignoreCancelled: true });
  });

  it('logout hủy GET, reset state; action success W-A cũ bị bỏ', () => {
    const store = TestBed.inject(Store);
    const backend = TestBed.inject(HttpTestingController);
    let latest!: WorkspaceState;
    const sub = store.select(workspaceFeature.selectWorkspaceState)
      .subscribe(state => { latest = state; });

    store.dispatch(SessionActions.contextChanged({
      context: { workspaceId: 'W-A', generation: 7 },
    }));
    const requestA = backend.expectOne('/api/workspaces/W-A/items');
    const oldRequestId = latest.activeRequestId!;

    store.dispatch(SessionActions.contextChanged({ context: null }));
    expect(requestA.cancelled).toBeTrue();
    expect(latest.context).toBeNull();
    expect(latest.items).toEqual([]);
    expect(latest.status).toBe('idle');
    expect(latest.activeRequestId).toBeNull();

    // Giả lập một producer khác phát action của phiên cũ sau logout.
    const loggedOut = latest;
    store.dispatch(WorkspaceApiActions.loadSucceeded({
      generation: 7,
      requestId: oldRequestId,
      items: ITEMS_A,
    }));
    expect(latest).toBe(loggedOut);
    expect(latest.items).toEqual([]);

    backend.expectNone('/api/workspaces/W-A/items');
    sub.unsubscribe();
    backend.verify({ ignoreCancelled: true });
  });

  it('cùng context, nút reload tạo GET mới và thay lượt active', () => {
    const store = TestBed.inject(Store);
    const backend = TestBed.inject(HttpTestingController);

    store.dispatch(SessionActions.contextChanged({
      context: { workspaceId: 'W-A', generation: 7 },
    }));
    const oldRequest = backend.expectOne('/api/workspaces/W-A/items');

    store.dispatch(WorkspacePageActions.reloadClicked());
    expect(oldRequest.cancelled).toBeTrue();

    const newRequest = backend.expectOne('/api/workspaces/W-A/items');
    newRequest.flush(ITEMS_A);

    const states: WorkspaceState[] = [];
    const sub = store.select(workspaceFeature.selectWorkspaceState)
      .subscribe(state => states.push(state));
    expect(states.at(-1)?.items.map(item => item.id))
      .toEqual(['A01', 'A02']);
    expect(states.at(-1)?.status).toBe('ready');

    sub.unsubscribe();
    backend.verify({ ignoreCancelled: true });
  });

  it('GET lỗi đưa state về failed; reload sau lỗi vẫn hoạt động', () => {
    const store = TestBed.inject(Store);
    const backend = TestBed.inject(HttpTestingController);
    let latest!: WorkspaceState;
    const sub = store.select(workspaceFeature.selectWorkspaceState)
      .subscribe(state => { latest = state; });

    store.dispatch(SessionActions.contextChanged({
      context: { workspaceId: 'W-B', generation: 8 },
    }));
    backend.expectOne('/api/workspaces/W-B/items')
      .flush('unavailable', {
        status: 503,
        statusText: 'Service Unavailable',
      });

    expect(latest.status).toBe('failed');
    expect(latest.error).toBe('Không thể tải công việc của workspace.');

    store.dispatch(WorkspacePageActions.reloadClicked());
    expect(latest.status).toBe('loading');
    backend.expectOne('/api/workspaces/W-B/items').flush(ITEMS_B);

    expect(latest.status).toBe('ready');
    expect(latest.error).toBeNull();
    expect(latest.items.map(item => item.id)).toEqual(['B01', 'B02']);

    sub.unsubscribe();
    backend.verify();
  });
});
```

**Giải thích các giới hạn:**

- `requestA.cancelled` kiểm chứng unsubscribe/cancel trong Angular HTTP testing backend, **không** chứng minh server đã dừng xử lý.
- Test có quyền điều khiển response và thứ tự bằng `flush`, không phụ thuộc sleep thực tế.
- Trong dự án dùng runner/scheduler khác, cần đồng bộ hóa Store/Effects theo cấu hình Angular/NgRx đang chạy. Đừng biến một race test thành việc chờ `setTimeout(200)` rồi suy đoán.
- `backend.verify({ ignoreCancelled: true })` dùng có chủ đích khi test **đã xác minh request bị hủy**; không che request còn pending không mong đợi của lượt mới.

### Request cũ có thể trở lại sau khi đã gọi `cancelled` không?

Không nên cố `flush` một `TestRequest` đã bị hủy để “mô phỏng server về muộn”. Đó không phải cách đúng để kiểm thử một Observable đã đóng. Để mô phỏng **nguồn khác dispatch action cũ**, test trực tiếp reducer/Store bằng `WorkspaceApiActions.loadSucceeded` chứa generation và requestId cũ như phần 17 và test logout phía trên. Hai lớp kiểm thử này bổ sung nhau.

## 22. Kiểm thử DOM: reset phải phản ánh trong cả component đang sống

Store có thể reset đúng nhưng FormControl và các Signal cục bộ trong component vẫn giữ thông tin từ người dùng trước. Test DOM cần mô phỏng **component không bị destroy** khi Session Coordinator chuyển W-A sang W-B.

```ts
// workspace-page.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { Store, provideStore, provideState } from '@ngrx/store';
import { workspaceFeature } from './workspace.selectors';
import { WorkspacePageComponent } from './workspace-page.component';
import { SessionActions, WorkspaceApiActions } from './workspace.actions';
import { ITEMS_A, ITEMS_B } from './workspace.model';

describe('WorkspacePageComponent with real Store', () => {
  it('soft reset giữ item, hard reset xóa cả DOM và form draft', () => {
    TestBed.configureTestingModule({
      imports: [WorkspacePageComponent],
      providers: [provideStore(), provideState(workspaceFeature)],
    });

    const store = TestBed.inject(Store);
    const fixture = TestBed.createComponent(WorkspacePageComponent);
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Chưa chọn workspace');

    store.dispatch(SessionActions.contextChanged({
      context: { workspaceId: 'W-A', generation: 7 },
    }));
    store.dispatch(WorkspaceApiActions.loadStarted({
      generation: 7, requestId: 'r-A',
    }));
    store.dispatch(WorkspaceApiActions.loadSucceeded({
      generation: 7, requestId: 'r-A', items: ITEMS_A,
    }));
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Chuẩn bị bản phát hành');

    const input = fixture.nativeElement.querySelector(
      '#work-query',
    ) as HTMLInputElement;
    input.value = 'Chuẩn';
    input.dispatchEvent(new Event('input', { bubbles: true }));
    const form = fixture.nativeElement.querySelector('form') as HTMLFormElement;
    form.dispatchEvent(new Event('submit', {
      bubbles: true,
      cancelable: true,
    }));
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Chuẩn bị bản phát hành');
    expect(fixture.nativeElement.textContent).not.toContain('Kiểm thử thiết bị');

    const itemButton = fixture.nativeElement.querySelector(
      '[data-item-id="A01"]',
    ) as HTMLButtonElement;
    itemButton.click();
    fixture.detectChanges();
    expect(fixture.nativeElement.querySelector('aside')).not.toBeNull();

    const resetButton = fixture.nativeElement.querySelector(
      '#reset-view',
    ) as HTMLButtonElement;
    resetButton.click();
    fixture.detectChanges();

    expect(input.value).toBe('');
    expect(fixture.nativeElement.textContent).toContain('Chuẩn bị bản phát hành');
    expect(fixture.nativeElement.textContent).toContain('Kiểm thử thiết bị');
    expect(fixture.nativeElement.querySelector('aside')).toBeNull();

    // Draft chưa submit KHÔNG đi vào Store nhưng vẫn phải xóa khi đổi context.
    input.value = 'Bản nháp riêng của W-A';
    input.dispatchEvent(new Event('input', { bubbles: true }));
    expect(input.value).toBe('Bản nháp riêng của W-A');

    // Không destroy component: context đổi trong cùng lifecycle.
    store.dispatch(SessionActions.contextChanged({
      context: { workspaceId: 'W-B', generation: 8 },
    }));
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).not.toContain('Chuẩn bị bản phát hành');
    expect(fixture.nativeElement.textContent).not.toContain('Kiểm thử thiết bị');
    expect(input.value).toBe('');

    store.dispatch(WorkspaceApiActions.loadStarted({
      generation: 8, requestId: 'r-B',
    }));
    store.dispatch(WorkspaceApiActions.loadSucceeded({
      generation: 8, requestId: 'r-B', items: ITEMS_B,
    }));
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Viết tài liệu');
    expect(fixture.nativeElement.textContent).not.toContain('Chuẩn bị bản phát hành');

    store.dispatch(SessionActions.contextChanged({ context: null }));
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Chưa chọn workspace');
    expect(fixture.nativeElement.textContent).not.toContain('Viết tài liệu');

    fixture.destroy();
  });
});
```

**Điều test DOM bắt được mà reducer test có thể bỏ sót:** form draft không được reset từ Store; template vô tình render `vm().items` dù `status==='idle'`; một component cache object `selectedItem` trong field riêng rồi vẫn hiển thị sau context change. Vì test giữ cùng fixture xuyên nhiều lần chuyển ngữ cảnh, nó phù hợp với ứng dụng có layout/component được tái sử dụng.

## 23. Persistence và rehydration: reset trong RAM không xóa dữ liệu đã lưu

Một feature NgRx có thể được persist xuống localStorage/IndexedDB hoặc được hydrate từ dữ liệu SSR. Khi ấy logout chỉ reset state trong RAM **không có nghĩa** bản snapshot cũ đã biến mất khỏi các nguồn lưu khác.

### Những câu hỏi cần trả lời trước khi dùng persistence

1. Dữ liệu nào được phép lưu? **Danh sách công việc riêng** có thể là dữ liệu nhạy cảm; tốt nhất không persist nếu không có nhu cầu offline/caching rõ ràng.
2. Dữ liệu được khóa theo **account/tenant/workspace và session generation** hay chỉ một key chung `workspaceState`?
3. Khi logout, có xóa cache trong persistent storage, service worker, offline database hoặc local store khác không?
4. Khi login cùng user nhưng phiên khác, có yêu cầu tải lại/kiểm tra quyền từ server trước khi phục hồi cache không?
5. Hai tab có cần đồng bộ sự kiện logout để không còn tab nào hiển thị dữ liệu cũ không?

Nếu phải dùng persistence, cần chính sách schema/version, TTL/invalidation, access control và **reset trước khi rehydrate** dữ liệu của phiên mới. Không giải quyết bằng cách chỉ đặt `context=null` trong RAM trong khi localStorage tiếp tục giữ items và tự nạp lại sau refresh.

### SSR / hydration

Trên Angular SSR, dữ liệu server render có thể được chuyển vào HTML hoặc transfer cache. Cần tránh đưa thông tin riêng của account A vào HTML của user B vì sai cách cache ở server/CDN. **Client reducer reset không thể sửa rò rỉ dữ liệu đã xảy ra ở SSR**. Xác thực/phân quyền ở server, khóa cache theo ngữ cảnh và chính sách không cache public dữ liệu riêng là yêu cầu độc lập.

### Các tab trình duyệt

Một tab có thể logout trong khi tab khác vẫn mở. Nếu sản phẩm cần xóa dữ liệu ngay trên mọi tab, phải có kênh thông báo cross-tab (ví dụ cơ chế dựa trên `BroadcastChannel`/storage events hoặc xác thực session phía server) để Session Coordinator ở mỗi tab phát context change phù hợp. Đừng tin rằng một action `SessionActions.contextChanged(null)` ở tab A tự động chạy trong NgRx Store của tab B.

## 24. Ranh giới bảo mật: action không phải hệ thống phân quyền

Một kiến trúc reset tốt giúp giảm rủi ro hiển thị dữ liệu cũ, nhưng cần tránh các kết luận quá mức:

- **`generation`/`requestId` không xác thực người dùng.** Chúng chỉ giúp nhận diện nguồn và lượt công việc trong client.
- Một user có thể sửa code client hoặc tự gửi GET. Server phải kiểm tra quyền trên **mọi request**, không dựa vào việc UI không có nút cho workspace khác.
- Không chứa access token, refresh token, mật khẩu, cookie phiên hoặc secret trong action payload hay feature state. DevTools và telemetry có thể đọc/ghi lại action.
- Một request POST có thể đã commit trước khi Effect unsubscribe vì logout. Với mutation, cần idempotency/operation ID, kết quả xác minh và chính sách authorization rõ.
- Nếu user chuyển từ W-A sang W-B trong lúc upload đang chạy, hủy subscription client không đủ kết luận server không lưu file. Domain workflow cần xác định hành động hủy/rollback phía server riêng.
- Error messages từ backend có thể chứa thông tin nội bộ. Effect nên chuyển thành **message theo miền nghiệp vụ an toàn** như ví dụ, không dispatch raw exception lên UI.

**Đừng dùng `activeRequestId` làm khóa “ngăn người khác gửi action”.** NgRx là cơ chế điều phối nội bộ; các action từ mã ứng dụng được tin tưởng ở mức logic, còn bảo mật thực tế phụ thuộc authentication và authorization ở boundary server.

## 25. Kiểm thử tổ hợp action để tìm lỗi chỉ xảy ra sau nhiều bước

Đơn vị cần kiểm thử ở reducer không chỉ là từng action đơn lẻ. Một bug có thể xuất hiện khi user đang reload, reset view, rồi chuyển ngữ cảnh trước khi response về. Do đó nên có thêm test chuỗi và kiểm tra bất biến sau **mỗi action**.

### Kiểm tra tất cả chuỗi ngắn từ một tập action xác định

Ví dụ sau dùng một tập bảy action tiêu biểu và kiểm tra mọi chuỗi độ dài ba. Mục tiêu là phát hiện state trái bất biến, **không thay thế expected outcome** của những kịch bản quan trọng.

```ts
// Bổ sung vào workspace.reducer.spec.ts
import type { Action } from '@ngrx/store';

it('bất biến đúng với mọi chuỗi ba action trong tập mẫu', () => {
  const actions: readonly Action[] = [
    SessionActions.contextChanged({ context: CTX_A }),
    SessionActions.contextChanged({ context: CTX_B }),
    SessionActions.contextChanged({ context: null }),
    WorkspacePageActions.searchChanged({ query: 'Chuẩn' }),
    WorkspacePageActions.viewReset(),
    WorkspaceApiActions.loadStarted({
      generation: 7, requestId: 'req-1',
    }),
    WorkspaceApiActions.loadSucceeded({
      generation: 7, requestId: 'req-1', items: ITEMS_A,
    }),
  ];

  for (const first of actions) {
    for (const second of actions) {
      for (const third of actions) {
        let state = INITIAL_WORKSPACE_STATE;
        for (const action of [first, second, third]) {
          state = workspaceReducer(state, action);
          assertStateInvariant(state);
        }
      }
    }
  }
});
```

Với 7 action và chiều dài 3, có **7³ = 343 chuỗi**, mỗi chuỗi được kiểm tra 3 lần. Chúng giúp phát hiện các trường hợp như `Load Succeeded` xuất hiện trước `Load Started`, logout ngay sau load hoặc action reset xen giữa.

Nhưng invariant test **không chứng minh** reducer thực thi đúng mọi chuyển đổi: một reducer luôn trả trạng thái ban đầu vẫn có thể thỏa nhiều bất biến! Vì vậy vẫn cần test kịch bản có expected state, HTTP test, DOM test và giả lập response đến sai thứ tự.

### Dùng property-based testing khi state lớn

Nếu dùng generator hành động ngẫu nhiên, hãy giữ **seed** và log chuỗi action tối giản gây lỗi; các thư viện property-based hỗ trợ *shrinking* có thể giúp giảm một chuỗi 30 hành động thành vài bước tái hiện được. Không dùng `Math.random()` không có seed rồi để CI “thỉnh thoảng” phát hiện bug mà không cho biết cách lặp lại.

**Đừng trộn các ca độc lập** khi tổng hợp số request hoặc generation. Mỗi test nên khởi tạo state sạch hoặc TestBed mới; state leakage giữa các test có thể tự tạo kết quả xanh/đỏ không đáng tin.

## 26. Mười tám bẫy thường gặp khi reset và thay đổi ngữ cảnh

### Bẫy 1: Một action `reset()` cho mọi tình huống

Đặt lại bộ lọc, tải lại dữ liệu, chuyển workspace và logout có phạm vi khác nhau. Một action `resetEverything()` dễ xóa sai dữ liệu hoặc giữ lại những field đáng lẽ phải được xóa. Đặt tên theo sự kiện nghiệp vụ và viết bảng reset trước.

### Bẫy 2: Đổi `workspaceId` nhưng giữ `items` cũ

Giao diện có thể hiển thị nội dung W-A khi nhãn đã là W-B. Hard reset phải cập nhật **context và dữ liệu riêng trong một transition**.

### Bẫy 3: Chỉ reset khi logout, bỏ qua chuyển tài khoản/workspace

Thay tài khoản khi app vẫn đăng nhập cũng là thay ranh giới dữ liệu. Một reducer chỉ xử lý `loggedOut` mà không xử lý `contextChanged` có thể rò dữ liệu trong cùng phiên chạy.

### Bẫy 4: So riêng `userId`/`workspaceId` để xác nhận response

Đăng xuất rồi đăng nhập lại **cùng ID** vẫn có thể là phiên khác. Dùng `generation`/session epoch đáng tin và requestId, không chỉ key tài nguyên.

### Bẫy 5: Chặn bằng `requestId` nhưng không kiểm tra context

Một request ID có thể được tái sử dụng do coordinator được tạo lại, hoặc action đến từ một nguồn khác. Guard cần cả **ngữ cảnh hiện hành** và **lượt active**, theo hợp đồng bài.

### Bẫy 6: Đặt `filter(context !== null)` trước `switchMap`

Logout bị nuốt mất, inner GET cũ không được unsubscribe. Hãy cho `null` đi tới `switchMap` rồi chuyển sang `EMPTY` để hủy lượt cũ.

### Bẫy 7: Chỉ dùng `switchMap` rồi bỏ reducer guard

`switchMap` chỉ quản lý subscription của một Effect. Action kết quả cũ từ websocket/cache/Effect khác vẫn có thể dispatch; reducer phải từ chối nếu `generation`/`requestId` không khớp.

### Bẫy 8: Dùng reducer guard nhưng quên hủy GET/stream

State có thể an toàn trước dữ liệu lỗi thời, nhưng client vẫn lãng phí băng thông, chạy retry timer và giữ subscription cũ. Cần cleanup ở Effect/service theo đúng owner.

### Bẫy 9: Reset view vô tình hủy request hiện hành

Nếu `viewReset` là thay filter cục bộ, việc xóa `activeRequestId` sẽ khiến response GET đang chờ bị reducer loại, dù query remote không thay đổi. Đúng hợp đồng bài: soft reset giữ active request.

### Bẫy 10: Refresh token làm hard reset dữ liệu

Một lượt refresh access token thành công **không nhất thiết là đổi tài khoản hay session scope**. Đừng dùng event `tokenRefreshed` như `contextChanged`. Chỉ reset khi phạm vi thực sự đổi theo hợp đồng auth.

### Bẫy 11: Bản nháp form chỉ theo dõi `query` nên không xóa khi context đổi

Nếu query applied ở W-A và W-B đều là `''`, selector query không phát emission khác. Người dùng có thể vẫn thấy bản nháp **chưa submit** từ W-A. Theo dõi cả context/generation trong form-sync và test chuyển workspace khi draft khác query đã áp dụng.

### Bẫy 12: Nhấn “Đặt lại bộ lọc” nhưng không xóa draft chưa commit

Reducer có thể trả state cũ vì applied query đã mặc định; khi đó không có emission nào để đồng bộ FormControl. Handler reset view cần xóa draft cục bộ theo hợp đồng màn hình.

### Bẫy 13: Mutation trên state cũ

`state.items.length = 0` hoặc sửa mảng thông qua ép kiểu mà vẫn trả cùng reference có thể khiến selectors/Signals không nhận thay đổi. Trả snapshot mới, không mutate state/array đầu vào.

### Bẫy 14: Coi `status='loading'` và `items=[]` là cùng ý nghĩa

Danh sách rỗng chỉ là **kết quả rỗng thành công** khi HTTP xác nhận. Đừng đưa `[]` giả vào state để che thời gian đang tải; state typed làm rõ loading/ready/failed.

### Bẫy 15: Reset root không có danh sách allow-list

Meta-reducer reset toàn bộ state có thể xóa theme/locale công khai và làm mất trạng thái auth mới. Nên xác định feature nào chứa dữ liệu riêng, feature nào giữ được, rồi test đầy đủ cả logout và chuyển tài khoản.

### Bẫy 16: Tưởng Store reset là cache đã sạch

Service root, `shareReplay`, resource cache, IndexedDB, SSR transfer cache và tab khác là các nguồn riêng. Cần chính sách cleanup/invalidation toàn hệ thống, không chỉ một reducer.

### Bẫy 17: Selector/DevTools là lớp bảo mật

Ẩn item ở template không ngăn người dùng gửi GET tùy ý; action log có thể chứa payload nhạy cảm. Authorization nằm ở server; không đưa credential vào Store vì tiện debug.

### Bẫy 18: Tắt `OnPush` khi thấy dữ liệu sau reset chưa đúng

Vấn đề có thể do selector không phát vì mutation, component giữ draft stale hoặc một service ngoài Store phát cache cũ. Tắt `OnPush` có thể che triệu chứng nhưng không sửa nguồn gốc.

## 27. Bài tập thực hành: phân biệt phạm vi reset và chống response cũ

**Dữ liệu đầu vào cho từng ca độc lập:**

```text
W-A, generation=7
  A01: Chuẩn bị bản phát hành (open=true)
  A02: Kiểm thử thiết bị (open=false)

W-B, generation=8
  B01: Viết tài liệu (open=true)
  B02: Đánh giá phản hồi (open=false)

Form query ban đầu = '', openOnly=false, selectedId=null.
Mỗi lần GET có requestId riêng do coordinator cấp.
```

### Tình huống A — Chỉ đặt lại view

1. Khởi tạo W-A gen 7, `loadStarted(7, req-1)`, `loadSucceeded(7, req-1, ITEMS_A)`.
2. `searchChanged('Chuẩn')`, `itemSelected('A01')`.
3. Người dùng bấm `viewReset()`.

**Nhiệm vụ:** chứng minh query về rỗng, selection thành null, danh sách vẫn [A01,A02], status vẫn ready, context vẫn W-A/7, không phát GET. Nếu người dùng đang gõ một draft chưa submit, bổ sung xử lý xóa draft từ component.

### Tình huống B — Đổi workspace khi GET cũ đang chờ

1. `contextChanged(W-A,7)`, Effect phát `loadStarted(7,req-1)`; GET A chưa có response.
2. `contextChanged(W-B,8)`.
3. Một nguồn ngoài dispatch `loadSucceeded(7,req-1,ITEMS_A)`.
4. Effect phát `loadStarted(8,req-2)` rồi GET B trả `loadSucceeded(8,req-2,ITEMS_B)`.

**Nhiệm vụ:** assert state rỗng ngay sau bước 2; action cũ bước 3 phải là no-op; state cuối chỉ chứa B01/B02. Marble test chứng minh GET A unsubscribe khi context B tới; reducer test chứng minh action A bị từ chối.

### Tình huống C — Logout rồi login cùng workspace

1. W-A gen 7 đã ready với ITEMS_A.
2. `contextChanged(null)`: toàn bộ dữ liệu riêng của feature bị xóa.
3. `contextChanged(W-A,9)`: cùng ID nhưng generation mới.
4. Kết quả cũ `loadSucceeded(7,req-1,ITEMS_A)` đến muộn.
5. Kết quả mới `loadSucceeded(9,req-2,[A01])` được xác nhận sau `loadStarted(9,req-2)`.

**Nhiệm vụ:** giải thích vì sao so riêng `workspaceId` không đủ; assert kết quả cũ không làm state đổi và kết quả mới được nhận. Kiểm tra không phục hồi draft/cached items của gen 7.

### Tình huống D — Hai lượt GET cùng generation

1. W-A gen 7 active.
2. `loadStarted(7,req-1)` rồi `loadStarted(7,req-2)` do người dùng reload.
3. `loadFailed(7,req-1,'Lỗi cũ')` tới.
4. `loadSucceeded(7,req-2,ITEMS_A)` tới.

**Nhiệm vụ:** status ở bước 3 vẫn loading với `activeRequestId='req-2'` và `error=null`. Status cuối ready, items [A01,A02], `activeRequestId=null`.

### Tình huống E — Chuyển context nhưng form draft chưa submit

1. W-A gen 7 đã ready, applied query vẫn `''`.
2. Người dùng gõ `'Ghi chú riêng của W-A'` vào FormControl nhưng chưa bấm Tìm.
3. Chuyển W-B gen 8; applied query vẫn `''`.

**Nhiệm vụ:** giải thích tại sao chỉ subscribe `selectQuery` có thể không nhận emission mới, và viết DOM test chứng minh input bị xóa khi context thay đổi. Đừng dùng `queryDraft.valueChanges` để phát action đổi context hoặc cập nhật auth.

### Tình huống F — Persistence và đa tab

1. Ứng dụng persist `items` của W-A dưới key `workspaceState`.
2. Tab A logout và reducer reset đúng trong RAM.
3. Tab B vẫn mở và một lần reload rehydrate dữ liệu cũ.

**Nhiệm vụ:** thiết kế ownership của persistent cache, cơ chế invalidation và cross-tab notification phù hợp. Nêu phần nào **không** được giải quyết bởi reducer. Giải thích tại sao backend phải kiểm tra quyền truy cập trên mỗi GET dù state client đã reset.

### Tự đối chiếu các trạng thái then chốt

| Ca | Điểm kiểm tra | Kết quả đúng |
| --- | --- | --- |
| A | Sau `viewReset` | Query rỗng, selection null; **items/context giữ nguyên**. |
| B | Transition của reducer khi nhận `contextChanged(W-B,8)` | Items rỗng, status idle **trước** action `Load Started`; không có A01/A02. Khi Effect được đăng ký, state có thể đã sang loading lúc `dispatch()` trả về. |
| B | `loadSucceeded(7,req-1)` đến muộn | **Không đổi state**; chỉ accept kết quả gen 8/req-2 active. |
| C | Sau logout | Context null; feature như initial state. |
| C | Login lại W-A gen 9 | Không nhận success gen 7 dù workspaceId giống nhau. |
| D | Lỗi req-1 khi req-2 active | Không đổi loading/error/activeRequestId. |
| E | Draft riêng W-A chưa submit | Form bị xóa khi context đổi **dù applied query đều rỗng**. |
| F | Dữ liệu persist hoặc tab khác | Cần invalidation ngoài Store; reducer không đủ. |

**Thứ tự cần kiểm thử:** context được reducer xử lý trước khi Effect tạo action kết quả; `loadStarted` xảy ra trước `loadSucceeded` hợp lệ; UI render sau Angular change detection. Không kết luận dữ liệu đã an toàn ở mọi cache chỉ từ một assertion `expect(storeState.items).toEqual([])`.

## 28. Checklist thiết kế reset và chuyển ngữ cảnh an toàn

1. **Nêu rõ các loại reset:** view reset, reload, đổi workspace/account/tenant và logout.
2. **Có một owner ngữ cảnh:** Session Coordinator xác nhận scope và cấp generation; không đặt logic đổi account tùy ý trong nhiều component.
3. **Generation tăng khi đổi phạm vi/phiên:** cùng workspace sau logout vẫn là phiên khác; token refresh không tự tăng khi scope không đổi.
4. **Action có nghĩa rõ:** `Context Changed`, `View Reset`, `Reload Clicked` và action kết quả gắn generation/requestId.
5. **Reducer thuần và bất biến:** hard reset tạo state mới sạch, soft reset giữ dữ liệu/active request nếu hợp đồng cho phép.
6. **Guard cả success và failure:** sai generation hoặc request ID phải no-op.
7. **Không quên logout null trong Effect:** chuyển sang `EMPTY` trong `switchMap` để hủy GET cũ.
8. **Xử lý duplicate event:** tránh auto reload chỉ vì coordinator phát lại cùng context/generation; click reload vẫn tạo GET mới.
9. **Đừng gửi GET trong reducer:** Effect/adapter sở hữu HTTP, response đi qua action kết quả.
10. **State và template không lẫn dữ liệu:** loading/failed không được coi mảng cache cũ là response ready của phiên mới.
11. **Reset form draft:** context đổi là trigger xóa draft, kể cả khi applied query không thay đổi.
12. **Tôn trọng provider scope:** feature/Effects phải đã đăng ký khi Session Coordinator phát action; lazy route cần cơ chế khởi tạo lại.
13. **Tính tới các feature khác:** dữ liệu private ở giỏ hàng, thông báo, quyền truy cập, cache… có policy reset rõ; theme/locale có thể được giữ.
14. **Cẩn trọng meta-reducer:** reset root không kiểm soát có thể xóa state đáng lẽ giữ hoặc bỏ sót account switch.
15. **Xem cả storage/SSR/tab:** reducer không tự làm sạch localStorage, IndexedDB, cache service hoặc tab khác.
16. **Không lưu secret trong Store:** token/credential và raw error không vào action/state/DevTools.
17. **Server authorization là bắt buộc:** client generation/requestId không chứng minh người dùng có quyền đọc workspace.
18. **Không nhầm cancellation với rollback:** unsubscribe client không cam kết server dừng mutation.
19. **Kiểm thử theo lớp:** reducer sequence, selector, Store, DOM draft reset, TestScheduler và HttpTestingController.
20. **Không dùng sleep thật để chứng minh race:** tự điều khiển thứ tự action, request và response trong test.

## 29. Tổng kết

Trong NgRx, reset không nên là một hàm bí ẩn “xóa mọi thứ”. Nó là **tập hợp chuyển trạng thái có ngữ nghĩa và phạm vi rõ ràng**:

- **`View Reset`** xóa các lựa chọn giao diện, giữ dữ liệu và ngữ cảnh hiện hành.
- **`Context Changed`** là ranh giới hard reset của dữ liệu riêng; logout tạo `context=null` và xóa state về initial.
- **`generation`** phân biệt những phiên/ngữ cảnh kế tiếp, kể cả khi cùng một ID tài khoản/workspace quay lại.
- **`requestId`** xác định lượt GET active trong một generation; reducer không được nhận kết quả của lượt đã bị thay.
- **Effect với `switchMap`** hủy subscription/timer của GET cũ khi một context mới **hoặc null** đến; reducer guard vẫn bảo vệ Store khỏi action đến từ nguồn khác.
- **Selector, Signals và Reactive Forms** phải phản ánh context mới; bản nháp chưa submit cần được reset **theo thay đổi context**, không chỉ theo query đã áp dụng.
- **Cache và authorization** vượt ra ngoài reducer: persistence, đa tab, SSR và backend cần chính sách riêng.
- **Kiểm thử chuỗi** phải xác minh điểm ngay sau reset, kết quả cũ đến muộn, lỗi cũ, reload cùng scope, DOM còn sống và cleanup của HTTP.

### Tài liệu chính thức để đối chiếu API theo phiên bản dự án

- [NgRx Store — Actions](https://ngrx.io/guide/store/actions).
- [NgRx Store — Reducers và tính bất biến](https://ngrx.io/guide/store/reducers).
- [NgRx Store — Selectors](https://ngrx.io/guide/store/selectors).
- [NgRx Store — Tổng quan](https://ngrx.io/guide/store).
- [NgRx Effects — quản lý action và side effects](https://ngrx.io/guide/effects).
- [NgRx API Reference — createFeature, provideState, selectSignal](https://ngrx.io/api).
- [NgRx Operators — concatLatestFrom](https://ngrx.io/api/operators/concatLatestFrom).
- [Angular — RxJS interop và takeUntilDestroyed](https://angular.dev/guide/signals/rxjs-interop).
- [Angular — HTTP Testing](https://angular.dev/guide/http/testing).

**Nguyên tắc cuối:** hãy quyết định **ai sở hữu ngữ cảnh, cái gì được giữ, cái gì phải xóa, và kết quả nào còn được phép cập nhật state**. Một reducer hard reset đúng giúp ngăn dữ liệu cũ tồn tại trong Store; kết hợp guard theo phiên, hủy request, xóa draft và chính sách cache/server đúng mới tạo thành một trải nghiệm chuyển người dùng nhất quán và kiểm thử được.
