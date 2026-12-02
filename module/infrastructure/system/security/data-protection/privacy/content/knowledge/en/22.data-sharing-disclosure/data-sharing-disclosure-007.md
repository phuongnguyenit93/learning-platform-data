# Chia sẻ qua API và webhook

> **Chương:** Chia sẻ và tiết lộ dữ liệu  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu cá nhân, từ xác định mục đích, tối thiểu hóa dữ liệu tới thông báo minh bạch và quyền của chủ thể; áp dụng Privacy by Design, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.  
> **Đối tượng:** Backend/API Engineer, Integration Engineer, Security/AppSec, SRE, Data Engineer, Product, Privacy/Legal, Vendor Management và QA.  
> **Kết quả cuối bài:** Có thể thiết kế, rà soát, kiểm thử và vận hành một luồng chia sẻ dữ liệu cá nhân qua API/webhook với **đúng bên nhận, đúng trường, đúng mục đích, đúng điều kiện, an toàn khi lỗi và có bằng chứng xử lý**.

> **Phạm vi:** Bài tập trung vào thiết kế kỹ thuật và quản trị. API/webhook là phương tiện truyền dữ liệu, không phải căn cứ pháp lý. Quyền và nghĩa vụ cụ thể phải được xác định theo luật áp dụng, vai trò thực tế, hợp đồng, chính sách và quyết định có thẩm quyền. Thời hạn, payload và mã định danh trong các ví dụ đều là giả lập, không phải yêu cầu pháp lý chung.

## 1. Bài toán thực tế: gửi thành công không đồng nghĩa chia sẻ hợp lệ

Một nền tảng học trực tuyến tích hợp dịch vụ email và một công cụ phân tích. Khi học viên hoàn thành khóa học, hệ thống gọi API của dịch vụ email để gửi chứng chỉ và phát webhook thông báo sự kiện đến công cụ phân tích.

Đội phát triển kiểm tra thấy cả hai request đều trả HTTP 200. Hạ tầng dùng HTTPS, dữ liệu ở database được mã hóa và token đã được cấp cho service account. Tuy nhiên, trong payload webhook có cả họ tên, email, lịch sử học, ngày sinh và phần ghi chú hỗ trợ — nhiều trường không cần để đếm lượt hoàn thành.

Trong khi đó, một học viên đã thay đổi lựa chọn đối với mục đích phân tích; job đang chờ trong queue vẫn xuất dữ liệu dựa trên trạng thái cũ. Nhà cung cấp phân tích còn chuyển log tới một bên xử lý phụ khác.

**Kết nối kỹ thuật thành công không chứng minh rằng việc tiết lộ dữ liệu đúng phạm vi.** Cần kiểm tra cả **lý do chia sẻ, quyền truy cập, tính cần thiết của trường, bên nhận thật, điều kiện hiện hành, hoạt động tiếp theo và vòng đời dữ liệu**.

### Câu hỏi xuyên suốt

1. Dữ liệu đi qua API/webhook nào, từ hệ thống nào tới hệ thống nào?
2. Bên nhận là ai theo thực tế xử lý: nội bộ, processor, controller độc lập hay vai trò khác?
3. Chủ thể dữ liệu gồm những ai, kể cả người không trực tiếp dùng ứng dụng?
4. Những trường nào bắt buộc, trường nào có thể thay bằng mã tham chiếu hoặc giá trị tổng hợp?
5. Mục đích, điều kiện xử lý và các lựa chọn liên quan đã được đánh giá chưa?
6. Identity nào thực hiện request và quyền được cưỡng chế ở đâu?
7. Một webhook lỗi, tới trùng hoặc tới sai thứ tự gây hậu quả gì?
8. Khi có yêu cầu truy cập, sửa, hạn chế, rút đồng ý hoặc xóa, bên nhận được thông tin thế nào?
9. Dữ liệu còn trong queue, log, DLQ, vendor, subprocessor và backup bao lâu?
10. Làm sao chứng minh tác vụ đã hoàn tất, chứ không chỉ được bên nhận chấp nhận?

### Mục tiêu học tập

Sau bài này, bạn sẽ phân biệt API và webhook, thiết kế data-sharing contract, thực hiện kiểm soát authentication/authorization/purpose, xác minh webhook an toàn, xử lý duplicate/replay/retry, giới hạn dữ liệu trong log/queue, phối hợp DSAR và retention, lập runbook sự cố, đánh giá vendor và kiểm thử đủ cả chiều cho phép lẫn chiều bị từ chối.

## 2. API và webhook: giống nhau ở dữ liệu, khác nhau ở mô hình tương tác

**API** cho phép một hệ thống gửi request tới hệ thống khác để lấy dữ liệu, thực hiện một thao tác hoặc đồng bộ trạng thái. **Webhook** thường là HTTP callback: bên phát sự kiện tự động gửi thông báo tới endpoint mà bên nhận đã đăng ký khi một điều kiện xảy ra.

| Khía cạnh | API được gọi chủ động | Webhook đẩy theo sự kiện |
| --- | --- | --- |
| Ai khởi động? | Client/consumer gọi khi cần | Publisher gửi khi có event |
| Thời điểm | Theo request hoặc lịch polling | Gần thời điểm event, có thể trễ |
| Dữ liệu đi theo | Request, response hoặc cả hai | Event payload và metadata |
| Điểm kiểm soát | API gateway, service authz, response filtering | Publisher allowlist, signature, receiver validation |
| Retry | Tùy client và contract | Thường do delivery worker tự thực hiện |
| Duplicate | Có thể do client gửi lại | Phổ biến vì delivery thường ít nhất một lần |
| Thứ tự | Theo logic gọi, không bảo đảm toàn hệ thống | Không được tự giả định đến đúng thứ tự |
| Quyền riêng tư | Response trả quá nhiều trường hoặc vượt tenant | Event tự động phát ngay cả khi người dùng không chủ động yêu cầu |
| Bằng chứng | Authz decision, execution và response scope | Event, delivery attempt, ACK, execution, verification |

### API không phải lúc nào cũng chỉ đọc

Một API có thể xuất dữ liệu sang đối tác, ghi dữ liệu mới, tạo tài khoản, xóa hồ sơ hoặc đặt một job hàng loạt. Vì vậy, đánh giá cần theo **operation**, không chỉ theo URL.

### Webhook không phải lúc nào cũng là thông báo vô hại

Webhook có thể chứa toàn bộ hồ sơ, đường dẫn tải file, token hoặc dữ liệu của người thứ ba. Nó còn có thể kích hoạt giao hàng, thanh toán, cập nhật vai trò hoặc xóa dữ liệu. Một receiver tin mọi webhook không được xác thực có thể làm hỏng dữ liệu hoặc tiết lộ thông tin.

### Bốn hướng dữ liệu cần tách

| Hướng | Ví dụ | Rủi ro |
| --- | --- | --- |
| **Outbound API** | Hệ thống gửi hồ sơ cần thiết tới đối tác | Xuất quá nhiều trường hoặc sai recipient |
| **Inbound API** | Đối tác gọi API để lấy trạng thái | Đọc chéo tenant, scope token quá rộng |
| **Outbound webhook** | Hệ thống đẩy sự kiện học viên hoàn thành | Phát event không đủ điều kiện, SSRF qua callback URL |
| **Inbound webhook** | Vendor gửi trạng thái xử lý một yêu cầu | Giả mạo sự kiện, replay, ghi sai trạng thái |

Một tích hợp thực tế có thể dùng cả bốn hướng. Không chỉ xem webhook “chiều gửi” mà bỏ đường vendor chủ động gọi API lấy chi tiết, hoặc ngược lại.

## 3. Dữ liệu cá nhân trong API và webhook xuất hiện ở đâu?

Thông tin nhận diện có thể nằm ngoài phần JSON được gọi là data.

| Vị trí | Ví dụ | Vấn đề cần xem |
| --- | --- | --- |
| Request body | Họ tên, email, số điện thoại, tiến độ | Cần từng field không, ai nhận? |
| Response body | Hồ sơ, trạng thái giao dịch, quyền | Có trả thừa dữ liệu so với mục đích? |
| Path | /users/{id}, /orders/{id} | ID có thể liên kết tới chủ thể |
| Query string | email, phone, searchTerm, token | Dễ lọt vào proxy, browser history và log |
| HTTP headers | Cookie, Authorization, user reference | Không ghi bí mật vào observability |
| Webhook event metadata | event ID, tenant, subject, timestamp | Có thể là dữ liệu liên kết được |
| Error/trace | Raw payload, stack trace, object dump | Sinh bản sao ở hệ thống giám sát |
| Retry queue/DLQ | Bản event gửi thất bại | Dữ liệu được giữ ngoài kho chính |
| File/link đính kèm | URL download báo cáo, chứng chỉ | URL có thể trở thành bearer capability |
| Hệ thống bên nhận | Cache, search index, warehouse, backups | Khó xử lý quyền và retention |

**Không gọi một event là “không chứa PII” chỉ vì đã bỏ cột email.** Tenant ID, stable user reference, IP, lịch sử thời gian, nội dung tự do và URL có thể cho phép liên kết hoặc nhận diện lại.

### Giảm nội dung event

Thay vì gửi tất cả đặc trưng học viên để thông báo có bài hoàn thành, có thể chỉ gửi **mã sự kiện, khóa học giả, mã tham chiếu chủ thể nếu thật sự cần và thuộc tính trạng thái đã được duyệt**. Nếu receiver cần chi tiết, có thể dùng callback gồm reference và yêu cầu lấy dữ liệu qua API với authorization hiện hành. Nhưng **reference + pull API không tự bảo đảm riêng tư**: endpoint lấy chi tiết vẫn phải giới hạn scope, thời hạn và quyền.

## 4. Chia sẻ và tiết lộ dữ liệu khác truy cập nội bộ thế nào?

**Chia sẻ (sharing/disclosure)** là việc cho một bên khác tiếp cận hoặc nhận dữ liệu cá nhân trong một hoạt động cụ thể. Bên đó có thể là dịch vụ thuộc cùng tổ chức, bên xử lý, đối tác kinh doanh, bên kiểm soát độc lập hoặc cơ quan có thẩm quyền theo tình huống. Không nên chỉ dựa trên tên mạng nội bộ hay tên công ty để quyết định trách nhiệm.

### Ba lớp quyết định riêng

1. **Quyết định mục đích và điều kiện:** Vì sao xử lý dữ liệu, hoạt động có đủ điều kiện theo luật và chính sách không?
2. **Quyết định phạm vi chia sẻ:** Trường nào, chủ thể nào, bên nhận nào, bao lâu, với điều kiện thay đổi nào?
3. **Quyết định kỹ thuật:** Ai gọi API, dùng credential nào, payload ra sao, nơi cưỡng chế, cách bảo vệ và chứng minh kết quả?

Product/Data Owner và Privacy/Legal phối hợp quyết định phần nghiệp vụ/pháp lý theo thẩm quyền; Security/Engineering thực thi các kiểm soát. **Mã hóa, token hợp lệ và response HTTP thành công không thay thế hai lớp đầu.**

### Vai trò của bên nhận phải đánh giá theo hoạt động

Một email SaaS có thể xử lý theo chỉ dẫn cho việc gửi thông báo, trong khi một đối tác khác có mục đích riêng đối với dữ liệu đã nhận. Vai trò controller, processor, subprocessor hoặc cách phân định tương ứng cần được xét theo pháp luật, hợp đồng và thực tế. Một đối tác có thể đảm nhận các vai trò khác nhau ở những hoạt động khác nhau.

**Ví dụ:** Hãng giao vận nhận số điện thoại người nhận để giao hàng. Không tự mặc định mọi hoạt động của hãng đều được tổ chức chỉ đạo hoặc mọi số điện thoại đều phải xóa ngay sau HTTP 200; cần đánh giá đúng vai trò, nghĩa vụ và retention của từng bên.

## 5. Mô hình bảy câu hỏi cho một luồng chia sẻ

| Câu hỏi | Hồ sơ cần có | Ví dụ với thông báo hoàn thành học |
| --- | --- | --- |
| **Ai gửi?** | Service/workload, owner, tenant | Learning API |
| **Ai nhận?** | Pháp nhân, endpoint, subprocessor, role | Notification provider A |
| **Gửi cho ai?** | Chủ thể dữ liệu và quyền đại diện | Học viên đang theo học |
| **Dữ liệu gì?** | Data category và field allowlist | Contact + template/course reference |
| **Để làm gì?** | Purpose ID, nhu cầu, điều kiện được duyệt | Thông báo về khóa học |
| **Khi nào?** | Trigger, thời gian, event version, TTL | Sau khi trạng thái hoàn thành hợp lệ |
| **Kết thúc thế nào?** | Retention, quyền chủ thể, xóa/trả, audit | Nhà cung cấp xác nhận kết quả theo scope |

Mô hình này phải được ghi theo **activity/operation**. “Vendor A approved” không có nghĩa được gửi thêm dữ liệu sức khỏe, lịch sử chi tiết hoặc sự kiện quảng cáo nếu đó là một hoạt động chưa được xét.

### Phạm vi theo field không phải một checkbox

Một danh sách gồm name, phone, email và full_history cần chứng minh từng trường cần thiết. Với bài toán gửi nhắc học, nếu chỉ cần email và mã template, những trường còn lại không nên xuất chỉ vì API SDK hỗ trợ.

### Phạm vi theo người

Một order có thể chứa người mua và người nhận; một ticket có thể chứa khách hàng, nhân viên hỗ trợ và người được nhắc tên trong nội dung. Trước khi chia sẻ qua API/webhook, cần xem **dữ liệu thuộc những chủ thể nào**, kể cả người không đăng nhập hoặc không có tài khoản.

## 6. Data flow và trust boundaries cho API/webhook

~~~mermaid
flowchart LR
    U["Học viên"] --> APP["App / Learning API"]
    APP --> DB[("Progress DB")]
    APP --> P["Policy + Recipient Gate"]
    P --> Q["Outbox / Queue"]
    Q --> WH["Webhook Publisher"]
    WH --> V["Vendor Endpoint"]
    V --> S["Subprocessor / Storage"]
    V --> CB["Vendor Webhook Response"]
    CB --> R["Inbound Receiver"]
    R --> J["Validated Processing Job"]
    J --> APP
    DB --> A["Audit metadata"]
    WH --> A
    R --> A
~~~

### Những ranh giới quan trọng

- **Ứng dụng → API:** caller người dùng có quyền đối với subject/record không?
- **Service → policy gate:** service account được xử lý dataset/mục đích/recipient không?
- **Database → outbox:** event có tối thiểu hóa trước khi vào queue không?
- **Publisher → Internet/vendor:** destination, credential, TLS, chữ ký, payload được kiểm soát thế nào?
- **Vendor → subprocessor:** còn ai được truy cập, lưu trữ ở đâu và theo điều kiện nào?
- **Vendor → inbound webhook:** làm sao phân biệt sự kiện thật và sự kiện bị giả mạo/replay?
- **Consumer → database:** cập nhật nào có quyền, có idempotent và đúng tenant không?
- **Audit/backup:** dữ liệu có bị nhân bản hoặc giữ lâu hơn yêu cầu không?

