# Theo dõi phụ thuộc động của effect

Một màn hình Angular có hai chế độ: **tóm tắt** và **chi tiết**. Ở chế độ tóm tắt, giao diện chỉ cần mã đơn hàng và tổng tiền. Ở chế độ chi tiết, nó cần thêm phí vận chuyển và thuế. Nếu dùng Angular Signals, khi người dùng chuyển chế độ, một `effect` có thể **thay đổi chính tập Signal mà nó theo dõi**.

Đây là một đặc điểm quan trọng của hệ thống phản ứng: `effect` không đăng ký vĩnh viễn với tất cả Signal xuất hiện trong thân hàm. Nó theo dõi **những Signal thực sự được đọc trong lần chạy gần nhất**, rồi điều chỉnh tập phụ thuộc ở lần chạy tiếp theo. Nếu hiểu sai, ứng dụng có thể tính toán không cần thiết, ngừng cập nhật khi chuyển nhánh, tạo request trùng hoặc để timer/subscription cũ hoạt động.

Bài thuộc chương **Effect và side effect** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện trong Angular bằng Signals, RxJS và NgRx; kết hợp nguồn đồng bộ/bất đồng bộ, hủy yêu cầu lỗi thời và kiểm thử chuyển trạng thái. Trọng tâm ở đây là **theo dõi phụ thuộc động của `effect`**, không phải biến effect thành cơ chế thay thế mọi luồng RxJS.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích cách `effect` xác định phụ thuộc từ **các lần đọc Signal đồng bộ** trong mỗi lần thực thi.
2. Dự đoán khi nào Signal được thêm vào hoặc loại khỏi tập phụ thuộc khi `if`, `switch`, toán tử logic hoặc hàm con thay đổi đường chạy.
3. Nhận biết khác biệt giữa việc **đọc một Signal** và chỉ sử dụng tham chiếu tới Signal mà không gọi hàm đọc.
4. Dùng `untracked` để đọc dữ liệu phụ trợ mà không tạo dependency không mong muốn, đồng thời tránh lạm dụng khiến effect không cập nhật.
5. Giải thích giới hạn của `effect` khi có `setTimeout`, `Promise`, `await` và các subscription bất đồng bộ.
6. Dùng `onCleanup` để dọn tài nguyên của **lần thực thi trước**, khác với chỉ cleanup lúc component bị destroy.
7. Chọn `computed` cho dữ liệu dẫn xuất, `effect` cho side effect và `switchMap`/RxJS cho luồng request có chính sách hủy.
8. Viết kiểm thử kiểm chứng **thêm phụ thuộc, bỏ phụ thuộc, cleanup và vòng đời Angular**.

## 2. Mô hình tư duy: phụ thuộc được phát hiện lúc effect chạy

Ví dụ một effect chỉ ghi log tổng tiền nếu tùy chọn xem chi tiết đang bật:

```ts
import { Component, effect, signal } from '@angular/core';

@Component({
  selector: 'app-order-summary',
  standalone: true,
  template: '',
})
export class OrderSummaryComponent {
  readonly showDetails = signal(false);
  readonly total = signal(100);

  constructor() {
    effect(() => {
      if (this.showDetails()) {
        console.log('Tổng tiền:', this.total());
      } else {
        console.log('Đang ẩn chi tiết');
      }
    });
  }
}
```

Khi effect chạy với `showDetails() === false`, nó **có đọc** `showDetails()` nhưng **không đọc** `total()`. Vì vậy, ở lần thực thi đó, `total` **không phải phụ thuộc hiện hành**.

Khi `showDetails` chuyển sang `true` và Angular cho effect chạy lại, đường đi thực thi mới đọc cả `showDetails()` lẫn `total()`. Lúc đó `total` trở thành phụ thuộc. Khi quay về `false`, đường chạy không đọc `total` nữa và dependency đó bị loại khỏi tập theo dõi sau lần thực thi tương ứng.

### 2.1. Phụ thuộc không phải danh sách cố định trong mã nguồn

| Lần chạy gần nhất | Nhánh được thực hiện | Signal thực sự được đọc | Thay `total` có kích hoạt effect không? |
| --- | --- | --- | --- |
| `showDetails = false` | Nhánh `else` | `showDetails` | **Không**, nếu chưa có thay đổi phụ thuộc khác. |
| `showDetails = true` | Nhánh `if` | `showDetails`, `total` | **Có**, khi giá trị `total` thay đổi theo equality. |
| Quay về `showDetails = false` | Nhánh `else` | `showDetails` | **Không**, `total` đã ra khỏi tập phụ thuộc. |

**Quy tắc:** Mỗi lần effect thực thi, Angular ghi nhận các Signal được đọc trong lần đó và dùng **tập mới nhất** để xác định khi nào effect cần chạy lại. Một Signal từng là phụ thuộc có thể không còn là phụ thuộc ở các lần chạy sau.

```mermaid
flowchart TD
    A[Effect bắt đầu lần chạy] --> B[Đọc showDetails]
    B --> C{showDetails?}
    C -->|false| D[Không đọc total]
    C -->|true| E[Đọc total]
    D --> F[Phụ thuộc hiện hành: showDetails]
    E --> G[Phụ thuộc hiện hành: showDetails + total]
    F --> H[Chờ một phụ thuộc hiện hành thay đổi]
    G --> H
    H --> A
```

Điều này cũng đúng về nguyên tắc với `computed`, nhưng hai loại có **mục đích** và **thời điểm tính toán** khác nhau: `computed` tạo giá trị thuần được dẫn xuất, còn `effect` thực hiện side effect khi các nguồn phụ thuộc thay đổi.

## 3. Theo dõi theo thao tác **đọc**, không theo tên biến

Angular theo dõi khi mã **đọc giá trị** của Signal, thường là gọi `someSignal()`. Chỉ đưa tham chiếu Signal vào biến không tương đương đọc giá trị của nó.

```ts
const count = signal(0);

const reference = count; // Chỉ giữ tham chiếu.
const current = count(); // Đọc giá trị; được track nếu ở trong effect.
```

Trong một effect:

```ts
effect(() => {
  const statusSignal = this.status; // Không đọc giá trị.
  console.log('Signal tồn tại:', Boolean(statusSignal));

  // Không có lần gọi this.status(), nên effect không phụ thuộc status
  // chỉ vì đã giữ một tham chiếu tới function Signal.
});
```

Các Signal được đọc **bên trong hàm con được gọi đồng bộ** cũng có thể trở thành dependency, ngay cả khi code không chứa `signal()` trực tiếp trong thân effect:

```ts
private formatCurrentUser(): string {
  return this.displayName().trim();
}

constructor() {
  effect(() => {
    console.log(this.formatCurrentUser());
    // displayName được đọc trong lời gọi đồng bộ -> vẫn được track.
  });
}
```

Đoạn này là phương thức minh họa bên trong một class Angular có Signal `displayName`. Cơ chế theo dõi phụ thuộc dựa trên **ngữ cảnh thực thi**, không chỉ phân tích cú pháp ở đúng một hàm.

### 3.1. Short-circuit có thể làm thay đổi tập phụ thuộc

