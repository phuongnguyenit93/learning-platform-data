# Phân trang và hợp nhất kết quả mà không làm mất dữ liệu đã có

## Mục tiêu học tập

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, chúng ta tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ, bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Với chương **Entity state**, một bài toán thường gặp là: **người dùng tải trang tiếp theo nhưng danh sách đang hiển thị đột nhiên mất toàn bộ các trang đã tải trước đó**.

Bài này tập trung trực tiếp vào **“Phân trang và hợp nhất kết quả mà không làm mất dữ liệu đã có”**. Chúng ta sẽ sử dụng **`@ngrx/entity`**, reducer thuần, selectors và NgRx Effects/RxJS để thiết kế state hỗ trợ phân trang một cách có kiểm soát.

Sau bài học, bạn có thể:

1. Phân biệt **entity collection** với **danh sách ID của từng trang**, metadata tải và bộ lọc hiện hành.
2. Giải thích vì sao `adapter.setAll(page.items, state)` có thể làm biến mất các entity đã tải trước, và khi nào nên dùng `adapter.upsertMany`.
3. Hợp nhất các trang thành danh sách hiển thị **không trùng ID**, vẫn giữ **thứ tự do server trả về**.
4. Tách **query key** và **page key** để không trộn dữ liệu các bộ lọc, cách sắp xếp hoặc kích thước trang khác nhau.
5. Xử lý **loading, error, retry, refresh** mà không xóa dữ liệu đã có một cách vô cớ.
6. Dùng **request ID** trong action và reducer để bỏ phản hồi cũ khi hai lượt tải cùng một trang kết thúc đảo thứ tự.
7. Kết hợp `mergeMap`/`switchMap` và HTTP trong Effect theo chính sách đồng thời phù hợp.
8. Hiểu giới hạn của **offset/page-number pagination** và lý do **cursor pagination** thường ổn định hơn khi dữ liệu server thay đổi.
9. Thiết kế invalidation, eviction, logout/tenant isolation, version conflict và kiểm thử các bất biến của phân trang.
10. Nhận biết khi **không cần** xây cache NgRx thủ công: query/resource layer chuyên dụng có thể phù hợp hơn nếu cần TTL, dedup, background refetch và persistence.

> **Nguyên tắc:** **Entity index** trả lời “bản ghi ID này hiện có dữ liệu gì?”, còn **page metadata** trả lời “trang nào, của truy vấn nào, chứa những ID nào và trạng thái tải ra sao?”. Giữ hai vai trò riêng là chìa khóa để tải thêm trang không làm mất dữ liệu đã có.

## 1. Vấn đề: tải trang 2 khiến trang 1 biến mất

Giả sử API danh sách khóa học trả mỗi trang hai bản ghi:

```text
GET /api/courses?q=angular&page=1&pageSize=2
→ [C101, C102]

GET /api/courses?q=angular&page=2&pageSize=2
→ [C103, C104]
```

Người dùng xem trang 1, sau đó bấm **Tải thêm**. UI mong muốn:

```text
Ban đầu:
C101
C102

Sau khi tải thêm:
C101
C102
C103
C104
```

Anti-pattern thường gặp trong reducer:

```ts
// SAI nếu mục tiêu là giữ các trang đã có:
on(CoursesApiActions.pageSucceeded, (state, { courses }) =>
  coursesAdapter.setAll(courses, state)
);
```

`setAll` **thay toàn bộ tập entity** trong adapter bằng danh sách vừa truyền. Nếu chỉ truyền dữ liệu **trang 2**, những entity chỉ xuất hiện ở trang 1 không còn nằm trong `ids/entities`.

Có thể nghĩ tới:

```ts
// Có thể giữ entity cũ, nhưng vẫn chưa đủ một thiết kế phân trang:
on(CoursesApiActions.pageSucceeded, (state, { courses }) =>
  coursesAdapter.upsertMany(courses, state)
);
```

`upsertMany` giữ các entity khác chưa bị thay và thêm/cập nhật ID mới. Tuy vậy, **chỉ upsert chưa đủ**: làm sao biết C101 thuộc trang 1, C103 thuộc trang 2? Nếu đổi bộ lọc, có hiển thị nhầm kết quả truy vấn trước không? Nếu trang 1 được refresh và loại C102, danh sách cũ có còn hiển thị C102 sai không?

Vì vậy chúng ta cần **hai lớp state**:

1. **Entity index:** `ids/entities` do `@ngrx/entity` sở hữu.
2. **Page index:** mỗi `(queryKey, page)` lưu **IDs thuộc đúng trang đó**, trạng thái tải, lỗi và request ID.

### 1.1. Sơ đồ dữ liệu

```mermaid
flowchart LR
  Q["Query: angular / recent / size=2"] --> P1["Trang 1: C101, C102"]
  Q --> P2["Trang 2: C103, C104"]
  P1 --> IDX["Entity index"]
  P2 --> IDX
  IDX --> E1["C101 → Course object"]
  IDX --> E2["C102 → Course object"]
  IDX --> E3["C103 → Course object"]
  IDX --> E4["C104 → Course object"]
  Q --> V["Selector nối page IDs"]
  P1 --> V
  P2 --> V
  V --> UI["Angular list"]
  IDX --> UI
```

Nếu server trả C102 ở cả hai trang do danh sách thay đổi trong lúc phân trang, **selector có thể loại trùng ID ở phần hiển thị**, nhưng vẫn giữ đúng metadata của từng trang để phục vụ refresh.

### 1.2. Phân biệt hai kiểu UI

| Kiểu điều hướng | Dữ liệu thường hiển thị | Vẫn nên giữ cache các trang khác? |
| --- | --- | --- |
| **Chuyển trang** (Previous/Next, page 1/2/3) | Chỉ các ID của **trang đang chọn** | Tùy UX, có thể để Back nhanh |
| **Tải thêm / infinite scroll** | Hợp nhất ID của **các trang đã tải liên tiếp** | Có, nếu muốn giữ những item đã xem |

Đừng nhầm “giữ entity đã tải trong cache” với “hiển thị mọi entity đang có trong Store”. Hai thao tác này khác nhau.

## 2. Ba lớp: domain entities, danh sách trang, request state

Ta chọn một mô hình đủ nhỏ để theo dõi rõ các chuyển đổi.

### 2.1. Entity có danh tính ổn định

```ts
export interface Course {
  readonly id: string;
  readonly title: string;
  readonly priceVnd: number;

  // Giả định backend cấp version tăng khi record thay đổi.
  readonly version: number;
}
```

Trong bài, `id` là khóa duy nhất của **catalog công khai**, không phụ thuộc user/tenant. `version` là một giả định **được backend hỗ trợ** để giải quyết kết quả trả về không đúng thứ tự. Nếu backend không có version, ta phải thiết kế chính sách khác: refetch, ETag, request generation hoặc server snapshot.

### 2.2. Query khác với page

```ts
export type CourseSort = 'recent' | 'title';

export interface CourseQuery {
  readonly term: string;
  readonly sort: CourseSort;
  readonly pageSize: number;
}
```

Ví dụ:

```text
Query A: { term:"angular", sort:"recent", pageSize:2 }
Query B: { term:"rxjs",    sort:"recent", pageSize:2 }
Query C: { term:"angular", sort:"title",  pageSize:2 }
```

Chúng là **ba query khác nhau**. Từng query có thể có trang 1, trang 2… Một trang **không có nghĩa độc lập** với query đã tạo ra nó.

### 2.3. Metadata của trang

```ts
export type PageStatus = 'loading' | 'ready' | 'error';

export interface PageEntry {
  readonly ids: readonly string[];
  readonly status: PageStatus;
  readonly activeRequestId: string | null;
  readonly error: string | null;
  readonly totalItems: number | null;
  readonly hasNext: boolean | null;
}
```

Khi chưa tải một trang, **không có entry** tương ứng; sự vắng mặt biểu diễn `idle`. Khi tải lại một trang đã có, entry chuyển sang `loading` nhưng vẫn giữ `ids` cũ để UI có thể hiện thông tin stale một cách tường minh.

### 2.4. Hợp đồng dữ liệu

| Trường | Được phép thay khi | Không dùng để |
| --- | --- | --- |
| `entities[id]` | Có bản ghi canonical mới hơn của cùng ID | Xác định ID thuộc trang nào |
| `page.ids` | Trang đó tải thành công | Lưu toàn bộ ID của mọi truy vấn |
| `page.status` | Bắt đầu/hoàn tất/lỗi của lượt tải trang | Đại diện mọi HTTP toàn app |
| `page.activeRequestId` | Một request mới được chấp nhận | Đánh dấu freshness của server |
| `activeQuery` | Người dùng áp dụng bộ lọc | Làm mất cache truy vấn cũ một cách tự động |
| `activePage` | Người dùng chuyển trang/tải thêm | Suy ra entity nào còn được phép lưu |
| `totalItems` | Server trả metadata tổng phù hợp | Chỉ ra số entity trong Map hiện có |
| `hasNext` | Server trả trạng thái phân trang | Khẳng định cache đã đủ mọi trang |

## 3. Vì sao không dùng mỗi `EntityState` để thể hiện trang?

`@ngrx/entity` có cấu trúc chính:

```ts
interface EntityState<T> {
  ids: string[] | number[];
  entities: Record<string, T | undefined>;
}
```

Đây là mô tả **đơn giản hóa để minh họa ý tưởng**; kiểu thực tế do thư viện cung cấp. `ids` là tập ID hiện có trong entity adapter, **không phải mảng ID của riêng “page 1”**.

Khi có 4 entity C101–C104, `adapter.getSelectors().selectAll` có thể trả **tất cả bốn**, kể cả khi UI đang ở trang 1 và chỉ muốn hai item. Khi đổi bộ lọc từ `angular` sang `rxjs`, nó cũng có thể trả những entity đã cache của query khác.

Do đó:

- **`selectAll`** phù hợp khi bạn thực sự cần **tất cả entity đã lưu trong adapter**.
- **`selectPageCourses`** nên lấy **`page.ids`** rồi tra `entities[id]`.
- **`selectAccumulatedCourses`** cho infinite scroll lấy các trang liên tiếp của đúng query, loại ID trùng và giữ thứ tự.
- **`ids/entities`** tiếp tục là nơi tra cứu/cập nhật dữ liệu object theo ID.

### 3.1. Entity index là nơi tra cứu, không phải giao diện phân trang

```text
entities = {
  C101: {...},
  C102: {...},
  C103: {...},
  C104: {...}
}

pages = {
  "[queryA,1]": { ids: ["C101","C102"], ... },
  "[queryA,2]": { ids: ["C103","C104"], ... },
  "[queryB,1]": { ids: ["C104"], ... }
}
```

C104 có thể thuộc **nhiều query**. Điều này bình thường: entity được lưu **một bản theo ID**, còn page entry chỉ giữ ID.

Một thao tác `courseUpdated({id:'C104', ...})` sau server mutation có thể cập nhật entity C104, và những trang chứa C104 đều đọc bản mới. Điều kiện là **ID thật sự đại diện cùng một bản ghi canonical** trong mọi query.

