# Xác định side effect phù hợp cho effect và phần nên dùng computed

## Mục tiêu học tập

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, Angular Signals, RxJS và NgRx cùng hỗ trợ tổ chức trạng thái và luồng sự kiện. Tuy nhiên, không phải thay đổi nào cũng nên được xử lý bằng một `effect()`. Có những giá trị chỉ cần **tính từ trạng thái nguồn**; có những thao tác thực sự cần **tương tác với thế giới bên ngoài hệ thống Signal**, ví dụ lưu tùy chọn vào storage, ghi telemetry hoặc cập nhật một thư viện biểu đồ không biết đọc Signal.

Bài học thuộc chương **Effect và side effect** với đề mục **“Xác định side effect phù hợp cho effect và phần nên dùng computed”**. Trọng tâm là lựa chọn đúng công cụ theo bản chất công việc, không dùng `effect` như một phản xạ mỗi khi state thay đổi.

Sau bài học, bạn có thể:

1. Phân biệt phép tính **thuần** (*pure computation*), trạng thái nguồn và **side effect** có thể quan sát từ bên ngoài.
2. Chọn `computed` để tạo giá trị dẫn xuất và `effect` để đồng bộ với hệ thống bắt buộc dùng API mệnh lệnh.
3. Hiểu effect theo dõi Signal được đọc **động**, chạy theo cơ chế lập lịch Angular và không bảo đảm chạy đồng bộ ngay sau `set`.
4. Dùng `onCleanup` dọn timer, listener hoặc tài nguyên bên ngoài khi dependency thay đổi và khi component bị hủy.
5. Tránh propagation bằng `effect`, vòng lặp cập nhật, trùng nguồn sự thật và phụ thuộc không mong muốn.
6. Kết hợp Signals với RxJS/`toObservable`/`switchMap`/`toSignal` khi có HTTP bất đồng bộ, đồng thời phân biệt Angular Signal effects với NgRx Effects.
7. Kiểm thử giá trị dẫn xuất, side effect, cleanup và vòng đời Angular.

## 1. Câu hỏi đầu tiên: “Tính giá trị” hay “thực hiện hành động”?

Giả sử màn hình quản lý giỏ hàng có hai Signal nguồn:

```ts
import { signal } from '@angular/core';

const quantity = signal(2);
const unitPrice = signal(125_000);
```

Tổng tiền là một hàm của hai giá trị:

\[
\text{totalVnd}=\text{quantity}\times\text{unitPrice}
\]

Đây là **giá trị dẫn xuất**, nên dùng `computed`:

```ts
import { computed } from '@angular/core';

const totalVnd = computed(() =>
  quantity() * unitPrice()
);

console.log(totalVnd()); // 250000

quantity.set(3);
console.log(totalVnd()); // 375000
```

Ngược lại, nếu người dùng đổi lựa chọn giao diện và ứng dụng muốn **ghi lựa chọn đó vào `localStorage`**, việc ghi storage là một **side effect**: nó làm thay đổi trạng thái bên ngoài hệ thống Signal và không thể mô tả đơn thuần bằng giá trị trả về của hàm tính.

```text
theme: Signal<Theme>
   ├── computed() ──> isDark / tên nhãn / điều kiện class trong template
   └── effect()   ──> đồng bộ lựa chọn sang localStorage
```

Phân chia này tránh việc dùng side effect chỉ để copy một kết quả có thể tính được.

### 1.1. Bảng chọn nhanh

| Công việc | Loại | Lựa chọn ưu tiên | Vì sao |
| --- | --- | --- | --- |
| Tính tổng tiền từ giỏ hàng | Dẫn xuất đồng bộ | `computed` | Không có hành động bên ngoài, không cần state ghi phụ |
| Lọc/sắp xếp mảng đã nằm trong Signal | Dẫn xuất đồng bộ | `computed` | Tự theo dõi dữ liệu, từ khóa và tiêu chí |
| Hiển thị tên, class, thuộc tính HTML theo Signal | Dẫn xuất/khai báo UI | Template binding hoặc `computed` | Angular đã quản lý DOM binding |
| Lưu lựa chọn theme vào `localStorage` | Side effect với API ngoài | `effect` có điều kiện browser và xử lý lỗi | Storage không tự theo dõi Signal |
| Cập nhật thư viện biểu đồ bên thứ ba dùng API imperative | Side effect ngoài Angular | `effect` + cleanup phù hợp | Thư viện không biết đọc Signal |
| Ghi log/telemetry khi giá trị Signal thay đổi | Side effect | `effect` nếu thật sự cần phản ứng theo state | Không dùng `computed` để phát metric |
| Người dùng bấm “Thanh toán” | Lệnh nghiệp vụ | Event handler/facade/NgRx Effect | Lệnh phải bám **sự kiện**, có chống trùng và báo kết quả |
| Từ khóa đổi → gửi HTTP tìm kiếm | Bất đồng bộ có hủy request | RxJS `switchMap` + `toSignal` (hoặc cơ chế resource phù hợp) | Quản lý loading/error/cancel rõ ràng |
| ID đang chọn có thể do người dùng sửa và phải reset theo dữ liệu | Trạng thái có thể ghi, phụ thuộc nguồn | `signal` hoặc `linkedSignal` | Không ép thành computed chỉ đọc |
| Cập nhật state NgRx từ kết quả HTTP | Luồng action và side effect | NgRx `createEffect` + reducer | Ngữ nghĩa thuộc Store/action, không phải chỉ Signal effect |

**Quy tắc:** nếu câu trả lời là “giá trị bằng phép tính của các nguồn hiện có”, thường chọn `computed`. Nếu câu trả lời là “phải gọi ra một hệ thống/đầu ra bên ngoài”, mới xét `effect` hoặc công cụ phù hợp với sự kiện/ngữ nghĩa bất đồng bộ.

## 2. Hiểu rõ `computed` và `effect` có hợp đồng khác nhau

### 2.1. `computed`: Signal dẫn xuất, có giá trị trả về

```ts
import { computed, signal } from '@angular/core';

const firstName = signal('An');
const lastName = signal('Nguyễn');

const fullName = computed(() =>
  (lastName().trim() + ' ' + firstName().trim()).trim()
);

// fullName là Signal<string>, đọc bằng fullName().
console.log(fullName()); // Nguyễn An

firstName.set('Bình');
console.log(fullName()); // Nguyễn Bình
```

`computed` là **chỉ đọc**, tính **lười** và **memoized**. Khi dependency thay đổi, giá trị có thể bị đánh dấu cần tính lại; nếu không ai đọc, không nhất thiết phải chạy lại hàm tính ngay. Nó cho phép hệ thống có một nguồn sự thật thay vì ghi `fullName` từ nhiều nơi.

### 2.2. `effect`: tác vụ phản ứng, không phải Signal chứa dữ liệu

```ts
import { effect, signal } from '@angular/core';

const selectedLanguage = signal('vi');

// Phải tạo effect trong injection context Angular, hoặc truyền Injector
// tường minh nếu tạo ở nơi khác. Đây là ví dụ logic bên trong component.
effect(() => {
  const language = selectedLanguage();
  console.info('Ngôn ngữ đang chọn:', language);
});
```

`effect` đọc Signal trong callback và lập lịch chạy lại khi các dependency liên quan thay đổi. Nó **không** trả về một Signal chứa giá trị tính toán. Hàm được truyền vào effect có nhiệm vụ thực hiện side effect; kết quả trả về của nó không trở thành trạng thái cho template.

