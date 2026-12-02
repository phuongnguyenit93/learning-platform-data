# Quyết định tự xử lý, chuyển cấp hay tuyên bố sự cố

> **Mô-đun:** DEVOPS_INCIDENT_MANAGEMENT  
> **Chương:** Tiếp nhận và đánh giá

Khi một cảnh báo đã được xác minh là có triệu chứng thực tế, người trực cần quyết định cách tổ chức phản ứng. Có vấn đề có thể xử lý theo runbook trong phạm vi một dịch vụ; có vấn đề cần gọi thêm chuyên gia hoặc người có quyền; và có vấn đề đòi hỏi tuyên bố sự cố để nhiều nhóm cùng làm việc dưới một cơ chế điều phối thống nhất.

Ba lựa chọn này liên quan nhưng không đồng nghĩa. **Tự xử lý** nói về phạm vi hành động mà người trực có thể thực hiện an toàn. **Chuyển cấp** đưa vấn đề tới người có chuyên môn, quyền hạn hoặc trách nhiệm phù hợp. **Tuyên bố sự cố** kích hoạt cơ chế phối hợp và quản trị sự cố theo chính sách của tổ chức. Một tình huống có thể cần chuyển cấp và tuyên bố sự cố cùng lúc.

Bài học thuộc năng lực quản lý sự cố dịch vụ: phát hiện, đánh giá ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Mục tiêu ở đây là chọn đúng cơ chế phản ứng dựa trên tác động, rủi ro và bằng chứng hiện có.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt tự xử lý, chuyển cấp kỹ thuật/vận hành và tuyên bố sự cố.
2. Đánh giá tác động, phạm vi, xu hướng, độ bất định và rủi ro của hành động dự kiến.
3. Áp dụng runbook và giới hạn thẩm quyền để quyết định việc nào có thể xử lý tại chỗ.
4. Nhận biết các dấu hiệu cần gọi hỗ trợ hoặc huy động Incident Commander sớm.
5. Tuyên bố sự cố theo tiêu chí nội bộ, cung cấp dữ kiện tối thiểu và tránh trì hoãn vì chưa biết nguyên nhân gốc rễ.
6. Ghi lại quyết định, người chịu trách nhiệm, thời hạn xem xét lại và điều kiện chuyển sang mức phản ứng cao hơn.

## 2. Phân biệt ba cơ chế phản ứng

| Cơ chế | Mục đích | Khi phù hợp | Đầu ra cần có |
|---|---|---|---|
| **Tự xử lý (self-handle)** | Khôi phục hoặc kiểm soát vấn đề trong phạm vi năng lực và quyền hạn hiện tại | Phạm vi hẹp, tác động thấp/đã kiểm soát, nguyên nhân hoặc quy trình quen thuộc, runbook rõ và hành động có thể đảo ngược | Owner, bước runbook, mốc kiểm tra, kết quả và điều kiện dừng |
| **Chuyển cấp (escalate)** | Đưa vấn đề tới người có chuyên môn, quyền truy cập hoặc quyền quyết định phù hợp | Vượt khả năng người trực, cần owner khác, chưa rõ phạm vi, runbook không hiệu quả, rủi ro cao hoặc có dấu hiệu lan rộng | Người/nhóm nhận, lý do, bằng chứng, yêu cầu hỗ trợ và xác nhận tiếp nhận |
| **Tuyên bố sự cố (declare incident)** | Kích hoạt cơ chế điều phối chính thức để phối hợp nhiều người/nhóm và quản lý tác động | Đạt tiêu chí incident của tổ chức hoặc cần một đầu mối điều phối, truyền thông và quyết định thống nhất | Incident ID, mức độ ban đầu, Incident Commander hoặc người điều phối, kênh liên lạc và nhịp cập nhật |

**Chuyển cấp không tự động đồng nghĩa với tuyên bố sự cố.** Ví dụ, một lỗi chứng chỉ chỉ ảnh hưởng môi trường staging có thể cần đội nền tảng hỗ trợ nhưng chưa cần mở quy trình incident production. Ngược lại, một giao dịch thanh toán diện rộng có thể cần tuyên bố sự cố ngay cả khi đội trực đã xác định được service owner và đang chạy một bước runbook quen thuộc.

