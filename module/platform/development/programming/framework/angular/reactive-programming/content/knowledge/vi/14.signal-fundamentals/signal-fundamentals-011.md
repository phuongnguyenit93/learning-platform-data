# Xác định phạm vi owner và vòng đời trạng thái Signal

Một trang tìm kiếm Angular hoạt động đúng ở lần mở đầu, nhưng sau khi người dùng rời trang rồi quay lại, ô tìm kiếm vẫn giữ từ khóa cũ. Trong một tình huống khác, hai bảng dữ liệu ở hai vị trí trên màn hình lại vô tình cập nhật lẫn nhau; hoặc component đã biến mất nhưng timer, HTTP, listener vẫn còn hoạt động. Những triệu chứng này có chung một câu hỏi kiến trúc: **ai sở hữu trạng thái Signal, và trạng thái cùng các tác vụ liên quan phải sống đến khi nào?**

Trong Angular, `signal` là một giá trị phản ứng có thể đọc qua lời gọi hàm; `computed` dẫn xuất giá trị, còn `effect` chạy công việc đồng bộ với hệ thống bên ngoài. Bản thân `signal()` **không mang một cơ chế tự hủy theo component**. Vòng đời của một Signal chủ yếu phụ thuộc nơi giữ tham chiếu tới nó, trong khi vòng đời của `effect` hoặc subscription từ `toSignal` còn phụ thuộc vào **injection context** và `DestroyRef`. Nếu trộn các khái niệm này, ứng dụng dễ giữ sai dữ liệu, tạo request thừa và khó kiểm soát tài nguyên.

Bài thuộc chương **Signals** trong mô-đun **ANGULAR_REACTIVE_PROGRAMMING**. Mục tiêu của mô-đun là tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Chúng ta sẽ chọn ranh giới owner rõ ràng, triển khai một ví dụ thực tế và kiểm tra việc cô lập dữ liệu cũng như cleanup.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **owner** của trạng thái Signal theo nghĩa kiến trúc: ai tạo, ai được sửa, ai được đọc và ai quyết định khi nào không còn cần trạng thái.
2. Phân biệt vòng đời của **giá trị Signal** với vòng đời của **component, injector, service, computed, effect và subscription**.
3. Chọn nơi đặt state: field của component, service được provide tại component, route/feature hoặc root injector; hiểu vì sao cùng một class service có thể tạo nhiều instance.
4. Dùng `asReadonly`, `computed` và API command để phân định quyền đọc/ghi thay vì cho mọi component tùy ý thay đổi state.
5. Hiểu mối liên hệ giữa `DestroyRef`, `effect(onCleanup)`, `toSignal`, `toObservable`, `takeUntilDestroyed` và teardown của HTTP/timer.
6. Kết hợp Signals với RxJS và NgRx để cô lập trạng thái, hủy tác vụ cũ và kiểm thử trạng thái có được reset đúng phạm vi hay không.

## 2. “Owner” là hợp đồng kiến trúc, không phải một thuộc tính thần kỳ

Ví dụ đơn giản:

```ts
import { computed, signal } from '@angular/core';

const quantity = signal(2);
const unitPrice = signal(150_000);
const total = computed(() => quantity() * unitPrice());

console.log(total()); // 300000
quantity.set(3);
console.log(total()); // 450000
```

`quantity` và `unitPrice` là các writable Signal. `total` là một Signal dẫn xuất, chỉ đọc. Trong mã này không có “component owner” nào được gán vào đối tượng `signal`; chúng chỉ tồn tại và còn truy cập được khi chương trình giữ tham chiếu tới chúng.

Ở cấp ứng dụng, hãy xác định **owner** qua bốn câu hỏi:

| Câu hỏi | Ý nghĩa thực hành |
| --- | --- |
| Ai tạo trạng thái? | Component, service instance, feature store hay root store? |
| Ai được phép thay đổi? | Một event handler/command, reducer, hoặc những thành phần cùng nắm writable Signal? |
| Ai được đọc? | Một template, nhiều component con, nhiều route hay toàn ứng dụng? |
| Khi nào phải reset/dọn? | Khi component bị hủy, khi rời một quy trình, khi chuyển tài khoản hoặc khi ứng dụng kết thúc? |

**Quy tắc định hướng:** đặt state ở **phạm vi nhỏ nhất vẫn đáp ứng được các bên cần chia sẻ nó**. State của một bảng bộ lọc cục bộ không nhất thiết phải sống ở root; state đăng nhập dùng chung có thể cần phạm vi rộng hơn, cùng chính sách reset khi logout.

### Vòng đời dữ liệu khác vòng đời tài nguyên

Hai loại thứ thường được gọi chung là “state”:

1. **Dữ liệu:** chuỗi query, danh sách khóa học, cờ mở/đóng, object nhận từ HTTP. Các giá trị này nằm trong Signal và có thể được garbage collector thu hồi khi không còn tham chiếu.
2. **Tài nguyên có teardown:** subscription RxJS, HTTP pending, timer, event listener, `effect` đang được Angular quản lý. Chúng cần bị dừng/dọn theo vòng đời owner tương ứng.

Việc component bị destroy không “gọi `complete()`” trên một writable Signal thông thường. Ngược lại, nếu một root service vẫn giữ tham chiếu tới Signal, giá trị đó có thể tiếp tục tồn tại sau khi component tiêu thụ nó đã biến mất. **Không lấy garbage collection làm thay thế cho unsubscribe/teardown của các tác vụ dài hạn.**

## 3. Ba phạm vi sở hữu phổ biến

### 3.1. State cục bộ ở component

```ts
import { Component, computed, signal } from '@angular/core';

@Component({
  selector: 'app-course-filter',
  standalone: true,
  template: `
    <button (click)="toggleAdvanced()">
      {{ showAdvanced() ? 'Ẩn' : 'Hiện' }} bộ lọc nâng cao
    </button>
    <p>{{ description() }}</p>
  `
})
export class CourseFilterComponent {
  readonly showAdvanced = signal(false);
  readonly description = computed(() =>
    this.showAdvanced()
      ? 'Đang hiện bộ lọc nâng cao'
      : 'Đang ẩn bộ lọc nâng cao'
  );

  toggleAdvanced(): void {
    this.showAdvanced.update(previous => !previous);
  }
}
```

