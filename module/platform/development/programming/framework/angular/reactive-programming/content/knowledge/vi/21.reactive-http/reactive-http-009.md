# Phân trang, tải thêm và đồng bộ bộ lọc với kết quả

## Mục tiêu học tập

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, Angular kết hợp **Signals, RxJS và NgRx** để tổ chức trạng thái và luồng sự kiện, xử lý dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy yêu cầu lỗi thời và kiểm thử chuyển đổi trạng thái. Khi danh sách trên server có nhiều bản ghi, ứng dụng thường phải hỗ trợ **phân trang**, **tải thêm**, **tìm kiếm**, **lọc** và **sắp xếp**. Các thao tác này liên hệ chặt chẽ: dữ liệu của trang 2 với bộ lọc A **không được cộng vào** dữ liệu của bộ lọc B.

Bài thuộc chương **HTTP phản ứng**, với đề mục **“Phân trang, tải thêm và đồng bộ bộ lọc với kết quả”**. Trọng tâm không chỉ là gửi đúng `GET`, mà là mô hình hóa **danh tính truy vấn**, **quy tắc thay thế hay cộng dồn kết quả**, **trạng thái đang tải**, **hủy request cũ** và **kiểm thử khi phản hồi đến không đúng thứ tự**.

Sau bài này, bạn có thể:

1. Phân biệt **phân trang theo số trang (page/offset)** với **tải thêm theo cursor**, và chọn cách hiển thị tương ứng.
2. Xây một **query key** từ tất cả tham số ảnh hưởng đến tập kết quả: từ khóa, danh mục, thứ tự sắp xếp, kích thước trang và phạm vi người dùng khi cần.
3. Thiết kế thao tác **đổi bộ lọc → reset trang/cursor/danh sách** như một chuyển đổi trạng thái nhất quán.
4. Sử dụng `switchMap` để bỏ chuỗi request cũ khi query đổi và `exhaustMap` để không gửi chồng nhiều request “Tải thêm”.
5. Quản lý `loading`, `loadingMore`, `ready`, `error`, `hasMore`, dữ liệu rỗng và retry mà không đánh mất các trang đã tải thành công.
6. Đưa kết quả RxJS vào Signals bằng `toSignal`, dẫn xuất bằng `computed`, hoặc triển khai tương đương với NgRx action/effect/reducer.
7. Viết kiểm thử xác định bằng `HttpTestingController`: đúng tham số, tải nhiều trang, đổi lọc giữa chừng, request bị hủy, lỗi rồi thử lại.

> **Bất biến trung tâm:** mọi bản ghi trong danh sách đang hiển thị phải thuộc **cùng một truy vấn hiện hành**. Đổi từ khóa, danh mục hoặc cách sắp xếp thì những trang đã tải cho truy vấn cũ phải được loại bỏ khỏi view hoặc đánh dấu rõ ràng là dữ liệu cũ, không trộn âm thầm.

## 1. Hai hành vi trông giống nhau nhưng có hợp đồng khác nhau

Giả sử backend có danh sách khóa học:

```text
GET /api/courses?q=angular&category=all&sort=recent&page=2&pageSize=10

hoặc

GET /api/courses?q=angular&category=all&sort=recent&cursor=abc&pageSize=10
```

Cả hai đều yêu cầu thêm một phần dữ liệu, nhưng UI thường có hai hợp đồng:

| Tiêu chí | Phân trang theo số trang | Tải thêm / infinite list |
| --- | --- | --- |
| Tương tác | Chọn trang 1, 2, 3… | Nút “Tải thêm” hoặc cuộn |
| Trạng thái chính | `pageIndex` và `items` của một trang | `items` tích lũy, `nextCursor` |
| Khi tải trang kế | **Thay** danh sách cũ | **Nối/gộp** dữ liệu mới |
| Khi đổi bộ lọc | `pageIndex = 1`, tải trang đầu | Bỏ tập tích lũy/cursor cũ, tải trang đầu |
| Cách ngăn race | `switchMap` theo query gồm page | `switchMap` theo filter, `exhaustMap`/chính sách phù hợp theo load-more |
| Có thể nhảy trực tiếp trang 10? | Thường có, nếu API hỗ trợ | Không nhất thiết, vì cần cursor của trang trước |
| Ngữ nghĩa “hết dữ liệu” | Dựa vào `totalPages/totalCount` nếu backend trả | Dựa vào `nextCursor === null` hoặc `hasMore` của backend |
| Ổn định khi dữ liệu server thay đổi | Offset có thể lặp/bỏ sót mục nếu tập thay đổi | Cursor ổn định hơn trong nhiều hệ thống, nhưng phụ thuộc hợp đồng backend |

**Không có toán tử RxJS nào tự biết phải thay thế hay nối mảng**. Đó là quyết định nghiệp vụ do mô hình trạng thái của ứng dụng đặt ra.

### 1.1. Hai sơ đồ trạng thái

```text
Phân trang số trang:
  [q=angular, page=1] ──HTTP──> [items trang 1]
  [q=angular, page=2] ──HTTP──> [items trang 2]  (thay trang 1)
  [q=rxjs,    page=1] ──HTTP──> [items trang 1]  (reset page)

Tải thêm bằng cursor:
  [q=angular, cursor=null] ─HTTP──> [A1,A2], cursor="c2"
  [q=angular, cursor=c2]   ─HTTP──> [A3,A4], cursor=null
                                   [A1,A2,A3,A4] (cộng dồn)
  [q=rxjs, cursor=null]    ─HTTP──> [R1,R2]      (reset tất cả A)
```

### 1.2. Dữ liệu đã tải và bộ lọc đang chọn là hai chuyện

Người dùng có thể đã chọn bộ lọc mới **ngay lúc click**, trong khi Observable của request mới chỉ phát sau vòng ổn định của Signal hoặc sau `debounceTime`. Nếu UI đọc `selectedFilters` mới nhưng vẫn hiển thị `items` cũ dưới nhãn mới, đó là lỗi đồng bộ giữa **query** và **kết quả**.

Một cách phòng ngừa là gắn **query key** vào mọi trạng thái kết quả. Khi key của trạng thái đang giữ khác key của bộ lọc hiện tại, view tạm biểu diễn `loading/empty` hoặc trạng thái stale rõ ràng cho đến khi request mới có hiệu lực.

## 2. Thiết kế query key trước khi viết HTTP

### 2.1. Phân biệt nguồn và giá trị dẫn xuất

Trạng thái nguồn cho danh sách khóa học:

```ts
type Category = 'all' | 'angular' | 'rxjs' | 'ngrx';
type Sort = 'recent' | 'title';

interface Filters {
  readonly term: string;
  readonly category: Category;
  readonly sort: Sort;
}
```

`term`, `category` và `sort` là **ý định người dùng**. Còn `queryKey` là giá trị dẫn xuất từ các trường ảnh hưởng tới response.

```ts
function normalizedFilters(filters: Filters): Filters {
  return {
    term: filters.term.trim(),
    category: filters.category,
    sort: filters.sort
  };
}

function keyOf(filters: Filters): string {
  const normalized = normalizedFilters(filters);

  // Tuple có thứ tự cố định; không ghép chuỗi mơ hồ bằng dấu ":".
  return JSON.stringify([
    normalized.term,
    normalized.category,
    normalized.sort
  ]);
}
```

Nếu server coi từ khóa không phân biệt chữ hoa/thường, có thể chuẩn hóa `toLocaleLowerCase`; nếu server có phân biệt chữ hoa/thường, **không tự ép về chữ thường**. Cách tạo key phải nhất quán với hợp đồng truy vấn backend.

### 2.2. Những tham số nào cần có trong key?

| Tham số | Có ảnh hưởng tập response? | Hệ quả |
| --- | --- | --- |
| `term` | Có | Đổi từ khóa phải reset trang/tập tích lũy |
| `category` | Có | Không cộng khóa học danh mục khác vào tập hiện tại |
| `sort` | Có | Cursor cũ theo thứ tự cũ thường không hợp lệ |
| `pageSize` | Thường có | Nếu có thể đổi size, nên đưa vào key và reset |
| `locale` | Có khi nội dung/ngôn ngữ do server quyết định | Cần phân tách response theo locale |
| `tenantId/userId` | Có nếu dữ liệu riêng tư | Không chia sẻ cache qua ranh giới danh tính |
| `cursor` | Định danh **trang tiếp theo**, không phải bộ lọc gốc | Không dùng cursor cũ khi filter key đổi |
| `pageIndex` | Định danh **trang** ở chế độ thay trang | Cần có trong key của yêu cầu trang cụ thể |

Ở ví dụ tiếp theo, `pageSize` cố định là 10, API là danh sách khóa học công khai, nên filter key gồm `term/category/sort`. Với dự án thật, bổ sung mọi tham số làm thay đổi cách server chọn bản ghi.

### 2.3. Tránh ghép key dễ đụng nhau

```ts
// Không đáng tin khi giá trị chứa ký tự phân cách:
const badKey = term + ':' + category + ':' + sort;

// Ổn hơn với tập trường đã biết và thứ tự cố định:
const key = JSON.stringify([term, category, sort]);
```

