# Quản lý sự cố là gì và vai trò trong vận hành dịch vụ tin cậy

Một dịch vụ có thể được thiết kế tốt, kiểm thử kỹ và giám sát liên tục nhưng vẫn gặp lỗi khi vận hành: một thay đổi cấu hình làm tăng tỷ lệ yêu cầu thất bại, cơ sở dữ liệu quá tải, kết nối tới nhà cung cấp bên ngoài chập chờn, hoặc hàng đợi xử lý bị ùn tắc. Điều quyết định chất lượng vận hành không chỉ là **có xảy ra lỗi hay không**, mà còn là **đội ngũ phát hiện, phối hợp, hạn chế ảnh hưởng, khôi phục và học hỏi sau lỗi như thế nào**.

**Quản lý sự cố (incident management)** là quy trình có tổ chức để ứng phó với một gián đoạn hoặc suy giảm chất lượng dịch vụ ngoài dự kiến. Quy trình này kết hợp tín hiệu quan sát hệ thống, đánh giá tác động đến người dùng, phân cấp mức độ nghiêm trọng, điều phối người xử lý, truyền thông, khôi phục và rút kinh nghiệm. Đây là một năng lực cốt lõi của vận hành dịch vụ tin cậy (reliable service operations), không chỉ là công việc sửa lỗi của một kỹ sư trực ca.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt sự kiện, cảnh báo, sự cố và vấn đề kỹ thuật tiềm ẩn; biết khi nào cần khai báo một incident.
2. Giải thích tác động của sự cố đối với độ tin cậy dịch vụ, người dùng và các mục tiêu SLI/SLO.
3. Đánh giá mức độ ảnh hưởng, phân cấp SEV và kích hoạt cơ chế Incident Command phù hợp.
4. Mô tả vòng đời ứng phó: phát hiện, phân loại, huy động, giảm thiểu, điều tra, xác minh khôi phục và đóng sự cố.
5. Nhận diện yêu cầu truyền thông, postmortem không đổ lỗi, runbook và diễn tập nhằm cải thiện năng lực ứng phó.

## 2. Thế nào được coi là một sự cố?

Trong vận hành dịch vụ, một **incident** là tình huống ngoài dự kiến đang làm dịch vụ ngừng hoạt động, suy giảm mức phục vụ, hoặc tạo ra nguy cơ đáng kể đối với hoạt động bình thường và cần phản ứng có điều phối. Nguyên nhân gốc chưa cần được xác nhận để khai báo incident: đội ngũ có thể biết rằng người dùng thanh toán thất bại trước khi biết đó là lỗi kết nối, cấu hình hay ứng dụng.

Một số tình huống điển hình:

- Nhiều người dùng không thể đăng nhập hoặc hoàn tất thanh toán.
- Tỷ lệ lỗi HTTP 5xx tăng đột biến; thời gian phản hồi vượt ngưỡng chấp nhận.
- Tác vụ xử lý đơn hàng bị tồn đọng khiến dữ liệu hiển thị chậm đáng kể.
- Hệ thống lưu trữ có dấu hiệu mất tính toàn vẹn dữ liệu và cần khoanh vùng khẩn cấp.
- Một phụ thuộc bên ngoài ngừng đáp ứng làm chức năng quan trọng của sản phẩm không sử dụng được.

Không phải mọi tín hiệu bất thường đều là một incident. Cần phân biệt:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Event (sự kiện)** | Một thay đổi hoặc quan sát trong hệ thống, có thể hoàn toàn bình thường | Một pod được khởi tạo khi tự động mở rộng |
| **Alert (cảnh báo)** | Tín hiệu vượt điều kiện theo dõi, cần kiểm tra | Tỷ lệ lỗi 5xx vượt ngưỡng trong 5 phút |
| **Incident (sự cố)** | Gián đoạn/suy giảm hoặc rủi ro đáng kể cần phản ứng vận hành | Người dùng không thể thanh toán trên diện rộng |
| **Problem (vấn đề nền)** | Nguyên nhân hoặc nhóm nguyên nhân cần phân tích và sửa lâu dài | Cấu hình timeout không phù hợp khi lưu lượng tăng |
| **Change (thay đổi)** | Một can thiệp được thực hiện với hệ thống; có thể là tác nhân khởi phát hoặc biện pháp khắc phục | Triển khai phiên bản mới, rollback cấu hình |

