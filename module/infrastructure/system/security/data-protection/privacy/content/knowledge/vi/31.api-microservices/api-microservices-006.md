# Phân tách service theo mục đích dữ liệu

> **Chương:** API và microservices  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và quyền của chủ thể dữ liệu đến quản lý chia sẻ, lưu giữ, xóa dữ liệu, đánh giá tác động quyền riêng tư và Privacy by Design.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **mục đích xử lý dữ liệu** là gì và vì sao ranh giới service, API, kho lưu trữ và luồng sự kiện cần phản ánh mục đích đã xác định.
2. Phân biệt **phân tách theo mục đích xử lý**, **phân tách theo nghiệp vụ (bounded context)** và **phân tách theo độ nhạy dữ liệu**; biết cách phối hợp mà không tạo quá nhiều service.
3. Vẽ luồng dữ liệu cá nhân qua các service, xác định service sở hữu bản gốc, bản sao, bên nhận, thời hạn giữ và trách nhiệm thực hiện quyền chủ thể dữ liệu.
4. Thiết kế hợp đồng API/sự kiện chỉ chuyển những trường cần thiết, có kiểm tra danh tính, quyền, ngữ cảnh xử lý và điều kiện chia sẻ.
5. Áp dụng Privacy by Design cho analytics, marketing, vận hành và hỗ trợ khách hàng, gồm cả thay đổi lựa chọn, xóa dữ liệu và quản lý thông tin đã phát tán.
6. Đánh giá trade-off giữa tách dữ liệu và độ phức tạp vận hành, thử nghiệm các kịch bản vượt mục đích và sai lệch vòng đời dữ liệu.

## 2. Mục đích xử lý dữ liệu là gì?

**Mục đích xử lý** trả lời câu hỏi: **“Dữ liệu này được thu thập, sử dụng, chia sẻ hoặc giữ lại để thực hiện việc gì?”** Một hệ thống thương mại điện tử có thể xử lý cùng một địa chỉ email cho những mục đích rất khác nhau:

- Gửi thông báo đơn hàng hoặc xác nhận tài khoản.
- Trả lời yêu cầu hỗ trợ do khách hàng gửi.
- Thống kê chất lượng dịch vụ.
- Gửi chiến dịch marketing.
- Đáp ứng nghĩa vụ lưu chứng từ theo quy định áp dụng.

Các hoạt động này có thể khác nhau về **căn cứ xử lý**, nhu cầu dữ liệu, người có quyền truy cập, bên nhận, thời gian lưu và khả năng phản đối hoặc rút lựa chọn. Vì vậy, việc đã lưu email để thực hiện đơn hàng **không tự động cho phép** mọi service tiếp tục dùng email cho mọi mục đích.

Trong kiến trúc API và microservices, nếu nhiều service tự do lấy toàn bộ hồ sơ người dùng từ một “customer profile” dùng chung, tổ chức khó trả lời:

- Service nào thật sự cần từng trường dữ liệu?
- Ai đã dùng trường đó, cho mục đích nào?
- Khi người dùng đổi lựa chọn riêng tư, nơi nào phải dừng xử lý?
- Khi hết thời hạn hoặc có yêu cầu xóa, phải xử lý bản sao, log và sự kiện nào?
- Người nhận bên ngoài đã nhận gì và giữ bao lâu?

**Phân tách service theo mục đích dữ liệu** là cách tổ chức trách nhiệm, luồng trao đổi và kiểm soát để **mỗi thành phần chỉ xử lý dữ liệu cần cho mục đích được phép của nó**. Mục tiêu là giới hạn sự lan truyền của dữ liệu cá nhân và biến yêu cầu riêng tư thành ranh giới có thể kiểm tra được.

### 2.1. Phân tách mục đích không có nghĩa “mỗi mục đích một microservice”

Kiến trúc microservices thường bắt đầu từ **năng lực nghiệp vụ và bounded context**: quản lý tài khoản, đơn hàng, thanh toán, giao vận, hỗ trợ. Mục đích dữ liệu là **một chiều kiểm soát** cần được phản ánh trong và giữa các ranh giới ấy.

Một service có thể phục vụ vài mục đích hợp lệ nếu nó áp dụng được quy tắc riêng biệt về truy cập, lưu giữ và sử dụng. Ngược lại, hai service cùng làm việc với đơn hàng vẫn có thể cần **những bản chiếu dữ liệu (*data projection*) khác nhau** vì mục đích khác nhau.

| Cách phân tách | Câu hỏi chính | Ví dụ | Điểm cần lưu ý |
|---|---|---|---|
| Theo năng lực nghiệp vụ | Ai chịu trách nhiệm thực hiện hành vi nghiệp vụ? | Order Service, Shipping Service | Giúp làm rõ quyền sở hữu logic; chưa tự bảo đảm hạn chế mục đích |
| Theo mục đích xử lý | Dữ liệu được dùng **để làm gì**? | Vận chuyển, chăm sóc khách hàng, marketing | Gắn với căn cứ, quyền lựa chọn, thời hạn và bên nhận |
| Theo độ nhạy/miền tin cậy | Dữ liệu cần bảo vệ ở mức nào, ai được thấy? | Kho thông tin liên hệ, dịch vụ xử lý tài liệu nhạy cảm | Tăng kiểm soát truy cập, giảm vùng ảnh hưởng khi rò rỉ |
| Theo vòng đời | Khi nào tạo, cập nhật, lưu, xóa dữ liệu? | Kho sự kiện vận hành ngắn hạn, chứng từ có lịch lưu riêng | Tránh giữ dữ liệu mãi do dùng chung một bảng hoặc một topic |

**Thiết kế tốt là giao điểm của các chiều**, cân bằng giữa ranh giới nghiệp vụ hợp lý và khả năng thực thi kiểm soát quyền riêng tư.

## 3. Vì sao kiến trúc “mọi service lấy toàn bộ profile” có rủi ro?

Giả sử một ứng dụng có các service `Account`, `Order`, `Shipping`, `Support`, `Analytics` và `Marketing`. Mọi service đều gọi:

```http
GET /internal/customers/12345/full-profile
Authorization: Bearer SERVICE_CREDENTIAL
```

Phản hồi chứa:

```json
{
  "customerId": "12345",
  "fullName": "Khach Hang Mau",
  "email": "test-user@example.invalid",
  "phone": "+84-000-000-000",
  "deliveryAddress": "Dia chi minh hoa",
  "birthDate": "1994-05-12",
  "paymentCardDetails": "DO_NOT_INCLUDE",
  "marketingOptIn": false,
  "supportNotes": "Ghi chu minh hoa"
}
```

Đây là dữ liệu giả cho mục đích học tập. Mẫu API này vẫn thể hiện nhiều vấn đề:

1. **Thu thập vượt nhu cầu:** Shipping có thể cần địa chỉ giao hàng nhưng không cần ngày sinh, ghi chú hỗ trợ hoặc chi tiết thẻ.
2. **Lan truyền ngoài ý muốn:** mỗi service có thể cache, log, backup và xuất profile; số nơi chứa dữ liệu tăng nhanh.
3. **Khó kiểm tra mục đích:** cùng một response được dùng cho hỗ trợ, analytics và marketing; gateway không biết phần nào được phép đi tới đâu.
4. **Khó đổi quyền và xóa:** mỗi service có bản sao riêng, thời hạn lưu khác nhau, có thể bỏ sót khi người dùng yêu cầu thay đổi.
5. **Vùng ảnh hưởng lớn:** lỗi phân quyền tại một service nhỏ có thể làm lộ hồ sơ đầy đủ.
6. **Rủi ro thay đổi schema:** thêm trường nhạy cảm vào `full-profile` có thể khiến các service đang gọi tự động nhận thêm dữ liệu.

