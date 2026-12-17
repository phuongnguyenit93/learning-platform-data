# Luồng dispatch đến state mới và cập nhật consumer

## 1. Vấn đề: nhấn nút rồi dữ liệu trong Angular thay đổi ở đâu?

Một màn hình Angular hiển thị danh mục khóa học. Người dùng mở màn hình, nhập từ khóa `rxjs`, đánh dấu yêu thích một khóa học và bấm **Tải lại**. Dữ liệu danh mục được nhiều component sử dụng: danh sách, bộ đếm yêu thích và thanh trạng thái tải.

Nếu mọi component cùng sửa các biến riêng, một thao tác có thể cập nhật danh sách nhưng quên cập nhật bộ đếm. Nếu component gọi HTTP rồi tự ghi dữ liệu vào nhiều nơi, response đến muộn có thể ghi đè kết quả mới. Với **NgRx Store**, ta tổ chức các thay đổi thành một chuỗi dễ theo dõi:

```text
Người dùng click / HTTP trả kết quả
  → tạo Action mô tả sự kiện
  → store.dispatch(action)
  → Reducer tính state mới từ state cũ + action
  → Store phát trạng thái mới
  → Selector tính phần state consumer quan tâm
  → selectSignal / store.select(...).subscribe / AsyncPipe
  → Angular cập nhật view theo cơ chế change detection
```

Nếu cần gọi HTTP, một nhánh **Effects** lắng nghe action đã được reducer xử lý, thực hiện tác vụ bất đồng bộ và dispatch **action kết quả** quay về reducer. NgRx không biến `dispatch()` thành lời gọi HTTP “trả dữ liệu”; các action cùng những lượt state tiếp theo mới mô tả đầy đủ tiến trình.

Bài thuộc chương **NgRx Store** của module **ANGULAR_REACTIVE_PROGRAMMING**. Phạm vi module là tổ chức trạng thái và luồng sự kiện bằng Signals, RxJS và NgRx, phối hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy yêu cầu lỗi thời và kiểm thử chuyển đổi trạng thái. Tại đây, ta tập trung vào **từng ranh giới từ dispatch tới consumer**, không chỉ học tên API rời rạc.

**Mục tiêu học tập:**

1. Phân biệt event/action, reducer, state, selector, consumer và Effect.
2. Theo dõi chính xác thứ tự action → reducer → state mới → selector → view; phân biệt cập nhật store với render DOM.
3. Viết feature `createActionGroup`, `createReducer`, `createFeature`, `createSelector` và đăng ký `provideStore`/`provideState`.
4. So sánh `store.select(...)`, `store.selectSignal(...)` và `toSignal(...)`; hiểu nguyên tắc tránh subscription thừa.
5. Giải thích tính bất biến (*immutability*), memoization, equality và vì sao một action không nhất thiết làm mọi consumer nhận giá trị mới.
6. Nối tác vụ HTTP qua Effects, xử lý lỗi trong inner RxJS và làm rõ khi nào có state `loading`/`ready`/`failed`.
7. Kiểm thử reducer, selector, Store, component và Effects mà không phụ thuộc thời gian mạng ngẫu nhiên.
8. Chẩn đoán các lỗi phổ biến: mutate state, gọi HTTP trong reducer, dispatch vòng lặp, action bị bỏ quên và response cũ.

## 2. NgRx Store quản lý loại state nào?

NgRx Store là một **container trạng thái được quản lý bằng action và reducer**. Nó phù hợp khi nhiều phần của ứng dụng cần dùng hoặc cập nhật cùng một tập dữ liệu và phải giữ quy tắc cập nhật thống nhất.

| Thành phần | Nhiệm vụ chính | Không nên làm |
| --- | --- | --- |
| **Action** | Mô tả một sự kiện đã xảy ra hoặc một ý định cần xử lý. | Mang toàn bộ service/callback/Promise không serializable. |
| **Reducer** | Hàm thuần `(state, action) => newState`. | Gọi HTTP, điều hướng, ghi storage hoặc sửa trực tiếp state cũ. |
| **Store** | Giữ state hiện hành, nhận dispatch và cung cấp luồng chọn state. | Là nơi tùy ý ghi đè state ngoài reducer. |
| **Selector** | Chọn, kết hợp và dẫn xuất state cho consumer; thường được memoize. | Gọi API, ghi biến global hoặc sửa state. |
| **Effect** | Lắng nghe action, thực hiện tác vụ ngoài như HTTP, rồi phát action kết quả. | Sửa trực tiếp state Store hoặc biến lỗi một request thành việc kết thúc toàn bộ effect. |
| **Consumer** | Component/service đọc selector và phát action từ sự kiện. | Tự duy trì bản sao có thể ghi của cùng dữ liệu nghiệp vụ khi không cần. |

Các trường tạm thời như hover, trạng thái một dropdown hoặc nội dung chưa submit thường phù hợp hơn với **Signals cục bộ**, `ComponentStore` hoặc NgRx `SignalStore` được cung cấp theo scope thích hợp. Không cần đưa mọi `isOpen` lên global Store chỉ vì ứng dụng đã cài NgRx.

Ngược lại, danh sách khóa học chia sẻ giữa nhiều màn hình, trạng thái tải của dữ liệu chung, bộ lọc áp dụng hoặc danh sách yêu thích có nhiều consumer là những ứng viên hợp lý cho một feature Store nếu đội ngũ chọn kiến trúc ấy.

### Store, SignalStore và ComponentStore không phải cùng một API

- `@ngrx/store` có `dispatch`, action, reducer và selector.
- `@ngrx/signals` có `signalStore`/`withState`/`withMethods` cho mô hình API dựa trên Signals.
- `@ngrx/component-store` có các phương thức updater/select/effect cho state theo scope service/component.

Không tự áp dụng ví dụ `store.dispatch(...)` từ `@ngrx/store` vào một `SignalStore` như thể đó là một API đồng nhất. Bài này làm việc với **NgRx Store truyền thống**, đồng thời chỉ rõ cách Angular Signals có thể **tiêu thụ** Store.

## 3. Vòng đời chính xác của một action

Tài liệu chính thức NgRx nêu rõ: **action được reducer xử lý trước khi được Effects xử lý**. Với một thao tác tải danh sách, luồng logic như sau:

```mermaid
sequenceDiagram
    participant C as Component
    participant ST as Store
    participant R as Reducer
    participant SEL as Selector
    participant V as Consumer / Angular View
    participant E as Effects
    participant API as Catalog API
    C->>ST: dispatch(entered())
    ST->>R: reduce(currentState, entered)
    R-->>ST: state.status = loading
    ST->>SEL: state đã thay đổi
    SEL-->>V: status = loading
    ST->>E: action entered đã được reduce
    E->>API: GET /api/courses
    API-->>E: [C01, C02, C03]
    E->>ST: dispatch(loadSucceeded(...))
    ST->>R: reduce(state, loadSucceeded)
    R-->>ST: courses = [...], status = ready
    ST->>SEL: state mới
    SEL-->>V: khóa học, bộ đếm, trạng thái ready
```

**Lưu ý về thời gian:** Reducer là hàm tính state mới **đồng bộ** mỗi khi action được xử lý, nhưng điều đó **không** có nghĩa `dispatch()` là một Promise chờ HTTP, hoặc DOM chắc chắn đã được paint trước khi `dispatch()` trả về. State notification, RxJS scheduling và Angular change detection/render thuộc các cơ chế khác nhau. Để kiểm tra view, dùng `fixture.detectChanges()`/cơ chế ổn định của test runner thay vì giả định DOM cập nhật ngay tại dòng `dispatch`.

### Không phải action nào cũng sinh state khác

Nếu reducer không xử lý loại action ấy hoặc nó trả lại **cùng reference state** vì đây là thao tác không đổi, một consumer có thể **không nhận emission mới**. Selector cũng có thể tính ra cùng giá trị, nên một action đã dispatch không tương đương “mọi selector đều phát giá trị mới”.

### Effects không “đi trước reducer” trong flow thường

Một Effect lắng nghe `entered` sẽ thấy action đó **sau khi reducer đã áp dụng `loading`**. Kết quả API ở thời điểm về sau trở thành **action mới**, và action ấy cũng được reducer áp dụng trước khi các Effects khác nhận nó. Đây là mô hình hành vi quan trọng để giải thích loading, lỗi, đồng bộ hóa dữ liệu và logging.

## 4. Một ví dụ xuyên suốt: danh mục khóa học

Màn hình của bài có ba khóa học sau khi tải thành công:

| ID | Tên khóa học | Danh mục |
| --- | --- | --- |
| C01 | Angular Signals | `frontend` |
| C02 | RxJS Thực hành | `frontend` |
| C03 | NestJS API | `backend` |

**Hợp đồng ví dụ:**

1. Lúc khởi động, state có danh sách rỗng, query rỗng, yêu thích rỗng, `status='idle'`.
2. Mở màn hình phát `entered`. Reducer ngay trong lượt xử lý action đưa `status='loading'`; Effect bắt đầu GET toàn bộ danh mục.
3. GET thành công phát `loadSucceeded({courses})`; reducer lưu danh sách và chuyển `status='ready'`.
4. Nhập từ khóa `angular` chỉ thay `query` trong Store; danh sách hiển thị được **selector lọc cục bộ**. Đây **không phải** trigger GET mới.
5. Nhấn yêu thích C01 phát `favoriteToggled({courseId:'C01'})`; reducer cập nhật `favoriteIds` bất biến. Không gọi server trong ví dụ; đây là yêu thích **chỉ nằm trong phiên ứng dụng**, không có cam kết lưu bền.
6. Nhập từ khóa `rxjs` chỉ đổi danh sách hiển thị sang C02; yêu thích C01 vẫn tồn tại trong Store.
7. Bấm Tải lại phát `retryClicked`; state chuyển `loading`, Effect GET lại. Nếu server trả danh sách mới, chỉ giữ favorite IDs **còn tồn tại trong toàn bộ danh mục mới** theo hợp đồng ví dụ.
8. GET lỗi đưa state thành `failed` với message an toàn; người dùng có thể retry sau đó.

Tách **query lọc cục bộ** khỏi **lượt GET tải danh mục** là một lựa chọn có chủ đích. Nếu API tìm kiếm server theo query, luồng action và Effect sẽ khác; ta thảo luận ở phần sau, không trộn hai hợp đồng.

### Bảng state theo từng sự kiện

| Mốc | Action gần nhất | `status` | `query` | Danh sách đang thấy | Yêu thích |
| --- | --- | --- | --- | --- | --- |
| S0 | Khởi tạo | idle | `''` | Chưa tải | [] |
| S1 | `entered` | loading | `''` | Đang tải | [] |
| S2 | `loadSucceeded(C01,C02,C03)` | ready | `''` | C01, C02, C03 | [] |
| S3 | `queryChanged('angular')` | ready | `angular` | C01 | [] |
| S4 | `favoriteToggled('C01')` | ready | `angular` | C01 | [C01] |
| S5 | `queryChanged('rxjs')` | ready | `rxjs` | C02 | [C01] |
| S6 | `retryClicked` | loading | `rxjs` | Loading theo chính sách UI | [C01] |
| S7 | `loadSucceeded(C02,C03)` | ready | `rxjs` | C02 | [] theo chính sách reconcile |

Ở S6, reducer vẫn giữ `courses` cũ, nhưng UI có thể chọn **ẩn danh sách khi loading**, hoặc hiện dữ liệu cũ có nhãn “đang cập nhật”. Không được lẫn dữ liệu stale với kết quả mới đã xác nhận.

## 5. Định nghĩa model và state có kiểu

Chúng ta giữ một **feature state** duy nhất cho các trường liên quan. Các field mô tả trạng thái nguồn; danh sách lọc và bộ đếm sẽ là **derived data của selector**, không lưu thêm bản sao:

```ts
// catalog.model.ts
export type CourseCategory = 'frontend' | 'backend';

export interface Course {
  readonly id: string;
  readonly title: string;
  readonly category: CourseCategory;
}

export type CatalogStatus = 'idle' | 'loading' | 'ready' | 'failed';

export interface CatalogState {
  readonly courses: readonly Course[];
  readonly query: string;
  readonly favoriteIds: readonly string[];
  readonly status: CatalogStatus;
  readonly error: string | null;
}

export const initialCatalogState: CatalogState = {
  courses: [],
  query: '',
  favoriteIds: [],
  status: 'idle',
  error: null,
};

export const SAMPLE_COURSES: readonly Course[] = [
  { id: 'C01', title: 'Angular Signals', category: 'frontend' },
  { id: 'C02', title: 'RxJS Thực hành', category: 'frontend' },
  { id: 'C03', title: 'NestJS API', category: 'backend' },
];
```