Một cảnh báo có thể là báo động giả; ngược lại, người dùng có thể báo lỗi trước khi hệ thống giám sát phát cảnh báo. Vì vậy, **mức ảnh hưởng thực tế và nguy cơ đối với dịch vụ** quan trọng hơn việc có alert hay không. Khi chưa chắc chắn nhưng hậu quả tiềm tàng lớn, nên khai báo sớm và điều chỉnh cấp độ sau khi có thêm dữ kiện.

## 3. Vì sao quản lý sự cố quyết định độ tin cậy dịch vụ?

Độ tin cậy là khả năng cung cấp đúng chức năng, trong thời gian và chất lượng người dùng kỳ vọng. Sự cố làm tiêu hao thời gian dịch vụ hoạt động kém, giảm niềm tin người dùng, có thể gây thất thoát giao dịch và làm gián đoạn công việc của các nhóm khác.

Trong Site Reliability Engineering (SRE), đội ngũ thường đo chất lượng dịch vụ qua:

- **SLI (Service Level Indicator)**: chỉ số thực đo, chẳng hạn tỷ lệ yêu cầu thành công, độ trễ truy vấn hoặc độ tươi của dữ liệu.
- **SLO (Service Level Objective)**: mục tiêu chất lượng của SLI trong một cửa sổ thời gian; ví dụ ít nhất 99,9% yêu cầu thanh toán hợp lệ thành công trong 30 ngày.
- **Error budget**: phần sai lệch so với mục tiêu được chấp nhận theo SLO; với SLO tỷ lệ thành công 99,9%, ngân sách lỗi tương ứng là 0,1% tổng yêu cầu thuộc phạm vi đo trong kỳ.

SLO cho biết chất lượng kỹ thuật đang đi xa mục tiêu đến đâu, nhưng **không thay thế việc đánh giá tác động kinh doanh**. Một lỗi chỉ ảnh hưởng 0,5% lưu lượng tổng thể có thể vẫn rất nghiêm trọng nếu toàn bộ giao dịch giá trị cao đều thất bại. Tương tự, dịch vụ có chỉ số tổng hợp tốt nhưng một nhóm người dùng tại một khu vực không truy cập được vẫn có thể cần mở incident.

Quản lý sự cố tốt giúp đạt đồng thời bốn mục tiêu:

1. **Giảm tác hại ngay lúc xảy ra:** ưu tiên hạn chế số người bị ảnh hưởng và thời gian gián đoạn.
2. **Ra quyết định rõ ràng dưới áp lực:** chỉ định người điều phối, thống nhất ưu tiên và hạn chế can thiệp chồng chéo.
3. **Duy trì thông tin đáng tin cậy:** người dùng, hỗ trợ khách hàng và các bên liên quan biết tình hình đã xác minh, việc đang làm và thời điểm cập nhật kế tiếp.
4. **Nâng độ tin cậy về lâu dài:** biến bằng chứng của sự cố thành cải tiến giám sát, kiến trúc, quy trình và runbook.

## 4. Phát hiện, đánh giá ảnh hưởng và phân cấp mức độ nghiêm trọng

### 4.1. Phát hiện từ nhiều nguồn

Tín hiệu đầu vào có thể đến từ cảnh báo SLI, log, trace, dashboard, kiểm tra tổng hợp (synthetic checks), thông báo của nhà cung cấp, nhân viên hỗ trợ hoặc phản ánh của khách hàng. Người trực cần nhanh chóng trả lời:

- **Cái gì đang lỗi?** Chức năng, dịch vụ, luồng người dùng hoặc dữ liệu nào?
- **Ai bị ảnh hưởng?** Bao nhiêu người dùng, khu vực, khách hàng, nhóm giao dịch?
- **Từ khi nào?** Thời điểm bắt đầu biết được; phân biệt thời điểm xảy ra và thời điểm phát hiện.
- **Mức độ nặng ra sao?** Không sử dụng được, có giải pháp tạm, xử lý chậm, hay có nguy cơ mất dữ liệu?
- **Có đang lan rộng không?** Tỷ lệ lỗi, lưu lượng, backlog và phụ thuộc tăng hay giảm?
- **Điều gì vừa thay đổi?** Deployment, cấu hình, khóa/chứng chỉ, hạ tầng, lưu lượng hoặc nhà cung cấp.

Nên gắn đánh giá với **hành trình người dùng** thay vì chỉ một máy chủ hay một biểu đồ. CPU cao chưa chắc làm người dùng bị ảnh hưởng; CPU bình thường cũng không loại trừ lỗi nghiệp vụ.

### 4.2. Ví dụ về phân cấp SEV

Mỗi tổ chức cần định nghĩa cấp độ bằng tiêu chí đo được và đầu mối hành động riêng. Bảng sau chỉ là **mẫu tham khảo**, không phải chuẩn bắt buộc:

| Cấp | Đặc trưng tác động | Cách phản ứng phù hợp |
|---|---|---|
| **SEV1 – Nghiêm trọng** | Chức năng cốt lõi gián đoạn trên diện rộng; nguy cơ lớn về dữ liệu hoặc ảnh hưởng kinh doanh | Khai báo ngay, kích hoạt Incident Commander, huy động nhóm liên quan, cập nhật liên tục |
| **SEV2 – Cao** | Dịch vụ suy giảm đáng kể, ảnh hưởng một nhóm người dùng hoặc chức năng quan trọng; có thể có phương án tạm | Chỉ định người phụ trách, mở kênh phối hợp, giới hạn thời gian leo thang |
| **SEV3 – Trung bình/thấp** | Ảnh hưởng hẹp, chức năng phụ hoặc có đường vòng chấp nhận được | Theo dõi và xử lý theo on-call/ticket; nâng cấp SEV nếu lan rộng |

Đánh giá SEV nên kết hợp **quy mô ảnh hưởng, mức suy giảm, tính cấp thiết của chức năng, thời lượng, khả năng lan rộng, nguy cơ dữ liệu và nghĩa vụ với khách hàng**. Không nên suy ra SEV chỉ từ một ngưỡng CPU hay số lượng lỗi. Nếu thông tin còn thiếu, nêu rõ giả định và xem xét lại cấp độ trong suốt quá trình ứng phó.

Việc *escalate* (leo thang) có thể là nâng cấp SEV, gọi người có chuyên môn, hoặc bổ sung quyền quyết định. Tổ chức nên định nghĩa trước điều kiện leo thang, người dự phòng và cách liên hệ khi người trực không phản hồi.

## 5. Vòng đời quản lý một incident

~~~mermaid
flowchart TD
    A["Cảnh báo hoặc phản ánh của người dùng"] --> B["Xác minh tín hiệu và đánh giá tác động"]
    B --> C{"Cần khai báo incident?"}
    C -- "Chưa" --> D["Theo dõi, xử lý ticket và đánh giá lại"]
    C -- "Có" --> E["Gán SEV, phân vai, lập kênh điều phối"]
    E --> F["Giảm thiểu tác động và điều tra song song"]
    F --> G["Kiểm tra dịch vụ, SLI và hành trình người dùng"]
    G --> H{"Đã phục hồi ổn định?"}
    H -- "Chưa" --> F
    H -- "Rồi" --> I["Xác nhận khôi phục, thông báo, đóng incident"]
    I --> J["Postmortem, action items và cải tiến runbook"]
~~~

| Giai đoạn | Hoạt động chính | Đầu ra cần có |
|---|---|---|
| **1. Detect & triage** | Nhận tín hiệu, xác minh, ước lượng người dùng bị ảnh hưởng | Phạm vi ban đầu, thời gian, mức tin cậy và quyết định có mở incident |
| **2. Declare & mobilize** | Cấp mã incident, chọn SEV, chỉ định vai trò, mở kênh chung | Người chịu trách nhiệm, kênh phối hợp, nhật ký quyết định |
| **3. Mitigate & investigate** | Giảm ảnh hưởng bằng biện pháp an toàn; thu thập bằng chứng, thử giả thuyết | Diễn biến tác động và phương án khôi phục được kiểm soát |
| **4. Recover & validate** | Khôi phục luồng người dùng, đo lại SLI, kiểm tra dữ liệu và backlog | Bằng chứng đủ để xác nhận dịch vụ ổn định |
| **5. Close & learn** | Công bố trạng thái, tổng kết timeline, postmortem, giao cải tiến | Báo cáo có dữ kiện, việc phòng ngừa có chủ sở hữu và tiêu chí kiểm chứng |

Đây là **vòng lặp**, không phải chuỗi tuyến tính tuyệt đối. Trong khi điều tra, đội ngũ có thể quay lại đánh giá SEV; sau rollback, nếu lỗi tái diễn thì tiếp tục giai đoạn giảm thiểu và khôi phục.

### Trong những phút đầu cần ưu tiên gì?

Người trực không cần đợi tìm ra nguyên nhân gốc. Họ cần đánh giá tác động, mở incident nếu đủ tiêu chí, gán vai trò, lưu lại thời điểm, bắt đầu kiểm tra thay đổi gần nhất và cân nhắc các biện pháp giảm thiểu có thể đảo ngược. Khi sự cố có nguy cơ gây mất hoặc sai lệch dữ liệu, ưu tiên bảo toàn dữ liệu và yêu cầu đúng người phê duyệt các thao tác mang tính phá hủy.

