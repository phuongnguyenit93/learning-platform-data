# Chọn nguồn sự thật và xác định bên có quyền cập nhật

Một ứng dụng Angular có thể hiển thị cùng một đơn hàng ở trang danh sách, trang chi tiết, hộp thoại chỉnh sửa và thanh thông báo. Nếu mỗi nơi tự giữ một writable Signal tên `order` và tự cập nhật khi có thao tác, sau một vài request bất đồng bộ, câu hỏi “Giá trị nào mới là đúng?” trở nên khó trả lời. Trang chi tiết báo đơn đã giao, danh sách vẫn nói đang xử lý, hộp thoại có dữ liệu chưa lưu, còn một response cũ có thể ghi đè thay đổi mới.

Vấn đề không đơn thuần là dùng Signals hay NgRx. Nó là bài toán **mô hình hóa quyền sở hữu trạng thái**:

- **Nguồn sự thật (*source of truth*):** nơi có thẩm quyền xác định giá trị hiện tại của một loại dữ liệu.
- **Bên có quyền cập nhật (*write authority*):** đối tượng hoặc thao tác duy nhất được phép thay đổi nguồn ấy theo những quy tắc nghiệp vụ.
- **Bên đọc (*consumer*):** component, service hoặc selector được phép quan sát nhưng không được tùy tiện ghi.
- **Giá trị dẫn xuất (*derived state*):** kết quả tính từ nguồn; không nên tạo thành một bản chính writable thứ hai.
- **Bản nháp/đề xuất (*draft, intent*):** điều người dùng muốn thực hiện, chưa đồng nghĩa với dữ liệu backend đã xác nhận.

Bài thuộc chương **Thiết kế trạng thái** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**. Mô-đun tập trung tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**; phối hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy request lỗi thời và kiểm thử các chuyển đổi trạng thái. Nội dung trực tiếp giải quyết chủ đề **“Chọn nguồn sự thật và xác định bên có quyền cập nhật”**. Không có ghi chú đặc biệt bổ sung cho bài này.

**Sau bài học, bạn cần có thể:**

1. Phân biệt dữ liệu canonical, snapshot/cache, trạng thái UI, bản nháp, command và state dẫn xuất.
2. Chọn owner dựa vào phạm vi sống, miền nghiệp vụ, quyền ghi và nguồn xác nhận.
3. Dùng `signal`, `computed` và giao diện `Signal<T>` chỉ đọc để hạn chế các đường ghi tùy ý.
4. Thiết kế command/method làm cổng cập nhật, bảo vệ invariant và tránh hai writable Signal đồng bộ qua effect.
5. Phân định quyền của Reactive Forms, Router, server/API, RxJS, NgRx reducers và NgRx Effects.
6. Xử lý yêu cầu HTTP trả muộn, nhiều lần ghi, xung đột phiên bản và optimistic update mà không mất nguồn chân lý.
7. Kiểm thử các bất biến (*invariants*): một hành động chỉ thay đúng state, trạng thái chưa xác nhận không trở thành canonical và callback cũ không ghi vào phạm vi mới.

## 1. “Nguồn sự thật” không đồng nghĩa với “nơi đang chứa một bản sao”

Giả sử backend lưu sản phẩm có `price = 150000`. Angular gọi GET và giữ kết quả trong bộ nhớ component, NgRx Store hoặc một query cache. Những bản sao này rất hữu ích cho hiệu năng và hiển thị, nhưng **backend vẫn là nguồn có thẩm quyền quyết định giá đã được xác nhận**, trừ khi nghiệp vụ có quy định khác.

~~~text
                 [Backend/database]
                Giá canonical: 150000
                         |
                       GET
                         v
          [Client cache / NgRx / Service]
            Snapshot được xác nhận
                  |             |
             Selector A    Selector B
                  |             |
              Component X   Component Y

Người dùng đề xuất giá 155000 -> command PATCH
                                    |
                                    v
                              Backend kiểm tra
                                    |
                          success / 409 / error
                                    |
                          cập nhật snapshot client
~~~

Một *bản sao đã cache* không nhất thiết là *nguồn chân lý cuối cùng*. Để phân tích chính xác, hãy phân biệt hai cấp:

- **Nguồn chân lý nghiệp vụ:** backend hoặc hệ thống sở hữu dữ liệu đã commit; đặc biệt với giá, quyền, trạng thái thanh toán, tồn kho.
- **Nguồn chân lý trong client cho một phiên hiển thị:** một owner được chọn để quản lý **snapshot được xác nhận gần nhất** cùng trạng thái loading/error; các component khác đọc owner đó thay vì tạo nhiều bản writable độc lập.

Nếu một form cho người dùng sửa giá, nội dung họ đang gõ là **draft**, không phải một bản giá mới đã được xác nhận. Draft có quyền sửa riêng của editor nhưng không được tự “tuyên bố” giá server đã đổi.

### Những câu hỏi chẩn đoán ban đầu

| Câu hỏi | Ví dụ trả lời | Ý nghĩa |
|---|---|---|
| Ai biết giá trị đúng cuối cùng? | Backend biết giá sản phẩm đã duyệt | Client không tự coi sửa local là đã commit |
| Ai chủ động thay đổi giá trị? | Người dùng bấm Lưu → command → backend | Không gọi PATCH chỉ vì render hoặc computed thay đổi |
| Ai cần đọc? | Danh sách và chi tiết sản phẩm | Chia sẻ snapshot/query cache đúng phạm vi |
| Giá trị sống bao lâu? | Trong phiên đăng nhập của tenant hiện hành | Scope theo session; reset khi logout |
| Giá trị có suy ra từ nguồn khác không? | Tổng tiền = đơn giá × số lượng | Dùng computed/selector |
| Đang chờ xác nhận hay đã commit? | PATCH pending | Tách draft/pending/canonical |

**Một nguồn sự thật không bắt buộc là một biến duy nhất cho toàn ứng dụng.** Mỗi khái niệm nghiệp vụ có thể có owner riêng. Bài toán là chọn một owner cho **mỗi sự thật**, không trộn tất cả dữ liệu vào một “god store”.

## 2. Phân loại state trước khi viết signal hoặc reducer

Trong một màn hình giỏ hàng, cùng tồn tại nhiều loại thông tin:

| Trạng thái | Ví dụ | Authority ở đâu? | Ai có quyền đổi? |
|---|---|---|---|
| **UI tạm thời** | Modal thanh toán đang mở, hàng mở rộng | Component/view | Event handler của component |
| **Ý định người dùng** | Số lượng đang muốn chọn, từ khóa tìm | Form/command trong giao diện | Người dùng qua method/event |
| **Draft chưa lưu** | Địa chỉ giao hàng đang gõ | FormControl/FormGroup | Form/editor cho đến khi submit |
| **Dữ liệu server** | Giá, tồn kho, trạng thái đơn | Backend; snapshot client của owner đã chọn | Backend sau command hợp lệ |
| **Derived state** | Tổng tiền tạm tính, số sản phẩm hiển thị | Phép tính từ source | **Không ai ghi trực tiếp** |
| **Progress/error** | `saving`, `loading`, thông báo lỗi API | Lượt công việc đang được owner quản lý | Pipeline/command executor |
| **URL/navigation state** | Trang 3, bộ lọc cần deep link | Router URL | Điều hướng có chủ đích |
| **Session/authorization scope** | User/tenant đang đăng nhập | Auth/session layer và backend | Auth coordinator, không phải từng màn hình |

Một ví dụ cụ thể:

~~~text
Server đã xác nhận:
  product.id = "p1"
  product.priceVnd = 150000
  product.stock = 8

Local UI:
  isDetailsExpanded = true

Form draft:
  desiredQuantity = 3

Derived:
  estimatedTotalVnd = 3 * 150000 = 450000

Mutation command:
  AddToCart(productId="p1", quantity=3)

Server response:
  acceptedQuantity = 3
  unitPriceVnd = 150000
  cartVersion = 7
~~~

Tổng tạm tính 450000 hữu ích cho giao diện nhưng **không nhất thiết là số tiền thanh toán cuối cùng**; backend còn có thể áp giá, thuế, tồn kho, voucher hoặc quy tắc ưu đãi lúc checkout. Nếu client gửi luôn `totalVnd` và server tin hoàn toàn vào đó thì đây là lỗ hổng thiết kế quyền ghi.

### Ba chiều nên ghi vào sơ đồ cho mỗi field

1. **Owner dữ liệu:** component, scoped service, Router, Store hay server?
2. **Authority thay đổi:** handler, reducer, domain service, auth flow hay API?
3. **Vòng đời:** một interaction, một component, một route, một phiên, hay bền vững ở backend?

Chọn công cụ sau khi trả lời ba câu hỏi này. Chỉ nói “dùng NgRx vì có nhiều state” hoặc “dùng Signals vì mới” chưa đủ để chứng minh kiến trúc đúng.

## 3. Một nguồn và nhiều consumer: luồng dữ liệu một chiều

Mô hình dễ kiểm soát thường có hướng:

~~~mermaid
flowchart LR
    U["User intent<br/>click / edit / submit"] --> C["Command / event handler"]
    C --> A["Owner có quyền ghi<br/>service / reducer"]
    A --> S["Source state"]
    S --> D["computed / selector"]
    D --> V["Angular template"]
    C --> IO["I/O theo hợp đồng"]
    IO --> B["Backend kiểm tra & commit"]
    B --> R["Success / failure / conflict"]
    R --> A
~~~

Ở đây, template có quyền đọc các Signal hoặc selector, nhưng **không mặc nhiên được gọi `set` lên mọi state được thấy**. Bên có quyền ghi có một API nhỏ, diễn đạt theo nghiệp vụ: `selectProduct(id)`, `changeQuantity(value)`, `saveDraft()`, `loadCatalog()`. Mỗi method kiểm tra điều kiện rồi quyết định mutation.

### Phân biệt read model và write model

~~~typescript
interface Product {
  readonly id: string;
  readonly unitPriceVnd: number;
  readonly available: number;
}

interface ChangeQuantity {
  readonly productId: string;
  readonly requestedQuantity: number;
}

// Read model: dữ liệu đã được xác nhận và phép tính hiển thị.
// Write model: điều người dùng yêu cầu, phải được kiểm tra.
~~~

Một read model có thể chứa thuộc tính `remainingStock`, `total`, `isSelected` được suy ra hoặc kết hợp từ các nguồn; nó không nhất thiết trùng với DTO được gửi về server. Mỗi command có đầu vào riêng, không dùng `PATCH wholeViewModel` để gửi cả trường UI.

**Nguyên tắc:** read rộng cho những người cần quan sát; write hẹp cho những chủ thể có trách nhiệm bảo vệ bất biến.

## 4. Phản ví dụ: hai writable Signal cùng làm nguồn sự thật

Một lỗi phổ biến khi mới học Signals là lưu cả dữ liệu nguồn và kết quả tính:

