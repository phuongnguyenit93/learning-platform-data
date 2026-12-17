# Thiết kế event handler chỉ mô tả ý định người dùng

> **Chương:** Trạng thái cục bộ  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Người dùng nhấn **Lưu**, chọn một sản phẩm, đổi bộ lọc hoặc đóng hộp thoại. Các tương tác này có chung một đặc điểm: chúng bày tỏ **ý định**, chứ không chỉ định từng bước kỹ thuật ứng dụng phải làm. Nút **Lưu** nghĩa là “hãy lưu bản nháp hiện tại”; nó không nên buộc template phải biết API endpoint, HTTP method, trạng thái loading, thứ tự gọi service, cách xử lý lỗi hay khi nào hủy subscription.

Một thiết kế Angular dễ bảo trì giữ ranh giới:

**Sự kiện UI → handler mang tên ý định → state owner/command stream → chuyển trạng thái và side effect → ViewModel → template.**

Trong bài này, *event handler chỉ mô tả ý định người dùng* nghĩa là handler tập trung diễn đạt thao tác được yêu cầu, truyền đúng dữ liệu đầu vào và ủy quyền chính sách nghiệp vụ/lifecycle cho nơi thích hợp. Nó **không** có nghĩa handler nhất thiết chỉ có đúng một dòng, cũng **không** có nghĩa bỏ tất cả logic vào một service khổng lồ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **DOM event**, **ý định UI (intent/command)**, **kết quả nghiệp vụ** và **state render**.
2. Nhận diện handler đang làm quá nhiều việc: tự gửi HTTP, subscribe lồng nhau, sửa nhiều state, điều hướng và hiển thị thông báo trong một khối.
3. Xây dựng handler có tên nghiệp vụ như `selectProduct(id)`, `changeFilter(value)`, `requestSave()` và `cancelEditing()`.
4. Đặt quy tắc bất biến ở **chủ sở hữu state**, dùng Signals/`computed` cho trạng thái cục bộ, RxJS cho command bất đồng bộ và NgRx khi cần state chia sẻ ở phạm vi lớn hơn.
5. Chọn chính sách đồng thời `switchMap/concatMap/mergeMap/exhaustMap` đúng với ý định, thay vì ngầm tạo nhiều subscription từ mỗi click.
6. Kiểm thử riêng việc phát ý định, quy tắc chuyển trạng thái và HTTP/lifecycle, không phải dựng DOM để test toàn bộ nghiệp vụ.

## 1. Sự kiện không phải là quy trình thực thi

Xét một nút:

~~~html
<button type="button" (click)="saveDraft()">Lưu bản nháp</button>
~~~

Handler `saveDraft()` thể hiện **điều người dùng muốn**. Ở phía sau, ứng dụng có thể kiểm tra dữ liệu, tạo một command từ snapshot hiện hành, bắt đầu lưu, chặn click trùng, gửi request, nhận success/error và cập nhật ViewModel. Template không cần biết các bước ấy.

Ngược lại, code:

~~~html
<!-- Anti-pattern: markup phải biết cách triển khai toàn bộ thao tác. -->
<button
  type="button"
  (click)="loading = true;
           error = null;
           api.save(note).subscribe(() => {
             loading = false;
             toast.show('Đã lưu');
           })">
  Lưu
</button>
~~~

vừa trộn cấu trúc giao diện với I/O, vừa khiến khó xác định error/teardown. Cú pháp template thực tế cũng không hỗ trợ mọi biểu thức JavaScript theo cùng cách TypeScript hỗ trợ; ví dụ trên **chỉ nhằm nhận diện anti-pattern**, không phải mã Angular hợp lệ để sao chép.

### 1.1. Bốn lớp cần phân biệt

| Khái niệm | Ví dụ | Trách nhiệm |
| --- | --- | --- |
| **Sự kiện giao diện** | DOM `click`, `input`, `submit`, sự kiện từ component con | Thông báo tương tác vật lý đã diễn ra |
| **Ý định người dùng** | `saveRequested`, `productSelected(id)`, `filterChanged(value)` | Diễn đạt **người dùng muốn gì** với payload tối thiểu |
| **Kết quả/chuyển trạng thái** | `saving`, `saveSucceeded`, `saveFailed` | Diễn đạt ứng dụng đã xử lý đến đâu |
| **ViewModel** | `canSave`, `statusMessage`, `visibleItems` | Cung cấp dữ liệu sẵn sàng render |

Không nhầm `saveRequested` với `saveSucceeded`. Click **không chứng minh** backend đã lưu. Không nhầm `filterChanged('active')` với yêu cầu API khi bộ lọc chỉ thay đổi trạng thái cục bộ.

### 1.2. Ranh giới trách nhiệm minh họa

~~~mermaid
flowchart LR
    U["Người dùng: click Lưu"] --> T["Template"]
    T --> H["requestSave()"]
    H --> C["Command: save draft snapshot"]
    C --> O["Owner: Signals / RxJS / NgRx"]
    O --> A["Service/API nếu cần"]
    A --> R["Kết quả: success / error"]
    R --> S["State + ViewModel"]
    S --> T
~~~

Handler tốt **giữ tên và payload có ý nghĩa khi implementation thay đổi**. Ví dụ hôm nay lưu ngay, ngày mai cần xác thực trước, sau này chuyển việc lưu vào NgRx Effect; template vẫn có thể giữ `(click)="requestSave()"`.

## 2. Handler “chỉ mô tả ý định” không đồng nghĩa “cấm mọi logic”

Một handler vẫn được phép thực hiện các việc rất gần với ranh giới UI:

- Nhận một ID hoặc giá trị đã được chuẩn hóa từ template.
- Chuyển một DOM event thành giá trị nguyên thủy có kiểu.
- Ngăn một hành động không hợp lệ hiển nhiên ở UI để cải thiện trải nghiệm, chẳng hạn input trống hoặc nút đang bị vô hiệu hóa.
- Gọi một phương thức command trên local state owner, facade hoặc dispatch action.
- Ngăn hành vi mặc định của browser **khi chính đó là yêu cầu UI**.

Nhưng handler không nên tự trở thành nơi chứa **một chuỗi workflow bất đồng bộ không có owner**, ví dụ:

~~~ts
// Anti-pattern: một handler gánh quá nhiều trách nhiệm.
save(): void {
  this.isLoading = true;
  this.errorMessage = '';

  this.api.validate(this.draft).subscribe(valid => {
    if (!valid) {
      this.isLoading = false;
      this.errorMessage = 'Không hợp lệ';
      return;
    }

    this.api.save(this.draft).subscribe(result => {
      this.isLoading = false;
      this.currentVersion = result.version;
      this.toast.success('Đã lưu');
      this.router.navigate(['/notes', result.id]);
    });
  });
}
~~~

Các vấn đề hiện hữu:

1. **Nested subscribe** làm mất sự thống nhất trong xử lý error/cleanup.
2. Hai request có thể chạy đồng thời khi người dùng nhấn Lưu liên tiếp.
3. Nếu save trả lỗi, `isLoading` có thể không quay về false.
4. Không có quy tắc xử lý response đến muộn hoặc component bị destroy.
5. `this.draft` có thể tiếp tục đổi khi request đang chạy; không rõ command đang lưu snapshot nào.
6. Điều hướng, toast, phân loại lỗi và trạng thái bị trộn trong một method khó unit test.
7. Một API response thành công bị coi là quyền phát side effect không kiểm tra điều kiện hiện hành.

Phiên bản tối giản về **mặt giao tiếp**:

~~~ts
requestSave(): void {
  this.editorCommands.requestSave();
}
~~~

Method trên nói **điều gì được yêu cầu**. Cần có một command owner đứng sau nó để chụp dữ liệu, điều phối I/O, tránh request trùng và lưu state kết quả. Không chỉ đẩy nguyên đoạn nested subscribe sang `editorCommands.requestSave()` rồi coi như đã giải quyết kiến trúc.

### 2.1. Tên mô tả intent hay implementation?

| Tên handler | Vấn đề / ưu điểm |
| --- | --- |
| `callHttpAndSetBusy()` | Tiết lộ implementation thay vì intent |
| `updateThreeSignals()` | Tên theo số bước kỹ thuật, không nêu ý định |
| `submit()` | Có thể đủ trong một form đơn giản, nhưng mơ hồ nếu trang có nhiều hành động |
| `requestSave()` | Nêu lệnh người dùng yêu cầu, không khẳng định thành công |
| `selectProduct(id)` | Nêu sự lựa chọn theo định danh nghiệp vụ |
| `changeFilter(filter)` | Nêu giá trị mới người dùng muốn áp dụng |
| `cancelEditing()` | Nêu thao tác kết thúc phiên chỉnh sửa ở UI |
| `retrySave()` | Cần phân biệt gửi lại cùng logical operation với tạo request ghi mới |

Không phải tên càng dài càng tốt. Chọn tên sao cho **người đọc template hiểu ý định mà không phải mở file TypeScript**.

## 3. Event payload: đừng để DOM event lấn vào tầng nghiệp vụ

DOM `MouseEvent` và `InputEvent` có các chi tiết presentation như phần tử nào được click, tọa độ chuột, key modifier hay tham chiếu DOM. Phần lớn owner nghiệp vụ chỉ cần **ID, value hoặc command rõ kiểu**.

### 3.1. Truyền giá trị đã biết, không truyền cả `MouseEvent`

~~~html
<!-- Nên: event handler nhận ID đã định kiểu. -->
<button type="button" (click)="selectProduct(product.id)">
  Chọn sản phẩm
</button>
~~~

~~~ts
selectProduct(productId: string): void {
  this.localState.selectProduct(productId);
}
~~~

Ngược lại:

~~~ts
// Anti-pattern: business layer phải hiểu DOM để lấy ID.
selectProduct(event: MouseEvent): void {
  const button = event.target as HTMLButtonElement;
  this.localState.selectProduct(button.dataset['productId']!);
}
~~~

Không có gì bảo đảm `event.target` chính là button: người dùng có thể click vào icon hoặc text con. Ép kiểu bằng `as` và dấu `!` không tạo ra bảo đảm runtime. Thay vì để state owner giải mã DOM, hãy truyền `product.id` đã có sẵn trong `@for`.

### 3.2. Khi buộc phải nhận DOM event, chỉ trích xuất giá trị tại biên

~~~html
<label for="keyword">Từ khóa</label>
<input id="keyword" type="search" (input)="onKeywordInput($event)" />
~~~

~~~ts
onKeywordInput(event: Event): void {
  const target = event.target;
  if (!(target instanceof HTMLInputElement)) return;

  this.localState.changeKeyword(target.value);
}
~~~