### Hai bản đồ nên liên kết

**Data flow map** cho thấy dữ liệu đi qua đâu và những bên nhận nào. **Data lineage** cho thấy dữ liệu được dẫn xuất, sao chép, gộp hoặc biến đổi thành gì. Khi có yêu cầu xóa hoặc thay đổi điều kiện, cần biết cả hai, không chỉ URL API ban đầu.

## 7. Quy trình thẩm định trước khi mở luồng chia sẻ

1. **Business justification:** Mục đích cụ thể và phương án không chia sẻ/ít chia sẻ hơn.
2. **Data inventory:** Danh mục trường, chủ thể, phân loại nhạy cảm, nguồn và downstream.
3. **Role/legal assessment:** Bên nhận, điều kiện xử lý, minh bạch, quyền chủ thể và chuyển dữ liệu theo luật.
4. **Threat model:** Sai tenant, lộ token, giả webhook, replay, SSRF, duplicate, sai recipient, rò qua logs.
5. **Contract & vendor review:** DPA/thỏa thuận phù hợp, subprocessor, lưu/xóa, incident, đầu mối, thay đổi.
6. **Enforcement design:** Authn/authz, purpose/field/recipient gate, ký và xác minh, queue, retry, TTL.
7. **Testing:** Negative tests ở nguồn và đích; xác nhận dữ liệu không được gửi khi điều kiện thiếu.
8. **Approval & rollout:** Phê duyệt theo hoạt động/scope, rollout có giám sát và khả năng chặn.
9. **Lifecycle & change:** Quyền, retention, dữ liệu phát sinh, event schema, endpoint, vendor hoặc luật đổi thì đánh giá lại.

### Các điểm phải dừng xem xét

| Dấu hiệu | Vì sao chưa thể mở luồng |
| --- | --- |
| Không xác định được recipient/subprocessor | Không có bản đồ tiết lộ dữ liệu |
| Purpose chung chung, không có owner | Không thể chứng minh trường cần thiết |
| Field contract không khớp payload thực | Dữ liệu có thể xuất ngoài phạm vi |
| API cho truy vấn sai tenant | Nguy cơ trực tiếp tiết lộ dữ liệu |
| Vendor tự dùng dữ liệu để huấn luyện AI ngoài hoạt động đề xuất | Có thể phát sinh hoạt động/mục đích riêng cần review |
| Không có phương án xử lý quyền, retention hoặc offboarding | Dữ liệu có thể tồn tại ngoài phạm vi lâu dài |
| Endpoint webhook không xác thực nguồn | Kẻ khác có thể giả sự kiện |
| Không thể ngăn dữ liệu xuất khi policy không xác minh được | Fail-open đối với hoạt động nhạy cảm |

Không tự giải quyết các khoảng trống này bằng cách đánh dấu “đã mã hóa” hoặc dùng dữ liệu thật để thử trước rồi xin duyệt sau.

## 8. Hợp đồng dữ liệu: payload tối thiểu theo mục đích

Một **data-sharing contract** nên nêu: producer, consumer, activity/purpose, data category, chủ thể, field và kiểu dữ liệu, ngữ nghĩa trạng thái, recipient, môi trường, điều kiện, retention, event schema/version, cách phản hồi lỗi, xử lý quyền và đầu mối.

### Ví dụ: sự kiện hoàn thành khóa học

| Field | Quyết định minh họa | Vì sao |
| --- | --- | --- |
| event_id | Cần | Deduplication và kiểm tra delivery |
| event_type | Cần | Consumer hiểu loại sự kiện |
| occurred_at | Cần nếu nghiệp vụ phụ thuộc thời điểm | Kiểm tra thứ tự và hành vi |
| tenant_ref | Cần khi nhiều tenant, phải xác minh | Không ghi nhầm dữ liệu giữa khách hàng |
| learner_ref | Chỉ khi receiver cần đối chiếu một chủ thể | Reference vẫn có thể là dữ liệu cá nhân |
| course_ref | Cần nếu thống kê theo khóa | Tránh tự tiết lộ danh mục nhạy cảm không cần |
| status | Cần, theo enum đã duyệt | Không gửi cả lịch sử học |
| learner_name | Không cần cho bộ đếm tổng hợp | Giảm danh tính trực tiếp |
| email | Không cần cho thống kê | Tránh chia sẻ contact |
| birth_date | Không cần | Rủi ro quá mức |
| support_ticket_text | Không cần | Có thể chứa dữ liệu nhiều chủ thể |
| ip_address | Không cần cho mục đích đếm hoàn thành | Có thể nhận diện hoặc định vị gián tiếp |

### Mẫu JSON sự kiện an toàn hơn

~~~json
{
  "event_id": "evt-demo-2001",
  "event_type": "course.completed",
  "schema_version": "1.0",
  "occurred_at": "2026-11-30T03:00:00Z",
  "tenant_ref": "tenant-demo-A",
  "course_ref": "course-demo-14",
  "status": "completed",
  "purpose_ref": "P-COURSE-METRICS"
}
~~~

Payload trên **chỉ là minh họa**. Nếu số liệu tổng hợp đủ đáp ứng nhu cầu, có thể còn giảm hơn nữa. Các reference và timestamp vẫn có thể liên kết tới cá nhân tùy khả năng đối chiếu; không tự tuyên bố event là dữ liệu vô danh.

### Không nhét toàn bộ hồ sơ vào event

Webhook không nên có trường metadata vô hạn kiểu arbitrary_attributes để các nhóm tùy ý đẩy thêm PII. Dùng schema validation, field allowlist, thay đổi có review và kiểm thử sau mỗi nâng phiên bản SDK/contract.

## 9. Data sharing không được phụ thuộc vào nhãn môi trường

| Môi trường | Quy tắc dữ liệu |
| --- | --- |
| Production | Chỉ chia sẻ theo hoạt động và phạm vi được duyệt |
| Staging/QA | Mặc định dùng dữ liệu synthetic/test, endpoint sandbox và credential riêng |
| Local development | Không kéo production dump, secrets hoặc request payload thật về laptop |
| CI/CD | Không tự cấp production token cho job từ nhánh thử |
| Vendor sandbox | Cũng là một nơi nhận và giữ dữ liệu; không tự mặc định được dùng PII thật |
| DR/restore | Không khôi phục queue/webhook cũ để phát side effect thật ngoài ý định |

Một webhook chạy từ staging sang production vendor có thể tiết lộ dữ liệu giả nhưng vẫn kích hoạt thông báo/giao dịch thật. Ngược lại, nếu staging dùng bản copy production, side effect có thể trực tiếp ảnh hưởng người dùng. Cần tách **identity, account, endpoint, network, recipient, test sink và dữ liệu**.

## 10. Threat modeling: những gì có thể sai khi chia sẻ

| Mối nguy | Ví dụ | Kiểm soát cần có |
| --- | --- | --- |
| **Over-sharing** | API trả toàn bộ hồ sơ | Projection, field allowlist, dữ liệu tối thiểu |
| **Broken object authorization** | Đổi record ID của người khác | Server-side subject/resource binding |
| **Cross-tenant leak** | Đọc dữ liệu tenant B bằng token A | Tenant isolation nhiều tầng |
| **Forged webhook** | Attacker gửi payment.confirmed giả | Xác minh publisher/signature và business state |
| **Replay** | Event hợp lệ bị gửi lại để kích hoạt lệnh | Timestamp/nonce theo protocol + idempotency |
| **Duplicate delivery** | Retry tạo hai thông báo hoặc hai lệnh xóa | Durable deduplication theo event/operation |
| **Out-of-order** | WITHDRAWN đến trước GRANTED cũ | Version/state transition monotonic |
| **SSRF outbound** | Callback URL trỏ tới metadata service nội bộ | URL policy, DNS/IP validation tại thời điểm kết nối |
| **Token leak** | Key nằm trong query/log | Secret manager, log redaction, rotation |
| **Destination drift** | Vendor thêm endpoint/region | Allowlist và review thay đổi |
| **Log/DLQ exposure** | Payload thật bị lưu lâu trong queue lỗi | TTL, encryption, IAM, redaction, kiểm soát replay |
| **Insecure redirect** | HTTPS endpoint redirect sang đích khác | Kiểm soát redirect, đích cuối và IP |
| **Payload injection** | JSON field chứa mã hoặc input nguy hiểm | Schema validation, parameterized DB, output encoding |
| **Policy outage** | Consent service lỗi và job mặc định gửi | Chặn hoạt động chưa đủ điều kiện, fallback an toàn |
| **Downstream retention** | Vendor lưu event trong log/model | Hợp đồng, giám sát, quyền, xóa và offboarding |

### Rủi ro không cần kẻ tấn công

Một developer thêm email vào webhook “cho dễ debug”, một vendor bật mặc định training trên payload, hoặc một queue replay bản tin cũ sau withdrawal — đều có thể làm dữ liệu bị xử lý ngoài phạm vi, dù không có ai phá khóa. Threat model quyền riêng tư cần bao gồm **lạm dụng quyền hợp lệ, mục đích mới và lỗi vòng đời**.

## 11. API authentication: xác thực đúng người gọi và workload

### 11.1. Danh tính của client khác với thẩm quyền của người dùng

Một ứng dụng gọi API bằng service account có thể được xác thực là service đáng tin, nhưng request của người dùng đi qua nó vẫn phải có **ủy quyền của actor và đúng resource**. Nếu backend chỉ tin danh tính service, người khác có thể lợi dụng service thành một *confused deputy* để đọc dữ liệu ngoài quyền.

### 11.2. Các cơ chế thường gặp

| Cơ chế | Ứng dụng | Yêu cầu chú ý |
| --- | --- | --- |
| OAuth 2.0 access token | API delegated access hoặc service-to-service | Scope, issuer, audience, expiry, grant type và ranh giới actor |
| Client credentials | Workload gọi API với quyền của chính nó | Không mặc định thay người dùng cuối hoặc có quyền toàn tenant |
| mTLS | Xác thực endpoint hoặc workload | Chứng chỉ hợp lệ không thay authorization theo dữ liệu |
| HMAC/request signature | Xác minh tính toàn vẹn và nguồn request theo contract | Canonicalization, signed fields, time/replay, key rotation |
| API key | Tích hợp legacy hoặc vendor | Secret riêng per client, giới hạn scope, rate và vòng đời |
| Workload federation | Đăng nhập service không giữ secret dài hạn | Xác minh issuer/subject/audience và môi trường |

### 11.3. Token tốt vẫn có thể có scope quá rộng

Một access token với scope READ_ALL_CUSTOMERS từ vendor có thể hợp lệ về mật mã nhưng vượt nhu cầu dùng cho một tenant. Đánh giá quyền nên tách **được phép gọi endpoint nào**, **được phép lấy bản ghi/trường nào**, **cho mục đích/bên nhận nào**.

### 11.4. Không để token trong URL

Query string và URL dễ bị ghi ở proxy, browser history, CDN, hệ thống theo dõi và log. Truyền credential theo cơ chế bảo vệ được protocol quy định; tuyệt đối không đưa token vào message mô tả lỗi hoặc dữ liệu để người học copy.

### 11.5. Xác minh token không chỉ giải mã JSON

Một JWT được parse thành JSON chưa phải đã xác minh. Hệ thống phải kiểm tra chữ ký/nguồn cấp, thuật toán cho phép, issuer, audience, thời gian, subject và quyền thích hợp theo profile/token contract. Không tin header thuật toán hoặc claim do client tùy ý gửi.

## 12. API authorization: giới hạn theo operation, subject, tenant và field

**Authentication** trả lời ai đang gọi; **authorization** trả lời liệu thao tác trên tài nguyên cụ thể có được phép không.

### 12.1. Ma trận quyền minh họa

| Caller | Operation | Resource | Scope | Kết quả |
| --- | --- | --- | --- | --- |
| Student A | Read own progress | Progress A | Tenant A, student A | ALLOW nếu đủ điều kiện |
| Student A | Read B progress | Progress B | Cùng tenant nhưng không có quan hệ | DENY |
| Partner notification service | Send notification | Contact + template | Recipient/tenant/purpose được duyệt | ALLOW có điều kiện |
| Partner notification service | List all learners | Raw users database | Toàn tenant | DENY |
| DSAR worker | Export approved case | Dataset theo case | Subject + case đã xác minh | ALLOW theo scope |
| Analytics loader | Upload ticket text | External analytics | Ngoài field contract | DENY |

### 12.2. API nguy hiểm khi chỉ kiểm tra login

Ví dụ một endpoint xuất chứng chỉ nhận studentId và tenantId từ query. Server cần đối chiếu **actor–tenant–student–operation** từ nguồn có thẩm quyền. Không tin tham số client như chứng minh được quyền, và không để tài khoản database của API có đường bypass không giám sát.

### 12.3. Field-level response filtering

Với một đối tác chỉ cần trạng thái đơn hàng, response không nên chứa địa chỉ chi tiết, ghi chú y tế, số điện thoại, thông tin người khác hoặc token. Dùng projection/schema allowlist ở server, không chỉ ẩn trường trên giao diện client.

### 12.4. Quyền truy xuất khác quyền chia sẻ

Một service được phép READ dữ liệu nội bộ không mặc định được phép EXPORT tới vendor. Authorization cần phân biệt read, aggregate, export, store, delete và đưa ra quyết định tại nơi side effect xảy ra.

### 12.5. Mẫu quyết định

\[
\text{ALLOW} =
\text{TrustedCaller}
\land \text{ResourceScope}
\land \text{SubjectTenantAuthorization}
\land \text{ApprovedPurposeConditions}
\land \text{ApprovedRecipientAndFields}
\]

Đây là mô hình kỹ thuật khái niệm. Tùy hoạt động, điều kiện cụ thể cần được xác định theo luật và chính sách; không gộp mọi chức năng vào một boolean consent.

## 13. Chia sẻ qua outbound API: kiểm tra trước khi gửi

Hãy xem một backend gọi API gửi thông báo đến vendor.

### 13.1. Những bước cần có

1. **Actor/workload đã xác minh:** Không gọi outbound bằng credential chung vô chủ.
2. **Operation đã được phê duyệt:** Chỉ gửi loại thông báo thuộc activity tương ứng.
3. **Recipient hợp lệ:** Vendor, tenant, endpoint và khu vực xử lý theo register.
4. **Field allowlist:** Chỉ đưa dữ liệu đủ cho template và contact.
5. **Điều kiện hiện hành:** Kiểm tra purpose, scope, lựa chọn nếu áp dụng, trạng thái hạn chế.
6. **Transport và credential:** HTTPS, certificate validation, token/secret được quản lý.
7. **Request metadata:** Correlation ID và idempotency key nếu API hỗ trợ.
8. **Response handling:** Phân biệt accepted, executed, partial và failed.
9. **Audit tối thiểu:** Không ghi toàn bộ request/response PII.
10. **Retention và quyền:** Tài liệu hợp đồng/DSAR định nghĩa dữ liệu bên nhận phải xử lý sau đó.

### 13.2. Outbound API không phải một luồng duy nhất

Một ứng dụng có thể gọi:

- API gửi chứng chỉ (operation TRANSACTIONAL_NOTIFY).
- API tạo nhóm quảng cáo (operation MARKETING_AUDIENCE).
- API đo tỷ lệ hoàn thành (operation ANALYTICS_AGGREGATE).
- API đưa ticket vào AI (operation AI_SUMMARIZE).

Những hoạt động này **không tự dùng chung mục đích, điều kiện hoặc dữ liệu**, dù cùng HTTP client library hay vendor. Cần tách policy cho từng activity.

### 13.3. Trả về lỗi có an toàn không?

Khi vendor trả 400/429/500, không đưa nguyên payload vào error logger hoặc queue retry vô hạn. Phân loại lỗi, chỉ retry khi an toàn, mã hóa/bảo vệ retry metadata và cập nhật trạng thái có thể kiểm chứng.

## 14. Outbound webhook: thiết kế publisher có trách nhiệm

Publisher quản lý danh sách URL mà subscriber đăng ký, chọn event, tạo payload, ký và gửi. Nó có khả năng tiếp cận Internet và dữ liệu nội bộ, nên cũng có rủi ro **data exfiltration và SSRF**.

### 14.1. Đăng ký subscription có kiểm soát

Một subscription nên gắn với:

| Trường | Mục đích |
| --- | --- |
| subscription_id | Định danh riêng cho bên nhận |
| owner/tenant | Ai có quyền tạo và sửa subscription |
| approved_event_types | Không tự nhận mọi event |
| recipient endpoint | HTTPS destination được kiểm soát |
| recipient role/contract | Bên nhận và điều kiện xử lý |
| purpose_scope | Event phục vụ hoạt động nào |
| field/schema version | Không truyền thuộc tính bất kỳ |
| signing_key_ref | Secret riêng, được quản lý vòng đời |
| retry/TTL policy | Khi nào thử lại, dừng và cảnh báo |
| lifecycle status | Active/suspended/revoked/offboarding |

### 14.2. Không gửi trước khi đối chiếu policy

Một event có thể được tạo khi điều kiện còn hợp lệ nhưng delivery bị trì hoãn. **Publisher phải xem chính sách áp dụng khi phát dữ liệu**, đặc biệt với hoạt động dựa trên consent, lựa chọn mới hoặc hạn chế. Nếu không đủ điều kiện, không được đổi sang endpoint khác hay gửi bù về sau chỉ để đạt KPI.

### 14.3. Giảm trường trước queue

Đừng serialize toàn bộ đối tượng User vào outbox/queue rồi mới loại trường ở request cuối. Queue và DLQ cũng là nơi lưu và có người đọc; tạo event contract tối thiểu ngay từ producer giúp giảm diện tích rủi ro.

### 14.4. Event reference có thể an toàn hơn full profile

Publisher chỉ gửi event ID và resource reference; receiver gọi một API được bảo vệ để lấy phần cần thiết. Cách này giới hạn dữ liệu đẩy tự động và cho phép kiểm tra quyền mới khi pull. Nhưng phải giới hạn API pull, tránh enumeration và thiết kế TTL, recipient binding cho link/reference.

## 15. SSRF: bảo vệ hệ thống khi nhận callback URL

**Server-Side Request Forgery (SSRF)** xuất hiện nếu một người có thể khiến publisher HTTP gửi request tới đích ngoài ý định, chẳng hạn loopback, mạng nội bộ, metadata service hoặc một admin endpoint.

### 15.1. Hai thời điểm đều phải kiểm tra

**Khi đăng ký URL:** Xác thực chủ sở hữu subscription, scheme HTTPS, hostname hợp lệ, domain/destination policy, rủi ro DNS/IP và danh sách được phép.

**Khi thực sự kết nối:** Re-resolve và kiểm tra IP/đích cuối vì DNS có thể đổi (DNS rebinding), địa chỉ có nhiều bản ghi hoặc network route khác. Không chỉ kiểm tra URL một lần khi người dùng nhập.

### 15.2. Các đường vòng phải xem

- localhost, loopback IPv4/IPv6 và địa chỉ private/link-local/metadata.
- Hostname nội bộ và tên DNS trỏ sang địa chỉ riêng.
- Các dạng IP rút gọn, encoding khác hoặc IDN/URL parsing bất thường.
- Redirect 30x sang đích không được duyệt.
- DNS rebinding, thay IP giữa bước kiểm tra và kết nối.
- Proxy egress hoặc service mesh tự thay destination.
- URL kèm userinfo hoặc credential và endpoint có query chứa bí mật.

### 15.3. Kiểm soát nhiều lớp

1. Cho phép HTTPS theo phạm vi hỗ trợ; kiểm tra certificate hợp lệ.
2. Dùng recipient allowlist/destination policy khi có thể.
3. Chặn non-public IP/address ranges và đích nhạy cảm theo kiến trúc.
4. Kiểm tra resolved IP **ngay tại lúc connect** và cưỡng chế egress network.
5. Tắt redirect không cần thiết, hoặc tái kiểm tra mọi đích redirect.
6. Hạn chế port, phương thức và kích thước payload.
7. Không cung cấp credential production khi gửi đến URL do subscriber kiểm soát.
8. Giám sát destination drift, lỗi DNS và request bất thường.

### 15.4. Bài học quyền riêng tư

SSRF không chỉ là lỗi hạ tầng. Một publisher có thể bị lợi dụng làm proxy để trích xuất dữ liệu cá nhân nội bộ hoặc metadata chứa credential ra đích không được phép. Kiểm soát URL là một phần của **kiểm soát bên nhận dữ liệu**.

## 16. Inbound webhook: đừng tin callback chỉ vì nó tới đúng URL

Một endpoint webhook có thể được Internet truy cập. Bất kỳ bên nào biết URL có thể thử gửi HTTP POST tới đó nếu không có xác thực mạnh phù hợp.

### 16.1. Checklist ở điểm nhận

| Bước | Việc cần làm |
| --- | --- |
| 1 | Giới hạn phương thức, nội dung, kích thước và tốc độ request |
| 2 | Giữ **raw request body** cho việc xác minh chữ ký theo protocol |
| 3 | Xác định đúng subscription/vendor và signing secret hoặc public key |
| 4 | Xác minh chữ ký/MAC, algorithm và các thành phần đã ký |
| 5 | Kiểm tra freshness/replay theo giao thức của bên gửi |
| 6 | Parse và validate schema sau khi xác minh |
| 7 | Ràng buộc event với tenant, resource và activity được phép |
| 8 | Xử lý duplicate và out-of-order an toàn |
| 9 | Ghi nhận bền vững trước khi trả trạng thái accepted thích hợp |
| 10 | Thực thi nghiệp vụ bất đồng bộ theo scope, lưu audit tối thiểu |

### 16.2. Không phải mọi vendor ký cùng một cách

Có provider ký raw body; provider khác ký timestamp + body hoặc một tập HTTP components được canonicalize. **Không tự áp một công thức HMAC chung** cho tất cả webhook. Ưu tiên SDK xác minh chính thức đã được duy trì, kiểm tra tài liệu và test bằng request thật có chữ ký trong sandbox.

### 16.3. IP allowlist không đủ một mình

Địa chỉ IP bên gửi có thể dùng chung, thay đổi hoặc bị đi qua proxy. IP filtering có thể là lớp bổ sung khi phù hợp; không thay xác thực nguồn và kiểm tra toàn vẹn event.

### 16.4. Endpoint bí mật không đủ

Một URL chứa token hoặc đường dẫn khó đoán có thể bị lộ qua log/config. Nếu webhook có tác động tới dữ liệu cá nhân, phải xác minh chính xác nguồn, quyền và nội dung theo scheme đáng tin.

## 17. HMAC và chữ ký webhook: nguyên tắc kiểm chứng

**HMAC** cho phép hai bên dùng một bí mật chung để xác minh tính toàn vẹn và nguồn đã biết trong một cơ chế xác thực được thiết kế. Nó **không mã hóa payload** và không tự chứng minh hoạt động xử lý hợp lệ.

### 17.1. Những điều cần xác thực

- Giá trị **raw body** chưa bị parse rồi serialize lại.
- Event ID hoặc delivery ID theo giao thức.
- Timestamp và các trường ngữ cảnh được ký, nếu scheme hỗ trợ.
- Algorithm được phép; không downgrade sang algorithm yếu hoặc không ký.
- Signing secret đúng **publisher/subscription/tenant**.
- Chữ ký so sánh theo hàm thời gian gần như cố định.
- Key rotation có khoảng chồng lấn giới hạn và revocation khi lộ.

### 17.2. Ví dụ giao thức riêng giả lập

Giả sử hai bên chủ động thống nhất scheme demo:

~~~text
signed_bytes = utf8(timestamp + "." + event_id + ".") || raw_body
signature = lowercase_hex(HMAC_SHA256(signing_secret, signed_bytes))

Headers giả lập:
X-Demo-Event-Id: evt-demo-2001
X-Demo-Timestamp: 1796010000
X-Demo-Signature: <hex_digest>
~~~

Scheme này chỉ minh họa **thông điệp cần được ký**; không tương thích mặc định với vendor khác hoặc là tiêu chuẩn chung. Timestamp/event ID cần là thành phần được xác thực, không được chỉ đọc từ header không ký rồi coi đã chống replay.

### 17.3. Mẫu TypeScript xác minh HMAC có kiểm soát

~~~typescript
import { createHmac, timingSafeEqual } from "node:crypto";

type VerifyInput = {
  rawBody: Buffer;
  eventId: string;
  timestamp: string;
  signatureHex: string;
  secret: Buffer; // Lấy từ secret manager theo subscription đã xác thực
};

function verifyDemoSignature(input: VerifyInput): boolean {
  if (!/^[a-zA-Z0-9_-]{1,128}$/.test(input.eventId)) return false;
  if (!/^[0-9]{1,20}$/.test(input.timestamp)) return false;
  if (!/^[a-f0-9]{64}$/i.test(input.signatureHex)) return false;
  if (input.rawBody.length > 1024 * 1024) return false;

  const prefix = Buffer.from(
    input.timestamp + "." + input.eventId + ".", "utf8"
  );
  const signedBytes = Buffer.concat([prefix, input.rawBody]);
  const expected = createHmac("sha256", input.secret)
    .update(signedBytes)
    .digest();
  const received = Buffer.from(input.signatureHex, "hex");
  return received.length === expected.length &&
    timingSafeEqual(received, expected);
}

// Sau khi verifyDemoSignature thành công:
// - Kiểm tra timestamp theo tolerance được thiết kế và đồng hồ tin cậy.
// - Kiểm tra event ID chưa được thực thi qua kho idempotency bền vững.
// - Parse/validate schema, tenant, activity, resource và điều kiện.
// - Ghi event bền vững rồi mới ACK; xử lý side effect có kiểm soát.
~~~

### Giới hạn rất quan trọng của ví dụ

- Hàm demo **chưa có** độ mới timestamp, deduplication, authorized tenant, schema validation, request rate limiting, key rotation, audit hoặc transaction. Nếu chỉ copy hàm rồi gọi là production-secure sẽ sai.
- Không có scheme timestamp chung cho mọi vendor. Signature phải được kiểm tra đúng specification/SDK thực tế.
- Không log secret, raw body, signature header hoặc token để debug.
- Bảo đảm raw bytes được giữ trước khi body parser thay đổi whitespace, encoding hoặc thứ tự JSON.
- Khi nhiều secret đang active trong thời gian rotation, xác minh theo danh sách key có thẩm quyền và chính sách hết hạn, không chấp nhận key bị revoke.

### 17.4. Khi cần ký các thành phần HTTP phức tạp

Nếu phải ký method, path, headers hoặc các phần của HTTP message đi qua proxy, việc canonicalization tùy tiện có nhiều rủi ro. Có thể tham khảo **RFC 9421 — HTTP Message Signatures** hoặc chuẩn provider hỗ trợ, thay vì tự ghép chuỗi mà không có hợp đồng chính xác.

## 18. Replay và duplicate: cùng event có thể đến nhiều lần

Đừng giả định HTTP delivery đúng một lần. Một subscriber trả timeout sau khi đã lưu bản ghi có thể khiến publisher gửi lại, và webhook có thể đến muộn sau sự kiện khác.

### 18.1. Phân biệt replay tấn công và retry hợp lệ

| Tình huống | Hành vi |
| --- | --- |
| Attacker phát lại request có chữ ký đã bắt được | Có thể còn hợp lệ về chữ ký; phải chống replay theo scheme |
| Publisher retry sau timeout | Có thể là request hợp lệ cần ACK nhưng không thực thi trùng |
| Publisher gửi duplicate do lỗi hệ thống | Không được nhân đôi tác động |
| Event tới chậm sau trạng thái mới | Không được đảo ngược trạng thái nghiệp vụ/quyền |
| Người vận hành replay từ DLQ | Phải xác minh event và điều kiện tại lúc replay |

### 18.2. Hai lớp phòng ngừa

**Freshness/replay protection:** Nếu giao thức ký timestamp/event ID, kiểm tra timestamp hợp lệ và cache event ID được xác thực trong cửa sổ cần thiết. Đừng tin timestamp chỉ xuất hiện ở header không được ký.

**Durable idempotency:** Lưu bản ghi event/operation đã nhận hoặc thực thi trong storage bền vững và kiểm tra trước side effect. Cần thiết ngay cả khi đã có freshness window vì retry hợp lệ có thể xảy ra lâu hơn cửa sổ đó.

### 18.3. Idempotency key không chỉ là một chuỗi

Nên ràng buộc key với **publisher/tenant/event type/operation** để tránh hai nguồn dùng cùng ID nhưng đại diện sự kiện khác nhau. Thiết kế unique constraints/transaction giúp ngăn race khi hai worker nhận cùng event đồng thời. Không chỉ kiểm tra “chưa thấy ID” rồi thực hiện bên ngoài mà không có cơ chế chống trùng.

### 18.4. Không biến trạng thái sai thành trạng thái đúng

Nếu receiver đã xử lý event, một lần retry phải trả ACK phù hợp và **không lặp lại** gửi email, cấp quyền, tạo hóa đơn hoặc xóa dữ liệu. Nhưng nếu event mới chỉ nằm trong RAM và chưa được lưu bền vững, không nên tự trả success rồi làm mất event khi service restart.

## 19. Retry, backoff, DLQ và trạng thái xử lý

### 19.1. Phân loại response đúng

| Trường hợp | Xử lý minh họa |
| --- | --- |
| 2xx sau khi receiver đã lưu bền vững | Ghi nhận accepted; side effect có thể xử lý sau |
| 401/403 từ receiver | Kiểm tra key, quyền, subscription; không retry vô hạn vô nghĩa |
| 400/422 do schema sai | Đánh dấu invalid, sửa contract; không phát lại payload lỗi vô hạn |
| 408/429 hoặc timeout/rate limit | Retry có backoff/jitter theo thỏa thuận và bảo vệ khỏi duplicate |
| 5xx tạm thời | Retry giới hạn, giám sát; chuyển DLQ khi vượt ngưỡng |
| 3xx redirect | Không tự gửi dữ liệu tới đích mới chưa được kiểm tra |
| Kết quả không rõ do mất kết nối sau gửi | Không suy ra thất bại hay thành công; idempotency và reconciliation |

