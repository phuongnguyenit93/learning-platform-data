# Sử dụng untracked để tránh phụ thuộc vô tình

Một `effect` của Angular được viết để theo dõi **mã đơn hàng đang chọn**, nhưng trong callback bạn gọi thêm một dịch vụ ghi log. Dịch vụ đó đọc một Signal cấu hình như `debugEnabled()` hoặc `currentLocale()`. Kết quả bất ngờ: **chỉ cần đổi chế độ debug hay ngôn ngữ, effect theo dõi đơn hàng lại chạy**, dù mã đơn không đổi.

Đó là một ví dụ của **phụ thuộc vô tình** (*incidental dependency*). Angular ghi nhận những Signal được đọc trong ngữ cảnh reactive của `effect`, kể cả lần đọc nằm sâu trong một hàm helper mà callback gọi. Hàm **`untracked`** giúp đọc một giá trị hoặc chạy một đoạn code **mà không đăng ký các Signal được đọc trong đoạn đó thành dependency của reactive consumer hiện tại**.

Bài thuộc chương **Effect và side effect** của module `ANGULAR_REACTIVE_PROGRAMMING`. Trong hệ thống tổ chức trạng thái và luồng sự kiện bằng **Signals, RxJS và NgRx**, ta sẽ phân biệt dependency chủ đích với dependency vô tình, đặt `untracked` đúng phạm vi, tránh mất reactivity cần thiết, quản lý vòng đời side effect và kiểm thử hiệu ứng chỉ chạy lại khi những nguồn **thực sự liên quan** thay đổi.

**Mục tiêu học tập:** sau bài này, bạn có thể giải thích `effect` theo dõi Signal thế nào, dùng hai dạng `untracked`, chọn đúng tín hiệu cần theo dõi, bảo vệ các lệnh gọi service đọc Signal ngầm, và biết khi nào `computed`, `linkedSignal`, RxJS hoặc NgRx Effect phù hợp hơn một Angular `effect`.

## 1. Effect theo dõi những Signal nào?

Angular Signal là giá trị có thể được đọc bằng cách gọi hàm, ví dụ `userId()`. Trong khi callback `effect(() => { ... })` đang chạy, Angular ghi nhận các Signal được **đọc đồng bộ** trong ngữ cảnh theo dõi đó.

```text
                 effect(() => { ... })
                           |
                 đọc currentOrderId()
                           |
                    dependency có chủ đích
                           |
                   gọi logOrder(...)
                           |
           logOrder() đọc debugEnabled()
                           |
                  dependency vô tình
                           |
     Khi debugEnabled đổi, effect có thể chạy lại
```

Một `effect` không được chạy đồng bộ ngay tại mọi lệnh `signal.set(...)`. Angular **lên lịch** hiệu ứng và chạy chúng trong vòng xử lý phù hợp với ngữ cảnh; nhiều cập nhật liên tiếp có thể được hợp nhất. Vì vậy không nên suy luận “mỗi `set` = đúng một lần callback effect”.

### 1.1. Ví dụ ban đầu: một Signal phụ bị theo dõi ngoài ý muốn

Các ví dụ `effect` dưới đây đặt trong constructor/component hoặc một **Angular injection context**, vì `effect()` cần ngữ cảnh tạo phù hợp (hoặc một `Injector` được cung cấp tường minh).

```ts
import { Component, effect, signal } from '@angular/core';

@Component({
  selector: 'app-order-debug',
  standalone: true,
  template: `<p>Mã đơn: {{ orderId() }}</p>`
})
export class OrderDebugComponent {
  readonly orderId = signal('O-101');
  readonly debugEnabled = signal(false);
  readonly logs: string[] = [];

  constructor() {
    effect(() => {
      const id = this.orderId();
      const debugging = this.debugEnabled();

      this.logs.push(
        'Theo dõi ' + id + ', debug=' + debugging
      );
    });
  }
}
```

Trong callback có **hai lần đọc Signal**: `orderId()` và `debugEnabled()`. Cả hai đều là dependency. Đổi một trong hai có thể làm effect được chạy lại ở lần Angular xử lý effects tiếp theo.

Nếu yêu cầu là **ghi log khi mã đơn thay đổi**, còn `debugEnabled` chỉ là thông tin tham khảo tại thời điểm ghi log, thì việc theo dõi debug là **không đúng ý định**.

### 1.2. Cơ chế tracking đi theo lần đọc, không theo tên hàm

Không cần viết `debugEnabled()` trực tiếp trong thân callback để nó trở thành dependency. Nếu helper được gọi đồng bộ từ callback và đọc Signal:

```ts
function formatDiagnostic(
  id: string,
  debugEnabled: () => boolean
): string {
  return id + ' / debug=' + debugEnabled();
}

// Trong effect:
effect(() => {
  const id = this.orderId();
  this.logs.push(formatDiagnostic(id, this.debugEnabled));
});
```

thì `debugEnabled()` nằm trong `formatDiagnostic` vẫn được đọc trong ngữ cảnh tracking của effect. Điều này giúp cơ chế reactivity của Angular hoạt động qua các hàm helper, nhưng cũng là nguồn gây dependency vô tình.

**Phân biệt hai câu hỏi:**

- *Signal có bị đọc khi effect đang chạy không?* Nếu có, nó thường trở thành dependency.
- *Signal đó có nên khiến side effect chạy lại không?* Đây là quyết định nghiệp vụ của người viết code; Angular không tự hiểu ý định.

## 2. `untracked` giải quyết điều gì?

`untracked` được export từ `@angular/core`. Có hai cách dùng thông dụng:

```ts
import { untracked } from '@angular/core';

// Dạng 1: truyền hàm đọc Signal trực tiếp.
const current = untracked(this.debugEnabled);

// Dạng 2: truyền callback thực hiện nhiều lần đọc.
const snapshot = untracked(() => ({
  enabled: this.debugEnabled(),
  locale: this.locale()
}));
```

Trong ví dụ, giả sử `debugEnabled` và `locale` là Signal hợp lệ của class đang chứa đoạn code.

- Dạng `untracked(signalGetter)` gọi getter mà không đăng ký lần đọc đó vào dependency của consumer đang theo dõi.
- Dạng `untracked(() => { ... })` chạy callback và không ghi nhận các lần đọc Signal **trong phần thực thi đồng bộ của callback** vào dependency của consumer hiện tại.
- `untracked` **trả kết quả callback**, chứ không tạo một Signal mới.
- `untracked` không làm Signal ngừng hoạt động trên toàn ứng dụng.

Sửa ví dụ `orderId`:

```ts
import { Component, effect, signal, untracked } from '@angular/core';

@Component({
  selector: 'app-order-debug',
  standalone: true,
  template: `<p>{{ orderId() }}</p>`
})
export class OrderDebugComponent {
  readonly orderId = signal('O-101');
  readonly debugEnabled = signal(false);
  readonly logs: string[] = [];

  constructor() {
    effect(() => {
      const id = this.orderId(); // Dependency chủ đích.
      const debugging = untracked(this.debugEnabled);

      this.logs.push(
        'Theo dõi ' + id + ', debug=' + debugging
      );
    });
  }
}
```

Bây giờ chỉ **`orderId`** là dependency của effect này. Nếu `debugEnabled` đổi, callback **không được lên lịch lại chỉ vì lần đổi đó**. Nhưng khi `orderId` đổi và effect chạy lại, nó sẽ đọc **giá trị debug mới nhất tại thời điểm đó**.

### 2.1. Không gọi Signal trước khi truyền vào `untracked`

