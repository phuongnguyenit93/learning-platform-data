# Phân biệt API với thư viện, SDK, giao diện người dùng và kết nối cơ sở dữ liệu

> **Chương:** API như hợp đồng giao tiếp giữa các hệ thống  
> **Học phần:** `INTEGRATION_API_FUNDAMENTALS`

## Mục tiêu học tập

Khi một doanh nghiệp nói “cần tích hợp với hệ thống khác”, các nhóm kỹ thuật có thể đề xuất gọi API, cài thư viện, dùng SDK của đối tác, thao tác qua giao diện web hoặc kết nối trực tiếp vào cơ sở dữ liệu. Những lựa chọn này có thể cùng xuất hiện trong một giải pháp, nhưng **không có cùng ranh giới trách nhiệm, cách triển khai, chi phí thay đổi và rủi ro**.

Sau bài này, bạn có thể:

1. Giải thích API theo nghĩa **hợp đồng giao tiếp** và nhận ra API không đồng nghĩa với một URL HTTP.
2. Phân biệt API với thư viện (library), bộ công cụ phát triển (SDK), giao diện người dùng (UI) và kết nối cơ sở dữ liệu (DB connection).
3. Mô tả cách thư viện và SDK có thể **cung cấp hoặc tiêu thụ API** nhưng không thay thế bản thân hợp đồng của hệ thống từ xa.
4. Phân tích mức độ phụ thuộc, dữ liệu, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích khi chọn cách tích hợp.
5. Chọn cách giao tiếp phù hợp với ca sử dụng và giải thích được quyết định bằng những tiêu chí có thể kiểm chứng.

## 1. API là gì khi nhìn từ góc độ hợp đồng?

**API (Application Programming Interface)** là tập hợp các quy tắc và điểm tương tác mà một thành phần phần mềm công bố để thành phần khác sử dụng khả năng hoặc dữ liệu của nó. Một API có thể là các hàm, lớp, phương thức, lời gọi hệ điều hành, thông điệp, sự kiện hoặc những tài nguyên truy cập qua mạng.

Trong bài học về **tích hợp giữa các hệ thống**, API thường được xem là **hợp đồng giao tiếp qua một ranh giới**. Hợp đồng đó trả lời:

- **Ai** được gọi hoặc được nhận sự kiện; danh tính và quyền truy cập được kiểm tra thế nào?
- **Có thể làm gì**: tra cứu, yêu cầu thay đổi, đăng ký nhận thông báo hoặc gửi sự kiện nào?
- **Gửi và nhận dữ liệu gì**: cấu trúc, kiểu, ý nghĩa, giá trị hợp lệ, đơn vị, mã định danh?
- **Điều gì được cam kết**: khi nào tác vụ hoàn tất, trạng thái nào là hợp lệ, quy tắc xử lý lặp, điều kiện thất bại?
- **Lỗi được biểu đạt ra sao**: mã lỗi, khả năng thử lại, thông tin phục hồi và hỗ trợ điều tra?
- **Hợp đồng thay đổi thế nào**: phiên bản, tương thích, chính sách ngừng hỗ trợ và thời gian chuyển đổi?

Ví dụ, một API vận chuyển có thể cam kết rằng yêu cầu tạo vận đơn hợp lệ được tiếp nhận theo một mã tham chiếu, cho phép tra cứu trạng thái và không tạo thêm vận đơn khi bên gọi gửi lại cùng một yêu cầu theo cơ chế idempotency đã thống nhất. Các cam kết ấy quan trọng hơn việc đường dẫn cụ thể có tên `/shipments` hay `/labels`.

### 1.1. API không nhất thiết là REST hoặc HTTP

| Hình thức API | Giao tiếp điển hình | Ví dụ |
| --- | --- | --- |
| API của thư viện | Gọi hàm trong chương trình hoặc cùng môi trường thực thi | `calculateShippingFee(weight, zone)`. |
| API hệ điều hành | Gọi khả năng của nền tảng | Đọc/ghi tệp, mở socket. |
| HTTP API | Request–response qua HTTP | `GET /v1/shipments/{id}`. |
| RPC API | Gọi phương thức trên dịch vụ khác theo giao thức đã định | `ShippingService.GetShipment(...)` qua gRPC. |
| API theo sự kiện | Phát/nhận thông điệp theo schema | Sự kiện `ShipmentDelivered`. |

Điểm chung là **có giao diện và quy ước cho bên sử dụng**. Điểm khác là ranh giới triển khai, giao thức, cách kiểm soát lỗi và mức độ phụ thuộc. Vì học phần này tập trung vào thiết kế API để tích hợp hệ thống, các ví dụ về sau chủ yếu dùng HTTP, song nguyên lý hợp đồng cũng áp dụng với RPC và sự kiện.

### 1.2. API khác với phần hiện thực bên trong

API mô tả hành vi có thể quan sát ở ranh giới, còn phần hiện thực có thể dùng cơ sở dữ liệu quan hệ, hàng đợi, bộ nhớ đệm hoặc thuật toán khác nhau. Khi hai bên thống nhất rằng `GET /v1/shipments/{id}` trả trạng thái vận đơn theo schema xác định, consumer không nhất thiết biết provider lưu dữ liệu trong bảng nào.

Tách **giao diện công khai** khỏi **cách hiện thực** giúp provider có thể tối ưu hoặc thay đổi kiến trúc bên trong mà không buộc consumer chỉnh sửa theo, với điều kiện các cam kết tương thích vẫn được giữ.

## 2. Năm khái niệm thường bị đặt ngang hàng

