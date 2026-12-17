# Dependency tracking khi đọc Signal trong ngữ cảnh phản ứng

Trong Angular, một Signal không chỉ là một biến có thể gọi như hàm. Khi code **đọc giá trị Signal bên trong một ngữ cảnh phản ứng**, Angular có thể ghi nhận rằng ngữ cảnh ấy phụ thuộc vào Signal vừa được đọc. Nhờ đó, khi trạng thái thay đổi, Angular biết phép tính nào cần được xem xét lại hoặc view nào cần được cập nhật, thay vì buộc lập trình viên tự đăng ký và gọi lại tất cả hàm liên quan.

Bài này thuộc chương **Signals** của module **ANGULAR_REACTIVE_PROGRAMMING**. Phạm vi module là tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Trọng tâm bài học là **dependency tracking khi đọc Signal**, bao gồm các nhánh điều kiện, ranh giới đồng bộ/bất đồng bộ, quyền cập nhật state và cách kiểm thử phụ thuộc thực sự đã được theo dõi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt việc **đọc Signal** với việc **đọc Signal bên trong một reactive consumer**.
2. Giải thích cách `computed`, `effect` và template Angular theo dõi những Signal thực sự được đọc.
3. Mô tả **dynamic dependency tracking**: khi điều kiện thay đổi, phụ thuộc cũ có thể được gỡ và phụ thuộc mới được thêm.
4. Giải thích tính **lazy**, **memoized** của `computed` và thời điểm giá trị được tính lại.
5. Sử dụng `untracked` có chủ đích để đọc một Signal mà không đưa nó vào tập dependency.
6. Nhận diện những trường hợp không được tracking như callback bất đồng bộ sau `await`, đọc ngoài reactive context, hoặc thay đổi object bằng mutation tại chỗ.
7. Áp dụng tracking trong một component Angular `OnPush`, kết nối RxJS/NgRx với Signals và viết kiểm thử xác minh dependency động.

## 1. Mô hình tư duy: nguồn, consumer và cạnh phụ thuộc

Giả sử danh sách khóa học được lưu bằng Signal `courses`. Một phép tính `completedCount` đếm số khóa đã hoàn thành:

~~~typescript
import { computed, signal } from '@angular/core';

interface Course {
  id: number;
  title: string;
  completed: boolean;
}

const courses = signal<readonly Course[]>([
  { id: 1, title: 'Signals', completed: true },
  { id: 2, title: 'RxJS', completed: false }
]);

const completedCount = computed(
  () => courses().filter(course => course.completed).length
);

console.log(completedCount()); // 1

courses.set([
  { id: 1, title: 'Signals', completed: true },
  { id: 2, title: 'RxJS', completed: true }
]);

console.log(completedCount()); // 2
~~~

Ở đây:

- `courses` là **nguồn dữ liệu phản ứng** (*producer*) chứa danh sách.
- `completedCount` là một **computed Signal**, dùng giá trị của `courses` để tính kết quả.
- Trong khi hàm của `computed` thực thi, lời gọi `courses()` được ghi nhận là một **dependency**.
- Khi `courses` đổi, kết quả cũ của `completedCount` không còn được coi là hợp lệ. Lần đọc cần thiết tiếp theo có thể khiến nó tính lại.

~~~mermaid
flowchart LR
    C[("courses: WritableSignal<Course[]>")]
    P["completedCount: computed"]
    V["Angular template"]
    C -->|"được đọc trong hàm tính"| P
    P -->|"được đọc trong view"| V
    C -. "set/update thay đổi" .-> P
    P -. "giá trị cần kiểm tra lại" .-> V
~~~

**Cạnh phụ thuộc không được tạo ra chỉ vì hai biến cùng tồn tại.** Nó được ghi nhận khi reactive consumer đang thực thi **thực sự đọc** producer qua `courses()`, hoặc qua một hàm khác cuối cùng gọi `courses()` trong cùng ngữ cảnh.

### Các khái niệm cần phân biệt

| Thuật ngữ | Vai trò | Ví dụ |
| --- | --- | --- |
| **Producer** | Nơi cung cấp giá trị được đọc | `signal(0)`, một `computed` khác |
| **Reactive consumer** | Ngữ cảnh đang thực thi và ghi nhận dependency | Hàm tính `computed`, callback `effect`, template |
| **Dependency** | Quan hệ consumer đã đọc producer trong lần chạy được theo dõi | `completedCount → courses` |
| **Invalidation** | Phụ thuộc thay đổi khiến kết quả trước đó cần được xem xét lại | `courses.set(newArray)` |
| **Recomputation** | Phép tính `computed` chạy lại khi cần giá trị | Lần gọi `completedCount()` sau thay đổi |
| **Change detection** | Angular cập nhật/kiểm tra view khi có thay đổi phù hợp | Template hiển thị số mới |

Không nên đồng nhất ba từ cuối: Signal thay đổi có thể khiến một computed mất hiệu lực, nhưng **không có nghĩa hàm computed lập tức chạy lại ngay tại lệnh `set`**, cũng không có nghĩa DOM đồng bộ hoàn tất trước khi lệnh `set` trả về.

## 2. Đọc Signal ở đâu thì được tracking?

Một Signal là hàm getter. Cùng một lời gọi `count()` có thể được **theo dõi** hoặc chỉ là **đọc snapshot**, tùy ngữ cảnh.

~~~typescript
import { computed, signal } from '@angular/core';

const count = signal(1);

// Đọc thông thường: lấy giá trị tại thời điểm này.
const snapshot = count(); // 1

// Đọc trong computed: tạo dependency khi computed được đánh giá.
const doubled = computed(() => count() * 2);

count.set(4);

console.log(snapshot); // 1: biến number không tự thay đổi.
console.log(doubled()); // 8: computed lấy giá trị mới.
~~~

`snapshot` là một number đã được gán. Nó không biến thành Signal chỉ vì nguồn giá trị ban đầu là Signal. Nếu muốn kết quả dẫn xuất luôn gắn với nguồn, hãy biểu diễn nó dưới dạng `computed` hoặc dùng Signal ngay tại nơi cần đọc.

### Bảng ngữ cảnh đọc

