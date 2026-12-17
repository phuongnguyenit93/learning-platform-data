# computed cho giá trị có thể tính từ trạng thái nguồn

## Mục tiêu học tập

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, chúng ta tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**. Ứng dụng thường có trạng thái gốc được thay đổi bởi người dùng hoặc dữ liệu bất đồng bộ, đồng thời có những giá trị hoàn toàn **có thể tính ra từ trạng thái đã có**: tổng số sản phẩm, danh sách sau lọc, số tiền đơn hàng, trạng thái nút bấm, tên người được chọn hay điều kiện hiển thị.

Bài học thuộc chương **Giá trị dẫn xuất**, tập trung vào API `computed()` của Angular Signals. Nguyên tắc cốt lõi là: **khi một giá trị có thể tính trực tiếp và thuần túy từ những Signal nguồn, hãy dẫn xuất nó bằng `computed` thay vì tạo thêm một trạng thái có thể ghi rồi tự đồng bộ**. Điều này giảm khả năng dữ liệu lệch nhau, giúp Angular theo dõi dependency và làm rõ nguồn sự thật của ứng dụng.

Sau bài học, bạn có thể:

1. Phân biệt **trạng thái nguồn** (*source state*) với **giá trị dẫn xuất** (*derived state*).
2. Khai báo `computed(() => ...)`, hiểu tính **chỉ đọc**, **tính toán lười (lazy)** và **ghi nhớ kết quả (memoization)**.
3. Giải thích dependency động: Signal nào được đọc trong lần tính gần nhất mới tạo quan hệ phụ thuộc cho lần đó.
4. Viết giá trị lọc, sắp xếp, đếm, tổng tiền và điều kiện UI từ nhiều Signal bằng biểu thức thuần.
5. Cập nhật dữ liệu nguồn theo hướng bất biến để `computed` nhìn thấy thay đổi; tránh `effect` chỉ để copy state.
6. Phân biệt `computed` với `linkedSignal`, `toSignal`, RxJS `map` và NgRx selector.
7. Kiểm thử thay đổi trạng thái, chuyển nhánh dependency, tính thuần và trường hợp dữ liệu rỗng.

## 1. Giá trị nguồn và giá trị dẫn xuất

Xét một trang bán khóa học:

- Danh sách khóa học tải từ backend: `courses`.
- Từ khóa người dùng nhập: `searchTerm`.
- Danh mục được chọn: `category`.
- Danh sách hiển thị sau lọc: `visibleCourses`.
- Số khóa học còn hiển thị: `visibleCount`.

Ba giá trị đầu là **nguồn sự thật** tại phạm vi component. Hai giá trị sau có thể được tính bất kỳ lúc nào từ các nguồn đó, nên **không cần một nơi ghi riêng**.

```mermaid
flowchart TD
  A["courses: Signal<Course[]>"] --> F["visibleCourses: computed"]
  B["searchTerm: Signal<string>"] --> F
  C["category: Signal<string>"] --> F
  F --> N["visibleCount: computed"]
  F --> UI["Template @for"]
  N --> UI2["Nhãn số kết quả"]
```

Ta có thể mô tả bằng một biểu thức:

\[
\text{visibleCourses}=f(\text{courses},\text{searchTerm},\text{category})
\]

Giá trị dẫn xuất là **hàm của các trạng thái nguồn**, không phải một biến cần tự cập nhật sau mọi thay đổi.

### 1.1. Anti-pattern: lưu thêm bản sao của kết quả

```ts
import { signal } from '@angular/core';

interface Course {
  id: string;
  title: string;
  category: string;
}

const courses = signal<Course[]>([]);
const searchTerm = signal('');
const visibleCourses = signal<Course[]>([]);

// Sau mỗi thao tác, người viết phải nhớ gọi hàm này:
function refreshVisibleCourses(): void {
  const term = searchTerm().toLowerCase();

  visibleCourses.set(
    courses().filter(course =>
      course.title.toLowerCase().includes(term)
    )
  );
}
```

Cách này dễ lỗi:

1. `courses.set(...)` được gọi sau HTTP nhưng quên `refreshVisibleCourses()`.
2. Người dùng đổi từ khóa, kết quả dẫn xuất chưa được cập nhật.
3. Component khác cũng sửa `visibleCourses` và làm dữ liệu hiển thị không còn phản ánh nguồn.
4. Khi bổ sung `category`, mọi vị trí cập nhật phải nhớ tính lại điều kiện mới.
5. Cần kiểm thử một loạt trình tự cập nhật phụ thay vì chỉ kiểm thử một hàm dẫn xuất.

Thay vì nhân bản dữ liệu, khai báo quan hệ phụ thuộc:

```ts
import { computed, signal } from '@angular/core';

const courses = signal<readonly Course[]>([]);
const searchTerm = signal('');

const visibleCourses = computed(() => {
  const term = searchTerm().trim().toLocaleLowerCase('vi');

  return courses().filter(course =>
    course.title.toLocaleLowerCase('vi').includes(term)
  );
});
```

Khi `courses` hoặc `searchTerm` thay đổi theo cơ chế Signal, `visibleCourses` được đánh dấu cần cập nhật. Khi nơi tiêu thụ đọc lại nó, Angular sử dụng phép tính hiện tại và trả kết quả tương ứng.

### 1.2. Khi nào cần trạng thái nguồn thật?

| Giá trị | Nguồn hay dẫn xuất? | Biểu diễn thường phù hợp |
| --- | --- | --- |
| Từ khóa do người dùng nhập | Nguồn | `signal('')`, `FormControl` hoặc signal input |
| Danh sách nhận từ API | Nguồn dữ liệu bất đồng bộ đã nhận | `toSignal(httpState$)`, Store hoặc `signal` do chủ sở hữu cập nhật |
| Danh sách đã lọc | Dẫn xuất | `computed(() => ...)` |
| Số phần tử sau lọc | Dẫn xuất | `computed(() => visibleItems().length)` |
| Tổng số tiền của giỏ hàng | Dẫn xuất | `computed(() => cartLines().reduce(...))` |
| Trạng thái “đang tải” của một request | Trạng thái của quá trình bất đồng bộ | Một state machine/union từ RxJS, resource hoặc Store |
| ID người dùng thực sự chọn | Có thể ghi (nguồn) | `signal<string | null>(null)` hoặc `linkedSignal` tùy quy tắc reset |
| “Nút lưu có được bật?” | Dẫn xuất | `computed(() => isValid() && !saving())` |

**Quy tắc kiểm tra:** nếu bỏ biến đó đi, ta có thể khôi phục chính xác giá trị của nó chỉ bằng cách đọc các trạng thái khác hay không? Nếu có và phép tính thuần, nó là ứng viên tốt cho `computed`.

## 2. Cú pháp `computed` và tính chỉ đọc

`computed` nhận một hàm tính giá trị từ các Signal khác. Kết quả là một **Signal có thể đọc nhưng không thể `set` hay `update` trực tiếp**.

```ts
import { computed, signal } from '@angular/core';

const quantity = signal(2);
const unitPrice = signal(125_000);

const total = computed(() => quantity() * unitPrice());

console.log(total()); // 250000

quantity.set(3);

console.log(total()); // 375000

// Không hợp lệ: computed không có phương thức set.
// total.set(123);
```

Trong ví dụ:

- `quantity` và `unitPrice` là **WritableSignal<number>`.
- `total` là **Signal<number>` dạng dẫn xuất, người dùng chỉ đọc bằng `total()`.
- Hàm trong `computed` được thực hiện trong ngữ cảnh theo dõi dependency của Angular. Các lời gọi `quantity()` và `unitPrice()` được đăng ký làm dependency.
- Ta chỉ gọi `quantity.set(...)`; **không cần một lệnh nào để cập nhật `total`**.

### 2.1. `computed` có phải một Observable không?