Event handler dùng DOM API để **chuẩn hóa nguồn vào**, rồi gửi giá trị string vào owner. Phần lọc danh sách hoặc quyết định có gọi HTTP không vẫn do nơi khác chịu trách nhiệm.

Với biểu mẫu Angular, `FormControl` và `valueChanges` thường còn gọn hơn việc viết một handler cho từng phím:

~~~ts
readonly searchControl = new FormControl('', {
  nonNullable: true
});
~~~

Không bắt buộc tạo handler nếu Angular Forms đã có một state source phù hợp. Quy tắc là **mỗi ý định có chủ sở hữu dữ liệu rõ ràng**, không phải số lượng handler càng nhiều càng tốt.

### 3.3. Phân biệt event của component con và command của component cha

Component con trình bày danh sách có thể phát một output có kiểu:

~~~ts
import { Component, input, output } from '@angular/core';

@Component({
  selector: 'app-product-row',
  standalone: true,
  template: `
    <button type="button" (click)="choose()">
      {{ product().name }}
    </button>
  `
})
export class ProductRowComponent {
  readonly product = input.required<{ id: string; name: string }>();
  readonly selected = output<string>();

  choose(): void {
    this.selected.emit(this.product().id);
  }
}
~~~

Ở component cha:

~~~html
<app-product-row
  [product]="product"
  (selected)="selectProduct($event)" />
~~~

`selected` phát một **ID** thay vì `MouseEvent`. Component con không có quyền tự quyết nơi lưu state của cả feature. Trong một số trường hợp, output event có thể tên `productSelected` để rõ nghĩa hơn; điều quan trọng là giữ hợp đồng về payload và trách nhiệm.

## 4. Local state với Signals: state owner xử lý bất biến, handler chuyển intent

Xét một trang danh mục cho phép:

- Đổi bộ lọc `all/available`.
- Chọn một sản phẩm từ danh sách.
- Bật/tắt trạng thái yêu thích của một sản phẩm.
- Không cho chọn/yêu thích ID không thuộc danh sách.
- Nếu bộ lọc đổi, việc chọn trước đó có thể vẫn tồn tại dù sản phẩm tạm ẩn; **quy tắc hiển thị** cần rõ ràng.

Mục này dùng **Signals** cho trạng thái đồng bộ cục bộ. Không cần HTTP hoặc NgRx khi danh sách và tương tác chỉ thuộc một page và không có yêu cầu chia sẻ trên toàn ứng dụng.

### 4.1. Một chủ sở hữu state có API mang ý định

~~~ts
import { computed, Injectable, signal } from '@angular/core';

interface Product {
  id: string;
  name: string;
  available: boolean;
}

type ProductFilter = 'all' | 'available';

interface ProductCardVm {
  id: string;
  name: string;
  selected: boolean;
  favorite: boolean;
}

interface CatalogVm {
  filter: ProductFilter;
  cards: ProductCardVm[];
  selectedName: string | null;
  favoriteCount: number;
}

@Injectable()
export class CatalogLocalState {
  private readonly products = signal<readonly Product[]>([
    { id: 'A', name: 'Sách Angular', available: true },
    { id: 'B', name: 'Sách RxJS', available: false },
    { id: 'C', name: 'Sách NgRx', available: true }
  ]);
  private readonly filter = signal<ProductFilter>('all');
  private readonly selectedId = signal<string | null>(null);
  private readonly favoriteIds = signal<ReadonlySet<string>>(new Set());

  readonly vm = computed<CatalogVm>(() => {
    const products = this.products();
    const filter = this.filter();
    const selected = this.selectedId();
    const favorites = this.favoriteIds();

    return {
      filter,
      cards: products
        .filter(p => filter === 'all' || p.available)
        .map(p => ({
          id: p.id,
          name: p.name,
          selected: p.id === selected,
          favorite: favorites.has(p.id)
        })),
      selectedName: products.find(p => p.id === selected)?.name ?? null,
      favoriteCount: favorites.size
    };
  });

  changeFilter(filter: ProductFilter): void {
    this.filter.set(filter);
  }

  selectProduct(id: string): void {
    if (!this.products().some(p => p.id === id)) return;
    this.selectedId.set(id);
  }

