# Phân biệt tự đánh giá, đánh giá chéo và phê duyệt độc lập

Khi chuẩn bị đưa một dịch vụ vào production, nhóm cần biết ai đã kiểm tra mức sẵn sàng, ai xác nhận kết quả và ai có thẩm quyền chấp nhận rủi ro còn lại. Ba hoạt động thường gặp là **tự đánh giá**, **đánh giá chéo** và **phê duyệt độc lập**. Chúng có mục tiêu và mức độ độc lập khác nhau, vì vậy không nên gộp thành một ô “đã review” trong checklist.

Tự đánh giá giúp nhóm sở hữu dịch vụ kiểm tra công việc của mình trước khi bàn giao. Đánh giá chéo đưa một nhóm hoặc đồng nghiệp khác vào để phát hiện điểm mù và kiểm tra bằng chứng. Phê duyệt độc lập là quyết định chính thức của người hoặc cơ quan có thẩm quyền, đủ độc lập với việc thực hiện để đánh giá mức rủi ro và cho phép triển khai theo chính sách.

Trong Operational Readiness Review (ORR), ba lớp này có thể được sử dụng theo trình tự, nhưng mức độ bắt buộc cần tương ứng với mức độ quan trọng, tác động và rủi ro của dịch vụ. Một thay đổi nhỏ, có thể đảo ngược và ít ảnh hưởng có thể dùng quy trình gọn; dịch vụ trọng yếu hoặc thay đổi có rủi ro cao thường cần đánh giá sâu và phê duyệt có thẩm quyền rõ ràng.

## 1. Vì sao cần nhiều lớp đánh giá?

Một dịch vụ có thể có tài liệu kiến trúc, dashboard, runbook và kết quả kiểm thử nhưng vẫn chưa sẵn sàng vận hành. Ví dụ, nhóm phát triển có thể biết cách khởi động dịch vụ nhưng chưa từng thử restore dữ liệu; nhóm vận hành có thể có lịch trực nhưng chưa được cấp quyền truy cập; hoặc cảnh báo đã được cấu hình nhưng chưa kiểm tra đường định tuyến đến người trực.

Mỗi lớp đánh giá giảm một loại rủi ro khác nhau:

- **Tự đánh giá** kiểm tra tính đầy đủ của công việc và bằng chứng từ góc nhìn của nhóm chịu trách nhiệm trực tiếp.
- **Đánh giá chéo** tìm giả định sai, điểm mù và rủi ro mà nhóm thực hiện có thể bỏ qua do quen thuộc với hệ thống.
- **Phê duyệt độc lập** bảo đảm quyết định triển khai và chấp nhận rủi ro được đưa ra bởi người có thẩm quyền, có góc nhìn phù hợp và không tự phê duyệt công việc của chính mình.

Ba hoạt động cùng dựa trên tiêu chí và bằng chứng. Số lượng người tham dự hoặc chữ ký không thay thế được việc kiểm tra thực tế. Một cuộc họp có nhiều nhóm nhưng không xem dữ liệu, không ghi nhận phát hiện và không xác định người chịu trách nhiệm vẫn có thể bỏ sót rủi ro.

## 2. Tự đánh giá (self-assessment)

Tự đánh giá là hoạt động mà nhóm sở hữu hoặc xây dựng dịch vụ tự kiểm tra mức độ đáp ứng các tiêu chí readiness trước khi yêu cầu nhóm khác review. Người thực hiện có thể là service owner, technical lead, SRE phụ trách dịch vụ, nhóm phát triển hoặc người được giao chuẩn bị hồ sơ ORR.

### Mục tiêu và phạm vi

Tự đánh giá giúp nhóm:

- Đối chiếu dịch vụ với checklist, tiêu chí SLI/SLO, yêu cầu bảo mật và quy trình triển khai.
- Kiểm tra tài liệu, cấu hình, kết quả thử nghiệm và thông tin bàn giao đã đầy đủ, còn hiệu lực hay chưa.
- Phát hiện khoảng trống trước khi đưa vào phiên đánh giá chéo hoặc xin phê duyệt.
- Xác định owner và thời hạn xử lý cho từng phát hiện.
- Đưa ra nhận định ban đầu về mức sẵn sàng và các rủi ro còn lại.