```ts
effect(() => {
  if (this.enabled() && this.hasPermission()) {
    this.renderAuthorizedView();
  }
});
```

Khi `enabled()` trả `false`, JavaScript **không đánh giá** vế `this.hasPermission()` do toán tử `&&` short-circuit. Vậy ở lần chạy đó, `hasPermission` chưa được đọc và không được theo dõi. Khi `enabled` chuyển `true`, effect chạy lại và lúc đó mới đọc `hasPermission`.

Nếu logic yêu cầu **quyền truy cập luôn phải là phụ thuộc dù màn hình tắt**, phải đọc nó không điều kiện:

```ts
effect(() => {
  const enabled = this.enabled();
  const hasPermission = this.hasPermission();

  if (enabled && hasPermission) {
    this.renderAuthorizedView();
  }
});
```

Đây không phải cách viết mặc định tốt hơn: thêm dependency nghĩa là tăng số lần effect có thể chạy, ngay cả khi thay đổi đó không liên quan UI đang ẩn. Chọn cấu trúc nào tùy ý nghĩa nghiệp vụ, không chỉ để “có nhiều dependency hơn”.

## 4. Ví dụ xuyên suốt: thay thế các phụ thuộc theo chế độ hiển thị

Giả sử một panel hiển thị đơn hàng có:

- `orderId`: mã đơn hiện hành;
- `mode`: `summary` hoặc `details`;
- `total`: tổng tiền cho phần tóm tắt;
- `shipping` và `tax`: các trường chỉ cần ở chế độ chi tiết.

```ts
import { Component, effect, signal } from '@angular/core';

type ViewMode = 'summary' | 'details';

@Component({
  selector: 'app-order-panel',
  standalone: true,
  template: '',
})
export class OrderPanelComponent {
  readonly orderId = signal('A');
  readonly mode = signal<ViewMode>('summary');
  readonly total = signal(100);
  readonly shipping = signal(20);
  readonly tax = signal(10);

  readonly renderLog: string[] = [];

  constructor() {
    effect(() => {
      const id = this.orderId();
      const mode = this.mode();

      if (mode === 'summary') {
        this.renderLog.push(
          id + ': total=' + this.total(),
        );
      } else {
        this.renderLog.push(
          id + ': shipping=' + this.shipping() + ', tax=' + this.tax(),
        );
      }
    });
  }
}
```

Ở đây `renderLog` chỉ là đích ghi side effect để minh họa; component thực tế có thể tích hợp thư viện vẽ chart, công cụ ghi log hoặc API UI imperative. Nếu chỉ muốn render dữ liệu trong Angular template, hãy ưu tiên `computed` như mục 6, thay vì dùng effect để ghi vào một mảng phục vụ UI.

### 4.1. Tập dependency thay đổi theo lần chạy

| Chế độ tại lần chạy | Tập Signal effect đọc | Những thay đổi **không** làm effect chạy lại |
| --- | --- | --- |
| `summary` | `orderId`, `mode`, `total` | `shipping` hoặc `tax` thay đổi. |
| `details` | `orderId`, `mode`, `shipping`, `tax` | `total` thay đổi. |

Dùng timeline để dự đoán kết quả, **giả sử Angular đã hoàn tất một đợt đồng bộ hóa sau từng bước**:

| Bước | Cập nhật | Có làm effect chạy lại? | Kết quả ghi thêm vào `renderLog` |
| --- | --- | --- | --- |
| Khởi đầu | `mode='summary'`, `orderId='A'`, `total=100` | Có, lần chạy đầu. | `A: total=100` |
| 1 | `shipping.set(25)` | Không. | Không thêm dòng. |
| 2 | `mode.set('details')` | Có. | `A: shipping=25, tax=10` |
| 3 | `total.set(110)` | Không. | Không thêm dòng. |
| 4 | `tax.set(12)` | Có. | `A: shipping=25, tax=12` |
| 5 | `orderId.set('B')` | Có. | `B: shipping=25, tax=12` |
| 6 | `mode.set('summary')` | Có. | `B: total=110` |
| 7 | `shipping.set(30)` | Không. | Không thêm dòng. |

**Đừng tự động coi mỗi `set` là một lần effect chạy đồng bộ.** Angular lên lịch effect theo cơ chế đồng bộ hóa của nó; nhiều cập nhật liên tiếp có thể được gộp. Bảng thể hiện kết quả khi **mỗi bước được cho phép ổn định riêng**.

### 4.2. Điều gì xảy ra khi chuyển nhánh?

Khi từ `summary` sang `details`:

1. `mode` đang là dependency nên thay đổi mode làm effect được lên lịch chạy lại.
2. Lần chạy mới **không đọc `total`** mà đọc `shipping` và `tax`.
3. Angular cập nhật dependency set sau lần chạy.
4. Các thay đổi tiếp theo của `total` không yêu cầu chạy lại effect trong mode `details`.
5. Khi chuyển về `summary`, effect đọc lại `total` hiện tại, kể cả giá trị `110` từng được thay đổi khi mode `details`.

Nhờ vậy, **không bỏ sót giá trị state hiện hành** khi quay về nhánh cũ. Nhưng nó cũng **không phát lại lịch sử** từng lần `total` được thay đổi trong lúc dependency đang bị bỏ theo dõi.

## 5. Bẫy: đọc mọi Signal trước khi rẽ nhánh

Hai đoạn code sau có kết quả ghi ra giống nhau nhưng **tập dependency khác nhau**.

### 5.1. Đọc có điều kiện: đúng nếu chỉ quan tâm nhánh đang hiển thị

```ts
effect(() => {
  const mode = this.mode();

  if (mode === 'summary') {
    this.updatePreview(this.total());
  } else {
    this.updatePreview(this.shipping() + this.tax());
  }
});
```

- Ở `summary`: theo dõi `mode` và `total`.
- Ở `details`: theo dõi `mode`, `shipping` và `tax`.

### 5.2. Đọc trước tất cả: phụ thuộc luôn tồn tại

```ts
effect(() => {
  const mode = this.mode();
  const total = this.total();
  const shipping = this.shipping();
  const tax = this.tax();

  this.updatePreview(
    mode === 'summary' ? total : shipping + tax,
  );
});
```

Lần chạy nào cũng đọc cả bốn Signal, nên sửa `shipping` khi `mode='summary'` cũng có thể kích hoạt effect lại, dù biểu thức cuối vẫn chỉ dùng `total`.

**Không phải sai ngữ nghĩa:** Có nghiệp vụ thật sự cần effect quan sát mọi nguồn. Nhưng nếu side effect tốn kém, như render biểu đồ lớn hoặc gửi dữ liệu qua một API UI imperative, các dependency thừa có thể tạo chi phí không cần thiết.

### 5.3. Khi tham chiếu tới object chứa Signal

```ts
readonly fields = {
  summary: signal(100),
  details: signal(20),
};

constructor() {
  effect(() => {
    const kind = this.mode();
    const selected = kind === 'summary'
      ? this.fields.summary
      : this.fields.details;

    console.log(selected());
  });
}
```

