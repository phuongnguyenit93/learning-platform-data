# Khôi phục hoặc reset state khi component được tạo lại

Một người dùng mở màn hình quản lý khóa học, gõ từ khóa “RxJS”, chọn tab **Đang học** và nhập dở ghi chú. Sau đó họ đi sang trang chi tiết rồi quay lại. Có màn hình trở về bộ lọc mặc định, có màn hình giữ nguyên từ khóa, có màn hình khôi phục ghi chú đã nhập từ lần trước. Không có lựa chọn nào đúng trong mọi trường hợp: **có dữ liệu nên reset, có dữ liệu nên sống qua lần tạo lại component, và có dữ liệu phải khôi phục từ nguồn bền hơn**.

Bài học thuộc chương **Trạng thái cục bộ** trong module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, phối hợp xử lý đồng bộ/bất đồng bộ, kiểm soát subscription, hủy request cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm ở đây là **quyền sở hữu và vòng đời state khi component bị hủy rồi tạo lại**, cùng chính sách khôi phục hoặc reset an toàn, có thể kiểm thử.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **change detection/render lại**, **component recreation**, **Router reuse** và **reload toàn bộ trang**.
2. Giải thích vì sao `signal` và `FormControl` khai báo trong component thường khởi tạo lại theo instance mới.
3. Chọn chính sách **reset**, **giữ trong component cha/feature service**, **đưa lên URL**, **lưu theo phiên trong browser** hoặc **lưu server/NgRx**.
4. Thiết kế thứ tự khôi phục có quy tắc, tránh ghi đè bản lưu bằng giá trị mặc định khi ứng dụng vừa khởi động.
5. Cập nhật đúng state khi **tham số đầu vào thay đổi nhưng component không bị tạo lại**.
6. Xử lý yêu cầu HTTP đang chạy và subscription để kết quả của màn hình/ngữ cảnh cũ không ghi đè trạng thái mới.
7. Kiểm thử việc reset, giữ state, khôi phục từ URL/storage, ranh giới SSR và hủy request bằng Angular TestBed.

## 1. “Tạo lại component” có nghĩa gì?

Trước khi quyết định nơi lưu state, phải xác định **sự kiện vòng đời** thật sự.

| Sự kiện | Component instance có bị tạo mới? | Writable Signal ở field initializer | Hệ quả |
| --- | --- | --- | --- |
| Angular chạy change detection | **Không** | Giữ giá trị | Render có thể cập nhật mà không reset |
| Component `OnPush` được đánh dấu để kiểm tra | **Không** | Giữ giá trị | OnPush không phải cơ chế persistence |
| Đổi một Signal mà template đọc | **Không** | Giữ giá trị | Consumer được cập nhật theo dependency |
| Nhánh `@if` chuyển từ true sang false, làm child bị hủy | **Có**, khi hiển thị lại | Field initializer chạy lại | State trong child mới trở về mặc định |
| Dùng `[hidden]` hoặc CSS ẩn phần tử mà component vẫn tồn tại | **Không** | Giữ giá trị | Ẩn giao diện không đồng nghĩa destroy |
| Điều hướng làm route component cũ bị hủy rồi quay lại | **Thường có**, tùy reuse strategy | State thuộc instance mới | Cần xem cấu hình Router |
| Điều hướng tới cùng route config nhưng đổi `:id` | **Có thể không** | Giữ giá trị nếu instance được reuse | Phải theo dõi thay đổi param |
| Reload tab/browser | **Có**, toàn bộ runtime Angular được khởi tạo lại | Reset | Chỉ state bền ngoài JS runtime mới tồn tại |

Khi component thực sự bị hủy, Angular dọn view và các consumer theo vòng đời tương ứng. Một `signal('')` nằm trong instance cũ **không tự được khôi phục** vào instance mới. Nhưng một service `providedIn: 'root'` thường vẫn là **cùng service instance** qua các lần đổi route trong **cùng một phiên chạy ứng dụng**; nó không sống qua refresh toàn bộ trang nếu không có persistence khác.

### Sơ đồ vòng đời

~~~mermaid
flowchart TD
    CREATE["Tạo component A"] --> INIT["Khởi tạo field Signals / Forms"]
    INIT --> VIEW["Render / người dùng tương tác"]
    VIEW --> CHECK{"Điều gì thay đổi?"}
    CHECK -->|"Chỉ change detection"| VIEW
    CHECK -->|"@if loại child / route destroy"| DESTROY["Destroy instance A + cleanup"]
    CHECK -->|"Param mới, Router reuse"| REUSE["Vẫn instance A: reconcile state"]
    REUSE --> VIEW
    DESTROY --> NEW["Tạo instance B"]
    NEW --> RESTORE{"Nguồn state ở đâu?"}
    RESTORE -->|"Chỉ thuộc component"| DEFAULT["Reset về mặc định"]
    RESTORE -->|"Ở cha/service còn sống"| SHARED["Đọc state đã giữ"]
    RESTORE -->|"URL/storage/server"| HYDRATE["Khôi phục có kiểm soát"]
    DEFAULT --> VIEW2["Render instance B"]
    SHARED --> VIEW2
    HYDRATE --> VIEW2
~~~

**Nguyên tắc trọng tâm:** sự tồn tại của state phải gắn với một **owner**. Nếu owner bị hủy, state của owner không còn trừ khi được đẩy sang owner sống lâu hơn hoặc đã được lưu ra một nguồn khác.

## 2. Quyết định chính sách theo ý nghĩa nghiệp vụ

Không phải mọi state đều đáng giữ.

| State ví dụ | Khi quay lại màn hình | Nơi sở hữu thường phù hợp | Vì sao |
| --- | --- | --- | --- |
| Tooltip đang mở | **Reset** | Component | Chỉ có ý nghĩa trong view đang mở |
| Dòng đang hover | **Reset** | Component | Trạng thái tương tác tức thời |
| Form xác nhận xóa chưa gửi | **Reset** hoặc hỏi lại | Component/dialog | Tránh giữ ý định nguy hiểm ngoài ngữ cảnh |
| Tab đang chọn trong một màn hình | Tùy sản phẩm: reset hoặc giữ | Component, feature store hoặc URL | Có thể là lựa chọn điều hướng |
| Từ khóa và bộ lọc danh sách | Thường có ích nếu **giữ** | URL hoặc feature state | Có thể chia sẻ/deep link |
| ID khóa học đang xem | Khôi phục theo **route param** | Router URL | Định danh nội dung hiện hành |
| Ghi chú đang soạn | Cân nhắc **khôi phục draft** | Feature store, sessionStorage hoặc server | Không muốn mất công việc chưa lưu |
| Trạng thái `isSubmitting` | **Không khôi phục boolean cũ** như sự thật | Request/command owner | Sau reload không thể coi công việc cũ còn chạy |
| Access token, quyền truy cập | Theo cơ chế auth chuyên dụng | Auth service/backend | Không lưu tùy tiện vào localStorage bài học |
| Dữ liệu riêng của tenant A | Không được hiển thị trong tenant B | State phân vùng theo tenant | Tránh lộ thông tin qua state cũ |

Một chính sách cần mô tả **hai thời điểm khác nhau**:

- **Khi rời view:** có xóa state hay vẫn giữ? Có dừng HTTP, timer, listener không?
- **Khi quay lại:** lấy mặc định, đọc store còn sống, URL, bản lưu browser hay API?

Lưu mọi thứ vào `localStorage` cho “tiện” dễ làm state cũ tồn tại quá lâu. Ngược lại, reset mọi thứ khiến trải nghiệm quay lại một form dài trở nên tệ. Đúng hay sai phụ thuộc **tính chất dữ liệu, phạm vi phiên và thời gian cần giữ**.

## 3. Reset tự nhiên khi state chỉ thuộc component

Một component chỉ cần bộ lọc tạm thời có thể khai báo state ngay trên class:

~~~typescript
// temporary-filter.component.ts
import {
  ChangeDetectionStrategy, Component, signal
} from '@angular/core';

