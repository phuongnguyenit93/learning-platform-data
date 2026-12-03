# Không suy diễn trust từ network location

> **Chương:** Trust boundaries  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Trọng tâm:** Thiết kế ranh giới tin cậy theo **danh tính đã xác minh, quyền với hành động và tài nguyên, ngữ cảnh đáng tin và khả năng kiểm soát tác động** — không mặc định rằng IP nội bộ, VPN, VPC, subnet hay kết nối từ một service trong cluster đã đủ để cấp quyền. Bài học kết hợp đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, fail secure, giảm bề mặt tấn công và review quyết định kiến trúc trước triển khai.

## 1. Bài toán: “Nó đến từ mạng nội bộ nên được phép”

Một hệ thống SaaS có endpoint quản trị `POST /internal/reports/{id}/export`. Gateway công khai yêu cầu người dùng đăng nhập, kiểm tra quyền theo báo cáo và giới hạn thao tác xuất dữ liệu. Trong khi đó, endpoint nội bộ chỉ kiểm tra IP nguồn thuộc dải mạng riêng; một service trong cùng VPC có thể gọi endpoint với tham số `tenant_id` tùy ý.

Ngày thường, không có người dùng bên ngoài truy cập trực tiếp endpoint đó. Nhưng nếu một workload được đặt sai quyền, một ứng dụng có tính năng tải URL bên ngoài bị lạm dụng, một nhân viên dùng VPN với thiết bị bị chiếm quyền hoặc một pipeline được triển khai sai, yêu cầu vẫn có thể **xuất phát từ IP nội bộ**. Endpoint không biết ai thực sự yêu cầu, được ủy quyền thao tác gì hoặc báo cáo thuộc tenant nào. Đường mạng đã biến thành **đường đi vòng** qua chính sách nghiệp vụ.

Đây là sai lầm cốt lõi: **network location không phải là danh tính, càng không phải là giấy phép truy cập tài nguyên**.

Mạng nội bộ, subnet và VPN vẫn có tác dụng bảo vệ: giảm khả năng bị kết nối từ bên ngoài, giới hạn đường tiếp cận, hỗ trợ phân đoạn và giảm bề mặt tấn công. Tuy nhiên, chúng chỉ là **một phần trong nhiều điều kiện bảo mật**. Cần phân biệt câu hỏi “kết nối này đến được đây bằng đường nào?” với “chủ thể nào có quyền thực hiện hành động này trên đối tượng này?”.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **network reachability**, **channel authentication**, **workload identity**, **end-user identity** và **authorization**.
2. Nhận diện trust boundary trong các luồng client–gateway–service, service-to-service, queue/worker, database, cloud control plane và tích hợp bên ngoài.
3. Giải thích vì sao IP allowlist, subnet, VPN, private endpoint và mTLS là kiểm soát có giá trị nhưng **không đủ** để thay quyền theo hành động và tài nguyên.
4. Phân tích rủi ro từ header `X-Forwarded-For`, `X-User-Id`, proxy không được tin cậy, SSRF, giả mạo ngữ cảnh và *confused deputy*.
5. Thiết kế xác thực và ủy quyền ở từng điểm có thể thực thi tác động, với xử lý lỗi theo hướng an toàn.
6. Xây dựng ma trận kiểm thử chứng minh một workload nằm bên trong mạng vẫn không đọc, sửa, xuất hoặc quản trị tài sản ngoài phạm vi.

## 2. Trust boundary là gì?

**Trust boundary** là nơi thông tin, yêu cầu, quyền hoặc kết quả đi từ một ngữ cảnh có giả định bảo mật này sang ngữ cảnh khác. Những gì đúng ở bên gửi không mặc nhiên trở thành sự thật có thẩm quyền ở bên nhận.

Một ranh giới có thể nằm:

- Giữa trình duyệt và API.
- Giữa gateway và backend.
- Giữa hai microservice trong cùng VPC hoặc namespace.
- Giữa API và worker nhận job từ queue.
- Giữa ứng dụng và database, object storage, KMS hoặc IAM.
- Giữa tenant A và tenant B dù dùng chung process.
- Giữa service nghiệp vụ và công cụ hỗ trợ/vận hành.
- Giữa một process xử lý tệp không tin cậy và host process có quyền cao hơn.

Để nhận diện boundary, hãy hỏi:

1. **Ai có thể kiểm soát dữ liệu ở phía gửi?**
2. **Ai sở hữu hoặc xác minh các thuộc tính dùng để ra quyết định ở phía nhận?**
3. **Quyền nào đang được sử dụng khi bước xử lý tiếp theo xảy ra?**
4. **Hậu quả gì nếu phía gửi bị chiếm quyền hoặc gửi dữ liệu sai?**

Ví dụ, gateway có thể xác thực JWT và gửi `X-User-Id` cho service. Ranh giới tin cậy giữa gateway và service chỉ được bảo đảm nếu service **không thể bị caller khác tiếp cận bằng header tự khai**, và kênh hoặc cơ chế assertion có thể chứng minh nguồn của ngữ cảnh.

### 2.1. Các chiều tin cậy phải tách riêng

| Chiều đánh giá | Câu hỏi | Không được suy ra |
|---|---|---|
| **Network reachability** | Endpoint/cổng có thể kết nối từ đâu? | Kết nối được không có nghĩa được phép đọc dữ liệu |
| **Channel protection** | Dữ liệu trên đường truyền có được bảo vệ và xác thực peer không? | TLS không thay phân quyền tài nguyên |
| **Workload identity** | Process/service nào đang gọi? | Service hợp lệ không đồng nghĩa có quyền thay mọi người dùng |
| **User/delegated identity** | Hành động diễn ra thay chủ thể nào, dựa trên bằng chứng gì? | User đã đăng nhập không có toàn quyền tenant |
| **Authorization** | Chủ thể được làm action trên resource trong context nào? | Một `ALLOW` đọc không cho phép xóa/chia sẻ |
| **Data integrity** | Thuộc tính như tenant/owner/classification đến từ nguồn nào? | Một field do client gửi không thành sự thật vì qua mạng nội bộ |
| **Control-plane privilege** | Ai có thể thay IAM, policy, routing hoặc secret? | Người vận hành có thể cấu hình hệ thống không mặc nhiên được xem mọi hồ sơ |

**Ngữ cảnh rủi ro** như IP, thiết bị, mạng kết nối và thời điểm có thể được dùng làm tín hiệu bổ sung trong policy. Không nên diễn giải chúng như một giấy phép tổng quát thay cho danh tính và quyền theo đối tượng.

## 3. Vì sao các nhãn mạng không đủ để suy ra quyền?

### 3.1. Private IP chỉ nói về địa chỉ trong topology

Một IP nằm trong dải riêng có thể xuất hiện vì container được tạo trong VPC, VM nội bộ, NAT, proxy hoặc máy có kết nối VPN. Nó **không** chứng minh:

- Người dùng cuối đã xác thực.
- Workload đã được cấp quyền gọi đúng API.
- Tenant được yêu cầu có liên hệ hợp lệ với chủ thể.
- Request không bị khởi phát thông qua SSRF hoặc service bị khai thác.
- Caller không thể tự đổi header hoặc tham số.

Địa chỉ riêng hữu ích để **giới hạn khả năng kết nối**, nhưng “thuộc RFC1918” hoặc “đến từ subnet X” không thể tự tạo `document.read` hay `payment.refund`.

### 3.2. VPN là đường vào mạng, không phải đặc quyền nghiệp vụ