## 6. Incident Command: phối hợp để hành động nhất quán

Trong sự cố lớn, nhiều kỹ sư cùng sửa hệ thống mà không có người điều phối có thể tạo ra thay đổi đối kháng, thiếu bản ghi và khiến việc xác minh kết quả khó hơn. **Incident Command** là cơ chế phân vai và trao quyền điều phối rõ ràng cho một đầu mối.

| Vai trò | Trách nhiệm chính |
|---|---|
| **Incident Commander (IC)** | Nắm bức tranh tổng thể, xác định ưu tiên, phân công nhiệm vụ, điều chỉnh SEV, quyết định nhịp cập nhật và điều phối leo thang |
| **Operations/Technical Lead** | Dẫn dắt chẩn đoán kỹ thuật, đề xuất giảm thiểu, phối hợp người thực hiện, báo cáo bằng chứng và rủi ro cho IC |
| **Communications Lead** | Soạn và gửi cập nhật nội bộ/ngoài hệ thống theo nguồn sự thật chung; xác định người nhận và giờ cập nhật |
| **Scribe/Timeline Keeper** | Ghi mốc thời gian, quyết định, thay đổi đã thực hiện, quan sát trước/sau và câu hỏi chưa được giải đáp |
| **Subject Matter Expert (SME)** | Cung cấp chuyên môn về thành phần liên quan, thực hiện tác vụ được phân công và báo lại kết quả |

Một đội nhỏ có thể kiêm nhiệm nhiều vai, nhưng cần **nói rõ ai đang giữ vai trò nào**; khi tải công việc tăng phải tách vai. IC không nhất thiết là người viết mã giỏi nhất hay người thao tác hệ thống. Trách nhiệm cốt lõi của IC là giữ nhóm tập trung vào mục tiêu chung: giảm ảnh hưởng và xác nhận hồi phục.

Một kênh phối hợp hiệu quả thường có mã sự cố, cấp SEV, thời điểm mở, trạng thái hiện tại, link dashboard/log liên quan, người giữ vai trò, phương án đang triển khai, quyết định, mốc cập nhật tiếp theo. Các giả thuyết phải được gắn nhãn là **giả thuyết** cho đến khi bằng chứng xác nhận; không coi một câu đoán trên chat là nguyên nhân gốc.

Khi cần đổi ca, bàn giao tối thiểu gồm phạm vi ảnh hưởng còn tồn tại, dữ liệu đo hiện tại, thao tác đã thử và kết quả, rủi ro đang theo dõi, người liên lạc, quyết định chờ xử lý và bước tiếp theo. Bàn giao không nên chỉ là gửi một đường dẫn cuộc trò chuyện dài.

## 7. Điều tra và giảm thiểu: hai mục tiêu chạy song song

**Mitigation (giảm thiểu)** nhằm rút ngắn hoặc giảm mức độ ảnh hưởng hiện tại. **Root-cause analysis (phân tích nguyên nhân gốc)** nhằm giải thích vì sao sự cố xảy ra và điều kiện nào cho phép nó lan rộng. Hai công việc liên quan nhưng không cần hoàn thành cùng lúc.

Ví dụ, ngay khi phát hiện phiên bản mới làm tỷ lệ thanh toán lỗi tăng cao, **rollback về bản ổn định** có thể là lựa chọn tốt dù chưa xác định chính xác dòng mã gây lỗi. Việc sửa triệt để, thêm kiểm thử và điều chỉnh quy trình phát hành có thể diễn ra sau khi dịch vụ đã ổn định.

Các biện pháp giảm thiểu phổ biến gồm:

- Rollback một deployment/cấu hình vừa thay đổi, có kiểm tra khả năng tương thích dữ liệu.
- Tắt một tính năng bằng feature flag để giữ luồng chính hoạt động.
- Giảm tải, giới hạn tốc độ, chuyển hướng lưu lượng hoặc cô lập vùng lỗi.
- Chuyển sang đường dự phòng/failover sau khi cân nhắc tính nhất quán dữ liệu và khả năng chịu tải.
- Tạm dừng tác vụ nền gây quá tải, đồng thời theo dõi khối lượng công việc tồn đọng.

Không phải thao tác nào cũng an toàn trong mọi hệ thống. Failover có thể tạo dữ liệu ghi hai nơi, rollback có thể gặp schema không tương thích, còn xóa hàng đợi có thể làm mất giao dịch. Trước thay đổi quan trọng, nhóm xử lý cần biết **mục tiêu, rủi ro, phương án đảo ngược, người quyết định và tín hiệu để dừng**. Sau thao tác, luôn quan sát hệ thống trước khi kết luận thành công.

