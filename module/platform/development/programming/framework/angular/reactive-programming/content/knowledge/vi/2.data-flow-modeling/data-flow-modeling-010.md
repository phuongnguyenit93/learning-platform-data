# Đặt ranh giới giữa UI state, server state và trạng thái nghiệp vụ

Khi xây dựng ứng dụng Angular theo tư duy phản ứng, một màn hình có thể chứa nhiều loại trạng thái: bộ lọc đang mở, danh sách sản phẩm lấy từ API, giỏ hàng tạm, trạng thái đơn hàng đã xác nhận, thông báo lỗi và tiến độ gửi yêu cầu. Nếu đưa tất cả vào một nơi hoặc đồng nhất tất cả với “data”, việc cập nhật, hủy yêu cầu cũ, kiểm thử và xác định ai được quyền quyết định sẽ rất khó.

Bài học trong chương **Mô hình luồng dữ liệu** này hướng dẫn đặt ranh giới giữa **UI state**, **server state** và **trạng thái nghiệp vụ (business/domain state)**. Trong module `ANGULAR_REACTIVE_PROGRAMMING`, ranh giới này giúp sử dụng **Signals** cho giá trị hiện tại, **RxJS** cho luồng đồng bộ và bất đồng bộ, và **NgRx** khi cần điều phối trạng thái, action và hiệu ứng ở phạm vi lớn hơn.

## 1. Ba câu hỏi trước khi chọn công cụ

Hãy bắt đầu bằng việc hỏi **trạng thái có nghĩa gì và ai sở hữu tính đúng đắn của nó**, sau đó mới chọn Signal, Observable hay Store.

| Khái niệm | Câu hỏi định hướng | Ví dụ | Điểm quyết định |
|---|---|---|---|
| **UI state** | Người dùng đang nhìn thấy hoặc thao tác với giao diện như thế nào? | Tab đang mở, modal hiển thị, hàng đang chọn, ô input có focus, thứ tự sắp xếp tạm | Thường do một vùng giao diện sở hữu; thay đổi không nhất thiết phải gửi server |
| **Server state** | Bản dữ liệu lấy từ hệ thống bên ngoài hiện có gì, đã tải xong/chưa, có còn mới không? | Danh sách sản phẩm trả về từ API, chi tiết đơn hàng, trạng thái tải/lỗi, thời điểm fetch | Client đang giữ **bản sao**; server thường là nguồn có thẩm quyền |
| **Business/domain state** | Quy trình nghiệp vụ đang ở bước nào và quy tắc hợp lệ là gì? | Giỏ hàng nháp, điều kiện được gửi đơn, đơn hàng ở trạng thái `PENDING` hay `PAID` | Gắn với ý nghĩa, bất biến và chuyển trạng thái của nghiệp vụ |

**Một điểm quan trọng:** đây không phải ba ngăn loại trừ nhau theo cùng một tiêu chí. “Server state” phân loại theo **nguồn dữ liệu và việc đồng bộ**; “business state” phân loại theo **ý nghĩa và quy tắc nghiệp vụ**. Vì vậy, `order.status = 'PAID'` vừa là **dữ liệu nghiệp vụ** vừa có thể là **server state** khi client chỉ nhận bản sao từ backend.

Tương tự, **giỏ hàng nháp** có thể là business state đang được giữ trong bộ nhớ của client; nếu giỏ hàng được lưu trên backend và tải lại qua API, nó còn có tính chất của server state. Đừng ép một dữ liệu vào đúng một nhãn rồi bỏ qua chiều còn lại.

### Một ca xuyên suốt

Xét trang đặt hàng của một ứng dụng:

- Người dùng gõ từ khóa `"ban phim"` và mở bộ lọc giá.
- Angular gọi `GET /api/products?q=ban%20phim` để lấy danh sách và tồn kho hiển thị.
- Người dùng thêm sản phẩm `P01` hai lần vào giỏ hàng nháp.
- Người dùng nhấn “Đặt hàng”; backend kiểm tra tồn kho, giá và quyền đặt hàng, sau đó trả mã đơn cùng trạng thái `PENDING`.

Từ đây có thể phân loại:

| Dữ liệu tại màn hình | Phân loại chính | Ai có quyền cập nhật hoặc xác nhận? |
|---|---|---|
| `isFilterOpen = true` | UI state | Component hoặc feature giao diện |
| `selectedProductId = 'P01'` | UI state | Component hoặc feature giao diện |
| `products = [...]` lấy từ API | Server state | API xác nhận dữ liệu; client giữ cache/bản sao |
| `productsLoading`, `productsError` | Trạng thái vận hành của việc lấy server state | Luồng gọi API và tầng quản lý truy vấn |
| `cartLines = [{ productId: 'P01', quantity: 2 }]` | Business state của bản nháp | Quy tắc giỏ hàng ở client; backend vẫn xác nhận khi đặt |
| `canSubmitOrder` | Giá trị nghiệp vụ suy ra | Quy tắc áp dụng trên bản nháp hiện tại |
| `order.status = 'PENDING'` do API trả về | Business state **và** server state | Backend quyết định trạng thái chính thức |

