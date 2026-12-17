# Giảm chi phí biến đổi bằng chuẩn hóa state và chia selector

Một trang danh sách khóa học Angular hiển thị 2.000 khóa học và 500 giảng viên. Mỗi thẻ khóa cần tìm tên giảng viên, lọc theo từ khóa và sắp xếp theo tiêu đề hoặc thời điểm cập nhật. Một cách triển khai vội vàng có thể đặt toàn bộ thao tác vào một selector lớn: duyệt khóa học, với mỗi khóa lại `find` trong mảng giảng viên, rồi `filter` và `sort`. Mỗi khi người dùng đổi cách sắp xếp, hoặc một giảng viên đổi tên, selector có thể thực hiện lại nhiều phép biến đổi vốn **không phụ thuộc vào thay đổi đó**.

Giải pháp không chỉ là thêm `memoize` ở cuối một hàm lớn. Ta cần **chuẩn hóa state** để tra cứu entity theo ID, **chia selector theo phụ thuộc thực sự**, áp dụng cập nhật bất biến để giữ reference của nhánh không đổi, và kiểm tra xem những projector đắt tiền có thực sự tránh được việc chạy lại hay không.

Bài **“Giảm chi phí biến đổi bằng chuẩn hóa state và chia selector”** thuộc chương **Selector**, module **ANGULAR_REACTIVE_PROGRAMMING**. Module nghiên cứu tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy request cũ và kiểm thử các chuyển đổi trạng thái. Ở đây trọng tâm là **chi phí của derived state**, không phải chỉ cú pháp `createSelector`.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định phép biến đổi bị lặp lại do dữ liệu lồng nhau, tra cứu tuyến tính và selector phụ thuộc quá rộng.
2. Chuẩn hóa dữ liệu thành `ids` và `entities`, lưu quan hệ bằng khóa tham chiếu và tách danh sách ID kết quả theo query.
3. Ước lượng độ phức tạp của join `Array.find` với lookup bằng `entities[id]` hoặc `Map`.
4. Thiết kế chuỗi NgRx selectors nhỏ, mỗi projector chỉ đọc những nguồn mà nó thực sự cần.
5. Hiểu cơ chế **memoization theo input selector results**, quan hệ với reference equality và immutable updates.
6. Giữ riêng lọc, sắp xếp, join giảng viên, thống kê và lựa chọn theo ID để tránh biến đổi không liên quan.
7. Dùng `@ngrx/entity`, `createSelector`, selector factory, `Store.selectSignal` và Angular `computed` đúng phạm vi.
8. Tránh cache sai theo query/tenant, selector factory tạo lại liên tục, mảng bị `sort` mutate và các nguồn writable trùng nhau.
9. Viết unit test kiểm tra correctness, structural sharing, số lần chạy projector và hành vi A → B → A khi HTTP trả về không theo thứ tự.

## 1. Phân biệt ba loại chi phí

Khi nói “selector chạy chậm”, phải hỏi chậm ở đâu.

| Loại chi phí | Ví dụ | Cách xử lý đúng tầng |
| --- | --- | --- |
| **Chi phí dữ liệu** | Mỗi Course dò Instructor bằng `instructors.find(...)` | Chuẩn hóa và tạo index ID |
| **Chi phí tính lại** | Thay `sort` làm chạy lại filter và join dù dữ liệu không đổi | Chia selector theo dependency, memoize |
| **Chi phí render** | `@for` tái tạo hàng nghìn row hoặc track theo index | `track id`, OnPush, pagination/virtual scroll |

Ba tầng liên quan nhau nhưng **không thay thế nhau**. Một selector trả về kết quả cực nhanh vẫn có thể khiến màn hình dựng quá nhiều DOM nodes; ngược lại, `OnPush` không sửa được phép join lặp `O(N × M)` ở projector.

### Phản ví dụ: selector làm hết mọi thứ

~~~typescript
interface Instructor {
  readonly id: string;
  readonly name: string;
}

interface Course {
  readonly id: string;
  readonly title: string;
  readonly instructorId: string;
  readonly updatedAtUtc: string;
  readonly archived: boolean;
}

interface CatalogFilters {
  readonly keyword: string;
  readonly includeArchived: boolean;
  readonly sort: 'recent' | 'title';
}

function buildCardsSlow(
  courses: readonly Course[],
  instructors: readonly Instructor[],
  filters: CatalogFilters
) {
  const keyword = filters.keyword.trim().toLocaleLowerCase('vi');

  return courses
    .filter(course =>
      (filters.includeArchived || !course.archived) &&
      course.title.toLocaleLowerCase('vi').includes(keyword)
    )
    .map(course => ({
      id: course.id,
      title: course.title,
      updatedAtUtc: course.updatedAtUtc,
      instructorName: instructors.find(
        instructor => instructor.id === course.instructorId
      )?.name ?? '(Giảng viên chưa tải)'
    }))
    .sort((a, b) => filters.sort === 'title'
      ? a.title.localeCompare(b.title, 'vi') ||
        a.id.localeCompare(b.id)
      : b.updatedAtUtc.localeCompare(a.updatedAtUtc) ||
        a.id.localeCompare(b.id)
    );
}
~~~

Trong code này:

- `filter` duyệt `N` khóa học;
- mỗi `find` tìm giảng viên trong mảng `M` phần tử, tệ nhất `O(M)`;
- join cho `K` khóa sau lọc tốn xấp xỉ `O(K × M)`;
- sort `K` thẻ tốn `O(K log K)`;
- thay duy nhất `filters.sort` vẫn chạy lại **lọc và join**.

Với `N = 2.000`, `M = 500` và kết quả lọc giữ nhiều khóa, phép `find` có thể tạo hàng trăm nghìn so sánh ID cho một lượt tính. Đây là minh họa về độ lớn công việc, **không phải đo benchmark**: thời gian thật phụ thuộc engine, dữ liệu, số lượng mục còn sau filter và cấu hình thiết bị.

### Chia việc theo nguồn phụ thuộc

~~~mermaid
flowchart LR
    COURSES["Course IDs + entities"]
    FILTERS["Keyword + archived"]
    SORT["Sort mode"]
    INSTRUCTORS["Instructor entities"]
    ROWS["selectCourseRows"]
    VISIBLE["selectVisibleCourses"]
    SORTED["selectSortedCourses"]
    CARDS["selectCourseCards"]
    COURSES --> ROWS
    ROWS --> VISIBLE
    FILTERS --> VISIBLE
    VISIBLE --> SORTED
    SORT --> SORTED
    SORTED --> CARDS
    INSTRUCTORS --> CARDS
~~~

Nếu chỉ `sort` đổi, đường `SORT → SORTED → CARDS` cần chạy; đường `ROWS → VISIBLE` có thể dùng lại kết quả memoized. Nếu chỉ tên Instructor đổi, `CARDS` cần join tên mới, nhưng `VISIBLE` và `SORTED` không phải chạy lại khi input references của chúng được giữ nguyên.

Đó là mục tiêu thực sự của **chia selector**.

## 2. Chuẩn hóa state: entity không phải view model lồng nhau

Một payload REST có thể thuận tiện cho việc hiển thị:

~~~json
[
  {
    "id": "c-101",
    "title": "Angular Signals",
    "instructor": { "id": "i-7", "name": "Minh" }
  },
  {
    "id": "c-202",
    "title": "RxJS trong Angular",
    "instructor": { "id": "i-7", "name": "Minh" }
  }
]
~~~

Nhưng nếu hai thẻ giữ hai bản sao giảng viên `i-7`, thay tên giảng viên có thể khiến chúng khác nhau. State chuẩn hóa nên lưu:

~~~json
{
  "courses": {
    "ids": ["c-101", "c-202"],
    "entities": {
      "c-101": {
        "id": "c-101",
        "title": "Angular Signals",
        "instructorId": "i-7",
        "updatedAtUtc": "2026-01-10T09:00:00Z",
        "archived": false
      },
      "c-202": {
        "id": "c-202",
        "title": "RxJS trong Angular",
        "instructorId": "i-7",
        "updatedAtUtc": "2026-01-12T09:00:00Z",
        "archived": false
      }
    }
  },
  "instructors": {
    "ids": ["i-7"],
    "entities": {
      "i-7": { "id": "i-7", "name": "Minh" }
    }
  },
  "filters": {
    "keyword": "",
    "includeArchived": false,
    "sort": "recent"
  },
  "selectedCourseId": null
}
~~~