**Tuyên bố sự cố không phải kết luận về nguyên nhân.** Đó là quyết định tổ chức phản ứng theo mức tác động và nhu cầu phối hợp. Có thể tuyên bố incident khi nguyên nhân chưa rõ, miễn là có cơ sở về ảnh hưởng hoặc rủi ro.

## 3. Nguyên tắc ra quyết định

### 3.1 Ưu tiên an toàn của người dùng và dữ liệu

Đánh giá hành trình người dùng, dữ liệu có nguy cơ mất/sai lệch, giao dịch đang xử lý và khả năng lan rộng. Nếu có dấu hiệu xâm phạm bảo mật, lộ dữ liệu hoặc sai lệch tính toàn vẹn dữ liệu, cần kích hoạt quy trình chuyên trách tương ứng và báo người có trách nhiệm ngay. Không tự thực hiện thao tác có thể phá hủy bằng chứng hoặc làm tăng phạm vi ảnh hưởng.

### 3.2 Không đợi biết root cause mới huy động

Trong giai đoạn đầu, chỉ cần biết triệu chứng và tác động đủ để chọn cách phản ứng. Ví dụ, khách hàng không thể hoàn tất checkout trên production là lý do để huy động theo tiêu chí nội bộ, dù chưa biết lỗi nằm ở checkout, payment adapter hay nhà cung cấp ngoài.

### 3.3 Chọn hành động tương xứng với bằng chứng và rủi ro

Một thao tác quen thuộc vẫn có thể nguy hiểm nếu áp dụng sai cluster, sai region hoặc sai phiên bản. Đánh giá cả hậu quả nếu hành động đúng và hậu quả nếu hành động sai. Nếu thiếu thông tin cần thiết để xác định phạm vi, hãy dừng thao tác có tác động lớn và chuyển cấp.

### 3.4 Tạo đường nâng mức phản ứng rõ ràng

Tự xử lý luôn cần owner, mốc xem xét lại và điều kiện dừng. Nếu không đạt kết quả dự kiến, tác động tăng hoặc vượt thời hạn theo runbook, chuyển cấp. Không để một vấn đề ở trạng thái “đang theo dõi” vô thời hạn.

### 3.5 Ghi quyết định như một giả định có thể cập nhật

Mức độ ảnh hưởng và độ tin cậy thường thay đổi khi có thêm dữ liệu. Ghi rõ điều gì đã biết, điều gì đang giả định và điều kiện nào sẽ làm thay đổi quyết định. Không xem đánh giá ban đầu là cam kết cố định.

## 4. Các yếu tố cần cân nhắc

Dùng các yếu tố dưới đây như một khung đánh giá. Ma trận severity, ngưỡng thông báo, thời gian escalation và quyền quyết định thực tế phải theo chính sách/runbook của tổ chức.

| Yếu tố | Câu hỏi cần trả lời | Dấu hiệu cần nâng mức phản ứng |
|---|---|---|
| Ảnh hưởng người dùng | Hành trình nào hỏng? Có khách hàng thực bị chặn không? | Hành trình quan trọng không dùng được hoặc lỗi tăng nhanh |
| Phạm vi | Một instance, một service, một region hay nhiều hệ thống? | Nhiều service/region/tenant cùng bị ảnh hưởng |
| Mức độ nghiêm trọng | Có vi phạm SLO, mất doanh thu, mất dữ liệu hoặc rủi ro an toàn không? | Tác động nghiêm trọng hoặc có thể lan rộng |
| Xu hướng | Tình hình ổn định, giảm hay xấu đi? | Lỗi/latency tăng liên tục, backlog tích lũy hoặc tài nguyên cạn dần |
| Độ chắc chắn | Bằng chứng độc lập có xác nhận triệu chứng không? | Bất định cao trong khi hậu quả tiềm tàng lớn |
| Khả năng tự xử lý | Có runbook được phê duyệt và người trực đủ năng lực không? | Không có hướng dẫn, thiếu kỹ năng hoặc cần quyền đặc biệt |
| Khả năng đảo ngược | Có thể rollback hoặc dừng thao tác an toàn không? | Hành động khó đảo ngược hoặc có thể làm mất dữ liệu |
| Nhu cầu phối hợp | Có cần nhiều nhóm, nhà cung cấp hoặc người quyết định không? | Nhiều nhóm cùng hành động, ưu tiên xung đột hoặc cần điều phối tập trung |
| Tuân thủ/bảo mật | Có dấu hiệu lộ dữ liệu, truy cập trái phép hoặc nghĩa vụ báo cáo không? | Cần đội security, privacy, legal hoặc lãnh đạo tham gia theo chính sách |

