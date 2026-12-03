# Accountability trong secure design

> **Chương:** Accountability  
> **Phạm vi:** Security Design — Secure Design Principles  
> **Trọng tâm:** Thiết kế hệ thống sao cho hành động nhạy cảm có thể được gắn với đúng chủ thể, quyền hạn, ngữ cảnh và bằng chứng đủ tin cậy để kiểm tra, điều tra và quy trách nhiệm.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **accountability** trong thiết kế an toàn và phân biệt với xác thực, phân quyền, khả năng quan sát, khả năng truy vết và non-repudiation.
2. Xác định **ai thực sự khởi tạo, ai thực thi, trên tài nguyên nào, theo quyền nào, kết quả ra sao** trong một luồng đồng bộ hoặc bất đồng bộ.
3. Chọn sự kiện cần ghi nhận, thiết kế cấu trúc audit event và đặt điểm sinh sự kiện ở các **ranh giới tin cậy**.
4. Thiết kế đường ghi audit có khả năng duy trì bằng chứng trước lỗi hạ tầng, hành vi giả mạo, sửa/xóa log và sự cố đồng bộ dữ liệu.
5. Cân bằng yêu cầu quy trách nhiệm với đặc quyền tối thiểu, quyền riêng tư, lưu giữ dữ liệu và chi phí vận hành.
6. Đưa ra tiêu chí kiểm thử, giám sát và câu hỏi review kiến trúc trước khi triển khai.

## 1. Accountability là gì?

**Accountability** là thuộc tính cho phép hệ thống và tổ chức xác định, giải thích và kiểm tra trách nhiệm đối với các hành động hoặc quyết định có ảnh hưởng đến tài nguyên. Trong bảo mật hệ thống, câu hỏi không dừng ở việc “đã có thao tác xóa tài liệu”, mà phải tiến tới:

- Chủ thể nào khởi tạo yêu cầu? Danh tính đó đã được xác thực bằng cơ chế nào?
- Thành phần nào thực sự thực thi hành động, có nhân danh người dùng hoặc dịch vụ khác hay không?
- Hành động tác động đến tài nguyên, tenant, phiên bản và phạm vi quyền nào?
- Hệ thống đã ra quyết định cho phép hay từ chối dựa trên chính sách nào?
- Sự kiện đã xảy ra lúc nào, theo thứ tự nào, có kết quả và tác động thực tế ra sao?
- Có thể kiểm chứng dữ liệu ghi nhận đã được bảo vệ khỏi sửa đổi, xóa hoặc dựng lại về sau hay không?
- Ai chịu trách nhiệm xử lý khi hành động sai quy định hoặc khi hệ thống không cung cấp đủ bằng chứng?

Accountability vì thế là **thuộc tính xuyên suốt thiết kế**: danh tính đáng tin cậy, quyền hạn rõ ràng, điểm thực thi được kiểm soát, bằng chứng có chất lượng và quy trình có người chịu trách nhiệm. Một dòng log riêng lẻ chưa tạo ra accountability.

### 1.1. Phân biệt các khái niệm dễ nhầm

| Khái niệm | Câu hỏi chính | Quan hệ với accountability |
|---|---|---|
| **Authentication (xác thực)** | Chủ thể đang tự nhận là ai, được kiểm tra bằng gì? | Tạo tiền đề gắn hành động với một danh tính. |
| **Authorization (phân quyền)** | Chủ thể có được phép làm hành động này trên tài nguyên này? | Làm rõ căn cứ cấp/từ chối quyền và giới hạn trách nhiệm. |
| **Auditability (khả năng kiểm toán)** | Có đủ sự kiện và ngữ cảnh để tái dựng điều đã xảy ra? | Là một năng lực cung cấp bằng chứng phục vụ accountability. |
| **Traceability (khả năng truy vết)** | Các bước trong chuỗi xử lý liên kết với nhau như thế nào? | Liên kết hành động qua nhiều service, job và tài nguyên. |
| **Observability (khả năng quan sát)** | Hệ thống đang hoạt động thế nào, lỗi ở đâu? | Hỗ trợ chẩn đoán; metrics và trace kỹ thuật không mặc nhiên đủ làm chứng cứ audit. |
| **Non-repudiation (khó phủ nhận hành vi)** | Có bằng chứng mạnh để chống lại việc hợp lý hóa lời phủ nhận? | Có thể hỗ trợ accountability khi có chữ ký, quy trình và quản lý khóa thích hợp; không đồng nhất với việc ghi log. |

Ví dụ: một request có mã trace cho phép tìm ra service bị lỗi, nhưng nếu sự kiện không chứa danh tính đã xác thực, tài nguyên và kết quả phân quyền thì **có traceability nhưng chưa đủ accountability**. Ngược lại, biết một nhân viên đã đăng nhập không chứng minh nhân viên đó trực tiếp thực hiện mọi hành động của service sau đăng nhập.

### 1.2. Mức độ bằng chứng

Độ tin cậy của một sự kiện phụ thuộc vào cách nó được tạo ra và bảo vệ:

1. **Tự khai báo:** trình duyệt gửi “user_id = A” trong body; thông tin này có thể bị giả mạo.
2. **Có ngữ cảnh máy chủ:** hệ thống xác thực token rồi tự lấy ID chủ thể và thông tin quyền từ nguồn tin cậy.
3. **Có dấu vết quyết định:** ghi thêm action, resource, tenant, policy version, kết quả kiểm tra quyền.
4. **Có bảo đảm toàn vẹn và độ bền:** sự kiện được lưu bền, chuyển sang kho audit với quyền độc lập, có kiểm tra tính đầy đủ và chống sửa đổi.
5. **Có khả năng kiểm chứng độc lập:** đối chiếu với giao dịch nghiệp vụ, dấu thời gian, chữ ký hoặc chuỗi băm, nguồn log khác và quy trình xử lý sự cố.

Không nên tuyên bố mức 5 chỉ vì cơ sở dữ liệu audit có cột timestamp hoặc vì hệ thống dùng HTTPS. HTTPS bảo vệ dữ liệu trên đường truyền, không ngăn người có quyền trên hệ thống sửa lịch sử sau khi lưu.

## 2. Bối cảnh: secure design cần giải quyết điều gì?

Xét nền tảng quản lý tài liệu cho nhiều tổ chức (**multi-tenant**). Nhân viên có thể đọc, sửa và chia sẻ tài liệu; quản trị viên có thể cấp quyền; một worker chạy nền tạo bản xuất dữ liệu; đội vận hành có cơ chế truy cập khẩn cấp.

Nếu hệ thống chỉ ghi “DELETE document=123”, điều tra khó trả lời: yêu cầu đến từ tổ chức nào, chủ sở hữu có cho phép hay không, ai ủy quyền, service nào xóa thực tế và xóa thành công hay mới được xếp hàng. Nếu bất kỳ client nào cũng có thể gửi trường “actor”, một kẻ tấn công có thể đẩy trách nhiệm sang người khác.

Bài toán thiết kế gồm ba tầng:

- **Ngăn hành vi không được phép:** dùng xác thực mạnh, phân quyền theo tài nguyên, đặc quyền tối thiểu, mặc định từ chối.
- **Ghi nhận hành vi có ý nghĩa:** tại nơi xác thực, quyết định quyền và thay đổi trạng thái, sinh bằng chứng gắn với danh tính đáng tin cậy.
- **Giữ khả năng truy cứu:** lưu bền, bảo vệ và sử dụng bằng chứng qua nhiều service, hệ thống lưu trữ và quy trình vận hành.