## 4. Định nghĩa query key và page key ổn định

Key là hợp đồng quan trọng nhất của cache phân trang. Không chọn key đơn thuần bằng `page=2` vì trang 2 của hai bộ lọc khác nhau không tương đương.

```ts
// courses.query.ts

import { CourseQuery } from './courses.models';

export function normalizeQuery(q: CourseQuery): CourseQuery {
  return {
    term: q.term.trim(),
    sort: q.sort,
    pageSize: q.pageSize
  };
}

export function queryKey(q: CourseQuery): string {
  const normalized = normalizeQuery(q);

  return JSON.stringify([
    normalized.term,
    normalized.sort,
    normalized.pageSize
  ]);
}

export function pageKey(key: string, page: number): string {
  return JSON.stringify([key, page]);
}
```

Ví dụ:

```ts
const q: CourseQuery = {
  term: ' angular ',
  sort: 'recent',
  pageSize: 2
};

queryKey(q);
// '["angular","recent",2]'

pageKey(queryKey(q), 2);
// '["[\\"angular\\",\\"recent\\",2]",2]'
```

`JSON.stringify` trên tuple với thứ tự field cố định giúp tránh khác key chỉ vì thứ tự property trong object đầu vào. Không nên dựa vào `JSON.stringify(q)` của những object được xây từ nhiều nguồn có thứ tự property khác nhau.

### 4.1. Chuẩn hóa phải đúng với hợp đồng server

Trong ví dụ, ta chỉ `trim()` từ khóa. Nếu server phân biệt hoa/thường, tự `toLowerCase()` trong cache key nhưng HTTP vẫn gửi nguyên văn có thể khiến hai query khác dữ liệu dùng chung entry **sai**.

Ngược lại, nếu server chuẩn hóa không phân biệt hoa/thường, cả key và request phải dùng cùng logic chuẩn hóa để tránh cache duplicate vô ích. **Không đoán** server làm gì; viết hợp đồng API rõ ràng.

### 4.2. Key cần đủ tất cả chiều ảnh hưởng response

Nếu API còn có:

- `category`, `status`, `sort`, `cursor`.
- `pageSize`, locale/ngôn ngữ, thời điểm snapshot.
- `tenantId`, `userId` hoặc quyền/visibility scope.

thì key và chiến lược lưu/clear phải phản ánh chúng. **Không** dùng cache công khai theo ID chung cho dữ liệu private của hai người dùng khác nhau.

Trong ví dụ chính, catalog công khai có ID toàn cục và chỉ ba chiều `term/sort/pageSize`; mục bảo mật sẽ trình bày cách mở rộng.

### 4.3. Đừng đưa số trang vào query key nếu đã có page key

`queryKey` xác định **tập kết quả và điều kiện tìm kiếm**. `pageKey` thêm **trang cụ thể**. Nếu nhét page vào cả hai, việc group các trang theo một truy vấn sẽ phức tạp và dễ trộn thứ tự.

## 5. Khởi tạo NgRx Entity adapter và state

```ts
// courses.models.ts — tiếp tục các kiểu ở mục 2.

import {
  createEntityAdapter,
  EntityState
} from '@ngrx/entity';

export interface CoursesState extends EntityState<Course> {
  readonly activeQuery: CourseQuery;
  readonly activePage: number;
  readonly pages: Readonly<Record<string, PageEntry>>;
}

export const coursesAdapter = createEntityAdapter<Course>({
  selectId: course => course.id,

  // Giữ thứ tự entity adapter theo thêm/cập nhật,
  // KHÔNG dùng sorted adapter làm thứ tự phân trang.
  sortComparer: false
});

export const defaultQuery: CourseQuery = {
  term: '',
  sort: 'recent',
  pageSize: 2
};

export const initialCoursesState: CoursesState =
  coursesAdapter.getInitialState({
    activeQuery: defaultQuery,
    activePage: 1,
    pages: {}
  });
```

`sortComparer: false` là một quyết định có chủ ý. Nếu dùng `sortComparer` để tự sắp xếp `EntityState.ids`, thứ tự trong entity index **không nhất thiết khớp thứ tự phân trang server**. Với một danh sách tìm kiếm có sort khác nhau giữa các query, **page.ids** mới là nơi giữ thứ tự trả về cho từng query.

### 5.1. Vì sao thêm `pages` vào entity state?

`EntityState<Course>` không có metadata `page/pageSize/hasNext/loading` theo từng request. Chúng ta mở rộng state bằng thuộc tính nghiệp vụ:

```text
CoursesState
├── ids                        ← adapter-managed entity IDs
├── entities                   ← canonical objects by ID
├── activeQuery                ← query đang xem
├── activePage                 ← số trang cuối muốn hiển thị
└── pages                      ← queryKey + page → PageEntry
    ├── page 1 IDs/status
    ├── page 2 IDs/status
    └── ...
```

**Không** đặt một `loading: boolean` duy nhất cho mọi trang nếu ứng dụng có thể tải đồng thời trang 1 và 2: một trang thành công sẽ tắt loading của trang khác.

### 5.2. Không để dữ liệu nguồn bị mutate

`CoursesState.pages` là một object được cập nhật bất biến. Reducer không làm:

```ts
// SAI:
state.pages[key].ids.push('C103');
state.entities['C101']!.title = 'Tên mới';
```

Thay vào đó, tạo `PageEntry` và dictionary mới, còn entity update giao cho adapter method bất biến.

## 6. Actions phân biệt ý định tải, bắt đầu, thành công và thất bại

```ts
// courses.actions.ts

import {
  createActionGroup,
  emptyProps,
  props
} from '@ngrx/store';

import {
  Course,
  CourseQuery
} from './courses.models';

export const CoursesActions = createActionGroup({
  source: 'Courses',
  events: {
    'Entered': emptyProps(),

    // User/application đã chọn query mới.
    'Query Applied': props<{ query: CourseQuery }>(),

    // UI chuyển trang; không tự gửi HTTP trong reducer.
    'Page Changed': props<{ page: number }>(),

    // Ý định tải (có thể dùng cache hoặc force refresh).
    'Page Needed': props<{
      query: CourseQuery;
      page: number;
      force: boolean;
    }>(),

    // Do Effect phát trước HTTP, kèm request identity.
    'Page Requested': props<{
      queryKey: string;
      page: number;
      requestId: string;
    }>(),

    'Page Succeeded': props<{
      queryKey: string;
      page: number;
      requestId: string;
      courses: readonly Course[];
      totalItems: number | null;
      hasNext: boolean;
    }>(),

    'Page Failed': props<{
      queryKey: string;
      page: number;
      requestId: string;
      message: string;
    }>(),

    // Dùng tại ranh giới identity hoặc reset cache toàn feature.
    'Cache Cleared': emptyProps()
  }
});
```

Phân vai:

| Action | Owner phát | Reducer cần làm gì? |
| --- | --- | --- |
| `queryApplied` | Component/Router | Đổi active query, không xóa cache tùy tiện |
| `pageChanged` | Component | Đổi active page |
| `pageNeeded` | UI/facade | Không bắt buộc sửa state; Effect quyết định tải/cache |
| `pageRequested` | Effect | Đánh dấu **trang cụ thể** đang loading |
| `pageSucceeded` | Effect sau HTTP | Hợp nhất entities, **thay IDs của đúng trang đó** |
| `pageFailed` | Effect sau HTTP | Giữ IDs cũ, đánh dấu lỗi của trang |
| `cacheCleared` | Logout/scope reset | Xóa cache theo chính sách |

Action phải có payload **serializable**. Không đưa `Subscription`, `HttpResponse` nguyên dạng có methods, Observable hoặc DOM element vào Store.

### 6.1. Một request ID cho một lượt tải

`pageKey` xác định **dữ liệu truy vấn**, còn `requestId` xác định **lượt request**. Cùng trang 2 được reload hai lần sẽ có cùng `pageKey` nhưng hai `requestId` khác nhau.

Nếu request cũ trả sau request mới, reducer kiểm tra ID để bỏ kết quả lỗi thời. Hãy nhớ **hủy request RxJS** và **guard reducer** là hai cơ chế bổ sung, không thay thế lẫn nhau.

## 7. Reducer: giữ trang cũ khi bắt đầu tải trang mới

Ta viết reducer trong một file để nhìn rõ chính sách.

### 7.1. Helpers thuần

```ts
// courses.reducer.ts

import { createFeature, createReducer, on } from '@ngrx/store';

import {
  Course,
  CoursesState,
  coursesAdapter,
  initialCoursesState
} from './courses.models';

import { CoursesActions } from './courses.actions';

import {
  normalizeQuery,
  queryKey,
  pageKey
} from './courses.query';

function isValidPage(page: number): boolean {
  return Number.isInteger(page) && page >= 1;
}

function isCurrentPageRequest(
  state: CoursesState,
  key: string,
  page: number,
  requestId: string
): boolean {
  const entry = state.pages[pageKey(key, page)];

  return entry?.status === 'loading' &&
    entry.activeRequestId === requestId;
}
```

`isCurrentPageRequest` không đọc đồng hồ, HTTP, Service hay mutable variable ngoài reducer. Với cùng state/action, phép kiểm tra luôn ra cùng kết quả.

### 7.2. Loại bản ghi cũ theo version mà không xóa entity khác

Giả định backend có `version` tăng đơn điệu **theo từng ID**. Ta dùng helper trước khi `upsertMany`:

```ts
// Tiếp tục trong courses.reducer.ts

function newerCoursesOnly(
  state: CoursesState,
  incoming: readonly Course[]
): readonly Course[] {
  // Trong cùng response, nếu trùng ID thì lấy version lớn nhất.
  const newestPerId = new Map<string, Course>();

  for (const course of incoming) {
    const existing = newestPerId.get(course.id);

    if (!existing || course.version > existing.version) {
      newestPerId.set(course.id, course);
    }
  }

  return [...newestPerId.values()].filter(course => {
    const cached = state.entities[course.id];

    // Bản bằng version không cần ghi lại để tránh churn.
    return cached === undefined ||
      course.version > cached.version;
  });
}

function uniquePageIds(courses: readonly Course[]): readonly string[] {
  return [...new Set(courses.map(course => course.id))];
}
```

`Map`/`Set` được tạo cục bộ trong hàm, không đọc/ghi môi trường bên ngoài, nên helpers vẫn **thuần**. Payload Course chỉ gồm primitive fields; đối với cấu trúc lồng nhau có thể mutate, cần clone/validate tại boundary.

**Lưu ý hợp đồng:** nếu server **không** cung cấp version tăng đáng tin cậy, không thể so `course.version > cached.version` như một chân lý chung. Khi ấy chọn chiến lược reconcile được API hỗ trợ: ETag, timestamp đáng tin, generation, hoặc invalidate và refetch.

### 7.3. Reducer hoàn chỉnh

