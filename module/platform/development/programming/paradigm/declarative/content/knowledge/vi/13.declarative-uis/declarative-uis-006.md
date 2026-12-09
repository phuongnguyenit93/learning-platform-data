# Thuộc tính dẫn xuất và tránh lưu nhiều bản của cùng một sự thật

Giao diện khai báo mô tả những gì người dùng cần nhìn thấy ở trạng thái hiện tại. Từ dữ liệu nguồn, trạng thái tương tác và các quy tắc hiển thị, ứng dụng tính ra những thuộc tính cần thiết rồi dựng giao diện tương ứng. Một thuộc tính có thể được suy ra từ các giá trị khác thay vì phải lưu riêng.

Ví dụ, giỏ hàng có danh sách sản phẩm và số lượng. Tổng tiền trước giảm giá được tính bằng tổng của giá nhân số lượng. Nếu ứng dụng đồng thời lưu danh sách sản phẩm, số lượng, đơn giá và một biến subtotal riêng, mỗi lần một giá trị thay đổi đều phải cập nhật subtotal. Chỉ cần một đường cập nhật quên làm việc đó, giao diện sẽ hiển thị hai con số mâu thuẫn cho cùng một giỏ hàng.

Nguyên tắc quan trọng là **lưu dữ liệu độc lập làm nguồn sự thật, còn những giá trị có thể tính lại thì nên được dẫn xuất từ nguồn đó**. Cách tổ chức này giảm trạng thái trùng lặp, làm rõ quan hệ dữ liệu và giúp giao diện luôn phản ánh đúng đầu vào hiện tại.

Tuy nhiên, không phải mọi giá trị được tính toán đều phải tính lại ở mọi nơi. Có trường hợp cần cache, snapshot hoặc lưu kết quả vì hiệu năng, lịch sử, audit hoặc yêu cầu nghiệp vụ. Khi đó, cần xác định rõ đâu là dữ liệu có thẩm quyền, đâu là bản sao phục vụ đọc và cách giữ chúng nhất quán.

## 1. Thuộc tính dẫn xuất là gì?

Một thuộc tính dẫn xuất (derived property) là giá trị được tính từ những dữ liệu hoặc trạng thái khác theo một quy tắc xác định.

Ví dụ:

- Tổng số sản phẩm trong giỏ hàng được tính từ số lượng từng dòng.
- Giá trị đơn hàng được tính từ giá, số lượng, thuế và chiết khấu.
- Nút Lưu được bật khi biểu mẫu có thay đổi hợp lệ.
- Danh sách hiển thị được lọc từ danh sách nguồn và từ khóa tìm kiếm.
- Nhãn trạng thái được suy ra từ các trường dữ liệu và tiến trình hiện tại.
- Số mục được chọn được tính từ tập ID đang chọn.
- Nút Tiếp tục được bật khi các điều kiện của bước hiện tại đều đạt.

Có thể mô tả bằng hàm:

\[
y = f(x_1, x_2, \ldots, x_n)
\]

Trong đó, các x là dữ liệu nguồn và y là thuộc tính dẫn xuất. Nếu các đầu vào không đổi và hàm f có ngữ nghĩa xác định, y có thể được tính lại khi cần.

Ví dụ:

~~~ts
type CartLine = {
  productId: string;
  unitPrice: number;
  quantity: number;
};

function calculateSubtotal(lines: CartLine[]): number {
  return lines.reduce(
    (sum, line) => sum + line.unitPrice * line.quantity,
    0
  );
}
~~~

subtotal không cần là một biến trạng thái riêng nếu nó chỉ được dùng để hiển thị từ lines hiện tại.

### 1.1. Trạng thái nguồn và trạng thái dẫn xuất

Cần phân biệt hai loại:

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| Trạng thái nguồn | Giá trị được tạo hoặc thay đổi độc lập | Danh sách dòng hàng, số lượng, lựa chọn của người dùng |
| Thuộc tính dẫn xuất | Giá trị tính từ trạng thái nguồn | Subtotal, tổng số món, nút có thể thanh toán |
| Trạng thái tương tác độc lập | Ý định hoặc tiến trình người dùng chưa thể suy ra từ dữ liệu khác | Menu đang mở, tab đang chọn, bản nháp chưa lưu |
| Trạng thái đồng bộ bên ngoài | Kết quả hoặc tiến trình của hệ thống khác | Request đang tải, server xác nhận thanh toán |

Không nên nhầm trạng thái tương tác với thuộc tính dẫn xuất. Việc một menu đang mở thường là một sự kiện tương tác độc lập, không thể tính từ danh sách sản phẩm. Ngược lại, số dòng hàng đang hiển thị có thể tính từ danh sách sau lọc.

### 1.2. Một giá trị có thể được dẫn xuất dù có vẻ giống dữ liệu

Ví dụ, một màn hình có:

~~~text
items = [ ... ]
itemCount = 4
~~~

Nếu itemCount luôn bằng số phần tử của items, thì itemCount là dữ liệu trùng lặp. Khi xóa hoặc thêm phần tử, cả hai phải được cập nhật đồng thời.

Nếu itemCount là tổng số lượng trong kho do hệ thống khác cung cấp, nó có thể là dữ liệu nguồn độc lập. Cùng một tên gọi có thể mang ý nghĩa khác nhau tùy hợp đồng dữ liệu.

Câu hỏi cần đặt ra không phải “giá trị này có phải một con số không?”, mà là “giá trị này có thể được tính duy nhất từ những nguồn nào, và có cần tồn tại độc lập hay không?”.

## 2. Single source of truth: một nơi có thẩm quyền cho mỗi sự thật

Single source of truth là nguyên tắc tổ chức trong đó mỗi sự thật nghiệp vụ có một nguồn có thẩm quyền rõ ràng. Nhiều thành phần có thể đọc hoặc giữ bản sao của dữ liệu, nhưng cần biết bản nào quyết định giá trị đúng khi có xung đột.

Ví dụ, một ứng dụng bán hàng có thể xác định:

- Server là nguồn có thẩm quyền về giá niêm yết.
- Giỏ hàng phía client là nguồn có thẩm quyền cho lựa chọn chưa gửi của người dùng trong phiên hiện tại.
- Server là nguồn có thẩm quyền về giá cuối cùng và trạng thái thanh toán.
- Giao diện dẫn xuất subtotal tạm tính từ giỏ hàng đang chỉnh sửa.
- Màn hình lịch sử dùng snapshot giá tại thời điểm đơn hàng được xác nhận.

Single source of truth không có nghĩa toàn bộ ứng dụng chỉ được có một object hoặc một database. Nó có nghĩa từng sự thật có chủ sở hữu và quy tắc đồng bộ rõ ràng.

### 2.1. Vấn đề khi có hai bản trạng thái cùng được xem là nguồn

Giả sử component lưu cả items và itemCount:

~~~tsx
const [items, setItems] = useState<CartLine[]>([]);
const [itemCount, setItemCount] = useState(0);
~~~

Khi thêm sản phẩm, code phải cập nhật hai state:

~~~tsx
function addItem(line: CartLine) {
  setItems(current => [...current, line]);
  setItemCount(current => current + line.quantity);
}
~~~

Khi xóa sản phẩm, đổi số lượng, tải lại giỏ hàng hoặc khôi phục bản nháp, mọi đường cập nhật đều phải nhớ điều chỉnh itemCount. Một đường bị bỏ sót sẽ tạo trạng thái không nhất quán.

Nếu itemCount chỉ là tổng số lượng:

~~~tsx
const itemCount = items.reduce(
  (sum, line) => sum + line.quantity,
  0
);
~~~

thì không còn đường cập nhật thứ hai cần đồng bộ. Giao diện luôn tính itemCount từ items hiện tại.

### 2.2. Sự thật nghiệp vụ và cách trình bày là hai lớp

Một giá trị có thể có nhiều cách trình bày mà không phải nhiều sự thật.

Ví dụ, trạng thái đơn hàng nội bộ là **SHIPPED**. Giao diện có thể hiển thị:

- Nhãn tiếng Việt: Đang giao.
- Màu xanh dương.
- Icon xe giao hàng.
- Mô tả hỗ trợ người dùng: Đơn hàng đã rời kho.

Các giá trị nhãn, màu và icon có thể được dẫn xuất từ status bằng một bảng ánh xạ. Không cần lưu riêng statusText, statusColor và statusIcon nếu chúng hoàn toàn phụ thuộc vào status và locale.

~~~ts
const statusPresentation = {
  PENDING: { label: "Chờ xử lý", color: "gray" },
  PAID: { label: "Đã thanh toán", color: "green" },
  SHIPPED: { label: "Đang giao", color: "blue" },
  CANCELLED: { label: "Đã hủy", color: "red" }
} as const;

const presentation = statusPresentation[order.status];
~~~

Nếu người dùng có thể tùy chỉnh màu theo theme, màu có thể còn phụ thuộc theme hiện tại. Khi đó, hàm dẫn xuất nhận cả status và theme.

## 3. Ví dụ: giỏ hàng với trạng thái tối thiểu

Xét một giỏ hàng có các dòng sản phẩm. Mỗi dòng lưu ID sản phẩm, giá tại thời điểm thêm vào giỏ và số lượng.

~~~ts
type CartLine = {
  productId: string;
  name: string;
  unitPrice: number;
  quantity: number;
};

type CartState = {
  lines: CartLine[];
  couponCode: string;
};
~~~

Từ state này có thể tính:

~~~ts
const itemCount = lines.reduce(
  (sum, line) => sum + line.quantity,
  0
);

const subtotal = lines.reduce(
  (sum, line) => sum + line.unitPrice * line.quantity,
  0
);

const hasItems = lines.length > 0;
const canCheckout = hasItems && lines.every(
  line => line.quantity > 0
);
~~~

Nếu giảm giá được tính từ mã coupon, có thể dẫn xuất số tiền giảm khi có đủ dữ liệu và quy tắc:

~~~ts
const discount = calculateDiscount(subtotal, coupon);
const total = Math.max(0, subtotal - discount);
~~~

Giao diện chỉ cần đọc các giá trị đã dẫn xuất:

~~~tsx
function CartSummary({ lines, coupon }: Props) {
  const subtotal = calculateSubtotal(lines);
  const discount = calculateDiscount(subtotal, coupon);
  const total = Math.max(0, subtotal - discount);

  return (
    <section>
      <p>Tạm tính: {formatMoney(subtotal)}</p>
      <p>Giảm giá: {formatMoney(discount)}</p>
      <strong>Tổng: {formatMoney(total)}</strong>
      <button disabled={lines.length === 0}>
        Thanh toán
      </button>
    </section>
  );
}
~~~

Khi số lượng thay đổi, component render lại với lines mới và tính lại subtotal. Không cần một effect để đồng bộ subtotal sau khi lines đổi.

### 3.1. Không lưu total nếu total chỉ là kết quả tính

Mẫu dễ tạo lỗi:

~~~tsx
const [lines, setLines] = useState<CartLine[]>([]);
const [subtotal, setSubtotal] = useState(0);

function changeQuantity(productId: string, quantity: number) {
  setLines(current =>
    current.map(line =>
      line.productId === productId
        ? { ...line, quantity }
        : line
    )
  );

  setSubtotal(/* tính từ một phiên bản lines */);
}
~~~

Vấn đề là setLines không làm biến lines trong closure hiện tại thay đổi ngay lập tức. Nếu tính subtotal từ biến cũ, subtotal có thể phản ánh state trước khi cập nhật. Dù dùng updater function đúng cách, vẫn phải lặp lại logic tính toán ở mọi đường cập nhật.

Cách đơn giản hơn:

~~~tsx
const [lines, setLines] = useState<CartLine[]>([]);
const subtotal = calculateSubtotal(lines);
~~~

Giá trị hiển thị luôn được tính từ state hiện tại trong lần render.

### 3.2. Giá hiển thị và giá phải thanh toán có thể khác nhau

Client có thể tính subtotal tạm thời để phản hồi nhanh. Nhưng server cần tính lại giá cuối cùng dựa trên giá có thẩm quyền, thuế, phí vận chuyển, tồn kho và chính sách khuyến mãi tại thời điểm xác nhận.

Do đó, cần phân biệt:

- Client subtotal: giá trị tạm tính để hiển thị.
- Server quote: báo giá được server xác nhận theo điều kiện hiện tại.
- Order total: snapshot tổng tiền được chốt khi đơn hàng được tạo.

Không nên coi phép tính trên trình duyệt là nguồn có thẩm quyền cho thanh toán. Thuộc tính dẫn xuất ở giao diện hỗ trợ trải nghiệm, còn quy tắc nghiệp vụ quan trọng cần được kiểm tra ở phía server.

## 4. Ví dụ: danh sách lọc và sắp xếp

Một màn hình quản lý có danh sách tất cả công việc và bộ lọc theo trạng thái, từ khóa và người phụ trách.

Nguồn state độc lập:

~~~ts
type Task = {
  id: string;
  title: string;
  status: "OPEN" | "IN_PROGRESS" | "DONE";
  ownerId: string;
};

type TaskViewState = {
  tasks: Task[];
  query: string;
  statusFilter: string;
  sortBy: "title" | "status";
};
~~~

Danh sách đang hiển thị được dẫn xuất:

~~~ts
const visibleTasks = tasks
  .filter(task =>
    task.title.toLowerCase().includes(query.toLowerCase())
  )
  .filter(task =>
    statusFilter === "ALL" || task.status === statusFilter
  )
  .toSorted((a, b) =>
    a[sortBy].localeCompare(b[sortBy])
  );
~~~

Nếu lưu cả tasks và visibleTasks trong state, mỗi lần tasks, query, statusFilter hoặc sortBy thay đổi đều phải đồng bộ danh sách hiển thị. Nếu quên một dependency, màn hình có thể giữ kết quả cũ.

Cách dẫn xuất giúp thể hiện quan hệ:

\[
visibleTasks = sort(filter(tasks, query, statusFilter), sortBy)
\]

Thay đổi bất kỳ đầu vào nào sẽ tạo kết quả hiển thị mới theo cùng quy tắc.

### 4.1. Tập chọn và số lượng được chọn

Nếu giao diện cho phép chọn nhiều dòng, state độc lập có thể là tập ID:

~~~ts
const [selectedIds, setSelectedIds] = useState<Set<string>>(
  () => new Set()
);
~~~

Các thuộc tính có thể dẫn xuất:

~~~ts
const selectedCount = selectedIds.size;

const selectedTasks = tasks.filter(task =>
  selectedIds.has(task.id)
);

const allVisibleSelected =
  visibleTasks.length > 0 &&
  visibleTasks.every(task => selectedIds.has(task.id));
~~~

Không cần lưu cả selectedIds, selectedCount, selectedTasks và allVisibleSelected như bốn nguồn state. Chúng là các cách nhìn khác nhau của một tập ID và dữ liệu tasks.

Lưu ý selectedIds có thể chứa ID không còn nằm trong tasks sau khi dữ liệu được tải lại hoặc xóa. Cần quyết định chính sách: giữ lựa chọn để hỗ trợ phân trang, hay loại bỏ ID không còn hợp lệ. Chính sách này thuộc mô hình tương tác, còn selectedTasks vẫn nên được tính từ nguồn hiện có.

## 5. Chọn state tối thiểu trước khi viết giao diện

Khi thiết kế một component, hãy liệt kê những giá trị thực sự cần được ghi nhớ qua các lần render. Những giá trị có thể tính lại từ state hoặc props hiện tại thường không cần lưu.

Một bảng phân loại giúp quyết định:

| Giá trị | Nên là state độc lập? | Lý do |
|---|---|---|
| Danh sách bản ghi nhận từ server | Có, hoặc thuộc server-state cache | Là dữ liệu đầu vào độc lập |
| Từ khóa tìm kiếm do người dùng nhập | Có | Ý định tương tác |
| Danh sách sau lọc từ bản ghi và từ khóa | Không | Tính lại từ hai đầu vào |
| Tổng tiền từ dòng hàng | Không, nếu chỉ dùng cho hiển thị | Có thể tính từ dòng hàng |
| Tab đang chọn | Có | Người dùng chọn trực tiếp |
| Nhãn của tab đang chọn | Không | Dẫn xuất từ ID tab và cấu hình |
| Menu đang mở | Có | Trạng thái tương tác |
| Nút có được bật không | Không | Dẫn xuất từ điều kiện hợp lệ |
| Trạng thái request đang chạy | Có hoặc thuộc request state | Đến từ tiến trình bất đồng bộ |
| Màu theo theme và trạng thái | Không | Dẫn xuất từ theme và status |

### 5.1. Ba câu hỏi trước khi tạo một state mới

1. Giá trị này có thể tính duy nhất từ những state/props hiện có không?
2. Có sự kiện độc lập nào làm giá trị này thay đổi mà không làm đầu vào thay đổi không?
3. Nếu lưu riêng, có phải cập nhật nó ở mọi đường thay đổi của các đầu vào không?

Nếu câu trả lời cho câu đầu là có, và không có lý do lịch sử hay hiệu năng đặc biệt, hãy ưu tiên dẫn xuất. Nếu giá trị biểu đạt ý định mới của người dùng hoặc kết quả từ hệ thống bên ngoài, nó có thể cần state riêng.

### 5.2. State nên biểu diễn sự kiện hoặc sự thật độc lập

Ví dụ một form đăng ký:

- email: giá trị người dùng nhập.
- password: giá trị người dùng nhập.
- showPassword: ý định hiển thị mật khẩu.
- isSubmitting: tiến trình gửi request.
- serverError: lỗi trả về từ server.

Các thuộc tính có thể dẫn xuất:

- emailIsValid.
- passwordIsLongEnough.
- formIsValid.
- submitButtonDisabled.
- passwordStrengthLabel.

Nếu lưu cả formIsValid trong state, mỗi lần email hoặc password đổi phải cập nhật formIsValid. Việc này tạo thêm một quan hệ đồng bộ cần duy trì.

## 6. Derived state trong component khai báo

Trong UI khai báo, component mô tả giao diện theo state và props. Khi đầu vào thay đổi, framework tính hoặc render lại phần giao diện cần thiết.

Một component có thể được nhìn như hàm:

\[
UI = render(props, state)
\]

