# Thiết kế giao diện, hợp đồng và ranh giới thành phần

Trong phát triển phần mềm, một hệ thống thường gồm nhiều phần cùng giải quyết một bài toán: giao diện người dùng, xử lý nghiệp vụ, lưu trữ dữ liệu và các dịch vụ bên ngoài. Chúng cần phối hợp nhưng không nên phụ thuộc vào mọi chi tiết bên trong của nhau. **Thiết kế giao diện, hợp đồng và ranh giới thành phần** là cách quy định mỗi phần chịu trách nhiệm gì, được phép trao đổi điều gì và có thể thay đổi độc lập đến mức nào.

Bài học thuộc chủ đề **Phát triển phần mềm** của nền tảng **Khoa học máy tính cơ bản (COMPUTER_SCIENCE_FUNDAMENTALS)**. Nó kết nối tư duy phân rã bài toán, kiểu dữ liệu, tính đúng đắn của chương trình, thuật toán, cơ sở dữ liệu, mạng và kiểm thử với công việc thiết kế phần mềm thực tế.

Sau bài học, người học có thể:

- Phân biệt giao diện người dùng với giao diện lập trình và giao diện giữa các thành phần.
- Mô tả một hợp đồng bằng đầu vào, đầu ra, điều kiện, lỗi và các bảo đảm hành vi.
- Chia ranh giới theo trách nhiệm và quy tắc nghiệp vụ; nhận diện sự kết dính và phụ thuộc.
- Thiết kế một API cùng các cổng giao tiếp nội bộ cho ví dụ đặt hàng.
- Lựa chọn cách kiểm thử, thay đổi phiên bản và xử lý lỗi ở ranh giới.

## 1. Ba khái niệm liên quan nhưng khác nhau

Giả sử người dùng nhấn nút **Đặt hàng** trong ứng dụng bán hàng. Màn hình gửi yêu cầu đến máy chủ, máy chủ kiểm tra sản phẩm, tính tổng tiền và lưu đơn. Mỗi bước đi qua một ranh giới.

| Khái niệm | Câu hỏi chính | Ví dụ trong hệ thống đặt hàng |
| --- | --- | --- |
| **Giao diện (interface)** | Thành phần khác tương tác với phần này bằng cách nào? | Nút đặt hàng; HTTP POST /orders; phương thức createOrder(...) |
| **Hợp đồng (contract)** | Khi tương tác, hai bên được phép kỳ vọng và phải tuân thủ điều gì? | Số lượng là số nguyên dương; máy chủ tính tiền; lỗi có mã rõ ràng |
| **Ranh giới thành phần (component boundary)** | Trách nhiệm, dữ liệu và sự thay đổi thuộc về phần nào? | Giao diện nhập dữ liệu; nghiệp vụ xác nhận đơn; kho dữ liệu lưu đơn |

Một giao diện chỉ liệt kê tên hàm hoặc đường dẫn API là **chưa đủ** để mô tả hợp đồng. Ví dụ, hàm nhận số lượng là kiểu number vẫn cần quy định liệu 0, -1, số thập phân hoặc số quá lớn có hợp lệ hay không.

Từ **giao diện** có hai cách dùng phổ biến:

1. **Giao diện người dùng (UI):** màn hình, biểu mẫu, nút, thông báo lỗi; giúp con người tương tác với hệ thống.
2. **Giao diện lập trình (API/interface/port):** hàm, kiểu dữ liệu, sự kiện hoặc giao thức để các chương trình hay thành phần phối hợp.

Hai loại giao diện liên quan với nhau nhưng phục vụ những bên sử dụng khác nhau. Thiết kế UI tốt không tự động làm cho API rõ ràng, và ngược lại.

## 2. Vì sao phải xác định ranh giới?

Hãy tưởng tượng màn hình giỏ hàng trực tiếp viết câu lệnh SQL để lấy giá, tự tính khuyến mãi rồi lưu bảng đơn hàng. Lúc này, thay đổi quy tắc giảm giá có thể buộc sửa cả giao diện, ứng dụng di động và cấu trúc cơ sở dữ liệu. Lỗi phân quyền cũng dễ xuất hiện vì nhiều nơi có quyền cập nhật cùng dữ liệu.

Một ranh giới tốt tạo ra các lợi ích sau:

- **Tập trung trách nhiệm:** mỗi quy tắc quan trọng có một nơi chịu trách nhiệm chính.
- **Giảm phụ thuộc:** thay đổi cách lưu đơn từ SQL sang dịch vụ khác ít ảnh hưởng logic đặt hàng.
- **Dễ kiểm thử:** thay thế cơ sở dữ liệu thật bằng một cổng giả trong kiểm thử đơn vị.
- **Dễ phối hợp:** các nhóm biết phần dữ liệu và hành vi mình sở hữu.
- **An toàn hơn:** phân biệt rõ dữ liệu do người dùng cung cấp với dữ liệu hệ thống xác thực và tính toán.

Hai thước đo tư duy thường gặp là:

- **Cohesion (độ kết dính):** các chức năng trong cùng thành phần có cùng mục đích đến mức nào? Thành phần quản lý quy tắc đặt hàng có độ kết dính tốt; một lớp vừa gửi email, truy vấn tài khoản, tính thuế và dựng HTML thường có độ kết dính kém.
- **Coupling (độ phụ thuộc):** một thành phần cần biết bao nhiêu chi tiết của thành phần khác? Phụ thuộc vào bảng cơ sở dữ liệu, tên cột và thứ tự gọi hàm nội bộ làm coupling tăng; phụ thuộc vào một hợp đồng ổn định có thể giảm tác động của thay đổi.

Không có số lượng thành phần “chuẩn” cho mọi hệ thống. Tách quá nhỏ khiến việc gọi qua mạng, theo dõi lỗi và quản lý giao dịch khó hơn. Mục tiêu là **ranh giới phù hợp với trách nhiệm và mức độ thay đổi**, không phải chia hệ thống thành càng nhiều phần càng tốt.

## 3. Cách xác định trách nhiệm của thành phần

Trước khi viết API, hãy viết các quy tắc bằng ngôn ngữ của bài toán:

- Người mua chọn sản phẩm và số lượng.
- Hệ thống chỉ nhận số lượng hợp lệ.
- Giá chốt đơn do máy chủ lấy từ nguồn đáng tin cậy.
- Đơn thuộc về người dùng đã xác thực.
- Việc đặt hàng phải xử lý được yêu cầu gửi lại do mất kết nối.
- Tình trạng tồn kho có thể thay đổi bởi các đơn đồng thời.

Từ đó có thể chọn các trách nhiệm:

| Thành phần | Chịu trách nhiệm chính | Không nên chịu trách nhiệm |
| --- | --- | --- |
| **Web/Mobile UI** | Nhập liệu, hiển thị giỏ hàng, báo trạng thái dễ hiểu | Quyết định giá cuối cùng, trực tiếp ghi bảng đơn hàng |
| **HTTP adapter / controller** | Xác thực, đọc và kiểm tra cú pháp request, ánh xạ lỗi sang HTTP | Viết toàn bộ quy tắc đặt hàng |
| **Order application service** | Điều phối ca sử dụng tạo đơn, gọi các cổng cần thiết | Biết chi tiết SQL, giao diện màn hình |
| **Order domain** | Quy tắc và bất biến của đơn hàng | Biết HTTP, JSON hay thư viện giao diện |
| **Catalog/Inventory** | Thông tin sản phẩm, giá theo chính sách, tồn kho hoặc giữ hàng | Quyết định cách màn hình vẽ nút |
| **Persistence adapter** | Hiện thực lưu/đọc đơn qua cơ sở dữ liệu | Tự đặt thêm quy tắc nghiệp vụ tùy tiện |

Đây là một cách phân chia **minh họa**, không phải cấu trúc bắt buộc. Với ứng dụng nhỏ, các thành phần có thể là các mô-đun trong cùng một tiến trình. Với hệ thống lớn, một số có thể chạy thành dịch vụ riêng. **Ranh giới logic** (ai chịu trách nhiệm) và **ranh giới triển khai** (chạy ở đâu) là hai quyết định khác nhau.

Một quy tắc thực dụng là hỏi: “Nếu quy tắc này thay đổi, nơi nào hợp lý nhất để sửa và nơi nào nên được bảo vệ khỏi thay đổi đó?”

## 4. Thiết kế giao diện từ hành vi, không từ cấu trúc dữ liệu

Giao diện nên nói lên **mục đích sử dụng**, thay vì phơi bày mọi chi tiết nội bộ.

Ví dụ, API tạo đơn nhận các dòng hàng và phản hồi đơn mới. Nó không cần trả về tên bảng SQL, khóa ngoại nội bộ, trạng thái transaction hoặc đường dẫn kết nối cơ sở dữ liệu.

Một số nguyên tắc:

1. **Tên biểu thị ý định.** createOrder(input) dễ hiểu hơn process(data) hay updateEverything(data).
2. **Đầu vào tối thiểu, có kiểu rõ.** Tránh một đối tượng tùy ý chứa hàng chục trường không liên quan.
3. **Đầu ra chỉ bao gồm thông tin người gọi cần.** Không để lộ mật khẩu băm, token nội bộ hoặc cột dữ liệu nhạy cảm.
4. **Tách DTO khỏi mô hình nghiệp vụ.** JSON truyền qua mạng có thể thay đổi cách biểu diễn mà không buộc đối tượng miền nghiệp vụ thay đổi giống hệt.
5. **Tránh phụ thuộc vòng.** UI gọi nghiệp vụ; nghiệp vụ phụ thuộc vào hợp đồng lưu trữ; phần lưu trữ hiện thực hợp đồng đó.
6. **Thiết kế theo nhu cầu người tiêu dùng.** Có thể tách các giao diện đọc, ghi hoặc quản trị nếu các nhóm cần khả năng khác nhau; tránh một giao diện quá lớn.

