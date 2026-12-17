# Sử dụng entity adapter theo khả năng của NgRx Entity

Khi một ứng dụng Angular quản lý danh sách sản phẩm, đơn hàng hoặc sách, ta thường bắt đầu với `Book[]`. Cách này dễ hiểu ở màn hình nhỏ, nhưng các thao tác “tìm theo ID”, “cập nhật một bản ghi”, “xóa bản ghi” hoặc “đồng bộ dữ liệu từ nhiều màn hình” có thể tạo ra nhiều vòng lặp, nhiều bản sao và lỗi bất biến nếu mỗi reducer tự viết lại thao tác mảng.

**NgRx Entity** cung cấp `EntityAdapter<T>` để thực hiện các phép biến đổi CRUD thuần và bất biến trên một mô hình **chuẩn hóa** gồm hai phần: danh sách ID `ids` và bảng ánh xạ `entities`. Adapter giúp giảm code lặp, nhất quán cách cập nhật, hỗ trợ sắp xếp và sinh các selector nền tảng. Nhưng nó **không tự gửi HTTP, không tự cache dữ liệu API theo TTL, không tự tránh hai request trùng nhau, không giải quyết phân quyền hoặc mọi xung đột bất đồng bộ**.

Trong chương **Entity state** của module **ANGULAR_REACTIVE_PROGRAMMING**, bài học này tập trung dùng entity adapter **đúng khả năng** trong luồng Angular Signals, RxJS và NgRx: tổ chức state dùng chung, kết hợp thay đổi đồng bộ và bất đồng bộ, chọn policy hủy request cũ, kiểm soát vòng đời subscription và kiểm thử các chuyển trạng thái.

Ví dụ xuyên suốt là một danh sách **sách** có API GET, chức năng cập nhật tên và bộ lọc hiển thị. Ta sẽ phân biệt rõ ba tầng: **adapter chuẩn hóa state**, **reducer quyết định transition**, **Effects hoặc service điều phối HTTP**; selector và component chỉ đọc state rồi phát yêu cầu thích hợp.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích mô hình `EntityState<T>` gồm `ids` và `entities`, vì sao nó khác một mảng `T[]`.
2. Tạo `EntityAdapter<Book>` với `createEntityAdapter`, `selectId` và `sortComparer`.
3. Dùng đúng `addOne/addMany`, `setOne/setMany/setAll`, `upsertOne/upsertMany`, `updateOne/updateMany`, `removeOne/removeMany/removeAll` và nhóm `map` theo nhu cầu.
4. Kết hợp adapter với state bổ sung như `load`, `selectedBookId` và trạng thái cập nhật theo từng ID.
5. Thiết kế actions/reducer thuần, bất biến; bảo vệ kết quả GET lỗi thời bằng `requestId`.
6. Dùng `getSelectors` cho `selectIds`, `selectEntities`, `selectAll`, `selectTotal` và xây selector dẫn xuất theo ID.
7. Hiểu sorting của adapter, thứ tự ID, chi phí cập nhật và khi nào nên tách sort/filter của view.
8. Đọc NgRx bằng `selectSignal`/`AsyncPipe`, giữ draft và trạng thái presentation ở Angular component.
9. Điều phối HTTP bằng Effect với `switchMap` cho latest-only GET và policy phù hợp cho lệnh ghi.
10. Phân biệt entity collection với query-result cache, TTL, in-flight deduplication, optimistic update và server authority.
11. Viết test reducer, selector, Effects và UI/lifecycle để bắt mutation, lỗi ID, stale result và xử lý tải dữ liệu.
12. Nhận diện tình huống adapter hữu ích hoặc quá mức cho một state chỉ có vài phần tử và không cần truy cập theo ID.

## 1. Vấn đề của mảng entity viết tay

Giả sử một màn hình quản lý danh sách:

~~~ts
interface Book {
  readonly id: string;
  readonly title: string;
  readonly author: string;
}

interface WeakBooksState {
  readonly books: readonly Book[];
}

const initial: WeakBooksState = {
  books: [],
};
~~~

Cập nhật một cuốn sách bằng mảng:

~~~ts
function renameInArray(
  state: WeakBooksState,
  id: string,
  title: string,
): WeakBooksState {
  return {
    ...state,
    books: state.books.map(book =>
      book.id === id
        ? { ...book, title }
        : book,
    ),
  };
}
~~~

Phép cập nhật này hoàn toàn hợp lệ. Nhưng nếu nhiều reducer/feature đều tự viết add/update/remove/replace, ta thường gặp:

- Mỗi lần tìm một ID lại duyệt cả mảng.
- Thêm bản ghi trùng ID do không kiểm soát uniqueness.
- Xóa/cập nhật bằng mutation `splice`, `push` hoặc sửa trực tiếp `book.title`.
- Một reducer quên giữ thứ tự, reducer khác tự sort mảng nguồn.
- Danh sách và bản đồ `booksById` đều có quyền ghi riêng, gây lệch dữ liệu.
- Code CRUD lặp lại khiến tests và code review khó hơn.

**NgRx Entity không làm cho cập nhật mảng trở thành “sai”.** Nó cung cấp một kiểu state và bộ phép biến đổi chuẩn khi ứng dụng thật sự có entity collection dùng chung.

### 1.1. Khi nào nên dùng Entity Adapter?

| Nhu cầu | Adapter mang lại gì? | Có cần không? |
| --- | --- | --- |
| Tìm sách theo ID thường xuyên | Dictionary lookup từ `entities[id]` | Có lợi |
| Add/update/remove nhiều nơi | Helpers thống nhất, bất biến | Có lợi |
| Hàng nghìn bản ghi và selector theo ID | Tách identity khỏi danh sách | Có lợi |
| Danh sách dùng chung ở nhiều route | Entity state là nguồn đọc chung | Thường có lợi |
| Một dropdown cố định 4 lựa chọn | Thêm code không đáng kể | Thường không |
| Một API GET chỉ dùng trong dialog 10 giây | Local Observable/Signal có thể đủ | Không bắt buộc |
| Cache server theo `q/page/sort` | Adapter không quản TTL/query keys | Cần công cụ/policy khác |
| Đồng bộ từ websocket nhiều entity | Upsert/remove helpers hữu ích | Có lợi nhưng cần conflict policy |

Không dùng adapter chỉ vì dự án có sẵn `@ngrx/entity`; chọn theo **mức độ phức tạp của collection và nhu cầu thao tác theo ID**.

## 2. Cấu trúc chuẩn hóa của EntityState

Một collection nhỏ:

~~~ts
const books = [
  { id: 'b2', title: 'RxJS căn bản', author: 'An' },
  { id: 'b1', title: 'Angular thực hành', author: 'Bình' },
];
~~~

Dạng normalized:

~~~ts
interface EntityState<T> {
  ids: string[] | number[];
  entities: {
    [id: string]: T | undefined;
  };
}
~~~

Đây là **minh họa cấu trúc**, không phải bản sao nguyên văn khai báo type thư viện.

~~~text
ids: ['b1', 'b2']

entities:
  b1 -> { id: 'b1', title: 'Angular thực hành', author: 'Bình' }
  b2 -> { id: 'b2', title: 'RxJS căn bản',     author: 'An' }
~~~

- `ids` xác định tập ID và thứ tự của collection.
- `entities` là dictionary tìm entity theo ID.
- Cùng một Book không cần được lưu thêm trong mảng thứ ba `books`.
- `selectAll` có thể ghép `ids` và `entities` để trả mảng khi UI cần.

### 2.1. `ids` và `entities` không phải hai nguồn sự thật tùy ý

Hai cấu trúc biểu diễn **hai khía cạnh của cùng normalized collection** do adapter quản lý. Không nên tự sửa `entities` mà quên bổ sung ID vào `ids`, hoặc tự xóa ID trong `ids` nhưng để dictionary giữ entity mồ côi.

Invariants quan trọng:

~~~text
- Mỗi id chỉ xuất hiện một lần trong ids.
- Với mỗi id trong ids, entities[id] tồn tại.
- Entity id phù hợp khóa dùng bởi adapter.
- Thứ tự ids phù hợp sortComparer nếu đã chọn sorted adapter.
~~~

Adapter giúp duy trì những quy tắc cấu trúc này **khi ta sử dụng API đúng và dữ liệu đầu vào hợp lệ**. Nó không xác thực thông tin nghiệp vụ của Book (ví dụ ISBN, quyền biên tập, tên bắt buộc).

### 2.2. Lookup và thứ tự là hai nhu cầu riêng

~~~ts
const byId = state.entities['b1']; // Lookup theo khóa.
const orderedIds = state.ids;       // Thứ tự collection.
~~~

Dùng dictionary cải thiện lookup theo key, nhưng render một danh sách vẫn phải đi qua các ID và tra entity. Đừng suy rằng mọi thao tác trên entity state đều O(1): `selectAll`, sort, update nhiều bản ghi hoặc tạo object mới có chi phí phụ thuộc kích thước collection.

### 2.3. Entity ID phải ổn định

Một ID lý tưởng:

- Duy nhất trong scope collection.
- Bền vững qua các lần tải.
- Không được tạo từ vị trí item trong mảng (index).
- Không được dùng tên hiển thị có thể đổi nếu backend có ID riêng.
- Cùng một ID phải chỉ đến cùng một entity nghiệp vụ theo quy tắc phiên bản.

Nếu API dùng ID tổng hợp, cần có chính sách stable mapping. Nếu ID thay đổi, không xem đó chỉ là `title` update; thao tác đổi key cần được thiết kế cẩn thận và kiểm thử.

## 3. `EntityAdapter<T>` hỗ trợ những nhóm thao tác nào?

NgRx Entity cung cấp `createEntityAdapter<T>()` và các method CRUD thuần.

| Phương thức | Ý nghĩa cốt lõi | Khi nào dùng |
| --- | --- | --- |
| `getInitialState()` | Tạo `ids=[]` và `entities={}` | Khởi tạo feature |
| `addOne(entity, state)` | Thêm một entity nếu ID chưa có | Tạo mới, event “added” |
| `addMany(entities, state)` | Thêm các entity chưa có | Nhận thêm lô dữ liệu |
| `setOne(entity, state)` | Đặt/thay toàn bộ một entity theo ID | Nhận bản đầy đủ authoritative |
| `setMany(entities, state)` | Đặt/thay nhiều entity theo ID | Nhận lô authoritative từng bản ghi |
| `setAll(entities, state)` | **Thay toàn bộ collection** | Đồng bộ một snapshot đầy đủ |
| `upsertOne(entity, state)` | Thêm nếu chưa có; cập nhật nếu đã có | Notification từ backend |
| `upsertMany(entities, state)` | Upsert một lô | Đồng bộ incremental |
| `updateOne({id,changes}, state)` | Patch một entity đã tồn tại | Đổi title, status |
| `updateMany(updates, state)` | Patch nhiều entity | Batch mutation |
| `removeOne(id, state)` | Xóa một entity | Xóa thành công |
| `removeMany(ids, state)` | Xóa nhiều entity | Batch delete |
| `removeAll(state)` | Xóa toàn bộ normalized collection | Logout/reset |
| `mapOne({id,map}, state)` | Biến đổi một entity bằng hàm | Cập nhật có logic |
| `map(mapFn, state)` | Biến đổi mọi entity bằng hàm | Migration/đánh dấu hàng loạt |
| `getSelectors(...)` | Tạo bộ selectors chuẩn | Đọc ids, entities, all, total |

Các API nhận **state hiện hành** và trả **state mới theo phép biến đổi thuần**, không trực tiếp dispatch action hay ghi state trong Store. Hãy gọi trong reducer hoặc một hàm thuần thích hợp.

### 3.1. Adapter không tự giải quyết các vấn đề sau

- Không gọi `HttpClient`, không subscribe, không gửi action.
- Không định nghĩa loading/error/retry cho API.
- Không tự chuẩn hóa kết quả một trang như thể là toàn bộ database.
- Không quyết định xung đột giữa websocket cũ và GET mới.
- Không thực thi validation/domain authorization.
- Không tạo TTL, stale-while-revalidate, cache key theo query.
- Không tự biết khi nào phải remove một entity không còn trong kết quả một filter.
- Không làm cleanup subscriptions hoặc hủy request cũ.
- Không giải quyết tối ưu pagination bằng phép thay `setAll` một cách thần kỳ.

**Dùng adapter để quản lý collection; dùng state machine, Effects, RxJS và policy nghiệp vụ để quản lý dòng thời gian và quyền cập nhật.**