**Lưu ý lập lịch:** Angular effect không được dùng như một callback đồng bộ chạy ngay sau `selectedLanguage.set(...)`. Effect được chạy theo cơ chế đồng bộ hóa/change detection hoặc lập lịch của Angular; thời điểm tương đối có thể khác giữa component effect, root effect và phiên bản Angular. Nếu cần tính ngay trong cùng call stack, đọc `computed()` hoặc state nguồn trực tiếp, không trông chờ một effect đã kịp chạy.

### 2.3. So sánh tổng quát

| Khía cạnh | `computed` | `effect` |
| --- | --- | --- |
| Mục đích | Tạo giá trị từ các Signal nguồn | Đồng bộ side effect với dependency |
| Kết quả API | `Signal<T>` chỉ đọc | `EffectRef` quản lý vòng đời effect |
| Đọc giá trị | `computedSignal()`, đồng bộ | Không đọc “giá trị effect” |
| Lịch chạy | Lazy, memoized, tính khi cần | Chạy ít nhất một lần sau khi được lên lịch; chạy lại khi dependency có hiệu lực |
| Theo dõi dependency | Những Signal được đọc khi tính | Những Signal được đọc khi callback effect chạy |
| Side effect trong callback | Không nên | Có thể, nhưng phải phù hợp với phạm vi |
| Dọn tài nguyên | Không tự sở hữu listener/timer | `onCleanup` và `EffectRef.destroy()` |
| Ví dụ | `visibleItems`, `totalPrice`, `isValid` | `localStorage.setItem`, cập nhật chart ngoài Angular |

## 3. Anti-pattern: dùng effect để đẩy giá trị dẫn xuất sang Signal khác

Đây là một trong những cách dùng effect dễ tạo lỗi nhất:

```ts
import { effect, signal } from '@angular/core';

const prices = signal([100_000, 250_000]);
const total = signal(0);

// Không nên: total hoàn toàn tính được từ prices.
effect(() => {
  total.set(prices().reduce((sum, price) => sum + price, 0));
});
```

Vì sao không nên?

1. **Hai trạng thái có thể ghi:** `prices` và `total`. Trong khi `total` không mang thông tin mới ngoài `prices`.
2. **Độ trễ lập lịch:** sau `prices.set(...)`, `total()` có thể chưa được effect cập nhật khi code đồng bộ đọc ngay.
3. **Vòng lặp/chuỗi cập nhật khó kiểm soát:** thêm một effect khác đọc `total` rồi ghi lại `prices` có thể tạo chu trình.
4. **Khó xác định nguồn sự thật:** nơi khác có thể gọi `total.set(999)` và làm UI không còn khớp dữ liệu.
5. **Test phức tạp không cần thiết:** phải đợi effect flush dù phép tính chỉ là đồng bộ.

Cách phù hợp:

```ts
import { computed } from '@angular/core';

const prices = signal([100_000, 250_000]);

const total = computed(() =>
  prices().reduce((sum, price) => sum + price, 0)
);

prices.set([100_000, 250_000, 50_000]);
console.log(total()); // 400000, không phải đợi effect đồng bộ lại.
```

### 3.1. Sơ đồ hai thiết kế

```mermaid
flowchart TB
  subgraph A["Thiết kế khó kiểm soát"]
    P1["prices (writable)"] --> E1["effect: tính tổng"]
    E1 --> T1["total (writable)"]
    X1["Một nơi ghi khác"] --> T1
  end
  subgraph B["Thiết kế đề xuất"]
    P2["prices (writable)"] --> C2["total = computed(...)"]
    C2 --> UI2["Template hoặc consumer"]
  end
```

Với thiết kế B, muốn đổi tổng tiền thì phải đổi **nguồn phù hợp** hoặc quy tắc tính toán. Kết quả luôn là biểu thức được định nghĩa từ nguồn, không phụ thuộc vào thứ tự effect được lập lịch.

### 3.2. Đừng thay thế `computed` bằng `effect` chỉ vì phép tính “nặng”

`computed` memoize giá trị theo dependency, nhưng điều đó không biến phép tính rất lớn thành miễn phí. Nếu lọc hàng trăm nghìn bản ghi tốn CPU, cần cân nhắc:

- Dùng phân trang, tìm kiếm server-side hoặc chỉ lưu phần dữ liệu cần cho UI.
- Dẫn xuất theo cấp và tách state để giảm dependency không liên quan.
- Tối ưu thuật toán và cách cập nhật bất biến.
- Đo hiệu năng thực tế trước khi tạo cơ chế cache bổ sung.

Một `effect` ghi kết quả sang Signal thứ hai không tự làm phép tính rẻ hơn; nó chỉ chuyển thời điểm tính và tạo thêm state phải đồng bộ.

## 4. Bản chất dependency trong Signal effect

Angular theo dõi những Signal **được đọc thực sự trong lần chạy hiện tại** của effect, tương tự `computed`.

```ts
import { effect, signal } from '@angular/core';

const enabled = signal(false);
const metric = signal(10);

effect(() => {
  if (enabled()) {
    console.info('Metric đang theo dõi:', metric());
  }
});
```

Khi `enabled()` là `false`, effect không đọc `metric()`, nên `metric` chưa thuộc tập dependency hiện tại. Khi bật `enabled`, lần chạy mới đọc metric và bắt đầu theo dõi nó. Nếu sau đó tắt enabled, mối phụ thuộc metric có thể được loại khỏi tập đọc hiện tại.

### 4.1. Đọc Signal nào là tạo dependency Signal đó

```ts
const userId = signal('u1');
const debugMode = signal(false);

effect(() => {
  const id = userId();
  const debug = debugMode();

  analytics.track('current_user', { id, debug });
});
```

Trong ví dụ giả định có một đối tượng `analytics` với phương thức `track`. Effect sẽ theo dõi **cả `userId` lẫn `debugMode`** vì cả hai được đọc; đổi chế độ debug cũng có thể gửi một sự kiện telemetry mới.

Nếu `debugMode` chỉ dùng để điều khiển logging phụ, và **không có ý định** khiến telemetry chạy lại khi debug thay đổi, hãy cân nhắc `untracked`.

### 4.2. `untracked` để loại những lần đọc phụ khỏi dependency

```ts
import { effect, signal, untracked } from '@angular/core';

const selectedId = signal('p1');
const loggerLabel = signal('Course screen');

effect(() => {
  const id = selectedId(); // Dependency chủ đích.

  const label = untracked(() => loggerLabel());
  console.info(label, 'đang theo dõi:', id);
});
```

Effect sẽ chạy lại khi `selectedId` đổi; việc chỉ đổi `loggerLabel` không tạo trigger từ một dependency được theo dõi. Nếu nhãn đó **phải** khiến log được gửi lại, đừng bọc trong `untracked`.

`untracked` còn hữu ích khi gọi vào code bên ngoài mà code đó có thể gián tiếp đọc Signal khác; đọc trong `untracked` sẽ không vô tình biến những Signal đó thành dependency của effect hiện tại.

**Không dùng `untracked` để che một dependency thật** chỉ để effect ít chạy hơn. Điều đó có thể khiến side effect dùng dữ liệu lỗi thời.

### 4.3. Effect không nhất thiết chạy một lần cho mỗi thao tác ghi Signal

