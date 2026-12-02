# Tối thiểu hóa dữ liệu trong response

> **Chương:** Tối thiểu hóa dữ liệu  
> **Phạm vi:** Thiết kế response của API, ứng dụng Java và các tích hợp sao cho chỉ tiết lộ dữ liệu cá nhân cần thiết cho mục đích, người nhận và ngữ cảnh cụ thể. Kết hợp Privacy by Design, giới hạn mục đích, thông báo minh bạch, quản lý chia sẻ, thời hạn lưu giữ, xóa dữ liệu, quyền của chủ thể và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích tại sao **trả quá nhiều trường dữ liệu trong response** là rủi ro quyền riêng tư ngay cả khi kết nối HTTPS và người gọi đã đăng nhập.
2. Xác định tập trường tối thiểu theo **mục đích sử dụng, vai trò, quyền theo đối tượng, giai đoạn nghiệp vụ và độ nhạy cảm**.
3. Dùng **DTO, projection, allowlist và kiểm soát phân quyền phía máy chủ** để giới hạn dữ liệu trả về trong Java/Spring Boot.
4. Nhận biết các vị trí dữ liệu bị tiết lộ ngoài JSON body như header, đường dẫn, thông báo lỗi, trường lồng nhau, log, tracing, cache hoặc phản hồi từ bên thứ ba.
5. Thiết kế kiểm thử đảm bảo response không vô tình xuất trường cá nhân khi entity hay schema thay đổi.
6. Liên hệ tối thiểu hóa response với giới hạn mục đích, bảo vệ quyền của chủ thể dữ liệu, quản lý chia sẻ và PIA/DPIA.

## 1. Response chỉ nên chứa dữ liệu người nhận thực sự cần

Giả sử một ứng dụng mua sắm có endpoint `GET /api/orders/{id}` để khách hàng xem trạng thái đơn hàng. Trong cơ sở dữ liệu, một bản ghi `Order` có thể chứa tên đầy đủ, địa chỉ giao hàng, số điện thoại, email, định danh tài khoản, trạng thái thanh toán, ghi chú nội bộ, thông tin rủi ro và lịch sử chăm sóc khách hàng.

Nếu màn hình chỉ hiển thị **mã đơn, trạng thái và tổng tiền**, response trả đủ các trường kể trên là quá mức. Việc người gọi có quyền xem **đơn hàng của mình** không có nghĩa mọi thuộc tính của đơn hàng đều cần đưa về trình duyệt.

**Response minimization** là việc lựa chọn và giới hạn dữ liệu mà một giao diện/API trả cho người nhận theo đúng nhu cầu đã xác định. Đây là một ứng dụng cụ thể của nguyên tắc **tối thiểu hóa dữ liệu**: không thu thập, truy xuất, truyền, công bố hoặc lưu thừa dữ liệu cá nhân khi có thể hoàn thành mục đích bằng ít dữ liệu hơn.

### 1.1. So sánh hai response

**Phản ví dụ — trả nguyên entity:**

```json
{
  "orderId": "11111111-1111-4111-8111-111111111111",
  "status": "SHIPPED",
  "totalAmount": 590000,
  "currency": "VND",
  "customerId": "22222222-2222-4222-8222-222222222222",
  "customerEmail": "customer@example.test",
  "customerPhone": "+84xxxxxxxxx",
  "deliveryAddress": "Địa chỉ chi tiết của khách hàng",
  "internalRiskScore": 0.74,
  "supportNotes": "Ghi chú chỉ dành cho nhân viên"
}
```

**Response phù hợp với màn hình theo dõi đơn cơ bản:**

```json
{
  "orderId": "11111111-1111-4111-8111-111111111111",
  "status": "SHIPPED",
  "totalAmount": 590000,
  "currency": "VND"
}
```

Trong ví dụ thứ hai, dữ liệu trả về vừa đủ cho mục đích đang xét. Mã đơn hàng vẫn có thể là dữ liệu cá nhân nếu liên kết được với khách hàng, nên vẫn cần kiểm tra người gọi có quyền xem đơn và có chính sách truy cập phù hợp.

**Không có một response tối thiểu duy nhất cho mọi trường hợp.** Khi khách mở màn hình chỉnh sửa địa chỉ giao hàng, một số trường địa chỉ có thể trở nên cần thiết; khi nhân viên giao nhận thực hiện giao hàng, họ có thể cần một phạm vi khác. Quyết định phải dựa trên **mục đích và bối cảnh**, không chỉ tên bảng dữ liệu.

## 2. Tối thiểu hóa response khác với phân quyền và che dữ liệu

| Khái niệm | Câu hỏi giải quyết | Ví dụ |
| --- | --- | --- |
| **Authentication (xác thực)** | Người gửi yêu cầu là ai? | Kiểm tra phiên đăng nhập hợp lệ |
| **Authorization (phân quyền)** | Người đó có được truy cập tài nguyên và thuộc tính tương ứng không? | Chỉ khách sở hữu đơn mới được xem dữ liệu đơn |
| **Response minimization** | Với thao tác cụ thể, cần trả **những trường nào**? | Màn hình danh sách chỉ cần mã, trạng thái, số tiền |
| **Masking/redaction** | Có cần che một phần trường được phép hiển thị không? | Hiển thị `***1234` thay cho số điện thoại đầy đủ |
| **Pseudonymization (bí danh hóa)** | Có thể giảm thông tin nhận diện trực tiếp bằng cách thay định danh không? | Dùng mã tham chiếu thay email trong một luồng |
| **Purpose limitation (giới hạn mục đích)** | Dữ liệu được sử dụng và tiết lộ vì mục đích nào? | Email giao dịch không tự động được trả cho API phân tích tiếp thị |

