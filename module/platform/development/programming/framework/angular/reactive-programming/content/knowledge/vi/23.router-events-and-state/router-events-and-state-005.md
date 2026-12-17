# Theo dõi router event theo đúng vòng đời consumer

Trong Angular, `Router.events` cung cấp một luồng Observable mô tả quá trình điều hướng: bắt đầu, kiểm tra guard, tải dữ liệu route, kích hoạt component, điều hướng thành công, bị hủy hoặc lỗi. Đây là một **luồng sự kiện dài hạn của Router**, chứ không phải một HTTP request tự hoàn tất sau khi có kết quả. Một màn hình tự `subscribe()` rồi không hủy subscription có thể tiếp tục phản ứng với những lần điều hướng **sau khi màn hình đã biến mất**.

Lỗi này đôi khi chỉ biểu hiện như hai dòng log giống nhau. Trong ứng dụng thực tế, hậu quả lớn hơn: spinner hiển thị sai, analytics đếm hai lần, component cũ ghi vào state mới, một subscription cũ giữ tham chiếu tới dữ liệu màn hình, hoặc một request gắn với route không được hủy đúng lúc.

Bài học thuộc chương **Router và sự kiện** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy công việc lỗi thời và kiểm thử các chuyển trạng thái.

Trọng tâm là câu hỏi: **“Ai tiêu thụ Router event, consumer này tồn tại tới khi nào, và khi nó biến mất thì subscription nào phải dừng?”** Từ câu trả lời đó, ta chọn `AsyncPipe`, `takeUntilDestroyed`, `toSignal` hoặc một service có phạm vi sở hữu phù hợp.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `Router.events` với `Router.url`, `ActivatedRoute.paramMap`, `queryParamMap` và snapshot của route.
2. Nhận diện các event thường dùng: `NavigationStart`, `NavigationEnd`, `NavigationCancel`, `NavigationError`, `NavigationSkipped`.
3. Chọn đúng thời điểm cập nhật state: dùng `NavigationEnd.urlAfterRedirects` cho URL đã hoàn tất, không coi `NavigationStart.url` là đích cuối cùng.
4. Dùng `takeUntilDestroyed(DestroyRef)` để giới hạn subscription ở component, directive hoặc service đúng owner.
5. Giải thích vì sao root service có thể sống lâu hơn hàng chục component, và vì sao unsubscribe một consumer không hủy Router toàn cục.
6. Tạo state điều hướng có kiểu và dùng **navigation ID** để không cho terminal event của lượt cũ ghi đè lượt mới.
7. Sử dụng `AsyncPipe` hoặc `toSignal` thay cho subscription thủ công khi chỉ cần cung cấp state cho template.
8. Phân biệt event điều hướng toàn ứng dụng với tham số của route hiện hành; dùng `switchMap` để hủy HTTP khi route param thay đổi.
9. Viết unit test đo trực tiếp subscription/teardown và integration test xác nhận phản ứng khi route thay tham số.
10. Tránh nhầm `NavigationEnd` với việc request HTTP đã xong, hoặc `unsubscribe` với hủy công việc trên server.

## 1. Router event là luồng gì?

Trong Angular Router, `router.events` là một Observable phát các đối tượng sự kiện theo tiến trình điều hướng. Ta có thể đăng ký:

~~~ts
import {
  Router,
  NavigationEnd,
} from '@angular/router';
import { filter } from 'rxjs';

// Trong lớp Angular có Router được inject:
const successfulNavigations$ = router.events.pipe(
  filter((event): event is NavigationEnd =>
    event instanceof NavigationEnd,
  ),
);
~~~

Đây không phải một function trả lại “route mới nhất”, cũng không phải một Promise hoàn thành sau navigation đầu tiên. Một subscription có thể nghe **nhiều lượt điều hướng** cho tới khi chính consumer unsubscribe hoặc owner kết thúc.

### 1.1. Các event quan trọng

| Event | Thời điểm/ý nghĩa | Dùng cho việc gì? |
| --- | --- | --- |
| `NavigationStart` | Bắt đầu xử lý một lượt điều hướng | Theo dõi công việc đang chuyển route |
| `RoutesRecognized` | Router đã nhận diện cấu hình route phù hợp | Phân tích route nhận diện, nếu thực sự cần |
| `GuardsCheckStart`, `GuardsCheckEnd` | Giai đoạn kiểm tra guard | Chẩn đoán hoặc đo từng giai đoạn |
| `ResolveStart`, `ResolveEnd` | Giai đoạn resolver | Chẩn đoán thời gian resolve |
| `ActivationStart`, `ActivationEnd` | Giai đoạn kích hoạt route | Theo dõi activation khi có nhu cầu cụ thể |
| `NavigationEnd` | Lượt điều hướng thành công | Ghi nhận URL thành công, analytics điều hướng |
| `NavigationCancel` | Lượt điều hướng bị hủy | Kết thúc trạng thái loading của lượt đó; không coi là thành công |
| `NavigationError` | Lượt điều hướng gặp lỗi | Hiển thị/log lỗi có kiểm soát, giải phóng trạng thái đang chờ |
| `NavigationSkipped` | Một yêu cầu điều hướng được bỏ qua | Không giả định có `NavigationEnd` cho mọi yêu cầu |
| `Scroll` | Sự kiện liên quan vị trí cuộn | Hành vi scroll, không thay thế terminal navigation event |

Các event trên phục vụ các mục đích khác nhau. Một màn hình chỉ cần URL đã thành công thường nên **lọc `NavigationEnd`**, thay vì nhận mọi event rồi tự đoán ý nghĩa của chúng.

### 1.2. Những thứ thường bị nhầm với nhau

~~~text
Router.events:
  Có chuyện gì xảy ra trong quá trình điều hướng?

Router.url:
  URL hiện hành mà Router đang quản lý là gì?

ActivatedRoute.paramMap:
  Tham số đường dẫn của route được inject hiện hành là gì?

ActivatedRoute.queryParamMap:
  Query parameters quan sát được trong route hiện hành là gì?

ActivatedRoute.snapshot:
  Snapshot tại một thời điểm của route đang được inject.
~~~

Nếu component chỉ cần ID sản phẩm từ `/products/:id`, việc subscribe tất cả `Router.events` rồi tự parse URL thường là **phức tạp hơn mức cần thiết**. `ActivatedRoute.paramMap` hoặc một Signal tạo từ nó có ý nghĩa trực tiếp hơn.

## 2. Mỗi navigation có vòng đời và kết quả riêng

Một lượt thành công đơn giản:

~~~text
NavigationStart(id=11, url="/products/42")
       |
       v
RoutesRecognized / Guards / Resolve / Activation ...
       |
       v
NavigationEnd(
  id=11,
  url="/products/42",
  urlAfterRedirects="/products/42?mode=summary"
)
~~~

Một lượt bị guard từ chối có thể kết thúc bằng:

~~~text
NavigationStart(id=12, url="/admin")
       |
       v
GuardsCheck...
       |
       v
NavigationCancel(id=12, reason=...)
~~~

Và một lượt gặp lỗi có thể kết thúc bằng `NavigationError` thay cho `NavigationEnd`. Yêu cầu điều hướng bị bỏ qua có thể phát `NavigationSkipped`; không nên giả định **mỗi lần gọi `navigateByUrl()` chắc chắn có cặp Start/End**.

### 2.1. Sự khác nhau giữa URL bắt đầu và URL sau redirect

~~~ts
router.events.pipe(
  filter((event): event is NavigationEnd =>
    event instanceof NavigationEnd,
  ),
).subscribe(event => {
  console.log(event.url);
  console.log(event.urlAfterRedirects);
});
~~~

- `url` phản ánh URL liên quan yêu cầu điều hướng ban đầu.
- `urlAfterRedirects` là URL cuối sau khi áp dụng redirect cho lượt **đã thành công**.
- `router.url` giúp đọc URL hiện tại khi consumer được tạo, kể cả nếu nó **đã bỏ lỡ** những `NavigationEnd` trước đó.

Nếu cần lưu URL đã điều hướng thành công, `NavigationEnd.urlAfterRedirects` thường là lựa chọn thích hợp hơn `NavigationStart.url`.

### 2.2. Navigation ID để nhận diện lượt

Mỗi event điều hướng quan trọng mang `id` cho phép liên hệ những event thuộc cùng một lượt. Nếu đang chờ kết quả của lượt 15 mà thấy terminal event có ID 14, không nên vô điều kiện tắt loading của lượt 15.

Trong điều hướng Router bình thường, nhiều trường hợp navigation cũ bị hủy trước khi navigation mới tiếp tục. Dù vậy, state machine **gắn với ID** vẫn giúp test dễ hiểu, tránh bug khi phối hợp event với công việc bất đồng bộ hoặc adapter.

### 2.3. Không hiểu `NavigationEnd` là “mọi thứ của trang đã xong”

`NavigationEnd` xác nhận lượt điều hướng của Router thành công. Component đích **có thể còn gửi HTTP riêng**, tải ảnh hoặc thực hiện tác vụ bất đồng bộ sau navigation.

Nếu spinner hiển thị “đang tải dữ liệu sản phẩm” thì phải dựa vào **HTTP/resource state của sản phẩm**, không tự tắt chỉ vì Router phát `NavigationEnd`.

## 3. Vì sao Router.events cần quản lý subscription?

