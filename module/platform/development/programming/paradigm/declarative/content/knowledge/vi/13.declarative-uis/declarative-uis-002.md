# Phân biệt mô tả giao diện với thao tác sửa từng thành phần

Một giao diện có thể được xây dựng theo hai cách nhìn. Cách mệnh lệnh yêu cầu chương trình tìm một phần tử, sửa nội dung, thêm hoặc xóa node, cập nhật thuộc tính rồi tự giữ cho các phần liên quan đồng bộ. Cách khai báo mô tả giao diện cần xuất hiện khi dữ liệu và trạng thái hiện tại có một giá trị nhất định; framework chịu trách nhiệm cập nhật giao diện thực tế để phản ánh mô tả đó.

Ví dụ, khi số lượng sản phẩm trong giỏ hàng thay đổi, người viết không cần tự tìm nhãn số lượng, tính lại tổng tiền, đổi trạng thái nút thanh toán và cập nhật thông báo trống. Ta mô tả các thành phần này dựa trên state hiện tại. Khi state đổi, framework tính lại cây giao diện và áp dụng các thay đổi cần thiết.

Đây là tư tưởng giao diện khai báo (declarative UI): **mô tả giao diện phải trông như thế nào theo dữ liệu hiện tại**, thay vì viết một chuỗi lệnh chỉnh sửa từng phần tử. Các framework như React, Vue, Angular hoặc Flutter có cách triển khai riêng, nhưng đều hỗ trợ một hình thức mô tả giao diện dựa trên state và cấu trúc component.

## 1. Cách mệnh lệnh: tự đồng bộ từng phần tử

Giả sử một trang giỏ hàng có danh sách sản phẩm, số lượng từng sản phẩm, tổng tiền và nút thanh toán. Với DOM API thuần, mã có thể cập nhật trực tiếp:

```javascript
const quantityLabel = document.querySelector("#quantity");
const totalLabel = document.querySelector("#total");
const checkoutButton = document.querySelector("#checkout");

let quantity = 1;
let unitPrice = 120_000;

function increaseQuantity() {
  quantity += 1;
  quantityLabel.textContent = String(quantity);
  totalLabel.textContent = formatMoney(quantity * unitPrice);
  checkoutButton.disabled = quantity <= 0;
}
```

Đoạn mã phải biết những node nào tồn tại và cần thay đổi. Khi thêm một thuộc tính mới, chẳng hạn thông báo “Bạn được miễn phí vận chuyển”, lập trình viên phải tìm đúng nơi cập nhật thông báo đó và đảm bảo nó chạy trong mọi đường đi làm thay đổi tổng tiền.

Khi giao diện lớn hơn, nhiều thao tác có thể cùng tác động lên một state logic. Nếu mỗi event handler tự sửa một phần DOM, các phần hiển thị dễ lệch nhau: tổng tiền đã đổi nhưng nút thanh toán vẫn disabled; số lượng đã về 0 nhưng danh sách sản phẩm chưa bị xóa; một nhãn được cập nhật ở nhánh xử lý này nhưng bị bỏ quên ở nhánh khác.

DOM API vẫn hữu ích và cần thiết trong nhiều tình huống. Vấn đề xuất hiện khi ứng dụng phải tự duy trì quá nhiều quan hệ giữa state và các node hiển thị bằng các lệnh rời rạc.

## 2. Cách khai báo: UI là hàm của state và props

Trong giao diện khai báo, ta mô tả một component bằng cách kết hợp dữ liệu đầu vào (props), trạng thái nội bộ (state) và cấu trúc giao diện cần trả về.

Một mô hình khái niệm:

\[
UI = render(state, props)
\]

Khi state hoặc props thay đổi, framework đánh giá lại mô tả giao diện rồi cập nhật phần cần thiết của UI đang hiển thị. Người viết tập trung vào quan hệ giữa dữ liệu và giao diện.

Ví dụ bằng React và TypeScript:

```tsx
import { useState } from "react";

type CartItem = {
  id: string;
  name: string;
  unitPrice: number;
  quantity: number;
};

function Cart() {
  const [items, setItems] = useState<CartItem[]>([
    { id: "book", name: "Sách", unitPrice: 120_000, quantity: 1 },
    { id: "pen", name: "Bút", unitPrice: 15_000, quantity: 2 },
  ]);

  const total = items.reduce(
    (sum, item) => sum + item.unitPrice * item.quantity,
    0,
  );

  function changeQuantity(id: string, quantity: number) {
    setItems(current =>
      current.map(item =>
        item.id === id ? { ...item, quantity } : item,
      ),
    );
  }

  function removeItem(id: string) {
    setItems(current => current.filter(item => item.id !== id));
  }

  return (
    <section aria-labelledby="cart-title">
      <h2 id="cart-title">Giỏ hàng</h2>

      {items.length === 0 ? (
        <p>Giỏ hàng đang trống.</p>
      ) : (
        <ul>
          {items.map(item => (
            <li key={item.id}>
              <span>{item.name}</span>
              <label>
                Số lượng của {item.name}
                <input
                  type="number"
                  min="0"
                  value={item.quantity}
                  onChange={event =>
                    changeQuantity(
                      item.id,
                      Math.max(0, Math.floor(Number(event.target.value) || 0)),
                    )
                  }
                />
              </label>
              <button type="button" onClick={() => removeItem(item.id)}>
                Xóa
              </button>
            </li>
          ))}
        </ul>
      )}

      <p>Tổng tiền: {formatMoney(total)}</p>
      <button type="button" disabled={items.length === 0}>
        Thanh toán
      </button>
    </section>
  );
}
```

`formatMoney` là hàm định dạng tiền được giả định có sẵn trong ví dụ. Điểm đáng chú ý là danh sách, thông báo giỏ hàng trống, tổng tiền và trạng thái nút đều được mô tả từ `items`. Khi `setItems` cập nhật state, React render lại component và đồng bộ giao diện với state mới.

Event handler vẫn tồn tại: người dùng nhấn nút hoặc sửa input, handler yêu cầu thay đổi state. Nhưng handler không cần tự tìm và sửa từng node liên quan. Nó cập nhật dữ liệu nguồn; UI được suy ra từ dữ liệu đó.

## 3. Component tree mô tả cấu trúc giao diện

Giao diện khai báo thường được chia thành các component nhỏ, mỗi component mô tả một phần của giao diện và có thể chứa component con.

```text
Application
└── CartPage
    ├── CartHeader
    ├── CartItemList
    │   ├── CartItemRow
    │   └── CartItemRow
    ├── CartSummary
    └── CheckoutButton
```

Component tree là cấu trúc logic của giao diện. `CartItemList` mô tả danh sách dựa trên các item; mỗi `CartItemRow` nhận dữ liệu một sản phẩm; `CartSummary` nhận tổng tiền; `CheckoutButton` nhận trạng thái có được phép thanh toán hay không.

Ví dụ component con:

```tsx
type CartItemRowProps = {
  item: CartItem;
  onQuantityChange: (id: string, quantity: number) => void;
  onRemove: (id: string) => void;
};

function CartItemRow({
  item,
  onQuantityChange,
  onRemove,
}: CartItemRowProps) {
  return (
    <li>
      <span>{item.name}</span>
      <input
        aria-label={`Số lượng của ${item.name}`}
        type="number"
        min="0"
        value={item.quantity}
        onChange={event =>
          onQuantityChange(item.id, Number(event.target.value) || 0)
        }
      />
      <button type="button" onClick={() => onRemove(item.id)}>
        Xóa
      </button>
    </li>
  );
}
```

Component con không cần biết toàn bộ ứng dụng. Nó nhận dữ liệu và callback qua props rồi mô tả giao diện tương ứng. Cách phân chia này giúp mỗi phần có trách nhiệm rõ và dễ kiểm thử.

## 4. Props và state giữ hai vai trò khác nhau

**Props** là dữ liệu component nhận từ component cha hoặc từ hệ thống bên ngoài. Component con thường xem props là đầu vào chỉ đọc. Nếu cần thay đổi dữ liệu, nó gọi callback mà cha truyền xuống.

**State** là dữ liệu thay đổi theo thời gian và ảnh hưởng đến giao diện của component. Trong React, state được cập nhật bằng setter như `setItems`; trong các framework khác có cơ chế reactive hoặc store tương ứng.

Ví dụ:

```tsx
function CartPage() {
  const [items, setItems] = useState<CartItem[]>([]);

  return (
    <CartItemList
      items={items}
      onRemove={id =>
        setItems(current => current.filter(item => item.id !== id))
      }
    />
  );
}
```

`CartItemList` nhận `items` qua props. State thuộc về `CartPage`, nơi có đủ ngữ cảnh để quyết định cách cập nhật danh sách. Nếu nhiều component anh em cùng cần state, có thể đưa state lên component cha chung hoặc dùng store/context phù hợp.

Không nên để mọi component tự giữ một bản sao độc lập của cùng một dữ liệu nghiệp vụ nếu các bản sao đó cần luôn đồng bộ. Một nguồn state có thẩm quyền giúp giảm tình trạng mỗi phần UI hiển thị một giá trị khác nhau.

## 5. Derived state: tính giá trị từ dữ liệu nguồn

Một nguyên tắc quan trọng là không lưu state có thể tính trực tiếp từ state khác nếu không có lý do rõ ràng.

Ví dụ, tổng tiền được tính từ danh sách item:

```tsx
const total = items.reduce(
  (sum, item) => sum + item.unitPrice * item.quantity,
  0,
);
```

Không cần duy trì thêm `total` bằng một state riêng rồi nhớ cập nhật nó mỗi khi thêm, xóa hoặc đổi số lượng. Nếu lưu cả `items` và `total`, hai giá trị có thể lệch nhau khi một nhánh cập nhật quên thay đổi `total`.

Derived state là dữ liệu có thể tính từ state hoặc props hiện có. Một số phép tính đắt có thể được memoize để tránh tính lại khi đầu vào không đổi, nhưng memoization là tối ưu hiệu năng, không nên trở thành nguồn dữ liệu có thẩm quyền.

## 6. Render nên thuần và không sửa dữ liệu nguồn

Mô tả giao diện nên có tính xác định: cùng props và state thì tạo cùng cấu trúc giao diện. Trong React, phần render của component nên tránh tác dụng phụ và không sửa trực tiếp state hoặc props.

Không nên làm:

```tsx
function CartSummary({ items }: { items: CartItem[] }) {
  items.sort((a, b) => a.name.localeCompare(b.name));
  return <p>{items.length} sản phẩm</p>;
}
```

`sort()` sửa trực tiếp mảng ban đầu. Nếu `items` là props hoặc state được chia sẻ, component có thể làm thay đổi dữ liệu mà nơi sở hữu không biết. Hãy tạo bản sao:

```tsx
function CartSummary({ items }: { items: CartItem[] }) {
  const sortedItems = [...items].sort((a, b) =>
    a.name.localeCompare(b.name),
  );
  return <p>{sortedItems.length} sản phẩm</p>;
}
```

Tương tự, không gọi API, ghi local storage hoặc sửa DOM tùy ý ngay trong render. Những việc đó là tác dụng phụ và cần đặt ở event handler, effect hoặc lớp dịch vụ thích hợp.

## 7. Reconciliation: framework đồng bộ mô tả với giao diện thực tế

Khi state thay đổi, framework cần cập nhật UI đang hiển thị. Có thể hình dung quá trình tổng quát:

```text
Người dùng tương tác
        |
        v
Event handler yêu cầu cập nhật state
        |
        v
Framework lên lịch render
        |
        v
Tạo mô tả UI mới từ props/state
        |
        v
So sánh với cấu trúc trước đó theo quy tắc framework
        |
        v
Commit thay đổi lên UI thực tế
        |
        v
Chạy các effect sau commit khi phù hợp
```

Trong React, quá trình xác định các thay đổi cần commit thường được gọi là reconciliation. Một số framework dùng virtual DOM; framework khác biên dịch template thành các cập nhật DOM hoặc dùng cơ chế reactive riêng. Không nên giả định mọi giao diện khai báo đều phải xây dựng một virtual DOM giống nhau.

Điều quan trọng là component mô tả kết quả, còn framework quản lý việc đồng bộ giao diện với mô tả mới theo hợp đồng của nó. Người viết không phải tự tìm mọi node liên quan mỗi khi state đổi.

Reconciliation cũng không đồng nghĩa framework luôn tìm được số thao tác DOM tối thiểu tuyệt đối. Framework dùng quy tắc và heuristic để cập nhật hiệu quả; cấu trúc component, key, state và cách render vẫn ảnh hưởng đến hiệu năng.