```ts
// Tiếp tục trong courses.reducer.ts

const reducer = createReducer(
  initialCoursesState,

  on(CoursesActions.queryApplied, (state, { query }): CoursesState => {
    const normalized = normalizeQuery(query);

    if (queryKey(state.activeQuery) === queryKey(normalized)) {
      return state;
    }

    // Cache các query cũ vẫn ở pages/entities.
    return {
      ...state,
      activeQuery: normalized,
      activePage: 1
    };
  }),

  on(CoursesActions.pageChanged, (state, { page }): CoursesState => {
    if (!isValidPage(page) || page === state.activePage) {
      return state;
    }

    return {
      ...state,
      activePage: page
    };
  }),

  on(CoursesActions.pageRequested, (
    state,
    { queryKey: key, page, requestId }
  ): CoursesState => {
    if (!key || !requestId || !isValidPage(page)) {
      return state;
    }

    const slot = pageKey(key, page);
    const previous = state.pages[slot];

    return {
      ...state,
      pages: {
        ...state.pages,
        [slot]: {
          // Refresh giữ IDs cũ cho stale-while-revalidate.
          ids: previous?.ids ?? [],
          status: 'loading',
          activeRequestId: requestId,
          error: null,
          totalItems: previous?.totalItems ?? null,
          hasNext: previous?.hasNext ?? null
        }
      }
    };
  }),

  on(CoursesActions.pageSucceeded, (
    state,
    { queryKey: key, page, requestId, courses, totalItems, hasNext }
  ): CoursesState => {
    if (!isCurrentPageRequest(state, key, page, requestId)) {
      // Không nhận response cũ của cùng (query,page).
      return state;
    }

    const slot = pageKey(key, page);

    // KHÔNG dùng setAll(courses): nó sẽ mất entity trang khác.
    const updated = coursesAdapter.upsertMany(
      newerCoursesOnly(state, courses),
      state
    );

    return {
      ...updated,
      pages: {
        ...updated.pages,
        [slot]: {
          // Thay đúng membership của trang đang refresh.
          ids: uniquePageIds(courses),
          status: 'ready',
          activeRequestId: null,
          error: null,
          totalItems,
          hasNext
        }
      }
    };
  }),

  on(CoursesActions.pageFailed, (
    state,
    { queryKey: key, page, requestId, message }
  ): CoursesState => {
    if (!isCurrentPageRequest(state, key, page, requestId)) {
      return state;
    }

    const slot = pageKey(key, page);
    const previous = state.pages[slot]!;

    return {
      ...state,
      pages: {
        ...state.pages,
        [slot]: {
          ...previous,
          status: 'error',
          activeRequestId: null,
          error: message

          // ids và totalItems vẫn được giữ.
        }
      }
    };
  }),

  on(CoursesActions.cacheCleared, () => initialCoursesState)
);

export const coursesFeature = createFeature({
  name: 'courses',
  reducer
});
```

### 7.4. Hai quyết định tách biệt trong `pageSucceeded`

Có hai phép biến đổi:

1. **`coursesAdapter.upsertMany(...)`** thêm/cập nhật object theo ID nhưng **giữ những entity không xuất hiện trong response mới**.
2. **`pages[slot].ids = uniquePageIds(courses)`** ghi danh sách IDs **chính xác thuộc trang vừa nhận**, thay chứ không nối vô hạn.

Đó là sự khác biệt then chốt giữa **“hợp nhất entity index”** và **“thay membership một trang”**.

Nếu refresh trang 1 trước chứa `[C101,C102]` nhưng response mới chỉ chứa `[C101]`:

- `page1.ids` trở thành `[C101]`, nên UI **không hiện C102 như một item của trang 1**.
- Entity C102 vẫn có thể còn trong index vì trang khác/query khác vẫn tham chiếu hoặc vì cache chưa eviction.
- Nếu không trang nào còn tham chiếu C102, có thể dọn sau bằng eviction/GC **có chính sách**.

### 7.5. Vì sao không tự xóa entity không còn ở trang vừa refresh?

Một Course có thể xuất hiện ở nhiều query hoặc trang khác. Nếu refresh một trang rồi lập tức `removeMany(oldIds)`, ta có thể xóa entity **vẫn được trang khác sử dụng**.

Ví dụ:

```text
query A trang 1: [C101, C102]
query B trang 1: [C102, C103]

Refresh query A trang 1 → [C101]
```

C102 không còn ở A1 nhưng vẫn cần cho B1. Vì vậy chính sách an toàn hơn là **cập nhật page membership trước**, rồi dọn entity không được tham chiếu sau khi đã xét **mọi page còn được giữ**.

## 8. `setAll`, `addMany`, `upsertMany` và `updateMany` khác nhau thế nào?

| Entity adapter method | Ý nghĩa chính | Tình huống phân trang |
| --- | --- | --- |
| `setAll(items, state)` | Thay tập entity bằng đúng những item mới | Chỉ dùng khi **thay toàn bộ collection** và page metadata được reset/tái tạo tương ứng |
| `addMany(items, state)` | Thêm ID chưa có; ID đã có không được cập nhật | Phù hợp nếu dữ liệu cũ bất biến, ít phù hợp khi server có bản mới |
| `upsertMany(items, state)` | Thêm ID mới, cập nhật ID hiện có | Phù hợp tải thêm trang, khi có chính sách kiểm soát version |
| `updateMany(changes, state)` | Cập nhật những entity có ID tồn tại | Phù hợp mutation đã xác nhận, không tự thêm ID mới |
| `removeMany(ids, state)` | Xóa những ID đã biết | Cần kiểm tra còn page/query khác tham chiếu |
| `removeAll(state)` | Xóa mọi entity | Reset cache/identity, không dùng cho tải trang tiếp |
| `getSelectors(...)` | Tạo selector cho collection | Cần kết hợp `page.ids` để render theo đúng query/trang |

### 8.1. Vì sao `upsertMany` vẫn có thể ghi đè bản mới?

`upsertMany` không tự biết record từ HTTP nào mới hơn về mặt nghiệp vụ. Nếu trang 2 từ một request chậm trả bản C102 cũ **sau** trang 1 đã trả C102 version mới, một `upsertMany` không guard có thể ghi đè entity mới bằng dữ liệu cũ.

Helper `newerCoursesOnly` chỉ nhận version lớn hơn để tránh hồi quy khi backend có version đáng tin. Nó cũng giảm tạo reference mới không cần thiết khi nhận lại cùng version.

### 8.2. Upsert không phải deep merge

Với entity có field lồng nhau:

```ts
interface RichCourse {
  readonly id: string;
  readonly price: {
    readonly amount: number;
    readonly currency: string;
  };
}
```

Đừng mặc định `upsertMany` thực hiện **deep merge mọi object lồng nhau**. Hãy định nghĩa DTO canonical đầy đủ hoặc reducer cập nhật rõ cách xử lý. Nếu response chỉ là **partial patch**, dùng `updateMany` hoặc merge đúng hợp đồng schema; không âm thầm thay object nested bằng một phần thiếu dữ liệu.

### 8.3. Entity adapter không giữ query metadata hộ bạn

Dù dùng `upsertMany`, `getSelectors().selectAll` vẫn trả các entity đang có trong adapter theo thứ tự adapter, **không** tự biết:

- Trang nào đã tải.
- Bộ lọc nào đang chọn.
- Trang có lỗi hay đang refresh.
- API trả `hasNext` hay `totalItems` nào.
- Dữ liệu hiện hành đã stale hay chưa.

`pages` là một lớp nghiệp vụ chủ động thêm vào, không phải tính năng tự có của `@ngrx/entity`.

## 9. Selectors cho từng trang và cho danh sách tích lũy

Đến đây, state đã giữ entities và metadata tách biệt. Bây giờ cần **chỉ hiển thị những ID thuộc đúng active query**.

### 9.1. Selector cho entity dictionary

```ts
// courses.selectors.ts

import { createSelector } from '@ngrx/store';
import { Course, coursesAdapter } from './courses.models';
import { coursesFeature } from './courses.reducer';
import { queryKey, pageKey } from './courses.query';

const {
  selectEntities: selectCourseEntities
} = coursesAdapter.getSelectors(
  coursesFeature.selectCoursesState
);
```

Adapter selector lấy dictionary từ đúng feature state, thay vì component phải truy cập trực tiếp `state.courses.entities` hoặc tự tạo một bản copy.

### 9.2. Metadata của active page

```ts
// Tiếp tục trong courses.selectors.ts

export const selectActiveQueryKey = createSelector(
  coursesFeature.selectActiveQuery,
  query => queryKey(query)
);

export const selectActivePageEntry = createSelector(
  selectActiveQueryKey,
  coursesFeature.selectActivePage,
  coursesFeature.selectPages,
  (key, page, pages) =>
    pages[pageKey(key, page)] ?? null
);
```

Khi chuyển từ query A sang B, selector tự tra metadata thuộc B. Nếu query B chưa từng tải, `selectActivePageEntry` trả `null`; không lấy nhầm trạng thái `ready` của A.

### 9.3. Chế độ chỉ hiển thị trang đang chọn

```ts
export const selectCurrentPageCourses = createSelector(
  selectActivePageEntry,
  selectCourseEntities,
  (entry, entities): readonly Course[] =>
    (entry?.ids ?? [])
      .map(id => entities[id])
      .filter((course): course is Course =>
        course !== undefined
      )
);
```

Đây là selector phù hợp cho **phân trang nút 1/2/3**. Các trang khác vẫn được cache trong Store, nhưng không tự xuất hiện trong danh sách của trang hiện hành.

### 9.4. Chế độ tải thêm: nối các trang theo thứ tự và loại ID trùng

```ts
export const selectAccumulatedIds = createSelector(
  selectActiveQueryKey,
  coursesFeature.selectActivePage,
  coursesFeature.selectPages,
  (key, maxPage, pages): readonly string[] => {
    const ids: string[] = [];
    const seen = new Set<string>();

    // Chỉ nối từ trang 1 đến trang hiện hành.
    // Nếu có khoảng trống chưa có dữ liệu, dừng tại đó.
    for (let page = 1; page <= maxPage; page++) {
      const entry = pages[pageKey(key, page)];

      if (!entry) break;

      // Trang chưa có dữ liệu nào và còn pending/lỗi:
      // đừng tự nhảy qua để đưa trang sau lên trước.
      if (
        entry.ids.length === 0 &&
        entry.status !== 'ready'
      ) break;

      for (const id of entry.ids) {
        if (!seen.has(id)) {
          seen.add(id);
          ids.push(id);
        }
      }

      // Server nói đã hết trang.
      if (entry.hasNext === false) break;
    }

    return ids;
  }
);

export const selectAccumulatedCourses = createSelector(
  selectAccumulatedIds,
  selectCourseEntities,
  (ids, entities): readonly Course[] =>
    ids
      .map(id => entities[id])
      .filter((course): course is Course =>
        course !== undefined
      )
);

export const selectAccumulatedCount = createSelector(
  selectAccumulatedIds,
  ids => ids.length
);
```

