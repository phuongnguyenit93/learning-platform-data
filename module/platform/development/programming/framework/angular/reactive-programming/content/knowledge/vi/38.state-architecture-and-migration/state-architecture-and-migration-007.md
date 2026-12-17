# Thay đổi từng luồng với kiểm thử hành vi làm hàng rào

## 1. Di trú state không phải cuộc thi thay API nhanh nhất

Một ứng dụng Angular đã hoạt động hai năm có thể đồng thời chứa `BehaviorSubject` trong service, `subscribe()` thủ công ở component, `AsyncPipe` trong template, Angular Signals, các feature NgRx Store và một số NgRx Effects. Kiến trúc này không nhất thiết sai; vấn đề xuất hiện khi **một dữ liệu có nhiều nơi cùng ghi**, request cũ ghi đè request mới, màn hình không giải phóng subscription và việc sửa một phần state gây thay đổi hành vi ở các màn hình khác.

Khi quyết định “chuyển từ RxJS sang Signals”, “đưa màn hình vào NgRx” hoặc “bỏ `subscribe` thủ công”, một pull request viết lại hàng chục luồng cùng lúc có thể làm mất các hành vi nhỏ nhưng quan trọng: thứ tự phát giá trị, loading/error, hủy GET, nút Back, cache, quyền theo workspace hay chính sách retry. Code mới nhìn gọn hơn không có nghĩa ứng dụng vẫn xử lý các tình huống ấy đúng.

**Nguyên tắc của bài:** **mỗi lần đổi một luồng có biên rõ, đặt kiểm thử hành vi ở biên đó trước, xác nhận luồng mới giữ hợp đồng, rồi mới chuyển luồng tiếp theo**.

Bài thuộc chương **Di trú và kiến trúc** của module **ANGULAR_REACTIVE_PROGRAMMING**, nơi học cách tổ chức trạng thái và luồng sự kiện Angular bằng Signals, RxJS và NgRx; kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý đăng ký, hủy request lỗi thời và kiểm thử chuyển đổi trạng thái.

### Kết quả người học cần đạt

1. Chọn **đơn vị di trú nhỏ nhất có ý nghĩa**: một luồng intent → state → effect → UI.
2. Viết **hợp đồng hành vi quan sát được** trước khi sửa implementation.
3. Phân biệt hành vi đúng cần giữ với bug cũ cần **đặc tả thay đổi**, không đóng băng bug.
4. Tạo **characterization tests** cho luồng cũ và **contract tests** dùng chung khi có luồng mới.
5. Tách logic thuần khỏi HTTP, timer, navigation, local storage và dependency injection.
6. Di trú từng bước: component thủ công → Facade/RxJS → Signal read model → NgRx Store/Effects **khi thực sự cần**.
7. Giữ duy nhất một **owner ghi state** trong mỗi giai đoạn chuyển đổi.
8. Kiểm tra loading, empty, error, stale result, cancellation, replay, cleanup và navigation.
9. Biết cách dùng `switchMap`/`concatMap`/`exhaustMap` mà không âm thầm đổi nghiệp vụ.
10. Triển khai feature flag, shadow comparison, telemetry tối thiểu và rollback theo ranh giới an toàn.
11. Đánh giá kết quả di trú bằng **bằng chứng hành vi**, không bằng số file hoặc số dòng giảm.

## 2. “Một luồng” nên được hiểu như một lát cắt từ đầu đến cuối

Luồng tìm kiếm tài liệu là một ví dụ:

```mermaid
flowchart LR
    A["Submit tìm kiếm"] --> B["Chuẩn hóa query"]
    B --> C["Kiểm tra workspace"]
    C --> D["Đặt loading + requestId"]
    D --> E["HTTP GET"]
    E --> F{"Request còn hợp lệ?"}
    F -->|"Có"| G["Commit ready / failed"]
    F -->|"Không"| H["Bỏ kết quả cũ"]
    G --> I["Selector / Signal / template"]
    J["Đổi workspace / clear"] --> K["Hủy request pending"]
    K --> C
```

Không coi “đổi tất cả `BehaviorSubject` thành `signal`” là một luồng: đó là thao tác tìm-thay loại API, có thể ảnh hưởng nhiều hành vi. Một luồng có đầu vào, đầu ra, owner và quy tắc thời gian **có thể kiểm thử độc lập**.

### Các đơn vị di trú có thể chọn

| Đơn vị | Biên bắt đầu | Biên kết thúc | Nguy cơ nếu làm quá rộng |
| --- | --- | --- | --- |
| Một form draft | Input event | View model form | Trộn UI draft với server-applied filter. |
| Một danh sách tìm kiếm | Submit/context | Render ready/empty/error | Sai cancel/response ordering. |
| Một thao tác ghi | Save intent | Server-confirmed state | Bỏ qua idempotency, rollback và conflict. |
| Một bộ chọn entity | Store state | UI selector/Signal | Phá memoization hoặc clone state không cần thiết. |
| Một luồng Router filter | URL event | Query state + navigation | Tạo vòng lặp URL ↔ form. |
| Một websocket subscription | Context enter | Live update + teardown | Đóng nhầm socket dùng chung hoặc leak listener. |

**Phạm vi nhỏ** nghĩa là có thể chỉ thay **một owner/consumer** mà các luồng không liên quan tiếp tục chạy theo đường cũ. Nếu phải thay cả API contract, persistence, routing và architecture trong một bước, rất khó xác định thay đổi nào gây lỗi.

## 3. Bốn loại thay đổi cần phân biệt

| Loại thay đổi | Ví dụ | Có cần giữ hành vi cũ? |
| --- | --- | --- |
| **Refactor** | Chuyển `subscribe` thủ công sang `AsyncPipe` nhưng giữ output. | Có, bao gồm lifecycle liên quan. |
| **Migration kỹ thuật** | Dùng `selectSignal` thay một selector Observable trong component. | Có, trừ điểm khác biệt được đặc tả. |
| **Sửa lỗi có chủ đích** | Bỏ response lỗi thời vốn đang ghi đè kết quả mới. | **Không giữ bug**; tạo expected behavior mới rõ ràng. |
| **Thay đổi sản phẩm** | Từ submit thủ công sang live search debounce. | Không giữ cùng nhịp request; cần contract và acceptance mới. |

Đừng gộp bốn loại này vào cùng PR rồi gọi tất cả là “không đổi hành vi”. Nếu sửa một race bug trong lúc migration, ghi riêng **đường chuyển đổi dự kiến** và test cho bug fix ấy. Khi review, người khác phải phân biệt:

- Hành vi nào **bảo toàn**.
- Hành vi nào **thay đổi có chủ đích**.
- Hành vi nào **chưa có chứng cứ**, cần thêm test/telemetry.

## 4. Tập hợp hành vi trước khi chạm implementation

Tạo một **behavior inventory** cho luồng đã chọn. Ví dụ ứng dụng có workspace W-A và W-B, người dùng tìm tài liệu.

| ID | Hành vi cần giữ | Đầu vào/biến cố | Kết quả quan sát | Bằng chứng |
| --- | --- | --- | --- | --- |
| B01 | Query chỉ submit khi user bấm Tìm | Gõ `angular` chưa submit | Không GET | DOM + HTTP test |
| B02 | Submit hợp lệ chuyển loading | Submit W-A/`angular` | Spinner/loading và một GET W-A | Component + HTTP |
| B03 | Thành công hiển thị danh sách | Response [A01] | Ready, một item | Reducer + DOM |
| B04 | Kết quả rỗng khác idle | Response [] | Ready + empty state | State + DOM |
| B05 | Error không giết khả năng retry | HTTP 503, submit lại | Failed rồi loading/ready | Effect/HTTP |
| B06 | Latest-wins cho search | r1 rồi r2 | Hủy GET r1, chỉ r2 commit | Marble + HTTP |
| B07 | Chuyển workspace không lộ dữ liệu cũ | W-A → W-B | Clear data W-A; cancel pending | State + HTTP |
| B08 | Không mở GET thứ hai vì submit trùng đang loading | Submit hai lần cùng query | Một request active | State + HTTP |
| B09 | Không leak listener/subscription | Mount → destroy | Upstream teardown | Component lifecycle |
| B10 | URL/Back giữ ý nghĩa đã thống nhất | Back/Forward | Restore filter nếu URL là source | Router test |
| B11 | Không đổi mutation contract server | POST được xác nhận | Không suy rollback từ unsubscribe | Backend integration |
| B12 | Không leak credentials vào DevTools | Login/session changes | Không có raw token trong actions | Security review |

Đây là **bảng ví dụ**, không phải yêu cầu mọi màn hình đều có B10/B11. Với một màn hình không dùng Router hoặc mutation, đánh dấu `N/A` có lý do; đừng tự thêm feature chỉ vì checklist.

### Khi hành vi cũ đã sai

Nếu app cũ có bug: r1 về chậm và ghi đè r2, **không** viết regression test mong hành vi ấy tiếp tục. Thay vào đó:

1. Ghi **observed legacy**: r1 có thể ghi đè.
2. Viết **desired contract**: r1 không được commit sau r2.
3. Viết test mới ban đầu **fail** trên legacy để phơi bày lỗi.
4. Sửa tại **biên xử lý event**, đánh dấu bug fix là thay đổi dự kiến.
5. Chứng minh các hành vi không liên quan vẫn giữ nguyên.

Test characterization là bản ghi **hệ thống hiện thực sự làm gì**; contract test là bằng chứng **hệ thống phải làm gì**. Hai tập giao nhau nhiều nhưng không luôn giống nhau.

## 5. Chọn nguồn sự thật trước khi đổi framework

Một kế hoạch migration không bắt đầu bằng câu hỏi “dùng Signals hay NgRx?”. Hãy hỏi **ai có quyền ghi mỗi loại state**.

| Dữ liệu | Owner trước/sau đề xuất | Đường đọc | Lưu ý |
| --- | --- | --- | --- |
| `queryDraft` đang gõ | Component Reactive Form | FormControl | Không tự đẩy mọi ký tự thành global state. |
| `appliedQuery` đã submit | Search feature owner (Facade hoặc NgRx Store) | Selector/Signal | Cần correlation với GET. |
| `items` từ server | Search feature owner | Read-only derived model | Không copy thành writable local cache tùy tiện. |
| `workspaceId` hiện hành | Session/router owner | Read-only selector/Signal | Thay đổi scope phải invalidate request cũ. |
| `activeRequestId` | Search feature owner | Debug/test, hiếm khi template cần | Dùng để guard stale outcome. |
| `loading/error` | Search feature owner | View model | Không cho hai nơi cùng set flag. |
| `scrollPosition`/modal local | Component | Local Signal | Không cần NgRx nếu không chia sẻ/persist. |
| `saveVersion` của server | Backend | API/HTTP adapter | Không thể suy từ client request ID. |

**Hàng rào số một:** tại bất cứ bước migration nào, **chỉ một owner được commit state nghiệp vụ**. Có thể có nhiều read models cùng đọc, nhưng không đồng thời cho legacy service **và** NgRx Effect đều ghi dữ liệu đang được UI sử dụng.

## 6. Dữ kiện xuyên suốt cho các ví dụ

Tất cả ví dụ phía dưới dùng một hệ giả lập thống nhất:

| Workspace | Generation | ID | Tên tài liệu |
| --- | --- | --- | --- |
| W-A | 7 | A01 | Angular Signals |
| W-A | 7 | A02 | RxJS trong Angular |
| W-B | 8 | B01 | NgRx SignalStore |

Chuỗi sự kiện thường dùng:

```text
T0  Vào W-A/generation 7
T1  Submit "angular", request r1
T2  Submit "rxjs", request r2 khi r1 còn pending
T3  GET r1 bị unsubscribe theo chính sách latest-wins
T4  GET r2 trả [A02], state ready([A02])
T5  Cache producer khác phát Succeeded(r1,[A01]) muộn
T6  Reducer/owner bỏ r1 vì không còn active
T7  Chuyển W-B/generation 8, reset data/query/active ID
```

Các bài tập ở cuối là **tình huống độc lập**, không cộng dồn state của ví dụ này nếu không nói rõ. Request ID r1/r2 chỉ là định danh logic phía client; generation do session owner cấp, không phải quyền truy cập server.

## 7. Mô hình trạng thái và event độc lập thư viện

Để test không khóa chặt vào component hay NgRx, hãy tạo một **behavior core**: các kiểu dữ liệu và hàm chuyển đổi thuần. Dùng cùng core trong characterization tests, Facade và reducer adapter khi migration.

```ts
// search-core.ts
export interface SearchContext {
  readonly workspaceId: string;
  readonly generation: number;
}

export interface SearchItem {
  readonly id: string;
  readonly workspaceId: string;
  readonly title: string;
}

export type SearchStatus = 'idle' | 'loading' | 'ready' | 'failed';

export interface SearchState {
  readonly context: SearchContext | null;
  readonly appliedQuery: string;
  readonly items: readonly SearchItem[];
  readonly status: SearchStatus;
  readonly activeRequestId: string | null;
  readonly error: string | null;
}

export const INITIAL_SEARCH_STATE: SearchState = {
  context: null,
  appliedQuery: '',
  items: [],
  status: 'idle',
  activeRequestId: null,
  error: null,
};

export type SearchEvent =
  | {
      readonly kind: 'contextChanged';
      readonly context: SearchContext | null;
    }
  | {
      readonly kind: 'submitted';
      readonly workspaceId: string;
      readonly generation: number;
      readonly query: string;
      readonly requestId: string;
    }
  | { readonly kind: 'cleared' }
  | {
      readonly kind: 'succeeded';
      readonly workspaceId: string;
      readonly generation: number;
      readonly query: string;
      readonly requestId: string;
      readonly items: readonly SearchItem[];
    }
  | {
      readonly kind: 'failed';
      readonly workspaceId: string;
      readonly generation: number;
      readonly query: string;
      readonly requestId: string;
      readonly message: string;
    };

export const CONTEXT_A: SearchContext = {
  workspaceId: 'W-A', generation: 7,
};
export const CONTEXT_B: SearchContext = {
  workspaceId: 'W-B', generation: 8,
};
export const A01: SearchItem = {
  id: 'A01', workspaceId: 'W-A', title: 'Angular Signals',
};
export const A02: SearchItem = {
  id: 'A02', workspaceId: 'W-A', title: 'RxJS trong Angular',
};
export const B01: SearchItem = {
  id: 'B01', workspaceId: 'W-B', title: 'NgRx SignalStore',
};

export function normalizeQuery(input: string): string {
  return input.trim().slice(0, 80);
}

export function sameContext(
  a: SearchContext | null,
  b: SearchContext | null,
): boolean {
  if (!a || !b) return a === b;
  return a.workspaceId === b.workspaceId &&
    a.generation === b.generation;
}
```

**Hợp đồng type quan trọng:** có `readonly` ở mọi field, payload `items` là `readonly SearchItem[]`, không cho reducer/pipeline sort hoặc mutate mảng input. TypeScript `readonly` là bảo vệ ở compile time, không phải freeze runtime; unit tests vẫn cần kiểm tra immutable transitions.

## 8. Pure transition là hàng rào ổn định khi thay state engine