Các biện pháp bổ sung cho nhau. **Chỉ ẩn một trường bằng dấu sao không đồng nghĩa đã tối thiểu hóa** nếu response vẫn chứa nhiều thuộc tính không cần thiết. Cũng không được lấy phương án “mã hóa JSON trên đường truyền” để biện minh việc trả quá nhiều thông tin: HTTPS bảo vệ kênh truyền, nhưng dữ liệu vẫn đến client, trình duyệt, plugin, SDK hoặc người dùng API.

### 2.1. Rủi ro khi trả thừa trường

- **Tiết lộ trực tiếp:** người nhận thấy email, số điện thoại, địa chỉ hoặc ghi chú mà chức năng không cần.
- **Liên kết dữ liệu:** ID ổn định, vị trí, timestamp và trạng thái hành vi cho phép ghép với nguồn khác.
- **Truyền tiếp ngoài dự kiến:** client đưa nguyên response vào analytics, log trình duyệt, crash report hoặc công cụ hỗ trợ.
- **Tăng phạm vi sự cố:** nếu token hoặc tài khoản bị chiếm, API cung cấp nhiều dữ liệu hơn cần thiết.
- **Lưu giữ không kiểm soát:** cache của trình duyệt, proxy, CDN và bản export có thể giữ dữ liệu mà lẽ ra không được gửi.
- **Dùng lại sai mục đích:** một đội khác tận dụng trường “sẵn trong response” cho tính năng chưa được đánh giá.

Ngay cả khi người dùng được phép xem một số dữ liệu, việc tự động trả chúng trong mọi request có thể làm tăng rủi ro lộ dữ liệu không cần thiết.

## 3. Lập ma trận trường dữ liệu theo màn hình và mục đích

Trước khi viết DTO, hãy mô tả **người nhận, chức năng, trường cần và điều kiện cấp quyền**.

Ví dụ với hệ thống đơn hàng:

| Trường | Danh sách đơn của khách | Chi tiết giao hàng của khách | Công việc giao hàng | Báo cáo số đơn |
| --- | --- | --- | --- | --- |
| `orderId` | Có | Có | Có, nếu cần đối chiếu | Không cần ID từng đơn nếu chỉ tổng hợp |
| `status` | Có | Có | Có thể cần | Có thể tổng hợp theo trạng thái |
| `totalAmount` | Có | Có | Chỉ khi nghiệp vụ giao nhận cần | Dùng tổng số tiền theo nhóm nếu phù hợp |
| `currency` | Có | Có | Tùy chức năng | Có nếu báo cáo nhiều loại tiền |
| `deliveryAddress` | Không | Có khi mục đích hiển thị yêu cầu | Có trong phạm vi đơn đang giao | Không |
| `customerPhone` | Không | Chỉ khi có mục đích cần thiết | Có thể cần khi thực hiện giao nhận | Không |
| `customerEmail` | Không | Không mặc định | Không mặc định | Không |
| `customerId` | Không | Không mặc định | Không mặc định | Không nếu thống kê tổng hợp |
| `internalRiskScore` | Không | Không | Không | Không nếu chỉ đếm đơn |
| `supportNotes` | Không | Không | Không | Không |

Một số nội dung trong bảng là **giả định nghiệp vụ**, không phải quy định bắt buộc cho mọi ứng dụng. Các quyết định “có” cần được kiểm tra căn cứ xử lý, phân quyền và rủi ro riêng tư theo bối cảnh. Ví dụ, địa chỉ giao hàng chỉ nên cung cấp cho bên giao nhận **trong khoảng thời gian và phạm vi đơn được phân công**, không phải cho mọi nhân viên công ty vận chuyển.

### 3.1. Quy tắc “ba đúng”

Khi quyết định một trường xuất hiện trong response, phải đáp ứng đồng thời:

1. **Đúng mục đích:** trường giúp thực hiện hành động/màn hình cụ thể đã xác định.
2. **Đúng người nhận:** chủ thể/ứng dụng/dịch vụ nhận có quyền đối với đối tượng và thuộc tính.
3. **Đúng thời điểm và độ chi tiết:** trả trường ở mức chính xác, thời gian và số lượng bản ghi cần thiết.

Một màn hình chỉ cần hiển thị “đơn đang được giao” không cần các điểm GPS chi tiết của tài xế trong nhiều ngày. Nếu phải hiển thị vị trí thời gian thực, chỉ trả vị trí phục vụ đơn đang hoạt động với độ chính xác và thời hạn cần thiết.

## 4. Mô hình nguy cơ: response có thể rò rỉ ở đâu?

```mermaid
flowchart LR
    U[Người dùng / client] -->|Request| API[API Spring Boot]
    API --> SVC[Service và kiểm tra quyền]
    SVC --> DB[(Database)]
    DB --> SVC
    SVC --> DTO[DTO theo mục đích]
    DTO -->|JSON tối thiểu| U
    SVC -.->|Rủi ro nếu trả entity| LEAK[Trường không cần thiết]
    DTO -.-> CACHE[Browser / Proxy Cache]
    API -.-> LOG[Access Log / APM / Error]
    U -.-> SDK[Client SDK / Analytics]
    DTO -.-> PARTNER[Consumer / API Partner]
```

Sơ đồ mô tả những nơi dữ liệu có thể tiếp tục đi đến sau khi server tạo response. Cần phân biệt **dữ liệu thực sự được đưa vào body** với dữ liệu có thể xuất hiện trong **header, log, cache, SDK hoặc request/response tới dịch vụ ngoài**.