## 4. Ví dụ xuyên suốt và phạm vi giả định

Ta có API mẫu:

~~~http
GET /api/books
PATCH /api/books/b1
Content-Type: application/json

{"title":"Angular nâng cao"}
~~~

GET trả về **toàn bộ danh sách sách mà người dùng được phép nhìn thấy trong feature**; PATCH trả về **đầy đủ Book đã được server xác nhận**.

Với ví dụ này:

- `loadRequested` dùng `switchMap`: request GET mới thay GET trước nếu cần latest-only.
- `loadSucceeded` dùng `setAll` vì endpoint GET trả **snapshot đầy đủ**, không phải một page.
- `renameRequested` gửi PATCH; UI dùng trạng thái `savingById` theo ID.
- `renameSucceeded` dùng `setOne` để ghi entity đầy đủ được xác nhận.
- `renameFailed` giữ tên sách cũ và báo lỗi riêng cho ID đó.
- `selectedBookId` được lưu trong feature nếu nhiều vùng của feature cần đọc; trạng thái input draft vẫn cục bộ.
- Selector ghép entities thành danh sách và tính tổng theo adapter.

**Nếu endpoint thực tế chỉ trả một trang (`page=1`), ví dụ phải sửa**: không được `setAll(page1)` rồi kết luận toàn bộ entity cache chỉ có page 1. Cách xử lý pagination được trình bày riêng ở mục sau.

### 4.1. Thư viện và phiên bản

Giả định ứng dụng Angular standalone với các gói NgRx tương thích phiên bản Angular:

~~~text
@ngrx/store
@ngrx/entity
@ngrx/effects
@angular/common/http
rxjs
~~~

Các API như `createEntityAdapter`, `createFeature`, `createActionGroup`, `provideStore`, `provideState` và `provideEffects` thuộc cách dùng NgRx hiện đại. Trong dự án đang dùng phiên bản cũ, hãy đối chiếu signature/registration đúng phiên bản; không copy code từ một major khác một cách mù quáng.

## 5. Định nghĩa model, load state và feature state

~~~ts
// books.models.ts
import { EntityState } from '@ngrx/entity';

export interface Book {
  readonly id: string;
  readonly title: string;
  readonly author: string;
  readonly updatedAt: string;
}

export type BooksLoadState =
  | { readonly kind: 'idle' }
  | {
      readonly kind: 'loading';
      readonly requestId: number;
    }
  | {
      readonly kind: 'ready';
      readonly fetchedAt: number;
    }
  | {
      readonly kind: 'error';
      readonly message: string;
    };

export type RenameState =
  | { readonly kind: 'saving'; readonly submittedTitle: string }
  | { readonly kind: 'error'; readonly message: string };

export interface BooksState extends EntityState<Book> {
  readonly load: BooksLoadState;
  readonly selectedBookId: string | null;
  readonly renamingById: Readonly<Record<string, RenameState>>;
}
~~~

### 5.1. Vì sao status của GET là discriminated union?

Một cờ `isLoading` cộng `hasError` cộng `isReady` dễ cho phép tổ hợp vô nghĩa như:

~~~ts
// Anti-pattern nếu các field được ghi rời nhau:
{ isLoading: true, hasError: true, isReady: true }
~~~

`BooksLoadState` đảm bảo mỗi trạng thái có payload đúng:

- `idle`: chưa bắt đầu.
- `loading`: biết lượt GET nào đang hiệu lực.
- `ready`: có thời điểm nhận snapshot.
- `error`: có thông điệp an toàn cho UI.

Đây là **phần bổ sung của feature**, không phải thuộc tính do EntityAdapter tự sinh.

### 5.2. Vì sao rename state theo ID?

Một PATCH tên `b1` không nhất thiết phải khóa nút sửa của `b2`. Dùng `renamingById` để hiển thị spinner/error đúng dòng.

Nếu API yêu cầu chỉ một PATCH trong toàn feature, policy có thể khác, nhưng không nên bắt mọi row dùng chung một `saving` boolean mà không xét nghiệp vụ.

### 5.3. `updatedAt` là thông tin server, không phải bằng chứng tuyệt đối

`updatedAt` giúp hiển thị thời gian hoặc hỗ trợ phát hiện conflict nếu backend có quy tắc version. Đừng tự so ISO timestamp từ client rồi tuyên bố an toàn khi backend không có version/ETag/hợp đồng concurrency.

## 6. Tạo adapter với `selectId` và `sortComparer`

~~~ts
// books.adapter.ts
import {
  createEntityAdapter,
  EntityAdapter,
} from '@ngrx/entity';
import { Book } from './books.models';

export const booksAdapter: EntityAdapter<Book> =
  createEntityAdapter<Book>({
    selectId: book => book.id,
    sortComparer: (a, b) =>
      a.title.localeCompare(b.title) ||
      a.id.localeCompare(b.id),
  });
~~~

`selectId` nói adapter lấy khóa identity ở đâu. `sortComparer` xác định thứ tự ID của **normalized collection**; khi kết quả bằng nhau về title, dùng ID để tie-break nhằm có thứ tự deterministic.

### 6.1. NgRx Entity mặc định dùng trường ID nào?

Thông thường adapter có thể lấy trường `id` theo mặc định nếu model phù hợp. Ta khai báo `selectId` tường minh để dễ hiểu và để sẵn đường cho model sử dụng khóa khác, chẳng hạn `isbn` hoặc `productCode`.

~~~ts
interface ISBNBook {
  readonly isbn: string;
  readonly title: string;
}

const isbnAdapter = createEntityAdapter<ISBNBook>({
  selectId: book => book.isbn,
});
~~~

Không tự tạo ID ngẫu nhiên trong `selectId`. Hàm lấy ID phải ổn định, thuần và cho cùng kết quả với cùng entity.

### 6.2. Không muốn adapter sắp xếp?

~~~ts
const unsortedBooksAdapter = createEntityAdapter<Book>({
  selectId: book => book.id,
  sortComparer: false,
});
~~~

`sortComparer: false` là cách tắt sắp xếp tự động của adapter. Khi đó, `ids` có thứ tự phản ánh cơ chế cập nhật/insertion của adapter; **đừng mặc định đó là thứ tự nghiệp vụ từ server trong mọi tình huống**. Nếu UI cần sort khác nhau theo tên/giá/ngày, có thể giữ adapter unsorted rồi tạo selector/view-model sort theo state filter.

### 6.3. Vì sao không sửa mảng `ids` trực tiếp?

~~~ts
// Sai: mutation và phá invariant.
state.ids.sort();
state.entities['b1'] = nextBook;
return state;
~~~

Các thao tác của adapter quản lý đồng thời cấu trúc `ids/entities`. Nếu tự đổi cả hai, bạn vừa mất lợi ích của adapter vừa có nguy cơ làm NgRx selector không thấy reference mới.

### 6.4. Sort comparer cần thuần và deterministic

~~~ts
// Tránh:
sortComparer: () => Math.random() - 0.5
~~~

Reducer phải có thể replay với cùng input mà ra cùng thứ tự. Không dùng thời gian, dữ liệu toàn cục hoặc network trong comparer.

Nếu sort theo locale, cần chủ đích locale và cách tie-break. Nếu sort phụ thuộc UI filter thường thay đổi, cân nhắc selector thay vì thay adapter config theo mỗi lần click.

## 7. Kết hợp adapter initial state với metadata

~~~ts
// books.initial-state.ts
import { BooksState } from './books.models';
import { booksAdapter } from './books.adapter';

export const initialBooksState: BooksState =
  booksAdapter.getInitialState({
    load: { kind: 'idle' },
    selectedBookId: null,
    renamingById: {},
  });
~~~

`getInitialState({...})` thêm metadata riêng của feature bên cạnh `ids` và `entities`.

Ý nghĩa:

~~~text
books:
  ids: []
  entities: {}
  load: {kind:"idle"}
  selectedBookId: null
  renamingById: {}
~~~

Không phải tạo thêm `books: []` để UI đọc; adapter có selector `selectAll` dựng mảng tương ứng.

### 7.1. Có thể thay thế toàn collection mà giữ metadata không?

Có. Helpers của adapter nhận `BooksState` và trả state với metadata bổ sung được giữ/merge theo cách dùng thông thường. Khi muốn đổi metadata, hãy trải state sau hoặc trước adapter có chủ đích:

~~~ts
const normalized = booksAdapter.setAll(items, state);

return {
  ...normalized,
  load: { kind: 'ready', fetchedAt },
};
~~~

Như vậy `setAll` quản lý normalized collection, reducer quản lý `load`.

### 7.2. Khi nào reset metadata?

Logout, feature reset hoặc đổi quyền truy cập có thể cần reset cả `ids/entities` lẫn `load`, `selectedBookId`, `renamingById`. `removeAll` chỉ phục vụ xóa entity collection; không tự quyết định toàn bộ feature metadata nên thành gì.

## 8. Actions mô tả ý định và kết quả, không lộ mutation tùy tiện

~~~ts
// books.actions.ts
import {
  createActionGroup,
  emptyProps,
  props,
} from '@ngrx/store';
import { Book } from './books.models';

export const BooksActions = createActionGroup({
  source: 'Books',
  events: {
    'Load Requested': props<{ requestId: number }>(),
    'Load Succeeded': props<{
      requestId: number;
      items: readonly Book[];
      fetchedAt: number;
    }>(),
    'Load Failed': props<{
      requestId: number;
      message: string;
    }>(),
    'Rename Requested': props<{
      id: string;
      title: string;
    }>(),
    'Rename Succeeded': props<{
      book: Book;
    }>(),
    'Rename Failed': props<{
      id: string;
      message: string;
    }>(),
    'Selected': props<{ id: string | null }>(),
    'Removed': props<{ id: string }>(),
    'Cleared': emptyProps(),
  },
});
~~~

Trong ví dụ:

- `loadRequested` đại diện cho lệnh tải snapshot đầy đủ.
- `loadSucceeded/Failed` là outcome gắn với `requestId`.
- `renameRequested` mang snapshot title lúc người dùng bấm Lưu; Effect thực hiện PATCH.
- `renameSucceeded` mang Book đầy đủ do server xác nhận.
- `selected` chỉ đổi ID đang chọn trong feature.
- `removed` biểu diễn **sự kiện xóa đã được xác nhận trong hệ thống hoặc cập nhật từ server**; nếu user muốn xóa bằng HTTP, nên có `removeRequested` và success/error tách biệt.
- `cleared` xóa state theo chính sách phiên.

Không dispatch success trước khi backend trả xác nhận nếu UI cần biết đã lưu bền. Không đưa mật khẩu, token hoặc raw error stack vào action payload/log.

### 8.1. Tại sao request ID có mặt trong action GET?

Nếu GET A bắt đầu, rồi GET B thay A, một callback cũ nằm ngoài cơ chế hủy có thể báo kết quả sau. Reducer kiểm tra `requestId` để chỉ chấp nhận outcome của lượt hiệu lực.

`requestId` **không tự hủy HTTP**; muốn cancel request cũ, phải dùng flattening operator/cancellation logic của RxJS.

### 8.2. Khi nào `Removed` là quá đơn giản?

Trong ứng dụng có undo, soft delete, quyền truy cập hoặc cascading dependencies, chỉ một action `Removed` có thể không đủ. Nhưng việc có adapter `removeOne` không buộc domain dùng một loại event duy nhất. Thiết kế actions theo nghiệp vụ trước rồi chọn adapter helper tương ứng.

## 9. Reducer: dùng adapter, giữ transition riêng biệt

~~~ts
// books.reducer.ts
import {
  createReducer,
  on,
} from '@ngrx/store';
import { booksAdapter } from './books.adapter';
import { BooksActions } from './books.actions';
import {
  BooksState,
} from './books.models';
import { initialBooksState } from './books.initial-state';