| Khái niệm | Bản chất | Đối tượng sử dụng trực tiếp | Ranh giới và mức phụ thuộc |
| --- | --- | --- | --- |
| **API** | Hợp đồng về những thao tác, dữ liệu và hành vi được công bố | Phần mềm khác, developer tích hợp | Có thể trong cùng tiến trình hoặc qua mạng; phụ thuộc vào hợp đồng. |
| **Thư viện (library)** | Mã nguồn/nhị phân được đưa vào chương trình để tái sử dụng chức năng | Mã ứng dụng | Thường chạy cùng tiến trình, phụ thuộc phiên bản, ngôn ngữ/runtime của thư viện. |
| **SDK** | Bộ công cụ hỗ trợ phát triển với một nền tảng/dịch vụ | Developer và ứng dụng của họ | Có thể gồm thư viện client, kiểu dữ liệu, tiện ích, tài liệu, mẫu, công cụ; thường bao gói một hoặc nhiều API. |
| **Giao diện người dùng (UI)** | Cách con người quan sát và thao tác với hệ thống | Người dùng cuối hoặc nhân viên vận hành | Tối ưu cho tương tác của người, thường thay đổi theo trải nghiệm sản phẩm. |
| **Kết nối cơ sở dữ liệu** | Đường kết nối để thực thi truy vấn/lệnh dữ liệu theo quyền được cấp | Ứng dụng, công cụ phân tích, dịch vụ | Phụ thuộc mô hình dữ liệu, quyền DB, giao thức/trình điều khiển và quy tắc giao dịch. |

**Không phải năm lựa chọn loại trừ nhau.** Một ứng dụng web có UI; UI gọi HTTP API; mã gọi API sử dụng SDK; SDK chứa thư viện HTTP; phía provider dùng thư viện nghiệp vụ và kết nối DB để lưu dữ liệu.

```mermaid
flowchart LR
    U[Người dùng] --> UI[Web hoặc Mobile UI]
    UI --> A[Ứng dụng / dịch vụ gọi]
    A --> SDK[SDK hoặc HTTP client library]
    SDK -->|HTTP / RPC: hợp đồng API| P[API của hệ thống vận chuyển]
    P --> BL[Logic nghiệp vụ / thư viện nội bộ]
    BL --> DB[(Cơ sở dữ liệu vận chuyển)]
```

Trong sơ đồ, SDK và thư viện HTTP là **cách hiện thực phía consumer**; hợp đồng API là **đường ranh giới** giữa consumer và provider; DB là cách provider quản lý dữ liệu. UI không nhất thiết gọi API trực tiếp: nhiều hệ thống có lớp backend trung gian để xác thực, tổng hợp dữ liệu và thực hiện nghiệp vụ.

## 3. API và thư viện: đều có giao diện, khác cách chia sẻ năng lực

Một **thư viện** là tập hợp mã cung cấp các chức năng có thể được ứng dụng gọi lại. Thư viện cũng có *API của thư viện*: các hàm, lớp, tham số, kiểu trả về và lỗi mà nó công bố. Vì vậy, nói “API hay thư viện” theo nghĩa chúng hoàn toàn đối lập là không chính xác.

### 3.1. Ví dụ: tính trọng lượng quy đổi của kiện hàng

Một quy tắc thuần tính toán có thể được triển khai bằng thư viện TypeScript:

```ts
// Ví dụ thư viện nội bộ: gọi trong cùng ứng dụng
export function volumetricWeightKg(
  lengthCm: number,
  widthCm: number,
  heightCm: number,
  divisor: number
): number {
  if (![lengthCm, widthCm, heightCm, divisor].every(Number.isFinite)) {
    throw new Error("Giá trị phải là số hữu hạn");
  }
  if (lengthCm <= 0 || widthCm <= 0 || heightCm <= 0 || divisor <= 0) {
    throw new Error("Kích thước và hệ số phải lớn hơn 0");
  }
  return (lengthCm * widthCm * heightCm) / divisor;
}

const weightKg = volumetricWeightKg(30, 20, 15, 5000);
// weightKg = 1.8 (hệ số và đơn vị chỉ để minh họa)
```

Ứng dụng cần **đưa thư viện vào môi trường chạy**; mỗi nơi dùng thư viện có thể cần cập nhật bản mới khi quy tắc thay đổi. Hàm không đòi gọi mạng vì dữ liệu đầu vào và logic đều có sẵn tại nơi chạy.

Ngược lại, **tạo vận đơn thật** thường cần một hệ thống có thẩm quyền cấp mã vận đơn, quản lý trạng thái và kiểm soát trùng lặp. Sao chép thư viện tính toán vào từng ứng dụng không thể tự tạo ra cùng một nguồn sự thật vận chuyển. Khi đó, một API dịch vụ từ xa phù hợp hơn.

### 3.2. So sánh theo các đặc tính kỹ thuật

| Tiêu chí | Gọi thư viện tại chỗ | Gọi API dịch vụ qua mạng |
| --- | --- | --- |
| Cách sử dụng | Thêm dependency và gọi hàm/phương thức. | Gửi yêu cầu theo giao thức/hợp đồng. |
| Độ trễ | Thường không có chi phí mạng cho chính lời gọi. | Có chi phí mạng, tuần tự hóa, xử lý dịch vụ và có thể chờ hàng đợi. |
| Lỗi phổ biến | Lỗi tham số, ngoại lệ, không tương thích runtime/dependency. | Thêm timeout, kết nối gián đoạn, xác thực, quá tải, kết quả không rõ do mất response. |
| Cập nhật | Ứng dụng cần cập nhật hoặc triển khai lại dependency, tùy cách phân phối. | Provider có thể cập nhật nội bộ, nhưng phải giữ hợp đồng và xử lý tương thích. |
| Dữ liệu và trạng thái | Dùng dữ liệu cục bộ hoặc tài nguyên mà thư viện truy cập. | Provider có thể quản lý dữ liệu tập trung và các quy tắc nhất quán. |
| Bảo mật | Rủi ro dependency, quyền của tiến trình, dữ liệu trong ứng dụng. | Thêm xác thực và phân quyền ở ranh giới hệ thống, bảo vệ truyền tải. |

