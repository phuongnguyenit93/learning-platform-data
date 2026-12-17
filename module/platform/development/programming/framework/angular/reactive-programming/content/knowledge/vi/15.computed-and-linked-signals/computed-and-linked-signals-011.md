# Sử dụng `untracked` khi việc đọc không nên tạo phụ thuộc

> **Chương:** Giá trị dẫn xuất  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Trong Angular Signals, không phải mọi lần đọc một Signal đều có cùng ý nghĩa. Khi đọc `price()` trong `computed(() => price() * quantity())`, ta **muốn** giá hoặc số lượng thay đổi thì giá trị dẫn xuất phải được tính lại. Nhưng khi một `effect` đang theo dõi người dùng hiện hành và chỉ muốn ghi thêm cấu hình debug vào log, ta **không nhất thiết muốn** thay đổi debug khiến effect chạy lại.

Angular cung cấp hàm **`untracked`** để đọc giá trị Signal **mà không ghi nhận lần đọc đó làm dependency của reactive consumer hiện hành**. Đây là công cụ tinh chỉnh đồ thị phụ thuộc: dùng đúng làm logic chạy đúng lý do và giảm lần thực thi không cần thiết; dùng sai có thể khiến UI hiển thị **giá trị cũ** dù Signal đầu vào đã thay đổi.

Nguyên tắc xuyên suốt bài:

> **Mọi giá trị quyết định tính đúng đắn của một kết quả dẫn xuất phải được theo dõi. Chỉ dùng `untracked` khi thay đổi của Signal được đọc không nên là lý do kích hoạt phép tính hoặc effect đó.**

Sau bài học, người học có thể:

1. Giải thích Angular ghi nhận dependency lúc nào trong `computed`, `effect` và `linkedSignal`.
2. Phân biệt **đọc có theo dõi** và **đọc bằng `untracked`**, bao gồm trường hợp gọi trực tiếp Signal hoặc bọc một callback.
3. Chọn tình huống thực sự phù hợp: đọc metadata chẩn đoán, snapshot ngữ cảnh cho log, đọc giá trị chỉ cần lúc một nguồn chính đổi.
4. Nhận diện anti-pattern làm UI bị stale vì `untracked` che giấu dependency nghiệp vụ.
5. Phân biệt `untracked` với `computed` caching, `effect` scheduling, RxJS `take(1)`/`distinctUntilChanged` và unsubscribe.
6. Kiểm thử việc một consumer **có/không** bị invalidate khi từng Signal thay đổi.

## 1. Cơ chế nền: dependency được thu thập khi Signal bị đọc

Angular Signals là cơ chế phản ứng theo **các lần đọc giá trị**. Một Signal có thể là nguồn có thể ghi (`signal`), giá trị dẫn xuất chỉ đọc (`computed`), hoặc giá trị có liên hệ với một nguồn nhưng vẫn có thể thay đổi (`linkedSignal`).

~~~ts
import { computed, signal } from '@angular/core';

const unitPrice = signal(150_000);
const quantity = signal(2);

const subtotal = computed(() =>
  unitPrice() * quantity()
);

console.log(subtotal()); // 300000

quantity.set(3);
console.log(subtotal()); // 450000
~~~

Khi `subtotal()` được đọc để tính giá trị hiện hành, Angular thực thi callback của `computed` và theo dõi các Signal được đọc trong quá trình đó. Vì callback đọc `unitPrice()` và `quantity()`, hai Signal trở thành **dependencies của subtotal**. Khi một dependency đổi, giá trị dẫn xuất có thể bị đánh dấu là cần tính lại; một lần đọc tiếp theo nhận kết quả mới.

### 1.1. Một đồ thị phụ thuộc đơn giản

~~~mermaid
flowchart LR
    P["unitPrice: Signal"] --> C["subtotal: computed"]
    Q["quantity: Signal"] --> C
    C --> V["Template đọc subtotal()"]
~~~

Điều quan trọng là **đồ thị được xác định bằng lần đọc thật trong callback**, chứ không chỉ dựa vào tên biến xuất hiện trong file TypeScript. Hàm được gọi từ bên trong callback và tiếp tục đọc một Signal cũng có thể khiến Signal đó trở thành dependency.

~~~ts
const taxRate = signal(0.1);

function calculateTax(amount: number): number {
  // Hàm gián tiếp đọc Signal.
  return amount * taxRate();
}

const grandTotal = computed(() => {
  const base = subtotal();
  return base + calculateTax(base);
});

// grandTotal phụ thuộc subtotal VÀ taxRate.
~~~

Việc “đọc gián tiếp” này là lý do `untracked` hữu ích: có những hàm logging/telemetry vốn đọc Signal chỉ để bổ sung ngữ cảnh, nhưng ta **không muốn** chúng âm thầm mở rộng dependency của effect gọi chúng.

### 1.2. Đọc Signal ngoài reactive consumer không tạo dependency cần loại bỏ

~~~ts
const current = unitPrice();
console.log(current);
~~~

Nếu lệnh chạy trong một event handler hoặc đoạn mã thường, **không có computed/effect/linkedSignal computation đang thu thập dependency cho lần đọc này**, thì không có đồ thị phụ thuộc nào cần phải “ngăn”. Gọi `untracked(unitPrice)` ở mọi nơi chỉ vì đó là Signal thường không có lợi ích thiết kế.

### 1.3. Đồ thị dependency là động

~~~ts
const useDiscount = signal(false);
const discountRate = signal(0.2);

const payable = computed(() => {
  const amount = subtotal();

  if (!useDiscount()) {
    return amount;
  }

  return amount * (1 - discountRate());
});
~~~

Khi `useDiscount() === false`, nhánh đọc `discountRate()` không được chạy nên `payable` **không theo dõi discountRate trong lần tính đó**. Khi bật giảm giá, callback chạy lại, đọc discountRate và dependency được thêm vào. Nếu tắt giảm giá, lần tính tiếp theo bỏ dependency này.

Đó là dependency tracking **động theo nhánh thực thi**, không phải danh sách dependency tĩnh khai báo trước. Đôi khi chỉ cần cấu trúc `if` đúng nghiệp vụ đã đủ để tránh theo dõi Signal không liên quan; không cần dùng `untracked` để che một dependency thật.

## 2. `untracked` làm gì — và không làm gì?

Import API:

~~~ts
import { untracked } from '@angular/core';
~~~

Hai hình thức thường dùng:

~~~ts
const snapshot = untracked(otherSignal);

const result = untracked(() => {
  const a = otherSignal();
  const b = diagnosticSignal();
  return { a, b };
});
~~~

Trong callback của `untracked`, Angular không ghi nhận **các lần đọc Signal bên trong callback ấy** như dependencies của consumer đang hoạt động ở bên ngoài. Hàm trả về **giá trị thật tại thời điểm đọc**, không phải một giá trị giả hoặc bản sao bất biến.

### 2.1. So sánh bằng một ví dụ tối thiểu

~~~ts
import { computed, signal, untracked } from '@angular/core';

const productId = signal('P01');
const selectedTab = signal('overview');

const trackedLabel = computed(() =>
  productId() + ' / ' + selectedTab()
);

const snapshotLabel = computed(() =>
  productId() + ' / ' + untracked(selectedTab)
);
~~~

Ở `trackedLabel`, đổi `selectedTab` là một lý do để đánh dấu kết quả cần tính lại. Ở `snapshotLabel`, đổi `selectedTab` **không** tự invalidate `computed`; chỉ khi `productId` thay đổi và callback chạy lại, phép tính mới có cơ hội lấy tab hiện hành.

**Đây là minh họa cơ chế, không phải một khuyến nghị UI:** nếu nhãn cần cập nhật khi người dùng đổi tab, `snapshotLabel` là **thiết kế sai** vì giá trị trên màn hình có thể stale.

### 2.2. Một bảng quyết định rất quan trọng

| Tình huống | Có dùng `untracked` không? | Lý do |
| --- | --- | --- |
| Tính tổng từ giá và số lượng | **Không** | Mỗi đầu vào ảnh hưởng kết quả, phải là dependency |
| Tính nhãn từ locale hiện hành | **Không**, nếu đổi locale phải cập nhật nhãn | Locale quyết định kết quả hiển thị |
| Effect theo user ID, log thêm cờ debug hiện tại | **Có thể** | Đổi cờ debug không nhất thiết phải chạy lại effect |
| Lấy snapshot phụ khi danh sách nguồn chính refresh | **Có thể**, nếu chỉ muốn đọc lại khi danh sách thay đổi | Chính sách cập nhật dựa trên nguồn chính |
| Đọc Signal trong click handler | Thường **không cần** | Không có consumer thu thập dependency từ lần đọc thường |
| Muốn ngăn RxJS Observable tiếp tục phát | **Không** | `untracked` không unsubscribe/hủy Observable |
| Muốn ngăn HTTP tự gọi lại khi Signal thay đổi | Cần xem **ai** theo dõi Signal và phát lệnh | Có thể dùng `untracked` cho đọc phụ, nhưng phải tổ chức workflow đúng |

### 2.3. Không nhầm “không track” với “không thực thi”

~~~ts
const debugEnabled = signal(false);
const currentValue = untracked(debugEnabled);

console.log(currentValue); // false
~~~

`untracked` **vẫn gọi hàm** và trả về kết quả. Nếu callback có xử lý nặng hoặc side effect, công việc ấy **vẫn chạy**, chỉ không làm các Signal được đọc thành dependencies của consumer ngoài.

`untracked` cũng không tự **cache**, **memoize**, **debounce**, **throttle**, **lọc giá trị giống nhau**, **unsubscribe** hay **hủy HTTP**. Đó là những vấn đề khác phải giải quyết ở đúng tầng của chúng.

## 3. Dùng `untracked` trong `effect`: đọc ngữ cảnh mà không làm tăng số lần chạy

Một ứng dụng Angular có Signal người dùng đang đăng nhập và Signal cờ cấu hình hiển thị. Khi người dùng đổi, ứng dụng muốn ghi log ai vừa được chọn **kèm thông tin cờ cấu hình tại thời điểm đó**. Nhưng bật/tắt cờ cấu hình **không phải** một sự kiện “người dùng đổi”, và không nên gửi lại log này.