Không cần chờ mọi ô được điền mới hành động. Nếu một dấu hiệu nghiêm trọng xuất hiện, hãy dùng quy tắc escalation tương ứng và bổ sung dữ kiện song song.

## 5. Khung quyết định nhanh

~~~mermaid
flowchart TD
    A["Đã tiếp nhận và xác minh triệu chứng"] --> B["Đánh giá tác động, phạm vi, xu hướng và rủi ro"]
    B --> C{"Có đạt tiêu chí tuyên bố incident của tổ chức?"}
    C -- "Có" --> D["Tuyên bố incident; chỉ định điều phối và mở kênh"]
    C -- "Chưa / chưa rõ" --> E{"Có vượt năng lực, quyền hạn hoặc cần phối hợp?"}
    E -- "Có" --> F["Chuyển cấp tới owner / chuyên gia / on-call phù hợp"]
    E -- "Không" --> G{"Có runbook đã duyệt và hành động rủi ro thấp?"}
    G -- "Có" --> H["Tự xử lý có owner và timebox"]
    G -- "Không" --> F
    D --> I["Theo dõi tác động và đánh giá lại liên tục"]
    F --> I
    H --> J{"Kết quả đạt mục tiêu và tác động ổn định?"}
    J -- "Có" --> K["Ghi kết quả, tiếp tục giám sát theo tiêu chí"]
    J -- "Không" --> F
    K --> I
    I --> L["Cập nhật severity, quyết định và người chịu trách nhiệm"]
~~~

Lưu ý: quyết định tuyên bố incident có thể diễn ra đồng thời với chuyển cấp. Sơ đồ thể hiện luồng suy nghĩ tối thiểu, không thay thế ma trận severity hoặc sơ đồ gọi trực của tổ chức.

## 6. Khi nào có thể tự xử lý?

Tự xử lý phù hợp khi tất cả điều kiện quan trọng dưới đây đều được đáp ứng:

- Triệu chứng đã được mô tả đủ rõ và phạm vi hiện tại tương đối hẹp.
- Tác động nằm trong ngưỡng mà runbook cho phép người trực xử lý.
- Có runbook đã được phê duyệt, đúng service, môi trường và tình huống.
- Người thực hiện có năng lực và quyền hạn cần thiết.
- Bước xử lý có rủi ro được hiểu rõ, có cách xác minh kết quả và có phương án dừng/hoàn tác.
- Có owner chịu trách nhiệm, thời hạn xem xét lại và điều kiện escalation.
- Không có dấu hiệu buộc phải kích hoạt quy trình chuyên trách như security, privacy hoặc data integrity.

### Ví dụ: một pod của dịch vụ nội bộ bị crash

Giả sử một replica của service báo lỗi, deployment còn đủ capacity, request success rate không đổi và runbook đã hướng dẫn cách kiểm tra pod, event và trạng thái rollout. Người trực có thể tự xử lý theo runbook: xác minh nguyên nhân restart, kiểm tra replica thay thế và theo dõi readiness cùng chỉ số dịch vụ.

Việc pod chuyển sang Running chưa chứng minh vấn đề đã hết. Chỉ kết thúc bước tự xử lý khi workload ổn định, request path hoạt động và không có dấu hiệu lỗi quay lại trong khoảng quan sát mà runbook quy định. Nếu nhiều replica tiếp tục crash, capacity giảm dưới ngưỡng hoặc có dấu hiệu ảnh hưởng người dùng, cần chuyển cấp.

### Ví dụ: lỗi cấu hình đã biết và có rollback được phê duyệt

Một thay đổi cấu hình mới gây lỗi cho một worker không trọng yếu. Runbook nêu rõ phiên bản cấu hình trước, cách rollback, người có quyền phê duyệt và phép kiểm tra sau rollback. Nếu phạm vi và rủi ro phù hợp, người trực được phân quyền có thể thực hiện theo quy trình.

