# Xác định phạm vi ComponentStore trong codebase đang sử dụng

> **Chương:** NgRx ComponentStore  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Một codebase Angular có thể đồng thời dùng `@ngrx/store` cho trạng thái toàn ứng dụng, `@ngrx/component-store` cho một màn hình nhiều thao tác bất đồng bộ, và Angular Signals hoặc NgRx SignalStore cho những phần mới. Khi kế thừa code, câu hỏi đầu tiên không phải “nên thay tất cả bằng thư viện nào?”, mà là: **ComponentStore hiện được sử dụng ở đâu, instance nào sở hữu state, ai có thể đọc/cập nhật state ấy và instance tồn tại trong bao lâu?**

Chẳng hạn, một bảng đơn thuê có bộ lọc, trang hiện tại, selection và request HTTP. Nếu `RentalsPageStore` được đặt tại `providers` của component trang, mỗi trang hoặc tab tương ứng có thể sở hữu trạng thái riêng. Nếu nó được cung cấp ở root, hai màn hình có thể chia sẻ cùng query, khiến một lần lọc ở màn B vô tình thay dữ liệu màn A. Ngược lại, nếu mỗi component con đều khai báo provider riêng, bảng và sidebar tưởng dùng chung state lại có **hai instance** khác nhau.

Bài này cung cấp **quy trình nhận diện, lập bản đồ phạm vi và ra quyết định** khi gặp NgRx ComponentStore trong codebase. Sau đó là một ví dụ đầy đủ với `ComponentStore<State>`, `select()`, `selectSignal()`, `updater()`, `effect()`, HTTP và kiểm thử để người học thấy scope ảnh hưởng trực tiếp tới ownership của luồng phản ứng.

> **Giới hạn phạm vi:** Bài được soạn như một hướng dẫn **cách kiểm tra codebase**, không phải báo cáo đã audit một repository thực tế. Chúng ta chưa đọc `package.json`, các component, routes hay providers của một dự án đang chạy; vì vậy không khẳng định dự án cụ thể đang cài phiên bản nào hoặc có những ComponentStore nào. Các lệnh tìm kiếm trong bài là **bước người học thực hiện tại repository được phép truy cập**, không phải lệnh đã chạy trong quá trình viết bài. Khi tích hợp, phải đối chiếu typings/API với phiên bản NgRx thực tế.

## 1. ComponentStore là gì?

**NgRx ComponentStore** là một thư viện quản lý **local/component state** theo RxJS. Một class kế thừa `ComponentStore<TState>`, sở hữu một snapshot state, cung cấp các phép đọc qua Observable/Signal, cập nhật qua updater và thực hiện side effect qua một effect có vòng đời được quản lý.

```ts
import { Injectable } from '@angular/core';
import { ComponentStore } from '@ngrx/component-store';

interface CounterState {
  readonly count: number;
}

@Injectable()
export class CounterStore extends ComponentStore<CounterState> {
  constructor() {
    super({ count: 0 });
  }

  readonly count$ = this.select(state => state.count);

  readonly count = this.selectSignal(state => state.count);

  readonly increment = this.updater(state => ({
    ...state,
    count: state.count + 1
  }));
}
```

Component đọc:

```ts
const store = inject(CounterStore);
store.increment();

// Trong code component, đọc qua Observable:
// store.count$ | async

// Hoặc qua Signal khi API version hỗ trợ:
const current = store.count();
```

Điểm cốt lõi: `count$` và `count` đều là **cách nhìn từ cùng một instance**. `increment()` tác động lên state của instance ấy. Việc code ở hai component có gọi cùng tên class `CounterStore` **không chứng minh** họ dùng chung instance; điều đó phụ thuộc **Angular dependency injection (DI)**.

### So sánh nhanh các giải pháp có tên gần nhau

| Công cụ | Khai báo | Phạm vi thường dùng | Cơ chế cập nhật và phản ứng |
| --- | --- | --- | --- |
| NgRx Store | `provideStore()`, action/reducer | Trạng thái chia sẻ/global hoặc feature | Dispatch action → reducer; `select()`/`selectSignal()` |
| NgRx ComponentStore | `class X extends ComponentStore<S>` | State của component/route/feature instance | `updater()`, `patchState()`, `effect()`; Observable và `selectSignal()` |
| NgRx SignalStore | `signalStore(withState(), withComputed(), withMethods())` | Local hoặc global tùy provider | `patchState()`, Signal/computed, RxJS integration khi cần |
| Angular service + Signals | `signal()`/`computed()` trong service | Từ component đến root tùy provider | Method của service gọi `set/update` |

NgRx ComponentStore **không phải** NgRx Store được thu nhỏ bằng cách dùng ít reducer hơn. ComponentStore **không yêu cầu** action/reducer cho từng state change. `effect()` của ComponentStore cũng không phải class Effect đăng ký bằng `provideEffects()` của NgRx Store.

## 2. “Phạm vi” có ít nhất bốn nghĩa cần tách

Khi nghe “ComponentStore dùng ở phạm vi nào?”, người kế thừa codebase nên xác minh bốn câu hỏi:

1. **Vị trí mã:** store được định nghĩa trong package/feature/thư mục nào; có import tại những component, facade, route hoặc service nào?
2. **DI scope:** provider nào tạo instance; instance sống theo component, route, root hay injector tùy biến?
3. **State ownership:** dữ liệu nào thuộc riêng UI cục bộ, dữ liệu nào là dữ kiện chia sẻ toàn ứng dụng; có sao chép giữa global Store và ComponentStore không?
4. **Async ownership:** ai kích hoạt HTTP, cache, cancellation, cleanup, retry và tránh hai nguồn tải trùng?

Không được đánh đồng:

```text
Tên file nằm trong /shared/
             ≠ provider root

Class có @Injectable()
             ≠ tự động là singleton

Hai component inject cùng tên service
             ≠ cùng instance nếu có provider override

ComponentStore sống theo component
             ≠ state chỉ chứa dữ liệu của đúng component class đó
```

Trong Angular, **injector gần nơi sử dụng nhất** có provider tương ứng quyết định instance. State đi theo vòng đời **injector** sở hữu provider, chứ không được quyết định bởi tên thư mục.

## 3. Quy trình rà soát một codebase đang sử dụng

Trước khi đổi cấu trúc hoặc thêm store mới, lập **inventory**. Chỉ tìm trong source code mà bạn được phép truy cập; bỏ thư mục sinh ra, vendor và dữ liệu không thuộc nhiệm vụ.

### 3.1. Xác định gói và phiên bản đã cài

Trong repository Angular thật, kiểm tra manifest/lockfile và package tree:

```powershell
# Ví dụ để người học tự thực hiện tại repo được phép truy cập.
npm ls @angular/core @ngrx/component-store @ngrx/store @ngrx/signals rxjs
```

Không chỉ dựa vào `package.json` có một khoảng version: version thực trong lockfile hoặc `node_modules` quyết định **signature API nào biên dịch được**. Với monorepo, chạy lệnh từ đúng workspace project; cũng lưu ý gói có thể được khai báo tại workspace root.

Nếu không thấy `@ngrx/component-store` được import ở source của một package, đừng suy đoán package ấy đang dùng ComponentStore chỉ vì toàn monorepo có dependency.

### 3.2. Tìm class kế thừa và các imports

```powershell
# Dùng ripgrep nếu đã cài trong môi trường phát triển.
rg -n --glob "*.ts" "extends ComponentStore|@ngrx/component-store" src
```

Trong monorepo, phạm vi tìm kiếm có thể là `apps/`, `libs/` hoặc các project sources do nhóm sở hữu. Không cần quét `node_modules` hoặc thư mục build. Đừng tìm duy nhất hậu tố `Store`: những service không có hậu tố này cũng có thể kế thừa `ComponentStore`.

Ghi nhận chính xác:

- Đường dẫn và tên class.
- Generic state `ComponentStore<MyState>`.
- Constructor có `super(initialState)` hay có khởi tạo state muộn.
- Những observable selectors, signal selectors, updaters và effects được khai báo.
- Các HTTP service, NgRx Store, Router hoặc Clock mà class inject.

### 3.3. Tìm tất cả vị trí cung cấp instance

```powershell
rg -n --glob "*.ts" "provideComponentStore|providers:|providedIn:" src
```

Lệnh trên cho danh sách thô; **phải đọc ngữ cảnh file** khi bạn có quyền kiểm tra repo. Một `providers: [...]` bất kỳ không nhất thiết cung cấp ComponentStore. Cần đối chiếu:

```ts
// Scope theo component:
@Component({
  providers: [RentalsPageStore]
})
export class RentalsPageComponent {}

// Scope theo component, dùng helper lifecycle:
@Component({
  providers: [provideComponentStore(RentalsPageStore)]
})
export class RentalsPageComponent {}

// Scope ở route:
export const routes: Routes = [
  {
    path: 'rentals',
    providers: [provideComponentStore(RentalsPageStore)],
    loadComponent: () => import('./rentals-page.component')
      .then(module => module.RentalsPageComponent)
  }
];
```

Đây là **ba cách tổ chức để so sánh**, không đặt cả ba cho cùng store trong một ứng dụng. Trong thực tế, cần bổ sung imports của Angular Router, Component và ComponentStore theo file tương ứng.

**Điểm cần cảnh giác:** Một class `@Injectable({ providedIn: 'root' })` có thể vẫn được đưa vào `providers` của component. Khi đó component và cây con của nó dùng **instance local**, các consumer khác có thể dùng instance root — dẫn đến hai bộ state khác nhau.

### 3.4. Tìm consumer và điểm ghi state

```powershell
rg -n --glob "*.ts" "inject\(.*Store|constructor\(.*Store|selectSignal|\.updater\(|\.effect\(" src
```

