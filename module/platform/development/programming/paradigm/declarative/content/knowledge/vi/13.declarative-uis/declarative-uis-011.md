# Kiểm tra kết quả giao diện và tính nhất quán giữa dữ liệu với hiển thị

Trong giao diện khai báo, người phát triển mô tả giao diện cần xuất hiện từ trạng thái hiện tại: dữ liệu nào đang có, người dùng có quyền gì, yêu cầu đang tải hay đã hoàn tất, và điều kiện nào quyết định nút hoặc trường nhập được bật. Framework chuyển mô tả đó thành DOM hoặc cây giao diện. Vì vậy, kiểm thử giao diện cần trả lời hai câu hỏi liên quan:

1. **Người dùng nhìn thấy và tương tác được điều gì?** Nội dung, trạng thái điều khiển, thứ tự, khả năng truy cập và phản hồi sau thao tác có đúng không?
2. **Giao diện có phản ánh đúng dữ liệu và trạng thái nghiệp vụ không?** Số lượng, tổng tiền, bộ lọc, phân trang, thông báo thành công và dữ liệu đã lưu có nhất quán với nguồn sự thật không?

Một màn hình có thể trông đúng nhưng hiển thị dữ liệu cũ, đếm sai hoặc báo thành công trước khi lưu hoàn tất. Ngược lại, dữ liệu backend có thể đúng nhưng giao diện không cập nhật vì state bị giữ lại, cache chưa được làm mới hoặc một response cũ ghi đè kết quả mới. Kiểm thử tốt cần kiểm tra cả kết quả hiển thị lẫn mối quan hệ giữa giao diện, state, API và dữ liệu đã lưu.

## 1. Giao diện khai báo là hàm biểu diễn trạng thái

### View được suy ra từ state

Có thể hình dung một giao diện khai báo bằng quan hệ:

\[
View = render(State, Props, Environment)
\]

Trong đó:

- **State:** dữ liệu và trạng thái tương tác do component hoặc ứng dụng quản lý.
- **Props:** dữ liệu và hành vi được component cha truyền xuống.
- **Environment:** ngôn ngữ, theme, viewport, quyền truy cập, feature flag hoặc cấu hình runtime.
- **View:** kết quả giao diện mà người dùng có thể quan sát và tương tác.

Khi state thay đổi, framework tính toán phần giao diện cần cập nhật. Người viết mô tả kết quả mong muốn; framework quyết định cách cập nhật DOM hoặc native view.

Ví dụ một giỏ hàng có state:

~~~js
const cart = {
  items: [
    { id: "p1", name: "Bàn phím", quantity: 2, unitPrice: 500000 },
    { id: "p2", name: "Chuột", quantity: 1, unitPrice: 300000 }
  ]
};

const itemCount = cart.items.reduce(
  (sum, item) => sum + item.quantity,
  0
);

const total = cart.items.reduce(
  (sum, item) => sum + item.quantity * item.unitPrice,
  0
);
~~~

Giao diện cần hiển thị hai sản phẩm, tổng số lượng là 3 và tổng tiền là 1.300.000 đồng. Các giá trị tổng số lượng và tổng tiền là dữ liệu dẫn xuất từ danh sách mặt hàng. Nếu lưu chúng thành state độc lập rồi cập nhật riêng, ứng dụng có thể rơi vào trạng thái danh sách đã đổi nhưng tổng tiền chưa đổi.

### Kiểm thử hợp đồng giữa state và view

Với một state xác định, cần xác định các điều kiện hiển thị tương ứng:

| Trạng thái dữ liệu | Kết quả giao diện mong đợi |
|---|---|
| Danh sách rỗng | Thông báo chưa có dữ liệu, không hiển thị hàng giả |
| Có 2 sản phẩm, số lượng 3 | Hiển thị đúng 2 sản phẩm và tổng số lượng 3 |
| Một sản phẩm hết hàng | Nút mua của sản phẩm đó bị vô hiệu hóa hoặc có trạng thái phù hợp |
| Đang tải | Hiển thị trạng thái loading; không trình bày dữ liệu cũ như kết quả mới nếu hợp đồng không cho phép |
| API lỗi | Hiển thị thông báo lỗi và hành động thử lại phù hợp |
| Lưu thành công | Hiển thị trạng thái thành công và dữ liệu mới đã được phản ánh |

Kiểm thử không chỉ xác nhận một đoạn text có mặt. Nó xác nhận view biểu diễn đúng state và các quy tắc nghiệp vụ.

## 2. Xác định nguồn sự thật và dữ liệu dẫn xuất

### Single source of truth

Một giá trị nên có nguồn sự thật rõ ràng. Ví dụ, tổng tiền giỏ hàng có thể được tính từ các dòng hàng; trạng thái đơn hàng được lấy từ server; bộ lọc đang chọn được quản lý bởi state của màn hình.

Nếu cùng một dữ liệu được lưu độc lập ở nhiều nơi, các bản sao có thể lệch nhau:

- Danh sách hàng trong component cha.
- Danh sách hàng được copy trong component con.
- Tổng số hàng lưu ở một state riêng.
- Tổng tiền lưu trong một state khác.
- Cache API chứa một phiên bản trước đó.

Không phải mọi bản sao đều sai. Cache và state cục bộ có thể cần thiết cho hiệu năng hoặc trải nghiệm. Nhưng cần định nghĩa ai là nguồn sự thật, ai là bản sao dẫn xuất, lúc nào đồng bộ và cách xử lý khi chúng khác nhau.

### Ưu tiên tính toán giá trị dẫn xuất

Ví dụ trong React:

~~~jsx
function CartSummary({ items }) {
  const itemCount = items.reduce(
    (sum, item) => sum + item.quantity,
    0
  );

  const total = items.reduce(
    (sum, item) => sum + item.quantity * item.unitPrice,
    0
  );

  return (
    <section aria-label="Tóm tắt giỏ hàng">
      <p data-testid="item-count">Số lượng: {itemCount}</p>
      <p data-testid="total">Tổng tiền: {total.toLocaleString("vi-VN")} đ</p>
    </section>
  );
}
~~~

Test nên xác nhận danh sách đầu vào quyết định chính xác nội dung tóm tắt:

~~~jsx
render(
  <CartSummary
    items={[
      { id: "p1", quantity: 2, unitPrice: 500000 },
      { id: "p2", quantity: 1, unitPrice: 300000 }
    ]}
  />
);

expect(screen.getByText("Số lượng: 3")).toBeInTheDocument();
expect(screen.getByText("Tổng tiền: 1.300.000 đ")).toBeInTheDocument();
~~~

Test này xác nhận kết quả mà người dùng nhìn thấy. Nếu component tính sai tổng tiền, test thất bại dù danh sách đầu vào không đổi.

### Khi nào state dẫn xuất vẫn cần được lưu?

Một số phép tính tốn kém hoặc cần snapshot tại một thời điểm cụ thể có thể được memoize hoặc lưu trong cache. Khi đó, cần xác định điều kiện invalidation:

- Dữ liệu đầu vào nào làm kết quả cũ mất hiệu lực?
- Kết quả được gắn với version nào?
- Khi cache chưa cập nhật, giao diện hiển thị loading, stale data hay dữ liệu mới?
- Có thể hiển thị một kết quả đã cũ mà không gây hiểu nhầm không?

Kiểm thử cần thay đổi đầu vào và xác nhận giá trị dẫn xuất được tính lại hoặc cache được invalidated đúng lúc.

## 3. Kiểm tra giao diện theo hành vi người dùng

### Kiểm tra phần tử theo ngữ nghĩa

Test nên tìm phần tử theo vai trò, tên truy cập, nhãn hoặc nội dung mà người dùng nhận biết. Ví dụ:

~~~jsx
const saveButton = screen.getByRole("button", {
  name: "Lưu thay đổi"
});

expect(saveButton).toBeEnabled();
~~~

Cách này kiểm tra cả sự hiện diện và ngữ nghĩa của nút. Nếu nút không có accessible name, test có thể phát hiện một vấn đề accessibility.

Ưu tiên các truy vấn theo thứ tự:

1. Role và accessible name.
2. Label của form control.
3. Placeholder hoặc text hiển thị khi phù hợp.
4. Test ID khi không có cách truy vấn ngữ nghĩa ổn định.

Tránh chọn phần tử bằng class CSS hoặc cấu trúc DOM quá sâu nếu đó không phải hợp đồng người dùng cần kiểm tra. Thay đổi cách style hoặc wrapper không nên làm hỏng test hành vi.

### Kiểm tra tương tác, không chỉ ảnh chụp ban đầu

Một giao diện có thể render đúng ban đầu nhưng không cập nhật sau thao tác. Hãy mô phỏng hành vi thật:

- Nhập dữ liệu vào trường.
- Chọn checkbox, radio hoặc option.
- Nhấn nút lưu.
- Chuyển trang hoặc đổi bộ lọc.
- Mở/đóng dialog.
- Thử lại sau lỗi.

Ví dụ với React Testing Library và user-event:

~~~jsx
test("cập nhật số lượng và tổng tiền khi tăng sản phẩm", async () => {
  const user = userEvent.setup();

  render(<Cart initialItems={[
    { id: "p1", name: "Bàn phím", quantity: 1, unitPrice: 500000 }
  ]} />);

  expect(screen.getByText("Tổng tiền: 500.000 đ")).toBeInTheDocument();

  await user.click(
    screen.getByRole("button", { name: "Tăng số lượng Bàn phím" })
  );

  expect(screen.getByText("Số lượng: 2")).toBeInTheDocument();
  expect(screen.getByText("Tổng tiền: 1.000.000 đ")).toBeInTheDocument();
});
~~~

Test kiểm tra một chuyển trạng thái: hành động tăng số lượng làm state thay đổi và view phản ánh state mới.

### Không kiểm tra chi tiết triển khai nội bộ

