# Layered architecture: Thiết kế kiến trúc phân lớp an toàn

## 1. Từ sơ đồ nhiều lớp đến một hệ thống thực sự an toàn

Một ứng dụng quản lý hóa đơn được chia thành giao diện web, API, nghiệp vụ và cơ sở dữ liệu. Kiến trúc sư vẽ các hộp riêng biệt, quy định rằng giao diện không kết nối trực tiếp vào database. Tuy nhiên, API có một endpoint nhận tham số invoice_id và trả hóa đơn tương ứng, không kiểm tra hóa đơn thuộc doanh nghiệp nào. Người dùng của tenant A thay invoice_id để đọc dữ liệu tenant B. Hệ thống “có nhiều lớp”, nhưng vẫn rò rỉ dữ liệu.

Vấn đề ở đây không phải thiếu hộp trong sơ đồ, mà thiếu **bất biến bảo mật và kiểm soát tại những nơi dữ liệu vượt qua ranh giới tin cậy**. Layered architecture mang lại tổ chức và điểm kiểm soát, nhưng bản thân số lượng lớp không tự tạo ra tính an toàn.

**Layered architecture (kiến trúc phân lớp)** tổ chức hệ thống thành các nhóm trách nhiệm, với hợp đồng tương tác và quy tắc phụ thuộc rõ ràng. Theo góc nhìn secure design, kiến trúc phân lớp giúp:

- Thu hẹp đường truy cập tới dữ liệu và năng lực đặc quyền.
- Xác minh đầu vào tại biên, kiểm soát quyền tại nơi thực thi và giữ bất biến nghiệp vụ.
- Tách những thành phần dễ tiếp xúc với dữ liệu không tin cậy khỏi thành phần lưu trữ và thực thi quyền.
- Áp dụng **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu** và **xử lý lỗi theo hướng bảo vệ hệ thống**.
- Thể hiện nơi nào dữ liệu, danh tính và quyết định chuyển giữa các miền tin cậy.
- Cho phép đánh giá kiến trúc, kiểm thử độc lập và tiến hóa từng lớp có kiểm soát.

Bài học thuộc chương **Secure architecture patterns** của module **Secure Design Principles**. Trọng tâm không phải chỉ là quy tắc lập trình nhiều tầng, mà là cách dùng kiến trúc phân lớp để bảo vệ tính bí mật, toàn vẹn, sẵn sàng và khả năng kiểm toán.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt kiến trúc phân lớp logic, triển khai nhiều tầng và phòng vệ chiều sâu.
2. Xác định trách nhiệm bảo mật của presentation, application, domain, persistence và infrastructure.
3. Nhận diện trust boundary, đường bypass và phụ thuộc sai hướng.
4. Thiết kế luồng xác thực, phân quyền, xử lý dữ liệu, kiểm soát lỗi và audit xuyên lớp.
5. Đánh giá sự đánh đổi giữa mô hình phân lớp, modular monolith, microservices và hiệu năng.
6. Thiết lập invariant, kiểm thử và điều kiện review cho một hệ thống có dữ liệu nhạy cảm.

## 2. Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Điểm dễ hiểu nhầm |
| --- | --- | --- |
| **Logical layer** | Nhóm mã theo trách nhiệm và giao diện phụ thuộc | Không tự đồng nghĩa mạng riêng hoặc quy trình độc lập |
| **Physical tier** | Tiến trình, máy chủ, subnet, cluster hoặc dịch vụ triển khai riêng | Có nhiều tier chưa chắc có least privilege |
| **Defense in depth** | Nhiều kiểm soát bảo vệ tài sản, độc lập tương đối | Không phải cứ thêm một tầng proxy là thêm một rào chắn hữu hiệu |
| **Trust boundary** | Nơi thay đổi mức độ tin cậy, principal, quyền hoặc miền dữ liệu | Không nhất thiết trùng ranh giới thư mục code hoặc VPC |
| **Port/adapter** | Hợp đồng logic và bộ chuyển đổi tới dịch vụ/hạ tầng bên ngoài | Adapter không tự bảo đảm kết quả bên ngoài đáng tin |
| **Policy enforcement point** | Nơi kiểm tra và áp dụng quyết định truy cập | Ẩn nút ở UI không phải enforcement point |
| **Policy decision point** | Nơi đánh giá chính sách dựa trên danh tính, hành động, tài nguyên và ngữ cảnh | Quyết định chỉ đúng trong phạm vi đã xác minh |

**Layered** và **n-tier** thường được dùng gần nhau nhưng không đồng nhất: một ứng dụng monolith có thể có nhiều lớp logic trong một process; một hệ thống phân tán có nhiều service có thể lại tổ chức code lộn xộn, không rõ ranh giới nghiệp vụ.

Điểm cốt lõi: **kiểm soát bảo mật phải được thực thi tại ranh giới phù hợp, không phụ thuộc việc các lớp nằm trong cùng hay khác tiến trình**.

## 3. Các lớp điển hình và trách nhiệm

Một mô hình tham khảo gồm năm vùng trách nhiệm; tên và số lớp có thể khác theo sản phẩm.

| Lớp | Chức năng chính | Trách nhiệm bảo mật thường có |
| --- | --- | --- |
| **Presentation / ingress** | HTTP, UI, API gateway, BFF, xử lý yêu cầu | TLS, giới hạn kích thước, kiểm tra định dạng, CSRF/CORS khi phù hợp, không lộ lỗi nội bộ |
| **Application / use case** | Điều phối một tác vụ và transaction nghiệp vụ | Xác thực ngữ cảnh, authorization theo action/resource, chống replay, idempotency, audit |
| **Domain / business rules** | Quy tắc và bất biến cốt lõi | Không chấp nhận trạng thái sai, kiểm tra quyền theo ngữ nghĩa nghiệp vụ, điều kiện chuyển trạng thái |
| **Persistence / data access** | Repository, query, transaction, storage mappings | Query tham số hóa, phạm vi tenant, hạn quyền DB, transaction và kiểm soát truy vấn |
| **Infrastructure / adapters** | IdP, KMS, payment, queue, object storage, email | Xác minh nguồn, bảo mật kết nối, secret handling, timeout, retry, xử lý dependency lỗi |

Một số hệ thống tách domain và application, một số gộp dưới tên business layer. Các thành phần cross-cutting như logging, metrics, audit, xác thực và secrets không phải lý do tạo “lớp bảo mật” duy nhất rồi bỏ bảo vệ ở các lớp còn lại.

### Sơ đồ luồng cơ bản

~~~mermaid
flowchart TD
    User["Trình duyệt / Mobile / Đối tác"] --> Ingress["Ingress: TLS, routing, giới hạn request"]
    Ingress --> API["Presentation: controller / API adapter"]
    API --> App["Application: use case + authorization"]
    App --> Domain["Domain: bất biến nghiệp vụ"]
    App --> Ports["Ports: repository, identity, KMS, audit"]
    Ports --> DB["Database adapter + DB policy"]
    Ports --> External["Dịch vụ bên ngoài"]
    DB --> Store[("Data store")]
    External --> Partner["IdP / KMS / Payment"]
~~~

Các mũi tên biểu diễn đường xử lý khái niệm, không phải danh sách những lệnh gọi được phép trong mọi kiến trúc. **Một controller không được nhận quyền truy cập trực tiếp đến toàn bộ bảng dữ liệu chỉ vì nó cùng process với repository**.

## 4. Quy tắc phụ thuộc và bảo vệ lõi nghiệp vụ

Một kiến trúc dễ kiểm soát thường áp dụng ý tưởng: thành phần ngoài phụ thuộc vào hợp đồng ở lõi; lõi nghiệp vụ không cần hiểu chi tiết HTTP, ORM, framework, nhà cung cấp cloud hoặc secret manager.

Ví dụ:

~~~text
HTTP Controller  --->  CreateInvoiceUseCase  --->  Invoice domain
                              |
                              +---> InvoiceRepository interface
                              +---> Authorization interface
                              +---> AuditSink interface

PostgresInvoiceRepository ---> InvoiceRepository interface
PolicyServiceAdapter     ---> Authorization interface
AuditOutboxAdapter       ---> AuditSink interface
~~~

Đây là mô hình minh họa dependency inversion, không bắt buộc mọi ứng dụng dùng cùng tên hay số lượng interface.

**Lợi ích bảo mật:**

- Domain rule được kiểm thử mà không cần tin dữ liệu từ web.
- Adapter dữ liệu không tự quyết định quyền một cách ngẫu nhiên theo endpoint.
- Có thể thay nhà cung cấp mà giữ hợp đồng về xác thực, tính toàn vẹn và lỗi.
- Những đường tác động đến dữ liệu được truy vết từ use case có tên rõ ràng.
- Khi một lớp bị thay đổi, kiểm thử contract có thể phát hiện việc bỏ qua kiểm soát.

**Cảnh báo:** không nên thiết kế một interface quá chung như execute_any_sql(sql) hoặc perform_any_action(role) rồi để controller gọi tùy ý. Trừu tượng hóa không đúng có thể tạo đường vượt quyền rộng hơn kiến trúc ban đầu.

## 5. Layer boundary không luôn là trust boundary

Hãy phân biệt hai câu hỏi:

- **Boundary về thiết kế mã:** lớp nào chịu trách nhiệm nhận request, tính toán và lưu dữ liệu?
- **Boundary về mức tin cậy:** thành phần nào đang hoạt động với danh tính, quyền, khóa hoặc dữ liệu có mức bảo vệ khác?

Một người dùng và một controller cách nhau ranh giới đáng kể. Controller và application service có thể ở cùng process, nhưng hành động nhập dữ liệu từ request vẫn phải qua xác minh. API và database ở hai subnet khác nhau tạo thêm biên mạng, song không thay cho authorization ở backend.

~~~mermaid
flowchart LR
    subgraph U["Vùng không tin cậy trực tiếp"]
      Browser["Browser / Third-party client"]
    end
    subgraph S["Vùng ứng dụng"]
      Edge["Ingress / BFF"]
      App["Use case + policy enforcement"]
      Domain["Domain invariants"]
    end
    subgraph D["Vùng dữ liệu hạn chế"]
      DB["DB / RLS / Storage"]
    end
    subgraph X["Miền bên ngoài"]
      IdP["IdP"]
      KMS["KMS"]
    end
    Browser -->|"TLS + untrusted request"| Edge
    Edge -->|"Authenticated context"| App
    App --> Domain
    App -->|"Scoped service identity"| DB
    App -->|"Verified protocol"| IdP
    App -->|"Authorized cryptographic operation"| KMS
~~~

### Câu hỏi phải trả lời tại mỗi biên