Nếu nhiều lệnh `set` xảy ra trong cùng một giai đoạn đồng bộ hóa, Angular có thể gộp những thay đổi trước khi effect thực hiện. Vì vậy:

```ts
count.set(1);
count.set(2);
count.set(3);
```

không nên được hiểu là effect chắc chắn chạy ba lần, hay lần nào cũng thấy 1 rồi 2 rồi 3. Nếu nghiệp vụ cần xử lý **mọi sự kiện** (từng lượt gửi đơn, từng thao tác lưu), hãy lưu chúng ở luồng event/action thích hợp thay vì lấy effect theo trạng thái hiện tại làm nhật ký sự kiện.

## 5. Side effect phù hợp: đồng bộ giao diện với API ngoài Signal

Một ví dụ chính đáng là **lưu lựa chọn theme vào browser storage**. Chương trình chỉ cần giữ một Signal nguồn `theme`; giá trị hiển thị được dẫn xuất bằng `computed` và template binding, trong khi việc ghi storage là side effect.

### 5.1. Component Angular hoàn chỉnh: `computed` cho UI, `effect` cho storage

Ví dụ dùng standalone Angular 17+, không cần thêm `Subject`. Vì `localStorage` chỉ có ở trình duyệt và có thể phát lỗi do chính sách bảo mật/dung lượng, code kiểm tra môi trường và bắt lỗi tại ranh giới storage.