### 3.1. Anti-pattern: dependency ngẫu nhiên từ service logging

~~~ts
import { Component, effect, inject, signal } from '@angular/core';

@Component({
  selector: 'app-user-panel',
  standalone: true,
  template: `<p>Đang theo dõi người dùng.</p>`
})
export class UserPanelComponent {
  readonly userId = signal('U01');
  readonly debugMode = signal(false);

  constructor() {
    effect(() => {
      const id = this.userId();
      this.recordUserSelection(id);
    });
  }

  private recordUserSelection(id: string): void {
    // Signal bị đọc gián tiếp từ effect.
    console.log('User', id, 'debug=', this.debugMode());
  }
}
~~~

Khi effect chạy, nó đọc `userId()`. Sau đó gọi `recordUserSelection`, và hàm này đọc thêm `debugMode()`. Kết quả: **effect theo dõi cả userId và debugMode**. Chuyển debug từ false sang true có thể làm effect chạy lại và ghi một dòng “User U01” mới dù user vẫn là U01.

### 3.2. Giải pháp: untracked cho phần logging phụ

~~~ts
import { Component, effect, signal, untracked } from '@angular/core';

@Component({
  selector: 'app-user-panel',
  standalone: true,
  template: `
    <p>Người dùng hiện hành: {{ userId() }}</p>
  `
})
export class UserPanelComponent {
  readonly userId = signal('U01');
  readonly debugMode = signal(false);

  constructor() {
    effect(() => {
      // Dependency có chủ đích: userId.
      const id = this.userId();

      // Chỉ lấy snapshot debug tại lúc userId đổi.
      untracked(() => {
        this.recordUserSelection(id);
      });
    });
  }

  private recordUserSelection(id: string): void {
    console.log('User', id, 'debug=', this.debugMode());
  }
}
~~~

Tại sao bọc **toàn bộ hàm** logging? Ta không chỉ biết logging có thể đọc `debugMode()`, mà còn muốn các Signal nội bộ khác nó đọc thêm về sau **không tình cờ trở thành dependency mới** của effect. Đây là cách bảo vệ ranh giới khi gọi một service có thể thay đổi implementation.

Nếu logic logging thật sự phụ thuộc debug để quyết định **có ghi log hay không**, cần xem nghiệp vụ: có yêu cầu “bật debug phải ghi log ngay cho user hiện tại” không? Nếu **có**, debug là dependency cần track; `untracked` sẽ che mất hành vi mong muốn. Nếu **không**, đọc snapshot khi user thay đổi là hợp lý.

### 3.3. Phiên bản nhỏ: bỏ track chỉ một Signal

~~~ts
effect(() => {
  const id = userId();
  const debugAtThisMoment = untracked(debugMode);
  audit.log({ userId: id, debug: debugAtThisMoment });
});
~~~

Phiên bản trên đủ nếu rõ ràng **chỉ debugMode** là giá trị phụ. Nếu `audit.log` tự đọc thêm Signal nội bộ, các lần đọc đó vẫn có thể được track. Khi muốn coi toàn bộ tác vụ logging là “ngoài dependency”, bọc việc gọi `audit.log` bằng `untracked(() => audit.log(...))` theo ví dụ trước.

### 3.4. Cẩn thận với vòng đời và tần suất của effect

Effect trong Angular chạy theo cơ chế scheduling của Angular, không nên xem mỗi `set` là một lệnh gọi callback đồng bộ chắc chắn ngay lập tức. Nhiều thay đổi liên tiếp có thể được gom theo vòng chạy; vì vậy `effect` phù hợp để **đồng bộ/quan sát trạng thái**, không phải bộ đếm đáng tin cậy cho mọi sự kiện nghiệp vụ cần ghi nhận một lần.

Nếu cần lưu từng lần bấm “Đặt hàng” hoặc từng lần thanh toán, hãy mô hình hóa chúng thành **command/event** có ID và quy trình xử lý phù hợp, không dựa vào effect chạy lại theo state cuối. `untracked` chỉ điều khiển dependency, không bảo đảm exactly-once cho side effect.

## 4. Trong `computed`: ưu tiên tính đúng đắn hơn việc giảm dependency

`computed` dùng để tạo giá trị dẫn xuất từ Signal đầu vào, được Angular đánh giá lại theo dependency. Nếu một đầu vào quyết định kết quả, **đầu vào đó phải được theo dõi**.

### 4.1. Anti-pattern: biến cần để tính toán bị bỏ theo dõi

~~~ts
import { computed, signal, untracked } from '@angular/core';

const price = signal(100);
const quantity = signal(2);
const taxRate = signal(0.1);

const incorrectTotal = computed(() => {
  const base = price() * quantity();

  // SAI: thuế ảnh hưởng kết quả nhưng bị loại khỏi dependencies.
  return base * (1 + untracked(taxRate));
});

console.log(incorrectTotal()); // 220

taxRate.set(0.2);
console.log(incorrectTotal()); // Vẫn có thể là 220 (stale).

quantity.set(3);
console.log(incorrectTotal()); // 360, lúc này mới đọc taxRate mới.
~~~

Ở lần tính đầu, `incorrectTotal` theo dõi `price` và `quantity`. Khi `taxRate` tăng từ 10% lên 20%, Angular **không biết** phép tính phải chạy lại. Vì vậy giá trị được memoize có thể giữ 220. Khi quantity đổi, `computed` có một lý do hợp lệ để chạy lại và tình cờ lấy được taxRate mới.

Đây là loại lỗi đặc biệt khó phát hiện vì giao diện có thể “tự đúng lại” sau một thao tác không liên quan.

**Cách đúng:**

~~~ts
const correctTotal = computed(() => {
  const base = price() * quantity();
  return base * (1 + taxRate());
});
~~~

Nếu ứng dụng cần chính sách **khóa thuế tại thời điểm tạo đơn**, đừng tùy tiện dùng `untracked` để giả lập tính bất biến: hãy lưu snapshot thuế **như dữ liệu của đơn hàng** và mô hình hóa rõ thời điểm chốt, thay vì để computed tùy lúc đọc thuế mới.

### 4.2. Bẫy tương tự với locale, quyền và cờ tính năng

| Signal bị đọc untracked | Kết quả phụ thuộc vào nó | Hệ quả có thể xảy ra |
| --- | --- | --- |
| `locale` | Chuỗi định dạng tiền/ngày, nhãn dịch | Người dùng đổi ngôn ngữ nhưng nhãn không cập nhật |
| `permission` | `canEdit` hoặc `canSubmit` | Nút vẫn bật/tắt theo quyền cũ |
| `discountRate` | Thành tiền | Giá hiển thị sai cho tới khi dependency khác đổi |
| `selectedCategory` | Danh sách được lọc | Đổi category nhưng danh sách không thay đổi |
| `currentUserId` | Khóa cache dữ liệu riêng của người dùng | Có thể hiển thị dữ liệu thuộc ngữ cảnh cũ |
| `loading` | Trạng thái thông báo UI | Spinner hoặc trạng thái hoàn tất bị stale |

Vấn đề không phải cứ có `untracked` là sai. Sai ở chỗ **bỏ dependency mà nghiệp vụ yêu cầu theo dõi**. Nếu dữ liệu phải phản ứng ngay khi một Signal thay đổi, hãy đọc nó bình thường trong `computed` hoặc nhánh phản ứng liên quan.

### 4.3. Khi `untracked` trong computed có thể hợp lý

Tình huống hẹp: phép tính có một **nguồn kích hoạt chính**, và chủ đích nghiệp vụ là **chỉ đọc snapshot ngữ cảnh phụ vào lúc nguồn chính thay đổi**. Ví dụ mã hiển thị dùng *định dạng ưu tiên tại lúc xuất một bản xem trước*, nhưng không yêu cầu làm mới bản xem trước khi tùy chọn ưu tiên đổi sau đó.

~~~ts
const refreshToken = signal(0);
const preferredFormat = signal<'short' | 'long'>('short');

const previewSnapshot = computed(() => {
  // Chỉ refreshToken là lý do tính lại.
  const revision = refreshToken();

  // Chủ đích: chỉ lấy format vào đúng lúc refresh.
  const format = untracked(preferredFormat);

  return {
    revision,
    format
  };
});
~~~

Nếu người dùng thay `preferredFormat` nhưng không tăng `refreshToken`, preview **không đổi**. Đây là thiết kế đúng **chỉ khi yêu cầu thật sự là snapshot-on-refresh**. Nếu yêu cầu mới thành “đổi format phải cập nhật preview”, cần bỏ `untracked`.

**Một câu hỏi review hiệu quả:** “Nếu Signal phụ thay đổi **một mình nó**, người dùng có cần thấy kết quả mới không?” Nếu câu trả lời là **có**, đừng untrack nó.

### 4.4. `computed` không phải nơi làm side effect để “tận dụng untracked”

~~~ts
// Anti-pattern: tính derived state kiêm tác vụ ngoài.
const total = computed(() => {
  const sum = price() * quantity();
  untracked(() => analytics.send('total_calculated', sum));
  return sum;
});
~~~

`untracked` chỉ bỏ việc theo dõi các Signal mà analytics đọc; nó **không khiến việc gửi analytics trở thành side effect an toàn**. `computed` có cơ chế lazy evaluation/memoization; nếu không ai đọc nó, hàm có thể chưa chạy, và nếu dependency đổi trước lần đọc tiếp theo, không nên giả định log được gửi đúng một lần cho từng thay đổi.

Tốt hơn: giữ `computed` thuần, rồi quyết định nơi telemetry được ghi theo một sự kiện hoặc theo một effect có trách nhiệm rõ ràng.

## 5. `linkedSignal`: nguồn chính, giá trị có thể chỉnh và snapshot phụ