## 2. Năm trục để đặt ranh giới

Không nên chọn nơi lưu chỉ vì “dữ liệu này được nhiều component dùng” hay “Signal dễ viết hơn Observable”. Với mỗi thông tin, xác định năm trục sau:

1. **Nguồn có thẩm quyền (source of truth):** ai biết trạng thái đúng cuối cùng? Giao diện có thể quyết định một hộp thoại đang mở; backend thường quyết định đơn hàng có được tạo hay không.
2. **Phạm vi và vòng đời:** chỉ cần trong một component, một luồng thao tác, một feature, một phiên đăng nhập hay qua nhiều lần mở ứng dụng? Trạng thái chọn hàng tạm có thể biến mất khi rời trang; đơn hàng đã tạo phải tồn tại độc lập với trang.
3. **Ai được phép thay đổi:** click UI, command nghiệp vụ, phản hồi API, hay đồng bộ từ sự kiện server? Mọi nơi gọi `set` trực tiếp sẽ khiến quy tắc khó kiểm soát.
4. **Quy tắc và bất biến:** giá trị nào hợp lệ? Ví dụ số lượng phải là số nguyên dương; đơn đã hủy không được chuyển thẳng sang đã giao nếu nghiệp vụ không cho phép.
5. **Làm mới và xử lý lỗi:** dữ liệu có thể cũ không, lúc nào cần refetch, khi lỗi thì giữ dữ liệu cũ hay hiện trạng thái lỗi, có cần rollback không?

Bảng quyết định nhanh:

| Khi gặp yêu cầu | Cách tổ chức thường phù hợp |
|---|---|
| Chỉ một component cần đóng/mở panel | Signal trong component, không đưa vào Store toàn cục |
| Nhiều thành phần cùng nhìn một danh sách trả từ API | Tầng query/data-access chia sẻ kết quả, có loading/error và cơ chế làm mới |
| Một hành động phải tuân thủ bất biến nghiệp vụ | Hàm chuyển trạng thái/command rõ ràng trong feature store hoặc domain service |
| Một quy trình nhiều màn hình có lịch sử action và hiệu ứng phức tạp | NgRx Store, actions, reducers/selectors, effects nếu mức độ phức tạp thực sự cần |
| Từ khóa liên tục thay đổi và gọi HTTP | RxJS với `debounceTime`, `distinctUntilChanged`, `switchMap` và quản lý vòng đời |
| Người dùng gửi lệnh tạo đơn/thanh toán | Xử lý như **command có tác dụng phụ**, xác định retry/idempotency; không mặc định hủy bằng `switchMap` |

Một nguyên tắc kiến trúc hữu ích là **đặt trạng thái gần nhất với nơi sở hữu nó, rồi nâng phạm vi khi thật sự có nhu cầu chia sẻ**.

## 3. Luồng dữ liệu: từ ý định người dùng đến kết quả có thẩm quyền

Có thể hình dung ranh giới bằng sơ đồ:

```mermaid
flowchart TD
  User["Người dùng"] --> UI["UI: click, nhập liệu, mở bộ lọc"]
  UI --> Local["UI state: Signal/FormControl"]
  UI --> Cmd["Ý định nghiệp vụ: addToCart/submitOrder"]
  Cmd --> Domain["Business state: giỏ hàng nháp, quy tắc hợp lệ"]
  Domain --> Write["Command gửi API"]
  Write --> Backend["Backend xác thực, kiểm tra quy tắc, lưu trạng thái"]
  Backend --> Result["Phản hồi có thẩm quyền: đơn hàng, lỗi, trạng thái"]
  Result --> Remote["Server state: cache/Store + loading/error/stale"]
  Remote --> View["Giao diện hiển thị"]
  Local --> View
  Domain --> View
  View --> User
```

Sơ đồ phân biệt ba loại chuyển động:

- **Chuyển UI state:** một tương tác giao diện đổi giá trị trong component; thường không đòi hỏi API.
- **Chuyển business state:** một command áp dụng quy tắc để tạo bản nháp mới hoặc yêu cầu backend thực hiện nghiệp vụ. Quy tắc cục bộ giúp UX tốt hơn nhưng **không thay cho xác thực phía server**.
- **Đồng bộ server state:** yêu cầu và phản hồi qua mạng cập nhật bản sao trên client. Kết quả có thể đến muộn, lỗi, bị hủy đăng ký hoặc hết hạn sử dụng.