Các thuộc tính dẫn xuất là những biểu thức trung gian của hàm render. Chúng không cần được lưu như state nếu có thể tính từ đầu vào hiện tại.

Ví dụ React-style:

~~~tsx
function PasswordForm() {
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);

  const isLongEnough = password.length >= 12;
  const canSubmit = isLongEnough;

  return (
    <form>
      <input
        type={showPassword ? "text" : "password"}
        value={password}
        onChange={event => setPassword(event.target.value)}
      />

      <p>
        {isLongEnough
          ? "Mật khẩu đạt độ dài yêu cầu"
          : "Mật khẩu cần ít nhất 12 ký tự"}
      </p>

      <button disabled={!canSubmit}>
        Tiếp tục
      </button>
    </form>
  );
}
~~~

isLongEnough và canSubmit được tính trong lần render. Khi password đổi, component render lại và các biểu thức được đánh giá với giá trị mới.

### 6.1. Tránh đồng bộ derived state bằng effect

Một cách viết dễ gây thêm một nhịp cập nhật:

~~~tsx
const [password, setPassword] = useState("");
const [isLongEnough, setIsLongEnough] = useState(false);

useEffect(() => {
  setIsLongEnough(password.length >= 12);
}, [password]);
~~~

Ở đây, sau khi password đổi, render đầu tiên có thể vẫn dùng isLongEnough cũ. Effect chạy sau đó mới cập nhật state và gây render tiếp theo. UI có thể tạm thời hiển thị hai giá trị không đồng bộ.

Nếu không cần lưu snapshot độc lập, chỉ cần:

~~~tsx
const isLongEnough = password.length >= 12;
~~~

Effect phù hợp khi đồng bộ với hệ thống bên ngoài như đăng ký listener, gọi API, cập nhật title của document hoặc tương tác với widget không do framework quản lý. Nó không cần thiết chỉ để sao chép một giá trị có thể tính từ state hiện có.

### 6.2. Props thay đổi không nên tự động sao chép vào state

Một component nhận prop user có thể cần hiển thị user.name. Nếu tạo thêm state local name rồi cập nhật mỗi khi prop thay đổi, component có hai nơi lưu cùng một thông tin.

~~~tsx
function UserCard({ user }: Props) {
  const [name, setName] = useState(user.name);

  return <h2>{name}</h2>;
}
~~~

State khởi tạo chỉ dùng giá trị prop ở lần mount đầu tiên. Nếu user thay đổi, name có thể giữ giá trị cũ. Dùng effect để đồng bộ có thể tạo một khoảng thời gian lệch và thêm logic xử lý reset.

Nếu chỉ hiển thị tên hiện tại:

~~~tsx
function UserCard({ user }: Props) {
  return <h2>{user.name}</h2>;
}
~~~

Nếu component cần cho phép sửa tên, hãy phân biệt rõ bản nháp do người dùng chỉnh với giá trị chính thức từ parent/server. Bản nháp là trạng thái tương tác độc lập; khi người dùng lưu hoặc hủy, ứng dụng có quy tắc cập nhật hoặc bỏ bản nháp.

### 6.3. Khi nào sao chép prop vào state là hợp lý?

Có những trường hợp component cần một snapshot độc lập:

- Mở form chỉnh sửa từ dữ liệu hiện tại và cho phép người dùng thay đổi trước khi lưu.
- Tạo bản nháp mà việc chỉnh sửa không cập nhật ngay dữ liệu nguồn.
- Chụp cấu hình ban đầu để so sánh với các thay đổi.
- Tạo một phiên làm việc có vòng đời riêng.

Khi đó, cần xác định lúc nào snapshot được khởi tạo lại: mỗi lần mở dialog, khi ID đối tượng thay đổi hay khi người dùng bấm Reset. Không nên đồng bộ mọi thay đổi của prop vào bản nháp vì điều đó có thể ghi đè nội dung người dùng đang sửa.

## 7. Chuẩn hóa dữ liệu và tránh lưu cùng sự thật nhiều lần

Trong ứng dụng có nhiều component cùng dùng dữ liệu, cách tổ chức state ảnh hưởng đến việc duy trì tính nhất quán.

Ví dụ, danh sách đơn hàng có thể chứa bản sao thông tin khách hàng trong từng đơn:

~~~ts
const orders = [
  {
    id: "O1",
    customer: { id: "C1", name: "Lan" },
    total: 120000
  },
  {
    id: "O2",
    customer: { id: "C1", name: "Lan" },
    total: 85000
  }
];
~~~

Nếu tên khách hàng đổi, mọi bản sao cần được cập nhật. Nếu một đơn còn tên cũ, giao diện có thể hiển thị hai tên cho cùng khách hàng.

Một mô hình chuẩn hóa có thể lưu khách hàng một lần và đơn hàng chỉ giữ customerId:

~~~ts
const customersById = {
  C1: { id: "C1", name: "Lan" }
};

const orders = [
  { id: "O1", customerId: "C1", total: 120000 },
  { id: "O2", customerId: "C1", total: 85000 }
];
~~~

Khi hiển thị:

~~~ts
const customer = customersById[order.customerId];
~~~

Thông tin khách hàng được lấy từ một nguồn có thẩm quyền. Cách tổ chức này đặc biệt hữu ích khi nhiều danh sách, đơn hàng hoặc component cùng tham chiếu một đối tượng.

### 7.1. State chuẩn hóa theo ID

Một cấu trúc phổ biến:

~~~ts
type State = {
  customersById: Record<string, Customer>;
  ordersById: Record<string, Order>;
  orderIds: string[];
};
~~~

Các selector có thể dẫn xuất:

~~~ts
function selectOrdersWithCustomer(state: State) {
  return state.orderIds.map(id => {
    const order = state.ordersById[id];
    return {
      ...order,
      customer: state.customersById[order.customerId]
    };
  });
}
~~~

ordersById và customersById là dữ liệu nguồn. Danh sách order kèm customer là view model được tạo cho màn hình.

### 7.2. Không phải mọi dữ liệu lặp đều là lỗi

Một số bản sao có chủ ý:

- Snapshot tên và địa chỉ giao hàng tại thời điểm đặt hàng.
- Giá bán và thuế đã chốt cho một hóa đơn.
- Nội dung sản phẩm tại thời điểm phát hành báo cáo.
- Bản sao đọc (read model) phục vụ truy vấn nhanh.
- Cache dữ liệu từ dịch vụ ngoài.
- Dữ liệu lịch sử cần tái hiện đúng trạng thái quá khứ.

Trong những trường hợp này, bản sao không còn đại diện cho sự thật hiện tại; nó đại diện cho sự thật tại một thời điểm hoặc một projection được duy trì theo hợp đồng. Ví dụ, tên khách hàng hiện tại có thể thay đổi nhưng tên người nhận trên hóa đơn đã phát hành phải giữ nguyên theo snapshot pháp lý.

Cần đặt tên và tài liệu hóa rõ: currentCustomerName khác với customerNameAtOrderTime. Hai trường có thể cùng là chuỗi nhưng biểu diễn hai sự thật khác nhau.

## 8. Selector và phép tính dẫn xuất dùng lại

Khi nhiều component cần cùng một phép tính, nên đặt logic vào selector hoặc hàm thuần thay vì lặp lại công thức trong nhiều nơi.

Ví dụ:

~~~ts
type AppState = {
  tasks: Task[];
  selectedTaskIds: string[];
};

function selectSelectedTasks(state: AppState): Task[] {
  const selected = new Set(state.selectedTaskIds);
  return state.tasks.filter(task => selected.has(task.id));
}

function selectSelectedCount(state: AppState): number {
  return state.selectedTaskIds.length;
}
~~~

Component có thể dùng selector để hiển thị danh sách và số lượng được chọn. Khi quy tắc thay đổi, chỉ cần cập nhật một nơi.

### 8.1. Selector nên là hàm thuần khi có thể

Một selector thuần:

- Nhận state làm đầu vào.
- Trả kết quả xác định theo đầu vào.
- Không sửa state.
- Không gọi API hoặc ghi dữ liệu.
- Không phụ thuộc biến toàn cục thay đổi ngầm.

Hàm thuần dễ kiểm thử, dễ tái sử dụng và phù hợp với cách suy nghĩ khai báo. Nếu selector cần thời gian hiện tại hoặc locale, hãy đưa chúng thành đầu vào rõ ràng thay vì đọc ngầm từ môi trường.

### 8.2. Selector có thể kết hợp nhiều nguồn

Ví dụ, số công việc quá hạn phụ thuộc danh sách tasks và ngày hiện tại:

~~~ts
function selectOverdueTasks(
  tasks: Task[],
  today: Date
): Task[] {
  return tasks.filter(task =>
    task.status !== "DONE" &&
    task.dueDate < today
  );
}
~~~

Ngày hiện tại là một đầu vào cần thiết. Nếu hàm tự gọi Date.now() bên trong, kết quả phụ thuộc thời điểm chạy và khó kiểm thử. Truyền today giúp quy tắc rõ ràng và có thể kiểm tra với một ngày cố định.

Tuy nhiên, khi ngày đổi qua nửa đêm, giao diện cần một sự kiện hoặc lịch cập nhật để render lại. Giá trị dẫn xuất không tự làm giao diện cập nhật nếu không có thay đổi state/props khiến framework chạy lại.

## 9. Memoization: cache kết quả, không tạo thêm nguồn sự thật

Một phép tính dẫn xuất có thể tốn nhiều chi phí, ví dụ lọc và sắp xếp hàng chục nghìn bản ghi. Khi đó, có thể dùng memoization để tái sử dụng kết quả nếu các đầu vào chưa đổi.

~~~tsx
const visibleTasks = useMemo(() => {
  return tasks
    .filter(task => matches(task, query))
    .toSorted(compareTasks);
}, [tasks, query]);
~~~

Memoization lưu kết quả tính toán để tránh chạy lại không cần thiết. Nó không thay đổi định nghĩa của visibleTasks: giá trị vẫn được xác định bởi tasks và query.

### 9.1. Memoization khác với state nghiệp vụ

| State nghiệp vụ | Memoization |
|---|---|
| Đại diện cho sự thật hoặc ý định cần nhớ | Lưu tạm kết quả tính toán |
| Thay đổi qua hành động hoặc sự kiện | Được làm mới khi dependency thay đổi |
| Là đầu vào cho quyết định nghiệp vụ | Là tối ưu hiệu năng |
| Không nên mất tùy tiện nếu cần bảo toàn dữ liệu | Có thể tính lại mà không đổi ý nghĩa |

Nếu cache bị xóa, ứng dụng phải có thể tính lại kết quả đúng từ dữ liệu nguồn. Nếu xóa cache làm mất thông tin duy nhất, có thể bạn đang dùng cache như nguồn dữ liệu mà không có hợp đồng lưu trữ rõ ràng.

### 9.2. Dependency phải đầy đủ

Nếu phép tính dùng tasks, query và locale nhưng dependency list chỉ có tasks và query, kết quả có thể giữ locale cũ.

~~~tsx
const labels = useMemo(
  () => tasks.map(task => formatTask(task, locale)),
  [tasks, locale]
);
~~~

Mọi đầu vào ảnh hưởng kết quả cần được khai báo hoặc được quản lý theo cơ chế reactivity của framework. Dependency thiếu làm cache không còn tương ứng với đầu vào hiện tại.

### 9.3. Memoization không sửa được mô hình state dư thừa

Nếu lưu cả items và subtotal trong state, bọc phép tính subtotal trong memoization không giải quyết được việc subtotal là một bản sao có thể lệch. Hãy loại bỏ state trùng trước; chỉ tối ưu phép tính dẫn xuất khi có bằng chứng hiệu năng cần thiết.

## 10. Thuộc tính dẫn xuất trong biểu mẫu

Biểu mẫu có nhiều quy tắc liên quan: trường bắt buộc, định dạng, giới hạn, trạng thái dirty, khả năng gửi và lỗi.

Nguồn state có thể là:

~~~ts
type FormState = {
  email: string;
  password: string;
  acceptedTerms: boolean;
};
~~~

Các giá trị dẫn xuất:

~~~ts
const emailValid = isValidEmail(form.email);
const passwordValid = form.password.length >= 12;
const canSubmit =
  emailValid &&
  passwordValid &&
  form.acceptedTerms;
~~~

