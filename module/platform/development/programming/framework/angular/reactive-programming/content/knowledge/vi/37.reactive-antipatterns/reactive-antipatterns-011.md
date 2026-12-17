# Lưu mọi trạng thái nhỏ vào global store gây phụ thuộc rộng

Trong một ứng dụng Angular, màn hình danh sách khóa học sử dụng NgRx Store để chia sẻ thông tin khóa học giữa các route. Nhóm phát triển thấy Store hoạt động tốt nên đưa thêm *mọi* trạng thái giao diện vào đó: ô tìm kiếm đang gõ, menu nào đang mở, dòng nào đang hover, dialog chỉnh sửa đang mở, bản nháp chưa lưu, vị trí scroll và cả phím nào đang được focus. Chỉ để bật một menu, component phải dispatch action, reducer phải cập nhật state và những nơi đang đọc state phải quyết định có phản ứng hay không. Lúc chuyển route, người dùng lại thấy dialog hoặc bản nháp cũ xuất hiện ở màn hình không mong đợi.

Đây là anti-pattern **“Lưu mọi trạng thái nhỏ vào global store gây phụ thuộc rộng”** thuộc chương **Mẫu và lỗi thường gặp** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý đăng ký, hủy request cũ và kiểm thử các chuyển đổi trạng thái. Bài học giải thích ranh giới ownership và vòng đời, chứng minh hậu quả bằng ví dụ code/test, rồi thiết kế lại với **global Store cho dữ liệu thực sự chia sẻ**, **route state cho điều cần bookmark**, **component/feature-scoped Signals hoặc SignalStore cho UI state**, và **Reactive Forms cho form drafts**.

**Kết luận cần nhớ từ đầu:** *global store không sai; đặt một trạng thái vào global store mà không có lý do về phạm vi chia sẻ, vòng đời hay khả năng đồng bộ mới là vấn đề.* Một trạng thái nhỏ có thể rất quan trọng và nên ở global scope nếu thực sự phải sống xuyên route hoặc được nhiều phần độc lập dùng. Ngược lại, một object lớn nhưng chỉ thuộc về một dialog vẫn có thể nên được sở hữu ở component scope.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **canonical/shared state**, **feature state**, **route state**, **component UI state**, **form draft**, **derived state** và **event stream**.
2. Nhận ra dấu hiệu một global Store đang ôm quá nhiều microstate: action/reducer boilerplate, phụ thuộc rộng, state tồn tại lâu hơn UI owner, nhiều writers và test khó cô lập.
3. Giải thích vì sao update global không mặc nhiên render tất cả component, nhưng selector/input design sai có thể kéo theo tính toán và updates không cần thiết.
4. Lập tiêu chí đặt state dựa trên owner, số lượng consumers, lifetime, replay/persistence, URL, consistency, source of truth và quyền truy cập.
5. Đưa trạng thái như hover, focus, menu, dialog draft và local filter về đúng nơi mà không làm mất state shared thật sự.
6. Dùng Angular `signal`, `computed`, `linkedSignal`, `Reactive Forms`, NgRx `SignalStore` và RxJS với vòng đời phù hợp.
7. Phân định action **business intent** với DOM/UI implementation detail, tránh biến mọi keypress thành global action khi không có nhu cầu.
8. Giữ HTTP side effects/NgRx Effects ở tầng thích hợp, không chuyển mọi request thành một side effect local chỉ vì đang refactor UI state.
9. Thiết kế selectors hẹp, immutable structural sharing và tests để chứng minh local changes không gây cập nhật domain data hay selector recomputation.
10. Lập kế hoạch migration từng bước, kiểm thử route re-entry, two instances, destroy/cancel, A→B→A stale result và các quyết định ngoại lệ.

## 1. Trước hết, có những loại state nào?

Một ứng dụng thường có nhiều **phạm vi sự thật và vòng đời**:

| Loại trạng thái | Ví dụ | Owner thường phù hợp |
| --- | --- | --- |
| Domain/canonical được chia sẻ | Course entities, enrollment status, user permissions | NgRx Global Store, feature-level cache hoặc một service canonical rõ |
| Feature-scoped workflow | Wizard nhiều bước trong một feature, upload session | Route/feature provider, scoped SignalStore hoặc service |
| Route/shareable state | Search query cần deep link, tab được bookmark, page number | URL query params/route state, có adapter vào UI |
| Component UI ephemeral | Menu đang mở, hovered row, focus, local expand/collapse | Component Signals/fields; DOM/CSS khi phù hợp |
| Form draft chưa commit | Tiêu đề đang gõ, touched/dirty, validation errors | Typed Reactive Form trong dialog/form owner |
| Derived state | visibleCourses, selectedCourse, isValid | `computed`/NgRx selector; tránh writable duplicate |
| Event intent | “Tải lại”, “Submit”, “Retry” | RxJS event stream/NgRx Action theo phạm vi tác động |
| Remote request status | Đang tải catalogue, lỗi tải Course | Owner của request và dữ liệu (global nếu dữ liệu dùng chung; local nếu request của một view) |

**Không có một quy tắc đơn giản “có nhiều component thì global”.** Hai child components bên trong cùng một page có thể dùng chung một **page-provided facade**, không cần đưa state vào application-wide Store. Điều quan trọng hơn là: **ai có quyền ghi, state phải sống bao lâu, ai thực sự cần đọc và có thể có hai instances đồng thời không**.

### Câu hỏi ra quyết định

1. State tồn tại vì **nghiệp vụ** hay chỉ vì cấu trúc UI hiện tại?
2. Nếu component bị destroy, state có nên mất không?
3. Nếu mở **hai instances** của cùng component, chúng phải chia sẻ hay độc lập?
4. Có cần bookmark/back-forward/reload theo URL không?
5. Có cần nhiều feature/route độc lập cùng đọc **một canonical value** không?
6. Có cần undo, audit, persistence hoặc replay thực sự không?
7. State có derived được từ nguồn khác không? Nếu có, tại sao phải lưu lần nữa?
8. Việc cập nhật một field có yêu cầu transaction/invariant với những field khác không?

Hỏi xong mới chọn Store, SignalStore, Signal, FormControl, URL hoặc Observable. **Công cụ là hệ quả của ownership**, không phải lý do để gom mọi state.

## 2. Sơ đồ ownership và lifetime

~~~mermaid
flowchart TD
    APP["Application lifetime"]
    ROUTE["Route / feature lifetime"]
    PAGE["Page component lifetime"]
    FORM["Dialog / form lifetime"]
    URL["URL: bookmark/back-forward"]
    DOMAIN["Canonical Course entities"]
    FEATURE["Feature workflow / scoped facade"]
    UI["Menu, hover, local selection"]
    DRAFT["Dirty/touched/draft values"]
    APP --> DOMAIN
    ROUTE --> FEATURE
    PAGE --> UI
    FORM --> DRAFT
    URL -. "sync qua adapter có policy" .-> FEATURE
    DOMAIN -. "read / select" .-> FEATURE
~~~

Phạm vi ở đây là **logical ownership**, không đồng nghĩa Angular phải tạo một injector riêng cho từng ô trạng thái. Local Signal có thể được khai báo trực tiếp trên component; SignalStore có thể được cung cấp trong `providers` của page hoặc route; Global NgRx Store giữ domain state cần dùng lâu dài.

### Dấu hiệu lifetime bị sai

- Rời màn hình mà `openDialogId` trong global state vẫn khác null; quay lại dialog tự mở dù người dùng không yêu cầu.
- Hai tab/page instances cùng dùng một `globalDraftTitle`, gõ ở nơi A làm B đổi theo.
- Feature đổi URL nhưng `selectedRow` global vẫn giữ ID của danh sách route trước.
- Tooltip/hover event dispatch hàng trăm actions, DevTools khó nhìn thấy business events quan trọng.
- Form chưa Save nhưng text đã ghi vào canonical Course entity; nơi khác tưởng đó là dữ liệu đã xác nhận.

Những lỗi này không được sửa đúng bằng cách thêm `distinctUntilChanged` vào mọi selector. **Sai phạm vi state phải được sửa ở owner/lifecycle**, còn comparator chỉ giúp kiểm soát emission theo một hợp đồng đã đúng.

## 3. Phản ví dụ: một global state chứa mọi thứ

~~~typescript
// PHẢN VÍ DỤ: không nên dùng nguyên mô hình này.
interface OverloadedCatalogueState {
  readonly courses: readonly Course[];
  readonly loading: boolean;
  readonly error: string | null;

  // Microstate của một page instance:
  readonly queryDraft: string;
  readonly hoveredCourseId: string | null;
  readonly focusedRowId: string | null;
  readonly openMenuCourseId: string | null;
  readonly expandedCourseIds: readonly string[];
  readonly scrollOffsetPx: number;

  // Microstate của dialog instance:
  readonly isEditDialogOpen: boolean;
  readonly draftTitle: string;
  readonly isTitleTouched: boolean;
  readonly validationMessage: string | null;
}
~~~

Hệ quả: reducer/domain facade phải biết chi tiết hiển thị như `scrollOffsetPx`, menu, focus, dirty/touched; feature khác có thể vô tình phụ thuộc cùng interface và các actions UI nội bộ.

~~~typescript
// PHẢN VÍ DỤ: quá nhiều actions “đi xuyên ứng dụng”:
export const BadCatalogueActions = createActionGroup({
  source: 'Catalogue Global',
  events: {
    'Hover Changed': props<{ id: string | null }>(),
    'Focus Changed': props<{ id: string | null }>(),
    'Menu Toggled': props<{ id: string }>(),
    'Scroll Changed': props<{ offsetPx: number }>(),
    'Draft Key Pressed': props<{ value: string }>(),
    'Title Touched': emptyProps(),
    'Dialog Opened': props<{ id: string }>(),
    'Dialog Closed': emptyProps()
  }
});
~~~

Snippet giả định đã import `createActionGroup`, `props` và `emptyProps` từ `@ngrx/store`. Đây là **anti-pattern về scope**, không phải vấn đề cú pháp action creator. NgRx Actions có thể mô tả UI interactions một cách hợp lý nếu tương tác có hậu quả liên feature; sai lầm là **globalize mọi chi tiết dù chỉ một component sở hữu**.

### Lượng coupling tăng thế nào?

~~~text
UI event: pointer hover row B
    ↓ dispatch global Hover Changed
Global reducer + state tree
    ↓
Feature selector / global effect/DevTools
    ↓
Consumer có thể phụ thuộc object toàn feature
    ↓
Component khác phải biết “hover ở catalogue” là gì
~~~

Không phải mọi consumer sẽ bị chạy lại: NgRx `select` thường suppress output không đổi theo equality, memoized selectors có thể giữ derived references, còn `OnPush` giúp giới hạn checks. Nhưng **mô hình dữ liệu và action namespace đã mở đường phụ thuộc** giữa các thành phần không cần chia sẻ hover; nếu selectors quá rộng, phép lọc/sort hoặc view-model projector có thể chạy lại.

## 4. Vì sao “mọi state vào Store” thường xuất phát từ ý tốt?

Có những lợi ích thật của global Store: data flow rõ, một canonical source, DevTools, actions, pure reducers, selectors, testability và phối hợp nhiều feature. Anti-pattern hình thành khi nhóm **đánh đồng**:

- “Tôi muốn dễ debug” với “mọi mousemove đều cần event lịch sử global”.
- “Tôi không muốn props drilling” với “mọi child state phải dùng singleton Store”.
- “Tôi muốn state survive khi điều hướng” với “mọi state phải survive cả khi đóng dialog”.
- “Tôi muốn có một nguồn sự thật” với “mọi dạng sự thật, kể cả draft và server-confirmed, phải là một field trong cùng object”.
- “Tôi dùng NgRx cho dự án” với “Angular Signals, Reactive Forms hay URL đều không nên dùng”.

**Phương án tốt hơn không phải bỏ NgRx**, mà đặt nó ở nơi có **giá trị về scope và consistency**. Một ứng dụng có thể dùng global NgRx cho catalogue entities, component Signals cho selection UI, Reactive Forms cho draft, RxJS cho search HTTP và route query params cho deep links — tất cả vẫn là một kiến trúc reactive nhất quán.

## 5. Global Store không tự gây mọi rerender: nguồn gốc phụ thuộc rộng

Giả sử NgRx state:

~~~typescript
interface GlobalState {
  readonly catalogue: OverloadedCatalogueState;
}
~~~

Một selector lọc Course được viết từ **toàn bộ object**:

~~~typescript
// PHẢN VÍ DỤ:
const selectVisibleCoursesBroad = createSelector(
  selectCatalogue,
  state => state.courses.filter(course =>
    course.title.toLowerCase().includes(
      state.queryDraft.toLowerCase()
    )
  )
);
~~~

Khi `hoveredCourseId` đổi và reducer tạo `{...state, hoveredCourseId:id}`, **feature state reference** đổi. Projector của selector quá rộng có thể chạy lại và tạo **array reference mới** dù `courses/queryDraft` không đổi. Những nơi bind list có thể thấy derived output mới và làm thêm việc.

### Input selectors hẹp giúp gì?

~~~typescript
const selectCourses = createSelector(
  selectCatalogue,
  state => state.courses
);
const selectQueryDraft = createSelector(
  selectCatalogue,
  state => state.queryDraft
);

