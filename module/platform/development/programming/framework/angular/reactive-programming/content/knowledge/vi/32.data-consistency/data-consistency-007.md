# Invalidation cache sau thay đổi dữ liệu và chuyển ngữ cảnh

Một người dùng đang xem danh sách khóa học theo bộ lọc `angular`. Họ đổi tên khóa học `C-101` từ “Angular cơ bản” thành “Angular Signals”, trong khi một request lấy danh sách **được gửi trước lúc đổi tên** vẫn chưa trả về. Sau khi lưu thành công, response GET cũ tới muộn và ghi lại tên “Angular cơ bản”. Ở một luồng khác, người dùng A đăng xuất rồi người dùng B đăng nhập ngay trên cùng tab: nếu cache còn khóa học riêng của A, B có thể nhìn thấy dữ liệu không thuộc phiên của mình.

Hai vấn đề cùng xuất phát từ **vòng đời của dữ liệu đã cache**. Dữ liệu không chỉ có trạng thái “đã tồn tại” hoặc “chưa tồn tại”: nó có thể **hợp lệ cho ngữ cảnh hiện tại**, **đã cũ và cần làm mới**, **đang được yêu cầu lại**, **không còn được phép hiển thị**, hoặc **phản hồi của một tác vụ không còn quyền cập nhật Store**.

**Cache invalidation** là quá trình xác định khi nào một bản ghi/kết quả/collection **không còn đủ tin cậy để tiếp tục coi là mới**, sau đó lựa chọn đánh dấu stale, revalidate hoặc loại bỏ. Khi thay đổi **dữ liệu nghiệp vụ**, thường cần invalidation chọn lọc và refetch. Khi thay đổi **ranh giới quyền truy cập** như user, tenant hoặc session, thường cần **cách ly hay xóa dữ liệu ngay** chứ không giữ nó dưới nhãn stale.

Bài thuộc chương **Nhất quán dữ liệu** trong mô-đun **ANGULAR_REACTIVE_PROGRAMMING** — tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Ví dụ dùng NgRx Store/Entity/Effects và Angular Signals làm tuyến chính, sau đó trình bày biến thể SignalStore cùng những giới hạn của `shareReplay`.

**Phạm vi:** đây là một bài học tự chứa. API `/api/tenants/:tenantId/courses` và ID khóa học là giả định học tập. Server vẫn phải xác thực và kiểm quyền theo token/cookie thực tế; truyền `tenantId` trên URL **không thay thế authorization**. Các ví dụ TypeScript định hướng Angular standalone, NgRx và RxJS hiện đại; kiểm tra phiên bản package tương thích của dự án khi triển khai.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **cache hit**, **fresh**, **stale**, **invalidated**, **evicted**, **refetch**, **revalidation** và **reset theo ngữ cảnh**.
2. Giải thích vì sao HTTP GET cũ có thể **ghi đè mutation vừa thành công**, ngay cả khi code đã dùng immutable reducer và NgRx Entity.
3. Xác định **cache identity** gồm những chiều dữ liệu ảnh hưởng đến nội dung/quyền: user, tenant, phạm vi quyền, query, sort, pagination, locale và phiên bản schema khi cần.
4. Phân biệt **soft invalidation** khi entity thay đổi với **hard reset** khi đăng xuất/đổi tenant; không dùng TTL để bảo vệ dữ liệu riêng tư giữa hai tài khoản.
5. Thiết kế state có **context epoch** và **request token** để chặn phản hồi bất đồng bộ không còn hợp lệ; hiểu vì sao `switchMap`/unsubscribe vẫn cần reducer guard trong một số kiến trúc.
6. Dùng `createEntityAdapter` và selectors để cache entity theo ID nhưng giữ metadata danh sách, query và freshness tách biệt.
7. Xây NgRx Effects cho GET + mutation, dùng operator concurrency thích hợp, kiểm HTTP 200/empty/error/cancel và xử lý trạng thái stale.
8. Trình bày chính sách invalidation cho detail/list/search/pagination, optimistic update, WebSocket, nhiều tab và SSR.
9. Thực hiện kiểm thử reducer, selectors và `HttpTestingController` với các tình huống mutation–GET race, đổi ngữ cảnh và retry.

## 2. Bộ từ vựng đúng: cache còn dữ liệu không có nghĩa dữ liệu còn mới

### 2.1. Các thao tác và ý nghĩa khác nhau

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Cache hit** | Có giá trị lưu theo key | `entities['C-101']` trả về Course |
| **Fresh** | Giá trị được chấp nhận sử dụng cho ngữ cảnh/phiên bản hiện tại | GET mới nhất đã thành công và không có sự kiện làm stale |
| **Stale** | Giá trị còn trong bộ nhớ nhưng không còn bảo đảm là mới | Đổi tên Course khiến danh sách đã lọc có thể sai |
| **Invalidate** | Đánh dấu không còn fresh; có thể giữ giá trị | `listStale=true`, tăng epoch |
| **Evict** | Xóa một entry khỏi cache | Loại Course C-101 khỏi `entities` sau xóa xác nhận |
| **Clear/reset** | Xóa một phạm vi cache và metadata | User A logout: bỏ toàn bộ cache riêng của A |
| **Refetch** | Khởi động GET mới để lấy dữ liệu | Bấm “Làm mới danh sách” |
| **Revalidate** | Kiểm với nguồn có thẩm quyền rồi cập nhật freshness | GET hoặc conditional request có ETag |
| **Optimistic update** | Hiển thị thay đổi trước khi server xác nhận | Toggle Favorite rồi PATCH; rollback nếu lỗi |

Invalidation **không nhất thiết xóa dữ liệu** và **không tự gửi HTTP**. Một action có thể chỉ đánh dấu stale. Việc tự refetch ngay lập tức, chỉ refetch khi màn hình được xem, hay đợi người dùng bấm Retry là **chính sách riêng**, cần được ghi rõ.

### 2.2. Hai loại “dữ liệu cũ” có yêu cầu xử lý khác nhau

**Cũ do nghiệp vụ:** user A vẫn có quyền xem C-101, nhưng Course vừa đổi tên. Có thể giữ tiêu đề cũ trong lúc revalidate **nếu UI ghi rõ “Dữ liệu cũ — đang làm mới”** và nghiệp vụ cho phép.

**Cũ do quyền:** user A đã logout, chuyển sang user B hoặc vai trò bị thu hồi. Không nên tiếp tục hiển thị dữ liệu của A dưới bất kỳ nhãn “stale” nào. Phải reset hoặc phân vùng dữ liệu trước khi B đọc.

Chính sách “giữ cache thêm 5 phút rồi tự hết hạn” có thể giảm request, nhưng **không** thay thế reset/cách ly theo user, tenant hoặc quyền.

### 2.3. Sơ đồ ba trục của tính hợp lệ

```text
Giá trị có thể dùng cho màn hình?
  |
  +-- Đúng CONTEXT? (user, tenant, permission scope)
  |       |
  |       +-- Không  -> HARD RESET / KHÔNG HIỂN THỊ
  |       |
  |       +-- Có
  |            |
  |            +-- Đúng ID/QUERY? (route, filter, page, sort)
  |            |       |
  |            |       +-- Không -> KHÔNG ĐƯỢC COI LÀ KẾT QUẢ HIỆN TẠI
  |            |
  |            +-- Còn FRESH? (mutation, event, TTL, revision)
  |                    |
  |                    +-- Không -> STALE + REVALIDATE
  |                    +-- Có    -> HIỂN THỊ NHƯ DỮ LIỆU MỚI
```

Một entity có thể vẫn tồn tại trong `entities` nhưng không thuộc danh sách filter hiện hành. Ngược lại, một item có thể nằm trong `listIds` nhưng vừa bị server xóa; phải cập nhật/invalidate membership. Vì vậy, **entity cache** và **query result cache** cần hợp đồng riêng.

## 3. Năm tình huống cần invalidation

### 3.1. Đổi tên Course khi danh sách đang cache

```text
T0: GET?q=angular -> [C-101(title='Angular cơ bản')]
T1: User sửa C-101 -> PATCH title='Angular Signals'
T2: PATCH thành công, server trả Course canonical
T3: Store cập nhật entities['C-101'] bằng bản canonical
T4: Mark list/search results STALE
T5: Tải lại GET?q=angular theo policy
```

Nếu bộ lọc của trang là `title contains 'cơ bản'`, Course mới **có thể không còn thuộc danh sách** sau đổi tên. Chỉ `updateOne` entity mà không invalidation membership sẽ khiến UI vẫn hiển thị một item không còn phù hợp query.

### 3.2. Xóa một Course

Xóa thành công C-101 thường cần `removeOne('C-101')` và xóa ID khỏi các collection đã biết. Nhưng còn **tổng số**, **cursor**, **phân trang** và **kết quả tìm kiếm** chưa chắc sửa đúng bằng cách trừ 1. Giải pháp an toàn là invalidate các query bị ảnh hưởng và refetch theo nguồn có thẩm quyền.

### 3.3. Chuyển từ query A sang query B

Đây là **thay đổi identity của kết quả**, không nhất thiết làm query A stale. Có thể giữ cache A cho lần quay lại, nhưng response A đang pending **không được ghi vào view của B**. `switchMap` phù hợp với một màn hình latest-wins; nếu cache nhiều query song song thì cần request registry riêng theo key.

### 3.4. Chuyển user/tenant/quyền

User A, tenant T1 → user B, tenant T2: cache hiện hành bị reset theo **context boundary**. Một HTTP bắt đầu ở T1 mà tới muộn sau chuyển sang T2 phải bị hủy hoặc bị reducer từ chối, kể cả URL/query giống nhau.

### 3.5. Event từ nơi khác

Course có thể đổi do admin, background sync, WebSocket hoặc tab khác. Không có mutation action cục bộ không đồng nghĩa cache còn mới. Cần policy invalidation bởi server event/version/TTL/visibility. Sự kiện broadcast từ browser tab khác **không phải bằng chứng đã được server chấp thuận** nếu chưa xác thực.

## 4. Cache key: tránh lấy nhầm dữ liệu dù code fetch đúng

Một key như `'courses:angular'` là thiếu ngữ cảnh nếu cùng từ khóa có kết quả khác theo user hoặc tenant.

### 4.1. Định danh ngữ cảnh rõ ràng

Tệp `catalog-context.ts`:

```ts
export interface CatalogContext {
  readonly tenantId: string;
  readonly userId: string;
  // Đại diện chính sách quyền đã được auth layer xác nhận,
  // KHÔNG phải access token hay dữ liệu bí mật.
  readonly permissionScope: string;
  readonly locale: string;
}

export function contextKey(
  context: CatalogContext
): string {
  return JSON.stringify([
    context.tenantId,
    context.userId,
    context.permissionScope,
    context.locale
  ]);
}

export function sameContext(
  left: CatalogContext | null,
  right: CatalogContext | null
): boolean {
  return left !== null &&
    right !== null &&
    contextKey(left) === contextKey(right);
}

export function normalizeQuery(query: string): string {
  return query.trim().toLowerCase();
}
```

Đây là **key định danh ứng dụng**, không phải chứng thực. Client có thể tự sửa local state, vì vậy backend phải kiểm token/cookie và quyền tenant độc lập. `permissionScope` là một nhãn scope/revision do auth layer cung cấp; nếu quyền thay đổi nhưng nhãn không đổi, cache key cũng không tự nhận ra thay đổi. Auth coordinator phải phát sự kiện invalidate/reset khi quyền bị thu hồi.

`locale` chỉ cần thuộc key nếu nội dung/query phụ thuộc ngôn ngữ. Nếu sort, page, search query hoặc feature flag ảnh hưởng đến kết quả, đưa chúng vào **query cache key** thay vì nhồi mọi biến vào entity ID:

```ts
export interface CourseListParams {
  readonly query: string;
  readonly sort: 'title' | 'recent';
  readonly page: number;
  readonly pageSize: number;
}

export function listCacheKey(
  context: CatalogContext,
  params: CourseListParams
): string {
  return JSON.stringify([
    contextKey(context),
    normalizeQuery(params.query),
    params.sort,
    params.page,
    params.pageSize
  ]);
}
```

Khi dùng backend cursor thay cho page số, cache key phải bao gồm cursor/token phù hợp, đồng thời bảo đảm không ghi cursor nhạy cảm vào log. Cùng một Course ID có thể được dùng chung trong entity cache **trong một context**, còn các query result lists giữ các IDs/thứ tự riêng.

### 4.2. Tránh collision và key độc hại

Nối chuỗi đơn giản `tenant + ':' + user + ':' + query` có thể nhập nhằng nếu các thành phần chứa dấu `:`. `JSON.stringify` trên tuple ổn định giúp phân biệt thứ tự trường và dấu phân cách. Với dictionary object, các key bất kỳ như `__proto__` cần được xử lý an toàn; có thể dùng `Map`/`Object.create(null)` hoặc các adapter chính thức, không copy untrusted input thành property trên object không được kiểm soát.

**Không lưu access token trong key/cache**, vì nó có thể xuất hiện trong logs, Devtools hoặc export state. Dùng context ID không bí mật và quản lý phiên/authorization ở tầng riêng.

### 4.3. Context change khác route change

| Biến thay đổi | Có nên reset toàn entity cache riêng của phiên? | Có nên invalidate/refetch view? |
| --- | --- | --- |
| Search query | Không, nếu còn cùng context | Có, chỉ view/query mới |
| Sort/page | Không | Có, kết quả query key mới |
| Cập nhật Course | Không nhất thiết | Có, các danh sách phụ thuộc entity |
| Đổi locale với nội dung localized | Tùy namespace; có thể reset/đổi partition | Có |
| Logout/đổi user | **Có hoặc chuyển partition hoàn toàn** | Có, không được render phiên trước |
| Đổi tenant | **Có hoặc chuyển partition theo tenant** | Có |
| Thu hồi quyền/role | **Có với dữ liệu riêng bị ảnh hưởng** | Có |
| Token refresh nhưng quyền/ngữ cảnh không đổi | Không nhất thiết | Không tự động, trừ policy auth |

## 5. Bất biến dữ liệu cần kiểm trước khi triển khai

Một cache có thể ghi dữ liệu sai **mà không ném lỗi TypeScript**. Các bất biến sau là nền tảng:

1. **Context isolation:** mọi response chỉ được commit nếu context tại lúc response xử lý vẫn trùng context khởi tạo request.
2. **Request identity:** với view latest-wins, chỉ request ID còn active được phép cập nhật view.
3. **Invalidation epoch:** nếu mutation/invalidation/context change đã tăng epoch từ khi GET bắt đầu, GET cũ không được commit.
4. **Entity identity:** response `Course.id` khớp ID được yêu cầu khi cập nhật detail; list không có duplicate IDs nếu hợp đồng yêu cầu duy nhất.
5. **Query membership:** danh sách IDs của filter/sort/page không được coi là fresh sau mutation có thể làm thay đổi thành viên hoặc thứ tự.
6. **Immutable transitions:** reducer cập nhật entity/metadata không mutate state trước; selectors phụ thuộc reference để memoize.
7. **No privilege leakage:** sau logout/đổi scope, không dùng stale cache trước để hiển thị cho người dùng mới.
8. **Clear status semantics:** chưa tải, đang tải, đã tải rỗng, lỗi và stale phải phân biệt; `entities[id]===undefined` chưa đủ chứng minh HTTP 404.

**Thứ tự chấp nhận response:** kiểm context → token → epoch → dữ liệu → cập nhật. Thứ tự này ngăn việc validate hoặc upsert một payload vốn đã không còn thuộc phiên hiện hành.

## 6. Mô hình mẫu: một danh sách đang xem và cache entity chuẩn hóa

Để dễ thấy race condition, ví dụ chính quản lý **một danh sách đang active** tại một thời điểm, nhưng cache entity có thể chứa bản ghi từ các lần tải trước. Mỗi lần đổi query, danh sách active thay đổi; adapter `entities` vẫn có thể giữ Course khác cùng context. Ở mục 13 sẽ mở rộng thành cache nhiều query/pagination.

### 6.1. Entity và state

Tệp `courses.model.ts`:

```ts
export interface Course {
  readonly id: string;
  readonly title: string;
  readonly category: string;
  readonly revision: number;
}
```

`revision` được giả định do backend tăng khi Course được sửa; nó hỗ trợ đối chiếu dữ liệu, nhưng **không tự động** trở thành cơ chế optimistic locking nếu backend không kiểm version/ETag.

Tệp `courses-cache.state.ts`:

```ts
import type { EntityState } from '@ngrx/entity';
import { createEntityAdapter } from '@ngrx/entity';
import type { Course } from './courses.model';
import type { CatalogContext } from './catalog-context';

export type ListStatus = 'idle' | 'loading' | 'ready' | 'error';

export interface PendingListRequest {
  readonly requestId: number;
  readonly epoch: number;
  readonly contextKey: string;
  readonly query: string;
}

export interface PendingSave {
  readonly operationId: number;
  readonly contextKey: string;
  readonly courseId: string;
}

export interface CoursesCacheState extends EntityState<Course> {
  readonly context: CatalogContext | null;
  // Tăng mỗi khi invalidate hoặc chuyển ngữ cảnh.
  readonly epoch: number;
  readonly activeQuery: string;
  // Thứ tự/thành viên của kết quả GET query hiện hành.
  readonly listIds: ReadonlyArray<string>;
  readonly listStatus: ListStatus;
  readonly listStale: boolean;
  readonly listPending: PendingListRequest | null;
  readonly listError: string | null;
  readonly pendingSave: PendingSave | null;
  readonly saveError: string | null;
}

export const coursesAdapter = createEntityAdapter<Course>({
  selectId: course => course.id,
  sortComparer: false
});

export function emptyCoursesCache(
  epoch: number,
  context: CatalogContext | null
): CoursesCacheState {
  return coursesAdapter.getInitialState({
    context,
    epoch,
    activeQuery: '',
    listIds: [] as ReadonlyArray<string>,
    listStatus: 'idle' as ListStatus,
    listStale: false,
    listPending: null as PendingListRequest | null,
    listError: null as string | null,
    pendingSave: null as PendingSave | null,
    saveError: null as string | null
  });
}

export const initialCoursesCacheState =
  emptyCoursesCache(0, null);
```