HTTP status chỉ thể hiện **kết quả giao tiếp ở một điểm**. Một response 202 Accepted thường có nghĩa phía nhận chấp nhận xử lý bất đồng bộ, không chứng minh nghiệp vụ đã hoàn tất hoặc dữ liệu đã xóa ở downstream.

### 19.2. Cấu trúc trạng thái delivery

~~~mermaid
flowchart TD
    E["EVENT_CREATED"] --> P["POLICY_CHECK"]
    P -->|"Không đủ điều kiện"| B["BLOCKED / REVIEW"]
    P -->|"Đạt"| Q["QUEUED"]
    Q --> S["SENDING"]
    S -->|"ACK hợp lệ"| A["ACKNOWLEDGED"]
    S -->|"Lỗi tạm"| R["RETRY_SCHEDULED"]
    R --> P
    S -->|"Lỗi không khôi phục"| D["DLQ / ESCALATED"]
    A --> X["DOWNSTREAM_EXECUTED"]
    X --> V["VERIFIED khi cần"]
    D --> C["Manual reconciliation"]
    C --> P
~~~

### 19.3. Queue không phải vùng miễn trừ privacy

Queued event có thể chứa dữ liệu cá nhân, dù chưa tới vendor. DLQ lưu event lỗi lâu hơn bình thường và có thể bị nhiều nhân viên hỗ trợ truy cập. Cần dữ liệu tối thiểu, encryption, IAM, retention, log an toàn, redrive có phê duyệt và xóa khi không còn cần.

### 19.4. Backoff không được làm tồn tại thông tin vô hạn

Giới hạn retry, tuổi tối đa của message và phương án sau khi hết hạn phải được quyết định theo nghiệp vụ, hợp đồng và luật; không dùng một số cố định như một nghĩa vụ pháp lý chung. Sau khi hết điều kiện hoặc purpose bị thu hồi, dừng việc phát dữ liệu mới thay vì cố gửi hết backlog.

### 19.5. Đối chiếu kết quả (reconciliation)

Với thao tác quan trọng như xóa dữ liệu hoặc hủy đăng ký, đối chiếu delivery status với **trạng thái thật tại vendor**. Nếu vendor chỉ có ACK, case phải giữ trạng thái pending/partial khi chưa xác minh phần thực thi cần thiết.

## 20. Event ordering, version và thay đổi quyền trong thời gian chờ

### 20.1. Vấn đề sai thứ tự

09:00: Event A ghi **GRANTED** cho mục đích cá nhân hóa theo lựa chọn giả định.

10:00: Event B ghi **WITHDRAWN**, version mới.

10:05: Receiver nhận B rồi mới nhận A do retry.

Nếu receiver cập nhật chỉ theo thời gian đến, trạng thái cũ có thể **mở lại hoạt động đã bị rút**.

### 20.2. Biện pháp

- Định nghĩa nguồn sự thật và phiên bản trạng thái có thẩm quyền.
- Dùng version hoặc sequence có phạm vi rõ theo subject/purpose.
- Event cũ không ghi đè state mới; trạng thái cần xử lý như state machine.
- Consumer kiểm tra lại điều kiện trước side effect theo hoạt động.
- Không tin timestamp từ caller không xác thực; điều kiện hiệu lực phải có ý nghĩa đúng.
- Retry và DLQ replay phải xét state hiện tại.
- Thiết kế xử lý event bị mất, duplicate và xử lý một phần.

### 20.3. Khi event là thông báo về trạng thái chứ không phải dữ liệu cuối

Một webhook có thể chỉ nói “trạng thái đã đổi”. Receiver nên truy vấn API có authz hiện hành để lấy trạng thái nếu phù hợp, thay vì coi event payload trễ là nguồn sự thật vĩnh viễn. Tuy nhiên, pull cũng cần giới hạn quyền và hạn tránh làm lộ dữ liệu ngoài scope.

### 20.4. Không áp đặt thứ tự toàn cục

Trong hệ thống phân tán, event từ nhiều shard hoặc vendor có thể không có total order. Thiết kế theo **đối tượng và thao tác**: version theo subject/purpose, idempotency theo event, transaction/optimistic concurrency, và reconciliation khi cần.

## 21. Purpose, consent và lựa chọn: API/webhook phải biết lúc nào không được gửi

Một hoạt động xử lý có thể cần sự đồng ý hoặc dựa trên điều kiện/căn cứ khác theo chế độ pháp lý áp dụng. **Không mặc định mọi API đều yêu cầu consent, nhưng cũng không dùng sự tồn tại của API key để hợp thức hóa chia sẻ.**

### 21.1. Thiết kế theo activity

| Activity | Ví dụ | Cần quyết định gì trước khi chia sẻ |
| --- | --- | --- |
| Thông báo giao dịch | Cập nhật khóa học đã đăng ký | Mục đích và điều kiện phục vụ hoạt động |
| Tiếp thị | Đồng bộ nhóm quảng cáo | Điều kiện và lựa chọn phù hợp, scope bên nhận |
| Thống kê | Đo số lượt hoàn thành | Có thể dùng aggregate hay cần ID người học? |
| Gợi ý cá nhân | Gửi đặc trưng tới recommender | Điều kiện xử lý và ràng buộc subject |
| Phân tích hành vi | SDK đẩy event sử dụng | Những trường/recipient/vendor nào được duyệt? |
| Thực hiện quyền | Gửi chỉ dẫn xóa đến processor | Xác minh yêu cầu, scope, ngoại lệ và trách nhiệm |

### 21.2. Gắn trạng thái với mục đích, không chỉ người dùng

Một người có thể chấp thuận thông báo dịch vụ nhưng từ chối tiếp thị, hoặc có những hoạt động không dùng consent làm căn cứ. Vì thế trạng thái cần phản ánh **đúng purpose, scope, recipient/version và điều kiện hiện hành**, không phải một biến global allowed=true cho mọi thứ.

### 21.3. Trạng thái không rõ phải có hành vi an toàn

| State minh họa | Hoạt động đang dựa trên consent |
| --- | --- |
| GRANTED còn hiệu lực, đúng scope | Tiếp tục nếu mọi điều kiện khác đạt |
| DENIED | Không phát dữ liệu cho hoạt động đó |
| WITHDRAWN | Không khởi tạo xử lý mới dựa trên lựa chọn đã rút |
| UNKNOWN/PENDING | Không tự coi là đồng ý |
| STALE/OUT_OF_SCOPE | Chặn hoặc chuyển review |
| Service kiểm tra trạng thái bị lỗi | Không fail-open cho activity cần consent |

Những trường hợp xử lý khác đã được đánh giá không nhất thiết ngừng theo trạng thái consent marketing. Chẳng hạn, một chức năng học tập có điều kiện riêng không nên bị vô hiệu hóa toàn bộ chỉ vì công cụ cá nhân hóa không xác minh được lựa chọn.

### 21.4. Consumer và vendor cần nhận thay đổi đúng cách

Đối với luồng dựa trên consent, xem cả frontend SDK, producer, queue, worker, dữ liệu đã xuất và downstream/vendor. Withdrawal có thể yêu cầu **dừng xử lý mới**, đồng thời đánh giá dữ liệu đã có theo quyền và quy tắc áp dụng; không tự suy diễn rằng mọi dữ liệu lịch sử luôn phải xóa tức thì hoặc có thể giữ vô hạn.

## 22. Quyền của chủ thể dữ liệu qua API và webhook

Quyền truy cập, sửa, xóa, hạn chế, phản đối hoặc những quyền khác tùy luật có thể đòi hỏi tổ chức **xác định các bên nhận đã nhận dữ liệu** và phối hợp thực hiện trong phạm vi hợp lệ.

### 22.1. API phục vụ DSAR không nên là export-all

Một yêu cầu truy cập của người dùng A phải được xác minh danh tính/quyền đại diện, phân định scope dữ liệu và tôn trọng quyền của người khác. Một response có thể chứa thông tin người nhận B, người hỗ trợ hoặc nhân viên; việc trả toàn bộ đối tượng thô là nguy hiểm.

### 22.2. Các luồng thường cần tích hợp

| Nghiệp vụ | Operation khả dĩ | Rủi ro |
| --- | --- | --- |
| Truy cập/cung cấp dữ liệu | Secure export hoặc download | Link lộ, sai tenant, dữ liệu người khác |
| Sửa dữ liệu | Update + sync tới bên nhận có thẩm quyền | Bản sao cũ ghi đè giá trị mới |
| Hạn chế xử lý | Update policy và dừng producer/consumer | Queue cũ vẫn gửi |
| Rút lại lựa chọn | Choice change + stop relevant processing | Vendor không ngừng activity |
| Xóa | Scoped deletion instruction | Xóa nhầm, bỏ sót subprocessor, ACK bị coi là hoàn tất |
| Phản đối/điều chỉnh hoạt động | Purpose-specific suppression | Dùng lại dữ liệu từ nơi khác |

### 22.3. Luồng điều phối quyền với processor

~~~mermaid
sequenceDiagram
    participant U as Chủ thể
    participant O as Privacy Operations
    participant L as Privacy/Legal
    participant D as Data/Engineering
    participant V as Vendor API
    participant S as Subprocessor
    U->>O: Yêu cầu quyền
    O->>L: Xác minh phạm vi và điều kiện
    L-->>D: Operation và dataset được duyệt
    D->>V: Instruction có xác thực và scoped identifiers
    V->>S: Chuyển theo quan hệ/hợp đồng
    S-->>V: Kết quả / ngoại lệ
    V-->>D: ACK, EXECUTED hoặc trạng thái khác
    D-->>O: Kết quả đã xác minh và điểm còn mở
    O-->>U: Phản hồi phù hợp tình trạng
~~~

Không phải bên nhận nào cũng là processor chịu chỉ dẫn trực tiếp. Với controller độc lập hoặc cơ quan có thẩm quyền, phải đánh giá quan hệ và nghĩa vụ riêng, không tự gửi lệnh xóa toàn bộ dữ liệu mà không có quyền.

### 22.4. Không biến DSAR thành nguồn tiết lộ dữ liệu mới

Không gửi ảnh giấy tờ, email thô hoặc hồ sơ đầy đủ trong webhook chỉ để xác minh người yêu cầu. Dùng case reference, identity/scope đã được thẩm định và kênh phù hợp. Đường trả file phải được bảo vệ, giới hạn quyền, thời gian tồn tại và đối tượng nhận.

## 23. Xóa, retention và lifecycle của dữ liệu sau chia sẻ

Khi một webhook đã tới vendor, việc xóa event khỏi queue nội bộ không xóa dữ liệu ở bên nhận. Cần biết **đã tiết lộ cho bên nào, nơi bản sao được tạo và thời hạn xử lý**.

### 23.1. Data lifecycle theo nơi tồn tại

| Nơi lưu | Điều cần kiểm tra |
| --- | --- |
| Database nguồn | Retention và quyết định xóa/hạn chế tại nguồn |
| Outbox | Event còn pending bao lâu, có trường cá nhân không? |
| Delivery queue | TTL, mã hóa, quyền đọc, replay policy |
| DLQ | Giới hạn lưu, access review và thao tác redrive |
| HTTP request log | Header/query/body có PII hoặc token không? |
| Vendor chính | Dataset/field, mục đích, bản sao, quyền và thời hạn |
| Subprocessor | Quan hệ, nơi lưu/truy cập, nghĩa vụ tương ứng |
| Cache/search/warehouse | Dữ liệu dẫn xuất có còn khả năng liên kết cá nhân không? |
| Backup/snapshot | Khôi phục có làm tái sinh dữ liệu đã xử lý xóa hợp lệ không? |
| Client/mobile/browser | SDK, local queue, offline retries và trạng thái cũ |

### 23.2. Retention không phải một con số tùy tiện

Thời gian giữ ở mỗi nơi phải được xác định từ mục đích, nghĩa vụ hợp lệ, loại dữ liệu, hợp đồng và luật áp dụng. Bài này không đặt sẵn “30 ngày” hay “90 ngày” như chuẩn chung. Một event dùng để debug không tự được giữ mãi để có thể điều tra về sau.

### 23.3. Xóa bản ghi gốc và ngăn tái sinh

Nếu một event trong DLQ còn chứa hồ sơ đã được xóa hợp lệ, redrive mù quáng có thể tạo lại dữ liệu ở bên nhận. Cần policy recheck, deletion ledger/restore guard hoặc cơ chế tương đương, cùng xử lý version và các trường hợp đặc biệt theo luật.

### 23.4. Khi vendor trả trạng thái thành công

**SENT** chứng minh request đã phát; **ACKNOWLEDGED** xác nhận nhận; **EXECUTED** biểu thị thao tác được báo đã thực hiện; **VERIFIED** là đã đối chiếu theo phạm vi/tiêu chí. Cách gọi trạng thái phải được thống nhất trong contract, không suy ra từ một HTTP 200/202.

### 23.5. Kiểm soát các nguồn thừa

Tốt hơn việc cố xóa mọi bản sao là **không đưa PII thừa vào queue, log hoặc webhook ngay từ đầu**. Tối thiểu hóa tại producer giảm số nơi phải rà soát quyền và retention.

## 24. Chia sẻ với vendor, subprocessor và chuyển dữ liệu

### 24.1. Điều Security review và điều Privacy/Legal quyết định

Security/Engineering xác minh authentication, API security, crypto, logging, egress, field allowlist, key rotation và xử lý sự cố. Privacy/Legal cùng Business/Data Owner đánh giá vai trò, mục đích, cơ sở/điều kiện, minh bạch, quyền, retention và thủ tục chuyển dữ liệu theo phạm vi luật.

### 24.2. Những gì phải ghi trong register

| Nhóm | Thông tin |
| --- | --- |
| Identity | Pháp nhân/vendor, dịch vụ và owner |
| Activity | API/webhook name, purpose, operation, data category |
| Role | Quan hệ xử lý theo hoạt động |
| Subject | Nhóm chủ thể, bao gồm người không có tài khoản |
| Destination | Endpoint, tenant, vùng lưu/truy cập, subprocessor |
| Authorization | Scope, credential, trường và chính sách |
| Contract | DPA/thoả thuận phù hợp, thay đổi, incident, audit |
| Rights | Điều phối DSAR, xóa/khắc phục, cách đối chiếu |
| Retention | Source, queue, vendor, backup, mục đích/ngoại lệ |
| Monitoring | Kỳ review, scope drift, delivery failure, incident |

### 24.3. Chuyển dữ liệu xuyên biên giới có thể xảy ra ngoài dự kiến

Một vendor có thể lưu ở một vùng nhưng nhân viên hỗ trợ truy cập từ quốc gia khác, có subprocessor ở nơi khác hoặc failover sang vùng mới. Cần vẽ **nơi gửi, nơi lưu, nơi truy cập, bên nhận tiếp và kênh API/SDK/log**, sau đó đánh giá yêu cầu pháp lý với người có thẩm quyền. Không coi TLS hoặc chọn vùng cloud là đủ quyết định tính hợp lệ của chuyển dữ liệu.

### 24.4. Khi vendor thay đổi phiên bản