Ở lần chạy `summary`, effect chỉ **gọi đọc** `fields.summary()`; ở `details`, nó chỉ đọc `fields.details()`. Việc `fields` là một object chứa cả hai Signal không tự tạo dependency với cả hai.

## 6. Khi nào nên dùng `computed` thay vì `effect`?

Nếu mục tiêu chỉ là tạo **giá trị dẫn xuất để hiển thị**, hãy dùng `computed`. Nó cũng theo dõi dependency động, nhưng tránh nhiều vấn đề của việc dùng effect để đẩy state qua lại.

```ts
import { computed, signal } from '@angular/core';

type ViewMode = 'summary' | 'details';

const mode = signal<ViewMode>('summary');
const total = signal(100);
const shipping = signal(20);
const tax = signal(10);

const label = computed(() =>
  mode() === 'summary'
    ? 'Tổng: ' + total()
    : 'Vận chuyển và thuế: ' + (shipping() + tax()),
);

console.log(label()); // 'Tổng: 100'
mode.set('details');
console.log(label()); // 'Vận chuyển và thuế: 30'
```

`computed` chỉ tính giá trị khi được đọc và dependency đã thay đổi, với memoization theo thiết kế Angular. Ở `summary`, nó không cần quan tâm `shipping`, `tax`; ở `details`, nó không cần quan tâm `total`.

| Yêu cầu | Công cụ ưu tiên |
| --- | --- |
| Tạo nhãn, tổng, danh sách lọc hoặc trạng thái UI từ các Signal khác | `computed` |
| Đọc trạng thái hiện hành trong template | Signal hoặc `computed` |
| Ghi vào log, tích hợp chart/map imperative, đồng bộ với hệ thống bên ngoài | `effect` hoặc một integration owner phù hợp |
| Phản ứng với từng click/lệnh độc lập | Event handler, Subject/Observable hoặc NgRx action |
| Điều phối HTTP theo khóa, hủy request cũ và tạo state tải/lỗi | RxJS `switchMap`/`toSignal` hoặc cơ chế async state chuyên dụng |

**Không nên** dùng:

```ts
effect(() => {
  this.totalWithTax.set(this.total() + this.tax());
});
```

chỉ để dẫn xuất `totalWithTax` từ hai Signal khác. Nó sao chép state và làm tăng nguy cơ vòng cập nhật hoặc trạng thái trung gian. Dùng:

```ts
readonly totalWithTax = computed(
  () => this.total() + this.tax(),
);
```

Nếu có side effect thực sự như cập nhật chart không thuộc Angular, `effect` mới có lý do tồn tại.

## 7. `untracked`: đọc mà không thêm phụ thuộc

Một effect đôi khi cần đọc dữ liệu phụ trợ **tại thời điểm nó đang chạy** nhưng không muốn dữ liệu đó trở thành nguyên nhân làm effect chạy lại. Angular cung cấp `untracked`.

### 7.1. Ví dụ: ghi log mã đang chọn kèm mức độ debug

```ts
import { Component, effect, signal, untracked } from '@angular/core';

@Component({
  selector: 'app-selected-item-log',
  standalone: true,
  template: '',
})
export class SelectedItemLogComponent {
  readonly selectedId = signal('P-01');
  readonly debugLabel = signal('Trang chi tiết');

  constructor() {
    effect(() => {
      const id = this.selectedId();
      const label = untracked(() => this.debugLabel());

      console.log(label, id);
    });
  }
}
```

Effect **theo dõi `selectedId`** nhưng không theo dõi `debugLabel`:

- Đổi `selectedId` sẽ làm effect chạy lại; trong lần chạy đó nó đọc `debugLabel` mới nhất.
- Chỉ đổi `debugLabel` sẽ **không** làm effect chạy lại.
- Nếu `debugLabel` cần chủ động kích hoạt log riêng, bỏ `untracked` hoặc dùng một luồng sự kiện chuyên biệt.

`untracked` không giữ giá trị trong cache hay đóng băng nó. Nó chỉ **ngăn việc đọc tạo dependency trong ngữ cảnh reactive hiện tại**.

### 7.2. Tránh phụ thuộc vô tình từ hàm logging

```ts
effect(() => {
  const userId = this.userId();

  untracked(() => {
    this.auditLogger.logView(userId);
  });
});
```

Giả sử `auditLogger.logView(...)` đọc một Signal cấu hình log ở bên trong. Nếu gọi hàm đó trực tiếp trong effect, Signal cấu hình có thể trở thành dependency ngoài ý muốn. Bọc lời gọi trong `untracked` có thể ngăn những lần đọc ngầm ấy ảnh hưởng trigger của effect.

**Không lạm dụng:** Nếu audit thật sự phải chạy lại khi cấu hình bật/tắt thay đổi, thì cấu hình đó là dependency hợp lệ; cố tình `untracked` sẽ khiến hành vi không cập nhật. Hơn nữa, nếu audit cần ghi **mọi lần thao tác**, một effect theo state hiện tại không bảo đảm tạo đủ log event; hãy ghi ở đúng điểm phát sinh thao tác.

### 7.3. Không dùng `untracked` để che vòng phụ thuộc chưa hiểu

```ts
effect(() => {
  const id = untracked(() => this.selectedId());

  this.loadFor(id);
});
```

Effect này **không theo dõi `selectedId`** qua đoạn đọc trên. Nếu không có dependency nào khác, nó thường chỉ chạy lần đầu. Vì vậy, dùng `untracked` cho nguồn dữ liệu chính để “giảm số lần render” là cách làm sai: bạn vừa xóa trigger quan trọng của effect.

Giải pháp tốt hơn là xác định dữ liệu nào cần dẫn xuất, dữ liệu nào là side effect và liệu có cần `computed`/`distinctUntilChanged` hoặc thuật toán điều phối bất đồng bộ đúng nghĩa.

## 8. Phụ thuộc được ghi nhận khi nào? Bẫy bất đồng bộ

Angular chỉ theo dõi việc đọc Signal xảy ra **trong ngữ cảnh reactive của lần chạy effect**, thông thường là phần thực thi đồng bộ của callback và những hàm đồng bộ nó gọi. Một callback bất đồng bộ chạy sau đó không tự động trở thành phần của lần tracking đã kết thúc.

### 8.1. Đọc bên trong `setTimeout` không tạo dependency đúng như mong đợi

```ts
effect(() => {
  setTimeout(() => {
    // Đây là callback chạy sau, ngoài ngữ cảnh effect hiện tại.
    console.log(this.query());
  }, 500);
});
```

Ở lần chạy effect, chưa có `this.query()` nào được đọc đồng bộ. Nếu đây là lần đọc Signal duy nhất, thay `query` không làm effect lên lịch chạy lại chỉ vì callback timer sẽ đọc nó sau đó. Effect cũng không tự hủy timer cũ nếu không đăng ký cleanup.

### 8.2. Chụp giá trị đồng bộ và dọn timer

