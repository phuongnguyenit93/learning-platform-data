# Fallback policy — Chính sách dự phòng an toàn khi không thể quyết định quyền như bình thường

## Mục tiêu học tập

Trong mô-đun **SECURITY_AUTHORIZATION_FUNDAMENTALS**, quyết định phân quyền phải dựa trên **principal, action, resource và context**. Chương **Fail-safe** tập trung vào cách giữ hệ thống an toàn khi dữ liệu, dịch vụ hoặc quy trình xác định quyền gặp sự cố. Bài **Fallback policy** giải thích chính sách nào được áp dụng khi đường đánh giá quyền thông thường không thể đưa ra kết quả đáng tin cậy, và vì sao duy trì hoạt động không đồng nghĩa với tự động cấp quyền.

Sau bài học, bạn có thể:

1. Phân biệt **fallback policy**, **deny by default**, **fail closed**, **rule mặc định**, **cơ chế dự phòng kỹ thuật** và **break-glass**.
2. Phân loại sự cố PDP/PIP, thiếu chính sách, lỗi định danh, lỗi kết nối và dữ liệu quyền cũ để chọn cách phản ứng thích hợp.
3. Thiết kế fallback theo **action**, **resource**, **tenant**, **mức nhạy cảm** và **thời hạn hiệu lực**, giữ nguyên ranh giới RBAC, ABAC và quyền cấp đối tượng.
4. Triển khai đường thực thi fallback ở server mà không biến timeout, lỗi policy hoặc dữ liệu không xác minh thành quyền **ALLOW** mặc định.
5. Đo lường, kiểm toán, thử nghiệm chế độ dự phòng và có kế hoạch khôi phục đường phân quyền chính mà không làm lộ dữ liệu hoặc mở rộng đặc quyền.

## 1. Fallback policy là gì?

**Fallback policy** là quy tắc hoặc tập quy tắc **được thiết kế trước**, xác định hệ thống sẽ xử lý yêu cầu phân quyền ra sao khi đường quyết định chính không khả dụng hoặc không thể cung cấp kết quả đáng tin. Nó có thể quyết định **từ chối**, **tạm ngừng chức năng**, **chuyển sang bộ đánh giá dự phòng đủ tin cậy**, hoặc **tiếp tục một tập chức năng rất hẹp đã được phê duyệt rõ**.

Ví dụ: Một hệ thống có API tài liệu, dùng dịch vụ **authorization-service** làm PDP để xét quyền. Khi PDP mất kết nối, ứng dụng có thể:

- Từ chối mọi thao tác cần quyền động, ví dụ sửa/xóa tài liệu riêng tư.
- Tiếp tục phục vụ một số bài viết **đã xác nhận công khai** qua chính sách công khai cục bộ, miễn là metadata và cấu hình cục bộ vẫn đáng tin, đủ mới và không cần quyết định quyền động.
- Dùng một **bộ PDP cục bộ** có chính sách đã được kiểm chứng, nếu kiến trúc có cơ chế phân phối policy và dữ liệu quyền bảo đảm những điều kiện an toàn cần thiết.

Điểm cốt lõi: **không có đường đánh giá chính không đồng nghĩa với có quyền truy cập**. Một fallback cho phép phải là **một con đường ra quyết định đáng tin cậy khác**, với phạm vi và ràng buộc đã được xác định trước, chứ không phải giá trị boolean mặc định là true.

~~~text
request (principal, action, resource, context)
          |
          v
     Đường policy chính
          |
    +-----+---------------------+
    |                           |
 Có kết quả đáng tin       Không thể đánh giá
    |                           |
 Thực thi đúng kết quả      Fallback policy được phê duyệt
                               |
                    +----------+-----------+
                    |                      |
             Đủ bằng chứng ALLOW       Không đủ điều kiện
             theo rule dự phòng        -> DENY / unavailable
                    |
             Chỉ thực thi đúng phạm vi
~~~

Fallback policy không chỉ là thiết lập timeout hoặc chọn một server dự phòng. Cấu hình kỹ thuật có thể quyết định nơi gọi PDP; **policy** quyết định hành động nào được phép trong tình trạng đó.

## 2. Phân biệt những khái niệm dễ nhầm

| Khái niệm | Câu hỏi được trả lời | Điểm cần nhớ |
| --- | --- | --- |
| **Default decision** | Khi không có rule cho phép, kết quả là gì? | Với tài nguyên cần bảo vệ, không có ALLOW hợp lệ thì **DENY** |
| **Fail closed** | Khi đánh giá lỗi hoặc thiếu bằng chứng tin cậy, thực thi gì? | Không thực hiện hành động cần quyền khi không xác định được quyền hợp lệ |
| **Fallback policy** | Khi đường phân quyền chính không khả dụng, hệ thống theo quy tắc dự phòng nào? | Có thể từ chối, chuyển PDP dự phòng hoặc cấp quyền rất hẹp theo chính sách riêng đã thẩm định |
| **Fail open** | Khi cơ chế bảo vệ lỗi, hệ thống có tự cho phép không? | Rất nguy hiểm cho API riêng tư; không được lấy lỗi làm ALLOW mặc định |
| **Circuit breaker** | Khi dependency lỗi, có tiếp tục gọi nó không? | Chỉ là cơ chế kỹ thuật chống quá tải, không quyết định người dùng có quyền |
| **Cached decision** | Có tái sử dụng kết quả trước đây không? | Chỉ khi còn hiệu lực với đúng input, policy version và yêu cầu về độ mới |
| **Break-glass** | Ai được dùng đặc quyền khẩn cấp trong điều kiện nào? | Là một quy trình cấp quyền ngoại lệ có kiểm soát, không phải mặc định mở toàn hệ thống |