const selectVisibleCoursesNarrow = createSelector(
  selectCourses,
  selectQueryDraft,
  (courses, query) =>
    courses.filter(course =>
      course.title.toLowerCase().includes(query.toLowerCase())
    )
);
~~~

Với input references không đổi, projector có thể dùng cache. **Nhưng** selector hẹp chỉ chữa chi phí tính toán, không giải quyết câu hỏi **tại sao hover của một page instance lại nằm trong global state**. Khi hover không cần chia sẻ, chuyển nó về local owner sẽ giảm cả coupling lẫn số global actions.

### Đừng “tối ưu” bằng comparator nuốt dữ liệu

Một comparator cho Course array chỉ so IDs có thể giữ reference và ngăn rerender, nhưng sẽ nuốt update khi title, price hoặc revision thay đổi. Trạng thái domain cần được cập nhật đúng trước khi tối ưu derived view.

## 6. Phân biệt ba chi phí: event, computation và render

| Số đo | Đo điều gì? | Không cho biết |
| --- | --- | --- |
| Global action count | Bao nhiêu actions được dispatch | Mỗi action có làm UI check? |
| Reducer state reference | Có state object mới hay không | Có render DOM mới? |
| Selector projector count | Có lọc/sort/derive lại không | Có paint? |
| Signal computed count | Có tính lại khi đọc không | Có phải mỗi `set` đều được đọc? |
| Component check count | Angular có kiểm tra view không | DOM node đã bị thay? |
| DOM element identity | Node được giữ/tạo lại | Vì sao source event xuất hiện? |
| Network requests | HTTP attempts ở client | Backend có commit hay không? |

Không dùng một counter `ngDoCheck` rồi khẳng định global Store “render lại toàn app”; phải truy đúng chuỗi nguyên nhân từ event tới selector, Signal và DOM.

## 7. Tiêu chí chọn nơi lưu state

| Câu hỏi | Global NgRx Store | Route/Feature scope | Component/Form |
| --- | --- | --- | --- |
| Nhiều route độc lập phải dùng chung | Thường phù hợp | Chỉ khi share đúng scope | Thường không |
| Hai instances phải độc lập | Cần key theo instance hoặc không phù hợp | Scoped instances phù hợp | Rất phù hợp |
| Sống qua reload | Cần persistence riêng | Cần persistence riêng | Không mặc định |
| Bookmark/back-forward | Cần sync URL, không tự có | URL thường phù hợp | Không mặc định |
| Server-confirmed entities | Rất phù hợp nếu dùng chung | Phù hợp nếu feature-limited | Có thể phù hợp cho view độc lập |
| Unsaved/dirty/touched form | Chỉ khi có workflow/persistence rõ | Một số multi-step wizard | Thường phù hợp nhất |
| Hover/focus/tooltip | Hiếm khi | Hiếm khi | Thường phù hợp |
| Derived list/count | Selector trong Store phù hợp | Scoped selector/computed | `computed` |
| Event-only refresh/retry | Global action nếu shared effect | Scoped Subject/rxMethod nếu local | Event handler/observable |

**Đừng chọn bằng kích thước object.** Một cờ `isAuthenticated` có thể toàn cục; một form dài 200 controls lại thuộc về đúng một editor instance.

## 8. Kiến trúc thay thế: global dữ liệu, local giao diện

Ví dụ xuyên suốt: trang Catalogue đọc Course từ nhiều route; mỗi trang có query, menu mở và selection riêng. Khi người dùng lưu Course, server xác nhận và các route phải thấy Course mới.

~~~mermaid
flowchart LR
    HTTP["HTTP Course API"]
    GLOBAL["NgRx Course entities / request outcome"]
    PAGE1["Catalogue page A: local Signals"]
    PAGE2["Catalogue page B: local Signals"]
    DIALOG["Editor: Reactive Form draft"]
    URL["Router query params (nếu shareable)"]
    HTTP --> GLOBAL
    GLOBAL --> PAGE1
    GLOBAL --> PAGE2
    PAGE1 --> DIALOG
    DIALOG -->|"Save intent"| HTTP
    URL -. "query URL policy" .-> PAGE1
~~~

**Ranh giới đề xuất:**

- **Global:** Course DTOs đã được xác thực, trạng thái load canonical dùng chung, quyền truy cập liên feature nếu có.
- **Page local:** query tạm, item đang chọn trong page, danh sách rows mở rộng, popup, scroll viewport.
- **Editor local:** FormControl draft, touched/dirty, validation hints, state nút đang submit nếu chỉ dialog sở hữu.
- **Router:** query/filter/page khi product yêu cầu deep link và back-forward.
- **Derived:** visibleCourses/count/selectedCourse, tính từ domain data + UI state.
- **Effects/HTTP:** ở global khi request thay đổi canonical entities dùng chung, hoặc feature-local khi request chỉ phục vụ một page.

Không dùng đồng thời cả Signal local, global Store, FormControl và URL làm **bốn writable sources** cho cùng một field. Chọn nguồn canonical, những nơi còn lại là **projection hoặc intent adapter**.

## 9. Domain model và action có ý nghĩa liên feature

~~~typescript
// course.model.ts
export interface Course {
  readonly id: string;
  readonly title: string;
  readonly category: string;
  readonly revision: number;
}

export type LoadStatus = 'idle' | 'loading' | 'ready' | 'error';

export interface CourseGlobalState {
  readonly courses: readonly Course[];
  readonly status: LoadStatus;
  readonly activeRequestId: string | null;
  readonly error: string | null;
}

export const initialCourseGlobalState: CourseGlobalState = {
  courses: [],
  status: 'idle',
  activeRequestId: null,
  error: null
};
~~~

Global state cố ý **không chứa** `hoveredRowId`, `menuId`, `draftTitle` hay `query` của từng page. Nó có trạng thái load vì trong ví dụ **catalogue data được dùng chung**; nếu chỉ một widget tải dữ liệu không ảnh hưởng nơi khác, status đó có thể nằm trong widget facade.

### Actions: phân biệt page request và API outcome

~~~typescript
// course.actions.ts
import { createActionGroup, props } from '@ngrx/store';
import { Course } from './course.model';

export const CoursePageActions = createActionGroup({
  source: 'Course Catalogue Page',
  events: {
    'Load Requested': props<{ requestId: string }>()
  }
});

export const CourseApiActions = createActionGroup({
  source: 'Course API',
  events: {
    'Load Succeeded': props<{
      requestId: string;
      courses: readonly Course[];
    }>(),
    'Load Failed': props<{
      requestId: string;
      message: string;
    }>()
  }
});
~~~

NgRx vẫn dùng cho những transitions cần chia sẻ: load canonical list, lỗi chung, cập nhật server-confirmed entity. **Không dispatch** global action mỗi lần pointer hover row hoặc input form trở thành touched, vì các events ấy không thay đổi canonical Course state.

## 10. Reducer bảo vệ kết quả stale và giữ structural sharing

~~~typescript
// course.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  CourseGlobalState, initialCourseGlobalState
} from './course.model';
import {
  CoursePageActions, CourseApiActions
} from './course.actions';

export const courseReducer = createReducer(
  initialCourseGlobalState,

  on(CoursePageActions.loadRequested,
    (state, { requestId }): CourseGlobalState => ({
      ...state,
      status: 'loading',
      activeRequestId: requestId,
      error: null
    })
  ),

  on(CourseApiActions.loadSucceeded,
    (state, { requestId, courses }): CourseGlobalState => {
      if (state.activeRequestId !== requestId ||
          state.status !== 'loading') {
        return state; // Một request cũ không được ghi.
      }
      return {
        ...state,
        courses,
        status: 'ready',
        activeRequestId: null,
        error: null
      };
    }
  ),

  on(CourseApiActions.loadFailed,
    (state, { requestId, message }): CourseGlobalState => {
      if (state.activeRequestId !== requestId ||
          state.status !== 'loading') {
        return state;
      }
      return {
        ...state,
        status: 'error',
        activeRequestId: null,
        error: message.trim() || 'Không tải được khóa học.'
      };
    }
  )
);
~~~

**Vì sao cần `requestId` khi dùng `switchMap`?** `switchMap` có thể hủy HTTP Observable cũ **trong một Effect instance**, nhưng một callback từ SDK ngoài pipeline, source không hỗ trợ hủy hoặc một writer khác vẫn có thể phát response muộn. Reducer guard ở điểm commit bảo vệ canonical state. Bài không yêu cầu mọi GET đều đi qua global: chỉ những GET của **dữ liệu chia sẻ** theo chính sách này.

### Invariant cần kiểm tra

- `status='loading'` khi và chỉ khi `activeRequestId` khác null.
- Khi `status='error'`, `error` khác null, không rỗng; status khác error không giữ message cũ.
- Result có `requestId` không khớp bị bỏ, giữ **cùng state reference**.
- Một response list hợp lệ có Course IDs unique; validation ở HTTP adapter/server contract trước action success.

~~~typescript
export function assertCourseGlobalInvariant(
  state: CourseGlobalState
): void {
  if ((state.status === 'loading') !==
      (state.activeRequestId !== null)) {
    throw new Error('loading/request ID không nhất quán');
  }
  if ((state.status === 'error') !== (state.error !== null)) {
    throw new Error('status/error không nhất quán');
  }
  const ids = state.courses.map(item => item.id);
  if (new Set(ids).size !== ids.length) {
    throw new Error('Course IDs trùng');
  }
}
~~~

## 11. API adapter và Effect: global side effect thực sự có lý do

~~~typescript
// course.api.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { map, Observable } from 'rxjs';
import { Course } from './course.model';

function decodeCourses(value: unknown): readonly Course[] {
  if (!Array.isArray(value)) {
    throw new Error('API không trả Course[]');
  }
  const courses: Course[] = [];
  for (const raw of value as unknown[]) {
    if (!raw || typeof raw !== 'object') {
      throw new Error('Course không hợp lệ');
    }
    const item = raw as Record<string, unknown>;
    if (typeof item['id'] !== 'string' ||
        !item['id'].trim() ||
        typeof item['title'] !== 'string' ||
        !item['title'].trim() ||
        typeof item['category'] !== 'string' ||
        typeof item['revision'] !== 'number' ||
        !Number.isFinite(item['revision'])) {
      throw new Error('Course fields không hợp lệ');
    }
    courses.push({
      id: item['id'],
      title: item['title'],
      category: item['category'],
      revision: item['revision']
    });
  }
  const ids = courses.map(course => course.id);
  if (new Set(ids).size !== ids.length) {
    throw new Error('Course ID trùng');
  }
  return courses;
}

@Injectable({ providedIn: 'root' })
export class CourseApi {
  private readonly http = inject(HttpClient);

  list(): Observable<readonly Course[]> {
    return this.http.get<unknown>('/api/courses').pipe(
      map(decodeCourses)
    );
  }
}
~~~

HTTP generic kiểu `http.get<Course[]>` không validate payload runtime. Decoder là nơi dữ liệu bên ngoài trở thành canonical state; **không nên “tối ưu” bằng cách bỏ validation** để giảm CPU khi chưa biết bottleneck.

~~~typescript
// course.effects.ts
import { inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, map, of, switchMap } from 'rxjs';
import {
  CoursePageActions, CourseApiActions
} from './course.actions';
import { CourseApi } from './course.api';

export const loadCoursesEffect = createEffect(
  (
    actions$ = inject(Actions),
    api = inject(CourseApi)
  ) =>
    actions$.pipe(
      ofType(CoursePageActions.loadRequested),
      switchMap(({ requestId }) =>
        api.list().pipe(
          map(courses =>
            CourseApiActions.loadSucceeded({
              requestId, courses
            })
          ),
          catchError(() => of(
            CourseApiActions.loadFailed({
              requestId,
              message: 'Không tải được khóa học.'
            })
          ))
        )
      )
    ),
  { functional: true }
);
~~~

**Chú ý:** `catchError` ở **trong** inner `switchMap`, nên một GET error không làm stream `Actions` chết. Reducer chỉ commit result đang active. Trên dự án thật, effect/store registration dùng API phù hợp như `provideStore`/`provideState`/`provideEffects` ở cấp đúng; không register Effect nhiều lần vô ý.

### Không trộn global loading với local query debounce

Một người dùng đang gõ query local và đổi 6 lần trong 300 ms không nhất thiết phải dispatch 6 global actions. Nếu query chỉ lọc **Course list đã tải trong bộ nhớ**, Angular `computed` local là đủ. Nếu query cần server search và kết quả dùng chung cho cả feature, cần xác định cache key/query ownership trước khi đặt `debounceTime` và Effects.

## 12. Selectors chỉ đọc canonical dữ liệu

~~~typescript
// course.selectors.ts
import {
  createFeatureSelector, createSelector
} from '@ngrx/store';
import { CourseGlobalState } from './course.model';

export const selectCourseFeature =
  createFeatureSelector<CourseGlobalState>('courses');

export const selectAllCourses = createSelector(
  selectCourseFeature,
  state => state.courses
);

export const selectCourseLoadStatus = createSelector(
  selectCourseFeature,
  state => state.status
);

export const selectCourseError = createSelector(
  selectCourseFeature,
  state => state.error
);
~~~

Global `selectAllCourses` không có dependency vào `hoveredId`, `expandedRows` hay `dialogDraft`. Khi global loading đổi mà courses reference giữ nguyên, selector có thể trả **same array reference**. Tại page, một `computed` local kết hợp array đó với query local để ra visible list.