Accountability được xem cùng với **phòng vệ chiều sâu**, **giảm bề mặt tấn công** và **xử lý lỗi theo hướng an toàn**. Kiến trúc phải đánh giá khả năng mất bằng chứng ngay từ bước thiết kế, không chờ đến khi xảy ra sự cố.

## 3. Mô hình chủ thể và hành động

Để ghi nhận đúng trách nhiệm, trước hết phải dùng ngôn ngữ nhất quán.

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| **Principal** | Danh tính đã xác thực của thực thể đang yêu cầu một thao tác. | Người dùng U42, service account svc-export. |
| **Actor / initiator** | Thực thể khởi tạo quyết định hoặc luồng xử lý cần quy trách nhiệm. | U42 nhấn “Xuất dữ liệu”. |
| **Executor** | Tiến trình hoặc danh tính thực sự thực thi bước kỹ thuật. | Worker chạy bằng svc-export. |
| **Subject / target** | Đối tượng bị tác động trong hành động nghiệp vụ; không nhất thiết là người thực thi. | Tài khoản U77 bị đổi vai trò. |
| **Resource** | Tài nguyên được đọc, thay đổi, chia sẻ hoặc xóa. | Tài liệu doc-88 trong tenant T9. |
| **Action** | Hành vi đã được chuẩn hóa thành tên dễ kiểm toán. | document.export, member.role.change. |
| **Decision** | Kết luận của điểm kiểm soát quyền. | allow hoặc deny, kèm lý do/chính sách. |
| **Outcome** | Kết quả thực thi thực tế, khác với quyết định cho phép. | success, failed, partial, queued. |
| **Evidence** | Sự kiện, liên kết và xác nhận được giữ để tái dựng hành động. | Event ID, policy version, transaction ID. |

**Actor không luôn bằng executor.** Người dùng có thể khởi tạo tác vụ; worker thực thi sau vài phút. Audit cần ghi được cả hai và quan hệ giữa chúng. Với hành động tự động theo lịch, actor nghiệp vụ có thể là hệ thống/automation theo một lịch đã được phê duyệt, còn executor là service account đang chạy job.

**Không nhập nhằng “thay mặt cho” với “đăng nhập bằng”.** Khi quản trị viên hỗ trợ người dùng, cần ghi quản trị viên thực tế, tài khoản mục tiêu, lý do và cơ chế ủy quyền. Ghi mỗi tên người dùng bị hỗ trợ sẽ che mất danh tính người thực hiện.

### 3.1. Câu hỏi chuẩn cho một sự kiện nhạy cảm

Một bản ghi tốt có thể trả lời theo cấu trúc:

> **Ai** (principal/actor/executor) đã **yêu cầu hoặc thực hiện việc gì** (action) trên **đối tượng nào** (resource/tenant), **dưới quyền gì** (decision/policy/delegation), **khi nào** (time/ordering), **bằng luồng nào** (request/job/correlation), và **kết quả thực tế** (outcome) là gì?

Đối với dữ liệu nhạy cảm, câu trả lời cần chính xác **đủ dùng** mà không đưa nguyên văn dữ liệu bí mật vào log.

## 4. Threat model cho accountability

Khi xác định ranh giới tin cậy, hãy xét cả kẻ tấn công bên ngoài, người nội bộ sử dụng quyền sai mục đích, tài khoản dịch vụ bị lộ, tác vụ chạy tự động và lỗi hệ thống.

| Nguy cơ | Tình huống | Hệ quả | Biện pháp thiết kế |
|---|---|---|---|
| **Giả mạo tác giả hành động** | Client tự điền actor_id của người khác. | Quy trách nhiệm sai. | Chỉ lấy danh tính từ phiên/token được máy chủ xác minh; bỏ qua actor tự khai báo. |
| **Lẫn tenant** | Request tenant T1 làm thay đổi tài nguyên T2. | Rò rỉ dữ liệu và sai phạm vi audit. | Xác thực tenant dựa trên principal và ràng buộc truy vấn tài nguyên; kiểm tra quyền trên đối tượng thực. |
| **Đứt chuỗi ủy quyền** | Worker chỉ còn service account, mất người khởi tạo. | Không xác định được trách nhiệm nghiệp vụ. | Truyền thông tin khởi tạo đã được ký/xác nhận hoặc tra cứu theo job ID ở nguồn máy chủ; ghi cả executor. |
| **Mất sự kiện** | Database commit thành công nhưng gửi audit qua mạng thất bại. | Có thay đổi mà không có bằng chứng. | Transactional outbox cho thay đổi nội bộ; retry, reconciliation và cảnh báo backlog. |
| **Sửa hoặc xóa lịch sử** | Người có quyền hệ thống sửa log sau sự cố. | Bằng chứng bị phá hoại. | Kho tách biệt, quyền append-only/immutable phù hợp, giám sát xóa và cơ chế kiểm tra toàn vẹn. |
| **Trùng lặp khi retry** | Message được giao ít nhất một lần. | Đếm sai số lần thực hiện hoặc hiểu sai hậu quả. | Event ID, operation ID và xử lý idempotent; phân biệt yêu cầu với hiệu lực. |
| **Rò rỉ dữ liệu từ log** | Ghi access token, mật khẩu, payload tài liệu. | Log trở thành bề mặt tấn công. | Tối thiểu hóa dữ liệu, lọc bí mật, kiểm soát truy cập, thời hạn lưu. |
| **Làm ngập hoặc né audit** | Kẻ tấn công tạo nhiều request lỗi. | Mất tín hiệu quan trọng, đầy kho. | Rate limit hợp lý, quota, ưu tiên sự kiện quan trọng, báo động mất nguồn log. |
| **Sai dấu thời gian** | Đồng hồ service lệch, job chạy lại. | Tái dựng thứ tự sai. | Đồng bộ thời gian, ghi event time và ingest time, sequence/transaction ID. |
| **Lạm dụng truy cập khẩn cấp** | Người vận hành dùng quyền tạm mà không để lại lý do. | Không xác định được cấp phép và mục đích. | Quy trình break-glass, giới hạn thời gian, giám sát đặc biệt và review sau sử dụng. |

Threat model phải chỉ ra **điểm kẻ tấn công có quyền ghi log, chỉnh đồng hồ, đổi policy hoặc tác động vào đường truyền**. Tăng số lượng log không bù được việc toàn bộ đường bằng chứng chịu sự kiểm soát của cùng một tài khoản bị xâm nhập.

## 5. Kiến trúc tham chiếu: từ yêu cầu đến bằng chứng

~~~mermaid
flowchart LR
    U["Người dùng / hệ thống gọi"] --> G["Gateway và xác thực"]
    G --> A["API nghiệp vụ"]
    A --> P["Điểm kiểm tra quyền"]
    P --> A
    A --> D[("CSDL nghiệp vụ")]
    A --> O[("Audit outbox cùng transaction")]
    O --> R["Relay và retry"]
    R --> L[("Kho audit tách biệt")]
    L --> S["Tra cứu, cảnh báo, điều tra"]
    A --> Q["Hàng đợi tác vụ"]
    Q --> W["Worker có danh tính dịch vụ"]
    W --> P
    W --> O2[("Outbox của worker")]
    O2 --> R
~~~

Sơ đồ trên minh họa ý tưởng, không bắt buộc mọi triển khai phải có đúng các service này. Các nguyên tắc chính:

1. **Danh tính được xác minh tại nơi tin cậy:** gateway hoặc service xác thực token, kiểm tra issuer, audience, hạn sử dụng và các ràng buộc liên quan. Service phía sau chỉ tin ngữ cảnh đã được bảo vệ đúng cách.
2. **Quyết định quyền đặt sát thao tác:** policy engine hoặc lớp phân quyền kiểm tra action, resource, tenant, trạng thái tài nguyên và quyền tại thời điểm cần thiết.
3. **Đường ghi nghiệp vụ và audit được phối hợp:** thay đổi quan trọng có bằng chứng bền vững ngay tại transaction boundary nếu khả thi.
4. **Kho audit có miền quản trị riêng:** giảm khả năng service nghiệp vụ hoặc người vận hành có thể xóa toàn bộ lịch sử.
5. **Luồng bất đồng bộ bảo toàn ngữ cảnh:** job được cấp ID, ghi nguồn khởi tạo đáng tin cậy và danh tính worker thực thi, đồng thời kiểm soát việc cấp quyền cho job.
6. **Giám sát sự vắng mặt của sự kiện:** phát hiện relay dừng, nguồn mất heartbeat, backlog tăng hoặc khoảng trống sequence.

### 5.1. Ranh giới tin cậy thường gặp

**Client → gateway:** mọi header, body, user_id, tenant_id và địa chỉ IP do client khai báo đều phải xem là không đáng tin cho đến khi được kiểm tra. Thông tin IP qua reverse proxy chỉ có ý nghĩa nếu thiết lập danh sách proxy tin cậy và loại bỏ header giả.

**Gateway → service:** nếu truyền danh tính bằng header nội bộ, phải ngăn client gửi trực tiếp header đó, xác thực service-to-service và giới hạn đường truy cập. Trong mô hình dùng token, service phải kiểm tra audience và phạm vi quyền phù hợp.

**Service → queue → worker:** một message là dữ liệu, không phải chứng cứ độc lập về quyền. Worker xác thực nguồn, kiểm tra quyền cần thiết tại thời điểm thực thi hoặc kiểm tra một capability có phạm vi/thời hạn rõ ràng; tránh lấy nguyên claims từ payload tùy ý.

**Service → audit collector:** bên phát chỉ có quyền ghi phạm vi cần thiết. Collector xác thực nguồn, kiểm soát schema, gắn thời điểm nhận và bảo vệ bằng chứng khỏi sửa/xóa.

**Người điều tra → kho audit:** khả năng đọc bằng chứng cũng là quyền nhạy cảm. Truy cập, xuất và xóa theo chính sách lưu giữ cần được ghi nhận và review.

## 6. Liên kết danh tính qua nhiều bước

Một hành động có thể có nhiều lớp danh tính:

- **authenticated_principal:** danh tính mà điểm xác thực đã xác minh.
- **initiated_by:** người hoặc tác vụ đã khởi tạo nhu cầu nghiệp vụ.
- **executed_by:** service account hoặc process thực hiện bước hiện tại.
- **on_behalf_of:** chủ thể mà hệ thống được phép hành động thay mặt, nếu có.
- **delegation_context:** ai cấp quyền ủy nhiệm, phạm vi, thời điểm hết hạn và bằng chứng phê duyệt.
- **affected_subject:** tài khoản hoặc tài nguyên bị tác động, không phải danh tính người làm.

Ví dụ, U42 yêu cầu xuất bộ tài liệu; API tạo job J7; worker svc-export xử lý. Nếu worker chỉ ghi “svc-export tải 2.000 tài liệu” thì xác định được executor nhưng **thiếu người khởi tạo**. Nếu worker ghi “U42 tải 2.000 tài liệu” thì lại che mất thực tế hành động do job tự động thực hiện. Cách đúng là lưu cả initiated_by=U42, executed_by=svc-export, job_id=J7, tenant=T9, action=document.export, outcome=success và thời điểm worker kết thúc.

Không nên biến request_id hay trace_id thành bằng chứng nhận dạng. Chúng dùng để **liên kết** sự kiện, không thay thế xác thực. Request ID nhận từ client cần được chuẩn hóa hoặc tạo lại phía tin cậy; các ID trong log phải được chống tiêm ký tự xuống dòng, phân tách hay điều khiển định dạng.

### 6.1. Ủy quyền và hành động khẩn cấp

Đối với hỗ trợ khách hàng, delegation, impersonation hoặc break-glass, yêu cầu thiết kế bổ sung gồm:

- Kiểm tra tư cách người ủy quyền và người nhận quyền; ghi rõ phạm vi được phép và thời hạn.
- Giới hạn hành động bằng đặc quyền tối thiểu; không mặc định chuyển quyền toàn bộ.
- Khi đóng vai người dùng, giữ cả danh tính quản trị viên thật và danh tính đang đại diện.
- Với break-glass, yêu cầu lý do, thời hạn tự hết, cảnh báo, người review sau phiên và bằng chứng dùng quyền.
- Với phê duyệt hai người, ghi riêng hành động đề xuất và phê duyệt; kiểm tra người phê duyệt không đồng thời là người đề xuất nếu chính sách yêu cầu tách nhiệm vụ.
- Với agent tự động, ghi chủ sở hữu automation, phiên bản cấu hình, phạm vi quyền được cấp và quyết định cần xác nhận của con người.

## 7. Phân quyền là một phần của chuỗi trách nhiệm

Một hành động chỉ có ý nghĩa khi đặt cạnh quyết định quyền. Audit nên giúp phân biệt:

1. **Request:** chủ thể đã đề nghị làm gì.
2. **Decision:** policy cho phép, từ chối hoặc yêu cầu phê duyệt bổ sung.
3. **Execution:** service có bắt đầu thực thi không.
4. **Effect:** dữ liệu/hệ thống thay đổi thế nào.
5. **Confirmation:** kết quả cuối cùng đã được xác nhận hay vẫn pending.

Ví dụ: policy cho phép export, nhưng job thất bại vì storage hết chỗ. Ghi outcome=success ngay khi policy trả allow là sai về mặt accountability.

Đối với hành động thay đổi quyền, cần lưu tham chiếu **policy version**, loại kiểm tra quyền, resource scope và mã lý do ở mức không tiết lộ quy tắc nhạy cảm cho người dùng trái phép. Quyết định quyền phải do service có thẩm quyền thực hiện; log không thay thế enforcement.

Áp dụng các nguyên tắc an toàn:

- **Least privilege:** người dùng và service chỉ có quyền cần thiết, giới hạn theo resource/tenant/time.
- **Fail secure:** nếu không thể xác minh danh tính hoặc không thể xác định quyền, mặc định từ chối.
- **Separation of duties:** các thao tác có rủi ro cao như thay đổi chính sách audit, cấp quyền cao nhất hoặc xóa dữ liệu dài hạn cần cân nhắc phê duyệt độc lập.
- **Complete mediation:** kiểm tra quyền tại mọi đường thực thi, kể cả API quản trị, batch job, retry và đường hỗ trợ nội bộ; tránh “đường tắt” bỏ qua audit.
- **Defense in depth:** quyền ghi sự kiện, quyền quản trị kho log, quản lý khóa và quyền xem bằng chứng không nên tập trung vào một chủ thể.

## 8. Thiết kế sự kiện audit có cấu trúc

Không phải mọi thông điệp vận hành đều là audit event. Sự kiện audit cần có ý nghĩa nghiệp vụ hoặc bảo mật, tên nhất quán, schema xác định và quy tắc lưu giữ.

### 8.1. Các trường cốt lõi