“Gọi thư viện” không mặc nhiên nhanh, an toàn hoặc độc lập mạng: một thư viện có thể tự gọi dịch vụ ngoài. “Gọi API từ xa” cũng không mặc nhiên chậm đến mức không dùng được: hiệu năng tùy yêu cầu, hạ tầng và thiết kế. Cần kiểm tra **thực tế thư viện làm gì**.

### 3.3. Khi nên nghĩ đến thư viện?

Thư viện thường thích hợp cho xử lý có đầu vào đầy đủ và logic ổn định tại ứng dụng, chẳng hạn xác thực định dạng dữ liệu, tính toán thuần, mã hóa theo quy định, hoặc thành phần dùng chung được quản lý chặt. Nếu yêu cầu phụ thuộc trạng thái trung tâm thay đổi liên tục, cần quyền truy cập riêng của provider hoặc một giao dịch giữa nhiều bên, API dịch vụ có thể là ranh giới tự nhiên hơn.

## 4. API và SDK: hợp đồng so với bộ công cụ để dùng hợp đồng

**SDK (Software Development Kit)** thường là bộ công cụ giúp developer xây dựng tích hợp với một nền tảng hoặc dịch vụ. Tùy nhà cung cấp, SDK có thể gồm:

- Thư viện client và các phương thức ở mức nghiệp vụ.
- Kiểu dữ liệu/model, xử lý tuần tự hóa request/response và hỗ trợ xác thực.
- Tiện ích cấu hình, xử lý lỗi, retry phù hợp với hợp đồng và ghi vết.
- Tài liệu, ví dụ, bộ kiểm thử, trình tạo mã hoặc công cụ dòng lệnh.

Không phải SDK nào cũng có tất cả thành phần đó. SDK đôi khi chỉ là một thư viện client với hướng dẫn sử dụng. **API mô tả cách hệ thống giao tiếp; SDK giúp lập trình viên thực hiện giao tiếp ấy**.

### 4.1. Hai cách gọi cùng một API giả định

**Cách A — Gọi HTTP trực tiếp:**

```ts
const response = await fetch("https://api.example.test/v1/shipments", {
  method: "POST",
  headers: {
    Authorization: `Bearer ${accessToken}`,
    "Content-Type": "application/json",
    "Idempotency-Key": "delivery-order-9841"
  },
  body: JSON.stringify({
    shipmentRequestId: "delivery-order-9841",
    orderId: "order-9841",
    packageWeightGrams: 850
  })
});

if (!response.ok) {
  // Ứng dụng cần phân loại lỗi theo schema và quy tắc retry của hợp đồng.
  throw new Error(`API trả HTTP ${response.status}`);
}

const result = await response.json();
```

`response.ok` chỉ cho biết HTTP status thuộc dải 2xx; ứng dụng vẫn cần hiểu phản hồi `201 Created` hay `202 Accepted` và trạng thái xử lý nghiệp vụ trong body. Mẫu trên rút gọn để làm nổi bật sự khác biệt và **chưa bao gồm** timeout, xác thực đầu vào, retry hay xác minh schema.

**Cách B — Dùng SDK minh họa của cùng provider:**

```ts
// Pseudocode: tên package, class và method đều là ví dụ giả định.
const shipping = new ShippingClient({ accessToken });

const result = await shipping.createShipment({
  shipmentRequestId: "delivery-order-9841",
  orderId: "order-9841",
  packageWeightGrams: 850,
  idempotencyKey: "delivery-order-9841"
});
```

Ở cách B, SDK có thể tự chuyển đối tượng thành JSON, thêm header và phân loại lỗi. Tuy nhiên, **SDK không tự làm biến mất timeout, giới hạn tần suất hay yêu cầu idempotency của API**. Nếu SDK xử lý retry, phải kiểm tra nó chỉ retry những thao tác an toàn theo hợp đồng và có thể cấu hình giới hạn phù hợp.

### 4.2. Lợi ích và đánh đổi khi chọn SDK

| Lợi ích tiềm năng | Điều cần xác minh trước khi dùng |
| --- | --- |
| Giảm mã HTTP thủ công | SDK có hỗ trợ đầy đủ các endpoint, trạng thái và trường mà dự án cần? |
| Model có kiểu dữ liệu và helper | Kiểu dữ liệu có phản ánh phiên bản API đang triển khai? |
| Tích hợp xác thực, retry, pagination | Cơ chế mặc định có đúng với bảo mật và tính idempotent của nghiệp vụ? |
| Ít lặp lại code giữa các consumer | Phiên bản SDK, runtime và chu kỳ cập nhật có được duy trì? |
| Dễ bắt đầu với mẫu có sẵn | SDK có che giấu mã lỗi, header quan trọng hoặc cản trở truy vết không? |

**API và SDK có thể có vòng đời phiên bản khác nhau.** Một API `/v1` vẫn có nhiều phiên bản SDK do thay đổi hỗ trợ ngôn ngữ, vá lỗi hoặc nâng cấp dependency. Ngược lại, một SDK có thể đồng thời gọi nhiều phiên bản API. Không được đồng nhất `SDK 3.2` với `API v3.2` nếu nhà cung cấp không quy định như vậy.

## 5. API và giao diện người dùng (UI): phần mềm gọi máy, con người thao tác

**UI (User Interface)** là lớp tương tác dành cho người dùng: màn hình, biểu mẫu, nút bấm, thông báo, thao tác kéo thả hay giao diện dòng lệnh tương tác. Một UI có thể dùng API ở phía sau, nhưng **hành vi của UI không phải mặc nhiên là hợp đồng ổn định cho phần mềm khác**.

Hãy xét trang web của hãng vận chuyển:

- Nhân viên nhập thông tin kiện hàng, nhấn “Tạo vận đơn”, xem kết quả trên màn hình. Đây là luồng **dành cho người**.
- Hệ thống quản lý đơn hàng cần tự tạo hàng nghìn vận đơn theo sự kiện đóng gói, gắn kết quả với `orderId` và khôi phục lỗi mạng. Đây là nhu cầu **tích hợp hệ thống**.

