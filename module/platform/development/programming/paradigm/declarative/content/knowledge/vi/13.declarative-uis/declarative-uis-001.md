# Mô tả cây giao diện từ dữ liệu và trạng thái ứng dụng

Trong giao diện mệnh lệnh, mã thường mô tả từng thao tác trực tiếp lên màn hình: tạo phần tử, gắn vào một nút cha, đổi nội dung, ẩn một vùng hoặc xóa một hàng. Khi giao diện có nhiều trạng thái, nhiều nhánh hiển thị và dữ liệu thay đổi liên tục, cách làm này dễ khiến các thao tác cập nhật phân tán và khó giữ cho màn hình nhất quán.

Giao diện khai báo (*declarative UI*) diễn đạt điều ngược lại: **với dữ liệu và trạng thái hiện tại, giao diện cần có cấu trúc và nội dung như thế nào**. Ứng dụng mô tả cây thành phần, điều kiện hiển thị, danh sách và thuộc tính; framework hoặc UI engine chịu trách nhiệm tạo, cập nhật và loại bỏ các phần tử hiển thị khi dữ liệu thay đổi.

Một cách hình dung ngắn gọn là:

\[
UI = render(data, state, props)
\]

Biểu thức này không có nghĩa mọi framework đều dùng cùng một thuật toán render. Nó diễn đạt nguyên tắc: giao diện là kết quả của việc diễn giải dữ liệu, trạng thái và đầu vào của thành phần. Khi trạng thái đổi, hệ thống tính lại phần mô tả liên quan và cập nhật giao diện để phản ánh trạng thái mới.

## 1. Từ thao tác DOM sang mô tả kết quả

Giả sử cần hiển thị tên người dùng và trạng thái đăng nhập.

Với cách thao tác DOM trực tiếp, mã có thể tìm phần tử rồi đổi nội dung:

```javascript
const title = document.querySelector("#welcome");
const loginButton = document.querySelector("#login-button");

if (user) {
  title.textContent = `Xin chào, ${user.name}`;
  loginButton.hidden = true;
} else {
  title.textContent = "Bạn chưa đăng nhập";
  loginButton.hidden = false;
}
```

Khi ứng dụng có thêm nhiều trạng thái, người viết phải nhớ cập nhật mọi phần tử bị ảnh hưởng ở tất cả các nhánh. Nếu quên một thao tác, màn hình có thể hiển thị trạng thái không nhất quán, chẳng hạn tiêu đề báo đã đăng nhập nhưng nút đăng nhập vẫn xuất hiện.

Với cách khai báo, ta mô tả kết quả dựa trên trạng thái:

```jsx
function Welcome({ user }) {
  return (
    <section>
      <h1>{user ? `Xin chào, ${user.name}` : "Bạn chưa đăng nhập"}</h1>
      {!user && <button>Đăng nhập</button>}
    </section>
  );
}
```

Khi `user` có giá trị, thành phần mô tả tiêu đề chào mừng và không tạo nút đăng nhập. Khi `user` là `null`, nó mô tả tiêu đề mặc định và nút đăng nhập. Framework quyết định cần thay đổi những nút giao diện nào để kết quả trên màn hình phù hợp với mô tả mới.

Ví dụ dùng JSX và React để minh họa. Vue templates, Svelte, Angular templates, SwiftUI, Jetpack Compose và các UI DSL khác có cú pháp riêng nhưng cùng chia sẻ ý tưởng mô tả giao diện từ dữ liệu và trạng thái.

## 2. Cây giao diện là gì?

Giao diện thường có cấu trúc phân cấp. Một trang có thể gồm thanh điều hướng, vùng nội dung và chân trang; vùng nội dung có thể gồm tiêu đề, bộ lọc, danh sách và phân trang. Cấu trúc này có thể được mô tả như một cây:

```mermaid
flowchart TD
    A[App] --> B[Header]
    A --> C[Main]
    A --> D[Footer]
    C --> E[FilterPanel]
    C --> F[ProductList]
    F --> G[ProductItem]
    F --> H[ProductItem]
    F --> I[ProductItem]
```

Mỗi nút trong cây đại diện cho một thành phần, phần tử giao diện nguyên thủy hoặc vùng nội dung. Quan hệ cha-con thể hiện cách các thành phần được lồng nhau. Cây này là mô hình logic của giao diện; framework có thể chuyển nó thành DOM, native view, canvas command hoặc một dạng đầu ra khác.

Ví dụ JSX:

```jsx
function ProductPage({ products }) {
  return (
    <PageLayout>
      <Header />
      <main>
        <FilterPanel />
        <ProductList products={products} />
      </main>
      <Footer />
    </PageLayout>
  );
}
```