Với giao diện khai báo, framework có thể render lại component nhiều lần hoặc thay đổi cách lưu state nội bộ qua phiên bản. Test tập trung vào DOM, accessibility và hành vi người dùng sẽ bền vững hơn test số lần component render, tên biến state hoặc thứ tự gọi hook.

Có thể dùng unit test cho hàm thuần như tính tổng tiền, nhưng vẫn cần component test để xác nhận kết quả được đưa lên giao diện đúng cách.

## 4. Kiểm tra các trạng thái giao diện

Một component dữ liệu thường có nhiều trạng thái hơn “có dữ liệu” và “không có dữ liệu”.

### Loading, success, empty và error

Ví dụ một màn hình danh sách:

~~~jsx
function OrdersPanel({ state }) {
  if (state.status === "loading") {
    return <p role="status">Đang tải đơn hàng...</p>;
  }

  if (state.status === "error") {
    return (
      <div role="alert">
        <p>Không thể tải đơn hàng.</p>
        <button onClick={state.retry}>Thử lại</button>
      </div>
    );
  }

  if (state.orders.length === 0) {
    return <p>Chưa có đơn hàng.</p>;
  }

  return (
    <ul aria-label="Danh sách đơn hàng">
      {state.orders.map(order => (
        <li key={order.id}>
          {order.code} — {order.status}
        </li>
      ))}
    </ul>
  );
}
~~~

Nên có test riêng cho từng trạng thái:

| Trường hợp | Kiểm tra |
|---|---|
| Loading | Có role status và nội dung chờ |
| Error | Có alert, thông báo dễ hiểu và nút thử lại |
| Empty | Có empty state, không có hàng dữ liệu |
| Success có dữ liệu | Đúng số hàng, mã đơn và trạng thái |
| Success sau retry | Dữ liệu xuất hiện và alert lỗi biến mất |

Nếu ứng dụng giữ dữ liệu cũ trong lúc refresh, hãy đặc tả rõ: dữ liệu cũ vẫn hiển thị kèm chỉ báo đang cập nhật hay được thay bằng skeleton. Test phải phản ánh hợp đồng đó.

### Tránh trạng thái không thể xảy ra

Nếu dùng các boolean độc lập như isLoading, hasError, isEmpty, component có thể vô tình rơi vào tổ hợp isLoading = true và hasError = true. Một state machine hoặc discriminated union giúp mô tả trạng thái hợp lệ rõ hơn:

~~~ts
type OrdersState =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "success"; orders: Order[] };
~~~

Khi dùng kiểu này, mỗi trạng thái mang đúng dữ liệu cần thiết. Test có thể bao phủ từng nhánh và không cần xử lý các tổ hợp boolean không hợp lệ.

## 5. Kiểm tra dữ liệu và giao diện sau thao tác bất đồng bộ

### UI phản ánh trạng thái server

Khi người dùng lưu form, thường có các bước:

1. Người dùng thay đổi dữ liệu cục bộ.
2. Giao diện kiểm tra hợp lệ.
3. Ứng dụng gửi request.
4. Server kiểm tra quyền và quy tắc nghiệp vụ.
5. Server ghi dữ liệu và trả kết quả.
6. Ứng dụng cập nhật cache/state.
7. Giao diện hiển thị kết quả mới.

Một test chỉ kiểm tra nút đã được nhấn không chứng minh dữ liệu đã lưu. Cần xác nhận response được xử lý và view phản ánh dữ liệu trả về hoặc dữ liệu được đọc lại từ nguồn có thẩm quyền.

Ví dụ:

~~~jsx
test("hiển thị tên mới sau khi server xác nhận cập nhật", async () => {
  const user = userEvent.setup();
  server.use(
    http.patch("/api/profile", async ({ request }) => {
      const body = await request.json();
      return HttpResponse.json({
        id: "u1",
        name: body.name,
        version: 2
      });
    })
  );

  render(<ProfileEditor profile={{ id: "u1", name: "An", version: 1 }} />);

  const nameInput = screen.getByRole("textbox", { name: "Họ tên" });
  await user.clear(nameInput);
  await user.type(nameInput, "An Nguyễn");
  await user.click(screen.getByRole("button", { name: "Lưu" }));

  expect(await screen.findByText("Đã lưu thay đổi")).toBeInTheDocument();
  expect(screen.getByText("An Nguyễn")).toBeInTheDocument();
});
~~~

Ví dụ dùng MSW để giả lập API ở tầng network; test không cần gọi server thật nhưng vẫn kiểm tra luồng request/response qua client API. Cú pháp handler có thể thay đổi theo phiên bản MSW.

### Test không nên tự khẳng định dữ liệu đã được persist

Nếu mock API luôn trả thành công, test chứng minh component phản ứng đúng với response giả lập. Nó không chứng minh database thật đã ghi dữ liệu. Muốn kiểm tra persistence, cần integration test với backend/database thật hoặc test qua API trong môi trường kiểm thử.

Phân biệt:

- **Component test:** state và view phản ứng đúng với props, event và response đã mock.
- **Integration test:** các thành phần frontend, client API và backend phối hợp đúng; có thể xác minh dữ liệu qua API hoặc database kiểm thử.
- **End-to-end test:** người dùng hoàn thành luồng từ giao diện tới backend trong môi trường gần thực tế.

Mỗi lớp trả lời một câu hỏi khác nhau. Không nên dùng mock ở mọi lớp rồi kết luận tính nhất quán dữ liệu đã được chứng minh.

### Optimistic UI

Một số ứng dụng cập nhật giao diện ngay trước khi server xác nhận để tạo cảm giác nhanh. Ví dụ người dùng đánh dấu một task hoàn thành, giao diện chuyển sang trạng thái done ngay lập tức trong khi request đang gửi.

Optimistic update cần quy tắc rõ:

- Khi nào cập nhật UI tạm thời?
- Nếu server xác nhận, dữ liệu tạm thời được thay bằng kết quả nào?
- Nếu server từ chối, có rollback về state trước không?
- Nếu nhiều thao tác xảy ra nhanh, rollback có làm mất thao tác mới hơn không?
- Có hiển thị trạng thái đang đồng bộ để người dùng hiểu không?

Test nên bao phủ cả thành công và thất bại. Trong trường hợp thất bại, cần kiểm tra state cuối cùng và thông báo, không chỉ kiểm tra rằng toast lỗi đã xuất hiện.

## 6. Tính nhất quán giữa danh sách, bộ lọc, phân trang và tổng hợp

### Danh sách và số lượng

Nếu màn hình hiển thị “25 kết quả” nhưng chỉ có 20 hàng do page size, cần phân biệt tổng số bản ghi phù hợp với filter và số hàng đang hiển thị trên trang. Nhãn và API response cần có ngữ nghĩa rõ.

Ví dụ API trả:

~~~json
{
  "items": [
    { "id": "o1", "code": "DH-001" },
    { "id": "o2", "code": "DH-002" }
  ],
  "page": 0,
  "pageSize": 2,
  "totalItems": 5,
  "totalPages": 3
}
~~~

UI trang đầu nên hiển thị hai hàng, tổng cộng năm kết quả và điều khiển sang trang tiếp theo. Không nên tính tổng số kết quả bằng độ dài mảng items của trang hiện tại.

### Bộ lọc và dữ liệu đang hiển thị

Khi người dùng chọn trạng thái PAID, cả request và nhãn bộ lọc cần dùng cùng giá trị. Nếu nhãn giao diện nói “Đã thanh toán” nhưng query param vẫn là PENDING, dữ liệu trả về không khớp với lựa chọn.

Test nên kiểm tra:

- Lựa chọn filter hiển thị đúng.
- Request gửi đúng tham số.
- Danh sách chỉ chứa phần tử thỏa filter.
- Tổng số kết quả và phân trang tương ứng.
- Xóa filter đưa màn hình về đúng tập dữ liệu mặc định.

### Sắp xếp và thứ tự hiển thị

Nếu người dùng chọn sắp xếp theo ngày mới nhất, test cần xác nhận thứ tự hàng theo dữ liệu thực. Với nhiều hàng có cùng timestamp, backend nên có tie-breaker ổn định như ID để phân trang không nhảy vị trí.

Không nên chỉ kiểm tra dropdown đang chọn “Mới nhất”; cần kiểm tra danh sách thực sự được sắp xếp theo hợp đồng.

### Tổng hợp và định dạng

Với dashboard, các con số như tổng doanh thu, số đơn, tỷ lệ chuyển đổi cần cùng phạm vi thời gian, filter và timezone. Một widget có thể cập nhật dữ liệu mới nhưng widget khác giữ cache cũ, tạo dashboard tự mâu thuẫn.

Test nên xác định:

- Cùng một filter/version có được dùng cho các widget liên quan không?
- Số tổng có bằng tổng các nhóm con khi định nghĩa yêu cầu như vậy không?
- Làm tròn và định dạng tiền/tỷ lệ có nhất quán không?
- Dữ liệu chưa có được biểu diễn là 0, rỗng hay N/A?
- Timestamp được chuyển sang timezone nào?

## 7. Race condition và response cũ ghi đè dữ liệu mới

### Tìm kiếm theo thời gian thực

Giả sử người dùng gõ nhanh:

1. Gửi request tìm “ca”.
2. Gửi request tìm “cat”.
3. Response “cat” về trước.
4. Response “ca” về sau.

Nếu ứng dụng áp dụng mọi response theo thứ tự hoàn tất, kết quả cũ “ca” có thể ghi đè kết quả mới “cat”. Giao diện hiển thị không còn khớp với input hiện tại.

### Dùng request identity hoặc hủy request cũ

Một cách là gắn sequence number:

~~~js
let latestRequestId = 0;

async function search(query) {
  const requestId = ++latestRequestId;
  setState({ status: "loading", query });

  const result = await searchApi(query);

  if (requestId !== latestRequestId) {
    return;
  }

  setState({ status: "success", query, result });
}
~~~