Giao diện có thể thay đổi bố cục, tên nút, DOM, luồng đăng nhập, xác thực bổ sung hoặc logic JavaScript mà không giữ một hợp đồng tương thích với đoạn script tự động hóa. Tự động điền form hay thu thập dữ liệu từ giao diện (**UI automation/screen scraping**) có thể hữu ích với hệ thống cũ nhưng thường cần vận hành và kiểm thử đặc thù.

### 5.1. Khác biệt qua một hành trình

| Vấn đề | UI cho con người | API cho phần mềm |
| --- | --- | --- |
| Điểm vào | Màn hình, nút, điều hướng, tài khoản người dùng. | Endpoint/phương thức/chủ đề sự kiện được công bố. |
| Dữ liệu | Trình bày và hỗ trợ nhập liệu, có thể đổi theo trải nghiệm. | Schema máy đọc được, ràng buộc kiểu và ý nghĩa trường. |
| Lỗi | Thông báo dễ hiểu và hướng dẫn người dùng. | Mã lỗi ổn định, loại lỗi, trạng thái, điều kiện retry. |
| Tự động hóa | Phụ thuộc yếu tố hiển thị, thay đổi UI, trạng thái trình duyệt. | Thiết kế để phần mềm tích hợp theo hợp đồng. |
| Kiểm soát quyền | Phù hợp danh tính người đang thao tác. | Có thể dùng danh tính dịch vụ hoặc quyền ủy quyền theo người dùng. |
| Thay đổi | Có thể tối ưu trải nghiệm thường xuyên. | Cần quản lý khả năng tương thích cho consumer. |

Không nên hiểu rằng UI không có giao diện lập trình. Một ứng dụng UI vẫn có thể cung cấp API công khai hoặc extension API riêng, và nhiều phần mềm UI gọi API nội bộ. Điều cần xem là **giao diện nào được chủ sở hữu cam kết hỗ trợ cho tích hợp bên ngoài**, không phải một màn hình có phát request mạng hay không.

### 5.2. Khi tự động hóa UI vẫn có chỗ đứng

Nếu hệ thống cũ không cung cấp API hoặc giao diện dữ liệu được hỗ trợ, tổ chức có thể dùng RPA/UI automation cho một phạm vi hẹp, sau khi đánh giá tính hợp lệ của quyền truy cập, tần suất thay đổi và khả năng phục hồi. Khi đó cần người sở hữu quy trình, cảnh báo khi giao diện thay đổi và đối soát kết quả. Trường hợp này là một **giải pháp tích hợp đặc thù**, không nên mô tả là “dùng API” nếu thực tế chỉ thao tác màn hình.

## 6. API và kết nối cơ sở dữ liệu: truy cập dữ liệu khác với thực hiện nghiệp vụ

**Kết nối cơ sở dữ liệu** cho phép ứng dụng gửi truy vấn hoặc lệnh đến hệ quản trị dữ liệu bằng giao thức, trình điều khiển, tài khoản và quyền được cấp. Ví dụ:

```sql
-- Ví dụ truy vấn trực tiếp vào mô hình dữ liệu của một hệ thống.
-- Tên bảng/cột là giả định, không phải schema của dịch vụ thực.
SELECT shipment_id, status, updated_at
FROM shipments
WHERE order_id = 'order-9841';
```

Lời gọi `SELECT` này có thể lấy trạng thái, nhưng nó cũng tạo ra **sự phụ thuộc trực tiếp vào bảng `shipments`, cột `status`, ý nghĩa trạng thái, quyền DB và cấu trúc triển khai bên trong**. Nếu provider đổi từ một bảng thành nhiều bảng, chuyển dữ liệu sang dịch vụ khác hoặc bổ sung quy tắc phân quyền, consumer có thể hỏng dù mục tiêu “tra cứu trạng thái vận đơn” không đổi.

Một API nghiệp vụ có thể che giấu chi tiết đó:

```http
GET /v1/shipments/by-order/order-9841 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": "order-9841",
  "shipmentId": "ship-5521",
  "status": "IN_TRANSIT",
  "statusUpdatedAt": "2026-11-27T08:10:00Z"
}
```

Đây là **minh họa hợp đồng**. Bên cung cấp được quyền thay đổi cách tính trạng thái và mô hình lưu trữ bên trong, miễn đáp ứng ngữ nghĩa/schema đã cam kết với consumer.

### 6.1. Truy vấn dữ liệu trực tiếp không đồng nghĩa thao tác nghiệp vụ

Ví dụ một yêu cầu tạo vận đơn có thể cần đồng thời kiểm tra quyền của đối tác, kiểm tra địa chỉ, phân bổ đơn vị giao, cấp mã vận đơn, gửi lệnh tới hệ thống trung gian và ghi sự kiện. Câu SQL kiểu `INSERT INTO shipments (...)` **không mặc nhiên thực hiện toàn bộ những quy tắc đó**. Cập nhật DB trực tiếp có thể bỏ qua validation, invariant, audit và sự kiện mà ứng dụng nghiệp vụ bảo đảm.

Nói cách khác:

- **DB interface** chủ yếu bộc lộ cấu trúc dữ liệu và các thao tác lưu/truy vấn mà quyền kết nối cho phép.
- **Business API** bộc lộ các khả năng với ngữ nghĩa nghiệp vụ, quyền truy cập và hệ quả có thể quan sát.

DB vẫn cung cấp **giao diện lập trình**, ví dụ SQL hoặc stored procedure; vì thế kết nối DB không nằm ngoài khái niệm API theo nghĩa rộng. Khác biệt trong kiến trúc tích hợp là **mức trừu tượng và hợp đồng công bố**: schema DB thông thường không có cùng cam kết ổn định với API nghiệp vụ được quản trị riêng.

### 6.2. Khi kết nối DB có thể phù hợp

