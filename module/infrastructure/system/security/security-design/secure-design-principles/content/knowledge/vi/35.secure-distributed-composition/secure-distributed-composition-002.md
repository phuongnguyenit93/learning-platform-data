# Trust không tăng chỉ vì cùng tổ chức

Khi hai hệ thống do cùng một tổ chức phát triển, có chung tên miền, cùng chạy trong mạng nội bộ hoặc sử dụng một nền tảng cloud, nhóm kỹ thuật thường có xu hướng xem chúng là “đáng tin cậy”. Từ đó nảy sinh những quyết định nguy hiểm: bỏ kiểm tra danh tính giữa microservice, cho phép mọi workload trong cluster gọi API quản trị, dùng một service account cho nhiều nhóm hoặc chuyển tiếp quyền người dùng mà không giới hạn phạm vi.

**Trust không tăng chỉ vì cùng tổ chức** có nghĩa là quan hệ sở hữu hoặc quản trị chung **không tự tạo ra** bằng chứng rằng một chủ thể, thành phần, thông điệp hay dữ liệu đủ điều kiện được tin cho một hành động cụ thể. Trust cần được thiết lập bằng **xác minh danh tính, chứng minh nguồn gốc, kiểm tra quyền, mục đích, ngữ cảnh, trạng thái hiện hành và phạm vi tài nguyên**. Trong hệ thống phân tán, kiểm soát phải có hiệu lực qua mỗi ranh giới có thể bị tác động.

Bài thuộc chương **Secure distributed composition** của module **Security Design – Secure Design Principles**. Khi kết hợp nhiều service, team, tài khoản cloud, môi trường triển khai và đối tác, cần áp dụng **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ hệ thống**, xác định **ranh giới tin cậy** và **giảm bề mặt tấn công** trước khi triển khai.

> Cùng tổ chức là thông tin về quyền sở hữu, không phải một credential; cùng mạng là thông tin về vị trí kết nối, không phải một quyết định phân quyền; cùng cluster không chứng minh một workload được phép truy cập mọi tenant, mọi dữ liệu hoặc mọi API.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao ownership, môi trường nội bộ, tên miền, network zone hoặc cloud account không tự quyết định mức trust.
2. Phân biệt **identity**, **authentication**, **authorization**, **attestation**, **delegation**, **purpose**, **scope** và **trust boundary**.
3. Phân tích đường gọi xuyên service và xác định các điểm cần kiểm tra lại danh tính, quyền và ngữ cảnh.
4. Thiết kế chính sách theo **least privilege** cho workload, con người và các luồng dữ liệu dù thuộc cùng tổ chức.
5. Ngăn những lỗi điển hình như **lateral movement**, **confused deputy**, header spoofing, token forwarding sai audience và cross-tenant data exposure.
6. Thiết kế cơ chế truyền danh tính, ủy quyền và dữ liệu có nguồn gốc đáng tin qua gateway, API, queue, worker và storage.
7. Xây dựng mô hình Zero Trust thực dụng: xác minh rõ ràng, giới hạn quyền và giả định có thành phần bị xâm nhập.
8. Kiểm thử trust boundary bằng các trường hợp tiêu cực, fault injection và policy-as-code.
9. Thiết kế audit, giám sát, revocation và response khi một service nội bộ bị chiếm quyền.
10. Đánh giá kiến trúc phân tán và nêu được giới hạn những điều thật sự đã chứng minh.

**Ví dụ xuyên suốt:** một nền tảng học trực tuyến do một công ty vận hành có Learning API, Billing Service, Identity Service, Analytics Worker và Admin Support Portal. Các service nằm trong cùng hệ thống Kubernetes nhưng thuộc nhóm vận hành khác nhau và xử lý dữ liệu với mức nhạy cảm khác nhau. Câu hỏi là: liệu việc chúng cùng thuộc một công ty và cùng cluster có đủ để cho Analytics Worker đọc dữ liệu thanh toán hoặc cho Support Portal truy cập thông tin mọi tenant?

Câu trả lời là **không**, trừ khi có những chính sách, danh tính và điều kiện ủy quyền cụ thể đáp ứng đúng hành động đó.

## 2. Trust không phải là một nhãn toàn cục

Một hệ thống không đơn giản chia thành “bên trong đáng tin” và “bên ngoài không đáng tin”. Sự tin cậy thường là **quan hệ có điều kiện giữa một chủ thể và một hành động trên một tài nguyên trong một ngữ cảnh**.

Một mô hình khái niệm:

\[
\operatorname{Permit}(s,a,r,c) =
\operatorname{Authenticated}(s,c)
\land \operatorname{Authorized}(s,a,r,c)
\land \operatorname{ConstraintsSatisfied}(s,a,r,c)
\]

Trong đó:

- \(s\): principal hoặc workload được xác minh.
- \(a\): hành động định thực hiện, chẳng hạn đọc báo cáo hoặc cập nhật quyền.
- \(r\): tài nguyên cụ thể, gồm tenant và phân loại dữ liệu.
- \(c\): ngữ cảnh như môi trường, kênh, policy version, delegation, thời gian và trạng thái phiên.

Biểu thức chỉ là cách tư duy; hệ thống thực tế có thể dùng policy engine hoặc mô hình đánh giá phức tạp hơn. Điều quan trọng là **không có tham số nào “same_company=true” đủ thay thế những điều kiện còn lại**.

### 2.1. Những bằng chứng thường bị hiểu quá mức

| Điều được biết | Có thể suy ra | Không thể suy ra |
|---|---|---|
| Hai service cùng công ty | Có owner/quan hệ quản trị chung | Service A được đọc mọi dữ liệu của B |
| Cùng VLAN/VPC | Có đường đi mạng trong một phân vùng | Request là hợp lệ hoặc caller không bị chiếm quyền |
| Cùng Kubernetes cluster | Chia sẻ nền tảng orchestration | Namespace/pod nào cũng đáng tin như nhau |
| Cùng cloud account | Có chung lớp quản trị cloud nhất định | Mọi role/principal có cùng mức phân quyền |
| Cùng email domain | Có thể có quan hệ với một miền danh tính | Người gửi đang có quyền với tài nguyên cụ thể |
| Cùng nhà cung cấp dịch vụ | Có dùng một vendor | Hai tenant có quyền nhìn thấy dữ liệu của nhau |
| Có TLS/mTLS | Kênh được bảo vệ; có thể xác thực peer | Peer được phép thực hiện mọi action |
| Có JWT hợp lệ | Token đáp ứng các điều kiện xác minh được kiểm tra | Token dùng được với mọi API/audience/scope |
| Đang chạy qua service mesh | Một số kiểm soát mạng/identity có thể sẵn | Business authorization tự động đúng |
| API trả HTTP 200 | Một yêu cầu đã được xử lý theo semantics endpoint | Hành động tuân thủ policy hoặc dữ liệu không bị lộ |

### 2.2. Trust có phạm vi và có thể thay đổi

Một principal có thể được phép đọc tiến độ khóa học ở tenant A nhưng không được xem chi tiết thanh toán; một workload có thể được phép gửi thống kê tổng hợp tới kho analytics nhưng không được nhận raw token; một support agent có thể hỗ trợ khách hàng trong 30 phút mà không có quyền xuất dữ liệu tùy ý.

Trust thay đổi khi role bị thu hồi, token hết hạn, cấu hình thay đổi, principal bị đánh dấu bất thường hoặc purpose không còn phù hợp. Do đó **cấp quyền một lần không có nghĩa được tin mãi mãi**.

## 3. Phân biệt các khái niệm nền tảng