`ProductPage` không cần chỉ dẫn từng bước tạo `Header`, thêm vào `main`, rồi gắn `Footer`. Nó mô tả quan hệ thành phần. Framework diễn giải cấu trúc này và quản lý vòng đời của các nút giao diện.

### 2.1. Component tree và DOM tree không hoàn toàn giống nhau

Component tree là cấu trúc thành phần ở cấp ứng dụng. DOM tree là cấu trúc nút mà trình duyệt dùng để biểu diễn tài liệu. Một component có thể tạo ra nhiều phần tử DOM, một phần tử DOM hoặc không tạo phần tử nào tùy điều kiện.

Ví dụ `ProductList` là một component nhưng có thể tạo một `ul` cùng nhiều `li`. Một component chỉ dùng để tính toán hoặc tổ chức logic có thể trả về nội dung con mà không tạo wrapper DOM riêng.

Vì vậy, khi nói “cây giao diện”, cần hiểu đang nói đến cây mô tả của framework hay cây phần tử cuối cùng mà nền tảng hiển thị. Hai cây liên quan nhưng không nhất thiết có cùng số nút hoặc cùng cấu trúc.

## 3. Dữ liệu, props và state

Ba nguồn thông tin thường quyết định giao diện là dữ liệu, props và state.

- **Dữ liệu** là thông tin nghiệp vụ mà giao diện trình bày, ví dụ danh sách sản phẩm, hồ sơ người dùng hoặc kết quả tìm kiếm.
- **Props** là đầu vào mà component cha truyền cho component con. Props mô tả component cần hiển thị gì hoặc hoạt động trong ngữ cảnh nào.
- **State** là thông tin thay đổi theo tương tác hoặc vòng đời của ứng dụng, ví dụ bộ lọc đang chọn, tab đang mở, nội dung biểu mẫu hoặc trạng thái tải dữ liệu.

Ví dụ:

```jsx
function ProductCard({ product, selected }) {
  return (
    <article data-selected={selected}>
      <h2>{product.name}</h2>
      <p>{product.price.toLocaleString("vi-VN")} đ</p>
    </article>
  );
}
```

`product` và `selected` là props. Component nhận đầu vào rồi mô tả nội dung tương ứng. Nó không tự sửa props để thay đổi component cha; nếu cần thay đổi trạng thái, component phát sự kiện hoặc gọi callback do cha truyền xuống.

State thường được giữ ở component hoặc store quản lý trạng thái. Khi state đổi, UI engine lên lịch tính lại mô tả giao diện có liên quan. Không nên coi mọi dữ liệu đều cần trở thành state: dữ liệu có thể được suy ra từ props hoặc state hiện có.

## 4. Giao diện là hàm của trạng thái

Một nguyên tắc cốt lõi của UI khai báo là cùng một đầu vào logic sẽ tạo cùng một mô tả giao diện, nếu hàm render không phụ thuộc vào tác dụng phụ hoặc nguồn biến đổi bên ngoài.

```jsx
function CartSummary({ items }) {
  const itemCount = items.reduce((sum, item) => sum + item.quantity, 0);
  const total = items.reduce(
    (sum, item) => sum + item.quantity * item.unitPrice,
    0
  );

  return (
    <section>
      <p>{itemCount} sản phẩm</p>
      <strong>{total.toLocaleString("vi-VN")} đ</strong>
    </section>
  );
}
```

Số lượng và tổng tiền được tính từ `items`. Nếu `items` thay đổi, lần render tiếp theo tạo nội dung mới tương ứng. Không cần lưu riêng `itemCount` và `total` vào state nếu chúng luôn có thể tính được từ dữ liệu giỏ hàng.

### 4.1. Trạng thái là nguồn sự thật cho giao diện

Nếu một trạng thái được lưu ở nhiều nơi và cập nhật độc lập, các bản sao có thể lệch nhau. Ví dụ, lưu cả `items`, `itemCount` và `total` trong ba state riêng đòi hỏi mọi thao tác thêm/xóa/sửa phải cập nhật đồng bộ cả ba.

Thường nên lưu dữ liệu nền tối thiểu rồi tính giá trị dẫn xuất (*derived values*) trong quá trình render hoặc selector. Điều này giảm số bất biến phải duy trì và tránh trạng thái mâu thuẫn.

### 4.2. Render nên thuần và có thể dự đoán

Một hàm render tốt tập trung mô tả giao diện. Không nên gửi HTTP request, ghi cơ sở dữ liệu, sửa biến toàn cục hoặc thao tác DOM trực tiếp trong phần render. Các hành động đó là tác dụng phụ và cần đặt trong event handler, effect hoặc lớp dịch vụ thích hợp.