Phạm vi thường bao gồm quyền sở hữu dịch vụ, phụ thuộc, năng lực hệ thống, giám sát, cảnh báo, runbook, on-call, ứng phó sự cố, backup/restore, bảo mật, hỗ trợ và kế hoạch triển khai. Nhóm cần kiểm tra cả cách tài liệu mô tả lẫn bằng chứng cho thấy quy trình và công cụ thực sự hoạt động.

### Cách thực hiện

1. Xác định phiên bản, môi trường, luồng nghiệp vụ và phạm vi thay đổi được đánh giá.
2. Chọn checklist theo loại và mức độ quan trọng của dịch vụ; ghi rõ tiêu chí nào áp dụng hoặc không áp dụng.
3. Thu thập bằng chứng gốc như kết quả CI/CD, kiểm thử tải, dashboard, lịch trực, alert test, kết quả restore và runbook.
4. Kiểm tra bằng chứng còn đúng với phiên bản, cấu hình và môi trường dự kiến triển khai.
5. Thử các tình huống quan trọng: cảnh báo có đến đúng người không, người trực có đủ quyền không, rollback hoặc restore có thể thực hiện không.
6. Ghi từng tiêu chí là đạt, chưa đạt, chưa xác minh hoặc không áp dụng; nêu lý do và liên kết bằng chứng.
7. Giao owner và thời hạn cho các khoảng trống; tổng hợp các rủi ro cần đưa ra đánh giá chéo.

Không nên đánh dấu “đạt” chỉ vì một tài liệu tồn tại. Ví dụ, có runbook chưa chứng minh người trực có thể làm theo; có cấu hình alert chưa chứng minh alert được gửi đến đúng kênh; có bản backup chưa chứng minh restore thành công.

### Điểm mạnh và giới hạn

Ưu điểm của tự đánh giá là nhanh, gần với thực tế triển khai và giúp nhóm chủ động phát hiện thiếu sót. Nhóm cũng hiểu rõ ngữ cảnh và có thể truy xuất bằng chứng chi tiết.

Giới hạn lớn nhất là nguy cơ tự xác nhận giả định của chính mình. Người viết cấu hình có thể quen với cách cấu hình đó và bỏ qua lỗi; người xây dựng runbook có thể biết những bước ngầm mà người trực khác không biết; nhóm có thể đánh giá thấp rủi ro do áp lực tiến độ. Tự đánh giá vì vậy là bước chuẩn bị quan trọng, nhưng với quyết định rủi ro cao cần có góc nhìn bên ngoài nhóm thực hiện.

## 3. Đánh giá chéo (peer review / cross-team review)

Đánh giá chéo là hoạt động một hoặc nhiều người có chuyên môn phù hợp, thường đến từ nhóm khác hoặc nhóm đồng cấp, xem xét thiết kế, bằng chứng và kết quả tự đánh giá. Người đánh giá không trực tiếp tạo ra phần việc đang được kiểm tra hoặc ít nhất không chịu trách nhiệm duy nhất cho kết quả đó.

Đánh giá chéo có thể được thực hiện bởi SRE, Platform, Security, Operations, Data, nhóm sở hữu phụ thuộc hoặc một service owner khác có kinh nghiệm tương tự. Thành phần cần dựa trên rủi ro cần xem xét, không phải mời thật nhiều người cho đủ hình thức.

### Mục tiêu và phạm vi

Người đánh giá chéo xem xét liệu:

- Các giả định về kiến trúc, phụ thuộc, failure domain và luồng dữ liệu có hợp lý không.
- Các SLI/SLO có đo được, có nguồn dữ liệu và phản ánh trải nghiệm người dùng không.
- Alert có thể hành động, định tuyến đúng, có escalation và không tạo quá nhiều nhiễu không.
- Runbook có đủ bước, quyền truy cập, điều kiện dừng và cách xác minh phục hồi không.
- Kết quả load test, failover, restore hoặc diễn tập có đại diện cho môi trường và rủi ro production không.
- Cơ chế timeout, retry, idempotency, circuit breaker, quota và fallback có thể tạo tác dụng phụ hoặc khuếch đại sự cố không.
- Rủi ro còn lại, ngoại lệ và phương án giảm thiểu đã được trình bày trung thực chưa.