Không. `Signal<T>` và `Observable<T>` có hợp đồng khác nhau:

| Đặc tính | `computed()` | RxJS `map(...)` |
| --- | --- | --- |
| Đối tượng kết quả | `Signal<T>` chỉ đọc | `Observable<T>` |
| Cách đọc | Đồng bộ bằng `value()` | Nhận thông báo qua subscription hoặc interop |
| Dependency | Signal được đọc lúc tính | Nguồn Observable phát thông báo |
| Thời điểm cập nhật | Được đánh dấu khi dependency thay đổi; tính lại khi cần đọc | Chạy khi nguồn phát `next` |
| Hủy subscription | Không cần subscribe để đọc Signal | Cần quản lý subscription phía tiêu thụ |
| Tác vụ HTTP bất đồng bộ | Không trực tiếp thay thế HTTP | Có thể kết hợp `switchMap`, `catchError`, v.v. |

Một `computed` **không phải promise**, không subscribe HTTP và không tạo timer. Nó giải quyết **phép dẫn xuất đồng bộ** từ trạng thái đang có.

### 2.2. Không ghi trực tiếp vào `computed`

```ts
const firstName = signal('An');
const lastName = signal('Nguyễn');

const fullName = computed(() =>
  [lastName().trim(), firstName().trim()]
    .filter(Boolean)
    .join(' ')
);

// Ghi vào nguồn:
firstName.set('Bình');

// Đọc dẫn xuất:
console.log(fullName()); // Nguyễn Bình

// Sai tư duy: fullName.set('Tên khác');
```

Nếu nghiệp vụ cho phép người dùng **chỉnh sửa tên đầy đủ**, phải quyết định mô hình dữ liệu gốc: hai trường tên riêng, một trường họ tên, hoặc một đối tượng form. Không biến `computed` thành trạng thái ghi chỉ để hỗ trợ một tính năng chỉnh sửa; phần 10 sẽ nói về `linkedSignal` khi giá trị dẫn xuất đồng thời cần có quyền ghi theo ngữ cảnh.

## 3. `computed` tính toán lười và ghi nhớ kết quả

Angular `computed` có hai đặc tính quan trọng:

- **Lazy:** hàm tính không nhất thiết chạy ngay lúc tạo `computed`. Lần đọc đầu tiên sẽ kích hoạt tính giá trị.
- **Memoized:** nếu các dependency liên quan chưa đổi, những lần đọc tiếp theo trả kết quả đã được lưu, không lặp lại phép tính.

```ts
import { computed, signal } from '@angular/core';

const items = signal([10, 20, 30]);
let executions = 0;

const total = computed(() => {
  executions++;
  return items().reduce((sum, item) => sum + item, 0);
});

console.log(executions); // 0: chưa đọc.

console.log(total());     // 60
console.log(total());     // 60
console.log(executions);  // 1: kết quả đã memoize.

items.set([10, 20, 30, 40]);

console.log(executions);  // 1: chưa có lần đọc lại.
console.log(total());     // 100
console.log(executions);  // 2
```

Phân biệt **đánh dấu không còn hợp lệ** (*invalidation*) và **chạy lại hàm tính** (*recomputation*). Khi nguồn thay đổi, Angular có thể biết giá trị dẫn xuất cần kiểm tra lại; nó không có nghĩa mọi `computed` phải chạy ngay tức thì dù không có ai đọc.

### 3.1. Memoization không đồng nghĩa cache theo khóa

`computed` ghi nhớ **giá trị hiện tại theo dependency**. Nếu `searchTerm` đổi `angular → rxjs → angular`, hàm lọc có thể phải tính lại cho lần quay về `angular`. `computed` không tự tạo `Map<query, result>` lưu mọi kết quả lịch sử.

Tương tự, `shareReplay(1)` trong RxJS giữ emission cuối của một Observable, nhưng không tự lưu HTTP cho từng tham số. Khi nhiều truy vấn cần được cache độc lập, cần thiết kế keyed cache có TTL, invalidation và ranh giới người dùng phù hợp.

### 3.2. Đừng biến `computed` thành nơi thực hiện side effect

```ts
// Anti-pattern: hàm tính giá trị lại ghi vào state khác.
const count = computed(() => {
  const n = items().length;
  analyticsCount.set(n); // Side effect, dễ tạo vòng phụ thuộc.
  return n;
});
```

Vì phép tính lazy và có thể chạy lại khi cần, bạn **không được dựa vào số lần hoặc thứ tự thực thi** của `computed` để gửi telemetry, cập nhật storage hay gọi HTTP. Hàm dẫn xuất nên trả giá trị dựa trên input và không có tác dụng phụ quan sát được.

Cách đúng:

```ts
const count = computed(() => items().length);
```

Nếu một tác dụng phụ thực sự cần xảy ra khi trạng thái thay đổi, hãy chọn cơ chế phù hợp với vòng đời và trách nhiệm của nó (`effect` cho việc đồng bộ với API ngoài có chủ đích, RxJS/Effect để điều phối HTTP, hoặc event handler), nhưng không dùng `effect` chỉ để nhân bản một `computed` sang Signal ghi khác.

## 4. Dependency tự động và dependency động

Angular theo dõi **những Signal thực sự được đọc** trong mỗi lần hàm `computed` chạy. Đây là cơ chế dependency động.

```ts
import { computed, signal } from '@angular/core';

const showDetails = signal(false);
const price = signal(100);
const discount = signal(10);

let evaluations = 0;

const displayedPrice = computed(() => {
  evaluations++;

  if (!showDetails()) {
    return 'Ẩn giá';
  }

  return String(price() - discount());
});

console.log(displayedPrice()); // "Ẩn giá"
console.log(evaluations);      // 1

price.set(200);
discount.set(20);

// Trong lần tính trước, price/discount không được đọc.
console.log(displayedPrice()); // "Ẩn giá"
console.log(evaluations);      // 1

showDetails.set(true);

console.log(displayedPrice()); // "180"
console.log(evaluations);      // 2

price.set(250);
console.log(displayedPrice()); // "230"
console.log(evaluations);      // 3
```

Khi `showDetails()` là `false`, hàm trả sớm và **không đọc** `price()`, `discount()`. Hai Signal này chưa phải dependency của lần tính hiện tại. Khi bật `showDetails`, Angular chạy lại hàm, lúc này mới theo dõi chúng. Khi tắt lần nữa, những dependency không còn được đọc sẽ được loại khỏi tập dependency hiện tại.

### 4.1. Đây không phải lỗi mất đồng bộ

Với ví dụ trên, khi phần chi tiết bị ẩn, thay đổi giá không làm `displayedPrice` trở thành một chuỗi hiển thị khác. Không tính lại là **đúng với chức năng**. Khi bật lên, giá hiện tại được đọc và kết quả đúng được tính.

Một `computed` không “đăng ký vĩnh viễn” mọi Signal từng xuất hiện ở bất kỳ nhánh code nào. Nó theo **những lần đọc thực tế**.

### 4.2. Rủi ro khi giấu dependency trong hàm không được đọc

```ts
const includeTax = signal(false);
const taxRate = signal(0.08);
const subtotal = signal(1000);

const finalTotal = computed(() => {
  const base = subtotal();
  return includeTax()
    ? base * (1 + taxRate())
    : base;
});
```

Khi chưa tính thuế, `taxRate` không phải dependency hiện tại; khi bật thuế, nó trở thành dependency. Đây chính là hành vi mong muốn.

Ngược lại, nếu tính kết quả dựa trên **biến JavaScript bình thường** hoặc một đối tượng bị đột biến mà không qua Signal write, Angular không có cơ sở để theo dõi sự đổi đó:

```ts
let plainTaxRate = 0.08;
const base = signal(1000);

const total = computed(() => base() * (1 + plainTaxRate));

plainTaxRate = 0.1;

// Không có Signal dependency nào thay đổi;
// không được giả định total() tự tính lại ở thời điểm này.
```