```ts
// search-transition.ts
import {
  INITIAL_SEARCH_STATE,
  normalizeQuery,
  sameContext,
} from './search-core';
import type { SearchEvent, SearchState } from './search-core';

function matchesContext(
  state: SearchState,
  event: { workspaceId: string; generation: number },
): boolean {
  return state.context !== null &&
    state.context.workspaceId === event.workspaceId &&
    state.context.generation === event.generation;
}

function acceptsOutcome(
  state: SearchState,
  event: {
    workspaceId: string;
    generation: number;
    query: string;
    requestId: string;
  },
): boolean {
  return state.status === 'loading' &&
    matchesContext(state, event) &&
    state.appliedQuery === event.query &&
    state.activeRequestId === event.requestId;
}

export function transition(
  state: SearchState,
  event: SearchEvent,
): SearchState {
  switch (event.kind) {
    case 'contextChanged': {
      if (sameContext(state.context, event.context)) return state;
      return { ...INITIAL_SEARCH_STATE, context: event.context };
    }
    case 'submitted': {
      if (!matchesContext(state, event) || !event.requestId) return state;
      const query = normalizeQuery(event.query);
      if (!query) return state;
      if (state.status === 'loading' && state.appliedQuery === query) {
        return state; // Cùng query đang chạy → giữ request hiện tại.
      }
      return {
        ...state,
        appliedQuery: query,
        items: [],
        status: 'loading',
        activeRequestId: event.requestId,
        error: null,
      };
    }
    case 'cleared': {
      if (!state.context) return state;
      if (state.status === 'idle' &&
          state.appliedQuery === '' &&
          state.items.length === 0 &&
          state.activeRequestId === null &&
          state.error === null) return state;
      return {
        ...state,
        appliedQuery: '',
        items: [],
        status: 'idle',
        activeRequestId: null,
        error: null,
      };
    }
    case 'succeeded': {
      if (!acceptsOutcome(state, event)) return state;
      if (event.items.some(item =>
        item.workspaceId !== event.workspaceId,
      )) {
        return {
          ...state,
          status: 'failed',
          activeRequestId: null,
          error: 'Dữ liệu không thuộc workspace hiện hành.',
        };
      }
      return {
        ...state,
        items: event.items.map(item => ({ ...item })),
        status: 'ready',
        activeRequestId: null,
        error: null,
      };
    }
    case 'failed': {
      if (!acceptsOutcome(state, event)) return state;
      return {
        ...state,
        status: 'failed',
        activeRequestId: null,
        error: event.message,
      };
    }
  }
}
```

Những đặc điểm khiến `transition` dễ di trú:

- Không import Angular, NgRx, HTTP, Router hoặc RxJS.
- Một event + một state đầu vào → một state đầu ra.
- Dùng **request ID, query và context generation** để chặn response đến muộn.
- Không dùng `Date.now()`, `Math.random()` hay mutation side effect.
- Event `submitted` không liên quan workspace hiện hành hoặc trùng query đang loading là **no-op**.
- Client kiểm tra workspace của item trước khi hiển thị nhưng backend vẫn phải xác thực quyền.

**Giữ logic thuần không có nghĩa phải tự viết một state library.** Đây là lát cắt nghiệp vụ nhỏ được trích ra để các lớp Facade/NgRx dùng chung hợp đồng. Với một màn hình đơn giản chỉ có một counter, viết thêm core khổng lồ không cần thiết.

## 9. Test hành vi cơ bản trước khi nối HTTP hoặc DI

```ts
// search-transition.spec.ts
import {
  A01,
  A02,
  CONTEXT_A,
  CONTEXT_B,
  INITIAL_SEARCH_STATE,
} from './search-core';
import type { SearchItem } from './search-core';
import { transition } from './search-transition';

const submitted = (id: string, query: string) => ({
  kind: 'submitted' as const,
  workspaceId: 'W-A',
  generation: 7,
  requestId: id,
  query,
});

const succeeded = (
  id: string,
  query: string,
  items: readonly SearchItem[],
) => ({
  kind: 'succeeded' as const,
  workspaceId: 'W-A',
  generation: 7,
  requestId: id,
  query,
  items,
});

describe('Search behavior core', () => {
  it('submit hợp lệ -> loading, success -> ready', () => {
    const s0 = transition(INITIAL_SEARCH_STATE, {
      kind: 'contextChanged',
      context: CONTEXT_A,
    });
    const s1 = transition(s0, submitted('r1', ' angular '));
    expect(s1.status).toBe('loading');
    expect(s1.appliedQuery).toBe('angular');
    expect(s1.activeRequestId).toBe('r1');
    expect(s1.items).toEqual([]);

    const s2 = transition(s1, succeeded('r1', 'angular', [A01]));
    expect(s2.status).toBe('ready');
    expect(s2.items.map(x => x.id)).toEqual(['A01']);
    expect(s2.activeRequestId).toBeNull();
  });

  it('ready với [] khác idle', () => {
    const s0 = transition(INITIAL_SEARCH_STATE, {
      kind: 'contextChanged',
      context: CONTEXT_A,
    });
    const s1 = transition(s0, submitted('r1', 'none'));
    const s2 = transition(s1, succeeded('r1', 'none', []));
    expect(s2.status).toBe('ready');
    expect(s2.items).toEqual([]);
    expect(s2.status).not.toBe('idle');
  });

  it('result r1 không được ghi đè r2', () => {
    const s0 = transition(INITIAL_SEARCH_STATE, {
      kind: 'contextChanged',
      context: CONTEXT_A,
    });
    const s1 = transition(s0, submitted('r1', 'angular'));
    const s2 = transition(s1, submitted('r2', 'rxjs'));
    const ready = transition(
      s2, succeeded('r2', 'rxjs', [A02]),
    );

    const afterStale = transition(
      ready, succeeded('r1', 'angular', [A01]),
    );
    expect(afterStale).toBe(ready);
    expect(afterStale.items.map(x => x.id)).toEqual(['A02']);
  });

  it('chuyển workspace reset và từ chối result W-A cũ', () => {
    const s0 = transition(INITIAL_SEARCH_STATE, {
      kind: 'contextChanged',
      context: CONTEXT_A,
    });
    const pending = transition(
      s0, submitted('r1', 'angular'),
    );
    const moved = transition(pending, {
      kind: 'contextChanged',
      context: CONTEXT_B,
    });

    expect(moved.context).toEqual(CONTEXT_B);
    expect(moved.status).toBe('idle');
    expect(moved.items).toEqual([]);
    expect(moved.appliedQuery).toBe('');
    expect(moved.activeRequestId).toBeNull();
    expect(transition(
      moved, succeeded('r1', 'angular', [A01]),
    )).toBe(moved);
  });

  it('submit trùng khi đang loading không đổi active ID', () => {
    const s0 = transition(INITIAL_SEARCH_STATE, {
      kind: 'contextChanged', context: CONTEXT_A,
    });
    const s1 = transition(s0, submitted('r1', 'angular'));
    const repeated = transition(
      s1, submitted('r2', ' angular '),
    );
    expect(repeated).toBe(s1);
    expect(repeated.activeRequestId).toBe('r1');
  });
});
```

Các test này vẫn dùng được dù UI chuyển từ `AsyncPipe` sang `selectSignal` hoặc implementation từ Facade sang NgRx Store. Chúng kiểm tra **hành vi state transition**, không phụ thuộc template, DI hoặc lịch HTTP. Helper test dùng `readonly SearchItem[]` để mô tả payload một cách rõ ràng.

## 10. Chụp baseline ở ba mức, tránh chỉ chụp ảnh màn hình

Một bộ test hàng rào có các tầng khác nhau:

| Tầng | Đầu vào test | Assertion chính | Không thể tự chứng minh |
| --- | --- | --- | --- |
| **Core/unit** | State + Event | Status, IDs, no-op, immutable reference | GET đã bị unsubscribe. |
| **RxJS/Effect/HTTP** | Intent + HTTP responses tùy thứ tự | Số request, cancel, error recovery | DOM render đúng. |
| **Component/Router** | User event + navigation | Loading, empty, retry, Back/Forward, teardown | Server thực sự rollback. |

Nên giữ một số **golden traces** ngắn, ví dụ:

```text
contextChanged(W-A/7) -> idle
submitted(r1,angular) -> loading(r1)
submitted(r2,rxjs)    -> loading(r2)
succeeded(r2,[A02])   -> ready([A02])
succeeded(r1,[A01])   -> same state reference, no-op
contextChanged(W-B/8) -> idle, items=[]
```

Một trace có thể biến thành **dãy gọi reducer** và expected state sau mỗi bước. Không chỉ assert state cuối: màn hình có thể thoáng hiện dữ liệu cũ giữa hai transitions rồi kết thúc đúng, khiến test cuối cùng bỏ sót lỗi.

### “Golden snapshot” có phải luôn tốt?

Không. Một snapshot JSON toàn bộ DOM/Store rất lớn thường chứa chi tiết vô nghĩa: thứ tự object keys, class CSS, timestamps, nội dung dịch. Nếu test fail vì mọi thay đổi trình bày, nhóm sẽ có xu hướng cập nhật snapshot mà không đọc diff. Hãy viết assertion **vào contract thiết yếu** trước: status, query, workspace, IDs, cancel, error, ownership, user-visible text.

## 11. Dùng fake clock và HTTP testing để cố định timing

Các nguồn nondeterminism gây test flake:

- HTTP thực có độ trễ thay đổi, backend/cache không kiểm soát.
- `setTimeout`/`debounceTime` dùng wall-clock.
- Router/Angular effects có lịch render khác nhau giữa runner.
- Request r1/r2 về theo thứ tự không đảm bảo.
- Test khác làm bẩn singleton state hoặc dùng cùng fixture mutable.

**Thiết kế hàng rào:**

1. Với reducer, dùng pure function và fixture mới.
2. Với RxJS timing, dùng `TestScheduler.run` và subscription marbles.
3. Với Angular HTTP, dùng `HttpTestingController`, giữ response pending cho tới khi test `flush`.
4. Với UI, dùng `fixture.detectChanges()`/`whenStable()` hoặc scheduler testing API đúng phiên bản.
5. Với backend mutation, dùng test integration có môi trường được kiểm soát; không giả định client cancellation đồng nghĩa rollback.

**Không thêm `sleep(300)` chỉ để làm test “ổn định”.** Một test phải chỉ ra *event nào* kích hoạt transition; nếu chờ một khoảng ngẫu nhiên rồi assert, kết quả phụ thuộc tốc độ máy CI thay vì hợp đồng.

## 12. Định nghĩa “parity”: cùng kết quả chưa chắc cùng hành vi

Hai implementation đều render `[A02]` có thể khác nhau ở:

- Implementation A gửi **2 GET**, B gửi **1 GET** — có thể tốt nếu B lọc duplicate.
- A nhận success r1 cũ rồi tạm hiển thị A01 trong 100 ms; B không bao giờ commit A01.
- A giữ subscription sau khi component destroy; B dọn đúng.
- A chuyển failed → ready sau retry; B chết outer stream sau lỗi đầu.
- A clear khi đổi workspace; B giữ data W-A trong Store nhưng template ẩn nó.

Vì vậy parity nên được mô tả như một **vector hành vi**:

```text
P = {
  accepted_intents,
  state_transitions,
  user_visible_result,
  number_and_scope_of_requests,
  cancellation_timing,
  error_recovery,
  teardown,
  routing_history,
  security_scope
}
```

**Không yêu cầu mọi chi tiết implementation giống nhau:** một getter Signal và một `AsyncPipe` có lịch render khác biệt nhưng có thể cùng thỏa contract người dùng. Chỉ giữ **những timing semantics có ý nghĩa**: request cũ không commit, spinner phản ánh active request, việc chuyển workspace không lộ dữ liệu khác scope.

## 13. Legacy implementation: khoanh vùng trước khi thay đổi

Một kiểu code cũ dễ gặp:

```ts
// Pseudocode anti-pattern, không sử dụng trong sản phẩm.
class LegacySearchPage {
  query = '';
  items: SearchItem[] = [];
  loading = false;

  search(): void {
    this.loading = true;
    const workspace = this.session.workspaceId; // Một snapshot.
    this.http.get<SearchItem[]>(
      '/api/workspaces/' + workspace + '/search',
      { params: { q: this.query } },
    ).subscribe(items => {
      this.items = items;   // r1 có thể ghi đè r2.
      this.loading = false; // r1 có thể tắt spinner của r2.
    });
  }
}
```

Trong thực tế có thể còn subscription để đọc URL, Subject cập nhật filters và listener user events. Trước khi chuyển kiến trúc, **đánh dấu chính xác các output side effects**:

| Side effect | Nguồn phát hiện | Điều kiện giải phóng |
| --- | --- | --- |
| HTTP GET | User submit / context load | Request hoàn tất, query mới hủy request cũ, destroy owner. |
| Form draft updates | Input change | Local FormControl lifecycle. |
| Router navigation | Filter apply, user Back | Không tạo vòng lặp URL ↔ form. |
| WebSocket listener | Enter workspace | Leave workspace/owner destroy; không close socket shared. |
| Store dispatch | Result accepted | Cần requestId/context guard. |
| Loading flag | Run/start/end | Chỉ request active được clear; không nhờ finalize cũ ghi bừa. |

Legacy code trên **không phải hành vi chuẩn cần bảo toàn nguyên vẹn**. Nếu B06/B07 là yêu cầu sản phẩm, code cũ đang thiếu chúng: hàng rào phải làm test fail để chỉ ra **khoảng cách**. Migration nên sửa **theo một hợp đồng thống nhất**, không copy lỗi sang Facade mới.

## 14. Chọn đường migration dựa trên phạm vi chia sẻ state

Không phải mọi local `BehaviorSubject` đều cần biến thành NgRx Store.

| Trạng thái bài toán | Lựa chọn hợp lý | Lý do |
| --- | --- | --- |
| Một component dùng dữ liệu cục bộ | Angular Signals hoặc Reactive Forms | Đơn giản, owner rõ. |
| Một feature có một số streams async và nhiều component con | Feature-scoped Facade dùng RxJS/Signals hoặc SignalStore | Đóng gói logic, reuse trong feature. |
| Nhiều route chia sẻ entities, có cache/permissions/undo rõ ràng | NgRx Store + selectors + Effects | Action/history/global coordination có giá trị. |
| Luồng WebSocket/cancellable streams phức tạp | RxJS vẫn phù hợp ở I/O boundary | Signals không thay thế cancellation semantics của Observable. |
| Derived data đồng bộ từ signals | `computed`/linked state hợp version | Không cần tạo RxJS subscription chỉ để nhân đôi một phép tính. |
| Side effects cần event sourcing/audit | Hệ thống logging/backend có hợp đồng riêng | Redux DevTools không phải audit log production. |

**Tư duy tốt:** chọn state engine theo ownership, lifetime, fan-out, testability và operational concerns. Thay thư viện không giải quyết vấn đề **có hai nguồn sự thật** nếu bạn tiếp tục cho cả hai ghi cùng dữ liệu.

## 15. Bước di trú A: tách HTTP adapter khỏi component

Đừng vừa thay UI vừa viết lại toàn backend contract. Đặt I/O ở service có interface rõ, để test có thể điều khiển response:

```ts
// search-api.ts
import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import type { SearchItem } from './search-core';

@Injectable({ providedIn: 'root' })
export class SearchApi {
  private readonly http = inject(HttpClient);

  search(
    workspaceId: string,
    query: string,
  ): Observable<readonly SearchItem[]> {
    const url = '/api/workspaces/' +
      encodeURIComponent(workspaceId) + '/search';
    const params = new HttpParams().set('q', query);
    return this.http.get<readonly SearchItem[]>(url, { params });
  }
}
```

Giao diện này không trả `Promise` và không tự subscribe. Consumer quyết định:

- **Khi nào subscribe** → khi request được chấp nhận.
- **Khi nào unsubscribe** → query mới, clear/context change hoặc destroy owner.
- **Outcome nào được chấp nhận** → `transition` guard.

Nếu API thật dùng pagination, auth interceptor, retry hoặc ETag, giữ behavior đó trong **hợp đồng adapter riêng**, không âm thầm đổi GET/timeout khi chuyển state engine. Test có thể kiểm tra URL, params, headers cần thiết và cancellation bằng `HttpTestingController`.

### Vì sao trả Observable không phải lúc nào cũng tốt hơn Promise?

`HttpClient` vốn trả Observable có semantics unsubscribe/cancellation từ Angular transport. Nếu tích hợp một SDK chỉ có Promise đã khởi chạy, bọc bằng `from(promise)` **không biến promise thành cancellable**. Trong migration, cần ghi **thay đổi thật của khả năng hủy** như một contract change; không nói “đã dùng `switchMap` nên server chắc chắn dừng”.

## 16. Bước di trú B: Facade sở hữu state, UI chỉ dispatch intent

Facade này vẫn dùng **RxJS để xử lý async** và đưa **Signal read model** cho component. Nó không phải một framework state thứ hai toàn ứng dụng: provide **ở component scope**, có một owner ghi state và một pipeline duy nhất điều phối GET.

```ts
// search-facade.ts
import {
  DestroyRef,
  Injectable,
  inject,
} from '@angular/core';
import { toSignal, takeUntilDestroyed }
  from '@angular/core/rxjs-interop';
import {
  BehaviorSubject,
  EMPTY,
  Subject,
  catchError,
  filter,
  map,
  of,
  switchMap,
} from 'rxjs';
import { SearchApi } from './search-api';
import {
  INITIAL_SEARCH_STATE,
} from './search-core';
import type {
  SearchContext,
  SearchEvent,
  SearchState,
} from './search-core';
import { transition } from './search-transition';

type EventEnvelope = {
  readonly event: SearchEvent;
  readonly accepted: boolean;
  readonly after: SearchState;
};

type Command =
  | {
      readonly kind: 'run';
      readonly workspaceId: string;
      readonly generation: number;
      readonly query: string;
      readonly requestId: string;
    }
  | { readonly kind: 'cancel' };

@Injectable()
export class SearchFacade {
  private readonly destroyRef = inject(DestroyRef);
  private readonly api = inject(SearchApi);

  private readonly stateSubject = new BehaviorSubject<SearchState>(
    INITIAL_SEARCH_STATE,
  );
  private readonly dispatched = new Subject<EventEnvelope>();

  readonly state$ = this.stateSubject.asObservable();
  readonly state = toSignal(this.state$, { requireSync: true });

  constructor() {
    this.dispatched.pipe(
      map(({ event, accepted, after }): Command | null => {
        if (!accepted) return null;
        if (event.kind === 'submitted') {
          return {
            kind: 'run',
            workspaceId: event.workspaceId,
            generation: event.generation,
            requestId: event.requestId,
            // Lấy query đã normalize từ state ĐƯỢC CHẤP NHẬN,
            // không dùng raw input có whitespace dư.
            query: after.appliedQuery,
          };
        }
        if (event.kind === 'cleared' ||
            event.kind === 'contextChanged') {
          return { kind: 'cancel' };
        }
        return null; // Result không khởi động thêm GET.
      }),
      filter((c): c is Command => c !== null),
      switchMap(cmd => {
        if (cmd.kind === 'cancel') return EMPTY;

        return this.api.search(cmd.workspaceId, cmd.query).pipe(
          map(items => ({
            kind: 'succeeded' as const,
            workspaceId: cmd.workspaceId,
            generation: cmd.generation,
            query: cmd.query,
            requestId: cmd.requestId,
            items,
          })),
          catchError(() => of({
            kind: 'failed' as const,
            workspaceId: cmd.workspaceId,
            generation: cmd.generation,
            query: cmd.query,
            requestId: cmd.requestId,
            message: 'Không thể tải kết quả.',
          })),
        );
      }),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(event => this.dispatch(event));

    this.destroyRef.onDestroy(() => {
      this.dispatched.complete();
      this.stateSubject.complete();
    });
  }

  dispatch(event: SearchEvent): void {
    const before = this.stateSubject.value;
    const after = transition(before, event);
    if (after !== before) {
      this.stateSubject.next(after);
    }
    this.dispatched.next({
      event,
      accepted: after !== before,
      after,
    });
  }

  setContext(context: SearchContext | null): void {
    this.dispatch({ kind: 'contextChanged', context });
  }

  submit(query: string, requestId: string): void {
    const context = this.stateSubject.value.context;
    if (!context) return;
    this.dispatch({
      kind: 'submitted',
      workspaceId: context.workspaceId,
      generation: context.generation,
      query,
      requestId,
    });
  }

  clear(): void {
    this.dispatch({ kind: 'cleared' });
  }
}
```

### Vì sao Facade này tránh một số lỗi cũ?

1. **Một owner**: chỉ `dispatch` chuyển `stateSubject` qua hàm thuần `transition`.
2. **Không double subscribe HTTP**: một pipeline sở hữu request; UI đọc `state()`/`state$`, không subscribe GET.
3. **Intent accepted mới mở GET**: submit trùng khi loading được reducer no-op, EventEnvelope `accepted=false`, không restart request cũ.
4. **Query ở response là query đã áp dụng**: không đọc lại FormControl khi GET hoàn tất.
5. **Context change và clear accepted** tạo `cancel` đưa vào `switchMap`, unsubscribe inner pending.
6. **Response cũ từ nơi khác** chỉ qua `transition`; reducer guard không cho commit nếu scope/request đã hết hiệu lực.
7. **Lifecycle**: Facade được tạo ở component provider, `DestroyRef` thuộc component injector; khi component destroy, HTTP subscription được dọn.
8. **Một read model**: Signal `state` được tạo một lần từ hot `BehaviorSubject` đồng bộ, không gọi `toSignal` trong template hoặc trong mỗi click.

### Giới hạn thiết kế

- `BehaviorSubject.value` chỉ được Facade dùng **ngay trong một method điều phối** để lấy state hiện hành; không giữ snapshot này qua nhiều `await`.
- Code này không có caching/pagination/refresh policy ngoài hợp đồng đã nêu.
- `SearchFacade` **không có `providedIn:'root'`** vì muốn lifecycle component; nếu đem nó lên root, điều kiện teardown cũng đổi.
- `SearchFacade` dành cho **một instance tìm kiếm**. Nếu nhiều route cùng cần chia sẻ entities, có thể phải chuyển owner lên feature/global Store theo bước sau.
- `switchMap` đảm bảo unsubscribe client side; backend mutation cần hợp đồng riêng.

## 17. Component mới không biết HTTP nằm ở Facade hay NgRx

```ts
// search-page.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
} from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { SearchFacade } from './search-facade';

@Component({
  selector: 'app-search-page',
  standalone: true,
  imports: [ReactiveFormsModule],
  providers: [SearchFacade],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (facade.state().context; as ctx) {
      <p>Workspace {{ ctx.workspaceId }}</p>
      <form (submit)="submit($event)">
        <label for="query">Từ khóa</label>
        <input id="query" [formControl]="queryDraft" />
        <button type="submit">Tìm</button>
        <button type="button" (click)="clear()">Xóa</button>
      </form>

      @switch (facade.state().status) {
        @case ('idle') { <p>Chưa tìm.</p> }
        @case ('loading') {
          <p>Đang tìm {{ facade.state().appliedQuery }}...</p>
        }
        @case ('failed') {
          <p role="alert">{{ facade.state().error }}</p>
        }
        @case ('ready') {
          @if (facade.state().items.length === 0) {
            <p>Không có kết quả.</p>
          } @else {
            <ul>
              @for (item of facade.state().items; track item.id) {
                <li>{{ item.title }}</li>
              }
            </ul>
          }
        }
      }
    }
  `,
})
export class SearchPageComponent {
  readonly facade = inject(SearchFacade);
  readonly queryDraft = new FormControl('', {
    nonNullable: true,
  });

  readonly contextKey = computed(() => {
    const context = this.facade.state().context;
    return context
      ? context.workspaceId + '/' + context.generation
      : 'none';
  });

  private serial = 0;

  constructor() {
    effect(() => {
      // Reset CHỈ khi identity của workspace/session đổi.
      this.contextKey();
      this.queryDraft.setValue('', { emitEvent: false });
    });
  }

  submit(event: Event): void {
    event.preventDefault();
    // Event-time snapshot của draft.
    const query = this.queryDraft.value;
    this.facade.submit(query, 'page-' + (++this.serial));
  }

  clear(): void {
    this.queryDraft.setValue('');
    this.facade.clear();
  }
}
```

Ở app thật, session/route coordinator sẽ gọi `facade.setContext(...)` theo context đã được xác thực. Demo chỉ mô tả UI và lifecycle; nó **không tự chọn workspace**, tránh bịa một source không có trong hệ thống.

`contextKey` chỉ thay theo workspace/generation, không theo từng status/items của VM. `effect` reset bản nháp của workspace cũ, tránh user mang query chưa submit từ W-A sang W-B. Vì Angular effects có lịch thực thi theo change detection, component test phải đồng bộ scheduler/render đúng phiên bản thay vì trông chờ callback chạy đồng bộ ngay sau `setContext`.

**Cảnh báo scope:** Nếu component cũ vẫn còn phát GET cùng lúc và ghi vào cùng view, bạn đã có **hai owners**. Đổi component sang Facade nghĩa là ngừng side effect ghi state ở đường cũ của **chính luồng này**. Những màn hình không thuộc luồng tìm kiếm vẫn có thể giữ legacy implementation tới lượt di trú sau.

## 18. Test Facade + HTTP: thay implementation, không thay contract

```ts
// search-facade.spec.ts
import {
  Component,
  inject,
} from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { SearchFacade } from './search-facade';
import {
  A01, A02, CONTEXT_A, CONTEXT_B,
} from './search-core';

@Component({
  standalone: true,
  providers: [SearchFacade],
  template: `<p>{{ facade.state().status }}</p>`,
})
class FacadeHost {
  readonly facade = inject(SearchFacade);
}

describe('SearchFacade behavior parity', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [FacadeHost],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('r2 hủy r1 và chỉ commit A02', () => {
    const fixture = TestBed.createComponent(FacadeHost);
    const facade = fixture.componentInstance.facade;
    const backend = TestBed.inject(HttpTestingController);
    facade.setContext(CONTEXT_A);
    facade.submit(' angular ', 'r1');

    const r1 = backend.expectOne(req =>
      req.url === '/api/workspaces/W-A/search' &&
      req.params.get('q') === 'angular',
    );
    expect(r1.cancelled).toBeFalse();

    facade.submit('rxjs', 'r2');
    expect(r1.cancelled).toBeTrue();
    const r2 = backend.expectOne(req =>
      req.url === '/api/workspaces/W-A/search' &&
      req.params.get('q') === 'rxjs',
    );

    // Producer khác cố phát result r1 muộn.
    const pendingR2 = facade.state();
    facade.dispatch({
      kind: 'succeeded',
      workspaceId: 'W-A', generation: 7,
      requestId: 'r1', query: 'angular',
      items: [A01],
    });
    expect(facade.state()).toBe(pendingR2);

    r2.flush([A02]);
    expect(facade.state().status).toBe('ready');
    expect(facade.state().items.map(x => x.id)).toEqual(['A02']);

    fixture.destroy();
    backend.verify({ ignoreCancelled: true });
  });

  it('submit trùng không restart GET đang chạy', () => {
    const fixture = TestBed.createComponent(FacadeHost);
    const facade = fixture.componentInstance.facade;
    const backend = TestBed.inject(HttpTestingController);

    facade.setContext(CONTEXT_A);
    facade.submit('angular', 'r1');
    const r1 = backend.expectOne(req =>
      req.params.get('q') === 'angular',
    );
    facade.submit(' angular ', 'r2');

    expect(facade.state().activeRequestId).toBe('r1');
    expect(r1.cancelled).toBeFalse();
    backend.expectNone(req => req.params.get('q') === 'angular');

    r1.flush([A01]);
    expect(facade.state().status).toBe('ready');
    fixture.destroy();
    backend.verify();
  });

  it('context change hủy GET pending và xóa data W-A', () => {
    const fixture = TestBed.createComponent(FacadeHost);
    const facade = fixture.componentInstance.facade;
    const backend = TestBed.inject(HttpTestingController);

    facade.setContext(CONTEXT_A);
    facade.submit('angular', 'r1');
    const pending = backend.expectOne(req =>
      req.url === '/api/workspaces/W-A/search',
    );
    facade.setContext(CONTEXT_B);

    expect(pending.cancelled).toBeTrue();
    expect(facade.state().context).toEqual(CONTEXT_B);
    expect(facade.state().status).toBe('idle');
    expect(facade.state().items).toEqual([]);

    fixture.destroy();
    backend.verify({ ignoreCancelled: true });
  });

  it('destroy component hủy inner GET còn pending', () => {
    const fixture = TestBed.createComponent(FacadeHost);
    const facade = fixture.componentInstance.facade;
    const backend = TestBed.inject(HttpTestingController);
    facade.setContext(CONTEXT_A);
    facade.submit('angular', 'r1');
    const pending = backend.expectOne(req =>
      req.params.get('q') === 'angular',
    );
    fixture.destroy();
    expect(pending.cancelled).toBeTrue();
    backend.verify({ ignoreCancelled: true });
  });
});
```

**Tại sao cần test lifecycle riêng?** Một component dùng `AsyncPipe` hoặc `toSignal` đúng không đảm bảo **service root** đã dọn pipeline HTTP của nó. Ở đây Facade được provide **tại component**, nên `fixture.destroy()` cũng destroy owner của `takeUntilDestroyed`.

### DOM contract: gõ chưa submit thì không request, đổi workspace xóa draft

```ts
// search-page.component.spec.ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { SearchPageComponent } from './search-page.component';
import { A01, CONTEXT_A, CONTEXT_B } from './search-core';