Hai cách sau **không tương đương**:

```ts
// ĐÚNG:
const debug1 = untracked(this.debugEnabled);

// ĐÚNG:
const debug2 = untracked(() => this.debugEnabled());

// SAI về mục tiêu tracking:
const debug3 = this.debugEnabled();
// Đọc đã diễn ra bên ngoài untracked, nên effect đã track.
// untracked(debug3) cũng không đúng hợp đồng callback của API.
```

Cần đưa **thao tác đọc** vào `untracked`, không đọc trước rồi mới cố gắng “xóa dependency”.

### 2.2. `untracked` không chặn thông báo Signal ở nơi khác

Nếu có một computed độc lập đọc `debugEnabled()`, nó **vẫn** theo dõi Signal đó:

```ts
import { computed, effect, signal, untracked } from '@angular/core';

const debugEnabled = signal(false);
const orderId = signal('O-101');

const debugLabel = computed(() =>
  debugEnabled() ? 'Bật debug' : 'Tắt debug'
);

// Trong Angular injection context:
effect(() => {
  const id = orderId();
  const debug = untracked(debugEnabled);
  console.log('Đơn:', id, debug);
});
```

Khi `debugEnabled` đổi:

- `debugLabel` có dependency trực tiếp, nên khi được đọc lại có thể tính kết quả mới.
- Effect minh họa ở trên không theo dõi `debugEnabled`, nên thay đổi ấy **không tự kích hoạt effect**.
- Các consumer khác đọc `debugEnabled` bình thường vẫn nhận reactivity của riêng họ.

**`untracked` chỉ tác động tới quan hệ dependency trong ngữ cảnh reactive đang xét.** Nó không đóng Signal, không hoàn tất một Observable và không hủy subscription.

## 3. Hai cách dùng quan trọng: đọc snapshot và cô lập helper

### 3.1. Đọc một snapshot phụ để ghi log

Giả sử mỗi khi thay đổi sản phẩm đang chọn, bạn ghi một bản ghi audit của giao diện kèm locale hiện tại. Đổi locale không cần ghi lại “đã chọn sản phẩm” một lần nữa.

```ts
import { Component, effect, signal, untracked } from '@angular/core';

@Component({
  selector: 'app-selection-audit',
  standalone: true,
  template: `<p>Đã chọn: {{ selectedId() }}</p>`
})
export class SelectionAuditComponent {
  readonly selectedId = signal('P01');
  readonly locale = signal('vi-VN');
  readonly audit: string[] = [];

  constructor() {
    effect(() => {
      const productId = this.selectedId();
      const language = untracked(this.locale);

      this.audit.push(
        'Chọn ' + productId + ' với locale ' + language
      );
    });
  }
}
```

Trong thiết kế này, **sự thay đổi lựa chọn** là điều kiện để ghi log. `locale` là metadata được lấy theo snapshot **vào lần effect thực sự chạy**. Nếu một thao tác đổi locale phải khiến giao diện hiển thị bản dịch mới, **không** dùng `untracked(locale)` trong phép dẫn xuất văn bản UI; locale lúc ấy là dependency thật.

### 3.2. Cô lập một hàm bên thứ ba đọc Signal ngầm

Khi gọi service khác, bạn không phải lúc nào cũng biết service đó đọc Signal nào. Ví dụ:

```ts
import { Injectable, signal } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class TelemetryService {
  readonly verbose = signal(false);
  readonly tenantLabel = signal('tenant-a');

  logOpenedOrder(orderId: string): void {
    // Những lần đọc Signal này là chi tiết nội bộ của telemetry.
    const mode = this.verbose() ? 'VERBOSE' : 'NORMAL';
    const tenant = this.tenantLabel();

    console.log(mode, tenant, 'opened', orderId);
  }
}
```

Nếu một component viết:

```ts
effect(() => {
  const id = this.orderId();
  this.telemetry.logOpenedOrder(id);
});
```

thì `verbose` và `tenantLabel` có thể trở thành dependency của effect, bởi vì service đọc chúng **đồng bộ trong lúc callback effect đang được theo dõi**. Đổi cờ log có thể tạo thêm một lần log mở đơn hàng sai ý nghĩa.

Cách phù hợp:

```ts
effect(() => {
  const id = this.orderId(); // Chủ đích theo dõi id.

  untracked(() => {
    this.telemetry.logOpenedOrder(id);
  });
});
```

Với cách này, các Signal mà `logOpenedOrder` đọc đồng bộ không được ghi nhận thành dependency của **effect gọi service**.

Điểm cốt lõi: **không cần biết đầy đủ chi tiết nội bộ của helper để tránh tracking vô tình**. Đây là lý do dạng callback `untracked(() => someService.doWork(...))` rất hữu ích khi tích hợp logger, analytics, SDK hoặc một thư viện có đọc Signal.

### 3.3. Chỉ bao phần cần cô lập

Mẫu nên dùng:

```ts
effect(() => {
  const orderId = this.orderId();
  const enabled = this.shouldTrackOrder();

  if (!enabled) return;

  untracked(() => this.telemetry.logOpenedOrder(orderId));
});
```

`orderId` và `shouldTrackOrder` được đọc **bên ngoài** `untracked` nên là dependency chủ đích. Các lần đọc Signal bên trong logger thì không.

Mẫu nguy hiểm:

```ts
effect(() => {
  untracked(() => {
    const orderId = this.orderId();
    this.telemetry.logOpenedOrder(orderId);
  });
});
```

Effect có thể không theo dõi **`orderId`**, trong khi chính việc đổi đơn hàng lẽ ra phải kích hoạt nó. Nếu không còn dependency chủ đích, effect có thể chỉ chạy lần đầu theo vòng đời của nó mà **không chạy lại khi mã đơn đổi**.

**Nguyên tắc:** phạm vi `untracked` **càng nhỏ càng dễ kiểm chứng**; đưa vào đó những lần đọc phụ trợ, không bọc cả callback effect như một “mẹo tối ưu”.

## 4. Phân biệt dependency chủ đích và vô tình

Một Signal được đọc không tự nói lên nó có phải dependency đúng hay không. Hãy dựa trên ý nghĩa nghiệp vụ.

| Signal hoặc dữ liệu | Ví dụ trong effect theo dõi đơn | Có nên track? | Vì sao? |
|---|---|---|---|
| `selectedOrderId()` | ID đơn hiện được chọn | **Có** | ID đổi thì cần chuyển nhiệm vụ theo dõi |
| `monitoringEnabled()` | Bật/tắt giám sát | **Có** | Flag đổi có thể phải bắt đầu/dừng side effect |
| `debugEnabled()` | Có ghi log chi tiết hay không | Tùy mục tiêu; thường **không** với sự kiện “đơn đã mở” | Đổi debug không nên giả lập mở đơn mới |
| `traceId()` | Metadata kèm một log | Thường **không** nếu chỉ là snapshot | Đổi traceId không tự tái chạy nghiệp vụ |
| `currentLocale()` | Locale để định dạng một log đã phát | Thường **không** với log sự kiện | Đổi locale không tạo sự kiện mở đơn |
| `currentLocale()` | Locale của text đang hiển thị trong UI | **Có** | Locale đổi phải làm văn bản tính lại |
| `paymentStatus()` | Điều kiện quyết định gửi lệnh tiếp | **Có** nếu nghiệp vụ thực sự phụ thuộc | Trạng thái đổi có ý nghĩa chức năng |
| `theme()` | Giá trị UI ảnh hưởng đến style của chart | **Có** nếu chart phải repaint khi theme đổi | Đây không phải metadata phụ |