```ts
import {
  Component,
  PLATFORM_ID,
  computed,
  effect,
  inject,
  signal
} from '@angular/core';
import { isPlatformBrowser } from '@angular/common';

type Theme = 'light' | 'dark';

const STORAGE_KEY = 'course-ui.theme';

@Component({
  selector: 'app-theme-preference',
  standalone: true,
  template: `
    <section [class.dark-theme]="isDark()">
      <p>Giao diện: {{ themeLabel() }}</p>

      <button type="button" (click)="toggleTheme()">
        Chuyển giao diện
      </button>
    </section>
  `,
  styles: [`
    .dark-theme { background: #222; color: #fff; }
  `]
})
export class ThemePreferenceComponent {
  private readonly platformId = inject(PLATFORM_ID);

  // Nguồn sự thật duy nhất cho lựa chọn hiện tại.
  readonly theme = signal<Theme>('light');

  // Hai giá trị chỉ đọc, không cần state ghi.
  readonly isDark = computed(() => this.theme() === 'dark');
  readonly themeLabel = computed(() =>
    this.isDark() ? 'Tối' : 'Sáng'
  );

  constructor() {
    // Bước khởi tạo: nạp lựa chọn lưu sẵn trước khi tạo effect đồng bộ.
    if (isPlatformBrowser(this.platformId)) {
      try {
        const saved = window.localStorage.getItem(STORAGE_KEY);
        if (saved === 'light' || saved === 'dark') {
          this.theme.set(saved);
        }
      } catch {
        // Storage có thể bị chặn; tiếp tục dùng theme mặc định.
      }
    }

    // Side effect hợp lệ: đồng bộ state sang hệ thống bên ngoài.
    // Timer 150 ms giảm số lần ghi khi nguồn thay đổi liên tục.
    effect((onCleanup) => {
      const current = this.theme();

      if (!isPlatformBrowser(this.platformId)) return;

      const handle = setTimeout(() => {
        try {
          window.localStorage.setItem(STORAGE_KEY, current);
        } catch {
          // Có thể ghi log ở lớp observability, không phá UI.
        }
      }, 150);

      // Nếu theme đổi sớm hoặc component bị hủy, hủy lượt ghi cũ.
      onCleanup(() => clearTimeout(handle));
    });
  }

  toggleTheme(): void {
    this.theme.update(current =>
      current === 'light' ? 'dark' : 'light'
    );
  }
}
```

### 5.2. Vì sao lựa chọn ở từng vị trí là phù hợp?

- `theme` là **trạng thái nguồn** vì người dùng thực sự có quyền thay đổi nó.
- `isDark` và `themeLabel` chỉ là **giá trị dẫn xuất**. Dùng `computed` tránh phải đồng bộ thêm hai Signal ghi.
- `[class.dark-theme]` là **template binding**. Angular đã có cơ chế cập nhật DOM; không cần effect tự gọi `element.classList.toggle(...)`.
- `localStorage.setItem(...)` là **side effect** với hệ thống ngoài graph của Signals. Effect đọc `theme()` làm dependency.
- `onCleanup` hủy timer chưa chạy trước lần effect tiếp theo hoặc khi component bị hủy. Đây là cleanup ở **phạm vi từng lần chạy**.
- `isPlatformBrowser` tránh truy cập `window` ở môi trường render server.
- `try/catch` đảm bảo việc storage không khả dụng không làm hỏng tương tác UI.

Trong ví dụ, lưu trữ có độ trễ chủ đích **150 ms**. Nếu trang bị đóng trước khi timer hoàn thành thì giá trị mới nhất có thể chưa được lưu; đó là đánh đổi của việc debounce storage. Với một thao tác cần bảo đảm ghi bền vững, đừng dựa vào timer cleanup theo vòng đời component; sử dụng giao thức lưu và xác nhận phù hợp.

### 5.3. Tại sao không dùng effect để đổi class trên DOM?

Phản ví dụ:

```ts
// Thừa với UI Angular bình thường:
effect(() => {
  element.nativeElement.classList.toggle('dark-theme', isDark());
});
```

Nếu `dark-theme` chỉ là class của template Angular, cách phù hợp hơn:

```html
<section [class.dark-theme]="isDark()"></section>
```

Template binding diễn đạt ý định tốt hơn, tích hợp với render và kiểm thử của Angular, ít phải truy cập DOM trực tiếp và ít rủi ro với SSR.

### 5.4. Tác dụng phụ có luôn nên chậm 150 ms?

Không. Delay chỉ là chính sách ví dụ để minh họa cleanup. Tùy hệ thống:

- Ghi preference ít khi thay đổi: có thể ghi ngay, không cần debounce.
- Đồng bộ vị trí kéo liên tục ra API ngoài: cân nhắc batching/sampling.
- Giao dịch quan trọng: nên bắt đầu từ **sự kiện người dùng** và theo dõi trạng thái thành công/thất bại rõ ràng.
- Side effect dài hạn: cần cơ chế kết nối, retry và cleanup riêng.

Chọn thời điểm thực thi từ ý nghĩa nghiệp vụ, không áp dụng một số mili giây cố định cho mọi effect.

## 6. `onCleanup`: dọn việc của lần chạy cũ

Effect không chỉ chạy một lần. Nếu mỗi lần chạy tạo timer, listener hoặc một kết nối bên ngoài mà không dọn cũ, số công việc có thể tăng theo mỗi thay đổi state.

Angular truyền một callback đăng ký cleanup:

```ts
effect((onCleanup) => {
  const topic = selectedTopic();

  const handle = setTimeout(() => {
    console.info('Đang quan sát chủ đề:', topic);
  }, 500);

  onCleanup(() => clearTimeout(handle));
});
```

Khi `selectedTopic` đổi **trước lúc timer chạy**, lần effect mới sẽ dọn timer cũ; khi effect bị destroy, cleanup còn lại cũng được gọi. Đây là cách chống việc callback cũ hoàn thành sau khi ý nghĩa của nó đã hết hiệu lực.

### 6.1. Vòng đời của một effect

```text
Tạo effect trong injection context
        |
        v
Lần chạy #1: đọc signal A
        |  └── tạo timer/connection #1
        |
  A đổi và effect được lên lịch chạy lại
        |
        v
Cleanup #1: dọn timer/connection #1
        |
        v
Lần chạy #2: đọc A hiện tại
        |  └── tạo timer/connection #2
        |
Component / owner bị hủy
        |
        v
Cleanup #2: dọn tài nguyên còn hoạt động
```

**Phân biệt:** `onCleanup` không phải nơi set state về mặc định chỉ vì input đổi; nó dành cho **teardown của tài nguyên/side effect của một lần chạy**.

### 6.2. Ví dụ tích hợp API ngoài Angular

Giả sử một thư viện đồ họa cung cấp `LegacyPreview.open(productId)` trả về handle có phương thức `dispose()`. API này chỉ là hợp đồng giả lập để minh họa tích hợp thư viện third-party.

```ts
interface PreviewHandle {
  dispose(): void;
}

interface LegacyPreview {
  open(productId: string): PreviewHandle;
}

// Bên trong component/service có previewAdapter được inject.
effect((onCleanup) => {
  const id = selectedProductId();

  if (!id) return;

  const handle = previewAdapter.open(id);

  onCleanup(() => {
    handle.dispose();
  });
});
```

Khi ID đổi, handle cũ được dispose trước khi dùng phiên bản mới; khi component bị destroy, handle cuối được dispose. Đây là ví dụ phù hợp cho effect vì **thư viện ngoài không biết theo dõi Angular Signal** và tài nguyên có vòng đời gắn với ID hiện tại.

Nếu thư viện chỉ cần nhận **một lệnh khi người dùng click**, ưu tiên event handler trực tiếp; không phải mọi lời gọi thư viện ngoài đều cần effect.

### 6.3. Cleanup không phải cơ chế đảm bảo rollback

Nếu effect từng gửi một tác vụ đến backend hoặc API ngoài, `onCleanup` chỉ có thể dọn các tài nguyên **có hỗ trợ hủy**. Nó không tự đảo ngược một transaction đã ghi ở server.

Ví dụ một `AbortController` có thể hủy yêu cầu `fetch` phía client, nhưng server có thể đã tiếp nhận dữ liệu. Các lệnh ghi cần hợp đồng idempotency, thứ tự, xác nhận và chính sách lỗi riêng; không nên dùng Angular Signal effect như một bộ điều phối giao dịch chỉ vì có `onCleanup`.

### 6.4. Tránh side effect không có teardown dù có tài nguyên tồn tại

```ts
// Anti-pattern nếu mỗi lần chạy đều đăng ký thêm listener.
effect(() => {
  const mode = displayMode();
  window.addEventListener('resize', () => refreshLayout(mode));
});
```

Mỗi lần `displayMode` đổi có thể bổ sung thêm listener mới mà không tháo listener cũ. Nếu thật sự cần thiết kế imperative, phải giữ cùng callback reference và đăng ký cleanup:

```ts
effect((onCleanup) => {
  const mode = displayMode();
  const onResize = () => refreshLayout(mode);

  window.addEventListener('resize', onResize);

  onCleanup(() => {
    window.removeEventListener('resize', onResize);
  });
});
```

Hai đoạn trên chỉ dành cho **browser** có `window`; trong ứng dụng SSR cần điều kiện browser hoặc chỉ tạo listener sau khi render phía client. Với luồng DOM thông thường, `fromEvent` + `takeUntilDestroyed` cũng là lựa chọn RxJS rõ nghĩa và thường thuận tiện hơn.

## 7. Injection context và phạm vi tự hủy

Angular effect có quan hệ với **ngữ cảnh DI** đã tạo nó. Cách đơn giản nhất là tạo trong constructor hoặc field initializer của một component/service khi đang có injection context hợp lệ.

```ts
import { Component, effect, signal } from '@angular/core';

@Component({
  selector: 'app-counter',
  standalone: true,
  template: `
    <button (click)="count.update(n => n + 1)">Tăng</button>
    <p>{{ count() }}</p>
  `
})
export class CounterComponent {
  readonly count = signal(0);

  constructor() {
    effect(() => {
      console.info('Count mới:', this.count());
    });
  }
}
```

Ở component, effect được gắn với vòng đời của phạm vi sở hữu, thường được Angular tự dọn khi component bị destroy. Không cần một `Subject<void>` mới chỉ để gọi `destroy$.next()` cho một effect đơn giản.

### 7.1. Tạo effect ngoài injection context

Nếu logic tạo effect chạy trong callback được gọi muộn và không còn injection context, gọi `effect(...)` mà không chỉ định `Injector` có thể báo lỗi. Có thể lấy `Injector` sớm và truyền vào options:

```ts
import { Injector, effect, inject } from '@angular/core';

class DemoComponent {
  private readonly injector = inject(Injector);
  readonly value = signal(0);

  startExternalSync(): void {
    effect(() => {
      console.info(this.value());
    }, { injector: this.injector });
  }
}
```

Đây là ví dụ về **cách truyền ngữ cảnh**, không khuyến khích gọi `startExternalSync()` lặp lại nhiều lần. Mỗi lần gọi tạo effect mới; nếu không có cơ chế giới hạn/sở hữu, nhiều effect có thể tồn tại đồng thời.

Khi tích hợp thư viện sau khi DOM render, truyền Injector phù hợp và quản lý handle theo lifecycle rõ ràng. Không tạo effect mới trên mỗi lần click nếu một effect lâu dài đã đủ biểu diễn dependency.

### 7.2. `EffectRef` và dọn thủ công

`effect(...)` trả về `EffectRef` có phương thức `destroy()`. Khi Angular tự quản lý vòng đời, thường không cần lưu ref chỉ để destroy thủ công. Tuy nhiên, nếu cần **dừng effect sớm hơn** thời điểm component bị hủy, có thể dùng ref:

```ts
import { EffectRef, effect, signal } from '@angular/core';

class TemporaryMonitor {
  readonly activeId = signal('p1');
  private readonly monitorRef: EffectRef;

  constructor() {
    // Giả định class được khởi tạo trong injection context hợp lệ.
    this.monitorRef = effect(() => {
      console.info('Monitoring:', this.activeId());
    });
  }

  stop(): void {
    this.monitorRef.destroy();
  }
}
```

Tạo trong component/service có injection context là yêu cầu của API. `destroy()` kết thúc effect và chạy cleanup đã đăng ký; không có nghĩa tự hoàn tác những side effect đã gửi ra bên ngoài.

**Lưu ý cấu hình nâng cao:** một effect được tạo với `manualCleanup: true` yêu cầu bạn tự chịu trách nhiệm destroy. Không bật cấu hình này chỉ để thử nghiệm nếu không có chủ sở hữu vòng đời rõ ràng.

### 7.3. Component effect và root effect

Angular có phân biệt về phạm vi/lịch chạy của effect gắn với component và effect chạy tại phạm vi gốc. Trong các phiên bản Angular hiện đại, component effect tham gia quá trình đồng bộ hóa của component, còn root effect có lịch riêng liên quan microtask và không nên được xem như callback template synchronous.

Do đó:

- Không viết logic mà tính đúng phụ thuộc vào “effect chạy ngay sau `signal.set`”.
- Không dùng effect để vá vòng đời input/DOM bằng các lần ghi state liên tiếp.
- Cần đọc tài liệu tương ứng với phiên bản Angular dự án nếu một tích hợp yêu cầu thứ tự render rất cụ thể.
- Nếu thao tác cần DOM đã render, hãy dùng cơ chế render lifecycle thích hợp thay vì giả định effect luôn chạy sau khi DOM được cập nhật.

## 8. Khi nào dùng event handler thay vì effect?

Một side effect **không đồng nghĩa** “mọi thứ phải chạy trong `effect`”. Nếu người dùng bấm một nút, sự kiện đó là ý định rõ nhất để khởi động công việc.

### 8.1. Ví dụ: tải báo cáo khi bấm nút

```ts
readonly selectedYear = signal(2026);

downloadReport(): void {
  const yearAtClick = this.selectedYear();
  this.reportService.download(yearAtClick);
}
```

Đoạn mã thuộc một component có `reportService` được inject. Năm được chụp **đúng tại thời điểm bấm**, đó là snapshot có chủ đích. Nếu `selectedYear` đổi sau khi người dùng xác nhận, không nhất thiết phải tự tải lại báo cáo.

Phản ví dụ:

```ts
// Sai ý nghĩa nếu chỉ muốn tải khi người dùng bấm:
effect(() => {
  reportService.download(selectedYear());
});
```

Effect sẽ chạy lần đầu và có thể chạy lại mỗi khi năm đổi, kể cả khi người dùng **chưa bấm Tải**. Nó biến một lệnh theo sự kiện thành một side effect theo trạng thái, có thể tải ngoài ý muốn.

### 8.2. Tác vụ ghi: hành động và kết quả phải có hợp đồng rõ ràng

Các thao tác tạo đơn hàng, lưu bản nháp, thanh toán hoặc xóa bản ghi nên bắt đầu từ **action** hoặc event handler. Chúng có thể dùng RxJS `concatMap`, `mergeMap` hoặc `exhaustMap` tùy nhu cầu thứ tự, song song và chống gửi trùng.

Một `effect` quan sát `shouldSubmit = signal(true)` rất dễ gây lỗi: nó có thể chạy khi khởi tạo, chạy lại khi dependency khác đổi, hoặc bị lập lịch không khớp với từng lần click. Hãy dùng luồng hành động có định danh và trạng thái kết quả rõ ràng.

## 9. Khi nào RxJS tốt hơn Angular `effect` cho HTTP?

HTTP là một side effect, nhưng HTTP trong Angular **không mặc định nên được gọi từ Signal effect**. Nếu dữ liệu phụ thuộc truy vấn thay đổi nhanh và cần hủy request cũ, RxJS có toán tử biểu diễn ngữ nghĩa bất đồng bộ chính xác hơn:

- `switchMap`: chỉ theo dõi yêu cầu mới nhất.
- `concatMap`: xếp hàng các tác vụ phải giữ thứ tự.
- `mergeMap`: cho phép tác vụ độc lập chạy song song.
- `exhaustMap`: bỏ sự kiện mới trong lúc tác vụ trước đang chạy.
- `catchError`: biến lỗi HTTP thành trạng thái để luồng input vẫn hoạt động.
- `retry`/`timeout`: chính sách phục hồi có giới hạn, khi phù hợp.

### 9.1. Anti-pattern: gọi HTTP bằng `effect` rồi tự subscribe

```ts
// Không nên dùng làm mẫu mặc định cho dữ liệu hiển thị:
effect(() => {
  const id = selectedId();

  http.get<Product>('/api/products/' + id)
    .subscribe(product => productState.set(product));
});
```

Khi ID đổi, effect có thể tạo **nhiều subscription HTTP** mà không tự hủy những request cũ. Phản hồi request A có thể đến muộn và ghi đè dữ liệu B. Nếu component bị hủy, các subscription được tạo thủ công vẫn phải được dọn riêng.

Có thể gọi `onCleanup` để unsubscribe, nhưng lúc đó bạn đang tự xây lại hành vi `switchMap` và phải tự xử lý loading/error/cancellation. Với dữ liệu Reactivity thông thường, dùng RxJS pipeline là rõ nghĩa và dễ test hơn.

### 9.2. Ví dụ hoàn chỉnh: `Signal → RxJS HTTP → Signal → computed`

Component minh họa truy vấn theo từ khóa. Dùng Angular 17+ standalone, `HttpClient`, `toObservable`, `toSignal` và RxJS. Ứng dụng cần `provideHttpClient()`; API `GET /api/courses?q=<term>` là giả định học tập.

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
  switchMap,
  startWith
} from 'rxjs';