Các trường hợp:

- Trang 1 `[C101,C102]`, trang 2 `[C103,C104]` → `[C101,C102,C103,C104]`.
- Trang 1 `[C101,C102]`, trang 2 `[C102,C103]` → `[C101,C102,C103]`.
- Chỉ có trang 2 mà trang 1 chưa tải → **chưa hiển thị trang 2** để tránh sai thứ tự tích lũy.
- Trang 2 đang refresh và vẫn có `ids` cũ → có thể **tiếp tục hiển thị dữ liệu stale** của trang đó, kèm chỉ báo loading.
- Query đổi sang B → selector chỉ tra page entries của B, không nối A vào B.

**Lưu ý:** việc loại trùng ID chỉ giải quyết **trùng bản ghi trong kết quả UI**, không đảm bảo server không bỏ sót bản ghi khi offset pages trượt vì dữ liệu bị insert/delete. Mục 14 giải thích giới hạn này.

### 9.5. Một tổng số có nhiều ý nghĩa

Đừng dùng `entities.ids.length` thay cho số khóa học của query:

| Chỉ số | Ý nghĩa |
| --- | --- |
| `selectAccumulatedCount` | Số ID **duy nhất đã tải và đang hiển thị** |
| `page.totalItems` | Số phần tử **server báo thuộc query** tại thời điểm trả response |
| `courseAdapter.selectTotal` | Số entity **đang cache trong adapter** của mọi query |
| `page.ids.length` | Số ID duy nhất của **một trang** |
| `hasNext` | Có trang tiếp theo theo metadata server hay không |

Nếu server trả `totalItems=103` mà mới tải hai trang mỗi trang 20, UI nên nói **“Đã hiển thị 40/103”**, không khẳng định chỉ có 40 khóa học.

## 10. Ví dụ giao diện Angular đọc selector qua Signals

Một component standalone dùng `Store.selectSignal` cho dữ liệu từ NgRx và `signal` local cho input đang gõ.

```ts
import {
  Component,
  OnInit,
  inject,
  signal
} from '@angular/core';
import { Store } from '@ngrx/store';

import { CoursesActions } from './courses.actions';
import { coursesFeature } from './courses.reducer';
import {
  selectAccumulatedCourses,
  selectAccumulatedCount,
  selectActivePageEntry
} from './courses.selectors';
import { CourseQuery } from './courses.models';

@Component({
  selector: 'app-courses-infinite-list',
  standalone: true,
  template: `
    <h2>Danh sách khóa học</h2>

    <label>
      Tìm kiếm
      <input
        #keyword
        [value]="termDraft()"
        (input)="termDraft.set(keyword.value)"
      />
    </label>

    <button type="button" (click)="applySearch()">
      Áp dụng
    </button>

    <p>Đã hiển thị: {{ count() }} khóa học</p>

    @for (course of courses(); track course.id) {
      <article>
        <h3>{{ course.title }}</h3>
        <p>{{ course.priceVnd }} VND</p>
      </article>
    } @empty {
      @if (pageEntry()?.status !== 'loading') {
        <p>Chưa có kết quả được tải.</p>
      }
    }

    @if (pageEntry()?.status === 'loading') {
      <p>Đang tải trang...</p>
    }

    @if (pageEntry()?.status === 'error') {
      <p role="alert">{{ pageEntry()?.error }}</p>
      <button type="button" (click)="retry()">Thử lại</button>
    }

    @if (pageEntry()?.status === 'ready' &&
         pageEntry()?.hasNext === true) {
      <button type="button" (click)="loadMore()">
        Tải thêm
      </button>
    }
  `
})
export class CoursesInfiniteListComponent implements OnInit {
  private readonly store = inject(Store);

  readonly termDraft = signal('');

  readonly activeQuery = this.store.selectSignal(
    coursesFeature.selectActiveQuery
  );

  readonly activePage = this.store.selectSignal(
    coursesFeature.selectActivePage
  );

  readonly courses = this.store.selectSignal(
    selectAccumulatedCourses
  );

  readonly count = this.store.selectSignal(
    selectAccumulatedCount
  );

  readonly pageEntry = this.store.selectSignal(
    selectActivePageEntry
  );

  ngOnInit(): void {
    this.requestPage(this.activeQuery(), this.activePage());
  }

  applySearch(): void {
    const query: CourseQuery = {
      ...this.activeQuery(),
      term: this.termDraft().trim()
    };

    this.store.dispatch(CoursesActions.queryApplied({ query }));
    this.requestPage(query, 1);
  }

  loadMore(): void {
    const current = this.pageEntry();

    if (current?.status !== 'ready' ||
        current.hasNext !== true) return;

    const nextPage = this.activePage() + 1;

    this.store.dispatch(
      CoursesActions.pageChanged({ page: nextPage })
    );

    this.requestPage(this.activeQuery(), nextPage);
  }

  retry(): void {
    this.requestPage(
      this.activeQuery(),
      this.activePage(),
      true
    );
  }

  private requestPage(
    query: CourseQuery,
    page: number,
    force = false
  ): void {
    this.store.dispatch(
      CoursesActions.pageNeeded({ query, page, force })
    );
  }
}
```

### 10.1. Tại sao `termDraft` là local Signal?

Người dùng có thể gõ nhiều ký tự nhưng chưa chọn **Áp dụng**. Dữ liệu này là **bản nháp UI**, không nên làm mọi key truy vấn/cache thay đổi sau mỗi lần gõ nếu nghiệp vụ chỉ tìm khi xác nhận.

`activeQuery` thuộc feature Store, còn `termDraft` thuộc component. Khi áp dụng, một action mang **snapshot query** vào Store.

### 10.2. Không gọi `selectAll` để vẽ danh sách

`selectAccumulatedCourses` chỉ lấy ID của đúng query. Nếu dùng `coursesAdapter.getSelectors().selectAll`, những entity cache của query khác cũng có thể xuất hiện khi người dùng mới đổi bộ lọc.

### 10.3. Giữ item cũ trong lúc refresh

Reducer của bài **giữ `page.ids` cũ khi loading**. Template sẽ tiếp tục hiển thị dữ liệu cached cùng dòng **“Đang tải trang…”**.

Nếu sản phẩm không cho phép hiển thị stale cho dữ liệu nhạy cảm hoặc giá thanh toán, chọn policy khác. “Không làm mất dữ liệu đã có” có nghĩa **không xóa dữ liệu vô cớ**, không có nghĩa **dữ liệu stale luôn được phép coi là kết quả đúng hiện tại**.

### 10.4. Component không tự gửi HTTP

Component chỉ dispatch `pageNeeded`. Effect/repository xử lý HTTP, bộ nhớ cache quyết định có cần tải. Điều này giữ một owner cho request và giúp test logic UI, reducer, Effect độc lập.

## 11. NgRx Effect tải trang và phát action kết quả

HTTP API giả định trả:

```json
{
  "items": [
    { "id": "C101", "title": "Angular Signals", "priceVnd": 250000, "version": 1 },
    { "id": "C102", "title": "RxJS Operators", "priceVnd": 180000, "version": 3 }
  ],
  "totalItems": 4,
  "hasNext": true
}
```

### 11.1. Mô hình response

```ts
// courses.api.ts (hoặc models.ts)

import { Course } from './courses.models';

export interface CoursePageResponse {
  readonly items: readonly Course[];
  readonly totalItems: number | null;
  readonly hasNext: boolean;
}
```

**Validation ở boundary:** kiểu TypeScript trên **không** tự validate JSON của server runtime. Ứng dụng thực cần kiểm tra `items`, ID, version, price, totalItems, hasNext theo schema API; nếu response sai hợp đồng thì phát action failure thay vì để reducer nhận dữ liệu không hợp lệ.

### 11.2. Effect có chính sách cache đơn giản

```ts
// courses.effects.ts

import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Store } from '@ngrx/store';
import {
  Actions,
  createEffect,
  ofType
} from '@ngrx/effects';
import { concatLatestFrom } from '@ngrx/operators';
import {
  catchError,
  concat,
  filter,
  map,
  mergeMap,
  of
} from 'rxjs';

import { CoursesActions } from './courses.actions';
import { coursesFeature } from './courses.reducer';
import { CoursePageResponse } from './courses.api';
import {
  normalizeQuery,
  pageKey,
  queryKey
} from './courses.query';

@Injectable()
export class CoursesEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);
  private readonly store = inject(Store);
  private sequence = 0;

  readonly loadPage$ = createEffect(() =>
    this.actions$.pipe(
      ofType(CoursesActions.pageNeeded),

      concatLatestFrom(() =>
        this.store.select(coursesFeature.selectPages)
      ),

      // Cache hit: trang ready được dùng lại trừ khi force.
      // Loading: tránh khởi động request trùng khi đã có in-flight.
      filter(([action, pages]) => {
        if (
          !Number.isInteger(action.page) ||
          action.page < 1 ||
          !Number.isInteger(action.query.pageSize) ||
          action.query.pageSize < 1 ||
          action.query.pageSize > 100
        ) return false;

        const key = pageKey(queryKey(action.query), action.page);
        const entry = pages[key];

        return action.force ||
          !entry ||
          (entry.status !== 'ready' &&
           entry.status !== 'loading');
      }),

      mergeMap(([action]) => {
        const query = normalizeQuery(action.query);
        const key = queryKey(query);
        const page = action.page;
        const requestId = 'course-page-' + ++this.sequence;

        return concat(
          of(CoursesActions.pageRequested({
            queryKey: key,
            page,
            requestId
          })),

          this.http.get<CoursePageResponse>('/api/courses', {
            params: {
              q: query.term,
              sort: query.sort,
              page,
              pageSize: query.pageSize
            }
          }).pipe(
            map(response =>
              CoursesActions.pageSucceeded({
                queryKey: key,
                page,
                requestId,
                courses: response.items,
                totalItems: response.totalItems,
                hasNext: response.hasNext
              })
            ),

            catchError(() =>
              of(CoursesActions.pageFailed({
                queryKey: key,
                page,
                requestId,
                message: 'Không tải được trang khóa học.'
              }))
            )
          )
        );
      })
    )
  );
}
```

Giới hạn `1..100` cho `pageSize` là **quy tắc ví dụ**, cần điều chỉnh theo hợp đồng backend; ở ranh giới Router/UI thực tế cũng phải parse/validate `sort`, `term` và các tham số khác. Chặn request không hợp lệ tại Effect không thay trách nhiệm kiểm tra input/phân quyền ở server.

### 11.3. Tại sao chọn `mergeMap`?

Ví dụ cho phép người dùng yêu cầu **trang 1 và trang 2 gần như đồng thời**. Hai HTTP có thể cùng chạy. Khi trang 2 trả trước, reducer lưu đúng `pages[pageKey(query,2)]`; khi trang 1 trả, lưu `pages[pageKey(query,1)]`. Selector ở mục 9 chỉ nối từ trang 1, nên **không đưa trang 2 lên đầu sai thứ tự**.