Nếu lưu cả emailValid, passwordValid và canSubmit trong state, mỗi lần một trường thay đổi cần cập nhật nhiều biến. Một biểu thức dẫn xuất giúp quy tắc tập trung và nhất quán.

### 10.1. Dirty state có thể được dẫn xuất từ snapshot ban đầu

Nếu form có initialValues và values hiện tại:

~~~ts
const isDirty = !deepEqual(values, initialValues);
~~~

isDirty là thuộc tính dẫn xuất. Không cần đặt setIsDirty ở mọi handler nếu phép so sánh đủ rẻ.

Với form lớn, có thể theo dõi trường đã thay đổi hoặc dùng thư viện form có cơ chế tối ưu. Nhưng hợp đồng vẫn phải rõ: dirty có nghĩa khác initial value theo so sánh nào, có bỏ qua khoảng trắng hay chuẩn hóa chữ hoa không?

### 10.2. Validation có thể phân biệt lỗi và trạng thái chưa chạm

Một trường có thể có:

- Giá trị hiện tại.
- Trạng thái touched do người dùng đã tương tác.
- Lỗi validation dẫn xuất từ giá trị.
- Lỗi server trả về sau submit.

Không phải tất cả lỗi đều cùng loại. Lỗi định dạng có thể được tính cục bộ; lỗi email đã tồn tại có thể cần kiểm tra server; lỗi server có thể giữ đến khi người dùng sửa trường hoặc gửi lại.

Ví dụ:

~~~ts
const localError = validateEmail(email);
const visibleError = touched ? localError : null;
~~~

visibleError được dẫn xuất từ localError và touched. serverError có thể là state độc lập vì nó đến từ request bên ngoài.

## 11. Trạng thái bất đồng bộ không phải lúc nào cũng là thuộc tính đồng bộ

Có những giá trị trông giống kết quả dẫn xuất nhưng cần gọi dịch vụ ngoài hoặc chờ dữ liệu.

Ví dụ, “tên người dùng có khả dụng không?” không thể luôn tính từ các state cục bộ. Nó cần truy vấn server. Trạng thái phù hợp có thể gồm:

~~~ts
type AvailabilityState =
  | { status: "idle" }
  | { status: "checking" }
  | { status: "available" }
  | { status: "taken" }
  | { status: "error"; message: string };
~~~

Từ email hoặc username hiện tại, UI có thể quyết định có cần bắt đầu request hay không. Nhưng kết quả available/taken là dữ liệu bất đồng bộ do server cung cấp, không phải phép tính thuần.

### 11.1. Tách điều kiện bắt đầu request và kết quả request

Có thể dẫn xuất:

~~~ts
const shouldCheck =
  username.length >= 3 &&
  isValidUsername(username);
~~~

Nhưng request và kết quả cần quản lý:

- Đang kiểm tra.
- Đã có kết quả.
- Lỗi mạng.
- Kết quả thuộc username nào.
- Request cũ có còn hợp lệ không.

Nếu người dùng nhập alice, request A bắt đầu; sau đó nhập alice2, request B bắt đầu. Nếu A trả về sau B, kết quả A không được ghi đè trạng thái của username mới. Cần hủy request cũ hoặc so khớp request ID/giá trị đầu vào trước khi áp dụng kết quả.

### 11.2. Không lưu bản sao của dữ liệu server nếu cache đã có chủ sở hữu

Nếu thư viện server-state hoặc data-fetching đã quản lý kết quả query, component không nên tự sao chép dữ liệu đó vào một state local khác trừ khi tạo bản nháp chỉnh sửa có chủ đích.

Hai cache độc lập cho cùng query có thể khác thời điểm làm mới, trạng thái loading hoặc error. Cần xác định cache nào có thẩm quyền, thời hạn stale và cách invalidation.

### 11.3. Derived UI từ request state

Một số thuộc tính vẫn có thể dẫn xuất từ trạng thái request:

~~~ts
const isBusy =
  request.status === "loading" ||
  request.status === "saving";

const canContinue =
  formIsValid &&
  request.status !== "loading" &&
  request.status !== "saving";
~~~

Không cần lưu riêng isBusy và canContinue nếu chúng chỉ phụ thuộc request.status và formIsValid.

## 12. Dữ liệu dẫn xuất có phụ thuộc thời gian và môi trường

Một số thuộc tính phụ thuộc không chỉ state mà còn vào thời gian, locale, theme, quyền hoặc kích thước màn hình.

Ví dụ:

- “Còn 5 phút” phụ thuộc deadline và thời điểm hiện tại.
- Giá được định dạng phụ thuộc locale và currency.
- Nút chỉnh sửa có hiển thị không phụ thuộc quyền.
- Layout chuyển sang hai cột phụ thuộc viewport.
- Nhãn ngày phụ thuộc múi giờ.

Các đầu vào này nên được xem như dependency rõ ràng.

### 12.1. Thời gian hiện tại cần một nguồn cập nhật

Nếu viết:

~~~ts
const remaining = deadline - Date.now();
~~~

thì remaining chỉ được tính lại khi component render. Đồng hồ hệ thống trôi qua một giây không tự kích hoạt render. Nếu cần countdown, cần một timer hoặc clock subscription cập nhật state thời gian theo chu kỳ; remaining vẫn là thuộc tính dẫn xuất từ deadline và clock state.

### 12.2. Locale và theme nên được truyền qua context hoặc input rõ ràng

Một số framework cung cấp context cho theme, locale hoặc quyền. Khi các giá trị này đổi, component cần được thông báo để render lại.

Nếu một hàm dẫn xuất đọc trực tiếp global locale hoặc theme không được theo dõi, giao diện có thể giữ kết quả cũ. Quản lý dependency rõ giúp hệ thống phản ứng đúng với thay đổi môi trường.

### 12.3. Quyền ở giao diện không thay thế kiểm tra quyền ở server

UI có thể dẫn xuất canEdit từ role và resource policy để ẩn hoặc vô hiệu hóa nút. Nhưng server vẫn phải kiểm tra quyền khi nhận lệnh. Trạng thái quyền phía client có thể cũ, bị sửa hoặc không đáng tin cậy.

Thuộc tính dẫn xuất giúp giao diện phản ánh quyền dự kiến; nó không phải hàng rào bảo mật.