Không để template tùy ý quyết định các bất biến nghiệp vụ, và không dùng dữ liệu cache làm bằng chứng chắc chắn rằng một giao dịch đã thành công.

## 4. UI state: nhỏ, gần giao diện, dễ bỏ đi

Với Signal, một component có thể giữ những trạng thái chỉ phục vụ trải nghiệm hiển thị:

```ts
import { Component, computed, signal } from '@angular/core';

@Component({
  selector: 'app-catalog-shell',
  standalone: true,
  template: `
    <button type="button" (click)="toggleFilter()">Bộ lọc</button>
    @if (isFilterOpen()) {
      <aside>Bộ lọc đang mở</aside>
    }
    <p>Đang chọn: {{ selectedProductId() ?? 'Chưa chọn' }}</p>
    <p>{{ selectionLabel() }}</p>
  `
})
export class CatalogShellComponent {
  readonly isFilterOpen = signal(false);
  readonly selectedProductId = signal<string | null>(null);

  readonly selectionLabel = computed(() =>
    this.selectedProductId() === null
      ? 'Hãy chọn sản phẩm'
      : 'Đã chọn một sản phẩm'
  );

  toggleFilter(): void {
    this.isFilterOpen.update(value => !value);
  }

  selectProduct(productId: string): void {
    this.selectedProductId.set(productId);
  }
}
```

Ở đây, mở bộ lọc hoặc chọn sản phẩm là **trạng thái trình bày**. Đóng component có thể làm chúng mất đi mà không ảnh hưởng đến đơn đã đặt hay dữ liệu sản phẩm trên server.

Một số UI state có thể cần tồn tại lâu hơn, ví dụ bộ lọc phản ánh trong query parameter của URL để chia sẻ đường dẫn. Khi đó URL có thể là nguồn có thẩm quyền cho bộ lọc, còn component đọc và đồng bộ theo URL. **Vòng đời** là quyết định thiết kế riêng, không phải dấu hiệu rằng bộ lọc đã trở thành business state.

Cũng nên tách:

- `searchInput.value`: nội dung đang được chỉnh sửa, thuộc trạng thái biểu mẫu/UI.
- `searchCriteria` đã được xác nhận để gọi API: tiêu chí truy vấn.
- `products` từ kết quả API: server state.

Chúng có thể có giá trị văn bản giống nhau nhưng trách nhiệm khác nhau. Nếu giao diện chỉ truy vấn khi người dùng bấm “Tìm”, cần tách `draftQuery` khỏi `submittedQuery`; nếu truy vấn sau khi dừng gõ thì luồng RxJS có thể kết nối chúng.

## 5. Server state: bản sao bất đồng bộ và độ tin cậy theo thời gian

Server state không chỉ là một mảng dữ liệu. Khi dùng bản sao từ mạng, cần cân nhắc **đang tải**, **lỗi**, **làm mới**, **dữ liệu cũ**, **hết hạn**, **đồng bộ sau thay đổi**. Mỗi lần kết nối mạng có thể hoàn thành không đúng thứ tự người dùng thao tác.

### 5.1. Mô hình trạng thái tải tường minh

Thay vì ba biến `products`, `loading`, `error` có thể rơi vào tổ hợp mâu thuẫn, dùng một hợp kiểu:

```ts
interface Product {
  id: string;
  name: string;
  price: number;   // Đơn vị nhỏ nhất của tiền tệ nếu API quy định như vậy
  stock: number;   // Bản chụp tồn kho, có thể thay đổi trên server
}

type LoadState<T> =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'ready'; data: T; fetchedAt: number }
  | { kind: 'error'; message: string };
```

Mỗi giá trị của `LoadState<T>` chỉ biểu diễn một nhánh hợp lệ. Nếu giao diện phải giữ dữ liệu cũ trong khi refetch, có thể mở rộng mô hình với `previousData` hoặc `isRefreshing`; không cần nhồi toàn bộ trạng thái vào một boolean `loading`.

### 5.2. Kết nối FormControl, RxJS và Signal

Ví dụ dưới đây dùng `FormControl` làm nguồn thay đổi từ khóa, RxJS xử lý thời gian và HTTP, còn `toSignal` cung cấp trạng thái tải hiện tại cho template:

```ts
import { HttpClient } from '@angular/common/http';
import { Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  catchError, debounceTime, distinctUntilChanged,
  map, of, startWith, switchMap
} from 'rxjs';

// Product và LoadState<T> được định nghĩa như đoạn trên.

@Component({
  selector: 'app-product-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <input [formControl]="queryControl" placeholder="Tìm sản phẩm" />

    @if (productsState().kind === 'loading') {
      <p>Đang tìm...</p>
    }
    @if (productsState().kind === 'error') {
      <p>Không tải được danh sách.</p>
    }
    @if (productsState().kind === 'ready') {
      <ul>
        @for (product of visibleProducts(); track product.id) {
          <li>{{ product.name }}</li>
        }
      </ul>
    }
  `
})
export class ProductSearchComponent {
  private readonly http = inject(HttpClient);