  toggleFavorite(id: string): void {
    if (!this.products().some(p => p.id === id)) return;

    this.favoriteIds.update(previous => {
      const next = new Set(previous);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }
}
~~~

**Vì sao rules nằm trong `CatalogLocalState`?** Owner kiểm soát các bất biến: chỉ nhận ID tồn tại, không mutate trực tiếp `ReadonlySet` cũ, giữ nguồn dữ liệu ở phạm vi page và tính ViewModel từ một nguồn thật. Handler UI không cần tự lặp lại các kiểm tra ấy.

`ReadonlySet` trong TypeScript là mô tả **kiểu tại thời điểm biên dịch**, không tự đóng băng object runtime. Vì vậy class **không trả Set nội bộ trực tiếp ra ngoài**, mà tạo một Set mới trong mỗi lần `update`.

### 4.2. Component chỉ nối template với ý định

~~~ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';

@Component({
  selector: 'app-catalog-page',
  standalone: true,
  providers: [CatalogLocalState],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button type="button" (click)="changeFilter('all')">
      Tất cả
    </button>
    <button type="button" (click)="changeFilter('available')">
      Đang có
    </button>

    @let view = state.vm();
    <p>{{ view.favoriteCount }} sản phẩm yêu thích.</p>
    @if (view.selectedName) {
      <p>Đang chọn: {{ view.selectedName }}</p>
    }

    @for (product of view.cards; track product.id) {
      <article>
        <h3>{{ product.name }}</h3>
        <button type="button"
                [attr.aria-pressed]="product.selected"
                (click)="selectProduct(product.id)">
          Chọn
        </button>
        <button type="button"
                [attr.aria-pressed]="product.favorite"
                (click)="toggleFavorite(product.id)">
          Yêu thích
        </button>
      </article>
    } @empty {
      <p>Không có sản phẩm theo bộ lọc.</p>
    }
  `
})
export class CatalogPageComponent {
  readonly state = inject(CatalogLocalState);

  changeFilter(filter: ProductFilter): void {
    this.state.changeFilter(filter);
  }

  selectProduct(id: string): void {
    this.state.selectProduct(id);
  }

  toggleFavorite(id: string): void {
    this.state.toggleFavorite(id);
  }
}
~~~

Template chỉ nhận một `CatalogVm` và gọi method có tên hành động. Nó không gọi `products.filter(...)`, không tự sửa `selectedId`, không chứa logic toggle Set và không cần biết shape của Signal private trong owner.

Việc đặt `providers: [CatalogLocalState]` tại component làm cho mỗi instance trang có state độc lập. Nếu đặt `providedIn: 'root'` mà không có nhu cầu thật, sản phẩm đang chọn hoặc yêu thích có thể vô tình sống qua các phiên điều hướng; **scope của local state là một quyết định kiến trúc**, không chỉ là cách inject tiện nhất.

### 4.3. Khi handler có thể gọi Signal trực tiếp

Với một toggle rất nhỏ chỉ thuộc component, không cần tạo service chỉ để có một phương thức một dòng:

~~~ts
readonly detailsExpanded = signal(false);

toggleDetails(): void {
  this.detailsExpanded.update(expanded => !expanded);
}
~~~

Mẫu trên vẫn đạt tinh thần **handler mô tả ý định**, vì nó chỉ cập nhật local state thuần, không điều phối một workflow dài và khó kiểm thử. Trích xuất state owner khi có bất biến phức tạp, nhiều consumer, I/O, hoặc cần tách vòng đời.

## 5. Command mang snapshot dữ liệu, không mang cả component

Khi một ý định dẫn đến I/O, hãy xác định **payload của đúng lần thao tác đó** trước khi bắt đầu công việc bất đồng bộ.

~~~ts
interface SaveNoteCommand {
  noteId: string;
  body: string;
}

interface SavedNote {
  id: string;
  version: number;
}
~~~

Handler có thể phát:

~~~ts
requestSave(): void {
  const command: SaveNoteCommand = {
    noteId: this.noteId,
    body: this.body()
  };

  this.saveRequests.next(command);
}
~~~

Trong ví dụ, `this.body()` được đọc **tại thời điểm ý định Lưu được chấp nhận**. Nếu người dùng tiếp tục sửa text khi HTTP còn chờ, command cũ vẫn mang đúng snapshot đã gửi; không vô tình lấy bản text mới giữa chừng.

### 5.1. Tránh command giữ object có thể bị mutate ngoài ý muốn

~~~ts
// Dễ gây nhầm nếu draft là object bị sửa trực tiếp sau đó.
this.saveRequests.next({ noteId: id, draft: this.draft });

// Rõ ràng hơn: chụp các field cần cho một logical operation.
this.saveRequests.next({
  noteId: id,
  body: this.draft.body,
  tags: [...this.draft.tags]
});
~~~

Spread chỉ tạo bản sao **nông**; với nested object có thể bị mutate, cần thiết kế immutable state hoặc snapshot theo domain. Không tự clone cả component, DOM event hay một đối tượng service vào command.

### 5.2. Phân biệt “lệnh được yêu cầu” và “đã được thực thi”

Một Subject có thể nhận `saveRequested` khi người dùng click; operator `exhaustMap` phía sau có thể **bỏ qua** intent đó nếu một lệnh đang chạy. Một reducer có thể từ chối command do policy state. Vì vậy **đã phát event không đồng nghĩa đã gửi HTTP**.

Để giao diện hiển thị chính xác, hãy phản ánh trạng thái do **owner thật sự chấp nhận và bắt đầu tác vụ** phát ra (ví dụ `saving`), không tự đặt `saved = true` trong handler.

## 6. Ví dụ Angular hoàn chỉnh: handler Lưu chỉ phát ý định

### 6.1. Yêu cầu của form chỉnh sửa ghi chú

Một trang chỉnh sửa nội dung ghi chú có những quy tắc:

1. Người dùng có thể nhập văn bản vào `FormControl`.
2. Nút **Lưu** không gửi khi nội dung trống hoặc khi request đang chạy.
3. Mỗi lần click Lưu hợp lệ chụp **một snapshot nội dung**.
4. Trong khi request đang chạy, các click Lưu mới được bỏ qua; người dùng vẫn có thể tiếp tục chỉnh sửa văn bản.
5. Server trả kết quả lưu gồm version mới; UI chỉ báo đã lưu khi nhận xác nhận.
6. Nếu lỗi validation được server xác nhận chưa ghi, hiển thị thông báo phù hợp.
7. Nếu mất phản hồi và không xác định server đã ghi hay chưa, UI hiển thị trạng thái **chưa xác minh**, không tự gửi một lệnh ghi mới.
8. Khi component bị destroy, subscription phía client được dọn; không tuyên bố giao dịch server đã bị hoàn tác.

Ví dụ dùng `HttpClient`, Angular Reactive Forms, Signals, RxJS `Subject/exhaustMap` và `toSignal`. Dữ liệu ghi chú có ID cố định chỉ để dễ tập trung vào event-handling; ứng dụng thực sẽ lấy ID từ route hoặc state owner và cần kiểm soát trường hợp ID đổi khi đang lưu.

### 6.2. API service không nhận DOM event

~~~ts
import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

interface SaveNoteCommand {
  noteId: string;
  body: string;
}

interface SavedNote {
  id: string;
  version: number;
}

@Injectable({ providedIn: 'root' })
export class NotesApi {
  private readonly http = inject(HttpClient);

  save(command: SaveNoteCommand): Observable<SavedNote> {
    return this.http.put<SavedNote>(
      '/api/notes/' + encodeURIComponent(command.noteId),
      { body: command.body }
    );
  }
}
~~~

Service chỉ biết định dạng request, endpoint và kiểu response. Nó không biết nút Lưu có đang disabled, không nhận `MouseEvent` và không tự gọi `subscribe()`.

### 6.3. State có ý nghĩa nghiệp vụ

~~~ts
type SaveState =
  | { kind: 'idle' }
  | { kind: 'saving'; submittedBody: string }
  | {
      kind: 'saved';
      submittedBody: string;
      version: number;
    }
  | { kind: 'rejected'; message: string }
  | { kind: 'unconfirmed'; submittedBody: string };
~~~

`rejected` ở ví dụ này chỉ dùng cho lỗi validation được **hợp đồng endpoint bảo đảm chưa commit**. `unconfirmed` dùng cho trường hợp như timeout/network error/HTTP 500 mà client **không có bằng chứng server chưa lưu**. Không suy ra mọi HTTP 400 đều không ghi hoặc mọi HTTP 500 đều đã ghi; phân loại dựa trên hợp đồng API của feature.

### 6.4. Một pipeline sở hữu toàn bộ việc lưu

~~~ts
import { HttpErrorResponse } from '@angular/common/http';
import {
  ChangeDetectionStrategy, Component, computed, inject
} from '@angular/core';
import {
  FormControl, ReactiveFormsModule
} from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError, exhaustMap, map,
  of, startWith, Subject
} from 'rxjs';

@Component({
  selector: 'app-note-editor',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="note-body">Nội dung ghi chú</label>
    <textarea id="note-body"
              [formControl]="bodyControl"></textarea>

    <button type="button"
            [disabled]="!canSave()"
            (click)="requestSave()">
      Lưu
    </button>

    @let view = saveState();
    @switch (view.kind) {
      @case ('idle') {
        <p>Chưa thực hiện lưu.</p>
      }
      @case ('saving') {
        <p role="status">Đang lưu bản nháp đã chọn...</p>
      }
      @case ('saved') {
        <p role="status">Đã lưu, phiên bản {{ view.version }}.</p>
        @if (hasUnsavedChanges()) {
          <p>Có thay đổi mới chưa lưu.</p>
        }
      }
      @case ('rejected') {
        <p role="alert">{{ view.message }}</p>
      }
      @case ('unconfirmed') {
        <p role="alert">
          Chưa xác minh được kết quả lưu.
          Hãy kiểm tra trạng thái trước khi gửi lệnh mới.
        </p>
      }
    }
  `
})
export class NoteEditorComponent {
  private readonly api = inject(NotesApi);
  private readonly noteId = 'note-101';
  private readonly saveRequests = new Subject<SaveNoteCommand>();

  readonly bodyControl = new FormControl('Nội dung ban đầu', {
    nonNullable: true
  });

  // toSignal chỉ được tạo một lần, ở injection context.
  readonly body = toSignal(
    this.bodyControl.valueChanges.pipe(
      startWith(this.bodyControl.value)
    ),
    { requireSync: true }
  );

  readonly saveState = toSignal(
    this.saveRequests.pipe(
      exhaustMap(command =>
        this.api.save(command).pipe(
          map((result): SaveState => ({
            kind: 'saved',
            submittedBody: command.body,
            version: result.version
          })),
          startWith({
            kind: 'saving',
            submittedBody: command.body
          } as SaveState),
          catchError((error: unknown) =>
            of<SaveState>(this.toFailure(error, command))
          )
        )
      )
    ),
    { initialValue: { kind: 'idle' } as SaveState }
  );

  readonly canSave = computed(() => {
    const body = this.body().trim();
    const state = this.saveState();

    if (body.length === 0) return false;
    if (state.kind === 'saving' ||
        state.kind === 'unconfirmed') return false;

    // Không gửi lại y nguyên một bản nháp vừa được xác nhận.
    if (state.kind === 'saved' &&
        body === state.submittedBody) return false;

    return true;
  });

  readonly hasUnsavedChanges = computed(() => {
    const state = this.saveState();
    return state.kind === 'saved' &&
      this.body() !== state.submittedBody;
  });

  // Handler nêu ý định; không tự subscribe HTTP.
  requestSave(): void {
    if (!this.canSave()) return;

    this.saveRequests.next({
      noteId: this.noteId,
      body: this.body()
    });
  }

  private toFailure(
    error: unknown,
    command: SaveNoteCommand
  ): SaveState {
    // Chỉ vì hợp đồng của endpoint mẫu cam kết HTTP 400
    // là validation từ chối trước khi ghi dữ liệu.
    if (error instanceof HttpErrorResponse &&
        error.status === 400) {
      return {
        kind: 'rejected',
        message: 'Dữ liệu ghi chú không hợp lệ.'
      };
    }

    return {
      kind: 'unconfirmed',
      submittedBody: command.body
    };
  }
}
~~~

Để chạy ví dụ, ứng dụng phải cấu hình `provideHttpClient()`, API mẫu phải trả `{id,version}` và phải định nghĩa hợp đồng rõ cho HTTP 400. Đây là ví dụ **điều phối cục bộ**, chưa triển khai endpoint đối soát cho trạng thái `unconfirmed`.

### 6.5. Vì sao handler này thực sự nhỏ nhưng không hời hợt?

`requestSave()` chỉ làm ba việc có ý nghĩa tại ranh giới intent: kiểm tra `canSave` để tránh lệnh không hợp lệ rõ ràng trên UI, chụp snapshot bản nháp, và phát command. Các trách nhiệm còn lại nằm ngoài nó:

| Trách nhiệm | Nơi xử lý |
| --- | --- |
| DOM event `click` | Template |
| Ý định `requestSave` và snapshot | Handler |
| Một request đang chạy, bỏ các click khác | RxJS `exhaustMap` |
| Gọi API ghi | `NotesApi` |
| Xử lý success/rejected/unconfirmed | Pipeline inner + hàm phân loại |
| Có được phép lưu không | Signal `computed(canSave)` |
| Có sửa text sau khi bấm Lưu không | `hasUnsavedChanges` dựa trên snapshot đã xác nhận |
| Hiển thị trạng thái | `@switch(saveState().kind)` |
| Cleanup subscription | `toSignal` theo lifecycle component |

`exhaustMap` là tuyến phòng vệ thứ hai ngoài disabled button: click liên tiếp khi inner vẫn hoạt động sẽ không gây một PUT thứ hai từ pipeline. Tuy nhiên nó **không** ngăn request từ tab khác hoặc phiên khác, không thay thế idempotency server và không tự bảo đảm tính đúng đắn của version khi hai client đồng thời sửa một ghi chú.

### 6.6. Chỉnh sửa trong lúc lưu là một tác vụ mới, không làm thay đổi command cũ

Giả sử người dùng lưu `"Bản A"`, rồi gõ tiếp thành `"Bản B"` trước khi HTTP trả.

1. Command được phát ban đầu mang `submittedBody: "Bản A"`.
2. Nút Lưu bị vô hiệu hóa trong `saving`; user vẫn được nhập `"Bản B"`.
3. Server trả success cho A; state `saved` ghi nhận **A**.
4. `hasUnsavedChanges()` thấy body hiện tại B khác A nên hiển thị “Có thay đổi mới chưa lưu” và `canSave()` trở thành true.
5. Click Lưu sau đó tạo **command mới** mang B.

Nếu ngay khi A thành công, handler tự đặt `bodyControl.setValue(savedBody)`, nó có thể **ghi đè phần user đã sửa trong lúc chờ**. Vì vậy phân biệt **snapshot đang gửi** và **giá trị editor hiện hành** là phần quan trọng của thiết kế.

### 6.7. Khi kết quả ghi không rõ, không tự retry bằng intent mới

Trạng thái `unconfirmed` vô hiệu hóa lệnh Lưu mới vì timeout không chứng minh PUT trước đã thất bại. Trong ứng dụng thật, có thể cần command `checkSaveStatus()`, `version/operationId` và API đọc để đối soát. Chỉ cho phép gửi lại theo hợp đồng idempotency/optimistic locking của backend.

**Không dùng `catchError(() => of({kind:'saved'}))`**, không báo thành công bằng `finalize` và không tự tạo ID nghiệp vụ mới chỉ vì HTTP mất phản hồi. Cách event handler được đặt tên và tổ chức giúp không trộn khái niệm “người dùng yêu cầu lưu” với “server đã lưu”.

## 7. Lựa chọn flattening operator theo **ý định**, không theo thói quen

Handler có thể rất đơn giản trong khi chính sách xử lý command vẫn khác nhau theo nghiệp vụ. RxJS cung cấp bốn toán tử quen thuộc cho higher-order Observables:

| Ý định / nghiệp vụ | Toán tử thường phù hợp | Hành vi đối với command mới |
| --- | --- | --- |
| “Tìm theo từ khóa **mới nhất**” | `switchMap` | Hủy subscription inner cũ, chỉ giữ dữ liệu từ truy vấn mới |
| “Gửi các thay đổi tuần tự theo đúng thứ tự” | `concatMap` | Xếp hàng command sau, đợi command trước hoàn tất |
| “Xử lý nhiều tác vụ độc lập có thể song song” | `mergeMap` | Cho chạy đồng thời theo policy |
| “Đang gửi form thì đừng nhận click trùng” | `exhaustMap` | Bỏ command mới trong khi inner chưa hoàn tất |

**Chọn theo ngữ nghĩa command** quan trọng hơn việc bắt mọi nút trong ứng dụng dùng cùng một operator.

### 7.1. Tìm kiếm: “giá trị mới nhất thắng”

~~~ts
const searchState$ = queryChanged$.pipe(
  switchMap(query =>
    api.search(query).pipe(
      map(results => ({
        kind: 'success' as const,
        query,
        results
      })),
      startWith({
        kind: 'loading' as const,
        query
      }),
      catchError(() => of({
        kind: 'error' as const,
        query
      }))
    )
  )
);
~~~

Ở đây query mới làm response query cũ trở nên không còn liên quan; `switchMap` hợp lý. Nhưng **unsubscribe HTTP ở client không có nghĩa backend đã hoàn tác request**. Với GET đọc, đây thường là cách chấp nhận được. Với POST ghi, phải thận trọng hơn.

### 7.2. Lưu liên tiếp các thay đổi: “không được bỏ command hợp lệ”

~~~ts
const saved$ = changesAccepted$.pipe(
  concatMap(command => api.appendChange(command))
);
~~~

Nếu mọi thay đổi đều phải được lưu đúng thứ tự, `concatMap` xếp hàng. Tuy nhiên hàng đợi có thể tăng nếu người dùng phát event nhanh hơn khả năng xử lý; với editor cần autosave, có thể **gộp những thay đổi chưa gửi theo chính sách nghiệp vụ**, thay vì append mọi lần gõ.

### 7.3. Tác vụ độc lập: “có thể cùng chạy”

~~~ts
const downloads$ = downloadRequested$.pipe(
  mergeMap(file => api.download(file.id), 3)
);
~~~

`mergeMap(..., 3)` giới hạn tối đa ba inner đồng thời. Tác vụ hoàn thành có thể **không cùng thứ tự** với lúc nhận command. Nếu UI cần ghép kết quả vào đúng hàng, mang `file.id` theo kết quả, không phụ thuộc thứ tự phát.

### 7.4. Nhấn Lưu: “một operation đang chạy”

~~~ts
const saveResult$ = saveRequests$.pipe(
  exhaustMap(command => api.save(command))
);
~~~

`exhaustMap` bỏ request mới trong lúc request trước còn hoạt động. Điều này phù hợp với **tránh submit trùng trong một form**. Nhưng nếu user cần gửi nhiều lệnh độc lập hợp lệ, `exhaustMap` **có thể làm mất intent**; khi đó phải chọn một policy khác hoặc tổ chức concurrency theo entity ID.

### 7.5. Đặt `catchError` trong inner để luồng event không chết

~~~ts
const outcomes$ = saveRequests$.pipe(
  exhaustMap(command =>
    api.save(command).pipe(
      map(result => ({
        kind: 'saved' as const,
        result
      })),
      catchError(() => of({
        kind: 'unconfirmed' as const,
        command
      }))
    )
  )
);
~~~

Nếu inner trả lỗi và không được xử lý, toàn bộ pipeline `saveRequests$` có thể kết thúc bằng error; click tiếp theo không còn được nghe. Chuyển lỗi của **từng operation** thành state ở inner giúp outer vẫn sống. Tuy nhiên `unconfirmed` ở đây là một chính sách bảo thủ; để phân loại `rejected` hay `unconfirmed` cần hợp đồng API như mục 6.

## 8. Handler, Signal và `effect`: đừng dùng effect làm command bus

Angular `effect` phù hợp với việc đồng bộ state tới hệ thống ngoài, instrumentation hoặc side effect cần dựa trên dependency. Nhưng effect **không phải cơ chế phát command đảm bảo xử lý từng event người dùng**.

### 8.1. Anti-pattern: click đổi Signal rồi effect tự gửi HTTP

~~~ts
readonly shouldSave = signal(false);

constructor() {
  effect(() => {
    if (this.shouldSave()) {
      this.api.save(this.currentDraft()).subscribe();
    }
  });
}

requestSave(): void {
  this.shouldSave.set(true);
}
~~~

Các vấn đề:

- Bấm Lưu lần hai khi `shouldSave()` đã là true có thể **không tạo thay đổi Signal** để effect chạy lại.
- Effect có thể vô tình track `currentDraft()`; sửa text khi `shouldSave` vẫn true có thể làm effect **gửi thêm HTTP ngoài ý định click**.
- `subscribe()` trong effect không tự có chính sách cleanup của từng inner.
- Rất khó phân biệt “yêu cầu lưu được phát” với “request đã bắt đầu/hoàn tất”.
- Không thể dùng effect như bộ hàng đợi chắc chắn ghi nhận mọi lần click liên tiếp, vì scheduling và việc gom các thay đổi của Signal không có hợp đồng bảo toàn từng event.

Giải pháp: event handler phát một command vào **stream sự kiện có chủ sở hữu** hoặc gọi một method state owner; pipeline điều phối lưu, còn Signal phản ánh kết quả.

### 8.2. Không biến `computed` thành nơi gửi side effect

~~~ts
// Anti-pattern: computed là phép dẫn xuất, không phải event handler.
readonly saveLabel = computed(() => {
  if (this.saveRequested()) {
    this.api.save(this.currentDraft()).subscribe();
  }
  return 'Lưu';
});
~~~

`computed` có cơ chế memoization/lazy evaluation, được dùng để **tính giá trị**. Nếu không ai đọc, callback có thể chưa chạy; nếu dependency đổi, có thể tính lại. Không có bảo đảm “một click tạo đúng một request” từ computed.

### 8.3. Để source of truth có một chủ sở hữu

Một dấu hiệu cần refactor là handler tự cập nhật cả `isSaving`, `isSaved`, `error`, `lastSavedVersion` bằng những assignment độc lập:

~~~ts
// Có thể tạo tổ hợp mâu thuẫn nếu lỗi hoặc request chồng lấp.
this.isSaving.set(false);
this.isSaved.set(true);
this.error.set('Không kết nối được');
~~~

Thay vì nhiều boolean, dùng một union state:

~~~ts
type SaveState =
  | { kind: 'idle' }
  | { kind: 'saving'; requestId: string }
  | { kind: 'saved'; version: number }
  | { kind: 'failed'; message: string };
~~~

Union state khiến những nhánh như “đang lưu **và** đã thành công **và** có lỗi” không thể biểu diễn tùy tiện cùng lúc. Nếu vẫn có những trục state độc lập (ví dụ dirty editor và remote save), giữ chúng tách theo **ý nghĩa**, rồi tạo ViewModel bằng `computed`.

## 9. Ranh giới giữa UI intent và NgRx action

Với state cục bộ, Signals và một command stream có thể đủ. Với workflow lan qua nhiều feature, cần undo, audit, cache toàn ứng dụng hoặc phối hợp nhiều hiệu ứng, NgRx có thể cung cấp một state owner tập trung hơn.

### 9.1. Action mô tả yêu cầu, không mô tả việc đã hoàn tất

~~~ts
import { createAction, props } from '@ngrx/store';

export const noteSaveRequested = createAction(
  '[Note Editor] Save Requested',
  props<{ noteId: string; body: string }>()
);

export const noteSaveSucceeded = createAction(
  '[Notes API] Save Succeeded',
  props<{ noteId: string; version: number }>()
);

export const noteSaveUnconfirmed = createAction(
  '[Notes API] Save Unconfirmed',
  props<{ noteId: string }>()
);
~~~

**Chữ “Requested” và “Succeeded” không thể dùng thay nhau**. Action yêu cầu mang ý định và snapshot. Action kết quả mang thông tin thực sự nhận được từ API. Tên action nên phản ánh sự kiện theo nguồn gốc rõ ràng.

### 9.2. Handler dispatch một action có kiểu

~~~ts
requestSave(): void {
  if (!this.canSave()) return;

  this.store.dispatch(noteSaveRequested({
    noteId: this.noteId,
    body: this.body()
  }));
}
~~~

Template vẫn là:

~~~html
<button type="button"
        [disabled]="!canSave()"
        (click)="requestSave()">
  Lưu
</button>
~~~

Nếu sau này endpoint đổi hoặc thêm đối soát, template không phải đổi. NgRx Effect sẽ xử lý I/O; reducer lưu state; selector tạo `canSave` và thông báo hiển thị. Không dispatch action `noteSaveSucceeded` từ click handler vì điều đó tự khẳng định thành công trước khi API trả kết quả.

### 9.3. Effect sở hữu async policy; reducer thuần

~~~ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, exhaustMap, map, of } from 'rxjs';

@Injectable()
export class NoteEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(NotesApi);

