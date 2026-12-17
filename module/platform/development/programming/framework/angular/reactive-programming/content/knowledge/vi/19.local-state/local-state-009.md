# Đưa logic phức tạp vào hàm chuyển trạng thái thuần

Trong một component Angular nhỏ, câu lệnh `selectedId.set(id)` hoặc `isOpen.set(true)` thường là đủ. Nhưng khi một màn hình có **nhiều loại hành động, trạng thái phụ thuộc và request bất đồng bộ**, các cập nhật rải rác có thể làm mất bất biến: màn hình báo `loaded` nhưng còn lỗi cũ, khóa học được chọn đã bị xóa, hoặc phản hồi từ request trước ghi đè kết quả tìm kiếm mới.

Giải pháp là tách phần quyết định **“trạng thái tiếp theo phải là gì?”** thành một **hàm chuyển trạng thái thuần** (*pure state transition function*). Hàm nhận **trạng thái trước** cùng **hành động**, trả về **trạng thái sau**, không thực hiện HTTP, không sửa object đầu vào và không thay đổi Signal khác. Component, service hoặc NgRx Effect chỉ làm nhiệm vụ **đưa hành động vào** và **thực hiện side effect ở bên ngoài**.

Bài thuộc chương **Trạng thái cục bộ** của module **ANGULAR_REACTIVE_PROGRAMMING**. Phạm vi module là tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Chúng ta sẽ dùng một trang quản lý khóa học làm ví dụ xuyên suốt: tìm kiếm danh sách, chọn một mục, xử lý loading/error, bỏ mục khỏi danh sách cục bộ và bỏ qua phản hồi quá hạn.

Sau bài học, bạn có thể:

1. Phân biệt **state**, **action**, **transition**, **derived state** và **side effect**.
2. Viết hàm `transition(previous, action) => next` thuần và có kiểu TypeScript chặt chẽ.
3. Duy trì bất biến khi một hành động thay đổi đồng thời nhiều trường.
4. Không mutate object/array cũ và dùng `signal.update` để áp dụng kết quả.
5. Đặt HTTP, ID request và cancellation ở bên ngoài hàm thuần.
6. Bỏ qua response cũ, giữ lựa chọn hợp lệ, phân biệt lỗi tải với kết quả rỗng.
7. Kiểm thử từng chuyển đổi độc lập, chuỗi hành động và vòng đời HTTP.
8. Biết khi nào mô hình này hữu ích và khi nào một `signal`/`computed` đơn giản là đủ.

## 1. Vấn đề của các cập nhật trạng thái rải rác

Giả sử component có bốn Signal:

```ts
import { signal } from '@angular/core';

const courses = signal<readonly Course[]>([]);
const selectedId = signal<string | null>(null);
const loading = signal(false);
const errorMessage = signal<string | null>(null);
```

Khi API trả dữ liệu, developer có thể viết:

```ts
this.courses.set(response);
this.loading.set(false);
this.errorMessage.set(null);
```

Sau đó, một nhánh khác xóa khóa học:

```ts
this.courses.update(items => items.filter(item => item.id !== deletedId));
```

Nếu `deletedId` là khóa học đang chọn, **`selectedId` vẫn giữ ID không tồn tại**. Một nhánh lỗi API có thể chỉ cập nhật `errorMessage` nhưng quên đặt `loading = false`. Một hàm refresh có thể đặt `courses = []` dù muốn giữ kết quả cũ trong lúc tải.

Đây không phải lỗi riêng của Signals. Bất kỳ kiểu quản lý state nào cũng có thể gặp vấn đề khi **các quy tắc chuyển đổi phân tán ở nhiều callback**.

**Dấu hiệu logic đã phức tạp:**

- Một hành động cần cập nhật **nhiều trường có quan hệ**.
- Có nhiều nhánh `success`, `error`, `cancel`, `reset` hoặc `retry`.
- Có danh sách hợp lệ và ID đang chọn cần tự điều chỉnh.
- Cần chống **response cũ** từ request bất đồng bộ.
- Có nhiều command cùng thay đổi một state.
- Cần kiểm thử mọi tổ hợp nhưng hiện phải dựng cả component/HTTP mới kiểm tra được.

Khi đó, hãy cân nhắc **một state object có cấu trúc** và **một hàm thuần** chịu trách nhiệm tạo state kế tiếp.

## 2. Mô hình: State + Action → Transition → State

```mermaid
flowchart LR
    UI["UI / Form / User event"] --> A["Action có kiểu rõ ràng"]
    API["HTTP result / error"] --> A
    A --> T["transition(previous, action)"]
    S["State hiện tại"] --> T
    T --> N["State mới"]
    N --> V["Signal / Store"]
    V --> C["computed / selector / template"]
```

Một công thức tổng quát:

\[
S_{n+1} = T(S_n, A_n)
\]

Trong đó:

- \(S_n\): snapshot trạng thái trước.
- \(A_n\): một hành động đã xảy ra, có payload cần thiết.
- \(T\): **hàm chuyển trạng thái thuần**.
- \(S_{n+1}\): snapshot mới.

Ví dụ:

```ts
type CounterAction =
  | { readonly type: 'increment' }
  | { readonly type: 'decrement' }
  | { readonly type: 'reset' };

function transitionCount(
  previous: number,
  action: CounterAction,
): number {
  switch (action.type) {
    case 'increment':
      return previous + 1;
    case 'decrement':
      return previous - 1;
    case 'reset':
      return 0;
  }
}
```

Hàm trên không biết Angular, không cần DI, không truy cập `HttpClient` và không gọi `set()`. Với cùng `previous` và `action`, nó trả cùng kết quả. Vì thế có thể kiểm thử ngay bằng Jasmine/Vitest hoặc một bộ test TypeScript thuần.

### Phân biệt năm khái niệm

| Thành phần | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **State** | Hiện giờ dữ liệu là gì? | `courses`, `selectedId`, `status` |
| **Action** | Điều gì đã xảy ra? | `searchStarted`, `searchSucceeded` |
| **Transition** | Từ state + action phải ra state nào? | `reduceCatalog(previous, action)` |
| **Derived state** | Tính gì từ state hiện tại? | `selectedCourse = computed(...)` |
| **Side effect** | Phải tương tác với thế giới bên ngoài thế nào? | HTTP, router, logging, storage |

Điểm quan trọng: **hàm transition không gửi command ra mạng**. Nó chỉ diễn giải một action đã được đưa vào. Ngược lại, `computed` không nên trở thành nơi cập nhật state hoặc gửi HTTP.

## 3. “Thuần” nghĩa là gì trong thực tế?

Một hàm thuần có hai đặc điểm:

1. **Kết quả xác định bởi tham số:** cùng đầu vào phải cho cùng kết quả.
2. **Không có side effect quan sát được:** không sửa tham số, biến bên ngoài, DOM, Signal, Store, storage, không khởi động HTTP hay timer.

Ví dụ đúng:

```ts
interface Item {
  readonly id: string;
  readonly title: string;
}

function removeItem(
  previous: readonly Item[],
  id: string,
): readonly Item[] {
  return previous.filter(item => item.id !== id);
}
```

Ví dụ sai:

```ts
// KHÔNG THUẦN: mutate chính mảng được truyền vào.
function removeItemMutating(items: Item[], id: string): Item[] {
  const index = items.findIndex(item => item.id === id);

  if (index >= 0) {
    items.splice(index, 1);
  }
  return items;
}
```

Ví dụ sai khác:

```ts
// KHÔNG THUẦN: kết quả phụ thuộc đồng hồ và có side effect.
function markSaved(previous: SaveState): SaveState {
  console.log('Đã lưu');
  return {
    ...previous,
    savedAt: Date.now(),
  };
}
```