```ts
import { Component, effect, signal } from '@angular/core';

@Component({
  selector: 'app-delayed-preview',
  standalone: true,
  template: '',
})
export class DelayedPreviewComponent {
  readonly enabled = signal(true);
  readonly query = signal('');

  constructor() {
    effect(onCleanup => {
      if (!this.enabled()) return;

      // Lần đọc này tạo dependency theo dõi query.
      const querySnapshot = this.query();

      const id = setTimeout(() => {
        console.log('Xem trước:', querySnapshot);
      }, 500);

      // Khi query/enabled đổi hoặc component bị hủy:
      onCleanup(() => clearTimeout(id));
    });
  }
}
```

Cơ chế:

1. Effect đọc `enabled()`. Nếu `false`, không đọc `query()` nên không theo dõi query ở lần này.
2. Khi bật, effect đọc `query()` **đồng bộ** rồi lập lịch callback.
3. Nếu `query` thay đổi trước khi timer cũ chạy, effect được lên lịch thực thi lại theo cơ chế Angular; cleanup cũ được gọi **trước lần thực thi mới** và hủy timer đã đăng ký.
4. Lần thực thi mới có thể tạo timer với snapshot mới.
5. Khi component bị hủy, effect tự được dọn theo injection context mặc định, nên cleanup của lần chạy cuối cũng được gọi.

**Giới hạn thời gian:** Nếu callback timer đã chạy trước khi lần effect kế tiếp được Angular thực thi, việc cleanup sau đó không thể “thu hồi” side effect đã xảy ra. Với yêu cầu hủy bất đồng bộ nghiêm ngặt, cần mô hình request ID/cancellation thực tế và kiểm thử race. `effect` không phải một bộ lập lịch thời gian thực.

### 8.3. `await` và Promise không tự biến hiệu ứng thành event stream

```ts
effect(async () => {
  await Promise.resolve();

  // Đọc sau await: không nên dựa vào đây làm dependency.
  console.log(this.selectedId());
});
```

Không dùng mô hình `effect(async () => ...)` với kỳ vọng Angular sẽ theo dõi mọi lần đọc sau `await` và chờ Promise hoàn thành trước khi effect chạy lại. Callback bất đồng bộ làm ngữ nghĩa dọn dẹp, xử lý lỗi và giá trị mới nhất khó quản lý. Hãy đọc Signal **trước** ranh giới bất đồng bộ và tổ chức hủy tác vụ rõ ràng, hoặc chuyển sang RxJS/resource phù hợp.

## 9. `onCleanup` được gọi khi nào?

Callback `onCleanup` được truyền vào hàm effect để đăng ký công việc cần chạy **trước khi effect thực thi lại** hoặc **khi effect bị destroy**. Mỗi lần thực thi có thể đăng ký teardown riêng cho những tài nguyên nó tạo.

```ts
effect(onCleanup => {
  const roomId = this.roomId();

  const connection = this.socket.connect(roomId);

  onCleanup(() => {
    connection.close();
  });
});
```

Trong ví dụ này, mỗi lần đổi `roomId` làm effect cần chạy lại. Cleanup của kết nối cũ được gọi trước khi effect tạo kết nối mới. Nếu không có `onCleanup`, socket của phòng cũ có thể tiếp tục hoạt động dù UI đã đổi phòng.

### 9.1. So sánh các cơ chế cleanup

| Cơ chế | Lúc nào chạy? | Dùng cho |
| --- | --- | --- |
| `onCleanup` của `effect` | Trước lần **effect chạy lại** và khi effect bị destroy. | Timer/socket/subscription thuộc **một lần thực thi** effect. |
| `takeUntilDestroyed(destroyRef)` | Khi injection context tương ứng bị hủy. | Subscription cần sống theo context Angular. |
| `switchMap` | Khi **outer phát giá trị mới**, unsubscribe inner cũ. | HTTP hoặc tác vụ bất đồng bộ chỉ còn kết quả mới nhất hợp lệ. |
| `finalize` của RxJS | Khi subscription đoạn pipeline đó complete, error hoặc unsubscribe. | Cleanup, đo đạc, telemetry của một subscription. |
| `ngOnDestroy` của component/service | Khi instance tương ứng bị Angular hủy. | Cleanup tổng thể tài nguyên do instance sở hữu. |

**Điểm phân biệt:** `takeUntilDestroyed` chỉ giải quyết **destroy**, không tự dừng HTTP A khi Signal đổi từ A sang B mà component còn sống. `onCleanup` có thể quản lý tài nguyên của mỗi lần effect, còn `switchMap` thể hiện chính sách thay thế inner trong RxJS.

### 9.2. EffectRef và lifetime

`effect(...)` trả một `EffectRef` có phương thức `destroy()` để dừng effect thủ công. Thông thường Angular tự hủy effect khi injection context sở hữu nó bị hủy. Với tùy chọn `manualCleanup: true`, người tạo effect phải quản lý hủy thủ công để tránh tiếp tục hoạt động ngoài vòng đời dự kiến.

Không dùng `manualCleanup: true` chỉ để “effect sống lâu hơn” nếu không có owner và stop condition rõ. Nếu cần toàn ứng dụng theo dõi lâu dài, đặt effect trong service/injector đúng phạm vi và hiểu lifecycle của injector đó.

## 10. HTTP theo Signal ID: từ ví dụ effect tới luồng RxJS có hủy

Giả sử UI chọn người dùng A rồi chọn B trước khi HTTP A hoàn tất. Có hai vấn đề riêng:

- **Tracking:** Signal `selectedId` có được đọc trong effect hoặc bridge hay không?
- **Concurrency:** Khi ID đổi, request A có bị hủy/không được chấp nhận nữa hay không?

Chỉ tracking đúng không tự đảm bảo hủy request cũ.

### 10.1. Cách dùng effect có cleanup rõ ràng

Ví dụ sau minh họa ngữ nghĩa cleanup của effect. Nó có thể phù hợp khi tích hợp một API imperative/Observable trong một owner nhỏ, nhưng với HTTP nhiều trạng thái, mẫu RxJS ở mục 10.2 thường khai báo rõ chính sách hơn.

```ts
import { HttpClient } from '@angular/common/http';
import { Component, Injectable, effect, inject, signal } from '@angular/core';
import { Observable } from 'rxjs';

type Profile = Readonly<{
  id: string;
  displayName: string;
}>;

type RemoteState =
  | Readonly<{ kind: 'idle' }>
  | Readonly<{ kind: 'loading'; id: string }>
  | Readonly<{ kind: 'ready'; id: string; profile: Profile }>
  | Readonly<{ kind: 'error'; id: string; message: string }>;

@Injectable({ providedIn: 'root' })
export class ProfileApi {
  private readonly http = inject(HttpClient);

  getById(id: string): Observable<Profile> {
    return this.http.get<Profile>(
      '/api/profiles/' + encodeURIComponent(id),
    );
  }
}

@Component({
  selector: 'app-profile-effect',
  standalone: true,
  template: '',
})
export class ProfileEffectComponent {
  private readonly api = inject(ProfileApi);

  readonly selectedId = signal<string | null>(null);
  readonly remote = signal<RemoteState>({ kind: 'idle' });

  constructor() {
    effect(onCleanup => {
      const id = this.selectedId();

      if (id === null) {
        this.remote.set({ kind: 'idle' });
        return;
      }

      this.remote.set({ kind: 'loading', id });

      const subscription = this.api.getById(id).subscribe({
        next: profile => {
          this.remote.set({ kind: 'ready', id, profile });
        },
        error: () => {
          this.remote.set({
            kind: 'error',
            id,
            message: 'Không tải được hồ sơ.',
          });
        },
      });

      onCleanup(() => subscription.unsubscribe());
    });
  }
}
```