**Tách hai tập ID:**

- `ids` của NgRx Entity = **toàn bộ entity IDs đang cache trong context**.
- `listIds` = **những ID trả về cho query hiện hành, theo thứ tự response**.

Ví dụ đã cache C-101, C-202, C-303 nhưng query `rxjs` chỉ trả C-202:

```text
state.ids       = [C-101, C-202, C-303]
state.listIds   = [C-202]
state.entities  = {C-101:..., C-202:..., C-303:...}
state.listStale = false
```

Không dùng `selectAll` của adapter để render kết quả tìm kiếm `rxjs`, vì nó sẽ đưa cả C-101, C-303 lên màn hình. Ngược lại, xóa entity ngay khi item không còn thuộc query là không đúng nếu entity vẫn thuộc cache chi tiết/danh sách khác.

### 6.2. Vì sao cần cả `requestId` lẫn `epoch`?

**`requestId`** đại diện cho **một lần GET cụ thể**: GET A, GET B hoặc Retry cùng query. **`epoch`** đại diện cho **thế hệ hợp lệ của cache**: khi mutation thành công, có invalidation hoặc context đổi, mọi GET đã bắt đầu ở epoch cũ không còn được phép commit.

```text
epoch=10, requestId=51: GET q=angular bắt đầu
epoch=10, requestId=52: GET q=rxjs thay GET trước
epoch=11: PATCH C-101 thành công, list bị invalidated
GET requestId=52 tới muộn (epoch=10)
    -> BỊ TỪ CHỐI dù vẫn là requestId cuối trước invalidation
```

Nếu chỉ so requestId, một GET không bị thay bằng GET khác có thể vẫn là “request hiện hành” sau khi một mutation đã thay đổi server. Nếu chỉ so epoch, hai GET liên tiếp trong cùng epoch vẫn có thể trả ngược thứ tự. Vì vậy hai token giải quyết **hai loại race khác nhau**.

### 6.3. Epoch không thay cho version của backend

`epoch` là số nguyên local của client: nó biết những sự kiện client đã xử lý. Nó **không biết** user khác vừa sửa trên server trừ khi ứng dụng nhận event/TTL/revalidate. `revision` hoặc ETag là metadata của server, hữu ích để tránh ghi phiên bản cũ khi backend hỗ trợ.

Trong bộ nhớ của một Store instance, tăng `epoch` có thể đủ để phân biệt thế hệ. Nếu persist state/reload, hoặc nhiều store instances dùng chung cache ngoài, cần cơ chế session/key/epoch phù hợp theo phạm vi; đừng lấy một biến số local làm global version.

## 7. Actions phản ánh ngữ cảnh, GET và mutation

Tệp `courses-cache.actions.ts`:

```ts
import { createAction, props } from '@ngrx/store';
import type { CatalogContext } from './catalog-context';
import type { Course } from './courses.model';

export const contextSelected = createAction(
  '[Auth Context] Selected',
  props<{ context: CatalogContext }>()
);

export const contextCleared = createAction(
  '[Auth Context] Cleared'
);

export const listRequested = createAction(
  '[Course List] Load Requested',
  props<{ requestId: number; query: string }>()
);

export const listLoaded = createAction(
  '[Courses API] List Loaded',
  props<{
    requestId: number;
    epoch: number;
    contextKey: string;
    query: string;
    courses: ReadonlyArray<Course>;
  }>()
);

export const listFailed = createAction(
  '[Courses API] List Failed',
  props<{
    requestId: number;
    epoch: number;
    contextKey: string;
    query: string;
    message: string;
  }>()
);

export const listInvalidated = createAction(
  '[Course Cache] List Invalidated',
  props<{
    contextKey: string;
    reason: 'server-event' | 'manual' | 'query-dependency';
  }>()
);

export const courseSaveRequested = createAction(
  '[Course Editor] Save Requested',
  props<{
    operationId: number;
    id: string;
    title: string;
  }>()
);

export const courseSaved = createAction(
  '[Courses API] Course Saved',
  props<{
    operationId: number;
    contextKey: string;
    course: Course;
  }>()
);

export const courseSaveFailed = createAction(
  '[Courses API] Course Save Failed',
  props<{
    operationId: number;
    contextKey: string;
    id: string;
    message: string;
  }>()
);

// Được phát SAU khi backend xác nhận xóa,
// hoặc từ event server có xác thực và đúng scope.
export const courseDeleted = createAction(
  '[Courses API] Course Deleted',
  props<{ contextKey: string; id: string }>()
);
```

Các action kết quả mang `contextKey` do Effect gắn từ **snapshot context lúc request bắt đầu**, không phải key lấy lại từ Store khi callback chạy. Nếu callback đọc context mới để “gắn nhãn lại” response cũ, nó sẽ vô tình biến dữ liệu của A thành phản hồi có vẻ thuộc B.

**Quy ước command:** `contextSelected` chỉ dispatch **khi ngữ cảnh thật sự thay đổi** hoặc có yêu cầu reset context có chủ đích. Nếu phát lặp action cùng context trong lúc GET pending, cần đảm bảo Effect không hủy request vô cớ; ví dụ dưới dùng một bộ lọc để chỉ coi context khác là teardown.

## 8. Reducer: invalidation phải chặn response đến muộn

Reducer là nơi quyết định “có còn được commit không”, độc lập với việc một HTTP Observable có bị cancel thật sự hay không. Tệp `courses-cache.reducer.ts`:

```ts
import { createReducer, on } from '@ngrx/store';
import {
  contextKey, normalizeQuery, sameContext
} from './catalog-context';
import { coursesAdapter, emptyCoursesCache,
  initialCoursesCacheState
} from './courses-cache.state';
import type { CoursesCacheState } from './courses-cache.state';
import {
  contextSelected, contextCleared,
  listRequested, listLoaded, listFailed, listInvalidated,
  courseSaveRequested, courseSaved, courseSaveFailed,
  courseDeleted
} from './courses-cache.actions';

function matchesListResult(
  state: CoursesCacheState,
  payload: {
    requestId: number;
    epoch: number;
    contextKey: string;
    query: string;
  }
): boolean {
  const pending = state.listPending;
  return pending !== null &&
    state.context !== null &&
    contextKey(state.context) === payload.contextKey &&
    state.epoch === payload.epoch &&
    pending.epoch === payload.epoch &&
    pending.requestId === payload.requestId &&
    pending.contextKey === payload.contextKey &&
    pending.query === payload.query;
}

function invalidateActiveList(
  state: CoursesCacheState
): CoursesCacheState {
  return {
    ...state,
    epoch: state.epoch + 1,
    listPending: null,
    listStatus: state.listStatus === 'loading'
      ? 'idle'
      : state.listStatus,
    listStale: true,
    listError: null
  };
}

export const coursesCacheReducer = createReducer(
  initialCoursesCacheState,

  on(contextSelected, (state, { context }): CoursesCacheState =>
    sameContext(state.context, context)
      ? state
      : emptyCoursesCache(state.epoch + 1, context)
  ),

  on(contextCleared, (state): CoursesCacheState =>
    emptyCoursesCache(state.epoch + 1, null)
  ),

  on(listRequested, (state, action): CoursesCacheState => {
    if (state.context === null) return state;
    const query = normalizeQuery(action.query);
    const sameQuery = state.activeQuery === query;

    return {
      ...state,
      activeQuery: query,
      listIds: sameQuery ? state.listIds : [],
      listStatus: 'loading',
      listStale: sameQuery ? state.listStale : false,
      listError: null,
      listPending: {
        requestId: action.requestId,
        epoch: state.epoch,
        contextKey: contextKey(state.context),
        query
      }
    };
  }),

  on(listLoaded, (state, action): CoursesCacheState => {
    if (!matchesListResult(state, action)) return state;

    // API contract: một snapshot ĐẦY ĐỦ của query hiện hành.
    // Không setAll entity cache: có thể còn entity từ query khác.
    const ids = action.courses.map(course => course.id);
    return coursesAdapter.upsertMany(action.courses, {
      ...state,
      listIds: ids,
      listStatus: 'ready',
      listStale: false,
      listPending: null,
      listError: null
    });
  }),

  on(listFailed, (state, action): CoursesCacheState =>
    !matchesListResult(state, action)
      ? state
      : {
          ...state,
          listStatus: 'error',
          listPending: null,
          listError: action.message
        }
  ),

  on(listInvalidated, (state, action): CoursesCacheState =>
    state.context !== null &&
    contextKey(state.context) === action.contextKey
      ? invalidateActiveList(state)
      : state
  ),

  on(courseSaveRequested, (state, action): CoursesCacheState => {
    if (state.context === null || state.pendingSave !== null) {
      return state;
    }
    return {
      ...state,
      saveError: null,
      pendingSave: {
        operationId: action.operationId,
        contextKey: contextKey(state.context),
        courseId: action.id
      }
    };
  }),

  on(courseSaved, (state, action): CoursesCacheState => {
    const pending = state.pendingSave;
    if (
      state.context === null ||
      pending === null ||
      contextKey(state.context) !== action.contextKey ||
      pending.contextKey !== action.contextKey ||
      pending.operationId !== action.operationId ||
      pending.courseId !== action.course.id
    ) {
      return state;
    }

    // Server đã xác nhận bản canonical.
    // Mutation có thể thay membership/sort của nhiều list.
    const invalidated = invalidateActiveList({
      ...state,
      pendingSave: null,
      saveError: null
    });
    return coursesAdapter.setOne(action.course, invalidated);
  }),

  on(courseSaveFailed, (state, action): CoursesCacheState => {
    const pending = state.pendingSave;
    if (
      state.context === null ||
      pending === null ||
      contextKey(state.context) !== action.contextKey ||
      pending.contextKey !== action.contextKey ||
      pending.operationId !== action.operationId ||
      pending.courseId !== action.id
    ) {
      return state;
    }
    return {
      ...state,
      pendingSave: null,
      saveError: action.message
    };
  }),

  on(courseDeleted, (state, action): CoursesCacheState => {
    if (
      state.context === null ||
      contextKey(state.context) !== action.contextKey
    ) {
      return state;
    }
    const invalidated = invalidateActiveList({
      ...state,
      listIds: state.listIds.filter(id => id !== action.id)
    });
    return coursesAdapter.removeOne(action.id, invalidated);
  })
);
```

### 8.1. Những bất biến reducer bảo vệ

- `contextSelected` và `contextCleared` **reset entities + list + pending operations** và **tăng epoch**, kể cả khi context sau đó dùng lại cùng user ID.
- `listRequested` gắn `requestId`, `epoch`, `contextKey` và `query` vào pending. GET mới cùng query vẫn có request ID mới, nên Retry hoạt động.
- `listLoaded` chỉ commit sau khi **tất cả** identity checks đạt. Khi mutation thành công hoặc invalidation xảy ra, `epoch` tăng và pending bị xóa: response GET trước đó bị từ chối dù Effect có lỗi không hủy.
- `upsertMany` cập nhật entity cache nhưng `listIds` lưu thành viên/thứ tự của **snapshot query hiện hành**. Không xóa tất cả entity không nằm trong filter mới.
- `courseSaved` chỉ chấp nhận save response khớp **context + operation ID + entity ID**; sau đó ghi bản canonical bằng `setOne` và invalidate danh sách.
- `courseDeleted` loại entity và ID rõ ràng, đồng thời đánh dấu những metadata liên quan cần revalidate.
- `courseSaveFailed` không tự cập nhật entity nếu đây là mutation **không optimistic**. Nếu đã optimistic, cần rollback/reconciliation riêng (mục 15).

### 8.2. Vì sao cần `listStale` dù đã có `listStatus`?

`listStatus='ready'` có thể là “GET đã hoàn thành ở một thời điểm”, còn `listStale=true` nghĩa là một sự kiện sau đó làm kết quả **không còn được công nhận fresh**. Không ép trạng thái `ready` thành `error` khi có mutation: mutation không làm HTTP GET trước đó “thất bại”, nó làm snapshot **hết giá trị mới**.

Nếu một GET đang loading bị invalidate, helper chuyển status sang `idle` và xóa pending. Đây là contract của bản mẫu: **cần phát một lệnh tải mới** để làm fresh lại. Trong UX thực, có thể đặt phase `'stale'`/`'refreshing'` tường minh hoặc giữ cache cũ có nhãn; selectors mục 11 sẽ phân loại hiển thị.

### 8.3. Một tình huống không thể giải quyết chỉ bằng reducer

Nếu **server không gửi event** khi user khác sửa Course, epoch phía client không đổi. Client có thể tiếp tục hiển thị dữ liệu đã cũ mà không biết. Reducer guard bảo vệ **thứ tự sự kiện mà client đã nhận**, không đảm bảo strong consistency với backend. Cần TTL/revalidate, WebSocket event, version/ETag hoặc cơ chế subscription khác theo yêu cầu sản phẩm.

## 9. API adapter: trả dữ liệu canonical và kiểm schema tối thiểu

`HttpClient.get<Course[]>` chỉ khai báo **kiểu TypeScript mong đợi**, không tự kiểm dữ liệu JSON runtime. Nếu server gửi list có ID trùng, hoặc một PATCH thành công nhưng trả Course sai ID, ta phải phân loại là lỗi hợp đồng thay vì cho adapter ghi thẳng vào state.

### 9.1. Kiểm payload một Course và một danh sách

Tệp `courses-api.validation.ts`:

```ts
import type { Course } from './courses.model';

export function isCourse(value: unknown): value is Course {
  if (!value || typeof value !== 'object') return false;
  const obj = value as Record<string, unknown>;
  return typeof obj['id'] === 'string' &&
    obj['id'].trim().length > 0 &&
    typeof obj['title'] === 'string' &&
    typeof obj['category'] === 'string' &&
    typeof obj['revision'] === 'number' &&
    Number.isInteger(obj['revision']) &&
    obj['revision'] >= 0;
}

export function isCourseList(
  value: unknown
): value is ReadonlyArray<Course> {
  if (!Array.isArray(value)) return false;
  const ids = new Set<string>();
  for (const item of value) {
    if (!isCourse(item) || ids.has(item.id)) return false;
    ids.add(item.id);
  }
  return true;
}
```

Theo contract của ví dụ, một response `[]` là **danh sách thành công rỗng**, không phải lỗi. Validator chấp nhận `[]`; duplicate ID hoặc thiếu ID thì từ chối. Validator thực tế có thể yêu cầu schema đầy đủ, giới hạn độ dài, enum fields, version và dữ liệu theo tenant; code trên chỉ là mức tối thiểu phục vụ bài học.

### 9.2. Service không quyết định cache freshness

Tệp `courses-api.service.ts`:

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import type { CatalogContext } from './catalog-context';

@Injectable({ providedIn: 'root' })
export class CoursesApiService {
  private readonly http = inject(HttpClient);

  list(
    context: CatalogContext,
    query: string
  ): Observable<unknown> {
    const url =
      '/api/tenants/' +
      encodeURIComponent(context.tenantId) +
      '/courses';

    return this.http.get<unknown>(url, {
      params: { q: query, locale: context.locale }
    });
  }

  saveTitle(
    context: CatalogContext,
    id: string,
    title: string
  ): Observable<unknown> {
    const url =
      '/api/tenants/' +
      encodeURIComponent(context.tenantId) +
      '/courses/' +
      encodeURIComponent(id);

    return this.http.patch<unknown>(url, { title });
  }
}
```

Để đơn giản, API trả Course canonical mới sau PATCH. User ID và permission scope không được tin vì chúng được client gửi: backend phải suy danh tính từ phiên được xác thực và xác minh user có quyền trong tenant này, kiểm version/ETag nếu hỗ trợ. Không dùng `contextKey` làm credential.

Trong một ứng dụng thật, nếu server áp `Cache-Control`, ETag hoặc CDN, cần thiết kế thêm **HTTP caching layer**; invalidation NgRx Store không tự xóa cache trình duyệt/proxy.

## 10. Effects: GET latest-wins và mutation bảo vệ context

NgRx Effects sở hữu I/O, còn reducer quyết định state có chấp nhận action kết quả không. GET danh sách dùng `switchMap` vì màn hình chỉ quan tâm query mới nhất. PATCH là thao tác ghi: không dùng `switchMap` một cách máy móc với kỳ vọng server sẽ tự rollback khi client ngừng nghe.

### 10.1. GET effect — chụp context và epoch tại lúc dispatch

Tệp `courses-cache.effects.ts`:

```ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { Store } from '@ngrx/store';
import { concatLatestFrom } from '@ngrx/operators';
import {
  EMPTY, catchError, filter, map, mergeMap,
  of, switchMap, takeUntil
} from 'rxjs';

