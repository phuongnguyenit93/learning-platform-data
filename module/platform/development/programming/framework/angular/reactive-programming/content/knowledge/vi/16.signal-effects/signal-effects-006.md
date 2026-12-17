# Phân biệt effect để đồng bộ hệ thống ngoài với sao chép state

> **Chương:** Effect và side effect  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx; kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Trong Angular, `effect()` theo dõi các Signal được đọc và thực hiện lại một đoạn mã khi các Signal đó thay đổi. Đây là công cụ hữu ích để **đồng bộ trạng thái với một hệ thống nằm ngoài mô hình phản ứng của Angular**: lưu tùy chọn vào `localStorage`, gửi sự kiện ghi log, kết nối thư viện biểu đồ hay quản lý một tài nguyên có API mệnh lệnh. Nhưng nếu sử dụng `effect()` chỉ để chép giá trị từ Signal này sang Signal khác, ứng dụng có thể tạo nhiều nguồn sự thật, cập nhật trễ và vòng lặp khó kiểm soát.

Bài học làm rõ câu hỏi thực hành: **dữ liệu mới là một giá trị dẫn xuất trong Angular, hay một hành động phải thực hiện với thế giới bên ngoài?** Từ đó chọn đúng giữa `computed()`, `linkedSignal()`, phương thức nghiệp vụ, `effect()` và các toán tử RxJS. Các ví dụ gắn với việc đồng bộ/tránh đồng bộ trạng thái, vòng đời đăng ký và kiểm thử trong Angular.

## 1. Phân loại trước khi viết mã

Hãy xem ba yêu cầu sau:

1. Giá đơn hàng và số lượng thay đổi, giao diện phải hiển thị tổng tiền mới.
2. Người dùng chọn một tab; khi danh sách tab đổi, giữ tab cũ nếu còn hợp lệ hoặc chuyển về tab mặc định.
3. Người dùng đổi giao diện sáng/tối; trình duyệt phải lưu lựa chọn vào bộ nhớ cục bộ để phục hồi ở lần mở sau.

Yêu cầu (1) là **dẫn xuất thuần**: `computed()`. Yêu cầu (2) là **trạng thái vừa phụ thuộc nguồn vừa cho phép người dùng chọn**: `linkedSignal()` hoặc một mô hình quản lý lựa chọn tương đương. Yêu cầu (3) là **tác dụng phụ (side effect)**: ứng dụng phải gọi API mệnh lệnh của trình duyệt, nên có thể dùng `effect()`.

| Câu hỏi | Công cụ thường phù hợp | Dấu hiệu |
| --- | --- | --- |
| “Giá trị này tính được từ các Signal khác không?” | `computed()` | Công thức thuần, không cần ghi state mới |
| “Giá trị vừa phụ thuộc nguồn, vừa có thể được người dùng thay đổi?” | `linkedSignal()` | Lựa chọn cần tự kiểm tra lại khi nguồn thay đổi |
| “Người dùng vừa thực hiện một hành động có quy tắc nghiệp vụ?” | Method/action/reducer | Cập nhật state tại thời điểm xác định |
| “Thay đổi Signal cần gọi hệ thống ngoài bằng API mệnh lệnh?” | `effect()` hoặc `afterRenderEffect()` tùy vòng đời render | Lưu storage, logging, điều khiển thư viện không hỗ trợ Signal |
| “Nguồn bất đồng bộ cần hủy request cũ, debounce hoặc xử lý lỗi?” | RxJS `switchMap`, `catchError`, hoặc API resource phù hợp | Có subscription, kết quả HTTP, thời gian, lỗi |

Không phải thao tác nào “xảy ra sau khi trạng thái đổi” cũng nên nằm trong `effect()`. Ví dụ gọi API thanh toán khi người dùng bấm nút nên được điều phối bởi **hành động nghiệp vụ rõ ràng**, thay vì ngầm chạy khi một Signal cờ được bật. Lệnh có hậu quả bên ngoài cần điều kiện, xử lý trùng lặp và lỗi; đặt nó trong `effect()` có thể gây gửi nhiều lần khi dependency thay đổi.

## 2. Hiểu chính xác `effect()` theo dõi và chạy như thế nào

```ts
import { Component, effect, signal } from '@angular/core';

@Component({
  selector: 'app-effect-counter',
  standalone: true,
  template: `
    <p>Số lần: {{ count() }}</p>
    <button (click)="count.update(n => n + 1)">Tăng</button>
  `
})
export class EffectCounterComponent {
  readonly count = signal(0);

  constructor() {
    effect(() => {
      console.log('Số lần hiện tại:', this.count());
    });
  }
}
```

Một `effect()` có các đặc điểm cần nhớ:

- Chạy **ít nhất một lần** trong chu kỳ đồng bộ/thay đổi mà Angular xử lý, kể cả khi chưa có lần cập nhật Signal nào sau khi đăng ký.
- Tự động theo dõi các Signal được **đọc đồng bộ** ở lần chạy gần nhất. Phụ thuộc có thể thay đổi theo nhánh điều kiện.
- Được Angular **lên lịch thực thi** trong quá trình đồng bộ/change detection. Gọi `count.set(1)` không có nghĩa callback effect đã chạy ngay trước câu lệnh kế tiếp.
- Những cập nhật liên tiếp có thể được gộp trước khi effect chạy. Không nên dùng effect làm nhật ký bắt buộc ghi lại **mọi** trạng thái trung gian.
- Có vòng đời gắn với injection context hoặc vòng đời do người viết quản lý; callback có thể đăng ký cleanup khi chạy lại hoặc bị hủy.

```mermaid
flowchart LR
    A[WritableSignal: theme] --> B[computed: nhãn hiển thị]
    A --> C[effect: ghi vào storage]
    B --> D[Template Angular]
    C --> E[localStorage / API ngoài]
    F[Hành động người dùng] --> A
```

`computed` và template là các bên **đọc** để hiển thị trạng thái. `effect` dùng để **đẩy** thông tin sang API bên ngoài; kết quả trả về của effect không phải Signal mới để UI đọc.

### Dependency được theo dõi động

```ts
const enabled = signal(false);
const userId = signal('u-1');

effect(() => {
  if (!enabled()) return;
  console.log('Đang theo dõi người dùng:', userId());
});
```

Khi `enabled()` là `false`, effect không đọc `userId()` nên việc đổi ID **không tự kích hoạt chạy lại**. Khi `enabled()` chuyển thành `true`, effect đọc ID và từ đó bắt đầu theo dõi ID. Trái lại, lúc `enabled()` trở lại `false`, phụ thuộc vào `userId()` bị loại bỏ sau lần chạy mới. Đây là hành vi hữu ích nhưng dễ gây bất ngờ nếu đọc Signal trong nhánh điều kiện vô tình.

Đặc biệt, việc đọc Signal **sau một `await`** không tạo dependency cho phần effect đang chạy, vì ngữ cảnh theo dõi phản ứng chỉ tồn tại trong phần thực thi đồng bộ:

```ts
// Dễ sai: effect không theo dõi theme() vì chỉ đọc sau await.
effect(async () => {
  await externalLibrary.ready();
  externalLibrary.applyTheme(theme());
});

// Rõ hơn: đọc giá trị cần theo dõi trước ranh giới async.
effect(() => {
  const selectedTheme = theme();
  void externalLibrary.ready().then(() => {
    externalLibrary.applyTheme(selectedTheme);
  });
});
```

Ví dụ thứ hai chỉ giải quyết việc **theo dõi dependency**; nếu `ready()` hoàn thành không theo thứ tự, kết quả cũ vẫn có thể ghi đè kết quả mới. Cần phối hợp cleanup, hủy tác vụ hoặc đánh dấu phiên bản để bảo đảm lệnh mới nhất thắng. Không mặc định rằng effect tự hủy Promise cũ.

## 3. Anti-pattern: dùng effect để sao chép một Signal sang Signal khác

Giả sử một màn hình có giá và số lượng:

```ts
import { effect, signal } from '@angular/core';

const unitPrice = signal(120_000);
const quantity = signal(2);
const total = signal(0);

// Anti-pattern: total là bản sao có thể ghi của giá trị suy ra.
effect(() => {
  total.set(unitPrice() * quantity());
});
```

Tại sao không nên chọn cách này?

1. **Hai nơi có thể ghi:** `total.set(5)` vẫn hợp lệ, dù không phù hợp quy tắc `price × quantity`.
2. **Giá trị trễ:** vì effect được lên lịch, đọc `total()` ngay sau `quantity.set(3)` có thể thấy kết quả của lần đồng bộ trước.
3. **Trạng thái trung gian:** UI, validator hoặc callback khác có thể đọc một tổ hợp mà `quantity` đã mới còn `total` vẫn cũ.
4. **Vòng lan truyền:** effect A ghi B, effect B ghi A; thiếu ranh giới dễ gây cập nhật lặp lại, tốn change detection hoặc vòng lỗi.
5. **Khó kiểm thử:** phải kích hoạt vòng chạy effect chỉ để xác nhận một công thức vốn có thể tính đồng bộ.

Hướng sửa:

```ts
import { computed, signal } from '@angular/core';

const unitPrice = signal(120_000);
const quantity = signal(2);

// Chỉ một nguồn sự thật, total là phép dẫn xuất chỉ đọc.
const total = computed(() => unitPrice() * quantity());

console.log(total()); // 240000
quantity.set(3);
console.log(total()); // 360000 ngay khi đọc.
```