Regex chỉ hỗ trợ rà soát; code dùng alias, multiline DI hoặc method naming khác cần kiểm tra thủ công. Với mỗi consumer, hỏi:

- Nó inject store nào?
- Chỉ đọc `vm$`/Signal hay gọi updaters/effects?
- Khi user đổi route/tab, consumer còn sống không?
- Có component con vô tình cung cấp một instance mới không?
- Có service root inject một ComponentStore local rồi làm kéo dài vòng đời hoặc gây `NullInjectorError` không?

### 3.5. Lập bảng inventory có bằng chứng

| Trường kiểm kê | Ví dụ minh họa | Cần có bằng chứng gì? |
| --- | --- | --- |
| Store class | `RentalsPageStore` | File khai báo class kế thừa `ComponentStore` |
| State type | `RentalsPageState` | Generic, initial state, updaters |
| Provider owner | `RentalsPageComponent` | `providers` của component hoặc route |
| Lifetime | Mỗi instance trang | Vị trí provider và vòng đời tạo/hủy |
| Consumers | Bảng, bộ lọc, sidebar | Các vị trí inject, cây injector |
| Async source | `RentalsApi.list()` | Effect hoặc service gọi API |
| Shared/global dependencies | `AuthStore`, quyền user | Injection, selectors và quyền sở hữu dữ liệu |
| Duplicate risk | Hai widget tự load cùng GET | Điểm kích hoạt và test số request |
| Suggested action | Giữ local/chuyển route/loại sao chép | Dựa trên yêu cầu chia sẻ và evidence |

**Không tạo kết luận chỉ từ tên:** nếu feature nằm dưới `shared/` nhưng provider đặt tại từng route, thì nó vẫn là local theo route. Nếu class nằm dưới `features/rentals/` nhưng được cung cấp ở root, nó có khả năng giữ state qua nhiều route.

## 4. Sơ đồ DI: component, route và root

```mermaid
flowchart TD
    ROOT[Application injector / Root]
    ROUTE[Rentals route injector]
    PAGE[RentalsPageComponent injector]
    TABLE[RentalsTableComponent]
    SIDEBAR[RentalDetailSidebar]
    OTHER[Other route]
    ROOT --> ROUTE
    ROOT --> OTHER
    ROUTE --> PAGE
    PAGE --> TABLE
    PAGE --> SIDEBAR
    PAGE -. "Provider tại PAGE" .-> LOCAL[(RentalsPageStore instance A)]
    TABLE -. inject .-> LOCAL
    SIDEBAR -. inject .-> LOCAL
```

### 4.1. Provider ở component

```ts
@Component({
  selector: 'app-rentals-page',
  standalone: true,
  providers: [RentalsPageStore],
  template: '...'
})
export class RentalsPageComponent {
  readonly pageStore = inject(RentalsPageStore);
}
```

Khi trang được tạo, injector của component cung cấp store cho chính nó và những descendant **không khai báo provider ghi đè**. Khi component và injector của nó bị hủy, ComponentStore được Angular gọi teardown theo vòng đời DI.

Trường hợp phù hợp: một trang độc lập có query, filter text, selected row và HTTP request đang hoạt động. Những widget trong cây component có thể chia sẻ cùng store bằng injection.

**Không nên** đặt `providers: [RentalsPageStore]` riêng ở cả table và sidebar nếu họ phải chia sẻ selection. Mỗi provider ở mỗi con sẽ tạo instance riêng.

### 4.2. Provider ở route

Khi store phải được chia sẻ giữa nhiều component của **cùng route feature**, có thể đặt provider ở route. Những descendant được tạo trong injector của route có thể dùng instance đó; vòng đời thực tế phụ thuộc router configuration, route reuse và cách Angular tạo/destroy route injectors.

Đừng mặc định “chuyển khỏi route là store bị hủy ngay” trong mọi cấu hình: custom `RouteReuseStrategy` hoặc cách quản lý route injector có thể giữ instance lâu hơn mong đợi. Cần kiểm tra ứng dụng thật nếu lifetime là yêu cầu quan trọng.

### 4.3. Provider ở root

```ts
// Có thể làm nếu state thực sự phải chia sẻ toàn app:
@Injectable({ providedIn: 'root' })
export class GlobalPreferenceStore
  extends ComponentStore<PreferenceState> {
  constructor() {
    super({ theme: 'light' });
  }
}
```

Provider root khiến instance tồn tại theo ứng dụng (và cần lưu ý scope mỗi SSR request). Điều đó không **sai tuyệt đối** với ComponentStore, nhưng phải có chủ đích. Nếu state là bộ lọc trang thuê, root có thể gây:

- Hai màn hình viết lên cùng `query` dù cần độc lập.
- Một request “mới nhất” của tab B hủy GET tab A do cùng Effect instance.
- Lựa chọn selected ID còn từ tài khoản cũ sau logout.
- Cache và subscription có vòng đời dài hơn tính năng thực tế.

Một nhu cầu chia sẻ rộng hơn **không tự động bắt buộc chuyển sang global NgRx Store**. Có thể dùng route-scoped ComponentStore, root facade riêng hoặc SignalStore tùy yêu cầu. Lựa chọn phải dựa trên ownership và hành vi, không do “thư viện nào mới hơn”.

### 4.4. Kiểm tra bằng identity của instance

Khi nghi ngờ hai component không chia sẻ state, một test DI đơn giản có thể xác nhận:

```ts
// Phác thảo từ một test tạo component và các con đúng cấu trúc.
const parentStore = parentFixture.componentInstance.pageStore;
const childStore = childDebugElement.injector.get(RentalsPageStore);

expect(childStore).toBe(parentStore);
```

Ngược lại, khi kiểm tra hai **component instance độc lập** cùng khai báo provider riêng, kỳ vọng hai store **không giống nhau theo tham chiếu**. Đó là bằng chứng mạnh hơn tên file hoặc log state giống nhau.

## 5. Vòng đời đặc thù: `provideComponentStore()` và hooks

ComponentStore có thể implement `OnStoreInit`/`OnStateInit` trong những phiên bản hỗ trợ. Để lifecycle hook của ComponentStore được kích hoạt theo thiết kế, cần dùng helper `provideComponentStore()` thay vì chỉ khai báo class làm provider thông thường.

```ts
import { Component, Injectable } from '@angular/core';
import {
  ComponentStore,
  OnStoreInit,
  OnStateInit,
  provideComponentStore
} from '@ngrx/component-store';

interface ExampleState {
  readonly initialized: boolean;
}

@Injectable()
export class ExamplePageStore
  extends ComponentStore<ExampleState>
  implements OnStoreInit, OnStateInit {

  constructor() {
    super({ initialized: false });
  }

  ngrxOnStoreInit(): void {
    // Hook khi ComponentStore instance được khởi tạo.
  }

  ngrxOnStateInit(): void {
    // Hook khi state ban đầu đã được khởi tạo.
    this.patchState({ initialized: true });
  }
}

@Component({
  selector: 'app-example-page',
  standalone: true,
  providers: [provideComponentStore(ExamplePageStore)],
  template: '...'
})
export class ExamplePageComponent {
  readonly store = inject(ExamplePageStore);
}
```

Lưu ý:

- Hook `ngrxOnStoreInit()` và `ngrxOnStateInit()` không phải Angular component `ngOnInit()`.
- `provideComponentStore()` là công cụ hỗ trợ vòng đời của **ComponentStore**, không phải `provideStore()` hoặc `provideEffects()` của global NgRx.
- Không gọi cùng một lệnh tải dữ liệu trong cả `ngrxOnStateInit()` và component `ngOnInit()` nếu chúng đều chạy cho cùng instance; sẽ tạo hai GET.
- Với mã legacy chỉ dùng `providers: [StoreClass]` và không implement hooks, không cần “nâng cấp” sang helper nếu chưa có nhu cầu lifecycle.
- Đối chiếu việc export helper/hook theo package version; không cam kết signature giống nhau với mọi phiên bản.

**Chốt scope:** lifecycle hooks chạy **cho mỗi instance được cung cấp**, nên hai instance component có thể có hai lần khởi tạo. Nếu một singleton root gọi init một lần, dữ liệu có thể tồn tại qua nhiều màn hình; đó là hành vi cần xét khi audit.

## 6. Cách đọc API ComponentStore mà không nhầm NgRx Store

| API ComponentStore | Mục đích | Sai lầm dễ gặp |
| --- | --- | --- |
| `super(initialState)` | Khởi tạo state của instance | Quên khởi tạo hoặc set state ở nhiều nơi |
| `setState(next)` | Thay state đầy đủ | Gọi như patch partial khi type không cho phép |
| `patchState(partial)` | Thay một số field | Tưởng nested object tự deep-merge |
| `updater((state, value) => next)` | Định nghĩa cập nhật có kiểu | Mutate state/object bên trong |
| `select(projector)` | Observable dẫn xuất state | Gọi HTTP trong projector |
| `selectSignal(projector)` | Signal đọc state, khi version hỗ trợ | Tưởng là writable Signal và gọi `set()` |
| `effect((origin$) => output$)` | Side effect có vòng đời store | Nhầm với NgRx Effects global |
| `state$` | Observable của snapshot state | Dùng để tự ghi lại state ở nơi khác |
| `destroy$` | Thông báo hủy store | Dùng làm state nguồn nghiệp vụ |

### 6.1. Updater là phép biến đổi đồng bộ

```ts
interface FilterState {
  readonly search: string;
  readonly page: number;
}

@Injectable()
class FilterStore extends ComponentStore<FilterState> {
  constructor() {
    super({ search: '', page: 1 });
  }

  readonly setSearch = this.updater(
    (state, search: string): FilterState => ({
      ...state,
      search,
      page: 1
    })
  );
}
```