  readonly queryControl = new FormControl('', { nonNullable: true });

  readonly productsState = toSignal(
    this.queryControl.valueChanges.pipe(
      startWith(this.queryControl.value),
      map(value => value.trim()),
      debounceTime(300),
      distinctUntilChanged(),
      switchMap(query => {
        if (query.length === 0) {
          return of<LoadState<readonly Product[]>>({ kind: 'idle' });
        }

        return this.http.get<Product[]>('/api/products', {
          params: { q: query }
        }).pipe(
          map(data => ({
            kind: 'ready' as const,
            data,
            fetchedAt: Date.now()
          })),
          startWith({ kind: 'loading' as const }),
          catchError(() =>
            of({ kind: 'error' as const, message: 'Không thể tải sản phẩm' })
          )
        );
      })
    ),
    { initialValue: { kind: 'idle' } as const }
  );

  readonly visibleProducts = computed(() => {
    const state = this.productsState();
    return state.kind === 'ready' ? state.data : [];
  });
}
```

Giả định ứng dụng đã đăng ký `provideHttpClient()`, và `GET /api/products` trả về mảng `Product[]` đúng contract minh họa. `visibleProducts` là Signal dẫn xuất bằng `computed`, không phải một bản sao cần đồng bộ thủ công. Chú ý: `toSignal` được tạo trong **ngữ cảnh dependency injection** của component, nên Angular tự dọn subscription theo vòng đời đó.

Các ranh giới được thể hiện rõ:

1. `queryControl` là trạng thái nhập liệu, chưa phải dữ liệu sản phẩm.
2. `valueChanges` là Observable các lần đổi giá trị; `debounceTime(300)` và `distinctUntilChanged()` giảm truy vấn không cần thiết.
3. `switchMap` ngừng subscription HTTP trước khi một **từ khóa mới đã qua debounce/lọc** tới nó, nên phản hồi từ subscription cũ không thể tiếp tục ghi vào `productsState` sau thời điểm đó.
4. `catchError` nằm **bên trong** HTTP Observable để một lần gọi lỗi không kết thúc vĩnh viễn luồng tìm kiếm.
5. `productsState()` là ảnh chụp mới nhất của quá trình tải để UI render; nó không phải nguồn dữ liệu có thẩm quyền của sản phẩm.

**Giới hạn cần hiểu:** trong khoảng 300 ms debounce, yêu cầu của từ khóa cũ vẫn có thể đang chạy. Nếu UX bắt buộc không bao giờ hiển thị kết quả khác với nội dung đang gõ, cần gắn kết quả với `query` đã gửi và so khớp với từ khóa hiện tại trước khi hiển thị, hoặc chọn chính sách hủy sớm hơn. `switchMap` bảo vệ thứ tự ở **đầu vào đã được đưa tới nó**, không đồng nghĩa toàn bộ UI luôn tức khắc khớp từng phím gõ.

Nếu cần cache chia sẻ giữa nhiều màn hình, cơ chế refetch và invalidation không nên sao chép trong từng component. Có thể đặt ở một data-access service, NgRx store/effects hoặc thư viện query cache phù hợp với quy mô ứng dụng.

### 5.3. Bản sao server có thể cũ

`stock: 3` vừa tải không đảm bảo còn 3 sản phẩm khi người dùng nhấn “Đặt hàng”. Client có thể hiển thị cảnh báo khi lượng yêu cầu vượt bản chụp tồn kho, nhưng backend vẫn phải kiểm tra lại trong lúc xử lý lệnh.

Sau một thao tác thay đổi dữ liệu từ server, cần có chính sách rõ ràng: cập nhật cache từ kết quả trả về, làm mới truy vấn có liên quan, hoặc đánh dấu dữ liệu cần tải lại. Không sửa tùy tiện một bản cache rồi cho rằng hệ thống bên ngoài đã chấp nhận thao tác.

## 6. Business state: bất biến và chuyển đổi có chủ đích

Business state không được định nghĩa bởi chỗ lưu. Nó được định nghĩa bởi **ngữ nghĩa nghiệp vụ và những chuyển đổi được phép**. Một giỏ hàng nháp ở client có thể được tổ chức bằng Signal, miễn là đường cập nhật tập trung và quy tắc rõ ràng.

### 6.1. Mô hình giỏ hàng nháp ở client

```ts
import { Injectable, computed, signal } from '@angular/core';

export interface CartLine {
  productId: string;
  quantity: number;
}

@Injectable()
export class CartDraftStore {
  private readonly _lines = signal<readonly CartLine[]>([]);