**Ví dụ về sự khác nhau giữa cấu trúc nội bộ và hợp đồng bên ngoài:**

~~~text
Bên ngoài:
  createOrder(items) -> { orderId, status, totalAmount }

Bên trong:
  ORDERS(id, customer_id, ...)
  ORDER_ITEMS(order_id, product_id, quantity, snapshot_price, ...)
  transaction, index, lock, cache, retry, ...
~~~

Người gọi không cần biết hệ thống lưu bằng một bảng hay nhiều bảng, miễn là hợp đồng quan sát được vẫn được giữ.

## 5. Hợp đồng gồm những gì?

Một hợp đồng tốt mô tả ít nhất **cú pháp** và **ngữ nghĩa**; tùy loại thành phần còn cần bảo đảm về lỗi, thời gian, quyền hạn và tính nhất quán.

### 5.1. Đầu vào, đầu ra và kiểu dữ liệu

- Định nghĩa tên trường, kiểu, đơn vị, định dạng, bắt buộc hay tùy chọn.
- Nêu rõ dữ liệu nào được phép rỗng, vắng mặt hoặc mang giá trị null.
- Quy định miền giá trị: số lượng là số nguyên từ 1 trở lên, mã sản phẩm không rỗng, danh sách hàng không rỗng.
- Quy định tiền tệ và cách biểu diễn: ví dụ tổng tiền là **số nguyên VND**, không dùng số thực nhị phân cho phép tính cần độ chính xác cao.

Trong hệ thống có nhiều loại tiền, số tiền nên đi cùng mã tiền tệ; nếu dùng đơn vị nhỏ nhất của tiền tệ thì phải công bố rõ quy ước. Kiểu number của ngôn ngữ lập trình **không tự bảo đảm** một giá trị là số nguyên hợp lệ hay không bị tràn.

### 5.2. Tiền điều kiện, hậu điều kiện và bất biến

- **Tiền điều kiện (precondition):** điều phải đúng trước khi thực hiện. Ví dụ: người gọi đã xác thực; danh sách sản phẩm không rỗng; số lượng hợp lệ.
- **Hậu điều kiện (postcondition):** điều được bảo đảm nếu thao tác thành công. Ví dụ: trả về mã đơn tồn tại; đơn thuộc về người dùng gửi yêu cầu.
- **Bất biến (invariant):** điều luôn phải đúng đối với trạng thái hợp lệ. Ví dụ: tổng tiền đơn bằng tổng thành tiền của các dòng đã chốt theo chính sách tính giá.

Có thể hình dung bằng ký pháp:

~~~text
require:
  authenticatedUser
  items.length >= 1
  forall item: item.quantity is integer and item.quantity > 0

on success:
  order.ownerId = authenticatedUser.id
  order.total = sum(acceptedLine.quantity * acceptedLine.unitPrice)
  order.id is unique
~~~

Đầu vào được kiểm tra ở **ranh giới tin cậy**. UI có thể kiểm tra sớm để báo lỗi nhanh, nhưng máy chủ vẫn phải kiểm tra lại. Không được tin số tiền do trình duyệt gửi lên vì người dùng có thể sửa request.

### 5.3. Lỗi cũng là một phần của hợp đồng

Hàm hoặc API cần phân biệt lỗi dữ liệu, lỗi nghiệp vụ và lỗi hạ tầng. Một chuỗi chung chung như “Something went wrong” khiến ứng dụng khó quyết định có nên cho sửa biểu mẫu, thử lại hay liên hệ hỗ trợ.

Ví dụ:

| Tình huống | Mã lỗi nghiệp vụ/ứng dụng | Phản ứng hợp lý |
| --- | --- | --- |
| Số lượng không hợp lệ | INVALID_ITEMS | Hiển thị trường cần sửa |
| Sản phẩm không còn khả dụng | ITEM_UNAVAILABLE | Yêu cầu cập nhật giỏ |
| Gửi cùng khóa chống trùng với nội dung khác | IDEMPOTENCY_CONFLICT | Báo xung đột, không tạo đơn mới |
| Người dùng chưa xác thực | UNAUTHENTICATED | Chuyển tới bước đăng nhập |
| Dịch vụ kho tạm không phản hồi | DEPENDENCY_UNAVAILABLE | Có thể thử lại theo chính sách |

Mã lỗi ổn định giúp máy khách xử lý bằng chương trình; câu chữ trong message có thể được bản địa hóa. Không để lộ câu lệnh SQL, stack trace hoặc bí mật hệ thống trong phản hồi công khai.

### 5.4. Bảo đảm phi chức năng

Đối với giao tiếp qua mạng, hợp đồng có thể cần quy định thêm:

- **Timeout và retry:** đợi bao lâu; lỗi nào có thể thử lại; thử lại tối đa bao nhiêu lần.
- **Idempotency:** gửi lặp lại một yêu cầu có tạo tác dụng phụ lặp không.
- **Tính nhất quán:** đọc ngay sau khi ghi có thấy dữ liệu mới không; sự kiện có thể đến trễ không.
- **Phân quyền:** ai có quyền gọi thao tác và truy cập tài nguyên nào.
- **Giới hạn tải:** giới hạn kích thước danh sách, tốc độ gọi, thời gian xử lý.
- **Quan sát:** request ID, mã lỗi và log phục vụ truy vết, đồng thời che dữ liệu nhạy cảm.

Các điều kiện này **không tự xuất hiện** chỉ vì đã định nghĩa kiểu dữ liệu hoặc endpoint.

## 6. Ví dụ xuyên suốt: thiết kế chức năng tạo đơn hàng

### 6.1. Vẽ đường đi và quyền sở hữu

~~~mermaid
flowchart LR
    UI["Web / Mobile UI"] --> HTTP["HTTP adapter"]
    HTTP --> APP["CreateOrder use case"]
    APP --> DOMAIN["Order domain"]
    APP --> CP["CatalogPort"]
    APP --> OP["OrderRepositoryPort"]
    CAT["Catalog adapter"] -. "hiện thực" .-> CP
    DB["Database adapter"] -. "hiện thực" .-> OP
    CAT --> CATALOG[("Catalog / Inventory")]
    DB --> DATABASE[("Orders database")]
~~~

Mũi tên liền thể hiện lời gọi hoặc phụ thuộc trong luồng ứng dụng; mũi tên nét đứt thể hiện phần adapter hiện thực một cổng. Trong kiến trúc phụ thuộc đảo chiều, nghiệp vụ biết **hợp đồng cổng**, còn lớp adapter biết công nghệ cụ thể. Sơ đồ giản lược các bước xác thực, quản lý giao dịch và kiểm soát đồng thời.

### 6.2. Hợp đồng HTTP

**Yêu cầu minh họa:**

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: 7b1b6e79-2a6c-4c17-b950-58be1cfd83e7
Content-Type: application/json

{
  "items": [
    { "productId": "SKU-42", "quantity": 2 }
  ]
}
~~~

**Phản hồi khi tạo thành công:**

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_1024

{
  "orderId": "ord_1024",
  "status": "CREATED",
  "currency": "VND",
  "totalAmount": 198000
}
~~~

**Phản hồi lỗi nghiệp vụ minh họa:**

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "code": "ITEM_UNAVAILABLE",
  "message": "Sản phẩm không đủ điều kiện để đặt hàng.",
  "details": { "productId": "SKU-42" }
}
~~~

Trong thiết kế này:

- **customerId không có trong JSON yêu cầu.** Máy chủ lấy danh tính từ thông tin xác thực đã được kiểm tra.
- **Giá không nằm trong yêu cầu.** Máy chủ quyết định giá và tạo bản chụp giá cho từng dòng đơn.
- **totalAmount = 198000** chỉ là số liệu của ví dụ, không phải công thức giá chung.
- **Idempotency-Key** dùng để nhận biết lần gửi lại của cùng thao tác; cần cơ chế lưu và xử lý đồng thời tại máy chủ.
- **Location** cho biết địa chỉ truy xuất đơn đã tạo; mã phản hồi và trường trong JSON phải nhất quán với tài liệu API.

Ví dụ dùng 409 khi việc tạo đơn xung đột với trạng thái hiện tại của tài nguyên. Một API khác có thể dùng 422 cho một số lỗi nghiệp vụ nếu định nghĩa và áp dụng nhất quán. Trạng thái 400 thường dành cho yêu cầu sai cú pháp/định dạng; 401 khi chưa xác thực; 403 khi bị từ chối quyền; 503 cho phụ thuộc tạm không khả dụng.

### 6.3. Giao diện nội bộ bằng TypeScript

Giả sử ca sử dụng không cần biết giá được lấy từ SQL, bộ nhớ đệm hay một dịch vụ khác. Có thể mô tả các cổng sau:

~~~ts
type Item = Readonly<{
  productId: string;
  quantity: number;
}>;