Một cách khác là dùng AbortController để hủy request trước khi gửi request mới. Dù chọn cách nào, vẫn nên bảo vệ state khỏi response lỗi thời vì không phải mọi transport hoặc server đều dừng công việc ngay khi client hủy.

Test có thể điều khiển thứ tự response:

~~~js
const first = deferred();
const second = deferred();
searchApi
  .mockReturnValueOnce(first.promise)
  .mockReturnValueOnce(second.promise);

fireEvent.change(searchInput, { target: { value: "ca" } });
fireEvent.change(searchInput, { target: { value: "cat" } });
await waitFor(() => expect(searchApi).toHaveBeenCalledTimes(2));

await act(async () => {
  second.resolve([{ id: "2", name: "Cat" }]);
  await second.promise;
});
expect(await screen.findByText("Cat")).toBeInTheDocument();

await act(async () => {
  first.resolve([{ id: "1", name: "Car" }]);
  await first.promise;
});
expect(screen.queryByText("Car")).not.toBeInTheDocument();
expect(screen.getByText("Cat")).toBeInTheDocument();
~~~

Test này xác minh response cũ không ghi đè state mới. Hàm deferred là helper tạo Promise có thể resolve thủ công trong test.

### Cache và invalidation

Các thư viện query/cache có thể lưu response theo query key. Nếu key thiếu filter, tenant hoặc version cần thiết, một màn hình có thể nhận dữ liệu của truy vấn khác. Nếu mutation thành công nhưng cache không được invalidated, giao diện có thể hiển thị dữ liệu cũ.

Kiểm thử cần xác nhận:

- Query key chứa các tham số ảnh hưởng đến kết quả.
- Mutation cập nhật hoặc invalidate đúng cache.
- Chuyển tài khoản/tenant không hiển thị dữ liệu của phạm vi trước.
- Refetch không làm mất thay đổi mới hơn.

## 8. Kiểm tra form và dữ liệu nhập

### Giá trị input phải phản ánh state

Với controlled input, giá trị hiển thị được điều khiển bởi state. Khi người dùng nhập, event cập nhật state; render tiếp theo phản ánh giá trị mới.

Ví dụ:

~~~jsx
function QuantityInput({ value, onChange }) {
  return (
    <label>
      Số lượng
      <input
        type="number"
        min="1"
        value={value}
        onChange={event => onChange(Number(event.target.value))}
      />
    </label>
  );
}
~~~

Test nên kiểm tra cả chiều nhập và chiều hiển thị:

- Nhập số mới thì input có giá trị mới.
- State/summary bên ngoài được cập nhật.
- Giá trị ngoài miền bị chặn hoặc báo lỗi theo hợp đồng.
- Reset form đưa cả input và summary về cùng trạng thái.

### Validation phía client và server

Validation client giúp phản hồi nhanh nhưng không thay thế validation server. Server có thể từ chối vì dữ liệu đã thay đổi, quyền không đủ hoặc quy tắc nghiệp vụ không thỏa.

Test cần bao phủ:

- Required field và định dạng.
- Giá trị biên, số âm, độ dài tối đa.
- Lỗi server gắn đúng trường hoặc hiển thị thông báo chung.
- Dữ liệu đã sửa sau lỗi có thể submit lại.
- Nút submit không bị khóa vĩnh viễn sau lỗi.

Không nên chỉ kiểm tra màu đỏ của input; cần có thông báo có thể truy cập và liên kết với trường tương ứng bằng aria-describedby hoặc cơ chế tương đương.

### Chuẩn hóa dữ liệu và giá trị hiển thị

Ngày tháng, tiền tệ, số thập phân và văn bản có thể được chuẩn hóa khi nhập hoặc khi gửi server. Ví dụ người dùng nhập 1.000,50 trong locale Việt Nam; ứng dụng cần hiểu đúng dấu phân cách, tránh biến thành 1 hoặc 100050.

Test nên phân biệt:

- Giá trị người dùng nhập.
- Giá trị chuẩn hóa trong state.
- Giá trị payload gửi API.
- Giá trị server lưu.
- Giá trị được format khi hiển thị.

Không so sánh chuỗi đã format với dữ liệu số thô nếu không có bước chuyển đổi rõ ràng.

## 9. Kiểm thử khả năng truy cập và nội dung hiển thị

Tính nhất quán không chỉ là con số. Người dùng cần hiểu đúng nội dung và trạng thái:

- Nút có accessible name phù hợp với hành động.
- Loading được thông báo qua vùng status/live region khi cần.
- Lỗi quan trọng được thông báo bằng alert hoặc liên kết đúng với trường.
- Bảng có header và dữ liệu đúng cột.
- Dialog có tên, focus được quản lý và đóng theo hành vi đã thiết kế.
- Disabled và read-only được dùng đúng ngữ nghĩa.
- Nội dung hiển thị không bị cắt làm mất thông tin quan trọng ở viewport hỗ trợ.

