# Xác minh thời điểm chạy theo phiên bản và môi trường Angular

Trong một component Angular, bạn gọi `signal.set(...)` rồi lập tức kiểm tra log của `effect`, nhưng log chưa đổi. Trong một test cũ, chỉ cần đợi microtask là root effect chạy; sau khi nâng Angular, test đó bắt đầu thất bại. Ở trang có server-side rendering (SSR), mã truy cập `window.localStorage` trong effect lại gây lỗi trên server, trong khi cùng mã chạy bình thường trong trình duyệt. Các hiện tượng này nhắc chúng ta một điều quan trọng: **effect phản ứng với Signal, nhưng thời điểm chạy là một phần của hệ thống lập lịch Angular, có thể phụ thuộc phiên bản, loại effect và môi trường**.

Bài thuộc chương **Effect và side effect** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**. Phạm vi mô-đun là tổ chức trạng thái và luồng sự kiện bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Bài này tập trung vào **phương pháp xác minh timing bằng quan sát và test theo đúng môi trường**, thay vì thuộc lòng một quy tắc microtask hoặc đặt `setTimeout` để chữa triệu chứng.

**Phạm vi phiên bản:** phần so sánh dựa vào tài liệu Angular 19, Angular 20 và tài liệu Angular 21–22 được công bố đến **tháng 12/2026**. Không có thông tin phiên bản cụ thể của dự án được giao, vì vậy bài không giả định dự án hiện dùng Angular 22. Khi áp dụng, phải xác định chính xác phiên bản `@angular/core` và cách cấu hình ZoneJS/zoneless của **ứng dụng hoặc bộ test thật**. API cụ thể và lịch chạy cần được xác nhận bằng tài liệu tương ứng; không dùng một ví dụ của phiên bản mới làm cam kết cho tất cả các phiên bản cũ.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích `signal()`, `computed()`, `effect()` khác nhau về cách đọc và thời điểm thực thi.
2. Phân biệt **component/view effect**, **root effect** và **render callback**; giải thích vì sao chỉ có loại cuối phù hợp để đọc layout DOM sau render.
3. Nhận diện sự thay đổi mô tả thời điểm của root effect giữa Angular 19–20 và Angular 21–22; hiểu ảnh hưởng đến những test chỉ `await Promise.resolve()` hay chỉ flush microtask.
4. Phân biệt môi trường **ZoneJS**, **zoneless**, **browser**, **SSR/hydration** và bộ kiểm thử Angular.
5. Kiểm chứng effect chạy **sau khi Angular thực hiện synchronization** và không nhất thiết chạy đồng bộ ngay sau `set()`; hiểu dependency động và batching/stabilization.
6. Sử dụng `TestBed.tick()`, `fixture.whenStable()`, `EffectRef.destroy()`, `onCleanup` và phép kiểm thử DOM phù hợp để xác minh hành vi.
7. Đặt HTTP/timer vào ranh giới RxJS/NgRx có chính sách hủy rõ, không dùng timing tình cờ của effect để bảo đảm từng command được chạy.

## 2. Ba API cùng đọc Signal nhưng có hợp đồng khác nhau

### 2.1. `signal`: ghi và đọc giá trị hiện tại là đồng bộ

```ts
import { signal } from '@angular/core';

const count = signal(0);
console.log(count()); // 0

count.set(1);
console.log(count()); // 1: lần đọc Signal nhận ngay giá trị mới.

count.update(current => current + 1);
console.log(count()); // 2
```

`signal.set` cập nhật giá trị do Signal giữ và làm các consumer phụ thuộc trở nên cần cập nhật. Nó **không phải lệnh yêu cầu toàn bộ UI, DOM hay mọi effect phải chạy xong trước dòng kế tiếp**. Phân biệt giá trị của producer (`count()`) với các việc Angular sẽ thực hiện để đồng bộ consumer.

### 2.2. `computed`: dẫn xuất thuần, thường lười và có cache

```ts
import { computed, signal } from '@angular/core';

const price = signal(100);
const quantity = signal(2);
let evaluations = 0;

const total = computed(() => {
  evaluations++;
  return price() * quantity();
});

console.log(evaluations); // 0: chưa cần tính total.
console.log(total());     // 200
console.log(evaluations); // 1

price.set(150);
console.log(total());     // 300: tính lại khi được đọc.
```

`computed` được dùng cho dữ liệu dẫn xuất. Không dùng nó để gửi HTTP, ghi analytics hoặc cập nhật Signal khác khi nó bị tính lại. `computed` được invalidated khi dependency đổi và tính lại khi cần; không phải một event listener hứa xử lý mọi lần `set`.

### 2.3. `effect`: đăng ký công việc để Angular sắp lịch

```ts
import { Component, effect, signal } from '@angular/core';

@Component({
  selector: 'app-effect-basics',
  standalone: true,
  template: `<p>{{ count() }}</p>`
})
export class EffectBasicsComponent {
  readonly count = signal(0);
  readonly observed: number[] = [];

  constructor() {
    effect(() => {
      this.observed.push(this.count());
    });
  }

  increment(): void {
    this.count.update(value => value + 1);
  }
}
```

Lời gọi `effect(...)` **đăng ký** reactive consumer. Effect sẽ chạy **ít nhất một lần** khi được Angular xử lý và chạy lại khi các Signal thực sự được đọc trong lần thực thi gần nhất thay đổi. Trong ví dụ, `observed` chỉ là bộ ghi nhận để quan sát; không cần giả định nó đã có `0` ngay khi constructor vừa trả về.

**Không nên kiểm thử bằng một giả định không bền vững:**

```ts
component.count.set(3);
// Không giả định component.observed.at(-1) đã là 3 ngay tại dòng này.
// Hãy đồng bộ lịch chạy Angular trong test rồi mới kiểm tra.
```

Một phép gán Signal là **đồng bộ đối với Signal**, nhưng effect là **công việc được Angular lập lịch**. Tài liệu hiện hành mô tả effect chạy bất đồng bộ trong quá trình synchronization/change detection. Điều gì được chạy trước hay sau còn tùy loại effect và phiên bản.

## 3. Ma trận phiên bản: không áp quy tắc microtask của Angular cũ cho Angular mới

Tài liệu API `effect` của Angular 19 và Angular 20 mô tả hai loại effect:

- **Component effect:** được tạo trong component/directive hoặc trong service được gắn với component. Chúng chạy như một phần vòng đời đồng bộ hóa component (change detection).
- **Root effect:** được tạo ngoài component tree, điển hình trong root service. Các tài liệu API Angular 19–20 mô tả chúng chạy như **microtask**, không gắn với quá trình kiểm tra một view cụ thể.

Trong tài liệu Angular 21–22, mô tả root effect **đã khác**: root effect chạy **ở đầu quá trình synchronization/change detection, trước khi các component được kiểm tra**. View effect chạy **trước khi component tương ứng được kiểm tra**. Đây là lý do không nên mang test “root effect = một microtask độc lập” từ codebase cũ sang mọi phiên bản mới.

| Phiên bản/tài liệu | Component/view effect | Root effect | Điều cần nhớ khi kiểm thử |
| --- | --- | --- | --- |
| Angular 19 API `effect` | Thuộc lifecycle/change detection của component | Được mô tả là chạy như **microtask** | `flushMicrotasks` có thể có vai trò ở một số test root effect cũ, nhưng không thay thế kiểm thử component lifecycle |
| Angular 20 API `effect` | Thuộc lifecycle/change detection của component | Vẫn được mô tả như **microtask** | Không giả định component effect chạy ngay chỉ vì đã flush microtask |
| Angular 21–22 tài liệu `effect` | View effect chạy trước khi view tương ứng được kiểm tra | Root effect chạy trước khi kiểm tra các component, trong vòng synchronization | Dùng cơ chế đồng bộ Angular/TestBed tương ứng, không dựa vào thứ tự microtask thủ công |

**Lưu ý về mức độ cam kết:** bảng là **so sánh hợp đồng được mô tả trong các trang tài liệu phiên bản**, không phải cam kết một thứ tự tuyệt đối giữa mọi effect, Promise, event DOM và timer. Thời điểm effect là chi tiết đã từng thay đổi; với code đòi hỏi thứ tự chính xác, hãy kiểm tra cùng phiên bản `@angular/core` đang cài và dùng API dành riêng cho nhu cầu ấy.

### 3.1. Cách xác định đúng phiên bản trước khi kết luận

Trong dự án của mình, bạn có thể chạy lệnh:

```bash
ng version
```

Hoặc kiểm tra phiên bản `@angular/core` đã resolve trong lockfile/package manager. Cần phân biệt:

- Version ghi trong `package.json` có thể là **range** (`^21.x`), không nhất thiết là patch cài thật.
- Angular core, compiler, CLI và testing nên được đối chiếu trong cùng workspace; một môi trường test khác dependency có thể tạo khác biệt.
- Một dự án có thể nâng Angular nhưng vẫn giữ `provideZoneChangeDetection()` hoặc polyfill ZoneJS nên khác với mặc định của phiên bản mới.
- Ví dụ cũ dùng `flushEffects` có thể tiếp tục biên dịch nhưng API đã bị đánh dấu deprecated; tài liệu hiện hành khuyến nghị `TestBed.tick()`.

**Mốc tham khảo:** Angular 22 là dòng hiện hành được tài liệu release liệt kê trong năm 2026; Angular 21 vẫn có thông tin hỗ trợ. Không cần sửa project hoặc chạy lệnh nâng phiên bản để làm bài này: mục đích là **đọc đúng contract đã cài**, không đuổi theo bản mới nhất.

### 3.2. Ba thời điểm phải phân biệt

```text
T0: gọi count.set(1)
    |  count() đã trả 1 nếu đọc ngay
    |
T1: Angular xử lý lịch synchronization
    |  chạy những effect được lên lịch theo contract của phiên bản
    |  kiểm tra/render những view cần cập nhật
    |
T2: DOM đã được Angular commit/render
    |  afterNextRender / afterRenderEffect (browser)
    v
  các callback đọc kích thước, gắn widget imperative...
```

Đây là **sơ đồ khái niệm**, không phải một trace microtask chi tiết. Đặc biệt, component effect chạy **trước** khi Angular cập nhật DOM của chính view theo tài liệu hiện hành. Vì vậy, ngay cả khi effect thấy giá trị Signal mới, đọc `nativeElement.textContent` trong effect đó có thể thấy DOM của lần render trước. Nếu cần DOM sau render, chọn render callback.

## 4. Component effect và root effect khác nhau ở context và vòng đời

### 4.1. Effect cấp component

```ts
import { Component, effect, signal } from '@angular/core';

@Component({
  selector: 'app-local-progress',
  standalone: true,
  template: `
    <p>Tiến độ: {{ progress() }}%</p>
    <button (click)="setProgress(100)">Hoàn thành</button>
  `
})
export class LocalProgressComponent {
  readonly progress = signal(0);
  readonly trace: string[] = [];

  constructor() {
    effect(() => {
      this.trace.push('view:' + this.progress());
    });
  }

  setProgress(value: number): void {
    this.progress.set(value);
  }
}
```

Effect được tạo trong **component injection context**, nên là view/component effect và được Angular tự hủy khi component bị destroy. Khi Signal thay đổi, Angular cần chạy synchronization để effect phản ánh giá trị mới; không giả định callback chạy đồng bộ bên trong `setProgress`.

### 4.2. Effect cấp root service

```ts
import { Injectable, effect, signal } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class GlobalPreferenceAudit {
  readonly theme = signal<'light' | 'dark'>('light');
  readonly observed: string[] = [];

  constructor() {
    effect(() => {
      // Phục vụ quan sát; production cần logger/analytics phù hợp.
      this.observed.push(this.theme());
    });
  }
}
```

Effect được tạo trong một service thuộc root injector, không sở hữu view cụ thể. Root effect thường tồn tại tới khi **root injector/application** bị destroy, không tự biến mất khi một component từng inject service ấy bị đóng.

Trong **Angular 19–20**, đừng nhầm microtask của root effect với một lifecycle hook của component. Trong **Angular 21–22**, root effect được đặt vào quá trình synchronization trước các component. Trong cả hai trường hợp, root effect **không phải hook để đo DOM đã render của một component**.

### 4.3. Service cấp component khác service cấp root

```ts
import { Component, Injectable, effect, signal, inject } from '@angular/core';

@Injectable()
export class PanelObserver {
  readonly filter = signal('');
  readonly history: string[] = [];

  constructor() {
    effect(() => this.history.push(this.filter()));
  }
}

@Component({
  selector: 'app-filter-panel',
  standalone: true,
  providers: [PanelObserver],
  template: `<button (click)="store.filter.set('angular')">Chọn</button>`
})
export class FilterPanelComponent {
  readonly store = inject(PanelObserver);
}
```

Mặc dù `PanelObserver` là service, nó được tạo bởi **injector của component**, nên effect của nó gắn với owner trong cây component chứ không có lifetime dài như root service. Khi panel bị hủy, context tương ứng được hủy và effect được cleanup. **Vị trí provide và context tạo effect quan trọng hơn tên class.**

## 5. Dependency động, batching và những lần `set` liên tiếp

### 5.1. Không giả định mỗi `set` tạo một lần effect chạy

```ts
import { Component, effect, signal } from '@angular/core';

@Component({
  selector: 'app-batch-probe',
  standalone: true,
  template: `<p>{{ current() }}</p>`
})
export class BatchProbeComponent {
  readonly current = signal(0);
  readonly seen: number[] = [];

  constructor() {
    effect(() => this.seen.push(this.current()));
  }

  changeThreeTimes(): void {
    this.current.set(1);
    this.current.set(2);
    this.current.set(3);
  }
}
```

Ba lời gọi `set` xảy ra đồng bộ trong một handler. Theo cơ chế invalidation/scheduling, Angular có thể **gộp các cập nhật**, và effect chạy trong lượt synchronization sẽ đọc giá trị hiện tại cuối cùng `3`, không nhất thiết thấy riêng `1` và `2`. Điều này hợp lý với **state hiện tại**, nhưng không thích hợp nếu mỗi lệnh đặt mua hàng đều phải được xử lý.

**Nếu cần giữ từng event:** dùng event handler phát từng command vào `Subject`/RxJS hoặc dispatch NgRx action; không dùng số lượt effect như một hàng đợi nghiệp vụ. Trong một command có tác dụng phụ không thể lặp, cần cả chính sách idempotency phía server.

### 5.2. Dependency thay đổi theo nhánh được đọc

```ts
import { Component, effect, signal } from '@angular/core';

@Component({
  selector: 'app-conditional-probe',
  standalone: true,
  template: `<p>{{ enabled() ? value() : 'Đã tắt' }}</p>`
})
export class ConditionalProbeComponent {
  readonly enabled = signal(false);
  readonly value = signal(10);
  readonly seen: number[] = [];

  constructor() {
    effect(() => {
      if (this.enabled()) {
        this.seen.push(this.value());
      }
    });
  }
}
```

Khi `enabled()` là false, effect **không đọc `value()`**, nên `value` không nằm trong tập dependency của lần chạy đó. Thay đổi `value` khi disabled thường không làm effect chạy lại. Sau khi bật enabled, effect đọc `value` và bắt đầu theo dõi. Angular theo dõi những Signal được đọc trong **lần chạy gần nhất**, không phải mọi Signal xuất hiện dưới dạng chữ trong source code.

### 5.3. `untracked` để tránh vô tình theo dõi thêm Signal

```ts
import { Component, effect, signal, untracked } from '@angular/core';

@Component({
  selector: 'app-audit-probe',
  standalone: true,
  template: `<p>{{ username() }} ({{ unreadCount() }} thông báo)</p>`
})
export class AuditProbeComponent {
  readonly username = signal('alice');
  readonly unreadCount = signal(5);
  readonly logs: string[] = [];

  constructor() {
    effect(() => {
      const user = this.username();             // Dependency thực.
      const count = untracked(this.unreadCount); // Chỉ đọc kèm.
      this.logs.push(user + ': ' + count);
    });
  }
}
```

Nếu không dùng `untracked`, lần đọc `unreadCount()` cũng khiến effect chạy lại khi chỉ số thông báo đổi. `untracked` phù hợp khi một thông tin chỉ phục vụ log kèm, không phải điều kiện kích hoạt. Không nên dùng `untracked` để lén che một dependency thật sự; nó có thể khiến dữ liệu đồng bộ bị cũ.

### 5.4. Đọc sau `await` không thiết lập dependency như đọc đồng bộ

```ts
// VÍ DỤ ĐỂ NHẬN DIỆN LỖI:
effect(async () => {
  await someAsyncWork();
  console.log(this.query()); // Đọc sau await, không được track theo cách dự kiến.
});

// THAY VÌ VẬY:
effect(() => {
  const querySnapshot = this.query(); // Track đồng bộ.
  void someAsyncWork().then(() => {
    console.log(querySnapshot);
  });
});
```