Nếu rollback có thể ảnh hưởng các workload khác, gây gián đoạn dữ liệu hoặc cần phối hợp nhiều owner, hãy chuyển cấp trước khi thao tác. “Đã từng làm lần trước” không thay thế điều kiện phê duyệt và kiểm tra hiện tại.

### Timebox cho tự xử lý

Timebox là giới hạn thời gian hoặc số vòng thử trước khi đánh giá lại. Lấy từ runbook, SLA vận hành hoặc chính sách trực ca; không tự đặt một con số chung cho mọi hệ thống. Nếu không có timebox được định nghĩa, người trực cần thống nhất mốc xem xét với service owner/on-call và ghi vào ticket. Mỗi vòng thử phải có mục tiêu kiểm chứng cụ thể.

## 7. Khi nào phải chuyển cấp?

Chuyển cấp khi cần người có chuyên môn, quyền truy cập, quyền quyết định hoặc trách nhiệm mà người trực hiện tại không có. Những dấu hiệu thường gặp:

1. Không xác định được service owner hoặc dependency đang gây triệu chứng.
2. Runbook không áp dụng, thiếu bước, đã lỗi thời hoặc bước được thử không đạt kết quả.
3. Cần quyền production, quyền thay đổi mạng, database, identity, cloud hoặc nhà cung cấp ngoài phạm vi người trực.
4. Nhiều service hoặc nhóm cùng có biểu hiện bất thường.
5. Ảnh hưởng vượt ngưỡng vận hành, có xu hướng xấu đi hoặc không thể ước lượng an toàn.
6. Có nguy cơ mất/sai dữ liệu, bảo mật, privacy hoặc nghĩa vụ tuân thủ.
7. Hành động tiếp theo khó đảo ngược, có thể gây gián đoạn lớn hoặc cần quyết định trade-off.
8. Không có owner tiếp nhận hoặc vấn đề sắp vượt thời hạn xử lý đã cam kết.

### Chuyển cấp đúng người

Dựa vào service catalog, ownership metadata, on-call schedule và escalation policy hiện hành. Nếu owner đầu tiên không phản hồi trong thời hạn quy định, tiếp tục theo chuỗi gọi trực. Không gửi thông tin nhạy cảm vào kênh rộng hoặc gọi một cá nhân dựa trên suy đoán về trách nhiệm.

Một yêu cầu chuyển cấp tốt bao gồm:

- Incident/ticket ID và thời gian bắt đầu.
- Triệu chứng, môi trường, phạm vi và ảnh hưởng đã xác minh.
- Metrics/logs/traces hoặc liên kết bằng chứng.
- Những bước đã thử, kết quả và rủi ro còn lại.
- Lý do cần người nhận hỗ trợ: chuyên môn, quyền hạn, quyết định hoặc điều phối.
- Hành động hoặc quyết định cụ thể đang cần.
- Người đang giữ trách nhiệm và thời điểm cập nhật tiếp.

### Chuyển cấp không phải là “ném việc”

Người phát hiện vẫn giữ trách nhiệm cho tới khi người/nhóm tiếp nhận xác nhận ownership hoặc cơ chế incident chỉ định vai trò thay thế. Ghi thời gian gửi, người nhận, thời điểm xác nhận và việc cần làm tiếp. Nếu chưa có ai nhận, tiếp tục escalation theo policy và báo người điều phối.

## 8. Khi nào cần tuyên bố sự cố?

Dùng tiêu chí chính thức của tổ chức. Các dấu hiệu dưới đây thường là lý do để đánh giá việc tuyên bố incident:

- Hành trình kinh doanh hoặc dịch vụ trọng yếu bị gián đoạn đáng kể.
- Nhiều khách hàng, tenant, region hoặc service bị ảnh hưởng.
- SLO/availability/error budget chạm ngưỡng kích hoạt quy trình phản ứng.
- Sự cố đang lan rộng hoặc có nguy cơ gây hậu quả nghiêm trọng nếu chậm phối hợp.
- Cần nhiều nhóm cùng hành động, có phụ thuộc hoặc quyết định ưu tiên xung đột.
- Cần truyền thông thống nhất tới khách hàng, lãnh đạo, bộ phận hỗ trợ hoặc đối tác.
- Có dấu hiệu liên quan bảo mật, quyền riêng tư, dữ liệu hoặc tuân thủ cần cơ chế quản trị chuyên trách.