Cách sửa: **tạo timestamp bên ngoài**, truyền vào action như dữ liệu:

```ts
interface SaveState {
  readonly savedAt: number | null;
}

type SaveAction = {
  readonly type: 'saved';
  readonly at: number;
};

function transitionSaved(
  previous: SaveState,
  action: SaveAction,
): SaveState {
  return { ...previous, savedAt: action.at };
}

// Lớp điều phối:
const action: SaveAction = { type: 'saved', at: Date.now() };
const next = transitionSaved(previous, action);
```

`Date.now()` vẫn tồn tại trong ứng dụng — nhưng **ở ranh giới tạo action**, không nằm trong quy tắc chuyển đổi. Nhờ đó unit test có thể truyền `at: 1000` và nhận kết quả đúng 100% mà không phải mock đồng hồ.

### Bảng kiểm tính thuần

| Hành vi trong hàm chuyển trạng thái | Có hợp lệ? | Lý do |
| --- | --- | --- |
| `return { ...previous, status: 'loaded' }` | Có | Tạo snapshot mới |
| `previous.items.filter(...)` | Có | Trả array mới, không mutate array cũ |
| `previous.items.push(item)` | Không | Sửa state đầu vào |
| `this.http.get(...).subscribe()` | Không | Side effect và phụ thuộc ngoài |
| `Math.random()` / `Date.now()` | Không | Kết quả không còn chỉ phụ thuộc tham số |
| `some`, `find`, `map`, `every` | Có | Phép đọc/biến đổi thuần nếu callback thuần |
| `signal.set(...)` | Không | Thay đổi state ngoài hàm |
| Ném lỗi có kiểm soát cho action không hợp lệ | Tùy hợp đồng | Không làm thay đổi state nhưng cần quyết định xử lý rõ ràng |

## 4. Thiết kế State như một snapshot nhất quán

Ví dụ xuyên suốt: một trang tìm và chọn khóa học. Mỗi request có ID do lớp điều phối cấp.

```ts
export interface Course {
  readonly id: string;
  readonly title: string;
}

export type LoadStatus =
  | 'idle'
  | 'loading'
  | 'loaded'
  | 'error';

export interface CatalogState {
  readonly query: string;
  readonly courses: readonly Course[];
  readonly selectedId: string | null;
  readonly status: LoadStatus;
  readonly errorMessage: string | null;
  readonly pendingRequestId: number | null;
}

export const initialCatalogState: CatalogState = {
  query: '',
  courses: [],
  selectedId: null,
  status: 'idle',
  errorMessage: null,
  pendingRequestId: null,
};
```

Ý nghĩa mỗi trường:

- `query`: từ khóa mà lượt tìm hiện tại đang đại diện.
- `courses`: **snapshot kết quả gần nhất đã nhận thành công**. Có thể giữ danh sách cũ khi đang loading hoặc khi request mới lỗi.
- `selectedId`: khóa học được chọn, hoặc `null` nếu chưa/chẳng còn lựa chọn.
- `status`: trạng thái **thao tác tải danh sách**, không phải tín hiệu HTTP terminal.
- `errorMessage`: thông điệp cho UI khi tải lỗi; không chứa stack trace hoặc dữ liệu nhạy cảm.
- `pendingRequestId`: ID lượt tải đang chờ, dùng để nhận diện response hiện hành.

### Bất biến của state

Chúng ta chọn các bất biến sau:

1. `selectedId` phải là `null` **hoặc** thuộc một khóa học trong `courses`.
2. `status === 'loading'` khi và chỉ khi `pendingRequestId !== null`.
3. `status === 'error'` thì `errorMessage` là một chuỗi thông báo; các trạng thái khác có `errorMessage === null`.
4. Khi một response mang `requestId` không khớp `pendingRequestId`, không thay đổi state.
5. Khi API tải thành công với danh sách rỗng, `courses=[]` và `selectedId=null`.
6. Khi API lỗi, **giữ snapshot courses cũ** (chính sách được chọn cho ví dụ) và hiển thị lỗi riêng.

Bất biến là **hợp đồng của ví dụ**, không phải quy tắc bắt buộc cho mọi ứng dụng. Một màn hình có thể cho phép `selectedId=null` dù danh sách không rỗng; một màn hình khác luôn chọn mặc định mục đầu. Ở đây, ta cho phép null nếu người dùng chủ động bỏ lựa chọn, nhưng khi danh sách đổi và mục cũ mất thì chọn mục đầu còn lại.

### Khi nào nên gộp state thành một object?

Nếu các trường có quy tắc liên kết, một `CatalogState` duy nhất giúp việc áp dụng action tạo snapshot **nhất quán**. Tuy nhiên, không phải mọi giá trị UI đều phải đưa vào một object lớn. `hoveredId`, `isTooltipOpen` hoặc trạng thái animation thuần trình bày có thể ở Signal riêng nếu không tham gia bất biến chung.

## 5. Định nghĩa Action bằng discriminated union

Tên action nên mô tả **một sự kiện đã xảy ra hoặc một ý định rõ ràng**, không phải các method tùy ý sửa trường.

```ts
export type CatalogAction =
  | { readonly type: 'searchCleared' }
  | {
      readonly type: 'searchStarted';
      readonly query: string;
      readonly requestId: number;
    }
  | {
      readonly type: 'searchSucceeded';
      readonly requestId: number;
      readonly courses: readonly Course[];
    }
  | {
      readonly type: 'searchFailed';
      readonly requestId: number;
      readonly message: string;
    }
  | { readonly type: 'courseSelected'; readonly id: string | null }
  | { readonly type: 'courseRemovedLocally'; readonly id: string }
  | { readonly type: 'reset' };
```

`type` là **discriminant**, cho phép TypeScript suy ra đúng payload trong từng nhánh `switch`.

| Action | Ý nghĩa | Payload |
| --- | --- | --- |
| `searchCleared` | Người dùng xóa từ khóa; màn hình về trạng thái trống | Không |
| `searchStarted` | Bắt đầu một lượt tìm có ID cụ thể | `query`, `requestId` |
| `searchSucceeded` | Lượt tìm đã nhận kết quả | `requestId`, `courses` |
| `searchFailed` | Lượt tìm thất bại | `requestId`, `message` |
| `courseSelected` | Người dùng đổi lựa chọn hiện tại | `id` hoặc `null` |
| `courseRemovedLocally` | Ẩn/xóa mục khỏi **snapshot cục bộ** | `id` |
| `reset` | Đưa local state về mặc định | Không |

**Lưu ý về `courseRemovedLocally`:** đây là thao tác trên danh sách *hiển thị ở client*, **không** có nghĩa đã xóa khỏi backend. Nếu sản phẩm thực sự xóa khóa học trên máy chủ, cần một lệnh `HttpClient.delete(...)`, action thành công/thất bại và chính sách tải lại thích hợp. Không đặt lệnh DELETE vào hàm transition.

### Đừng cấp `requestId` bên trong transition

```ts
// SAI nếu đặt trong hàm thuần:
const requestId = ++globalRequestCounter;
```

`requestId` phải được tạo ở **lớp điều phối bất đồng bộ**, rồi đi vào action. Reducer chỉ so sánh ID; nó không biết request thực sự đã được gửi hay chưa.

## 6. Tách quy tắc con thành một hàm thuần nhỏ

Sau khi kết quả HTTP thay đổi danh sách, mục đang chọn có thể không còn tồn tại. Ta cần quy tắc chọn lại:

```ts
function chooseValidId(
  courses: readonly Course[],
  previousId: string | null,
): string | null {
  if (
    previousId !== null &&
    courses.some(course => course.id === previousId)
  ) {
    return previousId;
  }

  return courses[0]?.id ?? null;
}
```

Quy tắc:

- Nếu ID cũ vẫn có trong danh sách mới → giữ ID đó.
- Nếu mất ID cũ → chọn phần tử đầu, nếu có.
- Nếu danh sách rỗng → `null`.

Hàm không ghi Signal, không tự tra API và không cần biết component đang được render. Tách thành hàm con thuần giúp nhiều action cùng sử dụng một bất biến thay vì viết lặp trong nhiều nhánh.

**Điều kiện dữ liệu:** các khóa học có `id` duy nhất trong cùng danh sách. Nếu API có ID trùng, phải kiểm soát ở ranh giới dữ liệu; không dùng index làm định danh lâu dài cho một danh sách có thể sắp xếp/xóa.

## 7. Viết hàm chuyển trạng thái đầy đủ

Dưới đây là hàm trung tâm của bài. Nó nhận một `CatalogState` và một `CatalogAction`, rồi trả state mới. Toàn bộ code có thể đặt trong file `catalog-state.ts` của một dự án thực tế.

```ts
export function reduceCatalog(
  previous: CatalogState,
  action: CatalogAction,
): CatalogState {
  switch (action.type) {
    case 'searchCleared':
    case 'reset':
      return initialCatalogState;

    case 'searchStarted': {
      const query = action.query.trim();

      // Không tạo trạng thái "loading" với truy vấn rỗng.
      if (!query) {
        return initialCatalogState;
      }

      return {
        ...previous,
        query,
        status: 'loading',
        errorMessage: null,
        pendingRequestId: action.requestId,
        // Giữ courses/selection cũ trong lúc tải.
      };
    }

    case 'searchSucceeded': {
      if (action.requestId !== previous.pendingRequestId) {
        // Response không thuộc lượt đang chờ: tuyệt đối không ghi đè.
        return previous;
      }

      const courses: readonly Course[] = action.courses.map(course => ({
        ...course,
      }));

      return {
        ...previous,
        courses,
        selectedId: chooseValidId(courses, previous.selectedId),
        status: 'loaded',
        errorMessage: null,
        pendingRequestId: null,
      };
    }

    case 'searchFailed': {
      if (action.requestId !== previous.pendingRequestId) {
        return previous;
      }

      return {
        ...previous,
        status: 'error',
        errorMessage: action.message,
        pendingRequestId: null,
        // Danh sách cũ vẫn được giữ; đó không phải kết quả mới.
      };
    }

    case 'courseSelected': {
      const id = action.id;

      // Cho phép user bỏ chọn bằng null.
      if (id === null) {
        return previous.selectedId === null
          ? previous
          : { ...previous, selectedId: null };
      }

      // ID không hợp lệ: không thay đổi state.
      if (!previous.courses.some(course => course.id === id)) {
        return previous;
      }

      return id === previous.selectedId
        ? previous
        : { ...previous, selectedId: id };
    }

    case 'courseRemovedLocally': {
      const courses = previous.courses.filter(
        course => course.id !== action.id,
      );

      if (courses.length === previous.courses.length) {
        return previous; // Không có mục cần xóa.
      }

      return {
        ...previous,
        courses,
        // Người dùng đã chủ động bỏ chọn thì giữ null;
        // chỉ chọn lại fallback nếu mục đã chọn thật sự bị xóa.
        selectedId: previous.selectedId === null
          ? null
          : chooseValidId(courses, previous.selectedId),
      };
    }

    default: {
      // TypeScript bắt lỗi khi có action mới nhưng chưa xử lý.
      const unreachable: never = action;
      return unreachable;
    }
  }
}
```

### Vì sao đây là một hàm thuần?

- Chỉ đọc `previous` và `action`.
- Không gọi `HttpClient`, không `subscribe`, không dùng clock/random.
- Không mutate `previous.courses`; `filter` và `map` tạo mảng mới.
- Không gọi `Signal.set/update` trực tiếp.
- Kết quả đầy đủ: trạng thái mới được tạo **ở một nơi**, duy trì invariant.
- `default` với `never` giúp compiler phát hiện một action chưa có nhánh khi union được mở rộng.

Việc `searchSucceeded` clone từng `Course` giúp bản snapshot mới không dùng chung trực tiếp những object record đầu vào với action. Dù vậy, `readonly` của TypeScript là giới hạn **ở thời điểm biên dịch**, không tự đóng băng object runtime; các consumer vẫn phải tuân thủ immutable contract.

### Tại sao có nhánh `return previous`?

Nếu action **không làm thay đổi state** (chọn lại cùng ID, ID không tồn tại, response quá hạn), trả lại **cùng tham chiếu** để `signal.update` với equality mặc định có thể bỏ qua thông báo thừa.

Đừng trả `{ ...previous }` một cách máy móc cho tất cả no-op: nó tạo object mới dù không có thay đổi ngữ nghĩa, khiến những tính toán phụ thuộc có thể chạy lại không cần thiết. Nhưng cũng đừng viết comparator tùy tiện bỏ qua những trường quan trọng như `status` hoặc `errorMessage`.

## 8. Kiểm chứng bằng timeline chuyển trạng thái

Giả sử có hai khóa học:

```ts
const A: Course = { id: 'A', title: 'Angular' };
const B: Course = { id: 'B', title: 'RxJS' };
const C: Course = { id: 'C', title: 'NgRx' };
```

Chuỗi hành động:

| Bước | Action | `status` | Danh sách | `selectedId` | `pendingRequestId` |
| --- | --- | --- | --- | --- | --- |
| 0 | Khởi tạo | `idle` | `[]` | `null` | `null` |
| 1 | `searchStarted(query='angular', id=1)` | `loading` | `[]` | `null` | `1` |
| 2 | `searchSucceeded(id=1, [A,B])` | `loaded` | `[A,B]` | `A` | `null` |
| 3 | `courseSelected('B')` | `loaded` | `[A,B]` | `B` | `null` |
| 4 | `searchStarted(query='rxjs', id=2)` | `loading` | `[A,B]` cũ | `B` | `2` |
| 5 | `searchSucceeded(id=1, [A,C])` | `loading` | `[A,B]` cũ | `B` | `2` |
| 6 | `searchSucceeded(id=2, [A,C])` | `loaded` | `[A,C]` | `A` | `null` |
| 7 | `courseRemovedLocally('A')` | `loaded` | `[C]` | `C` | `null` |
| 8 | `searchCleared` | `idle` | `[]` | `null` | `null` |

Ở bước 5, request 1 đã cũ; reducer trả nguyên state vì `1 !== 2`. Ở bước 6, mục B không còn, nên lựa chọn tự đổi sang A. Ở bước 7, A bị loại khỏi danh sách cục bộ, C trở thành mục mặc định hợp lệ.

### Tách rõ “hiển thị dữ liệu cũ” và “kết quả hiện tại”

Trong ví dụ, `courses` được giữ qua trạng thái `loading` để UI có thể hiển thị **kết quả của lượt trước** kèm nhãn “Đang tải kết quả mới”. Không được gọi danh sách đó là “kết quả của truy vấn mới” khi chưa có response. Nếu sản phẩm muốn xóa danh sách ngay lúc tìm kiếm, hãy thay chính sách `searchStarted` để trả `courses: [], selectedId: null`; viết test tương ứng.

Không có một chính sách duy nhất áp dụng cho mọi màn hình. Điều quan trọng là **quy tắc ở trong transition và được kiểm thử**.