| Nơi thực hiện `mySignal()` | Có trở thành dependency? | Vì sao? |
| --- | --- | --- |
| Bên trong callback `computed(() => ...)` đang được đánh giá | **Có** | Angular đang theo dõi các nguồn được đọc của computed |
| Bên trong callback `effect(() => ...)` khi effect thực thi | **Có** | Effect theo dõi các Signal được đọc để chạy lại khi chúng đổi |
| Biểu thức template Angular đang render | **Có** | Angular ghi nhận Signal được đọc trong view |
| Trong một hàm helper được gọi đồng bộ từ computed/effect/template | **Có** | Tracking đi theo ngữ cảnh thực thi, không dựa vào tên hàm |
| Trong event handler thông thường không nằm trong reactive consumer | **Không tự động** | Handler lấy snapshot tại thời điểm gọi |
| Trong code khởi tạo/module ngoài reactive context | **Không** | Không có reactive consumer đang được tracking |
| Trong callback được truyền cho `untracked` | **Không** | Tracking bị chủ động tắt trong phạm vi callback |
| Trong continuation sau `await` hoặc callback async chạy về sau | **Không theo ngữ cảnh reactive ban đầu** | Reactive context không tự lan qua ranh giới async |

**Lưu ý về event handler:** khi người dùng nhấn nút, Angular có thể chạy change detection do chính event, nhưng điều đó **không biến mọi lần đọc Signal trong handler thành dependency của template hoặc computed**. Cơ chế thông báo sự kiện và cơ chế theo dõi dependency là hai chuyện khác nhau.

## 3. computed: phụ thuộc được ghi khi phép tính thực thi

`computed` tạo **read-only Signal** chứa giá trị suy ra từ những Signal khác. Hàm tính của computed được đánh giá **lazily**: nếu không ai đọc computed, Angular không cần thực hiện phép tính chỉ vì bạn vừa khai báo nó.

~~~typescript
import { computed, signal } from '@angular/core';

const price = signal(100);
const quantity = signal(2);
let evaluations = 0;

const total = computed(() => {
  evaluations++;
  return price() * quantity();
});

console.log(evaluations); // 0: chưa ai đọc total.
console.log(total());      // 200
console.log(evaluations); // 1
console.log(total());      // 200: dùng kết quả đã nhớ.
console.log(evaluations); // 1

quantity.set(3);
console.log(evaluations); // 1: set không bắt buộc gọi hàm ngay.
console.log(total());      // 300: cần giá trị nên đánh giá lại.
console.log(evaluations); // 2
~~~

Khi chưa có thay đổi phù hợp, `computed` **memoize** kết quả. Việc nhiều nơi gọi `total()` không đồng nghĩa mỗi nơi tự chạy lại toàn bộ hàm nhân giá. Khi một producer trong tập phụ thuộc thay đổi, cache tính toán cần được kiểm tra trước khi được dùng tiếp.

~~~mermaid
sequenceDiagram
    participant UI as Nơi đọc
    participant CM as computed total
    participant S as quantity Signal
    UI->>CM: total() lần đầu
    CM->>S: quantity()
    S-->>CM: 2
    CM-->>UI: 200, lưu cache
    UI->>CM: total() lần nữa
    CM-->>UI: 200 từ cache
    Note over S: quantity.set(3)
    UI->>CM: total() sau khi thay đổi
    CM->>S: quantity()
    S-->>CM: 3
    CM-->>UI: 300, cập nhật cache
~~~

**Không dùng computed để thực hiện side effect** như `http.get(...).subscribe()`, dispatch action hoặc ghi DOM. Hàm tính nên là phép dẫn xuất thuần từ giá trị đầu vào; việc nó được đánh giá lại là quyết định tối ưu của hệ thống phản ứng, không phải lịch thực thi sự kiện nghiệp vụ.

## 4. Dynamic dependency tracking: chỉ theo dõi những gì đã đọc

Dependency trong computed **không cố định theo phần code có mặt trong hàm**. Angular ghi nhận những Signal **thực sự được đọc trong lần đánh giá gần nhất**. Một nhánh chưa chạy thì những Signal chỉ xuất hiện trong nhánh ấy không phải dependency của lần đánh giá đó.

~~~typescript
import { computed, signal } from '@angular/core';

const showScore = signal(false);
const score = signal(10);
let runs = 0;

const label = computed(() => {
  runs++;
  if (!showScore()) {
    return 'Đang ẩn điểm';
  }
  return 'Điểm: ' + score();
});

console.log(label()); // Đang ẩn điểm
console.log(runs);    // 1

score.set(20);
console.log(label()); // Đang ẩn điểm
console.log(runs);    // 1: score chưa được theo dõi.

showScore.set(true);
console.log(label()); // Điểm: 20
console.log(runs);    // 2: lúc này score được đọc.

score.set(30);
console.log(label()); // Điểm: 30
console.log(runs);    // 3

showScore.set(false);
console.log(label()); // Đang ẩn điểm
console.log(runs);    // 4

score.set(40);
console.log(label()); // Đang ẩn điểm
console.log(runs);    // 4: dependency score đã rời tập theo dõi.
~~~

Trong ví dụ này, `runs` chỉ tăng khi callback `computed` **thực sự chạy**. Đây là test logic dựa trên đọc đồng bộ, không cần suy đoán lịch render của Angular.

### Đồ thị phụ thuộc trước và sau khi bật nhánh


~~~mermaid
flowchart LR
    SHOW[("showScore")]
    SCORE[("score")]
    LABEL["label = computed"]
    SHOW -->|"luôn đọc"| LABEL
    SCORE -. "chưa có cạnh khi showScore=false" .-> LABEL
~~~

~~~mermaid
flowchart LR
    SHOW[("showScore")]
    SCORE[("score")]
    LABEL["label = computed"]
    SHOW -->|"đọc để chọn nhánh"| LABEL
    SCORE -->|"đọc khi showScore=true"| LABEL
~~~

Khi quay về nhánh ẩn, lần đánh giá mới **loại bỏ** dependency `score`. Đó là điểm khác với một danh sách dependency tĩnh được khai báo trước. Cơ chế tương tự cũng áp dụng cho `effect` và biểu thức template với nhánh có điều kiện: tập Signal được theo dõi phụ thuộc vào đường thực thi thực tế.

## 5. Ngắn mạch và nhánh điều kiện có thể đổi dependency

Các toán tử JavaScript `&&`, `||`, `??`, toán tử ba ngôi và `if` đều có thể ảnh hưởng tập Signal được đọc:

~~~typescript
import { computed, signal } from '@angular/core';

const enabled = signal(false);
const threshold = signal(10);
const current = signal(20);