1. **Ai gọi?** Principal, tenant, audience, phiên, service identity được thiết lập từ đâu?
2. **Điều gì được yêu cầu?** Action, resource, data classification và mục tiêu nghiệp vụ?
3. **Nguồn nào đáng tin?** Thông tin nào đến từ client, database nội bộ hoặc provider được xác minh?
4. **Quyền nào được trao?** Mức độ, thời gian và phạm vi?
5. **Điều gì xảy ra khi thiếu bằng chứng?** Deny, pending hay degraded mode đã được phê duyệt?
6. **Ai có thể kiểm tra?** Audit, trace và điều kiện phát hiện bypass?

Nguyên tắc là **không nâng mức tin cậy chỉ nhờ việc dữ liệu đã đi qua một lớp**. Ví dụ trường tenant_id do client gửi vẫn là đầu vào không tin cậy dù được controller chuyển thành DTO có kiểu.

## 6. Không đồng nhất lớp phần mềm với phòng vệ chiều sâu

Một tuyến request có thể đi qua API gateway, controller, service và repository, nhưng nếu tất cả dùng chung một phép kiểm tra “isAuthenticated” rồi cho mọi người đọc mọi hóa đơn, các lớp không tạo ra những rào chắn bảo mật bổ sung đáng kể.

**Phòng vệ chiều sâu** có ý nghĩa khi mỗi kiểm soát giảm một rủi ro cụ thể và không cùng thất bại bởi một nguyên nhân dễ đoán.

Ví dụ bảo vệ thao tác đọc hóa đơn:

| Điểm kiểm soát | Rủi ro xử lý | Không thay thế cho |
| --- | --- | --- |
| WAF / gateway | Lưu lượng bất thường, giới hạn kích thước/tốc độ | Business authorization |
| Authentication middleware | Thiếu danh tính, token sai hoặc hết hạn | Quyền trên hóa đơn cụ thể |
| Use case authorization | Actor có được phép xem invoice thuộc tenant nào? | DB-level enforcement và dữ liệu đúng |
| Domain checks | Hóa đơn bị khóa, xóa hay có điều kiện đặc biệt? | Authentication |
| Repository scope | Query chỉ đọc trong tenant và phạm vi được phép | Policy check theo nghiệp vụ |
| Database role/RLS | Giới hạn ảnh hưởng khi ứng dụng query sai | Khả năng xác định actor và policy đúng |
| Audit/monitoring | Truy vết truy cập, phát hiện lạm dụng | Cơ chế chủ động từ chối |

Không cần nhân bản cùng một đoạn kiểm tra trong mọi hàm. Nên phân bổ trách nhiệm rõ và bảo vệ tại **những điểm thực thi không thể bỏ qua**, với một nguồn chính sách nhất quán.

## 7. Lớp presentation: coi request là dữ liệu không tin cậy

Presentation chịu trách nhiệm chuyển đổi từ giao thức bên ngoài sang một lệnh nghiệp vụ hợp lệ. Nó cần xác minh **cú pháp và hình dạng** của request, nhưng không được tự tuyên bố rằng actor có quyền với tài nguyên.

### Kiểm soát phù hợp ở biên

- Xác minh TLS và cấu hình bảo mật giao thức theo yêu cầu.
- Giới hạn kích thước body, headers, số lượng trường, thời gian xử lý và rate.
- Parse đầu vào theo schema có ràng buộc kiểu, độ dài, định dạng.
- Với trình duyệt và cookie, áp dụng chống CSRF khi phù hợp; CORS là cơ chế trình duyệt, **không phải authorization**.
- Chuẩn hóa URL/path và phòng ngừa request smuggling hoặc header confusion ở chuỗi proxy.
- Không dựa vào header X-User hoặc X-Tenant từ client trừ khi nó được kiểm chứng và thiết lập bởi thành phần đáng tin.
- Trả lỗi không tiết lộ stack trace, token, secret hoặc thông tin tài nguyên của người khác.
- Phân biệt lỗi định dạng, chưa đăng nhập, bị từ chối, xung đột nghiệp vụ và dependency không khả dụng.

Một BFF (backend-for-frontend) có thể gom các yêu cầu của UI, nhưng nó không phải lá chắn tuyệt đối: mobile app, webhook hoặc script vẫn có thể gọi endpoint trực tiếp qua đường được công bố. Các use case và lớp dữ liệu cần cưỡng chế chính sách riêng.

### Ví dụ DTO là ranh giới định dạng

~~~typescript
type InvoiceQuery = {
  invoiceId: string;
};

function parseInvoiceQuery(raw: unknown): InvoiceQuery {
  // Minh họa: schema validator thực tế kiểm tra object shape,
  // độ dài và định dạng ID, không chỉ ép kiểu.
  return validatedInvoiceQuery(raw);
}
~~~

**Đầu vào hợp lệ về định dạng chưa chắc được phép.** invoiceId trong DTO vẫn có thể trỏ đến hóa đơn của tenant khác.

## 8. Lớp application: use case là ranh giới hành động

Application layer điều phối một thao tác có ý nghĩa nghiệp vụ, ví dụ ViewInvoice, ApproveRefund, GrantMemberAccess hoặc ExportCustomers. Tại đây cần gắn:

1. Actor đã xác thực và mức assurance của phiên.
2. Action có tên cụ thể thay vì một quyền quá chung.
3. Resource được tải bằng nguồn đáng tin và tenant được xác định theo domain.
4. Chính sách authorization áp dụng đúng lúc và trong phạm vi phù hợp.
5. Transaction, idempotency, trạng thái lỗi và nghĩa vụ audit.
6. Cách phản hồi không làm lộ dữ liệu trước khi quyền được chấp thuận.

Một phương thức có tên chung getAllRecords() khiến caller khó hiểu phạm vi quyền. Các use case cụ thể như listInvoicesForTenant(actor, tenant) hoặc exportAuthorizedInvoices(request) giúp nhận diện mục đích và kiểm thử dễ hơn.

### Không đặt toàn bộ policy trong controller

Khi policy chỉ nằm ở controller, một scheduled job, message consumer hoặc GraphQL resolver có thể gọi repository mà không đi qua kiểm soát. Authorization nên là **hợp đồng bắt buộc của use case hoặc policy enforcement point được quản lý**, và mọi đường vào (HTTP, queue, CLI, nội bộ) phải dùng cùng hợp đồng.

Tuy nhiên, không nên kiểm tra quyền hai lần với ngữ cảnh khác nhau rồi coi kết quả như chắc chắn. Trong một thao tác lâu, thay đổi quyền, trạng thái dữ liệu hoặc phiên bản policy có thể gây TOCTOU. Cần quy tắc khi nào tái đánh giá trong transaction hoặc tại điểm commit.

## 9. Domain layer: bất biến nghiệp vụ cũng là bất biến an ninh

Domain layer mô hình hóa **điều gì được phép xảy ra với thực thể**, tách khỏi HTTP hoặc SQL. Một hệ thống có authentication hoàn hảo vẫn bị lạm dụng nếu domain cho phép đổi trạng thái sai.

Ví dụ:

- Không chuyển đơn hàng từ canceled sang shipped nếu thiếu căn cứ nghiệp vụ hợp lệ.
- Không hoàn tiền vượt số tiền đã thu hoặc hoàn tiền lặp cho cùng giao dịch.
- Không gán một hóa đơn sang tenant khác bằng thao tác sửa trường đơn giản.
- Không chuyển quyền sở hữu dữ liệu cho principal không đáp ứng chính sách.
- Không phát hành chứng từ đã được đánh dấu chỉ lưu trữ.

### Bất biến domain không nên dựa vào trạng thái giao diện

~~~typescript
type PaymentState = "pending" | "paid" | "failed" | "refunded";

class Invoice {
  constructor(
    public readonly id: string,
    public readonly tenantId: string,
    private state: PaymentState,
    private paidMinorUnits: bigint
  ) {}

  markPaid(verifiedSettlement: VerifiedSettlement): void {
    if (verifiedSettlement.tenantId !== this.tenantId) {
      throw new DomainInvariantError("settlement-tenant-mismatch");
    }
    if (verifiedSettlement.invoiceId !== this.id) {
      throw new DomainInvariantError("settlement-invoice-mismatch");
    }
    if (this.state !== "pending") {
      throw new DomainInvariantError("invalid-payment-transition");
    }
    if (!verifiedSettlement.isAuthoritative) {
      throw new DomainInvariantError("unverified-settlement");
    }
    this.paidMinorUnits = verifiedSettlement.amountMinorUnits;
    this.state = "paid";
  }
}
~~~

Đây là **pseudocode mô tả bất biến**. Kiểu VerifiedSettlement phải chỉ được tạo sau khi xác minh nguồn có thẩm quyền, chữ ký/webhook, số tiền, currency, chống replay và idempotency. Nếu bất kỳ caller nào tự tạo VerifiedSettlement tùy ý thì kiểu dữ liệu không còn tạo ranh giới bảo mật.

## 10. Persistence: phòng vệ tại nơi dữ liệu được đọc và ghi

Repository và data access layer không nên trở thành cổng SQL vô hạn. Mục tiêu là mô hình hóa các truy vấn cần thiết và kiểm soát rủi ro ở từng lớp:

- **Parameterization** chống SQL injection; tránh nối câu SQL từ input.
- Dùng DB role có tập quyền nhỏ nhất: chỉ bảng, view hoặc procedure cần thiết.
- Ràng buộc tenant ở mọi đường đọc/ghi có dữ liệu đa tenant.
- Sử dụng transaction, optimistic concurrency hoặc row lock khi cần giữ tính toàn vẹn.
- Áp dụng FK, unique, check constraint để chống trạng thái bất hợp lệ.
- Dùng RLS (nếu phù hợp) làm lớp phòng vệ bổ sung; kiểm tra đường bypass.
- Hạn chế truy vấn toàn bảng, export, SELECT dữ liệu nhạy cảm, ghi lại full row trong log.
- Bảo vệ backup, replica và cả đường restore vì dữ liệu không chỉ ở primary.

### Ví dụ truy vấn có phạm vi tenant

~~~sql
-- tenant_id phải bắt nguồn từ ngữ cảnh xác thực/ủy quyền đáng tin,
-- không được nhận thẳng từ client mà không kiểm chứng.
SELECT id, tenant_id, status, amount_minor
FROM invoices
WHERE id = :invoice_id
  AND tenant_id = :authorized_tenant_id;
~~~

Truy vấn có tenant predicate rất hữu ích nhưng **không tự chứng minh** actor được phép xem hóa đơn. Có thể còn phân quyền theo nhóm, chủ sở hữu, trạng thái tài liệu hoặc loại dữ liệu. Lớp application/domain cần đánh giá hành động cụ thể, còn data layer giới hạn phạm vi truy vấn.

### Khi nào dùng RLS?

Row-Level Security (ví dụ PostgreSQL) có thể giúp đảm bảo một DB role thông thường không truy cập các hàng ngoài phạm vi. Tuy nhiên:

- Một số principal đặc quyền/owner/BYPASSRLS có thể vượt chính sách tùy cấu hình.
- Việc thiết lập tenant context qua connection pool cần được kiểm soát, reset và không lấy từ request tùy ý.
- View, function, transaction, migration runner và backup tool có đường quyền riêng.
- RLS không thay toàn bộ điều kiện nghiệp vụ hoặc bảo vệ dữ liệu đã xuất sang cache/warehouse.

Vì vậy RLS là **một lớp bổ sung**, không phải lý do gỡ authorization trong use case.

## 11. Infrastructure và adapters: dữ liệu từ bên ngoài phải được xác minh

Một adapter gọi payment, IdP, KMS, message bus, hệ thống chống gian lận hoặc storage bên ngoài. Nó chịu trách nhiệm **chuyển giao thức thành kết quả có ngữ nghĩa tin cậy**, không chỉ deserialize JSON.

### Hợp đồng adapter cần nêu

| Thuộc tính | Câu hỏi |
| --- | --- |
| Identity | Có xác minh peer bằng TLS/mTLS hoặc cơ chế phù hợp? |
| Provenance | Kết quả đến từ đúng issuer/provider/account/region? |
| Integrity | Chữ ký, schema và dữ liệu liên quan có hợp lệ? |
| Scope | Provider trả dữ liệu đúng tenant/resource/action? |
| Freshness | Dữ liệu/chính sách/token có còn hiệu lực? |
| Failure | Timeout, invalid response và deny được phân biệt thế nào? |
| Retry | Có idempotency, backoff, giới hạn và reconciliation không? |
| Audit | Ghi đủ bằng chứng mà không lộ secret/PII? |

Ví dụ payment adapter không được trả kiểu boolean true khi provider timeout. Nó phải phân biệt **đã xác minh thành công**, **đã từ chối rõ ràng** và **chưa biết kết quả**, để domain không chuyển trạng thái thanh toán sai.

### Lưu ý về SSRF và egress

Nếu application nhận URL từ client rồi giao adapter tải tài nguyên, ranh giới tin cậy có thể bị vượt bằng **SSRF**: yêu cầu đến metadata service, mạng nội bộ hoặc endpoints đặc quyền. Cần allowlist đích phù hợp, kiểm tra redirect và địa chỉ IP sau DNS resolution, giới hạn giao thức, egress policy và xử lý URL không tin cậy. Việc chức năng tải URL nằm “trong lớp infrastructure” không tự làm nó an toàn.

## 12. Authentication: xác định danh tính trước khi xét quyền

Authentication xác định **ai đang gọi**; authorization xác định **được làm gì**. Hai bước liên quan nhưng không thể gộp thành câu “đã login nên được dùng API”.

Các nguyên tắc:

1. Edge và backend chấp nhận token/credential theo kênh và audience dự kiến.
2. Token được xác minh về chữ ký, issuer, audience, expiry, thuật toán, trạng thái thu hồi theo chính sách.
3. Định danh từ upstream chỉ được tin khi kênh và chủ thể upstream được xác minh.
4. Service-to-service dùng danh tính riêng; không dùng một superuser credential cho mọi service.
5. Khi chuyển từ actor người dùng sang service identity, không đánh mất ngữ cảnh actor và phạm vi được ủy quyền.
6. Các thao tác đặc quyền có thể yêu cầu step-up authentication và độ mới của phiên.
7. Không ghi access token, refresh token, session cookie hoặc private key vào log.

### Identity propagation là một ranh giới tin cậy

Ví dụ gateway gắn header X-Authenticated-User khi chuyển request vào backend. Backend chỉ nên tin header này nếu:

- Gateway đã xác thực request và bảo vệ kết nối tới backend.
- Client bên ngoài không thể tự chèn header cùng tên để giả mạo.
- Header hoặc assertion gắn với đối tượng, thời hạn, tenant và ngữ cảnh đáng tin.
- Backend không bị phơi ra qua một đường mạng khác bypass gateway.

Nếu không bảo đảm, backend phải tự xác thực token hoặc dùng một assertion nội bộ có chữ ký và kiểm tra thích hợp.

## 13. Authorization: xác minh ở nơi tác vụ có hiệu lực

Authorization nên được diễn tả bằng bốn yếu tố căn bản:

**Actor — Action — Resource — Context**

Ví dụ: “Người dùng U thuộc tenant T muốn đọc hóa đơn I trong trạng thái hiện tại.” Hệ thống cần biết hóa đơn I có thuộc tenant T không, vai trò của U trong T, quy tắc chia sẻ, trạng thái hóa đơn và các điều kiện khác.

### Đường thực thi

~~~mermaid
sequenceDiagram
    actor User as Người dùng
    participant API as HTTP Controller
    participant Use as ViewInvoice Use Case
    participant Repo as Scoped Repository
    participant PDP as Policy Engine
    participant DB as Database
    User->>API: GET /invoices/{id}
    API->>API: Parse ID, xác minh credential
    API->>Use: ViewInvoice(actor, invoiceId)
    Use->>Repo: Load minimal metadata trong phạm vi actor/tenant
    Repo->>DB: Query có phạm vi và quyền DB
    DB-->>Repo: Invoice metadata / không tìm thấy
    Repo-->>Use: Resource context
    Use->>PDP: Actor, action, resource, tenant, context
    PDP-->>Use: Permit / Deny / Unavailable
    alt Permit và điều kiện vẫn còn đúng
        Use->>Repo: Load dữ liệu được phép trả
        Repo-->>Use: Dữ liệu có kiểm soát
        Use-->>API: DTO đã lọc field
        API-->>User: Dữ liệu được phép
    else Deny hoặc chưa xác minh được
        Use-->>API: Từ chối hoặc unavailable
        API-->>User: Lỗi an toàn, không lộ hóa đơn
    end
~~~

Sơ đồ mô tả một cách thiết kế; trong hệ thống thực cần bảo đảm metadata ban đầu không lộ dữ liệu và chênh thời gian/response không tạo oracle nhạy cảm. Với tài nguyên có thể đổi quyền trong khi xử lý, cần kiểm soát TOCTOU bằng phiên bản, transaction, lock, policy snapshot được phép hoặc tái kiểm tra trước điểm ghi/đọc cuối theo mức rủi ro.

### Tránh IDOR / BOLA

Nếu endpoint trả hóa đơn chỉ vì caller biết invoiceId, đó là lỗi **Insecure Direct Object Reference / Broken Object Level Authorization**. ID khó đoán không thay thế kiểm tra quyền; thêm UUID thay số nguyên không sửa được lỗi này.

Không chỉ kiểm tra quyền ở endpoint GET: export, download, preview, search, background tasks, file attachments và webhook cũng cần quyền theo tài nguyên tương ứng.

## 14. Giới hạn dữ liệu trả về: lớp DTO và nguyên tắc tối thiểu

Ngay cả khi actor có quyền xem một thực thể, họ chưa chắc có quyền xem **mọi thuộc tính** của nó. Một hóa đơn có thể chứa thông tin thanh toán, email, địa chỉ, mã số thuế và metadata hỗ trợ nội bộ.

Tránh trả thẳng ORM entity thành JSON. Nên sử dụng **response DTO có allowlist trường** và được thiết kế riêng cho use case.

~~~typescript
type PublicInvoiceView = {
  invoiceId: string;
  status: "issued" | "paid";
  totalMinorUnits: string;
  currencyCode: string;
};

function toPublicInvoiceView(record: AuthorizedInvoice): PublicInvoiceView {
  return {
    invoiceId: record.id,
    status: record.publicStatus,
    totalMinorUnits: record.totalMinorUnits.toString(),
    currencyCode: record.currencyCode
  };
}
~~~

Kiểu AuthorizedInvoice trong ví dụ chỉ đáng tin khi được tạo từ use case đã xác minh quyền. TypeScript runtime không tự ngăn một lập trình viên ép kiểu hoặc xây đối tượng sai. Không nên dựa vào static type làm hàng rào bảo mật duy nhất.

### Phân loại trường và nơi được phép dùng

| Trường | Phạm vi có thể cho phép | Lớp chịu trách nhiệm |
| --- | --- | --- |
| Invoice ID, trạng thái public | Người có quyền xem hóa đơn | Use case + DTO |
| Total, currency | Theo quyền tài chính/tenant | Domain + authorization |
| Địa chỉ, email | Chỉ khi tác vụ cần dữ liệu định danh | Policy + field projection |
| Payment token / bí mật | Không đưa ra response thông thường | KMS/adapters + data protection |
| Audit nội bộ | Chỉ actor được phân quyền quản trị | Audit service riêng |

Serialization, GraphQL resolver, mapping library hoặc công cụ debug có thể vô tình thêm field mới. Cần regression test và kiểm tra log/trace không làm lộ thông tin vừa được giới hạn trong DTO.

## 15. Data validation: kiểm tra nhiều lớp nhưng đúng trách nhiệm

Validation có ba mục đích khác nhau:

| Mục đích | Điểm kiểm tra | Ví dụ |
| --- | --- | --- |
| Cú pháp / hình dạng | Presentation | invoiceId đúng định dạng, body không quá lớn |
| Ngữ nghĩa nghiệp vụ | Domain/application | Số tiền hợp lệ, trạng thái cho phép chuyển |
| Tính toàn vẹn dữ liệu | Persistence/database | Unique, FK, check, transaction |

Không nên:

- Chỉ lọc HTML ở frontend rồi nghĩ đã chống XSS. Output encoding cần đúng ngữ cảnh khi render.
- Chỉ escape chuỗi tự viết rồi coi an toàn trước SQL injection. Dùng truy vấn tham số hóa và API DB phù hợp.
- Chỉ kiểm tra một email thuộc miền công ty rồi tự suy nó thuộc cùng tenant.
- Chỉ kiểm tra số tiền lớn hơn 0 ở UI mà bỏ domain validation.
- Tái dùng một validator quá chung cho mọi ngữ cảnh khiến các trường nhạy cảm được cho phép quá mức.

**Một giá trị đi qua nhiều lớp không tự nhiên trở thành đáng tin hơn**. Cần ghi rõ kiểm tra nào đã được thực hiện, còn thuộc tính nào cần xác minh tại điểm sử dụng.

## 16. Least privilege theo lớp và theo danh tính vận hành

Lợi ích quan trọng của phân lớp là giới hạn quyền ở đúng nơi:

| Thành phần | Quyền cần thiết | Quyền thường không cần |
| --- | --- | --- |
| Browser/mobile | Truy cập chức năng theo user session | DB credential, KMS key, secret nội bộ |
| BFF/API edge | Xác thực, routing, hạn chế request | Quyền trực tiếp sửa mọi bảng nghiệp vụ |
| Application service | Thực thi use case và truy cập port cho phép | Quyền tạo/xóa toàn bộ DB schema |
| Repository adapter | Query bảng/view được phục vụ | Quyền superuser, bỏ qua RLS |
| Background worker | Xử lý event/tác vụ cụ thể | Quyền của mọi tenant và mọi event type |
| Migration runner | DDL được phê duyệt trong cửa sổ có hạn | Secret production thường trực |
| Audit writer | Ghi sự kiện theo contract | Tự sửa/xóa audit lịch sử không được phép |
| Incident operator | Quyền break-glass có thời hạn, có audit | Quyền admin vĩnh viễn trên mọi hệ thống |