## 9. Áp dụng hàm thuần với `signal.update` trong Angular

Angular cung cấp `signal(initialValue)` để giữ state đồng bộ và `.update(previous => next)` để tính giá trị mới từ state cũ. Đây là chỗ tự nhiên để kết nối với reducer thuần.

```ts
import { Injectable, computed, signal } from '@angular/core';

@Injectable()
export class CatalogLocalStore {
  private readonly stateWritable = signal<CatalogState>(
    initialCatalogState,
  );

  readonly state = this.stateWritable.asReadonly();

  readonly selectedCourse = computed(() => {
    const snapshot = this.state();
    return snapshot.courses.find(
      course => course.id === snapshot.selectedId,
    ) ?? null;
  });

  readonly hasItems = computed(
    () => this.state().courses.length > 0,
  );

  dispatch(action: CatalogAction): void {
    this.stateWritable.update(previous =>
      reduceCatalog(previous, action),
    );
  }
}
```

Ưu điểm:

1. Chỉ `CatalogLocalStore` có quyền **ghi state**.
2. Component không cần biết cách sửa từng trường.
3. Mọi command đi qua cùng `reduceCatalog` nên invariant được giữ tập trung.
4. `computed` chỉ **đọc và dẫn xuất** — không được tự `.set()` state.
5. Test logic không cần Angular; test liên kết với Signal chỉ cần vài assertion.

`asReadonly()` ngăn consumer gọi `.set()`/`.update()` thông qua kiểu công khai. Nó **không deep-freeze** object trong Signal. Vì thế những object/array vẫn phải được dùng theo quy ước bất biến.

### Đừng đưa side effect vào `.update(...)`

Phản ví dụ:

```ts
// SAI: tính state và thực hiện tác vụ bên ngoài lẫn nhau.
this.stateWritable.update(previous => {
  this.http.get('/api/courses').subscribe();
  analytics.track('refresh');
  return { ...previous, status: 'loading' };
});
```

Callback của `.update()` nên chỉ là một phép tính dựa trên `previous`. Nếu cần log action hay gọi HTTP, thực hiện **ở lớp điều phối** trước/sau `dispatch` với owner rõ ràng. Không dùng `computed` hoặc `effect` chỉ để chép qua lại các trường state đã có thể tính từ một nguồn chân lý.

## 10. Angular component hoàn chỉnh: Signals giữ state, RxJS điều phối HTTP

Ví dụ dưới là một component standalone. Mọi logic về **snapshot kế tiếp** nằm trong `reduceCatalog` của phần 7; RxJS chỉ làm việc với **luồng truy vấn và HTTP**.

**Giả định:** dự án có `provideHttpClient()`; endpoint `/api/courses?q=...` trả `readonly Course[]` với ID duy nhất.

