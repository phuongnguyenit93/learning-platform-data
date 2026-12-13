# Thiết kế đầu vào và đầu ra theo dữ liệu cần trao đổi

> **Chương:** API dữ liệu  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Trọng tâm:** Bắt đầu từ thông tin người dùng hoặc hệ thống khác thực sự cần gửi và nhận; thiết kế hợp đồng dữ liệu rõ ràng, độc lập với cấu trúc lưu trữ và cách tổ chức mã nội bộ.

Một ứng dụng bán hàng có thể lưu đơn hàng bằng nhiều bảng: đơn, dòng hàng, thanh toán, giao vận, địa chỉ, lịch sử và thông tin kiểm soát gian lận. Nếu API trả nguyên object từ lớp truy cập cơ sở dữ liệu, trang danh sách đơn có thể nhận hàng trăm trường không cần thiết, trong khi ứng dụng tạo đơn lại được phép gửi những trường **chỉ server mới nên quyết định**, như tổng tiền, trạng thái thanh toán hoặc quyền sở hữu đơn.

Vấn đề không chỉ là payload lớn. API đang làm lộ **mô hình nội bộ** thành một hợp đồng công khai. Mỗi lần đổi schema database, client có thể bị ảnh hưởng; mỗi trường mới cũng có nguy cơ trở thành dữ liệu nhạy cảm bị tiết lộ hoặc dữ liệu đầu vào bị ghi trái phép.

Trong **Data-Oriented Programming (DOP)**, ta mô tả rõ dữ liệu và các phép biến đổi trên dữ liệu, giảm trạng thái dùng chung khó kiểm soát và tách xử lý khỏi mô hình lưu trữ. Với API, áp dụng tư duy đó bằng cách thiết kế **đầu vào như một yêu cầu có mục đích** và **đầu ra như một hình chiếu dữ liệu đáp ứng nhu cầu cụ thể**. Hai cấu trúc này không cần — và thường không nên — giống nhau.

Bài viết dùng ví dụ quản lý đơn hàng để minh họa từ yêu cầu sử dụng, thiết kế DTO, hợp đồng trường, TypeScript, phân trang, bảo mật, phiên bản hóa đến đo lường chi phí. Các nội dung về bố trí bộ nhớ, SoA, ECS, batch và SIMD có thể tối ưu xử lý bên trong server; chúng không quyết định trực tiếp hình dạng hợp đồng mà client nên nhận.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **API data contract**, **mô hình nghiệp vụ**, **mô hình lưu trữ** và **biểu diễn dành cho từng tác vụ**.
2. Xác định trường dữ liệu đầu vào và đầu ra từ nhu cầu sử dụng, không đơn thuần sao chép mọi thuộc tính của entity.
3. Thiết kế các hợp đồng riêng cho **tạo**, **liệt kê**, **xem chi tiết** và **thực hiện hành động** trên cùng một tài nguyên.
4. Quy định rõ ID, phạm vi định danh, kiểu số, đơn vị, ngày giờ, trạng thái, giá trị thiếu và `null`.
5. Viết validator đầu vào từ `unknown` và các hàm biến đổi từ domain model sang response DTO, không lộ trường nội bộ.
6. Hiểu rủi ro **over-fetching**, **under-fetching**, **mass assignment**, phân trang không ổn định và ghi đè cập nhật đồng thời.
7. Thiết lập chính sách lỗi, phân quyền, hiệu năng, khả năng tương thích và kiểm thử hợp đồng.

## 2. Bắt đầu từ tác vụ trao đổi, không bắt đầu từ bảng dữ liệu

Trước khi vẽ một schema API, hãy hỏi: **Ai gửi dữ liệu? Họ muốn hệ thống quyết định điều gì? Họ cần biết điều gì để hoàn thành công việc tiếp theo?**

Một sản phẩm đơn hàng có thể có bốn tác vụ:

| Tác vụ | Client cần gửi | Client cần nhận | Không cần trao đổi |
| --- | --- | --- | --- |
| **Tạo đơn** | SKU, số lượng, ID địa chỉ nhận hàng | Mã đơn mới, trạng thái, tổng tiền do server tính | Trạng thái thanh toán do client tự đặt; điểm gian lận |
| **Danh sách đơn** | Bộ lọc, giới hạn số dòng, cursor | ID, ngày tạo, trạng thái, tổng tiền, mã tiền tệ | Toàn bộ chi tiết dòng hàng, thông tin kiểm tra nội bộ |
| **Chi tiết đơn** | ID đơn trong URL | Thông tin đơn và dòng hàng được phép xem | Bản ghi SQL, khóa nội bộ, ghi chú bảo mật |
| **Yêu cầu hủy đơn** | ID đơn, lý do hoặc khóa yêu cầu nếu hợp đồng cần | Kết quả chấp nhận/từ chối và trạng thái cập nhật | Cho client gửi trực tiếp `status = "cancelled"` để ghi vào database |

Bảng này làm rõ rằng **cùng một entity có thể cần nhiều biểu diễn API**. Một endpoint liệt kê đơn có thể trả bản tóm tắt; endpoint chi tiết trả các dòng hàng; endpoint tạo đơn nhận một command chứ không nhận một bản sao hoàn chỉnh của entity.

### 2.1. Một bộ câu hỏi để thiết kế contract

Với mỗi thao tác API, nên ghi được:

- **Người gọi:** người dùng đã đăng nhập, ứng dụng đối tác hay service nội bộ?
- **Mục đích:** hiển thị, ra lệnh, đối soát, đồng bộ dữ liệu hay xử lý theo lô?
- **Trường bắt buộc:** không có trường này thì không thể thực hiện thao tác?
- **Trường tùy chọn:** thiếu trường có nghĩa gì? Server dùng mặc định nào?
- **Trường do server quyết định:** ID, trạng thái, tổng tiền, dấu thời gian, phiên bản?
- **Quan hệ dữ liệu:** cần chi tiết lồng nhau hay chỉ cần ID tham chiếu?
- **Giới hạn:** tối đa bao nhiêu dòng, độ dài chuỗi, kích thước payload và độ sâu lồng?
- **Phân quyền:** ai được đọc từng trường và sửa từng thuộc tính?
- **Thay đổi theo thời gian:** client cũ sẽ làm gì khi server bổ sung một trường hoặc trạng thái mới?

API là một **thỏa thuận giữa các bên**, không phải ảnh chụp cấu trúc hiện tại của một bảng.

## 3. Ba mô hình khác nhau: lưu trữ, nghiệp vụ và trao đổi

Xét dữ liệu đơn hàng phía server:

```typescript
type OrderRecord = Readonly<{
  tenantId: string;
  orderId: string;
  customerId: string;
  status: "pending" | "paid" | "shipped";
  version: number;
  createdAt: string;
  updatedAt: string;
  currency: "VND";
  totalMinor: bigint;
  lines: readonly Readonly<{
    lineId: string;
    sku: string;
    title: string;
    quantity: number;
    unitPriceMinor: bigint;
  }>[];
  internalRiskScore: number;
  internalNote: string | null;
}>;
```

Kiểu `OrderRecord` là một **mô hình minh họa dữ liệu nội bộ** đã được lấy và kết hợp từ nơi lưu. Nó chứa cả những thuộc tính không thuộc quyền truy cập của ứng dụng khách, ví dụ `internalRiskScore` và `internalNote`.

Nơi lưu thực tế có thể gồm bảng `orders`, `order_lines`, `payments` và `shipping_addresses`; điều đó không buộc response phải giống các bảng này.

| Tầng | Mục đích chính | Thay đổi do nguyên nhân nào? |
| --- | --- | --- |
| **Storage model** | Lưu, cập nhật, đánh chỉ mục và truy vấn | Schema, index, phân vùng dữ liệu, hiệu năng |
| **Domain model** | Biểu diễn các bất biến và quy tắc nghiệp vụ | Thay đổi quy tắc kinh doanh |
| **Input DTO** | Diễn đạt dữ liệu mà client **được phép yêu cầu** | Thay đổi use case và hợp đồng API |
| **Output DTO** | Diễn đạt dữ liệu client **được phép biết và cần sử dụng** | Thay đổi nhu cầu hiển thị/trao đổi |
| **Event/message DTO** | Biểu diễn một sự kiện hoặc dữ liệu gửi bất đồng bộ | Hợp đồng tích hợp và khả năng phát lại |

DTO (*Data Transfer Object*) ở đây chủ yếu là **cấu trúc dữ liệu trao đổi**, không chứa phương thức truy vấn database, gửi email hoặc quyết định nghiệp vụ. Adapter chuyển đổi giữa DTO và mô hình bên trong qua các hàm tường minh.

### 3.1. Vì sao không trả thẳng domain object?