**Ví dụ phân biệt:** Khi không có rule cho thao tác xóa, đây là trường hợp **default DENY**, không phải một lý do kích hoạt fallback để tìm cách cho xóa. Khi PDP đã trả **DENY**, PEP phải thực thi từ chối; không thể gọi một fallback permissive khác để “thử lại cho đến khi ALLOW”.

Một fallback có thể chỉ trả **DENY**. Điều đó vẫn hữu ích: nó quy định rõ hệ thống phải an toàn trong sự cố và cách phản hồi cho người dùng.

## 3. Fallback áp dụng trong những tình huống nào?

Không nên gom mọi lỗi thành một trạng thái **PDP unavailable**. Cách phân loại quyết định trực tiếp đến khả năng kích hoạt fallback.

| Tình huống | Bản chất | Hướng xử lý an toàn |
| --- | --- | --- |
| PDP trả **PERMIT** hợp lệ | Có quyết định chính | Thực thi trong phạm vi đã xét, áp dụng obligation |
| PDP trả **DENY** | Từ chối rõ ràng | Chặn; **không** chuyển sang fallback cho phép |
| PDP trả **NOT_APPLICABLE** | Không có rule áp dụng | **Deny by default**, trừ khi đây là một phần của thuật toán kết hợp policy đã định nghĩa |
| PDP trả **INDETERMINATE** | Rule không đánh giá được hoặc dữ liệu không đủ | **Fail closed**; không dùng fallback permissive tùy ý |
| PDP timeout/mất kết nối có thể xác định | Đường quyết định chính không sẵn sàng | Xem xét đường dự phòng **đã được phê duyệt**, nếu đủ điều kiện; nếu không thì chặn |
| Kết nối tới PDP có chứng chỉ/định danh sai | Không xác minh được nguồn kết quả | Chặn, báo sự cố; không tin bên thay thế không được xác thực |
| Principal chưa xác thực hoặc token không hợp lệ | Không có danh tính đáng tin khi action đòi xác thực | Từ chối; không xem lỗi token là tín hiệu mở chế độ anonymous |
| Không xác định được tenant thật của resource | Thiếu bằng chứng về ranh giới dữ liệu | Từ chối với tài nguyên cần bảo vệ |
| Policy snapshot dự phòng hết hạn hoặc không toàn vẹn | Nguồn quyền dự phòng không còn tin cậy | Từ chối; không kéo dài vô hạn chỉ vì hệ thống đang lỗi |
| Chỉ dữ liệu metadata cho bài viết công khai còn tin cậy | Có thể dùng rule public riêng đã phê duyệt | Chỉ cho đúng action công khai đã định nghĩa, không mở quyền trên dữ liệu riêng |

**Lưu ý:** Nếu phản hồi PDP sai schema, sai request binding hoặc có dấu hiệu bị giả mạo, đây có thể là sự cố an ninh chứ không đơn thuần là outage. Thiết kế bảo thủ sẽ **từ chối ngay**, ghi cảnh báo và không chuyển sang fallback mở quyền.

## 4. Những nguyên tắc an toàn không được phá vỡ

Một fallback policy cần giữ nguyên ý nghĩa của quyết định quyền:

1. **Deny by default:** Không có đường quyết định nào trả **PERMIT hợp lệ** thì không thực hiện action được bảo vệ.
2. **Least privilege:** Fallback không cấp hành động rộng hơn, tenant rộng hơn hoặc tập resource lớn hơn quy định đã được phê duyệt.
3. **Dữ liệu đáng tin:** Principal, tenant, resource owner, classification, trạng thái public và grant phải được xác minh tại nguồn đủ thẩm quyền; không tin body/header do client tự khai.
4. **Đúng action:** Quyền đọc không biến thành quyền sửa, xóa, chia sẻ, xuất dữ liệu hay thay đổi policy.
5. **Đúng tenant và object:** Quyết định đã cấp cho tenant A không hợp lệ ở tenant B; quyền trên resource X không mặc nhiên áp dụng cho Y.
6. **Tính mới và thu hồi:** Chỉ sử dụng snapshot/quyết định cache trong giới hạn thời gian và cơ chế thu hồi đã định. Nếu không thể kiểm chứng điều kiện an toàn bắt buộc, phải từ chối.
7. **Không thay thế explicit DENY:** Một quyết định từ chối của đường chính không được bị fallback ghi đè bằng PERMIT.
8. **Audit và khả năng quan sát:** Bản ghi phải phân biệt quyết định chính, quyết định fallback, nguyên nhân kích hoạt và kết quả thực thi.

Trong một số ứng dụng, lựa chọn **tạm ngừng thao tác** sẽ làm giảm tính sẵn sàng. Đây là đánh đổi cần được thiết kế và công bố trước, thay vì chấp nhận cấp quyền trái phép để tránh thông báo lỗi.

## 5. Các mô hình fallback phổ biến

### 5.1. Fallback deny-all cho các thao tác nhạy cảm

Mặc định an toàn khi không có PDP là **chặn** những action cần quyền cá nhân hoặc quyền động.

Ví dụ: **document.update**, **document.delete**, **invoice.export**, **tenant.admin**, **policy.publish**, **secret.read** không được tự động mở quyền khi PDP lỗi.