**Không có danh sách Signal “luôn untracked”.** Cùng một Signal có thể là dependency phụ ở effect này nhưng là dependency bắt buộc ở computed khác.

### 4.1. Đặt câu hỏi trước mỗi lần đọc

1. Nếu Signal đó thay đổi **một mình**, side effect này có cần thực thi lại không?
2. Nếu không, việc đọc nó chỉ nhằm cung cấp **snapshot** cho lần thực thi vì một dependency khác?
3. Nếu một helper đọc thêm Signal trong tương lai, effect có nên thay đổi behavior theo helper không?
4. Nếu có một lần thực thi bất đồng bộ đang chạy, việc effect chạy lại có tạo request trùng, ghi log trùng hay công việc tốn kém không?

Nếu câu 1 là “không”, `untracked` là công cụ đáng cân nhắc. Nếu câu 1 là “có”, **không nên che lần đọc**.

## 5. Dynamic dependency và `untracked` khác nhau như thế nào?

Angular effect theo dõi các Signal được đọc trong **lần chạy gần nhất** của callback. Dependency có thể thêm/bỏ theo nhánh điều kiện.

```ts
import { effect, signal } from '@angular/core';

const showDetails = signal(false);
const details = signal('Thông tin chi tiết');

// Bên trong Angular injection context:
effect(() => {
  if (!showDetails()) {
    console.log('Đã thu gọn');
    return;
  }

  console.log('Chi tiết:', details());
});
```

Khi `showDetails=false`, callback **không đọc** `details()` nên việc đổi details không tự chạy lại effect đó. Khi `showDetails=true`, lần chạy có đọc details và dependency được thêm.

Đây là **tracking động theo nhánh**. Không cần `untracked` để đạt hành vi đó.

### 5.1. Dùng `untracked` khi vẫn muốn đọc nhưng không theo dõi

Một tình huống khác: effect luôn cần log ID đang chọn và muốn thêm một thông tin chẩn đoán, nhưng không muốn chẩn đoán điều khiển lịch thực thi:

```ts
effect(() => {
  const id = this.selectedOrderId(); // Dependency chính.

  const debugText = untracked(() => {
    return this.showDetails()
      ? this.detailSummary()
      : 'Ẩn chi tiết';
  });

  console.log('Đơn', id, debugText);
});
```

Bất kể nhánh trong `untracked` đọc Signal nào, các lần đọc đó không trở thành dependency của effect hiện tại. Nếu `showDetails` đổi mà ID giữ nguyên, effect sẽ **không tự chạy lại** để log text mới.

### 5.2. Chỉ không đọc khác với đọc untracked

| Trường hợp | Giá trị có được đọc không? | Có là dependency của effect không? |
|---|---|---|
| Callback không đi vào nhánh chứa `details()` | Không | Không |
| Nhánh được thực thi và gọi `details()` trực tiếp | Có | Có |
| Nhánh được thực thi và gọi `untracked(details)` | Có | Không |
| `untracked(() => helper())`, helper đọc Signal đồng bộ | Có, trong helper | Không đối với effect bao ngoài |
| Signal được đọc trước khi bắt đầu `untracked` | Có | **Có**; không thể “xóa” tracking đã xảy ra |

Vì vậy không nên dùng `untracked` như cách sửa mọi callback “chạy nhiều lần”. Trước tiên hãy kiểm tra các nhánh điều kiện, số lượt đọc Signal và mục tiêu thật sự của effect.

## 6. `untracked` không tắt side effect, Signal updates hay change detection

Một bẫy là hiểu “untracked” thành “không có tác dụng phụ” hoặc “không kích hoạt reactive update”. Điều đó **sai**.

```ts
import { effect, signal, untracked } from '@angular/core';

const source = signal(1);
const output = signal(0);

// Chỉ là ví dụ minh họa điều KHÔNG nên dùng để truyền state.
effect(() => {
  const next = source() * 2;

  untracked(() => {
    output.set(next);
  });
});
```

Lệnh `output.set(next)` **vẫn ghi Signal** và có thể thông báo các consumer khác như bình thường. `untracked` chỉ chặn việc **đọc Signal bên trong đoạn bọc** trở thành dependency của effect hiện tại; nó không biến `set` thành silent write hay ngăn feedback loop.

Ví dụ trên còn là mẫu thiết kế không nên ưu tiên: `output` là giá trị dẫn xuất trực tiếp, vì vậy dùng **`computed(() => source() * 2)`** sẽ rõ ràng và tránh state kép cần đồng bộ.

### 6.1. Nếu muốn tránh một vòng lặp, tìm đúng nguyên nhân

Giả sử effect A đọc `source` và ghi `target`, effect B đọc `target` rồi ghi `source`. Bọc một nhánh bằng `untracked` **không tự bảo đảm không còn vòng lặp**: những lần ghi vẫn có thể đánh thức các consumer khác.

Chiến lược tốt hơn:

- Dùng `computed` cho quan hệ state dẫn xuất thuần.
- Đưa thay đổi nghiệp vụ vào **event handler** hoặc reducer có quyền sở hữu state rõ.
- Dùng equality/guard idempotent khi thực sự phải đồng bộ với hệ thống bên ngoài.
- Khi có kết nối bất đồng bộ, bảo đảm teardown, cancellation và kiểm soát phản hồi cũ.

### 6.2. `untracked` không làm các Promise tự hủy

```ts
effect(() => {
  const id = this.currentId();

  untracked(() => {
    this.sdk.startAsyncWork(id);
  });
});
```

Đoạn trên ngăn **các lần đọc Signal đồng bộ trong `startAsyncWork`** bị track, nhưng **không ngăn SDK bắt đầu Promise/tác vụ**, không hủy tác vụ khi ID đổi và không tự bảo vệ khỏi response đến muộn.

Nếu source đổi trong khi tác vụ trước đang chạy, cần chính sách thực sự: cleanup, `AbortController`, RxJS `switchMap`, request ID hoặc cơ chế hủy nghiệp vụ phía server. **`untracked` không phải toán tử concurrency**.

## 7. Angular `effect` có vòng đời và lịch thực thi riêng

`effect` được tạo trong Angular injection context, thường ở constructor component/service hoặc với `Injector` được truyền tường minh. Nó được Angular lên lịch theo hệ thống reactive và vòng đời liên quan.

```ts
import {
  Component, DestroyRef, effect, inject, signal
} from '@angular/core';

@Component({
  selector: 'app-effect-lifecycle',
  standalone: true,
  template: `<p>{{ orderId() }}</p>`
})
export class EffectLifecycleComponent {
  private readonly destroyRef = inject(DestroyRef);
  readonly orderId = signal('O-101');

  constructor() {
    effect(() => {
      console.log('Đơn đang chọn:', this.orderId());
    });
  }
}
```

Effect tạo trong ngữ cảnh component được dọn cùng vòng đời component theo thiết lập mặc định. Đừng tạo effect mới mỗi lần click chỉ để đọc Signal; một effect theo đúng dependency thường đủ.

### 7.1. Đừng giả định effect chạy đồng bộ sau `set`

```ts
this.orderId.set('O-102');
// Không được mặc định callback effect đã chạy xong ngay tại đây.
```

Angular sẽ lên lịch/chạy effect theo cơ chế tương ứng. Để kiểm thử, dùng công cụ `TestBed`/fixture thích hợp, không chỉ tăng Signal rồi lập tức đếm số callback mà chưa cho Angular xử lý effect.

