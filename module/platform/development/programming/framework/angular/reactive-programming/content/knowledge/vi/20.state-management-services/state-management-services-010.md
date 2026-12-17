# Đánh giá giới hạn của service tự quản lý trước khi dùng thư viện store

> **Chương:** Dịch vụ trạng thái  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Một Angular service lưu trạng thái bằng `signal`, `BehaviorSubject` hoặc các thuộc tính thông thường thường là lựa chọn hợp lý cho feature nhỏ: ít mã, dễ hiểu, không cần nhiều khái niệm bổ sung. Tuy nhiên, service lớn dần có thể chứa hàng loạt writable Signal, HTTP request, cache, quyền truy cập, logic retry, optimistic update và thao tác từ nhiều màn hình. Lúc này, **service vẫn hoạt động** không có nghĩa mô hình quản lý state còn đủ dễ kiểm soát.

Ngược lại, chọn NgRx Store hoặc một thư viện store từ ngày đầu chỉ vì “ứng dụng sau này sẽ lớn” có thể khiến một tính năng đơn giản phải gánh nhiều lớp action, reducer, selector và cấu hình mà chưa mang lại lợi ích tương ứng.

Vì vậy câu hỏi đúng không phải:

> “Angular service có tốt hơn thư viện store không?”

mà là:

> **“State này thuộc phạm vi nào, có bao nhiêu bên cùng thay đổi nó, những bất biến và luồng bất đồng bộ nào phải bảo đảm, và hiện tại ta có quan sát, kiểm thử, khôi phục trạng thái đủ tin cậy không?”**

Bài học hướng đến một **quy trình đánh giá có thể áp dụng trong code review/thiết kế feature**: bắt đầu từ service tự quản lý khi đủ, nhận ra giới hạn có bằng chứng, và chỉ nâng cấp độ phức tạp khi lợi ích vượt chi phí.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích trách nhiệm của một state service tự quản lý và phân biệt nó với API service, component state và store.
2. Thiết kế một service dùng Angular Signals với writable state riêng tư, giá trị dẫn xuất `computed` và command có tên.
3. Phát hiện rủi ro về **scope, bất biến state, concurrency, cache, lifecycle, debugging và test** trước khi chúng trở thành lỗi production.
4. Phân biệt **khó khăn có thể sửa trong một service** với **nhu cầu thực sự của thư viện store**.
5. So sánh service Signals/RxJS, NgRx Store và các lựa chọn store theo feature dựa trên tiêu chí rõ ràng, không theo trào lưu.
6. Lập kế hoạch di chuyển tăng dần, giữ API cho component, thiết kế action/result và kiểm thử khi thay state owner.
7. Đánh giá ba ca sử dụng với dữ kiện cụ thể và trình bày lý do giữ nguyên, cải tiến hoặc áp dụng thư viện.

## 1. Thế nào là service tự quản lý trạng thái?

Trong bài này, **state service tự quản lý** là một Angular injectable service tự quyết định:

- Giá trị state được lưu ở đâu (`signal`, `BehaviorSubject`, object bất biến...).
- Ai được đọc và thay đổi state.
- Khi nào gọi API và xử lý response.
- Các quy tắc chuyển trạng thái như `idle → loading → success/error`.
- Khi nào state được reset, dữ liệu cache hết hạn hoặc subscription bị dọn.

Ví dụ:

~~~ts
import { Injectable, computed, signal } from '@angular/core';

type Tab = 'overview' | 'details' | 'history';

@Injectable()
export class DetailsPanelState {
  private readonly _activeTab = signal<Tab>('overview');
  private readonly _expanded = signal(false);

  readonly activeTab = this._activeTab.asReadonly();
  readonly expanded = this._expanded.asReadonly();
  readonly isDetailsVisible = computed(
    () => this._expanded() && this._activeTab() === 'details'
  );

  selectTab(tab: Tab): void {
    this._activeTab.set(tab);
  }

  setExpanded(expanded: boolean): void {
    this._expanded.set(expanded);
  }

  reset(): void {
    this._activeTab.set('overview');
    this._expanded.set(false);
  }
}
~~~

Đây là một thiết kế **tốt cho state cục bộ nhỏ**:

- Hai writable Signal là private.
- Component không trực tiếp `set/update` ở mọi nơi.
- `computed` dẫn xuất giá trị hiển thị theo dependency.
- Các command có tên như `selectTab` và `reset` cho thấy ý định.
- Không tạo HTTP, subscription hoặc thư viện store chỉ để đổi tab.

### 1.1. Service state khác API service

~~~ts
@Injectable({ providedIn: 'root' })
export class ProductsApi {
  private readonly http = inject(HttpClient);

  list(query: string): Observable<Product[]> {
    return this.http.get<Product[]>('/api/products', {
      params: { q: query }
    });
  }
}
~~~

`ProductsApi` chỉ giao tiếp server, **không phải chủ sở hữu trạng thái màn hình**. Service state hoặc store sử dụng API để tạo các giá trị như `loading`, danh sách, lỗi và bộ lọc. Nếu API service cũng âm thầm cache/đổi selection/cập nhật cờ loading của từng page, các tầng bị trộn và khó đánh giá lifecycle.

### 1.2. Sơ đồ chủ sở hữu state

~~~mermaid
flowchart LR
    UI["Template: hiển thị + ý định"] --> CMP["Component"]
    CMP --> S["State service: state + commands"]
    S --> API["API service: HTTP"]
    API --> S
    S --> VM["computed / ViewModel"]
    VM --> UI
~~~

Điểm khác biệt của thư viện store không phải ở chỗ service “không thể lưu state”. Cả hai đều có thể quản lý state. Thư viện thường cung cấp **quy ước và công cụ có hệ thống** cho những vấn đề như thao tác, reducers/updaters, selectors, effects, kết hợp nhiều feature và quan sát biến đổi. Lợi ích thực tế tùy thư viện, kiến trúc dự án và cách team dùng nó; **không mặc định mọi thư viện có đầy đủ mọi chức năng**.

## 2. Bắt đầu đơn giản: một service Signals sở hữu state cục bộ đúng cách

Xét trang danh sách ghi chú đã tải sẵn, có bộ lọc và lựa chọn. Nghiệp vụ:

- Chọn `all/active` chỉ lọc ở client.
- Chọn một ghi chú theo ID.
- Chỉ ID có trong dữ liệu hiện tại mới được chọn.
- Khi tập ghi chú thay đổi và ID đã chọn không còn tồn tại, lựa chọn được đặt lại.
- Component chỉ đọc ViewModel; không mutate array state.

### 2.1. Hàm thuần cho quy tắc chuyển state

~~~ts
interface Note {
  id: string;
  title: string;
  active: boolean;
}

type NoteFilter = 'all' | 'active';

interface NotesState {
  notes: readonly Note[];
  filter: NoteFilter;
  selectedId: string | null;
}

type NotesCommand =
  | { type: 'filterChanged'; filter: NoteFilter }
  | { type: 'noteSelected'; id: string }
  | { type: 'notesReplaced'; notes: readonly Note[] };

function reduceNotesState(
  state: NotesState,
  command: NotesCommand
): NotesState {
  switch (command.type) {
    case 'filterChanged':
      return { ...state, filter: command.filter };

    case 'noteSelected':
      return state.notes.some(note => note.id === command.id)
        ? { ...state, selectedId: command.id }
        : state;

    case 'notesReplaced': {
      const stillExists = state.selectedId !== null &&
        command.notes.some(note => note.id === state.selectedId);
      return {
        ...state,
        notes: [...command.notes],
        selectedId: stillExists ? state.selectedId : null
      };
    }
  }
}
~~~

Một service tự quản lý **có thể dùng tư duy reducer** mà không cần NgRx. Việc tách phép chuyển trạng thái thành hàm thuần giúp kiểm thử bất biến ngay từ giai đoạn nhỏ, đồng thời tạo đường chuyển đổi tốt nếu sau này dùng store.

### 2.2. Service giữ một nguồn sự thật

~~~ts
import { Injectable, computed, signal } from '@angular/core';

@Injectable()
export class NotesPageState {
  private readonly _state = signal<NotesState>({
    notes: [],
    filter: 'all',
    selectedId: null
  });

  readonly state = this._state.asReadonly();

  readonly vm = computed(() => {
    const state = this._state();
    const visibleNotes = state.notes.filter(note =>
      state.filter === 'all' || note.active
    );

    return {
      visibleNotes,
      count: visibleNotes.length,
      selectedId: state.selectedId,
      filter: state.filter
    };
  });

  changeFilter(filter: NoteFilter): void {
    this.apply({ type: 'filterChanged', filter });
  }

  selectNote(id: string): void {
    this.apply({ type: 'noteSelected', id });
  }

  replaceNotes(notes: readonly Note[]): void {
    this.apply({ type: 'notesReplaced', notes });
  }

  reset(): void {
    this._state.set({
      notes: [],
      filter: 'all',
      selectedId: null
    });
  }

  private apply(command: NotesCommand): void {
    this._state.update(current =>
      reduceNotesState(current, command)
    );
  }
}
~~~

State service có **một writable state riêng tư**, command có tên và `computed`. Không có thao tác bất đồng bộ nào; áp dụng thư viện store ngay lúc này có thể làm tăng cấu hình mà không cải thiện quyết định nghiệp vụ rõ rệt.

### 2.3. Component và template không cần biết cách lưu state

~~~ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';

