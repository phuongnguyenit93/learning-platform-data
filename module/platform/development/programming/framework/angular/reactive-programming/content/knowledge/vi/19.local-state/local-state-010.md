# Xác định dấu hiệu cần nâng state lên service hoặc store

Một component Angular thường bắt đầu với vài biến cục bộ: **isOpen**, **selectedTab**, **query**, **items**, **loading**. Đây là thiết kế tốt khi chỉ component đó cần đọc và sửa chúng. Nhưng sau một thời gian, cùng một tập dữ liệu có thể xuất hiện ở component bộ lọc, danh sách, bảng thống kê, thanh công cụ và một route khác. Khi đó, câu hỏi không phải “có nên dùng NgRx cho chuyên nghiệp không?”, mà là **ai thực sự sở hữu state, ai tiêu thụ nó, state cần sống bao lâu và có bao nhiêu tác vụ bất đồng bộ phải phối hợp?**

**Nâng state** (*lifting state*) là di chuyển quyền quản lý một trạng thái từ component hiện tại lên một owner phù hợp hơn, ví dụ **component cha**, **service có scope theo feature**, **service cấp ứng dụng** hoặc **store có action/reducer/effect**. Mục tiêu là tránh các bản sao state trái ngược, làm rõ điểm cập nhật và quản lý đúng vòng đời; **không có nghĩa đưa mọi biến UI vào global store**.

Bài này thuộc chương **Trạng thái cục bộ** của module **ANGULAR_REACTIVE_PROGRAMMING**. Toàn module hướng đến tổ chức trạng thái và sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ với bất đồng bộ, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Vì vậy, ta sẽ xem dấu hiệu “đã đến lúc nâng state”, tiêu chí chọn phạm vi quản lý, ví dụ chuyển từ local Signal sang feature-scoped service, cách cân nhắc NgRx và phép kiểm thử bảo vệ hành vi sau khi chuyển.

Sau bài học, bạn có thể:

1. Phân biệt **UI state**, **state nghiệp vụ**, **remote/server state**, **derived state** và **URL state**.
2. Nhận diện dấu hiệu cần nâng state qua **số consumer**, **quyền ghi**, **vòng đời**, **trùng lặp request**, **mâu thuẫn dữ liệu** và **chi phí điều phối**.
3. Giữ state cục bộ khi không có lý do nâng, thay vì chọn global store chỉ vì component lớn.
4. Lựa chọn giữa **component cha**, **component-provided service**, **route-scoped service**, **root service** và **NgRx Store**.
5. Tổ chức **WritableSignal riêng tư**, **ReadonlySignal/computed công khai**, command methods và luồng **RxJS** để giữ một nguồn sự thật.
6. Chuyển state từng bước mà vẫn bảo vệ hủy HTTP, quyền cập nhật request hiện hành và thao tác của nhiều consumer.
7. Viết kiểm thử cho vòng đời owner, số lần gọi API và tính nhất quán giữa các component.
8. Dùng một bộ câu hỏi ra quyết định thay vì một ngưỡng cứng như “trên ba component thì phải dùng NgRx”.

## 1. Trước khi nâng state: hiểu state đang thuộc loại nào

Không phải mọi dữ liệu xuất hiện trong component đều nên cùng chuyển vào service hoặc store. Hãy phân loại theo **nguồn gốc và mục đích**, sau đó mới xét nơi đặt nó.

| Loại state | Ví dụ | Owner thường hợp lý |
| --- | --- | --- |
| **UI tạm thời** | Dropdown mở, input đang focus, hover, vị trí tooltip | Component/directive chứa UI đó |
| **Bản nháp chỉnh sửa** | Form đang nhập nhưng chưa lưu, validation errors tạm thời | Form component hoặc editor-scoped service |
| **Lựa chọn được chia sẻ trong một feature** | Bộ lọc sản phẩm dùng bởi danh sách và biểu đồ | Component cha hoặc feature-scoped service |
| **Remote/server state** | Danh sách trả từ API, error/loading/stale metadata | Resource/query cache/service/store theo phạm vi dữ liệu |
| **State nghiệp vụ qua nhiều màn hình** | Giỏ hàng, cấu hình quy trình, quyền truy cập đã chuẩn hóa | Service cấp feature/app hoặc NgRx tùy yêu cầu |
| **URL/navigation state** | Product ID, trang phân trang, bộ lọc cần chia sẻ link | Router URL/query params làm nguồn sự thật khi hợp lý |
| **Derived state** | Tổng tiền, số item đã chọn, nhãn lọc | **computed**/selector, không lưu bản sao writable nếu tính được |
| **Sự kiện** | “Nhấn lưu”, “gửi thanh toán”, “retry” | Action/event stream; không phải mọi event đều là state lâu dài |

**Một Signal không đồng nghĩa “chỉ dùng trong component”.** Signals có thể nằm ở component, service hoặc store. Và **Observable không đồng nghĩa global state**: Observable có thể chỉ mô tả event stream cục bộ. Chọn container theo **owner của dữ liệu**, không theo tên API.

### Ví dụ phân biệt dữ liệu và phép dẫn xuất

~~~typescript
import { computed, signal } from '@angular/core';

type CartLine = {
  id: string;
  quantity: number;
  unitPrice: number;
};

const lines = signal<readonly CartLine[]>([]);

// Không lưu thêm một writable Signal rồi phải tự đồng bộ nó.
const total = computed(() =>
  lines().reduce(
    (sum, line) => sum + line.quantity * line.unitPrice,
    0,
  ),
);

// Chỉ riêng một dialog xác nhận dùng trạng thái này.
const confirmDialogOpen = signal(false);
~~~

Nếu nhiều component cùng đọc **total**, có thể cần nâng **lines** tới owner chung, nhưng **total vẫn là computed** từ lines. Còn **confirmDialogOpen** nên được giữ trong component dialog, trừ khi một coordinator thực sự cần điều khiển nó từ bên ngoài.

## 2. Các dấu hiệu rõ ràng cho thấy owner hiện tại đã quá hẹp

Một dấu hiệu đơn lẻ chưa đủ kết luận, nhưng các dấu hiệu lặp lại cho thấy **chi phí giữ state cục bộ đang tăng**.

### Dấu hiệu A — Nhiều consumer cần cùng một trạng thái hiện hành

Bộ lọc ở component A quyết định danh sách ở B và số liệu ở C. Nếu A, B, C đều có **query Signal** riêng và phải đồng bộ qua nhiều EventEmitter, dữ liệu có thể không nhất quán.

~~~text
Thiết kế dễ lệch:
FilterComponent.query ──event──> ListComponent.query
                      └──event──> SummaryComponent.query

Một đường cập nhật bị bỏ sót → danh sách hiển thị A, thống kê dùng B.

Thiết kế có owner chung:
              FeatureStore.query
                 /          \
         FilterComponent   ListComponent
                              |
                         SummaryComponent
~~~

Trường hợp ba **sibling component** phụ thuộc vào cùng bộ lọc thường phù hợp với **component cha sở hữu Signal** hoặc **service cung cấp tại cha**. Không cần lập tức đưa state vào root.

### Dấu hiệu B — Nhiều điểm ghi phải tuân cùng bất biến

Ví dụ chỉnh số lượng ở giỏ hàng phải bảo đảm **quantity >= 1**, cập nhật tổng và giữ đúng mã sản phẩm. Nếu nhiều component viết trực tiếp vào array của nhau, quy tắc nghiệp vụ sẽ bị nhân bản.

Cần một **command method** ở owner chung:

~~~typescript
function setQuantity(productId: string, quantity: number): void {
  if (!Number.isInteger(quantity) || quantity < 1) return;

  lines.update((current) =>
    current.map((line) =>
      line.id === productId
        ? { ...line, quantity }
        : line,
    ),
  );
}
~~~

Đưa command vào owner chung không chỉ giúp chia sẻ giá trị; nó tạo **một nơi thực thi bất biến**. Khi nhiều phần ứng dụng cần phát lệnh, service hoặc store có ranh giới rõ thường dễ kiểm soát hơn một chuỗi callback xuyên component.

### Dấu hiệu C — State phải sống lâu hơn component đang giữ nó

Người dùng rời trang tìm kiếm rồi quay lại. Nếu cần giữ bộ lọc/giỏ hàng/draft ở cấp feature hoặc toàn phiên, state đặt trong component bị destroy sẽ mất.

Nhưng cần hỏi **tại sao phải giữ**:

- Bộ lọc cần chia sẻ link/back-forward? **URL** có thể là nguồn sự thật tốt nhất.
- Một bản nháp phải giữ khi chuyển giữa các bước? **Wizard parent** hoặc service theo route/feature có thể đủ.
- Giỏ hàng phải giữ giữa nhiều feature và cập nhật qua nhiều sự kiện? Service root hoặc store có thể phù hợp.
- Một dialog đã đóng có nên giữ trạng thái focus? Thường **không**; việc state bị hủy là đúng.

**Sống lâu hơn view** là lý do nâng owner, không tự động là lý do chọn singleton cấp ứng dụng.

### Dấu hiệu D — Hai nơi vô tình gọi cùng API hoặc tạo hai cache không khớp

Component danh sách và biểu đồ cùng subscribe vào hai nguồn HTTP cold riêng để lấy cùng tập sản phẩm. Có thể tạo **hai request**, hai thời điểm cập nhật và hai thông báo lỗi khác nhau.

Một data service dùng chung Observable với **shareReplay** hoặc một Resource được cung cấp trong scope thích hợp có thể giải quyết việc **deduplicate** theo cùng khóa. Nhưng đó là **chia sẻ việc tải dữ liệu**, không nhất thiết phải đưa toàn bộ state UI như isOpen vào store.

### Dấu hiệu E — Điều phối bất đồng bộ không còn thuộc một view