| Vị trí | Nguy cơ | Kiểm soát |
| --- | --- | --- |
| JSON body | Trường nội bộ bị serialize tự động | Response DTO và allowlist |
| Đối tượng lồng nhau | `customer`, `payment`, `address` kéo theo dữ liệu không cần | DTO con được định nghĩa riêng, không serialize entity graph |
| Mã lỗi/exception | Lỗi chứa email, query, token, ID của người khác | Error DTO an toàn, lọc dữ liệu trong log |
| HTTP header | `Location`, custom header hoặc token chứa PII | Chỉ đưa thông tin cần thiết; không đưa bí mật vào URL/header tùy tiện |
| HTTP cache | Client/CDN lưu response riêng tư | Chính sách cache phù hợp, ví dụ `Cache-Control: no-store` cho dữ liệu nhạy cảm |
| Log/APM/tracing | Ghi nguyên body, request, response hoặc span attributes | Filter và allowlist trường log |
| GraphQL | Client chọn thêm nhiều field trong schema | Phân quyền từng field và theo đối tượng, giới hạn schema/purpose |
| Event/WebSocket/SSE | Stream đẩy liên tục thuộc tính thừa | Event DTO riêng, scope subscription, kiểm soát fan-out |
| Đối tác/SDK | Gửi nguyên response sang công cụ ngoài | Contract và outbound allowlist theo mục đích |

## 5. Phản ví dụ trong Java: trả entity JPA trực tiếp

Giả sử entity sau tồn tại trong ứng dụng Spring Boot:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.UUID;

@Entity
@Table(name = "orders")
public class OrderEntity {
    @Id
    private UUID id;

    private UUID customerId;
    private String status;
    private BigDecimal totalAmount;
    private String currency;
    private String customerEmail;
    private String customerPhone;
    private String deliveryAddress;
    private String internalSupportNotes;

    // Constructors, getters, mappings được lược bớt.
}
```

**Phản ví dụ:**

```java
// Không nên: entity persistence trở thành hợp đồng JSON công khai.
@GetMapping("/api/orders/{id}")
public OrderEntity getOrder(@PathVariable UUID id) {
    return orderRepository.findById(id).orElseThrow();
}
```

Các vấn đề có thể phát sinh:

- Jackson serialize mọi getter được công khai, kể cả thuộc tính được bổ sung trong tương lai.
- Nếu có quan hệ JPA, response có thể tự kéo `customer`, `payment`, `lineItems`, làm lộ bản ghi lồng nhau hoặc gặp chu kỳ serialization.
- Ví dụ không kiểm tra người gọi có quyền xem `orderId`, tạo nguy cơ truy cập chéo tài khoản (IDOR/BOLA).
- Entity bị gắn thêm trường `internalSupportNotes` có thể làm **hợp đồng JSON thay đổi ngoài dự kiến**.
- Việc response thừa còn làm tăng payload, bề mặt tấn công và dữ liệu có thể bị client lưu lại.

Các annotation như `@JsonIgnore`, `@JsonView` và `@JsonProperty(access = WRITE_ONLY)` có thể hữu ích trong ngữ cảnh riêng, nhưng dễ tạo phụ thuộc giữa model lưu trữ và API công khai. Chúng **không thay thế phân quyền và DTO theo mục đích**. Dùng `@JsonIgnore` cũng không ngăn log hoặc một mapper khác đọc thuộc tính đó.

## 6. Cách làm trong Spring Boot: response DTO theo mục đích

### 6.1. Bắt đầu bằng DTO chỉ có trường được phép

Ví dụ Java 17:

```java
import java.math.BigDecimal;
import java.util.UUID;

public record OrderSummaryResponse(
    UUID orderId,
    String status,
    BigDecimal totalAmount,
    String currency
) {}
```

DTO chỉ có bốn trường phục vụ danh sách/trạng thái đơn hàng. Nếu một trường mới được thêm vào entity, DTO **không tự xuất thêm dữ liệu**.

Một số lưu ý:

- `UUID` không tự bảo đảm ẩn danh; `orderId` vẫn có thể liên kết tới người mua.
- `totalAmount` có thể là thông tin cá nhân theo ngữ cảnh khi đi cùng một đơn cụ thể.
- Không dùng chung DTO cho cả người mua, giao nhận, nhân viên hỗ trợ và báo cáo nếu nhu cầu dữ liệu khác nhau.

### 6.2. Giới hạn dữ liệu ngay ở tầng truy vấn

Việc ánh xạ từ entity đầy đủ sang DTO giúp tránh lộ ở HTTP response, nhưng ứng dụng vẫn đọc thêm trường nhạy cảm vào bộ nhớ. Khi hợp lý, có thể **chỉ truy xuất đúng cột cần thiết** bằng projection.

Ví dụ Spring Data JPA (để minh họa; giả định entity có thuộc tính như phần trước):

```java
import java.math.BigDecimal;
import java.util.UUID;

public interface OrderSummaryView {
    UUID getId();
    String getStatus();
    BigDecimal getTotalAmount();
    String getCurrency();
}
```

```java
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

public interface OrderReadRepository extends Repository<OrderEntity, UUID> {

    @Query("""
        select o.id as id,
               o.status as status,
               o.totalAmount as totalAmount,
               o.currency as currency
        from OrderEntity o
        where o.id = :id and o.customerId = :customerId
        """)
    Optional<OrderSummaryView> findSummaryForCustomer(
        @Param("id") UUID id,
        @Param("customerId") UUID customerId
    );
}
```

Câu truy vấn giới hạn cả **cột** lẫn **hàng**: chỉ chọn trường cần cho response và chỉ đọc đơn thuộc khách có ID tương ứng. Trong hệ thống thực tế, `customerId` phải được lấy từ **danh tính đã xác thực phía máy chủ**, không tin vào query param hoặc body do client tự khai.

### 6.3. Service kiểm tra người nhận trước khi trả kết quả

```java
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

public class OrderQueryService {
    private final OrderReadRepository orders;

    public OrderQueryService(OrderReadRepository orders) {
        this.orders = orders;
    }