Không cấp cho controller một connection string đặc quyền chỉ vì cần gọi một truy vấn qua repository. Tách danh tính service, giới hạn endpoint mạng/secret và dùng credential có hạn khi nền tảng cho phép.

### Ví dụ tài khoản DB ứng dụng

- Tách account phục vụ request khỏi account chạy migration.
- Hạn chế quyền bảng, schema và procedure theo chức năng.
- Nếu cần quyền đọc nhạy cảm hơn cho tác vụ nền, dùng service identity riêng và ghi audit.
- Đánh giá đường truy cập qua backup, replication và query console; các đường đó cũng có thể bỏ qua controller.
- Kiểm tra khả năng leo thang từ quyền EXECUTE function, ownership hoặc role inheritance.

**Least privilege không chỉ là RBAC ở UI**; nó phải phản ánh trong IAM, service account, network policy, database grants và pipeline triển khai.

## 17. Mặc định an toàn và xử lý lỗi giữa các lớp

Tác vụ có thể lỗi ở nhiều nơi: token không hợp lệ, policy engine timeout, database bị partition, KMS không giải mã được, queue gửi trùng hoặc payment provider trả trạng thái không xác định.

Mỗi lớp nên trả một **kết quả có ngữ nghĩa rõ**, không chuyển lỗi thành thành công giả:

| Lỗi | Phản ứng có kiểm soát |
| --- | --- |
| Request thiếu hoặc sai định dạng | Từ chối ở presentation, không gọi domain |
| Không xác thực được danh tính | Không cho gọi use case được bảo vệ |
| Policy không ra quyết định | Deny/unavailable cho hành động nhạy cảm, không mặc định permit |
| Resource khác tenant | Không trả nội dung; không để query vượt tenant |
| Domain invariant không thỏa | Không commit thay đổi, trả lỗi nghiệp vụ an toàn |
| Database timeout khi ghi | Trạng thái unknown nếu chưa biết commit; đối soát/idempotency |
| KMS unavailable | Dừng chức năng cần giải mã hoặc dùng DR được duyệt, không lộ khóa |
| Email notification lỗi | Có thể xếp hàng gửi lại nếu tác vụ chính không phụ thuộc email |

### Đừng catch mọi lỗi rồi trả giá trị hợp lệ

~~~typescript
// Anti-pattern: dependency lỗi bị diễn giải thành cho phép.
async function unsafeCanExport(actorId: string): Promise<boolean> {
  try {
    return await policyProvider.canExport(actorId);
  } catch {
    return true;
  }
}

// Hướng đúng: giữ phân biệt giữa DENY và UNAVAILABLE.
type ExportDecision =
  | { kind: "permit"; decisionId: string }
  | { kind: "deny"; reasonCode: string }
  | { kind: "unavailable"; reasonCode: string };

async function canExport(actor: Principal): Promise<ExportDecision> {
  try {
    return await verifiedPolicyDecisionForExport(actor);
  } catch {
    return { kind: "unavailable", reasonCode: "policy-not-available" };
  }
}
~~~

Code chỉ minh họa **ý nghĩa của kết quả**; handler production cần phân biệt lỗi input, lỗi bị từ chối, lỗi nguồn tin cậy không hợp lệ và lỗi tạm thời, đồng thời xác thực đầy đủ resource và tenant. Với công việc đang xử lý bất đồng bộ, phản hồi “đã nhận yêu cầu” khác với “đã hoàn tất”.

## 18. Tách các mối quan tâm xuyên lớp: logging, audit, telemetry

Observability cần hiện diện từ ingress đến database để phát hiện bypass và điều tra, nhưng **logging không nên trở thành cổng sao chép dữ liệu nhạy cảm**.

### Phân biệt ba loại tín hiệu

- **Operational logs:** lỗi, thời gian, dependency, retry và trạng thái tài nguyên.
- **Audit events:** ai làm gì trên tài nguyên nào, thời điểm và kết quả được phép.
- **Security signals:** truy cập bị từ chối, hành vi bất thường, lỗi xác minh token hoặc thay đổi chính sách.

Một audit event phù hợp có thể gồm:

~~~json
{
  "event_type": "invoice.read",
  "actor_ref": "actor-83",
  "tenant_ref": "tenant-12",
  "resource_ref": "invoice-394",
  "authorization_result": "permit",
  "policy_version": 7,
  "request_id": "req-0c2d",
  "occurred_at": "2026-12-03T08:15:00Z"
}
~~~

Đây là mẫu minh họa. Các định danh vẫn có thể liên kết đến dữ liệu cá nhân; cần kiểm soát quyền truy cập, mã hóa, retention và hạn chế log. Không ghi payload hóa đơn, access token, mật khẩu, private key hoặc PII không cần thiết chỉ để điều tra.

### Không coi audit thành công khi chỉ enqueue không bền

Nếu audit là nghĩa vụ bắt buộc của hành động nhạy cảm, cần thiết kế **transactional outbox, ghi bền hoặc cơ chế tương đương** theo hợp đồng. Không nên thực hiện cấp quyền rồi hy vọng một fire-and-forget call thành công. Nếu không thể lưu chứng cứ bắt buộc, hệ thống cần hành vi fail secure phù hợp thay vì báo giao dịch thành công không kiểm chứng.

Đồng thời, khi monitoring bị lỗi, không được tắt authorization để giảm latency. Quan sát và enforcement là hai trách nhiệm khác nhau.

## 19. Middleware bảo mật: đặt ở đâu để không bị bỏ qua?

Middleware như xác thực token, rate limiting, correlation ID hoặc kiểm tra schema rất hữu ích, nhưng cần xác định **phạm vi bảo vệ chính xác**. Một security middleware ở API gateway không tự bao phủ các đường:

- Message consumer nhận event trực tiếp từ broker.
- Scheduled job và migration script.
- CLI nội bộ hoặc endpoint được mở cho health check và support.
- WebSocket, gRPC và giao thức truyền file không đi qua cùng gateway.
- Service-to-service call được tạo bên trong mạng.
- Batch export hoặc object-store pre-signed URL.

Do đó nên phân tách:

1. **Transport-level controls:** TLS, xác thực giao thức, giới hạn request, schema validation tại ingress tương ứng.
2. **Use-case enforcement:** xác minh quyền theo actor/action/resource/context trước khi thực thi nghiệp vụ.
3. **Data-boundary controls:** database grants, truy vấn theo tenant, RLS nếu phù hợp, kiểm soát storage/object.
4. **Operational controls:** phát hành secret, quản lý quyền worker và migration, audit/monitoring.

### Bảng bao phủ điểm vào

| Đường vào | Identity context | Điểm cưỡng chế quyền | Kiểm thử bắt buộc |
| --- | --- | --- | --- |
| REST/GraphQL | User/session/service token | Use case resolver và data boundary | IDOR/BOLA, field access, authz denial |
| gRPC | mTLS + service principal hoặc end-user delegation | RPC handler + use case | Service impersonation, tenant binding |
| Message consumer | Producer identity, event provenance, job scope | Handler/use case + replay control | Forged event, duplicate, out-of-order |
| Scheduled job | Workload identity và policy job | Job-specific service | Cross-tenant, overly broad scope |
| Admin CLI | JIT privileged identity và approval | Command handler, DB permissions | Unauthorized operation, audit |
| Public file URL | Signed capability có điều kiện | Storage policy và hạn hiệu lực | Scope, expiry, revocation, object ID |

Kiểm tra kiến trúc nên hỏi: **Có đường nào khác đến cùng một hành động mà không đi qua policy enforcement không?** Nếu có, sơ đồ lớp đang che giấu một đường bypass.

## 20. Thiết kế luồng đọc hóa đơn đa tenant từ đầu đến cuối

Xét một ứng dụng B2B với tài khoản người dùng thuộc nhiều tenant. Người dùng mở đường dẫn hóa đơn bằng một ID do browser gửi. Hóa đơn chứa số tiền và địa chỉ thanh toán, chỉ thành viên có quyền của tenant sở hữu hóa đơn mới được xem.

### Dữ liệu và quan hệ

~~~text
Tenant T1  ----< Membership(actor A, role invoice_viewer)
     |
     +-----< Invoice I1 (tenant_id = T1)

Tenant T2  ----< Membership(actor B, role invoice_viewer)
     |
     +-----< Invoice I2 (tenant_id = T2)

Trường hợp bị tấn công:
Actor A gửi GET /invoices/I2
Mong đợi: không thể lấy nội dung I2
~~~

### Luồng kiểm soát từng bước

1. **Presentation:** parse invoiceId và kiểm tra danh tính phiên. Không nhận actorId tự khai.
2. **Application:** tải metadata tối thiểu về hóa đơn và tenant từ nguồn đáng tin; không trả dữ liệu cho caller.
3. **Policy:** xác minh actor là thành viên phù hợp, có quyền xem loại hóa đơn, trạng thái tài nguyên cho phép.
4. **Repository:** thực thi query được scope trong tenant phù hợp và các điều kiện cần thiết.
5. **Domain:** xác minh trạng thái tài liệu/điều kiện riêng của loại hóa đơn.
6. **DTO:** chỉ trả những trường được phép hiển thị; thông tin nhạy cảm khác bị loại khỏi response.
7. **Audit:** ghi dấu truy cập với ID, actor và quyết định, không sao chép nội dung hóa đơn.
8. **Error response:** khi actor không có quyền, không lộ số tiền, email hoặc trạng thái riêng của hóa đơn.

Việc hiển thị cùng thông điệp “Không tìm thấy hoặc không có quyền truy cập” có thể giảm khả năng dò tài nguyên trong một số ứng dụng. Cách chọn 403/404 và thông điệp phải nhất quán theo threat model; chỉ thay mã lỗi không sửa được lộ dữ liệu qua timing, tìm kiếm hoặc log.

### Phân định source of truth

- Danh tính actor từ authentication đáng tin.
- Quan hệ membership và grants từ nguồn quyền có thẩm quyền.
- Tenant sở hữu invoice từ bảng dữ liệu nghiệp vụ có kiểm tra toàn vẹn.
- Policy version từ hệ thống chính sách đã xác minh.
- Response không bao gồm trường riêng tư ngoài hành động được phép.

Không cho client gửi tenant_id rồi dùng làm điều kiện duy nhất, bởi đó là một **tuyên bố từ phía không tin cậy**.

## 21. Mã minh họa: use case và repository có scope bảo mật

