# Chuẩn hóa tập thực thể thành ids và entities

Một ứng dụng Angular quản lý các khóa học. Trang danh sách hiển thị 100 khóa học, trang yêu thích cho phép thay đổi thuộc tính `favorite`, trang chi tiết dùng cùng dữ liệu và trang tìm kiếm trả kết quả theo từ khóa. Nếu mỗi màn hình lưu một mảng `Course[]` độc lập, cùng khóa học `C-101` có thể xuất hiện nhiều bản sao; sửa tên ở màn hình này nhưng bản sao ở màn hình kia vẫn là tên cũ. Khi HTTP trả kết quả bất đồng bộ, việc ghép mảng thiếu quy tắc còn dễ sinh ID trùng, xóa nhầm và làm selector tính toán lại không cần thiết.

**Chuẩn hóa entity state** giải quyết phần tổ chức dữ liệu: lưu **danh sách ID** trong `ids` và **bảng tra cứu ID → entity** trong `entities`. Các màn hình khác nhau đọc cùng bản ghi đã chuẩn hóa; danh sách, thứ tự và quan hệ được biểu diễn rõ ràng thay vì sao chép đối tượng nhiều nơi.

```text
Trước: nhiều mảng lặp lại cùng bản ghi

allCourses = [
  { id: "C-101", title: "Angular", favorite: false },
  { id: "C-202", title: "RxJS",    favorite: true  }
]
favorites = [
  { id: "C-202", title: "RxJS cũ", favorite: true }
]

Sau: một nguồn entity chuẩn hóa

ids      = ["C-101", "C-202"]
entities = {
  "C-101": { id: "C-101", title: "Angular", favorite: false },
  "C-202": { id: "C-202", title: "RxJS",    favorite: true }
}
favoriteIds = ["C-202"]                 // nếu cần quan hệ/collection

UI danh sách, yêu thích và chi tiết
       -> selector
       -> cùng entity tại entities[id]
```

Bài thuộc chương **Entity state** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Trọng tâm ở đây là **mô hình dữ liệu chuẩn hóa và bất biến cập nhật**. HTTP/Effects, Signals và kiểm thử được dùng để cho thấy mô hình này hoạt động trong một ứng dụng reactive thật.

**Phạm vi API:** ví dụ TypeScript sử dụng Angular standalone, `@ngrx/store`, `@ngrx/entity`, `@ngrx/effects` và `Store.selectSignal` theo cấu trúc NgRx hiện đại. Những API có thể khác giữa các phiên bản Angular/NgRx; hãy dùng những package có phiên bản tương thích trong dự án. Dữ liệu và endpoint `/api/courses` là tình huống minh họa, không phải backend được Angular cung cấp sẵn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao lưu các bản sao `Course[]` trong nhiều slice dễ gây **inconsistency** và cập nhật tốn kém.
2. Mô tả cấu trúc chuẩn hóa `ids: string[]` và `entities: Record<string, Course>`, cùng các **bất biến duy nhất ID, đồng bộ danh sách/bảng tra cứu và không mutate state**.
3. Tự viết một hàm chuẩn hóa nhỏ để hiểu cách xử lý ID trùng, dữ liệu thiếu ID và thứ tự trước khi dùng thư viện.
4. Dùng `createEntityAdapter`, `EntityState`, `getInitialState` và các phương thức `addOne`, `addMany`, `setAll`, `upsertOne`, `upsertMany`, `updateOne`, `removeOne` trong NgRx.
5. Phân biệt **thêm**, **thay thế toàn tập**, **upsert**, **cập nhật một phần**, **xóa** và tác động của `sortComparer` lên thứ tự `ids`.
6. Tạo các selectors `selectIds`, `selectEntities`, `selectAll`, `selectTotal`, selector theo ID và selector kết hợp quan hệ mà không lưu dữ liệu dẫn xuất trùng.
7. Kết nối reducer chuẩn hóa với Angular `Store.selectSignal`, RxJS `switchMap`/`HttpClient`, reset theo phiên và kiểm thử HTTP/cancellation.
8. Nhận biết giới hạn của normalization với phân trang, cache, thứ tự query, bản ghi thiếu, optimistic update và dữ liệu riêng tư theo phiên.

## 2. Vì sao mảng đối tượng không luôn là mô hình tốt cho global state?

Một mảng có ích cho một danh sách nhỏ chỉ dùng tại một component. Nhưng với nhiều màn hình cùng dùng một tập thực thể, thao tác dựa vào ID xuất hiện thường xuyên.

### 2.1. Cập nhật cùng ID bằng mảng

```ts
interface Course {
  readonly id: string;
  readonly title: string;
  readonly favorite: boolean;
}

const courses: ReadonlyArray<Course> = [
  { id: 'C-101', title: 'Angular', favorite: false },
  { id: 'C-202', title: 'RxJS', favorite: true }
];

function renameInArray(
  rows: ReadonlyArray<Course>,
  id: string,
  title: string
): ReadonlyArray<Course> {
  return rows.map(course =>
    course.id === id ? { ...course, title } : course
  );
}

const updated = renameInArray(courses, 'C-101', 'Angular Signals');
```

Hàm này **đúng và bất biến** cho một mảng; không cần chuyển mọi local array sang entity map. Nhưng mỗi lần cập nhật nó phải duyệt mảng; nếu cùng Course được nhân bản trong `searchResults`, `favorites`, `recentlyViewed`, ta còn phải đồng bộ những bản sao ấy.

### 2.2. Bảng tra cứu giúp cập nhật một bản ghi theo ID

```ts
interface NormalizedCourses {
  readonly ids: ReadonlyArray<string>;
  readonly entities: Readonly<Record<string, Course>>;
}

const state: NormalizedCourses = {
  ids: ['C-101', 'C-202'],
  entities: {
    'C-101': { id: 'C-101', title: 'Angular', favorite: false },
    'C-202': { id: 'C-202', title: 'RxJS', favorite: true }
  }
};

const next: NormalizedCourses = {
  ids: state.ids,
  entities: {
    ...state.entities,
    'C-101': {
      ...state.entities['C-101'],
      title: 'Angular Signals'
    }
  }
};
```

Đọc `entities['C-101']` không cần duyệt một mảng. Với đối tượng JavaScript, phép tra cứu theo key thường có chi phí trung bình gần hằng số; **không nên hứa tuyệt đối O(1) cho mọi runtime/collision**. Khi cập nhật bất biến bằng `{...state.entities}`, JavaScript vẫn phải copy các key của dictionary, nên **không được nói một lượt cập nhật immutable luôn O(1)**. Lợi ích chính ở đây là **danh tính duy nhất, cách truy cập nhất quán và khả năng dùng selector theo ID**, không phải một phép màu xóa mọi chi phí.

### 2.3. Tách entity khỏi danh sách hiển thị

**Entity** là một bản ghi có danh tính `id`. **Collection** có thể chỉ là một tập con/quan hệ/thứ tự:

```text
entities:
  C-101 -> Course
  C-202 -> Course
  C-303 -> Course

allIds:
  [C-101, C-202, C-303]

favoriteIds:
  [C-202, C-303]

searchResultIds["angular"]:
  [C-101, C-303]

recentlyViewedIds:
  [C-303, C-101]
```

Chỉ giữ `favoriteIds` hay `searchResultIds` nếu đó thật sự là **tập con/thứ tự có ý nghĩa**. Nếu “yêu thích” chỉ có nghĩa `course.favorite === true` và không cần thứ tự riêng, có thể tính bằng selector trên `selectAll` thay vì nhân đôi `favoriteIds`. Nếu danh sách yêu thích do server phân trang/định thứ tự riêng, collection ID có thể cần lưu độc lập nhưng **không sao chép toàn bộ entity object**.

## 3. Cấu trúc `ids` và `entities` cùng những bất biến

Trong NgRx, `EntityState<T>` gồm hai phần căn bản:

```ts
interface EntityState<T> {
  ids: string[] | number[];
  entities: Record<string | number, T | undefined>;
}
```

Đây là **biểu diễn khái niệm rút gọn**, không phải định nghĩa TypeScript chính xác của tất cả phiên bản `@ngrx/entity`. Khi dùng thật, import `EntityState` từ thư viện và để compiler suy ra kiểu. Trong các ví dụ, ID là **chuỗi không rỗng**.

### 3.1. Bốn bất biến quan trọng

Với `ids = ['C-101','C-202']`:

1. **Duy nhất:** không có ID xuất hiện hai lần trong `ids`.
2. **Đối ứng:** với mỗi ID trong `ids`, `entities[id]` chứa bản ghi hợp lệ tương ứng.
3. **Đồng nhất identity:** `entities[id].id === id`, không lưu cùng Course dưới key sai.
4. **Không mutate:** reducer tạo state mới qua cập nhật bất biến; không `push` vào mảng `ids` hay sửa `state.entities[id].title` trực tiếp.

Với một tập chỉ chứa những entity đã có, có thể bổ sung bất biến `Object.keys(entities)` tương đương `ids` theo các key hợp lệ. Tuy nhiên `EntityState` thực tế có thể type `entities[id]` là `T | undefined`, vì vậy khi đọc phải xử lý absence đúng nghĩa; đừng sử dụng non-null assertion ở mọi nơi.

### 3.2. Ví dụ dữ liệu không hợp lệ

```ts
const invalid = {
  ids: ['C-101', 'C-101', 'C-999'], // trùng C-101, thiếu C-999
  entities: {
    'C-101': {
      id: 'C-202',                  // key và entity.id không khớp
      title: 'Angular',
      favorite: false
    }
  }
};
```

Nếu UI dựng danh sách bằng `ids.map(id => entities[id])`, bản ghi trùng sẽ hiển thị hai lần, ID thiếu sinh `undefined` và key sai dẫn tới hành vi không nhất quán. **Đừng bảo đảm dữ liệu hợp lệ chỉ bằng `as EntityState<Course>`**; ép kiểu không sửa dữ liệu runtime.

### 3.3. ID phải ổn định theo vòng đời entity

Khóa thường là `course.id` từ backend:

```ts
interface Course {
  readonly id: string;
  readonly title: string;
  readonly favorite: boolean;
}
```

Không chọn **index của mảng hiển thị** làm ID: index thay đổi khi sort, filter, pagination, insert/delete. Không chọn `Math.random()` mỗi lần load lại một bản ghi, vì selector và cache sẽ tưởng đó là entity mới. Khi hệ thống đa tenant có thể trùng `id` giữa hai tenant, cần key tổng hợp ổn định hoặc cache phân vùng theo tenant/session.

Ví dụ khóa tổng hợp (chỉ khi định danh nghiệp vụ yêu cầu):

```ts
interface TenantCourse extends Course {
  readonly tenantId: string;
}

function courseKey(course: TenantCourse): string {
  return JSON.stringify([course.tenantId, course.id]);
}
```

`JSON.stringify([a,b])` tránh nhập nhằng của nối chuỗi bằng dấu phân cách tự chọn (ví dụ `a:b:c`), nhưng hai phía ứng dụng phải dùng cùng quy tắc. Nếu server bảo đảm Course ID globally unique, không cần tự tạo composite key.

## 4. Tự chuẩn hóa một danh sách để hiểu thuật toán

Trước khi dùng adapter, hãy xem một hàm thuần tạo `ids` và `entities`.

### 4.1. Chuẩn hóa và kiểm tra ID

```ts
interface Course {
  readonly id: string;
  readonly title: string;
  readonly favorite: boolean;
}

interface CourseIndex {
  readonly ids: ReadonlyArray<string>;
  readonly entities: Readonly<Record<string, Course>>;
}

function normalizeCourses(
  courses: ReadonlyArray<Course>
): CourseIndex {
  const ids: string[] = [];
  const entities: Record<string, Course> = Object.create(null);

  for (const course of courses) {
    if (course.id.trim().length === 0) {
      throw new Error('Course.id không được rỗng');
    }
    if (Object.hasOwn(entities, course.id)) {
      throw new Error('ID bị trùng trong response: ' + course.id);
    }

    ids.push(course.id);
    entities[course.id] = course;
  }

  return { ids, entities };
}

const index = normalizeCourses([
  { id: 'C-101', title: 'Angular', favorite: false },
  { id: 'C-202', title: 'RxJS', favorite: true }
]);
// index.ids: ['C-101', 'C-202']
// index.entities['C-101'].title: 'Angular'
```

Hàm này chọn chính sách **reject duplicate ID** khi dữ liệu API đầu vào phải duy nhất. Có API trả bản ghi trùng có chủ đích hoặc các trang có overlap; lúc ấy bạn phải quyết định **first wins**, **last wins** hay **merge**, không mặc định một chính sách là đúng cho mọi use case. Dùng `Object.create(null)` để dictionary không kế thừa các tên property như `constructor`; với NgRx adapter, dùng cấu trúc chính thức thay vì tự thao tác object này.

**Yêu cầu môi trường:** `Object.hasOwn` thuộc JavaScript hiện đại; nếu target JS cũ, dùng `Object.prototype.hasOwnProperty.call(entities, course.id)`. TypeScript type assertion không thay kiểm tra dữ liệu API thật.

### 4.2. Phân biệt replace, add và merge

Giả sử state đã có:

```text
ids = [C-101, C-202]
entities = { C-101: Angular, C-202: RxJS }
```

API mới trả `[C-202, C-303]`. Có ba ý nghĩa:

| Command | Kết quả dự kiến | Khi dùng |
| --- | --- | --- |
| **Replace toàn tập** | `ids=[C-202,C-303]`; C-101 bị loại | Response là snapshot đầy đủ có thẩm quyền của collection |
| **Add những ID mới** | C-303 được thêm, C-202 đã tồn tại giữ theo policy thêm | Load bổ sung entity chưa từng có |
| **Upsert** | C-202 được cập nhật, C-303 được thêm, C-101 vẫn còn | Incremental refresh hoặc nhận nhiều bản ghi từ các nguồn |

**Cảnh báo:** với phân trang server, response của **trang 2** không phải snapshot toàn bộ entity cache; gọi replace toàn tập sẽ xóa entities đã tải từ trang 1. Còn khi logout/đổi tenant, lại thường cần **reset cache** để không dùng nhầm dữ liệu phiên cũ. Nghĩa của mỗi mutation phụ thuộc hợp đồng dữ liệu, không chỉ cú pháp.

## 5. `@ngrx/entity` và `createEntityAdapter`

`@ngrx/entity` cung cấp adapter thao tác bất biến trên `EntityState<T>`. Bạn không cần tự viết logic `ids.push`, sao chép toàn dictionary hay loại bản ghi khỏi hai cấu trúc trong mọi reducer. Adapter giúp bảo toàn các quy tắc cơ bản của một collection chuẩn hóa.

### 5.1. Cài đúng release line

Trong dự án đã dùng `@ngrx/store`:

```sh
npm install @ngrx/entity
```

Hãy dùng `@ngrx/entity` tương thích với các package `@ngrx/store`, `@ngrx/effects` và Angular đang có. Ví dụ này không yêu cầu chạy lệnh cài đặt ngay trong quá trình tạo tài liệu; lệnh trên là hướng dẫn cho môi trường học tập.

### 5.2. Định nghĩa một adapter duy nhất cho Course

Tệp `courses.model.ts`:

```ts
export interface Course {
  readonly id: string;
  readonly title: string;
  readonly favorite: boolean;
}

export type LoadStatus = 'idle' | 'loading' | 'success' | 'error';
```

Tệp `courses.adapter.ts`:

```ts
import { createEntityAdapter } from '@ngrx/entity';
import type { Course } from './courses.model';

export const coursesAdapter = createEntityAdapter<Course>({
  selectId: course => course.id,
  sortComparer: false
});
```

`selectId` nói rõ khóa định danh. Với entity có property `id` theo convention, một số bản NgRx có thể suy ra mặc định, nhưng định nghĩa tường minh giúp dễ hiểu và dễ đổi khi backend dùng property khác. `sortComparer:false` nghĩa là adapter **không áp quy tắc sắp xếp tự động**; thứ tự `ids` phản ánh chính sách đưa entity vào collection, **không được hứa nó luôn giống thứ tự trả về của mọi query sau các thao tác upsert/update**.

### 5.3. State gồm entity data và metadata

Tệp `courses.state.ts`:

```ts
import type { EntityState } from '@ngrx/entity';
import { coursesAdapter } from './courses.adapter';
import type { Course, LoadStatus } from './courses.model';

export interface CoursesState extends EntityState<Course> {
  readonly status: LoadStatus;
  readonly activeRequestId: number | null;
  readonly loaded: boolean;
  readonly error: string | null;
}

export const initialCoursesState: CoursesState =
  coursesAdapter.getInitialState({
    status: 'idle' as LoadStatus,
    activeRequestId: null as number | null,
    loaded: false,
    error: null as string | null
  });
```

`getInitialState` tạo `ids=[]`, `entities={}` và kết hợp metadata. Các trường này có nhiệm vụ khác nhau:

- `ids/entities`: tập những thực thể đang được cache.
- `status`: trạng thái request danh sách gần nhất do feature quản lý.
- `activeRequestId`: định danh lệnh tải đang được phép commit kết quả.
- `loaded`: cho biết đã có một lần nạp danh sách thành công; khi `ids.length===0`, nó phân biệt **chưa nạp** với **đã nạp nhưng rỗng**.
- `error`: thông báo lỗi có thể hiển thị hoặc mã lỗi đã chuẩn hóa; không nên chứa stack trace/response có PII.

Không cần lưu `total=ids.length` như một field writable thứ hai nếu tổng số entity đang cache đã có thể được selector `selectTotal` tính. Nếu tổng số bản ghi **trên server** khác số bản ghi đã cache do pagination, đó là field khác (ví dụ `serverTotal`) với hợp đồng riêng.

## 6. Actions và reducer: thêm, thay thế, upsert, sửa, xóa

Các action tách **ý định tải dữ liệu**, **kết quả từ API** và **thay đổi cục bộ**. Khi dùng chung một entity cache cho nhiều tính năng, tên action phải đủ rõ để biết ai tạo ra thay đổi.

### 6.1. Actions typed

Tệp `courses.actions.ts`:

```ts
import { createAction, props } from '@ngrx/store';
import type { Course } from './courses.model';

export const coursesLoadRequested = createAction(
  '[Courses Page] Load Requested',
  props<{ requestId: number }>()
);

export const coursesLoadSucceeded = createAction(
  '[Courses API] Load Succeeded',
  props<{
    requestId: number;
    courses: ReadonlyArray<Course>;
  }>()
);

export const coursesLoadFailed = createAction(
  '[Courses API] Load Failed',
  props<{ requestId: number; message: string }>()
);

export const coursesReceivedIncrementally = createAction(
  '[Courses API] Incremental Items Received',
  props<{ courses: ReadonlyArray<Course> }>()
);

export const courseSaved = createAction(
  '[Courses API] One Course Saved',
  props<{ course: Course }>()
);

export const courseTitleEdited = createAction(
  '[Courses Editor] Title Edited Locally',
  props<{ id: string; title: string }>()
);

export const courseDeleted = createAction(
  '[Courses API] Course Deleted',
  props<{ id: string }>()
);

export const coursesCleared = createAction(
  '[Auth] Courses Cleared'
);
```

Ở đây `courseTitleEdited` là một ví dụ thay đổi **cục bộ** để minh họa `updateOne`; trong ứng dụng thật nếu chỉnh sửa phải lưu backend, cần action `saveRequested/saveSucceeded/saveFailed` và quản lý optimistic/rollback/phiên bản. Không dùng action “Edited” để giả vờ server đã ghi.

### 6.2. Reducer kết hợp adapter và metadata

Tệp `courses.reducer.ts`:

```ts
import { createReducer, on } from '@ngrx/store';
import { coursesAdapter } from './courses.adapter';
import { initialCoursesState } from './courses.state';
import type { CoursesState } from './courses.state';
import {
  coursesLoadRequested, coursesLoadSucceeded,
  coursesLoadFailed, coursesReceivedIncrementally,
  courseSaved, courseTitleEdited, courseDeleted,
  coursesCleared
} from './courses.actions';

export const coursesReducer = createReducer(
  initialCoursesState,

  on(coursesLoadRequested, (state, { requestId }): CoursesState => ({
    ...state,
    status: 'loading',
    activeRequestId: requestId,
    error: null
  })),

  on(coursesLoadSucceeded, (state, action): CoursesState => {
    if (state.activeRequestId !== action.requestId) return state;

    // Hợp đồng: /api/courses trả snapshot ĐẦY ĐỦ.
    return coursesAdapter.setAll(action.courses, {
      ...state,
      status: 'success',
      activeRequestId: null,
      loaded: true,
      error: null
    });
  }),

  on(coursesLoadFailed, (state, action): CoursesState =>
    state.activeRequestId !== action.requestId
      ? state
      : {
          ...state,
          status: 'error',
          activeRequestId: null,
          error: action.message
        }
  ),

  on(coursesReceivedIncrementally, (state, { courses }): CoursesState =>
    coursesAdapter.upsertMany(courses, state)
  ),

  on(courseSaved, (state, { course }): CoursesState =>
    coursesAdapter.upsertOne(course, state)
  ),

  on(courseTitleEdited, (state, { id, title }): CoursesState =>
    coursesAdapter.updateOne({
      id,
      changes: { title }
    }, state)
  ),

  on(courseDeleted, (state, { id }): CoursesState =>
    coursesAdapter.removeOne(id, state)
  ),

  on(coursesCleared, (): CoursesState => initialCoursesState)
);
```

**Bất biến của reducer:**

1. `setAll` dùng cho **snapshot toàn bộ**. Nó loại entities/IDs không còn trong response của tập đang được coi là authoritative; không dùng cho một trang kết quả.
2. `upsertMany` giữ entities khác và thêm/cập nhật ID được gửi đến; thích hợp cho incremental cache, nhưng không nói toàn bộ collection đã tải xong.
3. `updateOne` chỉ sửa `title` của entity có ID tương ứng; nó không cần map toàn bộ danh sách bằng tay.
4. `removeOne` loại ID khỏi collection cùng với entry entity liên quan.
5. `coursesCleared` trả về state khởi tạo và làm rỗng cache, quan trọng khi logout/đổi phiên.
6. `activeRequestId` khiến response HTTP của request **đã bị thay thế** không được phép sửa state.

`CoursesState.loaded` sau một lần `setAll([])` là `true` dù `selectTotal===0`. Nếu GET sau đó lỗi, reducer giữ entities cũ và `loaded=true` để UI có thể hiển thị dữ liệu cache **với nhãn stale/error**, thay vì thông báo sai rằng dữ liệu mới đã được tải thành công.

### 6.3. Một bảng phân biệt các adapter operations

| Operation | ID mới | ID đã tồn tại | Các entity không có trong payload | Ý nghĩa |
| --- | --- | --- | --- | --- |
| `addOne` / `addMany` | Thêm | Bỏ qua entity đã có theo semantics add | Giữ | Chỉ thêm những bản ghi chưa tồn tại |
| `setOne` / `setMany` | Thêm | **Thay thế** entity tương ứng | Giữ | Payload mới là entity đầy đủ cho những ID được chỉ định |
| `setAll` | Thêm | Thay thế theo snapshot | **Xóa khỏi collection** | Thay toàn bộ tập entity hiện tại |
| `upsertOne` / `upsertMany` | Thêm | Cập nhật/merge entity đã có theo semantics upsert | Giữ | Đồng bộ bổ sung theo ID |
| `updateOne` / `updateMany` | Không thêm entity vắng mặt | Merge `changes` vào entity hiện có | Giữ | Patch từng entity đã có |
| `removeOne` / `removeMany` | Không liên quan | Xóa đúng ID được nêu | Giữ | Loại bản ghi khỏi collection |
| `removeAll` | Không | Xóa toàn bộ | Xóa hết | Xóa cache entity, cần phối hợp reset metadata |

Ngữ nghĩa `setOne` và `upsertOne` **không giống nhau**: `setOne` thay thế trọn entity với object mới; `upsertOne` có thể merge thuộc tính của object vào entity cũ khi cùng ID, nên payload thiếu field có thể giữ field cũ. **Nếu API trả entity đầy đủ và bạn cần response server làm nguồn sự thật**, cân nhắc `setOne` để không giữ thuộc tính đã bị server bỏ. Nếu API trả partial patch, dùng `updateOne` có contract rõ hơn thay vì ép object partial thành `Course` đầy đủ.

### 6.4. Ví dụ minh họa replacement và merge

Giả sử entity cache:

```ts
const current = {
  id: 'C-101',
  title: 'Angular',
  favorite: false
};
```

Server trả:

```ts
const fullFromServer = {
  id: 'C-101',
  title: 'Angular 2026',
  favorite: true
};
```

`setOne(fullFromServer, state)` thay entity C-101 bằng object server, còn `upsertOne(fullFromServer, state)` cũng cho dữ liệu tương tự với ba field này. Sự khác biệt xuất hiện khi object mới **thiếu thuộc tính**: upsert có thể giữ thuộc tính cũ, còn set thay thế.

Khi chỉ cần sửa favorite ở UI:

```ts
const update = {
  id: 'C-101',
  changes: { favorite: true }
};

// coursesAdapter.updateOne(update, state)
```

Không thay toàn object `Course` bằng `{favorite:true}` thiếu `id/title`. Ngoài việc vi phạm type contract, thao tác này có thể làm mất dữ liệu còn dùng ở selector khác.

## 7. Thứ tự `ids`: không phải một “chi tiết kỹ thuật vô nghĩa”

`entities` trả entity theo ID; `ids` giúp biết **có những entity nào** và **duyệt theo thứ tự nào**. Hai ứng dụng có cùng dictionary nhưng `ids` khác nhau sẽ có thứ tự danh sách khác nhau qua `selectAll`.

### 7.1. Adapter không sắp xếp tự động

Với:

```ts
const adapter = createEntityAdapter<Course>({
  selectId: course => course.id,
  sortComparer: false
});
```

`ids` không bị adapter sắp xếp lại theo `title`. Khi bạn `setAll` với một snapshot, thứ tự IDs thể hiện thứ tự được đưa vào theo semantics adapter, nhưng với `upsertMany` nhiều lần hoặc xóa/thêm, kết quả có thể khác một thứ tự do backend định nghĩa cho từng query. **Không coi thứ tự insertion của entity cache là thứ tự tìm kiếm, đánh giá hay phân trang toàn hệ thống.**

### 7.2. Adapter có `sortComparer`

Nếu danh sách ở app luôn cần sắp theo tiêu đề, có thể dùng adapter **khác** với cấu hình sắp xếp:

```ts
import { createEntityAdapter } from '@ngrx/entity';
import type { Course } from './courses.model';

export const sortedCoursesAdapter = createEntityAdapter<Course>({
  selectId: course => course.id,
  sortComparer: (left, right) =>
    left.title.localeCompare(right.title) ||
    left.id.localeCompare(right.id)
});
```