Mỗi **component instance** tạo một `showAdvanced` riêng. Khi Angular tạo component mới, field initializer chạy lại, nên state bắt đầu bằng `false`. Khi component bị hủy, Angular dọn những tài nguyên gắn với view/injection context; nếu không còn tham chiếu ngoài, các Signal cục bộ có thể được thu hồi.

Đây là lựa chọn tốt cho trạng thái ngắn hạn như mở popup, tab đang chọn, trang phân trang riêng hoặc chuỗi tìm kiếm của một widget độc lập.

### 3.2. State trong service được cung cấp ở component

Khi component và nhiều component con cần dùng chung một trạng thái nhưng không muốn đưa nó lên toàn ứng dụng, tạo **một instance service cho mỗi component owner**:

```ts
import { Injectable, signal } from '@angular/core';

@Injectable()
export class FilterPanelStore {
  private readonly selectedCategoryState = signal<string | null>(null);
  readonly selectedCategory = this.selectedCategoryState.asReadonly();

  chooseCategory(category: string | null): void {
    this.selectedCategoryState.set(category);
  }
}
```

```ts
import { Component, inject } from '@angular/core';

@Component({
  selector: 'app-filter-panel',
  standalone: true,
  providers: [FilterPanelStore],
  template: `
    <button (click)="choose('angular')">Chọn Angular</button>
    <button (click)="choose(null)">Xóa lựa chọn</button>
    <p>Đang chọn: {{ store.selectedCategory() ?? 'Tất cả' }}</p>
  `
})
export class FilterPanelComponent {
  readonly store = inject(FilterPanelStore);

  choose(value: string | null): void {
    this.store.chooseCategory(value);
  }
}
```

Mỗi `FilterPanelComponent` có một instance `FilterPanelStore` riêng; các component con được tạo trong nhánh injector phù hợp có thể inject **cùng instance của panel**. Vì thế hai panel độc lập không đè lên bộ lọc của nhau. Tạo component mới sẽ tạo store mới và state ban đầu mới.

### 3.3. State trong root service

```ts
import { Injectable, signal } from '@angular/core';

type Theme = 'light' | 'dark';

@Injectable({ providedIn: 'root' })
export class ThemePreferences {
  private readonly themeState = signal<Theme>('light');
  readonly theme = this.themeState.asReadonly();

  setTheme(value: Theme): void {
    this.themeState.set(value);
  }
}
```

Các component inject `ThemePreferences` từ cùng **root injector** thường nhận cùng một service instance. Khi người dùng rời một route rồi quay lại, state trong root service thường vẫn còn. Điều này **đúng** với sở thích giao diện dùng chung, nhưng thường **sai** nếu bạn vô tình đặt state “đang nhập biểu mẫu tạo đơn” tại root và mong nó tự reset khi đóng form.

Root injector có phạm vi **trong một ứng dụng Angular**, không tự tạo state chung giữa các tab trình duyệt hay các phiên người dùng. Trong ứng dụng SSR, không dùng biến module-level/static có thể dùng chung giữa các yêu cầu khác nhau để lưu dữ liệu riêng của người dùng. Cần xác định rõ ranh giới injector trên server và dữ liệu nào được phép lưu bền.

### Bảng lựa chọn owner

| Nơi sở hữu | Chia sẻ với ai? | Thời gian tồn tại điển hình | Ví dụ |
| --- | --- | --- | --- |
| Field `signal` trên component | Một component/view; có thể truyền xuống child qua input | Theo instance component | Mở menu, query cục bộ |
| Service trong `providers` của component | Component owner và nhánh con dùng injector đó | Theo instance host component/injector | Wizard, panel filter độc lập |
| Service ở route/feature injector | Các thành phần lấy instance từ injector của feature | Theo **vòng đời injector feature**, không mặc định mỗi lần navigation | Trạng thái cho một khu vực ứng dụng |
| Root service `providedIn: 'root'` | Các consumer dùng cùng root injector | Thường suốt vòng đời ứng dụng | Chủ đề giao diện, state dùng chung |
| NgRx global Store hoặc feature state | Những nơi truy cập Store/feature đã cấu hình | Theo phạm vi cung cấp và vòng đời store/feature | Dữ liệu nghiệp vụ chia sẻ qua nhiều màn hình |

**Cẩn thận với route providers:** route injector có thể được router giữ để tái sử dụng; **không nên mặc định rằng rời một URL đồng nghĩa route-scoped service sẽ bị destroy ngay**. Nếu yêu cầu chắc chắn “mỗi lần tạo màn hình có state mới”, component `providers` là ranh giới dễ chứng minh hơn. Nếu cần state sống qua điều hướng, chọn phạm vi rộng hơn một cách có chủ đích.

## 4. Ai được sửa Signal? Giữ một nguồn sự thật rõ ràng

Một Signal được export ra ngoài dưới dạng writable cho phép bất kỳ consumer nào có tham chiếu gọi `set` hoặc `update`. Điều này làm owner khó bảo đảm bất biến nghiệp vụ:

```ts
import { Injectable, signal } from '@angular/core';

@Injectable()
export class CounterStoreWrong {
  // Không nên công khai writable nếu chỉ store được quyền thay đổi.
  readonly count = signal(0);
}

// Bất kỳ consumer nào cũng có thể store.count.set(-999).
```

Thay bằng writable private và Signal chỉ đọc:

```ts
import { Injectable, computed, signal } from '@angular/core';

@Injectable()
export class CartStore {
  private readonly itemsState = signal<ReadonlyArray<{
    id: string;
    price: number;
  }>>([]);

  readonly items = this.itemsState.asReadonly();
  readonly total = computed(() =>
    this.items().reduce((sum, item) => sum + item.price, 0)
  );

  add(item: { id: string; price: number }): void {
    if (item.price < 0) {
      throw new Error('Đơn giá không hợp lệ');
    }
    this.itemsState.update(items => [...items, item]);
  }

  clear(): void {
    this.itemsState.set([]);
  }
}
```

Store là **owner của thao tác ghi**, còn template và component con chỉ đọc `items()`, `total()`. Chúng cần gọi `store.add(...)` hoặc `store.clear()` để thay đổi state qua ranh giới có kiểm soát.

**Lưu ý về `asReadonly`:** nó **không deep-freeze** object hay mảng. Nếu Signal chứa một object mutable và bạn cho phép consumer sửa trực tiếp các property của object đó, TypeScript/Angular không thể đảm bảo mọi thay đổi được theo dõi. Hãy dùng kiểu `ReadonlyArray`/readonly properties và cập nhật bất biến:

```ts
// NÊN: tạo tham chiếu mảng mới.
this.itemsState.update(items => [...items, newItem]);

// KHÔNG NÊN: sửa mảng đang giữ rồi set cùng tham chiếu.
const items = this.itemsState();
// items.push(newItem);  // còn vi phạm ReadonlyArray nếu kiểu đúng.
// this.itemsState.set(items);
```

Angular Signals mặc định dựa trên phép so sánh giá trị theo tham chiếu/`Object.is` ở nhiều trường hợp. Đột biến object/mảng trong cùng tham chiếu có thể không kích hoạt cập nhật phụ thuộc. Khi cần tối ưu equality riêng, chỉ khai báo `equal` khi hiểu rõ sự kiện thay đổi nào phải được xem là khác biệt.

## 5. Vòng đời của `computed` khác vòng đời của `effect`

### `computed`: phép dẫn xuất, không phải lệnh thực thi

`computed` theo dõi các Signal đã đọc trong lần tính gần nhất, được memoize và thường đánh giá **lười** khi có người đọc. Khi dependency đổi, computed trở nên không còn hợp lệ và tính lại khi cần.

```ts
import { computed, signal } from '@angular/core';

interface Course {
  id: string;
  title: string;
}

const query = signal('');
const courses = signal<Course[]>([]);

const visibleCourses = computed(() => {
  const normalized = query().trim().toLowerCase();
  return courses().filter(course =>
    course.title.toLowerCase().includes(normalized)
  );
});
```

Đây là state dẫn xuất, **không cần tự subscribe** vào `query`. Không đặt HTTP, `subscribe()`, `localStorage.setItem` hoặc `dispatch` trong `computed`, vì nó không phải nơi bảo đảm một side effect sẽ chạy đúng một lần.

### `effect`: được Angular quản lý theo injection context

`effect` chạy một callback và ghi nhận Signal nào được đọc; khi dependency thay đổi, Angular sắp lịch chạy lại. Nó phù hợp để **đồng bộ Signal với hệ thống imperative bên ngoài** mà không có biểu diễn thuần tương đương.

```ts
import { Component, effect, inject, signal } from '@angular/core';
import { Title } from '@angular/platform-browser';

@Component({
  selector: 'app-course-heading',
  standalone: true,
  template: `
    <h1>{{ heading() }}</h1>
    <button (click)="heading.set('Khóa học mới')">Đổi tiêu đề</button>
  `
})
export class CourseHeadingComponent {
  private readonly title = inject(Title);
  readonly heading = signal('Danh sách khóa học');

  private readonly titleSync = effect(() => {
    this.title.setTitle(this.heading());
  });
}
```

`effect` được tạo trong injection context của component, nên Angular mặc định dọn effect khi context đó bị hủy. Nếu effect được tạo ở **root service**, owner khác: nó có thể tiếp tục chạy dù một component tiêu thụ đã bị hủy, vì root service vẫn sống.

Không dùng `effect` để tạo chuỗi các `set` từ Signal này sang Signal khác khi có thể dùng `computed`. Cũng không nên đặt một lệnh POST/ghi nghiệp vụ vào effect chỉ vì một Signal thay đổi: effect có thể chạy lại theo lịch phản ứng, không tương đương hành động “người dùng bấm gửi” có danh tính.

### Cleanup khi một lần chạy effect bị thay thế

`effect` hỗ trợ callback `onCleanup` để dọn tài nguyên của **lần chạy trước** khi effect chạy lại, hoặc khi effect bị destroy:

```ts
import { Component, effect, signal } from '@angular/core';

@Component({
  selector: 'app-local-clock',
  standalone: true,
  template: `
    <button (click)="enabled.update(value => !value)">
      {{ enabled() ? 'Tạm dừng' : 'Bắt đầu' }}
    </button>
    <p>Đã đếm {{ seconds() }} giây.</p>
  `
})
export class LocalClockComponent {
  readonly enabled = signal(false);
  readonly seconds = signal(0);

  private readonly timerEffect = effect(onCleanup => {
    if (!this.enabled()) return;

    const handle = setInterval(() => {
      this.seconds.update(value => value + 1);
    }, 1000);

    onCleanup(() => clearInterval(handle));
  });
}
```

Khi `enabled` đổi sang false, Angular lên lịch chạy lại effect; callback cleanup của lượt trước dọn interval. Khi component bị destroy, interval cũng được dọn. Đây là ví dụ **effect đồng bộ tài nguyên imperative với state**. Với một pipeline HTTP/polling phức tạp, RxJS `switchMap` cùng cơ chế teardown thường cung cấp ranh giới điều phối và kiểm thử thuận tiện hơn.

**Chú ý:** `effect` không phải API đảm bảo interval bị hủy **đồng bộ ngay tại dòng `enabled.set(false)`**; việc chạy lại chịu lịch của Angular. Nếu yêu cầu hủy request cũ **ngay trong một command**, dùng ranh giới RxJS hoặc một cơ chế cancel tường minh gắn với command thay vì mặc định trông chờ vòng chạy effect.

### `manualCleanup` và `EffectRef`

Theo mặc định, Angular đăng ký cleanup effect với owning context. Nếu cố ý tạo effect với `manualCleanup: true`, bạn nhận trách nhiệm giữ `EffectRef` và gọi `destroy()` đúng lúc; làm vậy chỉ khi vòng đời được thiết kế cụ thể. Không bật `manualCleanup` để “giữ chạy mãi” mà không có owner rõ ràng.

## 6. `DestroyRef`: xác định vòng đời của tài nguyên gắn với owner

`DestroyRef` là API để đăng ký callback khi một injection context bị destroy. Nó không biến Signal thành Observable có `complete`, mà cung cấp một **điểm dọn tài nguyên** cho những gì gắn với context.

```ts
import { Component, DestroyRef, inject, signal } from '@angular/core';

@Component({
  selector: 'app-external-subscription',
  standalone: true,
  template: `<p>{{ ticks() }}</p>`
})
export class ExternalSubscriptionComponent {
  readonly ticks = signal(0);
  private readonly destroyRef = inject(DestroyRef);

  constructor() {
    const handle = setInterval(() => this.ticks.update(n => n + 1), 1000);
    this.destroyRef.onDestroy(() => clearInterval(handle));
  }
}
```

Ở ví dụ này, `setInterval` là tài nguyên imperative được tạo khi component khởi tạo. `onDestroy` giải phóng interval khi owner bị destroy. Khi dùng RxJS, `takeUntilDestroyed(this.destroyRef)` cho cùng ý tưởng:

```ts
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { interval } from 'rxjs';

// Trong constructor/component có destroyRef và ticks:
interval(1000).pipe(
  takeUntilDestroyed(this.destroyRef)
).subscribe(() => this.ticks.update(n => n + 1));
```

Khi rời component, `takeUntilDestroyed` kết thúc subscription đầu ra và dọn timer. Nếu nguồn là một pipeline bậc cao có HTTP con, hãy xem vị trí operator:

```ts
// DỄ SAI: nguồn ngoài complete nhưng inner có thể còn sống.
// Giả định đoạn này nằm trong component có queryEvents$, http, destroyRef.
const wrong$ = queryEvents$.pipe(
  takeUntilDestroyed(destroyRef),
  switchMap(query => http.get('/api/courses', {
    params: { q: query }
  }))
);

// ĐÚNG: dừng toàn bộ kết quả, kéo theo inner đang chạy.
const correct$ = queryEvents$.pipe(
  switchMap(query => http.get('/api/courses', {
    params: { q: query }
  })),
  takeUntilDestroyed(destroyRef)
);
```

Với `wrong$`, khi nguồn query hoàn tất do tín hiệu destroy, `switchMap` **có thể chờ inner hiện tại complete**; nó không mặc định unsubscribe inner chỉ vì outer complete. Với `correct$`, subscription kết quả bị dừng, làm teardown lan tới inner. Đây là lý do kiểm tra cả **vị trí operator** lẫn **owner của DestroyRef**.

## 7. `toSignal`: chuyển Observable thành Signal và xác định owner subscription

Angular `toSignal(observable$, options)` giúp template hoặc `computed` đọc **giá trị mới nhất** từ một Observable. Một điều quan trọng về vòng đời: `toSignal` **subscribe ngay khi được gọi**, không đợi template đọc Signal.

```ts
import { Component } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { interval, map } from 'rxjs';

@Component({
  selector: 'app-elapsed',
  standalone: true,
  template: `<p>{{ elapsed() }} giây</p>`
})
export class ElapsedComponent {
  // Khởi tạo trong injection context của component:
  readonly elapsed = toSignal(
    interval(1000).pipe(map(index => index + 1)),
    { initialValue: 0 }
  );
}
```

Theo mặc định, subscription do `toSignal` tạo sẽ được Angular dọn khi **injection context tạo ra `toSignal`** bị destroy. Vì vậy:

- `toSignal` trong component thường sống theo component.
- `toSignal` trong service **được provide tại component** thường sống theo instance owner của service/component.
- `toSignal` trong root service sống theo root injector, **không tự dừng khi một component đọc nó bị hủy**.

Nói cách khác, **nơi gọi `toSignal` quyết định owner subscription**, không phải template nào đang đọc Signal kết quả.

### Cẩn thận với việc gọi `toSignal` nhiều lần

```ts
const source$ = http.get<Course[]>('/api/courses');

const first = toSignal(source$, { initialValue: [] as Course[] });
const second = toSignal(source$, { initialValue: [] as Course[] });
// Hai lời gọi riêng tạo hai subscription vào HTTP cold.
```

Nên tạo một Signal ổn định ở field component/service rồi đọc nhiều lần từ template. Khi nhiều consumer cần chung một Observable, cân nhắc `shareReplay` hoặc nâng state lên một owner chung; chỉ sử dụng `toSignal` không tự hợp nhất những subscription khác nhau.

### `initialValue`, `requireSync` và `manualCleanup`

| Tùy chọn | Ý nghĩa | Lưu ý về vòng đời |
| --- | --- | --- |
| `initialValue` | Giá trị để đọc trước lần phát đầu | Thích hợp cho HTTP hoặc timer bất đồng bộ |
| `requireSync: true` | Yêu cầu nguồn phải phát **đồng bộ ngay khi subscribe** | Không dùng với HTTP thông thường; có thể gây lỗi runtime nếu nguồn không đáp ứng |
| `manualCleanup: true` | Không tự đăng ký teardown với `DestroyRef` | Chỉ chọn nếu bạn hiểu và tự bảo đảm thời gian tồn tại của subscription/nguồn hữu hạn |
| `injector` | Chỉ định injection context khi không có context hiện hành phù hợp | Owner là injector được truyền; không lấy lifespan của nơi đọc Signal để suy đoán |

Đừng nhầm `manualCleanup` của `toSignal` với một cách tự động hủy sau lần phát. Nếu nguồn vô hạn và không ai quản lý subscription, tài nguyên có thể vẫn hoạt động lâu hơn mong muốn.

## 8. `toObservable`: từ Signal sang luồng, nhưng không đồng nghĩa mỗi lần set là một event

`toObservable` dùng cơ chế theo dõi Signal để phát giá trị qua Observable. Nó hữu ích khi state Signal là đầu vào của pipeline RxJS như tìm kiếm:

```ts
import { Injectable, Injector, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toObservable } from '@angular/core/rxjs-interop';
import { distinctUntilChanged, switchMap } from 'rxjs';

interface Course {
  id: string;
  title: string;
}

@Injectable()
export class QueryObservableBridge {
  private readonly injector = inject(Injector);
  private readonly http = inject(HttpClient);

  readonly query = signal('');
  readonly query$ = toObservable(this.query, {
    injector: this.injector
  });

  readonly results$ = this.query$.pipe(
    distinctUntilChanged(),
    switchMap(query =>
      this.http.get<Course[]>('/api/courses', {
        params: { q: query }
      })
    )
  );
}
```

Mẫu trên khai báo đầy đủ một service adapter để làm rõ injection context. **Không phải mọi lần `query.set(...)` đều bắt buộc được phát riêng**: các thay đổi Signal liên tiếp có thể được gom trong giai đoạn ổn định của Angular; các lần phát sau lần đầu từ `toObservable` là bất đồng bộ theo cơ chế effect. Vì vậy, khi cần một luồng **command** phải xử lý từng sự kiện theo thứ tự, một `Subject` phát từ handler hoặc NgRx action thường rõ hơn việc coi Signal là hàng đợi event.

Ngược lại, khi `query` thực sự biểu diễn **trạng thái hiện tại**, việc pipeline chỉ nhìn thấy giá trị mới nhất sau khi ổn định có thể hoàn toàn đúng. Đây là khác biệt giữa **state** và **event**.