Đưa những giá trị cần phản ứng vào Signal hoặc trạng thái nguồn tương thích thay vì trông chờ Angular tự quan sát mọi biến JS.

### 4.3. `untracked` chỉ dùng khi thực sự muốn bỏ dependency

Trong một phép tính đôi khi cần đọc một Signal để ghi log hoặc lấy thông tin phụ **mà không muốn nó tạo dependency**. Angular có `untracked`:

```ts
import { computed, signal, untracked } from '@angular/core';

const price = signal(100);
const debugMode = signal(false);

const formatted = computed(() => {
  const value = price();
  const debug = untracked(() => debugMode());

  return debug ? 'Giá: ' + value : String(value);
});
```

**Ví dụ này cố ý cho thấy điều nguy hiểm:** kết quả phụ thuộc vào `debugMode` nhưng việc đọc lại bị ẩn khỏi dependency graph. Đổi `debugMode` một mình sẽ không bảo đảm `formatted` tính lại, dẫn tới giá trị lỗi thời. Nếu `debugMode` thực sự ảnh hưởng kết quả, **không được dùng `untracked`**. Chỉ bỏ theo dõi những lần đọc không ảnh hưởng đến giá trị trả về, chẳng hạn dữ liệu phục vụ ghi log độc lập.

## 5. Cập nhật trạng thái nguồn theo hướng bất biến

`computed` chỉ phản ứng với cơ chế thông báo thay đổi của Signal. **Đột biến nội dung của mảng/đối tượng tại chỗ** mà không dùng `set`/`update` tạo giá trị mới dễ khiến kết quả không được invalidated.

### 5.1. Lỗi đột biến trực tiếp mảng

```ts
interface CartLine {
  productId: string;
  price: number;
  quantity: number;
}

const cart = signal<CartLine[]>([
  { productId: 'a', price: 100_000, quantity: 1 }
]);

const total = computed(() =>
  cart().reduce((sum, line) => sum + line.price * line.quantity, 0)
);

console.log(total()); // 100000

// Sai: thay đổi mảng ở cùng tham chiếu, không gọi Signal write.
cart().push({ productId: 'b', price: 50_000, quantity: 2 });

// Đừng mong total() tự biết mảng đã bị push().
```

Với Signal, ý định cập nhật nên đi qua API ghi:

```ts
cart.update(lines => [
  ...lines,
  { productId: 'b', price: 50_000, quantity: 2 }
]);

console.log(total()); // 200000
```

### 5.2. Cập nhật một phần tử trong mảng

```ts
function setQuantity(productId: string, quantity: number): void {
  cart.update(lines =>
    lines.map(line =>
      line.productId === productId
        ? { ...line, quantity: Math.max(0, quantity) }
        : line
    )
  );
}
```

`map` tạo mảng mới, phần tử được sửa có object mới. Nguồn `cart` phát một bản cập nhật có tham chiếu mới; `computed` đọc nguồn có thể tính lại tổng.

Trong thực tế, nếu quantity không được phép bằng 0 hoặc lớn hơn tồn kho, phải xác định quy tắc hợp lệ tại ranh giới ghi. `computed` chỉ nên tính toán từ state, không nên âm thầm sửa state gốc khi phát hiện giá trị lạ.

### 5.3. Vì sao `set` lại cùng object không đủ đáng tin?

`signal` dùng cơ chế so sánh giá trị để xác định có thay đổi đáng kể. Với cấu hình mặc định, việc đưa lại cùng tham chiếu object có thể không kích hoạt những nơi phụ thuộc như mong đợi:

```ts
const settings = signal({ pageSize: 20 });

const sourceObject = settings();
sourceObject.pageSize = 50;

settings.set(sourceObject); // Vẫn cùng một object reference.
```

Thay bằng:

```ts
settings.update(current => ({
  ...current,
  pageSize: 50
}));
```

Nên coi dữ liệu trong Signal là **bất biến về mặt sử dụng**. TypeScript `readonly` hỗ trợ phát hiện lỗi khi compile, nhưng không tự đóng băng object ở runtime.

## 6. Ví dụ Angular đầy đủ: danh mục khóa học với `computed`

Ta xây một standalone component hiển thị danh mục khóa học. Trạng thái nguồn:

- `courses`: danh sách đã có (ở đây dùng dữ liệu mẫu để tập trung vào Signal).
- `keyword`: từ khóa nhập từ UI.
- `category`: loại khóa học được chọn.
- `sortOrder`: thứ tự sắp xếp.
- `selectedId`: ID được người dùng chọn.

Giá trị dẫn xuất:

- `visibleCourses`: mảng sau lọc và sắp xếp.
- `visibleCount`: số kết quả.
- `selectedCourse`: thông tin của ID đang chọn, nếu tìm thấy.
- `hasResults`: điều kiện UI.

Đây là ứng dụng nhỏ **không cần HTTP** vì dữ liệu giả đã nằm trong nguồn `courses`. Tích hợp với HTTP sẽ có ở mục 9.

### 6.1. Mã component

```ts
import { Component, computed, signal } from '@angular/core';

interface Course {
  readonly id: string;
  readonly title: string;
  readonly category: 'angular' | 'rxjs' | 'ngrx';
  readonly durationMinutes: number;
  readonly published: boolean;
}

type CategoryFilter = 'all' | Course['category'];
type SortOrder = 'title' | 'shortest';

const SAMPLE_COURSES: readonly Course[] = [
  {
    id: 'c1',
    title: 'Angular Signals căn bản',
    category: 'angular',
    durationMinutes: 150,
    published: true
  },
  {
    id: 'c2',
    title: 'RxJS với HTTP',
    category: 'rxjs',
    durationMinutes: 90,
    published: true
  },
  {
    id: 'c3',
    title: 'NgRx Effect nâng cao',
    category: 'ngrx',
    durationMinutes: 120,
    published: false
  }
];

@Component({
  selector: 'app-course-catalog',
  standalone: true,
  template: `
    <h2>Danh mục khóa học</h2>

    <label>
      Từ khóa
      <input #searchBox
             (input)="keyword.set(searchBox.value)"
             placeholder="Tên khóa học" />
    </label>

    <label>
      Danh mục
      <select #categorySelect
              (change)="setCategory(categorySelect.value)">
        <option value="all">Tất cả</option>
        <option value="angular">Angular</option>
        <option value="rxjs">RxJS</option>
        <option value="ngrx">NgRx</option>
      </select>
    </label>

    <label>
      Sắp xếp
      <select #orderSelect
              (change)="setSortOrder(orderSelect.value)">
        <option value="title">Theo tên</option>
        <option value="shortest">Ngắn nhất trước</option>
      </select>
    </label>

    <p>Có {{ visibleCount() }} kết quả.</p>

    @if (!hasResults()) {
      <p>Không có khóa học đáp ứng bộ lọc.</p>
    } @else {
      <ul>
        @for (course of visibleCourses(); track course.id) {
          <li>
            <button type="button" (click)="selectedId.set(course.id)">
              {{ course.title }} ({{ course.durationMinutes }} phút)
            </button>
          </li>
        }
      </ul>
    }

    @if (selectedCourse(); as chosen) {
      <p>Đã chọn: {{ chosen.title }}</p>
    } @else {
      <p>Chưa chọn khóa học hoặc mục được chọn không còn tồn tại.</p>
    }
  `
})
export class CourseCatalogComponent {
  readonly courses = signal<readonly Course[]>(SAMPLE_COURSES);
  readonly keyword = signal('');
  readonly category = signal<CategoryFilter>('all');
  readonly sortOrder = signal<SortOrder>('title');
  readonly selectedId = signal<string | null>(null);

  readonly visibleCourses = computed(() => {
    const term = this.keyword().trim().toLocaleLowerCase('vi');
    const category = this.category();
    const order = this.sortOrder();

    const filtered = this.courses().filter(course => {
      if (!course.published) return false;

      const matchesKeyword = course.title
        .toLocaleLowerCase('vi')
        .includes(term);

      const matchesCategory =
        category === 'all' || course.category === category;

      return matchesKeyword && matchesCategory;
    });

    // sort() làm thay đổi mảng hiện tại; filtered là mảng mới do filter().
    return filtered.sort((a, b) => {
      if (order === 'shortest') {
        return a.durationMinutes - b.durationMinutes;
      }
      return a.title.localeCompare(b.title, 'vi');
    });
  });

  readonly visibleCount = computed(() => this.visibleCourses().length);
  readonly hasResults = computed(() => this.visibleCount() > 0);

  readonly selectedCourse = computed(
    () => this.courses().find(course => course.id === this.selectedId()) ?? null
  );

  setCategory(value: string): void {
    if (
      value === 'all' ||
      value === 'angular' ||
      value === 'rxjs' ||
      value === 'ngrx'
    ) {
      this.category.set(value);
    }
  }

  setSortOrder(value: string): void {
    if (value === 'title' || value === 'shortest') {
      this.sortOrder.set(value);
    }
  }
}
```

