# Quản lý ghi log, storage hoặc thư viện ngoài qua ranh giới effect

Một bảng điều khiển Angular dùng Signals để quản lý bộ lọc, dùng RxJS để gọi API và dùng một thư viện biểu đồ bên ngoài để vẽ lên `canvas`. Người dùng đổi bộ lọc; ứng dụng cần cập nhật biểu đồ, lưu tùy chọn giao diện và ghi nhận một số thông tin vận hành. Nếu nhét cả ba hành vi vào `computed()`, một phép tính có thể tạo request hoặc listener ngoài ý muốn mỗi khi có người đọc. Nếu dùng nhiều `effect()` để copy state qua lại, ứng dụng có thể tạo vòng phản hồi, ghi storage lặp hoặc cập nhật dữ liệu sai thứ tự.

Giải pháp là xác định **ranh giới giữa trạng thái phản ứng và thế giới có tác dụng phụ**. `computed` mô tả *giá trị là gì*; `effect` chỉ được dùng có chủ đích để *đẩy giá trị đã xác định sang một API không phản ứng* như logger, storage hoặc thư viện bên ngoài. Với thư viện phụ thuộc DOM đã render, Angular còn cung cấp `afterRenderEffect` để thực hiện phần đồng bộ đúng giai đoạn render.

Bài thuộc chương **Effect và side effect**, module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung vào tổ chức trạng thái và sự kiện bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Chủ đề trực tiếp ở đây là **quản lý ghi log, storage hoặc thư viện ngoài qua ranh giới effect**: chọn đúng loại effect, chỉ theo dõi phụ thuộc cần thiết, cleanup tài nguyên, bảo vệ dữ liệu và kiểm thử hành vi.

> **Phiên bản:** các ví dụ ưu tiên Angular hiện đại có `effect`, `afterRenderEffect`, Signals và RxJS interop. Tài liệu API hiện hành đánh dấu `effect` stable từ Angular v20.0. Lịch thực thi root/component effect và chữ ký các API render đã thay đổi qua một số phiên bản; hãy kiểm tra `@angular/core` thực cài và tài liệu tương ứng trước khi áp dụng nguyên xi. Không có thông tin phiên bản dự án cụ thể trong đề bài.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Vạch ranh giới giữa **source state**, **derived state**, **render** và **side effect**; nhận ra lúc nào `computed`/`linkedSignal` tốt hơn `effect`.
2. Giải thích việc effect chạy ít nhất một lần, theo dõi Signal được đọc **động** và chạy lại theo lịch của Angular, không đồng nghĩa một callback tức thì cho mọi lần `set()`.
3. Dùng `untracked` ngăn những Signal chỉ được logger/adapter đọc tình cờ trở thành phụ thuộc của effect.
4. Thiết kế ghi log theo phạm vi đồng ý của người dùng, tránh nhầm **quan sát state hiện tại** với **audit chính xác mọi sự kiện**.
5. Đồng bộ một tùy chọn vô hại sang `localStorage` qua adapter, khôi phục giá trị **trước khi effect đầu tiên ghi**, bảo vệ SSR và xử lý lỗi storage.
6. Dùng `afterRenderEffect` cho thư viện đồ họa cần DOM, phân biệt cập nhật dữ liệu với khởi tạo/hủy instance thư viện.
7. Sử dụng `onCleanup`, `EffectRef.destroy()` và `DestroyRef` theo đúng vòng đời, tránh timer/listener/connection còn sót.
8. Kết hợp `effect` với RxJS `switchMap`, `toSignal` và NgRx Effect mà không tạo vòng dữ liệu hoặc đánh mất các sự kiện bắt buộc được xử lý.
9. Viết kiểm thử xác minh dependency tracking, hiệu ứng khởi tạo, cleanup khi source thay đổi, storage/analytics và destroy component.

## 2. Mô hình: effect là ranh giới ra hệ thống bên ngoài

Hãy tách bốn bước có vai trò khác nhau:

```mermaid
flowchart LR
  EV["Ý định người dùng / HTTP response"] --> SRC["Source: signal / NgRx state"]
  SRC --> DER["computed / selector: dữ liệu dẫn xuất thuần"]
  DER --> VIEW["Template Angular"]
  DER --> E["effect: adapter imperative"]
  E --> LOG["Telemetry / debug logger"]
  E --> STO["Storage"]
  DER --> R["afterRenderEffect: sau render"]
  R --> LIB["Chart / canvas / thư viện ngoài"]
```

Một đường khác dành cho **lệnh bất đồng bộ** như lưu đơn hàng hoặc tải dữ liệu là: *action hoặc query → RxJS flattening/NgRx Effect → API → kết quả/state*. Không nên biến mọi request HTTP thành một `effect()` tùy tiện chỉ vì nó cũng là tác dụng phụ.

| Cần làm | Công cụ thường đúng | Vì sao |
| --- | --- | --- |
| Tính số món trong giỏ | `computed` hoặc NgRx selector | Kết quả thuần, không ghi ra ngoài |
| Cho người dùng chọn mục, tự reset khi nguồn đổi | `linkedSignal` nếu version hỗ trợ | Vừa có quyền ghi vừa phụ thuộc source |
| Hiển thị Observable trong template | `AsyncPipe` hoặc `toSignal` | Sở hữu subscription và thông báo render |
| Ghi trạng thái hiện tại vào logger có kiểm soát | `effect` | Đẩy snapshot Signal sang API imperative |
| Lưu theme/locale vào storage | `effect`, sau khi đọc giá trị ban đầu | Đồng bộ một chiều sang persistence |
| Cập nhật biểu đồ phải có `canvas` đã render | `afterRenderEffect` | Đúng pha tương tác DOM |
| Mở listener theo ID hiện hành và đóng khi ID đổi | `effect(onCleanup)` | Gắn tài nguyên với dependency và scope |
| Tìm kiếm server theo từ khóa mới nhất | `switchMap` | Hủy theo dõi request cũ theo nghiệp vụ |
| Lưu mọi lệnh đặt hàng theo thứ tự | NgRx Effect/RxJS `concatMap` và giao thức server | Không được bỏ thao tác chỉ vì state đổi |
| Audit mọi lần nhấn nút hay mọi lệnh ghi | Event/action stream với ID và xác nhận | Effect không bảo đảm phát riêng cho từng lần `set()` |

**Nguyên tắc kiểm tra:** nếu bỏ `effect` mà vẫn tính được đúng giá trị cần render, phần tính đó phải nằm ngoài effect. Effect chỉ là **adapter cuối**, không phải “bộ não thứ hai” lưu trữ source state.

## 3. Hợp đồng thực thi của `effect()`

Một effect được tạo qua API Angular:

```ts
import { Component, effect, signal } from '@angular/core';

@Component({
  selector: 'app-basic-effect',
  standalone: true,
  template: '<p>{{ count() }}</p>'
})
export class BasicEffectComponent {
  readonly count = signal(0);

  constructor() {
    effect(() => {
      console.log('Count snapshot:', this.count());
    });
  }

  increment(): void {
    this.count.update(n => n + 1);
  }
}
```

Những điểm cần nắm:

- Effect **chạy ít nhất một lần**, kể cả khi chưa có cú nhấn nút nào. Vì vậy logger ở ví dụ có thể ghi snapshot `0` ban đầu.
- Angular theo dõi các Signal thực sự được gọi khi effect chạy; chúng trở thành dependencies của lượt chạy ấy.
- Khi một dependency có thay đổi, Angular **lên lịch** chạy lại effect trong quá trình đồng bộ/change detection. Effect **không phải callback đồng bộ ngay trong `signal.set()`**.
- Một số thay đổi liên tiếp có thể được gom theo quá trình ổn định/scheduling. **Không dựa vào một effect để audit một sự kiện đúng một lần trên từng `set()`**, hoặc nhận mọi trạng thái trung gian.
- Dù callback effect không khai báo `async`, nó cũng không biến tác vụ Promise/HTTP do bạn khởi chạy thành công việc tự được hủy hoặc chờ hoàn tất.

### 3.1. Component/view effect và root effect

Phạm vi injector ảnh hưởng vòng đời và lịch chạy:

| Nơi tạo effect | Phạm vi thường gặp | Vòng đời |
| --- | --- | --- |
| Component/directive hoặc service gắn với component injector | **View/component effect** | Theo component/view tương ứng |
| Service `providedIn: 'root'` hoặc ngữ cảnh ngoài cây component | **Root effect** | Theo application/root injector |
| Effect tạo bằng `{ injector: someInjector }` | Theo injector được chọn | Phải đảm bảo injector còn sống và cleanup phù hợp |
| Effect `manualCleanup: true` | Chủ động quản lý | Không tự đăng ký cleanup mặc định; phải gọi `EffectRef.destroy()` |

