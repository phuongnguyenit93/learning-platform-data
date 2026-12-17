# Xử lý state chưa khởi tạo và thực thể không tồn tại

Người dùng mở URL `/courses/C-101`. Component Angular gọi selector NgRx để lấy khóa học có ID `C-101`, nhưng giá trị nhận được lúc đầu là `undefined`. Có phải khóa học **không tồn tại**? Chưa chắc. Feature Store có thể chưa được cung cấp, state đã khởi tạo nhưng HTTP chưa chạy, HTTP đang tải, entity chưa được cache, dữ liệu đã bị xóa, hoặc server vừa trả `404 Not Found`. Các tình huống ấy cần **giao diện, quyền retry và cách xử lý lỗi khác nhau**.

Một selector viết vội:

```ts
const selectCourseTitle = createSelector(
  selectCourseEntities,
  entities => entities['C-101']!.title
);
```

có thể ném lỗi khi entity chưa được nạp. Ngược lại, biến mọi `undefined` thành thông báo “Không tìm thấy khóa học” có thể khiến người dùng thấy **404 giả** ngay trong lúc loading, che mất bug đăng ký feature, hoặc xóa dữ liệu đã tồn tại trong một phiên tải mới.

Bài thuộc chương **Selector** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy yêu cầu cũ và kiểm thử những chuyển đổi trạng thái. Trọng tâm là thiết kế **selector an toàn và có nghĩa nghiệp vụ** khi feature/state/entity chưa sẵn sàng; HTTP, Router, Signals và Effects xuất hiện để làm rõ nguồn của những trạng thái đó.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **feature chưa được đăng ký**, **state đã có giá trị khởi tạo**, **chưa yêu cầu tải**, **đang tải**, **đã tải nhưng danh sách rỗng**, **entity không nằm trong cache**, **server xác nhận 404**, và **lỗi HTTP khác**.
2. Sử dụng `createFeatureSelector`, `createSelector` và `@ngrx/entity` với kiểu `Course | undefined` đúng nghĩa, không lạm dụng non-null assertion `!`.
3. Thiết kế selector trả về **discriminated union view model** để template xử lý đủ nhánh `idle/loading/ready/not-found/error`.
4. Hiểu tại sao một feature cung cấp bằng lazy route có thể chưa tồn tại trong root Store; không che lỗi cấu hình bằng `?? initialState` một cách tùy tiện.
5. Xử lý ID chưa có trong route, ID không hợp lệ, entity chưa cache, kết quả HTTP 404/403/500 và request cũ trả muộn.
6. Tạo selector tham số hóa theo ID ổn định, hiểu memoization theo tham chiếu và tránh tạo selector mới liên tục ở getter/template.
7. Dùng NgRx Effects `switchMap`, Angular `toSignal` và `HttpTestingController` để kiểm tra state và vòng đời HTTP.
8. Viết unit test selector/reducer, test tích hợp Store/Effects và bài tập phân tích state thiếu.

## 2. Một giá trị `undefined` có thể có nhiều nguyên nhân

Giả sử entity dictionary:

```ts
type Course = {
  readonly id: string;
  readonly title: string;
};

const entities: Record<string, Course> = {
  'C-202': { id: 'C-202', title: 'RxJS căn bản' }
};

const course = entities['C-101'];
// Course | undefined; chưa thể kết luận server trả 404.
```

Ở thời điểm này, `C-101` chỉ **không có trong dictionary đang đọc**. Muốn kết luận “khóa học không tồn tại”, ta cần một bằng chứng từ nguồn có thẩm quyền, ví dụ API trả `404` cho đúng request ID khi phiên và quyền truy cập đã được xác định.

### 2.1. Bảng phân biệt trạng thái

| Tình huống | Feature Store | Entity C-101 | Bằng chứng có được | UI phù hợp |
| --- | --- | --- | --- | --- |
| Lazy feature chưa được provide | Chưa có | Không thể đọc an toàn | Chưa có feature slice | Trạng thái unavailable hoặc lỗi cấu hình, không phải 404 |
| Feature vừa tạo | Có, `status='idle'` | `undefined` | Chưa yêu cầu tải | “Chưa tải dữ liệu” hoặc kích hoạt load |
| Đã dispatch load | Có, `status='loading'` | Có thể `undefined` | Request đang chờ | Spinner, không hiện 404 |
| Cache thiếu ID | Có | `undefined` | Chỉ biết chưa cache ID này | Có thể load chi tiết theo ID |
| GET danh sách thành công nhưng rỗng | Có, `status='success'` | `undefined` | Danh sách theo **query cụ thể** rỗng | “Không có kết quả” cho query đó; chưa đủ chứng minh ID không tồn tại toàn hệ thống |
| GET chi tiết `/courses/C-101` trả 404 | Có, `status='not-found'` | Có thể `undefined` | API xác nhận không thấy chi tiết ID | Trang “Không tìm thấy” |
| GET chi tiết bị từ chối 403 | Có, `status='error'` | Không hiển thị | Không có quyền xem | Trang lỗi quyền/đăng nhập theo chính sách |
| GET chi tiết lỗi 503 hoặc mất mạng | Có, `status='error'` | Không kết luận | Chưa tải thành công | Lỗi có nút thử lại |
| Route ID đổi C-101 → C-202 | Có | Cache có thể chứa C-101 | Identity của view đã đổi | Không giữ C-101 như dữ liệu của C-202 |

**Điểm then chốt:** `entities[id] === undefined` là một **tình trạng cache**. `status === 'not-found'` phải là **kết quả nghiệp vụ có nguồn gốc rõ ràng**. Hai ý nghĩa này không thể thay thế nhau.

### 2.2. State chưa khởi tạo không đồng nghĩa feature chưa đăng ký

NgRx Store thường khởi tạo state cho reducer ngay khi feature được đăng ký. Ví dụ:

```ts
const initialState = {
  status: 'idle' as const,
  entities: {},
  ids: []
};
```

State `idle` ở đây **đã tồn tại** và hợp lệ, chỉ chưa có dữ liệu. Trái lại, nếu lazy route chưa được activate, `provideState('courses', coursesReducer)` có thể chưa đăng ký feature `courses` vào Store root. Gọi selector giả định slice này luôn tồn tại **trước khi registration** có thể sinh warning hoặc lỗi khi projector đọc thuộc tính của `undefined`.

Không gọi cả hai là “initial state chưa có” rồi dùng chung một fallback. Một cái là **trạng thái nghiệp vụ dự kiến**, một cái là **phạm vi DI/feature registration**.

### 2.3. Bốn giá trị dễ nhầm

```ts
type Example = {
  course?: Course;            // optional: có thể undefined
  selectedId: string | null;  // null: chưa chọn ID theo contract
  items: ReadonlyArray<Course>;
  loaded: boolean;
};

const current: Example = {
  selectedId: null,
  items: [],
  loaded: false
};
```

- `undefined`: có thể là key không tồn tại trong dictionary/optional property.
- `null`: thường là giá trị **đã được định nghĩa có chủ đích** như “chưa chọn ID”.
- `[]`: collection hợp lệ nhưng rỗng; chưa nói tải đã xong hay chưa.
- `loaded=false`: metadata cần có nếu UI phải phân biệt “chưa tải” và “đã tải rỗng”.

Không có primitive nào tự suy ra HTTP success/404. **State contract phải mang thông tin đó.**

## 3. Những selector dễ lỗi và cách sửa

### 3.1. Non-null assertion `!` chỉ tắt cảnh báo TypeScript

```ts
// Sai: bỏ qua undefined ở runtime.
const selectTitleUnsafe = createSelector(
  selectCourseEntities,
  entities => entities['C-101']!.title
);
```

`!` không thêm kiểm tra runtime. Nếu `entities['C-101']` thật sự thiếu, đọc `title` sẽ ném `TypeError`. Điều này có thể xảy ra vào **lần render đầu**, trước khi HTTP hoàn tất.

Sửa đơn giản cho một selector **đọc cache**:

```ts
const selectCourseTitleMaybe = createSelector(
  selectCourseEntities,
  entities => entities['C-101']?.title
);
// string | undefined; không tự suy thành "Không tìm thấy".
```

Optional chaining giải quyết **sự cố dereference**, chứ chưa giải quyết **ý nghĩa nghiệp vụ của absence**. View model ở mục 7 sẽ làm phần đó.

### 3.2. Fallback giả lập kết quả thật

```ts
// Anti-pattern: biến thiếu dữ liệu thành một entity trông như có thật.
const selectCourseBad = createSelector(
  selectCourseEntities,
  entities => entities['C-101'] ?? {
    id: 'C-101',
    title: '(không tìm thấy)'
  }
);
```

Consumer thấy một `Course` hợp lệ về kiểu nên có thể render nút “Đăng ký khóa học” cho một thực thể giả. Nếu cần fallback hiển thị tiêu đề, hãy để **template/view model** xử lý trạng thái, không tạo dữ liệu nghiệp vụ bịa đặt.

Tương tự:

```ts
// Sai về semantics:
const selectIsNotFound = createSelector(
  selectCourseEntities,
  entities => !entities['C-101']
);
```

Giá trị true chỉ chứng minh cache không có entity, không chứng minh server đã trả 404. Nếu ứng dụng vừa khởi tạo, selector này báo “not found” ngay lập tức.

### 3.3. Dùng `filter(Boolean)` có thể che mất các trạng thái quan trọng

Một pattern hay gặp:

```ts
// Chỉ cho giá trị Course tồn tại đi tiếp.
store.select(selectCourseById('C-101')).pipe(
  filter((course): course is Course => course !== undefined)
);
```

Lọc `undefined` có thể hữu ích với một consumer chỉ cần **dữ liệu hợp lệ đã có**. Nhưng nếu đây là **nguồn dữ liệu duy nhất của trang**, nó khiến UI không bao giờ nhận được thông báo rằng course đã bị xóa, request thất bại, hay người dùng đổi sang ID chưa có. Subscriber có thể tiếp tục giữ Course cũ đến vô hạn.

Thay vì lọc mọi absence, hãy chuyển trạng thái thông qua một `CourseDetailVm` có `kind` rõ ràng. Khi cần tạm bỏ giá trị chưa có, giới hạn `filter` ở một tác vụ cụ thể và bảo đảm có luồng state/error độc lập.

## 4. Xây dựng state chuẩn hóa với NgRx Entity

Ví dụ xuyên suốt: API chi tiết `GET /api/courses/:id` trả `Course`, trả `404` nếu không tìm thấy bản ghi theo hợp đồng, hoặc trả lỗi khác khi không thể tải. Chỉ có **một course detail request active** cho màn hình tại một thời điểm.

### 4.1. Entity và state có metadata

Tệp `courses.model.ts`:

```ts
export interface Course {
  readonly id: string;
  readonly title: string;
  readonly summary: string;
}

export type LoadStatus =
  | 'idle'
  | 'loading'
  | 'success'
  | 'not-found'
  | 'error';
```

Tệp `courses.reducer.ts`:

```ts
import { createEntityAdapter, EntityState } from '@ngrx/entity';
import { createReducer, on } from '@ngrx/store';
import type { Course, LoadStatus } from './courses.model';
import {
  courseRequested, courseLoaded, courseMissing,
  courseLoadFailed, coursesCleared
} from './courses.actions';

export interface CoursesState extends EntityState<Course> {
  readonly activeId: string | null;
  readonly status: LoadStatus;
  readonly error: string | null;
}

export const coursesAdapter = createEntityAdapter<Course>({
  selectId: course => course.id
});

export const initialCoursesState: CoursesState =
  coursesAdapter.getInitialState({
    activeId: null,
    status: 'idle' as LoadStatus,
    error: null as string | null
  });

export const coursesReducer = createReducer(
  initialCoursesState,
  on(courseRequested, (state, { id }): CoursesState => ({
    ...state,
    activeId: id,
    status: 'loading',
    error: null
  })),
  on(courseLoaded, (state, { id, course }): CoursesState => {
    if (state.activeId !== id || course.id !== id) return state;

    return coursesAdapter.upsertOne(course, {
      ...state,
      status: 'success',
      error: null
    });
  }),
  on(courseMissing, (state, { id }): CoursesState =>
    state.activeId === id
      ? { ...state, status: 'not-found', error: null }
      : state
  ),
  on(courseLoadFailed, (state, { id, message }): CoursesState =>
    state.activeId === id
      ? { ...state, status: 'error', error: message }
      : state
  ),
  on(coursesCleared, (): CoursesState => initialCoursesState)
);
```