~~~mermaid
erDiagram
    INSTRUCTOR ||--o{ COURSE : teaches
    INSTRUCTOR {
      string id PK
      string name
    }
    COURSE {
      string id PK
      string instructorId FK
      string title
      string updatedAtUtc
      boolean archived
    }
~~~

Giờ phép join cho một khóa chỉ cần lookup `instructors.entities[course.instructorId]`, không quét cả mảng `instructors`. Cả hai khóa cùng nhận tên mới khi record `i-7` được cập nhật **một lần**.

### Vì sao cần cả ids và entities?

`entities` cho phép lookup bằng ID; `ids` thể hiện danh sách/thứ tự. Không nên dựa vào thứ tự liệt kê key của object để xác định thứ tự sản phẩm, bài học hay kết quả tìm kiếm.

Tuy nhiên, **`ids` canonical khác `ids` của kết quả tìm kiếm**. Nếu API chỉ trả trang 2 cho từ khóa “rxjs”, các ID đó không có nghĩa phải xóa tất cả khóa học không có trong trang 2. Ta sẽ tách query-result IDs ở mục 14.

## 3. Định nghĩa feature state có kiểu

Ta dùng một catalog feature chung cho ví dụ NgRx, Angular Signals và kiểm thử.

~~~typescript
// catalog.models.ts
export type CourseId = string;
export type InstructorId = string;
export type SortMode = 'recent' | 'title';

export interface Instructor {
  readonly id: InstructorId;
  readonly name: string;
}

export interface Course {
  readonly id: CourseId;
  readonly title: string;
  readonly instructorId: InstructorId;
  readonly archived: boolean;
  readonly updatedAtUtc: string;
}

export interface CatalogFilters {
  readonly keyword: string;
  readonly includeArchived: boolean;
  readonly sort: SortMode;
}

export interface EntityTable<T> {
  readonly ids: readonly string[];
  readonly entities: Readonly<Record<string, T | undefined>>;
}

export interface CatalogState {
  readonly courses: EntityTable<Course>;
  readonly instructors: EntityTable<Instructor>;
  readonly filters: CatalogFilters;
  readonly selectedCourseId: CourseId | null;
}

export interface CourseCard {
  readonly id: CourseId;
  readonly title: string;
  readonly instructorName: string;
  readonly archived: boolean;
}

export const DEFAULT_FILTERS: Readonly<CatalogFilters> = {
  keyword: '',
  includeArchived: false,
  sort: 'recent'
};
~~~

Điểm quan trọng của typing:

- `readonly` giúp nhắc mọi phép cập nhật phải bất biến; nó **không deep-freeze runtime**.
- `entities[id]` có thể là `undefined` dù `id` là string hợp lệ về cú pháp.
- Hai bảng Course và Instructor có scope identity khác nhau; ID giống nhau về ký tự không làm chúng trở thành cùng loại entity.
- `selectedCourseId` chỉ là **khóa tham chiếu**, không lưu cả writable `selectedCourse`.
- `filters` là ý định lọc/sắp xếp đã được áp dụng; form đang gõ chưa commit có thể là một state cục bộ khác.

### Hàm tạo EntityTable có kiểm tra duplicate

~~~typescript
// catalog-normalize.ts
import { EntityTable } from './catalog.models';

export function tableFromRows<T extends { readonly id: string }>(
  rows: readonly T[]
): EntityTable<T> {
  const ids: string[] = [];
  const entities: Record<string, T | undefined> =
    Object.create(null) as Record<string, T | undefined>;

  for (const row of rows) {
    if (!row.id || row.id.trim() === '') {
      throw new Error('Entity thiếu ID hợp lệ');
    }
    if (Object.prototype.hasOwnProperty.call(entities, row.id)) {
      throw new Error('Entity ID trùng: ' + row.id);
    }
    ids.push(row.id);
    entities[row.id] = row;
  }

  return { ids, entities };
}
~~~

Hàm này phù hợp cho một **snapshot đầy đủ trong đúng scope**, không phải parser cho dữ liệu bất kỳ. JSON từ mạng phải được kiểm tra schema/loại ID/giá trị ngày giờ trước đó; khai báo `T` ở TypeScript không tự xác thực dữ liệu runtime.

## 4. Lookup theo ID: giảm phép join từ O(N × M) về O(N + M)

Giả sử cần hiển thị tất cả `N` khóa kèm tên giảng viên:

~~~typescript
// Cách tốn công việc: find trong vòng map.
function cardsWithFind(
  courses: readonly Course[],
  instructors: readonly Instructor[]
): readonly CourseCard[] {
  return courses.map(course => ({
    id: course.id,
    title: course.title,
    archived: course.archived,
    instructorName: instructors.find(
      instructor => instructor.id === course.instructorId
    )?.name ?? '(Chưa tải)'
  }));
}
~~~

Nếu `N` và `M` cùng lớn, thao tác có thể tốn `O(N × M)` ở tình huống xấu. Có hai cách cải thiện.

**Cách A — tạo Map một lần cho một lần join:**

~~~typescript
function cardsWithMap(
  courses: readonly Course[],
  instructors: readonly Instructor[]
): readonly CourseCard[] {
  const instructorById = new Map(
    instructors.map(instructor =>
      [instructor.id, instructor] as const
    )
  );

  return courses.map(course => ({
    id: course.id,
    title: course.title,
    archived: course.archived,
    instructorName: instructorById.get(
      course.instructorId
    )?.name ?? '(Chưa tải)'
  }));
}
~~~

Chi phí trung bình khoảng `O(M)` để lập index cộng `O(N)` để join, tức `O(N + M)`.

**Cách B — state đã chuẩn hóa:**

~~~typescript
function cardsFromTables(
  courses: EntityTable<Course>,
  instructors: EntityTable<Instructor>
): readonly CourseCard[] {
  return courses.ids.flatMap(id => {
    const course = courses.entities[id];
    if (!course) return [];

    return [{
      id: course.id,
      title: course.title,
      archived: course.archived,
      instructorName:
        instructors.entities[course.instructorId]?.name ??
        '(Chưa tải)'
    }];
  });
}
~~~

Với state canonical đã có index, không cần tạo `Map` lại trong từng selector chạy. Chi phí join tỉ lệ với số khóa hiển thị. **Nhưng** chuẩn hóa chưa tự giải quyết việc projector join bị chạy quá thường xuyên; việc chia selector còn giúp *tránh gọi hàm join* khi thay đổi không liên quan.

**Giới hạn:** không khẳng định lookup object luôn `O(1)` tuyệt đối trong mọi engine hoặc dữ liệu. Đây là nhận xét về độ phức tạp kỳ vọng và cách truy cập. Với danh sách nhỏ, một `find` đơn giản có thể đủ; hãy đo performance khi cần tối ưu.

## 5. NgRx createSelector memoize điều gì?

Một selector NgRx thường gồm:

~~~typescript
import { createSelector } from '@ngrx/store';

interface OneCourseRoot {
  readonly course: { readonly title: string } | null;
}

const selectCourse = (root: OneCourseRoot) => root.course;
const selectTitle = createSelector(
  selectCourse, // input selector
  course => course?.title ?? '' // projector
);
~~~

NgRx `createSelector` có cơ chế memoization mặc định: nếu **kết quả các input selectors** được xem là tương đương theo equality mặc định (thường là reference/primitive equality), projector có thể **không cần chạy lại** và trả kết quả đã tính.

### Không phải cache mọi lịch sử đầu vào

Memoization mặc định của một selector **không đồng nghĩa** giữ vô hạn kết quả cho mọi combination `(keyword, sort, userId)` đã từng dùng. Thông thường selector nhớ kết quả của lần tính gần nhất (và việc chia sẻ một selector instance làm nhiều lựa chọn tham số phải được cân nhắc). Khi chuỗi input là A → B → A, projector **có thể phải chạy lại** cho A; không được mặc định nó dùng cache A cũ.

~~~text
input result A → projector chạy, nhớ A
input result A → projector được bỏ qua, trả memoized result
input result B → projector chạy, nhớ B
input result A → projector có thể chạy lại, vì nhớ B gần nhất
~~~

### Memoization kiểm tra result của input selector, không biết ý nghĩa nghiệp vụ

~~~typescript
const selectFilters = createSelector(
  selectCatalogState,
  state => state.filters
);

const selectSortMode = createSelector(
  selectFilters,
  filters => filters.sort
);
~~~

Nếu reducer tạo một `filters` object mới nhưng `sort` vẫn là `'recent'`, `selectFilters` có thể tính lại; tuy nhiên `selectSortMode` vẫn trả primitive `'recent'`. Các selector downstream chỉ dùng `selectSortMode` có thể tiếp tục nhận một input không đổi, dù upstream có tạo object mới.

**Mặt khác**, một selector có input trực tiếp là **cả root state**, dù projector chỉ dùng `state.courses`, sẽ thường bị invalidated mỗi khi root state thay reference. Chia input selectors để downstream đọc **những field hẹp nhất cần thiết** mới là lợi ích lớn.

## 6. Chọn đầu vào hẹp và chia theo bước biến đổi

Để chạy thử chuỗi ở các mục tiếp theo, ta giả định feature được đăng ký tại key `'catalog'` trong NgRx Store.

~~~typescript
// catalog.selectors.ts
import {
  createFeatureSelector, createSelector
} from '@ngrx/store';
import {
  CatalogState, Course, CourseCard, CatalogFilters
} from './catalog.models';

export const selectCatalogState =
  createFeatureSelector<CatalogState>('catalog');

export const selectCourseTable = createSelector(
  selectCatalogState,
  state => state.courses
);

export const selectInstructorTable = createSelector(
  selectCatalogState,
  state => state.instructors
);

export const selectCatalogFilters = createSelector(
  selectCatalogState,
  state => state.filters
);

export const selectSelectedCourseId = createSelector(
  selectCatalogState,
  state => state.selectedCourseId
);

export const selectCourseIds = createSelector(
  selectCourseTable,
  table => table.ids
);

export const selectCourseEntities = createSelector(
  selectCourseTable,
  table => table.entities
);

export const selectInstructorEntities = createSelector(
  selectInstructorTable,
  table => table.entities
);
~~~

Các selector này **chưa biến đổi dữ liệu nặng**; chúng phân chia input thành lát nhỏ. Khi reducer thay `selectedCourseId` nhưng giữ `courses` và `instructors` theo reference, downstream dựa trên các bảng có thể được memoized.

### Tầng 1 — từ IDs đến Course rows

~~~typescript
export const selectCourseRows = createSelector(
  selectCourseIds,
  selectCourseEntities,
  (ids, entities): readonly Course[] =>
    ids
      .map(id => entities[id])
      .filter((course): course is Course => course !== undefined)
);
~~~

Tầng này chỉ cần chạy khi **danh sách ID** hoặc **bảng Course** thay đổi, không cần chạy khi Instructor đổi tên hay sort mode đổi.

**Bất biến:** `ids` và `entities` phải khớp nhau. Bộ lọc `undefined` là biện pháp phòng vệ khi dữ liệu chưa đầy đủ; trong hệ thống mà mọi ID bắt buộc có record, nên có validation/test để phát hiện index lỗi thay vì âm thầm bỏ qua mãi.

### Tầng 2 — chuẩn hóa keyword và tách từng filter

~~~typescript
export const selectNormalizedKeyword = createSelector(
  selectCatalogFilters,
  filters => filters.keyword.trim().toLocaleLowerCase('vi')
);

export const selectIncludeArchived = createSelector(
  selectCatalogFilters,
  filters => filters.includeArchived
);

export const selectSortMode = createSelector(
  selectCatalogFilters,
  filters => filters.sort
);
~~~

Khi đổi `sort`, `selectNormalizedKeyword` và `selectIncludeArchived` có thể được gọi để đọc input mới, nhưng **output primitive của chúng không thay đổi**. Điều quan trọng là projector lọc lớn ở tầng tiếp theo nhận **keyword và includeArchived như các input riêng**, nên không cần chạy lại chỉ vì object `filters` mới có `sort` khác.

### Tầng 3 — lọc Course

~~~typescript
export const selectVisibleCourses = createSelector(
  selectCourseRows,
  selectNormalizedKeyword,
  selectIncludeArchived,
  (courses, keyword, includeArchived): readonly Course[] =>
    courses.filter(course =>
      (includeArchived || !course.archived) &&
      course.title.toLocaleLowerCase('vi').includes(keyword)
    )
);
~~~

`selectVisibleCourses` không đọc `sort` và không đọc bảng Instructor. Vì vậy nếu chỉ đổi kiểu sắp xếp hay tên giảng viên, các input của selector lọc giữ nguyên.

### Tầng 4 — sắp xếp, không mutate đầu vào

~~~typescript
export const selectSortedCourses = createSelector(
  selectVisibleCourses,
  selectSortMode,
  (courses, sort): readonly Course[] => {
    const copy = [...courses];

    if (sort === 'title') {
      copy.sort((a, b) =>
        a.title.localeCompare(b.title, 'vi') ||
        a.id.localeCompare(b.id)
      );
    } else {
      // Dữ liệu timestamp hợp lệ dạng UTC ISO 8601 chuẩn hóa.
      copy.sort((a, b) =>
        b.updatedAtUtc.localeCompare(a.updatedAtUtc) ||
        a.id.localeCompare(b.id)
      );
    }
    return copy;
  }
);
~~~

`sort` của JavaScript **thay đổi mảng tại chỗ**. Trong selector ta phải copy bằng `[...courses]` trước, vì `courses` là kết quả memoized có thể được selector khác chia sẻ; mutate nó sẽ phá tính thuần và gây thay đổi khó theo dõi.

**Điều kiện về thời gian:** so sánh chuỗi ISO chỉ an toàn nếu timestamp được normalize nhất quán về múi giờ/định dạng và đủ chính xác. Nếu API có các offset khác nhau, phải parse/đưa về dạng epoch/UTC ở boundary trước khi sort; không mặc định mọi chuỗi ngày đều sắp xếp từ điển đúng.

### Tầng 5 — join giảng viên vào card view

~~~typescript
export const selectCourseCards = createSelector(
  selectSortedCourses,
  selectInstructorEntities,
  (courses, instructors): readonly CourseCard[] =>
    courses.map(course => ({
      id: course.id,
      title: course.title,
      archived: course.archived,
      instructorName:
        instructors[course.instructorId]?.name ??
        '(Giảng viên chưa tải)'
    }))
);
~~~

Đây là nơi **denormalize cho view**, không phải tạo thêm canonical state writable. Nếu tên Instructor đổi, projector `selectCourseCards` có thể chạy lại để đổi nhãn giảng viên; nhưng `selectVisibleCourses` và `selectSortedCourses` không cần tính lại vì không phụ thuộc bảng Instructor.

### Kiểm tra chiều phụ thuộc

| Chỉ thay đổi... | Selector nặng nào *cần* tính lại? | Không cần tính lại khi references đúng |
| --- | --- | --- |
| `filters.keyword` | Filter → Sort → Cards | Tạo Course rows từ bảng |
| `filters.includeArchived` | Filter → Sort → Cards | Tạo Course rows |
| `filters.sort` | Sort → Cards | Course rows và Filter |
| `instructors.entities['i-7'].name` | Join Cards | Course rows, Filter, Sort |
| `selectedCourseId` | Selector chi tiết/selection | Course rows, Filter, Sort, Cards |
| Một `Course.title` | Course rows → Filter → Sort → Cards | Instructor lookup không thay |
| Thêm ID vào `courses.ids` | Course rows → Filter → Sort → Cards | Bảng Instructor nếu không đổi |

Đây là nhận xét theo **ngữ nghĩa phụ thuộc**. Trong runtime, các input selector nhẹ vẫn có thể được gọi để so sánh đầu vào; “không tính lại” ở đây nói đến **projector nặng** được memoization bỏ qua, không phải tuyệt đối không có function call nào.

## 7. Cập nhật bất biến để selector giữ được kết quả đã tính

Nếu reducer tạo state mới nhưng **không thay đổi reference của nhánh không liên quan**, selector có cơ hội nhận input giống trước và dùng lại kết quả.

### Actions thể hiện thay đổi theo nguồn

~~~typescript
// catalog.actions.ts
import { createActionGroup, props } from '@ngrx/store';
import { SortMode } from './catalog.models';

export const CatalogPageActions = createActionGroup({
  source: 'Catalog Page',
  events: {
    'Keyword Changed': props<{ keyword: string }>(),
    'Sort Changed': props<{ sort: SortMode }>(),
    'Archived Visibility Changed': props<{
      includeArchived: boolean;
    }>(),
    'Course Selected': props<{ courseId: string | null }>()
  }
});

export const CatalogApiActions = createActionGroup({
  source: 'Catalog API',
  events: {
    'Instructor Updated': props<{
      instructorId: string;
      name: string;
    }>(),
    'Course Title Updated': props<{
      courseId: string;
      title: string;
    }>()
  }
});
~~~

Các action `CatalogApiActions` ở đây minh họa **sự kiện đã được adapter API xác nhận** và có trách nhiệm cập nhật entity; UI không được tự đặt tên cập nhật optimistic thành API success. Nếu thực tế đến từ WebSocket, dùng source `'Catalog WebSocket'` hoặc domain event tương ứng.

### Reducer giữ structural sharing

~~~typescript
// catalog.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  CatalogState, Course, Instructor, EntityTable,
  DEFAULT_FILTERS
} from './catalog.models';
import { CatalogPageActions, CatalogApiActions } from './catalog.actions';