interface Course {
  id: string;
  title: string;
}

type LoadState =
  | { kind: 'idle'; items: readonly Course[] }
  | { kind: 'loading'; items: readonly Course[] }
  | { kind: 'ready'; items: readonly Course[] }
  | { kind: 'error'; items: readonly Course[]; message: string };

const INITIAL: LoadState = {
  kind: 'idle',
  items: []
};

@Component({
  selector: 'app-course-finder',
  standalone: true,
  template: `
    <label>
      Tìm khóa học
      <input #queryBox
             (input)="query.set(queryBox.value)"
             placeholder="Nhập từ khóa" />
    </label>

    @if (state(); as current) {
      @if (current.kind === 'idle') {
        <p>Nhập từ khóa để tìm kiếm.</p>
      } @else if (current.kind === 'loading') {
        <p>Đang tải...</p>
      } @else if (current.kind === 'error') {
        <p role="alert">{{ current.message }}</p>
      } @else {
        <p>{{ count() }} kết quả.</p>
        @for (course of current.items; track course.id) {
          <p>{{ course.title }}</p>
        } @empty {
          <p>Không có khóa học phù hợp.</p>
        }
      }
    }
  `
})
export class CourseFinderComponent {
  private readonly http = inject(HttpClient);

  readonly query = signal('');

  private readonly state$ = toObservable(this.query).pipe(
    map(value => value.trim()),
    debounceTime(250),
    distinctUntilChanged(),
    switchMap(query => {
      if (!query) {
        return of<LoadState>({
          kind: 'idle',
          items: []
        });
      }

      return this.http.get<readonly Course[]>('/api/courses', {
        params: { q: query }
      }).pipe(
        map((items): LoadState => ({
          kind: 'ready',
          items
        })),
        startWith({
          kind: 'loading',
          items: []
        } as LoadState),
        catchError(() => of<LoadState>({
          kind: 'error',
          items: [],
          message: 'Không tải được danh sách khóa học.'
        }))
      );
    })
  );

  readonly state = toSignal(this.state$, {
    initialValue: INITIAL
  });