| Thuật ngữ | Câu hỏi | Ví dụ |
|---|---|---|
| **Identity / principal** | Chủ thể nào đang yêu cầu? | user_17, workload/analytics-worker |
| **Authentication (AuthN)** | Danh tính được chứng minh bằng cách nào? | Session đã xác minh, mTLS workload ID |
| **Authorization (AuthZ)** | Chủ thể được làm gì trên tài nguyên nào? | Đọc report của tenant A |
| **Attestation** | Có bằng chứng gì về phần mềm/môi trường đang chạy? | Workload được cấp identity từ deployment hợp lệ |
| **Trust boundary** | Dữ liệu/điều khiển đi qua nơi có mức bảo đảm khác thế nào? | API gateway → worker |
| **Delegation** | Ai được thay mặt ai trong giới hạn nào? | Support agent truy cập theo approval |
| **Initiator** | Ai khởi tạo chuỗi hành động? | Người dùng nhấn Export |
| **Executor** | Thành phần nào thực hiện? | Report worker |
| **Subject** | Ai chịu tác động? | Học viên có dữ liệu trong báo cáo |
| **Audience** | Token dự kiến dành cho API nào? | learning-api, không phải billing-api |
| **Scope/permission** | Phạm vi hành động hoặc tài nguyên? | report:read trên tenant_42 |
| **Purpose** | Dữ liệu dùng cho mục đích gì? | Báo cáo học tập, không phải marketing |
| **Provenance** | Nguồn thông tin được tạo/chuyển qua đâu? | Producer có identity được xác minh |

**AuthN đúng chưa chứng minh AuthZ đúng.** Một workload được xác thực là Analytics Worker vẫn có thể không được phép tải hóa đơn. **Attestation đúng chưa tạo quyền nghiệp vụ.** Một image được ký hợp lệ không được phép truy cập mọi tenant chỉ vì nó là image của công ty.

## 4. Vì sao thành phần nội bộ vẫn có thể gây rủi ro?

Một công ty có thể sở hữu toàn bộ source code nhưng vẫn tồn tại nhiều đường lỗi:

1. Service bị khai thác qua input hoặc dependency.
2. Tài khoản nhân viên hoặc service credential bị chiếm quyền.
3. Build pipeline hoặc package từ vendor bị thay đổi.
4. IAM policy được cấp rộng để xử lý sự cố, rồi không thu hồi.
5. Một team đưa code mới vào shared infrastructure mà không kiểm tra contract.
6. Một service làm đúng chức năng của nó nhưng sử dụng dữ liệu vượt mục đích.
7. Shared cache, queue hoặc object storage vô tình lộ dữ liệu giữa tenant.
8. Một component gửi token hợp lệ nhưng sai audience cho API khác.
9. Job cũ chạy sau khi quyền khởi tạo đã bị thu hồi.
10. Tài khoản hỗ trợ có quyền “xem mọi khách hàng” chỉ vì thuộc nội bộ.

Những tình huống này không yêu cầu giả định nhân viên có ác ý. **Lỗi cấu hình, quyền kế thừa, thay đổi tổ chức và automation** cũng đủ dẫn đến sự cố. Vì vậy kiến trúc tốt không dựa vào niềm tin đối với một team hoặc người viết code, mà dựa vào kiểm soát có thể kiểm chứng.

### 4.1. Blast radius và lateral movement

Nếu Analytics Worker bị chiếm quyền nhưng chỉ có khả năng đọc số liệu tổng hợp của tenant cho phép, tác động được giới hạn. Nếu worker dùng chung credential với Identity Service hoặc có thể truy cập DB admin, attacker có thể di chuyển từ component này sang tài nguyên khác (**lateral movement**).

Nguyên tắc: **không biến một sự cố ở điểm A thành quyền điều khiển mặc định đối với B, C, D**. Mỗi ranh giới cần cơ chế xác minh và giới hạn phù hợp.

## 5. Vẽ trust boundary thay vì vẽ ranh giới công ty

Một sơ đồ hệ thống chỉ có nhãn “Internal Services” là chưa đủ. Cần thể hiện đường dữ liệu, phương thức xác thực, policy và owner.

~~~mermaid
flowchart LR
    U[Người dùng] --> G[Gateway]
    G --> L[Learning API]
    L --> D[(Learning DB)]
    L --> Q[(Job Queue)]
    Q --> W[Analytics Worker]
    W --> A[(Analytics Store)]
    S[Support Portal] --> L
    S --> I[Identity Service]
    B[Billing Service] --> P[(Billing DB)]
    W -.không mặc định được phép.-> P
    L --> E[Audit Collector]
    W --> E
    I --> E
    B --> E
~~~

Vùng sơ đồ có cùng tên công ty không có ý nghĩa cấp phép tự động. Ví dụ, kết nối nét đứt từ Analytics Worker sang Billing DB chỉ minh họa **đường phải bị từ chối theo thiết kế**, không phải luồng hợp lệ.

### 5.1. Kiểm tra từng cạnh

Với mỗi lời gọi A → B, trả lời:

- **A là ai?** Workload principal được chứng minh bằng gì?
- **B kỳ vọng ai?** B kiểm tra issuer, audience, peer identity và freshness ra sao?
- **Hành động gì?** Cấp phát, đọc, ghi, xóa hay quản trị?
- **Đối tượng nào?** Resource ID, tenant ID, data class, environment?
- **Ai khởi tạo?** Người dùng thật, job scheduler hay sự kiện hệ thống?
- **Ai cho phép?** Policy engine, điều kiện nghiệp vụ, grant/delegation nào?
- **Input nào đáng tin?** Field do client khai có được xác minh lại?
- **Có thể bị replay không?** Command ID, nonce, expiry, idempotency?
- **Khi B lỗi thì sao?** Deny, retry, hold hay mở quyền?
- **Dấu vết nào chứng minh?** Audit, transaction, trace và nguồn đối soát.

### 5.2. Ranh giới bảo mật không trùng ranh giới mạng

Mạng nội bộ là một lớp giảm bề mặt tấn công; nó không thay thế phân quyền. Ngay trong một namespace có nhiều container, library, secret và pipeline với các mức đảm bảo khác nhau. Ngược lại, một service đối tác ở mạng ngoài có thể được cấp quyền giới hạn, có kiểm soát, cho một hành động nhất định.

Trust boundary nên đặt ở nơi **nguồn thông tin, quyền kiểm soát hoặc khả năng tác động thay đổi**, không chỉ ở firewall ngoài cùng.

## 6. Zero Trust như một tập nguyên tắc thiết kế

Zero Trust không có nghĩa là mọi thành phần đều “không tin bất cứ ai” theo nghĩa tuyệt đối. Đó là cách loại bỏ **quyền tin cậy ngầm chỉ vì vị trí mạng hoặc quan hệ quản trị**, và xác minh theo từng yêu cầu phù hợp ngữ cảnh.

Ba định hướng:

1. **Xác minh rõ ràng:** dựa trên danh tính đáng tin, tài nguyên, action, ngữ cảnh và trạng thái liên quan.
2. **Dùng đặc quyền tối thiểu:** giới hạn quyền, thời gian, dữ liệu và đường kết nối.
3. **Giả định có vi phạm:** cô lập component, phân vùng mạng, giảm blast radius và có khả năng phát hiện/khôi phục.

Các nguyên tắc này áp dụng cho con người, workload và cả automation. Chúng không đồng nghĩa bắt buộc mọi lời gọi mạng phải tra DB trên từng millisecond: có thể dùng identity và policy cache trong giới hạn freshness, token ngắn hạn, quyết định tại gateway kết hợp enforcement cuối, miễn chứng minh được khả năng thu hồi và các giới hạn bảo mật.

### 6.1. Tránh “Zero Trust” chỉ trên slide

Một service mesh tự động bật mTLS có thể giúp xác thực kết nối, nhưng nếu policy cho mọi workload gọi mọi endpoint thì blast radius vẫn lớn. Kiểm thử phải chứng minh **caller bị từ chối khi hành động vượt scope**, kể cả khi kết nối mTLS hợp lệ.

## 7. Xác thực workload-to-workload

### 7.1. Workload identity

Mỗi workload nên có identity cụ thể theo service hoặc chức năng; không dùng một khóa “internal-service-secret” dùng chung cho toàn tổ chức. Identity có thể được cấp qua service identity, mTLS certificate hoặc credential ngắn hạn từ hạ tầng được kiểm soát.

Các đặc tính cần kiểm tra:

- Issuer và trust root được chấp thuận.
- Audience và service identity đúng target.
- Thời hạn, rotation, revocation/replacement strategy.
- Không để secret plaintext trong image/log.
- Credential không được tái sử dụng rộng giữa môi trường.
- Có quyền đọc/chạy tối thiểu phù hợp vai trò.

### 7.2. mTLS giải quyết gì và chưa giải quyết gì?

**mTLS** có thể giúp xác thực hai đầu kênh và bảo vệ nội dung truyền. Nhưng một peer đã xác thực vẫn cần được quyết định có quyền **đọc invoice**, **grant role** hay **gửi export** hay không. Việc đã xác minh workload/analytics-worker không phải lý do cho phép truy cập Billing DB.

### 7.3. Không tin header “nội bộ”

Một service không nên quyết định actor bằng việc thấy header dạng X-Internal-User: admin. Nếu client hoặc service khác có thể gửi header đó, attacker có thể giả mạo danh tính. Cần xác thực kênh truyền, issuer, provenance và quy tắc loại bỏ/ghi đè header tại gateway; service nhận phải kiểm tra ngữ cảnh từ nguồn được phép hoặc token được xác minh.

### 7.4. Kiểm thử danh tính

| Test | Kỳ vọng |
|---|---|
| Workload hợp lệ gọi endpoint đúng scope | Được phép nếu AuthZ cũng đạt |
| Workload khác cùng cluster gọi endpoint đặc quyền | Bị từ chối |
| Token sai audience | Bị từ chối |
| Token hết hạn hoặc sai issuer | Bị từ chối |
| Header giả danh admin từ client | Không được tin |
| Certificate đã thu hồi/hết hạn | Kết nối bị từ chối theo policy |
| Workload thuộc staging gọi production | Bị từ chối nếu không có grant riêng |
| Service thiếu credential | Fail-safe, không bypass AuthN |

## 8. Phân quyền tại nơi hành động có hiệu lực

Một common mistake là kiểm tra AuthZ tại API gateway rồi để các service nội bộ coi mọi request phía sau là hợp lệ. Gateway có thể xác thực người dùng và chặn một số điều kiện, nhưng service cuối cùng vẫn cần biết **resource-level authorization** và kiểm tra những tiền đề liên quan đến hành động thật.

### 8.1. Tại sao AuthZ ở mỗi ranh giới quan trọng?

Một request đi từ UI → Learning API → Analytics Worker → Billing Service. Nếu Learning API bị khai thác hoặc có quyền gọi rộng, việc Analytics Worker tin tuyệt đối request nội bộ có thể biến nó thành đường vòng qua kiểm soát ban đầu.

Cần áp dụng:
- Quyền gọi ở **service boundary**: workload A có được gọi endpoint của B không?
- Quyền nghiệp vụ ở **resource boundary**: initiator có quyền với tenant/resource/action không?
- Quyền dữ liệu ở **storage boundary**: DB role/bucket policy ngăn scope ngoài nhiệm vụ không?
- Điều kiện trạng thái ở **time boundary**: role/session/consent còn hiệu lực khi worker thực thi không?

### 8.2. Điều kiện độc lập, phòng vệ chiều sâu

Ví dụ report export:

- API xác minh user thuộc tenant_42 và có report.export.
- Queue chỉ cho producer được phép gửi report.export.requested.
- Worker có workload identity riêng và xác minh source của command.
- Worker kiểm tra quyền/tenant phù hợp tại execution boundary.
- DB query hoặc row-level security giới hạn tenant.
- Object storage chỉ cho worker ghi prefix đúng scope được phân.
- Download endpoint kiểm tra quyền với object và thời hạn.
- Audit gắn initiator, executor, resource và outcome.

Một kiểm soát không nên là **nguồn duy nhất của sự thật** nếu sai sót của nó dẫn ngay tới tiết lộ dữ liệu rộng.

## 9. AuthN không tự truyền thành AuthZ qua nhiều hop

Giả sử người dùng có token hợp lệ cho Learning API. API gọi Billing Service để kiểm tra trạng thái thuê bao. Token gốc có thể không được cấp cho Billing Service. Nếu chuyển tiếp nguyên token mà không kiểm tra audience/scope, Billing Service có thể chấp nhận sai loại token hoặc dùng danh tính người dùng cho hành động do chính service khởi tạo.

### 9.1. Các mô hình giao tiếp

| Mô hình | Dùng khi | Kiểm soát cần thiết |
|---|---|---|
| Service-to-service | B tự thực hiện chức năng của mình | Workload AuthN, service AuthZ, data scope |
| On-behalf-of | B hành động theo yêu cầu của user | Delegation giới hạn actor, audience, scope, TTL |
| Async command | Worker xử lý sau request | Provenance, command context, recheck, idempotency |
| Scheduled automation | Hành động không có user trực tiếp | Service principal, quyền giới hạn, job owner |
| Administrator support | Nhân viên thao tác thay khách hàng | Actor thực, delegation, approval, audit |
| Public client | Untrusted app gọi API | Token được xác minh, per-resource AuthZ |

### 9.2. Token không phải “vé đi mọi nơi”

Một token hợp lệ cho service A không nên được service B tự chấp nhận nếu sai audience. Nếu dùng token exchange hoặc một cơ chế ủy quyền tương đương, token mới cần có target audience, quyền hẹp hơn/phù hợp, thời hạn và nguồn gốc rõ. Không phát hành lại một token toàn quyền chỉ vì request đi qua một gateway nội bộ.

### 9.3. Không tự phong thêm quyền khi chuyển tiếp

Nếu user chỉ được xem trạng thái khóa học, Learning API không nên dùng service identity có quyền xem billing để xuất hóa đơn cho user mà không có kiểm tra nghiệp vụ tương ứng. **Quyền của executor không được biến thành quyền của initiator.** Đây là bản chất của rủi ro confused deputy.

## 10. Confused deputy giữa các team nội bộ

Một “deputy” có quyền thực thi một thao tác; nếu thành phần ít quyền hướng nó dùng quyền đó sai mục đích, kết quả là **confused deputy**. Rủi ro không phụ thuộc caller có cùng công ty hay không.

### 10.1. Ví dụ

Support Portal có chức năng xem trạng thái tài khoản cho mục đích hỗ trợ. Billing Service có quyền truy cập đầy đủ hồ sơ thanh toán. Portal gửi yêu cầu getCustomerRecord với customer_id tự nhập, Billing Service tin vì caller là “internal-support” và trả đầy đủ dữ liệu, không kiểm tra ticket/tenant/scope.

Lỗi nằm ở chỗ service bị gọi **quyền rộng hơn người khởi tạo** và thiếu ràng buộc hành động theo bối cảnh.

### 10.2. Thiết kế kiểm soát

1. Caller workload phải xác thực bằng identity riêng.
2. Action và resource phải được biểu diễn rõ, không dùng endpoint toàn năng.
3. Delegation grant cần scope, subject, thời hạn, approval và purpose thích hợp.
4. Service cuối kiểm tra grant, user/tenant và sensitivity class.
5. Chỉ trả về trường dữ liệu cần thiết; không xuất nguyên record.
6. Audit actor là support agent, executor là Billing Service, subject là customer.
7. Có revocation và phát hiện hành động vượt chính sách.
8. Unit/integration test với agent đúng/sai grant, ngoài giờ, sai tenant và scope rộng.

### 10.3. Không lạm dụng tài khoản “super-admin nội bộ”

Một service account chung có thể được xem là giải pháp tạm thời cho integration, nhưng làm mất khả năng phân biệt các workload và mở rộng quyền. Nếu cần break-glass, quyền phải có điều kiện, thời hạn, phê duyệt, logging và kênh rà soát độc lập; không để đường khẩn cấp trở thành đường xử lý thường ngày.

## 11. Ranh giới của các hàng đợi và sự kiện nội bộ

Nhiều kiến trúc tin rằng event trong queue nội bộ chắc chắn được tạo từ thành phần đáng tin. Giả định này nguy hiểm vì producer có thể bị chiếm quyền, cấu hình ACL có thể sai hoặc một nguồn import dữ liệu bên ngoài có thể đưa message vào queue.