Key được dùng để **so sánh danh tính truy vấn trong client**, không thay cơ chế xác thực/phân quyền. Không ghi log các key có thông tin cá nhân hoặc bí mật không cần thiết.

## 3. Phân trang theo số trang: thay thế kết quả với `switchMap`

Ở chế độ “Trang 1 / Trang 2”, mỗi lần đổi trang hoặc filter nên tải **một trang**. Cấu trúc hợp lý là một **query object có cả filter và page**; mỗi command cập nhật object này theo đúng bất biến.

### 3.1. Reset page trong cùng một lần cập nhật filter

```ts
import { signal } from '@angular/core';

interface PageQuery {
  readonly term: string;
  readonly category: Category;
  readonly sort: Sort;
  readonly pageIndex: number; // Bắt đầu từ 1.
  readonly pageSize: number;
}

const query = signal<PageQuery>({
  term: '',
  category: 'all',
  sort: 'recent',
  pageIndex: 1,
  pageSize: 10
});

function changeCategory(category: Category): void {
  query.update(current => ({
    ...current,
    category,
    pageIndex: 1
  }));
}

function goToPage(pageIndex: number): void {
  if (!Number.isSafeInteger(pageIndex) || pageIndex < 1) return;

  query.update(current => ({ ...current, pageIndex }));
}
```

Đổi category và reset page **trong một `update`** tránh tạo trạng thái trung gian “category mới nhưng vẫn ở page 8”. Nếu cập nhật bằng hai Signal độc lập và hai lệnh `set` khác nhau, có thể có emission trung gian hoặc logic phụ phải đoán khi nào mọi trường đã sẵn sàng.

### 3.2. HTTP theo query thay cả trang

```ts
import { HttpClient } from '@angular/common/http';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';

interface Course {
  readonly id: string;
  readonly title: string;
}

interface NumberedPage {
  readonly items: readonly Course[];
  readonly totalPages: number;
  readonly totalCount: number;
}

type PageState =
  | { kind: 'loading'; query: PageQuery }
  | { kind: 'ready'; query: PageQuery; page: NumberedPage }
  | { kind: 'error'; query: PageQuery; message: string };

// Giả định đoạn này nằm trong field initializer của component/service,
// có HttpClient "http" và Signal "query" được tạo trước đó.
const pageState$ = toObservable(query).pipe(
  distinctUntilChanged((a, b) =>
    JSON.stringify(a) === JSON.stringify(b)
  ),
  switchMap(current =>
    http.get<NumberedPage>('/api/courses', {
      params: {
        q: current.term.trim(),
        category: current.category,
        sort: current.sort,
        page: String(current.pageIndex),
        pageSize: String(current.pageSize)
      }
    }).pipe(
      map((page): PageState => ({
        kind: 'ready',
        query: current,
        page
      })),
      startWith({
        kind: 'loading',
        query: current
      } as PageState),
      catchError(() => of<PageState>({
        kind: 'error',
        query: current,
        message: 'Không tải được trang hiện tại.'
      }))
    )
  )
);

const pageState = toSignal(pageState$, {
  initialValue: { kind: 'loading', query: query() } as PageState
});
```

Trong đoạn trên, `switchMap` **thay Observable HTTP của cả truy vấn**. Khi người dùng chuyển từ trang 2 sang trang 3, kết quả trang 2 chưa hoàn tất không được ghi đè trang 3 sau thời điểm truy vấn mới đến `switchMap`.

`PageState` gắn `query` với response để UI và test kiểm tra đúng trang. Khi cần tránh hiển thị trạng thái cũ trong khoảng ổn định Signal, có thể tạo một `computed` so sánh key của `pageState().query` với `query()` hiện tại và hiển thị loading khi khác nhau.

### 3.3. Vấn đề “totalPages đổi theo filter”

Backend có thể trả:

```text
category=all,  page=8, totalPages=12
category=rxjs, page=1, totalPages=2
```

Nếu đổi sang `rxjs` nhưng vẫn giữ `page=8`, người dùng có thể thấy danh sách rỗng và tưởng không có khóa học. **Reset pageIndex về 1 khi filter/sort đổi** là quy tắc UI đúng trong đa số màn hình.

Khi dữ liệu bị xóa khiến page hiện tại vượt `totalPages` dù filter không đổi, có thể điều hướng về trang hợp lệ cuối cùng theo chính sách. Đừng điều chỉnh bằng một `effect` vô điều kiện chạy mỗi khi response đến mà gây vòng lặp query; hãy kiểm soát rõ trường hợp “page yêu cầu không còn hợp lệ”.

## 4. Tải thêm bằng cursor: hai tầng điều phối

Chế độ tải thêm có hai lớp thay đổi:

1. **Bộ lọc thay đổi**: phải bỏ toàn bộ danh sách/cursor cũ và hủy request cũ.
2. **Người dùng bấm tải thêm** trong **cùng bộ lọc**: lấy cursor kế tiếp rồi nối dữ liệu, không gửi chồng nhiều request cho cùng cursor.

Hai tầng đó gợi ý kiến trúc:

```mermaid
flowchart TD
  Q["Filters Signal: term/category/sort"] --> O["toObservable(filters)"]
  O --> D["distinctUntilChanged theo filter key"]
  D --> SW["switchMap: tạo scope mới cho mỗi filter key"]
  MORE["loadMore$: event"] --> START["startWith: tải trang đầu"]
  SW --> START
  START --> EX["exhaustMap: một HTTP tại một thời điểm"]
  EX --> HTTP["GET /api/courses?cursor=..."]
  HTTP --> MERGE["Gộp dữ liệu theo id + cập nhật cursor"]
  MERGE --> STATE["LoadState Observable"]
  STATE --> TS["toSignal: một lần"]
  TS --> VIEW["computed: kiểm tra key hiện tại"]
  VIEW --> UI["Template"]
```

### 4.1. Vì sao `switchMap` ở ngoài?

Bộ lọc `angular` và `rxjs` là hai **scope kết quả khác nhau**. Nếu người dùng đang tải trang 3 của `angular` rồi chuyển sang `rxjs`, HTTP trang 3 cũ cần bị hủy và không được nối vào danh sách mới.

`switchMap` theo **filter key** đảm bảo mỗi scope mới có state tích lũy mới và bỏ subscription của scope trước.

### 4.2. Vì sao `exhaustMap` ở trong?

Trong một scope, nút “Tải thêm” có thể bị bấm hai lần rất nhanh trước khi HTTP đầu hoàn tất.

- `mergeMap`: có thể gửi hai request với **cùng cursor**, gây trang trùng hoặc thứ tự khó kiểm soát.
- `concatMap`: xếp hàng hai lượt click; lượt thứ hai có thể vô tình tải thêm trang khác dù người dùng chỉ bấm trùng.
- `switchMap`: click thứ hai có thể hủy request đang tải, không mong muốn trong UX “thêm một trang”.
- `exhaustMap`: trong khi một trang đang tải, **bỏ qua click mới**; khi hoàn tất, cho phép click kế tiếp lấy cursor mới.

**Đổi bộ lọc vẫn phải hủy được request cũ.** Do `exhaustMap` nằm **bên trong `switchMap`**, việc đổi filter sẽ unsubscribe toàn bộ inner scope, bao gồm HTTP đang chờ.

### 4.3. Không nối response theo thứ tự “ai về trước”

Giả sử người dùng ở `q=angular` và nhận trang 1 `A1,A2`. Nếu trang 2 được tải chồng hai lần và một request trả `A3,A4` còn request kia trả cũng `A3,A4`, phép nối đơn thuần sẽ tạo bản sao. Nếu request từ filter cũ trả sau khi filter mới đã tạo danh sách mới, kết quả còn có thể bị **trộn bộ lọc**.

Cần đồng thời có:

- **Điều phối concurrency**: một trang đang tải trong một scope.
- **Danh tính query**: response không thể vượt qua scope bị thay thế.
- **Chính sách gộp dữ liệu**: khử trùng theo ID hoặc xử lý theo hợp đồng backend.
- **Cơ chế hết dữ liệu**: dựa vào `nextCursor`/`hasMore` chứ không chỉ nhìn độ dài response.

## 5. Hợp đồng HTTP cursor và mô hình trạng thái

Giả định backend trả:

```ts
interface Course {
  readonly id: string;
  readonly title: string;
  readonly category: string;
}

interface CoursePage {
  readonly items: readonly Course[];
  readonly nextCursor: string | null;
}
```

Ví dụ response trang đầu:

```json
{
  "items": [
    { "id": "a1", "title": "Angular Signals", "category": "angular" },
    { "id": "a2", "title": "Angular Reactive Forms", "category": "angular" }
  ],
  "nextCursor": "cursor-page-2"
}
```

Trang sau:

```json
{
  "items": [
    { "id": "a3", "title": "Angular RxJS", "category": "angular" }
  ],
  "nextCursor": null
}
```

Backend phải bảo đảm cursor gắn với query/filter/sort tương ứng; không được tùy tiện tái sử dụng cursor giữa hai query khác nhau. Nếu dữ liệu thay đổi liên tục, server phải định nghĩa cursor ổn định theo thứ tự nào, hoặc nêu rõ nguy cơ thiếu/trùng bản ghi.