Component gọi `store.setSearch('máy ảnh')`; updater nhận state trước và trả state mới. Không cần action creator/reducer riêng cho một local search box.

### 6.2. Selector đọc state, không tạo HTTP

```ts
readonly search$ = this.select(state => state.search);
readonly search = this.selectSignal(state => state.search);
```

`select()` và `selectSignal()` không phải “loaders”. Chúng không tự gọi endpoint. Nếu dữ liệu chưa có, store phải có trạng thái idle/loading và Effect hoặc service được kích hoạt theo chính sách phù hợp.

### 6.3. ComponentStore effect được gọi với giá trị hoặc nguồn Observable

```ts
// Mô hình cách gọi:
store.load({ status: 'active', page: 1 });

// Với phiên bản hỗ trợ signature nhận nguồn Observable:
store.load(queryChanges$);
```

Effect generator nhận `origin$` và trả pipeline Observable. Khi phương thức effect được gọi với giá trị, giá trị được đưa vào nguồn trigger; khi truyền Observable, giá trị nguồn được nối vào trigger trong vòng đời store. Không tạo `subscribe()` thủ công tại từng lần gọi chỉ để “khởi động effect”.

## 7. Chọn phạm vi state theo tính chất nghiệp vụ

Trước khi viết mã, làm bảng quyết định:

| State | Ví dụ | Scope gợi ý | Lý do |
| --- | --- | --- | --- |
| Draft filter đang gõ | `'máy ảnh'` chưa submit | Component/ComponentStore instance | Không cần chia sẻ toàn ứng dụng |
| Query đã submit | `status=active&page=1` | Component/route owner | Điều phối GET và Refresh |
| Request status | idle/loading/success/error | Cùng owner của GET | Không đồng bộ độc lập ở nhiều nơi |
| Selected row ID | `R-105` | Component/route; hoặc URL nếu deep link | Selection là ý định UI |
| Dữ liệu trang đang xem | 20 rental + totalCount | Component/route nếu chỉ trang này dùng | Có vòng đời theo trang |
| Auth user/permission | User ID, quyền | Global auth state/service | Nhiều feature cần, bảo mật theo user |
| Cache entities nhiều route | Rental theo ID qua nhiều trang | Global repository/Store nếu cần | Có invalidation và account isolation |
| Giá trị tổng tiền trang | `Σ(rate × days)` | Selector/computed | Dẫn xuất từ data đã có |
| Tình trạng kết nối WebSocket dùng chung | Session realtime | Shared service theo session | Không nên tạo một kết nối cho mỗi widget |

Đây là **khuyến nghị theo yêu cầu** chứ không phải luật tuyệt đối. Hai màn hình cần cùng dataset nhưng có filter riêng có thể dùng **một data repository dùng chung** và **hai ComponentStore cục bộ** cho view state, thay vì đặt toàn bộ query/filter và cache vào một root ComponentStore.

## 8. Các bẫy scope trong codebase thực tế

### 8.1. Provider trùng ở parent và child

```ts
@Component({
  providers: [RentalsPageStore]
})
class PageComponent {}

@Component({
  providers: [RentalsPageStore] // Instance khác — có chủ đích?
})
class DetailSidebarComponent {}
```

Nếu detail sidebar cần dùng selected ID của page, provider ở child làm nó đọc một store mới. Hãy **bỏ provider của child** (khi child thuộc cây parent) thay vì tạo effect để sao chép selection giữa hai instance.

### 8.2. Root store làm hai tab triệt tiêu request của nhau

```text
Tab A: load(status=active) → GET A
Tab B: load(status=completed) → GET B
Một ComponentStore root + switchMap:
    GET A bị unsubscribe khi B xuất hiện
```

Nếu cả hai tab cần kết quả riêng, store root với một `currentQuery` và một effect `switchMap` là sai scope. Giải pháp: một store instance cho mỗi tab hoặc quản lý request theo key và cache chia sẻ có chính sách rõ.

### 8.3. Hai store local gọi lại cùng nguồn dữ liệu

```text
Component A tạo Store A → GET /api/equipment
Component B tạo Store B → GET /api/equipment
```

Hai GET là hệ quả tự nhiên nếu **mỗi instance** tự tải dữ liệu ở init. Chúng không được NgRx tự dedup. Nếu dữ liệu có thể chia sẻ, dùng repository/cache theo key với owner và TTL, hoặc một store ở scope chung. Không biến ComponentStore thành singleton root chỉ để che duplicate GET nếu state UI của các màn phải độc lập.

### 8.4. Import class trực tiếp không cho biết scope

Một codebase có nhiều:

```ts
private readonly store = inject(RentalsPageStore);
```

Đoạn này **chỉ cho biết dependency**, không cho biết provider nào cấp instance. Cần đi ngược cây injector qua component, route và root để kết luận. Với lazy routes, provider route có thể làm các component chia sẻ theo feature mà không hiển thị ngay trong file consumer.

### 8.5. NgRx Store và ComponentStore lưu cùng một dữ kiện

Một global Store giữ `rentals.entities`, còn ComponentStore lại giữ bản copy writable `rentals` để lọc/sort. Khi server cập nhật một rental, hai hệ thống có thể lệch. Hãy định nghĩa:

- Dữ liệu nguồn nằm ở global Store/repository nếu nhiều feature cần.
- ComponentStore chỉ giữ `filter`, `sort`, `selectedId` và request UI status nếu phù hợp.
- Kết quả hiển thị được dẫn xuất từ **một nguồn** và các tiêu chí cục bộ, không update hai writable copies độc lập.

Tuy nhiên, nếu ComponentStore sở hữu một danh sách trang độc lập và không có global copy, giữ `page.items` trong nó là hợp lý. “Không trùng nguồn” không đồng nghĩa “không được có state dữ liệu trong ComponentStore”.

## 9. Thiết kế ví dụ tự chứa: màn hình đơn thuê

Ta xây một trang theo dõi đơn thuê, có:

- GET trang đơn thuê theo `status` và `page`.
- Mỗi request cần trạng thái idle/loading/success/error.
- Một ô nhập tên khách để **lọc thêm trên trang đã tải** (không phải filter toàn backend).
- Selection theo rental ID để hiển thị sidebar.
- Nếu người dùng đổi query nhanh, **chỉ response hiện hành** được chấp nhận.

### 9.1. Dữ liệu domain và contract API

```ts
// rentals-page.models.ts
export type RentalStatusFilter = 'all' | 'active' | 'completed';

export interface RentalQuery {
  readonly status: RentalStatusFilter;
  readonly page: number;
}

export interface Rental {
  readonly id: string;
  readonly customerName: string;
  readonly dailyRateVnd: number;
  readonly days: number;
}

export interface RentalPage {
  readonly items: readonly Rental[];
  readonly page: number;
  readonly totalCount: number;
}

export type LoadState =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly requestId: number }
  | { readonly kind: 'success'; readonly requestId: number }
  | {
      readonly kind: 'error';
      readonly requestId: number;
      readonly message: string;
    };

export interface RentalsPageState {
  readonly query: RentalQuery | null;
  readonly pageData: RentalPage | null;
  readonly filterText: string;
  readonly selectedId: string | null;
  readonly load: LoadState;
}

export const initialRentalsPageState: RentalsPageState = {
  query: null,
  pageData: null,
  filterText: '',
  selectedId: null,
  load: { kind: 'idle' }
};
```

`pageData: null` trước khi có response giúp phân biệt “chưa tải” với “thành công nhưng không có mục”. `filterText` chỉ lọc **những item của trang hiện hành**; nếu sản phẩm cần tìm trên tất cả bản ghi ở server, phải đưa text vào query HTTP thay vì dùng selector của một trang rồi diễn giải sai tổng backend.

### 9.2. Các trường là nguồn hay dẫn xuất?

| Trường | Vai trò | Cách xử lý |
| --- | --- | --- |
| `query` | Query đã được yêu cầu | Cập nhật khi load |
| `pageData` | Response có thẩm quyền từ server | Effect đưa vào updater |
| `filterText` | Draft filter cục bộ | Updater của component |
| `selectedId` | Ý định selection | Updater, dọn khi trang đổi |
| `load` | Metadata bất đồng bộ | Effect/updaters |
| Visible rentals | Dẫn xuất từ `pageData+filterText` | `select()/selectSignal()` |
| Selected rental | Dẫn xuất từ `pageData+selectedId` | `select()/selectSignal()` |
| Tổng tiền các mục hiển thị | Dẫn xuất từ danh sách hiện tại | Selector |
| Tổng số đơn toàn backend | `pageData.totalCount` | Không suy từ mảng trang |

## 10. API service độc lập với ComponentStore

Đặt HTTP trong adapter/service để ComponentStore không cần biết chi tiết JSON và để test async bằng fake:

```ts
// rentals.api.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { map, Observable } from 'rxjs';
import {
  Rental, RentalPage, RentalQuery
} from './rentals-page.models';

function isObject(value: unknown): value is Record<string, unknown> {
  return value !== null &&
    typeof value === 'object' &&
    !Array.isArray(value);
}

function decodeRental(value: unknown): Rental {
  if (!isObject(value) ||
      typeof value['id'] !== 'string' ||
      value['id'].trim().length === 0 ||
      typeof value['customerName'] !== 'string' ||
      typeof value['dailyRateVnd'] !== 'number' ||
      !Number.isSafeInteger(value['dailyRateVnd']) ||
      value['dailyRateVnd'] < 0 ||
      typeof value['days'] !== 'number' ||
      !Number.isSafeInteger(value['days']) ||
      value['days'] < 1) {
    throw new Error('Rental API response sai kiểu.');
  }
  return {
    id: value['id'],
    customerName: value['customerName'],
    dailyRateVnd: value['dailyRateVnd'],
    days: value['days']
  };
}

function decodePage(value: unknown): RentalPage {
  if (!isObject(value) ||
      !Array.isArray(value['items']) ||
      typeof value['page'] !== 'number' ||
      !Number.isSafeInteger(value['page']) ||
      value['page'] < 1 ||
      typeof value['totalCount'] !== 'number' ||
      !Number.isSafeInteger(value['totalCount']) ||
      value['totalCount'] < 0) {
    throw new Error('Rental page response sai kiểu.');
  }
  return {
    items: value['items'].map(decodeRental),
    page: value['page'],
    totalCount: value['totalCount']
  };
}

@Injectable({ providedIn: 'root' })
export class RentalsApi {
  private readonly http = inject(HttpClient);

  list(query: RentalQuery): Observable<RentalPage> {
    if (!Number.isSafeInteger(query.page) || query.page < 1) {
      throw new Error('Page phải là số nguyên dương.');
    }

    return this.http.get<unknown>('/api/rentals', {
      params: {
        status: query.status,
        page: query.page
      }
    }).pipe(map(decodePage));
  }
}
```

Trong ví dụ, `RentalsApi` có provider root vì nó **không lưu query hoặc selected ID**: nó chỉ là adapter giao tiếp mạng stateless. Điều này không tự đồng nghĩa HTTP response được cache/dedup; mỗi subscription với `HttpClient.get()` thông thường có thể tạo request mới. Nếu muốn repository cache, phải thiết kế cache và invalidation riêng.

**Lưu ý:** Generic `get<RentalPage>()` không tự xác thực JSON tại runtime, nên service dùng `get<unknown>()` và decoder. Hợp đồng API thực tế có thể khác; người triển khai phải điều chỉnh DTO/validation thay vì cast raw JSON mù quáng. Nếu decoder throw, lỗi đi vào Observable và ComponentStore effect xử lý nhánh thất bại.

## 11. ComponentStore hoàn chỉnh: một owner của page/query

Ví dụ dưới đây kết hợp **Observable selectors**, **Signal selectors**, **updaters** và một Effect nhận query từ user. Ta chọn cung cấp store **ở component trang**, không root, vì hai trang/tabs độc lập phải có filter và request riêng.

```ts
// rentals-page.store.ts
import { Injectable, inject } from '@angular/core';
import { ComponentStore } from '@ngrx/component-store';
import {
  catchError, defer, EMPTY, switchMap, tap
} from 'rxjs';
import {
  initialRentalsPageState, Rental,
  RentalPage, RentalQuery, RentalsPageState
} from './rentals-page.models';
import { RentalsApi } from './rentals.api';

const EMPTY_RENTALS: readonly Rental[] = [];

@Injectable()
export class RentalsPageStore extends ComponentStore<RentalsPageState> {
  private readonly api = inject(RentalsApi);
  private nextRequestId = 0;

  constructor() {
    super(initialRentalsPageState);
  }

  // Observable API hữu ích cho AsyncPipe và RxJS composition.
  readonly stateView$ = this.select(state => state.load);
  readonly pageData$ = this.select(state => state.pageData);
  readonly filterText$ = this.select(state => state.filterText);

  // Signal API để component/template đọc đồng bộ.
  readonly load = this.selectSignal(state => state.load);
  readonly query = this.selectSignal(state => state.query);
  readonly pageData = this.selectSignal(state => state.pageData);
  readonly filterText = this.selectSignal(state => state.filterText);
  readonly selectedId = this.selectSignal(state => state.selectedId);

  readonly items = this.selectSignal(
    this.pageData,
    page => page?.items ?? EMPTY_RENTALS
  );

  readonly visibleItems = this.selectSignal(
    this.items,
    this.filterText,
    (items, text) => {
      const needle = text.trim().toLocaleLowerCase('vi-VN');
      return needle.length === 0
        ? items
        : items.filter(item =>
            item.customerName.toLocaleLowerCase('vi-VN')
              .includes(needle)
          );
    }
  );

  readonly selectedRental = this.selectSignal(
    this.items,
    this.selectedId,
    (items, selectedId): Rental | null =>
      selectedId === null
        ? null
        : items.find(item => item.id === selectedId) ?? null
  );

  readonly visibleTotalVnd = this.selectSignal(
    this.visibleItems,
    items => items.reduce(
      (total, item) =>
        total + item.dailyRateVnd * item.days,
      0
    )
  );

  readonly totalCount = this.selectSignal(
    this.pageData,
    page => page?.totalCount ?? null
  );

  // Chỉ sửa filter cục bộ; không gửi HTTP.
  readonly setFilterText = this.updater(
    (state, filterText: string): RentalsPageState => ({
      ...state,
      filterText
    })
  );

  readonly selectRental = this.updater(
    (state, id: string | null): RentalsPageState => {
      if (id !== null &&
          !state.pageData?.items.some(item => item.id === id)) {
        return state;
      }
      return state.selectedId === id
        ? state
        : { ...state, selectedId: id };
    }
  );

  private readonly beginLoad = this.updater(
    (
      state,
      input: { requestId: number; query: RentalQuery }
    ): RentalsPageState => ({
      ...state,
      query: { ...input.query },
      pageData: null,
      selectedId: null,
      load: {
        kind: 'loading',
        requestId: input.requestId
      }
    })
  );

  private readonly acceptPage = this.updater(
    (
      state,
      result: { requestId: number; page: RentalPage }
    ): RentalsPageState => {
      if (state.load.kind !== 'loading' ||
          state.load.requestId !== result.requestId) {
        return state;
      }
      return {
        ...state,
        pageData: {
          ...result.page,
          items: [...result.page.items]
        },
        load: {
          kind: 'success',
          requestId: result.requestId
        }
      };
    }
  );

  private readonly failLoad = this.updater(
    (
      state,
      result: { requestId: number; message: string }
    ): RentalsPageState => {
      if (state.load.kind !== 'loading' ||
          state.load.requestId !== result.requestId) {
        return state;
      }
      return {
        ...state,
        pageData: null,
        load: {
          kind: 'error',
          requestId: result.requestId,
          message: result.message
        }
      };
    }
  );

  readonly loadPage = this.effect<RentalQuery>(query$ =>
    query$.pipe(
      switchMap(query => {
        const requestId = ++this.nextRequestId;
        this.beginLoad({ requestId, query });

        // defer bắt cả lỗi đồng bộ khi gọi service.list().
        return defer(() => this.api.list(query)).pipe(
          tap(page => {
            this.acceptPage({ requestId, page });
          }),
          catchError((_error: unknown) => {
            this.failLoad({
              requestId,
              message: 'Không tải được danh sách đơn thuê.'
            });
            // Chỉ kết thúc request con; origin$ vẫn nhận query sau.
            return EMPTY;
          })
        );
      })
    )
  );
}
```

### 11.1. Tại sao code này đúng scope?

`RentalsPageStore` có `@Injectable()` **không có** `providedIn:'root'`. Nó chỉ tồn tại nơi có provider rõ ràng (sẽ được đặt ở `RentalsPageComponent`). Mỗi instance giữ riêng:

- `query`, `pageData`, `filterText` và `selectedId`.
- Bộ đếm `nextRequestId`.
- Stream nhận trigger của `loadPage` và subscription HTTP hiện hành.

Nếu hai component độc lập được tạo, chúng có thể tìm các query khác nhau mà **không hủy request của nhau** vì chúng có hai store instances. Ngược lại, table và sidebar là descendants cùng trang có thể inject và đọc selection của cùng store.

### 11.2. Tại sao không đặt HTTP trong selector?

`visibleItems`/`selectedRental`/`visibleTotalVnd` là các giá trị **đồng bộ** từ state đã có. Chúng không mở GET, không dùng Promise và không ghi storage. Khi trang đổi, chính lời gọi `loadPage(query)` của owner kích hoạt Effect; dữ liệu về được cập nhật qua `acceptPage()`, sau đó Signals/Observables phản ứng.

**Memoization không phải cache HTTP.** Đọc `visibleItems()` nhiều lần có thể dùng lại kết quả Signal, nhưng nếu store effect được kích hoạt hai lần thì có thể có hai GET. Dedup/caching yêu cầu một chính sách riêng.

### 11.3. Query từ server và filter trên trang không giống nhau

Ví dụ `loadPage({ status: 'active', page: 2 })` lấy **một trang** từ server. `setFilterText('An')` chỉ lọc các item **trong trang hiện có**; nó không có quyền suy kết quả tìm kiếm trên mọi trang server.

Nếu UI nói “Tìm tên khách trên tất cả đơn thuê”, hãy đưa `searchText` thành field của `RentalQuery`, debounce ở nguồn trigger khi cần và gọi backend, đồng thời giữ `totalCount` do backend trả. Không sửa `pageData.items` thành một mảng bị lọc rồi làm mất dữ liệu nguồn.

### 11.4. Status không được suy từ mảng rỗng

`pageData = null` với `load.kind='idle'` là **chưa tải**. Khi loading, `pageData=null` vẫn không phải “không có bản ghi”. HTTP 200 với `items=[]` và `load.kind='success'` mới là **thành công nhưng rỗng**. HTTP 503 chuyển thành `error`.

Nếu ứng dụng cần stale-while-revalidate, có thể giữ snapshot cũ nhưng phải thêm key của snapshot và trạng thái refreshing; không gắn dữ liệu query A vào nhãn query B mà không thông báo.

### 11.5. Cơ chế hủy và lỗi