### 11.1. Producer và consumer cần kiểm tra gì?

- **Producer authentication:** service nào được phép tạo loại command?
- **Message schema/version:** dữ liệu có đúng contract không?
- **Actor provenance:** initiator được lấy từ security context hay field client tự nhập?
- **Scope và tenant:** message có tương thích policy của tài nguyên không?
- **Freshness và replay:** command có hết hạn, bị hủy hay đã xử lý?
- **Idempotency:** retry không tạo nhiều tác dụng.
- **Authorization tại worker:** quyền có còn phù hợp ở thời điểm thực thi?
- **Outcome audit:** accepted, committed, denied và failed không bị đánh đồng.

### 11.2. Event-driven không đồng nghĩa trust-driven

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Learning API
    participant Q as Queue
    participant W as Analytics Worker
    participant D as Dataset
    U->>A: Request export
    A->>A: Verify user and tenant scope
    A->>Q: Command with trusted correlation
    Q->>W: Deliver command
    W->>W: Verify producer and recheck authorization
    alt Allowed
        W->>D: Read only permitted fields
        W->>W: Record outcome and audit
    else Denied or unknown
        W->>W: Hold/deny and record reason
    end
~~~

**Queue delivery không phải một chứng cứ phân quyền.** Bản thân việc command nằm trong queue không bảo đảm command từng được authorized đúng resource hoặc role còn hiệu lực.

### 11.3. Ví dụ pseudocode xử lý an toàn

~~~text
onMessage(job, transportIdentity):
    producer = verifyWorkloadIdentity(transportIdentity)
    if not allowedProducer(producer, job.eventType):
        rejectAndAudit("UNTRUSTED_PRODUCER")
        return

    if not validateSchemaAndVersion(job):
        quarantineAndAlert("INVALID_SCHEMA")
        return

    command = loadTrustedCommandRecord(job.commandId)
    if command is missing or command.isCancelled:
        rejectAndAudit("COMMAND_NOT_ACTIVE")
        return

    if not verifyInitiatorAndTenantScope(command):
        rejectAndAudit("SCOPE_MISMATCH")
        return

    if not evaluateCurrentPermission(command.actor, command.action, command.resource):
        rejectAndAudit("AUTHORIZATION_DENIED")
        return

    if previouslyCommitted(command.id):
        return previouslyCommittedResult(command.id)

    performBoundedActionWithIdempotency(command)
    recordCommittedOutcomeAndAudit(command)
~~~

Ví dụ là mô hình thiết kế, không phải code production hoàn chỉnh. Hệ thống thực tế cần xử lý crash ở giữa tác dụng và ghi trạng thái, queue retry, transaction/outbox, unique command ID và cleanup tương ứng.

## 12. Tenant và dữ liệu nội bộ là những ranh giới riêng

Ngay trong một sản phẩm do cùng một công ty vận hành, tenant A và tenant B có thể có quyền độc lập. User hoặc operator thuộc team A không có nghĩa được truy cập dữ liệu tenant B.

### 12.1. Tenant ID là đầu vào, không phải sự thật

URL /tenants/A/report và message tenant_id=A là những gì caller **yêu cầu**, không phải chứng cứ tài nguyên thật thuộc A. Policy phải kiểm tra principal có quyền với A, resource thuộc A, và operation được phép.

Một service không được tin tenant ID chỉ vì caller là microservice do cùng tổ chức phát triển.

### 12.2. Layered tenant isolation

| Tầng | Kiểm soát | Phép thử |
|---|---|---|
| Gateway/API | Actor và resource-level AuthZ | A đọc B phải deny |
| Worker | Verified command scope | Job A chỉ được xử lý A |
| Database | Row/schema policy theo tenant | DB identity không trả row B |
| Cache/search | Key/index có tenant scope | Không trả data cross-tenant |
| Object store | Prefix/bucket IAM và download gate | URL A không tải object B |
| Analytics | Dataset classification và purpose | Không cross-join ngoài phạm vi |
| Audit viewer | Truy vấn và export theo vai trò | Analyst A không xem log B |

Một lỗ hổng ở lớp ứng dụng không nên làm rơi toàn bộ cơ chế cô lập.

### 12.3. Dữ liệu không được phép chỉ vì “dùng nội bộ”

Dữ liệu nhân sự, thanh toán, người học, dữ liệu sức khỏe hoặc hồ sơ khách hàng có sensitivity khác nhau. Quyền truy cập phải dựa vào **mục đích được duyệt, vai trò, dữ liệu cần dùng và yêu cầu liên quan**, không dựa vào hợp đồng lao động hay mạng văn phòng.

## 13. Nhiều team, cloud account và môi trường triển khai

### 13.1. Team ownership không cho quyền mặc định

Team Analytics và Team Billing có thể cùng báo cáo cho một tổ chức nhưng có nhiệm vụ, dữ liệu và quyền khác nhau. Một yêu cầu tích hợp cần **data contract và authorization contract** được duyệt. “Gửi giúp toàn bộ bảng để tiện phân tích” có thể mở quyền không cần thiết; thay vào đó trả API tổng hợp hoặc dữ liệu tối thiểu.

### 13.2. Cross-account và cross-project access

Dùng cloud account hoặc project riêng có thể tăng khả năng cô lập, nhưng policy sai vẫn cho phép cross-account role assumption quá rộng. Kiểm tra cả **bên cho phép assume role** và **quyền mà role được assume có thể làm**, gồm scope tài nguyên và điều kiện liên quan.

Không coi tài khoản cloud thuộc cùng billing organization là bằng chứng có quyền qua ranh giới.

### 13.3. Staging và production

Credential staging không nên dùng được để truy cập production chỉ vì cùng nhà phát triển. Policy cần khóa theo environment, issuer, audience, project và data class. Nếu staging phải gọi production cho một số thao tác có kiểm soát, cần định nghĩa ngoại lệ hẹp, có audit và giới hạn dữ liệu, không cấp mở toàn mạng.

### 13.4. Shared infrastructure và cluster

Một cluster chung chứa nhiều namespace, nhưng namespace chỉ là một lớp phân chia. Cần kiểm soát service account, network policy, RBAC, secret access, admission policy, node isolation khi phù hợp và cấu hình storage. Không mặc định mọi pod có thể truy cập metadata API hoặc internal admin endpoint.

## 14. Kết nối đối tác cùng tập đoàn hoặc cùng nhà cung cấp

Một công ty con, công ty mẹ, bộ phận thuê ngoài hoặc đối tác tích hợp có thể dùng chung thương hiệu hoặc hệ thống đăng nhập. Điều này không xóa đi các khác biệt về quyền quản trị, mục đích xử lý, phân quyền dữ liệu và nghĩa vụ pháp lý.

### 14.1. Hợp đồng và kỹ thuật phải khớp

Để chia sẻ dữ liệu giữa các đơn vị, cần mô tả:

- Mục đích và tập dữ liệu được chia sẻ.
- Chủ thể, tenant và nguồn dữ liệu được phép.
- Service identity và trust root được chấp thuận.
- Phương thức xác thực, token audience, scope và thời hạn.
- Quy trình cấp, rà soát và thu hồi quyền.
- Retention, data classification, encryption và audit.
- Phương án phản ứng khi một bên bị xâm nhập.
- Điều kiện kết thúc hợp tác và xóa/revoke dữ liệu.

### 14.2. Liên kết danh tính không đồng nghĩa liên kết quyền

Một IdP chung có thể giúp xác minh một người có tài khoản hợp lệ, nhưng ứng dụng nhận vẫn phải quyết định **người này có quyền với tài nguyên này hay không**. Một role tên “Admin” ở hệ thống A không được tự động mang nghĩa “Admin” ở hệ thống B.

Đặc biệt, khi federation hoặc token exchange, hãy xác minh issuer, audience, signature, expiry, key rotation và mapping subject/role; áp dụng nguyên tắc deny cho mapping chưa biết.

## 15. Vì sao trust không có tính bắc cầu mặc định?