@Component({
  selector: 'app-notes-page',
  standalone: true,
  providers: [NotesPageState],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button type="button"
            (click)="changeFilter('all')">Tất cả</button>
    <button type="button"
            (click)="changeFilter('active')">Đang hoạt động</button>

    @let view = state.vm();
    <p>{{ view.count }} ghi chú.</p>
    @for (note of view.visibleNotes; track note.id) {
      <button type="button"
              [attr.aria-pressed]="note.id === view.selectedId"
              (click)="selectNote(note.id)">
        {{ note.title }}
      </button>
    } @empty {
      <p>Không có ghi chú phù hợp.</p>
    }
  `
})
export class NotesPageComponent {
  readonly state = inject(NotesPageState);

  changeFilter(filter: NoteFilter): void {
    this.state.changeFilter(filter);
  }

  selectNote(id: string): void {
    this.state.selectNote(id);
  }
}
~~~

Việc cung cấp `NotesPageState` trong `providers` của component tạo **một instance mới cho mỗi instance component**. Nếu trang bị phá hủy rồi tạo lại, state được khởi tạo lại theo scope. Đây có thể là điều mong muốn cho lựa chọn/filter chỉ thuộc trang này.

### 2.4. Vì sao đây chưa phải một “store tự chế” đáng lo?

Những dấu hiệu cho thấy mô hình hiện còn dễ quản lý:

1. **Một owner**: một page sở hữu và sử dụng state.
2. **Ít trạng thái bất biến**: chọn ID hợp lệ, filter cục bộ.
3. **Chuyển trạng thái đồng bộ, thuần**: không có HTTP race.
4. **Không cần lưu/cache xuyên route**: đóng page có thể bỏ state.
5. **Có test rẻ**: `reduceNotesState` được test mà không cần Angular.

Không có ngưỡng “ba Signal là đơn giản, bốn Signal phải dùng NgRx”. Độ phức tạp nằm ở **quan hệ giữa các field và các đường đi thay đổi state**, không phải số lượng property đơn lẻ.

## 3. Giới hạn đầu tiên: scope của service có thể sai ngay cả khi code ngắn

Một state service có thể chỉ dài 20 dòng nhưng vẫn sai kiến trúc nếu được cung cấp ở nơi quá rộng.

| Provider scope | Thời gian sống thường gặp | Phù hợp khi |
| --- | --- | --- |
| `providers` ở component | Theo instance component/injector tương ứng | State form, tab, selection cục bộ |
| Provider ở route | Theo route injector và vòng đời do Router quản lý | Nhiều component trong cùng route dùng feature state |
| Feature-level provider | Theo feature/injector sở hữu | Một nhóm màn hình chia sẻ state có kiểm soát |
| `providedIn: 'root'` | Thường sống theo application root injector | State dùng chung toàn app và có chính sách reset/invalidation |

**Lưu ý:** vòng đời route provider cần hiểu theo cách Router tạo/hủy injector, route reuse/cấu hình thực tế. Không mặc định đổi một query parameter sẽ hủy service hay mọi lần rời URL đều tạo instance mới.

### 3.1. Rò state giữa các route hoặc phiên tài khoản

~~~ts
@Injectable({ providedIn: 'root' })
export class SelectedCustomerService {
  readonly selectedCustomerId = signal<string | null>(null);
}
~~~

Nếu customer được chọn chỉ có nghĩa trong một màn hình, root scope có thể giữ ID khi người dùng sang trang khác; khi quay lại, UI hiển thị selection cũ mà dữ liệu mới không chứa ID đó.

Rủi ro cao hơn khi dữ liệu phụ thuộc **user/tenant/quyền**:

- Người dùng A đăng xuất, người dùng B đăng nhập cùng SPA session.
- Service root vẫn giữ kết quả GET có dữ liệu riêng của A.
- Component của B đọc state cached trước khi có request mới.

**Không để state của phiên cũ xuất hiện trong phiên mới.** Cần khóa dữ liệu theo auth context và reset/invalidate state trước khi expose cho ngữ cảnh mới. Scope root **không tự** cung cấp isolation.

### 3.2. Giải pháp đôi khi chỉ là đổi provider, chưa cần thư viện

Nếu vấn đề duy nhất là selection tồn tại quá lâu, hãy đặt provider tại component/feature phù hợp hoặc thêm một command reset có lifecycle rõ. Thư viện store cũng phải quản lý scope và reset; chuyển sang NgRx nhưng giữ state riêng tư của user A qua logout vẫn là lỗi.

### 3.3. Scope là tiêu chí ra quyết định trước khi đếm state

Hãy hỏi:

- Ai là **chủ sở hữu logic** và ai chỉ là consumer?
- Có bao nhiêu component/route cùng đọc, bao nhiêu nơi cùng ghi?
- State có được phép sống khi component/route đóng không?
- Khi account/tenant/feature flag đổi, state nào phải bị vô hiệu hóa?
- Dữ liệu có thể xuất hiện trước khi xác thực hoàn tất không?

Nếu toàn bộ state chỉ sống trong một feature injector và không có nhu cầu giám sát liên feature, một service cục bộ có thể tiếp tục phù hợp dù nó quản lý khá nhiều field.

## 4. Giới hạn thứ hai: nhiều nơi ghi state làm mất bất biến và nguồn sự thật

Một state service thường bắt đầu với:

~~~ts
@Injectable({ providedIn: 'root' })
class CartService {
  readonly items = signal<CartItem[]>([]);
  readonly total = signal(0);
  readonly isEmpty = signal(true);
}
~~~

Nếu mọi component đều được phép gọi `items.set(...)`, `total.set(...)` và `isEmpty.set(...)`, sẽ có những thời điểm:

- Mảng có sản phẩm nhưng `isEmpty === true`.
- Tổng tiền phản ánh mảng cũ.
- Component A thay đổi quantity, component B thay items mà không cập nhật total.
- Hai update chạy gần nhau và một kết quả bất đồng bộ ghi đè dữ liệu mới hơn.

Vấn đề không phải Angular Signals thiếu khả năng lưu dữ liệu; **quy tắc chuyển trạng thái bị phân tán**.

### 4.1. Tránh ba bản sao của cùng một sự thật

~~~ts
interface CartItem {
  productId: string;
  unitPrice: number;
  quantity: number;
}

@Injectable()
class CartState {
  private readonly _items = signal<readonly CartItem[]>([]);
  readonly items = this._items.asReadonly();

  readonly isEmpty = computed(() => this._items().length === 0);

  readonly subtotal = computed(() =>
    this._items().reduce(
      (total, item) => total + item.unitPrice * item.quantity,
      0
    )
  );

  setQuantity(productId: string, quantity: number): void {
    if (!Number.isInteger(quantity) || quantity < 1) return;
    this._items.update(items => items.map(item =>
      item.productId === productId
        ? { ...item, quantity }
        : item
    ));
  }
}
~~~

Giờ `isEmpty` và `subtotal` là **giá trị dẫn xuất**; không có lệnh cập nhật riêng làm chúng lệch so với `items`.

**Lưu ý về tiền:** phép tính ở đây minh họa state dependencies, chưa giải quyết thuế, khuyến mãi và độ chính xác số thập phân. Với tiền thật, cần biểu diễn đơn vị nhỏ nhất dưới dạng số nguyên hoặc kiểu số thập phân đúng quy định.

### 4.2. `asReadonly()` giúp kiểm soát API, không làm object bất biến sâu

~~~ts
const privateCart = signal({
  items: [{ productId: 'A', quantity: 1 }]
});

const exposed = privateCart.asReadonly();

// Anti-pattern: dù Signal chỉ đọc, object bên trong vẫn có thể bị mutate
// nếu trả trực tiếp một reference mutable.
exposed().items[0].quantity = 99;
~~~

`asReadonly` ngăn consumer gọi `set/update` qua API của Signal đó, **không deep-freeze giá trị tham chiếu**. Service phải giữ hợp đồng dữ liệu bất biến, sao chép khi cần và không trả reference cho mutation ngoài ý muốn.

Một cách khác là dùng các kiểu `readonly`, hàm thuần và quy tắc code review, nhưng kiểu TypeScript không tự khóa object ở runtime. Store library cũng không chữa được mutation nếu code không tuân thủ hợp đồng.

### 4.3. Khi nào một service cần command/event rõ ràng hơn?

Nếu hệ thống có nhiều đường đi như:

~~~text
Component A  ----\
Component B  -----+--> mutable state fields
Interceptor  -----+
Effect khác  -----/
~~~

và mỗi nơi cập nhật theo quy tắc riêng, hãy cân nhắc:

1. Thu các cập nhật vào **methods có tên** như `addItem`, `setQuantity`, `applyServerSnapshot`.
2. Viết hàm pure reducer để gom bất biến và test.
3. Nếu team cần quan sát chuỗi ý định/kết quả trên toàn ứng dụng, cân nhắc action/reducer/effect có công cụ quan sát của thư viện store.

Thư viện trở nên hữu ích khi **quy mô phối hợp** và chi phí điều tra lỗi vượt khả năng theo dõi của những method thủ công — không phải ngay khi thấy một service có `computed` dài.

### 4.4. Dấu hiệu quyết định đã vượt mức “một service nhỏ”

| Dấu hiệu | Mức rủi ro |
| --- | --- |
| Một component có vài local toggles | Thường thấp |
| Nhiều component đọc cùng state nhưng chỉ một owner ghi | Có thể vẫn quản lý tốt |
| Mọi component được quyền ghi public writable Signal | Dễ vi phạm bất biến |
| Có nhiều bản sao thông tin dẫn xuất được cập nhật thủ công | Dễ lệch trạng thái |
| Một lệnh cần thay đồng thời nhiều entity | Cần chuyển đổi có tính nguyên tử về ngữ nghĩa |
| Một response cũ có thể ghi vào state của thao tác mới | Cần correlation/version/concurrency policy |
| Team thường không tái tạo được nguyên nhân một trạng thái | Nhu cầu quan sát và audit rõ ràng |

## 5. Giới hạn thứ ba: concurrency và lifecycle khi service nhận HTTP

State service cục bộ bắt đầu phức tạp khi vừa sở hữu state vừa phải điều phối request bất đồng bộ.

### 5.1. Anti-pattern: mỗi method gọi HTTP lại `subscribe` độc lập

~~~ts
@Injectable()
class SearchStateBroken {
  private readonly api = inject(ProductsApi);
  readonly results = signal<Product[]>([]);
  readonly loading = signal(false);

  search(query: string): void {
    this.loading.set(true);
    this.api.list(query).subscribe(items => {
      this.results.set(items);
      this.loading.set(false);
    });
  }
}
~~~

Nếu người dùng tìm `A` rồi `B`:

- B có thể hoàn tất trước A.
- A đến muộn ghi đè kết quả B.
- Một request lỗi có thể để `loading` treo mãi.
- Cứ gọi `search` là tạo một subscription mới; chưa có teardown theo service owner.
- Khi service sống root lâu hơn component, request hoặc state cũ có thể tồn tại sau điều hướng.

### 5.2. Viết một pipeline command có chủ sở hữu rõ

Ví dụ sau thực hiện **latest-query-wins**, phù hợp GET tìm kiếm. Service được provide tại feature/component chứ không nhất thiết tại root.

~~~ts
import {
  computed,
  DestroyRef,
  inject,
  Injectable,
  signal
} from '@angular/core';
import {
  takeUntilDestroyed
} from '@angular/core/rxjs-interop';
import {
  catchError,
  map,
  of,
  startWith,
  Subject,
  switchMap
} from 'rxjs';

interface Product {
  id: string;
  name: string;
}

type RemoteProducts =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; data: Product[] }
  | { kind: 'error'; query: string; message: string };

@Injectable()
export class ProductSearchState {
  private readonly api = inject(ProductsApi);
  private readonly destroyRef = inject(DestroyRef);
  private readonly requests$ = new Subject<string>();
  private readonly _remote = signal<RemoteProducts>({ kind: 'idle' });

  readonly remote = this._remote.asReadonly();
  readonly vm = computed(() => {
    const remote = this._remote();
    return remote.kind === 'success'
      ? { ...remote, count: remote.data.length }
      : remote;
  });

  constructor() {
    this.requests$.pipe(
      switchMap(query => {
        if (query.length === 0) {
          return of<RemoteProducts>({ kind: 'idle' });
        }

        return this.api.list(query).pipe(
          map((data): RemoteProducts => ({
            kind: 'success',
            query,
            data
          })),
          startWith({ kind: 'loading', query } as RemoteProducts),
          catchError(() => of<RemoteProducts>({
            kind: 'error',
            query,
            message: 'Không thể tìm sản phẩm.'
          }))
        );
      }),
      // Sau switchMap: destroy hủy cả outer và inner đang hoạt động.
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(remote => this._remote.set(remote));
  }

  search(query: string): void {
    this.requests$.next(query.trim());
  }
}
~~~

Trong ví dụ, subscription thủ công nằm trong **chính service sở hữu state và lifecycle**, không rải ở từng component. `takeUntilDestroyed` được đặt sau flattening để khi owner bị destroy, inner HTTP đang hoạt động cũng bị unsubscribe.

**Vì sao không gọi `subscribe()` trong `search()`?** `search()` chỉ phát command. Một pipeline được dựng một lần quyết định hủy, lỗi và state. Đó là cách service tự quản lý **có thể được thiết kế tốt** mà không cần thư viện store.

### 5.3. Một cách dùng ở component

~~~ts
import {
  ChangeDetectionStrategy,
  Component,
  inject
} from '@angular/core';

@Component({
  selector: 'app-product-search',
  standalone: true,
  providers: [ProductSearchState],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="product-query">Từ khóa</label>
    <input id="product-query"
           type="search"
           #keyword
           (input)="search(keyword.value)" />

    @let view = state.vm();
    @switch (view.kind) {
      @case ('idle') {
        <p>Nhập từ khóa để tìm.</p>
      }
      @case ('loading') {
        <p role="status">Đang tìm: {{ view.query }}</p>
      }
      @case ('error') {
        <p role="alert">{{ view.message }}</p>
      }
      @case ('success') {
        <p>Có {{ view.count }} sản phẩm.</p>
        @for (product of view.data; track product.id) {
          <p>{{ product.name }}</p>
        } @empty {
          <p>Không có kết quả phù hợp.</p>
        }
      }
    }
  `
})
export class ProductSearchPage {
  readonly state = inject(ProductSearchState);

  search(value: string): void {
    this.state.search(value);
  }
}
~~~

Template chỉ biểu diễn state và phát command. Với input đánh từng ký tự, pipeline trên tạo request cho **mỗi query khác nhau** và hủy request cũ ngay khi command mới tới; hoạt động chính xác về **kết quả mới nhất**, nhưng có thể tốn HTTP khi gõ nhanh. Khi nghiệp vụ cần giảm tải, thêm `debounceTime`/`distinctUntilChanged` và kiểm tra rõ thời điểm hủy.

### 5.4. Hủy request cũ không làm mất side effect server

`switchMap` là lựa chọn phù hợp cho GET tìm kiếm vì kết quả query cũ không còn cần hiển thị. Nhưng nó **không bảo đảm server dừng xử lý request đã nhận**. Không dùng `switchMap` để “hủy giao dịch đã ghi” rồi giả định PUT/POST trước chưa thành công.

Với command ghi:

- `concatMap` có thể xếp hàng các thay đổi phải lưu đúng thứ tự.
- `exhaustMap` có thể bỏ click submit trùng trong một scope.
- `mergeMap` có thể xử lý tác vụ độc lập song song có giới hạn.
- Mỗi policy phải xác định **scope theo entity**, không áp dụng operator toàn cục rồi làm mất command của entity khác.

Các giới hạn này tồn tại **dù dùng service tự quản lý hay NgRx Effect**. Thư viện giúp cấu trúc và quan sát, không tự chọn concurrency đúng nghiệp vụ.

### 5.5. Service root và `DestroyRef`: cleanup có đủ không?

~~~ts
@Injectable({ providedIn: 'root' })
export class AppWideLiveState {
  private readonly destroyRef = inject(DestroyRef);
  // ...
}
~~~

`takeUntilDestroyed(this.destroyRef)` dọn khi **DestroyRef của service owner bị destroy**. Với root service, thời điểm đó thường là lúc application injector bị destroy, **không phải** lúc một page rời màn hình. Nếu request/stream chỉ phục vụ một page, phải chọn đúng provider scope hoặc có lệnh ngừng theo dõi khi feature không còn consumer.

Thêm `takeUntilDestroyed` vào mọi root singleton không tự giải quyết cache sống quá lâu hoặc kết nối vẫn hoạt động ngoài ý định.

### 5.6. Nếu service chỉ phát state mà component tự subscribe thì sao?

Một cách khác là service sở hữu một `Observable<ViewModel>` chia sẻ hợp lý, còn component dùng `AsyncPipe` hoặc `toSignal`. Khi đó Angular sở hữu subscription theo view/component. Nếu nhiều subscriber cùng đọc HTTP cold, phải xem xét `share()` hoặc `shareReplay` đúng scope và chính sách cache.

Không có công thức “phải subscribe trong service” hay “cấm subscribe trong service”. Tiêu chí là:

1. Có đúng **một owner** cho mỗi subscription không?
2. Ai khởi động và ai hủy?
3. Có cần nhiều consumer dùng chung nguồn không?
4. Hoàn tất/lỗi có được biểu diễn thành state đúng nghiệp vụ không?
5. Dữ liệu có được làm mới khi route/user/params đổi không?

## 6. Giới hạn thứ tư: cache, invalidation và dữ liệu server không đồng nghĩa local state

Một service root có thể lưu dữ liệu sau HTTP GET và cho nhiều component đọc; về mặt kỹ thuật đó là một cache. Nhưng để cache đúng, phải trả lời nhiều câu hỏi hơn chỉ “đã có value chưa?”.

### 6.1. Bẫy cache khi dùng cùng một Observable

~~~ts
interface Customer {
  id: string;
  name: string;
}

@Injectable({ providedIn: 'root' })
export class CustomersService {
  private readonly http = inject(HttpClient);

  readonly customers$ = this.http.get<Customer[]>('/api/customers').pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );
}
~~~

Khi HTTP thành công rồi complete, `shareReplay` thường giữ kết quả để subscriber đến muộn nhận dữ liệu cũ mà không gửi GET mới. Điều đó hữu ích cho một phiên feature ngắn, nhưng có thể sai nếu:

- Người khác vừa thêm hoặc xóa customer ở server.
- Tài khoản hoặc tenant hiện hành đã thay đổi.
- Một permission bị thu hồi.
- API cần lọc theo tham số route mà service chưa đưa vào cache key.
- Dữ liệu chỉ được phép dùng trong một thời hạn.

`shareReplay` quản lý **subscription và replay**, không tự cung cấp chính sách TTL, invalidation, quyền, persistence hay consistency. Thư viện store cũng không tự biết khi nào server data hết hiệu lực; nó chỉ có thể giúp tổ chức policy qua actions/effects/selectors và tools theo stack.

### 6.2. Local UI state và server-derived state có vòng đời khác nhau

| Loại dữ liệu | Ví dụ | Câu hỏi quan trọng |
| --- | --- | --- |
| UI cục bộ | Tab đang mở, panel expanded | Có cần giữ sau khi component đóng? |
| Draft đang nhập | Nội dung form chưa submit | Ai quyết định snapshot, dirty state và reset? |
| Dữ liệu từ server | Danh sách customer | Có stale không, khi nào refresh/invalidate? |
| Kết quả dẫn xuất | Danh sách lọc, số lượng | Có tính từ state nguồn thay vì lưu bản sao không? |
| Trạng thái request | Loading/error/retry | Phạm vi theo query, entity hay toàn feature? |
| Tác vụ ghi | Lưu tài liệu/đơn hàng | Có operation ID, version, kết quả bất định không? |

Một service có thể sở hữu cả UI state và server data nếu feature nhỏ, nhưng cần **phân biệt các loại trách nhiệm** để khi lớn lên có thể tách owner dễ dàng. Đừng lưu dữ liệu server như một mảng tùy ý rồi cho mọi component sửa trực tiếp.

### 6.3. Mẫu invalidation bằng command refresh

Thay vì cố gắng “dùng lại HTTP đã complete mãi mãi”, có thể dùng một stream refresh:

~~~ts
import {
  catchError,
  map,
  of,
  shareReplay,
  startWith,
  Subject,
  switchMap
} from 'rxjs';

@Injectable({ providedIn: 'root' })
class CustomersApi {
  private readonly http = inject(HttpClient);

  list(): Observable<Customer[]> {
    return this.http.get<Customer[]>('/api/customers');
  }
}

type LoadState<T> =
  | { kind: 'loading' }
  | { kind: 'success'; data: T }
  | { kind: 'error'; message: string };

@Injectable()
export class CustomerListFacade {
  private readonly api = inject(CustomersApi);
  private readonly refreshRequested$ = new Subject<void>();

  readonly state$ = this.refreshRequested$.pipe(
    startWith(undefined),
    switchMap(() =>
      this.api.list().pipe(
        map((data): LoadState<Customer[]> => ({
          kind: 'success',
          data
        })),
        startWith({ kind: 'loading' } as LoadState<Customer[]>),
        catchError(() => of<LoadState<Customer[]>>({
          kind: 'error',
          message: 'Không tải được khách hàng.'
        }))
      )
    ),
    shareReplay({ bufferSize: 1, refCount: true })
  );

  refresh(): void {
    this.refreshRequested$.next();
  }
}
~~~

Trong mẫu này, **source refresh được tạo một lần trong service** và nhiều consumer của cùng instance `state$` có thể chia sẻ các kết nối chồng lấp. `startWith(undefined)` kích hoạt tải đầu khi có subscription; `refresh()` kích hoạt lần tải mới **khi pipeline đang có kết nối**.

**Giới hạn cần nói rõ:** nếu `refCount` trở về 0, kết nối tới `refreshRequested$` có thể bị ngắt. Gọi `refresh()` trong lúc không có subscriber không tự lưu một yêu cầu refresh để phát lại sau; lần subscribe tiếp theo mở kết nối mới, `startWith` khởi tạo lần tải. Buffer replay cũng không phải kho dữ liệu bền vững qua mọi phiên kết nối. Nếu muốn fetch không phụ thuộc vào việc có view nào đang mở, cần owner/policy riêng.

### 6.4. Cache key là một phần của bảo mật

Không dùng mỗi ID sản phẩm/customer làm cache key nếu dữ liệu thực sự còn phụ thuộc:

- user/tenant/session;
- locale/currency;
- quyền truy cập;
- bộ lọc, phân trang và sort phía server;
- trạng thái feature flag tác động tới representation.

Ví dụ cùng ID `42` nhưng tenant khác nhau có thể trỏ đến dữ liệu khác. Cả service tự quản lý lẫn thư viện store cần đảm bảo **không replay nhầm dữ liệu giữa ngữ cảnh**. Khi đăng xuất/đổi tenant, owner phải reset/invalidate theo hợp đồng an toàn.

### 6.5. Thư viện store không phải luôn là câu trả lời cho caching server

Nếu vấn đề chủ yếu là cache server nhiều query với TTL, revalidation, pagination và invalidation, có thể cân nhắc **một data-fetching/cache solution chuyên dụng** bên cạnh state UI. NgRx Store/SignalStore thường hữu ích khi vấn đề chính là **quy tắc trạng thái và phối hợp events**; một query/cache library có thể giải quyết server-state concerns chuyên biệt hơn.

Không mặc định “cứ cần cache là phải chọn global store”. Hãy xác định trước liệu bài toán là **server state, local UI state, hay một workflow kết hợp**.

## 7. Giới hạn thứ năm: optimistic update, rollback và kết quả đến muộn

Một thao tác “thêm vào yêu thích” có thể cập nhật UI ngay, rồi gửi HTTP để đồng bộ backend. Đây là **optimistic update**. Làm đúng không chỉ cần `favoriteIds.update(...)`, mà còn phải xác định phản ứng khi:

- Request A thất bại sau khi user đã click tiếp để tạo request B.
- Hai entity được thay đổi song song.
- Server trả kết quả khác dự đoán.
- User chuyển tài khoản hoặc route trước khi request hoàn tất.
- Một response cũ ghi đè phiên bản mới.

### 7.1. Một rollback ngây thơ có thể xóa thao tác mới hơn

~~~ts
// Anti-pattern: mỗi request lưu "trạng thái trước" và rollback toàn bộ.
toggleFavorite(id: string): void {
  const before = this.favoriteIds();
  this.applyToggle(id);

  this.api.toggleFavorite(id).subscribe({
    error: () => this.favoriteIds.set(before)
  });
}
~~~

Giả sử state ban đầu là rỗng:

1. User yêu thích A; snapshot trước A = `{}`; UI = `{A}`.
2. User yêu thích B; snapshot trước B = `{A}`; UI = `{A,B}`.
3. Request A lỗi **sau** khi B đã được thêm; rollback A về snapshot rỗng làm **mất cả B**.

Đây là race giữa các operation, không phải lỗi tính toán của `Set`. Một state service cần theo dõi **entity/operation identity** nếu muốn rollback chính xác; store library có thể giúp biểu diễn state, nhưng chính sách vẫn phải được thiết kế.

### 7.2. Một hướng an toàn hơn: operation ID và version

~~~ts
interface FavoriteMutation {
  operationId: string;
  productId: string;
  desiredFavorite: boolean;
  expectedVersion: number;
}

interface FavoriteServerResult {
  productId: string;
  favorite: boolean;
  version: number;
}
~~~

Ý tưởng:

- Gắn logical operation ID cho từng ý định thay đổi.
- Mang entity ID, desired state và version mong đợi.
- Server áp dụng optimistic concurrency/idempotency theo hợp đồng.
- Khi response quay lại, chỉ cập nhật trạng thái phù hợp với **operation/version còn hiệu lực**.
- Khi lỗi transport không xác định kết quả, đặt state `unknown/unconfirmed` và đối soát trước khi tạo lệnh ghi mới.

Ví dụ không nhất thiết phải triển khai đầy đủ optimistic updates bằng tay ngay từ đầu. Nếu tính năng không cần phản hồi UI tức thời, cách **đợi server xác nhận rồi mới cập nhật** có thể đơn giản và an toàn hơn.

### 7.3. Khi optimistic update là tín hiệu cần store rõ hơn

Một thao tác optimistic đơn lẻ trên một entity chưa đủ kết luận “phải dùng NgRx”. Nhưng nếu feature có:

- nhiều optimistic mutations chồng lấp theo key;
- rollback/rebase theo version;
- undo/redo;
- offline queue hoặc resume sau reload;
- kết quả đến trễ qua WebSocket ngoài HTTP request ban đầu;
- nhiều màn hình cùng thấy trạng thái phải nhất quán;

thì **giá trị của một mô hình operation/action rõ ràng** tăng lên nhiều. Đây là tình huống nên đánh giá thư viện store hoặc một domain state machine được tổ chức tốt, thay vì bổ sung từng boolean/Subject mới vào service hiện tại.

## 8. Giới hạn thứ sáu: quan sát lịch sử thay đổi và tái hiện lỗi

Một service có thể có 12 Signal và chạy đúng trong test đơn giản, nhưng khi lỗi production xảy ra, team phải trả lời:

- **Ý định nào** đã gây thay đổi?
- State trước và sau là gì?
- HTTP response thuộc request nào?
- Vì sao một component được cập nhật nhưng component khác không?
- Có action nào bị bỏ bởi `exhaustMap` không?
- Dữ liệu cache lấy từ phiên/ngữ cảnh nào?

Nếu state được thay đổi qua nhiều methods không có event log, việc tái hiện khó khăn.

### 8.1. Một cách tăng khả năng quan sát trước khi đổi thư viện

~~~ts
type StateCommand =
  | { type: 'filterChanged'; filter: NoteFilter }
  | { type: 'noteSelected'; id: string }
  | { type: 'notesReplaced'; notes: readonly Note[] };

function logTransition(
  command: StateCommand,
  before: NotesState,
  after: NotesState
): void {
  // Chỉ ghi thông tin được phép vào log; tránh PII/token.
  diagnostics.record({
    event: command.type,
    oldCount: before.notes.length,
    newCount: after.notes.length
  });
}
~~~

Nếu service chuyển mọi mutation qua `apply(command)`, ta có thể instrument một chỗ, đặt correlation ID và thu các metadata cần thiết. Đôi khi cách làm này đủ giúp debug mà không cần thêm thư viện.

**Nhưng** nếu team phải xây công cụ record/replay, tracing, middleware, selector memoization, action devtools và đồng bộ đa-feature bằng tay, chi phí duy trì **một “store tự chế”** có thể cao hơn việc dùng một thư viện đã có conventions.

### 8.2. So sánh khả năng quan sát

| Nhu cầu | Service tự quản lý | Thư viện store có action/reducer |
| --- | --- | --- |
| Xem state hiện tại | Dễ với Signal/devtools/log có chủ đích | Thường hỗ trợ |
| Biết method nào đã gọi | Phải log/instrument rõ | Actions là một ranh giới sự kiện chuẩn |
| Tái hiện chuyển trạng thái thuần | Có thể với reducer tự viết | Có quy ước reducer/action thuận lợi |
| Phân tích chuỗi action trong toàn app | Tự ghép dữ liệu log | Có thể tận dụng DevTools/tooling tùy thư viện |
| Correlation với HTTP | Vẫn phải thiết kế operation ID | Vẫn phải thiết kế operation ID |
| Ẩn/mask dữ liệu nhạy cảm | Vẫn phải thực hiện | Vẫn phải thực hiện khi log/devtools |
| Tìm nguyên nhân state sai | Có thể khó khi nhiều write path | Thường dễ hơn nếu state transition tập trung |

Thư viện không tự bảo đảm hành vi đúng. DevTools có thể hiển thị action, nhưng nếu Effect dispatch sai action hoặc reducer có bug, ta vẫn cần test và tracing. **Khả năng quan sát là lợi ích có điều kiện, không phải phép màu.**

### 8.3. Dữ liệu nhạy cảm trong DevTools/log

Không ghi toàn bộ token, số tài khoản, thông tin cá nhân hoặc payload form nhạy cảm vào action log/console. Nếu dùng DevTools và persistence, cần cấu hình giới hạn dữ liệu/giới hạn môi trường, scrub hoặc loại trừ field phù hợp. Chuyển sang store có thể làm **dữ liệu đi qua công cụ quan sát nhiều hơn**, nên bảo mật cũng là một chi phí thiết kế.