Ở đây:

- `selectedId()` được đọc đồng bộ, nên effect theo dõi nó.
- `remote.set(...)` là thao tác ghi. Effect không đọc `remote()` nên không tạo dependency với remote và không phải vì ghi remote mà tự chạy lại.
- Khi `selectedId` thay đổi, lần chạy cũ được cleanup và subscription HTTP cũ được unsubscribe **khi effect được chạy lại**.
- Unsubscribe HTTP phía client thường hủy request còn chờ; không bảo đảm backend đã hoàn tác việc xử lý.
- State mang `id` để phản ánh ngữ cảnh tạo response. Nếu giao diện hiển thị thêm nhãn từ `selectedId()` bên ngoài state, hãy **kiểm tra `remote.id === selectedId()`** trước khi cho phép hiển thị dữ liệu ready; effect được lên lịch nên vẫn có thể có khoảng chuyển tiếp trước khi cleanup chạy.

Ví dụ cần cấu hình `provideHttpClient()` tại bootstrap và một backend có endpoint `/api/profiles/{id}`. Trong ứng dụng thật, hãy xác thực quyền truy cập và schema response ở ranh giới API.

**Cảnh báo:** Không tự ý thêm `this.remote()` vào effect để “kiểm tra loading” rồi lại `remote.set(...)` theo vòng lặp. Điều đó có thể thêm dependency ngoài ý muốn và tạo chu kỳ cập nhật. Khi nghiệp vụ phức tạp, nên đưa async orchestration sang pipeline RxJS hoặc một state owner rõ ràng.

### 10.2. Phương án thường rõ hơn: `toObservable` + `switchMap` + `toSignal`

`toObservable` kết nối **state Signal hiện tại** với pipeline RxJS. Khi lựa chọn ID thay đổi, `switchMap` unsubscribe HTTP cũ. `toSignal` giữ state cuối cùng cho template.

```ts
import { Component, inject, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';

@Component({
  selector: 'app-profile-stream',
  standalone: true,
  template: '',
})
export class ProfileStreamComponent {
  private readonly api = inject(ProfileApi);

  readonly selectedId = signal<string | null>(null);

  private readonly selectedId$ = toObservable(this.selectedId);

  readonly remote = toSignal(
    this.selectedId$.pipe(
      switchMap(id => {
        if (id === null) {
          return of<RemoteState>({ kind: 'idle' });
        }

        return this.api.getById(id).pipe(
          map((profile): RemoteState => ({
            kind: 'ready',
            id,
            profile,
          })),
          catchError(() => of<RemoteState>({
            kind: 'error',
            id,
            message: 'Không tải được hồ sơ.',
          })),
          startWith({ kind: 'loading', id } as RemoteState),
        );
      }),
    ),
    { initialValue: { kind: 'idle' } as RemoteState },
  );
}
```

`ProfileApi`, `RemoteState` đã được khai báo trong mục 10.1; ví dụ là **một phương án component khác**, không cần tạo cả hai component trong cùng trang.

Lợi ích:

1. `selectedId` lưu **ID hiện tại**, không cần tạo event giả để refresh.
2. `switchMap` thể hiện rõ “ID mới thay thế request cũ”.
3. `catchError` bên trong inner biến lỗi thành state để stream ngoài vẫn tiếp tục nhận ID mới.
4. `startWith` phát `loading(id)` cho mỗi lần tải.
5. `toSignal` subscribe và mặc định cleanup theo injection context khi component bị hủy.

**Giới hạn của `toObservable`:** Nó phát các trạng thái Signal được ổn định theo lịch Angular, không cam kết phát **mọi giá trị trung gian** khi có nhiều `set` đồng bộ liên tiếp. Đối với yêu cầu “chỉ cần ID mới nhất”, hành vi đó phù hợp. Đối với “mỗi click tạo một command không được mất”, cần event stream/queue riêng.

### 10.3. Đừng dùng `effect` cho mọi request chỉ vì đầu vào là Signal

Nếu chỉ muốn tính bộ lọc đồng bộ, dùng `computed`. Nếu HTTP phải theo ID với chính sách hủy, dùng luồng có `switchMap` hoặc API async state phù hợp. Nếu cần lắng nghe ngoại vi (như thư viện biểu đồ), dùng `effect` có cleanup.

Chọn theo **ngữ nghĩa dữ liệu và vòng đời**, không theo câu “đang dùng Signals nên mọi thứ phải nằm trong effect”.

## 11. Dynamic tracking không phải bảo đảm ghi nhận mọi event

Giả sử người dùng bấm “Xuất CSV” ba lần, và mỗi lần code gọi:

```ts
this.lastCommand.set('export');
```

Một `effect` đọc `lastCommand()` không trở thành hệ thống xử lý **đủ ba event**. Equality và cơ chế lên lịch có thể hợp nhất các thay đổi state; ngay cả khi payload mỗi lần khác nhau, effect không nhất thiết chạy một lần cho mỗi thay đổi trung gian trong cùng đợt đồng bộ hóa.

Nếu yêu cầu xử lý từng command, hãy phát event qua `Subject`, output event hoặc NgRx action:

```ts
import { Subject } from 'rxjs';

const exportRequests = new Subject<'csv' | 'json'>();

exportRequests.next('csv');
exportRequests.next('csv');
exportRequests.next('csv');
// Subscriber hiện hành nhận ba event; Subject không tự lưu lịch sử
// cho người đăng ký đến sau.
```

Từ đó chọn `concatMap`, `mergeMap`, `switchMap` hay `exhaustMap` theo chính sách thực thi. Nếu phải lưu đủ qua reload/restart, cần journal bền vững ở storage/backend, không chỉ `Subject` trong RAM.

**Liên hệ chủ đề:** Dynamic dependency tracking giải quyết **khi nào side effect nên phản ứng với state đang được đọc**. Nó không giải quyết bài toán **lưu đủ mọi lần phát sự kiện nghiệp vụ**.

## 12. Injection context và phạm vi của effect

Để tạo `effect`, code phải có injection context hoặc cung cấp `Injector` hợp lệ cho tùy chọn tạo effect. Constructor/field initializer của component hoặc service được Angular tạo thường là những nơi phù hợp.

```ts
import { Component, effect, inject, Injector, signal } from '@angular/core';

@Component({
  selector: 'app-settings-view',
  standalone: true,
  template: '',
})
export class SettingsViewComponent {
  private readonly injector = inject(Injector);
  readonly theme = signal<'light' | 'dark'>('light');

  startExternalSync(): void {
    // Phương thức có thể được gọi ngoài injection context hiện hành.
    effect(() => {
      console.log('theme:', this.theme());
    }, { injector: this.injector });
  }
}
```

