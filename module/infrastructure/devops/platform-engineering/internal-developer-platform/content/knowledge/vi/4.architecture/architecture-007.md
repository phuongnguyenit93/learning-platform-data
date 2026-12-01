# Thiết kế ranh giới tích hợp với dịch vụ nội bộ và nhà cung cấp bên ngoài

Internal Developer Platform (IDP) kết nối nhiều thành phần để lập trình viên có thể tạo, cấp phát và triển khai dịch vụ qua những lộ trình chuẩn. Một ứng dụng thường gọi các dịch vụ nội bộ như identity, payment, notification, database hoặc event broker; đồng thời có thể phụ thuộc vào nhà cung cấp bên ngoài như cloud provider, cổng thanh toán, dịch vụ email, hệ thống định danh hoặc API dữ liệu. Mỗi kết nối đều tạo ra một ranh giới về quyền sở hữu, dữ liệu, bảo mật, độ tin cậy và vận hành.

Thiết kế ranh giới tích hợp tốt giúp các nhóm sử dụng dịch vụ qua hợp đồng rõ ràng, giới hạn ảnh hưởng khi một dependency thay đổi hoặc gặp sự cố, và bảo vệ hệ thống trước các rủi ro từ bên trong lẫn bên ngoài. Trong DEVOPS_INTERNAL_DEVELOPER_PLATFORM, nền tảng cần cung cấp các cơ chế dùng chung để tạo, quản lý và quan sát những kết nối này; nhóm ứng dụng chịu trách nhiệm về ý nghĩa nghiệp vụ và cách ứng dụng sử dụng từng dependency.

## 1. Ranh giới tích hợp là gì?

Ranh giới tích hợp là phần giao tiếp được xác định giữa hai thành phần có thể được phát triển, triển khai hoặc quản lý độc lập. Hai phía trao đổi thông tin qua một hợp đồng, ví dụ HTTP API, gRPC, message, event, file, database interface hoặc SDK.

Ranh giới cần trả lời các câu hỏi:

- **Ai sở hữu mỗi phía?** Nhóm nào chịu trách nhiệm về service gọi và service được gọi?
- **Giao tiếp bằng cách nào?** Giao thức, định dạng dữ liệu, endpoint, topic hoặc cơ chế xác thực nào được sử dụng?
- **Hợp đồng quy định điều gì?** Schema, ngữ nghĩa, giới hạn, lỗi, timeout, version và yêu cầu tương thích.
- **Dữ liệu nào đi qua ranh giới?** Dữ liệu công khai nội bộ, dữ liệu nhạy cảm, dữ liệu cá nhân hay dữ liệu bị giới hạn theo hợp đồng.
- **Quyền nào được cấp?** Thành phần gọi được phép thực hiện hành động nào trên tài nguyên nào?
- **Điều gì xảy ra khi lỗi?** Retry, timeout, fallback, dead-letter, khôi phục và thông báo sự cố.
- **Ai theo dõi và thay đổi?** Metrics, log, trace, owner, lịch deprecation và quy trình hỗ trợ.

Một ranh giới rõ ràng giúp hai nhóm phối hợp mà không cần biết toàn bộ chi tiết triển khai bên trong của nhau. Consumer phụ thuộc vào hợp đồng được công bố; provider có thể thay đổi nội bộ trong giới hạn tương thích.

## 2. Phân biệt dịch vụ nội bộ và nhà cung cấp bên ngoài

Dịch vụ nội bộ thường được vận hành trong cùng tổ chức hoặc theo mô hình ownership có thể phối hợp trực tiếp. Nhà cung cấp bên ngoài do một tổ chức khác quản lý, với điều khoản dịch vụ, cơ chế hỗ trợ, lịch thay đổi và giới hạn vận hành riêng.

| Khía cạnh | Dịch vụ nội bộ | Nhà cung cấp bên ngoài |
|---|---|---|
| Ownership | Có thể xác định nhóm provider và kênh phối hợp trong tổ chức | Phụ thuộc vào nhà cung cấp và hợp đồng dịch vụ |
| Hợp đồng | Có thể được đồng thiết kế và điều chỉnh theo quy trình nội bộ | Thường bị giới hạn bởi API, SLA và chính sách của provider |
| Xác thực | Workload identity, service account, mTLS hoặc token nội bộ | API key, OAuth client, signed request, mTLS hoặc cơ chế provider hỗ trợ |
| Mạng | Private network, service discovery, gateway hoặc mesh | Internet, private link, VPN, dedicated connection hoặc endpoint công khai |
| Dữ liệu | Chịu chính sách phân loại và quản trị nội bộ | Cần xét thêm vị trí lưu trữ, xử lý, chuyển giao và điều khoản dữ liệu |
| Thay đổi | Có thể phối hợp qua roadmap và thông báo nội bộ | Phụ thuộc lịch phát hành, thông báo và khả năng tương thích của provider |
| Hỗ trợ | Có thể dùng quy trình incident và escalation chung | Theo support plan, SLA và kênh escalation của nhà cung cấp |
| Khả năng quan sát | Có thể chia sẻ trace và dashboard theo quyền | Thường chỉ quan sát được phía consumer và dữ liệu provider công bố |

Ranh giới nội bộ không có nghĩa là mặc định đáng tin cậy. Một service nội bộ vẫn có thể bị cấu hình sai, bị xâm nhập hoặc xử lý dữ liệu vượt quyền. Ngược lại, nhà cung cấp bên ngoài có thể đáp ứng yêu cầu bảo mật và độ sẵn sàng cao nếu được đánh giá và cấu hình đúng. Thiết kế nên dựa trên danh tính, quyền, dữ liệu và rủi ro cụ thể thay vì chỉ dựa vào vị trí mạng.

## 3. Xác định các vùng tin cậy và luồng dữ liệu

