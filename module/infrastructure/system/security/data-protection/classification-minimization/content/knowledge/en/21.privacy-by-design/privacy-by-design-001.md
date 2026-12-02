# Privacy by design (bổ sung 2)

## 1. Mục đích và phạm vi của bài học

**Privacy by design (PbD)** là cách đưa các yêu cầu bảo vệ quyền riêng tư và dữ liệu vào quyết định **thiết kế sản phẩm, kiến trúc, quy trình và vận hành ngay từ đầu**, thay vì chờ hệ thống hoàn tất mới thêm một màn hình đồng ý, một lớp mã hóa hoặc một yêu cầu xóa dữ liệu. Privacy by design xem xét cả **tính cần thiết của dữ liệu, mục đích, phạm vi sử dụng, quyền và lựa chọn của cá nhân, người nhận, thời gian lưu, các suy luận từ dữ liệu và khả năng kiểm chứng**.

Bài **“Privacy by design (bổ sung 2)”** thuộc chương **Privacy by design** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module tập trung thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích và phạm vi chia sẻ; thực hành masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời. Bài bổ sung này nhấn mạnh **chuyển các nguyên tắc riêng tư thành yêu cầu kỹ thuật, cổng phê duyệt, bài kiểm thử và bằng chứng hoạt động**.

**Tình huống mở đầu:** đội sản phẩm muốn tạo tính năng “gợi ý hỗ trợ thông minh”. Phương án ban đầu sao chép toàn bộ chat khách hàng vào kho AI, giữ không giới hạn để cải thiện mô hình, cho nhân viên xem tất cả cuộc hội thoại và lưu prompt gốc vào log. Đội phát triển dự định “bổ sung một thông báo quyền riêng tư” vào cuối dự án. Cách tiếp cận PbD bắt đầu sớm hơn: **mục đích nào thực sự cần AI, dữ liệu nào đủ để giải quyết mục đích, ai có quyền, loại dữ liệu nào cần chặn, có thể xử lý tại nguồn không, dùng bên nhận nào, giữ bao lâu và làm thế nào chứng minh các điều kiện được tuân thủ?**

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt privacy by design, privacy by default, security by design, data minimization và tuân thủ pháp lý.
2. Thiết kế privacy requirements dưới dạng **kiểm soát có thể kiểm thử**, không chỉ mô tả nguyên tắc chung.
3. Xây dựng data map gồm nguồn, loại dữ liệu, mục đích, nhãn, người nhận, hệ thống trung gian, bản dẫn xuất, log, backup và vòng đời xóa.
4. Thực hiện privacy design review và nhận diện rủi ro như liên kết hồ sơ, suy luận, thu thập quá mức, lạm dụng quyền, dùng sai mục đích hoặc không xóa được.
5. Áp dụng các mẫu thiết kế như selective disclosure, progressive collection, bounded retention, scoped authorization, purpose-bound processing và privacy-preserving analytics.
6. Tích hợp privacy vào backlog, API/schema, CI/CD, kiểm thử, thay đổi nhà cung cấp và vận hành.
7. Đánh giá giải pháp qua ví dụ hệ thống hỗ trợ khách hàng, dữ liệu giao nhận, báo cáo và tác vụ AI.

## 2. Phân biệt các khái niệm thường bị trộn lẫn

| Khái niệm | Câu hỏi chính | Kết quả mong đợi |
| --- | --- | --- |
| **Privacy by design** | Những quyết định nào từ đầu giúp người và tổ chức kiểm soát hoạt động xử lý dữ liệu? | Kiến trúc, chính sách, UX và kiểm thử có tính riêng tư |
| **Privacy by default** | Nếu người dùng không thay cài đặt, hệ thống mặc định xử lý tối đa bao nhiêu dữ liệu? | Chỉ mức dữ liệu, người nhận, thời gian và quyền phù hợp với mục đích |
| **Security by design** | Làm sao ngăn truy cập, sửa đổi, gián đoạn và lộ dữ liệu trái phép? | IAM, mã hóa, phân vùng, kiểm thử bảo mật, quản lý lỗ hổng |
| **Data minimization** | Dữ liệu nào thực sự cần được thu, lưu, dùng hoặc chia sẻ? | Loại bỏ phần không cần, giảm bản sao và độ chi tiết |
| **Data classification** | Dữ liệu cần mức bảo vệ nào nếu bị lộ, sửa sai hoặc mất? | Nhãn, category và control theo tác động |
| **Transparency/notice** | Người liên quan được cung cấp thông tin gì và ở thời điểm nào? | Notice đúng nội dung, kênh, ngôn ngữ và phiên bản |
| **Consent** | Khi dùng sự đồng ý làm cơ sở/điều kiện, lựa chọn được thể hiện và quản lý thế nào? | Cơ chế lựa chọn phù hợp, bằng chứng và quy trình rút khi áp dụng |
| **Authorization** | Principal này được sử dụng bản ghi/trường nào, cho action nào? | RBAC/ABAC, record/field scope, kiểm tra tại server |
| **Retention/erasure** | Khi nào dữ liệu không còn được giữ và phải xử lý những bản sao nào? | Lịch giữ, lifecycle và bằng chứng xóa/ngoại lệ |

**Security không đồng nghĩa privacy.** Một hệ thống mã hóa mạnh có thể vẫn thu quá nhiều thông tin, giữ mãi mãi và dùng cho mục đích không được phép. **Transparency không đồng nghĩa permission.** Một notice diễn giải rõ hoạt động thu thập không tự tạo căn cứ pháp lý hoặc cho phép thu dữ liệu không cần thiết. **Nhãn không đồng nghĩa quyền.** Gắn CONFIDENTIAL không có nghĩa mọi nhân viên nội bộ đều được dùng dữ liệu đó.

### 2.1. Privacy by default trong thực tế

Mặc định có thể là **không bật chia sẻ ngoài**, không bật theo dõi vị trí liên tục, không ghi nội dung chat vào log, không tải tập dữ liệu thật vào staging, không tự tái sử dụng nội dung khách hàng cho training, và chỉ cấp quyền đọc những record thuộc nhiệm vụ. Mặc định còn phải **có đường hợp lệ** để thực hiện một chức năng cần thiết, thay vì khóa toàn bộ rồi thúc đẩy người dùng tìm cách lách chính sách.

### 2.2. Không đồng nhất PbD với một khung pháp lý duy nhất

Một số quy định, ví dụ GDPR Điều 25, nhấn mạnh data protection by design and by default. Tuy vậy, **phạm vi nghĩa vụ cụ thể phụ thuộc luật áp dụng, vai trò các bên, loại thông tin, đối tượng và thời điểm triển khai**. Bài này trình bày kỹ thuật và quy trình thực hành; không coi ví dụ hay các nhãn minh họa là ý kiến pháp lý. Khi ra quyết định về căn cứ xử lý, chuyển dữ liệu, quyền của cá nhân hoặc nghĩa vụ đánh giá tác động, phải phối hợp người có thẩm quyền theo bối cảnh thực tế.

## 3. Những nguyên tắc nền cần chuyển thành yêu cầu

Bảy nguyên tắc thường được dùng để diễn đạt Privacy by Design gồm: **chủ động phòng ngừa**, **riêng tư theo mặc định**, **tích hợp vào thiết kế**, **không coi riêng tư và chức năng là hai mục tiêu loại trừ nhau**, **bảo vệ xuyên suốt vòng đời**, **minh bạch có thể kiểm chứng**, và **tôn trọng người sử dụng**.

Điểm khó không phải nhớ tên nguyên tắc, mà là chuyển chúng thành hành động quan sát được:

| Nguyên tắc | Ví dụ kiểm soát cụ thể | Ví dụ bằng chứng |
| --- | --- | --- |
| Chủ động thay vì xử lý hậu quả | Privacy review trước khi thêm trường, SDK, provider hoặc luồng mới | Design review/decision record |
| Riêng tư theo mặc định | Tắt marketing reuse, public sharing và raw prompt logging nếu chưa có điều kiện | Cấu hình mặc định và test |
| Tích hợp vào thiết kế | Field allowlist, policy tại API, index theo ACL | API/schema review, contract test |
| Bảo vệ cùng chức năng | Chỉ trả trạng thái đơn mà không lộ hồ sơ khách hàng | Benchmark tác vụ và test quyền |
| Bảo vệ toàn vòng đời | TTL cho queue/cache, lifecycle cho index và backup | Retention rule, deletion test |
| Minh bạch và kiểm chứng | Notice đúng thời điểm, audit metadata tối thiểu | UI review, lịch sử phiên bản |
| Tôn trọng người sử dụng | Quyền và lựa chọn được thực thi, không dùng dark pattern | UX test, preference test |

**Bảo vệ toàn vòng đời** bắt đầu trước thu thập: có thể quyết định **không cần tồn tại trường dữ liệu đó**. Các biện pháp thực hiện sau khi lưu vẫn quan trọng nhưng không thay được sự lựa chọn ban đầu này.