Trong tài liệu Angular **hiện hành**, view effect chạy trước khi component tương ứng được kiểm tra; root effect được thực thi sớm trong quá trình đồng bộ, trước các component. Một số tài liệu Angular phiên bản cũ mô tả root effect theo microtask; **không viết nghiệp vụ phụ thuộc tuyệt đối vào thứ tự cụ thể giữa effect khác scope**, nhất là khi hỗ trợ nhiều version. Đừng dựa vào việc “effect A chắc chắn chạy ngay trước effect B” để truyền state.

### 3.2. Effect cần injection context

`effect()` thông thường được tạo trong constructor hoặc quá trình khởi tạo field của component/service, nơi `inject(...)` hợp lệ. Nếu muốn tạo sau qua một phương thức, truyền `Injector`:

```ts
import {
  Component,
  effect,
  EffectRef,
  inject,
  Injector,
  signal
} from '@angular/core';

@Component({
  selector: 'app-session-panel',
  standalone: true,
  template: '<p>{{ sessionId() }}</p>'
})
export class SessionPanelComponent {
  private readonly injector = inject(Injector);
  readonly sessionId = signal('S-1');

  private logRef: EffectRef | null = null;

  startLogging(): void {
    if (this.logRef) return;

    this.logRef = effect(
      () => console.log('Session:', this.sessionId()),
      { injector: this.injector }
    );
  }

  stopLogging(): void {
    this.logRef?.destroy();
    this.logRef = null;
  }
}
```

Khi dùng injector của component, effect mặc định vẫn được dọn theo vòng đời component. `stopLogging()` là trường hợp **muốn ngừng sớm hơn destroy**, không phải yêu cầu bắt buộc đối với mọi effect.

## 4. Dependency tracking và `untracked`: tránh phụ thuộc ngầm

Effect không theo dõi mọi Signal trong class; nó chỉ theo dõi những Signal được **đọc trong lần chạy**. Điều này có hai hệ quả: dependencies có thể thay đổi theo nhánh, và code thư viện được gọi bên trong effect có thể vô tình đọc thêm Signal.

### 4.1. Phụ thuộc động

```ts
import { effect, signal } from '@angular/core';

// Giả sử đoạn này nằm trong injection context.
const consent = signal(false);
const pageId = signal('home');

effect(() => {
  if (!consent()) return;

  console.info('Current page:', pageId());
});
```

Khi `consent=false`, effect chỉ đọc `consent`, chưa đọc `pageId`. Thay trang trong khi chưa đồng ý **không cần** ghi log. Khi consent đổi true, effect đọc page hiện hành và bắt đầu theo dõi pageId. Khi consent lại false, dependency vào pageId không còn cần thiết trong lượt chạy mới.

**Cảnh báo:** khi consent chuyển true, effect có thể ghi một snapshot hiện hành dù không vừa có sự kiện chuyển trang. Nếu nghiệp vụ là ghi nhận **mỗi lần chuyển trang** chứ không phải snapshot, nên dùng router event/action stream và chính sách consent ở đường phát sự kiện.

### 4.2. Một logger ngoài có thể tạo dependency không mong muốn

```ts
import { effect, untracked } from '@angular/core';

// Giả định analytics.record() có thể đọc một Signal nội bộ.
effect(() => {
  const page = pageId();

  untracked(() => {
    analytics.record('page_state', { page });
  });
});
```

`untracked` bảo đảm các Signal được đọc **trong lúc gọi adapter** không trở thành dependency mới của effect. Nếu bỏ nó, một thay đổi cấu hình logger có thể khiến effect log lại dù page không đổi.

Không dùng `untracked` để che một dependency thực sự ảnh hưởng tới dữ liệu gửi ra. Nếu payload phải chứa locale, quyền đồng ý hoặc tenant hiện hành, hãy đọc chúng có chủ đích và đưa vào logic tracking; che dependency chỉ khiến snapshot stale.

`untracked` **không phải cơ chế bảo mật, không cấm mutation và không tự ngăn vòng phản hồi**. Nó chỉ kiểm soát việc ghi nhận các lần đọc Signal trong reactive context.

### 4.3. Đọc Signal trước khi gọi hàm bất đồng bộ

```ts
// PHẢN VÍ DỤ: effect chỉ đọc query bên trong timer.
effect(() => {
  setTimeout(() => {
    console.log(query());
  }, 1000);
});
```

Signal `query()` được đọc **sau khi callback effect đồng bộ kết thúc**, nên không nằm trong reactive dependency tracking của lượt effect. Effect trên có thể chỉ chạy một lần và timer không tự dọn. Hãy đọc snapshot trong effect và quản lý timer:

```ts
effect((onCleanup) => {
  const currentQuery = query();

  const timer = setTimeout(() => {
    console.log('Query snapshot:', currentQuery);
  }, 1000);

  onCleanup(() => clearTimeout(timer));
});
```

Khi query đổi và effect chạy lại, timer của lượt cũ được hủy trước khi gắn timer mới. Khi effect bị destroy, cleanup của lượt hiện hành cũng được gọi. Nếu cần **debounce một nguồn sự kiện liên tục**, `toObservable(query).pipe(debounceTime(...))` có thể rõ nghĩa hơn.

## 5. Ghi log có kiểm soát: snapshot khác audit sự kiện

Dùng effect cho logging là hợp lý khi mục tiêu là **quan sát giá trị được hiển thị** hoặc đồng bộ một snapshot ra hệ thống giám sát. Nhưng logging thường có thêm trách nhiệm: consent, khử định danh, tránh dữ liệu bí mật và không lặp vô hạn.

### 5.1. Logging bridge với consent và adapter

```ts
import { Injectable, effect, inject, signal, untracked } from '@angular/core';

export abstract class TelemetryPort {
  abstract record(
    eventName: string,
    payload: Readonly<Record<string, string>>
  ): void;
}

// Ứng dụng phải provide TelemetryPort bằng một adapter thực tế.
@Injectable({ providedIn: 'root' })
export class PageTelemetryState {
  private readonly telemetry = inject(TelemetryPort);

  readonly consent = signal(false);
  readonly pageCode = signal('home');

  constructor() {
    effect(() => {
      const allowed = this.consent();

      if (!allowed) return;

      const page = this.pageCode();

      untracked(() => {
        try {
          this.telemetry.record('page_snapshot', { page });
        } catch {
          // Không để lỗi logging phá vỡ thao tác của người dùng.
          // Adapter production phải tự ghi nhận/thống kê lỗi phù hợp.
        }
      });
    });
  }
}
```

Điểm quan trọng:

1. Chỉ một nguồn có quyền ghi `pageCode` và `consent`. Logger không sửa lại state.
2. Nhánh false không đọc page nên không tự log khi người dùng chưa consent.
3. `untracked` ngăn Signal nội bộ của `TelemetryPort` trở thành dependency ngoài ý muốn.
4. Try/catch xử lý **lỗi đồng bộ** của adapter. Nếu adapter trả Promise, cần bắt rejection trong adapter hoặc ở một pipeline bất đồng bộ; try/catch đồng bộ không chặn Promise rejection.
5. Chỉ gửi mã trang không định danh; không log email, token, nội dung biểu mẫu hoặc dữ liệu nhạy cảm không cần thiết.
6. Nếu `TelemetryPort` là root service, effect này sống theo root injector; có thể dùng component-level provider nếu logging chỉ nên sống cùng một view.

**Chú ý về consent:** nếu người dùng thu hồi consent, phải bảo đảm **đường gửi telemetry thật** cũng kiểm tra consent tại thời điểm gửi, kể cả request đã nằm trong queue. Chỉ ngừng effect sau khi state đổi không tự xóa những event đã ghi vào queue của SDK.

### 5.2. Khi nào **không** dùng effect để ghi log?

Hãy phân biệt hai yêu cầu:

- “Ghi trạng thái trang được người dùng nhìn thấy lúc graph ổn định” → effect có thể phù hợp.
- “Ghi **mọi lần** người dùng nhấn nút đặt hàng, đúng một lần theo ID, kể cả hai lần nhấn liên tiếp giống hệt nhau” → effect theo Signal `lastOrderId` **không đủ**.

Vì effect có lần chạy khởi tạo, có thể gộp các cập nhật gần nhau và không đảm bảo mỗi lần gán cùng giá trị tạo một emission riêng, nó không phù hợp làm **event log/audit bất biến**. Với nghiệp vụ bắt buộc không mất sự kiện, hãy dùng action stream/NgRx Effects hoặc hàng đợi có xác nhận, request ID và chính sách idempotency từ server.