~~~typescript
import { effect, signal } from '@angular/core';

// PHẢN VÍ DỤ để phân tích, không triển khai ngoài injection context.
const quantity = signal(2);
const unitPriceVnd = signal(150000);
const totalVnd = signal(300000);

effect(() => {
  totalVnd.set(quantity() * unitPriceVnd());
});

// Một nơi khác có thể ghi ngược:
effect(() => {
  if (totalVnd() > 500000) {
    quantity.set(Math.floor(500000 / unitPriceVnd()));
  }
});
~~~

Ở đây `totalVnd` vừa là giá trị suy ra, vừa có API `set` độc lập; effect thứ hai đọc total rồi ghi quantity, còn effect thứ nhất đọc quantity rồi ghi total. Đồ thị có đường phản hồi:

~~~text
quantity -> effect A -> totalVnd -> effect B -> quantity
                     \-> có thể tạo nhiều lượt ghi không cần thiết

Giá trị "tổng tiền" không có owner rõ vì có thể được set trực tiếp.
~~~

Dù một số tổ hợp có thể hội tụ, vấn đề sâu hơn là **không có ranh giới ghi rõ ràng**: tổng tiền có thể bị lệch tạm thời giữa hai lượt effect; một component đọc ngay sau `quantity.set` chưa chắc thấy `totalVnd` đã được sao chép.

### Thiết kế đúng: một writable và một computed

~~~typescript
import { computed, signal } from '@angular/core';

const quantity = signal(2);
const unitPriceVnd = signal(150000);

// Tổng tiền là read-only derived state.
const totalVnd = computed(() =>
  quantity() * unitPriceVnd()
);

function setQuantity(next: number): void {
  if (!Number.isInteger(next) || next < 1) {
    throw new Error('Số lượng không hợp lệ');
  }

  quantity.set(next);
}

setQuantity(3);
console.log(totalVnd()); // 450000.
~~~

Không còn API `totalVnd.set`. Nếu muốn giới hạn ngân sách 500000, đặt validation trong **command đổi số lượng**, không đợi một effect chạy sau đó để sửa giá trị đã bị ghi:

~~~typescript
const MAX_BUDGET_VND = 500000;

function requestQuantity(next: number): boolean {
  if (!Number.isInteger(next) || next < 1) {
    return false;
  }

  const proposedTotal = next * unitPriceVnd();

  if (proposedTotal > MAX_BUDGET_VND) {
    return false;
  }

  quantity.set(next);
  return true;
}
~~~

Đây là ranh giới thẩm quyền: chỉ một method sở hữu quyền thay quantity và bảo vệ invariant trước khi commit. Trong component production, không nên để consumer nhận trực tiếp writable `quantity` nếu điều kiện nghiệp vụ phải luôn được bảo đảm.

## 5. Quyền ghi qua API: private WritableSignal, public Signal

Angular `WritableSignal<T>` có các phương thức `set` và `update`; `Signal<T>` là giao diện chỉ đọc. Một service có thể giữ writable riêng, cung cấp read-only Signal cho consumer, và chỉ cho phép ghi thông qua các method có tên nghiệp vụ.

~~~typescript
import {
  Injectable,
  Signal,
  computed,
  signal,
} from '@angular/core';

@Injectable()
export class QuantityEditor {
  private readonly _quantity = signal(1);
  private readonly _unitPriceVnd = signal(150000);

  readonly quantity: Signal<number> =
    this._quantity.asReadonly();

  readonly unitPriceVnd: Signal<number> =
    this._unitPriceVnd.asReadonly();

  readonly totalVnd = computed(() =>
    this._quantity() * this._unitPriceVnd()
  );

  requestQuantity(next: number): boolean {
    if (!Number.isInteger(next) || next < 1 || next > 20) {
      return false;
    }

    this._quantity.set(next);
    return true;
  }

  // Lệnh này thuộc owner của bảng giá, không phải template:
  applyConfirmedPrice(nextPriceVnd: number): void {
    if (!Number.isSafeInteger(nextPriceVnd)
        || nextPriceVnd < 0) {
      throw new Error('Đơn giá không hợp lệ');
    }

    this._unitPriceVnd.set(nextPriceVnd);
  }
}
~~~

Component sử dụng:

~~~typescript
import { Component, inject } from '@angular/core';
import { QuantityEditor } from './quantity-editor';

@Component({
  selector: 'app-quantity-editor',
  standalone: true,
  providers: [QuantityEditor],
  template: `
    <p>Số lượng: {{ editor.quantity() }}</p>
    <p>Tổng tạm tính: {{ editor.totalVnd() }} VND</p>
    <button type="button" (click)="changeQuantity(3)">
      Chọn 3
    </button>
  `,
})
export class QuantityEditorComponent {
  readonly editor = inject(QuantityEditor);

  changeQuantity(next: number): void {
    const accepted = this.editor.requestQuantity(next);

    if (!accepted) {
      // Hiển thị thông báo phù hợp với UX ứng dụng.
    }
  }
}
~~~

**Điều đạt được:** template đọc giá và tổng tiền nhưng không có `editor.quantity.set(...)`; mọi lần đổi số lượng phải đi qua `requestQuantity`. Cách đặt `providers:[QuantityEditor]` khiến mỗi instance component có editor riêng. Nếu nhiều component cần dùng chung nguồn canonical, scope owner phải nâng lên phù hợp (feature service hoặc Store).

**Ranh giới quyền trong TypeScript không phải ranh giới bảo mật:** method công khai của service vẫn có thể được code client khác gọi. Đóng gói giúp giới hạn đường cập nhật và bảo vệ bất biến ở mức kiến trúc; backend vẫn phải xác thực, phân quyền và kiểm tra mọi mutation liên quan dữ liệu nghiệp vụ. Method `applyConfirmedPrice(...)` chỉ nên được gọi trong luồng đã xác minh phản hồi từ nguồn giá, không phải bởi mọi template.

### Read-only Signal không có nghĩa object sâu được đóng băng

`asReadonly()` chặn API `set/update` ở lớp Signal được cấp ra; nó **không deep-freeze** một object hoặc array chứa bên trong. Nếu consumer nhận một mảng object rồi đột biến tại chỗ, trạng thái vẫn bị sửa mà không qua method owner.

~~~typescript
import { signal } from '@angular/core';

interface CartLine {
  readonly id: string;
  readonly quantity: number;
}

const internalLines = signal<readonly CartLine[]>([
  { id: 'p1', quantity: 1 },
]);

const readonlyLines = internalLines.asReadonly();

// Không làm:
// (readonlyLines() as CartLine[])[0].quantity = 99;
// Ép kiểu/mutation tại chỗ phá ranh giới owner.
~~~

Nên dùng cấu trúc dữ liệu bất biến ở cấp type, không ép kiểu để sửa, và cập nhật bằng cách tạo object/array mới trong method owner. Khi cần bảo vệ khỏi code không tin cậy, có thể freeze hoặc copy theo chính sách rõ ràng; TypeScript `readonly` là hỗ trợ compile-time, không phải bảo mật runtime.

## 6. Chuyển trạng thái bằng command, không phát tán lệnh set

Một command tốt diễn đạt điều người dùng **muốn làm**, không diễn đạt tất cả chi tiết lưu trữ nội bộ. Ví dụ:

~~~text
UI:           "Tăng số lượng sản phẩm p1 thêm 1"
Command:      incrementQuantity("p1")
Domain owner:  tìm dòng p1, kiểm tra giới hạn, áp bản cập nhật bất biến
Read model:    tính total từ các dòng mới
Server:        nếu đây là giỏ hàng server, gửi PATCH theo hợp đồng
~~~

Trong một owner local, có thể dùng `signal.update` để biến đổi bất biến:

~~~typescript
import { Injectable, computed, signal } from '@angular/core';

interface CartLine {
  readonly productId: string;
  readonly quantity: number;
  readonly unitPriceVnd: number;
}

@Injectable()
export class LocalCartState {
  private readonly _lines = signal<readonly CartLine[]>([]);

  readonly lines = this._lines.asReadonly();

  readonly totalVnd = computed(() =>
    this._lines().reduce(
      (sum, item) =>
        sum + item.quantity * item.unitPriceVnd,
      0
    )
  );

  addProduct(productId: string, unitPriceVnd: number): void {
    if (!productId || !Number.isSafeInteger(unitPriceVnd)
        || unitPriceVnd < 0) {
      throw new Error('Đầu vào không hợp lệ');
    }

    this._lines.update((current) => {
      const exists = current.some(
        (item) => item.productId === productId
      );

      if (exists) {
        return current.map((item) =>
          item.productId === productId
            ? { ...item, quantity: item.quantity + 1 }
            : item
        );
      }

      return [
        ...current,
        { productId, quantity: 1, unitPriceVnd },
      ];
    });
  }

  removeProduct(productId: string): void {
    this._lines.update((current) =>
      current.filter((item) => item.productId !== productId)
    );
  }
}
~~~

`LocalCartState` minh họa local cart. Nếu đơn giá đến từ backend và có thể đổi, **không cho UI truyền một giá tùy ý rồi tin đây là giá thanh toán chính thức**. Backend vẫn có quyền quyết định giá/stock/tổng tiền lúc đặt hàng. Có thể tách `productId` và quantity như intent, còn price lấy từ catalog snapshot có nguồn xác nhận riêng.

### Vì sao API command tốt hơn “public writable mọi nơi”?

- Có một nơi để kiểm tra `quantity >= 1` hoặc số lượng tối đa.
- Có một nơi ghi telemetry hoặc phát business event có chủ đích.
- Consumer không biết cấu trúc `signal`/reducer lưu trữ bên trong.
- Nếu sau này chuyển từ local state sang NgRx Store, component vẫn gọi một intent tương tự.
- Test xác nhận một command đổi đúng các field được phép, không cần kiểm thử toàn bộ template.

**Một command không nhất thiết là HTTP call.** `toggleExpanded()` có thể chỉ đổi local UI; `saveProfile()` có thể gửi PATCH; `logout()` có thể reset nhiều scope. Điều quan trọng là **write authority được xác định và đặt tên**.

## 7. Quyền ghi và phạm vi sống không phải cùng một vấn đề

Owner có hai mặt:

- **Ai được phép ghi?** Cấu trúc API và invariant.
- **Owner tồn tại bao lâu?** Component, cây component, route, feature, một phiên đăng nhập hay root application.

Một bộ lọc chỉ dùng trong một dialog có thể đặt trong component. Một selected workspace chung toàn ứng dụng có thể được đặt trong session/feature service. Dữ liệu server dùng lại ở nhiều route có thể nằm trong một feature cache hoặc NgRx Store. Nhưng **đặt ở root không tự làm cho dữ liệu đúng**; nếu root cache giữ dữ liệu user A sau logout, nó có thể là nguồn lộ dữ liệu sang user B.