Nếu render vừa tính giao diện vừa thay đổi dữ liệu bên ngoài, framework có thể gọi render nhiều lần để kiểm tra, tối ưu hoặc xử lý cập nhật; tác dụng phụ có thể bị lặp và làm kết quả khó dự đoán.

## 5. Conditional rendering: mô tả giao diện theo điều kiện

Giao diện thường có các nhánh như đang tải, tải lỗi, không có dữ liệu hoặc đã có kết quả. Ta mô tả nhánh phù hợp dựa trên trạng thái hiện tại.

```jsx
function UserPanel({ status, user, error }) {
  if (status === "loading") {
    return <Spinner label="Đang tải hồ sơ" />;
  }

  if (status === "error") {
    return <ErrorMessage message={error.message} />;
  }

  if (!user) {
    return <EmptyState message="Chưa có hồ sơ" />;
  }

  return <UserProfile user={user} />;
}
```

Mỗi trạng thái tạo ra một mô tả cây khác nhau. Framework sẽ thêm, cập nhật hoặc gỡ các component tương ứng. Cách viết này làm rõ những trạng thái mà giao diện hỗ trợ.

### 5.1. Boolean condition và biểu thức hiển thị

Với một vùng nhỏ, có thể dùng biểu thức điều kiện:

```jsx
{isAdmin && <AdminTools />}
{hasError ? <ErrorMessage /> : <Content />}
```

Điều kiện phải có kiểu và ý nghĩa rõ. Trong JavaScript, biểu thức `0 && <Panel />` trả về `0`, nên có thể vô tình hiển thị số 0 thay vì không render gì. Nếu điều kiện có thể là số, hãy chuyển thành Boolean tường minh:

```jsx
{items.length > 0 && <ItemList items={items} />}
```

Với nhiều trạng thái loại trừ nhau, dùng `if`, `switch` hoặc một component trạng thái riêng thường dễ đọc hơn nhiều biểu thức lồng nhau.

## 6. Rendering danh sách từ dữ liệu

Một danh sách dữ liệu có thể được ánh xạ thành một danh sách component hoặc phần tử giao diện:

```jsx
function ProductList({ products }) {
  return (
    <ul>
      {products.map(product => (
        <li key={product.id}>
          <ProductCard product={product} />
        </li>
      ))}
    </ul>
  );
}
```

Mỗi phần tử dữ liệu tạo ra một nhánh con trong cây giao diện. Khi dữ liệu có thêm, bớt hoặc thay đổi thứ tự, framework cần nhận diện phần tử nào tương ứng với component nào.

### 6.1. Vì sao cần key ổn định?

Trong React, `key` giúp reconciliation nhận diện danh tính của từng phần tử trong danh sách qua các lần render. Key nên ổn định và duy nhất trong phạm vi danh sách anh em.

```jsx
// Nên dùng định danh ổn định từ dữ liệu
products.map(product => (
  <ProductCard key={product.id} product={product} />
));
```

Không nên mặc định dùng chỉ số mảng làm key nếu danh sách có thể chèn, xóa hoặc sắp xếp lại:

```jsx
// Có thể gây ghép nhầm state của component khi thứ tự thay đổi
products.map((product, index) => (
  <ProductCard key={index} product={product} />
));
```

Nếu một hàng bị xóa ở giữa, các index phía sau dịch chuyển. Framework có thể hiểu component ở vị trí đó vẫn là component cũ và giữ nhầm state nội bộ, ví dụ nội dung input đang nhập hoặc trạng thái mở rộng. Key ổn định giúp gắn state với đúng thực thể dữ liệu.

Key không phải thuộc tính hiển thị mà component con tự động nhận như prop. Nếu component cần `product.id`, hãy truyền nó riêng.

### 6.2. Danh sách rỗng và dữ liệu trùng

Hãy xác định giao diện khi danh sách rỗng:

```jsx
function ProductResults({ products }) {
  if (products.length === 0) {
    return <EmptyState message="Không tìm thấy sản phẩm" />;
  }

  return <ProductList products={products} />;
}
```

Nếu dữ liệu có thể chứa hai phần tử cùng ID, key sẽ không còn duy nhất. Đây thường là dấu hiệu dữ liệu nguồn hoặc phép hợp nhất dữ liệu có vấn đề. Không nên tạo key ngẫu nhiên mỗi lần render để che lỗi; điều đó khiến framework coi mọi component là mới và làm mất khả năng giữ state.

## 7. Component composition: chia cây thành phần có trách nhiệm rõ