```ts
// Phù hợp hơn cho telemetry của từng sự kiện có ID:
readonly purchaseClicks$ = new Subject<{ requestId: string }>();

readonly purchaseAudit$ = this.purchaseClicks$.pipe(
  concatMap(({ requestId }) =>
    this.auditApi.recordClick(requestId).pipe(
      map(() => ({ requestId, ok: true as const })),
      catchError(() =>
        of({ requestId, ok: false as const })
      )
    )
  )
);
```

Đây là đoạn minh họa trong service có `auditApi`, imports RxJS tương ứng. **Chỉ định nghĩa Observable chưa khiến side effect chạy**; cần một subscriber hoặc consumer/effect sở hữu luồng và teardown. Khi yêu cầu audit mang tính pháp lý hoặc giao dịch, cần giải pháp server-side đáng tin cậy; một `Subject`/subscription trong trình duyệt không bảo đảm lưu mọi event qua refresh/crash.

### 5.3. Không log trong `computed()`

```ts
// PHẢN VÍ DỤ: computed có side effect, phụ thuộc việc có ai đọc.
readonly total = computed(() => {
  this.telemetry.record('total', { value: String(this.price()) });
  return this.price() * this.quantity();
});
```

`computed` lazy và memoized: không ai đọc thì không log; đọc lại khi cache hợp lệ thì không log; quan hệ phụ thuộc có thể thay đổi. Hãy giữ `total` thuần, rồi dùng effect riêng nếu cần đồng bộ snapshot tổng ra hệ thống ngoài.

## 6. Đồng bộ storage: khôi phục trước, ghi sau

`localStorage` và `sessionStorage` là API imperative. Có thể dùng effect để ghi một giá trị tùy chọn không nhạy cảm như theme; nhưng **khởi tạo state từ storage phải có trật tự**.

### 6.1. Vòng ghi đè ban đầu dễ mắc

```ts
// PHẢN VÍ DỤ: mặc định light được ghi trước khi phục hồi dark.
readonly theme = signal<'light' | 'dark'>('light');

constructor() {
  effect(() => localStorage.setItem('theme', this.theme()));
  // Một tác vụ restore bất đồng bộ sau đây có thể đã quá muộn.
}
```

Nếu người dùng từng chọn `dark`, effect đầu tiên có thể ghi `light` vào storage, đè giá trị họ muốn giữ. Ngoài ra, `window.localStorage` không tồn tại khi server-side rendering (SSR), và thao tác đọc/ghi storage có thể ném `SecurityError` hoặc `QuotaExceededError`.

Giải pháp là **tạo source Signal từ giá trị đã đọc/validate**, rồi mới đăng ký effect đồng bộ một chiều. Với SSR và test, nên bọc storage sau một adapter có thể thay thế.

### 6.2. Một adapter storage có bảo vệ môi trường

```ts
import { isPlatformBrowser } from '@angular/common';
import {
  Injectable,
  InjectionToken,
  PLATFORM_ID,
  computed,
  effect,
  inject,
  signal,
  untracked
} from '@angular/core';

type Theme = 'light' | 'dark';

interface PreferenceStorage {
  read(key: string): string | null;
  write(key: string, value: string): void;
}

export const PREFERENCE_STORAGE =
  new InjectionToken<PreferenceStorage | null>(
    'PREFERENCE_STORAGE',
    {
      providedIn: 'root',
      factory: () => {
        // Chỉ tham chiếu window trong nhánh browser thực sự.
        if (!isPlatformBrowser(inject(PLATFORM_ID))) {
          return null;
        }

        return {
          read: key => window.localStorage.getItem(key),
          write: (key, value) =>
            window.localStorage.setItem(key, value)
        };
      }
    }
  );

const THEME_KEY = 'ui.theme.v1';

@Injectable({ providedIn: 'root' })
export class ThemePreferences {
  private readonly storage = inject(PREFERENCE_STORAGE);

  readonly theme = signal<Theme>(this.restoreTheme());
  readonly isDark = computed(() => this.theme() === 'dark');

  constructor() {
    effect(() => {
      const currentTheme = this.theme();

      if (!this.storage) return;

      untracked(() => {
        try {
          this.storage!.write(THEME_KEY, currentTheme);
        } catch {
          // Không làm hỏng UI vì storage bị chặn/hết quota.
          // Có thể báo trạng thái lỗi lưu tùy chọn riêng nếu cần.
        }
      });
    });
  }

  chooseTheme(next: Theme): void {
    this.theme.set(next);
  }

  private restoreTheme(): Theme {
    if (!this.storage) return 'light';

    try {
      const raw = this.storage.read(THEME_KEY);
      return raw === 'dark' ? 'dark' : 'light';
    } catch {
      return 'light';
    }
  }
}
```

Trong ví dụ:

- `restoreTheme()` đọc/kiểm tra giá trị ban đầu **trước khi constructor đăng ký effect**; không có vòng “đọc rồi ghi lại Signal” trong effect.
- `theme` là **nguồn có quyền ghi** qua `chooseTheme`; `isDark` là derived state thuần.
- `effect` chỉ làm nhiệm vụ ghi snapshot sang storage. Không cần effect thứ hai đọc storage rồi `theme.set(...)` sau mỗi lần ghi.
- Adapter trả `null` trên server, nên không truy cập `window` trong SSR. Try/catch bảo vệ cả trường hợp browser từ chối sử dụng storage.
- `PREFERENCE_STORAGE` có thể được thay bằng fake adapter qua DI trong test; không cần chạm vào storage thật.
- Root service có vòng đời lâu; nó phù hợp với theme chung cho ứng dụng, **không mặc định phù hợp với dữ liệu riêng tư của phiên đăng nhập**.

**Không lưu access token, refresh token, số thẻ, thông tin cá nhân nhạy cảm hay dữ liệu theo tenant vào ví dụ storage này.** Những giá trị đó cần kiến trúc xác thực và bảo vệ dữ liệu riêng. Storage trong trình duyệt có rủi ro từ XSS và không nên trở thành nguồn kiểm tra quyền truy cập.

### 6.3. Khi dữ liệu có phiên bản hoặc schema

Đối với một object preference không bí mật:

```ts
interface SavedPreferencesV1 {
  version: 1;
  density: 'comfortable' | 'compact';
  sidebarOpen: boolean;
}

function decodePreferences(raw: string | null): SavedPreferencesV1 {
  if (!raw) {
    return {
      version: 1,
      density: 'comfortable',
      sidebarOpen: true
    };
  }

  try {
    const unknownValue: unknown = JSON.parse(raw);

    if (
      typeof unknownValue === 'object' &&
      unknownValue !== null &&
      'version' in unknownValue &&
      unknownValue.version === 1 &&
      'density' in unknownValue &&
      (
        unknownValue.density === 'comfortable' ||
        unknownValue.density === 'compact'
      ) &&
      'sidebarOpen' in unknownValue &&
      typeof unknownValue.sidebarOpen === 'boolean'
    ) {
      return {
        version: 1,
        density: unknownValue.density,
        sidebarOpen: unknownValue.sidebarOpen
      };
    }
  } catch {
    // Storage chứa JSON không hợp lệ.
  }

  return {
    version: 1,
    density: 'comfortable',
    sidebarOpen: true
  };
}
```

**TypeScript không tự validate JSON runtime**. Cần kiểm tra schema hoặc dùng validation library; không cast `JSON.parse(raw) as SavedPreferencesV1` rồi tin nội dung. Khi version đổi, thiết kế migration hoặc fallback, không âm thầm dùng cấu trúc khác phiên bản.

### 6.4. Storage event giữa nhiều tab: tránh vòng đồng bộ hai chiều

Browser có thể phát `storage` event ở **các browsing context khác cùng origin**, không phải ở tab đã gọi `setItem`. Nếu cần đồng bộ theme giữa tab, thiết kế **một listener có cleanup** để nhận giá trị hợp lệ rồi cập nhật source:

```ts
// Đặt trong service/browser adapter có lifecycle rõ.
const onStorage = (event: StorageEvent) => {
  if (event.key !== THEME_KEY) return;
  if (event.newValue !== 'dark' && event.newValue !== 'light') {
    return;
  }

  if (this.theme() !== event.newValue) {
    this.theme.set(event.newValue);
  }
};

window.addEventListener('storage', onStorage);
destroyRef.onDestroy(() =>
  window.removeEventListener('storage', onStorage)
);
```