Đánh giá chéo có thể đi sâu vào một lĩnh vực. Ví dụ, Security kiểm tra quyền và luồng dữ liệu; SRE kiểm tra SLI/SLO, alert và ứng phó; Platform xem xét quota, tài nguyên dùng chung và failure domain; nhóm vận hành kiểm tra lịch trực và khả năng dùng runbook.

### Cách thực hiện

1. Xác nhận phạm vi, tiêu chí và bằng chứng mà nhóm dịch vụ cung cấp.
2. Kiểm tra độc lập các điểm rủi ro chính, truy cập nguồn bằng chứng thay vì chỉ đọc kết luận của nhóm tự đánh giá.
3. Đặt câu hỏi theo tình huống và thử lại các bước quan trọng khi có thể.
4. Phân loại phát hiện theo mức độ ảnh hưởng, khả năng xảy ra và khả năng phát hiện/khôi phục.
5. Ghi rõ phát hiện, bằng chứng, tác động, đề xuất xử lý và người cần phản hồi.
6. Xác minh các phát hiện đã được xử lý hoặc được chuyển thành rủi ro cần người có thẩm quyền quyết định.

Người đánh giá cần có năng lực phù hợp và đủ thời gian để xem xét. Một người không quen với hệ thống có thể phát hiện điểm mù, nhưng nếu thiếu kiến thức chuyên môn thì dễ đưa ra nhận xét không chính xác. Nhóm dịch vụ cần cung cấp ngữ cảnh và giải thích, còn người đánh giá phải giữ quyền đưa ra nhận định dựa trên bằng chứng.

### Mức độ độc lập và giới hạn

Đánh giá chéo tạo ra khoảng cách với nhóm thực hiện, nhưng không nhất thiết là đánh giá độc lập hoàn toàn. Hai nhóm có thể cùng báo cáo cho một quản lý, cùng chịu KPI phát hành hoặc có quan hệ phụ thuộc khiến người review ngại nêu vấn đề. Người đánh giá cũng có thể tham gia thiết kế từ trước.

Vì vậy, cần công khai vai trò và xung đột lợi ích có thể có. Với rủi ro cao, nên chọn reviewer không trực tiếp chịu trách nhiệm cho kết quả, có quyền nêu phát hiện và có đường escalation khi bất đồng. Đánh giá chéo đưa ra nhận xét chuyên môn; nó không tự động trao quyền chấp nhận rủi ro hoặc cho phép triển khai.

## 4. Phê duyệt độc lập (independent approval)

Phê duyệt độc lập là quyết định chính thức của cá nhân hoặc cơ quan có thẩm quyền sau khi xem xét hồ sơ readiness, kết quả đánh giá và rủi ro còn lại. Người phê duyệt phải có thẩm quyền phù hợp và đủ độc lập với công việc được phê duyệt để có thể từ chối, yêu cầu bổ sung bằng chứng hoặc chấp nhận rủi ro trong phạm vi được giao.

Người phê duyệt có thể là change authority, người chịu trách nhiệm vận hành production, risk owner, chủ sở hữu nền tảng hoặc hội đồng thay đổi theo chính sách của tổ chức. Với dịch vụ chịu yêu cầu kiểm soát đặc biệt, tổ chức có thể cần chức năng assurance, kiểm toán hoặc cơ quan kiểm soát độc lập. “Độc lập” không nhất thiết luôn có nghĩa là người ngoài tổ chức; điều cốt yếu là thẩm quyền, tính khách quan và việc không tự phê duyệt công việc của chính mình.

### Người phê duyệt cần quyết định điều gì?

Người phê duyệt không cần tự thực hiện lại mọi kiểm thử kỹ thuật. Họ cần xác nhận:

- Phạm vi và mức độ quan trọng của dịch vụ đã được xác định.
- Các tiêu chí bắt buộc có bằng chứng đáng tin cậy và kết quả review phù hợp.
- Các blocker đã được xử lý; ngoại lệ còn lại có lý do, biện pháp giảm thiểu, owner và thời hạn.
- Rủi ro còn lại nằm trong khẩu vị rủi ro và phạm vi thẩm quyền được giao.
- Đội ngũ vận hành, quyền truy cập, lịch trực, escalation và trách nhiệm bàn giao đã được xác nhận.
- Có kế hoạch rollout, theo dõi sau triển khai, điều kiện dừng và rollback.
- Có thể truy vết quyết định, người phê duyệt, bằng chứng và điều kiện kèm theo.