**Những bất biến cần giữ:**

- `status` là một trong bốn giá trị hợp lệ.
- `query` được trim theo chính sách ví dụ; query giống nhau sau chuẩn hóa **không bắt buộc** tạo state mới.
- `favoriteIds` không chứa ID trùng và mỗi ID phải tồn tại trong `courses` hiện hành.
- `error` là `null` khi bắt đầu tải mới hoặc tải thành công; lỗi kỹ thuật thô không được đưa thẳng vào template.
- `courses`, `favoriteIds` và state object không bị mutate bởi reducer.

Một state typed không tự động bảo đảm runtime input từ API là hợp lệ. Tại ranh giới HTTP, app production phải validate/sanitize dữ liệu nếu cần; demo giả định GET trả `Course[]` hợp lệ và ID duy nhất.

### Vì sao không giữ thêm `visibleCourses` trong state?

Nếu vừa lưu `courses` và `visibleCourses` dưới dạng hai mảng có thể ghi, hành động `queryChanged` hoặc `loadSucceeded` phải nhớ cập nhật cả hai. Một đường code quên đồng bộ sẽ tạo state trái nhau. Selector `selectVisibleCourses` sẽ tính nó từ `courses` và `query`, làm nguồn sự thật rõ ràng hơn.

## 6. Định nghĩa Action: sự kiện có tên và payload rõ nghĩa

Action gồm `type` duy nhất và payload có kiểu nếu cần. NgRx `createActionGroup` giúp tổ chức sự kiện theo nguồn phát:

```ts
// catalog.actions.ts
import {
  createActionGroup,
  emptyProps,
  props,
} from '@ngrx/store';
import type { Course } from './catalog.model';

export const CatalogPageActions = createActionGroup({
  source: 'Catalog Page',
  events: {
    Entered: emptyProps(),
    'Query Changed': props<{ query: string }>(),
    'Favorite Toggled': props<{ courseId: string }>(),
    'Retry Clicked': emptyProps(),
  },
});

export const CatalogApiActions = createActionGroup({
  source: 'Catalog API',
  events: {
    'Load Succeeded': props<{ courses: readonly Course[] }>(),
    'Load Failed': props<{ message: string }>(),
  },
});
```

Những action creator được tạo tương ứng:

```ts
CatalogPageActions.entered();
CatalogPageActions.queryChanged({ query: 'rxjs' });
CatalogPageActions.favoriteToggled({ courseId: 'C01' });
CatalogPageActions.retryClicked();

CatalogApiActions.loadSucceeded({ courses: SAMPLE_COURSES });
CatalogApiActions.loadFailed({ message: 'Không thể tải danh mục.' });
```

Hai dòng dùng `SAMPLE_COURSES` là minh họa trong module đã import dữ liệu mẫu. NgRx tạo `type` dạng có nguồn, ví dụ `[Catalog Page] Query Changed` và `[Catalog API] Load Succeeded`, giúp DevTools và log chỉ ra action bắt nguồn từ UI hay HTTP adapter.

**Tại sao tách PageActions và ApiActions?**

- `entered` nghĩa là người dùng vào màn hình; reducer có thể chuyển sang loading, Effect có thể bắt đầu GET.
- `loadSucceeded` nghĩa là dữ liệu đã thực sự được API trả về, nên reducer có thể cập nhật `courses`.
- Component **không** nên tự dispatch `loadSucceeded` để “giả tải xong” trước khi có response.
- Action không phải lời gọi RPC trả Promise. `store.dispatch(CatalogPageActions.entered())` không trả `Course[]` và không đợi HTTP.

**Quy tắc đặt tên:** dùng action mô tả sự kiện và nguồn, tránh tên mơ hồ như `setEverything`, `refreshState` hoặc hai sự kiện khác nhau dùng cùng `type`. Không nhét `Subject`, `HttpClient` hay callback vào payload khi state/log cần serializable.

## 7. Reducer: từ state cũ + action tới state mới

`createReducer` cùng `on(...)` mô tả những loại action thay đổi feature state. Đây là **hàm thuần**, không biết DOM, không gọi HTTP và không tự phát action.

```ts
// catalog.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  initialCatalogState,
} from './catalog.model';
import type { CatalogState } from './catalog.model';
import {
  CatalogPageActions,
  CatalogApiActions,
} from './catalog.actions';

export const catalogReducer = createReducer(
  initialCatalogState,

  on(
    CatalogPageActions.entered,
    CatalogPageActions.retryClicked,
    (state): CatalogState => ({
      ...state,
      status: 'loading',
      error: null,
    }),
  ),

  on(CatalogPageActions.queryChanged,
    (state, { query }): CatalogState => {
      const normalized = query.trim();
      // Không làm state thay đổi nếu ý nghĩa query không đổi.
      return normalized === state.query
        ? state
        : { ...state, query: normalized };
    },
  ),

  on(CatalogPageActions.favoriteToggled,
    (state, { courseId }): CatalogState => {
      if (!state.courses.some(course => course.id === courseId)) {
        return state; // ID không tồn tại: không thay đổi state.
      }

      const wasFavorite = state.favoriteIds.includes(courseId);
      const favoriteIds = wasFavorite
        ? state.favoriteIds.filter(id => id !== courseId)
        : [...state.favoriteIds, courseId];

      return { ...state, favoriteIds };
    },
  ),

  on(CatalogApiActions.loadSucceeded,
    (state, { courses }): CatalogState => {
      const validIds = new Set(courses.map(course => course.id));
      return {
        ...state,
        courses: [...courses],
        favoriteIds: state.favoriteIds.filter(id => validIds.has(id)),
        status: 'ready',
        error: null,
      };
    },
  ),

  on(CatalogApiActions.loadFailed,
    (state, { message }): CatalogState => ({
      ...state,
      status: 'failed',
      error: message,
    }),
  ),
);
```

### Phân tích từng transition

**`entered` / `retryClicked`:** chỉ đặt `loading` và xóa lỗi cũ. Chưa có response nên **không** tự tạo `courses: []` để giả là server vừa trả mảng rỗng. Nếu UX muốn ẩn dữ liệu cũ trong loading, template xử lý bằng `status`.

**`queryChanged`:** chuẩn hóa query; nếu trùng với giá trị cũ, trả **cùng object `state`**. Điều này có ý nghĩa đối với equality, memoization và việc tránh consumer nhận dữ liệu giống nhau không cần thiết.

**`favoriteToggled`:** xác minh khóa học tồn tại. Nếu click ID không hợp lệ, trả state cũ. Nếu ID hợp lệ, tạo mảng `favoriteIds` mới bằng `filter` hoặc spread, không dùng `push/splice` lên mảng cũ.

**`loadSucceeded`:** nhận danh sách thực từ API, tạo bản sao mảng và reconcile favorite IDs. Do nguồn trả **toàn bộ danh mục**, favorite không còn trong danh sách mới bị xóa. Nếu API chỉ trả **một trang**, không áp dụng quy tắc prune này vì ID không ở trang hiện tại vẫn có thể hợp lệ.

**`loadFailed`:** giữ dữ liệu cũ để có thể áp dụng chính sách hiển thị stale data, nhưng đánh dấu failed với thông báo an toàn. Tầng UI quyết định hiển thị thông báo hay cho phép retry; không được coi `status='failed'` là thành công chỉ vì mảng cũ không rỗng.

### Reducer không được mutate

```ts
// Sai: cùng reference state và mảng bị thay đổi âm thầm.
on(CatalogPageActions.favoriteToggled, (state, { courseId }) => {
  (state.favoriteIds as string[]).push(courseId);
  return state;
});

// Đúng: tạo state object và mảng favoriteIds mới.
on(CatalogPageActions.favoriteToggled, (state, { courseId }) => ({
  ...state,
  favoriteIds: [...state.favoriteIds, courseId],
}));
```

Hai đoạn là ví dụ tách rời về **immutability**, không phải reducer thay thế hoàn chỉnh: bản “đúng” rút gọn chưa kiểm tra ID trùng hoặc ID không tồn tại. Hãy sử dụng reducer đầy đủ ở trên cho toàn bộ hợp đồng nghiệp vụ.

**Tại sao mutation nguy hiểm?** `createSelector` ghi nhớ kết quả theo các input, và `store.select`/Signal có cơ chế equality. Nếu ta sửa nội dung mảng cũ mà giữ cùng reference, selector có thể không tính lại hoặc consumer có thể không nhận update dù dữ liệu đã bị sửa. Ngay cả khi một nơi vẫn tình cờ re-render, tính đúng đắn của app không còn dự đoán được.

## 8. `createFeature` và selector: consumer không cần biết toàn bộ Store

Feature state được gắn vào Store dưới một key tên `catalog`. `createFeature` kết nối tên feature với reducer và tạo **một số selector cơ bản** cho các field trong state:

```ts
// catalog.selectors.ts
import { createFeature, createSelector } from '@ngrx/store';
import { catalogReducer } from './catalog.reducer';
import type { Course, CatalogStatus } from './catalog.model';

export const catalogFeature = createFeature({
  name: 'catalog',
  reducer: catalogReducer,
});

// NgRx tạo các selector dựa trên tên field của feature state:
// catalogFeature.selectCatalogState
// catalogFeature.selectCourses
// catalogFeature.selectQuery
// catalogFeature.selectFavoriteIds
// catalogFeature.selectStatus
// catalogFeature.selectError

export const selectVisibleCourses = createSelector(
  catalogFeature.selectCourses,
  catalogFeature.selectQuery,
  (courses, query): readonly Course[] => {
    const normalized = query.toLocaleLowerCase('vi');
    if (!normalized) return courses; // Giữ reference nếu không lọc.
    return courses.filter(course =>
      course.title.toLocaleLowerCase('vi').includes(normalized),
    );
  },
);

export const selectFavoriteCount = createSelector(
  catalogFeature.selectFavoriteIds,
  favoriteIds => favoriteIds.length,
);

export interface CatalogVm {
  readonly courses: readonly Course[];
  readonly favoriteIds: readonly string[];
  readonly favoriteCount: number;
  readonly status: CatalogStatus;
  readonly error: string | null;
}

export const selectCatalogVm = createSelector(
  selectVisibleCourses,
  catalogFeature.selectFavoriteIds,
  catalogFeature.selectStatus,
  catalogFeature.selectError,
  (courses, favoriteIds, status, error): CatalogVm => ({
    courses,
    favoriteIds,
    favoriteCount: favoriteIds.length,
    status,
    error,
  }),
);
```

### Selector không phải subscription

`createSelector` tạo một hàm chọn/lập luận từ state; bản thân nó **không** gọi HTTP, không mở subscription và không tự render DOM. Consumer mới quyết định sử dụng selector như thế nào:

```ts
// Trả Observable cho RxJS / AsyncPipe.
const visibleCourses$ = store.select(selectVisibleCourses);

// Trả Angular Signal cho template/computed.
const visibleCourses = store.selectSignal(selectVisibleCourses);
```

Hai dòng minh họa trong ngữ cảnh đã có `store: Store`, không phải một standalone module đầy đủ.

### Memoization khác với “không bao giờ tính lại”

`createSelector` thường ghi nhớ kết quả projectors dựa trên các input selector và cách so sánh tương ứng. Nếu `courses` và `query` **không đổi reference/giá trị**, projector lọc danh sách có thể dùng lại kết quả. Nếu `favoriteIds` thay đổi mà `courses`/`query` giữ nguyên, `selectVisibleCourses` không cần lọc lại danh mục nhưng `selectCatalogVm` phải cập nhật vì badge yêu thích thay đổi.

Ngược lại, nếu reducer luôn tạo `[...courses]` dù dữ liệu thực tế giống hệt, reference thay đổi có thể khiến selector tính lại và VM tạo object mới. Memoization **giảm** công việc không cần thiết, không tự phát hiện mọi mảng mới có nội dung tương đương.

### `selectFavoriteCount` và `selectCatalogVm` không phải hai nguồn dữ liệu

Cả hai đều **dẫn xuất từ `favoriteIds` trong feature**. Nếu badge chỉ cần một con số, nó nên chọn `selectFavoriteCount`, không subscribe cả danh sách khóa học và filter rồi tự đếm. Phân tách selector đúng granularity giúp giảm coupling giữa consumer và những field không liên quan.

## 9. Đăng ký Store, feature và Effects ở Angular standalone

Trong Angular hiện đại, ta có thể đăng ký root Store bằng `provideStore` và thêm feature bằng `provideState`. Effects sẽ được đăng ký bằng `provideEffects` sau khi định nghĩa ở phần 13.