Một ví dụ PromQL để quan sát tỷ lệ phản hồi 5xx trong 5 phút ở dịch vụ checkout:

~~~promql
sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

Đây là truy vấn minh họa; tên metric, nhãn, định nghĩa yêu cầu hợp lệ và cách xử lý trường hợp không có lưu lượng cần được điều chỉnh theo hệ thống thực. **Một tỷ lệ lỗi 5xx thấp chưa chứng minh luồng thanh toán hoạt động đúng:** vẫn phải kiểm tra lỗi nghiệp vụ, timeout ở phía client, dữ liệu bị trễ hoặc tác vụ chưa xử lý.

### Xác nhận khôi phục bằng bằng chứng

Trạng thái *recovered* cần dựa trên tiêu chí đã định nghĩa, không chỉ việc dashboard tạm chuyển sang màu xanh:

1. Chỉ số phản ánh trải nghiệm người dùng trở về mức kỳ vọng trong một khoảng quan sát phù hợp.
2. Các luồng quan trọng hoạt động qua kiểm tra đầu cuối hoặc giao dịch mẫu an toàn.
3. Lượng công việc tồn đọng được xử lý, hoặc có kế hoạch xử lý an toàn với tiến độ đo được.
4. Không còn dấu hiệu lỗi lan rộng, tái phát hoặc mất tính toàn vẹn dữ liệu chưa được đánh giá.
5. Người điều phối xác nhận và thông báo rõ thời điểm khôi phục, phạm vi còn hạn chế nếu có.

Phải phân biệt **dịch vụ nhận yêu cầu mới trở lại** với **toàn bộ hậu quả đã được giải quyết**. Ví dụ, cổng đặt hàng hoạt động nhưng 2.000 đơn trong backlog chưa được đồng bộ thì còn công việc phục hồi cần theo dõi.

## 8. Truyền thông trong tình huống khẩn cấp

Khi một dịch vụ quan trọng gặp sự cố, thông tin cũng là một phần của phản ứng vận hành. Một bản cập nhật đúng lúc giúp nhân viên hỗ trợ trả lời nhất quán, các nhóm kinh doanh điều chỉnh công việc, và khách hàng tránh phải tự suy đoán.

Phân biệt ba nhóm thông tin:

| Đối tượng | Cần biết | Kênh ví dụ |
|---|---|---|
| **Nhóm ứng phó** | Bằng chứng, giả thuyết, quyết định, người thực hiện và kết quả | Kênh incident, cầu thoại, nhật ký thao tác |
| **Bên liên quan nội bộ** | Chức năng/khách hàng bị ảnh hưởng, cấp độ, tiến độ, hỗ trợ cần huy động | Kênh điều hành, hệ thống quản lý incident |
| **Khách hàng/người dùng** | Biểu hiện có thể gặp, chức năng bị ảnh hưởng, trạng thái xử lý, mốc cập nhật kế tiếp | Status page, thông báo sản phẩm, đội hỗ trợ |

Thông điệp hữu ích nên trả lời: **điều đã xác nhận**, **mức ảnh hưởng**, **đội ngũ đang làm gì**, **cách xử lý tạm nếu có**, **khi nào sẽ cập nhật tiếp**. Chỉ cam kết thời điểm khôi phục khi có bằng chứng đủ chắc; còn không hãy công bố thời điểm **cập nhật tiếp theo**, chẳng hạn sau 15 phút theo quy ước của tổ chức.

Ví dụ thông báo khi chưa biết nguyên nhân:

> **09:18 (UTC+7) — Đang điều tra.** Một số khách hàng hiện gặp lỗi khi hoàn tất thanh toán. Chúng tôi đã xác nhận tỷ lệ yêu cầu thất bại tăng từ khoảng 09:07 và đang triển khai biện pháp giảm ảnh hưởng. Chưa có kết luận về nguyên nhân. Chúng tôi sẽ cập nhật tình hình vào **09:33 (UTC+7)** hoặc sớm hơn nếu có thay đổi đáng kể.

Ví dụ thông báo sau khi khôi phục:

> **09:46 (UTC+7) — Đã khôi phục.** Luồng thanh toán đã trở lại mức hoạt động bình thường và được xác nhận qua giám sát cùng kiểm tra giao dịch. Khoảng ảnh hưởng được ghi nhận từ 09:07 đến 09:38. Chúng tôi tiếp tục theo dõi và rà soát các giao dịch phát sinh trong thời gian này. Báo cáo sau sự cố sẽ được chuẩn bị sau khi đối chiếu đầy đủ dữ liệu.