```ts
import { HttpClient } from '@angular/common/http';
import {
  Component, DestroyRef, computed, inject, signal,
} from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  catchError, concat, distinctUntilChanged, map,
  of, startWith, switchMap,
} from 'rxjs';

// Các kiểu và hàm thuần ở phần 4–7 được đặt trong catalog-state.ts.
import {
  type CatalogAction, type CatalogState, type Course,
  initialCatalogState, reduceCatalog,
} from './catalog-state';

@Component({
  selector: 'app-catalog-local-state',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <label for="query">Tìm khóa học</label>
    <input id="query" [formControl]="queryControl" />

    <button type="button" (click)="clearQuery()">Xóa tìm kiếm</button>

    @if (state().status === 'loading') {
      <p>Đang tải kết quả mới...</p>
    }
    @if (state().status === 'error') {
      <p role="alert">{{ state().errorMessage }}</p>
      <p>Kết quả cũ (nếu có) vẫn được giữ trong state.</p>
    }
    @if (state().status === 'loaded') {
      @if (state().courses.length === 0) {
        <p>Tìm kiếm thành công nhưng không có khóa học.</p>
      } @else {
        <ul>
          @for (course of state().courses; track course.id) {
            <li>
              <button type="button" (click)="selectCourse(course.id)">
                {{ course.title }}
              </button>
              <button
                type="button"
                (click)="hideLocally(course.id)"
                [attr.aria-label]="'Ẩn cục bộ ' + course.title"
              >
                Ẩn cục bộ
              </button>
            </li>
          }
        </ul>
      }

      @if (selectedCourse(); as selected) {
        <p>Đang chọn: {{ selected.title }}</p>
      }
    }
  `,
})
export class CatalogLocalStateComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  private readonly stateWritable = signal<CatalogState>(
    initialCatalogState,
  );
  private nextRequestId = 0;

  readonly state = this.stateWritable.asReadonly();
  readonly queryControl = new FormControl('', { nonNullable: true });

  readonly selectedCourse = computed(() => {
    const current = this.state();
    return current.courses.find(
      course => course.id === current.selectedId,
    ) ?? null;
  });

  constructor() {
    this.queryControl.valueChanges.pipe(
      startWith(this.queryControl.value),
      map(value => value.trim()),
      distinctUntilChanged(),
      switchMap(query => {
        if (!query) {
          return of<CatalogAction>({ type: 'searchCleared' });
        }

        // Tạo ID ở lớp điều phối, không bên trong reducer.
        const requestId = ++this.nextRequestId;

        return concat(
          of<CatalogAction>({
            type: 'searchStarted',
            query,
            requestId,
          }),
          this.http.get<readonly Course[]>('/api/courses', {
            params: { q: query },
          }).pipe(
            map((courses): CatalogAction => ({
              type: 'searchSucceeded',
              requestId,
              courses,
            })),
            // Lỗi HTTP trở thành action, nguồn query vẫn sống.
            catchError(() => of<CatalogAction>({
              type: 'searchFailed',
              requestId,
              message: 'Không tải được khóa học. Hãy thử lại.',
            })),
          ),
        );
      }),
      // Dừng cả outer valueChanges và request inner khi destroy.
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(action => this.dispatch(action));
  }

  private dispatch(action: CatalogAction): void {
    this.stateWritable.update(previous =>
      reduceCatalog(previous, action),
    );
  }

  selectCourse(id: string): void {
    this.dispatch({ type: 'courseSelected', id });
  }

  hideLocally(id: string): void {
    // Chỉ ẩn trong snapshot cục bộ, KHÔNG DELETE trên server.
    this.dispatch({ type: 'courseRemovedLocally', id });
  }

  clearQuery(): void {
    // Đi qua valueChanges để switchMap hủy request đang hoạt động.
    this.queryControl.setValue('');
  }
}
```

### Tại sao component này có thể kiểm soát request cũ?

`switchMap` nhận truy vấn mới và **unsubscribe inner HTTP đang chạy** trước khi tạo inner mới. `requestId` là lớp bảo vệ bổ sung ở state layer: nếu một nguồn dữ liệu khác gửi nhầm action cũ, reducer vẫn không cho nó ghi đè snapshot hiện tại.

Hai lớp bảo vệ giải quyết hai việc khác nhau:

- **Cancellation:** không tiếp tục công việc HTTP không còn cần thiết.
- **Transition guard:** không cho kết quả có ID không còn hợp lệ sửa state.

Một test chỉ thấy UI hiện kết quả mới **chưa chứng minh** request cũ đã bị hủy. Muốn kiểm tra cancellation, hãy dùng `HttpTestingController` hoặc marble `expectSubscriptions`.

### Vì sao `catchError` nằm trong nhánh HTTP?

Nếu đặt `catchError` ngoài toàn bộ `valueChanges.pipe(switchMap(...))`, một lỗi có thể làm **luồng truy vấn chính kết thúc**, không nhận được lần nhập tiếp theo. Với `catchError` bên trong inner, lỗi trở thành một action `searchFailed`; lần nhập sau vẫn kích hoạt request mới.

### Không tự động retry khi truy vấn không đổi

Có `distinctUntilChanged()`, nhập lại cùng query không tạo action mới. Nếu cần nút **Thử lại** cho cùng từ khóa, hãy thiết kế một event retry riêng, rồi đưa nó vào lớp điều phối để cấp một `requestId` mới. Không đặt `Date.now()` trong reducer để ép một state thay đổi.

## 11. Kiểm thử chuyển đổi thuần không cần Angular

Hàm `reduceCatalog` có thể được kiểm thử như một hàm TypeScript bình thường. Không cần dựng `TestBed`, mock `HttpClient` hay khởi tạo template để chứng minh quy tắc.

### 11.1. Bắt đầu tìm rồi nhận kết quả thành công

```ts
describe('reduceCatalog', () => {
  const A: Course = { id: 'A', title: 'Angular' };
  const B: Course = { id: 'B', title: 'RxJS' };
  const C: Course = { id: 'C', title: 'NgRx' };

  function loadedState(): CatalogState {
    const loading = reduceCatalog(initialCatalogState, {
      type: 'searchStarted',
      query: 'angular',
      requestId: 1,
    });

    return reduceCatalog(loading, {
      type: 'searchSucceeded',
      requestId: 1,
      courses: [A, B],
    });
  }

  it('bắt đầu search và tải thành công với lựa chọn mặc định', () => {
    const loading = reduceCatalog(initialCatalogState, {
      type: 'searchStarted',
      query: ' angular ',
      requestId: 1,
    });

    expect(loading.status).toBe('loading');
    expect(loading.query).toBe('angular');
    expect(loading.pendingRequestId).toBe(1);
    expect(loading.errorMessage).toBeNull();

    const loaded = reduceCatalog(loading, {
      type: 'searchSucceeded',
      requestId: 1,
      courses: [A, B],
    });

    expect(loaded.status).toBe('loaded');
    expect(loaded.pendingRequestId).toBeNull();
    expect(loaded.courses.map(x => x.id)).toEqual(['A', 'B']);
    expect(loaded.selectedId).toBe('A');
  });

  it('giữ mục đang chọn nếu còn trong danh sách mới', () => {
    const selected = reduceCatalog(loadedState(), {
      type: 'courseSelected',
      id: 'B',
    });

    const loading = reduceCatalog(selected, {
      type: 'searchStarted',
      query: 'rxjs',
      requestId: 2,
    });

    const updated = reduceCatalog(loading, {
      type: 'searchSucceeded',
      requestId: 2,
      courses: [B, C],
    });

    expect(updated.selectedId).toBe('B');
    expect(updated.courses.map(x => x.id)).toEqual(['B', 'C']);
  });

  it('chọn mục đầu mới khi mục trước bị xóa', () => {
    const selected = reduceCatalog(loadedState(), {
      type: 'courseSelected',
      id: 'B',
    });

    const hidden = reduceCatalog(selected, {
      type: 'courseRemovedLocally',
      id: 'B',
    });

    expect(hidden.courses.map(x => x.id)).toEqual(['A']);
    expect(hidden.selectedId).toBe('A');
  });

  it('kết quả thành công rỗng xóa lựa chọn', () => {
    const started = reduceCatalog(loadedState(), {
      type: 'searchStarted',
      query: 'khong-co',
      requestId: 2,
    });

    const empty = reduceCatalog(started, {
      type: 'searchSucceeded',
      requestId: 2,
      courses: [],
    });

    expect(empty.status).toBe('loaded');
    expect(empty.courses).toEqual([]);
    expect(empty.selectedId).toBeNull();
  });
});
```

Mỗi test tạo state bằng các action **thực tế và có thứ tự**. Đừng viết một state không hợp lệ tùy tiện rồi coi reducer phải sửa tất cả lỗi do fixture tạo ra nếu hợp đồng reducer chỉ đảm bảo state xuất phát từ `initialCatalogState`.

### 11.2. Không mutate input và giữ tham chiếu khi no-op

```ts
it('không sửa snapshot trước và trả lại cùng ref khi action không hợp lệ', () => {
  const courses = Object.freeze([
    Object.freeze({ id: 'A', title: 'Angular' }),
  ]);

  const before: CatalogState = Object.freeze({
    ...initialCatalogState,
    status: 'loaded' as const,
    courses,
    selectedId: 'A',
  });

  const noOp = reduceCatalog(before, {
    type: 'courseSelected',
    id: 'NOT_FOUND',
  });

  expect(noOp).toBe(before);
  expect(before.courses.map(course => course.id)).toEqual(['A']);

  const removed = reduceCatalog(before, {
    type: 'courseRemovedLocally',
    id: 'A',
  });

  expect(removed).not.toBe(before);
  expect(removed.courses).toEqual([]);
  expect(removed.selectedId).toBeNull();
  expect(before.courses.length).toBe(1);
});
```

Bài test dùng `Object.freeze` để bắt mutation trong một số trường hợp khi chạy ở strict mode. Nhưng bảo đảm chính vẫn là **thiết kế hàm không sửa object và test trạng thái trước không bị thay đổi**.

### 11.3. Bỏ qua response cũ và giữ state loading

```ts
it('bỏ response quá hạn, không ghi đè request đang chờ', () => {
  const first = reduceCatalog(initialCatalogState, {
    type: 'searchStarted',
    query: 'angular',
    requestId: 1,
  });

  const second = reduceCatalog(first, {
    type: 'searchStarted',
    query: 'rxjs',
    requestId: 2,
  });

  const stale = reduceCatalog(second, {
    type: 'searchSucceeded',
    requestId: 1,
    courses: [{ id: 'OLD', title: 'Kết quả cũ' }],
  });

  expect(stale).toBe(second);
  expect(stale.status).toBe('loading');
  expect(stale.pendingRequestId).toBe(2);

  const current = reduceCatalog(stale, {
    type: 'searchSucceeded',
    requestId: 2,
    courses: [{ id: 'NEW', title: 'Kết quả mới' }],
  });

  expect(current.courses[0].id).toBe('NEW');
  expect(current.status).toBe('loaded');
});
```

**Tại sao assert cùng tham chiếu?** Vì một stale action là no-op thực sự. Return `previous` giữ identity và giúp Signal không kích hoạt tính toán thừa.

## 12. Kiểm thử lỗi, reset và bất biến trên chuỗi hành động

### Lỗi giữ danh sách cũ nhưng phân biệt trạng thái

```ts
it('API lỗi giữ snapshot cũ và hiển thị trạng thái error', () => {
  const loaded = reduceCatalog(
    reduceCatalog(initialCatalogState, {
      type: 'searchStarted', query: 'angular', requestId: 1,
    }),
    {
      type: 'searchSucceeded',
      requestId: 1,
      courses: [{ id: 'A', title: 'Angular' }],
    },
  );

  const loading = reduceCatalog(loaded, {
    type: 'searchStarted', query: 'rxjs', requestId: 2,
  });

  const failed = reduceCatalog(loading, {
    type: 'searchFailed',
    requestId: 2,
    message: 'Không tải được khóa học',
  });

  expect(failed.status).toBe('error');
  expect(failed.pendingRequestId).toBeNull();
  expect(failed.errorMessage).toBe('Không tải được khóa học');
  expect(failed.courses.map(x => x.id)).toEqual(['A']);
  expect(failed.selectedId).toBe('A');
});
```

Hành vi giữ kết quả cũ là **chính sách của state**. UI có thể hiển thị rõ “Kết quả lần trước” thay vì đánh đồng với kết quả query hiện tại.

### Reset không chấp nhận response cũ đến muộn

```ts
it('reset vô hiệu hóa requestId đang chờ', () => {
  const loading = reduceCatalog(initialCatalogState, {
    type: 'searchStarted', query: 'angular', requestId: 99,
  });

  const reset = reduceCatalog(loading, { type: 'reset' });
  expect(reset.status).toBe('idle');
  expect(reset.pendingRequestId).toBeNull();

  const late = reduceCatalog(reset, {
    type: 'searchSucceeded',
    requestId: 99,
    courses: [{ id: 'A', title: 'Angular' }],
  });

  expect(late).toBe(reset);
});
```

**Chú ý:** reducer có thể **từ chối ghi stale result**, nhưng **không tự hủy request HTTP**. Nếu yêu cầu reset phải dừng HTTP đang chạy, lớp điều phối cũng phải phát sự kiện khiến `switchMap` unsubscribe request, hoặc hủy subscription có owner. Một action reset không thể thay thế cleanup của tài nguyên bên ngoài.

### Kiểm tra bất biến bằng helper

```ts
function expectValidState(state: CatalogState): void {
  if (state.selectedId !== null) {
    expect(state.courses.some(
      course => course.id === state.selectedId,
    )).toBeTrue();
  }

  expect(state.pendingRequestId !== null)
    .toBe(state.status === 'loading');

  if (state.status === 'error') {
    expect(typeof state.errorMessage).toBe('string');
  } else {
    expect(state.errorMessage).toBeNull();
  }
}