Không có quy tắc tuyệt đối cấm ứng dụng dùng DB. Chẳng hạn, trong **cùng ranh giới sở hữu và vận hành**, một ứng dụng backend truy cập DB riêng là thiết kế phổ biến. Trong một số tình huống báo cáo hoặc chuyển dữ liệu theo lô, tổ chức có thể công bố read replica, view, stored procedure hay luồng CDC (**Change Data Capture**) như một giao diện dữ liệu được quản trị.

Tuy nhiên, tích hợp qua DB với hệ thống khác cần có thỏa thuận cụ thể về:

1. Quyền truy cập tối thiểu và phạm vi dữ liệu, đặc biệt với thông tin nhạy cảm.
2. Schema/view được hỗ trợ, ý nghĩa trường, mức độ ổn định và thay đổi tương thích.
3. Ảnh hưởng đến tải DB, giao dịch đang chạy, khóa và hiệu năng hệ thống nguồn.
4. Độ mới dữ liệu, độ trễ sao chép, khả năng phát hiện sự kiện bị bỏ sót.
5. Chủ sở hữu vận hành, audit, backup, khôi phục và cách chấm dứt kết nối.

Với **dữ liệu phục vụ phân tích**, kết nối vào một mô hình dữ liệu dành riêng hoặc pipeline dữ liệu thường hợp lý hơn việc để mỗi ứng dụng tự truy vấn các bảng nghiệp vụ đang hoạt động. Với **thao tác thay đổi có quy tắc nghiệp vụ**, ưu tiên đánh giá API ở ranh giới của hệ thống có thẩm quyền.

## 7. Một ca sử dụng, nhiều cách triển khai: theo dõi vận đơn

**Bài toán:** Nền tảng bán hàng muốn khi nhân viên CSKH mở một đơn hàng sẽ thấy trạng thái vận đơn hiện tại. Khi kho đóng gói xong, hệ thống cần tạo vận đơn và không tạo trùng khi request được gửi lại do mạng gián đoạn.

### 7.1. Nếu chọn từng cơ chế thì điều gì xảy ra?

| Cách tiếp cận | Có thể giúp thực hiện phần nào? | Giới hạn hoặc câu hỏi cần giải quyết |
| --- | --- | --- |
| Dùng **thư viện** xử lý dữ liệu | Kiểm tra định dạng, chuẩn hóa trường, xây payload, tính toán cục bộ. | Không tự có quyền tạo vận đơn ở hệ thống đối tác hay lấy trạng thái authoritative nếu không giao tiếp với đối tác. |
| Dùng **SDK vận chuyển** | Gọi các khả năng tạo/tra cứu vận đơn qua thư viện client có sẵn. | SDK vẫn phụ thuộc API từ xa, version, token, timeout và giới hạn của provider. |
| Gọi **HTTP API trực tiếp** | Tạo/tra cứu vận đơn qua hợp đồng JSON/HTTP. | Consumer tự viết nhiều phần xử lý mạng, mã lỗi, schema và retry. |
| Dùng **UI vận chuyển** | Nhân viên thủ công tạo/tra cứu vận đơn. | Không đáp ứng tốt tích hợp tự động quy mô lớn; automation UI phụ thuộc thay đổi giao diện. |
| Kết nối **DB của đối tác** | Có thể đọc dữ liệu nếu có quyền và schema công bố. | Phụ thuộc cấu trúc nội bộ; không được giả định có quyền hay quy tắc tạo vận đơn đúng chỉ bằng SQL. |

Đối với hệ thống bán hàng cần tự động tạo vận đơn, một API được đối tác hỗ trợ thường là **ranh giới hợp lý**, và nhóm triển khai có thể chọn **gọi HTTP trực tiếp hoặc thông qua SDK**. Trong nội bộ mỗi bên, thư viện vẫn dùng để kiểm tra dữ liệu; phía provider vẫn truy cập DB của chính mình. UI tiếp tục phục vụ người mua và nhân viên CSKH.

### 7.2. Sơ đồ trách nhiệm và dữ liệu

```mermaid
sequenceDiagram
    autonumber
    actor Staff as Nhân viên CSKH
    participant UI as Giao diện bán hàng
    participant Order as Dịch vụ đơn hàng
    participant Client as SDK / HTTP client
    participant Shipping as API vận chuyển
    participant DB as CSDL vận chuyển
    Staff->>UI: Mở đơn cần tra cứu
    UI->>Order: Yêu cầu chi tiết đơn hàng
    Order->>Client: Tra cứu vận đơn theo mã đơn
    Client->>Shipping: GET theo hợp đồng API
    Shipping->>DB: Đọc dữ liệu thuộc quyền quản lý
    DB-->>Shipping: Trạng thái hiện tại
    Shipping-->>Client: Mã vận đơn và trạng thái
    Client-->>Order: Kết quả theo model / JSON
    Order-->>UI: Dữ liệu đơn và trạng thái giao
    UI-->>Staff: Hiển thị trạng thái
```

Sơ đồ minh họa luồng tra cứu **đồng bộ**. Một thiết kế khác có thể nhận webhook cập nhật trạng thái từ trước rồi tra cứu bản sao trong hệ thống bán hàng. Cách nào phù hợp phụ thuộc độ mới dữ liệu cần thiết, lưu lượng, khả năng sẵn sàng và giới hạn API đối tác.

### 7.3. Phân biệt điều người dùng nhìn thấy với điều API cam kết

Nhân viên có thể thấy nhãn “Đang giao hàng” trên UI. Nhưng trong API, provider có thể trả `IN_TRANSIT`, `OUT_FOR_DELIVERY`, `DELIVERED`, `RETURNING` và thời điểm cập nhật. **Quy tắc ánh xạ trạng thái** cần được định nghĩa rõ để tránh UI rút gọn sai ý nghĩa. Nếu hệ thống bán hàng lưu bản sao trạng thái, cần chỉ rõ thời điểm cập nhật và cách khôi phục khi webhook bị mất hoặc đến sai thứ tự.

## 8. Đánh giá ranh giới bảo mật, độ tin cậy và hiệu năng