`switchMap` unsubscribe GET A khi query B tới; với `HttpClient`, request A còn chờ thường được hủy **ở phía client**. `requestId` và điều kiện `state.load.kind === 'loading'` là lớp bảo vệ nếu một callback/result cũ được đưa tới từ nguồn khác.

`catchError()` nằm **bên trong** stream trả bởi `switchMap`, nên HTTP 503 không làm Effect ngừng nhận lần query tiếp theo. Chọn `EMPTY` vì effect đã cập nhật trạng thái lỗi qua updater. Trong global NgRx Effects, thường phát action Failed; đừng trộn hai cơ chế.

**Không dùng switchMap cho mọi lệnh ghi:** unsubscribe một POST/PATCH không chứng minh server đã dừng mutation. Với thao tác đặt thuê hoặc thanh toán, quyết định `concatMap`/`exhaustMap`/`mergeMap`, version hoặc idempotency dựa theo hợp đồng backend.

## 12. Component owner: provider ở trang, không ở mỗi widget

Một component dùng `selectSignal()` đọc các giá trị của instance và gọi `loadPage()` khi người dùng thay đổi query.

```ts
// rentals-page.component.ts
import { Component, inject } from '@angular/core';
import { RentalsPageStore } from './rentals-page.store';
import {
  RentalStatusFilter
} from './rentals-page.models';

@Component({
  selector: 'app-rentals-page',
  standalone: true,
  providers: [RentalsPageStore],
  template: `
    <section>
      <button type="button" (click)="load('all')">Tất cả</button>
      <button type="button" (click)="load('active')">
        Đang thuê
      </button>
      <button type="button" (click)="load('completed')">
        Đã hoàn tất
      </button>
      <button type="button" (click)="refresh()">
        Tải lại
      </button>
    </section>

    <label>
      Lọc tên trong trang đã tải:
      <input
        [value]="store.filterText()"
        (input)="updateFilter($event)" />
    </label>

    @let loadState = store.load();
    @switch (loadState.kind) {
      @case ('idle') {
        <p>Chọn bộ lọc server để bắt đầu.</p>
      }
      @case ('loading') {
        <p role="status">Đang tải đơn thuê...</p>
      }
      @case ('error') {
        <p role="alert">{{ loadState.message }}</p>
      }
      @case ('success') {
        <p>
          Tổng đơn theo bộ lọc server:
          {{ store.totalCount() }}
        </p>
        <ul>
          @for (rental of store.visibleItems(); track rental.id) {
            <li>
              <button
                type="button"
                (click)="store.selectRental(rental.id)">
                {{ rental.customerName }} —
                {{ rental.days }} ngày
              </button>
            </li>
          } @empty {
            <li>Trang này không có mục phù hợp.</li>
          }
        </ul>
        <p>
          Tổng tiền các đơn đang hiển thị:
          {{ store.visibleTotalVnd() }} VND
        </p>
      }
    }

    @if (store.selectedRental(); as selected) {
      <aside>
        <h2>Đơn đang chọn: {{ selected.id }}</h2>
        <p>Khách: {{ selected.customerName }}</p>
      </aside>
    }
  `
})
export class RentalsPageComponent {
  readonly store = inject(RentalsPageStore);

  load(status: RentalStatusFilter): void {
    this.store.loadPage({ status, page: 1 });
  }

  refresh(): void {
    const query = this.store.query();
    if (query !== null) {
      this.store.loadPage(query);
    }
  }

  updateFilter(event: Event): void {
    const input = event.target as HTMLInputElement | null;
    this.store.setFilterText(input?.value ?? '');
  }
}
```

Đây là cách provider **không dùng lifecycle hooks**; nếu đã chọn `OnStoreInit/OnStateInit`, dùng `provideComponentStore()` ở đây và chỉ kích hoạt tải dữ liệu ở **một nơi**.

Template không đọc một copy `items` được lưu ở component. Nó gọi các Signal readonly do ComponentStore cung cấp. Nếu dùng Observable API, chọn `AsyncPipe` hoặc một subscription có cleanup rõ ràng thay vì tạo `subscribe()` mới mỗi lần change detection.

### 12.1. Component con cùng instance: không khai báo lại provider

```ts
// rental-sidebar.component.ts
import { Component, inject } from '@angular/core';
import { RentalsPageStore } from './rentals-page.store';

@Component({
  selector: 'app-rental-sidebar',
  standalone: true,
  template: `
    @if (store.selectedRental(); as rental) {
      <p>{{ rental.customerName }}</p>
    } @else {
      <p>Chưa chọn đơn.</p>
    }
  `
  // Không providers: [RentalsPageStore] tại đây.
})
export class RentalSidebarComponent {
  readonly store = inject(RentalsPageStore);
}
```

Nếu `RentalSidebarComponent` là descendant của trang có provider, nó dùng đúng instance parent. Nếu sidebar được tạo tại một overlay hoặc portal nằm **ngoài cây injector** của trang, không được giả định injection sẽ tìm thấy provider trang; cần cung cấp đúng `EnvironmentInjector`/context hoặc đưa state ở scope phù hợp.

### 12.2. Form draft và data source là hai thứ khác nhau

Một số màn hình cần lưu:

```text
draftSearchText: những ký tự user đang nhập
submittedQuery: query đã gửi API
pageData: response đã được server xác nhận
```

Đây là ba dữ kiện có ý nghĩa khác nhau; không phải mọi cặp trường trông giống nhau đều là “state trùng lặp”. Trong ví dụ, `filterText` chỉ lọc cục bộ sau khi trang đã tải, còn `query` là nguồn HTTP server. Nếu thiết kế “Submit search”, hãy lưu draft và submitted query riêng đúng ý nghĩa, và test việc nhấn Refresh không lấy nhầm draft chưa submit.

## 13. Kiểm thử state/updater/selectors của một ComponentStore

ComponentStore vẫn là state owner có thể test độc lập mà không khởi tạo màn hình Angular đầy đủ. Dùng `TestBed` để cấp dependency và fake API, không gửi HTTP thật:

```ts
// rentals-page.store.spec.ts
import { TestBed } from '@angular/core/testing';
import { Subject } from 'rxjs';
import {
  RentalsPageStore
} from './rentals-page.store';
import { RentalsApi } from './rentals.api';
import {
  RentalPage, RentalQuery
} from './rentals-page.models';

describe('RentalsPageStore', () => {
  let store: RentalsPageStore;
  let streams: Subject<RentalPage>[];
  let requested: RentalQuery[];

  const page: RentalPage = {
    items: [
      {
        id: 'R-201',
        customerName: 'Mai An',
        dailyRateVnd: 180000,
        days: 2
      },
      {
        id: 'R-202',
        customerName: 'Minh Châu',
        dailyRateVnd: 95000,
        days: 1
      }
    ],
    page: 2,
    totalCount: 43
  };

  beforeEach(() => {
    streams = [];
    requested = [];

    TestBed.configureTestingModule({
      providers: [
        RentalsPageStore,
        {
          provide: RentalsApi,
          useValue: {
            list(query: RentalQuery) {
              requested.push({ ...query });
              const response = new Subject<RentalPage>();
              streams.push(response);
              return response.asObservable();
            }
          }
        }
      ]
    });

    store = TestBed.inject(RentalsPageStore);
  });

  afterEach(() => {
    streams.forEach(stream => stream.complete());
  });

  it('ban đầu chưa có response, không báo success rỗng', () => {
    expect(store.load().kind).toBe('idle');
    expect(store.pageData()).toBeNull();
    expect(store.totalCount()).toBeNull();
    expect(requested).toEqual([]);
  });

  it('load, lọc và chọn không làm sửa dữ liệu gốc', () => {
    store.loadPage({ status: 'active', page: 2 });
    streams[0].next(page);

    expect(store.load().kind).toBe('success');
    expect(store.pageData()?.items.length).toBe(2);
    expect(store.totalCount()).toBe(43);
    expect(store.visibleTotalVnd()).toBe(455000);

    const originalPage = store.pageData();
    store.setFilterText('Mai An');

    expect(store.visibleItems().map(item => item.id))
      .toEqual(['R-201']);
    expect(store.visibleTotalVnd()).toBe(360000);
    expect(store.pageData()).toBe(originalPage);
    expect(store.totalCount()).toBe(43);

    store.selectRental('R-201');
    expect(store.selectedId()).toBe('R-201');
    expect(store.selectedRental()?.customerName).toBe('Mai An');

    // Không mở HTTP khi chỉ đổi filter/selection local.
    expect(requested.length).toBe(1);
  });

  it('không cho chọn ID không nằm trong trang đã tải', () => {
    store.loadPage({ status: 'all', page: 2 });
    streams[0].next(page);
    store.selectRental('R-404');

    expect(store.selectedId()).toBeNull();
  });

  it('khi đổi query, dữ liệu trang và selection được reset', () => {
    store.loadPage({ status: 'all', page: 2 });
    streams[0].next(page);
    store.selectRental('R-202');

    store.loadPage({ status: 'active', page: 1 });
    expect(store.pageData()).toBeNull();
    expect(store.selectedId()).toBeNull();
    expect(store.load().kind).toBe('loading');
    expect(store.query()).toEqual({
      status: 'active', page: 1
    });
  });
});
```

**Tại sao dùng `Subject`?** Test có thể chủ động quyết định **khi nào** HTTP giả phát response. Không dùng thời gian thật, không phụ thuộc mạng và không cần đoán thứ tự do server.

**Tổng tiền trong test:** `R-201: 180.000 × 2 = 360.000 VND`; `R-202: 95.000 × 1 = 95.000 VND`; tổng hai mục trang là **455.000 VND**, không phải tổng của **43** đơn thuộc bộ lọc backend.

### 13.1. Test tính nhất quán khi response về ngược thứ tự