const shouldShowWarning = computed(
  () => enabled() && current() > threshold()
);
~~~

Khi `enabled()` là `false`, JavaScript dừng tại `&&` nên `current()` và `threshold()` **không được gọi**. Chúng không phải dependency của lần đánh giá này. Khi `enabled` thành `true`, hai Signal sau mới được đọc và được thêm vào tập phụ thuộc.

Một lỗi ít hiển nhiên có thể xuất hiện nếu developer vô tình đưa mọi Signal vào phần tính trước nhánh:

~~~typescript
// Không cần đọc giá trị chi tiết khi đang ẩn:
const inefficient = computed(() => {
  const latest = current();
  return enabled() ? latest > threshold() : false;
});

// Chỉ đọc chi tiết khi nhánh có sử dụng:
const efficient = computed(() =>
  enabled() ? current() > threshold() : false
);
~~~

`inefficient` luôn phụ thuộc vào `current` dù giao diện đang tắt cảnh báo. `efficient` chỉ phụ thuộc vào `current` và `threshold` khi `enabled` bật. Kết quả logic có thể giống nhau, nhưng **đồ thị dependency khác nhau**.

Không nên lạm dụng tối ưu thủ công: hãy ưu tiên biểu thức rõ nghĩa rồi kiểm thử khi có vấn đề cập nhật ngoài ý muốn hoặc phép tính nặng.

## 6. Tracking xuyên qua hàm helper được gọi đồng bộ

Angular không chỉ nhìn lời gọi Signal viết trực tiếp trong callback `computed`. Khi reactive consumer gọi một helper và helper đọc Signal **đồng bộ**, lần đọc đó vẫn nằm trong ngữ cảnh được tracking.

~~~typescript
import { computed, signal } from '@angular/core';

const taxRate = signal(0.1);
const subtotal = signal(200);

function calculateTotal(): number {
  // Làm tròn để kết quả ví dụ không phụ thuộc sai số dấu phẩy động.
  return Math.round(subtotal() * (1 + taxRate()));
}

const finalPrice = computed(() => calculateTotal());

console.log(finalPrice()); // 220.
taxRate.set(0.2);
console.log(finalPrice()); // 240.
~~~

Tập dependency gồm `subtotal` và `taxRate` dù `computed` chỉ gọi `calculateTotal()`. Điều này thuận tiện khi trích xuất logic, nhưng cũng là nguồn gốc của **dependency ngầm** nếu helper làm thêm việc không được mong đợi.

Ví dụ helper định dạng có thể đọc một Signal `locale`:

~~~typescript
const locale = signal('vi-VN');
const amount = signal(1500);

function formatAmount(): string {
  return new Intl.NumberFormat(locale()).format(amount());
}

const formatted = computed(() => formatAmount());
~~~

`formatted` phụ thuộc **cả** `locale` và `amount`. Đó là đúng nếu thay đổi ngôn ngữ phải cập nhật giao diện. Nhưng nếu code chỉ cần ghi log ở ngôn ngữ hiện hành **mà không muốn thay đổi locale kích hoạt phép tính khác**, ta cần quyết định ranh giới tracking một cách chủ đích.

## 7. untracked: đọc snapshot mà không thêm dependency

`untracked` trong `@angular/core` cho phép chạy một callback **không ghi nhận** những lần đọc Signal của callback ấy vào reactive consumer đang hoạt động.

~~~typescript
import { computed, signal, untracked } from '@angular/core';

const quantity = signal(2);
const debugTag = signal('first');
let runs = 0;

const doubled = computed(() => {
  runs++;
  const value = quantity();             // Được tracking.
  const tag = untracked(() => debugTag()); // Không tracking.
  console.log('Tính với nhãn debug:', tag);
  return value * 2;
});

console.log(doubled()); // 4; runs = 1.

debugTag.set('second');
console.log(doubled()); // Vẫn 4; runs = 1.

quantity.set(3);
console.log(doubled()); // 6; runs = 2.
~~~

`untracked` **không đóng băng giá trị**: nếu `quantity` thay đổi khiến computed chạy lại, lần đó nó sẽ đọc `debugTag` hiện tại. Chỉ có nghĩa `debugTag` tự thay đổi **không phải lý do trực tiếp** làm computed này mất hiệu lực.

### Khi nào nên dùng?

- Trong `effect`, muốn đọc thêm thông tin phụ trợ để ghi log nhưng không muốn mọi thay đổi của thông tin phụ trợ làm chạy lại effect.
- Gọi một hàm thư viện bên ngoài có thể đọc Signal một cách tình cờ và tạo dependency không chủ đích.
- Lấy snapshot của một Signal để thực hiện thao tác không được quyết định bởi Signal ấy.

### Khi nào KHÔNG dùng?

Nếu UI phải cập nhật khi `debugTag` đổi, bọc `debugTag()` trong `untracked` là **lỗi** chứ không phải tối ưu. Nếu `computed` thực sự cần cả `quantity` và `debugTag` để tạo kết quả, cả hai phải được tracking.

~~~typescript
const caption = computed(() =>
  quantity() + ' chiếc - ' + debugTag()
);

// Không nên dùng untracked(debugTag) ở đây:
// nhãn là một phần của giá trị hiển thị cần cập nhật.
~~~

**Quy tắc:** dùng `untracked` để làm rõ ranh giới phụ thuộc, không dùng nó như cách “sửa” một vòng lặp state chưa được thiết kế đúng.

## 8. effect: đọc được tracking, nhưng thời điểm chạy khác computed

`effect` phù hợp cho những side effect đồng bộ hóa với hệ thống bên ngoài như log, API DOM đặc thù hoặc thư viện không hỗ trợ template binding. Nó theo dõi những Signal được đọc trong callback và có thể chạy lại khi chúng đổi.

~~~typescript
import { Component, effect, signal } from '@angular/core';

@Component({
  selector: 'app-progress-logger',
  standalone: true,
  template: `
    <button type="button" (click)="increment()">Tăng</button>
    <p>Tiến độ: {{ progress() }}</p>
  `
})
export class ProgressLoggerComponent {
  readonly progress = signal(0);
  readonly enabled = signal(true);

  private readonly logEffect = effect(() => {
    if (!this.enabled()) return;
    console.log('Tiến độ hiện tại:', this.progress());
  });

  increment(): void {
    this.progress.update(value => value + 1);
  }
}
~~~