it('giữ bất biến qua một chuỗi nhiều hành động', () => {
  const actions: CatalogAction[] = [
    { type: 'searchStarted', query: 'a', requestId: 1 },
    {
      type: 'searchSucceeded',
      requestId: 1,
      courses: [{ id: 'A', title: 'Angular' }],
    },
    { type: 'courseSelected', id: 'A' },
    { type: 'courseRemovedLocally', id: 'A' },
    { type: 'searchStarted', query: 'b', requestId: 2 },
    { type: 'searchFailed', requestId: 2, message: 'Network error' },
    { type: 'searchCleared' },
  ];

  let current = initialCatalogState;

  for (const action of actions) {
    current = reduceCatalog(current, action);
    expectValidState(current);
  }
});
```

Bạn có thể mở rộng bài test bằng **property-based testing**: sinh ngẫu nhiên chuỗi action hợp lệ, sau mỗi action kiểm tra bất biến. Nhưng không dùng test sinh tự động để thay cho ví dụ nghiệp vụ có tên rõ ràng như “xóa mục đang chọn” hay “response quá hạn”.

## 13. Kiểm thử Angular HTTP: dữ liệu đúng **và** request cũ đã hủy

Các unit test cho reducer đảm bảo chuyển đổi đúng nhưng không kiểm tra được **`HttpClient` đã unsubscribe chưa**. Với component ở phần 10, dùng `HttpTestingController`.

### 13.1. Query B hủy request của query A

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { CatalogLocalStateComponent } from './catalog-local-state.component';

it('truy vấn mới hủy request cũ và chỉ cập nhật state từ request mới', () => {
  TestBed.configureTestingModule({
    imports: [CatalogLocalStateComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(CatalogLocalStateComponent);
  const component = fixture.componentInstance;
  const httpMock = TestBed.inject(HttpTestingController);

  // startWith('') ban đầu chỉ dispatch searchCleared, không GET.
  component.queryControl.setValue('angular');

  const first = httpMock.expectOne(request =>
    request.url === '/api/courses'
    && request.params.get('q') === 'angular',
  );

  expect(first.cancelled).toBeFalse();
  expect(component.state().status).toBe('loading');

  component.queryControl.setValue('rxjs');

  expect(first.cancelled).toBeTrue();

  const second = httpMock.expectOne(request =>
    request.url === '/api/courses'
    && request.params.get('q') === 'rxjs',
  );

  second.flush([
    { id: 'B', title: 'RxJS thực hành' },
  ]);

  expect(component.state().status).toBe('loaded');
  expect(component.state().courses.map(x => x.id)).toEqual(['B']);
  expect(component.state().selectedId).toBe('B');

  fixture.destroy();
  httpMock.verify();
});
```

Ở đây:

- `first.cancelled === true` là **assertion vòng đời**.
- `courses` chỉ chứa B là **assertion dữ liệu**.
- Cả hai đều cần thiết để chứng minh “truy vấn mới vừa loại kết quả cũ, vừa hủy tài nguyên cũ”.

### 13.2. Component bị hủy khi request còn pending

```ts
it('destroy component dọn HTTP subscription', () => {
  TestBed.configureTestingModule({
    imports: [CatalogLocalStateComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(CatalogLocalStateComponent);
  const component = fixture.componentInstance;
  const httpMock = TestBed.inject(HttpTestingController);

  component.queryControl.setValue('angular');

  const pending = httpMock.expectOne(request =>
    request.url === '/api/courses'
    && request.params.get('q') === 'angular',
  );

  fixture.destroy();

  expect(pending.cancelled).toBeTrue();
  httpMock.verify();
});
```

`takeUntilDestroyed(this.destroyRef)` ở **sau `switchMap`** đảm bảo hủy cả subscription ngoài (`valueChanges`) lẫn inner HTTP đang chạy. `unsubscribe` phía client không có nghĩa máy chủ đã hoàn tác mọi tác vụ đã bắt đầu; với GET đọc dữ liệu, nó giúp tránh công việc không còn cần thiết.

### 13.3. HTTP lỗi rồi lần tìm tiếp theo vẫn chạy

Kịch bản test:

1. Gửi query `'angular'`, bắt request A.
2. `requestA.flush({ message:'Error' }, {status:500,statusText:'Server Error'})`.
3. Kiểm tra state thành `error`, `pendingRequestId=null`.
4. Gửi query `'rxjs'`, bắt request B mới.
5. `requestB.flush([{id:'B',title:'RxJS'}])`.
6. Kiểm tra state thành `loaded`, lỗi cũ được xóa.

Điều này chứng minh `catchError` được đặt **bên trong nhánh request**, không làm `valueChanges` chết sau lỗi đầu tiên.

## 14. Kết hợp với RxJS `scan`: cùng một tư duy, khác owner state

Nếu dữ liệu đầu vào vốn là một **Observable các action**, RxJS có sẵn toán tử `scan` để cộng dồn state theo một reducer thuần:

```ts
import { Observable, scan, shareReplay, startWith } from 'rxjs';

// actions$ do ứng dụng cung cấp, kiểu Observable<CatalogAction>.
function createCatalogState$(
  actions$: Observable<CatalogAction>,
): Observable<CatalogState> {
  return actions$.pipe(
    scan(
      (state, action) => reduceCatalog(state, action),
      initialCatalogState,
    ),
    startWith(initialCatalogState),
    shareReplay({ bufferSize: 1, refCount: true }),
  );
}
```

Giống như `signal.update`, `scan` biến chuỗi action thành chuỗi snapshot:

```text
searchStarted → state(loading)
searchSucceeded → state(loaded)
courseSelected → state(selectedId mới)
```

Nhưng có hai khác biệt quan trọng:

- `scan` giữ accumulator **trong subscription của pipeline**. Hai subscriber vào một stream lạnh không được share có thể tạo **hai máy trạng thái độc lập**.
- `shareReplay` chia sẻ một pipeline cho các consumer cùng scope, nhưng hành vi khởi tạo lại/cache phụ thuộc `refCount` và vòng đời nguồn. Đừng coi `shareReplay` là một Store bền vững toàn ứng dụng nếu chưa thiết kế owner và reset.