const emptyTable = <T>(): EntityTable<T> => ({
  ids: [],
  entities: Object.create(null) as Record<string, T | undefined>
});

export const initialCatalogState: CatalogState = {
  courses: emptyTable<Course>(),
  instructors: emptyTable<Instructor>(),
  filters: { ...DEFAULT_FILTERS },
  selectedCourseId: null
};

export const catalogReducer = createReducer(
  initialCatalogState,
  on(CatalogPageActions.keywordChanged,
    (state, { keyword }): CatalogState =>
      state.filters.keyword === keyword
        ? state
        : {
            ...state,
            filters: { ...state.filters, keyword }
          }
  ),
  on(CatalogPageActions.sortChanged,
    (state, { sort }): CatalogState =>
      state.filters.sort === sort
        ? state
        : {
            ...state,
            filters: { ...state.filters, sort }
          }
  ),
  on(CatalogPageActions.archivedVisibilityChanged,
    (state, { includeArchived }): CatalogState =>
      state.filters.includeArchived === includeArchived
        ? state
        : {
            ...state,
            filters: { ...state.filters, includeArchived }
          }
  ),
  on(CatalogPageActions.courseSelected,
    (state, { courseId }): CatalogState =>
      state.selectedCourseId === courseId
        ? state
        : { ...state, selectedCourseId: courseId }
  ),
  on(CatalogApiActions.instructorUpdated,
    (state, { instructorId, name }): CatalogState => {
      const before = state.instructors.entities[instructorId];
      if (!before || before.name === name) return state;

      return {
        ...state,
        instructors: {
          ...state.instructors,
          entities: {
            ...state.instructors.entities,
            [instructorId]: { ...before, name }
          }
        }
      };
    }
  ),
  on(CatalogApiActions.courseTitleUpdated,
    (state, { courseId, title }): CatalogState => {
      const before = state.courses.entities[courseId];
      if (!before || before.title === title) return state;

      return {
        ...state,
        courses: {
          ...state.courses,
          entities: {
            ...state.courses.entities,
            [courseId]: { ...before, title }
          }
        }
      };
    }
  )
);
~~~

Đây là reducer cho những hành vi cần để giải thích selector. Ứng dụng thực tế còn có action tải dữ liệu, phân trang, lỗi và xóa record; mục 14 sẽ xét ranh giới API. Các action UI vẫn có thể được xử lý đồng bộ ở reducer, nhưng **không đặt HTTP bên trong reducer**.

### Khi đổi sort, những gì nên giữ reference?

~~~typescript
const before = initialCatalogState;
const after = catalogReducer(
  before,
  CatalogPageActions.sortChanged({ sort: 'title' })
);

console.log(after !== before); // true
console.log(after.filters !== before.filters); // true
console.log(after.courses === before.courses); // true
console.log(after.instructors === before.instructors); // true
console.log(after.selectedCourseId === before.selectedCourseId); // true
~~~

Do `courses` và `instructors` giữ reference, việc đổi `sort` không buộc các selector chỉ dựa vào bảng entity phải chạy projector lớn.

### Khi đổi tên Instructor?

~~~typescript
import { sampleCatalog } from './catalog.test-data';
import { catalogReducer } from './catalog.reducer';
import { CatalogApiActions } from './catalog.actions';

const stateWithData = sampleCatalog;
const next = catalogReducer(
  stateWithData,
  CatalogApiActions.instructorUpdated({
    instructorId: 'i-7',
    name: 'Minh Nguyễn'
  })
);

// stateWithData là CatalogState mẫu đã có i-7.
console.log(next.courses === stateWithData.courses); // true
console.log(next.filters === stateWithData.filters); // true
console.log(next.instructors !== stateWithData.instructors); // true
~~~

Đổi tên giảng viên không làm thay `courses`. `selectCourseCards` cần join tên mới, nhưng `selectVisibleCourses`/`selectSortedCourses` không có input nào thay đổi.

**Tránh:** mutate trực tiếp `state.instructors.entities['i-7'].name` rồi trả về `state`. Điều đó làm hỏng snapshot cũ và có thể khiến memoized selector **không nhận biết dữ liệu đã đổi**, vì reference vẫn giữ nguyên.

## 8. So sánh reducer tốt và reducer gây tính lại vô ích

Hai reducer có thể tạo cùng nội dung nhìn thấy nhưng ảnh hưởng selector khác nhau.

**Sai về hiệu năng:**

~~~typescript
// PHẢN VÍ DỤ — mỗi lần đổi sort lại clone các bảng không đổi.
function changeSortWastefully(
  state: CatalogState,
  sort: SortMode
): CatalogState {
  return {
    ...state,
    courses: {
      ids: [...state.courses.ids],
      entities: { ...state.courses.entities }
    },
    instructors: {
      ids: [...state.instructors.ids],
      entities: { ...state.instructors.entities }
    },
    filters: { ...state.filters, sort }
  };
}
~~~

Selector `selectCourseRows` nhìn thấy `ids` và `entities` mới, nên phải tính lại mảng Course dù thực tế chỉ đổi cách sắp xếp. Nếu bảng lớn, đây là chi phí không cần thiết.

**Đúng hướng:**

~~~typescript
function changeSortPreservingReferences(
  state: CatalogState,
  sort: SortMode
): CatalogState {
  if (state.filters.sort === sort) return state;
  return {
    ...state,
    filters: { ...state.filters, sort }
  };
}
~~~

**Không cần deep clone toàn bộ state** để cập nhật bất biến. Chỉ sao chép những container trên đường tới field được thay đổi; những nhánh còn lại nên giữ reference.

Tuy nhiên, nếu lạm dụng structural sharing mà **thực sự mutate** một object bên trong nhánh giữ reference, memoization có thể trả dữ liệu cũ sai. Structural sharing chỉ đúng khi giá trị thuộc nhánh không đổi **thật sự không bị sửa**.

## 9. Selector theo ID: không đi qua cả danh sách đã lọc

Một trang chi tiết khóa học cần tra cứu `selectedCourseId`. Nó **không cần** chạy qua `selectCourseCards` của toàn bộ danh sách.

~~~typescript
// catalog.selectors.ts — nối tiếp chuỗi ở mục 6
export const selectSelectedCourse = createSelector(
  selectCourseEntities,
  selectSelectedCourseId,
  (entities, selectedId): Course | null =>
    selectedId === null ? null : entities[selectedId] ?? null
);

export const selectSelectedCourseCard = createSelector(
  selectSelectedCourse,
  selectInstructorEntities,
  (course, instructors): CourseCard | null =>
    course === null
      ? null
      : {
          id: course.id,
          title: course.title,
          archived: course.archived,
          instructorName:
            instructors[course.instructorId]?.name ??
            '(Giảng viên chưa tải)'
        }
);
~~~

Trong mã trên, một lần đổi keyword hoặc sort **không ảnh hưởng** `selectSelectedCourseCard` nếu bảng entity và ID đang chọn giữ nguyên. View chi tiết có thể hiển thị ổn định trong lúc người dùng điều chỉnh bộ lọc của danh sách.

### Selector factory theo tham số

~~~typescript
import { createSelector } from '@ngrx/store';

export function selectCourseById(courseId: string) {
  return createSelector(
    selectCourseEntities,
    entities => entities[courseId] ?? null
  );
}
~~~

Sử dụng selector factory trong một nơi có **lifecycle ổn định**:

~~~typescript
// Trong page component được tạo cho một ID cố định.
readonly selectedCourse = this.store.selectSignal(
  selectCourseById(this.courseId)
);
~~~

Ở đây `this.courseId` là ID đã có tại thời điểm khởi tạo selector, ví dụ một `@Input`/route resolver ổn định theo vòng đời component. Nếu Router **reuse cùng component** và ID thay đổi, selector đã tạo từ ID cũ **không tự chuyển** sang ID mới: phải chuyển ID thành một input được theo dõi, hoặc thay selector/Observable đúng lifecycle.

