# Hợp đồng và hướng dẫn xử lý

> **Chương:** Bên xử lý và bên thứ ba  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — tìm hiểu bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và quyền của chủ thể dữ liệu đến Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động.  
> **Trọng tâm:** Xác định đúng vai trò của bên nhận dữ liệu, thiết kế **hợp đồng xử lý dữ liệu** (*data processing agreement — DPA*) và **chỉ dẫn xử lý được ghi nhận** (*documented processing instructions*), thực thi giới hạn mục đích xuyên các service/vendor, đánh giá nhà xử lý phụ, xử lý sự cố/quyền dữ liệu, đối soát bằng chứng và kết thúc vòng đời dữ liệu khi thay đổi hoặc chấm dứt dịch vụ.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **bên quyết định mục đích/phương tiện xử lý**, **bên xử lý thay mặt**, **các bên đồng quyết định** và **bên thứ ba độc lập** theo từng hoạt động, không gán vai trò chỉ theo tên hợp đồng.
2. Giải thích tại sao một hợp đồng bảo mật chung hoặc checkbox “DPA signed” chưa đủ để cho phép trao dữ liệu cho một dịch vụ mới.
3. Xây dựng bản đồ **hoạt động xử lý → pháp nhân → mục đích → dữ liệu → bên nhận → nhà xử lý phụ → vị trí xử lý → retention và quyền**.
4. Nhận diện những thành phần trọng yếu của hợp đồng xử lý, ví dụ cơ chế theo **Điều 28 GDPR khi áp dụng**, phân biệt với yêu cầu của pháp luật Việt Nam và các khu vực khác.
5. Viết một **chỉ dẫn xử lý** cụ thể, có nguồn phát hành hợp lệ, phiên bản, phạm vi, thao tác, dữ liệu, bên nhận, thời gian và điều kiện thực thi.
6. Thiết kế quy trình **tạo, phê duyệt, gửi, xác nhận, thay đổi, đình chỉ, thu hồi và lưu chứng cứ chỉ dẫn**, kể cả qua API/event và khi thông tin còn chưa rõ hoặc có xung đột với luật.
7. Quản lý nhà xử lý phụ (*subprocessor*), thay đổi vendor, bên nhận quốc tế, giới hạn sử dụng lại dữ liệu và các nghĩa vụ theo hợp đồng/thỏa thuận khác.
8. Thực thi quyền của chủ thể dữ liệu, dừng xử lý, deletion/return, retention, sự cố và kiểm toán xuyên ranh giới tổ chức.
9. Phân biệt **đã gửi chỉ dẫn**, **đã nhận**, **đã chấp nhận**, **đã thực hiện** và **đã xác minh**, không đóng hồ sơ chỉ từ một phản hồi API.
10. Thực hành thiết kế DPA/instruction register, ma trận RACI, kiểm thử kỹ thuật và tình huống xử lý dữ liệu học viên tại dịch vụ SaaS.

## 1. Tình huống mở đầu: “Vendor có hợp đồng rồi mà”

Nền tảng học tập **LearningHub** thuê nhà cung cấp `InsightCloud` để phân tích tỷ lệ hoàn thành khóa học. Product tích hợp SDK, gửi mã học viên, sự kiện xem bài và tiến độ. Hợp đồng mua dịch vụ đã ký, phần phụ lục ghi “nhà cung cấp cam kết bảo mật”.

Ba tháng sau, khách hàng tổ chức phát hiện `InsightCloud` còn dùng một số sự kiện để cải thiện sản phẩm của chính họ và chia sẻ dữ liệu với nhà thầu phụ ở vùng xử lý khác. Khi LearningHub gửi yêu cầu xóa một học viên, API vendor trả `202 Accepted`; nhóm vận hành lập tức đánh dấu “đã xóa”.

Cần phân tích ít nhất sáu câu hỏi:

- LearningHub và `InsightCloud` có thực sự ở quan hệ **bên quyết định – bên xử lý thay mặt** cho hoạt động này không, hay vendor đang tự quyết định mục đích?
- Có **hướng dẫn xử lý hợp lệ, rõ phạm vi** cho việc thu, phân tích, giữ và xóa dữ liệu không?
- Hợp đồng nêu rõ **mục đích, loại dữ liệu, bên nhận, thời hạn, biện pháp bảo vệ, nhà xử lý phụ và hỗ trợ quyền** chưa?
- Việc đưa dữ liệu tới nhà thầu phụ/vùng mới đã được đánh giá và đáp ứng điều kiện nào?
- Có cơ chế **ngăn vendor dùng dữ liệu cho sản phẩm riêng** ngoài mục đích được phép không?
- `202 Accepted` là đã nhận yêu cầu hay chứng minh dữ liệu, bản sao và dữ liệu dẫn xuất đã được xử lý?

> **Thông điệp chính:** Hợp đồng là phần quan trọng của quản trị, nhưng **chữ ký không thay việc phân loại vai trò, xác định điều kiện xử lý, kiểm soát dữ liệu thực sự gửi đi và xác minh chỉ dẫn đã được thực thi**.

## 2. Bên xử lý và bên thứ ba không phải cùng một khái niệm

Trong phạm vi **GDPR**, *controller* quyết định mục đích và phương tiện thiết yếu của hoạt động xử lý; *processor* thực hiện xử lý **thay mặt** controller. Khi hai hoặc nhiều bên thực sự cùng quyết định mục đích và phương tiện, có thể xuất hiện *joint controllers*. Không phải bên thứ ba nào nhận dữ liệu cũng là processor.

| Mô hình | Ai quyết định mục đích? | Hệ quả quản trị minh họa |
| --- | --- | --- |
| **Controller → Processor** | Controller quyết định, processor xử lý theo chỉ dẫn hợp lệ trong phạm vi | Cần hợp đồng/điều khoản xử lý phù hợp, chỉ dẫn và kiểm soát việc thực hiện. |
| **Controller → Controller độc lập** | Mỗi bên quyết định mục đích xử lý riêng trong phạm vi của mình | Phải đánh giá việc tiết lộ/chia sẻ, điều kiện của mỗi bên và thỏa thuận phù hợp; không tự gọi là processor. |
| **Joint controllers** | Các bên cùng quyết định hoạt động xử lý liên quan | Trong GDPR, Điều 26 yêu cầu sắp xếp trách nhiệm tương ứng minh bạch. |
| **Processor → Subprocessor** | Processor giao một phần công việc xử lý thay mặt theo điều kiện cho phép | Cần cơ chế ủy quyền, nghĩa vụ truyền xuống và trách nhiệm tương ứng. |
| **Vendor không nhận dữ liệu cá nhân** | Chỉ cung cấp phần mềm/công cụ không truy cập dữ liệu cá nhân ở hoạt động xét đến | Có thể vẫn cần đánh giá hợp đồng, an ninh và telemetry thực tế; không mặc định có DPA vì gọi là vendor. |
| **Nhân viên thuộc tổ chức** | Thường làm dưới quyền tổ chức và chỉ dẫn nội bộ | Vai trò nhân viên không tự động biến họ thành pháp nhân processor độc lập. |

### 2.1. Vai trò xác định theo hoạt động, không theo công ty một lần cho tất cả

Một dịch vụ SaaS có thể vừa:

- Xử lý **dữ liệu tiến độ của học viên do trường học kiểm soát** theo chỉ dẫn hợp lệ từ khách hàng tổ chức.
- Tự quyết định mục đích của một số **hoạt động quản lý tài khoản hoặc an ninh dịch vụ** trong bối cảnh và luật áp dụng.
- Dùng dịch vụ cloud để lưu dữ liệu trong phạm vi dịch vụ đã thống nhất.

Do đó, không thể ký một phụ lục “chúng tôi luôn là processor” rồi mặc định mọi hoạt động tương lai cùng vai trò.

### 2.2. Không chỉ nhìn ai sở hữu máy chủ

Đặt dữ liệu trên hạ tầng vendor **không tự khiến vendor là controller**, cũng không có nghĩa vendor chỉ là processor. Cần xem ai thực tế quyết định **tại sao** xử lý, **dữ liệu nào**, **phạm vi người bị ảnh hưởng**, **sử dụng cho ai** và những lựa chọn thiết yếu khác; processor có thể được quyết định một số cách triển khai kỹ thuật không thiết yếu trong phạm vi chỉ dẫn/hợp đồng.

### 2.3. Vai trò trong pháp luật Việt Nam cần đối chiếu riêng

Các khái niệm và nghĩa vụ về bên kiểm soát, bên xử lý, bên thứ ba theo pháp luật Việt Nam phải được kiểm tra theo **quy định hiện hành, hiệu lực, định nghĩa và loại hoạt động cụ thể**. Không áp nguyên điều khoản GDPR như nghĩa vụ mặc định ở mọi nơi.

## 3. Hợp đồng, chỉ dẫn và căn cứ pháp lý là ba lớp khác nhau

| Lớp | Câu hỏi nó trả lời | Ví dụ | Không tự chứng minh |
| --- | --- | --- | --- |
| **Căn cứ/điều kiện xử lý** | Hoạt động được phép thực hiện theo quy định áp dụng không? | Đánh giá mục đích, điều kiện, quyền và nghĩa vụ xử lý. | Hợp đồng đã được thực hiện đúng. |
| **Hợp đồng/DPA** | Quan hệ và nghĩa vụ giữa các tổ chức được thiết lập thế nào? | Phạm vi dịch vụ, bảo mật, hỗ trợ quyền, subprocessor, kết thúc. | Từng sự kiện đã đúng schema hoặc đã được xóa. |
| **Documented instructions** | Bên xử lý được làm chính xác những gì và theo quyết định của ai? | Chỉ dẫn phân tích số liệu theo tenant, xử lý DSAR, ngừng một event. | Instruction đã được nhận/thực thi. |
| **Data contract/policy kỹ thuật** | Trường, luồng, endpoint, retention, consumer và quy tắc có thể kiểm tra? | Purpose ID, field allowlist, nơi nhận, schema version. | Điều kiện pháp lý của mục đích tự động hợp lệ. |
| **Bằng chứng vận hành** | Điều gì đã thực sự xảy ra, ở đâu và khi nào? | Network test, audit event, vendor confirmation. | Mọi nghĩa vụ khác ngoài phạm vi test đều đạt. |

**Hợp đồng đã ký không phải giấy phép xử lý mọi dữ liệu.** Hợp đồng cũng không thay thông báo cần thiết cho chủ thể dữ liệu, đánh giá chuyển dữ liệu, DPIA hoặc các nghĩa vụ khác khi áp dụng.

### 3.1. Một NDA không tương đương DPA

**NDA** thường điều chỉnh nghĩa vụ giữ bí mật. Một thỏa thuận xử lý dữ liệu cần xem thêm mục đích, phạm vi, việc tuân theo chỉ dẫn, bảo mật kỹ thuật/tổ chức, nhà xử lý phụ, hỗ trợ quyền, sự cố, kết thúc và kiểm chứng. Hai loại thỏa thuận có thể bổ trợ nhau nhưng không tự thay nhau.