it('typing không GET, submit GET, đổi context reset local draft', async () => {
  TestBed.configureTestingModule({
    imports: [SearchPageComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(SearchPageComponent);
  const backend = TestBed.inject(HttpTestingController);
  const facade = fixture.componentInstance.facade;

  facade.setContext(CONTEXT_A);
  fixture.detectChanges();
  await fixture.whenStable();

  const input = fixture.nativeElement.querySelector('#query')
    as HTMLInputElement;
  input.value = 'angular';
  input.dispatchEvent(new Event('input', { bubbles: true }));
  backend.expectNone(req => req.url.includes('/search'));

  const form = fixture.nativeElement.querySelector('form')
    as HTMLFormElement;
  form.dispatchEvent(new Event('submit', {
    bubbles: true,
    cancelable: true,
  }));
  expect(facade.state().status).toBe('loading');

  const get = backend.expectOne(req =>
    req.url === '/api/workspaces/W-A/search' &&
    req.params.get('q') === 'angular',
  );
  get.flush([A01]);
  fixture.detectChanges();
  await fixture.whenStable();
  expect(fixture.nativeElement.textContent)
    .toContain('Angular Signals');

  facade.setContext(CONTEXT_B);
  fixture.detectChanges();
  await fixture.whenStable();
  expect(input.value).toBe('');
  expect(facade.state().items).toEqual([]);
  expect(facade.state().context).toEqual(CONTEXT_B);

  fixture.destroy();
  backend.verify();
});
```

Test này kết hợp contract B01/B03/B07 với lifecycle Angular. Nó không giả định chỉ cần `transition` đúng là FormControl/DOM cũng đúng. Tùy phiên bản Angular/test runner, đồng bộ Signal effects bằng `detectChanges`/`whenStable` hoặc scheduler phù hợp; tránh `setTimeout(100)` và chỉ đo kết quả cuối.

### Đọc `verify({ignoreCancelled:true})` đúng

Trước khi gọi `verify`, test **đã assert** request nào phải canceled. `ignoreCancelled:true` chỉ ngăn canceled requests được tính là outstanding khi verify; không được dùng để bỏ qua GET ngoài mong đợi. Test nên dùng `expectOne/expectNone` để phát hiện double requests.

## 19. Bước di trú C: tạo port mỏng ở biên component

Nếu tương lai muốn thay Facade bằng NgRx Store mà không viết lại template, đặt **một contract tối thiểu** giữa UI và state owner.

```ts
// search-port.ts
import { InjectionToken } from '@angular/core';
import type { Signal } from '@angular/core';
import type {
  SearchContext,
  SearchState,
} from './search-core';

export interface SearchPort {
  readonly state: Signal<SearchState>;
  submit(query: string, requestId: string): void;
  setContext(context: SearchContext | null): void;
  clear(): void;
}

export const SEARCH_PORT = new InjectionToken<SearchPort>('SEARCH_PORT');
```

`SearchFacade` ở phần 16 đã có đúng các method/property cần thiết nên thỏa interface theo **structural typing** của TypeScript. Chỉ cần đổi provider và chỗ inject:

```ts
// Thay các dòng tương ứng trong SearchPageComponent.
import { SEARCH_PORT } from './search-port';

// Trong @Component({ ... }):
providers: [
  SearchFacade,
  { provide: SEARCH_PORT, useExisting: SearchFacade },
],

// Trong class:
readonly port = inject(SEARCH_PORT);

// Trong template, methods VÀ computed contextKey, thay
// facade.state()/facade.submit(...) thành port.state()/port.submit(...),
// tương tự port.clear(). Không giữ riêng facade instance.
```

**Đây là patch minh họa từng dòng**, không phải một component thứ hai tự chạy. Sau khi thay, template phải nhất quán sử dụng `port`. Không dùng `useClass:SearchFacade` kèm một provider khác nếu điều đó vô tình tạo **hai instance** — `useExisting` bảo đảm token dùng chính instance đã được tạo.

### Port không được lớn hơn nhu cầu của UI

Nếu thêm `httpClient`, `store`, `dispatchAnything`, `setEntireState` vào port, bạn chỉ đổi tên phụ thuộc mà vẫn trao quyền ghi dữ liệu bừa bãi. UI chỉ cần **đọc state** và **phát intent**. Chi tiết RxJS operator, Redux actions, cache và HTTP thuộc implementation.

### Có nên dùng port cho mọi component?

Không nhất thiết. Với một local counter đơn giản, port có thể chỉ làm tăng số file. Trong migration nhiều giai đoạn, port hữu ích khi cần **đổi implementation một luồng** và so sánh contract qua đúng một đường nối.

## 20. Bước di trú D: NgRx reducer adapter dùng lại behavior core

Chỉ chuyển state lên NgRx nếu nhiều nơi cần chia sẻ, đồng bộ lifecycle dài hơn component, hoặc lịch action/global tooling có giá trị. Bước này không thay logic `transition` mà chỉ **đưa event vào NgRx Store**.

```ts
// ngrx-search.actions.ts
import {
  createActionGroup,
  emptyProps,
  props,
} from '@ngrx/store';
import type {
  SearchContext,
  SearchItem,
} from './search-core';

export const NgrxSearchActions = createActionGroup({
  source: 'Search',
  events: {
    'Context Changed': props<{ context: SearchContext | null }>(),
    'Submitted': props<{
      workspaceId: string;
      generation: number;
      query: string;
      requestId: string;
    }>(),
    'Cleared': emptyProps(),
    'Succeeded': props<{
      workspaceId: string;
      generation: number;
      query: string;
      requestId: string;
      items: readonly SearchItem[];
    }>(),
    'Failed': props<{
      workspaceId: string;
      generation: number;
      query: string;
      requestId: string;
      message: string;
    }>(),
  },
});
```

```ts
// ngrx-search.reducer.ts
import { createReducer, on } from '@ngrx/store';
import { INITIAL_SEARCH_STATE } from './search-core';
import { transition } from './search-transition';
import { NgrxSearchActions as A } from './ngrx-search.actions';

export const ngrxSearchReducer = createReducer(
  INITIAL_SEARCH_STATE,
  on(A.contextChanged, (state, { context }) =>
    transition(state, { kind: 'contextChanged', context }),
  ),
  on(A.submitted, (state, action) =>
    transition(state, {
      kind: 'submitted',
      workspaceId: action.workspaceId,
      generation: action.generation,
      query: action.query,
      requestId: action.requestId,
    }),
  ),
  on(A.cleared, state =>
    transition(state, { kind: 'cleared' }),
  ),
  on(A.succeeded, (state, action) =>
    transition(state, {
      kind: 'succeeded',
      workspaceId: action.workspaceId,
      generation: action.generation,
      query: action.query,
      requestId: action.requestId,
      items: action.items,
    }),
  ),
  on(A.failed, (state, action) =>
    transition(state, {
      kind: 'failed',
      workspaceId: action.workspaceId,
      generation: action.generation,
      query: action.query,
      requestId: action.requestId,
      message: action.message,
    }),
  ),
);
```

**Lợi ích:** cùng dữ liệu và rules được áp dụng trong Facade lẫn NgRx. Test logic thuần (`transition`) không phải viết lại từ đầu. Tuy vậy, vẫn cần **integration test NgRx** để xác nhận action ordering, provider scope, Effect và cancellation.

### Điều không nên làm trong bước chuyển

```ts
// SAI: trong một kết quả HTTP, vừa ghi Facade vừa dispatch NgRx.
tap(items => facade.dispatch(successEvent(items))),
tap(items => store.dispatch(NgrxSearchActions.succeeded(...))),
```

Đoạn trên là **anti-pattern pseudocode**, chưa định nghĩa `successEvent`/`...`. Nếu cả hai đang cấp dữ liệu cho UI ở những nhánh khác nhau, race giữa hai writes làm application khó dự đoán. Thay vì “dual write”, có thể **chạy reducer thuần phía shadow để so output** mà không dispatch HTTP/writes thứ hai (phần 25).

## 21. NgRx Effects: giữ nguyên điều kiện accept/cancel của Facade

Khi chuyển async owner sang NgRx Effects, sai lầm dễ xảy ra là Effect nhận **mọi** action `Submitted` rồi `switchMap`, kể cả action bị reducer no-op. Khi đó một submit trùng có thể hủy GET đang active trong khi Store vẫn chờ request cũ.

Effect dưới đây lấy state sau reducer của action submit để lọc **những run commands có hiệu lực**:

```ts
// ngrx-search.effects.ts
import { inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { concatLatestFrom } from '@ngrx/operators';
import {
  EMPTY,
  catchError,
  distinctUntilChanged,
  filter,
  map,
  merge,
  of,
  switchMap,
} from 'rxjs';
import { SearchApi } from './search-api';
import { NgrxSearchActions as A } from './ngrx-search.actions';
import { selectSearchState } from './ngrx-search.selectors';

type RunCommand = {
  readonly kind: 'run';
  readonly workspaceId: string;
  readonly generation: number;
  readonly requestId: string;
  readonly query: string;
};
type Command = RunCommand | { readonly kind: 'cancel' };

export const ngrxSearchEffect = createEffect(
  (
    actions$ = inject(Actions),
    store = inject(Store),
    api = inject(SearchApi),
  ) => {
    const run$ = actions$.pipe(
      ofType(A.submitted),
      concatLatestFrom(() => store.select(selectSearchState)),
      filter(([action, state]) =>
        state.status === 'loading' &&
        state.context?.workspaceId === action.workspaceId &&
        state.context?.generation === action.generation &&
        state.activeRequestId === action.requestId,
      ),
      map(([action, state]): RunCommand => ({
        kind: 'run',
        workspaceId: action.workspaceId,
        generation: action.generation,
        requestId: action.requestId,
        query: state.appliedQuery, // Query đã normalize bởi reducer.
      })),
      // Bảo vệ cả replay cùng logical request ID khi đang pending.
      distinctUntilChanged((a, b) =>
        a.requestId === b.requestId &&
        a.workspaceId === b.workspaceId &&
        a.generation === b.generation &&
        a.query === b.query,
      ),
    );

    const cancel$ = actions$.pipe(
      ofType(A.contextChanged, A.cleared),
      concatLatestFrom(() => store.select(selectSearchState)),
      // Nếu action contextChanged là no-op khi đang loading,
      // state vẫn loading => KHÔNG hủy GET hợp lệ.
      // Nếu clear/context đổi thật, reducer đã đưa state về idle.
      filter(([, state]) => state.status !== 'loading'),
      map((): Command => ({ kind: 'cancel' })),
    );

    return merge(run$, cancel$).pipe(
      switchMap(command => {
        if (command.kind === 'cancel') return EMPTY;
        return api.search(command.workspaceId, command.query).pipe(
          map(items => A.succeeded({
            workspaceId: command.workspaceId,
            generation: command.generation,
            query: command.query,
            requestId: command.requestId,
            items,
          })),
          catchError(() => of(A.failed({
            workspaceId: command.workspaceId,
            generation: command.generation,
            query: command.query,
            requestId: command.requestId,
            message: 'Không thể tải kết quả.',
          }))),
        );
      }),
    );
  },
  { functional: true },
);
```

### Điểm cần kiểm tra khi đưa Effect vào dự án

- `concatLatestFrom` phù hợp với **NgRx selector phát giá trị đồng bộ**, không dùng nó để “lấy HTTP” từ cold Observable chưa emit.
- `run$` lọc action bị reducer từ chối **trước `switchMap`**, không để nó hủy request hiện hành.
- `distinctUntilChanged` so **run command được chấp nhận**, dựa trên hợp đồng request ID duy nhất trong scope. Nếu ID bị tái sử dụng, cần chỉnh chính sách.
- `cancel$` dùng state **sau action** để phân biệt một context-change no-op đang loading với clear/reset thực sự. Khi state đang `ready`, phát cancel không ảnh hưởng inner nào đang active (đã hoàn tất).
- Lỗi được bắt **bên trong inner**, vì vậy một GET lỗi không làm outer Effect ngừng nhận action mới.
- HTTP cancellation ở client không tự tạo action `Canceled`; nếu nghiệp vụ cần biểu diễn cancel, phải đặc tả event/transition riêng.
- NgRx Effect root có thể sống lâu hơn một component; hủy request theo **context change**, không chỉ dựa vào component destroy.

**Quan trọng về đăng ký:** không cung cấp `ngrxSearchEffect` hai lần ở root và route. Mỗi owner effect chỉ nên được đăng ký đúng scope; duplicate Effects có thể tạo **hai GET** cho một action, dù reducer vẫn bất biến.

## 22. NgRx adapter và đường nối UI bằng cùng `SearchPort`

```ts
// ngrx-search.selectors.ts
import { createFeature } from '@ngrx/store';
import { ngrxSearchReducer } from './ngrx-search.reducer';

export const ngrxSearchFeature = createFeature({
  name: 'search',
  reducer: ngrxSearchReducer,
});

export const selectSearchState =
  ngrxSearchFeature.selectSearchState;
```

```ts
// ngrx-search-port.ts
import { Injectable, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import type { SearchContext } from './search-core';
import { NgrxSearchActions as A } from './ngrx-search.actions';
import { selectSearchState } from './ngrx-search.selectors';

@Injectable()
export class NgrxSearchPort {
  private readonly store = inject(Store);
  readonly state = this.store.selectSignal(selectSearchState);

  setContext(context: SearchContext | null): void {
    this.store.dispatch(A.contextChanged({ context }));
  }

  submit(query: string, requestId: string): void {
    const context = this.state().context; // Snapshot tại event.
    if (!context) return;
    this.store.dispatch(A.submitted({
      workspaceId: context.workspaceId,
      generation: context.generation,
      query,
      requestId,
    }));
  }

  clear(): void {
    this.store.dispatch(A.cleared());
  }
}
```

Hai implementations (`SearchFacade` và `NgrxSearchPort`) đều thỏa `SearchPort` từ phần 19. Khi chọn NgRx, composition root cung cấp:

```ts
// Ví dụ bootstrap app standalone dành cho NgRx owner.
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { ngrxSearchReducer } from './ngrx-search.reducer';
import { ngrxSearchEffect } from './ngrx-search.effects';

const providersForNgrx = [
  provideStore({ search: ngrxSearchReducer }),
  provideEffects({ ngrxSearchEffect }),
];
```

Và tại component boundary:

```ts
// Thay providers của SearchPageComponent trong phần 17:
providers: [
  NgrxSearchPort,
  { provide: SEARCH_PORT, useExisting: NgrxSearchPort },
],
```

**Không gắn lại `SearchFacade` vào cùng boundary rồi subscribe/dispatch cho nó song song.** Đường UI qua `SEARCH_PORT` chỉ có **một instance được chọn**; context coordinator cũng phải phát thay đổi ngữ cảnh đến owner được chọn, không phát vào hai owners có side effects.

### Về lifecycle của provider

`provideStore({search:...})` trong root làm feature sống theo root. Nếu ứng dụng muốn scope theo route, dùng `provideState`/route providers theo NgRx version và thiết kế session ownership cụ thể. Đổi scope từ component lên root **là thay đổi lifecycle** — cần test logout, route leave và dữ liệu cũ không tồn tại sai ngữ cảnh.

## 23. Contract tests nên chạy lại cho **cả hai implementations**

Port cho phép viết một tập test có dạng:

```ts
// search-port.contract.ts — test factory minh họa.
import type { SearchPort } from './search-port';
import { CONTEXT_A, A01 } from './search-core';

export function assertCommonSearchContract(
  port: SearchPort,
  deliverResult: () => void,
): void {
  port.setContext(CONTEXT_A);
  port.submit('angular', 'r1');

  expect(port.state().status).toBe('loading');
  expect(port.state().activeRequestId).toBe('r1');

  deliverResult(); // Test driver flush GET r1 với [A01].
  expect(port.state().status).toBe('ready');
  expect(port.state().items.map(x => x.id)).toEqual([A01.id]);

  port.clear();
  expect(port.state().status).toBe('idle');
  expect(port.state().items).toEqual([]);
}
```

**Test factory này chưa tự khởi tạo providers**. Mỗi implementation cần một test driver tạo port ở đúng injector, cung cấp HTTP fake và hàm `deliverResult` tương ứng, rồi gọi **cùng tập assertions**. Chúng ta vẫn cần các test riêng cho scope, duplicate Effects registration, runtime checks và teardown — contract chung không tự đảm bảo toàn bộ wiring đúng.

### Ma trận contract cốt lõi

| Test | Legacy đã sửa | Facade | NgRx |
| --- | --- | --- | --- |
| Submit → loading → ready | PASS | PASS | PASS |
| Ready rỗng khác idle | PASS | PASS | PASS |
| Error → submit khác → ready | PASS | PASS | PASS |
| r2 hủy r1 và không commit stale | PASS | PASS | PASS |
| Submit trùng khi loading không mở GET khác | PASS | PASS | PASS |
| Đổi workspace reset + cancel | PASS | PASS | PASS |
| Context trùng không cancel | PASS | PASS | PASS |
| Owner destroy giải phóng tài nguyên | PASS theo legacy scope | PASS theo component | PASS theo route/root policy |

Các ô `PASS` ở đây là **tiêu chí phải đạt**, không phải thông báo test đã chạy trên dự án thực. Trước khi rollout, pipeline CI phải thực sự chạy test và xuất kết quả tương ứng. Hành vi legacy đã sai phải có bug fix riêng trước khi khẳng định parity.

## 24. Kiểm thử NgRx integration riêng: provider, Effect, HTTP và hủy

Pure `transition` xanh không chứng minh `provideStore`/`provideEffects` được đăng ký đúng. Một integration test cần tạo Store thật và cho HTTP pending:

```ts
// ngrx-search.integration.spec.ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

import { A01, A02, CONTEXT_A, CONTEXT_B }
  from './search-core';
import { ngrxSearchReducer } from './ngrx-search.reducer';
import { ngrxSearchEffect } from './ngrx-search.effects';
import { NgrxSearchPort } from './ngrx-search-port';
import { NgrxSearchActions as A } from './ngrx-search.actions';
import { Store } from '@ngrx/store';

describe('NgRx owner SearchPort integration', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideStore({ search: ngrxSearchReducer }),
        provideEffects({ ngrxSearchEffect }),
        NgrxSearchPort,
      ],
    });
  });

  it('ngữ cảnh W-A, r2 thắng r1 và stale không commit', () => {
    const port = TestBed.inject(NgrxSearchPort);
    const backend = TestBed.inject(HttpTestingController);

    port.setContext(CONTEXT_A);
    port.submit('angular', 'r1');
    const old = backend.expectOne(req =>
      req.url === '/api/workspaces/W-A/search' &&
      req.params.get('q') === 'angular',
    );

    port.submit('rxjs', 'r2');
    expect(old.cancelled).toBeTrue();
    const current = backend.expectOne(req =>
      req.url === '/api/workspaces/W-A/search' &&
      req.params.get('q') === 'rxjs',
    );

    const pending = port.state();
    TestBed.inject(Store).dispatch(A.succeeded({
      workspaceId: 'W-A', generation: 7,
      query: 'angular', requestId: 'r1',
      items: [A01],
    }));
    expect(port.state()).toBe(pending);

    current.flush([A02]);
    expect(port.state().status).toBe('ready');
    expect(port.state().items.map(x => x.id)).toEqual(['A02']);
    backend.verify({ ignoreCancelled: true });
  });

  it('context event trùng không hủy GET, W-B mới hủy', () => {
    const port = TestBed.inject(NgrxSearchPort);
    const backend = TestBed.inject(HttpTestingController);

    port.setContext(CONTEXT_A);
    port.submit('angular', 'r1');
    const pending = backend.expectOne(req =>
      req.params.get('q') === 'angular',
    );
    port.setContext({ workspaceId: 'W-A', generation: 7 });
    expect(pending.cancelled).toBeFalse();
    expect(port.state().activeRequestId).toBe('r1');

    port.setContext(CONTEXT_B);
    expect(pending.cancelled).toBeTrue();
    expect(port.state().context).toEqual(CONTEXT_B);
    expect(port.state().status).toBe('idle');
    backend.verify({ ignoreCancelled: true });
  });

  it('cùng query nhưng request ID mới khi loading là no-op', () => {
    const port = TestBed.inject(NgrxSearchPort);
    const backend = TestBed.inject(HttpTestingController);
    port.setContext(CONTEXT_A);
    port.submit('angular', 'r1');
    const first = backend.expectOne(req =>
      req.params.get('q') === 'angular',
    );
    port.submit(' angular ', 'r2');
    expect(port.state().activeRequestId).toBe('r1');
    expect(first.cancelled).toBeFalse();
    backend.expectNone(req => req.params.get('q') === 'angular');

    first.flush([A01]);
    expect(port.state().status).toBe('ready');
    backend.verify();
  });
});
```

**Kết luận có giới hạn:** test chứng minh hủy GET client trên testing backend và state guard cho stale action. Nó không chạy browser Redux DevTools, không xác nhận server đã ngừng xử lý hoặc mọi phiên bản NgRx dùng cùng scheduling. Với cấu hình test runner/lazy feature khác, điều chỉnh bootstrapping theo API của phiên bản dự án, **không dùng sleep làm lời giải mặc định**.

## 25. Shadow comparison: đọc hai logic, nhưng **chỉ một luồng thực hiện I/O**

Đôi khi cần chứng minh reducer mới tạo cùng state được người dùng nhìn thấy trước khi chuyển cờ. Cách ít rủi ro:

1. **Một nguồn events đã được chuẩn hóa** (không chứa secrets).
2. Một owner hiện hành vẫn thực hiện I/O và commit state thật.
3. Reducer mới chạy ở **pure shadow mode** trên bản sao state/events **đã loại dữ liệu nhạy cảm**.
4. So một **projection của hành vi có ý nghĩa**, không cần so mọi field nội bộ.
5. Ghi divergence theo loại và chuỗi event tối thiểu, không ghi toàn payload/PII.

```ts
// shadow-replay.ts
import {
  INITIAL_SEARCH_STATE,
} from './search-core';
import type {
  SearchEvent,
  SearchState,
} from './search-core';
import { transition } from './search-transition';