  // Dữ liệu dẫn xuất: computed là đủ, không cần effect để copy count.
  readonly count = computed(() =>
    this.state().kind === 'ready'
      ? this.state().items.length
      : 0
  );
}
```

### 9.3. Phân tích pipeline

1. `query` là nguồn phản ứng: người dùng gõ sẽ cập nhật Signal.
2. `toObservable` chuyển biến động của Signal thành emission để RxJS điều phối.
3. `debounceTime` giảm tần suất gọi API; `distinctUntilChanged` bỏ truy vấn trùng.
4. `switchMap` unsubscribe HTTP cũ khi truy vấn mới đã phát; kết quả cũ đến muộn không chảy vào luồng mới.
5. `startWith(loading)` biểu diễn trạng thái yêu cầu mới; `catchError` trong inner giữ nguồn query sống sau lỗi.
6. `toSignal` đưa `LoadState` về giá trị đồng bộ cho template và quản lý subscription theo vòng đời component.
7. `count` là `computed`, nên không có trạng thái ghi phụ phải đồng bộ bằng effect.

**Ranh giới thời gian:** `toObservable` có thể phát sau quá trình ổn định Signal và `debounceTime(250)` còn đợi thêm. Nếu người dùng bắt đầu nhập query mới, request cũ có thể vẫn đang hoạt động **trước khi emission mới đến `switchMap`**. Nếu UX yêu cầu che dữ liệu cũ ngay ở mỗi keystroke, cần cơ chế đánh dấu state stale hoặc hủy từ nguồn input thô.

**Ranh giới server:** unsubscribe một HTTP GET giúp ngăn kết quả cũ chảy vào subscription đã hủy và có thể hủy request phía client, nhưng không đảm bảo backend dừng xử lý hay hoàn tác tác vụ ghi.

### 9.4. Có phải kết hợp với NgRx thì không cần `computed`?

Không. NgRx Store/selectors giữ và dẫn xuất **state dùng chung**, còn Signal `computed` hữu ích cho dẫn xuất cục bộ từ `store.selectSignal(...)` và state component. Nhưng dữ liệu bất đồng bộ/action ghi vào Store thường thuộc về **NgRx Effects**, không phải Angular Signal effect tự dispatch một chuỗi action chỉ để tạo state dẫn xuất.

## 10. Angular `effect` khác NgRx `createEffect`

Hai API đều có tên “effect” nhưng mô hình khác nhau:

| Tiêu chí | Angular Signal `effect` | NgRx `createEffect` |
| --- | --- | --- |
| Nguồn kích hoạt | Dependency Signal được đọc trong callback | Action Observable (và các Observable khác) |
| Vai trò thường gặp | Đồng bộ với API ngoài graph Signal | Điều phối action → HTTP/side effect → action kết quả |
| Cách vận hành | Angular theo dõi Signal reads, lập lịch callback | RxJS pipe/flattening operator xử lý emission |
| Đầu ra | Không phải Signal; thường tác động ra ngoài | Thường phát action để reducer cập nhật Store |
| Hủy tác vụ cũ | Tự cleanup hoặc chọn giải pháp khác | `switchMap`/`concatMap`/`mergeMap`/`exhaustMap` |
| Trạng thái dẫn xuất | Dùng `computed` | Dùng selector, `selectSignal` hoặc computed cục bộ |

Ví dụ ý tưởng cho NgRx:

```ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, map, of, switchMap } from 'rxjs';

@Injectable()
export class CourseEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(CourseApi);

  readonly loadSelected$ = createEffect(() =>
    this.actions$.pipe(
      ofType(CourseActions.selected),
      switchMap(({ id }) =>
        this.api.getById(id).pipe(
          map(course => CourseActions.loaded({ id, course })),
          catchError(() =>
            of(CourseActions.loadFailed({ id }))
          )
        )
      )
    )
  );
}
```

`CourseApi` và `CourseActions` là thành phần giả định do ứng dụng định nghĩa. Ví dụ tập trung vào chính sách **lựa chọn mới thay thế request cũ**. Reducer mới là nơi cập nhật state; selector hoặc `computed` tạo dữ liệu dẫn xuất.

Đối với tác vụ **mỗi lần ghi phải hoàn tất**, `switchMap` có thể không phù hợp. Chọn toán tử theo nghiệp vụ, không theo tên của API “effect”.

## 11. Vòng lặp và propagation giữa các Signal

Tác động phụ nguy hiểm nhất thường là **effect ghi lại state mà nó cũng đọc trực tiếp hoặc gián tiếp**.

```ts
const amount = signal(100);
const fee = signal(0);

effect(() => {
  fee.set(Math.round(amount() * 0.05));
});

effect(() => {
  amount.set(amount() + fee());
});
```

Hai effect trên có thể tạo chuỗi cập nhật lặp hoặc giá trị khó đoán. Giải pháp không phải thêm nhiều `untracked` hay timer để “né” việc chạy lại; hãy thiết kế **nguồn sự thật** và quy tắc dẫn xuất:

```ts
const baseAmount = signal(100);

const fee = computed(() =>
  Math.round(baseAmount() * 0.05)
);

const payable = computed(() =>
  baseAmount() + fee()
);
```

### 11.1. Side effect thật vẫn có thể tạo feedback loop ngoài Angular

Ví dụ đồng bộ Signal sang storage rồi **lắng nghe storage event** để đọc lại và `set` Signal: nếu không có so sánh dữ liệu/nguồn phát, có thể tạo các vòng đồng bộ hoặc ghi thừa. Khi đồng bộ hai hệ thống:

- Chọn một nguồn sự thật hoặc quy tắc ưu tiên khi xung đột.
- Chỉ ghi khi giá trị thực sự khác.
- Phân biệt thay đổi do chính mình tạo với thay đổi từ bên ngoài khi giao thức yêu cầu.
- Cân nhắc xử lý dữ liệu đa tab, migration, invalid input và quyền riêng tư.

`computed` không giải quyết đồng bộ đa hệ thống; nhưng nó loại bỏ các bản sao state không cần thiết ở phía Angular.

### 11.2. Không lạm dụng `allowSignalWrites`

Một số bài viết cũ dùng tùy chọn `allowSignalWrites` khi thảo luận effect ghi Signal. API và khuyến nghị đã thay đổi giữa các phiên bản Angular. Trong thiết kế hiện đại, **đừng coi việc bật một tùy chọn là lời giải cho vấn đề kiến trúc**. Nếu giá trị chỉ là dẫn xuất, dùng `computed`; nếu có lệnh nghiệp vụ phải ghi state, dùng event/action/reducer hoặc API ghi rõ chủ sở hữu.

## 12. Kiểm thử: tách phép dẫn xuất khỏi side effect

Kiểm thử nên tách hai khía cạnh:

1. **`computed`:** thay nguồn rồi đọc kết quả mới **đồng bộ**, không cần chạy change detection chỉ để tính toán.
2. **`effect`:** thực thi được lập lịch trong Angular, cần môi trường injection context và kiểm tra **side effect đã xảy ra đúng**, cleanup khi dependency đổi và destroy.

### 12.1. Test `computed` là phép tính thuần

```ts
import { computed, signal } from '@angular/core';

describe('computed vs effect', () => {
  it('tính tổng đồng bộ khi nguồn đổi', () => {
    const price = signal(125_000);
    const quantity = signal(2);
    const total = computed(() => price() * quantity());

    expect(total()).toBe(250_000);

    quantity.set(3);

    expect(total()).toBe(375_000);
  });

  it('lọc dữ liệu mà không cần state writable thứ hai', () => {
    const items = signal([
      { id: 'a', visible: true },
      { id: 'b', visible: false }
    ]);
    const showHidden = signal(false);

    const visible = computed(() =>
      items().filter(item => showHidden() || item.visible)
    );

    expect(visible().map(item => item.id)).toEqual(['a']);

    showHidden.set(true);
    expect(visible().map(item => item.id)).toEqual(['a', 'b']);
  });
});
```

Không cần `effect`, `Subject` hoặc `fakeAsync` cho hai phép dẫn xuất đồng bộ này.

### 12.2. Test `effect` chạy theo dependency và cleanup

Ta tạo một adapter ghi nhận khi kết nối và ngắt kết nối. Effect trong component gọi API imperative của adapter, giống như tích hợp một thư viện bên ngoài.

```ts
import {
  Component,
  Injectable,
  effect,
  inject,
  signal
} from '@angular/core';
import { TestBed } from '@angular/core/testing';