  readonly save$ = createEffect(() =>
    this.actions$.pipe(
      ofType(noteSaveRequested),
      exhaustMap(({ noteId, body }) =>
        this.api.save({ noteId, body }).pipe(
          map(result => noteSaveSucceeded({
            noteId,
            version: result.version
          })),
          catchError(() => of(noteSaveUnconfirmed({ noteId })))
        )
      )
    )
  );
}
~~~

`exhaustMap` ở đây áp dụng **toàn bộ stream action lưu** mà Effect thấy. Nó phù hợp nếu chỉ có một form lưu thuộc phạm vi Effect và mọi lệnh save khác trong lúc một lệnh chạy đều phải bị bỏ. Nếu ứng dụng có nhiều ghi chú độc lập cùng có thể lưu, cách dùng `exhaustMap` toàn cục có thể **làm mất lệnh của ghi chú khác**. Khi đó cần điều phối theo key `noteId` hoặc chọn concurrency policy khác.

Một reducer có thể được khai báo:

~~~ts
import { createReducer, on } from '@ngrx/store';

interface NoteSaveSlice {
  kind: 'idle' | 'saving' | 'saved' | 'unconfirmed';
  noteId: string | null;
  version: number | null;
}

const initialState: NoteSaveSlice = {
  kind: 'idle',
  noteId: null,
  version: null
};

export const noteSaveReducer = createReducer(
  initialState,
  on(noteSaveRequested, (state, { noteId }) => ({
    ...state,
    kind: 'saving' as const,
    noteId
  })),
  on(noteSaveSucceeded, (state, { noteId, version }) => ({
    ...state,
    kind: 'saved' as const,
    noteId,
    version
  })),
  on(noteSaveUnconfirmed, (state, { noteId }) => ({
    ...state,
    kind: 'unconfirmed' as const,
    noteId
  }))
);
~~~

**Giới hạn ví dụ:** nếu action lưu thứ hai bị `exhaustMap` bỏ qua nhưng reducer vẫn nhận `noteSaveRequested` và chuyển state thành `saving` cho note thứ hai, state có thể **không khớp với request thực sự được xử lý**. Trong sản phẩm thật cần **chặn command ở nguồn/guard dựa trên state hoặc phát action Accepted/Started từ Effect** và đối chiếu operation ID khi nhận kết quả. Reducer trên chỉ là minh họa nguyên tắc tách intent/result, không phải workflow đa-note hoàn chỉnh.

### 9.4. Không nhầm local state và global state

