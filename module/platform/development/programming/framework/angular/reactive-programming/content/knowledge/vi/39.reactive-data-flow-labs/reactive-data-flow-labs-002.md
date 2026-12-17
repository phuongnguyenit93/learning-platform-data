# Kết hợp bộ lọc Signal với phân trang và dữ liệu HTTP

Một trang danh mục khóa học có ô tìm kiếm, bộ lọc **trình độ**, **chủ đề**, **thứ tự hiển thị** và các nút **Trang trước / Trang sau**. Dữ liệu đến từ backend theo trang. Khi đang xem trang 4 mà người dùng đổi bộ lọc sang “NgRx / Cơ bản”, kết quả phải trở về **trang 1**; GET trang 4 không còn hợp lệ phải được hủy. Nếu server trả HTTP 503, giao diện phải báo lỗi và cho phép **Thử lại cùng điều kiện lọc**; nếu server trả 200 với tổng bằng 0, giao diện phải báo **Không có kết quả**, không gắn nhãn lỗi.

Lab này kết hợp ba ý tưởng trong một luồng hoàn chỉnh:

1. **Angular Signals** là nguồn sự thật cho bộ lọc, chỉ số trang, kích thước trang và trạng thái view.
2. **RxJS** nhận các lệnh tải dữ liệu, triển khai latest-wins bằng `switchMap`, quản lý cancellation, lỗi và vòng đời.
3. **Angular HttpClient** lấy danh sách phân trang từ server; các test chủ động giữ, hủy hoặc trả response để kiểm tính nhất quán.

Bài thuộc chương **Thực hành tổng hợp** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING** — tổ chức trạng thái và luồng sự kiện trong Angular bằng Signals, RxJS và NgRx, phối hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy request cũ và kiểm thử chuyển đổi trạng thái. Đây là một **bài thực hành tự chứa**: có yêu cầu, thiết kế, mã minh họa, test, lỗi thường gặp, bài tập và đáp án đối chiếu. Đường dẫn `/api/courses`, danh mục và bản ghi đều là dữ liệu giả định của lab, không phải API có sẵn.

**Phiên bản và phạm vi:** ví dụ dùng Angular standalone components, TypeScript, Signals, Reactive Forms, RxJS và `HttpTestingController`. Ngữ pháp template `@if`/`@for` và `inject` dành cho Angular hiện đại. Các tệp `*.ts` và `*.spec.ts` bên dưới là *bản hướng dẫn tổ chức mã* cho người học; worker chỉ viết nội dung Markdown này. Chưa giả định rằng các ví dụ đã được biên dịch hoặc chạy test trong dự án thực. Nếu ứng dụng dùng Angular/NgRx phiên bản khác, kiểm tra tài liệu chính thức tương ứng.

## 1. Mục tiêu và kết quả cần đạt

Sau bài thực hành, người học có thể:

1. Thiết kế hợp đồng dữ liệu giữa **bộ lọc Signal**, phân trang server và GET HTTP.
2. Chia state thành **điều kiện truy vấn** (query, level, topic, sort, page, pageSize) và **kết quả truy vấn** (loading, ready, empty, error, cancelled; items; total).
3. Thực hiện các command `setQuery`, `setLevel`, `setTopic`, `setSort`, `setPageSize`, `goToPage`, `nextPage`, `previousPage`, `retry`, `cancel` và `resetFilters`.
4. Áp dụng quy tắc **đổi điều kiện lọc / sort / pageSize ⇒ về trang 1**; chuyển trang chỉ khi trạng thái và giới hạn trang cho phép.
5. Gửi query parameters đúng, phân biệt **phân trang server** với cắt mảng ở client và xác nhận ý nghĩa `total`.
6. Dùng `switchMap` để unsubscribe GET cũ trước khi bắt đầu GET mới, nhưng vẫn bảo vệ state bằng `requestId`.
7. Đặt `catchError` **bên trong inner Observable** để một lỗi không làm chết luồng command.
8. Chỉ debounce **typing**; thao tác chọn bộ lọc, chuyển trang, Cancel và Retry phải phản ứng ngay theo chính sách.
9. Xử lý HTTP 200 có items, HTTP 200 rỗng, 503, lỗi mạng, dữ liệu sai schema và trường hợp server giảm tổng số trang.
10. Tránh sai lầm `pageCount = items.length / pageSize`, tính tổng trang từ **total của server**.
11. Bảo vệ state bằng cập nhật bất biến, tránh object alias từ HTTP và các kết quả đến muộn sau Cancel/đổi filter.
12. Kiểm thử Signal state, HTTP URL/params, request cancellation, loading trung gian, Retry cùng query, paging bounds và component lifecycle.
13. Mở rộng bài toán sang NgRx Store/SignalStore, URL query params, backend sorting và cache nếu có yêu cầu thực.
14. Tự đối chiếu các lỗi thường gặp qua bảng chẩn đoán và bài tập thực hành có đáp án.

## 2. Đề bài sản phẩm và dữ liệu giả định

### 2.1. Màn hình danh mục khóa học

Người dùng thấy:

- Ô tìm kiếm tiêu đề `query`. Dữ liệu nhập được debounce **250 ms**; chỉ query sau khi `trim` là dữ liệu gửi backend.
- Bộ lọc `level`: **Tất cả**, **Cơ bản**, **Trung cấp**, **Nâng cao**.
- Bộ lọc `topic`: **Tất cả**, **Angular**, **RxJS**, **NgRx**.
- Thứ tự `sort`: **Mới nhất** hoặc **Tên A–Z**, do **server** chịu trách nhiệm sắp xếp.
- `page` bắt đầu từ **1**, và `pageSize` có các giá trị **5**, **10** hoặc **20**.
- Nội dung danh sách, tổng số bản ghi `total`, tổng số trang, nút Trang trước / Trang sau.
- Nút **Hủy** khi đang tải, nút **Thử lại** sau lỗi/hủy hoặc khi muốn làm mới cùng bộ lọc, nút **Đặt lại bộ lọc**.

Một trang là danh sách Course đúng với **query snapshot đã gửi**. Người dùng không được thấy dữ liệu của một bộ lọc khác bị gắn dưới nhãn bộ lọc hiện tại.

### 2.2. Contract HTTP

API giả:

```http
GET /api/courses?q=angular&level=all&topic=rxjs&sort=newest&page=1&pageSize=10
```

Server trả HTTP 200:

```json
{
  "items": [
    {
      "id": "C-101",
      "title": "Angular Signals cơ bản",
      "level": "beginner",
      "topic": "angular"
    },
    {
      "id": "C-102",
      "title": "Luồng RxJS trong Angular",
      "level": "intermediate",
      "topic": "rxjs"
    }
  ],
  "total": 23
}
```

Với `pageSize=10` và `total=23`, có **3 trang**; trang 1 có thể chứa tối đa 10 mục, dù dữ liệu giả trên chỉ liệt kê hai item để minh họa cấu trúc. **Trong test contract chặt chẽ**, giả định trang đủ dữ liệu trừ trang cuối hoặc backend có quyền trả trang chưa đầy; lab chọn quy tắc **cho phép trang chưa đầy** nhưng không cho phép `items=[]` khi `total>0` và trang đang nằm trong dải hợp lệ. Điều này tách “trang có ít mục” khỏi “server trả trang rỗng không phù hợp”.

Server phải tính `total` **sau khi áp bộ lọc và trước khi giới hạn page/pageSize**, và trả danh sách **đã sort và slice ở backend**. Không dùng `items.length` thay `total`.

**Quy ước HTTP rỗng:**

```json
{"items":[],"total":0}
```

được xem là **thành công, không có dữ liệu** (`empty`). HTTP 503, mất mạng, response không hợp lệ hoặc mâu thuẫn là `error`. Hai trường hợp đều có `items=[]` nhưng UI và hành vi Retry khác nhau.

### 2.3. Bảng tiêu chí chấp nhận

| Mã | Given | When | Then |
| --- | --- | --- | --- |
| **A1** | Trang được mở | Lần tải đầu | GET trang 1, filter mặc định; loading trước response |
| **A2** | GET đang chờ | HTTP 200 có courses | Ready, items đúng và total theo server |
| **A3** | GET đang chờ | HTTP 200 `{items:[],total:0}` | Empty, không phải Error |
| **A4** | Trang 3 đã tải | Thay level/topic/query/sort | Page về 1, GET mới, GET cũ bị hủy nếu còn chờ |
| **A5** | Danh sách ready, total 23, pageSize 10 | Next page | Page 2, GET `page=2`, không slice local |
| **A6** | Page 1 | Previous | No-op, không tạo GET |
| **A7** | Page cuối | Next | No-op, không tạo GET |
| **A8** | GET A pending | Query B hoặc page khác tới | A canceled, B có quyền cập nhật state |
| **A9** | GET lỗi 503 | Retry cùng điều kiện | Một GET mới, loading, không bị dedupe |
| **A10** | GET pending | Cancel | State cancelled và HTTP unsubscribe |
| **A11** | Đã Cancel | Retry | GET mới vẫn hoạt động |
| **A12** | Đang ở page 3, tổng bị giảm còn 12 (pageSize 5) | Server trả page 3? | Còn 3 trang, hợp lệ nếu có items |
| **A13** | Đang ở page 4, tổng bị giảm còn 12 (pageSize 5) | Server trả page 4 rỗng với total 12 | Clamp về page 3, gửi GET mới |
| **A14** | Component sở hữu Store bị destroy | GET còn pending | HTTP subscription được dọn |
| **A15** | Hai request mang cùng bộ lọc | Bấm Retry | RequestId mới, response A không ghi đè B |
| **A16** | Dữ liệu backend không đúng kiểu | Trả 200 payload sai | Error, không render item giả |

Mỗi hành vi phải được test đúng ranh giới: các command/filter thuần có thể kiểm bằng Store unit test; HTTP cancellation và URL dùng `HttpTestingController`; nút bấm/debounce/lifecycle dùng component fixture. Không cần một mega-test bao trùm tất cả.

## 3. Quyết định thiết kế quan trọng trước khi viết mã

### 3.1. Phân trang ở client hay server?

| Phân trang ở client | Phân trang ở server |
| --- | --- |
| GET toàn bộ dữ liệu rồi `slice` trong browser | GET chỉ trang được yêu cầu |
| Dễ dùng cho tập nhỏ, tĩnh | Phù hợp danh sách lớn, thay đổi thường xuyên |
| `total = allItems.length` | `total` phải do server trả về |
| Filter/sort local | Filter/sort nhất quán theo server |
| Ít request đổi trang | Request mỗi lần đổi trang |
| Có nguy cơ tải quá nhiều dữ liệu hoặc sai quyền | Cần hủy, loading, error, kiểm page out-of-range |

Lab chọn **server-side pagination**. Khi kết quả GET trang 2 chứa năm item, `items.length===5` không cho biết có bao nhiêu trang. Phải sử dụng `total`; nếu `total=42, pageSize=10` thì có 5 trang.

### 3.2. Phân biệt state với event

**State**: `filters()` chứa điều kiện lọc hiện tại; `result()` chứa trạng thái request/kết quả hiện tại. **Event**: nhấn Retry hay Cancel có ý nghĩa ngay cả khi query không đổi. Nếu chỉ có một Signal `query` và suy “Retry = set lại cùng query”, equality có thể bỏ qua lệnh vì giá trị không đổi.

Thiết kế lab dùng:

- Một **private writable Signal** cho filter + paging.
- Một **private writable Signal** cho HTTP result.
- Một `Subject<LoadCommand>` chứa **ý định GET**; `switchMap` hủy inner HTTP cũ.
- Các command methods là nơi duy nhất sửa bộ lọc và yêu cầu tải.
- `requestId` tăng theo mỗi lần tải, kể cả Retry cùng điều kiện.

Như vậy filter vẫn là Signal source of truth, nhưng **Retry là event, không phải state mới**. Đặt `debounceTime` trên `FormControl.valueChanges`, không đặt trên toàn bộ command stream để tránh trì hoãn click chọn filter/page.

### 3.3. Chính sách loading và trang hiện hành

Lab chọn **clear-on-load**: lúc GET mới bắt đầu, `items=[]`, `total=0` và `phase='loading'`. Không hiển thị dữ liệu của điều kiện lọc cũ trong khoảng chờ. Chỉ hiển thị tổng trang/tùy chọn Next khi trạng thái `ready` hoặc `empty`; trong `loading`, có thể hiện “Đang tải trang N” mà không hiển thị tổng trang cũ.

Một sản phẩm khác có thể chọn *stale-while-revalidate* (giữ kết quả trước và đánh dấu đang làm mới). Khi đó state phải giữ **query key và freshness** cho dữ liệu cũ; không được đổi nhãn query B nhưng hiển thị items A như thể thuộc B. Các test sẽ khác. Không trộn hai chính sách trong cùng lab.

### 3.4. Chính sách xử lý khi tổng trang giảm

Ví dụ, trước khi xóa dữ liệu, `total=31,pageSize=10` và người dùng ở page 4. Sau khi xóa hoặc đổi dữ liệu trên server, request page 4 trả `{items:[],total:23}`. Page 4 nay ngoài phạm vi; Store cần:

1. Tính `lastPage = max(1, ceil(total / pageSize)) = 3`.
2. Nếu `requestedPage > lastPage`, đặt `filters.page=3` theo cách bất biến.
3. Gửi GET trang 3 bằng **request ID mới**.
4. Chỉ nhận response trang 3; không hiển thị `empty` sai ở trang 4.

Với `total=0`, trang canonical là 1. Lab cũng chọn clamp về trang 1 và tải lại một lần nếu request cũ ở trang cao hơn. Khi response là `{items:[],total:0}` trên page 1, kết quả `empty` chính thức.

Lưu ý: **không tự trừ `page` cho đến khi có dữ liệu**; đó là logic tùy tiện có thể gây nhiều request không cần thiết. Chỉ clamp theo `total` đáng tin cậy từ server và policy hợp đồng.

### 3.5. Sơ đồ luồng dữ liệu

```mermaid
flowchart TD
  U[Typing / choose filter / page click / retry] --> C[Commands]
  C --> F[Signal filters + page + pageSize]
  C --> Q[Subject of load commands]
  Q --> W[switchMap latest-wins]
  W --> H[HttpClient GET page]
  H --> V[Validate payload]
  V --> R{Current requestId?}
  R -- No --> D[Ignore late result]
  R -- Yes --> P{Out of range?}
  P -- Yes --> CLAMP[Clamp page then new load]
  CLAMP --> Q
  P -- No --> S[Result Signal ready/empty]
  H --> E[Catch error inside inner]
  E --> R
  S --> UI[Computed pagination + template]
```

**Một nguồn sự thật:** command thay Filter Signal, request mang một **snapshot** bất biến của filters vào HttpClient, response được nhận theo ID. Không tự tạo thêm writable Signals cho từng item, count, currentPage và totalPages nếu có thể dẫn xuất mà không gây vòng cập nhật.

## 4. Tổ chức các tệp của bài lab

Một cấu trúc tham khảo trong dự án Angular:

```text
src/app/course-catalog/
  catalog.model.ts
  catalog.api.ts
  catalog.store.ts
  catalog.component.ts
  catalog.store.spec.ts
  catalog.component.spec.ts
```

Mã trong bài được trình bày theo thứ tự: domain model → HTTP adapter → Store Signals/RxJS → standalone component → tests → bài mở rộng. Người học có thể đổi tên thư mục, nhưng nên giữ **ranh giới trách nhiệm**:

| Tệp | Trách nhiệm |
| --- | --- |
| `catalog.model.ts` | Types, state, default filters, validation helpers không phụ thuộc UI |
| `catalog.api.ts` | URL/query params, GET, parse dữ liệu runtime, mapping lỗi |
| `catalog.store.ts` | Signal source of truth, commands, request identity, cancellation và pagination |
| `catalog.component.ts` | FormControl typing, select filter, nút page/Retry/Cancel, template |
| `*.spec.ts` | Kiểm hành vi đúng, không spy chi tiết operator nội bộ |

## 5. Kiểu dữ liệu và các bất biến

Tệp `catalog.model.ts`:

```ts
export type CourseLevel =
  | 'beginner'
  | 'intermediate'
  | 'advanced';

export type LevelFilter = CourseLevel | 'all';
export type CourseTopic = 'angular' | 'rxjs' | 'ngrx';
export type TopicFilter = CourseTopic | 'all';
export type CourseSort = 'newest' | 'title';
export type PageSize = 5 | 10 | 20;

export interface Course {
  readonly id: string;
  readonly title: string;
  readonly level: CourseLevel;
  readonly topic: CourseTopic;
}

export interface CatalogFilters {
  readonly query: string;
  readonly level: LevelFilter;
  readonly topic: TopicFilter;
  readonly sort: CourseSort;
  readonly page: number;       // 1-based, integer.
  readonly pageSize: PageSize;
}

export interface CatalogPage {
  readonly items: ReadonlyArray<Course>;
  readonly total: number;      // >=0, integer; toàn bộ kết quả đã lọc.
}

export interface LoadCommand extends CatalogFilters {
  readonly id: number;
}

export type CatalogPhase =
  | 'idle'
  | 'loading'
  | 'ready'
  | 'empty'
  | 'error'
  | 'cancelled';

export interface CatalogResult {
  readonly phase: CatalogPhase;
  readonly items: ReadonlyArray<Course>;
  readonly total: number;
  readonly error: string | null;
  readonly activeRequestId: number | null;
}

export const DEFAULT_FILTERS: CatalogFilters = {
  query: '',
  level: 'all',
  topic: 'all',
  sort: 'newest',
  page: 1,
  pageSize: 10
};

export const INITIAL_RESULT: CatalogResult = {
  phase: 'idle',
  items: [],
  total: 0,
  error: null,
  activeRequestId: null
};

export function lastPage(
  total: number,
  pageSize: number
): number {
  return Math.max(1, Math.ceil(total / pageSize));
}

export function normalizedQuery(value: string): string {
  return value.trim();
}
```