### 5.1. Trạng thái UI không chỉ là một mảng

```ts
type FeedStatus = 'loading' | 'ready' | 'error';

interface FeedState {
  readonly key: string;
  readonly status: FeedStatus;
  readonly items: readonly Course[];
  readonly hasMore: boolean;
  readonly loadingMore: boolean;
  readonly error: string | null;
}
```

Các trường phục vụ những nhu cầu riêng:

- `key`: danh tính filter của dữ liệu đang chứa.
- `items`: toàn bộ bản ghi đã tải hợp lệ cho scope.
- `status`: trạng thái request gần nhất trong scope.
- `loadingMore`: phân biệt tải trang đầu với bổ sung trang sau.
- `hasMore`: có thể tiếp tục yêu cầu trang sau hay không.
- `error`: thông báo lỗi của lượt hiện tại; **lỗi trang sau không xóa trang trước**.

Không cần lưu `totalCount` nếu API không trả tổng; đừng tự cho rằng số item đã tải là tổng số item tồn tại ở backend.

### 5.2. Các chuyển trạng thái cần bảo toàn

| Sự kiện | Trạng thái kế tiếp | Quy tắc dữ liệu |
| --- | --- | --- |
| Filter mới | `loading` trang đầu | `items=[]`, cursor reset |
| Trang đầu thành công, có nextCursor | `ready` | `items=page.items`, `hasMore=true` |
| Trang đầu thành công, nextCursor null | `ready` | `hasMore=false` kể cả nếu mảng rỗng |
| Click tải thêm | `loading` với `loadingMore=true` | Giữ `items` cũ khi request đang chờ |
| Trang sau thành công | `ready` | Gộp item mới, cập nhật cursor |
| Trang sau thất bại | `error` | Giữ các trang trước, cho phép retry cùng cursor |
| Click trong lúc đang tải | Không thay đổi | Không tạo request trùng |
| Filter đổi trong lúc tải thêm | `loading` filter mới | Bỏ scope cũ, không nối trang cũ |
| Không còn cursor | `ready`, `hasMore=false` | Ẩn nút tải thêm |
| Bấm retry sau lỗi | `loading` | Gửi lại **cursor chưa thành công** |

## 6. Service Angular đầy đủ: `CoursesFeedStore`

Ví dụ dưới đây sử dụng **Angular 19+**, Signals, `HttpClient`, RxJS và `@angular/core/rxjs-interop`. API ví dụ là `GET /api/courses` nhận `q`, `category`, `sort`, `pageSize` và tùy chọn `cursor`.

**Chủ ý thiết kế:**

- `_filters` là Signal nguồn trong service, chỉ service có quyền ghi.
- Component gọi `setTerm`, `setCategory`, `setSort`; không thao tác trực tiếp cursor.
- `loadMoreRequested` là **event Subject**, không phải nơi lưu bản sao của state.
- Mỗi filter key có vùng giữ `items`, `cursor`, `hasMore` riêng được tạo **bên trong `switchMap`**.
- `exhaustMap` chỉ cho phép một HTTP đang tải trong một scope.
- `toSignal` được tạo **một lần**; `computed view` đối chiếu key để không hiển thị nhầm dữ liệu cũ.
- API không có logic tự động retry HTTP; sau lỗi, nút tải lại trang sẽ phát event để thử lại cùng cursor.

### 6.1. Mã service

```ts
import { Injectable, computed, inject, signal } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import {
  EMPTY,
  Subject,
  catchError,
  distinctUntilChanged,
  exhaustMap,
  map,
  of,
  startWith,
  switchMap,
  tap
} from 'rxjs';

type Category = 'all' | 'angular' | 'rxjs' | 'ngrx';
type Sort = 'recent' | 'title';

interface Filters {
  readonly term: string;
  readonly category: Category;
  readonly sort: Sort;
}

interface Course {
  readonly id: string;
  readonly title: string;
  readonly category: string;
}

interface CoursePage {
  readonly items: readonly Course[];
  readonly nextCursor: string | null;
}

type FeedStatus = 'loading' | 'ready' | 'error';

interface FeedState {
  readonly key: string;
  readonly status: FeedStatus;
  readonly items: readonly Course[];
  readonly hasMore: boolean;
  readonly loadingMore: boolean;
  readonly error: string | null;
}

const PAGE_SIZE = 10;

function normalizedFilters(filters: Filters): Filters {
  return { ...filters, term: filters.term.trim() };
}

function keyOf(filters: Filters): string {
  const f = normalizedFilters(filters);
  return JSON.stringify([f.term, f.category, f.sort]);
}

function firstPageLoading(key: string): FeedState {
  return {
    key,
    status: 'loading',
    items: [],
    hasMore: true,
    loadingMore: false,
    error: null
  };
}

@Injectable({ providedIn: 'root' })
export class CoursesFeedStore {
  private readonly http = inject(HttpClient);

  private readonly _filters = signal<Filters>({
    term: '',
    category: 'all',
    sort: 'recent'
  });

  readonly filters = this._filters.asReadonly();

  // Event duy nhất để yêu cầu trang sau/retry.
  private readonly loadMoreRequested = new Subject<void>();

  // Đổi tên hàm/biến tùy dự án; đối tượng cầu nối tạo một lần.
  private readonly filters$ = toObservable(this._filters).pipe(
    distinctUntilChanged((a, b) => keyOf(a) === keyOf(b))
  );

  private readonly state$ = this.filters$.pipe(
    switchMap(rawFilters => {
      const filters = normalizedFilters(rawFilters);
      const key = keyOf(filters);

      // State tạm trong một scope duy nhất của filter key.
      let items: readonly Course[] = [];
      let nextCursor: string | null = null;
      let hasMore = true;

      return this.loadMoreRequested.pipe(
        // Bắt đầu tải trang đầu mà không cần bấm nút.
        startWith(undefined),
        exhaustMap(() => {
          if (!hasMore) return EMPTY;

          // Cursor được chụp cho đúng request lần này.
          const requestedCursor = nextCursor;

          let params = new HttpParams()
            .set('q', filters.term)
            .set('category', filters.category)
            .set('sort', filters.sort)
            .set('pageSize', String(PAGE_SIZE));

          if (requestedCursor !== null) {
            params = params.set('cursor', requestedCursor);
          }

          return this.http.get<CoursePage>('/api/courses', {
            params
          }).pipe(
            // Side effect nội bộ có chủ sở hữu trong scope này:
            // chỉ cập nhật cursor/items sau response thành công.
            tap(page => {
              if (!Array.isArray(page.items)) {
                throw new Error('Response thiếu items hợp lệ.');
              }
              if (
                page.nextCursor !== null &&
                (
                  !page.nextCursor ||
                  page.nextCursor === requestedCursor
                )
              ) {
                throw new Error('Cursor không tiến lên.');
              }

              // Dedupe theo ID, bản ghi ở trang sau được cập nhật
              // nếu server trả lại cùng ID với nội dung mới hơn.
              const byId = new Map<string, Course>(
                items.map(item => [item.id, item] as const)
              );

              for (const course of page.items) {
                byId.set(course.id, course);
              }

              items = [...byId.values()];
              nextCursor = page.nextCursor;
              hasMore = nextCursor !== null;
            }),
            map((): FeedState => ({
              key,
              status: 'ready',
              items,
              hasMore,
              loadingMore: false,
              error: null
            })),
            startWith({
              key,
              status: 'loading',
              items,
              hasMore,
              loadingMore: items.length > 0,
              error: null
            } as FeedState),
            // Bắt lỗi ở request hiện tại; event loadMore vẫn sống.
            catchError(() => of<FeedState>({
              key,
              status: 'error',
              items,
              hasMore,
              loadingMore: false,
              error: 'Không tải được trang. Hãy thử lại.'
            }))
          );
        })
      );
    })
  );

  private readonly _state = toSignal(this.state$, {
    initialValue: firstPageLoading(keyOf(this._filters()))
  });

  // Chống chớp dữ liệu của filter cũ trước khi Observable
  // kịp nhận emission từ toObservable(Signal).
  readonly view = computed<FeedState>(() => {
    const currentKey = keyOf(this._filters());
    const result = this._state();

    return result.key === currentKey
      ? result
      : firstPageLoading(currentKey);
  });

  setTerm(term: string): void {
    // Giữ nguyên nội dung nhập để tránh can thiệp con trỏ/caret.
    // term.trim() chỉ được áp dụng ở ranh giới gửi HTTP/key.
    this._filters.update(current =>
      current.term === term
        ? current
        : { ...current, term }
    );
  }

  setCategory(category: string): void {
    if (
      category !== 'all' &&
      category !== 'angular' &&
      category !== 'rxjs' &&
      category !== 'ngrx'
    ) return;

    this._filters.update(current =>
      current.category === category
        ? current
        : { ...current, category }
    );
  }

  setSort(sort: string): void {
    if (sort !== 'recent' && sort !== 'title') return;

    this._filters.update(current =>
      current.sort === sort
        ? current
        : { ...current, sort }
    );
  }

  loadMore(): void {
    const current = this.view();

    if (current.status === 'loading' || !current.hasMore) return;

    // Khi current.status === 'error', phát event này để retry
    // cursor chưa thành công, không xóa các trang đã tải.
    this.loadMoreRequested.next();
  }
}
```

