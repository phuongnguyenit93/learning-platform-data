# Phân biệt service singleton với service theo phạm vi component

Trong Angular, hai component có thể inject **cùng một class service** nhưng nhận **cùng một instance** hoặc **hai instance khác nhau**, tùy nơi service được cung cấp (*provider scope*). Quyết định này không chỉ ảnh hưởng cách chia sẻ dữ liệu: nó xác định **ai sở hữu RxJS Subject, Signal, cache HTTP, timer, WebSocket và khi nào công việc bất đồng bộ được dọn dẹp**.

Ví dụ, nếu hai cửa sổ soạn thảo cùng inject một service có `BehaviorSubject` lưu nội dung bản nháp và service được cung cấp ở root, bản nháp có thể bị chia sẻ ngoài ý muốn. Ngược lại, nếu một service phiên đăng nhập được cung cấp riêng ở từng component, mỗi nơi có thể nhìn một phiên trạng thái khác nhau. Không có lựa chọn mặc định đúng cho mọi trạng thái: phải xác định **ranh giới chia sẻ và vòng đời dữ liệu** trước khi chọn nơi provide.

Bài thuộc chương **RxJS trong Angular** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái, luồng sự kiện trong Angular bằng Signals, RxJS và NgRx; phối hợp đồng bộ/bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử các lần chuyển trạng thái.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích nghĩa thực tế của **singleton theo injector**, không nhầm với một biến global tồn tại duy nhất trên toàn máy.
2. Phân biệt `@Injectable({ providedIn: 'root' })`, `@Component({ providers: [...] })`, `viewProviders` và `Route.providers`.
3. Dự đoán component cha, con, anh em hoặc hai instance component có chia sẻ một service hay không.
4. Chọn nơi sở hữu state RxJS/Signals phù hợp: toàn ứng dụng, theo feature, hay một phiên giao diện.
5. Giải thích vì sao `AsyncPipe` unsubscribe không nhất thiết phá hủy **service root** hoặc **nguồn dùng chung**.
6. Dùng `DestroyRef` và `takeUntilDestroyed` đúng với injector sở hữu service, không dựa vào việc chuyển route như một sự kiện destroy chắc chắn.
7. Ngăn dữ liệu HTTP/cache từ editor A xuất hiện trong editor B; tránh tạo nhiều request không cần thiết.
8. Kiểm thử số lượng instance, sự cô lập state, việc chia sẻ giữa cha/con và teardown khi component bị hủy.

## 2. “Singleton” trong Angular nghĩa là gì?

Angular có hệ thống **dependency injection phân cấp** (*hierarchical DI*). Injector có thể tạo và ghi nhớ một instance cho từng token mà nó cung cấp. Khi một consumer yêu cầu token, Angular tìm provider theo quy tắc phân giải DI và dùng instance của injector thích hợp.

**Một service là singleton trong một phạm vi injector cụ thể**, không mặc định là một instance duy nhất cho mọi ứng dụng, mọi lần bootstrap hoặc mọi request SSR.

```ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class SessionContext {
  private currentUserId: string | null = null;

  get userId(): string | null {
    return this.currentUserId;
  }

  setUser(id: string | null): void {
    this.currentUserId = id;
  }
}
```

`providedIn: 'root'` đăng ký service để ứng dụng dùng qua **root EnvironmentInjector**. Những component inject `SessionContext` và **không có provider gần hơn ghi đè token này** sẽ dùng cùng instance của root.

```ts
import { Component, inject } from '@angular/core';

@Component({
  selector: 'app-topbar',
  standalone: true,
  template: 'Thanh điều hướng',
})
export class TopbarComponent {
  readonly session = inject(SessionContext);
}

@Component({
  selector: 'app-account-menu',
  standalone: true,
  template: 'Menu tài khoản',
})
export class AccountMenuComponent {
  readonly session = inject(SessionContext);
}
```

Giả sử hai component được render trong cùng ứng dụng và không có provider cấp gần hơn cho `SessionContext`. Khi đó:

```text
Root EnvironmentInjector
└── SessionContext: instance R
    ├── TopbarComponent       -> R
    └── AccountMenuComponent -> R
```

Cập nhật ở một nơi có thể được nơi kia quan sát, nếu state được công khai bằng cơ chế reactive thích hợp. Việc **cùng instance** không tự tạo phản ứng của template khi ta chỉ gán một trường JavaScript tùy ý; muốn UI cập nhật, dùng Signal, Observable, Store hoặc cơ chế change detection đúng.

### 2.1. Một class có thể tồn tại thành nhiều instance

Nếu component cung cấp lại cùng token:

```ts
@Component({
  selector: 'app-isolated-account',
  standalone: true,
  providers: [SessionContext],
  template: 'Vùng có SessionContext riêng',
})
export class IsolatedAccountComponent {
  readonly session = inject(SessionContext);
}
```

Provider trong component tạo một **instance gần hơn** cho cây phù hợp. Component này không dùng root instance của `SessionContext` như hai component trước, mặc dù class và token giống nhau.

Vì vậy, phát biểu “service có `providedIn: 'root'` thì không thể có instance thứ hai” là sai. `providers: [SessionContext]` hoặc một provider ở injector khác có thể tạo instance khác cho cùng token. Mỗi injector có thể giữ instance riêng theo provider đã đăng ký.

### 2.2. “Singleton” không đồng nghĩa global state bất biến

Một root service là chỗ lưu state lâu dài trong phạm vi ứng dụng. Nhưng state có thể thay đổi, cần reset khi đăng xuất, chuyển workspace/tenant hoặc xóa session. Nếu chạy nhiều Angular application độc lập, microfrontend với injector riêng, hoặc server-side rendering có các lần bootstrap/request độc lập, không nên giả định chúng cùng chia sẻ một instance JavaScript.

**Bảo mật không dựa trên DI scope.** Dù service nằm ở root hay component, backend vẫn phải kiểm tra quyền khi trả dữ liệu. Một cache client cấp root không được phép giữ dữ liệu của người dùng trước rồi phát lại cho phiên người dùng mới.

## 3. Những nơi cung cấp service cần biết

