# Nhận diện vòng lặp cập nhật và effect kích hoạt lẫn nhau

Trong Angular, `signal()` giữ trạng thái hiện tại, `computed()` tính giá trị dẫn xuất, còn `effect()` thực hiện công việc khi những Signal mà nó đọc thay đổi. Sự phân công này rất hữu ích, nhưng một thiết kế thiếu ranh giới có thể tạo ra **vòng phản hồi cập nhật**: effect A đọc Signal X rồi ghi Y, effect B đọc Y rồi ghi lại X. Mỗi lần cập nhật lại kích hoạt một lần chạy tiếp theo, khiến ứng dụng xử lý lặp, ghi log liên tục, gọi API trùng hoặc hiển thị dữ liệu bất ổn.

Ví dụ, lập trình viên muốn đồng bộ số lượng và tổng tiền. Họ viết một effect cập nhật `total` từ `quantity`, rồi một effect khác “sửa” `quantity` theo `total`. Khi các công thức không có điểm dừng ổn định, hai effect có thể kích hoạt qua lại. Đây **không nhất thiết** là một vòng gọi hàm đệ quy trên cùng call stack: Angular lập lịch effect theo cơ chế phản ứng. Lỗi nằm ở **chu trình phụ thuộc và ghi trạng thái**, không chỉ ở `setTimeout` hoặc tốc độ CPU.

Bài thuộc chương **Effect và side effect**, mô-đun **ANGULAR_REACTIVE_PROGRAMMING**. Mô-đun tập trung tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, phối hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy request cũ và kiểm thử chuyển đổi trạng thái. Chủ đề cụ thể là **nhận diện vòng lặp cập nhật và effect kích hoạt lẫn nhau**, từ sơ đồ nhân quả đến refactor và kiểm thử.

**Mục tiêu sau bài học:**

- Giải thích khi nào `effect` chạy, Signal nào trở thành dependency và vì sao một lệnh ghi có thể làm effect chạy lại.
- Nhận diện vòng tự kích hoạt, vòng gián tiếp qua nhiều effect, vòng qua FormControl, Router, RxJS hoặc NgRx.
- Phân biệt vòng phản hồi thật với nhiều lượt chạy hợp lệ và với kết quả bất đồng bộ đến muộn.
- Dùng `computed` cho dữ liệu suy ra, event handler cho ý định người dùng, `linkedSignal` khi cần giá trị vừa phụ thuộc vừa có thể ghi.
- Dùng `untracked`, điều kiện so sánh, `onCleanup` và teardown **đúng vai trò**, không xem chúng như cách chữa mọi vòng lặp.
- Viết kiểm thử phát hiện việc một tác động người dùng gây số lần cập nhật hoặc số HTTP request bất thường.

## 1. Effect hoạt động thế nào trong mô hình Signals?

Một writable Signal được đọc bằng lời gọi `count()` và có thể được ghi bằng `count.set(...)` hoặc `count.update(...)`. Một `computed` tạo kết quả đồng bộ, chỉ đọc, dựa trên những Signal mà phép tính sử dụng. Một `effect` thì theo dõi các Signal được đọc trong lần chạy của nó, rồi thực hiện callback ban đầu và chạy lại khi một dependency liên quan thay đổi.

~~~typescript
import {
  Component,
  effect,
  signal,
} from '@angular/core';

@Component({
  selector: 'app-effect-log',
  standalone: true,
  template: `
    <p>Giá trị: {{ count() }}</p>
    <button type="button" (click)="increase()">Tăng</button>
  `,
})
export class EffectLogComponent {
  readonly count = signal(0);

  constructor() {
    effect(() => {
      // Đọc count() tạo dependency cho effect này.
      console.log('Số lượng hiện tại:', this.count());
    });
  }

  increase(): void {
    this.count.update((current) => current + 1);
  }
}
~~~

Callback `effect` được Angular lên lịch trong cơ chế đồng bộ hóa thay đổi, **không phải hàm đồng bộ được gọi trực tiếp trong mọi lần `count.set(...)`**. Effect chạy ít nhất một lần khi được tạo và được chạy lại khi những dependency đã theo dõi thay đổi. Các lần ghi quá gần nhau có thể được ổn định/gộp trước khi effect chạy; đừng xem mỗi lần `set` là một sự kiện bắt buộc có một lần effect tương ứng.

**Quy ước cho các đoạn code ngắn:** những snippet đặt `effect(...)` ở cấp tệp chỉ để mô tả quan hệ đọc–ghi, nhất là phản ví dụ không nên chạy. Trong ứng dụng Angular thật, tạo effect trong **injection context** như constructor/field initializer của component hoặc service do Angular khởi tạo, hoặc truyền `Injector` tường minh theo API. Không sao chép các phản ví dụ vào runtime chỉ để quan sát vòng lặp.

Các đặc điểm quan trọng:

1. **Dependency được phát hiện khi đọc:** `this.count()` trong callback làm effect phụ thuộc `count`.
2. **Dependency thay đổi động:** mỗi lần effect chạy, những Signal thực sự được đọc có thể khác nhau theo nhánh điều kiện.
3. **Việc ghi khác việc đọc:** gọi `someSignal.set(...)` không tự làm `someSignal` trở thành dependency; nguy cơ vòng xuất hiện khi có đường đọc–ghi quay trở lại một nguồn được theo dõi.
4. **Effect là cơ chế side effect:** kết nối state với logging, API imperative, browser storage hoặc thư viện bên ngoài; không nên dùng mặc định để chép một phép tính sang writable Signal khác.
5. **Vòng đời:** effect được tạo trong injection context của Angular có cơ chế cleanup phù hợp; tạo subscription/timer bên trong effect vẫn cần cleanup riêng.

Angular phân biệt effect gắn với ngữ cảnh component/view và effect ở ngữ cảnh root; lịch thực thi có thể khác nhau. **Không nên thiết kế bất biến nghiệp vụ dựa vào thứ tự tuyệt đối giữa nhiều effect hoặc giả định effect chạy đồng bộ ngay sau một lệnh `set`.**

## 2. Đọc–ghi dependency: vẽ đồ thị trước khi sửa code

Khi phân tích một effect, hãy ghi rõ **nó đọc gì** và **nó ghi gì**.

~~~text
Signal A ----(được đọc)----> Effect E ----(ghi)----> Signal B
   ^                                                 |
   |                                                 |
   +------------(Effect F đọc B rồi ghi A)------------+
~~~

Đường quay lại A là dấu hiệu vòng phản hồi. Vòng có thể nằm ngay trong một effect, qua hai effect, hoặc đi qua một hệ thống trung gian như FormControl, Router, Subject, HTTP callback hay Store action.

~~~mermaid
flowchart LR
    A["Signal A"] -->|"E1 đọc"| E1["effect E1"]
    E1 -->|"E1 ghi"| B["Signal B"]
    B -->|"E2 đọc"| E2["effect E2"]
    E2 -->|"E2 ghi"| A
~~~

**Đồ thị giúp nhận diện nguy cơ, nhưng không tự chứng minh vòng chạy vô hạn.** Nếu một lần ghi đặt đúng giá trị đã có và Signal không phát hiện thay đổi, vòng có thể tự dừng. Nếu có guard chặt chẽ, một chuỗi cập nhật có thể hội tụ sau một vài bước. Ngược lại, nếu mỗi lần tính tạo một giá trị mới hoặc tăng bộ đếm, vòng có thể tiếp diễn.