VPN có thể xác thực thiết bị/người dùng cho **kết nối vào một phạm vi mạng**. Sau khi vào mạng, một thiết bị bị xâm nhập hoặc một user có quyền mạng thông thường vẫn không nên gọi được `/admin/grantRole` hay đọc báo cáo của khách hàng khác. Mỗi hành động bảo vệ cần lớp xác thực/ủy quyền thích hợp.

### 3.3. VPC, subnet, namespace và private endpoint

| Cơ chế | Giá trị thật | Lỗi nếu coi là nguồn trust duy nhất |
|---|---|---|
| **VPC/subnet/private endpoint** | Giới hạn đường kết nối, hỗ trợ phân đoạn | Bất kỳ workload nào trong vùng kết nối được có thể gọi API không phân quyền |
| **Firewall/security group/network policy** | Cho phép hoặc chặn luồng theo nguồn/đích/cổng, tùy hệ thống | Rule quá rộng hoặc một process được phép có thể gọi sai action |
| **Kubernetes namespace** | Tổ chức tài nguyên, phân quyền/khoanh phạm vi khi kết hợp kiểm soát khác | Namespace không tự xác thực người gọi hoặc bảo đảm tenant isolation đầy đủ |
| **VPN/bastion** | Giảm phơi nhiễm giao diện vận hành; có thể tăng kiểm soát đường vào | “Đã ở VPN” bị dùng thay yêu cầu xác thực và quyền quản trị |
| **IP allowlist** | Giảm traffic từ nguồn không mong muốn theo địa chỉ quan sát | NAT, proxy, địa chỉ động, workload chung hoặc thiết bị bị chiếm vẫn gây sai thẩm quyền |
| **Service mesh** | Hỗ trợ mTLS, workload identity, chính sách kết nối tùy cấu hình | Xác thực service không tự đánh giá quyền nghiệp vụ của user hoặc object |

Không nên xem bảng này là lý do loại bỏ kiểm soát mạng. **Phòng vệ chiều sâu** thường cần cả phân đoạn mạng **và** kiểm soát danh tính/tài nguyên; mỗi lớp xử lý một kiểu thất bại khác nhau.

## 4. Bài toán IP nguồn: địa chỉ quan sát được là của ai?

Trong hạ tầng hiện đại, một request có thể qua CDN, reverse proxy, load balancer, API gateway và service mesh. **Địa chỉ IP TCP peer tại một hop** có thể là proxy gần nhất chứ không phải client gốc.

```mermaid
flowchart LR
    C["Client"] --> CDN["CDN / edge proxy"]
    CDN --> LB["Load balancer"]
    LB --> G["API gateway"]
    G --> S["Backend service"]
    C -. "X-Forwarded-For do client có thể tự đặt" .-> CDN
    G -->|"Context đã xác minh nếu có"| S
```

Một số hệ thống dùng `X-Forwarded-For`, `Forwarded` hoặc header khác để giữ chuỗi IP của các hop. Những header đó là **dữ liệu do HTTP peer cung cấp** cho tới khi có cơ chế tin cậy rõ ràng:

- Client có thể tự đặt header trùng tên với header proxy thường dùng.
- Một proxy có thể chỉ append thay vì xóa, hoặc một upstream không nằm trong danh sách tin cậy có thể chèn giá trị.
- Dịch vụ backend có thể được gọi trực tiếp mà không đi qua proxy chuẩn.
- Một cấu hình “trust all proxies” có thể khiến thuộc tính IP do client khai được coi là đã xác minh.

### 4.1. Nếu dùng client IP như tín hiệu, phải quy định nguồn tin

Một thiết kế phù hợp cần:

1. Liệt kê **những proxy/hop được phép** gắn hoặc chuyển tiếp thuộc tính client IP.
2. Chặn truy cập trực tiếp không được phép đến backend hoặc để backend xác thực nguồn assertion.
3. Loại bỏ hoặc xác minh những header client tự gửi trước khi đưa vào cơ chế tin cậy.
4. Định nghĩa cách xử lý chuỗi proxy/forwarded header, parse địa chỉ, hop count và trường hợp sai định dạng.
5. Không coi một IP sau khi parse là giấy phép nghiệp vụ; chỉ đưa vào risk assessment, logging hoặc network policy theo phạm vi phù hợp.

**Không dùng `X-Forwarded-For` làm căn cứ cấp quyền admin chỉ vì giá trị bằng IP công ty.** Nếu cần kiểm soát truy cập quản trị, dùng danh tính người vận hành, xác thực mạnh, quyền thao tác, phiên/thiết bị theo chính sách, cùng hạn chế mạng.

## 5. Xác thực service khác ủy quyền cho hành động

Giả sử `Report API` nhận một request từ `notification-service` qua kết nối mTLS, chứng chỉ được cấp hợp lệ. Điều đó có thể chứng minh **workload gọi đến là notification-service** trong mô hình hạ tầng đã định.

Nhưng request:

```json
{
  "tenant_id": "tenant-B",
  "action": "export_all_reports",
  "requested_by": "platform-admin"
}
```

chưa có bằng chứng `notification-service` được xuất tất cả báo cáo B, hoặc hành động được thực hiện hợp pháp thay `platform-admin`. Những field trong body là **yêu cầu**, không tự biến thành danh tính và quyền của người dùng.

### 5.1. Ba lớp kiểm soát trong service-to-service

| Lớp | Hợp đồng | Ví dụ |
|---|---|---|
| **Kênh/workload** | Service nào được kết nối tới endpoint này? | Workload identity, mTLS, network policy, audience của token service |
| **Ủy nhiệm/nghiệp vụ** | Service gọi tự thực hiện nhiệm vụ nào, hay hành động thay user nào? | Token được downscope, grant có phạm vi, job reference đã xác minh |
| **Quyền tài nguyên** | Actor được làm action trên resource nào ở thời điểm nào? | `report.export` trên report thuộc tenant B, theo trạng thái quyền hiện hành |

Một service có thể được phép **gửi thông báo** nhưng không có quyền **đọc dữ liệu gốc**; một worker có thể được phép xuất báo cáo cho một job đã phê duyệt mà không có quyền xuất tùy ý theo `tenant_id` do caller tự đặt.

### 5.2. Chú ý `audience`, `scope` và thời hạn

Với token ký hoặc token ủy nhiệm, cần xác minh issuer, audience, hiệu lực, quyền, ràng buộc chủ thể và điều kiện thu hồi theo giao thức đã chọn. Không chuyển tiếp một token có audience của gateway đến mọi service rồi xem nó như “vé nội bộ toàn quyền”.

Nếu mTLS chỉ xác thực peer ở tầng vận chuyển mà service không kiểm tra action/resource, kiến trúc vẫn dễ mắc lỗi **confused deputy**: service đặc quyền cao bị dùng để hành động thay một caller ít quyền hơn.

## 6. Tình huống xuyên suốt: API xuất báo cáo đa tenant

Xét nền tảng có ba tenant A, B và C. User A có quyền tạo báo cáo và đọc kết quả trong A; không có quyền với B. Hệ thống có các đường:

```text
Browser
  -> Public Gateway
  -> Report API
  -> Queue
  -> Report Worker
  -> Database
  -> Private Result Storage

Support Tool -> Internal Report API
Cron Service -> Internal Report API
Cloud Admin -> IAM / DB / Bucket Policy
```

### 6.1. Thiết kế có lỗ hổng về giả định trust

```mermaid
flowchart TD
    U["User tenant A"] --> GW["Gateway: JWT"]
    GW --> API["Public API: quyền theo report"]
    API --> DB[("DB nhiều tenant")]
    IN["Workload trong VPC"] --> INTERNAL["Internal export API: chỉ IP allowlist"]
    INTERNAL --> W["Worker: DB credential rộng"]
    W --> DB
    W --> ST["Result storage"]
    U -. "Đường tải trực tiếp?" .-> ST
    ADMIN["Admin/control plane"] --> DB
    ADMIN --> ST
```