| Nơi đăng ký | Phạm vi sử dụng thường gặp | Vòng đời cần dự kiến | Ví dụ phù hợp |
| --- | --- | --- | --- |
| `@Injectable({ providedIn: 'root' })` | Dùng chung qua root injector nếu không bị override. | Gần vòng đời ứng dụng/root injector. | Phiên người dùng, cấu hình chung, cache có key. |
| `@Component({ providers: [S] })` | Một instance tại injector của **mỗi instance component chủ**; view con có thể dùng chung. | Gắn với host component/injector. | Form nháp, trạng thái panel, kết nối chỉ dùng trong một widget. |
| `@Component({ viewProviders: [S] })` | Service cho view của component và view descendants, **ẩn khỏi projected content** theo cơ chế DI. | Gắn với host component/injector. | State nội bộ của view, không muốn component được chiếu vào truy cập. |
| `Route.providers` | Provider qua EnvironmentInjector gắn với một route và phạm vi con. | Do Router quản lý; **không mặc định hủy mỗi lần rời route**. | Cấu hình/feature service dùng trong nhánh route. |
| `ApplicationConfig.providers` / `bootstrapApplication` | Provider ở application environment injector. | Theo injector ứng dụng. | Cấu hình dịch vụ hạ tầng toàn app. |
| TestBed provider/override | Theo injector test đang cấu hình. | Theo cách tạo/hủy TestBed. | Mock, spy, cô lập phụ thuộc trong unit test. |

Hai cấp phân cấp thường gặp là **EnvironmentInjector** (application/route environment) và **ElementInjector** (component/directive). Khi cung cấp ở component, nhà cung cấp gắn với phần tử component; khi cung cấp ở application/route, nó nằm trong phân cấp environment. Angular giải quyết token qua các cấp phân cấp theo ngữ cảnh nơi `inject()` được gọi.

Đừng dùng từ “singleton” một mình trong thiết kế. Hãy viết đầy đủ, chẳng hạn: **một instance trên mỗi root application injector**, **một instance trên mỗi editor host component**, hoặc **một instance được dùng lại trong cùng nhánh route injector**.

## 4. Sơ đồ phân cấp: hai editor và một trạng thái toàn ứng dụng

Giả sử ứng dụng có sidebar và hai editor mở song song:

```mermaid
flowchart TD
    R[Root EnvironmentInjector] --> S[SessionContext - root instance]
    R --> App[App shell]
    App --> Side[Sidebar]
    App --> EA[EditorHost A]
    App --> EB[EditorHost B]
    EA --> DA[DraftFacade instance A]
    EB --> DB[DraftFacade instance B]
    EA --> CA[Child form A]
    EB --> CB[Child form B]
    DA -.-> CA
    DB -.-> CB
    S -. chung .-> Side
    S -. chung .-> EA
    S -. chung .-> EB
```

**Có hai quyết định song song:**

- `SessionContext` cung cấp ở root: sidebar và hai editor đọc cùng phiên user/tenant hiện hành.
- `DraftFacade` cung cấp ở **mỗi EditorHost**: editor A và B có bản nháp, loading và subscription riêng.

Nếu thay `DraftFacade` bằng root service lưu một chuỗi `draftText`, cả hai editor có nguy cơ ghi đè cùng bản nháp. Nếu đặt `SessionContext` trong `providers` của mỗi editor, hai editor có thể bị cô lập trạng thái đáng ra phải nhất quán toàn ứng dụng.

## 5. Ví dụ lỗi: hai component vô tình dùng chung Subject root

Đây là anti-pattern khi bản nháp chỉ nên thuộc một editor:

```ts
import { Injectable } from '@angular/core';
import { BehaviorSubject } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class SharedDraftService {
  private readonly textSubject = new BehaviorSubject('');
  readonly text$ = this.textSubject.asObservable();

  changeText(value: string): void {
    this.textSubject.next(value);
  }
}
```

Hai instance `<app-editor>` inject `SharedDraftService` từ root. Khi editor A gọi `changeText('Bản nháp A')`, editor B cũng nhận emission `'Bản nháp A'`. Đây không phải lỗi RxJS; `BehaviorSubject` làm đúng chức năng multicasting. **Sai là phạm vi sở hữu state**.

### 5.1. Khi nào root vẫn hợp lý?

Root service hợp lý nếu dữ liệu thực sự cần được chia sẻ, chẳng hạn các bộ lọc toàn bộ ứng dụng, trạng thái người dùng hoặc dữ liệu catalog dùng chung. Nếu có nhiều bản nháp độc lập nhưng muốn một root store, dữ liệu phải được **key theo editorId/documentId** và mọi thao tác có khóa đúng; không dùng một Subject `draftText$` duy nhất cho tất cả tài liệu.

Một root store có nhiều entity là thiết kế hợp lệ. Component-scoped facade cũng hợp lệ. Chọn theo yêu cầu chia sẻ, khôi phục trạng thái và định danh nghiệp vụ, không theo khẩu hiệu “mọi state phải ở service root”.

## 6. Mẫu component-scoped service: mỗi host sở hữu một facade

Ta xây `DraftFacade` chỉ quản lý bản nháp và một yêu cầu xác thực nội dung trong **một** editor. Facade không đăng ký ở root, mà do host component cung cấp.

### 6.1. Facade có Observable đọc và phương thức cập nhật

```ts
import { Injectable, OnDestroy } from '@angular/core';
import { BehaviorSubject, Observable, distinctUntilChanged } from 'rxjs';

@Injectable()
export class DraftFacade implements OnDestroy {
  private readonly textSubject = new BehaviorSubject<string>('');

  readonly text$: Observable<string> = this.textSubject.pipe(
    distinctUntilChanged(),
  );

  setText(raw: string): void {
    // Từng editor sở hữu và quyết định chuẩn hóa bản nháp riêng.
    if (raw !== this.textSubject.value) {
      this.textSubject.next(raw);
    }
  }

  reset(): void {
    this.setText('');
  }

  ngOnDestroy(): void {
    // Đóng Subject do facade sở hữu; teardown nguồn khác cần xử lý riêng.
    this.textSubject.complete();
  }
}
```

`@Injectable()` không có `providedIn` nghĩa là class **không tự được provide ở root**. Component muốn inject phải cung cấp `DraftFacade` hoặc nhận provider từ một injector gần hơn.