Nếu app chỉ cho chuyển trang và cần **latest query/page only**, một `switchMap` trên luồng thay page có thể phù hợp hơn. Với infinite scroll, `switchMap` trên **mọi sự kiện tải trang** có thể hủy trang 1 khi người dùng vừa yêu cầu trang 2, gây thiếu trang trước.

### 11.4. Cache policy của ví dụ có giới hạn

Effect bỏ qua `pageNeeded` khi page entry đang `ready` hoặc `loading`, trừ khi `force=true`. Đó là cache **không có TTL**: dữ liệu ready được giữ đến khi refresh hoặc reset.

Ngoài ra:

- Kiểm tra cache và gửi `pageRequested` là hai bước riêng; trong những lịch xử lý bất thường hoặc nhiều owner, vẫn có thể có tình huống request trùng. Một repository production có thể cần **in-flight registry theo key**.
- `force=true` trong khi HTTP cũ đang chờ tạo HTTP mới; request cũ vẫn tiêu tốn tài nguyên vì `mergeMap` không tự hủy, dù reducer bỏ kết quả của nó.
- Dùng `mergeMap(..., 4)` hoặc giới hạn concurrency nếu app có nguy cơ tải quá nhiều trang cùng lúc.
- `requestId` được tạo trong một Effect instance; với nhiều instances/process, cần identity strategy toàn scope và tránh đăng ký Effect trùng.
- Không có TTL, LRU, persistence, SSR hydration hoặc cross-tab dedup trong ví dụ này.

Đây là **mô hình học thuật có cấu trúc đúng về merge**, không phải một query cache production đầy đủ.

### 11.5. Tại sao không `subscribe()` trong Effect?

```ts
// SAI:
tap(action => {
  this.http.get('/api/courses').subscribe();
})
```

Subscription lồng làm luồng mất kiểm soát hủy/lỗi/điều phối. Ở phiên bản đúng, HTTP nằm **bên trong flattening operator**, được chuyển thành action success/failure, còn reducer quyết định state.

### 11.6. Vì sao `catchError` nằm trong inner HTTP?

Nếu HTTP của trang 2 lỗi, ta muốn trang 1 vẫn giữ dữ liệu và lần retry trang 2 vẫn chạy. `catchError` ở **inner** biến lỗi thành `pageFailed`, không kết thúc `actions$` hoặc toàn bộ Effect.

### 11.7. Đăng ký reducer và Effect đúng phạm vi

Với Angular standalone, hạ tầng Store và Effects được tạo một lần ở application injector; feature `courses` được đăng ký ở route cha hoặc route environment injector tương ứng:

```ts
// app.config.ts — root
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideRouter } from '@angular/router';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { routes } from './app.routes';

export const appConfig: ApplicationConfig = {
  providers: [
    provideRouter(routes),
    provideHttpClient(),
    provideStore(),
    provideEffects()
  ]
};
```

```ts
// courses.routes.ts — lazy feature
import { Routes } from '@angular/router';
import { provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

import { coursesFeature } from './courses.reducer';
import { CoursesEffects } from './courses.effects';

export const COURSES_ROUTES: Routes = [
  {
    path: '',
    providers: [
      provideState(coursesFeature),
      provideEffects(CoursesEffects)
    ],
    loadComponent: () =>
      import('./courses-infinite-list.component')
        .then(m => m.CoursesInfiniteListComponent)
  }
];
```

Root route có thể lazy-load `COURSES_ROUTES` bằng `loadChildren`. **Không** gọi `provideStore()` lần thứ hai trong feature và không đăng ký `CoursesEffects` ở cả root lẫn feature; một action `pageNeeded` có thể tạo hai HTTP nếu Effect chạy hai instances. Đổi route không mặc định reset entity cache; `cacheCleared` hoặc lifecycle policy phải được xác định rõ.

## 12. Phân tích bốn tình huống quan trọng

### 12.1. Tải trang 1 rồi trang 2

```text
pageRequested(A,1,r1)
pageSucceeded(A,1,r1,[C101,C102])

pageRequested(A,2,r2)
pageSucceeded(A,2,r2,[C103,C104])
```

Kết quả:

```text
Entity index:
C101, C102, C103, C104

pages[A,1].ids:
[C101,C102]

pages[A,2].ids:
[C103,C104]

selectAccumulatedIds:
[C101,C102,C103,C104]
```

### 12.2. Trang 2 có ID lặp với trang 1

```text
page 1 → [C101,C102]
page 2 → [C102,C103]
```

`pages[A,2].ids` giữ `[C102,C103]` để phản ánh server response. Nhưng selector tích lũy dùng `Set`, nên UI chỉ hiển thị:

```text
[C101,C102,C103]
```

Không render C102 hai lần. Đừng gọi `adapter.setAll` và cũng đừng dựa vào việc `upsertMany` tự cho thứ tự các trang.

### 12.3. Trang 2 lỗi, trang 1 không biến mất

```text
page 1 → ready [C101,C102]
page 2 → requested
page 2 → failed HTTP 503
```

Reducer chỉ sửa metadata trang 2:

```text
pages[A,1] = ready [C101,C102]
pages[A,2] = error [] / "Không tải được..."
```

`selectAccumulatedCourses` vẫn hiển thị C101/C102. UI có thể cho **Thử lại**, không bắt người dùng tải trang 1 từ đầu.

Nếu **refresh trang 2 đã từng thành công** rồi lỗi, metadata trang 2 giữ IDs cũ và `status='error'`. UI có thể hiển thị item stale, đồng thời báo lỗi làm mới.

### 12.4. Đổi bộ lọc nhưng không trộn danh sách

```text
Query A (angular) trang 1 → [C101,C102]
Query B (rxjs)    trang 1 → [C201,C202]
```

Entity index có thể giữ C101/C102/C201/C202. Nhưng sau `queryApplied(B)`:

```text
activeQuery = B
selectAccumulatedCourses = [C201,C202]
```

Nếu B chưa có cache, kết quả hiển thị trống/loading cho B, chứ **không tự lấy A làm dữ liệu B**. Khi quay lại A, cache A vẫn có thể được dùng lại theo freshness policy.

## 13. Refresh một trang: thay membership, không xóa trang khác

Giả sử server thay đổi dữ liệu: sau khi đã tải hai trang, trang 1 được refetch:

```text
Trước:
A1 = [C101,C102]
A2 = [C103,C104]

Refresh A1:
A1 = [C101,C105]
```

Reducer đúng:

```text
Entity index:
C101, C102, C103, C104, C105
(giữ C102 trong cache nếu cần, chưa eviction)

Page metadata:
A1 = [C101,C105]
A2 = [C103,C104]

UI tích lũy:
[C101,C105,C103,C104]
```

Nếu bạn nối `page1.ids = [...oldIds, ...newIds]` thì C102 vẫn xuất hiện **như thể đang thuộc trang 1** dù server đã loại nó khỏi trang. Sai.

**Nguyên tắc:** **mỗi page response mới là bản thay thế membership của đúng page**. Còn entity index được hợp nhất để không làm mất bản ghi thuộc trang/query khác.

### 13.1. Vì sao `removeMany(oldPageIds)` ngay sau refresh là nguy hiểm?

`C102` có thể vẫn thuộc query B hoặc được màn hình chi tiết dùng. Xóa nó khỏi entity index ngay có thể khiến màn hình khác mất dữ liệu.

Nếu cần giải phóng bộ nhớ, thực hiện **garbage collection** sau khi xác định không page entry nào còn tham chiếu hoặc khi toàn cache scope được reset. Với entity detail riêng, cần xét thêm những owner khác ngoài list cache.

### 13.2. Mutation server có thể làm kết quả trang bị stale

Khi người dùng cập nhật khóa học C101, server có thể đổi thứ tự sort hoặc membership của query:

- Tên mới có thể chuyển vị trí khi sort theo title.
- Course đổi category có thể không còn nằm trong query hiện tại.
- Xóa course có thể làm mọi trang sau dịch lên một vị trí.

Chỉ `upsertOne` entity không nhất thiết làm **page.ids** còn đúng. Sau mutation ảnh hưởng query/order, nên invalidate/refetch các trang liên quan hoặc reset pagination snapshot theo hợp đồng.

## 14. Offset/page-number pagination và cursor pagination

Bài ví dụ dùng số trang:

```text
GET /api/courses?page=2&pageSize=20
```

Server thường hiểu là `offset = (page - 1) * pageSize`. Cách này dễ làm UI Previous/Next, nhưng nếu dữ liệu thay đổi giữa hai request có thể gây **overlap hoặc skip**.

### 14.1. Ví dụ dữ liệu bị insert trước trang 2

Server có danh sách theo thời gian:

```text
Trước khi tải:
A, B, C, D, E, F

Trang 1 size=3 → A, B, C
```

Một bản ghi mới X được chèn đầu danh sách:

```text
X, A, B, C, D, E, F

Trang 2 offset=3 size=3 → C, D, E
```

Kết quả client sau dedup:

```text
A, B, C, D, E
```

Không còn C lặp trên UI, nhưng tổng dữ liệu **chưa chắc đủ/đúng snapshot**; nếu lúc khác một bản ghi bị xóa, cũng có thể xảy ra **bỏ sót**. Dedup bằng `Set` là cần thiết nhưng **không sửa được tính không ổn định của offset**.

### 14.2. Cursor pagination

API có thể trả:

```json
{
  "items": [
    { "id": "C101", "title": "A", "priceVnd": 100000, "version": 1 },
    { "id": "C102", "title": "B", "priceVnd": 120000, "version": 1 }
  ],
  "nextCursor": "cursor-token-from-server",
  "hasNext": true
}
```

Client gọi trang tiếp bằng `nextCursor` thay vì tự tính offset.

```text
GET /api/courses?sort=recent&limit=2
→ items [C101,C102], nextCursor = k1

GET /api/courses?sort=recent&limit=2&cursor=k1
→ items [C103,C104], nextCursor = k2
```

Cursor do server cấp **không nên bị client tự parse/sửa**. Với cursor opaque, client chỉ lưu và chuyển lại theo hợp đồng API.

### 14.3. Cấu trúc state cho cursor

```ts
interface CursorPageEntry {
  readonly ids: readonly string[];
  readonly requestCursor: string | null;
  readonly nextCursor: string | null;
  readonly hasNext: boolean;
  readonly status: 'loading' | 'ready' | 'error';
  readonly activeRequestId: string | null;
}

interface CursorFeedState {
  // Một feed/query có chuỗi trang theo thứ tự logical.
  readonly pageOrder: readonly string[];
  readonly pagesByCursor: Readonly<Record<string, CursorPageEntry>>;
}
```

Khi dùng cursor:

- `queryKey` vẫn chứa filter/sort/page size.
- Trang đầu có requestCursor null; trang sau lấy từ `nextCursor` của trang trước.
- Nếu trang trước chưa hoàn tất, chưa có cursor hợp lệ để yêu cầu trang sau.
- Cần guard request identity và thay membership đúng entry.
- Khi sort/filter đổi, **không tái sử dụng cursor cũ** cho query mới.
- Nếu mutation làm cursor invalid hoặc server đổi snapshot, phải reset/restart pagination theo API.