@Component({
  selector: 'app-temporary-filter',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="temporary-query">Tìm tạm thời</label>
    <input id="temporary-query"
           [value]="query()"
           (input)="onInput($event)" />
    <p>Từ khóa hiện hành: {{ query() || '(trống)' }}</p>
    <button type="button" (click)="clear()">Xóa bộ lọc</button>
  `
})
export class TemporaryFilterComponent {
  readonly query = signal('');

  onInput(event: Event): void {
    this.query.set((event.target as HTMLInputElement).value);
  }

  clear(): void {
    this.query.set('');
  }
}
~~~

Một host có thể tạo/hủy component qua `@if`:

~~~typescript
// recreation-host.component.ts
import { Component, signal } from '@angular/core';
import { TemporaryFilterComponent } from './temporary-filter.component';

@Component({
  selector: 'app-recreation-host',
  standalone: true,
  imports: [TemporaryFilterComponent],
  template: `
    <button type="button" (click)="toggle()">
      Hiện/ẩn bộ lọc
    </button>
    @if (shown()) {
      <app-temporary-filter />
    }
  `
})
export class RecreationHostComponent {
  readonly shown = signal(true);

  toggle(): void {
    this.shown.update(value => !value);
  }
}
~~~

Khi `shown` chuyển false, child bị hủy. Khi chuyển true, Angular tạo `TemporaryFilterComponent` mới với `query = ''`. Không phải gọi `query.set('')` trong `ngOnDestroy`: **không có consumer mới nào dùng lại instance đã hủy**.

Điều này khác `[hidden]="!shown()"`: component bị ẩn vẫn tồn tại và giữ `query`. Chọn giữa ẩn và hủy theo hiệu năng/lifecycle/tính đúng đắn, không dùng CSS ẩn như một cách persistence dài hạn.

### Đừng reset trong mỗi lần render

~~~typescript
// Sai về vòng đời và trải nghiệm:
function onEveryChangeDetection(): void {
  // this.query.set(''); // Người dùng gõ sẽ bị xóa liên tục.
}
~~~

Trong Angular, field initializer/constructor và các lifecycle hook có ý nghĩa riêng. `ngOnInit` được gọi cho **mỗi instance** khi component được khởi tạo, không phải cho mỗi lượt render. Không đặt logic reset state vào một getter được gọi từ template hoặc callback `computed`: những nơi đó có thể được đánh giá lại nhiều lần.

## 4. Test: component bị hủy rồi tạo mới phải reset state cục bộ

Test này không dùng thời gian thực; nó tạo chính host ở mục 3 và xác minh state của **hai instance khác nhau**.

~~~typescript
import { By } from '@angular/platform-browser';
import { TestBed } from '@angular/core/testing';
import { RecreationHostComponent } from './recreation-host.component';
import { TemporaryFilterComponent } from './temporary-filter.component';

describe('state thuộc component', () => {
  it('reset sau khi @if hủy và tạo child mới', () => {
    const fixture = TestBed.createComponent(RecreationHostComponent);
    fixture.detectChanges();

    const first = fixture.debugElement
      .query(By.directive(TemporaryFilterComponent))
      .componentInstance as TemporaryFilterComponent;

    first.query.set('RxJS');
    fixture.detectChanges();
    expect(first.query()).toBe('RxJS');

    fixture.componentInstance.toggle(); // shown = false
    fixture.detectChanges();
    expect(fixture.debugElement.query(
      By.directive(TemporaryFilterComponent)
    )).toBeNull();

    fixture.componentInstance.toggle(); // shown = true
    fixture.detectChanges();
    const second = fixture.debugElement
      .query(By.directive(TemporaryFilterComponent))
      .componentInstance as TemporaryFilterComponent;

    expect(second).not.toBe(first);
    expect(second.query()).toBe('');
    fixture.destroy();
  });
});
~~~

**Điểm test có ý nghĩa** là `second !== first` cùng giá trị `query() === ''`. Chỉ thấy DOM trở về chuỗi trống chưa đủ để phân biệt **component được tạo lại** hay một cơ chế nào đó chủ động reset trên cùng instance.

## 5. Giữ state qua lần tạo lại bằng component cha hoặc feature service

Nếu một form cần giữ từ khóa khi child bị hủy, hãy chuyển **ownership** lên một nơi **không bị hủy cùng child**. Một feature shell là lựa chọn rõ nghĩa: child tạo lại nhưng shell và store vẫn sống.

### Feature store bằng Signals

~~~typescript
// course-filter-store.ts
import { Injectable, computed, signal } from '@angular/core';

export type SortMode = 'recent' | 'title';

@Injectable()
export class CourseFilterStore {
  private readonly writableQuery = signal('');
  private readonly writableSort = signal<SortMode>('recent');

  readonly query = this.writableQuery.asReadonly();
  readonly sort = this.writableSort.asReadonly();
  readonly hasFilter = computed(
    () => this.query().trim().length > 0
  );

  changeQuery(value: string): void {
    this.writableQuery.set(value);
  }

  changeSort(value: SortMode): void {
    this.writableSort.set(value);
  }

  reset(): void {
    this.writableQuery.set('');
    this.writableSort.set('recent');
  }
}
~~~

Store không dùng `providedIn: 'root'`; ta chủ động **provide ở feature shell**:

~~~typescript
// filter-panel.component.ts
import { Component, inject } from '@angular/core';
import { CourseFilterStore } from './course-filter-store';

@Component({
  selector: 'app-filter-panel',
  standalone: true,
  template: `
    <label for="feature-query">Tìm khóa học</label>
    <input id="feature-query" [value]="filters.query()"
           (input)="change($event)" />
    <p>Đang lọc: {{ filters.query() || '(trống)' }}</p>
  `
})
export class FilterPanelComponent {
  readonly filters = inject(CourseFilterStore);

  change(event: Event): void {
    this.filters.changeQuery(
      (event.target as HTMLInputElement).value
    );
  }
}
~~~

~~~typescript
// course-feature-shell.component.ts
import { Component, signal } from '@angular/core';
import { CourseFilterStore } from './course-filter-store';
import { FilterPanelComponent } from './filter-panel.component';

@Component({
  selector: 'app-course-feature-shell',
  standalone: true,
  imports: [FilterPanelComponent],
  providers: [CourseFilterStore],
  template: `
    <button type="button" (click)="togglePanel()">
      Hiện/ẩn bộ lọc
    </button>
    <button type="button" (click)="resetAll()">
      Reset bộ lọc
    </button>
    @if (panelVisible()) {
      <app-filter-panel />
    }
  `
})
export class CourseFeatureShellComponent {
  readonly panelVisible = signal(true);

  constructor(private readonly filters: CourseFilterStore) {}

  togglePanel(): void {
    this.panelVisible.update(visible => !visible);
  }

  resetAll(): void {
    this.filters.reset();
  }
}
~~~

**Hợp đồng vòng đời:**

1. `CourseFeatureShellComponent` được tạo, Angular tạo một `CourseFilterStore` theo provider của shell.
2. Child `FilterPanelComponent` inject cùng store đó.
3. `@if` hủy child, nhưng **shell còn sống** nên store còn sống.
4. Khi child được tạo lại, nó đọc `filters.query()` và thấy từ khóa cũ.
5. Khi **shell cũng bị hủy**, store scope theo shell bị hủy; shell mới thường nhận store mới với giá trị mặc định.

~~~mermaid
flowchart TD
    SHELL["Feature shell còn sống"]
    STORE["CourseFilterStore"]
    CHILD1["FilterPanel A"]
    CHILD2["FilterPanel B tạo lại"]
    SHELL --> STORE
    STORE --> CHILD1
    CHILD1 -->|"@if false"| D["Destroy A"]
    D -->|"@if true"| CHILD2
    STORE --> CHILD2
    SHELL -->|"Destroy shell"| END["Store scope kết thúc"]
~~~

### Test bảo toàn state qua child và reset khi shell mới

~~~typescript
import { By } from '@angular/platform-browser';
import { TestBed } from '@angular/core/testing';
import { CourseFeatureShellComponent } from './course-feature-shell.component';
import { CourseFilterStore } from './course-filter-store';
import { FilterPanelComponent } from './filter-panel.component';

it('giữ state trong shell, nhưng reset sau khi tạo shell khác', () => {
  const firstFixture = TestBed.createComponent(CourseFeatureShellComponent);
  firstFixture.detectChanges();
  const store = firstFixture.debugElement.injector.get(CourseFilterStore);
  store.changeQuery('signals');

  firstFixture.componentInstance.togglePanel();
  firstFixture.detectChanges();
  firstFixture.componentInstance.togglePanel();
  firstFixture.detectChanges();

  const panel = firstFixture.debugElement
    .query(By.directive(FilterPanelComponent))
    .componentInstance as FilterPanelComponent;
  expect(panel.filters.query()).toBe('signals');

  firstFixture.destroy();

  const nextFixture = TestBed.createComponent(CourseFeatureShellComponent);
  nextFixture.detectChanges();
  const nextStore = nextFixture.debugElement.injector.get(CourseFilterStore);
  expect(nextStore).not.toBe(store);
  expect(nextStore.query()).toBe('');
  nextFixture.destroy();
});
~~~

Một lựa chọn khác là cung cấp store qua **route providers**. Tuy nhiên, thời gian sống của route injector còn phụ thuộc Router và cấu hình reuse; **không được mặc định mỗi lần route component bị tạo lại thì route injector cũng tạo lại**. Khi yêu cầu reset chính xác lúc rời một màn hình, hãy thiết kế owner và cơ chế reset rõ, không suy đoán từ tên “route-scoped”.

## 6. Khi state cần chia sẻ được: dùng URL làm nguồn khôi phục

Từ khóa, bộ lọc, trang số và chế độ sort là những trạng thái có thể hữu ích trong **deep link**, nút Back/Forward và reload toàn bộ trình duyệt. Trong trường hợp này, **URL thường tốt hơn localStorage**, vì người dùng có thể sao chép liên kết và hiểu mình đang ở màn hình nào.

Ví dụ:

~~~text
/courses?q=rxjs&page=2&sort=title
~~~

URL trả lời rõ: người dùng đang tìm “rxjs”, ở trang 2, sắp xếp theo tên. Điều này khác một popup đang mở hoặc một đoạn draft nhạy cảm; **không đưa dữ liệu riêng tư hoặc văn bản dài chưa lưu vào query string**.

### Đọc query params như state có thể thay đổi

~~~typescript
// course-list-page.component.ts
import {
  ChangeDetectionStrategy, Component, computed, inject
} from '@angular/core';
import { ActivatedRoute, ParamMap, Router } from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';

type SortMode = 'recent' | 'title';

function readPage(raw: string | null): number {
  const page = Number(raw);
  return raw !== null &&
    Number.isInteger(page) &&
    page >= 1 &&
    page <= 1000
    ? page
    : 1;
}

function readSort(raw: string | null): SortMode {
  return raw === 'title' ? 'title' : 'recent';
}

@Component({
  selector: 'app-course-list-page',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="course-search">Tìm kiếm</label>
    <input id="course-search"
           [value]="query()"
           (input)="onQueryInput($event)" />
    <p>Trang {{ page() }} — sắp xếp {{ sort() }}</p>
    <button type="button" (click)="goToPage(1)">Trang đầu</button>
  `
})
export class CourseListPageComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);

  // snapshot cung cấp giá trị trước emission đầu tiên, đồng thời
  // queryParamMap tiếp tục thay đổi khi Router reuse component.
  private readonly queryParams = toSignal(
    this.route.queryParamMap,
    { initialValue: this.route.snapshot.queryParamMap }
  );

  readonly query = computed(
    () => (this.queryParams().get('q') ?? '').slice(0, 100)
  );
  readonly page = computed(
    () => readPage(this.queryParams().get('page'))
  );
  readonly sort = computed(
    () => readSort(this.queryParams().get('sort'))
  );

  onQueryInput(event: Event): void {
    const value = (event.target as HTMLInputElement).value;
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { q: value || null, page: 1 },
      queryParamsHandling: 'merge',
      replaceUrl: true
    });
  }

  goToPage(page: number): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { page },
      queryParamsHandling: 'merge'
    });
  }
}
~~~

