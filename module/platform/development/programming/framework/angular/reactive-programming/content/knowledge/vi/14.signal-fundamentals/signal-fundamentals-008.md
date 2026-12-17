# Thiết kế equality function và rủi ro bỏ qua thay đổi có ý nghĩa

Angular Signals giúp lưu trạng thái đồng bộ, khai báo các giá trị dẫn xuất và cập nhật giao diện theo quan hệ phụ thuộc. Tuy nhiên, không phải mọi lệnh `set()` đều khiến consumer tính toán lại. Angular dùng **hàm so sánh bằng nhau** (*equality function*) để quyết định giá trị mới có thực sự khác giá trị trước đó hay không.

Điều này mang lại cơ hội giảm tính toán thừa, nhưng cũng tạo một loại lỗi khó phát hiện: **hai trạng thái được coi là bằng nhau dù khác nhau theo nghiệp vụ**. Khi đó màn hình có thể giữ tên khóa học cũ, bỏ sót trạng thái lỗi, không phản ánh quyền truy cập mới hoặc không chạy một logic dựa trên thay đổi mà người lập trình kỳ vọng.

Bài thuộc chương **Signals** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**; phối hợp dữ liệu đồng bộ/bất đồng bộ, quản lý subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm bài này là thiết kế `equal(previous, current)` **theo đúng ý nghĩa của dữ liệu**, sử dụng ở ranh giới phù hợp và kiểm thử những thay đổi không được phép bỏ sót.

Sau bài học, bạn có thể:

1. Giải thích chính xác khi nào `signal` hoặc `computed` dùng equality function.
2. Phân biệt `Object.is` mặc định, so sánh tham chiếu, so sánh sâu và so sánh theo miền nghiệp vụ.
3. Viết comparator thuần, có tính nhất quán và không loại bỏ thay đổi có ý nghĩa.
4. Phát hiện lỗi từ cập nhật object tại chỗ, so sánh thiếu trường và so sánh gần đúng.
5. Chọn đặt equality ở **state gốc** hay **giá trị dẫn xuất dành riêng cho UI**.
6. Đối chiếu equality của Signals với `distinctUntilChanged` của RxJS và selector của NgRx.
7. Viết kiểm thử xác nhận cả thay đổi cần loại bỏ **và** thay đổi bắt buộc phải được giữ.

## 1. Equality quyết định luồng phụ thuộc có nhận thấy thay đổi hay không

Ví dụ cơ bản:

```ts
import { computed, signal } from '@angular/core';

const quantity = signal(1);
const total = computed(() => quantity() * 100);

console.log(total()); // 100

quantity.set(1);
console.log(total()); // 100

quantity.set(2);
console.log(total()); // 200
```

`quantity` là **WritableSignal**; `total` là **Signal dẫn xuất**. Khi một consumer đọc `total()`, Angular theo dõi phụ thuộc của phép tính vào `quantity()`. Khi dữ liệu thực sự thay đổi, giá trị dẫn xuất có thể được tính lại khi cần.

Theo mặc định, Signals dùng phép so sánh **`Object.is`**. Vì thế `quantity.set(1)` khi giá trị vẫn là `1` được coi là không đổi; Angular không cần coi đó là một thay đổi có ý nghĩa để thông báo cho consumer. Trong khi đó `quantity.set(2)` là một thay đổi.

Sơ đồ trách nhiệm:

```mermaid
flowchart LR
    A["set(next) / update(fn)"] --> B{"equal(previous, next)?"}
    B -->|"true"| C["Giữ giá trị trước; không báo thay đổi"]
    B -->|"false"| D["Lưu giá trị mới"]
    D --> E["Đánh dấu các consumer phụ thuộc"]
    E --> F["computed / template / effect"]
```

Các điểm quan trọng:

- Equality được xét theo **giá trị mà Signal quản lý**, không phải dựa trên việc người dùng vừa click hay HTTP vừa hoàn thành.
- Nếu comparator trả `true`, thay đổi đó có thể **không được lưu và không được thông báo** tới các consumer.
- Một `computed` có thể được đánh giá **theo nhu cầu**; không nên suy luận rằng mỗi lệnh `set` đều khiến nó chạy ngay lập tức.
- `effect` cũng không phải sổ ghi lịch sử mọi lần `set`: thời điểm chạy phụ thuộc quá trình lập lịch/ổn định của Angular.

Vì thế, lựa chọn equality là một phần của **hợp đồng dữ liệu**, không chỉ là thủ thuật tối ưu hiệu năng.

## 2. Equality mặc định `Object.is`: giá trị nguyên thủy và object

`Object.is` gần giống phép so sánh nghiêm ngặt `===`, nhưng khác ở một vài trường hợp như `NaN` và dấu của số không.

```ts
console.log(Object.is(5, 5));       // true
console.log(Object.is('A', 'A'));   // true
console.log(Object.is(NaN, NaN));   // true
console.log(Object.is(+0, -0));     // false

const a = { id: 'A' };
const b = { id: 'A' };

console.log(Object.is(a, b));       // false: khác tham chiếu
console.log(Object.is(a, a));       // true: cùng tham chiếu
```

Đối với array hoặc object, mặc định Angular không tự so sánh sâu các phần tử:

```ts
import { signal } from '@angular/core';

const ids = signal<readonly string[]>(['A']);

const oldReference = ids();

ids.set(['A']); // Array mới, khác tham chiếu.
console.log(ids() === oldReference); // false
```

Mặc dù hai array chứa cùng một chuỗi, chúng là **hai object khác nhau**. Việc cập nhật bằng một array mới sẽ được coi là thay đổi theo `Object.is`.

Bảng tóm tắt:

| Giá trị cũ | Giá trị mới | `Object.is` | Có thể có thay đổi nghiệp vụ? |
| --- | --- | --- | --- |
| `'idle'` | `'idle'` | `true` | Có thể là sự kiện lặp, nhưng không phải state khác |
| `1` | `2` | `false` | Có |
| `NaN` | `NaN` | `true` | Thường không |
| `{ id: 'A' }` | Object **mới** `{ id: 'A' }` | `false` | Chưa chắc |
| Array `['A']` | Array **mới** `['A']` | `false` | Chưa chắc |
| Một object bị sửa tại chỗ | Chính object đó | `true` | **Có thể có, và dễ bị bỏ sót** |

Dòng cuối đặc biệt quan trọng: không nên dựa vào comparator để bù cho việc cập nhật state **bằng mutation**.

## 3. Viết equality function cho một danh sách ID thực sự chỉ quan tâm nội dung

Angular cho phép truyền một comparator qua tùy chọn `{ equal }` khi tạo writable Signal:

```ts
import { signal } from '@angular/core';

function sameStringSequence(
  previous: readonly string[],
  current: readonly string[],
): boolean {
  return previous.length === current.length
    && previous.every((value, index) => value === current[index]);
}

const selectedCourseIds = signal<readonly string[]>([], {
  equal: sameStringSequence,
});

selectedCourseIds.set(['angular']);
selectedCourseIds.set(['angular']); // Cùng nội dung, bị coi là không đổi.
selectedCourseIds.set(['angular', 'rxjs']); // Khác nội dung, được lưu.
```

Comparator này hợp lý vì **toàn bộ dữ liệu của Signal là một dãy string** và thứ tự phần tử có ý nghĩa. Nó không cần tìm hiểu các thuộc tính khác của một object khóa học.

Nếu thứ tự không có ý nghĩa, một cấu trúc `Set` hoặc phép so sánh theo tập hợp có thể hợp lý hơn. Nhưng đừng tùy ý sắp xếp hoặc biến đổi hai array ngay trong comparator nếu điều đó thay đổi dữ liệu đầu vào hoặc tốn nhiều chi phí. Hãy xác định trước liệu các ID trùng có hợp lệ và liệu thứ tự có cần được giữ.

### Kiểm tra hành vi `set` khi equal trả `true`

```ts
import { computed, signal } from '@angular/core';

const ids = signal<readonly string[]>(['A'], {
  equal: sameStringSequence,
});

let calculations = 0;
const count = computed(() => {
  calculations += 1;
  return ids().length;
});

const firstReference = ids();

console.log(count()); // 1; calculations = 1

ids.set(['A']);
console.log(ids() === firstReference); // true
console.log(count());                 // 1
console.log(calculations);            // 1

ids.set(['A', 'B']);
console.log(count());                 // 2
console.log(calculations);            // 2
```

Ở lần `set(['A'])` thứ hai, Angular có thể giữ nguyên giá trị trước vì comparator xác định dữ liệu là tương đương. Do đó `computed` không phải tính lại chỉ vì caller cấp phát array mới. Điều này hữu ích khi nguồn dữ liệu thường tạo bản sao nội dung không thay đổi.

**Đổi lại, bạn đang khẳng định:** nếu `sameStringSequence(a,b) === true`, mọi consumer của `ids` đều có thể an toàn dùng dữ liệu cũ. Chỉ nên áp dụng khi khẳng định ấy đúng.

## 4. Comparator tốt phải phản ánh đầy đủ ý nghĩa của Signal

Về mặt thiết kế, một equality function nên thỏa các đặc tính gần với quan hệ tương đương:

- **Thuần và không có side effect:** cùng cặp đầu vào phải cho cùng kết quả, không sửa object, không gọi HTTP hay ghi Signal.
- **Phản xạ:** `equal(x, x)` thường nên là `true`.
- **Đối xứng:** `equal(a, b)` phải cùng kết quả với `equal(b, a)`.
- **Bắc cầu:** nếu `a` tương đương `b`, `b` tương đương `c` thì `a` cũng phải tương đương `c`.
- **Đầy đủ ngữ nghĩa:** nếu comparator nói “bằng nhau”, dữ liệu mới không được chứa một thay đổi mà consumer cần nhìn thấy.
- **Chi phí phù hợp:** phép so sánh không được đắt hơn lợi ích do bớt tính toán/render.

Ví dụ một comparator **không đủ ngữ nghĩa**:

```ts
interface Course {
  readonly id: string;
  readonly title: string;
  readonly price: number;
}

const sameCourseId = (a: Course, b: Course) => a.id === b.id;
```

Nếu Signal chỉ biểu diễn **ID định danh** của khóa học đang chọn, hãy lưu `string` ID thay vì cả `Course`. Nhưng nếu Signal biểu diễn **chi tiết khóa học**, comparator trên là sai: khi `title` hoặc `price` thay đổi mà `id` giữ nguyên, consumer có thể tiếp tục thấy tên và giá cũ.

```ts
import { signal } from '@angular/core';

const course = signal<Course>({
  id: 'A',
  title: 'Angular căn bản',
  price: 100,
}, {
  equal: sameCourseId, // Không an toàn cho toàn bộ Course.
});

course.set({
  id: 'A',
  title: 'Angular nâng cao',
  price: 150,
});

console.log(course().title); // Vẫn có thể là: Angular căn bản
console.log(course().price); // Vẫn có thể là: 100
```

Lỗi không nằm ở Angular; comparator đã bảo Angular rằng hai object Course **có thể thay thế nhau ở mọi consumer** trong khi dữ liệu thực tế không tương đương.

### Quy tắc thiết kế

**Nếu chỉ quan tâm ID, hãy tạo Signal chứa ID.** Nếu cần cả object, hãy dùng immutable update và `Object.is`, hoặc so sánh đầy đủ những trường có ý nghĩa đối với **tất cả consumer của Signal**.

Không nên dùng equality được thiết kế cho một widget để chặn cập nhật **state gốc dùng chung** cho toàn màn hình.

## 5. Rủi ro bỏ qua thay đổi trạng thái, lỗi và quyền truy cập

State nghiệp vụ thường chứa nhiều hơn dữ liệu hiển thị chính. Một phép so sánh theo `items.length` có thể vô tình loại những chuyển đổi quan trọng.