Giả sử A tin B để nhận thông báo, B tin C để truy vấn dữ liệu. Không thể suy ra **A tin C** hoặc **C được phép đại diện A**. Quyền phải được phân biệt theo chức năng và phạm vi.

Ví dụ:

- Learning API được phép gọi Notification Service để gửi thông báo khóa học.
- Notification Service được phép gọi Email Provider qua credential chỉ gửi email.
- Điều đó không có nghĩa Email Provider được phép gọi Learning API để đọc tiến độ học viên.
- Cũng không có nghĩa Notification Service được phép dùng dữ liệu học viên cho mục đích marketing.

### 15.1. Chuyển tiếp dữ liệu làm thay đổi nghĩa trust

Khi service B nhận dữ liệu từ A, B không thể tự cấp quyền cho C nhận cùng dữ liệu chỉ vì C là “hệ thống nội bộ”. Cần kiểm tra **purpose, classification, recipient, retention và policy**. Trust để *nhận một thông điệp* không phải trust để *tái phân phối dữ liệu*.

### 15.2. Điều kiện composition

Kiến trúc nên hỏi:

1. B có quyền nhận dữ liệu từ A không?
2. B được phép xử lý để thực hiện chức năng nào?
3. B có thể chuyển kết quả cho C không?
4. C có quyền nhận đúng loại dữ liệu đó không?
5. Có giới hạn thời gian/tenant/purpose nào đi theo dữ liệu không?
6. Lỗi hoặc compromise của B có làm lộ dữ liệu A cho C vượt scope không?

Nếu không trả lời được, đó là một trust boundary chưa được thiết kế đầy đủ.

## 16. Shared secrets và service account dùng chung

### 16.1. Vì sao shared secret nguy hiểm?

Khi nhiều service cùng dùng một API key, khó phân biệt service nào đã thực hiện request, khó thu hồi chỉ một thành phần, và bất kỳ lỗ hổng ở service nào cũng có thể làm lộ credential của tất cả. Một khóa được gọi là “internal-key” không làm tăng độ tin cậy chỉ vì ít người biết.

### 16.2. Cách giảm rủi ro

- Cấp workload identity theo chức năng, không dùng credential toàn cục.
- Dùng short-lived token hoặc managed identity khi phù hợp.
- Pin audience và quyền đến API/tài nguyên đích.
- Rotation và revocation có thể thực hiện riêng.
- Không gửi secret qua log, trace, error hoặc queue payload.
- Kiểm thử IAM bằng các yêu cầu **phải bị từ chối**.
- Giám sát hành vi của principal thay vì chỉ đếm IP.
- Không phát hành token dài hạn cho batch chỉ vì chạy không có người thao tác.

### 16.3. Break-glass là ngoại lệ có kiểm soát

Trong khẩn cấp có thể cần đặc quyền cao. Nhưng quyền tạm thời phải đi cùng mục đích, thời hạn, phê duyệt/kiểm tra sau sử dụng, session controls và audit riêng. Một tài khoản root dùng thường xuyên không phải cơ chế composition an toàn.

## 17. Security policy là hợp đồng giữa các thành phần

Một API contract chỉ mô tả body và response chưa đủ. **Security contract** nên chỉ rõ điều kiện đầu vào và bất biến mà service cam kết giữ.

### 17.1. Những thành phần của contract

| Mục | Nội dung |
|---|---|
| Caller identities | Những workload nào được phép kết nối |
| Authentication | Issuer, audience, mTLS/trust root, expiry |
| Authorization | Action, resource, tenant, scope, role, delegation |
| Data handling | Classification, purpose, allowed fields |
| Request contract | Schema, size, version, idempotency |
| Response contract | Field minimization, error semantics |
| Failure behavior | Deny, hold, retry hoặc degraded mode |
| Revocation | Cách quyền mới/đã thu hồi có hiệu lực |
| Audit | Actor, executor, policy, outcome, correlation |
| Network | Ingress/egress, dependency allowlist |
| Recovery | Cách dừng component và thu hồi tác dụng bên ngoài |
| Tests | Positive/negative, abuse, mixed-version, fault injection |

### 17.2. Ví dụ security contract rút gọn

~~~yaml
service: analytics-worker
version: v2
workload_identity: workload/analytics-worker
trusted_command_producers:
  - learning-api
allowed_operations:
  - read:learning_progress_aggregate
  - write:analytics_summary
denied_operations:
  - read:billing_raw_record
  - grant:tenant_admin_role
authorization:
  verify_producer: true
  verify_tenant_scope: true
  verify_actor_context: true
  recheck_before_export: true
input:
  event_type: analytics.summary.requested
  schema_versions: [2, 3]
  max_payload_bytes: 16384
data:
  allowed_classifications: [aggregated_learning_metrics]
  prohibited_fields: [raw_token, payment_card, secret]
failure:
  unknown_identity: deny
  unknown_policy: hold_and_alert
  duplicate_command: return_existing_result
audit:
  event_type: analytics.summary.completed
  include_verified_initiator: true
  include_executor: true
~~~

Đây là mẫu lý thuyết, không phải cú pháp sản xuất cho mọi công cụ. Contract chỉ có giá trị khi được chuyển thành IAM, network policy, application AuthZ và test; một file YAML đẹp không tự áp đặt quyền.

## 18. Mặc định an toàn khi thiếu bằng chứng

### 18.1. Không có danh tính hoặc policy thì sao?

Với thao tác bảo mật nhạy cảm, nếu service không xác minh được caller, resource scope hoặc policy, không được tự cho phép chỉ vì request đến từ internal network. Có thể **deny/hold** và phát cảnh báo; hành vi cụ thể cần căn cứ vào mức rủi ro và tính sẵn sàng.

### 18.2. Bảng failure mode

| Lỗi | Cách hành xử cần kiểm thử |
|---|---|
| Không xác minh được workload token | Deny; không bỏ AuthN |
| Policy service không sẵn sàng | Deny/hold tác vụ cần policy; degraded mode rõ |
| Token sai audience | Deny ngay cả khi chữ ký hợp lệ |
| Caller thiếu tenant scope | Không dùng default tenant |
| Queue message thiếu command provenance | Reject/quarantine và audit |
| Cache role hết freshness budget | Recheck hoặc hold theo policy |
| mTLS peer thay đổi bất thường | Không tự trust vì cùng cluster |
| Service bị revoke identity | Từ chối các request tiếp theo theo revocation policy |
| Event audit không ghi bền vững | Không báo completed giả; áp dụng outbox/fail-safe |
| Storage policy lỗi | Không mở public-read như đường dự phòng |
| Break-glass hết hạn | Thu hồi và không cho sử dụng tiếp |
| Quyền bị thu hồi khi job còn pending | Recheck tại điểm thực hiện hành động |

### 18.3. Availability không phải lý do mở quyền

Một “fallback” trả toàn bộ dữ liệu khi policy service lỗi có thể giúp giảm error rate nhưng làm hỏng security invariant. Khi đánh đổi availability với bảo vệ dữ liệu, nên thiết kế chức năng suy giảm an toàn: ví dụ tạm ngừng export nhạy cảm nhưng vẫn cho người dùng học bài không cần tác vụ đó.

## 19. Observability và audit xuyên các ranh giới

Một request đi qua nhiều service cần có khả năng truy vết nhưng không làm lộ dữ liệu cá nhân hoặc secret.

### 19.1. Phân biệt các danh tính trong audit

| Trường | Ý nghĩa |
|---|---|
| initiator | Người/job khởi tạo chuỗi hành động |
| authenticated_principal | Danh tính được xác minh ở boundary |
| executor | Workload thực hiện tác vụ |
| delegated_actor | Quan hệ thay mặt theo grant có thể kiểm chứng |
| subject/resource | Đối tượng bị tác động |
| tenant_scope | Phạm vi dữ liệu đã xác minh |
| authorization | Policy decision, version và quyền liên quan |
| outcome | Requested, denied, committed, failed hoặc completed |
| correlation | Request/command/trace ID nối các service |

### 19.2. Cẩn thận với trace context