type PureReducer = (
  state: SearchState, event: SearchEvent,
) => SearchState;

export interface ObservableContract {
  readonly context: string;
  readonly status: string;
  readonly query: string;
  readonly ids: readonly string[];
  readonly errorKind: 'none' | 'present';
}

export function projectContract(state: SearchState): ObservableContract {
  return {
    context: state.context
      ? state.context.workspaceId + '/' + state.context.generation
      : 'none',
    status: state.status,
    query: state.appliedQuery,
    ids: state.items.map(item => item.id),
    errorKind: state.error === null ? 'none' : 'present',
  };
}

export function replay(
  reducer: PureReducer,
  events: readonly SearchEvent[],
): readonly ObservableContract[] {
  let state = INITIAL_SEARCH_STATE;
  return events.map(event => {
    state = reducer(state, event);
    return projectContract(state);
  });
}

export function comparePureTransitions(
  oldReducer: PureReducer,
  newReducer: PureReducer,
  events: readonly SearchEvent[],
): readonly number[] {
  const oldStates = replay(oldReducer, events);
  const nextStates = replay(newReducer, events);
  return oldStates.flatMap((a, i) =>
    JSON.stringify(a) === JSON.stringify(nextStates[i]) ? [] : [i],
  );
}

// Ví dụ: dùng cùng pure reducer ở hai đầu cho kết quả không khác.
// Với migration thật, oldReducer là adapter thuần đã xác định
// từ legacy behavior; newReducer là implementation ứng viên.
const noDivergence = comparePureTransitions(
  transition, transition,
  [{ kind: 'contextChanged',
     context: { workspaceId: 'W-A', generation: 7 } }],
);
```

### Vì sao projection không chứa tất cả state?

Version mới có thể đổi internal cache key, pagination bookkeeping hoặc cách tổ chức entities. So toàn bộ JSON sẽ báo “khác” dù hành vi user không đổi. Project vào **status, appliedQuery, context, IDs theo đúng thứ tự, loại lỗi** giúp nhận ra thay đổi có ý nghĩa.

Tuy nhiên, **chỉ so IDs không đủ** nếu title/permission/price là behavior quan trọng. Tùy contract của luồng, bổ sung những field được phép dùng trong **môi trường test/dữ liệu giả**. `projectContract` ở trên còn giữ cả `query` để test đối chiếu **trong bộ nhớ**: nếu query thật có thể chứa PII, **không log/export projection ấy**. Telemetry production chỉ nên gửi các tín hiệu tổng hợp đã được chính sách dữ liệu cho phép; không tự xem hash của truy vấn ít entropy là đã ẩn danh an toàn.

### Shadow compare không phải duplicate side effect

**Không** mở hai HTTP GET hoặc hai POST thật để “so”. Với mutation như thanh toán, hai POST có thể gây giao dịch trùng. Với GET, đôi khi request cũng tạo access log/cost/rate limit. Chạy song song **hai pure reducers** từ một trace đã có là cách khác biệt cốt lõi.

### Nếu legacy đã có bug?

Một contract khác dự kiến có thể báo divergence và đó là **thay đổi được chấp nhận**, không phải fail ngầm. Tạo danh mục `approved deviations` với ca test và lý do (ví dụ “stale r1 không còn ghi đè r2”), không dùng một allowlist rộng “bỏ mọi khác biệt ready state”.

## 26. Feature flag là một đường nối owner, không phải điều kiện nằm trong mọi reducer

Một flag migration lý tưởng chọn **một SearchPort và một effect owner** tại composition root. Nó không được phép thay đổi tùy ý giữa một HTTP đang pending.

```ts
// search-provider-choice.ts — các providers của component boundary.
import type { Provider } from '@angular/core';
import { SEARCH_PORT } from './search-port';
import { SearchFacade } from './search-facade';
import { NgrxSearchPort } from './ngrx-search-port';

export function chooseSearchPortProviders(
  useNgrxSearch: boolean,
): Provider[] {
  return useNgrxSearch
    ? [
        NgrxSearchPort,
        { provide: SEARCH_PORT, useExisting: NgrxSearchPort },
      ]
    : [
        SearchFacade,
        { provide: SEARCH_PORT, useExisting: SearchFacade },
      ];
}
```

Trong app thật, root providers **cũng** phải chọn registration NgRx Store/Effects tương ứng với flag, và legacy component không được mount side effects song song. `chooseSearchPortProviders` chỉ minh họa **component-side provider choice**, không tự đăng ký/ngắt mọi root Effect.

### Chính sách đổi flag an toàn

- Gán cohort/flag **trước khi tạo luồng**, ổn định trong session hoặc tới **mốc điều hướng/reload an toàn**.
- Nếu đổi implementation lúc đang có GET pending, chủ động hủy owner cũ, reset hoặc hydrate state mới **một lần**, rồi mới nhận intent.
- Đừng switch giữa hai owners theo mỗi action; request r1 có thể bắt đầu ở Facade nhưng success r1 bị đưa vào Store mới với metadata không khớp.
- Feature flag dùng để **giảm phạm vi lỗi**, không phải thay cho contract tests.
- Rollback phải xóa subscription/timer của owner lỗi trước khi kích hoạt owner khác, tránh double HTTP/dispatch.

**Nguyên tắc:** nếu không có cơ chế hot-swap đã được thiết kế và kiểm thử đầy đủ, **chuyển flag có hiệu lực ở lần reload/route activation kế tiếp**, không ở giữa một interaction.

## 27. Rollback: khôi phục owner cũ chứ không restore state mù quáng

Trong migration, một rollout có thể lộ lỗi mà unit tests chưa bao phủ. Cần định nghĩa rollback **trước** khi bật flag:

1. Cờ tắt sẽ dùng lại implementation đã ổn định cho **request mới** ở một boundary an toàn.
2. Request đang pending của owner mới phải bị hủy hoặc được xử lý theo chính sách đã định.
3. Không mang một `activeRequestId` thuộc owner mới sang owner cũ rồi để owner cũ tự đoán.
4. Nếu state có dữ liệu server, chuyển owner phải **refetch/invalidate** theo quyền và version hiện hành, không copy object mutable không kiểm soát.
5. Các mutation đã commit trên server **không bị rollback** bằng cờ client.
6. Những action logs hoặc shadow data cần xử lý theo retention/data policy.
7. Sau rollback, chạy lại hàng rào tối thiểu: login/context, tìm kiếm, error/retry, cancel, route leave, không leak.

### Không dùng Redux DevTools time travel để rollback sản phẩm

Time travel thay state trong công cụ development, không hoàn tác HTTP, WebSocket, local storage và database. **Rollback release** là lựa chọn lại version/owner kết hợp data migration/compatibility đúng; không phải di chuyển con trỏ action history.

### Nếu migration làm đổi schema persistence?

Phải có plan data upgrade/downgrade **độc lập với UI flag**: version field, backward-compatible reader, migration idempotent và chính sách khi rollback gặp dữ liệu schema mới. Bài tập tìm kiếm dùng state volatile nên không minh họa persistence; không vì thế mà bỏ qua yêu cầu này trong sản phẩm có offline cache/hydration.

## 28. Một kế hoạch migration theo PR nhỏ và bằng chứng đi kèm

Đề xuất chuỗi PR cho một luồng **đang được sử dụng**:

| PR | Thay đổi tối thiểu | Hàng rào phải xanh trước merge | Có đổi hành vi? |
| --- | --- | --- | --- |
| PR-0 | Ghi inventory, trace và các test hiện trạng | Characterization tests chạy được | Chưa |
| PR-1 | Tách types/`normalizeQuery`/`transition` | Pure transition tests và no-mutation assertions | Không, trừ bug fix được đặc tả |
| PR-2 | Đưa `HttpClient` sang `SearchApi` | URL/query/status/error/abort tests | Không |
| PR-3 | Đưa state owner vào Facade, UI chỉ đọc Signal/dispatch intent | Contract + component lifecycle + HTTP parity | Không ngoài bug fix được ghi |
| PR-4 | Thêm `SearchPort` và provider boundary | Cùng UI assertions với Facade | Không |
| PR-5 | Thêm NgRx reducer/Effects **chưa bật cho người dùng** | Reducer + real Store/Effect/HTTP test | Không |
| PR-6 | Shadow pure reducer, feature flag ở composition root | No unexpected divergence; không double GET | Không |
| PR-7 | Canary có kiểm soát; so metrics/telemetry | B01–B12 và release gates thực tế | Không ngoài approved deviations |
| PR-8 | Tắt đường cũ, dọn adapter obsolete, xóa flag sau thời gian ổn định | Test suite vẫn xanh sau khi bỏ legacy | Không |

**Thứ tự là gợi ý**, có thể gom PR không thay hành vi quá nhỏ nếu overhead review lớn, hoặc tách sâu hơn nếu migration rủi ro. Điều không nên làm là nhảy trực tiếp từ PR-0 tới “xóa toàn bộ RxJS và viết lại NgRx” mà không có ranh giới kiểm chứng.

### Cách tách một PR

Một PR nên nói rõ:

1. Luồng nào được sở hữu.
2. Những file/owner nào bắt đầu và kết thúc ở biên đó.
3. Hành vi nào giữ nguyên, hành vi nào sửa có chủ đích.
4. Test/trace nào chứng minh.
5. Cách bật, quan sát và rollback.
6. Phần nào **chưa migration**, chưa được tự đổi.

Không coi số dòng code xóa được là KPI chính. Một PR thêm vài test và adapter tạm thời có thể có giá trị hơn PR xóa hàng nghìn dòng nhưng mất khả năng rollback.

## 29. Ma trận rủi ro và cách ưu tiên luồng

Nên ưu tiên “**tác động đủ nhỏ, chứng cứ dễ tạo, rủi ro chấp nhận được**”, thay vì chỉ chọn file dễ sửa nhất.

| Tiêu chí | Rủi ro thấp | Rủi ro cao |
| --- | --- | --- |
| Số consumer | Một component | Nhiều route/feature cùng dùng |
| Thời gian sống owner | Tồn tại trong view | Root application/session lâu dài |
| Dữ liệu | UI flags không nhạy cảm | Dữ liệu cá nhân, quyền theo tenant |
| Async | GET hữu hạn, latest-wins rõ | WebSocket, upload, mutation giao dịch |
| Backend | Idempotent GET, retry được | POST có side effects/financial operations |
| Khả năng test | HttpTestingController/fake clock có sẵn | Nguồn ngoài không mô phỏng được |
| Persistence | Không lưu | IndexedDB/offline cache/SSR hydration |
| Routing | Không phụ thuộc URL | Param/query, Back/Forward, deep link |

Một thứ tự thường hợp lý:

1. **UI draft/derived state** có owner rõ.
2. **GET tìm kiếm** hoặc filter flow có thể test cancellation.
3. **Shared entity selector/state** có hợp đồng cụ thể.
4. **Global Effects/cache/workspace sessions**.
5. **Mutation/WebSocket/offline state** sau khi ownership và backend contracts đã được xác nhận.

Đây là **heuristic**, không phải xếp hạng bắt buộc. Nếu một bug bảo mật đang xảy ra ở luồng mutation, xử lý rủi ro đó ngay theo quy trình an toàn; không trì hoãn chỉ vì kế hoạch migration kỹ thuật ưu tiên GET.

## 30. Đặt release gates theo mục tiêu thật, không theo con số bịa sẵn

Trước rollout, định nghĩa các chỉ số quan sát được. Không cần phải có 100 metrics; chỉ cần những chỉ số **gắn với bất biến/hành vi** của luồng.

| Metric | Ý nghĩa | Test/bằng chứng |
| --- | --- | --- |
| Accepted submits | Số intent thực sự khởi động logical request | State transition log |
| HTTP attempts per accepted search | Phát hiện double subscriptions/retry thừa | HTTP testing, Network |
| Stale result commits | Số outcome không đúng active request nhưng đổi state | Reducer invariant; phải 0 theo contract |
| Cross-workspace data visibility | Data W-A xuất hiện trong view W-B | Contract/security tests; phải 0 |
| Error recovery | GET lỗi xong còn tìm tiếp được | Error→submit→success test |
| Pending request after leave | Owner đã rời mà còn request client pending | Subscription/HTTP teardown tests |
| Duplicate action rate | Phát hiện UI/event sources lặp | Action instrumentation (không PII) |
| Search response latency | Thời gian từ submit đến hợp đồng ready/failed | Browser metrics có context |
| Render long tasks | Component/render tốn CPU | Angular Profiler + Performance |

Các giá trị **“phải 0”** là các invariant do ví dụ này định nghĩa: stale commit/cross-workspace visibility không được xảy ra. Những ngưỡng latency, tỷ lệ lỗi server, memory và số requests có thể phụ thuộc dữ liệu thực, thiết bị và SLA riêng; **không tự đặt** kiểu “mọi request phải nhanh hơn 100 ms” nếu chưa có baseline.

### Một rollout theo tầng

```text
Development + CI (contract tests)
  → Internal cohort với dữ liệu giả/được phép
  → Canary nhỏ, theo dõi divergence/HTTP/error/latency
  → Mở rộng cohort theo ngưỡng đã phê duyệt
  → Default implementation mới
  → Gỡ đường cũ sau thời gian xác minh