## 9. Giới hạn thứ bảy: kiểm thử và tái sử dụng tăng theo số đường đi

Một service chứa `signal` không khó test. Vấn đề nảy sinh khi có **nhiều đường đi bất đồng bộ và nhiều source of truth**.

### 9.1. Ma trận test quyết định độ phức tạp thật

| Trục cần kiểm tra | Trường hợp dễ | Trường hợp gây áp lực |
| --- | --- | --- |
| Thay đổi state | Một command → một field | Nhiều command chồng lấp, liên quan nhiều entity |
| Trạng thái HTTP | Loading/success | Lỗi từng request, retry, cancel, timeout, unknown |
| Scope | Một component | Nhiều route và user/tenant |
| Dữ liệu server | Một GET không cache | Pagination, refresh, cache key, invalidation |
| Optimistic update | Không có | Rollback/rebase/undo nhiều operations |
| Nguyên nhân thay đổi | Dễ gọi lại một method | Nhiều Effect/event nguồn khác nhau |
| Lifecycle | Provider component | Root service, tab/route reuse, reconnect |
| Điều tra lỗi | Unit test là đủ | Cần event history và correlation |

### 9.2. Đơn vị test rẻ nhất trước khi dùng store

Hàm `reduceNotesState` là một điểm cắt tốt:

~~~ts
describe('reduceNotesState', () => {
  const initial: NotesState = {
    notes: [
      { id: 'A', title: 'A', active: true },
      { id: 'B', title: 'B', active: false }
    ],
    filter: 'all',
    selectedId: null
  };

  it('giữ chọn hợp lệ khi thay filter', () => {
    const selected = reduceNotesState(initial, {
      type: 'noteSelected',
      id: 'B'
    });
    const filtered = reduceNotesState(selected, {
      type: 'filterChanged',
      filter: 'active'
    });

    expect(filtered.filter).toBe('active');
    expect(filtered.selectedId).toBe('B');
  });

  it('xóa selection khi danh sách mới không còn ID', () => {
    const selected = reduceNotesState(initial, {
      type: 'noteSelected',
      id: 'B'
    });
    const result = reduceNotesState(selected, {
      type: 'notesReplaced',
      notes: [{ id: 'C', title: 'C', active: true }]
    });

    expect(result.selectedId).toBeNull();
    expect(result.notes.map(note => note.id)).toEqual(['C']);
  });

  it('không nhận ID không tồn tại', () => {
    const result = reduceNotesState(initial, {
      type: 'noteSelected',
      id: 'UNKNOWN'
    });

    expect(result).toBe(initial);
  });
});
~~~

Nếu vài chục test reducer/service và một số integration test có thể bao phủ các bất biến quan trọng, service vẫn có thể là lựa chọn tốt.

### 9.3. Khi test phải dựng gần cả app để kiểm tra một transition

Nếu mỗi lần kiểm tra “đổi filter” phải khởi tạo Router, fake HTTP, authentication store, hàng loạt global Subject và hai component khác nhau, có dấu hiệu các tầng đang liên kết quá chặt. Trước khi thêm thư viện store:

- Tách hàm biến đổi thuần và test trực tiếp.
- Đưa API giao tiếp server ra khỏi logic state.
- Chọn đúng provider scope.
- Dùng interface/facade để thay implementation trong test.

Nếu làm vậy rồi mà feature vẫn có quá nhiều event/transition đa-bên khó kiểm soát, việc chuẩn hóa bằng một store có thể giảm chi phí bảo trì.

## 10. Đánh giá theo tiêu chí, không theo số lượng Signal

Trước khi đưa một thư viện state-management vào dự án, hãy viết một bản đánh giá ngắn với **bằng chứng hiện có**. Không lấy số file, số Signal hay số component làm ngưỡng cứng; chúng chỉ gợi ý nơi cần nhìn kỹ.

### 10.1. Ma trận đánh giá thực tế

| Tiêu chí | Dấu hiệu service vẫn đủ | Dấu hiệu nên cân nhắc store |
| --- | --- | --- |
| **Phạm vi owner** | Một feature nhỏ, owner rõ | Nhiều feature/route cần cùng một nguồn sự thật |
| **Số đường ghi** | Ít commands, vào một nơi | Nhiều nguồn event, kết quả đến từ HTTP/WebSocket |
| **Bất biến** | Pure functions kiểm tra dễ | Nhiều entity/transition phụ thuộc lẫn nhau |
| **Bất đồng bộ** | Một hoặc hai luồng HTTP độc lập | Concurrent writes, retry, optimistic rollback, cancel policy |
| **Server state** | Tải lại đơn giản, cache ngắn theo feature | Nhiều query keys/invalidation phức tạp |
| **Debug** | Có thể tái hiện lỗi từ một command | Cần action history, tracing, replay qua nhiều feature |
| **Test** | Unit state + vài integration tests là đủ | Test wiring nhiều tầng, khó cô lập transition |
| **Lifecycle** | Provider component/route rõ | Root scope, auth/tenant reset và restore phức tạp |
| **Team** | Ít người, quy ước đủ rõ | Nhiều team phải phối hợp theo conventions chung |
| **Chi phí** | Dễ sửa, ít boilerplate, ít dependency | Tự viết instrumentation/effects/reducer đang quá đắt |

Điều quan trọng là ghi **một vấn đề cụ thể**, ví dụ:

> “Mỗi khi thanh toán lỗi, phải kiểm tra ba service và hai Effect để tìm vì sao trạng thái đơn hàng trở về `pending`; thiếu một action trail và operation ID thống nhất.”

Tình huống đó mạnh hơn lý do mơ hồ: *“Service đã dài 500 dòng nên phải dùng NgRx.”*

### 10.2. Bốn mức quyết định gợi ý

**Mức A — Giữ service hiện tại.** State cục bộ, ít side effect, test ổn. Chỉ cần code review và provider scope đúng.

**Mức B — Củng cố service.** Thêm private writable state, command có tên, pure reducer/mapper, một pipeline HTTP, typed remote state và test. Không thêm thư viện chỉ để đạt những điều này.

**Mức C — Dùng feature-level store.** Feature có nhiều view cùng state và command, cần patterns nhất quán, nhưng chưa cần action history toàn app. Có thể cân nhắc NgRx SignalStore hoặc ComponentStore theo cách team làm việc.

**Mức D — Dùng application/feature Store có action-centric flow.** Nhiều feature, cần action/reducer/effects/selectors thống nhất và quan sát luồng state qua DevTools/testing. NgRx Store có thể đem lại lợi ích lớn hơn chi phí.

**Không phải thang trưởng thành bắt buộc đi từ A đến D.** Một dự án có thể dùng local Signals cho modal, SignalStore cho một feature, NgRx Store cho workflows lớn và data-fetching cache chuyên dụng cho server queries. Mục tiêu là **chọn công cụ theo loại vấn đề**.

### 10.3. Câu hỏi quyết định nhanh

~~~mermaid
flowchart TD
  A["State có thể sống gọn trong một component/feature?"] -->|Có| B{"Có async coordination hoặc nhiều bất biến khó kiểm thử?"}
  A -->|Không| C{"Nhiều feature cùng ghi và cần lịch sử events?"}
  B -->|Không| D["Giữ Signals/service cục bộ"]
  B -->|Có| E{"Một facade + pure logic + RxJS đủ kiểm soát?"}
  E -->|Có| F["Củng cố service, thêm test"]
  E -->|Không| G["Đánh giá feature store"]
  C -->|Có| H["Đánh giá NgRx Store + Effects"]
  C -->|Không| I["Kiểm tra scope/cache/feature owner trước"]
  I --> G
~~~

Sơ đồ là công cụ trao đổi, không phải thuật toán cứng. Nếu một workflow có ràng buộc an toàn cao hoặc team bắt buộc dùng conventions đã chuẩn hóa, vẫn có thể chọn store sớm. Nhưng cần nêu rõ **lợi ích cụ thể**.

## 11. So sánh các lựa chọn trong hệ sinh thái Angular

### 11.1. Angular Signals + service thông thường

**Điểm mạnh:** ít khái niệm, hiệu quả với state đồng bộ và computed; rất dễ provide theo component/feature; test logic thuần thuận lợi nếu thiết kế tốt.

**Giới hạn:** không có action history, reducer/effect pipeline thống nhất **từ framework service thuần**. Team phải tự thống nhất cách command, async side effect, tracing, invalidation và reset.

**Phù hợp:** local UI state, feature đơn giản, nhiều phép dẫn xuất đồng bộ nhưng ít workflow liên feature.

### 11.2. RxJS-based facade hoặc `BehaviorSubject`

~~~ts
import { BehaviorSubject, map } from 'rxjs';

class FilterFacade {
  private readonly filterSubject =
    new BehaviorSubject<NoteFilter>('all');

  readonly filter$ = this.filterSubject.asObservable();
  readonly isActiveOnly$ = this.filter$.pipe(
    map(filter => filter === 'active')
  );

  changeFilter(filter: NoteFilter): void {
    this.filterSubject.next(filter);
  }
}
~~~

**Điểm mạnh:** kết hợp thuận lợi với HTTP, route, form, event stream và các toán tử concurrency. BehaviorSubject có giá trị hiện tại và phát ngay cho subscriber mới.

**Giới hạn:** nếu lạm dụng Subject/subscribe giữa nhiều service, rất dễ tạo nhiều nguồn sự thật, subscription ẩn và vòng sự kiện khó truy. Không cần `BehaviorSubject` chỉ để biểu diễn một toggle có thể là Signal cục bộ.

### 11.3. NgRx SignalStore cho một feature

NgRx SignalStore (thuộc package `@ngrx/signals` trong các phiên bản hỗ trợ) cung cấp một cách tổ chức state, computed state và methods theo composition API. Mẫu đơn giản:

~~~ts
import { computed } from '@angular/core';
import {
  patchState,
  signalStore,
  withComputed,
  withMethods,
  withState
} from '@ngrx/signals';

type Filter = 'all' | 'active';

export const NotesFilterStore = signalStore(
  withState({ filter: 'all' as Filter }),
  withComputed(({ filter }) => ({
    isActiveOnly: computed(() => filter() === 'active')
  })),
  withMethods(store => ({
    changeFilter(filter: Filter): void {
      patchState(store, { filter });
    }
  }))
);
~~~

Sử dụng ở scope component:

~~~ts
@Component({
  selector: 'app-filter-panel',
  standalone: true,
  providers: [NotesFilterStore],
  template: `
    <button type="button"
            (click)="store.changeFilter('active')">
      Chỉ hiện active
    </button>
    @if (store.isActiveOnly()) {
      <p>Đang lọc active.</p>
    }
  `
})
export class FilterPanelComponent {
  readonly store = inject(NotesFilterStore);
}
~~~

**Lợi ích:** có một khuôn mẫu nhất quán để team định nghĩa state/methods/computed và mở rộng feature. **Giới hạn:** nó không tự đồng nghĩa với toàn bộ action history/reducers/effects/DevTools của NgRx Store truyền thống; khả năng bổ sung tooling phụ thuộc vào phiên bản và các feature/extension được dùng. Muốn event tracing toàn app vẫn cần thiết kế riêng.

Tương tự service, SignalStore có thể được provide theo **component, route hoặc root**; tên “store” không buộc nó phải là global singleton.

### 11.4. NgRx ComponentStore

ComponentStore là lựa chọn feature-local dựa trên RxJS, thường cung cấp updaters, selectors và effects để tổ chức state và asynchronous interactions trong một scope. Nó phù hợp nếu feature/team đã dùng mạnh Observables và muốn một convention quản lý state thay vì tự tạo nhiều `BehaviorSubject`.

Không cần đồng thời dùng ComponentStore và SignalStore cho cùng một owner nếu việc đó chỉ tạo thêm cầu nối và trùng lặp state. Lựa chọn phụ thuộc vào kỹ năng team, giao diện tiêu thụ state và stack NgRx sẵn có.

### 11.5. NgRx Store + Effects + Selectors

Mô hình action-centric thường gồm:

~~~mermaid
flowchart LR
    C["Component / event intent"] --> A["Action"]
    A --> R["Reducer: state sync"]
    A --> E["Effect: HTTP / side effect"]
    E --> X["Success/Failure Action"]
    X --> R
    R --> S["Selector / ViewModel"]
    S --> C
~~~

**Điểm mạnh:** có ngôn ngữ chung của actions/reducers/selectors/effects, thuận lợi để phối hợp nhiều feature và gắn action history/tooling. Reducers/selectors có thể kiểm tra thuần, Effects có pipeline RxJS riêng.

**Chi phí:** thêm abstraction, naming, setup, cấu trúc file và kiến thức team; nếu thao tác rất nhỏ, action/reducer/effect có thể là overhead không cần thiết.

**Giới hạn:** không tự loại bỏ race condition, dữ liệu stale, lỗi auth/cache hay mutation ngoài kiểm soát. Nếu Effect dùng `mergeMap` sai policy hoặc action success không có correlation ID, Store vẫn có thể ghi kết quả cũ đè kết quả mới.

### 11.6. Một bảng so sánh cô đọng