```typescript
// Không nên áp dụng với bản ghi chứa thuộc tính nội bộ.
function unsafeGetOrder(order: OrderRecord) {
  return order;
}
```

Ngay cả khi hôm nay không có trường nhạy cảm, việc trả thẳng object nội bộ tạo coupling: bổ sung một trường nội bộ ngày mai có thể khiến nó xuất hiện trong response nếu framework tự tuần tự hóa object.

Ngoài ra, `bigint` trong `totalMinor` không được `JSON.stringify` mặc định hỗ trợ. Một response contract phải chọn cách biểu diễn số tiền có thể trao đổi, thay vì để đặc điểm runtime tự quyết định.

Giải pháp là **projection theo danh sách trường được phép** (*allowlist*), không sao chép tất cả rồi cố xóa vài trường bằng danh sách loại trừ.

## 4. Thiết kế đầu vào: mô tả ý định, không cho ghi tùy ý

Người mua tạo đơn hàng muốn hệ thống **đặt mua những sản phẩm này và giao đến địa chỉ tôi chọn**. Họ không có quyền quyết định đơn đã thanh toán hay tổng giá chính thức.

Vì thế, input nên là một lệnh nhỏ:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: checkout-2026-12-01-abc
```

```json
{
  "shippingAddressId": "ADDR-001",
  "items": [
    { "sku": "BOOK-1", "quantity": 2 },
    { "sku": "PEN-2", "quantity": 1 }
  ]
}
```

Những trường **không có** trong input một cách có chủ đích:

- `orderId`: server hoặc dịch vụ định danh được ủy quyền tạo.
- `customerId`: server lấy từ ngữ cảnh xác thực đã được tin cậy, không từ giá trị client tự khai.
- `tenantId`: server xác định/phê duyệt theo quyền truy cập của người gọi; không được tin dữ liệu tự chọn trong body.
- `unitPriceMinor` và `totalMinor`: server tra bảng giá và tính theo chính sách áp dụng.
- `paymentStatus`, `createdAt`, `version`: server quản lý vòng đời và trạng thái.
- `internalRiskScore`: chỉ thuộc xử lý nội bộ.

Header `Idempotency-Key` là ví dụ về cách cung cấp **khóa nhận diện một ý định tạo đơn** để thử lại khi timeout. Nó chỉ có tác dụng nếu server thực sự triển khai lưu/kiểm tra khóa cùng phạm vi người gọi và kết quả; đặt tên header tự nó không ngăn tạo đơn trùng.

### 4.1. Nhận đúng dữ liệu cần thiết, tránh dữ liệu thừa

Một API nhận nguyên `OrderRecord` rồi bỏ qua vài trường có thể vẫn nguy hiểm nếu một adapter sử dụng cơ chế ánh xạ tự động:

```typescript
// Mã minh họa thiết kế có rủi ro, không dùng trong sản phẩm.
const patch = req.body;
await database.orders.update(orderId, patch);
```

Kẻ gọi có thể gửi `customerId`, `tenantId`, `status` hoặc `internalRiskScore` và lợi dụng **mass assignment** nếu nơi lưu ghi trực tiếp các thuộc tính ấy.

Một parser đầu vào nên kiểm tra **chỉ những trường được phép**, còn hàm nghiệp vụ tạo trạng thái mới từ lệnh và dữ kiện server tin cậy.

### 4.2. Input cho thay đổi trạng thái khác input cho cập nhật thuộc tính

Thay vì nhận:

```json
{ "status": "cancelled" }
```

Có thể định nghĩa hành động nghiệp vụ:

```http
POST /v1/orders/ORD-42/cancellation-requests
Content-Type: application/json
```

```json
{
  "reasonCode": "changed_mind"
}
```

Hành động hủy là một **yêu cầu cần được đánh giá**, không phải quyền ghi trực tiếp trạng thái. Server kiểm tra tình trạng giao hàng, chính sách hoàn tiền và xung đột rồi mới xác nhận kết quả.

Một API khác có thể dùng `PATCH` kèm quy tắc chuyển trạng thái có kiểm soát; tên phương thức HTTP không thay thế bước đánh giá nghiệp vụ.

## 5. Thiết kế đầu ra: trả đúng hình chiếu mà người dùng cần

Trang **Danh sách đơn hàng** thường cần nhìn nhanh: mã đơn, trạng thái, ngày cập nhật và tổng tiền. Không cần hàng trăm dòng chi tiết của từng đơn.

```http
GET /v1/orders?limit=2 HTTP/1.1
Accept: application/json
```

```json
{
  "items": [
    {
      "orderId": "ORD-42",
      "status": "paid",
      "totalMinor": "35000",
      "currency": "VND",
      "updatedAt": "2026-12-01T09:30:00Z",
      "version": 7
    },
    {
      "orderId": "ORD-41",
      "status": "shipped",
      "totalMinor": "78000",
      "currency": "VND",
      "updatedAt": "2026-11-30T16:00:00Z",
      "version": 4
    }
  ],
  "nextCursor": null
}
```

Khi người dùng mở một đơn, API **Chi tiết đơn hàng** trả thêm các dòng:

```http
GET /v1/orders/ORD-42 HTTP/1.1
Accept: application/json
```

```json
{
  "orderId": "ORD-42",
  "status": "paid",
  "totalMinor": "35000",
  "currency": "VND",
  "updatedAt": "2026-12-01T09:30:00Z",
  "version": 7,
  "lines": [
    {
      "lineId": "LINE-1",
      "sku": "PEN-2",
      "title": "Bút",
      "quantity": 1,
      "unitPriceMinor": "10000",
      "lineTotalMinor": "10000"
    },
    {
      "lineId": "LINE-2",
      "sku": "BOOK-1",
      "title": "Sách",
      "quantity": 2,
      "unitPriceMinor": "12500",
      "lineTotalMinor": "25000"
    }
  ]
}
```

Hai response dùng chung những khái niệm đơn hàng nhưng khác **chi tiết theo nhu cầu**.

### 5.1. Over-fetching và under-fetching

- **Over-fetching:** API trả các trường không cần dùng, làm tăng kích thước payload, xử lý, thời gian truyền và rủi ro lộ dữ liệu.
- **Under-fetching:** API thiếu thông tin cần cho một tác vụ, khiến client gọi nhiều endpoint bổ sung, có thể phát sinh mẫu N+1 request.
- **Over-fetching không chỉ nằm ở JSON:** nếu server vẫn đọc toàn bộ bảng và quan hệ lớn rồi mới bỏ trường, payload nhỏ hơn nhưng chi phí truy vấn vẫn cao.
- **Under-fetching không phải lúc nào cũng xấu:** tách endpoint có thể giúp phân quyền và cache phù hợp; đánh giá trên luồng thao tác hoàn chỉnh.

Mục tiêu không phải cố đạt payload nhỏ nhất bằng mọi giá, mà là **đủ dữ liệu cho một tác vụ với chi phí, quyền truy cập và tính ổn định hợp lý**.

### 5.2. Thiết kế response theo use case không có nghĩa tạo endpoint cho từng pixel UI

Nếu mỗi thay đổi nhỏ trên giao diện buộc sinh một endpoint hoàn toàn mới, API có thể phân mảnh. Một tập projection có ý nghĩa như `OrderSummary`, `OrderDetail` và `OrderExportRow` thường dễ quản lý hơn.

Có thể dùng một lớp **Backend for Frontend (BFF)** khi web/mobile có các nhu cầu tổng hợp rất khác nhau; với một số hệ thống, GraphQL hoặc các tham số chọn trường cũng phù hợp. Tuy nhiên, quyền được đọc trường, giới hạn chi phí và kiểm soát tải vẫn phải được thực thi ở server, không giao cho client tự quyết hoàn toàn.

## 6. Hợp đồng từng trường: tên thôi chưa đủ

Một field phải có **ngữ nghĩa**, không chỉ tên và kiểu.

| Trường | Cần định nghĩa | Lỗi thường gặp |
| --- | --- | --- |
| `orderId` | ID ổn định theo phạm vi nào, có được tái sử dụng không | Chỉ số mảng hoặc khóa database cục bộ bị hiểu thành ID toàn cục |
| `quantity` | Số nguyên hay số thực, có chấp nhận 0/âm không | Nhận chuỗi `"2"` ngầm ép thành số |
| `totalMinor` | Đơn vị nhỏ nhất, tiền tệ, định dạng chuỗi | Dùng `number` không an toàn cho số lớn |
| `status` | Các trạng thái hợp lệ và ý nghĩa chính xác | Client tự suy từ chuỗi hoặc không xử lý trạng thái mới |
| `updatedAt` | Instant theo ISO 8601 có múi giờ hay ngày địa phương | So hai chuỗi giờ khác offset như hai instant khác |
| `version` | Phiên bản của snapshot nào, tăng lúc nào | Giả định version là thứ tự toàn cục giữa các entity |
| `lines` | Có thứ tự nghiệp vụ không? ID từng dòng là gì? | Dùng index làm định danh khi sắp xếp |
| `shippingAddressId` | Có thuộc về người gọi và còn dùng được không? | Chỉ kiểm tra định dạng, quên kiểm tra quyền sở hữu |

### 6.1. Định danh phải có phạm vi

Nếu mỗi tenant có một đơn `ORD-42`, khóa nghiệp vụ có thể là `(tenantId, orderId)`. Dù API cho người dùng chỉ gửi `orderId`, server **phải áp dụng phạm vi tenant và quyền truy cập từ ngữ cảnh xác thực** khi truy vấn.

Không được coi một ID khó đoán là cơ chế phân quyền. Người gọi biết ID của đơn khác vẫn không được đọc hoặc sửa đơn ấy.

### 6.2. Số tiền là dữ liệu có đơn vị và độ chính xác

Để trao đổi số tiền lớn, ví dụ dùng chuỗi nguyên `"35000"` kèm `currency: "VND"`. Phía server có thể dùng `bigint` hoặc kiểu decimal chính xác và chuyển sang chuỗi tại biên API.

Nếu hệ thống hỗ trợ USD, tiền đơn vị nhỏ có thể là cent; còn VND trong ví dụ biểu diễn đồng. Không được cộng hai `amountMinor` khác tiền tệ chỉ vì đều là số nguyên.

Một API phải xác định thêm **quy tắc làm tròn, thuế, giảm giá và thời điểm chốt giá** nếu các dữ kiện đó ảnh hưởng tổng tiền. Client chỉ nhận lại tổng tiền không có nghĩa được phép tự tính một tổng “chính thức” khác.

### 6.3. Thời gian cần phân biệt instant và ngày lịch

```json
{
  "createdAt": "2026-12-01T09:30:00Z",
  "deliveryDate": "2026-12-03"
}
```

`createdAt` là một thời điểm (*instant*) có tham chiếu múi giờ. `deliveryDate` có thể là **ngày lịch**, không có ý nghĩa một instant UTC cụ thể cho đến khi có thêm ngữ cảnh múi giờ và quy tắc giao hàng.

Không nên ép mọi ngày lịch thành timestamp UTC nếu nghiệp vụ cần giữ ngày theo địa phương; cũng không nên trả timestamp thiếu offset rồi để các client tự đoán múi giờ.

### 6.4. Thiếu trường, `null` và tập rỗng

Ba trạng thái có thể khác ý nghĩa:

```json
{}
```

```json
{ "note": null }
```

```json
{ "note": "" }
```

- **Thiếu `note`:** không cung cấp thông tin; với PATCH có thể nghĩa là giữ nguyên.
- **`note: null`:** theo hợp đồng có thể nghĩa là xóa hoặc chưa có ghi chú.
- **`note: ""`:** một chuỗi rỗng, có thể bị từ chối hoặc được xem là giá trị hợp lệ.

Với `lines`, `[]` thường nghĩa là **danh sách đã biết và rỗng**, không phải “chưa tải dữ liệu”. Nếu một trường có thể bị ẩn do phân quyền hoặc không có trong projection, cần mô tả rõ cách phân biệt với giá trị `null` thật sự.

## 7. Ví dụ TypeScript: xác thực input từ `unknown`

Phần này triển khai một validator cho yêu cầu tạo đơn trong ví dụ. Mã hoạt động theo quy tắc **được định nghĩa cụ thể**, không tự suy từ TypeScript interface khi nhận JSON.

Hợp đồng minh họa:

- Top-level chỉ chấp nhận `shippingAddressId` và `items`.
- `shippingAddressId` là mã bắt đầu bằng `ADDR-`, tiếp theo là 1–32 ký tự ASCII chữ hoa, chữ số, gạch dưới hoặc gạch ngang.
- `items` có 1–50 phần tử; mỗi phần tử chỉ có `sku` và `quantity`.
- `sku` phải là mã canonical gồm 1–40 ký tự ASCII chữ hoa, chữ số, gạch ngang hoặc gạch dưới.
- `quantity` là số nguyên an toàn từ 1 đến 100.
- Không được gửi hai dòng trùng SKU trong cùng yêu cầu (quy tắc minh họa, không phải quy tắc chung của mọi đơn hàng).
- Không chấp nhận trường lạ, để phát hiện sai chính tả và ngăn gửi nhầm các thuộc tính không được phép.

### 7.1. Kiểu lệnh và kiểu lỗi

```typescript
type CreateOrderInput = Readonly<{
  shippingAddressId: string;
  items: readonly Readonly<{
    sku: string;
    quantity: number;
  }>[];
}>;