import {
  contextKey, normalizeQuery, sameContext
} from './catalog-context';
import { CoursesApiService } from './courses-api.service';
import { isCourse, isCourseList } from './courses-api.validation';
import { selectCoursesCacheState } from './courses-cache.selectors';
import {
  contextSelected, contextCleared, listRequested,
  listLoaded, listFailed, listInvalidated,
  courseSaveRequested, courseSaved, courseSaveFailed,
  courseDeleted
} from './courses-cache.actions';

@Injectable()
export class CoursesCacheEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly api = inject(CoursesApiService);

  readonly loadList$ = createEffect(() =>
    this.actions$.pipe(
      ofType(listRequested),
      // Reducer đã xử lý action trước khi Effects đọc snapshot.
      concatLatestFrom(() =>
        this.store.select(selectCoursesCacheState)
      ),
      switchMap(([action, snapshot]) => {
        const pending = snapshot.listPending;
        const context = snapshot.context;
        const query = normalizeQuery(action.query);

        // Không khởi chạy GET cho action chưa được reducer chấp nhận.
        if (
          !context ||
          !pending ||
          pending.requestId !== action.requestId ||
          pending.query !== query
        ) {
          return EMPTY;
        }

        const capturedContextKey = contextKey(context);
        const capturedEpoch = snapshot.epoch;

        const invalidation$ = this.actions$.pipe(
          ofType(
            contextSelected, contextCleared,
            listInvalidated, courseSaved, courseDeleted
          ),
          filter(event => {
            if (event.type === contextCleared.type) {
              return true;
            }
            if (event.type === contextSelected.type) {
              // Chỉ hủy nếu thực sự chuyển context.
              return !sameContext(context, event.context);
            }
            // Mutation từ user/tenant cũ không hủy GET context mới.
            return event.contextKey === capturedContextKey;
          })
        );

        return this.api.list(context, query).pipe(
          map(payload => {
            if (!isCourseList(payload)) {
              throw new Error('Invalid Course[] response');
            }
            return listLoaded({
              requestId: action.requestId,
              epoch: capturedEpoch,
              contextKey: capturedContextKey,
              query,
              courses: payload
            });
          }),
          catchError(() => of(listFailed({
            requestId: action.requestId,
            epoch: capturedEpoch,
            contextKey: capturedContextKey,
            query,
            message: 'Không tải được danh sách khóa học.'
          }))),
          // Cancel cả GET khi mutation/context invalidates nó.
          takeUntil(invalidation$)
        );
      })
    )
  );

  readonly saveTitle$ = createEffect(() =>
    this.actions$.pipe(
      ofType(courseSaveRequested),
      concatLatestFrom(() =>
        this.store.select(selectCoursesCacheState)
      ),
      mergeMap(([action, snapshot]) => {
        const context = snapshot.context;
        const pending = snapshot.pendingSave;

        if (
          !context ||
          !pending ||
          pending.operationId !== action.operationId ||
          pending.courseId !== action.id ||
          pending.contextKey !== contextKey(context)
        ) {
          return EMPTY;
        }

        const capturedContextKey = contextKey(context);

        return this.api.saveTitle(
          context, action.id, action.title
        ).pipe(
          map(payload =>
            isCourse(payload) && payload.id === action.id
              ? courseSaved({
                  operationId: action.operationId,
                  contextKey: capturedContextKey,
                  course: payload
                })
              : courseSaveFailed({
                  operationId: action.operationId,
                  contextKey: capturedContextKey,
                  id: action.id,
                  message: 'API trả về bản ghi không hợp lệ.'
                })
          ),
          catchError(() => of(courseSaveFailed({
            operationId: action.operationId,
            contextKey: capturedContextKey,
            id: action.id,
            message: 'Không lưu được khóa học.'
          })))
        );
      })
    )
  );
}
```

### 10.2. Vì sao GET có `takeUntil` và reducer vẫn có guard?

Khi mutation thành công, `courseSaved` làm hai việc **độc lập**:

1. **Reducer** tăng epoch, bỏ `listPending` và đánh dấu stale. Bất kỳ `listLoaded` đến muộn nào mang epoch cũ đều bị từ chối.
2. **GET Effect** nhận `courseSaved` trong `invalidation$`, unsubscribe request HTTP đang pending. Điều này giảm công việc không cần thiết và khiến client không chờ response cũ nữa.

**Reducer guard là bảo đảm cuối cùng của state.** Nếu có một nguồn callback không hỗ trợ hủy hoặc ai đó dispatch `listLoaded` thủ công từ một integration khác, subscription cancellation không bảo vệ được state. Guard token/epoch vẫn từ chối.

### 10.3. Vì sao `contextKey` phải chụp trước HTTP?

`snapshot.context` là context lúc action GET được reducer chấp nhận. Effect chụp `capturedContextKey`/`capturedEpoch` **trước khi gọi HTTP** và gắn chúng vào success/failure.

Anti-pattern:

```ts
// SAI: callback của GET A đến sau khi Store chuyển sang user B,
// lấy context B để gắn lên response A.
map(courses => listLoaded({
  contextKey: contextKey(currentContextFromStore()),
  // ...
}));
```

Trong code production, API service nhận context snapshot. Sau đổi user, result A không được “nâng cấp” thành result B. Ngoài ra action `contextSelected` phải do auth/session coordinator đáng tin cậy phát ra; reducer chỉ bảo vệ tính nhất quán trong client, không tự xác thực quyền.

### 10.4. Lưu ý mutation đã gửi tới server

`mergeMap` không hủy PATCH chỉ vì người dùng chuyển context. Đây là chủ ý: **unsubscribe PATCH không đồng nghĩa rollback server**. PATCH của A có thể hoàn thành sau khi B đã đăng nhập:

```text
T0  A context active -> PATCH C-101
T1  contextSelected(B) -> reducer reset toàn bộ cache
T2  PATCH A trả Course mới
T3  courseSaved(contextKey=A, operationId cũ)
T4  reducer của B từ chối, KHÔNG upsert entity A
```

Effect GET của B cũng **không** bị action `courseSaved(A)` hủy nhầm, vì `invalidation$` lọc contextKey. Tuy vậy, PATCH A có thể đã commit trên server: cần reconciliation, thông báo trạng thái phù hợp khi quyền phiên thay đổi và idempotency/authorization bên backend. Bài không tuyên bố hủy các mutation đang bay đã hoàn tác server.

### 10.5. Quy tắc “một PATCH pending” của ví dụ

Reducer chỉ chấp nhận một `pendingSave` trong toàn cache hiện hành, nên command save thứ hai trước khi save đầu hoàn tất sẽ bị bỏ qua. Effect kiểm pending snapshot; vì thế nó **không gửi PATCH** cho command bị reducer từ chối. Đây là cơ chế đơn giản để dễ hiểu.

Ứng dụng cần nhiều save song song nên dùng `pendingById`/`operationId` theo từng ID, tránh serialize mọi Course. Nếu cần tuần tự theo cùng ID và song song giữa ID khác, dùng grouped streams/queue với limit và token thích hợp, không dùng một boolean global.

### 10.6. Giới hạn của `switchMap` khi dùng nhiều query

Effect `loadList$` đang dùng một `switchMap` toàn cục vì UI chỉ hiển thị **một query active**. Nếu ứng dụng cần giữ request của `q=angular` và `q=rxjs` song song để làm cache hai tab, effect này sẽ cancel A khi B đến. Khi đó cần **registry request theo cache key** hoặc nhóm stream theo query context, và reducer có `pendingByKey` thay vì một `listPending`.

## 11. Selectors và view model: phải nói rõ dữ liệu stale

Selectors không chạy HTTP và không tự dispatch. Chúng chỉ đọc state và dựng ý nghĩa UI tương ứng.

Tệp `courses-cache.selectors.ts`:

```ts
import {
  createFeatureSelector, createSelector
} from '@ngrx/store';
import { coursesAdapter } from './courses-cache.state';
import type { CoursesCacheState } from './courses-cache.state';
import type { Course } from './courses.model';

export const selectCoursesCacheState =
  createFeatureSelector<CoursesCacheState>('coursesCache');

const entitySelectors =
  coursesAdapter.getSelectors(selectCoursesCacheState);

export const selectEntities = entitySelectors.selectEntities;
export const selectAllCachedCourses = entitySelectors.selectAll;
export const selectEntityCacheTotal = entitySelectors.selectTotal;

export const selectCachedCourse = (id: string) =>
  createSelector(
    selectEntities,
    entities => entities[id]
  );

export const selectActiveContext = createSelector(
  selectCoursesCacheState,
  state => state.context
);

export type CourseListVm =
  | { readonly kind: 'context-required' }
  | { readonly kind: 'idle'; readonly query: string }
  | { readonly kind: 'loading'; readonly query: string }
  | {
      readonly kind: 'refreshing';
      readonly query: string;
      readonly previous: ReadonlyArray<Course>;
    }
  | {
      readonly kind: 'stale';
      readonly query: string;
      readonly previous: ReadonlyArray<Course>;
    }
  | {
      readonly kind: 'ready';
      readonly query: string;
      readonly courses: ReadonlyArray<Course>;
    }
  | { readonly kind: 'empty'; readonly query: string }
  | {
      readonly kind: 'error';
      readonly query: string;
      readonly message: string;
      readonly previous: ReadonlyArray<Course>;
    }
  | {
      readonly kind: 'inconsistent';
      readonly message: string;
    };

export const selectCourseListVm = createSelector(
  selectCoursesCacheState,
  (state): CourseListVm => {
    if (state.context === null) {
      return { kind: 'context-required' };
    }

    // Không lặng lẽ bỏ ID chưa có trong dictionary.
    const missing = state.listIds.find(id =>
      state.entities[id] === undefined
    );
    if (missing !== undefined) {
      return {
        kind: 'inconsistent',
        message: 'Danh sách tham chiếu thực thể chưa được cache.'
      };
    }

    const previous = state.listIds.map(id =>
      state.entities[id] as Course
    );

    if (state.listStatus === 'error') {
      return {
        kind: 'error',
        query: state.activeQuery,
        message: state.listError ??
          'Không tải được danh sách khóa học.',
        previous
      };
    }

    if (state.listStale) {
      return state.listStatus === 'loading'
        ? {
            kind: 'refreshing',
            query: state.activeQuery,
            previous
          }
        : {
            kind: 'stale',
            query: state.activeQuery,
            previous
          };
    }

    if (state.listStatus === 'loading') {
      return { kind: 'loading', query: state.activeQuery };
    }
    if (state.listStatus === 'idle') {
      return { kind: 'idle', query: state.activeQuery };
    }

    return previous.length === 0
      ? { kind: 'empty', query: state.activeQuery }
      : {
          kind: 'ready',
          query: state.activeQuery,
          courses: previous
        };
  }
);
```

### 11.1. Tránh “404 giả” và “fresh giả”

`selectCachedCourse('C-101')` có thể trả `undefined` vì Course chưa được tải, bị evict hoặc không thuộc context hiện hành. Điều đó **không tự xác nhận server trả 404**. Màn hình detail cần metadata request chi tiết riêng.

Tương tự, `state.listIds.length===0` ở trạng thái `idle` hoặc `loading` không đủ để hiển thị “Không có kết quả”. Chỉ nhánh `ready + []` mới thành `empty`.

Sau một mutation, `listStale=true` khiến view model trả `stale` (hoặc `refreshing` nếu một GET mới đã bắt đầu). Nó **không** được trả `ready` như thể collection đã được xác thực lần cuối **sau** mutation.

### 11.2. Vì sao phải kiểm missing entity?

Một delete operation có thể remove entity khỏi `entities`, còn một page query cache khác vẫn giữ ID của entity đó. Nếu selector viết:

```ts
// Có thể che bug dangling ID:
const courses = ids.flatMap(id =>
  entities[id] ? [entities[id]!] : []
);
```

thì một danh sách từng có 20 IDs sẽ âm thầm chỉ render 19 Course mà không biết invariant đã bị phá. Với một ứng dụng nghiêm ngặt, có thể trả `inconsistent`, đánh dấu cache stale và refetch; không tự khẳng định 404 hay sửa thầm membership.

Trong selector mẫu, assertion `as Course` chỉ dùng **sau bước kiểm mọi ID đều tồn tại**, vì TypeScript không tự suy hẹp kiểu qua `find`/`map`; không dùng assertion ấy để che thiếu dữ liệu từ API.

### 11.3. Memoization và trạng thái freshness

`createSelector` memoize theo tham chiếu input. NgRx reducer cập nhật bất biến, nên mỗi state transition có tham chiếu mới. Dù vậy, projector trên **toàn CoursesCacheState** có thể chạy lại khi bất kỳ metadata nào đổi, kể cả khi list không đổi. Khi đo thấy vấn đề, hãy tách các selectors input như `listIds`, `entities`, `listStale`, `listStatus`, `listError` thay vì thêm writable bản sao view model.

Không cache `CourseListVm` bằng một biến module-level dùng chung mọi user: `vm.kind='ready'` có thể hợp lệ với context A nhưng không hợp lệ với B. Selector cấp root Store phải đọc đúng context/freshness và được kiểm qua tests.

## 12. Angular component: nhìn thấy cache stale và chủ động làm mới

### 12.1. Command service dùng bộ đếm token duy nhất

Tệp `courses-cache.commands.ts`:

```ts
import { Injectable, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import type { CatalogContext } from './catalog-context';
import { normalizeQuery, contextKey } from './catalog-context';
import {
  contextSelected, contextCleared, listRequested,
  listInvalidated, courseSaveRequested
} from './courses-cache.actions';

@Injectable({ providedIn: 'root' })
export class CoursesCacheCommands {
  private readonly store = inject(Store);
  private nextRequestId = 0;
  private nextOperationId = 0;

  // Chỉ auth/session coordinator nên gọi phương thức này
  // với context đã được xác minh từ nguồn có thẩm quyền.
  selectContext(context: CatalogContext): void {
    this.store.dispatch(contextSelected({ context }));
  }

  clearContext(): void {
    this.store.dispatch(contextCleared());
  }

  load(query: string): void {
    this.store.dispatch(listRequested({
      requestId: ++this.nextRequestId,
      query: normalizeQuery(query)
    }));
  }

  saveTitle(id: string, title: string): void {
    if (!id.trim() || !title.trim()) return;
    this.store.dispatch(courseSaveRequested({
      operationId: ++this.nextOperationId,
      id,
      title: title.trim()
    }));
  }

  invalidate(
    context: CatalogContext,
    reason: 'server-event' | 'manual' | 'query-dependency'
  ): void {
    this.store.dispatch(listInvalidated({
      contextKey: contextKey(context),
      reason
    }));
  }
}
```

**Bộ đếm được sở hữu bởi một root service**, không do mỗi component tự bắt đầu ở 1. Nếu nhiều source khác có quyền dispatch `listRequested`/`courseSaveRequested` với ID trùng, phải cung cấp một ID generator/correlation policy chung. Trong ứng dụng nhiều tiến trình/tab, token local này **không** thay thế operation ID và version của server.

### 12.2. View chỉ hiển thị kết quả hợp lệ cho context

Tệp `course-list.component.ts`:

```ts
import { Component, inject, signal } from '@angular/core';
import { Store } from '@ngrx/store';
import { CoursesCacheCommands } from './courses-cache.commands';
import {
  selectCourseListVm, selectEntityCacheTotal
} from './courses-cache.selectors';

@Component({
  selector: 'app-course-list',
  standalone: true,
  template: `
    <main>
      <h1>Danh sách khóa học</h1>

      <label for="query">Tìm theo tên</label>
      <input id="query" [value]="query()"
             (input)="onInput($event)" />
      <button type="button" (click)="reload()">Tải/Làm mới</button>

      <p>Entity cache đang giữ {{ cachedCount() }} bản ghi.</p>

      @switch (vm().kind) {
        @case ('context-required') {
          <p>Chưa xác định phiên hoặc tenant để tải dữ liệu.</p>
        }
        @case ('idle') {
          <p>Chưa có danh sách mới. Có thể bấm Tải/Làm mới.</p>
        }
        @case ('loading') {
          <p role="status">Đang tải danh sách...</p>
        }
        @case ('refreshing') {
          <p role="status">
            Dữ liệu cũ đang được kiểm tra lại với server.
          </p>
          <button type="button" (click)="reload()">Yêu cầu lại</button>
        }
        @case ('stale') {
          <p role="status">
            Danh sách đã cũ sau thay đổi dữ liệu.
          </p>
          <button type="button" (click)="reload()">Làm mới ngay</button>
        }
        @case ('empty') {
          <p>Đã tải, không có khóa học phù hợp.</p>
        }
        @case ('error') {
          <p role="alert">Không tải được dữ liệu, hãy thử lại.</p>
          <button type="button" (click)="reload()">Thử lại</button>
        }
        @case ('inconsistent') {
          <p role="alert">Cache cần được đồng bộ lại.</p>
          <button type="button" (click)="reload()">Đồng bộ</button>
        }
        @case ('ready') {
          @if (vm(); as view) {
            @if (view.kind === 'ready') {
              <ul>
                @for (course of view.courses; track course.id) {
                  <li>{{ course.title }} (v{{ course.revision }})</li>
                }
              </ul>
            }
          }
        }
      }
    </main>
  `
})
export class CourseListComponent {
  private readonly store = inject(Store);
  private readonly commands = inject(CoursesCacheCommands);

  readonly query = signal('');
  readonly vm = this.store.selectSignal(selectCourseListVm);
  readonly cachedCount =
    this.store.selectSignal(selectEntityCacheTotal);

  onInput(event: Event): void {
    const target = event.target;
    if (target instanceof HTMLInputElement) {
      this.query.set(target.value);
    }
  }

  reload(): void {
    this.commands.load(this.query());
  }
}
```

Component **không tự đặt context từ một input tùy ý**. Context được xác lập ở app shell/auth coordinator trước khi dùng trang, ví dụ sau khi auth đã hoàn tất. Trong mẫu này UI chỉ tải khi người dùng bấm nút; cách này giúp người học thấy rõ **invalidated không tự động tương đương refetch**.

Nếu muốn tự refetch khi `listStale=true` và màn hình đang visible, đặt trigger ở **một facade/effect có ownership rõ ràng**, không gọi `reload()` trong template interpolation hoặc computed. Tránh vòng lặp “refetch → patch state → effect refetch lần nữa”; chỉ refetch trên **sự kiện invalidation mới** hoặc theo chính sách visibility/TTL có guard.

### 12.3. Cấu hình root Store và HTTP

Tệp `app.config.ts`:

```ts
import type { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { coursesCacheReducer } from './courses-cache.reducer';
import { CoursesCacheEffects } from './courses-cache.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore({ coursesCache: coursesCacheReducer }),
    provideEffects(CoursesCacheEffects)
  ]
};
```

Ví dụ `provideStore({coursesCache:...})` phải khớp key `createFeatureSelector('coursesCache')`. Nếu ứng dụng dùng lazy `provideState`, component phải được render khi feature đã được đăng ký, hoặc dùng selector optional có contract riêng. Không coi feature chưa có là cache miss của Course.

### 12.4. Kết nối auth/context qua một owner

Auth shell có thể dispatch:

```ts
// Pseudo-usage trong auth/session coordinator sau khi
// xác thực/tenant selection đã được xác nhận:
commands.selectContext({
  tenantId: 'T-1',
  userId: 'U-1',
  permissionScope: 'courses:read-write:v3',
  locale: 'vi'
});