**Giải pháp khởi đầu:** loại bỏ endpoint trả mọi thứ cho mọi service; thiết kế API theo **năng lực và trường dữ liệu thực sự cần**, kết hợp kiểm soát người gọi, mục đích, đối tượng và thời hạn.

## 4. Phác họa kiến trúc theo mục đích

Một sơ đồ minh họa cho ứng dụng đặt hàng:

```mermaid
flowchart LR
    U["Khách hàng"] --> A["Account / Identity"]
    U --> O["Order Service"]
    A --> P["Policy & Preference Service"]
    O --> S["Shipping Service"]
    O --> B["Billing Service"]
    O --> E["Event Gateway / Contract"]
    P --> G["Purpose Policy Enforcement"]
    G --> E
    E --> N["Analytics: dữ liệu tối thiểu / tổng hợp"]
    E --> M["Marketing: chỉ khi đủ điều kiện"]
    A --> H["Support: thông tin theo phiên làm việc được phép"]
    O --> H
    X["Quyền chủ thể dữ liệu / xóa"] --> A
    X --> P
    X --> O
    X --> S
    X --> B
    X --> N
    X --> M
    X --> H
```

**Diễn giải:**

- `Account / Identity` quản lý danh tính và thông tin tài khoản; tránh biến nó thành API cung cấp mọi dữ liệu cá nhân cho mọi mục đích.
- `Order Service` xử lý giao dịch đặt hàng; `Shipping Service` nhận dữ liệu giao nhận cần thiết; `Billing Service` xử lý dữ liệu phục vụ chứng từ/đối soát theo chính sách riêng.
- `Policy & Preference Service` cung cấp trạng thái lựa chọn/chính sách xử lý. Trạng thái này chỉ là **một điều kiện** trong quyết định xử lý; không thay thế căn cứ pháp lý, hợp đồng hoặc chính sách áp dụng.
- `Event Gateway / Contract` là vị trí thực thi lược đồ, danh sách trường được chia sẻ, điều kiện và kiểm soát version. Nó **không phải** một “ống dẫn mặc định chuyển mọi event”.
- `Analytics` và `Marketing` có các mục đích riêng; không nên dùng chung kho định danh để tiện phát triển nếu không cần.
- Luồng thực hiện quyền chủ thể có nhiệm vụ phối hợp các bên giữ dữ liệu; sơ đồ này mô tả trách nhiệm, không hàm ý có thể xóa mọi bản ghi tức thì trong mọi trường hợp.

Không nhất thiết phải triển khai đúng số lượng service hay component trong sơ đồ. Có thể dùng một monolith phân module rõ ràng nếu nó **thực thi được giới hạn mục đích và vòng đời** tốt hơn một mạng microservice phức tạp.

## 5. Lập ma trận mục đích trước khi chọn ranh giới

Bắt đầu từ **bản đồ dữ liệu** thay vì chọn số lượng service theo sở thích công nghệ. Với mỗi hoạt động xử lý, ghi:

- **Mục đích cụ thể** và căn cứ xử lý phù hợp theo luật/chính sách áp dụng.
- **Dữ liệu tối thiểu**: trường nào là bắt buộc, trường nào có thể thay bằng mã hoặc số liệu tổng hợp.
- **Nguồn dữ liệu**: người dùng cung cấp, service khác, đối tác hoặc dữ liệu suy ra.
- **Người nhận / service xử lý**: danh sách rõ ràng, không phải “toàn bộ hệ thống”.
- **Thời hạn và thời điểm kết thúc mục đích**: khi nào cần xóa, ẩn danh, hoặc giữ theo nghĩa vụ khác.
- **Yêu cầu quyền chủ thể**: truy cập, sửa, xóa, phản đối, rút lựa chọn và ngoại lệ liên quan.
- **Rủi ro và biện pháp kiểm soát**: bản sao, ghép dữ liệu, quyền nội bộ, nhà cung cấp thứ ba.

### 5.1. Ví dụ ma trận cho dịch vụ thương mại

| Mục đích | Service chính | Dữ liệu cần thiết (minh họa) | Không cần nhận | Lưu giữ/quyền |
|---|---|---|---|---|
| Đăng nhập và quản lý tài khoản | Identity | ID tài khoản, trạng thái, thông tin xác thực đã bảo vệ | Lịch sử duyệt sản phẩm, ghi chú hỗ trợ | Theo vòng đời tài khoản và chính sách bảo mật |
| Xác nhận và thực hiện đơn hàng | Order | ID đơn, mặt hàng, trạng thái thanh toán, tham chiếu khách | Mật khẩu, dữ liệu marketing | Theo mục đích giao dịch và nghĩa vụ liên quan |
| Giao hàng | Shipping | ID lô hàng, người nhận, địa chỉ và số liên lạc nếu cần | Lịch sử tìm kiếm, ghi chú y tế, token thanh toán | Theo vận chuyển, khiếu nại và lịch giữ được duyệt |
| Lập chứng từ/đối soát | Billing | Mã đơn, khoản tiền, thông tin chứng từ bắt buộc | Cookie marketing, nội dung chat hỗ trợ | Theo nghĩa vụ chứng từ/đối soát áp dụng |
| Hỗ trợ khách hàng | Support | ID yêu cầu, tham chiếu đơn, thông tin liên hệ đủ để xử lý | Full profile mặc định, thông tin thẻ | Theo vòng đời ticket và lịch lưu đã xác định |
| Đo độ ổn định ứng dụng | Reliability | Route template, mã lỗi, độ trễ, correlation ID hợp lý | Request body, danh tính chi tiết, token | Log ngắn hạn theo mục đích chẩn đoán |
| Thống kê xu hướng mua | Analytics | Số lượng hoặc thống kê nhóm từ sự kiện đã tối thiểu hóa | Địa chỉ giao hàng, email, số điện thoại | Theo mục đích và chính sách analytics |
| Gửi nội dung tiếp thị | Marketing | Kênh liên hệ đủ điều kiện, lựa chọn và trạng thái chiến dịch | Hồ sơ giao dịch đầy đủ, ghi chú hỗ trợ | Chỉ khi đủ điều kiện xử lý; dừng khi không còn phù hợp |

Các ô “không cần nhận” là **rào chắn thiết kế**: API không nên trả những trường đó chỉ vì source service đã có sẵn.

### 5.2. Phân tích một trường qua nhiều mục đích

Một trường `email` có thể đi qua những luồng:

- **Identity:** xác minh tài khoản hoặc thông báo liên quan tới dịch vụ.
- **Order:** gửi biên nhận, nếu email là kênh cần thiết và được phép.
- **Support:** liên hệ trả lời ticket khi người dùng yêu cầu.
- **Marketing:** gửi thông tin quảng cáo theo mục đích và điều kiện xử lý riêng.

Tất cả đều là “email”, nhưng **quyền dùng và lịch lưu khác nhau**. Không nên cho Marketing gọi thẳng bảng Identity với quyền đọc mọi email chỉ vì hai đội cần cùng loại dữ liệu.