SDK mới có thể tự thêm event, trường thiết bị hoặc endpoint; API mới có thể đổi mục đích dùng dữ liệu cho AI. **Change review phải so hành vi thực với data-sharing contract**, không chỉ xem semantic version và chứng nhận bảo mật.

## 25. Logging, observability và privacy-preserving audit

Tổ chức cần log để phát hiện abuse, lỗi delivery và phục vụ điều tra. Nhưng log đầy đủ payload có thể trở thành **bản sao PII mới, có quyền rộng và retention dài**.

### 25.1. Dữ liệu audit phù hợp

| Trường gợi ý | Giá trị |
| --- | --- |
| event_ref/delivery_ref | Đối chiếu gửi/nhận |
| source_workload | Ai phát sự kiện |
| activity/purpose_ref | Mục đích nào đã được kiểm tra |
| tenant_ref | Ranh giới khách hàng |
| schema_version | Contract tại thời điểm xử lý |
| recipient_ref | Đích đã được phê duyệt |
| policy_decision/version | Cho phép, chặn hoặc chờ review |
| attempt_count | Số lần delivery |
| HTTP status class | Giao tiếp thành công hay lỗi loại gì |
| processing_state | ACK, EXECUTED, VERIFIED, PARTIAL |
| occurred_at/correlation | Thời điểm và truy vết |
| error_code | Mã lỗi không lộ dữ liệu |

### 25.2. Những gì không nên log mặc định

- Raw HTTP request/response body có PII.
- Authorization/Cookie headers, signing secret, chữ ký hoặc token.
- URL chứa query nhạy cảm hay pre-signed download link.
- Nội dung giấy tờ, hồ sơ y tế, ảnh và thông tin tài chính.
- Toàn bộ stack trace serialize đối tượng người dùng.
- Giá trị identity mapping hoặc khóa bút danh nếu không thật cần.

### 25.3. Metadata vẫn có thể liên kết cá nhân

Event ID, stable subject_ref và timestamp có thể kết hợp để nhận diện hoặc suy đoán hành vi. Vì vậy audit cần quyền, retention, bảo mật, mục đích và cơ chế xử lý quyền phù hợp, không được tuyên bố “không có PII” chỉ vì không ghi tên.

### 25.4. Quan sát tại điểm side effect

Nếu kiểm tra “không xuất dữ liệu khi người dùng đã WITHDRAWN”, cần kiểm tra request thật từ publisher, queue/worker và vendor khi có thể; chỉ xem frontend network hoặc backend decision log có thể bỏ sót đường đi khác.

## 26. Mã hóa, bảo vệ credential và ký sự kiện

### 26.1. TLS bảo vệ kênh, không quyết định mục đích

HTTPS/TLS và xác minh certificate là lớp bắt buộc của hầu hết tích hợp Internet hiện đại. Nhưng nếu request tới đúng vendor bằng một kênh được mã hóa chứa **dữ liệu ngoài phạm vi**, vấn đề quyền riêng tư vẫn xảy ra.

### 26.2. Secret riêng theo subscription/recipient

Một shared HMAC secret cho hàng trăm khách hàng khiến thu hồi và khoanh vùng sự cố khó khăn. Ưu tiên key/secret riêng theo recipient/subscription khi kiến trúc cho phép, giới hạn ai được đọc, lưu trong secret manager và có audit.

### 26.3. Rotation có kế hoạch

Khi đổi signing key:

1. Cấp key mới trong kênh an toàn, ràng buộc subscription.
2. Định nghĩa thời gian chồng lấn và phiên bản key nếu contract hỗ trợ.
3. Receiver chấp nhận key cũ/mới **chỉ trong khoảng hợp lệ**.
4. Publisher chuyển sang dùng key mới và kiểm thử delivery.
5. Thu hồi key cũ, kiểm tra tồn tại ở logs, config và backup.
6. Với key bị lộ, có thể cần revoke ngay thay vì duy trì overlap.

### 26.4. Chữ ký không phải encryption

HMAC giúp phát hiện sửa đổi và xác thực nguồn biết bí mật chung, nhưng payload vẫn là bản rõ cho các bên trên đường truyền nếu TLS không bảo vệ hoặc ở nơi được giải mã. Một receiver hợp lệ cũng có thể dùng dữ liệu sai mục đích. Bảo mật và chính sách sử dụng phải được thiết kế cùng nhau.

### 26.5. Key thất lạc không xóa dữ liệu đã tiết lộ

Nếu signing key bị lộ, phải đánh giá thời gian tồn tại, event giả có thể được chấp nhận, thay đổi dữ liệu, bên nhận và các thao tác đã diễn ra. Rotate key không đảo ngược một lệnh xóa nhầm hoặc thông tin đã gửi tới bên ngoài.

## 27. Giới hạn tải, rate limiting và availability

Webhook endpoint thường đối mặt traffic đột biến. Quá tải có thể làm mất event thực hiện quyền, thông báo, hoặc làm lộ dữ liệu do debug khẩn cấp.

### 27.1. Controls cần cân nhắc

| Kiểm soát | Mục tiêu |
| --- | --- |
| Max payload size | Chặn event khổng lồ hoặc dữ liệu thừa |
| Method/content-type allowlist | Giảm input bất ngờ |
| Per-recipient rate limits | Chặn một subscriber làm cạn tài nguyên |
| Backpressure/queue | Tách nhận và xử lý nghiệp vụ |
| Timeouts | Tránh request treo |
| Bounded retries | Không retry mãi khi điều kiện/endpoint không phù hợp |
| Dead-letter/alert | Không làm mất event mà không ai biết |
| Circuit breaker | Hạn chế gọi lỗi liên tiếp, có recovery policy |
| Per-operation quotas | Tránh export dữ liệu hàng loạt ngoài nhu cầu |

### 27.2. Không trả success khi chưa lưu bền vững

Nếu endpoint trả 200/202 rồi server crash trước khi lưu event, publisher có thể ngừng retry và tác vụ biến mất. Cần thiết kế **ACK sau durable acceptance** hoặc theo protocol provider, rồi xử lý bất đồng bộ có theo dõi.

### 27.3. Không giữ backlog trái điều kiện

Khi vendor outage, một queue chứa sự kiện có subject reference có thể tồn tại lâu hơn dự kiến. Sau khôi phục, worker phải xét **điều kiện hiện tại, tuổi event và bản sao đã xóa/hạn chế**. Không được gửi tất cả event cũ chỉ vì mục tiêu “đạt 100% delivery”.

### 27.4. Webhook liên quan quyền chủ thể cần đường dự phòng

Nếu pipeline xử lý yêu cầu quyền bị ngừng, case vẫn cần được nhận diện và theo dõi trong hệ thống chính, có owner/escalation và deadline theo luật áp dụng. Không dùng trạng thái delivery failed như lý do khiến yêu cầu chủ thể bị mất hoặc bị đóng sai.

## 28. Change management: schema, event type và endpoint là thay đổi quyền riêng tư

Một tích hợp có thể đổi khi:

- Thêm trường mới vào API response hoặc webhook payload.
- Đổi event name hoặc biến một event tổng hợp thành event cấp người.
- Thêm endpoint, vùng hạ tầng, CDN, AI service hoặc subprocessor.
- Đổi OAuth scope, token privilege hoặc IAM role.
- Bật tự động retry, replay hoặc DLQ retention dài hơn.
- Thêm purpose marketing/training từ dữ liệu trước chỉ dùng cho học tập.
- Đổi cách ánh xạ tenant/subject hoặc nguồn consent.
- Thêm tài liệu đính kèm, URL tải file, payload free text.
- Chuyển môi trường staging/prod hoặc thay account vendor.
- Đổi policy lưu/xóa hoặc khả năng hỗ trợ DSAR.

### Quy trình đánh giá lại

1. So sánh contract hiện tại và thay đổi dự kiến.
2. Xem mục đích, dữ liệu, chủ thể và recipient có đổi không.
3. Đánh giá điều kiện/role/pháp lý với Privacy/Legal khi cần.
4. Cập nhật data map, vendor register và policy.
5. Chạy threat model liên quan với Security.
6. Cập nhật schema validation, signature, authz, idempotency và test.
7. Triển khai theo phạm vi đã được duyệt, có monitoring/rollback.
8. Ghi bản phê duyệt, owner, những điểm chưa xác minh và kết quả thực tế.

**Không xem việc thêm một trường JSON là thay đổi “chỉ backend”** khi trường đó có thể định danh, suy luận hoặc tiết lộ thông tin cá nhân cho một bên mới.

## 29. Incident response khi API/webhook chia sẻ sai dữ liệu

### 29.1. Tình huống kích hoạt

Một webhook gửi payload học viên sang endpoint sai; API bị lỗi IDOR; signing secret bị lộ; vendor đổi subprocessor mà không có review; một event withdrawal cũ bị replay; hoặc log chứa đường tải file nhạy cảm.

### 29.2. Quy trình chín bước

1. **Phát hiện và triage:** Xác định loại luồng, tài nguyên, tenant, người nhận và dữ liệu có thể bị ảnh hưởng.
2. **Containment:** Dừng subscription/export có rủi ro, thu hồi key hoặc chặn endpoint theo quyết định phù hợp.
3. **Bảo vệ bằng chứng tối thiểu:** Delivery ID, timeline, policy version, sự kiện, truy cập và nơi chưa quan sát.
4. **Xác định phạm vi:** Nhóm chủ thể, loại dữ liệu, số lượng ước tính có căn cứ, bản sao và bên nhận tiếp.
5. **Liên hệ vendor theo kênh có thẩm quyền:** Yêu cầu cô lập, hạn chế sử dụng, điều tra, bằng chứng và phối hợp.
6. **Kích hoạt Privacy/Legal:** Đánh giá nghĩa vụ báo cáo/thông báo, quyền và biện pháp theo luật áp dụng.
7. **Khắc phục kỹ thuật:** Sửa field contract, authz, signature, IAM, queue/replay và endpoint allowlist.
8. **Đối chiếu kết quả:** Dữ liệu có thực sự bị nhận/sử dụng không, có bản sao hay hoạt động nào còn mở?
9. **Phòng tái diễn:** Test hồi quy, drift alert, review owner và quản trị thay đổi.

### 29.3. Phân biệt bằng chứng

| Kết luận | Điều cần có |
| --- | --- |
| “Đã chặn request mới” | Config/policy/traffic evidence |
| “Chưa có bằng chứng vendor đã đọc” | Nêu logging coverage và điểm chưa xác minh |
| “Payload đã tới vendor” | Delivery/ack evidence phù hợp |
| “Dữ liệu đã xóa ở bên nhận” | Kết quả theo dataset/scope được xác minh |
| “Không còn rủi ro” | Không nên kết luận tuyệt đối khi còn điểm mù |

Không tự nói “không có rò rỉ” chỉ vì API trả 500, vì request có thể đã đến vendor trước timeout. Không gửi toàn bộ payload bị lộ vào nhóm chat điều tra; dùng tham chiếu và kênh hạn chế.

## 30. Phân vai quản trị và RACI

**R = thực hiện; A = chịu trách nhiệm cuối; C = tham vấn; I = được thông tin.** Tổ chức phải điều chỉnh theo cấu trúc và thẩm quyền thực tế, tách các quyết định có accountable khác nhau.

| Công việc | Product/Data Owner | Privacy/Legal | Security | Engineering/Data | Vendor Management | QA/SRE |
| --- | --- | --- | --- | --- | --- | --- |
| Nhu cầu/mục đích chia sẻ | A/R | C | C | C | C | I |
| Xác minh điều kiện pháp lý và quyền | C | A/R | C | C | C | I |
| Chọn trường và recipient tối thiểu | A về yêu cầu | C | C | R | C | C |
| Xác minh role, DPA, chuyển dữ liệu | C | A/R | C | C | R điều phối | I |
| Thiết kế threat model & control | C | C | A/R | R implementation | C | C |
| Triển khai API authz/purpose/field gate | C | C | C/Reviewer | A/R | I | R kiểm thử |
| Triển khai ký/xác minh webhook & retry | I | C | C/Reviewer | A/R | C vendor contract | R vận hành/test |
| Quản lý secret, egress, monitoring | I | C | A tiêu chuẩn security | R phần code | C | R hạ tầng |
| Xác minh scope DSAR/vendor operation | C | A/R quyết định quyền | C | R thao tác | R liên hệ vendor | R theo dõi |
| Triage sự cố kỹ thuật | I | C | A/R | R hỗ trợ | R phối hợp vendor | R vận hành |
| Nghĩa vụ thông báo sự cố | C | A/R | C cung cấp evidence | C | C | I |
| Offboarding & data return/deletion | A về quan hệ | A về nghĩa vụ pháp lý riêng | C | R phần tích hợp | R điều phối | R hạ tầng |

**Lưu ý:** Một số hàng có nhiều chiều chịu trách nhiệm (ví dụ offboarding có quyết định nghiệp vụ và nghĩa vụ pháp lý). Trong RACI chính thức, tách thành quyết định cụ thể để mỗi hoạt động có một A rõ; không dùng review của Security thay cho quyết định pháp lý hoặc ngược lại.

### Khi phát hiện điểm mâu thuẫn

Product muốn gửi toàn bộ lịch sử học vì đối tác yêu cầu, Security thấy payload quá mức và Privacy chưa đánh giá secondary use. Quy trình phù hợp: tạm chặn phần chia sẻ chưa đủ điều kiện, Product chứng minh nhu cầu, Data đề xuất phương án ít dữ liệu, Privacy/Legal xác minh điều kiện, Security/Engineering thiết kế test và owner có thẩm quyền quyết định phần rủi ro còn lại. **Không sửa payload thành công thức khác để lách chính sách.**

## 31. Case study A — EdTech gửi webhook hoàn thành khóa học

### 31.1. Bối cảnh

Một nền tảng EdTech muốn đếm lượt hoàn thành khóa học trên công cụ Analytics A. Mỗi khi học viên hoàn thành bài, backend phát event. SDK A đề nghị gửi tên, email, ngày sinh, course history, thiết bị và thông tin location; Product chỉ cần tỷ lệ hoàn thành theo loại khóa.

### 31.2. Những quyết định cần tách

| Vấn đề | Câu hỏi | Định hướng |
| --- | --- | --- |
| Mục đích | Cần tỷ lệ theo khóa hay hồ sơ hành vi từng người? | Phân biệt thống kê và cá nhân hóa |
| Dữ liệu | Có thật cần email, ngày sinh, IP? | Tối thiểu hóa/aggregate khi đủ |
| Actor | Service nào gửi event? | Workload identity theo operation |
| Recipient | Analytics A có subprocessor không? | Data flow, hợp đồng, review |
| Policy | Điều kiện xử lý và lựa chọn ra sao? | Privacy/Legal đánh giá, kỹ thuật thực thi |
| Webhook retry | Worker có gửi event cũ sau withdrawal? | Recheck, expiry, version |
| Retention | Event ở DLQ và vendor bao lâu? | Quy tắc và owner theo nơi |

### 31.3. Thiết kế minh họa