`textSubject` là private nên component không tự gọi `next` hay `complete`. `text$` là giao diện Observable đọc; việc một component con subscribe rồi unsubscribe không làm kết thúc nguồn của editor khác.

**Giới hạn của `complete`:** Nếu một pipeline có `switchMap` đang giữ inner HTTP/timer, chỉ complete `textSubject` ở outer **không luôn hủy inner hiện tại**. Phải hủy subscription cuối hoặc dùng `takeUntilDestroyed` ở vị trí bao phủ toàn cây. Mục 9 giải thích rõ điều này.

### 6.2. Host cung cấp một facade cho chính nó và các view con

```ts
import { Component, DestroyRef, inject } from '@angular/core';
import { ReactiveFormsModule, FormControl } from '@angular/forms';
import { AsyncPipe } from '@angular/common';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-editor-host',
  standalone: true,
  imports: [AsyncPipe, ReactiveFormsModule],
  providers: [DraftFacade],
  template: `
    <input [formControl]="textInput" />
    <button (click)="textInput.setValue('')">Xóa bản nháp</button>
    <p>Trong editor này: {{ facade.text$ | async }}</p>
  `,
})
export class EditorHostComponent {
  private readonly destroyRef = inject(DestroyRef);
  readonly facade = inject(DraftFacade);
  readonly textInput = new FormControl('', { nonNullable: true });

  constructor() {
    this.textInput.valueChanges.pipe(
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(value => this.facade.setText(value));
  }
}
```

Ở đây `valueChanges` là subscription dài hạn nên được dọn bằng `takeUntilDestroyed(this.destroyRef)` khi host bị hủy. Nút xóa cập nhật chính `FormControl`; form phát giá trị rỗng, rồi facade nhận thay đổi, tránh để input và bản nháp lệch nhau. Có thể tránh subscribe thủ công bằng cách dùng sự kiện form phù hợp hoặc thiết kế facade nhận form state trực tiếp.

Mỗi lần Angular tạo một `EditorHostComponent`, nó tạo **một provider instance `DraftFacade` cho host đó**. Khi render hai editor độc lập `<app-editor-host>`, hai Subject không dùng chung tham chiếu. Khi host editor bị hủy, Angular gọi `ngOnDestroy` của facade do injector host quản lý.

### 6.3. Cha và con có thể **cố ý** dùng chung một facade local

Đặt provider trên host, rồi component con chỉ inject token:

```ts
import { Component, inject } from '@angular/core';

@Component({
  selector: 'app-editor-preview',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    <p>Nội dung trong bản xem trước: {{ facade.text$ | async }}</p>
  `,
})
export class EditorPreviewComponent {
  readonly facade = inject(DraftFacade);
}
```

Nếu `EditorPreviewComponent` nằm trong **view subtree** của `EditorHostComponent` và không provide lại `DraftFacade`, nó nhận **chính instance facade của editor cha**. Một editor B khác có preview B riêng và không bị ảnh hưởng bởi editor A.

Điểm này thường gây hiểu nhầm: **component-scoped không có nghĩa mỗi component con đều có một instance riêng**. Nó là *một instance cho provider ở host*; các descendant đủ điều kiện có thể cùng dùng nó.

### 6.4. Không provide lại cùng token ở mọi component con

Nếu preview tự thêm:

```ts
@Component({
  selector: 'app-editor-preview',
  providers: [DraftFacade], // Không nên nếu cần dùng chung draft của host.
  template: '',
})
export class WrongPreviewComponent {
  readonly facade = inject(DraftFacade);
}
```

thì preview nhận facade **mới**, tách khỏi host. Triệu chứng thường gặp là host gõ nội dung nhưng preview rỗng. Khi debug, hãy xem **provider tree** trước khi nghi ngờ `BehaviorSubject` hoặc `AsyncPipe`.

## 7. `providers` khác `viewProviders` như thế nào?

Cả hai đều khai báo provider tại component, nhưng khác nhau về **khả năng nhìn thấy từ nội dung được chiếu vào** (content projection).

```ts
@Component({
  selector: 'app-secure-panel',
  standalone: true,
  viewProviders: [PanelInternalState],
  template: `
    <app-panel-toolbar />
    <ng-content />
  `,
})
export class SecurePanelComponent {}
```

Ở đây `app-panel-toolbar` thuộc **view được khai báo bởi `SecurePanelComponent`**, nên có thể inject `PanelInternalState` từ `viewProviders` nếu không có provider khác gần hơn. Component được **project** qua `<ng-content>` không được nhìn thấy `viewProviders` của host qua ranh giới này theo hợp đồng DI của Angular.

| Nhu cầu | Chọn |
| --- | --- |
| Host và những view children của nó dùng chung state. | `providers` hoặc `viewProviders`. |
| Muốn projected content cũng có thể truy cập service của host theo quy tắc phân giải DI. | Thường dùng `providers`. |
| Muốn giữ service nội bộ, không công khai qua content projection. | `viewProviders`. |
| Mỗi instance host có state riêng. | Đặt ở host thay vì root. |

Đây là **ranh giới API DI**, không phải cơ chế bảo mật dữ liệu: code frontend vẫn chạy cùng môi trường JavaScript, và quyền truy cập backend vẫn cần xác thực.

Cũng không đồng nhất “projected content” với “mọi descendant trong DOM”. Angular phân biệt **view tree** và **content projection tree**; khi có lỗi inject không tìm thấy provider, cần xem component nào tạo nội dung và nó được chiếu qua ranh giới nào.

## 8. Service ở route: phạm vi chia sẻ không đồng nghĩa tự reset mỗi lần điều hướng

Angular Router cho phép đăng ký provider trên một route:

```ts
import { Routes } from '@angular/router';