## 13. Khi nào nên lưu một giá trị đã được tính?

Nguyên tắc tránh trạng thái trùng lặp không có nghĩa tuyệt đối không được lưu kết quả tính toán. Có những trường hợp lưu là lựa chọn đúng.

### 13.1. Snapshot lịch sử

Khi tạo đơn hàng, hệ thống có thể lưu giá, thuế suất, tên sản phẩm và địa chỉ tại thời điểm chốt. Những giá trị này có thể từng được dẫn xuất từ dữ liệu hiện tại, nhưng sau khi đơn được xác nhận, chúng trở thành snapshot lịch sử cần giữ nguyên.

Nếu chỉ join sang bảng sản phẩm hiện tại để hiển thị hóa đơn cũ, tên hoặc giá có thể thay đổi và làm sai nội dung lịch sử.

### 13.2. Materialized view hoặc read model

Một báo cáo tổng hợp hàng triệu bản ghi có thể tốn kém nếu tính lại mỗi lần mở màn hình. Hệ thống có thể lưu materialized view hoặc read model đã tổng hợp.

Khi đó cần xác định:

- Nguồn dữ liệu có thẩm quyền.
- Cách cập nhật projection.
- Độ trễ chấp nhận được.
- Cách phát hiện và sửa dữ liệu lệch.
- Cách xây dựng lại projection từ nguồn.
- Giao diện có hiển thị thời điểm dữ liệu được cập nhật không.

Bản tổng hợp là bản sao phục vụ đọc, không nên bị nhầm thành nguồn sự thật độc lập.

### 13.3. Cache hiệu năng

Cache giúp tránh tính lại hoặc gọi dịch vụ nhiều lần. Nhưng cache cần chính sách TTL, invalidation, key và xử lý stale. Nếu không thể tái tạo giá trị từ nguồn, cần xem lại cache có đang chứa dữ liệu duy nhất hay không.

### 13.4. Kết quả có ý nghĩa tại thời điểm quyết định

Ví dụ, điểm xếp hạng được dùng để phê duyệt khoản vay có thể cần lưu cùng phiên bản dữ liệu và mô hình đã tính ra điểm. Khi mô hình thay đổi, không nên tính lại hồ sơ lịch sử rồi thay thế kết quả cũ mà không có quy trình.

Khi lưu derived value vì snapshot, audit hoặc reproducibility, cần lưu kèm thời điểm, nguồn, phiên bản công thức và phạm vi hiệu lực.

### 13.5. Bảng quyết định

| Tình huống | Có nên lưu kết quả? | Cách quản lý |
|---|---|---|
| Subtotal đang hiển thị từ giỏ hàng | Thường không | Tính từ lines |
| Danh sách sau lọc trong một component | Thường không | Dẫn xuất từ nguồn và filter |
| Số lượng item đang chọn | Thường không | Tính từ tập ID |
| Cache danh sách API | Có thể | TTL, invalidation, query key |
| Tổng doanh thu báo cáo rất lớn | Có thể | Materialized view/read model |
| Giá đã chốt trong hóa đơn | Có | Snapshot lịch sử |
| Kết quả phê duyệt theo model version | Có | Lưu evidence, timestamp và version |
| Màu nhãn theo status/theme | Không | Dẫn xuất từ status và theme |

## 14. Các lỗi thường gặp khi thiết kế derived state

- **Lưu cả nguồn và kết quả tính:** subtotal, itemCount hoặc canSubmit có thể lệch khi một đường cập nhật quên đồng bộ.
- **Dùng effect để sao chép state:** tạo thêm một nhịp render và khoảng thời gian dữ liệu không nhất quán.
- **Sao chép prop vào state mà không có vòng đời snapshot:** component giữ dữ liệu cũ khi prop thay đổi.
- **Lưu cả đối tượng và ID của cùng lựa chọn:** selectedObject có thể không còn khớp với selectedId sau khi dữ liệu cập nhật.
- **Tính cùng một quy tắc ở nhiều component:** công thức bị phân nhánh và kết quả khác nhau.
- **Memoize với dependency thiếu:** cache giữ kết quả của đầu vào cũ.
- **Coi cache là nguồn sự thật:** không có cách tái tạo hoặc đối soát khi cache mất hay stale.
- **Nhầm snapshot lịch sử với dữ liệu hiện tại:** hóa đơn cũ thay đổi khi danh mục sản phẩm đổi.
- **Coi dữ liệu client là có thẩm quyền:** giá, quyền hoặc tồn kho cần được server xác nhận.
- **Dẫn xuất từ thời gian nhưng không cập nhật clock:** countdown không thay đổi dù thời gian trôi qua.
- **Dùng derived UI làm bảo mật:** ẩn nút không ngăn request trái phép.
- **Không định nghĩa chính sách cho dữ liệu thiếu:** thuộc tính dẫn xuất có thể cho kết quả sai khi đầu vào null hoặc chưa tải xong.

## 15. Quy trình thiết kế state và thuộc tính dẫn xuất

1. **Liệt kê dữ liệu nguồn.** Xác định dữ liệu đến từ người dùng, server, route, context hoặc hệ thống ngoài.
2. **Xác định chủ sở hữu.** Với mỗi sự thật, chỉ rõ nguồn nào có thẩm quyền và cách cập nhật.
3. **Liệt kê thuộc tính cần hiển thị.** Viết các công thức hoặc điều kiện dẫn xuất từ nguồn.
4. **Tách state tương tác độc lập.** Lưu lựa chọn, bản nháp, menu, tab hoặc tiến trình không thể tính từ nguồn khác.
5. **Loại state trùng.** Không lưu kết quả có thể tính lại nếu không có lý do snapshot hoặc hiệu năng.
6. **Tạo selector/hàm thuần.** Tập trung công thức để tái sử dụng và kiểm thử.
7. **Thêm memoization khi có bằng chứng cần thiết.** Đảm bảo dependency đầy đủ và cache có thể tính lại.
8. **Quản lý dữ liệu bất đồng bộ.** Tách điều kiện bắt đầu request khỏi kết quả, loading, error và stale response.
9. **Định nghĩa snapshot và cache.** Ghi rõ thời điểm, phiên bản, nguồn và chính sách invalidation.
10. **Kiểm thử quan hệ phụ thuộc.** Thay đổi từng đầu vào và xác nhận mọi thuộc tính dẫn xuất cập nhật đúng.
11. **Kiểm tra phía server.** Không dựa vào phép tính hoặc quyền phía client cho các quy tắc có tính quyết định và bảo mật.