`computed()` tính khi được đọc, cache kết quả và làm mất hiệu lực cache khi dependency đổi. Khi đọc sau `quantity.set(3)`, giá trị mới có thể được tính đồng bộ mà không phải chờ một tác vụ effect cập nhật signal khác. Nếu biểu thức cần chia, lọc hay format dữ liệu, hãy xử lý cả trạng thái thiếu dữ liệu hoặc giá trị không hợp lệ trong computed.

### Anti-pattern khác: chép danh sách và bộ đếm

```ts
const tasks = signal<readonly Task[]>([]);
const pendingCount = signal(0);

effect(() => {
  pendingCount.set(tasks().filter(task => !task.done).length);
});
```

Đây vẫn là hai nguồn sự thật. Cách phù hợp:

```ts
const pendingCount = computed(
  () => tasks().filter(task => !task.done).length
);
```

Nếu phép dẫn xuất đắt, hãy tối ưu thuật toán, thay đổi mô hình dữ liệu hoặc dùng memoization của computed; việc thêm một writable signal rồi tự đồng bộ bằng effect thường không giải quyết vấn đề gốc.

## 4. Trường hợp được phép thay đổi thủ công: dùng `linkedSignal()`

Một danh sách tab được cung cấp từ server. Người dùng có thể chọn tab khác, nhưng khi danh sách đổi, tab đang chọn phải còn hợp lệ. Đây không phải phép dẫn xuất thuần vì nó có thao tác ghi trực tiếp của người dùng. Tuy vậy, cũng không cần effect chép dữ liệu vào signal.

```ts
import { linkedSignal, signal } from '@angular/core';

const tabs = signal<readonly string[]>(['Tổng quan', 'Thống kê']);

const selectedTab = linkedSignal<readonly string[], string | null>({
  source: tabs,
  computation: (available, previous) => {
    const last = previous?.value;
    if (last !== null && last !== undefined && available.includes(last)) {
      return last;
    }
    return available[0] ?? null;
  }
});

selectedTab.set('Thống kê');
tabs.set(['Thống kê', 'Cài đặt']);
console.log(selectedTab()); // 'Thống kê' vẫn hợp lệ.

tabs.set(['Tổng quan']);
console.log(selectedTab()); // 'Tổng quan' theo quy tắc fallback.
```

`linkedSignal()` tạo một writable state phụ thuộc nguồn và có thể được hiệu chỉnh khi nguồn đổi, rất phù hợp cho lựa chọn có thể ghi. Khi thiết kế component/store, vẫn nên giữ linked signal riêng tư và expose `asReadonly()` nếu consumer chỉ nên chọn thông qua method như `selectTab(id)`.

**Quy tắc lựa chọn nhanh:** chỉ muốn tính lại một giá trị → `computed`; muốn người dùng chỉnh giá trị và tự sửa theo nguồn → `linkedSignal`; muốn gọi API bên ngoài khi trạng thái đổi → `effect`.

## 5. Ví dụ đúng: đồng bộ theme với `localStorage`

`localStorage` không nhận trực tiếp Signal, cũng không theo dõi thay đổi của Angular. Ta cần **một cầu nối** gọi API `setItem()` khi theme thay đổi. Dùng DI để tách API trình duyệt khỏi store giúp test không phải phụ thuộc browser, đồng thời có thể xử lý SSR hoặc trường hợp storage bị chặn.

### 5.1. Tạo adapter cho hệ thống ngoài

```ts
import { isPlatformBrowser } from '@angular/common';
import {
  InjectionToken, PLATFORM_ID, inject
} from '@angular/core';

export type Theme = 'light' | 'dark';

export interface ThemePersistence {
  read(): Theme | null;
  write(value: Theme): void;
}

export const THEME_PERSISTENCE =
  new InjectionToken<ThemePersistence>('THEME_PERSISTENCE', {
    providedIn: 'root',
    factory: () => {
      const platformId = inject(PLATFORM_ID);
      const inBrowser = isPlatformBrowser(platformId);
      const key = 'app.theme';

      return {
        read(): Theme | null {
          if (!inBrowser) return null;
          try {
            const value = globalThis.localStorage.getItem(key);
            return value === 'light' || value === 'dark' ? value : null;
          } catch {
            // Storage có thể bị vô hiệu hóa trong trình duyệt.
            return null;
          }
        },

        write(value: Theme): void {
          if (!inBrowser) return;
          try {
            globalThis.localStorage.setItem(key, value);
          } catch {
            // Ứng dụng vẫn hoạt động dù không lưu được tùy chọn.
          }
        }
      };
    }
  });
```