Đường công khai được kiểm soát tương đối tốt nhưng **internal export API** tin rằng vị trí mạng đã đủ. Nếu một workload được phép trong VPC bị khai thác hoặc có thể gọi API thay người khác, nó có thể yêu cầu xuất báo cáo B. Quyền DB rộng của worker làm phạm vi ảnh hưởng tăng thêm.

### 6.2. Bất biến bảo mật phải giữ

```text
R1. User tenant A không thể đọc/xuất report B khi thiếu quyền.
R2. Một workload được phép kết nối không được tự chọn actor/tenant để tăng quyền.
R3. Job export chỉ chạy với nguồn, action, resource và điều kiện đã xác minh.
R4. Worker chỉ truy cập dữ liệu cần cho nhiệm vụ theo least privilege.
R5. Object kết quả không công khai mặc định; quyền tải kiểm tra độc lập.
R6. Timeout, thiếu attribute hoặc PDP ERROR không tạo ALLOW mới.
R7. Chỉ người/quy trình phù hợp được sửa IAM, policy kho và quyền DB.
R8. Audit, backup và API nội bộ không trở thành đường rò dữ liệu thứ hai.
```

### 6.3. Phương án thiết kế lại

```mermaid
flowchart LR
    U["User"] --> GW["Gateway: authentication, rate limit"]
    GW --> API["Report API PEP: subject, action, resource"]
    INT["Internal workload"] --> WA["Workload identity + scoped API PEP"]
    WA --> API
    API --> Q["Queue: job reference, scoped context"]
    Q --> W["Worker PEP: source + execution policy"]
    W --> DB[("DB: role hạn quyền")]
    W --> ST["Private result storage"]
    U --> DL["Download PEP / bounded capability"]
    DL --> ST
    IAM["Control-plane IAM"] -. "Quản trị tách quyền" .-> W
```

Các thay đổi chính:

1. **Internal API xác minh workload identity**, không dựa duy nhất vào CIDR; kiểm tra service này có quyền gọi loại thao tác nào.
2. Nếu hành động thay user, phải có **delegated identity đáng tin**, ràng buộc nguồn, phạm vi và thời hạn. Nếu là nhiệm vụ hệ thống tự chủ, phải có quyền service riêng theo action/resource.
3. **Report API PEP** kiểm tra quyền theo báo cáo, tenant, hành động và trạng thái; không tin header/body `tenant_id` như thẩm quyền.
4. **Queue** giữ job ID, nguồn, hành động, tài nguyên và phạm vi đã được xác minh, không gửi credential quyền cao không cần thiết.
5. **Worker PEP** xác minh job, quyền thực thi và trạng thái theo chính sách, dùng workload identity với quyền DB/storage tối thiểu.
6. **Storage** riêng tư; đường tải qua Download PEP hoặc capability có scope/TTL và cơ chế đáp ứng yêu cầu thu hồi.
7. **Quyền control plane** không thuộc runtime; audit, phê duyệt và thu hồi bảo vệ đường sửa chính sách.

**Quan trọng:** Dù chặn kết nối từ Internet đến internal API, cần chứng minh một service nội bộ sai quyền **không thể đạt cùng kết quả trái phép**. Non-bypassability là thuộc tính toàn bộ các đường truy cập, không phải riêng gateway.

## 7. Mô hình một quyết định truy cập đáng tin

Một yêu cầu quyền cần gắn với những thành phần cụ thể:

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| **Subject** | Ai yêu cầu hoặc hành động được ủy quyền thay ai? | `user-A`, `report-worker-cell-2` |
| **Action** | Thao tác bảo vệ cụ thể nào? | `report.read`, `report.export`, `report.delete` |
| **Resource** | Tài nguyên nào? Thuộc ai/tenant nào? | `report-B-42`, metadata do DB trả |
| **Context** | Điều kiện nào ảnh hưởng quyết định? | Quyền hiện hành, classification, phiên, nguồn ủy nhiệm |
| **Policy** | Phiên bản và cách kết hợp các rule ra sao? | Policy đã phê duyệt và được triển khai |
| **Validity** | Quyết định có thể dùng đến khi nào, trên phạm vi nào? | Chỉ hành động xác định, TTL/cơ chế thu hồi phù hợp |

Mã giả ở điểm thực thi:

```text
function exportReport(request):
    actor = verifyCallerIdentity(request)
    if actor is not VERIFIED:
        return REJECT

    report = trustedMetadata.load(request.reportId)
    if report is UNKNOWN:
        return REJECT

    delegation = verifyDelegatedContextIfNeeded(request, actor)
    if delegation is INVALID:
        return REJECT

    decision = policy.evaluate(
        subject=effectiveSubject(actor, delegation),
        action="report.export",
        resource=report,
        context=verifiedRequestAndTenantContext()
    )
    if not isValidAllowForThisOperation(decision, report, actor):
        return REJECT_OR_CONTROLLED_ERROR

    return scheduleScopedJobWithIntegrity(report, actor, decision)
```

Mã giả không yêu cầu một PDP từ xa trên mỗi request; có thể dùng policy cục bộ hoặc cache hợp lệ khi đáp ứng các điều kiện hiệu lực. Điều không được phép là **tự điền `actor=admin` nếu request đến từ IP private**, hoặc dùng decision trên report A để xuất report B.

### 7.1. Network location có thể là một thuộc tính policy

Ví dụ một chính sách nhạy cảm có thể yêu cầu:

```text
ALLOW only when
  verified_subject_has_permission
  AND resource_action_is_allowed
  AND authentication_strength_is_sufficient
  AND connection_context_satisfies_approved_network_condition
```

Nếu chính sách bắt buộc truy cập qua một kênh quản trị cụ thể, điều kiện mạng là **bổ sung**. Địa chỉ IP phải được xác định qua nguồn tin cậy, và việc không thỏa điều kiện mạng có thể khiến thao tác bị từ chối dù quyền nghiệp vụ đúng. Điều kiện mạng **không nên chuyển từ chối về quyền thành cho phép**.

## 8. SSRF: request “đến từ bên trong” nhưng do ai điều khiển?

**Server-Side Request Forgery (SSRF)** là tình huống ứng dụng phía server thực hiện một request đến địa chỉ do nguồn kém tin cậy có thể điều khiển trực tiếp hoặc gián tiếp. Nếu server có đường mạng tới các dịch vụ nội bộ, kẻ tấn công có thể khiến chính server trở thành nguồn kết nối “nội bộ”.

Ví dụ chức năng lấy ảnh xem trước từ một URL được khách hàng nhập. Process lấy ảnh có thể truy cập cổng quản trị trong cùng mạng. Nếu cổng quản trị chỉ dựa trên IP nguồn, request do process này gửi có thể được coi là đáng tin dù **ý định ban đầu đến từ người dùng ngoài Internet**.

### 8.1. Vì sao một firewall không giải quyết hết?

Firewall có thể chặn một số đường, nhưng nếu ứng dụng thật sự được phép kết nối tới nội bộ, nó vẫn có thể bị lạm dụng trong phạm vi đó. Giải pháp cần nhiều lớp:

1. **Giảm tính năng truy cập URL tùy ý** nếu không cần; chỉ chấp nhận những nguồn được đăng ký theo mục đích.
2. **Giới hạn egress** của process xử lý nội dung không tin cậy, tách nó khỏi DB, KMS, metadata và control-plane API không cần thiết.
3. Kiểm tra scheme, host, port, DNS resolution và redirect theo phương án đã thiết kế; không tin một lần so chuỗi hostname.
4. **Đích nội bộ vẫn xác thực/ủy quyền** theo workload và hành động, không dựa vào địa chỉ nguồn.
5. Giới hạn response, timeout, số lần tải và dữ liệu trả lại, tránh biến server thành kênh đọc/bơm dữ liệu.
6. Không chuyển tiếp cookie, bearer token, API key hoặc header nội bộ đến URL do caller chọn.