**Các quyết định trong reducer:**

1. `initialCoursesState` có `entities={}`, `ids=[]`, `activeId=null`, `status='idle'`: đây là **state đã được đăng ký và khởi tạo**, không phải null root.
2. `courseRequested` đặt `activeId` và `loading`. Nó không xóa cache các Course khác, nhưng view model sẽ không hiển thị Course thuộc ID cũ.
3. `courseLoaded` dùng `upsertOne` để cập nhật bất biến đúng entity khi response hợp lệ.
4. `courseMissing` chỉ được dispatch khi API chi tiết xác nhận **404** cho request đó.
5. `courseLoadFailed` không dùng để biểu diễn 404: nó chứa lỗi khác, chẳng hạn 403, 503 hoặc mất mạng.
6. Các action kết quả có `id` khác `activeId` bị bỏ qua, tạo lớp phòng vệ trước response chậm của **ID khác**.
7. `coursesCleared` reset khi phiên kết thúc hoặc dữ liệu cần bị vô hiệu hóa; không để cache người dùng trước sống qua phiên mới.

**Giới hạn rõ ràng:** so sánh `activeId` chỉ loại bỏ response **khác ID**. Nếu hai request cùng ID có thể chạy song song, cần thêm `requestId`/generation hoặc serialize/newest-wins; mục 11 giải thích. Không mặc định so ID đã giải mọi race.

### 4.2. Action tách request, success, 404 và error

Tệp `courses.actions.ts`:

```ts
import { createAction, props } from '@ngrx/store';
import type { Course } from './courses.model';

export const courseRequested = createAction(
  '[Course Page] Course Requested',
  props<{ id: string }>()
);

export const courseLoaded = createAction(
  '[Courses API] Course Loaded',
  props<{ id: string; course: Course }>()
);

export const courseMissing = createAction(
  '[Courses API] Course Not Found',
  props<{ id: string }>()
);

export const courseLoadFailed = createAction(
  '[Courses API] Course Load Failed',
  props<{ id: string; message: string }>()
);

export const coursesCleared = createAction(
  '[Auth] Courses Cleared'
);
```

Tên action là một phần của **hợp đồng quan sát**: khi mở NgRx Devtools, ta nhìn được `Course Not Found` khác với `Course Load Failed`. Reducer quyết định trạng thái; selector **không tự đoán** nguyên nhân một entity bị thiếu.

### 4.3. Tại sao `not-found` không lấy từ adapter?

`@ngrx/entity` giúp chuẩn hóa `ids`/`entities` và cập nhật bất biến; nó **không quản lý semantic 404 HTTP**. `entities[id]` chỉ trả `Course | undefined`. NgRx Entity không biết một ID chưa được nạp, đã bị xóa có chủ đích, thuộc page khác hay server không có.

Vì thế status từ request và dictionary của entity cần được đọc **cùng nhau** khi tạo view model.

## 5. Selector nền tảng: giữ kiểu `Course | undefined` đúng nghĩa

Tệp `courses.selectors.ts`:

```ts
import {
  createFeatureSelector, createSelector
} from '@ngrx/store';
import type { Course } from './courses.model';
import { coursesAdapter } from './courses.reducer';
import type { CoursesState } from './courses.reducer';

export const selectCoursesState =
  createFeatureSelector<CoursesState>('courses');

const adapterSelectors =
  coursesAdapter.getSelectors(selectCoursesState);

export const selectCourseIds = adapterSelectors.selectIds;
export const selectCourseEntities = adapterSelectors.selectEntities;
export const selectAllCourses = adapterSelectors.selectAll;
export const selectCourseTotal = adapterSelectors.selectTotal;

export const selectCourseById = (id: string) =>
  createSelector(
    selectCourseEntities,
    entities => entities[id]
  );

export const selectCoursesStatus = createSelector(
  selectCoursesState,
  state => state.status
);
```

**Kiểu của `selectCourseById('C-101')`** phản ánh thực tế: giá trị có thể là `Course | undefined`. Không làm hẹp bằng `as Course` chỉ để template dễ viết. Nếu consumer chỉ hiển thị tên một Course đã có, dùng `course?.title`; nếu consumer cần phân biệt loading/404/error, dùng selector view model ở mục 7.

### 5.1. Feature key phải đúng

`createFeatureSelector<CoursesState>('courses')` kỳ vọng reducer đăng ký dưới key **`courses`**:

```ts
provideStore({ courses: coursesReducer });
```

Nếu một app dùng:

```ts
// Sai so với selector trên:
provideStore({ courseData: coursesReducer });
```

thì `state.courses` không có. Khi đó selector có thể nhận `undefined` hoặc phát warning về feature không tồn tại; những projector tiếp tục đọc `state.status` sẽ lỗi. Đừng xử lý tình huống này bằng cách hiển thị **“Không tìm thấy C-101”**; đó là **lỗi cấu hình hoặc scope feature**.

### 5.2. Selector chỉ đọc, không tự fetch

`createSelector` memoize phép dẫn xuất từ input selectors. Projector phải là **hàm thuần**:

```ts
// KHÔNG NÊN:
export const selectUnsafe = createSelector(
  selectCourseEntities,
  entities => {
    if (!entities['C-101']) {
      // Không gọi HttpClient/dispatch/subscribe tại projector.
      // this.http.get(...).subscribe(...);
    }
    return entities['C-101'];
  }
);
```

Projector có thể được tính lại, chạy trong các ngữ cảnh test khác nhau hoặc được memoize. Gọi HTTP/dispatch ở đây làm hành vi phụ thuộc vào **ai đọc selector và lúc nào**, phá ranh giới kiến trúc. Để Effects/command xử lý tải dữ liệu, selector chỉ phân loại snapshot đang có.

## 6. Feature chưa được đăng ký: điều kiện tiên quyết của selector

### 6.1. Cấu hình root Store luôn có feature

Đối với một ứng dụng nhỏ muốn Course Store có mặt ngay khi khởi động, cấu hình:

```ts
// app.config.ts
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { coursesReducer } from './courses.reducer';
import { CoursesEffects } from './courses.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore({ courses: coursesReducer }),
    provideEffects(CoursesEffects)
  ]
};
```

Sau khi app bootstrap thành công, `selectCoursesState` có thể kỳ vọng slice `courses` tồn tại. `status='idle'` là một state được khởi tạo hợp lệ; `entities['C-101']` có thể undefined và vẫn bình thường.

### 6.2. Lazy feature chỉ tồn tại khi router cung cấp provider

Ứng dụng lớn có thể dùng root Store trống và cung cấp feature tại route:

```ts
// app.config.ts — phương án lazy, KHÔNG dùng đồng thời
// với root provideStore({ courses: ... }) phía trên.
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore } from '@ngrx/store';

export const appConfig: ApplicationConfig = {
  providers: [
    provideStore(),
    provideHttpClient()
  ]
};
```

```ts
// app.routes.ts
import { Routes } from '@angular/router';
import { provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { CoursesEffects } from './courses.effects';
import { coursesReducer } from './courses.reducer';
import { CourseDetailComponent } from './course-detail.component';

export const routes: Routes = [
  {
    path: 'courses/:courseId',
    component: CourseDetailComponent,
    providers: [
      provideState('courses', coursesReducer),
      provideEffects(CoursesEffects)
    ]
  }
];
```

Khi route cung cấp feature được kích hoạt, component thuộc scope đó có thể dùng `selectCoursesState`. Tuy nhiên, một **toolbar global** ở app root có thể đọc selector này **trước khi route đăng ký feature**, hoặc khi route chưa từng được vào. Đó là hoàn cảnh phải có contract **feature optional** riêng.

**Không giải quyết bằng cách đăng ký reducer một lần ở root, một lần ở route** với cùng key. Nếu feature cần dùng toàn app, hãy chọn root provider. Nếu feature theo route, consumer ngoài route phải chấp nhận “chưa có feature” hoặc dùng một nguồn state khác. Cần lưu ý lifecycle của route injectors và route reuse không nhất thiết trùng với “navigation đã đi khỏi”; đừng dựa vào suy đoán thời điểm tự remove feature.

### 6.3. Optional feature selector dành cho consumer ngoài feature

Thay vì dùng `createFeatureSelector<CoursesState>('courses')` rồi lập tức truy cập `.status` khi chưa bảo đảm slice, ta có thể thiết kế selector đọc **optional root slice** cho một UI thực sự cho phép feature vắng mặt.

```ts
// optional-courses.selectors.ts
import { createSelector } from '@ngrx/store';
import type { CoursesState } from './courses.reducer';

// Mô hình root state của consumer cho phép feature lazy chưa đăng ký.
export interface OptionalRootState {
  readonly courses?: CoursesState;
}

export const selectMaybeCoursesState = (
  root: OptionalRootState
): CoursesState | undefined => root.courses;

export type FeatureAvailability =
  | { readonly kind: 'feature-unavailable' }
  | {
      readonly kind: 'feature-available';
      readonly status: CoursesState['status'];
    };

export const selectFeatureAvailability = createSelector(
  selectMaybeCoursesState,
  (feature): FeatureAvailability =>
    feature === undefined
      ? { kind: 'feature-unavailable' }
      : { kind: 'feature-available', status: feature.status }
);
```

**Vì sao không gọi đây là “Not Found”?** `feature-unavailable` nói rằng **slice NgRx chưa có trong Store root đang được đọc**. Nó không có bất kỳ bằng chứng nào về Course C-101. UI global có thể hiển thị “Tính năng chưa được mở” hoặc bỏ qua widget; không nên phát thông báo “Khóa học không tồn tại”.

**Điều kiện sử dụng:** cách đọc `root.courses` phù hợp cho optional feature **có chủ đích**. Nếu trang Course được route đảm bảo đã cung cấp feature mà vẫn nhận `undefined`, đó nhiều khả năng là bug DI/feature key, cần báo lỗi hoặc sửa cấu hình. Đừng âm thầm ép `undefined` thành `initialCoursesState`:

```ts
// DỄ CHE BUG (không khuyến nghị dùng toàn app):
const selectPretendFeature = createSelector(
  (root: OptionalRootState) => root.courses,
  feature => feature ?? initialCoursesState
);
```

Fallback khiến “feature chưa đăng ký” trông như `idle`; các phần khác có thể gửi action không được reducer nào xử lý và màn hình đứng mãi ở “chưa tải”. Với lỗi cấu hình, **fail rõ ràng** hoặc một trạng thái unavailable chuyên biệt thường tốt hơn.

### 6.4. Lazy loading không phải lời giải tự động cho “state null”

Nếu sử dụng Router lazy loaded component, việc Angular tải module/route code và việc NgRx đăng ký `provideState` là hai bước của kiến trúc. Component dùng feature selector phải được đặt ở nơi bảo đảm provider đã sẵn sàng trước khi đọc. Nếu service được provide ở root, nó có thể sống lâu hơn route và đọc feature khi đã bị tháo hoặc chưa được tạo. 