```ts
import { signal } from '@angular/core';

type LoadStatus = 'idle' | 'loading' | 'loaded' | 'error';

interface LoadState {
  readonly status: LoadStatus;
  readonly items: readonly string[];
  readonly errorMessage: string | null;
  readonly requestId: string | null;
}

const state = signal<LoadState>({
  status: 'loading',
  items: [],
  errorMessage: null,
  requestId: 'request-1',
}, {
  // SAI: chỉ so sánh số phần tử.
  equal: (previous, current) =>
    previous.items.length === current.items.length,
});

state.set({
  status: 'error',
  items: [],
  errorMessage: 'Không thể kết nối máy chủ',
  requestId: 'request-1',
});

console.log(state().status); // Vẫn là 'loading'!
```

Vì hai danh sách đều rỗng, comparator trả `true` và bỏ qua **toàn bộ state mới**. UI có thể tiếp tục hiện spinner, không bao giờ hiện thông báo lỗi.

Các thay đổi có ý nghĩa không được bỏ sót:

| Thay đổi | Comparator nguy hiểm | Hậu quả |
| --- | --- | --- |
| `loading → error` | Chỉ so sánh số dòng dữ liệu | UI kẹt ở trạng thái đang tải |
| Request A → request B | Bỏ qua `requestId` nếu cần theo dõi từng lượt | Mất trạng thái lượt request mới |
| Quyền `canEdit: true → false` | Chỉ so sánh ID người dùng | UI còn hiện hành động không nên cho phép |
| Tên khóa học thay đổi | Chỉ so sánh `course.id` | Hiển thị dữ liệu cũ |
| Thứ tự danh sách thay đổi | So sánh theo tập hợp không xét thứ tự | UI không đổi thứ tự |
| Lỗi mới với cùng mã lỗi | So sánh chỉ `error.code` | Không thể biết lần lỗi mới xảy ra nếu nghiệp vụ yêu cầu |

Với dữ liệu quyền truy cập, **backend vẫn phải kiểm soát quyền thực sự**. Một comparator đúng không phải cơ chế bảo mật; comparator sai còn làm giao diện bị stale, gây hiểu nhầm và có thể làm lộ nút chức năng không phù hợp.

### Một trường hợp tinh tế: retry cùng query

Nếu người dùng nhấn “Thử lại” cho cùng một truy vấn, trạng thái có thể chuyển từ `error` sang `loading` dù `query` không đổi. Comparator chỉ dựa trên `query` sẽ chặn chuyển trạng thái này. Nếu nghiệp vụ cần theo dõi từng lượt retry, có thể mô hình hóa một `attemptId` hoặc action riêng thay vì bỏ qua sự kiện do payload lặp.

## 6. Mutation tại chỗ: equality không thể tái tạo ảnh chụp quá khứ

Nguy cơ thứ hai là **cập nhật object đã có**, rồi chuyển lại cùng tham chiếu:

```ts
import { signal } from '@angular/core';

interface Cart {
  items: string[];
  total: number;
}

const cart = signal<Cart>({
  items: ['Angular'],
  total: 100,
});

const sameObject = cart();

// Không nên:
sameObject.items.push('RxJS');
sameObject.total = 180;
cart.set(sameObject);

console.log(cart().items); // ['Angular', 'RxJS']
```

Có thể nhìn thấy object bị thay đổi nếu đọc thủ công `cart()`, nhưng Angular **không nhận được một thay đổi bằng tham chiếu mới**, nên các `computed`/template phụ thuộc không được đảm bảo cập nhật theo kỳ vọng.

Ngay cả comparator so sánh sâu cũng **không cứu được** nếu object cũ đã bị sửa tại chỗ: cả tham chiếu `previous` lẫn `current` có thể trỏ đến cùng object đã bị thay đổi. Không còn một snapshot quá khứ độc lập để đem ra so sánh.

Cách đúng là cập nhật bất biến:

```ts
const cart = signal<Cart>({
  items: ['Angular'],
  total: 100,
});

cart.update(previous => ({
  ...previous,
  items: [...previous.items, 'RxJS'],
  total: 180,
}));
```

Trong trường hợp này:

1. Object cũ không bị sửa.
2. Object mới có tham chiếu mới.
3. Với `Object.is` mặc định, Angular nhận thấy state thay đổi.
4. Consumer có thể đọc được snapshot mới nhất và so sánh chuyển đổi một cách có ý nghĩa.

Dùng `readonly` trong TypeScript giúp mô tả ý định không sửa trực tiếp, nhưng không tự đóng băng object lúc runtime. Khi cần bảo vệ sâu, hãy dùng mô hình immutable state và quy ước code rõ ràng; không giả định chỉ `readonly` sẽ chặn mọi mutation.

## 7. Đặt equality ở `computed` khi chỉ một góc nhìn cần bỏ qua thay đổi

Một chiến lược an toàn thường là: **giữ state gốc đúng và đầy đủ**, dùng equality tùy chỉnh ở **giá trị dẫn xuất dành riêng cho một mục đích**.

Giả sử state gốc chứa danh sách khóa học đủ ID, tiêu đề và giá. Một widget phụ chỉ cần **dãy ID theo thứ tự** để theo dõi sự thay đổi thành viên:

```ts
import { computed, signal } from '@angular/core';

interface Course {
  readonly id: string;
  readonly title: string;
  readonly price: number;
}

const courses = signal<readonly Course[]>([
  { id: 'A', title: 'Angular', price: 100 },
]);

function sameIds(
  previous: readonly string[],
  current: readonly string[],
): boolean {
  return previous.length === current.length
    && previous.every((id, index) => id === current[index]);
}

const courseIds = computed<readonly string[]>(
  () => courses().map(course => course.id),
  { equal: sameIds },
);

const courseTitles = computed(
  () => courses().map(course => course.title),
);
```

Khi dữ liệu cập nhật giá/tiêu đề nhưng ID không đổi:

```ts
courses.set([
  { id: 'A', title: 'Angular nâng cao', price: 150 },
]);

console.log(courses()[0].title);     // Angular nâng cao
console.log(courseTitles()[0]);      // Angular nâng cao
console.log(courseIds());            // ['A']
```

Ở đây `courses` được cập nhật vì object/array mới. `courseTitles` nhận tiêu đề mới. Nhưng `courseIds` được phép xem dãy `['A']` mới là tương đương với `['A']` cũ, bởi **toàn bộ hợp đồng của giá trị dẫn xuất này chỉ là các ID**.

Không nên dùng `courseIds` để hiển thị tiêu đề/giá vì những thông tin đó **không có trong hợp đồng của nó**. Nếu một consumer cần cả các thuộc tính khác, hãy đọc `courses` hoặc tạo một `computed` có cấu trúc và phép so sánh phù hợp.

### Equality trên `computed` không hủy phép tính ở phía nguồn

`computed` chỉ có thể so sánh giá trị mới sau khi cần tính ra giá trị đó. Nếu state gốc đổi, phép tính `courses().map(...)` vẫn có thể phải chạy để biết danh sách ID có thay đổi không. Comparator giúp tránh **lan truyền thay đổi không có ý nghĩa tới consumer phía sau**, chứ không làm mọi phép tính upstream biến mất.

Vì thế, nếu hàm tính dẫn xuất quá đắt, cần xem lại mô hình state, tách feature và cách biểu diễn dữ liệu, không chỉ thêm comparator.

## 8. So sánh số gần đúng: rủi ro của ngưỡng sai khác

Một cám dỗ phổ biến là cho hai số thực “bằng nhau” nếu chênh lệch dưới một ngưỡng:

```ts
const closeEnough = (a: number, b: number) =>
  Math.abs(a - b) < 0.1;
```

Hàm này **không bắc cầu**. Ví dụ:

```ts
console.log(closeEnough(1.00, 1.06)); // true
console.log(closeEnough(1.06, 1.12)); // true
console.log(closeEnough(1.00, 1.12)); // false
```

Điều này làm kết quả phụ thuộc vào **giá trị gần nhất được chấp nhận**, và có thể tạo hành vi khó giải thích ở chuỗi cập nhật cảm biến. Dùng ngưỡng ở **state gốc** còn nguy hiểm hơn khi downstream cần giá trị chính xác để tính toán.

Một cách rõ nghĩa hơn là tách **giá trị đo thực tế** và **giá trị hiển thị đã lượng tử hóa**:

```ts
import { computed, signal } from '@angular/core';

const temperatureCelsius = signal(24.04);

// Đây là đại lượng hiển thị theo bước 0.1 độ C.
const displayedTemperature = computed(
  () => Math.round(temperatureCelsius() * 10) / 10,
);

temperatureCelsius.set(24.08);

console.log(temperatureCelsius());  // 24.08
console.log(displayedTemperature()); // 24.1
```

`displayedTemperature` trả lời câu hỏi **“số được hiển thị với một chữ số thập phân là gì?”** và vẫn dùng equality mặc định cho giá trị đã làm tròn. Ngược lại, `temperatureCelsius` vẫn giữ được giá trị chính xác mà các consumer phân tích cần.

Nếu nghiệp vụ thực sự cần lọc nhiễu/hysteresis của cảm biến, hãy mô hình hóa **quy tắc lọc tín hiệu** rõ ràng, có trạng thái và kiểm thử các ngưỡng vào/ra. Không tùy tiện biến một quy tắc lọc nhiễu thành khái niệm “bằng nhau” của toàn bộ state.

## 9. Khi nào nên dùng deep equality, và khi nào không?

So sánh sâu có thể hữu ích khi dữ liệu nhỏ, bất biến và việc tạo object mới diễn ra thường xuyên dù nội dung không đổi. Tuy nhiên nó có chi phí tỷ lệ với kích thước dữ liệu và có thể làm luồng cập nhật chậm hơn.

```ts
interface Filter {
  readonly query: string;
  readonly level: 'all' | 'beginner' | 'advanced';
  readonly includeArchived: boolean;
}

function sameFilter(a: Filter, b: Filter): boolean {
  return a.query === b.query
    && a.level === b.level
    && a.includeArchived === b.includeArchived;
}
```

Ở đây so sánh **từng trường có tên** rõ ràng và phù hợp vì Filter nhỏ và các trường đều được xét. Nó thường dễ review hơn một phép deep comparison chung.

Không nên dùng một cách máy móc:

```ts
// Phản ví dụ: không nên mặc định dùng làm comparator chung.
const equalByJson = (a: unknown, b: unknown) =>
  JSON.stringify(a) === JSON.stringify(b);
```

Các rủi ro:

- Chi phí tạo chuỗi lớn khi object sâu hoặc cập nhật thường xuyên.
- Một số giá trị như `undefined`, function hoặc các kiểu dữ liệu đặc biệt không được serialize theo cách bạn kỳ vọng.
- Thứ tự thuộc tính và cấu trúc dữ liệu có thể ảnh hưởng chuỗi thu được.
- Tham chiếu vòng tròn khiến `JSON.stringify` lỗi.
- Không giải quyết được mutation tại chỗ nếu cả hai tham chiếu đều trỏ tới cùng object đã bị sửa.

Nếu có một tập dữ liệu rất lớn, so sánh O(n) mỗi lần `set()` có thể đắt hơn việc recompute một giá trị dẫn xuất nhỏ. Hãy đo bằng test/profiler trong tình huống thực tế, không coi deep equality là tối ưu tự động.

### Khi nào `Object.is` mặc định là lựa chọn tốt?

Với state bất biến, `Object.is` thường là mặc định an toàn, dễ hiểu, chi phí thấp. Mỗi thay đổi nghiệp vụ tạo object mới; các `computed` nhỏ hoặc selector có thể dẫn xuất phần thực sự cần hiển thị.

Chỉ thêm custom equality sau khi đã trả lời được:

1. **Dữ liệu nào tương đương về ngữ nghĩa?**
2. **Mọi consumer của Signal có chấp nhận dùng lại giá trị cũ không?**
3. **Chi phí so sánh có thấp hơn chi phí tránh được không?**
4. **Test nào chứng minh những thay đổi quan trọng không bị chặn?**

## 10. Ví dụ Angular: state gốc giữ đầy đủ, equality ở góc nhìn ID

Ví dụ dưới xây dựng màn hình tìm kiếm khóa học. Người dùng thay đổi truy vấn qua Reactive Forms; `switchMap` hủy request cũ; một request lỗi trở thành **state lỗi** nhưng luồng input vẫn sống. Angular Signal lưu **đầy đủ** state, còn `computed` với `equal` chỉ ổn định dãy ID dành cho widget phụ.

Endpoint `/api/courses` là minh họa; ứng dụng cần cấu hình `provideHttpClient()`.

```ts
import { HttpClient } from '@angular/common/http';
import { Component, DestroyRef, computed, inject, signal } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  catchError, concat, distinctUntilChanged,
  map, of, startWith, switchMap,
} from 'rxjs';

interface Course {
  readonly id: string;
  readonly title: string;
  readonly level: 'beginner' | 'advanced';
}

type LoadState =
  | { readonly status: 'idle'; readonly courses: readonly Course[]; readonly error: null }
  | { readonly status: 'loading'; readonly courses: readonly Course[]; readonly error: null }
  | { readonly status: 'loaded'; readonly courses: readonly Course[]; readonly error: null }
  | { readonly status: 'error'; readonly courses: readonly Course[]; readonly error: string };

function sameStringSequence(
  a: readonly string[],
  b: readonly string[],
): boolean {
  return a.length === b.length
    && a.every((value, index) => value === b[index]);
}

@Component({
  selector: 'app-courses-with-equality',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <label for="query">Tìm khóa học</label>
    <input id="query" [formControl]="queryControl" />

    @if (state().status === 'loading') {
      <p>Đang tải...</p>
    }
    @if (state().status === 'error') {
      <p role="alert">{{ state().error }}</p>
    }
    <p>Số ID trong kết quả: {{ courseIds().length }}</p>
    <ul>
      @for (course of state().courses; track course.id) {
        <li>{{ course.title }} ({{ course.level }})</li>
      }
    </ul>
  `,
})
export class CoursesWithEqualityComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  readonly queryControl = new FormControl('', { nonNullable: true });

  // Source of truth: mặc định Object.is, cập nhật state bất biến.
  readonly state = signal<LoadState>({
    status: 'idle',
    courses: [],
    error: null,
  });

  // Chỉ widget đọc dãy ID được hưởng custom equality.
  readonly courseIds = computed<readonly string[]>(
    () => this.state().courses.map(course => course.id),
    { equal: sameStringSequence },
  );

  constructor() {
    this.queryControl.valueChanges.pipe(
      startWith(this.queryControl.value),
      map(query => query.trim()),
      distinctUntilChanged(),
      switchMap(query => {
        if (!query) {
          return of<LoadState>({
            status: 'idle', courses: [], error: null,
          });
        }

        return concat(
          of<LoadState>({
            status: 'loading', courses: [], error: null,
          }),
          this.http.get<readonly Course[]>('/api/courses', {
            params: { q: query },
          }).pipe(
            map((courses): LoadState => ({
              status: 'loaded', courses, error: null,
            })),
            catchError(() => of<LoadState>({
              status: 'error',
              courses: [],
              error: 'Không thể tải danh sách khóa học',
            })),
          ),
        );
      }),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(nextState => this.state.set(nextState));
  }
}
```

### Tại sao equality đặt ở `courseIds` mà không ở `state`?

Giả sử API trả cùng một khóa học `id='A'` nhưng đổi tiêu đề từ “Angular căn bản” sang “Angular chuyên sâu”:

- `state` nhận object/array **mới**, nên giao diện đọc `state().courses` thấy tên mới.
- `courseIds` vẫn là `['A']`; comparator được phép xem hai dãy ID là tương đương.
- Widget chỉ đọc số ID không cần bị xem là có thay đổi về danh sách ID.
- Nếu đặt comparator `sameIds` trên toàn `state`, tiêu đề, trạng thái `loading/error` và những thay đổi khác có thể bị chặn.

Việc xử lý lỗi nằm **trong nhánh HTTP** của `switchMap`, nên một lần thất bại không kết thúc luồng `valueChanges`. `takeUntilDestroyed` đặt sau `switchMap` giúp hủy cả subscription HTTP hiện tại khi component bị hủy.

**Ranh giới nghiệp vụ:** Equality giúp tránh thông báo dư thừa, nhưng **không hủy request** và **không lọc kết quả lỗi**. `switchMap` và `catchError` làm các công việc đó theo hợp đồng riêng.

## 11. Kết hợp Signals với RxJS: `distinctUntilChanged` không giống `equal`

Một Observable RxJS có thể lọc các giá trị liên tiếp bằng `distinctUntilChanged`:

```ts
import { distinctUntilChanged, map } from 'rxjs';

// filters$ là Observable<Filter> do ứng dụng cung cấp.
const normalizedQueries$ = filters$.pipe(
  map(filter => filter.query.trim()),
  distinctUntilChanged(),
);
```

Các giá trị query giống nhau liên tiếp bị lọc **trong subscription của pipeline đó**. Nhưng Observable upstream vẫn có thể phát các giá trị giống nhau, và **consumer khác** không dùng operator ấy vẫn nhận chúng.

Ngược lại, equality của Signal quyết định **có cập nhật giá trị trong chính Signal hay không**:

| Cơ chế | Equality đặt ở đâu? | Ảnh hưởng |
| --- | --- | --- |
| `signal(initial, { equal })` | Nguồn state Signal | Có thể chặn việc lưu và thông báo giá trị mới ở nguồn |
| `computed(() => ..., { equal })` | Giá trị dẫn xuất | Giữ nguyên góc nhìn dẫn xuất nếu kết quả tương đương |
| `distinctUntilChanged(compare)` | Một pipeline Observable | Chỉ lọc `next` cho những subscriber của pipeline đó |
| NgRx selector/memoization | Giá trị được chọn từ Store | Tránh tính/phát dẫn xuất không cần thiết theo quy tắc selector/store |

### `toObservable`: không phải nhật ký mọi thao tác Signal

```ts
import { Injectable, signal } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';