| Tình huống | Owner hợp lý |
| --- | --- |
| Mở/đóng panel, chọn tab cục bộ | Signal trong component |
| Bộ lọc local của một danh sách đang có dữ liệu | Signal + `computed` hoặc feature-local facade |
| Form đang chỉnh sửa, text chưa submit | `FormControl`/local Signal |
| Lưu bản nháp một form với concurrency rõ | Command RxJS + API + Signal state |
| Cùng workflow lưu ở nhiều route/component | Facade/feature store hoặc NgRx tùy độ phức tạp |
| Dữ liệu server dùng chung, phải cache/invalidate | Feature owner, data service hoặc NgRx |

Đừng đưa mọi click vào NgRx chỉ vì dự án có Store; cũng đừng ép một workflow chia sẻ phức tạp vào một component khi nhiều consumer phải nhận cùng state. **Phạm vi sở hữu** quyết định công cụ, còn handler vẫn nên nói lên ý định.

## 10. Ngữ nghĩa “người dùng muốn gì” trong các tương tác thường gặp

Không phải mọi click đều là một command gửi server. Dưới đây là những cách định nghĩa intent sao cho template không phải biết implementation:

| Tương tác | Handler có tên ý định | Owner/policy |
| --- | --- | --- |
| Chọn tab | `selectTab('details')` | Local Signal thay active tab |
| Mở panel | `openFilters()` | Local state mở panel |
| Chọn sản phẩm | `selectProduct(product.id)` | Kiểm tra ID hợp lệ, cập nhật selection |
| Đổi bộ lọc | `changeFilter('available')` | State owner tính visible list |
| Đổi từ khóa | `changeQuery(text)` hoặc `FormControl.valueChanges` | Filter local hoặc RxJS search pipeline |
| Click Lưu | `requestSave()` | Snapshot, concurrency, remote state |
| Click Xóa | `requestDelete(id)` | Chính sách xác nhận, quyền, HTTP, đối soát |
| Bỏ chỉnh sửa | `cancelEditing()` | Khôi phục snapshot/đóng phiên theo domain |
| Nhấn Thử lại | `retryLoad()` hoặc `checkOperationStatus()` | Phân biệt đọc lại với gửi lại thao tác ghi |
| Click Tải thêm | `loadNextPage()` | Cursor/page owner; chặn tải trùng |

### 10.1. Intent cần đủ thông tin, không nên lặp lại toàn bộ state

Nếu đã có `selectedProductId` làm state cục bộ, handler `selectProduct(id)` chỉ cần ID. Không cần truyền cả mảng sản phẩm, bộ lọc, tình trạng loading và DOM event vào payload chỉ để thay selection.

Ngược lại, một command bất đồng bộ cần biết **snapshot nào được chấp nhận**. Chỉ gửi `{type:'save'}` rồi để Effect đọc một đối tượng mutable từ component về sau có thể làm sai thời điểm dữ liệu. Với thao tác ghi, payload thường nên chứa entity ID, giá trị cần ghi và nếu cần một operation ID/version.

### 10.2. Xác nhận xóa có hai ý định khác nhau

Một quy trình xóa thường có **hai bước về ý định**:

~~~ts
requestDelete(id: string): void {
  this.dialogState.openDeleteConfirmation(id);
}

confirmDelete(): void {
  this.deleteCommands.confirm(this.dialogState.pendingId());
}

cancelDelete(): void {
  this.dialogState.closeConfirmation();
}
~~~

Click biểu tượng thùng rác chỉ có nghĩa “muốn bắt đầu quy trình xóa”; không nhất thiết là “đã đồng ý xóa vĩnh viễn”. Nếu template gọi trực tiếp `api.delete(id)` trong click thùng rác, sau này khó thêm bước xác nhận và xử lý đúng những trạng thái còn chờ.

Ở ví dụ trên, `confirmDelete()` cần xử lý trường hợp pending ID không tồn tại theo hợp đồng: owner nên không cho xác nhận ID rỗng, còn template disabled nút tương ứng. Đừng dùng dấu `!` để che dữ liệu có thể null.

### 10.3. Phân biệt event user với external update

Một thay đổi state có thể đến từ:

- Người dùng thay bộ lọc.
- Dữ liệu server được refresh.
- Route parameter thay đổi.
- Quyền được cập nhật từ hệ thống xác thực.

Không phải tất cả đều là **ý định người dùng**. Handler `selectProduct(id)` thuộc nhánh user event; server trả danh sách mới thuộc nhánh external state update. Owner phải xử lý cả hai, ví dụ khi sản phẩm được chọn đã bị server xóa thì selection phải được vô hiệu hóa/đặt lại theo policy.

Không nên giả lập các cập nhật từ server bằng cách “gọi lại handler click” vì như vậy nhầm nguồn gốc và có thể kích hoạt analytics hoặc side effect dành riêng cho sự kiện người dùng.

## 11. UX và accessibility vẫn thuộc biên event handler

Việc tách handler không có nghĩa bỏ qua HTML semantics. Một ý định chỉ có thể được kích hoạt đúng nếu người dùng bàn phím, screen reader hoặc thiết bị cảm ứng cũng tiếp cận được control.

### 11.1. Dùng phần tử tương tác đúng nghĩa

~~~html
<button
  type="button"
  [disabled]="!canSave()"
  (click)="requestSave()">
  Lưu
</button>
~~~

Nút `button` cung cấp ngữ nghĩa tương tác/keyboard focus phù hợp hơn một `div (click)` không có role/tabindex/keyboard handler. Trong form, `type="button"` tránh submit ngoài ý muốn nếu handler không sử dụng cơ chế submit native.

Với submit chuẩn:

~~~html
<form [formGroup]="profileForm"
      (ngSubmit)="requestSave()">
  <label for="name">Tên</label>
  <input id="name" formControlName="name" />
  <button type="submit" [disabled]="!canSave()">Lưu</button>
</form>
~~~

`ReactiveFormsModule`/form directive quản lý submit event, nên không cần tự gọi `event.preventDefault()` khi dùng đúng cơ chế Angular Forms. Handler vẫn chỉ tên `requestSave()`. Khi form có thể submit bằng Enter, policy `canSave` và command owner phải bảo vệ cả tương tác đó, không chỉ disabled của nút.

### 11.2. Disabled button là phản hồi UI, không phải khóa đồng thời đáng tin cậy

Một component có thể hiển thị nút disabled trong lúc request chạy, nhưng các trường hợp khác vẫn có thể kích hoạt intent:

- Một callback khác gọi handler.
- Hai click được xử lý trước khi UI kịp cập nhật.
- Hai component khác nhau cùng sở hữu command.
- Hai tab browser gửi yêu cầu độc lập.

Vì vậy handler có thể guard `if (!canSave()) return;`, command stream có chính sách `exhaustMap`, và backend có bảo vệ transaction/idempotency cho nghiệp vụ ghi quan trọng. Ba tầng này **không thay thế nhau**.

### 11.3. Trạng thái thông báo phải xuất phát từ state thực

~~~html
@let view = saveState();
@switch (view.kind) {
  @case ('saving') {
    <p role="status">Đang lưu...</p>
  }
  @case ('saved') {
    <p role="status">Đã lưu phiên bản {{ view.version }}.</p>
  }
  @case ('unconfirmed') {
    <p role="alert">Chưa xác minh được kết quả.</p>
  }
}
~~~

Không hiển thị toast “Đã lưu thành công” ngay sau khi phát `saveRequests.next(command)` vì đó chỉ là **intent**, không phải **result**. Nếu cần toast sau success, tổ chức ở ranh giới nhận kết quả và có quy tắc tránh thông báo lặp khi component render lại.

### 11.4. Gửi telemetry theo đúng sự kiện

Có ít nhất hai sự kiện khác nhau:

- `save_requested`: người dùng đã chủ động yêu cầu.
- `save_succeeded`: server đã xác nhận kết quả.

Nếu analytics chạy ngay trong handler, nó có thể đếm các click bị guard hoặc bị bỏ bởi `exhaustMap` nếu đặt sai vị trí. Nếu analytics chạy mỗi lần computed được đánh giá, một ý định cũng có thể bị ghi lặp. Hãy xác định **điểm phát analytics** và ý nghĩa metric trước khi đặt side effect.

## 12. Kiểm thử local state và event handler theo đúng ranh giới

Một thiết kế intent-first cho phép test từng tầng riêng:

- **State owner:** đầu vào command → state/ViewModel nào?
- **Handler component:** tương tác có gọi đúng method command với payload đúng không?
- **RxJS command stream:** bao nhiêu HTTP thực sự được gửi khi nhiều intent đến?
- **HTTP integration:** success/error/cancellation được ánh xạ sang state gì?
- **Template:** control có xuất hiện/disabled/role đúng theo ViewModel không?

### 12.1. Unit test `CatalogLocalState` không cần render HTML

~~~ts
describe('CatalogLocalState', () => {
  it('lọc danh sách mà không làm mất selection', () => {
    const state = new CatalogLocalState();

    state.selectProduct('B');
    expect(state.vm().selectedName).toBe('Sách RxJS');

    state.changeFilter('available');

    expect(state.vm().cards.map(p => p.id)).toEqual(['A', 'C']);
    // Chọn B vẫn được giữ dù B tạm ẩn bởi filter.
    expect(state.vm().selectedName).toBe('Sách RxJS');
  });

  it('bỏ qua ID không tồn tại và toggle bất biến', () => {
    const state = new CatalogLocalState();

    state.selectProduct('UNKNOWN');
    expect(state.vm().selectedName).toBeNull();

    state.toggleFavorite('A');
    expect(state.vm().favoriteCount).toBe(1);
    expect(state.vm().cards.find(p => p.id === 'A')?.favorite)
      .toBeTrue();

    state.toggleFavorite('A');
    expect(state.vm().favoriteCount).toBe(0);

    state.toggleFavorite('UNKNOWN');
    expect(state.vm().favoriteCount).toBe(0);
  });
});
~~~

Ở đây `CatalogLocalState` không inject dependency nào nên có thể được khởi tạo trực tiếp trong unit test. Nếu nó có `inject(...)` hoặc constructor cần dependency, dùng `TestBed.configureTestingModule` và provider/fake phù hợp.

### 12.2. Test handler thực sự phát intent khi người dùng click

~~~ts
import { TestBed } from '@angular/core/testing';

it('click Chọn truyền đúng ID tới state owner', () => {
  TestBed.configureTestingModule({
    imports: [CatalogPageComponent]
  });

  const fixture = TestBed.createComponent(CatalogPageComponent);
  const owner = fixture.debugElement.injector.get(CatalogLocalState);
  const select = spyOn(owner, 'selectProduct').and.callThrough();

  fixture.detectChanges();

  const button = (fixture.nativeElement as HTMLElement)
    .querySelector('article button') as HTMLButtonElement;

  button.click();
  fixture.detectChanges();

  expect(select).toHaveBeenCalledOnceWith('A');
  expect(owner.vm().selectedName).toBe('Sách Angular');
});
~~~