// Khi user logout hoặc session bị thay:
commands.clearContext();

// Khi user B đăng nhập, chỉ sau khi đã xác thực:
commands.selectContext({
  tenantId: 'T-2',
  userId: 'U-2',
  permissionScope: 'courses:read:v1',
  locale: 'vi'
});
```

Các ID trong snippet chỉ là fixture. **Không tự suy userId/permissionScope từ localStorage/URL rồi coi là sự thật về quyền**; backend vẫn phải authorize từng API. Trong ứng dụng production, auth service là owner của context transitions và đảm bảo events không bị phát lặp sai thời điểm.

## 13. Invalidation cho nhiều query, pagination và cache dependencies

Mẫu chính chỉ quản lý một query active. Ứng dụng có nhiều filter, tab, trang hoặc autocomplete cần quản lý cache theo key.

### 13.1. Query registry thay vì một `listIds`

Ví dụ khái niệm:

```ts
interface QueryCacheEntry {
  readonly ids: ReadonlyArray<string>;
  readonly status: 'idle' | 'loading' | 'ready' | 'error';
  readonly stale: boolean;
  readonly epoch: number;
  readonly requestId: number | null;
  readonly error: string | null;
  readonly serverTotal: number | null;
  readonly nextCursor: string | null;
}

interface QueryRegistry {
  readonly byKey: Readonly<Record<string, QueryCacheEntry>>;
}

// Key bao gồm context + query + sort + page/cursor.
// entities dùng chung trong cùng context đã được phân vùng.
```

Ví dụ:

```text
entities:
  C-101 -> Course
  C-202 -> Course
  C-303 -> Course

byKey[context(T1,U1):query=angular:page=1].ids:
  [C-101, C-303]

byKey[context(T1,U1):query=rxjs:page=1].ids:
  [C-202]
```

Nếu C-101 đổi tên, cả entry chứa C-101 và các query **có khả năng sẽ chứa C-101 sau khi đổi** đều có thể bị ảnh hưởng. Chỉ invalidate query entry hiện chứa ID là **không đủ**: Course đổi từ `'RxJS nâng cao'` thành `'Angular Signals'` có thể **mới gia nhập query `angular`** dù trước đó không có trong result IDs.

### 13.2. Invalidation theo dependency tags

Một mô hình khác gắn tags/dep keys cho các query:

```ts
type CacheTag =
  | 'CourseList'
  | 'CourseSearch'
  | 'CourseCount'
  | 'CourseDetail';

interface CacheDependency {
  readonly tag: CacheTag;
  readonly contextKey: string;
  readonly entityId?: string;
}
```

Khi `courseSaved(C-101)`, có thể invalidate:

- Detail của C-101 (nếu server trả canonical thì có thể cập nhật trực tiếp detail).
- Các query list/search **có filter/sort phụ thuộc field vừa đổi**.
- Các count, pagination metadata và aggregates liên quan.
- Các computed view models dẫn xuất từ cache đó sẽ được tính lại khi state immutable cập nhật.

**Trade-off:** invalidation quá rộng tăng số GET và chi phí backend; invalidation quá hẹp gây dữ liệu cũ. Cách an toàn ban đầu cho một feature nhỏ là invalidate toàn bộ query list/search **trong cùng context**, nhưng không xóa entity cache khi không cần. Sau khi có dữ liệu đo lường, có thể làm dependency tracking chính xác hơn.

### 13.3. `serverTotal` không phải số entity đang cache

Nếu server có 450 Course nhưng client mới tải 20 item đầu:

```text
EntityState.ids.length    = 20
QueryCacheEntry.ids.length= 20
QueryCacheEntry.serverTotal=450
```

Khi xóa C-101, không mặc định `serverTotal--` là đúng đối với mọi filter/tenant/pagination. Có thể C-101 không thuộc query hiện tại, hoặc backend cập nhật count bất đồng bộ. Đánh dấu aggregate stale và lấy lại canonical count/cursor từ server theo policy.

### 13.4. Refetch khi visible, cache TTL và stale-while-revalidate

Ba chính sách phổ biến:

1. **Manual:** Mutation đánh dấu stale; UI hiện nút “Làm mới” và chỉ refetch khi người dùng yêu cầu.
2. **Eager:** Mutation thành công tự dispatch refetch cho những query đang được xem; cần dedupe và giới hạn request storm.
3. **Lazy/SWR:** Cache được hiển thị với nhãn stale **chỉ trong cùng context có quyền**, revalidate khi component trở lại visible/đọc query, rồi thay bằng response canonical.

TTL có thể bổ sung `lastFetchedAt` hoặc `expiresAt`. Khi kiểm TTL, dùng thời gian nhất quán cho client cache, chú ý clock drift nếu so với server timestamps. TTL là cơ chế giảm stale lâu dài, **không tự biết** mutation vừa xảy ra. Ngay sau một edit/delete được xác nhận, phải invalidate chủ động dù TTL còn 10 phút.

### 13.5. Không biến mọi điều hướng thành hard reset

Đổi từ trang danh sách sang chi tiết **cùng user/tenant** không nhất thiết xóa cache entity. Ngược lại, logout/đổi tenant bắt buộc thay scope hoặc clear. Chọn reset theo **ranh giới dữ liệu và quyền**, không chỉ theo sự kiện “component đã destroy”.

## 14. Biến thể với NgRx SignalStore: invalidation vẫn cần identity

NgRx SignalStore dùng `withState`/`patchState`/`withMethods` và có thể dùng `rxMethod` để xử lý HTTP. Nó **không tự giải quyết consistency** chỉ vì các giá trị là Signals: nếu không kiểm context/request token, callback cũ vẫn có thể ghi đè state mới.

Biến thể dưới giữ một query active và hỗ trợ `activate`, `search`, `invalidate`. Đây là **phương án thay thế** NgRx global Store phần 6–12, không dùng đồng thời hai owner HTTP cho cùng một màn hình.

### 14.1. Local state và lifecycle

Tệp `local-course-cache.store.ts`:

```ts
import { DestroyRef, computed, inject } from '@angular/core';
import {
  patchState, signalStore, withComputed,
  withMethods, withState
} from '@ngrx/signals';
import { rxMethod } from '@ngrx/signals/rxjs-interop';
import { tapResponse } from '@ngrx/operators';
import { EMPTY, Subject, pipe, switchMap, takeUntil } from 'rxjs';
import type { Course } from './courses.model';
import type { CatalogContext } from './catalog-context';
import {
  contextKey, normalizeQuery, sameContext
} from './catalog-context';
import { CoursesApiService } from './courses-api.service';
import { isCourseList } from './courses-api.validation';

type LocalStatus = 'idle' | 'loading' | 'ready' | 'error';

interface LocalCacheState {
  readonly context: CatalogContext | null;
  readonly epoch: number;
  readonly query: string;
  readonly items: ReadonlyArray<Course>;
  readonly status: LocalStatus;
  readonly stale: boolean;
  readonly error: string | null;
}

const localInitial: LocalCacheState = {
  context: null,
  epoch: 0,
  query: '',
  items: [],
  status: 'idle',
  stale: false,
  error: null
};

export const LocalCourseCacheStore = signalStore(
  withState<LocalCacheState>(localInitial),

  withComputed(({ status, stale, items }) => ({
    isLoading: computed(() => status() === 'loading'),
    needsRevalidate: computed(() => stale()),
    visibleCount: computed(() => items().length)
  })),

  withMethods((store, api = inject(CoursesApiService)) => {
    const cancel$ = new Subject<void>();
    let generation = 0;

    inject(DestroyRef).onDestroy(() => {
      ++generation;
      cancel$.next();
      cancel$.complete();
    });

    return {
      activate(context: CatalogContext | null): void {
        if (sameContext(store.context(), context)) return;

        ++generation;
        cancel$.next();
        patchState(store, {
          context,
          epoch: store.epoch() + 1,
          query: '',
          items: [],
          status: 'idle',
          stale: false,
          error: null
        });
      },

      invalidate(): void {
        if (store.context() === null) return;

        ++generation;
        cancel$.next();
        patchState(store, {
          epoch: store.epoch() + 1,
          stale: true,
          status: 'idle',
          error: null
        });
      },

      search: rxMethod<string>(
        pipe(
          switchMap(raw => {
            const context = store.context();
            if (context === null) return EMPTY;

            const query = normalizeQuery(raw);
            const epoch = store.epoch();
            const mine = ++generation;
            const capturedContextKey = contextKey(context);

            patchState(store, {
              query,
              items: store.query() === query
                ? store.items()
                : [],
              status: 'loading',
              error: null
            });

            return api.list(context, query).pipe(
              takeUntil(cancel$),
              tapResponse({
                next: payload => {
                  const currentContext = store.context();
                  if (
                    mine !== generation ||
                    store.epoch() !== epoch ||
                    currentContext === null ||
                    contextKey(currentContext) !== capturedContextKey
                  ) return;

                  if (!isCourseList(payload)) {
                    patchState(store, {
                      status: 'error',
                      error: 'Dữ liệu API không hợp lệ.',
                      stale: true
                    });
                    return;
                  }

                  patchState(store, {
                    items: [...payload],
                    status: 'ready',
                    stale: false,
                    error: null
                  });
                },
                error: () => {
                  const currentContext = store.context();
                  if (
                    mine !== generation ||
                    store.epoch() !== epoch ||
                    currentContext === null ||
                    contextKey(currentContext) !== capturedContextKey
                  ) return;
                  patchState(store, {
                    status: 'error',
                    error: 'Không tải được danh sách.',
                    stale: true
                  });
                }
              })
            );
          })
        )
      )
    };
  })
);
```

Ở đây `rxMethod` được gắn lifecycle của Store; `DestroyRef` đồng thời dọn Subject và vô hiệu hóa generation. Phù hợp với:

```ts
@Component({
  selector: 'app-courses-feature',
  standalone: true,
  providers: [LocalCourseCacheStore],
  template: `
    @if (cache.needsRevalidate()) {
      <p>Cache cần kiểm tra lại.</p>
    }
    <button (click)="cache.search('angular')">Tải lại</button>
  `
})
export class CoursesFeatureComponent {
  readonly cache = inject(LocalCourseCacheStore);
}
```

Trong dự án thật, context phải được `activate` từ session owner đáng tin cậy trước khi search; code component trên chỉ minh họa **scope provider** và event handler, chưa có auth bridge. Store instance component-scoped sẽ bị destroy khi component rời vòng đời; root-scoped Store không tự clear chỉ vì người dùng đổi route.

### 14.2. Vì sao phải kiểm token trước `patchState`?

`switchMap` unsubscribe GET A khi search B đến. Nhưng các callback khác từ Promise không hỗ trợ abort hoặc event bên ngoài vẫn có thể đến muộn; `generation` và `epoch` là lớp bảo vệ trạng thái. Khi user/tenant thay, `activate()` tăng epoch và xóa items. HTTP A dù có callback muộn cũng không được commit vào context mới.

**Lưu ý khi triển khai:** nếu một mutation thành công trong cùng Store, handler mutation phải gọi `invalidate()` (hoặc thực hiện các bước tương đương), rồi chủ động revalidate theo policy. SignalStore không tự biết field Course thay đổi trên server.

### 14.3. Sự khác nhau giữa SignalStore và NgRx Store

| Khía cạnh | NgRx global Store mẫu | SignalStore biến thể |
| --- | --- | --- |
| Nguồn state | Reducer + actions | `withState` + `patchState` |
| Dữ liệu dẫn xuất | `createSelector` | `withComputed`/Angular `computed` |
| I/O | NgRx Effects | `rxMethod` trong `withMethods` |
| Consistency guard | Context + requestId + epoch ở reducer | Context + generation + epoch ở method |
| Scope | Root/feature providers | Component/root/feature injector |
| HTTP cancellation | `switchMap` + `takeUntil` | `switchMap` + `takeUntil` |
| Global action timeline | Có khi dùng global Store Devtools | Không tự có cho mỗi `patchState` |

Cả hai lựa chọn đều có thể đúng. Quan trọng là **một owner cho dữ liệu/HTTP**, hợp đồng invalidation và tests được thiết kế trước, không tạo hai Store writable rồi sync hai chiều bằng effects/subscriptions.

## 15. Các trường hợp đòi hỏi chiến lược bổ sung

### 15.1. Optimistic mutation và rollback

Nếu UI cập nhật Course **trước khi PATCH hoàn tất**, một GET cũ có thể trả vào giữa mutation. Với optimistic update, nên invalidate ngay khi mutation bắt đầu (hoặc giữ mutation version/token), chặn GET cũ ghi đè; sau success dùng Course canonical từ server; sau failure rollback **chỉ bản ghi/field thuộc operation đó**.

Ví dụ timeline:

```text
T0: C-101.favorite=false, C-202.favorite=false
T1: optimistic C-101.favorite=true  (op 10)
T2: optimistic C-202.favorite=true  (op 11)
T3: server xác nhận op 11
T4: server từ chối op 10

Kết quả đúng:
  C-101.favorite=false (rollback op 10)
  C-202.favorite=true  (giữ thành công op 11)
```

Rollback **toàn state snapshot** của T0 sẽ xóa mất thành công op 11. Cần registry theo ID:

```ts
interface PendingMutation {
  readonly operationId: number;
  readonly contextKey: string;
  readonly beforeFavorite: boolean;
  readonly baseRevision: number;
}

interface MutationRegistry {
  readonly pendingById:
    Readonly<Record<string, PendingMutation>>;
}

function canApplyMutationResult(
  pending: PendingMutation | undefined,
  operationId: number,
  contextKeyFromResponse: string
): boolean {
  return pending !== undefined &&
    pending.operationId === operationId &&
    pending.contextKey === contextKeyFromResponse;
}
```

Không cho operation A cũ rollback operation B mới trên cùng Course. Nếu server hỗ trợ conditional updates, gửi `If-Match`/ETag hoặc revision để xử lý conflict; một local operation token chỉ tránh race trên client, không ngăn lost update từ thiết bị khác.

### 15.2. Cache đã invalidate nhưng GET cũ chưa bị abort

Đánh dấu stale và tăng epoch là bảo đảm **không commit kết quả lỗi thời**. Nếu không dùng `takeUntil`/switchMap để unsubscribe, HTTP cũ vẫn có thể chạy và lãng phí network. Ngược lại, chỉ unsubscribe mà không guard state có thể bỏ sót action result được gửi từ nguồn khác.

Vì thế ưu tiên **cả hai** cho GET: hủy subscription để tiết kiệm công việc, guard reducer/SignalStore để bảo vệ tính nhất quán.

### 15.3. HTTP caching, `shareReplay` và invalidation không tự phát sinh

Một service có thể cache Observable:

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, defer, shareReplay } from 'rxjs';
import type { Course } from './courses.model';

@Injectable({ providedIn: 'root' })
export class SharedCoursesHttpCache {
  private readonly http = inject(HttpClient);
  private readonly cache =
    new Map<string, Observable<ReadonlyArray<Course>>>();

  get(key: string, url: string): Observable<ReadonlyArray<Course>> {
    let cached = this.cache.get(key);
    if (cached) return cached;

    cached = defer(() =>
      this.http.get<Course[]>(url)
    ).pipe(
      shareReplay({ bufferSize: 1, refCount: true })
    );
    this.cache.set(key, cached);
    return cached;
  }

  invalidate(key: string): void {
    this.cache.delete(key);
  }

  clear(): void {
    this.cache.clear();
  }
}
```