### 3.2. “Đã tick đồng ý Terms” không thay đánh giá vai trò

Một màn hình Terms of Service có thể không mô tả đầy đủ quy trình processor thay mặt, quyền audit, nhà xử lý phụ hoặc deletion/return. Cần xem nội dung và hiệu lực **của điều khoản thực tế**, không chỉ tên file hoặc checkbox.

## 4. Lập bản đồ các bên trước khi thương lượng

Đừng bắt đầu từ template DPA. Hãy hiểu đường xử lý thực tế.

Ví dụ hoạt động `course_progress_reporting`:

| Thành phần | Dữ liệu | Mục đích | Vai trò cần đánh giá |
| --- | --- | --- | --- |
| Khách hàng trường học | Danh sách lớp, kết quả học viên | Quản lý đào tạo | Có thể là bên quyết định xử lý trong phạm vi. |
| LearningHub | Tiến độ, tài khoản, báo cáo | Cung cấp SaaS theo hợp đồng và các hoạt động riêng | Vai trò có thể khác theo hoạt động. |
| Cloud storage | Bản ghi được lưu | Lưu/khôi phục hạ tầng | Thường cần xem vai trò xử lý thay mặt và phân cấp nhà xử lý. |
| Email provider | Địa chỉ người nhận, email thông báo | Gửi thông báo theo mục đích | Cần xác định vai trò và loại dữ liệu thực nhận. |
| Analytics SDK | Event học tập, device metadata | Phân tích dịch vụ hoặc mục đích khác | Rà kỹ auto-collection và quyền dùng dữ liệu vendor. |
| Payment provider | Thông tin giao dịch | Xử lý thanh toán | Có thể có vai trò độc lập hoặc hỗn hợp, phải xem thực tế. |
| AI scoring provider | Bản ghi/feature/đầu ra mô hình | Chấm điểm/gợi ý nếu có | Đánh giá riêng mục đích, dữ liệu đầu vào và việc dùng lại. |

Mỗi hàng nên đi kèm **pháp nhân, hoạt động xử lý, mục đích, địa điểm, bên nhận, nhà thầu phụ, thời hạn và đầu mối**. Nhãn như “cloud” hoặc “AI” chưa đủ.

### 4.1. Khi nào cần mở rộng data map?

- Bổ sung nhà cung cấp hoặc hạ tầng mới.
- Vendor thêm nhà thầu phụ.
- SDK hoặc bản nâng cấp thu thêm metadata.
- Chuyển dữ liệu từ vùng xử lý này sang vùng khác.
- Thêm chức năng AI/analytics trên dữ liệu cũ.
- Hợp đồng hoặc khách hàng thay đổi mục đích.
- Có sự cố hoặc yêu cầu quyền cho thấy bản sao chưa được kiểm kê.

### 4.2. Không bỏ qua dữ liệu dẫn xuất

Vendor có thể tạo aggregate, features, embeddings, logs, cache và model output từ dữ liệu ban đầu. Cần xác định chúng **có còn liên quan cá nhân và thuộc nghĩa vụ/chỉ dẫn nào**, không gọi toàn bộ dữ liệu dẫn xuất là vô danh chỉ vì đổi định dạng.

## 5. Các điều khoản trọng yếu trong hợp đồng xử lý dữ liệu

Trong **GDPR**, Điều 28(3) nêu các nội dung cơ bản cần có trong hợp đồng hoặc văn bản pháp lý ràng buộc controller–processor, cùng nhiều nghĩa vụ liên quan ở Điều 28(2) và 28(4). Khi áp dụng ở khu vực khác, phải điều chỉnh theo luật, loại hoạt động và hợp đồng thực tế.

| Nhóm điều khoản | Câu hỏi cần làm rõ | Bằng chứng hoặc phụ lục hỗ trợ |
| --- | --- | --- |
| **Đối tượng, thời hạn** | Dịch vụ gì, xử lý từ khi nào và kết thúc lúc nào? | Service scope và effective dates. |
| **Bản chất và mục đích** | Thu, lưu, phân tích, truyền, xóa để làm gì? | Processing activities, purpose register. |
| **Loại dữ liệu và chủ thể** | Dữ liệu học tập, định danh, telemetry, nhóm người nào? | Data categories, field inventory. |
| **Quyền/nghĩa vụ của controller** | Ai ra quyết định, phát hành chỉ dẫn và duyệt thay đổi? | Authorized instruction contacts, governance. |
| **Chỉ dẫn được ghi nhận** | Processor chỉ xử lý theo chỉ dẫn hợp lệ, gồm yêu cầu liên quan chuyển dữ liệu khi áp dụng? | Instruction register và change log. |
| **Bảo mật nhân sự** | Người được phép xử lý có nghĩa vụ bảo mật phù hợp? | Access/training controls, confidentiality clauses. |
| **Biện pháp an ninh** | Bảo đảm mức an ninh phù hợp với rủi ro thế nào? | Security annex, audit evidence, incident playbook. |
| **Nhà xử lý phụ** | Cơ chế ủy quyền, thông báo thay đổi, quyền phản đối và flow-down? | Subprocessor register và approval/change notices. |
| **Hỗ trợ quyền dữ liệu** | Khi có yêu cầu quyền, processor hỗ trợ theo khả năng và nghĩa vụ nào? | DSAR process, task interface, evidence. |
| **Hỗ trợ an ninh/sự cố/đánh giá** | Phối hợp an ninh, xử lý vi phạm, DPIA và các nghĩa vụ liên quan? | SLA, technical docs, escalation contacts. |
| **Trả lại hoặc xóa** | Kết thúc dịch vụ theo lựa chọn hợp lệ thì dữ liệu được trả/xóa ra sao, ngoại lệ lưu theo luật? | Exit plan, deletion/return evidence. |
| **Thông tin chứng minh và kiểm toán** | Cung cấp chứng cứ cần thiết và cho phép/hỗ trợ audit thế nào? | Audit rights, reporting cadence. |
| **Chỉ dẫn có vấn đề** | Processor nhận thấy chỉ dẫn vi phạm quy định liên quan thì thông báo/điều phối thế nào? | Legal escalation workflow. |

### 5.1. Những điểm thường thiếu trong hợp đồng mẫu

Một DPA ghi “xóa khi yêu cầu” mà không xác định **đường dữ liệu, nhà xử lý phụ, bản sao trong backup, trạng thái API và bằng chứng thực hiện** có thể rất khó vận hành.

Tương tự, điều khoản “dữ liệu được mã hóa” không nói rõ **ai có quyền giải mã, khóa quản lý thế nào, quyền truy cập nhân sự vendor và thời hạn lưu**.

### 5.2. Đừng đặt thời hạn phản hồi tùy tiện như quy định pháp luật chung

Thời hạn xử lý sự cố, DSAR, sửa/xóa hoặc chấm dứt dịch vụ phụ thuộc **luật áp dụng, điều khoản và nhu cầu vận hành**. Có thể đặt SLA nội bộ/hợp đồng cụ thể, nhưng đừng tuyên bố một mốc số giờ/ngày là bắt buộc cho mọi khu vực.

### 5.3. Chú ý quyền audit và tính khả thi

Điều khoản cho phép audit mà không quy định phạm vi, bằng chứng, lịch, bảo vệ thông tin khách hàng khác và xử lý finding có thể khó thực hiện. Cần cơ chế **minh bạch nhưng bảo vệ dữ liệu**, không đòi mở toàn bộ môi trường hoặc secrets của vendor cho bất kỳ người kiểm tra nào.

## 6. Hợp đồng chính, DPA, security annex và data contract

Bộ thỏa thuận thực tế có thể gồm nhiều văn bản:

| Tài liệu | Vai trò | Ví dụ |
| --- | --- | --- |
| **Master Service Agreement** | Điều khoản thương mại và dịch vụ tổng thể | Thời hạn, giá, SLA tổng quát. |
| **Data Processing Agreement (DPA)** | Điều kiện và nghĩa vụ xử lý dữ liệu giữa các bên theo vai trò | Chỉ dẫn, subprocessor, hỗ trợ quyền, deletion/return. |
| **Processing Schedule / Scope Annex** | Liệt kê hoạt động, mục đích, loại dữ liệu và chủ thể | Tiến độ học, báo cáo lớp, thông báo. |
| **Technical & Organizational Measures (TOMs) Annex** | Kiểm soát tổ chức/kỹ thuật cụ thể | IAM, mã hóa, logging, backup, incident response. |
| **Subprocessor Schedule** | Danh sách và cơ chế thay đổi các bên xử lý phụ | Cloud host, email dispatch, analytics provider. |
| **Data Transfer Terms / Assessment** | Điều kiện xử lý/chuyển dữ liệu theo nơi, luật áp dụng | Cơ chế chuyển dữ liệu, đánh giá bổ sung nếu cần. |
| **Operational Instructions / Work Orders** | Chỉ dẫn cụ thể theo task, version và scope | Tạo report, xóa dữ liệu của yêu cầu được duyệt. |
| **Data Contract / API Schema** | Điều kiện thực thi kỹ thuật | Purpose ID, trường được phép, recipient, retention. |
| **Incident/DSAR Playbooks** | Cách phối hợp thực tế khi có yêu cầu | Kênh tiếp nhận, trạng thái, escalation, evidence. |

### 6.1. Thứ tự ưu tiên khi tài liệu mâu thuẫn

Nên có quy tắc **thứ tự ưu tiên văn bản** được các bên chấp thuận, tương thích luật áp dụng. Không để một ticket tùy ý mở rộng mục đích trái với DPA hoặc điều kiện bắt buộc.

Ví dụ một marketing manager không thể gửi chat “dùng mọi sự kiện học viên để huấn luyện mô hình mới” và coi đó là chỉ dẫn hợp lệ nếu hoạt động chưa được đánh giá/cho phép.

### 6.2. Điều khoản chung không thay phụ lục theo hoạt động

Một hợp đồng dịch vụ rộng có thể bao gồm nhiều mục đích. Phụ lục nên xác định **dữ liệu và xử lý thực tế** cho từng dịch vụ, tránh “mọi dữ liệu mà vendor thấy được” thành scope vô hạn.

## 7. Chỉ dẫn xử lý được ghi nhận là gì?

**Documented instruction** là chỉ dẫn từ bên có thẩm quyền đối với processor, được lưu bằng phương thức phù hợp để có thể biết **ai yêu cầu, yêu cầu gì, phạm vi nào, lúc nào và trạng thái thực hiện**.

Nó có thể tồn tại trong:

- Hợp đồng và processing schedule được hai bên chấp nhận.
- Work order/ticket qua kênh đã thỏa thuận.
- API request đã xác thực với scope phù hợp.
- Quyết định quản trị đã được phê duyệt.
- Thay đổi cấu hình có version và audit rõ.
- Quy trình tự động đã nằm trong chỉ dẫn chung được chấp thuận.