Tổ chức có thể định nghĩa ngưỡng theo số khách hàng, tỷ lệ request lỗi, thời lượng, dịch vụ criticality, doanh thu hoặc loại dữ liệu. Hãy áp dụng chính sách hiện hành; các ví dụ trong bài không phải ngưỡng mặc định.

### Tuyên bố sớm khi cần điều phối

Nếu bằng chứng cho thấy ảnh hưởng nghiêm trọng hoặc có rủi ro lan rộng, đừng đợi xác định root cause hay hoàn tất phân tích mọi region. Tuyên bố incident để có người điều phối, kênh làm việc và nhịp cập nhật chung. Severity có thể đặt tạm thời và điều chỉnh khi có dữ kiện mới.

Tuyên bố incident cần ghi tối thiểu:

- Incident ID và thời điểm tuyên bố, kèm múi giờ.
- Tên dịch vụ/hành trình và triệu chứng quan sát được.
- Môi trường, phạm vi đã biết và phần chưa rõ.
- Severity ban đầu cùng căn cứ theo ma trận nội bộ.
- Người tuyên bố và Incident Commander/người điều phối được chỉ định.
- Kênh phối hợp, scribe nếu có và nhịp cập nhật.
- Nhóm/owner đã được gọi và hành động tiếp theo.

Nếu quy trình yêu cầu người có thẩm quyền phê duyệt, thực hiện theo quy định đó. Trong lúc chờ, vẫn dùng cơ chế khẩn cấp đã được policy cho phép để báo động và bảo vệ người dùng.

## 9. Severity, escalation và incident declaration

Ba khái niệm thường bị gộp nhầm:

- **Severity** mô tả mức độ nghiêm trọng của ảnh hưởng theo hệ thống phân cấp nội bộ.
- **Escalation** là hành động đưa vấn đề tới cấp/người/nhóm khác để có hỗ trợ hoặc quyết định.
- **Incident declaration** là kích hoạt cơ chế điều phối incident chính thức.

Một sự cố severity cao thường cần escalation và tuyên bố incident, nhưng không phải mọi escalation đều là incident. Một incident có thể được tuyên bố ở severity tạm thời rồi điều chỉnh. Một ticket severity thấp cũng có thể cần chuyển cấp vì thiếu quyền truy cập hoặc cần chuyên gia.

Ví dụ ma trận minh họa (hãy thay bằng ma trận của tổ chức):

| Mức minh họa | Ảnh hưởng điển hình | Hướng phản ứng |
|---|---|---|
| **Critical** | Dịch vụ trọng yếu ngừng hoạt động diện rộng, rủi ro an toàn/dữ liệu lớn | Tuyên bố incident ngay theo policy, gọi Incident Commander và các nhóm cần thiết |
| **High** | Nhiều khách hàng hoặc một chức năng kinh doanh quan trọng suy giảm đáng kể | Escalate nhanh; tuyên bố incident theo tiêu chí và nhu cầu điều phối |
| **Medium** | Phạm vi hạn chế, có workaround, chưa có nguy cơ lan rộng | Owner xử lý theo runbook; chuyển cấp nếu vượt timebox hoặc phạm vi tăng |
| **Low** | Triệu chứng nhỏ, không ảnh hưởng đáng kể, có cách xử lý chuẩn | Tự xử lý có ghi nhận và theo dõi |

Không gán severity chỉ dựa trên số lượng alert hoặc mức độ bận rộn của đội. Cân nhắc mức quan trọng của hành trình, khách hàng thực tế, thời lượng, khả năng phục hồi và hậu quả nếu không hành động.

## 10. Vai trò và trách nhiệm khi chuyển sang incident response

Khi tuyên bố incident, vai trò cần được chỉ định rõ theo mô hình của tổ chức. Một mô hình phổ biến gồm:

| Vai trò | Trách nhiệm chính |
|---|---|
| **Incident Commander (IC)** | Điều phối tổng thể, đặt ưu tiên, phân công, quản lý quyết định và nhịp cập nhật |
| **Technical Lead / Operations Lead** | Dẫn dắt điều tra kỹ thuật và đề xuất/điều phối biện pháp giảm thiểu |
| **Communications Lead** | Soạn và phát thông tin đã được xác nhận tới đúng nhóm người nhận |
| **Scribe** | Ghi timeline, quyết định, owner, hành động và bằng chứng |
| **Service Owner / Subject Matter Expert** | Cung cấp kiến thức dịch vụ, đánh giá thay đổi và thực hiện việc thuộc quyền hạn |
| **On-call / First Responder** | Chia sẻ bối cảnh ban đầu, bằng chứng và các bước đã thực hiện |

Với incident nhỏ, một người có thể kiêm nhiều vai trò nếu policy cho phép và tải công việc phù hợp. Với incident lớn, tách vai trò để IC không phải vừa điều phối vừa tự thu thập mọi log. Không mặc định người đầu tiên nhận alert phải là IC; chỉ định theo năng lực, quyền hạn và quy trình.

## 11. Ví dụ quyết định trong thực tế

### Tình huống A — Một worker lỗi đơn lẻ

Một worker xử lý tác vụ nền restart. Hàng đợi vẫn giảm, không có request người dùng thất bại, các replica khác khỏe và runbook có bước kiểm tra an toàn.

**Quyết định:** Tự xử lý trong phạm vi runbook. Ghi owner, kiểm tra log nguyên nhân restart, xác nhận hàng đợi và workload ổn định. Chuyển cấp nếu restart lặp lại, backlog tăng, mất message hoặc xuất hiện lỗi ở các worker khác.

**Vì sao:** Tác động hiện tại hạn chế, có cách xử lý chuẩn và chưa cần điều phối nhiều nhóm.

### Tình huống B — Checkout lỗi tại nhiều region

Tỷ lệ checkout thất bại tăng ở nhiều region; synthetic và báo cáo hỗ trợ cùng xác nhận; traces cho thấy timeout ở một dependency dùng chung. Chưa biết dependency thuộc service nội bộ hay nhà cung cấp ngoài.

**Quyết định:** Tuyên bố incident theo tiêu chí dịch vụ trọng yếu; chỉ định IC, gọi owner checkout và dependency, mở kênh phối hợp. Chuyển cấp song song tới đội sở hữu dependency và nhà cung cấp theo quy trình. Team kỹ thuật điều tra và đề xuất giảm thiểu trong quyền hạn.

**Vì sao:** Phạm vi rộng, hành trình kinh doanh quan trọng bị ảnh hưởng và cần nhiều nhóm cùng phối hợp. Chưa biết root cause không phải lý do trì hoãn tuyên bố.

### Tình huống C — Cảnh báo có dấu hiệu sai nhưng monitoring cũng mất dữ liệu

Một alert CPU ngừng firing sau khi exporter mất kết nối. Dashboard không có mẫu mới; đồng thời support nhận một báo cáo người dùng không truy cập được.

**Quyết định:** Không tự đóng cảnh báo. Chuyển cấp cho đội observability/platform để kiểm tra pipeline, đồng thời xác minh triệu chứng qua synthetic, logs nguồn và phản hồi người dùng. Nếu phạm vi hoặc tác động đạt tiêu chí incident, tuyên bố incident trong khi tiếp tục xác minh.

**Vì sao:** Dữ liệu missing không chứng minh dịch vụ khỏe. Cần xử lý đồng thời rủi ro dịch vụ và khoảng trống quan sát.

### Tình huống D — Có thể mất tính toàn vẹn dữ liệu

Một nhóm request tạo đơn bị xử lý lặp, có dấu hiệu ghi nhận giao dịch hai lần. Chưa xác định số khách hàng và dữ liệu nào bị ảnh hưởng.

**Quyết định:** Dừng các thao tác có thể làm thay đổi thêm dữ liệu nếu được runbook/ủy quyền cho phép; chuyển cấp ngay tới service owner và nhóm dữ liệu. Kích hoạt quy trình incident và quy trình security/privacy/compliance liên quan theo policy. Bảo toàn bằng chứng, ghi phạm vi chưa rõ và không tự chạy script sửa dữ liệu.