```ts
// app.config.ts
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore, provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { catalogFeature } from './catalog.selectors';
import { loadCourses } from './catalog.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore(),                   // Root container.
    provideState(catalogFeature),     // Feature key: 'catalog'.
    provideEffects({ loadCourses }),  // Functional effect được đăng ký rõ.
  ],
};
```

**Điểm quan trọng:**

- `provideStore()` tạo root Store. `provideState(catalogFeature)` đăng ký reducer cho key `catalog`.
- Không đăng ký cùng reducer/feature lặp ở hai nơi không có mục đích rõ; khi thiết kế lazy feature, xem xét vòng đời route và provider scope.
- Nếu `catalogFeature.selectCourses` được dùng trước khi feature thực sự được đăng ký, consumer có thể thấy state thiếu hoặc ứng dụng lỗi tùy cách khởi tạo/typing. Đặt provider đúng scope và test đường đi khởi tạo.
- Mã ví dụ giả định đã cài các package NgRx tương thích với Angular và RxJS của ứng dụng; đừng trộn API từ nhiều phiên bản. Tài liệu NgRx v22 minh họa các phương thức `provideStore`, `provideState`, `provideEffects`, `createFeature` và `selectSignal`.

### Root store và feature provider

Với ứng dụng nhỏ, `provideStore({ catalog: catalogReducer })` cũng có thể đăng ký reducer trực tiếp tại root; khi đó không nhất thiết gọi `provideState`. **Không dùng cả hai cách cho cùng key `catalog`.** Mẫu trong bài chọn `provideStore()` + `provideState(catalogFeature)` để nhấn mạnh ranh giới feature.

Trong dự án lớn, feature có thể được cung cấp ở routes lazy loaded:

```ts
// Ví dụ thay thế cách đăng ký feature root, không dùng đồng thời.
const routes: Routes = [
  {
    path: 'catalog',
    component: CatalogPageComponent,
    providers: [
      provideState(catalogFeature),
      provideEffects({ loadCourses }),
    ],
  },
];
```

Đoạn minh họa giả định `Routes`, `CatalogPageComponent`, `catalogFeature` và `catalogEffects` đã import; không phải cấu hình kết hợp với phiên bản root ở trên. Quyết định đặt providers ở root hay route tùy **phạm vi sử dụng dữ liệu và vòng đời feature**, không đơn thuần để giảm số dòng code.

## 10. Consumer thứ nhất: Angular Signals với `store.selectSignal`

Một component danh mục có thể sử dụng Signal được Store cung cấp trực tiếp. Template đọc `vm()`, còn handler phát action:

```ts
// catalog-page.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
  OnInit,
} from '@angular/core';
import { Store } from '@ngrx/store';
import { CatalogPageActions } from './catalog.actions';
import {
  catalogFeature,
  selectCatalogVm,
} from './catalog.selectors';

@Component({
  selector: 'app-catalog-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h1>Danh mục khóa học</h1>

    <label for="catalog-query">Tìm kiếm</label>
    <input
      id="catalog-query"
      type="search"
      [value]="query()"
      (change)="changeQuery($event)"
    />

    <p id="favorite-count">Yêu thích: {{ vm().favoriteCount }}</p>

    @if (vm(); as view) {
      @switch (view.status) {
        @case ('idle') {
          <p>Chưa mở danh mục.</p>
        }
        @case ('loading') {
          <p role="status">Đang tải danh mục...</p>
        }
        @case ('failed') {
          <p role="alert">{{ view.error }}</p>
          <button
            type="button"
            id="retry-button"
            (click)="retry()"
          >Thử lại</button>
        }
        @case ('ready') {
          @if (view.courses.length === 0) {
            <p>Không có khóa học phù hợp.</p>
          } @else {
            <ul>
              @for (course of view.courses; track course.id) {
                <li>
                  {{ course.title }}
                  <button
                    type="button"
                    [attr.data-course-id]="course.id"
                    [attr.aria-pressed]="
                      view.favoriteIds.includes(course.id)
                    "
                    (click)="toggleFavorite(course.id)"
                  >
                    {{
                      view.favoriteIds.includes(course.id)
                        ? 'Bỏ yêu thích'
                        : 'Yêu thích'
                    }}
                  </button>
                </li>
              }
            </ul>
          }
          <button
            type="button"
            id="reload-button"
            (click)="retry()"
          >Tải lại danh mục</button>
        }
      }
    }
  `,
})
export class CatalogPageComponent implements OnInit {
  private readonly store = inject(Store);

  readonly query = this.store.selectSignal(catalogFeature.selectQuery);
  readonly vm = this.store.selectSignal(selectCatalogVm);

  ngOnInit(): void {
    this.store.dispatch(CatalogPageActions.entered());
  }

  changeQuery(event: Event): void {
    const value = (event.target as HTMLInputElement).value;
    this.store.dispatch(CatalogPageActions.queryChanged({ query: value }));
  }

  toggleFavorite(courseId: string): void {
    this.store.dispatch(CatalogPageActions.favoriteToggled({ courseId }));
  }

  retry(): void {
    this.store.dispatch(CatalogPageActions.retryClicked());
  }
}
```

### Cơ chế cập nhật từ consumer nhìn vào

1. Component được tạo và `ngOnInit()` dispatch `entered`.
2. Reducer chuyển state sang `loading`.
3. `store.selectSignal(selectCatalogVm)` cung cấp Signal phản ánh selector; khi giá trị được chọn thay đổi, Angular biết nơi template đọc Signal cần được kiểm tra lại theo cơ chế Signals/OnPush.
4. API hoàn tất; Effect dispatch `loadSucceeded`, reducer đặt `status='ready'` và `courses` mới.
5. Selector xây VM `ready`, template render danh sách.
6. Người dùng hoàn tất chỉnh query (sự kiện `change` khi giá trị input được chốt): reducer đổi `query`; selector lọc danh sách mới mà **không cần gửi GET**.
7. Click favorite: reducer đổi `favoriteIds`; VM đổi nút `aria-pressed` và bộ đếm, nhưng input của `selectVisibleCourses` vẫn giống như trước.

**Không cần tự gọi `markForCheck()` chỉ vì template đã đọc một Signal hợp lệ.** Angular xử lý tín hiệu theo cơ chế change detection; tuy nhiên cập nhật view thực tế phụ thuộc thời điểm Angular chạy kiểm tra, không khẳng định DOM đã thay đổi trong cùng một stack với `dispatch`.

**Vì sao template dùng `(change)` thay vì `(input)`?** Reducer ví dụ lưu query đã `trim()`. Nếu dispatch/trim lại sau **mỗi phím gõ**, dấu cách cuối tạm thời có thể bị xóa khỏi input trước khi người dùng gõ tiếp từ thứ hai. Sự kiện `change` chốt giá trị khi người dùng hoàn tất chỉnh sửa (thường lúc blur); lúc ấy chuẩn hóa mới hợp lý. Nếu sản phẩm cần lọc theo **từng phím**, hãy giữ bản nháp trong `FormControl`/Signal cục bộ, áp dụng debounce hoặc filter trên bản nháp mà **không ghi đè input từ chuỗi đã trim**; dispatch action với query đã commit theo chính sách UX.

### Có nên dùng `computed` nữa không?

Có thể dẫn xuất thêm thông tin UI chỉ từ Signal của Store:

```ts
import { computed } from '@angular/core';

// Trong component đã có vm Signal:
readonly hasResults = computed(
  () => this.vm().status === 'ready' && this.vm().courses.length > 0,
);
```

Không dùng `computed` để dispatch action hoặc gọi HTTP. Những phép biến đổi thuần có thể nằm ở selector nếu được nhiều consumer dùng chung, hoặc ở `computed` của component nếu chỉ là trình bày cục bộ. Tránh giữ cả một WritableSignal `courses` và một selector `courses` rồi tự đồng bộ thủ công hai phía.

## 11. Consumer thứ hai: `store.select` + `AsyncPipe`

Không phải component nào cũng phải dùng Signal. Với codebase RxJS hoặc khi cần ghép/điều phối các luồng, `store.select(selector)` trả Observable. `AsyncPipe` subscribe và tự dọn theo view:

```ts
// favorite-badge.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { Store } from '@ngrx/store';
import { selectFavoriteCount } from './catalog.selectors';