~~~text
Nếu PDP không khả dụng
AND action thuộc tập cần quyết định quyền động
THEN từ chối thực thi và trả lỗi phù hợp
~~~

Đây thường là lựa chọn phù hợp khi không thể đảm bảo dữ liệu membership, owner, ACL, legal hold, token revocation hoặc policy vẫn còn mới.

### 5.2. Chuyển sang PDP dự phòng đáng tin cậy

Nếu có nhiều instance PDP cùng tin cậy và cập nhật chính sách, PEP có thể gọi instance dự phòng. Điều kiện là phải xác thực danh tính và tính toàn vẹn của nơi trả kết quả; version policy, dữ liệu tenant và khả năng đồng bộ quyết định phải đáp ứng hợp đồng.

~~~mermaid
flowchart TD
    E["PEP nhận yêu cầu"] --> A["PDP chính"]
    A -->|"PERMIT hoặc DENY hợp lệ"| ENF["PEP thực thi quyết định"]
    A -->|"Không thể kết nối"| B["PDP dự phòng đã xác thực"]
    B -->|"Kết quả hợp lệ, policy/data đủ mới"| ENF
    B -->|"Lỗi, thiếu dữ liệu, version không phù hợp"| NO["DENY / unavailable"]
~~~

Chuyển endpoint khác là **failover**, không tự động chứng minh kết quả đúng. Một bản PDP dự phòng còn chạy nhưng sử dụng policy đã bị thu hồi có thể tạo quyết định sai.

### 5.3. PDP cục bộ với policy snapshot được kiểm soát

PEP có thể chạy policy engine bên trong process hoặc sidecar, với policy bundle được phân phối trước. Cần giới hạn:

- **Nguồn và tính toàn vẹn:** policy bundle chỉ được phát hành bởi nguồn tin cậy, có version và xác minh integrity/signature khi cần.
- **Thời hạn:** snapshot có thời gian hiệu lực tối đa; hết hạn phải bị từ chối hoặc chạy quy trình dự phòng khác đã duyệt.
- **Dữ liệu PIP:** các thuộc tính, group, membership hoặc ACL mà policy cần phải có nguồn và độ mới tương ứng. Policy đúng nhưng dữ liệu cũ vẫn gây cấp quyền sai.
- **Phạm vi:** action/resource nào được đánh giá offline; không đánh đồng khả năng đọc file policy với việc đủ dữ liệu xét quyền động.
- **Rollback:** quy trình loại bỏ snapshot bị lỗi hoặc đã bị thu hồi.

Một policy engine cục bộ **không bỏ qua nguyên tắc fail closed**. Nó chỉ thay đổi vị trí đánh giá và giúp tăng sẵn sàng nếu vẫn giữ đầy đủ ràng buộc an toàn.

### 5.4. Chế độ công khai/hạn chế tính năng có chủ đích

Một website có thể tiếp tục phục vụ bài viết đã được xuất bản công khai từ metadata cục bộ đáng tin, trong khi các API sửa/xóa/đọc riêng tư bị khóa. Đây là ví dụ về **degraded mode**: chức năng còn hoạt động được giới hạn bởi rule rõ ràng.

~~~text
PERMIT chỉ khi:
  action == article.read
  AND article.visibility == public
  AND article.publicationStatus == published
  AND article.exposureHold == false
  AND nguồn metadata và local policy vẫn đáng tin và đủ mới
  AND projection trả về chỉ gồm những trường công khai
~~~

Không nên áp dụng mô hình này cho resource riêng tư chỉ vì client gắn nhãn **public**. Bất kỳ thay đổi nào từ public thành private phải được phản ánh theo độ mới yêu cầu; nếu không đảm bảo được, fallback phải chặn.

### 5.5. Xếp hàng thay vì thực thi

Với thao tác ghi có giá trị nghiệp vụ nhưng cần phân quyền động, có thể **tiếp nhận yêu cầu như một ý định cần xử lý sau**, thay vì thực thi khi PDP lỗi. Tuy nhiên:

- Việc **tiếp nhận job** không có nghĩa action cuối đã được cấp quyền.
- Job phải lưu actor, principal được xác thực, action, resource, tenant, request ID và context cần thiết, không tự mở rộng scope.
- Khi chạy lại, worker phải kiểm tra quyền và trạng thái hiện hành theo chính sách, hoặc sử dụng một bằng chứng ủy quyền hợp lệ đã được thiết kế riêng.
- Client phải nhận thông báo rõ **đã nhận yêu cầu** khác với **đã thực hiện thành công**.

Nếu job queue cũng cần bảo vệ tài nguyên hoặc làm lộ dữ liệu, bước nhận job vẫn phải có kiểm soát an toàn phù hợp.

## 6. Ví dụ thiết kế fallback matrix theo rủi ro

Giả sử hệ thống SaaS có tenant **alpha** và **beta**, một API tài liệu riêng tư và một API tin tức công khai.