**Không nên viết:**

~~~typescript
// PHẢN VÍ DỤ: mỗi lần template gọi lại tạo selector instance mới.
get courseForView() {
  return this.store.selectSignal(
    selectCourseById(this.route.snapshot.params['id'])
  );
}
~~~

Mỗi lần getter chạy, `createSelector` tạo một memoization cache mới; `selectSignal` cũng tạo thêm một view-access wrapper mới. Việc này làm giảm hoặc mất lợi ích của selector ổn định, và không rõ vòng đời khi route đổi. Tạo selector **một lần cho mỗi owner/ID cần thiết**, hoặc dùng ID làm input của một selector đã có sẵn.

### Khi tham số đổi liên tục, tránh tạo selector factory vô hạn

Nếu user tìm hàng nghìn khóa khác nhau và code lưu tất cả selector factories vào một `Map<id, selector>` không giới hạn, memory có thể tăng theo số ID đã truy cập. Chỉ cache theo nhu cầu và scope hợp lý:

- Component row sống theo một ID có thể tạo một selector per instance; khi row bị hủy, tham chiếu cần được giải phóng.
- Page có một selection thay đổi thường nên dùng `selectSelectedCourse` nhận ID từ Store/Signal.
- Một feature service có cache selector theo ID cần chính sách giới hạn/eviction nếu ID không giới hạn.

**Lưu ý về memoization:** cùng một selector factory instance chỉ tối ưu được các lần gọi của **instance đó**. Tạo mới `selectCourseById('c-101')` ở mỗi event sẽ không chia sẻ cache với instance trước.

## 10. NgRx Entity adapter: giảm thao tác index thủ công

Khi collection nhiều và có các hành động thêm/sửa/xóa/upsert theo ID, `@ngrx/entity` cung cấp kiểu `EntityState<T>` và adapter.

~~~typescript
// courses.entity.ts
import {
  createEntityAdapter, EntityState
} from '@ngrx/entity';
import { Course } from './catalog.models';

export const coursesAdapter = createEntityAdapter<Course>({
  selectId: course => course.id,
  sortComparer: false
});

export const initialCoursesState: EntityState<Course> =
  coursesAdapter.getInitialState();
~~~

`sortComparer:false` nghĩa là adapter không tự sắp xếp toàn bộ collection theo comparator nghiệp vụ. Điều đó hữu ích khi **sort của màn hình là view concern**, đã do `selectSortedCourses` xử lý. Nếu một collection có thứ tự canonical do server định nghĩa, phải thể hiện rõ thứ tự đó ở state/adapter, không mặc định nó trùng với thứ tự hiển thị sau filter.

### Tạo selectors từ adapter

~~~typescript
// Nếu feature state có courses: EntityState<Course>:
import { createSelector } from '@ngrx/store';
import {
  coursesAdapter
} from './courses.entity';

const selectCoursesEntityState = createSelector(
  selectCatalogState,
  state => state.courses
);

const {
  selectIds: selectAdapterCourseIds,
  selectEntities: selectAdapterCourseEntities,
  selectAll: selectAdapterAllCourses,
  selectTotal: selectAdapterCourseTotal
} = coursesAdapter.getSelectors(selectCoursesEntityState);
~~~

Đoạn code dùng adapter selectors để minh họa một **biến thể state** có `courses: EntityState<Course>`. Nó **không được ghép nguyên xi** vào `CatalogState.courses: EntityTable<Course>` ở mục 3 nếu TypeScript thấy các type alias khác nhau. Khi dự án chọn NgRx Entity làm canonical collection, hãy định nghĩa feature model nhất quán với `EntityState<Course>` thay vì duy trì hai bảng writable cùng nội dung.

| Selector của adapter | Ý nghĩa |
| --- | --- |
| `selectIds` | Danh sách entity IDs |
| `selectEntities` | Bảng entity theo ID |
| `selectAll` | Array entity từ danh sách IDs/map |
| `selectTotal` | Số entity trong collection |

Adapter giúp loại code cập nhật index lặp lại. Nhưng **không tự quyết định** một response GET là full snapshot hay một page; ví dụ:

- `setAll(courses, state)` thay toàn collection theo phạm vi đã chọn.
- `upsertMany(courses, state)` merge các Course theo ID, không xóa những ID không xuất hiện trong payload.
- `updateOne({id, changes}, state)` thay một entity có ID thích hợp.
- `removeOne(id, state)` xóa entity, nhưng không tự xử lý quan hệ phụ thuộc ở bảng Instructor/Enrollment.

**Không dùng `setAll` cho từng trang dữ liệu nếu state đang chứa nhiều trang** và bạn muốn giữ entity của trang trước.

## 11. Khi nào tách selector thành các tầng và khi nào gộp?

Chia selector không phải cuộc thi xem ai tạo nhiều selector hơn. Mỗi tầng nên có một **ý nghĩa và nguồn phụ thuộc riêng**.

Nên tách:

- Normalize keyword khác với filter danh sách.
- Filter khác với sort.
- Sort Course khác với join Instructor, **khi sort không phụ thuộc tên Instructor**.
- Danh sách Course khác với Course đang chọn.
- Query result IDs khác với entity canonical.
- Metadata request/status khác với nội dung entity.

Có thể gộp khi:

- Phép biến đổi rất rẻ, chỉ dùng đúng một nơi.
- Hai phép tính luôn có **chính xác cùng input dependencies** và cùng vòng đời.
- Việc chia thêm một tầng không giúp tái sử dụng, đo performance cho thấy không có lợi ích.

### Khi sort phụ thuộc Instructor name

Nếu UI có chế độ “sắp xếp theo tên giảng viên”, thứ tự phải **thực sự đổi** khi giảng viên đổi tên. Khi đó selector sort **phải** phụ thuộc bảng Instructor hoặc join instructor trước rồi sort. Không thể đồng thời yêu cầu “đổi Instructor không sort lại” và “sort theo Instructor name vẫn đúng”.

~~~typescript
export const selectByInstructorName = createSelector(
  selectVisibleCourses,
  selectInstructorEntities,
  (courses, instructors): readonly Course[] =>
    [...courses].sort((a, b) => {
      const aName = instructors[a.instructorId]?.name ?? '';
      const bName = instructors[b.instructorId]?.name ?? '';
      return aName.localeCompare(bName, 'vi') ||
        a.id.localeCompare(b.id);
    })
);
~~~

Tối ưu hóa đúng là **không tính lại khi dependency không đổi**; không phải cố né một phép tính mà correctness đang yêu cầu.

## 12. Angular OnPush và selectSignal: chỉ đọc derived state

Khi Store đã là nguồn sự thật, component nên **đọc selectors**, không tạo thêm một writable `signal` rồi copy toàn bộ danh sách vào đó bằng `effect`.

### Selector đếm không cần build card

~~~typescript
// catalog.selectors.ts — nối tiếp mục 6
export const selectCourseCount = createSelector(
  selectCourseIds,
  ids => ids.length
);

export const selectVisibleCourseCount = createSelector(
  selectVisibleCourses,
  courses => courses.length
);
~~~

`selectCourseCount` chỉ đọc độ dài danh sách IDs. Nếu UI cần tổng số **trên server** khi mới tải một phần, nó phải đọc `totalCount` từ metadata API; độ dài IDs client **không phải** tổng toàn hệ thống.

### Component standalone, OnPush

~~~typescript
// catalog-page.component.ts
import {
  ChangeDetectionStrategy, Component,
  DestroyRef, computed, inject, signal
} from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { Store } from '@ngrx/store';
import {
  takeUntilDestroyed
} from '@angular/core/rxjs-interop';
import {
  debounceTime, distinctUntilChanged, map
} from 'rxjs';
import { CatalogPageActions } from './catalog.actions';
import {
  selectCatalogFilters, selectCourseCards,
  selectVisibleCourseCount, selectSelectedCourseCard
} from './catalog.selectors';