export const routes: Routes = [
  {
    path: 'workspace',
    providers: [WorkspaceFeatureFacade],
    children: [
      { path: 'list', loadComponent: () => import('./list.page').then(m => m.ListPage) },
      { path: 'detail/:id', loadComponent: () => import('./detail.page').then(m => m.DetailPage) },
    ],
  },
];
```

`WorkspaceFeatureFacade` là service giả định đã được khai báo với `@Injectable()` và phụ thuộc phù hợp. Các component trong route tree có thể dùng cùng instance của injector route tương ứng, trừ khi bị override ở cấp gần hơn.

**Cảnh báo quan trọng:** Không nên viết “rời `/workspace` chắc chắn Angular sẽ hủy route-scoped service ngay”. Vòng đời route EnvironmentInjector do Router và chiến lược reuse quản lý; injector có thể được giữ lại sau điều hướng. Nếu yêu cầu nghiệp vụ là **mỗi lần mount editor phải có state sạch và cleanup chắc chắn khi editor bị hủy**, provider ở chính editor component thường cho hợp đồng vòng đời dễ dự đoán hơn.

Tương tự, khi chỉ đổi tham số `/detail/A` sang `/detail/B`, Angular có thể **tái sử dụng cùng component instance** cho route tương ứng. Khi đó component-scoped service **cũng có thể được tái sử dụng**, không tự reset theo sự thay đổi tham số. Cần subscribe `paramMap` và dùng `switchMap`/hành động reset dựa trên ID.

### 8.1. Bảng quyết định theo vòng đời cần thiết

| Cần chia sẻ đến đâu? | Scope ứng viên | Rủi ro nếu chọn sai |
| --- | --- | --- |
| Toàn ứng dụng, qua nhiều route. | Root/application service hoặc Store. | Local provider làm tách state không mong muốn. |
| Một cụm màn hình cùng feature. | Route/feature injector hoặc Store feature. | Coi route injector như “tự hủy khi navigate” có thể để state lâu hơn dự kiến. |
| Một lần xuất hiện của form/editor/widget. | `providers` tại host component. | Root provider khiến các editor độc lập dẫm lên nhau. |
| Một view và view descendants, không muốn expose cho projected content. | `viewProviders`. | Inject từ projected content có thể không thấy provider. |
| Một bản nháp cần sống sau khi đóng editor để khôi phục. | Root key-value store, NgRx hoặc lưu bền vững. | Component provider bị hủy làm mất bản nháp nếu không persist. |

## 9. RxJS và vòng đời: state thuộc injector nào?

Một service root thường tồn tại lâu hơn các component. Nếu root service tự subscribe một timer hoặc socket trong constructor, nó có thể tiếp tục chạy sau khi mọi view đã rời đi. Nếu tương tự được provide ở component, vòng đời tự nhiên gần với view hơn, nhưng **chỉ đúng khi việc subscription được dọn theo owner**.

### 9.1. `DestroyRef` trong service mang scope mà service được tạo

```ts
import { DestroyRef, Injectable, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { interval, tap } from 'rxjs';

@Injectable()
export class LocalHeartbeatFacade {
  private readonly destroyRef = inject(DestroyRef);

  constructor() {
    interval(1000).pipe(
      tap(value => console.debug('heartbeat', value)),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe();
  }
}
```

Nếu `LocalHeartbeatFacade` được cung cấp ở **component host**, việc hủy host sẽ kích hoạt `DestroyRef` gắn với phạm vi đó và ngắt timer. Nếu cùng service được cung cấp ở **root**, `DestroyRef` có vòng đời rộng hơn; timer không dừng chỉ vì một component tiêu thụ đã rời đi.

Ví dụ minh họa một **side effect chủ động** trong service. Trong ứng dụng thực tế, nếu timer chỉ cần thiết khi có người xem, tốt hơn là công khai một Observable và cho `AsyncPipe`/`toSignal` quyết định khi nào subscribe, thay vì bắt đầu timer vô điều kiện mỗi lần service được tạo.

`takeUntilDestroyed` cần được đặt ở vị trí **bao phủ tất cả các inner Observable cần hủy**. Đặt nó trước `switchMap` có thể chỉ hoàn tất outer trong khi inner chưa kết thúc. Điều đó đúng bất kể service thuộc root hay component.

### 9.2. Service hủy nhưng có inner còn hoạt động?

Ví dụ dễ lỗi:

```ts
id$.pipe(
  takeUntilDestroyed(destroyRef),
  switchMap(id => api.getById(id)),
).subscribe();
```

Nếu context bị hủy, `takeUntilDestroyed` hoàn tất luồng `id$` phía trước `switchMap`. Với inner chưa complete, output cuối vẫn có thể đợi inner; request chưa chắc bị hủy. Đặt cleanup ở cuối:

```ts
id$.pipe(
  switchMap(id => api.getById(id)),
  takeUntilDestroyed(destroyRef),
).subscribe();
```

`id$`, `destroyRef` và `api` là biến/hàm giả định tồn tại trong phạm vi minh họa. `switchMap` còn đảm nhiệm hủy request cũ khi ID mới xuất hiện; `takeUntilDestroyed` đảm nhiệm hủy toàn pipeline khi owner bị destroy.

### 9.3. `complete` Subject không thay thế cleanup subscription

```ts
ngOnDestroy(): void {
  this.commandSubject.complete();
}
```

Điều này khiến các subscriber trực tiếp vào Subject nhận `complete`, nhưng không đảm bảo **mọi request inner** của một pipeline `switchMap` đã được hủy. Nếu service tự mở subscription vào HTTP, timer hoặc WebSocket, cần gắn cleanup tại **subscription cuối** hoặc đưa chúng vào `DestroyRef`/teardown của producer.

## 10. HTTP, cache và `shareReplay` dưới các scope khác nhau

Tưởng tượng hai component con trong cùng editor đọc một endpoint gợi ý từ xa.

### 10.1. Cùng Observable trong một facade = có thể chia sẻ một upstream

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, shareReplay } from 'rxjs';

interface Suggestion {
  readonly id: string;
  readonly label: string;
}

@Injectable()
export class SuggestionsFacade {
  private readonly http = inject(HttpClient);

  readonly suggestions$: Observable<readonly Suggestion[]> =
    this.http.get<readonly Suggestion[]>('/api/suggestions').pipe(
      shareReplay({ bufferSize: 1, refCount: true }),
    );
}
```

Nếu hai view children của **cùng host editor** inject cùng `SuggestionsFacade` instance rồi subscribe vào `suggestions$`, họ dùng **cùng Observable instance** và có thể chia sẻ một HTTP request.

Nếu host A và host B mỗi bên provide một `SuggestionsFacade` riêng, mỗi host có một Observable instance riêng, nên có thể gọi **hai request** cho cùng endpoint. Đây là hành vi hợp lý nếu cần cô lập dữ liệu theo editor/phiên làm việc, nhưng có thể không tối ưu nếu catalog thực sự dùng chung.

Nếu dữ liệu là catalog chung, thường nên đưa **API/cache đã key đúng** lên một service scope rộng hơn và chỉ giữ UI state tại component.

### 10.2. `refCount` không đồng nghĩa với vòng đời service

`shareReplay({ bufferSize: 1, refCount: true })` có thể ngắt upstream **đang hoạt động** khi subscriber cuối rời đi. Nhưng với HTTP đã complete, kết quả replay có thể được giữ trong Observable instance cho người đăng ký sau; `refCount: true` không tự bắt buộc tạo request mới sau complete.

Quan hệ của ba yếu tố cần tách:

- **DI scope** quyết định vòng đời và danh tính `SuggestionsFacade` instance.
- **Observable instance + shareReplay** quyết định có dùng chung request/cache không.
- **Subscription count/refCount** quyết định có giữ upstream đang chạy hay ngắt nó.

Một root singleton **không tự làm hai lần gọi method tạo Observable mới thành một request**:

```ts
getSuggestions(): Observable<readonly Suggestion[]> {
  return this.http.get<readonly Suggestion[]>('/api/suggestions').pipe(
    shareReplay({ bufferSize: 1, refCount: true }),
  );
}
```

Mỗi lần gọi `getSuggestions()` tạo Observable mới và cache riêng. Nếu thực sự muốn chia sẻ, hãy giữ Observable trên field hoặc cache theo khóa. Ngược lại, một component-scoped facade vẫn có thể dùng **root API cache** khi muốn tái sử dụng dữ liệu giữa các host.

### 10.3. Trường hợp cần cleanup khi chuyển ID

Nếu service giữ stream tìm theo ID:

```ts
readonly product$ = this.selectedId$.pipe(
  distinctUntilChanged(),
  switchMap(id => this.api.getById(id)),
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

`selectedId$` là Observable ID hiện hành do facade sở hữu. Khi ID đổi, `switchMap` ngắt request cũ; khi consumer cuối ngừng nghe, `shareReplay` có thể teardown upstream nếu nguồn còn sống dài hạn. Nhưng nếu service ở root và có consumer khác vẫn subscribe, thao tác rời đi của một component không ngắt request hiện hành cho tất cả mọi người.

**Quyết định:** Nếu hai editor phải theo hai `selectedId` khác nhau, không dùng một `selectedId$` root duy nhất; cho mỗi editor một facade riêng hoặc mô hình store keyed theo editor ID.

## 11. Angular Signals: cùng quy tắc scope, khác giao thức vòng đời

Signals lưu trạng thái đồng bộ trong object sở hữu chúng. Nếu Signal được khai báo trong service root, mọi consumer inject root instance đọc **cùng Signal**. Nếu Signal được khai báo trong component-scoped service, mỗi host có Signal riêng.

```ts
import { Injectable, computed, signal } from '@angular/core';

@Injectable()
export class EditorSignalState {
  private readonly textState = signal('');
  private readonly dirtyState = signal(false);

  readonly text = this.textState.asReadonly();
  readonly dirty = this.dirtyState.asReadonly();

  readonly characterCount = computed(() => this.text().length);

  changeText(text: string): void {
    this.textState.set(text);
    this.dirtyState.set(true);
  }

  reset(): void {
    this.textState.set('');
    this.dirtyState.set(false);
  }
}
```

Khi host dùng `providers: [EditorSignalState]`, hai instance editor có `textState` độc lập. Khi chuyển sang `providedIn: 'root'` và bỏ local provider, hai editor có thể nhìn cùng một bản nháp nếu không có key.

**Khác với Observable:** Signal không có notification `complete`/`error` và không có một `unsubscribe()` của việc đọc `text()`. Nó thuộc state đồng bộ; các side effect bất đồng bộ như HTTP, `toSignal`, `effect` hoặc polling mới có vòng đời phụ thuộc context mà chúng được tạo.

### 11.1. `toSignal` subscribe vào Observable theo context tạo nó

```ts
import { toSignal } from '@angular/core/rxjs-interop';

// Ví dụ trong component có injection context:
readonly suggestions = toSignal(this.facade.suggestions$, {
  initialValue: [] as readonly Suggestion[],
});
```

`toSignal` **subscribe ngay khi được tạo**. Nếu tạo nó trong component, subscription mặc định được dọn khi context component bị hủy. Nếu tạo trong root service, subscription có thể sống lâu theo root service. DI scope của service phát Observable và DI context của nơi gọi `toSignal` **có thể khác nhau**.

Không tạo `toSignal` bên trong `computed` hoặc event handler để đọc Observable lặp lại: có thể tạo nhiều subscription hoặc gặp lỗi injection context. Chỉ chuyển đổi một lần ở owner hợp lý. Nếu chỉ muốn render Observable, `AsyncPipe` thường là giải pháp đơn giản và tự quản lý cleanup.

## 12. NgRx: Store root, feature state và component-local state

Trong ứng dụng đã dùng NgRx, Store thường làm **nguồn sự thật được chia sẻ** ở cấp ứng dụng/feature. Component đọc selector, dispatch action; state không tự mất đi chỉ vì một component unsubscribe selector.

```ts
import { Store } from '@ngrx/store';
import { Component, inject } from '@angular/core';

@Component({
  selector: 'app-global-notification-count',
  standalone: true,
  template: 'Số thông báo: {{ unreadCount() }}',
})
export class GlobalNotificationCountComponent {
  private readonly store = inject(Store);

  readonly unreadCount = this.store.selectSignal(selectUnreadCount);
}
```

`selectUnreadCount` được giả định đã định nghĩa trong feature. Đây là ví dụ về **dữ liệu nên dùng chung**: nhiều nơi có thể cần cùng một số thông báo chưa đọc.

Nhưng bản nháp của một editor thường chỉ cần sống trong một instance UI. Có thể chọn:

- Component-scoped facade với `signal` hoặc `BehaviorSubject` để quản lý state ngắn hạn.
- ComponentStore hoặc SignalStore của NgRx **được provide theo host component**, nếu dự án dùng các API đó và cần cấu trúc state/effects rõ hơn.
- Root Store lưu state theo `editorId` nếu bản nháp phải sống qua điều hướng, cần khôi phục, hoặc có nhiều nơi cùng thao tác trên một tài liệu.

`provideState(...)` tại route làm tính năng NgRx được cấu hình trong một phạm vi DI phù hợp, nhưng không đồng nghĩa mọi state trong Store tự reset ngay khi rời route. Phải xác định vòng đời reducer/feature registration và action reset theo phiên bản NgRx/Router đang dùng.

**Không tạo hai nguồn sự thật** bằng cách lưu cùng bản nháp vào root Store rồi giữ một `BehaviorSubject` khác trong editor mà cả hai đều có quyền cập nhật không kiểm soát. Hoặc chọn một owner, hoặc xác định rõ hướng đồng bộ và trách nhiệm mỗi lớp.

## 13. Quyết định dựa trên trạng thái cần chia sẻ, không theo thói quen provide

| Dữ liệu hoặc tác vụ | Owner đề xuất | Lý do |
| --- | --- | --- |
| User đăng nhập và vai trò hiển thị toàn ứng dụng | Root session service/Store | Nhiều màn hình cần cùng một ngữ cảnh; reset khi logout. |
| API catalog tương đối tĩnh và được nhiều màn hình dùng | Root keyed cache hoặc query cache | Tránh request trùng; cần TTL/invalidation và phân vùng user/tenant. |
| Bản nháp của một editor có thể mở nhiều phiên | Component-scoped facade hoặc Store keyed theo editorId | Không để bản nháp A ghi đè B. |
| Tình trạng mở/đóng popup trong một widget | Component state/Signal hoặc local service | Không cần chia sẻ toàn ứng dụng. |
| WebSocket của một phiên gọi/video riêng | Provider tại host phiên hoặc service có explicit session key | Vòng đời kết nối gắn với phiên, tránh connection sống ngoài màn hình. |
| Event bus thông báo toàn ứng dụng | Root service có kênh đọc rõ ràng | Nhiều nơi cần sự kiện chung; producer sở hữu nguồn. |
| Bộ lọc chỉ một màn hình sử dụng | FormControl/Signal của component hoặc local facade | Không làm các tab khác đổi filter ngoài ý muốn. |
| Bộ lọc cần khôi phục khi quay lại từ chi tiết | URL query params hoặc store phù hợp | Cần persistence vượt quá vòng đời một view. |
| Polling cho một job đang mở | Component/feature owner; `switchMap` theo jobId | Dừng hoặc đổi request theo ngữ cảnh hiện tại. |

Với dữ liệu nhạy cảm, luôn phân vùng key cache và xóa khi thay đổi quyền/phiên. **Component-scoped service không phải boundary bảo mật**, chỉ là ranh giới ownership ở client.

## 14. Những lỗi triển khai thường gặp

| Mẫu dễ lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `providedIn: 'root'` cho mọi form draft | Các instance UI độc lập chia sẻ một Subject/Signal. | Provider theo editor host hoặc root state keyed theo ID. |
| Đặt cùng `providers: [DraftFacade]` ở host **và tất cả child** | Mỗi child nhận facade khác, preview không theo bản nháp host. | Provide một lần ở host, child chỉ inject. |
| Thêm `providers: [SessionContext]` ở feature khi đã có root session | Tạo session instance bị shadow, state toàn app không nhất quán. | Chỉ provide ở root nếu cần một session chung. |
| Coi `Route.providers` là service được hủy ngay mỗi khi navigate | Có thể rò kỳ vọng reset và giữ state lâu hơn dự kiến. | Đặt ở component nếu cần teardown lúc view bị hủy. |
| Tưởng đổi `:id` route luôn destroy component | Service local có thể giữ dữ liệu ID trước. | Quan sát `paramMap`, hủy request bằng `switchMap` và reset state theo ID. |
| Cho rằng `ngOnDestroy` Subject sẽ tự hủy mọi inner | Timer/HTTP inner có thể còn chạy nếu outer complete. | Dọn subscription cuối hoặc `takeUntilDestroyed` sau higher-order operator. |
| Root service subscribe timer trong constructor không có policy dừng | Timer tiếp tục ngoài nhu cầu của UI. | Lazy stream, `refCount` hoặc explicit stop/owner. |
| Mỗi lần gọi method trả `http.get().pipe(shareReplay(...))` | Nhiều Observable instance, nhiều request/cache trùng. | Field hoặc cache theo khóa trong owner phù hợp. |
| Component scoped state nhưng cần giữ draft sau khi đóng | Destroy mất bản nháp. | Persist trong Store/keyed service, URL hoặc storage phù hợp. |
| Chỉ thêm `takeUntilDestroyed` trước `switchMap` | Hủy outer nhưng inner hiện tại vẫn có thể sống. | Đặt cleanup cuối scope có inner. |
| Dùng `toSignal` trong root rồi tin view đóng sẽ dọn nó | Subscription có thể sống theo root. | Tạo cầu nối trong component hoặc explicit cleanup. |
| Dùng `shareReplay({ refCount: false })` trên socket dài hạn | Upstream có thể tiếp tục dù không còn consumer. | Chọn refCount/stop strategy rõ ràng. |
| Dựa vào local provider để bảo vệ dữ liệu khỏi user khác | Không phải ranh giới authorization. | Backend xác thực; cache theo scope và reset khi đổi phiên. |

## 15. Kiểm thử DI scope và vòng đời: đừng chỉ assert giá trị

Unit test phải chứng minh **hai object có cùng danh tính hay không** và **cùng hoặc khác state**. Với subscription, cần test cả **teardown thực sự** thay vì chỉ kiểm tra màn hình không còn hiển thị.

### 15.1. Root service: cùng instance trong một TestBed injector

```ts
import { TestBed } from '@angular/core/testing';

describe('SessionContext root scope', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({});
  });

  it('trả cùng instance khi inject hai lần từ root test injector', () => {
    const first = TestBed.inject(SessionContext);
    const second = TestBed.inject(SessionContext);

    expect(first).toBe(second);

    first.setUser('user-a');
    expect(second.userId).toBe('user-a');
  });
});
```

Test này chứng minh phạm vi instance **trong một TestBed configuration**, không chứng minh mọi Angular app đều cùng một object.

### 15.2. Hai host component: hai facade riêng

Giả sử dùng `EditorHostComponent` ở mục 6 với `providers: [DraftFacade]`:

```ts
import { TestBed } from '@angular/core/testing';