Đoạn trên giả định code chỉ chạy ở browser và `DestroyRef` đã được inject, không phải ví dụ thực thi độc lập trên server. So sánh bằng nhau tránh ghi thừa. Nếu sau đó effect ghi theme sang storage, event không phản xạ về chính tab ghi; tuy nhiên với BroadcastChannel hay SDK có thông báo hai chiều, phải thiết kế version/nguồn gốc sự kiện để tránh ping-pong.

**Lưu ý SSR/hydration:** nếu server render theme mặc định còn browser khôi phục `dark` trước hydration, giao diện có thể lệch ban đầu. Với trạng thái ảnh hưởng markup/hydration, cần một chiến lược khởi tạo nhất quán hoặc áp dụng phần thay đổi chỉ ở browser sau hydration tùy mục tiêu UX.

## 7. Thư viện ngoài thao tác DOM: `effect` khác `afterRenderEffect`

Một SDK biểu đồ thường đòi một `canvas`/container đã được Angular render. `effect` thông thường không phải chỗ chắc chắn DOM **đã được commit xong**, vì nó có thể chạy trước lượt cập nhật DOM. Với thao tác DOM và layout, Angular hiện đại có `afterRenderEffect`, thực thi sau khi render trên browser.

### 7.1. Chọn đúng API theo công việc

| Việc tích hợp | API phù hợp |
| --- | --- |
| Đồng bộ giá trị được tính sang adapter không cần DOM | `effect` |
| Khởi tạo widget một lần sau render | `afterNextRender` hoặc khởi tạo lần đầu trong một `afterRenderEffect` phù hợp |
| Cập nhật chart khi Signal đổi, cần DOM đã render | `afterRenderEffect` |
| Đọc kích thước DOM | Pha `read`; hoặc `ResizeObserver` nếu đúng mục tiêu |
| Ghi style/canvas/série dữ liệu | Pha `write` |
| Phá hủy instance widget khi component destroy | `DestroyRef.onDestroy` hoặc cleanup được sở hữu đúng chỗ |
| Theo dõi thay đổi kích thước phần tử | `ResizeObserver` với teardown, không polling effect vô hạn |

`afterRenderEffect` hỗ trợ các pha: `earlyRead`, `write`, `mixedReadWrite` và `read`. Mặc định không chỉ rõ pha có thể rơi vào `mixedReadWrite`, dễ gây đọc/ghi layout lẫn lộn. Ưu tiên `write` cho cập nhật ngoài và `read` khi cần đo kích thước; không đọc layout trong `write`.

### 7.2. Ví dụ chart adapter với vòng đời rõ ràng

Giả sử một thư viện ngoài cung cấp hàm `createExternalChart(canvas)`, trả object có `replaceSeries` và `destroy`. Đây là **cổng adapter**; mỗi thư viện cụ thể (Chart.js, D3...) có chữ ký riêng và phải được bọc thích hợp.

```ts
import {
  Component,
  DestroyRef,
  ElementRef,
  afterRenderEffect,
  inject,
  input,
  viewChild
} from '@angular/core';

interface ExternalChart {
  replaceSeries(values: readonly number[]): void;
  destroy(): void;
}

// Adapter này do module tích hợp thư viện thực sự cung cấp.
declare function createExternalChart(
  canvas: HTMLCanvasElement
): ExternalChart;

@Component({
  selector: 'app-metric-chart',
  standalone: true,
  template: '<canvas #chartCanvas></canvas>'
})
export class MetricChartComponent {
  readonly values = input.required<readonly number[]>();

  private readonly canvas =
    viewChild.required<ElementRef<HTMLCanvasElement>>('chartCanvas');
  private readonly destroyRef = inject(DestroyRef);
  private chart: ExternalChart | null = null;

  constructor() {
    afterRenderEffect({
      write: () => {
        const values = this.values();
        const host = this.canvas().nativeElement;

        // Chỉ tạo một lần cho instance component này.
        this.chart ??= createExternalChart(host);
        this.chart.replaceSeries(values);
      }
    });

    // Không destroy/recreate chart mỗi khi data thay đổi.
    this.destroyRef.onDestroy(() => {
      this.chart?.destroy();
      this.chart = null;
    });
  }
}
```

Những điểm cần phân biệt:

1. `values()` là Signal input được theo dõi. Khi nó đổi, pha write của `afterRenderEffect` có thể chạy lại sau render.
2. `createExternalChart` chỉ được gọi khi chưa có instance. Không tạo chart mới theo mọi emission và không giữ reference vào DOM của component đã destroy.
3. `DestroyRef` đảm bảo `destroy()` của SDK được gọi theo vòng đời component. Không nhầm `onCleanup` mỗi lần effect chạy lại với **destroy widget cuối cùng** nếu cùng widget được reuse qua nhiều update.
4. `afterRenderEffect` chỉ chạy trên browser, không render chart qua Canvas vào HTML SSR. Nếu library phải dùng API trình duyệt **ngay lúc import**, cần dynamic loading/adapter phù hợp và bảo vệ SSR ở tầng module, không chỉ dựa vào callback.
5. Không tự sửa cây DOM Angular quản lý bằng những thao tác dẫn đến hydration mismatch. Với widget phức tạp, tạo vùng host riêng và phối hợp với hướng dẫn hydration của Angular.

### 7.3. Tại sao không làm thế này?

```ts
// PHẢN VÍ DỤ: mọi lần chartData đổi đều tạo widget mới.
effect(() => {
  const data = this.chartData();
  const canvas = document.querySelector('canvas')!;
  new ExternalChartLibrary(canvas, data);
});
```

Code này có thể chạy trước khi DOM sẵn sàng, dùng nhầm `canvas` của component khác, không hủy widget cũ và truy cập `document` không an toàn với SSR. Dù biểu đồ “nhìn có vẻ chạy”, listener/timer/instance thư viện có thể tích tụ.

Nếu lib cần cleanup một **đăng ký tùy biến theo data**, dùng `onCleanup` ở pha phù hợp; nếu chỉ cần thay dữ liệu trên widget cố định, gọi phương thức update như ví dụ ở trên.

## 8. Cleanup đúng: effect chạy lại và effect bị destroy

Trong Angular, một effect có thể chạy nhiều lần. Mỗi lần chạy có thể tạo tài nguyên cần dọn: timer, listener, subscription hoặc connection tới SDK. Callback `onCleanup` được đăng ký **ngay trong lượt effect đang tạo tài nguyên**, và được gọi trước lần chạy tiếp theo hoặc khi effect bị destroy.

### 8.1. Listener theo workspace hiện hành

```ts
import { Component, effect, inject, signal } from '@angular/core';

interface LiveFeed {
  listen(
    workspaceId: string,
    onMessage: (text: string) => void
  ): () => void;
}

export abstract class LiveFeedPort implements LiveFeed {
  abstract listen(
    workspaceId: string,
    onMessage: (text: string) => void
  ): () => void;
}

@Component({
  selector: 'app-live-feed',
  standalone: true,
  template: '<p>{{ lastMessage() }}</p>'
})
export class LiveFeedComponent {
  private readonly feed = inject(LiveFeedPort);

  readonly workspaceId = signal('W-A');
  readonly lastMessage = signal('Chưa có thông báo');

  constructor() {
    effect((onCleanup) => {
      const workspace = this.workspaceId();

      const unsubscribe = this.feed.listen(
        workspace,
        text => {
          // Guard bổ sung nếu nguồn ngoài giao tin cũ quá muộn.
          if (this.workspaceId() !== workspace) return;
          this.lastMessage.set(text);
        }
      );

      onCleanup(() => unsubscribe());
    });
  }
}
```

Luồng khi `workspaceId` đổi từ W-A sang W-B:

```text
Trạng thái đầu       workspaceId = W-A
Effect chạy           feed.listen('W-A') -> unsubscribeA
Người dùng đổi        workspaceId.set('W-B')
Effect được lên lịch  cleanupA() -> feed.listen('W-B')
Component destroy     cleanupB()
```

**Nguồn sự thật** là `workspaceId`. Effect tạo/đóng một kết nối phụ thuộc workspace; callback từ feed cập nhật `lastMessage` (state nhận dữ liệu), nhưng effect không đọc `lastMessage` nên không có đường vòng `lastMessage → listen → lastMessage`. Guard workspace làm rõ việc bỏ thông điệp cũ nếu thư viện giao callback bất đồng bộ gần lúc chuyển nguồn.

Với WebSocket thật, việc unsubscribe listener không nhất thiết đóng một kết nối được **chia sẻ** bởi nhiều màn hình; adapter quyết định teardown connection khi còn hay không còn consumer.

### 8.2. Timer được dọn khi source đổi

```ts
import { effect } from '@angular/core';

// Trong injection context, currentSession là Signal.
effect((onCleanup) => {
  const sessionId = currentSession();

  const timer = setInterval(() => {
    monitor.ping(sessionId);
  }, 5_000);

  onCleanup(() => clearInterval(timer));
});
```