Khi local state đã được lưu trong một Signal, không cần vô cớ tạo thêm `state$` với `scan` làm **nguồn chân lý thứ hai** rồi đồng bộ hai chiều. Chọn **một owner** cho state.

### Kết nối RxJS với Signal: hai kiểu thiết kế hợp lệ

**Kiểu A: Signal làm owner**

```text
HTTP/Form Observable → CatalogAction → dispatch()
                             ↓
                      signal.update(reduceCatalog)
                             ↓
                        computed / UI
```

**Kiểu B: Observable làm owner**

```text
actions$ → scan(reduceCatalog, initialState) → state$
                                               ↓
                                           toSignal(...)
                                               ↓
                                           computed / UI
```

Ở kiểu B, `toSignal` phải được tạo **một lần trong injection context hợp lệ** và giữ subscription theo vòng đời owner. Không viết vừa `scan` giữ state, vừa `.set()` vào một Signal writable khác cho cùng dữ liệu mà không có lý do kiến trúc rõ ràng.

## 15. Kết hợp với NgRx: reducer thuần vẫn là trung tâm

NgRx áp dụng cùng tư duy ở quy mô feature/global state:

```mermaid
flowchart TD
    A["Component dispatch action"] --> B["Reducer thuần"]
    B --> C["Store state mới"]
    C --> D["Selector / Signal / UI"]
    A --> E["Effect cho HTTP/router/telemetry"]
    E --> F["Success / Failure action"]
    F --> B
```

- **Action** biểu diễn sự kiện hoặc yêu cầu.
- **Reducer** tính state mới thuần, không gọi HTTP.
- **Selector** là phép dẫn xuất chỉ đọc; không ghi state.
- **Effect** xử lý side effect rồi phát action kết quả.

Một ví dụ dạng NgRx:

```ts
import { createReducer, on } from '@ngrx/store';

// Những action sau được định nghĩa riêng ở feature Catalog.
const catalogReducer = createReducer(
  initialCatalogState,
  on(catalogActions.searchStarted, (state, { query, requestId }) =>
    reduceCatalog(state, {
      type: 'searchStarted',
      query,
      requestId,
    }),
  ),
  on(catalogActions.searchSucceeded, (state, { requestId, courses }) =>
    reduceCatalog(state, {
      type: 'searchSucceeded',
      requestId,
      courses,
    }),
  ),
  on(catalogActions.searchFailed, (state, { requestId, message }) =>
    reduceCatalog(state, {
      type: 'searchFailed',
      requestId,
      message,
    }),
  ),
);
```

Đây là ví dụ **tái sử dụng quy tắc chuyển đổi**, giả định `catalogActions` có sẵn và kiểu payload tương ứng. Trong thực tế, NgRx có thể khai báo logic trực tiếp ở mỗi `on` thay vì gọi lại `reduceCatalog`. Quan trọng là **nguyên tắc thuần**, không phải ép một kiểu switch statement vào mọi framework.

### Khi nào nâng local state lên NgRx?

Không cần NgRx chỉ vì một reducer có nhiều `case`. Cân nhắc khi:

- Nhiều màn hình cần cùng state và cùng hành động.
- Cần selector/Effect dùng chung, luồng nghiệp vụ phức tạp.
- Cần tooling/trace và quy tắc feature ở quy mô tổ chức.
- Cần quản lý cache hoặc trạng thái điều hướng dài hơn một component.

Nếu dữ liệu chỉ phục vụ một màn hình, **Signal + hàm chuyển trạng thái thuần** thường đủ rõ ràng và dễ test.

## 16. Ranh giới giữa transition, `computed`, `linkedSignal` và effect

Không nên đưa tất cả tính toán vào reducer.

| Bài toán | Công cụ hợp lý | Ví dụ |
| --- | --- | --- |
| Tạo snapshot state kế tiếp khi action xảy ra | Hàm transition thuần | `searchSucceeded`, `courseRemovedLocally` |
| Tính giá trị chỉ đọc từ state hiện tại | `computed` | `selectedCourse`, `canSave`, `visibleCount` |
| Giá trị vừa dẫn xuất theo nguồn vừa cho phép chọn thủ công | `linkedSignal` trong scope phù hợp | Lựa chọn mục theo danh sách |
| Thực hiện HTTP, router, lưu storage, logging | Effect/command handler/service | `HttpClient.get`, `router.navigate` |
| Kết hợp event theo thời gian và hủy request | RxJS | `switchMap`, `takeUntilDestroyed` |
| Trạng thái shared nhiều feature, reducer/effect tập trung | NgRx Store | Catalog toàn ứng dụng |

### Không lưu derived state dư thừa

Nếu đã có `state.courses` và `state.selectedId`, không nhất thiết giữ thêm `selectedCourse` object trong state:

```ts
readonly selectedCourse = computed(() => {
  const state = this.state();
  return state.courses.find(x => x.id === state.selectedId) ?? null;
});
```

Nếu giữ cả `selectedId` **và** `selectedCourse` như hai trường được cập nhật thủ công trong reducer, mỗi action phải sửa cả hai, làm tăng nguy cơ lệch state. Dẫn xuất object hiện tại từ ID và danh sách thường an toàn hơn.

### `linkedSignal` có thay được reducer không?

Với bài toán chỉ **“giữ ID đang chọn nếu còn trong danh sách, nếu không chọn mục mặc định”**, một `linkedSignal({source,computation})` riêng có thể rất phù hợp. Nhưng khi một action còn phải thay **status, lỗi, requestId, danh sách và lựa chọn** trong cùng một hợp đồng, một reducer cho state object giúp tập trung quy tắc đa trường.

Không cần dùng cả hai cho cùng một lựa chọn nếu điều đó tạo **hai nguồn quyền ghi**. Chọn một owner và xem xét phạm vi state.

### Effect không phải nơi chép dữ liệu giữa các Signal

Một `effect` kiểu “khi `courses` đổi thì gọi `selectedId.set(...)`, rồi cập nhật `loading`” thường làm các phụ thuộc khó theo dõi. Ưu tiên `computed` cho derived value, `linkedSignal` cho writable derived value hoặc một transition tập trung khi đó là quy tắc action phức tạp.

## 17. Những lỗi thường gặp khi đưa logic vào reducer

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Reducer gọi HTTP/`subscribe` | Không còn thuần, khó test, có thể gửi request lặp | Đưa HTTP ra lớp điều phối/Effect |
| Reducer dùng `Date.now()`/random | Không còn xác định theo đầu vào | Tạo giá trị ở nơi tạo action |
| Sửa `previous.courses.push(...)` | Mutation, state cũ bị thay đổi, Signal khó nhận biết | `map/filter/spread`, cập nhật bất biến |
| Cập nhật `status` mà quên `pendingRequestId` | State vi phạm bất biến | Gói cả hai trong cùng nhánh transition |
| Không kiểm tra request ID | Response cũ có thể đè mới | Guard ở success/failure |
| Đặt `errorMessage` cũ sau success | UI vẫn hiện lỗi khi đã thành công | Xóa lỗi trong nhánh success |
| Xóa mục đang chọn mà không chọn lại | `selectedId` trỏ tới mục không tồn tại | Dùng hàm `chooseValidId` |
| Coi lỗi HTTP là danh sách `[]` | Mất phân biệt lỗi và kết quả rỗng thật | Action `searchFailed`, state `error` |
| Trả `{...previous}` cho no-op | Kích hoạt recompute không cần thiết | Trả `previous` khi bất biến không đổi |
| Comparator Signals chỉ xét độ dài danh sách | Có thể bỏ qua status/title/ID thay đổi | Dùng equality đúng ngữ nghĩa, thường giữ `Object.is` |
| Tự hủy request trong reducer | Reducer không có owner tài nguyên | `switchMap`, `takeUntilDestroyed` bên ngoài |
| Dùng `switchMap` cho mutation quan trọng | Hủy client không bảo đảm server rollback | `exhaustMap`/`concatMap` theo hợp đồng mutation |
| Một action làm quá nhiều việc không liên quan | Reducer thành hàm khó hiểu | Tách action theo sự kiện nghiệp vụ và feature |
| Giữ cả state Signal và `scan` state$ cập nhật độc lập | Hai nguồn chân lý | Chọn một owner |
| Test chỉ xem giá trị cuối | Có thể bỏ qua bước lỗi, stale, teardown | Test từng transition và chuỗi action |
| Dùng state object khổng lồ cho mọi chi tiết UI | Thay đổi không liên quan làm khó review | Tách theo feature, scope và bất biến |