```ts
it('chỉ nhận kết quả của query mới nhất', () => {
  store.loadPage({ status: 'all', page: 1 });
  const oldStream = streams[0];

  store.loadPage({ status: 'active', page: 2 });
  const currentStream = streams[1];

  currentStream.next(page);
  oldStream.next({
    items: [{
      id: 'R-old',
      customerName: 'Dữ liệu cũ',
      dailyRateVnd: 100000,
      days: 1
    }],
    totalCount: 1,
    page: 1
  });

  expect(store.load().kind).toBe('success');
  expect(store.pageData()?.items.map(item => item.id))
    .toEqual(['R-201', 'R-202']);
  expect(store.query()).toEqual({
    status: 'active', page: 2
  });
  expect(requested.length).toBe(2);
});
```

Đặt test này bên trong cùng `describe` của phần 13. `oldStream.next()` sau khi `switchMap` unsubscribe không còn được pipeline effect nhận. `requestId` guard trong updater là một lớp bảo vệ bổ sung; khi test một callback được gọi trực tiếp bởi nguồn ngoài, cũng cần xác nhận request cũ bị bỏ.

### 13.2. Test lỗi không làm effect chết

```ts
it('HTTP lỗi rồi retry cùng query có thể thành công', () => {
  const query: RentalQuery = {
    status: 'completed',
    page: 1
  };

  store.loadPage(query);
  streams[0].error(new Error('HTTP 503'));
  expect(store.load().kind).toBe('error');
  expect(store.pageData()).toBeNull();

  store.loadPage(query);
  streams[1].next({
    items: [],
    totalCount: 0,
    page: 1
  });

  expect(store.load().kind).toBe('success');
  expect(store.pageData()?.items).toEqual([]);
  expect(store.totalCount()).toBe(0);
  expect(requested).toEqual([query, query]);
});
```

Ở đây cùng một query được tải lại vì phương thức effect **không áp `distinctUntilChanged()`** lên toàn input. Nếu ứng dụng thêm dedup theo query, phải có trigger refresh/revision riêng để không chặn thao tác thử lại.

### 13.3. Test lỗi đồng bộ khi gọi adapter

`defer()` trong Effect bảo vệ cả tình huống service throw trước khi trả Observable (ví dụ query có page không hợp lệ). Có thể cấu hình fake API ném lỗi đồng bộ và assert `load.kind='error'`, rồi gửi một query hợp lệ mới để kiểm tra Effect vẫn sống. Trong production, validation query cũng nên thực hiện ở UI/facade; server vẫn phải xác minh input.

### 13.4. Không dùng TestBed cho mọi hàm tính toán

Nếu thuật toán lọc/sort phức tạp, tách nó thành hàm thuần `visibleRentals(items, filter)` rồi test trực tiếp với array và string. ComponentStore test tập trung vào **state ownership, updater, effect, selector integration**; hàm thuần không cần DI.

## 14. Kiểm thử HTTP thật nhưng không dùng network

Ở tầng adapter và tích hợp, Angular cung cấp `HttpTestingController`. Test cho thấy HTTP xuất hiện khi gọi effect, không phải khi chỉ đọc selector hoặc đổi filter local:

```ts
// rentals-http.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  RentalsPageStore
} from './rentals-page.store';
import { RentalsApi } from './rentals.api';

describe('RentalsPageStore + HttpClient', () => {
  let store: RentalsPageStore;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        RentalsApi,
        RentalsPageStore
      ]
    });
    store = TestBed.inject(RentalsPageStore);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => httpMock.verify());

  it('đọc selector và lọc local không tạo GET', () => {
    expect(store.visibleItems()).toEqual([]);
    store.setFilterText('An');
    expect(store.visibleItems()).toEqual([]);
    httpMock.expectNone('/api/rentals');

    store.loadPage({ status: 'active', page: 2 });
    const req = httpMock.expectOne(request =>
      request.method === 'GET' &&
      request.url === '/api/rentals' &&
      request.params.get('status') === 'active' &&
      request.params.get('page') === '2'
    );

    req.flush({
      items: [{
        id: 'R-201',
        customerName: 'Mai An',
        dailyRateVnd: 180000,
        days: 2
      }],
      totalCount: 43,
      page: 2
    });

    expect(store.load().kind).toBe('success');
    expect(store.totalCount()).toBe(43);

    store.setFilterText('Mai');
    store.visibleItems();
    httpMock.expectNone('/api/rentals');
  });

  it('query B thay thế GET A đang chờ ở client', () => {
    store.loadPage({ status: 'all', page: 1 });
    const oldRequest = httpMock.expectOne(request =>
      request.url === '/api/rentals' &&
      request.params.get('status') === 'all'
    );

    store.loadPage({ status: 'active', page: 2 });
    expect(oldRequest.cancelled).toBeTrue();

    const currentRequest = httpMock.expectOne(request =>
      request.url === '/api/rentals' &&
      request.params.get('status') === 'active'
    );
    currentRequest.flush({
      items: [],
      totalCount: 0,
      page: 2
    });

    expect(store.load().kind).toBe('success');
    expect(store.pageData()?.items).toEqual([]);
  });
});
```

Đối với request đã được `HttpTestingController.expectOne()` lấy ra, **không gọi `flush()` sau khi nó đã bị hủy**; test backend có thể không cho flush request canceled. Nếu muốn mô phỏng một nguồn cố phát sau unsubscribe, dùng fake `Subject` ở unit test Effect.

**Lưu ý về môi trường test:** ví dụ giả định phiên bản Angular/NgRx đã đăng ký Effect của ComponentStore khi instance được inject. Nếu chạy trong cấu hình scheduling khác, cần đồng bộ bằng testing utilities phù hợp với phiên bản đang dùng, không thêm `setTimeout()` tùy tiện. Không chạy test ở đây trên một repository cụ thể; đây là mã giáo trình cần được biên dịch trong dự án tích hợp.

## 15. Kiểm thử scope DI: cùng subtree thì cùng instance, hai page thì riêng

Kiểm tra provider là bài test **kiến trúc**, không phải chỉ test logic filter:

```ts
import { Component, inject } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { EMPTY } from 'rxjs';
import { RentalsPageStore } from './rentals-page.store';
import { RentalsApi } from './rentals.api';

@Component({
  selector: 'app-test-sidebar',
  standalone: true,
  template: ''
})
class TestSidebarComponent {
  readonly store = inject(RentalsPageStore);
}

@Component({
  selector: 'app-test-page',
  standalone: true,
  imports: [TestSidebarComponent],
  providers: [RentalsPageStore],
  template: '<app-test-sidebar></app-test-sidebar>'
})
class TestPageComponent {
  readonly store = inject(RentalsPageStore);
}

describe('ComponentStore DI scope', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [{
        provide: RentalsApi,
        useValue: { list: () => EMPTY }
      }]
    });
  });

  it('parent và child dùng chung instance', () => {
    const fixture = TestBed.createComponent(TestPageComponent);
    fixture.detectChanges();
    const parent = fixture.componentInstance.store;
    const sidebar = fixture.debugElement
      .query(By.directive(TestSidebarComponent))
      .componentInstance as TestSidebarComponent;

    expect(sidebar.store).toBe(parent);
    fixture.destroy();
  });

  it('hai page components có hai store instances', () => {
    const first = TestBed.createComponent(TestPageComponent);
    const second = TestBed.createComponent(TestPageComponent);

    expect(first.componentInstance.store)
      .not.toBe(second.componentInstance.store);

    first.destroy();
    second.destroy();
  });
});
```

Trong spec trên, fake API không được gọi trong hai test này; `EMPTY` chỉ là giá trị phòng trường hợp effect bị kích hoạt khi mở rộng fixture. Test xác minh **injector** chứ không cần server thật.

Khi route có provider thay vì component, cần dùng router testing hoặc tạo route injector tương ứng. Cũng nên kiểm tra custom `RouteReuseStrategy` có làm lifetime khác với giả định không.

### 15.1. Phát hiện provider shadowing bằng test

Nếu có người thêm `providers: [RentalsPageStore]` vào `TestSidebarComponent`, test `expect(sidebar.store).toBe(parent)` sẽ thất bại. Đó là tín hiệu rõ ràng về **two instances**; không nên “sửa” bằng việc thêm subscription đồng bộ hai state.

### 15.2. Kiểm tra teardown

Trong ứng dụng thực, có thể bổ sung test hủy fixture trong khi HTTP đang chờ và xác minh subscription bị unsubscribe. Với ComponentStore được cung cấp theo injector, lifecycle có thể được quan sát thông qua request cancellation hoặc spy vào cleanup adapter. Nếu Store được cung cấp ở root, hủy component **không** tương đương hủy store — kết quả test phải dựa trên scope thật.

Không dùng thực nghiệm này để khẳng định server đã rollback một POST. Cancellation của HTTP ở client và kết quả side effect tại backend là hai vấn đề khác.

## 16. Khi nào giữ ComponentStore, khi nào chuyển scope hoặc giải pháp?

Không cần migration chỉ vì codebase có cả `ComponentStore` và `SignalStore`. Hãy xét những câu hỏi thực tế:

| Tình huống quan sát | Quyết định nên cân nhắc | Cần kiểm chứng |
| --- | --- | --- |
| Một trang có state UI + RxJS async độc lập | **Giữ ComponentStore ở component/route** | Chỉ một owner tải, cleanup đúng |
| Bảng và sidebar không chia sẻ selection | **Dời provider lên ancestor chung** | DI identity test |
| Hai tab hủy request của nhau | **Tách store instance theo tab** | Test A/B đồng thời |
| Nhiều trang cùng cần entity cache | **Tách data repository/global state**, local view stores | TTL, account isolation, request count |
| State thật sự chia sẻ toàn app | Có thể root/global Store tùy kiến trúc | Ownership, logout/reset, feature access |
| Chỉ hai cờ UI, không I/O | Angular Signals/service đơn giản có thể đủ | Tránh boilerplate |
| Team dùng SignalStore cho code mới | Giữ legacy ổn định, lập kế hoạch migration khi có lý do | Cost/benefit + tests |
| ComponentStore root giữ dữ liệu riêng của user | Giảm scope hoặc reset/partition theo session | Security, SSR lifecycle |
| Mỗi widget tự gọi cùng endpoint khi init | Một owner/repository cache | HttpTestingController.expectOne |
| State bị copy qua global Store và local store | Định nghĩa single source of truth | Invariant sau update/delete |

### 16.1. Không biến “scope local” thành giới hạn chức năng

ComponentStore có thể phối hợp RxJS với router params, global NgRx selectors và API services. “Local” ở đây mô tả **ownership và vòng đời instance**, không nói rằng store chỉ được đọc giá trị của component hoặc không được gọi HTTP. ComponentStore effect hoàn toàn có thể quản lý GET; selector vẫn phải thuần.

### 16.2. Không chuyển lên root để “tối ưu” khi hai UI cần độc lập

Một cache dữ liệu dùng chung và hai view states cục bộ có thể tối ưu hơn một root ComponentStore duy nhất cho cả query A/B. Việc tối ưu số GET cần giải quyết ở **tầng dữ liệu**, trong khi việc độc lập filter/selection cần giải quyết ở **tầng view state**.

### 16.3. ComponentStore không buộc phải biến thành NgRx Store global

Global NgRx Store có ưu điểm event sourcing qua actions/reducers, DevTools time travel và chính sách state chia sẻ rõ. ComponentStore phù hợp với state cục bộ có updater/effect đơn giản hơn. Khi migration, hãy lập bản đồ trường state, semantics của từng updater, async concurrency và provider ownership. Không đổi API cơ học rồi cho rằng behavior giữ nguyên.

## 17. ComponentStore và NgRx SignalStore: khác giao diện, cùng câu hỏi về scope

Trong codebase hiện đại, có thể bắt gặp cả hai thư viện.

```ts
// ComponentStore:
class ExampleComponentStore extends ComponentStore<State> {
  readonly filter$ = this.select(state => state.filter);
  readonly updateFilter = this.updater(
    (state, filter: Filter) => ({ ...state, filter })
  );
}

// SignalStore (phác thảo API tương ứng):
const ExampleSignalStore = signalStore(
  withState({ filter: initialFilter }),
  withMethods(store => ({
    updateFilter(filter: Filter): void {
      patchState(store, { filter });
    }
  }))
);
```

Đây là hai **ví dụ rút gọn tách biệt**, giả định các type/import liên quan tồn tại. Không trộn `this.updater()` của ComponentStore với `patchState()` từ `@ngrx/signals` trên cùng một object. ComponentStore cũng có `this.patchState()` riêng trên class; tên giống nhau không đồng nghĩa cùng hàm, kiểu và lifecycle.

| Đặc điểm | ComponentStore | SignalStore |
| --- | --- | --- |
| Mô hình khai báo | Class kế thừa `ComponentStore<State>` | Factory `signalStore(features...)` |
| Đọc cơ bản | Observable `select()` | Signal state/computed |
| Đọc bằng Signal | `selectSignal()` theo version | Signal-native |
| Cập nhật | `setState/patchState/updater` | `patchState/withMethods` |
| Bất đồng bộ | `this.effect()` trả pipeline RxJS | `rxMethod()`/service theo plugin/version |
| Scope | Angular provider component/route/root | Angular provider component/route/root |
| Khuyến nghị chọn | Theo codebase, team, behavior và tests | Tương tự, không chỉ vì API mới |

**Bài học chung:** Dù dùng Observable-first hay Signal-first, **DI scope vẫn quyết định instance nào giữ state**. Nếu một store mới được cung cấp sai scope, các vấn đề hai tabs hủy GET hoặc hai widgets không chia sẻ selection vẫn có thể xảy ra.

## 18. Phần đặc biệt: SSR, account switch và resource cleanup

Đối với ứng dụng cho thuê có thông tin khách hàng, việc chọn scope còn là vấn đề **cách ly dữ liệu**:

1. **SSR:** không đặt cache chứa dữ liệu người dùng trong biến module-level dùng chung giữa các HTTP requests của server. Angular DI của mỗi request hoặc một nguồn dữ liệu theo request phải bảo đảm không lộ dữ liệu chéo.
2. **Root ComponentStore:** khi user đăng xuất hoặc đổi tài khoản, phải reset state, hủy/cô lập request đang chờ và không hiển thị rental của user cũ.
3. **Route reuse:** một instance được giữ lại có thể hợp lệ nếu UX cần khôi phục màn hình, nhưng phải rõ key theo user/route và thời hạn cache.
4. **Side effect:** browser storage, timers, WebSocket và DOM listeners cần owner có cleanup rõ ràng; không để ngầm trong selector.
5. **Đa cửa sổ/tab trình duyệt:** ComponentStore trong mỗi tab thông thường là instance bộ nhớ riêng. Muốn đồng bộ giữa tabs cần một cơ chế khác (backend/BroadcastChannel/storage events tùy chính sách), không chỉ cung cấp store ở root.
6. **Bảo mật:** payload HTTP và action/log có thể chứa dữ liệu nhạy cảm; lưu tối thiểu thông tin cần hiển thị, không đưa token hoặc raw error vào debug state.

NgRx ComponentStore có vòng đời hủy gắn với instance và các Effect/subscriptions do nó quản lý. Tuy nhiên, nếu tự tạo subscription ngoài `this.effect()` hoặc truyền resource bên ngoài, cần xem trách nhiệm cleanup của tài nguyên ấy. Không giả định mọi Subscription trong cả ứng dụng đều tự được hủy chỉ vì có một ComponentStore.

## 19. Các lỗi phổ biến khi đánh giá phạm vi ComponentStore

| Sai lầm | Hậu quả | Cách kiểm tra/sửa |
| --- | --- | --- |
| Dựa vào tên thư mục `shared/` để suy singleton | Kết luận sai DI scope | Tìm provider và cây injector |
| Chỉ tìm `@Injectable()` | Không biết provider owner | Tìm root/route/component providers |
| Parent và child đều provide store | Selection không đồng bộ | Identity test, dời provider lên ancestor |
| Tạo store root cho hai tabs độc lập | Query B hủy GET A | Test đa instance, scope theo tab |
| Mỗi widget tự gọi load ở `ngOnInit` | HTTP trùng | Một owner load, cache policy |
| Coi effect của ComponentStore là global NgRx Effect | Sai cách đăng ký lifecycle | Dùng `this.effect()` và provider local |
| Dùng `provideEffects(ComponentStoreClass)` | Lẫn hai thư viện | `providers: [StoreClass]` hoặc `provideComponentStore()` |
| Tưởng `provideComponentStore()` là required cho mọi class | Refactor không cần thiết | Chỉ cần helper khi dùng hooks/semantics tương ứng |
| Store local nhưng giữ auth user copy writable | Dễ lệch với auth global | Chia sẻ read-only source, local view state |
| Selector tự gọi HTTP hoặc ghi storage | Side effect khi đọc | I/O trong Effect/service có owner |
| Updater mutate trực tiếp state | Selector stale, khó test | Trả state mới bất biến |
| `this.patchState({ nested: { x } })` tưởng deep merge | Mất field nested còn lại | Spread đối tượng con đầy đủ |
| Lưu totalCount bằng số phần tử page | Sai với server pagination | Giữ metadata backend |
| Coi `items=[]` là lỗi/no data ở mọi trạng thái | UI sai loading/error | State union idle/loading/success/error |
| HTTP lỗi làm toàn effect complete | Không nhận retry | `catchError` trong inner stream |
| `switchMap` cho thanh toán nghĩ đã hủy server | Mutation có thể xảy ra | Idempotency/version và toán tử thích hợp |
| Khi logout không reset root cache | Lộ dữ liệu tài khoản trước | Account isolation + teardown |
| Chuyển tất cả sang SignalStore vì phiên bản mới | Tốn công, thay đổi behavior | Migration dựa trên mục tiêu và tests |
| Không kiểm tra version thực trước khi dùng selectSignal/hooks | Lỗi build/API mismatch | Package tree + tài liệu đúng phiên bản |

## 20. Bài thực hành: phân tích codebase quản lý đơn thuê

Giả sử người học nhận được các đoạn sau trong một codebase **mô phỏng** (không phải kết quả tìm thấy trong repository thật):

```ts
@Injectable()
class RentalsPageStore extends ComponentStore<RentalsPageState> {
  // select / updater / effect ...
}

@Component({
  selector: 'app-rentals-page',
  providers: [RentalsPageStore],
  template: '<app-rentals-list /><app-rental-sidebar />'
})
class RentalsPageComponent {
  readonly store = inject(RentalsPageStore);
}

@Component({
  selector: 'app-rental-sidebar',
  providers: [RentalsPageStore] // Cố ý đáng nghi.
})
class RentalSidebarComponent {
  readonly store = inject(RentalsPageStore);
}
```

Đồng thời, một tính năng khác mở hai tab đơn thuê trong một workspace; mỗi tab cần query và selection độc lập. Ngoài ra, API trả trang dữ liệu:

```json
{
  "items": [
    {
      "id": "R-201",
      "customerName": "Mai An",
      "dailyRateVnd": 180000,
      "days": 2
    },
    {
      "id": "R-202",
      "customerName": "Minh Châu",
      "dailyRateVnd": 95000,
      "days": 1
    }
  ],
  "page": 2,
  "totalCount": 43
}
```