export const booksReducer = createReducer(
  initialBooksState,

  on(BooksActions.loadRequested, (
    state,
    { requestId },
  ): BooksState => ({
    ...state,
    load: {
      kind: 'loading',
      requestId,
    },
  })),

  on(BooksActions.loadSucceeded, (
    state,
    { requestId, items, fetchedAt },
  ): BooksState => {
    const current = state.load;

    if (
      current.kind !== 'loading' ||
      current.requestId !== requestId
    ) {
      return state;
    }

    // GET được giả định là snapshot toàn collection.
    const next = booksAdapter.setAll(items, state);

    const selectedStillExists =
      state.selectedBookId === null ||
      next.entities[state.selectedBookId] !== undefined;

    return {
      ...next,
      load: {
        kind: 'ready',
        fetchedAt,
      },
      selectedBookId: selectedStillExists
        ? state.selectedBookId
        : null,
    };
  }),

  on(BooksActions.loadFailed, (
    state,
    { requestId, message },
  ): BooksState => {
    const current = state.load;

    if (
      current.kind !== 'loading' ||
      current.requestId !== requestId
    ) {
      return state;
    }

    return {
      ...state,
      load: { kind: 'error', message },
    };
  }),

  on(BooksActions.renameRequested, (
    state,
    { id, title },
  ): BooksState => {
    if (!state.entities[id]) {
      return state;
    }

    if (state.renamingById[id]?.kind === 'saving') {
      return state;
    }

    return {
      ...state,
      renamingById: {
        ...state.renamingById,
        [id]: {
          kind: 'saving',
          submittedTitle: title,
        },
      },
    };
  }),

  on(BooksActions.renameSucceeded, (
    state,
    { book },
  ): BooksState => {
    // Không khôi phục một entity đã bị xóa, hoặc áp dụng
    // response khi không còn lệnh rename được chấp nhận.
    if (
      !state.entities[book.id] ||
      state.renamingById[book.id]?.kind !== 'saving'
    ) {
      return state;
    }

    const { [book.id]: ignored, ...rest } =
      state.renamingById;

    return {
      ...booksAdapter.setOne(book, state),
      renamingById: rest,
    };
  }),

  on(BooksActions.renameFailed, (
    state,
    { id, message },
  ): BooksState => {
    if (state.renamingById[id]?.kind !== 'saving') {
      return state;
    }

    return {
      ...state,
      renamingById: {
        ...state.renamingById,
        [id]: { kind: 'error', message },
      },
    };
  }),

  on(BooksActions.selected, (
    state,
    { id },
  ): BooksState => ({
    ...state,
    selectedBookId:
      id !== null && !state.entities[id] ? null : id,
  })),

  on(BooksActions.removed, (
    state,
    { id },
  ): BooksState => {
    const without = booksAdapter.removeOne(id, state);
    const { [id]: ignored, ...renamingById } =
      without.renamingById;

    return {
      ...without,
      renamingById,
      selectedBookId:
        without.selectedBookId === id
          ? null
          : without.selectedBookId,
    };
  }),

  on(BooksActions.cleared, (): BooksState =>
    initialBooksState,
  ),
);
~~~

### 9.1. Adapter làm gì, reducer làm gì?

| Thành phần | Trách nhiệm |
| --- | --- |
| `booksAdapter.setAll(items,state)` | Thay normalized collection dựa trên items |
| `booksAdapter.setOne(book,state)` | Thay đúng Book được server xác nhận |
| `booksAdapter.removeOne(id,state)` | Xóa Book khỏi collection |
| Reducer `loadSucceeded` | Bỏ outcome lỗi thời, gắn fetchedAt, kiểm tra selectedBookId |
| Reducer `renameRequested` | Ghi operation state của ID |
| Reducer `renameFailed` | Hiển thị lỗi riêng từng ID |
| Reducer `cleared` | Reset cả collection và metadata |

Một phương thức adapter **không biết** request A hay B là mới nhất. Reducer/Effects phải quyết định outcome nào được chấp nhận.

### 9.2. Lưu ý về concurrency PATCH theo ID

Reducer minh họa chặn **ghi `saving` lặp khi cùng ID**. Nhưng điều đó **không tự ngăn Effect** thực hiện hai PATCH nếu component dispatch `renameRequested` hai lần trực tiếp. Effect cần gate chính xác hoặc API facade chỉ nhận command khi chưa busy.

Reducer kiểm tra Book còn tồn tại và `renamingById[id].kind==='saving'` trước khi nhận success/failure; điều này tránh một response muộn của entity đã xóa làm Book sống lại. Tuy nhiên callback `renameSucceeded` chưa có `operationId` để loại outcome của lượt PATCH cũ nếu có nhiều PATCH cùng ID. Với nghiệp vụ cần chắc chắn trước xung đột/out-of-order, thêm `operationId` và kiểm tra trong reducer, kết hợp phiên bản phía server. Mục 21 mở rộng thiết kế này.

### 9.3. Vì sao rename success dùng `setOne`?

Trong ví dụ PATCH trả **Book đầy đủ, authoritative**. `setOne` phù hợp để thay entity tương ứng. Nếu endpoint chỉ trả partial `{title}`, có thể dùng `updateOne({id,changes:{title}},state)` và giữ trường khác.

Không dùng `updateOne` để vô tình biến response partial thành bản đầy đủ hoặc dùng `setOne` với object thiếu `author/updatedAt`.

### 9.4. `setAll` thay collection nhưng không tự reset operation metadata

`setAll` chỉ quản lý `ids/entities`. Nếu có `renamingById` đang pending, reducer phải quyết định giữ, hủy hoặc reconcile theo vòng đời. Ví dụ này giữ metadata rename khi GET thành công; trong hệ thống đồng bộ phức tạp, cần tránh GET stale ghi lùi một Book đang được PATCH.

## 10. Feature selectors và bộ selectors do adapter tạo

~~~ts
// books.feature.ts
import {
  createFeature,
  createSelector,
} from '@ngrx/store';
import { booksAdapter } from './books.adapter';
import { booksReducer } from './books.reducer';

export const booksFeature = createFeature({
  name: 'books',
  reducer: booksReducer,
});

export const {
  selectIds: selectBookIds,
  selectEntities: selectBookEntities,
  selectAll: selectAllBooks,
  selectTotal: selectBookTotal,
} = booksAdapter.getSelectors(
  booksFeature.selectBooksState,
);

export const selectSelectedBook = createSelector(
  selectBookEntities,
  booksFeature.selectSelectedBookId,
  (entities, selectedId) =>
    selectedId === null
      ? undefined
      : entities[selectedId],
);

export const selectReadyBookCount = createSelector(
  selectBookTotal,
  booksFeature.selectLoad,
  (total, load) =>
    load.kind === 'ready' ? total : 0,
);

export const selectRenamingById =
  booksFeature.selectRenamingById;
~~~

`createFeature` sinh selector root `selectBooksState` và property selectors cho `BooksState` như `selectLoad` và `selectSelectedBookId`, tùy API phiên bản NgRx dùng. `booksAdapter.getSelectors(...)` cung cấp các selectors chuẩn, ghép qua feature selector được truyền vào.

### 10.1. Bốn selectors adapter thường dùng nhất

| Selector | Kết quả | Lưu ý |
| --- | --- | --- |
| `selectBookIds` | IDs theo thứ tự của adapter | Không tự trả đầy đủ Book |
| `selectBookEntities` | Dictionary Book theo ID | Lookup `entities[id]` |
| `selectAllBooks` | Array Book theo `ids` | Dùng cho template list |
| `selectBookTotal` | Tổng số entity trong collection | **Không phải** tổng số bản ghi trên server nếu chỉ tải một trang |

Không nhầm `selectTotal` với tổng số record phía backend của một truy vấn phân trang. Nếu GET trả 20 items trong tổng 10.000, `selectTotal` thường là 20 trong entity collection hiện lưu, không phải `10_000`.

### 10.2. Selector thuần không gọi HTTP

~~~ts
const book = selectBookEntities(rootState)['b1'];
~~~

Nếu Book b1 chưa được tải, selector có thể trả `undefined`; việc đọc selector theo ID **không tự phát `loadRequested`**.

### 10.3. Selector và adapter cùng dựa vào bất biến

Reducer clone/replace collection theo ID giúp memoized selectors biết input reference đổi. Nếu mutate `entities['b1'].title` tại chỗ, selector có thể không phát view mới như kỳ vọng. Không sửa lỗi này bằng `ChangeDetectorRef.detectChanges()`; hãy sửa reducer/adapter call.

### 10.4. Bộ selector không phải query cache

`selectAllBooks` memoize kết quả dựng mảng theo normalized state. Nó không biết endpoint có TTL 5 phút, `page=2` chưa tải hay user đã đổi tenant. Nếu cần dữ liệu theo query key, phải bổ sung **query cache metadata** chứ không dựa vào việc đã có `selectAll`.

## 11. Sử dụng `selectSignal` trong Angular component

Một component standalone chỉ đọc state từ NgRx và giữ bộ lọc input **cục bộ**.

~~~ts
// books-page.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  signal,
} from '@angular/core';
import { Store } from '@ngrx/store';
import { BooksActions } from './books.actions';
import {
  booksFeature,
  selectAllBooks,
  selectBookTotal,
  selectSelectedBook,
} from './books.feature';