Nếu yêu cầu cần tính **một giá trị đồng bộ ngay tại vị trí gọi**, dùng `computed` hoặc hàm thuần. Nếu yêu cầu là phản ứng với **một click cụ thể**, xử lý trong handler có thể rõ hơn effect quan sát một trạng thái đã thay đổi.

### 7.2. Cleanup cho side effect có tài nguyên

Callback `effect` có thể nhận tham số `onCleanup`. Khi effect cần chạy lại hoặc bị hủy, cleanup được gọi để dọn lần thực thi trước.

```ts
import { Component, effect, inject, signal } from '@angular/core';
import { LiveFeedGateway } from './live-feed.gateway';

@Component({
  selector: 'app-live-feed',
  standalone: true,
  template: `<p>Feed: {{ feedId() }}</p>`
})
export class LiveFeedComponent {
  private readonly gateway = inject(LiveFeedGateway);
  readonly feedId = signal('feed-a');

  constructor() {
    effect(onCleanup => {
      const id = this.feedId();

      // connect(id, handler) là API giả định của SDK;
      // trả một hàm dừng connection cho lần kết nối này.
      const stop = this.gateway.connect(id, event => {
        console.log('Feed event:', event);
      });

      onCleanup(() => stop());
    });
  }
}
```

Nếu `feedId` đổi, Angular dọn kết nối cũ trước khi tạo kết nối cho ID mới khi effect chạy lại. Khi component bị destroy, cleanup dọn kết nối đang giữ.

**`untracked` không thay thế `onCleanup`.** Nếu `gateway.connect(...)` có đọc Signal phụ chỉ để log, có thể bọc **riêng việc gọi connect** bằng `untracked(() => ...)`, nhưng vẫn phải đăng ký cleanup của connection.

Đối với HTTP, thường đơn giản hơn khi quản lý concurrency bằng **Observable + `switchMap`** thay vì viết side effect subscribe trong `effect`; phần dưới sẽ minh họa ranh giới này.

## 8. Ví dụ Angular thực tế: effect theo ID, logger đọc Signal ngầm

Giả sử màn hình chi tiết đơn hàng cần ghi sự kiện analytics **mỗi khi ID đơn được chọn thay đổi**. Dịch vụ analytics có thể đổi cấu hình debug hoặc tenant context, nhưng các thay đổi đó **không có nghĩa người dùng vừa mở lại đơn**.

### 8.1. Service ghi analytics

```ts
import { Injectable, signal } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class OrderTelemetryService {
  readonly verbose = signal(false);
  readonly diagnosticRegion = signal('apac');

  logViewed(orderId: string): void {
    const verbosity = this.verbose() ? 'detail' : 'brief';
    const region = this.diagnosticRegion();

    // Ví dụ ghi log; ứng dụng thật có thể gửi analytics
    // với chính sách batch/idempotency tương ứng.
    console.log('view', orderId, verbosity, region);
  }
}
```

### 8.2. Component dùng `effect` với `untracked`

```ts
import {
  ChangeDetectionStrategy, Component, effect,
  inject, input, untracked
} from '@angular/core';
import { OrderTelemetryService } from './order-telemetry.service';

@Component({
  selector: 'app-order-detail',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<h2>Đơn {{ orderId() }}</h2>`
})
export class OrderDetailComponent {
  private readonly telemetry = inject(OrderTelemetryService);

  // Signal Input: có thể thay đổi khi parent đổi ID.
  readonly orderId = input.required<string>();

  constructor() {
    effect(() => {
      const id = this.orderId();  // Dependency chủ đích.

      untracked(() => {
        this.telemetry.logViewed(id);
      });
    });
  }
}
```

**Diễn biến:**

1. Parent đưa ID `O-101`: effect đọc `orderId()` và ghi một log khi được Angular chạy.
2. `telemetry.verbose.set(true)`: **không tạo thêm log xem đơn** chỉ vì cờ verbose thay đổi.
3. `telemetry.diagnosticRegion.set('eu')`: cũng không tự tạo log.
4. Parent đổi ID thành `O-102`: effect chạy lại do ID thay đổi; logger đọc snapshot cấu hình mới vào thời điểm ghi log.

Nếu bỏ `untracked` quanh `logViewed`, `verbose` và `diagnosticRegion` bị đọc đồng bộ trong callback effect, vì thế có thể trở thành dependency vô tình.

### 8.3. Những giới hạn cần biết

- Một Signal Input đổi **giá trị thực sự** mới có ý nghĩa tạo lần ghi event mới. Nếu cần ghi **mọi lần click xem lại cùng ID**, hãy xử lý một **event riêng**, không dựa vào thay đổi state Signal.
- Analytics từ effect có thể chạy theo lịch/nhóm cập nhật của Angular, không bảo đảm đúng một lần cho mọi `set` trong cùng tick. Với event cần ghi chính xác từng lần, bắt tại handler/event bus.
- Khi dùng SSR/hydration, một effect ghi analytics có thể chạy ở ngữ cảnh không mong muốn; cần chính sách nền tảng/browser và chống ghi đúp nếu sản phẩm yêu cầu. `untracked` **không** tự giải quyết SSR hay duplicate analytics.
- Đổi tenant thực sự có thể làm **quyền xem đơn thay đổi**. Nếu tenant là điều kiện nghiệp vụ cho truy cập/giám sát, phải track hoặc dùng khóa dữ liệu phù hợp; không được dùng `untracked` che thay đổi cần xử lý.

## 9. Sự khác biệt giữa `computed` và `effect` khi dùng `untracked`

`untracked` có thể được gọi cả trong `computed` và `effect`, nhưng mục đích và hệ quả khác nhau.

### 9.1. `computed` là giá trị dẫn xuất thuần và lazy

```ts
import { computed, signal, untracked } from '@angular/core';

const basePrice = signal(100);
const debugSuffix = signal('v1');

const label = computed(() => {
  const price = basePrice();
  const suffix = untracked(debugSuffix);

  return price + ' / ' + suffix;
});

console.log(label()); // '100 / v1'

debugSuffix.set('v2');
console.log(label()); // Có thể vẫn là '100 / v1'.

basePrice.set(200);
console.log(label()); // '200 / v2'
```

Computed ở trên **không track `debugSuffix`**. Vì computed lazy và có cache, chỉ đổi suffix sẽ không khiến nó tính lại. Khi basePrice đổi và computed được đọc, suffix mới được dùng.

Đây có thể là chủ đích đối với **ghi chú chẩn đoán phụ**, nhưng sẽ là **bug UI** nếu suffix là ngôn ngữ hiển thị, đơn vị tiền tệ, quyền truy cập hoặc dữ liệu người dùng phải luôn được cập nhật.

**Cảnh báo:** `untracked` không bảo đảm kết quả không bao giờ được tính lại; khi dependency chính đổi, computed vẫn có thể đọc snapshot suffix mới.

### 9.2. `effect` dành cho side effect, không phải chuyển state thuần

Một anti-pattern:

```ts
const price = signal(100);
const quantity = signal(2);
const total = signal(0);

// Không nên dùng effect để sao chép giá trị dẫn xuất thuần:
effect(() => {
  total.set(price() * quantity());
});
```

Nên viết:

```ts
const total = computed(() => price() * quantity());
```

`computed` có tính lazy, memoization và không cần duy trì một Signal dư thừa. `effect` nên dành cho giao tiếp với hệ thống bên ngoài reactive graph, ví dụ logging, SDK, DOM imperative, hoặc tài nguyên cần cleanup.

### 9.3. `linkedSignal` khi giá trị có thể override

Nếu selection lấy mặc định từ danh sách nhưng người dùng được đổi trực tiếp, dùng `linkedSignal` thay vì một effect đồng bộ hai Signal:

```ts
import { linkedSignal, signal } from '@angular/core';