**Quy tắc:** định nghĩa **owner của feature state** và **consumer nào được đọc nó trước/sau activation**. Chỉ dùng kiểu optional cho nơi được phép không có feature; không phủ một `?.` lên tất cả selector rồi coi là xử lý xong.

## 7. Selector view model: phân biệt `idle/loading/ready/not-found/error`

Đây là phần quan trọng nhất. UI cần một **view model có nghĩa**, không chỉ một `Course | undefined`.

### 7.1. Dùng discriminated union để buộc xử lý đủ nhánh

Tệp `course-detail.vm.ts`:

```ts
import type { Course } from './courses.model';

export type CourseDetailVm =
  | {
      readonly kind: 'invalid-id';
      readonly id: null;
    }
  | {
      readonly kind: 'idle';
      readonly id: string;
    }
  | {
      readonly kind: 'loading';
      readonly id: string;
    }
  | {
      readonly kind: 'ready';
      readonly id: string;
      readonly course: Course;
    }
  | {
      readonly kind: 'not-found';
      readonly id: string;
    }
  | {
      readonly kind: 'error';
      readonly id: string;
      readonly message: string;
    };
```

Không đặt `course: Course | null` trên **mọi** nhánh rồi bắt template kiểm tra hai điều kiện. Với discriminated union, chỉ nhánh `ready` có `course`, còn `not-found` có bằng chứng từ status API; compiler có thể giúp phát hiện UI truy cập dữ liệu ở nhánh không hợp lệ.

### 7.2. Projector không suy `404` từ dictionary thiếu

Tệp `course-detail.selectors.ts` (tách khỏi các selector nền tảng):

```ts
import { createSelector } from '@ngrx/store';
import type { CourseDetailVm } from './course-detail.vm';
import { selectCoursesState } from './courses.selectors';

// Selector factory: tạo MỘT selector cho mỗi ID mà consumer chọn.
export const selectCourseDetailVm = (
  requestedId: string | null
) => createSelector(
  selectCoursesState,
  (state): CourseDetailVm => {
    if (!requestedId || requestedId.trim().length === 0) {
      return { kind: 'invalid-id', id: null };
    }

    // View không được nhầm state của ID khác với ID hiện tại.
    if (state.activeId !== requestedId) {
      return { kind: 'idle', id: requestedId };
    }

    switch (state.status) {
      case 'idle':
        return { kind: 'idle', id: requestedId };

      case 'loading':
        return { kind: 'loading', id: requestedId };

      case 'not-found':
        return { kind: 'not-found', id: requestedId };

      case 'error':
        return {
          kind: 'error',
          id: requestedId,
          message: state.error ?? 'Không tải được khóa học.'
        };

      case 'success': {
        const course = state.entities[requestedId];
        if (course === undefined) {
          // Trạng thái inconsistent: API đã báo success nhưng entity thiếu.
          // Đây KHÔNG phải bằng chứng server 404.
          return {
            kind: 'error',
            id: requestedId,
            message: 'Dữ liệu đã tải không khớp trạng thái Store.'
          };
        }
        return { kind: 'ready', id: requestedId, course };
      }
    }
  }
);
```

Selector factory được đặt ở `course-detail.selectors.ts`, nên nó import `selectCoursesState` từ `courses.selectors.ts` hợp lệ. Trong một codebase muốn gộp hai tệp, chỉ cần bỏ import trỏ tới chính tệp đó và sử dụng biến đã được định nghĩa trong cùng module.

**Điều cốt lõi là thứ tự phân loại:**

1. Không có ID hợp lệ → `invalid-id`, không gọi API.
2. State đang phục vụ ID khác → `idle` của ID đang hỏi, không mượn dữ liệu cũ.
3. Status `loading` → UI chờ, dù entity chưa có.
4. Status `not-found` → server đã xác nhận 404 cho **đúng request**.
5. Status `error` → UI hiển thị thông báo/retry, không giả làm 404.
6. Status `success` + entity tồn tại → `ready`; nếu không có entity, đó là **vi phạm bất biến** hoặc bug mapping state, cần thông báo lỗi nội bộ.

### 7.3. Nếu không có `activeId` thì chuyện gì xảy ra?

Giả sử Store cache đã có `C-101`, nhưng route mới yêu cầu `C-202`. Một selector chỉ gọi `selectCourseById('C-202')` trả undefined; UI không biết cần loading hay not-found. Trong mô hình hiện tại, `activeId` mang **request identity** của màn hình, nên:

```text
Store: activeId=C-101, status=success, entities={C-101:...}
Route: C-202
selectCourseDetailVm(C-202) => {kind:'idle', id:'C-202'}
dispatch courseRequested({id:'C-202'})
Store: activeId=C-202, status=loading
selectCourseDetailVm(C-202) => {kind:'loading', id:'C-202'}
GET C-202 trả Course => {kind:'ready', course:C-202}
```

Không có “flash” hiện C-101 dưới URL C-202. Nếu app muốn giữ dữ liệu cũ *trong khi refresh cùng ID*, hãy tạo một nhánh `refreshing` có `course` và điều kiện `sameId`, không giữ stale course của ID khác.

### 7.4. TypeScript buộc người dùng selector xử lý đúng

```ts
function screenMessage(vm: CourseDetailVm): string {
  switch (vm.kind) {
    case 'invalid-id':
      return 'Đường dẫn không có ID khóa học hợp lệ.';
    case 'idle':
      return 'Đang chuẩn bị tải dữ liệu.';
    case 'loading':
      return 'Đang tải khóa học...';
    case 'ready':
      return vm.course.title;
    case 'not-found':
      return 'Khóa học không tồn tại hoặc không tìm thấy.';
    case 'error':
      return vm.message;
  }
}
```

Nếu sau này bổ sung `'forbidden'` hay `'refreshing'`, hãy sửa union và các consumer thay vì âm thầm rơi vào một fallback mơ hồ. Trong codebase nghiêm ngặt có thể dùng kiểm tra `never` ở nhánh `default` để kiểm soát exhaustiveness khi thêm state mới.

## 8. NgRx Effect: chỉ `404` mới phát action `courseMissing`

Selector **không gửi request** và **không đoán HTTP status**. Nguồn dữ liệu có thẩm quyền là Effect dùng `HttpClient`; nó phân loại kết quả để reducer cập nhật metadata, rồi selector mới ánh xạ sang view model.

Tệp `courses.effects.ts`:

```ts
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  catchError, map, of, switchMap, takeUntil
} from 'rxjs';
import type { Course } from './courses.model';
import {
  courseRequested, courseLoaded, courseMissing,
  courseLoadFailed, coursesCleared
} from './courses.actions';

@Injectable()
export class CoursesEffects {
  private readonly http = inject(HttpClient);
  private readonly actions$ = inject(Actions);

  readonly loadDetail$ = createEffect(() =>
    this.actions$.pipe(
      ofType(courseRequested),
      switchMap(({ id }) =>
        this.http.get<Course>(
          '/api/courses/' + encodeURIComponent(id)
        ).pipe(
          // Validate tối thiểu: 2xx nhưng ID sai không được treo loading.
          map(course =>
            course && course.id === id
              ? courseLoaded({ id, course })
              : courseLoadFailed({
                  id,
                  message: 'API trả về sai mã khóa học.'
                })
          ),
          catchError((error: unknown) => {
            if (error instanceof HttpErrorResponse &&
                error.status === 404) {
              return of(courseMissing({ id }));
            }

            const message =
              error instanceof HttpErrorResponse &&
              error.status === 403
                ? 'Bạn không có quyền xem khóa học này.'
                : 'Không tải được dữ liệu. Hãy thử lại.';

            return of(courseLoadFailed({ id, message }));
          }),
          takeUntil(this.actions$.pipe(ofType(coursesCleared)))
        )
      )
    )
  );
}
```

### 8.1. Một GET 404, một trạng thái `not-found`

```text
courseRequested(C-101)
       |
       +--> reducer: activeId=C-101, status=loading
       |
       +--> Effect: GET /api/courses/C-101
                         |
                         +--> HTTP 200 + Course
                         |    courseLoaded(C-101,Course)
                         |    status=success
                         |    selectCourseDetailVm => ready
                         |
                         +--> HTTP 404
                         |    courseMissing(C-101)
                         |    status=not-found
                         |    selectCourseDetailVm => not-found
                         |
                         +--> HTTP 403/503/status 0
                              courseLoadFailed(C-101,message)
                              status=error
                              selectCourseDetailVm => error
```

**Quan trọng:** nếu backend **cố ý** trả 404 cho cả đối tượng tồn tại nhưng người dùng không có quyền (chính sách chống enumeration), UI vẫn có thể hiển thị not-found vì đó là **hợp đồng API**; client không tự suy được bản chất của dữ liệu. Nếu backend trả 403, đừng biến nó thành 404 chỉ vì `entities[id]` đang undefined.

### 8.2. Vì sao `switchMap` hợp lý với GET?

Người dùng điều hướng C-101 → C-202 trong lúc GET C-101 đang chờ. `switchMap` unsubscribe HTTP cũ và bắt đầu GET của C-202. Với Angular `HttpClient`, unsubscribe yêu cầu hủy tác vụ phía client; response cũ không còn được chuyển tới subscriber đã bị hủy.

Tuy nhiên, **hủy subscription không đồng nghĩa server chưa xử lý request**. Đối với GET đọc dữ liệu, việc loại bỏ kết quả cũ là chính sách hợp lý. Đối với POST/PATCH/DELETE, không sao chép `switchMap` máy móc: thao tác ghi đã đến server có thể không đảo ngược khi client unsubscribe.

### 8.3. Tại sao `catchError` phải ở trong inner?

`catchError` nằm trong `this.http.get(...).pipe(...)` nên nếu một GET lỗi, Effect phát action `courseLoadFailed` rồi tiếp tục chờ `courseRequested` tiếp theo. Nếu đặt `catchError` sau `switchMap` trên toàn stream `actions$` mà trả `of(failure)`, outer stream có thể hoàn tất và không tiếp tục xử lý command kế tiếp theo cách bạn mong đợi.

### 8.4. Logout và trạng thái chưa khởi tạo

`coursesCleared` hủy GET pending và reset `courses` về `initialCoursesState`. Từ đây selector cho C-101 trả `idle`, **không** phải `not-found`. Session coordinator cũng cần đảm bảo không tiếp tục phát `courseRequested` cho dữ liệu riêng sau logout; action này chỉ reset Store, không thay thế xác thực/ủy quyền API.

Nếu `CoursesState` là cache dùng cho nhiều tài khoản/tenant, phải reset hoặc phân vùng dữ liệu khi đổi phiên. Không cho user B đọc cached Course mà user A đã tải nếu dữ liệu đó có quyền truy cập khác nhau.

### 8.5. Response thành công nhưng ID sai thì sao?

Effect mẫu đã kiểm `course.id === id` và chuyển response không đúng hợp đồng thành `courseLoadFailed`. Reducer vẫn kiểm ID như lớp phòng vệ cuối cùng. Nếu chỉ để reducer bỏ action `courseLoaded` có ID sai mà không phát lỗi khác, state sẽ tiếp tục `loading` vô hạn.

Chi tiết biểu thức map dùng trong Effect:

```ts
// Map tối thiểu trong Effect:
map((course) =>
  course && course.id === id
    ? courseLoaded({ id, course })
    : courseLoadFailed({
        id,
        message: 'API trả về sai mã khóa học.'
      })
)
```

Đây là một quy tắc kiểm tra schema tối thiểu; API thật có thể cần validation sâu hơn. **Lỗi dữ liệu không đúng ID không phải 404**, vì HTTP đã trả 2xx nhưng payload vi phạm hợp đồng.

## 9. Routed component: một nguồn ID từ Router, một selector theo ID