## 16. Kiểm thử thuộc tính dẫn xuất

Một hàm dẫn xuất thường có thể kiểm thử độc lập với component:

~~~ts
describe("calculateSubtotal", () => {
  it("sums price multiplied by quantity", () => {
    const lines = [
      { productId: "A", unitPrice: 100, quantity: 2 },
      { productId: "B", unitPrice: 50, quantity: 3 }
    ];

    expect(calculateSubtotal(lines)).toBe(350);
  });

  it("returns zero for an empty cart", () => {
    expect(calculateSubtotal([])).toBe(0);
  });
});
~~~

Ngoài các ví dụ cụ thể, nên kiểm tra các thuộc tính:

- Thêm một dòng với số lượng 0 không làm subtotal tăng.
- Tăng quantity của một dòng thêm 1 làm subtotal tăng đúng unitPrice.
- Đổi thứ tự lines không đổi subtotal nếu phép tính là tổng.
- Lọc không làm thay đổi danh sách nguồn.
- Xóa một ID khỏi selectedIds làm selectedCount giảm đúng một nếu ID đó đang tồn tại trong tập.
- Đổi locale chỉ đổi cách định dạng, không đổi giá trị tiền gốc.
- Thay đổi theme không đổi status nghiệp vụ.

### 16.1. Kiểm thử component theo đầu vào

Với component khai báo, kiểm thử cùng props/state đầu vào sẽ tạo nội dung giao diện như mong đợi. Không nên chỉ kiểm tra biến nội bộ; hãy kiểm tra kết quả người dùng nhìn thấy:

- Subtotal hiển thị đúng.
- Nút bị disable khi giỏ hàng rỗng.
- Thông báo lỗi chỉ xuất hiện khi trường đã được chạm hoặc submit theo chính sách.
- Danh sách lọc cập nhật khi query đổi.
- Loading và kết quả không bị request cũ ghi đè.
- Theme hoặc locale đổi làm cách trình bày cập nhật.

### 16.2. Kiểm thử bất biến nhất quán

Có thể viết các assertion trong test hoặc development:

~~~ts
expect(itemCount).toBe(
  lines.reduce((sum, line) => sum + line.quantity, 0)
);
~~~

Nếu ứng dụng vẫn lưu itemCount như cache hoặc projection, assertion này giúp phát hiện sai lệch. Nếu không cần lưu, tốt hơn là tính itemCount trực tiếp và loại bỏ nơi có thể lệch.

## 17. Liên hệ với SQL, Java Stream và mô hình khai báo khác

Nguyên tắc dẫn xuất không chỉ có trong giao diện.

### 17.1. SQL: tính cột dẫn xuất trong truy vấn

~~~sql
SELECT
    order_id,
    quantity,
    unit_price,
    quantity * unit_price AS line_total
FROM order_lines;
~~~

line_total được tính từ quantity và unit_price. Nếu chỉ phục vụ truy vấn, không nhất thiết phải lưu một cột line_total trùng lặp. Database có thể tính trong query hoặc dùng generated column khi phù hợp.

Nếu lưu tổng tiền đã chốt cho hóa đơn, đó có thể là snapshot lịch sử cần bảo toàn theo chính sách.

### 17.2. Java Stream: pipeline tạo view từ nguồn

~~~java
List<String> activeNames = users.stream()
    .filter(User::isActive)
    .map(User::name)
    .sorted()
    .toList();
~~~

activeNames là kết quả dẫn xuất từ users. Nếu users thay đổi, pipeline cần được đánh giá lại để có kết quả mới. Lưu activeNames ở một nơi khác mà không có cơ chế invalidation sẽ tạo bản sao stale.

### 17.3. Logic và constraint: kết luận được suy ra từ facts

Một quan hệ có thể được suy ra từ facts và rules. Nếu lưu cả facts đầu vào lẫn kết luận có thể suy ra mà không quản lý dependency, khi facts thay đổi kết luận cũ có thể còn sót lại.

Engine logic có thể tính lại hoặc duy trì materialized relation; trong cả hai trường hợp cần biết nguồn và cách invalidation.

### 17.4. Desired state: status có thể là dữ liệu quan sát, còn điều kiện sẵn sàng có thể được dẫn xuất

Một controller có thể lưu observed conditions do các thành phần bên ngoài báo về. UI có thể dẫn xuất nhãn tổng quát:

~~~ts
const isReady =
  conditions.some(c => c.type === "Ready" && c.status === "True");
~~~

Nếu isReady chỉ là tổng hợp từ conditions hiện tại, có thể tính khi render. Nếu hệ thống cần lưu một transition hoặc thời điểm lần đầu đạt Ready để audit, đó là dữ liệu lịch sử có chủ đích và cần được quản lý riêng.

## 18. Nguyên tắc ghi nhớ

Thuộc tính dẫn xuất là kết quả của một hàm trên dữ liệu nguồn. Trong giao diện khai báo, giữ state tối thiểu và tính các giá trị như subtotal, số lượng, danh sách lọc, trạng thái nút hoặc nhãn trình bày từ state/props hiện tại giúp tránh nhiều bản của cùng một sự thật.

Mỗi sự thật cần có nguồn có thẩm quyền rõ ràng. Selector và hàm thuần giúp tập trung quy tắc; memoization chỉ tối ưu tính toán; snapshot, cache và read model cần hợp đồng về nguồn, thời điểm và invalidation. Dữ liệu bất đồng bộ, thời gian và trạng thái bên ngoài cần được quản lý như dependency hoặc state riêng, không thể giả định tự cập nhật.

**Lưu điều cần nhớ; tính điều có thể suy ra.** Khi một kết quả được lưu vì lịch sử, audit hoặc hiệu năng, hãy nói rõ nó là snapshot hay bản sao dẫn xuất, ai sở hữu nó và cách phát hiện khi nó không còn khớp với nguồn.