**Lưu ý:** ví dụ thứ hai sửa **dependency tracking**, chưa giải quyết **kết quả async lỗi thời**. Nếu `query` đổi trong khi `someAsyncWork()` còn chạy, callback sau đó có thể dùng snapshot cũ. Khi cần hủy/đổi HTTP theo query, ưu tiên `toObservable(query).pipe(switchMap(...))`, hoặc command stream rõ ràng, thay vì dựa vào việc effect tự giải quyết race condition.

## 6. Cleanup phải gắn với lần chạy và owner, không gắn với thời điểm `set`

`effect` nhận một callback `onCleanup` để đăng ký hành động dọn tài nguyên. Angular gọi cleanup **trước khi thực hiện lại effect** hoặc khi effect bị destroy. Tín hiệu `set` có thể chỉ đánh dấu effect cần chạy lại; không nên diễn giải `set` là lời gọi trực tiếp, đồng bộ đến callback cleanup.

### 6.1. Ví dụ timer có cleanup

```ts
import { Component, effect, signal } from '@angular/core';

@Component({
  selector: 'app-countdown',
  standalone: true,
  template: `
    <button (click)="enabled.update(value => !value)">
      {{ enabled() ? 'Dừng đếm' : 'Bắt đầu đếm' }}
    </button>
    <p>{{ seconds() }} giây</p>
  `
})
export class CountdownComponent {
  readonly enabled = signal(false);
  readonly seconds = signal(0);

  constructor() {
    effect(onCleanup => {
      if (!this.enabled()) return;

      const intervalId = setInterval(() => {
        this.seconds.update(value => value + 1);
      }, 1000);

      onCleanup(() => clearInterval(intervalId));
    });
  }
}
```

Effect đọc `enabled()`, nên nếu trạng thái đổi, Angular sẽ lập lịch chạy lại. Lần chạy mới dọn interval của lần trước rồi quyết định có tạo timer mới hay không. Khi component bị hủy, Angular tự dọn effect thuộc context này và gọi cleanup nếu nó đã đăng ký. Đây là ví dụ gắn tài nguyên imperative với state; không cần dùng `setInterval` bên trong interpolation template.

**Phân biệt thời gian:** việc gọi `enabled.set(false)` cập nhật Signal ngay, còn cleanup chạy ở lần effect xử lý tiếp theo theo lịch Angular. Nếu nghiệp vụ cần *hủy ngay trong cùng lời gọi command*, có thể hủy qua một subscription được sở hữu tường minh hoặc chuyển việc điều khiển sang RxJS `switchMap`, thay vì phụ thuộc vào thời điểm Angular flush effect.

### 6.2. Ghi trace để quan sát cleanup thực tế

```ts
import { Component, effect, signal } from '@angular/core';

@Component({
  selector: 'app-cleanup-probe',
  standalone: true,
  template: `<p>{{ token() }}</p>`
})
export class CleanupProbeComponent {
  readonly token = signal('A');
  readonly trace: string[] = [];

  constructor() {
    effect(onCleanup => {
      const snapshot = this.token();
      this.trace.push('start:' + snapshot);
      onCleanup(() => {
        this.trace.push('stop:' + snapshot);
      });
    });
  }
}
```

Thứ tự cần kiểm chứng tại các **mốc synchronization**:

```text
Angular chạy effect lần đầu:      start:A
token.set('B')                    (không giả định callback chạy tại dòng set)
Angular chạy lại effect:          stop:A, start:B
Angular destroy component:        stop:B
```

Lưu ý đây là trace **của một effect cụ thể**, không phải cam kết về thứ tự với các component khác hoặc với mọi Promise/timer đang chờ.

### 6.3. `EffectRef` và `manualCleanup`

`effect(...)` trả về `EffectRef` để gọi `destroy()`. Mặc định effect được dọn theo owning injection context. Chỉ dùng `manualCleanup: true` nếu thực sự cần lifetime khác và **chính bạn chịu trách nhiệm hủy**:

```ts
import {
  Component, EffectRef, effect, signal
} from '@angular/core';

@Component({
  selector: 'app-manual-effect',
  standalone: true,
  template: `<p>{{ count() }}</p>`
})
export class ManualEffectComponent {
  readonly count = signal(0);
  private readonly ref: EffectRef;

  constructor() {
    this.ref = effect(
      () => console.log('Đếm:', this.count()),
      { manualCleanup: true }
    );
  }

  stopObserving(): void {
    this.ref.destroy();
  }

  ngOnDestroy(): void {
    this.ref.destroy();
  }
}
```

Nếu không gọi `destroy`, một effect manualCleanup có thể còn sống ngoài vòng đời mong muốn. Trong ví dụ `ngOnDestroy` bảo đảm fallback khi component bị hủy; `stopObserving` cho phép dừng chủ động. Không cần `manualCleanup` cho hầu hết effect gắn component.

## 7. Effect không đồng nghĩa DOM đã được render

### 7.1. Đọc giá trị Signal và đọc DOM là hai việc khác nhau

Một view effect có thể được xử lý **trước khi Angular kiểm tra, render hoặc commit nội dung mới của component tương ứng**. Nếu bạn gọi `signal.set('B')` rồi cần biết chiều rộng của element chứa chữ B, thông tin DOM đó có thể **chưa phản ánh giá trị mới khi `effect` chạy**.

```ts
import {
  Component, ElementRef, effect, signal, viewChild
} from '@angular/core';

@Component({
  selector: 'app-before-dom-probe',
  standalone: true,
  template: `<p #label>{{ title() }}</p>`
})
export class BeforeDomProbeComponent {
  readonly title = signal('Tiêu đề A');
  readonly label = viewChild.required<ElementRef<HTMLElement>>('label');

  constructor() {
    effect(() => {
      // Tốt: đọc giá trị Signal cần đồng bộ.
      console.log('State:', this.title());

      // Không dùng vị trí này để khẳng định DOM của title mới đã render.
      // textContent/getBoundingClientRect có thể phản ánh một render trước.
    });
  }
}
```

Không được kiểm thử bằng một giả định như “callback `effect` chạy sau mọi `ngAfterViewChecked` và DOM đã commit”. Chọn API đúng cho hoạt động cần **DOM sau render**.

### 7.2. `afterNextRender` và `afterRenderEffect`

Angular cung cấp các callback render dành cho các công việc browser imperative:

- `afterNextRender`: thực hiện callback một lần sau lần render kế tiếp phù hợp.
- `afterEveryRender`: chạy sau những lượt render phù hợp, không tự động phụ thuộc vào một Signal cụ thể như effect.
- `afterRenderEffect`: theo dõi Signal được đọc và chạy sau khi Angular hoàn tất render trên trình duyệt, dùng cho công việc đồng bộ DOM/third-party widget theo state.

Ví dụ đọc kích thước sau khi nội dung đã được Angular render:

```ts
import {
  Component, ElementRef, afterRenderEffect,
  signal, viewChild
} from '@angular/core';

@Component({
  selector: 'app-measured-label',
  standalone: true,
  template: `
    <p #label>{{ title() }}</p>
    <button (click)="title.set('Khóa học Signals và RxJS')">
      Đổi nội dung
    </button>
  `
})
export class MeasuredLabelComponent {
  readonly title = signal('Angular');
  readonly label = viewChild.required<ElementRef<HTMLElement>>('label');
  readonly widths: number[] = [];

  constructor() {
    afterRenderEffect({
      read: () => {
        // Theo dõi title để cập nhật đo đạc khi state liên quan đổi.
        this.title();
        const width = this.label()
          .nativeElement.getBoundingClientRect().width;
        this.widths.push(width);
      }
    });
  }
}
```

Trong callback `read`, chỉ **đọc** layout; không ghi style/DOM gây reflow. Khi phải ghi DOM và sau đó đọc, sử dụng các **phase** chính thức của `afterRenderEffect` thay vì thao tác đọc/ghi lẫn lộn. Các phase được Angular mô tả theo thứ tự `earlyRead → write → mixedReadWrite → read`; chỉ chọn phase bạn thực sự cần. Ví dụ trên cố ý không dùng `effect` bình thường để đo DOM vì effect đó không bảo đảm DOM mới đã được commit.

**Quan trọng đối với SSR:** `afterRenderEffect`, `afterNextRender` và `afterEveryRender` là các callback **chạy ở browser**, không chạy trong server rendering. Tuy vậy, callback không đảm bảo mọi phần của component đã được **hydrated** trước khi chạy; thao tác DOM trực tiếp vẫn phải thận trọng để tránh phá cấu trúc Angular đang quản lý.

### 7.3. Bảng chọn API theo thời điểm

| Nhu cầu | API ưu tiên | Vì sao |
| --- | --- | --- |
| Tính số kết quả từ danh sách và bộ lọc | `computed` | Giá trị dẫn xuất thuần, không cần side effect |
| Hiển thị state vào HTML | Signal + template | Angular tự theo dõi dependency của view |
| Đồng bộ thay đổi Signal với một API imperative không liên quan layout | `effect` | Chạy theo lịch reactive/synchronization |
| Khởi tạo widget browser một lần sau render | `afterNextRender` | DOM đã được render; không chạy trên server |
| Cập nhật widget/đọc kích thước sau khi Signal thay đổi và view cập nhật | `afterRenderEffect` | Reactive + after-render + phase thích hợp |
| Xử lý từng input event với debounce và hủy HTTP cũ | `Subject`/RxJS `switchMap` | Hợp đồng event và cancellation rõ ràng |
| Điều phối action dùng chung feature | NgRx Effects | Side effect tách khỏi reducer và view |

## 8. Môi trường browser, SSR và hydration

### 8.1. Đừng nghĩ `effect` mặc nhiên chỉ chạy trong browser

`effect` thông thường không phải render callback browser-only. Component hoặc service cũng có thể được khởi tạo trong quá trình render phía server. Khi mã của một effect có side effect phụ thuộc môi trường, cần viết nó an toàn cho môi trường đang chạy thay vì dựa vào thứ tự effect tình cờ.

Sai:

```ts
// DỄ LỖI TRONG SSR:
effect(() => {
  window.localStorage.setItem('theme', this.theme());
});
```

Phương án có kiểm tra môi trường:

```ts
import {
  Component, PLATFORM_ID, effect, inject, signal
} from '@angular/core';
import { isPlatformBrowser } from '@angular/common';