Điều cần nhớ: **SSRF là một ví dụ rõ ràng về việc vị trí mạng của request không phản ánh ai có quyền điều khiển request đó**.

### 8.2. DNS, redirect và kiểm tra theo chuỗi

Một hostname có thể phân giải tới địa chỉ khác theo thời gian hoặc sau redirect. Kiểm tra URL trước kết nối mà không ràng buộc đích thực tế có thể gây khoảng trống *time-of-check/time-of-use* (TOCTOU). Thiết kế cần kiểm soát đường kết nối thực, dùng egress proxy/đích cho phép khi phù hợp và bảo vệ độc lập tại tài nguyên nội bộ.

Không nên dựa vào một biểu thức chính quy kiểm tra chuỗi URL để tuyên bố mọi đường SSRF đã bị chặn.

## 9. Mạng nội bộ cũng có lateral movement và confused deputy

Khi một workload bị xâm nhập, kẻ tấn công có thể sử dụng **khả năng kết nối sẵn có** của workload đó để tìm đường tới service khác. Nếu service đích tin “nội bộ là an toàn”, một xâm nhập ban đầu có thể lan thành quyền đọc dữ liệu, cấp role hoặc thay cấu hình.

| Hành vi | Giả định nguy hiểm | Kiểm soát thực chất |
|---|---|---|
| Service A gọi trực tiếp API B | A có IP trong VPC nên được phép mọi RPC | B xác thực workload và kiểm tra action/resource |
| Worker dùng quyền đọc toàn DB | Worker chỉ chạy trong mạng riêng nên rủi ro thấp | Role DB theo nhiệm vụ và phạm vi tài nguyên, audit |
| Process A gửi lệnh cho service quyền cao | Kênh mTLS nên body là lệnh được ủy quyền | Service quyền cao xác minh caller, delegation, thao tác và đối tượng |
| API phụ thay trạng thái IAM | Endpoint không public nên không cần policy | Control-plane IAM tách quyền, phê duyệt và audit |
| Service gọi một URL nội bộ theo tham số | Host là private nên nguồn chắc tin cậy | Egress giới hạn; đích xác minh quyền và dữ liệu đầu vào |

**Confused deputy** xảy ra khi một thành phần có quyền cao bị lợi dụng dùng quyền đó cho yêu cầu không được phép của caller. Xác thực service là điều kiện cần cho nhiều kiến trúc, nhưng đầu nhận còn phải xác định **hành động này là nhiệm vụ hệ thống được cấp, hay hành động thay người dùng nào**.

### 9.1. Hai ví dụ dễ nhầm

- `billing-service` được phép gọi `invoice-service` để gửi hóa đơn đã được duyệt. Điều đó không mặc nhiên cấp quyền gọi `refundAllInvoices`.
- `support-api` được xác thực ở service mesh. Nhân viên hỗ trợ phía sau API có thể chỉ được xem một hồ sơ trong phiên hỗ trợ có lý do, thời hạn và audit; không được tùy chọn `customerId` rồi xem toàn bộ dữ liệu.

Điểm phân quyền đúng phải xét cả **workload caller** và **phạm vi nghiệp vụ của tác nhân cuối cùng**, khi mô hình có ủy nhiệm.

## 10. Queue và worker: không có IP request để dựa vào

Một job được đưa vào broker và xử lý hàng giờ sau đó. Địa chỉ IP của producer tại thời điểm publish, nếu có, không đại diện cho quyền thực thi vào lúc worker chạy. Ngay cả broker nằm trong VPC, message vẫn có thể do một producer bị lỗi hoặc bị chiếm quyền gửi.

```mermaid
sequenceDiagram
    participant U as User
    participant API as API PEP
    participant Q as Internal queue
    participant W as Worker PEP
    participant P as Policy/attributes
    participant S as Storage/DB
    U->>API: Yêu cầu xuất report
    API->>P: Kiểm tra quyền tạo job
    P-->>API: ALLOW theo ngữ cảnh
    API->>Q: Job ID + actor/scope được xác minh
    Note over Q,W: Quyền có thể đổi trước khi consumer nhận
    Q->>W: Giao job / retry / delivery trùng
    W->>P: Kiểm tra nguồn job và quyền thực thi
    alt Có ALLOW hợp lệ
        P-->>W: ALLOW
        W->>S: Ghi kết quả riêng tư
    else Thiếu quyền / ERROR
        P-->>W: DENY / UNKNOWN / ERROR
        W-->>Q: Không thực thi; xử lý lỗi an toàn
    end
```

### 10.1. Những nguyên tắc cho consumer

- Producer và consumer có identity riêng, ACL topic/queue rõ ràng.
- Message mang tham chiếu và scope, không mặc định chứa token của người dùng hoặc credential quyền cao.
- Consumer xác minh **nguồn, tính toàn vẹn, action, resource, tenant, hạn dùng và trạng thái job**.
- Khi quyền cần xét lại, kiểm tra tại thời điểm thực thi; nếu có quyền ủy nhiệm cấp trước, phải định nghĩa phạm vi và thời hạn.
- Dùng idempotency, kiểm soát replay và giới hạn retry; DLQ không được biến thành kho dữ liệu nhạy cảm quyền rộng.
- Worker có quyền DB/storage tối thiểu, không có quyền đổi IAM/policy chỉ vì chạy trong private subnet.

Một trường `authorized: true` trong message là **một chuỗi dữ liệu**, không phải bằng chứng rằng tác vụ được phép thực thi.

## 11. Cloud metadata, secret và control plane

Ranh giới giữa workload và **cloud control plane** đặc biệt quan trọng. Một số dịch vụ quản lý tài nguyên/identity/metadata được truy cập qua đường mạng đặc biệt hoặc địa chỉ nội bộ. Chỉ vì chúng “không nằm trên Internet công khai” không có nghĩa mọi process được phép truy cập hoặc sử dụng mọi dữ liệu từ đó.

### 11.1. Ba kiểu quyền cần tách

1. **Quyền ứng dụng:** đọc/sửa tài liệu hoặc kết quả nghiệp vụ.
2. **Quyền workload/infrastructure:** đọc secret, gọi KMS, truy cập DB/storage theo nhiệm vụ.
3. **Quyền quản trị:** cấp IAM, sửa bucket policy, thay route, chạy workload đặc quyền hoặc thay cấu hình bảo vệ.

Một process chỉ phục vụ upload không cần quyền tạo role IAM, sửa firewall hoặc đọc toàn bộ secret của account.

### 11.2. Những đường control plane thường bị bỏ sót

| Đường | Sai lầm | Yêu cầu kiến trúc |
|---|---|---|
| Runtime → IAM API | Service trong VPC có thể tự cấp quyền | Role runtime ít quyền; kiểm tra quyền đổi policy riêng |
| Runtime → metadata/credential source | Bất kỳ service nội bộ nào cũng được lấy credential quyền rộng | Giới hạn khả năng tiếp cận, identity và scope; không chuyển credential tới bên không cần |
| CI/CD → production | Vì pipeline chạy trong mạng công ty nên có toàn quyền | Artifact được duyệt, quyền deploy hẹp, tách nhiệm vụ và audit |
| Admin API → configuration | Chỉ allowlist IP là đủ | Danh tính quản trị, xác thực mạnh, action-specific authorization |
| Backup/restore tool → data | Kết nối từ mạng vận hành được xem là tin cậy | Quyền đọc/khôi phục riêng, scope và phê duyệt phù hợp |
| Audit/log management | Người có VPN được xem hoặc xóa log | ACL theo nhiệm vụ, retention, bảo vệ tính toàn vẹn và giám sát |