**Bất biến cần có trong tests:**

- `filters.page` là số nguyên dương; `pageSize` thuộc `5|10|20`.
- `phase==='loading'` khi và chỉ khi có `activeRequestId` không null (với Store của lab).
- `phase==='ready'` có ít nhất một Course, và `phase==='empty'` có `total=0`, `items=[]`.
- `idle/error/cancelled/ready/empty` đều có `activeRequestId=null`.
- Mỗi Course có ID duy nhất **trong một page**; backend xác định sự nhất quán của ID giữa các trang.
- `pageCount` được tính từ `total/pageSize` khi result đã tải, không từ `items.length`.
- Kết quả của request đã Cancel/thay thế **không** được commit.
- Không mutate object/filter snapshot hay HTTP DTO cũ trong quá trình cập nhật.

## 6. HTTP adapter: dựng request và kiểm dữ liệu runtime

Tệp `catalog.api.ts`:

```ts
import {
  HttpClient, HttpErrorResponse, HttpParams
} from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { map, Observable } from 'rxjs';
import type {
  CatalogPage, Course, LoadCommand
} from './catalog.model';

function isCourse(value: unknown): value is Course {
  if (value === null ||
      typeof value !== 'object' ||
      Array.isArray(value)) return false;

  const record = value as Record<string, unknown>;
  const levels = ['beginner', 'intermediate', 'advanced'];
  const topics = ['angular', 'rxjs', 'ngrx'];

  return typeof record['id'] === 'string' &&
    record['id'].trim().length > 0 &&
    typeof record['title'] === 'string' &&
    levels.includes(String(record['level'])) &&
    topics.includes(String(record['topic']));
}

function parseCatalogPage(
  payload: unknown,
  requestedPageSize: number
): CatalogPage {
  if (payload === null ||
      typeof payload !== 'object' ||
      Array.isArray(payload)) {
    throw new Error('Catalog page must be an object');
  }

  const record = payload as Record<string, unknown>;
  const total = record['total'];
  const rawItems = record['items'];

  if (!Number.isSafeInteger(total) ||
      (total as number) < 0 ||
      !Array.isArray(rawItems) ||
      !rawItems.every(isCourse)) {
    throw new Error('Invalid catalog page schema');
  }

  const items: ReadonlyArray<Course> = rawItems.map(
    (course: Course) => ({
      id: course.id,
      title: course.title,
      level: course.level,
      topic: course.topic
    })
  );
  const count = total as number;

  if (items.length > requestedPageSize ||
      items.length > count ||
      new Set(items.map(course => course.id)).size !== items.length) {
    throw new Error('Inconsistent catalog page data');
  }

  return { items, total: count };
}

export function catalogErrorMessage(error: unknown): string {
  if (error instanceof HttpErrorResponse) {
    if (error.status === 0) {
      return 'Không kết nối được đến máy chủ.';
    }
    if (error.status === 401) {
      return 'Phiên đăng nhập cần được xác minh lại.';
    }
    if (error.status === 403) {
      return 'Bạn không có quyền xem khóa học.';
    }
    if (error.status === 429) {
      return 'Quá nhiều yêu cầu. Hãy thử lại sau.';
    }
    if (error.status >= 500) {
      return 'Máy chủ đang gặp sự cố.';
    }
    return 'Không thể tải danh sách khóa học.';
  }

  // Bao gồm lỗi parse/schema. Không đưa stack trace lên UI.
  return 'Dữ liệu trả về không hợp lệ.';
}

@Injectable({ providedIn: 'root' })
export class CatalogApi {
  private readonly http = inject(HttpClient);

  list(command: LoadCommand): Observable<CatalogPage> {
    const params = new HttpParams()
      .set('q', command.query)
      .set('level', command.level)
      .set('topic', command.topic)
      .set('sort', command.sort)
      .set('page', String(command.page))
      .set('pageSize', String(command.pageSize));

    return this.http.get<unknown>('/api/courses', {
      params
    }).pipe(
      map(payload =>
        parseCatalogPage(payload, command.pageSize)
      )
    );
  }
}
```

### 6.1. Vì sao cần `get<unknown>` và parse response?

`HttpClient.get<CatalogPage>(...)` chỉ giúp TypeScript **giả định** response có đúng kiểu, không kiểm JSON runtime. Nếu backend trả `{items:null,total:'23'}`, code truy cập `items.map` có thể ném lỗi về sau hoặc đưa state hỏng. Adapter nhận `unknown` và xác minh:

- `total` là **số nguyên an toàn**, không âm.
- `items` là array, mỗi Course có `id/title/level/topic` hợp lệ.
- Một page không có quá `pageSize` items và không vượt quá `total`.
- Không có ID trùng **trong cùng page**.
- Tạo các Course object mới để không giữ alias của payload.

Adapter không tự quyết định page đã nằm ngoài phạm vi theo `total`; nó trả response đã parse. Store xử lý out-of-range vì Store sở hữu `filters.page` và quy tắc điều hướng.

### 6.2. Không nhầm HTTP response rỗng với Observable rỗng

```ts
// HTTP 200 body: { items: [], total: 0 }
// => Observable phát một giá trị CatalogPage rồi complete.

// RxJS EMPTY:
// => Observable complete mà không phát CatalogPage nào.
```

Với HttpClient chuẩn, GET thành công thường emit một response rồi complete. Nếu adapter thay bằng `EMPTY`, Store có thể kẹt `loading` vì không có success hay error. Trong lab, `CatalogApi.list` phải **phát một CatalogPage hoặc error**, tuyệt đối không tự trả `EMPTY` như cách “không có kết quả”. Khi cần xử lý nguồn adapter tùy biến có thể complete không emit, dùng `throwIfEmpty` ở inner pipeline và test riêng (mục 16).

### 6.3. HTTP 200 là thành công transport, chưa chắc dữ liệu đúng

Một response HTTP 200 nhưng có `{items:[{id:1}],total:1}` sẽ ném error validation. `catchError` ở Store đổi thành `phase='error'`. Không render một item có ID thiếu hoặc chủ đề không hợp lệ rồi coi đó là `ready`. Việc xác minh quyền truy cập thật vẫn thuộc backend — frontend lọc theo `level/topic` không thay thế authorization.

## 7. Store Signals + RxJS: một owner, một pipeline

Tệp `catalog.store.ts` (phần 1 — imports và state):

```ts
import {
  DestroyRef, Injectable, computed, inject, signal
} from '@angular/core';
import { takeUntilDestroyed } from
  '@angular/core/rxjs-interop';
import {
  Subject, catchError, map, of, switchMap, takeUntil
} from 'rxjs';

import {
  DEFAULT_FILTERS, INITIAL_RESULT, lastPage,
  normalizedQuery
} from './catalog.model';
import type {
  CatalogFilters, CatalogPage, CatalogResult,
  CourseSort, LevelFilter, LoadCommand,
  PageSize, TopicFilter
} from './catalog.model';
import {
  CatalogApi, catalogErrorMessage
} from './catalog.api';

type LoadOutcome =
  | {
      readonly type: 'success';
      readonly command: LoadCommand;
      readonly page: CatalogPage;
    }
  | {
      readonly type: 'failure';
      readonly command: LoadCommand;
      readonly message: string;
    };

@Injectable()
export class CatalogStore {
  private readonly api = inject(CatalogApi);
  private readonly destroyRef = inject(DestroyRef);

  private readonly writableFilters =
    signal<CatalogFilters>({ ...DEFAULT_FILTERS });
  readonly filters = this.writableFilters.asReadonly();

  private readonly writableResult =
    signal<CatalogResult>({ ...INITIAL_RESULT });
  readonly result = this.writableResult.asReadonly();

  private readonly requests$ = new Subject<LoadCommand>();
  private readonly stop$ = new Subject<void>();
  private nextRequestId = 0;
  private started = false;

  readonly isLoading = computed(
    () => this.result().phase === 'loading'
  );

  readonly pageCount = computed<number | null>(() => {
    const result = this.result();
    if (result.phase !== 'ready' &&
        result.phase !== 'empty') return null;
    return lastPage(result.total, this.filters().pageSize);
  });

  readonly canPrevious = computed(() =>
    this.pageCount() !== null && this.filters().page > 1
  );

  readonly canNext = computed(() =>
    this.result().phase === 'ready' &&
    this.pageCount() !== null &&
    this.filters().page < this.pageCount()!
  );

  readonly canRetry = computed(() => {
    const phase = this.result().phase;
    return phase === 'error' ||
      phase === 'cancelled' ||
      phase === 'ready' ||
      phase === 'empty';
  });

  readonly rangeLabel = computed(() => {
    const state = this.result();
    if (state.phase !== 'ready') return '';

    const filters = this.filters();
    const first = (filters.page - 1) * filters.pageSize + 1;
    const last = first + state.items.length - 1;
    return String(first) + '–' + String(last) +
      ' / ' + String(state.total);
  });

  constructor() {
    this.requests$.pipe(
      switchMap(command =>
        this.api.list(command).pipe(
          map((page): LoadOutcome => ({
            type: 'success',
            command,
            page
          })),
          catchError(error => of<LoadOutcome>({
            type: 'failure',
            command,
            message: catalogErrorMessage(error)
          })),
          takeUntil(this.stop$)
        )
      ),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(outcome => this.accept(outcome));
  }

  // Các methods start(), load(), accept() và filter/page
  // được thêm ngay bên dưới vào cùng class này.
}
```

**Lưu ý cách ghép snippet:** `catalog.store.ts` sẽ chứa **một** class `CatalogStore`. Đoạn trên là phần đầu của class. Các methods ở mục 8–9 cần đặt **bên trong class**, thay chú thích cuối trước dấu đóng `}`. Không tạo ba class `CatalogStore` trùng tên khi làm lab.

### 7.1. Vì sao `catchError` và `takeUntil` ở inner?

`switchMap` hủy subscription GET A khi command B đến, rồi subscribe GET B. `catchError` nằm **trong observable của từng request**: lỗi A trở thành một `LoadOutcome` failure, outer `requests$` vẫn lắng nghe các command sau. `takeUntil(stop$)` cũng nằm trong inner: Cancel dừng request hiện tại, không complete `requests$`, do đó Retry vẫn gửi HTTP.

Nếu gắn `takeUntil(stop$)` **ngoài** `switchMap`, một lần Cancel có thể hủy **cả pipeline** và Retry về sau không hoạt động. Nếu `catchError` nằm ngoài toàn `requests$.pipe(...)` rồi trả một giá trị kết thúc, lần GET tiếp theo có thể không được xử lý.

### 7.2. Vì sao vẫn cần request ID khi đã có `switchMap`?

Cancellation phía RxJS không đồng nghĩa task ngoài RxJS đã ngừng. Một Promise/SDK callback hoặc một action từ service khác có thể đưa result cũ tới Store. `requestId` là hợp đồng tiếp nhận ở ranh giới state: chỉ response có ID trùng `activeRequestId` và đúng request snapshot mới được commit. Trong lab, không có đường dispatch external result ngoài pipeline, nhưng guard vẫn giữ thiết kế an toàn và dễ mở rộng.

### 7.3. Owner của Store và HTTP

`@Injectable()` không khai báo `providedIn:'root'` cho CatalogStore. Trang catalogue sẽ khai báo `providers:[CatalogStore]` ở component; `DestroyRef` của Store thuộc lifetime injector đó, giúp `takeUntilDestroyed` unsubscribe requests khi component bị destroy. `CatalogApi` có thể là root vì nó **stateless**; client-side filter/result nằm ở component-scoped CatalogStore.

Nếu chuyển Store sang root scope, việc rời route **không tự destroy** Store; phải có policy Cancel/clear gắn với route/user context hoặc chủ sở hữu khác. Không dựa vào một component phụ destroy để hủy request đang được chia sẻ bởi component khác.

## 8. Viết các command cho filter, phân trang và Retry

Các methods sau **đặt bên trong `CatalogStore`** của mục 7. Chúng cùng dùng `writableFilters`, `writableResult`, `requests$` và `stop$` đã khai báo. Đây là phần 2 của **cùng một file `catalog.store.ts`**, không phải một class thứ hai.

### 8.1. Bắt đầu, tải lại và Cancel

```ts
// Methods bên trong CatalogStore:

start(): void {
  // Angular component gọi một lần khi mount.
  if (this.started) return;
  this.reload();
}

reload(): void {
  // Retry và Refresh cùng query vẫn là một command mới.
  this.started = true;
  const filters = this.writableFilters();
  const command: LoadCommand = {
    ...filters,
    id: ++this.nextRequestId
  };

  // Đặt loading trước khi Subject phát command.
  // Không giữ items cũ dưới nhãn filter mới.
  this.writableResult.set({
    phase: 'loading',
    items: [],
    total: 0,
    error: null,
    activeRequestId: command.id
  });

  this.requests$.next(command);
}

retry(): void {
  if (!this.canRetry()) return;
  this.reload();
}

cancel(): void {
  const current = this.writableResult();
  if (current.phase !== 'loading') return;

  // Khóa result acceptance trước khi dừng Observable.
  this.writableResult.set({
    phase: 'cancelled',
    items: [],
    total: 0,
    error: null,
    activeRequestId: null
  });
  this.stop$.next();
}
```

**Tại sao `reload` không gọi `setQuery(currentQuery)`?** Vì `setQuery` là lệnh **thay đổi state** và có no-op khi query không đổi. `retry/reload` lại là **event**: phải tạo HTTP mới dù query, page và pageSize đều giống hệt.

**Tại sao không gọi `stop$.complete()` trong `cancel`?** `stop$` là notifier sống theo Store. `stop$.next()` chỉ báo hủy các inner subscriptions hiện tại; sau Cancel, Store vẫn cần gửi GET mới. Việc complete `stop$` không phù hợp với yêu cầu tái sử dụng notifier (và có thể gây hiểu nhầm khi code refactor).

### 8.2. Cập nhật query: trim, reset page, no-op có chủ đích

```ts
setQuery(rawQuery: string): void {
  const query = normalizedQuery(rawQuery);
  const current = this.writableFilters();
  if (current.query === query) return;

  this.writableFilters.set({
    ...current,
    query,
    page: 1
  });
  this.reload();
}
```

Khi người dùng chỉ thêm khoảng trắng đầu/cuối, `normalizedQuery` có thể vẫn bằng query hiện tại. Lab chọn bỏ lệnh typing tương đương để tránh request thừa. Nhưng nút **Thử lại** vẫn gọi `retry()`, **không** chạy qua `setQuery` nên không bị no-op.

### 8.3. Đổi level, topic và sort

```ts
setLevel(level: LevelFilter): void {
  const current = this.writableFilters();
  if (current.level === level) return;

  this.writableFilters.set({
    ...current,
    level,
    page: 1
  });
  this.reload();
}

setTopic(topic: TopicFilter): void {
  const current = this.writableFilters();
  if (current.topic === topic) return;

  this.writableFilters.set({
    ...current,
    topic,
    page: 1
  });
  this.reload();
}

setSort(sort: CourseSort): void {
  const current = this.writableFilters();
  if (current.sort === sort) return;

  this.writableFilters.set({
    ...current,
    sort,
    page: 1
  });
  this.reload();
}
```

**Vì sao đổi sort cũng reset page?** Thứ tự toàn bộ danh sách có thể thay đổi nên trang 4 cũ không còn mang cùng tập item. Lab quy định thay điều kiện lọc, sort hoặc pageSize đều quay về trang 1. Một sản phẩm có thể chọn “giữ trang nếu còn hợp lệ” khi chỉ đổi sort, nhưng phải ghi rõ và test riêng — không tự đổi policy khi đang triển khai.

### 8.4. Kích thước trang và điều hướng

```ts
setPageSize(pageSize: PageSize): void {
  if (![5, 10, 20].includes(pageSize)) return;
  const current = this.writableFilters();
  if (current.pageSize === pageSize) return;

  this.writableFilters.set({
    ...current,
    pageSize,
    page: 1
  });
  this.reload();
}

goToPage(page: number): void {
  if (!Number.isSafeInteger(page) || page < 1) return;

  const currentResult = this.writableResult();
  const currentFilters = this.writableFilters();
  const isLoaded =
    currentResult.phase === 'ready' ||
    currentResult.phase === 'empty';

  // Không cho chuyển trang khi chưa có total đáng tin cậy.
  if (!isLoaded) return;

  const maximum = lastPage(
    currentResult.total,
    currentFilters.pageSize
  );
  if (page > maximum ||
      page === currentFilters.page) return;

  this.writableFilters.set({
    ...currentFilters,
    page
  });
  this.reload();
}

nextPage(): void {
  if (!this.canNext()) return;
  this.goToPage(this.writableFilters().page + 1);
}

previousPage(): void {
  if (!this.canPrevious()) return;
  this.goToPage(this.writableFilters().page - 1);
}
```