Năm khái niệm khác nhau không chỉ ở hình thức lập trình. Chúng tạo ra các **ranh giới tin cậy** và **hình thức thất bại** khác nhau.

### 8.1. Bảo mật và quyền truy cập

| Cơ chế | Điểm cần kiểm soát |
| --- | --- |
| Thư viện | Nguồn và tính toàn vẹn của dependency, quyền hệ điều hành của tiến trình, dữ liệu thư viện có thể đọc, rủi ro mã không tin cậy. |
| SDK | Tất cả rủi ro của dependency; thêm cách SDK cất và sử dụng credential, gọi endpoint nào, có gửi telemetry hoặc log nhạy cảm không. |
| API từ xa | Xác thực consumer, phân quyền theo tài nguyên/phạm vi, TLS, bảo vệ dữ liệu, giới hạn tải và audit tại ranh giới. |
| UI | Xác thực người dùng, phiên đăng nhập, phân quyền chức năng, bảo vệ trước các hình thức tấn công phù hợp với ứng dụng web/mobile. |
| DB connection | Tài khoản DB, quyền trên bảng/view/procedure, mã hóa kết nối, kiểm soát truy vấn, bảo vệ bí mật kết nối và audit. |

Ví dụ: **không đưa API secret, token dịch vụ dài hạn hoặc thông tin kết nối DB có quyền cao vào JavaScript chạy trên trình duyệt/mobile**. Nếu cần thao tác yêu cầu đặc quyền, thường phải đặt logic và credential phù hợp ở backend có kiểm soát. Khi API xử lý thay mặt một người dùng, cần xác định danh tính người dùng, quyền ủy quyền và phạm vi truy cập, không mặc định danh tính dịch vụ cho phép đọc mọi dữ liệu.

### 8.2. Độ tin cậy và ngữ nghĩa lỗi

Lỗi của thư viện có thể bộc lộ dưới dạng exception trong tiến trình; ứng dụng phải quản lý phạm vi ảnh hưởng và rollback thích hợp. Với API mạng, **timeout không cho biết chắc server đã thực hiện thao tác hay chưa**. Retry cần cân nhắc tính idempotent của thao tác, khóa yêu cầu, mã tương quan và khả năng tra cứu kết quả.

SDK có thể xử lý nhiều chi tiết giao tiếp, nhưng không thể tự cam kết chính xác **một vận đơn cho một ý định** nếu API provider không có quy tắc chống trùng tương ứng. Với kết nối DB, transaction có thể bảo đảm tính nhất quán trong phạm vi DB của nó, nhưng không mặc nhiên bao trùm các dịch vụ và bước giao tiếp bên ngoài.

### 8.3. Hiệu năng và mở rộng

Một phép tính đơn giản nên tránh phát sinh lời gọi mạng nếu không cần nguồn dữ liệu tập trung. Ngược lại, dùng thư viện cục bộ để quyết định trạng thái kho hoặc vận chuyển có thể nhanh nhưng **sai dữ liệu** vì không kiểm soát được trạng thái mới nhất.

Khi so sánh giải pháp, đo hoặc ước lượng từ yêu cầu thực tế: số lượng thao tác, tải đỉnh, thời gian đáp ứng người dùng chấp nhận, thời gian xử lý nghiệp vụ, độ mới dữ liệu, độ trễ mạng và ngân sách vận hành. Các tối ưu như cache, bulk API, webhook, batching hoặc queue có đánh đổi về tính mới và độ phức tạp; phải xuất phát từ nhu cầu cụ thể.

## 9. Tương thích và vòng đời thay đổi: mỗi lớp có một hợp đồng khác nhau

Đôi khi tích hợp hỏng dù “API không thay đổi”. Nguyên nhân có thể là bản SDK mới đổi tên phương thức, library nâng phiên bản làm thay đổi runtime, UI sửa cấu trúc DOM hoặc bảng DB bị đổi schema. Cần phân biệt **hợp đồng của từng lớp**.

| Lớp | Ví dụ thay đổi có thể ảnh hưởng consumer | Cách quản lý |
| --- | --- | --- |
| API dịch vụ | Đổi tên trường bắt buộc, đổi ý nghĩa trạng thái, bỏ endpoint, thay quy tắc lỗi | Versioning, tương thích ngược, thông báo, kiểm thử hợp đồng giữa provider/consumer. |
| Library | Đổi chữ ký hàm, kiểu trả về, exception, dependency hoặc runtime | Quản lý phiên bản thư viện, migration guide, kiểm thử ứng dụng. |
| SDK | Đổi cách cấu hình client, retry mặc định, tên model, phiên bản API được hỗ trợ | Khóa/cập nhật phiên bản có kiểm soát, thử nghiệm tích hợp và kiểm tra release notes. |
| UI | Đổi DOM, cấu trúc form, luồng xác thực hoặc nội dung hiển thị | Kiểm thử E2E phù hợp với UI; quy trình bảo trì automation khi UI đổi. |
| DB interface | Đổi bảng/cột, kiểu dữ liệu, view, quyền hoặc ý nghĩa truy vấn | Quản trị schema, migration, lớp view/procedure ổn định, kiểm thử tác động. |

Không phải mọi thay đổi mới đều an toàn: chẳng hạn thêm giá trị mới vào enum trạng thái API có thể khiến consumer cũ gặp nhánh chưa xử lý. Một SDK có thể che giấu lỗi schema ở tầng client, nhưng **không thay thế** kế hoạch tương thích của provider. Mục tiêu là cho phép mỗi lớp thay đổi nội bộ mà vẫn giữ lời hứa đối với bên phụ thuộc, hoặc tổ chức quá trình chuyển đổi rõ ràng khi lời hứa phải thay đổi.

## 10. Ma trận quyết định: nên dùng gì trong từng tình huống?

Đừng hỏi “API hay SDK?” như thể chỉ được chọn một. Hãy xác định **có cần năng lực của hệ thống khác không**, sau đó mới chọn hình thức consumer gọi năng lực ấy.