Có request mới-hủy-cũ, retry, refresh, cache, optimistic update, lỗi từ nhiều widget hoặc quyền áp dụng response theo requestId. Nếu mỗi component tự có **loading/error/data**, rất dễ xuất hiện response cũ ghi đè response mới.

Nâng **state về dữ liệu tải và việc điều phối request** tới owner chung giúp thống nhất chính sách **switchMap**, requestId, cache, error handling. Trong khi đó, trường **input đang focus** của từng component vẫn cục bộ.

### Dấu hiệu F — Dự án cần quan sát, kiểm thử và tái dựng luồng thay đổi

Khi nhiều feature có thao tác đồng thời, việc biết **ai thay state, action nào dẫn tới kết quả và có thể tái hiện lỗi không** trở thành yêu cầu thực sự. Đây là một yếu tố nghiêng về **NgRx** hoặc một kiến trúc state có action rõ ràng, đặc biệt nếu đã có quy ước, DevTools và test reducer/effect.

**Nhu cầu debug, audit và tính nhất quán quan trọng hơn số dòng code**. Một màn hình có 1.000 dòng nhưng cô lập vẫn có thể dùng local state; một quy trình nhỏ nhưng trải qua nhiều route và nhiều tác vụ có thể cần store.

## 3. Dấu hiệu KHÔNG nên vội nâng state

Có những triệu chứng trông giống “state phức tạp” nhưng nâng lên global store lại làm vấn đề tệ hơn.

| Tình huống | Vì sao nên cân nhắc giữ local? |
| --- | --- |
| Một component duy nhất đọc và ghi state | Không có consumer thứ hai, nên nâng tạo thêm API và vòng đời |
| **isOpen**, hover, focus, tooltip position | Dữ liệu gắn với view/DOM cụ thể, dễ thành stale khi view đóng |
| Một form đang gõ, chưa commit | Dùng component/form owner; chỉ phát trạng thái đã xác nhận nếu cần |
| Một computed dài nhưng thuần, không có side effect | Tách helper/computed để dễ đọc, chưa cần service |
| Một HTTP GET dùng riêng một view | **resource** trong component hoặc **AsyncPipe/toSignal** có thể đủ |
| Hai component không có nhu cầu đồng bộ | Tên biến giống nhau không có nghĩa cần state chung |
| Chỉ muốn tránh truyền một **@Input** qua một cấp cha | Input/output hoặc model binding có thể rõ ràng hơn một singleton |
| Chưa rõ dữ liệu cần tồn tại sau khi rời trang không | Giữ owner hẹp, đợi xác nhận yêu cầu vòng đời |

**Lifting state có chi phí**: thêm service/action, phải quyết định reset lúc nào, nguy cơ chia sẻ dữ liệu sai user/tenant, tăng coupling giữa feature và có thể lưu dữ liệu stale quá lâu. Trước khi chuyển, hãy viết thành lời một nhu cầu mà owner mới thực sự đáp ứng.

## 4. Các phạm vi owner từ hẹp tới rộng

Có nhiều mức ở giữa local component và global NgRx Store.

~~~text
Component/directive local Signal
           |
           v
Common parent Signal (Input/Output, model)
           |
           v
Component-scoped service (providers của parent)
           |
           v
Route/feature-scoped service (route providers / feature boundary)
           |
           v
Root singleton service / root query cache
           |
           v
App-wide NgRx Store (feature slices, actions, effects)
~~~

Các mức trên là **khả năng tổ chức**, không phải một thứ bậc bắt buộc phải đi qua. Một service root rất đơn giản có thể là lựa chọn tốt hơn NgRx cho một trạng thái ít action nhưng dùng toàn ứng dụng; một feature có workflow rất phức tạp có thể dùng NgRx feature store nhưng không đưa trạng thái của từng tooltip vào đó.

| Owner | Vòng đời điển hình | Quyền truy cập | Hợp lý khi |
| --- | --- | --- | --- |
| **Component** | Khi component tồn tại | Component/template, con qua binding | State phục vụ một view |
| **Component cha** | Khi cha tồn tại | Con qua input/output hoặc binding | Sibling cần chung một lựa chọn |
| **Service trong providers của component** | Khi injector của cha tồn tại | Các descendant inject cùng instance | Nhiều widget cùng một feature panel, cần command/API rõ |
| **Service tại route/feature boundary** | Theo injector route/feature thực tế | Các component trong phạm vi route | State cần sống qua các view trong feature, reset khi rời scope |
| **Service providedIn: 'root'** | Gần vòng đời ứng dụng | Nhiều route/component | Dữ liệu thực sự cần dùng chung nhiều nơi |
| **NgRx Store / feature slice** | Theo cấu hình Store/feature và injector | Các consumer qua selector/action | Workflow toàn feature/app nhiều tác vụ, cần trace/reducer/effect |

**Lưu ý Angular DI:** Service khai báo **providedIn: 'root'** được tạo bởi root injector dù được inject từ một component ngắn hạn. Service khai báo ở **providers** của component có instance riêng cho phạm vi injector đó. Một route provider có vòng đời do **Router/EnvironmentInjector** quản lý, không được mặc định đồng nhất chính xác với việc component hiện tại bị destroy; cần kiểm tra chính sách route reuse/lazy loading và thời điểm giải phóng injector thực tế.

### Một sơ đồ quyết định nhỏ

~~~mermaid
flowchart TD
  A["State phục vụ ai?"] --> B{"Chỉ một view?"}
  B -->|Có| C["Giữ local Signal / form"]
  B -->|Không| D{"Có parent chung sống đủ lâu?"}
  D -->|Có| E["Parent state hoặc component-scoped service"]
  D -->|Không| F{"State cần tồn tại qua route/feature?"}
  F -->|Trong feature| G["Route/feature service hoặc feature store"]
  F -->|Nhiều feature| H{"Workflow phức tạp, nhiều action/side effect?"}
  H -->|Chưa| I["Root service có API rõ"]
  H -->|Có| J["NgRx Store/Effects phù hợp"]
~~~

Cây quyết định chỉ là định hướng. Yêu cầu **URL**, **bảo mật**, **cache theo key**, **SSR**, **offline** và **quyền reset** có thể thay đổi lựa chọn.

## 5. Đừng nhầm “share data” với “share mọi tương tác UI”

Giả sử feature quản lý sản phẩm gồm:

- **FilterPanel**: ô tìm kiếm và checkbox trạng thái.
- **ProductList**: danh sách từ API.
- **ResultSummary**: số sản phẩm và các phép tổng hợp.
- **DetailsDialog**: hộp thoại xem trước một sản phẩm.

Ta có thể quyết định:

| State | Ai cần | Nên đặt ở đâu? |
| --- | --- | --- |
| Raw text đang gõ trong FilterPanel | FilterPanel | Local nếu chỉ dùng cho UX nhập |
| **Committed query** và filter hiện hành | FilterPanel, List, Summary | Parent/feature-scoped store |
| **HTTP result + loading/error** theo query | List, Summary | Data owner chung trong feature |
| **Selected product ID** cần cả list và detail panel | Hai hoặc nhiều widget | Parent/feature store |
| **Dialog isOpen** | Nếu dialog chỉ tự đóng/mở | Local ở dialog hoặc parent chứa dialog |
| Tooltip hover của từng row | Từng row | Row component |
| Count/tổng từ danh sách kết quả | List, Summary | computed từ kết quả chung |
| Các tùy chọn trong URL cần bookmark | Router + mọi view | URL làm nguồn sự thật hoặc được đồng bộ có kiểm soát |

Quan trọng: **Một state có thể được chia sẻ để đọc nhưng giới hạn quyền ghi**. Ví dụ FilterPanel được phép gọi command **changeQuery**, trong khi ProductList chỉ đọc **results**. Không cần đưa WritableSignal ra ngoài để mọi component tự sửa dữ liệu.


## 6. Bước nâng nhỏ nhất: chuyển state lên component cha

Khi có đúng một cây component và vài component con cần dùng chung dữ liệu, **component cha** thường là owner tự nhiên. Ví dụ cha chứa lựa chọn tab và hai con: thanh tab điều khiển, bảng nội dung đọc.

~~~typescript
import {
  Component,
  input,
  output,
  signal,
} from '@angular/core';

@Component({
  standalone: true,
  selector: 'app-tab-buttons',
  templateUrl: './tab-buttons.html',
})
export class TabButtonsComponent {
  readonly activeTab = input.required<'overview' | 'history'>();
  readonly tabSelected = output<'overview' | 'history'>();
}
~~~

~~~html
<button
  type="button"
  [attr.aria-pressed]="activeTab() === 'overview'"
  (click)="tabSelected.emit('overview')"
>
  Tổng quan
</button>
<button
  type="button"
  [attr.aria-pressed]="activeTab() === 'history'"
  (click)="tabSelected.emit('history')"
>
  Lịch sử
</button>
~~~

Component cha:

~~~typescript
import { Component, signal } from '@angular/core';
import { TabButtonsComponent } from './tab-buttons.component';

@Component({
  standalone: true,
  selector: 'app-dashboard-tabs',
  imports: [TabButtonsComponent],
  templateUrl: './dashboard-tabs.html',
})
export class DashboardTabsComponent {
  readonly activeTab = signal<'overview' | 'history'>('overview');
}
~~~

~~~html
<app-tab-buttons
  [activeTab]="activeTab()"
  (tabSelected)="activeTab.set($event)"
/>

@switch (activeTab()) {
  @case ('overview') {
    <p>Nội dung tổng quan</p>
  }
  @case ('history') {
    <p>Nội dung lịch sử</p>
  }
}
~~~

**Ưu điểm:** source of truth nằm ở một nơi, có quan hệ Input/Output rõ ràng, state tự hủy cùng cha, không thêm injector/provider/service. Với hai con và một lựa chọn đơn giản, đây thường là giải pháp ít chi phí nhất.