`Router.events` là luồng chung của Router và thường tồn tại cùng ứng dụng. Một subscription được tạo bởi component có thể tiếp tục nhận event **sau khi component bị destroy** nếu không dọn đúng cách.

Ví dụ dễ sai:

~~~ts
import {
  Component,
  inject,
} from '@angular/core';
import {
  Router,
  NavigationEnd,
} from '@angular/router';

@Component({
  selector: 'app-product-page',
  standalone: true,
  template: `<p>Chi tiết sản phẩm</p>`,
})
export class ProductPageComponent {
  private readonly router = inject(Router);

  ngOnInit(): void {
    // Anti-pattern: không có cleanup theo component.
    this.router.events.subscribe(event => {
      if (event instanceof NavigationEnd) {
        console.log('Trang sản phẩm nhận:', event.urlAfterRedirects);
      }
    });
  }
}
~~~

Nếu component bị tạo và hủy nhiều lần, mỗi instance có thể để lại listener. Khi user điều hướng tiếp, **listener của instance cũ vẫn chạy**.

### 3.1. Hậu quả không chỉ là memory leak

| Hiện tượng | Nguyên nhân lifecycle có thể gặp |
| --- | --- |
| Một navigation in log 3 lần | Nhiều subscription cũ chưa dọn |
| Analytics ghi nhiều pageview | Mỗi trang từng mở tạo thêm subscriber |
| Spinner của trang trước thay đổi | Callback của component cũ còn sống |
| Request đích cũ bắt đầu sau khi rời trang | Router event callback cũ vẫn gọi API |
| Test không ổn định theo thứ tự chạy | Subscription của fixture trước chưa cleanup |
| Đóng/mở dialog nhiều lần gây tăng CPU | Mỗi dialog tạo listener mới |

**Nguyên tắc:** subscription được tạo vì một component nên thường dừng khi **chính component đó** bị destroy. Đừng giao nó cho root injector nếu nhu cầu chỉ thuộc một màn hình.

## 4. `takeUntilDestroyed`: cleanup theo DestroyRef

Angular cung cấp `takeUntilDestroyed` trong `@angular/core/rxjs-interop`. Đây là cách phù hợp để giới hạn **subscription thủ công** theo vòng đời một owner Angular.

### 4.1. Component nghe NavigationEnd

~~~ts
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  inject,
  signal,
} from '@angular/core';
import {
  NavigationEnd,
  Router,
} from '@angular/router';
import {
  takeUntilDestroyed,
} from '@angular/core/rxjs-interop';
import { filter } from 'rxjs';

@Component({
  selector: 'app-route-indicator',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p aria-live="polite">
      URL hiện hành: {{ currentUrl() }}
    </p>
  `,
})
export class RouteIndicatorComponent {
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);

  readonly currentUrl = signal(this.router.url);

  constructor() {
    this.router.events.pipe(
      filter((event): event is NavigationEnd =>
        event instanceof NavigationEnd,
      ),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(event => {
      this.currentUrl.set(event.urlAfterRedirects);
    });
  }
}
~~~

Giải thích từng bước:

1. `Router` và `DestroyRef` được inject trong **component context**.
2. `currentUrl` khởi tạo bằng `router.url` để màn hình có dữ liệu ngay cả khi không nghe được navigation đã hoàn tất trước lúc component được tạo.
3. `filter` chỉ cho `NavigationEnd` đi tiếp.
4. `takeUntilDestroyed(this.destroyRef)` kết thúc subscription khi component bị destroy.
5. Callback cập nhật **Signal hiện tại**, template `OnPush` đọc `currentUrl()` và phản ánh thay đổi.

Không cần thêm `ngOnDestroy` chỉ để gọi `unsubscribe` cho subscription đã được quản lý như trên.

### 4.2. Khi nào phải truyền DestroyRef tường minh?

Trong **constructor/field initializer** thuộc injection context, có thể dùng `takeUntilDestroyed()` không truyền tham số. Nhưng nếu gọi operator trong `ngOnInit`, method xử lý sự kiện hoặc hàm callback không còn injection context chủ động, hãy truyền `DestroyRef` đã inject:

~~~ts
private readonly destroyRef = inject(DestroyRef);

ngOnInit(): void {
  this.router.events.pipe(
    takeUntilDestroyed(this.destroyRef),
  ).subscribe(...);
}
~~~

Đừng mặc định `inject(DestroyRef)` hoặc `takeUntilDestroyed()` không đối số sẽ hoạt động ở **bất kỳ function bất đồng bộ nào**. Injection context là ranh giới cụ thể của Angular, không phải biến toàn cục có thể dùng mọi nơi.

### 4.3. Đặt operator sau higher-order operator khi có công việc inner

~~~ts
this.router.events.pipe(
  filter((event): event is NavigationEnd =>
    event instanceof NavigationEnd,
  ),
  switchMap(event => this.api.loadSummary(event.urlAfterRedirects)),
  takeUntilDestroyed(this.destroyRef),
).subscribe(summary => {
  this.summary.set(summary);
});
~~~

`takeUntilDestroyed` đặt **sau `switchMap`** để khi owner destroy, **cả outer Router.events và HTTP inner đang chạy** được unsubscribe.

Nếu đặt `takeUntilDestroyed` **trước `switchMap`**, outer stream có thể complete khi owner destroy nhưng inner chưa hoàn tất vẫn có thể tiếp tục tới lúc nó complete. Đây là lỗi đặt operator dễ bị bỏ sót trong pipeline có higher-order Observable.

### 4.4. takeUntilDestroyed không thay thế switchMap

Hai việc khác nhau:

- **`switchMap`** hủy HTTP A khi event B mới tới trong lúc component vẫn sống.
- **`takeUntilDestroyed`** hủy **cả pipeline** khi component bị destroy.

Một pipeline đúng với HTTP latest-only thường cần **cả hai trách nhiệm**. Nếu chỉ dùng `takeUntilDestroyed` mà vẫn subscribe HTTP độc lập bên trong callback `NavigationEnd`, công việc inner ấy không tự được ràng buộc đúng theo outer pipeline.

## 5. Vòng đời consumer không đồng nhất với vòng đời Router

Một ứng dụng có nhiều kiểu consumer:

| Consumer | Vòng đời chủ yếu | Nên đặt listener ở đâu? |
| --- | --- | --- |
| Component chỉ có trên một route | Từ khi component tạo đến khi bị destroy | Trong component, có cleanup theo `DestroyRef` |
| Directive theo một phần tử | Từ khi directive tạo đến khi phần tử bị tháo | Trong directive, dọn theo `DestroyRef` |
| Component shell/header tồn tại xuyên các route | Theo shell component | Trong shell hoặc service mà shell sở hữu |
| Feature service cung cấp tại component/route | Theo provider injector thực tế | Trong service, dọn theo owner đó |
| Root service `providedIn:'root'` | Thường tới khi root injector bị destroy | Chỉ dành cho chức năng toàn ứng dụng |
| `AsyncPipe` trong view | Theo pipe/view | Không cần `subscribe()` thủ công |
| `toSignal(router.events...)` trong component | Theo injection context của component | Tự quản lý subscription theo owner mặc định |

**Không kết luận “còn listener sau khi rời một trang” là leak** nếu listener ấy được thiết kế thuộc **root service dùng toàn ứng dụng**. Leak là khi tài nguyên tồn tại **dài hơn owner được định nghĩa**, hoặc khi các listener tích lũy ngoài chủ đích.

### 5.1. Component bị tái sử dụng thì sao?

Angular Router có thể **tái sử dụng component instance** khi điều hướng giữa những URL khớp cùng route config, ví dụ `/products/42` → `/products/43`. Khi đó:

- Component có thể **không bị destroy**.
- `takeUntilDestroyed` **không unsubscribe** vì owner vẫn đang tồn tại.
- `ActivatedRoute.paramMap` có thể phát ID mới để component tải dữ liệu tương ứng.

Đây là hành vi đúng. Nếu mong mỗi lần ID đổi phải hủy HTTP cũ, hãy điều phối theo **paramMap + switchMap**, không chỉ trông chờ component destroy.

### 5.2. RouteReuseStrategy và detach

Một route được giữ lại bởi chiến lược reuse tùy biến có thể không bị destroy ngay khi điều hướng đi. Nếu component được detach/cached, `DestroyRef` có thể chưa phát cleanup.

Nếu chức năng phải **dừng công việc ngay khi không còn active**, hãy có quy tắc **activation/visibility** riêng hoặc cấu hình reuse/lifecycle thích hợp. Không đồng nhất “không đang nhìn thấy” với “đã destroy”.

## 6. Dùng AsyncPipe khi chỉ cần render trạng thái

Nếu consumer chỉ muốn **hiển thị URL hiện tại**, không nhất thiết phải subscribe thủ công rồi copy vào một WritableSignal.

~~~ts
import { AsyncPipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import {
  NavigationEnd,
  Router,
} from '@angular/router';
import {
  defer,
  distinctUntilChanged,
  filter,
  map,
  startWith,
} from 'rxjs';

@Component({
  selector: 'app-route-label',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (url$ | async; as url) {
      <p>Đang xem: {{ url }}</p>
    }
  `,
})
export class RouteLabelComponent {
  private readonly router = inject(Router);

  readonly url$ = defer(() =>
    this.router.events.pipe(
      filter((event): event is NavigationEnd =>
        event instanceof NavigationEnd,
      ),
      map(event => event.urlAfterRedirects),
      startWith(this.router.url),
      distinctUntilChanged(),
    ),
  );
}
~~~