| Tình huống | Lựa chọn thường phù hợp | Lý do và điều kiện |
| --- | --- | --- |
| Chuẩn hóa số điện thoại trước khi gửi đi | Library tại ứng dụng | Tính toán/validation cục bộ; vẫn cần thống nhất quy tắc và dữ liệu đầu vào. |
| Tạo vận đơn với hãng vận chuyển | API dịch vụ; có thể dùng SDK của hãng | Đối tác sở hữu quyền cấp mã và trạng thái; hợp đồng cần lỗi, idempotency và version. |
| Nhân viên CSKH cần sửa thông tin đơn hiếm khi | UI được phân quyền hoặc UI gọi API phù hợp | Mục tiêu hướng tới thao tác người dùng; vẫn phải tuân thủ quy tắc nghiệp vụ. |
| Hệ thống tự đối soát vận đơn mỗi giờ | API tra cứu/bulk hoặc kênh dữ liệu được hỗ trợ | Cần tự động hóa, tải và độ mới phải được thỏa thuận. |
| Dashboard nội bộ cần phân tích lượng vận chuyển lịch sử | Data warehouse, view/reporting DB hoặc API báo cáo | Tránh dồn tải phân tích nặng lên DB giao dịch; dùng nguồn dữ liệu có quyền truy cập và vòng đời rõ. |
| Ứng dụng backend cập nhật DB mà chính nó sở hữu | Driver/ORM hoặc thư viện truy cập DB | Nằm trong cùng ranh giới sở hữu và quy tắc nghiệp vụ của ứng dụng. |
| Hệ thống bên ngoài muốn ghi trực tiếp bảng vận đơn | Đánh giá API nghiệp vụ của provider trước | Ghi bảng trực tiếp có thể bỏ qua validation, audit, sự kiện và bất biến. |
| Nhà cung cấp chỉ có giao diện web cũ | UI automation có kiểm soát nếu không có kênh được hỗ trợ khác | Cần đánh giá quyền, độ bền thao tác, giám sát thay đổi và đối soát. |

### 10.1. Bộ câu hỏi ra quyết định

1. **Ai sở hữu kết quả?** Hệ thống của mình có đủ dữ liệu và thẩm quyền thực hiện hay phải yêu cầu hệ thống khác?
2. **Có cần trạng thái chính thức theo thời gian thực?** Nếu cần, có nên gọi service sở hữu dữ liệu thay vì sao chép logic hoặc đọc bảng nội bộ?
3. **Consumer là người hay máy?** Nếu máy, giao diện được hỗ trợ cho lập trình là gì và có cam kết tương thích không?
4. **Có SDK chính thức phù hợp không?** Nếu có, nó hỗ trợ đúng runtime, phiên bản API, xác thực, lỗi và retry mà dự án cần không?
5. **Bên tích hợp được quyền gì?** Có được phép dùng endpoint, dữ liệu, credential và phạm vi tài nguyên đã chọn?
6. **Chi phí phụ thuộc ra sao?** Nếu schema, SDK, UI hoặc DB thay đổi, bên nào phải sửa; thay đổi ấy có được thông báo trước không?
7. **Khi có sự cố thì điều tra thế nào?** Có mã tương quan, log, trạng thái có thể tra cứu, người chịu trách nhiệm và đường phục hồi không?
8. **Khả năng có đáp ứng tải, độ trễ và bảo mật?** Đánh giá bằng số liệu và ràng buộc thực tế thay vì giả định.

Không có cơ chế tối ưu cho mọi tình huống. Một thiết kế tốt thường **kết hợp** nhiều cơ chế nhưng giữ ranh giới trách nhiệm rõ ràng: UI cho con người, thư viện cho logic phù hợp, SDK để dùng API thuận tiện, API cho hợp đồng giữa hệ thống và DB để quản lý dữ liệu trong phạm vi sở hữu.

## 11. Những hiểu lầm thường gặp

| Hiểu lầm | Giải thích chính xác hơn |
| --- | --- |
| “API là URL HTTP.” | HTTP endpoint là một hình thức; API còn có thể là hàm của thư viện, RPC hay giao tiếp sự kiện. |
| “Thư viện và API là hai thứ đối lập.” | Thư viện thường **công bố API của chính nó**, nhưng gọi thư viện trong cùng tiến trình khác về vận hành với gọi API dịch vụ từ xa. |
| “Dùng SDK là không cần hiểu API.” | SDK giúp gọi API; consumer vẫn phải hiểu trạng thái, lỗi, bảo mật, giới hạn và ngữ nghĩa nghiệp vụ. |
| “SDK tự xử lý mọi retry an toàn.” | Retry chỉ an toàn khi phù hợp với tính chất thao tác và hợp đồng idempotency; SDK mặc định có thể không phù hợp. |
| “Có trang web là có API ổn định để tích hợp.” | Một trang web có thể gọi API nội bộ, nhưng những endpoint đó chưa chắc được công bố hoặc hỗ trợ cho bên ngoài. |
| “Dùng UI automation tương đương dùng API.” | Tự động thao tác màn hình phụ thuộc UI và phiên người dùng, có vòng đời thay đổi khác với hợp đồng máy–máy. |
| “Kết nối DB nhanh hơn nên luôn tốt hơn API.” | Truy vấn trực tiếp có thể tiết kiệm lớp xử lý nhưng tăng phụ thuộc schema, quyền truy cập, tải DB và nguy cơ bỏ qua quy tắc. |
| “Cứ ghi SQL vào bảng là thực hiện được nghiệp vụ.” | Nghiệp vụ có thể có validation, transaction, chính sách và sự kiện ngoài bảng cần được hệ thống có thẩm quyền thực hiện. |
| “Không nhận response nghĩa là thao tác chưa chạy.” | Với lời gọi mạng, thao tác có thể đã hoàn thành trước khi response bị mất; cần cách tra cứu hoặc retry an toàn. |
| “Chỉ cần API trả đúng dữ liệu là đủ.” | Hợp đồng còn gồm quyền, ý nghĩa dữ liệu, trạng thái, lỗi, hiệu năng, độ tin cậy và tương thích. |