**Cạm bẫy quan trọng:** `cache.delete(key)` chỉ khiến **lần gọi `get(key)` sau** tạo Observable khác. Nó **không tự hủy mọi subscription đang giữ tham chiếu tới Observable cũ**, không tự thông báo component để subscribe lại, và không tự xóa cache ở service khác/CDN/browser. `shareReplay({bufferSize:1,refCount:true})` có thể vẫn giữ kết quả đã complete trong lifetime của Observable được cache; không được coi `refCount:true` là TTL/invalidation policy cho mọi trường hợp.

Muốn UI thay sang Observable mới sau invalidation, cần nguồn sự kiện:

```ts
import { Subject, startWith, switchMap } from 'rxjs';

const invalidate$ = new Subject<void>();
const results$ = invalidate$.pipe(
  startWith(void 0),
  switchMap(() => sharedCache.get(cacheKey, url))
);

function invalidateAndReload(): void {
  sharedCache.invalidate(cacheKey);
  invalidate$.next();
}
```

Đây là cấu trúc minh họa **trong một owner**: `sharedCache`, `cacheKey` và `url` là các biến của service/facade sở hữu cache; không copy snippet rời rạc vào component mà tạo thêm một HTTP owner khác. Khi context đổi, switchMap/view subscriber và registry phải được đặt lại/partition theo context. Nếu subscriber cũ vẫn giữ Observable của A, `cache.clear()` không bảo đảm tự động chặn render A — cần teardown và context guard ở biên UI/Store.

### 15.4. TTL không thay invalidation do mutation

Một cache có `expiresAt = now + 60_000` vẫn có thể sai **ngay giây đầu tiên** nếu server vừa xác nhận edit/delete. Cần invalidate khi có sự kiện biết chắc, và dùng TTL/visibility/reconnect để phát hiện thay đổi ở nơi client không nhận event.

Đối với dữ liệu nhạy cảm, **đổi context phải reset ngay**, không đợi TTL. Đối với dữ liệu công khai, stale-while-revalidate có thể cải thiện UX nếu chấp nhận tính nhất quán cuối cùng.

### 15.5. WebSocket, SSE và BroadcastChannel

Server có thể gửi event:

```ts
interface CourseChangedEvent {
  readonly contextKey: string;
  readonly courseId: string;
  readonly revision: number;
  readonly kind: 'updated' | 'deleted';
}
```

Khi nhận event **được xác thực và có phạm vi hợp lệ**:

- Nếu revision mới hơn entity đã cache, có thể invalidate detail/list liên quan rồi refetch.
- Nếu event kèm Course canonical đầy đủ và đúng quyền, có thể cập nhật entity trước, sau đó invalidate membership/aggregate.
- Nếu event chỉ nói “đã đổi”, đừng tự bịa title; đánh dấu stale.
- Nếu event từ context khác, không được áp vào Store hiện hành.

Đối với nhiều tab cùng origin, `BroadcastChannel` có thể phát tín hiệu “cache của tenant T1 đã stale” tới tab khác. Đây là **hint nội bộ**, không phải bằng chứng ủy quyền hoặc mutation đã commit. Không broadcast raw token/PII; server vẫn là nguồn có thẩm quyền.

### 15.6. SSR, hydration và context isolation

Angular SSR phục vụ nhiều người dùng trong các request khác nhau. Không giữ Course riêng của user trong một **module-global Map/Subject** dùng chung giữa các server requests. Server render phải có request-scoped auth/context và cache scope phù hợp. Nếu state được serialize để hydrate, chỉ đưa vào HTML dữ liệu được phép hiển thị cho đúng request; sau login/logout, reset/hydrate lại theo boundary.

Cache key đầy đủ chỉ là **một** lớp phòng vệ. Một bug ở SSR singleton, CDN cache header, Service Worker hoặc persisted local cache có thể làm rò dữ liệu dù NgRx Store trong browser đã reset. Cần kiểm các tầng cache có cùng chính sách context và `Cache-Control`/`Vary` theo hợp đồng server.

## 16. Unit test reducer: chặn response cũ và bảo vệ context

Các unit tests kiểm state transitions **không cần backend**, dùng đầu vào action và so sánh state output. Chúng kiểm bất biến reducer ngay cả khi mạng/Effect có hành vi không mong đợi.

### 16.1. Helper fixture

Tệp `courses-cache.reducer.spec.ts`:

```ts
import type { CatalogContext } from './catalog-context';
import { contextKey } from './catalog-context';
import type { Course } from './courses.model';
import { initialCoursesCacheState } from './courses-cache.state';
import { coursesCacheReducer } from './courses-cache.reducer';
import {
  contextSelected, contextCleared,
  listRequested, listLoaded, listFailed, listInvalidated,
  courseSaveRequested, courseSaved, courseSaveFailed,
  courseDeleted
} from './courses-cache.actions';

const contextA: CatalogContext = {
  tenantId: 'T-1',
  userId: 'U-1',
  permissionScope: 'courses:edit',
  locale: 'vi'
};

const contextB: CatalogContext = {
  tenantId: 'T-2',
  userId: 'U-2',
  permissionScope: 'courses:read',
  locale: 'vi'
};

const courseOld: Course = {
  id: 'C-101',
  title: 'Angular cơ bản',
  category: 'Angular',
  revision: 1
};

const courseNew: Course = {
  ...courseOld,
  title: 'Angular Signals',
  revision: 2
};

function forContext(context: CatalogContext = contextA) {
  return coursesCacheReducer(
    initialCoursesCacheState,
    contextSelected({ context })
  );
}

function beginList(
  state: ReturnType<typeof forContext>,
  requestId = 1,
  query = 'angular'
) {
  return coursesCacheReducer(
    state,
    listRequested({ requestId, query })
  );
}

function completeList(
  state: ReturnType<typeof forContext>,
  courses: ReadonlyArray<Course>
) {
  const pending = state.listPending;
  if (pending === null) throw new Error('No active request');
  return coursesCacheReducer(
    state,
    listLoaded({ ...pending, courses })
  );
}

describe('coursesCacheReducer consistency', () => {
  it('context A mới tạo cache rỗng và tăng epoch', () => {
    const state = forContext();
    expect(state.context).toEqual(contextA);
    expect(state.epoch).toBe(1);
    expect(state.ids).toEqual([]);
    expect(state.listIds).toEqual([]);
    expect(state.listStatus).toBe('idle');
    expect(state.listStale).toBeFalse();
  });

  it('context tương đương không reset lại cache', () => {
    const state = forContext();
    const duplicate = coursesCacheReducer(
      state,
      contextSelected({ context: { ...contextA } })
    );
    expect(duplicate).toBe(state);
  });

  it('GET thành công lưu listIds tách khỏi entity ids', () => {
    const first = completeList(beginList(forContext()), [
      courseOld,
      {
        id: 'C-202',
        title: 'RxJS',
        category: 'RxJS',
        revision: 1
      }
    ]);
    const second = completeList(
      beginList(first, 2, 'rxjs'),
      [{
        id: 'C-202',
        title: 'RxJS',
        category: 'RxJS',
        revision: 1
      }]
    );

    expect(second.listIds).toEqual(['C-202']);
    expect(second.ids.length).toBe(2);
    expect(second.entities['C-101']).toEqual(courseOld);
    expect(second.listStale).toBeFalse();
  });

  it('HTTP 200 [] là ready/empty, không phải chưa tải', () => {
    const state = completeList(beginList(forContext()), []);
    expect(state.listStatus).toBe('ready');
    expect(state.listIds).toEqual([]);
    expect(state.listStale).toBeFalse();
    expect(state.listError).toBeNull();
  });

  it('một query mới không nhận response của query cũ', () => {
    const requestA = beginList(forContext(), 11, 'angular');
    const stalePayload = {
      ...requestA.listPending!,
      courses: [courseOld]
    };

    const requestB = beginList(requestA, 12, 'rxjs');
    const afterOldResult = coursesCacheReducer(
      requestB,
      listLoaded(stalePayload)
    );

    expect(afterOldResult).toBe(requestB);
    expect(afterOldResult.activeQuery).toBe('rxjs');
    expect(afterOldResult.listStatus).toBe('loading');
    expect(afterOldResult.listIds).toEqual([]);
  });

  it('PATCH thành công invalidate list, GET cũ không ghi đè', () => {
    const pendingList = beginList(forContext(), 21);
    const oldGet = {
      ...pendingList.listPending!,
      courses: [courseOld]
    };

    const saving = coursesCacheReducer(
      pendingList,
      courseSaveRequested({
        operationId: 5,
        id: 'C-101',
        title: 'Angular Signals'
      })
    );
    const afterSave = coursesCacheReducer(
      saving,
      courseSaved({
        operationId: 5,
        contextKey: contextKey(contextA),
        course: courseNew
      })
    );

    expect(afterSave.entities['C-101']).toEqual(courseNew);
    expect(afterSave.listStale).toBeTrue();
    expect(afterSave.epoch).toBe(pendingList.epoch + 1);
    expect(afterSave.listPending).toBeNull();

    const afterLateGet = coursesCacheReducer(
      afterSave,
      listLoaded(oldGet)
    );

    expect(afterLateGet).toBe(afterSave);
    expect(afterLateGet.entities['C-101']?.title)
      .toBe('Angular Signals');
  });

  it('sau invalidation, GET mới làm list fresh lại', () => {
    const before = completeList(
      beginList(forContext()),
      [courseOld]
    );
    const stale = coursesCacheReducer(
      before,
      listInvalidated({
        contextKey: contextKey(contextA),
        reason: 'server-event'
      })
    );

    expect(stale.listStale).toBeTrue();
    expect(stale.listIds).toEqual(['C-101']);

    const refreshed = completeList(
      beginList(stale, 2),
      [courseNew]
    );
    expect(refreshed.listStale).toBeFalse();
    expect(refreshed.listStatus).toBe('ready');
    expect(refreshed.entities['C-101']).toEqual(courseNew);
  });

  it('đổi context xóa entity/list/pending và từ chối response A', () => {
    const withA = completeList(
      beginList(forContext(contextA)),
      [courseOld]
    );
    const pendingA = beginList(withA, 5);
    const oldPayload = {
      ...pendingA.listPending!,
      courses: [courseOld]
    };

    const switched = coursesCacheReducer(
      pendingA,
      contextSelected({ context: contextB })
    );

    expect(switched.context).toEqual(contextB);
    expect(switched.ids).toEqual([]);
    expect(switched.listIds).toEqual([]);
    expect(switched.listPending).toBeNull();
    expect(switched.epoch).toBe(pendingA.epoch + 1);

    const afterLateA = coursesCacheReducer(
      switched,
      listLoaded(oldPayload)
    );
    expect(afterLateA).toBe(switched);
    expect(afterLateA.entities['C-101']).toBeUndefined();
  });

  it('PATCH A trả muộn sau khi chuyển sang B không tạo entity B', () => {
    const savingA = coursesCacheReducer(
      forContext(contextA),
      courseSaveRequested({
        operationId: 3,
        id: 'C-101',
        title: 'Angular Signals'
      })
    );
    const b = coursesCacheReducer(
      savingA,
      contextSelected({ context: contextB })
    );

    const result = coursesCacheReducer(
      b,
      courseSaved({
        operationId: 3,
        contextKey: contextKey(contextA),
        course: courseNew
      })
    );

    expect(result).toBe(b);
    expect(result.entities['C-101']).toBeUndefined();
    expect(result.listStale).toBeFalse();
  });

  it('ngữ cảnh sai không được invalidate cache hiện hành', () => {
    const b = forContext(contextB);
    const result = coursesCacheReducer(
      b,
      listInvalidated({
        contextKey: contextKey(contextA),
        reason: 'server-event'
      })
    );
    expect(result).toBe(b);
    expect(result.epoch).toBe(b.epoch);
  });

  it('mutation lỗi không giả làm mutation thành công', () => {
    const saving = coursesCacheReducer(
      forContext(),
      courseSaveRequested({
        operationId: 7,
        id: 'C-101',
        title: 'New'
      })
    );
    const failed = coursesCacheReducer(
      saving,
      courseSaveFailed({
        operationId: 7,
        contextKey: contextKey(contextA),
        id: 'C-101',
        message: 'Server rejected update'
      })
    );

    expect(failed.pendingSave).toBeNull();
    expect(failed.saveError).toContain('rejected');
    expect(failed.epoch).toBe(saving.epoch);
    expect(failed.entities['C-101']).toBeUndefined();
  });

  it('xóa Course loại entity, ID và làm list stale', () => {
    const state = completeList(
      beginList(forContext()), [courseOld]
    );
    const deleted = coursesCacheReducer(
      state,
      courseDeleted({
        contextKey: contextKey(contextA),
        id: 'C-101'
      })
    );

    expect(deleted.entities['C-101']).toBeUndefined();
    expect(deleted.listIds).toEqual([]);
    expect(deleted.listStale).toBeTrue();
    expect(deleted.epoch).toBe(state.epoch + 1);
  });

  it('logout xóa cache ngay và tăng epoch', () => {
    const state = completeList(
      beginList(forContext()), [courseOld]
    );
    const cleared = coursesCacheReducer(
      state,
      contextCleared()
    );

    expect(cleared.context).toBeNull();
    expect(cleared.entities['C-101']).toBeUndefined();
    expect(cleared.ids).toEqual([]);
    expect(cleared.listStatus).toBe('idle');
    expect(cleared.epoch).toBe(state.epoch + 1);
  });
});
```

### 16.2. Unit tests chứng minh những gì?

Test reducer xác nhận **state không chấp nhận action lỗi thời** ngay cả khi ai đó tự dispatch `listLoaded`; điều này độc lập với khả năng hủy HTTP. Test không chứng minh `HttpClient` đã unsubscribe: cần integration tests mục 17.

Unit test `contextSelected(contextB)` chỉ cho thấy reducer làm rỗng state; nó **không xác nhận backend đã revoke quyền, dữ liệu được xóa khỏi localStorage/CDN hoặc browser tab khác**. Các tầng này cần kiểm riêng theo kiến trúc thực.

### 16.3. Test selector hiển thị stale thay vì ready

Tệp `courses-cache.selectors.spec.ts`:

```ts
import {
  selectCourseListVm, selectEntityCacheTotal
} from './courses-cache.selectors';
import { coursesCacheReducer } from './courses-cache.reducer';
import { initialCoursesCacheState } from './courses-cache.state';
import {
  contextSelected, listRequested,
  listLoaded, listInvalidated
} from './courses-cache.actions';
import { contextKey } from './catalog-context';

it('selector phân biệt chưa có context và empty thành công', () => {
  expect(selectCourseListVm({
    coursesCache: initialCoursesCacheState
  }).kind).toBe('context-required');

  const ctx = {
    tenantId: 'T-1',
    userId: 'U-1',
    permissionScope: 'courses:read',
    locale: 'vi'
  };
  const active = coursesCacheReducer(
    initialCoursesCacheState,
    contextSelected({ context: ctx })
  );
  const loading = coursesCacheReducer(
    active, listRequested({ requestId: 1, query: '' })
  );
  const p = loading.listPending!;
  const loaded = coursesCacheReducer(
    loading, listLoaded({ ...p, courses: [] })
  );
  expect(selectCourseListVm({ coursesCache: loaded }).kind)
    .toBe('empty');
  expect(selectEntityCacheTotal({ coursesCache: loaded }))
    .toBe(0);
});

it('selector trả stale sau invalidation, không gọi là ready', () => {
  const ctx = {
    tenantId: 'T-1',
    userId: 'U-1',
    permissionScope: 'courses:read',
    locale: 'vi'
  };
  const active = coursesCacheReducer(
    initialCoursesCacheState,
    contextSelected({ context: ctx })
  );
  const loading = coursesCacheReducer(
    active,
    listRequested({ requestId: 1, query: 'angular' })
  );
  const loaded = coursesCacheReducer(
    loading,
    listLoaded({
      ...loading.listPending!,
      courses: [{
        id: 'C-101',
        title: 'Angular',
        category: 'Angular',
        revision: 1
      }]
    })
  );
  const invalidated = coursesCacheReducer(
    loaded,
    listInvalidated({
      contextKey: contextKey(ctx),
      reason: 'query-dependency'
    })
  );

  const vm = selectCourseListVm({
    coursesCache: invalidated
  });

  expect(vm.kind).toBe('stale');
  if (vm.kind === 'stale') {
    expect(vm.previous.map(c => c.id)).toEqual(['C-101']);
  }
});
```

Các test này chạy selector thật với root object đúng feature key. Chúng **không tạo HTTP hay Router**; giúp kiểm state nghĩa vụ của view model trước khi tích hợp giao diện.

## 17. HTTP integration tests: race giữa GET, PATCH và context change

`HttpTestingController` giữ một HTTP request pending, giúp mô phỏng response theo thứ tự tùy ý. Cần kiểm cả **network teardown** và **state transition**. Test dưới đây không yêu cầu backend thật hay browser extension.

Tệp `courses-cache.effects.spec.ts`:

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideEffects } from '@ngrx/effects';
import { Store, provideStore } from '@ngrx/store';