### “Canonical” không đồng nghĩa app root mãi mãi

Nếu Course data chỉ được sử dụng trong một lazy feature, NgRx feature state có thể được cung cấp ở **route scope** phù hợp; nếu nhiều route độc lập dùng chung, root/global provider có thể hợp lý. Khi quyết định tháo feature/route, xem lifecycle cụ thể của Store registration và cache policy. “Global Store” ở đây chủ yếu có nghĩa **owner shared rộng hơn UI instance**, không bắt buộc mọi reducer phải nằm trong một root file.

## 13. Page component: UI Signals và derived list ở local scope

Một page có thể đọc canonical Course list từ Store nhưng giữ query, selection, menu và expanded rows tại **chính component instance**:

~~~typescript
// request-id.factory.ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class RequestIdFactory {
  private sequence = 0;

  next(): string {
    return 'catalogue-' + String(++this.sequence);
  }
}
~~~

Factory singleton ở ví dụ này tạo ID khác nhau trong một app runtime để tránh hai page instances tình cờ cùng dùng `r1`; nếu correlation phải bền qua reload, nhiều tabs hoặc qua backend, dùng một chính sách định danh mạnh hơn theo yêu cầu hệ thống.

~~~typescript
// course-catalogue-page.component.ts
import {
  ChangeDetectionStrategy,
  Component, computed, inject, linkedSignal, signal
} from '@angular/core';
import { Store } from '@ngrx/store';
import {
  selectAllCourses, selectCourseLoadStatus
} from './course.selectors';
import { CoursePageActions } from './course.actions';
import { RequestIdFactory } from './request-id.factory';

@Component({
  selector: 'app-course-catalogue-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section>
      <label>
        Tìm khóa học
        <input
          [value]="query()"
          (input)="onQueryInput($event)"
          data-testid="query"
        />
      </label>

      @if (status() === 'loading') {
        <p role="status">Đang tải dữ liệu dùng chung...</p>
      }

      <button type="button" (click)="reload()">
        Tải lại
      </button>

      <p data-testid="visible-count">
        {{ visibleCourses().length }} khóa phù hợp
      </p>

      <ul>
        @for (course of visibleCourses(); track course.id) {
          <li [attr.data-course-id]="course.id">
            <button type="button" (click)="select(course.id)">
              Chọn {{ course.title }}
            </button>
            <button
              type="button"
              (click)="toggleMenu(course.id)"
            >
              Menu
            </button>
            @if (menuId() === course.id) {
              <div role="menu">Tùy chọn của {{ course.title }}</div>
            }
          </li>
        }
      </ul>

      <p data-testid="selected">
        {{ selectedCourse()?.title ?? '(chưa chọn)' }}
      </p>
    </section>
  `
})
export class CourseCataloguePageComponent {
  private readonly store = inject(Store);
  private readonly ids = inject(RequestIdFactory);

  // Canonical Course state dùng chung:
  readonly courses = this.store.selectSignal(selectAllCourses);
  readonly status = this.store.selectSignal(selectCourseLoadStatus);

  // State riêng của page instance:
  readonly query = signal('');
  readonly menuId = signal<string | null>(null);
  readonly expandedIds = signal<ReadonlySet<string>>(new Set());

  readonly selectedId = linkedSignal({
    source: this.courses,
    computation: (courses, previous): string | null => {
      const oldId = previous?.value ?? null;
      return oldId !== null &&
        courses.some(course => course.id === oldId)
        ? oldId
        : null;
    }
  });

  readonly visibleCourses = computed(() => {
    const query = this.query().trim().toLocaleLowerCase('vi');
    const source = this.courses();
    if (query === '') return source;
    return source.filter(course =>
      course.title.toLocaleLowerCase('vi').includes(query)
    );
  });

  readonly selectedCourse = computed(() => {
    const id = this.selectedId();
    return this.courses().find(course => course.id === id) ?? null;
  });

  onQueryInput(event: Event): void {
    const input = event.target as HTMLInputElement;
    this.query.set(input.value);
  }

  select(id: string): void {
    if (this.courses().some(course => course.id === id)) {
      this.selectedId.set(id);
    }
  }

  toggleMenu(id: string): void {
    this.menuId.update(old => old === id ? null : id);
  }

  toggleExpanded(id: string): void {
    this.expandedIds.update(old => {
      const next = new Set(old);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  reload(): void {
    this.store.dispatch(CoursePageActions.loadRequested({
      requestId: this.ids.next()
    }));
  }
}
~~~

**Giải thích thiết kế:**

- `query` không dispatch global action khi mỗi ký tự thay đổi. Page dùng `computed` lọc Course đã có.
- `linkedSignal` giữ selection theo local owner nhưng reset khi danh sách canonical không còn ID được chọn. Policy khác có thể chọn item đầu hoặc vẫn giữ ghost selection có cảnh báo; phải định nghĩa rõ.
- `menuId` và `expandedIds` thuộc đúng page instance. Một menu ở page A không thể tự mở menu page B.
- `reload` **vẫn dispatch global action** vì đó là lệnh tải lại canonical data dùng chung. Không dùng `distinctUntilChanged` trên request ID/query để bỏ manual refresh.
- `OnPush` và `@for track course.id` giúp view phản ánh Signals có ý nghĩa và giữ DOM identity; chúng không thay thế thiết kế state owner.

### Khi nào nên dùng CSS thay hover Signal?

Nếu yêu cầu chỉ là đổi màu row khi chuột trỏ qua, `:hover` trong CSS thường đủ:

~~~css
li:hover {
  background-color: #eef4ff;
}
~~~

Không cần bất kỳ state object nào, kể cả local Signal. Chỉ tạo `hoveredId` local khi hành vi thực sự cần logic (ví dụ một panel bên ngoài row phải biết item đang hover), và đảm bảo trạng thái đó không vô tình làm cả danh sách tính lại.

## 14. Test hai instances: local UI độc lập, Course data dùng chung

Trong test, đăng ký NgRx Store với một feature reducer **mà không cần Effects**, sau đó dispatch synthetic API outcome:

~~~typescript
// course-catalogue-page.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideStore, Store } from '@ngrx/store';
import {
  CourseCataloguePageComponent
} from './course-catalogue-page.component';
import { courseReducer } from './course.reducer';
import {
  CoursePageActions, CourseApiActions
} from './course.actions';
import { Course } from './course.model';

const TEST_COURSES: readonly Course[] = [
  {
    id: 'a',
    title: 'Angular Signals',
    category: 'frontend',
    revision: 1
  },
  {
    id: 'b',
    title: 'RxJS Streams',
    category: 'frontend',
    revision: 1
  }
];

function seedCatalogue(store: Store): void {
  store.dispatch(CoursePageActions.loadRequested({
    requestId: 'test-seed'
  }));
  store.dispatch(CourseApiActions.loadSucceeded({
    requestId: 'test-seed',
    courses: TEST_COURSES
  }));
}

describe('Hai Catalogue page instances', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [CourseCataloguePageComponent],
      providers: [
        provideStore({ courses: courseReducer })
      ]
    });
  });

  it('query và menu local không lan sang page khác', () => {
    const store = TestBed.inject(Store);
    seedCatalogue(store);

    const pageA = TestBed.createComponent(
      CourseCataloguePageComponent
    );
    const pageB = TestBed.createComponent(
      CourseCataloguePageComponent
    );
    pageA.detectChanges();
    pageB.detectChanges();

    const a = pageA.componentInstance;
    const b = pageB.componentInstance;

    expect(a.courses()).toBe(b.courses());
    expect(a.visibleCourses().length).toBe(2);
    expect(b.visibleCourses().length).toBe(2);

    a.query.set('angular');
    a.toggleMenu('a');
    a.select('a');

    expect(a.visibleCourses().map(c => c.id)).toEqual(['a']);
    expect(a.menuId()).toBe('a');
    expect(a.selectedId()).toBe('a');

    expect(b.query()).toBe('');
    expect(b.visibleCourses().length).toBe(2);
    expect(b.menuId()).toBeNull();
    expect(b.selectedId()).toBeNull();

    pageA.destroy();
    pageB.destroy();
  });

  it('local menu toggle không dispatch domain action', () => {
    const store = TestBed.inject(Store);
    seedCatalogue(store);
    const page = TestBed.createComponent(
      CourseCataloguePageComponent
    );
    page.detectChanges();

    const dispatchSpy = spyOn(store, 'dispatch').and.callThrough();
    page.componentInstance.toggleMenu('a');
    page.componentInstance.query.set('rxjs');
    page.componentInstance.toggleExpanded('a');

    expect(dispatchSpy).not.toHaveBeenCalled();
    expect(page.componentInstance.menuId()).toBe('a');
    expect(page.componentInstance.expandedIds().has('a')).toBeTrue();
    expect(page.componentInstance.visibleCourses()
      .map(course => course.id)).toEqual(['b']);

    page.destroy();
  });
});
~~~

Các test cố ý tạo **hai page instances thật** để kiểm tra ownership. Nếu state local bị thay bằng `providedIn:'root'` singleton cho menu hoặc một global store field chung, test độc lập có thể fail. Ngược lại, `courses` là canonical data thì việc hai trang dùng cùng reference là chủ đích và hợp lý.

### Test render sau local update

~~~typescript
it('page A đổi query không thay DOM của page B', () => {
  const store = TestBed.inject(Store);
  seedCatalogue(store);
  const a = TestBed.createComponent(CourseCataloguePageComponent);
  const b = TestBed.createComponent(CourseCataloguePageComponent);
  a.detectChanges();
  b.detectChanges();

  const input = (a.nativeElement as HTMLElement)
    .querySelector<HTMLInputElement>('[data-testid="query"]')!;
  input.value = 'angular';
  input.dispatchEvent(new Event('input'));
  a.detectChanges();
  b.detectChanges();

  expect((
    a.nativeElement as HTMLElement
  ).querySelectorAll('li').length).toBe(1);
  expect((
    b.nativeElement as HTMLElement
  ).querySelectorAll('li').length).toBe(2);

  a.destroy();
  b.destroy();
});
~~~

Đoạn test này chạy trong `describe` có `beforeEach` ở trên và minh họa state/DOM isolation. Nó **không chứng minh** browser không check component B trong mọi tình huống; điều nó chứng minh là thay input A không làm **kết quả hiển thị B** thay đổi.

## 15. Khi local UI state lớn hơn vài Signals: feature-scoped SignalStore

Nếu một page có nhiều component con cần cùng thao tác menu/selection/query, có thể cung cấp một NgRx **SignalStore tại page hoặc route scope**, không phải application root:

~~~typescript
// course-ui.store.ts
import { computed } from '@angular/core';
import {
  patchState, signalStore, withComputed,
  withMethods, withState
} from '@ngrx/signals';

interface CourseUiState {
  readonly query: string;
  readonly selectedId: string | null;
  readonly menuId: string | null;
  readonly expandedIds: ReadonlySet<string>;
}

const initialUiState: CourseUiState = {
  query: '',
  selectedId: null,
  menuId: null,
  expandedIds: new Set()
};

export const CourseUiStore = signalStore(
  withState<CourseUiState>(initialUiState),
  withComputed(({ query }) => ({
    normalizedQuery: computed(
      () => query().trim().toLocaleLowerCase('vi')
    )
  })),
  withMethods(store => ({
    setQuery(query: string): void {
      if (store.query() === query) return;
      patchState(store, { query });
    },
    select(id: string | null): void {
      if (store.selectedId() === id) return;
      patchState(store, { selectedId: id });
    },
    toggleMenu(id: string): void {
      const menuId = store.menuId() === id ? null : id;
      patchState(store, { menuId });
    },
    toggleExpanded(id: string): void {
      const next = new Set(store.expandedIds());
      if (next.has(id)) next.delete(id);
      else next.add(id);
      patchState(store, { expandedIds: next });
    },
    resetUi(): void {
      patchState(store, {
        query: '',
        selectedId: null,
        menuId: null,
        expandedIds: new Set<string>()
      });
    }
  }))
);
~~~

**Chú ý invariant:** `CourseUiStore.select` chỉ giữ một ID dạng string; nếu muốn bảo đảm ID luôn thuộc canonical Course list, owner/page facade phải kiểm tra khi gọi `select` và xử lý khi data thay đổi. Hoặc thiết kế thêm nguồn Course vào scoped store và pure transition atomic. Việc để state local **không miễn kiểm tra consistency**.

### Quan trọng nhất là chỗ cung cấp instance

~~~typescript
import { Component, inject } from '@angular/core';

@Component({
  standalone: true,
  selector: 'app-course-page',
  providers: [CourseUiStore], // Mỗi page component có instance riêng.
  template: `
    <input
      [value]="ui.query()"
      (input)="onInput($event)"
    />
    @if (ui.menuId()) {
      <p>Menu của {{ ui.menuId() }}</p>
    }
  `
})
export class CoursePageComponent {
  readonly ui = inject(CourseUiStore);

  onInput(event: Event): void {
    this.ui.setQuery((event.target as HTMLInputElement).value);
  }
}
~~~

Nếu đặt `CourseUiStore` trong `providedIn:'root'` hoặc `providers` của application, hai page instances có thể dùng **cùng UI state**; đó chính là anti-pattern đang sửa. Với route-level provider, state được chia sẻ giữa các child components **trong route scope**, nhưng vòng đời khác component-level: cần quyết định khi navigate away/back, nested outlets và route reuse.

### Test scoped provider

~~~typescript
it('hai page providers tạo hai SignalStore instances', () => {
  TestBed.configureTestingModule({
    imports: [CoursePageComponent]
  });

  const fixtureA = TestBed.createComponent(CoursePageComponent);
  const fixtureB = TestBed.createComponent(CoursePageComponent);
  fixtureA.detectChanges();
  fixtureB.detectChanges();

  const a = fixtureA.componentInstance.ui;
  const b = fixtureB.componentInstance.ui;
  expect(a).not.toBe(b);

  a.setQuery('angular');
  a.toggleMenu('a');

  expect(a.query()).toBe('angular');
  expect(a.menuId()).toBe('a');
  expect(b.query()).toBe('');
  expect(b.menuId()).toBeNull();

  fixtureA.destroy();
  fixtureB.destroy();
});
~~~

`CourseUiStore` phù hợp khi state có **một owner nhưng nhiều consumer trong feature**, cần methods và computed selectors có cấu trúc. Với một nút expand dùng chỉ trong một component, một `signal(false)` trực tiếp thường đơn giản hơn.

## 16. Form draft: đừng đưa dirty/touched và giá trị gõ từng phím lên global Store

Khi chỉnh sửa Course title, có hai loại dữ liệu **khác nhau**:

- **Course canonical**: dữ liệu đã được server xác nhận, hiển thị cho những route khác.
- **Draft trong editor**: giá trị user đang gõ, có thể chưa hợp lệ hoặc sẽ bị Cancel.

Đồng bộ mỗi `FormControl.valueChanges` thành global Course entity khiến những consumers khác quan sát **dữ liệu chưa Save**. Nếu request Save lỗi, cần rollback phức tạp; nếu có hai editors, bản nháp có thể ghi đè lẫn nhau. Nên giữ draft ở **Reactive Form của editor instance**, chỉ phát command save khi user submit.

~~~typescript
// course-title-editor.component.ts
import {
  Component, EventEmitter, Input,
  OnChanges, Output, SimpleChanges, signal
} from '@angular/core';
import {
  FormControl, FormGroup, ReactiveFormsModule,
  Validators
} from '@angular/forms';
import { Course } from './course.model';

export interface SaveTitleCommand {
  readonly id: string;
  readonly title: string;
  readonly expectedRevision: number;
}

@Component({
  selector: 'app-course-title-editor',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <form [formGroup]="form" (ngSubmit)="submit()">
      <label>
        Tiêu đề
        <input formControlName="title" />
      </label>
      @if (conflict()) {
        <p role="alert">
          Dữ liệu gốc đã đổi; cần đối chiếu trước khi lưu.
        </p>
      }
      <button
        type="submit"
        [disabled]="form.invalid || conflict()"
      >
        Lưu
      </button>
    </form>
  `
})
export class CourseTitleEditorComponent implements OnChanges {
  @Input({ required: true }) course!: Course;
  @Output() readonly saveTitle =
    new EventEmitter<SaveTitleCommand>();