**Không phải mọi email/chat từ nhân viên bất kỳ đều là chỉ dẫn hợp lệ.** Người gửi phải có thẩm quyền, yêu cầu phải nằm trong scope và điều kiện xử lý tương ứng.

### 7.1. Bảy thành phần cần có của chỉ dẫn

1. **Nguồn:** pháp nhân/controller hoặc đại diện được ủy quyền, định danh người/hệ thống phát.
2. **Mục đích và hoạt động:** `processing_activity_id`, `purpose_id` và liên kết DPA.
3. **Dữ liệu/chủ thể:** tenant, đối tượng, nhóm dữ liệu, định danh tham chiếu và giới hạn.
4. **Hành động:** thu, lưu, xuất, phân tích, sửa, chuyển, xóa, trả lại hoặc đình chỉ.
5. **Bên nhận và nơi xử lý:** service/vendor/subprocessor/vùng được phép.
6. **Điều kiện và thời gian:** thời điểm hiệu lực, hạn, retention, căn cứ của quyền/ngoại lệ khi liên quan.
7. **Trạng thái và bằng chứng:** xác nhận nhận, quyết định thực thi, outcome theo đích và kết quả đối soát.

### 7.2. Chỉ dẫn không nên chứa toàn bộ dữ liệu cá nhân

Ví dụ yêu cầu xóa có thể mang `request_id`, `scope_ref` và `target_reference` đã bảo vệ, thay vì đính kèm cả hồ sơ học viên để vendor biết cần xóa bản ghi nào.

### 7.3. Không đồng nhất “API được gọi” với “chỉ dẫn hợp lệ”

Một kỹ sư có API key không có nghĩa được thay đổi mục đích. API phải kiểm tra **actor, tenant, action, contract, resource và trạng thái phê duyệt**, không chỉ xác thực khóa.

## 8. Chu trình sống của một chỉ dẫn xử lý

~~~mermaid
flowchart TD
    A["Nhu cầu hoặc yêu cầu quyền<br/>phát sinh"] --> B["Owner đánh giá mục đích,<br/>phạm vi và quyền hạn"]
    B --> C{"Điều kiện xử lý,<br/>DPA và vai trò phù hợp?"}
    C -->|"Chưa rõ / không"| STOP["Dừng, làm rõ hoặc<br/>escalate pháp lý/privacy"]
    C -->|"Đã xác minh"| D["Phê duyệt & tạo instruction<br/>có version/ID"]
    D --> E["Gửi qua kênh được duyệt<br/>tới processor"]
    E --> F{"Processor nhận và<br/>chấp nhận trong scope?"}
    F -->|"Không / mâu thuẫn"| STOP
    F -->|"Có"| G["Thực hiện đúng trường,<br/>hệ thống, bên nhận, thời hạn"]
    G --> H["Gửi outcome và evidence<br/>per target"]
    H --> I{"Đã đối soát hoàn tất<br/>hoặc ngoại lệ phù hợp?"}
    I -->|"Chưa"| J["Retry, điều tra,<br/>giải quyết phụ thuộc"]
    J --> H
    I -->|"Có"| K["Đóng instruction có giới hạn,<br/>lưu evidence & retention"]
    K --> L["Monitor thay đổi hợp đồng,<br/>vendor, purpose và quyền"]
~~~

### 8.1. Tách trạng thái

| Trạng thái | Ý nghĩa thực tế | Chưa được phép kết luận |
| --- | --- | --- |
| `DRAFT` | Đang soạn, chưa có hiệu lực | Vendor được phép xử lý |
| `APPROVED` | Đã được cấp thẩm quyền/phạm vi phù hợp | Vendor đã nhận |
| `DISPATCHED` | Đã gửi qua kênh | Vendor đã hiểu và làm |
| `RECEIVED` | Đã nhận theo ngữ nghĩa kênh | Đã hoàn tất |
| `ACCEPTED` | Vendor chấp nhận xử lý trong scope | Dữ liệu đã sửa/xóa |
| `IN_PROGRESS` | Đang thực hiện | Mọi đích đều đã hoàn tất |
| `APPLIED` | Một hoạt động/đích đã được áp dụng | Toàn bộ bản sao và subprocessors đã hoàn tất |
| `VERIFIED` | Đã kiểm tra trong phạm vi và phương pháp xác định | Không còn mọi bản sao ở bất kỳ đâu |
| `REJECTED` | Không chấp nhận thực hiện như yêu cầu | Instruction tự động hợp pháp/sai trái |
| `NEEDS_REVIEW` | Có vấn đề pháp lý, kỹ thuật hoặc phạm vi | Có thể tiếp tục xử lý không giới hạn |
| `CANCELLED` | Dừng workflow theo quyết định | Các thao tác đã hoàn tất được đảo ngược |
| `EXCEPTION_RECORDED` | Có ngoại lệ được xem xét | Miễn mọi nghĩa vụ liên quan |

### 8.2. Mốc thời gian khác nhau

Phân biệt `requested_at`, `approved_at`, `received_at`, `effective_at`, `applied_at`, `verified_at`. Trạng thái nghiệp vụ có thể có hiệu lực **khác thời điểm vendor nhận thông báo**; cần quy tắc xử lý khi mất mạng, retry hoặc event đến trễ.

## 9. Mẫu chỉ dẫn xử lý có version

Một instruction nên đủ rõ để người vận hành và hệ thống downstream xác minh. Mẫu YAML sau là **minh họa học tập**, không phải văn bản pháp lý hoặc cấu hình đã phê duyệt:

~~~yaml
instruction_id: PI-EXAMPLE-20261130-042
instruction_version: "1.0"
issued_by:
  legal_entity_ref: controller_entity_approved_ref
  authorized_role: privacy_rights_owner
  approval_ref: APPROVED_DECISION_REQUIRED

processor:
  legal_entity_ref: analytics_processor_contract_party
  service_ref: insightcloud_course_analytics
  dpa_ref: DPA_EFFECTIVE_VERSION_REQUIRED

processing:
  processing_activity_id: optional_course_analytics
  purpose_id: optional_product_analytics
  action: STOP_FUTURE_PROCESSING_AND_REVIEW_DATA
  subject_scope_ref: restricted-subject-reference
  tenant_scope_ref: school-a
  data_categories:
    - lesson_event
    - analytics_profile
    - derived_features
  approved_destinations:
    - vendor_primary_region
  permitted_subprocessors_ref: APPROVED_SUBPROCESSOR_LIST

conditions:
  reason_ref: approved_withdrawal_and_rights_review
  effective_policy_version: "2026.11"
  no_secondary_use: true
  include_pending_queue_and_derived_data_review: true
  handling_of_existing_data_ref: APPROVED_LEGAL_DECISION_REQUIRED
  retention_exception_ref: null

execution:
  request_channel: authenticated_vendor_api
  idempotency_key: instruction-scope-revision-042
  requires_outcome_per_target: true
  evidence_reference_required: true
  deadline_ref: CONTRACT_AND_LAW_BASED_DEADLINE
  on_conflict_or_illegal_instruction: ESCALATE_AND_HOLD

evidence:
  expected_states:
    - RECEIVED
    - ACCEPTED
    - APPLIED
    - VERIFIED
  prohibit_raw_personal_payload_in_shared_log: true
~~~

**Không được suy rằng `STOP_FUTURE_PROCESSING_AND_REVIEW_DATA` tự động bằng quyền xóa.** Việc xử lý dữ liệu lịch sử, retention và ngoại lệ cần quyết định riêng theo luật và mục đích thực tế.

### 9.1. Instruction ID và idempotency

Một API call bị retry không nên tạo thêm nhiều bản xử lý hoặc làm thay đổi kết quả cũ. Dùng khóa idempotency gắn **instruction, tenant, scope và revision**; không để bên khác tái sử dụng khóa để truy cập hồ sơ.

### 9.2. Phiên bản và hiệu lực

Nếu instruction `v2` thu hẹp dữ liệu được phép gửi, job chạy theo `v1` phải có quy tắc rõ xem còn hợp lệ hay cần áp version mới. Không chỉ lưu bản PDF cuối cùng rồi xóa lịch sử đã áp dụng.

## 10. Data contract nối chỉ dẫn với kỹ thuật

DPA quy định nghĩa vụ; **data contract** giúp hệ thống kiểm soát trường và luồng cụ thể.

| Thành phần | Ví dụ | Tác dụng |
| --- | --- | --- |
| `processing_activity_id` | `course_progress_reporting` | Nối hoạt động vào hồ sơ xử lý. |
| `purpose_id` | `course_management` | Phân biệt mục đích với marketing/analytics khác. |
| `event_schema_version` | `2.1` | Phát hiện bổ sung trường. |
| `allowed_fields` | course category, completion bucket | Giảm dữ liệu gửi. |
| `prohibited_fields` | token, private note, precise GPS | Chặn dữ liệu không cần. |
| `subject_scope` | người học thuộc tenant/lớp được duyệt | Không lấy mọi tài khoản. |
| `approved_recipient` | vendor processor trong DPA | Hạn nơi nhận. |
| `retention_policy_ref` | retention của raw/derived riêng | Liên kết vòng đời. |
| `rights_interface` | API xóa/đối soát | Thực thi quyền và instruction. |
| `audit_requirements` | status, policy version, outcome | Giải trình có giới hạn. |

### 10.1. Chặn schema drift

Khi vendor SDK bổ sung `device_fingerprint` hoặc `raw_email` vào event, DPA không tự ngăn payload mới. Cần **allowlist tại collector, test outbound và review thay đổi**.

### 10.2. Không để vendor tự gán mục đích

Event có `purpose_id=security_monitoring` không hợp thức hóa việc vendor dùng dữ liệu cho quảng cáo. Mục đích phải được tổ chức xác định và đối chiếu với **hành vi thực tế của từng bên nhận**.

### 10.3. Mã giả kiểm tra instruction

~~~text
function dispatchProcessingInstruction(actor, instruction):
    requireAuthenticatedAuthorizedIssuer(actor)

    contract = loadEffectiveContract(instruction.processorRef)
    activity = loadApprovedProcessingActivity(instruction.activityId)
    scope = resolveAuthorizedScope(instruction.scopeReference)

    if not issuerMayInstruct(actor, contract, activity, scope):
        return DENIED_UNAUTHORIZED_ISSUER

    if not instructionMatchesApprovedPurposeAndData(
        instruction, activity, contract
    ):
        return NEEDS_PRIVACY_LEGAL_REVIEW

    if not recipientsAndSubprocessorsAreApproved(instruction):
        return BLOCKED_UNAPPROVED_RECIPIENT

    persisted = createVersionedInstructionWithIdempotency(instruction)
    sendThroughApprovedChannel(persisted.reference)
    return DISPATCHED_NOT_YET_APPLIED
~~~

Đây là **mã giả**, không thay đánh giá pháp lý hoặc xác thực chủ thể dữ liệu. `DISPATCHED` không có nghĩa vendor đã nhận/thực thi.