  readonly lines = this._lines.asReadonly();

  readonly totalQuantity = computed(() =>
    this._lines().reduce((sum, line) => sum + line.quantity, 0)
  );

  readonly canSubmit = computed(() => this._lines().length > 0);

  add(productId: string): void {
    if (!productId.trim()) {
      throw new Error('Mã sản phẩm không được rỗng');
    }

    this._lines.update(lines => {
      const exists = lines.some(line => line.productId === productId);

      if (!exists) {
        return [...lines, { productId, quantity: 1 }];
      }

      return lines.map(line =>
        line.productId === productId
          ? { ...line, quantity: line.quantity + 1 }
          : line
      );
    });
  }

  remove(productId: string): void {
    this._lines.update(lines =>
      lines.filter(line => line.productId !== productId)
    );
  }

  clear(): void {
    this._lines.set([]);
  }
}
```

Ở component hoặc route đại diện cho luồng checkout, có thể khai báo `providers: [CartDraftStore]` để bản nháp sống trong phạm vi feature đó. Nếu trải nghiệm yêu cầu giỏ hàng tồn tại xuyên nhiều trang, chọn phạm vi dịch vụ/Store phù hợp hơn; đây là quyết định về vòng đời, không thay đổi ý nghĩa nghiệp vụ.

Ưu điểm của cách viết này:

- Bên ngoài chỉ đọc `lines` bằng `asReadonly()`, không tự gọi `set` lên trạng thái của store. `asReadonly()` **không đóng băng sâu** các đối tượng và mảng bên trong; consumer phải coi dữ liệu trả về là bất biến.
- Mọi cập nhật đi qua `add`, `remove`, `clear` với tên thể hiện **ý định**.
- `add` tạo mảng và phần tử mới thay vì sửa trực tiếp đối tượng trong Signal, để việc nhận biết thay đổi theo tham chiếu rõ ràng.
- `totalQuantity` và `canSubmit` là **derived state**, không lưu bản sao thủ công có nguy cơ lệch nhau.

Ví dụ này cố ý chỉ kiểm tra tính hợp lệ cơ bản ở client. Các quy tắc về hạn mức, tồn kho, giá cuối cùng, thuế và quyền đặt hàng phải dùng dữ liệu/ràng buộc nghiệp vụ do backend xác nhận. `canSubmit() === true` chỉ có nghĩa bản nháp đủ điều kiện tối thiểu để gửi lệnh từ giao diện, **không phải** cam kết đơn sẽ thành công.

### 6.2. Đường biên của lệnh “Đặt hàng”

Tưởng tượng quy trình:

```text
UI bấm Đặt hàng
   -> kiểm tra bản nháp hiện tại
   -> tạo command SubmitOrder với các dòng sản phẩm
   -> gửi POST /api/orders
   -> backend kiểm tra tài khoản, tồn kho, giá, bất biến
   -> thành công: trả orderId, status, total do server xác nhận
      hoặc thất bại: trả lỗi nghiệp vụ tương ứng
   -> cập nhật dữ liệu từ server và phản hồi UI
```

Mỗi phần có trách nhiệm:

| Bước | Chủ sở hữu | Trạng thái liên quan |
|---|---|---|
| Nút bị khóa trong lúc gửi, thông báo “Đang xử lý” | UI/workflow cục bộ | UI state của tiến độ |
| Nội dung giỏ hàng trước gửi | Logic giỏ hàng nháp | Business state phía client |
| Quyết định còn tồn kho, có được đặt, tổng tiền cuối cùng | Backend | Bất biến nghiệp vụ có thẩm quyền |
| Đơn đã tạo với mã và trạng thái chính thức | Backend, client giữ bản sao | Business state **đồng thời** là server state |
| Danh sách đơn cần tải lại sau khi tạo | Query/cache ở client | Server state và chính sách invalidation |

**Không áp dụng `switchMap` mặc định cho POST tạo đơn.** `switchMap` hủy **subscription** cũ nhưng một lệnh đã gửi có thể vẫn được backend thực thi; ngừng lắng nghe không đồng nghĩa rollback giao dịch. Với click “Đặt hàng” lặp khi yêu cầu đang chạy, có thể dùng `exhaustMap` để không khởi động thêm yêu cầu trong cùng một luồng, và cần thiết kế **idempotency ở phía server** nếu nghiệp vụ yêu cầu bảo vệ trước retry, double submit hoặc mất kết nối. Nếu mọi tác vụ phải được thực thi theo thứ tự, cân nhắc `concatMap`; nếu độc lập và song song an toàn, `mergeMap`.

Một bản nháp chỉ nên được dọn sau khi có xác nhận thành công phù hợp. Nếu backend trả lỗi hết hàng, giữ lại giỏ, hiển thị lỗi nghiệp vụ và làm mới tồn kho. Nếu mạng lỗi mà chưa biết backend đã xử lý hay chưa, không suy diễn ngay rằng lệnh chắc chắn thất bại; có thể cần tra trạng thái theo mã yêu cầu/idempotency key.

## 7. Nối ba lớp với Signals, RxJS và NgRx

**Công cụ và phân loại trạng thái là hai chiều khác nhau.** Signal không mặc định chỉ dành cho UI state; có thể đọc một domain draft hoặc kết quả server. Observable không mặc định chỉ dành cho HTTP; nó có thể phát click, action, timer hoặc trạng thái. NgRx Store không mặc định là nơi chứa “mọi thứ dùng chung”.

Một bố cục thường gặp:

```text
feature/catalog/
  UI component
    └─ UI Signals: dialogOpen, selectedId, draftQuery
  data-access service hoặc query/store
    └─ GET /products + cache/LoadState + refresh
  domain/checkout-draft
    └─ CartDraftStore: lines, add/remove, canSubmit
  command/effect
    └─ POST /orders, xử lý loading/success/failure