Khi `enabled` là `false`, effect chỉ đọc `enabled()`. Khi bật lại, effect đọc `progress()` và bắt đầu phụ thuộc vào tiến độ; khi tắt, dependency tiến độ được loại bỏ ở lượt effect chạy tương ứng.

**Khác với `computed`:**

- `computed` trả về giá trị dẫn xuất để nơi khác đọc; được đánh giá khi cần và ghi nhớ kết quả.
- `effect` chạy để thực hiện side effect khi hệ thống phản ứng xử lý thay đổi. Đừng giả định callback effect chạy **đồng bộ ngay bên trong `signal.set()`** hoặc chạy đúng một lần cho mỗi lệnh `set` riêng lẻ.
- `effect` mặc định cần **injection context** hoặc cấu hình injector phù hợp. Khi tạo trong component, nó được gắn với vòng đời component.
- Thay vì dùng effect để sao chép `price` vào một Signal `total` khác, hãy dùng `computed` nếu `total` chỉ là giá trị dẫn xuất.

### Side effect có tài nguyên phải dọn

Nếu effect đăng ký vào API bên ngoài, dùng callback cleanup để gỡ tài nguyên trước lần chạy tiếp theo và khi effect bị hủy:

~~~typescript
import { Component, effect, signal } from '@angular/core';

@Component({
  selector: 'app-reminder',
  standalone: true,
  template: `
    <button (click)="change()">Đổi nhắc nhở</button>
  `
})
export class ReminderComponent {
  readonly reminderText = signal('Ôn tập RxJS');
  readonly active = signal(true);

  private readonly reminderEffect = effect(onCleanup => {
    if (!this.active()) return;

    const message = this.reminderText();
    const id = setTimeout(() => {
      console.log('Nhắc nhở:', message);
    }, 1000);

    onCleanup(() => clearTimeout(id));
  });

  change(): void {
    this.reminderText.set('Ôn tập Signals');
  }
}
~~~

Ở mỗi lượt thực thi effect, callback đọc `active` và, khi bật, đọc `reminderText`. Thay đổi một dependency khiến effect được lên lịch chạy lại và cleanup timer của lượt trước được thực hiện trước khi thiết lập timer mới. Khi component bị hủy, Angular cũng dọn effect thuộc component. Ví dụ minh họa lifecycle; trong ứng dụng thật, nếu lịch nhắc cần sống qua nhiều trang, phải đặt chủ sở hữu và chính sách persistence phù hợp.

**Không đặt HTTP request phát sinh từ mỗi thay đổi state vào `computed`.** Nếu cần gọi API khi query thay đổi, dùng pipeline RxJS với `switchMap` hoặc một cơ chế điều phối bất đồng bộ có cleanup và kiểm tra quyền ghi. `effect` không tự bảo đảm request cũ được hủy hay kết quả cũ không ghi đè.

## 9. Ranh giới bất đồng bộ: tracking không tự đi qua await

Reactive consumer ghi nhận những Signal được đọc trong **phần thực thi đồng bộ** của nó. Sau khi chương trình nhường quyền qua `await`, Promise callback, timer hoặc subscription khác, continuation không tự động tiếp tục cùng reactive tracking context ban đầu.

~~~typescript
import { effect, signal } from '@angular/core';

const first = signal('A');
const second = signal('B');

// Đặt đoạn này bên trong một Angular injection context hợp lệ.
effect(() => {
  const a = first(); // Được tracking trong effect.

  void Promise.resolve().then(() => {
    const b = second(); // Không thành dependency của effect trên.
    console.log(a, b);
  });
});
~~~

Khi `first` đổi, effect có thể chạy lại và tạo một Promise continuation mới. Khi chỉ `second` đổi, effect **không chạy lại chỉ vì continuation từng đọc `second()`**. Điều này không liên quan đến tên biến, mà do ngữ cảnh reactive không tự vượt qua lượt bất đồng bộ.

### Thiết kế đúng khi cần cả hai dependency

Đọc cả hai giá trị **trước** ranh giới async:

~~~typescript
// Trong injection context:
effect(() => {
  const a = first();  // Dependency 1.
  const b = second(); // Dependency 2.

  void Promise.resolve().then(() => {
    console.log(a, b);
  });
});
~~~

Điều này bảo đảm effect theo dõi cả `first` và `second`. Tuy nhiên, các Promise continuation cũ **vẫn có thể hoàn tất sau lượt mới**. Nếu callback cập nhật state, phải thêm chính sách hủy/phiên bản:

~~~typescript
// Pseudocode cốt lõi cho async job có hỗ trợ cleanup.
effect(onCleanup => {
  const key = selectedKey(); // Đọc đồng bộ → dependency.
  let cancelled = false;

  onCleanup(() => { cancelled = true; });

  void lookup(key).then(result => {
    if (cancelled) return;
    // Chỉ cập nhật state nếu request hiện hành vẫn hợp lệ.
    applyResult(result);
  });
});
~~~

`selectedKey`, `lookup` và `applyResult` ở đây là các dependency/adapter minh họa phải được định nghĩa trong service/component thực tế. Cờ `cancelled` **không dừng Promise**; nó chỉ chặn cập nhật sau khi effect cleanup. Nếu có nhiều writer hoặc callback bên ngoài effect, dùng thêm `requestId`/version ở điểm ghi state.

## 10. Angular template là một reactive consumer

Khi template Angular đọc một Signal, Angular ghi nhận Signal là dependency của view tương ứng. Trong component dùng chiến lược `OnPush`, đọc Signal tại template giúp Angular biết view có thể cần được đánh dấu để kiểm tra khi Signal thay đổi.

~~~typescript
import {
  ChangeDetectionStrategy, Component, computed, signal
} from '@angular/core';

interface Course {
  readonly id: number;
  readonly title: string;
  readonly completed: boolean;
}