Trong snippet này, các hàm parse **không tin dữ liệu URL là hợp lệ**: trang âm, không nguyên hoặc quá lớn quay về 1; sort không có trong danh sách thì chọn `recent`. `toSignal` theo dõi `queryParamMap` suốt vòng đời component và tự dọn subscription khi component bị hủy.

**Một nguồn sự thật:** `query`, `page` và `sort` là các `computed` chỉ đọc từ URL. Component không giữ thêm một writable Signal khác rồi cố đồng bộ hai chiều bằng `effect`. Khi cần thay URL, dùng Router. `replaceUrl: true` cho ký tự đang gõ tránh tạo một mục lịch sử cho từng phím; nút chuyển trang có thể tạo một entry để Back quay lại trang trước.

**Đổi tham số không đồng nghĩa tạo component mới.** Router có thể reuse cùng instance trên cùng route config. Vì vậy, chỉ dùng `this.route.snapshot.queryParamMap` trong constructor để đặt state **một lần** có thể bỏ lỡ những lần người dùng đổi URL khi component còn sống. Dùng stream `queryParamMap`/`paramMap` khi cần phản ứng với các lần đổi.

### Ranh giới event và phản hồi UI

`router.navigate` là thao tác bất đồng bộ. Với URL làm nguồn sự thật, giá trị `query()` chỉ thay sau khi Router cập nhật trạng thái; nếu có guard, navigation thất bại hoặc người dùng gõ cực nhanh, cần xem xét UI có nên giữ **draft input tạm thời** rồi reconcile theo URL hay không. Ví dụ trên phù hợp để hiểu nguồn state, không phải mẫu tối ưu cuối cùng cho một ô nhập cần debounce sâu.

Nếu người dùng cần Back khôi phục mọi lần nhập, bỏ `replaceUrl: true` theo yêu cầu lịch sử; nếu chỉ muốn Back qua các hành động chuyển trang, giữ nó. **Chính sách lịch sử là quyết định UX**, không phải một thuộc tính có đáp án duy nhất.

## 7. Reset khi cùng instance đổi ngữ cảnh: dùng source làm tín hiệu

Một lỗi thường gặp là coi `ngOnInit` như điểm reset “mỗi khi mở khóa học khác”. Router có thể **giữ component** khi đi từ `/courses/101` sang `/courses/202`, rồi cập nhật route param. Nếu state liên quan khóa 101 vẫn còn, giao diện có thể cho phép sửa nhầm dữ liệu trong ngữ cảnh 202.

### linkedSignal cho giá trị được phép chỉnh sửa nhưng phụ thuộc ID

Giả sử tab chi tiết có hai lựa chọn `overview` và `notes`. Người dùng được phép chọn tab, nhưng mỗi lần ID khóa học đổi cần trở về `overview`:

~~~typescript
import {
  Component, input, linkedSignal
} from '@angular/core';

type DetailsTab = 'overview' | 'notes';

@Component({
  selector: 'app-course-tabs',
  standalone: true,
  template: `
    <p>Khóa học: {{ courseId() }}</p>
    <button (click)="select('overview')">Tổng quan</button>
    <button (click)="select('notes')">Ghi chú</button>
    <p>Tab đang chọn: {{ selectedTab() }}</p>
  `
})
export class CourseTabsComponent {
  readonly courseId = input.required<number>();

  readonly selectedTab = linkedSignal({
    source: () => this.courseId(),
    computation: (): DetailsTab => 'overview'
  });

  select(tab: DetailsTab): void {
    this.selectedTab.set(tab);
  }
}
~~~

Khi parent đổi `[courseId]` trên **cùng instance**:

- `courseId()` thay đổi và `linkedSignal` chọn lại `overview`.
- Người dùng vẫn có thể bấm chọn `notes` trong khoảng thời gian khóa học không đổi.
- Nếu chỉ dùng `signal<DetailsTab>('overview')`, việc đổi `courseId` **không tự reset**.
- Nếu chỉ dùng `computed(() => 'overview')`, người dùng **không thể set** tab.

Đây là khác biệt giữa **reset vì instance mới** và **reset vì nguồn nghiệp vụ mới**. `linkedSignal` là một lựa chọn phù hợp cho state cục bộ có thể sửa nhưng ràng buộc bởi source.

**Lưu ý:** ví dụ đặt lại tab khi **ID đổi**, không phải cứ object `Course` được API trả về tham chiếu mới. Nếu source liên kết là toàn bộ object và object đổi sau mỗi refresh, có thể reset tab ngoài ý muốn; hãy chọn dependency diễn tả đúng quy tắc nghiệp vụ.

### @for track ID hay track index?

~~~html
@for (course of courses(); track course.id) {
  <app-course-row [course]="course" />
}
~~~