@Injectable()
class RecordingAdapter {
  readonly connected: string[] = [];
  readonly disconnected: string[] = [];

  connect(id: string): () => void {
    this.connected.push(id);
    return () => this.disconnected.push(id);
  }
}

@Component({
  selector: 'app-effect-test-host',
  standalone: true,
  template: `<p>{{ selectedId() }}</p>`
})
class EffectTestHost {
  private readonly adapter = inject(RecordingAdapter);

  readonly selectedId = signal('p1');

  private readonly externalConnection = effect((onCleanup) => {
    const id = this.selectedId();
    const disconnect = this.adapter.connect(id);

    onCleanup(disconnect);
  });
}

describe('Angular Signal effect lifecycle', () => {
  it('dọn kết nối cũ khi dependency đổi và khi destroy', async () => {
    TestBed.configureTestingModule({
      providers: [RecordingAdapter]
    });

    const fixture = TestBed.createComponent(EffectTestHost);
    const adapter = TestBed.inject(RecordingAdapter);

    fixture.detectChanges();
    await fixture.whenStable();

    expect(adapter.connected).toEqual(['p1']);
    expect(adapter.disconnected).toEqual([]);

    fixture.componentInstance.selectedId.set('p2');
    fixture.detectChanges();
    await fixture.whenStable();

    expect(adapter.disconnected).toEqual(['p1']);
    expect(adapter.connected).toEqual(['p1', 'p2']);

    fixture.destroy();

    expect(adapter.disconnected).toEqual(['p1', 'p2']);
  });
});
```

Tùy phiên bản Angular và cấu hình kiểm thử, việc flush effect có thể được tích hợp vào `detectChanges()` hoặc cơ chế ổn định của fixture. Mục tiêu của test là kiểm tra **hành vi sau khi Angular xử lý lượt cập nhật**, không khẳng định callback effect chạy đồng bộ ngay tại lệnh `set`.

### 12.3. Test dependency động

```ts
// Đặt trong component TestBed có injection context hợp lệ.
const enabled = signal(false);
const id = signal('p1');
const logs: string[] = [];

effect(() => {
  if (enabled()) {
    logs.push(id());
  }
});