Adapter biết chi tiết của trình duyệt và thực hiện kiểm tra đầu vào khi đọc. `ThemePersistence` có thể được thay bằng fake trong unit test. `isPlatformBrowser` tránh truy cập `localStorage` trên server, nhưng nếu ứng dụng chạy SSR/hydration, vẫn cần thiết kế cách đồng bộ theme ban đầu để giao diện server và client không chớp hoặc lệch nhau.

### 5.2. Store sở hữu state, effect chỉ ghi ra ngoài

```ts
import { Injectable, computed, effect, inject, signal, untracked } from '@angular/core';
import { THEME_PERSISTENCE, Theme, ThemePersistence } from './theme-persistence';

@Injectable({ providedIn: 'root' })
export class AppearanceStore {
  private readonly persistence: ThemePersistence = inject(THEME_PERSISTENCE);
  private readonly _theme = signal<Theme>(
    this.persistence.read() ?? 'light'
  );

  readonly theme = this._theme.asReadonly();
  readonly themeLabel = computed(
    () => this.theme() === 'dark' ? 'Giao diện tối' : 'Giao diện sáng'
  );

  // Bridge: Signal -> hệ thống ngoài.
  private readonly persistEffect = effect(() => {
    const theme = this.theme();

    // Adapter có thể đọc Signal khác khi ghi; không tính chúng là
    // dependency không chủ đích của effect này.
    untracked(() => this.persistence.write(theme));
  });

  chooseTheme(value: Theme): void {
    this._theme.set(value);
  }
}
```

Ở đây **chỉ `_theme` là trạng thái nguồn có thể ghi**. `themeLabel` là giá trị dẫn xuất bằng `computed()`; `persistEffect` thực hiện side effect ra storage và không gọi `set()` trên bất kỳ Signal nào. Sự phân tách này ngăn “state bị chép sang state” trong khi vẫn đồng bộ được tùy chọn với môi trường bên ngoài.

Adapter được đọc *trước* khi tạo Signal lần đầu. Nhờ vậy, lần chạy ban đầu của effect ghi đúng giá trị đã phục hồi, thay vì vô tình ghi đè tùy chọn cũ bằng một giá trị mặc định. Với hệ thống có nhiều tab cùng mở, muốn nhận thay đổi từ tab khác còn phải xử lý sự kiện `storage` phù hợp; một effect chỉ ghi không tự làm được đồng bộ hai chiều.

### 5.3. Những tính chất cần kiểm tra

- Khi tạo store, theme hiện hành được đọc từ adapter hoặc dùng mặc định hợp lệ.
- Khi người dùng đổi theme, thao tác `chooseTheme()` cập nhật Signal ngay; effect ghi trạng thái mới sang adapter khi Angular chạy chu kỳ đồng bộ.
- Khi người dùng chọn lại cùng giá trị, signal mặc định dùng so sánh tương đương `Object.is`; không cần ghi liên tục nếu dữ liệu thực sự không đổi.
- Nếu storage không khả dụng, ứng dụng vẫn đọc/đổi theme trong bộ nhớ; lỗi ngoại vi không làm biến mất state.
- Khi cần đảm bảo dữ liệu được lưu **trước khi** chuyển trang hoặc trả lời thành công cho người dùng, hãy thực hiện lệnh lưu trực tiếp trong action có `await`/xử lý lỗi. Effect không phải một cam kết giao dịch hay cơ chế bảo đảm ghi đồng bộ.

## 6. Vòng đời và cleanup khi đồng bộ tài nguyên bên ngoài

Không phải side effect nào cũng chỉ là một lệnh `setItem()`. Khi đăng ký sự kiện từ SDK bên thứ ba, mở một kết nối hoặc tạo timer, cần hủy tài nguyên cũ khi phụ thuộc thay đổi hoặc owner bị hủy.

Giả sử ứng dụng có SDK realtime với giao diện mệnh lệnh:

```ts
export interface RoomChannel {
  // Trả về hàm dừng nghe phòng đã đăng ký.
  connect(roomId: string): () => void;
}
```

Service bên dưới dùng `effect(onCleanup => ...)` chỉ để quản lý việc kết nối đến SDK, không sao chép `roomId` sang một Signal trung gian:

```ts
import {
  Injectable, InjectionToken, effect, inject, signal
} from '@angular/core';

export const ROOM_CHANNEL = new InjectionToken<RoomChannel>('ROOM_CHANNEL');

@Injectable()
export class RoomSync {
  private readonly channel = inject(ROOM_CHANNEL);
  private readonly _roomId = signal<string | null>(null);

  readonly roomId = this._roomId.asReadonly();

  private readonly connectionEffect = effect(onCleanup => {
    const room = this._roomId();
    if (room === null) return;

    const disconnect = this.channel.connect(room);
    onCleanup(() => disconnect());
  });

  enterRoom(roomId: string): void {
    this._roomId.set(roomId);
  }

  leaveRoom(): void {
    this._roomId.set(null);
  }
}
```