Khi `track course.id`, Angular có thể giữ lại instance row cùng ID khi danh sách sắp xếp lại. Một row mới chỉ được tạo khi identity cần thiết thay đổi. Nếu dùng `track $index` và người dùng sort/filter, state cục bộ trong row có thể **đi theo vị trí**, không đi theo khóa học mong muốn.

Với form/nút trong mỗi dòng, chọn identity ổn định giúp tránh state bị gắn nhầm item. Tuy nhiên, `track id` không tự reset state của row khi các trường của cùng item thay đổi; nếu state phải reset theo version, cần biểu diễn version trong logic của child.

## 8. FormControl và FormGroup: hiểu rõ reset của form

Reactive Forms lưu trạng thái trên **instance control**: `value`, `dirty`, `touched`, validation state, v.v. Khi form được khai báo trong component vừa được tạo lại, những control đó cũng thường mới.

~~~typescript
import { Component } from '@angular/core';
import {
  FormControl, FormGroup, ReactiveFormsModule, Validators
} from '@angular/forms';

@Component({
  selector: 'app-course-filter-form',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <form [formGroup]="form">
      <input aria-label="Từ khóa" formControlName="query" />
      <select aria-label="Sắp xếp" formControlName="sort">
        <option value="recent">Mới nhất</option>
        <option value="title">Tiêu đề</option>
      </select>
    </form>
    <button type="button" (click)="resetFilters()">Reset</button>
  `
})
export class CourseFilterFormComponent {
  readonly form = new FormGroup({
    query: new FormControl('', {
      nonNullable: true
    }),
    sort: new FormControl<'recent' | 'title'>('recent', {
      nonNullable: true,
      validators: [Validators.required]
    })
  });

  resetFilters(): void {
    this.form.reset(); // Với nonNullable, trở về giá trị khởi tạo.
  }
}
~~~

**Sự khác biệt quan trọng:**

- `new FormControl('', { nonNullable: true })` có giá trị mặc định là `''`; `reset()` thường về giá trị ban đầu, không thành `null`.
- Một `FormControl('')` cho phép null mặc định có thể reset thành `null`; đừng giả định mọi control đều non-null sau reset.
- `form.reset(...)` còn cập nhật những cờ trạng thái form như pristine/untouched, khác với việc chỉ `form.patchValue(...)`.
- Nếu muốn lấy giá trị nháp từ URL/storage/API, hãy **khôi phục trước khi bật autosave**; `patchValue`/`reset` có thể phát `valueChanges` và vô tình được xử lý như nhập liệu mới. Có thể dùng `{ emitEvent: false }` khi khởi tạo có chủ đích.

~~~typescript
// Khi có bản draft hợp lệ:
form.reset(
  { query: saved.query, sort: saved.sort },
  { emitEvent: false }
);
// Đánh giá lại việc có cần phát intent tìm kiếm hay không:
// chặn event khi restore tránh submit/search ngoài ý muốn.
~~~

Biến `form` và `saved` trong đoạn sau là các giá trị đã khai báo ở scope form/facade tương ứng. Đừng gọi `form.reset` trong `ngAfterViewChecked` hoặc trong getter template; đó sẽ là reset lặp.

## 9. Khôi phục sau reload tab: chọn sessionStorage hay localStorage?

Nếu chỉ đặt state trong service hay Signal, khi **reload toàn bộ browser tab**, runtime Angular cũ mất đi. Muốn khôi phục một bản nháp sau reload, cần persistence như:

| Nguồn | Thường giữ tới khi nào? | Có hỗ trợ deep link? | Điểm cần chú ý |
| --- | --- | --- | --- |
| Component Signal | Tới khi component bị hủy | Không | Reset tự nhiên |
| Feature service | Tới khi owner service bị hủy | Không | Không tự sống qua reload trang |
| NgRx Store memory | Tới khi store/app được dọn | Không | Có thể cần meta-reducer/hydration riêng |
| Query params/router params | Trong URL | **Có** | Đừng đưa PII/draft bí mật vào URL |
| `sessionStorage` | Trong phạm vi phiên của tab theo quy tắc browser | Không trực tiếp | Có thể dùng cho draft ngắn hạn; không đồng bộ tab tự động |
| `localStorage` | Qua các phiên tới khi bị xóa | Không trực tiếp | Có thể stale, chia sẻ theo origin và cần phân vùng |
| Backend lưu draft | Theo tài khoản và chính sách server | Tùy sản phẩm | Có mạng, version/xung đột và quyền truy cập |

**Không lưu token, mật khẩu, dữ liệu nhạy cảm hoặc quyền truy cập vào ví dụ storage thông thường.** Browser storage dễ bị script cùng origin truy cập nếu ứng dụng bị XSS; dữ liệu lưu còn có thể được nhìn thấy trên thiết bị dùng chung. Một draft về nội dung riêng tư nên có phân loại bảo mật và cơ chế phía server phù hợp.

### Schema có version và thời điểm

Đừng lưu dữ liệu JSON rồi tin mọi nội dung đọc lại đều đúng schema hiện tại.

~~~typescript
// draft-codec.ts
export interface DraftV1 {
  readonly version: 1;
  readonly text: string;
  readonly savedAtMs: number;
}

export function decodeDraft(
  raw: string | null,
  nowMs: number,
  maxAgeMs = 24 * 60 * 60 * 1000
): string | null {
  if (raw === null) return null;

  try {
    const data: unknown = JSON.parse(raw);
    if (typeof data !== 'object' || data === null) return null;
    const candidate = data as Record<string, unknown>;

    if (candidate['version'] !== 1 ||
        typeof candidate['text'] !== 'string' ||
        typeof candidate['savedAtMs'] !== 'number' ||
        !Number.isFinite(candidate['savedAtMs'])) {
      return null;
    }

    const ageMs = nowMs - candidate['savedAtMs'];
    if (ageMs < 0 || ageMs > maxAgeMs) return null;

    return candidate['text'];
  } catch {
    return null; // Storage cũ/hỏng; quay về mặc định.
  }
}
~~~

Ví dụ dùng TTL tối đa **24 giờ** cho bản nháp minh họa. Quy tắc thời hạn phải phù hợp nghiệp vụ thực tế; với ghi chú dài cần lưu bền, chính sách backend/version có thể hợp lý hơn. Việc kiểm tra `version` cho phép thay đổi schema sau này mà không âm thầm diễn giải sai dữ liệu của phiên bản trước.

## 10. Storage adapter an toàn với SSR và kiểm thử

Trong Angular hỗ trợ server-side rendering, code component có thể chạy ở **server**, nơi không có `window` hoặc `localStorage`. Gọi `window.sessionStorage` ở field initializer mà không kiểm tra nền tảng có thể làm SSR lỗi ngay khi render.

Một adapter thông qua Dependency Injection:

~~~typescript
// draft-storage.ts
import {
  InjectionToken, PLATFORM_ID, inject
} from '@angular/core';
import { isPlatformBrowser } from '@angular/common';

export interface DraftStorage {
  read(key: string): string | null;
  write(key: string, raw: string): void;
  remove(key: string): void;
}

export const DRAFT_STORAGE = new InjectionToken<DraftStorage>(
  'DRAFT_STORAGE',
  {
    providedIn: 'root',
    factory: () => {
      const isBrowser = isPlatformBrowser(inject(PLATFORM_ID));

      // Server: không truy cập window.
      if (!isBrowser) {
        return {
          read: () => null,
          write: () => {},
          remove: () => {}
        };
      }

      // Browser: API có thể bị chặn bởi chính sách privacy,
      // quota hoặc chế độ chạy ứng dụng, nên phải xử lý lỗi.
      return {
        read: key => {
          try { return window.sessionStorage.getItem(key); }
          catch { return null; }
        },
        write: (key, raw) => {
          try { window.sessionStorage.setItem(key, raw); }
          catch { /* Không coi storage là nguồn bảo đảm. */ }
        },
        remove: key => {
          try { window.sessionStorage.removeItem(key); }
          catch { /* Có thể báo UI khi sản phẩm yêu cầu. */ }
        }
      };
    }
  }
);
~~~

Adapter này tách chi tiết `sessionStorage` khỏi component, dễ thay bằng **fake in-memory** trong test. Với sản phẩm cần báo người dùng rằng bản nháp không thể lưu, đừng âm thầm bỏ lỗi như mẫu tối giản; mở rộng adapter để trả kết quả hoặc phát trạng thái lỗi.

**Phân vùng theo người dùng:** key không nên chỉ là `'draft'` nếu có nhiều tài khoản/tenant/khóa học dùng chung origin. Ví dụ `'course-draft:v1:' + tenantId + ':' + courseId`; khi đổi user/tenant, cần thay key và làm sạch dữ liệu thuộc phiên trước theo yêu cầu bảo mật.

## 11. Restore trước khi autosave: tránh mất bản nháp trong lúc khởi tạo

Đây là lỗi thực tế:

~~~text
1. component mới tạo với text = ''.
2. effect autosave chạy, ghi '' lên sessionStorage.
3. code mới đọc sessionStorage để restore.
4. bản nháp cũ đã bị thay bằng chuỗi trống.
~~~

**Thứ tự đúng** là khôi phục bản lưu trước, sau đó mới cho phép cơ chế tự ghi. Với SSR/hydration, còn phải tránh server render nội dung A nhưng browser lập tức render nội dung B **trước khi hydration hoàn tất**.

### Component khôi phục sau lượt render đầu tiên

~~~typescript
// course-draft.component.ts
import {
  ChangeDetectionStrategy, Component, afterNextRender,
  effect, inject, signal
} from '@angular/core';
import { DRAFT_STORAGE } from './draft-storage';
import { decodeDraft, DraftV1 } from './draft-codec';

@Component({
  selector: 'app-course-draft',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (!ready()) {
      <p role="status">Đang kiểm tra bản nháp...</p>
    } @else {
      <label for="draft-content">Nội dung bản nháp</label>
      <textarea id="draft-content"
                [value]="text()"
                (input)="onInput($event)"></textarea>
      <button type="button" (click)="reset()">Xóa bản nháp</button>
    }
  `
})
export class CourseDraftComponent {
  private readonly storage = inject(DRAFT_STORAGE);
  private readonly key = 'course-draft:v1:sample';