Vòng đời của cơ chế theo dõi bên trong `toObservable` gắn với **injection context đã dùng để tạo nó**; unsubscribe một subscriber của Observable không nên được hiểu là hủy Signal nguồn. Nếu tạo `toObservable` tại root service, nó có thể giữ tài nguyên theo root, ngay cả khi component tiêu thụ rời màn hình.

## 9. Ví dụ Angular hoàn chỉnh: một owner cho mỗi panel tìm kiếm

Tình huống thực hành: một trang có thể hiển thị **hai panel tìm khóa học độc lập**. Mỗi panel có ô query, trạng thái `idle/loading/empty/success/error` và HTTP riêng. Khi đóng panel A:

- A bị hủy và không còn làm việc ngầm.
- B tiếp tục hoạt động, giữ query và kết quả của chính nó.
- Mở một panel mới sẽ nhận state mới, không tự lấy query cũ từ A.
- Query mới của một panel hủy HTTP cũ **trong cùng panel**, không ảnh hưởng HTTP của panel khác.

Đây là yêu cầu về **owner**: mỗi panel sở hữu một store instance được provide trong component, thay vì dùng một root service giữ query cho mọi panel.

### 9.1. Store cấp component, kết hợp RxJS với `toSignal`

Giả định ứng dụng đã đăng ký `provideHttpClient()` và API `GET /api/courses?q=...` trả `Course[]`.

Tệp `course-panel.store.ts`:

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  Subject, catchError, distinctUntilChanged,
  map, of, startWith, switchMap, timer
} from 'rxjs';

export interface Course {
  id: string;
  title: string;
}

export type PanelState =
  | { status: 'idle'; query: string; courses: Course[] }
  | { status: 'loading'; query: string; courses: Course[] }
  | { status: 'empty'; query: string; courses: Course[] }
  | { status: 'success'; query: string; courses: Course[] }
  | {
      status: 'error';
      query: string;
      courses: Course[];
      message: string;
    };

export const initialPanelState: PanelState = {
  status: 'idle',
  query: '',
  courses: []
};

@Injectable()
export class CoursePanelStore {
  private readonly http = inject(HttpClient);
  private readonly queryCommands$ = new Subject<string>();

  // toSignal được tạo trong injection context của store instance.
  // Owner subscription là context nơi store được cung cấp.
  readonly state = toSignal(
    this.queryCommands$.pipe(
      map(raw => raw.trim()),
      distinctUntilChanged(),
      switchMap(query => {
        if (query.length < 2) {
          return of<PanelState>({
            status: 'idle',
            query,
            courses: []
          });
        }

        return timer(200).pipe(
          switchMap(() =>
            this.http.get<Course[]>('/api/courses', {
              params: { q: query }
            })
          ),
          map((courses): PanelState =>
            courses.length === 0
              ? { status: 'empty', query, courses: [] }
              : { status: 'success', query, courses }
          ),
          catchError(() => of<PanelState>({
            status: 'error',
            query,
            courses: [],
            message: 'Không thể tải khóa học.'
          })),
          startWith({
            status: 'loading',
            query,
            courses: []
          } as PanelState)
        );
      })
    ),
    { initialValue: initialPanelState }
  );

  search(raw: string): void {
    this.queryCommands$.next(raw);
  }
}
```

Điểm chính:

1. `queryCommands$` là luồng **event**; từng thao tác nhập được gửi vào một nơi duy nhất. `state` là một **Signal** để đọc trạng thái mới nhất.
2. `switchMap` ngoài xử lý cả query ngắn/rỗng, vì chúng vẫn cần **hủy request cũ**. Không lọc query ngắn ở phía trước `switchMap`.
3. `timer(200)` tạo khoảng trì hoãn trước khi subscribe HTTP. Khi query mới đến trước deadline, `switchMap` hủy timer cũ.
4. Với HTTP đã chạy, unsubscribe từ `switchMap` yêu cầu Angular abort request còn pending; kết quả cũ không cập nhật Signal mới.
5. `catchError` nằm **trong inner** để một request lỗi không làm kết thúc subscription tới `queryCommands$`. Một query mới sau lỗi vẫn được xử lý.
6. `toSignal` được gọi **một lần**, ở field của store; không tạo Signal mới mỗi lần template render.
7. `distinctUntilChanged` chỉ bỏ query giống hệt sau khi trim. Nếu sản phẩm cần “thử lại cùng query”, thêm **command refresh riêng** hoặc thay chính sách chống trùng; đừng giả định phát lại cùng chuỗi sẽ luôn gọi API.

### 9.2. Component sở hữu store bằng `providers`

Tệp `course-panel.component.ts`:

```ts
import { Component, inject } from '@angular/core';
import { CoursePanelStore } from './course-panel.store';

@Component({
  selector: 'app-course-panel',
  standalone: true,
  providers: [CoursePanelStore],
  template: `
    <section>
      <label>
        Tìm khóa học trong panel này
        <input type="search" (input)="onInput($event)" />
      </label>

      @if (state(); as current) {
        @switch (current.status) {
          @case ('idle') {
            <p>Nhập ít nhất hai ký tự.</p>
          }
          @case ('loading') {
            <p>Đang tìm "{{ current.query }}"...</p>
          }
          @case ('empty') {
            <p>Không có kết quả phù hợp.</p>
          }
          @case ('error') {
            <p role="alert">{{ current.message }}</p>
          }
          @case ('success') {
            <p>Tìm thấy {{ current.courses.length }} khóa học.</p>
          }
        }

        @for (course of current.courses; track course.id) {
          <p>{{ course.title }}</p>
        }
      }
    </section>
  `
})
export class CoursePanelComponent {
  private readonly store = inject(CoursePanelStore);
  readonly state = this.store.state;

  onInput(event: Event): void {
    if (event.target instanceof HTMLInputElement) {
      this.store.search(event.target.value);
    }
  }
}
```

**Vì sao không dùng `providedIn: 'root'` cho `CoursePanelStore`?** Nếu dùng root cho instance giữ query và kết quả như trên, hai panel có thể cùng đọc/ghi một luồng tìm kiếm. Gõ trong panel A sẽ làm panel B thay đổi, và đóng A không làm subscription trong root store dừng. `providers: [CoursePanelStore]` gắn một instance riêng với host panel, nên owner khớp với yêu cầu.

Các component con của panel có thể inject `CoursePanelStore` từ nhánh injector để chia sẻ state nội bộ **trong đúng panel**, không cần chuyển nguyên store lên root.

### 9.3. Dòng thời gian khi đóng/mở panel

```text
Tạo Panel A  -> tạo Store A -> Signal state A = idle
Tạo Panel B  -> tạo Store B -> Signal state B = idle