## 11. Bảo mật và nghĩa vụ bảo mật của nhân sự processor

Một processor xử lý dữ liệu cá nhân cần kiểm soát **những người và hệ thống có thể truy cập**. NDA ở cấp công ty không tự giới hạn quyền từng nhân viên.

### 11.1. Hạng mục cần đánh giá

- Định danh và xác thực nhân sự/vendor support.
- Vai trò, need-to-know, tenant isolation và quyền theo trường/bản ghi.
- Mã hóa khi truyền và lưu khi phù hợp, quản lý khóa và quyền giải mã.
- Hạn service accounts, API keys, JIT và break-glass.
- Logging/audit không chứa raw secrets hoặc dữ liệu thừa.
- Segregation of duties cho export hoặc truy cập rủi ro cao.
- Quản lý vulnerability, bản vá, backup/restore, môi trường test.
- Quy trình joiner–mover–leaver và thu hồi quyền khi nhân viên vendor đổi nhiệm vụ.
- Dùng dữ liệu thật để debug hoặc AI/analytics riêng như thế nào.
- Điều kiện truy cập từ xa và subprocessor support.

### 11.2. “Encryption at rest” chưa đủ

Nếu admin của vendor có thể giải mã và export mọi hồ sơ không cần nhiệm vụ, mã hóa không giải quyết lạm dụng bởi người có quyền. **Privacy** cần giới hạn mục đích, phạm vi dữ liệu và khả năng kiểm chứng ở cả lớp tổ chức lẫn kỹ thuật.

### 11.3. Không yêu cầu bằng chứng quá mức

Controller có thể cần thông tin chứng minh an ninh, nhưng không tự cần full raw logs của khách hàng khác, mật khẩu nhân viên vendor hoặc mọi chi tiết mạng. Cần **bằng chứng tương xứng, che dữ liệu và kênh an toàn**.

## 12. Quản lý nhà xử lý phụ (subprocessor)

Một processor có thể dùng nhiều bên phụ trợ: cloud, email delivery, observability, support tooling, AI hosting. Nếu dữ liệu đi qua các bên này, phải xác định **vai trò xử lý và điều kiện cho phép**.

Trong phạm vi GDPR, **Điều 28(2)** đặt điều kiện ủy quyền trước (cụ thể hoặc chung bằng văn bản) cho processor sử dụng processor khác; với ủy quyền chung, cần thông tin về thay đổi dự kiến để controller có cơ hội phản đối. **Điều 28(4)** liên quan việc áp nghĩa vụ bảo vệ dữ liệu tương ứng xuống subprocessor và trách nhiệm của processor đối với controller.

### 12.1. Danh mục subprocessor

| Trường | Ý nghĩa |
| --- | --- |
| Legal entity và tên dịch vụ | Ai thực sự tham gia? |
| Dịch vụ cụ thể | Cloud storage, queue, error monitoring, email… |
| Nhóm dữ liệu | Định danh, tiến độ, event, logs, nội dung… |
| Vai trò và mục đích | Xử lý thay mặt cho activity nào? |
| Vị trí xử lý/chuyển dữ liệu | Nơi lưu, truy cập và điều kiện tương ứng |
| Thời điểm hiệu lực | Khi nào bắt đầu/kết thúc |
| Điều kiện phê duyệt | Specific/general authorization, review/refusal khi áp dụng |
| Nghĩa vụ flow-down | Bảo mật, hỗ trợ quyền, sự cố, deletion/return |
| Chủ sở hữu và evidence | Ai theo dõi, kiểm tra và đối soát? |

### 12.2. Nhà thầu phụ mới không được phép “ẩn sau API”

Nếu nhà cung cấp đổi công cụ log sang vendor mới khiến event chứa IP/user ID được gửi tới một bên khác, đây có thể là **thay đổi xử lý dữ liệu** cần đánh giá. Một release note mơ hồ “improved diagnostics” không đủ để kết luận không thay đổi ranh giới.

### 12.3. Cơ chế thông báo thay đổi

Thiết kế hợp đồng nên quy định kênh thông báo, nội dung cần có, khoảng thời gian xem xét phù hợp, người nhận, quyền/điều kiện phản đối, phương án thay thế và khi nào thay đổi có hiệu lực. Các mốc phải theo luật/hợp đồng, không tự áp một con số chung.

### 12.4. Trách nhiệm không biến mất sau khi thêm nhà xử lý phụ

Khi subprocessor thất bại trong việc xóa theo instruction, processor chính không thể mặc định đóng hồ sơ vì “đã chuyển task”. Cần có **đối soát ở cấp chuỗi xử lý** theo nghĩa vụ thực tế.

## 13. Chuyển dữ liệu qua khu vực pháp lý và truy cập từ xa

Một phần của DPA có thể đề cập dữ liệu lưu ở đâu, nhưng **điều kiện chuyển dữ liệu quốc tế** có thể cần đánh giá riêng theo luật.

### 13.1. Tách ba câu hỏi

1. **Dữ liệu lưu ở đâu?** Region của DB, backup, queue và vendor.
2. **Ai có thể truy cập từ đâu?** Admin support, on-call, subprocessors và công cụ giám sát.
3. **Chuyển dữ liệu theo luật nào và điều kiện gì?** Cơ chế/đánh giá bắt buộc tùy khu vực, loại dữ liệu, vai trò và thực tế xử lý.

Một lựa chọn cloud region không tự chứng minh mọi truy cập và subprocessor đều chỉ ở region đó.

### 13.2. Ví dụ GDPR

Khi chương về chuyển dữ liệu sang nước thứ ba của GDPR áp dụng, cần xem **Chương V** và cơ chế chuyển phù hợp (có thể bao gồm quyết định adequacy, công cụ bảo đảm thích hợp như SCC và các điều kiện liên quan tùy tình huống). **DPA theo Điều 28 không tự thay cơ chế chuyển dữ liệu**.

### 13.3. Ví dụ Việt Nam

Cần xem điều kiện, thủ tục, nghĩa vụ và tài liệu theo pháp luật Việt Nam **đang có hiệu lực**, có thể khác đáng kể với GDPR. Không kết luận chỉ từ việc “đã ký SCC” hoặc “đã chọn server ở Việt Nam” rằng mọi nghĩa vụ đều hoàn tất.

## 14. Giới hạn xử lý và sử dụng lại dữ liệu bởi processor

Processor phải thực hiện xử lý theo quan hệ và nghĩa vụ áp dụng, không tự mở mục đích **huấn luyện AI, quảng cáo, bán dữ liệu hoặc phân tích sản phẩm riêng** chỉ vì đã có dữ liệu trong hệ thống.

### 14.1. Những mục đích cần làm rõ trong hợp đồng

| Mục đích vendor đề xuất | Câu hỏi |
| --- | --- |
| Cung cấp đúng dịch vụ đã mua | Dữ liệu tối thiểu nào phục vụ task? |
| Reliability/security của dịch vụ | Có xử lý riêng, retention riêng và điều kiện thích hợp không? |
| Product analytics cho chính vendor | Đây có còn là xử lý thay mặt? Ai quyết định và căn cứ nào? |
| Huấn luyện hoặc cải tiến mô hình AI | Vendor giữ raw input/output/embedding để làm gì? Có quyền hoặc điều kiện phù hợp không? |
| Marketing/cross-customer insights | Có tiết lộ hoặc dùng lại vượt mục đích không? |
| Đưa cho nhà thầu phụ | Đã có ủy quyền và nghĩa vụ flow-down chưa? |
| Tạo thống kê tổng hợp | Có thực sự không thể liên kết cá nhân? Ai xác định và chứng minh? |

### 14.2. Khi vendor tự quyết định mục đích

Nếu processor quyết định sử dụng dữ liệu cho mục đích riêng, cần **đánh giá lại vai trò và hệ quả pháp lý**. Trong phạm vi GDPR, Điều 28(10) đề cập trường hợp processor xác định mục đích và phương tiện xử lý vượt vai trò, với hệ quả là được xem như controller đối với hoạt động ấy; điều này **không biến việc làm sai chỉ dẫn thành hợp pháp**.

### 14.3. Xóa định danh không tự động hợp thức hóa dùng lại

Hash email, thay ID bằng token hoặc tạo embeddings không chứng minh dữ liệu đã vô danh. Cần xem khả năng liên kết/re-identification và thông tin bên vendor nắm giữ.

## 15. Hướng dẫn xử lý ở thời điểm triển khai: ai được thay đổi gì?

Một thay đổi nhỏ ở sản phẩm có thể mở rộng dữ liệu tới vendor:

- Thêm trường `device_id` vào event.
- Bật SDK autocapture.
- Thêm consumer mới sử dụng dữ liệu đào tạo cho marketing.
- Đưa raw video/audio tới dịch vụ AI.
- Đổi retention của raw logs.
- Bật backup ở region khác.
- Cho support vendor truy cập toàn bộ tenant.

Cần có **change control** để không để một merge request âm thầm trở thành chỉ dẫn xử lý mới vượt scope.

### 15.1. Phân loại thay đổi

| Loại | Ví dụ | Quy trình |
| --- | --- | --- |
| Không đổi scope | Tối ưu hiệu năng job, không thêm dữ liệu/người nhận | Engineering review và test phù hợp. |
| Thay schema nhưng cùng mục đích | Thêm field cần cho chẩn đoán | Necessity review, sửa data contract/DPA annex khi cần. |
| Mở bên nhận/region | Thêm observability subprocessor | Review pháp lý, subprocessor/transfer, kỹ thuật. |
| Mở mục đích | Dùng dữ liệu cho marketing/AI training | Đánh giá lại vai trò, điều kiện, minh bạch/choice và hợp đồng. |
| Tăng retention | Giữ raw logs lâu hơn | Review mục đích, nghĩa vụ và tác động, cập nhật policy. |
| Thay chức năng quyền | Đổi API xóa hoặc hỗ trợ access | Test DSAR, vendor obligations, evidence. |
| Chấm dứt | Ngừng dịch vụ hoặc đổi vendor | Exit/deletion/return, continuity, verification. |

### 15.2. Tín hiệu kích hoạt review

Không chỉ dựa vào người nhớ báo Privacy. Có thể nối:

- Pull request gắn `processing_activity_id`.
- Schema registry phát hiện trường mới.
- Cloud/network inventory phát hiện endpoint mới.
- Vendor/subprocessor notification.
- Contract renewal/termination.
- Security incident/finding.
- DSAR thất bại hoặc dữ liệu tồn ngoài data map.

## 16. Quyền của chủ thể dữ liệu: processor cần hỗ trợ ra sao?

Một học viên yêu cầu truy cập, chỉnh sửa hoặc xóa dữ liệu. Trong mô hình controller–processor, processor thường cần hỗ trợ bên có trách nhiệm quyết định theo nghĩa vụ và hợp đồng áp dụng.

### 16.1. Chuỗi trách nhiệm