**Khi nào một component cha không còn đủ thuận tiện?** Khi nhiều descendant ở các nhánh sâu phải nhận hàng loạt input/output chỉ để chuyển tiếp, hoặc state có **lifecycle HTTP, retry, cache, nhiều command và bất biến** cần tách khỏi view. Đó là lúc **component-scoped service** đáng cân nhắc.

**Đừng hiểu input drilling là dấu hiệu tự động cần global store.** Có thể dùng service cung cấp tại component cha để descendant inject cùng instance, mà vẫn giữ vòng đời theo cha.

## 7. Chuyển thành một service có scope theo feature panel

Ta xây dựng một panel tìm sản phẩm gồm ba widget: ô lọc, danh sách và bảng tổng hợp. Cả ba cần đọc **query** hoặc **kết quả API hiện hành**, nhưng không cần chia sẻ state với những panel khác hoặc route khác.

### 7.1. Định nghĩa state theo trạng thái nghiệp vụ

~~~typescript
// catalog-panel.types.ts
export type Product = {
  id: string;
  name: string;
  price: number;
};

export type CatalogLoadState =
  | { status: 'idle'; query: '' }
  | { status: 'loading'; query: string }
  | {
      status: 'success';
      query: string;
      data: readonly Product[];
    }
  | {
      status: 'error';
      query: string;
      message: string;
    };
~~~

Trường **query** đi kèm các nhánh tải dữ liệu để dễ phát hiện kết quả cũ thuộc yêu cầu nào. **success** với **data: []** là tải thành công nhưng rỗng; khác với **idle** khi chưa có query và **error** khi API thất bại.

Không lưu ba Signal độc lập **loading**, **error**, **items** nếu mọi tổ hợp của chúng có thể tạo trạng thái phi lý như “vừa loading vừa success của một query khác”. Một **discriminated union** giúp loại trừ nhiều trạng thái mâu thuẫn ngay từ kiểu dữ liệu.

### 7.2. Store bằng Signals + RxJS, chưa cần NgRx

~~~typescript
// catalog-panel.store.ts
import {
  DestroyRef,
  Injectable,
  computed,
  inject,
  signal,
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  Subject,
  catchError,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';
import type {
  CatalogLoadState,
  Product,
} from './catalog-panel.types';

@Injectable()
export class CatalogPanelStore {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  private readonly queryState = signal('');
  private readonly loadState = signal<CatalogLoadState>({
    status: 'idle',
    query: '',
  });

  private readonly searchRequests = new Subject<string>();

  // Public read-only API: không cho widget tự gọi set/update.
  readonly query = this.queryState.asReadonly();
  readonly view = this.loadState.asReadonly();

  readonly resultCount = computed(() => {
    const state = this.view();
    return state.status === 'success' ? state.data.length : 0;
  });

  readonly totalPrice = computed(() => {
    const state = this.view();

    return state.status === 'success'
      ? state.data.reduce((total, item) => total + item.price, 0)
      : 0;
  });

  constructor() {
    this.searchRequests.pipe(
      // Ý định mới thay ý định cũ: hủy HTTP cũ ngay.
      switchMap((query) => {
        if (query.length === 0) {
          return of<CatalogLoadState>({
            status: 'idle',
            query: '',
          });
        }

        return this.http.get<readonly Product[]>('/api/products', {
          params: { q: query },
        }).pipe(
          map((data): CatalogLoadState => ({
            status: 'success',
            query,
            data,
          })),
          catchError(() =>
            of<CatalogLoadState>({
              status: 'error',
              query,
              message: 'Không tải được danh sách sản phẩm.',
            }),
          ),
          startWith({
            status: 'loading',
            query,
          } as CatalogLoadState),
        );
      }),
      // Đặt sau switchMap để bao phủ cả inner HTTP.
      takeUntilDestroyed(this.destroyRef),
    ).subscribe((nextState) => {
      this.loadState.set(nextState);
    });
  }

  changeQuery(raw: string): void {
    const normalized = raw.trim();

    if (this.queryState() === normalized) {
      return;
    }

    this.queryState.set(normalized);
    this.searchRequests.next(normalized);
  }

  refresh(): void {
    // Cùng query vẫn có thể yêu cầu tải lại.
    this.searchRequests.next(this.queryState());
  }
}
~~~

**Những quyết định đáng chú ý:**

1. **CatalogPanelStore** không có **providedIn: 'root'**. Instance được cung cấp ở đúng owner panel, tránh biến lọc cục bộ thành singleton toàn ứng dụng.
2. **queryState** và **loadState** là WritableSignal riêng tư. Widget chỉ thấy **query()**, **view()** và các method **changeQuery/refresh**.
3. **resultCount/totalPrice** dùng **computed**. Không cần đồng bộ nhiều writable state sau mỗi response.
4. **searchRequests** mô tả ý định tìm kiếm; **switchMap** hủy HTTP cũ khi query mới đến.
5. **catchError** nằm trong từng inner HTTP: sau một lần lỗi, store vẫn nhận các ý định mới.
6. **takeUntilDestroyed** nằm sau **switchMap**, giúp subscription ngoài và HTTP đang chạy bị dọn khi injector sở hữu store bị destroy.
7. Mỗi response ghi **query** của chính yêu cầu vào state, giúp kiểm tra tính đúng khi nhiều truy vấn đến nhanh.

**Giới hạn có chủ đích:** Ví dụ này chưa có debounce, cache đa key, pagination hoặc quyền chỉnh sửa. Nó mô tả một panel dùng chung một danh sách tìm kiếm hiện hành. Khi yêu cầu phát triển, thêm tính năng vào đúng boundary thay vì mặc định chuyển tất cả vào global store.

### 7.3. Owner panel cung cấp đúng một store cho các component con

~~~typescript
// catalog-panel.component.ts
import { Component } from '@angular/core';
import { CatalogPanelStore } from './catalog-panel.store';
import { CatalogFilterComponent } from './catalog-filter.component';
import { CatalogListComponent } from './catalog-list.component';
import { CatalogSummaryComponent } from './catalog-summary.component';

@Component({
  standalone: true,
  selector: 'app-catalog-panel',
  imports: [
    CatalogFilterComponent,
    CatalogListComponent,
    CatalogSummaryComponent,
  ],
  providers: [CatalogPanelStore],
  templateUrl: './catalog-panel.html',
})
export class CatalogPanelComponent {}
~~~

~~~html
<section aria-label="Tra cứu sản phẩm">
  <app-catalog-filter />
  <app-catalog-summary />
  <app-catalog-list />
</section>
~~~

Nhờ **providers: [CatalogPanelStore]** ở component cha, các descendant cùng một cây injector có thể inject **cùng instance store**. Nếu hiển thị hai **CatalogPanelComponent** độc lập, mỗi panel có store riêng và bộ lọc riêng — đúng khi chúng là hai phiên làm việc khác nhau.

### 7.4. Widget chỉ đọc hoặc gửi command

Bộ lọc:

~~~typescript
// catalog-filter.component.ts
import { Component, inject } from '@angular/core';
import { CatalogPanelStore } from './catalog-panel.store';

@Component({
  standalone: true,
  selector: 'app-catalog-filter',
  templateUrl: './catalog-filter.html',
})
export class CatalogFilterComponent {
  readonly store = inject(CatalogPanelStore);

  change(value: string): void {
    this.store.changeQuery(value);
  }
}
~~~

~~~html
<label for="catalog-query">Tìm sản phẩm</label>
<input
  id="catalog-query"
  #searchBox
  type="search"
  [value]="store.query()"
  (input)="change(searchBox.value)"
/>
<button type="button" (click)="store.refresh()">
  Tải lại
</button>
~~~

Bảng tổng hợp:

~~~typescript
// catalog-summary.component.ts
import { Component, inject } from '@angular/core';
import { CatalogPanelStore } from './catalog-panel.store';

@Component({
  standalone: true,
  selector: 'app-catalog-summary',
  templateUrl: './catalog-summary.html',
})
export class CatalogSummaryComponent {
  readonly store = inject(CatalogPanelStore);
}
~~~

~~~html
<p>
  Query hiện hành: {{ store.query() || '(trống)' }}.
  Số kết quả: {{ store.resultCount() }}.
  Tổng giá tham khảo: {{ store.totalPrice() }}.
</p>
~~~

Danh sách:

~~~typescript
// catalog-list.component.ts
import { Component, inject } from '@angular/core';
import { CatalogPanelStore } from './catalog-panel.store';

@Component({
  standalone: true,
  selector: 'app-catalog-list',
  templateUrl: './catalog-list.html',
})
export class CatalogListComponent {
  readonly store = inject(CatalogPanelStore);
}
~~~

~~~html
@let state = store.view();

@switch (state.status) {
  @case ('idle') {
    <p>Nhập từ khóa để tìm sản phẩm.</p>
  }
  @case ('loading') {
    <p role="status">Đang tìm "{{ state.query }}"...</p>
  }
  @case ('error') {
    <p role="alert">{{ state.message }}</p>
  }
  @case ('success') {
    @if (state.data.length === 0) {
      <p>Không có sản phẩm phù hợp.</p>
    } @else {
      <ul>
        @for (product of state.data; track product.id) {
          <li>{{ product.name }} — {{ product.price }}</li>
        }
      </ul>
    }
  }
}
~~~

**Kết quả:** ba widget chỉ chia sẻ những gì cần thiết. Khi **CatalogFilterComponent** gọi **changeQuery**, danh sách và thống kê cùng đọc trạng thái từ store; một query chỉ tạo **một luồng HTTP của owner**, không phải ba API call do ba consumer tự khởi tạo.

**Một lưu ý về asReadonly():** nó chặn **set/update** qua API Signal từ consumer, nhưng **không deep-freeze object/array lồng nhau**. Các component không được mutate **state.data[0].name** hoặc **state.data.push(...)**; hãy coi snapshot do store phát là bất biến và cung cấp command cho những chỉnh sửa hợp lệ.


## 8. Khi cần đi qua nhiều view của cùng feature: chọn phạm vi route

Một service được cung cấp trong **providers** của panel có vòng đời phù hợp nếu mọi widget cùng hiện diện trong panel. Nếu màn hình gồm nhiều bước (ví dụ **/orders/new/details → /orders/new/shipping → /orders/new/review**), component của từng bước có thể bị destroy khi người dùng chuyển bước.

Nếu bản nháp cần tồn tại giữa những bước ấy, có hai thiết kế phổ biến:

- Một **wizard shell component** là ancestor sống đủ lâu và cung cấp service trong **providers** của shell.
- Một **route/feature-level provider** cấp store cho các view thuộc feature.

Ví dụ cấu hình route:

~~~typescript
import type { Routes } from '@angular/router';
import { OrderWizardStore } from './order-wizard.store';
import { OrderWizardShellComponent } from './order-wizard-shell.component';

export const orderRoutes: Routes = [
  {
    path: 'orders/new',
    component: OrderWizardShellComponent,
    providers: [OrderWizardStore],
    children: [
      {
        path: 'details',
        loadComponent: () =>
          import('./details-step.component').then(
            (module) => module.DetailsStepComponent,
          ),
      },
      {
        path: 'shipping',
        loadComponent: () =>
          import('./shipping-step.component').then(
            (module) => module.ShippingStepComponent,
          ),
      },
    ],
  },
];
~~~

Component shell có **RouterOutlet** cho các child:

~~~typescript
import { Component } from '@angular/core';
import { RouterOutlet } from '@angular/router';

@Component({
  standalone: true,
  selector: 'app-order-wizard-shell',
  imports: [RouterOutlet],
  template: '<router-outlet />',
})
export class OrderWizardShellComponent {}
~~~

**Giả định:** **OrderWizardStore** được khai báo ở feature, giữ bản nháp và các command cập nhật. Các view con inject store trong route injector phù hợp.

**Lưu ý vòng đời:** Route-scoped service không tự hứa rằng Angular destroy store đúng khi một child component cụ thể rời đi. EnvironmentInjector của route, route reuse và chính sách lazy loading có thể ảnh hưởng tới vòng đời instance. Nếu yêu cầu reset ngay khi kết thúc wizard hoặc logout, hãy có **reset()/discard() rõ ràng** và kiểm thử với cấu hình Router thật của dự án.

### Bản nháp có nên tự lưu toàn ứng dụng?

Không nhất thiết. Bản nháp thanh toán hoặc đơn hàng có dữ liệu nhạy cảm có thể **không nên sống sau logout hoặc chuyển tài khoản**. Nếu cần khôi phục sau refresh browser, cần thiết kế persistence được bảo vệ phù hợp với dữ liệu và thời hạn; **service cấp root chỉ giữ dữ liệu trong bộ nhớ của phiên tab hiện tại**, không tự lưu qua reload.

## 9. Khi nào cần service cấp ứng dụng?

Một **root service** phù hợp khi cùng một trạng thái hợp lệ được nhiều route/feature tiêu thụ, và ứng dụng có quyền sở hữu nhất quán.

Ví dụ:

- **CurrentSessionStore** lưu thông tin phiên đang đăng nhập ở mức cần thiết cho UI, phát thay đổi login/logout.
- **CartStore** quản lý các dòng giỏ hàng dùng ở header, trang sản phẩm và checkout.
- **GlobalPreferencesStore** quản lý theme/language của ứng dụng, nếu thực sự cần dùng chung.

Nhưng “nhiều nơi dùng chung” phải đi kèm ba quyết định:

1. **Key và phạm vi quyền truy cập:** state thuộc người dùng/tenant nào? Có chia sẻ qua nhiều tài khoản không?
2. **Vòng đời/invalidating:** khi logout, đổi tenant, thay giỏ hàng, cần reset hoặc refresh những gì?
3. **Khả năng ghi:** ai được gọi command nào? Có đang cho mọi feature mutate toàn bộ state tùy ý không?

Một root service đơn giản:

~~~typescript
import { Injectable, computed, signal } from '@angular/core';

type CartLine = {
  productId: string;
  quantity: number;
  unitPrice: number;
};

@Injectable({ providedIn: 'root' })
export class CartStore {
  private readonly linesState = signal<readonly CartLine[]>([]);

  readonly lines = this.linesState.asReadonly();
  readonly total = computed(() =>
    this.lines().reduce(
      (sum, line) => sum + line.quantity * line.unitPrice,
      0,
    ),
  );

  add(line: CartLine): void {
    if (!Number.isInteger(line.quantity) || line.quantity < 1) return;

    this.linesState.update((current) => {
      const existing = current.find(
        (item) => item.productId === line.productId,
      );

      if (!existing) {
        return [...current, { ...line }];
      }

      return current.map((item) =>
        item.productId === line.productId
          ? {
              ...item,
              quantity: item.quantity + line.quantity,
            }
          : item,
      );
    });
  }

  clear(): void {
    this.linesState.set([]);
  }
}
~~~

Store này giữ đúng **một nguồn sự thật trong memory của cùng root injector**, có các command **add/clear** và computed **total**. Nó chưa có đồng bộ server, chiến lược giá thay đổi, inventory hay quyền truy cập; không coi đây là checkout transaction hoàn chỉnh.

**Nếu root service tồn tại sau khi người dùng logout**, phải gọi **clear()** hoặc hủy/tái tạo scope phù hợp. Root service không tự biết “phiên người dùng đã hết” chỉ vì một component login bị destroy.

### Tránh lạm dụng singleton

Một singleton **SearchStore** với một property **selectedQuery** sẽ khiến hai tab/panel tìm kiếm trong cùng ứng dụng **giẫm lên nhau** nếu mỗi panel cần query độc lập. Có những dữ liệu **dùng chung API** nhưng **không dùng chung lựa chọn UI**.

Có thể chia:
- **SearchCacheService cấp root**: cache kết quả theo key khi có lý do rõ.
- **SearchPanelStore cấp component**: giữ query, selection và trạng thái phiên của từng panel.

Như vậy một phần tài nguyên được chia sẻ, còn state tương tác vẫn độc lập.

## 10. URL cũng là một owner state: lọc, phân trang và điều hướng

Nếu người dùng cần **copy link**, dùng **Back/Forward**, bookmark hoặc chia sẻ kết quả tìm kiếm, state như **query/page/sort** nên được xem xét lưu trong **URL**.

Ví dụ URL:

~~~text
/products?q=angular&page=2&sort=price
~~~

Nếu ta chỉ lưu query ở một root service, điều hướng browser sẽ không tự phản ánh đúng trạng thái đó sau refresh hoặc khi mở URL trực tiếp. Khi URL là nguồn sự thật, component đọc URL và phát hành động điều hướng khi người dùng thay bộ lọc.

~~~typescript
import { Component, inject } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';
import { map } from 'rxjs';

@Component({
  standalone: true,
  selector: 'app-query-toolbar',
  templateUrl: './query-toolbar.html',
})
export class QueryToolbarComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);

  readonly query = toSignal(
    this.route.queryParamMap.pipe(
      map((params) => params.get('q') ?? ''),
    ),
    { initialValue: '' },
  );

  changeQuery(next: string): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        q: next.trim() || null,
        page: null, // Đổi query thì reset trang.
      },
      queryParamsHandling: 'merge',
    });
  }
}
~~~