Trước khi chọn công nghệ tích hợp, cần vẽ các vùng tin cậy (trust zones) và luồng dữ liệu. Một vùng tin cậy là phạm vi mà trong đó các thành phần chia sẻ một số giả định về quản lý, danh tính, chính sách và khả năng kiểm soát. Các vùng có thể bao gồm:

- Môi trường phát triển cục bộ của lập trình viên.
- Hệ thống CI/CD và kho artifact.
- Runtime production của ứng dụng.
- Nền tảng dịch vụ nội bộ dùng chung.
- Mạng hoặc tài khoản cloud do tổ chức quản lý.
- Mạng và hệ thống của nhà cung cấp bên ngoài.

Khi dữ liệu đi từ vùng này sang vùng khác, cần xác định ai khởi tạo kết nối, danh tính nào được dùng, dữ liệu nào được truyền và điểm nào thực thi chính sách. Ví dụ, CI pipeline có thể cần lấy artifact từ registry và triển khai workload vào cluster. Workload production có thể gọi API thanh toán bên ngoài. Hai luồng này có danh tính, quyền và secret khác nhau; không nên dùng chung một credential có phạm vi quá rộng.

### 3.1. Lập danh mục luồng tích hợp

Một bản đồ tích hợp tối thiểu nên ghi:

| Trường | Nội dung cần ghi |
|---|---|
| Consumer | Service hoặc workflow khởi tạo yêu cầu |
| Provider | Service nội bộ hoặc nhà cung cấp nhận yêu cầu |
| Mục đích | Nghiệp vụ hoặc tác vụ kỹ thuật được hỗ trợ |
| Giao thức | HTTPS, gRPC, AMQP, Kafka, SFTP hoặc giao thức khác |
| Dữ liệu | Loại dữ liệu, phân loại và chiều truyền |
| Identity | Danh tính workload hoặc client được sử dụng |
| Quyền | Scope, role hoặc action được phép |
| Criticality | Mức quan trọng đối với service consumer |
| SLO/dependency | Mục tiêu độ trễ, độ sẵn sàng và giới hạn phụ thuộc |
| Owner | Nhóm chịu trách nhiệm ở mỗi phía |
| Quan sát | Dashboard, log, trace, alert và runbook |

Bản đồ này có thể được lưu trong service catalog dưới dạng quan hệ giữa service, API, resource và provider. Khi một dependency thay đổi, các owner liên quan có thể được tìm thấy và thông báo theo quy trình.

### 3.2. Phân loại dữ liệu trước khi truyền

Không nên chỉ dựa vào tên endpoint để quyết định một kết nối có an toàn hay không. Cần phân loại dữ liệu thực tế đi qua kết nối, ví dụ:

- Dữ liệu công khai hoặc dữ liệu kỹ thuật không nhạy cảm.
- Dữ liệu nội bộ chỉ dành cho nhân viên hoặc service được phép.
- Dữ liệu mật của tổ chức, cấu hình bảo mật hoặc thông tin vận hành.
- Dữ liệu cá nhân, tài chính hoặc dữ liệu chịu yêu cầu tuân thủ đặc biệt.
- Secret, credential và khóa mật mã cần được xử lý qua cơ chế chuyên dụng.

Mỗi loại dữ liệu cần chính sách về mục đích sử dụng, quyền truy cập, mã hóa, lưu trữ, thời hạn giữ, audit và cách xóa. Nếu dữ liệu được chuyển đến nhà cung cấp bên ngoài, cần xác định vị trí xử lý, thời gian lưu giữ, bên xử lý phụ, khả năng xuất dữ liệu và quy trình xử lý khi chấm dứt hợp đồng.

## 4. Thiết kế hợp đồng API và giao tiếp

Hợp đồng tích hợp mô tả cách consumer sử dụng provider. Hợp đồng cần đủ rõ để hai phía có thể phát triển độc lập và phát hiện lỗi sớm.

### 4.1. Các thành phần của hợp đồng

Một API contract thường định nghĩa:

- Endpoint, method hoặc RPC và phiên bản.
- Schema request/response, kiểu dữ liệu, trường bắt buộc và giới hạn kích thước.
- Ngữ nghĩa của thao tác và các side effect.
- Cơ chế xác thực và quyền được yêu cầu.
- Mã lỗi, cấu trúc lỗi và cách xử lý.
- Timeout, rate limit, quota và giới hạn tải.
- Idempotency và quy tắc retry nếu thao tác có thể được gửi lại.
- Quy tắc tương thích, deprecation và thời hạn hỗ trợ.
- SLO hoặc kỳ vọng vận hành.

Ví dụ, một API nội bộ tạo yêu cầu cấp database có thể nhận tên service, môi trường, loại database và dung lượng. Provider trả về định danh tài nguyên, trạng thái workflow, endpoint sau khi sẵn sàng và liên kết đến thông tin vận hành. Consumer không nên phải biết control plane đã gọi cloud API nào hoặc tạo tài nguyên trên cluster nào.

### 4.2. Ví dụ OpenAPI rút gọn

~~~yaml
openapi: 3.1.0
info:
  title: Resource Provisioning API
  version: 1.0.0
paths:
  /v1/databases:
    post:
      operationId: requestDatabase
      summary: Request a managed database
      security:
        - workloadOAuth:
            - resource:provision
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required:
                - service
                - environment
                - size
              properties:
                service:
                  type: string
                environment:
                  type: string
                  enum: [development, staging, production]
                size:
                  type: string
                  enum: [small, medium, large]
      responses:
        "202":
          description: Provisioning request accepted
        "400":
          description: Invalid request
        "403":
          description: Caller is not authorized
        "409":
          description: Conflicting request
        "429":
          description: Quota or rate limit exceeded
        "503":
          description: Provisioning service unavailable
components:
  securitySchemes:
    workloadOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://identity.example.internal/oauth/token
          scopes:
            resource:provision: Request approved platform resources
~~~