@Component({
  selector: 'app-favorite-badge',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <span aria-label="Số khóa học yêu thích">
      Yêu thích: {{ count$ | async }}
    </span>
  `,
})
export class FavoriteBadgeComponent {
  private readonly store = inject(Store);
  readonly count$ = this.store.select(selectFavoriteCount);
}
```

Một action `queryChanged` không làm `favoriteIds` thay đổi, nên `selectFavoriteCount` vẫn là cùng con số. Consumer badge không cần biết danh sách filtered hay query hiện tại. Khi `favoriteToggled(C01)` làm count từ 0 lên 1, `AsyncPipe` nhận emission mới và Angular cập nhật view.

### So sánh ba cách tiêu thụ selector

| Cách | Trả về | Vòng đời | Khi nào dùng |
| --- | --- | --- | --- |
| `store.select(selector)` | `Observable<T>` | Consumer subscribe; `AsyncPipe` dọn giúp. | RxJS pipelines, template async, kết hợp nhiều Observable. |
| `store.selectSignal(selector)` | `Signal<T>` | Signal gắn với Store/Angular; không cần component tự mở subscription Observable. | Template Signals, `computed` thuần, OnPush. |
| `toSignal(store.select(selector))` | `Signal<T>` từ Observable | `toSignal` subscribe ngay và mặc định dọn theo injection context. | Khi cần chuyển **một Observable khác** sang Signal hoặc có pipeline bổ sung; không cần nếu `selectSignal` đã đủ. |

Với một Store selector đơn giản, `store.selectSignal(selector)` thường trực tiếp hơn `toSignal(store.select(selector))`. Nếu dùng `toSignal`, tạo **một** Signal rồi tái sử dụng; gọi nó nhiều lần lên cùng Observable có thể tạo nhiều subscription không cần thiết.

**Phân biệt `selectSignal` với WritableSignal:** component chỉ **đọc** Signal được chọn. Muốn sửa Store, phải dispatch action để reducer tính state mới; không gọi `vm.set(...)` vì đó không phải API ghi state của NgRx.

## 12. Theo dõi state và consumer qua từng dispatch

Giả sử API đã trả ba khóa học `SAMPLE_COURSES`. Lấy hai consumer:

- **Màn hình danh mục** đọc `selectCatalogVm`, cần query, danh sách nhìn thấy, yêu thích, status và error.
- **Badge** chỉ đọc `selectFavoriteCount`, cần một số nguyên.

Ta theo dõi các hành động:

```text
S2: courses = [C01, C02, C03], query="", favoriteIds=[]

dispatch(queryChanged({query:"angular"}))
  reducer: query = "angular", giữ courses/favoriteIds reference
  selectVisibleCourses: [C01]
  selectCatalogVm: thay đổi do visible courses thay đổi
  selectFavoriteCount: vẫn 0, không cần emission mới

dispatch(favoriteToggled({courseId:"C01"}))
  reducer: favoriteIds = ["C01"], tạo mảng mới
  selectVisibleCourses: đầu vào courses/query không đổi
  selectCatalogVm: favoriteCount = 1, nút C01 được đánh dấu
  selectFavoriteCount: 0 -> 1

dispatch(queryChanged({query:"rxjs"}))
  reducer: query = "rxjs"
  selectVisibleCourses: [C02]
  selectCatalogVm: danh sách đổi
  selectFavoriteCount: vẫn 1

dispatch(queryChanged({query:" rxjs "}))
  reducer: trim thành "rxjs", trả CÙNG state reference
  selectors: kết quả không đổi
  consumers: không có dữ liệu mới cần render do action này
```

### Tại sao Store có thể nhận action nhưng badge không cập nhật?

Vì **action stream không phải state stream cho từng consumer**. Action `queryChanged` vẫn được dispatch; reducer vẫn tính hoặc trả state mới; nhưng selector của badge chỉ phụ thuộc `favoriteIds`. Nếu con số ấy không thay đổi, việc badge không có emission mới là **đúng kiến trúc**, không phải Store bỏ sót sự kiện.

### Khi nào selector chạy lại nhưng view vẫn không đổi?

- Feature state object đổi reference vì trường `status`, nhưng một selector chỉ đọc `favoriteIds` có thể dùng lại giá trị trước đó.
- Input selector đổi khiến projector chạy, nhưng kết quả **bằng giá trị cũ**; `store.select` thường lọc emission lặp theo equality áp dụng.
- VM selector tạo object mới dù nội dung gần như giống cũ; Signal/AsyncPipe có thể nhận giá trị mới và view được kiểm tra lại, nhưng DOM chỉ thực sự thay đổi ở những binding có giá trị khác.

**Nguyên tắc:** “có dispatch” ≠ “có selector mới” ≠ “có DOM paint”. Muốn debug, phải biết đang quan sát **lớp nào** và điều kiện so sánh của lớp ấy.

## 13. Effects: xử lý HTTP rồi dispatch action kết quả

Reducer phải thuần; vì vậy HTTP GET được tách ra một service và một Effect. **Effects không trực tiếp đặt `state.courses`**; chúng phát action kết quả để reducer quyết định state mới.

### Adapter HTTP: nguồn Observable lạnh

```ts
// catalog-api.ts
import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import type { Observable } from 'rxjs';
import type { Course } from './catalog.model';

@Injectable({ providedIn: 'root' })
export class CatalogApi {
  private readonly http = inject(HttpClient);

  listAll(): Observable<readonly Course[]> {
    return this.http.get<readonly Course[]>('/api/courses');
  }
}
```

`HttpClient.get()` tạo Observable đại diện một request: việc subscribe khiến GET thực thi. Nếu response thành công, Observable phát dữ liệu rồi hoàn tất; nếu thất bại, lỗi đi theo kênh `error`. Dữ liệu thật từ server cần được kiểm tra theo contract của API; TypeScript generic `<readonly Course[]>` chỉ là mô tả kiểu ở client, không tự validate JSON tại runtime.

### Tách hàm điều phối để dễ test

```ts
// catalog.effects.ts
import { inject } from '@angular/core';
import type { Action } from '@ngrx/store';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  catchError,
  map,
  of,
  switchMap,
} from 'rxjs';
import type { Observable } from 'rxjs';
import type { Course } from './catalog.model';
import { CatalogPageActions, CatalogApiActions } from './catalog.actions';
import { CatalogApi } from './catalog-api';

export function buildCatalogLoadEffect(
  actions$: Observable<Action>,
  listAll: () => Observable<readonly Course[]>,
): Observable<Action> {
  return actions$.pipe(
    ofType(CatalogPageActions.entered, CatalogPageActions.retryClicked),
    switchMap(() =>
      listAll().pipe(
        map(courses => CatalogApiActions.loadSucceeded({ courses })),
        catchError(() =>
          of(CatalogApiActions.loadFailed({
            message: 'Không thể tải danh mục khóa học.',
          })),
        ),
      ),
    ),
  );
}

export const loadCourses = createEffect(
  (
    actions$ = inject(Actions),
    api = inject(CatalogApi),
  ) => buildCatalogLoadEffect(actions$, () => api.listAll()),
  { functional: true },
);
```

**Ý nghĩa của luồng trên:**

1. `ofType` chỉ để Effect quan tâm `entered` và `retryClicked`.
2. `switchMap` tạo một Observable GET cho action mới; nếu GET cũ chưa kết thúc, nó unsubscribe inner cũ khi action mới đến.
3. `map` chuyển một response thành `loadSucceeded`. Effect không chỉnh trực tiếp state.
4. `catchError` nằm **bên trong inner Observable**, chuyển lỗi một request thành `loadFailed`. Luồng Actions ngoài vẫn được lắng nghe cho một `retryClicked` tiếp theo.
5. NgRx Effects nhận action được phát ra và **dispatch lại** vào Store (với effect có `dispatch` mặc định là true).
6. Reducer chạy lần nữa trên `loadSucceeded`/`loadFailed`; consumer được cập nhật qua selectors.

**Chính sách ví dụ:** GET **lần mới nhất thắng**, phù hợp với reload danh mục. Khi người dùng bấm Tải lại liên tiếp, kết quả request trước không được ghi đè request mới. Chọn `switchMap` không có nghĩa mọi server transaction của request cũ đã rollback.

### Khi dùng toán tử khác?

| Toán tử RxJS | Ý nghĩa đối với inner request | Trường hợp điển hình |
| --- | --- | --- |
| `switchMap` | Hủy subscription cũ khi action mới đến; chỉ theo dõi lượt mới. | Search/GET/latest-wins. |
| `concatMap` | Xếp lượt mới vào hàng đợi, chạy tuần tự. | Chuỗi ghi cần giữ thứ tự, **khi backend cho phép**. |
| `exhaustMap` | Bỏ qua action mới khi inner đang chạy. | Tránh nhấn gửi lệnh trùng trong lúc xử lý. |
| `mergeMap` | Cho phép nhiều inner chạy đồng thời. | Nhiều tác vụ độc lập có thể hoàn tất bất kỳ thứ tự. |

Không có toán tử “đúng cho mọi hành động”. Với mutation như thanh toán, unsubscribe client không đồng nghĩa máy chủ hủy việc đã nhận; cần idempotency key/operation ID và hợp đồng xác nhận từ backend. Còn với GET danh mục trong ví dụ, `switchMap` dễ diễn đạt và kiểm thử.

### Nếu Effect không có HTTP?

Action `queryChanged` đã đủ để reducer đổi `query` và selector lọc dữ liệu cục bộ. **Không cần một Effect cho mỗi action**. Nếu dữ liệu đã nằm trong Store và việc thay đổi là thuần túy, dispatch → reducer → selector là đường đi trọn vẹn.

## 14. Hai con đường tương phản: đồng bộ và bất đồng bộ

### A. `queryChanged` chỉ cập nhật state nội bộ

```mermaid
flowchart LR
    U["Người dùng nhập angular"] --> D["dispatch(queryChanged)"]
    D --> R["Reducer: query = angular"]
    R --> S["Store: state mới"]
    S --> Q["selectVisibleCourses: C01"]
    Q --> V["UI hiện Angular Signals"]
```

Không có HTTP trong đường này; danh sách C01 có sẵn từ lần GET trước. Thao tác nhập từ khóa có thể làm selector tính lại nhưng không cần chờ network. `store.dispatch(...)` cũng không “gọi selector trực tiếp”; selector được đánh giá khi consumer quan sát state qua Store.

### B. `retryClicked` cập nhật nhiều state nối tiếp nhau

```mermaid
flowchart TD
    A["dispatch(retryClicked)"] --> B["Reducer: status = loading"]
    B --> C["Consumers thấy loading"]
    A --> D["Effects lắng nghe action đã reduce"]
    D --> E["GET /api/courses"]
    E --> F{"HTTP result"}
    F -->|Success| G["dispatch(loadSucceeded)"]
    F -->|Failure| H["dispatch(loadFailed)"]
    G --> I["Reducer: courses + ready"]
    H --> J["Reducer: failed + error"]
    I --> K["Selector: dữ liệu mới"]
    J --> L["Selector: thông báo lỗi"]
    K --> M["Angular View"]
    L --> M
```

Ở nhánh này có **ít nhất hai action** cho một ý định của người dùng: action request rồi action kết quả. Đừng kiểm tra `courses` ngay trong dòng kế tiếp sau `dispatch(retryClicked())` như thể đó là response HTTP mới.

### Trường hợp GET lỗi rồi người dùng thử lại

```text
S0 idle
dispatch(entered)               → S1 loading
GET #1 báo 503
dispatch(loadFailed)             → S2 failed
dispatch(retryClicked)           → S3 loading
GET #2 thành công
dispatch(loadSucceeded)          → S4 ready
```

Nếu `catchError` nằm **bên ngoài `switchMap`** và trả một Observable thay thế rồi hoàn tất, Effect có thể không còn lắng nghe các action tiếp theo. Khi người dùng bấm thử lại, reducer vẫn xử lý `retryClicked` và chuyển state sang loading nhưng **không có Effect nhận request**; giao diện có thể kẹt ở loading mãi. Đó là một bug rất cụ thể phải kiểm thử.

## 15. Thứ tự action, xử lý đồng bộ và lịch render

Ta cần phân biệt ba lớp thời gian:

1. **Thời gian xử lý action trong Store:** reducer tính một state mới từ action và state trước đó; NgRx quản lý hàng đợi/luồng xử lý để duy trì chuỗi reducer.
2. **Thời gian phát kết quả từ Effects:** HTTP hoặc timer có thể hoàn tất sau vài ms hoặc vài giây; Effects dispatch **action mới**.
3. **Thời gian Angular cập nhật DOM:** Signal notification, AsyncPipe và change detection có lịch thực thi riêng. View chỉ thực sự thay khi Angular kiểm tra những binding liên quan.

Không viết logic phụ thuộc giả định rằng “sau `dispatch()`, tất cả component đã render” hoặc rằng “Effect hoàn thành rồi mới reducer đổi state”. Theo tài liệu NgRx, action đã đi qua reducers trước khi Effects nhận nó, nhưng việc render DOM không phải một bước nằm bên trong `dispatch`.

### Dùng state để biểu diễn tiến trình thay vì chờ side effect từ dispatch

**Sai ý tưởng:**

```ts
this.store.dispatch(CatalogPageActions.retryClicked());
// Sai nếu coi dòng kế tiếp như GET mới đã hoàn tất.
this.showSuccessToast('Đã tải xong danh mục');
```

**Đúng hơn:** nếu cần toast, UI/Effect quan sát **action `loadSucceeded`** hoặc một VM chuyển sang ready theo yêu cầu. Không dispatch action request rồi báo thành công vô điều kiện. Nếu dùng Effect cho toast, cấu hình `dispatch:false`, xử lý đầy đủ vòng đời và bảo đảm không phát một action trùng vô hạn.

```ts
import { inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { tap } from 'rxjs';
import { CatalogApiActions } from './catalog.actions';
import { ToastService } from './toast.service';

export const showLoadedToast = createEffect(
  (
    actions$ = inject(Actions),
    toast = inject(ToastService),
  ) => actions$.pipe(
    ofType(CatalogApiActions.loadSucceeded),
    tap(() => toast.success('Danh mục đã cập nhật')),
  ),
  { functional: true, dispatch: false },
);
```

Ví dụ toast là **một Effect phụ độc lập** dành cho dự án có `ToastService` đã định nghĩa. Nó không thuộc mã cấu hình tối thiểu ở phần 9 (chỉ có `catalog.effects.ts`); nếu thêm vào app, hãy đăng ký riêng và cân nhắc không hiện toast vào lần tải nền không do người dùng yêu cầu.

### Có nên dispatch action trong reducer?

Không. Reducer phải thuần, chỉ nhận state và action rồi trả state. Nếu reducer phát action trong lúc đang được xử lý, quan hệ nhân quả trở nên khó đoán và vi phạm ranh giới trách nhiệm. Hành động tiếp theo có thể do Effect hoặc một handler điều phối phát khi có nguyên nhân rõ ràng.

## 16. Khi selectors không phát: equality, reference và OnPush

Đây là một trong những điểm gây nhầm lẫn nhất khi học Store.

### Trường hợp 1: Reducer trả cùng reference

```ts
const current = {
  ...initialCatalogState,
  query: 'rxjs',
};
const next = catalogReducer(
  current,
  CatalogPageActions.queryChanged({ query: ' rxjs ' }),
);

console.log(next === current); // true: cùng query sau trim.
```

Khi state không đổi về nghĩa, trả lại reference cũ giúp tránh tạo công việc thừa. Action vẫn đã được dispatch; việc không có emission selector mới là một kết quả mong muốn.

### Trường hợp 2: State khác nhưng selector phụ thuộc phần không đổi

`favoriteToggled` chỉ đổi `favoriteIds`. Selector `selectVisibleCourses` phụ thuộc `courses` và `query`. Nếu hai input giữ nguyên, projector lọc danh sách có thể dùng lại kết quả đã memoize; không có lý do lọc lại danh sách.

### Trường hợp 3: Mutation làm selector nhìn như không đổi

```ts
// Lỗi: reducer sửa mảng trên state cũ.
state.favoriteIds.push('C01');
return state;
```

Đoạn này là **mẫu lỗi**, không thể compile trực tiếp với `readonly favoriteIds` của model trong bài; trong code kém an toàn người ta thường ép kiểu, dùng `any` hoặc không bật immutable checks nên vẫn mắc phải. Vì reference đầu vào không đổi, selector và consumer có thể bỏ sót update. Cách sửa là **sao chép cấu trúc bị thay đổi**.

### Trường hợp 4: Luôn tạo object mới dù không có dữ liệu mới

```ts
// Anti-pattern nếu không có bất biến yêu cầu array mới mỗi lần:
const selectCountAndCourses = createSelector(
  catalogFeature.selectCourses,
  courses => ({ courses: [...courses], count: courses.length }),
);
```

Nếu `courses` reference không đổi, memoization vẫn có thể giúp projector không chạy lại. Nhưng khi danh sách được thay bằng một mảng mới có nội dung tương đương, việc tạo thêm array/object ở selector có thể dẫn tới emission mới và công việc render thừa. Đừng copy array chỉ để “cho change detection biết đã đổi” — hãy sửa nguyên nhân ở reducer, nơi dữ liệu thực sự thay đổi.

### `OnPush` có phải nguyên nhân không?

`OnPush` dựa trên những tín hiệu thay đổi phù hợp như input reference, các event và Angular Signals được đọc trong template. Với `store.selectSignal`, khi giá trị Signal được chọn thay đổi, Angular theo dõi dependency của view; với `AsyncPipe`, pipe quản lý subscription và đánh dấu view. Nếu một selector không phát vì đầu vào bị mutate sai, tắt `OnPush` có thể **che triệu chứng** nhưng không khôi phục tính nhất quán của Store.

### Selector không phải nơi đọc thời gian hoặc sinh random

```ts
// Sai nếu dùng để suy diễn lại mỗi khi state được đánh giá.
const selectUnstable = createSelector(
  catalogFeature.selectCourses,
  courses => ({ courses, generatedAt: Date.now() }),
);
```

Projector nên thuần và xác định với cùng input. Nếu có “thời điểm server xác nhận dữ liệu”, hãy lưu timestamp **từ action kết quả** một cách rõ ràng trong state hoặc trong dữ liệu đã được xác nhận, không tự sinh timestamp khi selector chạy.

## 17. Bất biến của state và các hành động liên tiếp

Đối với ứng dụng thực tế, một reducer đúng từng action riêng biệt chưa đủ; cần xác nhận **chuỗi**:

```text
loadSucceeded([C01,C02,C03])
  -> queryChanged("angular")
  -> favoriteToggled("C01")
  -> queryChanged("rxjs")
  -> retryClicked()
  -> loadSucceeded([C02,C03])
```

Sau chuỗi này:

- `courses` là [C02,C03] từ response mới nhất.
- `query` vẫn là `rxjs`.
- `favoriteIds` trở thành [] vì C01 không còn trong **toàn bộ** danh mục mới.
- `status` là ready và `error` là null.
- Selector `selectVisibleCourses` cho [C02].
- Consumer badge có count 0, consumer danh sách có một khóa học RxJS.

### Bất biến quan trọng

```ts
function assertCatalogInvariant(state: CatalogState): void {
  const ids = new Set(state.courses.map(course => course.id));

  // Không có favorite ID trùng.
  expect(new Set(state.favoriteIds).size)
    .toBe(state.favoriteIds.length);

  // Mọi favorite ID đều có trong danh mục hiện hành.
  for (const id of state.favoriteIds) {
    expect(ids.has(id)).withContext('favorite=' + id).toBeTrue();
  }

  if (state.status === 'ready') {
    expect(state.error).toBeNull();
  }
}
```

Đây là helper dùng trong test có `CatalogState` đã import, không phải code production. Nếu yêu thích là dữ liệu bền vững toàn ứng dụng và API chỉ phân trang, bất biến “favorite ID phải nằm trong danh sách hiện hành” sẽ **không phù hợp**; khi đó favorites phải có owner riêng và không bị prune vì kết quả của một trang.

### Không tự tạo state trung gian không hợp lệ

Thay vì dispatch một chuỗi action `setCourses`, `setStatus`, `clearError` riêng biệt sau GET, một `loadSucceeded({courses})` có thể cho reducer cập nhật **các field liên quan trong một transition**. Consumer quan sát state nhất quán hơn và test biết chính xác action nào xác nhận dữ liệu.

Với workflow nghiệp vụ phức tạp, có thể cần nhiều action có ý nghĩa riêng. Nguyên tắc không phải “một action sửa càng nhiều field càng tốt”, mà là **mỗi action mô tả một sự kiện nhất quán** và mọi field được cập nhật theo invariant của sự kiện ấy.

## 18. Bảo vệ kết quả cũ khi có nhiều request và nhiều đường dispatch

Với `buildCatalogLoadEffect` ở phần 13, khi `retryClicked` tới trong lúc GET trước còn pending, `switchMap` unsubscribe Observable HTTP cũ. Như vậy response cũ không được Effect phát thành `loadSucceeded` khi nguồn GET tuân thủ hợp đồng RxJS.

Tuy nhiên cần phân biệt hai tình huống:

**Tình huống A — Chỉ một Effect quản lý GET danh mục:** `switchMap` có thể đủ cho chính sách “latest wins” ở client. `HttpClient` thường hủy transport pending khi unsubscribe; server vẫn có thể đã nhận GET.

**Tình huống B — Nhiều nguồn phát `loadSucceeded`** (ví dụ websocket, action replay, mutation phản hồi từ một Effect khác, cache hydrate) **không đi qua cùng `switchMap`:** reducer có thể nhận một response cũ sau response mới. Khi đó cần một ranh giới xác thực kết quả, chẳng hạn **`requestId`/`version`** trong action và state.

### Biến thể có `requestId` khi workflow cần chặn kết quả muộn

Đây là **mở rộng độc lập** để giải thích ý tưởng, không phải patch trực tiếp vào đầy đủ code reducer phía trên. Giả định mọi action tải được gắn ID duy nhất bởi một request coordinator đáng tin cậy:

```ts
interface VersionedState {
  readonly activeRequestId: string | null;
  readonly courses: readonly Course[];
}

type VersionedAction =
  | { type: 'loadRequested'; requestId: string }
  | {
      type: 'loadSucceeded';
      requestId: string;
      courses: readonly Course[];
    };

function reduceVersioned(
  state: VersionedState,
  action: VersionedAction,
): VersionedState {
  switch (action.type) {
    case 'loadRequested':
      return { ...state, activeRequestId: action.requestId };
    case 'loadSucceeded':
      return action.requestId === state.activeRequestId
        ? { ...state, courses: [...action.courses] }
        : state; // Bỏ response của lượt không còn active.
  }
}
```

**Tránh suy luận sai:** requestId ở action phải được tạo **một lần cho một lượt** và mang qua request/response; không tạo UUID mới trong reducer hoặc selector. Cơ chế này có ích khi nguồn bất đồng bộ nằm ngoài một inner `switchMap`, nhưng không thay thế thiết kế ownership của Effect và cleanup subscription.

### Còn khi user logout thì sao?

State danh mục và cache có thể gắn với tài khoản/tenant. Nếu một API của tài khoản A trả về sau khi người dùng chuyển sang B, dữ liệu không được đi vào Store của B. Ngoài requestId, cần kiểm tra **session/tenant scope** hoặc reset/invalidate state khi phiên đổi. Không tin rằng chỉ cần hủy GET là luôn an toàn, nhất là khi có nguồn dữ liệu ngoài HTTP hoặc nhiều feature cùng dispatch action.

## 19. Unit test reducer: không cần khởi động Angular

Reducer là hàm thuần nên phần lớn quy tắc state nên được kiểm tra bằng unit test rất nhanh. Đặc biệt cần kiểm tra **state reference**, **mảng mới**, hành động no-op và quan hệ favorite với danh mục:

```ts
// catalog.reducer.spec.ts
import {
  initialCatalogState,
  SAMPLE_COURSES,
} from './catalog.model';
import { catalogReducer } from './catalog.reducer';
import {
  CatalogApiActions,
  CatalogPageActions,
} from './catalog.actions';

describe('catalogReducer', () => {
  it('entered chỉ đưa state sang loading, chưa tạo dữ liệu giả', () => {
    const next = catalogReducer(
      initialCatalogState,
      CatalogPageActions.entered(),
    );

    expect(next.status).toBe('loading');
    expect(next.courses).toEqual([]);
    expect(next.error).toBeNull();
  });

  it('loadSucceeded cập nhật dữ liệu và trạng thái trong một transition', () => {
    const loading = catalogReducer(
      initialCatalogState,
      CatalogPageActions.entered(),
    );
    const ready = catalogReducer(
      loading,
      CatalogApiActions.loadSucceeded({ courses: SAMPLE_COURSES }),
    );

    expect(ready.status).toBe('ready');
    expect(ready.courses.map(course => course.id))
      .toEqual(['C01', 'C02', 'C03']);
    expect(ready.courses).not.toBe(SAMPLE_COURSES);
    expect(ready.error).toBeNull();
  });

  it('query tương đương trả cùng reference, không mutate state', () => {
    const current = catalogReducer(
      initialCatalogState,
      CatalogPageActions.queryChanged({ query: 'rxjs' }),
    );

    const unchanged = catalogReducer(
      current,
      CatalogPageActions.queryChanged({ query: ' rxjs ' }),
    );
    expect(unchanged).toBe(current);
    expect(current.query).toBe('rxjs');
    expect(initialCatalogState.query).toBe('');
  });

  it('favorite hợp lệ tạo mảng mới; favorite không tồn tại bị bỏ qua', () => {
    const ready = catalogReducer(
      initialCatalogState,
      CatalogApiActions.loadSucceeded({ courses: SAMPLE_COURSES }),
    );
    const invalid = catalogReducer(
      ready,
      CatalogPageActions.favoriteToggled({ courseId: 'UNKNOWN' }),
    );
    expect(invalid).toBe(ready);

    const favorite = catalogReducer(
      ready,
      CatalogPageActions.favoriteToggled({ courseId: 'C01' }),
    );
    expect(favorite.favoriteIds).toEqual(['C01']);
    expect(favorite.favoriteIds).not.toBe(ready.favoriteIds);
    expect(ready.favoriteIds).toEqual([]);

    const removed = catalogReducer(
      favorite,
      CatalogPageActions.favoriteToggled({ courseId: 'C01' }),
    );
    expect(removed.favoriteIds).toEqual([]);
  });

  it('response mới bỏ favorite không còn trong toàn bộ danh mục', () => {
    let state = catalogReducer(
      initialCatalogState,
      CatalogApiActions.loadSucceeded({ courses: SAMPLE_COURSES }),
    );
    state = catalogReducer(state,
      CatalogPageActions.favoriteToggled({ courseId: 'C01' }),
    );
    state = catalogReducer(state, CatalogPageActions.retryClicked());
    state = catalogReducer(state, CatalogApiActions.loadSucceeded({
      courses: SAMPLE_COURSES.filter(course => course.id !== 'C01'),
    }));

    expect(state.courses.map(course => course.id)).toEqual(['C02', 'C03']);
    expect(state.favoriteIds).toEqual([]);
    expect(state.status).toBe('ready');
    assertCatalogInvariant(state);
  });

  it('failed không xóa dữ liệu thành công cũ một cách âm thầm', () => {
    const ready = catalogReducer(
      initialCatalogState,
      CatalogApiActions.loadSucceeded({ courses: SAMPLE_COURSES }),
    );
    const failed = catalogReducer(
      ready,
      CatalogApiActions.loadFailed({
        message: 'Không thể tải danh mục khóa học.',
      }),
    );

    expect(failed.status).toBe('failed');
    expect(failed.error).toBe('Không thể tải danh mục khóa học.');
    expect(failed.courses).toBe(ready.courses);
  });
});
```

Trong test thật, `assertCatalogInvariant` là helper ở phần 17 được import/tổ chức trong file spec phù hợp. Bản mẫu chia phần để nhấn mạnh từng trách nhiệm, không yêu cầu copy nhiều khai báo trùng tên vào cùng file.

### Vì sao không test reducer bằng `TestBed`?

Không cần dependency injection để kiểm tra một hàm `(state, action) => state`. Việc dùng `TestBed` cho mọi test reducer làm test chậm và khó phân biệt lỗi state thuần với lỗi providers. Dùng `TestBed` khi cần kiểm tra **Store thật**, Effects, component hoặc wiring providers.

## 20. Unit test selector và memoization

Selector cũng là hàm thuần. NgRx cung cấp `.projector(...)` trên memoized selector để kiểm tra công thức tính bằng input trực tiếp. Có thể test selector hoàn chỉnh với root state giả chứa đúng key feature:

```ts
// catalog.selectors.spec.ts
import {
  initialCatalogState,
  SAMPLE_COURSES,
} from './catalog.model';
import {
  selectCatalogVm,
  selectFavoriteCount,
  selectVisibleCourses,
} from './catalog.selectors';
import type { CatalogState } from './catalog.model';

describe('catalog selectors', () => {
  const state: CatalogState = {
    ...initialCatalogState,
    courses: SAMPLE_COURSES,
    query: 'rxjs',
    favoriteIds: ['C01'],
    status: 'ready',
  };

  it('lọc theo query và giữ favorite count riêng', () => {
    const root = { catalog: state };

    expect(selectVisibleCourses(root).map(c => c.id))
      .toEqual(['C02']);
    expect(selectFavoriteCount(root)).toBe(1);

    const vm = selectCatalogVm(root);
    expect(vm.courses.map(c => c.id)).toEqual(['C02']);
    expect(vm.favoriteCount).toBe(1);
    expect(vm.status).toBe('ready');
  });

  it('projector của danh sách chỉ phụ thuộc courses và query', () => {
    expect(
      selectVisibleCourses.projector(SAMPLE_COURSES, 'angular')
        .map(course => course.id),
    ).toEqual(['C01']);
  });

  it('cùng input có thể dùng lại reference của selector', () => {
    const root = { catalog: state };
    const first = selectVisibleCourses(root);
    const again = selectVisibleCourses(root);

    expect(again).toBe(first);
  });
});
```

**Phân biệt hai assertion:**

- `.projector(...)` kiểm tra logic lọc thuần, **không** chứng minh khả năng memoize của NgRx.
- Gọi memoized selector với input không đổi rồi so reference mới kiểm tra khả năng dùng lại result cache trong tình huống cụ thể. Nó không cam kết cache vô hạn cho mọi bộ tham số; các phiên bản/cấu hình memoization có giới hạn tương ứng.

### Cẩn thận với selector factory

Nếu selector nhận `courseId`:

```ts
export const selectCourseById = (courseId: string) => createSelector(
  catalogFeature.selectCourses,
  courses => courses.find(course => course.id === courseId) ?? null,
);
```

Mỗi lần gọi factory có thể tạo **một instance memoized selector mới**. Đừng tạo selector factory ngay trong template hay trong một hàm được gọi liên tục rồi cho rằng nó luôn dùng chung cache. Nếu component có `@Input() courseId` thay đổi, thiết kế lifecycle để tạo/tái sử dụng selector theo ID đúng cách, hoặc dùng selector lấy danh sách rồi `computed` theo ID cục bộ phù hợp.

Với khoá học rất lớn, có thể normalize danh sách thành dictionary và dùng `@ngrx/entity` để lookup nhanh, nhưng bài này ưu tiên mô hình dễ hiểu để thấy rõ luồng dispatch → state → consumer.

## 21. Integration test Store thật: action → state → selector

Sau reducer/selector unit test, ta cần xác minh **wiring providers** và luồng Store. Test dưới đây dùng Store thật nhưng **không đăng ký Effects**, vì ta muốn kiểm tra phần đồng bộ một cách có kiểm soát.

```ts
// catalog.store.spec.ts
import { TestBed } from '@angular/core/testing';
import { Store, provideState, provideStore } from '@ngrx/store';
import {
  CatalogApiActions,
  CatalogPageActions,
} from './catalog.actions';
import { SAMPLE_COURSES } from './catalog.model';
import {
  catalogFeature,
  selectCatalogVm,
  selectFavoriteCount,
} from './catalog.selectors';

describe('real Store without Effects', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideStore(), provideState(catalogFeature)],
    });
  });

  it('dispatch chuyển state và hai selector phản ứng độc lập', () => {
    const store = TestBed.inject(Store);
    const statusSeen: string[] = [];
    const favoriteCounts: number[] = [];

    const s1 = store.select(catalogFeature.selectStatus)
      .subscribe(status => statusSeen.push(status));
    const s2 = store.select(selectFavoriteCount)
      .subscribe(count => favoriteCounts.push(count));

    store.dispatch(CatalogPageActions.entered());
    store.dispatch(CatalogApiActions.loadSucceeded({
      courses: SAMPLE_COURSES,
    }));
    store.dispatch(CatalogPageActions.queryChanged({
      query: 'angular',
    }));
    store.dispatch(CatalogPageActions.favoriteToggled({
      courseId: 'C01',
    }));

    const vmStates: string[] = [];
    const s3 = store.select(selectCatalogVm)
      .subscribe(vm => {
        vmStates.push(
          vm.status + ':' + vm.courses.map(course => course.id).join(','),
        );
      });

    expect(statusSeen).toEqual(['idle', 'loading', 'ready']);
    expect(favoriteCounts).toEqual([0, 1]);
    expect(vmStates.at(-1)).toBe('ready:C01');

    s1.unsubscribe();
    s2.unsubscribe();
    s3.unsubscribe();
  });
});
```

**Điều test này chứng minh:** action được Store xử lý theo thứ tự; reducer định nghĩa `status`; selector của badge **không phát thêm số 0** mỗi lần query đổi; kết quả cuối của ViewModel là ready chỉ có C01. Các subscription được dọn chủ động vì test tự tạo chúng. Test này không chứng minh một HTTP request thực sự đã xảy ra — đó là trách nhiệm của test Effects/HTTP.

Trong trường hợp test environment hoặc NgRx version có cơ chế scheduling khác, hãy dùng cách đồng bộ hóa được framework hỗ trợ trước khi assert emission. Mục tiêu là kiểm tra **trật tự giá trị thực tế**, không dựa vào `setTimeout` ngẫu nhiên.

### Khi nào dùng `provideMockStore`?

`provideMockStore` từ `@ngrx/store/testing` phù hợp khi test **component** chỉ cần những kết quả selector đã biết mà không muốn khởi tạo cả reducer:

```ts
import { provideMockStore } from '@ngrx/store/testing';
import { selectFavoriteCount } from './catalog.selectors';

TestBed.configureTestingModule({
  providers: [
    provideMockStore({
      selectors: [
        { selector: selectFavoriteCount, value: 2 },
      ],
    }),
  ],
});
```

Tuy nhiên **MockStore không kiểm tra reducer thật** chỉ vì component gọi `store.dispatch`. Nếu mục tiêu là xác minh `dispatch(favoriteToggled)` làm count tăng và consumer cập nhật, dùng Store thật với `provideStore()/provideState()` hoặc test reducer/selector riêng. Đừng coi một mock selector luôn trả 2 là bằng chứng action đã thay đổi state.

## 22. Kiểm thử component: dispatch từ DOM và render lại đúng consumer

Một reducer đúng vẫn không bảo đảm nút trong template dispatch **đúng action/payload**. Test Angular qua DOM để chứng minh hành trình người dùng:

```ts
// catalog-page.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { Store, provideState, provideStore } from '@ngrx/store';
import {
  CatalogApiActions,
} from './catalog.actions';
import { SAMPLE_COURSES } from './catalog.model';
import { catalogFeature } from './catalog.selectors';
import { CatalogPageComponent } from './catalog-page.component';
import { FavoriteBadgeComponent } from './favorite-badge.component';

describe('DOM + real Store', () => {
  it('input, yêu thích và badge cùng theo state Store', () => {
    TestBed.configureTestingModule({
      imports: [CatalogPageComponent, FavoriteBadgeComponent],
      providers: [provideStore(), provideState(catalogFeature)],
    });

    const page = TestBed.createComponent(CatalogPageComponent);
    const badge = TestBed.createComponent(FavoriteBadgeComponent);
    page.detectChanges(); // ngOnInit dispatch entered -> loading.
    badge.detectChanges();

    expect(page.nativeElement.textContent).toContain('Đang tải danh mục');

    // Mô phỏng action kết quả từ API, Effect không đăng ký trong test này.
    const store = TestBed.inject(Store);
    store.dispatch(CatalogApiActions.loadSucceeded({
      courses: SAMPLE_COURSES,
    }));
    page.detectChanges();
    badge.detectChanges();
    expect(page.nativeElement.textContent).toContain('Angular Signals');
    expect(page.nativeElement.textContent).toContain('RxJS Thực hành');

    const input = page.nativeElement.querySelector(
      '#catalog-query',
    ) as HTMLInputElement;
    input.value = 'angular';
    input.dispatchEvent(new Event('change', { bubbles: true }));
    page.detectChanges();

    expect(page.nativeElement.textContent).toContain('Angular Signals');
    expect(page.nativeElement.textContent).not.toContain('NestJS API');

    const favorite = page.nativeElement.querySelector(
      '[data-course-id="C01"]',
    ) as HTMLButtonElement;
    favorite.click();
    page.detectChanges();
    badge.detectChanges();

    expect(favorite.getAttribute('aria-pressed')).toBe('true');
    expect(badge.nativeElement.textContent).toContain('Yêu thích: 1');

    page.destroy();
    badge.destroy();
  });
});
```

Test đi qua **DOM input và click**, không chỉ gọi `component.changeQuery(...)`. Nó bảo đảm:

- Action `entered` đã được dispatch khi component khởi tạo.
- Một action kết quả đưa UI từ loading sang danh sách đã tải.
- Filter được chốt bằng event `change` đi qua handler/action/reducer/selector trước khi DOM đổi.
- Favorite action cập nhật hai consumer **khác nhau** cùng dựa trên một Store.

**Giới hạn:** test không có Effects thật nên không kiểm tra request HTTP, không kiểm tra backoff hay cancellation. Tách lớp kiểm thử giúp chẩn đoán lỗi: DOM wiring, reducer, selector hay Effect.

## 23. Marble test cho Effects: GET cũ bị hủy, GET mới tạo action kết quả

Hàm `buildCatalogLoadEffect` nhận `actions$` và `listAll` như tham số, nên ta có thể kiểm thử **logic điều phối thuần Observable** bằng `TestScheduler`, không cần Angular DI hoặc mạng thật.

### Case A: request thứ nhất trả muộn hơn request thứ hai

```ts
// catalog.effects.spec.ts
import { TestScheduler } from 'rxjs/testing';
import { CatalogPageActions, CatalogApiActions } from './catalog.actions';
import { buildCatalogLoadEffect } from './catalog.effects';
import type { Course } from './catalog.model';

describe('loadCourses Effect', () => {
  it('hủy GET đầu khi retry tới; chỉ dispatch thành công mới nhất', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({
      hot,
      cold,
      expectObservable,
      expectSubscriptions,
    }) => {
      const actions$ = hot('-a----b------|', {
        a: CatalogPageActions.entered(),
        b: CatalogPageActions.retryClicked(),
      });

      const oldList: readonly Course[] = [
        { id: 'C01', title: 'Angular Signals', category: 'frontend' },
      ];
      const newList: readonly Course[] = [
        { id: 'C02', title: 'RxJS Thực hành', category: 'frontend' },
      ];

      // GET A cần 8 frame mới có response.
      const requestA$ = cold('--------x|', { x: oldList });
      // GET B chỉ cần 2 frame.
      const requestB$ = cold('--y|', { y: newList });
      let attempt = 0;

      const effect$ = buildCatalogLoadEffect(actions$, () =>
        ++attempt === 1 ? requestA$ : requestB$,
      );

      expectObservable(effect$).toBe('--------s----|', {
        s: CatalogApiActions.loadSucceeded({ courses: newList }),
      });

      expectSubscriptions(requestA$.subscriptions).toBe('-^----!');
      expectSubscriptions(requestB$.subscriptions).toBe('------^--!');
    });
  });
});
```

**Đọc timeline theo frame:**

```text
Frame 1: entered       -> subscribe GET A
Frame 6: retryClicked  -> unsubscribe GET A; subscribe GET B
Frame 8: GET B trả      -> dispatch loadSucceeded([C02])
Frame 9: GET A đáng lẽ trả, nhưng subscriber cũ đã đóng
Frame 13: actions$ complete và inner B cũng đã hoàn tất
```

Kết quả không có action `loadSucceeded([C01])`. Điều này chứng minh **consumer Effect chỉ nhận request mới nhất trong hợp đồng RxJS**, không chứng minh máy chủ đã ngừng xử lý GET A. Test quan sát cả **output actions** lẫn **subscription timeline**, nên mạnh hơn test chỉ xem state cuối.

### Case B: lỗi một request không làm chết Effect

```ts
it('GET A lỗi rồi retryClicked vẫn dẫn đến loadSucceeded B', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable }) => {
    const actions$ = hot('-a----b------|', {
      a: CatalogPageActions.entered(),
      b: CatalogPageActions.retryClicked(),
    });

    const requestA$ = cold('--#', undefined, new Error('HTTP 503'));
    const newList = [
      { id: 'C02', title: 'RxJS Thực hành', category: 'frontend' as const },
    ];
    const requestB$ = cold('--y|', { y: newList });
    let attempt = 0;

    const effect$ = buildCatalogLoadEffect(
      actions$,
      () => ++attempt === 1 ? requestA$ : requestB$,
    );

    expectObservable(effect$).toBe('---f----s----|', {
      f: CatalogApiActions.loadFailed({
        message: 'Không thể tải danh mục khóa học.',
      }),
      s: CatalogApiActions.loadSucceeded({ courses: newList }),
    });
  });
});
```

Trong test này, error của A ở frame 3 được `catchError` **trong inner** đổi thành `loadFailed`. Action retry tại frame 6 vẫn được outer `Actions` nhận và GET B thành công ở frame 8. Nếu bắt lỗi ngoài `switchMap` rồi làm observable outer complete, output sẽ thiếu action thành công B.

### Cần kiểm tra `ofType`

Một action `queryChanged` không được kích hoạt GET theo hợp đồng bài. Thêm test với `actions$` chỉ chứa `queryChanged` và assert:

```ts
// Trong scheduler.run(...):
const actions$ = hot('-q---|', {
  q: CatalogPageActions.queryChanged({ query: 'rxjs' }),
});
let calls = 0;
const effect$ = buildCatalogLoadEffect(actions$, () => {
  calls += 1;
  return cold('--x|', { x: [] });
});

expectObservable(effect$).toBe('-----|');
// Gọi expect(calls).toBe(0) SAU khi scheduler.run() đã flush.
```

Nếu test `calls` **trước khi scheduler chạy**, nó luôn bằng 0 dù Effect có thể gọi GET sau đó; kiểm thử asynchronous code phải biết thời điểm **quan sát**.

## 24. HTTP integration test: Effects và reducer cùng chạy thật

Một bước kiểm chứng cao hơn là đăng ký **Store thật + Effects thật + HttpClient testing backend**. Ta không mock selector để chứng minh toàn bộ luồng:

```ts
// catalog.http-integration.spec.ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideEffects } from '@ngrx/effects';
import { Store, provideState, provideStore } from '@ngrx/store';
import { CatalogPageActions } from './catalog.actions';
import { loadCourses } from './catalog.effects';
import {
  catalogFeature,
  selectCatalogVm,
} from './catalog.selectors';

describe('Store + Effects + HttpClient', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideStore(),
        provideState(catalogFeature),
        provideEffects({ loadCourses }),
      ],
    });
  });

  it('entered → loading → HTTP → ready', () => {
    const store = TestBed.inject(Store);
    const backend = TestBed.inject(HttpTestingController);
    const statuses: string[] = [];
    const sub = store.select(catalogFeature.selectStatus)
      .subscribe(status => statuses.push(status));

    store.dispatch(CatalogPageActions.entered());
    const request = backend.expectOne('/api/courses');
    expect(request.request.method).toBe('GET');

    request.flush([
      { id: 'C01', title: 'Angular Signals', category: 'frontend' },
      { id: 'C02', title: 'RxJS Thực hành', category: 'frontend' },
    ]);

    expect(statuses).toEqual(['idle', 'loading', 'ready']);

    // Select ra VM cuối thay vì kiểm tra state private của Effect.
    const seen: string[] = [];
    const vmSub = store.select(selectCatalogVm).subscribe(
      vm => seen.push(vm.status + ':' + vm.courses.length),
    );
    expect(seen.at(-1)).toBe('ready:2');

    sub.unsubscribe();
    vmSub.unsubscribe();
    backend.verify();
  });

  it('lỗi GET cho failed; thử lại tạo request mới rồi ready', () => {
    const store = TestBed.inject(Store);
    const backend = TestBed.inject(HttpTestingController);
    const statuses: string[] = [];
    const sub = store.select(catalogFeature.selectStatus)
      .subscribe(status => statuses.push(status));

    store.dispatch(CatalogPageActions.entered());
    backend.expectOne('/api/courses').flush('unavailable', {
      status: 503,
      statusText: 'Service Unavailable',
    });
    expect(statuses.at(-1)).toBe('failed');

    store.dispatch(CatalogPageActions.retryClicked());
    expect(statuses.at(-1)).toBe('loading');

    backend.expectOne('/api/courses').flush([
      { id: 'C03', title: 'NestJS API', category: 'backend' },
    ]);
    expect(statuses.at(-1)).toBe('ready');

    sub.unsubscribe();
    backend.verify();
  });

  it('retry trong lúc GET cũ còn chờ khiến request cũ bị hủy', () => {
    const store = TestBed.inject(Store);
    const backend = TestBed.inject(HttpTestingController);

    store.dispatch(CatalogPageActions.entered());
    const oldRequest = backend.expectOne('/api/courses');

    store.dispatch(CatalogPageActions.retryClicked());
    expect(oldRequest.cancelled).toBeTrue();

    const newRequest = backend.expectOne('/api/courses');
    newRequest.flush([
      { id: 'C02', title: 'RxJS Thực hành', category: 'frontend' },
    ]);

    backend.verify({ ignoreCancelled: true });
  });
});
```

**Ba loại bằng chứng từ test này:**

1. Reducer xử lý `entered` nên selector phát loading **trước khi test flush HTTP response**.
2. Effect nhận action, gọi HTTP và chuyển response/error thành action kết quả, cho reducer đưa state về ready/failed.
3. `switchMap` unsubscribe GET cũ khi action mới đến; `HttpTestingController` đánh dấu `TestRequest.cancelled`.

NgRx Effects và Angular test runner có thể có khác biệt về **thời điểm khởi tạo/đồng bộ hóa** giữa các phiên bản. Khi dự án dùng TestBed zoneless hoặc fake timers riêng, hãy dùng cơ chế flush/microtask thích hợp; không thay `HttpTestingController` bằng chờ `sleep(500)`. Đối với integration test này, request được điều khiển trực tiếp bằng `flush` nên không cần kết nối API thật.

## 25. Debug luồng dispatch → Store bằng công cụ đúng lớp

Khi màn hình không cập nhật, đừng bắt đầu bằng việc thêm `detectChanges()` khắp nơi. Hãy đặt câu hỏi theo **chuỗi nguyên nhân**:

| Hiện tượng | Nơi kiểm tra đầu tiên | Dấu hiệu cần tìm |
| --- | --- | --- |
| Click không làm gì | Template/handler | Action có thực sự được dispatch không? Payload đúng không? |
| Action có trong log, state không đổi | Reducer, feature registration | Reducer đã `on(...)` action chưa? Có trả cùng state khi không nên? |
| State đổi nhưng list không đổi | Selector | Input selector nào đã đổi? Projector có lọc đúng không? |
| Store có giá trị mới nhưng template không đổi | Consumer binding, Angular CD | `AsyncPipe`/Signal có được đọc? Template có branch sai? |
| `loading` không bao giờ hết | Effect/HTTP | Effect có đăng ký? Có bắt lỗi sai làm outer stream chết? |
| List mới bị kết quả cũ ghi đè | Concurrency | `switchMap`/requestId/nguồn action kết quả có đúng owner? |
| Một thao tác tạo nhiều GET | Subscription ownership | Component subscribe lặp? Effect đăng ký trùng? Retry ở nhiều lớp? |
| Badge đổi khi query đổi | Selector granularity | Badge có đang chọn cả VM thay vì count? Có tạo object mới không cần thiết? |
| Đăng xuất rồi thấy dữ liệu tài khoản cũ | State lifetime/session | Có reset/invalidate feature/cache và kiểm tra request scope? |

### NgRx Store DevTools

Với môi trường development có `@ngrx/store-devtools` được cấu hình, ta có thể xem:

- Danh sách action theo thứ tự như `[Catalog Page] Entered`, `[Catalog API] Load Succeeded`.
- Diff state trước/sau action, ví dụ `status: idle → loading → ready`.
- Payload của `Query Changed` và những state field thực sự thay đổi.
- Những action **không làm state thay đổi**, để xem có lỗi reducer registration hay no-op hợp lệ.

**Lưu ý bảo mật:** action payload và state có thể được DevTools/telemetry ghi lại. Không dispatch access token, refresh token, dữ liệu nhạy cảm hay object chứa bí mật vào action chỉ vì dễ debug. Ở production, cấu hình hạn chế log và công cụ phù hợp.

### Time travel không quay ngược HTTP đã gửi

DevTools có thể tái dựng/trình bày các state từ chuỗi action, nhưng **không** tự “undo” một email đã gửi hoặc giao dịch server đã commit. Đừng nhầm khả năng phát lại state ở client với khả năng rollback side effect nghiệp vụ.

### Runtime checks và immutable data

NgRx hỗ trợ runtime checks liên quan đến tính bất biến/serializable của state và action. Chúng có thể phát hiện một số lỗi mutate hoặc đưa object không phù hợp vào Store sớm hơn, nhưng **không thay thế test logic reducer**. Đừng tắt checks chỉ để ép một reducer mutate chạy “nhanh hơn” mà chưa đo lường.

Khi debugging, hãy ghi lại:

```text
1. Action type + payload tối thiểu, không có secret
2. Feature state trước/sau reducer
3. Selector input và result
4. Effect đã xử lý loại action nào, phát action gì
5. Consumer đang đọc selector/Signal nào
6. Angular đã chạy change detection và render branch nào
```

Một lần click không cập nhật view có thể lỗi tại bất kỳ mắt xích nào. Tách từng mắt xích giúp sửa **nguyên nhân**, thay vì gắn thêm subscription hoặc gọi `setTimeout` để che race.

## 26. Mười sáu sai lầm thường gặp trong luồng dispatch → consumer

### Sai lầm 1: “`dispatch` trả về state mới”

`store.dispatch(action)` phát action vào Store, **không trả một Promise chứa response API**. Muốn đọc state, dùng selector; muốn biết GET đã thành công, dùng action kết quả/VM phù hợp. Một action request có thể chỉ tạo `loading` trước.

### Sai lầm 2: “Tất cả action đều phải đi qua Effect”

Không. `favoriteToggled` và `queryChanged` của ví dụ đã có đầy đủ xử lý trong reducer/selector; tạo thêm Effect cho chúng khi không có side effect chỉ tăng độ phức tạp.

### Sai lầm 3: “Reducer có thể gọi `http.get().subscribe()`”

Reducer phải thuần và xác định từ input. Nếu HTTP nằm trong reducer, unit test không còn thuần, và việc replay/time travel state trở nên khó kiểm soát. Dùng Effect/service bên ngoài, trả kết quả qua action.

### Sai lầm 4: “Effect thay đổi trực tiếp `state.courses`”

Effect không sửa Store state trực tiếp. Nó tạo một action kết quả, ví dụ `loadSucceeded`, rồi reducer tính state mới. Khi code dùng thêm WritableSignal `courses` trong Effect để bỏ qua Store, hai consumer có thể đọc hai nguồn khác nhau.

### Sai lầm 5: “Thêm `@for` hoặc `OnPush` sẽ tự sửa mutation”

Nếu reducer sửa một mảng rồi trả cùng reference, memoization/equality có thể coi đầu vào không đổi. Hãy tạo bản sao các cấu trúc được sửa trước khi muốn tối ưu render.

### Sai lầm 6: “Dispatch một action luôn làm selector phát”

Reducer có thể trả state cũ vì no-op; selector có thể chọn đúng phần dữ liệu không đổi; equality có thể bỏ emission lặp. Điều này **đúng** nếu consumer không cần cập nhật. Debug phải so action, state, selector và DOM riêng biệt.

### Sai lầm 7: “Selector nên tạo array/object mới ở mọi lần đọc”

Không. Projector nên thuần, tận dụng memoization và structural sharing. Tạo object mới không có ý nghĩa có thể làm VM/consumer xử lý lại mà không thêm thông tin.

### Sai lầm 8: “Dùng `subscribe` trong mọi component để copy state sang biến”

`store.select(...)` kết hợp `AsyncPipe` hoặc `store.selectSignal(...)` thường đủ để template tiêu thụ. Subscription thủ công phải có owner và teardown; copy sang một biến có thể ghi thường tạo nguồn sự thật thứ hai.

### Sai lầm 9: “`toSignal` chỉ là đọc dữ liệu, không subscribe”

`toSignal(observable)` subscribe khi được gọi. Gọi lặp nhiều lần trên cùng Observable có thể tạo nhiều subscription. Với Store selector thuần, ưu tiên `selectSignal` khi phù hợp.

### Sai lầm 10: “`catchError` ở ngoài `switchMap` vẫn cho effect hoạt động mãi”

Nếu outer pipeline bị thay bằng `of(loadFailed)` rồi complete, những action retry đến sau không còn được lắng nghe. Đặt `catchError` trong inner GET nếu muốn giữ Effect sống.

### Sai lầm 11: “`switchMap` rollback request đã tới server”

`switchMap` unsubscribe inner cũ ở client; server có thể đã nhận, xử lý, thậm chí commit side effect. Với GET latest-wins thường đủ; với mutation cần idempotency và xác nhận thực sự.

### Sai lầm 12: “`createFeature` tạo ra state mà không cần provider”

`createFeature` định nghĩa feature/reducer/selectors; cần **đăng ký reducer** bằng `provideState(catalogFeature)` hoặc cách tương đương. Nếu thiếu provider, dispatch action có thể diễn ra nhưng consumer không thấy feature state mong đợi.

### Sai lầm 13: “`provideMockStore` chứng minh reducer hoạt động”

Mock selector có thể trả một giá trị đã chuẩn bị sẵn cho component, không nhất thiết phản ánh reducer thật. Test logic reducer bằng hàm thuần, test end-to-end Store bằng `provideStore`/`provideState` và Effects ở tầng phù hợp.

### Sai lầm 14: “Gõ dấu cách cũng phải bị trim ngay trong input”

Nếu state đã trim và input được bind lại mỗi lần gõ, người dùng có thể khó nhập từ khóa nhiều từ. Tách draft UI khỏi query đã commit, hoặc chốt thay đổi theo `change`/submit thay vì ép chuẩn hóa sau từng phím.

### Sai lầm 15: “Một action kết quả nên luôn ghi đè state bất kể nguồn”

Khi có nhiều GET, cache hoặc tài khoản, action `loadSucceeded` có thể đến muộn. Dùng `switchMap` cho một nguồn latest-wins hoặc `requestId`/session scope khi có nhiều producer, tránh dữ liệu cũ được coi là của lượt mới.

### Sai lầm 16: “Bật DevTools nghĩa là mọi tác vụ có thể undo”

Time travel điều khiển lịch sử state ở client, không quay ngược database transaction hay email đã gửi. Action/state log cũng không nên chứa token hoặc dữ liệu nhạy cảm.

## 27. Bài tập thực hành: lần theo một action tới hai consumer

**Đề bài được chia thành các tình huống độc lập**. Dùng dữ liệu mẫu và hợp đồng state ở phần 4–7; không cộng số GET hoặc chuỗi action từ tình huống này sang tình huống khác.

### Tình huống A — Thay bộ lọc và đánh dấu yêu thích

Khởi tạo Store ở `S0` rồi giả lập GET trả đủ `SAMPLE_COURSES`.

**Các bước:**

1. Dispatch `entered`; kiểm tra `status='loading'` và `courses=[]`.
2. Dispatch `loadSucceeded({courses:SAMPLE_COURSES})`; xác nhận `status='ready'` và cả ba khóa học xuất hiện khi query rỗng.
3. Dispatch `queryChanged({query:'angular'})`; kiểm tra `selectVisibleCourses` chỉ còn C01.
4. Dispatch `favoriteToggled({courseId:'C01'})`; kiểm tra favoriteCount tăng lên 1 và C01 được đánh dấu.
5. Dispatch `queryChanged({query:'rxjs'})`; danh sách hiển thị chuyển sang C02 nhưng favoriteCount vẫn là 1.
6. Dispatch `queryChanged({query:' rxjs '})`; reducer trả lại cùng state reference, không tạo thay đổi không cần thiết.
7. Dispatch `favoriteToggled({courseId:'UNKNOWN'})`; kiểm tra state không đổi.

**Câu hỏi:** Ở bước 3, badge count có nên nhận emission mới không? Ở bước 4, projector `selectVisibleCourses` có cần lọc lại không? Một action có thể đã dispatch nhưng không khiến DOM nào đổi hay không?

### Tình huống B — Tải lại thành công, danh sách thay đổi

Trạng thái ban đầu độc lập: `courses=[C01,C02,C03]`, `query='rxjs'`, `favoriteIds=['C01']` và `status='ready'`.

1. Dispatch `retryClicked`; reducer đặt `status='loading'` nhưng **chưa** thay `courses`.
2. API trả `[C02,C03]` qua `loadSucceeded`.
3. Reducer lưu danh sách mới và xóa `C01` khỏi favoriteIds theo hợp đồng “API trả toàn bộ danh mục”.
4. Selector `selectVisibleCourses` hiển thị C02; badge count về 0.

**Câu hỏi:** Có được coi `courses=[]` trước response là “không tìm thấy khóa học” không? Nếu API thực tế chỉ trả trang 2, việc xóa C01 còn hợp lệ không? Nên sửa owner của favorite như thế nào trong trường hợp phân trang?

### Tình huống C — GET lỗi rồi retry

Trạng thái ban đầu độc lập: `idle`, chưa có dữ liệu.

1. Dispatch `entered` → loading.
2. GET #1 báo HTTP 503; Effect phát `loadFailed` → failed.
3. Dispatch `retryClicked` → loading.
4. GET #2 thành công với [C02] → ready.

**Nhiệm vụ:**

- Viết marble test cho action/error/success theo thời gian ảo.
- Đặt `catchError` đúng vị trí để luồng Effects nhận được bước 3.
- Dùng `HttpTestingController` cho GET #1 và GET #2, không gọi API thật.
- Xác nhận UI hiện failed **chỉ trong giai đoạn tương ứng**, không bị kẹt ở loading.

### Tình huống D — Reload khi GET trước chưa hoàn tất

Trạng thái ban đầu độc lập: GET A đang pending sau `entered`.

1. Dispatch `retryClicked` trước khi A trả dữ liệu.
2. Effect dùng `switchMap` unsubscribe inner GET A, bắt đầu GET B.
3. GET B trả [C02]; action `loadSucceeded` được dispatch.
4. GET A đáng lẽ trả [C01] sau đó.

**Câu hỏi:** Store cuối có nên chứa [C01] không? `TestRequest.cancelled` chứng minh điều gì? Nếu một websocket/service khác vẫn có thể dispatch action kết quả A, cần dùng requestId hoặc session scope ra sao?

### Tình huống E — Component không cập nhật dù action tồn tại

Sử dụng một reducer lỗi cố ý:

```ts
// Anti-pattern trong bài tập; phá readonly qua ép kiểu.
on(CatalogPageActions.favoriteToggled, (state, { courseId }) => {
  const ids = state.favoriteIds as string[];
  ids.push(courseId);
  return state;
});
```

**Nhiệm vụ:**

1. Chạy test reducer kiểm tra object/mảng cũ không bị mutate.
2. Quan sát selector `selectFavoriteCount` trước/sau action bằng Store thật.
3. Sửa reducer theo kiểu bất biến, bảo vệ ID trùng và ID không tồn tại.
4. Viết test DOM cho nút yêu thích và một badge độc lập.
5. Giải thích tại sao “thay OnPush bằng Default” không sửa lỗi gốc.

### Bảng kết quả để tự đối chiếu

| Tình huống | Kết quả đúng |
| --- | --- |
| A, sau query `angular` | Chỉ C01 hiển thị; count vẫn 0. |
| A, sau favorite C01 | C01 vẫn hiển thị; count từ 0 thành 1; `visibleCourses` không cần lọc lại nếu input không đổi. |
| A, sau query `rxjs` | Chỉ C02 hiển thị; count vẫn 1. |
| A, query `' rxjs '` lần nữa | Reducer trả state cũ vì trim ra cùng query. |
| A, favorite ID UNKNOWN | State giữ nguyên. |
| B, đang reload | `status='loading'`; dữ liệu cũ chưa bị ép thành `[]`. |
| B, response [C02,C03] | `ready`; visible=[C02], favoriteCount=0. |
| C, lỗi rồi retry | `loading → failed → loading → ready`; GET #2 được gửi thật. |
| D, GET A rồi GET B | Chỉ B được Effect phát thành action kết quả theo `switchMap`. |
| E, reducer mutate | Test bất biến/reference phải đỏ; sửa bằng tạo state/mảng mới. |

Không cần triển khai tất cả bài tập vào một test duy nhất. Reducer/selector unit test, Store integration test, DOM test và Effect/HTTP test có phạm vi riêng; **kết quả cuối chỉ đáng tin khi các ranh giới quan trọng đều được kiểm tra**.

## 28. Checklist khi thiết kế một luồng NgRx Store

1. **Chọn state có owner rõ:** dữ liệu dùng chung phù hợp Store; bản nháp popup/input có thể ở component Signal.
2. **Action có nghĩa:** nguồn `Catalog Page` hay `Catalog API` rõ ràng, payload serializable, không giấu HTTP response giả.
3. **Reducer thuần:** không HTTP, không navigation, không mutate input; state mới chỉ thay những trường liên quan.
4. **Bất biến nghiệp vụ:** favorite ID hợp lệ, status/error nhất quán, không lưu nhiều bản sao dữ liệu dẫn xuất.
5. **Feature đăng ký đúng:** `provideStore` và `provideState`/root reducer không bị thiếu hoặc trùng key.
6. **Selector nhỏ, chuyên biệt:** select count cho badge, select danh sách cho view; projector thuần, tận dụng memoization.
7. **Phân biệt action và emission:** action dispatch không bảo đảm mỗi selector có giá trị mới.
8. **Chọn consumer phù hợp:** `selectSignal` với template Signals; `store.select` với RxJS/AsyncPipe; tránh subscribe/copy thủ công không cần thiết.
9. **`OnPush` đúng cách:** template đọc Signal/AsyncPipe; không tắt OnPush để che một reducer mutate.
10. **Side effect có owner:** HTTP nằm ở service/Effects; output là action kết quả, reducer cập nhật state.
11. **Lỗi không làm chết Effect:** `catchError` trong inner request nếu phải tiếp tục xử lý action kế tiếp.
12. **Concurrency theo nghiệp vụ:** `switchMap` cho GET latest-wins; mutation cần chính sách khác và idempotency.
13. **Giữ kết quả đúng lượt:** với nhiều producer, có requestId/version/session scope nếu cần chặn response cũ.
14. **Không giả định DOM paint cùng dòng với dispatch:** kiểm thử view bằng công cụ Angular.
15. **Không nhân đôi HTTP:** một subscription có owner; đừng vừa Effect GET vừa component tự gọi API cho cùng action.
16. **Test theo lớp:** reducer, selector, Store, DOM, Effects marble và HTTP integration.
17. **Dọn subscription:** dùng AsyncPipe/Signals/takeUntilDestroyed theo lifecycle; trong test unsub các subscription tạo bằng tay.
18. **Debug theo nguyên nhân:** action → reducer → state → selector → consumer → DOM; dùng DevTools phù hợp.
19. **Tránh dữ liệu nhạy cảm:** không lưu token/secret vào action/state/log; reset/cache theo tài khoản.
20. **Thống nhất version:** API trong ví dụ dựa trên NgRx Store hiện đại; kiểm tra phiên bản Angular, NgRx, RxJS của dự án trước khi áp dụng.

## 29. Tổng kết: luồng một chiều, nhưng có nhiều thời điểm

NgRx Store làm cho đường đi của thay đổi trạng thái trở nên có thể giải thích được:

- **Component dispatch action** để ghi nhận ý định hoặc sự kiện. Action không phải một promise trả dữ liệu mới.
- **Reducer nhận action và state cũ**, trả state mới theo quy tắc bất biến; reducer **không** làm HTTP.
- **Store phát state** và **selectors dẫn xuất các giá trị consumer thực sự cần**, thường tận dụng memoization.
- **Consumer** dùng `store.selectSignal` hoặc `store.select`/`AsyncPipe` để phản ứng với selector; Angular cập nhật DOM theo change detection chứ không phải thông qua một lệnh imperative sửa HTML.
- Với **bất đồng bộ**, Effects lắng nghe action **sau khi reducers đã xử lý**, gọi API và phát một action kết quả quay lại Store. Mỗi lượt load có thể tạo chuỗi `loading → ready` hoặc `loading → failed`.
- **Một action không nhất thiết làm mọi selector phát**; một thay đổi state không đồng nghĩa toàn bộ DOM được vẽ lại.
- **Kiểm thử phải bám vào chuỗi nguyên nhân:** reducer/selector thuần, action→Store, DOM events và action→Effect→HTTP→action kết quả.

### Tài liệu chính thức để đối chiếu theo phiên bản

- [NgRx Store — tổng quan, action/reducer/selector và thứ tự Effects](https://ngrx.io/guide/store).
- [NgRx Actions](https://ngrx.io/guide/store/actions).
- [NgRx Reducers](https://ngrx.io/guide/store/reducers).
- [NgRx Selectors](https://ngrx.io/guide/store/selectors).
- [NgRx Effects — functional effects, handling errors, provideEffects](https://ngrx.io/guide/effects).
- [NgRx Store API Reference — createFeature, provideState, selectSignal](https://ngrx.io/api).
- [NgRx testing: provideMockStore](https://ngrx.io/api/store/testing/provideMockStore).
- [NgRx SignalStore — kiến trúc khác với Store truyền thống](https://ngrx.io/guide/signals/signal-store).
- [Angular Signals](https://angular.dev/guide/signals).

**Nguyên tắc cuối:** hãy lần theo **sự kiện → action → reducer → state → selector → consumer**. Khi có HTTP, thêm **Effect → action kết quả → reducer** vào cùng chuỗi. Mỗi mắt xích phải có trách nhiệm rõ, không được mutate dữ liệu ngoài luồng, và được kiểm thử tại đúng thời điểm mà kết quả của nó có thể quan sát được.