~~~mermaid
sequenceDiagram
    participant U as Chủ thể dữ liệu
    participant C as Bên có trách nhiệm quyết định
    participant I as Instruction Registry
    participant P as Processor
    participant S as Subprocessor
    participant V as Verification / Response

    U->>C: Gửi yêu cầu về dữ liệu
    C->>C: Xác minh và đánh giá quyền/phạm vi
    C->>I: Phê duyệt chỉ dẫn đúng scope
    I->>P: Instruction ID + mục đích + target
    P->>P: Xác minh hợp đồng và điều kiện
    P->>S: Task theo ủy quyền nếu có
    S-->>P: Outcome + evidence theo đích
    P-->>I: Applied / exceptions / evidence
    I->>V: Đối soát phạm vi và trạng thái
    V-->>C: Kết luận có giới hạn
    C-->>U: Phản hồi phù hợp
~~~

Bên có trách nhiệm **không thể bỏ qua việc xác minh chỉ vì processor trả “success”**; cần biết success nghĩa là gì, đã xử lý nguồn nào và còn ngoại lệ nào.

### 16.2. Không để processor tự quyết định mọi ngoại lệ

Nếu vendor cho rằng một phần dữ liệu cần giữ vì nghĩa vụ riêng hoặc trường hợp pháp lý khác, cần **phân loại vai trò, căn cứ/ngoại lệ và cơ chế trao đổi** theo luật/hợp đồng. Không tự xóa khi không được phép, cũng không tự giữ vô hạn khi chưa có căn cứ.

### 16.3. Identity verification và quyền truy cập

Không nên gửi đầy đủ giấy tờ định danh cho mọi subprocessor chỉ để thực hiện quyền. Bên có trách nhiệm quyết định nên xác minh theo mức phù hợp, rồi dùng **scope reference và giao thức an toàn** khi chuyển chỉ dẫn.

## 17. Consent/choice withdrawal và dừng xử lý xuyên vendor

Nếu hoạt động tùy chọn dựa trên consent, khi người dùng rút lại, **chỉ đổi công tắc UI** chưa chứng minh đã dừng xử lý.

### 17.1. Các điểm cần xem

- SDK và client có ngừng thu/gửi dữ liệu phù hợp không?
- Event đã buffer khi offline được xử lý theo quy tắc nào?
- Collector/worker có kiểm tra lại điều kiện tại điểm xử lý không?
- Vendor có nhận được instruction dừng xử lý?
- Subprocessors có được cập nhật?
- Dữ liệu cũ và dữ liệu dẫn xuất cần xử lý thế nào theo luật và mục đích?
- Trạng thái có được truyền qua nhiều thiết bị/tài khoản đúng phạm vi?
- Có bằng chứng `APPLIED`, không chỉ `ACCEPTED`?

### 17.2. Phân biệt ba quyết định

1. **Dừng xử lý tương lai** theo mục đích.
2. **Giải quyết dữ liệu đã có** theo căn cứ, retention và quyền áp dụng.
3. **Đối soát trạng thái** ở vendor/subprocessor, backup và dữ liệu dẫn xuất theo điều kiện tương ứng.

Không gộp ba việc thành một thao tác `deleteUser()` rồi tuyên bố đã giải quyết mọi nghĩa vụ.

## 18. Sự cố dữ liệu cá nhân: phải có kênh phối hợp trước khi xảy ra

Hợp đồng nên xác định cách processor thông tin và hỗ trợ bên có trách nhiệm khi có **sự cố liên quan dữ liệu cá nhân**.

### 18.1. Điều cần định nghĩa

| Chủ đề | Ví dụ nội dung |
| --- | --- |
| **Kênh khẩn** | Đầu mối bảo mật/privacy 24/7 hoặc lịch trực phù hợp. |
| **Trigger** | Tình huống nào phải báo/trao đổi sự cố, không chỉ breach đã chắc chắn. |
| **Thông tin ban đầu** | Thời điểm biết, hệ thống, dữ liệu có thể ảnh hưởng, biện pháp đang thực hiện. |
| **Cập nhật liên tục** | Khi điều tra có thêm dữ kiện, ai nhận bản cập nhật? |
| **Containment** | Ai có quyền chặn tài khoản, endpoint, subprocessor hoặc luồng export? |
| **Evidence** | Audit metadata, timeline, scope, chain of custody phù hợp. |
| **Phân tích nghĩa vụ** | Bên nào có trách nhiệm pháp lý đánh giá và quyết định thông báo/báo cáo? |
| **Khắc phục** | Patch, cấu hình, key rotation, retest, kết quả vendor. |
| **Nhà xử lý phụ** | Cách thu thập thông tin và hỗ trợ từ mắt xích phụ. |
| **Review** | Lessons learned, risk assessment, thay đổi DPA/instructions. |

### 18.2. Đừng đợi xác nhận tuyệt đối mới liên lạc

Hợp đồng và playbook có thể quy định cách thông báo sơ bộ, cập nhật khi có thông tin mới, phù hợp nghĩa vụ áp dụng. Không phải chỉ khi vendor điều tra xong 100% mới bắt đầu chia sẻ cho bên có trách nhiệm.

### 18.3. Phân biệt nghĩa vụ theo vai trò

Trong GDPR, nghĩa vụ processor thông báo controller khi biết về vi phạm dữ liệu cá nhân và nghĩa vụ controller đánh giá báo cáo/thông báo theo Điều 33–34 có cấu trúc riêng. **Không áp một SLA hay nghĩa vụ của controller vào processor một cách máy móc**, cũng không dùng thỏa thuận nội bộ để miễn nghĩa vụ theo luật.

## 19. Lưu giữ, xóa và trả dữ liệu khi hết dịch vụ

Kết thúc hợp đồng là giai đoạn dễ phát sinh dữ liệu bị giữ lâu, để lại ở tài khoản vendor, backups hoặc môi trường thử nghiệm.

### 19.1. Các kết quả cần định nghĩa

| Kết quả | Câu hỏi |
| --- | --- |
| **Return** | Xuất dữ liệu theo format nào, đầy đủ đến đâu, bằng kênh nào? |
| **Delete** | Xóa loại dữ liệu nào, tại hệ thống nào, mốc nào? |
| **Derived data** | Feature, cache, aggregate có liên kết cá nhân được xử lý thế nào? |
| **Subprocessor** | Có yêu cầu các bên phụ trợ dừng/trả/xóa tương ứng không? |
| **Backup** | Có ngoại lệ lưu và giới hạn phục hồi/điều kiện xóa theo lịch không? |
| **Logs/evidence** | Những bản ghi phục vụ an ninh/pháp luật có được giữ phù hợp không? |
| **Access** | User/service/token/vendor console còn hoạt động không? |
| **Test environment** | Bản sao QA, notebook, staging đã được kiểm kê chưa? |
| **Verification** | Evidence nào xác nhận, còn giới hạn gì? |
| **Exit continuity** | Làm sao bảo đảm người học không mất quyền/khả năng sử dụng dịch vụ cần thiết? |

Trong phạm vi GDPR Điều 28(3)(g), có điều kiện về việc **xóa hoặc trả dữ liệu theo lựa chọn của controller khi kết thúc cung cấp dịch vụ xử lý**, và xử lý các bản sao hiện có trừ trường hợp luật liên quan yêu cầu lưu. Phải xem nội dung điều khoản chính xác và pháp luật áp dụng.

### 19.2. Backup không đồng nghĩa dữ liệu được dùng tiếp

Nếu phải lưu snapshot một thời gian theo cơ chế sao lưu hoặc nghĩa vụ hợp lệ, cần bảo vệ bằng quyền hẹp, hạn chế sử dụng và thiết kế restore không tái mở xử lý trái trạng thái mới. Không mặc định yêu cầu xóa có thể xóa tức thời mọi byte trong mọi bản backup, cũng không lấy “có backup” làm lý do giữ dữ liệu hoạt động vô hạn.

### 19.3. Định nghĩa mức bằng chứng

- `RETURN_PACKAGE_CREATED`: đã tạo gói dữ liệu.
- `RETURN_DELIVERED`: đã chuyển theo kênh được duyệt.
- `DELETE_REQUESTED`: đã gửi yêu cầu xóa.
- `DELETE_APPLIED_AT_PRIMARY`: hệ thống chính đã áp dụng.
- `SUBPROCESSOR_CONFIRMED`: có xác nhận theo phạm vi.
- `BACKUP_POLICY_APPLIED`: backup chịu chính sách xử lý đã xác định.
- `VERIFICATION_COMPLETED`: đã đối soát trong phạm vi biết được.

**Không có một trạng thái duy nhất “deleted everywhere” tự đúng cho mọi kiến trúc.**

## 20. Biên bản bàn giao và migration sang nhà cung cấp mới

Đổi vendor có thể tạo **hai nhà xử lý cùng nắm dữ liệu** trong giai đoạn chuyển tiếp. Hợp đồng cũ, hợp đồng mới và instruction phải kiểm soát thời điểm:

1. Bên mới được phép nhận dữ liệu.
2. Bên cũ ngừng xử lý thường xuyên.
3. Những dữ liệu nào được trả/chuyển và với format nào.
4. Người/hệ thống nào có quyền export/import.
5. Dữ liệu cần giữ cho nghiệp vụ, bản sao và retention ra sao.
6. Quyền DSAR, withdrawal và sự cố chưa đóng chuyển trách nhiệm thế nào.
7. Khi nào xác nhận migration thành công.
8. Khi nào thu hồi tài khoản/quyền bên cũ.
9. Biện pháp khôi phục nếu migration thất bại.
10. Evidence để xác nhận các quyết định.

### 20.1. Tránh cửa sổ “không ai chịu trách nhiệm”

Nếu một yêu cầu xóa đến trong ngày migration, phải rõ **bên nào thực hiện ở nguồn cũ, hệ thống mới và backup**. Không coi hợp đồng bên cũ đã hết hạn là lý do bỏ qua hồ sơ còn đang xử lý.

### 20.2. Chuyển file không tự chứng minh quyền

Một file CSV chuyển từ vendor cũ sang vendor mới có thể chứa nhiều trường hơn mục đích hiện tại. Cần data minimization, contract schema, xác nhận bên nhận và kênh an toàn; không chỉ “đã có quyền export”.

## 21. Đánh giá vendor trước ký: kiểm tra năng lực thực thi

Một checklist giấy tờ dài không đảm bảo vendor có thể xử lý đúng quyền. Cần hỏi **khả năng thực tế theo data flow**.

### 21.1. Các câu hỏi kỹ thuật