const options = signal(['standard', 'express']);
const selected = linkedSignal(() => options()[0] ?? null);

selected.set('express');
options.set(['pickup', 'courier']);

// Khi nguồn thay đổi, linked value có thể reset theo policy.
console.log(selected()); // 'pickup'
```

`untracked` không giúp giải quyết bài toán **giữ/reset giá trị được override**; đó là trách nhiệm của `linkedSignal` hoặc mô hình state rõ ràng.

## 10. Phối hợp RxJS: đừng dùng `untracked` thay `switchMap`

Một tình huống thường gặp: user chọn `productId`, UI cần tải sản phẩm từ server. `computed` và `untracked` không phải công cụ thực hiện hoặc hủy HTTP request.

```text
Event query / route param
        |
    RxJS Observable
        |
  switchMap(productId)
   ├── subscribe HTTP mới
   └── unsubscribe HTTP cũ khi ID thay đổi
        |
  map / catchError -> ViewState
        |
      toSignal
        |
   computed -> văn bản UI dẫn xuất
        |
   effect -> side effect có kiểm soát, ví dụ analytics
                 |
        untracked(helper đọc Signal phụ)
```

### 10.1. Angular component mẫu: tải dữ liệu và ghi telemetry khi thành công

```ts
import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy, Component, computed, effect,
  inject, untracked
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute } from '@angular/router';
import {
  catchError, distinctUntilChanged, map, of,
  startWith, switchMap
} from 'rxjs';
import { OrderTelemetryService } from './order-telemetry.service';

interface Order {
  id: string;
  total: number;
  status: 'PENDING' | 'CONFIRMED';
}

type OrderViewState =
  | { kind: 'idle' }
  | { kind: 'loading'; id: string }
  | { kind: 'ready'; id: string; order: Order }
  | { kind: 'error'; id: string; message: string };

@Component({
  selector: 'app-order-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p>{{ summary() }}</p>
  `
})
export class OrderPageComponent {
  private readonly http = inject(HttpClient);
  private readonly route = inject(ActivatedRoute);
  private readonly telemetry = inject(OrderTelemetryService);

  private readonly state$ = this.route.paramMap.pipe(
    map(params => params.get('orderId')),
    distinctUntilChanged(),
    switchMap(id =>
      id === null
        ? of({ kind: 'idle' } as const)
        : this.http.get<Order>(
            '/api/orders/' + encodeURIComponent(id)
          ).pipe(
            map(order => ({
              kind: 'ready' as const, id, order
            })),
            catchError(() =>
              of({
                kind: 'error' as const, id,
                message: 'Không tải được đơn'
              })
            ),
            startWith({ kind: 'loading' as const, id })
          )
    )
  );

  readonly state = toSignal(this.state$, {
    initialValue: { kind: 'idle' } as const
  });

  readonly summary = computed(() => {
    const state = this.state();
    switch (state.kind) {
      case 'idle': return 'Chọn đơn hàng';
      case 'loading': return 'Đang tải đơn ' + state.id;
      case 'error': return state.message;
      case 'ready':
        return 'Đơn ' + state.order.id +
          ', tổng ' + state.order.total;
    }
  });

  constructor() {
    effect(() => {
      const state = this.state();

      if (state.kind !== 'ready') return;

      const id = state.order.id;
      untracked(() => this.telemetry.logViewed(id));
    });
  }
}
```

Giả định Angular đã cấu hình `provideHttpClient()`, route có param `orderId` và API trả về `Order` tương ứng.

**Vai trò của từng phần:**

1. `route.paramMap` là nguồn sự kiện ID thay đổi.
2. `switchMap` unsubscribe HTTP cũ khi ID mới đến, tránh response của ID cũ ghi đè trạng thái mới trong cùng pipeline.
3. `catchError` **bên trong** inner để một lần API lỗi không làm chết luồng route.
4. `toSignal` subscribe ngay và dọn theo vòng đời component theo mặc định.
5. `summary` là `computed` thuần; không phát HTTP hay ghi log.
6. `effect` có dependency **`state()`** và chỉ thực hiện side effect ở nhánh `ready`.
7. `untracked` bảo vệ khỏi những Signal cấu hình mà `telemetry.logViewed` đọc ngầm.

**Điểm cần cân nhắc:** vì effect track **toàn state Signal**, nếu cùng một đơn được refresh và state chuyển sang một object `ready` mới, telemetry có thể ghi log lần nữa. Nếu yêu cầu là “ghi một lần khi ID được chọn”, hãy theo dõi **ID được chọn** như ví dụ phần 8 hoặc thiết kế dedup theo event/ID phù hợp; `untracked` không tự chống lặp do dependency **chủ đích** được cập nhật.

### 10.2. Đừng bọc tất cả `state()` bằng `untracked`

Sai mục tiêu:

```ts
effect(() => {
  const state = untracked(this.state);

  if (state.kind === 'ready') {
    this.telemetry.logViewed(state.order.id);
  }
});
```

Effect không track `state`; nếu không có dependency nào khác, nó không tự chạy lại khi HTTP chuyển sang `ready`. Việc xử lý dữ liệu bất đồng bộ cần dựa trên **Signal/Observable thực sự được theo dõi**.

### 10.3. RxJS `tap` và Angular `effect` không giống nhau

```ts
const result$ = source$.pipe(
  tap(value => console.log('stream next:', value))
);
```

`tap` là một **toán tử RxJS**: callback chạy theo emission khi Observable được subscribe. Angular `effect` chạy theo **Signal dependency graph và lịch effect của Angular**. `untracked` là API kiểm soát Signal tracking trong ngữ cảnh reactive, **không** phải toán tử RxJS để bỏ emission.

Nếu một `tap` không chạy trong reactive consumer Angular, việc gọi `untracked` quanh nó thường không thêm lợi ích gì. Nếu một Angular effect gọi helper có nội bộ dùng RxJS/Signal đồng bộ, cần kiểm tra đúng lần đọc Signal thực tế nằm ở đâu.

## 11. NgRx Effect và Angular Signal effect: tránh nhầm tên

Cả Angular và NgRx đều có khái niệm “effect”, nhưng trách nhiệm khác nhau:

| Cơ chế | Tác nhân kích hoạt | Đầu ra chính | `untracked` có phải công cụ chính? |
|---|---|---|---|
| Angular `effect(() => ...)` | Signal dependency được đọc và thay đổi | Side effect trong reactive graph Angular | **Có**, khi cần tránh đọc Signal phụ trở thành dependency |
| NgRx `createEffect(() => actions$.pipe(...))` | Action phát qua `Actions` | Action kết quả, gọi HTTP theo pipeline RxJS | **Không**; concurrency/cleanup thuộc RxJS operator và Effect lifecycle |
| RxJS `tap` | Observable phát `next` khi được subscribe | Side effect theo emission, không tự transform | Không tự động cần `untracked` |
| Angular `computed` | Consumer đọc giá trị sau dependency đổi | Signal dẫn xuất thuần | Chỉ dùng `untracked` nếu thật sự muốn bỏ dependency của một lần đọc |

Một NgRx Effect xử lý tải dữ liệu:

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { createAction, props } from '@ngrx/store';
import {
  catchError, map, of, switchMap
} from 'rxjs';

interface Profile {
  id: string;
  displayName: string;
}

export const profileRequested = createAction(
  '[Profile] Requested',
  props<{ id: string }>()
);

export const profileReceived = createAction(
  '[Profile API] Received',
  props<{ profile: Profile }>()
);

export const profileFailed = createAction(
  '[Profile API] Failed'
);

@Injectable()
export class ProfileEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(profileRequested),
      switchMap(({ id }) =>
        this.http.get<Profile>(
          '/api/profiles/' + encodeURIComponent(id)
        ).pipe(
          map(profile => profileReceived({ profile })),
          catchError(() => of(profileFailed()))
        )
      )
    )
  );
}
```

Ở đây `switchMap` quản lý yêu cầu cũ, `catchError` giữ Effect còn nhận action về sau. Thêm `untracked` vào `switchMap` không giải quyết vấn đề nghiệp vụ hoặc subscription, vì callback RxJS này **không mặc định là một Angular Signal effect đang ghi dependency**.

Khi component đọc Store bằng `store.selectSignal(selector)` rồi tạo Angular `effect` để gọi SDK, quy tắc tracking Angular lại áp dụng:

```ts
// Trong component có store và telemetry đã inject:
readonly selectedId = this.store.selectSignal(selectSelectedId);