| Nhóm | Trường gợi ý | Nguyên tắc |
|---|---|---|
| Định danh sự kiện | event_id, schema_version | ID duy nhất, schema có phiên bản; hỗ trợ xử lý trùng và nâng cấp schema. |
| Thời gian | occurred_at, recorded_at | UTC với độ chính xác phù hợp; phân biệt thời điểm sự việc và thời điểm hệ thống nhận. |
| Hành động | action, outcome, reason_code | Tên thống nhất; result đủ diễn giải success/deny/failure/partial/queued. |
| Danh tính | actor_id, actor_type, executed_by | Lấy từ nguồn xác thực; trường không áp dụng dùng null có ngữ nghĩa. |
| Ủy quyền | on_behalf_of, delegation_id | Chỉ ghi khi có quan hệ ủy nhiệm được xác minh. |
| Tài nguyên | resource_type, resource_id, tenant_id | Đủ phân biệt đối tượng, nhưng không sao chép nội dung bí mật. |
| Căn cứ quyền | policy_id, policy_version, decision | Gắn với quyết định kiểm soát truy cập tại thời điểm thao tác. |
| Liên kết | request_id, trace_id, operation_id, job_id | Phục vụ nối các sự kiện; không coi là chứng cứ danh tính. |
| Nguồn sự kiện | service, environment, source_identity | Chỉ rõ component tạo, môi trường và kênh phát. |
| Ngữ cảnh | client_app, risk_level, approval_id | Chỉ thêm khi thực sự cần điều tra hoặc đáp ứng yêu cầu kiểm toán. |

Khi một trường có khả năng chứa dữ liệu cá nhân, cần định nghĩa mục đích thu thập, phạm vi hiển thị và thời hạn lưu. Địa chỉ IP, user-agent và định vị có thể hỗ trợ điều tra nhưng cũng có rủi ro riêng tư và không đảm bảo nhận diện một con người.

### 8.2. Ví dụ event JSON

~~~json
{
  "event_id": "evt-7d2c8b4a",
  "schema_version": "1.0",
  "occurred_at": "2026-11-05T08:15:30.123Z",
  "recorded_at": "2026-11-05T08:15:30.180Z",
  "action": "member.role.change",
  "decision": "allow",
  "outcome": "success",
  "reason_code": "ROLE_CHANGE_APPROVED",
  "actor": {
    "id": "U42",
    "type": "human",
    "auth_method": "federated_sso"
  },
  "executed_by": {
    "id": "iam-api",
    "type": "service"
  },
  "tenant_id": "T9",
  "resource": {
    "type": "tenant_member",
    "id": "U77"
  },
  "change": {
    "field": "role",
    "before": "viewer",
    "after": "editor"
  },
  "authorization": {
    "policy_id": "tenant-role-admin",
    "policy_version": "v14"
  },
  "request_id": "req-e92f",
  "operation_id": "op-2041",
  "source": {
    "service": "identity-service",
    "environment": "production"
  }
}
~~~

Đây là **dữ liệu minh họa**. ID không phải giá trị nhận dạng thực tế và sự kiện không lưu token, cookie hay nội dung tài liệu. Với dữ liệu thay đổi nhạy cảm, thay giá trị trước/sau bằng nhãn loại thay đổi hoặc bản tham chiếu được bảo vệ nếu mục tiêu kiểm toán không đòi hỏi nội dung.

### 8.3. Danh mục sự kiện theo mục đích

| Lĩnh vực | Sự kiện nên xem xét | Vì sao cần |
|---|---|---|
| Đăng nhập | auth.login.success, auth.login.failed, auth.mfa.changed | Phát hiện đăng nhập bất thường và thay đổi yếu tố xác thực. |
| Quyền truy cập | authorization.denied, role.assigned, permission.revoked | Chứng minh giới hạn quyền, phát hiện leo thang đặc quyền. |
| Dữ liệu quan trọng | document.export, document.deleted, document.shared | Truy nguyên hành động có tác động đến dữ liệu. |
| Quản trị | policy.changed, audit.config.changed, service_key.rotated | Giải thích thay đổi khả năng kiểm soát và bằng chứng. |
| Phê duyệt | approval.requested, approval.granted, approval.rejected | Dựng lại chuỗi ra quyết định nhiều người. |
| Hành động khẩn cấp | privileged_session.started, break_glass.used | Phát hiện và đánh giá việc dùng quyền đặc biệt. |
| Tự động hóa | job.created, job.started, job.completed, job.failed | Liên kết yêu cầu nghiệp vụ với executor tự động. |
| Hạ tầng audit | audit.source_missing, audit.delivery_failed | Phát hiện khoảng trống trong chính năng lực quy trách nhiệm. |

Chọn sự kiện dựa trên **rủi ro và mục tiêu điều tra**. Không nhất thiết ghi từng lệnh đọc thông thường vào kho audit vĩnh viễn, nhưng xuất hàng loạt tài liệu nhạy cảm, thay đổi quyền hoặc thay đổi cấu hình bảo mật thường cần dấu vết riêng.

### 8.4. Nguyên tắc thiết kế nội dung event

- **Có cấu trúc:** dùng JSON hoặc định dạng có schema thay cho câu văn tự do khó truy vấn.
- **Có ngữ nghĩa:** phân biệt hành động được đề nghị, được cho phép, đã bắt đầu và đã hoàn tất.
- **Nhất quán:** tên action, mã outcome và resource type giữ nguyên nghĩa giữa các service.
- **Có tính liên kết:** event_id riêng; operation_id ổn định cho một thao tác nghiệp vụ; job_id cho luồng bất đồng bộ.
- **An toàn khi ghi:** escape/validate trường đầu vào để chống log injection; giới hạn độ dài.
- **Có dấu nguồn:** xác định service và mức tin cậy; client telemetry không được đánh đồng với server audit.

## 9. Bảo đảm ghi nhận không bị mất hoặc sai thứ tự

### 9.1. Bẫy dual write

Một implementation thường gặp:

1. Service cập nhật quyền của U77 trong database.
2. Service gửi event sang hệ thống log qua HTTP.
3. Service trả kết quả thành công.

Nếu bước 1 commit nhưng bước 2 thất bại, quyền đã đổi mà sự kiện biến mất. Nếu ghi audit trước rồi bước 1 thất bại, log lại có thể ghi nhầm rằng thay đổi đã thành công.

**Transactional outbox** là một cách giải cho thay đổi nằm trong cùng cơ sở dữ liệu: transaction ghi cả dữ liệu nghiệp vụ và hàng outbox; một relay chuyển sự kiện từ outbox đến kho audit sau khi commit.

~~~mermaid
sequenceDiagram
    participant API as API
    participant DB as Database
    participant Relay as Outbox relay
    participant Audit as Audit store
    API->>DB: BEGIN
    API->>DB: UPDATE member role
    API->>DB: INSERT outbox event
    API->>DB: COMMIT
    DB-->>API: Committed
    Relay->>DB: Read pending outbox
    Relay->>Audit: Publish event with event_id
    Audit-->>Relay: Ack durable receipt
    Relay->>DB: Mark delivered
~~~

Tính chất cần hiểu chính xác:

- Commit DB bảo đảm **thay đổi và bản ghi outbox** cùng tồn tại hoặc cùng rollback.
- Sự kiện đến kho audit có thể **trễ**; cần theo dõi backlog và retry.
- Relay có thể gửi lặp sau timeout. Consumer cần idempotency theo event_id.
- “Exactly once” xuyên qua DB, mạng và nhiều hệ thống không mặc nhiên được bảo đảm; thiết kế dựa trên at-least-once + deduplication hoặc giao thức cụ thể đã được chứng minh.
- Thay đổi ở hệ thống ngoài như gửi email, chuyển tiền, phát lệnh cho thiết bị cần state machine/operation ID, sự kiện attempted/confirmed/failed và cơ chế đối soát riêng; một transaction DB không thể bảo đảm toàn bộ tác dụng bên ngoài là atomic.