- Vendor tự thu những metadata nào khi SDK/API khởi tạo?
- Có phân tách tenant và khóa/chỉ dẫn theo từng khách hàng không?
- Có thể giới hạn trường và region ở collector không?
- Có chế độ tắt secondary use, training hay quảng cáo khi phạm vi yêu cầu?
- Có API hay quy trình dừng/sửa/xóa/xuất dữ liệu không?
- Khi API trả Accepted, ngữ nghĩa của Applied/Verified là gì?
- Có hỗ trợ evidence cho các hệ thống, replicas, backup và subprocessors?
- Có giới hạn retention đối với raw logs, backups, derived data?
- Khi có sự cố, kênh liên hệ và tốc độ cung cấp thông tin khả thi thế nào?
- Có kiểm tra độc lập/assurance phù hợp và phạm vi cụ thể không?
- Thay subprocessor có thông báo đủ rõ để quyết định không?
- Khi chấm dứt, có thể trả dữ liệu ở dạng usable và xử lý bản sao không?

### 21.2. Phân loại mức rủi ro

Một nhà cung cấp chỉ xử lý metric tổng hợp theo nhóm đủ lớn khác với vendor nhận dữ liệu camera, điểm cá nhân hoặc lịch sử học của trẻ em. Cường độ đánh giá dựa trên **loại dữ liệu, số lượng, khả năng liên kết, mục đích, ảnh hưởng tới cá nhân và quyền truy cập**, không chỉ giá trị hợp đồng.

### 21.3. Giới hạn của chứng chỉ

Chứng chỉ hoặc báo cáo kiểm toán có thể hỗ trợ đánh giá kiểm soát, nhưng phải xem **phạm vi, thời kỳ, ngoại lệ, dịch vụ và subprocessors**. Không coi chứng chỉ của cloud provider là bằng chứng lớp ứng dụng đã giảm dữ liệu hoặc API DSAR hoạt động.

## 22. Kiểm toán, bằng chứng và quyền xem thông tin vendor

Một hợp đồng có thể yêu cầu processor cung cấp thông tin cần thiết và cho phép/hỗ trợ audit theo quy định áp dụng. Để thực hiện, hai bên cần thống nhất **claim cần chứng minh** và **bằng chứng phù hợp**.

### 22.1. Ma trận evidence

| Tuyên bố | Bằng chứng có ích | Điều vẫn cần kiểm tra |
| --- | --- | --- |
| Chỉ nhận trường đã duyệt | Data contract và outbound payload tests | SDK/collector có tự thêm metadata? |
| Không dùng cho mục đích khác | Điều khoản, cấu hình, quyền và giám sát | Có secondary use/derived data hoặc subprocessor mới? |
| Hạn quyền nhân viên vendor | IAM policy, access review, JIT logs | Admin bypass và tài khoản dùng chung? |
| Dừng xử lý sau instruction | API outcomes, consumer/SDK tests | Queue/batch/backup và event đến trễ? |
| DSAR được hỗ trợ | Task/result per destination | Accepted khác Applied, ngoại lệ còn mở? |
| Retention có thực thi | TTL config, job results, reconciling samples | Raw logs, derived store và backup? |
| Subprocessors được quản trị | Registry, change notices, flow-down evidence | Region, dịch vụ và thời điểm thực tế? |
| Incident được phối hợp | Timeline, contact test, drill outcome | Khả năng phản hồi khi thực sự có sự cố? |
| Exit/deletion hoàn tất phạm vi | Return package, deletion statements, đối soát | Bản sao ngoài scope hoặc ngoại lệ lưu hợp lệ? |

### 22.2. Tránh đánh giá dựa trên ảnh chụp không có bối cảnh

Một screenshot “retention 30 days” có thể không bao phủ production raw logs hoặc dữ liệu được export trước khi cấu hình đổi. Cần **version, môi trường, nguồn, thời kỳ, owner và giới hạn**.

### 22.3. Bảo vệ quyền riêng tư khi audit

Audit không phải giấy phép để controller tải toàn bộ hồ sơ khách hàng khác từ vendor. Ưu tiên report, mẫu được kiểm soát, redaction, quyền truy cập hạn chế và evidence reference.

## 23. Quản trị thay đổi hợp đồng và chỉ dẫn

Hợp đồng là tài liệu sống trong vòng đời nhiều năm. Khi đổi chức năng, luật hoặc bên xử lý, cần review.

### 23.1. Các trigger quan trọng

| Trigger | Review bắt buộc xem |
| --- | --- |
| Thêm mục đích | Vai trò, căn cứ, notice/choice, DPA và instruction mới |
| Thêm nhóm dữ liệu | Necessity, sensitivity, schema, retention |
| Bổ sung subprocessor | Ủy quyền, flow-down, vùng xử lý, risk |
| Đổi nơi lưu/remote access | Điều kiện chuyển dữ liệu và bảo vệ tương ứng |
| Đổi thuật toán AI | Data reuse, model training, outputs, rights và DPIA khi cần |
| Thay retention hoặc backup | Dữ liệu lịch sử, quyền, policy và chứng cứ |
| Thay API DSAR | Semantics, SLA, outcome, idempotency, replay |
| Gia hạn hợp đồng | Vai trò, service changes, evidence và nghĩa vụ hiện hành |
| Thay luật/chính sách | Gap assessment, cập nhật terms và quy trình |
| Vendor incident | Biện pháp, thông báo, trách nhiệm và nguy cơ tái diễn |
| Chấm dứt dịch vụ | Return, deletion, access revoke và verification |

### 23.2. Hợp đồng có version nhưng hệ thống chưa chắc đã đổi

Cập nhật DPA v3 không tự cấu hình lại SDK v2 hoặc migration job. Cần **change ticket nối điều khoản → kiểm soát → bằng chứng**, không chỉ upload PDF đã ký.

## 24. Xử lý chỉ dẫn không rõ, mâu thuẫn hoặc có dấu hiệu trái luật

Bên xử lý không nên tự thực hiện một yêu cầu mơ hồ như “lấy mọi dữ liệu học viên để phân tích” nếu không biết mục đích/nguồn/điều kiện.

### 24.1. Những tình huống cần dừng/làm rõ

- Người gửi không có thẩm quyền hoặc chưa được xác thực.
- Instruction vượt phạm vi hợp đồng.
- Mục đích mới chưa được đánh giá.
- Yêu cầu chuyển dữ liệu tới recipient/subprocessor không được phép.
- Yêu cầu xóa mâu thuẫn với nghĩa vụ lưu được xác định.
- Scope cá nhân không đủ để xác định chính xác target.
- Dữ liệu của tenant khác bị đưa nhầm vào yêu cầu.
- Hai instruction có revision trái nhau.
- Có dấu hiệu instruction xung đột với quy định áp dụng.

### 24.2. Nghĩa vụ thông báo chỉ dẫn có vấn đề

Trong phạm vi GDPR Điều 28(3)(h), processor phải **thông báo ngay cho controller nếu theo quan điểm của mình một chỉ dẫn vi phạm GDPR hoặc quy định bảo vệ dữ liệu liên quan của Union/Member State**. Cách xử lý cụ thể cần xem văn bản và luật áp dụng; không mặc định processor được tự ý quyết định mục đích mới hoặc bỏ qua nghĩa vụ bảo vệ.

### 24.3. Không chuyển rủi ro pháp lý bằng ticket

Một ticket được Product phê duyệt không tự hợp pháp hóa xử lý hoặc chuyển dữ liệu. Cần sự tham vấn/đánh giá đúng thẩm quyền và quy định, không đặt một chữ ký quản lý làm “override” mọi hard stop.

## 25. RACI cho quan hệ controller–processor

Bảng dưới minh họa **trách nhiệm công việc nội bộ**. Nó không thay trách nhiệm pháp lý của từng pháp nhân.

| Đầu ra | Accountable (A) minh họa | Responsible (R) | Consulted/Informed |
| --- | --- | --- | --- |
| Phân tích vai trò pháp lý và phạm vi | Processing Owner | Privacy + Legal | Product, Vendor Management |
| Lập hồ sơ hoạt động/data map | Processing Owner | Data Owner + Engineering | Privacy, Security |
| Đánh giá và lựa chọn processor | Vendor Relationship Owner | Procurement + Security + Privacy | Legal, Product |
| Ký/chốt DPA và điều khoản cần thiết | Authorized Contract Owner | Legal + Vendor Management | Privacy, Processing Owner |
| Ban hành instruction đúng scope | Processing Owner được ủy quyền | Privacy Operations + Service Owner | Legal khi cần |
| Thực thi API/data contract | Engineering Owner | Engineering + Platform | Privacy, Security |
| Theo dõi subprocessor và region | Vendor Relationship Owner | Vendor Ops + Privacy | Legal, Security |
| Thực hiện quyền dữ liệu xuyên vendor | Privacy Rights Owner | Rights Coordinator + Service Owners | Legal, Vendor Ops |
| Điều phối sự cố bên xử lý | Incident Owner | Security + Privacy + Vendor Ops | Legal, Processing Owner |
| Xác minh kết quả xóa/trả khi exit | Data/Processing Owner | Operations + Vendor Coordinator | Privacy, Legal |
| Review bằng chứng và findings | Compliance/Control Owner | Reviewer + Service/Vendor Owners | DPO khi có và áp dụng |

### 25.1. Có thể có một người mang nhiều vai trò, nhưng cần xét xung đột

Ở tổ chức nhỏ, một người có thể vừa là Product Owner vừa quản trị vendor. Với quyết định nhạy cảm, nên có bước kiểm tra độc lập phù hợp; DPO (nếu có theo yêu cầu/điều kiện áp dụng) không tự trở thành người quyết định mọi mục đích mà chức năng của họ cần giám sát.

### 25.2. Ai là A khi vendor không trả lời?

Phải có một **A nội bộ cho việc điều phối và escalation**, kể cả khi processor có trách nhiệm thực hiện theo hợp đồng. Không để task “vendor đã nhận” làm điểm kết thúc quy trình.

## 26. Mẫu đánh giá processor trước triển khai

Bảng sau có thể dùng làm worksheet thảo luận:

| Hạng mục | Câu hỏi kiểm tra | Kết quả cần có |
| --- | --- | --- |
| Vai trò | Vendor xử lý thay mặt hay có mục đích độc lập? | Role assessment được xem xét |
| Mục đích | Các hoạt động và secondary use đã được mô tả? | Purpose/instruction scope |
| Dữ liệu | Field/raw/derived, nhóm nhạy cảm và trẻ em? | Data inventory và minimization |
| Hợp đồng | Có terms phù hợp theo luật và dịch vụ? | DPA/terms có hiệu lực |
| Chỉ dẫn | Ai gửi/chấp nhận, kênh, version, xung đột? | Instruction governance |
| Subprocessor | Danh sách, thay đổi, ủy quyền, flow-down? | Register và change workflow |
| Chuyển dữ liệu | Vị trí lưu/truy cập và cơ chế phù hợp? | Assessment/terms khi cần |
| Bảo mật | IAM, phân quyền, mã hóa, logging, backup? | TOMs và evidence |
| Consent/choice | Nếu phụ thuộc lựa chọn, cách dừng SDK/worker? | Enforcement test |
| Quyền | API/process truy cập/sửa/xóa/hạn chế? | DSAR test và outcome semantics |
| Retention | Raw logs, derived, backup, test copies? | Retention/cleanup evidence |
| Incident | Contact, escalation, thông tin, hỗ trợ điều tra? | Playbook/drill result |
| Exit | Return, delete, key revocation, evidence? | Exit/migration plan |
| Giám sát | Có audit/assurance và owner review? | Control assessment |
| Tính khả thi | Mỗi nghĩa vụ có endpoint, người thực hiện, mốc và nguồn bằng chứng? | Operational acceptance criteria |