`linkedSignal` đặc biệt hữu ích khi giá trị được **khởi tạo hoặc hiệu chỉnh theo một nguồn**, nhưng người dùng vẫn được phép thay đổi nó. Ví dụ danh sách sản phẩm khả dụng thay đổi, selection phải giữ lựa chọn hiện tại nếu còn hợp lệ; nếu không còn hợp lệ, chọn giá trị mặc định.

### 5.1. Ví dụ linked selection không cần `untracked`

~~~ts
import { linkedSignal, signal } from '@angular/core';

interface Option {
  id: string;
  title: string;
}

const options = signal<Option[]>([
  { id: 'A', title: 'Gói A' },
  { id: 'B', title: 'Gói B' }
]);

const selectedId = linkedSignal({
  source: options,
  computation: (items, previous) => {
    const previousId = previous?.value;

    if (previousId && items.some(item => item.id === previousId)) {
      return previousId;
    }

    return items[0]?.id ?? null;
  }
});

console.log(selectedId()); // 'A'
selectedId.set('B');
console.log(selectedId()); // 'B'

options.set([{ id: 'C', title: 'Gói C' }]);
console.log(selectedId()); // 'C' — lựa chọn 'B' không còn hợp lệ.
~~~

Trong ví dụ, `options` là nguồn chính có chủ đích; `previous?.value` biểu diễn lựa chọn trước đó để giữ lại nếu còn hợp lệ. `linkedSignal` vừa có giá trị dẫn xuất theo nguồn vừa có phương thức `set/update` để người dùng ghi chọn lựa.

Không nhầm với `computed`: `computed` trả giá trị chỉ đọc, còn `linkedSignal` là một writable Signal được liên kết với nguồn. Cũng không cần `untracked` nếu chỉ đọc giá trị `source` qua đối số `items` như trên.

### 5.2. Dùng `untracked` để lấy “gợi ý” chỉ khi nguồn chính đổi

Yêu cầu nghiệp vụ mở rộng:

- Danh sách `options` là nguồn quyết định tập lựa chọn hợp lệ.
- Khi danh sách cập nhật và lựa chọn trước đó không còn hợp lệ, ứng dụng có thể thử dùng một `preferredId` lấy từ tùy chọn người dùng.
- **Đổi preferredId một mình không được tự đổi lựa chọn hiện tại.** Nó chỉ là một gợi ý được lấy ở lần tính lại do danh sách đổi.

~~~ts
import { linkedSignal, signal, untracked } from '@angular/core';

const options = signal<Option[]>([
  { id: 'A', title: 'Gói A' },
  { id: 'B', title: 'Gói B' }
]);

const preferredId = signal<string | null>('B');

const selectedId = linkedSignal<string[], string | null>({
  source: () => options().map(item => item.id),
  computation: (ids, previous) => {
    const previousId = previous?.value;

    // Giữ lựa chọn hiện tại nếu còn nằm trong danh sách.
    if (previousId !== null && previousId !== undefined &&
        ids.includes(previousId)) {
      return previousId;
    }

    // Chỉ đọc preferredId khi danh sách cần chọn fallback.
    const preferred = untracked(preferredId);
    if (preferred !== null && ids.includes(preferred)) {
      return preferred;
    }

    return ids[0] ?? null;
  }
});
~~~

Ở đây `linkedSignal` được khai báo với `source` là tập ID. Khi danh sách nguồn thay đổi, computation tính lại. `preferredId` được đọc bằng `untracked` để **không tự trở thành dependency bổ sung** của quá trình tính selection. Dữ liệu `preferredId` vẫn là giá trị thật tại lúc callback chạy.

**Đọc chính sách một cách chính xác:**

- Đổi `preferredId` từ B sang A **không tự thay selection**.
- Khi `options` thay đổi và current selection không còn hợp lệ, computation được chạy và có thể lấy **preferredId hiện hành** làm fallback.
- Khi người dùng chủ động gọi `selectedId.set('A')`, selection cập nhật mà không cần sửa `options`.
- Nếu business muốn thay đổi preferredId **ngay lập tức** làm selection thay đổi, **không** dùng cách untrack này; cần mô hình dependency khác.

**Lưu ý kiểu:** mẫu trên dùng `linkedSignal<string[], string | null>` để minh họa rõ kiểu của `source` và giá trị selected. Trong code thực, có thể dùng inference nếu TypeScript suy ra đầy đủ kiểu từ source/computation.

### 5.3. Đồ thị phụ thuộc mong muốn

~~~mermaid
flowchart LR
    O["options: nguồn chính"] --> L["linkedSignal selectedId"]
    P["preferredId: gợi ý snapshot"] -. "untracked: không tạo cạnh" .-> L
    U["Người dùng chọn"] -->|"set"| L
    L --> T["Template đọc selectedId()"]
~~~

Đường chấm chỉ biểu diễn **một lần đọc snapshot**, không biểu diễn dependency reactive. Khi options được thay, callback có thể đọc preferredId mới; nhưng preferredId tự đổi không làm tính lại linked selection.

### 5.4. Khi nào cần tránh untracked trong `linkedSignal`?

Giả sử chính sách là: “Người dùng đổi ngôn ngữ, danh sách lựa chọn đang hiển thị phải ngay lập tức đổi nhãn; danh sách có thể lọc theo locale.” Nếu computation cần locale để tạo danh sách đúng, `locale` là dependency thật. Untrack locale có thể khiến selection hoặc nhãn hiển thị lệch state.

Tương tự, nếu quyền truy cập thay đổi làm một option không còn hợp lệ **ngay lập tức**, Signal quyền phải nằm trong dependency của phần xác định option hợp lệ; không được untrack để giữ selection trái quyền cũ.

Hãy dùng `untracked` cho **gợi ý phụ có ngữ nghĩa snapshot**, không dùng để lách một yêu cầu cập nhật dữ liệu đang thay đổi.

### 5.5. `previous` và `untracked` giải quyết hai vấn đề khác nhau

- `previous?.value` giúp giữ **giá trị trước đó** trong quy tắc lựa chọn của `linkedSignal`.
- `untracked(preferredId)` quyết định **một lần đọc Signal phụ có trở thành dependency không**.

Chúng không thay thế nhau. Nếu chỉ cần giữ lựa chọn trước khi danh sách thay đổi, dùng `previous` là đủ; không thêm `untracked` cho “đủ bộ API”.

## 6. Lần đọc gián tiếp: service và utility có thể vô tình thêm dependency

Một trường hợp khó nhận ra khi codebase lớn là **hàm được gọi bên trong effect/computed** tự đọc Signal. Người viết effect chỉ thấy lời gọi service và không biết chính xác các dependency phụ bên trong.

### 6.1. Chuỗi gọi nhiều tầng

~~~ts
import { Injectable, signal } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class DiagnosticsService {
  readonly verbosity = signal<'normal' | 'verbose'>('normal');

  formatUserEvent(userId: string): string {
    const verbosity = this.verbosity();

    return verbosity === 'verbose'
      ? 'USER_CHANGED id=' + userId + ' verbose=true'
      : 'USER_CHANGED id=' + userId;
  }

  logUserChange(userId: string): void {
    console.log(this.formatUserEvent(userId));
  }
}
~~~

Nếu một effect gọi `diagnostics.logUserChange(id)` **bình thường**, Signal `verbosity` có thể trở thành dependency của effect do lần đọc xảy ra trong `formatUserEvent`. Thêm một Signal mới vào service sau này cũng có thể âm thầm thay đổi tần suất chạy của effect.

### 6.2. Đặt ranh giới tracking ở nơi gọi

~~~ts
import { Component, effect, inject, signal, untracked } from '@angular/core';

@Component({
  selector: 'app-account-status',
  standalone: true,
  template: `<p>Tài khoản: {{ accountId() }}</p>`
})
export class AccountStatusComponent {
  readonly accountId = signal('A001');
  private readonly diagnostics = inject(DiagnosticsService);

  constructor() {
    effect(() => {
      const account = this.accountId();

      // Thay đổi verbosity không có nghĩa account đã đổi.
      untracked(() => this.diagnostics.logUserChange(account));
    });
  }
}
~~~

Ranh giới này nói rõ: *“Effect này chạy vì account thay đổi; nội dung logging có thể đọc thêm mọi loại Signal để chụp snapshot nhưng không được bổ sung dependency điều khiển effect.”*

Không nhất thiết mọi logging đều cần `untracked`. Chỉ sử dụng khi service có khả năng đọc Signal trong **ngữ cảnh một reactive consumer đang track**, và việc đọc đó không phải dependency mong muốn.

### 6.3. Đừng che toàn bộ hiệu ứng một cách vô tội vạ

~~~ts
// Sai ý định nếu userId phải là dependency.
effect(() => {
  untracked(() => {
    console.log('User hiện hành:', userId());
  });
});
~~~

Nếu effect không đọc Signal nào khác ở bên ngoài `untracked`, nó có thể chỉ chạy ở lần đầu và **không được kích hoạt lại khi userId đổi**. Việc bọc toàn bộ callback chỉ để “tránh chạy nhiều lần” là nguyên nhân phổ biến khiến logic mất phản ứng.

Đúng hơn:

~~~ts
effect(() => {
  const id = userId(); // dependency cần theo dõi.

  untracked(() => {
    audit.log('User changed', {
      id,
      uiTheme: theme()
    });
  });
});
~~~

Ở ví dụ đúng, `userId` kích hoạt effect; `theme` chỉ cung cấp snapshot cho audit.

## 7. `untracked` không phải công cụ quản lý vòng đời hoặc bất đồng bộ

Trong module Angular Reactive Programming, ta thường kết hợp Signals với RxJS và HTTP. Cần phân biệt **dependency tracking đồng bộ của Signals** với **subscription/lifecycle của Observable**.

### 7.1. Không thay thế `takeUntilDestroyed`

~~~ts
// Anti-pattern: untracked không quản lý subscription.
effect(() => {
  const query = querySignal();

  untracked(() => {
    api.search(query).subscribe(result => {
      renderResults(result);
    });
  });
});
~~~