### 6.2. Tại sao code không có `refreshVisibleCourses()`?

Khi người dùng nhập từ khóa, handler chỉ sửa nguồn:

```ts
this.keyword.set('rxjs');
```

Angular tự quản lý dependency:

- `visibleCourses` đọc `keyword`, `category`, `sortOrder` và `courses`.
- `visibleCount` đọc `visibleCourses`.
- `hasResults` đọc `visibleCount`.
- Template đọc `visibleCourses()` và các Signal khác, nên nhận giá trị dẫn xuất tương ứng với những nguồn đang có.

Không có lệnh thủ công nào như `visibleCount.set(...)` hoặc `hasResults.next(...)`. Điều này tránh cập nhật thiếu một phần của chuỗi phụ thuộc.

### 6.3. Bài toán sắp xếp và tính bất biến

Array `sort()` thay đổi mảng tại chỗ. Nếu viết:

```ts
// Sai: mutate trực tiếp mảng thuộc Signal nguồn.
const sorted = computed(() =>
  courses().sort((a, b) => a.title.localeCompare(b.title))
);
```

ta có thể vô tình thay đổi thứ tự nguồn `courses`, ảnh hưởng những nơi khác sử dụng nó. Trong ví dụ chính, `filter()` tạo mảng mới rồi mới `sort()` nên không sửa mảng trong nguồn.

Một biến thể khác:

```ts
const sorted = computed(() =>
  [...courses()].sort((a, b) => a.title.localeCompare(b.title))
);
```

Trước khi sắp xếp, tạo bản sao bằng `[...courses()]` hoặc `toSorted()` trong môi trường hỗ trợ. Đừng đột biến state gốc bên trong `computed`.

### 6.4. ID được chọn là trạng thái nguồn, object được chọn là dẫn xuất

`selectedId` thay đổi khi người dùng click; đó là **ý định/nguồn ghi**. `selectedCourse` có thể được tìm theo ID trong `courses`; không cần lưu thêm `selectedCourseWritable`.

Nếu API cập nhật title của một khóa học và `courses` được thay bằng mảng mới, `selectedCourse` tự tìm thấy object mới cùng ID. Nếu lưu hẳn object đã chọn từ trước trong state riêng, UI có thể tiếp tục giữ bản cũ.

Tuy nhiên `selectedCourse` trong ví dụ vẫn có thể trả một khóa học chưa xuất bản nếu người dùng đã chọn nó trước đó rồi dữ liệu nguồn thay đổi; nếu yêu cầu là “chỉ cho chọn mục còn nằm trong `visibleCourses`”, phải dẫn xuất từ danh sách có thể chọn:

```ts
readonly selectedVisibleCourse = computed(() =>
  this.visibleCourses().find(course => course.id === this.selectedId()) ?? null
);
```

Đây là quyết định nghiệp vụ riêng: chọn theo **tất cả khóa học nguồn** hay chỉ theo **tập đang hiển thị**.

## 7. Nhiều cấp `computed` và tránh tạo state trùng

Một giá trị dẫn xuất có thể đọc một giá trị dẫn xuất khác:

```ts
const prices = signal([100_000, 250_000, 50_000]);

const subtotal = computed(() =>
  prices().reduce((sum, price) => sum + price, 0)
);

const discountRate = signal(0.1);

const discountedTotal = computed(() =>
  Math.round(subtotal() * (1 - discountRate()))
);

const isFree = computed(() => discountedTotal() === 0);
```

Tổ chức theo cấp giúp quy tắc dễ đọc, tái sử dụng và kiểm thử hơn là gom mọi phép tính vào template. Angular theo dõi dependency xuyên qua các `computed`.

### 7.1. Mô hình ngân sách nhỏ

Giả sử giỏ hàng có các dòng `price`, `quantity` và người dùng nhập mã giảm giá. Trạng thái nguồn là:

```ts
interface CartLine {
  readonly id: string;
  readonly unitPrice: number; // Đơn vị đồng Việt Nam.
  readonly quantity: number;
}

const lines = signal<readonly CartLine[]>([]);
const coupon = signal<'NONE' | 'SAVE10'>('NONE');
```

Giá trị dẫn xuất:

```ts
const itemCount = computed(() =>
  lines().reduce((sum, line) => sum + line.quantity, 0)
);

const subtotalVnd = computed(() =>
  lines().reduce(
    (sum, line) => sum + line.unitPrice * line.quantity,
    0
  )
);

const discountVnd = computed(() =>
  coupon() === 'SAVE10'
    ? Math.round(subtotalVnd() * 0.1)
    : 0
);

const payableVnd = computed(() =>
  Math.max(0, subtotalVnd() - discountVnd())
);

const canCheckout = computed(() =>
  itemCount() > 0 && payableVnd() >= 0
);
```

Các phép tính này dùng đơn vị **đồng**, không phải chuỗi định dạng như `'100.000đ'`. Giá trị tiền/thuế/khuyến mãi thực tế thường cần quy tắc làm tròn chính thức; ví dụ chỉ minh họa dẫn xuất đồng bộ. Nếu đơn giá có phần thập phân hoặc số lượng lớn, cần chọn mô hình số chính xác phù hợp.

### 7.2. Đừng tính lại trong từng handler

```ts
// Không cần:
function addProduct(): void {
  // ...
  totalSignal.set(...);
  discountSignal.set(...);
  canCheckoutSignal.set(...);
}
```

Handler chỉ cần cập nhật state gốc, ví dụ `lines.update(...)`. Số lượng, tổng tiền và trạng thái nút thanh toán là **dẫn xuất**. Càng nhiều giá trị có thể tính từ nguồn, nguy cơ đồng bộ sai khi giữ nhiều state ghi càng cao.

## 8. Equality: tránh tính/hiển thị lại khi giá trị không thật sự đổi

Theo mặc định, các Signal có cơ chế equality để quyết định một giá trị mới có được coi là thay đổi hay không. Với primitive, việc đặt lại cùng giá trị thường không tạo cập nhật đáng kể; với object/mảng, **tham chiếu** cần được cân nhắc.

```ts
import { computed, signal } from '@angular/core';

const showTitle = signal(true);
const title = signal('Angular');

const heading = computed(() =>
  showTitle() ? title().trim() : ''
);
```

Nếu `title.set('Angular')` trong khi giá trị đã là `'Angular'`, Angular không cần coi đó là một thay đổi của primitive. Nhưng trong hệ thống dữ liệu phức tạp, một object mới có nội dung tương đương vẫn có thể là tham chiếu mới.

### 8.1. `computed` hỗ trợ equality có chủ đích

Có thể cấu hình `equal` cho phép so sánh giá trị mới theo ngữ nghĩa phù hợp:

```ts
import { computed, signal } from '@angular/core';

const itemIds = signal<readonly string[]>(['a', 'b']);

const normalizedIds = computed(
  () => [...itemIds()].sort(),
  {
    equal: (a, b) =>
      a.length === b.length &&
      a.every((id, index) => id === b[index])
  }
);
```

`computed` vẫn phải tính kết quả khi dependency thay đổi để **xác định kết quả có thật sự khác hay không**. `equal` có thể giúp tránh phát tán thay đổi giá trị dẫn xuất không cần thiết tới nơi tiêu thụ; nó **không** thay việc tối ưu một phép tính quá tốn kém ngay bên trong hàm `computed`.

Cẩn trọng: comparator sai có thể khiến UI không cập nhật khi dữ liệu thực đã khác. Đừng tùy tiện dùng so sánh sâu cho mảng cực lớn vì bản thân so sánh cũng tốn thời gian. Mặc định và dữ liệu bất biến thường đủ tốt.

### 8.2. Hạn chế đọc cả object rộng khi chỉ cần một trường

Nếu một Signal chứa object rất rộng và mọi thay đổi của object đều tạo tham chiếu mới, phép dẫn xuất có thể được đánh dấu lại dù chỉ một trường không liên quan thay đổi.

```ts
interface ViewSettings {
  keyword: string;
  theme: 'light' | 'dark';
  pageSize: number;
}

const settings = signal<ViewSettings>({
  keyword: '',
  theme: 'light',
  pageSize: 20
});

const normalizedKeyword = computed(() =>
  settings().keyword.trim().toLowerCase()
);
```

Khi `theme` thay đổi bằng một object mới, `settings` là dependency của `normalizedKeyword`; Angular có thể cần kiểm tra phép tính đó. Tách state hoặc chọn tổ chức store phù hợp có thể giúp giảm dependency không cần thiết trong ứng dụng lớn. Tuy nhiên đừng “tối ưu” bằng cách nhân bản mọi trường thành hàng loạt `Subject`: hãy đo trước rồi tối ưu nơi thực sự tốn chi phí.

## 9. Kết hợp `computed` với HTTP, RxJS và `toSignal`

`computed` không gọi HTTP trực tiếp. Một request tạo **Observable bất đồng bộ**; kết quả phải được đưa vào một Signal hoặc Store có chủ sở hữu trước khi thực hiện phép dẫn xuất đồng bộ.

### 9.1. Mẫu tách nguồn bất đồng bộ khỏi giá trị dẫn xuất

```mermaid
flowchart TD
  Q["query: Signal<string>"] --> O["toObservable(query)"]
  O --> M["switchMap(HttpClient GET)"]
  M --> H["Observable<LoadState>"]
  H --> TS["toSignal(loadState$)"]
  TS --> C["computed: results / isEmpty / count"]
  C --> UI["Angular template"]
```

Ở đây:

- `query` do component sở hữu và có thể thay đổi.
- `toObservable(query)` tạo sự kiện từ Signal để phối hợp với RxJS.
- `switchMap` tạo request mới theo truy vấn mới nhất, hủy đăng ký request cũ nếu còn.
- `catchError` phải được đặt phù hợp để lỗi một request không làm mất luồng truy vấn.
- `toSignal` đưa trạng thái bất đồng bộ thành giá trị đồng bộ cho Angular.
- `computed` dẫn xuất các giá trị chỉ dùng để hiển thị từ state đã được nhận.

### 9.2. Ví dụ component dùng cả hai thế giới

Ví dụ Angular 17+ với `HttpClient` và Signals. Endpoint `GET /api/courses?q=<keyword>` trả mảng `Course[]`. Ứng dụng cần `provideHttpClient()` ở cấu hình bootstrap.

```ts
import { Component, computed, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';

interface Course {
  id: string;
  title: string;
  published: boolean;
}

type LoadState =
  | { kind: 'loading'; data: readonly Course[] }
  | { kind: 'loaded'; data: readonly Course[] }
  | { kind: 'error'; data: readonly Course[]; message: string };

const INITIAL_STATE: LoadState = {
  kind: 'loading',
  data: []
};

@Component({
  selector: 'app-remote-courses',
  standalone: true,
  template: `
    <label>
      Tìm khóa học
      <input #searchBox
             (input)="keyword.set(searchBox.value)"
             placeholder="Từ khóa" />
    </label>

    @if (state().kind === 'loading') {
      <p>Đang tải...</p>
    } @else if (state().kind === 'error') {
      <p role="alert">Không thể tải danh sách.</p>
    } @else {
      <p>{{ resultCount() }} khóa học đã xuất bản.</p>
      @for (course of publishedCourses(); track course.id) {
        <p>{{ course.title }}</p>
      } @empty {
        <p>Chưa có khóa học phù hợp.</p>
      }
    }
  `
})
export class RemoteCoursesComponent {
  private readonly http = inject(HttpClient);

  readonly keyword = signal('');

  private readonly loadState$ = toObservable(this.keyword).pipe(
    map(value => value.trim()),
    debounceTime(250),
    distinctUntilChanged(),
    switchMap(keyword =>
      this.http.get<readonly Course[]>('/api/courses', {
        params: { q: keyword }
      }).pipe(
        map((data): LoadState => ({
          kind: 'loaded',
          data
        })),
        startWith({
          kind: 'loading',
          data: []
        } as LoadState),
        catchError(() => of<LoadState>({
          kind: 'error',
          data: [],
          message: 'Không tải được khóa học'
        }))
      )
    )
  );

  readonly state = toSignal(this.loadState$, {
    initialValue: INITIAL_STATE
  });

  // Hai computed là phép dẫn xuất đồng bộ, không tạo HTTP.
  readonly publishedCourses = computed(() =>
    this.state().kind === 'loaded'
      ? this.state().data.filter(course => course.published)
      : []
  );

  readonly resultCount = computed(
    () => this.publishedCourses().length
  );
}
```

### 9.3. Vì sao không gọi `http.get` bên trong `computed`?

Phản ví dụ:

```ts
// Không nên: computed trả Observable, không phải dữ liệu từ HTTP.
const courses$ = computed(() =>
  http.get<Course[]>('/api/courses', {
    params: { q: keyword() }
  })
);
```

Giá trị của `courses$()` lúc này là một **Observable chưa được tiêu thụ**. Mỗi lần hàm `computed` phải tính lại, nó có thể tạo một HTTP Observable mới, nhưng `computed` không quản lý subscription, hủy request hay trạng thái loading/error. Đó không phải là cơ chế fetch dữ liệu.

`toObservable + switchMap + toSignal` là một cách rõ nghĩa để nối input Signal với kết quả HTTP. Angular cũng có các API resource dành cho dữ liệu bất đồng bộ ở những phiên bản hỗ trợ, nhưng **đừng dùng `computed` như một cơ chế side effect HTTP**.

### 9.4. Ranh giới thời gian khi input đổi

`toObservable(signal)` có thể phát sau quá trình ổn định của Signal. `debounceTime(250)` làm chậm hơn nữa việc phát query mới. Do đó khi người dùng vừa gõ, request cũ có thể chưa bị `switchMap` hủy ngay trong cùng call stack. Nếu UI không được hiển thị dữ liệu của query cũ trong khoảng chờ, hãy đánh dấu kết quả là stale từ nguồn input thô hoặc thiết kế tín hiệu hủy phù hợp.

Việc hủy HTTP ở client **không bảo đảm server hoàn tác** một thao tác ghi. `switchMap` phù hợp cho tải dữ liệu chỉ cần kết quả mới nhất; thao tác ghi quan trọng cần chính sách khác.

### 9.5. Không tạo `toSignal` nhiều lần chỉ để tính những kết quả phụ