`AsyncPipe` subscribe khi pipe hoạt động trong view, tự unsubscribe khi view bị destroy hoặc reference Observable thay đổi.

### 6.1. Tại sao dùng defer?

`defer` cho phép đọc `this.router.url` **ở thời điểm có subscriber**, không chụp một URL cũ quá sớm khi component tạo property Observable. Điều này hữu ích khi một view được tạo/tái tạo sau các navigation khác nhau.

Với một component đã tạo sẵn và luôn hiển thị, `startWith(this.router.url)` trực tiếp cũng thường dùng được, nhưng cần hiểu rằng giá trị truyền vào `startWith` được **đánh giá khi xây pipeline**, không tự đọc lại mỗi lần subscribe.

### 6.2. Mỗi AsyncPipe là một consumer

~~~html
<!-- Có thể tạo hai subscriptions riêng: -->
<p>{{ url$ | async }}</p>
<small>{{ url$ | async }}</small>
~~~

`Router.events` là hot stream, nên **hai subscription không có nghĩa Router thực hiện hai navigation**. Nhưng nếu mỗi subscriber cũng chạy side effect tốn kém, xử lý có thể lặp.

Tốt hơn:

~~~html
@if (url$ | async; as url) {
  <p>{{ url }}</p>
  <small>{{ url }}</small>
}
~~~

Khi nhiều consumer cần chia sẻ một phép tính upstream, có thể dùng `shareReplay` với `refCount:true`, nhưng không tự áp dụng nó chỉ để tránh một phép lọc `NavigationEnd` rất nhẹ.

### 6.3. Khi view biến mất, dữ liệu có được nhớ không?

`AsyncPipe` không biến Observable thành state vĩnh viễn. Khi view được tạo lại, subscriber mới vào `Router.events` **không nhận lại toàn bộ lịch sử navigation**, vì đây là event stream, không phải event log replay mặc định. Đó là lý do ví dụ kết hợp **Router.url snapshot ban đầu**.

Nếu một ứng dụng cần nhật ký đầy đủ, nó phải có **cơ chế lưu lịch sử riêng** với quyền sở hữu và giới hạn dữ liệu rõ ràng, không dùng `Router.events` như một bộ nhớ vô hạn.

## 7. Dùng toSignal khi template và computed cần giá trị đồng bộ

Trong Angular có thể chuyển Observable navigation sang một Signal chỉ đọc:

~~~ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
} from '@angular/core';
import {
  NavigationEnd,
  Router,
} from '@angular/router';
import {
  toSignal,
} from '@angular/core/rxjs-interop';
import { filter, map } from 'rxjs';

@Component({
  selector: 'app-navigation-caption',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p>URL: {{ url() }}</p>
    <p>
      {{ isCatalog() ? 'Danh mục' : 'Trang khác' }}
    </p>
  `,
})
export class NavigationCaptionComponent {
  private readonly router = inject(Router);

  readonly url = toSignal(
    this.router.events.pipe(
      filter((event): event is NavigationEnd =>
        event instanceof NavigationEnd,
      ),
      map(event => event.urlAfterRedirects),
    ),
    { initialValue: this.router.url },
  );

  readonly isCatalog = computed(() =>
    this.url().startsWith('/catalog'),
  );
}
~~~

### 7.1. Những điểm lifecycle phải nhớ

- **`toSignal` subscribe ngay khi được gọi**, không đợi template đọc `url()`.
- Mặc định subscription gắn với `DestroyRef` của injection context tạo bridge; trong ví dụ là **component**.
- Mỗi lời gọi `toSignal` tạo một subscription riêng; nên tạo bridge **một lần rồi tái sử dụng**.
- `router.events` thường **không phát đồng bộ ngay khi subscribe**, vì thế `requireSync:true` không phù hợp nếu không có nguồn bảo đảm đồng bộ.
- `initialValue:this.router.url` giúp Signal luôn có URL trước `NavigationEnd` đầu tiên mà nó quan sát.

Không cần thêm `takeUntilDestroyed` vào pipeline chỉ để dọn **cùng một subscription do `toSignal` mặc định đã sở hữu**. Nếu resource cần dừng sớm hơn thời điểm destroy, đó là bài toán điều phối công việc riêng.

### 7.2. Đừng lặp bridge trong getter/template

~~~ts
// Anti-pattern:
get currentUrlSignal() {
  return toSignal(this.router.events.pipe(...), {
    initialValue: this.router.url,
  });
}
~~~

Getter có thể bị gọi nhiều lần và tạo nhiều subscription; hơn nữa, lúc getter chạy có thể **không có injection context** hợp lệ. Khởi tạo trong field initializer/constructor hoặc service đúng scope.

### 7.3. Khi nào không cần toSignal?

Nếu chỉ cần hiển thị một URL từ Observable, `AsyncPipe` là cách trực tiếp. Nếu cần nhiều `computed` và logic đồng bộ dựa trên URL, `toSignal` hữu ích. Nếu chỉ cần biết URL một lần trong handler, `router.url` có thể đủ.

Đừng đổi qua lại `Router.events → toSignal → toObservable` chỉ vì “dự án đang dùng Signals”: mỗi bridge tạo lifecycle và lịch phát cần quản lý.

## 8. Xây state machine cho điều hướng

Một trang có thể muốn hiển thị:

- **idle:** chưa quan sát navigation nào từ khi consumer được tạo.
- **navigating:** đang có một lượt điều hướng cần theo dõi.
- **settled:** lượt đó đã thành công.
- **cancelled:** lượt đó bị hủy.
- **failed:** lượt đó lỗi.

Thay vì có nhiều boolean rời như `loading`/`hasError`/`isCancelled` dễ mâu thuẫn, ta dùng discriminated union.

### 8.1. Định nghĩa state

~~~ts
type NavigationVm =
  | {
      kind: 'idle';
      currentUrl: string;
    }
  | {
      kind: 'navigating';
      id: number;
      currentUrl: string;
      targetUrl: string;
    }
  | {
      kind: 'settled';
      id: number;
      currentUrl: string;
    }
  | {
      kind: 'cancelled';
      id: number;
      currentUrl: string;
    }
  | {
      kind: 'failed';
      id: number;
      currentUrl: string;
      message: string;
    };
~~~

Mỗi variant chỉ chứa dữ liệu có nghĩa trong trạng thái đó:

- `navigating` có `targetUrl` và navigation ID đang active.
- `settled` có URL **đã thành công**.
- `cancelled`/`failed` giữ URL của trang đang ở, **không giả định URL thất bại đã trở thành URL hiện tại**.
- `message` của failure là thông điệp UI an toàn, không đổ raw error nội bộ ra template.

### 8.2. Sơ đồ chuyển trạng thái

~~~mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Navigating: NavigationStart
    Settled --> Navigating: NavigationStart
    Cancelled --> Navigating: NavigationStart
    Failed --> Navigating: NavigationStart
    Navigating --> Settled: NavigationEnd (cùng id)
    Navigating --> Cancelled: NavigationCancel (cùng id)
    Navigating --> Failed: NavigationError (cùng id)
    Navigating --> Navigating: NavigationStart mới
~~~

Một event `NavigationSkipped` có thể được quan sát riêng. Tùy chế độ điều hướng cùng URL và phiên bản Router, nó không nhất thiết có cặp `Start/End` tương ứng; không tự chuyển sang settled chỉ vì nhận yêu cầu điều hướng.

## 9. NavigationActivityStore: một owner, một subscription

Ta tạo service được **provide theo component**. Service sở hữu một subscription vào Router events, một WritableSignal private và một API đọc công khai.

### 9.1. Code hoàn chỉnh

~~~ts
import {
  DestroyRef,
  Injectable,
  computed,
  inject,
  signal,
} from '@angular/core';
import {
  NavigationCancel,
  NavigationEnd,
  NavigationError,
  NavigationStart,
  Router,
} from '@angular/router';
import {
  takeUntilDestroyed,
} from '@angular/core/rxjs-interop';
import { filter } from 'rxjs';

type NavigationVm =
  | { kind: 'idle'; currentUrl: string }
  | {
      kind: 'navigating';
      id: number;
      currentUrl: string;
      targetUrl: string;
    }
  | { kind: 'settled'; id: number; currentUrl: string }
  | { kind: 'cancelled'; id: number; currentUrl: string }
  | {
      kind: 'failed';
      id: number;
      currentUrl: string;
      message: string;
    };

type TrackedNavigationEvent =
  | NavigationStart
  | NavigationEnd
  | NavigationCancel
  | NavigationError;

function isTrackedNavigationEvent(
  event: unknown,
): event is TrackedNavigationEvent {
  return (
    event instanceof NavigationStart ||
    event instanceof NavigationEnd ||
    event instanceof NavigationCancel ||
    event instanceof NavigationError
  );
}

@Injectable()
export class NavigationActivityStore {
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);

  private readonly vmSource = signal<NavigationVm>({
    kind: 'idle',
    currentUrl: this.router.url,
  });

  readonly vm = this.vmSource.asReadonly();

  readonly isNavigating = computed(
    () => this.vm().kind === 'navigating',
  );

  readonly currentUrl = computed(() =>
    this.vm().currentUrl,
  );

  constructor() {
    this.router.events.pipe(
      filter(isTrackedNavigationEvent),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(event => this.applyEvent(event));
  }

  private applyEvent(event: TrackedNavigationEvent): void {
    if (event instanceof NavigationStart) {
      this.vmSource.update(previous => ({
        kind: 'navigating',
        id: event.id,
        currentUrl: previous.currentUrl,
        targetUrl: event.url,
      }));

      return;
    }

    const previous = this.vmSource();

    // Nếu đang theo dõi lượt mới hơn, không để
    // terminal event cũ sửa trạng thái hiện tại.
    if (
      previous.kind === 'navigating' &&
      previous.id !== event.id
    ) {
      return;
    }

    if (event instanceof NavigationEnd) {
      this.vmSource.set({
        kind: 'settled',
        id: event.id,
        currentUrl: event.urlAfterRedirects,
      });

      return;
    }

    // Không coi cancel/error là kết thúc thành công.
    // Chỉ áp dụng khi đúng lượt đang active.
    if (
      previous.kind !== 'navigating' ||
      previous.id !== event.id
    ) {
      return;
    }

    if (event instanceof NavigationCancel) {
      this.vmSource.set({
        kind: 'cancelled',
        id: event.id,
        currentUrl: previous.currentUrl,
      });

      return;
    }

    if (event instanceof NavigationError) {
      this.vmSource.set({
        kind: 'failed',
        id: event.id,
        currentUrl: previous.currentUrl,
        message: 'Không thể chuyển trang. Hãy thử lại.',
      });
    }
  }
}
~~~

### 9.2. Những quyết định trong implementation

**Một subscription:** constructor của mỗi service instance đăng ký đúng một lần. Nó không tạo subscription trong getter hay template.

**Owner rõ:** `DestroyRef` được inject khi service tạo; nếu service được provide tại một component, cleanup gắn với injector của component đó.

**Initial snapshot:** `router.url` khởi tạo URL thành công hiện hành. Service được tạo muộn vẫn có URL để hiển thị.

**ID guard:** `NavigationEnd` từ một lượt cũ không ghi đè state của lượt mới đang `navigating`. Terminal event `Cancel/Error` chỉ thay state khi có lượt active cùng ID.

**Late subscription:** nếu service được tạo sau `NavigationStart` nhưng trước `NavigationEnd`, code vẫn cập nhật URL trên `NavigationEnd` khi không có lượt active. Không giả định consumer đã quan sát mọi event trong quá khứ.

**Chưa xử lý `NavigationSkipped`:** bài dùng Start/End/Cancel/Error cho trạng thái đang điều hướng. Nếu UX cần hiển thị skipped, bổ sung nhánh riêng có quy tắc theo ID và URL, không ép nó thành success.

### 9.3. Giới hạn của state machine

Đây là mô hình **minh họa UI**, không phải bản sao đầy đủ trạng thái nội bộ của Router. Trong ứng dụng có redirect/guard phức tạp, canceled navigation có thể được theo sau bởi navigation khác rất nhanh; việc hiện trạng thái cancelled trong một khung hình có thể gây nhấp nháy. Có thể thêm chính sách UX spinner delay/minimum duration ở **tầng trình bày**.

Đừng dựa vào state machine đơn giản này để xác minh quyền truy cập: guard, backend và quy tắc xác thực mới là nơi quyết định điều hướng/ dữ liệu được phép.

## 10. Component tiêu thụ NavigationActivityStore

~~~ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';

@Component({
  selector: 'app-navigation-status',
  standalone: true,
  providers: [NavigationActivityStore],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p>URL hiện tại: {{ store.currentUrl() }}</p>

    @if (store.vm(); as vm) {
      @switch (vm.kind) {
        @case ('idle') {
          <p>Chưa có điều hướng mới.</p>
        }
        @case ('navigating') {
          <p role="status">
            Đang chuyển tới {{ vm.targetUrl }}...
          </p>
        }
        @case ('settled') {
          <p>Đã chuyển trang thành công.</p>
        }
        @case ('cancelled') {
          <p>Đã hủy điều hướng.</p>
        }
        @case ('failed') {
          <p role="alert">{{ vm.message }}</p>
        }
      }
    }
  `,
})
export class NavigationStatusComponent {
  readonly store = inject(NavigationActivityStore);
}
~~~