Test này có chủ đích nhỏ: nút **Chọn** của sản phẩm A đã chuyển đúng ID đến owner. Nó **không test HTTP** vì việc chọn sản phẩm ở ví dụ hiện chỉ đổi state cục bộ.

Trong codebase có refactor markup thường xuyên, có thể đặt thuộc tính/semantic selector ổn định hoặc ưu tiên query theo accessible role/name thông qua test utility phù hợp. Không nên gắn mọi test nghiệp vụ với vị trí nút thứ nhất/thứ hai trong DOM nếu có thể test trực tiếp logic owner.

### 12.3. Kiểm thử rằng handler không tự tạo HTTP

Với `NoteEditorComponent`, có thể spy API service:

~~~ts
const saveSpy = spyOn(api, 'save').and.returnValue(
  of({ id: 'note-101', version: 2 })
);

component.bodyControl.setValue('Bản nháp');
component.requestSave();

expect(saveSpy).toHaveBeenCalledOnceWith({
  noteId: 'note-101',
  body: 'Bản nháp'
});
~~~

Đoạn này minh họa assertion tại **ranh giới API**, không phải một test TestBed độc lập vì `api` và `component` cần được tạo qua fixture/provider trước đó. Nó kiểm tra payload snapshot. Nếu muốn test đúng “handler chỉ phát command”, có thể tách command owner thành collaborator và spy vào `requestSave` của collaborator; còn HTTP/cancellation được kiểm tra ở tầng pipeline riêng.

### 12.4. HTTP integration: một lệnh đang chạy, snapshot cũ không bị thay thế

~~~ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