```

Đây là sơ đồ trách nhiệm, không yêu cầu phải tạo đúng các tên thư mục hoặc lớp trên.

### Khi nào dùng NgRx?

NgRx hữu ích khi nhiều màn hình cùng dựa vào trạng thái chia sẻ, yêu cầu chuyển đổi có thể truy vết, nhiều effect bất đồng bộ và cần kiểm thử dòng action → reducer/effect → selector. Một ánh xạ điển hình:

| Thành phần NgRx | Vai trò trong luồng |
|---|---|
| `createAction` | Diễn đạt sự kiện hoặc yêu cầu nghiệp vụ, ví dụ `orderSubmitRequested` |
| Reducer | Cập nhật trạng thái đồng bộ, thuần theo action; không gọi HTTP |
| Selector / `selectSignal` | Đọc giá trị hiện tại hoặc giá trị suy ra từ Store |
| Effect + RxJS | Gọi API, điều phối hủy/tuần tự/song song, phát action thành công/thất bại |
| Entity state / feature state | Tổ chức dữ liệu chia sẻ nếu có lợi; vẫn cần biết dữ liệu nào thuộc server, dữ liệu nào là bản nháp |

Ví dụ tên action để tách mục đích khỏi kết quả:

```ts
import { createAction, props } from '@ngrx/store';

export const orderSubmitRequested = createAction(
  '[Checkout] Submit Requested',
  props<{ requestId: string }>()
);

export const orderSubmitSucceeded = createAction(
  '[Orders API] Submit Succeeded',
  props<{ orderId: string; status: 'PENDING' | 'CONFIRMED' }>()
);