### 14.4. Cursor có bảo đảm tuyệt đối không trùng/không thiếu không?

Không. Tính nhất quán phụ thuộc **hợp đồng backend**: keyset sort ổn định, khóa tie-breaker, snapshot token hoặc quy tắc xử lý records bị cập nhật trong lúc phân trang. Cursor thường **giảm** vấn đề của offset, nhưng không tự bảo đảm mọi dataset luôn là một snapshot bất biến.

## 15. Xử lý race: trang và request nào có quyền ghi?

Hãy xét **cùng (query,page)** được refresh hai lần:

```text
T0: pageRequested(A,2,r1) → HTTP r1 chậm
T1: pageRequested(A,2,r2) → HTTP r2 mới
T2: r2 trả version mới → state nhận
T3: r1 trả version cũ → state phải bỏ
```

Reducer `isCurrentPageRequest` buộc response phải có đúng `activeRequestId` của page entry.

### 15.1. Request ID khác query key

| Thành phần | Vai trò |
| --- | --- |
| `queryKey` | Truy vấn/filter/sort/pageSize |
| `page` | Trang thứ mấy của query |
| `pageKey(queryKey,page)` | Slot cache của trang |
| `requestId` | Lượt tải nào đang có quyền ghi slot |
| `course.version` | Bản Course nào mới hơn theo backend |
| `activeQuery/activePage` | UI muốn hiển thị vùng dữ liệu nào |

Cùng query và cùng page có thể được tải nhiều lần. Chỉ so `queryKey` là **không đủ** để phân biệt r1/r2.

### 15.2. Response query khác có được lưu vào cache không?

Với mô hình trong bài, `pageSucceeded(B,1,...)` có thể **được lưu vào slot B1** ngay cả khi UI vừa chuyển sang query A, miễn nó là kết quả của request hiện hành **trong slot B1**. Selector của UI A **không đọc slot B1**.

Đây là một lựa chọn cache có chủ đích. Nếu mục tiêu là **không giữ dữ liệu truy vấn không còn dùng**, có thể hủy HTTP khi đổi query hoặc không nhận success của query inactive. Đừng giả định một chính sách là đúng cho mọi sản phẩm.

### 15.3. Race giữa hai query cùng chứa một entity

Giả sử A và B cùng trả C101:

```text
HTTP A trả C101 version 8
HTTP B chậm hơn, trả C101 version 6
```

Dù cả hai page response đều hợp lệ cho **slot của chúng**, nếu `upsertMany` toàn bộ response B mà không kiểm tra version, C101 có thể bị ghi **lùi** từ 8 về 6.

Helper `newerCoursesOnly` ngăn việc này nếu version là **monotonic** và dùng chung giữa các query. Nếu backend trả bản Course khác nhau theo projection/locale/permissions, đừng gộp tất cả vào một entity canonical theo ID mà không có thêm chiều identity.

### 15.4. `switchMap` không tự giải quyết mọi race

`switchMap` hủy subscription cũ của **cùng một stream flattening** khi outer phát mới. Nhưng nó không:

- Hủy HTTP đã được Effect khác gửi.
- Bảo đảm backend rollback mutation.
- Sửa việc state reducer không kiểm tra identity.
- Chống một WebSocket/update source dispatch dữ liệu cũ.
- Bảo đảm cùng Course version mới hơn khi hai query HTTP khác nhau trả đảo thứ tự.

Kết hợp **concurrency policy ở Effect** với **guard ở reducer** và **version policy ở entity index**.

## 16. TTL, retry, invalidation và giới hạn bộ nhớ

Ví dụ chính giữ trang `ready` cho tới khi `force=true` hoặc `cacheCleared`. Production thường cần thêm metadata:

```ts
interface PageFreshness {
  readonly loadedAtEpochMs: number | null;
  readonly staleAfterEpochMs: number | null;
}
```

**Không gọi `Date.now()` trong reducer** để sinh timestamp. Effect/service có thể tạo timestamp và đưa vào action payload sau response. Reducer nhận action đã có thời gian, nên vẫn thuần và replay được.

### 16.1. Chính sách mẫu

| Sự kiện | Cache hiện tại | Hành động gợi ý |
| --- | --- | --- |
| Mở lại page trong TTL | Ready, còn fresh | Hiển thị cache, có thể không fetch |
| Page stale | Ready nhưng quá hạn | Giữ data cũ có nhãn stale, refetch |
| GET page lỗi sau refresh | Có IDs cũ | Giữ IDs, thông báo lỗi và cho retry |
| GET page lỗi khi chưa có gì | IDs rỗng | Hiện lỗi và retry, không xóa trang khác |
| Mutation Course ảnh hưởng sort/filter | Một số page có thể sai | Invalidate những query/page liên quan |
| User logout/đổi tenant | Dữ liệu private cũ | Clear/đóng scope cache và hủy request |
| Cache vượt giới hạn | Nhiều page không còn consumer | Evict page + GC entity không còn tham chiếu |
| Hard refresh toàn bộ query | Query có nhiều page cũ | Reset page chain có chủ đích, rồi refetch |

**TTL không đồng nghĩa tự xóa entry sau đúng một mốc**. Có thiết kế chỉ kiểm tra `stale` khi user truy cập lại và có thiết kế chạy background refetch.

### 16.2. Hợp nhất không đồng nghĩa giữ mãi tất cả entity

Nếu người dùng lướt 10.000 khóa học qua nhiều query, `pages` và `entities` tăng dần. Một cache production cần chính sách **LRU/eviction/garbage collection**.

Phác thảo:

1. Chọn một số query/page entries để evict theo thời gian hoặc dung lượng.
2. Xóa những page entries đó.
3. Tập hợp toàn bộ IDs **còn được tham chiếu** bởi những trang được giữ.
4. Chỉ xóa entity không còn được tham chiếu nếu không có owner khác đang cần (ví dụ detail cache).
5. Đảm bảo subscription/view đang dùng bị báo stale/idle đúng hợp đồng.

Nếu không tách entity owner và page owner, đừng tự `removeAll` chỉ để “dọn trang cũ”; thao tác ấy có thể làm trang hiện hành mất dữ liệu.

### 16.3. Dữ liệu riêng tư cần thêm security scope

Mô hình ví dụ **giả định catalog công khai với ID toàn cục**. Với dữ liệu riêng của từng user/tenant, có hai cách tổng quát:

- **Tách cache state theo identity scope** hoặc clear toàn bộ private cache khi scope đổi.
- **Định danh entity theo key có scope**, ví dụ `tenantId + courseId`, và mọi query/page key cũng chứa tenant, nếu nghiệp vụ cho phép.

Không chỉ thêm `tenantId` vào `pageKey` trong khi `entities['C101']` vẫn là một record dùng chung giữa hai tenant có ID trùng. Đây là nguy cơ **rò dữ liệu giữa người dùng**, không chỉ lỗi UI.

Ở ranh giới logout, request của user cũ cũng phải được hủy hoặc bị bỏ kết quả bằng **scope generation/request identity**. Nếu hai Effect instances qua hai session dùng lại cùng request ID, chỉ kiểm tra ID mà không có scope generation vẫn có nguy cơ ghi response cũ.

## 17. SSR, hydration và cache dùng chung

Angular SSR làm bài toán identity quan trọng hơn:

- Store/DI phải được **cô lập đúng theo SSR request** khi có dữ liệu user-specific.
- Không dùng một biến module-level `Map` cache private dùng chung giữa các request Node server.
- Nếu SSR đã tải trang 1, client có thể cần **transfer/hydration state** để tránh tải lặp; không mặc định NgRx reducer state tự được đồng bộ qua SSR/client trong mọi dự án.
- Khi hydrate, cần biết dữ liệu là từ request nào, có còn fresh không và có nên revalidate ngay không.
- Không nhúng token/secret hoặc dữ liệu private không phù hợp vào HTML/Devtools chỉ để tối ưu một lần GET.

`EntityState` chỉ là cấu trúc lưu dữ liệu; **không phải** cơ chế phân quyền, isolation hoặc transfer cache.

## 18. Kiểm thử reducer: trang mới không xóa trang trước

Phần kiểm thử dùng Jasmine và các action/reducer từ các mục 5–7. Ta viết helper để giảm boilerplate nhưng **mỗi ca test khởi tạo state riêng**.

Những snippet `it(...)` ở các mục 18.3–20 và 19 được hiểu là **các ca trong cùng file spec** dùng các import/helper `q`, `key`, `receivePage`, `c101`, `c102`, `c103` đã định nghĩa ở mục 18.1. Khi copy vào dự án, đặt các ca trong `describe` phù hợp, tránh định nghĩa lại biến trùng tên.

### 18.1. Dữ liệu cố định

```ts
// courses.reducer.spec.ts

import {
  Course,
  CoursesState,
  initialCoursesState
} from './courses.models';
import { CoursesActions } from './courses.actions';
import { coursesFeature } from './courses.reducer';
import { queryKey, pageKey } from './courses.query';

const q = {
  term: 'angular',
  sort: 'recent' as const,
  pageSize: 2
};

const key = queryKey(q);

const c101: Course = {
  id: 'C101', title: 'Angular Signals',
  priceVnd: 250_000, version: 1
};

const c102: Course = {
  id: 'C102', title: 'RxJS Operators',
  priceVnd: 180_000, version: 1
};

const c103: Course = {
  id: 'C103', title: 'NgRx Entity',
  priceVnd: 300_000, version: 1
};

function receivePage(
  state: CoursesState,
  page: number,
  requestId: string,
  courses: readonly Course[],
  hasNext: boolean
): CoursesState {
  const loading = coursesFeature.reducer(
    state,
    CoursesActions.pageRequested({
      queryKey: key, page, requestId
    })
  );

  return coursesFeature.reducer(
    loading,
    CoursesActions.pageSucceeded({
      queryKey: key,
      page,
      requestId,
      courses,
      totalItems: 3,
      hasNext
    })
  );
}
```

### 18.2. Trang 2 thêm entity, giữ trang 1

```ts
describe('Courses pagination merge', () => {
  it('page 2 không xóa page 1', () => {
    let state = coursesFeature.reducer(
      initialCoursesState,
      CoursesActions.queryApplied({ query: q })
    );

    state = receivePage(state, 1, 'r1', [c101, c102], true);
    state = receivePage(state, 2, 'r2', [c103], false);

    expect(state.pages[pageKey(key, 1)].ids)
      .toEqual(['C101', 'C102']);

    expect(state.pages[pageKey(key, 2)].ids)
      .toEqual(['C103']);

    expect(state.entities['C101']).toEqual(c101);
    expect(state.entities['C102']).toEqual(c102);
    expect(state.entities['C103']).toEqual(c103);

    expect(state.ids.length).toBe(3);
  });
});
```