Đặt `providers:[NavigationActivityStore]` ở đây nghĩa là **mỗi instance component** có store, state và subscription riêng.

Nếu muốn trạng thái navigation toàn ứng dụng ở header, có thể đặt store vào **shell component** hoặc một service scope ứng dụng. Không nên provide root chỉ vì “Router là global” khi người tiêu thụ thực tế chỉ cần state trong một dialog.

### 10.1. Khi nào component này không nhận sự kiện?

Nếu Router đã hoàn tất một navigation **trước khi component được tạo**, subscription mới không thể nhận lại event đã qua. Nó lấy URL ban đầu từ `router.url`, còn state có thể là `idle`. Điều này là **đúng với hot event stream**.

Nếu cần một trạng thái có thể đọc ngay tại mọi thời điểm, thiết kế store lâu dài đúng scope hoặc lấy snapshot từ Router/ActivatedRoute; đừng mong `Router.events` replay lịch sử tự động.

## 11. Provider scope quyết định lúc unsubscribe

Hai cách cung cấp store trông giống nhau nhưng lifetime khác xa.

~~~ts
import { RouterOutlet } from '@angular/router';

// Scoped theo component:
@Component({
  selector: 'app-feature-shell',
  standalone: true,
  imports: [RouterOutlet],
  providers: [NavigationActivityStore],
  template: `<router-outlet />`,
})
export class FeatureShellComponent {}
~~~

So với:

~~~ts
// Một service toàn ứng dụng:
@Injectable({ providedIn: 'root' })
export class GlobalNavigationLogger {
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);

  constructor() {
    this.router.events.pipe(
      filter((event): event is NavigationEnd =>
        event instanceof NavigationEnd,
      ),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(event => {
      console.log('Navigation:', event.urlAfterRedirects);
    });
  }
}
~~~

`GlobalNavigationLogger` có thể tồn tại gần như toàn bộ thời gian ứng dụng hoạt động **nếu được inject và khởi tạo**. Khi một trang con bị destroy, root service không nhất thiết bị destroy, nên subscription tiếp tục. Đây có thể là yêu cầu đúng của logging toàn app.

### 11.1. “providedIn: root” không có nghĩa service tự chạy

Angular DI thường khởi tạo service khi có consumer inject nó. Nếu không thành phần nào inject `GlobalNavigationLogger`, constructor có thể chưa chạy và cũng chưa có listener.

Đối với chức năng phải chạy từ sớm, hãy có **bootstrap/owner rõ**. Không suy ra một service tự động được khởi tạo chỉ nhờ annotation `providedIn:'root'`.

### 11.2. Feature scope và route reuse

Nếu service được provide ở route/environment injector, lifetime phụ thuộc vào cách router tạo, giữ và dọn injector tương ứng. Với chiến lược tái sử dụng route hoặc cấu hình feature phức tạp, đừng giả định “rời URL là service chắc chắn destroy”.

Hãy kiểm thử theo **router config thực tế**. Nếu nhu cầu nghiệp vụ là ngừng lắng nghe khi một feature không còn active, có thể cần thêm một cơ chế activate/deactivate tường minh, không chỉ chờ injector destroy.

### 11.3. Một owner, nhiều consumer

Hai component con trong cùng feature có thể inject **một store được provide ở component cha**. Khi đó chỉ một subscription `Router.events` được tạo bởi store; cả hai đọc cùng `vm()`.

Nếu từng con tự provide lại store, sẽ có hai instance và hai subscription. Điều này không làm Router tạo hai navigation, nhưng có thể nhân side effect và làm hai màn hình có state khác nhau vì thời điểm khởi tạo khác.

## 12. ActivatedRoute.paramMap: trạng thái route hiện hành, không phải log điều hướng

Một màn hình `/products/:id` thường không cần nghe mọi `NavigationEnd` để biết ID hiện tại.

~~~ts
import {
  ActivatedRoute,
} from '@angular/router';
import {
  distinctUntilChanged,
  map,
} from 'rxjs';

// Trong component đã inject ActivatedRoute:
const productId$ = route.paramMap.pipe(
  map(params => params.get('id')),
  distinctUntilChanged(),
);
~~~

`paramMap` mô tả giá trị tham số của **route được inject**, và có thể phát khi router tái sử dụng component với param mới. Nó có semantics phù hợp với dữ liệu cần tải theo ID hơn là trích path bằng string split trên URL.

### 12.1. Lấy query parameters

~~~ts
const sort$ = route.queryParamMap.pipe(
  map(query => query.get('sort') ?? 'latest'),
  distinctUntilChanged(),
);
~~~

Nếu feature cần cả ID và sort, có thể tổ chức state truy vấn theo một object có comparator rõ. Với `combineLatest` của các param stream riêng, hãy xác định liệu tổ hợp trung gian có thể tạo request không mong muốn khi nhiều tham số thay đổi cùng lượt; nếu cần snapshot nhất quán theo navigation, xây query state phù hợp với luồng Router/route snapshot.

### 12.2. Tại sao không dùng `route.snapshot` cho mọi trường hợp?

~~~ts
const idAtCreation = route.snapshot.paramMap.get('id');
~~~

Đây là **snapshot tại thời điểm đọc**. Nếu component được tái sử dụng từ `/products/42` sang `/products/43`, một field đã chụp `idAtCreation` lúc khởi tạo có thể vẫn giữ `42`.