## 6. Từ ma trận tới ranh giới service

### 6.1. Bốn câu hỏi chọn ranh giới

1. **Service có một trách nhiệm nghiệp vụ rõ ràng không?** Nếu chủ yếu là “kho dữ liệu dùng chung cho mọi thứ”, ranh giới thường chưa tốt.
2. **Mục đích xử lý có thể được thi hành tại ranh giới đó không?** Kiểm tra ai được gọi API nào, nhận trường nào, trạng thái lựa chọn và các điều kiện bổ sung.
3. **Vòng đời dữ liệu có độc lập không?** Dữ liệu vận chuyển có thể hết mục đích sớm hơn chứng từ cần lưu theo quy định; nếu để chung một kho, việc xóa có trở nên mơ hồ không?
4. **Chi phí vận hành có tương xứng không?** Mỗi microservice thêm giao tiếp mạng, quyền truy cập, bản sao, trace, retry, backup và điểm thất bại.

**Nguyên tắc thực dụng:** tách service hoặc kho dữ liệu khi ranh giới đó giúp kiểm soát độc lập **năng lực nghiệp vụ, truy cập, lưu giữ hoặc chia sẻ**. Nếu chỉ cần khác nhau ở các trường đầu ra, đôi khi hai API projection có kiểm soát là đủ.

### 6.2. Dữ liệu thuộc về ai?

Phân biệt ba vai trò kỹ thuật:

- **Service quản lý nguồn chuẩn (*system of record*):** chịu trách nhiệm cho tính đúng và cập nhật của bản dữ liệu nghiệp vụ.
- **Service sử dụng:** nhận bản chiếu hoặc kết quả tính toán tối thiểu để thực hiện tác vụ; tránh sở hữu bản sao không có thời hạn.
- **Service điều phối quyền riêng tư:** tìm các nơi lưu, truyền yêu cầu sửa/xóa/dừng xử lý, thu thập phản hồi và xác minh hoàn tất.

Việc có một **nguồn chuẩn** không có nghĩa các service khác được bỏ qua kiểm soát, cũng không có nghĩa nguồn chuẩn sẽ xóa được mọi bản sao mà service khác tạo ra.

### 6.3. Mỗi service có database riêng có đủ không?

**Không.** Database riêng làm rõ quyền sở hữu và hạn chế truy cập trực tiếp, nhưng nếu mỗi service sao chép toàn bộ `customer_profile` sang database riêng thì bề mặt rủi ro còn lớn hơn.

Cần kiểm soát cả:

- **Trường đưa vào bản sao.**
- **Độ tươi và thời hạn lưu bản sao.**
- **Khả năng liên kết bản sao với cá nhân.**
- **Ai truy cập và mục đích sử dụng.**
- **Xóa/sửa đồng bộ khi phát sinh quyền hoặc thay đổi thông tin.**
- **Log, cache, search index, data warehouse và backup phát sinh từ bản sao.**

Đây là **data lineage**: biết dữ liệu bắt nguồn từ đâu, di chuyển và biến đổi qua thành phần nào, nằm ở đâu và phục vụ mục đích nào.

## 7. Thiết kế hợp đồng API theo mục đích

### 7.1. Tránh “get everything”

Một API generic như `GET /customers/{id}` trả toàn bộ profile khiến caller dễ dùng quá phạm vi. Thay vào đó, áp dụng **projection theo nghiệp vụ**:

```http
GET /internal/shipping-contacts?shipment_id=shp_42
Authorization: Bearer <service-access-token>
```

Phản hồi minh họa chỉ có thông tin cần thiết cho giao hàng:

```json
{
  "shipmentId": "shp_42",
  "recipientName": "Nguoi Nhan Mau",
  "deliveryAddress": "Dia chi gia dinh",
  "contactPhone": "+84-000-000-000",
  "validUntil": "2026-12-31T00:00:00Z"
}
```

Bên cung cấp cần tự xác minh:

- Service gọi **đã được xác thực** và có quyền với tác vụ giao hàng tương ứng.
- `shipment_id` thuộc đơn thực sự được giao cho tác vụ/đối tác được phép; không để caller chọn tùy ý ID người khác.
- Trường trả về đúng contract, không thêm thuộc tính mới một cách tự động.
- Thời hạn truy cập/caching và xử lý dữ liệu sau giao hàng được xác định.
- Việc sử dụng cho mục đích khác, ví dụ marketing, không được hưởng quyền theo API giao vận.

**Không coi một header do caller tự khai** như `X-Purpose: shipping` là bằng chứng đủ về mục đích. Một caller bị lỗi hoặc bị chiếm quyền có thể tự gửi bất kỳ giá trị nào. Quyết định phải dựa vào **danh tính service đã xác thực, quyền thực tế, luồng nghiệp vụ, policy và dữ kiện tin cậy từ server**.

### 7.2. Xác thực và ủy quyền giữa các service

Có thể phối hợp nhiều lớp:

| Lớp | Vai trò | Giới hạn cần hiểu |
|---|---|---|
| mTLS / bảo vệ đường truyền | Xác thực endpoint, mã hóa kênh kết nối | Không tự xác định caller được dùng dữ liệu cho mục đích gì |
| Token service-to-service có audience và scope | Hạn chế API/tài nguyên mà service được gọi | Scope quá rộng hoặc token bị lạm dụng vẫn có rủi ro |
| Quyền theo đối tượng (object-level authorization) | Kiểm tra người gọi có quyền với đơn/khách hàng cụ thể | Không thể chỉ dựa vào việc ID có tồn tại |
| Chính sách mục đích (purpose policy) | Xét căn cứ, lựa chọn, ràng buộc tác vụ, bên nhận | Cần nguồn dữ liệu đáng tin và phiên bản chính sách |
| Lược đồ field-level và response allowlist | Chỉ trả trường bắt buộc cho tác vụ | Cần kiểm soát thay đổi schema |
| Audit và thời hạn lưu | Giúp truy vết, xóa, quản lý ngoại lệ | Audit log cũng có thể là dữ liệu cá nhân |

**Quyền có thể cần đồng thời nhiều điều kiện:** caller được phép, đối tượng đúng, tác vụ được phép, dữ liệu cần thiết, căn cứ xử lý còn hiệu lực và trạng thái hạn chế được xét đúng. Nếu một điều kiện quan trọng chưa biết, thiết kế nên **từ chối hoặc trì hoãn** việc chia sẻ nhạy cảm theo chính sách, thay vì mặc định cho phép.

### 7.3. Ví dụ hàm áp dụng policy và allowlist

Ví dụ Python này minh họa **cấu trúc kiểm tra**, không phải sản phẩm phân quyền hoàn chỉnh:

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class ServiceIdentity:
    service_name: str
    scopes: frozenset[str]

SHIPPING_FIELDS = (
    "shipmentId",
    "recipientName",
    "deliveryAddress",
    "contactPhone",
)