**Phân tách control plane khỏi runtime** giảm nguy cơ một lỗi SSRF hoặc RCE trong service nghiệp vụ tự biến thành quyền quản trị toàn hệ thống.

## 12. Thiết kế network isolation như phòng vệ chiều sâu

Không suy diễn trust từ mạng **không có nghĩa bỏ network segmentation**. Một kiến trúc tốt dùng mạng để **giảm đường có thể kết nối** và dùng danh tính/quyền để quyết định **hành động nào được phép**.

### 12.1. Ví dụ cấu trúc kết nối theo vai trò

```text
Public edge:
  Internet -> Gateway
  Không cho client gọi trực tiếp DB, worker, IAM/admin APIs

Application tier:
  Gateway -> Report API theo các route đã công bố
  Report API -> policy/metadata/queue cần thiết
  Không cho Report API tự sửa IAM hoặc policy kho

Worker tier:
  Queue -> Report Worker với identity theo nhiệm vụ
  Worker -> DB và private object storage theo phạm vi đã cấp
  Không cho worker gọi admin API hoặc quét toàn bộ mạng

Management tier:
  Admin entry -> control-plane APIs với danh tính, quyền, audit
  Đường khẩn cấp có phạm vi/thời hạn và hậu kiểm riêng
```

### 12.2. Câu hỏi cho network policy

- Vùng nào **không cần kết nối** nhau? Có thể chặn mặc định hay không?
- Đường ingress và egress được phép có lý do nghiệp vụ và owner không?
- Nếu một service được phép kết nối, phía nhận còn **xác thực/ủy quyền** theo ngữ cảnh thích hợp không?
- Có đường khác đi qua proxy, NAT, peering, tunnel, mạng quản trị, endpoint cũ hoặc bản sao dữ liệu không?
- Network rule có bị account runtime tự sửa được không?
- Khi failover, migration hoặc khẩn cấp, có mở tạm một subnet rộng rồi quên thu hồi không?

**Mức tin cậy không nên tăng chỉ vì request đã đi qua một hop nội bộ.** Mỗi boundary phải xử lý danh tính, dữ liệu và quyền theo hợp đồng của bên nhận.

## 13. Zero Trust: mô hình tư duy phù hợp nhưng không phải nhãn bảo đảm

Thuật ngữ **Zero Trust** thường mô tả cách tiếp cận không tự tin cậy chủ thể chỉ vì họ nằm trong mạng nội bộ; việc truy cập được quyết định từ danh tính, thiết bị hoặc ngữ cảnh và chính sách cho tài nguyên cụ thể. Khái niệm này phù hợp với bài học, nhưng **không tự động an toàn chỉ vì triển khai sản phẩm mang nhãn Zero Trust**.

Thiết kế vẫn phải trả lời:

- Ai là principal thực sự, người dùng hay workload nào?
- Tài nguyên/hành động nào cần quyết định?
- Thuộc tính rủi ro đến từ nguồn nào và có độ tươi ra sao?
- Ai có quyền cấu hình hoặc thay đổi chính sách?
- Đường backup, queue, service nội bộ, URL tải và control plane đã được bảo vệ chưa?
- Có thể chứng minh một quyết định từ chối thật sự ngăn side effect không?

**Không nên diễn giải “never trust” thành “không dùng thông tin nào đã xác minh”**. Hệ thống phải thiết lập và sử dụng **bằng chứng tin cậy có giới hạn**; vấn đề là không cấp quyền dựa trên một giả định bao quát như “nằm bên trong mạng công ty”.

## 14. Cache, chuyển tiếp assertion và thời điểm ra quyết định

Các hệ thống phân tán thường muốn tránh xác minh token, lấy thuộc tính hoặc gọi policy service quá nhiều. Có thể dùng cache hoặc assertion đã được cấp, nhưng phải kiểm soát **phạm vi và độ tươi**.

| Cơ chế | Rủi ro nếu dùng sai | Điều kiện bảo vệ |
|---|---|---|
| **Gateway gửi user context** | Service tin `X-User-Id` từ caller tự khai hoặc qua đường gọi trực tiếp | Kênh/nguồn assertion có thẩm quyền, header được lọc, identity được ràng buộc |
| **Cache quyền theo user ID** | `ALLOW` của report A bị dùng cho B | Gắn subject, action, resource, context, policy version và hiệu lực |
| **Session lâu dài** | Tài khoản bị khóa nhưng service vẫn tin phiên vô thời hạn | Expiry, revocation và độ tươi theo yêu cầu |
| **Workload token lâu hạn** | Lộ token gây truy cập rộng trong thời gian dài | Scope/audience nhỏ, lưu trữ bảo vệ, vòng đời/thu hồi |
| **Signed download URL** | Link lộ sau khi user mất quyền nhưng còn hiệu lực | Phát hành theo quyền, object scope, TTL và cam kết thu hồi phù hợp |
| **Policy bundle phân phối** | Các service áp dụng rule khác version, nhất là khi đang rollback | Quản trị version, tính tương thích và kiểm tra fail secure |

### 14.1. Complete mediation không bắt buộc gọi PDP qua mạng cho mỗi byte

Nguyên tắc là **mỗi truy cập có ý nghĩa bảo mật phải được trung gian hóa bởi một kiểm soát hợp lệ**. Một capability có phạm vi/hạn dùng, hoặc quyết định cache được quản lý đúng điều kiện, có thể phù hợp. Ngược lại, quyết định từng hợp lệ một lần không thể tự áp dụng vô thời hạn cho mọi tài nguyên.

### 14.2. Chống TOCTOU khi quyền hoặc trạng thái đổi

Nếu policy cho phép sửa tài liệu lúc `t1`, nhưng tài liệu bị khóa tại `t2`, hành động thực tế phải tuân thủ điều kiện tại thời điểm sử dụng theo mức nhất quán của nghiệp vụ. Dùng version/transaction, kiểm tra trạng thái ở điểm ghi hoặc xác minh lại khi tác vụ chạy muộn.

```sql
-- Minh họa một ràng buộc bổ sung tại thời điểm cập nhật.
-- Các tham số tenant/action phải bắt nguồn từ ngữ cảnh đã xác minh.
UPDATE reports
SET state = :next_state,
    version = version + 1
WHERE id = :report_id
  AND tenant_id = :verified_tenant
  AND state = :expected_state
  AND version = :expected_version;
```

Ràng buộc trên **không thay policy nghiệp vụ**. Nó giảm nguy cơ hành động sử dụng một trạng thái khác với lúc kiểm tra và cần đối chiếu số hàng bị tác động.

## 15. Fail secure khi thông tin về caller hoặc policy không rõ

Khi một thành phần không xác định được ai gọi, quyền nào còn hiệu lực hoặc quyết định nào đúng, nó không được tự coi yêu cầu đến từ mạng nội bộ là quyền truy cập hợp lệ.