Người phê duyệt có thể đưa ra một trong các quyết định:

- **Approved / Go:** các điều kiện bắt buộc đạt, rủi ro nằm trong giới hạn được chấp nhận và có thể triển khai theo phạm vi đã nêu.
- **Approved with conditions / Conditional go:** chỉ cho phép khi các điều kiện, giới hạn, biện pháp giảm thiểu, owner, thời hạn và tiêu chí dừng được ghi rõ; người phê duyệt có thẩm quyền chấp nhận các rủi ro còn lại.
- **Rejected / No-go:** bằng chứng chưa đủ, còn blocker không thể chấp nhận hoặc chưa có năng lực xử lý và khôi phục cần thiết.
- **Deferred / More evidence required:** cần thêm thông tin hoặc kiểm thử trước khi đưa ra quyết định.

Phê duyệt không làm biến mất trách nhiệm của service owner hoặc nhóm vận hành. Người phê duyệt chịu trách nhiệm về quyết định trong phạm vi thẩm quyền; owner vẫn chịu trách nhiệm về tính chính xác của thông tin, khắc phục vấn đề và vận hành dịch vụ.

### Điều kiện để quyết định thực sự độc lập

- Người phê duyệt không phải là người duy nhất tạo ra hoặc tự đánh giá công việc đang được phê duyệt.
- Có tiêu chí, quyền hạn và ngưỡng chấp nhận rủi ro được quy định trước.
- Có thể yêu cầu thêm bằng chứng, trì hoãn hoặc từ chối triển khai mà không bị buộc phải xác nhận theo tiến độ.
- Xung đột lợi ích được khai báo; trường hợp cần thiết có người thay thế.
- Quyết định và lý do được lưu lại, có thể kiểm tra sau này.
- Việc chấp nhận rủi ro chỉ áp dụng cho phạm vi, thời hạn và điều kiện đã ghi.

Nếu người phê duyệt đồng thời là người trực tiếp triển khai hoặc owner duy nhất, cần có cơ chế kiểm soát bù trừ theo chính sách, chẳng hạn một change authority khác xác nhận hoặc một người có thẩm quyền thứ hai review. Không nên gọi một chữ ký tự xác nhận là phê duyệt độc lập.

## 5. So sánh ba hoạt động

| Khía cạnh | Tự đánh giá | Đánh giá chéo | Phê duyệt độc lập |
|---|---|---|---|
| Ai thực hiện | Nhóm sở hữu/thực hiện dịch vụ | Đồng nghiệp hoặc nhóm khác có chuyên môn | Người/cơ quan có thẩm quyền quyết định |
| Mục tiêu | Kiểm tra mức đầy đủ và phát hiện thiếu sót ban đầu | Phát hiện điểm mù, thách thức giả định và xác minh bằng chứng | Quyết định có cho phép triển khai và chấp nhận rủi ro hay không |
| Khoảng cách với công việc | Thấp | Trung bình, tùy quan hệ giữa các nhóm | Cao hơn về trách nhiệm quyết định và xung đột lợi ích |
| Đầu ra | Checklist tự đánh giá, khoảng trống và kế hoạch khắc phục | Findings, nhận xét chuyên môn và khuyến nghị | Quyết định Go/Conditional go/No-go/Deferred |
| Quyền chấp nhận rủi ro | Thường không, trừ phạm vi được ủy quyền rõ ràng | Không tự động có | Có, trong giới hạn thẩm quyền |
| Rủi ro chính | Thiên kiến tự xác nhận, bỏ sót điểm mù | Thiếu chuyên môn, quen biết hoặc xung đột lợi ích | Thiếu bằng chứng, thẩm quyền mơ hồ hoặc áp lực tiến độ |
| Khi phù hợp | Mọi thay đổi có checklist phù hợp | Thay đổi có ảnh hưởng liên nhóm hoặc rủi ro đáng kể | Go-live quan trọng, ngoại lệ rủi ro hoặc yêu cầu chính sách |