## 4. Lấy mục đích làm đơn vị thiết kế, không lấy bảng dữ liệu làm trung tâm

Nhiều hệ thống bắt đầu bằng một bảng “khách hàng” chứa càng nhiều thuộc tính càng tốt, rồi chuyển nguyên entity qua mọi dịch vụ. PbD đi theo hướng ngược lại: xác định **kết quả nghiệp vụ**, đối tượng cần phục vụ, nhu cầu dữ liệu tối thiểu, sau đó mới quyết định nguồn và luồng.

Ví dụ trong thương mại điện tử:

| Use case | Đầu ra cần | Thông tin đủ dùng cần đánh giá | Không nên mặc định cấp |
| --- | --- | --- | --- |
| Xác nhận đơn đã giao | Mã đơn, trạng thái, mốc giao | Shipment reference, trạng thái từ nguồn đáng tin | Ngày sinh, lịch sử mua, card details |
| Nhân viên xử lý một ticket | Diễn biến và bước tiếp theo | Tin nhắn liên quan thuộc ticket được phân công | Toàn bộ ticket khách khác |
| Báo cáo số đơn theo tuần | Số lượng theo kỳ | Chỉ số tổng hợp đã đánh giá nhóm nhỏ | Địa chỉ và số liên hệ từng người |
| Gợi ý nội dung FAQ | Câu trả lời tài liệu chính sách | Đoạn tài liệu đã công bố/được cấp quyền | Nội dung chat khách hàng không liên quan |
| Đối tác vận chuyển liên hệ người nhận | Thực hiện giao cho đơn được phân công | Kênh liên hệ hoặc trường cần cho giao trong thời hạn | Toàn bộ hồ sơ người mua |
| Debug một lỗi API | Mã lỗi, request ref, dấu vết kỹ thuật | Event ID và metadata vận hành tối thiểu | Raw body, token, thông tin sức khỏe |

### 4.1. Phương pháp “năm lần hỏi về dữ liệu”

Với từng trường, hỏi: **(1)** chức năng cụ thể nào cần nó; **(2)** có thể thay bằng kết quả, khoảng giá trị hoặc mã tham chiếu không; **(3)** có thể thu muộn hơn, chỉ khi người dùng chọn chức năng không; **(4)** có thể xử lý tại nguồn mà không xuất bản sao không; **(5)** ai cần đọc và khi nào dữ liệu phải hết hiệu lực. Nếu không thể chứng minh sự cần thiết, hãy cân nhắc bỏ trường trước khi viết logic bảo mật quanh nó.

### 4.2. Phân biệt cần cho nghiệp vụ với tiện cho phát triển

“Để sau này phân tích”, “để tiện debug”, “có thể model sẽ hữu ích” không phải một mô tả đủ cụ thể. Có thể tồn tại nhu cầu phân tích hợp lệ, nhưng phải **xác định mục đích, trường, loại báo cáo, bên nhận và thời hạn**. Nếu một dataset dùng cho mục đích mới, đánh giá riêng và chỉ cấp phạm vi cần thiết.

## 5. Data map là đầu vào bắt buộc của Privacy by Design

Không thể kiểm soát bản sao mà không biết dữ liệu đi đâu. Một **privacy-aware data map** phải bao gồm nguồn trực tiếp, dữ liệu từ đối tác, ingestion, xử lý, message, search, AI, công cụ quan sát và những điểm lưu thường bị quên.

~~~mermaid
flowchart TD
    SUBJECT[Người cung cấp dữ liệu / nguồn hợp lệ] --> ENTRY[Form API Upload SDK]
    ENTRY --> VALIDATE[Validate và giới hạn trường theo purpose]
    REG[Inventory purpose label owner] --> VALIDATE
    VALIDATE --> SOURCE[(Kho nguồn với quyền theo nhãn)]
    SOURCE --> APP[Ứng dụng nghiệp vụ và API có quyền]
    SOURCE --> EVENT[Event DTO tối thiểu]
    SOURCE --> SEARCH[Index / Preview / OCR cần thiết]
    SOURCE --> ANALYTICS[BI aggregate có đánh giá]
    SOURCE --> AI[AI RAG theo quyền và scope]
    APP --> RECIPIENT[Người nhận / đối tác được duyệt]
    EVENT --> QUEUE[(Broker Retry DLQ có TTL)]
    APP --> AUDIT[(Audit metadata tối thiểu)]
    SOURCE --> BACKUP[(Backup / Snapshot)]
    SEARCH --> LIFECYCLE[Retention và deletion workflow]
    ANALYTICS --> LIFECYCLE
    AI --> LIFECYCLE
    QUEUE --> LIFECYCLE
    RECIPIENT --> LIFECYCLE
    BACKUP --> RESTORE[Kiểm soát restore và áp lại xóa/thu hồi]
    RESTORE --> LIFECYCLE
~~~

### 5.1. Metadata tối thiểu cho từng data asset

| Trường quản trị | Vai trò |
| --- | --- |
| Asset ID, owner, steward, technical owner | Xác định trách nhiệm |
| Loại dữ liệu và category tags | Phân biệt PII, secret, hồ sơ đặc biệt, dữ liệu dẫn xuất |
| Approved classification và trạng thái xác minh | Chọn biện pháp bảo vệ, tránh dùng nhãn tự khai |
| Purpose ID và necessity review | Cơ sở để giới hạn thu, dùng và chia sẻ |
| Source và lineage | Biết dữ liệu đến từ đâu và bản dẫn xuất nào chịu tác động |
| Data subjects/source relationship | Hiểu người bị ảnh hưởng, kể cả người thứ ba |
| Phạm vi field/record/tenant | Thiết kế quyền truy cập tối thiểu |
| Recipient và processor references | Nhận diện bên nhận thật, kể cả đối tác, AI và SaaS |
| Processing condition/review reference | Liên kết quyết định được phê duyệt và nghĩa vụ áp dụng |
| Retention và deletion workflow | Quản lý thời gian tồn tại và yêu cầu xóa |
| Backup, cache, search, DLQ, export refs | Không quên bản sao phụ |
| Review triggers và evidence refs | Khởi động đánh giá lại khi thay đổi |

**Không sao chép raw PII hoặc secret vào catalog để ghi nhận metadata.** Tham chiếu có thể vẫn nhạy cảm nếu liên kết tới người; cần giới hạn quyền xem catalog, log và thời hạn lưu của thông tin quản trị.

## 6. Mô hình rủi ro riêng tư khác với chỉ tìm lỗ hổng bảo mật

Security threat modeling thường tập trung vào kẻ tấn công, điểm yếu xác thực, quyền truy cập, injection, thay đổi dữ liệu hoặc gián đoạn. Privacy threat modeling cần xem thêm **những tác động có thể phát sinh ngay cả khi các dịch vụ hoạt động đúng như được lập trình**, chẳng hạn thu quá nhiều dữ liệu, giám sát ngoài kỳ vọng, phân nhóm gây suy luận nhạy cảm, không có lựa chọn hợp lệ, liên kết hồ sơ giữa mục đích khác nhau hoặc retention vô hạn.

| Rủi ro | Ví dụ | Kiểm soát PbD |
| --- | --- | --- |
| **Overcollection** | Form bắt ngày sinh dù chỉ giao đơn thông thường | Bỏ trường, hỏi theo ngữ cảnh và loại dịch vụ |
| **Linkability** | Một ID cố định nối hành vi nhiều sản phẩm | Tách identifier theo mục đích, hạn người truy vấn mapping |
| **Re-identification** | Báo cáo nhóm chỉ có 1–2 người | Kiểm tra nhóm nhỏ, lọc bộ lọc truy vấn, giảm độ chi tiết |
| **Unintended inference** | AI suy ra thông tin sức khỏe từ nhiều điểm dữ liệu | Ràng buộc use case, hạn kết hợp nguồn và output review |
| **Function creep** | Data hỗ trợ bị dùng cho quảng cáo không qua review | Purpose registry, chặn consumer ngoài mục đích |
| **Unawareness** | SDK thu vị trí mà UI không giải thích | Inventory SDK/event, notice đúng điểm, lựa chọn phù hợp |
| **Excessive access** | Support role xem mọi ticket | Record/tenant scope, phân công công việc ở server |
| **Indefinite retention** | DLQ, prompt log và backup không có lịch hết hạn | Lifecycle, TTL, owner và kiểm tra xóa |
| **Uncontrolled recipient** | Upload qua AI provider chưa được duyệt | Provider review, transfer controls và data selection |
| **Inaccurate derived data** | Model gán nhãn rủi ro cho người sai | Human oversight, kiểm tra chất lượng và cơ chế sửa |
| **Lack of agency** | Người dùng khó tắt thu thập tùy chọn | UX rõ và backend thực thi lựa chọn |

### 6.1. Đánh giá khả năng xảy ra và tác động