    public OrderSummaryResponse getOwnOrder(
            UUID orderId, UUID authenticatedCustomerId) {

        var view = orders.findSummaryForCustomer(
                orderId, authenticatedCustomerId)
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Order not found"));

        return new OrderSummaryResponse(
                view.getId(),
                view.getStatus(),
                view.getTotalAmount(),
                view.getCurrency());
    }
}
```

Ví dụ dùng `404` chung cho đơn không tồn tại và đơn không thuộc người gọi để hạn chế suy đoán sự hiện diện của tài nguyên; việc chọn mã lỗi phải phù hợp hợp đồng API và chính sách an toàn. Đây là service minh họa, chưa có đầy đủ cấu hình Spring Security, xử lý giao dịch, phân trang hoặc kiểm soát tải.

**Chú ý:** Chỉ lọc theo `customerId` chưa đủ cho mọi mô hình phân quyền. Hệ thống B2B có thể cần tenant ID; trường hợp chia sẻ đơn có thể cần quan hệ ủy quyền; nhân viên hỗ trợ cần scope công việc. Chính sách phải được đánh giá cho **người, tài nguyên, mục đích và thuộc tính**.

### 6.4. Controller lấy danh tính từ nguồn tin cậy

Ví dụ giả định ứng dụng có principal `AppPrincipal` do lớp xác thực tạo ra:

```java
import java.util.UUID;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final OrderQueryService queryService;

    public OrderController(OrderQueryService queryService) {
        this.queryService = queryService;
    }

    @GetMapping("/{orderId}/summary")
    public OrderSummaryResponse getSummary(
            @PathVariable UUID orderId,
            @AuthenticationPrincipal AppPrincipal principal) {

        // AppPrincipal là kiểu ứng dụng tự định nghĩa.
        return queryService.getOwnOrder(
            orderId, principal.customerId());
    }
}
```

Các ví dụ là từng lát cắt để học; `AppPrincipal` phải được định nghĩa, xác thực và liên kết an toàn với tài khoản trong ứng dụng. Không dùng ví dụ như một endpoint production đã hoàn chỉnh.

### 6.5. Khi cần endpoint cho nhân viên hỗ trợ

Nhân viên hỗ trợ có thể cần một số thông tin mà người mua không cần trên màn hình danh sách. Đừng tự động tái sử dụng entity đầy đủ. Thiết kế **DTO và endpoint riêng** theo mục đích, ví dụ:

```java
public record DeliverySupportResponse(
    String orderReference,
    String deliveryStatus,
    String deliveryAddress
) {}
```

Chỉ trả địa chỉ giao hàng nếu nhân viên đang xử lý đúng yêu cầu được phân công, trong thời hạn cần thiết và được kiểm tra quyền phía máy chủ. Khi công việc chỉ cần xác nhận tỉnh/thành, không nên mặc định trả toàn bộ địa chỉ chi tiết. Việc nhân viên có role `SUPPORT` không tự động cho quyền xem **mọi** đơn hàng hoặc **mọi** thuộc tính cá nhân.

## 7. Hạn chế dữ liệu lồng nhau, collection và graph entity

Một response có vẻ nhỏ vẫn có thể lộ nhiều dữ liệu nếu chứa một đối tượng con không được kiểm soát:

```json
{
  "orderId": "11111111-1111-4111-8111-111111111111",
  "customer": {
    "name": "Người nhận",
    "email": "customer@example.test",
    "phone": "+84xxxxxxxxx",
    "addresses": [
      { "label": "Nhà riêng", "detail": "Địa chỉ riêng" },
      { "label": "Cơ quan", "detail": "Địa chỉ làm việc" }
    ]
  }
}
```

Màn hình hiển thị mã đơn không cần cả `customer`, càng không cần danh sách địa chỉ. Trong REST, GraphQL hoặc gRPC, phải rà soát **toàn bộ cây dữ liệu**, bao gồm collection, đối tượng liên kết và metadata.

### 7.1. Tách DTO con theo chức năng

Ví dụ màn hình giao hàng chỉ cần tóm tắt điểm nhận:

```java
public record DeliveryLocationSummary(
    String city,
    String district
) {}

public record DeliveryProgressResponse(
    String orderReference,
    String deliveryStatus,
    DeliveryLocationSummary destination
) {}
```

Lựa chọn độ chính xác cần theo mục đích. Nếu chức năng giao nhận thực tế đòi địa chỉ đầy đủ, chỉ trả địa chỉ cho đúng bên giao nhận được phân công. Nếu chỉ hiển thị vùng giao dự kiến, `city` và `district` có thể đủ. Giảm số trường không phải lý do để làm chức năng không thể sử dụng; mục tiêu là **đủ dùng, không vượt mức**.

### 7.2. Phân trang và giới hạn khối lượng

Một endpoint trả đúng loại trường nhưng **trả quá nhiều bản ghi** vẫn có thể vi phạm mục đích và tạo rủi ro:

```http
GET /api/orders?limit=1000000
```

Cần xác định số lượng mặc định, giới hạn tối đa, lọc theo chủ thể/tenant, thời gian và mục đích. Phân trang không thay thế phân quyền; nó chỉ giới hạn khối lượng mỗi lần nhận.

Với tính năng tìm kiếm, đừng trả danh sách toàn bộ khách hàng chỉ để autocomplete một tên. Có thể trả số lượng kết quả giới hạn và thuộc tính phân biệt tối thiểu, tránh cho phép dò hàng loạt email/số điện thoại qua endpoint gợi ý.

## 8. Cho client chọn trường: tiện nhưng phải có allowlist phía server

Một số API hỗ trợ `?fields=orderId,status` hoặc GraphQL cho phép chọn field. Điều này có thể giảm tải mạng, nhưng **không đủ để bảo đảm quyền riêng tư**.

Ví dụ một yêu cầu độc hại:

```http
GET /api/orders/11111111-1111-4111-8111-111111111111?fields=internalRiskScore,customerEmail
```

Nếu server xây câu truy vấn trực tiếp từ tên field do client gửi, người gọi có thể yêu cầu thuộc tính không được phép.

Để hỗ trợ sparse fieldsets an toàn:

1. Server định nghĩa tập trường **được phép cho từng endpoint, mục đích và vai trò**.
2. Kiểm tra quyền với tài nguyên cụ thể **trước và trong lúc lấy dữ liệu**.
3. Nếu client yêu cầu field ngoài allowlist, trả lỗi hợp đồng thích hợp hoặc loại bỏ theo chính sách đã công bố; **không tự tạo truy vấn động không được kiểm soát**.
4. Bảo đảm field con, quan hệ lồng nhau, export và consumer khác chịu cùng cơ chế.
5. Kiểm thử rằng thay đổi schema/entity không tự mở rộng allowlist.

Với GraphQL, chỉ giới hạn query depth/complexity là chưa đủ: resolver vẫn phải kiểm tra authorization ở từng trường hoặc tài nguyên có độ nhạy cảm và mục đích riêng. Với gRPC/Protobuf, schema message cũng cần được tách theo consumer/mục đích thay vì tái sử dụng message nội bộ chứa mọi thuộc tính.

## 9. Response trong lỗi, header, cache và log cũng là dữ liệu

### 9.1. Không đưa dữ liệu cá nhân vào thông báo lỗi

**Phản ví dụ:**

```java
return ResponseEntity.badRequest().body(
    "Cannot update customer email=" + email + ": " + exception);