Điểm khác biệt quan trọng là **review tạo ra nhận định; approval tạo ra quyết định có thẩm quyền**. Một reviewer có thể kết luận hồ sơ kỹ thuật hợp lý nhưng không có quyền chấp nhận rủi ro nghiệp vụ. Ngược lại, người có thẩm quyền không nên phê duyệt khi chưa có bằng chứng và đánh giá chuyên môn cần thiết.

## 6. Phân vai và phân tách trách nhiệm

Một quy trình rõ ràng xác định ai chuẩn bị, ai kiểm tra, ai quyết định và ai thực hiện triển khai. Một người có thể giữ nhiều vai trò trong quy trình rủi ro thấp nếu chính sách cho phép, nhưng các trách nhiệm xung đột cần được tách biệt khi tác động lớn.

| Vai trò | Trách nhiệm chính | Không nên mặc định |
|---|---|---|
| Service owner | Chịu trách nhiệm về hồ sơ dịch vụ, owner phụ thuộc, SLI/SLO, readiness và khắc phục | Không mặc nhiên là người phê duyệt độc lập |
| Nhóm phát triển | Cung cấp thiết kế, kiểm thử, artifact, rollout/rollback và giải thích kỹ thuật | Không tự kết luận mọi rủi ro vận hành đã được chấp nhận |
| Nhóm vận hành/SRE | Kiểm tra khả năng quan sát, on-call, runbook, incident và recovery | Không nhận bàn giao khi chưa rõ trách nhiệm hoặc quyền truy cập |
| Reviewer chéo | Đánh giá chuyên môn, ghi findings và xác minh xử lý | Không tự thay đổi mức rủi ro hoặc quyết định Go nếu không có quyền |
| Risk owner | Đánh giá và chấp nhận rủi ro thuộc phạm vi trách nhiệm | Không chuyển trách nhiệm khắc phục cho reviewer |
| Change authority / approver | Đưa ra quyết định chính thức theo chính sách và thẩm quyền | Không phê duyệt chỉ dựa trên cam kết miệng |
| Release/deployment operator | Thực hiện triển khai theo quyết định và kế hoạch đã duyệt | Không tự mở rộng phạm vi phê duyệt |

Ví dụ phân tách ở dịch vụ quan trọng: nhóm phát triển chuẩn bị bằng chứng và tự đánh giá; SRE/Operations và Security đánh giá chéo các lĩnh vực liên quan; service owner xác nhận trách nhiệm và kế hoạch khắc phục; change authority độc lập quyết định Go/No-go; release operator triển khai theo đúng phạm vi được duyệt.

## 7. Quy trình kết hợp ba lớp trong ORR

Một quy trình thực tế có thể đi theo các bước sau:

```mermaid
flowchart TD
    A[Service owner xác định phạm vi và tiêu chí] --> B[Nhóm thực hiện tự đánh giá]
    B --> C{Bằng chứng và tiêu chí đã đủ?}
    C -->|Chưa| D[Khắc phục khoảng trống]
    D --> B
    C -->|Đủ| E[Đánh giá chéo theo lĩnh vực rủi ro]
    E --> F{Findings đã được xử lý?}
    F -->|Chưa| D
    F -->|Rồi hoặc đã chuyển thành rủi ro được ghi nhận| G[Trình hồ sơ cho approver]
    G --> H{Quyết định có thẩm quyền}
    H -->|Go| I[Triển khai trong phạm vi duyệt]
    H -->|Conditional go| J[Kiểm tra điều kiện và giới hạn]
    J --> I
    H -->|No-go / Deferred| D
    I --> K[Theo dõi, xác minh và bàn giao]
```

### Bước 1: Xác định tiêu chí theo rủi ro

Service owner xác định loại dịch vụ, mức độ quan trọng, dữ liệu, phụ thuộc, tác động người dùng và phạm vi thay đổi. Từ đó chọn tiêu chí bắt buộc, lĩnh vực cần reviewer và cấp phê duyệt. Tiêu chí cần được xác định trước khi xem kết quả để tránh điều chỉnh ngưỡng nhằm hợp thức hóa quyết định.

### Bước 2: Tự đánh giá và đóng khoảng trống