Điểm cần lưu ý:

- Chỉ có `total` của response thành công mới cung cấp giới hạn điều hướng.
- Khi đang tải trang 2, `pageCount()===null` vì lab đang clear-on-load; điều hướng bị vô hiệu hóa để tránh request burst không có policy rõ.
- `goToPage(0)`, `goToPage(1.5)`, `goToPage(NaN)` hoặc vượt `maximum` phải là no-op, không gọi API.
- Không dùng `Math.max(1, Math.min(...))` để âm thầm chuyển một click không hợp lệ thành một request khác; điều đó có thể khó hiểu và làm tăng request. **Chỉ auto-clamp** khi **server mới trả total giảm** (mục 9).

### 8.5. Reset bộ lọc

```ts
resetFilters(): void {
  this.writableFilters.set({ ...DEFAULT_FILTERS });
  this.reload();
}
```

Lab định nghĩa nút **Đặt lại bộ lọc** vừa reset về mặc định, vừa **tải lại trang 1**, kể cả khi đang ở mặc định (nó cũng là một ý định refresh). Nếu UI chỉ muốn reset form mà không tải, hãy thiết kế command khác rõ nghĩa. Với component dùng `FormControl`, cần đồng bộ ô text về rỗng **không phát thêm lệnh typing bị debounce** — sẽ làm ở mục 10.

## 9. Nhận HTTP outcome và tự xử lý trang ngoài phạm vi

Method `accept` sau cũng nằm **trong cùng class `CatalogStore`**:

```ts
private matchesCurrentFilters(command: LoadCommand): boolean {
  const current = this.writableFilters();

  return current.query === command.query &&
    current.level === command.level &&
    current.topic === command.topic &&
    current.sort === command.sort &&
    current.page === command.page &&
    current.pageSize === command.pageSize;
}

private accept(outcome: LoadOutcome): void {
  const current = this.writableResult();
  const command = outcome.command;

  // Kết quả cũ, đã hủy hoặc thuộc bộ lọc khác:
  // tuyệt đối không được commit.
  if (current.phase !== 'loading' ||
      current.activeRequestId !== command.id ||
      !this.matchesCurrentFilters(command)) {
    return;
  }

  if (outcome.type === 'failure') {
    this.writableResult.set({
      phase: 'error',
      items: [],
      total: 0,
      error: outcome.message,
      activeRequestId: null
    });
    return;
  }

  const page = outcome.page;
  const maximum = lastPage(page.total, command.pageSize);

  if (command.page > maximum) {
    // Xóa dữ liệu có thể khiến trang hiện hành vượt phạm vi.
    this.writableFilters.update(filters => ({
      ...filters,
      page: maximum
    }));

    // Request ID mới; không commit page out-of-range.
    this.reload();
    return;
  }

  if (page.total > 0 && page.items.length === 0) {
    // API nói có dữ liệu nhưng trang trong phạm vi lại rỗng.
    this.writableResult.set({
      phase: 'error',
      items: [],
      total: 0,
      error: 'Dữ liệu phân trang không nhất quán.',
      activeRequestId: null
    });
    return;
  }

  this.writableResult.set({
    phase: page.total === 0 ? 'empty' : 'ready',
    items: page.items,
    total: page.total,
    error: null,
    activeRequestId: null
  });
}
```

### 9.1. Vì sao phải kiểm cả ID và bộ lọc?

`requestId` là token monotonic trong một Store instance, đủ để chống ghi đè theo mỗi GET nếu không có bug cấp token. Kiểm **thêm snapshot filters** giúp phát hiện code ngoài Store vô tình đổi filter mà quên phát lệnh tải, hoặc sau này có adapter tạo result không qua pipeline. Ngược lại, chỉ kiểm query string mà không kiểm ID **sẽ nhận nhầm** hai GET có cùng query sau Retry.

Tính nhất quán này thuộc **một Store theo component/route**. Nếu đưa dữ liệu theo user/tenant vào root Store, phải thêm **context key/session epoch** và reset khi auth đổi; không được tưởng `requestId=1` là duy nhất toàn ứng dụng qua nhiều lần mount hoặc nhiều account.

### 9.2. Tại sao không `finalize(() => phase='idle')`?

Giả sử GET A đang pending, GET B mới đến. Một pipeline lỗi thường gặp:

```ts
// ANTI-PATTERN: cleanup A ghi đè loading của B.
commands$.pipe(
  tap(() => setPhase('loading')),
  switchMap(command =>
    api.list(command).pipe(
      finalize(() => setPhase('idle'))
    )
  )
);
```

Khi B tới, `tap` có thể đặt loading trước, `switchMap` unsubscribe A, rồi `finalize(A)` đặt idle mặc dù B đang chờ. Trong lab, phase được cập nhật **đúng tại command** và **khi outcome hợp lệ**; teardown của request cũ không được ghi state của request mới.

### 9.3. Khi server giảm total làm trang hiện tại không tồn tại

```text
Trước:
  page=4, pageSize=5, total=18 => 4 trang.

GET page=4:
  response {items:[], total:12} => lastPage=3.

Store:
  page -> 3
  requestId -> mới
  phase -> loading

GET page=3:
  response {items:[C-11, C-12], total:12}
  => ready, page=3, total=12, pageCount=3.
```

Tự clamp dựa trên `total` **không phải vòng lặp vô hạn** nếu backend tuân thủ hợp đồng: sau khi về `lastPage`, response hợp lệ có ít nhất một item khi `total>0`. Nếu backend trả `items=[]` trên một page vẫn nằm trong phạm vi, lab chuyển `error` thay vì cứ thử lùi trang 2, trang 1 không có giới hạn.

### 9.4. Race giữa retry, filter và page

```text
T0: GET A q=angular, page=1, id=11
T1: user chọn level=advanced
    -> filters mới, page=1, GET B id=12
    -> A unsubscribed
T2: user bấm Retry khi B đang loading
    -> nút Retry disabled, không có GET C
T3: GET B trả 503 -> error
T4: user bấm Retry
    -> GET C q=angular, level=advanced, id=13
T5: GET C trả thành công -> ready
```

Retry khi đang loading được **disable** theo policy lab. Nếu sản phẩm muốn “Refresh khi đang loading” hủy request hiện tại và tải lại ngay, cần command khác hoặc thay `canRetry`; không thêm implicit behavior ngoài acceptance criteria.

## 10. Standalone component: Signal filters, Reactive Forms và phân trang

Tệp `catalog.component.ts`:

```ts
import {
  ChangeDetectionStrategy, Component, OnInit, inject
} from '@angular/core';
import {
  FormControl, ReactiveFormsModule
} from '@angular/forms';
import { takeUntilDestroyed } from
  '@angular/core/rxjs-interop';
import {
  Subject, map, switchMap, takeUntil, timer
} from 'rxjs';

import { CatalogStore } from './catalog.store';
import type {
  CourseSort, LevelFilter, PageSize, TopicFilter
} from './catalog.model';

@Component({
  selector: 'app-course-catalog',
  standalone: true,
  imports: [ReactiveFormsModule],
  providers: [CatalogStore],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <main>
      <h1>Danh mục khóa học</h1>

      <fieldset>
        <legend>Bộ lọc</legend>

        <label for="course-query">Từ khóa</label>
        <input id="course-query"
               [formControl]="queryControl"
               autocomplete="off" />

        <label for="level-select">Trình độ</label>
        <select id="level-select"
                [value]="store.filters().level"
                (change)="onLevel($event)">
          <option value="all">Tất cả</option>
          <option value="beginner">Cơ bản</option>
          <option value="intermediate">Trung cấp</option>
          <option value="advanced">Nâng cao</option>
        </select>

        <label for="topic-select">Chủ đề</label>
        <select id="topic-select"
                [value]="store.filters().topic"
                (change)="onTopic($event)">
          <option value="all">Tất cả</option>
          <option value="angular">Angular</option>
          <option value="rxjs">RxJS</option>
          <option value="ngrx">NgRx</option>
        </select>

        <label for="sort-select">Sắp xếp</label>
        <select id="sort-select"
                [value]="store.filters().sort"
                (change)="onSort($event)">
          <option value="newest">Mới nhất</option>
          <option value="title">Tên A–Z</option>
        </select>

        <label for="size-select">Kích thước trang</label>
        <select id="size-select"
                [value]="store.filters().pageSize"
                (change)="onPageSize($event)">
          <option [value]="5">5</option>
          <option [value]="10">10</option>
          <option [value]="20">20</option>
        </select>

        <button type="button"
                (click)="onReset()">
          Đặt lại bộ lọc
        </button>
      </fieldset>

      <section aria-label="Kết quả tìm kiếm">
        @switch (store.result().phase) {
          @case ('idle') {
            <p>Chưa tải danh sách.</p>
          }
          @case ('loading') {
            <p role="status">
              Đang tải trang {{ store.filters().page }}...
            </p>
          }
          @case ('ready') {
            <p role="status">
              {{ store.rangeLabel() }} khóa học
            </p>
            <ul>
              @for (course of store.result().items;
                    track course.id) {
                <li>
                  <strong>{{ course.title }}</strong>
                  <span>
                    {{ course.level }} · {{ course.topic }}
                  </span>
                </li>
              }
            </ul>
          }
          @case ('empty') {
            <p>Không có khóa học phù hợp.</p>
          }
          @case ('error') {
            <p role="alert">
              {{ store.result().error }}
            </p>
          }
          @case ('cancelled') {
            <p>Đã hủy yêu cầu.</p>
          }
        }
      </section>

      <nav aria-label="Phân trang">
        @if (store.pageCount() !== null) {
          <p>
            Trang {{ store.filters().page }} /
            {{ store.pageCount() }}
          </p>
        }
        <button type="button"
                (click)="store.previousPage()"
                [disabled]="!store.canPrevious()">
          Trang trước
        </button>
        <button type="button"
                (click)="store.nextPage()"
                [disabled]="!store.canNext()">
          Trang sau
        </button>
      </nav>

      <div>
        <button type="button"
                (click)="store.cancel()"
                [disabled]="!store.isLoading()">
          Hủy
        </button>
        <button type="button"
                (click)="store.retry()"
                [disabled]="!store.canRetry()">
          Thử lại / Làm mới
        </button>
      </div>
    </main>
  `
})
export class CatalogComponent implements OnInit {
  readonly store = inject(CatalogStore);
  readonly queryControl =
    new FormControl('', { nonNullable: true });
  private readonly resetTyping$ = new Subject<void>();

  constructor() {
    this.queryControl.valueChanges.pipe(
      // Tương đương debounce typing 250 ms, nhưng còn cho
      // phép Hủy một text đang đợi khi người dùng Reset.
      switchMap(text => timer(250).pipe(
        map(() => text),
        takeUntil(this.resetTyping$)
      )),
      takeUntilDestroyed()
    ).subscribe(text => this.store.setQuery(text));
  }

  ngOnInit(): void {
    this.store.start();
  }

  onLevel(event: Event): void {
    const value = (event.target as HTMLSelectElement).value;
    if (value === 'all' ||
        value === 'beginner' ||
        value === 'intermediate' ||
        value === 'advanced') {
      this.store.setLevel(value as LevelFilter);
    }
  }

  onTopic(event: Event): void {
    const value = (event.target as HTMLSelectElement).value;
    if (value === 'all' || value === 'angular' ||
        value === 'rxjs' || value === 'ngrx') {
      this.store.setTopic(value as TopicFilter);
    }
  }

  onSort(event: Event): void {
    const value = (event.target as HTMLSelectElement).value;
    if (value === 'newest' || value === 'title') {
      this.store.setSort(value as CourseSort);
    }
  }

  onPageSize(event: Event): void {
    const value = Number(
      (event.target as HTMLSelectElement).value
    );
    if (value === 5 || value === 10 || value === 20) {
      this.store.setPageSize(value as PageSize);
    }
  }

  onReset(): void {
    // Dừng cả typing event ĐÃ ĐƯỢC PHÁT nhưng chưa hết
    // debounce; emitEvent:false một mình không đủ.
    this.resetTyping$.next();
    this.queryControl.setValue('', { emitEvent: false });
    this.store.resetFilters();
  }
}
```

### 10.1. Vì sao chọn `FormControl` cho typing, Signal cho state?

`FormControl.valueChanges` là **luồng sự kiện nhập liệu** và thích hợp cho debounce 250 ms. Lab dùng `switchMap(text => timer(250)... )` để có cơ chế hủy một text đang đợi qua `resetTyping$`; trong tình huống thông thường, nó có tác dụng tương đương `debounceTime(250)` đối với typing, nhưng có **cổng Reset riêng**. `CatalogStore.filters` là **trạng thái canonical** sau khi normalize và chấp nhận command. Trong 250 ms trước debounce, text người dùng đang gõ có thể khác `filters().query`; đó là hệ quả được chấp nhận trong lab.

Các select filters và page buttons cập nhật Signal **ngay**, không đi qua debounce, tránh cảm giác giao diện bị trì hoãn. Khi reset, cần **cả** `resetTyping$.next()` (cancel text đang chờ timer) **và** `setValue(...,{emitEvent:false})` (không tạo emission rỗng mới); nếu chỉ gọi `setValue` với `emitEvent:false`, một text đã vào debounce trước đó vẫn có thể phát muộn và ghi đè reset.

**Tình huống cần chú ý:** nếu người dùng đang có text chưa debounce rồi click chọn level, request level mới có thể dùng query canonical **trước lần nhập gần nhất**. Lab có chính sách mặc định là **typing và select events là các commands độc lập**. Khi sản phẩm yêu cầu “click filter phải áp cả text đang hiện trong input ngay”, cần flush/sync input trong handler trước khi đổi filter và tránh duplicate emission bằng một coordinator riêng. Mục 17 sẽ trình bày biến thể và test. Đây là khác biệt về **hợp đồng UX**, không phải bug của Signals.

### 10.2. Vì sao dùng OnPush?

Store công bố `filters/result/pageCount/canNext` là Signals; component OnPush đọc chúng trong template. Khi Store ghi Signal mới, Angular có dependency để cập nhật view. Không cần gọi `ChangeDetectorRef.detectChanges()` từ Store để “ép render”.

Không mutate `store.filters().page` trực tiếp; `asReadonly()` chỉ chặn setter của Signal, không deep-freeze object. Các command methods tạo object state mới và giữ ownership.

### 10.3. Provider scope và cleanup

`providers:[CatalogStore]` làm mỗi instance component có một Store. Store inject `DestroyRef` và dùng `takeUntilDestroyed` trên subscription `requests$`. Khi component bị destroy, outer subscription unsubscribe, inner GET đang pending bị teardown; một component ở route khác không bị hủy nhầm request do có Store riêng.

Nếu cố ý chia sẻ trạng thái giữa nhiều route, hãy chuyển Store sang một owner cao hơn và định nghĩa riêng khi nào Cancel/clear. **Không suy rằng root service tự giải phóng GET chỉ vì một view biến mất.**

### 10.4. Application providers

Tệp `app.config.ts` cho ứng dụng standalone:

```ts
import type { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient()
  ]
};
```

Store được provide ở component. `CatalogApi` tự inject HttpClient từ parent injector. Test sẽ thêm `provideHttpClientTesting()` **sau** `provideHttpClient()` để thay backend thực bằng backend kiểm thử.

## 11. Đọc luồng hành vi qua từng mốc thời gian

### 11.1. Từ tải đầu đến đổi bộ lọc

```text
T0 component mount
   -> store.start()
   -> filters = {q:'',level:'all',topic:'all',sort:'newest',page:1,pageSize:10}
   -> result phase=loading; GET #1

T1 HTTP 200 items:[C-101,...], total:23
   -> result phase=ready; pageCount=3
   -> Next enabled; Previous disabled

T2 click Next
   -> page=2; result phase=loading; GET #2 (page=2)

T3 chọn level=advanced trước khi GET #2 trả
   -> page=1; GET #2 unsubscribed
   -> GET #3 (level=advanced,page=1)

T4 GET #3 trả {items:[],total:0}
   -> result phase=empty; pageCount=1
   -> Next/Previous disabled
```

Không có bước nào dùng `courses.slice((page-1)*size,...)` ở client. Page 2 nhận dữ liệu trực tiếp từ GET page 2.

### 11.2. HTTP lỗi rồi Retry

```text
T0 GET #4 q=angular, page=1 đang pending
T1 HTTP 503 -> phase=error, activeRequestId=null
T2 người dùng click Thử lại
   -> GET #5 cùng params, id mới
   -> phase=loading, error=null
T3 HTTP 200 -> ready/empty
```

Nếu có `distinctUntilChanged` trên request commands theo query, GET #5 có thể bị bỏ. Lab chỉ dùng dedupe cho **typing events**, không dedupe request events.

### 11.3. Cancel trong lúc GET còn pending

```text
T0 GET A pending, result phase=loading, activeId=10
T1 Cancel:
   - set result phase=cancelled, activeId=null
   - stop$.next()
   - HTTP A.unsubscribe => TestRequest.cancelled=true