A nhập "angular" -> Store A: loading -> HTTP A
B nhập "rxjs"    -> Store B: loading -> HTTP B

Hủy Panel A:
  Angular destroy context A
  -> toSignal của Store A unsubscribe
  -> HTTP A pending được yêu cầu hủy
  -> Store B và HTTP B không bị ảnh hưởng

Tạo Panel C -> tạo Store C mới, state C = idle
```

Sơ đồ trên dùng **instance owner** chứ không dựa vào tên class: `Store A` và `Store B` đều cùng class `CoursePanelStore` nhưng là hai đối tượng độc lập vì được cung cấp ở hai host component khác nhau.

## 10. Kiểm thử owner và việc hủy của hai panel độc lập

### 10.1. Kiểm thử hai store riêng, destroy một bên không ảnh hưởng bên kia

Đoạn test này dùng `CoursePanelComponent` ở mục 9 cùng `HttpTestingController` và `fakeAsync` để kiểm chứng ranh giới owner thực tế.

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { fakeAsync, TestBed, tick } from '@angular/core/testing';
import { CoursePanelComponent } from './course-panel.component';

it('mỗi panel có store riêng; hủy A không hủy B', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [CoursePanelComponent],
    providers: [provideHttpClient(), provideHttpClientTesting()]
  });

  const http = TestBed.inject(HttpTestingController);
  const panelA = TestBed.createComponent(CoursePanelComponent);
  const panelB = TestBed.createComponent(CoursePanelComponent);
  panelA.detectChanges();
  panelB.detectChanges();

  expect(panelA.componentInstance.state().status).toBe('idle');
  expect(panelB.componentInstance.state().status).toBe('idle');

  const inputA = panelA.nativeElement.querySelector('input')
    as HTMLInputElement;
  inputA.value = 'angular';
  inputA.dispatchEvent(new Event('input', { bubbles: true }));

  // B chưa có hành động nào nên vẫn idle.
  expect(panelB.componentInstance.state().status).toBe('idle');
  tick(200);
  const requestA = http.expectOne(req =>
    req.url === '/api/courses' && req.params.get('q') === 'angular'
  );

  const inputB = panelB.nativeElement.querySelector('input')
    as HTMLInputElement;
  inputB.value = 'rxjs';
  inputB.dispatchEvent(new Event('input', { bubbles: true }));
  tick(200);
  const requestB = http.expectOne(req =>
    req.url === '/api/courses' && req.params.get('q') === 'rxjs'
  );

  panelA.destroy();
  expect(requestA.cancelled).toBeTrue();
  expect(requestB.cancelled).toBeFalse();

  requestB.flush([{ id: 'c2', title: 'Lập trình RxJS' }]);
  expect(panelB.componentInstance.state().status).toBe('success');
  expect(panelB.componentInstance.state().courses[0].id).toBe('c2');

  panelB.destroy();
  http.verify({ ignoreCancelled: true });
}));
```

Test có hai subscription `toSignal` được tạo ở **hai store instance**. Vì vậy nó có chủ đích tạo hai HTTP khác query. Đây **không phải HTTP trùng do subscribe sai**; đó là hai panel độc lập. Điều phải kiểm chứng là teardown đúng phạm vi: dọn A không ảnh hưởng B.

### 10.2. Tạo lại component phải nhận state ban đầu

```ts
it('panel mới không tái sử dụng query của panel đã destroy', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [CoursePanelComponent],
    providers: [provideHttpClient(), provideHttpClientTesting()]
  });
  const http = TestBed.inject(HttpTestingController);

  const first = TestBed.createComponent(CoursePanelComponent);
  first.detectChanges();
  const input = first.nativeElement.querySelector('input')
    as HTMLInputElement;
  input.value = 'angular';
  input.dispatchEvent(new Event('input', { bubbles: true }));
  expect(first.componentInstance.state().query).toBe('angular');
  // Chưa hết 200 ms nên HTTP chưa được khởi động.
  first.destroy();

  const second = TestBed.createComponent(CoursePanelComponent);
  second.detectChanges();
  expect(second.componentInstance.state()).toEqual({
    status: 'idle',
    query: '',
    courses: []
  });
  tick(200);
  http.expectNone('/api/courses');

  second.destroy();
  http.verify();
}));
```

Kỳ vọng của test không dựa vào việc ứng dụng tự “xóa mọi Signal” lúc destroy. Nó chứng minh **một component mới được tạo sẽ nhận một store instance mới** theo quy định `providers`, còn timer cũ đã được unsubscribe trước khi gửi HTTP.

### 10.3. Kiểm thử `DestroyRef` khác với việc Signal bị “xóa”

Một thử nghiệm hữu ích để hiểu bản chất:

```ts
import { Component, DestroyRef, Injectable, inject, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

@Injectable()
class ResourceOwner {
  private readonly destroyedState = signal(false);
  readonly destroyed = this.destroyedState.asReadonly();

  constructor() {
    inject(DestroyRef).onDestroy(() => {
      this.destroyedState.set(true);
    });
  }
}

@Component({
  standalone: true,
  providers: [ResourceOwner],
  template: ''
})
class OwnerHost {
  readonly owner = inject(ResourceOwner);
}

it('destroy context gọi cleanup, Signal còn đọc được nếu vẫn giữ reference', () => {
  TestBed.configureTestingModule({
    imports: [OwnerHost]
  });
  const fixture = TestBed.createComponent(OwnerHost);
  const serviceRef = fixture.componentInstance.owner;
  expect(serviceRef.destroyed()).toBeFalse();

  fixture.destroy();
  expect(serviceRef.destroyed()).toBeTrue();
});
```

Test **cố ý giữ `serviceRef` sau khi fixture bị destroy**. `DestroyRef.onDestroy` đã chạy, nhưng đối tượng Signal vẫn có thể được đọc vì test còn giữ tham chiếu. Do đó “destroy context” và “Signal biến mất khỏi bộ nhớ ngay lập tức” không phải cùng một khẳng định.

## 11. Khi nào state nên được nâng lên feature/root hoặc NgRx?