  readonly form = new FormGroup({
    title: new FormControl('', {
      nonNullable: true,
      validators: [Validators.required]
    })
  });
  readonly conflict = signal(false);

  private draftCourseId: string | null = null;
  private baseRevision = 0;

  ngOnChanges(changes: SimpleChanges): void {
    if (!changes['course']) return;

    // Đổi entity = editor context mới: reset draft.
    if (this.course.id !== this.draftCourseId) {
      this.draftCourseId = this.course.id;
      this.baseRevision = this.course.revision;
      this.conflict.set(false);
      this.form.reset(
        { title: this.course.title },
        { emitEvent: false }
      );
      return;
    }

    // Cùng entity, server revision đã đổi khi draft đang mở.
    if (this.course.revision !== this.baseRevision) {
      if (this.form.dirty) {
        // Giữ draft, báo conflict, không âm thầm overwrite.
        this.conflict.set(true);
      } else {
        this.baseRevision = this.course.revision;
        this.conflict.set(false);
        this.form.reset(
          { title: this.course.title },
          { emitEvent: false }
        );
      }
    }
  }

  submit(): void {
    if (this.form.invalid || this.conflict()) return;
    const title = this.form.controls.title.value.trim();
    if (!title) {
      this.form.controls.title.setErrors({ required: true });
      return;
    }
    this.saveTitle.emit({
      id: this.course.id,
      title,
      expectedRevision: this.baseRevision
    });
  }
}
~~~

**Cần có policy sau Save:** parent/facade phát Save Requested, backend kiểm tra revision/authorization, sau khi xác nhận mới cập nhật canonical Store và đóng/đánh dấu form sạch. Trong snippet, `saveTitle` chỉ là **intent**, không tự chứng minh server đã commit. `Validators.required` không coi chuỗi chỉ gồm dấu cách là rỗng, vì thế `submit` kiểm tra lại giá trị đã trim. Nếu backend trả conflict, hiển thị lựa chọn reload/merge/cancel; không cập nhật Course global chỉ vì form hiện hợp lệ.

### Vì sao không dùng `effect` copy Course vào FormControl mỗi lần Course đổi?

~~~typescript
// PHẢN VÍ DỤ: có thể ghi đè draft đang dirty.
effect(() => {
  this.form.patchValue({
    title: this.courseSignal().title
  });
});
~~~

Effect trên có thể chạy khi server refresh và làm mất nhập liệu người dùng. Editor ở trên kiểm tra **entity identity, revision và dirty state**, đồng thời patch/reset với `emitEvent:false` để tránh vòng lặp form → store → form. **Phạm vi của draft và policy hợp nhất dữ liệu** quan trọng hơn việc dùng Signal hay Reactive Form.

## 17. Test form chưa Save không làm domain data thay đổi

~~~typescript
// course-title-editor.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { CourseTitleEditorComponent } from './course-title-editor.component';
import { Course } from './course.model';

const COURSE_A: Course = {
  id: 'a',
  title: 'Angular Signals',
  category: 'frontend',
  revision: 1
};

it('draft thay đổi nhưng canonical Course vẫn nguyên', () => {
  TestBed.configureTestingModule({
    imports: [CourseTitleEditorComponent]
  });

  const fixture = TestBed.createComponent(
    CourseTitleEditorComponent
  );
  fixture.componentRef.setInput('course', COURSE_A);
  fixture.detectChanges();

  const editor = fixture.componentInstance;
  expect(editor.form.controls.title.value).toBe('Angular Signals');

  editor.form.controls.title.setValue('Angular Signals Draft');
  editor.form.controls.title.markAsDirty();

  expect(COURSE_A.title).toBe('Angular Signals');
  expect(editor.form.dirty).toBeTrue();

  fixture.destroy(); // Form draft bị hủy theo editor owner.
});

it('emit Save intent một lần, không tự sửa canonical Course', () => {
  TestBed.configureTestingModule({
    imports: [CourseTitleEditorComponent]
  });
  const fixture = TestBed.createComponent(
    CourseTitleEditorComponent
  );
  fixture.componentRef.setInput('course', COURSE_A);
  fixture.detectChanges();

  const saveSpy = jasmine.createSpy('saveTitle');
  const subscription = fixture.componentInstance.saveTitle
    .subscribe(saveSpy);
  fixture.componentInstance.form.controls.title
    .setValue('Angular nâng cao');
  fixture.componentInstance.submit();

  expect(saveSpy).toHaveBeenCalledOnceWith({
    id: 'a',
    title: 'Angular nâng cao',
    expectedRevision: 1
  });
  expect(COURSE_A.title).toBe('Angular Signals');

  subscription.unsubscribe();
  fixture.destroy();
});
~~~

Hai test phân biệt **local draft thay đổi** với **business save intent**. Trong integration test có API, phải thêm kiểm tra HTTP success/failure và cập nhật canonical entity đúng revision; unit test của editor không thể chứng minh server lưu thành công.

### Test conflict: không nuốt bản nháp

~~~typescript
it('response revision mới không âm thầm ghi đè dirty draft', () => {
  TestBed.configureTestingModule({
    imports: [CourseTitleEditorComponent]
  });
  const fixture = TestBed.createComponent(
    CourseTitleEditorComponent
  );
  fixture.componentRef.setInput('course', COURSE_A);
  fixture.detectChanges();

  const editor = fixture.componentInstance;
  editor.form.controls.title.setValue('Draft chưa lưu');
  editor.form.controls.title.markAsDirty();

  fixture.componentRef.setInput('course', {
    ...COURSE_A,
    title: 'Title từ server',
    revision: 2
  });
  fixture.detectChanges();

  expect(editor.form.controls.title.value)
    .toBe('Draft chưa lưu');
  expect(editor.conflict()).toBeTrue();

  fixture.destroy();
});
~~~

Đây là một policy **external revision conflict** cụ thể. Nếu ứng dụng có autosave, optimistic update hoặc collaboration realtime, cần policy khác và test riêng; không mặc định “form draft phải luôn ghi đè server”.

## 18. Route state: cần deep link thì URL là ứng viên tự nhiên

Một query `q=angular` có thể cần được chia sẻ qua link, reload và back/forward. Nếu chỉ giữ trong component Signal, reload làm mất query; nếu giữ trong global Store mà không đồng bộ URL, người nhận link không thể khôi phục đúng kết quả.

**Khi hợp đồng sản phẩm yêu cầu deep link**, có thể chọn URL query params là nguồn canonical:

~~~typescript
// catalogue-route-search.component.ts
import {
  ChangeDetectionStrategy, Component,
  computed, inject
} from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';
import { Store } from '@ngrx/store';
import { distinctUntilChanged, map } from 'rxjs';
import { selectAllCourses } from './course.selectors';