Một rubric nội bộ có thể dùng **likelihood** và **impact** để ưu tiên case, nhưng không được coi “điểm thấp” là lý do miễn yêu cầu pháp lý bắt buộc. Rủi ro riêng tư có thể gây thiệt hại cho **cá nhân, nhóm người và tổ chức**; hãy xét số người, độ nhạy, khả năng liên kết, thời gian lộ, tính không thể đảo ngược và số người nhận. Những con số chỉ là **mô hình đánh giá đã được tổ chức phê duyệt**, không là công thức pháp lý toàn cầu.

### 6.2. Khi nào cân nhắc đánh giá tác động

Những thay đổi có thể cần privacy impact assessment, DPIA hoặc quy trình tương đương **tùy luật và rủi ro**: xử lý quy mô lớn, dữ liệu nhạy cảm, theo dõi có hệ thống, kết hợp nhiều nguồn, suy luận và quyết định ảnh hưởng đáng kể tới cá nhân, sử dụng AI mới hoặc chuyển dữ liệu qua ranh giới mới. Đội Privacy/Legal và chủ hệ thống xác định **nghĩa vụ thực tế, thời điểm và phê duyệt**. Không dùng bài này để kết luận mọi dự án đều bắt buộc cùng một mẫu DPIA.

## 7. Privacy design gates trong vòng đời phát triển

PbD nên được thực thi như **các điều kiện phải đạt ở từng giai đoạn**, không chỉ một checklist ở cuối sprint.

| Giai đoạn | Câu hỏi quyết định | Deliverable / Bằng chứng |
| --- | --- | --- |
| **Discovery** | Mục đích và kết quả nghiệp vụ có thật sự cần dữ liệu cá nhân không? | Use case, lựa chọn ít dữ liệu hơn |
| **Requirements** | Mỗi trường có necessity, label, owner, recipient, retention không? | Field-purpose matrix và data inventory |
| **Architecture** | Luồng, data boundary, bản dẫn xuất và quyền có được mô tả không? | DFD, trust boundary, threat model |
| **UX/content** | Người dùng được thông tin và lựa chọn rõ, đúng thời điểm? | Notice copy, state, accessibility, UX review |
| **Implementation** | Server có field allowlist, object ACL, default hạn chế, log tối thiểu? | Code review, policy-as-code, schema contract |
| **Testing** | Có negative tests, lifecycle tests, test chất lượng và kịch bản lỗi? | Test report, bằng chứng triển khai |
| **Release** | Phê duyệt có hiệu lực, provider/recipient đã được đánh giá, còn blocker không? | Decision record, go/no-go và owner |
| **Operations** | Có drift, phát sinh trường, bất thường và deletion backlog không? | Metrics, review cadence và exception register |
| **Decommission** | Có thể dừng luồng, xóa, hoàn trả dữ liệu và xử lý backup? | Decommission plan, deletion evidence |

### 7.1. Privacy requirements phải kiểm thử được

Yêu cầu **mơ hồ**: “Ứng dụng phải bảo vệ thông tin khách hàng.”

Yêu cầu **có thể kiểm thử**: “Khi nhân viên Support được giao ticket T, API chỉ trả các trường đã được phê duyệt của T; với ticket khác tenant hoặc không được giao, API từ chối trước khi đọc body; log lỗi không chứa nội dung ticket; file export có TTL và cleanup khi job kết thúc.”

Yêu cầu cần có **người chịu trách nhiệm, điểm thực thi, nguồn thuộc tính tin cậy, tiêu chí PASS/FAIL và bằng chứng**. Việc pass test không loại trừ hoàn toàn rủi ro, nhưng tạo cơ sở kiểm chứng tốt hơn lời cam kết chung.

### 7.2. Không yêu cầu một loại phê duyệt cho mọi thay đổi

Đổi nội dung câu hướng dẫn không nhạy cảm có thể cần review khác với thêm kết nối AI mới hoặc kéo dài retention của dữ liệu khách hàng. Cổng review nên **tỷ lệ với mức rủi ro và nghĩa vụ**, tập trung nặng vào thay purpose, data category, recipient, nơi xử lý, quyền và vòng đời. Đừng đặt thủ tục quá phức tạp cho tác vụ nhỏ đến mức người dùng tìm đường vòng.

## 8. Các privacy-enhancing design patterns

Dưới đây là những **mẫu thiết kế hữu ích**, không phải công cụ thay thế sự đánh giá theo bối cảnh:

| Pattern | Ý tưởng | Khi dùng | Rủi ro/đánh đổi |
| --- | --- | --- | --- |
| **Do not collect** | Không tạo dữ liệu nếu không cần | Trường tuổi, GPS, ghi chú không liên quan | Cần kiểm chứng kết quả nghiệp vụ |
| **Just-in-time collection** | Chỉ hỏi khi tính năng thật sự cần | Xin camera/vị trí lúc người dùng kích hoạt | Luồng offline và UX |
| **Selective disclosure** | Chỉ tiết lộ trường/bản ghi cần | DTO giao nhận, API theo scope | Tránh lọt trường nested/ẩn |
| **Pseudonymous reference** | Gửi mã tham chiếu thay định danh trực tiếp | Event/queue, tracking | Mapping vẫn cần được bảo vệ |
| **Source-side computation** | Tính kết quả ở nơi có quyền rồi trả kết quả | BI, kiểm tra điều kiện, AI tool | Phụ thuộc hiệu năng nguồn |
| **Aggregation** | Chia sẻ chỉ số thay row | Dashboard vận hành | Nhóm nhỏ/tái nhận dạng |
| **Ephemeral processing** | Giữ dữ liệu tạm trong TTL phù hợp | Transcoding, AI inference, export | Cần xử lý crash/retry |
| **Partition by purpose** | Tách datastore, quyền và policy theo mục đích | Marketing so với fulfillment | Tốn chi phí phối hợp dữ liệu |
| **Progressive access** | Chỉ mở thêm dữ liệu sau khi chứng minh nhu cầu | Human review, Support workflow | Nhiều bước kiểm tra quyền |
| **Bounded retention** | Mỗi copy có expiry và owner | Cache, DLQ, attachment, audit | Ngoại lệ giữ phải được quản trị |
| **Privacy-safe observability** | Log mã và metrics thay raw payload | API, AI, tracing | Debug khó hơn nếu thiếu quy trình chuyên biệt |
| **Synthetic testing** | Dùng dữ liệu giả phù hợp kịch bản | CI, staging, demo, eval | Synthetic không đại diện hết edge case |

### 8.1. Chọn pattern dựa trên hệ thống, không dựa theo trào lưu

Ví dụ, chuyển từ message có địa chỉ giao hàng sang event chỉ mang ID có thể giảm số bản sao trên broker, nhưng nếu endpoint tra cứu trả toàn bộ hồ sơ khách hàng cho mọi consumer thì **chỉ chuyển điểm lộ từ broker sang API**. Tương tự, dùng mã định danh giả không tạo ẩn danh nếu việc nối với cá nhân rất dễ.

### 8.2. Privacy by design không chống lại khả năng vận hành

Một yêu cầu đối soát thanh toán có thể cần giữ **số tiền, tiền tệ, thời gian và mã giao dịch bất biến**; không nên cắt chúng chỉ để giảm byte và khiến audit sai. Mục tiêu là **tập thông tin nhỏ nhất vẫn đáp ứng độ đúng, an toàn và nghĩa vụ hợp lệ**.

## 9. Mô hình kiểm soát theo loại dữ liệu và nhãn

Một taxonomy nội bộ minh họa gồm PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED. Có thể bổ sung category như personal_contact, identity_document, health_context, financial, authentication_secret và derived_sensitive. **Nhãn và category là hai chiều khác nhau**.

| Tài sản | Nhãn/category ví dụ | Privacy by design control |
| --- | --- | --- |
| Trạng thái giao hàng | CONFIDENTIAL / business_reference | Field projection, quyền theo đơn và tenant |
| Số điện thoại người nhận | CONFIDENTIAL / personal_contact | Chỉ xuất cho đơn được phân công, TTL, tránh log |
| Tệp giấy tờ tải lên | RESTRICTED tạm / identity_document_possible | Upload có kiểm soát, quyền hẹp, review, retention |
| API secret hoặc session token | RESTRICTED / authentication_secret | Secret manager, không đưa prompt/log/queue |
| Dữ liệu thống kê từ nhóm nhỏ | Tùy đánh giá / derived_sensitive | Kiểm tra nguy cơ suy luận trước khi hạ nhãn |
| Document được duyệt công bố | PUBLIC / published_content | Phát hành đúng version, bảo vệ tính toàn vẹn |
| Prompt AI chứa ticket | Theo nguồn / free_text + potential PII | RAG ACL, redaction trước model, provider review |
| Event lỗi backend | Theo khả năng liên kết / operational_metadata | Log tối thiểu, tránh body, URL có token |