Tại `/courses/:courseId`, Angular có thể **tái sử dụng component** khi thay C-101 bằng C-202 trong cùng route config. Vì vậy, không chỉ đọc `ActivatedRoute.snapshot` một lần trong `ngOnInit` rồi giả định component sẽ được tạo mới mỗi lần URL thay đổi.

Tệp `course-detail.component.ts`:

```ts
import { Component, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { Store } from '@ngrx/store';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  distinctUntilChanged, map, switchMap, tap
} from 'rxjs';
import { courseRequested } from './courses.actions';
import { selectCourseDetailVm } from './course-detail.selectors';
import type { CourseDetailVm } from './course-detail.vm';

const initialVm: CourseDetailVm = {
  kind: 'invalid-id',
  id: null
};

@Component({
  selector: 'app-course-detail',
  standalone: true,
  template: `
    <main>
      <h1>Chi tiết khóa học</h1>

      @if (vm(); as page) {
        @if (page.kind === 'invalid-id') {
          <p role="alert">Đường dẫn không có ID hợp lệ.</p>
        } @else if (page.kind === 'idle') {
          <p>Chưa bắt đầu tải khóa học {{ page.id }}.</p>
        } @else if (page.kind === 'loading') {
          <p role="status">Đang tải khóa học {{ page.id }}...</p>
        } @else if (page.kind === 'not-found') {
          <p role="alert">Không tìm thấy khóa học {{ page.id }}.</p>
          <button type="button" (click)="retry()">Thử lại</button>
        } @else if (page.kind === 'error') {
          <p role="alert">{{ page.message }}</p>
          <button type="button" (click)="retry()">Tải lại</button>
        } @else if (page.kind === 'ready') {
          <h2>{{ page.course.title }}</h2>
          <p>{{ page.course.summary }}</p>
          <button type="button" (click)="retry()">Làm mới</button>
        }
      }
    </main>
  `
})
export class CourseDetailComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly store = inject(Store);

  readonly vm = toSignal(
    this.route.paramMap.pipe(
      map(params => {
        const raw = params.get('courseId')?.trim();
        return raw && raw.length > 0 ? raw : null;
      }),
      distinctUntilChanged(),
      tap(id => {
        if (id !== null) {
          // Command rõ nghĩa; selector không tự phát HTTP.
          this.store.dispatch(courseRequested({ id }));
        }
      }),
      switchMap(id => this.store.select(selectCourseDetailVm(id)))
    ),
    { initialValue: initialVm }
  );

  retry(): void {
    const id = this.route.snapshot.paramMap.get('courseId')?.trim();
    if (!id) return;

    // Cùng route ID vẫn là một command mới.
    this.store.dispatch(courseRequested({ id }));
  }
}
```

**Giải thích từng lớp:**

- `paramMap` là nguồn sự thật của ID **đã được Router áp dụng**. UI không giữ một writable `selectedId` riêng dễ lệch URL.
- `distinctUntilChanged` tránh phát lại request vì cùng ID không đổi (nếu route emission lặp).
- `tap` phát một command `courseRequested` khi ID hợp lệ thay đổi; nó **không** nằm trong selector projector.
- `switchMap(id => store.select(selectCourseDetailVm(id)))` chuyển subscription đọc view model sang selector cho đúng ID mới. Không giữ view model của C-101 dưới URL C-202.
- `toSignal` subscribe một lần khi component được khởi tạo, tạo readonly Signal cho template. Nó tự dọn subscription theo injection context của component; không gọi `toSignal` trong template/getter.
- `retry()` là command riêng để xử lý **cùng ID**. Không dùng `selectedId.set(id)` hoặc điều hướng lại URL như một cách bắt buộc tạo GET.

**Lưu ý hành vi:** nếu ID không có trong route, selector `selectCourseDetailVm(null)` sẽ trả `invalid-id` và `tap` không dispatch request. Với route `courses/:courseId` thông thường, URL thiếu segment thường không match route; nhánh này vẫn hữu ích cho component được tái sử dụng hoặc khai báo route khác.

### 9.1. Hạn chế side effect trong `tap`

`tap(dispatch)` nằm trong **luồng một subscription do component sở hữu**, vì thế mỗi route ID mới tạo đúng một command. Nhưng nếu trích chính Observable này ra một field cold và cho nhiều nơi subscribe, bạn có thể dispatch **nhiều action** cho cùng lần thay route.

Để quản trị chặt hơn, có thể đặt listener route → dispatch trong một facade/service duy nhất với `takeUntilDestroyed`, rồi dùng `Store.selectSignal` ở một field đọc riêng. Hãy xác định **một owner** của command, không dựa vào việc “thường template chỉ bind một lần”.

### 9.2. Template không cần non-null assertion

Vì `CourseDetailVm` là union, nhánh `ready` đã bảo đảm có `course`. Không cần:

```ts
// Không dùng trong template khi Course có thể vắng:
course()!.title
```

Ngược lại, khi `page.kind === 'not-found'`, compiler không cho truy cập `page.course` trong TypeScript tương ứng. Dù template Angular ở phiên bản cụ thể có giới hạn narrowing nào, kiến trúc vẫn nên đưa dữ liệu ra dưới dạng discriminated union thay vì ép cast toàn bộ state thành `Course`.

## 10. Trạng thái chuyển đổi theo thời gian: mô hình event → state → selector

Kịch bản 1, server có Course:

```text
T0: Store initial
    activeId=null, status=idle, entities={}
    selectCourseDetailVm('C-101') => idle

T1: courseRequested('C-101')
    activeId=C-101, status=loading
    selectCourseDetailVm('C-101') => loading

T2: GET /api/courses/C-101 = 200 + Course C-101
    courseLoaded('C-101', course)
    entities['C-101'] = course, status=success
    selectCourseDetailVm('C-101') => ready(course)
```

Kịch bản 2, server xác nhận không tìm thấy:

```text
T0: State initial => idle (KHÔNG phải 404)
T1: courseRequested('C-999') => loading
T2: GET C-999 = 404
T3: courseMissing('C-999') => status=not-found
T4: selectCourseDetailVm('C-999') => not-found
```

Kịch bản 3, server lỗi:

```text
T0: courseRequested('C-101') => loading
T1: GET C-101 = 503
T2: courseLoadFailed('C-101') => error
T3: selectCourseDetailVm('C-101') => error(message)
T4: retry() => courseRequested('C-101') => loading
T5: GET 200 => ready(course)
```

Kịch bản 4, ID thay đổi trong khi request cũ pending:

```text
T0: courseRequested('C-101') => loading C-101
T1: courseRequested('C-202') => loading C-202
T2: switchMap unsubscribe GET C-101, gửi GET C-202
T3: selector cho C-202 vẫn loading, không render C-101
T4: GET C-202 thành công => ready(C-202)
```

**Không tự suy từ thiếu entity:** trong cả bốn kịch bản, `entities[id]` có thể undefined ở nhiều bước, nhưng nhánh view model khác nhau vì **metadata và HTTP event** mang ý nghĩa khác nhau.

## 11. Những trường hợp khó: ID, race, cache, session và quyền

### 11.1. ID không tồn tại trong route khác với ID không tồn tại trên server

`route.paramMap.get('courseId')` trả `string | null`. Nếu `null` hoặc chỉ toàn khoảng trắng, **không** nên tạo request:

```ts
// Tách thành hàm thuần để unit test.
export function normalizeCourseId(
  raw: string | null
): string | null {
  const normalized = raw?.trim();
  return normalized && normalized.length > 0
    ? normalized
    : null;
}
```

Một ID không hợp lệ có thể xảy ra do sai route config hoặc navigation đến route không có param; không đồng nghĩa server xác nhận 404 cho một ID hợp lệ. Trong code production, kiểm format theo API contract (ví dụ UUID hoặc slug được phép), encodeURIComponent ở biên HTTP, và không coi mọi string không rỗng là một entity ID hợp lệ.

### 11.2. Đã tải danh sách rỗng không chứng minh từng ID không tồn tại

Giả sử người dùng tìm `query='rxjs'`, API danh sách trả `[]`:

```ts
interface CourseSearchState {
  readonly query: string;
  readonly status: 'idle' | 'loading' | 'success' | 'error';
  readonly results: ReadonlyArray<Course>;
}

const searchState: CourseSearchState = {
  query: 'rxjs',
  status: 'success',
  results: []
};
```

Có thể hiển thị **“Không có kết quả phù hợp với 'rxjs'”**, vì **query ấy** đã trả danh sách rỗng. Không nên suy `C-101` không tồn tại trên API chi tiết; có thể C-101 vẫn tồn tại nhưng không khớp từ khóa/filter/pagination hoặc bị giới hạn quyền trong danh sách.

Một selector cho danh sách có contract riêng:

```ts
type SearchVm =
  | { kind: 'not-searched' }
  | { kind: 'loading' }
  | { kind: 'empty-results'; query: string }
  | { kind: 'results'; courses: ReadonlyArray<Course> }
  | { kind: 'error'; message: string };

export function projectSearch(state: CourseSearchState): SearchVm {
  if (state.status === 'idle') return { kind: 'not-searched' };
  if (state.status === 'loading') return { kind: 'loading' };
  if (state.status === 'error') {
    return { kind: 'error', message: 'Không tìm kiếm được.' };
  }
  return state.results.length === 0
    ? { kind: 'empty-results', query: state.query }
    : { kind: 'results', courses: state.results };
}
```

Nhánh `empty-results` là **thành công rỗng cho một query**, khác với `not-found` của một GET chi tiết.

### 11.3. Cache tồn tại nhưng dữ liệu đã cũ

Nếu `entities['C-101']` đã có từ lần tải trước và người dùng bấm **Làm mới**, selector đọc entity thuần vẫn trả Course cũ ngay lập tức. Điều này không nhất thiết sai — nhưng UI cần biết rằng dữ liệu ấy đang **stale/refreshing**.

Có hai lựa chọn có chủ ý:

- **Ẩn dữ liệu trong lúc tải**: ví dụ `CourseDetailVm` hiện tại chọn `loading` và không đưa Course vào nhánh đó, dù cache còn Course. Dễ tránh stale data bị hiểu nhầm là dữ liệu mới.
- **Stale-while-revalidate**: thêm `kind:'refreshing'` cùng `course`, chỉ giữ entity khi cùng `activeId` và cùng ngữ cảnh phiên; khi HTTP thành công thay bằng response canonical, khi lỗi hiển thị lỗi và dấu dữ liệu cũ.

Ví dụ kiểu cho phiên bản thứ hai:

```ts
type RefreshingVm =
  | { kind: 'loading'; id: string }
  | {
      kind: 'refreshing';
      id: string;
      course: Course;
    };

// Ý tưởng projector; phần còn lại của VM như mục 7:
function projectWaiting(
  id: string,
  cache: Course | undefined
): RefreshingVm {
  return cache
    ? { kind: 'refreshing', id, course: cache }
    : { kind: 'loading', id };
}
```

Đây là **đổi hợp đồng UX**, không phải chỉ thêm `??`. Nếu cache chứa dữ liệu của user A mà phiên hiện hành là user B, tuyệt đối không giữ stale Course của A trong nhánh refreshing. Cần reset cache/identity theo session/tenant.

### 11.4. Response cũ của **cùng ID**: chỉ so ID chưa đủ

Giả sử:

```text
T0: GET C-101 #1 đang chạy
T1: người dùng refresh => GET C-101 #2
T2: #2 trả title='Phiên bản mới'
T3: #1 trả title='Phiên bản cũ'
```

Cả hai action có `id='C-101'`. Nếu dùng một pipeline `mergeMap` cho phép hai request cùng chạy và reducer chỉ so `activeId`, response #1 có thể ghi đè #2.

Ví dụ hiện tại dùng `switchMap` nên #1 bị unsubscribe khi #2 bắt đầu. Nếu kiến trúc cần cho phép song song hoặc nguồn gốc không hỗ trợ cancellation đầy đủ, thêm correlation ID:

```ts
interface DetailRequestKey {
  readonly id: string;
  readonly requestId: number;
}

interface DetailRequestState {
  readonly active: DetailRequestKey | null;
}

function matchesActiveRequest(
  state: DetailRequestState,
  incoming: DetailRequestKey
): boolean {
  return state.active?.id === incoming.id &&
    state.active.requestId === incoming.requestId;
}
```

Chụp `requestId` khi command bắt đầu, đưa cùng ID vào các action `requested/succeeded/failed/notFound` và chỉ nhận result có token khớp. **Token phía client không thay** version/ETag từ server khi nhiều user/thiết bị sửa cùng entity. Với GET đơn giản, `switchMap` thường đủ; với mutation, cancellation không bảo đảm server rollback.

### 11.5. Logout giữa chừng: absence phải trở lại `idle`, không thành `404`

Khi logout:

```text
Store trước: activeId=C-101, status=success, Course riêng tư đang cache
dispatch coursesCleared()
Store sau:   activeId=null, status=idle, entities={}
View C-101:  idle (hoặc auth-required nếu kết hợp auth state)
```

Nhánh `idle` của Store thuần chưa đủ thể hiện “cần đăng nhập”. Nếu trang yêu cầu auth, kết hợp auth state trong **facade/container selector**:

```ts
type AuthState =
  | { kind: 'checking' }
  | { kind: 'anonymous' }
  | { kind: 'authenticated'; userId: string };

type ProtectedCourseVm =
  | { kind: 'checking-auth' }
  | { kind: 'sign-in-required' }
  | CourseDetailVm;

export function protectCourseVm(
  auth: AuthState,
  courseVm: CourseDetailVm
): ProtectedCourseVm {
  if (auth.kind === 'checking') return { kind: 'checking-auth' };
  if (auth.kind === 'anonymous') return { kind: 'sign-in-required' };
  return courseVm;
}
```

Đây là một hàm projection thuần, không tự gọi `Router.navigate` hay gửi HTTP. Với app NgRx toàn cục, có thể dùng `createSelector(selectAuthState, selectCourseDetailVm(id), protectCourseVm)`. Nếu auth nằm ở service Signal/RxJS, facade kết hợp snapshot đã xác định với Store selector. **Authorization thật vẫn nằm ở backend**, không phải trong selector.

### 11.6. Quyền truy cập: 403, 404 và 401

- **401 Unauthorized** thường dẫn tới luồng xác minh/đăng nhập lại theo policy app.
- **403 Forbidden** có thể nghĩa là đã đăng nhập nhưng không có quyền truy cập entity hiện tại; UI nên hiển thị lỗi quyền hoặc trạng thái truy cập bị từ chối, không tự động kết luận entity không tồn tại.
- **404 Not Found** từ endpoint chi tiết đi theo hợp đồng backend; nếu backend cố ý che existence của tài nguyên bị cấm bằng 404, UI không thể phân biệt thêm.
- **503/status 0** là lỗi hệ thống/kết nối, nên giữ khả năng retry và không giả làm 404.

Đừng cho template hiện tiêu đề Course đã cache của user A dưới auth B khi đang xử lý một lỗi 403/401. Selector an toàn về `undefined` không tự giải quyết ranh giới session; cần reset hoặc phân vùng state.

## 12. Memoization và vòng đời selector tham số hóa

`createSelector` giúp memoize kết quả khi các input selector không thay đổi theo điều kiện so sánh của NgRx (mặc định dựa trên identity/tham chiếu). Nó không biến mọi object thành deep-equal, cũng không khiến các selector factory khác nhau tự dùng chung một cache.

### 12.1. Selector factory mới ở mỗi lần gọi là một instance mới

```ts
const first = selectCourseById('C-101');
const second = selectCourseById('C-101');

console.log(first === second); // false: hai lần createSelector khác nhau.
```

Mỗi selector instance có memoization riêng. Không tạo selector trong getter được Angular gọi nhiều lần:

```ts
// KHÔNG NÊN nếu getter được template đọc liên tục:
get currentCourseSelector() {
  return selectCourseById(this.courseId);
}
```

Nếu ID cố định theo vòng đời component:

```ts
// Trong một component dùng ID cố định:
readonly courseSelector = selectCourseById('C-101');
readonly course = this.store.selectSignal(this.courseSelector);
```

Nếu ID thay theo Router, pattern `route.paramMap → distinctUntilChanged → switchMap(store.select(selectorFactory(id)))` ở mục 9 tạo selector **khi ID thay**, không phải mỗi change-detection pass.

### 12.2. Có cần cache Map selector theo ID?

Một registry `Map<string, MemoizedSelector<...>>` có thể giúp tái sử dụng selector cho các ID quay lại thường xuyên, nhưng **Map không giới hạn** sẽ giữ selector và closure cho mọi ID đã truy cập. Với trang chi tiết, tạo một instance selector mới cho mỗi lần ID chuyển rồi unsubscribe selector cũ thường đủ.

Nếu thực sự cần registry dùng chung, định nghĩa chính sách **giới hạn kích thước, eviction và owner**, tránh giữ dữ liệu user/session qua logout. Đừng cache selector vô hạn chỉ vì memoization nghe có vẻ tiết kiệm.

### 12.3. Fallback có thể làm mất lợi ích memoization

```ts
// Không nguy hiểm về dữ liệu, nhưng dễ tạo mảng mới không cần thiết.
const selectVisibleCoursesBad = createSelector(
  selectAllCourses,
  courses => courses.length > 0 ? courses : []
);
```

Projector này chỉ chạy lại khi input selector thay đổi, nên `[]` không nhất thiết được tạo lại **mỗi change detection**. Tuy nhiên, khi input thay do một cập nhật không liên quan hoặc khi selector bị tạo mới liên tục, fallback `[]` mới có tham chiếu mới, có thể khiến downstream consumers làm thêm việc.

Muốn giữ tham chiếu fallback ổn định:

```ts
const EMPTY_COURSES: ReadonlyArray<Course> = [];

const selectVisibleCourses = createSelector(
  selectAllCourses,
  (courses): ReadonlyArray<Course> =>
    courses.length > 0 ? courses : EMPTY_COURSES
);
```

Điều quan trọng hơn cả tối ưu là **không dùng `[]` làm tín hiệu “server xác nhận not-found”**. Với danh sách, muốn phân biệt “chưa tải” và “đã tải rỗng” vẫn phải đọc `status`/`loaded`.

### 12.4. View model object mới có thể gây emission thừa

`selectCourseDetailVm(id)` ở mục 7 chọn **toàn bộ `CoursesState`** làm input. Mỗi khi bất kỳ metadata/entity nào trong feature đổi, projector có thể chạy và trả một object VM mới, dù giá trị đang hiển thị của C-101 không đổi.

Nếu cần tối ưu, hãy tách input selectors hẹp:

```ts
const selectActiveId = createSelector(
  selectCoursesState,
  state => state.activeId
);

const selectStatus = createSelector(
  selectCoursesState,
  state => state.status
);

const selectError = createSelector(
  selectCoursesState,
  state => state.error
);

// Khi tạo selector VM cho một ID, có thể kết hợp:
// selectActiveId + selectStatus + selectError + selectCourseById(id)
// để tránh projector chạy khi các output input không đổi.
```

Đây là tối ưu **khi đã đo được vấn đề**. Không đánh đổi semantics đúng về absence và state terminal chỉ để giảm một vài lần projection nhỏ. Nếu entities chuẩn hóa được update bất biến, các selector theo ID có thể tận dụng identity của Course không thay đổi.

## 13. Kiểm thử selector thuần: không cần HTTP hay extension

Một selector tốt phải có hành vi kiểm chứng được bằng **input state và output view model**. Những unit test đầu tiên không cần Angular TestBed, Router, HttpClient hay Redux Devtools.

### 13.1. State khởi tạo trả `idle`, không trả `not-found`

Tệp `course-detail.selectors.spec.ts`:

```ts
import { selectCourseDetailVm } from './course-detail.selectors';
import {
  coursesReducer, initialCoursesState
} from './courses.reducer';
import {
  courseRequested, courseMissing,
  courseLoaded, courseLoadFailed
} from './courses.actions';

describe('selectCourseDetailVm', () => {
  it('state initial không có entity nhưng chưa phải 404', () => {
    const selector = selectCourseDetailVm('C-101');
    const actual = selector.projector(initialCoursesState);

    expect(initialCoursesState.entities['C-101']).toBeUndefined();
    expect(actual).toEqual({ kind: 'idle', id: 'C-101' });
  });

  it('request đang tải giữ kind=loading, không giả làm not-found', () => {
    const loading = coursesReducer(
      initialCoursesState,
      courseRequested({ id: 'C-101' })
    );
    const actual = selectCourseDetailVm('C-101').projector(loading);

    expect(loading.entities['C-101']).toBeUndefined();
    expect(actual).toEqual({ kind: 'loading', id: 'C-101' });
  });

  it('chỉ action Not Found cho đúng ID mới tạo not-found', () => {
    const loading = coursesReducer(
      initialCoursesState,
      courseRequested({ id: 'C-101' })
    );
    const after404 = coursesReducer(
      loading,
      courseMissing({ id: 'C-101' })
    );
    const actual = selectCourseDetailVm('C-101').projector(after404);

    expect(actual).toEqual({ kind: 'not-found', id: 'C-101' });
    expect(after404.status).toBe('not-found');
  });

  it('response 503 thành error và cho phép phân biệt 404', () => {
    const loading = coursesReducer(
      initialCoursesState,
      courseRequested({ id: 'C-101' })
    );
    const failed = coursesReducer(
      loading,
      courseLoadFailed({
        id: 'C-101',
        message: 'Server đang bận.'
      })
    );
    const actual = selectCourseDetailVm('C-101').projector(failed);

    expect(actual).toEqual({
      kind: 'error',
      id: 'C-101',
      message: 'Server đang bận.'
    });
    expect(failed.status).not.toBe('not-found');
  });

  it('success có entity đúng ID tạo ready có type Course', () => {
    const course = {
      id: 'C-101',
      title: 'Angular Signals',
      summary: 'State phản ứng'
    };
    const loading = coursesReducer(
      initialCoursesState,
      courseRequested({ id: 'C-101' })
    );
    const succeeded = coursesReducer(
      loading,
      courseLoaded({ id: 'C-101', course })
    );

    const actual = selectCourseDetailVm('C-101').projector(succeeded);
    expect(actual).toEqual({
      kind: 'ready',
      id: 'C-101',
      course
    });
  });

  it('ID thiếu hoặc chỉ có khoảng trắng là invalid-id', () => {
    expect(selectCourseDetailVm(null).projector(initialCoursesState))
      .toEqual({ kind: 'invalid-id', id: null });
    expect(selectCourseDetailVm('  ').projector(initialCoursesState))
      .toEqual({ kind: 'invalid-id', id: null });
  });
});
```

Ở đây `selector.projector(state)` gọi trực tiếp projector của một selector NgRx, giúp unit test nghiệp vụ dễ dàng. **Nó không kiểm feature key `'courses'` được đăng ký đúng**; cần một test Store/DI khác để kiểm wiring.

### 13.2. State success nhưng entity thiếu là bất biến bị vi phạm

Thêm vào `describe` trên:

```ts
it('success thiếu entity thành lỗi dữ liệu, không biến thành 404', () => {
  const invalid = {
    ...initialCoursesState,
    activeId: 'C-101',
    status: 'success' as const
  };

  const actual = selectCourseDetailVm('C-101').projector(invalid);

  expect(actual.kind).toBe('error');
  if (actual.kind === 'error') {
    expect(actual.message).toContain('Store');
  }
});
```