Nếu ID cần thay đổi theo route mới, dùng `paramMap` hoặc adapter Signal có subscription, không chỉ lưu một snapshot vào field rồi không bao giờ cập nhật.

### 12.3. Parent và child ActivatedRoute

`ActivatedRoute` inject vào component phản ánh **vị trí của component đó trong cây route**. Parent route có thể có params khác child route; nếu ID thuộc parent nhưng component inject child route, `route.paramMap` không tự bảo đảm chứa ID ở mọi cấu hình.

Dùng `route.parent?.paramMap` hoặc cơ chế chọn nhánh route phù hợp theo routing config thực tế, không parse toàn bộ Router URL để chữa một lỗi chọn sai ActivatedRoute.

## 13. HTTP theo route param: hủy request cũ khi ID đổi

Tình huống: `ProductDetailComponent` được tái sử dụng và ID đổi từ `A` sang `B` trong lúc HTTP A vẫn pending. Component **không destroy** giữa hai route, nên cleanup theo `DestroyRef` **chưa chạy**.

Chính sách đúng cho GET latest-only: `paramMap → distinctUntilChanged → switchMap HTTP`.

### 13.1. View-model có kiểu

~~~ts
interface ProductDetail {
  readonly id: string;
  readonly name: string;
}

type ProductDetailVm =
  | { kind: 'idle' }
  | { kind: 'loading'; id: string }
  | { kind: 'ready'; id: string; item: ProductDetail }
  | { kind: 'error'; id: string; message: string };
~~~

### 13.2. Standalone component