Nếu cả `publishedCourses` và `resultCount` đều cần dữ liệu, hãy tạo **một `state` Signal** từ HTTP rồi dẫn xuất bằng `computed`. Đừng gọi `toSignal(http.get(...))` nhiều lần độc lập cho từng giá trị dẫn xuất, vì mỗi subscription có thể tạo request mới và có vòng đời riêng.

## 10. `computed` và `linkedSignal`: chỉ đọc hay có thể ghi theo nguồn?

Tên chương đề cập cả `computed` và `linkedSignal`, nhưng chúng giải quyết **hai ý định khác nhau**.

- `computed`: kết quả hoàn toàn **dẫn xuất và chỉ đọc**. Không có quyền set thủ công.
- `linkedSignal` (Angular 19+): một Signal **có thể ghi**, nhưng giá trị ban đầu hoặc giá trị được tính lại có quan hệ với một nguồn. Hữu ích khi người dùng được chọn thủ công và lựa chọn đó phải được xét lại khi nguồn thay đổi.

### 10.1. Dùng `computed` khi quy tắc quyết định hoàn toàn từ nguồn

```ts
const courses = signal<readonly Course[]>([]);
const publishedCount = computed(
  () => courses().filter(course => course.published).length
);
```

Không ai cần gọi `publishedCount.set(10)`. Nếu count phải đổi, dữ liệu `courses` hoặc quy tắc `published` phải đổi.

### 10.2. Dùng trạng thái có thể ghi khi người dùng có quyền lựa chọn

Giả sử một danh sách có nhiều mục và người dùng có thể chọn item bất kỳ. `selectedId` không thể luôn bằng “ID đầu tiên”, nên `computed(() => items()[0]?.id)` không đủ cho hành vi chọn thủ công.

Một lựa chọn đơn giản:

```ts
const items = signal<readonly Course[]>([]);
const selectedId = signal<string | null>(null);

const selectedItem = computed(() =>
  items().find(item => item.id === selectedId()) ?? null
);
```

`selectedId` là **trạng thái gốc do người dùng ghi**, còn `selectedItem` là **dẫn xuất**. Nếu nghiệp vụ yêu cầu **tự chọn lại khi danh sách nguồn đổi**, có thể cân nhắc `linkedSignal`.

### 10.3. Ví dụ `linkedSignal` cho lựa chọn có điều kiện reset

```ts
import { linkedSignal, signal } from '@angular/core';

interface Option {
  id: string;
  label: string;
}

const options = signal<readonly Option[]>([
  { id: 'a', label: 'Tùy chọn A' },
  { id: 'b', label: 'Tùy chọn B' }
]);

const selectedId = linkedSignal({
  source: options,
  computation: (currentOptions, previous) => {
    const previousId = previous?.value;

    if (
      previousId !== undefined &&
      currentOptions.some(option => option.id === previousId)
    ) {
      return previousId;
    }

    return currentOptions[0]?.id ?? null;
  }
});

selectedId.set('b'); // Người dùng có thể chọn B.

options.set([
  { id: 'b', label: 'Tùy chọn B' },
  { id: 'c', label: 'Tùy chọn C' }
]);
// Lựa chọn B vẫn hợp lệ, có thể được giữ.

options.set([
  { id: 'c', label: 'Tùy chọn C' }
]);
// B không còn; tính lại lựa chọn sang C.
```

Ở đây `selectedId` vừa có quan hệ với nguồn `options`, vừa có thể `set` từ sự kiện người dùng. Đó là lý do dùng `linkedSignal` thay cho `computed`. Cú pháp này yêu cầu phiên bản Angular hỗ trợ `linkedSignal`; khi bảo trì dự án cũ, kiểm tra API theo version dự án trước khi dùng.

**Không biến `linkedSignal` thành mặc định cho mọi giá trị dẫn xuất.** Nếu không có nhu cầu người dùng tự ghi hoặc reset phụ thuộc nguồn, `computed` vẫn đơn giản và an toàn hơn.

## 11. `computed` trong ứng dụng dùng NgRx

NgRx Store cũng có khái niệm **giá trị dẫn xuất** qua selector. Mục tiêu tương tự `computed`: không đưa những gì có thể tính ra thành state ghi trùng, nhưng có khác biệt về phạm vi và bộ công cụ.

```ts
// Giả định selectCourses là selector đã định nghĩa trong ứng dụng.
import { Component, computed, inject, signal } from '@angular/core';
import { Store } from '@ngrx/store';

@Component({
  selector: 'app-course-summary',
  standalone: true,
  template: `<p>Có {{ visibleCount() }} khóa học phù hợp.</p>`
})
export class CourseSummaryComponent {
  private readonly store = inject(Store);

  // Signal nhận từ Store; Store vẫn sở hữu dữ liệu khóa học.
  readonly courses = this.store.selectSignal(selectCourses);

  // Bộ lọc cục bộ của component.
  readonly term = signal('');

  readonly visibleCount = computed(() => {
    const query = this.term().trim().toLowerCase();

    return this.courses().filter(course =>
      course.title.toLowerCase().includes(query)
    ).length;
  });
}
```

`selectCourses` là một selector trả `Course[]` và cần được import từ mã ứng dụng thật. Trong thiết kế này:

- **Store** sở hữu danh sách khóa học dùng chung.
- **Signal `term`** sở hữu bộ lọc cục bộ.
- **`computed`** kết hợp cả hai để tạo số hiển thị.
- Không tạo một action “setVisibleCount” chỉ để đẩy kết quả tính toán từ selector sang Store.

Nếu nhiều màn hình cần cùng quy tắc lọc trong Store, một **memoized selector** là lựa chọn tốt để tập trung quy tắc. `computed` phù hợp với giá trị dẫn xuất gắn với component hoặc nguồn Signal tại phạm vi đang dùng.

### 11.1. Khi nào không nên sao chép selector vào `signal` riêng?

```ts
// Anti-pattern về quyền sở hữu trạng thái:
this.store.select(selectCourses).subscribe(value => {
  this.localCourses.set(value);
});
```

Đoạn trên tạo một bản sao state và subscription cần được quản lý. Nếu chỉ cần đọc dữ liệu Store để tính UI, có thể dùng `store.selectSignal(...)`, `AsyncPipe`, hoặc chuyển một selector Observable sang Signal một lần có quản lý vòng đời.

Không có nghĩa **không bao giờ được tạo state cục bộ**: form nháp có thể cần bản sao chỉnh sửa chưa lưu, và đó là một trạng thái **có thể ghi với nghiệp vụ riêng**. Nhưng bản sao chỉ để đọc cùng dữ liệu thường làm tăng nguy cơ lệch giữa nguồn và màn hình.

## 12. Những lỗi thiết kế thường gặp

### 12.1. Giữ hai nguồn sự thật cho cùng một giá trị

`filteredItems = signal([])` cùng với `items` và `filter` tạo ba biến ghi, dù `filteredItems` tính được từ hai biến kia. Khi thêm điều kiện mới, dễ quên đồng bộ một nhánh. Dùng `computed`.

### 12.2. Dùng `effect` để cập nhật Signal dẫn xuất

```ts
// Không cần cho một phép dẫn xuất thuần:
effect(() => {
  filtered.set(
    items().filter(item => item.enabled)
  );
});
```

Đây là **đồng bộ state bằng side effect**, trong khi có thể dùng:

```ts
const filtered = computed(() =>
  items().filter(item => item.enabled)
);
```

`effect` không phải toán tử thay thế mọi `computed`; nó có mục đích riêng khi cần làm việc với hệ thống không đọc Signal trực tiếp.

### 12.3. Đột biến mảng/đối tượng nguồn trong `computed`

Dùng `items().sort(...)` có thể sửa mảng thuộc nguồn. Chọn `[...items()].sort(...)`, `filter(...).sort(...)` hoặc phương thức bất biến phù hợp. Không viết vào Signal trong hàm tính để “sửa lại dữ liệu”.