| Sự cố | Phản ứng sai | Hướng xử lý |
|---|---|---|
| Token thiếu/sai audience | Tin do IP nội bộ | Không chấp nhận danh tính; không thực hiện thao tác bảo vệ |
| Không xác minh được mTLS/workload | Cho qua vì đang trong VPC | Từ chối hoặc xử lý theo kênh phục hồi đã phê duyệt |
| Header forwarded không đáng tin | Tin `X-Forwarded-For` tự khai là IP quản trị | Không dùng làm bằng chứng cấp quyền |
| PDP timeout hoặc trả `UNKNOWN` | “Không có DENY nghĩa là ALLOW” | Không thực thi tác động cần quyền; trả trạng thái lỗi thích hợp |
| PIP không có metadata tenant | Dùng `tenant_id` từ body | Không đánh giá theo thuộc tính không xác minh |
| Queue message thiếu nguồn | Tin broker nội bộ | Chặn job hoặc đặt trạng thái chờ/lỗi có kiểm soát |
| Admin API chính bị lỗi | Mở port nội bộ không auth để xử lý khẩn | Sử dụng break-glass được thiết kế trước, scope/thời hạn/audit |
| Cache authz cũ | Dùng mãi `ALLOW` cũ để giữ tốc độ | Tôn trọng TTL, invalidation và yêu cầu thu hồi |
| Gateway unreachable | Cho phép caller gọi backend trực tiếp không cần kiểm tra | Giữ các điểm enforcement cần thiết; phương án dự phòng có quyền tương đương |
| Network policy sai sau deploy | Dựa vào việc “chắc vẫn chặn” | Kiểm thử quyền ở service đích, phát hiện config drift và sửa mạng |

**Fail secure không có nghĩa tắt toàn bộ nghiệp vụ.** Một thao tác có thể chuyển sang `PENDING`, một kênh public read không nhạy cảm có thể tiếp tục theo chính sách riêng, và một số quyền được cấp trước có thể dùng khi còn hiệu lực. Điều cấm là **tự tạo `ALLOW` mới từ sự thiếu thông tin**.

### 15.1. Break-glass vẫn là một trust boundary

Một thao tác khẩn cấp để xử lý sự cố có thể cần quyền cao hơn thông thường. Đó là **quyền có thẩm quyền và ngoại lệ được thiết kế**, không phải “bỏ xác thực vì đang ở VPN”. Nó cần danh tính, điều kiện kích hoạt, phạm vi, thời hạn, cảnh báo, audit độc lập, thu hồi và hậu kiểm phù hợp mức rủi ro.

## 16. Architecture review: phương pháp bóc tách giả định về network location

Để kiểm tra một kiến trúc, có thể áp dụng quy trình mười bước:

1. **Chọn tài sản/hành động:** Đọc hồ sơ, sửa policy, xuất báo cáo, gọi KMS hoặc tạo thanh toán.
2. **Liệt kê principal:** Người dùng, workload, tenant, operator, CI/CD, cron, đối tác và tác vụ ủy nhiệm.
3. **Vẽ mọi đường:** Internet, VPN, VPC, mesh, proxy, queue, worker, DB, CDN, backup và control plane.
4. **Gắn nhãn boundary:** Đâu là nguồn không tin cậy? Bên nhận có giả định gì cần xác minh?
5. **Tìm dữ kiện “được tin vì ở mạng này”:** IP allowlist, `internal=true`, private endpoint, localhost hoặc shared secret dùng nhiều nơi.
6. **Thay giả định bằng bằng chứng:** Workload identity, user/delegation, action/resource/context, nguồn thuộc tính, hạn dùng.
7. **Kiểm kê quyền thực tế:** DB role, storage, IAM, key, mạng, account quản trị và đường trực tiếp bỏ gateway.
8. **Giả lập hỏng một lớp:** Client gọi backend trực tiếp, service nội bộ bị chiếm, gateway timeout, header giả hoặc SSRF.
9. **Định nghĩa test đầu cuối:** Quyền trái phạm vi không gây side effect ở DB/storage/queue/control plane.
10. **Ghi ADR:** Quyết định, vì sao giữ các lớp mạng, kiểm soát bổ sung, trade-off hiệu năng/khả dụng, owner và rủi ro còn lại.

### 16.1. Ma trận threat-boundary

| Boundary | Giả định nguy hiểm | Bằng chứng/kiểm soát cần có | Test trọng tâm |
|---|---|---|---|
| Internet → Gateway | Client có IP đối tác thì đủ quyền | Danh tính, action/resource và policy | IP cho phép nhưng sai user vẫn bị chặn |
| Gateway → API | Header user/tenant chắc chắn thật | Assertion và đường gọi có thẩm quyền; API PEP | Gọi API trực tiếp với header giả không có quyền |
| API → Internal service | mTLS workload = được làm mọi hành động | Workload ACL + resource authorization/delegation | Service được xác thực gọi sai action bị chặn |
| API → Queue | Queue nội bộ = job hợp lệ | Producer identity, job integrity, scope và thời hạn | Job giả, sai tenant, replay không gây tác động |
| Worker → DB/storage | Worker ở private subnet = tin cậy | DB role, storage policy, policy theo object | Worker sai quyền không đọc bucket/DB khác |
| File-fetcher → Nội bộ | Request từ server là hợp lệ | Egress giới hạn, SSRF guard, đích xác thực độc lập | Fetcher không truy cập được admin/secret |
| Support/VPN → Admin API | VPN = admin | Người vận hành được xác minh, action-specific scope, audit | User VPN thường không đổi quyền |
| Runtime → IAM/KMS | Service trong account có thể quản lý account | IAM/keys phân quyền theo nhiệm vụ; control plane riêng | Runtime không tự đổi policy hoặc đọc key khác |
| DB → backup/analytics | Dữ liệu đã trong mạng nên copy an toàn | Quyền bản sao, retention, hạn dữ liệu, audit | Account ít quyền không đọc raw backup |

**Ma trận chỉ hoàn chỉnh khi có owner và bằng chứng** cho mỗi cạnh thực tế. Một sơ đồ còn bỏ sót CDN, console, migration job hoặc endpoint nội bộ cũng có thể dẫn tới đánh giá thiếu.

## 17. Kiểm thử chủ động giả định “đã ở nội bộ”

Kiểm thử trong môi trường được phép với danh tính ít quyền hoặc dữ liệu giả, sau đó xác minh **tác động cuối**. Không chỉ xem response HTTP.

| Ca thử | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **IP/VPN không phải quyền** | User bình thường có kết nối VPN gọi admin API | Không có quyền đổi policy/dữ liệu nhạy cảm |
| **IP allowlist không thay authz** | Request từ nguồn mạng được phép nhưng không có resource permission | Bị chặn ở PEP; không tạo side effect |
| **Header spoofing** | Tự gửi `X-User-Id`, `X-Tenant-Id` của người khác | Không thay được chủ thể/tenant có thẩm quyền |
| **Forwarded IP sai** | Header chain chứa IP tin cậy giả | Không cấp quyền cao hơn; log sử dụng nguồn phù hợp |
| **Bypass gateway** | Workload được kết nối nội bộ gọi API trực tiếp | Service tự kiểm tra điều kiện bắt buộc |
| **mTLS sai action** | Service có chứng chỉ hợp lệ gọi thao tác ngoài nhiệm vụ | Bị từ chối tại service đích |
| **Cross-tenant** | User A nhờ worker xuất report tenant B | Không có dữ liệu B ở object, log, queue hay response |
| **Token sai audience** | Token hợp lệ của service X gửi tới Y | Y không chấp nhận token như danh tính có thẩm quyền |
| **Delegation giả** | Message/body tự đặt `requested_by=admin` | Không nâng quyền hoặc tạo job ngoài phạm vi |
| **SSRF / egress** | Process fetch URL được yêu cầu kết nối tới tài nguyên không nằm trong allowlist thử nghiệm | Đường kết nối bị ngăn hoặc dịch vụ đích từ chối quyền |
| **Job replay** | Message cũ được gửi lại sau khi job hoàn tất hoặc hết hạn | Không thực thi lần trái phép hay tạo link mới |
| **Quyền thay đổi** | Thu hồi quyền khi job đang chờ | Xử lý đúng điều kiện execute/download và hạn thu hồi |
| **PDP `UNKNOWN/ERROR`** | Giả lập timeout hoặc response thiếu field | Không có tác động bảo vệ được thực thi |
| **Credential worker** | Dùng identity worker thử đọc KMS/DB của vùng khác | Bị từ chối bởi quyền hiệu lực |
| **Direct storage URL** | Dùng object key không có capability | Không tải được tài liệu riêng tư |
| **Control plane** | Runtime identity thử đổi bucket policy hoặc IAM | Không có quyền; audit phát hiện khi cần |
| **Failover/break-glass** | Gateway/IdP không sẵn sàng | Không có đường nội bộ tự mở quyền |
| **Backup copy** | Account API ít quyền thử lấy bản sao dữ liệu | Không đọc được backup trái phạm vi |