## 8. Key giúp framework nhận diện phần tử trong danh sách

Khi render một danh sách, framework cần biết phần tử nào ở lần render mới tương ứng với phần tử nào trước đó. Một khóa ổn định (stable key) giúp xác định danh tính logic của từng phần tử.

```tsx
<ul>
  {items.map(item => (
    <CartItemRow key={item.id} item={item} />
  ))}
</ul>
```

`item.id` là khóa phù hợp nếu nó duy nhất và ổn định trong danh sách. Không nên dùng chỉ số mảng làm key khi danh sách có thể thêm, xóa hoặc sắp xếp lại. Nếu dùng index, một component ở vị trí số 2 có thể được tái sử dụng cho một item khác sau khi phần tử trước bị xóa; state nội bộ hoặc trạng thái focus có thể gắn nhầm với dữ liệu.

Key là thông tin dành cho cơ chế reconciliation; trong React, `key` không tự động trở thành prop mà component con nhận được. Nếu component cần mã định danh, truyền riêng `id={item.id}`.

## 9. Điều kiện và danh sách được mô tả từ dữ liệu

Giao diện thường có các trạng thái khác nhau: đang tải, có dữ liệu, rỗng, lỗi hoặc không có quyền. Thay vì ẩn/hiện DOM bằng nhiều lệnh, có thể mô tả từng nhánh:

```tsx
type Order = {
  id: string;
  code: string;
};

function OrdersPanel({
  loading,
  error,
  orders,
}: {
  loading: boolean;
  error: string | null;
  orders: Order[];
}) {
  if (loading) return <p role="status">Đang tải đơn hàng…</p>;
  if (error) return <p role="alert">Không tải được: {error}</p>;
  if (orders.length === 0) return <p>Chưa có đơn hàng.</p>;

  return (
    <ul>
      {orders.map(order => (
        <li key={order.id}>{order.code}</li>
      ))}
    </ul>
  );
}
```

Mỗi trạng thái dữ liệu tương ứng với một mô tả UI rõ ràng. Điều này giúp tránh trạng thái giao diện nửa tải, nửa lỗi hoặc hiển thị dữ liệu cũ trong khi yêu cầu mới đang chạy.

Với trạng thái phức tạp, có thể dùng một state machine thay vì nhiều boolean độc lập. Ví dụ `status: "idle" | "loading" | "success" | "error"` tránh các tổ hợp bất hợp lý như `loading=true` đồng thời `error` có giá trị và dữ liệu được xem là thành công.

## 10. Form khai báo: giá trị input gắn với state

Trong form controlled, giá trị hiển thị của input được lấy từ state; khi người dùng nhập, event handler cập nhật state. Như vậy, state là nguồn sự thật cho giá trị form.

```tsx
function SearchBox() {
  const [query, setQuery] = useState("");

  return (
    <form onSubmit={event => {
      event.preventDefault();
      searchOrders(query);
    }}>
      <label htmlFor="order-query">Mã đơn hàng</label>
      <input
        id="order-query"
        value={query}
        onChange={event => setQuery(event.target.value)}
      />
      <button type="submit" disabled={query.trim() === ""}>
        Tìm kiếm
      </button>
    </form>
  );
}
```

Nút tìm kiếm được disabled dựa trên `query`. Khi state đổi, giá trị input và trạng thái nút cùng được render lại từ một nguồn.

Uncontrolled input để DOM tự giữ giá trị và ứng dụng đọc nó khi cần, thường qua ref hoặc FormData. Cách này cũng hợp lệ và có thể phù hợp với form đơn giản hoặc tích hợp thư viện. Điểm khác biệt là ứng dụng không điều khiển từng thay đổi của giá trị qua state. Cần chọn có chủ đích thay vì trộn hai cách khiến dữ liệu form khó theo dõi.

## 11. Event handler là nơi diễn đạt ý định thay đổi state

Giao diện khai báo không loại bỏ event. Người dùng vẫn click, nhập, kéo thả hoặc gửi form. Event handler chuyển tương tác đó thành một yêu cầu thay đổi state hoặc gọi một hành động nghiệp vụ.

Ví dụ:

```tsx
<button onClick={() => setQuantity(current => current + 1)}>
  Tăng số lượng
</button>
```

Handler không cần biết nhãn số lượng nằm ở node nào. Nó chỉ cập nhật state; phần hiển thị phụ thuộc state sẽ tự phản ánh giá trị mới.

Với cập nhật dựa trên state trước đó, nên dùng functional update như `setQuantity(current => current + 1)`. Cách này tránh phụ thuộc vào một giá trị state có thể đã cũ trong closure khi có nhiều cập nhật liên tiếp.

## 12. Effects và imperative escape hatches

Không phải mọi thứ đều có thể biểu diễn thành cây UI. Ứng dụng có thể cần đồng bộ với hệ thống bên ngoài: đăng ký event listener, kết nối WebSocket, khởi tạo bản đồ, phát video hoặc gọi API. Đây là nơi tác dụng phụ (side effect) và thao tác imperative vẫn cần thiết.

Trong React, `useEffect` thường dùng để đồng bộ component với hệ thống bên ngoài sau khi render được commit:

```tsx
import { useEffect, useState } from "react";

function ConnectionStatus({ roomId }: { roomId: string }) {
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    const connection = createRoomConnection(roomId);
    connection.on("connected", () => setConnected(true));
    connection.on("disconnected", () => setConnected(false));
    connection.connect();

    return () => {
      connection.disconnect();
    };
  }, [roomId]);

  return <p>{connected ? "Đã kết nối" : "Đang ngắt kết nối"}</p>;
}
```

Khi `roomId` thay đổi, effect được chạy lại theo dependency; cleanup ngắt kết nối cũ trước khi đồng bộ với phòng mới. Ví dụ giả định `createRoomConnection` là API của ứng dụng.

Effect nên có mục tiêu rõ là đồng bộ với một hệ thống bên ngoài. Không nên dùng effect chỉ để tính giá trị có thể suy ra từ state hoặc props:

```tsx
// Không cần tạo state phụ và effect chỉ để tính tổng.
const total = items.reduce(
  (sum, item) => sum + item.unitPrice * item.quantity,
  0,
);
```

Ref cũng là một lối thoát imperative có kiểm soát, ví dụ focus input, đo kích thước phần tử hoặc truyền node DOM cho thư viện ngoài. Dùng ref khi cần tương tác với một đối tượng cụ thể; không biến ref thành cách thay thế toàn bộ luồng state-driven rendering.

## 13. State không nên bị sửa trực tiếp

Trong các mô hình state bất biến, cập nhật tạo ra giá trị mới thay vì sửa object hoặc array đang được chia sẻ.

Không nên:

```tsx
items[0].quantity += 1;
setItems(items);
```

Ở đây, cùng một array và object bị sửa tại chỗ. Framework hoặc cơ chế so sánh tham chiếu có thể không nhận ra thay đổi như mong đợi; ngoài ra, component khác đang giữ tham chiếu đến object đó cũng bị ảnh hưởng.

Nên tạo bản cập nhật mới:

```tsx
setItems(current =>
  current.map(item =>
    item.id === targetId
      ? { ...item, quantity: item.quantity + 1 }
      : item,
  ),
);
```

State bất biến giúp việc so sánh, memoization, lịch sử thay đổi và kiểm thử dễ dự đoán hơn. Một số thư viện cho phép viết cú pháp trông như mutation nhưng thực tế tạo bản sao bên dưới; cần hiểu hợp đồng của thư viện đó.

## 14. Accessibility là một phần của mô tả UI

Khai báo giao diện không chỉ là mô tả màu sắc và vị trí. Cấu trúc semantic HTML, nhãn form, trạng thái disabled, thông báo lỗi và thứ tự focus cũng là một phần của kết quả cần thể hiện.

Ví dụ:

- Dùng `<button>` cho hành động có thể kích hoạt, không dùng `<div>` chỉ vì dễ gắn click.
- Gắn `<label>` với input để tên trường được công nghệ hỗ trợ tiếp cận nhận biết.
- Dùng `role="status"` cho thông báo tiến trình phù hợp và `role="alert"` cho thông báo lỗi cần được thông báo.
- Giữ trạng thái focus hợp lý sau khi thêm hoặc xóa phần tử.
- Không chỉ dùng màu sắc để biểu đạt lỗi hoặc trạng thái thành công.