Đặt toàn bộ state vào component cũng có thể sai nếu nhiều màn hình cần cùng nguồn sự thật. Quyết định dựa trên **đơn vị chia sẻ** và **thời điểm reset**:

| Tình huống | Owner hợp lý | Vì sao |
| --- | --- | --- |
| Checkbox mở rộng của một bảng | Component | Tự reset khi bảng được tạo lại |
| Hai child component trong cùng wizard | Service provide tại wizard host | Chia sẻ trong wizard, cô lập với wizard khác |
| Bộ lọc của một route cần giữ khi chuyển child route | Feature owner hoặc store thích hợp | Vòng đời dài hơn child component |
| Chủ đề giao diện toàn ứng dụng | Root service | Dùng chung lâu dài; không gắn một trang |
| Danh sách nghiệp vụ nhiều route cùng cập nhật | Feature/global store, có thể NgRx | Nhiều owner đọc/dispatch, cần điều phối nhất quán |
| Dữ liệu phiên người dùng | Auth/session store có reset rõ khi logout | Tránh dữ liệu phiên cũ sống sang phiên mới |

### NgRx Store và Signals

NgRx quản lý state qua **action**, **reducer**, **selector** và **Effects**. Một số phiên bản NgRx hỗ trợ đọc selector trực tiếp dưới dạng Signal. Ví dụ với một selector đã định nghĩa trong feature:

```ts
import { Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { selectCourses } from './courses.selectors';

@Component({
  selector: 'app-courses-summary',
  standalone: true,
  template: `<p>Có {{ courses().length }} khóa học.</p>`
})
export class CoursesSummaryComponent {
  private readonly store = inject(Store);
  readonly courses = this.store.selectSignal(selectCourses);
}
```

`selectCourses` là selector từ feature đã được cấu hình; đoạn ví dụ giả định store hiện có state cần đọc. **Việc template đọc `courses()` không tự dispatch action hay gọi HTTP.** Request được tổ chức ở Effects và được kích hoạt bởi action phù hợp; reducer xử lý state đồng bộ.

Nếu một feature dùng NgRx SignalStore, nguyên tắc owner vẫn không đổi: **instance được provide ở đâu thì state/tài nguyên gắn với instance đó phải tuân theo ranh giới ấy**. Hãy phân biệt store dùng chung root và store được cung cấp tại component/feature. Không cần đưa mọi Signal nhỏ vào Store toàn cục chỉ vì dự án đã có NgRx.

### State toàn cục phải có chính sách reset

Một root store giữ state lâu hơn màn hình. Vì vậy, khi logout/chuyển tenant/đổi tài khoản:

1. Xác định dữ liệu nào là riêng theo phiên/tenant.
2. Gửi command hoặc action reset/hủy tác vụ còn chạy.
3. Xóa cache và dữ liệu không còn hợp lệ ở đúng owner.
4. Không để subscriber mới nhận lại kết quả của tài khoản cũ qua `shareReplay` hoặc Signal trong root service.

**Nâng owner lên root để “khỏi mất dữ liệu” phải đi kèm ranh giới bảo mật, tính mới và invalidation.** Thời gian tồn tại dài không phải lúc nào cũng là lợi ích.

## 12. Các lỗi thiết kế phổ biến

| Dấu hiệu | Căn nguyên về owner/vòng đời | Cách điều chỉnh |
| --- | --- | --- |
| Hai panel tìm kiếm ảnh hưởng nhau | Cùng inject một root service giữ query | Provide state service ở từng panel hoặc tách state theo khóa |
| Quay lại route vẫn thấy dữ liệu form cũ | State nằm ở root/route injector lâu hơn mong đợi | Đưa xuống component hoặc reset theo sự kiện điều hướng |
| Rời component nhưng HTTP vẫn tiếp tục | Subscription/effect được tạo tại owner dài hạn, hoặc thiếu teardown | Tạo tại context phù hợp, dùng `toSignal`/`takeUntilDestroyed` |
| Gọi `toSignal` trong một hàm được gọi nhiều lần | Mỗi lời gọi subscribe mới, có thể trùng HTTP | Tạo một Signal field và tái sử dụng |
| Nghe Signal từ root mà nghĩ view destroy sẽ dừng nguồn | Owner `toSignal` là root chứ không phải view | Định nghĩa lại owner hoặc cơ chế start/stop theo người tiêu thụ |
| `computed` gọi HTTP hoặc ghi Signal khác | Trộn phép tính dẫn xuất với side effect, dễ tính lại | `computed` chỉ làm phép tính thuần; command/effect xử lý side effect |
| `effect` không có cleanup cho timer/listener | Tài nguyên của lần chạy cũ có thể tiếp tục | Dùng `onCleanup`/`DestroyRef` |
| Coi `asReadonly` là deep immutable | Consumer vẫn có thể đột biến object bên trong | Dùng readonly types, cập nhật bất biến |
| Dùng `toObservable` như event queue của mọi `set` | Thay đổi liên tiếp có thể bị gom khi Signal ổn định | Dùng `Subject`/action cho event cần giữ từng lần |
| Đặt `takeUntilDestroyed` trước `switchMap` | Inner HTTP có thể chưa bị hủy khi outer complete | Đặt sau toán tử làm phẳng để dừng toàn chuỗi |
| Service cấp root giữ dữ liệu user A sau logout | Owner quá rộng, thiếu reset/cache invalidation | Xóa state theo phiên và hủy task đang chạy |
| Dùng `manualCleanup` mà không sở hữu teardown | Effect/subscription có thể sống lâu ngoài ý muốn | Giữ và hủy `EffectRef` hoặc để Angular auto cleanup |
| Coi state Signal tự động complete khi component destroy | Signal là giá trị, không phải Observable có complete | Tách vòng đời dữ liệu với vòng đời tài nguyên |
| Root service bị tạo lại bất ngờ | Có provider override ở component/route hoặc injector khác | Kiểm tra sơ đồ DI và provider scope |

## 13. Bài tập tự luyện

### Bài 1 — Chọn owner đúng

Hãy chọn component field, component-scoped service, feature/root store cho từng state: (a) mở rộng panel lọc; (b) dữ liệu wizard dùng ở ba component con; (c) theme toàn ứng dụng; (d) khóa học dùng chung nhiều route; (e) bản nháp tạo đơn phải xóa khi đóng màn hình. Nêu thời điểm reset cho mỗi trường hợp.

### Bài 2 — Hai panel có bị ảnh hưởng nhau?

Cho:

```ts
@Injectable({ providedIn: 'root' })
class SearchStore {
  readonly query = signal('');
}

@Component({
  selector: 'app-panel',
  template: `<p>{{ store.query() }}</p>`
})
class Panel {
  readonly store = inject(SearchStore);
}
```

Giả sử hai instance `Panel` cùng dùng một root injector. Nếu panel A gọi `store.query.set('angular')`, panel B thấy gì? Sửa thiết kế để mỗi panel có query riêng, và không để child component sửa Signal tự do.

### Bài 3 — Phân biệt destruction của Signal và cleanup của effect

Một component tạo `signal(0)` và `effect` có `setInterval`. Khi component bị destroy, Angular tự dừng effect không? Điều gì xảy ra với interval nếu thiếu `onCleanup`? Nếu một test vẫn giữ tham chiếu tới Signal, nó có còn đọc được giá trị cũ không?

### Bài 4 — `toSignal` đặt ở đâu?

Một root service tạo:

```ts
readonly count = toSignal(interval(1000), { initialValue: 0 });
```

Component A đọc `count()` rồi bị destroy. Timer có tự dừng khi A bị destroy không? Nếu muốn timer chỉ chạy khi A còn sống, bạn có thể chuyển `toSignal` và owner sang đâu?

### Bài 5 — Toán tử teardown

Cho `query$` là nguồn event và `http.get(...)` là Observable con. Khi component destroy giữa một HTTP chưa xong, hãy so sánh hai pipeline:

```ts
query$.pipe(
  takeUntilDestroyed(destroyRef),
  switchMap(query => http.get('/api/courses', { params: { q: query } }))
);

query$.pipe(
  switchMap(query => http.get('/api/courses', { params: { q: query } })),
  takeUntilDestroyed(destroyRef)
);
```

Pipeline nào bảo đảm unsubscribe cả inner HTTP? Dùng `HttpTestingController` kiểm tra `cancelled` như thế nào?

### Bài 6 — Signals là state hay event?

Nếu cùng một lượt xử lý gọi `query.set('a')`, `query.set('ab')` rồi `query.set('abc')`, có nên giả định `toObservable(query)` phát đúng ba giá trị theo thứ tự ở ba lần chạy effect riêng? Nếu hệ thống cần ghi audit **cả ba command**, nên dùng kiểu nguồn nào?

### Bài 7 — Kiểm thử phạm vi

Viết test tạo hai `CoursePanelComponent`, lần lượt gửi query khác nhau, xác minh hai HTTP độc lập. Destroy A khi cả hai pending và khẳng định chỉ request A bị cancelled. Sau đó tạo C mới, chứng minh `state C` vẫn là `idle`.

### Đáp án và gợi ý tự đối chiếu

1. (a) Component; (b) component-scoped service tại wizard host; (c) root preference service; (d) feature/global store có chính sách cache; (e) component-scoped state hoặc reset tường minh khi đóng. Không có một scope hợp lý cho mọi tình huống.
2. Panel B cũng thấy `angular` vì cả hai inject cùng instance root service. Provide `SearchStore` trong `providers` của panel, giữ writable private và đưa ra `asReadonly()` cùng phương thức `setQuery`.
3. Angular dọn effect gắn component context. Nếu interval được tạo mà không có cleanup, interval **không tự được dọn chỉ vì effect bị destroy**; nó vẫn có thể giữ callback/tham chiếu. Signal vẫn đọc được nếu test cố ý giữ reference.
4. Không; owner subscription nằm ở root service. Chuyển `toSignal` sang component hoặc store có provider tại component, hoặc dùng một cơ chế active/inactive rõ ràng nếu phải giữ service root.
5. Pipeline thứ hai đặt `takeUntilDestroyed` **sau `switchMap`**, nên teardown lan đến HTTP con. Test tạo request pending, destroy fixture rồi assert `request.cancelled === true` và `verify({ ignoreCancelled: true })`.
6. Không, việc ổn định Signal có thể gom những thay đổi liên tiếp. Dùng `Subject` hoặc NgRx action/command stream nếu mọi event đều phải được xử lý và ghi nhận.
7. Kiểm thử tương tự mục 10.1; panel C được tạo mới với store riêng và trả `initialPanelState`, không tái sử dụng query A hay B.

## 14. Ghi nhớ

**Owner của Signal là quyết định về phạm vi và trách nhiệm, không phải một thuộc tính tự dọn của `signal()`.** Một component, một service instance cấp component hay một root store có thể giữ Signal với vòng đời khác nhau; người thiết kế phải chọn phạm vi nhỏ nhất đủ chia sẻ và quy định lúc reset. `asReadonly` cùng API command giúp kiểm soát quyền sửa state, `computed` biểu diễn dẫn xuất thuần, còn `effect`/`toSignal` và subscription RxJS cần owner và teardown rõ ràng.

Khi có vấn đề dữ liệu cũ, component tương tác lẫn nhau hoặc request vẫn chạy sau khi rời màn hình, hãy hỏi theo thứ tự: **Ai tạo state? Ai giữ tham chiếu? Ai tạo subscription/effect? Owner đó bị destroy khi nào? Có cơ chế reset/hủy khi đổi tài khoản hay rời tác vụ không?** Chỉ sau khi trả lời những câu hỏi này mới nên thay operator hoặc thêm cache.

## Tài liệu tham khảo

- [Angular — Signals](https://angular.dev/guide/signals): `signal`, `computed`, `effect`, cập nhật state và cleanup.
- [Angular — Dependency injection](https://angular.dev/guide/di): injector và cách xác định service instance.
- [Angular — Hierarchical dependency injection](https://angular.dev/guide/di/hierarchical-dependency-injection): phạm vi component, environment injector và service.
- [Angular — DestroyRef](https://angular.dev/api/core/DestroyRef): callback teardown theo context.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal`, `toObservable` và `takeUntilDestroyed`.
- [Angular — HTTP requests](https://angular.dev/guide/http/making-requests): HTTP Observable cold và hủy request.
- [Angular — HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController` và `cancelled`.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap): hủy công việc cũ khi event mới đến.
- [RxJS — Marble testing](https://rxjs.dev/guide/testing/marble-testing): kiểm tra thời gian và subscription.
- [NgRx — Store](https://ngrx.io/guide/store): state, selectors, actions và reducer.
- [NgRx — Effects](https://ngrx.io/guide/effects): điều phối I/O và kết quả bất đồng bộ.