@Injectable()
export class CountInterop {
  readonly count = signal(0);
  // Class được Angular tạo trong injection context phù hợp.
  readonly count$ = toObservable(this.count);
}
```

`toObservable(count)` giúp pipeline RxJS tiêu thụ Signal. Nó cần một injection context thích hợp (hoặc `Injector` được truyền qua options), như thuộc tính được khởi tạo trong service Angular ở trên. Cơ chế này dựa trên quá trình theo dõi và ổn định của Angular; nhiều lần `count.set(...)` đồng bộ trong một lượt có thể **không trở thành mỗi giá trị `next` riêng biệt**. Nếu custom equality đã loại một cập nhật ở `count`, `count$` cũng không có cách tự khôi phục thông báo đó.

Nếu cần quan sát **từng hành động**, chẳng hạn người dùng nhấn “Lưu” hai lần liên tiếp với cùng payload, đừng dùng Signal equality để biểu diễn sự kiện. Hãy dùng `Subject` sự kiện, action NgRx hoặc một event source có hợp đồng lưu vết riêng.

### `toSignal`: giá trị mới nhất từ Observable

`toSignal(source$, ...)` chuyển Observable thành Signal và quản lý subscription theo injection context thích hợp. Nó thích hợp để hiển thị **trạng thái mới nhất**, không mặc nhiên là công cụ đếm mọi sự kiện upstream. Khi upstream HTTP có thể lỗi, hãy chuyển lỗi thành state hợp lệ trong pipeline trước khi expose Signal nếu UI cần tiếp tục hoạt động.

Tránh dùng đồng thời nhiều lớp lọc equality không được tài liệu hóa: `distinctUntilChanged` ở RxJS, equality ở Signal và một comparator của NgRx có thể khiến việc truy ngược **vì sao update bị bỏ qua** trở nên khó khăn.

## 12. NgRx và thay đổi state: selector không thay thế hợp đồng bất biến

Trong NgRx, reducer tạo state mới dựa trên action. Selector cung cấp giá trị dẫn xuất từ state, thường có cơ chế memoization giúp tránh tính lại khi đầu vào chưa đổi. Nhưng nếu reducer **mutate object cũ**, selector cũng có thể không phát hiện thay đổi đúng cách.

Ví dụ thiết kế đúng:

```ts
interface CatalogState {
  readonly courses: readonly Course[];
  readonly status: 'idle' | 'loading' | 'loaded' | 'error';
}

function withUpdatedCourse(
  state: CatalogState,
  updated: Course,
): CatalogState {
  return {
    ...state,
    courses: state.courses.map(course =>
      course.id === updated.id ? updated : course,
    ),
  };
}
```

Hàm minh họa trả một snapshot mới; không sửa trực tiếp `state.courses`. Trong một feature NgRx thật, logic tương tự nằm trong reducer thuần của action cập nhật.

Nếu cần một selector chỉ lấy danh sách ID:

```ts
// Khái niệm selector: dữ liệu của selector chỉ gồm các ID.
const selectIds = (state: CatalogState) =>
  state.courses.map(course => course.id);
```

Dữ liệu đầu ra này có hợp đồng nhỏ hơn `CatalogState`, tương tự `computed` trả `courseIds`. Nếu muốn tối ưu việc phát lại danh sách ID, cân nhắc memoization/so sánh tại **selector đọc ID**, không thay đổi quy tắc bình đẳng của **toàn Store** theo một nhu cầu widget.

Một action `loadRequested` lặp lại với cùng query có thể là **hai lần thử hợp lệ**. Nếu cần phân biệt từng attempt hoặc kiểm thử các chuyển đổi, theo dõi action/request ID riêng thay vì trông chờ selector trạng thái nhận mọi lần dispatch cùng payload.

## 13. Kiểm thử equality: phải có cả ca “bằng” và ca “khác”

Một comparator chỉ được xem là đúng khi có kiểm thử theo **ý nghĩa dữ liệu**. Chỉ kiểm tra `equal(a,a)` là quá yếu; cần những ví dụ mà một trường quan trọng thay đổi trong khi các trường còn lại giữ nguyên.

### 13.1. Kiểm thử comparator thuần

```ts
describe('sameStringSequence', () => {
  it('coi hai dãy ID cùng nội dung, cùng thứ tự là bằng nhau', () => {
    expect(sameStringSequence(['A', 'B'], ['A', 'B'])).toBeTrue();
  });

  it('không bỏ qua đổi thứ tự', () => {
    expect(sameStringSequence(['A', 'B'], ['B', 'A'])).toBeFalse();
  });

  it('không bỏ qua thêm hoặc xóa phần tử', () => {
    expect(sameStringSequence(['A'], ['A', 'B'])).toBeFalse();
    expect(sameStringSequence(['A', 'B'], ['A'])).toBeFalse();
  });

  it('không so sánh theo tập hợp khi có ID trùng', () => {
    expect(sameStringSequence(['A', 'A'], ['A', 'B'])).toBeFalse();
  });
});
```

Đây là các test cho **quy tắc logic**. Nếu thay dãy ID bằng object `Course`, cần thêm các ca thay đổi `title`, `price`, `level`, quyền và trạng thái liên quan.

### 13.2. Kiểm thử Signal có giữ hay bỏ bản cập nhật?

```ts
import { computed, signal } from '@angular/core';