Phép so sánh dùng `id` để phá tie khi tiêu đề giống nhau, cho kết quả xác định. Khi thêm hoặc cập nhật Course khiến `title` đổi, adapter sắp xếp `ids` theo comparator này. Nhưng:

- Chi phí xử lý có thể tăng so với adapter unsorted, đặc biệt khi nhiều bản ghi.
- `localeCompare` phụ thuộc locale/collation của runtime nếu không chỉ định locale; ứng dụng đa ngôn ngữ cần quy tắc sort thống nhất.
- Một người dùng có thể chọn **sort theo rating** hoặc **sort theo thời gian**. Không nên sửa comparator của adapter mỗi lần UI chọn option: adapter là cấu hình của một entity collection, không phải trạng thái sort động của mỗi màn hình.
- Backend phân trang theo cursor/index khác có thể cung cấp thứ tự riêng; một comparator global không thể thay thế thứ tự kết quả của từng query.

### 7.3. Sort động trong selector và không nhân bản entity

Giữ entity cache unsorted, dùng selector để tạo danh sách hiển thị:

```ts
import { createSelector } from '@ngrx/store';
import { selectAllCourses } from './courses.selectors';

type SortMode = 'title-asc' | 'title-desc';

export const selectSortedCourseList = (mode: SortMode) =>
  createSelector(
    selectAllCourses,
    (courses) => {
      const collator = new Intl.Collator('vi');
      return [...courses].sort((left, right) =>
        mode === 'title-asc'
          ? collator.compare(left.title, right.title)
          : collator.compare(right.title, left.title)
      );
    }
  );
```

`[...courses]` tạo mảng mới trước khi sort, không mutate kết quả `selectAllCourses`. Đây là **view dẫn xuất**. Không lưu thêm một bản sao mutable của từng Course trong Store chỉ để sort. Với dữ liệu lớn, cân nhắc cache selector instance theo mode, dùng server sort/pagination và đo hiệu năng trước khi tối ưu.

**Lưu ý:** không dùng `ids.sort()` trực tiếp trên `EntityState` trong reducer. Vừa phá tính bất biến, vừa có thể khiến `selectAll` và memoization khó dự đoán. Chọn adapter comparator hoặc một selector trả mảng mới.

## 8. Selectors: đọc dictionary, danh sách, số lượng và tập con

Adapter cung cấp các selector thường dùng; nếu tự viết mọi phép `ids.map(id => entities[id])`, dễ bỏ sót entity vắng hoặc làm memoization kém hiệu quả.

Tệp `courses.selectors.ts`:

```ts
import {
  createFeatureSelector, createSelector
} from '@ngrx/store';
import { coursesAdapter } from './courses.adapter';
import type { Course } from './courses.model';
import type { CoursesState } from './courses.state';

export const selectCoursesState =
  createFeatureSelector<CoursesState>('courses');

const adapterSelectors =
  coursesAdapter.getSelectors(selectCoursesState);

export const selectCourseIds = adapterSelectors.selectIds;
export const selectCourseEntities = adapterSelectors.selectEntities;
export const selectAllCourses = adapterSelectors.selectAll;
export const selectCourseTotal = adapterSelectors.selectTotal;

// ID có thể chưa được cache: type thật sự là Course | undefined.
export const selectCourseById = (id: string) =>
  createSelector(
    selectCourseEntities,
    entities => entities[id]
  );

export const selectFavoriteCourses = createSelector(
  selectAllCourses,
  courses => courses.filter(course => course.favorite)
);

export const selectFavoriteCount = createSelector(
  selectFavoriteCourses,
  courses => courses.length
);

export const selectCoursesStatus = createSelector(
  selectCoursesState,
  state => state.status
);

export const selectCoursesError = createSelector(
  selectCoursesState,
  state => state.error
);

export const selectCoursesLoaded = createSelector(
  selectCoursesState,
  state => state.loaded
);
```

### 8.1. Hai nguồn ý nghĩa không thể thay thế

| Selector | Trả về | Không bảo đảm |
| --- | --- | --- |
| `selectCourseIds` | Những ID đang cache, theo thứ tự adapter | Server toàn bộ hệ thống chỉ có các ID ấy |
| `selectCourseEntities` | Dictionary để tra theo ID | Một ID vắng mặt nghĩa là server xác nhận 404 |
| `selectAllCourses` | Mảng Course được dựng từ `ids/entities` | Đây là kết quả mới nhất cho mọi query/pagination |
| `selectCourseTotal` | Số entity đang cache | Tổng bản ghi trên backend |
| `selectFavoriteCourses` | Bản ghi trong cache có `favorite=true` | Server đã xác nhận danh sách yêu thích là đầy đủ |
| `selectCoursesStatus` | Tình trạng request của collection trong feature | Tình trạng riêng của mỗi entity ID |
| `selectCoursesLoaded` | Đã từng tải thành công snapshot collection | Cache chưa stale |

**Ví dụ:** khi API trả danh sách rỗng sau GET thành công:

```text
status = success
loaded = true
ids = []
entities = {}
selectCourseTotal = 0
```

Đây là “**đã tải nhưng collection rỗng**”. Khi vừa khởi tạo:

```text
status = idle
loaded = false
ids = []
entities = {}
selectCourseTotal = 0
```

Cùng tổng số 0 nhưng **ý nghĩa UX khác nhau**. Template không nên chỉ kiểm `courses().length===0` rồi luôn hiển thị “Không tìm thấy”.

### 8.2. Selector cho view model danh sách

Tạo union cho giao diện:

Tệp `courses-list.vm.ts`:

```ts
import type { Course } from './courses.model';

export type CoursesListVm =
  | { readonly kind: 'idle' }
  | {
      readonly kind: 'loading';
      readonly previous: ReadonlyArray<Course>;
    }
  | {
      readonly kind: 'empty';
      readonly courses: readonly [];
    }
  | {
      readonly kind: 'ready';
      readonly courses: ReadonlyArray<Course>;
    }
  | {
      readonly kind: 'error';
      readonly message: string;
      readonly previous: ReadonlyArray<Course>;
    };
```

Tệp `courses-list.selectors.ts`:

```ts
import { createSelector } from '@ngrx/store';
import type { CoursesListVm } from './courses-list.vm';
import {
  selectAllCourses, selectCoursesState
} from './courses.selectors';

export const selectCoursesListVm = createSelector(
  selectCoursesState,
  selectAllCourses,
  (state, courses): CoursesListVm => {
    if (state.status === 'idle') return { kind: 'idle' };

    if (state.status === 'loading') {
      return { kind: 'loading', previous: courses };
    }

    if (state.status === 'error') {
      return {
        kind: 'error',
        message: state.error ?? 'Không tải được khóa học.',
        previous: courses
      };
    }

    return courses.length === 0
      ? { kind: 'empty', courses: [] }
      : { kind: 'ready', courses };
  }
);
```

**Giả định của VM này:** `status='success'` nghĩa là snapshot toàn collection đã tải; do đó `courses.length===0` là “collection rỗng”. Nếu ứng dụng chỉ tải từng trang, hoặc đang áp filter/query, phải chuyển sang VM có metadata `query/page/hasMore/serverTotal`; không dùng `empty` ở đây để kết luận mọi Course đều không tồn tại.

Nhánh `loading.previous` và `error.previous` cho phép hiển thị dữ liệu đã cache **có nhãn dữ liệu cũ**. Nếu dữ liệu là riêng tư và session đã đổi, reducer phải reset cache ngay; không hiển thị `previous` từ phiên khác. Nếu UI không chấp nhận stale data, chỉ hiển thị loading/error và bỏ `previous`.

### 8.3. Selector theo ID phải xử lý absence

```ts
const idSelector = selectCourseById('C-101');

// Khi C-101 chưa được đưa vào cache:
// idSelector trả Course | undefined.
```

Không dùng `entities[id]!` để ép tồn tại; `!` chỉ ảnh hưởng TypeScript, không kiểm runtime. Nếu màn hình chi tiết cần phân biệt `loading`, `404` và `error`, hãy kết hợp selector theo ID với **state tải riêng của chi tiết**, không suy `404` từ dictionary vắng. Đây là phạm vi của thiết kế status/request metadata, chứ không phải tính năng tự động của Entity Adapter.

### 8.4. Memoization và tính bất biến

`createSelector` thường memoize theo tham chiếu các input selector. Nếu reducer thay một Course nhưng giữ nguyên object cho các Course khác và tạo dictionary mới bất biến, selector theo ID của Course **không đổi** có thể tiếp tục trả cùng object reference, giúp downstream không làm thêm việc không cần thiết.

Ngược lại:

```ts
// KHÔNG NÊN: đột biến trực tiếp object trong state.
const course = state.entities['C-101'];
if (course) {
  (course as { title: string }).title = 'Tên bị sửa ngầm';
}
```

State gốc đổi bên trong mà reference của entity/dictionary có thể giữ nguyên; memoization và `Store.selectSignal` không có cơ hội phát hiện thay đổi theo semantics bất biến. Dùng adapter `updateOne`/`setOne` tạo state mới và giữ reducers thuần.

### 8.5. Selector factory cho nhiều ID

```ts
const selectorA = selectCourseById('C-101');
const selectorB = selectCourseById('C-101');
console.log(selectorA === selectorB); // false
```

Mỗi lần gọi factory tạo một selector instance với cache memoization riêng. Với một routed component có ID thay theo URL, có thể tạo một selector khi ID thay, không tạo lại trong template getter liên tục. Nếu dùng registry cache theo ID cho ứng dụng lớn, hãy đặt giới hạn/eviction và reset theo phiên, tránh giữ tham chiếu entity của user cũ.

## 9. Quan hệ giữa các entity: normalized foreign keys và join bằng selector

Normalization đặc biệt hữu ích khi Course có instructor và tags. Nếu mỗi Course nhúng toàn bộ Instructor object, một lần cập nhật tên giảng viên buộc sửa **mọi** Course có instructor ấy.

### 9.1. Mô hình lồng sâu dễ nhân bản

```ts
interface NestedCourse {
  readonly id: string;
  readonly title: string;
  readonly instructor: {
    readonly id: string;
    readonly name: string;
  };
}

const nested: NestedCourse[] = [
  {
    id: 'C-101',
    title: 'Angular',
    instructor: { id: 'I-01', name: 'Mai' }
  },
  {
    id: 'C-202',
    title: 'RxJS',
    instructor: { id: 'I-01', name: 'Mai' }
  }
];
```

Hai Course chứa hai bản sao của giảng viên I-01. Nếu đổi tên “Mai” thành “Mai Anh”, phải tìm mọi chỗ đã embed.

### 9.2. Lưu quan hệ bằng ID

```ts
interface CourseRef {
  readonly id: string;
  readonly title: string;
  readonly instructorId: string;
  readonly tagIds: ReadonlyArray<string>;
}

interface Instructor {
  readonly id: string;
  readonly name: string;
}

interface EntityGraph {
  readonly courseIds: ReadonlyArray<string>;
  readonly courses: Readonly<Record<string, CourseRef>>;
  readonly instructors: Readonly<Record<string, Instructor>>;
}

const graph: EntityGraph = {
  courseIds: ['C-101', 'C-202'],
  courses: {
    'C-101': {
      id: 'C-101', title: 'Angular',
      instructorId: 'I-01',
      tagIds: ['T-ANG', 'T-TS']
    },
    'C-202': {
      id: 'C-202', title: 'RxJS',
      instructorId: 'I-01',
      tagIds: ['T-RX']
    }
  },
  instructors: {
    'I-01': { id: 'I-01', name: 'Mai' }
  }
};
```

Giờ chỉ có một bản ghi `Instructor I-01`. Quan hệ One-to-Many được thể hiện bằng `instructorId`; nhiều tags dùng `tagIds`. Với quan hệ Many-to-Many phức tạp hoặc một quan hệ có metadata (ví dụ vai trò, ngày tạo), có thể lưu riêng **join entities** thay vì chỉ mảng IDs.

### 9.3. Join khi đọc, không persist bản sao được dẫn xuất

```ts
interface CourseCard {
  readonly id: string;
  readonly title: string;
  readonly instructorName: string;
}

function selectCourseCards(graph: EntityGraph): CourseCard[] {
  return graph.courseIds.flatMap(id => {
    const course = graph.courses[id];
    if (!course) return [];

    const instructor = graph.instructors[course.instructorId];
    return [{
      id: course.id,
      title: course.title,
      instructorName: instructor?.name ?? 'Chưa có giảng viên'
    }];
  });
}
```

Trong NgRx thật, tạo `createSelector(selectCourseEntities, selectInstructorEntities, ..., projector)` để memoize join; hàm thuần trên minh họa thuật toán. **Fallback “Chưa có giảng viên” là thông báo UI**, không tạo Instructor giả trong entity cache.

Khi instructor I-01 đổi tên, selector join dẫn xuất lại card của các Course liên quan; không cần dispatch action sửa title của tất cả Course. Nếu quan hệ được tải không đồng bộ, có thể cần view model `loading-instructor`/`missing-instructor` riêng; không tự hiểu mọi foreign key chưa tìm được là dữ liệu bị xóa.

## 10. Angular standalone component đọc NgRx Store bằng Signals

`Store.selectSignal(selector)` tạo Signal **đọc** state từ Store, phù hợp Angular template. Nó không nhân bản entity vào một writable Signal mới và không cần `subscribe` thủ công.

### 10.1. Command service sở hữu request ID

Tệp `courses.commands.ts`:

```ts
import { Injectable, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import {
  coursesLoadRequested, coursesCleared,
  courseTitleEdited, courseDeleted
} from './courses.actions';

@Injectable({ providedIn: 'root' })
export class CoursesCommands {
  private readonly store = inject(Store);
  private nextRequestId = 0;

  loadSnapshot(): void {
    this.store.dispatch(
      coursesLoadRequested({ requestId: ++this.nextRequestId })
    );
  }

  renameLocally(id: string, title: string): void {
    this.store.dispatch(courseTitleEdited({ id, title }));
  }

  removeAfterServerConfirmed(id: string): void {
    // Chỉ gọi sau khi DELETE API được xác nhận, hoặc từ Effect
    // phát action courseDeleted({id}) theo hợp đồng.
    this.store.dispatch(courseDeleted({ id }));
  }

  clearForSessionChange(): void {
    this.store.dispatch(coursesCleared());
  }
}
```

`nextRequestId` tăng đơn điệu trong vòng đời root service, dùng làm **correlation ID của command**. Nếu app có nhiều nguồn dispatch `coursesLoadRequested` ngoài service này, cần một cơ chế sinh ID tập trung, không cho mỗi component tự khởi tạo từ số 1 và vô tình trùng token. Trong production, ID nên gắn thêm **session/tenant epoch** nếu data phụ thuộc quyền.

Tệp này cũng cho thấy action `courseDeleted` phản ánh **xóa đã được server xác nhận**: nút xóa UI không nên gọi `removeAfterServerConfirmed` trước khi giao dịch DELETE thực sự được xác nhận, trừ khi thiết kế rõ optimistic delete và rollback.

### 10.2. Trang danh sách chỉ đọc selector và phát command

Tệp `courses-page.component.ts`:

```ts
import { Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { CoursesCommands } from './courses.commands';
import { selectCoursesListVm } from './courses-list.selectors';
import {
  selectFavoriteCount, selectCourseTotal
} from './courses.selectors';

@Component({
  selector: 'app-courses-page',
  standalone: true,
  template: `
    <main>
      <h1>Khóa học</h1>
      <p>Đang cache {{ total() }} thực thể.</p>
      <p>Yêu thích trong cache: {{ favoriteCount() }}.</p>

      <button type="button"
              (click)="reload()"
              [disabled]="vm().kind === 'loading'">
        Tải lại danh sách
      </button>

      @if (vm(); as view) {
        @switch (view.kind) {
          @case ('idle') {
            <p>Chưa tải danh sách khóa học.</p>
          }
          @case ('loading') {
            <p role="status">Đang tải khóa học...</p>
            @if (view.previous.length > 0) {
              <p>Dữ liệu cũ đang được giữ trong cache.</p>
            }
          }
          @case ('empty') {
            <p>Danh sách khóa học đã tải nhưng rỗng.</p>
          }
          @case ('error') {
            <p role="alert">{{ view.message }}</p>
            @if (view.previous.length > 0) {
              <p>Cache có dữ liệu cũ, không phải response mới nhất.</p>
            }
          }
          @case ('ready') {
            <ul>
              @for (course of view.courses; track course.id) {
                <li>
                  {{ course.title }}
                  @if (course.favorite) {
                    <span>★</span>
                  }
                </li>
              }
            </ul>
          }
        }
      }
    </main>
  `
})
export class CoursesPageComponent {
  private readonly store = inject(Store);
  private readonly commands = inject(CoursesCommands);

  readonly vm = this.store.selectSignal(selectCoursesListVm);
  readonly total = this.store.selectSignal(selectCourseTotal);
  readonly favoriteCount =
    this.store.selectSignal(selectFavoriteCount);

  reload(): void {
    this.commands.loadSnapshot();
  }
}
```

Các selector của adapter ở `courses.selectors.ts` và selector view model ở `courses-list.selectors.ts` được import từ đúng tệp nơi chúng được khai báo. Component chỉ đọc state bằng `selectSignal`; nó không tự cập nhật dictionary.

### 10.3. Vì sao không copy toàn bộ Store sang một Signal writable?

Anti-pattern:

```ts
// Không nên tạo hai nguồn writable cho cùng entity:
const localCourses = signal<Course[]>([]);
store.select(selectAllCourses).subscribe(courses => {
  localCourses.set(courses);
});

// Một handler khác lại tự localCourses.update(...).
```

Lúc này có hai nơi “sở hữu” cùng dữ liệu. Khi Store cập nhật, local mutation có thể bị ghi đè; khi local cập nhật, reducer/other selectors không biết. Dùng `selectSignal`/`toSignal` như **adapter đọc**, còn mọi mutation nghiệp vụ qua actions/reducer. Local Signal vẫn thích hợp cho các state thuần UI không cần global Store như `isMenuOpen`, `selectedTab` hoặc giá trị nhập chưa submit.

### 10.4. Bootstrap root Store và Effects

Tệp `app.config.ts`:

```ts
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

Tệp `main.ts`:

```ts
import { bootstrapApplication } from '@angular/platform-browser';
import { CoursesPageComponent } from './courses-page.component';
import { appConfig } from './app.config';

bootstrapApplication(CoursesPageComponent, appConfig)
  .catch(error => console.error(error));
```

Đây là **phương án root feature đơn giản**. Trong ứng dụng có lazy routes, có thể dùng `provideStore()` ở root và `provideState('courses', coursesReducer)` trong route providers; **không đăng ký một feature key hai lần**. Component chỉ được đọc feature selector khi đã có provider thích hợp.

## 11. RxJS/HttpClient: nạp snapshot và hủy request cũ

Entity adapter không biết HTTP. Nó chỉ biến một state và payload entity thành state mới. **NgRx Effects** sở hữu luồng bất đồng bộ: một action yêu cầu tải sinh HTTP GET, response thành công phát action mang một snapshot đầy đủ; lỗi phát action thất bại.

### 11.1. Xác minh response trước khi cho adapter xử lý

Không nên ép response `unknown` thành `Course[]` mà không kiểm, nhất là khi adapter cần ID ổn định. Ta dùng một validator runtime nhỏ:

Tệp `courses.validation.ts`:

```ts
import type { Course } from './courses.model';

export function isCourse(value: unknown): value is Course {
  if (typeof value !== 'object' || value === null) {
    return false;
  }

  const entry = value as Record<string, unknown>;
  return typeof entry['id'] === 'string' &&
    entry['id'].trim().length > 0 &&
    typeof entry['title'] === 'string' &&
    typeof entry['favorite'] === 'boolean';
}

export function isFullCourseSnapshot(
  value: unknown
): value is ReadonlyArray<Course> {
  if (!Array.isArray(value)) return false;

  const ids = new Set<string>();
  for (const item of value) {
    if (!isCourse(item)) return false;
    if (ids.has(item.id)) return false;
    ids.add(item.id);
  }

  return true;
}
```

Validator này chỉ kiểm **schema tối thiểu và ID trùng** cho một snapshot. Với production, có thể dùng schema validator chuyên dụng, kiểm những field bắt buộc khác và quy tắc business. Mục đích là không để reducer `setAll` nhận một response trùng ID hoặc thiếu ID mà vẫn giả vờ thành công.

### 11.2. Effect đầy đủ: `switchMap`, `catchError`, `takeUntil`

Tệp `courses.effects.ts`:

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  catchError, map, of, switchMap, takeUntil
} from 'rxjs';
import {
  coursesLoadRequested, coursesLoadSucceeded,
  coursesLoadFailed, coursesCleared
} from './courses.actions';
import { isFullCourseSnapshot } from './courses.validation';

@Injectable()
export class CoursesEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly loadSnapshot$ = createEffect(() =>
    this.actions$.pipe(
      ofType(coursesLoadRequested),
      // Chỉ GET mới nhất được phép ghi vào collection.
      switchMap(({ requestId }) =>
        this.http.get<unknown>('/api/courses').pipe(
          map(payload =>
            isFullCourseSnapshot(payload)
              ? coursesLoadSucceeded({ requestId, courses: payload })
              : coursesLoadFailed({
                  requestId,
                  message: 'API trả về danh sách không hợp lệ.'
                })
          ),
          catchError(() => of(coursesLoadFailed({
            requestId,
            message: 'Không thể tải danh sách khóa học.'
          }))),
          // Dừng GET đang chạy khi session bị xóa.
          takeUntil(this.actions$.pipe(ofType(coursesCleared)))
        )
      )
    )
  );
}
```

### 11.3. Timeline end-to-end

```text
T0  Store: ids=[], loaded=false, status=idle
T1  UI click Tải lại -> CoursesCommands.loadSnapshot()
T2  dispatch coursesLoadRequested({requestId:1})
    reducer: activeRequestId=1, status=loading
T3  Effect GET /api/courses (request #1)
T4  HTTP 200 [
      {id:"C-101", title:"Angular", favorite:false},
      {id:"C-202", title:"RxJS", favorite:true}
    ]
T5  validator kiểm schema + ID duy nhất
T6  dispatch coursesLoadSucceeded({requestId:1,courses})
T7  reducer setAll -> ids=[C-101,C-202], entities={...},
    loaded=true, status=success, activeRequestId=null
T8  selectAllCourses / selectCourseTotal / selectFavoriteCount
    trả dữ liệu dẫn xuất, component cập nhật qua selectSignal.
```

Nếu HTTP trả `[]` hợp lệ, vẫn phát `coursesLoadSucceeded`, reducer `loaded=true`, `status=success` và `selectCoursesListVm.kind='empty'`. **Không nhầm `[]` với request chưa chạy.**

### 11.4. Vì sao có cả `switchMap` và `activeRequestId`?

Hai lớp bảo vệ khác nhau:

- `switchMap` unsubscribe GET trước khi GET mới đến. Với Angular `HttpClient`, unsubscribe request đang pending thường dẫn đến hủy ở phía client; đây là chính sách *latest wins* cho **request đọc**.
- `activeRequestId` bảo vệ **reducer** khỏi action success/failure lỗi thời do các nguồn khác dispatch, action được replay hoặc một lớp async không hủy được. Chỉ requestId của command đang active có quyền thay snapshot.

`switchMap` hữu ích cho GET danh sách mới nhất, **không tự động phù hợp** với mutation POST/PATCH (server có thể đã ghi dù client hủy). Khi viết mutation, dùng policy theo key `exhaustMap`/`concatMap`, operation ID, idempotency và reconciliation tùy hợp đồng server.

### 11.5. Vì sao `catchError` nằm bên trong HTTP?

Nếu `catchError` được đặt **sau** `switchMap` của toàn `actions$` rồi trả một Observable fallback hữu hạn, nguồn effect có thể hoàn tất sau lần lỗi đầu và không nghe command sau đó. Catch **bên trong** `http.get(...).pipe(...)` biến lỗi riêng từng request thành `coursesLoadFailed`, outer action stream vẫn tiếp tục nhận các load khác.

### 11.6. Logout là ranh giới cache và subscription

`coursesCleared` có hai tác dụng trong ví dụ:

1. **Reducer** về `initialCoursesState`, xóa entity cache có thể chứa dữ liệu riêng của phiên trước.
2. **Effect** dùng `takeUntil` hủy GET đang chờ, tránh request cũ ghi kết quả sau khi session đã kết thúc.

Đây chỉ là phía client. Ứng dụng thật phải logout/invalidate session phía server và kiểm quyền từng API. Đừng chỉ đổi Signal `isLoggedIn=false` mà để root Store chứa entity riêng của người dùng cũ; cache cũng có thể được persist ra storage và cần xóa theo quy tắc bảo mật.

**Điểm cần bổ sung cho production:** effect hiện chưa gate **request mới phát sau logout**. Session coordinator/guard phải chỉ cho người đã xác thực gọi `loadSnapshot`, hoặc Effect phải kiểm auth state trước khi thực hiện HTTP. Nếu nhiều tenant dùng chung session, áp dụng cache namespace và request epoch theo tenant/user, không xem `requestId` đơn thuần là authorization.

## 12. Phân trang, lọc và số lượng server: một EntityState chưa đủ

NgRx Entity chuẩn hóa **những entity đang cache**, không tự biết dữ liệu từ server là trang 1, trang 2, tập kết quả của query nào, hay đã tải hết dữ liệu chưa.

### 12.1. Khi `setAll` trở thành lỗi mất dữ liệu

Giả sử server trả hai trang:

```text
GET /api/courses?page=1
  -> [C-101, C-202]

GET /api/courses?page=2
  -> [C-303, C-404]
```

Nếu reducer gọi `setAll` cho **mỗi trang**:

```text
Sau trang 1:
  ids = [C-101, C-202]

Sau trang 2 gọi setAll:
  ids = [C-303, C-404]  // mất entities trang 1!
```

Nếu thay bằng `upsertMany`:

```text
Sau trang 2 gọi upsertMany:
  ids = [C-101, C-202, C-303, C-404]  // cache chứa cả hai trang
```

Nhưng vẫn chưa đủ để render **đúng thứ tự page query** khi có sort/filter/cursor khác nhau. Bạn cần metadata trang/query song song với entity cache.

### 12.2. Lưu danh sách ID của từng query

```ts
import type { EntityState } from '@ngrx/entity';

interface Course {
  readonly id: string;
  readonly title: string;
  readonly favorite: boolean;
}

interface CoursePage {
  readonly ids: ReadonlyArray<string>;
  readonly nextCursor: string | null;
  readonly totalFromServer: number | null;
  readonly status: 'idle' | 'loading' | 'success' | 'error';
}

interface PagedCourseState extends EntityState<Course> {
  readonly pagesByQuery: Readonly<Record<string, CoursePage>>;
}

// Ví dụ cache:
// pagesByQuery['sort=newest&page=1'].ids = ['C-303', 'C-101']
// pagesByQuery['sort=title&page=1'].ids  = ['C-101', 'C-202']
```