| Scope | Dạng state phù hợp | Điểm dễ sai |
|---|---|---|
| Component | Tooltip, input tạm, draft ngắn | Component chết thì draft mất — có phù hợp UX? |
| Scoped service (providers ở feature/component) | Wizard, editor phức tạp, danh sách theo route | Nếu provide sai chỗ sẽ tạo nhiều owner |
| Root service | Auth/session, cấu hình chung, cache có chính sách | Không reset theo user/tenant |
| NgRx feature state | Dữ liệu nghiệp vụ chia sẻ và cập nhật qua action/reducer | Dùng Store cho mọi hover/menu |
| Router URL | Search/filter/page cần deep link, Back/Forward | Nhét token/draft riêng tư vào URL |
| Backend | Dữ liệu canonical, quyền, transaction | Tin vào field derived/price do client gửi |

Ví dụ một component cung cấp owner riêng:

~~~typescript
@Component({
  selector: 'app-cart-panel',
  standalone: true,
  providers: [LocalCartState],
  template: `
    <p>Tạm tính: {{ cart.totalVnd() }} VND</p>
  `,
})
export class CartPanelComponent {
  readonly cart = inject(LocalCartState);
}
~~~

Snippet giả định đã import `Component`, `inject` và class `LocalCartState` từ ví dụ trước. Hai panel tạo ở hai vị trí khác nhau có **hai instance** cart độc lập vì cung cấp service tại component. Nếu sản phẩm yêu cầu **một giỏ hàng chung** xuyên nhiều màn hình, đây là scope sai: phải chuyển owner sang tầng chia sẻ và bổ sung chính sách reset theo phiên.

### Một quy tắc tránh “split-brain state”

Nếu hai component phải nhìn **cùng một bản ghi canonical trong cùng phạm vi**, đừng để cả hai tự coi instance state của mình là nguồn chung. Chọn một feature owner hoặc query cache, rồi các component nhận read model từ nó. Ngược lại, hai modal chỉnh sửa hai phiên khác nhau **có thể cần hai draft riêng**, dù cùng đọc một bản ghi server. Không phải mọi bản sao đều sai; sai khi cả hai bản sao cùng tự nhận thẩm quyền commit cho một sự thật.

## 8. Khi nào có thể có nhiều nguồn mà vẫn đúng?

Mô hình “một nguồn sự thật” thường bị hiểu quá cứng nhắc. Một hệ thống có thể đồng thời có:

1. **Backend canonical state:** bản ghi đã commit.
2. **Client confirmed snapshot:** kết quả GET gần nhất cho entity/scope.
3. **Optimistic overlay:** giá trị dự đoán trong lúc command đang chờ.
4. **Editor draft:** nội dung chưa lưu của người dùng.
5. **Derived view model:** kết quả render kết hợp các lớp trên.

Điều kiện để không mâu thuẫn là **mỗi lớp có ngữ nghĩa và authority khác nhau**, không phải năm writable Signal đều được gọi là `currentProduct`.

~~~text
Server canonical:          title="Báo cáo", version=3
Client confirmed snapshot: title="Báo cáo", version=3
Editor draft:              title="Báo cáo tháng"
Optimistic overlay:        (không có)
View editor:               "Báo cáo tháng" + nhãn "Chưa lưu"
View list:                 "Báo cáo" + version=3

Sau khi Save thành công:
Server canonical:          title="Báo cáo tháng", version=4
Client confirmed snapshot: title="Báo cáo tháng", version=4
Editor draft:              đóng hoặc đặt lại
~~~

**Một nguồn canonical cho một sự thật; nhiều representation chỉ hợp lệ khi chúng được phân vai và có quy tắc chuyển trạng thái minh bạch.**

Các phần còn lại dùng sự phân vai này để xét Angular Reactive Forms, RxJS/HTTP, NgRx, Router và kiểm thử.

## 9. Reactive Forms là owner của draft, không phải của bản ghi server

Một FormControl có thể là nguồn chân lý **cho những gì người dùng đang nhập**, nhưng không phải nguồn chân lý **cho dữ liệu đã được lưu**.

Giả sử server trả về:

~~~typescript
interface Profile {
  readonly userId: string;
  readonly displayName: string;
  readonly email: string;
  readonly version: number;
}
~~~

Bản ghi đã được xác nhận là `Profile`. Khi mở editor, ứng dụng tạo một **bản nháp độc lập** từ snapshot đó.

~~~typescript
import {
  FormControl,
  FormGroup,
  Validators,
} from '@angular/forms';

interface Profile {
  readonly userId: string;
  readonly displayName: string;
  readonly email: string;
  readonly version: number;
}

const editor = new FormGroup({
  displayName: new FormControl('', {
    nonNullable: true,
    validators: [Validators.required],
  }),
  email: new FormControl('', {
    nonNullable: true,
    validators: [Validators.required, Validators.email],
  }),
});

// Snapshot của server được giữ riêng, không làm mutable form state.
let confirmed: Profile | null = null;

function openEditor(profile: Profile): void {
  confirmed = profile;

  editor.reset({
    displayName: profile.displayName,
    email: profile.email,
  });
}

function buildSaveCommand() {
  if (!confirmed || editor.invalid || editor.pending) {
    return null;
  }

  return {
    userId: confirmed.userId,
    expectedVersion: confirmed.version,
    changes: editor.getRawValue(),
  };
}
~~~

**Authority ở đây được chia có chủ đích:**

- `editor` có quyền thay **draft** khi người dùng gõ.
- `confirmed` là snapshot chỉ đọc về bản ghi đã được server xác nhận.
- `buildSaveCommand()` chỉ tạo **đề xuất thay đổi**, chưa tự xác nhận rằng server đã lưu.
- Server nhận lệnh và kiểm tra version/quyền/validation; sau response success, owner của confirmed state mới cập nhật giá trị canonical hoặc yêu cầu GET lại.

### Đừng đồng bộ hai chiều form và writable Signal bằng effect

~~~typescript
// PHẢN VÍ DỤ kiến trúc:
//
// form.valueChanges.subscribe(v => profileSignal.set(v));
// effect(() => form.setValue(profileSignal()));
//
// Form và Signal cùng tự coi mình có quyền ghi cùng một giá trị.
// form.setValue mặc định còn phát valueChanges.
~~~

Nếu muốn đọc form bằng Signals, có thể tạo **bridge một chiều**:

~~~typescript
import { computed } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { startWith } from 'rxjs';

// Đặt trong injection context của component.
// editor là FormGroup được tạo bên trên.
const draft = toSignal(
  editor.valueChanges.pipe(
    startWith(editor.value)
  ),
  { initialValue: editor.value }
);

const normalizedName = computed(() =>
  (draft().displayName ?? '').trim()
);
~~~

`FormGroup` vẫn là owner writable. `draft` là một Signal chỉ đọc phản ánh form; `normalizedName` được suy ra. Nếu code chương trình gọi `editor.patchValue(..., { emitEvent: false })`, stream `valueChanges` không phát, nên bridge không tự biết — phải xác định rõ chính sách event emission.

### Khi GET mới trả về trong lúc form đang dirty

Không có quy tắc “luôn reset form theo response”. Nếu người dùng đang nhập, một GET refresh có thể thay snapshot canonical nhưng **không nên tự động ghi đè draft**. Các lựa chọn hợp lệ:

1. Form pristine: cập nhật từ server mới nếu không có chỉnh sửa.
2. Form dirty: giữ draft, hiển thị “Dữ liệu đã thay đổi”, so sánh version.
3. Bản ghi mất quyền truy cập: khóa chức năng lưu, xử lý phiên và phân quyền.
4. Người dùng hủy: bỏ draft, quay về dữ liệu server đã xác nhận gần nhất.

**Bản nháp là một nguồn sự thật độc lập cho ý định nhập**, có thời hạn và quyền ghi riêng; nó không cạnh tranh với backend về việc quyết định bản ghi đã commit.

## 10. Derived state: quyền cập nhật thuộc về phép tính, không thuộc consumer

Ví dụ tổng tiền, số lượng kết quả lọc, khả năng bấm nút lưu hoặc trạng thái rỗng đều có thể tính từ các nguồn khác. Một derived state đúng nghĩa **không cần API ghi trực tiếp**.

~~~typescript
import { computed, signal } from '@angular/core';

interface Item {
  readonly id: string;
  readonly priceVnd: number;
  readonly quantity: number;
}

const lines = signal<readonly Item[]>([]);
const search = signal('');
const saving = signal(false);

const totalVnd = computed(() =>
  lines().reduce(
    (sum, item) => sum + item.priceVnd * item.quantity,
    0
  )
);

const visible = computed(() =>
  lines().filter((item) => item.id.includes(search().trim()))
);

const canSubmit = computed(() =>
  lines().length > 0 && !saving()
);
~~~

**Giữ source nhỏ và có ý nghĩa**, không sao chép mọi view model thành writable Signal thứ hai. Khi `lines` đổi, `totalVnd` và `visible` được tính theo dữ liệu hiện tại; khi `saving` đổi, `canSubmit` cập nhật theo điều kiện. Với thao tác ghi có ảnh hưởng tiền, `canSubmit()` chỉ là **hướng dẫn UI**, không thay thế backend kiểm tra lại quyền, số lượng, đơn giá và trạng thái sản phẩm.

### Dynamic dependency của computed

~~~typescript
import { computed, signal } from '@angular/core';

const showDiscount = signal(false);
const priceVnd = signal(100000);
const discountVnd = signal(10000);

const displayPriceVnd = computed(() =>
  showDiscount()
    ? priceVnd() - discountVnd()
    : priceVnd()
);
~~~

Khi `showDiscount()` là `false`, nhánh `discountVnd()` không được đọc trong lần tính đó. Angular Signals theo dõi dependency động dựa trên **những Signal thật sự được đọc**. Đây là lý do nên diễn đạt derived state bằng hàm thuần không có side effect: phép tính có thể được đánh giá lại theo nhu cầu mà không phát HTTP/dispatch action ngoài ý muốn.

### linkedSignal: writable hợp lệ nhưng không được biến thành quyền ghi vô hạn

Có giá trị **vừa do người dùng thay đổi**, vừa bị giới hạn bởi nguồn khác: ví dụ lựa chọn sản phẩm trong danh sách kết quả hiện hành. `linkedSignal` có thể giữ lựa chọn khi còn hợp lệ, fallback khi danh sách thay đổi.

~~~typescript
import { linkedSignal, signal } from '@angular/core';

interface Option {
  readonly id: string;
  readonly label: string;
}

const options = signal<readonly Option[]>([
  { id: 'a', label: 'A' },
  { id: 'b', label: 'B' },
]);

const selectedId = linkedSignal({
  source: () => options(),
  computation: (current, previous) => {
    const oldId = previous?.value ?? null;

    return oldId && current.some((item) => item.id === oldId)
      ? oldId
      : current[0]?.id ?? null;
  },
});