~~~ts
import {
  HttpClient,
} from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import {
  ActivatedRoute,
} from '@angular/router';
import {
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

interface ProductDetail {
  readonly id: string;
  readonly name: string;
}

type ProductDetailVm =
  | { kind: 'idle' }
  | { kind: 'loading'; id: string }
  | { kind: 'ready'; id: string; item: ProductDetail }
  | { kind: 'error'; id: string; message: string };

@Component({
  selector: 'app-product-detail',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (vm(); as state) {
      @switch (state.kind) {
        @case ('idle') {
          <p>Chưa chọn sản phẩm.</p>
        }
        @case ('loading') {
          <p role="status">Đang tải sản phẩm...</p>
        }
        @case ('ready') {
          <h2>{{ state.item.name }}</h2>
        }
        @case ('error') {
          <p role="alert">Không tải được sản phẩm.</p>
        }
      }
    }
  `,
})
export class ProductDetailComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly http = inject(HttpClient);

  readonly vm = toSignal(
    this.route.paramMap.pipe(
      map(params => params.get('id')),
      distinctUntilChanged(),
      switchMap(id => {
        if (!id) {
          return of<ProductDetailVm>({ kind: 'idle' });
        }

        return this.http.get<ProductDetail>(
          '/api/products/' + encodeURIComponent(id),
        ).pipe(
          map((item): ProductDetailVm => ({
            kind: 'ready',
            id,
            item,
          })),
          catchError(() => of<ProductDetailVm>({
            kind: 'error',
            id,
            message: 'Không tải được sản phẩm.',
          })),
          startWith({ kind: 'loading' as const, id }),
        );
      }),
    ),
    { initialValue: { kind: 'idle' } as ProductDetailVm },
  );
}
~~~

Giả định ứng dụng đã cấu hình `provideHttpClient()` và route `products/:id`. Ví dụ cố ý dùng `toSignal` một lần trong component để được subscription và cleanup mặc định.

**Ghi chú template:** hãy chụp kết quả của Signal qua alias `@if (vm(); as state)` như trong ví dụ. Nhờ đó, `@switch (state.kind)` có thể thu hẹp kiểu của discriminated union khi truy cập `state.item`, tránh gọi `vm()` nhiều lần rồi đọc field không tồn tại trên mọi variant. Một mẫu rút gọn:

~~~html
@if (vm(); as state) {
  @switch (state.kind) {
    @case ('ready') {
      <h2>{{ state.item.name }}</h2>
    }
    @case ('loading') {
      <p>Đang tải...</p>
    }
    @case ('error') {
      <p>Không tải được.</p>
    }
    @default {
      <p>Chưa có sản phẩm.</p>
    }
  }
}
~~~

Dùng alias `state` cho template type narrowing rõ ràng, tránh lặp `vm()` và giảm rủi ro truy cập field không có trên variant hiện hành.

### 13.3. Có hai cơ chế hủy trong ví dụ này

1. **ID đổi khi component vẫn sống:** `switchMap` unsubscribe HTTP cho ID cũ; HTTP mới cho ID mới bắt đầu.
2. **Component destroy:** `toSignal` mặc định unsubscribe pipeline `paramMap → switchMap`, gồm HTTP inner còn đang chạy.

Đây là một ví dụ điển hình cho việc **vòng đời component và vòng đời request không đồng nhất**.

### 13.4. Bắt lỗi bên trong inner

Nếu HTTP cho A trả `500` và `catchError` nằm trong inner như trên, error được chuyển thành state của A. Outer `paramMap` vẫn sống, nên route tới B sau đó tiếp tục gửi HTTP B.

Nếu bắt lỗi ngoài toàn `switchMap` rồi trả một Observable hoàn tất, pipeline có thể **ngừng theo dõi paramMap** sau lỗi đầu. Test “A lỗi rồi route tới B” cần có để bắt lỗi này.

## 14. Analytics và side effect: tránh ghi đúp pageview

Nếu mỗi trang đều có:

~~~ts
router.events.pipe(
  filter((event): event is NavigationEnd =>
    event instanceof NavigationEnd,
  ),
).subscribe(event => analytics.pageView(event.urlAfterRedirects));
~~~

và không có cleanup, pageview có thể được ghi nhiều lần. Ngay cả có cleanup, nếu **nhiều component đang active** đều thực hiện cùng side effect toàn ứng dụng, vẫn có thể đếm trùng.

### 14.1. Chọn một owner cho event toàn cục

Ví dụ một service root chuyên trách:

~~~ts
import {
  DestroyRef,
  Injectable,
  inject,
} from '@angular/core';
import {
  NavigationEnd,
  Router,
} from '@angular/router';
import {
  takeUntilDestroyed,
} from '@angular/core/rxjs-interop';
import { filter } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class PageViewTracker {
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);
  private readonly analytics = inject(AnalyticsService);

  constructor() {
    this.router.events.pipe(
      filter((event): event is NavigationEnd =>
        event instanceof NavigationEnd,
      ),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(event => {
      this.analytics.pageView(event.urlAfterRedirects);
    });
  }
}
~~~

`AnalyticsService` là dependency giả định của dự án, không phải API Angular sẵn có.

Service này cần được **khởi tạo có chủ đích** từ shell/bootstrap thích hợp. Chỉ khai báo `providedIn:'root'` không bảo đảm Angular sẽ inject nó. Và tùy nhu cầu analytics, phải cân nhắc consent, quyền riêng tư, redirects, initial navigation trên SSR/hydration và tiêu chí một pageview có nghĩa gì.

### 14.2. Một navigation không phải luôn một pageview

Một điều hướng tới anchor/hash, query parameter hay cùng URL có thể không được tính là pageview theo chính sách sản phẩm. Hãy định nghĩa dựa trên URL/route metadata, sau đó test đúng quy tắc, thay vì cho rằng mọi `NavigationEnd` đều là một pageview có giá trị kinh doanh.

### 14.3. Đừng để mọi component cùng đăng ký “tracker toàn cục”

Nếu header, sidebar và mỗi page đều inject một hàm `startTracking()` có thể tạo subscription mới trong root service, bạn có nguy cơ có **N listener cùng tồn tại**.

Tốt hơn: một owner duy nhất đăng ký trong constructor/initializer hoặc một cơ chế start idempotent; consumer khác chỉ đọc state hoặc gửi command.

## 15. NgRx: Router events và Store state là hai mức trừu tượng

Trong kiến trúc NgRx:

- Router phát **sự kiện điều hướng**.
- NgRx Store giữ **state ứng dụng**.
- Selector tạo **giá trị dẫn xuất** để component đọc.
- Effect xử lý **side effect** theo action, với policy concurrency riêng.

Các ứng dụng dùng `@ngrx/router-store` có thể tích hợp state Router với Store. Cách cấu hình, thời điểm dispatch action và nội dung selector phụ thuộc phiên bản cùng `NavigationActionTiming`/serializer tương ứng.

Không bắt buộc dùng NgRx cho một component chỉ muốn hiển thị URL. Nhưng nếu nhiều feature cần routing state chung, router-store có thể giảm việc từng component tự subscribe `Router.events` rồi duy trì bản sao state riêng.

### 15.1. Một ví dụ phân chia trách nhiệm

~~~text
Router events
   |
   +--> Một owner toàn ứng dụng (logging/analytics)
   |
   +--> NgRx Router Store (nếu dự án dùng)
   |       |
   |       +--> Selector route params/query cho state ứng dụng
   |
   +--> Component/feature cần behavior cục bộ
           |
           +--> paramMap -> switchMap HTTP latest-only
           +--> toSignal/AsyncPipe -> template
~~~

**Không nhân bản subscription chỉ vì cùng nguồn.** Mỗi consumer có thể có nhu cầu riêng, nhưng side effect toàn cục nên có owner rõ.

### 15.2. Hủy HTTP theo route đổi không đồng nghĩa hủy transaction

Nếu Effect xử lý `loadProductRequested` cho ID mới nhất, `switchMap` có thể đúng. Nếu action là `orderConfirmed`, hủy một subscription vì route đổi có thể không hủy giao dịch phía server. Với lệnh ghi, cân nhắc `concatMap`/`exhaustMap`, idempotency và chính sách service/backend thay vì “mọi route đổi thì hủy tất cả”.

## 16. Kiểm thử lifecycle cần đo subscription, không chỉ DOM

Một test có thể thấy UI hiển thị URL đúng, nhưng **không chứng minh listener cũ đã được dọn**. Để kiểm chứng vòng đời, hãy tạo Observable nguồn có bộ đếm subscription và teardown.

### 16.1. Nguồn Router.events giả

~~~ts
import {
  Event as RouterEvent,
} from '@angular/router';
import {
  Observable,
  Subject,
} from 'rxjs';

const source = new Subject<RouterEvent>();

let activeSubscribers = 0;
let totalSubscribed = 0;
let totalUnsubscribed = 0;

const trackedEvents$ = new Observable<RouterEvent>(observer => {
  totalSubscribed += 1;
  activeSubscribers += 1;

  const upstream = source.subscribe(observer);

  return () => {
    upstream.unsubscribe();
    totalUnsubscribed += 1;
    activeSubscribers -= 1;
  };
});
~~~

Đây là test double; `Router.events` thật do Angular quản lý và không được tự `next`. Ta chỉ mô phỏng event stream trong test để kiểm chứng consumer. Nguồn tracked **không tự complete**, nên khi active về 0 đó là bằng chứng teardown từ owner/consumer, không phải complete bình thường.

### 16.2. Component host theo đúng provider scope

~~~ts
import {
  Component,
  inject,
} from '@angular/core';

@Component({
  standalone: true,
  providers: [NavigationActivityStore],
  template: `<p>Navigation state</p>`,
})
class NavigationHost {
  readonly store = inject(NavigationActivityStore);
}
~~~

Host provide store tại component để `DestroyRef` trong store gắn với lifetime của host. Một test tạo host, gửi event, destroy host rồi kiểm tra subscription count.

## 17. TestBed: tạo, quan sát, destroy rồi kiểm tra teardown

~~~ts
import {
  NavigationEnd,
  NavigationStart,
  Router,
} from '@angular/router';
import {
  TestBed,
} from '@angular/core/testing';

it('subscription của store dừng khi owner component bị destroy', () => {
  activeSubscribers = 0;
  totalSubscribed = 0;
  totalUnsubscribed = 0;

  TestBed.configureTestingModule({
    imports: [NavigationHost],
    providers: [
      {
        provide: Router,
        useValue: {
          url: '/home',
          events: trackedEvents$,
        },
      },
    ],
  });

  const fixture = TestBed.createComponent(NavigationHost);
  const store = fixture.componentInstance.store;

  expect(totalSubscribed).toBe(1);
  expect(activeSubscribers).toBe(1);
  expect(store.currentUrl()).toBe('/home');

  source.next(new NavigationStart(10, '/products'));
  expect(store.isNavigating()).toBe(true);

  source.next(new NavigationEnd(
    10,
    '/products',
    '/products?tab=all',
  ));

  expect(store.isNavigating()).toBe(false);
  expect(store.currentUrl()).toBe('/products?tab=all');

  fixture.destroy();

  expect(totalUnsubscribed).toBe(1);
  expect(activeSubscribers).toBe(0);

  const stateAfterDestroy = store.vm();

  source.next(new NavigationStart(11, '/other'));

  // Store cũ không còn phản ứng với Router events.
  expect(store.vm()).toBe(stateAfterDestroy);
});
~~~

Mẫu trên sử dụng các giá trị `source`, `trackedEvents$` và bộ đếm đã khai báo trong test fixture ở mục 16. **Trong test suite thật, tạo chúng lại trong `beforeEach`/factory của từng test** thay vì dùng một Subject dùng chung cho mọi test, để tránh subscription/event của test trước ảnh hưởng test sau.

### 17.1. Điều gì được chứng minh?

- Có **một subscription** khi component host tạo store.
- Store xử lý được `NavigationStart` và `NavigationEnd` cùng ID.
- Sau `fixture.destroy()`, subscription đã teardown.
- Một event phát sau destroy **không còn cập nhật state của store cũ**.

Chỉ assert `fixture.nativeElement.textContent` không đủ để chứng minh điểm thứ ba và thứ tư.

### 17.2. Không dùng router thật để ép phát event trong unit test store

Trong unit test logic event state machine, dùng fake Router có Observable có thể kiểm soát. Test điều hướng thật thuộc tầng integration, nơi `provideRouter` và `RouterTestingHarness` phù hợp hơn.

Tách hai loại test giúp chẩn đoán lỗi chính xác: nếu unit test fail, kiểm tra state/teardown; nếu integration test fail, kiểm tra cấu hình route, guard, resolver hoặc lịch Router.

## 18. Test các kết quả: End, Cancel, Error và navigation ID

### 18.1. Thành công cập nhật URL sau redirect

~~~ts
source.next(new NavigationStart(1, '/old'));

source.next(new NavigationEnd(
  1,
  '/old',
  '/new',
));

expect(store.vm().kind).toBe('settled');
expect(store.currentUrl()).toBe('/new');
~~~

Không nên assert URL là `/old`: đó là yêu cầu ban đầu, trong khi `urlAfterRedirects` là URL cuối khi navigation thành công.

### 18.2. Hủy không được coi là thành công

~~~ts
import { NavigationCancel } from '@angular/router';

source.next(new NavigationStart(2, '/admin'));
expect(store.isNavigating()).toBe(true);

source.next(new NavigationCancel(
  2,
  '/admin',
  'Guard rejected',
));

expect(store.vm().kind).toBe('cancelled');
expect(store.isNavigating()).toBe(false);
expect(store.currentUrl()).toBe('/new');
~~~

`NavigationCancel.reason` có thể chứa thông tin phục vụ chẩn đoán. Không hiển thị nguyên văn mọi nội dung kỹ thuật/nhạy cảm ra UI. Một loại cancel có thể là do redirect; nếu sau đó Router bắt đầu navigation mới, state sẽ chuyển lại `navigating`.

### 18.3. Lỗi không làm state loading kẹt mãi

~~~ts
import { NavigationError } from '@angular/router';

source.next(new NavigationStart(3, '/broken'));

source.next(new NavigationError(
  3,
  '/broken',
  new Error('Resolver failed'),
));

expect(store.vm().kind).toBe('failed');
expect(store.isNavigating()).toBe(false);
expect(store.currentUrl()).toBe('/new');
~~~

Thông báo UI có thể là câu an toàn “Không thể chuyển trang” thay vì đưa lỗi của resolver ra người dùng. Nếu dự án log lỗi, hãy phân quyền và bảo vệ dữ liệu nhạy cảm.

### 18.4. Terminal event cũ không ghi đè lượt mới

~~~ts
source.next(new NavigationStart(10, '/slow'));
source.next(new NavigationStart(11, '/fast'));

// Giả lập một adapter phát terminal event cũ muộn:
source.next(new NavigationEnd(10, '/slow', '/slow'));

expect(store.isNavigating()).toBe(true);

source.next(new NavigationEnd(11, '/fast', '/fast'));

expect(store.vm().kind).toBe('settled');
expect(store.currentUrl()).toBe('/fast');
~~~

Đây là test **phòng vệ theo ID**, không khẳng định Angular Router thực tế luôn phát hai Start liên tục theo đúng thứ tự trên. Mục tiêu là bảo vệ state machine khỏi terminal event không thuộc lượt đang theo dõi.

### 18.5. NavigationSkipped

Khi Router bỏ qua navigation theo policy, đừng viết test giả định event ấy **phải** kèm `NavigationEnd`. Nếu cần hiển thị “không có gì thay đổi”, có thể bổ sung xử lý `NavigationSkipped` theo API/version được dự án sử dụng và test riêng.

Không ép terminal success/failure vào một sự kiện không thực sự có ngữ nghĩa ấy.

## 19. RouterTestingHarness: kiểm tra component khi route param thay đổi

Unit test giả event không kiểm chứng hành vi của Router thực tế. Với component đọc `ActivatedRoute.paramMap`, có thể dùng `RouterTestingHarness`.

### 19.1. Component nhỏ để kiểm tra paramMap

~~~ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  distinctUntilChanged,
  map,
} from 'rxjs';

@Component({
  selector: 'app-id-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p>ID hiện tại: {{ id() ?? 'không có' }}</p>
  `,
})
export class IdPageComponent {
  private readonly route = inject(ActivatedRoute);

  readonly id = toSignal(
    this.route.paramMap.pipe(
      map(params => params.get('id')),
      distinctUntilChanged(),
    ),
    { initialValue: null },
  );
}
~~~

### 19.2. Test thực tế qua Router

~~~ts
import { provideRouter } from '@angular/router';
import {
  RouterTestingHarness,
} from '@angular/router/testing';
import { TestBed } from '@angular/core/testing';

it('đổi URL cùng route config cập nhật paramMap', async () => {
  TestBed.configureTestingModule({
    providers: [
      provideRouter([
        {
          path: 'items/:id',
          component: IdPageComponent,
        },
      ]),
    ],
  });

  const harness = await RouterTestingHarness.create();

  await harness.navigateByUrl('/items/42', IdPageComponent);

  expect(harness.routeNativeElement?.textContent)
    .toContain('ID hiện tại: 42');

  await harness.navigateByUrl('/items/43', IdPageComponent);

  expect(harness.routeNativeElement?.textContent)
    .toContain('ID hiện tại: 43');
});
~~~

Test chứng minh UI lấy đúng param mới từ Router khi URL đổi. Nó **không** trực tiếp kiểm tra HTTP cancellation; để kiểm tra HTTP cần gắn `ProductDetailComponent` có `HttpClient` và dùng `HttpTestingController` hoặc một API probe.

### 19.3. Test hủy HTTP theo ID

Kịch bản tích hợp hữu ích:

1. `navigateByUrl('/items/A')` tạo component, bắt đầu GET A.
2. Chưa `flush` A.
3. `navigateByUrl('/items/B')` với cùng route config, component có thể được tái sử dụng.
4. `paramMap` phát B; `switchMap` unsubscribe A.
5. Assert `TestRequest.cancelled === true` cho A.
6. `flush` B; template hiển thị B.
7. Rời route và xác minh GET còn pending (nếu có) bị unsubscribe khi component thực sự destroy.

Nếu một test harness chờ navigation hoàn tất nhưng route có resolver phụ thuộc HTTP chưa flush, test có thể treo. **Phân biệt HTTP của component sau activation với HTTP của resolver trong quá trình navigation**; điều phối request/clock tương ứng, không dùng sleep thật.

## 20. Vòng đời component và hủy HTTP là hai phép kiểm riêng

Một component có thể đang quan sát Router events đồng thời có một HTTP request trong `switchMap`. Hãy kiểm tra hai bất biến độc lập.

| Tình huống | Subscription Router events | HTTP inner |
| --- | --- | --- |
| Component đang sống, ID không đổi | Còn nghe | Có thể đang chạy hoặc đã complete |
| Component đang sống, ID A → B | Vẫn nghe | Hủy A và bắt đầu B nếu dùng `switchMap` |
| Component destroy | Unsubscribe listener thuộc component | Inner còn chạy cũng phải được dọn |
| Service root đang sống, một child destroy | Root listener tiếp tục | Công việc root chỉ dừng nếu policy riêng yêu cầu |
| Component được giữ bởi reuse strategy | Có thể vẫn nghe | Cần chính sách active/visibility nếu phải dừng |
| Router navigation thành công | Listener vẫn sống cho lần sau | HTTP của component có thể còn đang tải |

Không dùng **một assertion DOM cuối cùng** để thay thế các kiểm thử cleanup trên. Test nên chỉ ra subscription nào bị dừng và vì sao.

### 20.1. Một HTTP request cũ còn chờ không phải lỗi khi không có request mới

Nếu ID A vẫn là route hiện hành, việc HTTP A tiếp tục chạy là bình thường. Nó chỉ trở nên lỗi thời khi **tham số nghiệp vụ đổi** hoặc owner không còn cần công việc. Hãy định nghĩa chính sách hủy trước khi viết test.

### 20.2. Cancel navigation và cancel HTTP không phải một sự kiện

`NavigationCancel` xảy ra trong vòng đời điều hướng của Router. `HttpClient` bị unsubscribe do `switchMap` hoặc destroy là lifecycle của một **Observable HTTP**. Một sự kiện không tự chứng minh sự kiện kia đã xảy ra.

Ví dụ một guard từ chối route B: component đang ở A có thể vẫn còn sống và HTTP A vẫn hợp lệ. Không nên hủy mọi dữ liệu A chỉ vì có `NavigationStart(B)` rồi `NavigationCancel(B)` nếu UI vẫn ở trang A.

## 21. Khi dùng Scroll, Guards và Resolver events

Có những yêu cầu đặc thù cần event khác `NavigationEnd`:

- Scroll restoration: `Scroll` hoặc cấu hình Router scrolling.
- Loading indicator cho resolver: `ResolveStart`/`ResolveEnd`.
- Đo thời gian guard: `GuardsCheckStart`/`GuardsCheckEnd`.
- Theo dõi lazy route config: `RouteConfigLoadStart`/`RouteConfigLoadEnd`.

Tuy vậy, đừng xây một màn hình chung dựa vào “event thứ ba là xong” hoặc “cứ thấy ResolveEnd thì toàn navigation đã thành công”. Một lượt navigation có thể bị cancel/error ở giai đoạn khác.

### 21.1. Theo dõi khoảng thời gian theo ID

Một ví dụ đo **thời gian từ NavigationStart tới terminal event** nên:

1. Ghi thời điểm start theo `event.id`.
2. Khi End/Cancel/Error với cùng ID, tính hiệu số và xóa entry.
3. Có giới hạn/bounded map, xử lý skipped/redirect theo chính sách.
4. Cleanup subscription theo owner.
5. Không dùng dữ liệu này làm bằng chứng mọi HTTP của trang đã xong.

Khi có nhiều observer và analytics, phân biệt một navigation event với một business event. Không đưa raw URL chứa token hoặc dữ liệu nhạy cảm vào log nếu chưa có chính sách lọc.

### 21.2. NavigationSkipped và same-URL navigation

Tùy cấu hình `onSameUrlNavigation` và Router version, yêu cầu điều hướng tới cùng URL có thể bị bỏ qua hoặc được xử lý lại. Logic quan sát event không nên phụ thuộc vào giả định “click link lần nào cũng tạo End mới”; test theo cấu hình routing của sản phẩm.

## 22. Những anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| `router.events.subscribe(...)` trong `ngOnInit` không cleanup | Listener sống sau destroy | `takeUntilDestroyed(destroyRef)` |
| Root service tạo listener cho state chỉ thuộc dialog | Resource sống quá lâu | Provide theo component/feature |
| Cho rằng rời URL luôn destroy component | Route reuse/cùng config có thể giữ instance | Theo dõi `paramMap` và active-state |
| Dùng `NavigationStart.url` làm URL thành công | Sai khi redirect/cancel | `NavigationEnd.urlAfterRedirects` |
| Chỉ xử lý `NavigationEnd` để tắt loading | Guard cancel/error làm spinner kẹt | Xử lý Cancel/Error và skipped khi cần |
| Xử lý mọi `Router.events` như pageview | Đếm trùng theo các phase | Filter `NavigationEnd` và policy analytics |
| Cứ thấy `NavigationEnd` thì gọi trang đã tải xong | HTTP component có thể pending | Theo dõi HTTP/resource riêng |
| Lấy mọi param bằng cách split `router.url` | Dễ sai nested route/query/encoding | `ActivatedRoute.paramMap` |
| Chụp `route.snapshot` lúc khởi tạo rồi không cập nhật | Sai khi component được reuse | Subscribe paramMap hoặc `toSignal` |
| Đặt `takeUntilDestroyed` trước `switchMap` | Inner có thể còn sống sau destroy | Đặt lifecycle sau flattening |
| `toSignal` tạo trong getter | Nhiều subscription, thiếu injection context | Tạo bridge một lần trong component/service |
| Nghĩ Router.events replay lịch sử cho subscriber mới | Bỏ lỡ navigation trước khi tạo consumer | Khởi tạo bằng `router.url`/route snapshot |
| Mỗi consumer vừa subscribe vừa ghi analytics | Side effect toàn cục bị lặp | Một owner duy nhất cho analytics |
| Dùng `shareReplay` vô điều kiện không refCount | Upstream giữ resource ngoài ý muốn | Đánh giá owner, `refCount` và cache |
| Test chỉ assert URL cuối | Không phát hiện leak | Đếm subscription và teardown |
| Test `NavigationCancel` như thành công | UI báo sai, URL không đổi | State machine tách Cancel/End/Error |
| Đợi sleep thật để test Router | Flaky, chậm | RouterTestingHarness/TestBed, điều khiển async |
| Hủy HTTP GET rồi kết luận server rollback | Sai hợp đồng cancellation | Phân biệt client unsubscribe và server |
| Chỉ dùng cleanup theo component để xử lý ID đổi | Component vẫn có thể sống | `switchMap` theo `paramMap` |

## 23. Checklist trước khi triển khai Router event consumer

1. **Dùng đúng nguồn không?** Cần lifecycle event hay chỉ route params/URL hiện tại?
2. **Consumer thuộc scope nào?** Component, directive, feature, shell hay root?
3. **Event nào có ý nghĩa?** Start/End/Cancel/Error/Skipped hay chỉ End?
4. **URL nào là đúng?** `router.url` khởi tạo, `urlAfterRedirects` sau thành công.
5. **Có cần navigation ID không?** Loading/global state có thể bị terminal event cũ ghi đè không?
6. **Component có thể được tái sử dụng không?** ID đổi khi owner vẫn sống xử lý thế nào?
7. **Có route reuse/detach tùy biến không?** Rời màn hình có chắc destroy không?
8. **Subscription thủ công đã dùng takeUntilDestroyed chưa?** DestroyRef lấy từ đúng owner?
9. **Nếu có switchMap, cleanup đặt sau flattening chưa?** Inner có được dọn khi destroy?
10. **Nếu chỉ render state, AsyncPipe/toSignal có phù hợp hơn không?** Đừng tạo listener phụ không cần thiết.
11. **Có chụp initial snapshot không?** Router.events không replay navigation quá khứ.
12. **Có nhiều consumer cùng log/analytics không?** Một event có bị xử lý side effect nhiều lần?
13. **Có HTTP theo param không?** Hủy GET A khi B tới, không chỉ chờ component destroy.
14. **Có lỗi/guard cancel/redirect không?** Spinner có bị kẹt hoặc báo sai thành công?
15. **NavigationEnd có được dùng đúng ý nghĩa?** Nó không đánh dấu mọi data đã xong.
16. **Test có kiểm tra active subscriber trở về 0 khi owner destroy không?**
17. **Test có mô phỏng NavigationCancel/Error và stale event ID không?**
18. **Test integration có đi qua RouterTestingHarness với route param mới không?**
19. **Có thông tin nhạy cảm trên URL/log không?** Filter trước khi ghi analytics.
20. **Nếu dùng NgRx, ai sở hữu Router state?** Đừng tạo nhiều bản sao có quyền ghi.

### 23.1. Bộ test tối thiểu

| Test | Điều cần chứng minh |
| --- | --- |
| Consumer tạo muộn | URL initial đọc từ `Router.url` |
| NavigationStart | Chuyển `navigating`, đúng ID/target |
| NavigationEnd | Chuyển `settled`, dùng `urlAfterRedirects` |
| NavigationCancel | Không báo thành công, dừng loading |
| NavigationError | Không kẹt loading, thông điệp an toàn |
| Terminal ID cũ | Không ghi đè lượt mới đang active |
| Component destroy | Subscription active trở về 0 |
| Event sau destroy | State của component cũ không thay đổi |
| Cùng route config, ID đổi | `paramMap`/Signal cập nhật đúng |
| HTTP theo ID | GET cũ bị unsubscribe khi ID mới tới |
| Root vs feature | Listener còn sống đúng owner, không nhầm leak |
| Route redirect/guard | UX và analytics không đếm sai |

## 24. Bài tập thực hành

**Bài 1 — Nhận diện nguồn.** Màn hình chi tiết `/products/:id` cần tự tải lại khi ID đổi. Chọn `Router.events` hay `ActivatedRoute.paramMap`? Giải thích trường hợp component được tái sử dụng và vì sao snapshot khởi tạo không đủ.

**Bài 2 — Cleanup.** Một component có `ngOnInit` gọi `router.events.subscribe(...)`. Sau ba lần vào/ra route, một navigation bị xử lý ba lần. Hãy sửa dùng `DestroyRef` và `takeUntilDestroyed`, giải thích tại sao không cần `ngOnDestroy` thủ công.

**Bài 3 — Chọn đúng URL.** Người dùng truy cập `/old` nhưng Router redirect tới `/new`. Trong `NavigationStart` và `NavigationEnd`, dùng thuộc tính nào để hiển thị URL thành công? Vì sao?

**Bài 4 — Navigation bị cancel.** Một guard từ chối `/admin`. Bộ hiển thị loading chỉ nghe `NavigationStart` và `NavigationEnd`. Điều gì sai? Hãy thêm xử lý cancel/error và điều kiện ID phù hợp.

**Bài 5 — State machine.** Từ `idle(currentUrl='/home')`, áp tuần tự Start(10, '/a'), Start(11,'/b'), End(10,'/a'), End(11,'/b'). Theo quy tắc không để ID cũ ghi đè, state cuối là gì? Tại thời điểm End(10), có được tắt loading của 11 không?

**Bài 6 — AsyncPipe.** Viết một `url$` lọc `NavigationEnd`, dùng `defer` để lấy initial Router.url lúc subscribe, rồi bind một lần trong template bằng `@if (url$ | async; as url)`. Khi view destroy, ai unsubscribe?

**Bài 7 — toSignal.** Chuyển `Router.events` lọc `NavigationEnd` thành `Signal<string>` có `initialValue: router.url`. Vì sao không dùng `requireSync:true` trên Router.events thông thường? Có cần thêm `takeUntilDestroyed` vào cùng pipeline không?

**Bài 8 — Chuyển ID và HTTP.** Component chi tiết đang chờ GET A; Router tái sử dụng component cho ID B. Vì sao `takeUntilDestroyed` chưa hủy GET A? Viết pipeline `paramMap → map → distinctUntilChanged → switchMap(GET) → toSignal` để hủy đúng lúc.

**Bài 9 — Teardown test.** Tạo `Subject<RouterEvent>`, bọc vào Observable tăng/decrement biến `active` tại subscribe/teardown, inject fake Router cho component. Sau `fixture.destroy()` cần assert gì để chứng minh subscription không còn?

**Bài 10 — Analytics.** Header và ba route page cùng log `NavigationEnd`. Một navigation tạo bốn pageview. Chọn owner nào hợp lý và tại sao `providedIn:'root'` không bảo đảm service tự khởi tạo?

**Bài 11 — Route reuse.** Chiến lược reuse giữ component cũ, nhưng UI của nó đang ẩn. `DestroyRef` có phát chưa? Nếu muốn dừng polling khi ẩn, cần thêm policy gì?

**Bài 12 — NgRx và request ghi.** Một effect tải sản phẩm theo ID route mới nhất, còn effect khác lưu giao dịch người dùng xác nhận. So sánh `switchMap` cho GET với cách điều phối POST. Vì sao hủy client không thể là bằng chứng server chưa xử lý?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. `ActivatedRoute.paramMap` theo route tương ứng, `distinctUntilChanged` và `switchMap` HTTP. Component có thể vẫn sống khi `:id` đổi; snapshot ban đầu không tự cập nhật.
2. Inject `DestroyRef` trong component rồi dùng `router.events.pipe(filter(...),takeUntilDestroyed(destroyRef)).subscribe(...)`. Angular tự dọn subscription theo owner khi destroy.
3. Dùng `NavigationEnd.urlAfterRedirects` sau thành công; `NavigationStart.url` có thể là URL trước redirect hoặc yêu cầu không hoàn tất.
4. Loading cần dừng khi terminal event Cancel/Error cùng navigation ID; không suy rằng mọi start có end thành công.
5. Sau Start(11), End(10) bị bỏ qua nên vẫn đang `navigating` cho 11. End(11) chuyển settled, `currentUrl='/b'`.
6. `AsyncPipe` subscribe theo view và tự unsubscribe khi view bị destroy; `Router.events` không tự replay lịch sử.
7. Router.events thường không phát ngay khi subscribe, nên `requireSync:true` không có cơ sở. `toSignal` mặc định auto-cleanup theo injection context, không cần nhân cleanup trùng.
8. Component không destroy khi reuse; `switchMap` hủy HTTP inner A khi paramMap phát B. `toSignal` dọn toàn pipeline khi component thật sự destroy.
9. Khi tạo component active phải là 1; khi destroy active phải là 0. Event sau destroy không được cập nhật state store cũ.
10. Một service/root hoặc shell owner duy nhất cho pageview, được inject có chủ đích. `providedIn:'root'` chỉ cấu hình provider, không tự kích hoạt constructor.
11. Detach/reuse có thể giữ component và `DestroyRef` chưa phát; cần activation/visibility signal hoặc explicit pause/cancel polling, cũng như test với reuse strategy thật.
12. GET chỉ cần latest thường hợp với `switchMap`; POST cần policy command (ví dụ `exhaustMap`, `concatMap`), idempotency và xác nhận backend vì unsubscribe không đảm bảo rollback.

</details>

## Ghi nhớ

- **`Router.events` là luồng sự kiện dài hạn**, không tự hoàn tất sau một navigation; consumer phải có owner và cleanup phù hợp.
- **`NavigationEnd` là điều hướng thành công; `NavigationCancel` và `NavigationError` không phải thành công.** Khi cần loading, xử lý các đường kết thúc tương ứng.
- **`NavigationEnd.urlAfterRedirects` cho URL cuối đã thành công**; `Router.url` cung cấp snapshot khi subscriber được tạo muộn.
- **Subscription component dùng `takeUntilDestroyed(DestroyRef)`**, hoặc dùng `AsyncPipe`/`toSignal` để Angular sở hữu subscription theo đúng scope.
- **Root service không biến mất khi child component destroy**; điều đó đúng nếu listener toàn app có chủ đích, sai nếu state chỉ thuộc một màn hình.
- **Component có thể được Router tái sử dụng**; `paramMap` và `switchMap` mới giải quyết việc hủy GET A khi ID đổi sang B mà component vẫn sống.
- **Hủy HTTP theo query mới và cleanup khi destroy là hai trách nhiệm khác nhau.** `switchMap` chọn công việc mới nhất; `takeUntilDestroyed`/`toSignal` dọn khi owner kết thúc.
- **Test lifecycle phải đo teardown thật**, không chỉ DOM hoặc giá trị cuối; thêm các ca cancel/error/stale ID và route reuse.
- **Router navigation xong không đồng nghĩa mọi HTTP của trang đã xong**, cũng không bảo đảm lệnh ghi trên server được hoàn tác khi client unsubscribe.

Theo dõi router event đúng cách không chỉ là viết `filter(event => event instanceof NavigationEnd)`. Nó là **thiết kế quyền sở hữu sự kiện theo thời gian**: ai đăng ký, loại event nào thực sự có nghĩa, trạng thái hiện tại được xác định từ đâu và subscription nào phải được giải phóng khi consumer không còn cần nó. Khi những hợp đồng ấy rõ ràng, ứng dụng Angular kết hợp Router, Signals, RxJS và NgRx sẽ ít lỗi điều hướng lỗi thời, ít side effect trùng lặp và dễ kiểm thử hơn.