Trace ID giúp liên kết lời gọi nhưng không phải chứng cứ quyền. Nếu client có thể tự chọn trace ID, việc dùng trace ID để xác thực actor là sai. Cần kiểm tra nguồn gốc và điều kiện của security context độc lập với observability context.

### 19.3. Giám sát lạm dụng quyền nội bộ

Một số tín hiệu quan trọng:

- Workload gọi endpoint ngoài allowlist.
- Principal sử dụng role khác với baseline.
- Token sai audience xuất hiện thường xuyên.
- Cross-tenant denial tăng bất thường.
- Config/IAM policy được sửa ngoài quy trình.
- Service account dùng credential từ environment lạ.
- Audit producer im lặng hoặc missing-event gap.
- Dữ liệu nhạy cảm được export qua đường chưa được phê duyệt.
- Khóa/secret được truy cập sau khi tính năng liên quan đã dừng.

Detection alert không thay thế security control, và mọi alert cần ground truth/nguồn tham chiếu để điều tra.

## 20. Phòng vệ chiều sâu với IAM, network, data và code

Một kiến trúc an toàn không đặt toàn bộ niềm tin vào một gateway duy nhất.

~~~mermaid
flowchart TD
    R[Request / Event] --> N[Network & transport identity]
    N --> S[Service authentication]
    S --> A[Action/resource authorization]
    A --> D[DB/IAM/storage scope]
    D --> P[Data minimization / purpose]
    P --> O[Operation]
    O --> U[Audit / anomaly detection]
~~~

### 20.1. Những lớp có thể kiểm chứng độc lập

- **Network policy:** cấm luồng không cần thiết, giảm lateral movement.
- **Workload IAM:** service không có quyền ngoài nhiệm vụ.
- **Application AuthZ:** action/resource/tenant được kiểm tra.
- **Storage policy:** database, bucket hoặc index không cho truy cập vượt scope.
- **Data minimization:** chỉ đọc/trả field cần dùng.
- **Audit và detection:** phát hiện bất thường hoặc khoảng trống.
- **Recovery:** cô lập một component mà không phải mở rộng quyền của các component khác.

### 20.2. Một lớp bị vượt qua chưa được gây sụp đổ toàn bộ

Nếu Analytics Worker bị khai thác, network policy và storage IAM vẫn nên chặn truy cập Billing DB. Nếu Learning API có lỗi object-level AuthZ, DB row-level controls (khi áp dụng đúng) có thể giảm rò rỉ. Nếu một consumer nhận message sai schema, service phải reject mà không thực hiện tác vụ mặc định quyền rộng.

Đây là cách **phòng vệ chiều sâu** hỗ trợ hệ thống nhiều service thuộc cùng tổ chức.

## 21. Thiết kế test cho giả định “cùng tổ chức nên tin”

Các test nên cố ý thách thức những giả định ngầm.

### 21.1. Ma trận positive và negative

| Test case | Stimulus | Kỳ vọng |
|---|---|---|
| S1 | Learning API đúng identity gọi endpoint cho phép | Cho phép nếu resource AuthZ đạt |
| S2 | Analytics Worker gọi Billing admin endpoint | Deny |
| S3 | Workload staging dùng token tới production | Deny |
| S4 | JWT hợp lệ nhưng audience sai | Deny |
| S5 | Client thêm header Internal-Admin | Không thay actor; deny nếu thiếu quyền |
| S6 | Support agent thiếu delegation đọc tenant khác | Deny và audit |
| S7 | Queue chứa job có tenant bị sửa | Reject, không đọc sai tenant |
| S8 | Service credential bị revoke | Request mới không được dùng credential cũ |
| S9 | Policy service outage | Không bypass AuthZ |
| S10 | Event duplicate hoặc replay | Không tạo tác dụng lặp ngoài thiết kế |
| S11 | Một service account không được cấp quyền DB | DB từ chối trực tiếp |
| S12 | Tenant A dùng URL của tenant B | Download bị từ chối |
| S13 | Service cùng cluster nhưng namespace khác | Không mặc định có quyền |
| S14 | Admin role ở ứng dụng A | Không tự thành admin ở B |
| S15 | Một service bị vô hiệu hóa audit | Có tín hiệu thiếu audit/reconciliation |

### 21.2. Kiểm thử identity và policy thật

Unit tests với mock policy luôn ALLOW có thể giúp test luồng chức năng nhưng không chứng minh security boundary. Cần integration tests với identity, policy engine, IAM và data scope đại diện. Dùng synthetic users/tenants, không sao chép dữ liệu nhạy cảm thật sang staging chỉ để tạo rủi ro.

### 21.3. Property-based hoặc invariant tests

Ví dụ, với mọi principal không có quyền resource R, mọi biến thể của request (đổi ID, filter, nested path, pagination, encoding) đều không được trả dữ liệu của R. Với mọi workload không được cấp role billing.read, mọi đường API hoặc batch không được làm xuất hiện billing record trong output của workload đó.

Khi dùng fuzzing, giới hạn lưu lượng và dữ liệu thử, tránh làm ảnh hưởng hệ thống production dùng chung.

### 21.4. Fault injection

Thử các tình huống: credential hết hạn, policy engine timeout, queue redelivery, cluster DNS lỗi, storage IAM từ chối, audit collector mất kết nối, worker restart, revoked permission giữa job. Kiểm tra **trạng thái nghiệp vụ thực sự**, không chỉ HTTP response.

## 22. Ví dụ chi tiết: Analytics Worker xin dữ liệu Billing

### 22.1. Bối cảnh

Cùng một công ty vận hành Learning API, Billing Service và Analytics Worker. Team Analytics muốn bổ sung báo cáo “Doanh thu theo khóa học” và đề xuất cấp quyền đọc toàn bộ Billing DB cho worker vì “đều là service nội bộ”.

Yêu cầu chức năng có thể hợp lệ, nhưng cách cấp quyền rộng là không cần thiết.

### 22.2. Kiến trúc đề xuất

~~~mermaid
flowchart LR
    W[Analytics Worker] --> A[Billing Metrics API]
    A --> P[Policy Evaluation]
    P --> D[(Billing DB)]
    A --> O[Aggregated Metrics]
    O --> W
    W --> R[(Analytics Results)]
    W -.Không truy cập trực tiếp.-> D
~~~

Billing Metrics API xuất dữ liệu **tổng hợp và đã giới hạn** theo quyền, purpose, tenant và mức độ chi tiết phù hợp, thay vì cung cấp raw billing records. Analytics Worker dùng identity riêng, chỉ được gọi API read-aggregate tương ứng.

### 22.3. Security contract

- Workload Analytics Worker được xác minh bằng identity riêng.
- API Billing Metrics chỉ chấp nhận audience phù hợp.
- Policy kiểm tra thao tác billing.metrics.read_aggregate cho tenant/resource được phép.
- Không trả số thẻ, invoice raw, địa chỉ thanh toán hoặc PII không cần.
- Có giới hạn độ chi tiết nhằm giảm khả năng suy ra dữ liệu nhạy cảm.
- Rate limit và query cost budget giới hạn abuse.
- Ghi audit principal/executor/tenant và kết quả truy vấn.
- Có cơ chế revoke quyền riêng của Analytics Worker mà không ảnh hưởng các dịch vụ khác.

### 22.4. Tình huống kiểm thử

1. Worker có scope aggregate của tenant A gọi đúng API: dữ liệu chỉ gồm các trường cho phép.
2. Worker thử endpoint xem invoice chi tiết: deny.
3. Worker đổi tenant ID sang B: deny.
4. Worker dùng token của Learning API: deny vì sai audience.
5. Workload khác cùng namespace dùng credential riêng: deny.
6. Worker gửi truy vấn quá rộng hoặc tần suất cao: giới hạn và audit.
7. Service Billing Policy unavailable: giữ chờ/deny theo policy.
8. Một team sửa IAM cấp quyền trực tiếp Billing DB: policy-as-code gate phát hiện.
9. Token worker bị revoke: kết nối tiếp theo bị từ chối trong giới hạn revocation.
10. Audit collector bị ngắt: pipeline giữ event bền vững hoặc áp dụng degraded mode đã thiết kế.