**Vì sao:** Rủi ro tính toàn vẹn dữ liệu và hậu quả giao dịch có thể lớn hơn phạm vi lỗi kỹ thuật đang quan sát.

## 12. Mẫu ghi quyết định và thông báo

### Decision record

~~~yaml
decision_id: DEC-EXAMPLE-001
incident_id: INC-EXAMPLE-001
timestamp: "2026-12-01T04:15:00Z"
symptom: "Checkout production timeout tại nhiều region"
known_impact: "Một phần request checkout thất bại; phạm vi khách hàng đang được đo"
unknowns:
  - "Dependency gây timeout"
  - "Tỷ lệ ảnh hưởng theo tenant"
assessment:
  severity: "provisional"
  rationale: "Hành trình quan trọng bị ảnh hưởng ở nhiều region"
decision:
  self_handle: false
  escalate: true
  declare_incident: true
owners:
  coordinator: "Incident Commander được chỉ định"
  technical: "On-call checkout và dependency owner"
next_actions:
  - "Xác minh dependency và phân đoạn lỗi"
  - "Đánh giá phương án giảm thiểu theo runbook"
review_condition: "Cập nhật khi có số liệu phạm vi hoặc thay đổi tác động"
next_update: "Theo cadence của incident"
~~~

Mẫu này minh họa cấu trúc, không phải hồ sơ của một incident thật. Thay toàn bộ giá trị ví dụ bằng thông tin thực và lưu trong hệ thống được tổ chức phê duyệt.

### Thông báo chuyển cấp

~~~text
[ESCALATION] [Incident/Ticket ID] [Thời gian, múi giờ]
Triệu chứng: [điều gì đang xảy ra]
Ảnh hưởng đã xác minh: [hành trình, môi trường, phạm vi]
Bằng chứng: [metric/log/trace/synthetic và liên kết]
Đã thử: [bước runbook, kết quả]
Cần hỗ trợ: [chuyên môn/quyền quyết định/hành động cụ thể]
Rủi ro nếu chờ: [hậu quả đã biết hoặc giả thuyết]
Owner hiện tại: [vai trò/người trực]
Yêu cầu xác nhận tiếp nhận và cập nhật tiếp theo: [thời điểm]
~~~

### Thông báo tuyên bố incident nội bộ

~~~text
[INCIDENT DECLARED] [Incident ID] [Severity tạm thời]
Thời điểm: [timestamp và timezone]
Dịch vụ/hành trình: [tên]
Triệu chứng và ảnh hưởng: [dữ kiện đã xác minh]
Phần chưa rõ: [unknowns]
Incident Commander: [vai trò/người được chỉ định]
Kênh phối hợp: [kênh chính thức]
Nhóm đang tham gia: [owners]
Việc ưu tiên ngay: [mục tiêu điều tra/giảm thiểu]
Cập nhật tiếp theo: [thời gian/cadence theo policy]
~~~

Truyền thông tới khách hàng hoặc bên ngoài phải theo Communications Lead và chính sách thông tin của tổ chức. Không công bố suy đoán về nguyên nhân, dữ liệu khách hàng hoặc chi tiết bảo mật chưa được phê duyệt.

## 13. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách tránh |
|---|---|---|
| Cố tự xử lý quá lâu để tránh escalation | Mất thời gian và tăng phạm vi ảnh hưởng | Dùng timebox, stop condition và escalation policy |
| Gọi mọi alert là incident | Gây nhiễu, mệt mỏi cảnh báo và khó ưu tiên | Dựa vào ảnh hưởng, rủi ro và tiêu chí incident |
| Đợi root cause mới tuyên bố | Chậm điều phối khi người dùng đang bị ảnh hưởng | Tuyên bố dựa trên tác động và nhu cầu phối hợp |
| Chuyển cấp mà không bàn giao bằng chứng | Người nhận phải dựng lại bối cảnh | Gửi symptom, timeline, links, steps tried và yêu cầu |
| Giả định đã gửi là đã có người nhận | Không ai chịu trách nhiệm tiếp | Yêu cầu acknowledgement và tiếp tục chuỗi escalation |
| Tuyên bố incident nhưng không có IC/kênh | Nhiều người hành động rời rạc | Chỉ định điều phối, kênh và nhịp cập nhật |
| Thực hiện thao tác rủi ro ngoài quyền hạn | Làm nặng thêm sự cố hoặc mất dữ liệu | Kiểm tra quyền, phê duyệt, runbook và rollback |
| Không cập nhật severity khi có dữ liệu mới | Nguồn lực bị phân bổ sai | Đánh giá lại theo các mốc và bằng chứng mới |