### 9.2. Khi hệ thống audit không khả dụng

Lựa chọn hành vi phụ thuộc mức độ rủi ro, được định nghĩa từ trước:

| Loại thao tác | Chính sách thiết kế thường phù hợp | Điều kiện |
|---|---|---|
| Thay đổi đặc quyền cao, xóa dữ liệu nhạy cảm | Từ chối hoặc hoãn nếu không thể lưu bền bằng chứng bắt buộc. | Có đường ghi sự kiện bền tại transaction boundary hoặc chính sách đã phê duyệt. |
| Hành động đọc thông thường | Có thể tiếp tục khi đường audit trung tâm gián đoạn nếu có buffer bền và kế hoạch phục hồi. | Rủi ro chấp nhận được, có giới hạn backlog và giám sát. |
| Đăng nhập thất bại hàng loạt | Ghi nhận ở lớp xác thực và chống làm ngập. | Không để log flood gây sập hệ thống xác thực hoặc mất tín hiệu trọng yếu. |
| Worker chạy nền | Đưa vào retry hoặc trạng thái pending cho đến khi thỏa điều kiện ghi nhận. | Xác định rõ khi nào job được coi là hoàn tất. |

Không dùng bộ nhớ tiến trình như kho bền duy nhất cho sự kiện bắt buộc. Khi dùng buffer, phải biết giới hạn, chính sách tràn và cách xác nhận sự kiện đã được thu nhận.

### 9.3. Đúng giờ và đúng trình tự

- Dùng thời gian UTC theo định dạng thống nhất, đồng bộ clock và cảnh báo drift.
- Ghi cả **occurred_at** ở nguồn và **recorded_at/ingested_at** ở collector để nhận diện độ trễ.
- Khi cần thứ tự chính xác trong một transaction, ưu tiên transaction ID, version hoặc sequence đáng tin; không suy luận toàn bộ thứ tự phân tán chỉ từ timestamp.
- Các thao tác bất đồng bộ cần trạng thái tiến triển rõ ràng: requested → authorized → queued → started → completed/failed/cancelled.
- Event được gửi muộn hoặc lặp không được tự ý sửa sự kiện gốc; thêm sự kiện hiệu chỉnh có tham chiếu.

## 10. Bảo vệ tính toàn vẹn của bằng chứng

Audit log tự nó trở thành một tài sản bảo mật quan trọng. Hệ thống cần chống xóa, sửa, chèn giả, đổi thứ tự và truy cập trái phép.

### 10.1. Các lớp kiểm soát

1. **Giới hạn quyền ghi:** service có thể append event qua giao diện được phép, không được xóa/sửa sự kiện quá khứ.
2. **Tách miền quản trị:** tách quyền ứng dụng, quyền kho audit và quyền quản lý khóa; tài khoản triển khai ứng dụng không nắm mọi quyền.
3. **Lưu trữ bất biến phù hợp:** lựa chọn WORM/object lock hoặc chính sách lưu trữ hỗ trợ giữ dữ liệu trong khoảng thời gian quy định; kiểm tra cấu hình retention.
4. **Bảo vệ truyền tải:** dùng kết nối được xác thực và mã hóa giữa producer, collector và kho.
5. **Kiểm tra toàn vẹn:** hash chain, HMAC hoặc chữ ký số có thể hỗ trợ phát hiện sửa/xóa nếu khóa, anchor và quy trình kiểm tra được bảo vệ.
6. **Sao lưu và phục hồi:** xác minh có thể đọc lại bản ghi, phát hiện khoảng trống và phục hồi sau sự cố.
7. **Giám sát quản trị:** audit riêng cho thay đổi cấu hình collector, quyền truy cập, retention, khóa và thao tác xuất bằng chứng.

### 10.2. Chuỗi băm giải quyết được gì?

Có thể xây chuỗi liên kết sự kiện theo công thức:

~~~text
digest_0 = hash(genesis_record)
digest_i = HMAC(key, digest_(i-1) || canonical(event_i))
~~~

Nếu có bản neo (anchor) hoặc digest được lưu ở nơi độc lập, người kiểm tra có thể phát hiện một số kiểu sửa và xóa sự kiện trong chuỗi. Tuy nhiên:

- Nếu kẻ tấn công có cả quyền sửa dữ liệu, khóa HMAC và nơi lưu anchor, họ có thể dựng lại chuỗi.
- Hash chain không chứng minh nội dung sự kiện ban đầu là đúng; nguồn bị xâm nhập vẫn có thể phát sự kiện giả.
- Khả năng xác minh phụ thuộc vào canonicalization, quản lý khóa, xoay khóa, thứ tự phân đoạn và quy trình kiểm tra.
- Không nên gán tính “không thể chối bỏ” về mặt pháp lý cho mọi log có hash; mức chứng cứ còn phụ thuộc danh tính, quản lý khóa và thủ tục tổ chức.

Vì vậy, bảo vệ audit là bài toán **nhiều lớp**: nguồn đáng tin, kênh truyền, kho độc lập, kiểm soát quyền, xác minh kỹ thuật và đối chiếu với dữ liệu nghiệp vụ.

## 11. Ví dụ thiết kế API thay đổi vai trò

Giả sử endpoint cho quản trị viên đổi vai trò thành viên trong một tenant. Mục tiêu là ghi lại yêu cầu bị từ chối và thay đổi đã commit, không tin actor_id hoặc tenant_id tùy ý từ payload.

~~~python
# Pseudocode Python: hàm dưới đây minh họa ranh giới bảo mật,
# không phải một API hoàn chỉnh có thể chạy trực tiếp.

def change_member_role(request):
    principal = authenticate_and_verify(request)  # issuer, audience, expiry
    tenant_id = principal.tenant_id               # từ ngữ cảnh được xác thực
    member = load_member_in_tenant(
        member_id=request.member_id,
        tenant_id=tenant_id,
    )
    if member is None:
        raise NotFound()

    decision = authorize(
        principal=principal,
        action="member.role.change",
        resource=member,
        proposed_role=request.new_role,
    )

    event_base = {
        "event_id": generate_event_id(),
        "action": "member.role.change",
        "actor_id": principal.id,
        "executed_by": "identity-service",
        "tenant_id": tenant_id,
        "resource_type": "tenant_member",
        "resource_id": member.id,
        "request_id": trusted_request_id(request),
        "policy_version": decision.policy_version,
    }

    if not decision.allowed:
        append_durable_audit({
            **event_base,
            "decision": "deny",
            "outcome": "denied",
            "reason_code": decision.reason_code,
        })
        raise Forbidden()

    # Không báo success trước khi giao dịch commit.
    with database.transaction() as tx:
        tx.update_member_role(
            tenant_id=tenant_id,
            member_id=member.id,
            new_role=request.new_role,
        )
        tx.insert_audit_outbox({
            **event_base,
            "decision": "allow",
            "outcome": "success",
            "reason_code": "ROLE_CHANGE_COMMITTED",
        })

    return {"status": "ok"}
~~~

**Điểm cần kiểm tra khi hiện thực hóa:**