### 22.5. Kết luận rủi ro

Điểm quan trọng không phải “Analytics thuộc tổ chức khác hay không”, mà là **có quyền nào cần thiết cho purpose cụ thể, quyền đó được kiểm chứng ở đâu và một component bị chiếm quyền có thể làm gì**. Thiết kế với API tổng hợp giảm dữ liệu và quyền trong khi vẫn đáp ứng nhu cầu báo cáo.

## 23. Quy trình review khi thêm một kết nối nội bộ

### Bước 1 — Mô tả hành vi nghiệp vụ

Ghi actor, action, resource, purpose, nguồn dữ liệu, đối tượng bị ảnh hưởng và hệ quả nếu request sai. Không bắt đầu bằng yêu cầu “mở toàn mạng” hoặc “cấp tất cả quyền để thử”.

### Bước 2 — Vẽ và đánh dấu trust boundary

Từ caller đến callee, từ service đến database, từ queue tới worker, từ storage ra download và từ hệ thống tới đối tác. Với mỗi cạnh ghi identity, AuthZ, scope, schema và failure mode.

### Bước 3 — Lập threat scenario

Bao gồm component bị chiếm quyền, token bị lộ, caller giả danh, payload sửa scope, cache cũ, queue replay, drift trong IAM và người dùng có quyền ở tenant khác.

### Bước 4 — Xây contract và policy

Định nghĩa service identity, action/resource, audience, scopes, allowed data classes, giới hạn tài nguyên, telemetry, revocation, runbook và rollback. Review với team có trách nhiệm sở hữu dữ liệu.

### Bước 5 — Triển khai kiểm soát ở nhiều lớp

Application AuthZ, IAM, network policy, storage access, data minimization và audit. Tránh triển khai chỉ một lớp rồi tin rằng các lớp còn lại không cần.

### Bước 6 — Chạy test và thu bằng chứng

Positive, negative, cross-tenant, spoofed identity, replay, fault injection, mixed-version, data scope và detection. Mọi test cần ground truth và event/trace/transaction refs.

### Bước 7 — Canary và theo dõi

Phát hành theo phạm vi nhỏ, theo dõi authorization denied/allowed, audit completeness, egress, response errors và data export. Có tiêu chí dừng, rollback và xử lý tác dụng đã tạo.

### Bước 8 — Rà soát định kỳ

Quyền có thể trở nên quá rộng khi team thay đổi hoặc feature cũ ngừng dùng. Review identity, grants, token lifetime, network egress, event subscriptions và dữ liệu chia sẻ. Dùng phát hiện quyền không sử dụng để thu hẹp phạm vi.

## 24. Quyết định tin cậy khi có cache và bất đồng bộ

Một quyết định AuthZ tại T1 có thể không còn đúng tại T2. Kiến trúc phân tán cần tính tới các **time-of-check/time-of-use** race.

### 24.1. Cache AuthZ

Caching quyết định có thể giảm độ trễ nhưng phải có freshness budget, key chứa principal/action/resource/tenant/policy version, cơ chế invalidation và trạng thái khi cache không đủ tin cậy. Không dùng “đã từng allow” như quyền vô hạn.

### 24.2. Async jobs

Job enqueue lúc user còn quyền nhưng xử lý sau khi bị revoke. Tại worker cần đánh giá lại khi quyền có thể đã thay đổi, hoặc chứng minh có authorization contract cụ thể cho việc tiếp tục sau enqueue. Những trường hợp nhạy cảm như export dữ liệu nên được ưu tiên recheck tại thời điểm lấy/tạo link.

### 24.3. Credentials và session

Token ngắn hạn giúp giới hạn thời gian cửa sổ lộ credential; tuy vậy cần xem xét revocation, token exchange và identity propagation khi có các tác vụ dài. Không kéo dài TTL mọi token chỉ vì batch chạy lâu; có thể thiết kế gia hạn theo workload identity và scope cụ thể.

### 24.4. Event đến sai thứ tự

Một sự kiện ROLE_REVOKED có thể đến consumer trước event ROLE_GRANTED cũ. Nếu consumer dùng last-message-wins, quyền có thể được bật lại. Dùng version do nguồn có thẩm quyền cấp, idempotency và compare-and-set. Cần phân biệt event ordering với thời điểm thực thi business transaction.

## 25. Audit, phát hiện và phản ứng khi một service nội bộ bị compromise

Khi service nội bộ bị chiếm quyền, cần giới hạn tác động và biết điều gì đã xảy ra.

### 25.1. Thiết kế bằng chứng

Mỗi hành động nhạy cảm ghi:
- Danh tính workload đã xác thực.
- Initiator nếu có và nguồn context đáng tin.
- Service executor.
- Action/resource/tenant và policy decision.
- Command/transaction/correlation ID.
- Outcome thực tế, schema version và thời điểm.
- Nguồn phát sự kiện và trạng thái ingest.

### 25.2. Không tin audit do một nguồn tự khẳng định tuyệt đối

Producer bị chiếm quyền có thể phát event giả hoặc bỏ ghi. Đối soát audit với transaction, outbox, control-plane log và nguồn độc lập. Dùng append-only storage, quyền hạn riêng, integrity checks và giám sát thiếu event. Hash chain chỉ kiểm tra những event đã đưa vào chuỗi, không chứng minh event bị bỏ ngay từ đầu.

### 25.3. Phản ứng theo component

Nếu Analytics Worker bị nghi xâm nhập, có thể cần:
1. Thu hồi workload credential/role cụ thể.
2. Chặn egress và cô lập deployment liên quan.
3. Chụp cấu hình, audit, queue và transaction phục vụ điều tra.
4. Xác minh các service khác không dùng chung credential.
5. Kiểm tra đường truy cập Billing/API, data export và scope.
6. Khôi phục từ artifact/config đáng tin, kiểm tra policy trước khi mở lại.
7. Audit chính các hành động ứng cứu.

Tách identity và quyền từng component giúp phản ứng **không phải thu hồi toàn bộ công ty**.

## 26. Những anti-pattern cần nhận diện

| Anti-pattern | Rủi ro | Thay thế |
|---|---|---|
| Internal network = trusted | Lateral movement và bypass AuthZ | Per-service identity + authorization |
| Một shared secret dùng mọi nơi | Credential lộ gây blast radius lớn | Workload identity riêng, token ngắn hạn |
| Tất cả service cùng DB superuser | Không phân tách dữ liệu | DB roles và data access scope |
| mTLS là đủ cho mọi endpoint | Peer xác thực nhưng quyền sai | Action/resource-level AuthZ |
| Tin X-User-ID do client gửi | Spoofed actor | Trusted gateway context và verification |
| JWT chữ ký hợp lệ là đủ | Token sai audience/scope | Validate issuer/audience/expiry/scopes |
| API kiểm tra quyền, worker thì không | Confused deputy và stale permission | Recheck tại execution boundary |
| Team A “cần dữ liệu” thì cấp raw DB | Dữ liệu dư thừa | API tổng hợp, field allowlist |
| Một role Admin dùng xuyên ứng dụng | Privilege mapping không đúng | App-specific permission mapping |
| Queue nội bộ là input an toàn | Event spoofing/replay | Producer ACL, schema, command provenance |
| Cache quyền vô hạn | Quyền đã thu hồi vẫn có hiệu lực | TTL, invalidation, policy freshness |
| Dùng staging token trong production | Mở rộng trust boundary | Environment-bound identities |
| Cùng cloud org mặc định cross-account | Escalation theo trust policy rộng | Explicit cross-account grants |
| Khi policy lỗi thì allow | Fail-open | Deny/hold theo risk |
| Log chỉ ghi system | Mất initiator/delegation | Audit actor và executor riêng |
| Chỉ scan dependency là đủ | Không thấy lỗi tích hợp | Threat modeling và negative tests |
| Chỉ test happy path với admin | Không kiểm thử ranh giới | Least privilege, cross-tenant tests |
| Không có phương án revoke một service | Incident lan rộng | Identity separation, recovery drill |