```

Nếu có bất biến bảo mật bị vi phạm, **dừng rollout/rollback**, không chờ hoàn thành một giai đoạn canary. Các tỷ lệ cohort và thời gian quan sát phải dựa trên traffic, rủi ro và chính sách release của ứng dụng, không cố định trong một bài học.

## 31. Luồng URL/Router phải có hàng rào riêng

Một migration state có thể làm thay đổi nguồn sự thật của filter:

- Legacy: `queryParamMap` → form → GET.
- Implementation mới: local Signal filter → Router navigate → queryParamMap → GET.

Nếu hai phía đều “tự đồng bộ” hai chiều, có thể tạo **navigation loop**, request lặp hoặc làm hỏng Back/Forward.

### Contract cần nêu trước

| Hành vi | Expected |
| --- | --- |
| Người dùng mở deep link `/search?q=rxjs` | Form và applied query khởi tạo từ URL. |
| User đổi filter và nhấn Apply | URL cập nhật một lần theo policy history. |
| User nhấn Back | Form/applied state phản ánh URL cũ; không navigate vòng lặp. |
| Query params không liên quan | Giữ hoặc xóa có chủ đích theo contract merge/replace. |
| Query rỗng/không hợp lệ | Normalize về default/canonical URL, tránh loop. |
| Component reuse | Theo `queryParamMap` stream, không giữ snapshot cũ. |

### Mẫu đồng bộ một chiều

```ts
// Pseudocode kiến trúc, không phải nguyên component tự chạy.
// Luồng A: URL -> appliedFilters -> UI/GET
route.queryParamMap.pipe(
  map(params => normalizeFiltersFromUrl(params)),
  distinctUntilChanged(sameFilters),
  takeUntilDestroyed(destroyRef),
).subscribe(filters => applyFromUrl(filters));

// Luồng B: user intent -> Router, không tự loop bằng valueChanges.
function onApply(newFilters: Filters): void {
  const normalized = normalizeFilters(newFilters);
  if (sameFilters(normalized, currentAppliedFilters())) return;
  router.navigate([], {
    relativeTo: route,
    queryParams: serializeFilters(normalized),
    queryParamsHandling: 'merge',
  });
}
```

`Filters`, `normalizeFiltersFromUrl` và các hàm kia là **pseudocode helpers** thuộc contract URL của ứng dụng. Khi triển khai, phải xét default keys cần xóa bằng `null`, external params, fragment và history policy (`replaceUrl` vs push); **không copy snippet rồi xem là trọn bộ URL synchronization**.

### Hàng rào RouterTestHarness

Một test di trú có thể mở `/search?q=angular`, thay form thành `rxjs`, assert URL mới, nhấn Back/điều hướng về `angular`, rồi assert state và GET tương ứng. **Không chỉ test form field**: việc chuyển Router ownership có thể phá deep link/history dù UI nhìn đúng lúc chưa bấm Back.

## 32. SSR/hydration và cache: state “ban đầu” có thể đã chứa dữ liệu

Với Angular SSR/hydration hoặc app có persisted state, **initial state trên client** có thể khác `INITIAL_SEARCH_STATE` trong demo. Migration có thể vô tình:

- Gửi GET trùng khi server đã render và transfer dữ liệu.
- Ghi đè state đã hydrate bằng default rỗng trong constructor.
- Chạy effect trước khi session context được khôi phục.
- Dùng cache W-A cho W-B vì thiếu workspace/generation key.
- Dùng timestamp của server và client khác múi giờ/đồng hồ để so tính mới.

### Checklist chuyên biệt

1. Xác định **nguồn ban đầu có thẩm quyền**: URL, server transfer state, persisted cache hay API?
2. Không chạy hai **initial-load side effects** khi hydration và Router đều phát cùng intent.
3. Cache key gồm các chiều dữ liệu ảnh hưởng validity: workspace, generation/session, query, pagination/sort khi có.
4. Không lưu secrets trong TransferState/browser storage hoặc Redux history.
5. Đặt policy invalidation rõ khi login/logout/context change.
6. Test SSR state → client hydration → user input tiếp theo; không chỉ client-only route.

**Không mặc định mọi ứng dụng Angular đều dùng SSR**. Nếu dự án chỉ client-render, phần này có thể đánh dấu N/A; nhưng khi chuyển root state owner, phải xác định rõ trước để không vô tình thêm state initialization race.

## 33. Mutation/optimistic updates không thể di trú như GET latest-wins

Luồng tìm kiếm GET có thể dùng `switchMap` hủy request cũ. Một thao tác **Save Order** hoặc **Pay** thì khác:

```text
User gửi Save(r1)
  -> Backend đã nhận r1
User chỉnh dữ liệu và gửi Save(r2)
  -> Client unsubscribe r1
  != Backend đã rollback Save(r1)
```

Với mutation, contract phải trả lời:

- Có cho phép **hai lệnh ghi chạy song song** không?
- Có yêu cầu xử lý theo thứ tự không (`concatMap`)?
- Có bỏ click mới khi đang xử lý không (`exhaustMap`)?
- Nếu dùng optimistic UI, khi server từ chối thì rollback về **version nào**, có thể đã có update khác trong lúc chờ?
- Backend hỗ trợ **idempotency key**, ETag/version/If-Match và conflict resolution không?
- Nếu user rời route, có tiếp tục theo dõi outcome server qua root owner không?

**Không dùng `switchMap` một cách máy móc** cho POST chỉ vì nó hoạt động với GET. Nếu đang migration một feature ghi dữ liệu, kiểm thử hàng rào phải bao gồm server outcome, retries, duplicate dispatches và conflict — không chỉ so state ready/failed ở client.

### Một lưu ý về audit/tracing

NgRx action history có ích cho development, nhưng **không tự tạo được audit log đáng tin cậy** cho backend mutations. Audit cần server-side identity, operation status và retention/authorization rõ ràng.

## 34. Chuyển Observable sang Signal đúng nơi, giữ RxJS ở I/O

Một số refactor nhỏ có thể chuyển dần view read model:

```ts
// Trước: template dùng AsyncPipe
readonly vm$ = this.store.select(selectSearchVm);

// Sau: template dùng Signal
readonly vm = this.store.selectSignal(selectSearchVm);
```

Đây là thay đổi **consumer read API**, không bắt buộc đổi reducer, Effects, HTTP hoặc data ownership. Hàng rào nên kiểm tra:

- Loading/ready/failed render giống contract.
- Một source cold HTTP không bị subscribe thêm chỉ vì thêm `toSignal`.
- Không tạo `toSignal(...)` nhiều lần trong `computed`/method.
- Đọc state theo reactive dependency, không chụp một lần `const current = vm()` rồi render từ biến ấy suốt component.
- Component destruction giải phóng subscriptions thuộc owner phù hợp.

### Khi cần RxJS toSignal interop

```ts
// Minh họa với Observable đã tồn tại và có giá trị ban đầu hợp lệ.
import { toSignal } from '@angular/core/rxjs-interop';
import type { Observable } from 'rxjs';
import type { SearchState } from './search-core';

// Đặt trong Angular injection context (constructor/property initializer).
readonly vm = toSignal(this.vm$ as Observable<SearchState>, {
  initialValue: INITIAL_SEARCH_STATE,
});
```

Snippet này cần `INITIAL_SEARCH_STATE` import từ `search-core`, và `vm$` đã khai báo trong class. `initialValue` có thể là một trạng thái **idle giả** nếu feature thật đã hydrate; dùng source đồng bộ/`requireSync:true` **chỉ khi source bảo đảm emit ngay**. Không bịa trạng thái ready hoặc items khi API còn pending.

### SignalStore ở đâu trong kế hoạch?

NgRx SignalStore có thể là **owner feature state thay Facade** nếu app cần các method và computed state nhưng chưa cần global action history. Dùng `withState`/`withComputed`/`withMethods`/`rxMethod` theo đúng phiên bản, nhưng **các contract B01–B12 vẫn giữ nguyên**: async GET, hủy khi context đổi, result correlation, error recovery, cleanup, quyền ghi. Chọn SignalStore không xóa vấn đề ownership hay async cancellation.

## 35. Hàng rào lỗi HTTP: một GET lỗi không làm chết luồng tìm kiếm

Một migration thường làm thay đổi vị trí `catchError` mà developer không nhận ra. Nếu `catchError` nằm ngoài `switchMap` và trả `of(failure)` rồi complete, outer stream có thể không nghe `Submitted` tiếp theo.

```ts
// ANTI-PATTERN: error làm kết thúc workflow outer.
const result$ = intents$.pipe(
  switchMap(query => api.search(workspaceId, query)),
  catchError(() => of({ kind: 'failed' as const })),
);
```

Với workflow “một request lỗi, user vẫn tìm tiếp được”, đặt xử lý lỗi trong **inner** như `SearchFacade`/`ngrxSearchEffect` ở các phần trên.

### Facade HTTP error → recovery test

```ts
// Thêm it(...) trong describe SearchFacade behavior parity (phần 18).
it('r1 lỗi rồi vẫn nhận submit r2 thành công', () => {
  const fixture = TestBed.createComponent(FacadeHost);
  const facade = fixture.componentInstance.facade;
  const backend = TestBed.inject(HttpTestingController);
  facade.setContext(CONTEXT_A);

  facade.submit('angular', 'r1');
  const r1 = backend.expectOne(req =>
    req.params.get('q') === 'angular',
  );
  r1.flush('Unavailable', {
    status: 503,
    statusText: 'Service Unavailable',
  });
  expect(facade.state().status).toBe('failed');
  expect(facade.state().error).not.toBeNull();
  expect(facade.state().activeRequestId).toBeNull();

  facade.submit('rxjs', 'r2');
  expect(facade.state().status).toBe('loading');
  const r2 = backend.expectOne(req =>
    req.params.get('q') === 'rxjs',
  );
  r2.flush([A02]);
  expect(facade.state().status).toBe('ready');
  expect(facade.state().error).toBeNull();

  fixture.destroy();
  backend.verify();
});
```

### NgRx Effect cũng cần một test tương ứng

NgRx integration `provideStore({ search: ... })`/`provideEffects` ở phần 24 là test driver phù hợp. Dispatch r1, `backend.expectOne(...).flush('error',{status:503,statusText:'...'})`, assert `port.state().status==='failed'`; dispatch r2, flush success, assert `ready`. Đây là test **wiring giữa reducer và Effect**, không tự suy từ việc core `transition` xử lý `failed` đúng.

**Không “sửa” failed state bằng cách cố định `status='ready'` trong template**. Hiển thị thông báo lỗi phải theo contract, và UI retry phải kích hoạt một logical request mới, không hồi sinh subscription đã kết thúc.

## 36. Hàng rào toán tử: đừng đổi `switchMap` thành `mergeMap` vì code gọn

Tại cùng hai event, các flattening operators cho hành vi khác nhau:

| Operator | r1 pending, r2 phát | Phù hợp khi |
| --- | --- | --- |
| `switchMap` | Unsubscribe r1, bắt đầu r2. | Search latest-wins. |
| `mergeMap` | Cả r1 và r2 có thể còn chạy; outcome có thể đảo thứ tự. | Các công việc song song độc lập. |
| `concatMap` | R2 chờ r1 kết thúc rồi mới bắt đầu. | Ghi tuần tự/queue cần ordering. |
| `exhaustMap` | R2 bị bỏ nếu r1 đang chạy. | Chặn double submit cho một thao tác đang active. |

Với state reducer hiện tại, nếu đổi Effect sang `exhaustMap` nhưng reducer vẫn nhận r2 và đặt `activeRequestId='r2'`, GET r1 có thể trả result nhưng bị guard từ chối; r2 **không hề được gửi**, UI kẹt loading. Đó là **mất parity chức năng** dù cả hai operators đều “giảm request đồng thời”.

### Marble test cho chính sách latest-wins

```ts
// search-flattening.marble.spec.ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('r2 hủy inner r1 tại đúng frame', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
    const intents$ = hot('-a------b----------|');
    const r1$ = cold('----------x|');
    const r2$ = cold('--y|');

    const result$ = intents$.pipe(
      switchMap(id => id === 'a' ? r1$ : r2$),
    );

    expectObservable(result$).toBe('----------y--------|');
    expectSubscriptions(r1$.subscriptions).toBe('-^------!');
    expectSubscriptions(r2$.subscriptions).toBe('--------^--!');
  });
});
```

Frame 1 subscribe r1, frame 8 r2 đến → unsubscribe r1, frame 10 nhận y, frame 11 inner r2 complete, frame 19 outer complete. **`expectSubscriptions` quan trọng như `expectObservable`**: chỉ assert output y không chứng minh producer r1 đã được giải phóng tài nguyên.

### `finalize` không có nghĩa “request thành công”

Một callback `finalize(() => loading.set(false))` chạy cả khi complete, error **và unsubscribe**. Nếu r1 bị cancel khi r2 bắt đầu, finalize của r1 không được tắt spinner đang đại diện cho r2. Dùng request ID ở owner hoặc reducer guard; test **trạng thái trung gian r2 vẫn loading** ngay sau khi r1 bị hủy.

## 37. Hàng rào ownership: không giữ subscription khi owner rời đi

Một migration có thể biến một service component-scoped thành root-scoped vì muốn “dễ share”. Điều đó đổi lifecycle:

```text
Component-scoped Facade:
mount -> subscribe source -> navigate away -> component injector destroy
                                         -> unsubscribe GET/listener