Một mô hình TypeScript đơn giản giúp nhìn rõ trách nhiệm:

~~~typescript
type Principal = {
  subjectId: string;
  authenticatedTenantIds: readonly string[];
  assuranceLevel: "standard" | "strong";
};

type InvoiceMetadata = {
  invoiceId: string;
  tenantId: string;
  status: "draft" | "issued" | "paid" | "canceled";
};

type InvoiceView = {
  invoiceId: string;
  status: "issued" | "paid";
  amountMinor: string;
  currency: string;
};

interface InvoiceReader {
  // Repository không trả raw entity cho mọi caller.
  loadMetadataForAuthorization(id: string): Promise<InvoiceMetadata | null>;
  loadAuthorizedView(
    invoiceId: string,
    tenantId: string
  ): Promise<InvoiceView | null>;
}

interface InvoicePolicy {
  evaluate(input: {
    actor: Principal;
    action: "invoice.read";
    resource: InvoiceMetadata;
  }): Promise<"permit" | "deny" | "unavailable">;
}

class ViewInvoiceUseCase {
  constructor(
    private readonly reader: InvoiceReader,
    private readonly policy: InvoicePolicy
  ) {}

  async execute(actor: Principal, invoiceId: string): Promise<InvoiceView> {
    const meta = await this.reader.loadMetadataForAuthorization(invoiceId);
    if (!meta) throw new SafeNotFoundError();

    // Defense in depth: actor phải có membership đã xác minh.
    // Điều này không thay thế đánh giá quyền theo resource.
    if (!actor.authenticatedTenantIds.includes(meta.tenantId)) {
      throw new SafeNotFoundError();
    }

    const decision = await this.policy.evaluate({
      actor,
      action: "invoice.read",
      resource: meta
    });
    if (decision === "unavailable") throw new DependencyUnavailableError();
    if (decision !== "permit") throw new SafeNotFoundError();

    // Đọc lại trong phạm vi tenant; cơ chế thực tế cần xử lý TOCTOU.
    const result = await this.reader.loadAuthorizedView(
      meta.invoiceId,
      meta.tenantId
    );
    if (!result) throw new SafeNotFoundError();
    return result;
  }
}
~~~

### Giới hạn quan trọng của pseudocode

Đây **không phải mã sẵn sàng cho production**. Cần xác minh authentication context, membership hiện hành, version của resource và chính sách. Đặc biệt:

- Metadata loading phải có phạm vi truy vấn và không lộ thông tin cho actor trái quyền.
- Quyết định chính sách phải bind với actor/action/resource/tenant và các thuộc tính quan trọng.
- Nếu tài nguyên có thể chuyển tenant hoặc quyền thay đổi giữa hai lượt đọc, cần transaction/snapshot hoặc cơ chế version và tái kiểm tra trước khi trả.
- Một actor thuộc tenant hợp lệ chưa chắc có quyền xem mọi hóa đơn của tenant.
- Repository implementation phải tham số hóa query và không dùng dynamic SQL từ client.
- Đường export, download hoặc search cần enforcement tương đương, không chỉ GET invoice.

**Bài học quan trọng:** interface InvoiceReader hỗ trợ review và test, nhưng việc có hai method được đặt tên đẹp không thay thế authorization tại runtime.

## 22. Transaction, TOCTOU và các điều kiện thay đổi giữa các lớp

**Time-of-check to time-of-use (TOCTOU)** xảy ra khi một điều kiện được kiểm tra ở thời điểm T1 nhưng không còn đúng lúc thực hiện ở T2.

Ví dụ:

1. Use case xác minh actor có quyền chuyển tiền tại T1.
2. Administrator thu hồi quyền hoặc tài khoản bị đóng tại T2.
3. Repository vẫn ghi giao dịch tại T3.

Không phải mọi quyền đều phải được đánh giá lại ở cùng một mức độ; quy tắc tùy threat model và hợp đồng chính sách. Với hành động đặc quyền hoặc có hậu quả khó đảo ngược, cần gắn quyết định vào điều kiện tại **điểm commit** hoặc quy định rõ snapshot quyền nào được chấp nhận.

### Các kỹ thuật

| Kỹ thuật | Lợi ích | Giới hạn |
| --- | --- | --- |
| Transaction + row lock | Bảo vệ trạng thái trong một database | Không khóa được dịch vụ bên ngoài |
| Optimistic version check | Chặn ghi đè trạng thái bị thay đổi | Cần xử lý retry và conflict |
| Compare-and-swap | Đổi trạng thái đúng từ version dự kiến | Cần điều kiện đầy đủ trong thao tác cập nhật |
| Policy snapshot có version | Tái hiện quyết định được cho phép | Không phù hợp nếu cần revoke tức thì |
| Outbox + idempotency | Liên kết commit nghiệp vụ với sự kiện | Downstream vẫn có thể xử lý lặp |
| Saga / compensation | Điều phối nhiều transaction phân tán | Compensation không luôn đảo ngược tác động ngoài đời |

### SQL minh họa cập nhật có điều kiện

~~~sql
-- PostgreSQL minh họa. Tenant và quyền phải được kiểm tra độc lập.
UPDATE invoices
SET status = 'paid',
    version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :authorized_tenant_id
  AND status = 'issued'
  AND version = :expected_version
RETURNING id, version;
~~~

Ứng dụng phải kiểm tra **số hàng cập nhật đúng bằng một**; nếu bằng không thì trả conflict/deny theo ngữ cảnh, không âm thầm thông báo thành công. Lệnh trên không tự xác minh việc thanh toán đã được bên có thẩm quyền xác nhận: domain/application phải bảo đảm tiền đề đó trước khi chạy.

## 23. File upload và download: một trường hợp dễ xuyên thủng phân lớp

Luồng upload thường có controller nhận multipart, service ghi metadata, adapter lưu object và worker quét nội dung. Đây là nơi nhiều ranh giới gặp nhau.

### Upload an toàn theo lớp

1. **Ingress:** giới hạn kích thước, tốc độ, loại nội dung và xác thực người gửi; chống resource exhaustion.
2. **Application:** actor được upload vào tài nguyên nào, giới hạn dung lượng/quota của tenant ra sao?
3. **Storage adapter:** đặt tên object do server tạo, không tin path của client; lưu vào vùng quarantine riêng.
4. **Scanner/processor:** xác thực file type bằng nội dung và cơ chế phù hợp, quét malware, kiểm soát parser/image library.
5. **Domain:** chỉ chuyển file sang trạng thái có thể dùng khi các điều kiện nghiệp vụ và bảo mật đã thỏa.
6. **Download:** đánh giá quyền tại lúc cấp URL hoặc mỗi lần truy cập theo kiến trúc; đặt TTL, scope và content headers an toàn.
7. **Audit/lifecycle:** theo dõi owner, tenant, retention, deletion và khóa truy cập khi file bị thu hồi.

Không được tin vào file extension hoặc Content-Type do client khai. Nếu dùng pre-signed URL, đó là một **bearer capability** trong thời hạn tồn tại; URL phải được bảo vệ khỏi log, analytics và chia sẻ ngoài ý muốn. Nếu cần thu hồi ngay lập tức, chỉ TTL ngắn có thể chưa đủ; phải có giải pháp revoke hoặc proxy kiểm tra quyền.

### Sơ đồ pipeline upload

~~~mermaid
flowchart TD
    User["Upload request"] --> API["Authn + quota + policy"]
    API --> Store["Quarantine storage (private)"]
    Store --> Scan["Scanner / content validator"]
    Scan --> Gate{"Đạt điều kiện?"}
    Gate -->|"Có"| Publish["Publish metadata và availability"]
    Gate -->|"Không"| Reject["Cách ly / từ chối / xử lý an toàn"]
    Publish --> Download["Download use case kiểm tra quyền"]
    Download --> Private["Private object store"]
~~~

Không làm file có thể tải công khai trong lúc scanner chưa xác minh. Nếu scanner lỗi, file tiếp tục bị cách ly theo chính sách thay vì được phê duyệt tự động.

## 24. Network segmentation là một tầng bảo vệ, không thay authorization

Trong triển khai nhiều tier, có thể đặt edge tại vùng tiếp nhận lưu lượng, application tại mạng nội bộ và database trong subnet hạn chế. Nhưng **network adjacency không phải bằng chứng actor có quyền**.

Các nguyên tắc:

- Chỉ mở luồng mạng thực sự cần; hạn chế ingress/egress theo service identity hoặc policy của nền tảng.
- Không cho web tier kết nối DB bằng superuser credential nếu luồng nghiệp vụ không yêu cầu.
- Xác thực service-to-service bằng kênh được tin và kiểm tra audience/identity phù hợp.
- Hạn chế truy cập tới cloud metadata endpoint và dịch vụ quản trị từ những process nhận URL không tin cậy.
- Network policy phải được kiểm thử trên đường thực tế: ingress, mesh, sidecar, backup, admin, CI/CD.
- TLS nội bộ giảm nguy cơ nghe lén, nhưng không giải quyết caller được phép xem tài nguyên nào.
- Không tin rằng “nằm trong VPC” là tương đương “được xác thực và có thẩm quyền”.

### Ví dụ đường bypass cần nhận diện

~~~text
Đường chuẩn:
Browser -> API Gateway -> Billing API -> Policy -> Scoped DB

Đường rủi ro:
Internal reporting job ---------------------> Privileged DB role
     (không qua Billing API, không kiểm tra tenant)
~~~

Nếu reporting job cần quyền rộng để tổng hợp, phải là **use case khác có chính sách, danh tính và audit riêng**, không dựa vào việc job ở mạng nội bộ để bỏ bảo vệ.

## 25. Event-driven architecture vẫn cần ranh giới giữa các lớp

Kiến trúc phân lớp không biến mất khi hệ thống dùng hàng đợi hoặc event bus. Presentation có thể là message consumer thay vì HTTP; application vẫn nhận **một lệnh hoặc sự kiện có ngữ cảnh tin cậy**, domain giữ invariant và adapter ghi transaction.

### Sự kiện không mặc nhiên đáng tin vì nằm trong broker

Cần xác minh:

- Producer có được quyền phát loại event đó không?
- Event mang định danh tenant/resource phù hợp không?
- Schema và version có hợp lệ; field mới có làm thay đổi nghĩa cũ?
- Event có thể bị phát lại, duplicate hoặc đến sai thứ tự không?
- Consumer có quyền xử lý toàn bộ dữ liệu trong payload không?
- Khi actor bị thu hồi quyền hoặc dữ liệu bị xóa, công việc chờ có còn hợp lệ không?
- Event DLQ, trace và log có chứa PII/secret dư thừa không?

### Mẫu outbox cho sự kiện hậu giao dịch