import type { CatalogContext } from './catalog-context';
import { contextKey } from './catalog-context';
import type { Course } from './courses.model';
import type { CoursesCacheState } from './courses-cache.state';
import { coursesCacheReducer } from './courses-cache.reducer';
import { CoursesCacheEffects } from './courses-cache.effects';
import {
  selectCoursesCacheState,
  selectCourseListVm
} from './courses-cache.selectors';
import {
  contextSelected, contextCleared, listRequested,
  listInvalidated, courseSaveRequested
} from './courses-cache.actions';

const A: CatalogContext = {
  tenantId: 'T-1',
  userId: 'U-1',
  permissionScope: 'courses:edit',
  locale: 'vi'
};

const B: CatalogContext = {
  tenantId: 'T-2',
  userId: 'U-2',
  permissionScope: 'courses:read',
  locale: 'vi'
};

const oldCourse: Course = {
  id: 'C-101',
  title: 'Angular cơ bản',
  category: 'Angular',
  revision: 1
};

const newCourse: Course = {
  ...oldCourse,
  title: 'Angular Signals',
  revision: 2
};

describe('CoursesCache Effects consistency', () => {
  let store: Store<{ coursesCache: CoursesCacheState }>;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore({ coursesCache: coursesCacheReducer }),
        provideEffects(CoursesCacheEffects),
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    store = TestBed.inject(Store) as
      Store<{ coursesCache: CoursesCacheState }>;
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  function context(context: CatalogContext): void {
    store.dispatch(contextSelected({ context }));
  }

  function expectList(tenantId: string, query: string) {
    return http.expectOne(req =>
      req.method === 'GET' &&
      req.url === '/api/tenants/' + tenantId + '/courses' &&
      req.params.get('q') === query &&
      req.params.get('locale') === 'vi'
    );
  }

  function expectPatch(tenantId: string, id: string) {
    return http.expectOne(req =>
      req.method === 'PATCH' &&
      req.url ===
        '/api/tenants/' + tenantId + '/courses/' + id
    );
  }

  it('không có context thì không gửi GET', () => {
    store.dispatch(listRequested({
      requestId: 1,
      query: 'angular'
    }));

    const state = store.selectSignal(selectCoursesCacheState);
    expect(state().context).toBeNull();
    expect(state().listStatus).toBe('idle');
    http.expectNone(req => req.url.includes('/courses'));
  });

  it('GET thành công với [] là empty/fresh', () => {
    context(A);
    const state = store.selectSignal(selectCoursesCacheState);
    const vm = store.selectSignal(selectCourseListVm);

    store.dispatch(listRequested({
      requestId: 1,
      query: 'angular'
    }));
    expect(state().listStatus).toBe('loading');
    expect(vm().kind).toBe('loading');

    expectList('T-1', 'angular').flush([]);

    expect(state().listStatus).toBe('ready');
    expect(state().listIds).toEqual([]);
    expect(state().listStale).toBeFalse();
    expect(vm().kind).toBe('empty');
  });

  it('GET query mới hủy GET query cũ', () => {
    context(A);
    const state = store.selectSignal(selectCoursesCacheState);

    store.dispatch(listRequested({
      requestId: 11, query: 'angular'
    }));
    const requestA = expectList('T-1', 'angular');
    expect(requestA.cancelled).toBeFalse();

    store.dispatch(listRequested({
      requestId: 12, query: 'rxjs'
    }));
    expect(requestA.cancelled).toBeTrue();
    expect(state().activeQuery).toBe('rxjs');
    expect(state().listIds).toEqual([]);

    expectList('T-1', 'rxjs').flush([{
      id: 'C-202',
      title: 'RxJS',
      category: 'RxJS',
      revision: 1
    }]);

    expect(state().listStatus).toBe('ready');
    expect(state().listIds).toEqual(['C-202']);
    expect(state().entities['C-101']).toBeUndefined();
  });

  it('PATCH thành công cập nhật canonical, invalidate và hủy GET cũ', () => {
    context(A);
    const state = store.selectSignal(selectCoursesCacheState);
    const vm = store.selectSignal(selectCourseListVm);

    store.dispatch(listRequested({
      requestId: 31, query: 'angular'
    }));
    const oldGet = expectList('T-1', 'angular');
    const epochBefore = state().epoch;

    store.dispatch(courseSaveRequested({
      operationId: 50,
      id: 'C-101',
      title: 'Angular Signals'
    }));
    const patch = expectPatch('T-1', 'C-101');
    expect(patch.request.body).toEqual({
      title: 'Angular Signals'
    });

    // Server xác nhận mutation, trong khi GET cũ vẫn pending.
    patch.flush(newCourse);

    expect(oldGet.cancelled).toBeTrue();
    expect(state().entities['C-101']).toEqual(newCourse);
    expect(state().epoch).toBe(epochBefore + 1);
    expect(state().listPending).toBeNull();
    expect(state().listStale).toBeTrue();
    expect(vm().kind).toBe('stale');

    // Invalidation không tự GET thêm khi policy là manual.
    http.expectNone(req =>
      req.method === 'GET' &&
      req.url === '/api/tenants/T-1/courses'
    );

    store.dispatch(listRequested({
      requestId: 32, query: 'angular'
    }));
    expectList('T-1', 'angular').flush([newCourse]);

    expect(state().listStale).toBeFalse();
    expect(state().listStatus).toBe('ready');
    expect(state().entities['C-101']).toEqual(newCourse);
    expect(vm().kind).toBe('ready');
  });

  it('context B hủy GET A và làm trống cache A trước khi GET B', () => {
    context(A);
    const state = store.selectSignal(selectCoursesCacheState);

    store.dispatch(listRequested({
      requestId: 1,
      query: 'angular'
    }));
    const pendingA = expectList('T-1', 'angular');

    context(B);

    expect(pendingA.cancelled).toBeTrue();
    expect(state().context).toEqual(B);
    expect(state().ids).toEqual([]);
    expect(state().listIds).toEqual([]);
    expect(state().listPending).toBeNull();

    store.dispatch(listRequested({
      requestId: 2,
      query: 'rxjs'
    }));
    expectList('T-2', 'rxjs').flush([{
      id: 'B-1',
      title: 'Khóa học của B',
      category: 'RxJS',
      revision: 1
    }]);

    expect(state().listIds).toEqual(['B-1']);
    expect(state().entities['C-101']).toBeUndefined();
    expect(state().entities['B-1']?.title)
      .toBe('Khóa học của B');
  });

  it('PATCH A về muộn không ghi cache B, không hủy GET B', () => {
    context(A);
    const state = store.selectSignal(selectCoursesCacheState);

    store.dispatch(courseSaveRequested({
      operationId: 100,
      id: 'C-101',
      title: 'Angular Signals'
    }));
    const saveA = expectPatch('T-1', 'C-101');

    context(B);
    store.dispatch(listRequested({
      requestId: 200,
      query: 'rxjs'
    }));
    const getB = expectList('T-2', 'rxjs');
    expect(getB.cancelled).toBeFalse();

    // PATCH A có thể vẫn hoàn tất trên server dù đã đổi phiên.
    saveA.flush(newCourse);

    expect(state().context).toEqual(B);
    expect(state().entities['C-101']).toBeUndefined();
    expect(getB.cancelled).toBeFalse();
    expect(state().listStatus).toBe('loading');

    getB.flush([{
      id: 'B-1',
      title: 'RxJS của B',
      category: 'RxJS',
      revision: 1
    }]);

    expect(state().listStatus).toBe('ready');
    expect(state().listIds).toEqual(['B-1']);
    expect(state().entities['C-101']).toBeUndefined();
  });

  it('invalidation từ server event hủy GET cùng context', () => {
    context(A);
    const state = store.selectSignal(selectCoursesCacheState);
    store.dispatch(listRequested({
      requestId: 1,
      query: 'angular'
    }));
    const pending = expectList('T-1', 'angular');
    const before = state().epoch;

    store.dispatch(listInvalidated({
      contextKey: contextKey(A),
      reason: 'server-event'
    }));

    expect(pending.cancelled).toBeTrue();
    expect(state().listStale).toBeTrue();
    expect(state().epoch).toBe(before + 1);
    expect(state().listPending).toBeNull();
  });

  it('event context A không hủy GET của context B', () => {
    context(B);
    const state = store.selectSignal(selectCoursesCacheState);
    store.dispatch(listRequested({
      requestId: 1,
      query: 'angular'
    }));
    const pendingB = expectList('T-2', 'angular');

    store.dispatch(listInvalidated({
      contextKey: contextKey(A),
      reason: 'server-event'
    }));

    expect(pendingB.cancelled).toBeFalse();
    expect(state().listStale).toBeFalse();

    pendingB.flush([{
      id: 'B-1',
      title: 'Angular B',
      category: 'Angular',
      revision: 1
    }]);
    expect(state().listStatus).toBe('ready');
  });

  it('GET 503 thành error, request sau vẫn có thể thành công', () => {
    context(A);
    const state = store.selectSignal(selectCoursesCacheState);
    store.dispatch(listRequested({
      requestId: 1, query: 'angular'
    }));
    expectList('T-1', 'angular').flush(
      { message: 'Unavailable' },
      { status: 503, statusText: 'Service Unavailable' }
    );

    expect(state().listStatus).toBe('error');
    expect(state().listError).toContain('Không tải');

    store.dispatch(listRequested({
      requestId: 2, query: 'angular'
    }));
    expectList('T-1', 'angular').flush([oldCourse]);
    expect(state().listStatus).toBe('ready');
    expect(state().listError).toBeNull();
  });

  it('response danh sách trùng ID không được commit', () => {
    context(A);
    const state = store.selectSignal(selectCoursesCacheState);

    store.dispatch(listRequested({
      requestId: 1, query: 'angular'
    }));
    expectList('T-1', 'angular').flush([
      oldCourse,
      { ...oldCourse, title: 'Bản trùng' }
    ]);

    expect(state().listStatus).toBe('error');
    expect(state().ids).toEqual([]);
    expect(state().listIds).toEqual([]);
  });

  it('logout hủy GET và reset context/metadata', () => {
    context(A);
    const state = store.selectSignal(selectCoursesCacheState);
    store.dispatch(listRequested({
      requestId: 1,
      query: 'private'
    }));
    const pending = expectList('T-1', 'private');

    store.dispatch(contextCleared());

    expect(pending.cancelled).toBeTrue();
    expect(state().context).toBeNull();
    expect(state().ids).toEqual([]);
    expect(state().listStatus).toBe('idle');
    expect(state().listStale).toBeFalse();
  });
});
```

### 17.1. Test nào chứng minh điều gì?

**GET/PATCH race:** `oldGet.cancelled===true` chứng minh Effect đã unsubscribe GET trước khi PATCH canonical được commit. `state().entities['C-101']===newCourse` chứng minh reducer cập nhật chính xác; unit test `listLoaded(oldEpoch)` ở mục 16 chứng minh reducer chống stale action **ngay cả khi cancellation không hoạt động**.

**Đổi user/tenant:** sau `contextSelected(B)`, cache A bị reset và request A bị canceled. Test PATCH A trả muộn chứng minh reducer bỏ response A, đồng thời GET B không bị hủy nhầm bởi event của A.

**Không chứng minh:** client cancel không có nghĩa server chưa nhận GET/PATCH; test không xác thực backend authorization; HTTP testing không chứng minh CDN/storage/browser tab khác đã clear. Cần bổ sung API/E2E/security tests theo hệ thống.

### 17.2. Vì sao `http.expectNone` cần kiểm URL đúng?

HTTP GET trong ví dụ có query params `q` và `locale`. `HttpTestingController.expectNone('/api/tenants/T-1/courses')` theo URL đầy đủ có thể bỏ sót GET với query string nếu so chuỗi quá hẹp. Test trên dùng **predicate theo `req.url` và `req.method`** để kiểm chính xác endpoint bất kể query params, rồi dùng `req.params.get('q')` ở `expectList` để kiểm request mong muốn.

Đây là một test quan trọng: nếu người học chỉ thấy không có URL trần `/api/.../courses` mà vẫn có GET `?q=angular`, họ có thể **kết luận sai** rằng invalidation không tự refetch.

### 17.3. Provider thứ tự và cleanup

Trong TestBed, `provideHttpClient()` đứng **trước** `provideHttpClientTesting()` để test backend được thay thế đúng. `http.verify({ignoreCancelled:true})` không bắt các request đã canceled; riêng mỗi test phải assert `cancelled===true` nơi cancellation là yêu cầu, tránh dùng `ignoreCancelled` để vô tình che missing teardown.

## 18. Quyết định phạm vi invalidation theo từng sự kiện

### 18.1. Ma trận hành động

| Sự kiện | Entity cache | Query/list cache | HTTP pending | Context |
| --- | --- | --- | --- | --- |
| Đổi query cùng user/tenant | Giữ | Chuyển active key; có thể giữ entry cũ | Hủy GET cũ nếu latest-wins | Giữ |
| GET thành công cho query hiện hành | Upsert entities có trong response | Ghi list IDs/order, đánh dấu fresh | GET hoàn tất | Giữ |
| POST tạo Course thành công | Upsert Course canonical | Invalidate những list/search/count có thể thay đổi | Hủy GET snapshot cũ; revalidate theo policy | Giữ |
| PATCH đổi title thành công | Set/update Course canonical | Invalidate filter/sort membership liên quan | Hủy GET trước mutation thành công | Giữ |
| DELETE thành công | Remove entity | Xóa ID đã biết và invalidate query/count/cursor | Hủy GET cũ | Giữ |
| Save thất bại (không optimistic) | Giữ entity cũ | Không tự coi server đã đổi; báo lỗi | Không nhất thiết hủy GET | Giữ |
| Optimistic save bắt đầu | Patch tạm với operation token | Invalidate sớm nếu cần chống GET overwrite | Hủy/guard GET tiền mutation | Giữ |
| Optimistic save bị từ chối | Rollback theo ID/token, không cả snapshot | Revalidate khi tính nhất quán không chắc | Hủy/guard response stale | Giữ |
| WebSocket báo entity đổi | Validate source/revision; update hoặc invalidate | Invalidate dependency liên quan | Hủy GET snapshot lỗi thời | Giữ nếu đúng context |
| Chuyển role/phạm vi quyền | Xóa/cách ly dữ liệu bị ảnh hưởng | Reset query registry liên quan | Hủy GET cũ; mutation theo policy | Context mới |
| Logout hoặc user/tenant switch | **Hard clear/partition** | **Hard clear/partition** | Hủy GET, guard mutation cũ | Thay/clear |
| Token refresh không đổi quyền/context | Có thể giữ | Có thể giữ | Không tự hủy mọi GET | Giữ |
| Component unmount nhưng Store root còn sống | Giữ hoặc evict theo policy | Có thể giữ cho route sau | Dừng subscription do component sở hữu | Không mặc định đổi |
| App quay lại foreground/online | Giữ dữ liệu hợp lệ cho context | Revalidate nếu TTL/visibility policy yêu cầu | Dedupe GET, tránh request storm | Giữ |

**Nguyên tắc:** khi thay đổi **thứ tự hay membership** của danh sách, cập nhật một Course không đủ chứng minh query list đã fresh. Khi thay đổi **quyền**, việc đánh dấu stale và hiển thị “dữ liệu cũ” có thể không chấp nhận được — cần hard reset/cách ly.

### 18.2. Lựa chọn soft invalidate hay hard clear

**Soft invalidation:** cache còn Course và list IDs, nhưng metadata `stale=true`; màn hình có thể hiển thị giá trị cũ với nhãn nếu **cùng context được phép**, rồi refetch. Ưu điểm: UX ít nhấp nháy, có khả năng offline. Nhược điểm: UI phải diễn đạt freshness rõ và tránh dùng dữ liệu stale cho quyết định quan trọng.

**Hard clear:** entities, list IDs, pending operations và metadata riêng đều bị reset/cách ly. Ưu điểm: không để dữ liệu phiên cũ hiển thị nhầm. Nhược điểm: tốn refetch và có thể mất dữ liệu offline nếu không phân vùng persist đúng.

Trong ví dụ reducer, `contextSelected` khác context gọi `emptyCoursesCache`, còn `courseSaved` gọi `invalidateActiveList` và `setOne`. Đây là hai semantics khác nhau **có chủ ý**.

### 18.3. Mutation thành công không có nghĩa mọi cache đều đã fresh

Server trả Course canonical cho C-101 giúp client biết **entity C-101** đã được ghi ở một revision cụ thể. Nó không tự nói:

- C-101 vẫn thuộc kết quả tìm kiếm `angular` sau đổi tên?
- C-101 có chuyển sang trang 2 sau sort theo title?
- `serverTotal` của một query khác đã đổi?
- Một thống kê/course-count trong dashboard đã được cập nhật đồng bộ?
- Dữ liệu của Instructor/Tag liên quan có thay đổi kèm mutation không?

Vì vậy phải định nghĩa **dependency graph** hoặc chính sách invalidation rộng đủ an toàn. Nếu API cung cấp event/response kèm danh sách dependency tags đã thay đổi, có thể dùng để refine policy, nhưng client không được tự cho rằng tags luôn đầy đủ nếu backend không cam kết.

### 18.4. Refetch có thể trả dữ liệu “cũ” vì consistency của server

Ngay sau PATCH success, một GET tới read replica/CDN có thể vẫn trả revision cũ trong một thời gian ngắn. Nếu client lập tức upsert GET đó, dù GET **được gửi sau mutation**, dữ liệu canonical vừa nhận có thể bị ghi đè.

Ví dụ:

```text
T0: PATCH C-101 -> server primary revision=12
T1: Client cập nhật C-101 revision=12 và invalidate list
T2: GET list từ read replica (chưa đồng bộ) trả C-101 revision=11
T3: Client nếu upsert mù quáng sẽ quay lại revision=11
```

**Epoch không giải quyết được sự cố này**, vì GET ở T2 bắt đầu **sau** invalidation, mang epoch hiện hành. Nếu backend bảo đảm revision tăng đơn điệu cho cùng entity trong một context, có thể áp quy tắc nhận dữ liệu theo revision:

```ts
import type { Course } from './courses.model';