1. Product xác định kết quả: số lượt hoàn thành theo nhóm khóa/kỳ, không cần lịch sử từng người.
2. Data đề xuất aggregation nội bộ khi đáp ứng yêu cầu, giảm hoặc bỏ subject identifier.
3. Privacy/Legal xem phạm vi xử lý và điều kiện chia sẻ; vendor được đánh giá theo hoạt động.
4. Engineering tạo payload schema allowlist và subscription chỉ nhận **course.completed**.
5. Security thiết kế API/workload scope, HTTPS, chữ ký, SSRF control, secrets và monitoring.
6. Publisher không đẩy bản ghi raw profile vào queue; retry có expiry và recheck nếu cần.
7. QA test khi chưa đủ điều kiện, đổi lựa chọn, field mới, sai recipient, duplicate và out-of-order.
8. Vendor có đường giải quyết quyền chủ thể/retention trong phạm vi áp dụng.

### 31.4. Tiêu chí nghiệm thu

- Không có email, số điện thoại, ngày sinh, text hỗ trợ trong payload thống kê.
- Không gửi event tới account vendor khác hoặc endpoint chưa được duyệt.
- Nếu activity cần consent, UNKNOWN/DENIED/WITHDRAWN không phát dữ liệu trái phạm vi.
- Retry/delivery duplicate không nhân đôi số lượt.
- Một event cũ không ghi đè trạng thái mới hoặc hồi sinh hồ sơ đã hạn chế.
- Có bằng chứng payload thực, không chỉ cấu hình trên dashboard.

**Bài học:** Không phải chọn giữa “không có phân tích” và “gửi full profile”. Có thể thay thiết kế luồng dữ liệu để đạt mục tiêu với ít thông tin cá nhân hơn.

## 32. Case study B — Đơn hàng có người mua và người nhận

### 32.1. Bối cảnh

Người mua An tạo đơn giao cho Bình. Hệ thống gửi API tới đơn vị giao vận C với tên, điện thoại, địa chỉ người nhận. C gửi webhook cập nhật trạng thái vận chuyển. C có một ứng dụng định tuyến của bên D; một webhook chứa nguyên địa chỉ và số điện thoại Bình dù hệ thống mua hàng chỉ cần mã trạng thái.

### 32.2. Rủi ro

- Dữ liệu hai chủ thể xuất hiện trong một đơn.
- C có thể có hoạt động xử lý riêng hoặc các vai trò khác nhau theo mục đích.
- Webhook callback chứa PII thừa, rồi được lưu vào log/queue.
- Status event có thể bị giả mạo hoặc gửi lại, gây ghi sai giao nhận.
- Request truy cập/xóa từ Bình cần xác minh và phân quyền phù hợp dù họ không có tài khoản.
- D có thể được phép tiếp cận địa chỉ để định tuyến theo quan hệ được đánh giá; không tự coi mọi bên nhận downstream là giống nhau.

### 32.3. Thiết kế tốt hơn

| Operation | Dữ liệu/kiểm soát |
| --- | --- |
| Create shipment API | Chỉ các trường giao nhận cần thiết, scope order/recipient |
| Status webhook | shipment_ref + status + event metadata tối thiểu |
| Webhook verification | Scheme ký hợp lệ, replay/duplicate protection |
| Update order state | State machine, không lùi từ delivered về in_transit do event muộn |
| Customer support | Trả đúng thông tin An hoặc Bình theo quyền đã xác minh |
| Data subject request | Review phạm vi và vai trò từng bên; downstream reconciliation |
| Retention/offboarding | Data map và hợp đồng rõ cho C/D, bản sao và chứng từ |

### 32.4. Test

Tạo An/Bình giả với hai tenant và cùng shipment ref nội bộ để thử nhầm scope; gửi webhook có chữ ký sai hoặc event phiên bản cũ; đảm bảo không cập nhật sai, không log địa chỉ và không xuất dữ liệu người khác từ API.

**Bài học:** Một bản ghi nghiệp vụ có thể liên quan nhiều chủ thể; API/webhook phải giới hạn cả **đối tượng, mục đích và trường**, không chỉ giới hạn hệ thống nhận.

## 33. Case study C — Webhook thanh toán bị gửi trùng và giả mạo

### 33.1. Bối cảnh

Ứng dụng thương mại nhận webhook từ payment provider về trạng thái thanh toán. Event thường bị retry khi receiver timeout. Một kẻ khác thử gửi POST giống cấu trúc payment.succeeded, trong khi một message hợp lệ tới hai lần.

### 33.2. Cần kiểm tra

1. Receiver giữ raw body và xác minh đúng signature scheme của payment provider.
2. Từ chữ ký và subscription xác định tenant/payment provider đáng tin; không tin các trường tự khai.
3. Event ID được deduplicate bền vững, thao tác hậu xử lý có idempotency.
4. Transaction được đối chiếu với trạng thái thanh toán và order thật từ nguồn có thẩm quyền khi cần.
5. Event đến sai thứ tự không đảo ngược trạng thái đã xác minh.
6. Payload không ghi vào log debug các chi tiết thanh toán/khách hàng ngoài nhu cầu.
7. Lỗi ACK không tạo hai giao dịch hoặc hai thông báo.

### 33.3. Phân biệt các trạng thái

| Trạng thái | Ý nghĩa |
| --- | --- |
| VALID_SIGNATURE | Sự kiện đến từ nguồn biết signing secret/key theo scheme; chưa chứng minh business state hợp lệ |
| DURABLY_ACCEPTED | Receiver đã lưu event đáng tin để xử lý |
| BUSINESS_VERIFIED | Transaction/order được kiểm tra phù hợp |
| SIDE_EFFECT_EXECUTED | Nghiệp vụ đã thực hiện có idempotency |
| RECONCILED | Trạng thái đã được đối chiếu khi cần |

**Không trả thông tin người mua khác tenant** chỉ vì payment ID có trong webhook; receiver phải gắn provider account, merchant, order và tenant đúng.

### 33.4. Kết luận

Chữ ký ngăn giả mạo payload trong phạm vi thiết kế; idempotency và state verification ngăn nhân đôi hoặc ghi sai dữ liệu. Cả hai đều cần; một chữ ký hợp lệ không đồng nghĩa nghiệp vụ được phép hoặc người gửi có quyền sửa mọi order.

## 34. Case study D — API AI SaaS và mục đích tái sử dụng dữ liệu

### 34.1. Bối cảnh

Đội Support muốn gửi ticket chăm sóc khách hàng cho AI SaaS để tóm tắt. Ticket có tên, email, số đơn, một số trường hợp chứa thông tin sức khỏe, nội dung về người thứ ba và file đính kèm. Vendor có thêm tính năng “service improvement/model training” mặc định.

### 34.2. Phân tích dữ liệu và bên nhận

| Thành phần | Rủi ro | Cách giảm |
| --- | --- | --- |
| Raw ticket body | Nội dung nhạy cảm và nhiều chủ thể | Giảm/che field, thử với synthetic |
| Attachments | Ảnh, giấy tờ, tệp không liên quan | Không gửi mặc định, có lựa chọn xử lý riêng |
| Token API | Quyền gọi mọi model/workspace | Scope theo service/tenant, secret manager |
| Input/output logs | PII và mô hình tạo nội dung mới | Xác minh retention, log policy, hợp đồng |
| Model training | Mục đích thứ cấp của vendor | Review vai trò/điều kiện, giới hạn/cấu hình hoặc không dùng |
| Subprocessor | Lưu, inference, hỗ trợ kỹ thuật | Danh mục và luồng thực tế |
| Subject rights | Prompt, response, embeddings, backup | Điều phối đúng phạm vi và điều kiện |

### 34.3. Chiến lược triển khai

1. Prototyping bằng synthetic tickets, không đưa production dump sang vendor để “kiểm tra chất lượng”.
2. Product mô tả giá trị cần từ tóm tắt, không gửi trường không cần.
3. Privacy/Legal xem purpose, các nhóm chủ thể, điều kiện và vai trò vendor.
4. Vendor Management xem nơi xử lý, subprocessor, khả năng train/log, xóa/trả.
5. Engineering xây field sanitization, token scope, API recipient allowlist và audit.
6. Security kiểm thử injection, PII leakage, webhook/callback, logging, key rotation và incident.
7. Hạn chế hoạt động nếu phần training/secondary use chưa được đánh giá hoặc không thể đáp ứng yêu cầu.

### 34.4. Bài học

Một endpoint có HTTPS và API token hợp lệ không tự cho phép vendor dùng nội dung ticket để huấn luyện AI hoặc giữ mọi input vô hạn. **Data-sharing contract phải bao gồm cả hành vi sau khi vendor nhận dữ liệu.**

## 35. Mẫu data-sharing contract cho API và webhook

Mẫu YAML chỉ dùng đào tạo. Trường pending có nghĩa chưa được phê duyệt, **không được hiểu là có quyền truyền dữ liệu thật**.

~~~yaml
integration_id: "INT-EDTECH-EVENTS-DEMO"
owner:
  business: "Learning Product"
  data: "Learning Data Steward"
  privacy: "Privacy Office"
  security: "Platform Security"
  implementation: "Integration Engineering"
service_name: "SECURITY_DATA_PROTECTION_PRIVACY"
activity:
  activity_id: "ACT-COURSE-METRICS"
  purpose_id: "P-COURSE-METRICS"
  description: "Tính lượt hoàn thành khóa học theo nhóm"
  legal_review: "PENDING"
  subject_groups:
    - "learners"
  source_datasets:
    - "DS-COURSE-PROGRESS"
recipient:
  vendor_id: "VENDOR-DEMO-ANALYTICS"
  role_by_activity: "PENDING_REVIEW"
  destination_ref: "approved-webhook-destination"
  allowed_regions: "PENDING_REVIEW"
  subprocessor_register_ref: "PENDING_REVIEW"
  dpa_or_contract_ref: "PENDING_REVIEW"
data_contract:
  event_type: "course.completed"
  schema_version: "1.0"
  allowed_fields:
    - "event_id"
    - "event_type"
    - "schema_version"
    - "occurred_at"
    - "tenant_ref"
    - "course_ref"
    - "status"
    - "purpose_ref"
  denied_fields:
    - "name"
    - "email"
    - "birth_date"
    - "support_ticket_text"
    - "raw_ip_address"
  test_payload_ref: "synthetic-course-completed-v1"
security:
  separate_publisher_identity: true
  recipient_and_tenant_binding: true
  enforce_https_and_certificate_validation: true
  signing_scheme_ref: "approved-provider-specific-scheme"
  signing_secret_ref: "secrets-manager/webhook-demo"
  verify_signature_at_receiver: true
  require_schema_validation: true
  block_unapproved_redirect: true
  egress_policy_ref: "approved-webhook-egress"
  no_raw_pii_in_logs: true
  rate_and_payload_limits: true
processing:
  verify_current_scope_before_delivery: true
  consent_check_only_when_applicable: true
  durable_outbox: true
  idempotency_scope: "publisher-tenant-event-operation"
  retry_policy_ref: "PENDING"
  dlq_and_redrive_policy_ref: "PENDING"
  reconciliation_required: true
data_lifecycle:
  source_retention_ref: "PENDING"
  queue_and_dlq_retention_ref: "PENDING"
  vendor_retention_ref: "PENDING"
  data_subject_rights_ref: "PENDING"
  deletion_and_backup_ref: "PENDING"
  offboarding_ref: "PENDING"
governance:
  security_threat_model_ref: "PENDING"
  privacy_impact_review_ref: "PENDING"
  contract_approval_ref: "PENDING"
  negative_test_evidence_ref: "PENDING"
  risk_approver: "designated-authorized-owner"
  deployment_status: "NOT_APPROVED_FOR_LIVE_PERSONAL_DATA"
review_triggers:
  - "new_purpose"
  - "new_field_or_event"
  - "new_vendor_or_subprocessor"
  - "new_destination_or_region"
  - "new_credential_scope"
  - "incident_or_dsar_failure"
~~~

### Cách sử dụng mẫu

- Một vendor có thể có nhiều integration/activity với **purpose, data contract và role khác nhau**.
- Field allowlist là kiểm soát để mã code thực thi; không chỉ là tài liệu trong repository.
- Signing scheme cần phù hợp publisher/receiver cụ thể; không tự áp một chuẩn giả định.
- Thay đổi field, SDK, event hoặc subprocessor phải kích hoạt review và test.
- Khi một gate bắt buộc còn PENDING, không đưa payload người thật vào luồng đó.

## 36. Giả mã cổng outbound sharing và worker có kiểm soát

Đoạn TypeScript minh họa luồng **quyết định trước khi tạo event và kiểm tra lại trước khi phát**. Đây là pseudocode với các hàm phụ thuộc chưa được triển khai.

~~~typescript
type SharingIntent = {
  tenantRef: string;
  subjectRef: string;
  eventType: string;
  purposeId: string;
  recipientRef: string;
  datasetRef: string;
  fields: string[];
};

type Gate =
  | { kind: "ALLOW"; policyVersion: number }
  | { kind: "BLOCK"; reason: string }
  | { kind: "REVIEW"; reason: string };

async function authorizeSharing(
  caller: VerifiedWorkloadIdentity,
  intent: SharingIntent
): Promise<Gate> {
  if (!await trustedTenantSubjectBinding(caller, intent)) {
    return { kind: "BLOCK", reason: "INVALID_ACTOR_SCOPE" };
  }
  const contract = await loadActiveSharingContract(
    intent.purposeId, intent.recipientRef
  );
  if (!contract) {
    return { kind: "REVIEW", reason: "UNAPPROVED_CONTRACT" };
  }
  if (!contract.permits(intent.eventType, intent.datasetRef,
                        intent.fields)) {
    return { kind: "BLOCK", reason: "EVENT_OR_FIELDS_OUT_OF_SCOPE" };
  }
  const conditions = await checkCurrentProcessingConditions(
    intent, contract
  );
  if (conditions !== "SATISFIED") {
    return { kind: "BLOCK", reason: "CONDITIONS_NOT_MET" };
  }
  return { kind: "ALLOW", policyVersion: contract.version };
}

async function publishApprovedEvent(
  caller: VerifiedWorkloadIdentity,
  intent: SharingIntent
) {
  const decision = await authorizeSharing(caller, intent);
  auditDecisionMetadataOnly(caller, intent, decision);
  if (decision.kind !== "ALLOW") {
    return { status: "NOT_SENT" };
  }

  const minimalPayload = await buildAllowlistedPayload(intent);
  // Lưu outbox có kiểm soát cùng transaction nghiệp vụ khi phù hợp.
  return persistDurableOutbox(minimalPayload, {
    policyVersion: decision.policyVersion,
    recipientRef: intent.recipientRef,
    purposeId: intent.purposeId,
    tenantRef: intent.tenantRef
  });
}

async function deliverFromOutbox(event: ApprovedOutboxEvent) {
  // Kiểm tra lại vì policy, consent, subject hoặc recipient có thể đổi.
  const current = await recheckEventAuthorization(event);
  if (!current.allowed || event.expired) {
    await recordSafeBlockedOutcome(event.id, "STALE_OR_NOT_ALLOWED");
    return;
  }
  // Thực tế cần version binding/atomic claim để chống race và duplicate.
  await sendSignedWebhookUsingApprovedDestination(event);
  await recordDeliveryAttemptMetadata(event.id);
}
~~~