~~~html
<label for="search-query">Truy vấn</label>
<input
  id="search-query"
  #editor
  type="search"
  [value]="query()"
  (change)="changeQuery(editor.value)"
/>
~~~

Khi **changeQuery** gọi router.navigate, URL mới là nơi chứa giá trị đã commit; **query()** đọc từ queryParamMap. Tránh vừa giữ một bản writable riêng, vừa cố tự đồng bộ URL hai chiều bằng các effect không có guard: dễ tạo vòng lặp hoặc trạng thái không cùng thời điểm.

Nếu UX cần gõ liên tục mà không thay URL mỗi ký tự, giữ **raw input local**, rồi commit giá trị qua debounce hoặc khi submit; không cần đưa từng keypress vào store.

**Tham số URL là dữ liệu đầu vào không đáng tin.** Khi đọc **page**, **sort** hoặc ID, phải parse/validate, chọn default, tránh gán một chuỗi tùy ý thành quyền truy cập hoặc truy vấn server thiếu kiểm soát. State URL có thể là key yêu cầu, nhưng không thay thế kiểm tra quyền phía server.

## 11. Khi remote data cần chia sẻ, hãy giải quyết đúng tầng cache

Trong nhiều dự án, triệu chứng “phải đưa data lên NgRx” thật ra là “nhiều component gọi lại cùng GET”. Trước khi chuyển kiến trúc, hỏi:

- Hai component có dùng **cùng instance Observable/resource** không?
- Hai request có cùng key (URL + params + user/tenant) không?
- Dữ liệu có được phép cache? Cache trong bao lâu và invalidation khi nào?
- Hủy một consumer có nên dừng nguồn dùng chung nếu consumer khác vẫn cần không?
- Một response mới có làm mất bản chỉnh sửa local chưa được lưu không?

### Chia sẻ Observable GET trong một service

~~~typescript
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { shareReplay } from 'rxjs';

type Category = { id: string; name: string };

@Injectable({ providedIn: 'root' })
export class CategoriesApi {
  private readonly http = inject(HttpClient);

  readonly categories$ = this.http
    .get<readonly Category[]>('/api/categories')
    .pipe(
      shareReplay({ bufferSize: 1, refCount: true }),
    );
}
~~~