Với timer trên, lần chạy lại sẽ dọn timer thuộc session cũ. Nhưng điều này **không bảo đảm ping nào cũng được gửi/được server xử lý**. Nếu đây là heartbeat quan trọng, cần protocol giám sát, retry và cancellation phù hợp; đừng chỉ trông chờ `setInterval`.

### 8.3. Khi callback bất đồng bộ bắt đầu trong effect

```ts
// Mẫu kiểm soát resource imperative có hỗ trợ AbortSignal.
effect((onCleanup) => {
  const itemId = selectedId();
  const controller = new AbortController();

  void previewClient
    .load(itemId, { signal: controller.signal })
    .then(preview => {
      if (controller.signal.aborted) return;
      previewAdapter.show(preview);
    })
    .catch(error => {
      if (controller.signal.aborted) return;
      diagnosticReporter.capture(error);
    });

  onCleanup(() => controller.abort());
});
```

Đây là **ví dụ giao tiếp với API imperative** có hỗ trợ abort. `onCleanup` gọi abort khi effect chạy lại/destroy, nhưng không bảo đảm request phía server đã rollback. Với nhiều request cần latest-only/caching/retry/error state, một pipeline `switchMap` trong RxJS thường dễ kiểm thử và biểu diễn cạnh tranh rõ hơn. Cần phân biệt lỗi chủ động hủy với lỗi mạng để không ghi nhận sai telemetry.

**Không viết `effect(async () => { await request(); ... })` rồi mặc định Angular sẽ chờ Promise, tuần tự hóa các lượt chạy hoặc bắt rejection**. Tác vụ async phải có chủ sở hữu, cleanup và cơ chế xử lý lỗi riêng.

## 9. Tránh vòng phản hồi và lan truyền state bằng `effect`

Một anti-pattern phổ biến là dùng writable Signals để giữ những con số vốn tính được từ nhau:

```ts
import { effect, signal } from '@angular/core';

const quantity = signal(2);
const total = signal(0);

// PHẢN VÍ DỤ: derived value bị copy sang writable state.
effect(() => {
  total.set(quantity() * 100);
});

// Ở nơi khác, tác vụ khác lại ghi ngược quantity từ total.
effect(() => {
  quantity.set(total() / 100);
});
```

Đồ thị feedback:

```mermaid
flowchart LR
  Q["quantity: writable"] --> E1["effect 1: set total"]
  E1 --> T["total: writable"]
  T --> E2["effect 2: set quantity"]
  E2 --> Q
```

Một thay đổi nhỏ ở rounding, validation hay thứ tự schedule có thể gây nhiều vòng chạy, trạng thái trung gian không nhất quán hoặc cập nhật không cần thiết. Mặc dù Angular hiện đại cho phép ghi Signal trong effect, **được phép ghi không có nghĩa là cách thiết kế đúng**.

Giải pháp:

```ts
import { computed, signal } from '@angular/core';

const quantity = signal(2);
const unitPrice = signal(100);
const total = computed(() => quantity() * unitPrice());

function userChangedQuantity(raw: number): void {
  quantity.set(Math.max(0, Math.trunc(raw)));
}
```

Dữ liệu đi một chiều: user action → source `quantity` → `computed total` → UI. Nếu cần gửi tổng tiền sang một SDK, tạo effect **đọc total nhưng không ghi ngược quantity**.

### 9.1. Không set Signal trong `computed` để “sửa dữ liệu”

```ts
// PHẢN VÍ DỤ: pure derivation bị trộn side effect.
const visibleQuantity = computed(() => {
  if (quantity() < 1) {
    quantity.set(1);
  }
  return quantity();
});
```

Chuẩn hóa ở **đường ghi**, không ở phép tính được Angular gọi khi cần đọc. `computed` và template được xem là reactive context để tính/hiển thị; Angular có thể từ chối write ở những context không hợp lệ. Dù có dùng `untracked` để tránh tracking, viết vào source trong derivation vẫn không trở thành kiến trúc tốt.

### 9.2. Effect không phải nơi dispatch action lặp vô điều kiện

```ts
// PHẢN VÍ DỤ: effect đọc selector rồi dispatch action
// cập nhật chính state mà selector phụ thuộc.
effect(() => {
  const count = cartCount();
  store.dispatch(CartActions.countCalculated({ count }));
});
```

Nếu action làm thay đổi dữ liệu nguồn của `cartCount()`, có nguy cơ vòng `selector → effect → dispatch → reducer → selector`. Đưa count vào NgRx selector/Signal `computed`; chỉ dispatch action do **ý định người dùng** hoặc do **kết quả tác vụ** có hợp đồng rõ ràng.

### 9.3. Cách phát hiện vòng phụ thuộc ngầm

Khi review effect, hãy lần theo các cạnh:

```text
Signal được effect đọc
      ↓
API/adapter được effect gọi
      ↓
Adapter có đọc Signal nào khác không?
Adapter có phát event quay lại để ghi Signal đầu vào không?
Nếu có: có guard/equality/idempotency, một chiều ownership
và quy tắc chặn feedback rõ ràng không?
```

`untracked` có thể giúp ngăn **đọc ngầm**, nhưng không chặn **ghi ngược từ callback ngoài**. Muốn tránh ping-pong với SDK, dùng so sánh giá trị, nguồn gốc event, revision/version hoặc một adapter có đường dữ liệu một chiều.

## 10. RxJS, NgRx Effects và Angular Signal effect khác nhau ra sao?

Cùng được gọi là “effect” nhưng có trách nhiệm khác nhau.

| Cơ chế | Đầu vào | Điều phối | Trường hợp dùng |
| --- | --- | --- | --- |
| Angular `effect()` | Những Signal đã đọc trong lần chạy | Scheduler reactive của Angular | Đồng bộ snapshot sang logger/storage/adapter |
| Angular `afterRenderEffect()` | Signal được đọc trong callback pha render | Sau render, phân chia pha DOM | Cập nhật chart/canvas/thư viện cần DOM |
| RxJS `tap()` | Mỗi emission đi qua pipeline khi có subscription | Theo source/operator scheduler | Quan sát/log một phần của luồng đã có owner |
| RxJS `switchMap/concatMap/mergeMap/exhaustMap` | Event/Observable outer | Quy định hủy, tuần tự, song song, bỏ qua | HTTP và tác vụ async theo ngữ nghĩa |
| NgRx `createEffect()` | Action stream, selector và IO | Do toán tử RxJS trong effect quyết định | Xử lý action, request, phát action kết quả |

### 10.1. Từ Signal truy vấn tới HTTP và quay lại state

Ví dụ tìm sản phẩm, hủy request cũ khi query mới đã phát ra pipeline:

```ts
import {
  Component,
  computed,
  inject,
  signal
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  toObservable,
  toSignal
} from '@angular/core/rxjs-interop';
import {
  catchError,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';

interface Product {
  id: string;
  title: string;
}

type SearchState =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; items: readonly Product[] }
  | { kind: 'error'; query: string };

@Component({
  selector: 'app-product-search',
  standalone: true,
  template: `
    <button (click)="setQuery('angular')">Angular</button>
    <button (click)="setQuery('rxjs')">RxJS</button>
    <p>Số kết quả: {{ count() }}</p>
  `
})
export class ProductSearchComponent {
  private readonly http = inject(HttpClient);

  readonly query = signal('');
  private readonly query$ = toObservable(this.query);

  readonly state = toSignal(
    this.query$.pipe(
      switchMap(query => {
        const normalized = query.trim();

        if (!normalized) {
          return of<SearchState>({ kind: 'idle' });
        }

        return this.http.get<Product[]>('/api/products', {
          params: { q: normalized }
        }).pipe(
          map(items => ({
            kind: 'success' as const,
            query: normalized,
            items
          })),
          catchError(() =>
            of<SearchState>({
              kind: 'error',
              query: normalized
            })
          ),
          startWith({
            kind: 'loading',
            query: normalized
          } as const)
        );
      })
    ),
    { initialValue: { kind: 'idle' } as SearchState }
  );

  readonly count = computed(() => {
    const state = this.state();
    return state.kind === 'success' ? state.items.length : 0;
  });

  setQuery(query: string): void {
    this.query.set(query);
  }
}
```

Luồng có owner rõ ràng:

1. `query` là source được sửa bởi event handler.
2. `toObservable` chuyển Signal sang Observable; sự ổn định/scheduling có thể gom các thay đổi Signal liên tiếp, không bảo đảm mọi intermediate value phát ra như event log.
3. `switchMap` điều phối HTTP latest-only. Khi query mới được emit, subscription request cũ bị hủy theo ngữ nghĩa RxJS.
4. `catchError` nằm **trong inner HTTP**, nên một request lỗi không làm hỏng luồng query dài hạn.
5. `toSignal` cung cấp state cho template; `computed count` là phép tính thuần.
6. **Không cần `effect()` riêng để copy result sang một Signal khác** hoặc để gọi HTTP.

Nếu cần ghi một snapshot thống kê `count` sang SDK bên ngoài, khi đó mới có thể thêm một effect đọc `count()`. Đừng dùng snapshot effect để audit mọi lần query hoặc mọi HTTP attempt; những sự kiện ấy thuộc pipeline/action có ID riêng.

### 10.2. NgRx Effect cho nghiệp vụ bắt buộc xử lý từng action

```ts
import { inject, Injectable } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, concatMap, map, of } from 'rxjs';

@Injectable()
export class OrderEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(OrderApi);

  readonly save$ = createEffect(() =>
    this.actions$.pipe(
      ofType(OrderActions.saveRequested),
      concatMap(({ requestId, command }) =>
        this.api.saveOrder(command, requestId).pipe(
          map(order =>
            OrderActions.saveSucceeded({ requestId, order })
          ),
          catchError(() =>
            of(OrderActions.saveFailed({ requestId }))
          )
        )
      )
    )
  );
}
```

`OrderApi` và `OrderActions` là API ứng dụng giả định đã khai báo payload. `concatMap` đảm bảo các lệnh được xử lý tuần tự theo subscription, nhưng **không bảo đảm server xử lý exactly-once** nếu client crash/retry; nghiệp vụ ghi cần idempotency key và xác nhận từ server. Đây là use case của **NgRx Effect/RxJS**, không phải `effect(() => api.saveOrder(...).subscribe())` đọc một Signal thay đổi.

### 10.3. `tap` cũng phải có owner và cleanup

`tap` không tự subscribe. Nếu pipeline chưa có subscriber, callback logging trong `tap` chưa chạy. Nếu có hai subscriber vào Observable lạnh, callback có thể chạy hai lần. `AsyncPipe`, `toSignal`, NgRx Effect hoặc một subscription với `takeUntilDestroyed` cần xác định ai đang sở hữu.

Do vậy, chọn `tap` để quan sát **mỗi emission của một pipeline cụ thể**; chọn Angular `effect` để đồng bộ **snapshot Signal hiện hành** với API bên ngoài. Cả hai không thay thế cơ chế telemetry đáng tin cậy ở backend.

## 11. Vòng đời effect: tránh rò rỉ do root service và manual cleanup

### 11.1. Mặc định Angular dọn effect khi scope bị destroy

Effect tạo trong component thường bị destroy theo component. Effect tạo trong root service sống lâu hơn, có thể đến lúc application kết thúc. Do đó:

- Đồng bộ **theme toàn ứng dụng**: root scope có thể hợp lý.
- Lắng nghe **workspace hiện hành của một panel**: component-scope thường phù hợp hơn.
- Theo dõi một widget canvas: `afterRenderEffect` và `DestroyRef` theo component.
- Đồng bộ dữ liệu theo phiên người dùng trong root: cần **logout/đổi scope** được biểu diễn thành source và cleanup rõ ràng; không mặc định root tự destroy khi user logout.

### 11.2. `manualCleanup` phải có người sở hữu

```ts
import {
  Component,
  DestroyRef,
  EffectRef,
  effect,
  inject,
  signal
} from '@angular/core';

@Component({
  selector: 'app-manual-effect',
  standalone: true,
  template: '<p>{{ key() }}</p>'
})
export class ManualEffectComponent {
  private readonly destroyRef = inject(DestroyRef);
  readonly key = signal('K1');

  private readonly ref: EffectRef;

  constructor() {
    this.ref = effect(() => {
      console.debug('Key:', this.key());
    }, { manualCleanup: true });

    // Vì đã chọn manualCleanup, tự nhận trách nhiệm destroy.
    this.destroyRef.onDestroy(() => this.ref.destroy());
  }

  stopEarlier(): void {
    this.ref.destroy();
  }
}
```

Ví dụ này chỉ để **giải thích quyền sở hữu**. Nếu không có nhu cầu giữ effect vượt lifecycle mặc định, **bỏ `manualCleanup: true`** và để Angular tự dọn là cách tốt hơn. Không tạo effect mới mỗi lần nút bấm được gọi mà không giữ `EffectRef` hoặc cơ chế ngăn tạo trùng.

### 11.3. Hai loại cleanup khác nhau

- **Cleanup mỗi lượt chạy** qua `onCleanup`: tháo listener, hủy timer/subscription thuộc *dependency snapshot cũ*.
- **Destroy của chính effect** qua scope hoặc `EffectRef.destroy()`: đóng hiệu ứng, không còn lần chạy sau và kích hoạt cleanup của lượt hiện hành.

Một widget duy trì cùng instance qua nhiều lần cập nhật **không nên bị destroy ở mỗi lần `afterRenderEffect` chạy lại**. Ngược lại, một listener theo workspace **phải** được thay khi workspace đổi. Hãy quyết định tài nguyên thuộc **lượt chạy** hay thuộc **toàn bộ component** trước khi chọn vị trí teardown.

## 12. SSR, bảo mật và khả năng chịu lỗi ở ranh giới effect

### 12.1. SSR không có cùng API với browser

`effect` là code Angular; một effect chạy ở server có thể gặp môi trường không có `window`, `document` hoặc `localStorage`. Đừng truy cập trực tiếp các API browser trong effect của một root service mà không kiểm tra môi trường. Dùng `PLATFORM_ID`/`isPlatformBrowser` hoặc adapter qua DI để phân tách.

`afterRenderEffect` và các render hook tương ứng chạy ở browser, không phải server. Tuy vậy, thư viện thao tác DOM có thể lỗi **ngay khi import module** trong SSR; cần bảo vệ cả vị trí import/khởi tạo SDK, không chỉ callback render.

### 12.2. Hydration và third-party DOM

Nếu thư viện ngoài tự thêm/xóa node mà Angular đã dùng để hydrate, có thể xuất hiện mismatch. Dùng vùng DOM dành riêng cho widget, khởi tạo sau render theo API đúng version và không tự ý sửa cấu trúc mà Angular sở hữu. Render hooks không phải lời hứa rằng **mọi component chắc chắn đã hydrate xong** tại lúc callback chạy; với ứng dụng SSR/hydration phức tạp cần test thực tế.

### 12.3. Storage không đáng tin và không phải nguồn phân quyền

- Storage có thể bị tắt, hết quota, chứa JSON sai schema hoặc dữ liệu cũ.
- Không ghi token, thông tin tài khoản riêng tư hoặc secret vào telemetry/storage mẫu.
- Cache/preferences theo user cần scope chính xác và clear/reset khi logout; root service không tự mất theo login session.
- Phân quyền phải thực hiện ở server, không dựa vào Signal hay localStorage làm bằng chứng quyền.
- Nếu analytics SDK giữ queue, rút consent cần được xử lý trong adapter/queue chứ không chỉ ở effect.

### 12.4. Backpressure và lỗi adapter

Effect có thể chạy nhiều lần nhưng không phải hàng đợi ghi bền vững. Nếu logger/storage/SDK tốn tài nguyên, có thể cần:

- Chỉ theo dõi Signal thực sự ảnh hưởng tới payload.
- Dùng `computed` tạo snapshot đã chuẩn hóa và so sánh ý nghĩa để tránh ghi thừa.
- Batching/debounce có chủ đích trong adapter hoặc RxJS, không chặn UI.
- Giới hạn queue, xử lý Promise rejection và policy retry không gây request storm.
- Phân biệt lỗi adapter (không thể lưu preference) với lỗi nghiệp vụ chính (người dùng vẫn nên thay theme được).
- Telemetry có sampling và loại bỏ thông tin nhạy cảm, không gửi stack trace hoặc raw object từ form tùy tiện.

**Không “sửa” mọi lỗi adapter bằng `catchError(() => of([]))` trên luồng nghiệp vụ.** Nếu một hiệu ứng tùy chọn thất bại, cô lập lỗi ở ranh giới của hiệu ứng; nếu thao tác ghi là phần bắt buộc của giao dịch, đưa nó vào quy trình action/command có kết quả rõ ràng.

## 13. Kiểm thử effect: xác nhận notification, cleanup và giới hạn