- Hàm authenticate phải xác minh token/phiên, không chỉ giải mã chuỗi. Request có thể chứa thông tin do client cung cấp nhưng không được tự quyết định actor và tenant.
- Hàm tìm thành viên phải ràng buộc tenant trên chính truy vấn; quyền cũng phải kiểm tra trên **resource thực**.
- Nếu không thể lưu bền denial event mà chính sách yêu cầu, đường lỗi phải có hành vi an toàn đã định nghĩa và cảnh báo. Trường hợp xác thực thất bại trước khi có principal cần event riêng với danh tính chưa xác minh.
- Trong ví dụ, success nghĩa là **transaction đã commit**, không nghĩa là collector đã nhận ngay event. Relay cần retry, deduplication và giám sát backlog.
- Nếu DB transaction rollback, không được phát sự kiện success; có thể sinh event operation.failed riêng từ đường lỗi có kiểm soát.
- Role change ở hai request đồng thời cần kiểm tra phiên bản đối tượng/transaction isolation để không ghi ngữ nghĩa sai; với thay đổi nhạy cảm có thể cần lưu trước/sau hoặc version.
- Chỉ mã lỗi an toàn được trả về client. Thông tin nội bộ và dữ liệu nhạy cảm dùng cho điều tra phải được lưu trong hệ thống kiểm soát truy cập.

### 11.1. Chống bỏ qua đường chính

Kiến trúc chỉ audit endpoint HTTP là thiếu nếu còn các đường thay đổi khác:

- CLI bảo trì hoặc truy vấn trực tiếp database.
- Script migration và job chạy lịch.
- Công cụ hỗ trợ nội bộ, webhook và API version cũ.
- Batch import, retry, admin console và emergency access.

Cần xác định điểm thực thi chung hoặc điều khiển ở cấp dữ liệu/hạ tầng cho các đường đặc biệt. Nếu có DBA được phép thay đổi dữ liệu trực tiếp, phải có quy trình phê duyệt, log truy cập cơ sở dữ liệu, giám sát thay đổi và đối soát tương ứng. Không được giả định mọi hành động đều đi qua một controller ứng dụng.

## 12. Bảo mật và quyền riêng tư của audit log

Accountability có thể thất bại nếu hệ thống để lộ dữ liệu qua chính bằng chứng của mình. Audit log thường chứa ID người dùng, lịch sử truy cập, tài nguyên và các thông tin có thể được dùng để suy luận hoạt động cá nhân.

Một chính sách thiết kế tốt cần trả lời:

- **Mục đích:** trường nào là thiết yếu cho điều tra và tuân thủ; trường nào chỉ “ghi cho tiện”?
- **Tối thiểu hóa:** có thể dùng ID tham chiếu, loại thay đổi hoặc kết quả thay vì payload gốc không?
- **Phân loại:** event nào chứa dữ liệu cá nhân, dữ liệu nghiệp vụ nhạy cảm hoặc định danh quản trị?
- **Truy cập:** ai được xem toàn bộ sự kiện, ai chỉ được xem bản đã ẩn thông tin?
- **Lưu giữ:** thời hạn nào phù hợp yêu cầu nghiệp vụ, pháp lý và rủi ro; cơ chế xóa theo chính sách hoạt động thế nào?
- **Giải trình truy cập:** hoạt động truy vấn, tải xuống, chia sẻ và thay đổi retention được ghi nhận ra sao?
- **Chuyển dữ liệu:** hệ thống gửi event đến vùng địa lý, công cụ hoặc nhà cung cấp nào; quyền truy cập và bảo vệ ra sao?

**Không ghi** mật khẩu, access/refresh token, secret, private key, session cookie hoặc nội dung đầy đủ của tài liệu vào audit log. Các trường như email hoặc IP chỉ nên thu thập khi có mục đích cụ thể và biện pháp bảo vệ phù hợp.

Mã hóa dữ liệu khi lưu và khi truyền giúp giảm rủi ro lộ lọt, nhưng không thay thế giới hạn quyền tra cứu. Nếu sử dụng pseudonymization hoặc hashing ID, cần đánh giá rủi ro tái nhận dạng, khả năng liên kết sự kiện và cách quản lý khóa hoặc salt. Không mặc định một giá trị hash đơn giản đã là ẩn danh.

## 13. Accountability gắn với tổ chức và quy trình

Bản ghi chỉ có giá trị thực tế khi có người định nghĩa hành vi, kiểm tra cảnh báo và xử lý bất thường. Trách nhiệm cần thể hiện trong quy trình thay đổi, vận hành và ứng phó sự cố.

| Vai trò | Trách nhiệm điển hình |
|---|---|
| Product/data owner | Chỉ định hành động rủi ro cao, đối tượng chịu ảnh hưởng, yêu cầu phê duyệt và thời hạn lưu. |
| Security architect | Xác định threat model, ranh giới tin cậy, yêu cầu audit, biện pháp toàn vẹn và kiểm soát độc lập. |
| Development team | Sinh event đúng ngữ nghĩa, kiểm tra quyền tại mọi đường thực thi, xử lý lỗi và tương quan sự kiện. |
| Platform/SRE | Duy trì collector, kho log, retry, backup, phân quyền hạ tầng, thời gian đồng bộ và cảnh báo mất dữ liệu. |
| SOC/Incident response | Theo dõi tín hiệu, điều tra, giữ bằng chứng, quản lý chain of custody và cải tiến phát hiện. |
| Privacy/compliance owner | Xem xét dữ liệu cá nhân, chính sách lưu/xóa, phạm vi chia sẻ và quyền tra cứu. |

Tổ chức nhỏ có thể gộp vai trò, nhưng **quyền đánh giá và kiểm soát không nên tập trung toàn bộ vào cùng một tài khoản**. Mỗi loại sự kiện quan trọng cần có người sở hữu schema, người chịu trách nhiệm theo dõi và người phê duyệt thay đổi chính sách.

### 13.1. Chain of custody khi điều tra

Nếu audit event có thể trở thành bằng chứng sự cố, quy trình cần xác định:

1. Ai được phép trích xuất dữ liệu và dưới ticket/incident ID nào.
2. Nguồn trích xuất, khoảng thời gian, bộ lọc, phiên bản schema và múi giờ.
3. Cách xác minh tính toàn vẹn của bản sao và lưu lại dấu kiểm chứng.
4. Ai đã nhận, truy cập, chuyển giao hoặc xử lý bản sao bằng chứng.
5. Thời hạn giữ, cơ chế bảo vệ và quy trình hủy theo chính sách.

Chain of custody không làm sự kiện giả trở thành đúng, nhưng giảm nguy cơ mất tính liên tục của bằng chứng trong quá trình điều tra.

## 14. Tình huống thực tế: phát hiện xuất dữ liệu sau khi cấp quyền

**Bối cảnh:** Tenant T9 có kho tài liệu nhạy cảm. U42 là quản trị viên. U77 đang có vai trò viewer. Một worker thực hiện xuất dữ liệu theo yêu cầu bất đồng bộ.

Chuỗi hành động minh họa:

| Thời điểm UTC | Event | Đối tượng | Ý nghĩa |
|---|---|---|---|
| 08:15:30 | member.role.change, success | U42 → U77, viewer → editor | Quyền U77 được thay đổi và transaction đã commit. |
| 08:17:02 | document.export.requested | U77 → tập tài liệu D5, tenant T9 | U77 khởi tạo yêu cầu xuất. |
| 08:17:03 | document.export.authorized | U77, policy v14 | Hệ thống cho phép tại thời điểm kiểm tra. |
| 08:17:04 | job.created | J7, initiated_by U77 | API xếp hàng xử lý. |
| 08:18:11 | job.completed, success | J7, executed_by svc-export | Worker hoàn tất, ghi số lượng hoặc tham chiếu bản xuất. |
| 08:19:00 | document.export.alerted | J7, risk=high | Hệ thống cảnh báo xuất dữ liệu bất thường. |