Component giúp chia giao diện thành những đơn vị có thể tái sử dụng và kiểm thử. Một component nên có trách nhiệm đủ rõ, đầu vào dễ hiểu và giới hạn tác dụng phụ.

Ví dụ trang quản lý đơn hàng:

```jsx
function OrdersPage({ orders, filters, onFilterChange }) {
  const visibleOrders = orders.filter(order => {
    return filters.status === "ALL" || order.status === filters.status;
  });

  return (
    <PageLayout>
      <PageHeader title="Đơn hàng" />
      <OrderFilters value={filters} onChange={onFilterChange} />
      <OrderList orders={visibleOrders} />
    </PageLayout>
  );
}
```

`OrdersPage` điều phối dữ liệu và cấu trúc. `OrderFilters` mô tả bộ lọc; `OrderList` mô tả danh sách; `PageHeader` mô tả tiêu đề. Cấu trúc component làm rõ ranh giới trách nhiệm và cho phép thay đổi từng vùng độc lập.

### 7.1. Props truyền xuống, sự kiện truyền lên

Một mô hình phổ biến là luồng dữ liệu một chiều:

```mermaid
flowchart TD
    A[Parent state] -->|props| B[Child component]
    B --> C[User interaction]
    C -->|callback / event| A
    A --> D[New state]
    D --> B
```

Component cha sở hữu state và truyền giá trị xuống con qua props. Khi người dùng tương tác, component con gọi callback để thông báo ý định. Cha cập nhật state; giao diện được render lại với props mới.

Luồng một chiều giúp truy vết nguyên nhân thay đổi dễ hơn. Một component con không âm thầm sửa dữ liệu của cha; nó phát ra sự kiện có ý nghĩa như `onStatusChange`, `onDelete` hoặc `onSubmit`.

### 7.2. Chọn vị trí sở hữu state

State nên được đặt ở thành phần chung thấp nhất có thể đáp ứng các component cần dùng nó. Nếu hai component anh em cùng cần bộ lọc, có thể đưa state lên component cha chung. Nếu nhiều vùng độc lập ở xa nhau cùng cần trạng thái, có thể dùng context hoặc state store.

Không nên đưa mọi state lên một store toàn cục. State chỉ phục vụ một input hoặc một accordion có thể nằm ngay trong component đó. Chọn vị trí phù hợp giúp giảm phạm vi render và tránh coupling không cần thiết.

## 8. Sự kiện thay đổi state và cập nhật giao diện

Giao diện khai báo không loại bỏ sự kiện. Nó tách cách mô tả kết quả hiển thị khỏi cách xử lý tương tác.

Ví dụ bộ đếm:

```jsx
function Counter() {
  const [count, setCount] = useState(0);

  return (
    <section>
      <p>Đã bấm {count} lần</p>
      <button onClick={() => setCount(value => value + 1)}>
        Tăng
      </button>
    </section>
  );
}
```

Callback của nút mô tả hành động cập nhật state. Khi state thay đổi, framework gọi lại quá trình render để tạo mô tả mới. Người viết không cần tìm đoạn `p` rồi tự sửa `textContent`.

### 8.1. State là bất biến theo góc nhìn render

Trong React, nên cập nhật object và array theo cách tạo giá trị mới thay vì sửa trực tiếp giá trị state hiện có:

```jsx
setItems(current =>
  current.map(item =>
    item.id === changed.id ? { ...item, done: true } : item
  )
);
```

Tạo giá trị mới giúp framework và các công cụ so sánh nhận biết thay đổi theo quy ước của state. Sửa trực tiếp một object cũ có thể làm việc phát hiện thay đổi không đúng hoặc khiến component khác nhìn thấy dữ liệu bị thay đổi ngoài dự kiến.

### 8.2. Cập nhật state không đồng nghĩa sửa DOM ngay lập tức

Framework thường lên lịch cập nhật, có thể gom nhiều thay đổi để giảm số lần render. Vì vậy, không nên giả định gọi `setState` là DOM đã thay đổi ngay trên dòng tiếp theo. Nếu cần thực hiện hành động sau khi giao diện đã cập nhật, hãy dùng cơ chế phù hợp của framework thay vì đọc DOM ngay sau lệnh cập nhật.

## 9. Dữ liệu bất đồng bộ và trạng thái giao diện

Một màn hình lấy dữ liệu từ API thường có nhiều trạng thái: chưa bắt đầu, đang tải, thành công nhưng rỗng, thành công có dữ liệu và thất bại.

Có thể mô hình hóa bằng một state rõ ràng:

```jsx
const [request, setRequest] = useState({
  status: "idle",
  data: [],
  error: null
});
```