Không gửi dữ liệu nhạy cảm, log chứa thông tin cá nhân, token hoặc giả thuyết chưa kiểm chứng ra kênh công khai. Sự minh bạch nằm ở việc nói đúng những gì đã biết và chưa biết, không phải công bố mọi chi tiết kỹ thuật.

## 9. Tình huống minh họa: gián đoạn luồng thanh toán

Giả sử dịch vụ **checkout** dùng API backend để xác nhận đơn hàng. Một thay đổi cấu hình hạ timeout xuống quá thấp khiến nhiều yêu cầu vượt ngưỡng và bị từ chối. Tình huống sau hoàn toàn là **ví dụ giả định để học quy trình**, không phải hồ sơ của một sự cố có thật.

| Thời điểm (UTC+7) | Quan sát / hành động |
|---|---|
| **09:00** | Triển khai cấu hình timeout mới cho checkout |
| **09:07** | Tỷ lệ thanh toán thất bại bắt đầu tăng; trải nghiệm người dùng suy giảm |
| **09:10** | Alert tăng lỗi phát ra; nhân sự on-call xác nhận bằng dashboard và giao dịch mẫu |
| **09:13** | Mở incident SEV1 vì luồng cốt lõi bị ảnh hưởng rộng; chỉ định IC, kỹ thuật, truyền thông và người ghi timeline |
| **09:18** | Gửi thông báo ảnh hưởng đã xác nhận; điều tra thay đổi gần nhất và độ trễ backend |
| **09:25** | Quyết định rollback cấu hình timeout sau khi kiểm tra rủi ro; ghi lại người thực hiện và thời điểm thao tác |
| **09:30** | Tỷ lệ lỗi giảm rõ rệt; nhóm tiếp tục kiểm tra giao dịch đầu cuối, backlog và dữ liệu đơn hàng |
| **09:38** | Các tiêu chí khôi phục đạt mức đã thống nhất; IC xác nhận kết thúc ảnh hưởng chính |
| **09:46** | Cập nhật trạng thái đã khôi phục và mở đầu việc rà soát hậu quả còn tồn đọng |

Trong tình huống này, nhóm đã làm đúng khi **xác nhận ảnh hưởng trước, khôi phục bằng rollback trước, xác minh sau**. Tuy vậy, việc tỷ lệ lỗi giảm sau rollback mới là bằng chứng mạnh về liên quan thời gian, chưa tự nó trả lời hết mọi câu hỏi: cấu hình được duyệt thế nào, vì sao thử nghiệm không phát hiện ngưỡng timeout, tại sao cảnh báo đến sau người dùng bắt đầu gặp lỗi, và có bao nhiêu giao dịch cần đối soát?

Những câu hỏi này chuyển sang giai đoạn postmortem. Nếu có nghi ngờ mất hoặc trùng đơn hàng, việc kiểm tra dữ liệu và xử lý giao dịch tồn đọng vẫn phải được theo dõi với trách nhiệm rõ ràng ngay cả khi SEV1 đã đóng.

## 10. Postmortem không đổ lỗi: học từ hệ thống và điều kiện vận hành

**Postmortem** là hoạt động phân tích sau sự cố để xây dựng hiểu biết chung, khắc phục lỗ hổng và giảm khả năng tái diễn hoặc giảm mức ảnh hưởng khi tái diễn. **Blameless** không có nghĩa là không có trách nhiệm; nó có nghĩa là tìm hiểu quyết định của con người trong điều kiện thông tin, công cụ, áp lực và ràng buộc tại thời điểm đó, thay vì quy trách nhiệm đơn giản cho một cá nhân.

Một postmortem có chất lượng thường gồm:

1. **Tóm tắt:** sự cố xảy ra ở đâu, ảnh hưởng đến ai, khung thời gian và mức độ.
2. **Tác động đo được:** số yêu cầu thất bại, thời lượng, nhóm khách hàng, backlog, hậu quả dữ liệu; ghi rõ ước lượng và nguồn đo.
3. **Timeline có dấu thời gian:** thay đổi, alert, quyết định, hành động, quan sát và thông báo.
4. **Phân tích nguyên nhân và điều kiện góp phần:** tác nhân kích hoạt, điểm yếu hệ thống, độ trễ phát hiện, khoảng trống trong quy trình.
5. **Điều hiệu quả / điều chưa hiệu quả:** cách phản ứng, phối hợp, công cụ, truyền thông.
6. **Action items:** hành động cụ thể, người chịu trách nhiệm, hạn hoàn thành, tiêu chí xác minh kết quả.