| Action | Resource | Điều kiện khi PDP chính lỗi | Quyết định fallback |
| --- | --- | --- | --- |
| **article.read** | Bài viết public, published | Metadata tin cậy và policy cục bộ hợp lệ, trả public projection | Có thể **PERMIT** theo rule dự phòng tường minh |
| **article.update** | Bài viết bất kỳ | Cần ACL/role động | **DENY** |
| **document.read** | Tài liệu riêng của tenant | Không xác minh được owner, membership, ACL hiện hành | **DENY** |
| **document.update** | Tài liệu riêng | Có thay đổi dữ liệu và ràng buộc object-level | **DENY** |
| **document.delete** | Tài liệu riêng | Hậu quả khó đảo ngược, có thể có legal hold | **DENY** |
| **invoice.export** | Dữ liệu tài chính | Không thể xác nhận membership/scope và trạng thái hiện hành | **DENY** |
| **tenant.admin** | Chính sách quản trị tenant | Cần quyền đặc biệt và có thể ảnh hưởng nhiều tài nguyên | **DENY** |
| **report.generate** | Job chưa thực hiện | Chỉ lưu ý định đã xác thực và không làm lộ dữ liệu | Có thể **queue pending**, nhưng worker vẫn phải xét quyền trước khi chạy |

**Tính chất minh họa:** Đây là một phương án thiết kế có tính bảo thủ, không phải bảng mặc định của mọi sản phẩm. Ngay cả article.read cũng chỉ được PERMIT nếu có **chính sách công khai độc lập** và nguồn trạng thái đủ tin cậy. Nếu không, phải từ chối hoặc báo không sẵn sàng.

## 7. Fallback và RBAC, ABAC, quyền cấp đối tượng, tenant

Quyền ở nhiều hệ thống đến từ tổ hợp role và thuộc tính; fallback phải giữ các ranh giới đó.

### 7.1. RBAC

Role **editor** trong tenant alpha không cấp quyền **document.update** tại beta. Nếu PDP chính lỗi và role hiện hành không truy xuất được, không thể cho phép chỉ vì client tự gửi **role=editor** hoặc token cũ có role đó.

Nếu có signed snapshot của role, phải định nghĩa rõ tuổi tối đa và cơ chế phản ánh việc **thu hồi role**. Với quyền nguy cơ cao, dữ liệu role cũ thường không đủ để cấp phép.

### 7.2. ABAC

Một permission có thể bị chặn bởi classification, legal hold, mức xác thực, trạng thái account, thời hạn hợp đồng hoặc điều kiện ngữ cảnh. Fallback không được đánh giá thiếu thuộc tính như thể điều kiện đã thỏa.

Ví dụ **document.delete** không thể bỏ qua **legalHold=true** hoặc thuộc tính chưa xác minh. Nếu PIP cung cấp legal hold không sẵn sàng, lựa chọn an toàn là từ chối xóa.

### 7.3. Quyền cấp đối tượng

Một user có quyền **document.read** trên doc-A không mặc nhiên đọc được doc-B. Cache/decision của object A không được dùng lại cho B. Một fallback dựa vào ACL snapshot phải ràng buộc **resourceId**, action, principal, tenant và thời điểm phù hợp.

### 7.4. Tenant isolation