Đây là ví dụ minh họa cấu trúc hợp đồng, không phải API có thật. Trong triển khai thực tế, cần mô tả thêm schema lỗi, timeout, quota, callback hoặc endpoint truy vấn trạng thái. Với thao tác cấp phát bất đồng bộ, phản hồi **202 Accepted** cho biết yêu cầu đã được nhận; consumer cần truy vấn trạng thái hoặc nhận sự kiện hoàn tất theo hợp đồng.

### 4.3. Tương thích và quản lý phiên bản

Thay đổi hợp đồng có thể ảnh hưởng nhiều consumer. Các nguyên tắc thường dùng:

- Thêm trường tùy chọn thường dễ tương thích hơn việc đổi ý nghĩa trường hiện có.
- Không xóa trường hoặc thay đổi kiểu dữ liệu khi vẫn còn consumer sử dụng.
- Phân biệt thay đổi tương thích và thay đổi phá vỡ (breaking change).
- Có thời gian deprecation, tài liệu migration và thời điểm ngừng hỗ trợ rõ ràng.
- Theo dõi phiên bản consumer và kiểm thử contract trong pipeline.
- Dùng schema registry hoặc cơ chế tương đương cho event contract nếu hệ thống cần.

Với dịch vụ nội bộ, provider và consumer có thể phối hợp rollout theo giai đoạn. Với nhà cung cấp bên ngoài, cần theo dõi lịch API version, thông báo thay đổi và khả năng provider ngừng hỗ trợ một phiên bản trước thời hạn dự kiến.

## 5. Chọn kiểu giao tiếp: đồng bộ hay bất đồng bộ

Kiểu giao tiếp quyết định mức phụ thuộc thời gian chạy, cách xử lý lỗi và độ phức tạp của hệ thống.

### 5.1. Giao tiếp đồng bộ

Trong giao tiếp đồng bộ, consumer gửi request và chờ response trước khi tiếp tục. HTTP/REST và gRPC là các lựa chọn phổ biến.

Phù hợp khi:

- Người gọi cần kết quả ngay để hoàn thành một bước.
- Thao tác có thời gian phản hồi ngắn và giới hạn rõ.
- Consumer cần biết request thành công hay thất bại trước khi tiếp tục.

Rủi ro cần quản lý:

- Consumer bị ảnh hưởng khi provider chậm hoặc không sẵn sàng.
- Chuỗi gọi đồng bộ có thể khuếch đại độ trễ.
- Retry không kiểm soát có thể làm tăng tải hoặc lặp side effect.
- Timeout của các tầng có thể không nhất quán.

Ví dụ: checkout service gọi inventory service để kiểm tra khả năng giữ hàng. Nếu provider không phản hồi trong giới hạn thời gian, checkout cần có quy tắc nghiệp vụ rõ: từ chối tạm thời, đưa yêu cầu vào trạng thái chờ hoặc dùng một kết quả đã được xác nhận trước đó.

### 5.2. Giao tiếp bất đồng bộ

Trong giao tiếp bất đồng bộ, consumer gửi message hoặc event và không cần chờ toàn bộ xử lý hoàn tất. Provider hoặc consumer khác xử lý sau thông qua queue, event broker hoặc callback.

Phù hợp khi:

- Công việc có thể hoàn thành sau.
- Cần hấp thụ tải tăng đột biến.
- Nhiều consumer cần nhận cùng một sự kiện.
- Muốn giảm phụ thuộc trực tiếp giữa thời điểm hoạt động của các service.

Rủi ro cần quản lý:

- Message có thể đến trễ, lặp hoặc sai thứ tự.
- Consumer có thể xử lý thất bại nhiều lần.
- Cần theo dõi queue depth, tuổi message và dead-letter queue.
- Người dùng cần hiểu trạng thái pending hoặc eventual consistency.

Ví dụ: sau khi đơn hàng được tạo, checkout service phát OrderCreated. Notification service gửi email, analytics service cập nhật báo cáo và fulfillment service chuẩn bị giao hàng. Checkout không cần chờ tất cả consumer hoàn thành.

### 5.3. So sánh

| Tiêu chí | Đồng bộ | Bất đồng bộ |
|---|---|---|
| Kết quả | Có response trong cùng request | Kết quả đến sau qua trạng thái, event hoặc callback |
| Phụ thuộc thời gian | Consumer phụ thuộc provider đang sẵn sàng | Có thể tiếp tục khi consumer/provider tạm thời không hoạt động, tùy broker |
| Độ trễ | Thường thấp hơn cho một thao tác đơn giản | Có thêm thời gian xếp hàng và xử lý |
| Tải đột biến | Cần kiểm soát concurrency và backpressure | Queue có thể hấp thụ tải trong giới hạn |
| Thứ tự | Theo luồng request/response | Cần xác định ordering semantics |
| Lặp thao tác | Retry có thể lặp side effect | Redelivery có thể làm consumer nhận message nhiều lần |
| Quan sát | Trace request qua chuỗi gọi | Cần correlation ID, trace context và theo dõi message lifecycle |

Không có kiểu giao tiếp tốt nhất cho mọi tình huống. Có thể kết hợp hai kiểu: API đồng bộ nhận yêu cầu, sau đó trả về operation ID; workflow chạy bất đồng bộ và cung cấp endpoint hoặc event để consumer nhận trạng thái.

## 6. Đặt lớp adapter và bảo vệ mô hình domain

Một ứng dụng không nên để logic nghiệp vụ phụ thuộc trực tiếp vào mọi chi tiết riêng của nhà cung cấp bên ngoài. Một adapter hoặc integration layer có thể chuyển đổi giữa mô hình nội bộ và giao diện của provider.

Ví dụ, ứng dụng cần thực hiện thanh toán. Nhà cung cấp A dùng trạng thái authorized, captured, declined; nhà cung cấp B có các mã trạng thái và cấu trúc response khác. Nếu mọi phần của ứng dụng hiểu trực tiếp các mã riêng đó, việc đổi provider sẽ ảnh hưởng rộng và logic domain bị trộn với chi tiết tích hợp.

Adapter có thể:

- Chuẩn hóa request/response về mô hình nội bộ.
- Chuyển mã lỗi bên ngoài thành lỗi có ý nghĩa trong domain.
- Quản lý header, chữ ký request, token và phiên bản API.
- Áp dụng timeout, retry có kiểm soát và circuit breaker.
- Che giấu khác biệt về giao thức hoặc SDK.
- Ghi nhận correlation ID và thông tin chẩn đoán.
- Hỗ trợ chuyển provider hoặc chạy song song trong giai đoạn migration.

### 6.1. Ví dụ adapter thanh toán

~~~typescript
type PaymentResult =
  | { status: "authorized"; transactionId: string }
  | { status: "declined"; reason: string }
  | { status: "pending"; operationId: string };

interface PaymentPort {
  authorize(orderId: string, amountMinor: number): Promise<PaymentResult>;
}

class ProviderPaymentAdapter implements PaymentPort {
  constructor(private readonly client: ExternalPaymentClient) {}

  async authorize(orderId: string, amountMinor: number): Promise<PaymentResult> {
    const response = await this.client.createAuthorization({
      reference: orderId,
      amountMinor,
      currency: "VND"
    });

    if (response.state === "approved") {
      return {
        status: "authorized",
        transactionId: response.authorizationCode
      };
    }

    if (response.state === "rejected") {
      return {
        status: "declined",
        reason: mapProviderReason(response.reasonCode)
      };
    }

    return {
      status: "pending",
      operationId: response.requestId
    };
  }
}
~~~

Ví dụ dùng TypeScript giả định để minh họa ý tưởng. PaymentPort là hợp đồng mà logic checkout sử dụng; adapter ánh xạ hợp đồng đó sang SDK và trạng thái riêng của provider. Mã thật cần xử lý timeout, lỗi mạng, idempotency, xác thực response và log an toàn.

Adapter không nên trở thành nơi chứa toàn bộ quy tắc thanh toán. Quyết định nghiệp vụ như khi nào được capture, có cho phép retry giao dịch hay phải yêu cầu người dùng xác nhận lại vẫn thuộc domain application.

## 7. Bảo mật tại ranh giới tích hợp

Mỗi ranh giới là một điểm cần xác thực, kiểm tra quyền, bảo vệ dữ liệu và ghi nhận hoạt động. Việc service nằm trong private network không đủ để chứng minh request hợp lệ.

### 7.1. Xác thực danh tính

Xác thực (authentication) trả lời câu hỏi “ai đang gọi?”. Có thể dùng:

- Workload identity hoặc service account cho service nội bộ.
- OAuth 2.0 client credentials cho machine-to-machine.
- Mutual TLS để xác thực hai đầu kết nối.
- Signed request hoặc cơ chế token do provider hỗ trợ.
- Short-lived token thay cho credential dài hạn khi có thể.

Mỗi workload nên có danh tính riêng. Không nên dùng chung một API key hoặc service account cho nhiều ứng dụng nếu không thể phân biệt nguồn gọi và thu hồi quyền theo từng consumer.

### 7.2. Phân quyền

Phân quyền (authorization) trả lời “danh tính đó được làm gì?”. Hãy áp dụng least privilege:

- Scope chỉ bao gồm hành động cần thiết.
- Quyền được giới hạn theo tài nguyên, môi trường và domain.
- Production credential tách khỏi development và staging.
- Quyền quản trị control plane không được cấp cho workload thông thường.
- Quyền được rà soát và thu hồi khi service hoặc owner thay đổi.

Một token hợp lệ không có nghĩa mọi request từ token đó đều được phép. Provider cần kiểm tra scope, tenant, resource và điều kiện nghiệp vụ tương ứng.

### 7.3. Bảo vệ secret và credential

Secret phải được lưu trong secret manager hoặc cơ chế chuyên dụng, phân phối đến workload theo danh tính và được xoay vòng. Không đặt API key trong source code, image, file cấu hình được commit hoặc log.

Với nhà cung cấp bên ngoài, cần xác định:

- Ai có quyền tạo và xem credential.
- Credential có thời hạn hoặc có thể xoay vòng tự động không.
- Cách thu hồi khi lộ lọt hoặc thay đổi provider.
- Môi trường test và production dùng credential riêng hay không.
- Có giới hạn IP, scope, quota hoặc audience hay không.

### 7.4. Mã hóa và kiểm soát mạng

Mã hóa khi truyền thường sử dụng TLS; dữ liệu lưu trữ cần được mã hóa theo phân loại và chính sách. Với kết nối nhạy cảm, có thể dùng mTLS, private connectivity hoặc gateway có kiểm soát.

Network policy và egress control giúp giới hạn nơi workload có thể kết nối. Nếu một service chỉ cần gọi một số API được phê duyệt, không nên cho phép outbound tùy ý. Tuy nhiên, allowlist cần có quy trình cập nhật và kiểm tra để tránh gián đoạn khi provider thay đổi endpoint.

### 7.5. Audit và chống rò rỉ dữ liệu

Ghi nhận ai đã gọi hành động nào, trên tài nguyên nào, vào thời điểm nào và kết quả ra sao. Log cần đủ để điều tra nhưng không ghi token, secret, dữ liệu thanh toán đầy đủ hoặc thông tin cá nhân không cần thiết. Cần áp dụng masking, redaction, retention và quyền đọc log theo mức nhạy cảm.

## 8. Độ tin cậy: timeout, retry, circuit breaker và fallback

Một provider có thể chậm, trả lỗi, giới hạn tải hoặc ngừng hoạt động. Consumer cần bảo vệ chính mình và các dependency khác.

### 8.1. Timeout

Mỗi request ra ngoài cần có timeout hữu hạn. Timeout phải phù hợp với SLO của consumer và provider. Nếu một request đi qua nhiều service, ngân sách thời gian cần được chia cho từng bước; timeout của tầng dưới thường không nên dài hơn toàn bộ deadline của request bên trên.