Với tình huống checkout, cách diễn đạt mang tính học hỏi là:

> Cấu hình timeout mới ngắn hơn độ trễ thường gặp của backend ở tải thực tế. Quy trình phát hành chưa có bài kiểm tra tỷ lệ timeout ở mức tải đại diện và chưa có chặn tự động khi lỗi tăng. Nhóm đã rollback nhanh sau khi đối chiếu mốc deployment với tỷ lệ lỗi; cần bổ sung canary và điều kiện dừng phát hành.

Không nên chỉ viết: *“Kỹ sư A chỉnh sai timeout nên gây sự cố.”* Câu này bỏ qua điều kiện hệ thống cho phép lỗi đi vào production và không chỉ ra cơ chế phòng ngừa có thể kiểm chứng.

Ví dụ về action items có thể kiểm chứng:

| Hành động | Chủ sở hữu theo vai trò | Dấu hiệu hoàn thành |
|---|---|---|
| Thêm canary và tự dừng rollout khi tỷ lệ checkout thất bại tăng | Nhóm phát hành | Thử nghiệm có chủ đích làm lỗi canary và hệ thống chặn trước mở rộng |
| Bổ sung kiểm thử timeout với phân phối độ trễ backend thực tế | Nhóm checkout | Test thất bại khi ngưỡng timeout thấp hơn giá trị cần thiết trong kịch bản tải |
| Cập nhật runbook rollback và kiểm tra đối soát đơn hàng | On-call/đội vận hành | Thực hiện thành công trong buổi diễn tập có ghi thời gian và bằng chứng |

Các việc nên được ưu tiên theo mức giảm rủi ro, chi phí và khả năng kiểm chứng. Một postmortem chỉ có danh sách việc không chủ sở hữu hoặc việc mơ hồ như “cẩn thận hơn” sẽ khó tạo ra thay đổi thực tế.

## 11. Runbook và diễn tập: chuẩn bị trước khi chuông báo vang lên

**Runbook** là hướng dẫn thao tác cho một nhóm tình huống vận hành đã biết. Runbook hữu ích phải đủ cụ thể để người trực không phải ghi nhớ lệnh hoặc tìm người từng xử lý, đồng thời vẫn yêu cầu đánh giá tình huống trước các bước rủi ro.

Một runbook xử lý lỗi checkout có thể dùng cấu trúc:

~~~text
Runbook: Checkout - tỷ lệ thanh toán thất bại tăng
Phạm vi: dịch vụ checkout, phụ thuộc backend và hàng đợi đơn hàng
Kích hoạt: cảnh báo tỷ lệ thất bại / phản ánh của người dùng
Người phụ trách: on-call checkout; escalation tới IC và backend

1. Xác minh ảnh hưởng: dashboard, luồng giao dịch mẫu, phạm vi người dùng
2. Lưu mốc thời gian và kiểm tra deployment/cấu hình gần đây
3. Đối chiếu 5xx, timeout, độ trễ backend, backlog
4. Chọn biện pháp giảm thiểu sau khi đánh giá rủi ro
5. Ghi người thao tác, thay đổi đã thực hiện và phương án đảo ngược
6. Xác minh lại luồng thanh toán, chỉ số và tính nhất quán đơn hàng
7. Gửi cập nhật; xác định việc còn lại và chủ sở hữu

Điểm dừng: phát hiện nguy cơ mất/trùng dữ liệu -> leo thang người phụ trách dữ liệu
Liên kết: dashboard, logs/traces, quy trình rollback, danh sách trực ca
Cập nhật lần cuối / người kiểm chứng: ...
~~~

Runbook cần được kiểm tra định kỳ vì dashboard, lệnh triển khai và quyền truy cập thay đổi theo thời gian. Một tài liệu lâu không sử dụng có thể làm chậm phản ứng hơn là hỗ trợ.

**Diễn tập ứng phó (incident drill / tabletop exercise)** giúp kiểm tra cả con người lẫn quy trình. Chẳng hạn, người điều phối đưa ra kịch bản “tỷ lệ thanh toán thất bại tăng 20%, dashboard backend chưa có dấu hiệu rõ ràng”. Người tham gia phải khai báo SEV, phân vai, yêu cầu thêm dữ liệu, chọn biện pháp giảm thiểu, gửi thông báo và nêu bằng chứng để xác nhận khôi phục. Buổi diễn tập nên ghi nhận những điểm nghẽn như không tìm được người dự phòng, runbook thiếu đường dẫn, quyền rollback chưa sẵn sàng hoặc hai nhóm hiểu khác nhau về tiêu chí SEV1.