constructor() {
  effect(() => {
    const id = this.selectedId();
    if (id === null) return;

    untracked(() => this.telemetry.logViewed(id));
  });
}
```

NgRx Store/selector giữ state đúng phạm vi; Angular `effect` làm việc với Signal từ selector. Các Signal cấu hình bên trong telemetry không cần trở thành dependency của effect theo selectedId.

## 12. Kết hợp `untracked` với cleanup và các API bất đồng bộ

### 12.1. Cleanup là vấn đề khác tracking

Một Effect có thể mở subscription hoặc kết nối SDK. Nếu dependency thay đổi, nó cần dọn việc cũ trước khi bắt đầu việc mới:

```ts
effect(onCleanup => {
  const channelId = this.channelId();

  const stop = untracked(() =>
    this.chatSdk.subscribeChannel(channelId, event => {
      console.log('Có tin:', event);
    })
  );

  onCleanup(() => stop());
});
```

Ở đây:

- `channelId()` là dependency **chủ đích**.
- `untracked` chỉ ngăn các Signal đọc đồng bộ **bên trong `subscribeChannel`** vô tình điều khiển effect.
- `onCleanup` dừng kết nối của lần chạy trước.
- Không nhầm việc ngăn tracking với việc đóng kết nối.

Đoạn này minh họa API giả định `chatSdk.subscribeChannel` trả một hàm teardown. Trong ứng dụng thực, phải xác định hợp đồng SDK, trạng thái reconnect, sự kiện callback và quyền sở hữu của kết nối.

### 12.2. `untracked` không duy trì ngữ cảnh tracking qua `await`

Đọc Signal trong `Promise.then(...)`, `setTimeout(...)` hoặc sau `await` xảy ra **ngoài phần chạy đồng bộ ban đầu của callback effect**; không nên dùng `untracked` như công cụ “bảo vệ toàn bộ async chain” hoặc kỳ vọng Angular tự track các lần đọc xảy ra rất lâu sau.

```ts
// Pseudocode: không phải cách triển khai HTTP khuyến khích.
effect(() => {
  const id = this.currentId(); // Đọc đồng bộ, được track.

  Promise.resolve().then(() => {
    // Đây là callback bất đồng bộ, không có cùng ngữ cảnh
    // tracking đồng bộ của effect ban đầu.
    console.log('ID lúc log:', this.currentId());
  });
});
```

Nếu ID thay đổi giữa lúc effect lập lịch Promise và lúc callback chạy, lần đọc sau có thể thấy ID khác. Trong code có ý nghĩa nghiệp vụ, nên chụp ID vào biến `id` và truyền theo nhiệm vụ, hoặc thiết kế RxJS `switchMap`/cancellation rõ ràng.

### 12.3. Side effect không bảo đảm “exactly once”

Một hiệu ứng UI có thể chạy lại khi dependency thay đổi hoặc khi vòng đời được tạo mới. `untracked` giúp loại dependency không liên quan, nhưng **không bảo đảm chính xác một lần** cho một lệnh quan trọng.

Đối với thanh toán, đặt hàng, phát voucher hoặc thao tác không thể lặp:

- Bắt đầu từ **sự kiện chủ động** (click/command/action có ID), không chỉ từ một effect quan sát state boolean.
- Dùng backend idempotency key và trạng thái giao dịch có thẩm quyền.
- Xử lý retry/cancel/tải lại trang đúng contract.
- Không giả định unsubscribe hoặc chuyển route sẽ rollback command đã gửi.

`untracked` là công cụ thiết kế dependency graph, không phải khóa giao dịch hay cơ chế đồng bộ phân tán.

## 13. Những lỗi dùng `untracked` thường gặp

| Cách viết hoặc cách nghĩ | Vấn đề | Cách sửa |
|---|---|---|
| Đọc `debugEnabled()` trong helper của effect, không để ý | Debug thay đổi cũng làm effect chạy lại | Bọc helper bằng `untracked(() => helper(...))` nếu debug là metadata phụ |
| `untracked(() => cả callback effect)` | Che cả dependency chủ đích | Chỉ bọc lần đọc/side effect phụ, để nguồn chính được track |
| Gọi `untracked(signal())` | Signal đã bị đọc **trước** lúc untracked nhận đối số; API cũng cần callback | `untracked(signal)` hoặc `untracked(() => signal())` |
| Dùng `untracked(locale)` trong computed dựng text UI phải đổi ngôn ngữ | Locale đổi nhưng text có thể stale | Đọc `locale()` bình thường nếu nó là dependency bắt buộc |
| Dùng `untracked` để tránh effect loop nhưng vẫn ghi Signal khác liên tục | Signal writes vẫn thông báo consumer, vòng lặp có thể tồn tại | `computed`/linkedSignal, guard idempotent, kiến trúc event/state đúng |
| Dùng `untracked` quanh HTTP rồi nghĩ request không bị lặp/hủy | Không có chính sách concurrency/teardown | RxJS `switchMap`, cancellation, request ID |
| Cho rằng `effect` phải chạy ngay sau `set` | Angular lên lịch effect | Test qua fixture/flush phù hợp và không phụ thuộc chạy đồng bộ |
| Đặt logging SDK trong effect nhưng quên dọn subscription SDK | Leak kết nối hoặc callback | `onCleanup`, DestroyRef hoặc owner service |
| Truyền Signal đã chụp ra ngoài callback rồi nghĩ nó được track | Không có lần đọc bên trong tracking callback | Đọc Signal trong effect, trừ các lần đọc cố ý untracked |
| Mỗi lần `set` phải gửi một analytics event | Signal là giá trị hiện tại; effect có thể coalesce | Dùng event/action stream nếu từng lần xảy ra cần được giữ |
| Coi Angular `effect` và NgRx `createEffect` như nhau | Khác nguồn kích hoạt và lifecycle | Angular Signal graph vs NgRx action/RxJS operators |
| Dùng `untracked` để “sửa” SSR hoặc duplicate analytics | Không kiểm soát môi trường, tải lại trang, ID request | Browser guard/idempotency/policy riêng |

### Checklist chẩn đoán effect chạy bất ngờ

Khi thấy một effect chạy nhiều lần hơn dự kiến:

1. Liệt kê các Signal **được đọc đồng bộ** trong callback.
2. Kiểm tra những hàm helper được gọi và Signal chúng đọc gián tiếp.
3. Xác định dependency nào thật sự quyết định **lúc nào side effect cần chạy**.
4. Dùng `untracked` cho những lần đọc chỉ là metadata hoặc log, không che dependency chính.
5. Nếu kết quả vẫn lặp, xem Signal chính có bị set thành value mới liên tục không; selector có tạo object mới vô cớ không?
6. Nếu tác vụ đang mở nhiều kết nối/request, kiểm tra `onCleanup`, `takeUntilDestroyed` và chính sách concurrency RxJS.
7. Đừng đo effect chạy bằng cách kiểm tra ngay sau `set`; cho Angular xử lý lịch effect trong test.

## 14. Kiểm thử: chỉ dependency chủ đích làm effect chạy lại

Các kiểm thử `effect` cần chú ý **lịch thực thi** của Angular. Với component effect, có thể tạo fixture, chạy `detectChanges()`, đợi `whenStable()` và kiểm số lần side effect. Không nên giả định callback đã chạy đồng bộ ngay khi Signal bị `set`.

### 14.1. Unit test: `untracked` loại Signal phụ

```ts
import { Component, effect, signal, untracked } from '@angular/core';
import { TestBed } from '@angular/core/testing';