Nếu hai component lấy **categories$** từ cùng service instance, chúng có thể dùng chung một lượt HTTP khi cùng có subscriber. Sau một lần GET **complete thành công**, **shareReplay** có thể giữ lại kết quả và replay cho người đến sau. Nhưng cache đó **không tự hết hạn khi dữ liệu server thay đổi**.

**refCount: true** giúp ngắt upstream khi tất cả consumer rời đi **trước khi nguồn complete**; không có nghĩa cache đã complete thành công tự bị xóa. Cần explicit refresh/invalidation khi domain thay đổi.

Nếu endpoint phụ thuộc **userId**, không nên dùng một cache root property không có key người dùng. Có thể chọn cache theo key/phiên với chiến lược clear khi logout. Việc đưa dữ liệu nhạy cảm lên store cấp root mà thiếu reset làm tăng nguy cơ lộ state từ phiên cũ trong cùng tab.

### Remote data không nhất thiết là UI state

Có thể dùng **httpResource/rxResource**, query cache hay một data service chuyên biệt cho remote data; component/feature store chỉ nắm **selected ID và UI state**. Việc phân lớp này tránh biến NgRx thành nơi lưu mọi response HTTP mà không có chiến lược stale/cache.

Nếu hệ thống cần cache đa khóa, phân trang, optimistic updates, invalidation giữa nhiều màn hình và đồng bộ với server, chọn một giải pháp cache/state có hợp đồng rõ ràng; không coi **shareReplay(1)** là cache hoàn chỉnh cho mọi mục đích.

## 12. Dấu hiệu nên cân nhắc NgRx thay vì một Signal service

**NgRx Store** là một phương án khi tính phức tạp **không còn nằm ở việc lưu giá trị**, mà ở **các quy trình thay đổi và quan sát được**.

Những dấu hiệu đáng cân nhắc:

1. **Nhiều feature đồng thời đọc và phát hành động** lên cùng domain state.
2. **Bất biến nghiệp vụ phức tạp** phải bảo đảm qua nhiều sự kiện, lỗi và rollback.
3. **Tác vụ bất đồng bộ nhiều loại**, yêu cầu nhất quán về retry, queue, hủy, lỗi và request ownership.
4. Cần **DevTools/action history**, log thay đổi hoặc tái hiện chuỗi action khi điều tra bug.
5. Nhóm có **quy ước action/reducer/selector/effect và test** rõ ràng.
6. State cần được **tách theo feature và selector**, có giao ước thay vì nhiều component gọi method tùy ý.

Tuy nhiên, **NgRx không giải quyết miễn phí mọi loại phức tạp**. Bạn sẽ phải định nghĩa action names, reducers, effects, selectors, type contracts, provider setup và chính sách data ownership. Đối với một panel nhỏ chỉ có một query và một GET, service Signals ở phần 7 thường đủ.

### Mô hình action → reducer → effect

~~~mermaid
flowchart LR
  UI["Component phát action"] --> A["Actions stream"]
  A --> R["Reducer cập nhật state đồng bộ"]
  A --> E["NgRx Effect: HTTP / side effect"]
  E --> A
  R --> S["Store / selectors"]
  S --> UI
~~~

Điểm quan trọng: **reducer phải thuần**, không khởi tạo HTTP/timer. **Effect** chịu trách nhiệm bất đồng bộ, chọn toán tử điều phối. **Component** dispatch action và đọc selectors thay vì tự chia sẻ một số biến local độc lập.

### Ví dụ action và reducer theo một domain

~~~typescript
// products.actions.ts
import { createActionGroup, emptyProps, props } from '@ngrx/store';
import type { Product } from './catalog-panel.types';

export const ProductsActions = createActionGroup({
  source: 'Products Page',
  events: {
    'Query Changed': props<{ query: string }>(),
    'Load Succeeded': props<{
      query: string;
      products: readonly Product[];
    }>(),
    'Load Failed': props<{
      query: string;
      message: string;
    }>(),
    'Reset': emptyProps(),
  },
});
~~~

~~~typescript
// products.reducer.ts
import { createFeature, createReducer, on } from '@ngrx/store';
import { ProductsActions } from './products.actions';
import type { Product } from './catalog-panel.types';

type ProductsState = {
  query: string;
  status: 'idle' | 'loading' | 'success' | 'error';
  data: readonly Product[];
  message: string | null;
};

const initialState: ProductsState = {
  query: '',
  status: 'idle',
  data: [],
  message: null,
};

export const productsFeature = createFeature({
  name: 'products',
  reducer: createReducer(
    initialState,
    on(ProductsActions.queryChanged, (state, { query }) => ({
      ...state,
      query,
      status: query ? 'loading' as const : 'idle' as const,
      data: [],
      message: null,
    })),
    on(ProductsActions.loadSucceeded, (state, { query, products }) =>
      query !== state.query
        ? state
        : {
            ...state,
            status: 'success' as const,
            data: products,
            message: null,
          },
    ),
    on(ProductsActions.loadFailed, (state, { query, message }) =>
      query !== state.query
        ? state
        : {
            ...state,
            status: 'error' as const,
            message,
          },
    ),
    on(ProductsActions.reset, () => initialState),
  ),
});
~~~

Ở đây reducer kiểm tra **query** của response trước khi cập nhật; nếu response thuộc truy vấn cũ, nó được bỏ qua. Nhưng nếu cùng query được yêu cầu nhiều lần liên tiếp và kết quả cần phân biệt từng lượt, **query không đủ làm định danh**: phải thêm **requestId** hoặc version.

Một Effect minh họa:

~~~typescript
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  catchError,
  map,
  of,
  switchMap,
} from 'rxjs';
import { ProductsActions } from './products.actions';
import type { Product } from './catalog-panel.types';

@Injectable()
export class ProductsEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(ProductsActions.queryChanged),
      switchMap(({ query }) => {
        if (!query) return of(ProductsActions.reset());

        return this.http.get<readonly Product[]>('/api/products', {
          params: { q: query },
        }).pipe(
          map((products) =>
            ProductsActions.loadSucceeded({ query, products }),
          ),
          catchError(() =>
            of(ProductsActions.loadFailed({
              query,
              message: 'Không tải được sản phẩm.',
            })),
          ),
        );
      }),
    ),
  );
}
~~~

**Điểm cần chú ý:** nếu Effect phát **reset** cho query rỗng, reducer reset state đã là idle; thực tế có thể chỉ cần nhánh queryChanged đưa state về idle và **return EMPTY** trong Effect thay vì phát action reset. Ví dụ minh họa cách tổ chức action, không áp đặt mô hình reset duy nhất.

**NgRx vẫn cần owner hợp lý:** feature providers và global Store không có nghĩa state nhạy cảm được giữ mãi; khi logout/tenant đổi, dispatch reset và thực thi đúng chính sách dữ liệu.


## 13. Kiểm thử nâng state: một owner, nhiều consumer, một request

Một quyết định thiết kế chỉ thực sự đáng tin khi có thể chứng minh **hai widget cùng nhìn một state**, **không tạo request thừa** và **resource bị dọn đúng scope**.

Ta kiểm thử **CatalogPanelComponent** và **CatalogPanelStore** ở phần 7 bằng **HttpTestingController**. Không cần gọi mạng thật.

### 13.1. TestBed với service cung cấp ở component cha

~~~typescript
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

import { CatalogPanelComponent } from './catalog-panel.component';
import { CatalogPanelStore } from './catalog-panel.store';

describe('Catalog panel ownership', () => {
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  it('Filter, List và Summary dùng chung một nguồn dữ liệu', () => {
    const fixture = TestBed.createComponent(CatalogPanelComponent);
    fixture.detectChanges();

    const store = fixture.debugElement.injector.get(CatalogPanelStore);

    // Tương tác như người dùng: chỉ một widget phát command.
    const input = fixture.nativeElement.querySelector(
      '#catalog-query',
    ) as HTMLInputElement;

    input.value = 'angular';
    input.dispatchEvent(new Event('input'));

    // Một HTTP request cho cùng một owner, không phải 3 request.
    const request = http.expectOne(
      (req) =>
        req.url === '/api/products' &&
        req.params.get('q') === 'angular',
    );

    expect(store.query()).toBe('angular');
    expect(store.view().status).toBe('loading');

    request.flush([
      { id: '1', name: 'Signals', price: 100 },
      { id: '2', name: 'RxJS', price: 50 },
    ]);

    fixture.detectChanges();

    expect(store.resultCount()).toBe(2);
    expect(store.totalPrice()).toBe(150);

    const listText = fixture.nativeElement.querySelector(
      'app-catalog-list',
    )?.textContent as string;

    const summaryText = fixture.nativeElement.querySelector(
      'app-catalog-summary',
    )?.textContent as string;

    expect(listText).toContain('Signals');
    expect(listText).toContain('RxJS');
    expect(summaryText).toContain('Số kết quả: 2');

    http.expectNone('/api/products');
    fixture.destroy();
  });
});
~~~

**Vì sao đây là test của quyết định nâng state?**

- **query** được cập nhật từ **Filter**, nhưng **List** và **Summary** đều đọc từ cùng owner.
- Có **một HTTP GET** do store điều phối, không phải mỗi widget tự subscribe một Observable cold và tạo thêm GET.
- **resultCount/totalPrice** là derived state, luôn được tính từ **cùng snapshot kết quả**.
- Test không cần truy cập biến private của component con; nó kiểm tra hành vi qua DOM và API store công khai.

**Chú ý injector:** vì store được cung cấp ở **CatalogPanelComponent**, không gọi **TestBed.inject(CatalogPanelStore)** để lấy instance ấy từ root injector. Lấy qua **fixture.debugElement.injector.get(...)** của chính panel. Nếu đặt provider ở root chỉ để test chạy, test sẽ mất ý nghĩa kiểm tra phạm vi state.