@Component({
  standalone: true,
  selector: 'app-catalogue-route-search',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label>
      Tìm kiếm theo URL
      <input
        [value]="query()"
        (input)="onSearchInput($event)"
      />
    </label>
    <p>{{ visibleCourses().length }} kết quả</p>
  `
})
export class CatalogueRouteSearchComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly store = inject(Store);

  readonly courses = this.store.selectSignal(selectAllCourses);
  readonly query = toSignal(
    this.route.queryParamMap.pipe(
      map(params => params.get('q') ?? ''),
      distinctUntilChanged()
    ),
    {
      initialValue:
        this.route.snapshot.queryParamMap.get('q') ?? ''
    }
  );

  readonly visibleCourses = computed(() => {
    const needle = this.query().trim().toLocaleLowerCase('vi');
    if (!needle) return this.courses();
    return this.courses().filter(course =>
      course.title.toLocaleLowerCase('vi').includes(needle)
    );
  });

  onSearchInput(event: Event): void {
    const value = (event.target as HTMLInputElement).value;
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { q: value || null },
      queryParamsHandling: 'merge',
      replaceUrl: true
    });
  }
}
~~~

Ở ví dụ này **URL là nguồn canonical** cho query. Input phát **intent điều hướng**, router phát query params mới, `toSignal` phản ánh route, và `computed` lọc danh sách. Không đồng thời `query.set(...)` rồi dùng một Effect liên tục đẩy Signal sang URL và URL về Signal nếu chưa có chính sách chống echo loop.

**Trade-off:** `replaceUrl:true` giúp hạn chế một history entry cho từng phím gõ. Nếu sản phẩm muốn nút Back quay lại những truy vấn trước, có thể chọn chính sách history khác (ví dụ commit URL sau debounce/Enter). Thời điểm cập nhật URL, encoding và router navigation failure là UX contract, không phải phép tối ưu mặc định.

### Những trường URL không phù hợp

- `hoveredCourseId`, focus index, tooltip hiện tại: người dùng không cần chia sẻ URL với trạng thái này.
- Form draft có dữ liệu nhạy cảm: không tự đưa lên query string vì URL có thể bị log, lưu trong browser history hoặc được chia sẻ.
- Scroll offset rất nhỏ thay liên tục: thường nên dùng browser/route scroll restoration theo chính sách, không dispatch global actions mỗi pixel.
- Password/secret/token: không dùng query params như nơi giữ draft riêng tư.

## 19. Route reuse, dialog lifetime và “quay lại màn hình”

Local state thường mất khi component bị destroy, nhưng **không phải mọi lần navigate đều destroy component**. Angular Router có thể tái sử dụng component cho route tương đương, hoặc dự án cấu hình `RouteReuseStrategy` tùy biến.

Do đó, một state đặt trong component **có thể còn sống qua một số navigation**; một service được cung cấp ở route scope có thể tồn tại theo chính sách injector/reuse. Không nên khẳng định “local Signal chắc chắn reset mỗi khi URL thay đổi”.

### Cần test policy cụ thể

- Khi **đổi param Course ID** nhưng editor component được reuse, draft của Course A có được reset khi chuyển sang B không?
- Khi bấm Back, query có lấy từ URL mới không?
- Khi đóng dialog rồi mở lại, form có cần giữ draft hay reset?
- Nếu route/page bị destroy, một request pending có được hủy không?
- Nếu quay lại trang trong cùng phiên, sản phẩm cần giữ scroll/selection hay bắt đầu sạch?

**Nguyên tắc:** chọn lifecycle policy trước, rồi cung cấp service/SignalStore tại owner đúng. Nếu phải **bảo tồn draft giữa các route**, đó là một nhu cầu tính năng mới và có thể biện minh cho feature-scoped hoặc persisted draft store — không suy ra từ việc “global tiện hơn”. Một URL query string thuộc về **vị trí điều hướng của browser tab**, không tự tạo filter độc lập cho hai outlets cùng đọc một Router queryParamMap.

## 20. Event-only state: không phải mọi thứ cần một state field

Một thao tác **Refresh** là sự kiện có thể xảy ra nhiều lần dù query không đổi. Nếu biến nó thành một field global:

~~~typescript
// PHẢN VÍ DỤ:
interface UIState {
  readonly lastRefreshClicked: boolean;
}
~~~

thì lần click thứ hai khi value vẫn true sẽ không còn diễn đạt rõ một intent mới. Có thể dùng action, Subject hoặc một command method:

~~~typescript
// Nếu chỉ widget này sở hữu remote search:
const refreshClicks$ = new Subject<void>();

const refreshResults$ = refreshClicks$.pipe(
  switchMap(() => api.search(currentQuery()))
);
~~~

Trong đó `api` và `currentQuery` là dependencies của widget, `Subject` chỉ minh họa event. Cần quản lý subscription/lifecycle. Nếu Refresh tác động canonical list dùng chung, dispatch `CoursePageActions.loadRequested` từ page là phù hợp.

**State khác event:** một Signal biểu diễn “query hiện tại”; một Subject/Action biểu diễn “vừa click Refresh”. Trộn chúng vào một global boolean thường tạo logic khó hiểu.

## 21. RxJS cho input bất đồng bộ: scope theo widget

Ví dụ một component typeahead gọi HTTP để gợi ý Course, nhưng danh sách gợi ý **không được dùng ở route khác**. Không cần tạo global actions `SuggestionQueryChanged/SuggestionsSucceeded` nếu widget tự sở hữu vòng đời:

~~~typescript
// course-typeahead.component.ts
import {
  ChangeDetectionStrategy, Component, DestroyRef,
  computed, inject, signal
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  Subject, catchError, debounceTime,
  distinctUntilChanged, map, of,
  switchMap, startWith
} from 'rxjs';
import { HttpClient } from '@angular/common/http';

type SuggestionState =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly query: string }
  | {
      readonly kind: 'ready';
      readonly query: string;
      readonly suggestions: readonly string[];
    }
  | {
      readonly kind: 'error';
      readonly query: string;
      readonly message: string;
    };

@Component({
  standalone: true,
  selector: 'app-course-typeahead',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <input
      (input)="onInput($event)"
      aria-label="Gợi ý khóa học"
    />
    @switch (state().kind) {
      @case ('idle') {
        <p>Nhập tên để tìm.</p>
      }
      @case ('loading') {
        <p>Đang tìm...</p>
      }
      @case ('ready') {
        <p>{{ resultCount() }} gợi ý</p>
      }
      @case ('error') {
        <p role="alert">Không tải được gợi ý.</p>
      }
    }
  `
})
export class CourseTypeaheadComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);
  private readonly queries$ = new Subject<string>();

  readonly state = signal<SuggestionState>({ kind: 'idle' });
  readonly resultCount = computed(() => {
    const current = this.state();
    return current.kind === 'ready'
      ? current.suggestions.length
      : 0;
  });

  constructor() {
    this.queries$.pipe(
      map(value => value.trim()),
      distinctUntilChanged(),
      debounceTime(200),
      switchMap(query => {
        if (!query) {
          return of({
            kind: 'idle' as const
          });
        }

        return this.http.get<readonly string[]>(
          '/api/course-suggestions',
          { params: { q: query } }
        ).pipe(
          map(suggestions => ({
            kind: 'ready' as const,
            query,
            suggestions
          })),
          startWith({
            kind: 'loading' as const,
            query
          }),
          catchError(() => of({
            kind: 'error' as const,
            query,
            message: 'Gợi ý tạm thời không khả dụng.'
          }))
        );
      }),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(next => this.state.set(next));
  }

  onInput(event: Event): void {
    this.queries$.next(
      (event.target as HTMLInputElement).value
    );
  }
}
~~~

`HttpClient` generic chỉ là TypeScript hint; ứng dụng production cần validate dữ liệu ngoài nếu contract không được bảo đảm. `SuggestionState` phân biệt rõ idle/loading/ready/error và không biến empty array thành “request chưa bao giờ kết thúc”.

### Trade-off quan trọng về thứ tự debounce/hủy

`debounceTime(200)` nằm **trước `switchMap`**, nghĩa là request cũ chỉ được unsubscribe khi query mới **đi qua debounce**. Nếu muốn hủy GET cũ ngay khi user bắt đầu nhập ký tự mới nhưng chỉ gửi GET mới sau debounce, thiết kế thành **hai luồng hủy và gửi yêu cầu** hoặc điều phối cancellation rõ ràng. Đừng tuyên bố `switchMap` ở đây luôn hủy request ngay tại mọi keystroke.

### Empty string và response rỗng

Khi query rỗng, component đi về `idle`. Khi server trả `[]`, đây là một `ready` state hợp lệ với 0 gợi ý, không phải lỗi. Nếu HTTP phát error, `catchError` của inner chuyển thành error state mà outer `queries$` vẫn còn sống, nên lần nhập sau vẫn làm việc.

### Vì sao scope quan trọng?

Hai typeahead ở hai page instances có thể nhập hai query khác nhau và nhận kết quả độc lập. Nếu dùng một singleton global `suggestions` field không có per-instance key, request B có thể ghi đè danh sách gợi ý đang hiển thị ở widget A. Đưa state vào đúng owner giảm cả **race surface** lẫn dependencies.

## 22. Test hai typeahead và cancellation khi destroy

~~~typescript
// course-typeahead.component.spec.ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  TestBed, fakeAsync, tick
} from '@angular/core/testing';
import {
  CourseTypeaheadComponent
} from './course-typeahead.component';

describe('CourseTypeahead local HTTP ownership', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [CourseTypeaheadComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
  });

  it('hai instances gọi GET riêng; destroy A không hủy B', fakeAsync(() => {
    const http = TestBed.inject(HttpTestingController);
    const a = TestBed.createComponent(CourseTypeaheadComponent);
    const b = TestBed.createComponent(CourseTypeaheadComponent);
    a.detectChanges();
    b.detectChanges();

    a.componentInstance.onInput({
      target: { value: 'Angular' }
    } as unknown as Event);
    b.componentInstance.onInput({
      target: { value: 'RxJS' }
    } as unknown as Event);
    tick(200); // Qua debounceTime(200) trong widget.

    const requests = http.match(req =>
      req.url === '/api/course-suggestions'
    );
    expect(requests.length).toBe(2);
    const reqA = requests.find(req =>
      req.request.params.get('q') === 'Angular'
    )!;
    const reqB = requests.find(req =>
      req.request.params.get('q') === 'RxJS'
    )!;

    expect(a.componentInstance.state().kind).toBe('loading');
    expect(b.componentInstance.state().kind).toBe('loading');

    a.destroy();
    expect(reqA.cancelled).toBeTrue();
    expect(reqB.cancelled).toBeFalse();

    reqB.flush(['RxJS streams']);
    expect(b.componentInstance.state()).toEqual({
      kind: 'ready',
      query: 'RxJS',
      suggestions: ['RxJS streams']
    });
    expect(b.componentInstance.resultCount()).toBe(1);

    b.destroy();
    http.verify({ ignoreCancelled: true });
  }));

  it('HTTP error là local error và input kế tiếp vẫn xử lý', fakeAsync(() => {
    const http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(
      CourseTypeaheadComponent
    );
    fixture.detectChanges();

    const type = (value: string) =>
      fixture.componentInstance.onInput({
        target: { value }
      } as unknown as Event);

    type('angular');
    tick(200);
    http.expectOne(req =>
      req.url === '/api/course-suggestions' &&
      req.params.get('q') === 'angular'
    ).flush('Unavailable', {
      status: 503,
      statusText: 'Service Unavailable'
    });
    expect(fixture.componentInstance.state().kind)
      .toBe('error');

    type('rxjs');
    tick(200);
    http.expectOne(req =>
      req.url === '/api/course-suggestions' &&
      req.params.get('q') === 'rxjs'
    ).flush([]);
    expect(fixture.componentInstance.state()).toEqual({
      kind: 'ready',
      query: 'rxjs',
      suggestions: []
    });
    fixture.destroy();
    http.verify();
  }));
});
~~~

Các spec dùng `fakeAsync/tick` để kiểm soát debounce timer và `HttpTestingController` để kiểm soát HTTP. Test chỉ chứng minh **cancellation ở tầng client Observable**, không khẳng định backend production ngừng xử lý. Do `catchError` nằm trong `switchMap`, lỗi request đầu không làm nguồn input chết.

### Một lưu ý quan trọng về loading của typeahead

Trong ví dụ, trạng thái `loading` được set khi query **đã qua debounce**. Nếu sản phẩm muốn spinner ngay tại keystroke đầu, state machine cần thêm `debouncing` hoặc set loading/waiting trong `onInput` theo policy. Không tự gọi mọi thời gian từ lúc gõ cho tới HTTP là “network loading”.

## 23. Pure test: selector không phụ thuộc local menu

Để so sánh cách tổ chức state, có thể viết một test projector counter:

~~~typescript
import {
  createFeatureSelector, createSelector
} from '@ngrx/store';

interface BadFeatureState {
  readonly courses: readonly Course[];
  readonly query: string;
  readonly menuId: string | null;
}
interface BadRootState {
  readonly catalogue: BadFeatureState;
}

const wholeFeature = createFeatureSelector<BadFeatureState>(
  'catalogue'
);

it('selector rộng chạy lại khi menuId local đổi trong global state', () => {
  let broadRuns = 0;
  const broad = createSelector(wholeFeature, feature => {
    broadRuns++;
    return feature.courses.filter(course =>
      course.title.toLowerCase().includes(feature.query)
    );
  });

  const initial: BadRootState = {
    catalogue: {
      courses: TEST_COURSES,
      query: 'angular',
      menuId: null
    }
  };
  const first = broad(initial);
  const afterMenu = broad({
    catalogue: {
      ...initial.catalogue,
      menuId: 'a'
    }
  });

  expect(broadRuns).toBe(2);
  expect(afterMenu).not.toBe(first);
  expect(afterMenu).toEqual(first);
});

it('selector hẹp giữ cached list khi feature.menuId đổi', () => {
  let narrowRuns = 0;
  const selectCourses = createSelector(
    wholeFeature,
    state => state.courses
  );
  const selectQuery = createSelector(
    wholeFeature,
    state => state.query
  );
  const narrow = createSelector(
    selectCourses,
    selectQuery,
    (courses, query) => {
      narrowRuns++;
      return courses.filter(course =>
        course.title.toLowerCase().includes(query)
      );
    }
  );

  const initial: BadRootState = {
    catalogue: {
      courses: TEST_COURSES,
      query: 'angular',
      menuId: null
    }
  };
  const first = narrow(initial);
  const second = narrow({
    catalogue: {
      ...initial.catalogue,
      menuId: 'a'
    }
  });

  expect(narrowRuns).toBe(1);
  expect(second).toBe(first);
});
~~~

**Giải thích:** cả hai selectors đều có thể tạo nội dung danh sách đúng, nhưng selector rộng lọc lại do feature reference đổi; selector hẹp không cần lọc lại. Dù dùng selector hẹp, **di chuyển menuId về local scope vẫn có lợi về dependency ownership và action noise**.

### Tránh suy diễn sai từ counter

Một counter projector tăng **không chứng minh DOM node được tạo lại**, và một global action xuất hiện **không chứng minh mọi selectors đều chạy projector**. Cần có test riêng cho reference input, DOM identity và thời gian thực nếu chẩn đoán hiệu năng.

## 24. Test reducer không phát lại stale outcome

~~~typescript
// course.reducer.spec.ts
import { courseReducer } from './course.reducer';
import {
  CoursePageActions, CourseApiActions
} from './course.actions';
import {
  initialCourseGlobalState
} from './course.model';

it('response r1 không ghi khi r2 đang active', () => {
  let state = courseReducer(
    initialCourseGlobalState,
    CoursePageActions.loadRequested({ requestId: 'r1' })
  );
  state = courseReducer(
    state,
    CoursePageActions.loadRequested({ requestId: 'r2' })
  );

  const before = state;
  state = courseReducer(
    state,
    CourseApiActions.loadSucceeded({
      requestId: 'r1',
      courses: TEST_COURSES
    })
  );

  expect(state).toBe(before);
  expect(state.status).toBe('loading');
  expect(state.activeRequestId).toBe('r2');

  state = courseReducer(
    state,
    CourseApiActions.loadSucceeded({
      requestId: 'r2',
      courses: TEST_COURSES
    })
  );
  expect(state.status).toBe('ready');
  expect(state.courses).toEqual(TEST_COURSES);
  expect(state.activeRequestId).toBeNull();
  assertCourseGlobalInvariant(state);
});
~~~

Không cần đưa menu hover vào reducer để đạt testability; pure state tests có thể kiểm tra canonical transitions riêng, local Signals/SignalStore tests kiểm tra UI interactions riêng. Đó là **tách trách nhiệm trong kiểm thử**, không phải bỏ đi khả năng test.

## 25. Khi nào global state vẫn là lựa chọn đúng?

Không nên biến bài học thành “global Store là xấu”. Ví dụ phù hợp:

- **Authentication session/account context:** nhiều route cần biết identity đã xác thực (nhưng secrets/tokens vẫn cần xử lý an toàn; không tự lưu sensitive token vào Redux DevTools/persisted state).
- **Shopping cart** dùng chung header, product page và checkout: global/shared owner có lý do rõ.
- **Permissions/feature entitlements** được nhiều feature đọc: canonical snapshot có source authority.
- **Entity cache** Course/Enrollment từ nhiều route: tránh mỗi page tự tạo một bản không nhất quán.
- **Workflow nhiều bước sống xuyên route**, có yêu cầu phục hồi/bảo tồn tiến độ thực sự.
- **Global notification queue** khi notification thực sự thuộc toàn ứng dụng, không phải tooltip trong một dialog.
- **User preference** như theme/locale nếu cần nhất quán ở nhiều màn hình; có thể phải persist và sync với browser/device.

Khi chỉ **hai child components trong cùng một page** cần chia sẻ state, hãy cân nhắc page-scoped facade/SignalStore trước khi đưa lên root. Nhưng nếu chúng chỉ là UI cho một source canonical global, vẫn có thể đọc global Store mà không cần tạo bản local mutable của domain object.

### Một cờ nhỏ nhưng global là đúng

~~~typescript
interface GlobalPreferences {
  readonly language: 'vi' | 'en';
  readonly reducedMotion: boolean;
}
~~~

Nếu header, footer, menus và nhiều lazy features cần cùng giá trị preference, global owner/shared service là hợp lý. **Kích thước hai booleans/strings không phải dấu hiệu anti-pattern**; điều quan trọng là semantics và lifetime.

## 26. Ngược lại: một object lớn nhưng local là đúng

Một 40-field survey form có thể dùng `FormGroup` và giữ draft nhiều giờ trong một wizard page, nhưng không vì “nhiều field” mà buộc đưa từng value/touched/errors lên application Store. Nếu cần lưu tiến độ:

1. Định nghĩa rõ **snapshot nào được phép persist** (ví dụ form values đã qua validation tối thiểu).
2. Không persist những trạng thái thuần trình bày như hover/focus.
3. Chọn storage scope: route-scoped service, backend draft API hoặc browser storage theo nhu cầu.
4. Có chính sách version/schema migration, expiry, user/tenant partition và privacy.
5. Xác định rõ khi Save/Cancel/Logout thì draft được xóa hay giữ.

**Permanence là yêu cầu dữ liệu**, không phải đặc tính tự nhiên của NgRx Store. Global Store trong RAM cũng mất khi reload nếu không có persistence; ngược lại, local draft vẫn có thể được persist có chọn lọc khi product thật sự cần.

## 27. Tránh duplicated source of truth khi di chuyển state

Trong giai đoạn refactor, một lỗi phổ biến là giữ cả:

~~~typescript
// PHẢN VÍ DỤ:
const localQuery = signal('');
const globalQuery$ = store.select(selectGlobalQuery);

effect(() => store.dispatch(
  GlobalActions.queryChanged({ query: localQuery() })
));
globalQuery$.subscribe(query => localQuery.set(query));
~~~

Hai chiều đồng bộ liên tục có thể tạo **echo loop**, duplicated actions, timing race và các trạng thái khó xác định owner. Nếu cần migration an toàn:

- Chọn **localQuery là canonical** khi query thuần UI, còn global field chỉ được **đọc một lần để khởi tạo** trong thời gian chuyển tiếp; loại bỏ writer global sau khi migration hoàn tất.
- Hoặc chọn **URL là canonical** khi cần deep link, local Signal chỉ projection readonly từ router.
- Hoặc giữ **global là canonical** khi thật sự có nhiều route cùng phải sửa query chung, và component chỉ dispatch intent/đọc selector.

Không dùng Effect để làm “hai nguồn sự thật cuối cùng sẽ tự đồng bộ”. Mỗi field nên có một owner và một đường ghi được xác định rõ.

## 28. Migration từng bước từ global UI microstate

Đừng xóa một lúc hàng chục selectors/actions đang được sử dụng: thay đổi lớn làm khó kiểm chứng route flows, tests và những consumers chưa được liệt kê. Một lộ trình có kiểm soát:

### Bước 1 — Inventory và phân loại owner

Trong một bảng review nội bộ, liệt kê từng field:

| Field hiện ở Store | Reader thực tế | Writer thực tế | Lifetime mong muốn | Quyết định |
| --- | --- | --- | --- | --- |
| `courses` | Catalogue, Detail, Enrollment | API outcome | Xuyên route | Giữ shared |
| `loading/error` của canonical courses | Header/page/widgets cần status | Course Effect | Shared request | Giữ theo owner canonical |
| `queryDraft` | Catalogue page | Search input | Page hoặc URL | Local/URL theo product |
| `hoveredCourseId` | Row tooltip | Pointer event | Row/page | CSS/local |
| `openMenuId` | Một catalogue page | Menu button | Page | Local Signal |
| `expandedCourseIds` | Một catalogue page | Row toggle | Page | Local Signal/SignalStore |
| `draftTitle` | Course editor | FormControl | Dialog | Reactive Form |
| `isTitleTouched` | Course editor validation | Angular FormControl | Dialog | Reactive Form |
| `selectedId` | Một page only | Row select | Page | Local/linkedSignal |
| `sort`/`page` cần shareable URL | Route + nav | Router navigation | Reload/back-forward | URL |

Nếu một field có **consumer khác không rõ lý do**, đừng dùng điều đó làm bằng chứng phải global. Hãy xác minh consumer đang phụ thuộc vào state chính đáng hay chỉ truy cập thuận tiện vì nó sẵn có.

### Bước 2 — Đo baseline và viết test khóa behavior

Trước khi chỉnh code:

- Test hai page instances không được chia sẻ menu/unsaved draft.
- Test title/revision server-confirmed được nhìn thấy ở hai routes.
- Test user click Refresh vẫn gửi request dù query không đổi.
- Test route query được khôi phục qua URL/back-forward nếu là requirement.
- Test stale result A1 không ghi đè A2, kể cả Promise không hỗ trợ abort.
- Test destroy editor không làm canonical Course đổi.
- Đếm số global actions/selector projector runs trong một thao tác mở menu.

**Performance** chỉ là một mục tiêu; giảm số action mà làm mất deep link hoặc dữ liệu là regression.

### Bước 3 — Tạo owner local và một chiều data flow

Thêm `signal`/`CourseUiStore` scoped ở page, FormGroup ở editor, query adapter nếu URL. Component đọc global canonical courses **readonly** và chỉ emit business commands khi cần.

Trong khoảng chuyển tiếp, nếu global field chưa được xóa ngay, **chỉ một phía được quyền ghi**. Có thể cần adapter một lần để migrate state nhưng phải đánh dấu rõ thời điểm loại bỏ, tránh sync hai chiều vô thời hạn.

### Bước 4 — Cập nhật consumers và Effects

Thay selectors đọc `hoverId/menuId` toàn cục bằng local signals; giữ Effects cho Course HTTP/canonical transitions. Không xóa một Effect save thật đang xác nhận dữ liệu server chỉ vì bỏ `draftTitle` global. Đảm bảo action `Save Title Requested` mang **snapshot draft tại thời điểm submit**, không phụ thuộc vào một global draft field đã được loại.

### Bước 5 — Xóa writer cũ, đo lại và dọn dead code

Sau khi UI và tests chạy qua owner mới, xóa global fields, reducers/actions/selectors không còn consumers. Cập nhật DevTools expected traces; đừng để action creators cũ còn được dispatch “cho chắc” vì sẽ tạo duplicate state paths.

### Bước 6 — Kiểm tra lifetime và hai instances

Navigate away/back, đóng/mở dialog, tạo hai page instances, chạy tab khác, refresh trình duyệt nếu có URL/persistence. Đừng chỉ test một instance rồi kết luận scope đã đúng.

## 29. Ví dụ trước–sau: giảm dependencies chứ không chỉ giảm dòng code

### Trước refactor

~~~text
Hover row:
  Mouse enter
    → Global Hover Changed
    → Global reducer modifies catalogue feature state
    → Whole-feature selector may rerun
    → Derived list may allocate array
    → Some consumers observe new reference

Dialog typing:
  FormControl.valueChanges
    → Global Draft Changed
    → Global reducer
    → Other pages can see draft (unwanted)
~~~

### Sau refactor

~~~text
Hover row:
  CSS :hover
    → No global state write.

Toggle page menu:
  Local Signal update
    → Page/menu-only consumers.

Dialog typing:
  FormControl.valueChanges
    → Form draft + validators in editor instance.

Dialog Submit:
  SaveTitleCommand (snapshot + revision)
    → API/Effect according to domain owner
    → Success response/authoritative Course entity
    → Global canonical Store update
    → Catalogue/Detail/Enrollment readers.
~~~

**Chú ý không phóng đại:** sau refactor, một local Signal thay đổi vẫn có thể khiến component được check; một business Save vẫn đi qua global pipeline. Không phải “không còn updates”, mà **updates đi vào đúng đường ảnh hưởng**.

## 30. Phân tích hiệu năng: thao tác menu có thể tốn bao nhiêu?

Một ví dụ giả định (không phải benchmark):

~~~text
Tập Course:                  5.000 items
Menu toggles:                30 lần
Global Hover/Menu actions:   30 lần trước refactor
Broad filtered projector:    30 lần trước refactor
Global Menu actions:          0 lần sau refactor
Filtered projector:           0 lần do menu sau refactor
Local menu Signal updates:   30 lần sau refactor
~~~

Nếu projector filter 5.000 items với mỗi action, việc loại dependency có thể giúp CPU. Nhưng **cần đo**: NgRx selectors hẹp có thể đã tránh 30 lần projector ngay cả khi menu vẫn global, và Angular vẫn cần render menu đúng khi người dùng bấm. Vì vậy, kết quả tốt nhất là giảm **coupling và chi phí có thật**, không phải đạt số 0 tuyệt đối ở mọi counters.

### Dùng ba loại assertion

1. **Correctness:** menu của A mở, menu của B không; Course title sau Save đúng.
2. **Structural:** hover/menu không dispatch global actions; filtered projector không chạy vì menu đổi.
3. **Performance:** đo thời gian tương tác thực và DOM updates trên dataset representative, không đặt hard threshold 1 ms trên shared CI.

## 31. Bảo mật và quyền truy cập: state local không thay authorization

Một draft ở component scope không tự được bảo mật khỏi XSS, devtools của browser hoặc mã độc chạy cùng origin; nó chỉ hạn chế phạm vi truy cập theo kiến trúc ứng dụng. Ngược lại, global Store không phải nơi phù hợp mặc định để lưu token bí mật, thông tin người dùng chưa được phép chia sẻ hoặc dữ liệu form nhạy cảm.

**Các câu hỏi cần trả lời:**

- Nếu user logout hoặc chuyển tenant, caches/drafts có được clear?
- Nếu user A và B dùng chung một browser session luân phiên, draft của A có xuất hiện ở B không?
- Nếu persist vào localStorage/sessionStorage, dữ liệu có nhạy cảm, có expiry, có encryption threat model không?
- Nếu cache key theo Course ID nhưng không có tenant/permission scope, có làm lộ dữ liệu khi quyền thay đổi không?
- Nếu backend từ chối Save, UI có phân biệt **local draft** và **server-accepted entity** không?

**Không dùng việc chuyển state từ global sang local để thay thế backend authorization.** Server vẫn phải xác minh identity, permissions và revision khi thực hiện lệnh.

### Lưu ý SSR

Angular chạy trên server có cơ chế tạo instance/request riêng theo cấu hình SSR. Không tạo **module-level mutable singleton cache** để giữ UI state của người dùng giữa các HTTP SSR requests, vì có nguy cơ trộn dữ liệu người dùng nếu runtime reuse module. Khi dùng providers và hydration, kiểm tra request isolation và lifetime theo cấu hình SSR hiện tại. Phạm vi DI root trong browser khác với một biến module global bất biến cho toàn server process.

## 32. Lựa chọn khi cần persistence, undo hoặc collaboration

Đôi khi một draft không nên biến mất khi dialog đóng; ví dụ user viết một mô tả dài, muốn tiếp tục ở route khác. Khi ấy cần **lý do cụ thể** để mở rộng owner:

| Nhu cầu | Lựa chọn có thể phù hợp | Điều phải định nghĩa |
| --- | --- | --- |
| Draft sống qua nhiều bước trong cùng wizard | Wizard/route scoped SignalStore | Reset/submit/close behavior |
| Draft sống qua reload | Backend draft API hoặc storage phù hợp | PII, migration, expiry, conflict |
| Undo/redo nhiều actions | Event history hoặc state history có giới hạn | Scope, memory, replay semantics |
| Collaboration realtime | Server-authoritative document + subscriptions | Revisions, conflict, presence |
| Global filter đồng bộ giữa dashboard panels | Shared feature state | Panel ownership, query keys |
| Selection phải survive route change | Route/feature state hoặc URL | Back/forward/deep link semantics |

Khi dữ liệu **được nhiều consumers sửa đồng thời**, một global Store có thể là hợp lý nhưng vẫn cần **arbitration, entity IDs, revision/version**. Nó không tự tạo transaction server hay chống stale writes chỉ vì đặt trong NgRx.

## 33. Local state cũng có anti-pattern riêng