def get_shipping_contact(
    caller: ServiceIdentity,
    shipment_id: str,
    shipment_repository,
    policy_engine,
) -> dict:
    # Danh tính caller phải được lấy từ lớp xác thực tin cậy,
    # không lấy từ body/header tự khai.
    if caller.service_name != "shipping-service":
        raise PermissionError("Caller not allowed")
    if "shipment.contact.read" not in caller.scopes:
        raise PermissionError("Missing scope")

    shipment = shipment_repository.get_authorized_shipment(
        shipment_id=shipment_id,
        carrier_service=caller.service_name,
    )
    if shipment is None:
        raise PermissionError("Shipment not assigned to caller")

    if not policy_engine.may_disclose_shipping_contact(
        shipment=shipment,
        recipient_service=caller.service_name,
    ):
        raise PermissionError("Purpose policy denied")

    # Repository/DTO giới hạn chính xác field.
    return {
        field: shipment[field]
        for field in SHIPPING_FIELDS
    }
```

Điểm cốt lõi của ví dụ là **kiểm tra mục đích và quyền trước khi trả dữ liệu**, sau đó dựng response từ danh sách trường cho phép. Trong triển khai thật, cần định nghĩa rõ trách nhiệm xác thực/mTLS hoặc token, bảo vệ dữ liệu ở tầng repository, hạn chế truy vấn hàng loạt, mã lỗi/log an toàn, test quyền theo đối tượng và kiểm soát những nơi caching.

Nếu Shipping thực sự cần dữ liệu mới, phải thay đổi contract có rà soát **mục đích, độ nhạy và thời hạn**, thay vì chuyển sang endpoint full profile.

## 8. Sự kiện bất đồng bộ: nơi dữ liệu dễ bị nhân bản

Microservices thường dùng event bus để tránh gọi đồng bộ. Nhưng một event phát qua broker có thể bị **nhiều consumer đăng ký**, lưu vào dead-letter queue, log, data lake và backup.

### 8.1. Event quá nhiều dữ liệu

```json
{
  "eventType": "OrderCreated",
  "orderId": "ord_1001",
  "customerId": "cus_700",
  "customerEmail": "sample@example.invalid",
  "recipientName": "Nguoi Nhan Mau",
  "shippingAddress": "Dia chi minh hoa",
  "products": ["sku-1"],
  "paymentToken": "DO_NOT_BROADCAST",
  "supportNotes": "DO_NOT_BROADCAST",
  "marketingPreferences": {"email": false}
}
```

Phát event này cho mọi consumer tạo rủi ro vì:

- Analytics chỉ cần số đơn hoặc giá trị được chuẩn hóa, không cần tên/địa chỉ.
- Marketing có thể cần một tín hiệu đủ điều kiện, không cần hồ sơ thanh toán hay địa chỉ.
- Hệ thống search/monitoring có thể vô tình lập index trường nhạy cảm.
- Consumer mới xuất hiện có thể đọc lại event cũ và nhận dữ liệu ngoài mục đích ban đầu.
- Việc xóa dữ liệu sau đó khó hơn vì broker, replay và DLQ lưu nhiều bản.

### 8.2. Event tối thiểu và projection theo consumer

Một event nghiệp vụ tối thiểu có thể như sau:

```json
{
  "eventType": "OrderCreated",
  "eventVersion": 2,
  "eventId": "evt_8a4c",
  "orderId": "ord_1001",
  "occurredAt": "2026-11-30T03:30:00Z"
}
```

Từ sự kiện này:

- Shipping chỉ nhận dữ liệu giao nhận qua API giới hạn theo **shipment**, với xác thực và ủy quyền.
- Billing nhận thông tin cần lập chứng từ theo contract riêng và thời hạn riêng.
- Analytics nhận event số liệu đã tổng hợp hoặc biến đổi theo mục đích, tránh gắn ID người dùng nếu không cần.
- Marketing nhận tín hiệu đã được policy kiểm tra khi có đủ điều kiện xử lý, chỉ mang những dữ liệu phục vụ chiến dịch.

Ngay cả `orderId` vẫn có thể được liên kết với một cá nhân ở một hệ thống khác: **pseudonymous ID không đồng nghĩa dữ liệu đã ẩn danh**. Phải xem quyền truy cập kho ánh xạ và khả năng kết hợp nguồn.

### 8.3. Gợi ý topology an toàn hơn

```mermaid
flowchart TD
    O["Order Service"] --> E["OrderCreated tối thiểu"]
    E --> R["Event router / policy"]
    R --> S["Shipping projection / topic giới hạn"]
    R --> B["Billing projection / topic giới hạn"]
    R --> A["Analytics projection: gộp/giảm chi tiết"]
    R --> M{"Marketing được phép?"}
    M -- "Có" --> C["Marketing projection riêng"]
    M -- "Không" --> D["Không phát hành dữ liệu marketing"]
    S --> L["TTL / sửa / xóa theo chính sách"]
    B --> L
    A --> L
    C --> L