| Hiện tượng | Có nhất thiết là lỗi? | Cần kiểm tra |
|---|---|---|
| Effect chạy lần đầu | Không | Đây là hành vi bình thường |
| Effect chạy lại khi dependency thay đổi | Không | Trùng với ý định nghiệp vụ hay không |
| Effect A ghi Signal mà A đọc | **Nguy cơ cao** | Giá trị ghi có đổi thật? Có điểm dừng? |
| Effect A ghi Y, B đọc Y rồi ghi X, A đọc X | **Nguy cơ vòng gián tiếp** | Có cạnh quay về không |
| Tính toán `computed` đọc nhiều Signal | Không | Có side effect/ghi trạng thái không |
| Một click làm hai HTTP request | Có thể là lỗi | Hai subscription, effect phản hồi, hoặc hai nguồn trigger? |
| View render nhiều lần khi thay đổi state | Không kết luận chỉ từ số lần render | Kiểm tra graph, tác động thật, change detection |

Không nên nhầm **vòng phản hồi state** với một vòng lặp `for` thông thường; vấn đề ở đây là *lần ghi mới tạo nguyên nhân cho lần chạy tiếp theo*, thường diễn ra qua nhiều lượt lập lịch.

## 3. Vòng tự kích hoạt: effect vừa đọc vừa tăng cùng Signal

Xét một phản ví dụ ngắn. **Không đưa mẫu này vào component sản xuất để chạy thử không có giới hạn**, vì nó có thể làm ứng dụng lặp cập nhật:

~~~typescript
import { effect, signal } from '@angular/core';

// PHẢN VÍ DỤ – không chạy nguyên mẫu này trong ứng dụng.
const counter = signal(0);

effect(() => {
  const current = counter(); // Effect theo dõi counter.
  counter.set(current + 1);  // Luôn tạo một giá trị khác.
});
~~~

Logic này có chu trình:

~~~text
counter = 0
 -> effect đọc 0, ghi 1
 -> thay đổi counter làm effect có thể chạy lại
 -> effect đọc 1, ghi 2
 -> ... không có điểm dừng nghiệp vụ
~~~

Điểm cốt lõi là **effect đọc `counter()` rồi ghi lại một giá trị mới vào chính dependency của mình**. Cơ chế lập lịch có thể phát hiện/báo lỗi một số trường hợp hoặc dẫn đến nhiều lượt chạy; không được dựa vào runtime để “tự chặn giúp” một mô hình không có điểm dừng.

### Sửa theo ý định nghiệp vụ

Nếu mục tiêu là **tăng khi người dùng bấm**, hãy đặt phép ghi trong event handler:

~~~typescript
import { Component, signal } from '@angular/core';

@Component({
  selector: 'app-safe-counter',
  standalone: true,
  template: `
    <p>Đếm: {{ counter() }}</p>
    <button type="button" (click)="increase()">Tăng</button>
  `,
})
export class SafeCounterComponent {
  readonly counter = signal(0);

  increase(): void {
    this.counter.update((current) => current + 1);
  }
}
~~~

Nếu mục tiêu là **tính gấp đôi** giá trị, hãy dùng `computed`:

~~~typescript
import { computed, signal } from '@angular/core';

const counter = signal(3);
const doubled = computed(() => counter() * 2);

console.log(doubled()); // 6.
counter.set(4);
console.log(doubled()); // 8.
~~~

**Quy tắc:** event handler nhận ý định thay đổi state; `computed` biểu diễn công thức; `effect` phục vụ một công việc bên ngoài state khi dependency thay đổi.

## 4. Vòng gián tiếp: hai effect kích hoạt qua lại

Một vòng gián tiếp khó phát hiện hơn vì mỗi effect **không tự ghi vào Signal nó đọc**, nhưng cả hai ghép thành chu trình:

~~~typescript
import { effect, signal } from '@angular/core';

// PHẢN VÍ DỤ: thiết kế nguy hiểm, không chạy để thử trực tiếp.
const a = signal(1);
const b = signal(1);

effect(() => {
  b.set(a() + 1); // E1 đọc a, ghi b.
});

effect(() => {
  a.set(b() + 1); // E2 đọc b, ghi a.
});
~~~

Đồ thị:

~~~text
a --read--> E1 --set(b = a+1)--> b
^                                |
|                                |
+--set(a = b+1)-- E2 <--read-----+

Không có giá trị cố định thỏa cả:
b = a + 1
a = b + 1
~~~

Đây là hệ phương trình mâu thuẫn. Vì vậy, nếu runtime liên tục thực thi các effect khi giá trị đổi, không có trạng thái ổn định hữu hạn theo quy tắc trên.

Các vòng khác có thể khó thấy hơn:

- Effect A đọc `query()`, ghi `normalizedQuery`; effect B đọc `normalizedQuery()`, sửa lại `query`.
- Effect A đọc `selectedId()`, ghi `currentItem`; effect B đọc `currentItem()`, chọn lại `selectedId`.
- Effect A đọc `formValue()`, gọi `control.setValue`; `valueChanges` cập nhật lại `formValue`.
- Effect A phản ứng với `routeParam()` và điều hướng Router; Router emission lại cập nhật `routeParam`.
- Effect A phát action; NgRx Effect B nhận action và phát lại action làm A chạy tiếp.

**Đường sửa phụ thuộc mô hình nghiệp vụ:** nếu B luôn tính từ A, dùng `computed(B)`; nếu A và B là hai biểu diễn có thể chỉnh (ví dụ °C và °F), chọn **một nguồn chuẩn** và chuyển đổi tại điểm nhận nhập liệu; nếu B là lựa chọn có ràng buộc bởi danh sách A, cân nhắc `linkedSignal`.

## 5. Phân biệt lặp vô hạn với vòng hội tụ và chạy hợp lệ

Không phải mọi effect có lệnh `set` đều gây lặp vô hạn. Ví dụ chuẩn hóa chuỗi sau có thể đạt điểm dừng sau một lần ghi:

~~~typescript
import { effect, signal } from '@angular/core';

// Mẫu có guard, dùng để phân tích chứ không phải lựa chọn ưu tiên.
const name = signal('  Angular  ');

effect(() => {
  const raw = name();
  const normalized = raw.trim();

  if (raw !== normalized) {
    name.set(normalized);
  }
});
~~~

Sau khi `name` thành `'Angular'`, giá trị `trim()` không đổi và điều kiện ghi không còn đúng. Tuy nhiên, việc dùng effect để sửa chính source vẫn khiến ràng buộc “dữ liệu chuẩn hóa” phụ thuộc vào thời điểm effect được chạy. Một consumer có thể đọc bản chưa chuẩn hóa trong khoảng giữa event và lượt effect. **Thiết kế thường rõ ràng hơn là chuẩn hóa ngay tại lệnh ghi**:

~~~typescript
import { signal } from '@angular/core';

const name = signal('');

function changeName(input: string): void {
  name.set(input.trim());
}

changeName('  Angular  ');
console.log(name()); // 'Angular'.
~~~

Hoặc, nếu chỉ cần giá trị chuẩn hóa để tìm kiếm mà vẫn giữ nguyên chuỗi người dùng đã gõ, hãy suy ra:

~~~typescript
import { computed, signal } from '@angular/core';

const rawQuery = signal('');
const normalizedQuery = computed(() =>
  rawQuery().trim().toLowerCase()
);

rawQuery.set('  Angular  ');
console.log(rawQuery());        // '  Angular  '.
console.log(normalizedQuery()); // 'angular'.
~~~

**Một vòng phản hồi có điểm dừng không đồng nghĩa với thiết kế tốt.** Vẫn nên hỏi ai được quyền ghi, có trạng thái trung gian nào bị lộ không và có phát sinh side effect thừa không.