Không phải cứ chuyển mọi thứ về Signals local là đã đúng. Các lỗi đối xứng thường gặp:

- Hai page cùng tự fetch Course canonical, mỗi page giữ bản riêng, sau Save route B vẫn stale.
- Component con tạo duplicate local `selectedCourse` object rồi không cập nhật khi entity cache đổi.
- Form draft bị gắn với Course object trực tiếp và mutate object ấy, khiến canonical state đổi khi user gõ.
- Một service cung cấp `providedIn:'root'` nhưng được gọi “local facade”, làm hai instances vô tình chia sẻ.
- Component tự subscribe HTTP nhưng quên `takeUntilDestroyed` và teardown khi navigate.
- `toSignal` + `AsyncPipe` trên cùng cold Observable tạo hai subscriptions/request ngoài ý muốn.
- State URL và local signal đồng bộ hai chiều bằng Effects tạo echo loop.
- Local query cần deep link nhưng không đặt vào URL.

**Mục tiêu là ownership đúng**, không phải ưu tiên NgRx, Signals hay RxJS vì sở thích cá nhân. Một kiến trúc tốt có thể sử dụng cả ba cùng lúc, mỗi công cụ tại ranh giới nó giải quyết tốt nhất.

## 34. Phân biệt ba dạng deduplication sau khi tách scope

1. **Event deduplication:** `distinctUntilChanged` trên filter snapshots bỏ giá trị giống nhau liền kề. Không bỏ manual Refresh commands.
2. **Work cancellation:** `switchMap` bỏ subscription request cũ trong pipeline; không bảo đảm backend rollback hay hủy SDK Promise không abort được.
3. **State consistency:** reducer/Signal transition kiểm tra `requestId`, revision và invariant khi commit; không bị thay thế bởi operator ở upstream.

Nếu đưa một request về widget scope, vẫn cần xác định đúng cả ba bài toán. **Local scope làm nhỏ phạm vi tác động nhưng không tự xử lý races**.

### Timeline A → B → A

~~~text
t0  Page A query 'angular'      → GET r1
t1  Page A query 'rxjs'         → GET r2
t2  Page A query 'angular'      → GET r3
t3  SDK callback của r1 về muộn
t4  HTTP response của r3 về với Course revision mới
~~~

`distinctUntilChanged` không loại A cuối sau B; nếu một callback r1 tồn tại bên ngoài `switchMap`, widget phải có generation/request ID guard tại commit. Nếu response r3 có cùng Course IDs nhưng revision mới, comparator chỉ so IDs sẽ nuốt dữ liệu hợp lệ. Các vấn đề ấy **không phụ thuộc** vào state đang ở global hay local, chỉ khác phạm vi ảnh hưởng.

## 35. Checklist code review: có phải state đang bị global hóa quá mức?

Khi review một Pull Request thêm field vào NgRx Store:

1. **Owner:** ai tạo, ai có quyền thay đổi và ai xóa field?
2. **Readers:** có nhiều consumers **độc lập** cần đọc cùng một giá trị không?
3. **Instances:** nếu hai trang/dialog cùng tồn tại, giá trị phải **chia sẻ** hay **độc lập**?
4. **Lifetime:** khi page/dialog bị destroy, field cần mất hay giữ?
5. **Route:** field có cần bookmark/back-forward/reload qua URL?
6. **Draft:** field là bản nháp chưa Save hay dữ liệu server-confirmed?
7. **Derived:** field có tính được từ source canonical khác không?
8. **Event:** field biểu diễn một giá trị hiện tại hay một lệnh có thể lặp lại?
9. **Actions:** mousemove/hover/focus có thật sự cần global action?
10. **Selectors:** derived selectors có phụ thuộc cả feature state không cần thiết?
11. **Referential equality:** no-op có giữ nguyên state reference, phần không đổi có structural sharing?
12. **UI isolation:** hai component instances có test độc lập state?
13. **Invariants:** local state có giữ đúng selection/draft/entity relationships?
14. **Form:** dirty/touched/validation có nằm ở Reactive Forms owner phù hợp?
15. **Conflict:** server revision mới khi draft đang dirty có policy rõ?
16. **Effects:** HTTP canonical save/load còn đường xác nhận đúng?
17. **Error/cancel:** catchError đúng inner, teardown khi owner destroy?
18. **Stale result:** requestId/generation/revision guard có chặn writer cũ?
19. **Persistence:** nếu cần giữ, đã chọn storage và expiry/privacy hợp lý?
20. **Auth/scope:** shared cache có phân vùng user/tenant/permissions?
21. **SSR:** state phục vụ user có bị lưu vào module-level singleton không?
22. **DevTools:** có ghi dữ liệu draft nhạy cảm hoặc quá nhiều micro-events không?
23. **Performance:** đã đo projector/network/DOM và không suy từ một counter duy nhất?
24. **Migration:** đã có kế hoạch loại bỏ writer/selector global cũ chưa?
25. **Correctness:** local change không mutate canonical entities, nhưng Save success vẫn cập nhật mọi consumers?

### Một review comment mẫu

~~~text
PR thêm hoveredCourseId, draftTitle và isTitleTouched
vào CourseGlobalState. Hiện ba field chỉ được dùng trong
CataloguePage và CourseTitleEditor; không có yêu cầu
persist hoặc đọc xuyên route.

Đề xuất:
  - hoveredCourseId: CSS :hover hoặc Signal local.
  - draftTitle/isTitleTouched: Typed Reactive Form trong editor.
  - Giữ Course entities và API success ở shared Store.
  - Test hai page/editor instances độc lập.
  - Test Save chỉ commit Course sau server confirmation.

Điều này giảm coupling, tránh để draft chưa Save xuất hiện
ở route khác và không làm mất lợi ích NgRx cho domain data.
~~~

## 36. Bài thực hành tổng hợp: refactor một Course Management feature

### Dữ kiện

Ứng dụng có **hai routes**:

- `/courses` hiển thị list và mở Course editor.
- `/enrollments` cũng đọc tên/giá của Course để hiển thị thông tin ghi danh.

Người dùng có thể mở **hai component instances** trong cùng một Angular app để kiểm tra local isolation, hoặc mở P1/P2 ở **hai browser tabs riêng** để thử URL/back-forward. Hai component instances cùng app có thể đọc **cùng NgRx Store instance**; hai browser tabs có **Store trong bộ nhớ riêng** và cần re-fetch/realtime synchronization với dữ liệu authoritative trên server. Trong timeline dưới đây, P1/P2 là **hai browser tabs**, nên mỗi tab có URL query riêng. Khi server xác nhận Course title mới, cả hai routes phải có cơ chế lấy dữ liệu mới; không tự giả định NgRx đồng bộ giữa tabs. Search query trên `/courses` cần bookmark theo `?q=...`. Khi editor chưa Save, route enrollments **không được thấy draft title**.

Global state ban đầu:

~~~typescript
interface OverGlobalState {
  readonly courses: readonly Course[];
  readonly courseLoading: boolean;
  readonly courseError: string | null;
  readonly searchQuery: string;
  readonly openMenuId: string | null;
  readonly hoveredId: string | null;
  readonly focusedId: string | null;
  readonly expandedIds: readonly string[];
  readonly isEditDialogOpen: boolean;
  readonly editDraftTitle: string;
  readonly editTouched: boolean;
  readonly editorConflict: boolean;
  readonly preferenceLanguage: 'vi' | 'en';
}
~~~

**Lưu ý:** `Course` vẫn có `id/title/category/revision` như mục 9. `preferenceLanguage` được header, Catalogue, Enrollments và Settings sử dụng. Một editor có thể mở cho Course A trong khi server gửi revision mới của chính A.

### Chuỗi thao tác cần xét

~~~text
T0  Global courses có [A(revision 1), B(revision 1)].
T1  Page instance P1 hover Course A.
T2  P1 mở menu của A.
T3  Page instance P2 nhập URL ?q=rxjs.
T4  P1 mở editor A và gõ draft title "Angular Nâng cao".
T5  Server chưa nhận Save; Enrollments đọc Course A.
T6  Server trả Course A revision 2, title="Angular 2027";
    P1 nhận bản mới qua refetch/realtime synchronization.
T7  P1 chưa Save; editor phát hiện conflict.
T8  P2 bấm Refresh hai lần với cùng query.
T9  P2 đóng/được destroy khi một GET đang pending.
T10 User ở P1 quyết định Cancel draft.
~~~

### Phần A — Phân loại từng field

Điền bảng:

| Field | Owner | Vòng đời | Chia sẻ giữa P1/P2? | Cần URL? |
| --- | --- | --- | --- | --- |
| `courses` | ? | ? | ? | ? |
| `courseLoading` | ? | ? | ? | ? |
| `searchQuery` | ? | ? | ? | ? |
| `openMenuId` | ? | ? | ? | ? |
| `hoveredId` | ? | ? | ? | ? |
| `focusedId` | ? | ? | ? | ? |
| `expandedIds` | ? | ? | ? | ? |
| `isEditDialogOpen` | ? | ? | ? | ? |
| `editDraftTitle` | ? | ? | ? | ? |
| `editTouched` | ? | ? | ? | ? |
| `editorConflict` | ? | ? | ? | ? |
| `preferenceLanguage` | ? | ? | ? | ? |

Đừng dựa vào kích thước field để chọn owner. Hãy nêu lý do dựa trên consumers/lifetime.

### Phần B — Tìm coupling sai

Đoạn selector:

~~~typescript
const selectVisibleCourses = createSelector(
  selectOverGlobalState,
  state => state.courses.filter(course =>
    course.title.toLowerCase().includes(
      state.searchQuery.toLowerCase()
    )
  )
);
~~~

Trả lời:

1. Vì sao `openMenuId`/`hoveredId` đổi có thể làm projector chạy lại?
2. Nếu thay bằng input selectors `courses` + `searchQuery`, chi phí nào được giảm?
3. Tại sao selector hẹp **chưa đủ** để chữa việc P1 và P2 dùng chung `openMenuId`?
4. `@for track course.id` giải quyết tầng nào? Có ngăn selector lọc lại không?
5. Khi title A đổi từ revision 1 → 2, comparator chỉ so Course ID có an toàn không?

### Phần C — Thiết kế data flow mới

Hãy vẽ sơ đồ với:

- NgRx Store giữ canonical Course entities và request result actions.
- P1/P2 mỗi instance có menu/expanded local Signals hoặc scoped SignalStore.
- `searchQuery` lấy từ URL khi cần bookmark; không tạo vòng đồng bộ hai chiều.
- Editor giữ typed `FormGroup`; có conflict policy khi revision mới xuất hiện.
- Save command mang `id/title/expectedRevision`; chỉ API success mới cập nhật canonical Course.
- Retry/Refresh là event riêng, không bị dedupe bởi snapshot query comparator.

### Phần D — Viết tests

1. **Two instances:** P1 mở menu A, P2 menu vẫn null; data canonical thì giống nhau.
2. **Global dispatch:** hover/menu ở P1 không phát global domain action.
3. **Route query:** back-forward thay query và derived result; không cần global query writable.
4. **Draft:** P1 gõ, Enrollments vẫn thấy title server-confirmed.
5. **Revision conflict:** server revision 2 đến khi P1 dirty, draft không bị overwrite, Save bị chặn hoặc yêu cầu xử lý conflict.
6. **Cancel:** editor đóng, canonical Course vẫn revision 2; draft revision 1 bị bỏ.
7. **Manual Refresh:** hai clicks với cùng query đều là intents hợp lệ theo policy.
8. **HTTP owner:** destroy P2 hủy GET subscription của P2; không hủy GET đang thuộc một owner độc lập khác.
9. **Global response:** request cũ về muộn không cập nhật canonical state.
10. **Performance:** chỉ menu đổi không khiến projector lọc list chạy lại.

### Phần E — Nhận diện lập luận sai

Đánh giá đúng/sai và giải thích:

~~~text
1. "State chỉ có một boolean thì chắc chắn phải local."
2. "Dùng OnPush thì global hover không bao giờ tạo việc dư."
3. "Selector hẹp rồi, nên không cần chuyển menuId về local."
4. "Global Store cho mọi state mới debug được."
5. "Dùng Reactive Form cho draft nghĩa là không cần NgRx nữa."
6. "SignalStore providedIn root vẫn là local vì tên là UIStore."
7. "Query cần URL thì nên giữ cả URL và global query writable
    rồi đồng bộ qua hai Effects."
8. "switchMap trong GET xử lý mọi callback cũ của SDK."
9. "Server Save trả 409 thì vẫn có thể giữ draft trong editor."
10."Hai page instances phải chia sẻ Course canonical, nhưng
    không nhất thiết chia sẻ menu đang mở."
~~~

### Phần F — Đánh giá refactor bằng số liệu

Một lượt đo **giả định**, cùng dataset và thao tác:

| Chỉ số | Trước | Sau |
| --- | ---: | ---: |
| Global UI micro-actions khi mở/đóng 20 menu | 20 | 0 |
| Canonical load/save actions | 3 | 3 |
| Filter projector runs do menu toggles | 20 | 0 |
| Local menu Signal updates | 0 | 20 |
| HTTP GET khi user bấm Refresh hai lần | 2 attempts | 2 attempts |
| DOM row recreated khi reorder (track ID) | 0 | 0 |