@Component({
  selector: 'app-untracked-test',
  standalone: true,
  template: `<span>{{ orderId() }}</span>`
})
class UntrackedTestComponent {
  readonly orderId = signal('O-1');
  readonly debug = signal(false);
  readonly logs: string[] = [];

  constructor() {
    effect(() => {
      const id = this.orderId();
      const debugFlag = untracked(this.debug);
      this.logs.push(id + '/' + debugFlag);
    });
  }
}

describe('untracked trong Angular effect', () => {
  it('không chạy lại chỉ vì debug đổi', async () => {
    const fixture = TestBed.createComponent(UntrackedTestComponent);
    fixture.detectChanges();
    await fixture.whenStable();

    const component = fixture.componentInstance;
    expect(component.logs).toEqual(['O-1/false']);

    component.debug.set(true);
    fixture.detectChanges();
    await fixture.whenStable();

    // Debug là untracked, không tự làm effect ghi log lần hai.
    expect(component.logs).toEqual(['O-1/false']);

    component.orderId.set('O-2');
    fixture.detectChanges();
    await fixture.whenStable();

    // Lần chạy do orderId đọc snapshot debug mới nhất.
    expect(component.logs).toEqual(['O-1/false', 'O-2/true']);

    fixture.destroy();
  });
});
```

**Điểm chính của test:** assert **số lần ghi log** và dữ liệu snapshot, không chỉ đọc một giá trị cuối. Nếu bỏ `untracked`, thay đổi debug có thể kích hoạt thêm một lần log và test phát hiện dependency vô tình.

### 14.2. Test helper đọc Signal ngầm

```ts
import { Component, effect, signal, untracked } from '@angular/core';
import { TestBed } from '@angular/core/testing';

class DiagnosticHelper {
  readonly verbosity = signal(0);
  readonly records: string[] = [];

  record(id: string): void {
    this.records.push(id + ':level=' + this.verbosity());
  }
}

@Component({
  selector: 'app-helper-test',
  standalone: true,
  template: ''
})
class HelperTestComponent {
  readonly selectedId = signal('A');
  readonly helper = new DiagnosticHelper();

  constructor() {
    effect(() => {
      const id = this.selectedId();
      untracked(() => this.helper.record(id));
    });
  }
}