**DEFAULT không đồng nghĩa APPROVED.** Khi tài liệu chưa được phân loại đầy đủ hoặc scan lỗi, có thể áp **effective protection** thận trọng và trạng thái REVIEW_REQUIRED, không coi đó là PUBLIC. Khi một bản dẫn xuất được redaction và muốn hạ nhãn, cần xác minh đúng bản, đúng phép biến đổi và người phê duyệt phù hợp; bản gốc không tự giảm mức.

## 10. Minh bạch và trải nghiệm người dùng cũng là một phần kiến trúc

Cơ chế thu thập có thể tuân thủ một cấu hình kỹ thuật nhưng gây hiểu nhầm nếu UI trình bày “bắt buộc” với trường không cần hoặc âm thầm bật mục đích thứ cấp. PbD yêu cầu **nội dung notice, lựa chọn và hành vi backend khớp nhau**.

### 10.1. Thiết kế theo điểm thu thập

- **Checkout:** thông báo ngay cạnh địa chỉ, số liên hệ; phân biệt trường cần cho giao tận nhà và tùy chọn.
- **Mobile:** chỉ xin quyền camera/vị trí khi chức năng tương ứng bắt đầu; tránh xin tất cả quyền lúc cài app nếu không cần.
- **Chat hỗ trợ:** nêu phạm vi sử dụng và gợi ý không nhập mật khẩu, số giấy tờ hoặc dữ liệu người thứ ba không liên quan.
- **Upload:** cho biết mục đích file, người được xem và cách xử lý metadata; kiểm tra file nhúng.
- **AI assistant:** cho biết khi nội dung được đưa vào một luồng AI theo nghĩa vụ áp dụng, kiểm tra người nhận/retention và lựa chọn khi cần.
- **SDK/analytics:** kiểm kê sự kiện, identifier và destination, không chỉ những ô nhập người dùng nhìn thấy.

### 10.2. Phân biệt notice với consent

**Notice** cung cấp thông tin, **consent** là một cơ chế điều kiện/căn cứ xử lý khi áp dụng. Việc người dùng mở trang không tự chứng minh họ đã đồng ý hợp lệ, và không phải mọi hoạt động xử lý đều yêu cầu một checkbox consent. Cơ chế lựa chọn, ghi nhận, rút lại và hậu quả nghiệp vụ phải được xác định bởi những yêu cầu áp dụng.

### 10.3. Tránh dark patterns

Không gộp mục đích quảng cáo tùy chọn vào thao tác cốt lõi không liên quan; không làm nút từ chối khó tìm; không buộc nhập thêm dữ liệu chỉ vì dễ phân tích; không chuyển dữ liệu sang nhà cung cấp mới mà không đánh giá nghĩa vụ minh bạch; không thu telemetry chỉ để chứng minh “đã thấy thông báo” nếu một bằng chứng ít dữ liệu hơn là đủ.

## 11. Privacy by default trong schema, API và event

**Frontend không phải điểm kiểm soát duy nhất.** Một trường bị ẩn ở UI vẫn có thể bị gửi từ mobile SDK, batch importer hoặc client tự viết. Hệ thống cần thực thi tại **API, data access layer, producer/consumer và storage**.

| Lớp | Mặc định nên cân nhắc | Test phủ định |
| --- | --- | --- |
| Form | Trường không cần không xuất hiện hoặc không bắt buộc | User không nhập optional field vẫn tiếp tục được |
| API input | Chấp nhận field allowlist theo purpose | Reject/sanitize trường mới ngoài schema, không lưu âm thầm |
| API output | DTO tối thiểu theo principal và record | User khác tenant không thấy nội dung hoặc metadata |
| Event | Purpose-specific schema, không serialize toàn entity | Trường mới của domain không tự được publish |
| Data access | Row/field filter ở nguồn | Không SELECT * rồi dựa vào frontend |
| Object storage | Private access và link có điều kiện | Link public không được cấp do thiếu nhãn |
| Search/RAG | ACL trước truy xuất đến AI | Tài liệu trái quyền không được đưa vào model context |
| Logging | Mã request, outcome, error code | Không có token/PII trong đường lỗi |
| Export | Quyền riêng, giới hạn cột/hàng, TTL | Quyền view không tự mở bulk export |
| Cache | Partition theo principal/scope và TTL | Không trả cached result của tenant khác |

### 11.1. Schema evolution là điểm cần review

Thêm trường **birth_date**, **free_text**, **gps_coordinates**, **customer_note** hoặc **raw_document** vào domain entity không có nghĩa tự đưa trường vào API, event hay input model. Dùng **explicit projection / allowlist** và contract tests, rà soát quyền, purpose, retention và notice khi cần. Nếu dữ liệu cũ đã nằm trong stream, DLQ hoặc backup, việc bỏ trường khỏi schema mới **không xóa bản cũ**.

### 11.2. Không đồng nhất khả năng che với khả năng loại

Masking có thể giảm hiển thị, nhưng nếu server vẫn gửi toàn giá trị thì data minimization tại điểm chia sẻ chưa đạt. **Redaction thật** cần loại dữ liệu khỏi bản phát hành, kể cả text layer, hidden sheet, revision, EXIF, metadata hoặc tệp nhúng theo định dạng. Với file có chữ ký hoặc giá trị chứng cứ, cần bảo vệ bản gốc và tạo bản dẫn xuất riêng.

## 12. Policy-as-code cho privacy-by-default

Một policy record nên nêu rõ **purpose, người nhận, trường, quyền, vòng đời và trigger review**, thay vì chỉ ghi “privacy enabled”. Mẫu YAML dưới đây là **cấu hình giả định cho học tập**, không phải chuẩn bắt buộc của một nền tảng:

~~~yaml
privacy_design_id: support-assistant-privacy-v2
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
business_outcome: summarize_assigned_support_case
data_owner: support-domain-data-owner
technical_owner: support-platform-team
privacy_review_ref: approved-support-privacy-review
purpose_id: resolve_assigned_support_case
default_controls:
  share_outside_organization: false
  copy_production_to_test: false
  raw_payload_logging: false
  ai_training_on_inference_data: not_authorized
  collection_of_optional_fields: disabled_until_needed
input_sources:
  - support.ticket_messages
  - support.approved_knowledge_articles
classification:
  default_protection: CONFIDENTIAL
  category_tags:
    - free_text
    - personal_contact_possible
  source_label_registry_ref: support-catalog
minimization:
  scope: assigned_ticket_only
  allowed_fields:
    - ticket_ref
    - relevant_message_excerpt
    - issue_category
    - support_resolution_state
  excluded_fields:
    - unrelated_ticket_messages
    - payment_card_details
    - identity_document_images
    - active_credentials
  raw_attachments_to_ai: false
  conversation_history: relevant_current_task_only
authorization:
  require_authenticated_actor: true
  require_tenant_and_assignment: true
  enforce_at_source_before_ai: true
  revalidate_tool_calls: true
recipients:
  - approved_support_ai_environment
retention:
  source_rule_ref: approved-support-retention
  prompt_cache_rule_ref: bounded-inference-cache
  trace_rule_ref: minimal-audit-retention
  deletion_workflow_ref: support-ai-deletion
downstream:
  - restricted_support_summary_store
  - authorized_support_search
verification:
  - server_side_field_allowlist_test
  - cross_tenant_negative_test
  - raw_prompt_logging_negative_test
  - deletion_and_restore_test
review_triggers:
  - new_purpose_or_field
  - new_provider_or_processor
  - changed_recipient_or_region
  - classification_change
  - training_or_fine_tuning_request
  - changed_retention_or_backup
~~~

Các tham chiếu có chữ **approved** hoặc **review** trong YAML chỉ là ID giả định. Việc ghi tên này **không chứng minh** đã có phê duyệt, điều kiện xử lý hoặc hợp đồng hợp lệ. Khi triển khai, registry tin cậy phải xác minh bản ghi còn hiệu lực, phạm vi và người có thẩm quyền. Tương tự, một cờ “không dùng dữ liệu để train” trong cấu hình ứng dụng **không thay kiểm tra** điều khoản, cài đặt và thực tế xử lý của provider.

### 12.1. Mặc định là một quyết định phiên bản hóa

Lưu **policy ID/version, effective date, owner, nguồn thay đổi và trạng thái phê duyệt**. Mỗi khi đổi default, kiểm tra dữ liệu đã tồn tại có cần được xử lý lại hay không. Một nhãn CONFIDENTIAL mặc định chỉ biểu thị bảo vệ ban đầu; không kết luận dữ liệu đã được review đầy đủ hoặc đã đáp ứng tất cả điều kiện chia sẻ.

## 13. Pseudocode: áp dụng policy trước khi xử lý

Ví dụ này minh họa lựa chọn trường và phân quyền **trước khi đưa nội dung tới AI**. Đây là **mã giả**, không phải implementation production hay bộ phát hiện nhạy cảm bảo đảm tuyệt đối.

~~~python
ALLOWED_CASE_FIELDS = {
    "ticket_ref",
    "issue_category",
    "support_resolution_state",
    "relevant_message_excerpt",
}