Kiểm thử cần biết **effect được lên lịch**, không mặc định callback chạy đồng bộ ngay khi `signal.set()`. Tài liệu Angular hiện hành khuyến nghị chờ sự ổn định của fixture bằng `await fixture.whenStable()` trong component test; `TestBed.tick()` cũng được cung cấp để thực thi các công việc đồng bộ model/UI cần thiết ở những version hỗ trợ. Với dự án cũ, phải đối chiếu API test theo version.

### 13.1. Test storage qua fake adapter

Bài test này dựa trên service `ThemePreferences` ở mục 6. Fake chỉ giữ dữ liệu bộ nhớ, không truy cập storage browser:

```ts
import { Component, inject } from '@angular/core';
import { TestBed } from '@angular/core/testing';

class MemoryPreferenceStorage implements PreferenceStorage {
  readonly values = new Map<string, string>();
  readonly writes: Array<[string, string]> = [];

  read(key: string): string | null {
    return this.values.get(key) ?? null;
  }

  write(key: string, value: string): void {
    this.values.set(key, value);
    this.writes.push([key, value]);
  }
}

@Component({
  selector: 'app-preferences-host',
  standalone: true,
  template: '<span>{{ preferences.theme() }}</span>'
})
class PreferencesHostComponent {
  readonly preferences = inject(ThemePreferences);
}

it('khôi phục theme trước khi effect ghi và cập nhật khi đổi', async () => {
  const memory = new MemoryPreferenceStorage();
  memory.values.set('ui.theme.v1', 'dark');

  TestBed.configureTestingModule({
    providers: [
      { provide: PREFERENCE_STORAGE, useValue: memory }
    ]
  });

  const fixture = TestBed.createComponent(PreferencesHostComponent);
  await fixture.whenStable();

  const service = fixture.componentInstance.preferences;

  expect(service.theme()).toBe('dark');
  expect(memory.writes.at(-1)).toEqual(['ui.theme.v1', 'dark']);
  expect(fixture.nativeElement.textContent).toContain('dark');

  service.chooseTheme('light');
  await fixture.whenStable();

  expect(memory.writes.at(-1)).toEqual(['ui.theme.v1', 'light']);
  expect(fixture.nativeElement.textContent).toContain('light');

  fixture.destroy();
});
```

Test này đảm bảo lần ghi đầu không đè theme đã lưu bằng giá trị mặc định sai. Trong suite thực tế, tạo TestBed injector/cache service mới theo từng test. Nếu storage báo lỗi, test cần xác nhận UI vẫn thay theme và có state/telemetry báo lỗi lưu preference theo chính sách.

### 13.2. Phụ thuộc động: không log khi chưa consent

```ts
import { Component, effect, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

@Component({
  selector: 'app-logging-probe',
  standalone: true,
  template: ''
})
class LoggingProbeComponent {
  readonly consent = signal(false);
  readonly page = signal('home');
  readonly seen: string[] = [];

  constructor() {
    effect(() => {
      if (!this.consent()) return;
      this.seen.push(this.page());
    });
  }
}

it('chỉ track page khi consent bật', async () => {
  const fixture = TestBed.createComponent(LoggingProbeComponent);
  const host = fixture.componentInstance;

  await fixture.whenStable();

  host.page.set('catalog');
  await fixture.whenStable();
  expect(host.seen).toEqual([]);

  host.consent.set(true);
  await fixture.whenStable();
  expect(host.seen).toEqual(['catalog']);

  host.consent.set(false);
  await fixture.whenStable();

  host.page.set('checkout');
  await fixture.whenStable();
  expect(host.seen).toEqual(['catalog']);

  fixture.destroy();
});
```

Test chứng minh dependency theo nhánh: khi consent false, page không được đọc. Nó **không** chứng minh SDK đã tuân thủ chính sách xóa queue khi thu hồi consent; việc đó cần test adapter riêng.

### 13.3. Cleanup listener theo key và khi destroy

```ts
import { Component, effect, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

class FakeExternalFeed {
  readonly events: string[] = [];

  listen(key: string): () => void {
    this.events.push('subscribe ' + key);

    return () => {
      this.events.push('unsubscribe ' + key);
    };
  }
}

@Component({
  selector: 'app-cleanup-probe',
  standalone: true,
  template: ''
})
class CleanupProbeComponent {
  readonly key = signal('A');
  readonly feed = new FakeExternalFeed();

  constructor() {
    effect((onCleanup) => {
      const current = this.key();
      const stop = this.feed.listen(current);
      onCleanup(stop);
    });
  }
}

it('cleanup trước khi gắn listener mới và khi destroy', async () => {
  const fixture = TestBed.createComponent(CleanupProbeComponent);
  const host = fixture.componentInstance;

  await fixture.whenStable();
  expect(host.feed.events).toEqual(['subscribe A']);

  host.key.set('B');
  await fixture.whenStable();

  expect(host.feed.events).toEqual([
    'subscribe A',
    'unsubscribe A',
    'subscribe B'
  ]);

  fixture.destroy();
  expect(host.feed.events).toEqual([
    'subscribe A',
    'unsubscribe A',
    'subscribe B',
    'unsubscribe B'
  ]);
});
```

Test này kiểm tra **subscription của SDK** mà Angular effect sở hữu. Nếu adapter thật chia sẻ WebSocket, cần test thêm rằng rời một view không làm ngừng kết nối đang phục vụ view khác.

### 13.4. Những ca kiểm thử còn thiếu nếu chỉ test happy path

| Ca | Kỳ vọng |
| --- | --- |
| Effect vừa tạo | Có một lần chạy ban đầu; không giả định “chỉ chạy khi user thay đổi” |
| Nhiều `set()` trước lượt ổn định | Không dùng số lần chạy để suy ra số sự kiện nghiệp vụ |
| Consent false, page đổi | Logger không gửi dữ liệu |
| Consent true rồi đổi page | Snapshot mới được gửi theo lịch effect |
| Adapter logger đọc Signal phụ | `untracked` không làm phụ thuộc ngoài ý muốn |
| Storage chứa theme sai | Dùng fallback đã định, không ném exception vào UI |
| Storage ném `SecurityError`/quota | UI vẫn hoạt động; lưu thất bại được xử lý riêng |
| SSR không có `window` | Adapter không truy cập browser API |
| Component đổi workspace A→B | Cleanup A trước khi subscribe B |
| Component destroy | Cleanup listener/timer và widget destroy đúng một lần |
| Callback async của workspace A đến muộn | Không cập nhật trạng thái đang thuộc B |
| Chart data đổi | Cập nhật instance đang có, không khởi tạo chart lặp |
| Render với hydration | Không tự phá DOM do Angular quản lý |
| HTTP search A đổi sang B | `switchMap` không chuyển response A đến muộn |
| NgRx save action liên tiếp | Được xử lý theo chính sách flattening đã chọn |
| Lỗi logging | Không giả vờ nghiệp vụ chính thất bại hoặc thành công |

**Hai tầng test tách biệt:** kiểm thử Signals/effect về dependency và lifecycle; kiểm thử RxJS/NgRx về ordering, error và cancellation. Một test gọi `fixture.detectChanges()` ép render sau khi sửa plain field không đủ chứng minh app zoneless có notification đúng.

## 14. Bài thực hành: bảng điều khiển có telemetry, preferences và chart

Một trang quản trị Angular có:

- `workspaceId = signal('W-A')`: người dùng có thể đổi workspace sang `'W-B'`.
- `filters = signal({ period: 'week' })`: bộ lọc dữ liệu được sửa bởi người dùng.
- `chartSeries = computed(...)`: dữ liệu số để render chart, được tính từ response hiện hành.
- `theme = signal<'light' | 'dark'>('light')`: preference muốn lưu trong storage.
- `analytics.record(event, payload)`: SDK logger có thể đọc Signal nội bộ và có thể thất bại.
- `chartSdk.create(canvas)`: cần DOM đã render, trả instance có `replaceSeries` và `destroy`.
- `api.loadMetrics(workspaceId, filters)`: HTTP Observable; request của workspace cũ có thể trả sau khi user đổi workspace.
- `userConsent = signal(false)`; người dùng có thể từ chối hoặc thu hồi consent.
- Trang có thể bị đóng giữa lúc HTTP đang tải; ứng dụng hỗ trợ SSR.

Code ban đầu:

```ts
// PHẢN VÍ DỤ rút gọn:
effect(() => {
  localStorage.setItem('theme', theme());
  analytics.record('workspace', { id: workspaceId() });
  chartSdk.create(document.querySelector('canvas')).replaceSeries(
    chartSeries()
  );
  api.loadMetrics(workspaceId(), filters()).subscribe(data => {
    metrics.set(data);
  });
});

effect(() => {
  chartSeriesWritable.set(metrics().map(toPoint));
});
```

### 14.1. Yêu cầu