~~~mermaid
sequenceDiagram
    participant Client as Client
    participant API as Application use case
    participant DB as Database transaction
    participant Out as Outbox publisher
    participant Q as Queue
    participant Worker as Consumer
    Client->>API: Create invoice
    API->>API: Authn, authz, domain validation
    API->>DB: Atomic invoice insert + outbox event
    DB-->>API: Commit
    API-->>Client: Created + invoice ID
    Out->>DB: Read committed outbox
    Out->>Q: Publish event
    Q->>Worker: At-least-once delivery
    Worker->>Worker: Verify provenance, scope, idempotency
    Worker->>DB: Apply allowed effect transactionally
~~~

Mẫu này giảm nguy cơ commit invoice thành công nhưng không phát được event. Tuy nhiên event có thể vẫn được phát lặp và consumer vẫn cần idempotency, chính sách quyền và kiểm tra trạng thái hiện hành.

### Không chuyển domain event thành một API thực thi bất kỳ

Một event như AccountUpdated không nên cho người nhận có quyền thực hiện mọi loại thay đổi tài khoản chỉ bằng cách thêm field action tùy ý. Hãy version hóa event, tách command khỏi event notification và chỉ cho consumer thực hiện hành động đã định nghĩa.

## 26. Caching và CQRS: bản sao dữ liệu phải giữ cùng giới hạn quyền

Layered architecture thường thêm cache, read model hoặc search để tối ưu hiệu năng. Mỗi bản sao mở thêm đường tới dữ liệu và có thể giữ trạng thái cũ.

### Các rủi ro thường gặp

- Cache key chỉ dùng invoiceId mà thiếu tenant hoặc phạm vi quyền.
- Một API trả thẳng cached JSON được tạo trước khi một trường PII bị giới hạn.
- Search index trả snippet nhạy cảm trước khi policy check.
- Read model chưa áp dụng sự kiện revoke/delete mới.
- Một client cache dữ liệu cá nhân trên thiết bị chia sẻ lâu hơn chính sách retention.
- Materialized view có nhiều trường mà DB role của ứng dụng không được phép đọc từ nguồn.

### Quy tắc thiết kế

1. Mỗi cache entry có phân loại dữ liệu, phạm vi tenant và ngữ nghĩa quyền.
2. Chọn cache key theo tài nguyên **và ngữ cảnh bảo mật** cần thiết; tránh cache cross-tenant.
3. Không coi dữ liệu có chữ ký từ trước là bằng chứng quyền còn hiệu lực vĩnh viễn.
4. Định nghĩa freshness, invalidation, revoke và deletion theo từng use case.
5. Với dữ liệu nhạy cảm, kiểm tra authorization tại đường đọc hoặc dùng capability được ràng buộc và còn hiệu lực theo chính sách.
6. Khi không có bằng chứng hợp lệ, trả deny/unavailable thay vì phiên bản gần nhất vô thời hạn.

**CQRS không bắt buộc** cho layered architecture. Nó phù hợp khi đường đọc và ghi có nhu cầu khác biệt đáng kể; đổi lại, cần làm rõ consistency và quyền trên các read model dẫn xuất.

## 27. Dependency lỗi: bảo toàn bất biến xuyên lớp

Một lớp có thể phụ thuộc vào IdP, policy engine, KMS hoặc database. Lỗi của chúng không được phép trở thành lý do bỏ qua kiểm soát.

| Dependency | Khi lỗi | Hành vi được cân nhắc |
| --- | --- | --- |
| IdP | Không cấp token mới hoặc không introspect được | Kiểm tra token offline có giới hạn nếu chính sách cho phép; không bỏ xác thực |
| Policy engine | Không đánh giá được quyền | Từ chối hành động nhạy cảm hoặc dùng policy replica được xác minh |
| KMS | Không giải mã được dữ liệu | DR đã phê duyệt hoặc dừng tính năng; không xuất master key |
| Primary DB | Không đọc/ghi được | Read-only trên replica đủ tin khi phù hợp, không ghi kết quả giả |
| Payment provider | Timeout sau request | Pending/unknown, đối soát có idempotency |
| Notification | Không gửi email được | Outbox/queue có retry nếu nghiệp vụ chính độc lập |
| Audit sink bắt buộc | Không ghi chứng cứ required | Dừng/sửa trạng thái theo hợp đồng, không ghi thành công giả |

### Tại sao không gom mọi exception thành một kiểu?

Một phản hồi DENY từ policy có nghĩa actor không có quyền. UNAVAILABLE nghĩa hệ thống chưa thể đánh giá. INVALID nghĩa kết quả không đáng tin. Nếu repository hoặc adapter biến cả ba thành một boolean false/true, ứng dụng có thể đưa ra quyết định sai.

Ở ứng dụng lớn, dùng kết quả có kiểu và mã lỗi miền nghiệp vụ rõ ràng để **không thể vô tình diễn giải “không có quyết định” thành “được phép”**.

### Circuit breaker không thay đổi chính sách

Khi circuit breaker mở, không gọi dependency đang lỗi; nhưng fallback phải được thiết kế trước. Circuit breaker ở policy service không phải feature flag để bỏ authorization. Ngưỡng retry, timeout và quá tải phải có quan sát và khả năng phục hồi mà không làm lộ dữ liệu.

## 28. Modular monolith, microservices và layered deployment

Kiến trúc phân lớp có thể áp dụng trong cả monolith và hệ thống phân tán:

| Kiểu tổ chức | Ưu điểm | Rủi ro hoặc đánh đổi |
| --- | --- | --- |
| **Layered monolith** | Transaction đơn giản hơn, ít trust hop mạng, triển khai đồng bộ | Dễ gọi chéo module, shared DB credential quá rộng |
| **Modular monolith** | Ranh giới module rõ, có thể kiểm thử dependency rules | Cần kỷ luật để không truy cập repository của module khác |
| **Layered microservice** | Độc lập triển khai, danh tính/quyền theo service | Thêm mạng, retry, distributed consistency, IAM và audit |
| **Ports-and-adapters / hexagonal** | Lõi nghiệp vụ ít phụ thuộc hạ tầng, dễ thay/test adapter | Tạo abstraction kém có thể làm mờ quyết định bảo mật |
| **Vertical slices** | Gom use case end-to-end, rõ ownership | Có nguy cơ trùng logic quyền nếu thiếu chính sách thống nhất |

**Không có lựa chọn tự động an toàn nhất.** Một monolith có quản lý quyền chặt và module boundary rõ có thể an toàn hơn mạng microservices nơi mọi service có quyền truy cập tất cả database. Ngược lại, service isolation có thể giảm blast radius nếu được thiết kế đúng.

### Quy tắc không phụ thuộc kiểu triển khai

- Domain invariants vẫn phải được bảo vệ.
- Authentication và authorization không phụ thuộc việc cùng process.
- Data ownership và access scope phải rõ.
- Bảo vệ cả synchronous và asynchronous entry points.
- Bí mật, khóa và DB role có phạm vi nhỏ nhất.
- Có thử nghiệm hợp đồng, ranh giới tin cậy và khả năng khôi phục.

## 29. Khi nào layered architecture là lựa chọn chưa tối ưu?

Phân lớp truyền thống thường phù hợp với nhiều ứng dụng nghiệp vụ, nhưng cũng có hạn chế:

- **Pass-through layers:** quá nhiều tầng chỉ chuyển lời gọi, làm tăng độ phức tạp mà không thêm chính sách.
- **Anemic domain:** mọi nghiệp vụ bị dồn vào controller/service, domain chỉ là data bag nên invariant khó tìm.
- **Shared database bypass:** nhiều service/module sửa cùng bảng, khó xác định chủ sở hữu và chính sách.
- **Distributed layers:** tách quá nhiều service theo presentation/business/data gây call chain dài, nhiều lỗi mạng và khó triển khai.
- **Over-centralization:** một dịch vụ policy synchronous duy nhất thành điểm lỗi toàn hệ thống nhưng không có kế hoạch fallback an toàn.
- **Tight coupling:** thay đổi schema buộc sửa mọi tầng và client cũ, dẫn đến áp lực bỏ qua kiểm tra.

### Cách cải tiến mà không phá định hướng bảo mật

1. Cắt module theo **bounded context hoặc nhóm use case** khi nghiệp vụ tăng phức tạp.
2. Đặt invariant gần domain/data owner, không để controller xử lý mọi điều kiện.
3. Dùng interface/port thực sự có ý nghĩa, không tạo trừu tượng chỉ để tăng số lớp.
4. Dùng contract tests và architecture tests để phát hiện dependency sai hướng.
5. Đảm bảo mỗi tầng có **ownership rõ**, tiêu chí bảo mật và đường dữ liệu quan sát được.
6. Đánh giá lại số lượng hop, độ trễ, data consistency và chi phí bảo vệ bí mật.

Quyết định tốt nhất không phải “càng nhiều lớp càng an toàn”, mà là **ranh giới có ý nghĩa và kiểm soát có thể chứng minh**.

## 30. Threat modeling với STRIDE theo đường dữ liệu xuyên lớp

Có thể sử dụng STRIDE làm checklist xem xét các loại đe dọa tại từng boundary:

| Đe dọa | Tình huống trong layered system | Kiểm soát cần xem |
| --- | --- | --- |
| **Spoofing** | Client giả mạo actor qua header nội bộ | Xác minh token, chặn header giả, service authentication |
| **Tampering** | Sửa tenantId/invoiceId/request body hoặc event | Validation, authorization, integrity check, transaction |
| **Repudiation** | Thay đổi quyền nhưng không có audit đáng tin | Audit với subject/action/result, tamper resistance |
| **Information disclosure** | DTO xuất PII, query cross-tenant, log plaintext | Field projection, access scope, data classification |
| **Denial of service** | Request quá lớn, SSRF, truy vấn không giới hạn | Rate/size limits, timeouts, query budgets, bulkhead |
| **Elevation of privilege** | Worker dùng superuser, endpoint bypass policy | Least privilege, enforcement tại use case và data boundary |

### Quy trình đánh giá

1. Chọn một tác vụ quan trọng, ví dụ export danh sách khách hàng.
2. Vẽ đường đi từ client qua entry point, use case, domain, repository, storage và các bên phụ thuộc.
3. Đánh dấu nơi actor, privilege, tenant, data classification và trust source thay đổi.
4. Xác định các threat scenario có thể tạo tác động cụ thể.
5. Gán **kiểm soát**, **điểm thực thi**, **người sở hữu**, **test** và **bằng chứng** cho mỗi threat.
6. Thử đường bypass: worker, search, CDN, export, direct DB, admin tool và backup.
7. Đánh giá ảnh hưởng khi một lớp/kiểm soát bị lỗi; các lớp còn lại có thực sự hạn chế thiệt hại không?

Sơ đồ threat model cần chỉ ra **dòng dữ liệu và quyết định**, không chỉ liệt kê tên microservice. Một lời khẳng định “đã có WAF” không giải thích được BOLA, IDOR hoặc cross-tenant query ở tầng dữ liệu.