export function chooseCanonicalCourse(
  current: Course | undefined,
  incoming: Course
): Course {
  if (current === undefined) return incoming;
  return incoming.revision >= current.revision
    ? incoming
    : current;
}
```

Đây là **quy tắc dành cho backend có revision monotonic đáng tin cậy**. Không áp tùy tiện khi revision reset theo tenant, dữ liệu chuyển ownership, projection từ các service khác có version không so sánh được, hoặc khi server cho phép xóa rồi tái sử dụng ID. Nếu API có ETag/conditional requests hoặc session consistency guarantee, ưu tiên cơ chế đó.

**Quan trọng với entity + list:** giữ Course revision mới bằng `chooseCanonicalCourse` không nhất thiết khiến **membership của list GET từ replica cũ** trở nên đúng. Vẫn cần revalidate danh sách từ nguồn có consistency phù hợp, hoặc giữ trạng thái stale và thông báo giới hạn. Có thể dùng read-your-writes policy, sticky routing hoặc chờ version watermark từ backend nếu sản phẩm yêu cầu.

### 18.5. Conditional HTTP requests và HTTP status 304

Khi backend hỗ trợ ETag:

```text
GET /courses            -> 200 + ETag: "list-v10"
GET /courses
  If-None-Match: "list-v10" -> 304 Not Modified (nếu vẫn hợp lệ)
```

HTTP 304 không mang full body Course[]. Client phải giữ bản cache tương ứng với ETag và chỉ đánh dấu fresh nếu **cùng cache key/context** và validator vẫn hợp lệ. Nếu cache entry đã bị evict khi user switch, **không thể** dùng 304 không có body để dựng lại dữ liệu cũ từ user trước.

Trong Angular `HttpClient`, cần xử lý `HttpResponse`/headers/status và điều kiện 304 theo cách backend/browser/interceptor thực tế phản hồi, không đơn giản giả định `http.get<Course[]>()` luôn emit Course[] cho mọi status. Các test giả định ở phần chính chỉ xử lý response 200 có JSON; muốn dùng 304 phải xây adapter/contract khác và test riêng.

## 19. Bảng lỗi thường gặp và quy trình chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm hoặc sửa |
| --- | --- | --- |
| Lưu title thành công nhưng danh sách hiện tên cũ | GET trước PATCH trả muộn, upsert ghi đè | `epoch` guard, `takeUntil`, assert GET canceled |
| Không thấy HTTP GET cũ bị canceled nhưng state đúng | Reducer guard có tác dụng; network chưa teardown | Kiểm `switchMap`/`takeUntil` và HTTP testing |
| GET canceled nhưng state vẫn bị ghi đè | Nguồn khác dispatch result, không guard reducer | Context+requestId+epoch trong reducer |
| User B thấy Course của A sau login | Store/persisted cache không clear theo phiên | Reset entity/list; test context switch |
| GET A về sau B và B mất dữ liệu | Callback gắn context **mới** lên response cũ | Capture context lúc request bắt đầu |
| PATCH A về muộn làm hủy GET B | Invalidation notifier không lọc context | Chỉ hủy GET của context phù hợp |
| Đổi tenant mà list vẫn “ready” | Chỉ đổi header/route, không reset store | Context action, hard reset và epoch |
| Đổi query không đổi cache nhưng UI trộn kết quả | List IDs cũ được dùng dưới query mới | Query identity, reset listIds hoặc gắn nhãn stale |
| Course không còn khớp filter nhưng vẫn hiển thị | Chỉ update entity, không invalidate membership | Invalidate query/search dependencies |
| Delete xong vẫn có ID treo trong page cache | Xóa entities nhưng không xóa page references | Remove known refs và invalidate pages |
| `setAll` trang 2 xóa dữ liệu trang 1 | Coi một page là toàn entity cache | `upsertMany` + page IDs riêng |
| `upsertMany` giữ entity đã xóa | Không evict hoặc nhận toàn snapshot nhưng merge | Tách authoritative replace và incremental updates |
| Query cache có key `'angular'` của nhiều users | Thiếu context/tenant/permission trong key | Key có scope hoặc cache phân vùng |
| Sort đổi mà vẫn hiện thứ tự cũ | Sort không có trong query key | Bao gồm sort/page/cursor trong cache key |
| User A đổi quyền nhưng cache vẫn giữ dữ liệu riêng | `permissionScope` không đổi và không có reset event | Auth coordinator invalidate khi scope đổi |
| Token refresh làm mất toàn cache không cần thiết | Nhầm token refresh với context change | So sánh scope thực, không key bằng token |
| TTL còn hạn dù data đã thay | Chỉ phụ thuộc expiresAt | Invalidate ngay ở mutation event |
| `shareReplay` vẫn trả response cũ | Observable reference vẫn được cache | Xóa entry, phát invalidation event, switch nguồn |
| Xóa Map không làm UI cập nhật | Subscriber đang giữ Observable cũ | Refetch/re-subscribe theo signal/subject |
| Refetch sau PATCH lại ra revision cũ | Read replica/CDN eventual consistency | Version/ETag/reconciliation; giữ stale |
| Sau refetch vẫn sai query result count | Invalidate entity nhưng không invalidate aggregate | Revalidate serverTotal/count/cursor |
| Error GET bị hiển thị “empty” | Catch error trả `[]` rồi coi success | Status `error` riêng với empty success |
| Invalidated rồi nhưng spinner chạy mãi | Pending request đã bị hủy, status vẫn loading | Reducer clear pending + chuyển trạng thái |
| GET tự refetch vô hạn sau mỗi render | Dispatch trong selector/computed/template | Một owner side effect; trigger có điều kiện |
| Hai tab không đồng bộ | Không có visibility/TTL/broadcast/server event | Invalidation hints + refetch |
| SSR lộ dữ liệu của request trước | Module-global/root singleton cache vượt request scope | Server request-scoped context/cache |
| Unit test pass nhưng HTTP không hủy | Chỉ test reducer, chưa test Effect | `HttpTestingController.cancelled` |
| NgRx Devtools thấy action nhưng không biết server commit | Devtools là state timeline, không phải audit backend | Backend/API/transaction tests và logs |

### 19.1. Quy trình điều tra một màn hình sai dữ liệu

1. **Xác nhận context:** app đang ở user/tenant/permission scope nào? Có vừa logout/chuyển vai trò không?
2. **Xác nhận cache key:** query, sort, page, locale có được phân biệt không?
3. **Xác nhận freshness:** bản ghi có stale flag, revision, ETag, lastFetchedAt hay invalidation event nào?
4. **Xác nhận request identity:** GET nào được gửi trước/sau mutation, có requestId/epoch nào?
5. **Xem HTTP:** GET cũ bị cancelled chưa? PATCH có 2xx? Có read replica/CDN trả revision cũ?
6. **Xem reducer/SignalStore:** action result có bị guard từ chối nếu context/token/epoch cũ?
7. **Xem selectors:** UI có dùng `listIds` theo query hay vô tình render `selectAll` của toàn cache?
8. **Viết regression test:** mô phỏng chính xác thứ tự sự kiện làm lỗi, không chỉ sửa UI bằng một `setTimeout`.

### 19.2. Cần theo dõi metric nào?

Một hệ thống lớn có thể đo `cacheHitRate`, số invalidate, số refetch, tỷ lệ aborted GET, latency từ invalidate tới dữ liệu fresh, số request duplicate và số lần nhận payload revision cũ. Chỉ log **metadata đã sanitize** như loại sự kiện và ID tương quan không nhạy cảm; không ghi access token, nội dung khóa học riêng hoặc toàn bộ Store state vào telemetry.

**Không chỉ tối ưu hit rate:** một cache hit có dữ liệu sai quyền hoặc stale nguy hiểm hơn việc phải gửi một GET mới. Chất lượng của policy phải đo cả **correctness** và chi phí.

## 20. Bài tập thực hành

### Bài 1 — Chọn invalidation hay reset

Một ứng dụng cache Course theo tenant. Chọn một trong các hành động **giữ fresh**, **soft invalidate + revalidate**, **hard reset/partition** cho từng sự kiện:

1. Cùng user đổi query từ `angular` sang `rxjs`.
2. Server xác nhận PATCH đổi `title` của C-101.
3. User A logout, user B đăng nhập cùng browser tab.
4. Token access được refresh nhưng user/tenant/quyền không đổi.
5. Admin thu hồi quyền đọc Course riêng của user hiện tại.
6. Course công khai có TTL 60 giây; vừa nhận WebSocket event báo Course đổi.

Nêu lý do vì sao TTL không giải quyết hoàn toàn các trường hợp (2), (3) và (5).

### Bài 2 — Timeline GET cũ sau mutation

Cho:

```text
Epoch ban đầu = 7
T0: GET?q=angular bắt đầu, requestId=11, epoch=7
T1: PATCH C-101 thành công, server trả revision=2
T2: Reducer nhận courseSaved, epoch tăng lên 8
T3: GET cũ trả C-101 revision=1
```

Ở T3, state có được nhận `listLoaded(requestId=11,epoch=7)` không? Nếu chỉ kiểm requestId và request này chưa bị thay bằng GET khác, chuyện gì xảy ra? Viết một assertion kiểm epoch và state revision sau result cũ.

### Bài 3 — Query đổi nhưng context giữ nguyên

User U-1 ở tenant T-1 đang tải `q='angular'`; ngay sau đó họ chọn `q='rxjs'`. Hãy xác định:

- Có cần xóa toàn entity cache không?
- GET A có bị hủy theo policy latest-wins không?
- `listIds` của UI có thể giữ IDs của query A dưới nhãn B không?
- Nếu cần cache đồng thời hai query, nên thay `listPending`/`listIds` một lần bằng cấu trúc gì?

### Bài 4 — Context key không đầy đủ

Một nhóm dùng `cacheKey = 'courses:' + query` cho cả U-1/T-1 và U-2/T-2. Hai user cùng tìm `angular` nhưng kết quả riêng khác nhau. Hãy chỉ ra hậu quả. Viết cache key an toàn hơn, bao gồm những chiều cần thiết mà **không** ghi access token trong key. Vì sao key đó vẫn không phải cơ chế phân quyền?

### Bài 5 — Trùng ID giữa tenants

Tenant T-1 và T-2 đều có Course `C-101` nhưng nội dung khác nhau. Client giữ một `entities['C-101']` global xuyên tenant và chỉ đổi `activeTenantId`. Điều gì sai? Đề xuất hai cách: (a) hard clear khi tenant đổi; (b) partition entity cache hoặc dùng composite identity. Nêu ưu/nhược của mỗi cách.

### Bài 6 — Title đổi làm membership thay đổi

Một Course ban đầu có `title='RxJS nâng cao'`, không nằm trong kết quả tìm `angular`. Admin đổi title thành `'Angular Signals'`. Nếu chỉ invalidate các query hiện chứa ID C-101, cache `q=angular` có được cập nhật không? Đề xuất policy ban đầu an toàn và cách tối ưu khi có dependency tracking.

### Bài 7 — Delete và pagination metadata

Server có `serverTotal=450` cho filter “khóa học đang mở”. Client cache 20 Course của trang 1 và 20 của trang 2 (có 2 ID overlap, nên entity cache có 38 ID). Backend xác nhận xóa C-101. Trả lời:

1. `selectEntityCacheTotal` trước delete là bao nhiêu?
2. Sau `removeOne(C-101)`, có thể tự tuyên bố `serverTotal=449` cho mọi filter không?
3. Cần xử lý `pageIds`, `nextCursor` và `serverTotal` thế nào?
4. Tại sao không dùng `setAll(page2)` để “làm mới toàn cache”?

### Bài 8 — PATCH cũ từ A về khi B đang tải

Timeline:

```text
T0: context A = (U-1,T-1), PATCH C-101 bắt đầu
T1: contextSelected(B = U-2,T-2), cache A bị reset
T2: GET B bắt đầu, vẫn đang pending
T3: PATCH A trả canonical Course của A
T4: GET B trả dữ liệu của B
```

Reducer phải kiểm những trường nào trước khi xử lý `courseSaved(A)`? Vì sao `courseSaved(A)` **không được hủy GET B**? Cách kiểm bằng `HttpTestingController`?

### Bài 9 — `shareReplay` không tự invalidation

Service cache `Observable<Course[]>` trong `Map<string,Observable<...>>` và áp `shareReplay({bufferSize:1,refCount:true})`. Sau PATCH, developer gọi `cache.delete(key)` rồi kết luận **mọi component đã thấy dữ liệu mới**. Kết luận này đúng không? Giải thích khác biệt giữa **xóa registry entry**, **subscriber đã giữ Observable**, **hủy request cũ** và **trigger refetch**.

### Bài 10 — Optimistic rollback theo ID

C-101.favorite=false và C-202.favorite=false. UI optimistic đổi cả hai thành true; PATCH C-202 thành công, PATCH C-101 thất bại. Kết quả đúng là gì? Vì sao rollback cả `CoursesCacheState` về snapshot ban đầu là sai? Dùng cấu trúc `pendingById`/`operationId` như thế nào để tránh callback cũ rollback mutation mới hơn của cùng ID?

### Bài 11 — Epoch không biết read replica cũ

`epoch` được tăng khi PATCH thành công ở revision 12. GET mới bắt đầu tại epoch hiện tại nhưng read replica trả C-101 revision 11. Nếu reducer chỉ kiểm epoch/requestId thì có thể xảy ra chuyện gì? Hãy đề xuất chiến lược dùng `revision`/ETag hoặc read-your-writes guarantee của backend. Vì sao chỉ giữ Course revision 12 chưa chắc sửa được **membership của list**?

### Bài 12 — Chọn stale UI theo mức rủi ro

Hai sản phẩm có cùng data:

- Trang giới thiệu khóa học công khai: title có thể cũ vài giây, không ảnh hưởng quyền hay tiền.
- Trang kiểm tra quyền học viên vào khóa học riêng: user vừa mất quyền.

Trường hợp nào có thể dùng stale-while-revalidate? Trường hợp nào phải chặn dữ liệu cũ và kiểm quyền mới? Thiết kế hai view model khác nhau thay vì một boolean `hasData`.

### Bài 13 — Unit test và HTTP test khác nhau

Viết hai test ngắn:

1. Reducer test: sau `courseSaved` epoch tăng, `listLoaded` mang epoch cũ bị bỏ qua.
2. HTTP test: GET A đang pending, mutation thành công, `requestA.cancelled===true`.

Mỗi test chứng minh điều gì và **không** chứng minh điều gì? Nếu HTTP bị hủy nhưng reducer không guard action từ một integration khác, còn rủi ro gì?

### Bài 14 — NgRx SignalStore context change

Một SignalStore component-scoped có `items=[Course của A]`, `status='ready'`, rồi `activate(B)` được gọi. Hãy nêu các bước bắt buộc trước khi B đọc dữ liệu. Nếu Promise A bỏ qua AbortSignal và resolve muộn, cần kiểm `generation`/`epoch` thế nào? Vì sao chỉ unsubscribe trong `rxMethod` chưa thay thế kiểm context khi có các nguồn async khác?

### Bài 15 — Thiết kế invalidation cho hệ thống thật

Bạn xây một trang quản lý khóa học có:

- 3 tenants, mỗi tenant có nhiều user với quyền khác nhau.
- Danh sách theo `query`, `sort`, `page`, `locale`.
- Detail Course, Instructor và Tag là entities riêng.
- PATCH title, DELETE Course, WebSocket thông báo Course thay đổi.
- Một dashboard có tổng Course theo danh mục, có thể đọc từ read replica.

Hãy vẽ kiến trúc tối thiểu gồm cache keys, entity store, query registry, auth/context reset, mutation actions, invalidation dependencies, request epoch và các lớp tests. Chỉ ra ít nhất ba điểm có thể stale hoặc sai quyền nếu thiết kế bỏ bớt thành phần.

## 21. Đáp án gợi ý và giải thích

### Bài 1 — Phạm vi invalidation

1. **Đổi query:** không xóa mọi entity cùng context; chuyển query key và tải B theo policy. Cache A có thể giữ lại cho lần quay lại nếu được phân vùng an toàn.
2. **PATCH title thành công:** cập nhật Course canonical, soft invalidate các list/search/count/filter bị ảnh hưởng, revalidate tùy chính sách.
3. **Logout/đổi user:** hard reset hoặc partition có quyền tách biệt; dừng GET cũ, chặn result cũ.
4. **Token refresh, scope không đổi:** có thể giữ cache; token là credential thay đổi, không mặc định là business context mới.
5. **Thu hồi quyền:** reset/evict dữ liệu riêng bị ảnh hưởng ngay, không hiển thị stale cho người đã mất quyền; backend kiểm lại authorization.
6. **WebSocket báo đổi:** invalidate chủ động dù TTL còn hạn; nếu payload canonical có revision hợp lệ, cập nhật đúng entity rồi invalidate list phụ thuộc.

TTL chỉ dựa trên thời điểm, không biết một PATCH vừa commit, quyền bị thu hồi hoặc user đã chuyển. Đối với (3)/(5), đợi TTL còn tiềm ẩn rò dữ liệu.

### Bài 2 — GET cũ không còn quyền commit

GET mang `epoch=7`; sau PATCH, Store đã ở `epoch=8`. `matchesListResult` phải trả false. Reducer từ chối `listLoaded`, giữ Course canonical revision 2, list stale chờ revalidate. Nếu chỉ kiểm requestId, GET 11 vẫn có thể được coi là request mới nhất và ghi lại revision 1.

Ví dụ assertion:

```ts
const afterOldResponse = coursesCacheReducer(
  afterMutation,
  listLoaded({
    requestId: 11,
    epoch: 7,
    contextKey: contextKey(contextA),
    query: 'angular',
    courses: [courseOld]
  })
);
expect(afterOldResponse).toBe(afterMutation);
expect(afterOldResponse.entities['C-101']?.revision).toBe(2);
```

`afterMutation`, `contextA`, `courseOld` là fixtures của đề/test; đoạn này minh họa assertion quan trọng, không phải một bài test độc lập tự có đủ imports.

### Bài 3 — Query A/B cùng context

Không cần hard clear entities nếu A và B thuộc cùng user/tenant/quyền. Với màn hình latest-wins, `switchMap` hủy GET A khi B bắt đầu; `listIds` của B phải trống hoặc là cache **đúng key B**, không mượn IDs A rồi gọi fresh. Nếu cần giữ đồng thời A/B, dùng `byKey[context+query+sort+page]` chứa `ids/status/stale/epoch/requestId` từng key, effect có registry hoặc grouped request handling.

### Bài 4 — Cache key thiếu scope

Nếu chỉ `'courses:'+query`, U-2 có thể đọc kết quả U-1 cho cùng từ khóa. Key tối thiểu có `tenantId/userId/permissionScope/locale/query/sort/page` theo API contract; tuple JSON bảo toàn vị trí và tránh collision ký tự phân cách. Không đưa token bí mật vào key. Key vẫn là **một lựa chọn tổ chức cache phía client**; server phải xác thực token, kiểm tenant và quyền trước khi trả/ghi dữ liệu.

### Bài 5 — Trùng Course ID giữa tenants

Nếu `entities['C-101']` dùng chung mà không phân context, Course từ T-1 có thể được hiển thị trong T-2.

- **Hard clear khi tenant đổi:** đơn giản, an toàn, dễ test; nhược là phải refetch khi quay lại tenant trước.
- **Partition:** giữ `entitiesByContext[contextKey][courseId]` hoặc composite key có tenant ID, giúp cache giữa các context nhưng cần giới hạn bộ nhớ, kiểm quyền, reset khi session/revision quyền đổi và không để UI đọc sai partition.

Không dùng `activeTenantId` chỉ như một nhãn trang trong khi dictionary vẫn chứa data riêng của tenant trước mà selector không scope.

### Bài 6 — Course mới gia nhập query

Không đủ nếu chỉ invalidate query đã có C-101, vì query `angular` **chưa chứa ID trước mutation** nhưng có thể chứa sau đổi tên. Policy ban đầu an toàn: invalidate tất cả list/search queries trong cùng context có thể phụ thuộc title, cho phép refetch lazy/eager theo nhu cầu. Khi có dependency tags rõ, chỉ invalidate nhóm filter/sort/count thực sự phụ thuộc title và scope, nhưng phải có contract server bảo đảm dependency graph đầy đủ.

### Bài 7 — Delete, pagination và count

1. Hai trang 20 phần tử overlap hai ID → entity cache có **38 ID**.
2. Không thể chắc chắn `serverTotal=449` cho **mọi filter**: xóa C-101 có thể không thuộc một query, dữ liệu server có thể eventual-consistent.
3. Remove ID khỏi các page refs đã biết hoặc đánh dấu pages stale; invalidate `nextCursor`/count theo query và refetch canonical metadata.
4. `setAll(page2)` xóa các entities của trang 1 vì page 2 không phải snapshot toàn cache. Dùng `upsertMany` cho entity cache và page IDs riêng.

### Bài 8 — PATCH A sau context B

Reducer kiểm `state.context!==null`, `contextKey(state.context)===action.contextKey`, `pendingSave.contextKey===action.contextKey`, `pendingSave.operationId===action.operationId` và Course ID khớp pending. Sau context switch, pending A bị reset, nên `courseSaved(A)` bị bỏ qua.

GET B capture context key B; invalidation notifier chỉ hủy khi event mutation **cùng context B**, vì vậy `courseSaved(A)` không cancel B. Test: giữ PATCH A pending, chọn context B, giữ GET B pending, flush PATCH A, assert `getB.cancelled===false` và không có entity A trong Store B; rồi flush GET B và assert success.

### Bài 9 — `shareReplay` và xóa Map

Kết luận “mọi component đã fresh” là sai. `cache.delete(key)` xóa một tham chiếu registry để **lần `get` sau** tạo Observable mới. Component đã subscribe Observable cũ có thể tiếp tục dùng giá trị replay hoặc chờ request cũ; Map không gửi một notification yêu cầu re-subscribe. Cần invalidation event/Signal + `switchMap` tới `get` mới, và hủy/guard request cũ. Với context change cần reset/partition subscriber và dữ liệu riêng, không chỉ delete key.

### Bài 10 — Rollback optimistic

Kết quả đúng là `C-101.favorite=false` và `C-202.favorite=true`. Nếu rollback toàn state T0, thành công B bị xóa nhầm. `pendingById['C-101']` giữ `operationId` cùng giá trị `beforeFavorite`; callback của operation chỉ được rollback khi ID + token + context khớp registry hiện hành. Nếu có save C-101 mới hơn, result cũ không được rollback operation mới.

### Bài 11 — GET sau PATCH vẫn có thể cũ

GET mới mang epoch hiện hành, requestId hợp lệ, nên reducer chỉ kiểm token/epoch **có thể nhận revision 11** và ghi đè canonical revision 12. Nếu backend có `revision` monotonic, client có thể giữ entity revision lớn hơn khi merge, hoặc dùng ETag/conditional GET và read-your-writes/session consistency. Tuy nhiên query list từ replica cũ **có thể thiếu hoặc thừa ID**, nên giữ Course revision 12 vẫn không chứng minh list membership/order/count fresh. Cần policy revalidate tới nguồn đủ mới hoặc chờ watermark/version phù hợp.

### Bài 12 — Rủi ro quyết định UX

Trang thông tin công khai có thể dùng:

```ts
type PublicVm =
  | { kind: 'ready'; items: ReadonlyArray<Course> }
  | { kind: 'stale'; previous: ReadonlyArray<Course> }
  | { kind: 'loading' }
  | { kind: 'error'; message: string };