Nếu `querySignal` đổi ba lần, effect có thể tạo ba subscription HTTP độc lập. Bọc lời gọi bằng `untracked` **không** hủy request trước, không buộc request sau thắng request cũ, không xử lý lỗi và không quản lý việc component bị destroy.

Đúng hơn là tổ chức **một pipeline RxJS** có chính sách concurrency, rồi để `AsyncPipe`, `toSignal` hoặc một subscription được dọn đúng vòng đời sở hữu nó.

### 7.2. Ví dụ Angular: Signal là input; RxJS chịu trách nhiệm tìm kiếm

~~~ts
import {
  ChangeDetectionStrategy,
  Component,
  Injectable,
  effect,
  inject,
  signal,
  untracked
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  toObservable,
  toSignal
} from '@angular/core/rxjs-interop';
import {
  catchError,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';

interface SearchItem {
  id: string;
  title: string;
}

type SearchState =
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; items: SearchItem[] }
  | { kind: 'error'; query: string; message: string };

@Injectable({ providedIn: 'root' })
export class SearchApi {
  private readonly http = inject(HttpClient);

  search(query: string) {
    return this.http.get<SearchItem[]>('/api/search', {
      params: { q: query }
    });
  }
}

@Injectable({ providedIn: 'root' })
export class SearchDiagnostics {
  readonly verbose = signal(false);

  recordQuery(query: string): void {
    console.log('Query', query, 'verbose=', this.verbose());
  }
}