@Component({
  selector: 'app-course-summary',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button type="button" (click)="toggle()">
      {{ showDetails() ? 'Ẩn chi tiết' : 'Hiện chi tiết' }}
    </button>
    <button type="button" (click)="completeFirst()">
      Hoàn thành khóa đầu
    </button>

    @if (showDetails()) {
      <p>Đã hoàn thành: {{ completedCount() }}</p>
      <ul>
        @for (course of courses(); track course.id) {
          <li>
            {{ course.title }} -
            {{ course.completed ? 'Xong' : 'Chưa xong' }}
          </li>
        }
      </ul>
    } @else {
      <p>Thông tin chi tiết đang ẩn.</p>
    }
  `
})
export class CourseSummaryComponent {
  readonly showDetails = signal(false);

  private readonly writableCourses = signal<readonly Course[]>([
    { id: 1, title: 'Angular Signals', completed: false },
    { id: 2, title: 'RxJS', completed: true }
  ]);
  readonly courses = this.writableCourses.asReadonly();

  readonly completedCount = computed(
    () => this.courses().filter(course => course.completed).length
  );

  toggle(): void {
    this.showDetails.update(value => !value);
  }

  completeFirst(): void {
    this.writableCourses.update(courses =>
      courses.map(course =>
        course.id === 1 ? { ...course, completed: true } : course
      )
    );
  }
}
~~~

Phân tích:

1. Template **luôn** đọc `showDetails()` để quyết định nhánh và tiêu đề nút.
2. Khi `showDetails() === false`, biểu thức `courses()` trong nhánh `@if` **không được đánh giá**, còn `completedCount()` cũng chưa được template đọc. Nếu chưa ai khác đọc computed, hàm lọc chưa cần chạy.
3. Khi bật chi tiết, template đọc `completedCount()` và `courses()`. Computed nhận dependency `courses`; view có các dependency phát sinh từ những biểu thức đang render.
4. `completeFirst()` tạo **mảng mới** và object khóa học mới, nên Signal cập nhật theo bất biến. Lúc nhánh chi tiết đang hiển thị, view có thể cập nhật theo Signal mới.
5. Khi nhánh chi tiết bị hủy, những lần đọc chỉ xảy ra trong nhánh đó không còn là dependency của phần view đang render. Nếu còn một consumer khác đọc `courses()` (ví dụ một Signal/computed khác đang được dùng), consumer đó vẫn có dependency riêng.

### Đồ thị đọc của template thay đổi theo nhánh

~~~mermaid
flowchart TD
    BTN["Nút bật/tắt"] --> SHOW[("showDetails")]
    SHOW --> VIEW["Template OnPush"]
    SHOW --> BRANCH{"showDetails()?"}
    BRANCH -->|"false"| HIDE["Render nhánh ẩn"]
    BRANCH -->|"true"| DETAIL["Render nhánh chi tiết"]
    COURSES[("courses")] --> COUNT["completedCount computed"]
    COUNT --> DETAIL
    COURSES --> DETAIL
    DETAIL --> VIEW
~~~

**Lưu ý:** cách Angular tổ chức view nội bộ và mức độ tối ưu hóa dependency của từng embedded view là chi tiết framework. Tư duy bền vững là: **chỉ những biểu thức đang thực sự được đánh giá mới tạo lần đọc cần tracking**; đừng kỳ vọng một biểu thức nằm trong nhánh chưa render sẽ luôn được tính.

## 11. Dependency tracking không sửa được mutation tại chỗ

Angular phải có một tín hiệu thay đổi hợp lệ thì mới biết dữ liệu cần được kiểm tra. Với `signal` chứa array/object, mặc định phép so sánh dùng **tham chiếu theo `Object.is`**.

~~~typescript
import { computed, signal } from '@angular/core';

interface Lesson {
  id: number;
  done: boolean;
}

const lessons = signal<Lesson[]>([
  { id: 1, done: false }
]);
const doneCount = computed(() =>
  lessons().filter(lesson => lesson.done).length
);

console.log(doneCount()); // 0

// SAI: mutate trực tiếp object đang được giữ trong Signal.
lessons()[0].done = true;

// Không có .set/.update với giá trị mới nên consumer không
// được thông báo một thay đổi state hợp lệ.
console.log(doneCount()); // Có thể vẫn là 0 (cached).

// ĐÚNG: tạo mảng/object mới, đưa qua Signal API.
lessons.update(current => current.map(lesson =>
  lesson.id === 1 ? { ...lesson, done: true } : lesson
));

console.log(doneCount()); // 1
~~~

Thay đổi property của object **không tự động được Angular quan sát sâu**. `asReadonly()` chỉ giới hạn các phương thức ghi trên type Signal, **không deep-freeze** object bên trong. Hãy áp dụng cập nhật bất biến cho state dùng chung.

### Custom equality cũng ảnh hưởng invalidation

~~~typescript
import { computed, signal } from '@angular/core';

const searchTerm = signal('rxjs', {
  equal: (a, b) => a.trim().toLowerCase() === b.trim().toLowerCase()
});

const normalized = computed(() => searchTerm().trim().toLowerCase());

searchTerm.set(' RXJS ');
// Theo equality đã khai báo, giá trị được coi là tương đương.
// Không nên kỳ vọng phép tính phụ thuộc được cập nhật chỉ bởi lần set này.
~~~

Custom `equal` giúp giảm cập nhật không cần thiết khi **ngữ nghĩa nghiệp vụ** thực sự coi hai giá trị là tương đương. Nhưng nó cũng có thể che khuất khác biệt cần hiển thị: nếu UI cần giữ nguyên cách người dùng nhập chữ hoa/chữ thường, equality ở trên không phù hợp cho Signal giữ input thô.

Không gắn so sánh sâu nặng một cách mặc định cho mọi state lớn. Việc chọn equality là một quyết định về **ý nghĩa thay đổi** của dữ liệu, không chỉ về hiệu năng.

## 12. Đọc Signal trong computed khác subscription RxJS

RxJS Observable là luồng notification theo thời gian; Signal thể hiện **giá trị có thể đọc ngay** và dependency tracking của hệ thống Angular.

| Đặc điểm | Angular Signal | RxJS Observable |
| --- | --- | --- |
| Lấy giá trị hiện tại | Gọi `mySignal()` | Thường cần subscription; không phải Observable nào có snapshot đồng bộ |
| Quan hệ phụ thuộc | Được ghi khi reactive consumer đọc Signal | Được thiết lập bằng subscription và toán tử |
| Tính toán dẫn xuất | `computed` | `map`, `scan` và các toán tử khác |
| Hủy theo owner | Computed/template/effect có cơ chế tracking/lifecycle của Angular | Subscription phải được quản lý hoặc gắn với `AsyncPipe`/`takeUntilDestroyed` |
| Thay request cũ | Không tự xử lý hủy công việc nền | `switchMap` có thể unsubscribe inner cũ |
| Lưu state mới nhất | Signal chứa giá trị | `BehaviorSubject`/Store hoặc toán tử chia sẻ phù hợp |

**Không gọi `someObservable.subscribe(...)` bên trong `computed`.** Mỗi lần computed cần tính lại có thể tạo subscription mới, khó kiểm soát lifecycle và kết quả đến muộn.

### Cầu nối từ Observable sang Signal

Angular cung cấp `toSignal` để subscribe vào một Observable trong injection context, nhận giá trị từ Observable rồi cập nhật một Signal:

~~~typescript
import {
  ChangeDetectionStrategy, Component, computed, inject
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { CoursesFacade } from './courses-facade';

@Component({
  selector: 'app-course-count',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<p>Số khóa học: {{ count() }}</p>`
})
export class CourseCountComponent {
  private readonly facade = inject(CoursesFacade);