## 31. Architecture Decision Record (ADR) cho kiểm soát xuyên lớp

Thiết kế an toàn thường chứa sự đánh đổi: kiểm quyền tập trung hay phân tán, đặt RLS hay không, cho phép cache policy bao lâu, phân lớp trong monolith hay chia service. Những lựa chọn quan trọng nên có ADR.

### Mẫu ADR rút gọn

~~~text
ADR: SEC-LAYER-017 (minh họa)
Chủ đề: Authorization cho API đọc hóa đơn đa tenant

Context:
  - Browser gửi invoice_id; nhiều tenant chia sẻ cùng database.
  - Ngoài HTTP còn có export worker và search index.

Decision:
  - Use case phải đánh giá actor/action/resource/tenant.
  - Repository query trong phạm vi tenant và role DB giới hạn.
  - DTO chỉ trả field được phép; audit đọc hóa đơn nhạy cảm.
  - Policy unavailable => không phục vụ dữ liệu nhạy cảm.

Rejected alternatives:
  - Chỉ ẩn nút trên giao diện.
  - Chỉ kiểm tra token đã đăng nhập.
  - Tự tin vào UUID khó đoán để bảo vệ hóa đơn.

Risks and mitigations:
  - TOCTOU: recheck hoặc version/transaction theo tác vụ.
  - Search/cache: kiểm tra quyền trước khi trả snippet/attachment.
  - DB owner bypass: tách application role, kiểm thử RLS.

Evidence:
  - Cross-tenant security tests và contract tests.
  - Review IAM, DB grants, audit và failed-policy scenario.

Owner / review trigger:
  - Nhóm Billing + Security.
  - Xem lại khi có mới tenant model, API hoặc dữ liệu nhạy cảm.
~~~

ADR không thay thế test. Nó giúp người review thấy **rationale, điều kiện và rủi ro còn lại**, nhất là khi hệ thống tiến hóa và các tác vụ có thể được thêm bởi nhóm khác.

## 32. Kiểm thử phân lớp: từ unit test đến khả năng chống bypass

Một hệ thống có test CRUD đầy đủ vẫn có thể mắc BOLA. Test cần phản ánh **bất biến và điểm thực thi**:

### Unit test

- Domain không chuyển trạng thái sai dù controller không gọi.
- Application use case từ chối khi policy DENY/UNAVAILABLE.
- DTO không lộ field bị cấm, kể cả khi ORM có field mới.
- Adapter phân biệt lỗi timeout với kết quả đã xác minh.
- Validator không coi chuỗi không hợp lệ là tài nguyên hợp lệ.

### Integration test

- Repository chỉ đọc dữ liệu tenant đã được xác minh.
- Transaction không ghi một phần khi domain validation thất bại.
- RLS/grants hoạt động dưới DB role thực tế của ứng dụng, không phải superuser test.
- Token issuer/audience/expiry sai bị từ chối; service identity không thể giả actor.
- Query tham số hóa chống input độc hại.
- Cache và search không đưa dữ liệu riêng của tenant A cho tenant B.

### End-to-end / security tests

- Actor A yêu cầu hóa đơn/attachment của tenant B qua mọi đường (GET, export, search, download).
- Client thay role/tenant header hoặc gửi JWT sai chữ ký.
- Policy engine timeout và adapter trả dữ liệu stale.
- Message consumer nhận event trùng, giả nguồn hoặc sai thứ tự.
- Đồng thời thay quyền trong khi đang tạo giao dịch.
- Restore snapshot và replay không làm dữ liệu đã xóa xuất hiện lại.
- Upload file nguy hiểm không được publish khi scanner chưa cho phép.
- Staff/support endpoint không có đường bypass audit.

### Ví dụ test hành vi (pseudocode)

~~~typescript
describe("ViewInvoiceUseCase authorization", () => {
  it("does not expose another tenant's invoice", async () => {
    const actor = testPrincipalForTenant("tenant-A");
    const useCase = useCaseWithInvoiceOwnedBy("tenant-B");

    await expect(
      useCase.execute(actor, "invoice-B")
    ).rejects.toThrow(SafeNotFoundError);

    expect(authorizedViewRepositorySpy).not.toHaveBeenCalled();
  });

  it("fails securely when policy is unavailable", async () => {
    const actor = testPrincipalForTenant("tenant-A");
    const useCase = useCaseWithUnavailablePolicy("tenant-A");

    await expect(
      useCase.execute(actor, "invoice-A")
    ).rejects.toThrow(DependencyUnavailableError);
  });
});
~~~

Các hàm test helper là pseudocode. Trong test thực, cần chạy với quyền, middleware, DB role và routes của triển khai thật; unit test với mock không chứng minh đường truy cập trực tiếp vào DB đã bị chặn.

## 33. Static architecture checks và CI/CD gates

Các quy tắc phân lớp có thể bị phá dần bởi những thay đổi nhỏ: controller import ORM model, domain gọi HTTP, repository dùng quyền admin, worker ghi trực tiếp vào bảng của module khác.

**Architecture fitness functions** giúp phát hiện drift, ví dụ:

- Domain package không phụ thuộc package HTTP/controller/ORM/vendor SDK.
- Presentation không import database connection hoặc migration credentials.
- Chỉ adapter được import driver database cụ thể.
- Không có hard-coded secret, private key hay debug bypass.
- Use case nhạy cảm phải có kiểm tra policy được thực thi qua contract test.
- Các endpoint xuất dữ liệu mới phải có threat model và data classification.
- DB role production không có DDL hoặc quyền bypass policy không cần thiết.
- Thay đổi schema và event có compatibility tests cho phiên bản sống cùng lúc.

### Pipeline tham khảo

~~~mermaid
flowchart TD
    Commit["Commit + code review"] --> Arch["Architecture dependency rules"]
    Arch --> Unit["Unit + domain invariant tests"]
    Unit --> Contract["API/adapter contract tests"]
    Contract --> Security["Security integration tests"]
    Security --> IAM["IAM + DB grant / policy review"]
    IAM --> Deploy["Canary / staged rollout"]
    Deploy --> Monitor["Security canary + telemetry"]
    Monitor --> Decision{"Invariants và SLO đạt?"}
    Decision -->|"Có"| Promote["Promote rollout"]
    Decision -->|"Không"| Stop["Stop / rollback theo runbook"]
~~~

Pipeline chỉ tốt khi test thực sự phủ điểm thực thi và dữ liệu kiểm thử có những trường hợp sai. Một check tìm chuỗi “authorize” trong source code không đủ chứng minh quyền được kiểm tra đúng. Cần kết hợp review thủ công, test theo behavior và evidence của runtime.

## 34. Anti-patterns và cách nhận diện trong code review

| Anti-pattern | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Controller gọi ORM trực tiếp bằng client ID | Bỏ qua use case, dễ BOLA | Xử lý qua use case có policy và scoped repository |
| Chỉ kiểm tra logged-in | Không kiểm tra quyền trên resource | Actor/action/resource/context tại enforcement point |
| Một tài khoản DB superuser cho mọi service | Compromise một process → toàn bộ dữ liệu | Role/grant theo chức năng và tách migration |
| Trust header user/tenant từ client | Giả mạo danh tính, cross-tenant | Xác minh upstream và chặn spoofed headers |
| Domain chứa HTTP và SDK cloud | Khó kiểm thử invariant, phụ thuộc công nghệ | Ports-and-adapters, domain độc lập |
| Serializer trả toàn bộ ORM entity | Lộ PII khi thêm field | Allowlisted response DTO và regression test |
| Policy lỗi → return true | Dependency outage thành privilege escalation | DENY/UNAVAILABLE, fail secure |
| Read replica/cache thay nguồn quyền hiện hành | Trả dữ liệu đã bị thu hồi | Version/freshness/revocation checks |
| Message consumer tin mọi event | Event giả hoặc replay gây tác động | Provenance, scope, idempotency |
| API trả 200 khi transaction unknown | Báo thành công giả, duplicate | State machine, idempotent reconciliation |
| Chung một lớp “SecurityUtils” là đủ | Các đường bypass không qua utility | Policy enforcement theo use case + data boundary |
| Nhân đôi policy rải rác | Quy tắc không đồng nhất, drift | Policy contract có owner và test xuyên lớp |
| Kết nối nội bộ không mã hóa vì “tin cậy” | Nghe lén hoặc giả mạo peer | Verified service identity, TLS/mTLS khi phù hợp |
| RLS cấu hình nhưng app dùng role BYPASSRLS | Lớp phòng vệ không thực thi | Test với application role thật |
| WAF được coi là giải pháp cho IDOR | Lộ dữ liệu vẫn xảy ra qua request hợp lệ | Object-level authorization |
| Backdoor support đọc mọi dữ liệu không audit | Insider risk và thiếu truy vết | Privileged workflow/JIT/approval/audit |
| Snapshot backup không có chính sách restore | Dữ liệu đã xóa xuất hiện lại | Restore gating và reconciliation |
| Chia service theo lớp vật lý máy móc | Nhiều hop, khó theo dõi và quản lý quyền | Cân nhắc bounded context và khả năng quan sát |

### Câu hỏi phản biện nhanh

Hãy chọn một tài nguyên nhạy cảm rồi tự hỏi:

1. Nếu bỏ qua UI, ai còn chặn actor?
2. Nếu gọi repository từ worker, chính sách có còn áp dụng?
3. Nếu thay invoiceId bằng ID của tenant khác, kết quả thế nào?
4. Nếu policy engine trả lỗi, có đường nào trả dữ liệu không?
5. Nếu thêm một field PII vào entity, nó có tự xuất hiện ở JSON không?
6. Nếu DB credential bị lộ, phạm vi dữ liệu bị truy cập là bao nhiêu?
7. Nếu cache/backup chứa dữ liệu cũ, quy trình thu hồi hoặc xóa có còn đúng?

Nếu không thể trả lời bằng **đường gọi thực tế, chính sách và bằng chứng kiểm thử**, thiết kế vẫn còn khoảng trống.

## 35. Tình huống A — Hệ thống thương mại điện tử có nhiều điểm vào

**Bối cảnh:** Một API quản lý đơn hàng có REST cho khách, worker xử lý sự kiện thanh toán, job cuối tháng xuất báo cáo và công cụ support. Controller REST kiểm tra quyền tốt, nhưng export worker dùng tài khoản DB được phép SELECT tất cả orders.

**Rủi ro:** bộ lọc tenant chỉ tồn tại tại HTTP; worker hoặc support có thể làm lộ toàn bộ đơn hàng. Nếu một job nhận tham số từ event không đáng tin, nó còn có thể xuất dữ liệu của tenant khác.

**Thiết kế:**