  readonly text = signal('');
  readonly ready = signal(false);
  readonly dirtySinceRestore = signal(false);

  constructor() {
    // afterNextRender không chạy khi server render.
    // Restore sau lượt render đầu tiên ở browser.
    afterNextRender(() => {
      const restored = decodeDraft(
        this.storage.read(this.key),
        Date.now()
      );
      if (restored !== null) this.text.set(restored);
      this.ready.set(true);
    });

    effect(() => {
      // Không ghi trước restore và không coi restore là edit.
      if (!this.ready() || !this.dirtySinceRestore()) return;

      const currentText = this.text();
      if (currentText === '') {
        this.storage.remove(this.key);
        return;
      }

      const payload: DraftV1 = {
        version: 1,
        text: currentText,
        savedAtMs: Date.now()
      };
      this.storage.write(this.key, JSON.stringify(payload));
    });
  }

  onInput(event: Event): void {
    this.text.set((event.target as HTMLTextAreaElement).value);
    this.dirtySinceRestore.set(true);
  }

  reset(): void {
    // Effect sẽ thấy text trống và xóa bản lưu.
    this.text.set('');
    this.dirtySinceRestore.set(true);
  }
}
~~~

**Phân tích vòng đời:**

1. Component được tạo với `text=''`, `ready=false`; template thể hiện đang kiểm tra bản nháp.
2. Effect có thể chạy nhưng gặp `!ready()` thì **không ghi storage**.
3. `afterNextRender` ở browser đọc bản nháp hợp lệ và đưa vào Signal.
4. `ready.set(true)` làm UI cho phép nhập; riêng việc khôi phục **không bật `dirtySinceRestore`**, nên không cập nhật lại `savedAtMs` chỉ vì màn hình được mở.
5. Khi người dùng gõ hoặc chọn reset, `dirtySinceRestore` bật và `text` thay đổi; Angular điều phối effect ghi/xóa bản nháp.
6. Khi component bị hủy, effect thuộc component được dọn, không tiếp tục ghi từ instance cũ.
7. Khi component được tạo lại, quy trình đọc bản nháp diễn ra lần nữa.

Trong ví dụ, key cố định **chỉ để minh họa một draft duy nhất**; production cần key theo ID khóa học, user/tenant và chính sách phân vùng rõ ràng. Nếu khóa học/người dùng có thể đổi **trên cùng component**, phải thay nguồn key một cách phản ứng và giải quyết việc lưu bản nháp cũ trước khi đổi, không giữ key sample cố định.

### Ranh giới SSR/hydration và trạng thái chưa sẵn sàng

`afterNextRender` chạy ở browser sau render, không chạy ở server. Vì vậy bản nháp lưu tại browser không bị đọc trên server; khung trạng thái “Đang kiểm tra bản nháp” có thể nhất quán qua quá trình hydration, rồi UI chuyển sang nội dung đã khôi phục. Mẫu này có thể gây một nhịp chuyển giao diện; nếu UX cần khác, phải thiết kế trạng thái loading/hydration phù hợp.

**Không dùng bản nháp local để xác định quyền truy cập.** Một người có thể sửa dữ liệu browser; server phải tự xác thực/ủy quyền với nội dung quan trọng.

### Khi autosave cần debounce

Effect ở trên ghi sau các lần state được Angular xử lý. Với văn bản dài, sản phẩm có thể muốn giảm số lần ghi xuống storage bằng RxJS. Khi đó, hãy tạo **một Signal dẫn xuất vừa xét `ready` vừa xét `text`**, rồi đưa chính Signal đó vào Observable:

~~~typescript
import { computed } from '@angular/core';
import {
  toObservable, takeUntilDestroyed
} from '@angular/core/rxjs-interop';
import { debounceTime, filter } from 'rxjs';

// Biến thể THAY THẾ effect autosave của CourseDraftComponent,
// dùng trong cùng class và giữ nguyên phần afterNextRender restore.
private readonly draftToSave = computed(() =>
  this.ready() && this.dirtySinceRestore()
    ? this.text()
    : null
);

constructor() {
  // Trong thực tế giữ cả afterNextRender để restore như mục trên.
  toObservable(this.draftToSave).pipe(
    filter((value): value is string => value !== null),
    debounceTime(500),
    takeUntilDestroyed()
  ).subscribe(value => {
    if (value === '') {
      this.storage.remove(this.key);
    } else {
      const payload: DraftV1 = {
        version: 1,
        text: value,
        savedAtMs: Date.now()
      };
      this.storage.write(this.key, JSON.stringify(payload));
    }
  });
}
~~~

**Đây là biến thể thay thế, không thêm song song với effect trước đó** (nếu thêm cả hai sẽ ghi hai lần). Trong một class thực tế, gộp việc đăng ký `afterNextRender` và pipeline vào **cùng một constructor**. `takeUntilDestroyed()` ở constructor được gọi trong injection context để dọn subscription theo vòng đời component. `draftToSave` phụ thuộc cả `ready` lẫn `text` khi đã sẵn sàng; khác với việc gọi `ready()` bên trong một toán tử RxJS rồi tưởng đó là một dependency reactive.

Debounce chỉ dùng cho **state bản nháp có thể gộp các thay đổi trung gian**. Nếu nghiệp vụ yêu cầu mọi hành động “Lưu đăng ký học” phải được xử lý chính xác một lần, hãy dùng command stream/transaction riêng, không dựa vào debounce state.

### Test bản nháp: TTL và không ghi đè trước khi restore

Trước hết, kiểm tra logic `decodeDraft` bằng đồng hồ giả **không cần chờ 24 giờ thật**:

~~~typescript
import { decodeDraft } from './draft-codec';

describe('decodeDraft', () => {
  it('không nhận JSON hỏng, phiên bản sai hoặc bản quá hạn', () => {
    const nowMs = 100_000_000;
    const encode = (text: string, savedAtMs: number) =>
      JSON.stringify({ version: 1, text, savedAtMs });

    expect(decodeDraft(encode('Còn mới', nowMs - 86_399_999), nowMs))
      .toBe('Còn mới');
    expect(decodeDraft(encode('Quá hạn', nowMs - 86_400_001), nowMs))
      .toBeNull();
    expect(decodeDraft(encode('Từ tương lai', nowMs + 100), nowMs))
      .toBeNull();
    expect(decodeDraft('not valid json', nowMs)).toBeNull();
    expect(decodeDraft(JSON.stringify({
      version: 2, text: 'Schema khác', savedAtMs: nowMs
    }), nowMs)).toBeNull();
  });
});
~~~