Phân tích: điều gì được cải thiện, điều gì **không cần giảm**, chỉ số nào chưa đủ để khẳng định trải nghiệm người dùng nhanh hơn, và tối ưu có bảo toàn correctness không?

## 37. Đáp án tự đối chiếu

### Phần A — State ownership

| Field | Owner đề xuất | Chia sẻ giữa P1/P2? | URL |
| --- | --- | --- | --- |
| `courses` | Shared canonical NgRx state hoặc data cache authoritative | Có | Không cần trực tiếp |
| `courseLoading/courseError` | Owner canonical load request; shared nếu thực sự là một request/data source | Theo owner data | Không |
| `searchQuery` | URL `q` và page projection | Mỗi URL/page context có query riêng | **Có** theo yêu cầu |
| `openMenuId` | Page local Signal | Không | Không |
| `hoveredId` | CSS `:hover` hoặc page local | Không | Không |
| `focusedId` | DOM/form/page local khi cần logic | Không | Không |
| `expandedIds` | Page local Signal/SignalStore | Không | Không |
| `isEditDialogOpen` | Page/dialog owner | Không mặc định | Không |
| `editDraftTitle` | Typed Reactive Form | Không | Không |
| `editTouched` | FormControl state | Không | Không |
| `editorConflict` | Editor local state | Không | Không |
| `preferenceLanguage` | Shared preference owner, global/feature config hoặc service | **Có** | Có thể URL nếu sản phẩm yêu cầu; đề chưa yêu cầu |

**Điểm cần phân biệt:** `courseLoading` chỉ nên global nếu request là **shared canonical load**. Nếu P1/P2 tự thực hiện query-specific HTTP độc lập, loading/error của từng query phải mang **instance/query key** hoặc được giữ local; đừng nhét chúng vào một boolean global chung.

### Phần B — Coupling và selector

`selectVisibleCourses` trong đề nhận **toàn bộ global feature state**. Khi menu/hover đổi, reducer tạo feature object mới, projector có thể lọc lại và trả array mới. Chỉ lấy `courses` và `searchQuery` làm input giúp projector không chạy vì menu thay đổi. Tuy nhiên, P1/P2 vẫn tranh cùng `openMenuId` nếu field ấy global, nên **phải sửa ownership** chứ không chỉ selector.

`@for track course.id` bảo vệ identity DOM row khi reorder; nó không ngăn projector lọc lại. Khi Course A cùng ID nhưng revision/title mới, comparator chỉ so ID **không an toàn** cho canonical entity hoặc view cần title/revision. Entity data phải cập nhật; template nên render title mới với row ID ổn định.

### Phần C — Luồng dữ liệu đúng

~~~mermaid
flowchart TD
    INPUT["P1/P2 query intent"]
    ROUTER["URL query params"]
    LOCAL["Local menu/expanded/selection"]
    FORM["Editor Reactive Form"]
    SAVE["Save Title intent + expectedRevision"]
    API["Backend validation + save"]
    STORE["Shared Course canonical Store"]
    DETAIL["Catalogue + Enrollments views"]
    INPUT --> ROUTER
    ROUTER --> DETAIL
    LOCAL --> DETAIL
    FORM --> SAVE --> API
    API -->|"confirmed outcome"| STORE
    STORE --> DETAIL
~~~

Trong sơ đồ, URL là canonical query; local UI state không cần route/store write; form draft chỉ đi tới API khi Submit; outcome authoritative mới ghi Course canonical. Nếu backend trả 409 conflict, editor giữ draft và hiển thị conflict policy — không tự ghi đè Course.

### Phần D — Timeline kết quả

| Mốc | Kết quả đúng |
| --- | --- |
| T0 | Course A/B có revision 1 canonical |
| T1 | Hover A chỉ ảnh hưởng P1 hoặc CSS |
| T2 | Menu A mở trong P1, P2 menu vẫn đóng |
| T3 | P2 URL `q=rxjs`, P1 query vẫn theo URL/context của P1 |
| T4 | Draft của P1 đổi, global Course A chưa đổi |
| T5 | Enrollments vẫn thấy Course A title revision 1 |
| T6 | P1 nhận Course A revision 2 từ server; P2/tab khác muốn thấy thay đổi phải refetch/subscribe theo chính sách |
| T7 | Editor P1 giữ dirty draft và hiển thị conflict |
| T8 | Hai Refresh clicks được nhận là intents; network policy có thể latest-only |
| T9 | Request do P2 widget/page sở hữu bị unsubscribe khi destroy; request của owner khác không bị hủy theo |
| T10 | P1 Cancel bỏ draft, canonical Course vẫn revision 2 |

**Lưu ý T8:** Hai user intents không bắt buộc tạo hai **requests hoàn tất**. Nếu `switchMap` latest-only cho GET, request đầu có thể bị cancel khi request sau bắt đầu. Nếu sản phẩm dedupe những refresh quá gần, đó là **command policy mới** cần được định nghĩa và test rõ, không tự suy ra từ query equality.

### Phần E — Đúng/sai

1. **Sai:** một cờ ngôn ngữ/authentication nhỏ vẫn có thể cần shared lifetime.
2. **Sai:** OnPush không xóa dependency rộng hoặc projector work; events/signals vẫn kích hoạt checks phù hợp.
3. **Sai:** selector hẹp chữa CPU computation, không tự chia tách menu state giữa P1/P2.
4. **Sai:** component Signals, Reactive Forms, scoped stores đều kiểm thử/quan sát được; DevTools là lợi ích nhưng không phải lý do globalize mọi event.
5. **Sai:** Form giữ draft, NgRx vẫn có thể giữ Course canonical và API outcome.
6. **Sai:** owner do DI scope quyết định, không phải tên `UIStore`.
7. **Sai:** tạo hai writable sources + sync hai chiều dễ echo loops. Chọn URL canonical và đọc projection.
8. **Sai:** `switchMap` quản lý inner subscriptions trong pipeline; Promise SDK callback ngoài pipeline cần guard.
9. **Đúng:** editor có thể giữ draft khi backend trả 409 và yêu cầu user resolve conflict.
10. **Đúng:** Course canonical shared, menu page-local độc lập.

### Phần F — Diễn giải số đo

Giảm 20 global micro-actions và 20 projector runs do menu là dấu hiệu dependency/CPU được cải thiện. **Ba canonical actions vẫn cần** vì nghiệp vụ dữ liệu không thay đổi; **20 local Signal updates vẫn hợp lý** vì người dùng thật sự mở/đóng menu 20 lần. **Hai GET attempts** có thể đúng vì có hai Refresh intents; kết quả cuối phụ thuộc cancellation/caching policy. Zero DOM nodes recreated ở cả hai cấu hình cho biết `track ID` vốn đã đúng, không phải điểm được tối ưu.

Số liệu vẫn chưa chứng minh toàn trang nhanh hơn: cần xem thời gian CPU, list size, layout/paint, interaction responsiveness và memory trên workload representative. Đồng thời phải test Save/Cancel, revision mới, URL/back-forward và hai instances: một tối ưu làm mất các yêu cầu ấy **không đạt**.

## 38. Câu hỏi tự đánh giá

### 1. Hai child components cần cùng `selectedId` thì có cần NgRx root Store?

Không nhất thiết. Nếu cả hai thuộc một page, page-provided SignalStore hoặc shared Signal trong facade là phù hợp. Nếu selection phải được đồng bộ giữa các route độc lập hoặc có deep-link requirement, owner có thể khác.

### 2. Global NgRx Store có phải nguyên nhân mọi component re-render?

Không. NgRx selectors, memoization, equality và Angular OnPush có thể giới hạn cập nhật. **Vấn đề anti-pattern** là scope/coupling sai, thường kết hợp selector input quá rộng hoặc redundant references gây tính toán thừa.

### 3. Vì sao FormControl dirty/touched không nên mặc định global?

Chúng mô tả trạng thái tương tác của **một form instance**, không phải sự thật domain. Global hóa dễ làm hai editors phụ thuộc nhau, giữ state lâu hơn dialog và hiển thị dữ liệu chưa Save ở nơi khác.

### 4. Nếu cần khôi phục draft qua reload thì có phải chuyển vào root NgRx?

Không bắt buộc. Cần một persistence owner với privacy, schema version, expiry, conflict policy. Có thể là backend draft API hoặc storage phù hợp. NgRx global trong RAM cũng không tự persist qua reload.

### 5. Một field `language='vi'` nên đặt ở đâu?

Nếu toàn ứng dụng cần cùng preference, shared/global owner là phù hợp dù field nhỏ. Nếu chỉ một preview widget thay locale tạm thời, local state có thể phù hợp.

### 6. Vì sao không chỉ dùng `distinctUntilChanged` cho tất cả actions UI?

Actions có thể biểu diễn **user intents**, như Refresh hai lần với cùng query. Lọc theo giá trị có thể bỏ lệnh hợp lệ. `distinctUntilChanged` phù hợp với stream giá trị mà các emissions liền kề tương đương về semantics.

### 7. Vì sao `SignalStore` được gọi là local không đồng nghĩa lifetime local?

`signalStore` có thể được cung cấp tại root, route hoặc component scope; **provider placement** quyết định instance/lifetime. Một store root cung cấp menu state vẫn có thể gây coupling tương tự global NgRx Store.

### 8. `@for track` và `OnPush` có giải quyết trường hợp hai page dùng chung menu không?

Không. Chúng liên quan DOM identity và change detection; không thay đổi việc cả hai page đang đọc **cùng global menuId**. Cần sửa ownership.

### 9. Khi Course revision mới tới mà editor dirty, giải pháp nào an toàn?

Giữ draft local, nhận biết revision conflict, đưa ra hành động rõ (merge/reload/discard/force save nếu được phép) và backend kiểm tra expectedRevision. Không âm thầm patch draft hay overwrite canonical entity.

### 10. Tại sao cần test hai component instances song song?

Vì test chỉ một instance khó phát hiện state bị chia sẻ nhầm qua singleton service/global field. Hai instances chứng minh input/query/menu/draft độc lập khi product yêu cầu, trong khi domain Course data vẫn chia sẻ có chủ đích.

## 39. Tài liệu tham khảo

- [Angular — Signals](https://angular.dev/guide/signals): `signal`, `computed`, dependencies, equality và effect.
- [Angular — LinkedSignal](https://angular.dev/guide/signals/linked-signal): state writable được liên kết theo source.
- [Angular — Dependency Injection](https://angular.dev/guide/di): provider scope, component và injector ownership.
- [Angular — Reactive Forms](https://angular.dev/guide/forms/reactive-forms): FormControl, FormGroup, dirty/touched và validation.
- [Angular — Router](https://angular.dev/guide/routing): route/query params và navigation state.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal`, `toObservable`, `takeUntilDestroyed`.
- [Angular — HTTP Testing](https://angular.dev/guide/http/testing): `HttpTestingController`, response/error/cancellation tests.
- [Angular — Control flow](https://angular.dev/guide/templates/control-flow): `@for track` và ổn định DOM identity.
- [NgRx — Store](https://ngrx.io/guide/store): quản lý shared state bằng Actions/Reducers/Selectors.
- [NgRx — Selectors](https://ngrx.io/guide/store/selectors): memoization và composition với input selectors hẹp.
- [NgRx — Effects](https://ngrx.io/guide/effects): side effects, action outcomes, lifecycle và error handling.
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store): `withState`, `withComputed`, `withMethods`, `patchState`.
- [RxJS — distinctUntilChanged](https://rxjs.dev/api/operators/distinctUntilChanged): equality cho các emissions liền kề.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap): latest-only inner subscription.
- [RxJS — shareReplay](https://rxjs.dev/api/operators/shareReplay): multicasting/replay theo source instance/lifetime.
- [OWASP — API Security](https://owasp.org/API-Security/): authorization và phạm vi dữ liệu; state ownership không thay security backend.

**Theo phiên bản:** Angular/NgRx APIs như `linkedSignal`, `signalStore`, `selectSignal` và standalone TestBed providers có khác biệt theo phiên bản dự án. Khi áp snippets vào repository thật, chọn bản Angular/NgRx/RxJS tương thích và cập nhật imports/registration/test utilities theo tài liệu phiên bản đó. Bài trình bày một **mô hình đào tạo**, không giả định cấu hình build hoặc schema backend cụ thể của dự án người học.

## Tổng kết

**Lưu mọi trạng thái nhỏ vào global store gây phụ thuộc rộng** là vấn đề **đặt sai ownership**, không đơn thuần là “NgRx chậm” hay “state nhỏ không được dùng global”. Course entities đã được server xác nhận có thể thuộc shared NgRx Store; nhưng query tạm, menu, hover, selection và FormControl dirty/touched thường nên ở component/feature scope, còn query cần deep link nên có URL làm nguồn canonical. **Selectors hẹp, immutable references và OnPush** giảm công việc tính toán/render nhưng không thay thế việc tách đúng state owner; **Signals/SignalStore local** giúp hai page instances độc lập, còn **Reactive Forms** giữ draft chưa Save khỏi làm bẩn canonical data. Với HTTP và async workflows, vẫn phải có request correlation, teardown, revision conflict và server authorization. Cách refactor bền vững là **phân loại field theo readers/writers/lifetime, chọn một nguồn sự thật, chuyển consumers từng bước, kiểm thử hai instances và Save/Cancel/URL, rồi đo lại hiệu năng mà không hy sinh tính đúng đắn**.