### 13.2. Test hủy request cũ khi truy vấn mới đến

Với cùng cấu hình TestBed:

~~~typescript
it('hủy HTTP cũ và không để kết quả cũ ghi đè query mới', () => {
  const fixture = TestBed.createComponent(CatalogPanelComponent);
  const store = fixture.debugElement.injector.get(CatalogPanelStore);
  fixture.detectChanges();

  store.changeQuery('old');
  const oldRequest = http.expectOne(
    (req) => req.params.get('q') === 'old',
  );

  store.changeQuery('new');
  expect(oldRequest.cancelled).toBeTrue();

  const newRequest = http.expectOne(
    (req) => req.params.get('q') === 'new',
  );
  expect(store.view().status).toBe('loading');

  newRequest.flush([
    { id: '2', name: 'Sản phẩm mới', price: 200 },
  ]);

  expect(store.query()).toBe('new');
  expect(store.view()).toEqual({
    status: 'success',
    query: 'new',
    data: [{ id: '2', name: 'Sản phẩm mới', price: 200 }],
  });

  fixture.destroy();
});
~~~

Với **HttpClient GET**, unsubscribe inner thường abort request ở phía client. Cờ **cancelled** của **TestRequest** chứng minh **teardown phía client**, **không chứng minh server đã hoàn tác** công việc. Trong bài toán thao tác ghi, cần chính sách hủy/idempotency khác.

### 13.3. Test owner bị destroy khi request đang chạy

~~~typescript
it('dọn subscription của service cùng panel owner', () => {
  const fixture = TestBed.createComponent(CatalogPanelComponent);
  const store = fixture.debugElement.injector.get(CatalogPanelStore);
  fixture.detectChanges();

  store.changeQuery('angular');

  const request = http.expectOne(
    (req) => req.params.get('q') === 'angular',
  );

  expect(request.cancelled).toBeFalse();

  fixture.destroy();

  expect(request.cancelled).toBeTrue();
});
~~~

Test này giúp phát hiện hồi quy khi ai đó vô tình đổi **@Injectable()** của CatalogPanelStore thành một singleton root và bỏ **providers** khỏi panel. Nếu store sống quá lâu, request có thể vẫn chạy khi panel đã biến mất.

### 13.4. Test hai panel độc lập không chia sẻ lựa chọn UI

~~~typescript
it('hai instance panel giữ state độc lập', () => {
  const first = TestBed.createComponent(CatalogPanelComponent);
  const second = TestBed.createComponent(CatalogPanelComponent);

  const storeA = first.debugElement.injector.get(CatalogPanelStore);
  const storeB = second.debugElement.injector.get(CatalogPanelStore);

  expect(storeA).not.toBe(storeB);

  storeA.changeQuery('angular');
  storeB.changeQuery('rxjs');

  const requestA = http.expectOne(
    (req) => req.params.get('q') === 'angular',
  );
  const requestB = http.expectOne(
    (req) => req.params.get('q') === 'rxjs',
  );

  requestA.flush([{ id: 'a', name: 'A', price: 10 }]);
  requestB.flush([{ id: 'b', name: 'B', price: 20 }]);

  expect(storeA.query()).toBe('angular');
  expect(storeB.query()).toBe('rxjs');

  first.destroy();
  second.destroy();
});
~~~

Trong tình huống này **hai request là đúng** vì hai panel có params khác nhau và hai phiên riêng. Nếu muốn deduplicate những request trùng key, hãy thiết kế **data cache** riêng; đừng chia sẻ cả **query/selection state** chỉ để giảm một request.

### 13.5. Test quy tắc không tạo request mới khi query chuẩn hóa không đổi

~~~typescript
it('không tạo thêm HTTP khi query chỉ thay khoảng trắng', () => {
  const fixture = TestBed.createComponent(CatalogPanelComponent);
  const store = fixture.debugElement.injector.get(CatalogPanelStore);

  store.changeQuery('angular');
  const request = http.expectOne(
    (req) => req.params.get('q') === 'angular',
  );

  store.changeQuery(' angular ');
  http.expectNone('/api/products');

  request.flush([]);
  expect(store.query()).toBe('angular');

  fixture.destroy();
});
~~~

Nếu nghiệp vụ yêu cầu **một retry/refresh chủ động** với cùng query, dùng **refresh()** để thể hiện ý định đó; không sửa query giả chỉ để buộc làm mới. Test phân biệt **truy vấn mới thực sự** và **gửi lại cùng yêu cầu**.

## 14. Đừng nâng state sai rồi tạo vòng đời khó kiểm soát

Giả sử một trang sản phẩm chứa hai dạng state:

1. **Remote product data** cần giữ cache khi chuyển giữa các panel.
2. **Selected tab** và **popoverOpen** chỉ có ý nghĩa trong một panel.

Nếu cả hai được đưa vào root singleton, sau khi chuyển trang rồi quay lại, popover có thể tự mở dù người dùng đã đóng view. Mặt khác, nếu cả remote data nằm trong component popover, mỗi lần mở lại sẽ tải dữ liệu không cần thiết.

Cách tách:

~~~text
Root data service / query cache
  └─ cache sản phẩm theo productId, có TTL/invalidation

ProductPage (feature-scoped store)
  ├─ selectedProductId
  ├─ filter và yêu cầu đang tải
  └─ derived summary

ProductPopover (local)
  ├─ isOpen
  ├─ focusedIndex
  └─ hover state
~~~

**State cùng được hiển thị trên một màn hình không nhất thiết cùng owner.** Một cách nhận biết phạm vi đúng là hỏi: **khi đối tượng này bị destroy, phần state nào bắt buộc biến mất, phần nào phải còn?**

### Race condition sau khi nâng

Việc đưa HTTP vào store không tự ngăn stale response. Nếu store dùng **mergeMap** với nhiều GET theo truy vấn và viết result của bất kỳ response nào, query B có thể bị response A đến muộn ghi đè.

Với thao tác tìm kiếm mới-thắng-cũ, dùng **switchMap** hoặc kiểm tra **requestId**. Với thao tác ghi bắt buộc thực hiện đủ, không dùng switchMap chỉ để “tránh race”; cần chính sách queue và xác nhận đúng domain.

### Cleanup có đúng owner không?

- Subscription tạo trong **component**: dùng **takeUntilDestroyed(DestroyRef của component)** hoặc binding **AsyncPipe/toSignal**.
- Subscription tạo trong **component-scoped service**: DestroyRef của service gắn với injector provider đó.
- Root service giữ WebSocket: owner có thể là phiên app, nhưng **logout** thường cần hủy riêng trước khi root injector chết.
- Một phiên tải do user bấm **Cancel**: cần hủy phiên theo tín hiệu Cancel; component sống không đồng nghĩa tác vụ phải chạy mãi.

Khi đưa subscription từ component lên service, **DestroyRef cũng đổi owner**. Đây là một trong những lỗi tinh vi nhất: code vẫn compile, nhưng hủy request muộn hơn trước.

## 15. Một quy trình nâng state theo từng bước, có thể đảo ngược

Nâng state không nhất thiết là một đợt refactor lớn. Một quy trình an toàn:

1. **Ghi rõ hợp đồng hiện tại:** state là gì, ai đọc, ai ghi, lúc nào reset, phải hủy gì, khi nào là success/error.
2. **Tách state sở hữu khỏi derived:** giữ dữ liệu gốc writable; biến tổng/nhãn/count thành **computed/selector**.
3. **Chọn owner hẹp nhất đáp ứng nhu cầu:** parent trước, sau đó component/feature service nếu cần, không nhảy ngay lên root.
4. **Tạo API đọc và command:** WritableSignal private, public readonly/computed, method có tên nghiệp vụ như **changeQuery**, **addItem**, **cancelLoad**.
5. **Di chuyển side effects có chủ đích:** nếu API thuộc store, chỉ một store điều phối HTTP; giữ switchMap/catchError/teardown đúng scope.
6. **Đổi consumer từng bước:** cho widget A/B/C đọc owner chung; xóa các bản sao state cũ và EventEmitter chỉ dùng để đồng bộ bản sao.
7. **Kiểm thử invariants:** số HTTP, state nhất quán, việc hủy khi owner bị destroy, stale result và trạng thái error/empty.
8. **Thêm chính sách reset/invalidation:** khi rời feature/logout/đổi tenant, state nào bị reset và state nào cần cache.
9. **Theo dõi chi phí:** số nguồn được subscribe, request trùng, state updates, lỗi stale và độ phức tạp API.
10. **Chỉ chọn NgRx khi các yêu cầu thực sự đòi hỏi:** action history, nhiều feature, nhiều workflow và kỷ luật reducer/effect.

### Ví dụ lộ trình cho tính năng giỏ hàng

| Giai đoạn | Vấn đề phát sinh | Bước chuyển phù hợp |
| --- | --- | --- |
| Chỉ có một cart panel | Một component đọc và ghi lines | Local Signal và computed total |
| Header cần hiển thị count | Hai consumer ở hai nhánh | Nâng lines lên common ancestor hoặc service dùng chung |
| Cart sống qua nhiều route | Owner panel quá ngắn | Root CartStore hoặc feature store rộng hơn |
| Có coupon, inventory, restore, optimistic sync | Nhiều command và tác vụ đồng thời | Tách command/data layer; cân nhắc NgRx |
| Thêm thao tác thanh toán | Yêu cầu ghi có tác động tiền | Transaction service/Effect với idempotency và trạng thái rõ; không coi cancel UI là rollback |

**Không cần chuyển toàn bộ cùng lúc.** Chỉ phần state có chủ sở hữu mới bị thay đổi. UI state như focus của ô quantity vẫn thuộc component.


## 16. Ma trận ra quyết định: dấu hiệu nào có trọng lượng lớn nhất?