Timeout quá dài làm giữ connection và worker, tăng số request đang chờ. Timeout quá ngắn làm từ chối cả những request có thể hoàn thành bình thường. Cần dựa trên phân bố latency thực tế và mức độ quan trọng của thao tác.

### 8.2. Retry có kiểm soát

Retry có thể hữu ích với lỗi tạm thời như timeout hoặc một số mã phản hồi 5xx. Tuy nhiên:

- Chỉ retry lỗi được xác định là có khả năng phục hồi.
- Giới hạn số lần và tổng thời gian retry.
- Dùng exponential backoff và jitter để tránh nhiều consumer retry cùng lúc.
- Tôn trọng Retry-After nếu provider gửi và hợp đồng yêu cầu.
- Không retry vô hạn hoặc retry mọi lỗi 4xx.
- Với thao tác tạo/cập nhật có side effect, dùng idempotency key hoặc cơ chế chống trùng.

Nếu một service có ba lần retry và downstream cũng retry ba lần, số request thực tế có thể tăng nhanh. Cần tránh khuếch đại số request do retry lồng nhau, chỉ đặt retry ở lớp phù hợp và theo dõi tải phát sinh.

### 8.3. Circuit breaker

Circuit breaker tạm ngừng gửi request khi dependency liên tục thất bại. Sau một khoảng thời gian, nó cho phép một số request thử lại để kiểm tra provider đã phục hồi hay chưa.

Các trạng thái phổ biến:

- **Closed:** request được gửi bình thường và lỗi được theo dõi.
- **Open:** request bị chặn nhanh để tránh tiếp tục làm quá tải dependency và consumer.
- **Half-open:** cho phép một số request thử nghiệm; nếu thành công thì đóng lại, nếu thất bại thì mở lại.

Circuit breaker cần ngưỡng, thời gian mở và cách xử lý fallback phù hợp. Không nên dùng một cấu hình chung cho mọi provider vì đặc điểm latency và mức độ quan trọng khác nhau.

### 8.4. Fallback và graceful degradation

Fallback là hành vi thay thế khi dependency không sẵn sàng. Nó phải giữ đúng ngữ nghĩa nghiệp vụ.

Ví dụ:

- Dịch vụ hiển thị thông tin sản phẩm có thể dùng cache trong thời gian ngắn.
- Dịch vụ gửi email có thể đưa thông báo vào queue và gửi sau.
- Hệ thống thanh toán không nên giả vờ giao dịch thành công khi provider không phản hồi; cần giữ trạng thái chưa xác định và đối soát sau.
- Một chức năng gợi ý có thể tạm thời không hiển thị nếu dependency phân tích bị lỗi, trong khi luồng mua hàng chính vẫn tiếp tục.

Fallback không phù hợp có thể tạo ra dữ liệu sai hoặc che giấu sự cố. Cần xác định rõ thao tác nào có thể degraded, thao tác nào phải fail closed và cách khôi phục trạng thái sau đó.

## 9. Quản lý bất đồng bộ, sự kiện và tính nhất quán

Tích hợp qua message broker giúp tách thời điểm hoạt động của provider và consumer, nhưng cần có hợp đồng sự kiện và cơ chế vận hành.

### 9.1. Thiết kế event contract

Một event nên có:

- Event type và version.
- Event ID duy nhất.
- Thời điểm phát sinh và schema.
- Aggregate hoặc entity ID liên quan.
- Correlation ID và causation ID khi cần theo dõi chuỗi hành động.
- Dữ liệu tối thiểu cần thiết cho consumer.
- Quy tắc tương thích và thời gian lưu message.

Event nên mô tả một sự kiện đã xảy ra, ví dụ OrderConfirmed, thay vì mô tả một lệnh mơ hồ như DoSomething. Consumer cần hiểu ngữ nghĩa và không suy diễn trạng thái từ tên event.

### 9.2. At-least-once và idempotent consumer

Nhiều hệ thống message broker cung cấp delivery at-least-once: một message có thể được gửi lại nếu broker không nhận được acknowledgement. Consumer phải có khả năng xử lý trùng an toàn.

Một cách phổ biến là lưu event ID đã xử lý cùng kết quả trong một transaction phù hợp. Nếu event ID đã tồn tại, consumer nhận diện message lặp và không thực hiện lại side effect. Với thao tác gọi provider ngoài, cần phối hợp idempotency key và trạng thái workflow vì transaction database nội bộ không thể bao trùm giao dịch của nhà cung cấp.

### 9.3. Outbox pattern

Nếu ứng dụng cập nhật database và phát event, hai thao tác riêng rẽ có thể tạo ra trạng thái không nhất quán: dữ liệu đã commit nhưng event không được gửi, hoặc event được gửi dù transaction bị rollback. Outbox pattern ghi thay đổi nghiệp vụ và event cần phát vào cùng transaction; một publisher đọc outbox và gửi message sau đó.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant DB as Database
    participant Outbox as Outbox Publisher
    participant Broker as Event Broker
    participant Consumer as Consumer

    App->>DB: Begin transaction
    App->>DB: Update business record
    App->>DB: Insert event into outbox
    App->>DB: Commit
    Outbox->>DB: Read unpublished events
    Outbox->>Broker: Publish event
    Broker->>Consumer: Deliver event
    Consumer->>Consumer: Process idempotently
    Consumer-->>Broker: Acknowledge
~~~

Publisher có thể gửi lại event nếu không chắc broker đã nhận. Vì vậy, consumer vẫn cần idempotency. Outbox giải quyết tính nhất quán giữa database và ý định phát event; nó không tự đảm bảo mọi consumer xử lý thành công đúng một lần.

### 9.4. Saga và quy trình nhiều bước

Một workflow có thể gọi nhiều provider hoặc service với các bước không nằm trong cùng transaction. Ví dụ tạo môi trường cần cấp namespace, tạo database, cấp secret và cấu hình DNS. Nếu bước sau thất bại, hệ thống cần quyết định tiếp tục thử, giữ trạng thái chờ hay chạy hành động bù (compensation).