Nhóm chuẩn bị checklist, bằng chứng và danh sách rủi ro. Mỗi phát hiện cần có mức độ, mô tả, tác động, owner, thời hạn và trạng thái. Các lỗi rõ ràng cần được khắc phục trước khi chuyển sang review; vấn đề chưa thể xử lý phải được trình bày minh bạch.

### Bước 3: Đánh giá chéo có trọng tâm

Chọn reviewer theo chuyên môn và rủi ro: SRE cho SLO/alert/incident, Platform cho năng lực và tài nguyên dùng chung, Security cho truy cập và dữ liệu, Operations cho bàn giao và runbook. Reviewer cần kiểm tra nguồn bằng chứng, đặt câu hỏi theo tình huống và ghi lại findings.

### Bước 4: Xử lý findings và lập hồ sơ quyết định

Nhóm dịch vụ phản hồi từng finding: đã sửa và cung cấp bằng chứng mới; không áp dụng và nêu lý do; hoặc còn tồn tại và đề xuất biện pháp giảm thiểu. Reviewer xác nhận phần đã sửa trong phạm vi review. Các rủi ro còn lại được chuyển đến risk owner và approver có thẩm quyền.

### Bước 5: Phê duyệt độc lập

Approver kiểm tra phạm vi, tiêu chí, findings, blocker, rủi ro còn lại, quyền vận hành, kế hoạch rollout và điều kiện dừng. Quyết định cần ghi rõ phiên bản, môi trường, thời gian hiệu lực, giới hạn triển khai, điều kiện kèm theo và người chịu trách nhiệm.

### Bước 6: Triển khai, xác minh và bàn giao

Release operator triển khai đúng phạm vi được duyệt. Nhóm theo dõi smoke test, SLI/SLO, alert và các điều kiện rollback. Sau triển khai, service owner xác nhận bàn giao, cập nhật hồ sơ và chuyển các hành động còn mở sang quy trình theo dõi có owner và hạn hoàn thành.

## 8. Bằng chứng và hồ sơ cần lưu

Để kết quả có thể kiểm tra lại, nên lưu một bộ hồ sơ nhất quán:

- Phạm vi đánh giá: tên dịch vụ, phiên bản, môi trường, ngày và thay đổi liên quan.
- Tiêu chí readiness và phiên bản checklist được sử dụng.
- Kết quả tự đánh giá và liên kết đến bằng chứng gốc.
- Danh sách reviewer, chuyên môn, phạm vi review và xung đột lợi ích nếu có.
- Findings, mức độ, phản hồi, bằng chứng khắc phục và trạng thái đóng.
- Rủi ro còn lại, biện pháp giảm thiểu, risk owner, thời hạn và điều kiện hết hiệu lực.
- Quyết định phê duyệt, người có thẩm quyền, lý do và điều kiện triển khai.
- Kế hoạch rollout, rollback, theo dõi sau triển khai và xác nhận bàn giao.

Bằng chứng cần có nguồn và thời điểm. Ảnh chụp dashboard không có khoảng thời gian, môi trường hoặc định nghĩa metric có thể gây hiểu nhầm. Kết quả restore từ môi trường khác không tự động chứng minh khả năng phục hồi production. Ghi rõ giới hạn của bằng chứng giúp người quyết định đánh giá đúng mức độ tin cậy.

### Mẫu ghi nhận finding

| Trường | Ví dụ nội dung |
|---|---|
| ID | ORR-DEP-014 |
| Tiêu chí | Alert cho lỗi kết nối database được định tuyến đến ca trực |
| Phát hiện | Alert tồn tại nhưng chưa có bằng chứng xác nhận routing đến nhóm trực |
| Tác động | Sự cố có thể không được tiếp nhận kịp thời |
| Mức độ | High, theo phân loại rủi ro giả định của tổ chức |
| Hành động | Thử alert end-to-end, xác nhận người nhận và escalation |
| Owner / hạn | Operations owner / ngày đã thống nhất |
| Bằng chứng đóng | Kết quả thử alert, log routing và xác nhận ca trực |

Ví dụ này chỉ minh họa cấu trúc ghi nhận; mức độ và thời hạn thực tế phải theo tiêu chí của tổ chức.

## 9. Chấp nhận rủi ro và phê duyệt có điều kiện