Một cuộc diễn tập thành công không đòi hỏi mọi câu trả lời đều đúng ngay. Thành công được đo bằng **lỗ hổng vận hành được phát hiện và được sửa** trước khi có sự cố thật.

## 12. Đo hiệu quả của quy trình ứng phó

Ngoài SLI/SLO của chính dịch vụ, đội ngũ có thể theo dõi:

| Chỉ số | Cách hiểu | Lưu ý khi dùng |
|---|---|---|
| **Time to detect (TTD)** | Từ lúc ảnh hưởng bắt đầu đến lúc có tín hiệu được phát hiện | Định nghĩa rõ nguồn xác định thời điểm bắt đầu |
| **Time to acknowledge (TTA)** | Từ lúc cảnh báo/incident được đưa ra đến lúc có người nhận xử lý | Không đồng nghĩa đã tìm ra nguyên nhân |
| **Time to mitigate** | Từ lúc ảnh hưởng bắt đầu đến lúc mức ảnh hưởng được giảm đáng kể | Cần nêu rõ thế nào là “giảm đáng kể” |
| **Time to restore/recover** | Từ lúc ảnh hưởng bắt đầu đến lúc tiêu chí khôi phục được xác minh | Từ viết tắt MTTR dễ bị hiểu khác nhau; luôn ghi định nghĩa |
| **Độ đúng của cảnh báo** | Tỷ lệ tín hiệu thực sự dẫn đến hành động hữu ích; tỷ lệ báo giả hoặc cảnh báo lặp | Giảm nhiễu nhưng không bỏ sót sự cố do người dùng báo |
| **Chất lượng follow-up** | Tỷ lệ action items đã kiểm chứng, runbook còn dùng được, kết quả diễn tập | Đo tác dụng thực, không chỉ số tài liệu tạo ra |

Không nên dùng số lượng incident thấp như thành tích đơn lẻ: việc khuyến khích không khai báo sự cố có thể làm số báo cáo giảm dù độ tin cậy thực tế không cải thiện. Cũng không so sánh thời gian xử lý giữa các đội nếu định nghĩa và mức độ nghiêm trọng khác nhau. Mục đích của đo lường là **tìm điểm cần cải tiến**.

## 13. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Thói quen thay thế |
|---|---|---|
| Đợi xác định root cause mới mở incident | Chậm huy động và truyền thông | Khai báo dựa trên tác động đã biết, cập nhật thông tin dần |
| Mọi người cùng thay đổi production không có IC | Thao tác xung đột, khó biết thay đổi nào hiệu quả | Phân vai, lưu quyết định và chỉ định người thực hiện |
| Đánh giá SEV chỉ qua một dashboard | Bỏ sót nhóm khách hàng hoặc luồng nghiệp vụ | Kết hợp SLI, giao dịch mẫu, hỗ trợ khách hàng và ảnh hưởng kinh doanh |
| Khẳng định đã hồi phục ngay sau rollback | Có thể bỏ qua backlog, dữ liệu sai hoặc lỗi tái phát | Xác minh theo tiêu chí định trước và quan sát đủ lâu |
| Hứa giờ sửa xong khi chưa có bằng chứng | Mất niềm tin khi dự kiến thay đổi | Công bố giờ cập nhật tiếp theo và mức độ chắc chắn |
| Postmortem quy lỗi cho cá nhân | Mất dữ kiện, vấn đề hệ thống không được xử lý | Phân tích điều kiện góp phần, giao hành động có thể kiểm chứng |
| Runbook không được thực hành | Hướng dẫn có thể sai khi cần dùng | Diễn tập, đo khó khăn và cập nhật tài liệu |

## 14. Một mô hình thực hành có thể áp dụng

Khi nhận tín hiệu về một dịch vụ quan trọng, hãy hình dung chuỗi câu hỏi:

**“Người dùng đang bị ảnh hưởng thế nào?” → “Cần cấp SEV và ai đang điều phối?” → “Cách nào giảm ảnh hưởng an toàn nhất?” → “Bằng chứng nào cho thấy đã phục hồi?” → “Cần thay đổi gì để sự cố tương tự ít xảy ra hoặc ít gây hại hơn?”**

Một đội vận hành tin cậy không được đánh giá chỉ bằng việc sửa lỗi nhanh trong một lần. Năng lực bền vững nằm ở **quy trình phản ứng lặp lại được**, có người chịu trách nhiệm, có thông tin chính xác, có bằng chứng khôi phục, và có cơ chế học hỏi để mỗi sự cố làm hệ thống cùng đội ngũ mạnh hơn.