```

**Tại sao không chỉ đặt tên topic theo mục đích?** Tên topic như `marketing-events` không ngăn một producer phát toàn bộ profile hoặc consumer dùng dữ liệu sai mục đích. Cần **contract, ACL, policy, schema validation, quyền replay và kiểm tra dữ liệu phát thực tế**.

### 8.4. Đặc tính của hệ thống bất đồng bộ cần quản lý

- **Retry và at-least-once delivery:** một sự kiện có thể đến lặp lại. Consumer phải idempotent khi xử lý đồng bộ dữ liệu và đặc biệt khi xóa.
- **Out-of-order:** sự kiện sửa/xóa có thể đến trước bản cập nhật cũ bị trì hoãn. Cần version, trạng thái/sequence hoặc cách từ chối dữ liệu cũ để tránh “hồi sinh” bản ghi.
- **Replay:** phục hồi một consumer từ log cũ có thể kéo về dữ liệu trước khi người dùng thay đổi lựa chọn. Cần policy replay và cơ chế áp dụng trạng thái mới nhất.
- **Dead-letter queue:** có thể chứa payload cá nhân rất lâu nếu không có TTL và quy trình xử lý.
- **Outbox/CDC:** giúp chuyển sự kiện nhất quán hơn, nhưng thay đổi dữ liệu lấy từ database có thể mang thêm trường nhạy cảm; chỉ xuất các thay đổi theo contract được duyệt.
- **Schema evolution:** trường mới phải qua rà soát quyền riêng tư; consumer cũ không nên tự nhận thêm trường do serializer “dump object”.

Khi doanh nghiệp cần phân tích lâu dài, cân nhắc **số liệu tổng hợp, khử định danh với rủi ro được đánh giá và giới hạn truy cập** thay vì lưu event chứa đầy đủ dữ liệu cá nhân vô hạn.

## 9. Quản lý căn cứ, lựa chọn và thay đổi mục đích

**“Purpose” không chỉ là một chuỗi trong access token.** Mỗi hoạt động xử lý cần căn cứ phù hợp, và việc thay đổi mục đích có thể cần đánh giá lại, thông báo, lựa chọn mới hoặc dừng sử dụng. Điều kiện cụ thể phụ thuộc pháp luật và bối cảnh xử lý.

### 9.1. Định danh purpose và policy như thế nào?

Có thể dùng một registry nội bộ để định nghĩa các mục đích:

| Purpose ID minh họa | Ý nghĩa | Hệ thống được dùng | Điều kiện tiêu biểu |
|---|---|---|---|
| `account_security` | Bảo vệ phiên và chống gian lận | Identity, Security | Đúng chức năng, giới hạn trường, phạm vi truy cập |
| `order_fulfillment` | Xử lý và giao đơn | Order, Shipping, Billing | Có đơn hợp lệ, dữ liệu cần thiết cho tác vụ |
| `customer_support` | Trả lời yêu cầu hỗ trợ | Support | Ticket liên quan, giới hạn nhân viên và thời gian |
| `service_reliability` | Theo dõi lỗi/độ trễ | Reliability | Log tối thiểu, TTL và quyền phù hợp |
| `product_analytics` | Hiểu xu hướng sản phẩm | Analytics | Đánh giá căn cứ xử lý, minimization và lựa chọn nếu áp dụng |
| `direct_marketing` | Tiếp thị trực tiếp | Marketing | Kiểm tra điều kiện xử lý/lựa chọn/phản đối theo ngữ cảnh |

Đây là **nhãn nội bộ**, không phải danh mục mục đích pháp lý chuẩn. Registry có thể gắn phiên bản chính sách, chủ sở hữu, dữ liệu được phép, retention và các service liên quan.

### 9.2. Tránh quy tắc “chỉ cần consent=true”

Không phải mọi xử lý đều dựa trên sự đồng ý, và **một giá trị boolean duy nhất không mô tả đầy đủ mục đích**. Trong trường hợp cần lựa chọn/đồng ý:

- Ghi nhận mục đích, phiên bản thông báo, trạng thái, thời điểm và nguồn thay đổi theo yêu cầu.
- Đồng bộ trạng thái với service cần thực thi; phân biệt sự kiện “đã xem banner” và “đã đồng ý”.
- Thiết kế **ngừng xử lý tiếp theo** khi người dùng phản đối hoặc rút lựa chọn trong phạm vi áp dụng.
- Kiểm tra tác động đến dữ liệu đã lưu hoặc chia sẻ; việc rút lựa chọn không tự động quy định giống nhau cho mọi bản ghi đã xử lý hợp lệ trong quá khứ.
- Có chính sách khi registry không khả dụng: đối với xử lý tùy chọn có rủi ro, không nên mặc định cho phép chỉ vì không kiểm tra được.
- Tránh đưa một ID toàn cục của người dùng vào mọi hệ thống chỉ để đồng bộ consent, nếu có cách liên kết giới hạn hơn.

### 9.3. Khi yêu cầu dùng lại dữ liệu cho mục đích mới

Giả sử Analytics đã tính số đơn theo tuần, nay Marketing muốn lấy lịch sử mua hàng ở mức cá nhân để phân nhóm quảng cáo.

Đừng tự động cấp quyền đọc topic của Order hoặc bảng dữ liệu Analytics. Cần:

1. Xác định rõ mục đích mới, loại dữ liệu và giá trị nghiệp vụ.
2. Kiểm tra tính phù hợp của căn cứ xử lý, kỳ vọng và thông báo dành cho người dùng theo yêu cầu áp dụng.
3. Xem có thể dùng **phân khúc gộp hoặc tiêu chí không nhận diện** thay thế dữ liệu cá nhân chi tiết không.
4. Đánh giá rủi ro, quyền truy cập, bên nhận, giữ/xóa và quyền người dùng.
5. Cấp luồng dữ liệu **riêng có contract**, có kiểm soát mục đích và điều kiện.
6. Ghi lại quyết định; thực hiện đánh giá tác động quyền riêng tư nếu mức rủi ro hoặc quy định yêu cầu.

Việc “dữ liệu đã nằm trong cùng công ty” không tự động hợp thức hóa việc tái sử dụng ngoài mục đích.

## 10. Vòng đời dữ liệu và quyền của chủ thể dữ liệu

Microservices làm dữ liệu phân tán. Vì vậy, kiến trúc phải thiết kế đường đi **sửa, hạn chế, dừng sử dụng và xóa** ngay từ đầu, không đợi tới khi có yêu cầu thực tế.

### 10.1. Phân loại bản lưu

Một hồ sơ khách hàng có thể tồn tại dưới các dạng:

1. Bản gốc ở Identity.
2. Tham chiếu đơn hàng ở Order.
3. Thông tin giao hàng tạm ở Shipping và đối tác vận chuyển.
4. Chứng từ ở Billing, có lịch lưu theo nghĩa vụ.
5. Ticket và file đính kèm ở Support.
6. Định danh sự kiện ở Analytics hoặc Marketing.
7. Bản sao cache, search index, log, tracing, backup và DLQ.

**Không thể đánh dấu “đã xóa” ở Identity rồi cho rằng mọi bản sao đã biến mất.** Cần sổ dữ liệu (data inventory), bộ điều phối và bằng chứng từ từng service/bên nhận.

### 10.2. Quy trình yêu cầu xóa minh họa

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant P as Privacy Request Service
    participant I as Identity
    participant O as Order
    participant S as Shipping
    participant B as Billing
    participant A as Analytics
    U->>P: Yêu cầu xóa/giới hạn xử lý
    P->>P: Xác thực người yêu cầu, phân loại phạm vi
    P->>I: Kiểm tra bản ghi và điều kiện
    P->>O: Kiểm tra giao dịch và nghĩa vụ
    P->>S: Kiểm tra dữ liệu giao nhận
    P->>B: Kiểm tra dữ liệu cần lưu theo nghĩa vụ
    P->>A: Kiểm tra bản sao / định danh
    I-->>P: Kết quả và tác vụ xử lý
    O-->>P: Kết quả và tác vụ xử lý
    S-->>P: Kết quả và tác vụ xử lý
    B-->>P: Kết quả và ngoại lệ có căn cứ
    A-->>P: Kết quả và tác vụ xử lý
    P->>P: Điều phối, retry, đối soát, ghi bằng chứng
    P-->>U: Thông báo kết quả theo quy định
```

**Những điểm cần có trong triển khai:**

- Xác minh người yêu cầu, xác định danh tính và phạm vi một cách an toàn.
- Nhận diện nghĩa vụ **phải giữ** một số chứng từ hoặc ngoại lệ hợp lệ; xử lý xóa/hạn chế theo cơ sở thực tế, không tự động xóa dữ liệu bắt buộc phải lưu.
- Gửi tác vụ có `requestId`, `subjectReference` hoặc định danh nội bộ tương ứng, `action` và thời hạn; hạn chế tối đa dữ liệu nhạy cảm trong thông điệp.
- Dùng **idempotent handler** để xử lý retry, tránh xóa nhầm đối tượng nếu ID tái sử dụng.
- Cập nhật search index, cache, kho phân tích và nơi đã xuất dữ liệu, không chỉ hàng trong database chính.
- Theo dõi trạng thái `pending`/`completed`/`exception`/`failed`, lý do hợp lệ và thời gian xử lý; giới hạn người được xem chi tiết yêu cầu.
- Với backup, định nghĩa lịch lưu và quy trình xử lý khi restore để không làm hồi sinh dữ liệu đã được xử lý yêu cầu; không hứa xóa vật lý ngay từ mọi bản sao khi chưa đáp ứng được.
- Đối tác xử lý dữ liệu phải có trách nhiệm phối hợp phù hợp với hợp đồng/chính sách và yêu cầu áp dụng.

### 10.3. Hạn lưu theo mục đích