Không phải mọi phát hiện đều có thể hoặc cần được xử lý ngay, nhưng mọi rủi ro còn lại phải được nhận diện và giao đúng thẩm quyền. Chấp nhận rủi ro không phải là đổi trạng thái một mục chưa đạt thành đạt.

Một bản ghi chấp nhận rủi ro nên có:

- Mô tả rủi ro, nguyên nhân và kịch bản có thể xảy ra.
- Dịch vụ, chức năng, dữ liệu và người dùng bị ảnh hưởng.
- Khả năng xảy ra, mức tác động và cơ sở đánh giá.
- Biện pháp giảm thiểu đang có và hành động bổ sung.
- Risk owner có thẩm quyền, ngày chấp nhận và thời điểm hết hiệu lực.
- Điều kiện dừng, ngưỡng kích hoạt rollback hoặc yêu cầu review lại.

Conditional go chỉ phù hợp khi chính sách cho phép và người phê duyệt có thẩm quyền chấp nhận rủi ro cụ thể. Các blocker liên quan đến bảo mật nghiêm trọng, mất dữ liệu, không có người chịu trách nhiệm hoặc không thể phát hiện và ứng phó sự cố có thể phải được xem là điều kiện cấm triển khai theo chính sách nội bộ. Không được dùng phê duyệt có điều kiện để vượt qua yêu cầu pháp lý, hợp đồng hoặc kiểm soát bắt buộc.

## 10. Chọn mức đánh giá phù hợp với rủi ro

Không phải thay đổi nào cũng cần cùng một quy trình. Có thể sử dụng mô hình tham khảo sau, sau đó điều chỉnh theo chính sách tổ chức:

| Mức rủi ro | Ví dụ | Cách đánh giá tham khảo |
|---|---|---|
| Thấp | Thay đổi nội dung hoặc cấu hình nhỏ, dễ đảo ngược, không ảnh hưởng luồng quan trọng | Tự đánh giá theo checklist rút gọn; peer review theo quy trình thay đổi hiện hành |
| Trung bình | Thêm phụ thuộc, thay đổi quota, schema tương thích hoặc mở rộng lưu lượng có kiểm soát | Tự đánh giá đầy đủ phần bị ảnh hưởng; đánh giá chéo bởi nhóm liên quan; phê duyệt theo change authority |
| Cao | Dịch vụ mới, thay đổi kiến trúc, dữ liệu quan trọng, phụ thuộc trọng yếu hoặc thay đổi có blast radius lớn | ORR đầy đủ; reviewer theo lĩnh vực; phê duyệt độc lập trước go-live; diễn tập các tình huống phục hồi quan trọng |
| Đặc biệt quan trọng | Dịch vụ chịu yêu cầu pháp lý, an toàn, tài chính hoặc kiểm soát chuyên ngành nghiêm ngặt | Quy trình chuyên biệt theo chính sách; assurance hoặc phê duyệt độc lập bổ sung khi được yêu cầu |

Mức rủi ro không chỉ dựa vào quy mô thay đổi. Một thay đổi vài dòng cấu hình có thể ảnh hưởng toàn bộ traffic nếu áp dụng ở gateway chung; một nâng cấp lớn nhưng cô lập, có canary và rollback đã kiểm chứng có thể có rủi ro được kiểm soát tốt hơn. Cần xét cả blast radius, khả năng phát hiện, khả năng phục hồi và độ khó đảo ngược.

## 11. Các tình huống dễ nhầm lẫn

- **Người viết checklist tự đánh dấu toàn bộ là đạt:** đây là tự đánh giá, không phải đánh giá chéo hay phê duyệt độc lập.
- **Một nhóm khác tham dự cuộc họp:** sự hiện diện không tạo thành peer review nếu họ không có phạm vi, thời gian, chuyên môn và findings được ghi nhận.
- **Reviewer đồng ý nghĩa là đã được phép triển khai:** nhận xét chuyên môn không thay thế quyết định của change authority hoặc risk owner.
- **Có chữ ký của quản lý nghĩa là phê duyệt độc lập:** cần kiểm tra thẩm quyền, quan hệ với công việc, xung đột lợi ích và bằng chứng được xem xét.
- **Approver phải kiểm tra lại mọi dòng kỹ thuật:** approver cần dựa vào review có chất lượng, tập trung vào blocker, rủi ro, điều kiện và thẩm quyền; họ có thể yêu cầu kiểm tra sâu khi bằng chứng chưa đủ.
- **Đã phê duyệt một lần thì mọi lần triển khai đều được phép:** phê duyệt chỉ có hiệu lực với phạm vi, phiên bản, môi trường và thời hạn được ghi.
- **Rủi ro được chấp nhận đồng nghĩa với finding đã đóng:** rủi ro chấp nhận vẫn cần theo dõi, có hạn hiệu lực và điều kiện xem xét lại.