## 14. Bài tập tự kiểm tra

**Câu 1.** Một service nội bộ có một replica restart, request success rate bình thường và runbook đã có bước kiểm tra. Có cần tuyên bố incident ngay không?

**Gợi ý:** Không nhất thiết. Có thể tự xử lý trong giới hạn runbook với owner và mốc đánh giá lại. Cần chuyển cấp nếu lỗi lặp lại, capacity suy giảm hoặc tác động vượt ngưỡng.

**Câu 2.** Checkout production lỗi ở nhiều region, chưa biết root cause và cần đội payment cùng đội database điều tra. Bạn chọn cơ chế nào?

**Gợi ý:** Tuyên bố incident nếu đạt tiêu chí nội bộ, chỉ định IC và kênh phối hợp; đồng thời chuyển cấp tới các owner liên quan. Không chờ xác định nguyên nhân.

**Câu 3.** Bạn đã gửi escalation cho service owner nhưng chưa có xác nhận. Có thể kết thúc trách nhiệm của mình không?

**Gợi ý:** Không. Tiếp tục theo chuỗi escalation, ghi lại thời điểm và người nhận, thông báo điều phối nếu có. Ownership chỉ chuyển khi được xác nhận hoặc cơ chế incident chỉ định người thay thế.

**Câu 4.** Một thao tác rollback quen thuộc có thể ảnh hưởng database migration đang chạy. Bạn có nên tự thực hiện?

**Gợi ý:** Không thực hiện chỉ dựa trên kinh nghiệm trước đây. Kiểm tra runbook và trạng thái migration, đánh giá khả năng đảo ngược, quyền phê duyệt và hậu quả dữ liệu; chuyển cấp cho owner có thẩm quyền nếu còn rủi ro.

**Câu 5.** Có dấu hiệu giao dịch bị ghi nhận hai lần nhưng chưa biết số lượng. Có nên chờ đo xong phạm vi mới báo incident?

**Gợi ý:** Không nên trì hoãn escalation và quy trình incident nếu tiêu chí về tính toàn vẹn dữ liệu đã được chạm tới. Báo rõ phạm vi chưa biết, bảo toàn bằng chứng và để nhóm có thẩm quyền quyết định biện pháp tiếp theo.

## 15. Checklist trước khi kết thúc triage

- [ ] Đã mô tả triệu chứng, tác động, phạm vi và mức độ chắc chắn.
- [ ] Đã đối chiếu tiêu chí severity và incident declaration của tổ chức.
- [ ] Đã kiểm tra runbook, năng lực, quyền hạn và rủi ro của bước tự xử lý.
- [ ] Nếu tự xử lý: có owner, timebox, tiêu chí thành công và stop condition.
- [ ] Nếu chuyển cấp: đã xác định đúng on-call/owner, gửi bằng chứng và yêu cầu cụ thể.
- [ ] Đã xác nhận người nhận hoặc tiếp tục chuỗi escalation khi chưa có acknowledgement.
- [ ] Nếu tuyên bố incident: có ID, severity tạm thời, IC, kênh phối hợp và cadence.
- [ ] Đã gọi quy trình security/data/privacy/compliance liên quan khi có dấu hiệu cần thiết.
- [ ] Đã ghi quyết định, căn cứ, unknowns và thời điểm đánh giá lại.
- [ ] Đã thông báo cho các bên liên quan theo vai trò và chính sách truyền thông.

**Đầu ra của bước ra quyết định** là một lựa chọn phản ứng có căn cứ, người chịu trách nhiệm rõ ràng và điều kiện nâng mức minh bạch. Tự xử lý, chuyển cấp và tuyên bố incident là những cơ chế có thể kết hợp; chúng cần được điều chỉnh liên tục theo tác động thực tế và bằng chứng mới.