T2 Retry:
   - id=11, cùng filters
   - HTTP B mới, phase=loading
T3 HTTP B success => ready
```

Cancel ở client **không chứng minh server đã dừng xử lý GET**; nó chứng minh subscription phía client được hủy. Nếu request là POST/PATCH, việc unsubscribe càng không đồng nghĩa rollback transaction.

### 11.4. Lỗi có thể làm “hỏng” nhiều thành phần nếu không tách state

Một state dùng `items:Course[]` mà không có `phase` sẽ không phân biệt được:

```text
items=[] vì chưa tải
items=[] vì đang tải
items=[] vì server có total=0
items=[] vì HTTP 503
items=[] vì người dùng hủy
```

Lab dùng `phase` và `error`, do đó UI có thể thông báo đúng và có chính sách Retry rõ ràng. Một array rỗng không phải một state machine.

## 12. TestBed: kiểm Store + HTTP tại ranh giới thực

Không chỉ spy xem `CatalogApi.list` đã được gọi bao nhiêu lần. Khi điều kiện quan trọng là **hủy GET và truyền đúng query params**, `HttpTestingController` giúp quan sát chính request từ Angular HttpClient. Đây là **HTTP testing backend**, không truy cập mạng thật.

Tệp `catalog.store.spec.ts`:

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { CatalogStore } from './catalog.store';
import type {
  CatalogFilters, Course, CourseLevel, CourseTopic
} from './catalog.model';

function course(
  id: string,
  title = 'Khóa học minh họa',
  level: CourseLevel = 'beginner',
  topic: CourseTopic = 'angular'
): Course {
  return { id, title, level, topic };
}

describe('CatalogStore HTTP integration contract', () => {
  let store: CatalogStore;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        CatalogStore,
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
    store = TestBed.inject(CatalogStore);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    // Chỉ tránh coi cancelled GET là outstanding.
    // Các test cần hủy vẫn phải assert request.cancelled.
    http.verify({ ignoreCancelled: true });
  });

  function expectGet(
    overrides: Partial<CatalogFilters> = {}
  ) {
    const expected: CatalogFilters = {
      ...store.filters(),
      ...overrides
    };

    return http.expectOne(req =>
      req.method === 'GET' &&
      req.url === '/api/courses' &&
      req.params.get('q') === expected.query &&
      req.params.get('level') === expected.level &&
      req.params.get('topic') === expected.topic &&
      req.params.get('sort') === expected.sort &&
      req.params.get('page') === String(expected.page) &&
      req.params.get('pageSize') === String(expected.pageSize)
    );
  }

  function expectNoCatalogGet(): void {
    http.expectNone(req =>
      req.method === 'GET' &&
      req.url === '/api/courses'
    );
  }

  // Các it trong mục 12 và 13 đặt bên trong describe này.
});
```

**Cách dùng snippet:** Các `it` sau đặt **bên trong `describe` trên** để dùng `store`, `http`, `expectGet` và `course`. Chúng minh họa một suite liên tục, không copy từng `it` ra ngoài mà quên helper.

`provideHttpClient()` phải đứng **trước** `provideHttpClientTesting()`. `expectOne` thất bại nếu có 0 hoặc nhiều hơn 1 request khớp: nhờ đó phát hiện duplicate GET. Đừng chỉ match URL string trần khi API có query params; predicate dùng `req.url` và `req.params` tránh sai khác về thứ tự query string.

### 12.1. A1–A2: lần tải đầu, loading, ready và total từ server

```ts
it('start() gửi đúng GET trang 1, loading trước response', () => {
  expect(store.result().phase).toBe('idle');
  expect(store.filters().page).toBe(1);

  store.start();

  expect(store.result().phase).toBe('loading');
  expect(store.result().activeRequestId).not.toBeNull();
  expect(store.pageCount()).toBeNull();
  expect(store.canNext()).toBeFalse();

  const request = expectGet();
  expect(request.cancelled).toBeFalse();
  request.flush({
    items: [
      course('C-101', 'Angular Signals'),
      course('C-102', 'RxJS cơ bản')
    ],
    total: 23
  });

  expect(store.result().phase).toBe('ready');
  expect(store.result().items.map(item => item.id))
    .toEqual(['C-101', 'C-102']);
  expect(store.result().total).toBe(23);
  expect(store.result().error).toBeNull();
  expect(store.result().activeRequestId).toBeNull();
  expect(store.pageCount()).toBe(3);
  expect(store.rangeLabel()).toBe('1–2 / 23');
  expect(store.canPrevious()).toBeFalse();
  expect(store.canNext()).toBeTrue();

  // Lặp start không tự tạo HTTP thứ hai.
  store.start();
  expectNoCatalogGet();
});
```

**Lưu ý:** Response chỉ có hai item nhưng `total=23` vẫn báo 3 trang. Chính sách lab cho phép page chưa đầy. Nếu backend bắt buộc page đầy trừ trang cuối, thêm validation/test theo contract thực; không dùng `items.length` để đo total.

### 12.2. A3: HTTP 200 không có dữ liệu

```ts
it('200 {items:[],total:0} là empty, không phải error', () => {
  store.start();
  expectGet().flush({ items: [], total: 0 });

  expect(store.result().phase).toBe('empty');
  expect(store.result().items).toEqual([]);
  expect(store.result().total).toBe(0);
  expect(store.result().error).toBeNull();
  expect(store.result().activeRequestId).toBeNull();
  expect(store.pageCount()).toBe(1);
  expect(store.canNext()).toBeFalse();
  expect(store.canPrevious()).toBeFalse();
});
```

Đừng dùng `if(items.length===0) showError()` trong template. `empty` là một kết quả HTTP **thành công**, với thông báo người dùng khác `error`.

### 12.3. A5–A7: Next/Previous và giới hạn trang

```ts
it('điều hướng chỉ khi loaded và nằm trong giới hạn', () => {
  store.start();
  const initial = expectGet();

  // Đang loading: không có total để chuyển trang.
  store.nextPage();
  store.previousPage();
  expect(store.filters().page).toBe(1);
  expectNoCatalogGet();

  initial.flush({ items: [course('C-101')], total: 23 });

  // Trang 1: Previous không làm gì.
  store.previousPage();
  store.goToPage(0);
  store.goToPage(1.5);
  store.goToPage(999);
  expect(store.filters().page).toBe(1);
  expectNoCatalogGet();

  store.nextPage();
  expect(store.filters().page).toBe(2);
  expect(store.result().phase).toBe('loading');
  expectGet({ page: 2 }).flush({
    items: [course('C-201')],
    total: 23
  });

  expect(store.result().phase).toBe('ready');
  expect(store.canPrevious()).toBeTrue();
  expect(store.canNext()).toBeTrue();

  store.nextPage();
  expectGet({ page: 3 }).flush({
    items: [course('C-301')],
    total: 23
  });

  expect(store.filters().page).toBe(3);
  expect(store.canNext()).toBeFalse();
  store.nextPage();
  expectNoCatalogGet();

  store.previousPage();
  expect(store.filters().page).toBe(2);
  expectGet({ page: 2 }).flush({
    items: [course('C-201')],
    total: 23
  });
});
```

Nếu code `nextPage()` tăng trang ngay khi đang loading, có thể tạo nhiều request nối tiếp khi người dùng click nhanh. Lab cấm điều hướng lúc loading. Có thể thiết kế UX khác cho “đi ngay tới trang N” trong khi đang tải, nhưng phải có policy rõ và test theo latest-wins.

### 12.4. A4: filter thay đổi khi GET page 2 còn pending

```ts
it('đổi level reset page 1 và hủy GET trang cũ', () => {
  store.start();
  expectGet().flush({
    items: [course('C-101')],
    total: 42
  });

  store.goToPage(2);
  const pendingPage2 = expectGet({ page: 2 });
  expect(pendingPage2.cancelled).toBeFalse();

  store.setLevel('advanced');

  expect(pendingPage2.cancelled).toBeTrue();
  expect(store.filters().page).toBe(1);
  expect(store.filters().level).toBe('advanced');
  expect(store.result().phase).toBe('loading');
  expect(store.result().items).toEqual([]);

  const newGet = expectGet({
    page: 1,
    level: 'advanced'
  });
  newGet.flush({
    items: [course(
      'C-401', 'Angular nâng cao', 'advanced'
    )],
    total: 1
  });

  expect(store.result().phase).toBe('ready');
  expect(store.result().items[0].id).toBe('C-401');
  expect(store.pageCount()).toBe(1);
});
```

**Bằng chứng cần có:** `pendingPage2.cancelled===true` chứng minh HTTP A đã unsubscribe; `filters.page===1` và body kết quả mới chứng minh filter và trang mới được áp dụng. Chỉ assert cuối cùng có item C-401 có thể bỏ sót một GET trang 2 vẫn đang chạy gây lãng phí.

### 12.5. Các điều kiện lọc khác cũng reset trang 1

```ts
it('topic, sort và pageSize tạo GET đúng params và page=1', () => {
  store.start();
  expectGet().flush({
    items: [course('C-101')],
    total: 40
  });

  store.goToPage(3);
  const oldGet = expectGet({ page: 3 });

  store.setTopic('ngrx');
  expect(oldGet.cancelled).toBeTrue();
  expect(store.filters().page).toBe(1);
  const ngrxGet = expectGet({ topic: 'ngrx', page: 1 });

  store.setSort('title');
  expect(ngrxGet.cancelled).toBeTrue();
  expect(store.filters().sort).toBe('title');
  const titleGet = expectGet({
    topic: 'ngrx', sort: 'title', page: 1
  });

  store.setPageSize(5);
  expect(titleGet.cancelled).toBeTrue();
  expect(store.filters().pageSize).toBe(5);
  const sizeGet = expectGet({
    topic: 'ngrx',
    sort: 'title',
    page: 1,
    pageSize: 5
  });

  sizeGet.flush({
    items: [course('C-501', 'NgRx Store', 'beginner', 'ngrx')],
    total: 12
  });
  expect(store.pageCount()).toBe(3);
  expect(store.result().phase).toBe('ready');
});
```

Các commands hoạt động ngay, không debounce từng select click. Chỉ typing mới có timer. Nếu chọn nhiều filters liên tiếp trong cùng event turn, lab vẫn gửi các GET nối tiếp và `switchMap` hủy cái cũ; tối ưu batching/coalescing commands là mở rộng riêng.

### 12.6. Query normalize, no-op và Retry cùng query

```ts
it('trim query, không lặp command giống hệt, Retry vẫn tải', () => {
  store.start();
  const initial = expectGet();

  store.setQuery('  angular   ');
  expect(initial.cancelled).toBeTrue();
  expect(store.filters().query).toBe('angular');
  expect(store.filters().page).toBe(1);
  const request = expectGet({ query: 'angular' });

  // Text tương đương chỉ khác khoảng trắng -> no-op.
  store.setQuery('angular ');
  expectNoCatalogGet();

  request.flush({
    items: [course('C-101')],
    total: 1
  });

  expect(store.result().phase).toBe('ready');
  store.retry(); // Intent mới, cùng điều kiện.

  expect(store.result().phase).toBe('loading');
  expectGet({ query: 'angular' }).flush({
    items: [course('C-102')],
    total: 1
  });

  expect(store.result().phase).toBe('ready');
  expect(store.result().items[0].id).toBe('C-102');
});
```

Lệnh `setQuery('angular ')` không tạo GET thừa theo policy normalize. Nhưng `retry()` tạo request ID mới và GET mới, bảo vệ thao tác làm mới cache/response sau lỗi hoặc thay đổi dữ liệu server.

## 13. HTTP error, cancellation, dữ liệu không hợp lệ và auto-clamp

Các `it` dưới vẫn thuộc `describe('CatalogStore HTTP integration contract')` của mục 12.

### 13.1. HTTP 503 rồi Retry không giết pipeline

```ts
it('503 -> error -> Retry cùng params -> ready', () => {
  store.start();
  expectGet().flush(
    { message: 'internal stack trace - secret' },
    {
      status: 503,
      statusText: 'Service Unavailable'
    }
  );

  expect(store.result().phase).toBe('error');
  expect(store.result().error).toBe('Máy chủ đang gặp sự cố.');
  expect(store.result().error).not.toContain('secret');
  expect(store.result().items).toEqual([]);
  expect(store.result().activeRequestId).toBeNull();
  expect(store.canRetry()).toBeTrue();

  store.retry();
  expect(store.result().phase).toBe('loading');
  expect(store.result().error).toBeNull();

  expectGet().flush({
    items: [course('C-101')],
    total: 1
  });
  expect(store.result().phase).toBe('ready');
  expect(store.result().error).toBeNull();
});
```

Nếu `catchError` được đặt ngoài `requests$` theo cách làm outer stream complete, trạng thái có thể vào `loading` lần Retry nhưng **không có GET mới**. `expectGet()` của request Retry sẽ fail, phát hiện đúng sự cố thay vì chỉ assert reducer/state setter.

### 13.2. Lỗi mạng status 0 và recovery

```ts
it('network error không biến thành empty, có thể tải lại', () => {
  store.start();
  expectGet().error(new ProgressEvent('network error'));

  expect(store.result().phase).toBe('error');
  expect(store.result().error)
    .toBe('Không kết nối được đến máy chủ.');

  store.retry();
  expectGet().flush({ items: [], total: 0 });
  expect(store.result().phase).toBe('empty');
});
```

`flush(...,{status:503})` mô phỏng response HTTP có status lỗi; `request.error(ProgressEvent)` mô phỏng lỗi mạng (thường status 0). Đừng dùng một loại để tuyên bố đã test cả hai.

### 13.3. Cancel hủy HTTP thật, rồi vẫn Retry được

```ts
it('Cancel: state cancelled + HTTP unsubscribed', () => {
  store.start();
  const pending = expectGet();

  store.cancel();

  expect(pending.cancelled).toBeTrue();
  expect(store.result().phase).toBe('cancelled');
  expect(store.result().activeRequestId).toBeNull();
  expect(store.result().items).toEqual([]);
  expect(store.canRetry()).toBeTrue();

  // Cancel thêm khi không loading là no-op.
  const before = store.result();
  store.cancel();
  expect(store.result()).toBe(before);

  store.retry();
  expect(store.result().phase).toBe('loading');
  const second = expectGet();
  expect(second.cancelled).toBeFalse();

  second.flush({
    items: [course('C-102')],
    total: 1
  });
  expect(store.result().phase).toBe('ready');
  expect(store.result().items[0].id).toBe('C-102');
});
```

**Phân biệt:** `phase==='cancelled'` chỉ là state transition; `pending.cancelled===true` chứng minh HttpClient subscription được hủy. Cả hai cần test riêng để không bỏ sót một implementation chỉ đổi nhãn UI nhưng vẫn tiêu thụ HTTP.

### 13.4. GET A bị hủy khi user đổi query

`store.start()` đã phát GET khởi tạo nên **phải match nó trước khi gửi query A**; nếu không, suite có thể bỏ sót request outstanding hoặc kiểm nhầm request. Test đầy đủ:

```ts
it('A -> B latest-wins (phiên bản đầy đủ)', () => {
  store.start();
  const initial = expectGet();

  store.setQuery('angular');
  expect(initial.cancelled).toBeTrue();
  const requestA = expectGet({ query: 'angular' });

  store.setQuery('ngrx');
  expect(requestA.cancelled).toBeTrue();
  expect(store.filters().query).toBe('ngrx');
  expect(store.result().phase).toBe('loading');

  expectGet({ query: 'ngrx' }).flush({
    items: [course('N-1', 'NgRx Store', 'beginner', 'ngrx')],
    total: 1
  });

  expect(store.result().phase).toBe('ready');
  expect(store.result().items[0].id).toBe('N-1');
});
```

Test cố ý kiểm **cả GET khởi tạo, GET A và GET B**; việc bỏ sót một GET trong fixture có thể khiến test lầm tưởng cancellation đúng hoặc để lại request outstanding. Khi request đã bị cancel, không cố `flush` lại A. Muốn mô phỏng callback không hợp tác cancellation, cần test request-identity guard riêng ở state boundary.

### 13.5. Dữ liệu HTTP sai cấu trúc

```ts
it('200 nhưng total là string -> error do schema', () => {
  store.start();
  expectGet().flush({
    items: [course('C-101')],
    total: '1'
  });

  expect(store.result().phase).toBe('error');
  expect(store.result().error)
    .toBe('Dữ liệu trả về không hợp lệ.');
  expect(store.result().items).toEqual([]);
});

it('ID trùng trong một page -> error', () => {
  store.start();
  expectGet().flush({
    items: [
      course('C-101'),
      course('C-101', 'Bản ghi ID trùng')
    ],
    total: 2
  });

  expect(store.result().phase).toBe('error');
  expect(store.result().items).toEqual([]);
});

it('items nhiều hơn pageSize -> error', () => {
  store.start();
  expectGet().flush({
    items: Array.from(
      { length: 11 },
      (_, i) => course('C-' + String(i + 1))
    ),
    total: 11
  });

  expect(store.result().phase).toBe('error');
});
```