Test này phát hiện việc dùng `setAll(page2.items)` thay `upsertMany`: khi làm vậy C101/C102 sẽ biến mất khỏi entity index.

### 18.3. Trang có ID lặp không làm UI lặp item

```ts
import { selectAccumulatedIds } from './courses.selectors';

it('loại ID trùng giữa các trang nhưng giữ thứ tự', () => {
  let state = coursesFeature.reducer(
    initialCoursesState,
    CoursesActions.queryApplied({ query: q })
  );

  state = receivePage(state, 1, 'r1', [c101, c102], true);
  state = receivePage(state, 2, 'r2', [c102, c103], false);

  state = coursesFeature.reducer(
    state,
    CoursesActions.pageChanged({ page: 2 })
  );

  const root = { courses: state };

  expect(selectAccumulatedIds(root))
    .toEqual(['C101', 'C102', 'C103']);
});
```

Lưu ý: `selectAccumulatedIds` là selector của feature `courses` đã đăng ký theo tên. Trong test thuần, truyền object root với key `courses` khớp `createFeature({name:'courses',...})`.

### 18.4. Refetch một trang thay membership đúng slot

```ts
it('refresh page 1 thay ID của page 1 nhưng giữ page 2', () => {
  let state = coursesFeature.reducer(
    initialCoursesState,
    CoursesActions.queryApplied({ query: q })
  );

  state = receivePage(state, 1, 'r1', [c101, c102], true);
  state = receivePage(state, 2, 'r2', [c103], false);

  state = receivePage(state, 1, 'r3', [c101], true);

  expect(state.pages[pageKey(key, 1)].ids)
    .toEqual(['C101']);

  expect(state.pages[pageKey(key, 2)].ids)
    .toEqual(['C103']);

  // C102 vẫn có thể nằm trong entity cache:
  expect(state.entities['C102']).toBeDefined();
});
```

Không hiểu kết quả này là “C102 vẫn thuộc trang 1”. Nó **không còn trong page1.ids**, chỉ còn là một object cache chưa dọn.

## 19. Kiểm thử lỗi, retry, result cũ và version mới

### 19.1. Lỗi refresh giữ dữ liệu đã có

```ts
it('HTTP refresh lỗi giữ page IDs cũ', () => {
  let state = receivePage(
    initialCoursesState,
    1,
    'r1',
    [c101, c102],
    true
  );

  state = coursesFeature.reducer(
    state,
    CoursesActions.pageRequested({
      queryKey: key,
      page: 1,
      requestId: 'r2'
    })
  );

  expect(state.pages[pageKey(key, 1)].status)
    .toBe('loading');

  expect(state.pages[pageKey(key, 1)].ids)
    .toEqual(['C101', 'C102']);

  state = coursesFeature.reducer(
    state,
    CoursesActions.pageFailed({
      queryKey: key,
      page: 1,
      requestId: 'r2',
      message: 'HTTP 503'
    })
  );

  const page = state.pages[pageKey(key, 1)];

  expect(page.status).toBe('error');
  expect(page.ids).toEqual(['C101', 'C102']);
  expect(page.error).toBe('HTTP 503');
});
```

Test này kiểm tra **không mất dữ liệu khi một request mới lỗi**. Retry kế tiếp tạo `pageRequested(r3)` và success `r3` có thể chuyển trạng thái thành `ready`.

### 19.2. Request cũ không ghi đè trang mới

```ts
it('bỏ pageSucceeded của request r1 sau khi r2 bắt đầu', () => {
  let state = coursesFeature.reducer(
    initialCoursesState,
    CoursesActions.pageRequested({
      queryKey: key,
      page: 1,
      requestId: 'r1'
    })
  );

  state = coursesFeature.reducer(
    state,
    CoursesActions.pageRequested({
      queryKey: key,
      page: 1,
      requestId: 'r2'
    })
  );

  const beforeLate = state;

  const stale = coursesFeature.reducer(
    state,
    CoursesActions.pageSucceeded({
      queryKey: key,
      page: 1,
      requestId: 'r1',
      courses: [c101],
      totalItems: 1,
      hasNext: false
    })
  );

  expect(stale).toBe(beforeLate);
  expect(stale.entities['C101']).toBeUndefined();

  const fresh = coursesFeature.reducer(
    stale,
    CoursesActions.pageSucceeded({
      queryKey: key,
      page: 1,
      requestId: 'r2',
      courses: [c102],
      totalItems: 1,
      hasNext: false
    })
  );

  expect(fresh.pages[pageKey(key, 1)].ids)
    .toEqual(['C102']);
});
```

### 19.3. Một response cũ không làm version entity lùi

```ts
it('giữ version 3 khi trang khác trả version 1', () => {
  const newer: Course = {
    ...c101,
    title: 'Angular Signals — bản mới',
    version: 3
  };

  let state = receivePage(
    initialCoursesState, 1, 'r1', [newer], true
  );

  state = receivePage(
    state, 2, 'r2', [c101, c103], false
  );

  expect(state.entities['C101']?.version).toBe(3);
  expect(state.entities['C101']?.title)
    .toBe('Angular Signals — bản mới');

  // Membership page 2 vẫn có thể chứa ID C101.
  expect(state.pages[pageKey(key, 2)].ids)
    .toEqual(['C101', 'C103']);
});
```

Test này chỉ hợp lệ khi **server version tăng đơn điệu và tương đương giữa các query**. Nếu server không cấp version, thay bằng một test cho policy được API hỗ trợ, không tự thêm field version giả rồi coi là đảm bảo.

## 20. Kiểm thử hai query không trộn nhau

```ts
it('đổi query chỉ hiển thị IDs của query được chọn', () => {
  const queryA = q;

  const queryB = {
    term: 'rxjs',
    sort: 'recent' as const,
    pageSize: 2
  };

  const keyB = queryKey(queryB);

  let state = coursesFeature.reducer(
    initialCoursesState,
    CoursesActions.queryApplied({ query: queryA })
  );

  state = receivePage(
    state, 1, 'a1', [c101, c102], false
  );

  state = coursesFeature.reducer(
    state,
    CoursesActions.queryApplied({ query: queryB })
  );

  state = coursesFeature.reducer(
    state,
    CoursesActions.pageRequested({
      queryKey: keyB, page: 1, requestId: 'b1'
    })
  );

  state = coursesFeature.reducer(
    state,
    CoursesActions.pageSucceeded({
      queryKey: keyB,
      page: 1,
      requestId: 'b1',
      courses: [c103],
      totalItems: 1,
      hasNext: false
    })
  );

  expect(selectAccumulatedIds({ courses: state }))
    .toEqual(['C103']);

  // Cache query A vẫn tồn tại.
  expect(state.pages[pageKey(key, 1)].ids)
    .toEqual(['C101', 'C102']);
});
```

### 20.1. Bổ sung test cho `selectCurrentPageCourses`

Với query A hai trang đã tải, đặt `activePage=1` và khẳng định chỉ thấy ID trang 1; đặt `activePage=2` và khẳng định chỉ thấy ID trang 2. Cùng lúc, `selectAccumulatedCourses` ở page 2 phải chứa kết quả của cả hai trang (trừ ID lặp).

### 20.2. Test hai query cùng trỏ tới C101

Giả sử query A và B cùng chứa C101:

1. A trả C101 version 1.
2. B trả C101 version 3.
3. A refetch trả version 2.
4. Entity index phải giữ version 3.
5. Page metadata của cả A và B vẫn có thể tham chiếu C101.

Điều này kiểm tra khả năng cập nhật canonical entity **không phá membership các query**.

## 21. Kiểm thử Effect và HTTP bằng `HttpTestingController`

Reducer unit test không chứng minh Effect gọi đúng API hoặc xử lý lỗi inner. Viết test tích hợp ở tầng riêng.

### 21.1. Cấu hình TestBed

```ts
import { TestBed } from '@angular/core/testing';
import {
  Store,
  provideStore,
  provideState
} from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';

import { coursesFeature } from './courses.reducer';
import { CoursesEffects } from './courses.effects';
import { CoursesActions } from './courses.actions';
import { selectAccumulatedCourses } from './courses.selectors';

describe('Courses pagination HTTP integration', () => {
  let store: Store;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore(),
        provideState(coursesFeature),
        provideEffects(CoursesEffects),
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    store = TestBed.inject(Store);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify({ ignoreCancelled: true });
  });

  it('tải hai trang và hợp nhất, không gửi GET trùng cho ready page', () => {
    const query = {
      term: 'angular',
      sort: 'recent' as const,
      pageSize: 2
    };

    store.dispatch(CoursesActions.queryApplied({ query }));
    store.dispatch(CoursesActions.pageNeeded({
      query, page: 1, force: false
    }));

    const first = httpMock.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('page') === '1' &&
      req.params.get('q') === 'angular'
    );

    first.flush({
      items: [
        {
          id: 'C101', title: 'Signals',
          priceVnd: 250_000, version: 1
        },
        {
          id: 'C102', title: 'RxJS',
          priceVnd: 180_000, version: 1
        }
      ],
      totalItems: 3,
      hasNext: true
    });

    store.dispatch(CoursesActions.pageChanged({ page: 2 }));

    store.dispatch(CoursesActions.pageNeeded({
      query, page: 2, force: false
    }));

    const second = httpMock.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('page') === '2'
    );

    second.flush({
      items: [
        {
          id: 'C103', title: 'NgRx Entity',
          priceVnd: 300_000, version: 1
        }
      ],
      totalItems: 3,
      hasNext: false
    });

    const visible = store.selectSignal(
      selectAccumulatedCourses
    );

    expect(visible().map(course => course.id))
      .toEqual(['C101', 'C102', 'C103']);

    // Cache hit: page 1 đã ready.
    store.dispatch(CoursesActions.pageNeeded({
      query, page: 1, force: false
    }));

    httpMock.expectNone(req =>
      req.url === '/api/courses' &&
      req.params.get('page') === '1'
    );
  });
});
```

Test này xác minh **HTTP GET theo page**, action success vào Store và selector hợp nhất kết quả. Nó chưa kiểm tra TTL, SSR, eviction hoặc nhiều component cùng dispatch trong một event loop; những tình huống đó cần test policy riêng.

### 21.2. Test lỗi trang 2 nhưng vẫn giữ trang 1

Thêm test:

1. Flush trang 1 thành công `[C101,C102]`.
2. Dispatch `pageNeeded(page:2)`.
3. Flush HTTP 503 cho page 2.
4. Assert `pages[page2].status='error'`.
5. Assert danh sách tích lũy vẫn `[C101,C102]`.
6. Dispatch `pageNeeded(page:2,force:true)` rồi flush thành công `[C103]`.
7. Assert danh sách cuối `[C101,C102,C103]` và page2 `status='ready'`.

Điểm mấu chốt: `catchError` nằm trong inner HTTP để Effect **không chết sau 503**.

### 21.3. Test response đảo thứ tự hai trang

Dùng `HttpTestingController.match(...)` hoặc hai `expectOne(...)` cho page1 và page2:

1. Dispatch hai `pageNeeded` khác page.
2. Flush page2 **trước** page1.
3. Trước khi page1 đến, selector tích lũy không được bắt đầu bằng item của page2.
4. Flush page1; selector bây giờ hiển thị page1 rồi page2 theo thứ tự đúng.
5. Assert không có duplicate IDs nếu hai responses chồng lấn.

Test này kiểm tra **thứ tự do page metadata quyết định**, không phụ thuộc response HTTP đến theo thứ tự nào.

## 22. Bài tập thực hành

Ứng dụng Angular học tập có màn **Khám phá khóa học**. Server giả định hỗ trợ **page-number pagination**, entity có version tăng, mỗi trang tối đa hai bản ghi. Các ca bên dưới là **các thí nghiệm độc lập**, không cộng số request hoặc số entity giữa các ca.

### 22.1. Dữ liệu đề bài

Query A:

```ts
const queryA = {
  term: 'angular',
  sort: 'recent' as const,
  pageSize: 2
};
```

Các bản ghi:

| ID | Tên | Giá tham khảo | Version |
| --- | --- | ---: | ---: |
| C101 | Angular Signals | 250.000 VND | 1 |
| C102 | RxJS Operators | 180.000 VND | 1 |
| C103 | NgRx Entity | 300.000 VND | 1 |
| C104 | RxJS và HTTP | 220.000 VND | 1 |

Server ban đầu trả:

```text
A trang 1 → [C101,C102], totalItems=4, hasNext=true
A trang 2 → [C103,C104], totalItems=4, hasNext=false
```

### 22.2. Ca A — tải thêm không mất dữ liệu

1. Tải trang 1.
2. Tải trang 2.
3. Dùng `upsertMany` trong reducer.
4. Dùng `pages[pageKey(queryA,1/2)].ids` giữ thứ tự.
5. Dùng selector hợp nhất.

**Kỳ vọng:** danh sách cuối `[C101,C102,C103,C104]`, số lượng ID duy nhất **4**. Tổng giá tham khảo của các item này là **950.000 VND** (250.000 + 180.000 + 300.000 + 220.000). Tổng này chỉ dùng để tự kiểm tra dữ liệu bài tập, không là giá thanh toán cuối server.

### 22.3. Ca B — kết quả trang 2 chồng lấn

Một ca **độc lập**:

```text
Trang 1 → [C101,C102]
Trang 2 → [C102,C103]
```

**Kỳ vọng:** page metadata giữ đúng từng mảng ID, selector tích lũy trả **[C101,C102,C103]**, không có C102 lặp hai lần. Không coi danh sách đã đủ chỉ vì loại duplicate; server pagination có thể bị dịch.

### 22.4. Ca C — lỗi tải trang 2 và retry

Một ca **độc lập**:

1. Trang 1 thành công `[C101,C102]`.
2. Trang 2 request r2 bị HTTP 503.
3. Assert UI vẫn hiện `[C101,C102]`, page2 báo error.
4. Retry trang 2 bằng request r3 thành công `[C103,C104]`.
5. Assert UI `[C101,C102,C103,C104]`, error page2 được clear.

**Kỳ vọng:** trang 1 không bị xóa khi trang 2 lỗi.

### 22.5. Ca D — refresh trang 1

Một ca **độc lập**:

```text
Trước refresh:
A1=[C101,C102], A2=[C103,C104]

Sau refresh A1:
A1=[C101]
```

**Kỳ vọng:** A1.ids trở thành `[C101]`, A2.ids vẫn `[C103,C104]`; danh sách tích lũy `[C101,C103,C104]`. C102 có thể còn trong entity index cho đến khi eviction; điều đó **không** khiến C102 xuất hiện lại trong trang 1.

### 22.6. Ca E — request cũ và version cũ

Một ca **độc lập**:

1. `pageRequested(A,1,r1)`.
2. `pageRequested(A,1,r2)`.
3. `pageSucceeded(A,1,r2)` trả C101 version 3.
4. `pageSucceeded(A,1,r1)` trả C101 version 1.

**Kỳ vọng:** reducer bỏ r1, giữ version 3. Viết assert `afterLate === beforeLate`. Nếu thêm query B có cùng C101 version 2, helper version vẫn phải giữ version 3.

### 22.7. Ca F — đổi bộ lọc

Một ca **độc lập**:

1. Query A trang 1 đã có C101/C102.
2. Query B `{term:'rxjs',sort:'recent',pageSize:2}` trang 1 trả C104.
3. Người dùng chuyển sang B.

**Kỳ vọng:** UI chỉ hiện C104. Cache A còn nguyên để quay lại, nhưng không render dữ liệu A trong kết quả B.

### 22.8. Ca G — logout/đổi tenant

Một ca **độc lập**, giả sử dữ liệu bây giờ thuộc tenant:

1. User U1 tải Course ID `C101` trong tenant T1.
2. Đăng xuất U1, xóa private cache và vô hiệu hóa HTTP còn chờ.
3. User U2 trong tenant T2 cũng có `C101` nhưng **là bản ghi khác**.
4. UI U2 không được nhận entity của T1, kể cả khi cả hai dùng ID chuỗi `C101`.

**Kỳ vọng:** cache key/owner và entity identity được scope đúng; backend vẫn kiểm tra quyền. Chỉ thêm `tenantId` vào page key nhưng không cô lập `entities` là chưa đủ.

### 22.9. Yêu cầu lập trình

1. Viết typed `Course`, `CourseQuery`, `PageEntry` và `CoursesState extends EntityState<Course>`.
2. Tạo `createEntityAdapter` với `sortComparer:false`, `createFeature` và reducers thuần.
3. Định nghĩa `queryKey`, `pageKey`, `normalizeQuery` và kiểm tra page hợp lệ.
4. Sau success, dùng `upsertMany` để giữ entity trang khác; chỉ thay `page.ids` của slot tương ứng.
5. Viết selectors cho **current page** và **accumulated list**; loại trùng bằng `Set`.
6. Giữ IDs cũ khi refresh/lỗi; khi retry thành công thay entry đúng trang.
7. Dùng `requestId` guard để bỏ response lỗi thời.
8. Nếu backend có version, không nhận entity version nhỏ hơn.
9. Viết Effect HTTP dùng operator phù hợp, inner `catchError` và cache-skip policy.
10. Viết test reducer cho Ca A–G; mỗi ca khởi tạo state độc lập.
11. Viết ít nhất một test `HttpTestingController` cho tải trang 1 → 2 và một test HTTP 503 → retry.
12. Giải thích vì sao `setAll` làm mất trang trước, vì sao `upsertMany` chưa đủ nếu thiếu page metadata, và vì sao offset + dedup chưa bảo đảm không bỏ sót.

### 22.10. Tự đối chiếu

| Ca | Dữ liệu hiển thị cuối | Điểm phải kiểm tra |
| --- | --- | --- |
| A | C101,C102,C103,C104 | 4 ID, tổng bài tập 950.000 VND |
| B | C101,C102,C103 | Dedup C102, giữ thứ tự |
| C | C101,C102,C103,C104 | Error/retry không xóa trang 1 |
| D | C101,C103,C104 | Refresh thay membership của A1 |
| E | C101 version 3 | Bỏ r1 cũ, không ghi lùi version |
| F | Chỉ C104 | Không trộn kết quả A sang B |
| G | Chỉ dữ liệu tenant T2 | Private entity/cache isolation |

Từng ca kiểm chứng **một bất biến**, không cộng dồn kết quả giữa các ca độc lập. Sau bài tập, hãy giải thích bằng lời **những gì được giữ**, **những gì bị thay**, **những gì được phép hiển thị**, và **những gì phải invalidate**.

## 23. Checklist trước khi merge state phân trang

- [ ] Xác định rõ UI là **page navigation** hay **load more/infinite scroll**.
- [ ] Entity index `ids/entities` tách khỏi `page.ids`.
- [ ] Query key chứa đúng filter/sort/pageSize và identity cần thiết.
- [ ] Page key chứa query key và page/cursor identity.
- [ ] Trang mới dùng `upsertMany`/merge hợp lệ, không `setAll` xóa collection cũ.
- [ ] Refresh thay **membership của đúng trang**, không nối vô hạn.
- [ ] Dùng `Set` loại trùng ID khi nối trang, không phá thứ tự server.
- [ ] Selector chỉ đọc page entries của **active query**.
- [ ] Không dùng `adapter.selectAll` để render một trang nếu index chứa nhiều query.
- [ ] Từng trang có loading/error/request identity riêng.
- [ ] Lỗi refresh giữ data stale nếu policy cho phép; UI báo rõ trạng thái.
- [ ] Retry không đòi xóa cache/trang khác.
- [ ] `requestId` guard loại success/failure cũ theo từng slot.
- [ ] Nếu entity có server version, không cho response cũ ghi lùi.
- [ ] Mutation ảnh hưởng sort/filter cần invalidation/reconciliation page membership.
- [ ] Page-number/offset pagination chấp nhận nguy cơ overlap/skip; cursor có backend contract.
- [ ] Có chính sách TTL, eviction/GC hoặc giới hạn cache nếu phiên dài.
- [ ] Dữ liệu private có security scope riêng **ở cả entity và page index**.
- [ ] Logout/đổi tenant xóa hoặc cô lập cache và chặn request cũ.
- [ ] SSR không dùng cache private process-wide.
- [ ] Test merge, dedup, refresh, race, retry, query isolation và identity.
- [ ] Effect không subscribe lồng; HTTP lỗi bắt trong inner.
- [ ] Không nhầm NgRx Entity normalization với server query cache production tự động.

## Ghi nhớ

- **`upsertMany` hợp nhất entity theo ID; `setAll` thay toàn bộ entity collection.** Khi tải thêm trang, `setAll(page.items)` thường làm mất dữ liệu trang trước.
- **Entity index và page membership là hai vấn đề khác nhau.** Dùng `pages[pageKey(query,page)].ids` để biết trang nào thuộc query nào.
- **Tải thêm cần nối theo thứ tự trang và loại trùng ID**, không đơn thuần render `adapter.selectAll`.
- **Refresh thay danh sách IDs của đúng trang** nhưng không tùy tiện xóa entity đang được trang/query khác tham chiếu.
- **Loading, error, retry và request ID phải thuộc từng trang.** Lỗi một trang không được xóa những trang đã tải thành công.
- **Guard request ID + version policy bảo vệ kết quả hiện hành.** `switchMap`/`mergeMap` ở Effect phải khớp chính sách tải, nhưng không thay reducer guard.
- **Offset pagination có thể overlap/skip khi server thay đổi.** Cursor giúp ổn định hơn nếu backend có sort/snapshot contract phù hợp.
- **Server cache cần freshness, invalidation, identity và eviction**, không chỉ `@ngrx/entity`. Đổi user/tenant phải cô lập cả entity và page cache.
- **Kiểm thử các ca độc lập**: merge trang 1/2, dedup, lỗi rồi retry, refresh trang, response cũ, query switch và logout.