Vì UI được mô tả theo state, có thể khai báo rõ các thuộc tính như `aria-expanded`, `aria-invalid`, `aria-pressed` hoặc `disabled` dựa trên dữ liệu. Điều này giúp giao diện hiển thị và giao diện trợ năng cùng phản ánh trạng thái logic.

## 15. Tính khai báo không đồng nghĩa với không có logic

Component vẫn có thể chứa điều kiện, phép tính và event handler. Tính khai báo nằm ở cách mô tả quan hệ giữa state/props với UI, không phải ở việc loại bỏ mọi câu lệnh trong chương trình.

Ví dụ, điều kiện:

```tsx
{isAdmin ? <AdminPanel /> : <ReadOnlyPanel />}
```

khai báo component nào xuất hiện theo quyền hiện tại. Mã vẫn dùng biểu thức điều kiện, nhưng không phải viết các lệnh tạo node, tìm node cũ và xóa node không còn cần.

Tương tự, một component có thể gọi hàm định dạng, tính toán hoặc selector để tạo view model. Nên giữ logic nghiệp vụ phức tạp ở module/domain layer phù hợp và để component tập trung vào trình bày cùng tương tác.

## 16. Giao diện khai báo không bảo đảm tự động nhanh

Framework giúp quản lý việc cập nhật, nhưng cấu trúc state và component vẫn quyết định chi phí render.

Một số nguyên tắc:

- Giữ state gần nơi sử dụng nhất có thể để thay đổi không làm render lại phạm vi không cần thiết.
- Chia component theo trách nhiệm và ranh giới dữ liệu hợp lý.
- Dùng key ổn định cho danh sách.
- Tránh tạo state trùng lặp và effect đồng bộ không cần thiết.
- Memoize khi đo đạc cho thấy phép tính hoặc render lặp thực sự tốn kém.
- Phân trang hoặc ảo hóa danh sách lớn thay vì tạo hàng chục nghìn node cùng lúc.
- Tránh truyền object/function mới ở mọi render nếu nó thực sự phá memoization ở component con có chi phí cao; đừng thêm memoization một cách máy móc.

Không nên tối ưu chỉ dựa vào cảm giác. Dùng profiler và đo trên dữ liệu gần thực tế để tìm component hoặc phép tính gây chi phí.

## 17. So sánh một số framework giao diện

Các framework không có cùng cú pháp hay mô hình cập nhật, nhưng đều có thể diễn đạt UI dựa trên dữ liệu:

| Công nghệ | Cách mô tả thường gặp | Cơ chế cập nhật khái quát |
|---|---|---|
| React | Component trả về JSX theo props/state | Reconciliation và commit các thay đổi cần thiết |
| Vue | Template kết hợp reactive state | Dependency tracking cập nhật phần phụ thuộc |
| Angular | Template binding với component state | Change detection cập nhật view theo dữ liệu |
| Svelte | Component/template với state reactive | Compiler/runtime tạo cập nhật cho phần phụ thuộc |
| Flutter | Widget tree được tạo từ state | Framework cập nhật/render widget và render objects |

Không nên đánh đồng các implementation. Ví dụ, Vue/Svelte có thể theo dõi dependency chi tiết hơn, React thường đánh giá lại component theo state/props và dùng reconciliation, còn Flutter mô tả widget tree chứ không tạo DOM. Điểm chung ở cấp tư duy là người viết mô tả kết quả UI theo dữ liệu; framework quản lý phần đồng bộ với nền tảng hiển thị.

## 18. Kiểm thử theo hành vi thay vì kiểm tra lệnh DOM nội bộ

Vì component mô tả giao diện theo state, kiểm thử nên tập trung vào những gì người dùng nhìn thấy và có thể thực hiện:

| Hành động | Kết quả cần xác nhận |
|---|---|
| Tăng số lượng | Số lượng và tổng tiền được cập nhật |
| Xóa item cuối cùng | Thông báo giỏ hàng trống xuất hiện; nút thanh toán bị disabled |
| Nhập từ khóa | Giá trị input và trạng thái nút tìm kiếm phản ánh query |
| Tải dữ liệu | Có trạng thái loading, success hoặc error phù hợp |
| Thay đổi thứ tự danh sách | Dữ liệu và state của từng item vẫn gắn với đúng key |
| Người dùng bàn phím | Có thể focus và kích hoạt các control theo thứ tự hợp lý |
| Kết nối ngoài bị ngắt | Trạng thái kết nối hiển thị đúng và cleanup được thực hiện |