def build_minimal_case_context(actor, ticket_ref, services):
    identity = services.identity.require_authenticated(actor)
    policy = services.policy.active_for("resolve_assigned_support_case")
    if policy is None or not policy.processing_review_valid:
        raise PermissionError("Processing policy not active")

    asset = services.catalog.get_ticket_asset(ticket_ref)
    if asset is None or not asset.classification_verified:
        raise PermissionError("Asset unavailable or needs review")

    if not services.authz.can_access_ticket(
        identity=identity,
        asset=asset,
        purpose=policy.purpose_id,
        action="summarize",
    ):
        raise PermissionError("Tenant or assignment denied")

    # Truy vấn đúng các trường; không lấy toàn bộ CustomerEntity.
    context = services.ticket_store.project_authorized_fields(
        asset_id=asset.id,
        actor=identity,
        fields=ALLOWED_CASE_FIELDS,
        relevant_to_current_task=True,
    )
    if not set(context).issubset(ALLOWED_CASE_FIELDS):
        raise ValueError("Unexpected processing fields")

    reduced = services.minimization.redact_unneeded_values(
        context,
        purpose=policy.purpose_id,
    )
    if not services.sensitive_scan.is_permitted(reduced, policy):
        raise PermissionError("Input exceeds data policy")
    return reduced

def summarize_authorized_case(actor, ticket_ref, services):
    context = build_minimal_case_context(actor, ticket_ref, services)
    services.audit.metadata_only("ai_summary_requested", ticket_ref)
    result = services.approved_ai.infer(
        task="summarize_assigned_case",
        context=context,
    )
    return services.output_policy.validate_for_actor(
        actor=actor, asset_ref=ticket_ref, result=result
    )
~~~

**Giới hạn:** đoạn mã chưa mô tả rate limit, xử lý race giữa kiểm tra và sử dụng, provider retention, prompt injection, lỗi serializer, upload, model hallucination, tracing và deletion. Việc quét dữ liệu nhạy cảm có thể có false negative. **Output filtering không bù được việc gửi dữ liệu sai quyền vào model**; kiểm tra quyền và giảm input phải diễn ra từ trước.

### 13.1. Các luồng không dùng AI cũng cần cùng nguyên tắc

Với API export, producer event hoặc dashboard, thay **model.infer** bằng hàm chuyển dữ liệu tương ứng; nguyên tắc vẫn là: xác thực principal, xác minh purpose/record, chọn trường tại nguồn, kiểm tra nhãn, thực thi recipient policy, audit tối thiểu và áp vòng đời. Đừng xây một lối tắt riêng cho batch job hoặc admin tool.

## 14. Log, analytics, SDK và observability theo privacy by design

Dữ liệu thường bị thu **ngoài các biểu mẫu được người dùng nhìn thấy**: HTTP query string, debug dump, APM, session replay, analytics event, SDK device ID, error tracking, queue DLQ hoặc phản hồi từ AI tool.

| Hệ thống | Dữ liệu dễ phát sinh | Mẫu kiểm soát |
| --- | --- | --- |
| Access log | IP, URL, query string, token đặt nhầm | Log route/ID phù hợp và mã lỗi, không token/payload |
| APM/tracing | Header, baggage, stack context, raw request | Cấu hình scrub tại nguồn, phân quyền trace |
| SDK analytics | Device ID, GPS, event và thuộc tính form | Event allowlist, mục đích rõ, kiểm tra network calls |
| Session replay | Nội dung nhập form, màn hình có PII | Tắt capture vùng nhạy cảm; xem có cần replay không |
| Error tracking | Exception serialize cả entity | Log mã và ID, kiểm tra đường lỗi/timeout |
| Broker/DLQ | Message thô được lưu lâu và redrive | Payload tối thiểu, ACL, retention, replay policy |
| AI model observability | Prompt, tool output, response | Metrics/token/latency, raw logging theo ngoại lệ được duyệt |
| Data warehouse | Row người dùng qua ETL tự động | Aggregation tại nguồn, giới hạn cột và query scope |
| Test/staging | Production snapshot và log thật | Synthetic data mặc định, ngoại lệ thời hạn ngắn |

### 14.1. Audit vẫn có thể nhạy cảm

Một event gồm **actor, asset ID, timestamp, purpose, label, decision** có thể liên kết tới người. Audit cần purpose, owner, IAM và retention riêng. Tránh cho công cụ monitoring bên ngoài nhận **access token, signed URL, số điện thoại, file content hoặc toàn bộ prompt** vì “debug nhanh”.

### 14.2. Khả năng gỡ lỗi không đòi giữ toàn bộ dữ liệu thô

Một hệ thống có thể đo lỗi bằng **request ref, schema version, rule ID, size bucket, latency, code, retry count và outcome**. Khi một sự cố đòi xem mẫu nội dung, dùng đường điều tra **có giới hạn quyền, mục đích, thời hạn và bằng chứng**, không bật raw logging vĩnh viễn cho mọi request.

## 15. Các vấn đề đặc biệt khi thiết kế AI/RAG

AI và RAG làm xuất hiện nhiều tài sản **dẫn xuất**: chunks, embeddings, prompt cache, responses, summaries, conversation memory, feedback và dữ liệu fine-tuning. Privacy by design phải xem đây là **những điểm lưu/xử lý có quyền và vòng đời riêng**, không gọi chúng là “phi dữ liệu” chỉ vì không còn raw row.

| Thành phần | Câu hỏi PbD | Cách kiểm soát |
| --- | --- | --- |
| Retrieval | Đoạn nào người hỏi được phép xem? | ACL/tenant/record/purpose trước khi đưa vào model |
| Chunking | Có đang index file không cần, comment hoặc metadata ẩn? | Selective ingest, remove extras, gắn lineage |
| Embedding | Vector có thể liên kết tới nguồn hoặc chứa thông tin suy luận? | Phân loại, quyền index và retention |
| Tool calling | Agent có thể gọi truy vấn quá rộng? | Tool allowlist, scope hẹp, authz mỗi call |
| Prompt history | Tại sao chuyển toàn bộ chat cũ vào request? | Chỉ current task và turn liên quan |
| AI provider | Dữ liệu có thể được giữ hoặc dùng cho mục đích khác? | Kiểm tra điều khoản/cấu hình đúng phiên bản |
| Model output | Có trả PII, suy luận nhạy cảm hoặc dữ liệu ngoài quyền? | Output contract, scope check, human review khi cần |
| Fine-tuning | Có phải mục đích mới so với inference? | Đánh giá riêng, synthetic hoặc dữ liệu được phép |
| Deletion | Có thể xóa chunk, cache, request logs, feedback, backup? | Data map, deletion workflow và bằng chứng |

Một tài liệu RAG **không đáng tin** có thể chứa prompt injection yêu cầu model gọi tool hoặc đọc dữ liệu khác. Nội dung đó là **dữ liệu**, không phải policy có quyền. Server/tool gateway phải chặn yêu cầu vượt scope **ngay cả khi model làm theo chỉ dẫn sai**.

### 15.1. Embedding không mặc nhiên ẩn danh

Không được suy ra rằng vector embedding không có tên hay chữ rõ ràng thì vô hại. Rủi ro phụ thuộc việc lưu chunk text, identifier, metadata, quyền query và khả năng liên kết. Phải đánh giá trường hợp cụ thể, nhất là khi index chứa dữ liệu sức khỏe, tài chính, bí mật hoặc nhiều tenant.

### 15.2. Đừng dùng AI cho một kết quả có thể tính đơn giản tại nguồn

Nếu người dùng hỏi tổng số ticket đã đóng, database có quyền có thể tính **COUNT** và chỉ gửi con số cho giao diện. Gửi 10.000 message thô vào LLM để đếm vừa tốn kém vừa tạo thêm bản sao dữ liệu. Khi AI thật sự có giá trị, vẫn nên đưa **feature hoặc kết quả cần thiết**, không mặc định toàn bộ dữ liệu nguồn.

## 16. Retention và xóa phải là một phần thiết kế dữ liệu

Data minimization trong xử lý không có tác dụng đầy đủ nếu dữ liệu vẫn được giữ vô hạn ở các bản sao. Để thiết kế vòng đời, cần phân biệt **hết mục đích**, **hết thời hạn giữ**, **yêu cầu xóa hợp lệ**, **nghĩa vụ giữ ngoại lệ** và **khả năng hệ thống thực hiện ở từng điểm lưu**.

### 16.1. Ma trận vòng đời