1. Xác định các use case riêng: ViewMyOrder, ExportTenantOrders, ViewForSupport.
2. Mỗi use case có actor và service identity riêng, điều kiện policy khác nhau.
3. Repository tạo query có scope; DB role cho worker/export được giới hạn theo nhu cầu.
4. Export có giới hạn khối lượng, trường được phép và audit.
5. Support cần JIT access, căn cứ và ghi chứng cứ; không cấp quyền thông thường cho toàn dữ liệu.
6. Kiểm thử cả REST, job, worker và support CLI với dữ liệu của hai tenant.

**Kết luận:** phân lớp chỉ có tác dụng khi tất cả đường đến dữ liệu đều chịu **cùng nguyên tắc bảo mật**, không nhất thiết cùng implementation.

## 36. Tình huống B — Dịch vụ có mã hóa dữ liệu và KMS

**Bối cảnh:** Một ứng dụng y tế giả định lưu hồ sơ đã mã hóa; API gọi KMS để giải mã. Đội phát triển muốn lưu master key dự phòng trong config của application để không gián đoạn khi KMS lỗi.

**Rủi ro:** ứng dụng từ chỗ có quyền gọi một thao tác giải mã có kiểm soát trở thành nơi giữ vật liệu khóa dài hạn. Khi process hoặc config bị lộ, phạm vi ảnh hưởng lớn hơn. Điều này làm hỏng ranh giới tin cậy của crypto layer.

**Thiết kế:**

- Domain chỉ biết hợp đồng truy cập dữ liệu và điều kiện cho phép, không nhận master key.
- Application xác minh actor có quyền xem trường dữ liệu đó.
- Crypto adapter gọi KMS/HSM đúng identity, key ID, context, tenant và audit.
- Nếu KMS lỗi, dùng đường DR đã được phê duyệt hoặc trả unavailable; không bỏ mã hóa.
- Đánh giá khả năng dữ liệu ở cache/snapshot có giữ plaintext trái mục đích không.
- Chạy thử credential rotation, key disable, phục hồi và mất KMS bằng dữ liệu giả lập.

**Kết luận:** tách lớp không chỉ tạo interface encrypt/decrypt, mà giữ bí mật ở miền bảo vệ có khả năng chứng minh.

## 37. Bài tập: đánh giá lại kiến trúc của một SaaS đa tenant

### Đề bài

Một ứng dụng SaaS lưu hợp đồng với kiến trúc:

~~~text
React UI
   |
API Gateway -> ContractController
                  |
             ContractService
                  |
            SharedRepository ---> Database
                  |
            SearchAdapter ---> Search index

ExportWorker ----------------> Database
SupportAdmin ----------------> Database
~~~

Các hành vi hiện tại:

- UI ẩn nút “Tải hợp đồng” khi role là Viewer.
- ContractController chỉ kiểm tra access token hợp lệ.
- ContractService gọi repository theo contract_id, không truyền actor hoặc tenant.
- SharedRepository dùng credential có quyền SELECT tất cả hợp đồng.
- Search index lưu toàn bộ nội dung và trả snippet theo contract_id.
- ExportWorker nhận event chứa tenant_id và xuất dữ liệu mà không xác thực nguồn event.
- SupportAdmin đọc mọi hợp đồng, không cần approval hoặc audit.
- Khi policy service timeout, ContractService mặc định PERMIT để tránh gián đoạn.

### Yêu cầu

1. Vẽ lại các ranh giới tin cậy và ba đường bypass quan trọng nhất.
2. Đề xuất trách nhiệm cho từng lớp presentation, application, domain, persistence và adapter.
3. Xác định ít nhất tám kiểm soát cần thêm, có vị trí thực thi và phương pháp kiểm thử.
4. Đề xuất một cơ chế vận hành khi policy service bị lỗi mà không rò hợp đồng.
5. Trình bày cách rollout thay đổi tránh phá client cũ và tránh vô tình mở quyền.

### Gợi ý lời giải

**Threat model:** actor A có thể thay contract_id để đọc hợp đồng của tenant B; search có thể trả snippet trái quyền; export worker có thể bị lừa bởi event có tenant_id giả; support có quyền vượt mức không được kiểm toán; policy outage kích hoạt bypass.

**Bố trí kiểm soát:**

| Vấn đề | Kiểm soát | Điểm thực thi | Phép thử |
| --- | --- | --- | --- |
| UI ẩn nút là kiểm soát duy nhất | Authorization theo resource | Contract use case | Viewer gọi API trực tiếp |
| Chỉ xác thực token | Kiểm tra actor/action/contract/tenant | Application + PDP | Cross-tenant read |
| Service không có actor context | Truyền principal đã xác minh | Controller → use case | Header/token spoofing |
| Repository đọc toàn bộ | Scoped queries + DB grants/RLS | Repository + DB | Thử quyền DB app thực tế |
| Search index trả snippet thô | Authz trước khi trả nội dung | Search use case/adapter | ID khác tenant, revoked contract |
| Worker tin tenant trong event | Producer identity, scope và policy | Message consumer/use case | Event giả, replay, duplicate |
| Support có quyền vô hạn | JIT, phê duyệt, audit và giảm trường | Support use case/IAM | Phân quyền support |
| Policy timeout → permit | Fail secure / trusted policy replica | Application policy adapter | Fault injection timeout |
| DB credential quá rộng | Service account riêng và grants tối thiểu | IAM/DB | Compromised app account test |
| Trường nhạy cảm trả tự động | DTO projection theo use case | Application/presentation | Regression khi thêm PII field |

**Kế hoạch chuyển đổi:** thêm policy enforcement vào use case, kiểm tra dữ liệu theo tenant, tách DB role, bổ sung trường context và test; bật theo môi trường/canary có giới hạn; trước khi thay đổi contract API, kiểm kê client cũ và yêu cầu tương thích. Một chế độ quan sát (shadow evaluation) có thể giúp đo chênh lệch quyết định, nhưng **không được dùng shadow ALLOW để cấp quyền vượt policy thật**.

**Điều kiện hoàn tất:** không còn đường xuất hợp đồng ngoài scope, access token bị giả hoặc sai tenant không được chấp nhận, policy outage không trả dữ liệu nhạy cảm, worker và support được kiểm tra riêng, audit đủ chứng minh.

### Câu hỏi mở rộng

Hệ thống quyết định dùng microservices để “tăng bảo mật”. Liệu việc tách ContractService và SearchService thành hai process tự động giải quyết rò snippet không? **Không**. Nếu SearchService vẫn tin contract_id không kèm actor/tenant hoặc dùng token quyền rộng, lỗi vẫn tồn tại; chỉ đổi vị trí của nó trong sơ đồ triển khai.

## 38. Checklist review kiến trúc phân lớp an toàn

Sử dụng bảng kiểm sau trước khi triển khai tính năng hoặc review kiến trúc hiện tại:

- [ ] Xác định rõ mục tiêu nghiệp vụ, tài sản và mức độ nhạy cảm của dữ liệu.
- [ ] Sơ đồ thể hiện presentation, use case, domain, persistence, adapters và mọi đường vào.
- [ ] Phân biệt logical layer, physical tier, security control và trust boundary.
- [ ] Mọi boundary đều xác định principal, action, resource, tenant, provenance và hành vi khi lỗi.
- [ ] Không có endpoint, message consumer, CLI, export hoặc support tool bỏ qua authorization.
- [ ] Authentication xác minh issuer/audience/expiry/signature và ngữ cảnh theo cơ chế được chọn.
- [ ] Authorization theo actor/action/resource/context, không chỉ theo trạng thái login.
- [ ] Không tin tenant_id, role hoặc subject_id từ client mà chưa xác thực.
- [ ] Domain bất biến vẫn được bảo vệ khi controller hoặc UI bị bỏ qua.
- [ ] Repository giới hạn truy vấn và dùng DB grants tối thiểu; RLS có test role thật nếu sử dụng.
- [ ] Có cơ chế chống SQL injection, XSS theo ngữ cảnh, SSRF và parser abuse tại ranh giới phù hợp.
- [ ] Response DTO không tự lộ field khi entity/model thay đổi.
- [ ] Cache, search, analytics và object storage không trở thành đường xuất dữ liệu trái quyền.
- [ ] Các adapter xác minh peer, integrity, freshness, schema và scope của kết quả.
- [ ] KMS/secret manager giữ vật liệu khóa ở miền bảo vệ đúng, không đưa plaintext key vào ứng dụng.
- [ ] Timeout, retry, circuit breaker và fallback không biến lỗi thành quyền truy cập.
- [ ] Transaction, idempotency và TOCTOU được đánh giá theo tác động nghiệp vụ.
- [ ] Event consumer xác minh nguồn, tenant, version và xử lý duplicate/replay.
- [ ] File upload được cách ly/quét và download có quyền, phạm vi, thời hạn phù hợp.
- [ ] Logging, tracing và audit đủ điều tra mà không lưu token, secret hoặc PII dư thừa.
- [ ] Migration, backup, DR và đường support có quyền tách biệt, phê duyệt và audit.
- [ ] Đã kiểm tra cross-tenant, IDOR, quyền field-level, policy outage và cache staleness.
- [ ] Architecture tests kiểm soát dependency direction và các imports có nguy cơ bypass.
- [ ] Có stop conditions, security canaries và quy trình rollback/roll-forward được diễn tập.
- [ ] Lớp bổ sung tạo giá trị bảo mật hoặc bảo trì cụ thể, không chỉ thêm độ phức tạp.

## 39. Kết luận

**Layered architecture** là phương pháp tổ chức trách nhiệm và kiểm soát trong một hệ thống, nhưng không tự bảo đảm bảo mật chỉ nhờ số lượng lớp. Giá trị an toàn xuất hiện khi mỗi lớp có hợp đồng rõ, các **ranh giới tin cậy** được chỉ ra, hành động nhạy cảm đi qua điểm thực thi quyền không thể bỏ qua, và kho dữ liệu, adapter, worker, cache hay công cụ vận hành đều tuân theo cùng các bất biến.

Thiết kế phân lớp tốt thực hiện **least privilege** ở cả mã và hạ tầng, **secure by default** (mặc định an toàn) khi không có quyết định hợp lệ, **defense in depth** bằng những kiểm soát bổ sung có mục tiêu, và **fail secure** khi dependency lỗi. Quan trọng hơn, nó có khả năng **kiểm chứng bằng test và audit** rằng người dùng không thể vượt quyền qua các đường ít được chú ý.

Hãy đánh giá sơ đồ kiến trúc bằng ba câu hỏi: **Ai có quyền làm điều gì với tài nguyên nào? Điều gì ngăn caller bỏ qua một lớp? Nếu một lớp hoặc dependency thất bại, những bất biến bảo mật nào vẫn được bảo vệ?** Trả lời được bằng điểm thực thi, bằng chứng kiểm thử và runbook cụ thể mới là dấu hiệu của một kiến trúc phân lớp an toàn, có thể phát triển và vận hành lâu dài.