  readonly courses = toSignal(this.facade.courses$, {
    initialValue: [] as readonly { id: number; title: string }[]
  });

  readonly count = computed(() => this.courses().length);
}
~~~

`CoursesFacade` là service minh họa cung cấp Observable `courses$`. `toSignal` tạo **subscription thật** để nhận dữ liệu từ đó; `computed` đọc Signal được trả về và ghi nhận dependency như bình thường. Theo mặc định, subscription của `toSignal` được dọn theo injection context tạo ra nó. Nếu `toSignal` nằm trong root service, vòng đời có thể dài hơn component.

**Không tạo `toSignal` lặp đi lặp lại bên trong `computed` hoặc template.** Mỗi lần tạo có thể kéo theo subscription mới. Tạo một lần ở phạm vi owner phù hợp rồi tái sử dụng Signal.

### Từ Signal sang Observable

`toObservable` cho phép đưa giá trị Signal vào pipeline RxJS, ví dụ xử lý tìm kiếm với `switchMap`:

~~~typescript
import { Component, inject, signal } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';
import {
  catchError, distinctUntilChanged, map, of, switchMap
} from 'rxjs';
import { HttpClient } from '@angular/common/http';

interface Course {
  id: number;
  title: string;
}

@Component({
  selector: 'app-signal-search',
  standalone: true,
  template: `
    <input [value]="query()" (input)="onInput($event)" />
  `
})
export class SignalSearchComponent {
  private readonly http = inject(HttpClient);
  readonly query = signal('');

  readonly results$ = toObservable(this.query).pipe(
    map(query => query.trim()),
    distinctUntilChanged(),
    switchMap(query => query
      ? this.http.get<readonly Course[]>('/api/courses', {
          params: { q: query }
        }).pipe(catchError(() => of([] as readonly Course[])))
      : of([] as readonly Course[])
    )
  );

  onInput(event: Event): void {
    this.query.set((event.target as HTMLInputElement).value);
  }
}
~~~

Ví dụ trên chỉ mô tả cầu nối; template chưa subscribe `results$` nên **chưa khởi chạy HTTP**. Khi bổ sung `AsyncPipe` hoặc một consumer hợp lệ, pipeline mới có subscriber để thực thi. Ứng dụng cũng phải cấu hình `provideHttpClient()`.

**Điểm cần chú ý:** `toObservable` dùng cơ chế effect của Angular để phản ánh Signal vào Observable. Những lần `set` đồng bộ liên tiếp có thể được **gộp theo chu kỳ ổn định**; không nên mặc định mỗi lệnh `set` sẽ trở thành một notification RxJS riêng biệt. Khi nghiệp vụ cần lưu **mọi sự kiện** (ví dụ tất cả thao tác thanh toán), hãy dùng luồng event phù hợp thay vì biến Signal trạng thái thành event log.

## 13. NgRx: đọc selector như dependency của Signal

Khi ứng dụng dùng NgRx Store, state thường được đọc qua selector. Có thể đưa Observable selector thành Signal để dùng với `computed`:

~~~typescript
import {
  ChangeDetectionStrategy, Component, computed, inject
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { Store } from '@ngrx/store';
import { selectCourses } from './course.selectors';

interface Course {
  readonly id: number;
  readonly completed: boolean;
}

@Component({
  selector: 'app-ngrx-progress',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<p>Hoàn tất: {{ completedCount() }}</p>`
})
export class NgRxProgressComponent {
  private readonly store = inject(Store);
  readonly courses = toSignal(
    this.store.select(selectCourses),
    { initialValue: [] as readonly Course[] }
  );

  readonly completedCount = computed(
    () => this.courses().filter(course => course.completed).length
  );
}
~~~

Giả định `selectCourses` được khai báo và trả kiểu `readonly Course[]`. Cơ chế:

1. Store quản lý state ứng dụng.
2. `store.select(selectCourses)` là Observable selector.
3. `toSignal` chuyển các emission thành giá trị Signal mới.
4. `completedCount` **track Signal `courses`**, không phải trực tiếp “track” object Store.
5. Template đọc `completedCount()`, gắn dependency tới giá trị dẫn xuất của component.

Tùy phiên bản NgRx, `Store.selectSignal` cũng có thể cung cấp Signal trực tiếp từ selector; khi đó không nhất thiết cần `toSignal`. Dù dùng cách nào, hãy giữ **một nguồn sự thật** ở Store và tránh tạo Signal writable thứ hai rồi dùng effect để sao chép cùng dữ liệu một cách thủ công.

Các thao tác cập nhật Store nên đi qua action/reducer/effect theo kiến trúc đã chọn, không gọi API từ `computed`. Nếu selector chứa mảng được mutate tại chỗ hoặc reducer phá vỡ tính bất biến, cơ chế so sánh và cập nhật Signal có thể cho kết quả sai hoặc khó dự đoán.

## 14. Kiểm thử dependency động bằng các hàm thuần

Dependency tracking của `computed` có thể được kiểm tra **không cần TestBed** khi chỉ dùng các Signal và computed thuần.

### Test: nhánh chưa đọc không trở thành dependency

~~~typescript
import { computed, signal } from '@angular/core';

describe('dynamic dependency', () => {
  it('chỉ tính lại khi Signal được đọc ở nhánh hiện hành đổi', () => {
    const show = signal(false);
    const detail = signal(1);
    let evaluations = 0;

    const summary = computed(() => {
      evaluations++;
      return show() ? 'detail=' + detail() : 'hidden';
    });

    expect(summary()).toBe('hidden');
    expect(evaluations).toBe(1);

    detail.set(2);
    expect(summary()).toBe('hidden');
    expect(evaluations).toBe(1);

    show.set(true);
    expect(summary()).toBe('detail=2');
    expect(evaluations).toBe(2);

    detail.set(3);
    expect(summary()).toBe('detail=3');
    expect(evaluations).toBe(3);

    show.set(false);
    expect(summary()).toBe('hidden');
    expect(evaluations).toBe(4);

    detail.set(4);
    expect(summary()).toBe('hidden');
    expect(evaluations).toBe(4);
  });
});
~~~

Test chứng minh **thay đổi `detail` không làm computed chạy lại khi nhánh ẩn không đọc nó**, và khi bật nhánh thì giá trị mới nhất được dùng.

### Test: untracked loại dependency không chủ đích

~~~typescript
import { computed, signal, untracked } from '@angular/core';

it('untracked không tạo dependency từ nhãn debug', () => {
  const amount = signal(1);
  const debug = signal('A');
  let calls = 0;

  const value = computed(() => {
    calls++;
    const x = amount();
    untracked(() => debug());
    return x * 10;
  });

  expect(value()).toBe(10);
  expect(calls).toBe(1);

  debug.set('B');
  expect(value()).toBe(10);
  expect(calls).toBe(1);

  amount.set(2);
  expect(value()).toBe(20);
  expect(calls).toBe(2);
});
~~~

### Test: cập nhật bất biến mới làm dữ liệu dẫn xuất đổi

~~~typescript
import { computed, signal } from '@angular/core';

it('không phụ thuộc vào mutation object tại chỗ', () => {
  const items = signal<readonly { id: number; done: boolean }[]>([
    { id: 1, done: false }
  ]);
  const done = computed(() =>
    items().filter(item => item.done).length
  );

  expect(done()).toBe(0);

  // Đây là ví dụ chống chỉ định: mutate dữ liệu từ Signal.
  (items()[0] as { id: number; done: boolean }).done = true;
  expect(done()).toBe(0); // Cache chưa bị invalidated.

  items.set(items().map(item => ({ ...item })));
  expect(done()).toBe(1);
});
~~~

Ở test cuối, `items.set(...)` tạo mảng mới để invalidation xảy ra; nó không phải sự khuyến khích mutate object rồi mới copy sau. Code production nên tạo giá trị bất biến **ngay từ đầu** qua `update`/`set`.

## 15. Kiểm thử template OnPush và vòng đời cập nhật

Test đơn vị cho `computed` chưa đủ để khẳng định UI hiển thị đúng. Với Angular, dùng `TestBed` tạo component thực, thực thi change detection, rồi kiểm tra DOM.

~~~typescript
import { TestBed } from '@angular/core/testing';
import { CourseSummaryComponent } from './course-summary.component';

describe('CourseSummaryComponent', () => {
  it('chỉ render chi tiết khi nhánh được bật', () => {
    const fixture = TestBed.createComponent(CourseSummaryComponent);
    const component = fixture.componentInstance;

    fixture.detectChanges();
    expect(fixture.nativeElement.textContent)
      .toContain('Thông tin chi tiết đang ẩn.');

    component.toggle();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent)
      .toContain('Đã hoàn thành: 1');

    component.completeFirst();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent)
      .toContain('Đã hoàn thành: 2');

    component.toggle();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent)
      .toContain('Thông tin chi tiết đang ẩn.');

    fixture.destroy();
  });
});
~~~

Kiểm thử này chủ động gọi `detectChanges()` sau mỗi thao tác nhằm xác nhận DOM, không giả định DOM được cập nhật **đồng bộ ngay tại `signal.set/update`**. Nếu bộ test dùng cấu hình Angular zoneless hoặc scheduler kiểm thử khác, có thể cần `await fixture.whenStable()` hay API ổn định tương ứng trước khi assert.

### Kiểm tra effect phải chú ý lịch thực thi

Tránh viết:

~~~typescript
// Không nên dựa vào giả định này:
count.set(1);
expect(effectSpy).toHaveBeenCalledTimes(2);
// Effect không được bảo đảm chạy đồng bộ ngay trong set().
~~~

Thay vào đó, thiết lập đúng **injection context**, kích hoạt cơ chế change detection/synchronization của Angular và chờ trạng thái ổn định khi cần. Chỉ đếm số lượt effect chạy nếu yêu cầu nghiệp vụ thực sự đòi một hợp đồng có thể kiểm thử như vậy; **effect không phải event log** bảo đảm lưu mọi lần thay đổi trung gian.

## 16. Các lỗi thường gặp khi suy luận dependency

| Nhận định sai hoặc thiếu | Điều thực sự xảy ra | Cách xử lý |
| --- | --- | --- |
| “Gọi `signal()` ở bất cứ đâu đều đăng ký phụ thuộc.” | Chỉ có tracking khi reactive consumer đang thực thi | Phân biệt đọc snapshot và đọc trong computed/effect/template |
| “Mọi Signal được nhắc trong hàm computed đều là dependency.” | Nhánh không chạy thì không đọc, nên không được tracking | Kiểm tra nhánh, `&&`, `?:` và helper |
| “Dependency của computed là cố định vĩnh viễn.” | Angular cập nhật dependency theo mỗi lần đánh giá | Thử bật/tắt điều kiện và kiểm tra số lần tính |
| “`computed` chạy lại ngay khi `set`.” | Computed lazy, memoized và được đánh giá khi cần | Không đặt side effect trong computed |
| “`effect` chạy ngay bên trong `set`.” | Effect được Angular lập lịch theo chu trình phản ứng | Không phụ thuộc thứ tự đồng bộ giả định |
| “Đọc Signal sau `await` vẫn được effect track.” | Continuation async không giữ tracking context ban đầu | Đọc dependency đồng bộ trước khi vào async |
| “Helper gọi từ computed không ảnh hưởng dependency.” | Đọc Signal đồng bộ trong helper vẫn được track | Dùng helper rõ nghĩa hoặc `untracked` có chủ đích |
| “`untracked` cập nhật UI nhanh hơn trong mọi trường hợp.” | Nó có thể che dependency cần thiết | Chỉ bỏ tracking cho dữ liệu phụ trợ thực sự |
| “Gán `const x = signal()` làm x luôn phản ứng.” | x là snapshot thông thường | Dùng `computed` hoặc Signal tại nơi đọc |
| “Đổi property của object trong Signal sẽ kích hoạt cập nhật.” | Mutation tại chỗ không tự thông báo | `set/update` với dữ liệu bất biến |
| “`toSignal` không tạo subscription.” | Nó subscribe vào Observable | Tạo một lần, xác định đúng injection context |
| “Mọi `set` đều thành emission qua `toObservable`.” | Emission có thể phản ánh giá trị sau ổn định | Dùng event stream nếu phải giữ mọi sự kiện |
| “`OnPush` không nhận biết Signal.” | Template đọc Signal được Angular theo dõi | Đọc Signal trong template, để Angular đánh dấu view |
| “`computed` có thể chứa HTTP vì có tracking.” | Computed không có cơ chế hủy request riêng cho mỗi lần tính | Dùng RxJS/NgRx Effect hoặc async mechanism có lifecycle |

## 17. Quy trình thiết kế đồ thị dependency rõ ràng

Khi thêm Signal vào một feature Angular, hãy kiểm tra theo trình tự:

1. **Xác định nguồn thật:** giá trị nào là writable state? Ví dụ `query`, `selectedCourseIds`, `featureFlags`.
2. **Xác định dữ liệu suy ra:** cái gì tính được từ nguồn thì dùng `computed`, không sao chép sang writable Signal không cần thiết.
3. **Ghi các điểm đọc:** computed, effect, template, helper hay event handler?
4. **Phân tích nhánh động:** trong trạng thái nào một Signal được đọc, trạng thái nào không?
5. **Kiểm tra ranh giới async:** có Signal nào chỉ đọc trong callback Promise/timer không? Có cần đưa snapshot vào trước điểm async?
6. **Kiểm tra side effect:** có đang gọi API, dispatch action hoặc ghi state từ computed không? Có thể chuyển sang một pipeline có chủ sở hữu vòng đời không?
7. **Kiểm tra equality và tính bất biến:** thay đổi có đi qua `set/update` và mang giá trị mới theo chính sách `equal` không?
8. **Xác định chủ sở hữu:** component, feature service, root service, Store; bridge `toSignal` và `effect` sống tới khi nào?
9. **Viết test dependency:** thay nguồn ở nhánh đang ẩn/bật, dùng `untracked`, xác minh kết quả tính lại chính xác.
10. **Viết test view:** với `OnPush`, kiểm tra DOM sau change detection và xác minh nhánh điều kiện render đúng.

## 18. Bài tập: bộ lọc tiến độ của một màn hình học tập

**Tình huống:** một trang khóa học sử dụng ba Signal:

- `showDetails = signal(false)` để bật hoặc tắt phần thống kê.
- `lessons = signal<readonly Lesson[]>(...)` lưu danh sách bài học với `done: boolean`.
- `debugMode = signal(false)` điều khiển phần log nội bộ; khi thay đổi, không được tự làm phép tính đếm bài hoàn thành chạy lại nếu log chỉ là thông tin phụ trợ.

Yêu cầu giao diện:

1. Khi tắt `showDetails`, hiển thị “Đã ẩn thống kê”, không cần tính số bài hoàn thành.
2. Khi bật, hiển thị đúng số bài có `done === true`.
3. Khi thêm/xóa/đổi trạng thái bài học, dùng cập nhật bất biến.
4. Nếu `showDetails` đang tắt, thay đổi `lessons` không được buộc `computed` thống kê chạy lại ngay.
5. Một effect ghi log khi `showDetails` đổi, được phép đọc `debugMode` để thêm nhãn nhưng không được coi `debugMode` là dependency làm trigger log.
6. Component dùng `OnPush` và được kiểm thử sau khi cập nhật Signal.

### Yêu cầu thực hiện

- Viết `computed` có dependency động.
- Vẽ hai đồ thị trước/sau khi bật `showDetails`.
- Dùng `untracked` đúng chỗ trong effect.
- Viết test cho chuỗi: ban đầu ẩn → sửa danh sách → vẫn ẩn → bật → hiện số đúng → tắt → sửa tiếp → không tính lại.
- Viết test cập nhật DOM trong component.
- Giải thích vì sao một callback `setTimeout(() => lessons())` bên trong effect không tạo dependency `lessons` nếu không có lần đọc đồng bộ.

### Gợi ý tự đối chiếu

~~~typescript
import { computed, effect, signal, untracked } from '@angular/core';

interface Lesson {
  readonly id: number;
  readonly done: boolean;
}

// Đặt đoạn tạo effect bên trong injection context hợp lệ.
const showDetails = signal(false);
const debugMode = signal(false);
const lessons = signal<readonly Lesson[]>([
  { id: 1, done: false },
  { id: 2, done: true }
]);

const completed = computed(() =>
  showDetails()
    ? lessons().filter(lesson => lesson.done).length
    : null
);

effect(() => {
  const visible = showDetails(); // Dependency của effect.
  const debug = untracked(() => debugMode());
  console.log('Thống kê đang', visible ? 'hiện' : 'ẩn', debug);
});

// Cập nhật bất biến.
lessons.update(current =>
  current.map(item =>
    item.id === 1 ? { ...item, done: true } : item
  )
);
~~~

Ở đây `completed()` trả `null` khi phần thống kê ẩn. Khi `showDetails() === false`, `lessons()` không được đọc trong computed, nên không tạo dependency ở nhánh đó. Effect chỉ track `showDetails`; `debugMode` được đọc để log nhưng không tự khiến effect chạy lại. Một test nghiêm túc cần kiểm chứng cả **giá trị** lẫn **số lượt hàm computed chạy**, đồng thời xem DOM sau khi view được cập nhật.

## Tổng kết

**Dependency tracking của Angular Signals xảy ra khi Signal được đọc trong một reactive consumer đang thực thi.** `computed` theo dõi nguồn đã đọc, tính toán lazy và ghi nhớ kết quả; `effect` theo dõi lần đọc để thực hiện side effect theo cơ chế lập lịch của Angular; template tạo dependency cho view đang render. Tập phụ thuộc là **động**: nhánh không chạy không tạo dependency, còn helper đồng bộ có thể tạo dependency ngầm. `untracked` cho phép đọc thông tin phụ trợ mà không theo dõi; ranh giới bất đồng bộ không tự giữ reactive context. Muốn cập nhật đáng tin cậy, hãy kết hợp **state bất biến, equality phù hợp, quyền sở hữu lifecycle và kiểm thử nhánh điều kiện**; với tác vụ HTTP bất đồng bộ, tiếp tục dùng RxJS/NgRx và chính sách hủy request hoặc kiểm tra quyền ghi trạng thái thích hợp.