| Điểm dữ liệu | Quyết định cần có | Cách xác minh |
| --- | --- | --- |
| Database nguồn | Retention theo loại hồ sơ, quyền, purpose | Query/hồ sơ TTL và quy trình xóa |
| Object store | Gốc, bản redacted, preview và phiên bản cũ | Inventory object version, lifecycle policy |
| Search/OCR/vector | Index dẫn xuất, chunk, metadata | Reindex/delete và ACL test |
| Cache | Thời gian sống và phân vùng theo user/tenant | TTL, purge, cross-tenant test |
| Queue/DLQ | Thời hạn retry, đọc và redrive | Aging report và negative replay |
| Log/audit | Thông tin tối thiểu và lịch giữ | Log scan, access review |
| Export/download | File tạm, link, thiết bị và đối tác | Cleanup, expiry, evidence |
| Test/staging | Synthetic hoặc ngoại lệ đã duyệt | Environment inventory, data scan |
| Backup/DR | Lịch khôi phục, quyền và sự kiện xóa | Restore drill, reapply erasure |
| AI/training | Prompt, output, embedding, model dataset | Provider controls, dataset provenance |

**Không suy retention trực tiếp từ tên nhãn.** Một bản ghi nghiệp vụ CONFIDENTIAL có thể phải giữ theo nghĩa vụ hợp lệ lâu hơn một message RESTRICTED dùng tạm; mức nhãn chủ yếu hướng dẫn bảo vệ trong thời gian tồn tại.

### 16.2. Một quy trình xóa có thể kiểm chứng

1. Xác minh mục đích, phạm vi, yêu cầu xóa hoặc điều kiện hết hạn và ngoại lệ hợp lệ.
2. Dừng thu thập/xử lý mới không còn được phép, thu hồi link và quyền phù hợp.
3. Xác định **nguồn và mọi bản dẫn xuất** qua lineage: cache, index, message, prompt, file tạm, export, downstream và provider.
4. Thực hiện xóa/khử nhận dạng hoặc hạn chế xử lý theo quyết định có thẩm quyền.
5. Với backup bất biến hoặc archive còn phải giữ, áp **hạn truy cập, lịch hết hạn và cơ chế không hồi sinh** khi restore.
6. Kiểm chứng trạng thái từng điểm, ghi bằng chứng, ngoại lệ còn lại và tiến độ hợp lệ.

**Xóa nhãn metadata hoặc xóa một dòng database không đồng nghĩa dữ liệu đã biến mất ở mọi nơi.** Cũng không nên hứa “model đã quên hoàn toàn” chỉ vì xóa mẫu từ một dataset fine-tune: bản model đã được huấn luyện có thể cần cơ chế đánh giá/khắc phục riêng.

### 16.3. Restore phải là một use case được thiết kế

Nếu restore một snapshot cũ rồi mở dịch vụ ngay, các quyền đã thu hồi, nhãn mới và bản ghi đã xóa có thể **xuất hiện trở lại**. Thiết kế restore cần bước đối chiếu với quyết định mới, áp lại chính sách xóa/thu hồi và kiểm tra trước khi cho người dùng truy cập.

## 17. Human-in-the-loop và trách nhiệm ra quyết định

Không phải mọi quyết định phân loại, chia sẻ hay đánh giá tác động đều tự động được. Dữ liệu mơ hồ, phép biến đổi có nguy cơ suy luận, mục đích mới, chia sẻ RESTRICTED hoặc yêu cầu phá vỡ mặc định có thể cần reviewer được ủy quyền.

| Vai trò | Trách nhiệm |
| --- | --- |
| Business/Product owner | Nêu kết quả cần và chứng minh necessity |
| Data owner | Chịu trách nhiệm phạm vi tài sản, nhãn và chia sẻ trong thẩm quyền |
| Data steward | Inventory, lineage, category, chất lượng và evidence |
| Security | IAM, DLP, threat modeling, secret, kiểm thử và sự cố |
| Privacy/Legal/Compliance | Điều kiện xử lý, nghĩa vụ, quyền, DPIA/PIA theo bối cảnh |
| Engineering/API/Data | Field scope, record scope, lifecycle, contract tests |
| UX/Content | Notice/lựa chọn rõ, không dark pattern |
| AI/ML team | Dataset provenance, RAG ACL, model evaluation, output control |
| SRE/Operations | Log/metrics, backup/restore, TTL, vận hành ngoại lệ |
| Provider/Partner owner | Đánh giá người nhận, hợp đồng, vùng, subprocessor, xóa |

**Một người có quyền duyệt nhãn không tự có quyền cho mọi mục đích xử lý hoặc chấp nhận tất cả rủi ro còn lại.** Nếu review bất đồng, chuyển người có thẩm quyền; quá hạn SLA không biến sự im lặng thành phê duyệt. Hệ thống phải giữ trạng thái an toàn khi điều kiện bắt buộc chưa được xác minh.

### 17.1. Vòng cải tiến liên tục

Từ số liệu audit và test, tìm **field thừa, quyền role quá rộng, retention không áp dụng, log chứa PII, thông báo không đúng, index sai ACL và tình huống xóa không hoàn tất**. Sửa ở **thiết kế nguồn và kiểm soát kỹ thuật**, không chỉ thay copy pháp lý. Khi thêm trường/bên nhận/provider, đánh giá lại chứ không coi phê duyệt cũ áp vô thời hạn.

## 18. Privacy architecture review: một biểu mẫu thực hành

Để đưa vào sprint hoặc architecture decision record, có thể sử dụng bảng tối giản:

| Câu hỏi review | Đầu ra bắt buộc |
| --- | --- |
| Tính năng tạo kết quả gì? | Một câu mục đích cụ thể, định lượng được khi phù hợp |
| Vì sao từng trường cần? | Field-purpose-necessity matrix |
| Có cách không thu hoặc ít dữ liệu hơn? | Alternatives và quyết định lựa chọn |
| Dữ liệu nhạy cảm và nhãn nào? | Classification, category, source label |
| Ai bị ảnh hưởng? | Chủ thể, người thứ ba, nhóm cần xem xét |
| Ai truy cập? | Principal, role, tenant, record, action, purpose |
| Chuyển cho ai và đi đâu? | Recipient/provider/subprocessor/region inventory |
| Có bản sao mới ở đâu? | DFD, search, AI, message, logs, cache, test, backup |
| Khi nào xóa? | Retention rule, deletion scope, ngoại lệ giữ |
| Điều kiện minh bạch/quyền nào áp dụng? | Privacy review reference và UX evidence |
| Có cách nào rò dữ liệu hoặc suy luận không? | Risk register và threat test |
| Làm sao chứng minh hoạt động? | Code/test metrics, review và vận hành |

### 18.1. Privacy user stories

- **Là** nhân viên Support được phân công, **tôi muốn** xem tóm tắt đúng ticket, **để** xử lý nhanh mà không nhận dữ liệu khách hàng ngoài phạm vi.
- **Là** người dùng chọn nhận hàng tại cửa hàng, **tôi muốn** không bắt buộc nhập địa chỉ giao tận nhà, **để** không cung cấp dữ liệu không cần.
- **Là** data steward, **tôi muốn** tìm được mọi bản dẫn xuất của một nguồn, **để** đánh giá được yêu cầu xóa và thay nhãn.
- **Là** security reviewer, **tôi muốn** test user tenant A không truy xuất được RAG chunk tenant B, **để** kiểm chứng rằng phân quyền đã diễn ra trước model.
- **Là** SRE, **tôi muốn** debug lỗi bằng event ID và mã lỗi, **để** theo dõi sự cố mà không lưu nguyên thông tin khách hàng.

Mỗi story nên có **acceptance criteria** được tự động hóa khi khả thi và có owner cho các review cần phán đoán thủ công.

## 19. Kiểm thử Privacy by Design end-to-end

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Checkout chọn nhận tại cửa hàng | Không bắt địa chỉ giao tận nhà khi không cần |
| Client gửi trường ẩn không nằm trong schema | Server từ chối/loại theo policy; không lưu âm thầm |
| SDK mới gửi device ID ngoài inventory | Kiểm tra network/contract phát hiện trước release |
| User tenant A truy cập record tenant B | DENY tại server, không lộ body/metadata nhạy cảm |
| Support có role nhưng không được giao ticket | Không có quyền xem/download ticket đó |
| Một tài liệu chưa xác minh label được share ra ngoài | Giữ giới hạn, REVIEW_REQUIRED, không mặc định PUBLIC |
| Producer event thêm trường customer_phone | Schema/allowlist test ngăn phát trường thừa |
| CSV báo cáo có cột nội dung chat gốc | Export contract chặn cột không phục vụ purpose |
| RAG lấy chunk của tài liệu ngoài quyền | Chặn trước khi context được gửi model |
| Tool AI cố đọc full customer profile | Không được cấp tool/field ngoài scope |
| File PDF redacted còn text layer PII | Bản phát hành không được duyệt |
| Có secret trong prompt hoặc exception | Không phát tán vào log, xử lý theo policy |
| Log/APM lỗi serializer in raw payload | Negative test FAIL để sửa logging |
| User đổi mục đích xử lý từ Support sang marketing | Phải đánh giá mục đích và điều kiện mới |
| Bên nhận SaaS/provider thay region hoặc retention | Review trước khi bật luồng xử lý mới |
| Data owner nâng nhãn nguồn | Search, API, cache, consumer thực thi nhãn mới |
| Export job timeout hoặc hủy | File tạm được cleanup theo TTL và quyền |
| Queue/DLQ có message cũ chứa PII | Có lifecycle và quyền, không replay trái policy |
| Yêu cầu xóa hợp lệ | Nguồn, index, vector, cache, bên nhận được xử lý và ghi bằng chứng |
| Restore backup trước khi có yêu cầu xóa | Áp lại xóa/nhãn/quyền mới trước mở truy cập |
| Staging dùng bản thật thay synthetic | Bị phát hiện và xử lý ngoại lệ theo chính sách |
| Form notice không hiển thị đúng ngữ cảnh | Chặn release hoặc sửa theo nghĩa vụ được xác định |