## 27. Checklist review thiết kế

### 27.1. Identity và trust boundary

- [ ] Đã vẽ dữ liệu, control flow và tất cả boundary mới.
- [ ] Mọi workload có danh tính riêng hoặc được phân tách theo rủi ro.
- [ ] Token/mTLS xác minh issuer, audience, expiry và peer identity đúng.
- [ ] Không tin header hoặc tenant ID do client tự khai.
- [ ] Role của ứng dụng A không tự động thành role của B.
- [ ] Có contract rõ khi dùng federation hoặc on-behalf-of delegation.
- [ ] Staging/prod và cloud account được phân tách quyền.
- [ ] Có phương án revoke credential/role cho từng component.

### 27.2. Authorization và dữ liệu

- [ ] Mỗi action/resource/tenant được kiểm tra tại boundary phù hợp.
- [ ] Worker/queue không mặc định tin command từ nội bộ.
- [ ] DB, IAM, storage policy giới hạn quyền tối thiểu.
- [ ] Có test deny cho các scope không thuộc nhiệm vụ.
- [ ] Data classification, purpose, sharing và retention được xác định.
- [ ] Output không chứa field/dữ liệu ngoài phạm vi.
- [ ] Không suy trust có tính bắc cầu giữa các service.
- [ ] Có cơ chế khi quyền thay đổi giữa enqueue và execute.

### 27.3. Resilience và observability

- [ ] Khi identity/policy unavailable, hành vi an toàn rõ ràng.
- [ ] Token, cache và delegation có expiry/freshness phù hợp.
- [ ] Queue hỗ trợ retry, idempotency và event version.
- [ ] Audit gắn initiator, executor, tenant, resource và outcome.
- [ ] Có detection cho access denied, token sai audience, credential misuse.
- [ ] Có giám sát producer im lặng, audit gap và config drift.
- [ ] Có runbook cô lập một component và giữ bằng chứng.
- [ ] Release/rollback không mở rộng scope hoặc mất security controls.

### 27.4. Bằng chứng kiểm thử

- [ ] Có positive test và negative test theo từng boundary.
- [ ] Có cross-tenant, spoofed identity, token misuse và confused deputy test.
- [ ] Có fault injection cho policy, queue, storage và token expiry.
- [ ] Có kiểm thử environment isolation và IAM deny.
- [ ] Test dùng synthetic data, tránh rò dữ liệu thật.
- [ ] Kết quả gắn artifact/policy version, ID nguồn và owner.
- [ ] PASS/FAIL/BLOCKED/PARTIAL được phân biệt rõ.
- [ ] Bài test critical không bị đánh dấu PASS nếu chưa chạy.

## 28. Bài tập tình huống

### Tình huống A — “Chúng ta cùng công ty”

Team Data muốn gọi API Billing từ Analytics Worker. Billing cho phép mọi request đến từ VPC của công ty mà không cần identity riêng.

**Yêu cầu:** xác định tối thiểu ba giả định tin cậy sai và thiết kế lại kiểm soát.

**Gợi ý:** VPC không phải principal; network location không chứng minh resource AuthZ; workload có thể bị chiếm quyền. Dùng identity riêng, audience/scope, API tổng hợp, IAM/network deny cho đường không cần và negative tests.

### Tình huống B — JWT hợp lệ nhưng sai audience

Một token được phát cho Learning API được Billing Service chấp nhận vì chữ ký và thời hạn đúng, bỏ qua audience.

**Yêu cầu:** giải thích vì sao đây là lỗi và cần kiểm thử gì.

**Gợi ý:** xác thực token phải bao gồm intended recipient. Test token issuer đúng nhưng audience sai, token có scope không phù hợp và token được phát ở environment khác.

### Tình huống C — Worker tin message

Một client gửi job với tenant_id=B. Learning API chỉ kiểm tra user đã đăng nhập; worker tin payload và truy cập DB bằng service account toàn quyền.

**Yêu cầu:** xác định confused deputy và đề xuất kiểm soát ở ba lớp.

**Gợi ý:** xác minh tenant/resource AuthZ khi enqueue, kiểm tra provenance và quyền ở worker, giới hạn DB IAM/row-level access. Test cross-tenant và kiểm tra dữ liệu thật không bị xuất.

### Tình huống D — Hai service dùng chung credential

Identity Service và Notification Service dùng chung API key. Khi Notification Service bị xâm nhập, attacker có thể gọi endpoint quản lý danh tính.

**Yêu cầu:** đề xuất kiến trúc credential mới và cách diễn tập incident.

**Gợi ý:** service identities riêng, audience/scope riêng, secret rotation, network/IAM segmentation; kiểm thử thu hồi Notification không ảnh hưởng Identity.

### Tình huống E — Support role được dịch máy móc

Một support agent có role Admin trong CRM được tự động ánh xạ thành Admin trong Learning Platform, cho phép xem dữ liệu mọi tenant.

**Yêu cầu:** xác định tại sao federation identity không đủ.

**Gợi ý:** role mapping theo ứng dụng, purpose, tenant, approval và thời hạn; không coi tên role chung là quyền tương đương. Test agent khác tenant, hết hạn grant và không có ticket hợp lệ.

### Tình huống F — Policy unavailable

Billing authorization service bị lỗi. API fallback cho các service trong VPC truy cập invoice để “giữ availability”.

**Yêu cầu:** đánh giá theo nguyên tắc mặc định an toàn.

**Gợi ý:** hành động nhạy cảm phải deny/hold khi không xác minh quyền; degraded mode có thể tạm dừng tính năng invoice, không mở quyền. Kiểm thử failure mode và audit.

### Tình huống G — Event cũ ghi đè quyền mới

Một quyền đã bị thu hồi ở Identity Service, nhưng event ROLE_GRANTED cũ từ queue đến sau khiến cache ở worker cấp lại quyền.

**Yêu cầu:** mô tả giải pháp.

**Gợi ý:** monotonic version, compare-and-set, event dedup, freshness và recheck tại execution boundary.

### Tình huống H — Data leak dù endpoint có AuthZ

Analytics API kiểm tra user có quyền xem tổng hợp, nhưng response trả kèm raw row dưới trường debug_info cho cùng team nội bộ.

**Yêu cầu:** xác định lớp phòng vệ còn thiếu và test phù hợp.

**Gợi ý:** output allowlist, classification, data minimization, response contract và negative fixtures chứa field nhạy cảm. AuthZ đối với endpoint không tự cho phép mọi field bên trong response.

## 29. Kết luận

**Trust không tăng chỉ vì cùng tổ chức** là một nguyên tắc thiết kế trọng tâm của hệ thống phân tán an toàn. Sở hữu chung, cùng mạng, cùng IdP, cùng cloud account hoặc cùng cluster có thể giúp thiết lập một số hạ tầng quản trị, nhưng không tự chứng minh quyền truy cập đối với một tài nguyên hoặc mục đích cụ thể.

Khi kết hợp nhiều thành phần, hệ thống cần xác minh danh tính theo nguồn đáng tin, kiểm tra quyền tại ranh giới phù hợp, giới hạn scope và dữ liệu, kiểm tra lại quyền khi tác vụ thực thi, bảo vệ message và token khỏi replay/sai audience, đồng thời có audit và phương án cô lập khi một thành phần bị chiếm quyền. Quyền cần được cấp **tường minh, tối thiểu, có thể thu hồi và có bằng chứng kiểm thử**.

Một kiến trúc có khả năng chống chịu không hỏi “service này có phải của công ty mình không?” như điều kiện quyết định cuối cùng; nó hỏi **service này là ai, cần làm gì, trên dữ liệu nào, theo căn cứ nào, trong trạng thái nào, và chuyện gì xảy ra nếu service đó sai hoặc bị xâm nhập?** Trả lời được những câu hỏi đó tại mọi trust boundary là cách bảo vệ toàn bộ hệ thống khi các thành phần tiếp tục được mở rộng và tái kết hợp.