```

Đoạn mã có thể trả về email, nội dung exception, giá trị truy vấn hoặc thông tin nội bộ. Nên dùng đối tượng lỗi có mã ổn định:

```java
import java.util.UUID;

public record ApiError(
    String code,
    String message,
    UUID correlationId
) {}
```

Ví dụ response:

```json
{
  "code": "ORDER_NOT_AVAILABLE",
  "message": "Không thể truy cập đơn hàng được yêu cầu.",
  "correlationId": "33333333-3333-4333-8333-333333333333"
}
```

`correlationId` giúp hỗ trợ điều tra, nhưng nếu có khả năng liên kết tới hồ sơ cá nhân thì vẫn cần quyền truy cập và hạn lưu. Không nên dùng message lỗi để vô tình xác nhận email hoặc đơn hàng của một người khác có tồn tại.

### 9.2. Header, redirect và URL

Thông tin cá nhân có thể bị lộ khi được đặt trong:

- URL query `?email=...` hoặc đường dẫn `/customers/{phone}`.
- Header `Location` chứa định danh đoán được hoặc thuộc tính nhạy cảm.
- Header tùy biến chứa email, token hoặc thông tin tài khoản.
- Redirect URL đi qua bên thứ ba, browser history, access log hoặc referrer.

Khi trả redirect, ưu tiên mã tham chiếu được thiết kế phù hợp và kiểm soát quyền truy cập; không đưa token hoặc dữ liệu nhạy cảm vào URL nếu không thật sự cần và chưa được đánh giá an toàn.

### 9.3. Cache của HTTP response

Response riêng tư có thể được giữ ở browser, proxy hoặc CDN. Một số response có thông tin nhạy cảm cần chỉ thị cache phù hợp, ví dụ:

```http
Cache-Control: no-store
```

Chính sách cụ thể phải xét loại dữ liệu và nhu cầu hiệu năng. `private` cho phép lưu trong cache riêng của client và không tương đương `no-store`; các hệ thống CDN/caching vẫn phải được cấu hình, kiểm thử đúng cách. **Cache-control chỉ kiểm soát hành vi lưu đệm tuân thủ chỉ thị**, không xóa dữ liệu đã bị client cố ý tải xuống hoặc chụp lại.

### 9.4. Logging và observability

Không nên log nguyên `ResponseEntity`, DTO hoặc JSON trả về nếu chứa thông tin cá nhân:

```java
// Không nên:
log.info("Returning order {}", orderEntity);