Giao diện diễn giải state:

```jsx
function Results({ request }) {
  switch (request.status) {
    case "loading":
      return <Spinner />;
    case "error":
      return <ErrorMessage message={request.error.message} />;
    case "success":
      return request.data.length > 0
        ? <ResultList items={request.data} />
        : <EmptyState message="Không có kết quả" />;
    default:
      return <p>Nhập điều kiện để tìm kiếm</p>;
  }
}
```

Mô hình này tránh dùng nhiều Boolean độc lập như `isLoading`, `hasError`, `isSuccess`, `isEmpty` mà có thể vô tình cùng true trong một trạng thái không hợp lệ. Một state machine hoặc discriminated union giúp các trạng thái loại trừ nhau rõ ràng.

### 9.1. Loading không phải là dữ liệu rỗng

`data: []` có thể biểu diễn kết quả hợp lệ không có bản ghi, nhưng cũng có thể là giá trị ban đầu trước khi request hoàn thành. Nếu chỉ nhìn vào danh sách, giao diện không phân biệt được “chưa tải” với “đã tải và không có kết quả”. Trạng thái request cần được mô tả riêng.

### 9.2. Tránh kết quả cũ ghi đè kết quả mới

Người dùng có thể gửi hai truy vấn liên tiếp. Nếu request thứ nhất hoàn thành sau request thứ hai, kết quả cũ có thể ghi đè dữ liệu mới. Cần dùng cơ chế hủy request, request ID hoặc kiểm tra phiên bản để chỉ chấp nhận kết quả thuộc truy vấn hiện hành.

Đây là vấn đề đồng bộ dữ liệu bất đồng bộ, không thể giải quyết chỉ bằng conditional rendering. UI khai báo giúp hiển thị trạng thái rõ ràng; logic dữ liệu vẫn phải bảo đảm kết quả được gắn với đúng yêu cầu.

## 10. Controlled inputs và biểu mẫu

Một input có thể được điều khiển bởi state. Giá trị hiển thị luôn phản ánh state; khi người dùng nhập, event handler cập nhật state.

```jsx
function SearchBox() {
  const [query, setQuery] = useState("");

  return (
    <label>
      Tìm kiếm
      <input
        value={query}
        onChange={event => setQuery(event.target.value)}
      />
    </label>
  );
}
```

Đây là controlled input. State là nguồn sự thật cho giá trị input. Ứng dụng có thể chuẩn hóa, kiểm tra hoặc dùng giá trị đó để tính kết quả giao diện.

Uncontrolled input để trình duyệt hoặc widget giữ giá trị nội bộ, ứng dụng đọc khi cần qua ref hoặc form submission. Hai cách đều có chỗ dùng; nên chọn dựa trên yêu cầu validation tức thời, đồng bộ state và tích hợp với form.

### 10.1. Validation như một phần của trạng thái

Một biểu mẫu có thể mô tả các trạng thái `pristine`, `dirty`, `valid`, `invalid`, `submitting`, `submitted` hoặc `failed`. Thông báo lỗi và trạng thái nút submit được suy ra từ state:

```jsx
<button disabled={!formValid || submitting}>
  {submitting ? "Đang gửi..." : "Gửi"}
</button>
```

Không nên chỉ đổi màu viền input bằng thao tác DOM riêng. Hãy biểu diễn lỗi trong state và mô tả thuộc tính, thông báo và trạng thái truy cập từ dữ liệu đó.

## 11. Side effects: tách hành động bên ngoài khỏi render

Một giao diện có thể cần gọi API, đăng ký subscription, đặt timer hoặc đồng bộ với một thư viện bên ngoài. Đây là tác dụng phụ (*side effects*), vì chúng tương tác với thế giới bên ngoài thay vì chỉ tính mô tả giao diện.

Trong React, `useEffect` là một cơ chế đồng bộ component với hệ thống bên ngoài:

```jsx
function UserDetails({ userId }) {
  const [user, setUser] = useState(null);

  useEffect(() => {
    const controller = new AbortController();

    fetch(`/api/users/${userId}`, { signal: controller.signal })
      .then(response => {
        if (!response.ok) throw new Error("Không tải được hồ sơ");
        return response.json();
      })
      .then(setUser)
      .catch(error => {
        if (error.name !== "AbortError") {
          // Cập nhật trạng thái lỗi trong ứng dụng thực tế
        }
      });

    return () => controller.abort();
  }, [userId]);

  return user ? <UserProfile user={user} /> : <Spinner />;
}
```

Ví dụ cho thấy effect được chạy khi `userId` thay đổi và cleanup hủy request cũ khi effect không còn phù hợp. Ứng dụng thực tế thường dùng một request-state object để thể hiện loading, success và error đầy đủ.