### 6.2. Phân tích scope theo filter

Khi `_filters` đổi từ `{term:'angular'}` sang `{term:'rxjs'}`:

1. `filters$` phát bộ lọc mới khi Signal ổn định.
2. `switchMap` unsubscribe scope cũ, bao gồm HTTP đang tải qua `exhaustMap`.
3. Scope mới khởi tạo lại `items=[]`, `nextCursor=null`, `hasMore=true`.
4. `startWith(undefined)` kích hoạt tải trang đầu tự động.
5. Khi HTTP cho filter mới thành công, chỉ state của scope mới được đưa vào `_state`.
6. `view` còn kiểm tra `key` ngay khi filter gốc thay đổi, nên không gắn nhầm danh sách cũ với bộ lọc mới trong khoảng trước emission RxJS.

Điểm then chốt là **cursor là state thuộc về một filter scope**, không phải một biến toàn cục được dùng xuyên qua mọi bộ lọc.

### 6.3. Vì sao giữ `items/cursor` trong closure của `switchMap` vẫn an toàn ở đây?

Những biến này là trạng thái **nội bộ của một subscription**, không công khai cho component sửa. Mỗi lần `switchMap` nhận filter mới, nó tạo **bộ biến riêng**. `exhaustMap` bảo đảm một request trong scope tại một thời điểm, nên không có hai response đang hoạt động cùng sửa `nextCursor` cho cùng scope.

Khi sản phẩm phức tạp hơn, có thể chuyển phần tích lũy sang `scan` thuần với các event `pageLoaded/pageFailed/filterChanged`. Ví dụ ở đây dùng closure có chủ sở hữu để làm rõ **ranh giới reset**; không khuyến nghị tạo `let items` cấp singleton rồi tùy tiện nối dữ liệu từ mọi request.

### 6.4. Cách `Map` xử lý mục trùng ID

Trong service, `byId` được khởi tạo từ những item đã có, sau đó nhận item của trang mới. Cùng ID sẽ được cập nhật nội dung nhưng giữ vị trí chèn ban đầu trong `Map`.

Đây là **một chính sách minh họa**. Nếu sản phẩm cần sắp xếp tuyệt đối theo thời gian hoặc rank, việc xử lý mục trùng phải tuân thủ sort contract của backend. Không tự sắp xếp lại phía client khi cursor của server được tạo dựa trên thứ tự khác; làm vậy có thể khiến vị trí và phân trang khó giải thích.

### 6.5. Vì sao chỉ cập nhật cursor khi HTTP thành công?

Nếu cursor được tăng **trước** khi gửi request, một lỗi mạng có thể khiến client “nhảy qua” trang chưa nhận. Trong service, `requestedCursor` giữ cursor cho lần request; `nextCursor` chỉ được thay sau khi response thành công và hợp lệ.

Khi HTTP thất bại:

- `items` của các trang đã thành công được giữ nguyên.
- `nextCursor` vẫn chỉ trang cần thử lại.
- `status` chuyển `error`.
- Click `loadMore()` sau đó gửi lại **chính trang chưa tải thành công**, không bỏ sót dữ liệu.

### 6.6. `hasMore` không được suy từ số lượng item trả về

Một API cursor có thể trả ít hơn `pageSize` nhưng vẫn có `nextCursor` (ví dụ vì lọc quyền truy cập hoặc một phân đoạn dữ liệu thưa). Ngược lại, trang trả đúng `pageSize` nhưng `nextCursor=null` có thể đã là trang cuối.

Vì vậy `hasMore = page.nextCursor !== null` dựa trên hợp đồng backend. Nếu server trả cursor không tiến lên hoặc cursor rỗng liên tục, client cần xử lý lỗi hợp đồng để tránh vòng tải vô hạn.

## 7. Component Angular: lọc và tải thêm

Màn hình dưới đây dùng một service `CoursesFeedStore`. Mọi thao tác đổi filter gọi method của service; template chỉ đọc `view()` và các Signal công khai.

```ts
import { Component, inject } from '@angular/core';
import { CoursesFeedStore } from './courses-feed.store';

@Component({
  selector: 'app-course-feed',
  standalone: true,
  // Cung cấp ở scope màn hình nếu các màn hình khác cần danh sách riêng.
  providers: [CoursesFeedStore],
  template: `
    <h2>Khóa học</h2>

    <label>
      Từ khóa
      <input
        #termInput
        [value]="feed.filters().term"
        (input)="feed.setTerm(termInput.value)"
        placeholder="Tìm kiếm khóa học"
      />
    </label>

    <label>
      Danh mục
      <select
        #categorySelect
        [value]="feed.filters().category"
        (change)="feed.setCategory(categorySelect.value)"
      >
        <option value="all">Tất cả</option>
        <option value="angular">Angular</option>
        <option value="rxjs">RxJS</option>
        <option value="ngrx">NgRx</option>
      </select>
    </label>

    <label>
      Sắp xếp
      <select
        #sortSelect
        [value]="feed.filters().sort"
        (change)="feed.setSort(sortSelect.value)"
      >
        <option value="recent">Mới nhất</option>
        <option value="title">Theo tên</option>
      </select>
    </label>

    @if (feed.view(); as vm) {
      @if (vm.status === 'loading' && vm.items.length === 0) {
        <p>Đang tải danh sách...</p>
      }

      <ul>
        @for (course of vm.items; track course.id) {
          <li>{{ course.title }} — {{ course.category }}</li>
        } @empty {
          @if (vm.status === 'ready' && !vm.hasMore) {
            <li>Không tìm thấy khóa học.</li>
          }
        }
      </ul>

      @if (vm.status === 'error') {
        <p role="alert">{{ vm.error }}</p>
      }

      @if (vm.loadingMore) {
        <p>Đang tải thêm khóa học...</p>
      }

      @if (vm.hasMore) {
        <button
          type="button"
          [disabled]="vm.status === 'loading'"
          (click)="feed.loadMore()"
        >
          @if (vm.status === 'error') {
            Thử lại trang lỗi
          } @else {
            Tải thêm
          }
        </button>
      } @else if (vm.status === 'ready') {
        <p>Đã tải hết danh sách.</p>
      }
    }
  `
})
export class CourseFeedComponent {
  readonly feed = inject(CoursesFeedStore);
}
```

### 7.1. Vì sao service được cung cấp ở component?

`CoursesFeedStore` khai báo `providedIn: 'root'` để có thể dùng khi cần. Nhưng component còn cung cấp `providers: [CoursesFeedStore]`, nên màn hình này nhận **instance riêng** gắn với vòng đời component. Điều đó phù hợp nếu mỗi màn hình có từ khóa/cursor riêng.

Nếu toolbar, sidebar và danh sách là các component con cùng một màn hình, chúng có thể cùng inject **instance do component cha cung cấp**. Nếu thật sự cần dữ liệu chia sẻ xuyên nhiều route, cân nhắc một facade ở scope rộng hơn và chính sách cache theo key.

**Không mặc định root service là phù hợp cho trạng thái “trang đang xem”.** Hai màn hình độc lập có thể vô tình thay nhau đổi filter nếu dùng chung một singleton.

### 7.2. Vì sao template không cần subscribe thủ công?

`toSignal` được tạo một lần trong service. Template đọc `feed.view()`, còn `view` là `computed`. Không tạo `toSignal` hoặc `toObservable` trong getter/template mỗi lần render.

`AsyncPipe` cũng là lựa chọn hợp lý nếu UI dùng Observable thay vì Signals. Nguyên tắc không đổi: chỉ có một pipeline sở hữu request và state theo scope, không có nhiều subscription HTTP cold được tạo vô tình.

### 7.3. Trạng thái của nút khi request đang chạy

`loadMore()` có guard và `exhaustMap` là lớp bảo vệ nội bộ. Nút còn có `[disabled]="vm.status === 'loading'"` để người dùng thấy hệ thống đang bận.

Guard ở component chỉ hỗ trợ UX. Không nên dựa hoàn toàn vào việc disable nút: event có thể phát từ component khác hoặc code test, nên pipeline vẫn cần chính sách concurrency đúng.

## 8. Đồng bộ bộ lọc, nhập nhanh và dữ liệu cũ

### 8.1. Khó khăn với tìm kiếm theo từng phím gõ

Ở ví dụ chính, `setTerm` cập nhật Signal theo từng lần nhập. Điều này có thể tạo nhiều request nếu người dùng gõ nhanh. `switchMap` ngăn response của request cũ chảy vào scope mới khi truy vấn mới phát, nhưng không làm mỗi lần gõ trở thành miễn phí.

Có thể thêm `debounceTime(250-350 ms)` ở ranh giới nhập liệu hoặc trước HTTP. **Điều quan trọng:** việc người dùng đã thay đổi input và việc Observable đã nhận query mới là **hai thời điểm khác nhau**.