Khi HTTP trả 200 nhưng JSON sai, không được hiển thị một page giả làm `ready`. Mapper `parseCatalogPage` ném lỗi, `catchError` của inner đổi thành failure, còn outer pipeline vẫn nhận Retry tiếp theo.

### 13.6. Total giảm: tự clamp trang và GET lại

```ts
it('page 4 hết hợp lệ, tự về page 3 theo total mới', () => {
  store.start();
  expectGet().flush({
    items: [course('C-1')],
    total: 18
  });

  store.setPageSize(5);
  expectGet({ page: 1, pageSize: 5 }).flush({
    items: [course('C-1')],
    total: 18
  });

  expect(store.pageCount()).toBe(4);

  store.goToPage(4);
  const oldPage4 = expectGet({ page: 4, pageSize: 5 });
  expect(store.filters().page).toBe(4);

  // Server còn 12 bản ghi, chỉ có 3 trang.
  oldPage4.flush({ items: [], total: 12 });

  expect(store.filters().page).toBe(3);
  expect(store.result().phase).toBe('loading');
  const newPage3 = expectGet({ page: 3, pageSize: 5 });

  newPage3.flush({
    items: [course('C-11'), course('C-12')],
    total: 12
  });

  expect(store.result().phase).toBe('ready');
  expect(store.filters().page).toBe(3);
  expect(store.pageCount()).toBe(3);
  expect(store.result().total).toBe(12);
  expect(store.result().items.map(c => c.id))
    .toEqual(['C-11', 'C-12']);
  expect(store.canNext()).toBeFalse();
});
```

Nếu chỉ làm `phase='empty'` khi response page 4 có items=[], UI sẽ nói không có khóa học dù vẫn còn 12 Course ở các trang trước. Store phải phân biệt **trang không còn hợp lệ** với **bộ lọc không trả kết quả nào**.

### 13.7. Trang hợp lệ nhưng server trả rỗng mâu thuẫn

```ts
it('total>0 và page trong phạm vi nhưng items=[] là error', () => {
  store.start();
  expectGet().flush({ items: [], total: 10 });

  expect(store.filters().page).toBe(1);
  expect(store.result().phase).toBe('error');
  expect(store.result().error)
    .toBe('Dữ liệu phân trang không nhất quán.');
});
```

Lab không tự thử lùi trang khi page đã hợp lệ vì có thể tạo vòng request bất tận với server đang trả dữ liệu sai. Nếu backend thực được phép trả trang rỗng dù total>0 do eventual consistency, cần định nghĩa một chính sách riêng (ví dụ retry có giới hạn hoặc điều hướng về trang 1 với nhãn “Dữ liệu có thể đã thay đổi”) thay vì âm thầm xem mọi rỗng là empty.

### 13.8. Kiểm snapshot từ API không bị chia sẻ mutable reference

```ts
it('adapter tách object Course khỏi payload đầu vào', () => {
  store.start();
  const apiPayload = {
    items: [{
      id: 'C-101',
      title: 'Angular',
      level: 'beginner',
      topic: 'angular'
    }],
    total: 1
  };

  expectGet().flush(apiPayload);
  const items = store.result().items;

  expect(items).not.toBe(apiPayload.items);
  expect(items[0]).not.toBe(apiPayload.items[0]);

  apiPayload.items[0].title = 'Sửa từ ngoài Store';
  expect(items[0].title).toBe('Angular');
});
```

Test này không chứng minh runtime **deep immutability cho mọi object** — Course DTO của lab chỉ có primitive fields. Nếu model thêm `metadata.tags` lồng nhau, adapter cần sao chép/validate nhánh đó, và test phải kiểm snapshot cũ không đổi sau nested mutation.

## 14. Component tests: debounce, click, Reset và destroy

Tệp `catalog.component.spec.ts`:

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  TestBed, fakeAsync, tick
} from '@angular/core/testing';
import { CatalogComponent } from './catalog.component';
import { CatalogStore } from './catalog.store';