Diễn biến khi thay đổi `roomId`:

1. `enterRoom('A')` khiến effect được lên lịch; khi chạy, SDK đăng ký phòng A và trả hàm dọn.
2. `enterRoom('B')` khiến effect chạy lại: Angular gọi cleanup của lần A trước khi thiết lập kết nối B.
3. `leaveRoom()` khiến cleanup của B được gọi; vì ID mới là `null` nên không mở kết nối mới.
4. Nếu `RoomSync` được cung cấp ở phạm vi component/route và owner bị hủy, Angular hủy effect và chạy cleanup cuối cùng theo vòng đời.

**Điều quan trọng:** `onCleanup` dọn tài nguyên **của lần chạy cũ** trước khi effect chạy lại hoặc bị hủy. Nó không xóa state thuộc về service và không thay thế việc cancel request bất đồng bộ trong các luồng khác. Nếu `ROOM_CHANNEL.connect()` có thể ném lỗi hoặc trả tài nguyên sau một bước bất đồng bộ, adapter cần quy tắc hủy tương ứng.

### Injection context và phạm vi sống

Thông thường tạo effect trong constructor, field initializer của component/service hoặc một injection context hợp lệ. Nếu tạo sau từ một phương thức được gọi ngoài injection context, cần truyền `Injector` bằng option `{ injector }` hoặc tổ chức lại điểm tạo:

```ts
import { Injectable, Injector, effect, inject, signal } from '@angular/core';

@Injectable()
export class DiagnosticService {
  private readonly injector = inject(Injector);
  readonly count = signal(0);

  startLogging() {
    return effect(
      () => console.log('count:', this.count()),
      { injector: this.injector }
    );
  }
}
```

`effect()` trả `EffectRef` có phương thức `destroy()`. Với effect mặc định, Angular tự đăng ký dọn theo `DestroyRef` của injection context. Nếu dùng `manualCleanup: true` hoặc giữ effect sống khác vòng đời chủ sở hữu, phải có nơi gọi `destroy()` rõ ràng để tránh rò rỉ tài nguyên. Không tạo một effect mới mỗi lần nhấn nút nếu ý định chỉ là cập nhật Signal nguồn.

Trong Angular hiện đại, **component effect** chạy trong quá trình đồng bộ của component, còn **root effect** được lên lịch trong vòng đồng bộ ứng dụng trước khi kiểm tra component. Không nên viết mã phụ thuộc vào thứ tự microtask/DOM không được bảo đảm qua các môi trường và phiên bản. Nếu thao tác cần đọc layout hoặc chạm DOM **sau khi Angular render**, hãy cân nhắc `afterRenderEffect()` thay vì `effect()`; phần xử lý đó cũng cần phù hợp môi trường browser và SSR.

## 7. Tránh phụ thuộc không chủ đích bằng `untracked()`

Mỗi lần effect đọc một Signal đồng bộ, Angular có thể theo dõi Signal đó. Nếu một hàm logging hoặc adapter gọi Signal khác ở bên trong, effect có thể chạy lại vì lý do ngoài ý muốn.

```ts
const currentUserId = signal('u-1');
const debugCounter = signal(0);

function reportEvent(userId: string): void {
  // Bên trong adapter/logging có một lần đọc Signal phụ.
  console.log('Event:', userId, debugCounter());
}

effect(() => {
  const userId = currentUserId();
  untracked(() => reportEvent(userId));
});
```

Với cách này, `currentUserId()` là dependency được theo dõi; `debugCounter()` bên trong `reportEvent()` không tạo dependency cho effect. Do đó tăng bộ đếm debug không làm ghi thêm event của người dùng.

Không dùng `untracked()` để che một dependency **thực sự cần** làm effect chạy lại. Ví dụ nếu nội dung cần đồng bộ phụ thuộc cả `userId` và `theme`, cả hai phải được đọc trong ngữ cảnh theo dõi. `untracked()` chỉ dành cho việc đọc không liên quan đến lý do lên lịch lại hoặc bảo vệ khi gọi thư viện ngoài.

## 8. Effect, HTTP và RxJS: chọn đúng trách nhiệm

Trong `ANGULAR_REACTIVE_PROGRAMMING`, một phần lớn tác vụ bất đồng bộ là stream RxJS. Với truy vấn thay đổi liên tục, ưu tiên mô hình subscription và cancellation có thể kiểm soát:

```ts
import {
  Subject, catchError, distinctUntilChanged, map, of, startWith, switchMap
} from 'rxjs';

type LoadResult<T> =
  | { readonly status: 'loading' }
  | { readonly status: 'success'; readonly data: T }
  | { readonly status: 'error'; readonly message: string };

const searchTerm$ = new Subject<string>();

const result$ = searchTerm$.pipe(
  distinctUntilChanged(),
  switchMap(query => api.search(query).pipe(
    map(items => ({ status: 'success', data: items } as const)),
    startWith({ status: 'loading' } as const),
    catchError(() => of({
      status: 'error',
      message: 'Không tải được dữ liệu.'
    } as const))
  ))
);
```

`switchMap` hủy subscription của truy vấn cũ khi nhận query mới. Với Angular `HttpClient`, unsubscribe thường giúp hủy request đang chờ. `catchError` đưa lỗi thành trạng thái biểu diễn được; một component có thể nhận bằng `AsyncPipe` hoặc `toSignal(result$, { initialValue: ... })` tùy giao diện.

Nếu thay toàn bộ đoạn này bằng effect đọc `query()` rồi gọi `http.get(...).subscribe(...)` mỗi lần, người viết phải tự quản lý unsubscribe, hủy request cũ, lỗi, kết quả về sai thứ tự và vòng đời component. Có thể làm đúng với cleanup nhưng không có lợi thế rõ ràng khi RxJS đã cung cấp toán tử phù hợp.

Ngoại lệ hợp lý là **đồng bộ một hành động ra hệ thống ngoài** theo trạng thái Signal, chẳng hạn ghi một tùy chọn lên adapter. Những lệnh tạo giao dịch, gửi email, xóa dữ liệu hoặc cập nhật server nên gắn với action có điều kiện và xử lý lỗi rõ ràng. Nếu cần gửi liên tục, xem xét debounce, tính idempotent và tránh ghi quá dày.

### NgRx cũng theo cùng nguyên tắc

Trong NgRx Store, selector/`selectSignal` cung cấp dữ liệu đọc; action và reducer quản lý cập nhật. Tạo effect Angular chỉ để `store.dispatch(actionFromStateChange)` rồi effect khác cập nhật Signal thường làm vòng dữ liệu khó theo dõi. Với tác vụ HTTP do action kích hoạt, NgRx Effects và toán tử RxJS có thể phù hợp hơn; chúng là một cơ chế riêng so với hàm `effect()` của Angular Signals. Hai khái niệm cùng tên **effect** nhưng có trigger và vòng đời khác nhau: đừng xem chúng là API thay thế trực tiếp cho nhau.

## 9. Kiểm thử: xác nhận dữ liệu và tác dụng phụ một cách độc lập

Đối với công thức tính state bằng `computed()`, test nên đọc kết quả **ngay sau** khi thay đổi dependency, không cần đợi effect:

```ts
import { computed, signal } from '@angular/core';

it('tổng tiền tính đồng bộ từ nguồn', () => {
  const price = signal(100);
  const quantity = signal(2);
  const total = computed(() => price() * quantity());

  expect(total()).toBe(200);
  quantity.set(3);
  expect(total()).toBe(300);
});
```

Với effect ghi hệ thống ngoài, test cần **thay adapter bằng fake** và chạy một vòng đồng bộ Angular trước khi assert. Từ các phiên bản Angular hiện đại, `TestBed.tick()` thực thi công việc đồng bộ model/UI còn chờ, bao gồm effect. Đây là `TestBed.tick()`, **khác** hàm `tick()` của `fakeAsync` dùng để mô phỏng thời gian ảo.

```ts
import { TestBed } from '@angular/core/testing';
import { AppearanceStore } from './appearance.store';
import { THEME_PERSISTENCE, Theme } from './theme-persistence';

describe('AppearanceStore', () => {
  let writes: Theme[];
  let store: AppearanceStore;

  beforeEach(() => {
    writes = [];

    TestBed.configureTestingModule({
      providers: [
        AppearanceStore,
        {
          provide: THEME_PERSISTENCE,
          useValue: {
            read: () => 'dark' as Theme,
            write: (value: Theme) => writes.push(value)
          }
        }
      ]
    });

    store = TestBed.inject(AppearanceStore);
  });

  it('đọc ban đầu, dẫn xuất label và ghi thay đổi ra adapter', () => {
    expect(store.theme()).toBe('dark');
    expect(store.themeLabel()).toBe('Giao diện tối');

    TestBed.tick();
    expect(writes).toEqual(['dark']);

    store.chooseTheme('light');
    // computed có kết quả mới ngay khi đọc, effect chạy theo lịch.
    expect(store.themeLabel()).toBe('Giao diện sáng');
    TestBed.tick();
    expect(writes).toEqual(['dark', 'light']);

    store.chooseTheme('light');
    TestBed.tick();
    expect(writes).toEqual(['dark', 'light']);
  });
});
```