| Lựa chọn | Trọng tâm | Chi phí/giới hạn cần tính |
| --- | --- | --- |
| Component Signals | UI state đơn giản trong một component | Khó chia sẻ owner nếu mở rộng tùy tiện |
| Service Signals | Local/feature owner, computed, commands | Conventions và quan sát lịch sử phải tự thiết kế |
| RxJS facade | Nhiều stream/event/HTTP và lifecycle | Dễ nested subscriptions nếu không có kỷ luật |
| NgRx SignalStore | Feature state với methods/computed có cấu trúc | Không mặc nhiên có action history toàn app |
| NgRx ComponentStore | Feature-local state/effects thiên RxJS | Thêm abstraction; cần quản lý scope rõ |
| NgRx Store | Action/reducer/effect/selector quy mô ứng dụng | Boilerplate, học tập, phối hợp setup |
| Server-state cache chuyên dụng | Query keys, stale/revalidation/invalidation | Không thay thế toàn bộ UI/workflow state |

**Không có lựa chọn “thắng” cho mọi ứng dụng.** Có thể bắt đầu từ service được thiết kế tốt; chỉ khi áp lực cụ thể tăng thì chuyển đúng phần cần chuyển.

## 12. Di chuyển tăng dần: giữ ranh giới component thay vì thay cả ứng dụng

Nếu component đang inject trực tiếp một service có hàng chục writable Signal và gọi API methods của nó, chuyển sang store có thể ảnh hưởng hàng loạt template. Để giảm chi phí chuyển đổi, **ổn định API mà component nhìn thấy** trước.

### 12.1. Facade contract gồm ViewModel và commands

~~~ts
import { Injectable, Signal } from '@angular/core';

interface CatalogVm {
  status: 'idle' | 'loading' | 'success' | 'error';
  visibleCount: number;
  selectedId: string | null;
  message: string | null;
}

@Injectable()
export abstract class CatalogFacade {
  abstract readonly vm: Signal<CatalogVm>;

  abstract search(query: string): void;
  abstract selectProduct(id: string): void;
  abstract refresh(): void;
}
~~~

Facade contract:

- Không để component gọi trực tiếp `set` trên nhiều writable Signal.
- Không tiết lộ HTTP Observable nội bộ hay tên action NgRx.
- Nói rõ **ý định** qua methods.
- Cung cấp **một ViewModel có kiểu** để template không biết cấu trúc state nội bộ.

Mẫu này phù hợp khi migration thực sự có khả năng xảy ra; không bắt buộc tạo abstract class cho mọi component toggle nhỏ.

### 12.2. Implementation hiện tại vẫn có thể là service Signals

~~~ts
import { computed, Injectable, signal } from '@angular/core';

@Injectable()
export class LocalCatalogFacade extends CatalogFacade {
  private readonly _status =
    signal<'idle' | 'loading' | 'success' | 'error'>('idle');
  private readonly _selectedId = signal<string | null>(null);
  private readonly _visibleCount = signal(0);
  private readonly _message = signal<string | null>(null);

  override readonly vm = computed<CatalogVm>(() => ({
    status: this._status(),
    visibleCount: this._visibleCount(),
    selectedId: this._selectedId(),
    message: this._message()
  }));

  override search(query: string): void {
    // Ví dụ giản lược: implementation thực nối vào
    // một RxJS command pipeline có lifecycle rõ.
    this._status.set(query.trim() ? 'loading' : 'idle');
  }

  override selectProduct(id: string): void {
    // Feature thực phải kiểm tra ID nằm trong dữ liệu hợp lệ.
    this._selectedId.set(id);
  }

  override refresh(): void {
    this._status.set('loading');
  }
}
~~~

Class trên **minh họa ranh giới DI/ViewModel**, không phải implementation đầy đủ của một catalog HTTP. Nó cố ý rút gọn: `search/refresh` chưa tạo HTTP và `selectProduct` chưa kiểm tra ID. Dùng `ProductSearchState` mục 5 làm mẫu cho async pipeline và pure reducer mục 2 cho bất biến.

Component dùng abstraction:

~~~ts
@Component({
  selector: 'app-catalog-shell',
  standalone: true,
  providers: [
    { provide: CatalogFacade, useClass: LocalCatalogFacade }
  ],
  template: `
    @let view = facade.vm();
    <p>Trạng thái: {{ view.status }}</p>
    <button type="button" (click)="facade.refresh()">Tải lại</button>
  `
})
export class CatalogShellComponent {
  readonly facade = inject(CatalogFacade);
}
~~~

Từ góc nhìn component, chỉ có `facade.vm()` và command `refresh()`. Khi migration, có thể đổi provider sang một adapter dùng NgRx/SignalStore mà không viết lại template.

### 12.3. Adapter NgRx Store cùng hợp đồng

~~~ts
import { Injectable, inject } from '@angular/core';
import { Store } from '@ngrx/store';

// Giả định feature đã có selectCatalogVm, catalogSearchRequested,
// catalogSelectionRequested và catalogRefreshRequested.
@Injectable()
export class NgRxCatalogFacade extends CatalogFacade {
  private readonly store = inject(Store);

  override readonly vm =
    this.store.selectSignal(selectCatalogVm);

  override search(query: string): void {
    this.store.dispatch(catalogSearchRequested({ query }));
  }

  override selectProduct(id: string): void {
    this.store.dispatch(catalogSelectionRequested({ id }));
  }

  override refresh(): void {
    this.store.dispatch(catalogRefreshRequested());
  }
}
~~~

Chỉ cần đổi:

~~~ts
providers: [
  { provide: CatalogFacade, useClass: NgRxCatalogFacade }
]
~~~

ở ranh giới đã thiết kế, **khi các actions/selectors/reducers/effects tương ứng đã được triển khai và cung cấp đầy đủ**. Đây không phải quy trình “đổi một provider là tự có NgRx”; hành vi phải được kiểm thử trước/sau migration.

### 12.4. Trình tự migration được kiểm soát

1. **Xác định hợp đồng hiện tại:** public commands, ViewModel, error/empty/loading semantics, provider scope.
2. **Viết characterization tests:** chụp các hành vi đúng hiện có, kể cả concurrency, teardown, cache và reset.
3. **Tách logic thuần:** reducer/mapper/selector projector trước khi chuyển state owner.
4. **Tập trung side effects:** một API service và một async policy rõ, không nested subscriptions.
5. **Thêm facade/interface:** component không phụ thuộc implementation nội bộ.
6. **Chuyển một feature hoặc một nhóm state có owner rõ:** không làm hai implementation cùng ghi một trạng thái.
7. **Đối chiếu hành vi:** test action/result, loading/error, request count và route/user reset.
8. **Chuyển consumer, rồi loại bỏ state cũ:** tránh song song hai nguồn sự thật.

### 12.5. Đừng tạo hai state owners sống song song

Một phương án migration dễ gây lỗi là:

~~~ts
// Anti-pattern: vừa giữ local service vừa lưu lại vào NgRx,
// và cả hai đều có quyền tự xử lý các command.
localState.selectProduct(id);
store.dispatch(productSelected({ id }));
~~~

Nếu local service và NgRx Store cùng xử lý state nhưng một bên reset theo route, bên kia giữ qua logout, UI có thể nhận hai kết quả mâu thuẫn. Khi cần coexist, hãy xác định **một chiều dữ liệu rõ ràng**, ví dụ Store là source of truth, facade chỉ chọn selector và dispatch; hoặc local state là owner tạm thời và Store chưa ghi cùng entity.

### 12.6. Những gì phải giữ nguyên khi di chuyển

| Hợp đồng | Ví dụ cần xác minh |
| --- | --- |
| Tên và ý nghĩa command | `search('ngrx')` vẫn có latest-query-wins |
| State đầu | `idle` hay `loading` có đúng UX ban đầu không? |
| Lỗi HTTP | Request A lỗi có cho phép query B không? |
| Dữ liệu trống | Success với `[]` không bị biến thành error |
| Scope | State page không rò sang tenant/user khác |
| Concurrency | Request count và cancel policy không đổi ngoài chủ đích |
| Kết quả ghi | Không có double commit hoặc response cũ ghi đè |
| API component | Template không cần biết store implementation |
| Observability | Action log và error reporting không lộ dữ liệu nhạy cảm |

**Migration thành công** là hành vi vẫn đúng, test rõ hơn và chi phí thay đổi trong tương lai giảm; không phải số action/reducer file tăng lên.

## 13. Những giới hạn khác không nên bỏ quên

### 13.1. SSR, hydration và isolation

Nếu ứng dụng dùng server-side rendering, hãy xem:

- State được tạo **theo mỗi request render** hay đang giữ ở một biến module-level dùng chung?
- Dữ liệu của user/tenant có thể lọt giữa những lần render không?
- State client khởi tạo có nhất quán với HTML/data đã render trên server không?
- Có side effect như ghi storage/đọc browser API chạy khi không có DOM không?

Angular DI có thể tạo request-specific application injectors trong SSR, nhưng **biến global/module-level và cache tự chế** vẫn có nguy cơ sai scope nếu được chia sẻ ngoài ý muốn. Chuyển state sang thư viện store không tự giải quyết nguy cơ đó.

### 13.2. Persistence không phải tính năng miễn phí của state service

Lưu filter vào query string, giữ giỏ hàng sau reload, restore draft từ storage hay đồng bộ nhiều tab đều cần một **hợp đồng đồng bộ hóa riêng**. Không tự serialize toàn bộ NgRx state hoặc service state:

- Chọn những field được phép lưu, không gồm token/secret.
- Xác định version schema và migration dữ liệu lưu cũ.
- Xử lý dữ liệu stale/permission context sau khi reload.
- Quyết định nguồn nào thắng khi server và local persistence xung đột.
- Có chính sách cho đa tab, offline và mất kết nối nếu tính năng yêu cầu.

Store có thể cung cấp nơi móc nối persistence nhưng không tự thiết kế business policy.

### 13.3. Performance và memoization

`computed` của Signals và memoized selectors có thể giảm phép tính dẫn xuất không cần thiết. Nhưng performance phải được đánh giá theo:

- dữ liệu đổi bao nhiêu lần;
- phép tính nào tốn CPU;
- có tạo mới object/array lớn trên mỗi emission không;
- subscription nào mở kết nối hoặc gọi HTTP;
- selector/computed có theo dõi đúng dependencies không.

Đừng chuyển toàn bộ app sang một store chỉ để “đỡ render”: một pure function không memoized hoặc việc clone danh sách quá lớn vẫn có thể tốn chi phí bất kể framework. Hãy đo bottleneck và xử lý tại vị trí phát sinh.

### 13.4. Error boundary không thay thế state có ngữ nghĩa

Nếu một HTTP request trả lỗi, UI cần biết là `loading/error/forbidden/notFound` theo hợp đồng. Để lỗi từ Observable đi thẳng vào `toSignal` có thể khiến lần đọc Signal throw; một thư viện store không nên là lý do để giấu lỗi bằng `[]`.

Thiết kế state:

~~~ts
type RemoteState<T> =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'success'; data: T }
  | { kind: 'error'; message: string };
~~~

giúp template phân nhánh rõ. Với thao tác ghi có kết quả chưa xác định, cần thêm `unconfirmed/unknown` và operation ID, không tự coi timeout là thất bại chắc chắn.

### 13.5. Quyền truy cập và security

Service hoặc store có thể tạo `canEdit` để ẩn nút, nhưng **authorization thật phải được kiểm tra ở backend**. State client có thể cũ, bị chỉnh sửa hoặc được replay từ cache. Đặc biệt kiểm tra việc reset cache khi đổi account/tenant.

### 13.6. Một thư viện có thể tăng consistency giữa team

Trong dự án có nhiều team, quy ước chung về action naming, source of truth, reducer purity, selector, Effects và test có thể là một lợi ích lớn **ngay cả khi từng feature riêng lẻ không quá phức tạp**.

Tuy nhiên, quy ước cũng có chi phí onboarding, upgrade, kỹ năng debugging và công cụ CI. Nên làm một **thử nghiệm trên một feature đại diện**, so sánh mức độ dễ test/sửa/điều tra lỗi thay vì đưa vào mọi màn hình ngay.

## 14. Kiểm thử để quyết định: service hiện tại có thật sự là điểm nghẽn?

Trước khi migration, thiết lập một bộ test đại diện cho **bất biến, bất đồng bộ, scope và khả năng quan sát**. Nếu service tự quản lý đáp ứng gọn và đáng tin cậy, chưa có lý do kỹ thuật phải đổi thư viện.

### 14.1. Test service local: cập nhật bất biến và derived state

~~~ts
describe('NotesPageState', () => {
  it('derived list chỉ hiển thị active nhưng giữ selection nguồn', () => {
    const owner = new NotesPageState();

    owner.replaceNotes([
      { id: 'A', title: 'A', active: true },
      { id: 'B', title: 'B', active: false },
      { id: 'C', title: 'C', active: true }
    ]);
    owner.selectNote('B');
    owner.changeFilter('active');

    expect(owner.vm().visibleNotes.map(n => n.id))
      .toEqual(['A', 'C']);
    expect(owner.vm().selectedId).toBe('B');
    expect(owner.vm().count).toBe(2);
  });

  it('selection không tồn tại bị bỏ qua', () => {
    const owner = new NotesPageState();
    owner.replaceNotes([{ id: 'A', title: 'A', active: true }]);

    owner.selectNote('MISSING');
    expect(owner.state().selectedId).toBeNull();

    owner.selectNote('A');
    expect(owner.state().selectedId).toBe('A');
  });

  it('reset đưa state về hợp đồng khởi tạo', () => {
    const owner = new NotesPageState();
    owner.replaceNotes([{ id: 'A', title: 'A', active: true }]);
    owner.selectNote('A');
    owner.reset();

    expect(owner.state()).toEqual({
      notes: [],
      filter: 'all',
      selectedId: null
    });
  });
});
~~~