it('không tính lại derived count với dãy ID tương đương', () => {
  const ids = signal<readonly string[]>(['A'], {
    equal: sameStringSequence,
  });

  let computations = 0;
  const count = computed(() => {
    computations += 1;
    return ids().length;
  });

  expect(count()).toBe(1);
  expect(computations).toBe(1);

  const original = ids();
  ids.set(['A']);

  expect(ids()).toBe(original);
  expect(count()).toBe(1);
  expect(computations).toBe(1);

  ids.set(['A', 'B']);
  expect(count()).toBe(2);
  expect(computations).toBe(2);
});
```

`computed` trong test được đọc ở các điểm xác định; vì nó có thể tính lười, test không giả định callback sẽ chạy **ngay lúc `set`**. Sự xác nhận đáng tin là giá trị và số lần tính được quan sát khi đọc.

### 13.3. Kiểm thử lỗi comparator làm rơi state quan trọng

```ts
import { signal } from '@angular/core';

it('minh họa comparator sai có thể nuốt trạng thái lỗi', () => {
  type State = {
    readonly status: 'loading' | 'error';
    readonly items: readonly string[];
  };

  const state = signal<State>({
    status: 'loading', items: [],
  }, {
    // Comparator sai: cố tình bỏ qua status.
    equal: (a, b) => a.items.length === b.items.length,
  });

  state.set({
    status: 'error', items: [],
  });

  // Test này minh họa BUG, không phải hành vi nên triển khai.
  expect(state().status).toBe('loading');
});
```

Bài test chỉ ra vì sao không nên tối ưu state gốc bằng comparator rút gọn. Một bài kiểm thử thực tế phải diễn đạt kỳ vọng **đúng**: `loading → error` được nhận thấy, và nên thất bại nếu comparator bỏ qua `status`.

### 13.4. Kiểm thử Angular UI vẫn cập nhật tên khi ID không đổi

Với component ở phần 10, dùng `TestBed` và một service HTTP giả:

1. Tạo component, subscribe nguồn HTTP kiểm thử hoặc cấu hình `provideHttpClientTesting()`.
2. Thực hiện truy vấn trả khóa học `id='A', title='Angular căn bản'`.
3. Xác nhận template hiện `Angular căn bản` và `courseIds()` là `['A']`.
4. Thực hiện truy vấn mới trả `id='A', title='Angular chuyên sâu'`.
5. Xác nhận `state().courses[0].title` và template đổi thành `Angular chuyên sâu`.
6. Xác nhận `courseIds()` vẫn là dãy `['A']` theo hợp đồng ID, không dùng nó để suy ra tiêu đề.
7. Tạo một request lỗi với cùng danh sách rỗng và xác nhận status được cập nhật thành `error`, không kẹt ở `loading`.

Bài test nên xác nhận **UI và state gốc**, không chỉ giá trị dẫn xuất mà comparator được thiết kế để giữ nguyên. Nếu màn hình có thao tác tìm kiếm bất đồng bộ, bổ sung assertion hủy request cũ bằng `HttpTestingController` hoặc thời gian ảo của RxJS.

### 13.5. Property-based test nếu comparator được tái sử dụng rộng

Với một comparator phức tạp, có thể sinh nhiều cặp dữ liệu để kiểm tra các tính chất:

```ts
// Pseudo-code của tính chất cần kiểm:
// for all a, b, c:
// equal(a, a) === true
// equal(a, b) === equal(b, a)
// if equal(a, b) && equal(b, c), then equal(a, c)
// equal(a, b) === true ⇒ mọi consumer thấy a/b là thay thế an toàn
```

Ba tính chất đầu có thể kiểm tra bằng dữ liệu sinh tự động. Tính chất cuối đòi hỏi **kiến thức nghiệp vụ**: không thể chứng minh chỉ bằng phép so sánh kiểu dữ liệu nếu bạn chưa định nghĩa field nào có ý nghĩa.

## 14. Hướng dẫn chẩn đoán khi UI không cập nhật

Khi một Angular component có Signal nhưng giao diện giữ dữ liệu cũ, đừng lập tức gọi `markForCheck`, `detectChanges` hoặc thêm nhiều `effect`. Trước hết kiểm tra **nguồn dữ liệu và equality**:

1. **Nguồn có nhận dữ liệu mới không?** HTTP/Store/service đã có response mới chưa?
2. **Có cập nhật bất biến không?** `set`/`update` có trả object hoặc array mới khi nội dung thay đổi không?
3. **Signal đang dùng comparator nào?** Mặc định `Object.is` hay `{ equal: ... }` tùy chỉnh?
4. **Comparator đã bỏ qua trường quan trọng?** Ví dụ `status`, `errorMessage`, `title`, `sortOrder`, `permissions`, `attemptId`.
5. **Bản thân `computed` có dùng `equal`?** Một góc nhìn có thể giữ giá trị cũ trong khi state gốc đã đổi đúng.
6. **Consumer thực sự đọc Signal nào?** Template có đọc `state()` hay chỉ đọc một `computed` đã loại thông tin cần thiết?
7. **Có lớp lọc RxJS/NgRx khác?** `distinctUntilChanged`, selector memoization hoặc một phép lọc upstream có thể đã chặn `next`.
8. **Có vấn đề lifecycle?** Request cũ có bị `switchMap` hủy; `AsyncPipe`/`takeUntilDestroyed` đã đóng subscription khi component bị hủy?
9. **Test có dữ liệu phản ví dụ?** Phải kiểm tra thay đổi `loading → error`, tên đổi cùng ID và quyền giảm dù danh sách không đổi.

### Checklist để review một equality function

| Câu hỏi | Dấu hiệu đạt | Dấu hiệu rủi ro |
| --- | --- | --- |
| Tập dữ liệu so sánh là gì? | Có kiểu và hợp đồng rõ ràng | `unknown`, JSON serialize tùy tiện |
| Những field nào là quan trọng? | Đã xét đầy đủ hoặc derived type chỉ có field cần xét | Chỉ so `id`/`length` cho toàn state |
| Comparator có thuần không? | Không mutation, không side effect, ổn định | Dùng `Date.now()`, cập nhật state trong `equal` |
| State có bất biến không? | `set`/`update` tạo snapshot mới | Sửa object rồi `set` lại cùng ref |
| Dữ liệu có nặng không? | Chi phí phép so sánh phù hợp tần suất cập nhật | Deep compare mảng lớn mỗi animation frame |
| Có thể bỏ event lặp không? | Đó thật sự là state cần suy giảm cập nhật | Mỗi click/retry phải được ghi nhận |
| Tầng nào nên áp dụng? | `computed`/selector chuyên biệt nếu chỉ UI cần | Equality toàn state gốc do một widget yêu cầu |
| Test có bảo vệ thay đổi quan trọng? | Có ca status/error/title/permissions/thứ tự | Chỉ test hai object giống nhau |
| Có nhiều lớp lọc? | Đã ghi rõ nhiệm vụ từng lớp | Equality + distinct + selector không rõ owner |

## 15. Bài tập thực hành: ranh giới bằng nhau của catalog

Một hệ thống học tập có danh sách khóa học và trạng thái tải:

```ts
interface Course {
  readonly id: string;
  readonly title: string;
  readonly price: number;
}