describe('DraftFacade component scope', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [EditorHostComponent],
    });
  });

  it('mỗi host có facade riêng và state không giao thoa', () => {
    const editorA = TestBed.createComponent(EditorHostComponent);
    const editorB = TestBed.createComponent(EditorHostComponent);

    const a = editorA.debugElement.injector.get(DraftFacade);
    const b = editorB.debugElement.injector.get(DraftFacade);

    expect(a).not.toBe(b);

    const valuesA: string[] = [];
    const valuesB: string[] = [];
    const subA = a.text$.subscribe(value => valuesA.push(value));
    const subB = b.text$.subscribe(value => valuesB.push(value));

    a.setText('Bản nháp A');
    expect(valuesA).toEqual(['', 'Bản nháp A']);
    expect(valuesB).toEqual(['']);

    b.setText('Bản nháp B');
    expect(valuesA).toEqual(['', 'Bản nháp A']);
    expect(valuesB).toEqual(['', 'Bản nháp B']);

    subA.unsubscribe();
    subB.unsubscribe();
    editorA.destroy();
    editorB.destroy();
  });
});
```

Nếu bỏ `providers: [DraftFacade]` khỏi host và không provide ở nơi khác, inject sẽ thất bại vì `@Injectable()` không tự đăng ký ở root. Nếu thay bằng `providedIn: 'root'` và bỏ local provider, hai host sẽ nhận cùng instance theo root injector; test `a !== b` giúp phát hiện thay đổi scope ngoài ý muốn.

### 15.3. Test host và child chia sẻ cùng một instance

Có thể kiểm tra bằng TestBed và `By.directive` khi view host render child thực:

```ts
import { By } from '@angular/platform-browser';