Saga mô hình hóa chuỗi bước và hành động bù cho những bước có thể hoàn tác. Không phải mọi thao tác đều có thể đảo ngược; ví dụ email đã gửi hoặc khoản thanh toán đã capture có thể cần một giao dịch bù riêng thay vì rollback đơn giản.

## 10. Tích hợp với nhà cung cấp bên ngoài

Khi dùng dịch vụ của bên thứ ba, tổ chức cần quản lý thêm rủi ro hợp đồng, dữ liệu, chi phí, phụ thuộc và thay đổi từ nhà cung cấp.

### 10.1. Đánh giá trước khi tích hợp

Các câu hỏi cần xem xét:

- Provider có đáp ứng nhu cầu chức năng và hiệu năng không?
- API có versioning, tài liệu, sandbox và cơ chế kiểm thử không?
- SLA, support hours và quy trình escalation như thế nào?
- Dữ liệu được xử lý và lưu trữ ở khu vực nào?
- Có bên xử lý phụ hoặc luồng chia sẻ dữ liệu nào?
- Cách mã hóa, xác thực, audit và thông báo sự cố ra sao?
- Quota, rate limit, giới hạn payload và chi phí phát sinh thế nào?
- Có khả năng xuất dữ liệu và chuyển sang provider khác không?
- Quy trình chấm dứt hợp đồng, xóa dữ liệu và thu hồi credential là gì?

Đánh giá kỹ thuật cần đi cùng đánh giá pháp lý, bảo mật, privacy, procurement và tài chính theo quy trình của tổ chức. Một API có tài liệu tốt vẫn có thể không phù hợp nếu điều khoản xử lý dữ liệu hoặc mô hình chi phí không đáp ứng yêu cầu.

### 10.2. Giới hạn phạm vi phụ thuộc

Không nên để mọi service truy cập trực tiếp vào provider nếu có thể dùng một integration service hoặc adapter dùng chung. Một lớp tích hợp tập trung có thể chuẩn hóa xác thực, quota, logging, mapping lỗi, cache, retry và theo dõi chi phí.

Tuy nhiên, một gateway hoặc adapter dùng chung cũng có thể trở thành điểm nghẽn hoặc điểm lỗi tập trung. Cần xác định capacity, SLO, cách mở rộng, ownership và blast radius. Với một số provider, tích hợp trực tiếp từ từng service có thể hợp lý nếu có hợp đồng, credential và chính sách egress được quản lý thống nhất.

### 10.3. Kiểm soát quota và chi phí

Provider thường giới hạn số request, tốc độ gọi hoặc dung lượng. Consumer cần hiểu quota và xử lý phản hồi giới hạn như **429 Too Many Requests**. Cần phân bổ ngân sách theo workload, theo dõi mức sử dụng và cảnh báo trước khi chạm ngưỡng.

Nếu chi phí tính theo request, dữ liệu, thời gian chạy hoặc số người dùng, cần theo dõi đơn vị chi phí gắn với hoạt động nghiệp vụ. Cache có thể giảm chi phí nhưng phải xét độ mới dữ liệu và điều kiện hợp đồng. Không cache dữ liệu nhạy cảm hoặc response có phạm vi người dùng khác nhau nếu không có kiểm soát phù hợp.

### 10.4. Sandbox và kiểm thử contract

Dùng sandbox hoặc mock provider để kiểm tra luồng tích hợp mà không tạo giao dịch thật. Kiểm thử cần bao gồm:

- Request hợp lệ và không hợp lệ.
- Credential hết hạn hoặc không đủ scope.
- Timeout, lỗi mạng, 5xx và rate limit.
- Response thiếu trường hoặc schema mới.
- Duplicate request và idempotency.
- Provider trả trạng thái pending hoặc không xác định.
- Webhook sai chữ ký, trễ hoặc gửi lặp.

Mock không thể thay thế hoàn toàn kiểm thử với sandbox vì nó có thể phản ánh sai hành vi thật. Nên dùng cả contract test, mock để kiểm thử nhanh và sandbox theo lịch hoặc trước các đợt phát hành quan trọng.

## 11. Webhook và kết nối từ bên ngoài vào hệ thống

Một số provider chủ động gửi webhook khi có sự kiện, ví dụ thanh toán hoàn tất hoặc chứng thư sắp hết hạn. Luồng inbound này cần được bảo vệ khác với request outbound do ứng dụng khởi tạo.

Các kiểm soát quan trọng:

- Xác minh chữ ký hoặc cơ chế xác thực webhook theo tài liệu provider.
- Kiểm tra timestamp và chống replay nếu giao thức hỗ trợ.
- Giới hạn kích thước payload, loại nội dung và tốc độ nhận.
- Kiểm tra event ID để chống xử lý trùng.
- Xác minh dữ liệu và trạng thái bằng API provider khi sự kiện có giá trị cao.
- Đưa xử lý nặng vào queue sau khi xác thực và ghi nhận request.
- Không để webhook trực tiếp kích hoạt quyền quản trị rộng.
- Ghi log đủ correlation nhưng không lưu secret hoặc payload nhạy cảm không cần thiết.

Một webhook có chữ ký hợp lệ vẫn có thể được gửi nhiều lần hoặc đến sai thứ tự. Consumer cần xử lý idempotent và kiểm tra chuyển trạng thái hợp lệ trước khi cập nhật dữ liệu nghiệp vụ.

## 12. Quan sát, tracing và xử lý sự cố xuyên ranh giới

Khi request đi qua nhiều service hoặc provider, mỗi nhóm chỉ nhìn thấy một phần hệ thống. Correlation ID và distributed tracing giúp nối các phần đó thành một hành trình có thể điều tra.

### 12.1. Những dữ liệu cần theo dõi

Với kết nối đồng bộ:

- Request rate và response rate.
- Latency theo percentile như P50, P95 và P99.
- Tỷ lệ lỗi theo loại và provider.
- Timeout, retry, circuit breaker state.
- Rate limit và quota còn lại nếu có.
- Số kết nối, pool saturation và queueing tại client.