`pagesByQuery` lưu **thứ tự và thành viên của từng kết quả**, còn `entities` giữ chi tiết Course dùng chung. Cần định nghĩa query key chuẩn hóa (sort/filter/page/user/tenant) để tránh nhập nhằng. Với cursor, thứ tự token/cursor là do server quyết định, không tự sort `ids` thay cho API.

### 12.3. Hiển thị theo page IDs

```ts
interface Course {
  readonly id: string;
  readonly title: string;
  readonly favorite: boolean;
}

function selectPageCourses(
  pageIds: ReadonlyArray<string>,
  entities: Readonly<Record<string, Course | undefined>>
): Course[] {
  return pageIds.flatMap(id => {
    const entity = entities[id];
    return entity ? [entity] : [];
  });
}
```

**Không âm thầm bỏ ID thiếu nếu đó là lỗi dữ liệu quan trọng.** `flatMap` ở trên minh họa cách dựng danh sách an toàn, nhưng nếu `pagesByQuery` đã ở `success` mà entity được hứa tồn tại lại vắng, nên bổ sung state “missing cached entity/invariant violation” hoặc load lại. Những ID có thể chưa được nạp theo thiết kế phải có trạng thái partial/pending riêng.

### 12.4. `selectTotal` khác với tổng số bản ghi trên server

`selectTotal` đếm số entity trong **cache hiện tại**. Nếu chỉ tải 2 trang mỗi trang 20 khóa học, `selectTotal===40` dù server báo `totalFromServer=450`.

| Số lượng | Ví dụ | Nguồn |
| --- | ---: | --- |
| Entity cache | 40 | `selectTotal` từ `ids` |
| Kết quả của trang hiện hành | 20 | `pagesByQuery[currentQuery].ids.length` |
| Tổng kết quả server cho filter | 450 | API response metadata |
| Số favorite trong cache | 12 | Selector `selectFavoriteCount` |

Không gọi bốn số này chung một tên `total` trong view model nếu chúng có hợp đồng khác nhau.

### 12.5. Invalidation và partial cache

Giả sử Course C-101 được xóa ở server. Xóa entity khỏi `entities` bằng `removeOne` có thể khiến `pagesByQuery` vẫn chứa ID C-101, tạo **dangling reference**. Cần quyết định:

- Xóa C-101 khỏi **mọi** page ID list mà cache đang giữ, đồng thời điều chỉnh metadata nếu có quy tắc hợp lệ.
- Hoặc đánh dấu các page liên quan là **stale** rồi refetch theo query/cursor tương ứng.

Không sửa `totalFromServer` bằng cách trừ 1 một cách máy móc nếu server có filter/quyền/đếm không đồng bộ; chọn metadata canonical từ API hoặc chính sách optimistic có rollback.

## 13. Cập nhật optimistic trên một entity: chuẩn hóa giúp rollback đúng ID

Một lợi thế rõ ràng của normalized state là có thể cập nhật/rollback **một entity** mà không khôi phục toàn bộ danh sách cũ. Ví dụ nút Yêu thích muốn phản hồi ngay rồi gửi PATCH.

### 13.1. Vì sao rollback cả `ids/entities` là nguy hiểm?

```text
T0: C-101.favorite=false, C-202.favorite=false
T1: optimistic C-101=true  -> PATCH A pending
T2: optimistic C-202=true  -> PATCH B pending
T3: PATCH B thành công
T4: PATCH A thất bại
```

Nếu rollback A bằng cách phục hồi **toàn bộ snapshot state ở T0**, C-202 sẽ bị trả về false dù B đã lưu thành công. Với normalized state, snapshot một entity `C-101` và rollback **chỉ entity đó**.

### 13.2. Action có operation ID

```ts
import { createAction, props } from '@ngrx/store';
import type { Course } from './courses.model';

export const favoriteSaveOptimistic = createAction(
  '[Favorite UI] Save Optimistic',
  props<{
    id: string;
    desired: boolean;
    operationId: number;
  }>()
);

export const favoriteSaveConfirmed = createAction(
  '[Favorite API] Save Confirmed',
  props<{
    id: string;
    operationId: number;
    canonical: Course;
  }>()
);

export const favoriteSaveRejected = createAction(
  '[Favorite API] Save Rejected',
  props<{
    id: string;
    operationId: number;
    message: string;
  }>()
);
```

Các action này là **ví dụ bổ sung cho phiên bản optimistic**, không được tự động phát từ Effect tải danh sách mục 11. Ứng dụng production cần một command/effect PATCH riêng sở hữu mutation và correlation ID.

### 13.3. Pending registry theo ID

```ts
interface PendingFavorite {
  readonly operationId: number;
  readonly before: boolean;
}

interface FavoritePendingState {
  readonly pendingById:
    Readonly<Record<string, PendingFavorite>>;
  readonly errorsById:
    Readonly<Record<string, string>>;
}

// Ví dụ:
// pendingById['C-101'] = {operationId: 7, before: false}
```

Đừng lưu một `boolean isSaving` cho **toàn danh sách** nếu yêu cầu cho phép người dùng cập nhật C-101 và C-202 song song. `pendingById` giúp chặn thao tác trùng trên **cùng ID**, trong khi ID khác vẫn chạy.

### 13.4. Reducer minh họa rollback theo ID và token

Mô hình tối giản sau dùng một state riêng để minh họa; nó không thay thế `CoursesState` của phần tải snapshot. Nếu tích hợp vào feature thật, mở rộng `CoursesState` với `pendingById/errorsById` và khởi tạo metadata trước khi thêm handlers:

```ts
import { createReducer, on } from '@ngrx/store';
import { coursesAdapter } from './courses.adapter';
import { initialCoursesState } from './courses.state';
import type { CoursesState } from './courses.state';
import {
  favoriteSaveOptimistic,
  favoriteSaveConfirmed,
  favoriteSaveRejected
} from './favorite.actions';

interface PendingFavorite {
  readonly operationId: number;
  readonly before: boolean;
}

interface OptimisticCoursesState extends CoursesState {
  readonly pendingById:
    Readonly<Record<string, PendingFavorite>>;
  readonly errorsById:
    Readonly<Record<string, string>>;
}

function omitKey<T>(
  source: Readonly<Record<string, T>>,
  id: string
): Record<string, T> {
  const next = { ...source };
  delete next[id];
  return next;
}

export const optimisticInitialState: OptimisticCoursesState = {
  ...initialCoursesState,
  pendingById: {},
  errorsById: {}
};

export const optimisticReducer = createReducer(
  optimisticInitialState,

  on(favoriteSaveOptimistic, (state, action): OptimisticCoursesState => {
    const course = state.entities[action.id];
    if (!course || state.pendingById[action.id]) return state;

    return coursesAdapter.updateOne({
      id: action.id,
      changes: { favorite: action.desired }
    }, {
      ...state,
      pendingById: {
        ...state.pendingById,
        [action.id]: {
          operationId: action.operationId,
          before: course.favorite
        }
      },
      errorsById: omitKey(state.errorsById, action.id)
    });
  }),

  on(favoriteSaveConfirmed, (state, action): OptimisticCoursesState => {
    if (
      state.pendingById[action.id]?.operationId !==
      action.operationId
    ) {
      return state;
    }

    // Server phải trả đúng entity đang được commit.
    if (action.canonical.id !== action.id) return state;

    return coursesAdapter.setOne(action.canonical, {
      ...state,
      pendingById: omitKey(state.pendingById, action.id)
    });
  }),

  on(favoriteSaveRejected, (state, action): OptimisticCoursesState => {
    const pending = state.pendingById[action.id];
    if (!pending || pending.operationId !== action.operationId) {
      return state; // result cũ không có quyền rollback.
    }

    return coursesAdapter.updateOne({
      id: action.id,
      changes: { favorite: pending.before }
    }, {
      ...state,
      pendingById: omitKey(state.pendingById, action.id),
      errorsById: {
        ...state.errorsById,
        [action.id]: action.message
      }
    });
  })
);
```

Trong ví dụ này, `initialCoursesState` được import từ `./courses.state`. Reducer từ chối optimistic request mới cho ID đang pending, vì vậy contract UI/effect phải **không gửi PATCH cho command bị reducer từ chối**; không được nghĩ rằng chỉ bỏ qua action ở reducer sẽ tự ngăn side effect ở Effect khác.

**Hai điểm cần chú ý:**

1. Action confirmed với ID server sai hiện bị bỏ, khiến pending có thể bị kẹt. Trong Effect PATCH thực tế, **validate response và phát action rejected** khi response sai ID, hoặc xác định một trạng thái reconciliation riêng. Đừng chỉ dựa vào reducer guard.
2. Rollback ở đây chỉ phục hồi field `favorite` đã sửa. Nếu server đồng thời sửa `title`, không thay toàn entity bằng snapshot cũ và làm mất thay đổi khác. Với nhiều mutation chồng trên **cùng field cùng ID**, phải chọn queue/operation registry/ETag để xử lý thứ tự và conflict.

### 13.5. NgRx Entity không tự làm optimistic update

Adapter cho phép `updateOne`/`setOne`/`removeOne` bất biến; **nó không tạo operation token, không hủy HTTP và không giải quyết rollback server**. Những phần đó thuộc command/Effect/reducer metadata và API contract. Cần tránh nhận định “đã dùng EntityAdapter thì tự có transaction hoặc cache consistency”.

## 14. State theo phiên, SSR và bảo mật dữ liệu

Normalization giúp nhiều component chia sẻ entity cache — vì vậy nếu cache chứa dữ liệu riêng, **rủi ro chia sẻ nhầm giữa các phiên cũng rộng hơn**.

### 14.1. Logout và chuyển tenant

Một quy tắc thực hành:

```text
Auth user A -> GET /api/courses -> entities của A
  |
  +-- logout / session expired
           -> hủy GET và mutations pending theo policy
           -> reset entity cache và page/search ID collections
           -> xóa persisted cache theo phạm vi user A

Auth user B -> GET /api/courses -> entities của B
  (không tự tiếp tục dùng entities riêng của A)
```

Không chỉ chuyển `auth.kind='anonymous'` mà để `entities` cũ được render bởi component khác. Nếu Course là dữ liệu công khai dùng được xuyên phiên, có thể chia cache theo public/private, nhưng phải dựa trên hợp đồng dữ liệu và phân quyền server.

### 14.2. SSR phải có owner theo request

Trong Angular SSR, không đặt Store chứa entity riêng của user trong một **module-global singleton dùng chung giữa nhiều request**. Mỗi server request/render phải có context phiên phù hợp; các bản ghi nhạy cảm không được serialize vào HTML/chuyển cho user khác. `EntityState` chỉ là cấu trúc dữ liệu, không phải security boundary.

### 14.3. Server authoritative khi nhiều client sửa cùng entity

Một client có thể cache Course version 5, trong khi client khác đã lưu version 6. `upsertOne` theo response cũ không ngăn lost update giữa người dùng. Nếu nghiệp vụ cần nhất quán mạnh hơn:

- Dùng version/ETag và request conditional (`If-Match`) để server từ chối ghi dựa trên dữ liệu cũ.
- Hoặc idempotency key/operation ID khi thao tác cần an toàn trước retry.
- Khi `409/412`, không tự ghi đè cache mãi; reload/reconcile phiên bản canonical, báo conflict theo UX.
- Đặt `revision` vào entity nếu backend cung cấp và quyết định quy tắc tiếp nhận event server theo revision (không dùng đơn thuần thời điểm callback).

Đây là logic đồng bộ nhiều client, **khác** quy tắc uniqueness của `ids`. Adapter không giải quyết conflict giữa client và backend.

## 15. Kiểm thử reducer, adapter và selector: dữ liệu phải chuẩn hóa thật

Các test bên dưới dùng Jasmine style (`describe/it/expect`) thường gặp trong Angular. Mục tiêu là kiểm **hành vi có thể quan sát**, không phải chỉ gọi hàm rồi nhìn console.

### 15.1. Helper dựng state từ một snapshot

Tệp `courses.reducer.spec.ts`:

```ts
import {
  coursesLoadRequested, coursesLoadSucceeded,
  coursesReceivedIncrementally, courseSaved,
  courseTitleEdited, courseDeleted, coursesCleared
} from './courses.actions';
import { coursesReducer } from './courses.reducer';
import { initialCoursesState } from './courses.state';
import type { Course } from './courses.model';

const A: Course = {
  id: 'C-101', title: 'Angular', favorite: false
};
const B: Course = {
  id: 'C-202', title: 'RxJS', favorite: true
};
const C: Course = {
  id: 'C-303', title: 'NgRx', favorite: false
};

function loadedState(courses: ReadonlyArray<Course>) {
  const loading = coursesReducer(
    initialCoursesState,
    coursesLoadRequested({ requestId: 1 })
  );
  return coursesReducer(
    loading,
    coursesLoadSucceeded({ requestId: 1, courses })
  );
}

describe('normalized CoursesState', () => {
  it('khởi tạo ids=[], entities={} và loaded=false', () => {
    expect(initialCoursesState.ids).toEqual([]);
    expect(initialCoursesState.entities).toEqual({});
    expect(initialCoursesState.status).toBe('idle');
    expect(initialCoursesState.loaded).toBeFalse();
  });

  it('setAll tạo một entry cho mỗi ID hợp lệ', () => {
    const result = loadedState([A, B]);

    expect(result.ids).toEqual(['C-101', 'C-202']);
    expect(result.entities['C-101']).toEqual(A);
    expect(result.entities['C-202']).toEqual(B);
    expect(result.loaded).toBeTrue();
    expect(result.status).toBe('success');
    expect(new Set(result.ids).size).toBe(result.ids.length);
  });

  it('snapshot mới loại entity không còn trong collection', () => {
    const first = loadedState([A, B]);
    const loading = coursesReducer(
      first,
      coursesLoadRequested({ requestId: 2 })
    );
    const replaced = coursesReducer(
      loading,
      coursesLoadSucceeded({
        requestId: 2,
        courses: [B, C]
      })
    );

    expect(replaced.ids).toEqual(['C-202', 'C-303']);
    expect(replaced.entities['C-101']).toBeUndefined();
    expect(replaced.entities['C-303']).toEqual(C);

    // State trước vẫn có A: không mutate object trước.
    expect(first.entities['C-101']).toEqual(A);
  });

  it('upsertMany cập nhật ID có sẵn và thêm ID mới', () => {
    const first = loadedState([A, B]);
    const incomingB: Course = {
      ...B, title: 'RxJS 2026'
    };
    const next = coursesReducer(
      first,
      coursesReceivedIncrementally({
        courses: [incomingB, C]
      })
    );

    expect(next.ids).toEqual(['C-101', 'C-202', 'C-303']);
    expect(next.entities['C-101']).toEqual(A);
    expect(next.entities['C-202']?.title).toBe('RxJS 2026');
    expect(next.entities['C-303']).toEqual(C);
    expect(next.ids.length).toBe(3);
  });

  it('updateOne sửa title mà không xóa thuộc tính favorite', () => {
    const first = loadedState([A, B]);
    const next = coursesReducer(
      first,
      courseTitleEdited({
        id: 'C-202',
        title: 'RxJS nâng cao'
      })
    );

    expect(next.entities['C-202']).toEqual({
      id: 'C-202',
      title: 'RxJS nâng cao',
      favorite: true
    });
    expect(first.entities['C-202']?.title).toBe('RxJS');
  });

  it('removeOne xóa đồng bộ ids và entities', () => {
    const first = loadedState([A, B]);
    const next = coursesReducer(
      first,
      courseDeleted({ id: 'C-101' })
    );
    expect(next.ids).toEqual(['C-202']);
    expect(next.entities['C-101']).toBeUndefined();
    expect(next.entities['C-202']).toEqual(B);
  });

  it('sau GET snapshot rỗng thì loaded=true dù total=0', () => {
    const result = loadedState([]);
    expect(result.ids).toEqual([]);
    expect(result.loaded).toBeTrue();
    expect(result.status).toBe('success');
  });

  it('response request cũ không được thay snapshot mới', () => {
    const first = coursesReducer(
      initialCoursesState,
      coursesLoadRequested({ requestId: 7 })
    );
    const second = coursesReducer(
      first,
      coursesLoadRequested({ requestId: 8 })
    );
    const stale = coursesReducer(
      second,
      coursesLoadSucceeded({
        requestId: 7,
        courses: [A]
      })
    );

    expect(stale).toBe(second);
    expect(stale.ids).toEqual([]);
    expect(stale.activeRequestId).toBe(8);
  });

  it('clear reset cache và metadata', () => {
    const first = loadedState([A, B]);
    const reset = coursesReducer(first, coursesCleared());

    expect(reset).toEqual(initialCoursesState);
    expect(reset.entities['C-101']).toBeUndefined();
  });
});
```

Các bài test trên chứng minh **hợp đồng reducer**:

- `setAll` thay thế collection khi snapshot đầy đủ.
- `upsertMany` thêm/cập nhật mà không xóa các entity khác.
- `updateOne` thay một field; các field khác giữ nguyên.
- `removeOne` làm hai nửa `ids/entities` đồng bộ.
- Request cũ không commit; reset session đưa cache về trạng thái ban đầu.

**Không dựa vào thứ tự `ids` ở test có `sortComparer` khác false**; ở ví dụ này adapter khai báo `sortComparer:false` nên expected order phản ánh những thao tác đã thực hiện. Nếu đổi comparator, phải cập nhật expectation.

### 15.2. Test sort comparer chạy theo entity title

Tệp `courses.sorting.spec.ts`:

```ts
import { createEntityAdapter } from '@ngrx/entity';
import type { Course } from './courses.model';

it('sortComparer sắp ids và phản ứng khi sort key đổi', () => {
  const adapter = createEntityAdapter<Course>({
    selectId: c => c.id,
    sortComparer: (a, b) =>
      a.title.localeCompare(b.title) ||
      a.id.localeCompare(b.id)
  });

  const state = adapter.addMany([
    { id: 'C-101', title: 'Zebra', favorite: false },
    { id: 'C-202', title: 'Beta', favorite: false }
  ], adapter.getInitialState());

  expect(state.ids).toEqual(['C-202', 'C-101']);

  const renamed = adapter.updateOne({
    id: 'C-101',
    changes: { title: 'Alpha' }
  }, state);

  expect(renamed.ids).toEqual(['C-101', 'C-202']);
  expect(renamed.entities['C-101']?.title).toBe('Alpha');
  expect(state.entities['C-101']?.title).toBe('Zebra');
});
```

`sortComparer` không phải sắp xếp theo query từ server và không phụ thuộc lựa chọn sort của từng trang nếu bạn không thiết kế thêm selector/query state. Test này chứng minh adapter có thể thay thứ tự `ids` khi `title` được sửa.

### 15.3. Test selector base và view model

Tệp `courses.selectors.spec.ts`:

```ts
import {
  selectAllCourses, selectCourseById,
  selectCourseTotal, selectFavoriteCount
} from './courses.selectors';
import { selectCoursesListVm } from './courses-list.selectors';
import {
  coursesReducer
} from './courses.reducer';
import { initialCoursesState } from './courses.state';
import {
  coursesLoadRequested, coursesLoadSucceeded
} from './courses.actions';

it('thiếu ID trong entities chỉ có nghĩa cache miss', () => {
  const byId = selectCourseById('C-999');
  expect(byId.projector(initialCoursesState.entities))
    .toBeUndefined();
});

it('initial -> idle, HTTP thành công [] -> empty', () => {
  expect(selectCoursesListVm.projector(
    initialCoursesState, []
  )).toEqual({ kind: 'idle' });

  const loading = coursesReducer(
    initialCoursesState,
    coursesLoadRequested({ requestId: 1 })
  );
  expect(selectCoursesListVm.projector(
    loading, []
  )).toEqual({ kind: 'loading', previous: [] });

  const empty = coursesReducer(
    loading,
    coursesLoadSucceeded({ requestId: 1, courses: [] })
  );
  expect(selectCoursesListVm.projector(empty, []))
    .toEqual({ kind: 'empty', courses: [] });
});

it('adapter selectors và favorite count dùng cùng cache', () => {
  const state = coursesReducer(
    coursesReducer(
      initialCoursesState,
      coursesLoadRequested({ requestId: 1 })
    ),
    coursesLoadSucceeded({
      requestId: 1,
      courses: [
        { id: 'C-101', title: 'Angular', favorite: false },
        { id: 'C-202', title: 'RxJS', favorite: true }
      ]
    })
  );

  // Test integration selector với root object đúng feature key.
  const root = { courses: state };
  expect(selectCourseTotal(root)).toBe(2);
  expect(selectAllCourses(root).map(c => c.id))
    .toEqual(['C-101', 'C-202']);
  expect(selectFavoriteCount(root)).toBe(1);
});
```

`selectCourseById.projector(...)` kiểm thao tác đọc dictionary. `selectCoursesListVm.projector(...)` kiểm mapping trạng thái. Còn `selectCourseTotal(root)` và `selectAllCourses(root)` kiểm cả **wiring feature key** trong một root object. Với lazy feature, cần thêm TestBed/Router test để chắc chắn provider được đăng ký trước khi consumer đọc.

### 15.4. Test validator chống response thiếu ID/trùng ID

Tệp `courses.validation.spec.ts`:

```ts
import { isFullCourseSnapshot } from './courses.validation';

it('chấp nhận [] là một snapshot rỗng hợp lệ', () => {
  expect(isFullCourseSnapshot([])).toBeTrue();
});

it('từ chối payload không phải mảng', () => {
  expect(isFullCourseSnapshot(null)).toBeFalse();
  expect(isFullCourseSnapshot({ error: 'server' })).toBeFalse();
});

it('từ chối ID trùng và ID rỗng', () => {
  expect(isFullCourseSnapshot([
    { id: 'C-101', title: 'Angular', favorite: false },
    { id: 'C-101', title: 'Angular cũ', favorite: true }
  ])).toBeFalse();

  expect(isFullCourseSnapshot([
    { id: ' ', title: 'Thiếu ID', favorite: false }
  ])).toBeFalse();
});

it('từ chối entity sai kiểu', () => {
  expect(isFullCourseSnapshot([
    { id: 'C-101', title: 'Angular', favorite: 'yes' }
  ])).toBeFalse();
});
```

Các test này ngăn response thiếu hợp đồng đi vào `setAll` trong Effect mẫu. Chúng không thay việc backend phải cung cấp ID duy nhất và bảo đảm quyền truy cập.

## 16. Kiểm thử HTTP integration: `setAll`, request mới và session reset

Unit tests chỉ chạy reducer không chứng minh Effect đã subscribe `HttpClient` hoặc hủy request cũ. `HttpTestingController` giả lập response có thứ tự và cho phép kiểm `cancelled`.

Tệp `courses.effects.spec.ts`:

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideEffects } from '@ngrx/effects';
import { Store, provideStore } from '@ngrx/store';
import {
  coursesLoadRequested, coursesCleared
} from './courses.actions';
import { coursesReducer } from './courses.reducer';
import { CoursesEffects } from './courses.effects';
import {
  selectCoursesState, selectCourseTotal,
  selectCourseEntities
} from './courses.selectors';