Không nên kiểm thử quá chặt vào số lần component render hoặc số lệnh DOM nội bộ nếu framework không cam kết các chi tiết đó. Những chi tiết triển khai có thể thay đổi giữa phiên bản mà không làm thay đổi hành vi người dùng.

## 19. Khi nào cần thao tác imperative trực tiếp?

Thao tác imperative vẫn hợp lý trong một số tình huống:

- Tích hợp thư viện bên ngoài cần DOM node hoặc instance cụ thể.
- Focus, scroll, đo kích thước hoặc điều khiển media.
- Làm việc với canvas, WebGL hoặc API trình duyệt không biểu diễn như component thông thường.
- Tối ưu một đoạn cập nhật đặc biệt sau khi đã đo đạc và hiểu rõ tác động.

Nên giới hạn các thao tác này ở ranh giới nhỏ. Component bên ngoài vẫn có thể nhận props/state khai báo; phần tích hợp imperative chỉ đồng bộ tài nguyên đặc biệt khi đầu vào thay đổi và dọn dẹp khi component không còn cần nó.

Nếu nhiều nơi cùng trực tiếp sửa một node do framework quản lý, framework và mã imperative có thể ghi đè nhau. Hãy xác định rõ ai sở hữu node và ai chịu trách nhiệm vòng đời của nó.

## 20. Chuyển từ tư duy sửa DOM sang tư duy state-driven

Khi chuyển một màn hình từ cách mệnh lệnh sang khai báo, có thể làm theo các bước:

1. Xác định dữ liệu nghiệp vụ làm nguồn cho giao diện.
2. Liệt kê state thực sự cần lưu; tách giá trị có thể tính ra thành derived data.
3. Chia giao diện thành component theo trách nhiệm và dữ liệu đầu vào.
4. Mô tả các trạng thái loading, empty, error, success và quyền truy cập.
5. Chuyển event handler thành cập nhật state hoặc lời gọi hành động nghiệp vụ.
6. Dùng key ổn định cho danh sách và cập nhật state theo cách bất biến.
7. Đưa tích hợp bên ngoài vào effect/ref hoặc module chuyên trách, có cleanup khi cần.
8. Kiểm thử hành vi và accessibility từ góc nhìn người dùng.

Không nhất thiết phải viết lại toàn bộ ứng dụng một lần. Có thể chuyển từng vùng UI, miễn là ranh giới sở hữu DOM và state rõ ràng trong thời gian hai cách tiếp cận cùng tồn tại.

## 21. Câu hỏi để đọc một component khai báo

Khi xem một component, hãy hỏi:

1. Props nào là đầu vào từ bên ngoài và state nào được component sở hữu?
2. Giao diện được suy ra từ state/props bằng những điều kiện nào?
3. Có dữ liệu trùng lặp nào có thể tính từ state hiện tại không?
4. Event handler cập nhật nguồn state nào?
5. Danh sách có key ổn định và duy nhất không?
6. Render có sửa props/state hoặc thực hiện tác dụng phụ không?
7. Effect đang đồng bộ với hệ thống bên ngoài nào và có cleanup phù hợp không?
8. Các trạng thái loading, empty, error và disabled có được mô tả đầy đủ không?
9. Semantic HTML và accessibility có phản ánh đúng trạng thái không?
10. Có thao tác imperative nào cùng sửa một node do framework quản lý không?

Phân biệt mô tả giao diện với thao tác sửa từng thành phần giúp ứng dụng giữ một nguồn state rõ ràng và để framework quản lý việc đồng bộ UI. Người viết vẫn xử lý sự kiện, gọi dịch vụ và tích hợp API bên ngoài, nhưng các phần hiển thị được mô tả như kết quả của dữ liệu hiện tại. Nhờ vậy, khi state thay đổi, toàn bộ giao diện liên quan có thể phản ánh cùng một trạng thái logic mà không cần tự duy trì từng lệnh chỉnh sửa DOM rời rạc.