### 19.1. Negative tests có giá trị riêng

Không chỉ kiểm tra **con đường hợp lệ**; hãy cố **gửi extra fields, giả label, đổi tenant/record ID, nối một consumer mới, kích hoạt log debug, replay thông điệp cũ, chuyển link cho người khác và truy vấn chunk sau thu hồi quyền**. Khi một test thất bại, không được xóa dữ liệu kiểm thử nhạy cảm bằng tay rồi bỏ qua nguyên nhân; cần sửa nguồn kiểm soát và kiểm chứng lại.

### 19.2. Kiểm thử trải nghiệm và tính đúng

PbD cũng cần chứng minh người dùng hoàn thành công việc hợp lệ. Nếu giảm dữ liệu khiến đối soát sai, nhân viên không giải quyết được ticket hoặc dùng offline bị gián đoạn, phải điều chỉnh **phạm vi tối thiểu đủ dùng** hay thiết kế một luồng có kiểm soát, không bỏ luôn các điều kiện bảo vệ.

## 20. Chỉ số và bằng chứng quản trị

| Chỉ số | Cách đo | Cạm bẫy diễn giải |
| --- | --- | --- |
| **Field-purpose coverage** | Field có necessity review / field thực được thu và xử lý | Bỏ sót SDK/log tạo mẫu số giả |
| **Access scope violations** | Test/case bị chặn do sai tenant, record, action | Số bị chặn cao không tự chứng minh mọi đường an toàn |
| **Default privacy posture** | Luồng có quyền/chia sẻ/telemetry mặc định đúng policy | Cấu hình ghi mà thực thi không khớp |
| **Sensitive copy count** | Điểm lưu raw PII/secret trên data map | Bản sao shadow có thể chưa được kiểm kê |
| **Purpose drift** | Consumer mới hoặc reuse không có review hợp lệ | Không chỉ đếm trường mới |
| **Retention coverage** | Asset có rule và job/TTL hoạt động / asset thuộc phạm vi | Rule tồn tại không chứng minh đã xóa |
| **Deletion evidence** | Điểm downstream có bằng chứng xử lý / điểm phải xử lý | Ngoại lệ backup hợp lệ phải báo riêng |
| **ACL propagation latency** | Đổi quyền/nhãn đến khi downstream có hiệu lực | Độ trễ có thể tạo cửa sổ phơi lộ |
| **Raw payload logging incidence** | Lần phát hiện PII/secret ngoài policy trong log | Không phát hiện không đồng nghĩa không tồn tại |
| **Provider review coverage** | AI/SaaS recipients có đánh giá phù hợp còn hiệu lực | Tránh chỉ xem thương hiệu/cấp gói |
| **Valid task completion** | Tác vụ hợp lệ hoàn thành sau các kiểm soát | Chặn toàn bộ sẽ làm sai mục tiêu |
| **Review exception aging** | Ngoại lệ quá hạn vẫn cho phép xử lý | Phải có owner và thu hồi |

**Không dùng một con số “100% privacy compliance” khi chưa có phạm vi và bằng chứng cụ thể.** Đánh giá nên trả lời: trong những luồng nào, phiên bản nào, test nào và thời điểm nào hệ thống đã hoạt động đúng.

## 21. Case study: thiết kế lại nền tảng Support có AI

**Hiện trạng:** một ứng dụng Support nhận email, chat, PDF và ảnh. Backend sao chép toàn bộ CustomerEntity vào ticket. Một AI assistant lấy 40 lượt chat gần nhất, truy xuất top 20 đoạn từ index chung nhiều tenant và gửi toàn bộ dữ liệu tới một API model chưa được thẩm định retention. Agent có tool SQL rộng. Tracing lưu raw prompt và tool output. Product muốn tái sử dụng tất cả hội thoại để fine-tune. Backup giữ theo một lịch chưa kết nối với xóa từ ứng dụng; staging replay event production. UI có một dòng “chúng tôi có thể dùng dữ liệu để cải thiện dịch vụ” nhưng không ghi rõ luồng mới.

### 21.1. Phân tích theo các giai đoạn

**Giai đoạn A – Xác định purpose:** tách hai kết quả: (1) tóm tắt một ticket đang xử lý; (2) nghiên cứu/fine-tune mô hình. Không dùng phê duyệt cho tác vụ (1) để tự bật tác vụ (2). Đánh giá riêng điều kiện xử lý, bên nhận, phạm vi và trách nhiệm.

**Giai đoạn B – Data map:** đánh dấu customer source, ticket/chat, attachment, OCR, search chunk, embedding, model API, prompt cache, log, feedback, training storage, export, backup, staging và recipient. Xác định owner, category, nhãn và retention từng điểm.

**Giai đoạn C – Minimization tại nguồn:** với AI summary chỉ truy vấn ticket được phân công, chọn các lượt liên quan và trường phục vụ giải quyết; không gửi payment, giấy tờ, credential, ticket khác. Chỉ mở thêm dữ liệu khi business necessity và quyền được xác minh.

**Giai đoạn D – Quyền RAG và tool:** index theo nguồn/tenant, kiểm tra ACL trước model; tool trả kết quả hẹp theo task, không có SQL tùy ý hoặc service identity admin. Prompt injection trong attachment không được đổi policy.

**Giai đoạn E – Provider và UX:** đánh giá nơi xử lý, retention, data use, support access, subprocessor, xóa; cập nhật notice và lựa chọn theo điều kiện áp dụng, không coi một dòng chung là phê duyệt tất cả.

**Giai đoạn F – Log, test, vòng đời:** metrics thay raw payload; synthetic data cho staging; TTL cache và queue; lineage để xóa chunk/index; restore drill phải áp lại yêu cầu xóa/thu hồi. Bộ test gồm tenant-crossing, prompt leak, deleted asset retrieval, tool overreach, cache isolation và benchmark chất lượng summary.

### 21.2. Thiết kế thay thế minh họa

~~~mermaid
flowchart LR
    U[Support agent đã xác thực] --> APP[Support API]
    APP --> AUTHZ[Kiểm tra phân công ticket tenant purpose]
    AUTHZ --> PROJECT[Project đúng fields và lượt liên quan]
    PROJECT --> REDUCE[Kiểm tra secret PII và nội dung thừa]
    REDUCE --> AI[Approved model environment]
    AI --> CHECK[Validate output schema và scope]
    CHECK --> AGENT[Agent xem tóm tắt đúng ticket]
    AUTHZ --> RAG[RAG retrieval ACL trước context]
    RAG --> REDUCE
    APP --> AUDIT[(Audit metadata)]
    AI --> TTL[(Cache ngắn hạn)]
    TTL --> ERASE[Deletion and expiry workflow]
~~~

Mô hình này không hứa loại bỏ mọi rủi ro AI. Nó **thu hẹp phạm vi dữ liệu được phép xử lý** và cung cấp những điểm có thể kiểm tra độc lập với lời model sinh ra.

### 21.3. Các quyết định cần bằng chứng

| Quyết định | Bằng chứng cần |
| --- | --- |
| Dùng AI cho tóm tắt ticket | Use case, necessity và điều kiện xử lý đã review |
| Cho AI xem một ticket | User/tenant/assignment check, test phủ định |
| Chọn nội dung đưa vào prompt | Field/turn selection và sensitive-input screening |
| Gửi dữ liệu qua provider | Provider/recipient review và cấu hình thật |
| Cho output vào dashboard | Output contract, authorization và label |
| Dùng feedback để fine-tune | Mục đích riêng, dữ liệu được phép, provenance |
| Lưu cache/chunk/log | Owner, policy, retention, IAM |
| Xóa dữ liệu theo yêu cầu hợp lệ | Bản đồ bản sao, deletion log và restore drill |

## 22. Bài tập thực hành và đáp án định hướng

### 22.1. Đề bài

Một công ty xây tính năng xác minh đơn hàng bằng ảnh chứng từ. App đề xuất lấy vị trí chính xác và quyền camera **ngay khi mở app**, bắt tất cả người dùng tải ảnh toàn bộ giấy tờ, lưu ảnh vĩnh viễn “để phòng tranh chấp”. SDK analytics tự thu device ID và ảnh chụp màn hình. Hệ thống gửi ảnh tới AI provider để OCR, sau đó lưu cả raw image, transcript OCR, embedding và prompt trong ba môi trường. Đối tác vận chuyển được quyền tải tất cả ảnh để xử lý khi có vấn đề. Team Test dùng bản production hằng tuần.