Nếu implementation dùng `entities[id] ?? placeholder`, test này có thể qua mặt compiler nhưng UI lại hiển thị Course giả. Ngược lại, nếu lạm dụng `!`, test sẽ ném `TypeError`. Đây là một test bắt lỗi semantics hiệu quả.

### 13.3. Kết quả của ID khác không được ghi đè active ID

```ts
it('reducer bỏ response thuộc ID không còn active', () => {
  const requestA = coursesReducer(
    initialCoursesState,
    courseRequested({ id: 'C-101' })
  );
  const requestB = coursesReducer(
    requestA,
    courseRequested({ id: 'C-202' })
  );

  const stale = coursesReducer(
    requestB,
    courseLoaded({
      id: 'C-101',
      course: {
        id: 'C-101',
        title: 'Kết quả cũ',
        summary: 'Không được hiển thị dưới C-202'
      }
    })
  );

  expect(stale).toBe(requestB);
  expect(selectCourseDetailVm('C-202').projector(stale))
    .toEqual({ kind: 'loading', id: 'C-202' });
});
```

Reducer ở đây chặn response stale khác ID. Để chứng minh GET cũ thực sự bị unsubscribe khi action mới đến, cần test `CoursesEffects` với `HttpTestingController` ở mục 14.

### 13.4. Test optional feature vắng mặt

Tệp `optional-courses.selectors.spec.ts`:

```ts
import { selectFeatureAvailability } from './optional-courses.selectors';
import { initialCoursesState } from './courses.reducer';

it('feature vắng khỏi root không bị hiểu là Course 404', () => {
  expect(selectFeatureAvailability({})).toEqual({
    kind: 'feature-unavailable'
  });
});

it('feature đã khởi tạo là available/idle', () => {
  expect(selectFeatureAvailability({
    courses: initialCoursesState
  })).toEqual({
    kind: 'feature-available',
    status: 'idle'
  });
});
```

Hai test này phân biệt **registration scope** với **business state**, không phụ thuộc HTTP. Nếu muốn kiểm feature registration thật ở app, dùng TestBed với `provideStore`/`provideState` và selector thực tế; test projector thuần không thay được test DI.

### 13.5. Test của selector dictionary phải giữ `undefined`

```ts
import { selectCourseById } from './courses.selectors';
import {
  coursesReducer, initialCoursesState
} from './courses.reducer';
import { courseRequested, courseLoaded } from './courses.actions';

it('selectCourseById phân biệt entity có và chưa có', () => {
  const missingSelector = selectCourseById('C-999');
  expect(missingSelector.projector(initialCoursesState.entities))
    .toBeUndefined();

  const course = {
    id: 'C-101',
    title: 'Angular',
    summary: 'NgRx Selector'
  };
  const requested = coursesReducer(
    initialCoursesState,
    courseRequested({ id: 'C-101' })
  );
  const loaded = coursesReducer(
    requested,
    courseLoaded({ id: 'C-101', course })
  );

  expect(selectCourseById('C-101').projector(loaded.entities))
    .toEqual(course);
});
```

Unit test này **không kết luận** `C-999` không tồn tại trên server; nó chỉ khẳng định selector đọc đúng dictionary. Thực tế giao diện nên dùng `selectCourseDetailVm` khi cần phân biệt tất cả trạng thái.

## 14. Kiểm thử Store + Effect + HTTP: chứng minh 404 và cancellation thật

`HttpTestingController` giả lập request và response một cách xác định. Nó cho phép giữ request pending, dispatch action mới, assert request cũ bị hủy, rồi chỉ flush request hợp lệ.

Tệp `courses.effects.spec.ts`:

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideEffects } from '@ngrx/effects';
import { Store, provideStore } from '@ngrx/store';
import type { CoursesState } from './courses.reducer';
import { coursesReducer } from './courses.reducer';
import { CoursesEffects } from './courses.effects';
import {
  courseRequested, coursesCleared
} from './courses.actions';
import { selectCourseDetailVm } from './course-detail.selectors';

describe('CoursesEffects + selectors + HttpClient', () => {
  let store: Store<{ courses: CoursesState }>;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore({ courses: coursesReducer }),
        provideEffects(CoursesEffects),
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
    store = TestBed.inject(Store) as Store<{ courses: CoursesState }>;
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify({ ignoreCancelled: true }));

  it('trước flush đang loading, 200 tạo ready', () => {
    const vm = store.selectSignal(selectCourseDetailVm('C-101'));
    expect(vm()).toEqual({ kind: 'idle', id: 'C-101' });

    store.dispatch(courseRequested({ id: 'C-101' }));
    expect(vm()).toEqual({ kind: 'loading', id: 'C-101' });

    const request = http.expectOne('/api/courses/C-101');
    expect(request.request.method).toBe('GET');
    request.flush({
      id: 'C-101',
      title: 'Angular Signals',
      summary: 'Khóa học phản ứng'
    });

    expect(vm()).toEqual({
      kind: 'ready',
      id: 'C-101',
      course: {
        id: 'C-101',
        title: 'Angular Signals',
        summary: 'Khóa học phản ứng'
      }
    });
  });

  it('chỉ HTTP 404 tạo not-found', () => {
    const vm = store.selectSignal(selectCourseDetailVm('C-999'));
    store.dispatch(courseRequested({ id: 'C-999' }));
    expect(vm().kind).toBe('loading');

    http.expectOne('/api/courses/C-999').flush(
      { message: 'Course not found' },
      { status: 404, statusText: 'Not Found' }
    );

    expect(vm()).toEqual({ kind: 'not-found', id: 'C-999' });
  });

  it('HTTP 503 tạo error, retry có thể trở thành ready', () => {
    const vm = store.selectSignal(selectCourseDetailVm('C-101'));
    store.dispatch(courseRequested({ id: 'C-101' }));

    http.expectOne('/api/courses/C-101').flush(
      { message: 'Down' },
      { status: 503, statusText: 'Service Unavailable' }
    );
    expect(vm().kind).toBe('error');
    expect(vm().kind).not.toBe('not-found');

    store.dispatch(courseRequested({ id: 'C-101' }));
    expect(vm().kind).toBe('loading');

    http.expectOne('/api/courses/C-101').flush({
      id: 'C-101',
      title: 'Phục hồi thành công',
      summary: 'HTTP 200'
    });
    expect(vm().kind).toBe('ready');
  });

  it('HTTP 403 không bị nhầm thành not-found', () => {
    const vm = store.selectSignal(selectCourseDetailVm('C-101'));
    store.dispatch(courseRequested({ id: 'C-101' }));
    http.expectOne('/api/courses/C-101').flush(
      { message: 'Access denied' },
      { status: 403, statusText: 'Forbidden' }
    );

    const actual = vm();
    expect(actual.kind).toBe('error');
    if (actual.kind === 'error') {
      expect(actual.message).toContain('quyền');
    }
  });

  it('retry cùng ID đang pending hủy request trước', () => {
    const vm = store.selectSignal(selectCourseDetailVm('C-101'));
    store.dispatch(courseRequested({ id: 'C-101' }));
    const previous = http.expectOne('/api/courses/C-101');

    store.dispatch(courseRequested({ id: 'C-101' }));
    expect(previous.cancelled).toBeTrue();
    expect(vm().kind).toBe('loading');

    const latest = http.expectOne('/api/courses/C-101');
    latest.flush({
      id: 'C-101',
      title: 'Kết quả lần sau',
      summary: 'HTTP request mới nhất'
    });

    const actual = vm();
    expect(actual.kind).toBe('ready');
    if (actual.kind === 'ready') {
      expect(actual.course.title).toBe('Kết quả lần sau');
    }
  });

  it('đổi ID hủy GET cũ và không dùng kết quả cũ', () => {
    const vmA = store.selectSignal(selectCourseDetailVm('C-101'));
    const vmB = store.selectSignal(selectCourseDetailVm('C-202'));

    store.dispatch(courseRequested({ id: 'C-101' }));
    const requestA = http.expectOne('/api/courses/C-101');
    expect(vmA().kind).toBe('loading');

    store.dispatch(courseRequested({ id: 'C-202' }));
    expect(requestA.cancelled).toBeTrue();
    expect(vmA()).toEqual({ kind: 'idle', id: 'C-101' });
    expect(vmB()).toEqual({ kind: 'loading', id: 'C-202' });

    http.expectOne('/api/courses/C-202').flush({
      id: 'C-202',
      title: 'RxJS nâng cao',
      summary: 'NgRx và Observable'
    });
    expect(vmB().kind).toBe('ready');
  });

  it('logout reset cache và hủy GET pending', () => {
    const vm = store.selectSignal(selectCourseDetailVm('C-101'));
    store.dispatch(courseRequested({ id: 'C-101' }));
    const request = http.expectOne('/api/courses/C-101');

    store.dispatch(coursesCleared());

    expect(request.cancelled).toBeTrue();
    expect(vm()).toEqual({ kind: 'idle', id: 'C-101' });
    http.expectNone('/api/courses/C-101');
  });

  it('response 2xx với ID sai thành error, không treo loading', () => {
    const vm = store.selectSignal(selectCourseDetailVm('C-101'));
    store.dispatch(courseRequested({ id: 'C-101' }));

    http.expectOne('/api/courses/C-101').flush({
      id: 'C-202',
      title: 'Sai bản ghi',
      summary: 'Server payload lỗi'
    });
    const actual = vm();
    expect(actual.kind).toBe('error');
    if (actual.kind === 'error') {
      expect(actual.message).toContain('sai mã');
    }
  });
});
```

**Các kiểm chứng rõ ràng:**

- Chưa có response thì `CourseDetailVm` là `loading`, không phải 404 giả.
- `404` từ endpoint chi tiết tạo `not-found`; `503` tạo `error` và retry vẫn hoạt động.
- Khi ID mới đến, `switchMap` unsubscribe request A; test dựa vào `requestA.cancelled` thay vì đoán từ log.
- Logout reset slice và loại request đang chờ khỏi pipeline.
- Payload 2xx sai ID phải tạo lỗi dữ liệu; reducer không được treo `loading`.

`HttpTestingController` chỉ cho thấy HTTP client hủy subscription; nó **không xác nhận server ngoài đời đã ngừng xử lý**. Với tác vụ GET, bỏ response cũ hợp lý. Với mutation, cần chính sách cancellation/transaction riêng.

## 15. Kiểm thử Router và template: selector an toàn khi URL đổi

Test projector chưa chứng minh rằng một routed component subscribe selector theo đúng ID khi Angular reuse component. Dùng `RouterTestingHarness`, `provideRouter` và `HttpTestingController` để kiểm tra cả phần **đọc route state** lẫn **HTTP lifecycle**.

### 15.1. Testbed với route chi tiết

Tệp `course-detail.router.spec.ts`:

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { provideEffects } from '@ngrx/effects';
import { provideStore } from '@ngrx/store';
import { CourseDetailComponent } from './course-detail.component';
import { coursesReducer } from './courses.reducer';
import { CoursesEffects } from './courses.effects';

describe('CourseDetailComponent với Router/Store', () => {
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([
          {
            path: 'courses/:courseId',
            component: CourseDetailComponent
          }
        ]),
        provideStore({ courses: coursesReducer }),
        provideEffects(CoursesEffects),
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify({ ignoreCancelled: true }));

  it('không hiển thị not-found trước khi response có 404', async () => {
    const harness = await RouterTestingHarness.create();
    const page = await harness.navigateByUrl(
      '/courses/C-101',
      CourseDetailComponent
    );

    expect(page.vm()).toEqual({
      kind: 'loading',
      id: 'C-101'
    });
    harness.detectChanges();
    expect(harness.routeNativeElement?.textContent)
      .toContain('Đang tải khóa học');
    expect(harness.routeNativeElement?.textContent)
      .not.toContain('Không tìm thấy khóa học');

    http.expectOne('/api/courses/C-101').flush(
      { message: 'Course does not exist' },
      { status: 404, statusText: 'Not Found' }
    );
    harness.detectChanges();

    expect(page.vm()).toEqual({
      kind: 'not-found',
      id: 'C-101'
    });
    expect(harness.routeNativeElement?.textContent)
      .toContain('Không tìm thấy khóa học C-101');
  });

  it('đổi URL C-101 → C-202 hủy GET và không render dữ liệu cũ', async () => {
    const harness = await RouterTestingHarness.create();
    await harness.navigateByUrl(
      '/courses/C-101',
      CourseDetailComponent
    );
    const requestA = http.expectOne('/api/courses/C-101');

    const page = await harness.navigateByUrl(
      '/courses/C-202',
      CourseDetailComponent
    );
    expect(requestA.cancelled).toBeTrue();
    expect(page.vm()).toEqual({ kind: 'loading', id: 'C-202' });

    http.expectOne('/api/courses/C-202').flush({
      id: 'C-202',
      title: 'RxJS cho Angular',
      summary: 'Dữ liệu khóa học C-202'
    });
    harness.detectChanges();
    const actual = page.vm();

    expect(actual.kind).toBe('ready');
    if (actual.kind === 'ready') {
      expect(actual.course.id).toBe('C-202');
    }
    expect(harness.routeNativeElement?.textContent)
      .toContain('RxJS cho Angular');
    expect(harness.routeNativeElement?.textContent)
      .not.toContain('Angular Signals C-101');
  });

  it('retry cùng ID sau 503 tạo GET mới, không cần navigate lại', async () => {
    const harness = await RouterTestingHarness.create();
    const page = await harness.navigateByUrl(
      '/courses/C-101',
      CourseDetailComponent
    );

    http.expectOne('/api/courses/C-101').flush(
      { message: 'Unavailable' },
      { status: 503, statusText: 'Service Unavailable' }
    );
    expect(page.vm().kind).toBe('error');

    page.retry();
    expect(page.vm().kind).toBe('loading');
    http.expectOne('/api/courses/C-101').flush({
      id: 'C-101',
      title: 'Angular sau retry',
      summary: 'Đã phục hồi'
    });
    expect(page.vm().kind).toBe('ready');
  });
});
```