// Giả định EditorHostComponent template có <app-editor-preview />
// và đã import EditorPreviewComponent trong decorator.
const fixture = TestBed.createComponent(EditorHostComponent);
fixture.detectChanges();

const hostFacade = fixture.debugElement.injector.get(DraftFacade);
const preview = fixture.debugElement.query(
  By.directive(EditorPreviewComponent),
);
const childFacade = preview.injector.get(DraftFacade);

expect(childFacade).toBe(hostFacade);
fixture.destroy();
```

Đây là đoạn kiểm thử minh họa cho **phiên bản host có render preview**; template ở mục 6.2 chưa chứa preview nên cần bổ sung component con trước khi chạy test này. Nếu preview tự provide lại token, phép so sánh danh tính sẽ thất bại và chỉ ra đúng vấn đề phân cấp DI.

### 15.4. Test vòng đời: hủy một editor không hủy editor khác

Dùng spy cho hook của facade:

```ts
it('destroy host A chỉ dọn facade A', () => {
  const editorA = TestBed.createComponent(EditorHostComponent);
  const editorB = TestBed.createComponent(EditorHostComponent);

  const a = editorA.debugElement.injector.get(DraftFacade);
  const b = editorB.debugElement.injector.get(DraftFacade);
  const destroyA = spyOn(a, 'ngOnDestroy').and.callThrough();
  const destroyB = spyOn(b, 'ngOnDestroy').and.callThrough();

  editorA.destroy();

  expect(destroyA).toHaveBeenCalledTimes(1);
  expect(destroyB).not.toHaveBeenCalled();

  const valuesB: string[] = [];
  const subB = b.text$.subscribe(value => valuesB.push(value));
  b.setText('Vẫn hoạt động');

  expect(valuesB).toEqual(['', 'Vẫn hoạt động']);

  subB.unsubscribe();
  editorB.destroy();
  expect(destroyB).toHaveBeenCalledTimes(1);
});
```

Khi service tự mở HTTP/timer trong constructor, nên kiểm tra teardown của chính subscription bằng spy, fake API hoặc `HttpTestingController`. Chỉ xác nhận `ngOnDestroy` chạy chưa đủ để chứng minh **inner HTTP/timer đã dừng** nếu pipeline bị đặt cleanup sai chỗ.

### 15.5. Test HTTP: hai scope, số request khác nhau

Đối với `SuggestionsFacade`:

- Hai component con chia sẻ **cùng facade instance** và subscribe vào cùng `suggestions$` khi request chưa xong: kỳ vọng **một** HTTP request.
- Hai host editor **khác nhau**, mỗi host provide `SuggestionsFacade` riêng: có thể có **hai** HTTP request.
- Nếu thay bằng root keyed cache và cả hai cùng khóa/tài khoản: có thể chia sẻ **một** HTTP request dù UI state vẫn local.
- Nếu request của editor A còn chờ lúc A bị hủy, subscription của A phải được unsubscribe; editor B không bị ảnh hưởng.

Ví dụ giả lập teardown không cần backend thật:

```ts
import { Observable, finalize } from 'rxjs';