Để đánh giá hành vi, người điều tra cần đối chiếu **mục đích cấp quyền**, **người phê duyệt**, **tài nguyên bị xuất**, **quyền hiệu lực**, **danh tính thực thi**, và **bằng chứng bản xuất đã được tạo/nhận**. Dữ liệu audit cho phép dựng chuỗi, nhưng không tự chứng minh U42 cố ý hỗ trợ hành vi xấu; cần kết hợp ticket, phê duyệt và dấu vết khác.

Giả sử log chỉ có dòng cuối “svc-export completed” thì không thể kết nối J7 với U77. Nếu log có “U77 requested export” nhưng job chưa hoàn tất, cũng không được kết luận dữ liệu đã bị xuất thành công. Thiết kế accountability xử lý chính khoảng cách giữa **ý định, quyền được cấp, thao tác và kết quả**.

### 14.1. Phân tích theo câu hỏi điều tra

- **Ai cấp quyền?** Xem event role change, actor, tenant, phiên bản quyền trước/sau và căn cứ phê duyệt.
- **Ai yêu cầu xuất?** Xem principal đã xác thực của request và job initiator liên kết.
- **Ai thực hiện kỹ thuật?** Xem executor service và phiên bản job.
- **Đã có dữ liệu rời hệ thống chưa?** Kết hợp event export, bản ghi storage/download và xác nhận bên nhận nếu cần.
- **Có khoảng trống audit không?** So sánh transaction/outbox, số lượng job, trạng thái relay và khoảng thời gian ingest.
- **Có thể tin nguồn ghi không?** Kiểm tra quyền của service, dấu toàn vẹn, thay đổi cấu hình collector và sự kiện đăng nhập đặc quyền.

## 15. Kiểm thử thiết kế accountability

Kiểm thử phải đi qua cả đường thông thường lẫn đường lỗi. Mỗi test cần có **hành vi mong đợi và bằng chứng cần thấy**, thay vì chỉ khẳng định API trả HTTP 200/403.

| Kiểm thử | Hành động thử nghiệm | Kỳ vọng |
|---|---|---|
| Giả mạo actor | Client gửi actor_id khác danh tính token. | Server bỏ qua actor tự khai báo; audit chỉ gắn danh tính đã xác thực. |
| Vượt tenant | U thuộc T1 truy cập resource của T2. | Quyền bị từ chối; không tiết lộ dữ liệu và có sự kiện phù hợp chính sách. |
| Không có quyền | User cố thay đổi role. | Không có thay đổi nghiệp vụ; decision=deny được ghi bền. |
| Rollback DB | Gây lỗi sau thao tác ghi nhưng trước commit. | Không có success event đã commit; trạng thái DB không thay đổi. |
| Collector mất kết nối | Tắt đường publish audit sau khi DB commit. | Outbox còn dữ liệu; retry hoạt động; backlog sinh cảnh báo. |
| Replay message | Gửi lặp event/job có cùng operation_id. | Không nhân đôi tác động nghiệp vụ; event tương quan và dedup đúng. |
| Bất đồng bộ | API tạo job, worker hoàn tất ở service khác. | Có initiated_by, executed_by, job_id và outcome thực tế. |
| Break-glass | Thử truy cập khẩn cấp đúng và sai quy trình. | Giới hạn quyền, thời hạn, lý do, cảnh báo và review được thực thi. |
| Sửa log | Thử sửa/xóa event bằng quyền ứng dụng thông thường. | Bị chặn; với thao tác được phép ở lớp quản trị có kiểm soát và dấu vết. |
| Tràn buffer | Giả lập backlog vượt ngưỡng. | Hành vi fail-secure/fallback theo chính sách, không mất dữ liệu trong im lặng. |
| Dữ liệu bí mật | Gửi token/secret trong input lỗi. | Không có secret ở audit, error log, trace hay thông báo. |
| Clock drift | Làm lệch thời gian nguồn trong môi trường test. | Phát hiện drift hoặc vẫn tái dựng được bằng sequence và ingest time. |

Với thử nghiệm lỗi hạ tầng, nên dùng môi trường kiểm soát và dữ liệu mẫu. Cần kiểm tra **nội dung event thực tế**, quyền truy cập kho và khả năng truy vấn sau sự cố, không dừng ở việc service đã gọi hàm log.

### 15.1. Tiêu chí chấp nhận có thể đo được

Một thiết kế có thể đặt ra các tiêu chí như:

- Mọi thay đổi quyền quản trị đi qua policy enforcement và có event gắn principal/tenant/resource/decision.
- Không có transaction thay đổi quyền thành công mà thiếu bản ghi outbox tương ứng.
- Sự kiện đã commit được relay chuyển đi với cơ chế retry, idempotency và cảnh báo khi vượt ngưỡng trễ.
- Người dùng dịch vụ không thể sửa/xóa sự kiện đã lưu trong kho audit độc lập.
- Có thể truy ngược từ job hoàn tất đến người khởi tạo và policy có hiệu lực.
- Kết quả test cho thấy token, mật khẩu và nội dung tài liệu không lọt vào log.
- Việc trích xuất bằng chứng có người chịu trách nhiệm và dấu vết truy cập.

Các ngưỡng thời gian, lưu giữ và mức chi tiết phải được định nghĩa theo mức độ rủi ro và yêu cầu vận hành, không chọn tùy tiện một con số áp dụng cho mọi sản phẩm.

## 16. Chỉ số vận hành và tín hiệu cảnh báo

Một hệ thống có thể ghi sự kiện đúng trong thiết kế nhưng mất accountability do không theo dõi đường vận chuyển và chất lượng dữ liệu.

| Chỉ số | Ý nghĩa và cách dùng |
|---|---|
| **Audit delivery lag** | Độ trễ từ thời điểm phát sinh đến khi kho audit xác nhận lưu bền. |
| **Outbox backlog và tuổi bản ghi cũ nhất** | Dấu hiệu relay không theo kịp hoặc bị kẹt. |
| **Coverage của sự kiện bắt buộc** | Tỷ lệ thao tác quan trọng có event tương ứng, đối soát từ giao dịch nghiệp vụ. |
| **Schema validation failure** | Sự kiện thiếu actor/resource/outcome hoặc sai phiên bản schema. |
| **Source heartbeat / missing source** | Phát hiện service im lặng khác thường hoặc bị ngắt tuyến log. |
| **Clock drift** | Sai lệch thời gian có thể ảnh hưởng thứ tự điều tra. |
| **Integrity verification failure** | Dấu hiệu thay đổi, thiếu phân đoạn hoặc vấn đề anchor/khóa. |
| **Privileged audit access** | Người nào truy xuất nhiều dữ liệu audit, thay đổi retention hoặc quyền xem. |
| **Unreviewed break-glass sessions** | Phiên truy cập khẩn cấp chưa được đánh giá theo SLA tổ chức. |

Cần phân biệt **zero events vì không có hoạt động** với **zero events vì nguồn bị hỏng**. Phân tích coverage, heartbeat và dấu hiệu từ hệ thống nghiệp vụ giúp tránh sự im lặng giả.

## 17. Những ngộ nhận và lỗi thiết kế thường gặp

**“Có log là có accountability.”** Log có thể thiếu danh tính đã xác thực, ghi sai thời điểm, bị sửa, bị mất hoặc không được theo dõi. Cần cả chuỗi tạo và bảo vệ bằng chứng.