Một cách làm thực tế là đánh giá từng nhóm nhu cầu. Không cần tính điểm cơ học; bảng giúp đội ngũ trao đổi trên các dữ kiện có thể kiểm chứng.

| Tiêu chí | Giữ local | Nâng lên parent/feature service | Cân nhắc root service / NgRx |
| --- | --- | --- | --- |
| **Consumer** | Một view hoặc con nhận input đơn giản | Nhiều sibling/descendant cùng scope | Nhiều route/feature độc lập |
| **Quyền ghi** | Một handler rõ ràng | Nhiều widget cần cùng command/invariant | Nhiều quy trình ghi có điều phối chéo |
| **Vòng đời** | Reset khi view đóng là đúng | Cần tồn tại trong panel/wizard | Cần tồn tại qua nhiều route hoặc phiên |
| **Async** | Một request riêng view | Nhiều widget dùng cùng request/query | Cache/refetch/optimistic sync nhiều feature |
| **Độ phức tạp sự kiện** | Vài event UI độc lập | Nhiều command trong feature | Action history, effect composition, audit |
| **URL và navigation** | Không cần bookmark | Feature cần đọc query params | Nhiều màn hình dựa trên URL/domain state chung |
| **Testing** | Unit test component đủ | Cần test chung dữ liệu giữa widget | Cần test reducer/effect/selector và replay workflow |
| **Reset & security** | Destroy component đã đủ | Reset khi kết thúc feature | Reset theo login/logout, tenant, quyền |

### Bốn câu hỏi ưu tiên

**Câu 1 — Từ đâu có dữ liệu?** Nếu dữ liệu đến từ API và phải cache, có thể cần **data cache** chuyên biệt hơn là một global writable state.

**Câu 2 — Ai là nguồn sự thật?** Nếu URL, server hoặc component cha vốn đã là nguồn sự thật, không tạo thêm một bản sao mutable trong store khi chưa có chính sách đồng bộ rõ.

**Câu 3 — Khi nào dữ liệu hết hiệu lực?** Nếu chỉ sống khi dialog mở, owner global quá rộng. Nếu cần sống qua wizard, owner dialog quá hẹp.

**Câu 4 — Ai được phép thay đổi?** Nếu nhiều consumer chỉ **đọc**, share Observable/readonly Signal có thể đã đủ. Nếu nhiều nơi **ghi theo bất biến**, service commands hoặc NgRx actions đem lại lợi ích rõ hơn.

### Ví dụ đánh giá hai tình huống tương phản

**Tình huống A — Trang lọc đơn giản**

- Một bộ lọc, một danh sách, một nút reset trong cùng trang.
- Hai component con chỉ nhận dữ liệu, không có cache toàn ứng dụng.
- Khi rời trang, kết quả được phép mất.

**Lựa chọn hợp lý:** State ở cha hoặc service **providers tại cha**. Nếu cha chỉ vài chục dòng, một Signal local với input/output có thể rõ hơn service.

**Tình huống B — Quy trình đơn hàng xuyên feature**

- Header/cart/checkout/order history cùng đọc dữ liệu.
- Có thao tác thêm/xóa/sửa, tính giá, xác thực tồn kho, xác nhận đặt hàng.
- Có lỗi/retry, optimistic update, reset khi logout, nhiều action từ nhiều route.
- Nhóm cần theo dõi những action dẫn đến state sai.

**Lựa chọn đáng cân nhắc:** Feature/domain store, có thể là **NgRx**, kết hợp service cho API và một quy tắc cache. UI focus và dialog local vẫn để gần view.

**Không có một con số “đủ N consumer thì bắt buộc NgRx”.** Độ phức tạp workflow, yêu cầu vòng đời và khả năng kiểm soát state quan trọng hơn một phép đếm component.

## 17. Các anti-pattern thường gặp khi nâng state

### Anti-pattern 1 — Bất cứ thứ gì cũng đưa vào root service

~~~typescript
@Injectable({ providedIn: 'root' })
export class UiStore {
  readonly tooltipOpen = signal(false);
  readonly loginPasswordDraft = signal('');
  readonly activeProductId = signal<string | null>(null);
}
~~~

Mẫu này gom các dữ liệu **không có cùng owner**. Tooltip local và bản nháp nhạy cảm không có lý do sống suốt ứng dụng. State bị rò qua nhiều route, khó reset và dễ lộ nội dung không cần thiết ở phiên khác.

**Sửa:** Chia thành **local UI state**, state theo feature, và state cấp ứng dụng có chính sách reset rõ ràng. Không đặt mật khẩu nháp trong một store toàn cục chỉ để tiện binding.

### Anti-pattern 2 — Component và store cùng có writable copy của một biến

~~~typescript
// Component:
readonly query = signal('');

// Store:
readonly query = signal('');

// Effect hai chiều cố đồng bộ query với store.query.
~~~

Khi mỗi nơi có quyền ghi, phải xử lý vòng lặp, thứ tự cập nhật và race. Với query chia sẻ, chọn **một source of truth**: component có thể giữ **rawDraft** local, còn store giữ **committedQuery**. Hai giá trị khác nghĩa và được chuyển đổi theo một hành động xác định.

### Anti-pattern 3 — Expose WritableSignal của store cho mọi consumer

~~~typescript
@Injectable()
export class UnsafeStore {
  readonly items = signal<Product[]>([]);
}

// Widget nào cũng có thể gọi store.items.set(...) hoặc mutate array.
~~~

Bất biến bị phân tán. Một widget có thể xóa item trong khi widget khác đang xử lý response; rất khó xác định ai gây ra thay đổi.

**Sửa:** Giữ WritableSignal private, public **asReadonly()/computed**, và cung cấp command có nghĩa nghiệp vụ. Nếu cần undo/redo, validation hoặc kiểm soát version, command là nơi thích hợp để thêm.

### Anti-pattern 4 — Dời HTTP lên store nhưng không dời cleanup

~~~typescript
// Store đã được root-provide, không còn vòng đời component.
@Injectable({ providedIn: 'root' })
export class LongLivedSearchStore {
  constructor() {
    // Một subscription sống lâu hơn panel nếu không có policy rõ.
  }
}
~~~

Nếu trước đây component tự hủy HTTP khi destroy, chuyển subscription vào root service có thể làm nó tiếp tục chạy sau khi UI rời đi. **Nơi đặt code đã đổi owner.** Phải chọn DI scope đúng hoặc thêm tín hiệu hủy phiên/feature.

### Anti-pattern 5 — Dùng NgRx Store như một event bus không có state rõ ràng

Không phải mọi sự kiện từ form hay hover đều cần action global. Khi action chỉ chuyển tiếp một event cục bộ và không có bất biến/observer nào ở nơi khác, chi phí action/reducer có thể vượt lợi ích.

Ngược lại, nếu action biểu diễn nghiệp vụ như **OrderSubmitted**, **PaymentFailed**, **CartRestored**, có nhiều consumer và side effects, một action stream có tên rõ có thể giúp hệ thống dễ giải thích hơn.

### Anti-pattern 6 — Dùng Signal effect để đồng bộ hai writable state cùng nghĩa

~~~typescript
const localCount = signal(0);
const storeCount = signal(0);

// Không nên khi hai biến biểu thị cùng một nguồn sự thật.
effect(() => storeCount.set(localCount()));
effect(() => localCount.set(storeCount()));
~~~

Ngay cả khi một số lần cập nhật không gây vòng lặp nhờ equality, mô hình hai nguồn ghi vẫn khó kiểm soát và có thể phát sinh cập nhật không mong muốn. Thay vì vậy, một bên đọc **readonly Signal/computed** của nguồn kia, hoặc thể hiện rõ **draft vs committed**.

### Anti-pattern 7 — Coi cache là state đã “đúng mãi mãi”

Một HTTP Observable được **shareReplay** giữ kết quả không tự biết server đã sửa dữ liệu. Cache cần **key, thời hạn và invalidation**. Với dữ liệu riêng tư, cần reset khi user/tenant thay đổi. Đẩy cache vào NgRx cũng không tự giải quyết vấn đề stale.

### Anti-pattern 8 — Đưa thao tác ghi bắt buộc vào switchMap cho tiện

~~~typescript
// RỦI RO nếu mọi giao dịch đều phải thực hiện đầy đủ:
saveClicks$.pipe(
  switchMap((payload) => this.http.post('/api/orders', payload)),
);
~~~

Nếu người dùng phát một sự kiện mới, switchMap unsubscribe request trước. Request cũ có thể đã tới server nên không thể kết luận nó chưa được thực hiện. Với thao tác ghi cần đủ lượt và đúng thứ tự, cân nhắc **concatMap** hoặc policy chống gửi trùng/idempotency, tùy nghiệp vụ.

**Nâng state** không thay thế việc chọn đúng **toán tử điều phối**.

## 18. Bài tập tình huống và tự đối chiếu

### Tình huống A — Hai widget cùng một bộ lọc

Trang quản trị có **FilterPanel**, **OrdersTable** và **OrdersChart**. Cả ba cùng dùng bộ lọc ngày. Hiện tại FilterPanel phát hai Output riêng sang hai sibling; một thay đổi mới thường quên cập nhật chart. Khi rời trang, bộ lọc không cần giữ lại.

**Yêu cầu:** Nên nâng state tới đâu? Dữ liệu nào vẫn local? Cách kiểm thử thế nào?

**Tự đối chiếu:** Đưa **committed date range** vào component cha hoặc service **providers tại cha**. Hai widget đọc cùng Signal/computed của owner. Ô nhập ngày đang mở hay trạng thái focus vẫn local. Test đổi bộ lọc từ FilterPanel và xác nhận Table/Chart dùng cùng date range, đồng thời owner reset khi trang bị destroy.

### Tình huống B — Wizard đổi bước nhưng chưa submit