## 12. Ví dụ: ORR cho một dịch vụ thanh toán

Một nhóm chuẩn bị đưa dịch vụ thanh toán mới vào production. Dịch vụ gọi nhà cung cấp thanh toán, ghi giao dịch vào database dùng chung và phát event cho hệ thống đối soát.

**Tự đánh giá:** nhóm phát triển xác nhận kiểm thử hợp đồng, idempotency key, xử lý timeout và đối soát đã được thử. Service owner kiểm tra SLI/SLO, dashboard, owner phụ thuộc, lịch trực, runbook và kết quả restore. Nhóm phát hiện alert khi nhà cung cấp trả lỗi tăng cao chưa được thử qua kênh on-call nên ghi nhận là chưa đạt.

**Đánh giá chéo:** SRE kiểm tra ngưỡng alert, routing, timeout và circuit breaker. Security kiểm tra secret, quyền truy cập và dữ liệu gửi tới nhà cung cấp. Operations thử runbook khi kết quả thanh toán không rõ sau timeout và xác nhận escalation. Reviewer yêu cầu bổ sung bằng chứng thử alert và làm rõ cách đối soát giao dịch trước khi retry.

**Phê duyệt độc lập:** sau khi nhóm cung cấp kết quả thử alert, cập nhật runbook và bằng chứng đối soát, change authority xem xét findings đã đóng, các rủi ro còn lại, kế hoạch canary, điều kiện dừng và rollback. Nếu tiêu chí bắt buộc đạt và rủi ro nằm trong thẩm quyền, approver ghi quyết định Go cho phạm vi canary đã xác định. Nếu còn rủi ro không thể chấp nhận hoặc bằng chứng chưa đủ, quyết định là No-go hoặc Deferred.

Sau khi canary chạy, nhóm kiểm tra tỷ lệ lỗi, độ trễ, kết quả đối soát và alert. Nếu điều kiện dừng bị kích hoạt, release operator thực hiện rollback theo kế hoạch và incident process được khởi động khi cần. Quyết định phê duyệt, phạm vi triển khai và kết quả sau triển khai được lưu cùng hồ sơ ORR.

## 13. Checklist kiểm tra quy trình đánh giá

Trước khi kết thúc ORR, hãy xác nhận:

1. Phạm vi, mức độ quan trọng và tiêu chí readiness đã được xác định trước khi đánh giá chưa?
2. Nhóm sở hữu dịch vụ đã tự đánh giá và đính kèm bằng chứng gốc chưa?
3. Reviewer chéo có chuyên môn phù hợp, phạm vi rõ và đủ độc lập với phần việc được xem xét chưa?
4. Findings có mức độ, bằng chứng, owner, thời hạn và trạng thái xử lý rõ ràng chưa?
5. Các rủi ro còn lại đã được chuyển đến đúng risk owner chưa?
6. Approver có thẩm quyền và đủ độc lập để quyết định Go/No-go chưa?
7. Quyết định có nêu phạm vi, phiên bản, môi trường, điều kiện, thời hạn và điều kiện dừng không?
8. Nhóm triển khai, nhóm trực và các bên phụ thuộc đã xác nhận trách nhiệm bàn giao chưa?
9. Có kế hoạch theo dõi sau triển khai, xác minh SLI/SLO và rollback không?
10. Hồ sơ có thể truy vết người đánh giá, người phê duyệt, bằng chứng và lý do quyết định không?

Khi các vai trò được phân định rõ, nhóm biết cần chuẩn bị bằng chứng gì, reviewer biết phải kiểm tra điều gì và approver biết mình đang chấp nhận rủi ro nào. Đó là nền tảng để ORR đưa ra quyết định triển khai nhất quán và bàn giao dịch vụ an toàn.