Những test này không phụ thuộc việc browser cài Redux Devtools extension. Chúng xác minh:

- **Trước response:** UI cho loading, không báo 404 giả.
- **Sau 404:** UI chuyển not-found có nguồn gốc HTTP đúng ID.
- **Route reuse:** C-202 thay C-101, GET cũ bị cancel, VM mới không lấy Course cũ.
- **Retry:** cùng ID vẫn khởi động một request mới qua command riêng.

Test Router/HTTP ở scope production còn cần kiểm auth/caching/SSR nếu app dùng, nhưng không cần thêm các thứ đó vào selector thuần chỉ để nó “chống undefined”.

### 15.2. Kiểm feature key wiring với Store thực

```ts
import { TestBed } from '@angular/core/testing';
import { provideStore, Store } from '@ngrx/store';
import { coursesReducer } from './courses.reducer';
import { selectCoursesState } from './courses.selectors';

it('feature key courses được cung cấp đúng từ root Store', () => {
  TestBed.configureTestingModule({
    providers: [
      provideStore({ courses: coursesReducer })
    ]
  });

  const store = TestBed.inject(Store);
  const feature = store.selectSignal(selectCoursesState);

  expect(feature().status).toBe('idle');
  expect(feature().activeId).toBeNull();
  expect(feature().ids).toEqual([]);
});
```

Nếu dự án đăng ký `provideState('courses', coursesReducer)` ở lazy route thay vì root, kiểm tương ứng khi route provider đã active. **Không tạo thêm một root Store giả** trong test lazy chỉ để test đi qua rồi kết luận production registration đúng.

### 15.3. MockStore có thể override selector nhưng phải dùng đúng instance

Với selector factory, mỗi lần gọi `selectCourseDetailVm('C-101')` tạo một instance mới. Khi mock selector, tạo instance một lần:

```ts
import { TestBed } from '@angular/core/testing';
import { provideMockStore, MockStore } from '@ngrx/store/testing';
import { selectCourseDetailVm } from './course-detail.selectors';

it('MockStore override một selector factory instance cụ thể', () => {
  const selector = selectCourseDetailVm('C-101');

  TestBed.configureTestingModule({
    providers: [
      provideMockStore({
        selectors: [
          {
            selector,
            value: { kind: 'not-found', id: 'C-101' }
          }
        ]
      })
    ]
  });

  const store = TestBed.inject(MockStore);
  const results: unknown[] = [];
  const subscription = store.select(selector).subscribe(value => {
    results.push(value);
  });

  expect(results[0]).toEqual({
    kind: 'not-found',
    id: 'C-101'
  });
  subscription.unsubscribe();
});
```

Nếu component tự tạo **một selector factory instance khác** trong code mà test chỉ override instance ở đây, override có thể không áp dụng. Khi kiểm component đơn giản, mock input feature state bằng `provideMockStore({initialState: ...})` rồi để selector thật tính VM, hoặc inject cùng một selector instance theo cách có owner rõ ràng.

## 16. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Trang hiện “Không tìm thấy” ngay khi mở | Dùng `!entities[id]` làm 404 | Kiểm request status/404 riêng, hiện loading trước |
| `Cannot read properties of undefined (reading 'title')` | Non-null assertion `entities[id]!` hoặc selector dereference sớm | Giữ `Course | undefined`, dùng VM union |
| NgRx cảnh báo “feature name ... does not exist” | Selector key sai hoặc feature chưa provide | Kiểm `provideStore`/`provideState` và lifecycle |
| Toolbar root đọc lazy feature rồi crash | Consumer ở ngoài scope, feature chưa đăng ký | Optional root selector có `feature-unavailable` |
| Một widget cứ hiển thị idle mãi | Fallback `feature ?? initialState` che lỗi cấu hình | Fail rõ ràng/kiểm registration thay vì giả định |
| HTTP đang pending nhưng UI báo 404 | Entity cache trống được hiểu là not-found | Kết hợp `status` và `activeId` |
| API trả 403 nhưng UI báo not-found | Gộp mọi lỗi thành entity missing | Catch 404 riêng, xử lý 403 theo policy |
| GET 503 bị hiển thị “không có kết quả” | Dùng `[]` thay cho error | Giữ status error, thông báo retry |
| Query tìm kiếm trả `[]` nên detail C-101 bị coi 404 | Nhầm kết quả tìm kiếm theo query với existence toàn cục | Tách list result state và detail request state |
| Đổi C-101 → C-202 nhưng vẫn hiện C-101 | Cache/selector dùng ID cũ hoặc component reuse | Route ID identity, VM guard `activeId`, `switchMap` |
| Response C-101 trả muộn ghi đè C-202 | Nested subscribe hoặc thiếu stale guard | `switchMap` GET, reducer kiểm ID/token |
| Hai GET cùng ID về sai thứ tự | Chỉ so `activeId`, không có requestId | Latest-wins hoặc token generation |
| HTTP 200 có ID sai làm spinner treo | Reducer bỏ action nhưng không phát lỗi | Validate payload ở Effect, dispatch failure |
| Logout xong vẫn thấy Course đã tải | Cache không reset/session key thiếu | Dispatch clear, hủy HTTP, reset theo user/tenant |
| Selector projector tự gọi HTTP | Side effect phụ thuộc vào subscription/UI read | I/O ở Effect/command, projector thuần |
| Tạo selector mới trong getter mỗi render | Mỗi instance có memoization riêng | Factory theo ID có owner, chỉ tạo khi ID đổi |
| Một fallback `[]` kích hoạt tính toán lại nhiều lần | Tham chiếu mảng mới sau recomputation | Dùng constant `EMPTY_COURSES` nếu cần |
| `filter(Boolean)` khiến UI không nhận việc mất entity | Filter chỉ giữ dữ liệu truthy, bỏ terminal absence | View model union, không nuốt mất trạng thái |
| Test selector pass nhưng app vẫn crash | Chỉ test projector, feature key sai | Thêm test wiring Store/DI/Router |
| Unit test kết luận HTTP canceled từ timeline Devtools | Timeline chỉ chứa actions, không xác nhận teardown | `HttpTestingController` và `cancelled` |

## 17. Bài tập thực hành

### Bài 1 — Có phải không tìm thấy?

Với từng tình huống, chọn một trong các thông báo `idle`, `loading`, `not-found`, `error` hoặc `feature-unavailable`:

1. Ứng dụng vừa bootstrap, feature `courses` đã có reducer nhưng chưa request.
2. Dispatch `courseRequested('C-101')`, GET vẫn pending.
3. API chi tiết C-101 trả 404.
4. API chi tiết C-101 trả 503.
5. Lazy route Courses chưa từng được mở, root toolbar đọc `root.courses` thấy `undefined`.
6. Entity dictionary trống sau khi user A logout và được reset.

Giải thích vì sao `entities['C-101']` bằng undefined trong nhiều đáp án mà UI không nên luôn dùng một trạng thái.

### Bài 2 — Sửa selector có non-null assertion

Cho selector:

```ts
export const selectTitle = createSelector(
  selectCourseEntities,
  entities => entities['C-101']!.title
);
```

Hãy sửa để output có kiểu `string | undefined` mà không ném lỗi, rồi đề xuất một selector **view model** có ít nhất ba nhánh `loading/ready/not-found`. Vì sao không nên chỉ viết `?? '(không có)'`?

### Bài 3 — Phân biệt danh sách rỗng và chi tiết 404

GET `/api/courses?q=angular` trả `[]` với HTTP 200. GET `/api/courses/C-101` chưa từng được gọi. Có thể kết luận C-101 không tồn tại không? Nếu người dùng vào URL trực tiếp, hệ thống cần làm gì trước khi hiện trang Not Found?

### Bài 4 — Feature key sai

Ứng dụng cấu hình:

```ts
provideStore({ courseData: coursesReducer });
```

Nhưng selector sử dụng:

```ts
createFeatureSelector<CoursesState>('courses');
```

State có được khởi tạo không? Selector sẽ gặp vấn đề gì? Sửa theo hai cách; khi nào nên dùng optional root selector thay vì sửa key?

### Bài 5 — Lazy route chưa đăng ký feature

Root toolbar được render từ `AppComponent` trước khi người dùng vào `/courses/:courseId`. Route đó mới gọi `provideState('courses', coursesReducer)`. Root toolbar muốn hiện “Course feature đã sẵn sàng chưa?”. Thiết kế `FeatureAvailability` không nhầm trạng thái feature unavailable với entity 404.

### Bài 6 — State success nhưng entities không có ID

Reducer đã có `activeId='C-101'`, `status='success'`, nhưng `entities['C-101']===undefined` do mapping response sai. Có nên hiện “không tìm thấy” không? Hãy nêu nguyên nhân có thể và cách kiểm HTTP/Effect/reducer.

### Bài 7 — C-101 trả muộn sau C-202

Người dùng mở C-101, rồi chuyển sang C-202 trước khi GET C-101 xong. Nếu viết hai nested subscriptions, điều gì có thể xảy ra? Chỉ dùng `activeId` trong reducer có đủ chống response khác ID không? Trường hợp nào vẫn cần `requestId`?

### Bài 8 — Test 404 không giả

Viết test reducer + selector theo chuỗi:

```text
initialCoursesState
  -> selectCourseDetailVm('C-999') = idle
courseRequested('C-999')
  -> loading
courseMissing('C-999')
  -> not-found
```

Tại sao test chỉ gọi `selectCourseById('C-999')` rồi expect undefined **không** đủ để chứng minh 404?