### 8.2. Cách debounce ngay trên input nhưng vẫn đánh dấu trạng thái chờ

```ts
import { DestroyRef, computed, inject, signal } from '@angular/core';
import { FormControl } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { debounceTime, distinctUntilChanged, map } from 'rxjs';

// Đặt trong component có "feed" được inject.
private readonly destroyRef = inject(DestroyRef);

readonly searchControl = new FormControl('', {
  nonNullable: true
});

// Signal thể hiện đúng nội dung đang gõ, chưa debounce.
readonly rawTerm = signal('');

readonly isWaitingForSearch = computed(() =>
  this.rawTerm().trim() !== this.feed.filters().term.trim()
);

ngOnInit(): void {
  this.searchControl.valueChanges.pipe(
    map(value => value),
    debounceTime(300),
    distinctUntilChanged(),
    takeUntilDestroyed(this.destroyRef)
  ).subscribe(term => this.feed.setTerm(term));
}

// Handler (input) gọi ngay khi người dùng gõ.
onRawTermInput(term: string): void {
  this.rawTerm.set(term);
}
```

Trong template tương ứng, import `ReactiveFormsModule` và dùng:

```html
<input
  [formControl]="searchControl"
  (input)="onRawTermInput(searchControl.value)"
/>

@if (isWaitingForSearch()) {
  <p>Đang chờ áp dụng từ khóa mới...</p>
}
```

Khi `isWaitingForSearch()` đúng, UI **không nên trình bày danh sách của bộ lọc đã áp dụng như kết quả cuối của từ khóa người dùng vừa nhập**. Có thể tạm che danh sách, hiển thị stale indicator hoặc chỉ cho phép tải thêm sau khi query đã được áp dụng.

Bài tập này minh họa một cách debounce ở lớp UI. Với router hoặc nhiều nguồn filter, có thể xây một view model riêng chứa **raw filter** và **committed filter** thay vì để những bộ lọc bị áp dụng ở thời điểm không nhất quán.

### 8.3. Đừng reset cursor bằng một effect chạy sau khi filter đổi

Phản ví dụ:

```ts
const category = signal('all');
const cursor = signal<string | null>('cursor-page-5');

effect(() => {
  category();
  cursor.set(null);
});
```

Code này phụ thuộc thứ tự chạy effect, có thể tạo vòng cập nhật thừa và trạng thái trung gian. Nếu đang dùng state phân trang cổ điển, gộp filter và `pageIndex` vào **một query Signal**, reset page trong cùng command. Nếu đang dùng kiến trúc cursor như `CoursesFeedStore`, **mỗi filter scope khởi tạo cursor riêng** ngay trong `switchMap`; không cần effect để ghi reset.

### 8.4. Nhiều bộ lọc thay đổi gần nhau

Nếu người dùng đổi danh mục và cách sắp xếp liên tiếp, có thể phát hai query mới. Nếu đây là **một thao tác áp dụng bộ lọc theo form**, phù hợp hơn là dùng một nút **Áp dụng** để commit cả object query, hoặc một form state rồi debounce/commit toàn bộ.

Nếu thay đổi từng điều khiển cần phản hồi ngay, nhiều request có thể hợp lệ; `switchMap` giữ kết quả mới nhất, còn cache/HTTP backend có thể giúp giảm tải.

### 8.5. Phản hồi từ filter A đến đúng lúc filter B vừa được chọn

Xét:

```text
T0: filter=A, request A đang chờ
T1: user đổi filter=B (Signal thay đổi)
T2: HTTP A trả (trước khi toObservable B phát)
T3: toObservable B phát; switchMap hủy A và tải B
```

Tại T2, `_state` có thể thoáng nhận kết quả A nếu request vẫn đang hoạt động. `view` trong ví dụ so sánh `result.key` với `keyOf(_filters())` và **trả loading cho B**, nên template không coi A là dữ liệu B. Khi B trả, `view` nhận kết quả đúng.

Đây là lớp bảo vệ bổ sung cho yêu cầu **không hiển thị nhầm dữ liệu theo filter** trong khoảng chờ emission; `switchMap` chịu trách nhiệm unsubscribe các HTTP cũ khi filter mới thực sự đến.

## 9. Xử lý lỗi, retry và trạng thái không còn dữ liệu

### 9.1. Lỗi trang sau không đồng nghĩa lỗi toàn bộ danh sách

Nếu trang đầu đã trả 10 item và request “Tải thêm” gặp 503:

- Giữ 10 item đã hiển thị hợp lệ.
- Hiển thị lỗi gần nút tải thêm.
- Giữ cursor trỏ tới **trang chưa nhận**.
- Cho phép retry chính trang đó.
- Không chuyển `hasMore=false` chỉ vì HTTP lỗi.

Mẫu `CoursesFeedStore` đáp ứng bằng cách chỉ thay `items/cursor` khi `tap(page => ...)` nhận dữ liệu thành công. `catchError` của mỗi HTTP trả `status:'error'` nhưng giữ `items` và `hasMore`.

### 9.2. 404, 401, 429, 5xx không có cùng cách xử lý

| Lỗi | Hướng xử lý thường hợp lý |
| --- | --- |
| `400/422` do query không hợp lệ | Kiểm tra input/hợp đồng API; không retry mù |
| `401/403` | Kiểm tra đăng nhập/quyền; không cho dữ liệu riêng tư cũ bị dùng sai |
| `404` đối với endpoint/record | Phân biệt trang không tồn tại với danh sách rỗng |
| `408/429` | Có thể retry theo giới hạn/`Retry-After` nếu phù hợp |
| `502/503/504` | Có thể retry GET idempotent với backoff giới hạn |
| Mất mạng/`status=0` | Thông báo offline/cho thử lại, không xoá trang đã tải |
| Timeout do policy client | Xác định có được retry không, tránh vòng tải vô hạn |

Ví dụ chính dùng **thử lại thủ công** để người dùng kiểm soát. Nếu thêm `retry({ count, delay })` vào inner HTTP, cần giữ giới hạn và phân loại lỗi phù hợp; không tự retry vô hạn và không áp dụng cùng chính sách cho lệnh ghi thanh toán.

### 9.3. Trang rỗng và cursor

Hai response khác nhau:

```json
{ "items": [], "nextCursor": null }
```

nghĩa là đã hết dữ liệu theo hợp đồng ví dụ; không hiện nút tải thêm.

```json
{ "items": [], "nextCursor": "later" }
```

có thể có nghĩa còn dữ liệu ở trang sau. Nếu backend cho phép trang rỗng nhưng còn cursor, UI phải quyết định tiếp tục tải theo event, **không tự tạo vòng tự động vô hạn**. Backend cần có bảo đảm cursor tiến lên; client có thể chặn cursor không thay đổi để bảo vệ khỏi vòng lặp.

### 9.4. HTTP response có item trùng

Nếu dữ liệu server thay đổi trong lúc phân trang offset, cùng một ID có thể xuất hiện ở hai trang. Khử trùng theo ID giúp UI không lặp item nhưng **không sửa được mọi lỗi thiếu/trùng do dữ liệu chuyển vị trí**. Với danh sách biến động lớn, cần backend dùng cursor/snapshot hoặc sắp xếp ổn định.

Đừng kết luận `hasMore=false` chỉ vì trang mới không tăng số item sau dedupe. Có thể những item trùng đó thuộc một trang hợp lệ và vẫn còn cursor tiếp theo.

## 10. Tải thêm tự động theo cuộn: event và vòng đời

Nút **Tải thêm** là cách đơn giản để bảo đảm yêu cầu do người dùng chủ động phát. Một ứng dụng có thể dùng `IntersectionObserver` theo dõi sentinel cuối danh sách để gọi `loadMore()` khi người dùng cuộn gần cuối.

Điều này **không thay đổi** chính sách HTTP:

- Filter đổi vẫn reset toàn bộ scope.
- Một HTTP trang đang chạy thì các callback observer tiếp theo phải bị bỏ qua.
- Không gửi thêm khi `hasMore=false`.
- Cần dọn observer khi view/component bị hủy.
- Tránh tự tải vô hạn khi sentinel liên tục nằm trong viewport vì trang quá ngắn.

Ví dụ tạo observer trong browser và teardown:

```ts
import {
  AfterViewInit,
  Component,
  DestroyRef,
  ElementRef,
  PLATFORM_ID,
  ViewChild,
  inject
} from '@angular/core';
import { isPlatformBrowser } from '@angular/common';

@Component({
  selector: 'app-load-more-sentinel',
  standalone: true,
  template: `<div #sentinel aria-hidden="true"></div>`
})
export class LoadMoreSentinelComponent implements AfterViewInit {
  @ViewChild('sentinel', { static: true })
  private sentinel!: ElementRef<HTMLElement>;

  private readonly platformId = inject(PLATFORM_ID);
  private readonly destroyRef = inject(DestroyRef);
  private readonly feed = inject(CoursesFeedStore);