### Cần hoàn thiện trước production

- Bảo vệ identity/caller, trusted tenant/subject, permission và condition policy.
- Xử lý outbox transaction, race giữa policy check và side effect, optimistic concurrency.
- Xác thực recipient/certificate/IP tại thời điểm kết nối; chống SSRF và redirect.
- Ký theo scheme provider có khả năng rotate/revoke, không hardcode secret.
- Idempotency bền vững cả phía phát và nhận; backoff, retry, DLQ an toàn.
- Xử lý lỗi không để event bí mật vào log, không retry trái điều kiện.
- Bằng chứng per-system/vendor, quyền, retention và offboarding.
- Bộ test âm tính tại điểm **gửi request thật**, không chỉ test hàm kiểm tra.

**Quan trọng:** Không nên phát event mang PII nếu không thể xác minh điều kiện hiện hành. Nhưng một hệ thống có thể cần đường degraded mode cho chức năng độc lập đã được đánh giá; không tự dùng logic của marketing để chặn mọi dịch vụ thiết yếu hoặc quyền của chủ thể.

## 37. Ma trận kiểm thử API/webhook theo rủi ro

Một tích hợp chỉ được coi là sẵn sàng về mặt kiểm soát kỹ thuật khi có bằng chứng cho **đường được phép, đường bị cấm và tình huống lỗi**. Dưới đây là bộ kiểm thử tham khảo; lựa chọn theo kiến trúc và rủi ro chứ không cố chạy tất cả trên dữ liệu thật.

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| SH-01 | API caller hợp lệ, đúng tenant/resource/operation | Trả đúng trường đã duyệt |
| SH-02 | Token không hợp lệ hoặc hết hạn | Không trả dữ liệu |
| SH-03 | Token đúng chữ ký nhưng audience sai | Từ chối |
| SH-04 | Client tự sửa tenantId | Không đọc/chia sẻ dữ liệu tenant khác |
| SH-05 | User A yêu cầu dữ liệu User B | Từ chối theo quan hệ thực |
| SH-06 | Request yêu cầu field chưa có trong allowlist | Không xuất trường dư |
| SH-07 | Service có READ nhưng gọi EXPORT | Không có quyền |
| SH-08 | Purpose ID tự khai chưa được duyệt | Chặn/review |
| SH-09 | Recipient chưa được register | Không phát API/webhook |
| SH-10 | Endpoint mới ngoài allowlist | Không nhận dữ liệu |
| SH-11 | SDK mới thêm email/IP vào event | Test field schema phát hiện và chặn |
| SH-12 | Event không đủ điều kiện tại lúc tạo | Không vào luồng xuất |
| SH-13 | Điều kiện thay đổi khi event đang chờ | Recheck trước side effect |
| SH-14 | Consent UNKNOWN với hoạt động dựa consent | Không tự coi GRANTED |
| SH-15 | Withdrawal đến trước GRANTED cũ | Không mở lại xử lý sai |
| SH-16 | Token staging gọi vendor production | Chặn hoặc không có quyền |
| SH-17 | Webhook thiếu chữ ký | Receiver từ chối |
| SH-18 | Chữ ký sai một byte | Receiver từ chối |
| SH-19 | Chữ ký dùng key đã revoke | Receiver từ chối |
| SH-20 | Raw JSON đổi whitespace sau khi ký | Xác minh raw bytes thất bại theo scheme tương ứng |
| SH-21 | Timestamp không hợp lệ hoặc ngoài freshness window có xác thực | Không chấp nhận theo protocol |
| SH-22 | Event ID bị replay có chữ ký hợp lệ | Không thực thi lại side effect |
| SH-23 | Delivery hợp lệ đến hai lần | Durable dedup, chỉ xử lý đúng một lần theo operation |
| SH-24 | Hai worker xử lý cùng event đồng thời | Không tạo hai side effects ngoài ý định |
| SH-25 | Webhook đến sai thứ tự | Không ghi đè state mới trái quy tắc |
| SH-26 | Payload có schema/version không hỗ trợ | Không xử lý mù quáng |
| SH-27 | Payload vượt giới hạn kích thước | Từ chối an toàn, không lưu full payload ở error log |
| SH-28 | Sender gửi GET thay POST | Endpoint áp dụng method contract, không tạo side effect |
| SH-29 | Header chứa token/signature bị log | Secret scanning/canary test phát hiện, được khắc phục |
| SH-30 | Callback URL trỏ loopback/private IP | Publisher chặn ở đăng ký/gửi |
| SH-31 | DNS hostname đổi thành địa chỉ nội bộ | Kiểm tra tại connect ngăn SSRF |
| SH-32 | HTTPS callback redirect sang endpoint khác | Không phát dữ liệu tới đích chưa duyệt |
| SH-33 | Webhook receiver trả 429 | Retry bounded/backoff phù hợp |
| SH-34 | Receiver xử lý rồi timeout trước ACK | Retry không nhân đôi tác động |
| SH-35 | DLQ redrive khi policy/subject đổi | Không gửi dữ liệu đã mất điều kiện |
| SH-36 | DLQ chứa payload nhạy cảm | Quyền, TTL, logging và cleanup được bảo vệ |
| SH-37 | Vendor trả 202 cho lệnh xóa | Không tự gắn VERIFIED |
| SH-38 | Subprocessor báo xử lý một phần | Case PARTIAL, owner và escalation |
| SH-39 | Truy cập DSAR gồm dữ liệu hai chủ thể | Lọc/phê duyệt theo quyền tương ứng |
| SH-40 | Restore snapshot chứa event cũ | Không tái sinh xử lý sai sau xóa/hạn chế |
| SH-41 | Signing key rotation bình thường | Có giai đoạn chuyển tiếp được kiểm soát |
| SH-42 | Signing key bị lộ | Revoke và ngừng chấp nhận key theo incident plan |
| SH-43 | Network mất giữa request và ACK | Không suy ra kết quả; reconciliation/idempotency |
| SH-44 | Tài khoản vendor bị offboard | Token/route/subscription bị vô hiệu; dữ liệu cũ theo plan |
| SH-45 | Một mã sự kiện trùng giữa hai publisher | Namespace/dedup scope không làm mất event hợp lệ |
| SH-46 | Schema thêm free-text hoặc attachment | Trigger privacy/security review và test |
| SH-47 | Bên nhận đổi vùng xử lý hoặc subprocessor | Thay đổi có approval phù hợp trước luồng mới |
| SH-48 | Nhiều event gửi nhanh gây quá tải | Backpressure, giới hạn và alert, không mất dữ liệu âm thầm |

### Kiểm thử có chiều sâu

Một negative test chỉ kiểm tra HTTP status ở client chưa đủ. Khi cần chứng minh “không chia sẻ”, phải quan sát **gateway/egress, queue, producer, receiver hoặc vendor** trong phạm vi có thể xác minh. Ví dụ: API trả 403 nhưng SDK phía browser đã trực tiếp gửi dữ liệu cho vendor từ trước thì kiểm soát quyền riêng tư vẫn thất bại.

### Ghi kết quả theo bằng chứng

| Thuộc tính test | Nội dung |
| --- | --- |
| test_id | Mã test, version và thời điểm |
| integration_scope | API/webhook, event, tenant, environment |
| precondition | Policy, role, dữ liệu synthetic, trạng thái |
| action | Request/event và lỗi được mô phỏng |
| expected | Kết quả trong nguồn, queue, network, receiver |
| observed | Kết quả thực và phạm vi quan sát |
| evidence_ref | Log metadata, trace và test artifact được bảo vệ |
| issue_owner | Người xử lý gap |
| status | PASS, FAIL, PARTIAL hoặc UNVERIFIED |

Không dùng dữ liệu thật hoặc khóa thật trong bài thử trái phạm vi. Với test SSRF, xác minh bằng đích test được kiểm soát và cơ chế an toàn; tránh cố truy cập metadata service hay hệ thống production ngoài phạm vi kiểm thử được phép.

## 38. Runbook vận hành và chỉ số giám sát

### 38.1. Kiểm tra thường xuyên

| Hoạt động | Câu hỏi cần xác nhận |
| --- | --- |
| Data flow review | Có endpoint/field/recipient mới không? |
| Authz & scope review | Có service account hoặc token quá quyền không? |
| Webhook signature errors | Có giả mạo, sai key, SDK thay scheme không? |
| Queue/DLQ review | Event cũ, retry vô hạn, PII tồn đọng không? |
| Delivery success | Có nhầm ACK với executed không? |
| Purpose/choice drift | Dữ liệu tiếp tục gửi sau thay đổi trạng thái không? |
| Vendor/subprocessor | Có thay đổi vai trò, đích hoặc nơi lưu không? |
| DSAR/retention | Case cần hành động downstream có bị kẹt không? |
| Secrets | Credential cũ, shared key, expiry và rotation ra sao? |
| Incident | Có gap/vi phạm SLA và root cause chưa khắc phục không? |

### 38.2. KPI/KRI gợi ý

| Chỉ số | Diễn giải | Cảnh báo khi dùng |
| --- | --- | --- |
| % integration có data-sharing contract | Mức độ quản trị phạm vi | Contract có thể lỗi thời so với payload |
| % event có field/schema allowlist | Kiểm soát dữ liệu ra ngoài | Cần test dữ liệu thật qua luồng |
| Số recipient ngoài register | Phát hiện điểm mù | Phải điều tra chính xác vai trò |
| Tỷ lệ signed delivery hợp lệ | Bảo vệ nguồn inbound | Không chứng minh payload hợp lệ về mục đích |
| Duplicate side-effect rate | Idempotency và retry | Đếm cả trường hợp quan sát được |
| DLQ age và số event quá hạn | Dữ liệu tồn đọng ngoài mục đích | Không tối ưu bằng cách xóa mù quáng sự kiện quyền |
| % DSAR vendor outcome VERIFIED | Khả năng xử lý quyền | Không coi ACK là VERIFIED |
| Time to detect data egress anomaly | Năng lực phát hiện chia sẻ sai | Không đánh đồng thiếu alert với không có rủi ro |
| % schema change có review/test | Quản trị drift | Review hình thức không bảo đảm hiệu quả |
| Số key thiếu owner/rotation | Credential hygiene | Cần đánh giá phạm vi quyền và tác động |
| % event stop sau withdrawal theo scope | Khả năng thực thi lựa chọn | Cần kiểm tra cả queue và vendor |

### 38.3. Kịch bản runbook khi delivery trễ

1. Xác định event type, purpose, receiver và ưu tiên.
2. Kiểm tra trạng thái policy hiện hành và phạm vi dữ liệu trong backlog.
3. Phân biệt lỗi network, auth, schema, vendor outage, quota hay processing.
4. Không bật fail-open hoặc gửi raw payload sang email/chat để debug.
5. Retry giới hạn theo contract; khi quá ngưỡng, đưa vào DLQ có owner.
6. Nếu liên quan quyền chủ thể, báo Privacy Operations để theo dõi deadline và phương án khác.
7. Khi dịch vụ phục hồi, chỉ replay event còn được phép và đúng version.
8. Đối chiếu kết quả và ghi residual risk, không chỉ đổi trạng thái thành DELIVERED.

### 38.4. Kịch bản mất signing secret

Tạm dừng/giới hạn các luồng có nguy cơ, thu hồi secret bị nghi lộ, cấp key mới qua kênh an toàn, đánh giá các event trong khoảng bị ảnh hưởng, đối chiếu tác động và thông báo cho người có thẩm quyền. Không dùng thời hạn rotation thường kỳ để trì hoãn sự cố đang diễn ra.

## 39. Bài tập thực hành

### Bài tập A — Webhook thống kê học viên

Nền tảng học muốn dùng webhook course.completed để tính số lượt hoàn thành theo nhóm bài. Payload dự kiến chứa name, email, birth_date, course history và device ID.

**Yêu cầu:**

1. Viết data-sharing contract cho activity này với field allowlist.
2. Đề xuất phương án aggregate hoặc reference giảm dữ liệu.
3. Chỉ ra nơi cần purpose, recipient và authorization gates.
4. Thiết kế test khi trạng thái xử lý chưa rõ và khi schema thêm trường mới.
5. Nêu retention và bên nhận downstream cần đánh giá.

**Gợi ý:** Đừng coi việc webhook có thể gửi được mọi trường là lý do phải gửi. Hãy bắt đầu từ output kinh doanh thật sự cần.

### Bài tập B — Receiver nhận webhook có chữ ký sai

Một bên thanh toán gửi event tới endpoint. Receiver hiện parse JSON trước, serialize lại rồi tính HMAC, trong khi vendor ký raw body. Một developer định bỏ verify để “webhook đỡ lỗi”.

**Yêu cầu:** Mô tả vì sao signature mismatch xảy ra; viết thứ tự middleware an toàn, secret rotation, test bad signature, replay và duplicate. Giải thích vì sao IP allowlist hoặc URL khó đoán không tự thay verification.

**Gợi ý:** Dùng raw bytes và scheme theo vendor, so chữ ký đúng cách, sau đó mới xử lý nghiệp vụ. Không giải quyết lỗi bằng cách tắt kiểm soát nguồn.

### Bài tập C — Callback URL được người dùng đăng ký

Ứng dụng cho doanh nghiệp đăng ký URL nhận webhook. Một tenant nhập hostname công khai ban đầu nhưng khi delivery thì DNS trỏ về địa chỉ nội bộ. Publisher tự follow redirect.

**Yêu cầu:** Vẽ ranh giới mạng, giải thích SSRF, đề xuất kiểm tra cả lúc đăng ký và lúc connect, chính sách redirect/egress, negative tests có kiểm soát và audit destination.

**Gợi ý:** Chỉ kiểm tra string URL hoặc DNS một lần không đủ; cần xác định IP đích tại connect và hạn chế route thực tế.

### Bài tập D — Rút lựa chọn sau khi đã enqueue

09:00 event quảng cáo của user demo được tạo khi điều kiện phù hợp. 10:00 người đó WITHDRAWN. 23:00 worker dùng bản consent cache cũ, chuẩn bị đẩy sang vendor.

**Yêu cầu:** Thiết kế policy version/recheck, TTL, xử lý message stale, cách ngăn duplicate và cách phân biệt việc ngừng quảng cáo với hoạt động học tập độc lập.

**Gợi ý:** Một token service hợp lệ không có nghĩa activity vẫn đủ điều kiện; tránh replay backlog trái scope.

### Bài tập E — Xóa dữ liệu ở ba bên

Tổ chức đã gửi hồ sơ cho processor A, A dùng subprocessor B, còn warehouse nội bộ có dữ liệu dẫn xuất. Người dùng yêu cầu xóa phần hồ sơ được xem xét hợp lệ. API A trả HTTP 202 cho instruction.

**Yêu cầu:** Lập ma trận dữ liệu–bên nhận, phân vai, quy trình xác minh, trạng thái SENT/ACK/EXECUTED/VERIFIED và cách xử lý backup. Nêu phần ngoại lệ/retention cần Privacy/Legal quyết định.