| Nơi lưu | Cách đặt thời hạn | Ví dụ hành động kết thúc |
|---|---|---|
| Kho dữ liệu nghiệp vụ | Theo chức năng và nghĩa vụ có liên quan | Xóa, hạn chế truy cập hoặc giữ có căn cứ |
| Read model của service khác | TTL và vòng đời được thỏa thuận với nguồn | Xóa bản sao khi không còn tác vụ |
| Event broker / DLQ | Chính sách TTL, quyền replay và hạn giữ payload | Xóa hết hạn; kiểm soát tác vụ khôi phục |
| Cache/search index | TTL, invalidation và cơ chế đồng bộ xóa | Loại bản ghi khi có sự kiện cập nhật/xóa |
| Analytics | Theo mục đích, mức nhận dạng và căn cứ | Xóa, giảm chi tiết, tổng hợp hoặc ẩn danh theo đánh giá |
| Log/trace | Thời hạn chẩn đoán tối thiểu | Xóa theo lịch, tránh log payload cá nhân ngay từ đầu |
| Bên thứ ba | Hợp đồng, mục đích, lịch lưu và đầu mối yêu cầu | Phối hợp xóa/hạn chế và xác minh khi cần |
| Backup | Chính sách backup/restore và hạn lưu | Hết hạn an toàn và chặn phục hồi dữ liệu sai phạm vi |

**Ghi chú:** con số TTL phải được xác định bởi chính sách tổ chức và yêu cầu cụ thể, không suy từ ví dụ kỹ thuật. Đừng để thời hạn mặc định của message broker hoặc data lake quyết định vòng đời dữ liệu cá nhân.

## 11. Data minimization ở từng ranh giới

**Giảm thu thập** phải diễn ra khi dữ liệu đi qua mỗi ranh giới, không chỉ khi người dùng nhập biểu mẫu.

### 11.1. Bốn hình thức tối thiểu hóa

- **Giảm trường:** Shipping chỉ nhận tên/địa chỉ cần giao, không nhận ghi chú hỗ trợ hoặc thông tin marketing.
- **Giảm độ chi tiết:** Analytics nhận nhóm tuổi, khu vực lớn và số liệu gộp nếu mục tiêu không cần ngày sinh hoặc địa chỉ cụ thể.
- **Giảm thời gian:** token hoặc dữ liệu liên hệ theo shipment có thời hạn; không giữ bản sao sau khi hoàn thành và hết nhu cầu hợp lệ.
- **Giảm người nhận:** chỉ service và đối tác cần cho nghiệp vụ mới được nhận; cấp theo scope, object và purpose.

Có thể kết hợp **pseudonymization, tokenization, mã hóa, masking/redaction và tổng hợp** tùy tình huống; các kỹ thuật này bổ trợ cho chính sách mục đích nhưng **không tự biến dữ liệu thành ẩn danh hoặc cho phép dùng dữ liệu vào mọi mục đích**.

### 11.2. Không sử dụng shared database để bỏ qua API

Nếu Analytics đọc trực tiếp bảng Identity từ database dùng chung, mọi kiểm tra purpose và field projection trong API đều có thể bị bỏ qua.

Các biện pháp:

- Dùng quyền database theo service, hạn chế truy cập bảng/schema và dữ liệu hàng/cột khi phù hợp.
- Chỉ cung cấp dữ liệu qua API, view hoặc pipeline đã được kiểm soát mục đích.
- Xác minh service account không có quyền đọc vượt nhu cầu, kể cả trong môi trường staging, công cụ BI và notebook.
- Kiểm tra chính sách export/batch query, vì bulk export có thể nguy hiểm hơn endpoint từng bản ghi.
- Đánh giá các “đường tắt tạm thời” khi debug, backfill hoặc migration; chúng thường biến thành luồng sử dụng lâu dài.

## 12. Logs, tracing và observability cũng là nơi xử lý dữ liệu

Ranh giới mục đích bị phá vỡ nếu API trả ít trường nhưng hệ thống quan sát lại ghi toàn bộ payload.

**Những nguồn rủi ro:** access log, query string, request/response body, exception stack, span attributes, baggage, audit trails, dead-letter queue và file export cho đội hỗ trợ.

Thiết kế nên:

1. Ghi các sự kiện theo **allowlist**: route template, mã lỗi, độ trễ, trạng thái, request ID không chứa dữ liệu cá nhân.
2. Không ghi credential, token, dữ liệu thẻ, địa chỉ, số điện thoại hay toàn bộ DTO theo mặc định.
3. Giới hạn trace baggage và correlation ID; không dùng email làm trace ID.
4. Phân quyền xem log theo dịch vụ/mục đích, có TTL, mã hóa và audit.
5. Redact dữ liệu nhạy cảm khi không thể loại từ nguồn, nhưng không tin rằng redaction ở dashboard sẽ xóa mọi bản sao trước đó.
6. Khi điều tra cần dữ liệu cá nhân đặc biệt, dùng quy trình truy cập ngoại lệ có phê duyệt, giới hạn thời gian, ghi nhận người xem và dọn bản xuất.

**Ví dụ:** với lỗi gửi hàng, thay vì ghi JSON địa chỉ giao nhận vào log, ghi `shipmentId` thuộc môi trường có quyền tra cứu thích hợp, mã lỗi `ADDRESS_VALIDATION_FAILED` và service version. Ngay cả `shipmentId` cũng có thể liên kết với cá nhân nên phải có phân quyền và thời hạn.

## 13. Thực hành kiểm soát thay đổi và quản trị

### 13.1. Người chịu trách nhiệm ở đâu?

| Vai trò | Trách nhiệm trong thiết kế |
|---|---|
| Chủ nghiệp vụ / chủ mục đích | Xác định mục đích, giá trị cần dùng, hạn lưu và người nhận |
| Product / privacy / pháp lý theo tổ chức | Đánh giá cơ sở, thông báo, lựa chọn, quyền chủ thể và yêu cầu đánh giá tác động |
| Đội sở hữu service nguồn | Kiểm soát schema, API, dữ liệu gốc, quyền và change review |
| Đội sở hữu service nhận | Bảo đảm dùng đúng mục đích, quản lý bản sao, xóa và logging |
| Đội platform / security | Danh tính service, mTLS/token, policy, ACL broker, secret, audit và giám sát |
| Đội vận hành dữ liệu / đối tác | Quản lý lineage, export, data lake, thời hạn, truy cập và chia sẻ ngoài |

Ranh giới trách nhiệm rõ giúp tránh một failure mode phổ biến: đội nguồn cho rằng bên nhận tự chịu trách nhiệm, còn đội nhận cho rằng dữ liệu đã được “privacy-approved” vì có API.

### 13.2. Checklist khi thêm một API hoặc event

Trước khi merge hoặc phát hành một contract mới, đánh giá:

- **Mục đích** đã được định nghĩa, chủ sở hữu duyệt và người nhận được xác định chưa?
- **Dữ liệu tối thiểu** có thể thay bằng tham chiếu, số liệu nhóm hoặc truy vấn tổng hợp không?
- Caller được xác thực và kiểm tra **quyền theo đối tượng** chưa?
- Quyết định chia sẻ có dùng **dữ kiện tin cậy** thay vì header caller tự khai không?
- Các **field nhạy cảm** có được chỉ định rõ; schema có cho phép thêm trường ngoài dự kiến không?
- Cần kiểm tra trạng thái **lựa chọn/quyền phản đối/hạn chế** ở thời điểm nào?
- Consumer có lưu, cache, log, lập chỉ mục hoặc chia sẻ cho bên thứ ba không?
- Từng bản sao có **TTL, chủ sở hữu và cách xóa/sửa** rõ không?
- Khi gửi event, quyền subscription, replay, DLQ và backfill đã được hạn chế chưa?
- Nếu thay mục đích, có trigger rà soát lại chính sách và đánh giá tác động không?