  ngAfterViewInit(): void {
    if (!isPlatformBrowser(this.platformId)) return;

    const observer = new IntersectionObserver(entries => {
      if (entries.some(entry => entry.isIntersecting)) {
        this.feed.loadMore();
      }
    });

    observer.observe(this.sentinel.nativeElement);

    this.destroyRef.onDestroy(() => observer.disconnect());
  }
}
```

Đây là **mẫu độc lập** để minh họa observer; khi triển khai cùng danh sách thật, đặt sentinel ở cuối vùng scroll có ý nghĩa, giới hạn tự tải và bảo đảm instance `CoursesFeedStore` được chia sẻ đúng scope với danh sách. `IntersectionObserver` là API browser, nên có điều kiện `isPlatformBrowser` khi dùng SSR.

## 11. Đồng bộ bộ lọc với router và trạng thái điều hướng

Nhiều màn hình yêu cầu URL phản ánh truy vấn hiện tại:

```text
/courses?q=angular&category=rxjs&sort=recent
```

Lợi ích: reload trang, chia sẻ link, Back/Forward, khôi phục điều kiện tìm kiếm. Nhưng nếu vừa có **Signal filter**, vừa có **router query params**, phải xác định **ai sở hữu nguồn sự thật tại từng thời điểm**.

### 11.1. Quy tắc an toàn

1. Khi khởi tạo hoặc điều hướng Back/Forward, đọc `ActivatedRoute.queryParamMap` và cập nhật filter bằng **một command**.
2. Khi người dùng commit bộ lọc, dùng `Router.navigate` để cập nhật URL theo chính sách (`replaceUrl` khi gõ từng ký tự, push history khi thay trang/nút Apply).
3. Dùng so sánh key để tránh vòng lặp “route → filter → route → filter”.
4. Đừng đưa `cursor` backend vào URL nếu cursor tạm thời, nhạy cảm hoặc không ổn định; với phân trang số trang, `page` có thể phù hợp để bookmark.
5. Khi route đổi bộ lọc, dữ liệu phải theo key mới; các trang cũ không được nối sang kết quả mới.

### 11.2. Một chiều từ route vào service

```ts
import { DestroyRef, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

private readonly route = inject(ActivatedRoute);
private readonly destroyRef = inject(DestroyRef);

ngOnInit(): void {
  this.route.queryParamMap.pipe(
    takeUntilDestroyed(this.destroyRef)
  ).subscribe(params => {
    this.feed.setTerm(params.get('q') ?? '');
    this.feed.setCategory(params.get('category') ?? 'all');
    this.feed.setSort(params.get('sort') ?? 'recent');
  });
}
```

Đoạn này thể hiện **hướng đồng bộ** từ URL vào service; nếu cần tránh emission trung gian khi ba setter chạy liên tiếp, nên bổ sung **một command `setFilters({term,category,sort})`** để áp dụng cả ba trường trong **một `_filters.set/update`**. Đây là phiên bản phù hợp hơn cho logic khôi phục URL.

### 11.3. Từ UI lên URL

```ts
import { Router, ActivatedRoute } from '@angular/router';

// Trong component có router, route và feed được inject.
applyFiltersToUrl(): void {
  const f = this.feed.filters();

  void this.router.navigate([], {
    relativeTo: this.route,
    queryParams: {
      q: f.term.trim() || null,
      category: f.category === 'all' ? null : f.category,
      sort: f.sort === 'recent' ? null : f.sort
    },
    queryParamsHandling: 'merge',
    replaceUrl: true
  });
}
```

`null` trong query params giúp loại tham số khi dùng giá trị mặc định theo chính sách Router. Đừng tự động ghi URL từ một `computed`; thao tác điều hướng là side effect và cần owner cùng quy tắc tránh vòng lặp.

## 12. NgRx: state theo query và chuỗi action tải trang

Trong một feature lớn, có thể lưu:

```ts
interface FeedFeatureState {
  readonly key: string;
  readonly items: readonly Course[];
  readonly nextCursor: string | null;
  readonly status: 'idle' | 'loading' | 'ready' | 'error';
  readonly error: string | null;
  readonly activeRequestId: string | null;
}
```

Một cách điều phối:

- `filtersChanged({ filters })`: reducer cập nhật key, reset items/cursor và trạng thái.
- `loadMoreRequested({ key })`: yêu cầu trang sau cho key hiện tại.
- Effect theo filter change: dùng `switchMap` để tải trang đầu mới, hủy scope cũ.
- Effect theo load-more: xác nhận đúng key, `hasMore`, chưa có request; dùng `exhaustMap` hoặc concurrency control phù hợp.
- `pageLoaded({ key, requestId, page })`: reducer chỉ chấp nhận nếu **key/requestId vẫn hợp lệ**, gộp item và cập nhật cursor.
- `pageLoadFailed({ key, requestId, error })`: giữ các trang cũ và cursor cho retry.

### 12.1. Vì sao NgRx cần kiểm tra cả key/requestId?

Giả sử hai Effect độc lập hoặc một nguồn không hủy được vẫn phát `pageLoaded` cho query A sau khi người dùng đã đổi sang B. Nếu reducer nối mọi `page.items` mà không xem key, dữ liệu sẽ bị trộn.

Reducer nên bỏ action thuộc key lỗi thời; với chuỗi A → B → A, chỉ so key có thể **chưa đủ** để phân biệt các lượt request khác nhau. `requestId`/generation giúp xác nhận phản hồi thuộc đúng lượt hoạt động.

Nếu một Effect đã áp dụng `switchMap` cho các action cần “mới nhất”, nhiều phản hồi cũ sẽ không được phát. Tuy vậy, trong state dùng chung nhiều nguồn ghi, kiểm tra identity ở reducer vẫn là lớp phòng vệ tốt.

### 12.2. Selector chỉ dẫn xuất, không tự fetch

`selectVisibleCourses` có thể lấy item đã tải và lọc hiển thị cục bộ. Selector không tự có TTL, cursor hay chính sách HTTP. Nếu component dùng `store.selectSignal(selector)`, có thể dùng `computed` cho số item đang hiện mà không tạo một Signal ghi sao chép state Store.

NgRx không bắt buộc với một màn hình đơn giản; mẫu service Signals + RxJS ở mục 6 đã đủ khi quyền sở hữu rõ ràng.

## 13. Kiểm thử xác định với `HttpTestingController`

Không nên dùng mạng thật hoặc `setTimeout` chờ 2 giây rồi hy vọng tái hiện bug. `HttpTestingController` cho phép khởi động đúng request, xác nhận URL/params, cố tình giữ request cũ đang chờ, hủy nó rồi flush request mới.

Ví dụ kiểm thử dưới đây nhắm vào `CoursesFeedStore` ở mục 6 và dùng Angular TestBed phiên bản có `TestBed.tick()` để xử lý những lượt ổn định Signal/interop. Các `it` sau test đầu tiên được hiểu nằm trong **cùng `describe`** và dùng chung `beforeEach/afterEach`.

### 13.1. Thiết lập TestBed

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';

describe('CoursesFeedStore', () => {
  let feed: CoursesFeedStore;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        CoursesFeedStore,
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    feed = TestBed.inject(CoursesFeedStore);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify({ ignoreCancelled: true });
  });

  it('tự tải trang đầu và cộng dồn trang sau cùng filter', () => {
    TestBed.tick(); // Cho bridge Signal -> RxJS phát filter đầu.

    const first = httpMock.expectOne(request =>
      request.url === '/api/courses' &&
      request.params.get('q') === '' &&
      request.params.get('category') === 'all' &&
      request.params.get('sort') === 'recent' &&
      !request.params.has('cursor')
    );

    first.flush({
      items: [
        { id: 'a1', title: 'A1', category: 'angular' },
        { id: 'a2', title: 'A2', category: 'angular' }
      ],
      nextCursor: 'c2'
    });

    expect(feed.view().items.map(item => item.id))
      .toEqual(['a1', 'a2']);
    expect(feed.view().hasMore).toBeTrue();

    feed.loadMore();

    const second = httpMock.expectOne(request =>
      request.url === '/api/courses' &&
      request.params.get('cursor') === 'c2'
    );

    second.flush({
      items: [
        { id: 'a2', title: 'A2 cập nhật', category: 'angular' },
        { id: 'a3', title: 'A3', category: 'angular' }
      ],
      nextCursor: null
    });

    expect(feed.view().items.map(item => item.id))
      .toEqual(['a1', 'a2', 'a3']);
    expect(feed.view().items[1].title).toBe('A2 cập nhật');
    expect(feed.view().hasMore).toBeFalse();
    expect(feed.view().status).toBe('ready');

    // Hết cursor: không có thêm request.
    feed.loadMore();
    httpMock.expectNone('/api/courses');
  });
});
```

Test trên kiểm tra **tích lũy, dedupe, cập nhật item trùng, cursor và hasMore** trong một scope.

### 13.2. Đổi filter lúc request tải thêm đang chờ

```ts
it('hủy trang đang tải của filter cũ và không trộn kết quả', () => {
  TestBed.tick();

  httpMock.expectOne(req =>
    req.url === '/api/courses' &&
    req.params.get('category') === 'all'
  ).flush({
    items: [{ id: 'a1', title: 'Khóa học A', category: 'angular' }],
    nextCursor: 'cursor-A2'
  });

  feed.loadMore();

  const oldPage = httpMock.expectOne(req =>
    req.params.get('cursor') === 'cursor-A2'
  );

  // Đổi filter B trong khi trang A2 chưa có response.
  feed.setCategory('rxjs');

  // View lập tức bị chặn khỏi việc dùng kết quả filter A.
  expect(feed.view().items).toEqual([]);
  expect(feed.view().status).toBe('loading');

  TestBed.tick();

  // switchMap đã unsubscribe request trang A2 cũ.
  expect(oldPage.cancelled).toBeTrue();

  const current = httpMock.expectOne(req =>
    req.url === '/api/courses' &&
    req.params.get('category') === 'rxjs' &&
    !req.params.has('cursor')
  );

  current.flush({
    items: [{ id: 'r1', title: 'RxJS căn bản', category: 'rxjs' }],
    nextCursor: null
  });

  expect(feed.view().items.map(item => item.id)).toEqual(['r1']);
  expect(feed.view().hasMore).toBeFalse();
  expect(feed.filters().category).toBe('rxjs');

  // Không flush oldPage: request đã cancelled.
});
```

**Hai assertion có mục đích khác nhau:**

- Trước `TestBed.tick()`, `view` đã che dữ liệu A theo query key mới.
- Sau `TestBed.tick()`, `switchMap` đã thật sự unsubscribe HTTP của A.

Không cố `flush` `oldPage` sau khi `cancelled`, vì backend giả đã hủy request. Muốn mô phỏng một Promise không tôn trọng hủy và vẫn hoàn thành muộn, dùng test Observable/Promise điều khiển được ở mục 14.

### 13.3. Click tải thêm liên tiếp không tạo hai request cùng cursor

```ts
it('bỏ click trùng trong lúc trang đang tải', () => {
  TestBed.tick();

  httpMock.expectOne('/api/courses?q=&category=all&sort=recent&pageSize=10')
    .flush({
      items: [{ id: 'a1', title: 'A1', category: 'angular' }],
      nextCursor: 'cursor-2'
    });

  feed.loadMore();
  feed.loadMore(); // Bị chặn bởi loading state và exhaustMap.

  const onlyNext = httpMock.expectOne(req =>
    req.params.get('cursor') === 'cursor-2'
  );

  expect(feed.view().status).toBe('loading');
  expect(feed.view().loadingMore).toBeTrue();

  onlyNext.flush({
    items: [{ id: 'a2', title: 'A2', category: 'angular' }],
    nextCursor: null
  });

  expect(feed.view().items.map(item => item.id))
    .toEqual(['a1', 'a2']);
  expect(feed.view().loadingMore).toBeFalse();
});
```

Nếu app dùng HTTP interceptor hoặc thứ tự query params khác, nên dùng `expectOne(predicate)` thay vì so sánh chuỗi URL đầy đủ. Test này dùng chuỗi URL vì `HttpParams` trong service được xây theo thứ tự cố định.

### 13.4. Lỗi trang sau và thử lại cùng cursor

```ts
it('giữ trang cũ, retry đúng cursor sau lỗi HTTP', () => {
  TestBed.tick();

  httpMock.expectOne(req =>
    req.url === '/api/courses' && !req.params.has('cursor')
  ).flush({
    items: [{ id: 'a1', title: 'A1', category: 'angular' }],
    nextCursor: 'c2'
  });

  feed.loadMore();

  httpMock.expectOne(req =>
    req.params.get('cursor') === 'c2'
  ).flush('Service Unavailable', {
    status: 503,
    statusText: 'Service Unavailable'
  });

  expect(feed.view().status).toBe('error');
  expect(feed.view().items.map(item => item.id)).toEqual(['a1']);
  expect(feed.view().hasMore).toBeTrue();

  // Nút Thử lại phát event mới, không tăng cursor trước khi thành công.
  feed.loadMore();

  httpMock.expectOne(req =>
    req.params.get('cursor') === 'c2'
  ).flush({
    items: [{ id: 'a2', title: 'A2', category: 'angular' }],
    nextCursor: null
  });

  expect(feed.view().status).toBe('ready');
  expect(feed.view().items.map(item => item.id))
    .toEqual(['a1', 'a2']);
  expect(feed.view().hasMore).toBeFalse();
});
```

### 13.5. Trang đầu rỗng là thành công, không phải lỗi

```ts
it('phân biệt kết quả rỗng với HTTP error', () => {
  TestBed.tick();

  httpMock.expectOne(req => req.url === '/api/courses').flush({
    items: [],
    nextCursor: null
  });

  expect(feed.view().status).toBe('ready');
  expect(feed.view().items).toEqual([]);
  expect(feed.view().hasMore).toBeFalse();
  expect(feed.view().error).toBeNull();
});
```

### 13.6. Ma trận test tối thiểu

| Ca kiểm thử | Điều phải đúng |
| --- | --- |
| Lần đầu mở màn hình | Tạo đúng request trang đầu, không có cursor |
| Trang đầu có nextCursor | `hasMore=true` và nút tải thêm được bật |
| Tải trang kế | Gửi đúng cursor, nối vào items cũ |
| ID xuất hiện ở hai trang | Không tạo hai dòng cho cùng ID theo chính sách dedupe |
| `nextCursor=null` | `hasMore=false`, click sau không gửi request |
| Trang đầu `items=[]` | `ready` rỗng, không phải `error` |
| Trang sau trả 503 | Giữ các item trước, cho retry |
| Retry | Dùng đúng cursor chưa tải thành công |
| Hai click gần nhau | Một request cho một cursor đang chờ |
| Đổi filter khi tải thêm | Hủy HTTP cũ, reset danh sách và cursor |
| HTTP của filter cũ trả muộn | Không được nối vào scope mới |
| Thay sort/category/term | Filter key thay, tải lại trang đầu |
| Component có scope riêng bị hủy | Subscription đang chờ được teardown |
| Đổi user/tenant | Không tái sử dụng kết quả riêng tư sai phạm vi |

## 14. Kiểm thử race độc lập với HTTP backend

Khi `HttpTestingController` đã xác nhận một request bị hủy, không nên ép trả dữ liệu cho request đó. Có thể kiểm tra nguyên tắc **bỏ kết quả lỗi thời** bằng `Subject` và `switchMap`:

```ts
import { Subject, switchMap } from 'rxjs';

describe('switchMap isolate filter results', () => {
  it('không chuyển response của filter A sau khi filter B có hiệu lực', () => {
    const filter$ = new Subject<string>();
    const pending = new Map<string, Subject<string>>();
    const displayed: string[] = [];

    const subscription = filter$.pipe(
      switchMap(key => {
        const inner = new Subject<string>();
        pending.set(key, inner);
        return inner;
      })
    ).subscribe(value => displayed.push(value));

    filter$.next('angular');
    const requestA = pending.get('angular')!;

    filter$.next('rxjs');
    const requestB = pending.get('rxjs')!;

    expect(requestA.observers.length).toBe(0);

    requestB.next('Danh sách RxJS');
    requestA.next('Danh sách Angular về muộn');

    expect(displayed).toEqual(['Danh sách RxJS']);

    subscription.unsubscribe();
  });
});
```

Test này không chứng minh server đã dừng request A. Nó chứng minh **kết quả Observable A không còn consumer** sau khi `switchMap` chuyển sang scope B.

### 14.1. Tình huống A → B → A

Chỉ kiểm tra `response.queryKey === currentKey` có thể chưa đủ nếu:

```text
A#1 bắt đầu (rất chậm)
B#2 bắt đầu
A#3 bắt đầu và trả kết quả mới
A#1 trả rất muộn nhưng queryKey cũng là A
```

Key giống nhau không có nghĩa **cùng lượt request**. `switchMap` xử lý bằng subscription identity; với các hệ thống nhiều writer hoặc callback ngoài RxJS không hủy được, cần **requestId/generation** bên cạnh key để chấp nhận đúng lượt hiện hành.

Trong NgRx, reducer có thể dùng action `pageLoaded({key,requestId,page})` và bỏ action không khớp `activeRequestId`. Trong service, không nên đưa mọi callback về một biến `items` toàn cục mà bỏ qua danh tính lượt tải.

## 15. Những sai lầm phổ biến

1. **Đổi filter nhưng giữ lại `pageIndex=8` hoặc cursor cũ.** Dữ liệu có thể rỗng hoặc lẫn scope. Reset page/cursor theo một chuyển đổi nguyên tử.
2. **Coi tải thêm giống tải lại trang.** Tải thêm nối dữ liệu, chuyển số trang thay danh sách; hành vi phải được xác định trước.
3. **Chỉ dùng `mergeMap` cho mọi click tải thêm.** Hai request có thể dùng cùng cursor và tạo trang trùng.
4. **Dùng `switchMap` cho từng click tải thêm.** Click kế tiếp có thể hủy trang trước và làm UX khó hiểu.
5. **Quên `switchMap` ở cấp filter.** Request của filter A hoàn thành sau khi filter B được chọn có thể nối sai dữ liệu.
6. **Chỉ dùng `response.id === selectedId` hoặc `response.key === key` để bảo vệ mọi race.** Trường hợp A → B → A cần phân biệt lượt request.
7. **Tăng cursor trước khi HTTP thành công.** Khi HTTP lỗi, retry sẽ bỏ sót trang.
8. **Xóa toàn bộ danh sách khi một trang tải thêm lỗi.** Điều đó làm mất các trang đã nhận hợp lệ, trừ khi nghiệp vụ cố ý yêu cầu.
9. **Coi mảng rỗng là lỗi hoặc cứ ít hơn pageSize là hết.** Phụ thuộc hợp đồng `nextCursor/hasMore` của server.
10. **Dùng `catchError` ngoài cùng pipeline và trả `of(errorState)`.** Một lỗi có thể khiến luồng filter sống lâu hoàn tất, nên query mới không tải nữa.
11. **Tạo `toSignal/toObservable` trong getter/template.** Render lặp lại có thể tạo nhiều subscription/request.
12. **Chỉ dựa vào disable button mà không có chính sách concurrency.** Event có thể phát từ nguồn khác; operator vẫn phải bảo vệ.
13. **Không kiểm tra response gắn với query hiện hành.** Trong lúc debounce/stabilization, UI có thể hiện dữ liệu cũ dưới nhãn filter mới.
14. **Cho rằng cursor tự giải quyết việc dữ liệu server thay đổi.** Cần hợp đồng sort ổn định/snapshot của backend.
15. **Để một service root giữ filter cá nhân cho hai màn hình độc lập.** Phải chọn đúng scope DI.
16. **Lưu cache của tenant A dưới key không có tenant.** Việc phân vùng dữ liệu/quyền vẫn do hệ thống thực thi; client key không thay backend auth.
17. **Dùng `retry` vô hạn cho mọi lỗi.** GET có thể retry có giới hạn, còn HTTP 400/401 thường cần xử lý khác.
18. **Test bằng sleep và tốc độ mạng thật.** Dùng `HttpTestingController`/`Subject` để kiểm soát thứ tự và số request.

## 16. Bài tập thực hành

Xây màn hình **Danh sách khóa học** bằng Angular Signals và RxJS, dùng API cursor giả định:

```text
GET /api/courses?q=<term>&category=<category>&sort=<sort>&pageSize=2
GET /api/courses?q=<term>&category=<category>&sort=<sort>&pageSize=2&cursor=<nextCursor>
```

Bộ lọc:

- `term = 'angular'`.
- `category = 'all'` hoặc `'rxjs'`.
- `sort = 'recent'`.
- `pageSize = 2` (cố định).

Dữ liệu các ca được **định nghĩa độc lập**; không cộng kết quả giữa hai filter.

### 16.1. Ca A: tải nhiều trang cho cùng filter

Bộ lọc: `{term:'angular',category:'all',sort:'recent'}`.

Response trang 1:

```json
{
  "items": [
    { "id": "A1", "title": "Angular Signals", "category": "angular" },
    { "id": "A2", "title": "Reactive Forms", "category": "angular" }
  ],
  "nextCursor": "a-next"
}
```

Response trang 2 sau khi bấm **Tải thêm**:

```json
{
  "items": [
    { "id": "A2", "title": "Reactive Forms cập nhật", "category": "angular" },
    { "id": "A3", "title": "Angular RxJS", "category": "angular" }
  ],
  "nextCursor": null
}
```

Yêu cầu kiểm tra:

- Trang 1 có 2 item, `hasMore=true`.
- Trang 2 được gửi bằng `cursor=a-next`.
- Sau khi gộp theo ID: có **3 item khác nhau**: `A1,A2,A3`.
- Nếu chọn chính sách trang mới cập nhật nội dung item trùng, title của `A2` là **“Reactive Forms cập nhật”**.
- Vì `nextCursor=null`, nút “Tải thêm” biến mất hoặc bị vô hiệu.

### 16.2. Ca B: đổi bộ lọc trong khi tải thêm

Bắt đầu **riêng** với filter A đã tải trang 1. HTTP tải thêm trang 2 của A đang chờ.

Sau đó người dùng đổi category thành `'rxjs'`, giữ `term='angular'` và `sort='recent'`. Backend trả cho filter mới:

```json
{
  "items": [
    { "id": "R1", "title": "Angular với RxJS", "category": "rxjs" }
  ],
  "nextCursor": null
}
```

Kỳ vọng:

- HTTP trang 2 của A được unsubscribe khi filter B có hiệu lực.
- Cursor của A không được đưa vào HTTP đầu tiên của B.
- Danh sách mới chứa **chỉ `R1`**, không chứa `A1/A2`.
- Không được gọi `flush` HTTP A sau khi test đã xác nhận request đó `cancelled`.
- Nếu muốn kiểm tra phản hồi lỗi thời dù transport không hủy, tạo một test `Subject` hoặc Promise riêng.

### 16.3. Ca C: lỗi khi tải trang sau

Bắt đầu **riêng** với filter A và trang 1 đã thành công, `nextCursor='a-next'`. Request trang 2 trả `503 Service Unavailable`.

Kỳ vọng:

- Trang 1 với `A1,A2` vẫn hiển thị.
- `status='error'`, `hasMore=true`, `cursor` hợp lệ vẫn là `'a-next'`.
- Bấm **Thử lại** gửi đúng cursor `a-next`.
- Nếu retry trả trang 2 thành công, gộp thành `A1,A2,A3`, không nhân đôi `A2`.
- Không tự chuyển cursor sang giá trị mới trước khi response retry thành công.

### 16.4. Yêu cầu code và kiểm thử

1. Thiết kế `Filters`, `CoursePage`, `FeedState` và một hàm `keyOf` ổn định.
2. Viết Signal nguồn filter, public readonly view và command thay filter.
3. Đặt `switchMap` theo filter ngoài và `exhaustMap` theo tải thêm bên trong; giải thích vì sao không đảo vị trí.
4. Reset `items/cursor/hasMore` khi filter key đổi; không tạo một biến cursor toàn cục dùng chung.
5. Viết phép gộp item theo `id` và nêu rõ cách xử lý nội dung trùng ID.
6. Xử lý `loading` trang đầu khác `loadingMore` trang sau.
7. Viết template hiển thị danh sách, lỗi, retry, nút tải thêm và trạng thái hết dữ liệu.
8. Kiểm thử Ca A, B, C bằng `HttpTestingController`; kiểm tra cả URL/cursor và số lượng request.
9. Mở rộng với tìm kiếm debounce: giữ `rawTerm` và `committedTerm`, không hiển thị nhầm dữ liệu cũ như kết quả mới.
10. So sánh phiên bản phân trang số trang với tải thêm cursor; nêu khi nào cần thay danh sách và khi nào cần cộng dồn.

### 16.5. Tự đối chiếu

| Ca | Trạng thái đúng |
| --- | --- |
| A — sau trang 1 | `items=[A1,A2]`, `hasMore=true` |
| A — sau trang 2 | `items=[A1,A2,A3]`, `hasMore=false` |
| A — mục A2 trùng | Một dòng A2, tiêu đề được cập nhật theo chính sách |
| B — sau khi đổi filter | `items=[R1]`, cursor của A không xuất hiện |
| C — khi trang sau lỗi | Giữ `items=[A1,A2]`, còn quyền retry `a-next` |
| C — sau retry thành công | `items=[A1,A2,A3]`, không có bản sao A2 |

Các ca trên **độc lập**. Không cộng kết quả của Ca B vào Ca A; không lấy lỗi của Ca C để sửa kết quả của Ca A. Mỗi test phải tạo trạng thái đầu tương ứng rồi khẳng định hành vi riêng.

## Ghi nhớ

- **Phân trang số trang thường thay danh sách; tải thêm thường tích lũy danh sách.** Hai UI cần state machine khác nhau.
- **Filter key là ranh giới dữ liệu.** Thay `term/category/sort/pageSize` hoặc phạm vi người dùng phù hợp phải reset page/cursor và không trộn response cũ.
- **`switchMap` ở cấp filter hủy scope cũ; `exhaustMap` ở cấp load-more tránh hai request với cùng cursor.** Không đảo operator tùy tiện.
- **Chỉ tăng cursor khi tải thành công.** Lỗi trang sau giữ item cũ và cho retry đúng cursor chưa tải.
- **`hasMore` theo hợp đồng backend, không tự suy từ độ dài mảng.** Dedupe theo ID không thay một cursor/sort ổn định trên server.
- **Signals là nơi đọc state hiện tại; RxJS điều phối HTTP bất đồng bộ.** Tạo `toObservable`/`toSignal` một lần và dùng `computed` để che dữ liệu lệch query key trong khoảng chờ.
- **NgRx cần action và reducer gắn key/requestId** nếu có nhiều nguồn phát request, không chỉ một mảng items chung.
- **Kiểm thử request chứ không chỉ UI cuối:** đúng params, đúng cursor, đúng phép gộp, không gửi trùng, cancel khi đổi filter, retry sau lỗi và không còn request khi hết dữ liệu.