type Status = 'idle' | 'loading' | 'loaded' | 'error';

interface CatalogState {
  readonly status: Status;
  readonly courses: readonly Course[];
  readonly errorMessage: string | null;
  readonly canEdit: boolean;
}
```

Giả sử các thay đổi xảy ra **độc lập theo thứ tự**:

1. State bắt đầu ở `loading`, `courses=[]`, `errorMessage=null`, `canEdit=true`.
2. HTTP lỗi: chuyển `status='error'`, `errorMessage='Máy chủ không phản hồi'`, danh sách vẫn rỗng.
3. Lượt thử sau thành công: `status='loaded'`, `courses=[{ id:'A', title:'Angular', price:100 }]`, `errorMessage=null`.
4. Một bản cập nhật mới giữ `id='A'` nhưng sửa `title='Angular nâng cao'`, `price=120`.
5. Quyền thay đổi: `canEdit=false` trong khi dữ liệu khóa học giữ nguyên.
6. Người dùng nhấn “Làm mới” hai lần với cùng từ khóa; nghiệp vụ cần ghi nhận **hai lần yêu cầu**.

**Yêu cầu:**

1. Giải thích vì sao comparator chỉ xét `courses.length` không an toàn cho `CatalogState`.
2. Giải thích vì sao comparator chỉ xét `courses[i].id` cũng không phù hợp với state gốc.
3. Thiết kế state gốc dùng equality mặc định và cập nhật bất biến cho các bước 2–5.
4. Tạo `computed` chỉ trả dãy ID để một widget phụ đọc, rồi viết equality so sánh đúng **nội dung và thứ tự ID**.
5. Với `canEdit`, nêu ít nhất một hậu quả nếu equality bỏ qua thay đổi quyền.
6. Với hai sự kiện “Làm mới” có payload giống hệt, vì sao không nên coi equality của Signal là công cụ đếm hai hành động? Đề xuất nguồn sự kiện thích hợp.
7. Viết kiểm thử comparator thuần cho các trường hợp: giống nội dung, đổi thứ tự, thêm/xóa ID.
8. Viết kiểm thử `signal`/`computed` kiểm tra state gốc đổi tiêu đề nhưng dãy ID vẫn tương đương.
9. Nếu kết hợp `toObservable`, `switchMap` và NgRx selector, bạn sẽ đặt câu hỏi nào để xác định **lớp nào làm rơi thông báo**?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Độ dài danh sách không phản ánh chuyển `loading → error` hoặc `canEdit` thay đổi.
2. Cùng ID có thể đổi `title`/`price`, nên equality theo ID làm UI dùng dữ liệu cũ.
3. Dùng `signal<CatalogState>(initial)` với `Object.is` mặc định; mỗi cập nhật trả một object mới, thay các trường phù hợp mà không mutation dữ liệu cũ.
4. `computed(() => state().courses.map(course => course.id), { equal: sameStringSequence })` là hợp lý vì dữ liệu dẫn xuất chỉ gồm dãy ID.
5. UI có thể tiếp tục hiển thị nút sửa, dù backend vẫn phải kiểm tra quyền thực sự.
6. Hai lần bấm là **hai event nghiệp vụ**. Dùng `Subject` sự kiện hoặc action NgRx có lượt/request ID; một Signal chỉ giữ giá trị hiện tại không phải nhật ký hành động.
7. `['A','B']` với `['A','B']` → true; với `['B','A']` → false; với `['A']` → false.
8. Sau cập nhật tiêu đề, `state().courses[0].title` phải đổi; giá trị dẫn xuất chỉ ID vẫn là `['A']`.
9. Kiểm tra lần lượt nguồn action/HTTP, immutable update, comparator của signal, cơ chế ổn định `toObservable`, `distinctUntilChanged`, memoization selector và subscription/cancellation.

</details>

## Ghi nhớ

**Equality function trong Angular Signals là quyết định về ý nghĩa của thay đổi, không chỉ là tối ưu hiệu năng.** `Object.is` mặc định thường an toàn khi state được cập nhật bất biến. Custom `{ equal }` chỉ nên trả `true` khi mọi consumer của Signal có thể dùng giá trị cũ mà không mất thông tin cần thiết. Đặc biệt tránh so sánh thiếu `status`, `error`, quyền, tên/giá hoặc thứ tự dữ liệu; tránh mutation tại chỗ và các ngưỡng gần đúng khó dự đoán. Khi chỉ một widget cần bỏ qua khác biệt không liên quan, đặt equality ở **`computed`/selector dẫn xuất** thay vì chặn thay đổi của state gốc. Với Angular kết hợp RxJS và NgRx, hãy kiểm thử cả ca “không thay đổi” lẫn mọi chuyển đổi nghiệp vụ **bắt buộc được nhìn thấy**.