it('không gửi PUT trùng khi đang lưu và giữ snapshot', () => {
  TestBed.configureTestingModule({
    imports: [NoteEditorComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const fixture = TestBed.createComponent(NoteEditorComponent);
  const component = fixture.componentInstance;
  const httpMock = TestBed.inject(HttpTestingController);

  component.bodyControl.setValue('Bản A');
  component.requestSave();

  const first = httpMock.expectOne('/api/notes/note-101');
  expect(first.request.method).toBe('PUT');
  expect(first.request.body).toEqual({ body: 'Bản A' });
  expect(component.saveState().kind).toBe('saving');

  // Người dùng sửa tiếp nhưng operation A vẫn là snapshot A.
  component.bodyControl.setValue('Bản B');
  component.requestSave(); // Bị guard vì request A còn chạy.
  httpMock.expectNone('/api/notes/note-101');

  first.flush({ id: 'note-101', version: 2 });

  expect(component.saveState().kind).toBe('saved');
  expect(component.hasUnsavedChanges()).toBeTrue();
  expect(component.canSave()).toBeTrue();

  // Người dùng chủ động yêu cầu lưu phần mới.
  component.requestSave();
  const second = httpMock.expectOne('/api/notes/note-101');
  expect(second.request.body).toEqual({ body: 'Bản B' });
  second.flush({ id: 'note-101', version: 3 });

  expect(component.hasUnsavedChanges()).toBeFalse();
  fixture.destroy();
  httpMock.verify();
});
~~~

Test chứng minh **hai thao tác hợp lệ được gửi tuần tự**, không có PUT mới cho click trùng trong lúc đang lưu, và phần text người dùng gõ trong khi chờ không bị ghi đè bởi response của snapshot A.

### 12.5. HTTP lỗi không xác định kết quả: không phát command mới một cách mù quáng

~~~ts
it('đưa lỗi transport vào unconfirmed và khóa lệnh lưu mới', () => {
  TestBed.configureTestingModule({
    imports: [NoteEditorComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const fixture = TestBed.createComponent(NoteEditorComponent);
  const component = fixture.componentInstance;
  const httpMock = TestBed.inject(HttpTestingController);

  component.bodyControl.setValue('Bản A');
  component.requestSave();

  const request = httpMock.expectOne('/api/notes/note-101');
  request.flush(
    { message: 'Unreachable' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  expect(component.saveState().kind).toBe('unconfirmed');
  expect(component.canSave()).toBeFalse();

  component.requestSave();
  httpMock.expectNone('/api/notes/note-101');

  fixture.destroy();
  httpMock.verify();
});
~~~

HTTP 503 trong ví dụ **không xác minh request đã hay chưa ghi dữ liệu**. Test khẳng định component không tự tạo thao tác mới có khả năng gây ghi trùng. Đây là kiểm thử policy phía client; vẫn cần backend cung cấp đối soát/idempotency nếu nghiệp vụ có rủi ro cao.

### 12.6. Marble test: `exhaustMap` có bỏ đúng click trùng không?

~~~ts
import { exhaustMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('chỉ nhận intent khi không có operation đang chạy', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  const accepted: string[] = [];

  scheduler.run(({ hot, cold, expectObservable }) => {
    // A tại frame 1, B tại frame 3, C tại frame 9.
    const intents$ = hot('-a-b-----c---|', {
      a: 'A', b: 'B', c: 'C'
    });

    const outcomes$ = intents$.pipe(
      exhaustMap(command => {
        accepted.push(command);
        return cold('---x|', { x: command });
      })
    );

    // Inner A: value frame 4, complete frame 5.
    // B frame 3 bị bỏ. Inner C: value frame 12, complete 13.
    expectObservable(outcomes$).toBe('----a-------c|', {
      a: 'A',
      c: 'C'
    });
  });

  expect(accepted).toEqual(['A', 'C']);
});
~~~

Với `exhaustMap`, event B không gọi projection nên không được nhận. Đây là hành vi **có chủ đích** đối với click Lưu trùng, nhưng có thể là lỗi nếu B là một tác vụ nghiệp vụ độc lập đáng lẽ phải được xử lý. Test cần xuất phát từ yêu cầu, không chỉ từ tên operator.

### 12.7. Destroy component hủy HTTP đang chờ ở client

~~~ts
it('cleanup request khi owner component bị destroy', () => {
  TestBed.configureTestingModule({
    imports: [NoteEditorComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const fixture = TestBed.createComponent(NoteEditorComponent);
  const component = fixture.componentInstance;
  const httpMock = TestBed.inject(HttpTestingController);

  component.requestSave();
  const pending = httpMock.expectOne('/api/notes/note-101');
  expect(pending.cancelled).toBeFalse();

  fixture.destroy();
  expect(pending.cancelled).toBeTrue();

  httpMock.verify({ ignoreCancelled: true });
});
~~~

`toSignal` được tạo trong component và có cleanup mặc định theo owner. Test chỉ chứng minh **HTTP phía client không còn đang chờ**. Nó không chứng minh server chưa nhận PUT hoặc đã rollback transaction.

## 13. Những anti-pattern cần tránh khi thiết kế handler

| Dấu hiệu | Vì sao nguy hiểm | Hướng refactor |
| --- | --- | --- |
| Template gọi HTTP trực tiếp trong `(click)` | UI biết implementation và subscription | Handler phát command, service/pipeline xử lý |
| Một handler vừa validate, subscribe, toast, navigate, sửa 5 boolean | Khó đọc, lỗi/teardown phân tán | Tách state owner, async flow và ViewModel |
| Handler nhận toàn bộ `MouseEvent` để tìm entity ID | Domain bị phụ thuộc DOM | Truyền ID/value đã có |
| Handler truyền nguyên reference mutable của form vào async flow | Snapshot có thể thay đổi khi HTTP đang chờ | Chụp payload immutable đúng lúc nhận intent |
| Handler gọi `subscribe()` mỗi lần click | Không có concurrency/cancel policy chung | Một command stream và flattening phù hợp |
| Gọi `set(isSaving=true)` rồi `set(saved=true)` ngay trong click | Nhầm request với kết quả | Chuyển state theo outcome thật |
| `switchMap` cho thao tác ghi quan trọng mà không phân tích server | Hủy client không hoàn tác commit | Operator theo domain, idempotency/đối soát |
| `exhaustMap` toàn cục với nhiều entity độc lập | Làm mất command hợp lệ của entity khác | Concurrency theo key hoặc policy khác |
| `catchError` ở ngoài command stream lâu sống | Một HTTP lỗi có thể kết thúc toàn stream | Bắt lỗi trong inner khi cần tiếp tục |
| `finalize` báo success | Chạy cả lúc error/unsubscribe | Success chỉ từ response/event nghiệp vụ |
| Dùng `effect` để bắt mọi click qua một boolean Signal | Có thể bỏ event hoặc chạy lại do dependency khác | Event/command stream có owner |
| Dùng `computed` để gọi HTTP | Dẫn xuất bị trộn side effect và scheduling | Pure computed; I/O ở workflow/Effect |
| Hai chủ sở hữu cùng mutate một state | Khó dự đoán nguồn sự thật | Xác định một owner và API intent rõ ràng |
| Bỏ kiểm tra hợp lệ ở backend vì nút disabled | UI không phải lớp bảo vệ tin cậy | Backend vẫn validate và authorization |
| Không có error/unconfirmed state | Mất phản hồi bị hiểu thành “chưa làm gì” | Union state và cơ chế đối soát |
| Test chỉ thấy nút hiển thị | Không kiểm chứng request count hoặc snapshot | Unit owner + marble + HTTP integration |
| Chuyển mọi local click thành global action không cần thiết | Tăng coupling và boilerplate | Dùng Signal local nếu phạm vi nhỏ |
| Đẩy toàn bộ workflow vào một service rồi handler một dòng | Chỉ chuyển vị trí code xấu | Thiết kế owner, command, state và kết quả rõ |

### 13.1. Một dấu hiệu dễ thấy khi review template

~~~html
<!-- Dấu hiệu cần refactor: mỗi event tự sửa nhiều field. -->
<button (click)="selected = p; open = true; error = null">
  Chọn
</button>
~~~

Thay bằng:

~~~html
<button type="button" (click)="selectProduct(p.id)">
  Chọn
</button>
~~~

Và để state owner quyết định lựa chọn ấy có hợp lệ hay có cần mở panel không. Nếu hành động “chọn và mở panel” là một ý định duy nhất trong nghiệp vụ, tên có thể là `openProductDetails(id)` thay vì hai lệnh giao diện không liên kết.

### 13.2. Review không nên chỉ đếm số dòng handler

Không có quy tắc “event handler tối đa ba dòng”. Một handler bốn dòng để:

1. Kiểm tra state có cho phép command không.
2. Đọc ID.
3. Chụp snapshot.
4. Phát command.

có thể rõ và an toàn hơn một handler một dòng gọi đến service chứa hàng trăm dòng nested subscribe. **Độ rõ nghĩa và khả năng kiểm thử của ranh giới** mới là tiêu chí chính.

## 14. Bài tập vận dụng

Các bài dưới đây là **tình huống độc lập**. Không cộng dồn thời điểm, kết quả hay dữ liệu giữa các bài. Mỗi bài có đủ giả định để tự giải trước khi xem đáp án.

### 14.1. Bài A — Refactor handler hoàn thành công việc

Giả định `Task` có `id`, `title`, `done`. API nhận PATCH để đánh dấu hoàn thành và trả `{id, done: true}` khi thành công. Component ban đầu:

~~~ts
class TaskListComponent {
  tasks: Task[] = [];
  busy = false;
  error = '';

  complete(task: Task): void {
    this.busy = true;
    this.error = '';

    this.api.complete(task.id).subscribe({
      next: result => {
        task.done = true;
        this.busy = false;
        this.toast.success('Đã hoàn thành');
      },
      error: () => {
        this.busy = false;
        this.error = 'Không thể hoàn thành';
      }
    });
  }
}
~~~

~~~html
@for (task of tasks; track task.id) {
  <button (click)="complete(task)"
          [disabled]="busy">
    Đánh dấu hoàn thành
  </button>
}
~~~

**Yêu cầu:**

1. Chỉ ra tối thiểu năm vấn đề về payload, mutation, đồng thời, cleanup, trạng thái và UI.
2. Đề xuất tên handler biểu đạt intent và payload tối thiểu.
3. Phân biệt trạng thái yêu cầu và trạng thái backend xác nhận.
4. Nếu nhiều task khác nhau được phép hoàn thành song song nhưng **một task không được submit trùng**, có nên dùng một `exhaustMap` toàn cục không?
5. Viết ba test cho handler, policy chống gửi trùng và mapping kết quả.

### 14.2. Bài B — Chọn toán tử theo ý định

Một nguồn command nhận:

| Command | Thời điểm đến |
| --- | ---: |
| A | 0 ms |
| B | 80 ms |
| C | 400 ms |

Mỗi HTTP request **bắt đầu** tại thời điểm một inner được subscribe và mất đúng **300 ms** để phát một response thành công rồi complete. Không có lỗi, không có delay khác.

**Yêu cầu:** trong bốn trường hợp **độc lập** dùng `switchMap`, `concatMap`, `mergeMap` (không giới hạn concurrency), `exhaustMap`, hãy liệt kê **những command được bắt đầu**, **những response đến được subscriber cuối**, và **thời điểm** tương ứng.

Sau đó chọn operator cho: tìm kiếm live, ghi thay đổi phải giữ thứ tự, tải nhiều ảnh độc lập và chặn double-submit.

### 14.3. Bài C — Local state có bộ lọc

Cho ba sản phẩm:

~~~ts
const products: Product[] = [
  { id: 'A', name: 'Sách Angular', available: true },
  { id: 'B', name: 'Sách RxJS', available: false },
  { id: 'C', name: 'Sách NgRx', available: true }
];
~~~

State ban đầu có filter `all`, selectedId `null`, favorites rỗng.

1. Sau `selectProduct('B')`, `changeFilter('available')`, danh sách hiển thị những ID nào?
2. Theo quy tắc được **mô tả trong bài**, selectedId có bị xóa khi B bị filter ẩn không? Vì sao?
3. Sau `toggleFavorite('A')` hai lần, favoriteCount bằng bao nhiêu?
4. Khi `selectProduct('UNKNOWN')`, state nào cần được giữ?
5. Viết một handler một dòng cho nút chọn C và một unit test trực tiếp state owner.

### 14.4. Bài D — Snapshot lưu trong khi người dùng tiếp tục nhập

Một ghi chú đang chứa `"A"`. Người dùng thực hiện:

1. Bấm Lưu, gửi operation với snapshot `"A"`.
2. Trong khi request còn chờ, sửa form thành `"B"`.
3. Bấm Lưu lần nữa khi request A chưa xong.
4. Server xác nhận A thành công.
5. Người dùng bấm Lưu thêm lần nữa.

Giả sử command stream dùng `exhaustMap`, nút Lưu bị chặn trong lúc đang saving, và API của A thành công theo hợp đồng.

**Yêu cầu:**

- Có bao nhiêu request được gửi ở mỗi bước?
- Request sau cùng mang snapshot nào?
- Vì sao không được cập nhật input từ response A bằng cách set text về `"A"`?
- Giao diện phải phân biệt `savedBody` với `currentBody` như thế nào?
- Nếu bước 4 thay bằng HTTP 503 không rõ server đã ghi hay chưa, có được mặc nhiên tạo request mới không?

### 14.5. Bài E — Output event của component con

Một hàng sản phẩm có nút “Chọn”. Parent cần ID sản phẩm, còn child đang phát toàn bộ `MouseEvent`. Hãy thiết kế lại bằng Angular `input.required` và `output`:

1. Output phát kiểu gì?
2. Component cha nhận sự kiện bằng biểu thức nào?
3. Component con có nên tự gọi `CatalogLocalState.selectProduct` của cha không?
4. Viết một test xác nhận click nút child phát đúng ID `'P9'`.

### 14.6. Bài F — Lỗi NgRx concurrency đa-entity

Một Effect lắng nghe `noteSaveRequested({noteId,body})` từ toàn bộ ứng dụng rồi dùng `exhaustMap`. Cùng lúc:

- Note `N1` bắt đầu lưu.
- Note `N2` gửi yêu cầu lưu trong khi N1 còn đang chờ.

**Yêu cầu:**

1. Intent của N2 có được Effect tiếp nhận để bắt đầu HTTP không?
2. Nếu reducer đánh dấu N2 là `saving` ngay khi thấy `noteSaveRequested`, có rủi ro gì?
3. Đề xuất cách điều phối cho phép N1 và N2 song song nhưng chống double-submit **cùng note**.
4. Nêu vai trò của `operationId` và kiểm tra kết quả trễ trong reducer.

### 14.7. Bài G — Đánh giá một thiết kế “handler một dòng”

Một team chuyển:

~~~ts
save(): void {
  this.api.validate(this.form.value).subscribe(...);
}
~~~

thành:

~~~ts
save(): void {
  this.saveService.doEverything(this.form);
}
~~~

Trong `doEverything`, service vẫn tạo nhiều nested subscribe, mutate trực tiếp FormGroup, retry vô hạn, tự navigate và tự hiển thị toast. **Có thể nói thiết kế đã tốt chỉ vì handler còn một dòng không?** Hãy liệt kê ranh giới cần sửa và cách kiểm thử để chứng minh việc refactor có giá trị.

### 14.8. Bài H — Thiết kế ma trận test

Với một màn hình chỉnh sửa tài liệu, hãy chia các test vào mức:

- Unit test state/mapper thuần.
- Component handler test.
- RxJS marble test.
- Angular HTTP integration test.
- Backend/integration test.

Các ràng buộc: nút Lưu không được phát PUT khi text trống; hai click khi đang lưu tạo tối đa một request client; response success mang version mới; timeout có thể có kết quả bất định; destroy hủy subscription phía client; server không được commit trùng khi retry đúng hợp đồng.

**Câu hỏi:** test nào nên đặt ở mức nào và vì sao việc chỉ kiểm tra nút disabled không đủ?

## 15. Gợi ý lời giải và tự đối chiếu

### 15.1. Đáp án bài A — Hoàn thành công việc

**Vấn đề chính:**

1. Handler nhận cả object `Task` khi chỉ cần `task.id`.
2. `task.done = true` mutate object trong mảng state có thể dùng chung.
3. `busy` là boolean toàn cục; một request của task A có thể chặn task B dù chúng độc lập.
4. Mỗi click tự subscribe nên thiếu policy chặn double-submit, hủy và lỗi đến muộn.
5. Khi một response đến muộn, nó có thể cập nhật state của một task đã bị remove hoặc thay thế.
6. Toast và error state có thể bị lẫn giữa các task.
7. Không có cleanup rõ ràng khi component bị destroy.
8. Không phân biệt thao tác do user yêu cầu với tác vụ đã được backend xác nhận.

Handler nên chuyển intent bằng ID:

~~~ts
requestComplete(taskId: string): void {
  this.taskCommands.completeRequested(taskId);
}
~~~

State owner/Effect nhận command và quyết định: entity có tồn tại không, đang xử lý chưa, có quyền không, cách gửi PATCH, mapping response, và trạng thái per-task. Ví dụ:

~~~ts
type TaskMutationState =
  | { kind: 'idle' }
  | { kind: 'completing'; taskId: string }
  | { kind: 'completed'; taskId: string }
  | { kind: 'unconfirmed'; taskId: string };
~~~

Nếu cần xử lý task A/B đồng thời nhưng chặn lặp cùng ID, không dùng một `exhaustMap` toàn cục. Hãy dùng **per-ID in-flight tracking** hoặc một workflow group theo key có cleanup, rồi chọn chính sách trong mỗi nhóm; backend vẫn phải xử lý idempotency/authorization phù hợp.

Ba test tiêu biểu: nút A gọi command với ID `A`; hai click cùng A khi request pending chỉ tạo một attempt; PATCH success cho A cập nhật A bất biến mà không làm thay đổi B. Bổ sung test lỗi/cancellation và phân biệt kết quả chưa xác định.

### 15.2. Đáp án bài B — Chính sách đồng thời

Giả định các command A, B, C là ba event **độc lập trong mỗi kịch bản**, mỗi inner bắt đầu lúc được subscribe và hoàn tất sau 300 ms.

| Operator | Request bắt đầu | Response đến subscriber cuối |
| --- | --- | --- |
| `switchMap` | A: 0 ms; B: 80 ms; C: 400 ms | B: 380 ms; C: 700 ms — A bị unsubscribe tại 80 ms |
| `concatMap` | A: 0 ms; B: 300 ms; C: 600 ms | A: 300 ms; B: 600 ms; C: 900 ms |
| `mergeMap` | A: 0 ms; B: 80 ms; C: 400 ms | A: 300 ms; B: 380 ms; C: 700 ms |
| `exhaustMap` | A: 0 ms; C: 400 ms — B bị bỏ | A: 300 ms; C: 700 ms |

**Lưu ý:** Khi nói “A bị unsubscribe” ở `switchMap`, ta chỉ biết kết quả A không được chuyển tiếp qua subscription ấy nữa. Nếu A là thao tác ghi, server có thể đã nhận và commit dù client hủy.

Lựa chọn hợp lý: tìm kiếm live dùng `switchMap`; các thay đổi bắt buộc giữ thứ tự dùng `concatMap`; tải nhiều ảnh độc lập dùng `mergeMap` có giới hạn concurrency; double-submit cùng form dùng `exhaustMap` trong đúng scope của form.

### 15.3. Đáp án bài C — Selection và filter

1. Filter `available` chỉ hiển thị **A, C**.
2. Theo chính sách của `CatalogLocalState`, selectedId **vẫn là B**, vì filter chỉ ẩn tạm phần tử chứ không xóa sản phẩm khỏi danh sách nguồn. `selectedName` vẫn là “Sách RxJS”.
3. Toggle A hai lần: favoriteCount trở về **0**.
4. Chọn `UNKNOWN` phải bị bỏ qua, giữ selection trước đó (hoặc `null` nếu chưa chọn gì).
5. Handler:

~~~ts
selectProduct(productId: string): void {
  this.localState.selectProduct(productId);
}
~~~

Một test:

~~~ts
it('lọc không xóa lựa chọn thuộc danh sách nguồn', () => {
  const state = new CatalogLocalState();
  state.selectProduct('B');
  state.changeFilter('available');

  expect(state.vm().cards.map(item => item.id)).toEqual(['A', 'C']);
  expect(state.vm().selectedName).toBe('Sách RxJS');
});
~~~

Nếu nghiệp vụ yêu cầu “khi filter ẩn selection thì phải bỏ chọn”, đó là **chính sách khác**, cần sửa state owner và test, không tùy tiện sửa template để giấu state.

### 15.4. Đáp án bài D — Snapshot trong lúc lưu

| Bước | Số request đã bắt đầu | Ý nghĩa |
| --- | ---: | --- |
| Lưu A | 1 | Command lưu snapshot A |
| Sửa text thành B | 1 | Form thay đổi, command A giữ nguyên |
| Click Lưu trong khi A còn pending | 1 | Guard/`exhaustMap` bỏ click trùng |
| Server xác nhận A | 1 | State saved(A), form vẫn là B |
| Click Lưu sau khi A hoàn tất | 2 | Operation mới mang snapshot B |

Không được set form text về A sau response nếu user đã gõ B, vì làm mất sửa đổi chưa lưu. Dùng hai giá trị **`submittedBody` của operation được xác nhận** và **`currentBody` của editor**; khi khác nhau, UI có thể báo có thay đổi mới chưa lưu.

Nếu A trả HTTP 503 không rõ kết quả, không mặc nhiên tạo operation mới. Cần trạng thái **unconfirmed** và cơ chế xác minh/version/operation ID theo backend; chỉ retry khi có hợp đồng idempotency phù hợp.

### 15.5. Đáp án bài E — Child phát output ID

~~~ts
import { Component, input, output } from '@angular/core';

@Component({
  selector: 'app-product-row',
  standalone: true,
  template: `
    <button type="button" (click)="choose()">
      Chọn {{ product().name }}
    </button>
  `
})
export class ProductRowComponent {
  readonly product = input.required<{ id: string; name: string }>();
  readonly selected = output<string>();

  choose(): void {
    this.selected.emit(this.product().id);
  }
}
~~~

Cha nhận bằng:

~~~html
<app-product-row
  [product]="product"
  (selected)="selectProduct($event)" />
~~~

Child chỉ cung cấp ID; cha/state owner quyết định selection. Một test:

~~~ts
it('click child phát ID P9', () => {
  TestBed.configureTestingModule({
    imports: [ProductRowComponent]
  });

  const fixture = TestBed.createComponent(ProductRowComponent);
  fixture.componentRef.setInput('product', {
    id: 'P9',
    name: 'Sản phẩm mẫu'
  });
  fixture.detectChanges();

  const emitted: string[] = [];
  const subscription =
    fixture.componentInstance.selected.subscribe(id => emitted.push(id));

  (fixture.nativeElement as HTMLElement)
    .querySelector('button')!.click();

  expect(emitted).toEqual(['P9']);
  subscription.unsubscribe();
  fixture.destroy();
});
~~~

Test không cần API/NgRx Store; output của child là một hợp đồng presentation có kiểu.

### 15.6. Đáp án bài F — NgRx đa-entity

1. Với `exhaustMap` **toàn cục**, action N2 đến khi inner của N1 còn chạy sẽ bị **bỏ qua** ở tầng Effect.
2. Reducer vẫn có thể đã xử lý `noteSaveRequested(N2)` và đặt state N2 thành saving, nhưng **không có request N2 nào đang chạy**. UI có thể kẹt saving.
3. Cần policy theo `noteId`, ví dụ một keyed command owner giữ tình trạng in-flight của từng ghi chú, hoặc một luồng group theo ID với `exhaustMap` **bên trong từng nhóm** và giải phóng nhóm khi không còn cần. Hai note ID khác nhau được phép chạy đồng thời, còn hai command cùng ID khi pending phải theo quy tắc chặn/xếp hàng được xác định. Nếu dùng `groupBy` cho stream sống lâu có key không giới hạn, phải có chính sách cleanup nhóm để tránh giữ tài nguyên.
4. `operationId` gắn vào action được chấp nhận và các action kết quả; reducer/selector chỉ áp dụng response cho operation còn hợp lệ với entity hiện hành. Điều này ngăn một kết quả cũ ghi đè state của thao tác mới.

Nếu dùng action `noteSaveRequested` làm dấu hiệu người dùng **đề nghị**, không tự đồng nghĩa với “request đã bắt đầu”. Một mô hình có action `noteSaveAccepted/Started` do owner phát khi thực sự bắt đầu operation sẽ rõ hơn, đặc biệt khi yêu cầu có thể bị từ chối/bỏ qua.

### 15.7. Đáp án bài G — Handler một dòng chưa đủ

**Không.** Chuyển nested subscribe, mutation và retry vô hạn sang `doEverything` chỉ đổi **vị trí**, không sửa **trách nhiệm**. Một refactor có giá trị cần:

- Command có kiểu và snapshot dữ liệu.
- Một state owner rõ, không mutate `FormGroup` từ nhiều nơi tùy tiện.
- Chính sách concurrency và teardown của HTTP.
- Phân loại validation/error/unknown theo hợp đồng.
- Retry hữu hạn, chỉ áp dụng khi API an toàn.
- Tách navigation và notification theo result đã xác nhận; không phát success từ click hoặc `finalize`.
- Test handler phát intent, test pipeline theo thời gian, test HTTP request count/payload và test domain state.

Handler một dòng chỉ là **biểu hiện bên ngoài của kiến trúc tốt**, không phải bằng chứng đủ.

### 15.8. Đáp án bài H — Ma trận kiểm thử

| Điều cần kiểm chứng | Mức test phù hợp |
| --- | --- |
| `canSave` false khi text trống, true khi hợp lệ | Unit test state/`computed` |
| Click Lưu gọi command với snapshot đúng | Component handler test hoặc spy command owner |
| Hai click khi request pending chỉ được nhận một operation | Marble `exhaustMap` + HTTP integration |
| Response success cập nhật version và saved snapshot | Unit state mapper + HTTP integration |
| HTTP timeout/lỗi chưa rõ chuyển `unconfirmed` | HTTP integration |
| Một lỗi không khiến stream intent chết vĩnh viễn | Marble/HTTP integration có bước retry theo operation mới hợp lệ |
| Destroy không còn subscription HTTP ở client | Angular fixture + `HttpTestingController.cancelled` |
| Server có idempotency và không double-commit | Backend/integration test với hai request cùng operation key, gồm cả concurrent requests |
| UI hiển thị thông báo error/unknown đúng role | Một số component/template TestBed tests |

Chỉ kiểm tra nút disabled không đủ vì handler có thể bị gọi bằng code, click có thể đến trước lần render tiếp theo, và request từ nơi khác vẫn tồn tại. Cần chính sách ở command owner và hợp đồng backend cho các tác vụ ghi có thể gây side effect trùng.

## 16. Checklist khi thiết kế một event handler Angular

| Câu hỏi review | Tiêu chí đạt |
| --- | --- |
| Người dùng đang muốn làm gì? | Tên handler nói rõ ý định, không tiết lộ chi tiết HTTP/Signal |
| Có truyền DOM event xuống domain không? | Ưu tiên ID/value/snapshot có kiểu, không truyền `MouseEvent` tùy ý |
| Payload có đủ cho đúng logical operation không? | Có entity ID, snapshot, version/operation ID khi cần |
| State chủ sở hữu là ai? | Component Signal, local facade, service hay NgRx rõ phạm vi |
| Handler có chứa nested subscribe không? | Không; async workflow có một owner và flattening policy |
| Có đang sửa nhiều boolean dễ mâu thuẫn không? | State union/ViewModel có ngữ nghĩa rõ |
| Intent có được phân biệt với kết quả thành công không? | Có requested/started/succeeded/failed/unknown đúng thời điểm |
| Có guard thao tác không hợp lệ không? | UI guard + owner invariant; backend vẫn validate |
| Nếu click liên tiếp thì sao? | Chọn `switchMap/concatMap/mergeMap/exhaustMap` theo nghiệp vụ |
| Nếu nhiều entity cùng thao tác thì sao? | Concurrency scope theo entity, không bỏ nhầm command |
| HTTP trả lỗi thì luồng event còn sống không? | `catchError` trong inner khi cần tiếp tục |
| Một response đến muộn có thể ghi đè state mới không? | Có operation ID/version hoặc chính sách hủy/kết quả hợp lệ |
| Người dùng sửa dữ liệu khi request chờ thì sao? | Snapshot cũ được giữ, input mới không bị response ghi đè |
| Component bị destroy thì sao? | Owner dọn subscription, không tự coi unsubscribe là success |
| Có tự retry thao tác ghi không? | Chỉ khi hợp đồng idempotency/đối soát cho phép |
| Template còn xử lý nghiệp vụ không? | Chủ yếu binding ViewModel và phát intent |
| Accessibility của control có đúng không? | Button/form semantics, disabled, role status/alert phù hợp |
| Telemetry có ghi đúng loại sự kiện không? | Không nhầm click/accepted/succeeded và không ghi từ computed |
| Đã test ở ranh giới rẻ nhất chưa? | Unit owner, handler test, marble, HTTP integration, backend theo nhu cầu |
| Có đang chỉ chuyển code phức tạp sang service? | Phân tách thật sự intent, policy, side effect và state |

**Kết luận:** Một event handler tốt trong Angular là **bản dịch nhỏ và rõ ràng từ tương tác sang ý định**. Nó không cần biết toàn bộ cách một yêu cầu được hoàn tất. Local Signals/`computed` giữ trạng thái đồng bộ; RxJS điều phối event và tác vụ bất đồng bộ; NgRx phù hợp khi nhiều feature cần chung một luồng action/state có kiểm soát. Phân biệt `requested` với `succeeded`, giữ snapshot đúng lúc, chọn concurrency đúng scope, quản lý cleanup và test theo từng ranh giới giúp template dễ hiểu mà vẫn tránh được request trùng, trạng thái sai và side effect khó truy vết.