export const orderSubmitFailed = createAction(
  '[Orders API] Submit Failed',
  props<{ requestId: string; message: string }>()
);
```

`orderSubmitRequested` là **ý định/lệnh cần xử lý**, không phải bằng chứng đơn đã được lưu. `orderSubmitSucceeded` phản ánh **kết quả đã được backend xác nhận**. Trong ứng dụng thực, cần xác định cách Effect lấy giỏ hàng snapshot tương ứng với `requestId`, xử lý chống gửi lặp và luồng cập nhật entity/cache. Không tự suy đoán trạng thái `CONFIRMED` chỉ vì người dùng vừa bấm nút.

Nếu feature ít chia sẻ và nghiệp vụ đơn giản, local Signal + service + RxJS thường đủ. Việc thêm NgRx nên xuất phát từ nhu cầu quản lý sự phức tạp, không phải quy tắc rằng “business state luôn phải ở global Store”.

## 8. Những lỗi ranh giới thường gặp

### Lỗi 1: Sao chép mọi server data vào nhiều nơi

`Product[]` được tải trong service, rồi sao chép vào component, giỏ hàng và Store mà không có quy tắc cập nhật chung. Khi server đổi giá hoặc tồn kho, các bản sao lệch nhau.

**Cách xử lý:** giữ một nơi chịu trách nhiệm đồng bộ dữ liệu từ API, các nơi khác giữ ID hoặc giá trị được xác định là snapshot; biến thông tin suy ra thành selector/`computed`. Nếu cần lưu giá tại thời điểm chốt đơn, hãy đặt tên và ngữ nghĩa rõ ràng, rồi để backend xác nhận giá giao dịch.

### Lỗi 2: Cất trạng thái giao diện ngắn hạn vào Store toàn ứng dụng

Ví dụ chuyển `isFilterOpen` của một menu đơn lẻ vào global NgRx Store làm tăng action, reducer và vòng đời dọn dẹp không cần thiết.

**Cách xử lý:** giữ trong component Signal, nâng phạm vi chỉ khi nhiều vùng độc lập thật sự cần chia sẻ hoặc khôi phục.

### Lỗi 3: Dùng cờ UI làm trạng thái nghiệp vụ chính thức

Gán `paymentStatus = 'paid'` ngay sau click “Thanh toán” rồi hiển thị đã hoàn tất. Nhưng yêu cầu có thể thất bại hoặc đang chờ xử lý.

**Cách xử lý:** tách `submitState = 'submitting'` khỏi `order.paymentStatus` do backend trả về. Nếu áp dụng optimistic update, phải có chính sách xác nhận, rollback và đồng bộ lại.

### Lỗi 4: Dùng server cache làm cơ chế xác thực quy tắc

Nếu số lượng hiển thị còn hàng là `2` thì client cho rằng người dùng chắc chắn được mua `2`. Tồn kho đã có thể được người khác mua hết.

**Cách xử lý:** client kiểm tra để đưa phản hồi sớm, còn backend kiểm tra và quyết định trong giao dịch cuối cùng.

### Lỗi 5: Đưa mọi side effect vào reducer hoặc `computed`

Reducer gọi API, hoặc `computed` vừa tính tổng giỏ vừa gọi `POST` khi trạng thái đổi. Điều này gây khó dự đoán và khó kiểm thử.

**Cách xử lý:** reducer/`computed` dành cho chuyển đổi và suy ra thuần; gọi API qua service hoặc effect có vòng đời và ngữ nghĩa concurrency rõ ràng.

### Lỗi 6: Hủy subscription nhưng tưởng lệnh server đã được hủy

Component bị destroy hoặc `switchMap` unsubscribe HTTP tạo đơn; backend vẫn có thể hoàn thành giao dịch.

**Cách xử lý:** phân biệt **hủy theo dõi phản hồi** với **hủy tác động nghiệp vụ**. Dùng trạng thái giao dịch, idempotency và endpoint hủy nghiệp vụ nếu quy trình cho phép.

### Lỗi 7: Biểu diễn cùng một fact bằng nhiều biến độc lập

Ví dụ có `cartLines`, `totalQuantity` và `canSubmit` đều là Signal có thể `set` riêng. Sau khi xóa dòng cuối, `canSubmit` có thể vẫn bằng `true`.

**Cách xử lý:** lưu dữ liệu gốc tối thiểu và tính các giá trị dẫn xuất bằng `computed`/selector.

## 9. Kiểm thử theo từng ranh giới

Đừng chỉ kiểm tra HTML có hiện đúng. Mỗi lớp có những hợp đồng khác nhau để xác minh:

| Lớp | Tình huống cần kiểm thử | Kết quả mong đợi |
|---|---|---|
| UI state | Bấm mở/đóng bộ lọc hai lần | Panel trở lại trạng thái đầu; không phát lệnh đặt hàng |
| Business draft | Thêm `P01` hai lần | Có một dòng `P01` với `quantity = 2` |
| Business draft | Xóa dòng cuối | `canSubmit()` bằng `false` |
| Server state | Gõ hai từ khóa, phản hồi truy vấn cũ đến muộn sau khi luồng mới được kích hoạt | Kết quả cũ không ghi đè truy vấn mới |
| Server state | API trả lỗi, sau đó gõ truy vấn khác | Luồng vẫn hoạt động, có thể tải lại |
| Command nghiệp vụ | Bấm đặt hàng liên tiếp khi đang gửi | Không vô ý phát nhiều lệnh giống nhau nếu thiết kế chỉ chấp nhận một lần |
| Đồng bộ | Server từ chối do hết hàng | Giữ nháp phù hợp, báo lỗi, làm mới nguồn tồn kho |
| Nguồn thẩm quyền | Server trả đơn thành công với tổng tiền đã xác nhận | UI dùng tổng được xác nhận cho đơn chính thức |

Có thể bắt đầu bằng một unit test cho store bản nháp:

```ts
import { CartDraftStore } from './cart-draft.store';