### Bài 9 — Optional chaining có giải quyết tất cả?

Một component viết:

```ts
const title = entities['C-101']?.title ?? 'Không tìm thấy';
```

Đoạn mã này tránh `TypeError` nào? Nó còn sai về UX/nghiệp vụ khi nào? Đề xuất cách render dựa trên `CourseDetailVm`.

### Bài 10 — Cache và refresh

Cache có C-101 cũ. Người dùng bấm Làm mới, state chuyển sang loading cho C-101. So sánh hai policy: ẩn Course trong lúc loading và stale-while-revalidate. Nếu GET lỗi, state nào phù hợp để không mô tả dữ liệu cũ là mới? Tại sao không được giữ Course user A khi chuyển sang user B?

### Bài 11 — Memoization của selector factory

Giải thích kết quả:

```ts
const a = selectCourseById('C-101');
const b = selectCourseById('C-101');
console.log(a === b);
```

Tại sao không nên tạo selector trong template getter? Nếu route thay ID nhiều lần, cần dùng `Map` cache tất cả ID đã ghé không? Nêu khi nào nên giới hạn cache/eviction.

### Bài 12 — Không hủy GET bằng cách xóa state

Effect đang dùng `mergeMap`, có hai GET C-101 và C-202 cùng pending. User logout, reducer xử lý `coursesCleared`. Điều đó có tự hủy hai HTTP đang chạy không? Hãy sửa luồng bằng `takeUntil` theo action clear và chỉ ra cần kiểm gì ở HTTP test.

### Bài 13 — HTTP 404 và 403

Với mỗi status `404`, `403`, `401`, `503` và `0`, đề xuất action/state phù hợp. Server của dự án dùng 404 cả khi tài nguyên thật sự không tồn tại lẫn khi muốn ẩn sự tồn tại do thiếu quyền. Client có thể phân biệt hai trường hợp ấy bằng cách đọc `entities[id]` không?

### Bài 14 — Viết một test Router thực

Tạo route `courses/:courseId`, navigate C-101 khi HTTP đang pending; sau đó navigate C-202. Test cần assert `requestA.cancelled`, state VM loading C-202 và thành công khi `flush` GET C-202. Vì sao unit test `selectCourseDetailVm.projector` không đủ để chứng minh route reuse/cancellation?

### Bài 15 — Chọn đúng trách nhiệm của từng tầng

Xét các yêu cầu:

1. Tạo entity cache normalized theo ID.
2. Gửi HTTP GET khi route ID đổi.
3. Biến HTTP 404 thành event nghiệp vụ.
4. Phân loại `idle/loading/ready/not-found/error` từ state.
5. Render spinner và nút Retry.
6. Hủy GET cũ khi request mới đến.

Hãy gán trách nhiệm cho **NgRx Entity/reducer**, **NgRx Effect/RxJS**, **selector** hoặc **component/container**. Một tầng có thể tham gia nhiều mục nhưng phải chỉ ra ranh giới side effect.

## 18. Đáp án và gợi ý tự đối chiếu

1. **Bài 1:** (1) `idle`; (2) `loading`; (3) `not-found`; (4) `error`; (5) `feature-unavailable`; (6) `idle` ở Store đã reset, hoặc `sign-in-required` nếu phối hợp auth state. `undefined` của dictionary chỉ là cache absence, không chứa nguyên nhân.
2. **Bài 2:** Dùng `entities['C-101']?.title` để trả `string | undefined`. Selector VM kết hợp `activeId + status + entity`: loading khi request đang chờ; ready khi success và Course có; not-found chỉ sau action phản ánh HTTP 404. `?? '(không có)'` lẫn loading, lỗi và not-found.
3. **Bài 3:** Không thể kết luận C-101 không tồn tại, vì API danh sách là kết quả theo query/filter. Khi mở URL chi tiết, dispatch load theo ID, chờ response và chỉ hiển thị not-found nếu endpoint detail xác nhận 404 theo contract.
4. **Bài 4:** Reducer được đăng ký ở key `courseData`, nhưng selector tìm `courses` nên slice expected thiếu, projector có thể lỗi/warning. Sửa key provider thành `courses` hoặc thay selector sang `courseData`. Optional selector chỉ dùng khi consumer **được phép** đọc feature vắng mặt (như root toolbar trước lazy registration), không dùng để che mismatch.
5. **Bài 5:** Root selector `selectMaybeCoursesState(root) => root.courses`; projector trả `{kind:'feature-unavailable'}` khi undefined, ngược lại `{kind:'feature-available',status:...}`. Không hiển thị 404 Course. Test bằng root object rỗng và root có `initialCoursesState`.
6. **Bài 6:** Không nên hiện 404. Đây là **state không nhất quán**: Effect có thể map sai Course ID, API trả payload không đúng hợp đồng, reducer cập nhật vào entity khác, hoặc feature bị reset/race. Selector nên trả error/invariant violation, test Effect và action/reducer; response 2xx ID sai phải tạo failure.
7. **Bài 7:** Nested subscribe để A trả chậm có thể ghi đè view của B. Reducer so `activeId` giúp bỏ action stale **khác ID**, còn `switchMap` trên GET hủy A. Nếu hai request **cùng ID** có thể overlap (hoặc có các nguồn bất đồng bộ không hủy được), dùng `requestId`/generation hoặc serialize theo ID.
8. **Bài 8:** Từ initial, VM phải `idle`; sau request, `loading`; chỉ sau `courseMissing` mới `not-found`. `selectCourseById('C-999') === undefined` có thể đúng ở cả ba thời điểm, nên không chứng minh 404.
9. **Bài 9:** Optional chaining tránh lỗi truy cập `title` của undefined, nhưng fallback “Không tìm thấy” vẫn sai khi request chưa gửi, đang loading, lỗi hoặc feature chưa có. Template nên switch theo `vm.kind` để hiện spinner/error/404/ready riêng.
10. **Bài 10:** Policy ẩn dữ liệu dùng `loading` không có Course. Stale-while-revalidate dùng `refreshing` + Course có đánh dấu stale; khi lỗi, error có thể giữ old Course **nếu cùng identity** và chú thích “dữ liệu cũ”. Khi đổi user/tenant phải reset/cách ly cache để tránh lộ dữ liệu riêng.
11. **Bài 11:** `a === b` là false vì mỗi lần gọi factory tạo `createSelector` instance mới. Không tạo selector mới mỗi CD pass; tạo ở field hoặc khi route ID thay. Map cache chỉ khi có nhu cầu thực sự và phải giới hạn số ID/lifecycle, nhất là với dữ liệu phiên.
12. **Bài 12:** Reducer clear chỉ xóa state; HTTP do Effect sở hữu vẫn chạy nếu subscription chưa bị dừng. Thêm `takeUntil(this.actions$.pipe(ofType(coursesCleared)))` trong inner, hoặc policy hủy phù hợp theo session. Test `HttpTestingController` assert các request pending có `cancelled === true` và Store đã về idle.
13. **Bài 13:** HTTP 404 → `courseMissing`/not-found; 403 → failure/forbidden; 401 → luồng xác minh/đăng nhập theo auth policy; 503/status 0 → error/retry và không kết luận existence. Nếu backend dùng 404 để ẩn quyền, client **không thể** tách biệt bằng dictionary; phải tuân theo API contract.
14. **Bài 14:** Dùng `provideRouter`, `RouterTestingHarness`, `provideStore`, `provideEffects`, `provideHttpClientTesting`; bắt GET A pending, navigate B, assert `cancelled`, flush B, assert VM ready B. Projector unit test không chạy Router lifecycle hay HttpClient subscription.
15. **Bài 15:** (1) NgRx Entity adapter/reducer; (2) routed component/facade dispatch và Effect GET; (3) Effect catchError phân biệt HTTP status rồi dispatch action; (4) selector thuần; (5) template/component; (6) Effect `switchMap`/`takeUntil` và test HTTP. Reducer không gửi HTTP, selector không tự dispatch; component không phải tự normalize entity.

## 19. Ghi nhớ

**Một entity chưa có trong Store không đồng nghĩa server đã xác nhận entity không tồn tại.** Để tránh 404 giả và crash trong Angular:

- **Feature registration:** xác định feature có được provide ở root hay lazy route. Nếu slice vắng mặt hợp lệ, dùng optional feature selector trả `feature-unavailable`; nếu vắng mặt là bug, sửa wiring.
- **State khởi tạo:** `idle` là state hợp lệ, có thể có `entities={}` và `ids=[]`. Không dùng số lượng entity để suy đã tải xong.
- **Entity selector:** trả `Course | undefined` theo dictionary, không dùng `!` hoặc tạo Course giả.
- **View model selector:** kết hợp `activeId`, status và entity để trả union `invalid-id/idle/loading/ready/not-found/error`. Chỉ HTTP 404 cho đúng identity tạo `not-found`.
- **Effect và lifecycle:** `switchMap` hủy GET cũ theo ID, `catchError` nằm trong inner và `takeUntil` xử lý logout. Response khác ID phải bị chặn; cùng ID overlap cần request token hoặc chính sách concurrency.
- **Angular Signals:** `toSignal`/`Store.selectSignal` giúp template đọc state; chúng không tự biến cache absence thành 404 hoặc tự tải HTTP.
- **Kiểm thử:** unit test projector cho từng state; TestBed kiểm feature key; `HttpTestingController` xác minh request, status, cancellation; RouterTestingHarness kiểm route reuse.

Trong mô-đun **ANGULAR_REACTIVE_PROGRAMMING**, phần quan trọng không chỉ là “tránh lỗi undefined” mà là **đặt đúng ý nghĩa vào mỗi trạng thái**. Khi selector chỉ dẫn xuất dữ liệu có nghĩa, reducer giữ bất biến, Effect sở hữu I/O và component hiển thị đầy đủ các nhánh, UI vừa đúng, vừa dễ kiểm thử, vừa tránh làm lộ dữ liệu cũ sau thay đổi route hoặc phiên.

## Tài liệu tham khảo

- [NgRx — Selectors](https://ngrx.io/guide/store/selectors): `createSelector`, `createFeatureSelector`, memoization và selector factory.
- [NgRx — Store](https://ngrx.io/guide/store): action, reducer, provider và luồng state toàn cục.
- [NgRx — Entity](https://ngrx.io/guide/entity): `createEntityAdapter`, `EntityState`, `ids`/`entities` và các selector chuẩn hóa.
- [NgRx — Feature creators](https://ngrx.io/guide/store/feature-creators): `createFeature` và generated feature selectors.
- [NgRx — Effects](https://ngrx.io/guide/effects): xử lý HTTP, `catchError` và vòng đời action.
- [NgRx — Store testing](https://ngrx.io/guide/store/testing): MockStore, override selectors và projector tests.
- [Angular — Signals](https://angular.dev/guide/signals): state hiện tại, computed và template tracking.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal` và tự cleanup subscription.
- [Angular — Read route state](https://angular.dev/guide/routing/read-route-state): `ActivatedRoute.paramMap` và route snapshots.
- [Angular — RouterTestingHarness](https://angular.dev/api/router/testing/RouterTestingHarness): test navigation và component theo route.
- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests): HttpClient Observables và unsubscribe.
- [Angular — HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController`, `flush`, `expectOne` và `cancelled`.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap): newest-wins cho GET và teardown inner Observable.
- [RxJS — takeUntil](https://rxjs.dev/api/operators/takeUntil): dừng task khi notifier phát.
- [RxJS — distinctUntilChanged](https://rxjs.dev/api/operators/distinctUntilChanged): tránh xử lý lại ID không đổi.
- [TypeScript — Narrowing](https://www.typescriptlang.org/docs/handbook/2/narrowing.html): discriminated unions và type narrowing.