## 6. Lịch chạy effect: đừng phụ thuộc thứ tự giữa các effect

Một lỗi dễ mắc là nghĩ `effect` giống *setter callback* luôn chạy ngay khi một Signal đổi. Angular lên lịch effect trong cơ chế đồng bộ hóa của framework. Effect gắn với component/view và effect ở root context có những đặc điểm lập lịch khác nhau; chi tiết còn tùy phiên bản/ngữ cảnh Angular. Không nên biến thứ tự chạy của các effect thành một điều kiện đúng sai cho nghiệp vụ.

~~~typescript
import { computed, effect, signal } from '@angular/core';

const quantity = signal(1);
const unitPrice = signal(100_000);
const total = computed(() => quantity() * unitPrice());

effect(() => {
  console.log('Báo tổng tiền mới:', total());
});

quantity.set(2);

// Đọc computed ngay; không chờ effect log đã hoàn tất.
console.log(total()); // 200000.
~~~

`computed` trả lại kết quả phù hợp với source hiện tại khi được đọc. Log trong effect là một side effect được Angular thực thi theo lịch. Vì vậy không nên lưu thêm `totalWritable` rồi chờ một effect “đồng bộ hộ” sau lệnh `quantity.set(...)`.

### Đọc Signal sau await không tự tạo dependency

Một điểm dễ gây nhầm lẫn: việc đọc Signal trong callback bất đồng bộ **không nằm trong lần theo dõi dependency đồng bộ** của effect đã kết thúc.

~~~typescript
import { effect, signal } from '@angular/core';

const query = signal('');

effect(() => {
  // Không đọc query() đồng bộ ở đây.
  Promise.resolve().then(() => {
    console.log(query());
  });
});

// Không nên mong query.set(...) tự làm effect trên chạy lại.
~~~

Nếu effect phải phụ thuộc query, đọc query **đồng bộ trước** khi tạo công việc async:

~~~typescript
effect(() => {
  const snapshot = query();

  Promise.resolve().then(() => {
    console.log('Query tại lượt effect:', snapshot);
  });
});
~~~

Mẫu thứ hai tạo dependency phù hợp nhưng **không tự hủy các Promise cũ**. Nếu callback còn ghi state sau khi query đổi hoặc component bị hủy, cần thêm kiểm tra tính hợp lệ của lượt chạy hoặc chọn mô hình RxJS có teardown.

### Cần nghĩ theo kết quả ổn định, không theo từng lệnh set

~~~typescript
const source = signal(0);

effect(() => {
  console.log('Đang quan sát:', source());
});

source.set(1);
source.set(2);
source.set(3);
~~~

Không nên viết kiểm thử cứng rằng ba lệnh `set` đồng bộ trên luôn tương đương **ba lượt gọi effect**. Framework có thể coalesce trước khi thực thi; effect theo dõi state, **không phải hàng đợi lưu mỗi sự kiện**. Nếu nghiệp vụ cần lưu đủ ba sự kiện, dùng nguồn event/action thích hợp thay vì xem effect như consumer của event log.

## 7. Giải pháp chính cho derived state: computed thay effect sao chép

Một nguồn vòng phổ biến là **hai writable Signal cùng mô tả một sự thật**:

~~~typescript
import { effect, signal } from '@angular/core';

const quantity = signal(1);
const unitPrice = signal(120_000);
const total = signal(120_000);

// ANTI-PATTERN: total chỉ là dữ liệu dẫn xuất.
effect(() => {
  total.set(quantity() * unitPrice());
});
~~~

Ban đầu code có thể hoạt động. Nhưng bây giờ `total` cũng có thể được code khác gọi `set(...)`, còn effect sẽ sửa lại vào một thời điểm khác. Nếu thêm effect thứ hai chỉnh `quantity` theo `total`, đồ thị bắt đầu có chu trình. Dùng `computed` loại bỏ trạng thái writable trung gian:

~~~typescript
import { computed, signal } from '@angular/core';

const quantity = signal(1);
const unitPrice = signal(120_000);

const total = computed(() => quantity() * unitPrice());

quantity.set(2);
console.log(total()); // 240000.

unitPrice.set(150_000);
console.log(total()); // 300000.
~~~

Không còn API `total.set`; consumer chỉ đọc kết quả từ đúng nguồn chân lý.

### Hai biểu diễn có thể nhập: một source, hai event handler

Một ví dụ điển hình của việc vô tình tạo hai effect qua lại là ô nhập °C và °F:

~~~typescript
import { computed, signal } from '@angular/core';

const celsius = signal(20);
const fahrenheit = computed(() =>
  celsius() * 9 / 5 + 32
);

function changeCelsius(input: number): void {
  if (Number.isFinite(input)) {
    celsius.set(input);
  }
}

function changeFahrenheit(input: number): void {
  if (Number.isFinite(input)) {
    celsius.set((input - 32) * 5 / 9);
  }
}

changeFahrenheit(68);
console.log(celsius());    // 20.
console.log(fahrenheit()); // 68.
~~~

Các handler chuyển ý định nhập về **một nguồn chuẩn**. Không có effect A ép C theo F rồi effect B ép F theo C. Với form nhập số thực tế, cần xử lý chuỗi đang gõ chưa hợp lệ (`'-'`, `'1.'`) và chính sách làm tròn riêng; không ghi đè ký tự đang nhập qua effect.

### Khi nào tách một nguồn là không đủ?

Nếu nghiệp vụ thực sự yêu cầu hai đối tượng **độc lập** (ví dụ giá đề xuất và giá phê duyệt), hãy giữ hai nguồn riêng, nhưng đổi trạng thái theo **action có điều kiện rõ ràng** như `approvePrice()`, không liên tục ép chúng bằng hai effect. Một nguồn chân lý áp dụng cho **một sự thật**, không phải cấm nhiều Signal writable trong cùng ứng dụng.

## 8. linkedSignal dành cho lựa chọn writable có ràng buộc

Có những giá trị người dùng cần `set` trực tiếp nhưng chúng vẫn phụ thuộc một nguồn khác. Ví dụ phương thức giao hàng phải thuộc danh sách được phép; khi danh sách thay đổi, selection cũ chỉ được giữ nếu còn hợp lệ.

Thay vì dùng một effect đọc options rồi sửa selection và một effect khác đọc selection rồi sửa options, dùng `linkedSignal`:

~~~typescript
import { linkedSignal, signal } from '@angular/core';

interface ShippingOption {
  readonly id: string;
  readonly label: string;
}

const options = signal<readonly ShippingOption[]>([
  { id: 'standard', label: 'Tiêu chuẩn' },
  { id: 'express', label: 'Nhanh' },
]);

const selectedId = linkedSignal({
  source: () => options(),
  computation: (current, previous) => {
    const oldId = previous?.value ?? null;

    if (
      oldId !== null
      && current.some((item) => item.id === oldId)
    ) {
      return oldId;
    }

    return current[0]?.id ?? null;
  },
});

console.log(selectedId()); // 'standard'.
selectedId.set('express'); // Người dùng chọn trực tiếp.

// Nếu options thay đổi mà express còn hợp lệ, giữ lựa chọn.
options.set([
  { id: 'express', label: 'Giao nhanh' },
  { id: 'pickup', label: 'Nhận hàng' },
]);
console.log(selectedId()); // 'express'.

options.set([{ id: 'pickup', label: 'Nhận hàng' }]);
console.log(selectedId()); // 'pickup'.
~~~

`linkedSignal` vừa writable vừa có quy tắc tái tính theo nguồn; nó **không tự chặn mọi `set('invalid')`**. Service/component owner nên cung cấp một method chọn ID có validation, không trao quyền ghi tự do cho mọi consumer.