Test DOM có thể kiểm tra role, label và trạng thái disabled. Kiểm thử accessibility tự động như axe có thể phát hiện một số lỗi cấu trúc; kiểm tra thủ công vẫn cần thiết cho keyboard navigation, focus order, screen reader và nội dung thông báo.

## 10. Các lớp kiểm thử giao diện

Không có một loại test duy nhất đủ cho mọi vấn đề. Nên phân chia theo phạm vi và tốc độ phản hồi.

| Loại test | Phạm vi | Điều nên kiểm tra |
|---|---|---|
| Unit test | Hàm tính toán, selector, reducer, formatter | Quy tắc dữ liệu và giá trị dẫn xuất |
| Component test | Một component với props/state/event | DOM, trạng thái, tương tác và accessibility |
| Integration test | Nhiều component, router, store, query cache, API client | Luồng dữ liệu qua các ranh giới |
| End-to-end test | Trình duyệt và backend kiểm thử | Luồng người dùng và persistence thực tế |
| Visual regression | Ảnh chụp ở viewport/theme xác định | Layout, spacing, typography, responsive |
| Contract test | Hợp đồng frontend/backend | Schema, kiểu, trạng thái và ý nghĩa response |

### Unit test cho logic dẫn xuất

Các phép tính như tổng tiền, số lượng, quyền hiển thị hoặc trạng thái button nên tách thành hàm thuần khi có thể. Test hàm nhanh và dễ tạo nhiều trường hợp biên.

~~~js
function canSubmit(form) {
  return form.name.trim().length > 0
    && form.quantity >= 1
    && !form.saving;
}

test("không cho submit khi tên rỗng", () => {
  expect(canSubmit({
    name: "   ",
    quantity: 1,
    saving: false
  })).toBe(false);
});
~~~

Unit test không chứng minh nút trên giao diện thực sự bị disable. Component test cần xác nhận kết quả logic được ánh xạ đúng thành thuộc tính disabled.

### Component test với DOM thực tế

React Testing Library khuyến khích kiểm tra qua DOM giống cách người dùng tương tác. Vue Testing Library, Angular Testing Library và các công cụ tương tự có mục tiêu tương đương.

Test nên dùng môi trường DOM mô phỏng như jsdom hoặc happy-dom cho các hành vi phù hợp. Những hành vi phụ thuộc layout, kích thước thật, CSS hoặc browser API cần chạy trên trình duyệt thực.

### End-to-end test

Playwright hoặc Cypress có thể mở ứng dụng trong browser, tương tác qua role/text và quan sát request. Dùng test data cô lập, tài khoản riêng và reset database giữa các test để tránh phụ thuộc thứ tự chạy.

E2E nên tập trung vào các luồng có giá trị cao: đăng nhập, tạo/sửa/xóa bản ghi, lọc/phân trang, thanh toán giả lập, phân quyền và xử lý lỗi quan trọng. Không cần lặp mọi tổ hợp nhỏ đã được component test bao phủ.

## 11. Visual regression và snapshot

### Visual regression phát hiện điều gì?

Visual regression so sánh ảnh chụp giao diện với baseline ở cùng viewport, browser, font, theme và dữ liệu. Nó hữu ích để phát hiện:

- Nội dung tràn hoặc bị cắt.
- Layout lệch sau thay đổi CSS.
- Màu sắc hoặc typography ngoài ý muốn.
- Component biến mất hoặc chồng lấn.
- Responsive breakpoint bị sai.

Ảnh chụp chỉ có ý nghĩa khi môi trường được kiểm soát. Font chưa tải, animation, timestamp, dữ liệu ngẫu nhiên hoặc nội dung quảng cáo có thể tạo khác biệt không liên quan.

### Snapshot DOM không thay thế assertion ngữ nghĩa

Snapshot lớn có thể thay đổi vì wrapper, class hoặc thứ tự thuộc tính, khiến review nhiễu. Một snapshot được cập nhật chỉ vì test thất bại không chứng minh thay đổi là đúng.

Ưu tiên assertion có ý nghĩa:

- Có đúng tên và giá trị?
- Nút có disabled đúng điều kiện?
- Bảng có đúng số hàng?
- Thông báo lỗi xuất hiện đúng lúc?
- Người dùng có thể thao tác bằng keyboard?

Snapshot/visual diff là lớp bổ sung cho những thuộc tính khó diễn đạt bằng assertion thông thường.

## 12. Kiểm thử SSR, hydration và render phía client

Một ứng dụng có thể render HTML ở server rồi hydrate ở client. Trong trường hợp này, cần kiểm tra:

- HTML ban đầu có nội dung đúng cho dữ liệu server gửi.
- Client hydrate không tạo mismatch giữa markup server và render client.
- Giá trị phụ thuộc browser (local storage, viewport, timezone) không làm nội dung ban đầu khác nhau ngoài dự kiến.
- Loading state sau hydration không làm nhấp nháy hoặc mất nội dung.
- Event handler được gắn và hoạt động sau hydration.

Không nên đọc window, localStorage hoặc kích thước viewport trong render server nếu không có abstraction tương thích. Nếu nội dung phải phụ thuộc môi trường client, hãy xác định thời điểm cập nhật và test chuyển trạng thái đó.