Không nên assert rằng `write()` đã được gọi **ngay sau** câu lệnh `chooseTheme()` mà chưa cho Angular thực hiện chu kỳ đồng bộ. Nếu dùng phiên bản Angular cũ không có `TestBed.tick()`, kiểm tra API kiểm thử tương ứng với phiên bản dự án. Tránh thêm `setTimeout()` để “đợi một lúc” vì test dễ chậm và không quyết định.

### Kiểm tra cleanup khi thay nguồn

```ts
import { TestBed } from '@angular/core/testing';

it('ngắt kết nối cũ trước khi kết nối phòng mới', () => {
  const starts: string[] = [];
  const stops: string[] = [];

  TestBed.configureTestingModule({
    providers: [
      RoomSync,
      {
        provide: ROOM_CHANNEL,
        useValue: {
          connect: (room: string) => {
            starts.push(room);
            return () => stops.push(room);
          }
        }
      }
    ]
  });

  const service = TestBed.inject(RoomSync);
  TestBed.tick(); // Lần đầu roomId = null, chưa kết nối.
  expect(starts).toEqual([]);

  service.enterRoom('room-A');
  TestBed.tick();
  expect(starts).toEqual(['room-A']);

  service.enterRoom('room-B');
  TestBed.tick();
  expect(starts).toEqual(['room-A', 'room-B']);
  expect(stops).toEqual(['room-A']);

  service.leaveRoom();
  TestBed.tick();
  expect(stops).toEqual(['room-A', 'room-B']);
});
```

Ở test này cần hai loại assertion: **effect đăng ký đúng nguồn mới** và **cleanup thực sự dọn nguồn cũ**. Chỉ kiểm tra biến `roomId()` là chưa đủ để chứng minh tài nguyên bên ngoài đã được đóng. Các lớp có tương tác HTTP hoặc SDK thật nên có thêm integration test cho adapter; unit test của store vẫn dùng fake để giữ khả năng điều khiển dữ liệu.

## 10. Những sai lầm điển hình

| Mã hoặc quyết định có vấn đề | Hệ quả | Cách xử lý |
| --- | --- | --- |
| `effect(() => total.set(price() * count()))` | Sao chép state, có thể bị trễ | `computed(() => price() * count())` |
| `effect(() => selected.set(items()[0]))` | Mất lựa chọn thủ công mỗi khi nguồn đổi | `linkedSignal()` với chính sách giữ/fallback |
| Effect đọc Signal sau `await` | Dependency có thể không được theo dõi | Đọc nguồn đồng bộ trước ranh giới async; quản lý hủy |
| Effect gọi SDK rồi không cleanup | Tồn tại listener/kết nối/timer cũ | `onCleanup` và vòng đời `DestroyRef` |
| Effect đọc thêm Signal phụ từ logger | Ghi event thêm khi dữ liệu không liên quan đổi | `untracked()` cho phần đọc không chủ đích |
| Tạo effect mỗi lần click | Nhiều effect chồng nhau và khó hủy | Tạo effect một lần; click chỉ cập nhật nguồn |
| Dùng effect gửi request tìm kiếm không hủy | Kết quả cũ có thể ghi đè kết quả mới | RxJS `switchMap`/resource và quản lý loading/error |
| Gửi thanh toán/server mutation chỉ vì Signal đổi | Có thể gửi lặp, khó đảm bảo chính xác | Action nghiệp vụ rõ ràng, idempotency, xử lý lỗi |
| Coi `effect()` của Angular là NgRx Effects | Nhầm trigger và lifecycle | Phân biệt Signal dependency với stream action NgRx |
| Dùng effect để đọc layout ngay khi render | DOM có thể chưa ở trạng thái cần đo | `afterRenderEffect()` cho tác vụ sau render phù hợp |

## 11. Bài thực hành: đồng bộ bộ lọc báo cáo với hệ thống ngoài

Một màn hình Angular quản lý bộ lọc báo cáo có các trường `startDate`, `endDate`, `regionId`. Người dùng thay đổi bộ lọc, UI hiển thị một nhãn tóm tắt như “Khu vực A · 01/12–15/12”. Ứng dụng cần lưu bộ lọc vào storage để lần mở sau phục hồi. Dữ liệu báo cáo được tải từ HTTP và phải hủy yêu cầu cũ khi bộ lọc đổi nhanh.

**Yêu cầu thực hiện:**