Không được coi bảng có đủ câu trả lời “Yes” là bằng chứng tổ chức tuân thủ mọi nghĩa vụ. **Phải kiểm chứng nội dung câu trả lời và phạm vi**.

## 27. Ma trận kiểm thử hợp đồng và chỉ dẫn xử lý

| Test case | Kỳ vọng |
| --- | --- |
| Một tài khoản không được ủy quyền gửi instruction | Từ chối, không phát task |
| Instruction cho tenant khác | Không dùng được dù actor có API token hợp lệ |
| Trường event vượt allowlist | Collector/vendor integration chặn hoặc quarantine |
| Vendor tự phát event tới endpoint mới | Change detection và review trước khi cho phép |
| SDK bắt đầu thu trước điều kiện lựa chọn | Không thu/gửi khi điều kiện bắt buộc chưa đạt |
| WITHDRAW mới hơn GRANT cũ | Không xử lý theo revision đã lỗi thời |
| Queue job cũ được replay sau khi dừng mục đích | Kiểm tra lại policy/choice theo thiết kế |
| Dùng lại idempotency key ở tenant khác | Không rò trạng thái/instruction |
| Vendor API trả 202 Accepted | Không tự đánh dấu Applied/Verified |
| Processor có subprocessor chưa được duyệt | Chặn/đánh giá theo cơ chế ủy quyền và điều kiện |
| Subprocessor gửi dữ liệu sang vùng mới | Kích hoạt review chuyển dữ liệu/terms liên quan |
| Vendor giữ raw data ngoài retention | Phát hiện qua evidence/kiểm tra và remediation |
| Xóa hồ sơ theo yêu cầu hợp lệ | Outcome per destination và xử lý ngoại lệ |
| Trả hồ sơ DSAR sai người | Xác minh phạm vi và recipient theo workflow |
| Processor báo sự cố | Có kênh nhận, timeline, dữ liệu tối thiểu và escalation |
| Vendor chỉ báo “không có sự cố” | Không tự suy an toàn nếu có evidence mâu thuẫn |
| Hợp đồng hết hạn nhưng token còn hoạt động | Thu hồi quyền, không tiếp tục xử lý ngoài phạm vi |
| Contract v2 thu hẹp mục đích, app còn schema v1 | Phát hiện drift và chặn đường dữ liệu chưa phù hợp |
| Exit ở primary DB thành công | Đối soát cache, derived, subprocessors và backup policy |
| Restore backup trước withdrawal | Không làm sống lại xử lý tùy chọn trái trạng thái hiện hành |
| Vendor gửi notice thay subprocessor | Chuyển đúng người có thẩm quyền và review |
| Legal hold/retention ngoại lệ | Có quyết định phù hợp, scope và hạn; không xóa tùy tiện |
| Export instruction có dữ liệu người khác | Row/field authorization kiểm tra trước giao |
| Audit log processor chứa raw payload | Giảm dữ liệu, phân quyền và retention phù hợp |
| Instruction bị sửa sau khi phê duyệt | Có revision/audit integrity, không âm thầm ghi đè |
| DPA có điều khoản nhưng kỹ thuật chưa triển khai | Không kết luận control effective; có finding và owner |
| Report audit mẫu lỗi thời | Review version/time/scope, không tự coi là PASS |
| Chuyển vendor giữa lúc có DSAR mở | Handoff và đối soát cả hệ thống cũ/mới |

### 27.1. Bằng chứng test

Một test cần lưu **phiên bản contract/instruction/schema, scope, môi trường, hệ thống đích, expected/actual, thời điểm, người chịu trách nhiệm và giới hạn**. Không cần log full hồ sơ cá nhân để chứng minh test; dùng dữ liệu giả hoặc tham chiếu có quyền khi có thể.

### 27.2. Không đánh dấu hiệu lực chỉ từ hợp đồng

`CONTRACT_SIGNED`, `INSTRUCTION_DISPATCHED` và `CONTROL_VERIFIED` là ba trạng thái khác nhau. Đánh giá privacy không nên gộp thành một checkbox.

## 28. Tình huống xuyên suốt: thuê dịch vụ phân tích dữ liệu học tập

### 28.1. Bối cảnh

LearningHub xử lý dữ liệu tiến độ học viên của khách hàng tổ chức `School-A` và `School-B`. Product muốn dùng dịch vụ `InsightCloud` để tạo báo cáo tổng hợp.

Luồng dự kiến:

~~~text
Learning service
  -> event collector
  -> analytics topic
  -> InsightCloud API
  -> analytics raw store
  -> aggregated reporting
  -> customer dashboard
  -> retention / rights / exit workflows
~~~

Các nhóm dữ liệu đề xuất ban đầu:

- `tenant_id`.
- `learner_id`.
- `course_id`.
- `lesson_completed_at`.
- `device_id`.
- `full_email`.
- `learning_activity_history`.

### 28.2. Phân tích nhu cầu

Nhu cầu thật là báo cáo tỷ lệ hoàn thành theo khóa học và thời kỳ. Những trường như **full email, device ID và lịch sử click chi tiết** có thể không cần cho kết quả cuối. Có thể tính metric gần nguồn và chỉ gửi dữ liệu tổng hợp có kiểm soát; cần xem khả năng nhận diện lại ở nhóm nhỏ.

### 28.3. Phân tích vai trò

Trước khi ký, các bên cần làm rõ:

- `School-A` quyết định mục đích báo cáo nào?
- LearningHub xử lý phần dữ liệu tiến độ theo chỉ dẫn khách hàng ở phạm vi nào?
- LearningHub có tự quyết định mục đích analytics nào khác không?
- InsightCloud xử lý thay mặt hay có mục đích cải thiện sản phẩm/huấn luyện riêng?
- Bên nào có trách nhiệm thông báo, quyền và đánh giá rủi ro tương ứng?
- Các subprocessors và vùng xử lý nào tham gia?

**Không thể chỉ dựa vào tên “Analytics Vendor” để kết luận.**

### 28.4. Bộ tài liệu cần được chuẩn bị

| Tài liệu | Nội dung cần chốt |
| --- | --- |
| Role assessment | Vai trò theo từng hoạt động |
| Purpose/legal review | Điều kiện xử lý và giới hạn mục đích |
| Processing schedule | Loại dữ liệu, chủ thể, hoạt động, thời hạn |
| DPA/terms | Nghĩa vụ xử lý, bảo mật, subprocessor, DSAR, incident, exit |
| Subprocessor/region register | Bên nhận, địa điểm, cơ chế thay đổi |
| Technical data contract | Event allowlist, destination, retention |
| Instruction governance | Người phát, kênh, version, approval, outcome |
| Privacy risk assessment | Rủi ro cá nhân, biện pháp giảm, DPIA/PIA khi cần |
| Tests/evidence | Network, SDK, API, vendor, rights, deletion, restore |
| Exit plan | Return/delete, key/access revoke, evidence |

### 28.5. Instruction minh họa cho hoạt động

Bản hướng dẫn có thể quy định:

- Chỉ xử lý sự kiện đã được duyệt cho `course_progress_reporting`.
- Không nhận email hoặc device fingerprint trong luồng báo cáo tổng hợp nếu không cần và chưa được đánh giá.
- Không dùng dữ liệu học viên cho marketing hoặc huấn luyện mô hình riêng ngoài điều kiện được duyệt.
- Không thêm subprocessor/region ngoài cơ chế cho phép.
- Áp retention đã chốt cho raw và derived data.
- Hỗ trợ dừng, truy cập, sửa/xóa theo scope và luật/hợp đồng.
- Trả outcome/evidence theo task; báo ngay khi có xung đột hoặc sự cố theo cơ chế.
- Khi chấm dứt, thực hiện return/deletion và đối soát.

### 28.6. Phát hiện sau khi tích hợp

Một lần network test phát hiện SDK gửi thêm `device_fingerprint` và IP metadata tới InsightCloud. DPA có điều khoản “vendor chỉ nhận dữ liệu tối thiểu”, nhưng data contract không liệt kê field này.

Đây là **khoảng cách giữa nghĩa vụ và thực thi**. Cần:

1. Xác minh nơi phát sinh và dữ liệu đã chuyển.
2. Đánh giá mục đích, vai trò, hậu quả với cá nhân và nghĩa vụ xử lý.
3. Chặn trường/luồng vượt phạm vi khi cần.
4. Kiểm tra vendor có lưu hoặc sử dụng metadata này không.
5. Điều chỉnh SDK/collector và field allowlist, không sửa DPA chỉ để hợp thức hóa hành vi cũ.
6. Xem các yêu cầu quyền/retention có bị ảnh hưởng không.
7. Thử lại và ghi evidence mới.
8. Cập nhật findings và thông tin phù hợp khi có nghĩa vụ.

### 28.7. Yêu cầu xóa một học viên

Khách hàng gửi instruction xóa đối với học viên `L-24` sau khi đã đánh giá quyền và ngoại lệ. Vendor trả `202 Accepted`, rồi `APPLIED_AT_RAW_STORE`. Warehouse vendor còn một aggregate có thể liên kết học viên và backup đang giữ snapshot theo thời hạn.

Không được đánh dấu `VERIFIED_ALL_TARGETS` chỉ vì raw store đã xóa. Phải xác định **các nguồn, bản sao, dữ liệu dẫn xuất, điều kiện lưu và giới hạn xác minh**; báo cáo kết quả đúng mức.

### 28.8. Thay nhà cung cấp

Sau một năm, LearningHub ngừng InsightCloud và dùng giải pháp nội bộ. Cần:

- Ngừng luồng gửi mới theo mốc phù hợp.
- Thu hồi API keys và quyền vendor.
- Trả dữ liệu cần thiết theo chỉ dẫn/hợp đồng.
- Đối soát deletion ở vendor và subprocessors.
- Xử lý log, derived data và backup ngoại lệ.
- Đảm bảo hồ sơ DSAR/sự cố chưa đóng vẫn có owner.
- Lưu evidence tối thiểu cho giải trình, không giữ nguyên bản export vô hạn.

**Bài học:** Một DPA tốt phải nối được với **instruction có thẩm quyền, data contract, quyền kỹ thuật, retention và bằng chứng thực thi**; nếu không, điều khoản sẽ khó phát huy tác dụng trong các tình huống thật.

## 29. Bài tập thực hành

### Bài tập A — Xác định vai trò

Với mỗi trường hợp dưới đây, hãy giải thích **cần kiểm tra thêm điều gì** trước khi kết luận controller/processor/joint controller/bên thứ ba:

1. Cloud provider lưu database đã mã hóa cho LearningHub.
2. Trường học dùng LearningHub để quản lý điểm học viên.
3. Email provider gửi thông báo theo chỉ dẫn của LearningHub.
4. Payment service có nghĩa vụ xử lý giao dịch độc lập.
5. Analytics vendor vừa tạo báo cáo cho LearningHub vừa muốn huấn luyện mô hình riêng.
6. Hai tổ chức cùng quyết định mục đích nghiên cứu liên trường.
7. Công cụ AI chỉ chạy cục bộ trong hạ tầng do LearningHub quản lý.
8. Nhà thầu ngoài truy cập logs theo ticket nhưng không được quyết định mục đích.

**Gợi ý:** đừng quyết định dựa vào ngành nghề hay vị trí server; hãy xem **quyết định mục đích/phương tiện và quan hệ thực tế theo từng hoạt động**.

### Bài tập B — Soạn chỉ dẫn xóa

Cho tình huống: `School-A` yêu cầu LearningHub hỗ trợ xóa dữ liệu tiến độ của một học viên đã được xác minh, theo quyền/phạm vi được quyết định hợp lệ. Có hai nhà xử lý phụ và một vùng backup.

Hãy thiết kế instruction gồm:

- Người/cơ chế phát hành và approval.
- DPA/processing activity/purpose scope.
- Target reference và nhóm dữ liệu.
- Danh sách destination, subprocessors và dữ liệu dẫn xuất.
- Điều kiện retention/ngoại lệ cần xác minh.
- Thời điểm hiệu lực và deadline policy.
- Trạng thái `RECEIVED/ACCEPTED/APPLIED/VERIFIED`.
- Idempotency/retry và cách chống nhận instruction cũ.
- Evidence tối thiểu không sao chép toàn hồ sơ.
- Cách báo cáo khi vendor từ chối hoặc không thể xác minh backup.

### Bài tập C — Nhận diện hợp đồng thiếu

Một phụ lục ghi:

> “Nhà cung cấp bảo vệ dữ liệu của khách hàng, tuân thủ pháp luật và xóa dữ liệu theo yêu cầu.”

Hãy nêu ít nhất mười nội dung cần xác định thêm, ví dụ **đối tượng/thời hạn, bản chất/mục đích, loại dữ liệu/chủ thể, chỉ dẫn, bảo mật nhân sự, TOMs, subprocessors, rights, incident, deletion/return, audit, vị trí xử lý, data contract và thay đổi**. Phân biệt điều khoản thuộc luật áp dụng với điều khoản cần đàm phán phù hợp thực tế.

### Bài tập D — Vendor thay đổi SDK

Một SDK mới bắt đầu thu `device_id`, IP và dữ liệu màn hình, đồng thời dùng subprocessor mới ở quốc gia khác. DPA cũ chưa sửa, nhưng Product muốn ra mắt ngay.

Trình bày:

1. Những điều gì có thể đã thay đổi về mục đích/loại dữ liệu/bên nhận?
2. Vì sao “DPA còn hiệu lực” không đủ?
3. Bước nào phải dừng, review hoặc mở change request?
4. Kiểm tra dữ liệu đã gửi và nghĩa vụ liên quan như thế nào?
5. Cần bổ sung test/evidence nào?
6. Tình huống nào đòi đánh giá impact hoặc chuyển dữ liệu riêng?
7. Ai chịu trách nhiệm đối soát vendor và quyền của cá nhân?

## 30. Checklist áp dụng hợp đồng và hướng dẫn xử lý

### Xác định vai trò và phạm vi

- [ ] Có data map và phân loại vai trò theo **từng hoạt động**, không gán một nhãn duy nhất cho toàn vendor.
- [ ] Đã xác định purpose, data categories, chủ thể, nguồn, bên nhận, retention và nơi xử lý.
- [ ] Có đánh giá căn cứ/điều kiện xử lý và các nghĩa vụ theo luật áp dụng.
- [ ] Đã phân biệt processor với bên nhận có mục đích độc lập và joint controller nếu có.
- [ ] Đã xem khả năng tái sử dụng dữ liệu, dữ liệu dẫn xuất và mục đích AI/marketing riêng.

### Hợp đồng và phụ lục

- [ ] Thỏa thuận có đối tượng, bản chất, mục đích, thời hạn, nhóm dữ liệu và chủ thể rõ.
- [ ] Có nghĩa vụ xử lý theo documented instructions trong phạm vi phù hợp.
- [ ] Có điều khoản bảo mật nhân sự và biện pháp kỹ thuật/tổ chức thích hợp.
- [ ] Có cơ chế subprocessor, ủy quyền, thông báo thay đổi và flow-down nghĩa vụ.
- [ ] Có quy trình hỗ trợ quyền dữ liệu, bảo mật, sự cố và đánh giá tác động khi cần.
- [ ] Có deletion/return, hỗ trợ kiểm toán và cung cấp evidence trong phạm vi áp dụng.
- [ ] Các điều kiện chuyển dữ liệu/vùng xử lý được đánh giá riêng khi cần.
- [ ] Có owner, version, effective dates, precedence và cơ chế thay đổi điều khoản.

### Chỉ dẫn được ghi nhận

- [ ] Người ban hành có thẩm quyền, scope và kênh đã xác minh.
- [ ] Instruction có ID/version, mục đích, action, data scope, recipient và hiệu lực.
- [ ] Không đưa dữ liệu thừa hoặc giấy tờ xác minh vào instruction nếu chỉ cần reference.
- [ ] Có phản hồi rõ về `RECEIVED/ACCEPTED/APPLIED/VERIFIED/EXCEPTION`.
- [ ] Có idempotency, retry, revision và xử lý instruction mâu thuẫn/đến trễ.
- [ ] Có escalation khi yêu cầu mơ hồ, ngoài scope hoặc có dấu hiệu trái luật.
- [ ] Không coi HTTP 202 hoặc `ticket DONE` là bằng chứng toàn bộ các đích đã hoàn tất.

### Kiểm soát thực thi

- [ ] Data contract có purpose ID, field allowlist, destination, schema và retention.
- [ ] SDK/collector/API/consumer kiểm tra giới hạn xử lý và thay đổi schema.
- [ ] Access vendor được cấp tối thiểu, có JIT/break-glass khi cần và review quyền.
- [ ] Không có secondary use, AI training hoặc subprocessor mới ngoài điều kiện đã duyệt.
- [ ] Có test outbound payload, queue/retry, quyền dữ liệu, vendor outcomes và restore.
- [ ] Dữ liệu thô, derived, logs, backups và test copies được quản lý vòng đời.
- [ ] Bằng chứng đủ nguồn/phiên bản/thời gian/phạm vi, không chỉ là policy screenshot.

### Vận hành và kết thúc

- [ ] Có người A/R nội bộ cho quan hệ vendor, incidents, rights và exit.
- [ ] Có contact/escalation thực sự hoạt động cho sự cố và yêu cầu khẩn.
- [ ] Thay vendor/region/contract/schema kích hoạt review và test lại.
- [ ] Có kế hoạch return/delete, quyền, keys, subprocessor và backup khi hết hợp đồng.
- [ ] Có cơ chế giữ evidence tối thiểu, bảo vệ quyền truy cập và retention phù hợp.
- [ ] Có quy trình xử lý findings, kiểm tra lại và đánh giá rủi ro/PIA/DPIA khi cần.
- [ ] Không để trách nhiệm pháp lý hoặc quyền của chủ thể dữ liệu “rơi” giữa các bên.

## Tài liệu tham khảo định hướng

- **GDPR — Regulation (EU) 2016/679:** [Văn bản chính thức tại EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/). Đọc Điều 4 về định nghĩa controller/processor, Điều 26 về joint controllers, Điều 28 về processor/subprocessors và hợp đồng, Điều 29 về xử lý theo chỉ dẫn, Điều 32–36 về an ninh/sự cố/đánh giá, Chương V về chuyển dữ liệu khi áp dụng.
- **European Data Protection Board (EDPB):** [Hướng dẫn và tài liệu](https://www.edpb.europa.eu/), đặc biệt những tài liệu về khái niệm controller–processor và vai trò các bên trong GDPR.
- **European Commission:** [Standard Contractual Clauses và thông tin liên quan](https://commission.europa.eu/law/law-topic/data-protection_en); xem điều kiện áp dụng và văn bản chính thức khi cần cơ chế chuyển dữ liệu theo GDPR. **Không nhầm SCC cho chuyển dữ liệu với toàn bộ nghĩa vụ DPA**.
- **ISO/IEC 27001 và ISO/IEC 27701:** Tham khảo quản lý bảo mật, bên cung cấp, vai trò privacy, trách nhiệm và bằng chứng; kiểm tra phiên bản/phạm vi tiêu chuẩn thực tế.
- **NIST Privacy Framework:** [Tài liệu NIST](https://www.nist.gov/privacy-framework) về tích hợp quản trị rủi ro quyền riêng tư vào hoạt động và quan hệ bên ngoài.
- **Việt Nam:** Đối chiếu Luật Bảo vệ dữ liệu cá nhân số **91/2025/QH15**, các văn bản chi tiết và pháp luật chuyên ngành liên quan theo hiệu lực tại thời điểm triển khai. Vai trò, chỉ dẫn, xử lý/chia sẻ, chuyển dữ liệu và nghĩa vụ sự cố phải được đánh giá theo quy định tương ứng.

**Lưu ý:** Các ví dụ pháp lý và mẫu chỉ dẫn ở trên phục vụ học tập, không phải tư vấn pháp lý hay bộ điều khoản phù hợp mặc định cho mọi trường hợp. Cần đối chiếu **pháp luật, mục đích, vai trò các bên, hợp đồng đã ký và công nghệ đang hoạt động**.

## Ghi nhớ

**Hợp đồng xác lập nghĩa vụ; chỉ dẫn được ghi nhận làm rõ việc bên xử lý được thực hiện; kiểm soát và bằng chứng cho thấy điều gì đã xảy ra.** Hãy bắt đầu bằng **phân tích vai trò theo từng hoạt động**, không coi mọi vendor là processor và không cho rằng DPA đã ký hợp thức hóa mọi mục đích mới. Một quan hệ xử lý có trách nhiệm phải có **scope rõ, người phát instruction có thẩm quyền, field/recipient/retention giới hạn, nhà xử lý phụ được quản trị, phối hợp quyền và sự cố, cùng kế hoạch return/delete khi kết thúc**. Đừng nhập nhằng **đã gửi – đã nhận – đã chấp nhận – đã áp dụng – đã xác minh**, đặc biệt với dữ liệu dẫn xuất, queue, backup và subprocessor. Privacy by Design xuyên ranh giới tổ chức đòi hỏi **hợp đồng, workflow, data contract, kiểm soát kỹ thuật, quyền truy cập và bằng chứng thực thi** nhất quán; trách nhiệm và quyền của chủ thể dữ liệu không biến mất khi dữ liệu chuyển sang bên thứ ba.