Đây là ví dụ về cách truyền injector **khi cần tạo effect ngoài constructor**, không phải khuyến nghị gọi `startExternalSync()` nhiều lần. Mỗi lần gọi tạo **một effect mới**, có thể làm log/side effect trùng nhau. Hãy tạo effect một lần, hoặc giữ `EffectRef` và hủy phiên cũ khi mở phiên mới.

### 12.1. Component effect và root effect

Angular phân biệt effect được tạo trong phạm vi component/directive với effect ở môi trường root. Nói đơn giản:

| Phạm vi | Hành vi vòng đời quan trọng | Khi nên cân nhắc |
| --- | --- | --- |
| **Component effect** | Gắn với lifecycle/synchronization của component và được Angular hủy khi context tương ứng bị hủy. | Tích hợp UI imperative theo state của widget hiện tại. |
| **Root effect** | Được lên lịch độc lập hơn với vòng đời component, thường chạy như microtask và có vòng đời theo root injector. | Side effect cấp ứng dụng có owner rõ ràng. |

Không phụ thuộc vào giả định “effect luôn chạy ngay đồng bộ khi gọi `signal.set`”. Trong bài học và kiểm thử, cho Angular thực hiện chu kỳ đồng bộ hóa phù hợp trước khi quan sát kết quả.

Một service `providedIn: 'root'` có thể tồn tại lâu hơn mọi component dùng nó. Nếu tạo effect/timer trong root service, việc hủy một view **không tự dừng** tác vụ root. Tương tự, component-scoped service có vòng đời gần với host, nhưng vẫn phải dọn subscription bên ngoài và inner async đúng phạm vi.

### 12.2. Dynamic dependencies và vòng đời là hai vấn đề riêng

- Dynamic tracking quyết định **Signal nào khiến effect cần chạy lại**.
- Injection context quyết định **ai sở hữu effect và khi nào nó bị hủy**.
- `onCleanup` quyết định **tài nguyên của lần chạy trước được dọn thế nào**.
- Higher-order RxJS operator quyết định **yêu cầu bất đồng bộ nào còn hợp lệ**.

Một effect có dependency đúng nhưng được tạo quá nhiều lần vẫn có thể gây side effect trùng. Một effect chỉ có một instance nhưng subscribe HTTP mà không cleanup cũng có thể để request cũ tồn tại.

## 13. Khi effect cần đọc trạng thái ngoài Angular

Một trường hợp phù hợp là cập nhật thư viện biểu đồ chỉ khi panel đang mở:

```ts
effect(onCleanup => {
  const open = this.isPanelOpen();

  if (!open) {
    // Không đọc series khi đóng panel.
    return;
  }

  const series = this.selectedSeries();
  const chart = this.chartAdapter.mount(series);

  onCleanup(() => chart.destroy());
});
```

Ở trạng thái đóng, effect theo dõi `isPanelOpen`, **không theo dõi `selectedSeries`**. Đổi dữ liệu series khi panel đóng không tạo chart. Khi panel mở, effect đọc series hiện tại rồi mount chart. Khi series đổi trong lúc panel mở, cleanup destroy chart cũ trước khi mount chart mới.

Tùy thư viện, có thể tối ưu bằng cách giữ chart và chỉ gọi `chart.update(...)`, nhưng vẫn phải xác định ai destroy chart lúc đóng panel hoặc rời view. `onCleanup` không tự thay cho hợp đồng lifecycle của thư viện.

### 13.1. Bẫy với lời gọi helper có dependency ngầm

```ts
effect(() => {
  if (!this.isPanelOpen()) return;

  this.chartAdapter.refreshView();
});
```

Nếu `refreshView()` gọi một helper Angular và helper đó **đọc Signal `theme()`**, `theme` cũng có thể trở thành dependency dù không xuất hiện trong source code của effect. Điều này có thể là đúng nếu thay theme cần render lại chart; hoặc là dependency thừa nếu refreshView chỉ dùng theme để ghi telemetry.

Dùng `untracked` **chỉ quanh những lời gọi không nên tham gia tracking**, không bọc cả `refreshView` khi nó thực sự dùng theme để tính giao diện.

## 14. Kiểm thử dependency động bằng TestBed

Kiểm thử đúng phải xác nhận cả **thêm dependency** và **loại bỏ dependency**. Chỉ assert effect chạy khi một Signal thay đổi là chưa đủ: một effect đọc thừa Signal có thể vẫn qua test đơn giản nhưng chạy nhiều hơn dự định.

### 14.1. Component test: chuyển nhánh và kiểm tra log

```ts
import { Component, effect, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

@Component({
  selector: 'app-dynamic-effect-test',
  standalone: true,
  template: '',
})
class DynamicEffectTestComponent {
  readonly showDetails = signal(false);
  readonly selectedId = signal('A');
  readonly note = signal('alpha');

  readonly logs: string[] = [];

  constructor() {
    effect(() => {
      if (!this.showDetails()) {
        this.logs.push('hidden');
        return;
      }

      this.logs.push(
        this.selectedId() + ':' + this.note(),
      );
    });
  }
}

describe('effect dynamic dependencies', () => {
  it('thêm và bỏ dependency theo nhánh', () => {
    const fixture = TestBed.createComponent(DynamicEffectTestComponent);
    fixture.detectChanges(); // Chạy đồng bộ hóa component effect.

    const component = fixture.componentInstance;
    expect(component.logs).toEqual(['hidden']);

    component.selectedId.set('B');
    fixture.detectChanges();
    expect(component.logs).toEqual(['hidden']);
    // selectedId chưa được đọc ở nhánh hidden.

    component.showDetails.set(true);
    fixture.detectChanges();
    expect(component.logs).toEqual(['hidden', 'B:alpha']);

    component.note.set('beta');
    fixture.detectChanges();
    expect(component.logs).toEqual(['hidden', 'B:alpha', 'B:beta']);

    component.showDetails.set(false);
    fixture.detectChanges();
    expect(component.logs).toEqual([
      'hidden', 'B:alpha', 'B:beta', 'hidden',
    ]);

    component.note.set('gamma');
    fixture.detectChanges();
    expect(component.logs).toEqual([
      'hidden', 'B:alpha', 'B:beta', 'hidden',
    ]);

    fixture.destroy();
  });
});
```

Chú ý:

- `selectedId` không được theo dõi khi `showDetails=false`; thay ID không làm effect chạy lại.
- Khi bật chi tiết, effect dùng ID **B mới nhất** dù thay đổi trước đó không gây chạy lại.
- `note` được theo dõi khi ở nhánh chi tiết, rồi bị bỏ sau khi quay về nhánh ẩn.
- Test cho phép Angular thực hiện đồng bộ hóa sau **mỗi thao tác**; nếu gộp nhiều `set` rồi mới detectChanges một lần, không nên kỳ vọng một log cho từng giá trị trung gian.

### 14.2. Kiểm thử `untracked`