Các test này không cần NgRx, Router hoặc HTTP. Chúng giúp chứng minh **service vẫn là một owner đơn giản** khi phép biến đổi chủ yếu đồng bộ.

### 14.2. Integration test: request cũ được hủy, query mới thắng

~~~ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

it('ProductSearchState chỉ giữ kết quả query mới nhất', () => {
  TestBed.configureTestingModule({
    providers: [
      ProductSearchState,
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const owner = TestBed.inject(ProductSearchState);
  const httpMock = TestBed.inject(HttpTestingController);

  owner.search('angular');
  const oldRequest = httpMock.expectOne(req =>
    req.url === '/api/products' &&
    req.params.get('q') === 'angular'
  );
  expect(owner.remote()).toEqual({
    kind: 'loading',
    query: 'angular'
  });

  owner.search('rxjs');
  expect(oldRequest.cancelled).toBeTrue();

  const newRequest = httpMock.expectOne(req =>
    req.url === '/api/products' &&
    req.params.get('q') === 'rxjs'
  );
  newRequest.flush([{ id: 'P2', name: 'RxJS' }]);

  expect(owner.remote()).toEqual({
    kind: 'success',
    query: 'rxjs',
    data: [{ id: 'P2', name: 'RxJS' }]
  });

  httpMock.verify({ ignoreCancelled: true });
});
~~~

Service đã có một pipeline `switchMap` nên test cần xác nhận **HTTP subscription** thực sự bị hủy, không chỉ thấy một kết quả UI cuối cùng.

### 14.3. Một HTTP lỗi không được làm chết command stream

~~~ts
it('có thể tìm lại cùng query sau một lỗi', () => {
  TestBed.configureTestingModule({
    providers: [
      ProductSearchState,
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const owner = TestBed.inject(ProductSearchState);
  const httpMock = TestBed.inject(HttpTestingController);

  owner.search('signal');
  httpMock.expectOne('/api/products?q=signal').flush(
    { message: 'unavailable' },
    { status: 503, statusText: 'Service Unavailable' }
  );
  expect(owner.remote().kind).toBe('error');

  // Không có distinctUntilChanged chặn refresh cùng query.
  owner.search('signal');
  httpMock.expectOne('/api/products?q=signal').flush([
    { id: 'P1', name: 'Signal' }
  ]);
  expect(owner.remote().kind).toBe('success');

  httpMock.verify();
});
~~~

Trong môi trường Angular, cách serialize query parameter có thể thay đổi theo API/interceptor. Để test ít phụ thuộc vào cách encode URL, cũng có thể dùng predicate `req.url === '/api/products' && req.params.get('q') === 'signal'` như mục 14.2.

**Điểm quan trọng:** `catchError` được đặt trong inner `switchMap`, nên sau lỗi query A, Subject command vẫn đang sống để xử lý query B hoặc retry A. Nếu bắt lỗi ngoài stream rồi thay bằng `of(errorState)` complete, service có thể ngừng nhận mọi command sau lỗi đầu.

### 14.4. Marble test cho concurrency không cần Angular

~~~ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('switchMap hủy inner cũ khi query mới xuất hiện', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const queries$ = hot('a--b----|', {
      a: 'A',
      b: 'B'
    });

    const old$ = cold('-----x|', { x: 'A-result' });
    const new$ = cold('--y|', { y: 'B-result' });

    const results$ = queries$.pipe(
      switchMap(query => query === 'A' ? old$ : new$)
    );

    expectObservable(results$).toBe('-----y--|', {
      y: 'B-result'
    });
    expectSubscriptions(old$.subscriptions).toBe('^--!');
    expectSubscriptions(new$.subscriptions).toBe('---^--!');
  });
});
~~~

Test không dùng template, chứng minh chính sách *latest wins*. Nếu nghiệp vụ là lưu tuần tự, đây **không** phải chính sách đúng: test phải được viết lại theo `concatMap` và kỳ vọng cả hai kết quả.

### 14.5. Kiểm tra scope với hai component độc lập

~~~ts
it('mỗi NotesPageComponent có state riêng', () => {
  TestBed.configureTestingModule({
    imports: [NotesPageComponent]
  });

  const fixtureA = TestBed.createComponent(NotesPageComponent);
  const fixtureB = TestBed.createComponent(NotesPageComponent);

  const stateA = fixtureA.debugElement.injector.get(NotesPageState);
  const stateB = fixtureB.debugElement.injector.get(NotesPageState);

  expect(stateA).not.toBe(stateB);

  stateA.replaceNotes([{ id: 'A', title: 'A', active: true }]);
  expect(stateA.vm().count).toBe(1);
  expect(stateB.vm().count).toBe(0);

  fixtureA.destroy();
  fixtureB.destroy();
});
~~~

Test này giúp xác nhận provider ở scope component đúng như hợp đồng. Nếu requirement là **hai sibling cùng chia sẻ state**, phải provide service tại common owner/parent, không để mỗi sibling tự tạo instance khác nhau.

### 14.6. Đo chi phí bảo trì, không chỉ đếm code coverage

Khi thử chuyển một feature sang store, so sánh theo dữ liệu có thể quan sát:

- Thời gian và số chỗ phải sửa khi thêm một trạng thái mới.
- Số lần logic bất biến bị copy ở nhiều nơi.
- Khả năng tái tạo race condition bằng marble/HTTP tests.
- Mức độ dễ tìm command/response gây state sai.
- Khả năng giới hạn dữ liệu nhạy cảm trong logs/devtools.
- Việc reset khi logout/đổi tenant có được một test rõ ràng không.
- Tổng chi phí onboarding và review của team.

Không phải tiêu chí nào cũng đo bằng số. Có thể dùng review rubric và sự cố đã gặp làm bằng chứng; **đừng tự đặt một tỷ lệ tiết kiệm 30% nếu chưa đo**.

## 15. Ba tình huống quyết định kiến trúc

### 15.1. Ca A — Trang cấu hình chỉ có local UI state

**Dữ kiện:** một page có 3 tab, 2 panel có thể mở/đóng, một bộ lọc trên 100 bản ghi đã tải từ cha. Chỉ page đó ghi state. Khi rời page, selection/filter được phép mất. Không có optimistic update hoặc I/O từ các toggles.

**Đánh giá:** Signals trong component hoặc một service provide tại page đã đủ. `computed` tính danh sách lọc và `selectTab/togglePanel` là commands. Thư viện store chưa mang lại lợi ích rõ nào ngoài convention, trong khi thêm setup và nhiều abstraction.

**Cần test:** filter đúng, selection có thể reset khi source thay đổi, state không rò sang page instance khác.

### 15.2. Ca B — Tìm kiếm với HTTP và một modal chi tiết

**Dữ kiện:** một route có trang tìm kiếm và modal chi tiết; dùng chung query/results, có loading/error và `switchMap` hủy GET cũ; response API có thể trống; người dùng quay lại route cần tải mới. Chỉ hai component trong cùng feature đọc state.

**Đánh giá:** một feature-scoped service/facade với typed remote state và RxJS pipeline như mục 5 thường đủ. Việc thêm NgRx Store không tự giải quyết thêm vấn đề mới nếu owner, concurrency và test đã rõ.

**Ranh giới tăng trưởng:** nếu cùng kết quả được chia sẻ trên nhiều route, cần cache/invalidation theo auth và nhiều write paths, nên đánh giá SignalStore/ComponentStore hoặc một Store đầy đủ tùy team.

**Cần test:** query mới hủy request cũ, inner error recovery, success rỗng, modal dùng cùng owner, destroy hủy subscription, re-enter route tải mới.

### 15.3. Ca C — Quản lý đơn hàng nhiều luồng

**Dữ kiện:** ba feature (danh sách, chi tiết, dashboard) cùng đọc/cập nhật orders; có optimistic update, WebSocket cập nhật trạng thái, thao tác ghi với operation ID, conflict theo version, audit và nhiều user/tenant. Team thường phải lần ngược 10–20 events để hiểu vì sao một đơn chuyển state.

**Đánh giá:** có bằng chứng rõ rằng một service tự quản lý đơn lẻ đang gánh nhiều concerns: coordination, cross-feature consistency, transition history và operation correlation. Đây là ứng viên mạnh để dùng **NgRx Store với actions/reducers/selectors/effects** hoặc một giải pháp store có event model tương đương được team hỗ trợ tốt.

**Không nên kỳ vọng:** chỉ cần thêm NgRx là giải quyết double-commit, quyền, idempotency, TTL hoặc server conflict. Các chính sách đó vẫn cần API/backend và test domain.

**Cần test:** event sequences theo order ID, stale response guard, optimistic rollback theo operation, logout/tenant invalidation, WebSocket reconcile, audit không lộ dữ liệu nhạy cảm.

### 15.4. Tóm tắt ba ca

| Ca | Scope | Áp lực chính | Quyết định có cơ sở |
| --- | --- | --- | --- |
| A | Một page, synchronous UI | Ít bất biến | Component Signals hoặc local service |
| B | Một feature với HTTP search | Hủy, lỗi, lifecycle | Service Signals/RxJS có owner |
| C | Nhiều feature + async writes/events | Invariants, tracing, optimistic reconciliation | Đánh giá NgRx Store và thiết kế operation model |

Nếu yêu cầu thay đổi, đánh giá lại. Một lựa chọn phù hợp hôm nay có thể cần nâng cấp sau khi user journey hoặc số nguồn cập nhật thay đổi; **không cần đoán trước tất cả độ phức tạp tương lai**, nhưng nên duy trì ranh giới giúp migration có thể kiểm soát.

## 16. Bài tập thực hành

Các bài sau là **những tình huống độc lập**, không cộng dồn trạng thái, command hoặc thời điểm giữa các bài. Đọc giả định rồi tự giải trước khi xem mục đáp án.

### 16.1. Bài A — Bắt đầu từ một service Signals

Một danh sách có dữ liệu:

~~~ts
const initialNotes: Note[] = [
  { id: 'N1', title: 'Angular', active: true },
  { id: 'N2', title: 'RxJS', active: false },
  { id: 'N3', title: 'NgRx', active: true }
];
~~~

State khởi tạo: `filter='all'`, `selectedId=null`, `notes=initialNotes`. Người dùng thực hiện theo thứ tự:

1. `selectNote('N2')`.
2. `changeFilter('active')`.
3. `replaceNotes([{id:'N3', title:'NgRx', active:true}])`.
4. `selectNote('UNKNOWN')`.

**Yêu cầu:**

- Sau mỗi bước, xác định `selectedId`, `filter` và danh sách ID hiển thị.
- Bất biến “selectedId phải thuộc danh sách nguồn nếu không null” được giữ như thế nào?
- Đề xuất ít nhất ba test hàm `reduceNotesState`.
- Với feature này chỉ có một page, có cần NgRx Store ngay không? Nêu lý do dựa trên yêu cầu.

### 16.2. Bài B — Đánh giá pipeline HTTP và race

Một trang tìm kiếm có hai yêu cầu:

- Query A phát tại **0 ms**, HTTP A dự kiến phát success tại **500 ms**.
- Query B phát tại **100 ms**, HTTP B dự kiến phát success tại **250 ms**.
- Người dùng vẫn ở page cho tới 600 ms.
- Dữ liệu cho A là `['A1']`, cho B là `['B1']`.
- Hai request là GET cold, không có retry/error.

**Yêu cầu:**

1. Nếu method service gọi `api.list(q).subscribe(setResults)` mỗi lần, giá trị cuối trong state ở 600 ms có thể là gì?
2. Nếu dùng `requests$.pipe(switchMap(api.list))`, kết quả nào đến consumer cuối và request nào bị unsubscribe?
3. Nếu `takeUntilDestroyed` đứng **trước** `switchMap`, liệu destroy khi inner còn chạy có chắc hủy inner ngay không?
4. Nêu cách test bằng `TestScheduler` và `HttpTestingController`.
5. Nếu đổi GET thành **tạo đơn hàng**, `switchMap` còn là quyết định an toàn mặc định không?

### 16.3. Bài C — Cache và đổi tài khoản

Một `CustomersService` root giữ `customers$ = http.get('/api/customers').pipe(shareReplay({bufferSize:1,refCount:true}))`.

1. User A mở trang, API trả danh sách thuộc A; nguồn complete.
2. A đăng xuất, user B đăng nhập mà SPA không reload.
3. B mở cùng trang.

**Yêu cầu:**

- Vì sao B có nguy cơ nhận dữ liệu cũ?
- `refCount:true` có bảo đảm cache được xóa sau HTTP complete không?
- Ít nhất bốn yếu tố nào cần nằm trong chính sách cache/invalidation?
- Nếu vấn đề chỉ xảy ra trong một page, có giải pháp scope/reset nào đơn giản hơn thêm global store không?
- NgRx Store có tự giải quyết dữ liệu cross-account nếu không có action reset không?

### 16.4. Bài D — Optimistic rollback làm mất thao tác khác

State favorites ban đầu là `{}`. Trong hai request **độc lập theo entity**, trình tự là:

1. User thêm A; UI thành `{A}`, snapshot rollback của A là `{}`.
2. User thêm B; UI thành `{A,B}`, snapshot rollback của B là `{A}`.
3. HTTP của A báo lỗi.
4. HTTP của B thành công.

**Yêu cầu:**

- Nếu callback lỗi A chạy `favorites.set(snapshotBeforeA)`, state cuối trên client có gì? Có đúng với B đã thành công không?
- Vì sao rollback cả object/global Set không đúng trong trường hợp này?
- Nêu thiết kế tối thiểu để chỉ rollback thay đổi của A, tránh làm mất B.
- Khi nhiều yêu cầu **cùng entity** chồng lấp, cần thêm yếu tố gì ngoài entity ID?
- Nếu hệ thống yêu cầu offline queue, audit, optimistic version conflict, đây có phải bằng chứng mạnh hơn để cân nhắc thư viện store không?

### 16.5. Bài E — Chọn công cụ cho ba feature

Xét ba feature **không liên quan nhau**:

| Feature | Quy mô và yêu cầu |
| --- | --- |
| F1 | Modal 2 tab, một boolean expanded, đóng modal thì bỏ state |
| F2 | Trang tìm kiếm và modal chi tiết cùng kết quả, có GET hủy yêu cầu cũ, loading/error, tải mới khi vào lại route |
| F3 | Orders dùng ở 4 route, nhiều Effect/nguồn WebSocket, optimistic writes với version, audit và 3 team cùng phát triển |

**Yêu cầu:** chọn owner và công cụ tối thiểu cho từng feature, nêu **ít nhất một test quan trọng** và một điều kiện khiến quyết định phải xét lại. Tránh lý do kiểu “F3 nhiều dòng code nên chắc chắn NgRx”; dùng đặc điểm về luồng dữ liệu và coordination.

### 16.6. Bài F — Di chuyển theo facade

Một template hiện có:

~~~html
@let vm = facade.vm();
<p>Trạng thái: {{ vm.status }}</p>
<button type="button" (click)="facade.refresh()">Tải lại</button>
~~~

Implementation hiện dùng `LocalCatalogFacade` với Signals; dự án chuẩn bị chuyển một feature sang NgRx Store.

**Yêu cầu:**

1. Vì sao giữ `CatalogFacade` giúp giảm phạm vi thay đổi?
2. Action nào nên được dispatch khi bấm Tải lại: `refreshRequested` hay `refreshSucceeded`?
3. Một adapter NgRx nên lấy ViewModel từ đâu?
4. Nêu ít nhất năm characterization tests phải giữ nguyên.
5. Vì sao không nên đồng thời gọi `localFacade.refresh()` và `store.dispatch(refreshRequested())` để “đảm bảo đồng bộ”?

### 16.7. Bài G — Điều gì là lợi ích thật của thư viện store?

Team phản ánh:

- Mất nhiều thời gian tìm component/service nào đã ghi `order.status`.
- Có 7 nơi cập nhật state theo cách riêng.
- Hai request sửa cùng order đôi khi trả kết quả đảo thứ tự.
- Không có operation ID để đối chiếu response.
- DevTools muốn hỗ trợ action history; một phần log chứa PII.

**Yêu cầu:**

1. Vấn đề nào có thể giải quyết **trước** khi thêm thư viện?
2. Thư viện store có thể đem lại lợi ích nào?
3. Vấn đề nào **không** được tự giải quyết bởi thư viện?
4. Có nên bật log mọi payload action trong production? Vì sao?
5. Đề xuất một bước thí điểm và một tiêu chí đánh giá kết quả.

### 16.8. Bài H — Test tính đúng đắn của lifetime

Một `ProductSearchState` được provide tại root nhưng kết quả chỉ phục vụ một page; service dùng `takeUntilDestroyed(inject(DestroyRef))`.

**Yêu cầu:**

- Khi component page bị destroy nhưng app vẫn sống, liệu `DestroyRef` của root service chắc chắn bị destroy không?
- Nếu service vẫn nghe một stream vô hạn thì rủi ro nào xuất hiện?
- Hãy chọn một thiết kế owner phù hợp cho page-local state.
- Tạo hai component instance và nêu test chứng minh state của chúng không rò nhau.
- Nếu route reuse giữ component, có thể cần reset theo sự kiện nào thay vì mặc định dựa vào destroy?

### 16.9. Bài I — Quyết định với dữ liệu server phân trang

Một trang tải **50 bản ghi đầu tiên** của 10.000 sản phẩm. UI cho phép sort tăng theo giá và hiện dòng **“Đã sắp xếp tất cả sản phẩm”**.

**Yêu cầu:**

1. Nếu service chỉ làm `[...products()].sort(...)` trên 50 bản ghi hiện có, câu thông báo có đúng không?
2. Có nhất thiết phải dùng NgRx Store để sửa sai không?
3. Đặt việc sort ở client hay server theo yêu cầu nào?
4. Nên test gì để tránh nhầm tổng toàn bộ sản phẩm với số lượng trang hiện tại?

### 16.10. Bài J — Bản review kiến trúc một trang

Chọn một feature mình đang phát triển. Viết một bản review ngắn theo mẫu:

1. Owner và scope hiện tại.
2. Các source: UI event, route, HTTP, WebSocket/Store nếu có.
3. Các writable state và computed state.
4. Những ai được quyền ghi và các bất biến.
5. Chính sách request concurrency, error, cleanup, cache.
6. Nhu cầu tracing/replay/DevTools thật sự.
7. Ba sự cố/rủi ro cụ thể nếu tiếp tục dùng service hiện tại.
8. Quyết định: giữ, củng cố, dùng feature store hoặc dùng action-centric store.
9. Bộ test phải có **trước và sau** bất kỳ thay đổi kiến trúc nào.

Đừng chỉ viết “feature lớn nên dùng Store”; hãy gắn quyết định với yêu cầu, vấn đề quan sát được và chi phí thực hiện.

## 17. Gợi ý lời giải và cách tự đối chiếu

### 17.1. Bài A — Chuyển state bằng reducer

Kết quả theo từng bước:

| Bước | `selectedId` | `filter` | ID hiển thị |
| --- | --- | --- | --- |
| Ban đầu | `null` | `all` | N1, N2, N3 |
| Chọn N2 | `N2` | `all` | N1, N2, N3 |
| Lọc active | `N2` | `active` | N1, N3 |
| Thay nguồn bằng N3 | `null` | `active` | N3 |
| Chọn UNKNOWN | `null` | `active` | N3 |

Lựa chọn N2 **không bị xóa chỉ vì filter ẩn N2**. Nhưng khi danh sách nguồn thực sự không còn N2, reducer xóa selection về null. `noteSelected('UNKNOWN')` bị từ chối vì ID không tồn tại.

Ba nhóm test quan trọng:

1. `noteSelected` chỉ chấp nhận ID có trong nguồn.
2. `filterChanged` không làm mutate notes hoặc xóa lựa chọn hợp lệ.
3. `notesReplaced` giữ lựa chọn nếu ID còn, xóa nếu mất.

Trong bài này, chỉ một page và mọi chuyển đổi thuần, **chưa có lý do kỹ thuật phải dùng NgRx Store**. Một local service Signals có reducer được test là đủ. Có thể đánh giá lại nếu nhiều route cùng cập nhật hoặc cần tracing phức tạp.

### 17.2. Bài B — Race giữa A và B

- **Nested/independent subscribe:** B về tại 250 ms, UI có thể hiện `['B1']`; A về tại 500 ms và ghi đè thành `['A1']`. Ở 600 ms, state cuối là **A1**, dù ý định cuối của user là B.
- **`switchMap`:** query B tại 100 ms unsubscribe inner A; response A không tới downstream; UI nhận **B1** tại 250 ms và giữ B1 tại 600 ms.
- **`takeUntilDestroyed` trước `switchMap`:** khi owner destroy, `takeUntilDestroyed` làm outer complete; `switchMap` có thể tiếp tục chờ inner hiện hành complete thay vì unsubscribe ngay. Hãy đặt teardown **sau** flattening hoặc dùng cách dọn rõ ràng tương đương.
- **Kiểm thử:** marble `expectSubscriptions` chứng minh inner A bị hủy tại lúc B tới; `HttpTestingController` assert old request cancelled và request B trả kết quả mới.
- **Nếu là tạo đơn hàng:** không mặc định dùng `switchMap`, vì hủy subscription client không có nghĩa server chưa commit; cần concurrency/idempotency của nghiệp vụ ghi.

Thư viện store không tự chọn `switchMap` thay ta. Một service có pipeline đúng vẫn đáp ứng tốt tình huống tìm kiếm.

### 17.3. Bài C — Cache A/B

Nguy cơ là `customers$` được tạo/lưu ở **root service**, HTTP thành công rồi complete, nên subscriber của B có thể nhận **kết quả của A được replay**, dù auth context đã đổi.

`refCount:true` **không bảo đảm cache thành công sau complete bị xóa** khi subscriber rời. Dùng nó như cơ chế bảo mật khi logout là sai.

Cần xét ít nhất:

1. User/tenant/session trong cache key.
2. Invalidation hoặc reset khi logout/login/đổi tenant.
3. Thời hạn và chính sách refresh/stale data.
4. Quyền truy cập và thông tin riêng tư của representation.
5. Query/filter/sort/page nếu kết quả khác nhau theo tham số.

Nếu chỉ một page cần dữ liệu, có thể dùng **feature/page provider** và tải lại khi vào trang; hoặc một owner có reset auth-context rõ ràng. NgRx Store **cũng cần action reset/invalidation** để không giữ dữ liệu phiên cũ; chỉ đổi thư viện không làm dữ liệu tự an toàn.

### 17.4. Bài D — Rollback A làm mất B

State trước A là `{}`. Khi A lỗi, rollback toàn Set bằng snapshot trước A đưa state về `{}`, **xóa cả B** dù B đã thành công.

Đây là lỗi **toàn cục hóa rollback**. Nếu hai entity độc lập, một cách tối thiểu là chỉ khôi phục trạng thái yêu thích của **A**, không sửa B. Nhưng khi **hai operations cùng entity** có thể chồng lấp, cần operation ID/version để không áp dụng rollback của operation cũ lên kết quả của operation mới hơn.

Nếu có offline queue, version conflict, audit, optimistic rebase và nhiều feature cùng cập nhật, đó là **bằng chứng mạnh** cần một mô hình action/operation và store dễ quan sát hơn. Nhưng server vẫn phải thực thi concurrency/idempotency; store chỉ giúp quản lý state client và event flow.

### 17.5. Bài E — Chọn công cụ theo feature

| Feature | Quyết định hợp lý | Test quan trọng | Khi nào xem lại |
| --- | --- | --- | --- |
| F1 | Local Signal trong component | Toggle tab/expanded đúng, reset khi component mới | Nhiều màn hình cần chia sẻ/persist |
| F2 | Feature-scoped Signals/RxJS facade | Query mới hủy GET cũ, error recovery, route reset | Nhiều route + cache/invalidation phức tạp |
| F3 | Đánh giá NgRx Store với actions/effects/selectors, operation model | Stale response guard, optimistic conflict, audit sequence | Nếu workflow được chia nhỏ hoặc team đã có platform khác đáp ứng tốt |

F3 không được chọn vì “nhiều dòng”, mà vì **nhiều writers, nhiều loại event, versioned optimistic writes và nhu cầu truy vết liên feature**.

### 17.6. Bài F — Giữ facade trong migration

1. Facade cho component chỉ một contract gồm ViewModel và methods, nên việc đổi từ Signals service sang NgRx adapter không buộc template biết `dispatch/selectSignal`.
2. Click Tải lại phải phát **`refreshRequested`**, vì server chưa xác nhận success.
3. Adapter nhận ViewModel từ **selector có kiểu** hoặc một derived state của feature, không tạo bản sao writable thứ hai.
4. Characterization tests nên gồm initial state, loading/success/error, repeated refresh, cache invalidation, request count/cancel, scope khi route/user đổi, và không leak dữ liệu.
5. Hai owners tự chạy song song có thể tạo hai HTTP và hai state khác nhau; chọn một source of truth trong từng giai đoạn migration.

Khi chuyển NgRx, Reducer/Effect cũng phải có implementation thực và provider tương ứng; đổi DI provider một mình không tạo ra workflow.

### 17.7. Bài G — Công cụ và trách nhiệm

**Có thể sửa trước khi thêm thư viện:**

- Đóng public writable state; thay bằng commands có tên.
- Tập trung transitions trong pure reducer/owner.
- Định nghĩa operation ID/version, giới hạn concurrency theo order ID.
- Đặt HTTP logic ở một pipeline có teardown.
- Gắn tracing/correlation metadata an toàn.

**Thư viện có thể giúp:** conventions action/reducer/effects/selectors, thao tác trong một luồng dữ liệu dễ theo dõi, khả năng dùng DevTools/monitoring và chuẩn hóa cách nhiều team phối hợp.

**Không tự giải quyết:** backend idempotency, server authorization, operation conflict, stale data/cache invalidation, retry đúng hay bảo vệ PII.

Không bật log toàn payload action ở production nếu chứa PII. Chỉ ghi loại action, ID/correlation đã xử lý phù hợp, state metadata được phép và cấu hình môi trường; audit thực tế cần thiết kế quyền truy cập/retention.

**Pilot:** chuyển một workflow order đại diện (không phải modal đơn giản) sang một event owner có actions/reducers/effects, so sánh khả năng tái hiện race, số nguồn ghi state, độ dễ review và chi phí onboard so với implementation cũ. Dùng dữ liệu quan sát được, không tự công bố phần trăm cải thiện.

### 17.8. Bài H — Lifetime

`DestroyRef` của root service gắn với root injector, nên **page bị destroy không có nghĩa root service bị destroy**. Nếu root service giữ interval/WebSocket hoặc HTTP stream vô hạn, nó có thể tiếp tục chạy sau khi view không còn cần.

Nếu state thật sự page-local, provide service tại **page component/feature** và để cleanup theo owner đó. Test hai instance component phải xác nhận hai service object khác nhau và state A không ảnh hưởng B.

Nếu Router reuse component hoặc chỉ đổi route parameter mà component còn sống, owner có thể phải reset/refresh khi **route param, selected entity hoặc auth context thay đổi**, chứ không chờ `ngOnDestroy`.

### 17.9. Bài I — Phạm vi sort

Sort trên **50 bản ghi hiện có** chỉ sắp xếp 50 bản ghi ấy. Dòng “Đã sắp xếp tất cả 10.000 sản phẩm” là **sai** nếu chưa có global server sort.

Không cần NgRx để sửa. Có thể đổi copy thành “Đã sắp xếp 50 sản phẩm đang hiển thị”, hoặc nếu yêu cầu là **sort toàn bộ** thì đưa sort vào tham số GET, backend trả trang đầu của thứ tự đã sắp và metadata phù hợp.

Test cần phân biệt:

- `pageItems.length = 50` với `totalCount = 10_000`.
- Sort client chỉ đổi thứ tự trong page, không claim global.
- Sort server làm mới request và UI hiển thị đúng cursor/page/total.

### 17.10. Bài J — Mẫu review được coi là đạt

Một bản review tốt không phải chọn “Store” bằng trực giác. Nó phải chỉ ra:

- **Current owner** và lý do scope đúng/sai.
- **Writers**: các nguồn user, HTTP, WebSocket, route, auth.
- **Bất biến**: ID hợp lệ, version, quyền, dữ liệu trống/lỗi.
- **Async policy**: hủy/xếp hàng/chạy song song và cleanup.
- **Cache**: key, invalidation và ranh giới user/tenant.
- **Observability**: có thể tái hiện một lỗi đã gặp không?
- **Evidence**: một hoặc nhiều tình huống thật đang tốn chi phí sửa.
- **Cost**: thư viện mới làm tăng/giảm độ phức tạp ở điểm nào.
- **Tests**: trước/sau cùng một hợp đồng hành vi.

Một lựa chọn **giữ service nhưng tăng kỷ luật** có thể đúng bằng hoặc hơn một migration nếu vấn đề chính đã được giải quyết với ít chi phí hơn.

## 18. Những anti-pattern khi chọn hoặc tự xây state store

| Anti-pattern | Hệ quả | Hướng xử lý |
| --- | --- | --- |
| “Có 5 Signals nên phải dùng NgRx” | Dùng ngưỡng tùy tiện, tăng overhead | Đánh giá scope, writers, concurrency, tracing |
| “Service đủ vì ứng dụng chưa lớn” dù có 8 nguồn ghi state | Race và bất biến khó theo dõi | Gom command, pure transitions; cân nhắc store nếu cần |
| Public writable Signal cho mọi component | Không biết ai mutate state | Private source, readonly API, command methods |
| Lưu `items`, `total`, `isEmpty` rồi set riêng | State có thể mâu thuẫn | Tính derived bằng `computed/selector` |
| Mutate object bên trong readonly Signal | Bypass chủ sở hữu và invalidation | Immutable updates, defensive boundary |
| Root singleton giữ dữ liệu theo account | Rò cache cross-user/tenant | Đúng scope, auth reset, cache key |
| Service tạo `subscribe` cho mỗi lần click/query | Trùng request, race, khó cleanup | Một command stream với flattening policy |
| Dùng `switchMap` cho mọi thao tác ghi | Hủy client không rollback server | Policy theo nghiệp vụ, idempotency/version |
| Dùng `exhaustMap` toàn cục trên nhiều entity | Bỏ command hợp lệ của entity khác | Concurrency theo key/entity |
| `catchError` ngoài luồng event cần sống | Một lỗi khiến stream kết thúc | Xử lý lỗi inner đúng phạm vi |
| `shareReplay` rồi coi là cache an toàn vô hạn | Stale data và sai auth context | Refresh/invalidation/TTL/key |
| Rollback toàn state sau một optimistic failure | Xóa thay đổi độc lập đến sau | Operation ID, per-entity policy, rebase |
| Reducer/selector có I/O | Side effect không dự đoán được | Reducer/selector thuần, Effect/service cho I/O |
| Effect dispatch success trước response | UI khẳng định thành công giả | Requested/Started/Succeeded/Failed tách biệt |
| Migrate sang store nhưng giữ hai writable owners | Kết quả lệch giữa UI/Store | Một source of truth và adapter một chiều |
| “NgRx tự sửa race” | Chuyển lỗi từ service sang Effect | Test và concurrency/correlation ID vẫn cần |
| Bật DevTools log toàn dữ liệu nhạy cảm | Rò thông tin và tăng retention | Redaction, scope môi trường và quyền truy cập |
| Chỉ test reducer, bỏ HTTP/lifecycle | Không thấy request trùng/timeout/cancel | Marble + HttpTestingController + owner scope tests |
| Tạo store global cho mọi toggle local | Coupling rộng, boilerplate tăng | Scope state theo nơi sở hữu thật |
| Dùng nhiều thư viện state cho cùng một object | Trùng nguồn sự thật | Phân ranh giới owner và use case rõ |
| Chọn query cache thay cho domain operation model | Không xử lý workflow/undo/version | Kết hợp công cụ theo trách nhiệm, không thay thế máy móc |

### 18.1. Một service “tự viết store framework” là tín hiệu gì?

Giả sử một service dần có:

~~~ts
// Sơ đồ tên chức năng, không phải implementation đề xuất.
dispatch(action)
registerReducer(type, reducer)
registerEffect(type, effect)
select(selector)
replayHistory()
persistState()
installDevTools()
trackOperation()
~~~

Nếu team phải duy trì cả **framework state tự chế** như vậy, thay vì chỉ một feature service, hãy đánh giá:

- Những chức năng nào thực sự cần?
- Mã tự chế đã được test/migrate/version như một framework chưa?
- Có thư viện hiện tại nào cung cấp conventions và tooling tốt hơn?
- Chi phí training và migration có thấp hơn chi phí tiếp tục tự duy trì không?

Đây là lý do mạnh hơn nhiều so với việc “một service có 800 dòng”: **phần lớn công sức đã chuyển từ nghiệp vụ sang hạ tầng quản lý state**.

### 18.2. Ngược lại, service dài chưa chắc phải thay

Một service có 600 dòng vì nhiều hàm mapping domain thuần có thể cần **tách module/file hàm thuần**, chứ không cần một global store. Một feature store không tự giảm độ phức tạp của thuật toán; nó tổ chức luồng state/side effects.

### 18.3. Cẩn thận với “single source of truth” ở nhiều cấp

Một feature có thể có:

- Server là nguồn sự thật lâu dài của đơn hàng.
- Client Store giữ **snapshot đã biết gần nhất** và pending operation.
- Local FormControl giữ **bản nháp chưa gửi**.
- URL giữ filter/page đang được chia sẻ/bookmark.

Không nhất thiết ép mọi thứ vào cùng một object state. “Single source of truth” phải được hiểu **cho từng loại dữ liệu và trách nhiệm**, không phải “toàn ứng dụng chỉ được có một nơi chứa mọi giá trị”.

## 19. Checklist review trước khi quyết định dùng thư viện store

| Câu hỏi | Việc cần xác minh |
| --- | --- |
| **State thuộc ai?** | Component/route/feature/root; vòng đời phù hợp yêu cầu |
| **Bao nhiêu nơi ghi?** | Đã đóng public writable state và gom commands chưa? |
| **Có bất biến nào dễ bị phá?** | Chuyển trạng thái thuần có được test không? |
| **Có field dẫn xuất bị lưu trùng?** | Dùng `computed/selector` khi phù hợp |
| **Dữ liệu nào là server state?** | Có chủ sở hữu query, refresh, stale/invalidation không? |
| **Cache key có đủ context?** | User/tenant/permission/params/locale khi cần |
| **Có dữ liệu cần xóa khi logout không?** | Reset/invalidate trước khi expose cho user mới |
| **Request có thể chồng lấp không?** | Operator và scope concurrency đúng nghiệp vụ |
| **Error của một request có kết thúc cả stream không?** | `catchError` ở đúng vị trí |
| **Có kết quả ghi chưa xác định?** | `unconfirmed`, operation ID và đối soát |
| **Có optimistic update không?** | Rollback không xóa operation khác, version conflict rõ |
| **Có WebSocket/external updates không?** | Reconciliation và ordering policy rõ |
| **Component destroy có dọn đúng không?** | Provider scope + `DestroyRef/AsyncPipe/toSignal` |
| **Root service có giữ kết nối ngoài ý định không?** | Phân biệt root injector và page lifecycle |
| **Có cần action history/replay thật sự không?** | Có tình huống debug thực tế và mục tiêu observability |
| **Có dùng DevTools/log không?** | Giới hạn dữ liệu nhạy cảm, retention và môi trường |
| **Có thể test một transition không cần cả app không?** | Pure reducer/mapper/selector projector |
| **Có test request count/cancel không?** | TestScheduler/HttpTestingController |
| **Nhân sự có đủ kỹ năng thư viện không?** | Onboarding, conventions, upgrade và CI |
| **Có thư viện store sẵn trong dự án không?** | Chi phí nhất quán với codebase hiện tại |
| **Có đang giải bài toán caching chứ không phải UI state không?** | Cân nhắc tool chuyên query/server state |
| **Component phụ thuộc implementation sâu không?** | Đưa Facade/ViewModel/command contract nếu cần migration |
| **Migration có hai nguồn sự thật không?** | Lộ trình một owner tại từng giai đoạn |
| **Có bằng chứng lợi ích vượt chi phí không?** | Dựa trên bug, testability, tracing và thời gian bảo trì |

### 19.1. Một mẫu quyết định ngắn để đưa vào pull request

~~~text
Feature: Product Search
Owner: Route-level ProductSearchState
State: query / loading / success / error
Writers: search input và HTTP responses
Concurrency: switchMap, query mới hủy GET cũ
Cache: không giữ xuyên route; reload khi vào lại
Lifecycle: service provide tại page, teardown sau flattening
Observability: command/query metadata đủ để debug hiện tại
Tests: mapper thuần; HTTP cancel; error recovery; route instance isolation
Quyết định: giữ service Signals/RxJS, chưa thêm NgRx
Xem lại khi: nhiều route cùng ghi hoặc cần cache/versioned mutations
~~~

Mẫu này tốt vì một reviewer khác có thể hỏi **“giả định nào đã đổi?”** ở lần mở rộng tiếp theo. Nếu trước đây chỉ một route nhưng nay có ba feature cùng ghi state, ta có bằng chứng để đánh giá lại thay vì tranh luận sở thích cá nhân.

### 19.2. Quy tắc chọn cuối cùng

**Giữ service** nếu state owner rõ, chuyển đổi thuần có test, request/lifecycle/cache có policy rõ và team vẫn dễ điều tra lỗi.

**Củng cố service** nếu chỉ thiếu private writable state, một pipeline HTTP, typed state hoặc test; những thứ này không bắt buộc phải mua thêm abstraction.

**Chọn feature store** nếu nhiều consumer trong một feature cần conventions chung cho state/methods/effects, nhưng chưa cần action history toàn app.

**Đánh giá NgRx Store hoặc kiến trúc action-centric tương đương** nếu nhiều feature cùng phối hợp, thao tác bất đồng bộ phức tạp, yêu cầu audit/DevTools và team cần chuẩn hóa luồng thay đổi.

**Kết luận:** Service tự quản lý trạng thái **không phải anti-pattern**; nó là một lựa chọn phù hợp khi phạm vi và số đường chuyển state còn kiểm soát được. Giới hạn của nó xuất hiện khi state phải giải quyết đồng thời **nhiều writers, bất biến liên quan nhiều entity, lifecycle/caching đa ngữ cảnh, optimistic operations và nhu cầu quan sát lịch sử thay đổi**. Trước khi dùng thư viện store, hãy sửa các vấn đề có thể giải quyết bằng owner rõ, private Signals, pure transitions, RxJS pipeline, typed remote state và test. Khi chi phí điều phối vẫn lớn, đưa vào SignalStore, ComponentStore hoặc NgRx Store theo **loại vấn đề thực tế**. Dù dùng công cụ nào, Angular reactive programming vẫn cần phân biệt state đồng bộ và bất đồng bộ, hủy request cũ đúng ngữ nghĩa, xử lý error/complete rõ ràng và kiểm chứng mọi chuyển đổi quan trọng.