## 13. Dữ liệu giả lập, fixture và test isolation

### Fixture phải thể hiện tình huống thật

Một fixture tốt chứa dữ liệu đủ để kiểm tra quy tắc: nhiều trạng thái, giá trị biên, phần tử trùng, ngày giờ khác nhau hoặc quyền khác nhau. Tránh fixture quá đơn giản khiến bug về phân trang, sort hoặc tổng hợp không xuất hiện.

Dùng factory tạo dữ liệu có mặc định hợp lý và cho phép override trường cần thiết. Mỗi test nên tạo dữ liệu riêng hoặc reset state/cache để không phụ thuộc test chạy trước.

### Tránh thời gian và dữ liệu ngẫu nhiên không kiểm soát

Nếu UI hiển thị “hôm nay”, “còn 2 ngày” hoặc dữ liệu theo timezone, test nên cố định clock và timezone. Nếu ID ngẫu nhiên, seed hoặc mock generator để kết quả có thể lặp lại.

### Test tenant và quyền truy cập

Với ứng dụng nhiều tenant, test phải xác nhận đổi tenant làm đổi query key, dữ liệu hiển thị và quyền. Không chỉ kiểm tra menu bị ẩn; backend vẫn phải kiểm tra quyền. Một test integration cần xác nhận người dùng không thể truy cập dữ liệu tenant khác qua API.

## 14. Property-based và invariant testing

Ngoài ví dụ cố định, có thể kiểm tra các tính chất luôn phải đúng với mọi dữ liệu hợp lệ.

Ví dụ:

- Tổng số lượng bằng tổng quantity của các hàng đang hiển thị.
- Tổng tiền bằng tổng quantity nhân đơn giá sau quy tắc giảm giá.
- Số hàng của một trang không vượt page size.
- Không hiển thị hàng thuộc filter đã loại trừ.
- Mọi item ID trong view là duy nhất.
- Khi xóa một item, tổng số lượng không tăng.
- Khi đổi thứ tự sort, tập item không đổi nếu không có filter mới.

Property-based testing sinh nhiều dữ liệu ngẫu nhiên có cấu trúc và kiểm tra invariant. Với giao diện, có thể kiểm tra hàm selector/formatter hoặc component ở phạm vi nhỏ; không nhất thiết sinh toàn bộ browser workflow.

### Ví dụ invariant cho giỏ hàng

~~~js
function totalQuantity(items) {
  return items.reduce((sum, item) => sum + item.quantity, 0);
}

function totalPrice(items) {
  return items.reduce(
    (sum, item) => sum + item.quantity * item.unitPrice,
    0
  );
}

test("tổng tiền không âm khi mọi giá và số lượng hợp lệ", () => {
  const items = [
    { quantity: 2, unitPrice: 100 },
    { quantity: 1, unitPrice: 50 }
  ];

  expect(totalQuantity(items)).toBe(3);
  expect(totalPrice(items)).toBe(250);
  expect(totalPrice(items)).toBeGreaterThanOrEqual(0);
});
~~~

Đây là ví dụ nhỏ; property-based test thực sự sẽ sinh nhiều danh sách và kiểm tra tính chất trên nhiều trường hợp, bao gồm danh sách rỗng và giá trị biên.

## 15. Ma trận kiểm thử theo dữ liệu và trạng thái hiển thị

Để tránh bỏ sót, có thể lập ma trận kết hợp các trục:

| Trục | Trường hợp cần có |
|---|---|
| Số lượng dữ liệu | 0, 1, đúng page size, vượt page size, rất lớn |
| Chất lượng dữ liệu | Đầy đủ, thiếu trường tùy chọn, giá trị biên, trùng ID |
| Trạng thái request | Idle, loading, success, empty, error, retry |
| Tính nhất quán | Dữ liệu mới, stale cache, response cũ, update đang chờ |
| Quyền | Có quyền, chỉ đọc, không có quyền, đổi tenant |
| Viewport | Mobile, tablet, desktop |
| Locale | Ngôn ngữ, timezone, định dạng số/tiền |
| Tương tác | Nhập, chọn, submit, cancel, refresh, back/forward |

Không nhất thiết chạy tích Descartes của mọi tổ hợp. Chọn các trường hợp rủi ro cao và pairwise coverage để giảm số test nhưng vẫn phát hiện tương tác quan trọng.

## 16. Quy trình điều tra khi giao diện không khớp dữ liệu

Khi phát hiện màn hình hiển thị sai, hãy truy vết từ nguồn dữ liệu tới view:

1. Xác nhận response API có dữ liệu và version đúng.
2. Kiểm tra dữ liệu đã được parse/normalize đúng kiểu chưa.
3. Kiểm tra query cache hoặc store có nhận response mới không.
4. Kiểm tra selector/computed value có dùng đúng nguồn state không.
5. Kiểm tra component có nhận props mới và render nhánh đúng không.
6. Kiểm tra DOM cuối cùng, format, timezone và accessibility label.
7. Nếu nhiều instance/service liên quan, kiểm tra cache hoặc replica có trả phiên bản khác nhau không.