Không phải mọi framework đều dùng effect hook. Một số framework có lifecycle, resource, loader hoặc reactive effect riêng. Nguyên tắc chung là tách mô tả giao diện thuần khỏi việc đồng bộ với API, timer, browser API hoặc dịch vụ bên ngoài.

### 11.1. Effect không phải nơi tính mọi giá trị dẫn xuất

Nếu `fullName` chỉ là `firstName + lastName`, không cần effect để cập nhật `fullName` vào state mỗi khi một phần thay đổi. Hãy tính trực tiếp khi render hoặc qua selector. Effect phù hợp cho đồng bộ bên ngoài, không phải để nhân đôi dữ liệu nội bộ có thể suy ra.

### 11.2. Cleanup và vòng đời

Khi component bị gỡ hoặc dependency thay đổi, một effect có thể cần hủy subscription, timer hoặc request cũ. Cleanup giúp tránh callback cập nhật trạng thái đã lỗi thời và tránh rò rỉ tài nguyên.

## 12. Reconciliation: biến mô tả mới thành thay đổi giao diện

Khi state hoặc props thay đổi, framework cần xác định phần nào của giao diện phải được cập nhật. Quá trình đối chiếu cây mô tả trước và sau thường được gọi là reconciliation.

Một mô hình khái quát:

```mermaid
flowchart TD
    A[State hoặc props thay đổi] --> B[Tạo mô tả UI mới]
    B --> C[Đối chiếu với mô tả trước]
    C --> D[Xác định component/phần tử cần cập nhật]
    D --> E[Áp dụng thay đổi lên nền tảng hiển thị]
    E --> F[Người dùng thấy giao diện mới]
```

Trong React, quá trình này thường liên quan đến render và reconciliation của cây element. Các framework khác có thể dùng compiler, fine-grained reactivity hoặc cơ chế cập nhật khác; không phải mọi UI khai báo đều tạo Virtual DOM.

Điều người viết component cần quan tâm là hợp đồng đầu ra: cùng dữ liệu và state thì component mô tả giao diện nào. Framework có thể tối ưu cách áp dụng thay đổi miễn là hành vi quan sát được phù hợp với hợp đồng.

### 12.1. Identity, key và vị trí trong cây

Framework phải xác định component nào tiếp tục tồn tại qua lần render mới. Trong React, identity chịu ảnh hưởng bởi vị trí trong cây, loại component và `key`. Nếu loại component hoặc key thay đổi, state nội bộ có thể được khởi tạo lại vì framework xem đó là một component khác.

Đây là lý do không nên tạo component function mới bên trong component cha ở mỗi lần render nếu điều đó làm thay đổi identity theo cách không mong muốn. Cũng cần chọn key ổn định khi danh sách thay đổi.

### 12.2. Không đồng nhất reconciliation với Virtual DOM

Virtual DOM là một kỹ thuật biểu diễn cây phần tử trung gian được một số framework sử dụng. Reconciliation là quá trình xác định sự khác biệt và cập nhật kết quả. Các framework compiler-driven có thể biên dịch template thành các lệnh cập nhật trực tiếp mà không cần xây lại toàn bộ cây Virtual DOM.

Vì vậy, “UI khai báo” là mô hình lập trình ở cấp ý định; Virtual DOM chỉ là một trong nhiều cách triển khai.

## 13. Accessibility cũng phải được mô tả theo trạng thái

Một component khai báo cần mô tả không chỉ nội dung nhìn thấy mà còn ngữ nghĩa cho công nghệ hỗ trợ. Ví dụ, nút đang gửi biểu mẫu cần thể hiện trạng thái disabled hoặc busy; thông báo lỗi cần được gắn với trường nhập tương ứng; menu mở cần thể hiện trạng thái mở.

```jsx
function SaveButton({ saving, onSave }) {
  return (
    <button
      type="button"
      disabled={saving}
      aria-busy={saving}
      onClick={onSave}
    >
      {saving ? "Đang lưu..." : "Lưu thay đổi"}
    </button>
  );
}
```

Trạng thái `saving` điều khiển đồng thời nội dung, khả năng tương tác và thuộc tính accessibility. Nếu chỉ thay text mà không cập nhật trạng thái disabled hoặc aria phù hợp, giao diện có thể gây hiểu nhầm cho người dùng công nghệ hỗ trợ.

Các nguyên tắc nên giữ:

- Dùng phần tử HTML có ngữ nghĩa phù hợp như `button`, `label`, `nav`, `main`, `form`.
- Liên kết nhãn với trường nhập.
- Thể hiện lỗi và trạng thái bằng cả nội dung và thuộc tính thích hợp.
- Giữ thứ tự focus hợp lý khi mở/đóng dialog hoặc menu.
- Không dùng màu sắc làm tín hiệu duy nhất.
- Đảm bảo trạng thái disabled, expanded, selected và busy phản ánh state thật.

## 14. Kiểm thử giao diện khai báo

Vì component mô tả kết quả từ đầu vào, ta có thể kiểm thử theo các tổ hợp props và state. Một component thuần thường dễ kiểm thử vì không cần dựng toàn bộ ứng dụng hoặc gọi dịch vụ bên ngoài.

Các lớp kiểm thử thường gặp:

1. **Render test:** với props/state cụ thể, nội dung và cấu trúc mong đợi có xuất hiện không?
2. **Conditional test:** loading, empty, error và success có hiển thị đúng nhánh không?
3. **List test:** dữ liệu thêm, xóa, đổi thứ tự có tạo đúng các hàng và identity không?
4. **Interaction test:** click, nhập liệu, submit có phát callback hoặc cập nhật state đúng không?
5. **Accessibility test:** label, role, accessible name và trạng thái aria có đúng không?
6. **Async test:** loading, kết quả, lỗi, request bị hủy và phản hồi đến sai thứ tự được xử lý ra sao?
7. **Integration test:** các component phối hợp với router, store, API và form như mong đợi không?

Ví dụ với React Testing Library:

```jsx
test("shows a login action when there is no user", () => {
  render(<Welcome user={null} />);

  expect(screen.getByRole("heading", { name: "Bạn chưa đăng nhập" }))
    .toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Đăng nhập" }))
    .toBeInTheDocument();
});
```

Test kiểm tra giao diện qua ngữ nghĩa mà người dùng quan sát, thay vì phụ thuộc quá nhiều vào tên class hoặc cấu trúc nội bộ có thể thay đổi.

### 14.1. Kiểm thử chuyển trạng thái

Không chỉ kiểm tra từng trạng thái riêng. Hãy kiểm tra các chuyển đổi như:

- idle → loading → success.
- idle → loading → error → retry → success.
- Có dữ liệu → lọc rỗng → xóa bộ lọc → có dữ liệu.
- Form pristine → dirty → invalid → valid → submitting → submitted.
- Dialog closed → open → closed.

Nhiều lỗi giao diện xuất hiện khi chuyển trạng thái, ví dụ spinner không biến mất sau lỗi, lỗi cũ còn hiển thị sau khi nhập lại hoặc dialog đóng nhưng focus không quay về nút mở.

## 15. Hiệu năng và phạm vi render

Khai báo giao diện không có nghĩa framework luôn cập nhật tối ưu mà không cần thiết kế. Khi dữ liệu lớn hoặc cây component phức tạp, phạm vi render và phép tính dẫn xuất có thể ảnh hưởng hiệu năng.

Một số nguyên tắc:

- Đặt state ở phạm vi nhỏ nhất đủ đáp ứng nhu cầu chia sẻ.
- Tách component theo trách nhiệm và ranh giới dữ liệu hợp lý.
- Dùng key ổn định để framework nhận diện đúng danh tính phần tử.
- Tránh tính toán đắt đỏ lặp lại nếu có thể cache an toàn.
- Chỉ dùng memoization khi có lý do đo lường hoặc dependency rõ ràng.
- Phân trang, virtualization hoặc lazy loading cho danh sách lớn.
- Tránh tạo object/function mới không cần thiết nếu chúng làm mất hiệu quả memoization ở component con.
- Đo bằng profiler và dữ liệu gần với quy mô thực tế.

Memoization không thay thế mô hình dữ liệu tốt. Nếu state được đặt quá cao và mọi component phụ thuộc vào một object lớn luôn thay mới, nhiều vùng có thể render lại. Trước tiên hãy giảm phạm vi state và làm rõ luồng dữ liệu; sau đó mới tối ưu bằng memo hoặc selector.

## 16. Ví dụ tổng hợp: màn hình danh sách đơn hàng

Giả sử màn hình cần hiển thị danh sách đơn, bộ lọc trạng thái và tổng số đơn phù hợp. Component có thể nhận `orders` từ tầng dữ liệu, giữ bộ lọc trong state và suy ra danh sách hiển thị:

```jsx
function OrdersScreen({ orders }) {
  const [status, setStatus] = useState("ALL");

  const visibleOrders = orders.filter(order =>
    status === "ALL" || order.status === status
  );

  return (
    <main>
      <h1>Đơn hàng</h1>

      <label>
        Trạng thái
        <select value={status} onChange={event => setStatus(event.target.value)}>
          <option value="ALL">Tất cả</option>
          <option value="PENDING">Chờ xử lý</option>
          <option value="PAID">Đã thanh toán</option>
          <option value="CANCELLED">Đã hủy</option>
        </select>
      </label>

      <p>{visibleOrders.length} đơn hàng</p>

      {visibleOrders.length === 0 ? (
        <p>Không có đơn hàng phù hợp.</p>
      ) : (
        <ul>
          {visibleOrders.map(order => (
            <li key={order.id}>
              <OrderRow order={order} />
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}
```

Trong ví dụ:

- `orders` là dữ liệu đầu vào.
- `status` là state do màn hình sở hữu.
- `visibleOrders` là dữ liệu dẫn xuất từ `orders` và `status`.
- `select` là controlled input, giá trị hiển thị phản ánh state.
- Điều kiện rỗng quyết định nhánh giao diện.
- `map` chuyển từng đơn hàng thành một nhánh con.
- `key={order.id}` giúp nhận diện hàng ổn định khi danh sách thay đổi.

Khi người dùng chọn trạng thái khác, chỉ state `status` thay đổi. Lần render tiếp theo tính lại `visibleOrders` và mô tả danh sách mới. Không cần viết chuỗi lệnh xóa các `li` cũ rồi tạo `li` mới bằng tay.

## 17. Các hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| Declarative UI không có event handler | Event handler vẫn cần để diễn đạt ý định tương tác và cập nhật state |
| Framework luôn tạo Virtual DOM | Virtual DOM chỉ là một chiến lược; framework khác có thể dùng compiler hoặc fine-grained reactivity |
| Mỗi lần render là toàn bộ DOM bị tạo lại | Framework thường đối chiếu và chỉ áp dụng thay đổi cần thiết theo cơ chế riêng |
| Có thể lưu mọi giá trị hiển thị vào state | Giá trị suy ra được nên được tính từ dữ liệu nền để tránh lệch trạng thái |
| Key chỉ cần duy nhất toàn ứng dụng | Trong React, key cần ổn định và duy nhất trong nhóm phần tử anh em tương ứng |
| `useEffect` dùng để tính mọi dữ liệu dẫn xuất | Effect chủ yếu đồng bộ với hệ thống bên ngoài; dữ liệu có thể suy ra nên tính trực tiếp |
| Chạy render một lần là đủ | Framework có thể render nhiều lần; render nên tránh tác dụng phụ và có thể dự đoán |
| State update đồng nghĩa DOM đổi ngay lập tức | Framework có thể lên lịch và gom cập nhật trước khi commit |

## 18. Checklist thiết kế cây giao diện khai báo

1. Dữ liệu nào quyết định nội dung và cấu trúc giao diện?
2. Props nào là đầu vào của component và state nào thực sự cần lưu?
3. Có giá trị nào có thể suy ra thay vì lưu thành state riêng không?
4. Component tree có phân chia trách nhiệm rõ và tránh wrapper không cần thiết không?
5. Các trạng thái loading, empty, error, success và disabled đã được mô tả chưa?
6. Danh sách có key ổn định, duy nhất theo danh tính dữ liệu không?
7. State được đặt ở component thấp nhất đủ đáp ứng các nơi cần dùng chưa?
8. Sự kiện có phát callback rõ ràng và cập nhật state theo luồng dữ liệu dễ truy vết không?
9. Render có thuần, không gọi API hoặc sửa trạng thái bên ngoài không?
10. Side effect có cleanup và xử lý phản hồi bất đồng bộ lỗi thời không?
11. Form có hợp đồng controlled/uncontrolled rõ và validation nhất quán không?
12. Ngữ nghĩa accessibility có phản ánh đúng state không?
13. Test có bao gồm trạng thái, chuyển trạng thái, tương tác, danh sách và lỗi bất đồng bộ không?
14. Hiệu năng có được đo trước khi thêm memoization hoặc tối ưu phức tạp không?

Mô tả cây giao diện từ dữ liệu và trạng thái giúp ứng dụng có một cách diễn đạt thống nhất về điều người dùng cần nhìn thấy. Component tree tổ chức cấu trúc; props và state cung cấp đầu vào; điều kiện và phép ánh xạ tạo các nhánh; event handler thay đổi trạng thái; UI engine đối chiếu mô tả mới với mô tả cũ để cập nhật nền tảng hiển thị. Khi giữ luồng dữ liệu rõ ràng, render dễ dự đoán và side effect được đặt đúng ranh giới, giao diện trở nên dễ mở rộng, kiểm thử và vận hành hơn.