```ts
import { Component, effect, signal, untracked } from '@angular/core';
import { TestBed } from '@angular/core/testing';

@Component({
  standalone: true,
  template: '',
})
class UntrackedTestComponent {
  readonly id = signal('A');
  readonly diagnosticLabel = signal('start');
  readonly logs: string[] = [];

  constructor() {
    effect(() => {
      const id = this.id();
      const label = untracked(() => this.diagnosticLabel());
      this.logs.push(label + ':' + id);
    });
  }
}

it('đổi dữ liệu untracked không tự kích hoạt effect', () => {
  const fixture = TestBed.createComponent(UntrackedTestComponent);
  fixture.detectChanges();

  const component = fixture.componentInstance;
  expect(component.logs).toEqual(['start:A']);

  component.diagnosticLabel.set('next');
  fixture.detectChanges();
  expect(component.logs).toEqual(['start:A']);

  component.id.set('B');
  fixture.detectChanges();
  expect(component.logs).toEqual(['start:A', 'next:B']);

  fixture.destroy();
});
```

Test này kiểm tra chính xác đặc tính: dữ liệu `diagnosticLabel` vẫn được đọc mới **khi effect được kích hoạt bởi ID**, nhưng tự nó không làm effect chạy lại.

### 14.3. Kiểm thử `onCleanup` khi đổi dependency và destroy

```ts
import { Component, effect, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

@Component({
  standalone: true,
  template: '',
})
class CleanupTestComponent {
  readonly roomId = signal('A');

  readonly opened: string[] = [];
  readonly closed: string[] = [];

  constructor() {
    effect(onCleanup => {
      const id = this.roomId();
      this.opened.push(id);

      onCleanup(() => {
        this.closed.push(id);
      });
    });
  }
}

it('dọn lần chạy cũ trước khi dùng dependency mới', () => {
  const fixture = TestBed.createComponent(CleanupTestComponent);
  fixture.detectChanges();

  const component = fixture.componentInstance;
  expect(component.opened).toEqual(['A']);
  expect(component.closed).toEqual([]);

  component.roomId.set('B');
  fixture.detectChanges();

  expect(component.closed).toEqual(['A']);
  expect(component.opened).toEqual(['A', 'B']);

  fixture.destroy();
  expect(component.closed).toEqual(['A', 'B']);
});
```

Đây là fake cleanup không phụ thuộc timer thật. Với socket thật, có thể thay `closed.push(id)` bằng spy của `connection.close`; với RxJS HTTP có thể kiểm tra inner subscription hoặc `TestRequest.cancelled` trong `HttpTestingController`.

### 14.4. Kiểm thử lời gọi asynchronous không được track

Thay vì viết test chờ 500 ms ngoài đời, dùng một fake clock hoặc timer được điều khiển trong unit test, kiểm tra:

1. Khi effect chạy ở nhánh bật, chỉ **một** timer được tạo theo snapshot hiện hành.
2. Khi query đổi và effect đã chạy lại, timer của lần trước được cancel.
3. Khi component destroy, timer cuối bị hủy.
4. Nếu chỉ có `query()` được đọc trong callback timer bất đồng bộ, thay query **không tự tạo dependency** cho effect.
5. Không suy luận effect đã dọn xong chỉ từ việc trang không còn hiển thị: test tài nguyên thật hoặc teardown callback.

### 14.5. Ma trận test hành vi cần có

| Trường hợp | Điều phải kiểm chứng |
| --- | --- |
| Nhánh đang chạy không đọc Signal X | `X.set(...)` riêng lẻ không làm effect thực thi lại. |
| Chuyển sang nhánh đọc X | Effect lấy **giá trị hiện tại** của X và bắt đầu theo dõi X. |
| Chuyển ra khỏi nhánh đọc X | X không còn làm effect chạy lại. |
| Hàm con đồng bộ đọc Signal Y | Y trở thành dependency trừ khi được `untracked`. |
| `untracked(() => Z())` | Đổi Z không làm effect chạy; Z vẫn được đọc khi effect chạy vì lý do khác. |
| Một loạt `set` liên tiếp | Không assert hiệu ứng chạy đúng một lần cho từng `set`. |
| Callback chạy sau `await` hoặc `setTimeout` | Không coi lần đọc Signal bên trong callback đó là dependency của lần chạy effect trước. |
| Có timer/subscription khi effect chạy | `onCleanup` dọn tài nguyên cũ trước lần chạy mới và khi destroy. |
| Component bị hủy | Effect theo component không tiếp tục chạy sau destroy. |
| HTTP theo ID | Request cũ bị hủy hoặc bị loại khỏi state khi ID mới có hiệu lực. |
| Cần giữ mọi event | Dùng event stream/journal, không kiểm thử dựa trên số lần chạy `effect`. |

## 15. Lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Nghĩ effect theo dõi tất cả Signal xuất hiện trong source code | Dự đoán sai khi thay Signal thuộc nhánh không chạy. | Chỉ tính những Signal thực sự được đọc ở lần chạy gần nhất. |
| Đọc mọi Signal vào biến trước `if` | Effect chạy lại do cả dữ liệu của nhánh không hiển thị. | Đọc trong nhánh nếu nghiệp vụ chỉ cần nhánh đó. |
| Dùng `untracked` quanh dữ liệu chính | Effect không chạy lại khi dữ liệu cần thiết đổi. | Chỉ untrack dữ liệu phụ trợ không phải trigger. |
| Cho rằng hàm con gọi trong effect không ảnh hưởng dependency | Helper có thể đọc Signal và vô tình thêm phụ thuộc. | Kiểm tra các lần đọc thực, dùng `untracked` có chủ đích. |
| Đọc Signal chỉ sau `await` hoặc trong `setTimeout` | Đọc bất đồng bộ không được track theo effect trước. | Đọc đồng bộ rồi chụp snapshot, hoặc dùng RxJS điều phối. |
| Mỗi lần effect chạy tạo timer nhưng không cleanup | Nhiều timer cũ tiếp tục phát. | Đăng ký `onCleanup(() => clearTimeout(id))`. |
| Subscribe HTTP trong effect không dọn inner | Request cũ vẫn có thể ghi state sau khi ID đổi. | `onCleanup` unsubscribe hoặc `switchMap` trong RxJS. |
| Chỉ dùng `takeUntilDestroyed` khi cần dừng theo thay đổi ID | Chỉ cleanup lúc destroy; không xử lý thay đổi trong vòng đời component. | Hủy theo giá trị mới qua `switchMap` hoặc `onCleanup`. |
| Dùng effect để đồng bộ hai Signal thuần | Tạo state trùng lặp, nguy cơ chu kỳ và cập nhật trung gian. | `computed` cho dữ liệu dẫn xuất. |
| Tưởng mỗi `signal.set` kích hoạt effect ngay và chính xác một lần | Đếm sai event hoặc timing. | Effect được lên lịch; dùng event stream khi cần mọi lần phát. |
| Tạo effect mỗi lần click mà không giữ `EffectRef` | Tạo nhiều consumer/side effect trùng nhau. | Tạo một effect theo owner, hoặc destroy effect cũ. |
| Dùng root effect cho tài nguyên chỉ thuộc một widget | Side effect có thể sống lâu sau khi widget rời đi. | Tạo effect trong component-scoped owner hoặc explicit stop. |
| Cleanup request cũ dùng một cờ `loading=false` chung | Dễ làm sai trạng thái request đang hoạt động. | Union state có ID/request token và chính sách hủy rõ ràng. |
| Bỏ qua cleanup vì đã có Angular Signals | Signal state không tự thu hồi tài nguyên external do effect tạo. | `onCleanup`/DestroyRef/teardown của producer theo đúng phạm vi. |