selectedId.set('b');
options.set([{ id: 'c', label: 'C' }]);

console.log(selectedId()); // 'c' sau khi source được đánh giá lại.
~~~

`linkedSignal` vẫn cho phép `set('some-invalid-id')` từ code có quyền ghi; nó **không thay thế method validate lựa chọn**. Chọn `computed` cho số tiền và số lượng kết quả thuần dẫn xuất; chọn `linkedSignal` khi thật sự có một selection writable được điều chỉnh theo source. Cần đưa user/workspace vào phạm vi source nếu selection không được giữ qua các phiên khác nhau.

## 11. Server state: GET là dữ liệu đến, mutation là một command

Một HTTP GET trả về **snapshot**, không cấp quyền cho mọi component tự gọi `set` lên một object canonical chung. Một HTTP PATCH là **yêu cầu** thay đổi, không đồng nghĩa thay đổi đã được server chấp nhận.

~~~text
User edit -> Draft -> Save command -> PATCH/Persistence
                                  |           |
                                  |           +-- 200/204: xác nhận, refresh
                                  |           +-- 409/412: phiên bản cũ
                                  |           +-- 403: thiếu quyền
                                  |           +-- network error: chưa biết kết quả
                                  |
                                  +-- Không tự cập nhật confirmed state
                                      thành "đã lưu" trước khi có quy tắc
                                      optimistic rõ ràng.
~~~

Ở phía client, có thể chọn một feature owner để quản lý snapshot. Khi dự án thay đổi, cần bảo vệ kết quả GET không thuộc phạm vi hiện hành.

~~~typescript
import { Injectable, computed, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  toObservable,
  toSignal,
} from '@angular/core/rxjs-interop';
import {
  catchError,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';

interface ProjectTask {
  readonly id: string;
  readonly projectId: string;
  readonly title: string;
  readonly done: boolean;
  readonly version: number;
}

type TaskLoad =
  | { kind: 'idle' }
  | { kind: 'loading'; projectId: string }
  | {
      kind: 'ready';
      projectId: string;
      tasks: readonly ProjectTask[];
    }
  | {
      kind: 'error';
      projectId: string;
      message: string;
    };

@Injectable()
export class ProjectTasksReader {
  private readonly http = inject(HttpClient);

  private readonly _projectId = signal('alpha');
  private readonly _refreshEpoch = signal(0);

  readonly projectId = this._projectId.asReadonly();

  private readonly params = computed(() => ({
    projectId: this._projectId(),
    refreshEpoch: this._refreshEpoch(),
  }));

  // Reader sở hữu một pipeline HTTP tại một thời điểm.
  private readonly received = toSignal(
    toObservable(this.params).pipe(
      switchMap(({ projectId }) =>
        this.http.get<ProjectTask[]>(
          '/api/projects/' + encodeURIComponent(projectId) + '/tasks'
        ).pipe(
          map((tasks): TaskLoad => ({
            kind: 'ready',
            projectId,
            tasks,
          })),
          startWith<TaskLoad>({ kind: 'loading', projectId }),
          catchError(() =>
            of<TaskLoad>({
              kind: 'error',
              projectId,
              message: 'Không tải được nhiệm vụ.',
            })
          )
        )
      )
    ),
    { initialValue: { kind: 'idle' } as TaskLoad }
  );

  // Không công bố snapshot dự án cũ như state dự án mới
  // trong khoảng Angular đang ổn định hóa toObservable.
  readonly state = computed<TaskLoad>(() => {
    const currentProjectId = this._projectId();
    const received = this.received();

    if (received.kind === 'idle') {
      return { kind: 'loading', projectId: currentProjectId };
    }

    return received.projectId === currentProjectId
      ? received
      : { kind: 'loading', projectId: currentProjectId };
  });

  changeProject(projectId: string): void {
    if (projectId.length === 0
        || projectId === this._projectId()) {
      return;
    }

    this._projectId.set(projectId);
  }

  reload(): void {
    this._refreshEpoch.update((current) => current + 1);
  }
}
~~~

**Ai được ghi?**

- Chỉ `ProjectTasksReader` viết `_projectId` và `_refreshEpoch`.
- `HttpClient`/pipeline xuất dữ liệu nhận được; consumer không nhận writable `received`.
- `state` là một `computed` chỉ đọc, gắn với identity `projectId` hiện tại để tránh render dữ liệu dự án cũ.
- Component được gọi `changeProject`/`reload` nhưng không được tự thay nội dung `TaskLoad.ready`.

`switchMap` ngừng subscription GET cũ khi **tham số mới phát tới pipeline**, giảm request dư và tránh result cũ đến sau result mới. Tuy nhiên, `toObservable(signal)` phản ánh state theo cơ chế ổn định hóa của Angular, không cam kết phát mọi lần `set` đồng bộ; guard `projectId` của `state` giúp che snapshot cũ trong khoảng chờ. Chưa có mutation ở reader này; việc ghi Task lên server phải thuộc command service riêng và có quy tắc commit.

**Ranh giới dữ liệu:** `http.get<ProjectTask[]>()` chỉ là kiểu compile-time, không tự xác thực JSON runtime. Trong ứng dụng thực, backend phải xác thực/phân quyền, còn client nên validate DTO nếu nguồn không đáng tin hoặc hợp đồng thay đổi.

## 12. Ai được sửa Store trong NgRx: action, reducer và Effects

NgRx đưa quyền cập nhật store về **reducer** thông qua **action**. Component và Effects có thể dispatch action, nhưng không trực tiếp sửa state của Store.

~~~mermaid
flowchart LR
    UI["Component"] -->|"dispatch LoadRequested"| A["Actions"]
    A --> E["NgRx Effect"]
    E -->|"HTTP GET"| API["Backend"]
    API -->|"Succeeded / Failed"| A
    A --> R["Reducer: transition bất biến"]
    R --> S["Store snapshot"]
    S --> SEL["Selectors / selectSignal"]
    SEL --> UI
~~~

Cần phân biệt:

- **Action:** mô tả một sự kiện/ý định, chẳng hạn `LoadRequested`, `LoadSucceeded`, `LoadFailed`.
- **Effect:** điều phối side effect bất đồng bộ; không phải nơi tự sửa object Store một cách trực tiếp.
- **Reducer:** hàm thuần nhận state hiện tại và action để tạo state mới; là **cổng ghi của client Store**.
- **Selector:** read model thuần, có thể memoize; không có API `set`.
- **Backend:** vẫn là nguồn thẩm quyền cho bản ghi đã commit.

### Ví dụ feature trạng thái và action có vai trò rõ

~~~typescript
import {
  createActionGroup,
  props,
} from '@ngrx/store';

interface Task {
  readonly id: string;
  readonly title: string;
  readonly version: number;
}

export const TaskActions = createActionGroup({
  source: 'Tasks',
  events: {
    'Load Requested': props<{ projectId: string }>(),
    'Load Succeeded': props<{
      projectId: string;
      tasks: readonly Task[];
    }>(),
    'Load Failed': props<{
      projectId: string;
      message: string;
    }>(),
  },
});
~~~

Reducer là owner snapshot phía client:

~~~typescript
import {
  createFeature,
  createReducer,
  on,
} from '@ngrx/store';
import { TaskActions } from './task.actions';

interface Task {
  readonly id: string;
  readonly title: string;
  readonly version: number;
}

type LoadStatus = 'idle' | 'loading' | 'ready' | 'error';

interface TasksState {
  readonly projectId: string | null;
  readonly tasks: readonly Task[];
  readonly status: LoadStatus;
  readonly error: string | null;
}

const initialState: TasksState = {
  projectId: null,
  tasks: [],
  status: 'idle',
  error: null,
};

export const tasksFeature = createFeature({
  name: 'tasks',
  reducer: createReducer(
    initialState,

    on(TaskActions.loadRequested, (state, { projectId }) => ({
      ...state,
      projectId,
      tasks: [],    // Không render tasks của scope trước.
      status: 'loading' as const,
      error: null,
    })),

    on(TaskActions.loadSucceeded, (state, { projectId, tasks }) =>
      state.projectId === projectId
        ? {
            ...state,
            tasks,
            status: 'ready' as const,
            error: null,
          }
        : state // Kết quả scope cũ bị từ chối.
    ),

    on(TaskActions.loadFailed, (state, { projectId, message }) =>
      state.projectId === projectId
        ? {
            ...state,
            status: 'error' as const,
            error: message,
          }
        : state
    )
  ),
});
~~~

Reducer này **không dùng mutation** `state.tasks.push(...)` hay `state.status = ...`. Mỗi action tạo state object mới, trừ khi đó là response cũ cần bỏ qua thì trả chính `state`. Trong ứng dụng đa user/tenant hoặc có thể gọi lại cùng project nhiều lần, guard chỉ theo `projectId` **chưa đủ**; thêm session/request ID để phân biệt hai lượt khác nhau cùng ID.

### Effect chỉ điều phối I/O và phát action kết quả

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
import { TaskActions } from './task.actions';

interface Task {
  readonly id: string;
  readonly title: string;
  readonly version: number;
}

@Injectable()
export class TaskEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(TaskActions.loadRequested),
      switchMap(({ projectId }) =>
        this.http.get<Task[]>(
          '/api/projects/' + encodeURIComponent(projectId) + '/tasks'
        ).pipe(
          map((tasks) =>
            TaskActions.loadSucceeded({ projectId, tasks })
          ),
          catchError(() =>
            of(TaskActions.loadFailed({
              projectId,
              message: 'Không thể tải dữ liệu.',
            }))
          )
        )
      )
    )
  );
}
~~~

Với GET chỉ cần dữ liệu mới nhất, `switchMap` thường phù hợp. Nhưng nếu component được phép dispatch nhiều yêu cầu **cùng projectId** ở những thời điểm khác nhau, một request cũ đã hoàn tất có thể bị lẫn nếu chỉ dựa vào project ID. Với phiên đăng nhập, cần mở rộng action/feature state bằng `requestId` và `sessionEpoch`, và reducer chỉ chấp nhận response khớp lượt hiện hành.

### Mẫu dùng Store trong component