@Component({
  selector: 'app-catalog-page',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="catalog-keyword">Tìm khóa học</label>
    <input id="catalog-keyword" [formControl]="keywordControl" />

    <button type="button" (click)="sortByTitle()">
      Sắp xếp theo tên
    </button>
    <button type="button" (click)="sortByRecent()">
      Sắp xếp mới nhất
    </button>
    <button type="button" (click)="toggleArchived()">
      {{ filters().includeArchived ? 'Ẩn' : 'Hiện' }} khóa lưu trữ
    </button>
    <button type="button" (click)="compact.update(value => !value)">
      {{ compact() ? 'Hiện tất cả' : 'Xem nhanh 10 khóa' }}
    </button>

    <p>Khớp bộ lọc: {{ visibleCount() }} khóa</p>
    <ul>
      @for (card of displayedCards(); track card.id) {
        <li>
          <button type="button" (click)="choose(card.id)">
            {{ card.title }}
          </button>
          — {{ card.instructorName }}
        </li>
      } @empty {
        <li>Chưa có khóa học trong bộ lọc.</li>
      }
    </ul>

    @if (selectedCard(); as selected) {
      <p>Đang chọn: {{ selected.title }}</p>
    }
  `
})
export class CatalogPageComponent {
  private readonly store = inject(Store);
  private readonly destroyRef = inject(DestroyRef);

  readonly keywordControl = new FormControl('', {
    nonNullable: true
  });

  readonly filters = this.store.selectSignal(selectCatalogFilters);
  readonly cards = this.store.selectSignal(selectCourseCards);
  readonly visibleCount =
    this.store.selectSignal(selectVisibleCourseCount);
  readonly selectedCard =
    this.store.selectSignal(selectSelectedCourseCard);

  // UI-only preference: không cần đưa vào NgRx toàn cục.
  readonly compact = signal(false);

  // Chỉ tính slice hiển thị từ cards đã được selector tính.
  readonly displayedCards = computed(() =>
    this.compact() ? this.cards().slice(0, 10) : this.cards()
  );

  constructor() {
    this.keywordControl.valueChanges.pipe(
      map(value => value.trim()),
      debounceTime(250),
      distinctUntilChanged(),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(keyword => {
      this.store.dispatch(
        CatalogPageActions.keywordChanged({ keyword })
      );
    });
  }

  sortByTitle(): void {
    this.store.dispatch(
      CatalogPageActions.sortChanged({ sort: 'title' })
    );
  }

  sortByRecent(): void {
    this.store.dispatch(
      CatalogPageActions.sortChanged({ sort: 'recent' })
    );
  }

  toggleArchived(): void {
    this.store.dispatch(
      CatalogPageActions.archivedVisibilityChanged({
        includeArchived: !this.filters().includeArchived
      })
    );
  }

  choose(courseId: string): void {
    this.store.dispatch(
      CatalogPageActions.courseSelected({ courseId })
    );
  }
}
~~~

**Giới hạn có chủ ý của ví dụ:** `keywordControl` là nguồn input UI với giá trị khởi tạo trùng `DEFAULT_FILTERS.keyword`. Nếu URL/Store cũng có thể đổi keyword từ bên ngoài, component cần khôi phục FormControl bằng `setValue(..., { emitEvent:false })` **và** giải quyết debounce đang chờ theo policy rõ ràng; chỉ patch im lặng không tự hủy timer của một user edit cũ. Đây là bài toán đồng bộ nguồn state, tách khỏi tối ưu selector.

### Vì sao compact nên là local Signal?

`compact` chỉ quyết định hiện 10 hay tất cả các thẻ đã lọc, không thay đổi semantic filter của catalog. Khi toggle, Angular `computed` chỉ tạo một mảng hiển thị ngắn từ `cards()`, không khiến reducer NgRx đổi dữ liệu hay các selector `selectVisibleCourses`/`selectSortedCourses` phải chạy lại.

Nếu ứng dụng yêu cầu preference này tồn tại sau điều hướng, có thể nâng state lên feature owner hoặc URL. Nhưng **không phải mọi trạng thái UI đều cần đặt vào global Store**.

### Cấu hình Store

~~~typescript
// app.config.ts — ví dụ app standalone tối thiểu
import { ApplicationConfig } from '@angular/core';
import { provideStore } from '@ngrx/store';
import { catalogReducer } from './catalog.reducer';

export const appConfig: ApplicationConfig = {
  providers: [
    provideStore({ catalog: catalogReducer })
  ]
};
~~~

Ví dụ chỉ cấu hình state/filter/selector; ứng dụng thực tế cần một workflow nạp entity vào `courses`/`instructors` trước khi hiển thị dữ liệu. Nếu app đã đăng ký root Store, tích hợp reducer vào cấu hình hiện có, không tạo một root Store thứ hai.

`@for (...; track card.id)` giúp Angular nhận dạng row theo entity ID khi sort/reorder. **Không dùng `track $index` cho danh sách có đổi thứ tự** nếu child row có local state, vì vị trí index có thể đại diện entity khác sau sort.

## 13. Khi dùng computed thay cho NgRx selector?

NgRx selectors và Angular Signals `computed` đều là công cụ derived state, nhưng owner và phạm vi khác nhau.

| Bối cảnh | Công cụ phù hợp | Nguyên tắc |
| --- | --- | --- |
| State canonical trong NgRx Store, nhiều page đọc lại | `createSelector` | Selector thuần, memoized theo input |
| Component chỉ cần cắt 10 thẻ hiển thị | `computed` | Dựa vào `selectSignal` + local preference |
| Feature nhỏ không dùng NgRx, state bằng Signals | `signal` + `computed` | Một writer canonical, derive view |
| Nguồn dữ liệu bất đồng bộ từ RxJS | `AsyncPipe` hoặc `toSignal` tại owner | Không subscribe trong projector |
| Dữ liệu từ URL thay đổi theo navigation | Router stream/adapter + Store/Signal | Parse URL và phát intent, không fetch trong selector |

### Signals-only facade

~~~typescript
// catalog-signals.store.ts
import {
  Injectable, computed, signal
} from '@angular/core';
import {
  CatalogState, DEFAULT_FILTERS
} from './catalog.models';
import { tableFromRows } from './catalog-normalize';
import {
  Course, Instructor
} from './catalog.models';

@Injectable()
export class CatalogSignalsStore {
  private readonly writable = signal<CatalogState>({
    courses: tableFromRows<Course>([]),
    instructors: tableFromRows<Instructor>([]),
    filters: { ...DEFAULT_FILTERS },
    selectedCourseId: null
  });

  readonly state = this.writable.asReadonly();

  readonly keyword = computed(() =>
    this.writable().filters.keyword.trim().toLocaleLowerCase('vi')
  );

  readonly courseRows = computed(() => {
    const { ids, entities } = this.writable().courses;
    return ids
      .map(id => entities[id])
      .filter((course): course is Course => course !== undefined);
  });

  readonly visibleCourses = computed(() => {
    const keyword = this.keyword();
    const includeArchived = this.writable().filters.includeArchived;
    return this.courseRows().filter(course =>
      (includeArchived || !course.archived) &&
      course.title.toLocaleLowerCase('vi').includes(keyword)
    );
  });

  readonly sortedCourses = computed(() => {
    const sort = this.writable().filters.sort;
    return [...this.visibleCourses()].sort((a, b) =>
      sort === 'title'
        ? a.title.localeCompare(b.title, 'vi')
        : b.updatedAtUtc.localeCompare(a.updatedAtUtc)
    );
  });

  readonly cards = computed(() => {
    const instructors = this.writable().instructors.entities;
    return this.sortedCourses().map(course => ({
      id: course.id,
      title: course.title,
      archived: course.archived,
      instructorName:
        instructors[course.instructorId]?.name ?? '(Chưa tải)'
    }));
  });

  changeSort(sort: 'recent' | 'title'): void {
    this.writable.update(state =>
      state.filters.sort === sort
        ? state
        : {
            ...state,
            filters: { ...state.filters, sort }
          }
    );
  }
}
~~~

Đây là ví dụ **đúng về dữ liệu và tính dẫn xuất**, nhưng có một khác biệt hiệu năng quan trọng: mọi `computed` đọc `this.writable()` đều phụ thuộc **root Signal object**, nên khi đổi sort, ngay cả `courseRows` cũng có thể bị invalidated và tính lại lúc được đọc. Chỉ chia `computed` thành nhiều hàm **chưa đủ** để tạo ranh giới phụ thuộc hẹp như các NgRx input selectors dựa trên reference.

### Chia nguồn Signal theo slices khi dữ liệu lớn

~~~typescript
import { Injectable, computed, signal } from '@angular/core';
import {
  Course, Instructor, CatalogFilters
} from './catalog.models';
import { tableFromRows } from './catalog-normalize';
import { DEFAULT_FILTERS } from './catalog.models';

@Injectable()
export class CatalogSlicesStore {
  private readonly courseTable = signal(tableFromRows<Course>([]));
  private readonly instructorTable =
    signal(tableFromRows<Instructor>([]));
  private readonly filtersWritable =
    signal<CatalogFilters>({ ...DEFAULT_FILTERS });

  readonly courseRows = computed(() => {
    const table = this.courseTable(); // Chỉ depend Course table Signal.
    return table.ids.flatMap(id => {
      const course = table.entities[id];
      return course ? [course] : [];
    });
  });

  readonly keyword = computed(() =>
    this.filtersWritable().keyword.trim().toLocaleLowerCase('vi')
  );

  readonly instructorEntities = computed(() =>
    this.instructorTable().entities
  );

  // Những cập nhật thực tế phải do phương thức của facade sở hữu.
  setCourses(rows: readonly Course[]): void {
    this.courseTable.set(tableFromRows(rows));
  }
}
~~~

Trong thiết kế theo slices, thay `instructorTable` không tự làm `courseRows` invalidated. Tuy nhiên, vì `keyword` đang đọc cả `filtersWritable`, đổi sort vẫn có thể làm **projector keyword rẻ** tính lại; nếu nó trả primitive string không đổi, downstream `visibleCourses` có thể được giữ kết quả khi được đọc. Khi cần độ hạt cao hơn nữa, tách primitive Signals cho keyword/sort/archived, nhưng không chia vô hạn nếu chi phí quản lý lớn hơn lợi ích.

**Lưu ý về tính nhất quán:** chia thành nhiều writable Signals giúp phạm vi dependency nhỏ hơn, nhưng một transaction cập nhật nhiều bảng phải tránh trạng thái quan hệ tạm thời bất nhất. Có thể dùng một atomic state transition ở facade/Store cho các thay đổi liên quan, hoặc xác định rõ chính sách đồng bộ khi dùng nhiều Signals.

## 14. Dữ liệu HTTP phân trang: query IDs khác entity IDs

Một API tìm kiếm có thể trả một trang:

~~~json
{
  "query": "rx",
  "page": 2,
  "total": 120,
  "items": [
    {
      "id": "c-202",
      "title": "RxJS trong Angular",
      "instructorId": "i-7",
      "archived": false,
      "updatedAtUtc": "2026-01-12T09:00:00Z"
    }
  ]
}
~~~

Đây chỉ là một **page result**, không phải “toàn bộ catalog đã thay bằng một khóa”.

### Mô hình query pages

~~~typescript
// catalog-query.models.ts
export interface CatalogQuery {
  readonly tenantId: string;
  readonly keyword: string;
  readonly page: number;
  readonly sort: 'recent' | 'title';
}

export interface QueryPageState {
  readonly ids: readonly string[];
  readonly total: number | null;
  readonly status: 'idle' | 'loading' | 'success' | 'error';
  readonly activeRequestId: string | null;
  readonly errorMessage: string | null;
}

export interface CatalogQueryCache {
  readonly pages: Readonly<
    Record<string, QueryPageState | undefined>
  >;
}

export function catalogQueryKey(query: CatalogQuery): string {
  return JSON.stringify([
    query.tenantId,
    query.keyword.trim().toLocaleLowerCase('vi'),
    query.page,
    query.sort
  ]);
}
~~~

**Hai lớp dữ liệu:**

- `courses.entities` chứa record canonical cho những Course đã biết.
- `pages[queryKey].ids` lưu **thứ tự/membership của query page cụ thể**.

Một `Course` có thể nằm trong nhiều query pages mà không nhân bản record; khi title của Course đổi, các view join từ entity table có thể hiển thị title mới. Nhưng query page membership có thể cần invalidation nếu tên mới khiến khóa không còn khớp điều kiện tìm kiếm ở server.

### Selector cho một query page đã chọn

~~~typescript
// catalog-query.selectors.ts — biến thể feature có query cache
import {
  createFeatureSelector, createSelector
} from '@ngrx/store';
import {
  selectCourseEntities
} from './catalog.selectors';
import { Course } from './catalog.models';
import {
  CatalogQueryCache
} from './catalog-query.models';

// Feature queryCache phải được đăng ký trong ứng dụng.
export const selectQueryCache =
  createFeatureSelector<CatalogQueryCache>('catalogQueryCache');

export function selectPageCourses(queryKey: string) {
  return createSelector(
    selectQueryCache,
    selectCourseEntities,
    (cache, entities): readonly Course[] => {
      const page = cache.pages[queryKey];
      if (!page || page.status !== 'success') return [];

      return page.ids
        .map(id => entities[id])
        .filter((course): course is Course => course !== undefined);
    }
  );
}
~~~

`selectQueryCache` trỏ tới một **feature state bổ sung** đăng ký dưới key `'catalogQueryCache'`. Ví dụ chỉ minh họa selector: ứng dụng thật cần reducer/provider cho query cache đúng key này. Nó không tự được tạo chỉ vì gọi `createFeatureSelector`.

**Quan trọng:** thứ tự của `page.ids` do server/page policy quyết định. Không được áp dụng `selectSortedCourses` local lên một tập **chỉ gồm trang 2** rồi kết luận đã sắp xếp đúng toàn bộ 120 record của server. Nếu sort là server-side, truyền sort vào query và giữ thứ tự page result từ backend.

### Invalidation và freshness

Khi một Course đổi title hoặc archived:

1. Bảng entity canonical được cập nhật một lần.
2. Các view đã biết ID đó có thể cập nhật nội dung ngay.
3. Nếu thay đổi làm membership hoặc thứ tự của query sai, đánh dấu query pages liên quan **stale** hoặc refetch.
4. Đừng tự chèn/xóa ID vào mọi query page nếu không có đủ dữ liệu để quyết định membership và vị trí toàn cục.

`createSelector` memoization **không phải HTTP cache có TTL** và không tự invalidation server-side query. Nó chỉ cache kết quả projector theo input; dữ liệu stale từ mạng cần chính sách freshness riêng.

### Bảo vệ A → B → A của query

Nếu cùng một query key được mở hai lần với request khác nhau:

~~~text
qA attempt 1 → requestId=R1
qB attempt 1 → requestId=R2
qA attempt 2 → requestId=R3
Response R1 tới sau R3 bắt đầu.
~~~

Reducer không nên nhận R1 chỉ vì query key đã quay lại qA. Cần kiểm tra `activeRequestId` trong `pages[qA]` (và tenant/user context nếu phù hợp) trước khi lưu page result. `switchMap` giúp hủy request cũ trong một stream, nhưng không tự bảo vệ các writer độc lập hoặc Promise không abort.

## 15. Unit test dữ liệu chuẩn hóa và selector thuần

Trước khi đo hiệu năng, phải chứng minh kết quả **đúng**. Bộ test dưới đây dùng Jasmine và selector thuần, không cần HTTP hay Angular TestBed.

### Tạo state mẫu

~~~typescript
// catalog.test-data.ts
import {
  CatalogState, Course, Instructor,
  DEFAULT_FILTERS
} from './catalog.models';
import { tableFromRows } from './catalog-normalize';

export const sampleCatalog: CatalogState = {
  courses: tableFromRows<Course>([
    {
      id: 'c-101',
      title: 'Angular Signals',
      instructorId: 'i-7',
      archived: false,
      updatedAtUtc: '2026-01-10T09:00:00Z'
    },
    {
      id: 'c-202',
      title: 'RxJS trong Angular',
      instructorId: 'i-7',
      archived: false,
      updatedAtUtc: '2026-01-12T09:00:00Z'
    },
    {
      id: 'c-303',
      title: 'NgRx State',
      instructorId: 'i-9',
      archived: true,
      updatedAtUtc: '2026-01-11T09:00:00Z'
    }
  ]),
  instructors: tableFromRows<Instructor>([
    { id: 'i-7', name: 'Minh' },
    { id: 'i-9', name: 'An' }
  ]),
  filters: { ...DEFAULT_FILTERS },
  selectedCourseId: null
};

export function rootWithCatalog(catalog: CatalogState) {
  return { catalog };
}
~~~

### Kiểm tra tính đúng đắn của normalize

~~~typescript
// catalog-normalize.spec.ts
import { tableFromRows } from './catalog-normalize';

describe('EntityTable', () => {
  it('lưu từng ID đúng một lần và tra cứu được theo khóa', () => {
    const table = tableFromRows([
      { id: 'i-7', name: 'Minh' },
      { id: 'i-9', name: 'An' }
    ]);

    expect(table.ids).toEqual(['i-7', 'i-9']);
    expect(table.entities['i-7']?.name).toBe('Minh');
    expect(table.entities['i-9']?.name).toBe('An');
    expect(table.entities['missing-id']).toBeUndefined();
  });

  it('từ chối duplicate ID trong cùng snapshot', () => {
    expect(() => tableFromRows([
      { id: 'i-7', name: 'Minh' },
      { id: 'i-7', name: 'Tên khác' }
    ])).toThrowError(/ID trùng/);
  });

  it('ID __proto__ không được biến thành prototype mutation', () => {
    const table = tableFromRows([
      { id: '__proto__', name: 'Tên thử nghiệm' }
    ]);
    expect(table.entities['__proto__']?.name)
      .toBe('Tên thử nghiệm');
  });
});
~~~

`Object.create(null)` trong hàm index giúp tránh xung đột key prototype khi ID bên ngoài có tên đặc biệt. Tuy nhiên, ứng dụng production vẫn nên validate định dạng/độ dài ID theo hợp đồng API. Kiểm tra duplicate là một bước bắt buộc nếu nguồn dữ liệu yêu cầu mỗi entity xuất hiện một lần.

### Kiểm thử chuỗi lọc, sort, join

~~~typescript
// catalog.selectors.spec.ts
import {
  selectCourseCards, selectSelectedCourseCard,
  selectVisibleCourses, selectSortedCourses
} from './catalog.selectors';
import {
  catalogReducer
} from './catalog.reducer';
import {
  CatalogPageActions, CatalogApiActions
} from './catalog.actions';
import {
  sampleCatalog, rootWithCatalog
} from './catalog.test-data';

describe('Catalog derived selectors', () => {
  it('lấy khóa chưa archive và sort mới nhất theo UTC', () => {
    const root = rootWithCatalog(sampleCatalog);

    expect(selectVisibleCourses(root).map(course => course.id))
      .toEqual(['c-101', 'c-202']); // Thứ tự canonical.
    expect(selectSortedCourses(root).map(course => course.id))
      .toEqual(['c-202', 'c-101']); // Thứ tự theo timestamp.
    expect(selectCourseCards(root).map(card => card.instructorName))
      .toEqual(['Minh', 'Minh']);
  });

  it('đổi sort không thay dữ liệu nguồn hoặc mảng đã lọc', () => {
    const root = rootWithCatalog(sampleCatalog);
    const visibleBefore = selectVisibleCourses(root);
    const canonicalIds = [...sampleCatalog.courses.ids];

    const sortedByTitle = catalogReducer(
      sampleCatalog,
      CatalogPageActions.sortChanged({ sort: 'title' })
    );
    const cards = selectCourseCards(rootWithCatalog(sortedByTitle));

    expect(cards.map(card => card.id))
      .toEqual(['c-101', 'c-202']);
    expect(selectVisibleCourses(rootWithCatalog(sortedByTitle)))
      .toBe(visibleBefore);
    expect(sampleCatalog.courses.ids).toEqual(canonicalIds);
    expect(sampleCatalog.filters.sort).toBe('recent');
  });

  it('keyword, includeArchived và selection có ý nghĩa riêng', () => {
    let state = catalogReducer(
      sampleCatalog,
      CatalogPageActions.keywordChanged({ keyword: '  ngrx  ' })
    );
    expect(selectVisibleCourses(rootWithCatalog(state))).toEqual([]);

    state = catalogReducer(
      state,
      CatalogPageActions.archivedVisibilityChanged({
        includeArchived: true
      })
    );
    expect(selectVisibleCourses(rootWithCatalog(state))
      .map(course => course.id)).toEqual(['c-303']);

    state = catalogReducer(
      state,
      CatalogPageActions.courseSelected({ courseId: 'c-202' })
    );
    expect(selectSelectedCourseCard(rootWithCatalog(state))?.id)
      .toBe('c-202');
    // Selection tồn tại độc lập với filter list 'ngrx'.
  });

  it('đổi tên giảng viên một lần cập nhật tất cả cards liên quan', () => {
    const before = sampleCatalog;
    const after = catalogReducer(
      before,
      CatalogApiActions.instructorUpdated({
        instructorId: 'i-7',
        name: 'Minh Nguyễn'
      })
    );

    expect(after.instructors).not.toBe(before.instructors);
    expect(after.courses).toBe(before.courses);
    expect(after.filters).toBe(before.filters);
    expect(before.instructors.entities['i-7']?.name).toBe('Minh');

    expect(selectCourseCards(rootWithCatalog(after))
      .map(card => card.instructorName))
      .toEqual(['Minh Nguyễn', 'Minh Nguyễn']);
  });
});
~~~

Trong test selection, `selectedCourseId` vẫn có thể trỏ tới một khóa học không nằm trong **kết quả lọc hiện tại**; đó là quyết định UX hợp lệ nếu selection không phải lúc nào cũng bị reset theo bộ lọc. Nếu yêu cầu “chỉ được chọn thẻ đang hiển thị”, reducer/selector phải có policy khác.

## 16. Test đếm projector: chứng minh lọc không chạy lại khi sort đổi

Test chỉ so kết quả trả về không cho biết hiệu quả memoization. Để xác minh **tầng nào thật sự chạy**, ta tạo những selector tương đương có projector gắn Jasmine spy.

~~~typescript
// catalog.memo.spec.ts
import { createSelector } from '@ngrx/store';
import {
  selectCourseRows, selectNormalizedKeyword,
  selectIncludeArchived, selectSortMode,
  selectInstructorEntities
} from './catalog.selectors';
import {
  Course, CourseCard
} from './catalog.models';
import {
  CatalogPageActions, CatalogApiActions
} from './catalog.actions';
import { catalogReducer } from './catalog.reducer';
import {
  rootWithCatalog, sampleCatalog
} from './catalog.test-data';

it('sort đổi chỉ chạy sort/join, instructor đổi chỉ chạy join', () => {
  const filterSpy = jasmine.createSpy('filter').and.callFake(
    (
      courses: readonly Course[],
      keyword: string,
      includeArchived: boolean
    ): readonly Course[] => courses.filter(course =>
      (includeArchived || !course.archived) &&
      course.title.toLocaleLowerCase('vi').includes(keyword)
    )
  );

  const sortSpy = jasmine.createSpy('sort').and.callFake(
    (courses: readonly Course[], sort: 'recent' | 'title'):
      readonly Course[] =>
      [...courses].sort((a, b) =>
        sort === 'title'
          ? a.title.localeCompare(b.title, 'vi')
          : b.updatedAtUtc.localeCompare(a.updatedAtUtc)
      )
  );

  const joinSpy = jasmine.createSpy('join').and.callFake(
    (
      courses: readonly Course[],
      instructors: Readonly<Record<
        string, { id: string; name: string } | undefined
      >>
    ): readonly CourseCard[] => courses.map(course => ({
      id: course.id,
      title: course.title,
      archived: course.archived,
      instructorName:
        instructors[course.instructorId]?.name ?? '(Chưa tải)'
    }))
  );

  const visible = createSelector(
    selectCourseRows,
    selectNormalizedKeyword,
    selectIncludeArchived,
    filterSpy
  );
  const sorted = createSelector(
    visible,
    selectSortMode,
    sortSpy
  );
  const cards = createSelector(
    sorted,
    selectInstructorEntities,
    joinSpy
  );

  // 1. Warm cache bằng state ban đầu.
  const initialCards = cards(rootWithCatalog(sampleCatalog));
  const repeatedCards = cards(rootWithCatalog(sampleCatalog));
  expect(repeatedCards).toBe(initialCards);
  expect(filterSpy).toHaveBeenCalledTimes(1);
  expect(sortSpy).toHaveBeenCalledTimes(1);
  expect(joinSpy).toHaveBeenCalledTimes(1);

  // 2. Chỉ thay sort.
  const afterSort = catalogReducer(
    sampleCatalog,
    CatalogPageActions.sortChanged({ sort: 'title' })
  );
  cards(rootWithCatalog(afterSort));
  expect(filterSpy).toHaveBeenCalledTimes(1);
  expect(sortSpy).toHaveBeenCalledTimes(2);
  expect(joinSpy).toHaveBeenCalledTimes(2);

  // 3. Chỉ đổi tên giảng viên.
  const afterInstructor = catalogReducer(
    afterSort,
    CatalogApiActions.instructorUpdated({
      instructorId: 'i-7',
      name: 'Minh Nguyễn'
    })
  );
  cards(rootWithCatalog(afterInstructor));
  expect(filterSpy).toHaveBeenCalledTimes(1);
  expect(sortSpy).toHaveBeenCalledTimes(2);
  expect(joinSpy).toHaveBeenCalledTimes(3);

  // 4. Chọn một Course không ảnh hưởng cả ba tầng.
  const afterSelection = catalogReducer(
    afterInstructor,
    CatalogPageActions.courseSelected({ courseId: 'c-202' })
  );
  cards(rootWithCatalog(afterSelection));
  expect(filterSpy).toHaveBeenCalledTimes(1);
  expect(sortSpy).toHaveBeenCalledTimes(2);
  expect(joinSpy).toHaveBeenCalledTimes(3);

  // 5. Keyword đổi thực sự, cả ba tầng cần tính lại.
  const afterKeyword = catalogReducer(
    afterSelection,
    CatalogPageActions.keywordChanged({ keyword: ' rxjs ' })
  );
  cards(rootWithCatalog(afterKeyword));
  expect(filterSpy).toHaveBeenCalledTimes(2);
  expect(sortSpy).toHaveBeenCalledTimes(3);
  expect(joinSpy).toHaveBeenCalledTimes(4);

  // 6. Thay chữ hoa/thường nhưng normalized keyword giống nhau.
  const afterCase = catalogReducer(
    afterKeyword,
    CatalogPageActions.keywordChanged({ keyword: ' RXJS ' })
  );
  cards(rootWithCatalog(afterCase));
  expect(filterSpy).toHaveBeenCalledTimes(2);
  expect(sortSpy).toHaveBeenCalledTimes(3);
  expect(joinSpy).toHaveBeenCalledTimes(4);
});
~~~

### Cách đọc kết quả

| Bước | Số lần Filter | Số lần Sort | Số lần Join |
| --- | ---: | ---: | ---: |
| Lần đọc đầu, tạo cache | 1 | 1 | 1 |
| Đọc lại cùng state | 1 | 1 | 1 |
| Đổi sort | 1 | 2 | 2 |
| Đổi Instructor | 1 | 2 | 3 |
| Đổi selection | 1 | 2 | 3 |
| Đổi keyword thành rxjs | 2 | 3 | 4 |
| Đổi thành RXJS, normalization không đổi | 2 | 3 | 4 |

**Giới hạn test:** đây là số lần **projector của các selector trong test** được gọi, không phải số lần Angular change detection chạy và không phải độ trễ thực tế trên thiết bị. Nó xác minh dependency graph và memoization, nhưng để kết luận hiệu năng production còn cần profiling với số lượng entity/row và workload thực tế.

**Vì sao test tạo selector mới bên trong một `it`?** Như vậy memoization cache bắt đầu rỗng, không mang lịch sử từ test trước. Nếu dựa vào selector export dùng chung mà nhiều test đã gọi trước đó, số lần projector có thể phụ thuộc thứ tự chạy test.

## 17. Cần đo thêm gì ngoài số lần projector?

Trong ứng dụng thực tế, theo dõi:

- Số khóa và giảng viên trong state.
- Số lần projector lọc, sort, join chạy trên một action điển hình.
- Tổng thời gian tính và phân phối P50/P95 khi profile trong môi trường phù hợp.
- Số row được render, việc reorder và tính ổn định của `@for track id`.
- Số lượng selector factory còn giữ tham chiếu.
- Số lượng query pages được cache, TTL và tần suất invalidation.
- Tỷ lệ stale response bị bỏ khi route/query đổi.

### Benchmark hợp lý

Không dùng một lần `console.time` trong dev build để tuyên bố “nhanh hơn 10 lần”. Cần tách các biến:

1. Dựng dataset có tính đại diện (số entity, phân phối quan hệ, số kết quả sau lọc).
2. Warm cache nếu đang đo hành vi selector sau lần khởi tạo.
3. Đo nhiều lần, phân biệt **cold recomputation** và **memoized reuse**.
4. Tách thời gian tính selector khỏi Angular render và HTTP.
5. Kiểm tra correctness sau tối ưu trước khi so thời gian.

**Tối ưu đúng luôn gắn với một thay đổi cụ thể**: ví dụ “đổi sort không lọc lại” là mục tiêu kiểm chứng được bằng spy, không cần dựa vào cảm giác màn hình mượt hơn.

## 18. Test partial HTTP result: không để một page xóa toàn bộ entity

Với state có query pages, hãy xử lý một action API result theo **hai phần trong cùng reducer transition**: upsert entity và cập nhật membership của đúng query. Trước khi commit, kiểm tra `activeRequestId`.

### Một pure transition minh họa

~~~typescript
// catalog-query.reducer-logic.ts
import {
  CatalogState, Course
} from './catalog.models';
import { tableFromRows } from './catalog-normalize';
import {
  CatalogQueryCache
} from './catalog-query.models';

export interface CatalogWithPagesState extends CatalogState {
  readonly queryCache: CatalogQueryCache;
}

export function applySuccessfulPage(
  state: CatalogWithPagesState,
  key: string,
  requestId: string,
  rows: readonly Course[],
  total: number
): CatalogWithPagesState {
  const currentPage = state.queryCache.pages[key];
  if (!currentPage ||
      currentPage.activeRequestId !== requestId) {
    return state; // Stale response không có quyền ghi.
  }

  const incoming = tableFromRows(rows); // Validate ID trong page.
  // Giữ null prototype cho index, tránh setter __proto__
  // nếu dữ liệu bên ngoài có ID đặc biệt.
  const entities = Object.assign(
    Object.create(null) as Record<string, Course | undefined>,
    state.courses.entities
  );
  const ids = [...state.courses.ids];

  for (const id of incoming.ids) {
    if (!Object.prototype.hasOwnProperty.call(entities, id)) {
      ids.push(id);
    }
    entities[id] = incoming.entities[id];
  }

  return {
    ...state,
    courses: {
      ids,
      entities
    },
    queryCache: {
      ...state.queryCache,
      pages: {
        ...state.queryCache.pages,
        [key]: {
          ids: incoming.ids,
          total,
          status: 'success',
          activeRequestId: null,
          errorMessage: null
        }
      }
    }
  };
}
~~~

Đây là **hàm thuần mô phỏng phần thân reducer**; action thật nên mang `queryKey`, `requestId`, `rows` và `total`, rồi gọi helper khi đúng feature/owner. Ví dụ chọn chính sách “page hiện hành chứa toàn bộ ID của response; entity map giữ những entity cũ thuộc trang khác”. Nếu dữ liệu Course có server `revision`, còn cần kiểm tra phiên bản trước khi overwrite một record đã được cập nhật mới hơn qua nguồn khác.

### Test giữ entity của trang trước và bỏ response cũ

~~~typescript
// catalog-query.reducer-logic.spec.ts
import {
  applySuccessfulPage, CatalogWithPagesState
} from './catalog-query.reducer-logic';
import { catalogQueryKey } from './catalog-query.models';
import { sampleCatalog } from './catalog.test-data';

it('stale request bị bỏ và page success không xóa entity khác', () => {
  const key = catalogQueryKey({
    tenantId: 'tenant-1',
    keyword: 'rxjs',
    page: 2,
    sort: 'recent'
  });
  const before: CatalogWithPagesState = {
    ...sampleCatalog,
    queryCache: {
      pages: {
        [key]: {
          ids: [],
          total: null,
          status: 'loading',
          activeRequestId: 'R3',
          errorMessage: null
        }
      }
    }
  };

  const pageRows = [{
    id: 'c-404',
    title: 'RxJS nâng cao',
    instructorId: 'i-7',
    archived: false,
    updatedAtUtc: '2026-01-15T09:00:00Z'
  }];

  const stale = applySuccessfulPage(
    before, key, 'R1', pageRows, 120
  );
  expect(stale).toBe(before); // R1 đã bị R3 thay thế.

  const after = applySuccessfulPage(
    before, key, 'R3', pageRows, 120
  );
  expect(after.queryCache.pages[key]?.ids).toEqual(['c-404']);
  expect(after.queryCache.pages[key]?.total).toBe(120);
  expect(after.courses.entities['c-404']?.title)
    .toBe('RxJS nâng cao');
  expect(after.courses.entities['c-101']).toBeDefined();
  expect(after.courses.entities['c-202']).toBeDefined();
  expect(before.courses.entities['c-404']).toBeUndefined();
});
~~~

Test này chứng minh hai bất biến:

1. **Stale response không làm thay đổi state reference** khi request ID không đúng.
2. **Một page result không xóa entity của những page/query khác**.

Nó không chứng minh server gửi dữ liệu còn mới: `requestId` chỉ bảo vệ **lượt tải hiện hành**, không tự xác minh revision của từng entity. Khi tenant hoặc user thay đổi, query cache và bảng entity cần phân vùng/reset theo policy để không trộn dữ liệu giữa identity.

### Về hiệu năng của immutable upsert

Trong ví dụ, `{...state.courses.entities}` sao chép map O(N) theo số entity đã lưu. Với vài nghìn entity thường đủ đơn giản; khi cập nhật rất thường xuyên với hàng trăm nghìn entity, cần đo chi phí copy, dùng adapter/immutable data structure hoặc chia scope cache. **Không được mutate map cũ chỉ để né O(N)**: sai structural sharing có thể khiến selector hiển thị stale hoặc không update.

## 19. Những tình huống làm memoization mất tác dụng

### 19.1. Input selector tạo object mới mỗi lần

~~~typescript
// PHẢN VÍ DỤ: nếu input selector không memoize và
// tạo array trực tiếp, projector downstream thường
// nhận một reference mới.
const selectRawIdsBad = (root: { catalog: CatalogState }) =>
  [...root.catalog.courses.ids];

const expensive = createSelector(
  selectRawIdsBad,
  ids => ids.map(id => id.toUpperCase())
);
~~~

Mỗi lần input `selectRawIdsBad` chạy, nó tạo array mới, nên equality theo reference không thể nhận ra nội dung IDs không đổi. Dùng `selectCourseIds` (đọc reference canonical) hoặc một memoized selector phù hợp để tránh array mới không cần thiết.

### 19.2. Reducer luôn tạo object mới cho trường không đổi

~~~typescript
// PHẢN VÍ DỤ:
return {
  ...state,
  filters: { ...state.filters },
  courses: { ...state.courses }
};
~~~

Nếu action không thay gì về mặt dữ liệu, tốt nhất reducer trả về **cùng `state` reference**. Nếu chỉ thay filters, giữ courses reference. Trả về object mới vô điều kiện không nhất thiết làm app sai dữ liệu, nhưng khiến selector nhận thay đổi reference giả, tính toán nhiều hơn và debugging khó hơn.

### 19.3. Mutate array do selector trả về

~~~typescript
// SAI: selector khác có thể đang dùng cùng cached array.
const sorted = selectVisibleCourses(root);
(sorted as Course[]).sort((a, b) =>
  a.title.localeCompare(b.title, 'vi')
);
~~~

Cast `as Course[]` chỉ ép TypeScript tin bạn; nó không biến mutation thành an toàn. Đúng là `[...selectVisibleCourses(root)].sort(...)`, hoặc sort trong `selectSortedCourses` với copy như ở mục 6.

### 19.4. Join trong template hoặc pipe chạy lại không rõ lúc nào

~~~html
<!-- PHẢN VÍ DỤ, không nên rải lookup tốn kém ở mỗi row: -->
@for (course of courses(); track course.id) {
  <li>{{ findInstructorName(course.instructorId) }}</li>
}
~~~

Nếu `findInstructorName` quét mảng Instructor, mỗi lần template đánh giá có thể tạo lại công việc cho từng row. Tập trung join ở `selectCourseCards` và dùng index theo ID sẽ dễ đo, dễ test và có memoization boundary rõ hơn.

### 19.5. Cache selector factory không giới hạn

Mỗi `createSelector` có bộ nhớ memoization của instance đó. Cache một instance cho **mỗi ID từng được truy cập** mà không có giới hạn có thể khiến ứng dụng giữ nhiều selector lâu hơn cần thiết. Dùng một selected ID trong Store khi chỉ có một detail view, hoặc giới hạn cache factory theo vòng đời feature.

### 19.6. Phụ thuộc quá rộng vào root state

~~~typescript
// Phản ví dụ: projector đắt đọc root state dù chỉ cần courses.
const selectAllCardsTooBroad = createSelector(
  selectCatalogState,
  state => buildCardsSlow(
    state.courses.ids.flatMap(id => {
      const course = state.courses.entities[id];
      return course ? [course] : [];
    }),
    state.instructors.ids.flatMap(id => {
      const instructor = state.instructors.entities[id];
      return instructor ? [instructor] : [];
    }),
    state.filters
  )
);
~~~

Mọi thay đổi `selectedCourseId` hoặc một metadata field khác đều có thể khiến root state reference đổi, rồi projector lớn chạy lại dù các dữ liệu tính thẻ không thay. Chia đầu vào bằng selector hẹp như `selectCourseRows`, `selectNormalizedKeyword`, `selectSortMode` và `selectInstructorEntities`.

## 20. Checklist thiết kế selector hiệu quả

Trước khi tối ưu hoặc duyệt code một feature Angular/NgRx:

1. **Đúng nguồn sự thật:** entity có ID canonical hay vẫn nhúng bản sao dữ liệu chung trong nhiều object?
2. **Đúng phạm vi:** ID có unique trong tenant/user hiện hành, và query cache có phân vùng identity không?
3. **Đúng quan hệ:** `course.instructorId` có thể chưa resolve? UI cần placeholder, loading hay error?
4. **Đúng thứ tự:** có mảng IDs hoặc `position` rõ, không lấy thứ tự object map làm hợp đồng?
5. **Input selector đủ hẹp:** projector lọc có phụ thuộc sort/Instructor khi không cần không?
6. **Phân tách biến đổi:** normalize keyword → filter → sort → join → view state đã có ranh giới hợp lý chưa?
7. **Immutable updates:** reducer có giữ reference các nhánh không đổi và tránh mutation các mảng cached không?
8. **Memoization instance:** selector factory có được tái sử dụng trong cùng lifecycle không?
9. **Sự phụ thuộc thật:** sort theo tên giảng viên có đọc Instructor map để cập nhật đúng khi tên đổi không?
10. **Kết quả truy vấn:** HTTP page là partial hay full snapshot, đang `upsert` hay `setAll` đúng ý nghĩa?
11. **Freshness:** thay entity có làm query membership stale? Có invalidation/refetch khi cần không?
12. **Đọc trong Angular:** template dùng `Store.selectSignal`/`AsyncPipe` và `@for track id` đúng chưa?
13. **Chi phí cuối cùng:** đo projector calls, data size, render count và thời gian thực tế; không suy từ mỗi số action.
14. **Test:** đã kiểm tra cùng input không tính lại; sort/instructor/selection đổi có invalidation đúng tầng?
15. **Async safety:** requestId/revision có bảo vệ A → B → A khi nhiều writer trả kết quả không?

## 21. Bài tập thực hành: từ selector lớn đến pipeline chia nhỏ

**Tình huống:** một trang catalog có các dữ kiện:

~~~text
Số khóa học N = 2.000
Số giảng viên M = 500
Mỗi khóa lưu instructorId và mỗi giảng viên có ID riêng.

UI có:
  - keyword
  - includeArchived
  - sort: 'recent' | 'title'
  - selectedCourseId
  - chế độ xem 10 thẻ hoặc toàn bộ danh sách
~~~

Để mô phỏng correctness ở quy mô nhỏ, dùng dữ liệu:

~~~json
{
  "courses": [
    {
      "id": "c1",
      "title": "Angular Signals",
      "instructorId": "i7",
      "archived": false,
      "updatedAtUtc": "2026-01-10T09:00:00Z"
    },
    {
      "id": "c2",
      "title": "RxJS trong Angular",
      "instructorId": "i7",
      "archived": false,
      "updatedAtUtc": "2026-01-12T09:00:00Z"
    },
    {
      "id": "c3",
      "title": "NgRx State",
      "instructorId": "i9",
      "archived": true,
      "updatedAtUtc": "2026-01-11T09:00:00Z"
    }
  ],
  "instructors": [
    { "id": "i7", "name": "Minh" },
    { "id": "i9", "name": "An" }
  ]
}
~~~

### Phần A — Chuẩn hóa

1. Dùng `tableFromRows` tạo `courses.ids`, `courses.entities`, `instructors.ids` và `instructors.entities`.
2. Giải thích vì sao `i7` chỉ được lưu **một lần** dù hai khóa cùng dùng giảng viên.
3. Viết selector tra cứu khóa theo ID, xử lý `undefined` khi ID chưa tải.
4. Xác định kết quả và thứ tự khi mặc định keyword rỗng, `includeArchived=false`, `sort='recent'`.
5. Giải thích vì sao `selectedCourseId='c3'` vẫn có thể hợp lệ dù c3 bị loại khỏi danh sách hiển thị.

### Phần B — Chia selector

Tách lần lượt:

~~~text
selectCourseRows
  ↓
selectVisibleCourses  ← selectNormalizedKeyword
  ↓                    ← selectIncludeArchived
selectSortedCourses   ← selectSortMode
  ↓
selectCourseCards     ← selectInstructorEntities
~~~

Sau đó, viết riêng `selectSelectedCourseCard` **không phụ thuộc list lọc/sort**.

### Phần C — Chứng minh tiết kiệm tính toán

Gắn spy vào projector của filter/sort/join. Gọi selectors với chuỗi thao tác:

1. Đọc danh sách lần đầu và đọc lại cùng state.
2. Đổi sort từ `recent` sang `title`.
3. Đổi tên giảng viên `i7` từ “Minh” sang “Minh Nguyễn”.
4. Chọn khóa `c2`.
5. Đổi keyword từ rỗng thành “rxjs”.
6. Đổi keyword tiếp thành “ RXJS ”; sau normalization phải tương đương.

**Dự kiến số lần chạy mỗi projector:**

| Sau thao tác | Filter | Sort | Join |
| --- | ---: | ---: | ---: |
| Đọc đầu tiên | 1 | 1 | 1 |
| Đọc lại không đổi | 1 | 1 | 1 |
| Sort đổi | 1 | 2 | 2 |
| Giảng viên đổi | 1 | 2 | 3 |
| Selection đổi | 1 | 2 | 3 |
| Keyword đổi | 2 | 3 | 4 |
| Cùng keyword sau normalize | 2 | 3 | 4 |

### Phần D — Query pages và stale requests

API nhận `{ tenantId, keyword, page, sort }`. Response cho trang 2 chỉ có khóa `c2`:

~~~json
{
  "page": 2,
  "total": 120,
  "items": [
    {
      "id": "c2",
      "title": "RxJS trong Angular",
      "instructorId": "i7",
      "archived": false,
      "updatedAtUtc": "2026-01-12T09:00:00Z"
    }
  ]
}
~~~

Hãy:

- Lưu `c2` vào entity table bằng upsert **không xóa c1/c3**.
- Lưu `pages[queryKey].ids=['c2']` và `total=120`.
- Thiết kế action API result kèm `queryKey` và `requestId`.
- Test khi qA request R1 được thay bởi R3, response R1 đến sau không có quyền ghi.
- Mô tả thời điểm phải invalidation query membership nếu một Course vừa đổi title.
- Giải thích vì sao sort local trên **một page** không tạo thứ tự toàn cục cho 120 khóa của server.

### Đáp án tự đối chiếu

Với dữ liệu mẫu ở phần A và filter mặc định:

| Câu hỏi | Kết quả |
| --- | --- |
| `courses.ids` | `['c1','c2','c3']` |
| `instructors.ids` | `['i7','i9']` |
| Visible IDs khi chưa includeArchived | `['c1','c2']` |
| Sorted IDs theo recent | `['c2','c1']` |
| Sorted IDs theo title | `['c1','c2']` |
| `c1` và `c2` join tên giảng viên | Cả hai là “Minh” |
| Đổi tên `i7` | Cả hai card đổi thành “Minh Nguyễn” |
| Thay selection không đổi entity/filter | Filter/Sort/Join không chạy projector lại |
| Một page trả chỉ c2 | Chỉ `pages[key].ids` của page được thay; entity khác giữ |

**Điểm phải tự giải thích được:** tách selector đúng không nhằm làm mọi thao tác bằng 0 chi phí. Đổi sort phải sort lại; đổi Instructor phải join tên mới; đổi keyword phải filter lại. Mục tiêu là **chỉ tính lại những bước có phụ thuộc thực sự**, còn mọi entity và quan hệ được đọc từ một nguồn canonical.

## Tài liệu đối chiếu

- [NgRx — Selectors](https://ngrx.io/guide/store/selectors): `createSelector`, projector và memoization.
- [NgRx — Entity](https://ngrx.io/guide/entity): `EntityState`, adapter và selectors theo ID.
- [NgRx — Store](https://ngrx.io/guide/store): immutable updates, actions/reducers và state tree.
- [Angular — Signals](https://angular.dev/guide/signals): `signal`, `computed` và dependency tracking.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): vòng đời bridge giữa Observable và Signal.
- [Angular — Control flow](https://angular.dev/guide/templates/control-flow): `@for` và `track` theo identity.

## Tổng kết

**Giảm chi phí biến đổi bằng chuẩn hóa state và chia selector** gồm hai quyết định bổ trợ nhau. **Chuẩn hóa** giữ entity một lần theo ID, giúp lookup/quan hệ rõ ràng và tránh `find` lặp tuyến tính; **chia selector** tạo các ranh giới phụ thuộc hẹp để không filter, sort hay join lại khi đầu vào của bước đó thực sự không đổi. Với NgRx, `createSelector` memoize projector dựa trên kết quả input selectors; reducer phải cập nhật bất biến và giữ reference những nhánh không đổi. Với Angular, `Store.selectSignal`/`computed` cấp derived state cho `OnPush`, nhưng không tự thay thế đúng thiết kế dependency hay `@for track id`. Cuối cùng, query pages, dữ liệu đến muộn và version vẫn cần hợp đồng freshness/requestId riêng: **selector memoization là tối ưu tính toán, không phải cache HTTP hoặc cơ chế bảo đảm dữ liệu từ server luôn mới**.