Ghi lại request ID, entity ID, data version và UI state khi cần. Không log dữ liệu nhạy cảm hoặc thông tin cá nhân vượt mức cần thiết để chẩn đoán.

### Phân biệt lỗi nguồn và lỗi hiển thị

Nếu API đã trả đúng nhưng UI sai, tập trung vào mapping, state update, stale response, selector và render. Nếu API đã sai, cần kiểm tra backend, cache, filter, quyền và consistency model. Nếu API trả đúng theo eventual consistency nhưng chưa phải giá trị mới nhất, UI cần thể hiện trạng thái đồng bộ hoặc thời điểm dữ liệu được cập nhật.

## 17. Checklist trước khi hoàn tất một giao diện dữ liệu

- Nguồn sự thật của từng giá trị đã rõ.
- Giá trị dẫn xuất không bị lưu trùng nếu không cần thiết.
- Loading, empty, success và error state được mô tả đầy đủ.
- Danh sách, tổng số, filter, sort và pagination dùng cùng điều kiện.
- Mutation thành công làm cập nhật hoặc invalidate cache đúng.
- Response cũ không ghi đè dữ liệu mới.
- Optimistic update có rollback khi server từ chối.
- Form hiển thị đúng giá trị, validation và lỗi server.
- Các thao tác quan trọng có accessible name và keyboard behavior.
- Test component bao phủ hành vi người dùng và state transition.
- Integration/E2E xác minh các luồng persistence quan trọng.
- Visual regression được dùng cho layout nhạy cảm, với môi trường ổn định.
- Test data được cô lập, clock/timezone và randomness được kiểm soát.
- Telemetry có thể liên kết request, data version và trạng thái giao diện khi điều tra.

## 18. Những hiểu lầm thường gặp

**“Component render đúng một lần là giao diện đúng.”** Không đúng. Giao diện còn phải phản ánh các state transition, response bất đồng bộ và thao tác người dùng.

**“Nếu text xuất hiện thì dữ liệu đã lưu.”** Không đúng. Text có thể đến từ optimistic state hoặc mock response. Cần kiểm tra persistence ở integration/E2E khi đó là yêu cầu.

**“Snapshot test chứng minh UI đúng.”** Không đúng. Snapshot chỉ ghi lại một biểu diễn tại một thời điểm; nó không xác minh ý nghĩa dữ liệu, accessibility hay hành vi.

**“Test số lần render là cách tốt nhất kiểm tra React.”** Không đúng. Render count là chi tiết triển khai dễ đổi; kiểm tra DOM và hành vi ổn định hơn.

**“API trả về mới thì mọi component đều tự cập nhật.”** Không nhất thiết. Cache key, state copy, memoization hoặc component giữ dữ liệu cũ có thể làm view không đổi.

**“Optimistic update không cần test lỗi.”** Không đúng. Khi server từ chối, giao diện phải rollback hoặc thể hiện trạng thái chưa đồng bộ theo hợp đồng.

**“Ẩn nút là đủ để bảo vệ dữ liệu.”** Không đúng. Quyền phải được kiểm tra ở server; UI chỉ phản ánh quyền và cải thiện trải nghiệm.

**“Visual test thay thế component test.”** Không đúng. Ảnh có thể bắt lỗi layout nhưng khó xác minh logic filter, dữ liệu lưu, focus và các trạng thái tương tác.

## 19. Tự kiểm tra mức độ hiểu

1. Vì sao nên xem view là hàm của state, props và environment?
2. Khi nào một giá trị nên được tính dẫn xuất thay vì lưu thành state riêng?
3. Làm sao phân biệt component test chứng minh UI phản ứng với response và integration test chứng minh dữ liệu đã persist?
4. Vì sao cần test loading, empty, error và success riêng?
5. Làm thế nào để response tìm kiếm cũ không ghi đè kết quả mới?
6. Khi API phân trang trả hai hàng nhưng totalItems là năm, giao diện nên hiển thị những thông tin nào?
7. Optimistic update cần xử lý ra sao khi server từ chối?
8. Vì sao test nên truy vấn nút theo role và accessible name?
9. Visual regression và DOM assertion bổ sung cho nhau như thế nào?
10. Những invariant nào có thể dùng để kiểm tra tính nhất quán giữa dữ liệu và hiển thị?

Kiểm tra giao diện khai báo không dừng ở việc xác nhận DOM có một vài phần tử. Hãy kiểm tra rằng mỗi state tạo ra đúng view, mỗi thao tác tạo ra chuyển trạng thái hợp lệ, dữ liệu dẫn xuất khớp nguồn sự thật và các response bất đồng bộ không làm giao diện lùi về phiên bản cũ. Kết hợp component test, integration test, E2E và visual regression theo đúng câu hỏi cần trả lời để có bằng chứng cả về hành vi người dùng lẫn tính nhất quán dữ liệu.