@Component({
  selector: 'app-theme-control',
  standalone: true,
  template: `
    <button (click)="theme.set('dark')">Chế độ tối</button>
    <p>{{ theme() }}</p>
  `
})
export class ThemeControlComponent {
  private readonly platformId = inject(PLATFORM_ID);
  readonly theme = signal<'light' | 'dark'>('light');

  constructor() {
    effect(() => {
      const current = this.theme(); // Đọc dependency đồng bộ.
      if (!isPlatformBrowser(this.platformId)) return;

      try {
        window.localStorage.setItem('theme', current);
      } catch {
        // Storage có thể bị chặn; ứng dụng thực cần chính sách/log phù hợp.
      }
    });
  }
}
```

Tại server, nhánh browser không chạy nên không truy cập `window`. Trên browser, effect sẽ đồng bộ giá trị Signal sang storage theo lịch Angular. Ví dụ **chỉ ghi** preference; khôi phục preference từ localStorage khi khởi tạo cần thiết kế riêng, nhất là khi SSR và hydration yêu cầu HTML ban đầu nhất quán để tránh layout shift.

Đối với thao tác DOM thực sự, `afterNextRender`/`afterRenderEffect` thường rõ mục đích hơn kiểm tra `PLATFORM_ID` trong một effect rồi đọc DOM khi chưa cập nhật.

### 8.2. Không nhân đôi side effect nghiệp vụ khi SSR rồi hydrate

Một request SSR có thể tạo component/service và chạy phần logic ứng dụng; browser sau đó khởi tạo/hydrate ứng dụng tương ứng. Nếu effect được dùng để gửi analytics, POST hoặc gửi email **chỉ vì component khởi tạo**, bạn có nguy cơ chạy side effect không mong muốn nhiều lần, hoặc chạy ở nơi không có danh tính người dùng như kỳ vọng.

Gợi ý thiết kế:

1. Render dữ liệu bằng state có chủ sở hữu rõ, không dùng effect để phát một giao dịch không thể lặp khi render.
2. Với analytics chỉ thuộc browser, định nghĩa event và ranh giới browser tương ứng; khi cần một lần duy nhất, dùng danh tính sự kiện/deduplication rõ ràng.
3. Với ghi dữ liệu nghiệp vụ, chỉ khởi động khi có command/action xác định và dùng idempotency phía server.
4. Với state chuyển từ server sang client, kiểm tra hydration/transfer cache để tránh request trùng, nhưng không suy rằng một effect chỉ chạy một lần trên cả hai môi trường.

### 8.3. Cùng Angular nhưng khác nền tảng chạy

| Môi trường | Điều cần xác minh |
| --- | --- |
| Browser thông thường | View/root effect được xử lý khi Angular synchronization; DOM sau render chỉ nên đọc ở render callback |
| Browser có ZoneJS | ZoneJS có thể cung cấp thêm thông tin về các tác vụ async để kích hoạt synchronization; không làm `signal.set` biến thành lệnh flush effect đồng bộ |
| Browser zoneless | Angular dùng thông báo từ API như Signal được đọc trong view, `markForCheck`, listener template, `AsyncPipe`; đừng dựa vào “mọi timer đều khiến CD chạy” |
| SSR | Không truy cập `window`/DOM/storage như ở browser; render callbacks không chạy; xem xét việc effect có side effect trùng khi hydration |
| Unit test với TestBed | Dùng `TestBed.tick()` hoặc chờ `fixture.whenStable()` theo mục tiêu test; môi trường test có thể zoneless khác cấu hình cũ |
| Timer/Promise/WebSocket bên ngoài Angular | Phải xác định ai phát notification/change detection và ai hủy tài nguyên; không đo timing chỉ bằng một lần `await Promise.resolve()` |

## 9. ZoneJS và zoneless: “có async” không có nghĩa “đã đồng bộ UI”

### 9.1. Sự thay đổi mặc định của Angular

Theo tài liệu Angular:

- Angular 20 có thể bật zoneless bằng `provideZonelessChangeDetection()`.
- Từ Angular 21 trở đi, **zoneless là cấu hình mặc định** nếu ứng dụng không ghi đè bằng `provideZoneChangeDetection()`.
- `TestBed` trong Angular mới có cấu hình zoneless mặc định; với dự án chuyển tiếp cần kiểm tra providers và polyfills thực tế.

Trong dự án Angular 20 muốn dùng zoneless:

```ts
import { bootstrapApplication } from '@angular/platform-browser';
import { provideZonelessChangeDetection } from '@angular/core';
import { AppComponent } from './app.component';

bootstrapApplication(AppComponent, {
  providers: [provideZonelessChangeDetection()]
});
```

Đây là đoạn ví dụ bootstrap **cho Angular 20 hoặc khi bạn muốn chỉ định tường minh zoneless**. Với Angular 21–22, việc không thêm provider này có thể vẫn là zoneless theo mặc định. Không cài thêm ZoneJS hoặc bỏ provider hiện hữu khi chưa kiểm tra các thư viện phụ thuộc và test.

### 9.2. Angular cần một notification để render lại

Trong ứng dụng zoneless, Angular không suy luận mọi thay đổi state từ mọi `setTimeout`, Promise hoặc API trình duyệt bên ngoài. Những cơ chế thông báo có thể kích hoạt cập nhật gồm:

- Cập nhật một Signal **đang được template đọc**.
- `ChangeDetectorRef.markForCheck()` hoặc `ComponentRef.setInput(...)`.
- Event listener gắn bởi Angular trong template/host.
- `AsyncPipe`, vốn có thể thông báo Angular khi Observable có giá trị mới.

Ví dụ:

```ts
import {
  ChangeDetectionStrategy, Component, signal
} from '@angular/core';