describe('CatalogComponent: interactive contract', () => {
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [CatalogComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  function expectCatalogGet(
    query: string,
    page = 1
  ) {
    return http.expectOne(req =>
      req.method === 'GET' &&
      req.url === '/api/courses' &&
      req.params.get('q') === query &&
      req.params.get('page') === String(page)
    );
  }

  function createPage() {
    const fixture = TestBed.createComponent(CatalogComponent);
    fixture.detectChanges(); // ngOnInit -> Store.start() -> GET
    const store = fixture.componentInstance.store;
    return { fixture, store };
  }

  // Các it của mục 14 nằm trong describe này.
});
```

**Scope:** Store được provide ở **component**, vì vậy `TestBed.inject(CatalogStore)` từ root injector **không nhất thiết** lấy đúng instance. Test dùng `fixture.componentInstance.store`. Nếu muốn truy cập injector trực tiếp, `fixture.debugElement.injector.get(CatalogStore)` lấy provider của component.

### 14.1. Debounce 250 ms chỉ áp cho typing

```ts
it('gõ liên tục chỉ tạo GET cho query cuối', fakeAsync(() => {
  const { fixture, store } = createPage();
  expectCatalogGet('').flush({
    items: [],
    total: 0
  });

  const input = fixture.nativeElement
    .querySelector('#course-query') as HTMLInputElement;

  input.value = 'ang';
  input.dispatchEvent(new Event('input', { bubbles: true }));
  tick(100);

  input.value = 'angular';
  input.dispatchEvent(new Event('input', { bubbles: true }));
  tick(249);

  http.expectNone(req =>
    req.method === 'GET' && req.url === '/api/courses'
  );
  expect(store.filters().query).toBe('');

  tick(1);
  expect(store.filters().query).toBe('angular');
  expect(store.result().phase).toBe('loading');
  expectCatalogGet('angular').flush({
    items: [{
      id: 'C-101',
      title: 'Angular Signals',
      level: 'beginner',
      topic: 'angular'
    }],
    total: 1
  });

  fixture.detectChanges();
  expect(store.result().phase).toBe('ready');
  expect(fixture.nativeElement.textContent)
    .toContain('Angular Signals');
  fixture.destroy();
}));
```

**Giải thích clock:** lần gõ `ang` có timer đầu. Sau 100 ms, `angular` đến, `switchMap` hủy timer đầu và bắt đầu timer 250 ms mới. 249 ms chưa tạo GET, thêm 1 ms mới tạo GET. Đây là policy debounce UX, không phải giới hạn áp cho nút Next/Cancel.

### 14.2. Chọn topic áp dụng ngay, không đợi debounce

```ts
it('chọn topic tạo GET ngay, reset page 1', () => {
  const { fixture, store } = createPage();
  expectCatalogGet('').flush({
    items: [{
      id: 'C-101',
      title: 'Angular',
      level: 'beginner',
      topic: 'angular'
    }],
    total: 21
  });

  // Chọn trang 2 trước.
  store.goToPage(2);
  expectCatalogGet('', 2).flush({
    items: [{
      id: 'C-201',
      title: 'RxJS',
      level: 'intermediate',
      topic: 'rxjs'
    }],
    total: 21
  });

  fixture.detectChanges();
  const topicSelect = fixture.nativeElement
    .querySelector('#topic-select') as HTMLSelectElement;
  topicSelect.value = 'ngrx';
  topicSelect.dispatchEvent(new Event('change'));

  expect(store.filters().topic).toBe('ngrx');
  expect(store.filters().page).toBe(1);
  expect(store.result().phase).toBe('loading');

  const request = http.expectOne(req =>
    req.url === '/api/courses' &&
    req.params.get('topic') === 'ngrx' &&
    req.params.get('page') === '1'
  );
  request.flush({
    items: [{
      id: 'N-1',
      title: 'NgRx Store',
      level: 'beginner',
      topic: 'ngrx'
    }],
    total: 1
  });

  fixture.detectChanges();
  expect(fixture.nativeElement.textContent)
    .toContain('NgRx Store');
  fixture.destroy();
});
```

### 14.3. Reset trong lúc text cũ đang chờ debounce

```ts
it('Reset hủy timer typing cũ, không ghi query muộn', fakeAsync(() => {
  const { fixture, store } = createPage();
  expectCatalogGet('').flush({
    items: [],
    total: 0
  });

  const input = fixture.nativeElement
    .querySelector('#course-query') as HTMLInputElement;
  input.value = 'angular';
  input.dispatchEvent(new Event('input', { bubbles: true }));
  tick(125); // Text còn nửa debounce.

  const resetButton = Array.from(
    (fixture.nativeElement as HTMLElement).querySelectorAll('button')
  ).find(node =>
    node.textContent?.includes('Đặt lại bộ lọc')
  )!;
  resetButton.click();

  // Reset có chủ đích tạo MỘT GET mặc định ngay.
  expect(store.filters().query).toBe('');
  expect(store.filters().page).toBe(1);
  expect(input.value).toBe('');
  const resetGet = expectCatalogGet('');

  // Sau 250ms không được còn GET từ 'angular' cũ.
  tick(250);
  http.expectNone(req =>
    req.method === 'GET' && req.url === '/api/courses'
  );

  resetGet.flush({ items: [], total: 0 });
  expect(store.result().phase).toBe('empty');
  fixture.destroy();
}));
```

Test này bắt một bug mà `setValue('',{emitEvent:false})` **một mình không sửa được**: một text trước đó đã vào `debounceTime`/timer vẫn có thể phát sau Reset. Component mẫu có `resetTyping$.next()` để hủy timer đang pending.

### 14.4. Nút Next và trạng thái disabled

```ts
it('Next click dùng page server và disabled ở trang cuối', () => {
  const { fixture, store } = createPage();
  expectCatalogGet('').flush({
    items: [{
      id: 'C-101',
      title: 'Angular',
      level: 'beginner',
      topic: 'angular'
    }],
    total: 13
  });

  fixture.detectChanges();
  const buttons = Array.from(
    (fixture.nativeElement as HTMLElement).querySelectorAll('button')
  );
  const next = buttons.find(b =>
    b.textContent?.includes('Trang sau')
  )!;
  const previous = buttons.find(b =>
    b.textContent?.includes('Trang trước')
  )!;

  expect(previous.disabled).toBeTrue();
  expect(next.disabled).toBeFalse();

  next.click();
  expect(store.filters().page).toBe(2);
  const page2 = expectCatalogGet('', 2);
  page2.flush({
    items: [{
      id: 'C-111',
      title: 'Trang cuối',
      level: 'intermediate',
      topic: 'rxjs'
    }],
    total: 13
  });

  fixture.detectChanges();
  expect(next.disabled).toBeTrue();
  expect(previous.disabled).toBeFalse();
  expect(fixture.nativeElement.textContent)
    .toContain('Trang 2 /');

  fixture.destroy();
});
```

`querySelectorAll('button')` ở đây dùng tìm theo text để tránh dựa vào thứ tự thứ hai/thứ ba khi template thêm nút mới. Với sản phẩm thật, nên gắn `data-testid`/role/accessible name ổn định hoặc dùng harness phù hợp.

### 14.5. Component destroy unsubscribe HTTP pending

```ts
it('destroy component hủy GET thuộc Store component-scoped', () => {
  const { fixture, store } = createPage();
  const pending = expectCatalogGet('');

  expect(store.result().phase).toBe('loading');
  expect(pending.cancelled).toBeFalse();

  fixture.destroy();

  expect(pending.cancelled).toBeTrue();
});
```

Component không cần dispatch Cancel trước khi destroy chỉ để làm đẹp state đã bị tiêu hủy. `takeUntilDestroyed` trên subscription của Store giải phóng inner GET. **Không khẳng định backend đã ngừng xử lý**; test chỉ xác nhận client teardown.

### 14.6. Lỗi HTTP hiển thị message rồi UI Retry được

```ts
it('HTTP 503 hiển thị lỗi an toàn, nút Retry tạo GET mới', () => {
  const { fixture, store } = createPage();
  expectCatalogGet('').flush(
    { internal: 'Secret stack trace' },
    {
      status: 503,
      statusText: 'Service Unavailable'
    }
  );

  fixture.detectChanges();
  expect(store.result().phase).toBe('error');
  const alert = fixture.nativeElement
    .querySelector('[role="alert"]') as HTMLElement;
  expect(alert.textContent).toContain('Máy chủ');
  expect(alert.textContent).not.toContain('Secret');

  const retry = (Array.from(
    fixture.nativeElement.querySelectorAll('button')
  ) as HTMLButtonElement[]).find(b =>
    b.textContent?.includes('Thử lại')
  )!;
  expect(retry.disabled).toBeFalse();

  retry.click();
  expect(store.result().phase).toBe('loading');
  expectCatalogGet('').flush({
    items: [],
    total: 0
  });

  fixture.detectChanges();
  expect(store.result().phase).toBe('empty');
  expect(fixture.nativeElement.textContent)
    .toContain('Không có khóa học');
  fixture.destroy();
});
```

### 14.7. Môi trường dùng Zone và zoneless

Các test `fakeAsync/tick` minh họa **zone-based fake timers**; trong dự án zoneless, chọn utilities test phù hợp cấu hình hoặc kiểm phần debounce thuần RxJS bằng `TestScheduler`. Không trộn `jasmine.clock()`, `fakeAsync/tick`, `TestScheduler` và timer thật mà không kiểm soát clock owner. Đối với HTTP không có timer, `flush` đủ để điều khiển response và thường không cần `fakeAsync`.

## 15. Dùng `computed` và `toObservable` trực tiếp: khi nào nên chọn?

Lab dùng một `Subject<LoadCommand>` vì có các **events riêng**: Retry, Cancel, Refresh cùng query, cùng page. Nhưng Angular còn hỗ trợ chuyển Signal sang Observable bằng `toObservable`, rất phù hợp khi mọi request phụ thuộc **trạng thái criteria** và bạn chấp nhận chính sách coalescing của Signal.

### 15.1. Biến thể state-driven

Đoạn dưới minh họa một pipeline **thay thế**, không chạy song song với `CatalogStore` của lab:

```ts
import {
  DestroyRef, computed, inject, signal
} from '@angular/core';
import {
  toObservable, takeUntilDestroyed
} from '@angular/core/rxjs-interop';
import {
  catchError, map, of, switchMap
} from 'rxjs';
import {
  CatalogApi, catalogErrorMessage
} from './catalog.api';
import { DEFAULT_FILTERS } from './catalog.model';
import type { CatalogFilters } from './catalog.model';

// Giả định đang ở injection context của service/component:
const destroyRef = inject(DestroyRef);
const api = inject(CatalogApi);

const filters = signal<CatalogFilters>({
  ...DEFAULT_FILTERS
});

const requestCriteria = computed(() => ({
  query: filters().query,
  level: filters().level,
  topic: filters().topic,
  sort: filters().sort,
  page: filters().page,
  pageSize: filters().pageSize
}));

const criteria$ = toObservable(requestCriteria);
criteria$.pipe(
  switchMap(criteria =>
    api.list({ ...criteria, id: 0 }).pipe(
      map(page => ({
        type: 'success' as const,
        criteria,
        page
      })),
      catchError(error => of({
        type: 'error' as const,
        criteria,
        message: catalogErrorMessage(error)
      }))
    )
  ),
  takeUntilDestroyed(destroyRef)
).subscribe(outcome => {
  // Đoạn skeleton: production phải ghi Result Signal,
  // giữ loading/empty/error và kiểm request identity.
});
```

Đoạn này có chủ đích là **skeleton** cho cách nối criteria state với HTTP. Nó chưa thay được implementation đầy đủ ở mục 7–9 vì không có event Retry/Cancel hoặc logic auto-clamp; không copy nguyên rồi tuyên bố feature hoàn chỉnh.

### 15.2. Những khác biệt về thời điểm cần hiểu

`toObservable(signal)` dựa trên cơ chế reactive effect của Angular. Giá trị đầu tiên **có thể** phát đồng bộ nếu có sẵn; các thay đổi tiếp theo được xử lý theo nhịp stabilization của Signals. Nếu liên tục gọi:

```ts
filters.update(f => ({ ...f, level: 'beginner' }));
filters.update(f => ({ ...f, topic: 'rxjs' }));
filters.update(f => ({ ...f, page: 1 }));
```

trong cùng một turn, source Observable có thể nhận **chỉ snapshot đã ổn định cuối**, không nhất thiết ba giá trị trung gian. Điều này hữu ích cho **state-driven loading/coalescing**, nhưng không thích hợp khi mỗi lệnh độc lập phải được ghi nhận (ví dụ mỗi lần user bấm Retry).

Đừng nhầm `toObservable` với `valueChanges`:

| Nguồn | Mang ý nghĩa | Hành vi tiêu biểu |
| --- | --- | --- |
| `FormControl.valueChanges` | Events nhập liệu | Có thể phát nhiều giá trị, cần debounce |
| `Signal filters` | Snapshot state hiện hành | Giá trị cuối sau stabilization |
| `toObservable(filters)` | Stream snapshot từ Signal | Có thể coalesce changes trong một turn |
| `Subject<LoadCommand>` | Các intent sự kiện tải | Mỗi `next` là một command, kể cả same criteria |
| `CatalogStore.result` | State của GET hiện hành | Loading/ready/empty/error/cancelled |

### 15.3. Tránh đưa `debounceTime` lên toàn criteria

Không nên viết:

```ts
toObservable(requestCriteria).pipe(
  debounceTime(250),
  switchMap(criteria => api.list(/* ... */))
);
```

nếu product contract yêu cầu click Next/select topic tải **ngay**. Debounce toàn criteria khiến mọi thay đổi — kể cả phân trang và select — phải chờ 250 ms. Hãy debounce **ô typing** rồi đưa query đã ổn định vào filters; các Signal filter khác vẫn cập nhật ngay.

### 15.4. Retry trong state-driven pipeline

Một biến thể dùng `refreshNonce` Signal:

```ts
const refreshNonce = signal(0);
const requestKey = computed(() => ({
  ...requestCriteria(),
  refresh: refreshNonce()
}));

function refresh(): void {
  refreshNonce.update(n => n + 1);
}
```

Về nguyên tắc, increment nonce khiến computed key đổi nên có thể tạo request mới. Nhưng khi nhiều increments diễn ra trong cùng stabilization turn, `toObservable(requestKey)` có thể coalesce chúng. Nếu contract yêu cầu **mỗi click retry là một attempt riêng**, dùng explicit Subject/event stream. Với UX chỉ cần “làm mới dữ liệu cuối cùng”, nonce có thể đủ.

**Nguyên tắc:** chọn `toObservable` hay Subject theo **state vs event semantics**, không theo số dòng code ngắn hơn.

## 16. Biên lỗi cần ghi thành hợp đồng riêng

### 16.1. RxJS `EMPTY`/`NEVER` trong API adapter

`EMPTY` complete không phát `CatalogPage`, `NEVER` không phát hoặc complete. Nếu `CatalogApi.list` có thể trả chúng từ một adapter khác, pipeline có thể kẹt loading:

```ts
import {
  throwIfEmpty, timeout
} from 'rxjs';

// Tùy policy, đặt trong inner trước map success:
api.list(command).pipe(
  throwIfEmpty(() =>
    new Error('Catalog API completed without a page')
  ),
  timeout({ first: 10_000 })
);
```

Đây là **biến thể có timeout 10 giây**. Nếu sản phẩm không có yêu cầu timeout, không tự thêm một giới hạn tùy tiện. Test có `TestScheduler` hoặc clock ảo; không dùng `sleep(10_000)` thật. Với `HttpClient` GET tiêu chuẩn, response 200 rỗng vẫn có `next({items:[],total:0})`, khác `EMPTY`.

**Vị trí quan trọng:** `throwIfEmpty` nằm **trong inner request**, còn `takeUntil(stop$)` ở ngoài các operators xử lý response/error của request. Khi Cancel chủ động unsubscribe inner, nó không được biến thành “API trả không có response” và phát thông báo lỗi.

### 16.2. HTTP 401/403 và phân vùng theo user/tenant

Lab hiện chỉ có endpoint `/api/courses`. Trong ứng dụng có nhiều tenant, request/cache key phải bao gồm **context**:

```ts
interface CatalogContext {
  readonly tenantId: string;
  readonly userId: string;
  readonly permissionScope: string;
  readonly epoch: number;
}

function contextKey(context: CatalogContext): string {
  return JSON.stringify([
    context.tenantId,
    context.userId,
    context.permissionScope,
    context.epoch
  ]);
}
```

Nếu người dùng A logout rồi B login trong cùng root Store, phải clear active items, hủy HTTP của A, tăng epoch và từ chối response mang key A. **Không** ghép user ID/token vào query URL chỉ để client tự “bảo mật”; backend phải xác thực và authorize mọi request. `contextKey` là nhãn để tránh data bleed trong state/cache, **không** phải credential hoặc cơ chế ủy quyền.

### 16.3. Hủy subscription khác backend rollback

`TestRequest.cancelled===true` chứng minh bên HttpClient không còn subscriber. Server có thể đã thực hiện công việc hoặc ghi log. Với GET, phần lớn vấn đề là chi phí và stale result; với POST/PATCH/DELETE, server có thể đã commit. Không dùng `switchMap` hay Cancel cho mutation với giả định undo. Cần idempotency/transactional policy hoặc queue/exhaust/concurrency theo nghiệp vụ.

### 16.4. Sort tại backend và tính nhất quán giữa các trang

Nếu chỉ gọi:

```ts
const currentPageSorted = [...page.items].sort(
  (a, b) => a.title.localeCompare(b.title)
);
```

thì bạn **chỉ sắp xếp trong một trang**. Nó không bảo đảm page 1 chứa mười Course đầu tiên của toàn bộ kết quả theo alphabet. Khi dùng **server-side pagination**, filter và sort cần được áp **trước** `LIMIT/OFFSET` ở backend (hoặc cùng chính sách cursor). Test API/backend phải kiểm ordering trên nhiều trang, không chỉ snapshot trang 1.

### 16.5. Offset pagination khi dữ liệu đổi liên tục

Nếu dữ liệu được thêm/xóa trong lúc user chuyển trang, offset pagination có thể trả ID trùng hoặc bỏ sót giữa page 1 và page 2. `switchMap` không sửa sự bất nhất giữa **hai request hợp lệ ở hai thời điểm khác nhau**. Với feed thay đổi nhiều, cân nhắc **cursor/keyset pagination** dựa trên sort key ổn định hoặc snapshot version của backend. Đó là kiến trúc khác và test khác; lab này giới hạn ở `page/pageSize + total`.

### 16.6. `Retry` tự động không đồng nghĩa manual Retry

Lab chỉ có manual Retry. Nếu thêm `retry({ count: 2, delay: ... })` trong inner HTTP:

- Một command có thể tạo **ba HTTP attempts** (lần đầu + hai retries).
- Cancellation phải hủy **cả HTTP và timer chờ backoff**.
- HTTP 403 thường không retry; 429 có thể cần tôn trọng `Retry-After`.
- RequestId vẫn thuộc command hiện hành; phân biệt attempt count với ID của command.
- Test nên xác nhận số attempts, delay và cancel giữa backoff bằng virtual scheduler.

Không tùy tiện bật retry vô hạn hoặc retry mutation không idempotent. Nếu backend trả 503, UI nên cho người dùng thông điệp và Retry khi chính sách tự động đã hết attempts.

### 16.7. Aliasing và mutation sau HTTP

Đừng làm:

```ts
// Anti-pattern: sửa payload/cached array tại chỗ.
result.items.sort((a, b) => a.title.localeCompare(b.title));
result.items[0].title = 'Tên tạm';
```

Store và API đã tạo snapshot riêng. Cập nhật tiếp theo phải tạo object/array mới để Signal invalidation có hiệu lực; không mutate data read-only trong view. Nếu dùng NgRx Entity cho canonical Course, hãy cập nhật entity qua reducer/adapter và invalidate query-list membership theo filter/sort khi mutation làm thay đổi tính thành viên.

## 17. Biến thể UX: click bộ lọc dùng cả text chưa debounce

Với thiết kế mặc định, text đang gõ chỉ được chấp nhận sau 250 ms. Nếu user gõ `ang` rồi click level ngay ở 100 ms, request level mới có thể dùng query canonical cũ. Đây là **hợp đồng đã nêu rõ**, nhưng một ứng dụng khác có thể muốn lấy text ngay tại thời điểm click level.

Không nên xử lý bằng cách gọi riêng `store.setQuery(raw)` rồi `store.setLevel(level)` — nó có thể tạo **hai GET liên tiếp**, dù GET đầu bị hủy ngay. Một command gộp làm tốt hơn:

```ts
// Method tùy chọn đặt trong CatalogStore:
setQueryAndLevel(raw: string, level: LevelFilter): void {
  const current = this.writableFilters();
  const query = normalizedQuery(raw);

  if (current.query === query &&
      current.level === level) return;

  this.writableFilters.set({
    ...current,
    query,
    level,
    page: 1
  });
  this.reload(); // Chỉ một GET cho intent gộp.
}
```

Và ở component:

```ts
// Handler thay cho onLevel mặc định khi chọn policy gộp:
onLevelWithPendingText(event: Event): void {
  const value = (event.target as HTMLSelectElement).value;
  if (
    value !== 'all' &&
    value !== 'beginner' &&
    value !== 'intermediate' &&
    value !== 'advanced'
  ) return;

  // Hủy typing timer còn pending.
  this.resetTyping$.next();
  this.store.setQueryAndLevel(
    this.queryControl.value,
    value as LevelFilter
  );
}
```

Đây là **biến thể thay thế cho onLevel**, không đồng thời đăng ký cả hai handlers. Test cần mô phỏng text vừa gõ chưa hết 250 ms, click Level, assert **một GET** chứa cả query mới và level mới, rồi `tick(250)` không có GET trễ. Có thể tổng quát hóa thành `setCriteria(patch)` cho Level/Topic/Sort/Size và đảm bảo **một command = một request**.

## 18. Nếu dùng NgRx Store/Effects hoặc NgRx SignalStore

Lab chính chọn một component-scoped `CatalogStore` với Angular Signals + RxJS vì mục tiêu là tự xây luồng dữ liệu. Khi ứng dụng lớn có nhiều features cần truy cập cùng danh mục, NgRx Store/Effects hoặc NgRx SignalStore có thể giúp tổ chức owner khác. **Hợp đồng HTTP, pagination, cancellation và consistency không đổi.**

### 18.1. NgRx Store: selectors là Signal view cho Angular

Một feature NgRx có thể lưu:

```ts
interface NgRxCatalogState {
  readonly filters: CatalogFilters;
  readonly result: CatalogResult;
}

// Component:
// readonly filters = store.selectSignal(selectCatalogFilters);
// readonly result = store.selectSignal(selectCatalogResult);
// readonly pageCount = store.selectSignal(selectCatalogPageCount);
```

NgRx actions mô tả intent:

```ts
import { createAction, props } from '@ngrx/store';
import type {
  CatalogFilters, CatalogPage
} from './catalog.model';

export const catalogCriteriaChanged = createAction(
  '[Catalog Page] Criteria Changed',
  props<{ filters: CatalogFilters; requestId: number }>()
);

export const catalogRetryRequested = createAction(
  '[Catalog Page] Retry Requested',
  props<{ requestId: number }>()
);

export const catalogCancelRequested = createAction(
  '[Catalog Page] Cancel Requested'
);

export const catalogLoadSucceeded = createAction(
  '[Catalog API] Load Succeeded',
  props<{
    requestId: number;
    filtersKey: string;
    page: CatalogPage;
  }>()
);

export const catalogLoadFailed = createAction(
  '[Catalog API] Load Failed',
  props<{
    requestId: number;
    filtersKey: string;
    message: string;
  }>()
);
```

**Reducer** nhận `catalogCriteriaChanged`, reset page theo loại filter, đặt loading/active ID. Kết quả success/failure chỉ được nhận nếu `requestId` và `filtersKey` khớp request đang active; Cancel xóa active ID. **Effect** nghe các command tải, dùng `switchMap` cho GET latest-wins và `takeUntil` với action Cancel; lỗi HTTP được `catchError` trong inner. Component dùng `Store.selectSignal` hoặc `Store.select` + AsyncPipe để đọc state, không tạo thêm một writable Signal sao chép `items/total`.

Một Effect skeleton đúng ranh giới (giả định `actions$`, `store`, `api` và selectors đã được inject/khai báo):

```ts
import { concatLatestFrom } from '@ngrx/operators';
import { ofType } from '@ngrx/effects';
import {
  catchError, map, of, switchMap, takeUntil
} from 'rxjs';

const load$ = actions$.pipe(
  ofType(catalogCriteriaChanged, catalogRetryRequested),
  concatLatestFrom(() => store.select(selectCatalogFilters)),
  switchMap(([action, filters]) => {
    const requestId = action.requestId;
    const filtersKey = JSON.stringify(filters);

    return api.list({ ...filters, id: requestId }).pipe(
      map(page => catalogLoadSucceeded({
        requestId,
        filtersKey,
        page
      })),
      catchError(error => of(catalogLoadFailed({
        requestId,
        filtersKey,
        message: catalogErrorMessage(error)
      }))),
      takeUntil(actions$.pipe(
        ofType(catalogCancelRequested)
      ))
    );
  })
);
```

**Đây là skeleton, không phải một `createEffect` đầy đủ**: selector/reducer phải nhất quán, có xử lý request invalid và page auto-clamp, chủ thể phát ID mới và policy route ownership. Lý do đưa vào bài là để thấy **bất biến nghiệp vụ không gắn chặt với primitive**. Những test của `HttpTestingController` vẫn có thể tái sử dụng ý tưởng, còn reducer tests bổ sung case stale success/failure action đến muộn.

### 18.2. SignalStore: `rxMethod` và `patchState`

NgRx SignalStore có thể dùng:

```ts
import {
  signalStore, withState, withMethods, withComputed,
  patchState
} from '@ngrx/signals';
import { rxMethod } from '@ngrx/signals/rxjs-interop';
```

để tổ chức `filters`, `result` và methods. Một `rxMethod<LoadCommand>` có thể nhận command GET, dùng `switchMap` với HttpClient và `tapResponse`/`catchError` để patch kết quả hợp lệ. Nhưng vẫn phải:

- Tạo **filters object mới** khi cập nhật; không mutate `store.filters().page`.
- Reset page khi thay filter/size/sort.
- So request identity trước khi patch success/error.
- Cancel inner HTTP mà **không giết** khả năng Retry của method.
- Bảo đảm Store được provide tại injector scope hợp lý.
- Không patch `phase='idle'` vô điều kiện trong `finalize` của request cũ.

`rxMethod` không tự quyết định business semantics cho Retry/caching và không tự xác thực HTTP JSON. Khi làm biến thể NgRx SignalStore, ưu tiên test state Signals + HttpTestingController tương tự mục 12–14.

### 18.3. Test bổ sung riêng cho NgRx

NgRx reducer unit tests nên thêm hai tình huống mà HTTP cancel test không chứng minh:

```text
1. Request A id=11 filter=q=angular đang loading
2. Request B id=12 filter=q=rxjs bắt đầu
3. Một nguồn ngoài Effect dispatch success(A) muộn
=> reducer phải trả state B nguyên vẹn.

1. Retry cùng query nhưng id=13 mới
2. Error action của id=12 đến muộn
=> reducer bỏ error cũ, giữ loading id=13.
```

**Không flush TestRequest đã canceled** để giả lập một event NgRx bên ngoài Effect. Dispatch action stale trực tiếp vào reducer test mới đúng ranh giới; HttpTestingController xác nhận riêng GET A đã unsubscribe.

## 19. Cache key, URL và phân trang có thể truy cập lại

### 19.1. Key phải gồm tất cả điều kiện ảnh hưởng dữ liệu

Nếu bật caching, một key hợp lệ có thể là:

```ts
function catalogKey(filters: CatalogFilters): string {
  return JSON.stringify([
    normalizedQuery(filters.query),
    filters.level,
    filters.topic,
    filters.sort,
    filters.page,
    filters.pageSize
  ]);
}
```

Không dùng duy nhất `query` làm key: trang 2 và trang 1, filter level khác nhau hoặc sort khác nhau sẽ bị lấy nhầm. Nếu dữ liệu theo user/tenant, **thêm context key/epoch**; không cache xuyên phiên như thể là public data. Khi backend có ETag/revision, định nghĩa cách so metadata để không ghi kết quả cũ sau mutation thành công.

### 19.2. Dữ liệu cache có thể stale nhưng không được sai quyền

Nếu dùng `shareReplay({bufferSize:1,refCount:true})` để chia sẻ một GET, hãy nhớ:

- Nó có thể replay cùng object references; consumer không được mutate payload.
- Subscription sharing khác cache invalidation. Server mutation không tự làm replayed value thay đổi.
- `refCount:true` không phải chính sách TTL/retention hoàn chỉnh.
- Một GET có thể được phục vụ từ cache mà không xuất hiện trong HttpTestingController; test phải phân biệt policy cached hit vs network miss.
- Khi logout/đổi tenant, clear/partition cache và reject stale result theo context; client cache không thay backend authorization.

Lab chính **không bật cache** để mỗi command accepted tương ứng một GET, dễ kiểm thử cancellation và Retry. Bài mở rộng yêu cầu cache sẽ cần sửa acceptance criteria “một GET cho mỗi lệnh” thành “một network GET cho cache miss/force refresh”, có test rõ.

### 19.3. Đồng bộ filter với URL query params

Một ứng dụng thực thường muốn:

```text
/courses?q=angular&level=beginner&topic=all&sort=newest&page=2&pageSize=10
```

để người dùng copy link hoặc dùng Back/Forward. Một route coordinator có thể:

1. Đọc `ActivatedRoute.queryParamMap` và parse/validate thành `CatalogFilters`.
2. Normalize page/pageSize/level/topic/sort (không tin raw URL).
3. Gọi **một** `setCriteria`/`restoreFilters` với snapshot nhất quán, thay vì sáu setters liên tiếp tạo sáu GET.
4. Khi user đổi filter, cập nhật URL bằng `Router.navigate` phù hợp `queryParams` và policy history.
5. Tránh vòng lặp **URL emits → store updates → navigate URL → URL emits** bằng so normalized keys và no-op khi không đổi.

**Thời điểm:** nếu URL có page=2 và filter cụ thể, đừng gửi GET mặc định page1 rồi mới chạy GET page2 chỉ vì component `ngOnInit` khởi tạo trước khi đọc route. Có thể chuẩn bị filters từ route trước `start`, hoặc có phương thức initialize nhận snapshot. Test phải bắt duplicate initial requests.

### 19.4. Filter và sort ổn định cho dữ liệu lớn

Server cần sort ổn định, ví dụ `ORDER BY createdAt DESC, id DESC`, để các record có cùng createdAt không nhảy giữa các trang. Nếu sort theo title, tie-break bằng ID. Offset pagination vẫn có rủi ro duplicate/skip khi dữ liệu thay đổi giữa requests; cursor pagination hoặc snapshot token là lựa chọn khác khi yêu cầu nhất quán cao.

### 19.5. Trang bị xóa trong lúc đang xem

Auto-clamp của Store là một chính sách UX thực dụng khi total giảm. Nó **không** giải quyết toàn bộ vấn đề consistency:

- Một DELETE có thể làm trang hiện tại bị rỗng; response mới mang total thấp hơn giúp clamp.
- Một INSERT làm tăng total/pageCount nhưng không nhất thiết cần chuyển trang.
- Một UPDATE làm item không còn thỏa filter hiện tại: cần invalidate/refetch query list, không chỉ cập nhật entity detail.
- Server replicas có thể trả total mới nhưng items cũ; payload inconsistent cần error/revalidation policy.

Test backend/API nên xác minh filter/sort/pagination và authorization; client tests chỉ mô phỏng contract.

## 20. Anti-patterns và cách chẩn đoán

| Anti-pattern | Hậu quả | Cách kiểm/sửa |
| --- | --- | --- |
| Chỉ giữ `courses:Course[]` | Không phân biệt idle/empty/error/cancelled | State machine có `phase` |
| `pageCount=items.length/pageSize` | Trang có ít item làm pageCount sai | `ceil(total/pageSize)` |
| GET toàn bộ rồi `slice` nhưng gọi là server pagination | Sai hiệu năng/contract | GET `page/pageSize` và total server |
| Chỉ sort page hiện tại | Thứ tự toàn bộ kết quả sai | Sort ở backend trước limit |
| Đổi filter nhưng giữ page 4 | Request ngoài phạm vi | Reset page=1 |
| Đổi pageSize nhưng giữ page cũ | Item range và pageCount thay đổi | Reset page=1 |
| Cho click Next khi loading | Có thể tạo chuỗi HTTP không kiểm soát | Disabled hoặc định nghĩa queue/latest-wins |
| Không kiểm page integer/range | Page 0/NaN/999 gửi HTTP | Guard `goToPage` |
| HTTP response rỗng được map thành lỗi | UX Empty bị sai | 200 total0 => empty |
| HTTP 503 được map thành `items=[]` | UX lỗi hiển thị “không có kết quả” | `catchError` => error |
| `catchError` ở ngoài outer command stream | Retry sau lỗi không chạy | Catch trong inner |
| `takeUntil(stop$)` ngoài outer | Cancel giết pipeline vĩnh viễn | Cancel inner, test Cancel→Retry |
| `mergeMap` cho search latest-wins | A trả muộn ghi đè B | `switchMap` và ID guard |
| Coi `switchMap` là bảo đảm backend dừng | Server có thể vẫn chạy | Phân biệt client teardown/backend |
| `distinctUntilChanged` trên mọi Retry commands | Retry same query bị bỏ | Dedupe typing/state, event Retry riêng |
| `debounceTime` trên toàn criteria | Next, select, Cancel đều chậm | Debounce chỉ text input |
| Reset với `emitEvent:false` nhưng không cancel debounce pending | Text cũ ghi đè reset sau 250ms | `resetTyping$.next()` |
| Gọi `setQuery` rồi `setLevel` cho một click | Hai GET thay vì một | Compound criteria command |
| `finalize(A)` set idle khi B loading | Spinner tắt sai | Terminal state theo request hợp lệ |
| Không validate HTTP JSON | Payload sai được render | `get<unknown>` + parse |
| Giữ HTTP DTO reference có thể mutate | State thay đổi ngầm | Defensive snapshot |
| Trả `EMPTY` khi HTTP 200 total0 | Store kẹt loading | Phát Page với items[],total0 |
| Không xử lý page out-of-range do total giảm | UI “rỗng” giả ở trang không tồn tại | Clamp theo lastPage rồi refetch |
| Luôn lùi page khi items=[]/total>0 | Có thể loop vô hạn | Error khi page vẫn hợp lệ |
| Chỉ assert final items | Bỏ sót loading/cancellation | Assert khi GET pending |
| `http.verify({ignoreCancelled:true})` thay cho assert Cancel | Che thiếu teardown | Assert `request.cancelled` |
| Matcher chỉ dùng URL trần | Miss query params | Predicate method/url/params |
| Store root nhưng mong route destroy cleanup | HTTP vẫn sống sau navigation | Owner scope/explicit Cancel |
| Cache key chỉ dùng query | Trộn page/sort/filter/user | Composite query/context key |
| Đổi user nhưng không clear cache | Lộ data cross-context | Epoch, reset, backend authorization |
| Test dùng timer thật | Flaky/chậm | `fakeAsync`/`TestScheduler` |
| Tự clone tất cả object mỗi emission | Tốn CPU, mất memoization | Structural sharing/normalize |

### 20.1. Chẩn đoán theo thứ tự ranh giới

Khi UI hiển thị sai sau đổi filter, kiểm theo thứ tự:

1. **Input**: FormControl đang giữ text gì? Query đã được debounce/trim chưa?
2. **State**: `filters().page` đã reset 1 chưa? `sort/topic/level` có giá trị mong muốn?
3. **Command**: có đúng một load command accepted với ID mới? Retry không bị no-op?
4. **HTTP**: URL/params đúng? GET cũ bị unsubscribe?
5. **Response**: payload `total/items` có hợp lệ? Có out-of-range?
6. **Result acceptance**: active ID/filter snapshot còn khớp không?
7. **UI**: `phase`, pageCount, disabled buttons và text displayed đúng?
8. **Lifecycle**: route/component đã destroy chưa? Store owner là root hay component?
9. **Cross-context**: có user/tenant hoặc cache khác chen vào không?

Đừng chữa bằng `setTimeout` hay `detectChanges()` để “cho UI kịp cập nhật”; nguyên nhân thường nằm ở **hợp đồng state hoặc thứ tự request**.

## 21. Bài tập thực hành

### Bài 1 — Đọc đúng bộ lọc Signal và URL HTTP

Cho `filters()`:

```ts
{
  query: 'rxjs',
  level: 'intermediate',
  topic: 'rxjs',
  sort: 'title',
  page: 2,
  pageSize: 5
}
```

Hãy viết GET URL với đủ query params. Dự đoán `CatalogStore.reload()` tạo những trạng thái nào **trước khi HTTP trả**; nêu vì sao request phải chứa snapshot filters, không đọc từng Signal rời rạc sau khi HTTP đã bắt đầu.

### Bài 2 — Tính pageCount theo `total`

Với `pageSize=10`, tính `pageCount` cho các tổng: `0, 1, 10, 11, 47`. Khi `total=47`, trang cuối là trang mấy và có tối đa bao nhiêu Course? Vì sao không được dùng `items.length` của trang 1 làm tổng số trang?

### Bài 3 — State machine success/empty/error

Một GET đang loading trả một trong ba response độc lập:

1. HTTP 200 `{items:[C-101,C-102],total:23}`.
2. HTTP 200 `{items:[],total:0}`.
3. HTTP 503.

Viết expected `phase/items/total/error/activeRequestId` cho từng tình huống. Có được coi `items=[]` sau 503 là “không có khóa học” không?

### Bài 4 — Reset page khi đổi bộ lọc

Người dùng đang ở `page=3,pageSize=10,total=42`. GET trang 3 còn pending, sau đó chọn `level='advanced'`. Hãy nêu:

- `page` mới là bao nhiêu?
- GET trang 3 phải có `cancelled` thế nào?
- GET mới có query params gì?
- UI ở trạng thái nào **trước** khi GET mới hoàn tất?

Viết ít nhất ba assertions đúng ranh giới.

### Bài 5 — Next/Previous và bounds

Một page success có `total=24,pageSize=10,page=1`. Người dùng nhấn Next hai lần, mỗi lần đợi GET hoàn tất. Sau đó nhấn Next tiếp, nhấn Previous, rồi gọi `goToPage(0)` và `goToPage(2.5)`. Hãy liệt kê các GET hợp lệ và những thao tác no-op; kiểm điều kiện disable nút theo từng trang.

### Bài 6 — Debounce typing và Reset

Input phát `'a'` tại 0 ms, `'ang'` tại 100 ms, `'angular'` tại 200 ms. Debounce 250 ms. Khi nào query `angular` được chấp nhận nếu không có sự kiện khác?

Trong một ca riêng, người dùng nhập `angular` tại 0 ms nhưng bấm **Đặt lại** tại 125 ms. Tại sao `queryControl.setValue('',{emitEvent:false})` không đủ để hủy text đã pending? Viết test kiểm **không có GET `q=angular`** sau Reset.

### Bài 7 — HTTP 503 rồi Retry cùng điều kiện

Sau GET `q=angular,page=1` bị HTTP 503, người dùng bấm Retry mà không đổi query. Hãy mô tả expected state/HTTP của cả hai lần gửi. Vì sao `setQuery('angular')` có thể là no-op nhưng `retry()` không được no-op? Nếu `catchError` được đặt ngoài outer command stream, test nào sẽ phát hiện?

### Bài 8 — Cancel khác empty/error

GET đang pending. Người dùng bấm Hủy. Hãy viết assertions kiểm:

1. State phase và activeRequestId.
2. HTTP subscription bị hủy.
3. Hành vi Retry sau Cancel.
4. Vì sao một response A từ nguồn không hỗ trợ cancellation vẫn không được commit?

Giải thích giới hạn của `TestRequest.cancelled` đối với backend.

### Bài 9 — Race query A, query B và page

Timeline:

```text
T0: GET A q=angular,page=2,id=11 pending
T1: user thay topic=ngrx; page phải về 1
T2: GET B q=angular,topic=ngrx,page=1,id=12 pending
T3: B trả HTTP 200 [N-1],total=1
T4: callback A cũ tới muộn từ một SDK ngoài RxJS
```

Kết quả cuối phải là gì? Cần kiểm gì ở `switchMap`, và cần guard identity nào ở Store? Tại sao chỉ kiểm `query==='angular'` không đủ?

### Bài 10 — Total giảm và auto-clamp

User đang ở `page=4,pageSize=5,total=18`. GET trang 4 trả `{items:[],total:12}`. Hãy tính lastPage và mô tả luồng load tiếp theo; nếu request mới trả `{items:[C-11,C-12],total:12}` thì state cuối là gì?

Trong một ca khác, server trả `{items:[],total:12}` ngay ở **page=2**. Vì sao không nên clamp vô điều kiện về page 1 hoặc xem là empty?

### Bài 11 — Schema validation và defensive snapshot

Phân loại các payload:

```json
{"items":[],"total":0}
{"items":[{"id":"C-1","title":"A","level":"beginner","topic":"angular"}],"total":"1"}
{"items":[{"id":"C-1","title":"A","level":"beginner","topic":"angular"},{"id":"C-1","title":"B","level":"beginner","topic":"angular"}],"total":2}
```

Payload nào được chấp nhận? Vì sao `HttpClient.get<CatalogPage>` không đủ làm runtime validator? Hãy viết một test chứng minh object được lưu không phải cùng reference với payload từ API.

### Bài 12 — Component destroy và HTTP ownership

`CatalogStore` được provide trong `CatalogComponent`. Khi route bị hủy giữa GET, `takeUntilDestroyed` của Store được kỳ vọng làm gì? Viết test tạo fixture, giữ GET pending, gọi `fixture.destroy()` và assert kết quả.

Nếu chuyển Store sang `providedIn:'root'`, có còn bảo đảm đó không? Trường hợp nào việc component phụ tự Cancel sẽ gây lỗi?

### Bài 13 — Gộp pending typing với click filter

User đang có `filters.query=''`, gõ `angular` nhưng mới 100 ms (chưa hết 250 ms debounce), rồi chọn `level='advanced'`. Product muốn HTTP mới dùng **cả** text `angular` và level `advanced` ngay, chỉ **một GET**.

Thiết kế một command kết hợp, nêu vì sao `setQuery` rồi `setLevel` liên tiếp có thể tạo hai GET. Viết expected params và test không có GET typing trễ khi timer cũ hoàn tất.

### Bài 14 — Cache key, sorting và user context

Hai request đều có `q=angular` nhưng một request ở page 1/topic Angular và một request ở page 2/topic RxJS. Vì sao cache theo query string đơn lẻ sai? Đề xuất key bao gồm tất cả chiều ảnh hưởng dữ liệu và context user/tenant.

Giải thích vì sao `[...items].sort(...)` trên page 2 **không** bảo đảm phân trang theo tên A–Z đúng trên toàn bộ danh sách. Cần backend làm gì?

### Bài 15 — Thiết kế ma trận tests cho một PR

Một PR thay implementation từ component subscription thủ công sang SignalStore hoặc NgRx Effects. Hãy đề xuất ma trận test ở ba tầng: **pure state/commands**, **HTTP stream**, **component UI**. Ma trận phải chứa ít nhất mười hợp đồng, gồm success/empty/error, paging, filter reset, Cancel, Retry, latest-wins, out-of-range, invalid payload, debounce Reset và destroy. Nêu ít nhất ba thay đổi sai mà suite phải bắt và hai chi tiết implementation không nên khóa bằng test source text.

## 22. Đáp án gợi ý và cách tự đối chiếu

### Bài 1 — Snapshot filters và request

GET mong đợi:

```http
GET /api/courses?q=rxjs&level=intermediate&topic=rxjs&sort=title&page=2&pageSize=5
```

`reload()` chụp `{...filters,id:++requestId}`, sau đó đặt `result.phase='loading'`, `items=[]`, `total=0`, `error=null` và `activeRequestId=id` trước khi phát event. HTTP dùng chính snapshot `LoadCommand` này, không đọc `filters()` ở các thời điểm khác nhau trong callback. Khi filter/page thay đổi giữa request, HTTP cũ bị unsubscribe và result cũ không được nhận.

### Bài 2 — Tổng trang từ tổng bản ghi

Với `pageSize=10`:

| `total` | `lastPage(total,10)` |
| ---: | ---: |
| 0 | 1 — trang rỗng canonical |
| 1 | 1 |
| 10 | 1 |
| 11 | 2 |
| 47 | 5 |

Với `total=47`, nếu bốn trang trước có đủ 10 items, trang cuối (5) có **7 Course**. Nếu API cho phép page chưa đầy, số items thực có thể khác, nhưng trang cuối vẫn tính theo `total`. `items.length` chỉ đo số item **trang hiện tại**.

### Bài 3 — Ba kết cục khác nhau

Sau loading:

| Response | Phase | Items | Total | Error | Active ID |
| --- | --- | --- | ---: | --- | --- |
| 200 có C-101/C-102 | `ready` | Hai Course | 23 | `null` | `null` |
| 200 `[]` + 0 | `empty` | `[]` | 0 | `null` | `null` |
| HTTP 503 | `error` | `[]` | 0 theo policy clear-on-load | Message an toàn | `null` |

HTTP 503 không phải “không có kết quả”; đó là không tải thành công. UI cần nút Retry và thông báo lỗi. Nếu muốn giữ items cũ sau lỗi, dùng policy stale-while-revalidate với metadata, không tự gán data cũ là kết quả hiện tại.

### Bài 4 — Filter thay đổi reset trang

`page=1`, `level='advanced'`, query/topic/sort/size còn như cũ. GET page 3 pending phải có `cancelled===true` (client subscription). Một GET mới mang `level=advanced&page=1` xuất hiện ngay, Store `phase='loading'` và `activeRequestId` mới.

Assertions:

```ts
store.setLevel('advanced');
expect(oldPage3.cancelled).toBeTrue();
expect(store.filters().page).toBe(1);
expect(store.filters().level).toBe('advanced');
expect(store.result().phase).toBe('loading');
expectGet({ level: 'advanced', page: 1 });
```

Ở đây `oldPage3` là TestRequest đã được match bằng `expectGet` trước khi chọn level. `expectGet` dùng helper trong mục 12. Không flush request mới nếu chỉ muốn kiểm loading pending; nhưng khi kết thúc test phải flush hoặc kiểm có teardown.

### Bài 5 — Điều hướng hợp lệ

`total=24,pageSize=10` → 3 trang. Từ page 1:

1. Next → GET page 2; sau success có Previous/Next enabled.
2. Next → GET page 3; sau success có Previous enabled, Next disabled.
3. Next lần nữa → no-op, không GET.
4. Previous → GET page 2.
5. `goToPage(0)` hoặc `goToPage(2.5)` → no-op, không GET.

Trên page 1, Previous disabled. Trong lúc GET pending, cả hai nút disabled theo lab, dù trước đó có pageCount từ response cũ. Chỉ dùng `total` đã nhận khi ở ready/empty.

### Bài 6 — Debounce và Reset

Lần gõ cuối ở **200 ms**, timer 250 ms được khởi tạo lại, nên query `angular` được chấp nhận tại **450 ms** nếu không có event khác.

Ở ca Reset tại 125 ms, `emitEvent:false` chỉ ngăn phát **một sự kiện mới** khi gán input rỗng; nó **không hủy timer đang chờ của sự kiện `angular` đã phát**. Cần `resetTyping$.next()` để hủy inner timer, sau đó reset FormControl và Store:

```ts
input.value = 'angular';
input.dispatchEvent(new Event('input'));
tick(125);

component.onReset();
const resetGet = expectCatalogGet('');

tick(250);
http.expectNone(req =>
  req.method === 'GET' && req.url === '/api/courses'
);

resetGet.flush({ items: [], total: 0 });
```

Đoạn này nằm trong `fakeAsync` với component fixture và HTTP test backend đã setup. Kết quả phải là **một GET reset mặc định**, không có GET `q=angular` phát muộn.

### Bài 7 — HTTP 503, Retry cùng query

GET đầu `id=11`: `loading → error`, `error='Máy chủ đang gặp sự cố.'`, `activeRequestId=null`. `setQuery('angular')` có thể return sớm vì query đã là `angular`; đó là **state update no-op** hợp lệ.

`retry()` lại tạo `id=12` và GET cùng params:

```text
GET #11 angular -> HTTP 503 -> error
Retry click     -> GET #12 angular -> loading
GET #12 200     -> ready hoặc empty
```

Nếu `catchError` đặt ngoài stream theo cách làm outer complete, `expectGet` ở lần Retry sẽ fail vì Store vào loading nhưng **không có HTTP request**. Test này bắt lỗi mạnh hơn việc spy tên `catchError`.

### Bài 8 — Cancel và tính hợp lệ result

`store.cancel()` trong lúc loading phải cho `phase='cancelled'`, `activeRequestId=null` và `pending.cancelled===true`. Sau đó `store.retry()` tạo ID mới và GET mới, thành công được commit. Response từ SDK cũ đến muộn phải bị từ chối nếu ID hoặc snapshot filter không còn khớp active state.

`TestRequest.cancelled` chỉ xác minh HttpClient subscription bị unsubscribe **ở client**; server có thể đã nhận và xử lý request. Không được kết luận backend transaction rollback hay một Promise không hỗ trợ abort đã thực sự dừng.

### Bài 9 — Latest-wins và snapshot

Sau T3, state đúng là:

```text
filters.query = angular
filters.topic = ngrx
filters.page = 1
result.phase = ready
result.items = [N-1]
result.total = 1
```

`switchMap` phải unsubscribe GET A khi B được phát, test `requestA.cancelled===true`. Khi result từ nguồn ngoài RxJS xuất hiện ở T4, chỉ nhận nếu `activeRequestId` còn trùng ID và snapshot query/topic/page/pageSize/sort/level còn hợp lệ. Ở T4, state đã ready và active ID null nên phải bỏ. Chỉ kiểm `query==='angular'` sai vì **A và B có cùng query nhưng khác topic, page và ID**.

### Bài 10 — Auto-clamp

`ceil(12/5)=3`. Khi GET page 4 trả total 12/items[], Store nhận biết page 4 vượt lastPage:

```text
page 4 response total12
-> filter.page=3
-> new requestId
-> GET page=3,pageSize=5
-> response [C-11,C-12],total12
-> ready, page=3, pageCount=3, canNext=false
```

Khi GET ở **page 2** trả `{items:[],total:12}`, page 2 vẫn nằm trong phạm vi 1–3. Đây là response mâu thuẫn theo contract lab, nên `error='Dữ liệu phân trang không nhất quán.'`. Không tự clamp về page 1 hoặc báo bộ lọc không có kết quả vì `total>0`.

### Bài 11 — Payload và quyền sở hữu dữ liệu

Payload đầu `{items:[],total:0}` hợp lệ. Payload thứ hai có `total` string, không phải integer → lỗi schema. Payload thứ ba có ID `C-1` trùng trong cùng page → lỗi dữ liệu không nhất quán. `HttpClient.get<CatalogPage>` chỉ khai báo kiểu **compile-time**, không runtime-validate JSON.

Một test ownership:

```ts
const payload = {
  items: [course('C-101')],
  total: 1
};

store.start();
expectGet().flush(payload);

expect(store.result().items).not.toBe(payload.items);
expect(store.result().items[0]).not.toBe(payload.items[0]);

payload.items[0] = course('C-CHANGED');
expect(store.result().items[0].id).toBe('C-101');
```

Adapter copy theo schema cho Course nên người giữ reference payload không thể mutate object state qua cùng alias. Nếu Course có nested metadata, cần copy nested fields và thêm tests tương ứng.

### Bài 12 — Owner scope và destroy

Test:

```ts
const fixture = TestBed.createComponent(CatalogComponent);
fixture.detectChanges(); // Gửi GET đầu.
const pending = http.expectOne(req =>
  req.method === 'GET' && req.url === '/api/courses'
);

fixture.destroy();
expect(pending.cancelled).toBeTrue();
```

`CatalogStore` được provide ở component nên `DestroyRef`/`takeUntilDestroyed` gắn với component lifetime; khi destroy, outer subscription unsubscribe và HTTP inner bị dừng. Nếu Store root-scoped, route/component destroy **không tự hủy** root Store. Component phụ tự Cancel có thể vô tình hủy request còn được component chủ sở hữu khác sử dụng; cần owner token hoặc route/context coordinator.

### Bài 13 — Gộp pending text và level thành một command

Trong Store, tạo `setQueryAndLevel(raw,level)`:

```ts
setQueryAndLevel(raw: string, level: LevelFilter): void {
  const old = this.writableFilters();
  const query = normalizedQuery(raw);
  if (old.query === query && old.level === level) return;

  this.writableFilters.set({
    ...old,
    query,
    level,
    page: 1
  });
  this.reload();
}
```

Ở component, handler level click **hủy timer typing đang chờ trước**:

```ts
this.resetTyping$.next();
this.store.setQueryAndLevel(
  this.queryControl.value,
  'advanced'
);
```

Đoạn này giả định đã validate selected value là `advanced` và thuộc handler component. Expected GET:

```http
GET /api/courses?q=angular&level=advanced&topic=all&sort=newest&page=1&pageSize=10
```

Chỉ **một** GET được gửi. Nếu gọi `setQuery` rồi `setLevel`, cả hai methods có thể gọi `reload()`, tạo hai GET liền nhau; `switchMap` hủy cái trước nhưng vẫn phát sinh overhead. Test gọi handler sau 100 ms typing, `expectOne` cho GET gộp, sau `tick(250)` `expectNone` không còn GET từ text pending.

### Bài 14 — Cache key và sorting toàn cục

Key theo filter/paging:

```ts
const key = JSON.stringify([
  context.tenantId,
  context.userId,
  context.permissionScope,
  context.epoch,
  filters.query,
  filters.level,
  filters.topic,
  filters.sort,
  filters.page,
  filters.pageSize
]);
```

Không đặt raw access token vào key/log. Khi auth đổi, cache phải clear hoặc partition. Cache chỉ theo `query` sẽ trộn trang 1 với trang 2 và kết quả topic khác, tạo sai dữ liệu nghiêm trọng.

`[...items].sort(...)` trên page 2 chỉ đổi thứ tự **những item đã nằm trong page 2**. Nếu Course A có title đứng đầu toàn bộ danh sách nhưng backend trả nó ở page 3 trước khi client sort, nó sẽ không tự chuyển về page 1. Backend phải lọc/sort toàn bộ kết quả trước phân trang và dùng tie-break ổn định (ví dụ title rồi ID).

### Bài 15 — Ma trận kiểm thử chịu được refactor

| Tầng | Hợp đồng | Công cụ |
| --- | --- | --- |
| State/commands | Đổi filter reset page=1 | Signal Store unit |
| State/commands | Thay pageSize reset page=1 | Signal Store unit |
| State/commands | Page không nguyên/sai bounds là no-op | Signal Store unit |
| State/commands | Retry same query tạo ID mới | Signal Store unit/integration |
| State/commands | Stale result không commit | Identity guard/reducer test |
| HTTP stream | Initial GET đúng params | HttpTestingController |
| HTTP stream | 200 có items → ready | Flush success |
| HTTP stream | 200 `[]` total0 → empty | Flush empty |
| HTTP stream | HTTP 503 → error; Retry vẫn chạy | Flush error rồi success |
| HTTP stream | A→B: A canceled | `TestRequest.cancelled` |
| HTTP stream | Cancel→Retry tạo GET mới | HTTP integration |
| HTTP stream | Total giảm: auto-clamp và GET lastPage | Hai lần `flush` |
| HTTP stream | Payload JSON sai → error | Flush invalid data |
| UI | Typing debounce 250 ms | `fakeAsync/tick` hoặc virtual scheduler |
| UI | Reset hủy timer text cũ | Click Reset, tick và `expectNone` |
| UI | Next/Previous disabled ở bounds | Component fixture/DOM |
| UI | Loading/empty/error hiển thị đúng | Component fixture |
| Lifecycle | Destroy component hủy GET | Fixture.destroy + `cancelled` |

Ba implementation sai cần bị bắt:

1. Đổi `switchMap` thành `mergeMap` cho search latest-wins mà không có cancellation khác: GET A không hủy.
2. Đặt `catchError` sai ngoài long-lived command stream: sau HTTP 503, Retry không tạo GET.
3. Bỏ `resetTyping$.next()`: text cũ có thể phát muộn sau Reset và ghi đè bộ lọc.

Các thay đổi sai khác cũng đáng test: bỏ reset page sau filter; tính pageCount bằng items.length; coi 200 total0 là lỗi; bỏ out-of-range clamp; nhận response sai schema; quên cleanup khi component destroy.

Hai chi tiết **không nên khóa**: tên/chuỗi các RxJS operators khi implementation khác vẫn cho cùng timing/cancellation; số lần nội bộ `set`/`patchState` nếu state transitions và effect semantics vẫn đúng. Ngược lại, **250 ms debounce**, **không có duplicate GET**, **Cancel thật sự unsubscribe**, và **tổng trang đúng** là các hợp đồng được phép khóa trong tests.

## 23. Tổng kết và checklist lab

### 23.1. Tám quy tắc chính

1. **Filter là Signal state, Retry là event.** Tái ghi cùng query không phải một cơ chế làm mới đáng tin cậy.
2. **Dữ liệu phân trang phải từ server.** `total` là tổng số bản ghi đã lọc, `items` chỉ là một page; sort cũng phải xảy ra ở backend nếu muốn thứ tự toàn cục.
3. **Đổi filter/sort/size ⇒ page=1.** Không gửi page cũ dưới bộ lọc mới, không tự dùng dữ liệu của một query khác.
4. **Request snapshot và identity bảo vệ consistency.** `switchMap` unsubscribe GET cũ, `activeRequestId` và filter snapshot chặn result lỗi thời.
5. **Loading/ready/empty/error/cancelled phải phân biệt.** `items=[]` không đủ làm state machine.
6. **Chỉ debounce typing.** Filter/page/Cancel/Retry có semantics riêng; Reset phải hủy cả text đang pending.
7. **Tổng trang có thể giảm.** Clamp theo `total` server, refetch trang cuối hợp lệ; response rỗng mâu thuẫn trên trang hợp lệ là error theo contract.
8. **Test cả state, HTTP và UI.** Assert loading trước flush, URL/params, cancellation, retry, invalid schema, component destroy và route ownership.

### 23.2. Checklist kết thúc bài

| Câu hỏi | Tiêu chí hoàn thành |
| --- | --- |
| Filter có là nguồn sự thật riêng? | `CatalogFilters` trong private Signal |
| Có phân biệt event và state? | Retry/Cancel là commands độc lập |
| Có đủ query/level/topic/sort/page/pageSize? | Đúng URL và model |
| HTTP payload được validate runtime? | `get<unknown>` + parse |
| Có server-side page/total? | `pageCount=ceil(total/pageSize)` |
| Đổi filter về page 1? | Test cả level/topic/sort/pageSize/query |
| Có chặn trang 0, NaN, page vượt max? | Guard trước reload |
| Có latest-wins và teardown? | `switchMap` + `TestRequest.cancelled` |
| Có result acceptance guard? | Request ID + filter snapshot |
| Error không làm chết luồng? | HTTP 503 rồi Retry thành công |
| Empty khác error? | 200 total0 → empty |
| Cancel không giết khả năng Retry? | Cancel→Retry GET mới |
| Input debounce đúng 250 ms? | Test virtual time |
| Reset hủy text chờ? | Timer cancel, không GET muộn |
| Tổng trang giảm xử lý đúng? | Page 4→3 theo total |
| API không giữ alias mutable? | Defensive snapshot/test |
| Component OnPush đọc Signals? | Có, không ép render thủ công |
| Store lifetime phù hợp? | Component-scoped, destroy hủy HTTP |
| Caching/context nếu mở rộng đã có key đầy đủ? | Có filter/page/user/epoch |
| Test không chỉ sao chép operators? | Given–When–Then theo behavior |

### 23.3. Khi nào bài lab được coi là thành công?

Bạn đã đạt mục tiêu nếu có thể chứng minh bằng test rằng:

```text
Initial view       -> loading -> ready/empty
Type stable query  -> GET after 250ms
Change level/topic -> page=1, old GET canceled
Go to page N       -> GET page=N, no client slicing
HTTP error         -> error, not empty
Manual Retry       -> new GET with same filters
Cancel             -> HTTP unsubscribe, no stale commit
Total reduced      -> clamp and refetch valid last page
Reset during typing-> pending text does not override reset
Destroy owner      -> pending HTTP canceled
```

Điểm khó nhất không phải viết `signal` hay `switchMap`, mà là **giữ một hợp đồng nhất quán giữa điều kiện lọc, trang đang xem, request còn hiệu lực và dữ liệu server mới nhất**. Một bộ test deterministic nên bắt được regression về thời điểm hủy và nhận result, đồng thời không fail chỉ vì bạn đổi cách triển khai mà vẫn giữ các bảo đảm ấy.

## Tài liệu tham khảo

- [Angular — Signals](https://angular.dev/guide/signals): writable Signal, `computed`, dependency tracking và equality.
- [Angular — RxJS interoperability](https://angular.dev/ecosystem/rxjs-interop): `toObservable`, `toSignal`, `takeUntilDestroyed` và injection context.
- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests): HttpClient Observables, query params và cancellation.
- [Angular — Testing HTTP requests](https://angular.dev/guide/http/testing): `provideHttpClientTesting`, `HttpTestingController`, `expectOne`, `flush`, `verify` và `cancelled`.
- [Angular — HttpParams](https://angular.dev/api/common/http/HttpParams): immutable query parameter builder.
- [Angular — Reactive forms](https://angular.dev/guide/forms/reactive-forms): `FormControl.valueChanges` và forms state.
- [Angular — Component lifecycle](https://angular.dev/guide/components/lifecycle): ngOnInit/destroy và lifecycle owner.
- [Angular — OnPush change detection](https://angular.dev/best-practices/skipping-subtrees): component checks và Signals.
- [Angular — Testing](https://angular.dev/guide/testing): TestBed, component fixtures và timing.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap): latest-wins/hủy inner trước khi subscribe inner mới.
- [RxJS — takeUntil](https://rxjs.dev/api/operators/takeUntil): dừng inner theo notifier.
- [RxJS — catchError](https://rxjs.dev/api/operators/catchError): recovery và scope lỗi.
- [RxJS — debounceTime](https://rxjs.dev/api/operators/debounceTime): debounce typing và scheduler.
- [RxJS — Subject](https://rxjs.dev/guide/subject): luồng events/commands.
- [RxJS — distinctUntilChanged](https://rxjs.dev/api/operators/distinctUntilChanged): dedupe state emissions và giới hạn với event semantics.
- [RxJS — throwIfEmpty](https://rxjs.dev/api/operators/throwIfEmpty): complete không phát dữ liệu.
- [RxJS — timeout](https://rxjs.dev/api/operators/timeout): giới hạn chờ theo policy.
- [RxJS — Marble testing](https://rxjs.dev/guide/testing/marble-testing): `TestScheduler.run` và virtual time.
- [NgRx — Store](https://ngrx.io/guide/store): reducer, actions, selectors và `Store.selectSignal`.
- [NgRx — Effects](https://ngrx.io/guide/effects): side effects dựa trên actions, flattening và error handling.
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store): `withState`, `withMethods`, `patchState` và `withComputed`.
- [NgRx — RxJS integration](https://ngrx.io/guide/signals/rxjs-integration): `rxMethod`.
- [MDN — URLSearchParams](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams): query parameter semantics.
- [MDN — Array.prototype.slice](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Array/slice): client-side slicing và giới hạn khi server pagination.
- [TypeScript — Narrowing](https://www.typescriptlang.org/docs/handbook/2/narrowing.html): kiểm union values từ DOM/API.