Không dùng `linkedSignal` cho tổng tiền hoặc số lượng kết quả nếu chúng là derived thuần: `computed` đơn giản và bảo vệ invariant tốt hơn. Đưa user/workspace/tenant vào source nếu selection phải reset khi phạm vi thay đổi; `linkedSignal` không thay thế xác thực/ủy quyền.

## 9. Reactive Forms: vòng qua valueChanges và effect

Một vòng ẩn khác xuất hiện khi hai cơ chế cùng giữ **một giá trị editable**:

~~~typescript
import { FormControl } from '@angular/forms';
import { signal } from '@angular/core';

const control = new FormControl('', { nonNullable: true });
const text = signal('');

// PHẢN VÍ DỤ về kiến trúc, không triển khai cả hai chiều:
// A) control.valueChanges -> text.set(value)
// B) effect đọc text() -> control.setValue(value)
// Cả hai phía đều có thể kích hoạt phía còn lại.
~~~

`FormControl.setValue` mặc định phát `valueChanges`. Nếu effect ghi vào control khi text thay đổi, còn subscription từ `valueChanges` cập nhật text, ta có feedback path. Các phép chuẩn hóa như `trim`, format tiền, làm tròn số hoặc thay object tham chiếu có thể gây nhiều emission hoặc dao động.