Root-scoped Store/Effect:
app bootstrap -> Effect subscribe Actions
route leave -> root Effect còn sống (có chủ đích)
           -> phải có cancel theo context/route/session
```

Với root Effect, **outer Actions subscription có thể sống lâu một cách hợp lệ**. Điều cần test là **inner GET của context cũ** đã hủy, chứ không đòi mọi subscriptions toàn ứng dụng phải bằng 0 khi user rời một component.

### Resource counters thay cho heap threshold bất định

```ts
// pattern-test.ts — ý tưởng fake resource cho nguồn tùy chỉnh.
import { Observable } from 'rxjs';

let active = 0;
let setups = 0;
let teardowns = 0;

const resource$ = new Observable<number>(subscriber => {
  active++;
  setups++;
  // Giữ subscription pending để test đúng lifecycle.
  return () => {
    active--;
    teardowns++;
  };
});

const sub = resource$.subscribe();
expect(active).toBe(1);
sub.unsubscribe();
expect(active).toBe(0);
expect(setups).toBe(teardowns);
```

Trong component test, thay manual `sub.unsubscribe()` bằng `fixture.destroy()` khi kiểm tra `takeUntilDestroyed`/`AsyncPipe`/`toSignal` gắn đúng injector; trong tests Store root, dispatch `Context Changed/Cleared` đúng policy. Với WebSocket **shared**, một consumer rời đi chỉ dọn listener của nó, không đóng socket của consumer khác.

**Không dùng số đo heap duy nhất làm unit test chống leak:** garbage collector và cache có nhiều yếu tố nondeterministic. Dùng resource handle, subscription logs, request cancellation và test mount/unmount lặp trước; heap profiling phục vụ điều tra bổ sung.

## 38. Test bất biến state: migration không được mutate snapshot cũ

Một codebase cũ đôi khi cập nhật state bằng:

```ts
// SAI: sửa mảng đang được Store consumers dùng chung.
state.items.push(newItem);
return { ...state };
```

Chỉ spread root không bảo vệ nested array. Điều này có thể làm selector memoization không tính lại và phá khả năng time travel. `transition` ở phần 8 tạo `items` mới từ response; test có thể đóng băng state/action trước khi chạy để bắt mutation:

```ts
// search-immutability.spec.ts
import {
  A01, CONTEXT_A, INITIAL_SEARCH_STATE,
} from './search-core';
import { transition } from './search-transition';