### Nhiệm vụ

1. Nêu cách dùng `rg` để tìm ComponentStore classes, constructor, providers, điểm inject, lifecycle hooks và HTTP effects trong repository được phép.
2. Lập inventory gồm file/class, state type, provider owner, consumer, scope, async source và rủi ro request trùng.
3. Dự đoán liệu `RentalsPageComponent` và `RentalSidebarComponent` trong snippet có cùng instance hay không. Sửa provider để sidebar đọc đúng selected rental của trang.
4. Với hai tab độc lập, chọn nơi provide `RentalsPageStore` để query B **không hủy** GET của tab A. Giải thích vì sao root store với một `switchMap` toàn cục có thể sai.
5. Định nghĩa state có `query`, `pageData`, `filterText`, `selectedId` và `load`. Không lưu thêm writable `visibleRentals`/`selectedRental`.
6. Dùng `select()` hoặc `selectSignal()` dẫn xuất danh sách sau filter trong trang và selected rental.
7. Viết updater lọc tên khách trên trang **không gọi API**; viết effect tải server có `switchMap`, xử lý error và cho retry cùng query.
8. Kiểm thử query A → B, B success trước A; xác nhận response cũ không ghi đè B và local filter/selection không tạo GET.
9. Kiểm thử một root/component scope bằng identity test, không dựa vào class name hoặc dữ liệu giống nhau.
10. Đề xuất kiến trúc khi 5 màn hình cùng cần cache entity nhưng mỗi màn hình có filter riêng; trình bày data owner và view owners.
11. Xác nhận phiên bản `@ngrx/component-store` đã cài trước khi áp dụng `selectSignal()`, `provideComponentStore()` hoặc hooks; không mặc định mọi version đều có cùng API.

### Dữ kiện tự đối chiếu

- Trong snippet, sidebar có `providers: [RentalsPageStore]` nên **tạo instance riêng**, không chia sẻ instance của trang. Bỏ provider ở sidebar nếu nó nằm trong subtree của trang, và xác nhận bằng DI identity test.
- Với danh sách trang 2, **số mục tải là 2** nhưng **`totalCount=43`** là tổng số đơn theo filter backend. Không được thay totalCount bằng 2.
- Tổng tiền của hai bản ghi hiện có là **455.000 VND**: `180.000 × 2 + 95.000 × 1`.
- Khi lọc cục bộ theo `'Mai An'`, danh sách còn R-201 và tổng các mục hiển thị là **360.000 VND**; `pageData.items` vẫn có **2** mục, `totalCount` vẫn **43**. Local filter không mở thêm GET.
- Khi hai tab cần query độc lập, một store instance cho mỗi tab cho phép hai yêu cầu chạy song song. Nếu owner mới cần cache chung, chia sẻ repository dữ liệu theo key nhưng giữ local query/selection riêng.
- HTTP 503 phải làm store chuyển sang error; lần Retry gửi query mới không bị lỗi cũ làm ngừng effect.

Đề bài không nói tất cả dữ kiện thuộc một chuỗi thao tác liên tục; **không cộng dồn tình huống độc lập** (chẳng hạn giữ nguyên một filter cũ trong bài test đang kiểm tra tab scope nếu không có yêu cầu).

## 21. Checklist trước khi kết luận phạm vi ComponentStore

1. **Đã xác định codebase/project đúng?** Không suy từ tên module ngoài hoặc package ở workspace khác.
2. **Đã xác minh version đã cài?** API ComponentStore có thể thay đổi; kiểm tra lockfile và typings.
3. **Đã tìm tất cả classes extends ComponentStore?** Bao gồm aliases, inheritance và feature packages.
4. **Đã tìm mọi provider owner?** Component, route, root và provider override trong child.
5. **Có bản đồ injector?** Không suy rằng cùng class nghĩa là cùng instance.
6. **Đã biết vòng đời thực tế?** Tạo/hủy component, route reuse và SSR scope.
7. **Đã biết consumers nào đọc, consumers nào ghi?** Table/sidebar/toolbar/facade.
8. **Có một nguồn sự thật cho entity data?** Tránh hai writable copies thiếu đồng bộ.
9. **State cục bộ có bao gồm query/filter/selection phù hợp không?** Không đưa selection của một widget vào global nếu không cần.
10. **Có phân biệt draft, submitted query và page response?** Mỗi field có ý nghĩa rõ.
11. **Có phân biệt page count và backend totalCount?** Không suy toàn dataset từ một trang.
12. **Có một owner kích hoạt GET?** Tránh nhiều `ngOnInit` cùng load.
13. **Effect có đúng concurrency?** `switchMap` latest GET; mutation có idempotency/version riêng.
14. **catchError đặt trong inner stream?** Retry sau lỗi phải hoạt động.
15. **Có xử lý stale result?** Request ID/key và guard theo policy khi cần.
16. **Selectors thuần và đồng bộ?** Không gọi HTTP, storage hoặc mutate state.
17. **Updaters bất biến?** Không sửa trực tiếp object/mảng state.
18. **Có test DI identity?** Same subtree share; two page instances independent.
19. **Có test HTTP dedup/không GET khi đổi filter local?** Dùng fake API/HttpTestingController.
20. **Có test cleanup đúng scope?** Hủy component không đồng nghĩa hủy root service.
21. **Account isolation được bảo vệ?** Reset/cache key theo user, không rò SSR state.
22. **Có lý do thật để migration?** Đừng đổi ComponentStore thành SignalStore chỉ theo xu hướng.
23. **Đã ghi kết luận bằng chứng?** Nêu path/provider/consumer và test, không chỉ một phỏng đoán.
24. **Đã tách quyết định DI scope khỏi HTTP caching?** Hai bài toán liên quan nhưng không đồng nhất.

## 22. Mẫu báo cáo audit cho một codebase thật

Sau khi có quyền đọc code, hãy kết luận bằng bảng ngắn có thể kiểm chứng:

| Mục | Giá trị cần điền khi audit |
| --- | --- |
| Package/version | Từ lockfile/package tree đã kiểm tra |
| Store class/path | Tên class và đường dẫn source thực |
| Generic state type | State interface và các trường nguồn/derived |
| Provider owner | Root/route/component và vị trí khai báo |
| Scope thực tế | Per app, per route, per component/tab |
| Consumers | Danh sách component/service inject |
| Side effects | API, storage, timer, WebSocket + error/cancellation |
| Shared source | Global Store/repository nào đang cấp dữ liệu |
| Rủi ro | Duplicate GET, stale result, DI shadowing, account leak |
| Evidence | Path/dòng code và test DI/HTTP tương ứng |
| Khuyến nghị | Giữ scope, dời provider, chia owner, hoặc migration |
| Độ chắc chắn | Đã xác minh / giả thuyết cần test |

**Không điền các mục này bằng suy đoán.** Nếu chưa đọc được source files hoặc chưa chạy test, ghi “chưa xác minh” thay vì kết luận store chắc chắn root hoặc chắc chắn tự cleanup. Khi được giao quyền audit thực tế, kết quả phải gắn với version và đường dẫn cụ thể của repository đó.

## Kết luận

Để **xác định phạm vi NgRx ComponentStore trong codebase đang sử dụng**, cần nhìn cả bốn yếu tố: **class và API**, **provider/DI lifetime**, **ownership của dữ liệu**, và **luồng bất đồng bộ**. ComponentStore được định nghĩa ở một file không mặc nhiên sống theo scope của file đó; chính component, route hoặc root provider mới quyết định **instance nào** sở hữu query, selection và request. `select()`/`selectSignal()` dẫn xuất dữ liệu, `updater()` cập nhật state bất biến, `effect()` điều phối HTTP và cancellation — nhưng tất cả chỉ hoạt động đúng khi những consumer cần chia sẻ thực sự inject **cùng instance**, và những trang phải độc lập thực sự có **instance riêng**.

Khi kế thừa code, hãy **inventory trước, đổi kiến trúc sau**. Nếu local state có chủ sở hữu rõ, không cần chuyển tất cả sang NgRx Store global hay SignalStore. Nếu dữ liệu được dùng chung còn filter/selection độc lập, tách **shared data owner** khỏi **local view owners**. Dùng unit test state/effect, `HttpTestingController` và DI identity test để biến quyết định scope thành điều có thể chứng minh, thay vì chỉ dựa vào tên class hay cấu trúc thư mục. Đó là cách tổ chức state và luồng sự kiện vững chắc trong `ANGULAR_REACTIVE_PROGRAMMING`.

## Tài liệu tham khảo

- NgRx — [ComponentStore API](https://ngrx.io/api/component-store/ComponentStore): `select()`, `selectSignal()`, `updater()`, `effect()`, `patchState()`, `destroy$`.
- NgRx — [ComponentStore guide](https://ngrx.io/guide/component-store): local state và cách cung cấp ComponentStore.
- NgRx — [ComponentStore lifecycle](https://ngrx.io/guide/component-store/lifecycle): `OnStoreInit`, `OnStateInit`, `provideComponentStore()`.
- NgRx — [Store](https://ngrx.io/guide/store): global state, action/reducer và selectors.
- NgRx — [SignalStore](https://ngrx.io/guide/signals/signal-store): Signal-native state và provider scopes.
- Angular — [Hierarchical dependency injection](https://angular.dev/guide/di/hierarchical-dependency-injection): cách provider scope quyết định instance.
- Angular — [Route providers](https://angular.dev/guide/routing/define-routes): cách cấu hình route/route-scoped services.
- Angular — [HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController`, request matching, `flush()` và cancellation.
- RxJS — [switchMap](https://rxjs.dev/api/operators/switchMap): thay inner stream khi input mới tới.