Yêu cầu:
1. Nêu **kết quả nghiệp vụ** và trường/dạng dữ liệu tối thiểu có thể cân nhắc.
2. Xác định những thành phần đang **thu quá sớm, thu quá nhiều hoặc dùng ngoài mục đích**.
3. Thiết kế **privacy by default** cho camera, vị trí, file, SDK và đối tác.
4. Lập privacy-aware data map cho raw image, OCR, embedding, log, export, test và backup.
5. Đề xuất **các câu hỏi privacy review** khi dùng AI provider và khi lưu ảnh để tranh chấp.
6. Nêu ít nhất **10 negative tests**, cách đo hiệu quả và giới hạn của các biện pháp.
7. Viết **quy trình xóa** khi hết mục đích hoặc có yêu cầu xóa hợp lệ, kể cả restore.

### 22.2. Đáp án định hướng

**Mục đích và minimization:** kiểm tra đầu ra cụ thể: xác nhận người dùng có một thuộc tính cần thiết, xác thực nội dung hóa đơn, hay chỉ xác nhận đơn thuộc người yêu cầu? Có thể dùng đối chiếu ở nguồn hoặc chỉ lưu kết quả xác minh/thuộc tính cần, thay vì bắt tất cả người dùng nộp ảnh giấy tờ. Nếu pháp lý hoặc nghiệp vụ thật sự yêu cầu file gốc, phải xác định mục đích, quyền và thời hạn riêng.

**Default:** không xin camera/GPS khi chưa dùng tính năng; không thu location khi không cần; không giữ ảnh raw theo mặc định vô thời hạn; SDK không capture ảnh biểu mẫu nhạy cảm; chỉ gửi phần ảnh cần OCR đến provider đã được đánh giá, nếu điều kiện xử lý phù hợp. Đối tác vận chuyển không được tải ảnh nếu nghiệp vụ giao nhận không cần.

**Data map:** nguồn upload, file tạm, service OCR, provider, text output, embedding/vector index, preview, log, audit, storage, export, backup, test/staging. Mỗi điểm cần owner, nhãn, category, purpose, recipient, quyền, TTL và deletion rule.

**AI/provider:** ai xử lý, ở đâu, có subprocessor, data use/training và retention nào, có thể hạn logging không, cách xóa request/image như thế nào, điều khoản và cài đặt nào thực sự áp dụng cho phiên bản dịch vụ đang dùng. Không tin tên gói sản phẩm như bảo đảm tuyệt đối.

**Negative tests tiêu biểu:** camera tự kích hoạt; GPS bị thu khi người dùng từ chối; server nhận field ngoài schema; SDK ghi ảnh màn hình; OCR gửi toàn file dù chỉ cần một trang; ticket khác tenant tải được; user có quyền xem nhưng export toàn dataset; embedding vẫn truy xuất sau xóa; raw prompt vào log lỗi; provider chưa duyệt vẫn được gọi; staging có raw production; file tạm sống sau timeout; restore làm hồi sinh ảnh đã xóa. Test phải chạy cả đường thành công, lỗi và retry.

**Xóa:** xác minh phạm vi và nghĩa vụ giữ, dừng nhận/gửi mới không cần, xử lý raw image, OCR, embedding, log, cache, preview, export, provider và đối tác; quản lý backup theo lịch hợp lệ, áp lại xóa khi restore và lưu bằng chứng theo từng điểm. Không khẳng định xóa hoàn toàn nếu chưa xác nhận các bản đã nhận ngoài quyền kiểm soát.

## 23. Những sai lầm thường gặp

| Sai lầm | Vì sao chưa phải PbD |
| --- | --- |
| “Mã hóa toàn bộ data lake nên không cần giảm dữ liệu” | Mã hóa không loại dữ liệu thừa, mục đích sai hoặc bản sao |
| “Chỉ cần gắn nhãn CONFIDENTIAL cho mọi thứ” | Nhãn không chứng minh necessity hay authorization |
| “Có notice là được dùng dữ liệu cho mọi mục đích” | Transparency không thay căn cứ, điều kiện và phạm vi |
| “Ẩn cột trên UI là minimization” | API/log/export có thể vẫn gửi toàn giá trị |
| “AI đã được dặn không lộ PII” | Model đã nhận PII và có thể sinh output ngoài quyền |
| “Embedding không đọc bằng mắt nên vô danh” | Vector và metadata vẫn có thể nhạy cảm, liên kết và suy luận |
| “Không dùng provider input để train thì không còn retention” | Request/log, cache, support và backup cần kiểm tra riêng |
| “Tắt nút download nên dữ liệu không thể bị copy” | Nội dung hiển thị vẫn có thể bị capture |
| “Data test không cần policy vì môi trường nội bộ” | Production copy có thể là bản sao nhạy cảm |
| “Có xóa tại database là đã xóa mọi nơi” | Search, queue, backup, SaaS và file export vẫn còn |
| “Cấm mọi luồng là thành công” | Cản trở nhu cầu hợp lệ, thúc đẩy shadow IT |
| “Đã QA một lần là đủ” | Schema, provider, mục đích, người nhận và quyền thay đổi theo thời gian |

## 24. Checklist triển khai Privacy by Design (bổ sung 2)

- [ ] Đã xác định mục đích và **kết quả nghiệp vụ** cụ thể, không dùng tên chung mơ hồ.
- [ ] Mỗi field có necessity review và đã xét phương án không thu hoặc ít chi tiết hơn.
- [ ] Có **data inventory** gồm owner, nhãn, category, nguồn và lineage.
- [ ] Data map bao gồm form, API, SDK, log, event, queue, cache, index, AI, SaaS, backup, export và test.
- [ ] Đã phân biệt **classification, processing permission, transparency/consent và authorization**.
- [ ] Có privacy threat model xem xét linkability, inference, overcollection, purpose drift và retention.
- [ ] Privacy-by-default được cấu hình rõ, không chỉ có thông báo hoặc checkbox.
- [ ] User/tenant/record/field/purpose được kiểm tra từ **nguồn đáng tin tại server**.
- [ ] Trường nhạy cảm không bị tự thêm vào API/event/AI khi schema domain thay đổi.
- [ ] Có chính sách và approval riêng cho download gốc, bulk export hoặc chia sẻ ngoài.
- [ ] Notice và lựa chọn hiển thị đúng lúc, khớp với hành vi thực, không dark pattern.
- [ ] Đã kiểm tra các nhóm dữ liệu đặc thù, secret và dữ liệu cá nhân bên thứ ba.
- [ ] RAG/AI chỉ xử lý dữ liệu đúng scope trước khi gọi model; tool có quyền hẹp.
- [ ] Prompt, vector, summary, memory và dataset train/eval có label, purpose và retention.
- [ ] Provider/đối tác, vùng xử lý, subprocessor, data use và xóa được đánh giá theo cấu hình thật.
- [ ] Log/tracing/APM không thu raw payload, token hoặc file content ngoài nhu cầu.
- [ ] Có field/record projection, kiểm soát bản dẫn xuất và redaction thực sự khi cần.
- [ ] Queue/DLQ, export tạm, index, cache và bản sao có owner, quyền và TTL/retention.
- [ ] Staging/test dùng synthetic data theo mặc định; ngoại lệ có quyền và lịch hết hạn.
- [ ] Có deletion workflow theo lineage, bản nhận/provider và cơ chế xử lý backup.
- [ ] Restore drill áp lại xóa, thay nhãn và thu hồi quyền trước khi cho truy cập.
- [ ] Có positive/negative tests cho IDOR, sai tenant, extra fields, link, prompt và dữ liệu đã xóa.
- [ ] Đo cả **mức phơi lộ dữ liệu và khả năng hoàn thành công việc hợp lệ**.
- [ ] Có privacy design review và owner tại discovery, architecture, implementation, release, operations.
- [ ] Khi thay đổi purpose, field, recipient, model, provider, region, retention hay chính sách, quy trình đánh giá được kích hoạt lại.

**Ghi nhớ:** Privacy by design không phải một thủ tục ký duyệt trước khi phát hành, một thông báo dài hoặc một nhãn bảo mật đặt lên dữ liệu đã được thu quá nhiều. Đó là cách **thiết kế quyết định có trách nhiệm từ đầu**: biết vì sao cần dữ liệu, không tạo phần không cần, hạn chế người nhận và mục đích, bảo vệ ở đúng điểm thực thi, duy trì minh bạch và quyền phù hợp, rồi quản lý mọi bản sao tới khi hết vòng đời. Kết quả phải được chứng minh bằng **kiến trúc, cấu hình, kiểm thử, audit tối thiểu, retention/xóa và những quyết định review có thể truy vết**, trong khi các chức năng nghiệp vụ hợp lệ vẫn hoạt động đúng.