## 12. Bài thực hành: chọn ranh giới tích hợp cho hệ thống đào tạo

Một doanh nghiệp có nền tảng học trực tuyến riêng và dịch vụ nhân sự của đối tác. Nghiệp vụ đặt ra bốn yêu cầu:

- Học viên nhập mã nhân viên để được xác nhận có trong tổ chức.
- Nền tảng học tự động báo kết quả hoàn thành khóa cho hệ thống nhân sự.
- Nhân viên nhân sự cần xem lịch sử hoàn thành khi xử lý khiếu nại.
- Đội phân tích cần báo cáo số lượt hoàn thành mỗi tháng, với dữ liệu được làm mới theo lịch thống nhất.

**Nhiệm vụ:**

1. Với mỗi yêu cầu, xác định người sử dụng, hệ thống có thẩm quyền và dữ liệu cần thiết.
2. Đề xuất cơ chế tích hợp: API từ xa, SDK nếu có, thư viện kiểm tra cục bộ, UI cho nhân viên, hoặc kênh dữ liệu báo cáo. Giải thích vì sao.
3. Nêu ít nhất hai rủi ro nếu nền tảng học ghi trực tiếp vào bảng kết quả đào tạo trong DB của đối tác.
4. Nêu hai tình huống lỗi cần được hợp đồng API xử lý, gồm một lần gửi trùng và một lần mất response.
5. Xác định thay đổi nào cần kiểm thử tương thích: schema API, phiên bản SDK, giao diện nhân sự hay cấu trúc dữ liệu báo cáo.

### Gợi ý lời giải

| Nhu cầu | Thiết kế có thể xem xét | Giải thích |
| --- | --- | --- |
| Kiểm tra mã nhân viên | API tra cứu có phân quyền; library chỉ kiểm tra định dạng đầu vào | Dữ liệu nhân sự có thẩm quyền ở hệ thống đối tác; kiểm tra định dạng cục bộ không chứng minh nhân viên tồn tại. |
| Gửi kết quả hoàn thành | API hoặc thông điệp được đối tác hỗ trợ; tùy chọn dùng SDK | Cần ngữ nghĩa ghi nhận hoàn thành, định danh lần học, xử lý gửi lặp và cơ chế xác định kết quả. |
| Nhân sự xem lịch sử | UI của hệ thống nhân sự, phía sau có API theo quyền | Nhu cầu thao tác người; màn hình cần phân quyền và thông tin giải thích. |
| Báo cáo tháng | API báo cáo/bulk, data warehouse hoặc giao diện dữ liệu được quản trị | Đánh giá tải, độ mới dữ liệu, quyền riêng tư và chu kỳ đồng bộ. |

Ví dụ, khi gửi lặp cùng sự kiện hoàn thành, hệ thống nhân sự cần biết đó là sự kiện của **cùng một lần học** hay một lần học lại hợp lệ. Khi mất response, nền tảng học không thể tự kết luận đối tác chưa ghi nhận; cần mã tham chiếu và cách kiểm tra kết quả. Việc ghi SQL trực tiếp có thể bỏ qua quy tắc đánh giá chứng nhận và làm sai audit nếu bảng nội bộ không được công bố làm hợp đồng tích hợp.

Một lựa chọn không tự động đúng cho tất cả trường hợp. Đáp án cần nêu rõ **lời hứa, quyền truy cập, trách nhiệm và cơ chế phục hồi**, cùng những giả định phải được người sở hữu hệ thống xác nhận.

## 13. Checklist trước khi chọn cách tích hợp

- [ ] Đã xác định mục tiêu nghiệp vụ và hệ thống sở hữu kết quả chính thức.
- [ ] Phân biệt được giao diện lập trình (API) với mã dùng lại (library), công cụ hỗ trợ tích hợp (SDK) và UI dành cho người.
- [ ] Biết API cần dùng là hàm tại chỗ, HTTP, RPC hay sự kiện; không mặc định API chỉ là REST.
- [ ] Với SDK, biết SDK sử dụng API nào, hỗ trợ phiên bản nào, xử lý lỗi/retry và credential ra sao.
- [ ] Với UI automation, biết đây có phải giao diện được chủ sở hữu hỗ trợ và có kế hoạch bảo trì khi UI thay đổi.
- [ ] Với DB connection, biết quyền, schema/view được hỗ trợ, ảnh hưởng tải và rủi ro bỏ qua quy tắc nghiệp vụ.
- [ ] Mỗi ranh giới có xác thực, phân quyền, bảo vệ dữ liệu và trách nhiệm giám sát phù hợp.
- [ ] Đã tính timeout, request lặp, mất response, trạng thái chậm và cách đối soát khi giao tiếp qua mạng.
- [ ] Đã đánh giá độ trễ, lưu lượng, độ mới dữ liệu và tính nhất quán cần thiết cho hành trình.
- [ ] Có kế hoạch cập nhật, kiểm thử tương thích và chuyển đổi khi API, SDK, thư viện, UI hoặc schema dữ liệu thay đổi.

**Ghi nhớ:** **API là hợp đồng về khả năng mà phần mềm khác có thể sử dụng**; **thư viện** là mã được đưa vào ứng dụng và thường có API riêng; **SDK** là công cụ giúp sử dụng nền tảng hoặc API; **UI** tối ưu cho con người; **kết nối DB** cho phép truy cập dữ liệu theo quyền và mô hình lưu trữ. Trong tích hợp hệ thống, chọn đúng ranh giới và quản lý lời hứa về request–response, dữ liệu, HTTP, lỗi, phiên bản, bảo mật, độ tin cậy, hiệu năng và tương thích quan trọng hơn việc ưu tiên một công nghệ theo thói quen.