Sau đó, dùng **fake storage** để kiểm tra thứ tự khôi phục–ghi của component. Trong Angular TestBed chạy trên browser, `afterNextRender` được kích hoạt sau render; khi test dùng scheduler khác, hãy flush render và chờ ổn định theo cấu hình test.

~~~typescript
import { TestBed } from '@angular/core/testing';
import { CourseDraftComponent } from './course-draft.component';
import { DRAFT_STORAGE, DraftStorage } from './draft-storage';

it('restore draft nhưng không autosave cho tới khi người dùng sửa', async () => {
  const key = 'course-draft:v1:sample';
  let stored: string | null = JSON.stringify({
    version: 1,
    text: 'Bản đã lưu',
    savedAtMs: Date.now()
  });
  const writes: string[] = [];

  const fake: DraftStorage = {
    read: requested => requested === key ? stored : null,
    write: (requested, raw) => {
      if (requested !== key) throw new Error('Sai key');
      writes.push(raw);
      stored = raw;
    },
    remove: requested => {
      if (requested === key) stored = null;
    }
  };

  TestBed.configureTestingModule({
    providers: [{ provide: DRAFT_STORAGE, useValue: fake }]
  });
  const fixture = TestBed.createComponent(CourseDraftComponent);
  fixture.detectChanges();
  await fixture.whenStable();

  expect(fixture.componentInstance.ready()).toBeTrue();
  expect(fixture.componentInstance.text()).toBe('Bản đã lưu');
  expect(writes).toEqual([]); // Restore không phải lần chỉnh sửa.

  const input = fixture.nativeElement.querySelector(
    'textarea'
  ) as HTMLTextAreaElement;
  input.value = 'Đã chỉnh sửa';
  input.dispatchEvent(new Event('input'));
  fixture.detectChanges();
  await fixture.whenStable();

  expect(writes.length).toBeGreaterThan(0);
  expect(JSON.parse(writes[writes.length - 1]).text)
    .toBe('Đã chỉnh sửa');

  fixture.destroy();
});
~~~

Test không kiểm tra storage thật của hệ điều hành: nó chứng minh đúng **hợp đồng component với adapter** và bảo đảm không có thao tác `write` chỉ vì `afterNextRender` vừa khôi phục bản cũ. Với yêu cầu production, cần kiểm thử thêm lỗi storage bị chặn, thay key khi đổi course/user và reset/xóa bản nháp khi đăng xuất.

## 12. Thứ tự khôi phục: URL, draft đã lưu, hay mặc định?

Một màn hình có thể cùng lúc có ba nguồn:

- URL đang chứa `?q=rxjs`.
- `sessionStorage` còn lưu từ khóa `angular`.
- Mặc định của sản phẩm là chuỗi trống.

Nếu code không ghi rõ ưu tiên, kết quả phụ thuộc **thứ tự callback async hoàn tất**, gây nhảy UI hoặc overwrite trạng thái.

Ví dụ chính sách thường hợp lý:

1. **URL explicit** có giá trị hợp lệ: dùng URL (deep link/back/forward).
2. Nếu URL **không chứa** key đó: dùng draft lưu theo đúng phiên/ngữ cảnh nếu còn hạn.
3. Nếu cả hai không có: dùng mặc định.
4. Sau khi chọn một nguồn, **chỉ có một owner cho state chính** và việc đồng bộ ngược được quy định rõ.

~~~typescript
interface RestoreInputs {
  readonly urlQuery: string | null; // null: không có key
  readonly savedQuery: string | null;
  readonly defaultQuery: string;
}

function chooseInitialQuery(inputs: RestoreInputs): string {
  // URL có q='' là quyết định explicit: phải giữ chuỗi rỗng.
  if (inputs.urlQuery !== null) {
    return inputs.urlQuery.slice(0, 100);
  }
  if (inputs.savedQuery !== null) {
    return inputs.savedQuery.slice(0, 100);
  }
  return inputs.defaultQuery;
}

chooseInitialQuery({
  urlQuery: '',
  savedQuery: 'RxJS',
  defaultQuery: 'Angular'
}); // => '' chứ không phải 'RxJS'.
~~~

**Đặc biệt:** không viết `urlQuery || savedQuery || defaultQuery` nếu chuỗi rỗng là một giá trị có chủ đích. `||` sẽ coi `''` là falsy và bỏ qua quyết định “xóa từ khóa” trên URL. Tương tự, `??` phù hợp hơn khi muốn fallback chỉ cho `null` hoặc `undefined`.

### Khôi phục asynchronous từ server

Nếu draft được lưu server, việc load có thể hoàn tất **sau khi người dùng đã bắt đầu nhập trên form mới**. Không được vô điều kiện `form.patchValue(serverDraft)` rồi ghi đè nội dung vừa nhập. Cần chính sách:

- Khóa input trong lúc restore nếu nghiệp vụ cho phép.
- Hoặc lưu phiên bản/ID request và chỉ apply nếu form vẫn pristine, user chưa nhập và đúng entity ID.
- Nếu user đã nhập, yêu cầu lựa chọn merge/giữ local thay vì âm thầm overwrite.

Đây là vấn đề **quyền commit** giống request HTTP khác trong reactive programming, không chỉ là “đọc đúng storage”.

## 13. Async state không nên được khôi phục như dữ liệu tĩnh

Giả sử người dùng rời màn hình khi một HTTP request đang chạy. Lưu `loading=true` vào storage rồi reload browser **không có nghĩa request cũ vẫn được chủ sở hữu của trang mới quan sát**.

| Thuộc tính | Có nên khôi phục y nguyên? | Lý do |
| --- | --- | --- |
| `query`, `selectedTab` | Có thể | Ý định người dùng có thể còn hiệu lực |
| `draftText` | Có thể, sau validation | Công việc nhập liệu cần giữ |
| `isLoading` của request cũ | **Không** | Vòng đời request cũ không còn tương ứng |
| `error` lần trước | Thường không coi là lỗi mới | Tình trạng mạng có thể khác |
| `requestId` cũ | Không tái sử dụng tùy tiện | Request mới cần identity/generation mới |
| `lastGoodData` có key + timestamp | Tùy chính sách cache | Cần freshness, phân vùng và invalidation |
| `isSubmitting` của lệnh ghi | Không tự kết luận | Cần kiểm tra server xem lệnh đã commit hay chưa |

**Một component mới phải tạo luồng tải mới từ các tham số được khôi phục**, thay vì sao chép trạng thái mạng tạm thời của instance trước. Với tác vụ ghi dài hạn, quyền sở hữu nên ở service/Store hoặc backend, không gắn duy nhất với lifecycle của form component.

## 14. Router reuse và HTTP: hủy kết quả của entity cũ

Ngay cả khi component **không bị tạo lại**, `paramMap` vẫn có thể thay đổi. Một màn hình chi tiết nên dùng luồng tham số để điều phối HTTP:

~~~typescript
// routed-course-details.component.ts
import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute } from '@angular/router';
import {
  catchError, concat, distinctUntilChanged, map,
  of, switchMap
} from 'rxjs';

interface Course {
  readonly id: number;
  readonly title: string;
}

type CourseView =
  | { kind: 'empty' }
  | { kind: 'loading'; id: string }
  | { kind: 'ready'; id: string; course: Course }
  | { kind: 'error'; id: string; message: string };