// Nên ưu tiên sự kiện tối thiểu đã được đánh giá:
log.info("order_summary_served requestId={} outcome=success", requestId);
```

Ngay cả `requestId` có thể liên kết về cá nhân; cần giới hạn quyền và thời hạn. Kiểm tra cả HTTP access logs, tracing, APM, error reporting và SDK client. Nếu một response là tối thiểu nhưng middleware tự ghi lại toàn bộ body, hệ thống vẫn có bản sao cần quản lý quyền riêng tư.

## 10. Chia sẻ response cho đối tác và dịch vụ nội bộ

API nội bộ thường bị xem là “đáng tin” nên trả nguyên entity. Trên thực tế, việc gửi thông tin cá nhân giữa các service hoặc cho đối tác vẫn cần mục đích và giới hạn dữ liệu.

**Ví dụ:** Dịch vụ giao hàng cần biết một số thông tin liên hệ và điểm giao **của đơn được phân công**. Nó không cần lịch sử thanh toán, địa chỉ khác, email tiếp thị hoặc ghi chú về rủi ro tín dụng.

Một contract rõ ràng hơn là:

```json
{
  "deliveryId": "delivery-ref-001",
  "destination": {
    "street": "Địa chỉ giao hàng đã chọn",
    "city": "Thành phố"
  },
  "recipientContact": {
    "phone": "+84xxxxxxxxx"
  }
}
```

Ví dụ chỉ cho thấy trường có thể cần trong nghiệp vụ giao nhận; số điện thoại đầy đủ chỉ nên truyền khi thật sự cần và có kiểm soát. Có thể cân nhắc liên lạc qua số trung gian, mã tham chiếu hoặc cơ chế relay để giảm tiết lộ danh tính trực tiếp khi phù hợp.

### 10.1. Data contract cho response

Nên lưu metadata theo endpoint/consumer:

| Trường contract | Ví dụ | Mục đích |
| --- | --- | --- |
| `consumer` | `delivery-service` | Xác định người/bên nhận |
| `purpose` | `complete_assigned_delivery` | Mục đích cụ thể |
| `permitted_fields` | `deliveryId, destination, recipientContact` | Allowlist theo chức năng |
| `authorization_scope` | `assigned_delivery_only` | Không xem dữ liệu đơn không được phân công |
| `data_owner` | `fulfillment-operations` | Đầu mối chịu trách nhiệm |
| `retention` | Theo chính sách giao nhận được phê duyệt | Vòng đời ở hệ thống nhận |
| `rights_handling` | Có workflow cho cập nhật/xóa khi áp dụng | Trách nhiệm khi thông tin thay đổi |
| `review_trigger` | Thêm field/consumer/mục đích | Cơ chế quản trị thay đổi |

Không cho đối tác giữ hoặc dùng lại dữ liệu ngoài mục đích bằng cách chỉ ghi “confidential” trong hợp đồng. Cần kiểm soát về kỹ thuật, phân quyền, hạn lưu, xử lý yêu cầu chủ thể và bằng chứng phù hợp. Căn cứ pháp lý và nghĩa vụ các bên phụ thuộc khung áp dụng.

## 11. Tối thiểu hóa response theo toàn bộ vòng đời dữ liệu

| Giai đoạn | Quyết định về response | Điểm cần kiểm soát |
| --- | --- | --- |
| **Xác định mục đích** | Màn hình/consumer cần dữ liệu nào? | Mapping trường–mục đích, chủ sở hữu |
| **Thiết kế API** | DTO nào chỉ có trường cần thiết? | Schema allowlist, phân quyền, contract review |
| **Truy xuất DB** | Có thể dùng projection thay entity đầy đủ không? | Lọc cả hàng và cột, tenant/object ownership |
| **Truyền dữ liệu** | Ai nhận response và thời điểm nào? | TLS, authz, payload tối thiểu, giới hạn số bản ghi |
| **Client xử lý** | Client lưu vào state/cache/analytics ra sao? | Không giữ hoặc phát tán PII ngoài nhu cầu |
| **Ghi log và lỗi** | Có dữ liệu cá nhân trong log/header/error không? | Redaction, hạn lưu, quyền tra cứu |
| **Chia sẻ bên ngoài** | Bên nhận có cần toàn bộ trường? | Data contract, mục đích, phân quyền, retention |
| **Sửa/xóa dữ liệu** | Dữ liệu đã trả có bản sao còn lưu? | Danh mục luồng và khả năng thực thi quyền |
| **Rà soát thay đổi** | Schema/consumer mới có mở rộng dữ liệu trả về? | Code review, test, PIA/DPIA khi cần |

Tối thiểu hóa response **không thay thế** tối thiểu hóa dữ liệu trong database: một ứng dụng có thể trả response rất gọn nhưng vẫn thu thập, lưu và chia sẻ dữ liệu thừa ở tầng khác. Tuy nhiên, giảm dữ liệu ở điểm phát ra response giúp hạn chế rủi ro phát tán và tạo thêm bản sao về sau.

## 12. Kiểm thử để ngăn rò rỉ khi code thay đổi

### 12.1. Kiểm thử chính xác schema JSON

Một unit test với Jackson kiểm tra DTO chỉ xuất những trường đã quyết định:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderSummaryResponseTest {

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void responseContainsOnlyApprovedFields() throws Exception {
        var response = new OrderSummaryResponse(
            UUID.fromString("11111111-1111-4111-8111-111111111111"),
            "SHIPPED",
            new BigDecimal("590000"),
            "VND"
        );

        var json = mapper.readTree(mapper.writeValueAsString(response));
        Set<String> fields = new HashSet<>();
        json.fieldNames().forEachRemaining(fields::add);

        assertEquals(
            Set.of("orderId", "status", "totalAmount", "currency"),
            fields
        );
    }
}
```

Kiểm thử này giúp phát hiện việc vô tình thêm thuộc tính vào DTO. Nó **không** kiểm tra authorization, dữ liệu lồng nhau từ endpoint khác, caching hay trường bị log. Cần kiểm thử tích hợp theo các rủi ro thực tế.

### 12.2. Kiểm thử quyền theo tài nguyên

Các trường hợp cần xét:

1. Khách A gọi API đơn của A: nhận đúng trường trong DTO đã duyệt.
2. Khách A gọi API đơn của B: không được truy cập dữ liệu của B.
3. Nhân viên hỗ trợ không có yêu cầu được phân công: không đọc được địa chỉ chi tiết.
4. Nhân viên được phân công một đơn: chỉ nhận trường cần cho nhiệm vụ đó.
5. Người dùng không đăng nhập hoặc token hết hạn: không có PII trong response lỗi.
6. Thêm `internalRiskScore` vào entity: tất cả response công khai vẫn không có trường này.

Các bài kiểm thử nên kiểm tra **cả body và hành vi HTTP**; không dừng ở mã trạng thái. Nếu contract dùng `404` để tránh suy đoán tài nguyên, thử cả hai trường hợp đơn không tồn tại và đơn thuộc người khác.

### 12.3. Kiểm thử các đường phụ

- Search/list API: phân trang, giới hạn số lượng, không lọt dữ liệu của tenant khác.
- Error handler: không trả email, token, stack trace, câu SQL hoặc dữ liệu của người khác.
- Nested serialization: không vô tình xuất entity liên kết qua getter.
- HTTP cache: response chứa dữ liệu nhạy cảm có header và cấu hình CDN phù hợp.
- Logging/APM: không lưu nguyên JSON body trong log hoặc span.
- GraphQL/gRPC: field mới không mặc định được công khai cho mọi consumer.
- Analytics và SDK client: response không tự chuyển tiếp dữ liệu không cần thiết.
- Export: CSV/PDF và endpoint tải dữ liệu có allowlist và quyền riêng.

## 13. Cách ra quyết định khi cùng thông tin phục vụ nhiều vai trò

Một thiết kế nên bắt đầu từ **use case**, rồi mới chọn response. Ví dụ với địa chỉ giao hàng:

| Người nhận | Nhu cầu thực tế | Quyết định dữ liệu cần cân nhắc |
| --- | --- | --- |
| Khách xem danh sách đơn | Nhận diện đơn và trạng thái | Không cần địa chỉ |
| Khách xem chi tiết đơn | Xác nhận địa chỉ đã chọn | Có thể cần địa chỉ thuộc đơn của mình |
| Tài xế được phân công | Thực hiện giao hàng | Địa chỉ liên quan đơn đang thực hiện, đúng thời gian |
| Nhân viên hỗ trợ được giao việc | Giải quyết giao sai địa chỉ | Chỉ thông tin liên quan ticket cụ thể |
| Nhóm phân tích | Thống kê tỷ lệ giao thành công theo thành phố | Mã thành phố/số liệu tổng hợp |
| Đối tác tiếp thị | Gửi quảng cáo | Địa chỉ chi tiết thường không cần cho mục đích quảng cáo tổng quát |

Tách DTO theo các use case thay vì dùng một `CustomerFullResponse` chia sẻ cho mọi nhóm. Nếu client cần thêm trường cho thao tác hợp lệ, hãy tạo endpoint/DTO chuyên biệt hoặc phê duyệt field qua kiểm soát phía máy chủ; không biến endpoint tổng quát thành “trả tất cả cho tiện”.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Trả JPA entity trực tiếp | Getter/trường mới tự xuất ra JSON | Dùng DTO theo mục đích, projection và kiểm thử |
| Kiểm tra login rồi trả mọi trường | Người dùng có quyền với tài nguyên nhưng không nhất thiết cần mọi thuộc tính | Kiểm tra tài nguyên, field, vai trò và mục đích |
| `@JsonIgnore` được xem là đủ | Dễ sót response khác, log, mapper và quan hệ lồng nhau | Allowlist và kiểm thử đường dữ liệu thực tế |
| Client tự chọn field không giới hạn | Người gọi yêu cầu PII/thuộc tính nội bộ | Server-side allowlist và authorization |
| Trả hết thông tin trong error | Lộ PII, query, stack trace hoặc xác nhận sự tồn tại tài khoản | Error DTO tối thiểu, thông điệp an toàn |
| Trả đúng trường nhưng một triệu bản ghi | Tiết lộ dữ liệu hàng loạt, tạo điều kiện scraping | Giới hạn số bản ghi, scope và pagination |
| Trả đầy đủ địa chỉ cho mọi nhân viên hỗ trợ | Vượt nhu cầu công việc | Kiểm tra nhiệm vụ được giao và mức chi tiết cần thiết |
| API public gọn nhưng log nguyên response | Tạo bản sao PII ở hệ thống quan sát | Cấu hình lọc log/APM và hạn lưu |
| Dùng cùng DTO với đối tác và client | Chia sẻ thêm trường sang bên khác | DTO/contract riêng theo consumer |
| Chỉ xét JSON body | Lộ trong header, cache, redirect, GraphQL, export | Rà soát toàn bộ đầu ra và luồng truyền |
| Dùng HTTP 200 làm bằng chứng đúng | Response có thể có trường thừa dù chức năng chạy | Test field allowlist và quyền |
| Coi mã UUID là vô danh | Vẫn có thể tra cứu về người | Quản lý ID như dữ liệu có khả năng liên kết |
| Thêm field mà không đánh giá tác động | Phát sinh mục đích và chia sẻ mới không được kiểm soát | Privacy review trong thiết kế/PR, data catalog cập nhật |

## 15. Privacy by Design và đánh giá tác động quyền riêng tư

Trong thiết kế **Privacy by Design**, việc tạo response không đơn thuần là chọn JSON serialization. Nhóm cần quyết định:

- **Mục đích:** màn hình/consumer đang hỗ trợ hành động nào?
- **Tính cần thiết:** field nào không thể bỏ, có thể giảm độ chi tiết hoặc tổng hợp không?
- **Quyền:** ai được gọi endpoint và xem từng tài nguyên, từng field?
- **Minh bạch:** người dùng có biết dữ liệu được chia sẻ với ai, phục vụ mục đích gì?
- **Vòng đời:** client/đối tác có lưu dữ liệu trả về, trong bao lâu và xóa thế nào?
- **Rủi ro:** việc trả thừa có thể dẫn đến theo dõi, suy luận nhạy cảm, lừa đảo, phân biệt đối xử hoặc mất quyền kiểm soát không?

Một **PIA/DPIA** theo yêu cầu áp dụng nên xem các response có nguy cơ cao, ví dụ dữ liệu sức khỏe, vị trí chính xác, hồ sơ trẻ em, điểm đánh giá tín dụng, lập hồ sơ tự động hoặc API bên thứ ba trên quy mô lớn. Các biện pháp có thể gồm tách endpoint, cắt trường, giới hạn độ chính xác, phân quyền theo đối tượng/trường, giảm số lượng bản ghi, bảo vệ cache và tăng kiểm chứng.

Việc API được bảo vệ bằng HTTPS, JWT, OAuth 2.0 hoặc một giải pháp IAM không tự chứng minh mọi thuộc tính trong response đều cần thiết. **Bảo mật quyền truy cập và tối thiểu hóa dữ liệu là hai lớp kiểm soát cần đi cùng nhau.**

## 16. Bài tập thực hành

### Bài tập 1 — Rà soát response tài khoản

**Tình huống:** Trang hồ sơ chỉ cần tên hiển thị và ảnh đại diện. API hiện trả:

```json
{
  "userId": "user-123",
  "displayName": "Người dùng A",
  "avatarUrl": "/images/avatar-123",
  "email": "a@example.test",
  "phone": "+84xxxxxxxxx",
  "dateOfBirth": "1995-03-01",
  "lastLoginIp": "203.0.113.5",
  "marketingSegment": "group-x",
  "internalNotes": "Thông tin quản trị"
}
```

**Yêu cầu:** Viết DTO tối thiểu cho màn hình này và giải thích vì sao loại bỏ các trường còn lại.

**Gợi ý:** Chỉ trả `displayName` và `avatarUrl` nếu đủ cho yêu cầu; có thể cần một mã tham chiếu nếu chức năng cần thao tác tài khoản. Email, điện thoại, ngày sinh, IP, phân nhóm và ghi chú nội bộ không phục vụ mục đích đã cho.