it('update giữ nguyên state và event đầu vào', () => {
  const initial = transition(INITIAL_SEARCH_STATE, {
    kind: 'contextChanged', context: CONTEXT_A,
  });
  const loading = transition(initial, {
    kind: 'submitted',
    workspaceId: 'W-A',
    generation: 7,
    query: 'angular',
    requestId: 'r1',
  });
  const before = structuredClone(loading);
  const event = Object.freeze({
    kind: 'succeeded' as const,
    workspaceId: 'W-A',
    generation: 7,
    query: 'angular',
    requestId: 'r1',
    items: Object.freeze([Object.freeze({ ...A01 })]),
  });

  // Freeze một tầng không tự freeze object lồng; test đã
  // freeze riêng items và các item trong action.
  const next = transition(Object.freeze(loading), event);
  expect(loading).toEqual(before);
  expect(next).not.toBe(loading);
  expect(next.items).not.toBe(event.items);
  expect(next.items.map(x => x.id)).toEqual(['A01']);
  expect(event.items[0].title).toBe('Angular Signals');
});
```

`structuredClone` ở đây chỉ dùng cho **snapshot test của plain data** trong môi trường hỗ trợ API này. Với state có `Map`/`Set`/Date/custom classes, cần policy và assertions khác. **Không dùng `Object.freeze(state)` nông như một chứng minh tổng quát** rằng mọi nested object đã immutable.

## 39. Những lỗi thường gặp khi chuyển chỉ một phía của hợp đồng

**Những thay đổi dưới đây thường tạo lỗi “nửa mới nửa cũ”:**

| Thay một phía | Quên phần còn lại | Hậu quả |
| --- | --- | --- |
| UI dùng Signal mới | Facade cũ vẫn gọi `subscribe` HTTP | Double request hoặc hai owners. |
| Reducer có active ID | Effect không lọc duplicate | Hủy request hợp lệ và kẹt loading. |
| Effect có `switchMap` | Reducer không guard stale action | Producer khác có thể ghi đè state. |
| Đưa Facade lên root | Chỉ test `fixture.destroy()` | HTTP/listener root vẫn sống. |
| Chuyển Filter sang URL | Giữ form `valueChanges` navigate hai chiều | Navigation feedback loop. |
| Chuyển router params sang Signal | Giữ constructor `snapshot` cũ để fetch | Component reuse hiển thị sai route. |
| Dùng `toSignal` trên HTTP cold | Template còn `AsyncPipe` subscribe cùng HTTP | Hai GET vì hai subscriptions. |
| Thêm cache `shareReplay` | Không key theo workspace | Trả dữ liệu W-A ở W-B. |
| Dùng NgRx Effects root | Không reset lúc logout | Result session cũ có thể commit. |
| Bật flag new state owner | Legacy vẫn dispatch/subscribe | Dual write và khó rollback. |
| So JSON shadow | So cả field nội bộ mới | False divergence, làm nhiễu triage. |
| Dùng migration cho POST | Hủy client tưởng rollback server | Duplicate/conflicting mutations. |

**Mỗi hàng là một cặp test cần có:** chẳng hạn Effect thay đổi cần test Store state **và** HTTP cancellation; component thay đổi cần test Signal/DOM **và** owner destruction. Nếu test chỉ một phía, hàng rào không chắn được lỗi ở ranh giới hai công nghệ.

## 40. Hai mươi bốn anti-pattern trong di trú kiến trúc state

### Lỗi 1: Viết lại cả ứng dụng trong một PR

Không thể cô lập lỗi do Router, Facade, Store, HTTP hay cache. **Sửa:** chọn một feature flow, chia thành các chuyển đổi có contract tests.

### Lỗi 2: “Test xanh” chỉ vì so giá trị cuối

R1 cũ có thể thoáng hiển thị sai rồi r2 sửa lại. **Sửa:** assert state sau từng event, subscription timing và UI intermediate states.

### Lỗi 3: Sao chép bug cũ vì coi characterization test là specification

Legacy đang overwrite stale data nên test snapshot cũ cũng mong stale overwrite. **Sửa:** phân loại observed vs desired, phê duyệt thay đổi hành vi và viết test bug fix rõ.

### Lỗi 4: Chuyển `BehaviorSubject` thành `signal` mà vẫn giữ hai owners

Cả service cũ và SignalStore mới ghi `items`; output phụ thuộc thứ tự chạy. **Sửa:** chỉ một source of truth và một commit path.

### Lỗi 5: Component subscribe HTTP trực tiếp, Facade cũng mở GET

Một submit tạo hai requests và hai callbacks. **Sửa:** giao quyền I/O cho một owner, UI chỉ gửi intent/đọc VM.

### Lỗi 6: Tạo `toSignal` liên tục trong getter hoặc template

Mỗi lần tạo có thể sinh subscription mới và sai injection context. **Sửa:** tạo một Signal trong owner thích hợp, reuse.

### Lỗi 7: Chỉ đổi data shape, không test reference identity

Copy nested object thiếu tầng hoặc clone toàn state làm selector memoization sai. **Sửa:** test immutable input và `toBe`/`not.toBe` cho nhánh thay đổi.

### Lỗi 8: Đổi `switchMap` thành `mergeMap` mà không sửa result guard

Response đảo thứ tự có thể ghi đè dữ liệu mới. **Sửa:** chọn operator theo semantics; guard tại điểm commit.

### Lỗi 9: Đổi sang `exhaustMap` nhưng reducer vẫn chờ intent bị bỏ

UI loading mãi vì request ID active không có HTTP. **Sửa:** cùng một policy accept/drop từ intent tới request.

### Lỗi 10: Action no-op vẫn khởi động Effect

Duplicate submit bị reducer no-op nhưng Effect hủy GET hợp lệ. **Sửa:** gate theo state sau reducer/accepted command trước `switchMap`.

### Lỗi 11: Catch lỗi ngoài inner rồi hoàn tất luồng

Một GET lỗi khiến app không tìm tiếp được. **Sửa:** test error→new request, `catchError` ở inner theo policy.

### Lỗi 12: Chỉ kiểm tra unsubscribe bằng việc không còn DOM update

Timer/WebSocket/HTTP upstream có thể vẫn sống. **Sửa:** assert teardown callback, `cancelled` hoặc subscription marble.

### Lỗi 13: Đưa feature-scoped service lên root mà không thay cancel policy

Destroy component không hủy root-owned request. **Sửa:** định nghĩa lại owner/lifetime, cancel theo workspace/logout.

### Lỗi 14: Coi `shareReplay` là cache đúng mọi workspace

Replay dữ liệu W-A ở W-B. **Sửa:** cache key theo scope, query và lifecycle, thêm invalidate policy.

### Lỗi 15: Gán giá trị Store cho một local writable Signal rồi sync hai chiều

Vòng lặp, conflict và updates đến muộn. **Sửa:** derived Signal/read-only projection, một owner ghi.

### Lỗi 16: Làm flag đổi implementation giữa request pending

Result phát sang owner mới với active ID lạ. **Sửa:** cohort ổn định đến safe boundary, hủy/hydrate có hợp đồng nếu hot-swap.

### Lỗi 17: Shadow mode gửi HTTP hoặc mutation thật hai lần

GET tăng cost, POST có thể tạo giao dịch trùng. **Sửa:** shadow so **pure transition** từ cùng trace, không duplicate side effects.

### Lỗi 18: So toàn JSON state mà không biết field nào là contract

Internal cache keys khác cũng báo regression. **Sửa:** behavioral projection có schema/field được phê duyệt, đánh dấu deviations có chủ đích.

### Lỗi 19: Bật Redux DevTools production làm audit

Action history không phải audit log bảo mật và có nguy cơ lộ PII. **Sửa:** telemetry production tối thiểu, bảo vệ bằng policy/retention.

### Lỗi 20: Tăng `maxAge` để thay test

History dài hơn không tự bắt stale race, mutation hoặc resource leak. **Sửa:** chuyển trace thành unit/HTTP/marble tests.

### Lỗi 21: Sửa URL filter ownership nhưng không test Back

Deep link và history bị hỏng dù submit/render hiện tại đúng. **Sửa:** Router tests cho init, Apply, Back, canonical params.

### Lỗi 22: Di trú SSR/persistence mà không xét bootstrap race

Initial default ghi đè hydrated state, GET bị lặp. **Sửa:** nêu rõ nguồn ban đầu authoritative và test hydration flow.

### Lỗi 23: Dùng client cancel để suy backend đã rollback POST

Server có thể đã commit. **Sửa:** idempotency/version/reconciliation ở backend và integration tests.

### Lỗi 24: Xóa đường legacy trước khi có rollback đáng tin cậy

Canary có vấn đề nhưng không có owner ổn định để quay lại. **Sửa:** giữ old path có giới hạn trong thời gian quan sát, tháo bỏ chỉ sau khi gates được xác nhận.

## 41. Bài tập thực hành: chọn một luồng, bảo vệ hợp đồng, rồi di trú

**Quy ước:** mọi tình huống A–L dưới đây **độc lập**. Khi nhắc W-A/7, W-B/8, A01/A02/B01 hoặc r1/r2, mỗi tình huống bắt đầu từ trạng thái được mô tả **riêng của nó**, không cộng dồn state/số GET từ tình huống trước. Các con số trong ví dụ là dữ kiện giả lập để học cách thiết kế test, **không phải metrics production**.

### Tình huống A — Đổi local derived property sang Signal

Component có `const countAtInit = items.length`, sau đó list thêm A02 nhưng UI vẫn hiện 1.

**Yêu cầu:** chuyển thành `computed`/selector, viết test trước/sau update, chỉ ra vì sao cần **giữ Signal reference** thay vì snapshot constructor. Xếp change vào loại refactor hay bug fix?

### Tình huống B — Di trú GET từ component vào Facade

Legacy component gọi `http.get(...).subscribe(...)` mỗi lần submit. Khi r1 chưa xong, user submit r2.

**Yêu cầu:** viết contract B02/B06/B09, tạo `SearchApi`, Facade `switchMap` và test HTTP r1 canceled khi r2 tới; không cho component mở GET riêng sau migration.

### Tình huống C — Kết quả cũ đến từ cache ngoài HTTP

R2 đã ready với A02. Một WebSocket/cache adapter dispatch `Succeeded(r1,[A01])`.

**Yêu cầu:** chỉ ra vì sao `switchMap` của HTTP **không đủ**. Test `transition(ready,staleEvent)===ready` và giữ metadata request gốc.

### Tình huống D — Chuyển Facade sang NgRx

Feature hiện có `SearchFacade`, UI dùng `SEARCH_PORT`. NgRx reducer/Effect được thêm nhưng chưa bật.

**Yêu cầu:** xác định các files/owners được đổi khi bật flag, test cùng port contract trước và sau, và giải thích cách tránh **dual write**.

### Tình huống E — Hai Effects đăng ký trùng

Sau migration, một `Submitted(r1)` phát đúng một action nhưng Network có hai GET.

**Yêu cầu:** kiểm tra `provideEffects` ở root/route, số subscriptions, viết integration assertion `expectOne`/`expectNone`. Vì sao action history không chứng minh chỉ có một HTTP attempt?

### Tình huống F — GET lỗi rồi user tìm tiếp

GET `angular` trả HTTP 503. Sau đó người dùng submit `rxjs` và server trả [A02].

**Yêu cầu:** expected transitions `loading(r1) → failed(r1) → loading(r2) → ready([A02])`. Viết test HTTP; không đặt catch ngoài pipeline khiến outer stream complete.

### Tình huống G — Context đổi nhưng không có request mới

User ở W-A/7 gửi r1 rồi chuyển W-B/8. W-A GET vẫn pending; không có `Submitted` nào cho W-B.

**Yêu cầu:** luồng điều phối phải có **cancel command độc lập** với submit mới. Test `pending.cancelled===true` và state W-B idle, items rỗng.

### Tình huống H — Cùng workspace nhưng phiên khác

W-A/generation 7 có GET r1. User logout rồi login lại W-A/generation 9; response r1 về.

**Yêu cầu:** test response bị từ chối do generation không khớp, mặc dù workspace ID giống. Nêu vì sao backend vẫn phải kiểm tra quyền thật.

### Tình huống I — Router Back gây vòng lặp

URL `?q=angular` đã khôi phục form. `form.valueChanges` lại gọi `router.navigate`; Router phát param change và form patch thêm lần nữa.

**Yêu cầu:** đề xuất URL → applied state và UI intent → navigate, dùng `emitEvent:false` khi patch form từ URL và semantic no-op guard. Viết Router test Apply→Back không tăng navigation vô hạn.

### Tình huống J — Shadow comparison làm double POST

Nhóm muốn so legacy/new cho Save bằng cách gửi cùng payload tới server hai lần.

**Yêu cầu:** chỉ ra rủi ro transaction duplicate. Thiết kế **pure shadow replay** hoặc staging test data với idempotency contract; không chạy hai mutation production.

### Tình huống K — Flag chuyển giữa HTTP pending

R1 đã khởi động ở Facade. Feature flag thay sang NgRx trong khi r1 còn pending.

**Yêu cầu:** chọn policy ổn định flag tới reload/route activation, hoặc thiết kế rõ cancel old owner + bootstrap new owner; không dispatch response r1 vào NgRx mới như success vô chủ.

### Tình huống L — Luồng ghi yêu cầu server version

Người dùng Save version 4 trong khi server đã có version 5. Client dùng `switchMap` và cho rằng GET/POST mới nhất thắng.

**Yêu cầu:** chọn contract ETag/If-Match hoặc version check, xử lý HTTP 409/412, nêu khác biệt giữa client request ID và server concurrency token. Viết backend integration test, không chỉ DOM success.

### Bảng tự đối chiếu

| Ca | Điều phải chứng minh |
| --- | --- |
| A | Derived state có dependency reactive; không dùng snapshot khởi tạo. |
| B | Một owner HTTP, query mới hủy GET cũ, cleanup khi destroy. |
| C | Reducer/owner guard ở commit, không tin chỉ vào RxJS unsubscribe. |
| D | Cùng SearchPort contract; NgRx/Fascade không cùng ghi state. |
| E | Không duplicate Effects registration; một GET theo logical accepted request. |
| F | Error là state hợp lệ; outer stream vẫn sống để retry. |
| G | Context change hủy GET đang pending dù không có submit mới. |
| H | Generation mới làm result phiên cũ vô hiệu; server authorization vẫn có. |
| I | URL là source ở đường đọc, navigate chỉ từ user intent, no feedback loop. |
| J | Shadow chỉ chạy pure computation, không nhân đôi giao dịch. |
| K | Flag ổn định ở safe boundary, cleanup owner cũ trước new. |
| L | Server version/idempotency mới kiểm soát mutation conflict. |

### Bài tập mở rộng: thiết kế một PR thật

Tự chọn **một** luồng nhỏ có chủ sở hữu rõ. Viết một đề xuất gồm:

```text
Luồng: ...
Owner cũ: ...
Owner mới: ...
Các input/output được giữ: ...
Bug cần sửa có chủ đích: ...
Pure transition / I/O boundary: ...
Test characterization: ...
Test contract: ...
HTTP / lifecycle / Router tests: ...
Metric trước/sau: ...
Feature flag và safe switch boundary: ...
Rollback policy: ...
Điều ngoài scope PR: ...
```

Sau đó thực hiện **một PR**. Chỉ chuyển tiếp luồng khác khi PR này có kiểm thử và bằng chứng triển khai theo đúng quy trình nhóm, không vì checklist nói phải di trú hết ứng dụng.

## 42. Checklist trước khi coi một luồng đã được di trú

### A. Phạm vi và hợp đồng

1. **Đúng một luồng được chọn**: biết trigger, input, output và chủ sở hữu.
2. **Owner cũ/owner mới đã ghi rõ**: state nào được ghi ở đâu.
3. **Behavior inventory tồn tại**: success, empty, loading, error, stale, clear, teardown.
4. **Đã phân loại refactor/bug fix/product change**: không gọi mọi thứ là behavior-preserving.
5. **Legacy bugs được mô tả riêng**, không biến hành vi sai thành contract vĩnh viễn.
6. **State ownership không có dual write** ở bất kỳ bước rollout nào.
7. **Dữ liệu cục bộ và shared được phân biệt**: draft form không bị nâng lên Store thiếu lý do.
8. **API adapter có contract rõ**: endpoint, query params, errors, timeout, auth, headers khi áp dụng.
9. **Result metadata được giữ từ intent**: workspace, generation, requestId, query.
10. **Backend authorization/version không phụ thuộc chỉ vào client state**.

### B. Test logic và reactive semantics

11. **Pure transition tests xanh** với state/action fixtures độc lập.
12. **No-op returns same reference** theo hợp đồng, không copy thừa.
13. **State/action không bị mutate**; nested arrays/objects được xử lý bất biến.
14. **Ready rỗng khác idle/loading**, và error message có trạng thái riêng.
15. **Success + failure đều guard** requestId/context/query.
16. **Response stale không commit**, dù producer ngoài HTTP dispatch action cũ.
17. **Operator policy hợp nghiệp vụ**: latest-wins, queue, parallel hoặc ignore busy.
18. **Submit trùng bị từ chối trước side effect**, không tự hủy request active.
19. **Replay cùng request ID không mở request mới** khi source có thể phát lại.
20. **Lỗi HTTP không giết stream nhận intent tiếp theo**.
21. **HTTP cancellation được test** bằng request pending và `cancelled`.
22. **Subscription marbles kiểm tra đúng frame unsubscribe**, không chỉ output.
23. **Resource teardown được test** ở đúng owner lifecycle.
24. **Không có duplicate subscriptions** vì cả `AsyncPipe` và manual subscribe cùng cold source.
25. **Signal/toSignal có lifecycle đúng** và không tạo lại trong method/template.

### C. Angular, Router và persistence

26. **Component không giữ snapshot constructor quá hạn** khi dependency có thể đổi.
27. **Form draft không bị lẫn với applied query**; reset theo context nếu UX yêu cầu.
28. **Selector memoization/identity được kiểm tra** với các nhánh quan trọng.
29. **Router deep link/Apply/Back/Forward** giữ hành vi đã đặc tả.
30. **URL normalization tránh feedback navigation loop**.
31. **Workspace/session change reset data**, đồng thời cancel pending work.
32. **Root/route/component provider scope** được kiểm tra, không đăng ký Effect trùng.
33. **SSR/hydration/persistence** có nguồn dữ liệu ban đầu rõ hoặc được đánh dấu N/A có lý do.
34. **Cache key/invalidation** gắn với scope/generation/query đúng.
35. **WebSocket owned/shared** có cleanup đúng owner nếu luồng dùng socket.

### D. Release, bảo mật và rollback

36. **Feature flag chọn một owner**, không hot-swap tùy ý giữa request.
37. **Root Effects/Store registration** phù hợp với owner được chọn.
38. **Shadow compare chỉ dùng pure logic**, không nhân đôi HTTP/POST production.
39. **Parity projection có nghĩa nghiệp vụ**, không so field nội bộ ngẫu nhiên.
40. **Approved deviations được ghi** với test cho thay đổi có chủ đích.
41. **Không log/export secrets hoặc PII** trong action/state traces.
42. **Có baseline metric**, không tự suy con số latency/SLO.
43. **Canary có release gates và khả năng dừng rollout** nếu invariant bị phá.
44. **Rollback đã được diễn tập** tại safe boundary, không để hai owners cùng sống sai cách.
45. **Persistence schema rollback được xét** khi có lưu dữ liệu ngoài bộ nhớ.
46. **Old implementation chỉ được xóa** sau khi contract/telemetry/rollback đáp ứng tiêu chí nhóm.
47. **CI thực sự chạy test**, không coi ví dụ bài học là test đã thực thi.
48. **Phạm vi còn lại được ghi rõ**: chưa di trú luồng nào, ai sở hữu bước tiếp theo.

**Cách sử dụng:** không cần tích tất cả 48 mục nếu luồng không có SSR, WebSocket, Router hay persistence. Hãy ghi `N/A + lý do` cho các mục không liên quan; các bất biến **an toàn dữ liệu, quyền sở hữu và test hành vi** không được bỏ vì “màn hình này đơn giản”.

## 43. Một sơ đồ quyết định nhanh cho mỗi đề xuất thay đổi

```mermaid
flowchart TD
    A["Muốn thay implementation của một luồng"] --> B{"Biết input, output, owner?"}
    B -->|"Chưa"| C["Khoanh phạm vi và lập behavior inventory"]
    C --> B
    B -->|"Có"| D{"Có tests cho transition và async?"}
    D -->|"Chưa"| E["Viết characterization + desired contract"]
    E --> D
    D -->|"Có"| F{"Một owner mới có thể thay tại seam?"}
    F -->|"Chưa"| G["Tách pure transition, I/O adapter và SearchPort"]
    G --> F
    F -->|"Có"| H["Thay một owner, chạy contract/HTTP/lifecycle tests"]
    H --> I{"Parity + approved changes đạt?"}
    I -->|"Chưa"| J["Sửa theo trace, không mở rộng scope"]
    J --> H
    I -->|"Đạt"| K["Shadow pure compare / canary / telemetry"]
    K --> L{"Release gates đạt?"}
    L -->|"Không"| M["Dừng rollout/rollback ở safe boundary"]
    L -->|"Có"| N["Mở rộng cohort và xóa legacy sau thời gian kiểm chứng"]
```

Đọc sơ đồ theo **vòng lặp có bằng chứng**. Không ép “migrate toàn chương” thành một lần chạy; mỗi vòng chỉ hoàn tất **một luồng**.

## 44. Tổng kết và tài liệu đối chiếu

**Kiểm thử hành vi là hàng rào giúp đổi implementation mà không vô tình đổi lời hứa với người dùng.** Khi di trú kiến trúc state trong Angular:

- Bắt đầu từ **một luồng có trigger–state–effect–UI**, không bắt đầu từ việc thay thư viện.
- Viết **behavior inventory, characterization và desired contract**; không đóng băng bug cũ.
- Trích **pure transition** để test state, request correlation và bất biến, tách khỏi HTTP/DI.
- Giữ **một owner ghi state**, dù read model có thể là Observable, Signal hoặc selector NgRx.
- Với GET latest-wins, test cả **hủy inner request** và **bỏ stale outcome ở điểm commit**.
- Khi chuyển Facade sang NgRx/SignalStore, giữ **cùng contract qua một port**; test thêm provider, Effect, lifecycle, error recovery và Router.
- Không dùng **dual HTTP/POST** để shadow compare; chỉ chạy pure logic trên trace an toàn dữ liệu.
- Rollout bằng flag ở **safe boundary**, quan sát metric và giữ kế hoạch rollback có thể thực hiện.
- Khi di trú mutation, server version/idempotency/authorization **không** được thay bằng client cancellation.
- Chỉ xóa đường legacy khi **contract tests, integration tests và release evidence** đáp ứng tiêu chí đã thống nhất.

### Tài liệu chính thức để kiểm tra theo phiên bản dự án

- [Angular — Signals](https://angular.dev/guide/signals).
- [Angular — RxJS interop và toSignal](https://angular.dev/ecosystem/rxjs-interop).
- [Angular — Dependency injection và provider scope](https://angular.dev/guide/di).
- [Angular — Reactive Forms](https://angular.dev/guide/forms/reactive-forms).
- [Angular — HTTP testing](https://angular.dev/guide/http/testing).
- [Angular — Routing](https://angular.dev/guide/routing).
- [Angular — Server-side rendering](https://angular.dev/guide/ssr).
- [NgRx Store — actions/reducers/selectors](https://ngrx.io/guide/store).
- [NgRx Effects — xử lý sự kiện bất đồng bộ](https://ngrx.io/guide/effects).
- [NgRx Store Testing](https://ngrx.io/guide/store/testing).
- [NgRx SignalStore](https://ngrx.io/guide/signals/signal-store).
- [NgRx Operators — concatLatestFrom](https://ngrx.io/api/operators/concatLatestFrom).
- [RxJS — Observable và cleanup](https://rxjs.dev/guide/observable).
- [RxJS — TestScheduler / marble tests](https://rxjs.dev/guide/testing/marble-testing).
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap).
- [RxJS — concatMap](https://rxjs.dev/api/operators/concatMap).
- [RxJS — exhaustMap](https://rxjs.dev/api/operators/exhaustMap).
- [RxJS — shareReplay](https://rxjs.dev/api/operators/shareReplay).

Các link phục vụ **đối chiếu API với Angular/NgRx/RxJS version thực tế**, không cam kết snippets đã được compile hoặc integration tests đã chạy trong mọi project. Khi áp dụng vào codebase, cần kết nối đúng providers/imports/permissions, chạy build/test của dự án, rồi đánh giá trong môi trường được phép.

**Nguyên tắc cuối:** mỗi lần thay một luồng, hãy trả lời bốn câu hỏi: **“Hành vi nào phải giữ? Ai là owner? Test nào chứng minh cả state lẫn thời điểm? Nếu sai thì quay lại đường nào?”**. Nếu bốn câu trả lời ấy rõ ràng và có bằng chứng, migration có thể tiến dần qua Signals, RxJS, NgRx và các kiến trúc mới mà không biến một đợt refactor thành một đợt mất kiểm soát hành vi.