Tenant client chọn qua URL/header là **đầu vào**, không phải quyền. Server phải lấy tenant thực của resource từ nguồn tin cậy. Nếu không xác minh được tenant thực, không được dùng fallback cho phép dựa trên path **/tenants/alpha/**.

Với hệ thống cho phép chia sẻ xuyên tenant, quyền này phải có policy rõ ràng; một lỗi kết nối không phải lý do mở chia sẻ toàn hệ thống.

## 8. Hợp đồng PEP–PDP và lựa chọn fallback

**PEP (Policy Enforcement Point)** là thành phần chặn request và thực thi quyết định. **PDP (Policy Decision Point)** đánh giá policy. **PIP** cung cấp thuộc tính tin cậy; **PAP** quản lý và phát hành policy.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as PEP: API server
    participant D as PDP chính
    participant L as Local fallback policy
    participant R as Resource store
    C->>E: Request + thông tin xác thực
    E->>E: Xác thực và chuẩn hóa principal/action
    E->>R: Tải metadata resource đáng tin
    R-->>E: Metadata và version
    E->>D: Yêu cầu quyết định đã ràng buộc input
    alt PDP chính phản hồi hợp lệ
        D-->>E: PERMIT / DENY / NOT_APPLICABLE / INDETERMINATE
        E->>E: Thực thi kết quả đúng semantics
    else PDP bị gián đoạn kết nối
        E->>L: Đánh giá rule dự phòng đã phê duyệt
        L-->>E: PERMIT giới hạn hoặc DENY
    end
    E->>R: Chỉ truy cập khi có PERMIT hợp lệ
    E-->>C: Kết quả theo hợp đồng API
~~~

**Không đi đường vòng khi PDP đã trả DENY.** Fallback không phải công cụ “chọn một PDP khác đến khi có câu trả lời thuận lợi”. Cần điều kiện kích hoạt riêng cho lỗi hạ tầng và hợp đồng response rõ ràng.

Bên gọi PDP phải xác thực **caller service**, và PEP phải xác minh **kết quả từ PDP tin cậy**. Kênh bảo vệ (TLS/mTLS, workload identity hoặc token phù hợp) không thay thế việc kiểm tra thuộc tính nghiệp vụ.

## 9. Ví dụ TypeScript: fallback chỉ cho public read đã được phê duyệt

Ví dụ sau giả định server đã xác thực request theo yêu cầu của endpoint, chuẩn hóa action và tải metadata bài viết từ datastore đáng tin. Local policy được triển khai qua quy trình release nội bộ; **không** lấy chính sách dự phòng hoặc metadata từ body do client gửi.

Cấu hình minh họa: khi PDP bị **lỗi kết nối đã xác định**, PEP chỉ cho phép đọc bài viết **public + published**, nếu local policy chưa hết hạn và phiên bản metadata nằm trong ngưỡng chấp nhận. Bất kỳ trường hợp nào khác đều bị chặn.

~~~typescript
type Action = "article.read" | "article.update" | "article.delete";
type Decision = "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type VerifiedPrincipal = {
  kind: "user" | "anonymous";
  id: string | null;
};

type TrustedArticle = {
  id: string;
  tenantId: string;
  visibility: "public" | "private";
  publicationStatus: "published" | "draft";
  exposureHold: boolean;
  version: number;
  // Thời điểm metadata được xác nhận từ nguồn có thẩm quyền.
  verifiedAtMs: number;
};

type TrustedFallbackConfig = {
  // Được nạp qua cấu hình/policy bundle đáng tin, không từ request.
  active: boolean;
  validUntilMs: number;
  maxMetadataAgeMs: number;
  allowedAction: "article.read";
};

type PdpOutcome =
  | { kind: "DECISION"; decision: Decision }
  | { kind: "UNAVAILABLE" }
  | { kind: "INVALID_RESPONSE" };

type EvaluationResult = {
  allowed: boolean;
  source: "primary" | "fallback" | "deny";
  reason: string;
};

function localPublicFallback(
  action: Action,
  article: TrustedArticle,
  config: TrustedFallbackConfig,
  nowMs: number
): boolean {
  if (!config.active || nowMs >= config.validUntilMs) return false;
  if (action !== config.allowedAction) return false;
  if (article.visibility !== "public") return false;
  if (article.publicationStatus !== "published") return false;
  if (article.exposureHold) return false;
  if (article.version < 1) return false;

  const ageMs = nowMs - article.verifiedAtMs;
  if (ageMs < 0 || ageMs > config.maxMetadataAgeMs) return false;
  return true;
}

function decideWithFallback(
  principal: VerifiedPrincipal,
  action: Action,
  article: TrustedArticle,
  primary: PdpOutcome,
  config: TrustedFallbackConfig,
  nowMs: number
): EvaluationResult {
  // principal phải được tạo bởi tầng xác thực đáng tin cậy.
  if (principal.kind === "user" && !principal.id) {
    return { allowed: false, source: "deny", reason: "invalid_principal" };
  }

  if (primary.kind === "DECISION") {
    // DENY/NOT_APPLICABLE/INDETERMINATE đều bị chặn.
    return primary.decision === "PERMIT"
      ? { allowed: true, source: "primary", reason: "primary_permit" }
      : { allowed: false, source: "deny", reason: "primary_not_permit" };
  }

  if (primary.kind === "INVALID_RESPONSE") {
    return { allowed: false, source: "deny", reason: "invalid_pdp_response" };
  }

  // Chỉ khi PDP thực sự UNAVAILABLE mới xét fallback hẹp.
  if (localPublicFallback(action, article, config, nowMs)) {
    return { allowed: true, source: "fallback", reason: "approved_public_read" };
  }
  return { allowed: false, source: "deny", reason: "fallback_not_permitted" };
}
~~~

**Những yêu cầu còn lại để dùng trong production:**

- **PdpOutcome** phải được sinh từ client PDP đáng tin, đã xác thực service và phân loại chính xác timeout/lỗi response; caller HTTP không được tự đặt giá trị **UNAVAILABLE**.
- Đường quyết định chính **PERMIT** vẫn cần kiểm tra ràng buộc response với đúng principal, action, resource, tenant, phiên bản và obligation tại PEP. Mã ở trên cố ý chỉ tập trung vào xử lý fallback và giả định client PDP đã làm phần xác minh đó.
- **TrustedArticle** phải do server truy xuất và kiểm tra ở runtime; TypeScript type **không tự làm một JSON trở thành đáng tin**.
- Khi đọc bài viết, API chỉ trả **public projection** được phê duyệt; không trả nguyên bản ghi có các field riêng tư. Nếu không thể bảo đảm nội dung trả về vẫn public ở thời điểm sử dụng, không được phục vụ qua fallback.
- **TrustedFallbackConfig** phải có quy trình phát hành, bảo vệ tính toàn vẹn, giới hạn hiệu lực và khả năng thu hồi. Ví dụ chỉ dùng thời hạn cục bộ, chưa triển khai chữ ký bundle hay hệ thống đồng bộ cấu hình.
- Nếu request gửi credential không hợp lệ, tầng xác thực phải từ chối, **không** âm thầm đổi thành anonymous để dùng fallback công khai.
- Thao tác **article.update** và **article.delete** luôn bị chặn qua đường fallback này. Các action khác cần policy riêng, không dùng chung một PERMIT vì cùng resource.

### 9.1. Ví dụ chống lại fail open

~~~typescript
// SAI: PDP lỗi -> coi như được phép.
async function unsafeGuard(): Promise<boolean> {
  try {
    return await remotePdpAllow();
  } catch {
    return true;
  }
}

// SAI: cho phép cả khi decision là NOT_APPLICABLE/INDETERMINATE.
function unsafeDecision(decision: Decision): boolean {
  return decision !== "DENY";
}

// ĐÚNG với action nhạy cảm: chỉ PERMIT hợp lệ mới cho phép.
function enforceSensitiveAction(decision: Decision | null): boolean {
  return decision === "PERMIT";
}
~~~

**Các hàm minh họa là những đoạn độc lập**, không tự triển khai API thật. Khi PDP lỗi, một API nhạy cảm phải ghi nhận lý do và **không thực thi thao tác**, dù thông báo cho client có thể khác nhau theo tình huống.

## 10. Cache quyền có phải fallback an toàn không?

Cache là công cụ giảm độ trễ và duy trì một mức sẵn sàng, nhưng **permit cache** là một nguồn rủi ro quan trọng nếu quyền có thể bị thu hồi hoặc resource thay đổi.

Một cache key tối thiểu cần thể hiện **principal, actor/delegated scope (nếu có), action, resourceId, tenant, các thuộc tính context ảnh hưởng đến policy và phiên bản policy/resource cần thiết**.

~~~text
Không an toàn:
  cache["doc-72"] = PERMIT

Cần ràng buộc phạm vi:
  cache[principalId, action, resourceId, tenantId,
        resourceVersion, policyVersion, relevantContext] = result
~~~

Ngay cả key tốt vẫn chưa đủ. Quyết định cũ có thể không còn hợp lệ khi:

- User bị khóa, membership/role bị thu hồi hoặc grant bị rút.
- Resource chuyển tenant, đổi owner, chuyển private hoặc có legal hold.
- Role được thay đổi permission, policy mới có rule DENY, MFA/session không còn hiệu lực.
- Một delegated token bị thu hồi hoặc job đã hết thời hạn ủy quyền.

**Khuyến nghị thiết kế:** đối với quyền xóa, thay đổi policy, export dữ liệu nhạy cảm hoặc quyền quản trị, không sử dụng cached PERMIT cũ khi không đảm bảo được hiệu lực thu hồi. Với một quyền đọc ít nhạy cảm, hệ thống vẫn phải có một **chính sách rủi ro được phê duyệt** về TTL, revocation và dữ liệu chấp nhận cũ; không áp dụng nguyên tắc này rộng rãi cho mọi API.

Không thể đảm bảo phục hồi an toàn chỉ bằng cách nâng TTL lên rất dài. Khi offline permit cache được dùng như fallback, phạm vi, thời hạn và khả năng ảnh hưởng tới revoke phải là quyết định thiết kế có kiểm soát.

## 11. Fallback, thao tác ghi và TOCTOU

Ngay cả khi PDP đã trả PERMIT, trạng thái tài nguyên hoặc quyền có thể thay đổi giữa kiểm tra và thực thi (**time-of-check to time-of-use**). Trong chế độ fallback, nguy cơ cao hơn do một số nguồn dữ liệu không sẵn sàng.

Đối với **document.delete**, ví dụ:

1. PEP xác thực principal.
2. PDP bình thường sẽ kiểm tra tenant, quyền xóa, legal hold, trạng thái tài liệu.
3. PDP/PIP mất kết nối; legal hold hiện hành không kiểm chứng được.
4. Nếu PEP dùng PERMIT cũ rồi xóa, tài liệu có thể bị hủy trái chính sách.

Cách xử lý an toàn: **không xóa** khi thiếu dữ liệu bắt buộc; thông báo unavailable và cho phép thử lại sau. Nếu nghiệp vụ cần xóa bất đồng bộ, có thể xếp hàng **ý định xóa**, nhưng không thực thi trước khi có quyết định quyền và kiểm tra trạng thái đủ tin cậy.

Khi thực thi thao tác ghi, vẫn phải dùng transaction, khóa phù hợp, versioning hoặc ghi có điều kiện để đảm bảo chính sách không bị phá vỡ do thay đổi đồng thời.

## 12. Quy trình thiết kế một fallback policy

### Bước 1 — Xác định mục tiêu nghiệp vụ và tài sản cần bảo vệ

Liệt kê endpoint, action, loại resource, tenant và mức độ nhạy cảm. Chỉ rõ trường hợp nào được phép giảm chức năng, trường hợp nào phải dừng để bảo vệ dữ liệu. Đừng bắt đầu bằng yêu cầu “tất cả API luôn trả 200”.

### Bước 2 — Threat model các tình huống lỗi

Xem xét PDP outage, PIP lỗi, dữ liệu ACL sai, cấu hình lệch version, mất mạng, chứng chỉ hết hạn, client cố tình tạo timeout và sự cố thu hồi quyền trong cùng thời gian.

Hỏi rõ: **Nếu attacker làm PDP không khả dụng, liệu họ có ép hệ thống mở một quyền mà bình thường bị từ chối không?** Nếu có, fallback đang tạo một đường bypass.

### Bước 3 — Định nghĩa trigger chính xác

Chỉ kích hoạt đường dự phòng trong **trạng thái được phê duyệt**, ví dụ remote PDP không thể kết nối sau timeout có kiểm soát. Không xem DENY, NOT_APPLICABLE, token lỗi hoặc response bị giả mạo là tín hiệu fallback PERMIT.

### Bước 4 — Xác định giới hạn hành động và điều kiện

Viết một bảng action/resource như mục 6. Mọi PERMIT dự phòng phải có nguồn policy, phạm vi tenant/object, điều kiện ABAC, thời hạn, dữ liệu cần thiết và nghĩa vụ thực thi. Nếu không thể đảm bảo những điều kiện này, kết quả là DENY.

### Bước 5 — Quản lý vòng đời policy dự phòng

Chính sách dự phòng cần được **PAP** phê duyệt, kiểm thử và phát hành theo version. Chỉ PEP/PDP tin cậy mới được lấy cấu hình đó. Cần TTL, integrity/signature khi phù hợp, rollback, kill switch an toàn và khả năng thu hồi bản policy lỗi.

### Bước 6 — Thiết kế response và trải nghiệm người dùng

Phân biệt **403 Forbidden** cho không đủ quyền, **404 Not Found** khi cần che giấu resource, **503 Service Unavailable** cho dependency lỗi, và **202 Accepted** nếu chỉ xếp hàng yêu cầu chứ chưa thực thi. Không phải mọi hệ thống bắt buộc dùng cùng mã lỗi, nhưng **trạng thái trả về không được khẳng định thành công khi thao tác chưa hoàn tất**.

### Bước 7 — Audit và quan sát

Ghi rõ nguồn quyết định là **primary**, **fallback** hay **deny due to error**. Đo tần suất kích hoạt, thời gian ở chế độ degraded, action được thực hiện qua fallback và tỷ lệ chặn. Có cơ chế báo động khi fallback bị kích hoạt bất thường hoặc quá lâu.

### Bước 8 — Thử nghiệm phục hồi và rút kinh nghiệm

Thử cắt kết nối PDP, lỗi token service, hết hạn policy bundle, thay đổi tenant và revoke role khi fallback đang bật. Sau khi đường chính khôi phục, quay về trạng thái thường mà không bỏ sót audit và không tiếp tục dùng policy dự phòng quá thời hạn.

## 13. Audit cho quyết định dự phòng

Một bản ghi minh họa:

~~~json
{
  "requestId": "authz-284",
  "actorPrincipalId": "svc-content-api-prod",
  "principalId": "usr-42",
  "action": "article.read",
  "resourceId": "article-71",
  "tenantId": "alpha",
  "decisionSource": "fallback",
  "decision": "PERMIT",
  "reason": "approved_public_read",
  "policyVersion": "fallback-v3",
  "resourceVersion": 8,
  "fallbackTrigger": "primary_pdp_unavailable",
  "enforcementOutcome": "public_projection_returned"
}
~~~

Cần phân biệt:

- **Authorization decision:** PERMIT/DENY do primary hay fallback đưa ra.
- **Enforcement/execution outcome:** request thực sự bị chặn, trả dữ liệu công khai đã lọc hay ghi dữ liệu thành công.
- **Failure reason:** PDP timeout, PIP unavailable, invalid response, policy snapshot expired hoặc dữ liệu không đủ tin cậy.

Không ghi access token, API key, private key hoặc nội dung tài liệu nhạy cảm. Metadata quyền có thể cũng nhạy cảm, nên log và dashboard cần phân quyền đọc.

## 14. Kiểm thử fallback policy

Chuẩn bị hai tenant **alpha** và **beta**, hai principal, một tài liệu riêng tư mỗi tenant và hai bài viết public/không public. Có PDP chính, bản cấu hình fallback chỉ cho phép **article.read** công khai và cơ chế kiểm soát trạng thái PDP.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| PDP trả **DENY** cho một tài liệu riêng tư | PEP từ chối; không thử fallback để tìm PERMIT |
| PDP trả **NOT_APPLICABLE** cho delete action | DENY mặc định |
| PDP trả **INDETERMINATE** | Fail closed, không tự cấp quyền |
| PDP timeout khi user sửa/xóa tài liệu riêng | Không thực thi, phản hồi lỗi phù hợp |
| PDP mất kết nối, đọc bài public published và policy local hợp lệ | Có thể PERMIT đúng public projection nếu đủ điều kiện |
| PDP mất kết nối, bài public chuyển sang private nhưng metadata chưa được xác minh | Không phục vụ qua fallback |
| PDP mất kết nối, policy fallback hết hạn | DENY |
| PDP trả phản hồi thiếu ràng buộc request hoặc sai schema | Chặn, báo lỗi hợp đồng |
| Client giả mạo header userId/role/tenant | Không thay đổi quyền thực của principal |
| User admin của alpha thử xóa tài liệu beta trong degraded mode | DENY, không mở xuyên tenant |
| User có cached PERMIT đọc doc-A thử đọc doc-B | Không áp dụng quyết định sai resource |
| Grant bị thu hồi khi cache còn PERMIT | Tuân theo chính sách freshness/revocation, không dùng ngoài hiệu lực cho phép |
| Worker dùng delegated scope read để thử delete | DENY |
| Client gửi credential sai và yêu cầu đọc tài liệu công khai | Không âm thầm biến credential lỗi thành anonymous nếu endpoint yêu cầu xác thực hoặc policy token quy định phải từ chối |
| Job xóa được queue khi PDP lỗi | Không thực thi xóa trước khi xác minh quyền tại thời điểm chạy |
| PDP phục hồi sau sự cố | Hệ thống ngừng fallback theo trigger, dùng đường chính và audit đầy đủ |

Kiểm thử ở **server**, không chỉ UI. Mở rộng sang API list, file download, GraphQL, batch operations, signed URL, tác vụ nền và kết nối service-to-service. Thử tình huống có chủ đích gây timeout nhằm kích hoạt fallback; đây là phép kiểm tra quan trọng để tránh biến lỗi hạ tầng thành lỗ hổng phân quyền.

## 15. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách phòng ngừa |
| --- | --- | --- |
| Catch exception rồi return true | PDP bị lỗi là mở quyền | Fail closed, chỉ PERMIT từ policy hợp lệ |
| Fallback cho mọi action vì muốn đạt uptime | Đọc/sửa/xóa riêng tư không còn kiểm soát | Allowlist cực hẹp theo action và resource |
| Dùng DENY của PDP làm trigger thử policy khác | Explicit DENY bị ghi đè | Tách rõ quyết định từ chối và lỗi đường truyền |
| Dùng token/role cũ vô thời hạn | Người đã bị thu hồi vẫn có quyền | TTL, revocation, freshness và phạm vi |
| Dựa vào tenantId trong URL | Rò rỉ xuyên tenant | Xác minh tenant thật và membership từ nguồn tin cậy |
| Cho phép public từ trường tự khai | Tài liệu private bị trả nhầm | Metadata server-side, policy trạng thái, public projection |
| Cache PERMIT chỉ theo resourceId | Một user dùng quyền của user khác | Key đầy đủ principal/action/resource/tenant/context/version |
| Không phân biệt 202 và completed | Job chưa chạy bị báo đã xóa | Trạng thái công việc rõ và kiểm quyền trước khi thực thi |
| Policy bundle không có version/expiry | Dùng mãi rule cũ hoặc đã bị thu hồi | Integrity, version, expiry và quy trình rollout |
| Bỏ obligation trong PERMIT | Lộ field nhạy cảm dù PDP chỉ cho phép có điều kiện | PEP phải thực thi nghĩa vụ hoặc từ chối |
| Không audit fallback | Không phát hiện bypass hoặc outage giả tạo | Log nguồn quyết định, trigger, phiên bản và kết quả |

## 16. Bài tập tình huống: duy trì dịch vụ mà không mở quyền

**Bối cảnh:** Nền tảng báo cáo có hai tenant **north** và **south**. PDP từ xa tạm thời không kết nối được. API đang xử lý:

- **GET /news/post-71**: bài viết đã xuất bản công khai, metadata đủ mới.
- **GET /documents/doc-81**: tài liệu riêng tư thuộc north, người dùng cần role theo tenant.
- **POST /reports/report-22/export**: xuất dữ liệu tài chính, cần role export và MFA.
- **DELETE /documents/doc-90**: xóa tài liệu có thể bị retention hold.
- **POST /reports/jobs**: tạo yêu cầu sinh báo cáo bất đồng bộ.

Tổ chức đã phê duyệt chính sách dự phòng **chỉ đọc bài viết public**, còn quyền động phải chờ PDP. Một kỹ sư đề nghị khi PDP timeout thì return true cho tất cả API để duy trì uptime.

**Hãy phân tích:**

1. Vì sao **return true** khi PDP timeout tạo lỗ hổng? Attacker có thể lợi dụng điều kiện lỗi như thế nào?
2. API nào có thể tiếp tục với fallback đã phê duyệt? Dữ liệu và điều kiện nào cần xác minh?
3. Có thể dùng role viewer của north từ một JWT cũ để đọc doc-81 nếu membership hiện hành không kiểm chứng được không?
4. Tại sao export và delete phải bị chặn khi thiếu dữ liệu quyền/retention?
5. Nếu chấp nhận job tạo báo cáo vào hàng đợi, khi nào job mới được phép thực hiện?
6. Nếu một bài viết vừa chuyển sang private, cách nào bảo vệ trường hợp cache metadata cũ?
7. Audit và metrics cần ghi gì để điều tra nếu chế độ fallback kéo dài hơn dự kiến?

**Gợi ý lời giải:**

1. Timeout bị biến thành đường cấp quyền; một attacker có thể chủ động gây quá tải hoặc khai thác sự cố để buộc API chuyển sang chế độ không kiểm tra quyền.
2. **GET bài viết public** có thể tiếp tục nếu action và loại resource nằm trong allowlist; metadata trạng thái public/published do server xác nhận, policy snapshot hợp lệ, đủ mới và API chỉ trả public projection.
3. Không, trừ khi có một mô hình cache/offline grant riêng đã được duyệt và đáp ứng đầy đủ yêu cầu hiệu lực. Với chính sách tình huống, đọc tài liệu private phải bị chặn.
4. Chúng là action nhạy cảm, có ranh giới tenant, quyền cấp đối tượng và điều kiện ABAC; không được bỏ qua các điều kiện đó vì mất PDP/PIP.
5. Sau khi có quyết định quyền hợp lệ theo ngữ cảnh lúc thực thi và xác nhận resource/tenant/trạng thái đáp ứng điều kiện. Queue không phải PERMIT.
6. Dùng policy yêu cầu metadata đủ mới, invalidation hoặc version; nếu không xác minh trạng thái mới nhất theo mức rủi ro, không tiếp tục trả nội dung qua fallback.
7. Ghi request/actor/principal/action/resource/tenant, nguồn quyết định, trigger, policy version, thời hạn bundle, kết quả thực thi, tỷ lệ fallback, timeout và thời gian phục hồi; tránh ghi token/nội dung nhạy cảm.

## Ghi nhớ

**Fallback policy không phải cơ chế tự cấp quyền khi hệ thống phân quyền gặp lỗi.** Nó là quy tắc dự phòng được phê duyệt trước, giới hạn theo **principal, action, resource và context**, với dữ liệu đáng tin, thời hạn và khả năng thu hồi. Khi PDP đã **DENY**, khi thuộc tính bắt buộc không xác minh được hoặc khi fallback không đủ điều kiện, PEP phải **từ chối**. Chế độ dự phòng an toàn có thể là dừng thao tác nhạy cảm, chuyển sang PDP tin cậy khác, dùng policy cục bộ còn hiệu lực hoặc phục vụ một chức năng công khai rất hẹp. Muốn vừa duy trì tính sẵn sàng vừa giữ an toàn, hệ thống phải kiểm soát tenant/object, RBAC/ABAC, thực thi ở server, audit đầy đủ và thử nghiệm thường xuyên cả tình huống lỗi lẫn phục hồi.