Không nhất thiết một nhóm riêng phải ký duyệt mọi dòng code; quan trọng là **quy trình rà soát dựa trên mức rủi ro và có bằng chứng**.

## 14. Kiểm thử các ranh giới mục đích

Một hệ thống chỉ an toàn khi chính sách được kiểm thử trong các luồng thành công, thất bại và tái xử lý dữ liệu.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Shipping gọi API lấy địa chỉ của đơn được giao | Chỉ được nhận trường cần giao; không có email marketing, thẻ hoặc ghi chú hỗ trợ |
| Shipping thay `shipment_id` sang đơn không được giao | Bị từ chối; không tiết lộ thông tin qua lỗi |
| Marketing gọi endpoint Shipping | Bị từ chối dù caller biết ID hợp lệ |
| Consumer thêm trường PII mới vào event serializer | Schema/contract kiểm tra và chặn hoặc yêu cầu review |
| Người dùng thay đổi lựa chọn về marketing | Luồng tiếp thị bị dừng khi cần; bản sao và hệ thống liên quan được xử lý đúng |
| Policy service tạm không khả dụng | Không tự phát tán dữ liệu xử lý tùy chọn chưa được chứng minh quyền |
| Consumer replay event cũ sau lệnh xóa | Không tái tạo bản ghi đã bị xử lý yêu cầu nếu không có căn cứ và trạng thái mới nhất |
| DLQ chứa event có ID cá nhân | Quyền, TTL và cơ chế xử lý xóa được áp dụng |
| Support mở ticket của người không liên quan | Kiểm tra đối tượng/quyền nội bộ từ chối |
| API error hoặc trace có DTO cá nhân | Log được tối thiểu hóa; không chứa dữ liệu cấm |
| Gửi bản báo cáo cho đối tác ngoài | Chỉ có dữ liệu cần thiết, hợp đồng/điều kiện và thời hạn xử lý phù hợp |

### 14.1. Kiểm thử hợp đồng (contract test) theo tập trường

Ví dụ test minh họa bằng Python:

```python
ALLOWED_SHIPPING_RESPONSE_FIELDS = {
    "shipmentId",
    "recipientName",
    "deliveryAddress",
    "contactPhone",
    "validUntil",
}

def test_shipping_response_has_no_extra_fields(api_client):
    response = api_client.get(
        "/internal/shipping-contacts?shipment_id=shp_test",
        headers={"Authorization": "Bearer TEST_SERVICE_TOKEN"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert set(payload).issubset(ALLOWED_SHIPPING_RESPONSE_FIELDS)
    assert "paymentToken" not in payload
    assert "supportNotes" not in payload

def test_cannot_read_another_carriers_shipment(api_client):
    response = api_client.get(
        "/internal/shipping-contacts?shipment_id=shp_other_carrier",
        headers={"Authorization": "Bearer TEST_SERVICE_TOKEN"},
    )
    assert response.status_code in (403, 404)
```

**Giới hạn:** test trên cần fixture tạo shipment, token thử và API đã triển khai đúng. Việc kiểm tra field chỉ phát hiện dữ liệu thừa ở dạng response; vẫn phải kiểm tra nội dung ẩn trong trường tự do, metadata, log, event bus và quy trình xóa.

### 14.2. Các chỉ số giám sát

- Số API/event contract có **purpose owner, field allowlist, TTL và bên nhận** được ghi nhận.
- Số lần policy từ chối truy cập ngoài mục đích và thời gian khắc phục cấu hình sai.
- Số bản sao không có người sở hữu hoặc không rõ hạn lưu.
- Tỷ lệ consumer xử lý yêu cầu sửa/xóa đúng hạn theo chính sách.
- Số topic, DLQ hoặc export có dữ liệu cá nhân ngoài schema.
- Số yêu cầu đổi mục đích hoặc thêm bên nhận đã được rà soát.
- Độ trễ đồng bộ trạng thái quyền riêng tư giữa các service và khả năng xử lý khi policy unavailable.

Chỉ số vận hành không nên làm phát sinh một bảng giám sát mới chứa thông tin cá nhân không cần thiết.

## 15. Tình huống thực hành: tách Analytics và Marketing khỏi Order

**Bối cảnh:** công ty muốn dùng dữ liệu đơn hàng cho hai nhu cầu:

- Đội sản phẩm cần tỷ lệ hoàn thành đơn theo tuần, loại sản phẩm và khu vực lớn.
- Đội marketing muốn gửi chiến dịch cho khách hàng có quan tâm tới một nhóm hàng.

Hệ thống ban đầu có một bảng `orders` chứa email, địa chỉ, sản phẩm và giá trị đơn. Cả hai đội được cấp truy cập read-only tới bảng; báo cáo BI định kỳ xuất dữ liệu sang nhà cung cấp phân tích.

### 15.1. Phương án 1 — Dùng chung toàn bộ bảng

Lợi thế là triển khai nhanh, ít API. Nhưng Analytics nhận dữ liệu cá nhân không cần cho báo cáo tổng thể; Marketing có thể dùng lịch sử giao dịch mà chưa được kiểm tra mục đích. Các bản BI export, cache và môi trường thử nghiệm đều là nơi phát sinh bản sao.

Đây là **thiết kế kém về kiểm soát mục đích**, dù quyền database đang là read-only và kênh truy cập có mã hóa.

### 15.2. Phương án 2 — Contract riêng cho từng mục đích

- Order duy trì nguồn nghiệp vụ cho đơn hàng và ràng buộc được duyệt.
- Analytics nhận projection gồm `week`, `productCategory`, `regionBucket`, `orderCount` và các tổng số phù hợp. Xem xét nhóm nhỏ, dữ liệu hiếm và việc trừ các báo cáo để tránh suy ra cá nhân.
- Marketing chỉ nhận danh sách liên hệ hoặc tín hiệu phân khúc khi **điều kiện xử lý cụ thể** được policy kiểm tra; giới hạn field, nguồn và thời hạn.
- Xử lý thay đổi lựa chọn marketing như một luồng nghiệp vụ có trạng thái và phản hồi từ consumer.
- Không cho BI hoặc Marketing đọc trực tiếp database Order; mọi export có chủ sở hữu, mục đích, người nhận và thời hạn.
- Nếu cần phân tích ở mức cá nhân thực sự, thiết lập mục đích và đánh giá riêng, với điều kiện truy cập và dữ liệu tối thiểu tương ứng. Không ép mọi báo cáo thành dữ liệu gộp nếu nhu cầu hợp lệ cần độ chi tiết hơn, nhưng phải có lý do và kiểm soát.

**Kết quả mong đợi:** đội sản phẩm vẫn đo xu hướng; đội marketing chỉ xử lý dữ liệu phù hợp với mục đích và điều kiện; nơi có dữ liệu cá nhân được giới hạn, giúp việc thực hiện quyền và xóa thuận lợi hơn.

### 15.3. Quyết định thiết kế cần ghi lại