~~~typescript
import { Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { tasksFeature } from './tasks.feature';
import { TaskActions } from './task.actions';

@Component({
  selector: 'app-task-overview',
  standalone: true,
  template: `
    <p>Trạng thái: {{ status() }}</p>
    <button type="button" (click)="reload()">Tải lại</button>
  `,
})
export class TaskOverviewComponent {
  private readonly store = inject(Store);

  readonly status = this.store.selectSignal(
    tasksFeature.selectStatus
  );

  reload(): void {
    this.store.dispatch(
      TaskActions.loadRequested({ projectId: 'alpha' })
    );
  }
}
~~~

Ở đây component dispatch intent, selector trả read-only Signal. Nếu thêm `this.store.selectSignal(selectTasks)` rồi sao chép sang `localTasks.set(...)` bằng effect vô điều kiện, bạn đã tạo thêm owner writable không cần thiết.

## 13. Command ghi server, vòng đời callback và request identity

**Quyền ghi client không đồng nghĩa quyền ghi server.** Một domain service có thể nhận lệnh `renameTask` và phát PATCH, nhưng chính server xác thực quyền, kiểm tra version và quyết định commit.

~~~typescript
interface RenameTaskCommand {
  readonly projectId: string;
  readonly taskId: string;
  readonly title: string;
  readonly expectedVersion: number;
}

interface Task {
  readonly id: string;
  readonly projectId: string;
  readonly title: string;
  readonly version: number;
}
~~~

Khi người dùng bấm Lưu, gửi snapshot của lệnh. Không để callback tham chiếu lại các giá trị mutable đang thay đổi rồi ghi vào entity khác:

~~~typescript
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class TaskCommandApi {
  private readonly http = inject(HttpClient);

  rename(command: RenameTaskCommand): Observable<Task> {
    const url =
      '/api/projects/' + encodeURIComponent(command.projectId)
      + '/tasks/' + encodeURIComponent(command.taskId);

    return this.http.patch<Task>(url, {
      title: command.title,
      expectedVersion: command.expectedVersion,
    });
  }
}
~~~

`TaskCommandApi.rename` chỉ **gửi đề xuất**. Nó không nhận một writable Signal tùy ý từ component để `set` sau thành công; một feature owner/Store xử lý response, đối chiếu identity/version và cập nhật snapshot canonical. Việc chọn ai subscribe vào `Observable` cũng cần rõ: với một mutation quan trọng phải tiếp tục dù component đóng, owner của command có thể là feature-level service hoặc NgRx Effect; với tác vụ chỉ thuộc editor, teardown theo component có thể phù hợp, nhưng không được nhầm unsubscribe với rollback backend.

### Ba chiều định danh phải xét

~~~text
Entity identity:   taskId = "t1"
Scope identity:    tenantId / userId / projectId
Operation identity: requestId / mutationId / sessionEpoch

Hai response có cùng taskId nhưng khác scope hoặc
khác đời thao tác có thể không được phép cập nhật cùng một state.
~~~

Ví dụ màn hình chuyển từ dự án A sang B trong khi PATCH A đang pending: callback A không được đóng editor B hay sửa `saving` của B. Guard cần so `projectId` **và** định danh đời editor/operation.

~~~typescript
// Mẫu logic trong component có editor owner:
private editorEpoch = 0;

beginEdit(): void {
  this.editorEpoch += 1;
}

save(): void {
  const capturedEpoch = this.editorEpoch;
  const capturedProject = this.currentProjectId();

  // ... gọi command API theo snapshot ...
  // Trong next/error:
  // if (this.editorEpoch !== capturedEpoch) return;
  // if (this.currentProjectId() !== capturedProject) return;
  // Chỉ lúc ấy mới cập nhật UI editor hiện hành.
}
~~~

Guard này bảo vệ UI, **không thay thế backend authorization** và không bảo đảm server chưa thực hiện PATCH cũ. Nếu backend có cả optimistic concurrency, dùng `expectedVersion` hoặc `If-Match`/ETag; nếu có thể gọi lại do mất mạng, cần chính sách idempotency theo nghiệp vụ.

## 14. Kiểm soát đồng thời: ai thắng khi hai người cùng cập nhật?

Giả sử bản ghi version 6 đang được hai người mở:

~~~text
Server canonical:   task t1, title="Gửi báo cáo", version=6

User A mở editor:  version=6, draft="Gửi báo cáo quý 4"
User B mở editor:  version=6, draft="Gửi báo cáo năm"

B Save trước:
  PATCH {title:"Gửi báo cáo năm", expectedVersion:6}
  Server commit title mới, version=7

A Save sau:
  PATCH {title:"Gửi báo cáo quý 4", expectedVersion:6}
  Server 409 Conflict (hoặc 412 theo hợp đồng)
~~~

Nếu client ngay lập tức đặt canonical title thành giá trị A vừa gõ rồi im lặng bỏ qua 409, nó đã **chiếm quyền quyết định dữ liệu server**, phá invariant “chỉ response xác nhận mới cập nhật bản chính”.

### Quy trình xử lý conflict hợp lý

1. Không xóa draft A: người dùng đã bỏ công chỉnh sửa.
2. Giữ/chụp lại snapshot server version 7 nếu có thể tải.
3. Hiện xung đột rõ ràng; cho so sánh và sửa draft hoặc xác nhận ghi đè theo quyền.
4. Nếu gửi lại, dùng version/ETag mới và quy tắc merge cụ thể.
5. Không đưa state giao diện `isSaving=false` vào một response cũ nếu đã có command mới đang xử lý.

**Không có check version ở backend thì client gửi `expectedVersion` cũng không tự ngăn lost update.** Đây là hợp đồng xuyên tầng. Một ứng dụng có thể lựa chọn last-write-wins, nhưng đó phải là **quyết định nghiệp vụ rõ**, không phải hệ quả tình cờ của response nào đến sau.

### Các toán tử RxJS liên quan đến quyền ghi

| Toán tử | Với hai command A rồi B | Khi hợp lý |
|---|---|---|
| `switchMap` | B đến thì unsubscribe A | GET chỉ cần mới nhất; **cẩn trọng với mutation** |
| `concatMap` | Thực thi A xong mới đến B | Ghi tuần tự cần giữ thứ tự, quản lý lỗi phù hợp |
| `exhaustMap` | B có thể bị bỏ nếu A còn chạy | Chặn double-submit trong lúc gửi |
| `mergeMap` | A và B có thể chạy song song | Công việc độc lập; cần xét race theo entity |

Đối với POST/PATCH, unsubscribe trên client **không đồng nghĩa** yêu cầu đã được server hủy hoặc rollback. Chọn flattening operator theo hợp đồng nghiệp vụ (bỏ, xếp hàng, thay thế, song song), không theo tên toán tử.

**Thẩm quyền cập nhật vẫn nằm ở backend:** command queue điều phối thời điểm gửi, còn database/transaction/validation quyết định thay đổi nào được commit.

## 15. Optimistic update: quyền dự đoán khác quyền xác nhận

Một số tương tác cần phản hồi tức thì, chẳng hạn đánh dấu nhiệm vụ hoàn thành. **Optimistic UI** cho phép hiển thị trạng thái *dự đoán* trước khi backend xác nhận. Điều này **không làm thay đổi nguồn chân lý**: client chỉ thêm một lớp hiển thị tạm có thể được commit hoặc rollback.

~~~mermaid
flowchart LR
    C["Confirmed snapshot"] --> V["computed ViewModel"]
    P["Pending optimistic patches"] --> V
    U["User command"] --> P
    U --> H["HTTP PATCH"]
    H -->|"success"| C
    H -->|"success/error"| P
    H -->|"error"| E["Hiển thị lỗi, rollback overlay"]
~~~

Ví dụ có một bản ghi được xác nhận và một lớp dự đoán keyed theo entity:

~~~typescript
import { computed, signal } from '@angular/core';

interface Task {
  readonly id: string;
  readonly done: boolean;
  readonly version: number;
}

interface PendingChange {
  readonly operationId: string;
  readonly done: boolean;
}

const confirmed = signal<readonly Task[]>([
  { id: 't1', done: false, version: 3 },
]);

const pending = signal<
  Readonly<Record<string, PendingChange>>
>({});

const displayed = computed(() =>
  confirmed().map((task) => {
    const patch = pending()[task.id];

    return patch
      ? { ...task, done: patch.done }
      : task;
  })
);

function beginOptimistic(
  taskId: string,
  operationId: string,
  done: boolean,
): void {
  pending.update((current) => ({
    ...current,
    [taskId]: { operationId, done },
  }));
}

function clearIfCurrent(
  taskId: string,
  operationId: string,
): void {
  pending.update((current) => {
    if (current[taskId]?.operationId !== operationId) {
      return current;
    }

    const next = { ...current };
    delete next[taskId];
    return next;
  });
}

// Giả lập lệnh đánh dấu completed:
beginOptimistic('t1', 'op-1', true);
console.log(displayed()[0]?.done); // true, CHƯA commit.

clearIfCurrent('t1', 'op-1');
console.log(displayed()[0]?.done); // false, rollback nếu API lỗi.
~~~

Mã này chỉ mô tả read model và rollback, **không tự thực hiện HTTP**. Trong luồng success thật, owner phải nhận **canonical Task/version mới** từ backend hoặc GET lại, cập nhật `confirmed` và chỉ sau đó gỡ optimistic patch phù hợp. Nếu gỡ patch trước khi confirmed state được cập nhật, UI có thể nhấp nháy quay về giá trị cũ.

### Vì sao cần operationId?

Giả sử user bấm hoàn thành, rồi bỏ hoàn thành rất nhanh. Hai request cùng liên quan `taskId='t1'`. Nếu response lỗi của request cũ xóa `pending['t1']` vô điều kiện, nó sẽ phá dự đoán mới của thao tác thứ hai. `operationId` giúp chỉ gỡ overlay khi callback khớp **đời thao tác** mà overlay đang đại diện.

Một guard operation ID ở client **không giải quyết toàn bộ race ghi server**. Nếu hai mutation trên cùng entity được server xử lý ngược thứ tự, trạng thái cuối có thể khác dự đoán. Cần chọn chính sách xếp hàng (chẳng hạn `concatMap` theo entity), expected version/ETag hoặc command idempotency ở backend. Khi có xung đột, refetch/reconcile, không mặc định dữ liệu local “thắng” server.

### Khi không nên optimistic hóa

Với thanh toán, phân quyền, chuyển tiền hoặc nghiệp vụ có rủi ro cao, hiển thị “đã thành công” trước xác nhận thật có thể khiến người dùng đưa ra quyết định sai. Có thể hiển thị **“Đang xử lý”** hoặc **“Yêu cầu đã gửi”**, nhưng không đồng nhất với “Đã hoàn tất”.

**Phân biệt:** optimistic state là một *lớp dự đoán ở client*; server state là bản đã commit; UI phải biểu đạt rõ sự khác nhau khi nó có ý nghĩa với người dùng.

## 16. Router URL có thể là nguồn sự thật cho trạng thái điều hướng

Bộ lọc `status=open`, từ khóa tìm và trang hiện hành có thể chỉ cần local component Signal. Nhưng nếu người dùng cần chia sẻ link, Back/Forward hoặc reload mà vẫn giữ được chế độ xem, **Router URL** thường là owner hợp lý:

~~~text
/projects/alpha/tasks?status=open&page=2&q=angular
~~~

Thay vì:

~~~typescript
// ANTI-PATTERN tư duy:
// Writable signal q và Router queryParamMap cùng có quyền sửa q.
// effect A: thấy q đổi -> navigate(...)
// effect B: thấy Router đổi -> q.set(...)
// Hai effect có thể phản hồi qua lại hoặc mất thông tin history.
~~~

Hãy chọn một chiều chuẩn: **UI điều hướng bằng command, Router phát state và component chỉ đọc**.

~~~typescript
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';
import { map } from 'rxjs';

type Filter = 'all' | 'open' | 'closed';

function parseFilter(input: string | null): Filter {
  return input === 'open' || input === 'closed'
    ? input
    : 'all';
}

@Component({
  selector: 'app-tasks-filter',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p>Chế độ: {{ filter() }}</p>
    <button type="button" (click)="choose('open')">
      Chưa hoàn thành
    </button>
    <button type="button" (click)="choose('all')">
      Tất cả
    </button>
  `,
})
export class TasksFilterComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);

  readonly filter = toSignal(
    this.route.queryParamMap.pipe(
      map((params) => parseFilter(params.get('status')))
    ),
    {
      initialValue: parseFilter(
        this.route.snapshot.queryParamMap.get('status')
      ),
    }
  );

  choose(next: Filter): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { status: next, page: 1 },
      queryParamsHandling: 'merge',
    });
  }
}
~~~

Ở đây Router là nguồn giá trị `status`. Việc chọn `open` dẫn đến một navigation; Observable route phản ánh trạng thái mới, `toSignal` đưa nó về read-only Signal cho template.

**Không đưa dữ liệu bí mật vào URL** chỉ vì cần “single source of truth”. Password, access token, bản nháp chứa PII hoặc dữ liệu nhạy cảm có thể bị lưu ở browser history, log và referrer. Source of truth phải đi cùng **quyền truy cập và chính sách lưu trữ**.

### Kết hợp URL query và API GET

Khi status/page thay đổi kết quả backend trả về, những chiều này thuộc **query identity của GET**. Nếu danh sách đã tải toàn bộ và filter chỉ đổi presentation, dùng `computed` để lọc tại client. Không tự phát GET vì một cờ hover thay đổi; cũng không tính tổng số kết quả toàn hệ thống bằng `visibleTasks().length` nếu backend chỉ gửi một trang.

## 17. Quyền cập nhật theo phiên: user, tenant, workspace và logout

Trạng thái nghiệp vụ hiếm khi chỉ được định danh bằng `entityId`. Trong ứng dụng đa tài khoản, cùng ID có thể có quyền hiển thị/ghi khác nhau theo user, tenant, workspace, session. Một root service giữ cache mãi có thể vô tình phát snapshot của user A cho user B khi đăng nhập tiếp trong cùng tab.

**Nguồn sự thật của session** nên được quản lý ở auth layer, không để component con tự đặt `userId` tùy ý. UI có thể có read-only session scope nhưng không tự quyết định mình đã xác thực.

~~~typescript
import { Injectable, signal } from '@angular/core';

interface SessionScope {
  readonly userId: string;
  readonly tenantId: string;
  readonly epoch: number;
}

@Injectable({ providedIn: 'root' })
export class SessionView {
  private readonly _scope = signal<SessionScope | null>(null);
  private epoch = 0;

  readonly scope = this._scope.asReadonly();

  // Chỉ được gọi từ auth coordinator đã xác minh credential.
  applyVerifiedLogin(
    userId: string,
    tenantId: string,
  ): void {
    this.epoch += 1;

    this._scope.set({
      userId,
      tenantId,
      epoch: this.epoch,
    });
  }

  applyLogout(): void {
    this.epoch += 1;
    this._scope.set(null);
  }
}
~~~

Code này minh họa scope state **sau khi auth layer đã xác minh phiên**, không phải một cơ chế đăng nhập hoàn chỉnh. Backend vẫn phải kiểm tra cookie/token và quyền truy cập thực tế, không tin vào `userId/tenantId` do client gửi.

Khi scope chuyển từ A sang B:

1. Những GET còn pending cho A phải bị hủy hoặc kết quả phải bị bỏ qua.
2. Confirmed cache/NgRx feature state chứa dữ liệu A phải được reset/cô lập theo scope.
3. Editor draft, selection, bộ lọc và optimistic overlay thuộc A cần được loại bỏ nếu không còn hợp lệ.
4. Response của command A không được ghi lên UI B: đối chiếu `sessionEpoch`, tenant, operation ID.
5. Backend phải xác thực **từng request**, kể cả khi UI đã reset.

~~~text
GET response identity:
  { userId, tenantId, sessionEpoch, entityId, requestId }

Chỉ commit vào client state nếu response phù hợp với
scope và request hiện hành.
Không phải cứ có cùng entityId là an toàn.
~~~

**Unsubscribe không xóa dữ liệu đã có trong Store.** Một luồng RxJS bị hủy không đồng nghĩa cache `shareReplay`, Signals hoặc persisted storage đã bị xóa. Cần action/reset policy riêng khi logout.

### Chú ý khi dùng localStorage

Với cấu hình hiển thị công khai như theme, localStorage có thể hợp lý. Nhưng với access token, dữ liệu sức khỏe/tài chính, đơn hàng riêng tư hoặc bản nháp cá nhân, cần chính sách bảo mật cụ thể; không dùng persistence mặc định như một “nguồn sự thật” vì tiện. LocalStorage là **một bản sao trên thiết bị**, không phải xác thực/authorization của server.

## 18. Bảng quyết định thực tế: chọn source, owner, write API và lifecycle

Khi review một tính năng, ghi bốn cột trước khi chọn thư viện:

| Trường hợp | Nguồn sự thật | Bên có quyền ghi | Cách đọc/derived | Khi reset hoặc đồng bộ |
|---|---|---|---|---|
| Modal chi tiết đang mở | Component local | `open()/close()` event handler | `isOpen()` | Khi đóng hoặc component bị hủy |
| Số lượng dự kiến trong editor | Form/Signal local | Handler kiểm tra giới hạn | `computed` tiền tạm tính | Hủy editor, đổi sản phẩm hoặc Save |
| Giá sản phẩm chính thức | Backend; confirmed cache ở feature owner | Backend sau command hợp lệ | Selector/read-only Signal | Refresh/response/invalidation, đổi scope |
| Danh sách nhiệm vụ server | Backend, client feature cache | Reducer hoặc feature owner nhận success | `selectSignal`, `computed` | Đổi project, logout, refresh |
| Tổng tiền client hiển thị | Derived từ cart/price snapshot | **Không có set trực tiếp** | `computed`/selector | Tự đổi khi source đổi |
| Tên người dùng đang nhập | FormControl | Input event/FormControl method | `valueChanges`/`toSignal` | Reset form, đóng editor |
| Lỗi kiểm tra tên bất đồng bộ | Angular Forms validation owner | Validator trả errors/null | `statusChanges`, `hasError` | Giá trị đổi/validator revalidate |
| Bộ lọc cần deep link | Router URL | `Router.navigate` | `queryParamMap` → `toSignal` | Navigation/Back/Forward |
| Chỉ số hover | Component | Pointer event handler | Direct Signal | Rời component |
| Saving/loading | Owner của operation | Pipeline/command handler | `computed` view state | Lượt operation hoàn tất/hủy |
| Optimistic checkbox | Pending overlay của feature | Begin/reconcile/rollback command | `computed` kết hợp confirmed | Success/error/op ID mới |
| Auth scope | Auth coordinator | Verified login/logout | Read-only session Signal | Logout/đổi tenant/timeout |
| Permission/role thực tế | Backend | Auth/admin được ủy quyền | Response có scope, cache chính sách | Phiên đổi, quyền bị thu hồi |

**Câu hỏi quan trọng nhất:** nếu một nơi khác muốn thay giá trị này, nó cần gọi **method có tên nghiệp vụ** hay có thể gọi thẳng `signal.set`? Với canonical hoặc state có invariant, một API công khai cho mọi nơi gọi `set` là dấu hiệu cần đánh giá lại.

### Tách “request to change” và “confirmed change” trong event vocabulary

| Tên event/command | Ngữ nghĩa | Có được cập nhật confirmed state ngay? |
|---|---|---|
| `UserChangedDraftTitle` | Người dùng đang gõ | Không; chỉ draft |
| `RenameRequested` | Đề xuất thay đổi cần gửi server | Không, trừ optimistic overlay có nhãn riêng |
| `RenameSucceeded` | Server xác nhận với canonical payload/version | Có thể cập nhật confirmed cache |
| `RenameFailed` | Server từ chối/lỗi | Không; giữ draft và báo lỗi |
| `RefreshRequested` | Muốn đọc lại dữ liệu | Không; đặt loading và gọi GET |
| `RefreshSucceeded` | GET trả snapshot cho đúng scope/request | Có, nếu result còn hiện hành |
| `LogoutCompleted` | Phiên không còn hiệu lực | Reset private state theo scope |

Lựa chọn tên rõ ràng giúp tránh nhầm action “đã thành công” với action “đã yêu cầu”. Trong NgRx, reducer nên tuân theo ngữ nghĩa này; trong service Signals, các method cũng nên biểu đạt cùng ý tưởng.

## 19. Kiểm thử quyền ghi và bất biến thay vì chỉ kiểm tra template

Một kiến trúc có single owner nên kiểm thử được mà không cần click qua hàng chục màn hình. Test cần đặt **ràng buộc âm** (những thao tác không được làm) bên cạnh ràng buộc dương (điều phải xảy ra).

### 19.1. Test local owner bảo vệ writable state

~~~typescript
import { TestBed } from '@angular/core/testing';
import { QuantityEditor } from './quantity-editor';

describe('QuantityEditor write authority', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [QuantityEditor],
    });
  });

  it('chỉ chấp nhận số lượng đúng giới hạn', () => {
    const editor = TestBed.inject(QuantityEditor);

    expect(editor.quantity()).toBe(1);
    expect(editor.totalVnd()).toBe(150000);

    expect(editor.requestQuantity(3)).toBeTrue();
    expect(editor.quantity()).toBe(3);
    expect(editor.totalVnd()).toBe(450000);

    expect(editor.requestQuantity(-1)).toBeFalse();
    expect(editor.requestQuantity(25)).toBeFalse();

    // Invalid command không được làm source thay đổi.
    expect(editor.quantity()).toBe(3);
  });
});
~~~

Test không cần truy cập `_quantity.set`. Nó chỉ kiểm tra **public write API**; đây là lợi thế của việc đóng gói owner.

### 19.2. Test reducer từ chối success của scope cũ

~~~typescript
// tasksFeature.reducer được export từ feature ở mục 12.
const reducer = tasksFeature.reducer;

const requestedA = reducer(
  undefined,
  TaskActions.loadRequested({ projectId: 'alpha' })
);

const requestedB = reducer(
  requestedA,
  TaskActions.loadRequested({ projectId: 'beta' })
);

const lateA = reducer(
  requestedB,
  TaskActions.loadSucceeded({
    projectId: 'alpha',
    tasks: [{
      id: 't1',
      title: 'Chỉ thuộc alpha',
      version: 1,
    }],
  })
);

expect(lateA).toBe(requestedB);
expect(lateA.projectId).toBe('beta');
expect(lateA.status).toBe('loading');
expect(lateA.tasks).toEqual([]);
~~~

Nếu ứng dụng cho phép dispatch hai `LoadRequested` cùng project, test này chưa đủ: kết quả A và B có cùng `projectId`. Cần thêm `requestId` và assertion chỉ response của request hiện hành được reducer nhận.

### 19.3. Test HTTP command không tự thành canonical trước server success

~~~typescript
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { TaskCommandApi } from './task-command-api';

describe('TaskCommandApi', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('gửi command có expectedVersion rõ ràng', () => {
    const api = TestBed.inject(TaskCommandApi);
    const http = TestBed.inject(HttpTestingController);

    let responseTitle = '';

    api.rename({
      projectId: 'alpha',
      taskId: 't1',
      title: 'Báo cáo quý 4',
      expectedVersion: 3,
    }).subscribe((task) => {
      responseTitle = task.title;
    });

    const req = http.expectOne(
      '/api/projects/alpha/tasks/t1'
    );

    expect(req.request.method).toBe('PATCH');
    expect(req.request.body).toEqual({
      title: 'Báo cáo quý 4',
      expectedVersion: 3,
    });

    // Trước khi server phản hồi, client chưa có dữ liệu confirmed mới.
    expect(responseTitle).toBe('');

    req.flush({
      id: 't1',
      projectId: 'alpha',
      title: 'Báo cáo quý 4',
      version: 4,
    });

    expect(responseTitle).toBe('Báo cáo quý 4');
    http.verify();
  });
});
~~~

Test này kiểm tra ranh giới request/response của command API. Trong tính năng thật, bổ sung test feature owner rằng **Store/confirmed Signal không đổi trước success**; sau `409 Conflict` chỉ báo lỗi/giữ draft. `TaskCommandApi` có thể trả Observable và chính feature owner mới quyết định áp response vào canonical cache.

### 19.4. Test không có side effect khi chỉ đổi UI

Khi component có `expandedId` hoặc `searchTerm` local, test nên xác nhận:

~~~text
Arrange:
  confirmed tasks đã tải sẵn;
  spy vào PATCH/POST và command dispatcher.

Act:
  mở accordion, đổi tab, gõ bản nháp nhưng chưa Save.

Assert:
  derived view thay đổi đúng;
  không gọi PATCH/POST;
  confirmed snapshot không đổi;
  dirty draft vẫn giữ được nếu GET refresh.
~~~

Không nhất thiết tạo test HTTP cho từng nút; có thể test component event method và spy command service. Nhưng test hành vi **không được gọi mutation** rất có giá trị vì nó phát hiện một owner vô tình để UI state chảy vào đường ghi server.

### 19.5. Bảng kiểm thử chống cập nhật sai quyền

| Kịch bản | Điều kiện cần khẳng định |
|---|---|
| Component đọc read-only Signal | Không có API `set/update` công khai |
| Command đổi quantity nhận -1 | Bị từ chối, source giữ nguyên |
| Giá server đổi | Derived total đổi theo price snapshot đã xác nhận |
| Gõ draft nhưng chưa Save | Canonical snapshot/Store không đổi |
| Save thành công | Snapshot được cập nhật từ response hoặc refetch |
| Save lỗi 409/412 | Không commit draft; giữ để người dùng giải quyết |
| GET alpha pending rồi đổi beta | Snapshot alpha không xuất hiện trong beta |
| Hai request cùng projectId | Response có request ID cũ bị từ chối |
| POST cũ trả khi editor mới mở | Callback cũ không đóng/sửa editor mới |
| Optimistic op-1 lỗi sau op-2 | Rollback op-1 không xóa overlay op-2 |
| Logout user A rồi B đăng nhập | Cache, draft, overlay A bị reset, auth guard hoạt động |
| Tắt một modal local | Không dispatch action lưu server |
| URL Back/Forward đổi filter | UI đọc Router state mới, không có loop sync hai chiều |
| Tạo nhiều component owner scoped | Mỗi instance có state local đúng scope |
| Root owner qua nhiều phiên | Private data có reset/invalidate theo session |

**Lưu ý:** test mock chỉ chứng minh behavior của client trong các tình huống mô phỏng. Kiểm tra backend uniqueness, authorization và transaction phải được kiểm thử ở tầng API/integration độc lập; frontend không thể tự bảo đảm các invariant đó.

## 20. Các anti-pattern báo hiệu chưa xác định đúng nguồn và quyền ghi

| Anti-pattern | Điều xảy ra | Cách tổ chức lại |
|---|---|---|
| Hai writable Signals giữ cùng một giá trị, sync bằng `effect` | Lệch tạm, vòng phản hồi, thứ tự chạy khó đảm bảo | Chọn một source, tạo `computed` cho bản dẫn xuất |
| FormControl và writable Signal cùng ghi text | `setValue`/`valueChanges` phản hồi, lỗi khi form dirty | Form làm owner, bridge `toSignal` chỉ đọc; hoặc Signal làm owner |
| GET response cũ ghi thẳng vào Signal hiện hành | Trang B hiển thị dữ liệu A | `switchMap` + scope/request guard trước commit |
| Mọi component được phép `store.dispatch(UpdateSucceeded)` tùy ý | Không phân biệt “đề xuất” và “đã xác nhận” | Tách `Requested` và `Succeeded`, chỉ handler kết quả hợp lệ phát success |
| Optimistic value thay confirmed snapshot mà không giữ baseline | Lỗi API không biết rollback thế nào | Confirmed + pending overlay + operation ID |
| Click mở modal làm gọi PATCH | UI state bị trộn vào DTO/auto-save | Local Signal và command lưu riêng |
| Frontend tổng hợp số tiền và backend tin nguyên giá đó | User có thể sửa giá gửi lên, sai ranh giới thẩm quyền | Backend tính/kiểm tra lại giá, thuế và quyền |
| URL và component Signal cập nhật qua hai effect | Navigation loop, mất Back/Forward semantics | Router là owner của deep-link state |
| Cache `shareReplay` dùng chung mọi tài khoản | User B thấy snapshot A | Scope cache theo auth, reset khi logout |
| Chỉ guard entityId, bỏ qua tenant/request ID | Late response cùng ID vẫn ghi sai | Ghép identity của scope + operation |
| Một field server luôn được `form.reset` khi GET mới tới | Mất bản nháp đang nhập | Draft riêng; kiểm tra dirty/version và giải quyết conflict |
| Một lỗi HTTP được đổi thành `[]` rồi cho là “không có bản ghi” | UI biến lỗi thành dữ liệu rỗng được xác nhận | Union `idle/loading/ready/error` |
| Chỉ có cờ `isLoading` chung cho GET, PATCH, async validator | Callback cũ tắt loading của thao tác mới | Status theo owner và operation |
| Reducer mutate array/objects cũ | Selector không nhận ra đổi, khó trace invariant | Transition bất biến, tách derived selectors |
| Root service sở hữu mọi trạng thái popup | State tồn tại quá lâu và tác động chéo route | Đặt owner theo vòng đời component/feature |
| Gọi `signal.set` trong `computed` hoặc render | Side effect khó kiểm soát, rủi ro vòng | Computed thuần; command/event handler quản lý write |
| Dùng `untracked` để che vòng update | Có thể mất dependency quan trọng, state không còn đồng bộ | Cắt cạnh phản hồi bằng ownership rõ, không chỉ che dependency |
| GET availability báo true thì bỏ unique constraint | TOCTOU, tạo bản ghi trùng | Server/database kiểm tra lúc mutation |

### Một tình huống khó: có hai nguồn thật sự khác nhau hay chỉ hai cách nhìn?

Giả sử dashboard hiển thị tồn kho:

- `stockOnHand` lấy từ hệ thống kho.
- `reservedQuantity` lấy từ hệ thống đơn hàng.
- `availableToSell = stockOnHand - reservedQuantity`.

Ở đây có **hai nguồn nghiệp vụ độc lập** cho hai sự thật khác nhau. Không cần ép một nguồn thắng nguồn còn lại hoặc sao chép một giá trị sang giá trị kia. Owner của `stockOnHand` và `reservedQuantity` riêng biệt; `availableToSell` là **derived read model**. Backend tại thời điểm đặt hàng vẫn phải áp dụng ràng buộc chống bán quá số lượng — vì dashboard có thể đang hiển thị snapshot chưa hoàn toàn đồng bộ giữa hai hệ thống.

Một cách kiểm tra: **“Nếu giá trị A biến mất, liệu có thể tính lại chính xác từ B không?”** Nếu có, A thường là derived hoặc cache. Nếu không, có thể A là một sự thật nghiệp vụ độc lập cần owner riêng. Tuy nhiên, quyền ghi còn phụ thuộc hợp đồng backend và tính nhất quán giữa hệ thống, không chỉ khả năng tính toán.

## 21. Bài thực hành tổng hợp: thiết kế quyền sở hữu của trang quản lý đơn

Bạn xây một tính năng Angular quản lý đơn hàng có đồng thời:

- **API GET** `/api/projects/alpha/orders?status=open&page=2` trả danh sách đơn hàng đã xác nhận, mỗi đơn có `id`, `status`, `amountVnd`, `version`.
- **API PATCH** `/api/projects/alpha/orders/o1` nhận `{note, expectedVersion}`, trả đơn đã lưu hoặc HTTP 409 khi xung đột.
- Một người có thể mở rộng dòng, thay tab, tìm kiếm và chuyển trang.
- Bộ lọc `status` và `page` phải hỗ trợ URL/Back/Forward; trạng thái mở rộng dòng chỉ cần trong route.
- Khi sửa ghi chú, user mở form, nhập bản nháp, có nút **Lưu** hoặc **Hủy**. Không auto-save từng ký tự.
- Khi GET đang chờ, người dùng có thể đổi từ dự án Alpha sang Beta.
- Khi PATCH đang chờ, user có thể đóng editor và mở lại **cùng orderId**; callback PATCH cũ không được đóng editor mới.
- Ứng dụng dùng NgRx Store cho danh sách đơn hàng đã xác nhận, Signals cho local UI và Reactive Forms cho draft.
- User có thể đăng xuất A và đăng nhập B trong cùng tab. Dữ liệu riêng tư của A không được replay cho B.

### Phần A — Xác định nguồn và write authority

Hoàn thành bảng sau, ghi **owner, writer và vòng đời**:

| Field | Câu hỏi |
|---|---|
| `expandedOrderId` | Nằm ở component hay Store? Ai gọi set? |
| `statusFilter` và `page` | Có cần writable Signal riêng ngoài Router không? |
| `orders` và `totalCount` | Nguồn authoritative nào? Client lưu snapshot ở đâu? |
| `selectedOrderId` | Có phụ thuộc project/session không? Khi nào reset? |
| `noteDraft` | FormControl hay object order canonical được sửa trực tiếp? |
| `saveStatus` | Ai được bật saving, khi nào reset? |
| `amountVnd` | Có cho phép người dùng gửi trực tiếp amountVnd để sửa tổng tiền không? |
| `visibleOrders` | Writable hay selector/computed? |
| `sessionEpoch` | Ai có quyền đổi: component hay auth coordinator? |
| `pendingOptimistic` | Nếu có, làm sao chống rollback request cũ? |

### Phần B — Dựng luồng dữ liệu

Vẽ sơ đồ từ click **Lưu ghi chú** đến backend rồi trở lại UI. Đánh dấu rõ nơi:

1. Đọc snapshot `noteDraft` và `expectedVersion`.
2. Gửi command PATCH.
3. Bắt đầu `saving` cho một `operationId` cụ thể.
4. Xử lý HTTP 200 success bằng canonical response hoặc GET refresh.
5. Xử lý HTTP 409 bằng thông báo conflict và **giữ draft**.
6. Kiểm tra editor epoch/project/session trước khi thay UI hiện hành.
7. Không gọi PATCH khi user chỉ mở một dòng hoặc nhập draft.

### Phần C — Xử lý timeline bất đồng bộ

Giả định các mốc sau:

| Mốc | Sự kiện |
|---|---|
| t = 0 ms | GET Alpha đang pending, `requestId='get-a1'` |
| t = 40 ms | User chuyển sang Beta, GET Beta bắt đầu `requestId='get-b1'` |
| t = 100 ms | GET Beta trả success |
| t = 150 ms | Một callback GET Alpha cũ vẫn hoàn tất |
| t = 200 ms | User mở editor đơn `o1` trong Beta, `editorEpoch=7` |
| t = 240 ms | Bấm Save, PATCH `save-7` pending |
| t = 270 ms | Đóng/mở lại editor của `o1` trong Beta, `editorEpoch=8` |
| t = 310 ms | PATCH `save-7` trả success |

**Câu hỏi:**

1. Tại t=150 ms, reducer có được ghi đơn Alpha vào snapshot Beta không? Điều kiện guard là gì?
2. Tại t=310 ms, callback có được đóng editor epoch 8 dù cùng order ID không?
3. PATCH đã success ở server nhưng callback cũ không sửa editor mới: làm thế nào cập nhật canonical snapshot cho đúng scope mà không làm mất draft mới?
4. Nếu user A logout ở t=280 ms, response PATCH ở t=310 ms còn được phép cập nhật Store phiên B không?
5. Nếu API trả 409 thay success, cái gì phải được giữ, cái gì có thể bị reset?
6. Nếu Backend chỉ trả 20 đơn của trang 2, có thể tính `totalCount = visibleOrders().length` không?
7. Có nên dùng `switchMap` để “hủy” PATCH `save-7` khi mở editor epoch 8 không?

### Phần D — Viết kiểm thử

Hãy viết hoặc mô tả tối thiểu sáu test:

- Invariant khi thao tác chỉ thuộc UI.
- Không submit PATCH trước khi Save.
- 409 giữ draft.
- Late GET không ghi sai project.
- Late PATCH không đóng editor mới.
- Logout reset/cô lập confirmed state và draft.
- Nếu dùng optimistic state, callback op cũ không xóa overlay op mới.
- Nếu filter/page nằm trong URL, Back/Forward phục hồi trạng thái đúng.

### Gợi ý tự đối chiếu

**Nguồn và quyền ghi:**

- `expandedOrderId` thuộc local component/route, chỉ event handler được đổi; không gửi API.
- `statusFilter` và `page` thuộc Router URL trong yêu cầu này, component điều hướng, không tạo hai writable owner phản hồi qua lại.
- `orders`/`totalCount` là server state; snapshot client ở NgRx feature, reducer là writer của Store sau action hợp lệ. `totalCount` đến từ metadata backend, không suy từ mảng của một trang.
- `selectedOrderId` có thể local, nhưng phải ràng buộc project và auth scope; reset khi đổi phạm vi.
- `noteDraft` thuộc Reactive Forms. Gõ không sửa order canonical.
- `saveStatus` thuộc đời command/editor cụ thể, có operation ID; không dùng một boolean chung cho mọi thao tác.
- `amountVnd` thuộc thẩm quyền backend; nếu có đề xuất chỉnh giá, gửi command được server kiểm tra, không tự tin vào tổng tiền client.
- `visibleOrders` là derived selector/computed theo confirmed snapshot và filters.
- `sessionEpoch` thuộc auth coordinator, không do nút “tự đăng nhập” ở component gán tùy ý.
- `pendingOptimistic` chỉ là overlay có operation ID, không phải canonical record.

**Timeline:**

1. GET Alpha ở t=150 ms bị bỏ qua nếu không khớp `projectId='beta'` và `requestId='get-b1'` (cộng auth scope).
2. PATCH `save-7` không được sửa UI editor epoch 8, dù orderId giống nhau; guard cả `editorEpoch`.
3. Nếu server success và phạm vi chưa đổi, feature owner có thể cập nhật snapshot canonical/refetch theo identity của entity, **nhưng editor epoch 8 vẫn giữ draft của nó**; không dùng success của epoch 7 để đóng/reset epoch 8.
4. Nếu logout, reset private cache/store và từ chối result thuộc session epoch cũ; backend vẫn phải xử lý credential/quyền.
5. Khi 409, giữ draft và hiển thị conflict, tải version server mới để người dùng giải quyết; không coi draft là canonical.
6. Không. `visibleOrders().length` tối đa chỉ phản ánh số item client đang có ở một trang, không phải `totalCount` của tập kết quả.
7. Không mặc định. Unsubscribe client có thể ngừng chờ, **không chứng minh backend đã rollback** PATCH; cần operation tracking và API idempotency/version nếu phù hợp.

**Kiểm thử:** dùng một mutation spy/`HttpTestingController` để khẳng định không có PATCH trước Save; reducer test với `requestId` cũ; test editor epoch; test session reset; test optimistic overlay theo op ID; router harness cho Back/Forward. Những test này chứng minh quyền ghi được giữ ở owner và trạng thái đã được xác nhận không bị thay bởi UI tạm thời.

## 22. Checklist chọn nguồn sự thật và bên được quyền cập nhật

- [ ] Mỗi field đã được phân loại là **canonical**, **snapshot**, **draft**, **local UI**, **navigation**, **progress**, **optimistic** hoặc **derived**?
- [ ] Đã xác định **nguồn thẩm quyền nghiệp vụ** và **owner snapshot trong client** riêng khi cần?
- [ ] Đã biết ai có quyền ghi cho mỗi nguồn và vì sao quyền đó được trao?
- [ ] Public API có tránh đưa thẳng writable Signal cho mọi consumer khi invariant cần bảo vệ?
- [ ] Source object/array có được cập nhật **bất biến**, không mutate tại chỗ qua reference chỉ đọc?
- [ ] Những giá trị tính được đã dùng `computed` hoặc NgRx selector, không nhân một bản writable đồng bộ bằng effect?
- [ ] Các command có tên diễn đạt intent, không đánh đồng `Requested` với `Succeeded`?
- [ ] Backend có xác thực, phân quyền và kiểm tra dữ liệu thực tế khi commit?
- [ ] Form draft không sửa trực tiếp snapshot canonical trước Save?
- [ ] Khi form dirty mà GET refresh, ứng dụng không tự reset làm mất bản nháp?
- [ ] Mutation success dùng canonical response hoặc GET refresh; lỗi 409/412 có đường giải quyết?
- [ ] GET lỗi thời bị unsubscribe hoặc kết quả bị guard theo scope/request identity?
- [ ] Mutation callback có kiểm tra operation/editor epoch trước khi thay UI hiện hành?
- [ ] Có phân biệt quyền ghi server với optimistic overlay hiển thị tạm?
- [ ] Nếu hai mutation cùng entity, đã có chính sách thứ tự/version/idempotency?
- [ ] URL có là owner cho trạng thái cần deep link/Back/Forward, không có hai effect đồng bộ qua lại?
- [ ] Dữ liệu riêng tư có reset theo auth scope; logout không chỉ hủy request mà còn xóa cache/draft?
- [ ] Service/Store có vòng đời phù hợp với component/route/feature/session?
- [ ] Không coi localStorage là cơ chế xác thực hoặc nguồn chính thức của dữ liệu backend?
- [ ] Kiểm thử đã chứng minh **không có mutation** khi chỉ thay UI và **không commit stale response**?
- [ ] Tài liệu/API có làm rõ trường hợp nào sử dụng Signals, RxJS, NgRx và Reactive Forms?

**Ghi nhớ:** nguồn sự thật được xác định bởi **ý nghĩa và thẩm quyền của dữ liệu**, không bởi thư viện đang giữ nó trong RAM. Với Angular, cách tổ chức dễ bảo trì là **một owner được phép ghi cho mỗi sự thật, nhiều consumer chỉ đọc, derived state bằng `computed`/selector, draft có vòng đời riêng và mọi thay đổi server đi qua command có xác nhận**. Khi phối hợp RxJS, Signals và NgRx, hãy dùng hủy request/identity guard để loại kết quả cũ, nhưng vẫn giữ backend làm nơi quyết định trạng thái nghiệp vụ đã commit.

### Tài liệu tham khảo

- [Angular — Signals](https://angular.dev/guide/signals)
- [Angular — computed API](https://angular.dev/api/core/computed)
- [Angular — WritableSignal API](https://angular.dev/api/core/WritableSignal)
- [Angular — Signal API](https://angular.dev/api/core/Signal)
- [Angular — linkedSignal](https://angular.dev/guide/signals/linked-signal)
- [Angular — RxJS interop with Signals](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — Reactive Forms](https://angular.dev/guide/forms/reactive-forms)
- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests)
- [Angular — Testing HTTP requests](https://angular.dev/guide/http/testing)
- [Angular — Router: read route state](https://angular.dev/guide/routing/read-route-state)
- [Angular — Dependency injection and provider hierarchy](https://angular.dev/guide/di/hierarchical-dependency-injection)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)
- [RxJS — concatMap](https://rxjs.dev/api/operators/concatMap)
- [RxJS — exhaustMap](https://rxjs.dev/api/operators/exhaustMap)
- [RxJS — shareReplay](https://rxjs.dev/api/operators/shareReplay)
- [NgRx — Store](https://ngrx.io/guide/store)
- [NgRx — Reducers](https://ngrx.io/guide/store/reducers)
- [NgRx — Selectors](https://ngrx.io/guide/store/selectors)
- [NgRx — Effects](https://ngrx.io/guide/effects)
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store)
- [MDN — HTTP 409 Conflict](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/409)
- [MDN — HTTP conditional requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Conditional_requests)