Với kết nối bất đồng bộ:

- Queue depth và tuổi message lâu nhất.
- Consumer lag và processing duration.
- Delivery retry, duplicate, dead-letter count.
- Tỷ lệ xử lý thành công và thời gian từ publish đến consume.
- Số workflow ở trạng thái pending hoặc stuck.

Với provider bên ngoài, cần kết hợp telemetry phía consumer với status page, support notice hoặc số liệu provider cung cấp. Không nên mặc định status page của nhà cung cấp phản ánh đầy đủ tác động đến workload của tổ chức.

### 12.2. Propagate trace context an toàn

Khi gọi service nội bộ, consumer có thể truyền trace context theo chuẩn đã thống nhất để provider nối span. Với provider bên ngoài, chỉ truyền các header được provider hỗ trợ và đã đánh giá; không gửi thông tin nội bộ, token hoặc dữ liệu nhạy cảm trong baggage hay header tùy ý.

Log nên chứa service name, operation, provider, outcome, latency, correlation ID và mã lỗi đã chuẩn hóa. Không log toàn bộ request/response nếu chúng có thể chứa dữ liệu cá nhân hoặc credential.

### 12.3. Runbook và escalation

Mỗi dependency quan trọng nên có runbook mô tả:

- Cách xác định lỗi thuộc consumer, mạng hay provider.
- Dashboard và truy vấn cần mở.
- Cách kiểm tra credential, quota, DNS, TLS và endpoint.
- Cách bật fallback hoặc giới hạn traffic nếu được phép.
- Cách đối soát giao dịch hoặc message chưa rõ kết quả.
- Owner nội bộ, kênh liên hệ provider và thông tin cần cung cấp khi mở ticket.
- Điều kiện phục hồi và cách xác nhận dữ liệu nhất quán.

Service catalog nên liên kết service đến dependency, owner, dashboard, runbook và support information. Khi provider thay đổi endpoint hoặc thông báo incident, đội ngũ có thể xác định nhanh những service bị ảnh hưởng.

## 13. Quản lý thay đổi, deprecation và khả năng thay thế provider

Một tích hợp cần được quản lý trong suốt vòng đời. Provider có thể đổi endpoint, chứng thư, quota, schema, thuật toán xác thực hoặc chính sách giá. Service nội bộ cũng có thể thay đổi API, chuyển ownership hoặc ngừng hoạt động.

Quy trình thay đổi nên gồm:

1. Ghi nhận thay đổi và xác định consumer bị ảnh hưởng.
2. Phân loại mức độ tương thích và rủi ro.
3. Thông báo owner, thời hạn và hành động cần thực hiện.
4. Kiểm thử trên môi trường phù hợp.
5. Triển khai theo giai đoạn và theo dõi lỗi.
6. Xác nhận consumer đã di chuyển trước khi ngừng phiên bản cũ.
7. Cập nhật catalog, tài liệu, runbook và dependency graph.

Với provider bên ngoài, cần đánh giá khả năng chuyển đổi (portability). Không phải lúc nào cũng cần hỗ trợ nhiều provider, nhưng nên biết dữ liệu nào có thể xuất, nghiệp vụ nào phụ thuộc API riêng và chi phí chuyển đổi sẽ là bao nhiêu.

Adapter giúp giảm sự lan truyền của chi tiết provider vào domain. Tuy nhiên, không nên giả định hai provider có semantics giống hệt nhau. Các khác biệt về trạng thái, phí, settlement, giới hạn và thời gian xử lý có thể ảnh hưởng đến nghiệp vụ. Khi thay provider, cần kiểm thử hành vi và dữ liệu, không chỉ đổi URL hoặc SDK.

## 14. Tích hợp trong kiến trúc Internal Developer Platform

IDP có thể chuẩn hóa nhiều bước liên quan đến tích hợp để nhóm ứng dụng không phải tự thiết kế mọi cơ chế từ đầu.

Năng lực platform có thể bao gồm:

- Service catalog ghi nhận provider, API, dependency, owner, criticality và liên kết vận hành.
- Template chứa cấu trúc adapter, contract test, telemetry và cấu hình retry mặc định.
- Self-service API tạo credential hoặc đăng ký client theo scope được phê duyệt.
- Policy kiểm tra egress, TLS, secret handling, data classification và quota.
- Runtime cung cấp service discovery, workload identity, network policy và certificate lifecycle.
- Observability thu thập metrics, logs, traces và cảnh báo theo chuẩn.
- Workflow deprecation thông báo consumer và theo dõi việc chuyển đổi.

Một luồng tích hợp điển hình có thể được mô tả như sau:

~~~mermaid
flowchart TD
    DEV[Developer] --> CAT[Service catalog and template]
    CAT --> META[Declare dependency and data classification]
    META --> POLICY[Validate identity, policy and network access]
    POLICY --> PROVISION[Provision credentials and connectivity]
    PROVISION --> APP[Application workload]
    APP --> ADAPTER[Integration adapter or client]
    ADAPTER --> INTERNAL[Internal service]
    ADAPTER --> EXTERNAL[External provider]
    APP --> OBS[Logs, metrics and traces]
    ADAPTER --> OBS
    INTERNAL --> OBS
    OBS --> RUNBOOK[Dashboard and runbook]
~~~

Trong luồng này, catalog và template giúp khai báo dependency ngay từ đầu. Policy kiểm tra yêu cầu; cơ chế provisioning cấp quyền và kết nối phù hợp. Khi workload chạy, adapter giao tiếp với provider và telemetry giúp vận hành. Cách triển khai cụ thể có thể khác nhau, nhưng các trách nhiệm và hợp đồng cần được thể hiện rõ.

### 14.1. Metadata dependency minh họa