1. Phân loại từng thao tác theo **nguồn**, **derived state**, **effect imperative**, **after-render effect**, **luồng IO**. Tìm ít nhất **sáu rủi ro** trong code ban đầu.
2. Thiết kế một đồ thị phụ thuộc **không có vòng**: workspace/filters → request → metrics state → chartSeries → chart adapter.
3. Viết đường tải HTTP để workspace A đang tải bị hủy theo dõi khi user đổi B; không để response A đến muộn ghi đè metrics của B.
4. Viết logic restore theme trước khi đăng ký effect lưu storage, có adapter không truy cập `window` ở server.
5. Logging chỉ được gửi khi consent đã bật, chỉ ghi mã workspace không nhạy cảm, không cho Signal nội bộ SDK trở thành dependency ngầm.
6. Chọn `afterRenderEffect` để cập nhật chart khi đã có canvas; đảm bảo mỗi component chỉ có một chart instance được destroy lúc đóng view.
7. Giải thích vì sao effect **không đủ** để ghi mọi cú nhấn nút/transaction theo thứ tự chính xác.
8. Liệt kê kiểm thử cần có cho lỗi storage, consent, workspace đổi nhanh, chart cleanup và SSR.

### 14.2. Tự đối chiếu: kiến trúc phù hợp

Một sơ đồ đáp án:

```mermaid
flowchart LR
  W["workspaceId Signal"] --> Q["toObservable / combineLatest"]
  F["filters Signal"] --> Q
  Q --> S["switchMap: HTTP metrics"]
  S --> STATE["toSignal: LoadState"]
  STATE --> C["computed chartSeries"]
  C --> UI["Angular template"]
  C --> R["afterRenderEffect write"]
  R --> CHART["Chart SDK"]
  T["theme Signal"] --> P["effect persistence"]
  P --> ST["Storage adapter"]
  CONS["consent Signal"] --> L["effect logging snapshot"]
  W --> L
  L --> TEL["Telemetry adapter"]
```

**Ít nhất sáu rủi ro:** truy cập `localStorage` khi SSR; ghi preference mặc định trước khi restore; logging không có consent; logger đọc thêm Signal và gây rerun ngoài ý muốn; tạo chart mới ở mỗi lượt effect, thiếu destroy; truy cập `document.querySelector` khi DOM chưa đúng hoặc chọn nhầm canvas; mở subscription HTTP trong effect nhưng không có teardown, có response cũ ghi đè; dùng writable `chartSeriesWritable` để nhân bản dữ liệu đã suy ra từ metrics.

**Một cách tổ chức state và IO:**

```ts
// Ví dụ định hướng trong component có api đã inject:
readonly workspaceId = signal('W-A');
readonly filters = signal({ period: 'week' as const });

readonly request$ = combineLatest({
  workspaceId: toObservable(this.workspaceId),
  filters: toObservable(this.filters)
});

readonly metricsState = toSignal(
  this.request$.pipe(
    switchMap(({ workspaceId, filters }) =>
      this.api.loadMetrics(workspaceId, filters).pipe(
        map(data => ({ kind: 'success' as const, data })),
        startWith({ kind: 'loading' as const }),
        catchError(() =>
          of({ kind: 'error' as const })
        )
      )
    )
  ),
  { initialValue: { kind: 'loading' } as MetricsState }
);

readonly chartSeries = computed(() => {
  const state = this.metricsState();
  return state.kind === 'success'
    ? state.data.map(point => point.value)
    : [];
});
```

`MetricsState` là union `loading/success/error` với kiểu dữ liệu tương ứng, `api.loadMetrics` và những RxJS imports có trong ứng dụng. `switchMap` quản lý mỗi inner theo workspace/filters; `toSignal` quản lý subscription outer theo injection context. Nếu cần giữ dữ liệu cũ khi loading, state phải phân biệt `stale` chứ không coi kết quả A thuộc workspace B.

**Các ranh giới còn lại:**

- `ThemePreferences`/adapter ở mục 6: restore trước, effect chỉ ghi preference đã validate, không lưu bí mật.
- `PageTelemetryState` ở mục 5: consent false thì không gửi; khi true, logger nhận mã workspace và sử dụng `untracked` để tránh đọc ngầm.
- `MetricChartComponent` ở mục 7: `afterRenderEffect({write:...})` cập nhật chart sau render; `DestroyRef` giải phóng instance khi view chết.
- Nếu cần audit mọi lệnh ghi, dùng action/NgRx Effect hoặc queue đáng tin cậy có request ID và idempotency server, không dùng effect snapshot.

**Các test quan trọng:** (1) workspace A→B rồi response A trả muộn, UI chỉ thấy B; (2) consent false không gọi analytics; (3) storage bị chặn không làm thay đổi UI thất bại; (4) chart tạo một lần, update khi data đổi và destroy một lần; (5) SSR không truy cập `window/document`; (6) logout/scope đổi không còn hiển thị dữ liệu của scope trước.

## 15. Checklist code review và tài liệu tham khảo

Trước khi merge một hiệu ứng Angular, hãy hỏi:

- Giá trị đang xử lý có phải **dẫn xuất thuần** không? Nếu có, tại sao không dùng `computed` hoặc selector?
- Giá trị có thể chỉnh sửa nhưng phụ thuộc source khác không? `linkedSignal` có phù hợp hơn một effect copy state?
- Effect này **đẩy snapshot ra API imperative** hay đang mở thêm một nguồn sự thật thứ hai?
- Có dựa vào giả định effect chạy **đồng bộ sau mỗi `set()`**, hoặc dùng nó làm audit mọi event không?
- Có tính đến lần chạy **khởi tạo** và việc gộp những cập nhật liên tiếp không?
- Các Signal được đọc bên trong logger/adapter có gây **phụ thuộc ngầm** không? `untracked` có dùng đúng nơi không?
- Consent, quyền, thông tin riêng tư và scope người dùng đã được kiểm tra tại đúng thời điểm gửi chưa?
- Storage đã được **restore/validate trước khi ghi**, có version, có bắt lỗi quota/security và bảo vệ SSR chưa?
- Thư viện ngoài cần DOM đã render chưa? Đã dùng `afterRenderEffect`/render hook với pha phù hợp và adapter riêng chưa?
- Tài nguyên do mỗi lượt effect tạo có `onCleanup` không? Instance tồn tại suốt component có `DestroyRef`/destroy riêng không?
- Effect tạo ở root có bị giữ quá lâu sau logout/đổi màn hình không? Có cần đưa xuống component scope?
- Nếu dùng `manualCleanup: true`, ai sở hữu `EffectRef` và gọi `destroy()`? Có leak khi lặp khởi tạo không?
- HTTP/tác vụ bất đồng bộ có dùng RxJS flattening để xử lý latest-only, all, queue hay ignore cho đúng nghiệp vụ không?
- NgRx Effect có giữ logic IO ở effect/action, thay vì dispatch action từ Signal `computed`/effect phản hồi?
- Test có xác minh dependency động, storage fake, cleanup, unsubscribe, DOM sau render và SSR không?
- Đã xác minh API/vòng đời/scheduler theo **phiên bản Angular thực tế** của dự án chưa?

### Tài liệu chính thức để đối chiếu

- [Angular — Side effects for non-reactive APIs](https://angular.dev/guide/signals/effect).
- [Angular — `effect()` API](https://angular.dev/api/core/effect).
- [Angular — `CreateEffectOptions`, `manualCleanup`](https://angular.dev/api/core/CreateEffectOptions).
- [Angular — `afterRenderEffect()` và các pha render](https://angular.dev/api/core/afterRenderEffect).
- [Angular — `afterNextRender()`](https://angular.dev/api/core/afterNextRender).
- [Angular — Signals và phụ thuộc động](https://angular.dev/guide/signals).
- [Angular — Component testing và `whenStable()`](https://angular.dev/guide/testing/components-scenarios).
- [Angular — Hydration](https://angular.dev/guide/hydration).
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop).

**Ghi nhớ:** dùng `computed` cho phép tính **thuần và readonly**; dùng `effect` tiết chế như **ranh giới đẩy snapshot Signal sang logging, storage và adapter imperative**; dùng `afterRenderEffect` khi thư viện cần DOM đã được Angular render. Cleanup tài nguyên theo **lượt chạy** hoặc **vòng đời component** đúng nơi, không để effect làm đường truyền state vòng ngược, và để **RxJS/NgRx** đảm nhận các workflow bất đồng bộ có yêu cầu hủy, tuần tự hoặc bảo đảm từng sự kiện. Ranh giới rõ ràng giúp giao diện nhất quán, tránh rò dữ liệu và dễ kiểm thử.