### 12.4. Đọc biến JavaScript thường rồi mong reactive

Một phép tính phụ thuộc vào `let threshold = 10` mà không có Signal write sẽ không tự invalidated khi bạn gán `threshold = 20`. Chuyển những giá trị có thể đổi và cần phản ứng thành Signal hoặc nguồn reactive phù hợp.

### 12.5. Giả định dependency luôn cố định

Trong `computed(() => show() ? details() : 'Ẩn')`, `details` chỉ được theo dõi khi nhánh đọc nó. Đây là tính năng, không phải lỗi, nhưng phải được hiểu khi kiểm thử tính lười và hiệu năng.

### 12.6. Đưa thao tác HTTP vào `computed`

`computed(() => http.get(...))` chỉ trả một Observable nếu đọc; nó không đảm nhận subscribe/cancel/error/loading. Dùng RxJS + `toSignal` hoặc một API resource phù hợp.

### 12.7. Tạo một `computed` rất tốn kém mà không quan tâm kích thước nguồn

Lọc hàng trăm nghìn bản ghi hoặc sắp xếp mảng lớn trong `computed` có thể chiếm thời gian trên UI thread. Memoization giúp tránh tính lại khi dependency không đổi nhưng **không làm phép tính bản thân trở nên rẻ hơn**. Cân nhắc phân trang, index, xử lý tại server hoặc chia nhỏ state theo nhu cầu, và đo hiệu năng thực tế.

### 12.8. Sai equality khiến dữ liệu mới bị coi là cũ

Comparator tùy chỉnh `equal` có thể vô tình trả `true` cho hai giá trị có nội dung khác nhau. Angular khi đó có thể không phát tán cập nhật như mong đợi. Chỉ cấu hình equality khi có quy tắc rõ ràng và test phù hợp.

### 12.9. Tạo nhiều subscription cho cùng cold Observable rồi tự copy state

Nếu có HTTP Observable, hai lời gọi `toSignal(http.get(...))` khác nhau có thể tạo hai request. Chỉ tạo một nguồn kết quả với phạm vi sở hữu rõ ràng rồi dùng nhiều `computed` để dẫn xuất.

### 12.10. Dùng `computed` cho trạng thái người dùng phải tự ghi

Nếu người dùng có thể chọn một ID khác với “phần tử đầu tiên”, `computed(() => items()[0]?.id)` không thể `set` để biểu diễn sự lựa chọn đó. Dùng `signal` nguồn hoặc `linkedSignal` nếu cần tính lại một giá trị có thể ghi theo nguồn.

### 12.11. Đọc required signal input quá sớm

Trong component dùng `input.required<T>()`, không chụp `const initial = this.input()` ở field initializer chỉ để truyền vào `computed`. Required input có thể chưa được Angular gán khi instance mới được tạo. Đặt phép đọc trong hàm `computed` và để Angular đánh giá khi input đã khả dụng.

### 12.12. Dẫn xuất dữ liệu một cách không thuần

Không gọi `Date.now()`, `Math.random()` hoặc ghi localStorage trong `computed` rồi kỳ vọng đó là một nguồn thay đổi reactive. Nếu yêu cầu thay đổi theo thời gian, đưa tick/time thành một nguồn Signal/Observable có vòng đời rõ ràng; `computed` chỉ tính từ các nguồn đó.

## 13. Kiểm thử `computed` và chuyển đổi trạng thái

### 13.1. Test giá trị dẫn xuất khi nguồn thay đổi

Các phép thử sau dùng Jasmine và Angular Signals. Chúng không cần khởi tạo Angular component vì `signal`/`computed` có thể được dùng trong ngữ cảnh kiểm thử đơn giản.

```ts
import { computed, signal } from '@angular/core';

describe('computed derived values', () => {
  it('tính tổng từ nguồn và cập nhật khi nguồn thay đổi', () => {
    const quantity = signal(2);
    const unitPrice = signal(125_000);

    const total = computed(() => quantity() * unitPrice());

    expect(total()).toBe(250_000);

    quantity.set(3);
    expect(total()).toBe(375_000);

    unitPrice.set(0);
    expect(total()).toBe(0);
  });

  it('không cần state thứ hai cho số phần tử sau lọc', () => {
    const products = signal([
      { id: 'a', title: 'Angular' },
      { id: 'b', title: 'RxJS' },
      { id: 'c', title: 'NgRx' }
    ]);
    const term = signal('rx');

    const visible = computed(() =>
      products().filter(item =>
        item.title.toLowerCase().includes(term().toLowerCase())
      )
    );
    const count = computed(() => visible().length);

    expect(visible().map(item => item.id)).toEqual(['b']);
    expect(count()).toBe(1);

    term.set('');
    expect(count()).toBe(3);

    products.update(items =>
      items.filter(item => item.id !== 'a')
    );
    expect(count()).toBe(2);
  });
});
```

Test này khẳng định **một nguồn ghi cho mỗi ý định**, còn danh sách và số kết quả được tính trực tiếp từ nguồn.

### 13.2. Test lazy và memoization

```ts
it('chỉ tính lại khi cần đọc sau thay đổi nguồn', () => {
  const value = signal(1);
  let executions = 0;

  const doubled = computed(() => {
    executions++;
    return value() * 2;
  });

  expect(executions).toBe(0);

  expect(doubled()).toBe(2);
  expect(doubled()).toBe(2);
  expect(executions).toBe(1);

  value.set(2);
  expect(executions).toBe(1);

  expect(doubled()).toBe(4);
  expect(executions).toBe(2);
});
```

Nếu một phép tính bị đánh dấu thay đổi vì dependency nhưng giá trị cuối cùng thực tế bằng nhau, logic equality có thể ngăn các consumer khác nhận thay đổi không cần thiết. Test ở đây chỉ tập trung vào thời điểm chạy hàm tính.

### 13.3. Test dependency động

```ts
it('chỉ theo dõi nhánh được đọc trong lần tính hiện tại', () => {
  const useLeft = signal(true);
  const left = signal(10);
  const right = signal(100);
  let executions = 0;

  const chosen = computed(() => {
    executions++;
    return useLeft() ? left() : right();
  });

  expect(chosen()).toBe(10);
  expect(executions).toBe(1);

  // right chưa được đọc: không phải dependency hiện tại.
  right.set(200);
  expect(chosen()).toBe(10);
  expect(executions).toBe(1);

  useLeft.set(false);
  expect(chosen()).toBe(200);
  expect(executions).toBe(2);

  // Sau khi chuyển nhánh, left không còn là dependency hiện tại.
  left.set(50);
  expect(chosen()).toBe(200);
  expect(executions).toBe(2);

  right.set(300);
  expect(chosen()).toBe(300);
  expect(executions).toBe(3);
});
```

### 13.4. Test cập nhật bất biến và dữ liệu rỗng

```ts
it('tính lại với mảng mới và xử lý nguồn rỗng', () => {
  const products = signal<readonly { id: string; price: number }[]>([]);
  const total = computed(() =>
    products().reduce((sum, item) => sum + item.price, 0)
  );

  expect(total()).toBe(0);

  products.update(items => [
    ...items,
    { id: 'p1', price: 100_000 }
  ]);

  expect(total()).toBe(100_000);

  products.set([]);
  expect(total()).toBe(0);
});
```

### 13.5. Kiểm thử component Angular

Với `CourseCatalogComponent` ở mục 6, có thể viết test đơn giản:

```ts
import { TestBed } from '@angular/core/testing';

describe('CourseCatalogComponent', () => {
  it('thay từ khóa thì danh sách dẫn xuất thay, không cần sync thủ công', () => {
    const fixture = TestBed.createComponent(CourseCatalogComponent);
    const component = fixture.componentInstance;

    expect(component.visibleCount()).toBe(2);

    component.keyword.set('rxjs');
    expect(component.visibleCourses().map(item => item.id)).toEqual(['c2']);
    expect(component.visibleCount()).toBe(1);

    component.category.set('angular');
    expect(component.visibleCount()).toBe(0);

    fixture.detectChanges();
    expect(fixture.nativeElement.textContent)
      .toContain('Không có khóa học đáp ứng bộ lọc.');
  });
});
```