### Bài tập 2 — BOLA và field minimization

**Tình huống:** API trả đúng bốn trường `orderId`, `status`, `totalAmount`, `currency`, nhưng cho phép mọi người đăng nhập truy cập đơn bất kỳ khi biết ID.

**Hỏi:** API đã an toàn về quyền riêng tư chưa?

**Gợi ý:** Chưa. Giới hạn trường không thay thế kiểm tra quyền theo tài nguyên; phải bảo đảm người gọi được quyền xem đơn trước khi trả dữ liệu.

### Bài tập 3 — Phân biệt customer/support/partner

**Tình huống:** Một đơn hàng được hiển thị trong app khách, dashboard hỗ trợ và ứng dụng giao nhận. Hệ thống đang dùng chung `FullOrderResponse` có địa chỉ, điện thoại, email, lịch sử chat và điểm rủi ro.

**Yêu cầu:** Đề xuất ba DTO cho ba mục đích, nêu điều kiện phân quyền tương ứng và phương án giảm dữ liệu cho từng bên.

**Gợi ý:** App khách chỉ cần các trường phục vụ màn hình; hỗ trợ chỉ được xem trường liên quan ticket được phân công; giao nhận chỉ cần thông tin phục vụ đơn đang thực hiện. Không đối tác nào tự động được nhận điểm rủi ro hoặc lịch sử chat.

### Bài tập 4 — Kiểm tra API khi schema mở rộng

**Tình huống:** Một PR thêm `customerEmail` vào entity `OrderEntity`; sau khi deploy, API danh sách đơn bất ngờ trả email.

**Yêu cầu:** Xác định nguyên nhân có thể, giải pháp thiết kế và ít nhất ba bài kiểm thử để ngăn tái diễn.

**Gợi ý:** Nếu controller trả entity, Jackson có thể serialize getter mới. Dùng DTO, projection, exact-field test, kiểm tra authorization và kiểm tra output từ các endpoint liên quan.

### Bài tập 5 — Đầu ra sự kiện phân tích

**Tình huống:** Hệ thống cần thống kê tổng đơn hàng theo ngày và thành phố, nhưng analytics nhận `customerId`, email, địa chỉ giao chi tiết, mã đơn, tọa độ và thời điểm chính xác tới giây.

**Yêu cầu:** Thiết kế response/event tối thiểu cho nhiệm vụ thống kê và đánh giá nguy cơ tái nhận diện.

**Gợi ý:** Có thể tổng hợp gần nguồn thành `cityCode`, `day`, `orderCount`, `totalAmountSum`. Tránh dữ liệu định danh và vị trí chính xác. Khi nhóm rất nhỏ, phải cân nhắc ngưỡng công bố và khả năng ghép nối.

## 17. Checklist trước khi phát hành endpoint

- [ ] Endpoint có **mục đích và consumer** được xác định; mỗi trường trong response có lý do cần thiết.
- [ ] Người nhận được kiểm tra xác thực và quyền theo **tài nguyên, vai trò, tenant và thuộc tính** khi phù hợp.
- [ ] Controller trả DTO theo mục đích, không serialize entity JPA hoặc model nội bộ trực tiếp.
- [ ] Response DTO và DTO lồng nhau chỉ có field trong allowlist được duyệt.
- [ ] Các trường nhạy cảm có thể giảm độ chính xác, che một phần hoặc không trả khi không cần.
- [ ] Danh sách/tìm kiếm có phạm vi, bộ lọc và giới hạn số bản ghi phù hợp; tránh lộ qua autocomplete.
- [ ] Server kiểm soát yêu cầu chọn field, GraphQL/gRPC resolver và export theo quyền.
- [ ] Error body, URL, redirect và header không tiết lộ PII/token ngoài mục đích.
- [ ] HTTP cache/CDN/browser cache được cấu hình phù hợp với mức nhạy cảm của response.
- [ ] Log, tracing, APM, crash report và client analytics không sao chép nguyên body ngoài phạm vi.
- [ ] API cho đối tác sử dụng contract riêng, giới hạn trường và trách nhiệm lưu/xóa.
- [ ] Các data flow, bên nhận, thời hạn và quyền chủ thể được ghi nhận trong data inventory.
- [ ] Kiểm thử so khớp **exact field set**, quyền theo đối tượng và trường hợp không được truy cập.
- [ ] Schema hoặc consumer mới phải được review, đánh giá PIA/DPIA khi rủi ro hoặc nghĩa vụ yêu cầu.
- [ ] Dữ liệu đã trả cho client/đối tác vẫn được xem xét trong quy trình yêu cầu chỉnh sửa/xóa khi áp dụng.

## 18. Ghi nhớ

1. **Tối thiểu hóa response** là chỉ cung cấp dữ liệu thật sự cần cho **mục đích, người nhận và thời điểm** đang xét.
2. **Đăng nhập và có quyền xem tài nguyên không tự động cho phép xem mọi thuộc tính** của tài nguyên đó.
3. **DTO, projection và allowlist phía server** giúp giới hạn cả trường đưa lên mạng lẫn cột đọc từ database; luôn kết hợp phân quyền theo đối tượng/thuộc tính.
4. **Dữ liệu có thể rò rỉ ngoài body:** nested entity, lỗi, header, cache, log, GraphQL, WebSocket, export và bên nhận thứ ba.
5. **Response nhỏ hơn thường đồng nghĩa ít bản sao dữ liệu cá nhân phát sinh hơn**, hỗ trợ giới hạn mục đích, quản lý chia sẻ, lưu giữ và thực thi quyền của chủ thể.

> **Câu hỏi code review:** “Nếu bỏ trường này khỏi response, màn hình hoặc consumer cụ thể có thực sự không hoạt động được không? Nếu trường phải xuất hiện, ai được phép nhận, ở độ chi tiết nào, trong bao lâu và có cơ chế nào ngăn nó đi tiếp sang mục đích khác?”