type ApiIssue = Readonly<{
  path: string; // JSON Pointer
  code:
    | "required"
    | "invalid_type"
    | "invalid_format"
    | "out_of_range"
    | "duplicate"
    | "unknown_field";
}>;

type DecodeResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issues: readonly ApiIssue[] }>;
```

Mã lỗi mang ý nghĩa máy đọc được; UI có thể dịch chúng sang thông báo tiếng Việt, tiếng Anh hoặc ngôn ngữ khác. `path` tuân theo JSON Pointer: `/items/0/quantity` là số lượng ở dòng đầu tiên.

### 7.2. Hàm kiểm tra đầu vào

```typescript
function isRecord(
  value: unknown
): value is Record<string, unknown> {
  return (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value)
  );
}

function parseCreateOrder(
  raw: unknown
): DecodeResult<CreateOrderInput> {
  const issues: ApiIssue[] = [];

  if (!isRecord(raw)) {
    return {
      ok: false,
      issues: [{ path: "", code: "invalid_type" }],
    };
  }

  for (const key of Object.keys(raw)) {
    if (key !== "shippingAddressId" && key !== "items") {
      issues.push({
        path: "/" + key.replace(/~/g, "~0").replace(/\//g, "~1"),
        code: "unknown_field",
      });
    }
  }

  let shippingAddressId: string | undefined;

  if (raw.shippingAddressId === undefined) {
    issues.push({
      path: "/shippingAddressId",
      code: "required",
    });
  } else if (
    typeof raw.shippingAddressId !== "string"
  ) {
    issues.push({
      path: "/shippingAddressId",
      code: "invalid_type",
    });
  } else if (
    !/^ADDR-[A-Z0-9_-]{1,32}$/.test(raw.shippingAddressId)
  ) {
    issues.push({
      path: "/shippingAddressId",
      code: "invalid_format",
    });
  } else {
    shippingAddressId = raw.shippingAddressId;
  }

  const items: Array<{ sku: string; quantity: number }> = [];
  const seenSkus = new Set<string>();

  if (raw.items === undefined) {
    issues.push({ path: "/items", code: "required" });
  } else if (!Array.isArray(raw.items)) {
    issues.push({ path: "/items", code: "invalid_type" });
  } else if (raw.items.length < 1 || raw.items.length > 50) {
    issues.push({ path: "/items", code: "out_of_range" });
  } else {
    for (let i = 0; i < raw.items.length; i++) {
      const item: unknown = raw.items[i];
      const path = "/items/" + i;

      if (!isRecord(item)) {
        issues.push({ path, code: "invalid_type" });
        continue;
      }

      for (const key of Object.keys(item)) {
        if (key !== "sku" && key !== "quantity") {
          issues.push({
            path: path + "/" +
              key.replace(/~/g, "~0").replace(/\//g, "~1"),
            code: "unknown_field",
          });
        }
      }

      let sku: string | undefined;
      let quantity: number | undefined;

      if (item.sku === undefined) {
        issues.push({ path: path + "/sku", code: "required" });
      } else if (typeof item.sku !== "string") {
        issues.push({ path: path + "/sku", code: "invalid_type" });
      } else if (!/^[A-Z0-9_-]{1,40}$/.test(item.sku)) {
        issues.push({ path: path + "/sku", code: "invalid_format" });
      } else {
        sku = item.sku;
      }

      if (item.quantity === undefined) {
        issues.push({
          path: path + "/quantity", code: "required",
        });
      } else if (
        typeof item.quantity !== "number" ||
        !Number.isSafeInteger(item.quantity)
      ) {
        issues.push({
          path: path + "/quantity", code: "invalid_type",
        });
      } else if (item.quantity < 1 || item.quantity > 100) {
        issues.push({
          path: path + "/quantity", code: "out_of_range",
        });
      } else {
        quantity = item.quantity as number;
      }

      if (sku !== undefined) {
        if (seenSkus.has(sku)) {
          issues.push({
            path: path + "/sku", code: "duplicate",
          });
        }
        seenSkus.add(sku);
      }

      if (sku !== undefined && quantity !== undefined) {
        items.push({ sku, quantity });
      }
    }
  }

  if (
    issues.length > 0 ||
    shippingAddressId === undefined
  ) {
    return { ok: false, issues };
  }

  return {
    ok: true,
    value: { shippingAddressId, items },
  };
}
```

Hàm chỉ trả một `CreateOrderInput` hoàn chỉnh khi toàn bộ kiểm tra đạt yêu cầu. Các biến và mảng thay đổi **cục bộ** được phép sử dụng để tích lũy lỗi; chúng không sửa object đầu vào.

Bước parser giải quyết **hợp đồng hình dạng dữ liệu**, không kiểm tra quyền sử dụng địa chỉ hay giá sản phẩm. Sau khi parse thành công, application service phải xác nhận `shippingAddressId` thuộc người dùng được xác thực, tra giá từ server và thực thi nghiệp vụ với transaction thích hợp.

**Lưu ý bảo vệ tài nguyên:** giới hạn 50 phần tử được kiểm tra trước vòng lặp. Trong một API thực tế, web server còn phải giới hạn kích thước HTTP body, độ sâu JSON và thời gian xử lý để tránh yêu cầu quá lớn hoặc độc hại.

### 7.3. Một yêu cầu có lỗi

```typescript
const invalid = parseCreateOrder({
  shippingAddressId: "OTHER-1",
  status: "paid",
  items: [
    { sku: "BOOK-1", quantity: 0 },
    { sku: "BOOK-1", quantity: 2 },
  ],
});

if (!invalid.ok) {
  console.log(invalid.issues);
}
```

Các lỗi dự kiến gồm:

| Path | Code | Ý nghĩa |
| --- | --- | --- |
| `/status` | `unknown_field` | Client không được gửi trạng thái đơn |
| `/shippingAddressId` | `invalid_format` | Không đúng hợp đồng ID |
| `/items/0/quantity` | `out_of_range` | Số lượng không thuộc khoảng 1–100 |
| `/items/1/sku` | `duplicate` | SKU xuất hiện lần thứ hai |

Dữ liệu lỗi có thể được xuất dưới dạng response 400 hoặc 422 theo hợp đồng API. Không nên đưa nguyên body hoặc thông tin xác thực vào phản hồi và log lỗi chỉ để tiện gỡ lỗi.

## 8. Ví dụ TypeScript: projection cho response

Từ mô hình nội bộ ở phần 3, ta tạo hai kiểu đầu ra có mục đích rõ ràng.

### 8.1. Tóm tắt đơn hàng

```typescript
type OrderSummaryDto = Readonly<{
  orderId: string;
  status: "pending" | "paid" | "shipped";
  totalMinor: string;
  currency: "VND";
  updatedAt: string;
  version: number;
}>;

function projectOrderSummary(
  order: OrderRecord
): OrderSummaryDto {
  return {
    orderId: order.orderId,
    status: order.status,
    totalMinor: order.totalMinor.toString(10),
    currency: order.currency,
    updatedAt: order.updatedAt,
    version: order.version,
  };
}
```

Hàm chỉ chọn các trường được liệt kê và đổi `bigint` thành chuỗi. Nó **không trả** `customerId`, `tenantId`, `internalRiskScore` hoặc `internalNote`.

Trong hệ thống nhiều tenant, việc không hiện `tenantId` trong response **không làm mất yêu cầu kiểm tra quyền đọc**. Adapter lấy đơn hàng theo phạm vi tenant đã xác thực trước khi gọi hàm projection.

### 8.2. Chi tiết đơn hàng

```typescript
type OrderLineDto = Readonly<{
  lineId: string;
  sku: string;
  title: string;
  quantity: number;
  unitPriceMinor: string;
  lineTotalMinor: string;
}>;

type OrderDetailDto = Readonly<OrderSummaryDto & {
  lines: readonly OrderLineDto[];
}>;

function projectOrderDetail(
  order: OrderRecord
): OrderDetailDto {
  const lines: OrderLineDto[] = order.lines.map((line) => ({
    lineId: line.lineId,
    sku: line.sku,
    title: line.title,
    quantity: line.quantity,
    unitPriceMinor: line.unitPriceMinor.toString(10),
    lineTotalMinor:
      (line.unitPriceMinor * BigInt(line.quantity)).toString(10),
  }));

  return {
    ...projectOrderSummary(order),
    lines,
  };
}
```

Hai projection là **hàm biến đổi dữ liệu**, không truy cập mạng hoặc database. Với cùng `OrderRecord` bất biến theo hợp đồng, chúng trả cùng giá trị đầu ra.

Mã giả định mọi dòng và tổng đơn đã được tính **đúng theo chính sách giá của sản phẩm**. Trong hệ thống thực tế, thành tiền có thể gồm chiết khấu, thuế, làm tròn, giá theo thời điểm mua và phụ phí; khi đó cần lấy **thành tiền chính thức đã được ghi nhận**, không tự thay thế bằng `quantity × unitPrice` nếu công thức đó không đúng hợp đồng. Ví dụ cố ý dùng quy tắc tiền đơn giản để tập trung vào cấu trúc API.

### 8.3. Thử kiểm tra dữ liệu trả ra

```typescript
import { strict as assert } from "node:assert";

const order: OrderRecord = {
  tenantId: "SHOP-A",
  orderId: "ORD-42",
  customerId: "CUST-7",
  status: "paid",
  version: 7,
  createdAt: "2026-12-01T08:00:00Z",
  updatedAt: "2026-12-01T09:30:00Z",
  currency: "VND",
  totalMinor: 35000n,
  lines: [
    {
      lineId: "LINE-1",
      sku: "PEN-2",
      title: "Bút",
      quantity: 1,
      unitPriceMinor: 10000n,
    },
    {
      lineId: "LINE-2",
      sku: "BOOK-1",
      title: "Sách",
      quantity: 2,
      unitPriceMinor: 12500n,
    },
  ],
  internalRiskScore: 0.12,
  internalNote: "Dữ liệu nội bộ",
};

const summary = projectOrderSummary(order);
const detail = projectOrderDetail(order);

assert.equal(summary.orderId, "ORD-42");
assert.equal(summary.totalMinor, "35000");
assert.equal("internalRiskScore" in summary, false);
assert.equal("customerId" in summary, false);
assert.equal("lines" in summary, false);

assert.equal(detail.lines.length, 2);
assert.equal(detail.lines[1].lineTotalMinor, "25000");
assert.equal("internalNote" in detail, false);

JSON.stringify(summary); // tuần tự hóa được
JSON.stringify(detail);  // không chứa bigint
```

Đầu ra đã chọn chỉ những trường cần trao đổi. Đây là cách dùng **allowlist theo contract**; không nên chuyển sang `{ ...order }` rồi cố xóa `internalNote` vì bất kỳ trường nội bộ mới nào cũng có thể bị lộ ngoài dự kiến.

## 9. Thiết kế luồng ứng dụng quanh các chuyển đổi dữ liệu

Một request có thể đi qua các bước:

```mermaid
flowchart TD
    A["Client gửi JSON tạo đơn"] --> B["Parse + validate Input DTO"]
    B --> C{"Hợp đồng hợp lệ?"}
    C -->|Không| X["Trả issues theo path/code"]
    C -->|Có| D["Lấy identity đã xác thực"]
    D --> E["Tra địa chỉ, catalog giá, chính sách"]
    E --> F["Hàm quyết định nghiệp vụ"]
    F --> G{"Chấp nhận?"}
    G -->|Không| Y["Trả lý do nghiệp vụ"]
    G -->|Có| H["Ghi transaction và kiểm soát trùng"]
    H --> I["Tạo response DTO từ dữ liệu đã chấp nhận"]
    I --> J["Trả HTTP response"]
```

**Tách trách nhiệm**:

- **Parser/validator:** dữ liệu có đúng cấu trúc và giới hạn hợp đồng không?
- **Authentication/authorization:** người gọi là ai, được truy cập và tác động lên dữ liệu nào?
- **Use case/domain:** lệnh này có hợp lệ theo trạng thái và chính sách hiện tại không?
- **Persistence/I/O:** đọc, ghi, gọi dịch vụ ngoài và xử lý xung đột ra sao?
- **Projection/serializer:** trong dữ liệu đã được phép trả, client cần nhận những trường gì và ở định dạng nào?

Ví dụ parser và projection dùng TypeScript là những hàm có thể kiểm thử **không cần database**. Nhưng vẫn cần kiểm thử tích hợp cho ranh giới xác thực, truy vấn theo tenant, transaction và trình serializer thực tế.

## 10. Danh sách lớn: lọc, sắp xếp và phân trang là hợp đồng

Khi tài nguyên có hàng triệu bản ghi, một API `GET /orders` trả toàn bộ dữ liệu không phù hợp. Thay vào đó nên định nghĩa bộ lọc, giới hạn và thứ tự ổn định:

```http
GET /v1/orders?status=paid&limit=20&cursor=opaque-value
```

Một response ví dụ:

```json
{
  "items": [
    {
      "orderId": "ORD-42",
      "status": "paid",
      "totalMinor": "35000",
      "currency": "VND",
      "updatedAt": "2026-12-01T09:30:00Z",
      "version": 7
    }
  ],
  "nextCursor": "opaque-next-page-token"
}
```

**Các quyết định cần ghi rõ**: `limit` tối thiểu/tối đa, mặc định, tập trạng thái được lọc, tiêu chí sắp xếp, ngữ nghĩa `nextCursor = null` và cách xử lý cursor hết hạn.

### 10.1. Vì sao cần thứ tự có khóa phá hòa?

Nếu sắp xếp chỉ theo `createdAt DESC`, nhiều đơn có thể cùng timestamp. Khi chuyển trang, hệ thống không có thứ tự toàn phần rõ ràng và có thể lặp hoặc bỏ sót bản ghi.

Có thể chọn:

```text
ORDER BY createdAt DESC, orderId DESC
```

với điều kiện `orderId` duy nhất **trong phạm vi tenant** đang truy vấn và `createdAt` được quản lý đúng. Cursor có thể lưu bộ khóa `(createdAt, orderId)` của bản ghi cuối trang, kết hợp các bộ lọc đã áp dụng.

Nếu sắp xếp theo `updatedAt`, việc bản ghi tiếp tục cập nhật có thể làm nó chuyển vị trí giữa các trang. **Cursor pagination không tự tạo một snapshot bất biến**; nếu sản phẩm yêu cầu duyệt toàn bộ một tập kết quả cố định, cần thêm cơ chế snapshot/phiên bản truy vấn theo khả năng kho dữ liệu.

### 10.2. Không tin cursor client tự tạo

Cursor nên được coi là **opaque** đối với client. Server phải kiểm tra cú pháp, hạn sử dụng, quyền truy cập, bộ lọc và tính toàn vẹn (ví dụ bằng chữ ký hoặc token lưu server-side) để không cho người dùng tự sửa cursor nhằm vượt phạm vi dữ liệu.

Cursor cũng không phải lý do bỏ qua xác thực và phân quyền của từng request tiếp theo.

### 10.3. Tránh API phân trang nhưng truy vấn toàn bộ

Nếu server đọc hàng triệu dòng vào bộ nhớ, sắp xếp rồi lấy 20 dòng cuối cùng, response tuy nhỏ nhưng chi phí vẫn rất lớn. Thiết kế data-oriented liên kết **hợp đồng trao đổi** với **kế hoạch truy cập dữ liệu**: chọn các trường cần thiết, lọc theo phạm vi và đẩy limit/ordering xuống nơi lưu khi phù hợp, có index hỗ trợ.

Không tự suy ra rằng keyset pagination luôn tối ưu hơn offset trong mọi tình huống: workload, độ ổn định thứ tự, loại bộ lọc và hệ quản trị dữ liệu quyết định chi phí thực tế.

## 11. Quan hệ lồng nhau, ID tham chiếu và nguy cơ N+1

Giả sử mỗi đơn có 20 dòng và mỗi dòng tham chiếu đến catalog sản phẩm. API có thể chọn:

1. **Trả ID:** mỗi dòng chỉ có `sku` hoặc `productId`, client có thể tải chi tiết ở nơi khác.
2. **Trả snapshot cần hiển thị:** kèm `title` và giá tại thời điểm mua, để trang chi tiết không phải truy vấn catalog cho từng dòng.
3. **Trả dữ liệu quan hệ đầy đủ:** chỉ khi use case thực sự cần, có giới hạn kích thước và phân quyền từng phần.

Một ví dụ cần suy nghĩ: nếu tên sản phẩm hiện tại đổi từ “Sách A” thành “Sách B”, hóa đơn cũ nên hiển thị tên hiện tại hay **tên tại thời điểm mua**? Đây là quyết định **ngữ nghĩa của dữ liệu**, không chỉ cách chọn JOIN.

Nếu trang chi tiết cần tên sản phẩm ở thời điểm mua, có thể lưu một snapshot `titleAtPurchase` trong dòng đơn. Nếu chỉ cần tên catalog hiện tại, truy vấn theo ID có thể phù hợp nhưng cần chiến lược batch/load để tránh gọi một truy vấn cho mỗi dòng.

**N+1** có thể xuất hiện cả ở client (một request danh sách cộng N request chi tiết) lẫn server (một query đơn cộng N query dòng/catalog). Cần đo trọn luồng và tổ chức tải dữ liệu hợp lý.

### 11.1. Sắp xếp theo dòng hay theo khóa?

Nếu danh sách dòng đơn là thứ tự người mua đã nhập, cần có `position` hoặc khóa thứ tự nghiệp vụ. Nếu thứ tự không mang nghĩa, có thể trả theo `lineId` để ổn định. **Không dùng chỉ số array làm định danh** nếu danh sách có thể lọc, thêm, xóa hoặc sắp xếp.

Quy tắc được áp dụng ở cả response API và kho lưu trữ: ID dòng phải đủ ổn định cho thao tác sửa đúng dòng sau khi client sắp xếp.

## 12. Thay đổi dữ liệu một phần: `PATCH`, thiếu trường và `null`

Một API cập nhật ghi chú của đơn có thể nhận:

```json
{ "note": "Gọi trước khi giao" }
```

Nhưng ý nghĩa của hai payload sau phải được xác định trước:

```json
{}
```

```json
{ "note": null }
```

Một hợp đồng phổ biến cho **partial update riêng của sản phẩm** là:

- Thiếu `note`: **không thay đổi** ghi chú.
- Có `note: null`: **xóa** ghi chú.
- Có `note: "..."`: **đặt** ghi chú mới theo quy tắc độ dài.

Đây là chính sách minh họa, không phải cách diễn giải bắt buộc cho mọi loại `PATCH`. Nếu chọn JSON Merge Patch hay JSON Patch, phải tuân theo ngữ nghĩa của định dạng patch đã công bố, gồm hành vi của `null` và thao tác với mảng.

### 12.1. Không để cấu trúc patch phá quy tắc nghiệp vụ

Một endpoint cập nhật ghi chú không nên cho người dùng gửi thêm `totalMinor` hay `status` rồi ghi thẳng vào database. Parser của endpoint chỉ nhận **các trường được phép sửa**, còn service kiểm tra quyền và trạng thái.

Đối với thay đổi trạng thái quan trọng như thanh toán, hoàn tiền hoặc hủy đơn, một command có tên rõ thường dễ kiểm soát quy tắc chuyển trạng thái hơn kiểu patch tự do.

## 13. Cập nhật đồng thời: phân biệt response version với quyền ghi

API có thể trả:

```json
{
  "orderId": "ORD-42",
  "status": "paid",
  "version": 7
}
```

Nếu client dùng snapshot cũ để sửa ghi chú trong khi server đã cập nhật đơn lên phiên bản 8, việc ghi không điều kiện có thể làm mất thay đổi hoặc áp dụng lệnh trên trạng thái không còn hợp lệ.

Có thể triển khai **optimistic concurrency control**:

```text
Client đọc version=7
Client gửi yêu cầu cập nhật cùng expectedVersion=7
Server thử UPDATE ... WHERE orderId=? AND version=7
  thành công → ghi version=8
  không khớp → trả conflict / yêu cầu đọc lại
```

Nếu API dùng điều kiện HTTP `If-Match`, cần tạo và kiểm tra ETag theo ngữ nghĩa **biểu diễn tài nguyên** phù hợp với HTTP, thay vì cho rằng cột `version` trong database đương nhiên là một ETag hoàn chỉnh cho mọi dạng response. Với precondition thất bại, `412 Precondition Failed` thường phù hợp; với hợp đồng version tự định nghĩa, một API có thể dùng `409 Conflict` theo chính sách của nó.

**Lưu ý:** Hàm projection thuần và DTO bất biến không tự ngăn được *lost update*. Cần điều kiện ghi và transaction ở nơi lưu.

### 13.1. Idempotency không đồng nghĩa với optimistic concurrency

- **Optimistic concurrency:** phát hiện dữ liệu đã thay đổi kể từ khi người gọi đọc.
- **Idempotency key:** nhận diện lần thử lại của **cùng một ý định** để tránh thực hiện tác dụng phụ lặp lại.
- **Transaction:** kiểm soát tính nguyên tử và nhất quán của các thay đổi lưu trữ.

Một API tạo đơn dùng `Idempotency-Key` vẫn có thể cần transaction và ràng buộc duy nhất ở database; một API cập nhật dùng `expectedVersion` vẫn có thể cần idempotency nếu tích hợp dịch vụ ngoài. Không có một trường duy nhất tự giải quyết mọi vấn đề đồng thời.

## 14. Lỗi API cũng là dữ liệu trao đổi

Một response lỗi nên có cấu trúc ổn định, ví dụ:

```json
{
  "type": "validation_error",
  "requestId": "req-example-42",
  "issues": [
    {
      "path": "/items/0/quantity",
      "code": "out_of_range",
      "params": { "min": 1, "max": 100 }
    }
  ]
}
```

Mục tiêu là để client biết **sai ở trường nào** và **sai theo mã lỗi nào**, thay vì phải phân tích thông báo văn bản bằng một ngôn ngữ cố định.

Ngoài validation, có thể cần các loại lỗi riêng:

| Loại | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **Dữ liệu đầu vào sai** | `/items/0/quantity` không hợp lệ | Sửa input trước khi gửi lại |
| **Không được phép** | Không có quyền xem đơn của tenant khác | Từ chối, không tiết lộ dữ liệu nhạy cảm |
| **Không tồn tại** | ID đơn không tìm thấy trong phạm vi được phép | Trả not-found theo chính sách bảo mật |
| **Xung đột nghiệp vụ** | Đơn đã giao, không thể hủy | Trả mã từ chối có ý nghĩa |
| **Xung đột phiên bản** | `expectedVersion` cũ | Đọc lại, giải quyết xung đột hoặc thử lại có kiểm soát |
| **Hạ tầng không khả dụng** | Database timeout | Chính sách retry và quan sát riêng |

Không nên biến mọi exception nội bộ thành lỗi trường input; lỗi hạ tầng không được “đổ lỗi” cho khách hàng. Đồng thời, không trả stack trace, khóa bí mật hay nguyên SQL trong response.

## 15. Bảo mật nằm trong hình dạng và luồng dữ liệu

### 15.1. Quy tắc đầu tiên: projection chỉ trả dữ liệu được phép

Một response DTO cần được thiết kế với **danh sách trường được phép công bố**, không bằng cách lấy nguyên entity rồi xóa vài trường nhạy cảm. Điều này đặc biệt quan trọng với các object liên kết có thể phát triển thêm thuộc tính trong tương lai.

### 15.2. Quy tắc thứ hai: phân quyền trước và trong truy vấn

Một người dùng không được phép xem đơn của người khác dù chỉ yêu cầu các trường `orderId` và `totalMinor`. Nên ràng buộc truy vấn theo identity/tenant đã xác thực và kiểm tra quyền ở server.

Không chấp nhận:

```text
GET /orders/ORD-42?tenantId=SHOP-B
```

rồi coi `tenantId` do client gửi là bằng chứng được đọc dữ liệu `SHOP-B`. Tham số client chỉ có thể là **yêu cầu chọn phạm vi**; server phải xác thực người dùng được phép chọn phạm vi đó.

### 15.3. Quy tắc thứ ba: không để client tự quyết giá trị server-owned

Các trường như `ownerId`, `paidAt`, `approvedBy`, `riskScore` hoặc `totalMinor` thường phải do server hoặc nguồn tin cậy xác lập. Bên gửi không được biến chúng thành dữ liệu được ghi trực tiếp chỉ vì có thuộc tính trong JSON.

### 15.4. Tránh đưa thông tin bí mật vào lỗi và telemetry

Đường dẫn lỗi có thể an toàn hơn việc echo nguyên giá trị, nhưng ngay cả một key động cũng có thể chứa nội dung nhạy cảm. Log nên dùng request/correlation ID, mã lỗi và path được kiểm soát; không ghi mật khẩu, token hoặc nội dung thanh toán đầy đủ.

**Bảo mật không chỉ nằm ở schema:** cần xác thực, phân quyền, giới hạn tài nguyên, kiểm soát nghiệp vụ và kiểm thử ở cả API lẫn adapter lưu trữ.

## 16. API trao đổi dữ liệu và bố trí dữ liệu trong bộ nhớ là hai bài toán khác nhau

DOP liên quan cả **hợp đồng và biến đổi dữ liệu** lẫn **bố trí và xử lý dữ liệu theo phần cứng**. Nhưng không nên để cấu trúc tối ưu CPU quyết định trực tiếp schema công khai.

Ví dụ một service phân tích lưu dữ liệu dạng **Structure of Arrays (SoA)**:

```text
orderIds:       ["ORD-1", "ORD-2", "ORD-3"]
totalsMinor:    [10000,    20000,   30000]
statusCodes:    [1,        2,       1]
```

Server có thể duyệt các mảng liên tiếp theo batch, sử dụng typed array và tối ưu cache/SIMD khi workload phù hợp. Nhưng một client cần danh sách đơn hàng có thể nhận:

```json
{
  "items": [
    {
      "orderId": "ORD-1",
      "totalMinor": "10000",
      "currency": "VND",
      "status": "paid"
    }
  ]
}
```

**Không cần để client biết** `statusCodes = 1` nghĩa là `paid` theo bảng mã nội bộ, hoặc rằng server lưu thông tin ở ba mảng tách biệt. Adapter chuyển đổi từ dữ liệu xử lý hiệu năng cao sang hợp đồng trao đổi dễ hiểu.

Trong các API đặc thù trao đổi dữ liệu lớn giữa những hệ thống đã thống nhất schema nhị phân (ví dụ dữ liệu cột), một format theo cột có thể là lựa chọn đúng. Nhưng vẫn cần thỏa thuận về **kiểu dữ liệu, phiên bản schema, ID, thứ tự, đơn vị, quyền truy cập và tương thích**; định dạng tối ưu bộ nhớ không thay các yêu cầu đó.

### 16.1. Batch API có thể giảm chi phí nhiều lượt gọi

Thay vì gọi chi tiết 200 đơn bằng 200 request riêng, có thể cân nhắc endpoint hỗ trợ truy vấn nhiều ID một lúc, ví dụ một yêu cầu có mảng `orderIds` và trả kết quả được gắn ID rõ ràng.

Khi đó cần quy định:

- Số ID tối đa của một batch.
- Có giữ thứ tự đầu vào không, hay luôn trả theo khóa?
- ID trùng được xử lý thế nào?
- Một ID không tồn tại hoặc không có quyền xem khiến cả batch lỗi hay chỉ mục đó lỗi?
- Phản hồi có cần phân biệt thành công từng mục với lỗi từng mục không?

**Đừng dùng chỉ số trong mảng response làm cách duy nhất ghép lại kết quả**, nhất là khi server được phép lọc mục không tồn tại hoặc xử lý song song. Gắn ID vào từng phần tử hoặc công bố quy tắc thứ tự rõ ràng.

## 17. Tiến hóa hợp đồng mà không làm hỏng client

API không đứng yên: có trạng thái mới, nhu cầu trường mới và thay đổi quy tắc nghiệp vụ. Cần suy nghĩ về **tương thích**, không chỉ thêm số `v2` vào URL.

### 17.1. Những thay đổi thường dễ tương thích hơn

- Bổ sung một trường **tùy chọn trong response** nếu client được yêu cầu bỏ qua các trường không biết.
- Bổ sung endpoint/projection mới mà không thay đổi ý nghĩa endpoint hiện tại.
- Bổ sung bộ lọc tùy chọn với giá trị mặc định giữ nguyên hành vi cũ.
- Thêm metadata không ảnh hưởng cách hiểu các trường đã tồn tại.

### 17.2. Những thay đổi có nguy cơ phá vỡ hợp đồng

- Đổi `totalMinor` từ chuỗi sang số thực.
- Đổi `orderId` sang một khóa mang phạm vi khác mà không chuyển đổi tương thích.
- Đổi `status = "paid"` từ “thanh toán thành công” sang “đã bắt đầu thanh toán”.
- Đổi ý nghĩa `null` hoặc thiếu trường trong PATCH.
- Bỏ trường bắt buộc mà client đang dùng.
- Bổ sung giá trị enum mới khi client cũ giả định **tập giá trị đóng** và không xử lý trường hợp lạ.
- Thay đổi thứ tự danh sách vốn được hợp đồng xác định.

Việc bổ sung enum mới **không phải lúc nào cũng an toàn**. Nếu client dùng chuyển nhánh đầy đủ và không có hành vi dự phòng, trạng thái mới có thể làm lỗi hiển thị hoặc logic.

### 17.3. Version ở những cấp khác nhau

- **API version:** phiên bản contract trao đổi, ví dụ `/v1`.
- **Schema version:** cấu trúc một payload hoặc event.
- **Entity version/revision:** bản ghi đã thay đổi bao nhiêu lần theo hợp đồng.
- **Policy version:** quy tắc giá, thuế hoặc vận chuyển đã dùng.

Những version này **không đồng nghĩa**. Một API `/v1/orders` có thể trả entity `version = 7`, và giá đơn được tính bằng `pricingPolicyVersion = "2026-12"`.

Khi yêu cầu kiểm toán hoặc tái hiện quyết định, cần lưu đủ dữ kiện và phiên bản chính sách có ảnh hưởng, không chỉ ghi số API version.

## 18. REST, GraphQL và dữ liệu theo sự kiện: chọn theo nhu cầu

Cùng một tập use case có thể được xây bằng nhiều phong cách giao tiếp:

| Cách tiếp cận | Điểm mạnh khi phù hợp | Điều cần kiểm soát |
| --- | --- | --- |
| **REST/HTTP resource-oriented** | Tài nguyên và thao tác rõ, phù hợp HTTP cache/conditional request | Projection, endpoint tổng hợp, phân trang và không lộ storage model |
| **GraphQL** | Client chọn một tập trường, dễ tổng hợp một số quan hệ | Phân quyền theo trường, độ sâu/chi phí query, N+1, caching và schema evolution |
| **RPC/gRPC** | Hợp đồng request/response tường minh, định dạng có cấu trúc, thường thích hợp service-to-service | Phiên bản schema, deadline, retry và tương thích client |
| **Event/message API** | Thông báo sự kiện và tích hợp bất đồng bộ | Idempotency, thứ tự, schema version, giao nhận lặp và tiến trình khôi phục |
| **Batch/columnar data interface** | Phù hợp trao đổi/tính toán lượng dữ liệu lớn | Kích thước, mô tả schema, quyền truy cập và khả năng tương tác |

Không có lựa chọn nào tự động biến một contract kém thành tốt. Dù công nghệ là gì, cần xác định **người gửi có quyền cung cấp dữ liệu nào, người nhận cần thông tin gì, lỗi có ý nghĩa ra sao và quy tắc nhất quán nào được bảo đảm**.

## 19. Kiểm thử hợp đồng đầu vào và đầu ra

Một API có thể hoạt động đúng ở unit test domain nhưng vẫn lỗi khi dữ liệu qua mạng: chuỗi tiền bị biến thành số, thuộc tính nhạy cảm lọt response, thứ tự phân trang không ổn định hoặc parser chấp nhận trường không hợp lệ.

### 19.1. Test validator theo ranh giới dữ liệu

```typescript
import { strict as assert } from "node:assert";

const good = parseCreateOrder({
  shippingAddressId: "ADDR-001",
  items: [
    { sku: "BOOK-1", quantity: 2 },
    { sku: "PEN-2", quantity: 1 },
  ],
});

assert.equal(good.ok, true);

const bad = parseCreateOrder({
  shippingAddressId: "ADDR-001",
  status: "paid",
  items: [{ sku: "BOOK-1", quantity: 0 }],
});

assert.equal(bad.ok, false);
if (!bad.ok) {
  const codes = bad.issues.map(
    (issue) => issue.path + ":" + issue.code
  );
  assert.ok(codes.includes("/status:unknown_field"));
  assert.ok(codes.includes("/items/0/quantity:out_of_range"));
}
```

Bộ kiểm thử cũng nên bao gồm: input `null`, mảng thay object, thiếu `shippingAddressId`, 51 dòng hàng, SKU trùng, Unicode trong mã, số âm, số thập phân và `Number.MAX_SAFE_INTEGER` vượt quy tắc nghiệp vụ.

### 19.2. Test projection không rò dữ liệu

```typescript
const output = projectOrderDetail(order);

assert.equal("internalRiskScore" in output, false);
assert.equal("internalNote" in output, false);
assert.equal("customerId" in output, false);
assert.equal("tenantId" in output, false);
assert.equal(output.totalMinor, "35000");

const serialized = JSON.stringify(output);
assert.equal(serialized.includes("internalRiskScore"), false);
```

Không nên kiểm tra bảo mật chỉ bằng tìm chuỗi trong JSON; cách tiếp cận mạnh hơn là kiểm tra **tập khóa được phép** ở mọi cấp của DTO và thực hiện kiểm thử phân quyền qua API thật.

### 19.3. Test toàn tuyến

Ngoài unit test, cần kiểm thử tích hợp hoặc hợp đồng:

- User `A` không đọc/sửa được đơn thuộc user hoặc tenant `B`.
- Endpoint tạo đơn không chấp nhận client tự gửi `status` hoặc `totalMinor`.
- Hai lần thử lại cùng idempotency key có kết quả theo hợp đồng, không tạo hai đơn trái phép.
- Conditional update khi version đã cũ trả xung đột thay vì ghi đè.
- Phân trang với cùng bộ lọc và dữ liệu ổn định không tự lặp/bỏ sót bản ghi.
- Response thực tế được serialize chính xác với số tiền lớn, timestamp và enum.
- Client không nhận các trường nội bộ mới được thêm vào mô hình lưu trữ.
- Lỗi hạ tầng không trả stack trace hoặc dữ liệu người dùng nhạy cảm.

Các kiểm thử này xác nhận **ràng buộc tại biên**, nơi lỗi hợp đồng thường biểu hiện rõ nhất.

## 20. Đo hiệu năng dựa trên tác vụ thay vì một response riêng lẻ

Để biết hợp đồng nào phù hợp, đo **toàn bộ một hành động của người dùng**, không chỉ kích thước của một JSON:

| Chỉ số | Câu hỏi |
| --- | --- |
| **Số request mỗi tác vụ** | Trang danh sách cần một request hay N+1 request? |
| **Dung lượng dữ liệu truyền** | Có các trường, hình ảnh, chi tiết không cần thiết? |
| **Độ trễ p50/p95/p99** | Người dùng ở điều kiện mạng thực tế có phải đợi lâu? |
| **Số query và dữ liệu đọc từ storage** | Có đọc toàn bộ rồi mới chọn 20 dòng? |
| **CPU/heap allocation** | Projection, serializer, parse và batch gây cấp phát thế nào? |
| **Cache hit ratio / staleness** | Response cache có đúng quyền và thời điểm dữ liệu không? |
| **Lỗi, timeout, retry** | Client gửi lại nhiều lần có tạo dữ liệu trùng? |
| **Khả năng mở rộng schema** | Thêm một nhu cầu mới có buộc phá vỡ contract cũ? |

Định nghĩa bộ đo theo workload đại diện: trang danh sách 20 dòng, đơn chi tiết 100 dòng, batch 200 ID hoặc một người dùng mạng chậm. So sánh lựa chọn projection với các tác động đến CPU, băng thông, bảo mật và độ phức tạp của client.

**Không nên tối ưu theo slogan “ít byte nhất là tốt nhất”**. Một response nhỏ đến mức client phải gửi 30 request bổ sung có thể tốn thời gian và tài nguyên hơn một response có cấu trúc phù hợp cho use case.

## 21. Những nhầm lẫn thường gặp

**“Một entity nội bộ thì nên có một kiểu JSON chung cho mọi endpoint.”** Không. Input tạo đơn, danh sách và chi tiết có mục đích khác nhau; dùng chung nguyên cấu trúc sẽ làm tăng coupling.

**“Chỉ cần giấu nút trên UI là người dùng không sửa được trường đó.”** Không. Client có thể tự gửi request. Server phải validate danh sách trường được phép và kiểm tra quyền.

**“Trả ít trường thì đã tối ưu truy vấn.”** Chưa chắc. Nếu server đọc toàn bộ object và quan hệ rồi mới bỏ trường, chi phí storage/CPU vẫn lớn.

**“Một ID khó đoán là đủ bảo vệ tài nguyên.”** Không. Cần xác thực, phân quyền và truy vấn có phạm vi.

**“Số tiền là số nên cứ dùng JavaScript `number`.”** Không phải luôn an toàn. Cần biểu diễn chính xác, đơn vị tiền và quy tắc làm tròn.

**“`null` và thiếu trường có cùng ý nghĩa.”** Không nhất thiết; trong partial update, sự khác biệt có thể quyết định giữ nguyên hay xóa dữ liệu.

**“Cursor tự ngăn mọi trường hợp lặp/bỏ sót khi dữ liệu thay đổi.”** Không. Cursor cần thứ tự xác định và, nếu yêu cầu, cơ chế snapshot hoặc bảo đảm nhất quán bổ sung.

**“Frontend có thể gửi tổng tiền đã tính để server tiết kiệm công sức.”** Server không nên tin giá chính thức từ client nếu nghiệp vụ phải kiểm soát catalog giá, giảm giá và thuế.

**“GraphQL tự giải quyết over-fetching và tất cả vấn đề hiệu năng.”** Không. Vẫn cần kiểm soát độ sâu, độ phức tạp truy vấn, N+1, phân quyền theo trường và hạn mức.

**“DTO bất biến đồng nghĩa với cập nhật không xung đột.”** Không. Bất biến dữ liệu ở biên khác với transaction và kiểm tra phiên bản khi ghi.

**“Có dữ liệu SoA/TypedArray ở backend thì API cũng nên trả trực tiếp layout bộ nhớ.”** Không nhất thiết. Layout để tối ưu CPU và contract trao đổi phục vụ các nhu cầu khác nhau.

## 22. Checklist trước khi công bố một API dữ liệu

Trước khi chốt contract, trả lời các câu hỏi:

| Nhóm | Kiểm tra |
| --- | --- |
| **Mục đích** | Mỗi endpoint phục vụ tác vụ cụ thể nào? Người gọi cần biết hoặc gửi những gì? |
| **Đầu vào** | Có chỉ nhận trường được phép? Có xác thực kiểu, phạm vi và giới hạn ở runtime? |
| **Đầu ra** | Có allowlist trường? Có tránh lộ model nội bộ hoặc dữ liệu nhạy cảm? |
| **Định danh** | ID có ổn định, rõ scope và không nhầm với vị trí mảng? |
| **Ngữ nghĩa** | Đơn vị tiền, thời gian, enum, null/absent, thứ tự và default có rõ? |
| **Bảo mật** | Có kiểm tra quyền ở server, kể cả quyền đọc theo tenant và trường? |
| **Thao tác ghi** | Có đánh giá nghiệp vụ, concurrency control và idempotency khi cần? |
| **Danh sách** | Có bộ lọc, limit, cursor và thứ tự ổn định? Có chỉ rõ hành vi khi dữ liệu đổi? |
| **Lỗi** | Có code/path được tài liệu hóa, không tiết lộ bí mật? |
| **Hiệu năng** | Có tránh over-fetching, N+1 và payload không giới hạn? |
| **Tiến hóa** | Có quy tắc tương thích cho trường mới, enum, version và client cũ? |
| **Kiểm thử** | Có unit, integration và contract test cho cả trường hợp thành công và thất bại? |

Checklist là phương tiện thiết kế, không phải lý do tạo nhiều tầng không cần thiết. Một API nhỏ có thể có ít DTO và adapter hơn, miễn **hợp đồng trao đổi vẫn được định nghĩa chính xác**.

## 23. Bài tập tự thực hành

### Bài tập 1: Thiết kế hai projection cho cùng dữ liệu

Một API quản lý khóa học lưu `courseId`, tên, học phí, mô tả dài, danh sách bài, tiến độ người học và ghi chú kiểm duyệt nội bộ.

**Yêu cầu:** Thiết kế `CourseListItemDto` cho danh sách và `CourseDetailDto` cho trang chi tiết. Chỉ ra những trường không nên xuất hiện trong response của người dùng bình thường.

**Gợi ý:** Danh sách cần ID, tên, giá tóm tắt và trạng thái hiển thị. Chi tiết có thể có mô tả và cấu trúc bài. Tiến độ là dữ liệu theo người dùng, còn ghi chú kiểm duyệt có thể không được phép công bố. Cần định nghĩa quyền truy cập cho từng loại người gọi.

### Bài tập 2: Chống mass assignment

Client gửi yêu cầu tạo đơn với:

```json
{
  "items": [{ "sku": "BOOK-1", "quantity": 1 }],
  "shippingAddressId": "ADDR-001",
  "status": "shipped",
  "totalMinor": "0",
  "customerId": "CUST-OTHER"
}
```

**Yêu cầu:** Chỉ ra các trường phải từ chối hoặc bỏ theo chính sách parser, và những dữ kiện server cần tự xác lập.

**Gợi ý:** Hợp đồng ví dụ từ chối mọi trường lạ; giá, chủ sở hữu và trạng thái do server quyết định. Không được chỉ che các trường ấy trên UI.

### Bài tập 3: Phân trang trong một danh sách đang thay đổi

API sắp đơn theo `updatedAt DESC`. Khi người dùng tải trang 2, một đơn ở trang 3 vừa được cập nhật và chuyển lên đầu danh sách.

**Yêu cầu:** Giải thích vì sao danh sách có thể khác giữa hai lượt gọi; khi nào cần snapshot của kết quả truy vấn, khi nào có thể chấp nhận danh sách động?

**Gợi ý:** Cursor bảo vệ phần nào ranh giới điều hướng nhưng không tự giữ tập kết quả cố định nếu khóa sắp xếp thay đổi. Cần xác định hợp đồng về tính nhất quán phù hợp tác vụ.

### Bài tập 4: Biểu diễn số tiền và thời gian

Một response API dùng:

```json
{
  "total": 199.99,
  "createdAt": "2026-12-01 09:00"
}
```

**Yêu cầu:** Nêu những thông tin còn mơ hồ và thiết kế lại dữ liệu để client không phải đoán đơn vị, tiền tệ và múi giờ.

**Gợi ý:** Có thể dùng `totalMinor` dạng chuỗi và `currency`, cùng một instant ISO 8601 có offset rõ. Nếu trường là ngày lịch, định nghĩa kiểu ngày riêng.

### Bài tập 5: Thiết kế hành động hủy đơn

**Yêu cầu:** Đề xuất request/response cho thao tác hủy đơn và mô tả cách server từ chối khi đơn đã giao, khi người gọi không có quyền hoặc khi version đã đổi.

**Gợi ý:** Dùng lệnh có nghĩa nghiệp vụ, kết quả accepted/rejected rõ ràng; xử lý authorization, concurrency control và idempotency nếu thao tác dẫn đến hoàn tiền hay hiệu ứng ngoài.

### Bài tập 6: Tìm chi phí ẩn của response

Một trang danh sách cần 20 tóm tắt đơn, nhưng API trả cả 200 dòng hàng mỗi đơn. Server vẫn dùng một query lớn rồi cắt bớt JSON.

**Yêu cầu:** Phân tích over-fetching ở mạng lẫn storage. Thiết kế projection và cách truy vấn tương ứng, đồng thời giải thích vì sao cần đo trên workload thật.

**Gợi ý:** Không chỉ giảm JSON; cần tránh đọc quan hệ không cần thiết từ đầu. Đo CPU, bộ nhớ, query, độ trễ và số request để xem cải thiện thực sự.

### Bài tập 7: Thiết kế batch endpoint

Một ứng dụng cần lấy trạng thái của 100 đơn cùng lúc.

**Yêu cầu:** Thiết kế input/response, quy tắc số ID tối đa, cách xử lý ID không tồn tại, ID không được phép xem và thứ tự phản hồi.

**Gợi ý:** Có thể trả danh sách kết quả với ID rõ ràng cùng mã trạng thái từng mục. Chính sách bảo mật có thể không phân biệt công khai “không tồn tại” và “không có quyền” nếu điều đó làm lộ tài nguyên.

### Bài tập 8: Đảm bảo tương thích khi thêm trạng thái mới

API trước đây có `status = "pending" | "paid" | "shipped"`. Sản phẩm bổ sung `"partially_shipped"`.

**Yêu cầu:** Phân tích khả năng client cũ xử lý giá trị mới; đề xuất chiến lược chuyển đổi và kiểm thử.

**Gợi ý:** Không thể mặc định thêm enum là tương thích nếu client dùng exhaustive switch không có fallback. Có thể phối hợp versioning, cập nhật client, trạng thái mở rộng được tài liệu hóa hoặc biểu diễn khái quát theo nhu cầu UI.

## 24. Ghi nhớ

**Đầu vào của API mô tả điều người gọi cần yêu cầu, không phải tất cả những gì server có thể lưu. Đầu ra mô tả điều người gọi cần biết và được phép biết, không phải toàn bộ dữ liệu nội bộ mà server đang giữ.**

Hợp đồng tốt làm rõ danh sách trường, định danh và phạm vi, đơn vị, giá trị thiếu, thứ tự, lỗi, giới hạn và phiên bản. Các hàm validate và projection giúp tách thế giới ngoài khỏi domain/storage; các thao tác I/O và quyết định nghiệp vụ được tổ chức ở lớp có trách nhiệm tương ứng.

Cách thiết kế này phù hợp với **DATA_ORIENTED_PROGRAMMING**: dữ liệu được biểu diễn rõ, xử lý dễ kiểm thử và trạng thái có thể thay đổi không bị chia sẻ tùy tiện. Khi cần tối ưu, server có thể dùng SoA, ECS, vòng lặp batch và SIMD trong nội bộ mà **không buộc client gánh bố trí bộ nhớ hoặc chi tiết triển khai**.

API được thiết kế tốt không phải API trả nhiều hay ít trường nhất, mà là API **trao đổi đúng thông tin cho đúng tác vụ, đúng người, với một hợp đồng đủ ổn định để các bên cùng phát triển**.