Ở đây khóa học `c3` có `published: false` nên không được hiển thị ngay cả khi không lọc. Test không cần `fakeAsync` vì các phép tính `computed` ở ví dụ này là đồng bộ.

### 13.6. Khi kết quả nguồn tới từ HTTP

Nếu component tải dữ liệu qua `toSignal(http$)`, hãy kiểm thử **hai lớp riêng**:

1. **Luồng bất đồng bộ:** request được tạo đúng, lỗi được ánh xạ thành trạng thái, request cũ bị `switchMap` hủy khi input mới có hiệu lực.
2. **Phép dẫn xuất đồng bộ:** khi `state` có dữ liệu `loaded`, `computed` lọc, đếm và tính nhãn đúng; khi `state` là `loading/error`, template không hiển thị kết quả sai.

Để kiểm tra HTTP, dùng `HttpTestingController`; để kiểm tra thời gian/độ trễ, dùng `TestScheduler` hoặc công cụ thời gian giả của Angular phù hợp. **Không cần tạo HTTP thật chỉ để kiểm thử hàm `computed` thuần**.

### 13.7. Ma trận tình huống cần kiểm thử

| Sự kiện | Kết quả mong đợi |
| --- | --- |
| Khởi tạo state nguồn | `computed` trả giá trị đúng ở lần đọc đầu |
| Thay đổi nguồn bằng `set/update` | Đọc lại nhận giá trị mới |
| Đọc lặp mà dependency không đổi | Không chạy lại phép tính vô ích |
| Thay đổi Signal ở nhánh không được đọc | Không làm đổi kết quả nhánh hiện tại |
| Chuyển nhánh điều kiện | Dependency được cập nhật theo lần đọc hiện tại |
| Mảng nguồn rỗng | Bộ lọc cho `[]`, count bằng 0, không throw |
| Mảng có mục không thỏa điều kiện | Dẫn xuất bỏ đúng mục đó |
| ID được chọn không còn trong nguồn | `selectedItem` trả `null` theo hợp đồng |
| Tạo mảng mới khi thêm/sửa item | Những giá trị dẫn xuất liên quan cập nhật |
| HTTP trả lỗi | State chuyển `error`, `computed` không biến lỗi thành dữ liệu giả |
| Truy vấn mới đến khi request cũ còn chờ | Luồng RxJS hủy/loại kết quả cũ theo chính sách |
| Component bị hủy | Subscription HTTP/DOM của interop được dọn; `computed` không tự có request riêng |

## 14. Bài tập thực hành

Một màn hình Angular quản lý **giỏ hàng khóa học**. Dữ liệu mẫu cho trước:

| Mã | Khóa học | Đơn giá (VND) | Số lượng |
| --- | --- | ---: | ---: |
| `c1` | Angular Signals | 250.000 | 2 |
| `c2` | RxJS trong Angular | 180.000 | 1 |
| `c3` | NgRx Effect | 300.000 | 0 |

Người dùng có thể thay đổi số lượng, nhập từ khóa để lọc phần hiển thị và nhập mã giảm giá `SAVE10` để giảm **10% tổng tiền trước giảm**, làm tròn đến đồng gần nhất. Không có phí vận chuyển. Mặt hàng có số lượng 0 không được tính vào tổng hoặc số lượng; yêu cầu vẫn cho phép hiển thị hoặc ẩn chúng tùy bộ lọc. Không cộng thêm một lượt mua nào khác ngoài dữ kiện trên.

### 14.1. Yêu cầu

1. Khai báo trạng thái nguồn `lines = signal<readonly CartLine[]>(...)`, `keyword = signal('')` và `coupon = signal<'NONE' | 'SAVE10'>('NONE')`.
2. Viết `activeLines = computed(...)` chỉ lấy các dòng có `quantity > 0`.
3. Viết `visibleLines = computed(...)` lọc theo từ khóa trên `activeLines`, không sửa mảng nguồn.
4. Viết `itemCount = computed(...)` tính **tổng số đơn vị** (không phải số dòng) từ `activeLines`.
5. Viết `subtotalVnd = computed(...)`, `discountVnd = computed(...)` và `payableVnd = computed(...)`. Không giữ thêm các giá trị này dưới dạng `signal` ghi.
6. Viết hàm `changeQuantity(courseId, quantity)` cập nhật theo kiểu bất biến, chặn số âm.
7. Viết test khi tăng `c2` từ 1 lên 2, xóa `c1` bằng cách đặt quantity 0 và áp dụng mã giảm giá.
8. Nếu danh sách khóa học được lấy từ HTTP theo bộ lọc server, giải thích phần nào thuộc RxJS/`toSignal` và phần nào vẫn là `computed`.
9. Nếu người dùng được chọn một dòng để thao tác và lựa chọn cần tự reset khi dòng biến mất, so sánh `signal` + `computed` với `linkedSignal`.

### 14.2. Gợi ý tự đối chiếu

Với dữ liệu ban đầu:

\[
\text{subtotal}=2\times250{,}000+1\times180{,}000=680{,}000\ \text{VND}
\]

Khi dùng `SAVE10`: giảm `68.000 VND` và còn `612.000 VND`. `itemCount` ban đầu bằng **3 đơn vị** (2 + 1 + 0), không phải 2 hay 3 dòng hiển thị.

Khi tăng `c2` lên 2 trong khi `c1` vẫn là 2: tổng trước giảm bằng `860.000 VND`, giảm 10% còn `774.000 VND`. Khi đặt `c1` về 0 và `c2` vẫn 2, tổng trước giảm bằng `360.000 VND`, có `SAVE10` thì còn `324.000 VND`.

**Phương pháp đối chiếu:** mọi phép tính tiền đều đọc `activeLines()` hoặc `subtotalVnd()`, không dùng một biến `totalWritable` phải tự cập nhật trong handler. Đột biến mảng trực tiếp không hợp lệ. Nếu danh sách từ HTTP, nguồn bất đồng bộ cập nhật `state` rồi phép lọc/tính tiền vẫn là dẫn xuất đồng bộ ở nơi phù hợp. Tách đề và phần tự đối chiếu để người học thử giải trước khi xem các số mẫu.

## Ghi nhớ

- **`computed()` biểu diễn giá trị tính được từ Signal nguồn**, không phải nơi lưu state thứ hai để ghi bằng `set/update`.
- **Chỉ đọc, lazy và memoized:** Angular theo dõi những Signal thực sự được đọc, đánh dấu giá trị dẫn xuất khi dependency thay đổi và tính lại khi có nhu cầu.
- **Dependency là động:** các nhánh điều kiện có thể thêm hoặc bỏ dependency theo lần tính hiện tại.
- **Cập nhật nguồn theo hướng bất biến:** không `push`/`sort` trực tiếp mảng thuộc nguồn và mong `computed` tự thấy thay đổi.
- **Giữ phép tính thuần:** không gọi HTTP, ghi state khác hay thực hiện side effect trong `computed`.
- **Phân biệt công cụ:** `computed` cho dữ liệu dẫn xuất chỉ đọc; `linkedSignal` khi một giá trị còn cần người dùng ghi và reset theo nguồn; RxJS/`toSignal` cho dữ liệu bất đồng bộ; NgRx selector cho state dẫn xuất do Store sở hữu.
- **Kiểm thử cả công thức và cơ chế reactive:** giá trị ban đầu, nguồn thay đổi, mảng rỗng, nhánh dependency, tính lazy/memoized, dữ liệu lỗi thời và vòng đời request.