1. Tạo một Signal hoặc store sở hữu `ReportFilter`. Expose quyền đọc và phương thức `updateFilter(patch)` kiểm tra tính hợp lệ của ngày/tham số.
2. Tạo nhãn tóm tắt bằng `computed()` từ bộ lọc hiện tại. Không tạo một `label = signal(...)` rồi dùng effect để chép kết quả.
3. Dùng một adapter `FilterPersistence` qua DI. Tạo `effect()` để ghi cấu hình hợp lệ sang storage. Quy định chính sách phục hồi trước lần ghi đầu tiên và xử lý môi trường SSR.
4. Tạo luồng tải báo cáo bằng RxJS `switchMap` (hoặc API async tương đương có quản lý hủy), đưa kết quả về `loading/success/error`. Không dùng effect chỉ để mở nhiều subscription HTTP.
5. Viết test: nhãn được tính đúng đồng bộ; storage chỉ nhận các giá trị đã được xác thực; thay bộ lọc liên tiếp có thể bỏ qua các trạng thái trung gian khi chưa flush effect; request cũ không được tiếp tục cập nhật UI.

**Đối chiếu tư duy:** nếu người dùng thay `regionId` hai lần trước khi Angular chạy effect, hệ thống lưu trữ có thể chỉ nhận giá trị cuối cùng. Đó thường là hành vi chấp nhận được cho *tùy chọn hiện tại*, nhưng không chấp nhận được nếu đang cố lưu **nhật ký tất cả thao tác**. Nhật ký sự kiện nghiệp vụ nên được phát ở chính hành động phát sinh sự kiện, không suy ra từ effect theo dõi một snapshot có thể được gộp.

## 12. Checklist quyết định sử dụng `effect()`

1. **Đang tính state hay đồng bộ ngoài?** Nếu có thể trả giá trị từ các Signal mà không cần tác dụng phụ, bắt đầu bằng `computed()`.
2. **Có thao tác chỉnh thủ công trên dữ liệu phụ thuộc nguồn?** Đánh giá `linkedSignal()` trước khi tạo effect ghi state.
3. **Hành động có hậu quả nghiệp vụ quan trọng?** Giữ nó trong method/action có kiểm tra và xử lý lỗi, không suy ra ngầm từ state thay đổi.
4. **Tác vụ thực sự đi tới đâu?** Storage, logging, SDK, canvas hoặc API bên ngoài cần một adapter rõ ràng và có thể thay bằng fake.
5. **Dependency đã đúng chưa?** Những Signal ảnh hưởng đến kết quả được đọc đồng bộ; Signal phụ trong adapter có thể được bọc bằng `untracked()`.
6. **Có tài nguyên cần dọn?** Đăng ký `onCleanup`; quản lý `EffectRef` nếu dùng cleanup thủ công.
7. **Có yêu cầu DOM sau render?** Dùng `afterRenderEffect()` khi cần trạng thái DOM đã commit.
8. **Có yêu cầu hủy nguồn bất đồng bộ?** Cân nhắc RxJS `switchMap`, `takeUntilDestroyed`, resource hoặc cơ chế cancel phù hợp.
9. **Cách kiểm thử có phản ánh lịch chạy?** Đọc computed trực tiếp; flush chu kỳ Angular trước khi assert side effect, kiểm tra cleanup bằng fake.
10. **Một thay đổi có cần ghi mọi bước?** Không dựa vào effect để lưu toàn bộ lịch sử trung gian; phát sự kiện tại nguồn.

## Kết luận

`effect()` là cầu nối để **phản ánh trạng thái Signal sang hệ thống bên ngoài không tự phản ứng với Angular**. Không dùng nó để sao chép hoặc dẫn xuất state vốn có thể mô hình hóa bằng `computed()` hoặc `linkedSignal()`. Khi effect thật sự cần thiết, hãy kiểm soát dependency, lịch thực thi, cleanup, injection context, SSR và hành vi bất đồng bộ. Tách quyền ghi qua API nghiệp vụ, dùng RxJS hoặc nguồn async có cơ chế hủy phù hợp và kiểm thử bằng fake adapter sẽ giúp ứng dụng Angular tránh vòng đồng bộ, giảm lỗi trạng thái và giữ ranh giới trách nhiệm rõ ràng.

## Tham khảo

- Angular — [Side effects for non-reactive APIs](https://angular.dev/guide/signals/effect): cách theo dõi dependency, vòng đời effect, cleanup và thời điểm dùng hiệu ứng ngoài hệ thống Signal.
- Angular — [Signals overview](https://angular.dev/guide/signals): `signal()`, `computed()`, `asReadonly()` và `untracked()`.
- Angular — [TestBed API](https://angular.dev/api/core/testing/TestBed): `TestBed.tick()` cho đồng bộ công việc đang chờ trong kiểm thử Angular.