describe('normalized courses + HTTP Effect', () => {
  let store: Store;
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

    store = TestBed.inject(Store);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  it('GET snapshot đầy đủ cập nhật ids, entities và loaded', () => {
    const state = store.selectSignal(selectCoursesState);
    const count = store.selectSignal(selectCourseTotal);

    store.dispatch(coursesLoadRequested({ requestId: 1 }));
    expect(state().status).toBe('loading');
    expect(state().loaded).toBeFalse();

    const request = http.expectOne('/api/courses');
    expect(request.request.method).toBe('GET');
    request.flush([
      { id: 'C-101', title: 'Angular', favorite: false },
      { id: 'C-202', title: 'RxJS', favorite: true }
    ]);

    expect(state().status).toBe('success');
    expect(state().loaded).toBeTrue();
    expect(state().activeRequestId).toBeNull();
    expect(state().ids).toEqual(['C-101', 'C-202']);
    expect(count()).toBe(2);
  });

  it('GET [] thành công khác hoàn toàn request chưa chạy', () => {
    const state = store.selectSignal(selectCoursesState);
    const count = store.selectSignal(selectCourseTotal);

    expect(state().loaded).toBeFalse();
    store.dispatch(coursesLoadRequested({ requestId: 1 }));
    http.expectOne('/api/courses').flush([]);

    expect(state().loaded).toBeTrue();
    expect(state().status).toBe('success');
    expect(count()).toBe(0);
  });

  it('request B thay request A, GET A bị unsubscribe', () => {
    const state = store.selectSignal(selectCoursesState);

    store.dispatch(coursesLoadRequested({ requestId: 1 }));
    const requestA = http.expectOne('/api/courses');
    expect(requestA.cancelled).toBeFalse();

    store.dispatch(coursesLoadRequested({ requestId: 2 }));
    expect(requestA.cancelled).toBeTrue();
    expect(state().activeRequestId).toBe(2);

    const requestB = http.expectOne('/api/courses');
    requestB.flush([
      { id: 'C-303', title: 'NgRx', favorite: false }
    ]);

    expect(state().ids).toEqual(['C-303']);
    expect(state().status).toBe('success');
    expect(state().activeRequestId).toBeNull();
  });

  it('GET lỗi 503 vẫn nhận được lần yêu cầu sau', () => {
    const state = store.selectSignal(selectCoursesState);

    store.dispatch(coursesLoadRequested({ requestId: 1 }));
    http.expectOne('/api/courses').flush(
      { message: 'Unavailable' },
      { status: 503, statusText: 'Service Unavailable' }
    );

    expect(state().status).toBe('error');
    expect(state().error).toContain('Không thể tải');

    store.dispatch(coursesLoadRequested({ requestId: 2 }));
    http.expectOne('/api/courses').flush([
      { id: 'C-101', title: 'Angular', favorite: false }
    ]);

    expect(state().status).toBe('success');
    expect(state().error).toBeNull();
    expect(state().ids).toEqual(['C-101']);
  });

  it('payload có ID trùng bị từ chối, không làm hỏng cache', () => {
    const state = store.selectSignal(selectCoursesState);

    store.dispatch(coursesLoadRequested({ requestId: 1 }));
    http.expectOne('/api/courses').flush([
      { id: 'C-101', title: 'Angular', favorite: false }
    ]);
    expect(state().ids).toEqual(['C-101']);

    store.dispatch(coursesLoadRequested({ requestId: 2 }));
    http.expectOne('/api/courses').flush([
      { id: 'C-202', title: 'RxJS A', favorite: false },
      { id: 'C-202', title: 'RxJS B', favorite: true }
    ]);

    expect(state().status).toBe('error');
    expect(state().error).toContain('không hợp lệ');
    expect(state().ids).toEqual(['C-101']);
    expect(state().loaded).toBeTrue();
  });

  it('logout xóa cache và hủy HTTP đang pending', () => {
    const state = store.selectSignal(selectCoursesState);
    const entities = store.selectSignal(selectCourseEntities);

    store.dispatch(coursesLoadRequested({ requestId: 1 }));
    const pending = http.expectOne('/api/courses');
    expect(pending.cancelled).toBeFalse();

    store.dispatch(coursesCleared());

    expect(pending.cancelled).toBeTrue();
    expect(state().status).toBe('idle');
    expect(state().ids).toEqual([]);
    expect(state().loaded).toBeFalse();
    expect(entities()['C-101']).toBeUndefined();
  });
});
```

**Điều kiện chạy các test này:** trong `beforeEach`, `provideHttpClient()` được đăng ký **trước** `provideHttpClientTesting()` để test backend thay thế đúng client backend. Mỗi `it` chạy với TestBed/Store mới, có `afterEach verify`. Test không dùng browser extension; đồng bộ response bằng `flush`, không cần `fakeAsync` khi code không có timer.

### 16.1. Kết luận đúng từ `request.cancelled`

`requestA.cancelled === true` chứng minh **subscription HTTP trong client đã bị hủy** khi lệnh mới đến. Nó **không chứng minh** backend chưa nhận GET hay một mutation server đã được rollback. Với GET cache snapshot, hủy và bỏ response cũ thường đúng; với POST/PATCH, phải thiết kế concurrency và idempotency cụ thể.

### 16.2. Unit test và integration test đo các ranh giới khác nhau

| Loại test | Chứng minh | Không tự chứng minh |
| --- | --- | --- |
| Hàm `normalizeCourses` | Reject duplicate ID, dựng ids/entities đúng | Effect có gọi HTTP không |
| Reducer/adapter | Bất biến add/set/upsert/update/remove | HTTP request cũ đã bị hủy |
| Selector/projector | Dẫn xuất đúng view model và entity theo ID | Route lazy provider đã đăng ký |
| `HttpTestingController` | Body/URL/status, số request, canceled | Backend thật có commit hay chưa |
| Router integration | ID từ URL và lifecycle component | Dữ liệu server có quyền đọc không |
| E2E có backend | Luồng sản phẩm qua giao diện và API | Mọi race condition nếu thiếu kiểm test deterministic |

Nếu test selector pass nhưng production UI vẫn hiện bản ghi cũ sau logout, cần kiểm **session reset + Store scope + HTTP** chứ không đổ lỗi cho `selectAll`.

## 17. Khi nào không nên chuẩn hóa, và bảng lỗi thường gặp

### 17.1. Không phải mọi mảng đều cần `EntityState`

Normalization phù hợp khi:

- Nhiều feature/component cần truy cập hoặc cập nhật **cùng entity theo ID**.
- Danh sách có nhiều entry, nhiều nguồn HTTP, nhiều query/filter khác nhau và cần tránh duplicate copies.
- Có quan hệ One-to-Many/Many-to-Many hoặc các collection ID khác nhau cùng trỏ về entity.
- Cần cache, cập nhật một phần, rollback một ID hoặc normalize response của API.

Chưa chắc cần khi:

- Component chỉ có 3 tùy chọn tĩnh `['small','medium','large']`, không có identity hay update từng item.
- Một form local có danh sách control tạm thời được quản lý hoàn toàn bởi Reactive Forms.
- Một biểu đồ chỉ dùng một mảng điểm thời gian có thứ tự và không cập nhật theo ID.
- Data được load một lần, hiển thị đơn giản và không chia sẻ giữa nhiều feature; `ReadonlyArray<T>` có thể rõ ràng và dễ bảo trì hơn.

Normalization làm mô hình phức tạp hơn: phải quản lý IDs, metadata, quan hệ, partial cache và invalidation. Quyết định dựa trên **bài toán danh tính và truy cập**, không dựa vào phong cách “NgRx thì mọi mảng phải là entity”.

### 17.2. Các anti-pattern và cách sửa

| Hiện tượng | Nguyên nhân thường gặp | Hướng sửa |
| --- | --- | --- |
| Một Course xuất hiện hai lần trên danh sách | Dữ liệu đầu vào trùng ID hoặc tự `push` vào `ids` | Validate/dedupe, dùng adapter, kiểm invariants |
| `ids` chứa C-101 nhưng `entities['C-101']` thiếu | Sửa mỗi nửa state bằng tay | Adapter CRUD, kiểm cả ids/entities |
| C-101 đổi tên ở chi tiết nhưng danh sách vẫn cũ | Hai bản sao Course ở hai Store slices | Một entity cache, các list chỉ giữ ID |
| `setAll` trang 2 xóa trang 1 | Coi response trang là snapshot toàn tập | `upsertMany` + page IDs riêng |
| Dùng `upsertMany` để đồng bộ snapshot đầy đủ | Entity đã bị server xóa vẫn nằm trong cache | `setAll` nếu response thực sự đầy đủ |
| `addOne` không cập nhật entity cũ | Dùng “add” thay vì “update/set/upsert” | Chọn operation theo semantics |
| `setOne` làm mất field không có trong partial response | Thay cả entity bằng partial object | Dùng `updateOne`/contract payload đầy đủ |
| `upsertOne` giữ field cũ đáng lẽ server bỏ | Upsert merge với response không đầy đủ/đã đổi schema | Dùng `setOne` canonical hoặc normalize response |
| UI reorder bất ngờ khi title đổi | Adapter có `sortComparer` theo title | Tách view sort và xác minh comparator |
| UI thứ tự sai sau phân trang | Dùng `ids` của toàn cache làm page order | Lưu `pagesByQuery[query].ids` |
| `selectTotal===20` nhưng server báo 450 | Nhầm cache count và server count | Metadata `serverTotal` riêng |
| Chưa tải mà hiện “không có dữ liệu” | Chỉ kiểm `ids.length===0` | Kết hợp `loaded/status` |
| Cache miss bị hiểu là HTTP 404 | `entities[id]===undefined` | HTTP/Effect status hoặc detail VM riêng |
| Entity ID đổi thành ID mới nhưng key vẫn cũ | Dùng `updateOne` để “rename key” tùy tiện | Quy định ID immutable; remove old + add new theo contract |
| Selector không cập nhật sau mutation | Reducer sửa trực tiếp object/array | Adapter immutable update, tránh `push`/property assignment |
| Số selector tăng theo mỗi render | Tạo selector factory trong getter/template | Tạo selector theo ID khi input đổi |
| Dùng `sort()` trực tiếp trên `selectAllCourses` | Mutate mảng dẫn xuất | `[...courses].sort(...)` trong selector |
| GET cũ ghi đè snapshot mới | Không hủy, reducer không kiểm token | `switchMap` + `activeRequestId` |
| API trả object không có ID | Cast response rồi đưa vào adapter | Validate runtime, phát failure |
| C-101 mất sau khi kết hợp dữ liệu từ hai API | Dùng `setAll` trên incremental payload | `upsertMany` và xác định nguồn nào authoritative |
| Logout user A nhưng user B thấy Course A | Cache không reset/phân vùng | `coursesCleared`, cancel HTTP, session cache key |
| Cập nhật A lỗi làm mất success B | Rollback toàn bộ state snapshot | Snapshot theo ID/field/token |
| Foreign key Instructor thiếu làm trang crash | `instructors[course.instructorId]!` | Optional reference/VM loading và kiểm data integrity |
| Devtools thấy `loadRequested` nhưng không có `loaded` | Effect HTTP lỗi/hủy/không đăng ký | Network, Effects config, `HttpTestingController` |

### 17.3. Cách chọn operation: một bảng quyết định nhanh

| Câu hỏi nghiệp vụ | Operation hợp lý |
| --- | --- |
| API trả toàn bộ danh sách có thẩm quyền, cần thay collection đang cache? | `setAll(snapshot)` |
| API trả thêm trang khác, không được xóa entities đã có? | `upsertMany(pageItems)` cộng page metadata |
| Một entity mới được tạo và chắc chắn chưa có ID đó? | `addOne(entity)` |
| Backend gửi bản canonical đầy đủ cho ID sau khi save? | `setOne(canonical)` |
| Chỉ thay `favorite` của entity đã có? | `updateOne({id,changes:{favorite}})` |
| Một số entity mới/cũ đến từ WebSocket? | `upsertMany(events)`, nhưng kiểm revision/session |
| Server xác nhận xóa C-101? | `removeOne('C-101')` cộng invalidation page refs |
| Logout và phải xóa toàn bộ cache riêng? | Action clear/reset state, dừng request + xóa persisted cache |

**Không dùng cùng một operation cho tất cả mọi endpoint.** Từ “GET danh sách” không đủ xác định `setAll` hay `upsertMany` — điều quyết định là **phạm vi snapshot** theo API contract.

### 17.4. Review bất biến trước khi tối ưu hiệu năng

Hãy kiểm theo thứ tự:

1. Mỗi entity có **ID hợp lệ, ổn định và duy nhất** trong namespace đang dùng?
2. Các cập nhật thêm/xóa có giữ `ids/entities` đồng bộ?
3. Một entity chỉ có **một nguồn dữ liệu chính**, các collection khác chỉ giữ ID/view?
4. Request metadata có phân biệt `idle/loading/success/error` và partial/complete?
5. Thứ tự `ids` có đúng ý nghĩa cần dùng? Nếu không, UI có dùng page/sort selector riêng?
6. Session/tenant có khả năng tái sử dụng một ID với quyền khác không? Cache được reset/phân vùng chưa?
7. Response lỗi thời có bị bỏ; mutation rollback có token không?
8. Projector có thuần và dữ liệu có immutable để memoization hoạt động đúng?

Chỉ sau khi contract đúng, đo `selectAll`, join selectors, change detection và hiệu năng cập nhật với dataset thực tế. **Normalization trước hết là mô hình dữ liệu nhất quán**, sau đó mới là công cụ tối ưu truy cập.

## 18. Bài tập thực hành

### Bài 1 — Chuẩn hóa một mảng cụ thể

Cho:

```ts
const rows = [
  { id: 'C-101', title: 'Angular', favorite: false },
  { id: 'C-202', title: 'RxJS', favorite: true },
  { id: 'C-303', title: 'NgRx', favorite: false }
];
```

Viết chính xác `ids` và `entities` sau normalization, giữ thứ tự đầu vào. Nêu bốn bất biến bạn cần kiểm. Giả sử API thêm một Course với `id='C-202'` lần thứ hai: muốn từ chối trùng ID, phải kiểm ở bước nào?

### Bài 2 — Sửa một entity không làm mất field

Entity C-202 ban đầu `{id:'C-202',title:'RxJS',favorite:true}`. Người dùng đổi tên thành `'RxJS nâng cao'`. Viết `adapter.updateOne` để title đổi và favorite vẫn true. Tại sao `setOne({id:'C-202',title:'RxJS nâng cao'})` là không hợp đồng nếu `Course` yêu cầu `favorite`?

### Bài 3 — `setAll` hay `upsertMany`?

Cache:

```text
ids = [C-101, C-202]
```

Lần lượt xét:

1. API trả snapshot toàn bộ hệ thống `[C-202,C-303]`.
2. API trả trang 2 `[C-303,C-404]`.
3. WebSocket thông báo cập nhật thuộc tính C-202.
4. Người dùng logout.

Chọn operation phù hợp và mô tả ID còn lại trong cache. Chỉ ra trường hợp nào cần metadata thêm để giữ đúng thứ tự trang.

### Bài 4 — Chọn ID đúng

Một danh sách Course đang sort theo title; developer dùng vị trí index của `@for` làm entity ID. Sau khi thêm Course mới ở đầu, UI có thể sai thế nào? Sửa bằng ID backend và `@for (...; track course.id)`. Khi có hai tenant cùng có Course `C-101`, khóa entity nên được thiết kế thế nào?

### Bài 5 — Tìm invariant bị phá

Cho:

```ts
const invalid = {
  ids: ['C-101', 'C-101', 'C-999'],
  entities: {
    'C-101': { id: 'C-202', title: 'Angular', favorite: false }
  }
};
```

Liệt kê tối thiểu ba bất biến sai. Vì sao `as EntityState<Course>` không sửa được lỗi runtime? Viết một hàm assertion hoặc bộ test kiểm sự duy nhất/có mặt/identity.

### Bài 6 — Đếm entity cache khác đếm server

Backend báo có `450` khóa học khớp filter. Client chỉ nạp 2 trang, mỗi trang 20 Course; một số ID overlap khiến cache có `38` entity duy nhất. Giá trị `selectTotal` là bao nhiêu? Nên hiển thị `450` từ đâu? Số bản ghi trang hiện hành lấy từ đâu? Vì sao không dùng `ids.length` để phân trang server?

### Bài 7 — Quan hệ Instructor One-to-Many

Hai Course C-101 và C-202 cùng có instructor I-01. Hãy thiết kế normalized `courses/entities` và `instructors/entities`, giữ `instructorId` trên Course. Khi I-01 đổi tên, thay state nào? Viết hàm join trả `CourseCard` và xử lý trường hợp instructor chưa tải.

### Bài 8 — Thứ tự hiển thị và sortComparer

Adapter `sortComparer:false` nhận C-101 title Zebra và C-202 title Beta. UI muốn sắp theo title tăng dần, đồng thời trang tìm kiếm được backend trả thứ tự relevance riêng. Nên dùng sortComparer global hay selector theo mode? Nếu chọn `sortComparer` theo title rồi cập nhật Zebra thành Alpha, `ids` thay đổi thế nào?

### Bài 9 — Status ban đầu và snapshot rỗng

State A: `status='idle', loaded=false, ids=[]`. State B: `status='success', loaded=true, ids=[]`. Với mỗi state, view nên hiển thị gì? Vì sao `selectTotal===0` không phân biệt được? Viết union `idle/loading/empty/ready/error` tối thiểu.

### Bài 10 — HTTP cũ đến sau

GET snapshot #1 được gửi, sau đó người dùng bấm reload khiến GET #2 được gửi. Nếu #1 trả sau #2, state có thể sai thế nào khi reducer không có `activeRequestId`? Viết timeline đúng cho `switchMap` và test `requestA.cancelled===true`. Khi nào cần cả token ở reducer?

### Bài 11 — Validator response

API trả:

```json
[
  { "id": "C-101", "title": "Angular", "favorite": false },
  { "id": "C-101", "title": "Angular cũ", "favorite": true }
]
```

Theo validator của bài, response có được dùng với `setAll` không? Nếu API có hợp đồng “last item wins”, phải đổi quy trình ở đâu? Vì sao không nên để reducer tự im lặng chấp nhận dữ liệu không rõ quy tắc?

### Bài 12 — Logout và rò cache

Người dùng A tải danh sách riêng, rồi logout. Người dùng B vào cùng tab và mở `/courses`. Nếu component chỉ ẩn bằng `@if(authenticated())` nhưng root Store chưa reset, nguy cơ gì? Hãy nêu thứ tự thao tác: auth/session, action reset, HTTP teardown, persisted state và load của B.

### Bài 13 — Optimistic rollback đúng ID

Ban đầu A.favorite=false, B.favorite=false. Cả hai được optimistic thành true. PATCH B thành công, PATCH A lỗi. Kết quả đúng là gì? Tại sao không rollback cả `CoursesState` snapshot? Cần `pendingById` và `operationId` để giải quyết tình huống callback cũ nào?

### Bài 14 — Selector factory và bộ nhớ

Một getter trong template gọi `selectCourseById(id)` mỗi lần change detection. Điều gì xảy ra với memoization? Viết cách tạo selector một lần cho ID cố định và cách subscribe khi route ID thay theo `switchMap` hoặc adapter khác. Vì sao `Map` cache không giới hạn có thể trở thành vấn đề?

### Bài 15 — Kiểm thử ba tầng

Lập ba test độc lập cho một GET snapshot:

1. Reducer: `setAll` từ `[C-101,C-202]` sang `[C-202,C-303]`.
2. Selector: `selectCourseTotal===2` và `selectFavoriteCount===1`.
3. HTTP: request mới hủy request cũ, response rỗng hợp lệ tạo `loaded=true`.

Chỉ ra mỗi test chứng minh gì và không chứng minh gì. Test nào cần `TestBed`, `HttpTestingController`?

## 19. Đáp án và gợi ý tự đối chiếu

1. **Bài 1:** `ids=['C-101','C-202','C-303']` và `entities` có ba key tương ứng, mỗi value giữ đúng ID/title/favorite từ input. Bất biến: ID duy nhất, mỗi ID có entity, key bằng `entity.id`, cập nhật bất biến. Với chính sách reject duplicate, hàm normalize phải kiểm `Set.has(id)` hoặc `Object.hasOwn(entities,id)` **trước khi thêm**.

2. **Bài 2:** `adapter.updateOne({id:'C-202',changes:{title:'RxJS nâng cao'}},state)`. Field `favorite` của entity giữ true. `setOne` yêu cầu một `Course` đầy đủ; object thiếu `favorite` vừa vi phạm type vừa có thể xóa field nghiệp vụ khi replace.

3. **Bài 3:** (1) `setAll([C-202,C-303])` cho snapshot đầy đủ nên C-101 bị loại. (2) `upsertMany([C-303,C-404])` giữ cache của trang 1, còn thứ tự trang 2 phải lưu vào `pagesByQuery`. (3) `updateOne` cho partial hoặc `upsertOne` cho canonical entity/full event đã validate, kiểm revision nếu có. (4) `coursesCleared` reset cả entity cache và metadata, đồng thời hủy request theo session.

4. **Bài 4:** Index thay khi sort/chèn, khiến tracking và mapping ID không còn trỏ đúng Course; có thể render state/nút cho bản ghi khác. Dùng `course.id` ổn định và `track course.id`. Nếu ID trùng giữa tenants, phân vùng cache theo tenant hoặc sử dụng khóa tổng hợp ổn định gồm `tenantId + courseId` theo hợp đồng API.

5. **Bài 5:** `C-101` trùng trong `ids`; `C-999` trong ids không có entity; `entities['C-101'].id='C-202'` không khớp key; thêm nữa key C-202 có thể vắng. Type assertion không sửa dữ liệu runtime. Kiểm `new Set(ids).size===ids.length`, mọi `entities[id]` tồn tại, `entities[id].id===id` và các key không chứa orphan.

6. **Bài 6:** `selectTotal===38` vì cache có 38 entity duy nhất. Tổng `450` phải lấy từ metadata API cho đúng query/filter; trang hiện hành đếm theo danh sách IDs của trang ấy (có thể 20), không từ `ids` toàn cache. Các trang overlap không có nghĩa server chỉ có 38 kết quả.

7. **Bài 7:** Course chỉ lưu `instructorId:'I-01'` và `tagIds`; Instructor cache lưu một `I-01`. Khi đổi tên giảng viên, update entity Instructor một lần; selector join đọc `courses[id].instructorId` rồi lookup `instructors['I-01']`, nếu chưa tải trả placeholder UI/VM loading, không tạo bản sao Instructor giả trong entity state.

8. **Bài 8:** Với nhiều sort modes và relevance từ server, giữ adapter unsorted và sắp xếp/truy vấn bằng selector hoặc page IDs theo server. Nếu adapter sorted theo title, ban đầu `ids=[C-202,C-101]`; đổi Zebra → Alpha sẽ thành `[C-101,C-202]`. Không dùng thứ tự này thay relevance order của API tìm kiếm.

9. **Bài 9:** A là `idle`/“Chưa tải dữ liệu” hoặc chờ lệnh tải; B là `empty`/“Đã tải nhưng không có khóa học”. `selectTotal===0` ở cả hai vì chỉ đếm cache. VM phải kết hợp `status/loaded` với `selectAll` và lỗi riêng, không suy trạng thái qua độ dài mảng.

10. **Bài 10:** Không có cancellation/token, response #1 cũ có thể gọi `setAll` sau #2 và ghi đè snapshot mới. `switchMap` unsubscribe GET #1 khi request #2 được dispatch; `HttpTestingController` giữ #1 pending, dispatch #2, assert `requestA.cancelled===true`, flush #2. `activeRequestId` là lớp phòng vệ nếu có action cũ từ nguồn khác hoặc không thể cancel; không dùng nó để thay quyền server.

11. **Bài 11:** Validator minh họa trả false vì `C-101` trùng, nên Effect phát `coursesLoadFailed` và giữ cache trước đó. Nếu backend cho phép duplicate với “last wins”, phải **chuẩn hóa theo policy có tài liệu rõ**, chọn item cuối trước khi dispatch success, kiểm audit/revision nếu cần; không để adapter im lặng quyết định một semantics mà client chưa công nhận.

12. **Bài 12:** Root Store vẫn chứa dữ liệu A; UI khác hoặc cache persistence có thể lộ cho B khi auth đổi. Trong session transition: ngừng nhận command riêng, hủy/đợi mutations theo policy, dispatch `coursesCleared` và reset page IDs, xóa persisted user cache, xác minh auth B rồi mới load dữ liệu B. Backend phải kiểm quyền từng API, không tin vào ID/flag client.

13. **Bài 13:** Kết quả đúng `A.favorite=false` (rollback) và `B.favorite=true` (đã commit). Rollback toàn state T0 sẽ xóa thành công B. `pendingById` giữ snapshot field cho mỗi ID, `operationId` đảm bảo failure A cũ không rollback một operation khác mới hơn trên A; UI/effect phải chặn duplicate same-ID hoặc serialize.

14. **Bài 14:** Mỗi lần gọi selector factory tạo instance mới, không dùng lại memoization trước; getter được gọi nhiều lần có thể tạo nhiều selector/closures. Với ID cố định đặt `readonly courseSelector=selectCourseById(id)` trong owner; với ID theo URL dùng `route.paramMap.pipe(distinctUntilChanged(),switchMap(id => store.select(selectCourseById(id))))`. Map cache chỉ khi có nhu cầu đo được và phải có giới hạn/eviction/reset theo phiên.

15. **Bài 15:** (1) Reducer unit test xác nhận `setAll` thay collection và không mutate state đầu, không chứng minh HTTP. (2) Selector test xác nhận dữ liệu dẫn xuất từ normalized cache và feature key, không chứng minh Effect. (3) `TestBed` + `provideStore/provideEffects/provideHttpClientTesting` mới có thể bắt GET, assert `cancelled` và `loaded=true` sau `flush([])`; nó vẫn không chứng minh backend thật đã ngừng xử lý request.

## 20. Tổng kết

**Chuẩn hóa entity state không đơn thuần là đổi `Course[]` sang hai biến.** Nó đưa ra một hợp đồng rõ ràng: mỗi thực thể có danh tính ổn định, một nơi giữ bản ghi, các danh sách/quan hệ khác giữ ID hoặc dẫn xuất, và mọi cập nhật cần duy trì đồng bộ `ids/entities`.

Những nguyên tắc cần nhớ:

1. **`ids` định nghĩa thành viên/thứ tự của entity cache; `entities` định nghĩa dữ liệu theo ID.** Mỗi ID duy nhất và trỏ về đúng entity.
2. **Chọn đúng adapter operation theo hợp đồng dữ liệu.** `setAll` cho snapshot đầy đủ, `upsertMany` cho incremental/page, `updateOne` cho partial patch, `setOne` cho canonical replacement, `removeOne` khi xóa.
3. **Cache không đồng nghĩa server toàn tập.** `selectTotal` là số entity đã cache, không phải tổng số backend; thứ tự `ids` không phải query result order nếu server phân trang/sort.
4. **Selector phải thuần và an toàn.** `getSelectors`/`createSelector` dựng danh sách, số lượng, danh sách yêu thích và join; selector không chạy HTTP và không biến cache miss thành 404.
5. **Metadata mang nghĩa bất đồng bộ.** `idle/loading/success/error` và `loaded` phân biệt trước/sau GET; `requestId` giúp chặn response lỗi thời.
6. **NgRx Effects/RxJS sở hữu I/O.** `switchMap` hủy GET cũ, `catchError` xử lý trong inner, `takeUntil` dừng request khi logout. Adapter không tự hủy HTTP.
7. **Signals là cách đọc state trong Angular.** `Store.selectSignal` đưa dữ liệu Store đến template; không cần sao chép thành một nguồn writable thứ hai.
8. **Bất biến, quyền và concurrency phải được kiểm thử.** Reset cache theo phiên, bảo vệ token/ETag khi cần và test `HttpTestingController` cho request hủy.

### Sơ đồ kiến trúc cuối cùng

```text
UI event / Router state / Auth state
              |
              v
          command/action
              |
              v
          NgRx Effects  -----> HttpClient / RxJS
              |                      |
              |  success/failure     |
              +<--------------------+
              |
              v
          NgRx reducer
              |
              v
      @ngrx/entity adapter
          ids + entities
          status/loaded/error
              |
              v
          NgRx selectors
          byId / all / total
          favorite / join / VM
              |
              v
         Store.selectSignal
              |
              v
          Angular template