### Chọn một owner: Reactive Forms là nguồn nhập

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  computed,
} from '@angular/core';
import {
  FormControl,
  ReactiveFormsModule,
} from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-safe-search-form',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <input [formControl]="searchControl" aria-label="Từ khóa" />
    <p>Từ khóa chuẩn hóa: {{ normalized() }}</p>
  `,
})
export class SafeSearchFormComponent {
  readonly searchControl = new FormControl('', {
    nonNullable: true,
  });

  readonly text = toSignal(this.searchControl.valueChanges, {
    initialValue: this.searchControl.value,
  });

  readonly normalized = computed(() =>
    this.text().trim().toLowerCase()
  );
}
~~~

`searchControl` là nguồn writable. `text` tạo bởi `toSignal` chỉ được đọc dưới góc nhìn component; `normalized` là giá trị dẫn xuất. Không cần effect gọi ngược `searchControl.setValue(...)`.

**Cảnh báo về `emitEvent: false`:** nếu một hàm gọi `searchControl.setValue(next, {emitEvent:false})`, `valueChanges` không phát và `text` sẽ không tự nhận thay đổi đó. Thay vì xây một vòng hai chiều khác để “bù” emission, hãy thống nhất hợp đồng phát sự kiện của form.

### Khi Signal là owner

Với ô nhập đơn giản, có thể dùng `signal('')` làm nguồn và handler `(input)` để cập nhật nó. Với validation, nhóm trường, trạng thái touched/dirty hay form phức tạp, Reactive Forms có thể phù hợp hơn. Vấn đề không phải là công cụ nào “tốt hơn”, mà là **có một chủ thể duy nhất được quyền ghi cho cùng một giá trị**.

## 10. untracked: loại dependency phụ, không xóa chu trình nghiệp vụ

`untracked` của Angular cho phép đọc Signal **mà không thêm nó vào dependency của reactive context đang chạy**. Nó hữu ích khi effect cần một state chính để quyết định lúc chạy, nhưng cũng muốn **đọc thông tin phụ** hoặc gọi một dịch vụ có thể đọc Signal nội bộ.

~~~typescript
import {
  Component,
  effect,
  signal,
  untracked,
} from '@angular/core';

@Component({
  selector: 'app-audit-filter',
  standalone: true,
  template: `
    <button type="button" (click)="changeFilter()">
      Thay bộ lọc
    </button>
    <p>{{ filter() }}</p>
  `,
})
export class AuditFilterComponent {
  readonly filter = signal('all');
  readonly displayName = signal('Khách');

  constructor() {
    effect(() => {
      // Dependency có chủ đích: filter.
      const currentFilter = this.filter();

      // displayName chỉ là thông tin phụ ở lần effect đang chạy;
      // thay tên không làm effect này chạy lại.
      const nameForLog = untracked(
        () => this.displayName()
      );

      console.log(nameForLog, currentFilter);
    });
  }

  changeFilter(): void {
    this.filter.set('available');
  }
}
~~~

| Cách đọc | Có tạo dependency cho effect? | Khi nên dùng |
|---|---|---|
| `this.filter()` trực tiếp trong callback | Có | Cần chạy lại khi filter đổi |
| `untracked(() => this.displayName())` | Không, với lần đọc này | Thông tin phụ không quyết định khi effect chạy |
| `untracked(() => analytics.log(...))` | Những Signal được đọc bên trong hàm ấy không bị thu thập làm dependency | Dịch vụ bên ngoài có thể đọc các Signal mà effect không muốn theo dõi |

**Không dùng `untracked` làm băng dính che một thiết kế vòng lặp.** Nếu effect A đọc X qua `untracked` rồi ghi Y, còn effect B đọc Y và ghi X, việc bỏ một dependency có thể khiến vòng dừng, nhưng cũng có thể làm dữ liệu Y **không còn cập nhật khi X đổi**. Trước khi dùng, hãy xác nhận rằng dependency bị loại thực sự **không cần kích hoạt lại** effect.

Ngoài ra, `untracked` không hoàn tác lệnh `set`, không hủy HTTP, không giới hạn số lần effect chạy và không ngăn một effect khác quan sát Signal đã bị ghi.

## 11. Tác động phụ hợp lệ: log, lưu cấu hình, tích hợp thư viện

Một effect có vai trò rõ ràng khi **phản ánh state sang một hệ thống bên ngoài**, thay vì sao chép state sang một writable Signal thứ hai. Ví dụ lưu lựa chọn bộ lọc vào browser storage:

~~~typescript
import { isPlatformBrowser } from '@angular/common';
import {
  Component,
  PLATFORM_ID,
  effect,
  inject,
  signal,
} from '@angular/core';

@Component({
  selector: 'app-filter-preferences',
  standalone: true,
  template: `
    <button type="button" (click)="setFilter('all')">
      Tất cả
    </button>
    <button type="button" (click)="setFilter('available')">
      Còn hàng
    </button>
    <p>Bộ lọc: {{ filter() }}</p>
  `,
})
export class FilterPreferencesComponent {
  readonly filter = signal<'all' | 'available'>('all');
  private readonly isBrowser = isPlatformBrowser(
    inject(PLATFORM_ID)
  );

  constructor() {
    effect(() => {
      const value = this.filter(); // Dependency có chủ đích.

      if (this.isBrowser) {
        try {
          localStorage.setItem('public-filter', value);
        } catch {
          // Storage có thể bị chặn hoặc hết quota.
          // Không biến lỗi lưu cấu hình thành vòng ghi Signal.
        }
      }
    });
  }

  setFilter(value: 'all' | 'available'): void {
    this.filter.set(value);
  }
}
~~~

Ở đây, effect đọc `filter` và viết ra **một hệ thống bên ngoài**. Không có mã đọc lại `localStorage` rồi tự động gọi `filter.set` trong cùng một đường phản ứng, nên không tạo vòng. Nếu cần khôi phục cấu hình đã lưu, thực hiện một lần có kiểm soát ở bước khởi tạo, với kiểm tra dữ liệu hợp lệ.

Trong ứng dụng có SSR, ví dụ kiểm tra `isPlatformBrowser` trước khi dùng API `localStorage`. Với dữ liệu cá nhân, không tự động lưu thông tin nhạy cảm ở localStorage; cần xem xét phạm vi phiên, quyền riêng tư và chính sách lưu trữ.

### Logging cũng có thể trở thành nguồn vòng phản hồi

Một thư viện analytics có thể đọc các Signal nội bộ hoặc dispatch action. Nếu một effect quan sát trạng thái A, gọi analytics, analytics lại ghi A, ta vẫn có chu trình. Khi đó phải xét lại kiến trúc: log trong event handler hoặc service chuyên trách, giới hạn dữ liệu/chu kỳ gửi và không để kết quả analytics đẩy ngược vào cùng nguồn nếu không có chủ đích.

`untracked(() => analytics.record(...))` chỉ tránh ghi nhận **những Signal đọc vô tình** thành dependency; nó **không ngăn** analytics hoặc callback của nó gọi `set` và làm những effect khác chạy lại.

## 12. Effect tạo công việc bất đồng bộ: cleanup để không nhân subscription

Một effect có thể đọc ID sản phẩm rồi subscribe HTTP. Nếu mỗi lần ID đổi effect lại tạo subscription mới mà không dọn cái cũ, **nhiều request/callback còn tồn tại**. Hiện tượng kết quả A trả sau kết quả B và ghi đè view có thể giống một vòng lặp, dù thực chất là **cạnh tranh bất đồng bộ và thiếu cleanup**.

### Phản ví dụ: subscribe lặp khi ID thay đổi

~~~typescript
import { effect, signal } from '@angular/core';

// Phản ví dụ đặt trong constructor/injection context.
// http là HttpClient đã được inject; profile là writable Signal.
const selectedId = signal('A');

effect(() => {
  const id = selectedId();

  // Mỗi lần effect chạy có thể tạo subscription mới.
  // Không có cleanup cho request của id trước.
  http.get('/api/products/' + encodeURIComponent(id))
    .subscribe((result) => {
      profile.set(result);
    });
});
~~~

Đoạn này không nhất thiết tạo **vòng Signals**, vì effect không đọc `profile()`. Tuy nhiên, nếu một callback khác nhìn `profile()` rồi cập nhật `selectedId`, chu trình phản hồi cũng có thể hình thành:

~~~text
selectedId -> effect HTTP -> profile.set
    ^                           |
    |                           |
    +--- effect/handler đọc profile
         rồi chọn lại selectedId
~~~

Dù không có chu trình, response đến muộn vẫn là lỗi về tính nhất quán.

### Dọn inner subscription trong mỗi lượt effect

~~~typescript
import {
  Component,
  effect,
  inject,
  signal,
} from '@angular/core';
import { HttpClient } from '@angular/common/http';

interface Product {
  id: string;
  name: string;
}

type ProductState =
  | { kind: 'loading' }
  | { kind: 'ready'; product: Product }
  | { kind: 'error' };

@Component({
  selector: 'app-product-detail-effect',
  standalone: true,
  template: `<p>Trạng thái: {{ state().kind }}</p>`,
})
export class ProductDetailEffectComponent {
  private readonly http = inject(HttpClient);

  readonly productId = signal('A');
  readonly state = signal<ProductState>({ kind: 'loading' });

  constructor() {
    effect((onCleanup) => {
      const id = this.productId(); // Dependency thực sự.

      // state chỉ được ghi, không được đọc trong effect.
      this.state.set({ kind: 'loading' });

      const subscription = this.http.get<Product>(
        '/api/products/' + encodeURIComponent(id)
      ).subscribe({
        next: (product) => this.state.set({
          kind: 'ready',
          product,
        }),
        error: () => this.state.set({ kind: 'error' }),
      });

      // Đóng request cũ trước lượt chạy kế tiếp và khi hủy effect.
      onCleanup(() => subscription.unsubscribe());
    });
  }
}
~~~

Cần cấu hình `provideHttpClient()` trong ứng dụng. `onCleanup` chạy trước lượt effect kế tiếp khi dependency đổi và khi effect bị hủy. Với một `HttpClient` Observable đang chờ, unsubscribe thường hủy request phía client; với request đã gửi, **không bảo đảm server ngừng mọi xử lý**.

Trong component trên, `state.set(...)` không tự là dependency vì effect **không đọc `state()`**. Nhưng nếu thêm một câu log `console.log(this.state())` ngay trong effect, vô tình làm `state` thành dependency; các lần `state.set` có thể khiến effect chạy lại và gọi HTTP tiếp. Đó là ví dụ điển hình của **thao tác debug tự tạo vòng**.

### Đối với HTTP, nhiều trường hợp nên dùng RxJS thay effect + subscribe

~~~typescript
import { Component, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  toObservable,
  toSignal,
} from '@angular/core/rxjs-interop';
import {
  catchError,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';

interface Product {
  id: string;
  name: string;
}

type ProductState =
  | { kind: 'loading' }
  | { kind: 'ready'; product: Product }
  | { kind: 'error' };

@Component({
  selector: 'app-product-detail-rx',
  standalone: true,
  template: `<p>{{ state().kind }}</p>`,
})
export class ProductDetailRxComponent {
  private readonly http = inject(HttpClient);
  readonly productId = signal('A');

  readonly state = toSignal(
    toObservable(this.productId).pipe(
      distinctUntilChanged(),
      switchMap((id) =>
        this.http.get<Product>(
          '/api/products/' + encodeURIComponent(id)
        ).pipe(
          map((product): ProductState => ({
            kind: 'ready',
            product,
          })),
          startWith<ProductState>({ kind: 'loading' }),
          catchError(() =>
            of<ProductState>({ kind: 'error' })
          )
        )
      )
    ),
    { initialValue: { kind: 'loading' } as ProductState }
  );
}
~~~

Ở đây, `switchMap` đảm nhiệm hủy subscription request cũ; `catchError` nằm trong mỗi request để một lỗi không kết thúc toàn bộ stream ID; `toSignal` giữ state hiện tại và quản lý teardown theo injection context. Thiết kế này giảm nguy cơ thêm nhiều effect nối nhau chỉ để đồng bộ state HTTP.

**Lưu ý:** `toObservable(signal)` phản ánh state đã ổn định theo cơ chế Angular; không cam kết phát mọi lần `signal.set` đồng bộ liên tiếp như một event log. Nếu yêu cầu gửi đủ mọi thao tác ghi, hãy dùng luồng command/action có chính sách `concatMap`/idempotency thích hợp.

## 13. Kết quả đến muộn, retry và vòng do lỗi API

Có ít nhất ba lỗi dễ bị nhầm:

| Hiện tượng | Bản chất | Giải pháp |
|---|---|---|
| Query đổi, response cũ cập nhật state mới | Request race/stale response | `switchMap` hoặc guard theo ID/epoch |
| HTTP lỗi làm effect chạy rồi gọi lại HTTP liên tục | Có đường feedback từ trạng thái lỗi về trigger request | Tách trigger khỏi result; retry có giới hạn/chính sách |
| Một click tạo nhiều request giống nhau | Nhiều subscription, effect bị retrigger, hoặc nhiều handler cùng phát | Vẽ dependency graph, đếm trigger và subscription |

Ví dụ sai về retry:

~~~typescript
// PHẢN VÍ DỤ bằng logic, không chạy nguyên mẫu:
//
// effect đọc requestState.status.
// Khi status === 'error', effect gọi load().
// load() lỗi lại set requestState = {status:'error', attempt: attempt+1}.
// Mỗi lần thay đổi attempt tạo state khác -> effect lại gọi load().
//
// Đây là vòng phản hồi theo trạng thái lỗi,
// không phải retry có thời hạn do nghiệp vụ chủ động yêu cầu.
~~~

Nếu cần retry, nên mô hình hóa số lần, điều kiện và chính sách dừng:

~~~typescript
import {
  catchError,
  of,
  retry,
  switchMap,
} from 'rxjs';

// Một request được khởi tạo bởi lệnh người dùng rõ ràng:
const result$ = refreshClicks$.pipe(
  switchMap(() =>
    api.load().pipe(
      retry({ count: 2, delay: 500 }),
      catchError(() =>
        of({ status: 'error' as const })
      )
    )
  )
);
~~~

Ví dụ trên giả định `refreshClicks$` và `api.load()` đã được định nghĩa. `retry({count:2})` giới hạn hai lần thử lại sau lần đầu lỗi. Nó không tạo một effect đọc `error` rồi tự gọi lại mãi. Với thao tác ghi, retry còn phải xét **idempotency** vì server có thể đã nhận yêu cầu trước khi client thấy lỗi mạng.

Khi cần xử lý Promise không thể hủy dễ dàng, lưu một định danh lượt chạy và **kiểm tra trước mọi lần ghi kết quả**. Đừng cho callback `finally` của request cũ gọi `loading.set(false)` khi request mới vẫn đang chạy. Với dữ liệu theo người dùng, guard phải xét đúng session/epoch và phạm vi quyền, không chỉ ID resource.

## 14. Vòng action trong NgRx Effects có cùng bản chất

Angular `effect()` theo dõi Signal; **NgRx Effects** là pipeline RxJS lắng nghe action. Hai API khác nhau, nhưng đều có thể tạo vòng nếu output lại trở thành input ban đầu mà không có điều kiện dừng.

~~~typescript
import { createAction, props } from '@ngrx/store';

// Ví dụ một action tìm kiếm.
export const searchRequested = createAction(
  '[Search] Requested',
  props<{ query: string }>()
);

// PHẢN VÍ DỤ (không triển khai):
// createEffect(() =>
//   actions$.pipe(
//     ofType(searchRequested),
//     map(({ query }) => searchRequested({ query }))
//   )
// );
//
// Effect nhận searchRequested rồi dispatch lại chính
// searchRequested => liên tục kích hoạt lại Effect.
~~~

Sửa bằng **quy trình action có hướng**: `Requested` → HTTP → `Succeeded` hoặc `Failed`. Action phản hồi không vô cớ phát lại `Requested`.

~~~typescript
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  createActionGroup,
  props,
} from '@ngrx/store';
import {
  Actions,
  createEffect,
  ofType,
} from '@ngrx/effects';
import {
  catchError,
  map,
  Observable,
  of,
  switchMap,
} from 'rxjs';

interface SearchItem {
  id: string;
  name: string;
}

@Injectable({ providedIn: 'root' })
export class CatalogSearchApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<SearchItem[]> {
    return this.http.get<SearchItem[]>('/api/products', {
      params: { q: query },
    });
  }
}

export const SearchActions = createActionGroup({
  source: 'Catalog Search',
  events: {
    'Requested': props<{ query: string }>(),
    'Succeeded': props<{ items: SearchItem[] }>(),
    'Failed': props<{ message: string }>(),
  },
});

@Injectable()
export class CatalogSearchEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(CatalogSearchApi);

  readonly search$ = createEffect(() =>
    this.actions$.pipe(
      ofType(SearchActions.requested),
      switchMap(({ query }) =>
        this.api.search(query).pipe(
          map((items: SearchItem[]) =>
            SearchActions.succeeded({ items })
          ),
          catchError(() =>
            of(SearchActions.failed({
              message: 'Không thể tìm kiếm.',
            }))
          )
        )
      )
    )
  );
}
~~~

`CatalogSearchApi` là service API tối giản cho ví dụ; ứng dụng cần cấu hình `provideHttpClient()`, đăng ký Store/Effects và dùng URL/hợp đồng dữ liệu backend thực tế. Đoạn code tập trung minh họa đường action, không phải module ứng dụng hoàn chỉnh.

Một vòng gián tiếp cũng có thể đi qua Store và Signals:

~~~text
NgRx action Succeeded
    -> reducer cập nhật Store
    -> Store selector / selectSignal thay đổi
    -> Angular effect dispatch Requested
    -> API trả Succeeded lần nữa
    -> ...
~~~

**Nếu Angular effect đọc selector và dispatch action dựa trên selector, phải hỏi: action đó làm selector đổi trở lại không?** Nếu có, vẽ cạnh quay lại và xác định trigger nghiệp vụ. Thường nên dispatch `Requested` tại điểm người dùng muốn tải hoặc tại lifecycle có chính sách rõ ràng, thay vì cứ thấy dữ liệu thay đổi lại tải.

NgRx SignalStore, `rxMethod` hay selectors cũng cần giữ nguyên nguyên tắc: phân biệt **source state**, **derived state**, **command** và **response**; không tạo đường phản hồi mà hành động kết quả lại sinh ra cùng lệnh vô hạn.

## 15. Chẩn đoán vòng lặp theo từng bước

Khi thấy UI giật, console liên tục in log hoặc HTTP gọi dồn, hãy chẩn đoán bằng **cạnh đọc–ghi**, không thử thêm `debounceTime` vào mọi chỗ một cách ngẫu nhiên.

1. **Xác định biểu hiện thật:** số HTTP request, số lần effect chạy, số action dispatch hay số lần component được dựng lại? Một lượt render bổ sung không tự chứng minh vòng logic.
2. **Tìm điểm khởi phát:** click, thay form, điều hướng, response HTTP, login/logout, thay NgRx state?
3. **Liệt kê mọi Signal được đọc** trong callback effect và mọi hàm mà nó gọi đồng bộ. Lưu ý những lời gọi `console.log(otherSignal())` được thêm khi debug có thể trở thành dependency mới.
4. **Liệt kê mọi nơi ghi:** `set`, `update`, `patchState`, `FormControl.setValue`, `router.navigate`, Subject `next`, action dispatch.
5. **Vẽ đường phản hồi:** một ghi có dẫn đến lần chạy khác rồi quay lại nguồn cũ không? Có thể qua component, service root, RxJS và NgRx.
6. **Đặt điều kiện dừng:** so sánh giá trị cũ/mới, idempotency, giới hạn retry, identity của request; hoặc tốt nhất **loại bỏ cạnh dư** bằng `computed`/handler.
7. **Kiểm tra vòng đời:** effect, subscription, timer hoặc listener cũ còn tồn tại sau khi component bị hủy không?
8. **Dùng kiểm thử có kiểm soát:** một event đầu vào phải dẫn đến đúng trạng thái cuối và số tác động bên ngoài hữu hạn, phù hợp với hợp đồng.

### Instrumentation không tự thêm dependency

~~~typescript
import { effect, signal } from '@angular/core';

const filter = signal('all');
let runCount = 0;

// Đặt trong injection context hợp lệ.
effect(() => {
  const current = filter(); // Dependency cần theo dõi.

  runCount++;
  console.debug('[filter-effect]', {
    run: runCount,
    filter: current,
  });

  // Đừng đọc các writable Signal khác chỉ để in log,
  // nếu không muốn chúng vô tình thành dependency.
});
~~~

`runCount` là một biến JavaScript phục vụ chẩn đoán, không phải Signal được effect theo dõi. Trong môi trường có nhiều component/effect, dùng định danh owner, ID request và session để phân biệt các lần chạy. Không đưa token hoặc dữ liệu cá nhân vào console production.

### Dùng untracked đúng phạm vi nếu cần đọc snapshot phụ

~~~typescript
import { effect, signal, untracked } from '@angular/core';

const query = signal('');
const sessionLabel = signal('guest');

// Đặt trong injection context.
effect(() => {
  const q = query();
  const label = untracked(() => sessionLabel());

  console.debug('Quan sát query:', q, 'Phiên hiện tại:', label);
});
~~~

Khi `sessionLabel` đổi, effect không phải chạy lại nếu `query` giữ nguyên. Nhưng nếu việc đổi phiên **phải** hủy request hoặc đổi dữ liệu hiển thị, phiên cần là dependency thực sự, **không được dùng `untracked` để ẩn đi ranh giới bảo mật**.

### Dấu hiệu đặc trưng

| Dấu hiệu | Giả thuyết ưu tiên | Cách chứng minh |
|---|---|---|
| Mỗi lần render lại thêm một subscribe | Subscribe/toSignal tạo lại trong getter/template/hook không phù hợp | Đếm số lần tạo consumer |
| `set` một nguồn rồi thấy nhiều effect nối nhau chạy | Đường đọc–ghi có chu trình | Vẽ graph và tạm tách một cạnh bằng refactor |
| HTTP response khiến chính request được gọi lại | Effect đọc state kết quả và ghi trigger | Đếm requestId, xem dependency |
| Cứ một lần nhập là hai lượt `valueChanges` | Bridge hai chiều form/signal hoặc setValue tự phát | Theo dõi nơi gọi `setValue` và `emitEvent` |
| Chuyển route vài lần thì callback nhân lên | Subscription root hoặc listener thiếu teardown | Kiểm tra owner/DestroyRef |
| State lúc đúng lúc sai sau nhiều request | Stale response, không nhất thiết là loop | Kiểm tra request order, `switchMap` và epoch |
| Effect không chạy lại dù Signal đổi | Đọc Signal ngoài tracked context hoặc ở nhánh không được đọc | Xác nhận dependency đồng bộ và điều kiện |

## 16. Kiểm thử: không kích hoạt hiệu ứng thừa khi nguồn không đổi

Kiểm thử nên xác minh **một source event tạo một kết quả đúng**, không cần kiểm tra mọi chi tiết nội bộ của change detection. Ví dụ component sau giữ một source và một derived, effect chỉ ghi log ra mảng test, không ghi lại source.

~~~typescript
import {
  Component,
  computed,
  effect,
  signal,
} from '@angular/core';
import { TestBed } from '@angular/core/testing';

@Component({
  selector: 'app-safe-derivation-test',
  standalone: true,
  template: `<p>{{ total() }}</p>`,
})
class SafeDerivationTestComponent {
  readonly quantity = signal(1);
  readonly unitPrice = signal(100);

  readonly total = computed(() =>
    this.quantity() * this.unitPrice()
  );

  // Mảng plain JS cho test; không phải Signal được effect đọc.
  readonly observed: number[] = [];

  constructor() {
    effect(() => {
      this.observed.push(this.total());
    });
  }
}

describe('effect không đồng bộ ngược vào source', () => {
  it('tính tổng đúng và effect chỉ quan sát', () => {
    TestBed.configureTestingModule({
      imports: [SafeDerivationTestComponent],
    });

    const fixture = TestBed.createComponent(
      SafeDerivationTestComponent
    );

    fixture.detectChanges();

    const component = fixture.componentInstance;

    expect(component.total()).toBe(100);
    expect(component.observed).toContain(100);

    component.quantity.set(3);
    fixture.detectChanges();

    expect(component.total()).toBe(300);
    expect(component.observed[component.observed.length - 1])
      .toBe(300);

    // Effect không có cạnh ghi vào quantity.
    expect(component.quantity()).toBe(3);

    fixture.destroy();
  });
});
~~~

Cách viết này không giả định mọi `set` tương ứng đúng một lần effect, vì Angular có thể ổn định hóa nhiều lần ghi; nhưng nó xác nhận giá trị cuối chính xác và effect đã quan sát khi change detection được chạy.

### Kiểm tra dependency phụ không kích hoạt lại effect

~~~typescript
import {
  Component,
  effect,
  signal,
  untracked,
} from '@angular/core';
import { TestBed } from '@angular/core/testing';

@Component({
  selector: 'app-untracked-test',
  standalone: true,
  template: '',
})
class UntrackedTestComponent {
  readonly primary = signal('all');
  readonly auxiliary = signal('guest');

  readonly logs: string[] = [];

  constructor() {
    effect(() => {
      const a = this.primary();
      const b = untracked(() => this.auxiliary());
      this.logs.push(a + ':' + b);
    });
  }
}

describe('effect dependency', () => {
  it('không chạy lại chỉ vì auxiliary đổi', () => {
    TestBed.configureTestingModule({
      imports: [UntrackedTestComponent],
    });

    const fixture = TestBed.createComponent(
      UntrackedTestComponent
    );

    fixture.detectChanges();

    const instance = fixture.componentInstance;
    const initialCount = instance.logs.length;

    instance.auxiliary.set('member');
    fixture.detectChanges();

    expect(instance.logs.length).toBe(initialCount);

    instance.primary.set('available');
    fixture.detectChanges();

    expect(instance.logs[instance.logs.length - 1])
      .toBe('available:member');

    fixture.destroy();
  });
});
~~~

### Các kiểm thử hồi quy quan trọng khác

| Ca kiểm thử | Kết quả cần khẳng định |
|---|---|
| Người dùng đổi quantity, giá giảm và unitPrice | Tổng tiền đúng ngay khi đọc; không có writable total phụ |
| Effect log chỉ phụ thuộc filter | Đổi unrelated Signal không làm log chạy lại |
| Options thay đổi, selection cũ vẫn hợp lệ | `linkedSignal` giữ selection |
| Options mất ID đang chọn | `linkedSignal` fallback hoặc `null`, không phát vòng chọn lại |
| FormControl phát một thay đổi | Không có chuỗi `setValue` ngược lặp lại |
| Query A rồi B trước khi A trả | Request A không ghi đè B; teardown đúng |
| Component bị hủy khi HTTP còn pending | Không còn callback cập nhật view đã hủy |
| Một lần lỗi API | Không có retry vô hạn, trạng thái lỗi hữu hạn |
| NgRx Requested → Succeeded | Không tự dispatch Requested lần nữa |
| Logout/đổi user khi callback cũ chưa xong | Không ghi state phiên cũ vào phiên mới |

**Không viết một unit test bằng cách thực thi effect tự tăng vô hạn rồi chờ timeout.** Thay vào đó, kiểm tra code an toàn và hợp đồng đầu ra, hoặc mô phỏng đồ thị phản hồi bằng hàm thuần hữu hạn để xác nhận có/không có fixed point. Hệ thống test không nên bị treo chỉ để chứng minh một anti-pattern.

## 17. Bài thực hành: nhận diện và cắt ba vòng phản hồi

Một trang quản trị sản phẩm Angular có:

- `quantity = signal(1)` và `unitPrice = signal(100_000)`.
- `total = signal(100_000)` được dùng để hiển thị.
- `filterControl = new FormControl('all', {nonNullable:true})`.
- `filter = signal('all')`, cả hai cùng được cập nhật khi người dùng đổi bộ lọc.
- `productId = signal('A')`, mỗi khi đổi ID phải gọi `GET /api/products/:id`.
- `productState = signal(...)` chứa `loading/ready/error`.
- `NgRx Store` giữ danh sách sản phẩm đã tải.

Lập trình viên hiện viết:

~~~typescript
// ĐỀ BÀI – pseudo-code mô tả đường phụ thuộc,
// không phải component hoàn chỉnh.

effect(() => total.set(quantity() * unitPrice()));

effect(() => {
  if (total() > 200_000) {
    quantity.set(quantity() + 1);
  }
});

filterControl.valueChanges.subscribe((value) => filter.set(value));

effect(() => filterControl.setValue(filter()));

effect(() => {
  const id = productId();
  http.get('/api/products/' + id).subscribe((product) => {
    productState.set({ status: 'ready', product });
  });
});

// NgRx Effect lắng nghe LoadRequested rồi
// vô tình dispatch lại chính LoadRequested.
~~~

**Yêu cầu:**

1. Chỉ ra ít nhất **ba vòng hoặc nguy cơ phản hồi** trong đoạn code và vẽ chuỗi nhân quả của mỗi trường hợp.
2. Nếu total luôn bằng quantity × unitPrice, vì sao không nên giữ writable `total`? Thay thế bằng gì?
3. Nếu khi tổng tiền vượt 200.000 phải hiện cảnh báo nhưng **không tăng quantity**, nên biểu diễn dữ liệu cảnh báo thế nào?
4. Nếu nghiệp vụ thực sự có giới hạn quantity dựa trên ngân sách, nên validate ở đâu để tránh effect đọc total rồi tự thay quantity lặp?
5. Với `filterControl` và `filter`, chọn một owner; đưa ra thiết kế bridge đơn hướng.
6. Với HTTP, phải dọn subscription theo điều kiện nào? `switchMap` giải quyết vấn đề nào khác `takeUntilDestroyed`?
7. NgRx Effect trả về action gì sau API để không dispatch lại command ban đầu?
8. Viết hai unit test: một test cho derived total, một test khẳng định đổi một Signal phụ không khiến effect log ngoài ý muốn.
9. Nếu cần log analytics khi filter đổi, có nên lưu một `lastLoggedFilter` writable trong effect để tự ngăn lặp không? Phương án đơn giản hơn là gì?

### Gợi ý tự đối chiếu

1. **Chu trình 1:** quantity → effect tính total → total → effect kiểm tra ngưỡng → quantity. **Chu trình 2:** filterControl.valueChanges → filter.set → effect đọc filter → control.setValue → valueChanges. **Vòng action NgRx:** LoadRequested → Effect → LoadRequested. HTTP không tự có vòng trong snippet nếu effect chỉ đọc productId và ghi productState; nhưng thiếu cleanup gây request chồng/race, và có thể tạo vòng nếu một effect khác đọc productState rồi đổi productId.
2. Dùng `const total = computed(() => quantity() * unitPrice())`. Nó chỉ đọc; không còn cạnh ghi total rồi quay lại quantity.
3. Dùng `const isOverBudget = computed(() => total() > 200_000)`. Template hiển thị cảnh báo; không ghi quantity.
4. Đặt kiểm tra ở event handler/method cập nhật quantity, nơi nhận ý định người dùng; trả lỗi hoặc từ chối giá trị không hợp lệ. Nếu cần thay đổi source do một command server, xử lý ở một action rõ ràng, không phải hai effect đuổi nhau.
5. Để `filterControl` làm owner, dùng `toSignal(filterControl.valueChanges, {initialValue:filterControl.value})` và `computed` cho normalized filter. Không có effect gọi lại `filterControl.setValue`.
6. `switchMap` thay request cũ khi productId mới phát; `takeUntilDestroyed`/`AsyncPipe`/`toSignal` dọn consumer theo vòng đời component. `switchMap` không có nghĩa request client luôn bị hủy ngay thời điểm gọi `set` nếu dùng bridge có lập lịch.
7. NgRx Effect nên emit `LoadSucceeded` hoặc `LoadFailed`; reducer cập nhật state. Không phát lại `LoadRequested` từ một Effect đang lắng nghe chính action ấy nếu không có điều kiện dừng rõ ràng.
8. Test thay quantity và unitPrice phải đọc total đúng, không gọi `total.set`; test dependency phụ phải đổi auxiliary mà log count không tăng, sau đó đổi primary để xác nhận log cập nhật.
9. Không nhất thiết. Một effect log được trigger bằng filter có thể log trực tiếp mà không đọc/ghi một writable `lastLoggedFilter`. Nếu cần chống trùng về mặt nghiệp vụ, dùng tiêu chí idempotency, so sánh source và chính sách analytics cụ thể; không biến mỗi bộ đếm/log thành một Signal phản ứng mới.

## 18. Checklist tránh effect kích hoạt lẫn nhau

- [ ] Tôi đã xác định **source state**, **derived state**, **user intent** và **side effect** riêng chưa?
- [ ] Mỗi effect đã có danh sách rõ **Signal được đọc** và **state/action/tài nguyên được ghi** chưa?
- [ ] Có đường đi từ một effect đến Signal mà effect đó hoặc effect khác đọc, rồi quay lại nguồn không?
- [ ] Có đang dùng effect để copy dữ liệu từ Signal A sang writable B thay vì `computed` không?
- [ ] Một giá trị cần người dùng chỉnh nhưng phụ thuộc options có phù hợp `linkedSignal` hơn hai effect không?
- [ ] Logic chuẩn hóa/validation có thể chuyển về event handler hoặc method ghi source không?
- [ ] Có dựa vào giả định effect chạy đồng bộ hoặc mỗi `set` sinh đúng một lượt effect không?
- [ ] Khi đọc Signal phụ để log, có chủ đích theo dõi nó không? `untracked` có được dùng đúng nghĩa không?
- [ ] Effect tạo HTTP/subscription/timer/listener có `onCleanup` hoặc teardown tương đương không?
- [ ] HTTP query mới và component destroy có đường hủy rõ ràng không?
- [ ] Callback async đến muộn có thể ghi state hoặc phiên người dùng cũ không?
- [ ] Reactive Forms, Router, RxJS và NgRx có đường feedback ẩn không?
- [ ] Việc retry có giới hạn, trạng thái lỗi có thể dừng và request có idempotency phù hợp chưa?
- [ ] Đã kiểm thử không có extra update/action/request sau một intent và khi component bị hủy chưa?

**Nguyên tắc quan trọng:** một effect đọc Signal rồi gọi hàm có tác động phụ không tự là lỗi; **lỗi xuất hiện khi các tác động ấy quay lại thay đổi dependency và kích hoạt những lần chạy không có ranh giới rõ ràng**. Hãy cắt các cạnh đồng bộ trạng thái dư bằng `computed`, đưa thay đổi state vào lệnh/event handler có chủ đích, dùng `linkedSignal` cho lựa chọn writable phụ thuộc source, và quản lý I/O bằng RxJS/NgRx cùng cleanup. Giải quyết được **nguyên nhân phản hồi** sẽ bền vững hơn việc chỉ thêm delay hoặc guard để che triệu chứng.

### Tài liệu tham khảo

- [Angular — Signals và Effects](https://angular.dev/guide/signals)
- [Angular — effect API](https://angular.dev/api/core/effect)
- [Angular — untracked API](https://angular.dev/api/core/untracked)
- [Angular — linkedSignal](https://angular.dev/guide/signals/linked-signal)
- [Angular — DestroyRef](https://angular.dev/api/core/DestroyRef)
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — Reactive Forms](https://angular.dev/guide/forms/reactive-forms)
- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests)
- [Angular — Testing HTTP requests](https://angular.dev/guide/http/testing)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)
- [RxJS — distinctUntilChanged](https://rxjs.dev/api/operators/distinctUntilChanged)
- [NgRx — Effects](https://ngrx.io/guide/effects)
- [NgRx — Store selectors](https://ngrx.io/guide/store/selectors)