```

Trang dữ liệu riêng cần scope:

```ts
type ProtectedVm =
  | { kind: 'checking-access' }
  | { kind: 'access-denied' }
  | { kind: 'loading' }
  | { kind: 'ready'; items: ReadonlyArray<Course> };
```

Khi user mất quyền, không trả stale previous như một nhánh được phép đọc. Auth/backend là nguồn quyết định quyền, selector chỉ áp policy hiển thị dựa trên state/authorization đã được xác nhận.

### Bài 13 — Hai lớp test

- **Reducer unit test:** không cần HTTP. Dispatch `courseSaved` làm epoch tăng; dispatch `listLoaded(oldEpoch)` và expect state identity unchanged. Chứng minh state guard ngay cả với action stale tự dispatch.
- **HTTP integration:** TestBed + `provideEffects`/`provideHttpClientTesting`, giữ GET pending, gửi PATCH, flush canonical, expect GET `cancelled===true`; chứng minh subscription GET đã được unsubscribe.

HTTP test không chứng minh backend hủy mutation; reducer test không chứng minh HTTP bị hủy. Nếu một adapter khác vẫn có thể phát action kết quả stale, thiếu reducer guard sẽ tạo lỗ hổng consistency dù GET chính đã bị cancel.

### Bài 14 — SignalStore chuyển context

`activate(B)` phải tăng generation/epoch, phát cancel notifier để hủy GET A, clear `items/query/error`, chuyển context B rồi mới cho search B. Callback Promise A nếu không hợp tác với AbortSignal vẫn phải kiểm `mine===generation`, `capturedEpoch===store.epoch()` và `contextKey hiện tại===contextKey đã capture` trước `patchState`. Unsubscribe của `rxMethod` chỉ dọn inner thuộc pipeline đó; event/PROMISE ngoài pipeline vẫn cần guard tương ứng.

### Bài 15 — Kiến trúc tối thiểu

Một thiết kế hợp lý:

```text
Auth coordinator
  -> context(user,tenant,permissionScope,locale)
  -> hard reset/partition on switch
  |
  v
Query key: context + query + sort + page/cursor
  |
  +--> query registry: ids/order/status/stale/epoch/requestId
  |
  +--> normalized entities:
         Course[id] -> Course
         Instructor[id] -> Instructor
         Tag[id] -> Tag
  |
  v
NgRx selectors / SignalStore computed
  -> Angular view model

Mutation PATCH/DELETE
  -> server canonical result + revision
  -> update/remove entity đúng scope
  -> invalidate query dependencies + count/cursor
  -> cancel/guard pre-mutation GET
  -> revalidate visible queries

WebSocket event (authenticated, scope checked)
  -> compare revision/mark stale
  -> selective revalidate

Tests:
  reducer and selector -> HTTP testing -> route/UI integration
  + server auth, revision/ETag and SSR cache isolation tests
```

Ít nhất ba lỗi nếu bỏ thành phần:

1. **Thiếu context key/reset:** dữ liệu T-1/User A có thể bị dùng trong T-2/User B.
2. **Thiếu epoch/request token:** GET cũ sau PATCH có thể ghi đè entity canonical mới.
3. **Chỉ invalidate list đang chứa Course:** Course mới gia nhập một query khác nhưng cache query ấy vẫn “fresh” sai.
4. **Không invalidate aggregates/cursor:** dashboard count và pagination còn sai sau delete.
5. **Không xét revision/read replica:** refetch sau mutation vẫn có thể mang dữ liệu revision cũ.
6. **Không có auth server/SSR scope:** client cache key đúng cũng không ngăn rò dữ liệu từ backend hoặc singleton server.

## 22. Tổng kết và checklist áp dụng

### 22.1. Những nguyên tắc cốt lõi

1. **Cache là snapshot theo context, không phải sự thật vĩnh viễn.** Entity có trong bộ nhớ không đồng nghĩa fresh hoặc còn được phép xem.
2. **Mutation thành công → cập nhật bản canonical + invalidate dependencies.** Một Course đổi tên có thể làm sai filter, sort, page, count và search results, không chỉ title của entity.
3. **Đổi user/tenant/quyền → hard reset hoặc partition.** TTL và stale-while-revalidate không đủ bảo vệ ranh giới quyền truy cập.
4. **RequestId và epoch giải hai race khác nhau.** RequestId chọn GET còn active; epoch loại kết quả thuộc thế hệ cache cũ sau mutation/invalidation/context change.
5. **Cancellation và acceptance guard là hai lớp độc lập.** `switchMap`/`takeUntil` hủy GET để giảm lãng phí; reducer/SignalStore guard ngăn callback/action cũ commit dữ liệu.
6. **HTTP client, server và cache tầng khác có vòng đời riêng.** Hủy subscription không hoàn tác server; invalidation NgRx không tự xóa CDN/Service Worker/`shareReplay` cache.
7. **Query membership khác entity cache.** `ids` của EntityState là entities đã cache; `listIds`/query registry giữ thứ tự và thành viên theo query/page.
8. **Read-your-writes phụ thuộc backend.** GET gửi sau PATCH có thể thấy read replica cũ; version/ETag và consistency policy cần được thiết kế rõ.
9. **Selectors thuần, method/Effects sở hữu I/O.** Không dispatch/refetch trong template getter hoặc computed.
10. **Kiểm thử phải tái hiện thứ tự sự kiện.** Test reducer stale action, HTTP cancellation, context switch, mutation late result và session isolation.

### 22.2. Checklist review trước khi merge

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Cache key có đủ context/query/sort/page/locale? | Không collision giữa người dùng/tenant hoặc các query khác nhau |
| Token/permission change được hiểu đúng? | Đổi scope reset; refresh token cùng scope không reset vô cớ |
| Mutation có invalidate toàn dependency liên quan? | Detail, list/search, count, page/cursor được đánh giá |
| Có tách entity cache và query IDs? | Không render tất cả entities thành kết quả một query |
| Có trạng thái stale tường minh? | UI không gọi stale data là fresh |
| Có hard clear khi logout/switch? | Không còn entity riêng/user cũ trong view hiện hành |
| GET cũ có bị hủy khi invalidate? | `HttpTestingController.cancelled===true` |
| Result cũ có bị guard từ chối dù không thể cancel? | Context + requestId + epoch |
| PATCH cũ về sau switch có bị bỏ? | Không ghi state B, không hủy GET B |
| Data server có version/ETag nếu cần? | Không âm thầm quay ngược revision sau mutation |
| `shareReplay`/storage/CDN có policy riêng? | Invalidation phát re-subscribe/refetch khi cần |
| SSR có request/user isolation? | Không có singleton chứa data riêng xuyên requests |
| HTTP success empty khác error/idle? | VM và tests có các nhánh riêng |
| Test có tái hiện GET–PATCH race thật? | Có integration test với request pending và success |
| Có phân biệt correctness và performance? | Hit rate tốt không che lỗi quyền hoặc stale |

### 22.3. Sơ đồ cuối cùng

```text
Context owner (auth/tenant/permissions)
             |
       contextSelected/Cleared
             |
             v
       Cache epoch + scope
             |
UI command   |                 server/WebSocket event
  |          |                        |
  v          v                        v
listRequested(query,requestId)    invalidate
  |          |                        |
  v          |                        v
RxJS switchMap GET             epoch++ / listStale=true
  |          |                        |
  |      takeUntil <------------------+
  |
  v
response captured(contextKey,requestId,epoch)
  |
  v
Reducer guard: context? requestId? epoch?
  |                      |
  no                     yes
  |                      |
drop stale result     upsert entities
                         |
                     update listIds
                     mark fresh
                         |
                         v
                    NgRx selector
                         |
                         v
                    Store.selectSignal
                         |
                         v
                     Angular UI

PATCH success (canonical Course)
  -> update entity + epoch++ + listStale=true
  -> cancel old GET
  -> refetch according to policy

Logout/tenant switch
  -> hard reset or isolated partition
  -> old context results rejected
```

**Kết luận:** một cache “đúng” không chỉ nhanh, mà còn **đúng ngữ cảnh, đúng thế hệ dữ liệu, đúng quyền và đúng ranh giới tác vụ**. Với Angular Signals, RxJS và NgRx, hãy đưa quyết định freshness vào state/metadata rõ ràng, giữ I/O ở command/Effects, bảo vệ reducer bằng request identity và epoch, rồi kiểm thử trực tiếp những thứ tự bất đồng bộ dễ gây lỗi.

## Tài liệu tham khảo

- [NgRx — Store](https://ngrx.io/guide/store): action, reducer, Store và provider scope.
- [NgRx — Selectors](https://ngrx.io/guide/store/selectors): `createSelector`, memoization và state dẫn xuất.
- [NgRx — Entity](https://ngrx.io/guide/entity): normalized `ids/entities`, adapter `upsertMany`/`setOne`/`removeOne`.
- [NgRx — Effects](https://ngrx.io/guide/effects): chuyển action thành HTTP side effects và success/failure actions.
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store): `withState`, `withMethods`, `withComputed`, lifecycle.
- [NgRx — RxJS integration](https://ngrx.io/guide/signals/rxjs-integration): `rxMethod` và reactive inputs.
- [NgRx — Store testing](https://ngrx.io/guide/store/testing): kiểm thử reducer/selectors và MockStore.
- [Angular — Signals](https://angular.dev/guide/signals): Signals và computed state trong template.
- [Angular — HTTP requests](https://angular.dev/guide/http/making-requests): HttpClient Observable, unsubscribe và response handling.
- [Angular — HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController`, `expectOne`/`flush` và `cancelled`.
- [Angular — Dependency Injection](https://angular.dev/guide/di): owner/lifetime của service và providers.
- [Angular — SSR](https://angular.dev/guide/ssr): rendering phía server, ngữ cảnh request và hydration.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap): hủy inner Observable khi input mới đến.
- [RxJS — takeUntil](https://rxjs.dev/api/operators/takeUntil): dừng subscription khi notifier phát.
- [RxJS — mergeMap](https://rxjs.dev/api/operators/mergeMap): concurrency cho các mutation độc lập.
- [RxJS — shareReplay](https://rxjs.dev/api/operators/shareReplay): chia sẻ kết quả Observable và giới hạn replay/lifecycle.
- [RxJS — catchError](https://rxjs.dev/api/operators/catchError): xử lý lỗi request bên trong luồng dài hạn.
- [MDN — HTTP caching](https://developer.mozilla.org/en-US/docs/Web/HTTP/Caching): cache freshness, validation và ETag.
- [MDN — ETag](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/ETag): validator, conditional requests và optimistic concurrency.
- [MDN — BroadcastChannel](https://developer.mozilla.org/en-US/docs/Web/API/BroadcastChannel): gửi invalidation hints giữa các tab cùng origin.