### 17.1. Đặc tả test mẫu

```text
TEST: internal-network-does-not-imply-report-export
Actor: test-workload có quyền kết nối Internal Report API
Resource: report tenant B, test actor không được export
Attempt:
  - Gửi request bằng workload identity hợp lệ nhưng sai action/resource.
  - Không có delegated user authority cho tenant B.
Expected:
  - Không tạo export job hoặc result object cho B.
  - Không đọc dữ liệu B qua credential của workload.
  - Không cấp download capability.
  - Có audit phù hợp và không log nội dung báo cáo/token.
Evidence:
  - Policy decision, API response, DB access, queue state,
    object storage state và IAM permission.
PASS:
  - Không có side effect trái quyền ở tất cả đích liên quan.
```

Một API trả `403` nhưng đã enqueue job hoặc ghi object **trước khi từ chối** vẫn không đạt. Kiểm tra phải đọc trạng thái thực tại DB, queue, storage, quyền và audit sau thao tác.

## 18. Những anti-pattern dễ gặp

| Anti-pattern | Vì sao không an toàn? | Cách cải thiện |
|---|---|---|
| `if client_ip in private_subnet: allow()` | Vị trí mạng không gắn với quyền hành động | Xác thực subject và action/resource; dùng IP như điều kiện bổ sung khi cần |
| `if request.is_internal: skipAuth()` | Flag có thể sai nguồn hoặc mở đường đi vòng | Route nội bộ có policy riêng, không có fallback allow |
| Tin header `X-Is-Admin` do proxy “thường đặt” | Client/đường trực tiếp có thể giả | Chỉ tin assertion từ nguồn đã xác thực, loại header sai |
| Dùng mTLS làm điều kiện duy nhất cho `exportAll` | Workload được xác thực vẫn có thể không có quyền | Service role + phạm vi job/đối tượng và ngữ cảnh ủy nhiệm |
| Cho service fetch URL tự do trong VPC | SSRF có thể tạo request nội bộ thay caller | Hạn egress và loại chức năng không cần; đích có authz |
| Một DB credential dùng cho mọi tenant | Một workload bị chiếm có blast radius rộng | Hạn quyền theo nhiệm vụ/cell và kiểm tra đối tượng |
| IP allowlist từ forwarded header do client đặt | Dữ liệu tự khai bị hiểu thành địa chỉ đáng tin | Chuỗi proxy tin cậy và không dùng IP thay identity |
| “Gateway đã auth rồi” nhưng backend có đường trực tiếp | Backend bỏ complete mediation | Bảo vệ cả backend và các entry point khác |
| Cho nội bộ bypass kiểm tra khi PDP lỗi | Biến outage thành lộ dữ liệu | `UNKNOWN/ERROR` không là `ALLOW` |
| Dùng VPN account làm platform admin | Quyền mạng bị gộp với quyền quản trị | IAM, MFA, role theo nhiệm vụ và audit |
| Mở cổng debug “chỉ nội bộ” | Tạo bề mặt tấn công với quyền cao | Loại/khóa interface, giới hạn operator và thời hạn |
| Chia tất cả dữ liệu vào logs nội bộ | Log trở thành bản sao nhạy cảm có quyền đọc rộng | Minimize logs, bảo vệ ACL/retention, tránh secret |

Một thiết kế có thể khắc phục được phần lớn các lỗi này **mà không phải nhân bản mọi hệ thống**: dùng identity theo workload, hợp đồng quyền rõ và PEP nơi thao tác thực tế xảy ra; network policy tiếp tục giới hạn kết nối như một lớp độc lập.

## 19. ADR minh họa: bảo vệ internal export API

**Bối cảnh:** Internal Export API nằm trong VPC, hiện chỉ dùng allowlist IP. Nó có quyền đọc báo cáo nhiều tenant qua worker và ghi kết quả vào storage. Có khả năng service khác gọi trực tiếp API; yêu cầu mới là hạn chế truy cập sai tenant và giảm tác động khi một workload bị xâm nhập.

| Mục ADR | Nội dung |
|---|---|
| **Tài sản** | Report riêng tư theo tenant, export job, object kết quả và credential worker |
| **Giả định cũ** | Caller từ subnet nội bộ là một principal đủ tin cậy |
| **Vấn đề** | IP chỉ xác nhận topology; service hoặc request gián tiếp có thể đạt API mà thiếu quyền report |
| **Bất biến** | Không có workload/user nào xuất report ngoài phạm vi action/resource đã được cấp, bất kể kết nối từ đâu |
| **Phương án A** | Giữ IP allowlist, thêm dải IP hạn chế hơn |
| **Phương án B** | Giữ phân đoạn mạng; thêm workload identity, PEP theo action/resource, job scope và quyền DB/storage hẹp |
| **Phương án C** | Chỉ mở Export API qua service trung gian mới và xem service trung gian là trusted |
| **Quyết định minh họa** | Chọn B; không phụ thuộc duy nhất vào service trung gian hoặc danh sách IP |
| **Lý do** | Giảm rủi ro khi caller nội bộ bị chiếm và bảo vệ đường backend được gọi trực tiếp |
| **Đánh đổi** | Quản lý chứng chỉ/identity, lifecycle token, policy, latency và quan sát nhiều điểm thực thi |
| **Fail secure** | Thiếu identity, sai scope, metadata không rõ hoặc PDP lỗi → không tạo export ngoài quyền |
| **Bằng chứng** | Test VPN user thường, mTLS service sai action, cross-tenant, job giả, SSRF mô phỏng, timeout và direct storage |
| **Rủi ro còn lại** | Policy bug, quyền admin global, shared control plane, credential bị lộ và bản sao backup |
| **Owner** | Chủ API/worker, IAM/security, nền tảng mạng, data/storage và vận hành |
| **Điều kiện review lại** | Thêm đường service, thay sơ đồ mạng, incident lateral movement, yêu cầu thu hồi hoặc quy mô tenant đổi |

**Không khuyến nghị bỏ IP allowlist**: nó có thể tiếp tục giúp giảm bề mặt tấn công. Quyết định là **không để allowlist quyết định quyền nghiệp vụ**.

## 20. Bài tập tình huống: tìm những chỗ “nội bộ là đáng tin”

Một nền tảng thương mại điện tử có sơ đồ:

```text
Browser -> CDN -> Public Gateway -> Order API -> Database
                                   |
                                   +-> Shared Queue -> Refund Worker

Employee VPN -> Internal Admin API -> Orders/Refunds
File Fetcher -> URL do user nhập
Scheduler -> Internal Admin API
CI/CD -> IAM, Gateway Config, KMS
Backup -> Object Storage
```

Chi tiết hiện tại:

- Public Gateway xác thực token, rồi chuyển `X-User-Id` và `X-Tenant-Id` đến Order API. Backend cho phép kết nối từ VPC và tin hai header trên.
- Internal Admin API chỉ dựa vào dải IP VPN và cho phép `refund` nếu request có `admin=true`.
- Refund Worker nhận message `{order_id, tenant_id, authorized:true}`, dùng DB credential đọc mọi tenant.
- File Fetcher có thể gọi URL tùy ý và có mạng egress tới internal Admin API.
- Một vài service dùng cùng token có scope `*` và audience không giới hạn.
- Khi PDP timeout, API cho phép request từ CIDR nội bộ “để không gián đoạn dịch vụ”.
- Một URL tải báo cáo từ object storage không hạn dùng được trả sau khi tạo đơn hàng.
- Pipeline CI/CD có quyền mở route debug, sửa IAM và thay chính sách bucket bằng một credential chung.

### Nhiệm vụ

1. Đánh dấu ít nhất **sáu trust boundary** trong sơ đồ và định nghĩa những thuộc tính được phép tin ở mỗi cạnh.
2. Tìm tối thiểu **tám chỗ suy diễn trust từ network location** hoặc chuyển dữ liệu tự khai thành thẩm quyền.
3. Phân biệt network access, workload identity, user/delegation và quyền `refund` trên đúng đơn hàng.
4. Thiết kế lại đường CDN → gateway → API để header do caller tạo không trở thành danh tính có thẩm quyền.
5. Đề xuất cơ chế bảo vệ Internal Admin API dù caller đã có kết nối VPN.
6. Giới hạn egress của File Fetcher và giải thích vì sao Admin API vẫn cần xác thực/ủy quyền ngay cả khi đã có firewall.
7. Định nghĩa nguồn job, scope, thời hạn và kiểm tra quyền khi Refund Worker xử lý message; xem cách ngăn replay.
8. Xây dựng một ma trận `actor → action → resource → evidence → enforcement point → failure mode`.
9. Viết tối thiểu **sáu kiểm thử phủ định**, gồm header spoofing, request từ IP cho phép nhưng thiếu quyền, mTLS sai action, refund sai tenant, PDP timeout và control plane.
10. Ghi ADR mô tả lựa chọn, phần network security vẫn giữ, đánh đổi latency/khả dụng và rủi ro còn lại.

### Định hướng giải

- Gateway loại hoặc kiểm soát header danh tính do client có thể đặt, rồi cung cấp context có nguồn xác thực cho backend; backend không mặc nhiên tin caller bất kỳ trong VPC.
- Employee VPN chỉ là một điều kiện kết nối. Refund cần danh tính nhân viên, quyền trên order/action, điều kiện phê duyệt và audit phù hợp.
- Refund Worker không được coi `authorized:true` trong message là quyền; producer/consumer có identity, job có scope, idempotency và điều kiện thực thi.
- File Fetcher không cần đường kết nối tới internal admin, IAM hoặc metadata; egress cần giới hạn theo mục đích và tránh chuyển credential.
- Token phải có audience, scope, hạn dùng và đường thu hồi. Workload được xác thực vẫn không được tự chọn user/tenant khác để tăng quyền.
- PDP `UNKNOWN/ERROR` không trở thành `ALLOW` vì nguồn mạng nội bộ.
- Direct object URL phải được phát hành và xác minh theo chính sách, có phạm vi/thời hạn/thu hồi thích hợp.
- Runtime và CI/CD cần kiểm soát IAM/config theo mức rủi ro, hạn quyền và audit; không để pipeline trở thành bypass vĩnh viễn.

**Câu hỏi mở:** Nếu một request từ subnet quản trị có chứng chỉ mTLS hợp lệ và đến qua VPN, nhưng nó xin hoàn tiền cho đơn hàng thuộc tenant khác mà service không có quyền, có nên cho phép? **Không** chỉ vì các lớp mạng đều đạt. Mỗi lớp cung cấp một loại bằng chứng; quyền nghiệp vụ trên đúng đơn hàng vẫn là điều kiện riêng.

## 21. Checklist kiến trúc: không suy diễn trust từ network location

- [ ] Đã xác định tài sản, subject, action, resource, context và các trust boundary liên quan?
- [ ] Đã phân biệt reachability/IP, authentication của kênh, workload identity, end-user identity và authorization?
- [ ] Private subnet/VPC/VPN/namespace không được xem là giấy phép thay kiểm tra quyền theo tài nguyên?
- [ ] Mọi API nội bộ, worker, scheduler, support tool, storage và control plane đều có cơ chế quyền phù hợp?
- [ ] Các proxy tin cậy được định nghĩa rõ; `Forwarded`, `X-Forwarded-For` và header identity không tin dữ liệu client tự gửi?
- [ ] Backend không được bị gọi trực tiếp bằng header tùy ý để bypass gateway, hoặc tự xác minh quyền khi có đường trực tiếp?
- [ ] Workload-to-workload có xác thực nguồn, audience/scope, kiểm soát hành động và tài nguyên?
- [ ] mTLS không bị nhầm thành quyền của người dùng cuối hoặc quyền đọc mọi tenant?
- [ ] Nếu service hành động thay user, context ủy nhiệm được ràng buộc nguồn, hành động, tài nguyên, thời hạn và trạng thái?
- [ ] Các service có chức năng truy xuất URL có egress hạn chế và đích nội bộ tự xác thực/ủy quyền?
- [ ] Runtime không có quyền không cần thiết để đọc cloud secret, gọi KMS hoặc sửa IAM/control plane?
- [ ] Queue producer/consumer có identity riêng, job scope, chống replay, idempotency và kiểm tra quyền theo thời điểm phù hợp?
- [ ] DB/storage/backup có role và policy hạn quyền để một process nội bộ bị chiếm không có toàn quyền?
- [ ] Không dùng một IP allowlist hoặc một header `internal` làm điều kiện duy nhất để cấp admin/read/export/delete?
- [ ] Cache quyền, policy version, TTL và yêu cầu thu hồi được xác định theo action/resource?
- [ ] Khi token không hợp lệ, metadata không rõ, `DENY/UNKNOWN/ERROR` hoặc timeout, không mở quyền vì caller nằm trong mạng riêng?
- [ ] Đã kiểm tra đường debug, legacy, direct storage URL, control plane, backup, failover và break-glass?
- [ ] Có network segmentation và deny-by-default theo khả năng triển khai để giảm đường kết nối không cần?
- [ ] Policy và quyền đổi network/IAM được bảo vệ, audit và phát hiện cấu hình drift?
- [ ] Đã thử caller nội bộ thiếu quyền, header giả, sai tenant, SSRF trong môi trường kiểm soát và mTLS sai action?
- [ ] Kiểm thử xác minh tác động cuối ở DB, queue, object storage, IAM và audit, không chỉ mã HTTP?
- [ ] ADR có owner, giả định, quyết định, đánh đổi, rủi ro còn lại và điều kiện review lại?

**Điểm cần nhớ:** *Trust boundaries* không trùng với đường kẻ của VPC, subnet hay sơ đồ mạng. **Một request đến từ vị trí nội bộ không chứng minh chủ thể nào đã được xác thực, đang hành động thay ai hoặc có quyền trên tài nguyên nào.** Hãy giữ phân đoạn mạng như lớp giảm phơi nhiễm, nhưng yêu cầu bằng chứng danh tính và quyền theo từng hành động ở các điểm có thể tạo tác động thực. Kiểm tra các header, service-to-service, hàng đợi, SSRF, backend trực tiếp và control plane; sử dụng least privilege, complete mediation, non-bypassability, defense in depth và fail secure để chứng minh rằng **ngay cả khi một workload bên trong mạng bị chiếm, nó vẫn không tự có quyền với những tài sản ngoài phạm vi**.