1. Ma trận purpose–service–field–recipient–retention đã phê duyệt.
2. API và event contract, phiên bản và cơ chế kiểm soát trường.
3. Cơ chế policy, danh tính service và object authorization.
4. Sơ đồ lineage và danh sách bản sao, bao gồm warehouse, log và backup.
5. Luồng thay đổi lựa chọn, yêu cầu xóa và cách xử lý retry/replay.
6. Kiểm thử, chỉ số giám sát và quyết định đánh giá tác động quyền riêng tư khi cần.

## 16. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Microservices tự động bảo đảm riêng tư.” | Mỗi service có thể tạo thêm bản sao; cần ranh giới dữ liệu, mục đích và quyền được thực thi. |
| “Mỗi service có database riêng nên đã tách dữ liệu.” | Nếu sao chép full profile và giữ vô thời hạn thì rủi ro vẫn cao. |
| “Đã có OAuth scope là bảo đảm đúng mục đích.” | Cần kiểm tra luồng nghiệp vụ, đối tượng, dữ liệu và chính sách; scope có thể quá rộng. |
| “Header `X-Purpose` do caller gửi là bằng chứng hợp lệ.” | Giá trị tự khai có thể bị giả; policy cần dựa trên danh tính và trạng thái đáng tin. |
| “Event nội bộ thì có thể phát mọi trường.” | Broker, DLQ, consumer mới, replay và export làm dữ liệu lan rộng. |
| “Mã khách hàng là dữ liệu ẩn danh.” | ID ổn định thường liên kết được về một người và vẫn cần kiểm soát. |
| “Xóa ở service nguồn thì mọi nơi tự hết dữ liệu.” | Cache, read model, log, warehouse, đối tác và backup cần xử lý theo vòng đời. |
| “Mọi quyền xử lý đều dựa trên consent=true.” | Căn cứ xử lý và cơ chế lựa chọn phụ thuộc mục đích, pháp luật và hoàn cảnh. |
| “Phân tách tốt nhất là tạo service riêng cho từng trường.” | Quá nhiều service tạo chi phí và đường dữ liệu mới; hãy chọn ranh giới có ý nghĩa nghiệp vụ và kiểm soát được. |
| “Mã hóa dữ liệu là đủ.” | Mã hóa bảo vệ bí mật ở mức nhất định nhưng không giới hạn mục đích dùng bởi người có quyền giải mã. |

## 17. Checklist kiến trúc Privacy by Design

- [ ] Đã xác định các **mục đích xử lý cụ thể** cho từng nhóm dữ liệu cá nhân và người chủ mục đích.
- [ ] Đã lập ma trận dữ liệu tối thiểu, người nhận, căn cứ xử lý, thời hạn và chính sách chia sẻ.
- [ ] Có service nguồn rõ ràng và **tránh fan-out full profile** cho các consumer.
- [ ] API contract/sự kiện có field allowlist, version và review khi thêm trường hoặc consumer.
- [ ] Mọi caller được xác thực và kiểm tra **quyền theo đối tượng và tác vụ**, không chỉ biết ID.
- [ ] Policy mục đích dựa trên nguồn tin cậy, trạng thái quyền riêng tư và các ràng buộc thực tế.
- [ ] Broker, topic, DLQ, cache, search index, warehouse và bên nhận có quyền và TTL được duyệt.
- [ ] Luồng thay đổi lựa chọn, hạn chế xử lý và thực hiện quyền chủ thể được thiết kế, có thử retry/replay.
- [ ] Đã đánh giá cách xử lý dữ liệu khi service lỗi, policy unavailable hoặc có yêu cầu xử lý dữ liệu quá hạn.
- [ ] Log/trace và bản xuất debug được tối thiểu hóa, không chứa toàn bộ DTO cá nhân.
- [ ] Có data lineage, owner, lịch xóa, cơ chế xử lý backup/restore và ngoại lệ có căn cứ.
- [ ] Đã kiểm tra nhu cầu DPIA/đánh giá tác động, minh bạch và quan hệ với bên xử lý thứ ba theo yêu cầu áp dụng.

## 18. Tự kiểm tra

**Câu 1.** Shipping chỉ cần địa chỉ giao hàng nhưng đang có quyền `GET /customers/{id}/full-profile`. Điều gì nên thay đổi trước tiên?

**Gợi ý:** Rà soát nhu cầu chính xác, tạo contract chỉ trả thông tin của shipment được phép, kiểm tra caller và đối tượng, đồng thời loại luồng full profile và các bản sao không cần.

**Câu 2.** Order phát event `OrderCreated` chứa email, số điện thoại và địa chỉ vào một topic có 20 consumer. Vì sao điều này khác với việc một service gọi API giới hạn để lấy địa chỉ?

**Gợi ý:** Event có thể được nhiều bên đọc/replay/copy và lưu lâu; khó thu hồi và kiểm soát mục đích. API giới hạn theo tác vụ có thể kiểm tra quyền tại thời điểm truy cập và chỉ cấp trường cần thiết, dù vẫn phải quản lý cache và log.

**Câu 3.** Caller gửi `X-Purpose: customer_support` tới API lấy ghi chú hỗ trợ. Chỉ riêng header đó có đủ để cho phép truy cập không?

**Gợi ý:** Không. Caller có thể tự khai bất kỳ purpose nào. Phải xác thực service/người dùng, kiểm tra ticket liên quan, phạm vi quyền, chính sách và mục đích thực tế.

**Câu 4.** Người dùng yêu cầu xóa dữ liệu tài khoản nhưng có hóa đơn phải giữ theo nghĩa vụ áp dụng. Có nên xóa mọi dữ liệu ở mọi service ngay không?

**Gợi ý:** Phải phân loại theo mục đích và nghĩa vụ, xóa/hạn chế phần cần xóa, giữ phần có căn cứ trong phạm vi tối thiểu và thông báo kết quả phù hợp; theo dõi các bản sao, backup và bên nhận.

**Câu 5.** Một consumer đã nhận sự kiện `DeleteSubject`, nhưng sau khi xử lý nó replay các event cũ và tạo lại dữ liệu cá nhân. Thiết kế thiếu gì?

**Gợi ý:** Thiếu quản lý trạng thái mới nhất/tombstone hoặc phiên bản, quyền replay và idempotency. Cần thiết kế để sự kiện cũ không tự hồi sinh dữ liệu đã bị xử lý yêu cầu khi không có căn cứ.

**Câu 6.** Vì sao đôi khi một monolith tách module rõ ràng tốt hơn nhiều microservice về quyền riêng tư?

**Gợi ý:** Điều quan trọng là khả năng thực thi ranh giới mục đích, truy cập, chia sẻ và vòng đời. Quá nhiều service có thể làm tăng dữ liệu qua mạng, cache, log, bản sao và chi phí đồng bộ chính sách.

### Ghi nhớ cốt lõi

**Phân tách service theo mục đích dữ liệu** nghĩa là biến nguyên tắc **chỉ thu thập, sử dụng và chia sẻ dữ liệu cần cho mục đích cụ thể** thành ranh giới kỹ thuật có thể thực thi và kiểm tra. Ranh giới đó nằm ở **API, event, quyền truy cập, bản sao, retention và luồng thực hiện quyền riêng tư**, đồng thời phải phù hợp với trách nhiệm nghiệp vụ. Microservices chỉ hỗ trợ Privacy by Design khi tổ chức quản lý được **dữ liệu đi đâu, ai dùng, để làm gì, trong bao lâu và cách dừng/xóa khi cần**.