@Component({
  selector: 'app-zoneless-counter',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<p>Đếm: {{ count() }}</p>`
})
export class ZonelessCounterComponent {
  readonly count = signal(0);

  incrementFromOutside(): void {
    this.count.update(value => value + 1);
  }
}
```

Khi `count` được đọc trong template, cập nhật Signal sẽ thông báo Angular rằng view cần được kiểm tra. Không cần dựa vào “Promise resolve thì Zone tự làm mới view”. `OnPush` phù hợp với kiểu cập nhật có notification; nó không có nghĩa “không thể chạy effect”, và zoneless cũng không làm `effect` trở thành callback chạy đồng bộ.

### 9.3. Test sát môi trường sản phẩm: đừng lạm dụng `detectChanges()`

Nếu test cứ gọi `fixture.detectChanges()` sau mỗi thao tác, bạn có thể vô tình làm một component không gửi notification **vẫn vượt qua test**, dù trên trang zoneless thực nó không cập nhật như mong muốn. Để kiểm tra cơ chế scheduling, hãy làm một test sử dụng:

1. Hành động cập nhật state mà người dùng/ứng dụng thật sẽ thực hiện.
2. `await fixture.whenStable()` để chờ Angular xử lý các công việc đang chờ trong môi trường test.
3. Assert DOM đầu ra sau khi framework đã ổn định.

Đối với một test muốn **đồng bộ hóa chủ động** ngay trong cùng test, `TestBed.tick()` là API phù hợp trong Angular mới. Hai mục đích khác nhau: `TestBed.tick()` yêu cầu đồng bộ ngay, còn `whenStable()` giúp kiểm tra hành vi với notification/scheduling gần thực tế hơn.

### Bảng phân biệt công cụ test

| Công cụ | Kiểm tra gì? | Sai lầm thường gặp |
| --- | --- | --- |
| `TestBed.tick()` | Buộc Angular xử lý công việc đồng bộ model–UI đang chờ | Nhầm với `tick(1000)` của `fakeAsync` |
| `await fixture.whenStable()` | Chờ ứng dụng/fixture ổn định theo lịch Angular | Quên rằng timer vô hạn hoặc pending task có thể khiến test không ổn định |
| `fixture.detectChanges()` | Kích hoạt change detection cho fixture | Dùng thay notification thực rồi kết luận code production chạy đúng zoneless |
| `TestBed.flushEffects()` | API cũ để flush pending effects | Hiện **deprecated**; Angular mới hướng dẫn `TestBed.tick()` |
| `fakeAsync` / `tick(ms)` | Điều khiển thời gian ảo của các timer được môi trường ZoneJS testing hỗ trợ | Nhầm `tick(ms)` với `TestBed.tick()`; chạy trong bộ test zoneless không có ZoneJS testing |
| `TestScheduler` (RxJS) | Điều khiển thời gian Observable/timer của RxJS trong marble test | Tưởng nó sẽ tự làm Angular render toàn bộ view |

**Hai `tick` có tên giống nhưng khác trách nhiệm:** `TestBed.tick()` là API của Angular testing để synchronize state/DOM; `tick(milliseconds)` trong `fakeAsync` dùng thời gian ảo của Zone testing. Không thể gọi chúng thay thế cho nhau.

## 10. Viết test cho lịch chạy effect trên Angular mới

Các ví dụ trong mục này sử dụng **`TestBed.tick()`** có trong tài liệu Angular mới (đặc biệt hữu ích ở Angular 21–22). Nếu dự án vẫn dùng Angular cũ chưa có API này hoặc có hợp đồng root effect khác, hãy dùng test API của phiên bản đó và **ghi rõ phiên bản khi so sánh kết quả**.

### 10.1. Test effect không phải callback đồng bộ của `set()`

Sử dụng `BatchProbeComponent` ở mục 5:

```ts
import { TestBed } from '@angular/core/testing';
import { BatchProbeComponent } from './batch-probe.component';

it('đọc giá trị cuối khi Angular đồng bộ hóa effect', () => {
  TestBed.configureTestingModule({
    imports: [BatchProbeComponent]
  });

  const fixture = TestBed.createComponent(BatchProbeComponent);
  TestBed.tick();
  const component = fixture.componentInstance;

  expect(component.seen).toEqual([0]);

  component.current.set(1);
  component.current.set(2);
  component.current.set(3);

  // Effect không được hiểu là đã chạy xong ngay trong các lệnh set().
  expect(component.seen).toEqual([0]);

  TestBed.tick();
  expect(component.seen).toEqual([0, 3]);

  fixture.destroy();
});
```

Test xác minh hai điều: đọc `component.current()` sau `set(3)` sẽ nhận `3` ngay, nhưng effect chỉ được assert sau khi Angular thực hiện synchronization; ba cập nhật liên tiếp có thể được **gom thành lần quan sát giá trị cuối**. Đừng mở rộng từ test này thành tuyên bố “mọi lần gọi effect trong mọi bản Angular luôn chạy đúng một lần ở một microtask cụ thể”.

### 10.2. Test cleanup khi dependency thay đổi và khi owner bị destroy

Sử dụng `CleanupProbeComponent` ở mục 6:

```ts
import { TestBed } from '@angular/core/testing';
import { CleanupProbeComponent } from './cleanup-probe.component';

it('cleanup lượt trước xảy ra trước lượt mới', () => {
  TestBed.configureTestingModule({
    imports: [CleanupProbeComponent]
  });

  const fixture = TestBed.createComponent(CleanupProbeComponent);
  const component = fixture.componentInstance;
  TestBed.tick();

  expect(component.trace).toEqual(['start:A']);

  component.token.set('B');
  TestBed.tick();
  expect(component.trace).toEqual([
    'start:A',
    'stop:A',
    'start:B'
  ]);

  fixture.destroy();
  expect(component.trace).toEqual([
    'start:A',
    'stop:A',
    'start:B',
    'stop:B'
  ]);
});
```

Kết quả xác minh **hợp đồng cleanup của chính effect**: khi chạy lại phải cleanup lượt cũ trước, khi owner bị destroy phải cleanup lượt hiện tại. Đây là test bền vững hơn việc đo một `setTimeout(0)` xem cleanup chạy trước hay sau.

### 10.3. Test root effect vẫn tồn tại sau khi một view bị destroy

Sử dụng `GlobalPreferenceAudit` từ mục 4:

```ts
import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { GlobalPreferenceAudit } from './global-preference-audit';

@Component({
  selector: 'app-empty-host',
  standalone: true,
  template: ''
})
class EmptyHostComponent {}

it('root effect thuộc root injector, không thuộc host view', () => {
  TestBed.configureTestingModule({
    imports: [EmptyHostComponent]
  });

  const audit = TestBed.inject(GlobalPreferenceAudit);
  TestBed.tick();
  expect(audit.observed).toEqual(['light']);

  const fixture = TestBed.createComponent(EmptyHostComponent);
  TestBed.tick();
  fixture.destroy();

  audit.theme.set('dark');
  TestBed.tick();
  expect(audit.observed).toEqual(['light', 'dark']);
});
```

Root service được tạo bởi TestBed root injector, và test vẫn giữ injector đó sống sau khi một fixture riêng bị destroy. Vì vậy effect root còn quan sát Signal. Khi `TestBed` kết thúc/reset và injector bị destroy, lifecycle của root effect cũng kết thúc. Điều này minh họa **phạm vi owner**, không cần đưa ra giả định về thứ tự với các component khác.

### 10.4. Test thay đổi Signal làm cập nhật DOM khi môi trường đã ổn định

Sử dụng `ZonelessCounterComponent` từ mục 9:

```ts
import {
  provideZonelessChangeDetection
} from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { ZonelessCounterComponent } from './zoneless-counter.component';

it('zoneless cập nhật view khi template đọc Signal', async () => {
  TestBed.configureTestingModule({
    imports: [ZonelessCounterComponent],
    providers: [provideZonelessChangeDetection()]
  });

  const fixture = TestBed.createComponent(ZonelessCounterComponent);
  await fixture.whenStable();
  expect(fixture.nativeElement.textContent).toContain('Đếm: 0');

  fixture.componentInstance.incrementFromOutside();
  await fixture.whenStable();

  expect(fixture.nativeElement.textContent).toContain('Đếm: 1');
  fixture.destroy();
});
```

Ở đây không gọi `fixture.detectChanges()` sau khi cập nhật Signal. Test kiểm chứng chính **notification do Signal được template đọc** kích hoạt cập nhật UI. Cấu hình provider tường minh giúp test có cùng chính sách zoneless trên Angular 20 trở lên; Angular 21–22 vốn dùng zoneless mặc định khi không bị override.

### 10.5. Test DOM sau render, không assert kích thước layout của JSDOM

Đối với `MeasuredLabelComponent` ở mục 7, một test chạy trong môi trường DOM giả lập không nên khẳng định chiều rộng pixel chính xác. Công cụ DOM giả thường trả kích thước `0` hoặc khác trình duyệt thật. Hãy xác nhận **render callback đã quan sát nội dung DOM**; dùng browser end-to-end khi cần đo layout/ResizeObserver thật.

```ts
import { TestBed } from '@angular/core/testing';
import { MeasuredLabelComponent } from './measured-label.component';

it('afterRenderEffect quan sát DOM đã được render trên browser', async () => {
  TestBed.configureTestingModule({
    imports: [MeasuredLabelComponent]
  });

  const fixture = TestBed.createComponent(MeasuredLabelComponent);
  await fixture.whenStable();

  fixture.componentInstance.title.set('Khóa học Signals và RxJS');
  await fixture.whenStable();

  const text = fixture.nativeElement.querySelector('p')
    as HTMLParagraphElement;
  expect(text.textContent).toContain('Khóa học Signals và RxJS');

  // widths là số lần đọc layout trong render callback,
  // không kiểm tra một giá trị pixel cụ thể ở môi trường test giả.
  expect(fixture.componentInstance.widths.length).toBeGreaterThan(0);
  fixture.destroy();
});
```

Test trên phải chạy ở một môi trường **có render callbacks của browser**. Không áp kỳ vọng này cho môi trường SSR, nơi `afterRenderEffect` được thiết kế **không chạy**. Nếu mục đích là chứng minh thứ tự chi tiết giữa DOM update và callback, có thể mở rộng component test bằng bộ log theo từng điểm quan sát thay vì dùng timeout tùy ý.

## 11. Đừng dùng effect làm bộ điều phối HTTP theo timing tình cờ

`effect` phù hợp để đồng bộ với API imperative, nhưng một pipeline HTTP có yêu cầu hủy request cũ nên được mô hình hóa bằng **Observable** hoặc một API async reactive chuyên dụng. Ví dụ tìm kiếm khóa học:

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  Subject, catchError, map, of, startWith,
  switchMap, timer
} from 'rxjs';

interface Course {
  id: string;
  title: string;
}

type SearchState =
  | { status: 'idle'; courses: Course[] }
  | { status: 'loading'; courses: Course[] }
  | { status: 'success'; courses: Course[] }
  | { status: 'error'; courses: Course[]; message: string };

@Injectable()
export class CourseSearchFacade {
  private readonly http = inject(HttpClient);
  private readonly queryCommands$ = new Subject<string>();

  readonly state = toSignal(
    this.queryCommands$.pipe(
      switchMap(raw => {
        const query = raw.trim();
        if (query.length < 2) {
          return of<SearchState>({
            status: 'idle', courses: []
          });
        }

        return timer(250).pipe(
          switchMap(() =>
            this.http.get<Course[]>('/api/courses', {
              params: { q: query }
            })
          ),
          map((courses): SearchState => ({
            status: 'success', courses
          })),
          catchError(() => of<SearchState>({
            status: 'error',
            courses: [],
            message: 'Không thể tìm kiếm khóa học.'
          })),
          startWith({
            status: 'loading', courses: []
          } as SearchState)
        );
      })
    ),
    { initialValue: { status: 'idle', courses: [] } as SearchState }
  );

  search(query: string): void {
    // Command được phát ngay từ handler và được switchMap nhận đồng bộ.
    this.queryCommands$.next(query);
  }
}
```

Điểm cần so sánh:

1. `Subject.next(query)` truyền sự kiện **đồng bộ** tới subscriber hiện có. Vì `toSignal` đã subscribe pipeline khi store được tạo trong injection context, `switchMap` nhận query mới ngay trong call stack của handler.
2. Khi query B đến, `switchMap` unsubscribe nhánh A ngay theo sự kiện, kể cả khi A đang chờ debounce hoặc HTTP. Nếu dùng Angular `HttpClient`, request A đang chạy sẽ được yêu cầu hủy.
3. Giá trị `state` được đọc bằng Signal trong template. Ta không dựa vào việc Angular `effect` chạy ở microtask nào để quyết định lúc hủy HTTP.
4. `catchError` nằm bên trong nhánh HTTP, nên lỗi một query không làm mất subscription tới nguồn command. Lần tìm kiếm kế tiếp vẫn có hiệu lực.

### So với `toObservable(signal)`

`toObservable` là công cụ phù hợp khi nguồn đầu vào là **state Signal**. Nhưng những cập nhật Signal liên tiếp có thể được gom đến lúc ổn định, và các lần phát sau có thể diễn ra bất đồng bộ theo lịch effect. Nếu yêu cầu **hủy request cũ ngay tại command** hoặc phải xử lý từng click theo đúng số lần, một luồng command như `Subject`/NgRx `Actions` rõ hơn.

Đây không phải khẳng định `toObservable` “sai”: nó đúng khi bạn cần quan sát **giá trị state cuối cùng**. Cần định nghĩa hợp đồng trước khi chọn cầu nối Signals–RxJS.

### Kiểm thử hủy không phụ thuộc lịch effect

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { CourseSearchFacade } from './course-search.facade';

it('command mới hủy request cũ ngay, không cần flush effect', () => {
  TestBed.configureTestingModule({
    providers: [
      CourseSearchFacade,
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const facade = TestBed.inject(CourseSearchFacade);
  const http = TestBed.inject(HttpTestingController);

  // Ví dụ này chỉ minh họa cấu trúc kiểm tra cancellation.
  // timer(250) phải được chạy qua timer giả hoặc TestScheduler
  // trước khi expectOne một HTTP thật.
  facade.search('angular');
  facade.search('x');
  expect(facade.state().status).toBe('idle');
  http.expectNone('/api/courses');

  http.verify();
});
```

Test ngắn trên chứng minh query ngắn **không khởi động HTTP sau khi hủy timer cũ**, nhưng chưa kiểm chứng request đang chạy bị abort, vì timer 250 ms chưa được tiến thời gian. Một test HTTP cancellation đầy đủ phải điều khiển được timer (ví dụ `fakeAsync/tick(ms)` trong môi trường Zone testing hoặc một scheduler tiêm vào pipeline để dùng `TestScheduler`), bắt request A đang pending, phát query B, rồi assert `requestA.cancelled === true`. **Đừng đánh đồng test không có HTTP với test hủy HTTP đang chạy.**

## 12. NgRx Effects và Angular signal effect không cùng mục đích

Tên “effect” xuất hiện ở hai hệ sinh thái:

- **Angular `effect`:** phản ứng với Signal được đọc, chịu lịch Angular và owner injection context.
- **NgRx Effects:** lắng nghe dòng **action**, chọn concurrency và chạy I/O rồi phát action kết quả; reducer cập nhật Store.

Ví dụ NgRx tìm kiếm với xử lý lỗi trong inner:

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { createAction, props } from '@ngrx/store';
import { catchError, map, of, switchMap } from 'rxjs';

interface Course {
  id: string;
  title: string;
}

export const searchRequested = createAction(
  '[Courses] Search Requested',
  props<{ query: string }>()
);
export const searchSucceeded = createAction(
  '[Courses API] Search Succeeded',
  props<{ courses: Course[] }>()
);
export const searchFailed = createAction(
  '[Courses API] Search Failed',
  props<{ message: string }>()
);

@Injectable()
export class CoursesEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly search$ = createEffect(() => this.actions$.pipe(
    ofType(searchRequested),
    switchMap(({ query }) =>
      this.http.get<Course[]>('/api/courses', {
        params: { q: query }
      }).pipe(
        map(courses => searchSucceeded({ courses })),
        catchError(() => of(searchFailed({
          message: 'Không thể tải khóa học.'
        })))
      )
    )
  ));
}
```

Reducer chỉ xử lý state đồng bộ, không khởi tạo HTTP. Nếu component cần hiển thị state NgRx bằng Signal, có thể dùng selector-as-Signal của phiên bản NgRx thích hợp. Việc đọc selector trong template không có nghĩa phải tạo một Angular `effect` mới để dispatch action hoặc gọi HTTP mỗi lần render.

**Điểm quan trọng về timing:** một action từ event handler là một sự kiện có danh tính; nó không phải một lần đánh giá lại của Angular signal effect. Với các nghiệp vụ phải xử lý **từng event**, chọn action/command stream; với đồng bộ trạng thái thuần theo phụ thuộc Signal, mới cân nhắc Angular `effect`.

## 13. Quy trình xác minh timing cho một dự án thật

Khi người khác báo “effect chạy sớm/quá muộn”, đừng sửa bằng `setTimeout(..., 0)` ngay. Một quy trình có thể tái lập gồm:

### Bước 1 — Ghi nhận phiên bản và loại môi trường

Ghi `@angular/core` thực tế, loại test runner, phiên bản Angular testing, có `provideZoneChangeDetection` hay không, ZoneJS/zoneless, browser hay SSR. Nếu issue chỉ xảy ra sau upgrade, hãy đọc **tài liệu đúng hai phiên bản** đang được so sánh.

### Bước 2 — Xác định nơi effect được tạo

Effect nằm trong component, service provide tại component hay root service? Nó có `manualCleanup` hoặc `injector` được truyền vào không? Cùng callback `effect` nhưng owner khác có thể chịu **thời điểm và vòng đời khác**.

### Bước 3 — Xác định dependency được đọc **đồng bộ**

Ghi những Signal được đọc trực tiếp trong callback, những Signal đọc có điều kiện, những lần đọc dùng `untracked` và những lần đọc sau `await`. Đặc biệt, thay đổi một Signal **không được đọc ở lần chạy trước** có thể không kích hoạt effect.

### Bước 4 — Ghi trace ở các ranh giới, không log tùy tiện

Có thể ghi bốn sự kiện:

```text
command:before-set
command:after-set
effect:run:<snapshot>
after-render:<DOM snapshot>
```

Sau đó test từng ranh giới theo contract: `set` cập nhật Signal ngay; effect quan sát sau synchronization; DOM mới chỉ được kiểm tra sau render. Tránh dùng log của hai effect không phụ thuộc nhau để suy ra một thứ tự thứ cấp mà Angular không hứa hẹn.

### Bước 5 — Thử hai phương pháp đồng bộ

- Với test unit muốn buộc chạy ngay việc đồng bộ đang pending: `TestBed.tick()` trong Angular mới.
- Với test tương tác muốn kiểm tra notification thực và DOM tự cập nhật: `await fixture.whenStable()`.

Không thay hai phương pháp đó bằng `await Promise.resolve()` chỉ vì một bản Angular cũ từng lên lịch root effect qua microtask. Nếu test cố ý chạy Angular 19–20, sử dụng đúng API ở bản đó và ghi rõ giả định.

### Bước 6 — Kiểm tra teardown

Thay dependency rồi xác minh `onCleanup` của lượt cũ; destroy component rồi xác minh effect/timer gắn component dừng; giữ root injector sống rồi xác minh root effect chưa bị destroy. Với HTTP, dùng `HttpTestingController` để kiểm tra request cũ có `cancelled` khi bị unsubscribe hay không.

### Bước 7 — Kiểm tra SSR/hydration riêng

Trên server, đường chạy có thể khác browser; không dùng DOM test browser để suy về SSR. Các render callback chạy ở browser nhưng vẫn cần cân nhắc hydration. Với tác vụ browser-only và dữ liệu riêng tư, test ngăn việc gọi API browser ở môi trường server và test reset state/caching khi đổi phiên.

## 14. Kiểm thử hủy HTTP đầy đủ trong môi trường ZoneJS testing

Ví dụ này bổ sung phần `HttpTestingController` ở mục 11: nó chứng minh **request A đã khởi động thật và sau đó được hủy**. Do dùng `fakeAsync/tick(ms)`, đoạn test **yêu cầu bộ test có hỗ trợ ZoneJS testing**; nếu dự án là zoneless hoàn toàn, hãy thay việc điều khiển timer bằng scheduler tiêm qua dependency hoặc kiểm thử với `TestScheduler` thay vì cố chạy `fakeAsync` mà không có Zone.

```ts
import { provideZoneChangeDetection } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  fakeAsync, TestBed, tick
} from '@angular/core/testing';
import { CourseSearchFacade } from './course-search.facade';