describe('CartDraftStore', () => {
  it('gộp hai lần thêm một sản phẩm vào cùng một dòng', () => {
    const store = new CartDraftStore();

    store.add('P01');
    store.add('P01');

    expect(store.lines()).toEqual([
      { productId: 'P01', quantity: 2 }
    ]);
    expect(store.totalQuantity()).toBe(2);
    expect(store.canSubmit()).toBeTrue();

    store.remove('P01');
    expect(store.canSubmit()).toBeFalse();
  });
});
```

Bài kiểm thử này chứng minh **chuyển đổi trạng thái nghiệp vụ cục bộ**; nó không kiểm tra server có thực sự chấp nhận đơn hay không. Với luồng API, dùng mock Observable hoặc `HttpTestingController` để chủ động hoàn tất yêu cầu theo thứ tự khác nhau; khẳng định trạng thái tải, hủy đăng ký, xử lý lỗi và việc cập nhật cache. Với command có tác dụng phụ, kiểm tra cả kết quả thành công, thất bại và tình huống không biết rõ yêu cầu đã được backend xử lý hay chưa.

## 10. Bài tập: tự đặt ranh giới trước khi viết code

Một ứng dụng đặt lịch có các yêu cầu sau:

1. Nút “Hiển thị lịch” mở hoặc đóng bảng ngày.
2. Server trả về các khung giờ còn trống.
3. Người dùng chọn một khung giờ và nhập ghi chú cho bản nháp đặt lịch.
4. Quy tắc của ứng dụng: không gửi bản nháp nếu chưa chọn khung giờ.
5. Khi bấm “Xác nhận”, server kiểm tra lại tính khả dụng và trả mã đặt lịch.
6. Một yêu cầu lấy danh sách khung giờ cũ có thể phản hồi sau yêu cầu mới.

**Yêu cầu tự làm:**

- Phân loại dữ liệu theo UI/server/business và nêu những dữ liệu thuộc đồng thời hai góc nhìn.
- Chọn nơi lưu: component Signal, feature/domain store, hoặc tầng data-access.
- Chọn toán tử RxJS xử lý truy vấn khung giờ thay đổi liên tục và giải thích vì sao cần cẩn trọng hơn với lệnh xác nhận.
- Đề xuất ít nhất ba kiểm thử nhằm kiểm tra ranh giới, thay vì chỉ kiểm tra hiển thị.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- `isCalendarOpen` là UI state; Signal trong component là đủ.
- `availableSlots` do API trả về là server state; cần biểu diễn loading/error và dữ liệu có thể cũ. Trạng thái `slot.status` nếu phản ánh quy tắc đặt lịch là dữ liệu nghiệp vụ đồng thời là bản sao server.
- `selectedSlotId` và `note` là bản nháp của quy trình đặt lịch, có thể giữ trong feature store; nếu chọn một dòng chỉ để tô sáng mà chưa tạo ý định đặt lịch, đó là UI state. Ý nghĩa xác định phân loại.
- `canConfirm` nên là derived state từ lựa chọn và các điều kiện cục bộ; backend vẫn xác thực quyền và sự còn trống thực tế.
- `switchMap` có thể thay subscription truy vấn khung giờ cũ sau khi truy vấn mới được phát; không dùng cùng chính sách hủy một cách vô điều kiện cho POST xác nhận đặt lịch.
- Kiểm thử: đóng/mở lịch không gọi API; chưa chọn giờ thì không gửi command; phản hồi khung giờ cũ không ghi đè kết quả mới; server từ chối khung giờ vừa hết chỗ thì giữ nháp và báo lỗi; nhiều click xác nhận không tạo các đặt lịch trùng do idempotency.

</details>

## 11. Checklist thiết kế cho một màn hình Angular

Trước khi triển khai luồng dữ liệu mới, thử trả lời được các câu sau:

- [ ] Phần nào chỉ phục vụ giao diện và có thể mất khi rời component?
- [ ] Dữ liệu nào là bản sao từ server, cần loading/error/cache/refetch?
- [ ] Quy tắc nghiệp vụ và các chuyển trạng thái hợp lệ được kiểm soát ở đâu?
- [ ] Có dữ liệu vừa thuộc nghiệp vụ vừa có thẩm quyền ở server không?
- [ ] Những giá trị nào có thể suy ra bằng `computed` hoặc selector thay vì lưu trùng?
- [ ] Luồng bất đồng bộ dùng `switchMap`, `concatMap`, `mergeMap` hay `exhaustMap` vì lý do nghiệp vụ nào?
- [ ] Subscription được dọn theo vòng đời nào? Unsubscribe có gây hiểu lầm về tác vụ đã gửi không?
- [ ] Khi phản hồi lỗi, đến muộn hoặc mất kết nối, UI và bản nháp nên làm gì?
- [ ] Sau mutation thành công, những bản sao server nào phải được cập nhật hoặc làm mới?
- [ ] Có bài kiểm thử nào xác minh đúng ranh giới thẩm quyền, không chỉ đúng giao diện?

**Kết luận:** UI state mô tả cách người dùng đang tương tác; server state mô tả bản sao dữ liệu từ hệ thống bên ngoài và tình trạng đồng bộ; business state diễn đạt quy tắc và tiến trình nghiệp vụ. Ba góc nhìn có thể giao nhau. Ranh giới rõ ràng giúp chọn đúng vai trò cho Signals, RxJS và NgRx, ngăn phản hồi cũ ghi đè dữ liệu mới và tránh nhầm một thao tác trên giao diện với kết quả nghiệp vụ đã được xác nhận.