@Component({
  selector: 'app-books-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section>
      <h2>Danh sách sách</h2>

      <button type="button" (click)="load()">
        Tải lại toàn bộ
      </button>

      <p>Tổng entity đã lưu: {{ total() }}</p>

      <label for="book-filter">Lọc theo tiêu đề</label>
      <input
        id="book-filter"
        [value]="filterDraft()"
        (input)="onFilterInput($event)"
      />

      @if (loadState(); as state) {
        @switch (state.kind) {
          @case ('idle') {
            <p>Chưa tải dữ liệu.</p>
          }
          @case ('loading') {
            <p role="status">Đang tải...</p>
          }
          @case ('error') {
            <p role="alert">{{ state.message }}</p>
          }
          @case ('ready') {
            @if (visibleBooks().length === 0) {
              <p>Không có sách phù hợp.</p>
            } @else {
              <ul>
                @for (book of visibleBooks(); track book.id) {
                  <li>
                    <button
                      type="button"
                      (click)="select(book.id)"
                    >
                      {{ book.title }}
                    </button>
                    <span> — {{ book.author }}</span>
                  </li>
                }
              </ul>
            }
          }
        }
      }

      @if (selectedBook(); as selected) {
        <aside>
          <h3>Đang chọn: {{ selected.title }}</h3>
        </aside>
      }
    </section>
  `,
})
export class BooksPageComponent {
  private readonly store = inject(Store);

  readonly allBooks = this.store.selectSignal(
    selectAllBooks,
  );

  readonly total = this.store.selectSignal(
    selectBookTotal,
  );

  readonly loadState = this.store.selectSignal(
    booksFeature.selectLoad,
  );

  readonly selectedBook = this.store.selectSignal(
    selectSelectedBook,
  );

  readonly filterDraft = signal('');

  readonly visibleBooks = computed(() => {
    const query = this.filterDraft().trim().toLowerCase();

    return this.allBooks().filter(book =>
      book.title.toLowerCase().includes(query),
    );
  });

  private requestSequence = 0;

  load(): void {
    this.store.dispatch(BooksActions.loadRequested({
      requestId: ++this.requestSequence,
    }));
  }

  select(id: string | null): void {
    this.store.dispatch(BooksActions.selected({ id }));
  }

  onFilterInput(event: Event): void {
    const input = event.target as HTMLInputElement | null;

    if (input) {
      this.filterDraft.set(input.value);
    }
  }
}
~~~

### 11.1. Tách state dùng chung và draft của một view

- `allBooks/total/loadState/selectedBook` đến từ NgRx selectors; component **không tự set** những Signal này.
- `filterDraft` chỉ ảnh hưởng cách lọc đang render tại một view; không bắt buộc dispatch action khi gõ từng ký tự.
- `visibleBooks` là `computed` dẫn xuất, không lưu thêm một collection writable.
- Nút “Tải lại” phát command mỗi lần bấm, kể cả state hiện tại không đổi.

Đây là sự phối hợp Angular Signals và NgRx, không phải hai nguồn sự thật cho cùng dữ liệu.

### 11.2. Giới hạn request sequence trong ví dụ

`requestSequence` ở component minh họa request IDs cho **một producer**. Nếu có Header, route khác, websocket hoặc Effects cùng phát `loadRequested`, các producer có thể tạo **ID trùng nhau**.

Trong ứng dụng thật, sequence/UUID nên do **một facade/feature owner tập trung** tạo, hoặc dùng một chính sách tương quan khác. Không đặt nhiều counters độc lập rồi tin mỗi request ID là duy nhất toàn feature.

### 11.3. OnPush và read-only Signal

`selectSignal` giúp Angular template đọc dữ liệu reactive; `OnPush` phù hợp để giảm cập nhật ngoài phạm vi. Dù vậy, adapter không tự bảo đảm tối ưu render nếu component tạo filter/sort mảng rất lớn mỗi lần không cần thiết; giữ computed/selectors ổn định và đo lường.

## 12. Sơ đồ luồng dữ liệu

~~~mermaid
flowchart LR
  A[BooksPage] -->|dispatch loadRequested| B[Store Actions]
  B --> C[BooksEffects]
  C -->|HTTP GET| D[Backend]
  D -->|loadSucceeded/items| B
  B --> E[booksReducer]
  E --> F[booksAdapter.setAll]
  F --> G[ids + entities]
  E --> H[load / selectedBookId / renamingById]
  G --> I[Adapter selectors]
  H --> I
  I -->|selectSignal| A
~~~

**Một danh sách đúng thứ tự không tự xuất hiện do adapter biết HTTP.** Effect phát action sau response, reducer cập nhật state qua adapter, selector dẫn xuất view-model rồi component render.

### 12.1. Các bất biến cơ bản của pipeline

- Chỉ response GET có `requestId` hiện hành được chấp nhận.
- GET thành công (kể cả `[]`) chuyển `load` sang ready.
- GET lỗi giữ collection cũ theo policy demo, nhưng `load.kind=error`.
- `setAll` chỉ dùng khi API trả **snapshot đầy đủ**.
- `selectAllBooks` và `selectBookTotal` cùng đọc normalized collection.
- Bộ lọc local không sửa `ids/entities`.
- Rename thất bại không tự thay title bằng draft chưa được xác nhận.


## 13. Chọn đúng giữa `addOne`, `setOne`, `updateOne` và `upsertOne`

Bốn phương thức đều nhắc tới “ghi một entity”, nhưng **không hoán đổi tùy ý**.

Giả sử collection đã có:

~~~ts
const existing: Book = {
  id: 'b1',
  title: 'Angular căn bản',
  author: 'An',
  updatedAt: '2026-01-01T00:00:00Z',
};
~~~

### 13.1. `addOne`: thêm mới nếu ID chưa có

~~~ts
const next = booksAdapter.addOne(
  {
    id: 'b2',
    title: 'RxJS căn bản',
    author: 'Bình',
    updatedAt: '2026-01-02T00:00:00Z',
  },
  state,
);
~~~

Dùng khi sự kiện biểu diễn **một entity mới**. Nếu ID đã có, `addOne` không nhằm cập nhật bản cũ. Đừng dùng `addOne` để thay `title` của b1 đã tồn tại.

### 13.2. `setOne`: đặt toàn bộ entity theo ID

~~~ts
const next = booksAdapter.setOne(
  {
    id: 'b1',
    title: 'Angular nâng cao',
    author: 'An',
    updatedAt: '2026-02-01T00:00:00Z',
  },
  state,
);
~~~

`setOne` phù hợp khi backend trả **Book đầy đủ, authoritative** sau PATCH. Không đưa `{id,title}` thiếu `author/updatedAt` vào `setOne` rồi hy vọng các field cũ tự được giữ; cần chọn đúng semantics.

### 13.3. `updateOne`: patch entity đã tồn tại

~~~ts
import { Update } from '@ngrx/entity';

const patch: Update<Book> = {
  id: 'b1',
  changes: {
    title: 'Angular nâng cao',
  },
};

const next = booksAdapter.updateOne(
  patch,
  state,
);
~~~

`updateOne` cập nhật theo `changes` ở **mức object top-level**; các field khác được giữ. Nó không tự add một Book nếu ID chưa có. Với field object lồng nhau, cần tự tạo object con mới, không kỳ vọng deep merge.

### 13.4. `upsertOne`: thêm nếu chưa có, cập nhật nếu đã có

~~~ts
const next = booksAdapter.upsertOne(
  {
    id: 'b3',
    title: 'NgRx Store',
    author: 'Chi',
    updatedAt: '2026-03-01T00:00:00Z',
  },
  state,
);
~~~

`upsertOne` hữu ích khi nhận entity từ một event stream mà chưa biết ID có trong collection hay chưa. Với entity đã có, NgRx upsert mang semantics cập nhật field mức nông; **không phải deep merge** và **không tự giải quyết xung đột phiên bản**.

### 13.5. Bảng quyết định

| Tình huống | Nên cân nhắc | Điều cần tránh |
| --- | --- | --- |
| Tạo Book mới, server cấp ID | `addOne` | Ghi đè ID đã có |
| PATCH trả Book đầy đủ | `setOne` | Dùng partial object mà mất field |
| Chỉ biết title mới của ID có sẵn | `updateOne` | Mutate `entities[id].title` |
| Websocket gửi entity có thể mới/cũ | `upsertOne` | Coi upsert là conflict resolution |
| GET trả toàn bộ snapshot authoritative | `setAll` | Dùng với một trang |
| Logout/reset collection | `removeAll` cộng reset metadata | Giữ state phiên cũ |
| Server báo xóa Book | `removeOne` | Selected ID bị mồ côi |

### 13.6. Identity không phải dữ liệu để patch tùy tiện

Nếu ID thay đổi, đó là thay **khóa identity**, không chỉ một trường hiển thị. Adapter có hành vi xử lý cập nhật ID theo API cụ thể, nhưng domain thường nên coi ID là bất biến: thiết kế xóa ID cũ/thêm ID mới hoặc migration có chủ đích, rồi cập nhật mọi reference liên quan. Không lấy `updateOne({id:'old',changes:{id:'new'}})` làm cách đổi ID mặc định mà không kiểm thử toàn bộ quan hệ.

## 14. Nhóm phương thức cho nhiều entity

### 14.1. `addMany` không đồng nghĩa `upsertMany`

~~~ts
const next = booksAdapter.addMany(incomingBooks, state);
~~~

`addMany` thêm các ID chưa có. Nó không phải cách cập nhật các ID đã tồn tại từ server.

~~~ts
const next = booksAdapter.upsertMany(incomingBooks, state);
~~~

`upsertMany` thêm entity mới và cập nhật những entity đang có. Hữu ích cho delta feed, nhưng cần version/ordering policy nếu dữ liệu đến muộn.

### 14.2. `setMany` thay một tập entity, giữ phần còn lại

~~~ts
const next = booksAdapter.setMany(
  [fullBookB1, fullBookB2],
  state,
);
~~~

Đây là thao tác đặt bản đầy đủ của b1 và b2; các Book khác tiếp tục tồn tại. Không nhầm `setMany` với `setAll`.

### 14.3. `updateMany` patch nhiều ID

~~~ts
import { Update } from '@ngrx/entity';

const updates: Update<Book>[] = [
  { id: 'b1', changes: { title: 'Angular nâng cao' } },
  { id: 'b2', changes: { author: 'Bình Nguyễn' } },
];

const next = booksAdapter.updateMany(
  updates,
  state,
);
~~~

Adapter xử lý phép cập nhật cấu trúc bất biến. Nhưng nếu server batch PATCH có thành công từng phần, bạn chỉ nên dispatch action cập nhật các bản ghi **đã được xác nhận**, hoặc mô hình optimistic rollback tương ứng. `updateMany` của client **không phải giao dịch nguyên tử phía backend**.

### 14.4. Dữ liệu không hợp lệ không được tự hợp thức hóa

~~~ts
// Một API đôi khi trả cùng id nhiều lần hoặc id rỗng.
const badPayload = [
  { id: 'b1', title: 'A', author: 'An', updatedAt: '...' },
  { id: 'b1', title: 'B', author: 'Bình', updatedAt: '...' },
];
~~~

Đừng dùng adapter làm validator chất lượng dữ liệu. Hãy xác định chính sách ID trùng, field bắt buộc, dữ liệu phiên bản cũ và quyền truy cập trước khi đưa payload vào collection.

## 15. `setAll` chỉ đúng khi dữ liệu là snapshot toàn phần

Lỗi phổ biến:

~~~ts
// GET /api/books?page=1 chỉ trả 20 kết quả.
on(BooksActions.pageLoaded, (state, { items }) =>
  booksAdapter.setAll(items, state),
);
~~~

Nếu trước đó Store đã giữ b21..b40 từ trang 2, `setAll(page1)` xóa những entity không có trong page1.

### 15.1. Snapshot toàn phần

~~~text
GET /api/books/all
    -> Danh sách đầy đủ trong phạm vi feature
    -> setAll(items,state) có thể đúng.
~~~

### 15.2. Trang hoặc delta

~~~text
GET /api/books?page=2
    -> Chỉ một phần của collection
    -> upsertMany(items,state) có thể giữ entities đã tải.
    -> Lưu ID theo page/query key riêng để render đúng page 2.
~~~

Dùng `upsertMany` vẫn **không tự tạo page cache**: không biết `q/page/sort`, tổng record backend, TTL hay thời điểm request.

### 15.3. Query index cho UI phân trang

~~~ts
interface PageEntry {
  readonly ids: readonly string[];
  readonly totalFromServer: number;
  readonly fetchedAt: number;
}

interface BooksWithPages extends EntityState<Book> {
  readonly pages: Readonly<Record<string, PageEntry>>;
}
~~~

Một key nên bao gồm tham số ảnh hưởng dữ liệu: `query,category,page,pageSize,sort` và user/tenant scope nếu payload được cá nhân hóa. Selector lấy IDs đúng page rồi ghép qua `entities`.

### 15.4. `selectTotal` không bằng total từ server

Nếu Store có 40 entities đã tải mà backend báo 12.000 sách, `selectBookTotal` là **40**, không tự trở thành 12.000. Dùng `totalFromServer` ở response/query metadata khi UI cần “Trang 2 trên 12.000 kết quả”.

### 15.5. Kết quả tìm kiếm trống không xóa entity domain

GET `q='angular'` trả `[]` chỉ cho biết không có sản phẩm khớp query lúc ấy. Không suy từ đó rằng **không còn Book nào trong hệ thống** rồi gọi `removeAll` hoặc `setAll([])` trên shared collection.

## 16. `removeOne`, `removeMany`, `removeAll` và state đi kèm

~~~ts
const afterOne = booksAdapter.removeOne(
  'b1',
  state,
);

const afterMany = booksAdapter.removeMany(
  ['b1', 'b2'],
  state,
);

const afterAll = booksAdapter.removeAll(state);
~~~

Một action “Book đã xóa” thường cần dọn thêm:

~~~ts
on(BooksActions.removed, (state, { id }) => {
  const without = booksAdapter.removeOne(id, state);

  const { [id]: ignored, ...renamingById } =
    without.renamingById;

  return {
    ...without,
    renamingById,
    selectedBookId:
      without.selectedBookId === id
        ? null
        : without.selectedBookId,
  };
}),
~~~

**Adapter không biết** nên đóng dialog, bỏ selection hoặc xóa error state của một ID. Reducer phải nắm những transition đó.

### 16.1. Xóa collection không đồng nghĩa reset toàn feature

`removeAll` chỉ quản lý normalized collection. `load`, `selectedBookId`, `renamingById` và cache metadata cần được reset riêng tùy action. Khi logout/đổi user, trả toàn bộ `initialBooksState` có thể rõ ràng hơn.

### 16.2. Không xóa entity vì nó vắng mặt trong một query

Một Book không có trong trang kết quả hiện tại có thể chỉ vì bộ lọc hoặc phân trang. Chỉ gọi `removeOne` khi có sự kiện xác nhận domain entity đã bị xóa hoặc khi snapshot toàn phần xác nhận nó không còn trong phạm vi.

## 17. `mapOne` và `map`: biến đổi dựa trên entity hiện tại

Khi giá trị mới cần tính từ Book đang có, có thể dùng nhóm map của adapter:

~~~ts
const next = booksAdapter.mapOne(
  {
    id: 'b1',
    map: book => ({
      ...book,
      title: book.title.trim(),
    }),
  },
  state,
);
~~~

Biến đổi toàn collection:

~~~ts
const next = booksAdapter.map(
  book => ({
    ...book,
    title: book.title.trim(),
  }),
  state,
);
~~~

### 17.1. Khi nào dùng `mapOne` thay `updateOne`?

- `updateOne` khi đã có patch cố định: `{title:'Tên mới'}`.
- `mapOne` khi giá trị cần được tính từ entity hiện tại, nhưng hàm vẫn **thuần**.

Không HTTP, timer, dispatch hoặc mutation bên trong map function.

### 17.2. Không mutate Book cũ

~~~ts
// Sai: thay đổi object tham chiếu của state cũ.
booksAdapter.mapOne({
  id: 'b1',
  map: book => {
    (book as any).title = 'Tên mới';
    return book;
  },
}, state);
~~~

Hãy tạo object mới `{...book,title:'Tên mới'}`. `readonly` giảm rủi ro biên dịch nhưng không tự deep-freeze object runtime.

### 17.3. Map toàn bộ cần có lý do

Nếu chỉ sửa một Book, `mapOne` hoặc `updateOne` phù hợp hơn. `map` có thể tạo object mới cho nhiều entity, khiến selectors phải tính lại. Nếu thật sự đổi cả tập, đó là thao tác hợp lệ.

## 18. Sort comparer, thứ tự IDs và selector cho nhiều chế độ hiển thị

Cấu hình đã chọn:

~~~ts
sortComparer: (a, b) =>
  a.title.localeCompare(b.title) ||
  a.id.localeCompare(b.id)
~~~

`ids` được quản lý theo **title**, rồi theo ID để tie-break. `selectAllBooks` trả mảng theo `ids` này.

### 18.1. `setAll` không nhất thiết giữ thứ tự response

~~~ts
const withBooks = booksAdapter.setAll([
  {
    id: 'b2',
    title: 'RxJS',
    author: 'An',
    updatedAt: '2026-01-01',
  },
  {
    id: 'b1',
    title: 'Angular',
    author: 'Bình',
    updatedAt: '2026-01-01',
  },
], initialBooksState);
~~~

Với comparer trên, `ids` phản ánh `['b1','b2']`, không thứ tự đầu vào `['b2','b1']`.

### 18.2. Update trường sort có thể đổi vị trí

~~~ts
const next = booksAdapter.updateOne(
  {
    id: 'b2',
    changes: { title: 'A - RxJS' },
  },
  withBooks,
);
~~~

Sorted adapter duy trì thứ tự phù hợp comparer qua các phép cập nhật. Việc cập nhật/sort một collection lớn không phải mọi lúc O(1).

### 18.3. Khi nhiều màn hình cần cách sort khác nhau

Giữ adapter không sort (`sortComparer:false`), hoặc chấp nhận một thứ tự nền rồi tạo selector sort theo input view state:

~~~ts
import { createSelector } from '@ngrx/store';

export const selectSortedByAuthor = createSelector(
  selectAllBooks,
  books => [...books].sort((a, b) =>
    a.author.localeCompare(b.author) ||
    a.id.localeCompare(b.id),
  ),
);
~~~

Phải **clone array trước khi sort**. Không gọi `books.sort(...)` trực tiếp lên mảng do selector trả ra và làm thay đổi memoized data.

### 18.4. Dynamic sort/filter ở local component

Nếu chỉ một component có sort menu, `signal<'title'|'author'>` cục bộ và `computed` có thể đủ. Nếu nhiều route cần cùng sort mode, xem xét feature Store hoặc URL (khi cần deep link). Không nhét mọi UI interaction vào EntityState chỉ vì sử dụng NgRx.

## 19. Effects: GET latest-only và PATCH theo Book

EntityAdapter không HTTP, nên NgRx Effects chuyển yêu cầu sang outcome actions.

~~~ts
// books.api.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Book } from './books.models';

@Injectable({ providedIn: 'root' })
export class BooksApi {
  private readonly http = inject(HttpClient);

  loadAll() {
    return this.http.get<readonly Book[]>('/api/books');
  }

  rename(id: string, title: string) {
    return this.http.patch<Book>(
      '/api/books/' + encodeURIComponent(id),
      { title },
    );
  }
}
~~~

Trong demo, GET trả toàn bộ collection; PATCH trả Book đầy đủ được server xác nhận.

~~~ts
// books.effects.ts
import { Injectable, inject } from '@angular/core';
import {
  Actions,
  createEffect,
  ofType,
} from '@ngrx/effects';
import {
  catchError,
  map,
  mergeMap,
  of,
  switchMap,
} from 'rxjs';
import { BooksActions } from './books.actions';
import { BooksApi } from './books.api';

@Injectable()
export class BooksEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(BooksApi);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(BooksActions.loadRequested),

      // Yêu cầu GET mới nhất thắng.
      switchMap(({ requestId }) =>
        this.api.loadAll().pipe(
          map(items =>
            BooksActions.loadSucceeded({
              requestId,
              items,
              fetchedAt: Date.now(),
            }),
          ),
          catchError(() => of(
            BooksActions.loadFailed({
              requestId,
              message: 'Không tải được danh sách sách.',
            }),
          )),
        ),
      ),
    ),
  );

  readonly rename$ = createEffect(() =>
    this.actions$.pipe(
      ofType(BooksActions.renameRequested),

      // PATCH khác ID có thể song song trong demo.
      mergeMap(({ id, title }) =>
        this.api.rename(id, title).pipe(
          map(book =>
            BooksActions.renameSucceeded({ book }),
          ),
          catchError(() => of(
            BooksActions.renameFailed({
              id,
              message: 'Không lưu được tên sách.',
            }),
          )),
        ),
      ),
    ),
  );
}
~~~

### 19.1. `switchMap` cho GET, không mặc định cho lệnh ghi

GET A đang chạy, GET B mới đến: `switchMap` unsubscribe GET A. Request ID ở reducer là lớp guard kết quả bổ sung, không phải cơ chế hủy.

Với PATCH/POST có side effect, client cancel không bảo đảm server rollback. Không dùng `switchMap` mặc định cho giao dịch quan trọng.

### 19.2. `mergeMap` cho nhiều ID khác nhau, nhưng không tự chống trùng ID

`mergeMap` cho phép PATCH b1 và b2 độc lập. Tuy nhiên nếu component dispatch hai `renameRequested(b1)` khi request b1 đầu pending, **hai HTTP vẫn có thể được gửi**.

Reducer `renameRequested` trong mục 9 bỏ qua việc ghi trạng thái saving lần thứ hai, **nhưng Effect vẫn nhận action và có thể gọi API**. Đây là ranh giới quan trọng giữa **state guard** và **side-effect guard**.

Giải pháp thực tế gồm:

- Một facade nhận command, kiểm tra `renamingById[id]` và **không dispatch action thứ hai** nếu cùng ID đang saving.
- Effect/command service single-flight hoặc queue theo ID.
- Operation ID trên action + reducer guard outcome đến muộn.
- Server idempotency/versioning nếu cần bảo vệ giao dịch.

Ví dụ Effect ở đây **chưa triển khai khóa theo ID**, vì mục đích là tách vai trò adapter và HTTP. Không copy nguyên mẫu vào phần lưu dữ liệu nhạy cảm mà không bổ sung policy.

### 19.3. Hai PATCH cùng ID có thể về đảo thứ tự

~~~text
PATCH b1 title='A' gửi trước
PATCH b1 title='B' gửi sau
Response B về trước -> setOne b1='B'
Response A về sau   -> setOne b1='A' (có thể sai)
~~~

Adapter chỉ áp dụng entity nhận được; nó không biết response nào “mới hơn” về ý nghĩa nghiệp vụ. Chặn trùng, queue theo ID, operation ID và kiểm tra version server là các lớp cần thiết tùy contract.

### 19.4. Catch lỗi ở inner

`catchError` được đặt **trong mỗi HTTP inner** để sau một lần lỗi, outer Actions stream vẫn tiếp tục nhận yêu cầu mới. Không để một network error làm Effect hoàn tất.

### 19.5. Đồng hồ được đọc ở Effect, không trong reducer

`fetchedAt:Date.now()` là payload outcome, nên reducer không cần truy cập đồng hồ. Khi test Effect có thể mock clock; với test reducer chỉ truyền timestamp cố định và có kết quả deterministic.


## 20. Đăng ký Store/Effects trong ứng dụng Angular standalone

~~~ts
// app.config.ts
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore, provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

import { booksFeature } from './books.feature';
import { BooksEffects } from './books.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore(),
    provideState(booksFeature),
    provideEffects(BooksEffects),
  ],
};
~~~

Nếu ứng dụng đã có `provideStore()`, không đăng ký root Store thêm lần nữa. Feature có thể được đăng ký ở route/environment injector thay vì root khi lifetime không cần kéo dài cả app. Effects theo scope injector được provide, không tự kết thúc vì component phát action đã bị destroy.

### 20.1. Component destroy không phải reset feature

~~~text
BooksPage destroy:
  filterDraft Signal       -> mất theo component.
  selectSignal consumer    -> không còn được component dùng.
  Books feature ở root    -> ids/entities vẫn tồn tại.
  BooksEffects ở root     -> vẫn nghe actions trong cùng app.
~~~

Đây có thể là yêu cầu để Header/route khác dùng lại Books. Ngược lại, nếu Books chỉ dùng trong một modal, root Store lâu sống có thể là quá mức.

### 20.2. Giữ một nguồn sự thật cho entities

~~~ts
// Tránh khi component chỉ muốn đọc:
store.select(selectBookEntities).subscribe(entities => {
  localEntities.set(entities);
});
~~~

Nó tạo thêm một WritableSignal và một subscription phải dọn. Dùng `store.selectSignal(selectBookEntities)` làm read bridge. Nếu cần form draft đang sửa, đó là dữ liệu khác và phải có chính sách commit rõ.

### 20.3. Feature route và reuse

RouteReuseStrategy, lazy routes và environment injectors ảnh hưởng lifetime. Không coi navigation khỏi URL luôn nghĩa feature state/Effects lập tức bị hủy; kiểm thử lại trạng thái khi back/re-entry theo cấu hình thật.

## 21. Command facade để không gửi PATCH trùng một Book

Effect `mergeMap` trong mục 19 cho phép PATCH khác ID song song, nhưng không chặn hai PATCH cùng ID. Một facade hẹp giúp UI **không dispatch lần thứ hai khi còn saving**:

~~~ts
// books.commands.ts
import { Injectable, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { BooksActions } from './books.actions';
import {
  selectBookEntities,
  selectRenamingById,
} from './books.feature';

@Injectable({ providedIn: 'root' })
export class BooksCommands {
  private readonly store = inject(Store);

  private readonly entities = this.store.selectSignal(
    selectBookEntities,
  );

  private readonly renaming = this.store.selectSignal(
    selectRenamingById,
  );

  renameIfIdle(id: string, rawTitle: string): boolean {
    const title = rawTitle.trim();

    if (title.length === 0 || !this.entities()[id]) {
      return false;
    }

    if (this.renaming()[id]?.kind === 'saving') {
      return false;
    }

    this.store.dispatch(
      BooksActions.renameRequested({ id, title }),
    );

    return true;
  }
}
~~~

### 21.1. Reducer guard và side-effect guard là hai việc khác nhau

`renameRequested` trong reducer đã có guard: đang saving thì không ghi thêm state saving. Nhưng **Effect vẫn nhận action vừa dispatch**. Nếu caller bypass facade và dispatch hai lần, `mergeMap` có thể gửi hai HTTP.

Facade trả `false` cho command bị từ chối **trước khi dispatch**, nên user không phát event thừa. Trong app có nhiều nguồn dispatch, cần bảo vệ ở owner/Effect hoặc thay command API để không thể bypass.

### 21.2. Vì sao không dùng `exhaustMap` global?

~~~ts
// Nếu b1 đang lưu, b2 có thể bị bỏ dù độc lập.
actions$.pipe(
  ofType(BooksActions.renameRequested),
  exhaustMap(action =>
    api.rename(action.id, action.title),
  ),
);
~~~

`exhaustMap` áp dụng trên cả stream, không tự chia theo ID. Nếu nghiệp vụ muốn một PATCH mỗi Book nhưng cho các Book khác chạy song song, cần **single-flight/queue theo ID** hoặc facade có scope rõ.

### 21.3. Nếu nhiều producer cùng phát command

Một `operationId` theo lượt PATCH giúp reducer bỏ response không thuộc operation hiện hành:

~~~ts
type RenameOperation =
  | {
      kind: 'saving';
      operationId: number;
      submittedTitle: string;
    }
  | {
      kind: 'error';
      operationId: number;
      message: string;
    };

function canApplyRenameResponse(
  state: RenameOperation | undefined,
  operationId: number,
): boolean {
  return state?.kind === 'saving' &&
    state.operationId === operationId;
}
~~~

Đây là **phiên bản mở rộng cần sửa đồng bộ cả actions/reducer/effect**; trong demo gốc chưa có field `operationId`. Không chỉ thêm trường ở một nơi rồi tuyên bố đã giải quyết race.

### 21.4. Server vẫn cần bảo vệ ghi đồng thời

Một tab khác hoặc thiết bị khác có thể PATCH Book trong lúc facade local cho phép. Khi giá trị quan trọng, dùng version/ETag/optimistic concurrency hoặc idempotency theo hợp đồng server. EntityAdapter không phải transaction manager.

## 22. GET snapshot cũ và PATCH mới là xung đột ở tầng dữ liệu

~~~text
t0 GET /api/books bắt đầu: snapshot b1.title = 'Cũ'
t1 PATCH b1 hoàn tất: server xác nhận title = 'Mới'
t2 reducer setOne(b1='Mới')
t3 GET cũ trả snapshot b1='Cũ'
t4 reducer setAll(...) -> b1 bị ghi lùi
~~~

Adapter làm đúng thao tác cấu trúc, nhưng việc **cho phép response cũ ghi vào state** là lỗi ở policy.

### 22.1. Request ID của GET chưa đủ

`requestId` trong `loadSucceeded` chỉ phân biệt các lượt GET. Nó không biết PATCH vừa xác nhận entity revision mới hơn snapshot GET. Tùy nghiệp vụ, có thể:

- Dùng server revision/ETag kiểm tra phiên bản entity.
- Invalidating/reload có kiểm soát sau mutation.
- Giữ metadata mutation để không áp dụng stale snapshot.
- Tách query snapshot và normalized entity có source-of-truth rõ.

### 22.2. Hai GET query keys cũng có thể ghi lùi

~~~text
GET K1 trả b1 version 7 (đến sau)
GET K2 trả b1 version 8 (đến trước)
~~~

Cả hai có thể là result hợp lệ cho **hai keys khác nhau**. Request ID theo key không tự bảo vệ entity dictionary dùng chung. Muốn không ghi lùi cần revision đáng tin cậy hoặc reconciliation policy trước khi upsert.

### 22.3. Client hủy request không đồng nghĩa rollback server

`switchMap` có thể unsubscribe GET cũ, nhưng server có thể đã nhận nó. Với POST/PATCH/DELETE, client cancel không chứng minh side effect đã được hoàn tác. Không dùng việc subscription complete/unsubscribe làm “lưu thành công”.

### 22.4. Trạng thái GET không nằm trong adapter

`EntityState` chỉ có `ids/entities`; trạng thái `idle/loading/ready/error` là metadata riêng. GET `[]` thành công khác “chưa tải” hoặc “lỗi HTTP”. Discriminated union `BooksLoadState` giúp UI phân biệt.

## 23. Entity collection không tự là query cache HTTP

Dictionary `entities['b1']` không nói cho bạn:

- Đã tải `q=angular&page=2` hay chưa?
- API trả đúng IDs nào cho trang đó?
- Cache còn fresh tới khi nào?
- Cùng query đang có HTTP pending không?
- Mutation đổi title ảnh hưởng các bộ lọc nào?

Một query index riêng:

~~~ts
interface BooksQueryEntry {
  readonly ids: readonly string[];
  readonly totalFromServer: number;
  readonly fetchedAt: number;
}

interface BooksWithQueryCache extends EntityState<Book> {
  readonly queries: Readonly<Record<string, BooksQueryEntry>>;
}
~~~

### 23.1. Luồng xử lý một trang

~~~text
GET page2 thành công:
  1. booksAdapter.upsertMany(page2.items, state)
     -> hợp nhất những entities đã tải.
  2. queries[key(page2)] = {
       ids: page2.items.map(book => book.id),
       totalFromServer,
       fetchedAt
     }
     -> biết truy vấn nào đã tải và thứ tự riêng.
  3. Selector ghép query IDs với entities theo key.
~~~

Key có thể gồm query text, page, size, sort, filter, locale và user scope nếu response phụ thuộc chúng. `upsertMany` không tự tạo key hay TTL.

### 23.2. Kết quả rỗng vẫn là cache hit

GET trả `[]` thành công phải tạo entry `ids:[]` và `fetchedAt`. Đừng dùng `ids.length === 0` để suy “chưa tải”, vì cùng query sẽ bị gửi lại vô ích.

### 23.3. Mutation cần invalidation/reconciliation

Book đổi title có thể không còn khớp một bộ lọc hoặc thay thứ tự sort/page. Cập nhật `entities[b1]` không tự sửa các `queries[key].ids` từ server. Cần invalidation và refresh theo contract.

### 23.4. Không để state người dùng cũ lưu trong cache root

Khi logout/đổi tenant, xóa hoặc cô lập entity dictionary và các query indexes. Key có viewer scope vẫn chưa đủ nếu consumer khác có thể đọc các entity cũ. Backend là authority cho quyền dữ liệu.


## 24. Quan hệ giữa nhiều normalized collections

Một Book có thể lưu `authorId` thay vì nhúng toàn bộ tác giả vào từng Book.

~~~ts
interface BookRecord {
  readonly id: string;
  readonly title: string;
  readonly authorId: string;
}

interface Author {
  readonly id: string;
  readonly displayName: string;
}

const bookRecordsAdapter =
  createEntityAdapter<BookRecord>();

const authorsAdapter =
  createEntityAdapter<Author>();
~~~

Selector có thể ghép hai dictionaries:

~~~ts
const selectBookWithAuthor = createSelector(
  selectBookRecordEntities,
  selectAuthorEntities,
  (books, authors) => {
    const book = books['b1'];

    if (!book) {
      return undefined;
    }

    return {
      ...book,
      authorName:
        authors[book.authorId]?.displayName ?? 'Chưa rõ tác giả',
    };
  },
);
~~~

`selectBookRecordEntities`/`selectAuthorEntities` trong snippet là hai selectors được định nghĩa trong từng feature tương ứng. Khi Author đổi tên, một selector join có thể đọc tên mới mà không cần viết lại hàng trăm bản sao Author trong Books.

### 24.1. Adapter không phải cơ sở dữ liệu quan hệ

`EntityAdapter` không tự kiểm tra foreign key, không tự load Author chưa có và không cascade delete khi Author bị xóa. Reducer/Effect/domain layer vẫn cần quyết định entity mồ côi phải xử lý thế nào.

### 24.2. Denormalization đôi khi là chủ đích

Một hóa đơn cần giữ **tên sách tại thời điểm mua** dù catalog sau này đổi tên. Đây là dữ liệu snapshot lịch sử, không nhất thiết phải join tới tên hiện tại. Chuẩn hóa theo **ý nghĩa dữ liệu**, không theo khẩu hiệu “mọi object chỉ có một bản”.

## 25. Hiệu năng, memoization và memory

### 25.1. Lookup theo ID khác với chi phí update toàn collection

`entities[id]` giúp đọc theo ID hiệu quả. Nhưng update bất biến có thể phải tạo dictionary/mảng IDs mới, hoặc duy trì sort order. `selectAll` tạo array khi inputs đổi. Đừng suy mọi phép adapter đều O(1).

### 25.2. Không mutate kết quả selector

~~~ts
// Sai: sort trực tiếp có thể mutate array đã memoize.
const books = selectAllBooks(rootState);
books.sort((a, b) => a.title.localeCompare(b.title));
~~~

Nếu cần sort mới, tạo `[...books].sort(...)` trong selector/computed. Input của memoized selectors phụ thuộc vào reference equality; reducer mutation tại chỗ có thể khiến UI không nhận dữ liệu mới.

### 25.3. Không clone nhánh không đổi

~~~ts
// Anti-pattern: chỉ chọn ID mà vẫn clone entities.
return {
  ...state,
  entities: { ...state.entities },
  selectedBookId: 'b1',
};
~~~

Việc clone `entities` không cần thiết khiến những selectors đọc collection có thể tính lại. Giữ reference cũ nếu Book không đổi.

### 25.4. Entity cache không có eviction tự động

`upsertMany` qua hàng nghìn truy vấn có thể làm entities tăng mãi. Cần TTL/giới hạn entries, cleanup theo scope, reset khi logout và chọn được cái gì có thể xóa mà không làm consumer khác mất dữ liệu.

### 25.5. Entity state không thay kiểm tra quyền

NgRx Store chỉ là client snapshot; Book còn trong `entities` không chứng minh user hiện tại có quyền sửa/xóa. Backend phải kiểm tra và client cache cần clear khi user/tenant đổi. Không đưa dữ liệu bí mật vào actions/DevTools một cách tùy tiện.

## 26. Unit test adapter: CRUD, identity và sort

Mục tiêu test adapter không phải viết lại unit test của thư viện, mà là **xác minh adapter configuration và invariant của feature**.

### 26.1. Chuẩn bị dữ liệu

~~~ts
import { booksAdapter } from './books.adapter';
import { initialBooksState } from './books.initial-state';
import { Book } from './books.models';

const bookA: Book = {
  id: 'b1',
  title: 'Angular',
  author: 'An',
  updatedAt: '2026-01-01T00:00:00Z',
};

const bookZ: Book = {
  id: 'b2',
  title: 'Zulu',
  author: 'Bình',
  updatedAt: '2026-01-02T00:00:00Z',
};
~~~

### 26.2. `setAll` tạo đúng normalized structure và sort

~~~ts
it('setAll normalize và sort theo title', () => {
  const state = booksAdapter.setAll(
    [bookZ, bookA],
    initialBooksState,
  );

  const selectors = booksAdapter.getSelectors();

  expect(selectors.selectTotal(state)).toBe(2);
  expect(selectors.selectIds(state)).toEqual([
    'b1', 'b2',
  ]);

  expect(selectors.selectEntities(state)['b1'])
    .toEqual(bookA);

  expect(selectors.selectAll(state).map(book => book.id))
    .toEqual(['b1', 'b2']);

  // Metadata riêng vẫn còn khi dùng adapter.
  expect(state.load.kind).toBe('idle');
});
~~~

### 26.3. `addOne` không phải cập nhật ID đã có

~~~ts
it('addOne ID đã có không thay book cũ', () => {
  const start = booksAdapter.addOne(
    bookA,
    initialBooksState,
  );

  const result = booksAdapter.addOne(
    { ...bookA, title: 'Thay tên sai cách' },
    start,
  );

  expect(result.entities['b1']?.title).toBe('Angular');
  expect(result.ids).toEqual(['b1']);
});
~~~

### 26.4. `updateOne` giữ field khác và không mutate snapshot cũ

~~~ts
it('updateOne chỉ patch title của Book hiện có', () => {
  const start = booksAdapter.setAll(
    [bookA, bookZ],
    initialBooksState,
  );

  const before = start.entities['b1'];

  const updated = booksAdapter.updateOne(
    {
      id: 'b1',
      changes: { title: 'Angular nâng cao' },
    },
    start,
  );

  expect(updated.entities['b1']?.title)
    .toBe('Angular nâng cao');

  expect(updated.entities['b1']?.author)
    .toBe('An');

  expect(start.entities['b1']).toBe(before);
  expect(start.entities['b1']?.title).toBe('Angular');
  expect(updated.entities['b1']).not.toBe(before);
});
~~~

### 26.5. Sort đổi khi update title

~~~ts
it('sortComparer sắp lại IDs khi title thay đổi', () => {
  const start = booksAdapter.setAll(
    [bookA, bookZ],
    initialBooksState,
  );

  const updated = booksAdapter.updateOne(
    {
      id: 'b2',
      changes: { title: 'Aardvark' },
    },
    start,
  );

  const selectors = booksAdapter.getSelectors();

  expect(selectors.selectIds(updated))
    .toEqual(['b2', 'b1']);

  expect(selectors.selectIds(start))
    .toEqual(['b1', 'b2']);
});
~~~

### 26.6. `setOne` khác `updateOne` về payload

~~~ts
it('setOne thay Book đầy đủ được xác nhận', () => {
  const start = booksAdapter.addOne(
    bookA,
    initialBooksState,
  );

  const confirmed: Book = {
    id: 'b1',
    title: 'Angular nâng cao',
    author: 'Tác giả mới',
    updatedAt: '2026-02-01T00:00:00Z',
  };

  const result = booksAdapter.setOne(
    confirmed,
    start,
  );

  expect(result.entities['b1']).toEqual(confirmed);
  expect(start.entities['b1']).toEqual(bookA);
});
~~~

### 26.7. Delete giữ IDs và entities nhất quán

~~~ts
it('removeOne xóa cả ID và entity', () => {
  const start = booksAdapter.setAll(
    [bookA, bookZ],
    initialBooksState,
  );

  const result = booksAdapter.removeOne(
    'b1',
    start,
  );

  expect(result.ids).toEqual(['b2']);
  expect(result.entities['b1']).toBeUndefined();
  expect(result.entities['b2']).toEqual(bookZ);
  expect(start.entities['b1']).toEqual(bookA);
});
~~~

## 27. Test reducer: state machine và stale result

Đây là test cho **quy tắc business** mà adapter không biết.

### 27.1. GET cũ không được thay state mới

~~~ts
import { booksReducer } from './books.reducer';
import { BooksActions } from './books.actions';
import { initialBooksState } from './books.initial-state';

it('bỏ loadSucceeded của request đã lỗi thời', () => {
  const a = booksReducer(
    initialBooksState,
    BooksActions.loadRequested({
      requestId: 100,
    }),
  );

  const b = booksReducer(
    a,
    BooksActions.loadRequested({
      requestId: 101,
    }),
  );

  const late = booksReducer(
    b,
    BooksActions.loadSucceeded({
      requestId: 100,
      items: [bookA],
      fetchedAt: 1_000,
    }),
  );

  expect(late).toBe(b);
  expect(late.ids).toEqual([]);

  const accepted = booksReducer(
    late,
    BooksActions.loadSucceeded({
      requestId: 101,
      items: [bookZ],
      fetchedAt: 2_000,
    }),
  );

  expect(accepted.ids).toEqual(['b2']);
  expect(accepted.load).toEqual({
    kind: 'ready',
    fetchedAt: 2_000,
  });
});
~~~

### 27.2. GET thành công rỗng vẫn phải ready

~~~ts
it('GET trả [] là thành công rỗng, không phải idle', () => {
  const loading = booksReducer(
    initialBooksState,
    BooksActions.loadRequested({ requestId: 5 }),
  );

  const ready = booksReducer(
    loading,
    BooksActions.loadSucceeded({
      requestId: 5,
      items: [],
      fetchedAt: 5_000,
    }),
  );

  expect(ready.load.kind).toBe('ready');
  expect(ready.ids).toEqual([]);
});
~~~

### 27.3. Rename thành công chỉ khi có state saving

~~~ts
it('rename success cập nhật đúng Book và dọn saving', () => {
  const loaded = booksAdapter.setAll(
    [bookA],
    initialBooksState,
  );

  const saving = booksReducer(
    loaded,
    BooksActions.renameRequested({
      id: 'b1',
      title: 'Angular nâng cao',
    }),
  );

  expect(saving.renamingById['b1']?.kind)
    .toBe('saving');

  const confirmed: Book = {
    ...bookA,
    title: 'Angular nâng cao',
    updatedAt: '2026-02-01T00:00:00Z',
  };

  const done = booksReducer(
    saving,
    BooksActions.renameSucceeded({
      book: confirmed,
    }),
  );

  expect(done.entities['b1']).toEqual(confirmed);
  expect(done.renamingById['b1']).toBeUndefined();
  expect(saving.entities['b1']?.title).toBe('Angular');
});
~~~

### 27.4. Rename outcome đến sau khi xóa ID không sống lại

~~~ts
it('late rename không tái tạo entity đã xóa', () => {
  const loaded = booksAdapter.addOne(
    bookA,
    initialBooksState,
  );

  const saving = booksReducer(
    loaded,
    BooksActions.renameRequested({
      id: 'b1',
      title: 'Tên mới',
    }),
  );

  const removed = booksReducer(
    saving,
    BooksActions.removed({ id: 'b1' }),
  );

  const late = booksReducer(
    removed,
    BooksActions.renameSucceeded({
      book: {
        ...bookA,
        title: 'Tên mới',
      },
    }),
  );

  expect(late).toBe(removed);
  expect(late.entities['b1']).toBeUndefined();
});
~~~

Nếu không có guard trong reducer, `setOne` có thể thêm lại Book vừa bị xóa — một ví dụ điển hình về adapter hoạt động đúng kỹ thuật nhưng state transition sai nghiệp vụ.

### 27.5. Xóa sách đang chọn reset selection

~~~ts
it('remove selected Book chuyển selectedBookId về null', () => {
  const loaded = booksAdapter.setAll(
    [bookA, bookZ],
    initialBooksState,
  );

  const selected = booksReducer(
    loaded,
    BooksActions.selected({ id: 'b1' }),
  );

  const next = booksReducer(
    selected,
    BooksActions.removed({ id: 'b1' }),
  );

  expect(next.selectedBookId).toBeNull();
  expect(next.entities['b2']).toEqual(bookZ);
});
~~~


## 28. Kiểm thử Effects và HTTP với TestBed

Để test phép adapter, gọi reducer là đủ. Nhưng để chứng minh **GET cũ bị hủy** hoặc **PATCH chỉ gửi một lần**, cần kiểm tra số request và subscription bằng `HttpTestingController`.

### 28.1. Cấu hình NgRx Store, Effects và HTTP testing

~~~ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideState, provideStore, Store } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

import { booksFeature, selectBookEntities } from './books.feature';
import { BooksActions } from './books.actions';
import { BooksEffects } from './books.effects';
import { BooksCommands } from './books.commands';

function configureBooksTest() {
  TestBed.configureTestingModule({
    providers: [
      provideStore(),
      provideState(booksFeature),
      provideEffects(BooksEffects),
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  return {
    store: TestBed.inject(Store),
    http: TestBed.inject(HttpTestingController),
  };
}
~~~

Hàm setup cung cấp một NgRx feature thực và Effects thật, nhưng thay HTTP backend bằng testing controller.

### 28.2. GET B hủy GET A

~~~ts
it('GET latest-only hủy request A khi B bắt đầu', () => {
  const { store, http } = configureBooksTest();

  store.dispatch(
    BooksActions.loadRequested({ requestId: 1 }),
  );

  const requestA = http.expectOne(req =>
    req.method === 'GET' &&
    req.url === '/api/books',
  );

  store.dispatch(
    BooksActions.loadRequested({ requestId: 2 }),
  );

  expect(requestA.cancelled).toBe(true);

  const requestB = http.expectOne(req =>
    req.method === 'GET' &&
    req.url === '/api/books',
  );

  requestB.flush([
    {
      id: 'b2',
      title: 'RxJS',
      author: 'Bình',
      updatedAt: '2026-01-02T00:00:00Z',
    },
  ]);

  const entities = store.selectSignal(selectBookEntities);

  expect(entities()['b2']?.title).toBe('RxJS');

  http.verify({ ignoreCancelled: true });
});
~~~

`requestA.cancelled` chứng minh subscription HTTP client đã bị unsubscribe. Nó **không chứng minh server không nhận request** hay dừng xử lý ngay.

### 28.3. Error HTTP không kết thúc Effect

~~~ts
it('GET thất bại rồi request mới vẫn thành công', () => {
  const { store, http } = configureBooksTest();

  store.dispatch(
    BooksActions.loadRequested({ requestId: 10 }),
  );

  const first = http.expectOne('/api/books');

  first.flush('Unavailable', {
    status: 503,
    statusText: 'Service Unavailable',
  });

  const load = store.selectSignal(
    booksFeature.selectLoad,
  );

  expect(load().kind).toBe('error');

  store.dispatch(
    BooksActions.loadRequested({ requestId: 11 }),
  );

  const second = http.expectOne('/api/books');

  second.flush([
    {
      id: 'b1',
      title: 'Angular',
      author: 'An',
      updatedAt: '2026-01-01T00:00:00Z',
    },
  ]);

  expect(load().kind).toBe('ready');
  http.verify();
});
~~~

`catchError` được đặt trong inner GET của Effect, nên một request lỗi không giết outer Actions stream.

### 28.4. Facade từ chối PATCH trùng cùng ID nhưng không cản ID khác

~~~ts
it('một Book chỉ nhận một PATCH khi đang saving', () => {
  const { store, http } = configureBooksTest();

  // Tải trước hai Book bằng API mock.
  store.dispatch(
    BooksActions.loadRequested({ requestId: 1 }),
  );

  http.expectOne('/api/books').flush([
    {
      id: 'b1',
      title: 'Angular',
      author: 'An',
      updatedAt: '2026-01-01T00:00:00Z',
    },
    {
      id: 'b2',
      title: 'RxJS',
      author: 'Bình',
      updatedAt: '2026-01-02T00:00:00Z',
    },
  ]);

  const commands = TestBed.inject(BooksCommands);

  expect(commands.renameIfIdle('b1', 'Angular mới'))
    .toBe(true);

  const first = http.expectOne(req =>
    req.method === 'PATCH' &&
    req.url === '/api/books/b1',
  );

  expect(first.request.body)
    .toEqual({ title: 'Angular mới' });

  // Cùng ID đang saving -> không dispatch -> không GET/PATCH trùng.
  expect(commands.renameIfIdle('b1', 'Bị từ chối'))
    .toBe(false);

  http.expectNone('/api/books/b1');

  // ID khác vẫn được nhận song song.
  expect(commands.renameIfIdle('b2', 'RxJS mới'))
    .toBe(true);

  const second = http.expectOne('/api/books/b2');

  second.flush({
    id: 'b2',
    title: 'RxJS mới',
    author: 'Bình',
    updatedAt: '2026-02-02T00:00:00Z',
  });

  // b1 vẫn đang pending; b2 đã cập nhật.
  const entities = store.selectSignal(selectBookEntities);
  expect(entities()['b2']?.title).toBe('RxJS mới');
  expect(entities()['b1']?.title).toBe('Angular');

  first.flush({
    id: 'b1',
    title: 'Angular mới',
    author: 'An',
    updatedAt: '2026-02-01T00:00:00Z',
  });

  expect(entities()['b1']?.title).toBe('Angular mới');

  http.verify();
});
~~~

Test này phụ thuộc việc tất cả caller UI dùng `BooksCommands.renameIfIdle`. Nếu một nơi dispatch `renameRequested` trực tiếp, Effect `mergeMap` vẫn có thể gửi PATCH trùng. Đó là giới hạn đã nêu, không được giấu trong test.

### 28.5. HTTP trả lỗi PATCH không sửa title cũ

~~~ts
it('PATCH lỗi giữ Book đã xác nhận và báo lỗi theo ID', () => {
  const { store, http } = configureBooksTest();

  store.dispatch(
    BooksActions.loadRequested({ requestId: 1 }),
  );

  http.expectOne('/api/books').flush([
    {
      id: 'b1',
      title: 'Angular',
      author: 'An',
      updatedAt: '2026-01-01T00:00:00Z',
    },
  ]);

  const commands = TestBed.inject(BooksCommands);
  expect(commands.renameIfIdle('b1', 'Tên mới')).toBe(true);

  const patch = http.expectOne('/api/books/b1');

  patch.flush('Conflict', {
    status: 409,
    statusText: 'Conflict',
  });

  const entities = store.selectSignal(selectBookEntities);
  const renaming = store.selectSignal(
    booksFeature.selectRenamingById,
  );

  expect(entities()['b1']?.title).toBe('Angular');
  expect(renaming()['b1']?.kind).toBe('error');

  http.verify();
});
~~~

Đây là chính sách **không optimistic**: state nguồn chỉ cập nhật khi server trả thành công. Nếu muốn optimistic update/rollback, cần thêm test version và nhiều commands chồng lấn.

## 29. Những anti-pattern đặc trưng của NgRx Entity

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `setAll(page1)` trong shared collection phân trang | Mất entities của trang khác | `upsertMany` + query/page index |
| Lưu mảng `books[]` writable ngoài `ids/entities` | Hai nguồn dữ liệu lệch nhau | Dùng `getSelectors().selectAll` |
| Dùng `addOne` để sửa một ID đã tồn tại | Update không xảy ra như mong muốn | `setOne/updateOne/upsertOne` theo contract |
| Dùng `setOne` với response partial | Có thể mất field cũ | `updateOne` hoặc Book đầy đủ |
| Dùng `updateOne` cho ID chưa có | Không tạo entity mới | `addOne/upsertOne` |
| Coi `upsertOne` là deep merge | Nested object có thể bị thay mức nông | Explicit nested immutable merge |
| Tạo ID bằng index trong danh sách | ID thay đổi khi sort/filter | Stable ID từ domain/backend |
| Mutate `state.entities[id]` | Selector có thể không thấy đổi reference | Adapter helpers + immutable update |
| Sort trực tiếp array của `selectAll` | Mutate memoized result | Clone trước khi sort |
| Gắn `sortComparer` phụ thuộc đồng hồ | Reducer không deterministic | Comparer thuần, tie-break rõ |
| Coi `selectTotal` là total server | Sai khi phân trang | Metadata total từ API |
| Dùng một `loading` cho cả GET và PATCH | Race trạng thái | Load status + keyed operation state |
| Gửi hai PATCH cùng ID qua `mergeMap` | Race/out-of-order | Facade single-flight/queue per ID |
| Check saving trong reducer nhưng vẫn dispatch | Effect vẫn có thể gửi HTTP | Guard trước dispatch/ở Effect |
| Apply mọi `loadSucceeded` | GET cũ có thể đè mới | `requestId` guard + HTTP cancel policy |
| Apply rename response sau remove | Entity bị “hồi sinh” | Guard current operation/existence |
| GET snapshot cũ `setAll` sau PATCH mới | Ghi lùi entity | Revision/reconciliation policy |
| Coi adapter là query cache | Không có TTL/key/invalidation | Cache metadata riêng |
| Coi client unsubscribe là rollback | Sai với write side effect | Server idempotency/version |
| Chỉ `removeAll` khi logout | Metadata/user data khác còn | Reset whole feature/session cache |
| Adapter ở root cho modal ngắn hạn | Dữ liệu tồn tại lâu, khó reset | Scope owner theo feature |
| Thao tác map mutate entity cũ | Phá bất biến | Map trả object mới |
| Test chỉ số lượng Book cuối | Bỏ sót ID trùng, mutation và race | Test ids/entities/reference/HTTP |

## 30. Checklist thực thi đúng khả năng của EntityAdapter

1. **Có nhu cầu entity collection thật không?** Nhiều update theo ID, nhiều consumer hoặc state shared?
2. **Đã chọn stable `selectId` chưa?** Có thể trùng hoặc đổi ID không?
3. **`sortComparer` có thuần/deterministic không?** Có cần sort ở selector thay vì adapter?
4. **`getInitialState` có giữ đủ metadata feature không?**
5. **Endpoint GET trả toàn collection hay một page?** Chọn `setAll` hoặc `upsertMany` phù hợp.
6. **`addOne`/`setOne`/`updateOne`/`upsertOne` có đúng semantics không?**
7. **Update có field nested không?** Nếu có, merge bất biến ở đúng độ sâu.
8. **Có entity version/ETag khi nhiều nguồn cập nhật không?**
9. **Khi xóa Book, selected ID và operation state được dọn chưa?**
10. **Khi logout/đổi user, có clear entities và metadata liên quan không?**
11. **Selectors dùng `getSelectors(featureSelector)` đúng không?**
12. **`selectAll` có bị mutate trong UI không?**
13. **`selectTotal` có đang bị hiểu nhầm thành total server không?**
14. **Các derived values có dùng selector/computed thay vì nguồn writable thứ hai không?**
15. **Reducer có hoàn toàn thuần, không HTTP/Date.now/random không?**
16. **Kết quả GET đến muộn có bị bỏ đúng request ID không?**
17. **GET mới có cần hủy GET cũ không?** `switchMap` đúng scope?
18. **PATCH/DELETE có policy per-ID, queue hoặc idempotency không?**
19. **Check saving ở reducer có đi kèm guard side effect không?**
20. **GET snapshot cũ có thể đè entity mới hơn không?**
21. **Entity dictionary có cần query/page indexes, TTL và invalidation không?**
22. **Một item thiếu trong query có thực sự bị xóa khỏi domain không?**
23. **Có test sort, ID, CRUD, immutable snapshots và no-op không?**
24. **Có test lỗi, retry, stale response và cancellation không?**
25. **Có test hai ID PATCH độc lập và cùng ID bị từ chối không?**
26. **Feature Store/Effects sống đúng vòng đời cần thiết không?**
27. **Có giới hạn tăng bộ nhớ hoặc chính sách eviction không?**
28. **Backend vẫn xác thực quyền/version khi client đã cache chứ?**

## 31. Bài tập tự luyện

**Bài 1 — Chuẩn hóa.** Chuyển mảng ba Book có ID b1, b2, b3 thành mô hình `ids/entities`. Giải thích vì sao không nên lưu thêm một mảng `books` writable độc lập.

**Bài 2 — Chọn helper.** Với b1 đã có, lần lượt có event thêm b2 mới, PATCH chỉ gửi `{title}`, GET trả Book b1 đầy đủ, websocket nhận một Book có thể mới/cũ, và server báo xóa b1. Chọn phương thức adapter cho từng event.

**Bài 3 — Không có Book.** Gọi `updateOne({id:'unknown',changes:{title:'X'}},state)` với ID chưa tồn tại. Bạn kỳ vọng gì? Nếu phải tạo entity mới, nên thay policy thế nào?

**Bài 4 — ID ổn định.** Dùng array index làm `selectId` có thể gây lỗi gì khi user đổi sort hoặc filter? Đề xuất stable key.

**Bài 5 — Sort.** Adapter sort theo title, state có b1.title='Angular' và b2.title='Zulu'. Update b2 thành 'Aardvark'. Viết test kỳ vọng thứ tự `ids` mới và xác minh state trước không mutate.

**Bài 6 — Partial vs full.** Backend PATCH trả `{title:'Tên mới'}` thay vì Book đầy đủ. Vì sao dùng `setOne` không phù hợp? Viết cách cập nhật giữ `author/updatedAt`.

**Bài 7 — Phân trang.** Page 1 và page 2 mỗi trang 20 Book. Reducer đang `setAll` mỗi lần pageLoaded. Phân tích lỗi và thiết kế `upsertMany` cùng query index theo page.

**Bài 8 — Tổng số sách.** Backend trả tổng 1200, Store mới tải 40 entities. `selectTotal` là bao nhiêu? UI hiển thị “Tổng 1200” lấy từ đâu?

**Bài 9 — Selection.** Book b1 đang được chọn và có PATCH pending. Server xác nhận xóa b1. Reducer cần cập nhật những field nào ngoài `entities/ids`?

**Bài 10 — GET A/B.** GET A bắt đầu, GET B thay A, response A đến muộn. Phân biệt `switchMap` unsubscribe với reducer `requestId` guard. Viết test cho cả hai.

**Bài 11 — PATCH trùng ID.** Hai action `renameRequested(b1)` được dispatch ngay nhau. Tại sao reducer guard saving chưa đủ để giảm HTTP? Thiết kế facade trả accepted/rejected.

**Bài 12 — PATCH khác ID.** b1 và b2 cùng rename pending; b2 xong trước. Dùng một `exhaustMap` global có hợp lý không? Vì sao keyed policy tốt hơn?

**Bài 13 — Conflict.** GET snapshot cũ về sau PATCH thành công, b1 bị ghi lùi title. Adapter có lỗi không? Đề xuất một cách dùng server revision hoặc reconciliation.

**Bài 14 — Cache và adapter.** User mở `q=rxjs&page=2` rồi back tới page 1. Đã có `entities` của hai trang. Vì sao vẫn cần cache query IDs/fetchedAt để biết có thể bỏ GET hay không?

**Bài 15 — Reducer tests.** Viết test cho `addOne` duplicate ID, `updateOne` immutable, `setAll` sort, `removeOne` giữ invariant và `renameSucceeded` không hồi sinh entity sau remove.

**Bài 16 — Relations.** Book chứa Author object giống nhau trong 200 Book. Khi Author đổi tên, bạn nên normalize hay giữ snapshot? Nêu trường hợp cả hai cách đều đúng.

**Bài 17 — UI state.** Ô nhập filter và modal chỉnh title chỉ nằm trong BooksPage. Có cần dispatch từng phím gõ vào NgRx không? Đặt draft ở đâu và commit khi nào?

**Bài 18 — Lỗi nghiệp vụ.** PATCH b1 trả 409. Mô tả state mới nếu UI dùng non-optimistic update. Làm sao để hiển thị lỗi mà không đổi Book đã xác nhận?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. `ids=['b1','b2','b3']`, dictionary theo ID. Mảng writable thứ hai dễ lệch nguồn.
2. Thêm b2: `addOne`; patch title: `updateOne`; Book đầy đủ b1: `setOne`; server event có thể mới/cũ: `upsertOne`; delete b1: `removeOne`.
3. `updateOne` không tạo entity mới. Cần payload Book đầy đủ và `addOne`/`upsertOne` tùy contract.
4. Index đổi khi sort/filter, phá identity component và lookup. Dùng ID từ backend hoặc khóa domain ổn định.
5. Sau update, IDs là `['b2','b1']` theo comparer. Snapshot trước còn `['b1','b2']`.
6. Dùng `updateOne` với `changes:{title}`; `setOne` cần Book đầy đủ nếu muốn giữ mọi field.
7. `setAll` xóa entities từ trang trước. Dùng `upsertMany` và page-index `queries[key].ids`, metadata total/fetchedAt.
8. `selectTotal=40`; tổng 1200 đến từ metadata API, không từ adapter.
9. Xóa b1 trong `ids/entities`, `selectedBookId=null` và dọn `renamingById['b1']`; guard response PATCH muộn.
10. `switchMap` hủy subscription GET A khi B tới; requestId guard bỏ kết quả không hiệu lực nếu vẫn được dispatch. Hai bài test khác nhau.
11. Effect vẫn nghe action ngay cả khi reducer không đổi saving. Guard ở facade/Effect **trước HTTP**, hoặc dùng keyed single-flight.
12. `exhaustMap` global có thể bỏ b2 dù khác ID. Phối hợp concurrency theo ID và policy chặn trùng.
13. Adapter không có lỗi: nó áp dụng payload nhận được. Cần revision/ETag hoặc invalidation/reconciliation.
14. Entity dictionary không biết page/query nào đã tải hoặc TTL; cần query index/status.
15. Test không mutate snapshot, đúng sorted IDs, duplicate add no-op, delete sạch cả ID/entity và stale rename không phục hồi Book.
16. Catalog Book + Author nên normalize/join để đổi Author một nơi; invoice lịch sử có thể phải giữ snapshot tên lúc mua.
17. Giữ draft trong Signal/FormControl, chỉ dispatch command mang snapshot khi user bấm Lưu.
18. Giữ `entities[b1]` cũ, đặt `renamingById['b1']={kind:'error',message}`; retry cần có quy tắc conflict/backend version phù hợp.

</details>

## Ghi nhớ

- **NgRx EntityAdapter chuẩn hóa collection qua `ids` và `entities`**, giúp thao tác CRUD bất biến và sinh selectors, không thay thế reducer/Effect/domain policy.
- **Chọn đúng helper:** `add` cho mới, `set` cho bản đầy đủ, `update` cho patch, `upsert` cho có thể mới/cũ, `remove` cho xóa đã xác nhận, `setAll` chỉ cho snapshot toàn phần.
- **Stable ID và sort comparer thuần** quan trọng cho identity, thứ tự và tính deterministic; không mutate IDs, entities hoặc kết quả selectors.
- **`getSelectors` cung cấp ids/entities/all/total**; total là số entity hiện có trong Store, không tự là tổng từ backend.
- **State metadata vẫn phải tự mô hình:** loading/error/selectedId/renamingById, query-page cache và TTL không phải built-in của EntityAdapter.
- **NgRx reducer phải thuần và bất biến**, Effect mới gọi HTTP; `switchMap` hủy GET lỗi thời, còn lệnh ghi cần policy riêng theo ID.
- **Guard state không đồng nghĩa guard side effect.** Nếu đã dispatch action, Effect có thể vẫn gửi HTTP dù reducer bỏ qua state change.
- **Adapter không giải quyết out-of-order response.** GET snapshot, PATCH, websocket và nhiều query keys cần request ID, version hoặc reconciliation phù hợp.
- **Giữ state đúng owner/lifetime** và không đưa mọi UI draft vào Store; backend vẫn chịu trách nhiệm bảo vệ quyền và tính nhất quán.
- **Kiểm thử đúng từng tầng:** adapter cấu trúc, reducer transition, selectors memoization, Effects số request/hủy HTTP và component đọc state.

Khi dùng đúng phạm vi, NgRx Entity giúp phần quản lý danh sách theo ID gọn, có cấu trúc và dễ kiểm thử hơn. Giá trị lớn nhất không phải loại bỏ mọi vòng lặp hoặc mọi HTTP request, mà là **giữ một normalized entity collection nhất quán**, trong khi Angular Signals, RxJS, NgRx Reducers và Effects tiếp tục xử lý đúng vai trò của từng dòng sự kiện, vòng đời và kết quả nghiệp vụ.