// Sau khi effect đã chạy lần đầu:
// - Đổi id trong lúc enabled=false không bắt buộc ghi thêm log.
// - Bật enabled=true làm effect đọc id hiện tại.
// - Đổi id khi enabled=true phải đưa ID mới vào log sau lượt cập nhật.
```

Có thể triển khai thành test component bằng cách ghi nhận `logs` qua adapter, gọi `fixture.detectChanges()` và `await fixture.whenStable()` sau từng lần thay đổi. Cần test giá trị được dùng, không kiểm đếm cứng số lần callback dựa trên các lần `set` liên tiếp khi Angular có thể ổn định gộp các thay đổi.

### 12.4. Test không nhân bản dữ liệu bằng effect

Với một màn hình giỏ hàng có `quantity` và `total`, khẳng định việc đọc `total()` ngay sau `quantity.set(3)` trả con số mới. Nếu thiết kế hiện tại chỉ thành công sau một lần flush effect, đó là dấu hiệu `total` đang bị copy qua state phụ không cần thiết.

### 12.5. Kiểm thử HTTP vẫn thuộc pipeline bất đồng bộ

Nếu mã dùng `toObservable(query).pipe(switchMap(http.get))`, dùng `HttpTestingController` để kiểm tra:

- Mỗi query hợp lệ tạo HTTP với tham số đúng.
- Query mới hủy subscription của HTTP cũ khi emission mới đến.
- Lỗi HTTP được ánh xạ thành state `error` mà không làm chết nguồn query.
- Khi component bị destroy, subscription của `toSignal` được dọn.
- Một request không được gửi thêm chỉ vì một `computed` được đọc nhiều lần.

`effect` dùng cho analytics/storage nên được kiểm thử với adapter hoặc storage giả, không cần gửi HTTP thật. `computed` có thể được kiểm thử như phép tính thuần.

### 12.6. Ma trận quyết định và kiểm thử

| Tình huống | Dùng công cụ | Điều cần xác nhận |
| --- | --- | --- |
| Tính số phần tử từ mảng Signal | `computed` | Đọc đúng sau thay đổi nguồn, không có copy writable |
| Tính điều kiện disable nút Lưu | `computed` + binding | Nút phản ánh state hiện tại |
| Đổi theme và lưu lựa chọn | `computed` + `effect` | UI đổi ngay theo state; storage nhận lựa chọn và timer cũ được dọn |
| Gắn một adapter theo ID hiện tại | `effect(onCleanup)` | ID đổi → dispose handle cũ → tạo handle mới |
| Bấm “Xuất báo cáo” | Handler/action | Chỉ bắt đầu khi bấm, không lặp theo state ngẫu nhiên |
| Tìm kiếm HTTP khi query đổi | `switchMap` + `toSignal` | Hủy request cũ; loading/error/ready chính xác |
| Lưu mọi chỉnh sửa theo thứ tự | `concatMap`/Effect nghiệp vụ | Không mất sự kiện ghi |
| Hủy component có effect | Tự dọn theo DI hoặc `EffectRef.destroy()` | Cleanup được gọi, không còn adapter cũ |
| Effect đọc Signal phụ trong `untracked` | `effect + untracked` | Signal phụ không gây trigger ngoài ý muốn |
| SSR chạy component có storage | Browser guard | Không truy cập `window` khi chưa có browser |

## 13. Các lỗi thường gặp

### 13.1. Dùng `effect` để tính và ghi một giá trị dẫn xuất

Nếu có `fullName = signal('')` và effect cập nhật nó từ first/last name, đó là bản sao state. Dùng `computed(() => ...)` cho `fullName`.

### 13.2. Giả định effect chạy đồng bộ sau `set`

`effect` được lập lịch; đọc một Signal phụ được ghi bởi effect ngay sau `set` có thể nhận giá trị cũ. Nếu kết quả tính được, `computed` trả giá trị mới theo dependency khi được đọc.

### 13.3. Coi effect như log đầy đủ mọi lần ghi Signal

Một effect có thể thấy trạng thái ổn định cuối của nhiều lệnh set liên tiếp, không bảo đảm quan sát từng giá trị trung gian. Luồng sự kiện/action mới là nơi xử lý yêu cầu không được mất event.

### 13.4. Tạo HTTP subscription trong effect mà không cleanup

Khi input đổi, các request cũ có thể tiếp tục chạy và ghi đè state mới. Ưu tiên RxJS `switchMap` và `catchError` trong inner cùng `toSignal`.

### 13.5. Tạo timer, listener hoặc kết nối trong effect rồi quên `onCleanup`

Mỗi lần effect chạy lại có thể để tài nguyên cũ còn sống. Nếu side effect có teardown, đăng ký cleanup tương ứng ngay trong lần chạy.

### 13.6. Gọi API browser trong SSR

`window`, `document.defaultView`, `localStorage` và nhiều thư viện đồ họa có thể không tồn tại trong SSR. Kiểm tra `isPlatformBrowser`, dùng injection/document abstraction thích hợp và chỉ tạo DOM-dependent effect sau khi render client khi cần.

### 13.7. Đọc quá nhiều Signal không liên quan trong effect

Một giá trị chỉ để ghi log phụ cũng có thể trở thành dependency nếu được đọc. Cân nhắc `untracked` cho lần đọc thực sự không cần kích hoạt effect, không che dependency nghiệp vụ.

### 13.8. Tạo effect ngoài injection context mà không có Injector

Callback được gọi muộn không tự có injection context. Truyền `{ injector }` hoặc tổ chức creation ở constructor/field initializer/service factory phù hợp.

### 13.9. Dùng effect để thay thế template binding

Không cần effect cập nhật text/class/style của phần tử thuộc template khi Angular đã hỗ trợ binding. Dùng `[class...]`, `[style...]` và interpolation.

### 13.10. Dùng `untracked` để “chữa” vòng lặp state

Nếu effect đọc và ghi state thành chu trình, vấn đề là mô hình nguồn sự thật. Chuyển giá trị dẫn xuất sang `computed` hoặc tách sự kiện ghi. Che dependency chỉ làm hành vi khó dự đoán hơn.

### 13.11. Không phân biệt Angular Signal effect với NgRx Effect

Một bên theo dõi Signal reads; bên kia thường theo dõi action Observable và phát action kết quả. Dùng sai công cụ có thể làm code lẫn lộn vòng đời và chủ sở hữu state.

### 13.12. Giữ effect sống quá phạm vi cần thiết

Một effect trong service singleton không tự hủy khi một component khác rời màn hình nếu service còn sống. Chọn owner và injector đúng; nếu cần dừng sớm, lưu `EffectRef` hoặc tạo tài nguyên trong scope ngắn hơn. Không bật `manualCleanup` mà quên destroy.

## 14. Bài tập thực hành

Một ứng dụng Angular quản lý **giỏ hàng khóa học** và lưu tùy chọn hiển thị. Dữ liệu nguồn:

| Dữ liệu | Giá trị ban đầu | Ý nghĩa |
| --- | --- | --- |
| `quantity` | 2 | Số khóa học muốn mua |
| `unitPriceVnd` | 250.000 | Giá mỗi đơn vị (VND) |
| `discountRate` | 0,10 | Giảm 10% trên tổng trước giảm |
| `theme` | `'light'` | Lựa chọn giao diện |
| `selectedCourseId` | `'c1'` | Khóa học hiện đang xem |

Các yêu cầu:

- Hiển thị tổng trước giảm, số tiền giảm, tổng phải trả và trạng thái nút Thanh toán.
- Giao diện đổi class sáng/tối theo `theme`.
- Đồng bộ theme vào `localStorage` **chỉ trên browser**, khi thay đổi có thể chờ 200 ms để giảm ghi; nếu có theme mới trước thời điểm đó, hủy timer ghi cũ.
- Có một adapter preview bên ngoài Angular, tạo handle theo `selectedCourseId` và phải dispose handle trước khi tạo bản mới.
- Người dùng bấm **Thanh toán** để bắt đầu một giao dịch; đổi số lượng hoặc theme **không tự gửi thanh toán**.
- Nếu người dùng nhập từ khóa để tìm khóa học trên server, chỉ hiển thị kết quả thuộc truy vấn mới nhất và có state `loading / ready / error`.

### 14.1. Yêu cầu thực hiện

1. Phân loại từng đầu ra/tác vụ vào **trạng thái nguồn**, **`computed`**, **`effect`**, **event handler**, hoặc **RxJS/NgRx Effect**.
2. Viết `subtotalVnd = computed(...)`, `discountVnd = computed(...)`, `payableVnd = computed(...)` và `canCheckout = computed(...)`. Không tạo thêm `signal` ghi cho các số tiền dẫn xuất.
3. Viết template binding `[class.dark]="theme() === 'dark'"`, hoặc dùng một `computed isDark`.
4. Viết effect đồng bộ storage có `isPlatformBrowser`, `try/catch` và `onCleanup` để hủy timer 200 ms khi theme đổi.
5. Viết effect tích hợp preview adapter và trả `dispose` qua `onCleanup`; giải thích chuyện gì xảy ra khi ID từ `c1` đổi sang `c2`.
6. Viết event handler cho nút Thanh toán; nêu cách chọn `exhaustMap` hoặc idempotency khi yêu cầu chống click trùng, không gửi HTTP từ effect chỉ theo dõi số lượng.
7. Viết pipeline `toObservable(query) → switchMap(http.get) → toSignal` cho tìm kiếm, đặt `catchError` đúng phạm vi.
8. Kiểm thử computed đồng bộ, effect cleanup khi dependency thay đổi/destroy, SSR guard và HTTP lỗi thời.

### 14.2. Gợi ý tự đối chiếu

Với nguồn ban đầu:

\[
\text{subtotal}=2\times250{,}000=500{,}000\ \text{VND}
\]
\[
\text{discount}=500{,}000\times 0.10=50{,}000\ \text{VND}
\]
\[
\text{payable}=500{,}000-50{,}000=450{,}000\ \text{VND}
\]

Nếu `quantity` tăng thành 3, tổng trước giảm là **750.000 VND**, giảm **75.000 VND** và phải trả **675.000 VND**. Các con số phải được tính bằng `computed`; không phụ thuộc vào việc một effect đã chạy kịp hay chưa.

Khi `theme` đổi nhanh `light → dark → light`, các timer chưa chạy được cleanup, nên chỉ lần ghi cuối còn hiệu lực nếu component vẫn sống đủ lâu. Khi `selectedCourseId` đổi, handle của adapter cũ phải được dispose; effect không phải công cụ phù hợp để điều phối chuỗi thanh toán theo sự kiện. `switchMap` ở luồng HTTP chỉ hủy yêu cầu cũ **khi emission query mới thật sự đến**; không bảo đảm rollback ở server.

## Ghi nhớ

- **`computed` cho giá trị thuần, dẫn xuất và chỉ đọc.** Không dùng effect để copy nó sang một Signal ghi khác.
- **`effect` phù hợp khi cần đồng bộ state với hệ thống bên ngoài graph Signal**, như storage, telemetry hoặc adapter imperative; dùng event handler cho lệnh do người dùng phát và RxJS cho HTTP có chính sách hủy.
- **Effect được lập lịch, không phải phép tính đồng bộ.** Không dựa vào số lần/timing effect để xây trạng thái dẫn xuất hoặc ghi nhận từng sự kiện nghiệp vụ.
- **Dependency là động:** chỉ những Signal được đọc trong lần chạy hiện tại mới được theo dõi; `untracked` dành cho những lần đọc phụ thật sự không cần kích hoạt effect.
- **`onCleanup` và phạm vi DI quyết định vòng đời tài nguyên.** Dọn timer, listener, handle khi dependency đổi hoặc effect bị hủy; việc dọn client không tự hoàn tác side effect server.
- **Signals, RxJS và NgRx có vai trò bổ sung:** Signals giữ trạng thái và dẫn xuất; RxJS điều phối các luồng bất đồng bộ; NgRx quản lý luồng action/store ở nơi có nhu cầu.
- **Kiểm thử tách hai lớp:** computed đọc được ngay sau cập nhật nguồn, còn side effect phải được xác nhận sau khi Angular xử lý lịch và đã cleanup đúng.