~~~yaml
service:
  name: checkout-api
  owner: group:commerce
  criticality: high
  dependencies:
    - name: inventory-service
      type: internal-api
      protocol: https
      data_classification: internal
      auth: workload-identity
      owner: group:inventory
    - name: payment-provider
      type: external-api
      protocol: https
      data_classification: confidential
      auth: oauth-client
      credential_ref: secret://commerce/payment-client
      timeout_ms: 2500
      retry:
        max_attempts: 2
        idempotency_required: true
      owner: group:commerce
      provider_support: payment-operations
~~~

Đây là metadata minh họa. Secret chỉ được tham chiếu bằng định danh trong secret manager; giá trị secret không được lưu trong catalog. Schema thực tế cần phân biệt owner của consumer, owner của provider, owner tích hợp và kênh hỗ trợ bên ngoài nếu chúng là các trách nhiệm khác nhau.

## 15. Những sai lầm thường gặp

### 15.1. Tin cậy mọi traffic trong mạng nội bộ

Private network giảm một số rủi ro tiếp xúc nhưng không chứng minh danh tính hoặc quyền. Cần xác thực workload, phân quyền theo hành động và áp dụng network policy phù hợp.

### 15.2. Để logic provider lan vào domain

Nếu mã nghiệp vụ kiểm tra trực tiếp các mã lỗi hoặc trạng thái riêng của nhà cung cấp ở nhiều nơi, việc thay đổi provider sẽ khó và dễ tạo hành vi không nhất quán. Dùng adapter và mô hình nội bộ có ngữ nghĩa rõ.

### 15.3. Retry mọi lỗi

Retry không giới hạn có thể tạo tải lớn hơn, lặp giao dịch và làm sự cố lan rộng. Cần timeout, backoff, jitter, idempotency và phân loại lỗi.

### 15.4. Không có quy trình cho trạng thái không xác định

Một request thanh toán timeout không chứng minh provider chưa thực hiện giao dịch. Hệ thống cần trạng thái pending/unknown, cơ chế truy vấn hoặc đối soát và quy tắc tránh gửi lại tùy tiện.

### 15.5. Chia sẻ credential giữa nhiều service

Credential dùng chung làm giảm khả năng truy vết và thu hồi có chọn lọc. Tách identity theo workload và cấp scope tối thiểu.

### 15.6. Không quản lý dependency trong catalog

Khi không có danh sách consumer và owner, việc deprecate API hoặc xử lý sự cố provider trở nên chậm. Metadata dependency cần được duy trì và xác thực định kỳ.

### 15.7. Không tính đến chi phí và điều khoản provider

Một API dễ tích hợp có thể phát sinh chi phí cao khi lưu lượng tăng, hoặc điều khoản dữ liệu không phù hợp. Cần đánh giá quota, billing, data processing và exit plan trước khi phụ thuộc sâu.

## 16. Checklist thiết kế một ranh giới tích hợp

Trước khi đưa một tích hợp vào production, nhóm có thể kiểm tra:

- [ ] Consumer, provider và owner hai phía đã được xác định.
- [ ] Mục đích tích hợp và dữ liệu đi qua đã được mô tả.
- [ ] Phân loại dữ liệu và yêu cầu lưu trữ/chuyển giao đã được xem xét.
- [ ] API hoặc event contract có schema, version và quy tắc tương thích.
- [ ] Authentication và authorization được thiết kế theo least privilege.
- [ ] Secret được lưu và xoay vòng qua cơ chế chuyên dụng.
- [ ] Network path, TLS, egress và webhook ingress được kiểm soát.
- [ ] Timeout, retry, idempotency, circuit breaker và fallback phù hợp với nghiệp vụ.
- [ ] Quota, rate limit, chi phí và giới hạn payload đã được biết.
- [ ] Metrics, logs, traces, dashboard và alert có owner.
- [ ] Runbook, escalation và quy trình đối soát đã sẵn sàng.
- [ ] Có kế hoạch versioning, deprecation và xử lý khi provider ngừng dịch vụ.
- [ ] Dependency được ghi nhận trong service catalog hoặc hệ thống quản lý tương đương.

## 17. Nguyên tắc thực hành

- Xem mỗi tích hợp là một hợp đồng giữa các owner độc lập, có mục đích, dữ liệu, quyền và kỳ vọng vận hành rõ ràng.
- Thiết kế theo trust boundary và identity; không dùng vị trí mạng làm bằng chứng duy nhất cho độ tin cậy.
- Phân loại dữ liệu trước khi chia sẻ, đặc biệt khi dữ liệu đi ra ngoài tổ chức.
- Dùng API và event contract có version, schema, semantics và quy tắc tương thích.
- Chọn đồng bộ hoặc bất đồng bộ theo nhu cầu về kết quả, latency, tải và mức phụ thuộc.
- Dùng adapter để cô lập khác biệt provider khỏi logic domain; giữ quyết định nghiệp vụ trong ứng dụng.
- Bảo vệ mọi request bằng xác thực, phân quyền tối thiểu, secret management, mã hóa và audit.
- Thiết kế timeout, retry, idempotency, circuit breaker và fallback theo hành vi thực tế của nghiệp vụ.
- Theo dõi dependency qua service catalog, tracing, dashboard và runbook để xử lý thay đổi hoặc sự cố.
- Đánh giá provider theo bảo mật, SLA, chi phí, quota, data processing và khả năng chuyển đổi.

Ranh giới tích hợp tốt giúp các service nội bộ và nhà cung cấp bên ngoài phối hợp qua những hợp đồng có thể kiểm soát. Nền tảng cung cấp cơ chế dùng chung để khai báo dependency, cấp identity và kết nối, áp dụng policy, quan sát và quản lý vòng đời. Nhóm ứng dụng sở hữu logic nghiệp vụ, dữ liệu và quyết định xử lý khi dependency thay đổi hoặc thất bại. Khi các ranh giới được thiết kế rõ, tổ chức có thể mở rộng hệ sinh thái dịch vụ mà vẫn giữ được bảo mật, độ tin cậy và khả năng thay đổi của từng thành phần.