function fakeStream(
  label: string,
  released: string[],
): Observable<string> {
  return new Observable<string>(subscriber => {
    subscriber.next(label);
    return () => { released.push(label); };
  });
}

const released: string[] = [];
const a = fakeStream('A', released).subscribe();
const b = fakeStream('B', released).subscribe();

a.unsubscribe();
expect(released).toEqual(['A']); // B vẫn có subscription riêng.

b.unsubscribe();
expect(released).toEqual(['A', 'B']);
```

Test này chỉ kiểm tra hợp đồng teardown của Observable giả; trong integration test thực, kết hợp fixture của component-scoped provider với `HttpTestingController` để xác nhận `TestRequest.cancelled` khi view bị hủy lúc HTTP còn chờ. Hủy client không chứng minh backend đã rollback công việc.

## 16. Bài thực hành: hai bảng chỉnh sửa và một phiên người dùng

Một trang Angular cho phép mở **hai bảng chỉnh sửa sản phẩm song song**, `Editor A` và `Editor B`. Mỗi bảng có:

- ID sản phẩm đang chọn và bản nháp tên;
- request tìm gợi ý sau khi nhập từ khóa;
- checkbox chỉ hiện sản phẩm còn hàng;
- trạng thái `idle/loading/ready/error` của lần tìm hiện hành.

Thanh điều hướng ngoài hai editor hiển thị user hiện tại và số thông báo chưa đọc. Người dùng có thể đóng một editor, đổi ID sản phẩm trong editor còn lại hoặc đăng xuất.

Dữ kiện minh họa:

| Mốc | Hành động | Hành vi mong đợi |
| --- | --- | --- |
| `t0` | Mở Editor A với sản phẩm `P-01`. | Có state bản nháp A riêng; request A#1 có thể bắt đầu. |
| `t1` | Mở Editor B với sản phẩm `P-02`. | Có bản nháp B riêng; không ghi đè bản nháp A. |
| `t2` | A nhập từ khóa `bàn` rồi B nhập `chuột`. | Mỗi editor giữ truy vấn hiện hành; request cũ trong cùng editor bị hủy khi truy vấn đổi. |
| `t3` | Đóng Editor A khi HTTP A còn chờ. | Dọn subscription A; B và session root tiếp tục hoạt động. |
| `t4` | B đổi từ `P-02` sang `P-03` mà host B vẫn tồn tại. | Hủy request `P-02`, cập nhật state theo `P-03`; không chờ `ngOnDestroy`. |
| `t5` | User đăng xuất. | Reset/invalidate dữ liệu nhạy cảm cấp root theo phiên, không để cache user cũ tái xuất hiện. |

Các mốc thể hiện thứ tự sự kiện, không áp đặt thời lượng thực tế của HTTP.

**Yêu cầu:**

1. Chọn scope cho `SessionContext`, bộ đếm thông báo, `DraftFacade`, và cache gợi ý dùng chung; giải thích bằng **owner và vòng đời**.
2. Vẽ cây injector root → Editor A/Editor B → preview con; chỉ rõ hai preview có dùng cùng facade không.
3. Viết `DraftFacade` có Subject hoặc Signal private, API đọc chỉ công khai, cùng phương thức cập nhật nghiệp vụ. Đảm bảo bản nháp A không thay đổi khi B nhập.
4. Viết luồng tìm kiếm dùng `debounceTime`, `distinctUntilChanged`, `switchMap`, `catchError`, `startWith`; state mang `editorId`/`productId` để response không bị gắn sai khóa.
5. Khi đóng A ở `t3`, xác định nguồn nào bị dọn bởi `AsyncPipe`, nguồn nào cần `takeUntilDestroyed` và vì sao service root không bị hủy.
6. Khi B đổi ID ở `t4`, chứng minh không nên chỉ dựa vào `ngOnDestroy`: component có thể được giữ nguyên; cần `switchMap` hoặc tương đương.
7. Thiết kế tối thiểu bốn test: hai host không cùng instance, host và child cùng instance, hủy A không hủy B, đổi ID B không nhận kết quả ID cũ.
8. Nếu sản phẩm muốn **giữ bản nháp sau khi đóng editor**, đề xuất chuyển state sang root keyed Store hoặc storage, không chỉ thay provider mà quên định danh editor.

### Gợi ý tự đối chiếu

`SessionContext` và dữ liệu thông báo toàn ứng dụng thường dùng root Store/service. `DraftFacade` của một editor thường provide trên host component để độc lập; preview là view child inject cùng facade nếu không có provider gần hơn. Cache catalog có thể dùng root service **key theo user/tenant và query** nhưng trạng thái filter và loading của editor vẫn local. Đóng A ngắt subscription của A và hủy facade A; B dùng facade B vẫn hoạt động. Đổi ID trong B phải hủy request cũ trong lúc host chưa bị destroy. Logout cần reset/invalidate state và cache phiên, không dựa vào việc hủy các component con.

## 17. Checklist khi review phạm vi service

- [ ] Đã nêu phạm vi chính xác: root injector, route injector hay host component injector; không chỉ viết “singleton”.
- [ ] State dùng chung thực sự được provide ở phạm vi chung; state riêng của từng widget không vô tình nằm ở root.
- [ ] Không provide lại token ở child nếu child cần đọc cùng instance của host.
- [ ] Đã phân biệt `providers` và `viewProviders` khi có `ng-content`.
- [ ] Không giả định route provider hoặc component sẽ bị destroy mỗi lần tham số URL thay đổi.
- [ ] Với manual subscription, cleanup theo đúng `DestroyRef` và đặt sau higher-order operator tạo inner.
- [ ] Với template, ưu tiên `AsyncPipe`; với Signal bridge, cân nhắc context của `toSignal`.
- [ ] Service root có chính sách stop/refresh/invalidation nếu tự sở hữu timer, socket hoặc cache dài hạn.
- [ ] Cache và HTTP được chia sẻ bằng **Observable instance**/key phù hợp, không chỉ dựa vào việc class là singleton.
- [ ] NgRx Store/SignalStore/ComponentStore có owner rõ ràng, tránh hai nguồn sự thật.
- [ ] Test xác minh danh tính instance, state độc lập, teardown và số HTTP request thật.
- [ ] Logout/chuyển tài khoản dọn đúng cache và trạng thái nhạy cảm; backend vẫn kiểm tra authorization.

**Ghi nhớ:** Trong Angular, service không chỉ là nơi đặt code; **provider scope quyết định nơi sở hữu state và vòng đời tài nguyên**. Root service phù hợp với dữ liệu dùng chung lâu dài, component-scoped service phù hợp với phiên UI độc lập, route service phù hợp với phạm vi feature nhưng không tự bảo đảm reset sau mỗi lần điều hướng. Khi kết hợp với RxJS/Signals/NgRx, hãy kiểm soát thêm vòng đời subscription và danh tính cache để không để state rò giữa các editor hoặc tài nguyên tiếp tục chạy ngoài phạm vi mong muốn.