**“Service account đã đủ đại diện cho người dùng.”** Service account xác định executor, không nhất thiết xác định người khởi tạo hoặc người đã phê duyệt.

**“Trace ID là bằng chứng ai làm.”** Trace ID chỉ là mã tương quan; nó không chứng minh danh tính, quyền hay kết quả.

**“Ghi success ngay sau khi được phép.”** Authorization allow khác với thực thi thành công, đặc biệt ở queue, external API và tác vụ dài.

**“Mọi log phải lưu càng lâu càng tốt.”** Lưu vô hạn tăng rủi ro dữ liệu, chi phí và bề mặt tấn công. Lưu theo mục đích và chính sách được phê duyệt.

**“Hash toàn bộ log nghĩa là chống chối bỏ.”** Hash không xác thực người tạo và có thể bị dựng lại khi kẻ tấn công kiểm soát khóa hoặc anchor.

**“Audit chỉ thuộc trách nhiệm của đội vận hành.”** Developer quyết định điểm sinh sự kiện, chủ sở hữu sản phẩm xác định hành vi nhạy cảm, security thiết kế kiểm soát, vận hành bảo đảm lưu bền, đội điều tra cần khả năng sử dụng bằng chứng.

**“Lỗi audit luôn được phép bỏ qua để đảm bảo availability.”** Một số hành động đặc quyền phải hoãn/từ chối nếu không bảo đảm bằng chứng. Quyết định này cần được thiết kế trước theo rủi ro và mục tiêu dịch vụ.

## 18. Khung review kiến trúc trước triển khai

Dùng checklist sau khi review sơ đồ luồng, threat model, schema, cơ chế phân quyền và thiết kế vận hành:

- [ ] Đã liệt kê hành động nhạy cảm, tài nguyên, tenant và mức độ rủi ro cần accountability.
- [ ] Đã phân biệt principal, initiator, executor, affected subject và các quan hệ ủy quyền.
- [ ] Danh tính, tenant và nguồn phê duyệt đều được xác minh tại ranh giới tin cậy.
- [ ] Mọi đường thay đổi trạng thái quan trọng có authorization và không có đường tắt không kiểm soát.
- [ ] Sự kiện có action, resource, outcome, thời gian, correlation, policy và event ID đúng ngữ nghĩa.
- [ ] Có phân biệt requested, allowed, executed, committed, completed và failed khi cần.
- [ ] Các thao tác đồng bộ quan trọng có cơ chế lưu bền audit phối hợp với commit nghiệp vụ.
- [ ] Các job, retry và external side effect có operation ID, executor và trạng thái cuối đáng tin cậy.
- [ ] Đã thiết kế retry, dedup, đối soát, cảnh báo backlog, missing source và lỗi schema.
- [ ] Kho audit, khóa, quyền xóa/sửa và quyền đọc được tách và bảo vệ phù hợp rủi ro.
- [ ] Đã xác định dữ liệu bị cấm trong log, chính sách phân loại, lưu giữ, truy xuất và xóa.
- [ ] Có người sở hữu event taxonomy, đường audit và quy trình điều tra/giữ bằng chứng.
- [ ] Kiểm thử đã bao gồm giả mạo danh tính, vượt tenant, rollback, mất collector và sửa log.
- [ ] Rủi ro còn lại, khả năng mất bằng chứng và hành vi khi audit gián đoạn được ghi trong quyết định kiến trúc.

### 18.1. Mẫu quyết định kiến trúc ngắn

~~~text
Quyết định: Bắt buộc audit bền cho thay đổi role trong tenant.
Tài sản: Quyền truy cập tài liệu nhạy cảm.
Đe dọa: Giả mạo actor, vượt tenant, sửa lịch sử, dual-write loss.
Điểm kiểm soát: Xác thực SSO; kiểm tra quyền trên resource;
                 outbox cùng transaction; kho audit tách biệt.
Danh tính: actor từ token đã xác minh; executor từ service identity.
Sự kiện: role.change denied/committed; request_id; policy_version.
Khi lỗi: Không commit role change nếu không ghi được outbox.
Đối soát: So sánh bảng change history với event/outbox.
Vận hành: Cảnh báo relay lag, integrity failure và quyền audit thay đổi.
Quyền riêng tư: Không ghi token hay nội dung tài liệu; retention theo policy.
Rủi ro còn lại: Service nguồn bị chiếm có thể phát event sai.
Chủ sở hữu: IAM team; Security review; SRE vận hành collector.
~~~

Quyết định này là tài liệu xem xét thiết kế, không thay thế kiểm thử hay vận hành thực tế. Mỗi sản phẩm cần thay chi tiết bằng policy, hạ tầng, vai trò và yêu cầu riêng.

## 19. Bài tập vận dụng

**Tình huống:** Một hệ thống SaaS cho phép quản trị viên của tenant tải toàn bộ báo cáo tài chính. Yêu cầu export được xử lý sau 5–20 phút bởi worker trên hạ tầng khác. Hệ thống có hỗ trợ nhân viên nội bộ truy cập khẩn cấp và dùng object storage để đặt file tải xuống.

Hãy tự thiết kế luồng accountability và kiểm tra:

1. Các actor, executor, resource, tenant và cơ chế delegation nào có thể xuất hiện?
2. Sự kiện nào cần phát khi tạo yêu cầu, khi phân quyền, khi worker chạy, khi file được tạo, khi người dùng thực sự tải file?
3. Điểm nào phải kiểm tra quyền lại? Quyền export có được giữ nguyên nếu người dùng bị thu hồi quyền trong lúc job đang chờ?
4. Bằng chứng nào dùng để xác định dữ liệu thực sự được truy cập, thay vì mới tạo job?
5. Nếu collector bị ngắt, kết quả export có được phát hành không? Khi nào cần hoãn?
6. Làm gì để nhân viên vận hành không thể tự sửa/xóa lịch sử dùng break-glass?

**Gợi ý hướng giải:** Quy định chính sách rõ về quyền hiệu lực tại thời điểm khởi tạo và thời điểm thực thi; hạn chế capability theo tenant, tập dữ liệu và thời hạn. API ghi initiated_by và approval khi tạo job. Worker xác thực job/capability, ghi executed_by và event started/completed/failed. Object storage phát sự kiện phát hành/download phù hợp, liên kết operation_id và định danh truy cập; không suy luận file được tải chỉ vì export hoàn thành. Dùng outbox/buffer bền, đối soát đối tượng đã tạo, kho audit độc lập và review riêng cho break-glass.

## 20. Ghi nhớ để áp dụng trong thiết kế

Accountability trong secure design là năng lực **gắn hành động với trách nhiệm có thể kiểm tra**. Để đạt được, hệ thống phải biết danh tính thật tại ranh giới tin cậy; áp dụng phân quyền chính xác; giữ ngữ cảnh người khởi tạo và người thực thi; ghi kết quả đúng ngữ nghĩa; bảo vệ tính toàn vẹn và độ đầy đủ của bằng chứng; và quy định người chịu trách nhiệm sử dụng bằng chứng.

Trong review kiến trúc, hãy thử chọn một hành động nhạy cảm rồi lần theo toàn bộ đường đi từ client, gateway, service, database, queue, worker đến kho audit. Nếu một bước không thể trả lời **ai, làm gì, trên tài nguyên nào, theo quyền nào, kết quả ra sao, dựa trên chứng cứ gì**, đó là điểm thiết kế cần bổ sung trước khi triển khai.