type PricedLine = Readonly<{
  productId: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type OrderDraft = Readonly<{
  customerId: string;
  lines: readonly PricedLine[];
  totalVnd: number;
}>;

// Hợp đồng: trả một dòng đã định giá tương ứng cho mỗi dòng đầu vào,
// đúng productId và quantity; ném lỗi có mã nếu không thể định giá.
interface CatalogPort {
  quote(items: readonly Item[]): Promise<readonly PricedLine[]>;
}

// Hợp đồng: lưu đơn và các dòng giá chốt như một kết quả nhất quán;
// trả về định danh của đơn đã lưu.
interface OrderRepositoryPort {
  create(draft: OrderDraft): Promise<string>;
}

class OrderProblem extends Error {
  constructor(
    readonly code: "INVALID_ITEMS" | "ITEM_UNAVAILABLE"
  ) {
    super(code);
  }
}

class CreateOrder {
  constructor(
    private readonly catalog: CatalogPort,
    private readonly orders: OrderRepositoryPort
  ) {}

  async execute(input: {
    customerId: string;
    items: readonly Item[];
  }): Promise<{ orderId: string; totalVnd: number }> {
    const items = input.items;
    if (
      items.length === 0 ||
      items.some(
        (item) =>
          item.productId.trim() === "" ||
          !Number.isSafeInteger(item.quantity) ||
          item.quantity <= 0
      )
    ) {
      throw new OrderProblem("INVALID_ITEMS");
    }

    const priced = await this.catalog.quote(items);
    if (priced.length !== items.length) {
      throw new OrderProblem("ITEM_UNAVAILABLE");
    }

    // CatalogPort bảo đảm giá VND là số nguyên hợp lệ và
    // mỗi dòng trả về khớp chính xác với dòng yêu cầu.
    const totalVnd = priced.reduce(
      (sum, line) => sum + line.quantity * line.unitPriceVnd,
      0
    );

    const orderId = await this.orders.create({
      customerId: input.customerId,
      lines: priced,
      totalVnd,
    });

    return { orderId, totalVnd };
  }
}
~~~

Đây là ví dụ **thiết kế giao diện và luồng điều phối**, không phải mã triển khai thương mại điện tử hoàn chỉnh. Phần controller phải xác thực rồi mới cung cấp customerId; phần CatalogPort phải kiểm tra giá và tính khả dụng; phần lưu trữ phải bảo vệ tính nguyên tử. Ứng dụng thực tế cũng cần xử lý lặp yêu cầu, giới hạn số dòng hàng, quy tắc thuế/khuyến mãi, số tiền vượt miền số an toàn, thay đổi giá đồng thời và lỗi hạ tầng.

Điểm cần thấy: thay Catalog adapter từ truy vấn cơ sở dữ liệu sang gọi HTTP không đòi sửa CreateOrder nếu hợp đồng CatalogPort vẫn được giữ.

### 6.4. Phân biệt hợp đồng kiểu với hợp đồng hành vi

TypeScript giúp phát hiện thiếu trường khi biên dịch, nhưng không chứng minh được:

- Giá trả về có thực sự không âm và khớp đúng sản phẩm?
- Hai yêu cầu đồng thời có giữ cùng một mặt hàng vượt tồn kho?
- OrderRepositoryPort có ghi đơn cùng các dòng đơn nguyên tử?
- Một yêu cầu bị gửi lại có tạo đơn thứ hai?
- Người dùng A có thể xem đơn của người dùng B không?

Đó là các quy tắc **chạy lúc thực thi**, cần được hiện thực, kiểm thử và quan sát. Kiểu tĩnh là một lớp bảo vệ hữu ích, không thay thế hợp đồng hành vi.

## 7. Ranh giới tin cậy, giao dịch và đồng thời

Ranh giới không chỉ là chỗ đổi từ một module sang module khác. Có những ranh giới liên quan đến **quyền và nguồn dữ liệu**:

1. **Thiết bị người dùng → máy chủ:** mọi trường trong request là dữ liệu không tin cậy. Phải xác thực, phân quyền, kiểm tra cú pháp và kiểm tra quy tắc.
2. **Dịch vụ đặt hàng → catalog/inventory:** cần hiểu dữ liệu giá có còn hiệu lực và việc giữ tồn kho có được bảo đảm không.
3. **Logic nghiệp vụ → cơ sở dữ liệu:** cần quy định thao tác nào phải thành công hoặc thất bại cùng nhau.

Ví dụ có hai người cùng mua đơn vị hàng cuối cùng. Nếu cả hai chỉ đọc “tồn kho = 1” rồi đồng thời ghi đơn, hệ thống có thể bán quá số lượng. Một giao diện đẹp không giải quyết được lỗi này. Cần cơ chế kiểm soát đồng thời phù hợp, như cập nhật tồn kho có điều kiện trong giao dịch, khóa hợp lý hoặc một cơ chế giữ hàng có thời hạn.

Nếu việc tạo đơn và giữ tồn kho nằm ở hai dịch vụ độc lập, giao dịch SQL đơn lẻ thường không đủ bao trùm cả hai. Có thể cần quy trình với các trạng thái trung gian, thao tác bù, sự kiện và quy tắc phục hồi. Khi đó hợp đồng phải nêu trạng thái “đang xử lý” có thể quan sát được và khi nào đơn được coi là xác nhận. Không tuyên bố thao tác đã hoàn tất trong khi phần quan trọng vẫn có thể thất bại mà không được xử lý.

## 8. Idempotency và việc gửi lại yêu cầu

Trong hệ thống mạng, có trường hợp máy chủ đã tạo đơn nhưng phản hồi bị mất. Ứng dụng người dùng không biết việc tạo đơn đã thành công nên gửi lại. Nếu mỗi request đều tạo một đơn mới, người dùng bị đặt trùng.

**Idempotency** của thao tác tạo đơn có thể được thiết kế bằng khóa do máy khách cấp và cơ chế phía máy chủ:

~~~text
1. Máy khách tạo một Idempotency-Key cho thao tác đặt hàng A.
2. Máy chủ xác định phạm vi khóa (ví dụ: userId + key),
   đồng thời ghi nhận dấu vân tay nội dung request.
3. Lần đầu: chạy nghiệp vụ và lưu kết quả tương ứng với khóa.
4. Gửi lại cùng khóa + cùng nội dung: trả lại kết quả đã ghi nhận.
5. Cùng khóa + nội dung khác: trả lỗi xung đột.
~~~

Phải phối hợp **đồng thời** giữa bước giữ khóa và bước tạo đơn (chẳng hạn dùng ràng buộc duy nhất cùng một giao dịch hoặc cơ chế tương đương). Nếu chỉ kiểm tra “khóa đã tồn tại?” rồi mới ghi, hai request đến cùng lúc vẫn có thể cùng vượt qua bước kiểm tra. Hợp đồng cũng cần nêu thời gian lưu khóa, hành vi với yêu cầu đang xử lý và cách ứng xử khi lỗi xảy ra trước hoặc sau khi tạo đơn.

Không phải mọi thao tác HTTP đều có tính idempotent; việc dùng phương thức POST không tự tạo ra tính chất này. Retry chỉ an toàn khi hiểu rõ tác dụng phụ và chính sách chống trùng.

## 9. Thiết kế ranh giới đồng bộ và bất đồng bộ

Không phải mọi tương tác đều là gọi hàm có kết quả ngay.

| Kiểu giao tiếp | Ví dụ | Điều hợp đồng cần nói rõ |
| --- | --- | --- |
| **Đồng bộ trong tiến trình** | CreateOrder gọi CatalogPort trong cùng ứng dụng | Tham số, kết quả, ngoại lệ, bất biến |
| **Đồng bộ qua mạng** | Order API gọi dịch vụ tồn kho | Schema, timeout, retry, phân quyền, tính nhất quán |
| **Bất đồng bộ qua sự kiện** | OrderCreated được phát để hệ thống gửi email | Dữ liệu sự kiện, định danh, phiên bản, khả năng gửi lại, thứ tự |

Sự kiện như **OrderCreated** nên diễn tả một sự thật nghiệp vụ đã xảy ra, không phải tự ý yêu cầu mọi thành phần cùng thay đổi dữ liệu theo một cách khó kiểm soát. Bên nhận cần có khả năng xử lý **sự kiện lặp**, vì các hệ thống hàng đợi thường có thể phân phối lại thông điệp khi gặp lỗi.

Ví dụ payload sự kiện:

~~~json
{
  "eventId": "evt_402",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "occurredAt": "2026-01-10T08:00:00Z",
  "orderId": "ord_1024",
  "customerId": "cus_58"
}
~~~

Bên gửi chỉ nên công bố thông tin cần thiết, tránh phát tán dữ liệu nhạy cảm. Việc lưu đơn và phát sự kiện cần một cơ chế đáng tin cậy, ví dụ **transactional outbox**, để hạn chế tình trạng đơn đã lưu nhưng sự kiện bị mất khi tiến trình dừng đột ngột.

## 10. Thay đổi hợp đồng mà không phá người dùng hiện tại

Hợp đồng là điểm gặp nhau của các thành phần; thay đổi một bên có thể làm hỏng bên kia. Khi nhiều phiên bản ứng dụng cùng tồn tại, phải xem xét **tương thích ngược**.

Ví dụ ban đầu:

~~~json
{
  "orderId": "ord_1024",
  "status": "CREATED"
}
~~~

Nếu cần thêm trường tùy chọn:

~~~json
{
  "orderId": "ord_1024",
  "status": "CREATED",
  "estimatedDeliveryDate": "2026-01-15"
}
~~~

Việc bổ sung trường thường **có thể tương thích** nếu bên nhận chấp nhận trường không biết và trường mới thực sự tùy chọn. Không nên mặc định mọi người tiêu dùng đều chấp nhận thay đổi: một bộ giải mã đặt chế độ “từ chối trường lạ” vẫn có thể hỏng.

Thay đổi dễ gây phá vỡ hợp đồng gồm:

- Đổi tên hoặc xóa trường bắt buộc.
- Đổi đơn vị tiền từ VND sang đơn vị khác mà không thông báo.
- Đổi kiểu dữ liệu từ số sang chuỗi, hoặc thay ý nghĩa của một mã trạng thái.
- Siết chặt quy tắc đầu vào khiến yêu cầu trước đây hợp lệ nay bị từ chối.
- Thay thời điểm một sự kiện được phát, khiến bên nhận hiểu sai trạng thái.

Một quy trình thay đổi an toàn có thể gồm: ghi nhận người đang dùng hợp đồng; mở rộng hợp đồng để cùng hỗ trợ dạng cũ và mới; triển khai bên nhận trước khi bên gửi bắt đầu dùng dữ liệu mới; theo dõi; thông báo lộ trình ngừng hỗ trợ; cuối cùng loại bỏ dạng cũ theo kế hoạch. Phiên bản trong URL hoặc schemaVersion giúp phân biệt hợp đồng nhưng **không tự giải quyết** tương thích.

## 11. Kiểm thử theo từng ranh giới

Có thể kiểm thử cùng một chức năng ở nhiều mức, mỗi mức phát hiện một nhóm vấn đề.

| Mức kiểm thử | Điều cần kiểm tra | Ví dụ |
| --- | --- | --- |
| **Unit test** | Quy tắc và điều phối độc lập với hạ tầng | quantity = 0 bị từ chối; tính tổng từ giá hợp lệ |
| **Contract test** | Bên cung cấp và bên gọi hiểu cùng schema/hành vi | CatalogPort luôn trả đúng mã và số lượng; JSON có code lỗi như tài liệu |
| **Integration test** | Adapter làm việc đúng với phụ thuộc thực | Tạo đơn lưu đủ header và dòng đơn trong một transaction |
| **End-to-end test** | Toàn bộ luồng từ UI đến dữ liệu cuối | Người dùng nhấn đặt hàng, thấy đúng trạng thái đơn |
| **Concurrency/resilience test** | Tranh chấp tài nguyên, mất phản hồi, retry | Gửi hai request cùng khóa; hai đơn tranh hàng cuối cùng |

Một ví dụ kiểm thử đơn vị dùng cổng giả:

~~~ts
const fakeCatalog: CatalogPort = {
  quote: async (items) =>
    items.map((item) => ({
      ...item,
      unitPriceVnd: 99000,
    })),
};

const fakeOrders: OrderRepositoryPort = {
  create: async () => "ord_test_1",
};

const useCase = new CreateOrder(fakeCatalog, fakeOrders);

const result = await useCase.execute({
  customerId: "cus_test",
  items: [{ productId: "SKU-42", quantity: 2 }],
});

console.assert(result.orderId === "ord_test_1");
console.assert(result.totalVnd === 198000);
~~~

Bài kiểm thử chỉ chứng minh rằng **ca sử dụng** hoạt động đúng với hai cổng giả đã cung cấp. Nó không chứng minh database adapter có transaction đúng, kho có chống oversell hay API có phân quyền. Các lớp kiểm thử phải bổ sung cho nhau.

**Một cách dùng contract test:** bên tiêu thụ mô tả những yêu cầu mà họ thực sự dựa vào; bên cung cấp chạy kiểm thử để bảo đảm phiên bản mới vẫn đáp ứng. Đây là một lớp bảo vệ khi các thành phần được phát triển hoặc triển khai độc lập.

## 12. Dấu hiệu thiết kế ranh giới chưa tốt

### 12.1. Giao diện chỉ là vỏ mỏng bọc cơ sở dữ liệu

Nếu API công khai câu lệnh kiểu updateColumn(table, rowId, value), người gọi bị ràng buộc vào cấu trúc bảng và có thể vượt qua quy tắc nghiệp vụ. Hãy cung cấp thao tác theo ý định như changeShippingAddress(orderId, address) với quyền và điều kiện cụ thể.

### 12.2. Lặp quy tắc ở nhiều nơi

Nếu UI, API và dịch vụ thanh toán mỗi nơi tự tính tiền theo một thuật toán khác nhau, các kết quả dễ lệch. UI có thể hiển thị giá ước tính, nhưng cần một nguồn có thẩm quyền chốt số tiền theo chính sách và thời điểm rõ ràng.

### 12.3. Thành phần biết quá nhiều chi tiết của nhau

Nếu service A biết schema dữ liệu nội bộ của B, một thay đổi cột có thể lan sang nhiều mô-đun. Hãy đặt một hợp đồng ổn định ở ranh giới và chuyển đổi DTO sang mô hình nội bộ trong adapter.

### 12.4. Bắt mọi lỗi rồi trả thành công

Việc bắt exception và trả HTTP 200 với thông báo “thất bại” làm cho máy khách, bộ giám sát và chính sách retry khó hiểu. Phân loại lỗi, chọn trạng thái và thông điệp theo hợp đồng; không che lỗi mà hệ thống cần biết để phục hồi.

### 12.5. Chia thành quá nhiều dịch vụ quá sớm

Một lời gọi hàm trong tiến trình rẻ và dễ theo dõi hơn nhiều so với lời gọi qua mạng. Tách dịch vụ chỉ nên thực hiện khi có lợi ích cụ thể như độc lập vận hành, quy mô tải, sở hữu dữ liệu hay tốc độ thay đổi; khi đó phải tính thêm latency, lỗi mạng, triển khai và quan sát.

## 13. Quy trình thực hành khi thiết kế một thành phần

1. **Phát biểu ca sử dụng:** Ai làm gì, kết quả nào có giá trị, khi nào bị từ chối?
2. **Liệt kê quy tắc bất biến:** Điều gì bắt buộc luôn đúng về dữ liệu và hành vi?
3. **Xác định chủ sở hữu quy tắc và dữ liệu:** Thành phần nào có quyền quyết định cuối cùng?
4. **Vẽ luồng tương tác:** Ai gọi ai, dữ liệu đi qua ranh giới tin cậy nào, phần nào cần đồng bộ?
5. **Định nghĩa giao diện:** Tên thao tác, kiểu đầu vào/đầu ra, schema, đơn vị và trường bắt buộc.
6. **Viết hợp đồng hành vi:** Tiền điều kiện, hậu điều kiện, mã lỗi, quyền, timeout, retry, idempotency và tính nhất quán.
7. **Đánh giá tác động thay đổi:** Nếu thay database, thêm trường, có nhiều bản ứng dụng cùng chạy thì ai bị ảnh hưởng?
8. **Chọn kiểm thử theo rủi ro:** Unit cho quy tắc, contract cho tương thích, integration cho adapter, E2E và đồng thời cho luồng quan trọng.

Có thể dùng bảng nhỏ sau như bản nháp hợp đồng trước khi triển khai:

| Mục | Ví dụ điền |
| --- | --- |
| Hành vi | Tạo đơn hàng từ danh sách sản phẩm |
| Người gọi | Người dùng đã xác thực qua ứng dụng |
| Input | productId, quantity, Idempotency-Key |
| Output thành công | orderId, status, totalAmount, currency |
| Điều kiện | quantity > 0; sản phẩm hợp lệ; giá do máy chủ xác định |
| Lỗi | INVALID_ITEMS, ITEM_UNAVAILABLE, IDEMPOTENCY_CONFLICT |
| Quyền sở hữu | Order service tạo đơn; Catalog/Inventory cung cấp giá và khả dụng |
| Bảo đảm | Chống tạo đơn trùng theo phạm vi/tuổi thọ khóa đã công bố |
| Cần kiểm thử | Request lặp, sản phẩm hết hàng, lỗi phụ thuộc, đồng thời |

## 14. Bài tập tự luyện

**Bài 1 — Tìm ranh giới.** Một ứng dụng học tập có chức năng nộp bài, chấm điểm và gửi thông báo. Hãy đề xuất ba thành phần với trách nhiệm rõ ràng. Giải thích điểm nào cần hợp đồng đồng bộ và điểm nào thích hợp dùng sự kiện.

**Bài 2 — Hoàn thiện hợp đồng.** Cho giao diện submitAnswer(questionId, answer) trả về score. Hãy xác định: đầu vào nào hợp lệ, quyền truy cập, trường hợp người dùng nộp hai lần, điểm có thể chưa có ngay hay không và các mã lỗi phù hợp.

**Bài 3 — Tìm lỗi thiết kế.** Một API nhận JSON gồm userId, items, totalPrice và lưu nguyên trạng vào database. Hãy chỉ ra ranh giới tin cậy bị vi phạm và thiết kế lại để máy chủ có thẩm quyền xác định người dùng và số tiền.

**Bài 4 — Đánh giá tương thích.** API trả priceVnd dạng số nguyên. Nhóm phát triển đổi tên thành amount và chuyển giá trị thành chuỗi. Hãy đánh giá người dùng phiên bản cũ có thể gặp lỗi gì và đưa ra trình tự chuyển đổi an toàn.

**Bài 5 — Kiểm thử chống trùng.** Lập bộ ca kiểm thử cho hai request có cùng Idempotency-Key nhưng (a) cùng nội dung, (b) nội dung khác, (c) được gửi đồng thời, (d) lần đầu thành công nhưng mất phản hồi.

Gợi ý khi giải: hãy viết **quy tắc và quan sát mong đợi** trước khi chọn framework hoặc cơ sở dữ liệu. Một lời giải tốt giải thích được ai sở hữu quy tắc, bên gọi được bảo đảm điều gì và tình huống thất bại được biểu diễn ra sao.

## 15. Ghi nhớ

- **Giao diện** là điểm tương tác; **hợp đồng** là các cam kết tại điểm đó; **ranh giới** xác định trách nhiệm và sự phụ thuộc.
- Kiểu dữ liệu chỉ thể hiện một phần hợp đồng. Tính đúng đắn còn phụ thuộc vào điều kiện nghiệp vụ, quyền, lỗi, đồng thời và tác dụng phụ.
- Thiết kế theo hành vi và chủ sở hữu dữ liệu giúp giảm phụ thuộc vào chi tiết triển khai.
- Mọi dữ liệu đi từ phía không tin cậy vào hệ thống phải được xác thực và kiểm tra ở máy chủ.
- Hợp đồng ổn định giúp thay đổi từng thành phần; kiểm thử contract, integration và các tình huống lỗi giúp xác minh lời hứa đó.

Khi học các phần tiếp theo về cơ sở dữ liệu, hệ điều hành, mạng máy tính và hệ thống phân tán, hãy tiếp tục hỏi: **thành phần nào sở hữu trạng thái, điều gì được bảo đảm khi xảy ra lỗi và người gọi phải biết đến đâu?** Những câu hỏi này giúp nối kiến thức khoa học máy tính với thiết kế phần mềm có thể phát triển và vận hành lâu dài.