### Checklist review

- [ ] Mỗi action có `type` và payload đủ để tính state tiếp theo.
- [ ] Reducer **không** phụ thuộc clock, random, HTTP, storage, router hoặc mutable global.
- [ ] `previous` và các object/array lồng nhau không bị sửa trực tiếp.
- [ ] Các bất biến có mô tả rõ và được kiểm thử.
- [ ] Lỗi/complete của HTTP được biểu diễn bằng action với ý nghĩa nghiệp vụ.
- [ ] Response stale không thể ghi đè state mới.
- [ ] State `loading`/`error` có quan hệ nhất quán với `pendingRequestId` và `errorMessage`.
- [ ] `computed` chỉ dẫn xuất dữ liệu, không lặp lại state writable.
- [ ] Side effect có owner và chính sách hủy rõ ràng.
- [ ] Nếu trả `previous` cho no-op, đúng là **không có thay đổi ngữ nghĩa**.
- [ ] Test bao gồm success, failure, clear/reset, chọn mục, xóa mục và request cũ.
- [ ] Test Angular HTTP có assertion **cancellation**, không chỉ output.

## 18. Bài tập thực hành: refactor trạng thái trang khóa học

Giả sử trang đang dùng những Signal riêng rẽ:

```ts
readonly courses = signal<readonly Course[]>([]);
readonly selectedId = signal<string | null>(null);
readonly loading = signal(false);
readonly errorMessage = signal<string | null>(null);
```

Có bảy tình huống **độc lập**, mỗi tình huống bắt đầu từ state phù hợp được mô tả:

| Tình huống | State trước / event | Kết quả cần bảo đảm |
| --- | --- | --- |
| A | Khởi tạo, bắt đầu request ID 1 | `loading`, `pendingRequestId=1`, không còn lỗi cũ |
| B | Request 1 trả `[A,B]` | `loaded`, chọn A mặc định |
| C | Người dùng chọn B, kết quả mới `[B,C]` | Giữ B vì còn hợp lệ |
| D | Đang chọn B, kết quả mới `[A,C]` | B mất → chọn A |
| E | Đang chờ request 2, response của request 1 đến muộn | Không ghi đè state của request 2 |
| F | API lỗi với danh sách cũ `[A,B]` | `error`, giữ snapshot cũ, `pendingRequestId=null` |
| G | Người dùng xóa từ khóa trong lúc request đang chạy | Hủy HTTP ở lớp điều phối, reducer về `idle` |

**Yêu cầu:**

1. Thiết kế `CatalogState` và `CatalogAction` có discriminated union.
2. Viết `reduceCatalog(previous, action)` thuần, không gọi HTTP hoặc `.set()`.
3. Tách `chooseValidId(...)` thành một hàm thuần riêng.
4. Bảo đảm bất biến `selectedId` hợp lệ và `pendingRequestId` phù hợp với `status`.
5. Viết unit test cho **từng** tình huống A–F, chú ý không cộng dồn các tình huống độc lập ngoài chuỗi được yêu cầu.
6. Viết test mutation: state và array trước khi reducer chạy vẫn giữ nguyên.
7. Viết test stale: action response ID 1 vào lúc `pendingRequestId=2` phải trả **cùng object**.
8. Viết component dùng `stateWritable.update(state => reduceCatalog(state, action))`.
9. Dùng `switchMap` và `takeUntilDestroyed` để kiểm tra G hủy request thật. Vì sao reducer không thể thay thế bước này?
10. Cho biết trường nào nên là `computed` thay vì lưu bản sao có thể ghi, chẳng hạn `selectedCourse`.
11. Nếu triển khai với `scan` hoặc NgRx, điều gì của hàm transition vẫn có thể tái sử dụng?
12. Nêu tối thiểu ba bất biến nên kiểm tra sau **mỗi action** trong một test chuỗi.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. `CatalogState` chứa `query/courses/selectedId/status/errorMessage/pendingRequestId`.
2. Mọi nhánh trả state mới hoặc `previous` khi no-op; không side effect.
3. Nếu ID cũ còn trong danh sách → giữ; nếu mất → phần tử đầu; nếu rỗng → `null`.
4. `loading` có pending ID; `loaded/error/idle` có `pendingRequestId=null`. Không giữ lỗi cũ sau success.
5. Trước mỗi ca, tự xây dựng state phù hợp từ `initialCatalogState` bằng action trước đó khi cần.
6. Dùng `Object.freeze` hoặc so snapshot/identity trước và sau transition.
7. `expect(reduceCatalog(statePending2, staleAction)).toBe(statePending2)`.
8. `dispatch(action) { stateWritable.update(previous => reduceCatalog(previous, action)); }`.
9. Reducer chỉ có dữ liệu, không nắm subscription HTTP; hủy phải do owner RxJS/Angular xử lý.
10. `selectedCourse = computed(() => state().courses.find(...))`; tránh giữ `selectedCourse` writable riêng.
11. `scan`, Signal và NgRx đều có thể gọi cùng hàm thuần để tính state mới.
12. `selectedId` thuộc danh sách hoặc null; `loading ⇔ pendingRequestId !== null`; trạng thái lỗi có message và trạng thái khác không có.

</details>

## Ghi nhớ

**Khi state cục bộ có nhiều quy tắc liên quan, hãy biến việc cập nhật thành một phép chuyển đổi thuần: `next = transition(previous, action)`.** Hàm thuần giúp giữ bất biến, tránh mutation, không phụ thuộc HTTP hoặc thời gian và kiểm thử nhanh mà không cần dựng cả component. Angular `signal.update` hoặc RxJS `scan` chỉ là **cơ chế áp dụng** phép chuyển đổi; `computed` giữ vai trò dẫn xuất, còn HTTP, logging, tạo request ID và cancellation thuộc **lớp điều phối** có vòng đời rõ ràng. Trong ứng dụng dùng Signals, RxJS và NgRx, ranh giới này giúp hành vi dễ dự đoán khi tải dữ liệu thành công, gặp lỗi, có request cũ hoặc người dùng đổi lựa chọn.

## Tham khảo chính thức

- [Angular — Signals](https://angular.dev/guide/signals): `signal`, `.update`, `computed`, bất biến và ranh giới side effect.
- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests): Observable HTTP lạnh, subscribe và cancellation.
- [Angular — Side effects with effects](https://angular.dev/guide/signals/effect): khi nào nên dùng effect và vì sao không nên dùng effect để truyền bản sao state giữa các Signal.
- [RxJS — scan](https://rxjs.dev/api/operators/scan): cộng dồn state theo hành động trong một stream.