@Component({
  selector: 'app-routed-course-details',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (view(); as current) {
      @switch (current.kind) {
        @case ('empty') { <p>Chưa chọn khóa học.</p> }
        @case ('loading') { <p role="status">Đang tải...</p> }
        @case ('error') { <p role="alert">Không tải được khóa học.</p> }
        @case ('ready') {
          <h2>{{ current.course.title }}</h2>
        }
      }
    }
  `
})
export class RoutedCourseDetailsComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly http = inject(HttpClient);

  private readonly view$ = this.route.paramMap.pipe(
    map(params => params.get('id')),
    distinctUntilChanged(),
    switchMap(id => {
      if (id === null) {
        return of<CourseView>({ kind: 'empty' });
      }

      return concat(
        of<CourseView>({ kind: 'loading', id }),
        this.http.get<Course>(
          '/api/courses/' + encodeURIComponent(id)
        ).pipe(
          map((course): CourseView => ({
            kind: 'ready', id, course
          })),
          catchError(() => of<CourseView>({
            kind: 'error', id, message: 'Tải thất bại'
          }))
        )
      );
    })
  );

  readonly view = toSignal(this.view$, {
    initialValue: { kind: 'empty' } as CourseView
  });
}
~~~

Mẫu này **chỉ đọc đúng route param hiện hành** và đưa nó qua `switchMap`. Khi từ `/courses/101` sang `/courses/202` trên cùng route config, `switchMap` unsubscribe HTTP 101 trước khi subscribe HTTP 202. `catchError` nằm trong inner để một lỗi không đóng luồng theo dõi route.

### Thay request cũ và hủy component là hai trục khác nhau

- **ID đổi:** `switchMap` đóng inner trước, ngay cả khi component vẫn tồn tại.
- **Component bị hủy:** `toSignal` unsubscribe khỏi `view$` theo injection context; inner HTTP đang chạy được đóng.
- **Promise/SDK không hỗ trợ abort:** unsubscribe phía RxJS không bảo đảm dừng side effect nằm ngoài Observable; cần generation/request ID ở điểm ghi nếu có writer khác.
- **Mutation POST/PUT:** không mặc định dùng `switchMap` nếu cần bảo đảm mọi lệnh ghi hoàn tất. Đó là quyết định riêng của công việc nghiệp vụ.

**Chủ ý không persist `view()` của request:** URL giữ identity `id`; component mới tự tải lại dữ liệu mới đúng identity, thay vì khôi phục một object course có thể stale hoặc thuộc user trước.

## 15. Test route đổi ID: instance có thể giữ nhưng HTTP cũ phải hủy

Ta dùng một `ActivatedRoute` giả có `paramMap` là `BehaviorSubject`. Với bộ kiểm thử HTTP, không cần mạng thật.

~~~typescript
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import {
  ActivatedRoute, convertToParamMap
} from '@angular/router';
import { BehaviorSubject } from 'rxjs';
import { RoutedCourseDetailsComponent } from './routed-course-details.component';

it('hủy request 101 khi cùng component chuyển sang 202', () => {
  const params = new BehaviorSubject(
    convertToParamMap({ id: '101' })
  );

  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: ActivatedRoute, useValue: { paramMap: params } }
    ]
  });

  const fixture = TestBed.createComponent(RoutedCourseDetailsComponent);
  const http = TestBed.inject(HttpTestingController);
  fixture.detectChanges();

  const first = http.expectOne('/api/courses/101');
  params.next(convertToParamMap({ id: '202' }));
  expect(first.cancelled).toBeTrue();

  const second = http.expectOne('/api/courses/202');
  second.flush({ id: 202, title: 'Angular Signals' });
  fixture.detectChanges();

  expect(fixture.componentInstance.view()).toEqual({
    kind: 'ready',
    id: '202',
    course: { id: 202, title: 'Angular Signals' }
  });

  fixture.destroy();
  http.verify({ ignoreCancelled: true });
});
~~~

Trong test, `fixture.componentInstance` là **cùng instance**, nhưng `params` đổi và inner HTTP cũ bị hủy. Test này chứng minh không nên dựa vào constructor/`ngOnInit` để xử lý mọi lần chuyển ID. `HttpTestingController` cũng phân biệt hủy phía client với phản hồi server; nó không khẳng định backend đã ngừng thực thi request.

## 16. NgRx và root service: có nên giữ state qua navigation?

State cục bộ không bắt buộc phải nằm trong component. Khi nhiều view dùng chung dữ liệu hoặc workflow có nhiều bước, một facade/NgRx Store có thể giúp khôi phục giữa các component.

### Mô hình owner

~~~mermaid
flowchart LR
    ROUTER["Router / feature shell"] --> CHILD1["Component A"]
    ROUTER --> CHILD2["Component B"]
    FEAT["Feature Store/Facade"] --> CHILD1
    FEAT --> CHILD2
    APP["Root Store"] --> FEAT
    PERSIST["URL / Browser / Backend"] --> APP
~~~

| Phạm vi | Có ích khi | Rủi ro |
| --- | --- | --- |
| Component | Một view độc lập, nên reset khi đóng | Mất state khi recreation |
| Parent/feature facade | Wizard nhiều bước, child có thể bị hủy | Cần reset khi kết thúc workflow |
| Root service/NgRx Store | State được nhiều feature dùng chung | Dễ giữ state thừa hoặc lộ dữ liệu giữa tài khoản |
| URL | Deep link/back/forward | Không phù hợp dữ liệu bí mật |
| session/local storage | Draft qua reload browser | Quota/schema/SSR/stale/privacy |
| Backend | Khôi phục theo tài khoản, đa thiết bị | Đồng bộ/version/quyền truy cập/network |

Với NgRx, selector hoặc `Store.selectSignal` phù hợp để đọc state hiện tại; action/reducer ghi state theo quy tắc. **Đừng dùng effect sao chép toàn bộ store state vào component writable Signal chỉ để “giữ cho khỏi mất”.** Component mới có thể đọc trực tiếp state hiện hành từ Store.

### Reset là một sự kiện nghiệp vụ

Nếu người dùng **kết thúc wizard**, **đăng xuất**, **đổi tenant** hoặc **hủy bản nháp**, cần dispatch một hành động rõ, ví dụ `wizardCancelled`, `userLoggedOut` hoặc `draftDiscarded`. Reducer/facade nên đưa phần state tương ứng về mặc định theo action đó, thay vì dựa vào việc component nào vô tình `ngOnDestroy` trước.

Nếu một tab mất kết nối khi đang lưu, backend mới là nguồn sự thật cho việc lệnh ghi đã commit. Không dựa vào `isSubmitting` cũ từ storage để tự phát lại lệnh có side effect không idempotent.

## 17. Reset state đồng thời dọn tài nguyên

Một lần destroy làm Angular dọn những subscription/timer **gắn đúng lifecycle**, nhưng không tự dọn mọi tài nguyên do developer tạo ra.

| Tài nguyên | Cách quản lý thường phù hợp |
| --- | --- |
| Đọc Signal trong template | Angular theo dõi view và dọn khi view bị hủy |
| `computed` trong component | Chỉ sống theo tham chiếu/owner của component |
| `effect` tạo trong component | Dọn theo component; có thể đăng ký `onCleanup` cho tài nguyên |
| Observable cho template | `AsyncPipe` |
| Observable chuyển thành Signal | `toSignal` một lần trong injection context phù hợp |
| Subscription tạo thủ công | `takeUntilDestroyed(DestroyRef)` hoặc quản lý teardown tương đương |
| HTTP theo ID | `switchMap`/Resource abort; kiểm tra quyền ghi với nguồn không abort |
| Timer `setInterval` tự tạo | `clearInterval` trong cleanup |
| State trong root service | Không tự reset vì child bị hủy; cần sự kiện reset rõ ràng |

Ví dụ effect có cleanup:

~~~typescript
import { Component, effect, signal } from '@angular/core';

@Component({
  selector: 'app-draft-reminder',
  standalone: true,
  template: `<p>Đang bật nhắc nhở: {{ enabled() }}</p>`
})
export class DraftReminderComponent {
  readonly enabled = signal(true);
  readonly draftText = signal('');

  private readonly reminder = effect(onCleanup => {
    if (!this.enabled()) return;
    const textAtScheduleTime = this.draftText();

    const timerId = setTimeout(() => {
      console.log('Bản nháp cần xem lại:', textAtScheduleTime);
    }, 1000);

    onCleanup(() => clearTimeout(timerId));
  });
}
~~~

Khi `draftText` thay đổi, effect có thể chạy lại; callback cleanup dọn timer của lượt trước. Khi component bị hủy, owner dọn effect và timer. **Cleanup tài nguyên không đồng nghĩa reset state ở service root**, vì state đó có owner khác.

## 18. Các lỗi thiết kế thường gặp

| Giả định sai | Hậu quả | Cách xử lý |
| --- | --- | --- |
| “Mỗi change detection tạo component mới.” | Reset state ở sai chỗ | Phân biệt render với lifecycle |
| “OnPush giữ state sau khi destroy.” | State biến mất khi instance mới được tạo | Chọn owner sống lâu hơn |
| “`@if` chỉ ẩn component.” | Child bị hủy, mất state nội bộ | Dùng parent/feature state nếu muốn giữ |
| “CSS `[hidden]` sẽ reset state.” | Component vẫn sống, giá trị giữ nguyên | Reset chủ động hoặc thật sự destroy |
| “`ngOnInit` chạy mỗi khi `:id` đổi.” | State của ID cũ bị giữ | Theo dõi `paramMap`/`input` phản ứng |
| “Chuyển route luôn destroy component.” | Bỏ sót route reuse | Test reuse strategy và trường hợp đổi param |
| Dùng `track $index` cho item có state riêng | State đi theo vị trí khi reorder | `track item.id` ổn định |
| Giữ cả query writable và URL mà không có quy tắc | Hai nguồn sự thật và vòng cập nhật | Chọn owner, quy định đồng bộ |
| Khôi phục storage sau khi autosave mặc định | Ghi đè bản nháp cũ bằng chuỗi trống | Cổng `ready`, restore trước write |
| Gọi `window.localStorage` ngay khi SSR | Runtime server không có window | Adapter kiểm tra platform/afterNextRender |
| Dùng `urlQuery || savedQuery` | URL `q=''` bị thay bằng bản nháp | Dùng kiểm tra `null` tường minh |
| Không version hóa dữ liệu browser | Đọc sai schema sau deploy | Validate schema/TTL và migration |
| Giữ `isLoading=true` qua refresh | UI kẹt spinner dù request cũ đã mất | Khôi phục intent, tạo request mới |
| Ghi bản nháp server về form sau khi user đã nhập | Ghi đè dữ liệu mới bằng response cũ | Dirty check/version/ID guard |
| Root service giữ state của user trước | Rò nội dung qua account/tenant | Key phân vùng và reset khi đổi ngữ cảnh |
| Cho rằng unsubscribe dừng server mutation | Server vẫn có thể xử lý | Idempotency/commit status ở backend |
| `FormControl.reset()` luôn trả về `''` | Control nullable có thể thành null | Khai báo nonNullable/default đúng |
| Dùng effect để sao chép mọi computed | State trùng lặp và loop | Dùng `computed`/`linkedSignal` |
| Chỉ test DOM cuối cùng | Không biết component mới hay cũ | Assert identity, state và teardown |

## 19. Quy trình thiết kế khôi phục/reset state

Khi một màn hình phải hoạt động đúng qua navigation, recreate hoặc reload:

1. **Liệt kê state:** query, tab, form, selection, draft, loading, request ID, dữ liệu server.
2. **Xác định sự kiện kết thúc:** đóng child `@if`, đóng dialog, rời route, đổi ID, logout hay reload trình duyệt.
3. **Chọn chính sách từng trường:** reset, giữ trong feature, URL, browser draft hoặc backend.
4. **Đặt owner chính xác:** component, shell, route/provider, root service hoặc Store; nêu rõ reset trigger.
5. **Định nghĩa khóa ngữ cảnh:** course ID, user, tenant, query; không trộn dữ liệu giữa các identity.
6. **Ưu tiên nguồn restore:** URL explicit, draft hợp lệ, mặc định; phân biệt null và chuỗi rỗng.
7. **Kiểm soát thứ tự khởi tạo:** restore xong mới autosave; bảo vệ SSR/hydration.
8. **Lập lại công việc async:** khôi phục tham số, gửi request mới; không khôi phục cờ loading không có request.
9. **Chặn kết quả cũ:** `switchMap`/Resource abort, requestId và guard khi có side effect ngoài luồng.
10. **Kiểm thử các vòng đời:** render lại, destroy/recreate, reuse param mới, reload storage, lỗi và cleanup.

## 20. Bài tập: quay lại trang danh sách khóa học không mất bộ lọc

**Bối cảnh:** ứng dụng học tập Angular có hai route:

~~~text
/courses?q=rxjs&page=2
/courses/101
~~~

Người dùng đang ở trang danh sách, gõ từ khóa `rxjs`, chọn trang 2, mở khóa 101, rồi quay lại danh sách bằng Back. Một ô ghi chú nháp trong màn hình chi tiết chưa được lưu. Hệ thống yêu cầu:

- **Bộ lọc danh sách:** khi quay lại bằng Back hoặc reload browser, đọc lại từ URL, không dựa vào việc list component có còn sống không.
- **Popup trợ giúp:** luôn đóng khi tạo lại component, không cần persistence.
- **Bản nháp ghi chú:** giữ qua destroy/recreate của màn hình chi tiết trong cùng tab; tự loại bản quá 24 giờ.
- **Trạng thái HTTP:** tải mới khi khôi phục ID; không copy `loading/error` cũ.
- **Đổi ID từ 101 sang 202 trên cùng route:** không được phát kết quả 101 sau khi người dùng chọn 202.
- **Đăng xuất:** không hiển thị bản nháp của tài khoản trước cho tài khoản sau.

### Nhiệm vụ

1. Lập bảng owner và reset/restore policy cho `query`, `page`, `helpOpen`, `draftText`, `selectedId` và `isLoading`.
2. Giải thích khác biệt giữa đóng child bằng `@if` và chỉ đổi `[hidden]`.
3. Viết parser query params chấp nhận trang nguyên dương và fallback về 1 khi dữ liệu URL sai.
4. Sử dụng `toSignal(route.queryParamMap)` hoặc `AsyncPipe` để đáp ứng thay đổi query params khi Router reuse component.
5. Tạo storage adapter không truy cập `window` trên SSR; validate `version` và `savedAtMs`.
6. Bảo đảm restore draft hoàn tất trước khi autosave ghi giá trị mặc định.
7. Dùng `switchMap` hoặc Resource để hủy request 101 khi ID chuyển sang 202.
8. Viết test TestBed cho việc destroy/recreate child và cho route param đổi mà instance không đổi.
9. Kiểm tra sau khi logout, key/Store của tài khoản cũ bị vô hiệu hóa theo chính sách.

### Gợi ý tự đối chiếu

| Giá trị | Nguồn/owner gợi ý | Khi tạo lại |
| --- | --- | --- |
| `query`, `page` | URL query params | Parse lại, theo dõi thay đổi URL |
| `helpOpen` | `signal(false)` trong component | Reset false |
| `draftText` | sessionStorage hoặc draft server phân vùng đúng ngữ cảnh | Khôi phục bản hợp lệ, không ghi sớm |
| `selectedId` | Route param `:id` | Đọc ID hiện hành, không giữ ID cũ |
| `isLoading` | Trạng thái từ request hiện hành | Tính theo request mới, không restore boolean |
| `lastGoodData` | Cache có key + freshness riêng nếu cần | Chỉ dùng khi đúng user/tenant và chưa hết hiệu lực |

Một trường hợp để tự kiểm tra thứ tự nguồn:

~~~typescript
// URL explicit có q='' nên giữ rỗng, không lấy draft cũ:
expect(chooseInitialQuery({
  urlQuery: '',
  savedQuery: 'RxJS',
  defaultQuery: 'Angular'
})).toBe('');

// URL không có q, dùng bản nháp nếu có:
expect(chooseInitialQuery({
  urlQuery: null,
  savedQuery: 'RxJS',
  defaultQuery: 'Angular'
})).toBe('RxJS');
~~~

Hai test trên chỉ minh họa Jasmine dùng hàm `chooseInitialQuery` đã định nghĩa ở mục 12. Viết thêm trường hợp storage hỏng JSON và dữ liệu quá 24 giờ phải về mặc định. Đối với form có dữ liệu nhạy cảm, cân nhắc backend draft thay vì browser storage.

## Tổng kết

**State có tồn tại sau khi component được tạo lại hay không phụ thuộc owner, không phụ thuộc bản thân Signal.** State thuần cục bộ trong component mới thường trở về mặc định; state ở cha/feature service có thể sống qua việc hủy child; URL giúp khôi phục bộ lọc qua Back/Forward và reload; browser/server draft giúp giữ nội dung chưa lưu khi có chính sách phân vùng, schema và thời hạn. Đồng thời, Router có thể reuse một instance khi tham số đổi, nên nhiều tình huống cần **reset theo identity mới** chứ không chờ `ngOnInit` chạy lại. Thiết kế đúng phải **khôi phục trước khi tự ghi, không tái sử dụng trạng thái request cũ, chặn response sai phiên và dọn subscription/timer theo vòng đời**, rồi kiểm thử rõ cả reset lẫn restore.