it('người dùng đổi query thì hủy HTTP A và tải B', fakeAsync(() => {
  TestBed.configureTestingModule({
    providers: [
      provideZoneChangeDetection(),
      CourseSearchFacade,
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const facade = TestBed.inject(CourseSearchFacade);
  const http = TestBed.inject(HttpTestingController);

  facade.search('angular');
  tick(250);

  const requestA = http.expectOne(req =>
    req.url === '/api/courses'
    && req.params.get('q') === 'angular'
  );
  expect(requestA.cancelled).toBeFalse();

  // Command phát đồng bộ, nên switchMap unsubscribe A ngay.
  facade.search('rxjs');
  expect(requestA.cancelled).toBeTrue();
  expect(facade.state().status).toBe('loading');

  tick(250);
  const requestB = http.expectOne(req =>
    req.url === '/api/courses'
    && req.params.get('q') === 'rxjs'
  );
  requestB.flush([{ id: 'c1', title: 'Khóa học RxJS' }]);

  expect(facade.state().status).toBe('success');
  http.verify({ ignoreCancelled: true });
}));
```

**Giá trị của test:** thời điểm unsubscribe A được xác minh ngay sau `facade.search('rxjs')` — dựa trên semantics của command stream và `switchMap`, không dựa vào việc Angular `effect` được flush trong microtask nào. `fakeAsync/tick(250)` ở đây chỉ dùng để cho timer debounce đi tới bước subscribe HTTP.

Nếu hệ thống dùng `toObservable(querySignal)` làm nguồn cho pipeline, thời điểm một giá trị Signal được chuyển thành lần phát của Observable còn chịu lịch effect; không thể áp nguyên xi kỳ vọng “hủy trong cùng stack `query.set(...)`” của ví dụ `Subject` mà không kiểm chứng lại.

## 15. Những sai lầm dễ gặp khi so sánh phiên bản và môi trường

| Nhận định hoặc cách làm | Vì sao sai hoặc thiếu | Cách xác minh/sửa |
| --- | --- | --- |
| “`signal.set` làm effect chạy đồng bộ ngay.” | Signal cập nhật đồng bộ, effect do Angular lập lịch. | Đọc Signal ngay sau set, nhưng kiểm effect sau synchronization. |
| “Mọi Angular root effect luôn là microtask.” | Tài liệu API 19–20 và tài liệu 21–22 mô tả **khác nhau**. | Đọc docs theo `@angular/core` đang dùng; dùng TestBed đúng phiên bản. |
| “`effect` chạy xong thì DOM mới đã render.” | View effect được xử lý trước khi view được kiểm tra/render theo docs mới. | Dùng `afterNextRender`/`afterRenderEffect` cho DOM sau render. |
| “Mỗi `set` sinh một lần chạy effect.” | Thay đổi liên tiếp có thể được gộp khi Angular ổn định state. | Test trạng thái cuối; dùng event stream khi phải xử lý từng command. |
| “Effect theo dõi mọi Signal được nhắc tên trong callback.” | Chỉ những Signal được **đọc** ở lần chạy gần nhất được track. | Kiểm nhánh điều kiện, `untracked` và read sau `await`. |
| “Đọc Signal sau `await` vẫn luôn tạo dependency.” | Reactive context chỉ theo dõi các lần đọc đồng bộ của lượt effect. | Đọc snapshot trước await, đồng thời xử lý stale async. |
| “Gọi `fixture.detectChanges()` liên tục là test zoneless tốt.” | Có thể che thiếu notification mà production cần. | Có test dùng `fixture.whenStable()` sau notification thật. |
| “`TestBed.tick()` tương đương `tick(1000)`.” | Một API synchronize Angular, một API điều khiển thời gian ảo của fakeAsync. | Chọn công cụ theo việc cần test; không dùng thay thế tùy ý. |
| “`flushEffects` là lựa chọn chuẩn cho mọi Angular.” | Trong tài liệu mới, API đã deprecated, hướng tới `TestBed.tick()`. | Giữ legacy test theo version; migrate khi phù hợp. |
| “Zoneless có nghĩa không cần change detection.” | Angular vẫn phải đồng bộ view dựa trên notification. | Sử dụng Signal trong template, `AsyncPipe`, `markForCheck`. |
| “Một `setTimeout` bất kỳ sẽ làm UI zoneless cập nhật.” | Timer ngoài Angular không mặc nhiên gửi notification cho view. | Cập nhật Signal được theo dõi hoặc thông báo rõ bằng API Angular. |
| “Angular `effect` chắc chắn chỉ chạy ở browser.” | Component/service có thể xuất hiện trong SSR; chỉ render callback là browser-only. | Guard browser API hoặc dùng render callback đúng mục đích. |
| “`afterRenderEffect` chạy trên server.” | Render callback không chạy trên server. | Có kiểm thử riêng cho browser và SSR. |
| “`afterRenderEffect` đảm bảo mọi node đã hydrated.” | Docs không đưa ra bảo đảm ấy. | Cẩn thận thao tác DOM trong quá trình hydration. |
| “`onCleanup` chạy ngay tại mọi lần `set`.” | Cleanup chạy trước lượt effect kế hoặc khi destroy, theo lịch effect. | Test trace start/stop sau `TestBed.tick()`. |
| “Root effect tự hủy khi một component đã inject service bị destroy.” | Owner là root injector, không phải component tiêu thụ. | Test dọn fixture rồi cập nhật Signal của root service. |
| “Effect có thể thay `switchMap` để hủy HTTP cũ mà không cần thiết kế race.” | Timing effect không định nghĩa hàng đợi command hoặc cancellation của Promise. | Dùng RxJS/NgRx với concurrency và teardown tường minh. |
| “Hủy request client bảo đảm server chưa xử lý gì.” | Server có thể đã nhận hoặc xử lý thao tác ghi. | Idempotency và hợp đồng phía server cho nghiệp vụ nhạy cảm. |

## 16. Bài tập tự luyện

### Bài 1 — Nhận diện thay đổi theo phiên bản

Dự án A dùng Angular 20, dự án B dùng Angular 22. Một test root effect dùng `await Promise.resolve()` rồi khẳng định effect đã chạy. Vì sao test này thiếu bền vững khi chuyển từ A sang B? Hãy thiết kế một test dựa trên đồng bộ Angular mà không assert thứ tự microtask cụ thể.

### Bài 2 — Phân biệt component và root

Một component tạo effect log `query()`, một root service tạo effect log `theme()`. Khi đóng component nhưng vẫn giữ root service, điều gì nên xảy ra? Cần kiểm tra `DestroyRef` và `EffectRef` của từng effect ở ranh giới nào?

### Bài 3 — Dự đoán batching

Trong một handler đồng bộ:

```ts
count.set(1);
count.set(2);
count.set(3);
console.log(count());
```

Giá trị `console.log` là gì? Có được khẳng định Angular `effect` đã log đủ `1, 2, 3` tại đúng ba lượt khác nhau không? Nếu cần phát ba sự kiện audit độc lập, nên dùng cơ chế nào?

### Bài 4 — Dependency động và `untracked`

Một effect chỉ đọc `courseId()` khi `enabled()` là true. Khi disabled, thay `courseId` có cần làm effect chạy không? Nếu muốn log `unreadCount` kèm courseId nhưng chỉ chạy khi courseId đổi, hãy dùng `untracked` như thế nào?

### Bài 5 — Cleanup timer

Một effect tạo interval khi `enabled()` true. Hãy viết `onCleanup` và nêu ba mốc quan sát: chạy effect lần đầu, đổi enabled khiến chạy lại, destroy owner. Vì sao không nên khẳng định callback cleanup phải chạy đồng bộ ngay tại `enabled.set(false)`?

### Bài 6 — DOM trước và sau render

Bạn cần đo `getBoundingClientRect().width` sau khi một Signal thay đổi dòng chữ. Nên đặt phép đo trong `effect`, `computed`, `afterNextRender` hay `afterRenderEffect`? Nếu đo lại nhiều lần theo dependency thì chọn callback/phases nào? Có kỳ vọng chạy trên SSR không?

### Bài 7 — So sánh hai test

Test A gọi `fixture.detectChanges()` thủ công sau mỗi lần thay một property thường. Test B thay một Signal được template đọc rồi `await fixture.whenStable()`. Trong môi trường zoneless, test nào cho tín hiệu tốt hơn về việc component đã thông báo Angular đúng cách?

### Bài 8 — Hủy HTTP ngay lúc người dùng đổi query

Với luồng `Subject<string>` truyền vào `switchMap`, phát query A rồi query B khi HTTP A đang pending. Giải thích tại sao teardown A có thể diễn ra ngay trong lời gọi `subject.next('B')`. Vì sao không nên mặc định kết luận y hệt đối với `toObservable(querySignal)`?

### Bài 9 — SSR và analytics

Một component phát event analytics “Đã xem trang” trong constructor của `effect`, đồng thời SSR render trang và browser hydrate lại. Có rủi ro gì? Đề xuất ranh giới nào tránh chạy event sai môi trường hoặc lặp lại?

### Bài 10 — Đổi API test theo dự án

Người học gặp test dùng `TestBed.flushEffects()` nhưng API mới khuyên dùng `TestBed.tick()`. Nên thay thế cơ học mọi chỗ hay kiểm tra mục đích test trước? Phân biệt tình huống cần synchronize model–UI với tình huống cần tiến thời gian timer RxJS 250 ms.

### Gợi ý đối chiếu

1. Tài liệu Angular 20 mô tả root effect theo microtask, còn 21–22 đưa root vào synchronization. Test mới có thể dùng `TestBed.tick()` để đồng bộ hóa rồi assert kết quả; không phụ thuộc `await Promise.resolve()`.
2. Component effect tự cleanup theo owner component; root effect tiếp tục sống theo root injector. Giữ trace ở cả hai, destroy fixture rồi cập nhật root Signal và synchronize để đối chiếu.
3. `count()` ngay sau ba set trả `3`. Effect có thể chỉ đọc giá trị cuối; dùng command `Subject` hoặc action nếu audit phải giữ mỗi event.
4. Khi disabled không đọc `courseId` nên không track nó. Khi enabled và effect đọc courseId, lần đọc `unreadCount` có thể dùng `untracked(unreadCount)` để tránh dependency không mong muốn.
5. `onCleanup(() => clearInterval(id))`. Cleanup chạy trước effect chạy lại hoặc khi destroy; không dùng `set` như đồng hồ xác định đã cleanup xong.
6. Với phép đo khi Signal liên tục đổi, dùng `afterRenderEffect({ read: ... })`; với một lần khởi tạo dùng `afterNextRender`. Render callback chạy browser, không chạy SSR.
7. Test B kiểm tra cơ chế notification thực; A có thể che thiếu notification, dù vẫn hữu ích cho test unit có mục tiêu khác.
8. `Subject.next` phát đồng bộ cho subscriber; `switchMap` unsubscribe inner A trước khi subscribe B. `toObservable` dựa trên lịch effect và có thể gom cập nhật.
9. SSR và browser có thể tạo các instance và xử lý logic riêng, nên analytics có nguy cơ lặp hoặc chạy trên server. Ràng buộc event browser với định danh/deduplication rõ; không phát giao dịch nghiệp vụ khi render.
10. Kiểm tra lý do dùng `flushEffects` và version. `TestBed.tick()` đồng bộ Angular; `fakeAsync/tick(250)` hoặc `TestScheduler` tiến timer giả; chúng không tương đương.

## 17. Tóm tắt áp dụng

**Đừng lấy một thứ tự chạy effect quan sát được ở một phiên bản làm hợp đồng cho mọi Angular.** Hãy bắt đầu từ phiên bản core đang cài, xác định effect ở **view hay root**, môi trường có **ZoneJS hay zoneless**, và cần quan sát **Signal**, **DOM sau render**, **subscription** hay **side effect nghiệp vụ**.

Một phép kiểm chứng tốt luôn tách bốn mốc:

1. **Giá trị Signal:** đọc `signal()` ngay sau `set` để xác nhận dữ liệu đồng bộ.
2. **Effect:** gọi `TestBed.tick()` hoặc chờ synchronization theo API của phiên bản test, rồi xác minh giá trị mà effect đã đọc và cleanup.
3. **DOM:** dùng `fixture.whenStable()` trong test tương tác; dùng `afterRenderEffect`/`afterNextRender` nếu công việc cần DOM đã render.
4. **I/O/cancellation:** dùng RxJS/NgRx và `HttpTestingController` để kiểm số request, kết quả lỗi và việc hủy; không suy kết quả nghiệp vụ từ vị trí effect trên hàng đợi microtask.

Nếu công việc là **trạng thái dẫn xuất**, hãy chọn `computed`. Nếu công việc là **đồng bộ với hệ thống imperative** khi Signal đổi, cân nhắc `effect` và cleanup. Nếu công việc cần **DOM đã render**, dùng render callback đúng phase. Nếu công việc là **hành động HTTP theo từng input/action**, dùng pipeline RxJS hoặc NgRx Effects với vòng đời, lỗi và retry có chủ sở hữu rõ.

## Tài liệu tham khảo

- [Angular — Side effects for non-reactive APIs](https://angular.dev/guide/signals/effect): thời điểm view/root effect, cleanup và `afterRenderEffect` theo tài liệu hiện hành.
- [Angular — API effect hiện hành](https://angular.dev/api/core/effect): mô tả lịch chạy effect của phiên bản mới.
- [Angular 19 — API effect](https://v19.angular.dev/api/core/effect): mô tả root effect như microtask trong Angular 19.
- [Angular 20 — API effect](https://v20.angular.dev/api/core/effect): mô tả root effect trong Angular 20 và API ổn định.
- [Angular 21 — Hướng dẫn effect](https://v21.angular.dev/guide/signals/effect): root/view effect chạy trong synchronization theo tài liệu Angular 21.
- [Angular — Signals](https://angular.dev/guide/signals): dependency động, `untracked` và ngữ cảnh reactive.
- [Angular — afterRenderEffect](https://angular.dev/api/core/afterRenderEffect): callback DOM sau render và các phase.
- [Angular — Zoneless](https://angular.dev/guide/zoneless): cấu hình mặc định mới, notification và kiểm thử.
- [Angular — TestBed](https://angular.dev/api/core/testing/TestBed): `tick` và deprecation của `flushEffects`.
- [Angular — SSR](https://angular.dev/guide/ssr): render phía server, hydration và browser-only render callbacks.
- [Angular — Release policy](https://angular.dev/reference/releases): các phiên bản còn hỗ trợ và lịch release.
- [Angular — HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController`, `cancelled` và verify.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap): hủy observable con khi có event mới.
- [RxJS — TestScheduler](https://rxjs.dev/guide/testing/marble-testing): thời gian ảo và kiểm thử subscription.
- [NgRx — Effects](https://ngrx.io/guide/effects): xử lý action bất đồng bộ, hủy request và phát action kết quả.