**Gợi ý:** HTTP 202 không đủ để đóng case. Không gửi dữ liệu người khác hoặc xóa mọi chứng từ mà chưa xem điều kiện.

### Bài tập F — API xuất hồ sơ nhầm tenant

SaaS cho phép giáo viên xem tiến độ học viên. Endpoint nhận tenantId từ client, nhưng service account có quyền đọc toàn bộ database. Hai tenant dùng cùng studentId.

**Yêu cầu:** Thiết kế trusted actor–tenant binding, row/field policy, six negative tests, audit và cách điều tra các lần export trước khi sửa lỗi.

**Gợi ý:** Cùng một ID không chứng minh dữ liệu thuộc tenant đúng. Test bằng hai tenant và học viên giả.

### Bài tập G — Vendor AI mở thêm mục đích

Một API tóm tắt ticket sau bản cập nhật bắt đầu lưu nội dung để training. Vendor thông báo sẽ chuyển dữ liệu tới một subprocessor ở vùng mới.

**Yêu cầu:** Viết change request: purpose, role, dữ liệu, chủ thể, nơi lưu, retention, hợp đồng, quyền, PIA/DPIA nếu cần và test. Đề xuất phương án tránh gửi raw ticket cho đến khi đánh giá đạt.

**Gợi ý:** Không mặc định điều khoản cũ và SSL đã đủ cho mục đích training mới.

### Bài tập H — Lỗi retry/timeout khi gửi thông báo

Publisher gửi một webhook đã có chữ ký, receiver thực hiện cập nhật thành công nhưng bị timeout trước khi trả ACK. Publisher gửi lại; hai worker xử lý cùng event song song.

**Yêu cầu:** Thiết kế durable inbox, transaction/unique key, trạng thái xử lý, idempotent side effect, retry bounded và DLQ; giải thích khi nào ACK phải được gửi.

**Gợi ý:** Check event ID trong RAM không đủ; cần durable record và xử lý race ở backend.

### Thang đánh giá

Chấm mỗi tiêu chí **0 = thiếu; 1 = có ý nhưng không có test/owner; 2 = có phạm vi, điều kiện, owner và bằng chứng**:

| Tiêu chí | Đạt mức 2 khi |
| --- | --- |
| Mục đích và bên nhận | Định nghĩa activity, role, scope, recipient/subprocessor |
| Data minimization | Có field/subject/tenant allowlist và phương án ít dữ liệu hơn |
| API/webhook security | Có identity, authz, signature, SSRF/replay controls phù hợp |
| Vận hành bất đồng bộ | Có retry, idempotency, ordering, queue/DLQ và reconciliation |
| Quyền và vòng đời | Có consent/conditions, DSAR, retention, deletion và offboarding |
| Testing và trách nhiệm | Negative tests tại điểm side effect, audit, escalation |

Mục tiêu tự học gợi ý **10/12 điểm**, không phải chứng nhận tuân thủ hoặc phê duyệt phát hành.

## 40. Checklist trước khi mở API hoặc webhook chứa dữ liệu cá nhân

### Nhu cầu và quản trị

- [ ] Có mục đích hoạt động và đầu ra cụ thể, được Data Owner/Product xác nhận.
- [ ] Quyền và điều kiện xử lý được đánh giá bởi người có thẩm quyền.
- [ ] Có bên nhận, vai trò theo hoạt động, subprocessor và nơi xử lý/truy cập được kiểm tra.
- [ ] Data-sharing contract liệt kê event/operation, field allowlist và scope.
- [ ] Những trường không cần, dữ liệu tự do và dữ liệu nhiều chủ thể được loại khỏi payload nếu không có căn cứ.
- [ ] Có DPA/thỏa thuận hoặc cơ chế tương ứng khi cần; trách nhiệm quyền, incident, retention rõ.
- [ ] Luồng dữ liệu xuyên biên giới đã được xem xét khi liên quan.

### Authentication, authorization và chia sẻ

- [ ] API caller/workload identity được xác minh, không dùng shared admin token.
- [ ] Token có issuer, audience, expiry, scope và environment binding phù hợp.
- [ ] Authorization kiểm tra tại server theo tenant, subject, resource, field và operation.
- [ ] Quyền READ không tự đồng nghĩa quyền EXPORT/SHARE.
- [ ] Purpose và conditions được kiểm tra ở nơi side effect xảy ra.
- [ ] Endpoint, tenant và recipient thuộc allowlist, có egress control.
- [ ] HTTPS/TLS certificate validation, key/secrets lifecycle và rotation đã được review.

### Webhook outbound

- [ ] Subscription có owner, event types, purpose, recipient, endpoint và TTL.
- [ ] Payload được tối thiểu hóa trước khi đi vào outbox/queue.
- [ ] URL đăng ký và IP lúc connect có kiểm soát SSRF/DNS rebinding.
- [ ] Redirect sang đích khác không được cho qua ngoài phạm vi phê duyệt.
- [ ] Event được ký/xác thực theo scheme của bên nhận đã thỏa thuận.
- [ ] Retry giới hạn, có backoff, xử lý status và DLQ phù hợp.
- [ ] Điều kiện xử lý được recheck trước khi phát event trễ nếu cần.

### Webhook inbound

- [ ] Không tin callback chỉ vì biết URL; verify raw body/signature hoặc cơ chế tương đương được phê duyệt.
- [ ] Kiểm tra freshness/replay khi protocol cung cấp yếu tố được xác thực.
- [ ] Signature verify dùng secret/key đúng subscription và constant-time comparison.
- [ ] Giới hạn method/content type, payload size, rate; schema validation trước xử lý.
- [ ] Xác minh tenant, resource, activity và business state; không cập nhật theo claim tự khai.
- [ ] Dedup/idempotency bền vững, bảo vệ race và event out-of-order.
- [ ] Chỉ ACK đúng khi đã nhận bền vững hoặc theo contract, không đánh đồng ACK với nghiệp vụ.

### Privacy và vòng đời

- [ ] Dữ liệu trong log, DLQ, cache, warehouse, vendor, backup có owner và retention phù hợp.
- [ ] Consent/choice đổi được phản ánh ở producer, queue, worker và bên nhận khi áp dụng.
- [ ] Có kênh hỗ trợ quyền chủ thể, trạng thái per-system và xử lý ngoại lệ.
- [ ] Data deletion/retention không bị event cũ hoặc restore làm vô hiệu hóa.
- [ ] Khi vendor offboard, token/subscription bị thu hồi, dữ liệu trả/xóa và kết quả được kiểm tra.
- [ ] Thay đổi field/endpoint/vendor/schema/region/AI purpose kích hoạt review.

### Chứng cứ và sẵn sàng vận hành

- [ ] Có test sai tenant, sai quyền, sai field, sai recipient và policy outage.
- [ ] Có test chữ ký giả, key revoke, replay, duplicate, out-of-order và timeout.
- [ ] Có test SSRF/redirect theo môi trường kiểm thử an toàn.
- [ ] Có log metadata, alert và runbook xử lý sự cố; không lưu token/raw PII tùy tiện.
- [ ] Kết quả SENT/ACK/EXECUTED/VERIFIED được phân biệt rõ.
- [ ] Có owner và quy trình xử lý FAIL/PARTIAL/UNVERIFIED, không tự gắn PASS.

### Chuỗi truy vết bắt buộc

Một reviewer độc lập phải lần theo được:

**Business need → Purpose/conditions → Subject/dataset/fields → Caller authorization → Recipient/subprocessor → API/webhook contract → Signature/transport → Delivery/retry → Processing outcome → Retention/DSAR → Evidence/owner**.

Nếu thiếu một mắt xích, ghi **chưa xác minh** và chủ sở hữu khắc phục; không tự kết luận hợp lệ chỉ vì HTTP request thành công.

## 41. Câu hỏi tự kiểm tra

1. API và webhook khác nhau ở đâu về người khởi tạo và thời điểm?
2. Vì sao một response HTTP 200 chưa chứng minh chia sẻ dữ liệu đúng mục đích?
3. Khi nào một reference hoặc event ID vẫn có thể là dữ liệu cá nhân?
4. Vì sao không được tin tenantId và purposeId do client tự khai?
5. Authentication, authorization và processing conditions khác nhau ra sao?
6. Một service có quyền đọc nội bộ có mặc nhiên được xuất dữ liệu sang vendor không?
7. Field allowlist và schema version hỗ trợ data minimization thế nào?
8. Những nhóm người nào có thể xuất hiện trong một payload đơn hàng?
9. Khi publisher cho đăng ký callback URL, SSRF có thể xảy ra như thế nào?
10. Vì sao cần kiểm tra địa chỉ IP tại thời điểm kết nối, không chỉ lúc lưu URL?
11. Vì sao HTTPS không thay thế chữ ký webhook?
12. Vì sao chữ ký hợp lệ không chứng minh hoạt động xử lý hợp pháp?
13. Raw body quan trọng gì trong xác minh chữ ký của một số provider?
14. Timestamp/event ID cần được xác thực như thế nào để có ý nghĩa chống replay?
15. Replay tấn công khác retry hợp lệ ra sao?
16. Idempotency cần bền vững và chống race vì sao?
17. Một event tới sai thứ tự có thể gây hậu quả gì sau withdrawal?
18. Vì sao cần recheck điều kiện trước khi worker gửi sự kiện đã chờ lâu?
19. DLQ có thể tạo rủi ro quyền riêng tư nào?
20. Khi vendor trả 202 cho lệnh xóa, hệ thống nên ghi trạng thái gì?
21. Dữ liệu sau khi gửi qua webhook có thể tồn tại ở những nơi nào?
22. Khi có hai chủ thể trong một hồ sơ, DSAR export cần lưu ý gì?
23. Việc vendor thêm subprocessor ảnh hưởng điều kiện quản trị ra sao?
24. Tại sao token staging không được dùng cho production vendor?
25. Một webhook được ký có đủ chống SSRF khi publisher gửi outbound không?
26. Vì sao một thay đổi SDK minor có thể cần đánh giá lại quyền riêng tư?
27. Những dữ kiện nào cần khi điều tra rò qua API/webhook?
28. Ai quyết định điều kiện xử lý, ai triển khai authz và ai kiểm chứng kết quả?
29. Một KPI delivery success 100% có thể bỏ sót rủi ro gì?
30. Khi nào cần dừng luồng chia sẻ hoặc chuyển Privacy/Legal để đánh giá?

**Gợi ý trả lời:** API/webhook là phương tiện kỹ thuật; phải có purpose, subject, data, scope, recipient, conditions và ownership rõ. Bảo mật cần cả TLS, identity, field/tenant authz, xác minh nguồn và kiểm soát gửi ra. Hệ thống phân tán yêu cầu idempotency, replay protection theo protocol, ordering và recheck khi điều kiện đổi. DSAR, retention và incident cần biết cả downstream/vendor/subprocessor, đối chiếu outcome thay vì chỉ tin ACK. Không dùng một chứng nhận bảo mật hoặc HTTP 200 làm kết luận tuân thủ pháp lý.

## 42. Tài liệu tham khảo

1. **OWASP Webhook Security Cheat Sheet** — hướng dẫn kiểm soát hai chiều publisher/subscriber, chữ ký, replay, duplicate, SSRF, secrets, rate limits và logging: [OWASP Webhook Security](https://cheatsheetseries.owasp.org/cheatsheets/Webhook_Security_Cheat_Sheet.html).
2. **OWASP API Security Project** — các nhóm rủi ro như object-level authorization, function-level authorization, data exposure và quản trị API: [OWASP API Security](https://owasp.org/www-project-api-security/).
3. **OWASP Cheat Sheet Series** — thực hành REST, OAuth, authentication, logging, SSRF và secrets management: [OWASP Cheat Sheet Series](https://cheatsheetseries.owasp.org/).
4. **IETF RFC 9421 — HTTP Message Signatures** — cơ chế ký và xác minh những thành phần của HTTP message, hữu ích khi cần message authenticity/integrity: [RFC 9421](https://www.rfc-editor.org/rfc/rfc9421).
5. **IETF RFC 6749, RFC 6750** — OAuth 2.0 Authorization Framework và Bearer Token Usage; khi triển khai cần kiểm tra profile, tiêu chuẩn và hướng dẫn bảo mật hiện hành: [RFC 6749](https://www.rfc-editor.org/rfc/rfc6749), [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750).
6. **CloudEvents** — tham khảo mô hình metadata sự kiện cho hệ thống hướng sự kiện; không tự giải quyết quyền riêng tư hoặc xác thực: [CloudEvents](https://cloudevents.io/).
7. **NIST Privacy Framework** — định hướng quản lý rủi ro quyền riêng tư cho hoạt động xử lý/chia sẻ: [NIST Privacy Framework](https://www.nist.gov/privacy-framework).
8. **EU GDPR, Regulation (EU) 2016/679** — các nguyên tắc xử lý, trách nhiệm của các bên, bảo vệ dữ liệu theo thiết kế, quyền chủ thể và chuyển dữ liệu khi áp dụng: [EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).
9. **Pháp luật Việt Nam về bảo vệ dữ liệu cá nhân** — cần kiểm tra bản có hiệu lực và văn bản hướng dẫn, quy định chuyên ngành liên quan tới vai trò, mục đích, điều kiện, chia sẻ, xử lý xuyên biên giới và quyền: [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/), [Công báo Chính phủ](https://congbao.chinhphu.vn/).

**Cách dùng nguồn:** Protocol và tài liệu security hỗ trợ thiết kế/kiểm chứng; luật và hướng dẫn chính thức xác định nghĩa vụ trong từng bối cảnh. Khi có nhiều bên nhận hoặc chế độ pháp lý, không bê nguyên một mẫu DPA, một công thức HMAC hoặc một khung retention để tự kết luận đủ điều kiện chia sẻ.

## 43. Tổng kết: chia sẻ dữ liệu phải kiểm chứng được

**API và webhook không phải lối tắt để tự do dùng lại dữ liệu cá nhân.** Mỗi luồng cần có hoạt động và mục đích được xác định, bên nhận đúng, dữ liệu tối thiểu, quyền người gọi và quyền xử lý được kiểm tra, cơ chế bảo vệ kênh và sự kiện, cách ứng xử với lỗi/duplicate/replay cùng trách nhiệm đối với dữ liệu sau khi đã chia sẻ.

Trong công việc tiếp theo, chọn **một API outbound và một webhook inbound/outbound** đang có hoặc giả lập, vẽ đầy đủ data flow và trust boundary, lập field/recipient contract, viết **ít nhất tám negative tests**, thử một trường hợp **event đến trùng/sai thứ tự**, mô phỏng **withdrawal hoặc yêu cầu xóa**, rồi đối chiếu trạng thái **SENT → ACKNOWLEDGED → EXECUTED → VERIFIED** tại những nơi phù hợp.

Nếu có thể chứng minh dữ liệu **không bị gửi đến người nhận sai hoặc quá phạm vi**, event giả không kích hoạt tác vụ, retry không lặp side effect, sự thay đổi quyền được áp dụng ở worker/vendor và mọi điểm chưa xác minh đều có owner, bạn đã đưa *Privacy by Design* thành **một năng lực chia sẻ dữ liệu qua API và webhook có trách nhiệm, an toàn và giải trình được**.