```

Nếu một ứng dụng vẫn giữ nhiều mảng lặp Course hoặc mỗi trang tự cập nhật bản sao theo ID, hãy bắt đầu từ việc xác định **nguồn entity chính, collection IDs và hợp đồng đồng bộ từ server**. Chỉ sau đó mới chọn adapter, sort policy, selectors và cache invalidation. Làm đúng nền tảng này giúp những phần reactive cao hơn — RxJS cancellation, NgRx Effects, optimistic update và Angular Signals — dễ kiểm soát hơn nhiều.

## Tài liệu tham khảo

- [NgRx — Entity guide](https://ngrx.io/guide/entity): `createEntityAdapter`, `EntityState`, `getInitialState`, các phương thức CRUD và selectors.
- [NgRx — createEntityAdapter API](https://ngrx.io/api/entity/createEntityAdapter): `selectId` và `sortComparer`.
- [NgRx — Store guide](https://ngrx.io/guide/store): reducers, actions và global Store.
- [NgRx — Selectors](https://ngrx.io/guide/store/selectors): `createSelector`, memoization và selector theo ID.
- [NgRx — Effects](https://ngrx.io/guide/effects): điều phối HTTP và trả action success/failure.
- [NgRx — Store testing](https://ngrx.io/guide/store/testing): unit tests, MockStore và feature registration.
- [NgRx — Signals](https://ngrx.io/guide/signals): phân biệt NgRx SignalStore và global Store.
- [Angular — Signals](https://angular.dev/guide/signals): Signal, computed và state dẫn xuất.
- [Angular — HTTP requests](https://angular.dev/guide/http/making-requests): HttpClient cold Observables và unsubscribe.
- [Angular — HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController`, `expectOne`, `flush` và cancellation.
- [Angular — Dependency injection](https://angular.dev/guide/di): phạm vi provider/root/lazy và vòng đời.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap): latest-wins với GET, hủy inner Observable.
- [RxJS — takeUntil](https://rxjs.dev/api/operators/takeUntil): teardown theo notifier như logout.
- [RxJS — catchError](https://rxjs.dev/api/operators/catchError): lỗi bất đồng bộ và phục hồi luồng.
- [TypeScript — Type narrowing](https://www.typescriptlang.org/docs/handbook/2/narrowing.html): xử lý union/optional data trong selector view model.