## 16. Bài thực hành: bảng chi tiết theo chế độ

Một ứng dụng Angular có panel theo dõi đơn hàng. Người dùng có thể chuyển giữa hai mode:

- `summary`: cần `orderId` và `total`.
- `details`: cần `orderId`, `shipping` và `tax`.

Khi panel đang mở, ứng dụng còn tạo một chart/timer để hiển thị dự báo theo mode. Khi panel đóng, timer/chart phải dừng; khi người dùng đổi đơn hàng, mọi tác vụ bất đồng bộ của ID trước phải được hủy hoặc không được chấp nhận.

### 16.1. Dữ liệu giả định

| Thời điểm logic | Hành động | Giá trị sau cập nhật |
| --- | --- | --- |
| `t0` | Khởi tạo panel | `mode='summary'`, `orderId='A'`, `total=100`, `shipping=20`, `tax=10` |
| `t1` | Đổi phí vận chuyển | `shipping=25` |
| `t2` | Chuyển sang chi tiết | `mode='details'` |
| `t3` | Cập nhật tổng tiền | `total=110` |
| `t4` | Cập nhật thuế | `tax=12` |
| `t5` | Chọn đơn khác | `orderId='B'` |
| `t6` | Chuyển về tóm tắt | `mode='summary'` |
| `t7` | Đổi phí vận chuyển lần nữa | `shipping=30` |
| `t8` | Đóng panel | `open=false` |

Mỗi mốc đại diện cho **một bước có thể được Angular cho ổn định riêng**. Không suy ra số lần effect chạy theo từng thao tác nếu tất cả `set` được thực hiện đồng bộ trong cùng một turn mà chưa có synchronization.

### 16.2. Nhiệm vụ

1. Viết `effect` cập nhật chart theo mode nhưng **chỉ đọc những Signal cần cho nhánh đang chạy**.
2. Liệt kê dependency set ở `t0`, `t2` và `t6`. Với mỗi mốc `t1`, `t3`, `t4`, `t7`, dự đoán effect có cần chạy lại không.
3. Viết một `computed` trả nhãn hiển thị theo mode thay vì dùng effect ghi một Signal nhãn mới.
4. Thêm `open` vào effect. Nếu `open=false`, không đọc dữ liệu chart và dọn chart/timer của lần chạy trước bằng `onCleanup`.
5. Thêm một Signal `debugLabel` chỉ dùng để ghi log phụ trợ. Dùng `untracked` nếu việc đổi debugLabel **không nên** tự làm chart render lại; giải thích khi nào lựa chọn này sai.
6. Cho biết vì sao một `setTimeout(() => shipping())` không tự làm `shipping` trở thành dependency. Chuyển nó thành snapshot đồng bộ và cleanup timer.
7. Nếu `orderId` đổi từ A sang B trước khi HTTP A hoàn tất, xây luồng `toObservable(orderId)` + `switchMap` + `toSignal` hoặc dùng effect có cleanup để chỉ nhận dữ liệu của request hợp lệ.
8. Viết ít nhất bốn kiểm thử: phụ thuộc bị bỏ khỏi nhánh, phụ thuộc được thêm khi chuyển mode, cleanup theo lần chạy, cleanup khi component destroy.

### 16.3. Gợi ý tự đối chiếu

- Ở `t0`, effect tóm tắt có dependency với `mode`, `orderId` và `total`; nếu effect có đọc `open` thì bao gồm thêm `open`.
- `shipping=25` tại `t1` **không làm hiệu ứng tóm tắt chạy lại**.
- Đổi mode sang `details` tại `t2` làm effect đọc `shipping=25` và `tax=10`; từ đó `total` rời tập phụ thuộc.
- `total=110` tại `t3` không làm effect chi tiết chạy lại; `tax=12` tại `t4` có.
- Đổi `orderId='B'` tại `t5` làm effect chạy lại vì ID là dependency ở cả hai nhánh.
- Quay về `summary` tại `t6` làm effect đọc `total=110` và bỏ `shipping`, `tax` khỏi tập phụ thuộc; `shipping=30` tại `t7` không làm chạy lại.
- Khi `open=false` ở `t8`, effect nên dọn tài nguyên của lần chạy trước và không đọc các Signal chỉ liên quan chart đang đóng.

Nếu nghiệp vụ cần **lưu mọi lần bấm** “mở chi tiết” thay vì chỉ mode hiện tại, cần event stream/journal; một Signal `mode` và một `effect` không đủ để tái dựng số lần click.

## 17. Checklist review effect phụ thuộc động

- [ ] Đã xác định Signal nào được đọc trong **lần chạy effect hiện hành**, không chỉ Signal xuất hiện trong mã nguồn.
- [ ] Nhánh điều kiện/short-circuit không vô tình bỏ dependency cần thiết.
- [ ] Không đọc mọi Signal trước nhánh nếu không cần trigger từ mọi nguồn.
- [ ] Các hàm con đồng bộ có đọc Signal được xem xét trong dependency set.
- [ ] `untracked` chỉ dùng cho giá trị phụ trợ không nên kích hoạt effect.
- [ ] Nếu chỉ là dữ liệu dẫn xuất, dùng `computed` thay vì truyền state qua effect.
- [ ] Không dựa vào số lần effect chạy để đếm mọi sự kiện hoặc mọi lần `set`.
- [ ] Mọi tác vụ async phải có snapshot/hủy/teardown rõ ràng; đọc sau `await` không được giả định là dependency.
- [ ] `onCleanup` dọn tài nguyên trước lần chạy mới và khi effect bị hủy.
- [ ] Injection context/owner của effect phù hợp với vòng đời UI hoặc feature.
- [ ] Khi HTTP theo khóa, `switchMap`/request ID hoặc cleanup bảo vệ kết quả khỏi dữ liệu lỗi thời.
- [ ] Kiểm thử có cả nhánh thêm dependency, nhánh bỏ dependency và teardown.
- [ ] Khi cần event history hoặc audit, dùng event stream/journal phù hợp thay vì Signal trạng thái hiện hành.

**Ghi nhớ:** `effect` của Angular có **tập phụ thuộc động**: mỗi lần chạy, nó theo dõi **những Signal thực sự được đọc**, kể cả qua hàm con đồng bộ; các Signal không còn được đọc sẽ ra khỏi tập theo dõi. `untracked` bỏ tracking cho lần đọc phụ trợ, `onCleanup` dọn tài nguyên theo từng lần chạy, và `computed` là lựa chọn tốt hơn khi chỉ cần dữ liệu dẫn xuất. Hiểu rõ bốn công cụ này giúp Signals phối hợp chính xác với RxJS, HTTP và NgRx, tránh tính toán thừa, request lỗi thời và side effect tồn tại ngoài vòng đời mong muốn.