it('helper đọc Signal phụ không làm effect chạy lại', async () => {
  const fixture = TestBed.createComponent(HelperTestComponent);
  fixture.detectChanges();
  await fixture.whenStable();

  const c = fixture.componentInstance;
  expect(c.helper.records).toEqual(['A:level=0']);

  c.helper.verbosity.set(1);
  fixture.detectChanges();
  await fixture.whenStable();
  expect(c.helper.records).toEqual(['A:level=0']);

  c.selectedId.set('B');
  fixture.detectChanges();
  await fixture.whenStable();
  expect(c.helper.records).toEqual(['A:level=0', 'B:level=1']);

  fixture.destroy();
});
```

Test này quan trọng vì nhiều dependency vô tình **không xuất hiện trực tiếp** trong callback effect; chúng đến từ hàm helper hoặc SDK.

### 14.3. Test ngược: dependency thật không được che

```ts
import { Component, effect, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

@Component({
  selector: 'app-tracked-test',
  standalone: true,
  template: ''
})
class TrackedTestComponent {
  readonly orderId = signal('O-1');
  readonly enabled = signal(false);
  readonly events: string[] = [];

  constructor() {
    effect(() => {
      const id = this.orderId();
      if (!this.enabled()) return;

      this.events.push('Theo dõi ' + id);
    });
  }
}

it('bật monitoring thật sự phải kích hoạt effect', async () => {
  const fixture = TestBed.createComponent(TrackedTestComponent);
  fixture.detectChanges();
  await fixture.whenStable();

  const c = fixture.componentInstance;
  expect(c.events).toEqual([]);

  c.enabled.set(true);
  fixture.detectChanges();
  await fixture.whenStable();

  expect(c.events).toEqual(['Theo dõi O-1']);
  fixture.destroy();
});
```

Nếu sai lầm bọc `enabled()` bằng `untracked`, effect có thể **không chạy lại** khi bật monitoring, và test trên sẽ thất bại. Đó là một kiểm tra chống lạm dụng `untracked`.

### 14.4. Test cleanup cho subscription SDK giả lập

```ts
import { Component, effect, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

@Component({
  selector: 'app-cleanup-test',
  standalone: true,
  template: ''
})
class CleanupTestComponent {
  readonly channelId = signal('A');
  readonly opened: string[] = [];
  readonly closed: string[] = [];

  constructor() {
    effect(onCleanup => {
      const id = this.channelId();
      this.opened.push(id);

      onCleanup(() => this.closed.push(id));
    });
  }
}

it('dọn lần chạy trước khi dependency đổi và khi destroy', async () => {
  const fixture = TestBed.createComponent(CleanupTestComponent);
  fixture.detectChanges();
  await fixture.whenStable();

  const c = fixture.componentInstance;
  expect(c.opened).toEqual(['A']);

  c.channelId.set('B');
  fixture.detectChanges();
  await fixture.whenStable();

  expect(c.closed).toEqual(['A']);
  expect(c.opened).toEqual(['A', 'B']);

  fixture.destroy();
  expect(c.closed).toEqual(['A', 'B']);
});
```

Không nên dùng `untracked` để loại dependency `channelId` trong test này: nếu làm vậy, lần kết nối cũ sẽ không được dọn và tạo kết nối mới khi ID đổi.

### 14.5. Khi nguồn đến từ RxJS hoặc NgRx

Ngoài các test trực tiếp cho Signal, ứng dụng thực nên xác nhận:

- Route/query A → B: `switchMap` hủy HTTP A hoặc B được bảo vệ khỏi response A đến muộn.
- Signal từ `toSignal` chuyển `loading → ready/error` đúng trạng thái và giữ vòng đời component.
- NgRx selector `selectSignal` chỉ cập nhật state có thẩm quyền, reducer không mutate object cũ.
- Logger phụ đọc Signal qua helper nhưng không làm effect ghi log thêm khi chỉ cấu hình logger thay đổi.
- Nếu effect mở WebSocket/SDK subscription, `onCleanup` chạy khi dependency đổi hoặc owner destroy.
- Nếu dùng `untracked` trong `computed`, UI không yêu cầu tự cập nhật khi một giá trị cố ý bỏ tracking thay đổi.

Có thể dùng `HttpTestingController` để kiểm HTTP, nhưng **`untracked` không phải nguyên nhân hủy request**; test HTTP cancellation nên nhắm vào RxJS operator/vòng đời subscription tương ứng.

## 15. Bài tập tự đối chiếu

### Bài A — Vì sao effect chạy khi chỉ đổi theme?

Một component có:

```ts
effect(() => {
  const orderId = this.selectedOrderId();
  this.logger.write('Đang xem ' + orderId);
});
```

Trong nội bộ:

```ts
write(message: string): void {
  console.log(this.theme(), message);
}
```

Khi đổi `theme`, log “Đang xem đơn” chạy lại. Hãy giải thích cơ chế và sửa code sao cho **chỉ đổi `selectedOrderId`** mới làm effect chạy lại, nhưng log vẫn dùng theme mới tại thời điểm cần ghi.

<details>
<summary>Đáp án bài A</summary>

`logger.write` đọc `theme()` **đồng bộ trong ngữ cảnh Angular effect**, làm theme trở thành dependency vô tình. Bọc helper:

```ts
effect(() => {
  const id = this.selectedOrderId();

  untracked(() => {
    this.logger.write('Đang xem ' + id);
  });
});
```

`selectedOrderId()` vẫn được track. `theme()` trong logger không được đăng ký là dependency của effect; khi selected ID đổi, logger đọc theme mới nhất.

</details>

### Bài B — Chỉ bọc metadata hay bọc cả effect?

Cho hai cách:

```ts
// Cách 1
effect(() => {
  const id = selectedId();
  const debug = untracked(debugFlag);
  record(id, debug);
});

// Cách 2
effect(() => {
  untracked(() => record(selectedId(), debugFlag()));
});
```

Nếu yêu cầu là ghi log **mỗi khi selectedId thay đổi**, còn debug chỉ là snapshot, cách nào đúng? Vì sao?

<details>
<summary>Đáp án bài B</summary>

**Cách 1** đúng: `selectedId()` được đọc trong tracking context, còn `debugFlag` được đọc untracked. **Cách 2** che cả lần đọc `selectedId()`, khiến effect không có dependency chủ đích để chạy lại khi ID đổi.

Có thể dùng dạng `const debug = untracked(() => debugFlag())` thay cho `untracked(debugFlag)`; hai cách đều cô lập việc đọc Signal phụ.

</details>

### Bài C — Khi nào không nên `untracked`?

Xét:

```ts
const price = signal(100);
const locale = signal('vi-VN');

const label = computed(() => {
  return formatCurrency(price(), untracked(locale));
});
```

Người dùng đổi `locale` từ `vi-VN` sang `en-US`, còn giá không đổi. Có thể xảy ra vấn đề gì? Hãy đề xuất sửa.

<details>
<summary>Đáp án bài C</summary>

`label` không track `locale`, nên đổi locale một mình **không khiến computed bị invalidated**; text có thể giữ định dạng cũ cho đến khi price hoặc dependency khác thay đổi.

Nếu locale là một phần **ngữ nghĩa hiển thị**, phải đọc trực tiếp:

```ts
const label = computed(() =>
  formatCurrency(price(), locale())
);
```

`untracked` chỉ đúng khi việc giá trị phụ không cập nhật tức thì là **chủ đích chấp nhận được**, ví dụ một metadata debug chỉ đọc tại thời điểm log.

</details>

### Bài D — Effect, HTTP và cleanup

Một developer viết:

```ts
effect(() => {
  const id = currentId();

  untracked(() => {
    api.fetchDetails(id).then(details => {
      detailsSignal.set(details);
    });
  });
});
```

Khi ID đổi từ `A` sang `B`, request A vẫn chạy và trả về **sau** B. Hãy nêu những rủi ro và cách tổ chức lại.

<details>
<summary>Gợi ý bài D</summary>

- `untracked` **không hủy Promise** hoặc bảo đảm kết quả A không ghi đè B.
- Effect có thể khởi động tác vụ mới theo dependency, nhưng phải quản lý lifecycle của tác vụ cũ; lời gọi `set` từ Promise cũ vẫn có thể ghi state.
- Nếu API Angular trả `Observable`, tạo luồng ID và dùng `switchMap` tới `HttpClient.get`, xử lý `catchError`/`startWith`, rồi `toSignal` cho state mới nhất. Hoặc dùng cơ chế abort/`onCleanup` với API hỗ trợ và kiểm `requestId`.
- `computed` chỉ nên suy ra dữ liệu từ Signal state đã được điều phối; side effect nghiệp vụ quan trọng cần command rõ ràng và xác nhận từ backend.

</details>

## 16. Checklist khi dùng `untracked` trong Angular

- [ ] Effect có một mục tiêu side effect rõ ràng, thay vì sao chép state có thể tính bằng `computed`?
- [ ] Đã xác định **những Signal nào phải khiến effect chạy lại**?
- [ ] Có helper/logger/SDK nào đọc thêm Signal **đồng bộ** trong lúc effect đang chạy không?
- [ ] Các lần đọc phụ đã được bọc trong `untracked(signalGetter)` hoặc `untracked(() => helper())` chưa?
- [ ] `untracked` có phạm vi nhỏ, không che cả Signal dependency chủ đích?
- [ ] Nếu một Signal bị untracked thay đổi một mình, việc không chạy lại effect có đúng nghiệp vụ không?
- [ ] Trong `computed` dựng text UI, đã tránh untracked những nguồn bắt buộc như locale, quyền, giá, trạng thái?
- [ ] Đã hiểu `untracked` **không ngăn Signal.set**, không tắt change detection và không bảo đảm tránh effect loop?
- [ ] Đã hiểu effect **được Angular lên lịch**, không mặc định chạy đồng bộ ngay sau mỗi `set`?
- [ ] Một Signal là state hiện tại hay là một event cần giữ mọi lần xảy ra? Có dùng đúng công cụ?
- [ ] Nếu effect mở kết nối/SDK listener, đã có `onCleanup` và owner vòng đời hợp lệ?
- [ ] Nếu nhiệm vụ bất đồng bộ theo ID thay đổi, đã dùng cancellation/`switchMap` hoặc request ID đúng phạm vi?
- [ ] Nếu dùng `toSignal`, đã hiểu nó subscribe ngay và có vòng đời khác computed lazy?
- [ ] Với NgRx, đã phân biệt Angular `effect` với NgRx `createEffect` dựa trên `Actions`?
- [ ] Đã kiểm tra tính bất biến của Signal/Store và tránh hai nguồn state cạnh tranh?
- [ ] Đã test trường hợp **Signal phụ đổi không chạy lại**, **Signal chính đổi phải chạy lại**, và **cleanup** khi đổi ID/destroy?
- [ ] Các command quan trọng có idempotency và xác nhận server, không dựa vào untracked làm cơ chế đảm bảo giao dịch?

**Ghi nhớ:** `untracked` cho phép **đọc một snapshot Signal hoặc gọi một helper đọc Signal mà không biến những lần đọc đó thành dependency của reactive consumer hiện tại**. Hãy giữ dependency chính **được theo dõi**, chỉ cô lập metadata và side effect phụ. `untracked` không tắt thông báo Signal, không hủy HTTP/Promise và không thay `onCleanup`. Kết hợp đúng `computed` cho giá trị thuần, `effect` cho side effect, RxJS cho concurrency và NgRx cho state/action có quyền sở hữu rõ ràng để Angular hoạt động dự đoán được và dễ kiểm thử.