Một wizard đặt vé có ba route con. Dữ liệu người dùng nhập ở bước 1 phải còn khi chuyển bước 2 rồi quay lại; khi hủy wizard, bản nháp phải bị xóa.

**Yêu cầu:** Component của từng bước có đủ làm owner không? Có nhất thiết dùng root service không?

**Tự đối chiếu:** Owner của từng bước là quá hẹp nếu step component bị destroy. Có thể dùng **wizard shell** hoặc service cấp route/feature và command **discard/reset** khi hủy. Root service không bắt buộc; nếu root được chọn vì lý do khác, phải có cleanup theo phiên và bảo vệ dữ liệu bản nháp.

### Tình huống C — Tooltip và giỏ hàng

App có tooltip hover trên từng dòng sản phẩm và giỏ hàng hiển thị ở trang sản phẩm, header và checkout.

**Yêu cầu:** Hai loại state nên đặt ở đâu?

**Tự đối chiếu:** Tooltip hover local theo row, không cần store app. Giỏ hàng là state domain dùng qua nhiều route nên nên có owner rộng hơn, ví dụ **CartStore** hoặc NgRx tùy workflow và độ phức tạp; **total** là computed/selector từ các dòng giỏ.

### Tình huống D — Hai panel tìm kiếm độc lập

Dashboard hiển thị **hai panel tìm kiếm** cạnh nhau, mỗi panel cần query và selection độc lập. Cả hai gọi cùng một endpoint và có thể trùng query.

**Yêu cầu:** Có nên đưa **query** vào một root Signal duy nhất để deduplicate HTTP không?

**Tự đối chiếu:** Không. Query thuộc **mỗi panel**, nên dùng component-scoped service riêng. Nếu cần deduplicate GET cùng key, tạo một **cache layer chia sẻ theo key** và để hai panel giữ **query độc lập**. Test hai panel thay query không ảnh hưởng nhau và cache không lẫn key.

### Tình huống E — Nhu cầu copy link và Back/Forward

Trang tìm kiếm sản phẩm lưu **q/page/sort** trong một root store, nhưng khi chia sẻ URL cho đồng nghiệp, trang hiện về bộ lọc mặc định.

**Yêu cầu:** Thêm NgRx có giải quyết triệt để không? Nguồn sự thật nên là gì?

**Tự đối chiếu:** Không tự động. Nếu bộ lọc cần bookmark và Back/Forward, **URL/query params** là nguồn sự thật tự nhiên. Component/store có thể dẫn xuất từ URL, hoặc điều phối cập nhật URL theo một chiều rõ ràng. Parse/validate các tham số; không giữ hai writable copy tự đồng bộ vòng tròn.

### Tình huống F — Có một GET nhưng nhiều consumer

Hai component hiển thị chung dữ liệu danh mục chỉ đọc. Mỗi component đang gọi HttpClient GET riêng, gây hai request. Dữ liệu không có workflow chỉnh sửa.

**Yêu cầu:** Có cần NgRx Store chỉ để giảm hai GET không?

**Tự đối chiếu:** Không. Một service chứa **cùng một Observable đã chia sẻ** hoặc query cache phù hợp là đủ nếu chỉ cần deduplicate. Test **HttpTestingController.expectOne** cho hai consumer; kiểm tra cache invalidation khi dữ liệu thay đổi. Không nên tạo action/reducer không có nhu cầu domain thực.

### Tình huống G — Nhiều hành động phải tái hiện được

Một module logistics có các sự kiện **ShipmentAssigned**, **RouteChanged**, **DeliveryFailed**, **DeliveryRetried**, nhiều feature cùng thay đổi và yêu cầu điều tra chính xác thứ tự action dẫn đến trạng thái sai.

**Yêu cầu:** Chọn một service Signals đơn giản hay cân nhắc NgRx? Vì sao?

**Tự đối chiếu:** Đây là dấu hiệu mạnh để cân nhắc **NgRx** hoặc kiến trúc action/reducer rõ ràng: nhiều actor, nhiều side effect, cần theo dõi/action history và kiểm thử chuyển đổi trạng thái. Tuy nhiên phải thiết kế domain events, permission, deduplication và xử lý đồng thời; NgRx không tự bảo đảm mọi quy tắc nghiệp vụ.

### Tình huống H — Logout và dữ liệu cũ

Một root service giữ **selectedCustomer** và **customerOrders**. Người dùng A logout, người dùng B login trong cùng tab; UI trong một khoảnh khắc hiển thị dữ liệu A trước khi request B trả về.

**Yêu cầu:** Dấu hiệu kiến trúc sai nằm ở đâu? Cần thay đổi gì?

**Tự đối chiếu:** Đây là lỗi **phạm vi phiên/owner và invalidation**, không chỉ là “quên spinner”. Cần reset dữ liệu thuộc A ngay khi kết thúc phiên, hủy request A còn chạy và gắn kết quả với user/tenant hoặc requestId để không áp dụng nhầm cho B. Nếu root service tiếp tục tồn tại, **clear/reinitialize** là trách nhiệm rõ ràng. Với dữ liệu có quyền truy cập, server vẫn phải xác thực request độc lập.

### Tình huống I — Lớp component 800 dòng

Một component có 800 dòng vì chứa nhiều helper dựng nhãn, mapping form và CSS class, nhưng state chỉ một dialog dùng, không có side effects phức tạp.

**Yêu cầu:** Có phải đưa state lên store vì file dài không?

**Tự đối chiếu:** Không. Nên tách helper/derived computed, component con hoặc module UI để quản lý code; **độ dài file không chứng minh state cần owner rộng hơn**. Nếu chỉ một dialog đọc/ghi và reset khi đóng là đúng, giữ state local có thể tối ưu.

## 19. Checklist trước khi quyết định nâng state

1. **State hiện tại là loại gì?** UI tạm thời, draft, domain, remote, derived hay URL?
2. **Ai thực sự đọc state?** Một view, nhiều sibling, nhiều route hay nhiều feature?
3. **Ai được ghi?** Có cần command để giữ chung bất biến không?
4. **Nơi nào hiện là source of truth?** Có hai writable copy đang phải đồng bộ vòng tròn không?
5. **State cần sống bao lâu?** Đến khi dialog đóng, panel chết, feature kết thúc, logout hay hết phiên app?
6. **Có parent chung sống đủ lâu không?** Nếu có, parent Signal/Input/Output đã đủ chưa?
7. **Nên cung cấp service ở component, route hay root?** Có đã kiểm tra vòng đời injector thực tế chưa?
8. **Nếu nhiều widget dùng cùng GET**, vấn đề là share/cache request hay state nghiệp vụ thật sự cần store?
9. **Dữ liệu có key/user/tenant không?** Có chính sách reset/cache invalidation khi đổi phiên không?
10. **Nếu URL cần bookmark/Back/Forward**, URL đã được xét làm nguồn sự thật chưa?
11. **Derived state** có được tính bằng computed/selector thay vì writable copy không?
12. **WritableSignal của store** có private và chỉ công khai readonly/computed phù hợp không?
13. Có bất biến nghiệp vụ nào phải kiểm tra khi đổi state (quantity, permission, page reset) không?
14. Có request mới thay request cũ không? **switchMap/requestId** có đúng vị trí?
15. Có thao tác ghi phải hoàn tất đủ không? Đã tránh dùng switchMap sai nghiệp vụ chưa?
16. Khi move subscription từ component lên service, **DestroyRef/cleanup owner** có đổi ngoài ý muốn không?
17. Có nhu cầu action history, trace, replay workflow và test reducer/effect đủ mạnh để cân nhắc **NgRx** chưa?
18. Việc chuyển state có thực sự giảm coupling/trùng lặp hay chỉ thêm một tầng truy cập toàn cục?
19. Test có chứng minh nhiều consumer **cùng một state**, số request đúng, hủy khi owner destroy và không còn stale result không?
20. Có tiêu chí **quay lại thiết kế hẹp hơn** nếu nhu cầu chia sẻ biến mất không?

## 20. Kết luận: nâng đúng phần state, đúng owner, đúng thời điểm

**Nâng state** không phải một mục tiêu tự thân; nó là một giải pháp cho **owner không còn phù hợp**. Một component có nhiều dòng code vẫn có thể sở hữu state của riêng nó. Trái lại, một bộ lọc nhỏ được dùng ở ba widget có thể cần owner chung ngay từ đầu.

Có thể tóm tắt quyết định:

~~~text
Một view, vòng đời ngắn
  → Local Signal / FormControl / computed.

Nhiều sibling cùng một panel
  → Parent Signal hoặc component-scoped service.

Nhiều view trong một feature, cần giữ draft/workflow
  → Feature/route-scoped store với reset rõ ràng.

Nhiều route dùng chung domain state
  → Root/domain service hoặc store theo phạm vi nghiệp vụ.

Nhiều action, side effects và invariants phức tạp,
cần trace/reducer/effect/test nhất quán
  → Cân nhắc NgRx, giữ UI state tạm thời ở local.

Remote data trùng GET, cần cache
  → Data service/query cache có key và invalidation;
     không tự động phải dùng global store.

Query/page/sort cần copy link và Back/Forward
  → URL làm nguồn sự thật hoặc được đồng bộ một chiều rõ ràng.
~~~

**Nguyên tắc cuối:** chọn **owner hẹp nhất** vẫn đáp ứng được phạm vi người dùng, vòng đời, quyền ghi và tính nhất quán của dữ liệu. Dùng **Signals** để lưu/dẫn xuất state, **RxJS** để điều phối sự kiện và request, và **NgRx** khi các luồng hành động cùng trạng thái nghiệp vụ cần một mô hình chung có thể quan sát, kiểm thử và mở rộng. Điều đó vừa tránh nâng state quá sớm, vừa giảm rủi ro mâu thuẫn dữ liệu khi ứng dụng Angular phát triển.