@Component({
  selector: 'app-search-with-signals',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <input type="search"
           [value]="query()"
           (input)="setQuery($any($event.target).value)" />

    @let view = state();
    @switch (view.kind) {
      @case ('loading') {
        <p>Đang tìm: {{ view.query }}</p>
      }
      @case ('error') {
        <p role="alert">{{ view.message }}</p>
      }
      @case ('success') {
        <p>Có {{ view.items.length }} kết quả.</p>
        @for (item of view.items; track item.id) {
          <p>{{ item.title }}</p>
        } @empty {
          <p>Không tìm thấy kết quả.</p>
        }
      }
    }
  `
})
export class SearchWithSignalsComponent {
  private readonly api = inject(SearchApi);
  private readonly diagnostics = inject(SearchDiagnostics);

  readonly query = signal('');

  readonly state = toSignal(
    toObservable(this.query).pipe(
      distinctUntilChanged(),
      switchMap(query =>
        this.api.search(query).pipe(
          map((items): SearchState => ({
            kind: 'success',
            query,
            items
          })),
          startWith({ kind: 'loading', query } as SearchState),
          catchError(() => of<SearchState>({
            kind: 'error',
            query,
            message: 'Không thể tìm kiếm.'
          }))
        )
      )
    ),
    {
      initialValue: { kind: 'loading', query: '' } as SearchState
    }
  );

  constructor() {
    effect(() => {
      const query = this.query(); // dependency có chủ đích.

      // verbose chỉ là thông tin quan sát, không nên gây log query mới.
      untracked(() => this.diagnostics.recordQuery(query));
    });
  }

  setQuery(value: string): void {
    this.query.set(value);
  }
}
~~~

**Hai trách nhiệm được tách biệt:**

1. `toObservable(this.query) → switchMap(HTTP) → toSignal(state)` quản lý yêu cầu tìm kiếm. Query mới thay inner cũ; lỗi nằm trong inner nên nguồn query vẫn hoạt động. `toSignal` dọn subscription theo vòng đời component.
2. `effect` chỉ ghi log cho query hiện hành. Lệnh `untracked` bảo đảm thay đổi `SearchDiagnostics.verbose` **không tự tạo thêm log “Query changed”**.

Ví dụ này giả định ứng dụng đã cấu hình `provideHttpClient()` và endpoint mẫu. `toObservable` phát các giá trị theo lịch ổn định của hệ thống Signals/Angular; nhiều lần `set` đồng bộ liên tiếp có thể được hợp nhất về trạng thái cuối thay vì bảo đảm phát một sự kiện cho mỗi lần gọi. Nếu yêu cầu là lưu **mọi** phím nhấn hay thao tác nghiệp vụ, cần dòng event tương ứng, không dùng Signal-to-Observable như bộ đếm không mất sự kiện.

**Không nhầm:** `untracked` ở effect logging **không** thay đổi behavior của pipeline HTTP. Muốn debounce tìm kiếm, thêm `debounceTime` tại nguồn RxJS phù hợp; muốn hủy theo chính sách khác, thay `switchMap` bằng operator đúng nghiệp vụ.

### 7.3. Đọc Signal trong Observable callback không tự tạo dependency cho một computed bên ngoài

~~~ts
const snapshot$ = someObservable$.pipe(
  map(event => ({
    event,
    debug: debugSignal()
  }))
);
~~~

Phần lớn callback `map` trong RxJS chạy theo notification của Observable, **không tự nằm trong một Signal consumer đang theo dõi dependency**. Vì vậy việc đọc `debugSignal()` ở đây thường chỉ là đọc giá trị tại lúc notification đến, không làm RxJS `map` tự subscribe vào thay đổi của debugSignal.

Nếu cần mỗi lần debugSignal thay đổi **đều phát ViewModel mới**, phải đưa nó thành một nguồn reactive có thật (ví dụ `toObservable(debugSignal)` rồi kết hợp bằng RxJS, hoặc đưa kết quả sang `computed`). Chỉ bỏ/không bỏ `untracked` **không biến việc đọc trong RxJS thành một subscription tự động**.

Một trường hợp khác: nếu callback RxJS bị gọi đồng bộ **trong** lần đánh giá computed/effect đang tracking, lần đọc Signal có thể bị thu thập bởi reactive consumer ngoài. Vì vậy khi viết một utility có khả năng được gọi từ nhiều ngữ cảnh, ranh giới `untracked` vẫn có ích để nói rõ ý định không theo dõi.

### 7.4. Phân biệt các công cụ

| Công cụ | Điều nó quản lý | Không thay thế cho |
| --- | --- | --- |
| `untracked` | Dependency của lần đọc Signal trong consumer hiện hành | Unsubscribe, HTTP cancel, caching |
| `computed` | Giá trị dẫn xuất thuần và invalidation/memoization | Side effect nghiệp vụ, subscription HTTP |
| `linkedSignal` | Writable state phụ thuộc nguồn và quy tắc cập nhật | State server, transaction |
| `effect` | Tác vụ quan sát/đồng bộ state theo dependency | Bộ bảo đảm từng event exactly-once |
| `toObservable` | Chuyển thay đổi Signal thành Observable | Phát một lần cho mọi lần set đồng bộ |
| `toSignal` | Chuyển Observable thành Signal và sở hữu subscription theo context | Tự thiết kế retry/cache/độ mới |
| `switchMap` | Chuyển sang inner mới nhất, unsubscribe inner cũ | Hoàn tác side effect server đã commit |
| `takeUntilDestroyed` | Dừng Observable pipeline theo DestroyRef | Bỏ dependency tracking |
| `distinctUntilChanged` | Chặn giá trị Observable liên tiếp trùng theo tiêu chí | Chọn dependencies trong computed/effect |
| `shareReplay` | Chia sẻ/replay thông báo Observable | Đồng bộ state domain và idempotency |

## 8. Vì sao `untracked` khác `peek`, snapshot và suppress event?

Trong các thư viện reactive khác, có thể gặp thuật ngữ *peek* hoặc *sample*: đọc giá trị hiện tại mà không trở thành dependency. `untracked(signal)` của Angular tương tự về mục tiêu **đọc snapshot không theo dõi** trong một consumer đang tracking, nhưng phạm vi cụ thể cần hiểu đúng:

- **Không có đăng ký lâu dài:** lời gọi trả về giá trị hiện hành đồng bộ.
- **Không ngăn source thay đổi:** Signal vẫn có thể bị `set/update` ở nơi khác.
- **Không chặn event:** nếu code khác theo dõi Signal đó, các consumer ấy vẫn được cập nhật.
- **Không freeze dữ liệu:** nếu giá trị là object, `untracked` không tự clone hay bất biến hóa object.
- **Không chặn tính toán trong callback:** nếu callback gọi hàm nặng hoặc ghi log, hàm vẫn chạy.

### 8.1. Không tương đương với `distinctUntilChanged`

~~~ts
const count = signal(1);
const other = signal(10);

const vm = computed(() =>
  count() + untracked(other)
);
~~~

Khi other đổi, `vm` không bị invalidate bởi other. Đây là **bỏ dependency**.

Trái lại:

~~~ts
const vm$ = someObservable$.pipe(
  distinctUntilChanged()
);
~~~

`distinctUntilChanged` vẫn **quan sát mọi emission** từ nguồn nhưng bỏ qua giá trị liên tiếp được coi là bằng nhau. Hai kỹ thuật khác nhau: một bên chọn **nguyên nhân phải tính lại**, bên kia lọc **thông báo đã được phát**.

### 8.2. Không tương đương với `take(1)`

~~~ts
const firstValue$ = source$.pipe(take(1));
~~~

`take(1)` subscribe Observable, nhận một giá trị rồi hoàn tất/unsubscribe. `untracked(signal)` chỉ đọc Signal đồng bộ, không tạo và không đóng subscription. Nếu cần một giá trị bất đồng bộ từ HTTP rồi dừng, `take(1)` hoặc API xử lý Observable thích hợp mới là công cụ liên quan.

### 8.3. Không phải cơ chế bảo vệ khỏi thay đổi vòng lặp

~~~ts
effect(() => {
  const a = source();
  untracked(() => target.set(a));
});
~~~

Đoạn trên **vẫn ghi `target`** mỗi khi effect chạy theo source. Nếu việc ghi target tạo một chuỗi cập nhật vòng qua những Signal/effect khác, `untracked` không tự phá vòng. Nó chỉ loại các **lần đọc Signal** trong callback khỏi dependency của consumer bên ngoài.

Khi cần chuyển state A thành B thuần, ưu tiên `computed` hoặc `linkedSignal` thay vì tạo một effect chỉ để sao chép state. Chỉ dùng effect cho đồng bộ với hệ thống bên ngoài hoặc tác vụ có chủ sở hữu rõ, và kiểm tra cơ chế tránh vòng cập nhật theo thiết kế.

## 9. Kiểm thử `untracked`: chứng minh một Signal có hoặc không có dependency

Khó nhất khi review `untracked` là code vẫn biên dịch và kết quả **ban đầu vẫn đúng**. Lỗi chỉ xuất hiện khi từng Signal thay đổi vào những thời điểm cụ thể. Vì vậy test cần chủ động thay đổi **từng nguồn riêng biệt**, đọc kết quả sau mỗi bước và kiểm tra số lần tính lại.

### 9.1. Unit test: thay đổi Signal untracked không invalidate computed

~~~ts
import { computed, signal, untracked } from '@angular/core';

describe('untracked trong computed', () => {
  it('chỉ tính lại khi dependency có theo dõi thay đổi', () => {
    const count = signal(2);
    const bonus = signal(10);
    let executions = 0;

    const result = computed(() => {
      executions++;
      return count() * 2 + untracked(bonus);
    });

    expect(result()).toBe(14);
    expect(executions).toBe(1);

    bonus.set(20);

    // bonus bị untrack: kết quả memoized vẫn là 14.
    expect(result()).toBe(14);
    expect(executions).toBe(1);

    count.set(3);

    // count được track: recompute sẽ đọc bonus hiện hành.
    expect(result()).toBe(26);
    expect(executions).toBe(2);
  });
});
~~~

Đây là test **cơ chế**, không phải lời khuyên cộng bonus bằng `untracked`. Nếu bonus thực sự ảnh hưởng tiền phải trả, việc không cập nhật từ 14 sang 24 khi bonus đổi là **bug**. Test càng rõ chứng minh rằng `untracked` hoạt động đúng kỹ thuật nhưng có thể **sai nghiệp vụ**.

### 9.2. Test đối chứng: đọc Signal bình thường

~~~ts
it('thay đổi đầu vào nghiệp vụ phải invalidate computed', () => {
  const count = signal(2);
  const bonus = signal(10);
  let executions = 0;

  const result = computed(() => {
    executions++;
    return count() * 2 + bonus();
  });

  expect(result()).toBe(14);
  expect(executions).toBe(1);

  bonus.set(20);
  expect(result()).toBe(24);
  expect(executions).toBe(2);
});
~~~

So sánh test 9.1 và 9.2 tạo một kết luận có thể kiểm chứng: **tracking quyết định có đánh dấu phép dẫn xuất cần tính lại không**, chứ không chỉ thay đổi cú pháp gọi Signal.

### 9.3. Test dependency động theo nhánh

~~~ts
it('không track dependency trong nhánh không được thực thi', () => {
  const useDiscount = signal(false);
  const rate = signal(0.1);
  const amount = signal(100);
  let executions = 0;

  const total = computed(() => {
    executions++;
    const base = amount();

    return useDiscount()
      ? base * (1 - rate())
      : base;
  });

  expect(total()).toBe(100);
  expect(executions).toBe(1);

  rate.set(0.2);
  expect(total()).toBe(100);
  expect(executions).toBe(1); // Chưa theo dõi rate.

  useDiscount.set(true);
  expect(total()).toBe(80);
  expect(executions).toBe(2); // Bây giờ có đọc rate.

  rate.set(0.3);
  expect(total()).toBe(70);
  expect(executions).toBe(3); // Rate đã trở thành dependency.

  useDiscount.set(false);
  expect(total()).toBe(100);
  expect(executions).toBe(4);

  rate.set(0.4);
  expect(total()).toBe(100);
  expect(executions).toBe(4); // Rate lại không còn dependency.
});
~~~

Test này chứng minh **dependency tracking động** có thể giải quyết vấn đề theo dõi đúng nhánh mà không cần `untracked`. Đừng chủ động untrack mọi Signal “đôi khi không dùng” nếu một nhánh khác thực sự cần nó.

### 9.4. Test `linkedSignal`: ưu tiên đổi một mình không thay selection

~~~ts
import { linkedSignal, signal, untracked } from '@angular/core';

it('chỉ dùng preferredId làm fallback khi options thay đổi', () => {
  const options = signal(['A', 'B']);
  const preferredId = signal<string | null>('B');

  const selectedId = linkedSignal({
    source: options,
    computation: (ids, previous): string | null => {
      const oldValue = previous?.value;

      if (oldValue && ids.includes(oldValue)) {
        return oldValue;
      }

      const preferred = untracked(preferredId);
      return preferred && ids.includes(preferred)
        ? preferred
        : ids[0] ?? null;
    }
  });

  expect(selectedId()).toBe('B');

  preferredId.set('A');
  expect(selectedId()).toBe('B'); // Preferred không phải trigger.

  options.set(['A', 'C']); // B bị loại.
  expect(selectedId()).toBe('A'); // Lấy preferred mới khi cần fallback.

  selectedId.set('C'); // Người dùng chủ động đổi lựa chọn.
  preferredId.set('B');
  expect(selectedId()).toBe('C');

  options.set(['A', 'C']);
  expect(selectedId()).toBe('C'); // Giữ lựa chọn vẫn hợp lệ.
});
~~~

Ở đây từng assertion gắn với một quy tắc nghiệp vụ: preference chỉ là gợi ý khi **options đổi**, selection thủ công được giữ nếu còn hợp lệ. Nếu yêu cầu sản phẩm đổi thành “preference thay đổi phải tự chọn lại”, hãy **sửa thiết kế dependency và test**, không chỉ sửa kết quả mong đợi.

### 9.5. Test effect: chỉ user ID mới khiến log được thực thi lại

Effect thường được tạo trong injection context Angular và được lên lịch bởi Angular. Có thể dùng component thử nghiệm để kiểm tra sau từng vòng xử lý thay đổi:

~~~ts
import {
  Component, effect, signal, untracked
} from '@angular/core';
import { TestBed } from '@angular/core/testing';

@Component({
  standalone: true,
  template: ''
})
class ProbeComponent {
  readonly userId = signal('U01');
  readonly debug = signal(false);
  readonly logs: string[] = [];

  constructor() {
    effect(() => {
      const id = this.userId();

      untracked(() => {
        this.logs.push(id + ':' + this.debug());
      });
    });
  }
}

it('debug đổi không tạo thêm log user changed', () => {
  TestBed.configureTestingModule({
    imports: [ProbeComponent]
  });

  const fixture = TestBed.createComponent(ProbeComponent);
  const component = fixture.componentInstance;

  fixture.detectChanges();
  expect(component.logs).toEqual(['U01:false']);

  component.debug.set(true);
  fixture.detectChanges();
  expect(component.logs).toEqual(['U01:false']);

  component.userId.set('U02');
  fixture.detectChanges();
  expect(component.logs).toEqual(['U01:false', 'U02:true']);

  fixture.destroy();
});
~~~

Test chủ động chạy một vòng change detection sau mỗi thay đổi, thay vì giả định effect gọi callback đồng bộ ngay khi `set()`. Trong phiên bản Angular và test harness cụ thể, có thể cần phương thức đồng bộ hóa scheduler/test phù hợp; quan trọng là **không gộp mọi `set()` liên tiếp rồi đòi effect ghi một log cho từng set**, vì đó không phải hợp đồng của effect.

### 9.6. Test ranh giới utility: đọc Signal gián tiếp

~~~ts
it('đọc Signal sâu trong callback untracked không thêm dependency', () => {
  const key = signal('A');
  const debug = signal(1);
  let calculations = 0;

  function getDebugDescription() {
    return 'debug=' + debug();
  }

  const data = computed(() => {
    calculations++;
    const currentKey = key();
    const description = untracked(getDebugDescription);
    return currentKey + ' / ' + description;
  });

  expect(data()).toBe('A / debug=1');
  expect(calculations).toBe(1);

  debug.set(2);
  expect(data()).toBe('A / debug=1');
  expect(calculations).toBe(1);

  key.set('B');
  expect(data()).toBe('B / debug=2');
  expect(calculations).toBe(2);
});
~~~

Test này mô tả **snapshot**. Nếu chuỗi description là thông tin UI phải luôn đúng sau khi debug thay đổi, thì đây là một thiết kế sai; chính test cho thấy lý do vì sao phải quyết định nghiệp vụ trước khi untrack.

## 10. Phương pháp kiểm tra dependency trong code thật

Không nên nhìn một `effect/computed/linkedSignal` rồi kết luận dependencies chỉ dựa trên những Signal được gọi trực tiếp ở phần code nhìn thấy. Hãy lần theo **đường gọi đồng bộ**:

1. Callback của consumer đọc Signal nào trực tiếp?
2. Có nhánh `if/ternary/switch` nào chỉ đọc thêm Signal trong một số trường hợp?
3. Callback gọi utility/service nào mà bên trong có thể đọc Signal?
4. Có đoạn `untracked(() => ...)` nào đang chủ động ngắt việc thu thập dependency không?
5. Giá trị untracked có được dùng để quyết định **kết quả người dùng nhìn thấy** không?
6. Nếu Signal phụ đổi một mình, expected output cần thay đổi hay không?
7. Khi source chính đổi, liệu việc đọc snapshot phụ mới nhất có cho kết quả mong muốn không?

### 10.1. Đọc đồ thị phụ thuộc với một bảng hành vi

| Consumer | Đọc có theo dõi | Đọc untracked | Khi chỉ Signal untracked đổi |
| --- | --- | --- | --- |
| Effect ghi log đổi tài khoản | `accountId` | `diagnostics.verbosity` | Không tự chạy lại log |
| Preview snapshot-on-refresh | `refreshToken` | `preferredFormat` | Không tự tính lại preview |
| Linked selection theo danh sách | `options` | `preferredId` | Không tự đổi selection |
| Tổng tiền **sai ví dụ** | `price`, `quantity` | `taxRate` | Kết quả có thể stale — cần sửa |
| Giá trị label **sai ví dụ** | `itemId` | `locale` | Nhãn có thể stale — cần sửa |

Đừng xem việc “không chạy lại” như thành công tuyệt đối. Với log bổ trợ, nó có thể là tối ưu đúng; với tính tiền và quyền, đó là lỗi tính đúng đắn.

### 10.2. Dùng counter để phát hiện invalidation ngoài dự tính

Trong test, có thể đặt một biến `computations` tăng mỗi lần computed thực sự thực thi. Sau đó thay đổi lần lượt từng Signal và đọc computed để kiểm tra. Với effect, dùng spy/logger và đồng bộ scheduler trước khi kiểm tra số lần gọi.

Tránh dùng `console.log` trực tiếp trong computed chỉ để kiểm tra logic ở production: logging là side effect, có thể làm bẩn đường dependency nếu service log đọc thêm Signal. Trong test, counter cục bộ có thể chấp nhận như công cụ quan sát.

### 10.3. Không kết luận “không dependency” chỉ vì UI chưa cập nhật

Computed là cơ chế lazy/memoized; khi dependency đổi, **không nhất thiết callback chạy ngay lập tức** cho tới khi có người đọc giá trị. Nếu muốn test invalidation, hãy **đọc computed sau khi thay đổi từng Signal**. Với effect, chờ/flush vòng scheduling theo công cụ test của Angular.

Tách rõ hai câu:

- “Dependency này có đánh dấu consumer cần cập nhật không?”
- “Consumer đã thực thi callback lại trong thời điểm test quan sát chưa?”

Nhầm hai câu trên dễ dẫn tới test xanh giả hoặc cho rằng `untracked` đã hoạt động trong khi thực chất callback chưa được đánh giá lại.

## 11. Anti-pattern thường gặp khi đọc và ghi Signals

### 11.1. Dùng `untracked` để “tối ưu” mà chưa xác định yêu cầu

~~~ts
const visibleProducts = computed(() => {
  const products = allProducts();
  const category = untracked(selectedCategory);

  return products.filter(product =>
    category === 'all' || product.category === category
  );
});
~~~

Nếu người dùng đổi category nhưng danh sách sản phẩm không đổi, danh sách hiển thị vẫn có thể là kết quả theo category cũ. Đây là lỗi từ việc **loại dependency cần thiết**. Cách đúng:

~~~ts
const visibleProducts = computed(() => {
  const products = allProducts();
  const category = selectedCategory();

  return products.filter(product =>
    category === 'all' || product.category === category
  );
});
~~~

Đầu tiên hãy làm đúng nghiệp vụ và test. Chỉ sau đó mới xem có dependency **thực sự không liên quan** cần loại bỏ để tránh tính lại dư thừa.

### 11.2. Bọc nguyên callback của effect

~~~ts
// Sai: không còn dependency được track như mong muốn.
effect(() => untracked(() => {
  updateView(userId());
}));
~~~

Thay vì untrack toàn bộ, chỉ đọc userId có theo dõi, rồi bọc các helper không nên thêm dependencies:

~~~ts
effect(() => {
  const id = userId();
  untracked(() => diagnostics.logId(id));
});
~~~

Nếu `updateView` thực chất là việc biến đổi state UI thuần, đừng dùng effect chỉ để copy state; `computed` hoặc template đọc trực tiếp Signal có thể phù hợp hơn.

### 11.3. Tin rằng `untracked` làm hàm không chạy

~~~ts
effect(() => {
  const id = userId();

  untracked(() => {
    // Vẫn chạy mỗi khi effect được thực thi vì id đổi.
    expensiveOperation(id);
  });
});
~~~

`untracked` chỉ tránh **thu thập dependencies bên trong expensiveOperation**. Nó không memoize kết quả, không làm công việc chậm nhanh hơn và không trì hoãn việc thực thi. Nếu công việc cần debounce, cache hoặc chạy bất đồng bộ, hãy dùng công cụ thích hợp.

### 11.4. Dùng `untracked` để che vòng cập nhật

~~~ts
effect(() => {
  const a = stateA();

  untracked(() => {
    stateB.set(transform(a));
  });
});
~~~

Lệnh `stateB.set(...)` vẫn thực hiện. Nếu effect khác theo dõi stateB rồi viết lại stateA, một chuỗi thay đổi vòng vẫn có thể xảy ra. `untracked` không tự phát hiện hoặc phá chu kỳ nghiệp vụ. Hãy đặt một chủ sở hữu state, dùng dẫn xuất thuần khi có thể và tách command khỏi thông báo trạng thái.

### 11.5. Gọi `untracked` ngoài context mà nghĩ đã “khóa” state

~~~ts
function onButtonClick(): void {
  const currentId = untracked(selectedId);
  api.load(currentId).subscribe();
}
~~~

Đọc Signal trong click handler thông thường không tạo dependency của một computed/effect nào từ lần đọc đó. `untracked` ở đây thường không cần thiết; điều đáng quan tâm hơn là **ai sở hữu HTTP subscription, xử lý lỗi, hủy request cũ và destroy component**. Với một click đơn lẻ, có thể dùng pipeline của event hoặc một phương thức service với chính sách lifecycle đúng.

### 11.6. Cho rằng `untracked` giữ ngữ cảnh xuyên qua `await`

~~~ts
effect(() => {
  const id = selectedId();

  untracked(async () => {
    await Promise.resolve();
    console.log('Tới sau await:', diagnostics());
  });
});
~~~

Đừng thiết kế dependency dựa trên giả định rằng phạm vi theo dõi Signal được giữ nguyên **xuyên qua một Promise/await**. Dependency tracking của Signals gắn với **ngữ cảnh thực thi đồng bộ của consumer**; callback chạy bất đồng bộ về sau không tự là một phần của lần thu thập dependency ban đầu.

Nếu cần một snapshot nhất quán cho một tác vụ bất đồng bộ, **đọc đồng bộ trước khi bắt đầu tác vụ** và truyền giá trị vào:

~~~ts
effect(() => {
  const id = selectedId();
  const diagnosticsSnapshot = untracked(diagnostics);

  void sendTelemetry({
    id,
    diagnosticsSnapshot
  });
});
~~~

Đoạn trên vẫn cần thiết kế lỗi, cleanup và idempotency của `sendTelemetry` nếu đó là công việc quan trọng. Mục đích là phân biệt **giá trị snapshot** với **dependency điều khiển lần chạy effect**.

### 11.7. Mặc định untrack quyền truy cập hoặc trạng thái bảo mật

Nếu quyền người dùng ảnh hưởng việc có cho phép thao tác hay không, phải tính đúng state hiện hành và xác thực lại ở backend. Loại Signal quyền khỏi dependency có thể để lại nút thao tác hiển thị sai khi quyền bị thu hồi.

Ngay cả khi template cập nhật đúng, **phân quyền phía client không thay thế kiểm tra quyền trên server**. Untracked chỉ là API phản ứng, không có chức năng bảo mật.

### 11.8. Trộn `linkedSignal` với effect để “đồng bộ” hai source of truth

~~~ts
// Dễ khó truy vết nếu liên tục đẩy trạng thái qua lại.
effect(() => {
  untracked(() => selectedId.set(defaultId()));
});
~~~

Nếu yêu cầu là chọn mặc định theo danh sách và vẫn giữ lựa chọn thủ công, biểu diễn quy tắc đó **trực tiếp trong linkedSignal** thay vì effect sao chép state. Nếu `defaultId` có quyền làm selection đổi ngay thì phải là dependency thật; nếu chỉ là gợi ý khi options đổi, có thể dùng `untracked(defaultId)` trong computation theo hợp đồng.

## 12. Thiết kế quyết định: có nên dùng `untracked`?

Khi review một lần đọc Signal, hãy đi theo chuỗi quyết định:

~~~mermaid
flowchart TD
    A["Signal được đọc trong computed/effect/linkedSignal?"]
    A -->|Không| B["Thường không cần untracked"]
    A -->|Có| C{"Signal này đổi một mình thì consumer có nên cập nhật?"}
    C -->|Có| D["Đọc bình thường để tracking"]
    C -->|Không| E{"Chỉ cần snapshot khi dependency chính làm consumer chạy?"}
    E -->|Có| F["Có thể đọc qua untracked"]
    E -->|Không| G["Xem lại thiết kế owner/state và việc đọc này có cần thiết không"]
    F --> H["Viết test thay đổi Signal phụ và Signal chính riêng biệt"]
    D --> I["Test cập nhật đúng khi đầu vào đổi"]
~~~

Một lần dùng `untracked` tốt có thể được giải thích ngắn:

> “Signal X chỉ bổ sung ngữ cảnh khi sự kiện Y xảy ra; đổi X không được làm Y lặp lại.”

Nếu không giải thích được bằng câu trên hoặc một quy tắc tương tự, **rất có thể chưa cần `untracked`**.

### 12.1. Ranh giới thời gian là một phần của hợp đồng

| Bài toán | Câu hỏi thời điểm | Cách tổ chức |
| --- | --- | --- |
| Tổng tiền | Thuế đổi có phải cập nhật ngay? | Có → track taxRate |
| Log chọn người dùng | Debug đổi có nghĩa user được chọn lại? | Không → untrack debug |
| Selection trong danh sách | Preferred đổi có tự đổi selection? | Không → có thể untrack preferred làm fallback |
| Live search | Query mới đến thì request cũ ra sao? | RxJS `switchMap`, không phải untracked |
| Màn hình đổi locale | Nhãn có cập nhật ngay không? | Có → track locale |
| Lấy snapshot cấu hình lúc bấm gửi | Snapshot có cố định cho một command? | Đọc tại event boundary; lưu cùng command |
| HTTP kết thúc sau component destroy | Ai dọn subscription? | `toSignal/AsyncPipe/takeUntilDestroyed` |

### 12.2. Review phải kiểm tra cả nhánh “không đổi”

Nếu test chỉ khẳng định `untracked` không làm consumer chạy lại khi signal phụ đổi, vẫn chưa đủ. Cần thêm test **khi Signal chính đổi**: callback có đọc snapshot mới đúng không? Có giữ selection thủ công đúng không? Có phát sinh side effect lặp vì service đọc Signal khác không?

Ví dụ với linked selection, việc preference đổi một mình **không** thay selection là yêu cầu. Nhưng khi options thay đổi làm selection cũ không còn hợp lệ, **phải** lấy preference hiện hành và chọn một option hợp lệ. Hai mốc khác nhau cần hai assertion khác nhau.

## 13. Bài tập thực hành

### 13.1. Bài A — Tính toán bị stale do untrack sai

Cho đoạn mã:

~~~ts
const unitPrice = signal(100);
const quantity = signal(2);
const surcharge = signal(10);

const total = computed(() =>
  unitPrice() * quantity() + untracked(surcharge)
);
~~~

Giả định mọi giá trị là số nguyên cùng một đơn vị, không cần xét làm tròn:

1. Lần đầu đọc `total()` được bao nhiêu?
2. Gọi `surcharge.set(20)` rồi đọc `total()`: nhận bao nhiêu? Giá trị đúng nghiệp vụ nếu phụ phí luôn phải cập nhật là bao nhiêu?
3. Gọi `quantity.set(3)` rồi đọc `total()`: nhận bao nhiêu và vì sao?
4. Viết lại `total` cho yêu cầu “bất kỳ thay đổi giá, số lượng hoặc phụ phí đều cập nhật tổng”.
5. Viết test có thể phát hiện lỗi stale mà không cần dựng Angular component.

### 13.2. Bài B — Effect logging có dependency không mong muốn

Cho:

~~~ts
const activeUserId = signal('U01');
const debugMode = signal(false);

function logUserChanged(id: string): void {
  console.log(id, debugMode());
}

effect(() => {
  logUserChanged(activeUserId());
});
~~~

Yêu cầu nghiệp vụ: **ghi log khi activeUserId đổi**, kèm giá trị debugMode tại thời điểm đó; **bật/tắt debugMode một mình không tạo log “user changed”**.

Hãy trả lời:

1. Effect ban đầu theo dõi những Signal nào, kể cả dependency gián tiếp?
2. Sửa code bằng `untracked` mà vẫn theo dõi activeUserId.
3. Nếu người dùng đổi debugMode thành true rồi đổi activeUserId thành U02, log phải ghi debug nào?
4. Nếu thay yêu cầu thành “khi debug bật, phải ghi ngay trạng thái user hiện hành”, cách dùng `untracked` ban đầu còn đúng không?

### 13.3. Bài C — Linked selection với gợi ý tùy chọn

Một danh sách có các ID `['A', 'B']` và `preferredId = 'B'`. Chọn mặc định theo preferred nếu hợp lệ. Người dùng được phép chọn bằng `selectedId.set(...)`. Khi danh sách thay đổi, giữ selection hiện hành nếu còn hợp lệ; nếu không, lấy preferred hiện hành làm fallback, cuối cùng chọn phần tử đầu tiên.

Chính sách: **đổi preferredId không tự chọn lại**, chỉ ảnh hưởng khi danh sách cập nhật và cần fallback.

**Yêu cầu:**

1. Viết `linkedSignal` với source danh sách và `previous?.value`.
2. Cho biết chỗ nào cần đọc `untracked(preferredId)`.
3. Tính selection theo chuỗi thao tác độc lập trong cùng scenario:
   - Khởi tạo options `['A', 'B']`, preferred `'B'`.
   - Đổi preferred sang `'A'` (không đổi options).
   - Đổi options sang `['A', 'C']`.
   - Người dùng chọn `'C'`.
   - Đổi preferred sang `'B'`.
   - Đổi options thành một mảng mới nhưng vẫn chứa `['A', 'C']`.
4. Nêu rủi ro nếu permission của user quyết định tính hợp lệ của options nhưng permission lại bị untrack sai.

### 13.4. Bài D — Chọn công cụ đúng

Với mỗi nhu cầu, chọn `untracked`, `computed`, `linkedSignal`, `switchMap`, `takeUntilDestroyed`, `withLatestFrom` hoặc phương án kết hợp. Giải thích ngắn:

| Nhu cầu | Cần giải thích |
| --- | --- |
| Tính đơn giá × số lượng × thuế, mọi thay đổi đều cập nhật | Có Signal nào không nên track không? |
| Trong effect theo route ID, log thêm cờ debug mà cờ đổi không làm log lại | Dependency nào là chủ đích? |
| Nhập từ khóa mới, hủy HTTP tìm kiếm cũ | Có thể dùng `untracked` để hủy HTTP không? |
| Trong một luồng click RxJS, ghép giá trị auth hiện hành khi click đến | Dùng snapshot theo event thế nào? |
| Một danh sách option đổi thì selection cần giữ nếu còn hợp lệ | Dùng value nào để giữ lựa chọn trước? |
| Component bị hủy trong khi Observable còn hoạt động | API nào quản lý subscription? |
| Locale đổi thì giá định dạng trên màn hình phải đổi ngay | Có nên đọc locale untracked không? |

### 13.5. Bài E — Tìm lỗi khi untrack mọi thứ

~~~ts
const canSave = computed(() =>
  untracked(isLoggedIn) &&
  untracked(hasWritePermission) &&
  !untracked(isBusy)
);

const label = computed(() =>
  translate(untracked(locale), 'save')
);
~~~

Hãy chỉ ra tại sao hai computed trên có thể sai về giao diện và quyền truy cập, sau đó viết lại. Trong lời giải, phân biệt **quyền hiển thị trên client** và kiểm tra quyền thật ở backend.

### 13.6. Bài F — Untracked không quản lý HTTP

~~~ts
effect(() => {
  const q = query();

  untracked(() => {
    http.get('/api/search', {
      params: { q }
    }).subscribe(renderResults);
  });
});
~~~

**Yêu cầu:**

1. Nếu query đổi từ `'a'` sang `'angular'` khi request trước chưa trả, điều gì có thể xảy ra?
2. Untracked có hủy request cũ hoặc bắt lỗi cho HTTP không?
3. Đưa ra pipeline dùng `toObservable(query)`, `switchMap` và `toSignal` để dữ liệu query cũ không ghi đè query mới.
4. Giải thích trách nhiệm cleanup khi component bị destroy và giới hạn rằng unsubscribe không hoàn tác server.

### 13.7. Bài G — Thiết kế kiểm thử

Hãy xây dựng một ma trận test tối thiểu với:

- Một computed có **hai Signal cần track**.
- Một effect có **một Signal track và một Signal đọc untracked**.
- Một linkedSignal dùng `previous?.value` và preferred snapshot.
- Một luồng tìm kiếm RxJS đọc query Signal và dùng `switchMap`.

Mỗi test cần chỉ rõ **thay đổi nào phải cập nhật** và **thay đổi nào không nên cập nhật**. Với computed, test phải gọi getter sau khi đổi input; với effect cần flush/synchronize scheduler theo Angular; với HTTP cần quan sát request và cancellation thay vì chỉ dựa vào template.

## 14. Gợi ý tự đối chiếu

### 14.1. Đáp án bài A — Stale total

1. Lần đầu: `100 × 2 + 10 = 210`.
2. Sau `surcharge.set(20)`, computed chưa có lý do bị invalidate từ surcharge, nên lần đọc tiếp theo có thể giữ **210**. Nhưng yêu cầu nghiệp vụ đòi **220**.
3. Sau `quantity.set(3)`, computed bị invalidate theo quantity, tính lại và **đọc surcharge hiện hành 20**, nên nhận **320**.
4. Sửa thành:

~~~ts
const total = computed(() =>
  unitPrice() * quantity() + surcharge()
);
~~~

5. Test phải đổi riêng surcharge, đọc total và khẳng định giá trị thay đổi; ví dụ:

~~~ts
expect(total()).toBe(210);
surcharge.set(20);
expect(total()).toBe(220);
quantity.set(3);
expect(total()).toBe(320);
~~~

Không có `untracked` nào cần dùng vì tất cả ba nguồn **đều quyết định kết quả**.

### 14.2. Đáp án bài B — Logging

Ban đầu effect theo dõi cả `activeUserId` và `debugMode` vì `logUserChanged` đọc debugMode trong ngữ cảnh effect đang tracking.

~~~ts
effect(() => {
  const id = activeUserId();

  untracked(() => {
    logUserChanged(id);
  });
});
~~~

Đổi debug sang true **không tự ghi log**. Đổi user sang U02 sẽ ghi snapshot mới, tương đương `'U02', true` theo hàm logger ví dụ.

Nếu yêu cầu thay đổi thành “bật debug phải tự log ngay user hiện hành”, debugMode là **một dependency có ý nghĩa**. Khi đó không untrack debug một cách máy móc; cân nhắc effect riêng cho hành vi “debug enabled” để phân biệt **sự kiện user đổi** và **sự kiện debug bật**, tránh ghi log sai loại.

### 14.3. Đáp án bài C — Linked selection

Một implementation:

~~~ts
const selectedId = linkedSignal({
  source: options,
  computation: (ids, previous): string | null => {
    const old = previous?.value;
    if (old && ids.includes(old)) return old;

    const preferred = untracked(preferredId);
    if (preferred && ids.includes(preferred)) return preferred;

    return ids[0] ?? null;
  }
});
~~~

Kết quả:

| Bước | Selection |
| --- | --- |
| Khởi tạo options A/B, preferred B | `B` |
| Preferred đổi thành A, options không đổi | Vẫn `B` |
| Options đổi thành A/C; B không còn hợp lệ | `A` |
| Người dùng `selectedId.set('C')` | `C` |
| Preferred đổi thành B, options không đổi | Vẫn `C` |
| Options cập nhật thành mảng mới A/C | Giữ `C` vì còn hợp lệ |

Nếu quyền quyết định option nào được phép chọn, phải bảo đảm **danh sách nguồn hợp lệ thay đổi theo quyền** hoặc dependency tương đương được theo dõi. Nếu untrack permission làm danh sách không cập nhật, UI có thể tiếp tục cho chọn mục không được phép; backend vẫn phải kiểm tra quyền đối với thao tác thật.

### 14.4. Đáp án bài D — Lựa chọn công cụ

| Nhu cầu | Lựa chọn |
| --- | --- |
| Tính tổng theo các đầu vào thay đổi | `computed` với **đọc có tracking** tất cả đầu vào |
| Effect theo route ID, log debug snapshot | Track route ID, bọc đọc debug/logger bằng `untracked` |
| Hủy HTTP tìm kiếm cũ khi query đổi | `toObservable(query)` và RxJS `switchMap`; không dùng untracked để hủy |
| Lấy auth hiện hành khi click RxJS phát | `withLatestFrom(auth$)` nếu auth là Observable có giá trị; hoặc chụp state tại ranh giới event đã thiết kế |
| Giữ selection qua cập nhật options | `linkedSignal` dùng `previous?.value` |
| Dừng Observable khi component bị hủy | `toSignal/AsyncPipe` hoặc `takeUntilDestroyed` ở pipeline cần subscribe thủ công |
| Locale đổi phải cập nhật nhãn ngay | Track `locale()` trong computed/selector liên quan, **không** untrack |

`withLatestFrom` khác `untracked`: nó **subscribe nguồn Observable phụ** để duy trì giá trị mới nhất và chỉ phát khi nguồn chính phát, đồng thời cần nguồn phụ đã phát một giá trị. `untracked` đọc Signal **đồng bộ** mà không thêm dependency vào consumer hiện hành. Hai cơ chế có thể biểu đạt kiểu “lấy context hiện tại” nhưng không có cùng lifecycle hay hợp đồng phát thông báo.

### 14.5. Đáp án bài E — Quyền và locale

Các Signal `isLoggedIn`, `hasWritePermission`, `isBusy` ảnh hưởng trực tiếp `canSave`; `locale` ảnh hưởng trực tiếp nhãn. Tất cả đều cần được track:

~~~ts
const canSave = computed(() =>
  isLoggedIn() &&
  hasWritePermission() &&
  !isBusy()
);

const label = computed(() =>
  translate(locale(), 'save')
);
~~~

Đổi quyền hoặc loading phải cập nhật nút; đổi locale phải cập nhật nhãn. Không dùng `untracked` để giảm số lần tính toán khi điều đó che dependency nghiệp vụ. Và dù `canSave` có true, **server vẫn kiểm tra xác thực và quyền** khi nhận lệnh ghi.

### 14.6. Đáp án bài F — HTTP và vòng đời

Đoạn ban đầu có thể tạo **hai subscription HTTP** khi query đổi; response cũ có thể đến muộn rồi ghi đè kết quả mới. `untracked` không hủy subscription cũ và không bắt lỗi tự động.

Một hướng sửa tối giản:

~~~ts
import {
  toObservable,
  toSignal
} from '@angular/core/rxjs-interop';
import {
  catchError, map, of, startWith, switchMap
} from 'rxjs';

type ResultState =
  | { kind: 'loading' }
  | { kind: 'success'; data: SearchItem[] }
  | { kind: 'error'; message: string };

const resultState = toSignal(
  toObservable(query).pipe(
    switchMap(q =>
      api.search(q).pipe(
        map((data): ResultState => ({ kind: 'success', data })),
        startWith({ kind: 'loading' } as ResultState),
        catchError(() => of<ResultState>({
          kind: 'error',
          message: 'Không thể tìm kiếm.'
        }))
      )
    )
  ),
  { initialValue: { kind: 'loading' } as ResultState }
);
~~~

Đoạn này cần đặt trong **injection context** có owner đúng, chẳng hạn field initializer của Angular component, và `api.search` phải trả Observable. `switchMap` unsubscribe inner cũ khi query mới được phát qua `toObservable`; `toSignal` mặc định dọn subscription khi owner bị destroy.

Unsubscribe ở client có thể dừng việc nhận response/hủy HTTP đang chờ, nhưng không bảo đảm server đã hoàn tác công việc từng nhận. Với thao tác ghi quan trọng, phải có idempotency và chính sách nghiệp vụ riêng.

### 14.7. Đáp án bài G — Ma trận test

| Phần được kiểm thử | Thao tác | Kỳ vọng |
| --- | --- | --- |
| `computed(price, quantity)` | Đổi price, đọc computed | Giá trị mới |
| `computed(price, quantity)` | Đổi quantity, đọc computed | Giá trị mới |
| Effect track user, untrack debug | Đổi debug, flush scheduler | Không thêm log user changed |
| Effect track user, untrack debug | Đổi user, flush scheduler | Thêm một log theo user mới, ghi snapshot debug hiện hành |
| Linked selection | Đổi preferred một mình | Không tự đổi selection |
| Linked selection | Options loại selection hiện tại | Tính lại fallback theo preferred hiện hành |
| Linked selection | Người dùng set lựa chọn còn hợp lệ | Giữ lựa chọn qua lần options update tiếp theo |
| RxJS search | Query B khi A đang chờ | B thay A; request/inner A bị hủy ở client |
| RxJS search | HTTP A lỗi rồi query B | Luồng ngoài vẫn nhận B nếu catchError nằm trong inner |

Test `computed/linkedSignal` có thể là synchronous unit test. Test effect cần Angular injection context và scheduler tương ứng; test HTTP dùng `HttpTestingController` hoặc RxJS `TestScheduler` để điều khiển thứ tự thông báo và xác nhận subscription bị hủy.

## 15. Checklist dùng `untracked` an toàn trong Angular

| Câu hỏi khi review | Cách trả lời đúng |
| --- | --- |
| Signal được đọc trong context đang tracking không? | Xác định `computed/effect/linkedSignal` hoặc consumer đang hoạt động; ngoài context thường không cần untracked |
| Signal phụ đổi **một mình** có nên làm kết quả đổi không? | Nếu có, phải track; nếu không, có thể cân nhắc snapshot |
| Có utility/service đọc Signal gián tiếp không? | Xem dependency phát sinh trong chuỗi gọi đồng bộ, bọc đúng phạm vi khi thật sự phụ |
| Có đang untrack dữ liệu về giá, quyền, locale, filter, loading không? | Kiểm tra kỹ nguy cơ stale UI và sai nghiệp vụ |
| Có đang untrack toàn bộ callback effect không? | Chỉ nên untrack phần đọc phụ; Signal trigger phải được track |
| `linkedSignal` có cần giữ lựa chọn thủ công không? | Dùng `previous?.value`; untracked chỉ cho nguồn phụ có ngữ nghĩa snapshot |
| Dữ liệu được đọc là snapshot hay trạng thái luôn phải cập nhật? | Nêu thời điểm chụp, trigger làm mới và thời điểm hết giá trị |
| Có hiểu untracked không chặn `set/update` không? | Không dùng nó để chữa vòng cập nhật hoặc che state mutation |
| Có HTTP/Observable được tạo trong callback không? | `untracked` không unsubscribe; tổ chức RxJS pipeline và owner lifecycle |
| Có `await/Promise/timer` trong callback không? | Không giả định dependency tracking kéo dài xuyên ranh giới async |
| Có dùng `untracked` để “tối ưu” computed thuần không? | Ưu tiên tính đúng và tracking động; chỉ bỏ dependency thật sự không liên quan |
| Có nhiều lần ghi log/analytics từ effect không? | Kiểm tra trigger thật; không dùng effect làm event queue bảo đảm exactly-once |
| Có test Signal phụ đổi mà kết quả không đổi không? | Đổi từng Signal riêng, đọc computed/flush effect |
| Có test Signal chính đổi và snapshot phụ được cập nhật không? | Xác nhận callback chạy lại đúng lúc và đọc giá trị phụ hiện hành |
| Có phân biệt state client với authorization/backend không? | UI dựa trên permission reactive; backend vẫn kiểm tra quyền |

### 15.1. Mẫu giải thích khi code review

Một lời giải thích tốt ở ngay cạnh mã:

~~~ts
effect(() => {
  const account = activeAccount();

  // Cố ý không track debugOptions:
  // thay đổi debug không phải thay đổi tài khoản;
  // chỉ lấy snapshot khi activeAccount thay đổi.
  untracked(() => diagnostics.logAccount(account, debugOptions()));
});
~~~

Một lời giải thích chưa đạt:

~~~ts
// Để tối ưu performance nên untrack toàn bộ các Signal.
const total = computed(() =>
  untracked(price) * untracked(quantity)
);
~~~

Lời giải thích thứ hai không nói **vì sao kết quả vẫn đúng khi các Signal ấy thay đổi**. Với `total`, không có lý do nghiệp vụ để bỏ những dependency cần thiết, nên đây là lỗi chứ không phải tối ưu.

### 15.2. Một câu hỏi tự đánh giá

Khi gặp `untracked(otherSignal)` trong mã, hãy hỏi:

> “Nếu `otherSignal` thay đổi ngay sau khi code này chạy, tôi có chấp nhận **giữ nguyên giá trị đầu ra cho tới khi dependency khác thay đổi** không?”

Nếu **không**, hãy bỏ `untracked` và để Angular tracking dependency đó. Nếu **có**, hãy viết rõ thời điểm lấy snapshot, chủ sở hữu state và test xác nhận cả hai hướng: *signal phụ đổi không trigger* và *signal chính đổi thì snapshot được đọc lại*.

**Kết luận:** `untracked` là một **công cụ kiểm soát cạnh trong đồ thị phụ thuộc**, không phải công tắc tắt phản ứng cho toàn bộ Angular. Dùng nó khi một `computed`, `effect` hoặc `linkedSignal` cần **đọc ngữ cảnh phụ mà không coi thay đổi của ngữ cảnh đó là trigger**. Với mọi giá trị quyết định UI hoặc nghiệp vụ — giá, số lượng, quyền, locale, filter, tình trạng tải — hãy duy trì dependency đúng để tránh stale state. Và khi bài toán đã chuyển sang HTTP, cancellation, retry hoặc subscription, hãy dùng RxJS và cơ chế lifecycle tương ứng thay vì mong `untracked` giải quyết việc ngoài phạm vi của nó.
