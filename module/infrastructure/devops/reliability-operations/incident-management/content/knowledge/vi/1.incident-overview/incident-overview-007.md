# Phân biệt ứng phó sự cố, liên tục kinh doanh và khôi phục thảm họa

Một sáng thứ Hai, dịch vụ đặt hàng ngừng xử lý giao dịch tại trung tâm dữ liệu chính. Đội on-call kiểm tra alert và cố khôi phục cụm ứng dụng. Bộ phận bán hàng phải quyết định liệu có nhận đơn thủ công hay tạm dừng bán. Nhóm hạ tầng chuẩn bị chuyển lưu lượng sang vùng dự phòng nhưng chưa chắc dữ liệu đã được đồng bộ đầy đủ. Cả ba nhóm đang xử lý **cùng một gián đoạn** theo ba mục tiêu khác nhau:

- **Ứng phó sự cố (incident response/incident management):** phát hiện, tổ chức chỉ huy, giảm tác động và xác nhận dịch vụ trở lại mức chấp nhận được.
- **Liên tục kinh doanh (business continuity):** duy trì hoặc khôi phục các hoạt động kinh doanh thiết yếu ở mức tối thiểu đã thỏa thuận, kể cả khi hệ thống thông thường chưa sẵn sàng.
- **Khôi phục thảm họa (disaster recovery – DR):** khôi phục năng lực công nghệ, hệ thống và dữ liệu sau gián đoạn nghiêm trọng bằng môi trường, bản sao, sao lưu hoặc phương án dự phòng.

Ba hoạt động này **liên quan nhưng không thay thế nhau**. Một incident có thể được giải quyết bằng rollback mà không kích hoạt DR. Hoạt động kinh doanh có thể tiếp tục qua một quy trình tạm thời dù ứng dụng vẫn chưa khôi phục. Ngược lại, cụm dự phòng có thể chạy được nhưng người dùng chưa làm việc bình thường vì dữ liệu thiếu, luồng nghiệp vụ chưa được kiểm chứng hoặc đội hỗ trợ chưa sẵn sàng.

Bài thuộc chương **Tổng quan** của module **DEVOPS_INCIDENT_MANAGEMENT**. Nội dung tập trung vào việc phân biệt phạm vi, tiêu chí kích hoạt, trách nhiệm, mục tiêu thời gian và bằng chứng thành công của ba năng lực; đồng thời liên hệ với phát hiện, phân cấp ảnh hưởng, Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông, postmortem không đổ lỗi, cải tiến runbook và diễn tập.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **incident management**, **business continuity management (BCM)/business continuity plan (BCP)** và **disaster recovery plan (DRP)** bằng mục tiêu, đầu ra và phạm vi quản lý.
2. Nhận diện lúc nào một incident thông thường cần kích hoạt thêm kế hoạch liên tục kinh doanh hoặc khôi phục thảm họa.
3. Sử dụng **business impact analysis (BIA)** cùng các khái niệm **RTO, RPO, MTPD và mức phục vụ tối thiểu** để giải thích thứ tự ưu tiên phục hồi.
4. Xác định trách nhiệm phối hợp của Incident Commander, người phụ trách liên tục kinh doanh, DR lead, chủ dịch vụ, chủ dữ liệu, support và communications lead.
5. Đánh giá rủi ro của failover, restore, replay, failback, vận hành thủ công và các phụ thuộc dùng chung.
6. Thiết kế tiêu chí xác nhận cả **năng lực kỹ thuật đã phục hồi** và **hoạt động kinh doanh đã vận hành an toàn**.
7. Xây dựng checklist, runbook và kịch bản diễn tập có thể kiểm chứng.

## 2. Ba khái niệm và câu hỏi cốt lõi

| Tiêu chí | Ứng phó sự cố | Liên tục kinh doanh | Khôi phục thảm họa |
|---|---|---|---|
| **Câu hỏi chính** | Dịch vụ đang lỗi thế nào và làm sao giảm ảnh hưởng, khôi phục nhanh, an toàn? | Hoạt động kinh doanh quan trọng sẽ tiếp tục thế nào khi nguồn lực thông thường bị gián đoạn? | Hạ tầng, ứng dụng, dữ liệu và phụ thuộc sẽ được phục hồi bằng cách nào khi môi trường chính không còn đáp ứng? |
| **Đối tượng bảo vệ** | Người dùng, chất lượng dịch vụ và tính toàn vẹn vận hành | Khả năng thực hiện quy trình kinh doanh, con người, đối tác và cam kết thiết yếu | Năng lực xử lý, lưu trữ, kết nối, cấu hình và dữ liệu phục vụ quy trình kinh doanh |
| **Phạm vi** | Một lỗi dịch vụ nhỏ đến gián đoạn diện rộng | Công nghệ, con người, địa điểm, quy trình thủ công, nhà cung cấp và liên lạc | Chủ yếu năng lực công nghệ và dữ liệu, gồm cả hệ thống phụ thuộc |
| **Điều kiện khởi động** | Tác động/rủi ro dịch vụ đủ cần phản ứng có điều phối | Nguy cơ không duy trì được hoạt động thiết yếu ở mức hoặc thời hạn chấp nhận | Mất/suy giảm nghiêm trọng năng lực công nghệ khiến cần chuyển hoặc tái tạo môi trường phục vụ |
| **Nhịp hoạt động** | Phút/giờ tùy SEV và tác động | Theo thời hạn chịu đựng của quy trình kinh doanh | Theo RTO, RPO và chiến lược khôi phục đã thiết kế |
| **Người điều phối điển hình** | Incident Commander (IC) | Business continuity/crisis lead cùng chủ quy trình nghiệp vụ | DR lead, hạ tầng, ứng dụng, bảo mật và chủ dữ liệu |
| **Đầu ra** | Tác động được giảm, dịch vụ được xác nhận restored, thông tin và timeline đầy đủ | Hoạt động thiết yếu được duy trì ở mức chấp nhận hoặc chuyển sang phương án thay thế | Hệ thống/dữ liệu được phục hồi, kiểm thử và bàn giao cho vận hành |
| **Tài liệu chính** | Incident record, escalation matrix, runbook, timeline, postmortem | BIA, BCP, danh sách ưu tiên, phương án vận hành thay thế, kế hoạch truyền thông | DRP, sơ đồ phụ thuộc, backup/restore, failover/failback runbook, kết quả DR drill |

Đây là ánh xạ phổ biến, không phải quy định cứng về tên vai trò. Một tổ chức nhỏ có thể giao nhiều trách nhiệm cho một nhóm, nhưng **mục tiêu và quyền quyết định của từng loại hoạt động vẫn phải rõ**.

### 2.1. Business continuity rộng hơn disaster recovery

**BCM** là hoạt động quản lý liên tục nhằm hiểu, chuẩn bị, thực hành và cải thiện khả năng duy trì hoạt động kinh doanh trước gián đoạn. **BCP** là kế hoạch cụ thể mô tả cách tiếp tục những chức năng cần thiết. **DR** thường là một cấu phần kỹ thuật hỗ trợ BCP, tập trung vào khôi phục công nghệ và dữ liệu; **DRP** là kế hoạch thực thi khôi phục tương ứng.

Ví dụ mất hệ thống nhận đơn:

- BCP có thể yêu cầu nhân viên tiếp nhận yêu cầu qua điện thoại, ghi phiếu có mã duy nhất, xác định giới hạn số đơn và hẹn đối chiếu khi hệ thống trở lại.
- DRP có thể yêu cầu dựng lại database từ backup, chuyển vùng ứng dụng, cấp lại khóa truy cập, kiểm tra kết nối tới nhà cung cấp và khôi phục lưu lượng.
- Incident management ghi nhận diễn biến, phân vai, quyết định và mức ảnh hưởng, đồng thời điều phối việc lựa chọn, kiểm chứng và thông báo các phương án.

**Quy trình giấy tờ hoạt động được** không có nghĩa các giao dịch điện tử đã khôi phục. **Database phục hồi được** không có nghĩa quy trình bán hàng đã hoạt động đầy đủ. Hai kết quả phải được đánh giá riêng.

### 2.2. Không phải mọi incident đều là disaster

Một phiên bản phần mềm làm API trả lỗi trong vài phút, rollback an toàn và SLI trở lại bình thường: đây có thể là một incident cần khai báo nhưng không cần DR. Một mất điện kéo dài trên toàn khu vực, nguồn chính không thể phục hồi trong thời hạn kinh doanh cho phép: có thể phải kích hoạt cả incident command, BCP và DR.

Mặt khác, liên tục kinh doanh có thể được kích hoạt bởi tình huống **không bắt nguồn từ lỗi ứng dụng**, ví dụ địa điểm làm việc không thể sử dụng, thiếu nhân sự chủ chốt hoặc nhà cung cấp logistics ngừng phục vụ. Kế hoạch kinh doanh phải xem xét các phụ thuộc phi kỹ thuật, thay vì giả định tất cả rủi ro đều xuất phát từ hệ thống IT.

## 3. Quan hệ giữa ba luồng công việc

~~~mermaid
flowchart TD
    A["Gián đoạn hoặc nguy cơ nghiêm trọng"] --> B["Phát hiện, xác minh, khai báo incident"]
    B --> C["Incident Command: đánh giá tác động, SEV, điều phối"]
    C --> D{"Hoạt động thiết yếu có nguy cơ vượt mức chịu đựng?"}
    D -- "Có" --> E["Kích hoạt BCP: duy trì quy trình kinh doanh"]
    D -- "Chưa" --> F["Giảm thiểu bằng vận hành thông thường"]
    C --> G{"Hệ thống chính có khả năng phục hồi an toàn trong thời hạn?"}
    G -- "Không hoặc rủi ro cao" --> H["Kích hoạt DRP: phục hồi công nghệ/dữ liệu"]
    G -- "Có" --> F
    E --> I["Đối chiếu năng lực nghiệp vụ và dữ liệu"]
    H --> I
    F --> I
    I --> J{"Hành trình người dùng và kiểm soát an toàn đã đạt?"}
    J -- "Chưa" --> C
    J -- "Đạt" --> K["Xác nhận restored, bàn giao hậu quả còn lại"]
    K --> L["Postmortem, cải tiến BCP/DRP/runbook, diễn tập"]
~~~

Sơ đồ thể hiện **những quyết định có thể tiến hành song song**, không yêu cầu chờ hoàn tất từng nhánh mới sang bước khác. Chẳng hạn, khi DR lead chuẩn bị vùng dự phòng, continuity lead có thể kích hoạt phương án tiếp nhận đơn thủ công và communications lead cập nhật khách hàng.

Quyết định kích hoạt BCP/DRP có thể được đưa ra **trước khi chắc chắn nguyên nhân gốc**. Nhóm cần đủ bằng chứng để đánh giá hậu quả nếu tiếp tục chờ, khả năng phục hồi thông thường, rủi ro của chuyển đổi và quyền quyết định theo chính sách.

## 4. Phân biệt incident response với khôi phục kỹ thuật thường ngày

Một on-call có thể sửa lỗi, restart tiến trình hoặc rollback trong phạm vi vận hành thông thường. **Incident response** bổ sung năng lực tổ chức khi mức ảnh hưởng, tính không chắc chắn, số nhóm liên quan hoặc rủi ro tăng cao.

Chuỗi ứng phó điển hình:

1. **Detect:** phát hiện qua SLI/SLO, alert, synthetic checks, người dùng, support hoặc nhà cung cấp.
2. **Triage:** xác minh dịch vụ, tác động, phạm vi người dùng, dữ liệu và xu hướng; ghi mốc thời gian.
3. **Declare:** phân cấp SEV và chỉ định IC, technical lead, communications lead, scribe khi cần.
4. **Mitigate:** giảm ảnh hưởng nhanh bằng biện pháp có kiểm soát, chưa nhất thiết biết root cause.
5. **Restore & validate:** xác minh hành trình người dùng, SLI, dữ liệu, backlog và độ ổn định.
6. **Close & learn:** thông báo, bàn giao việc còn lại, postmortem không đổ lỗi, cập nhật runbook.

Nếu cách giảm thiểu thông thường không khả thi vì **môi trường chính đã mất năng lực**, đây là tín hiệu cần đánh giá DR. Nếu khách hàng hoặc nhân viên **không thể tiếp tục chức năng thiết yếu trong giới hạn chịu đựng**, đây là tín hiệu xem xét BCP. **Chỉ mức SEV cao không tự chứng minh đã cần DR**, bởi một SEV1 do cấu hình có thể được rollback trong thời gian ngắn.

### 4.1. Sự cố, khủng hoảng và thảm họa là các mức tổ chức khác nhau

Tên gọi *major incident*, *crisis* và *disaster* có thể khác giữa các tổ chức:

- **Major incident:** incident tác động đáng kể, cần tăng cường chỉ huy, ưu tiên nguồn lực và truyền thông.
- **Crisis:** tình huống vượt phạm vi xử lý thường nhật, có thể cần quyết định cấp tổ chức về con người, đối tác, vận hành kinh doanh hoặc uy tín.
- **Disaster:** gián đoạn nghiêm trọng đòi hỏi chiến lược khôi phục năng lực quan trọng, thường vượt khả năng xử lý thông thường tại môi trường chính.

Không nên gắn đồng nhất “SEV1 = thảm họa”. Định nghĩa kích hoạt từng kế hoạch cần được tổ chức phê duyệt trước, kèm quyền ủy nhiệm và phương án thay thế khi đầu mối không liên hệ được.

## 5. BIA: cơ sở xác định phải bảo vệ điều gì trước

**Business Impact Analysis (BIA)** là hoạt động phân tích ảnh hưởng khi một hoạt động kinh doanh bị gián đoạn theo thời gian. BIA giúp ưu tiên các quy trình, dịch vụ, dữ liệu và phụ thuộc cần tiếp tục hoặc phục hồi trước.

Ví dụ, nếu một nền tảng bán lẻ vận hành nhiều chức năng, gián đoạn ở hệ thống thanh toán có thể ngay lập tức chặn doanh thu; hệ thống báo cáo tổng hợp hàng tuần có thể chịu trễ lâu hơn, trừ khi đang tới hạn báo cáo bắt buộc.

Một BIA hữu ích thường thu thập:

| Nội dung | Câu hỏi cần trả lời |
|---|---|
| **Quy trình kinh doanh** | Công việc thiết yếu nào bị gián đoạn? Người dùng hoặc bộ phận nào phụ thuộc? |
| **Hậu quả theo thời gian** | Sau 15 phút, 2 giờ, 1 ngày, 3 ngày thì ảnh hưởng tài chính, vận hành, pháp lý hoặc uy tín thay đổi thế nào? |
| **Mức phục vụ tối thiểu** | Có thể duy trì những chức năng nào, năng lực phục vụ ít nhất bao nhiêu? |
| **Dữ liệu** | Mất hoặc không nhất quán bao nhiêu dữ liệu thì không chấp nhận được? Có cách đối soát/tái dựng không? |
| **Nguồn lực và phụ thuộc** | Nhân sự, địa điểm, điện/mạng, danh tính/IAM, DNS, chứng chỉ, database, nhà cung cấp nào phải sẵn sàng? |
| **Phương án thay thế** | Có kênh tiếp nhận thủ công, vùng dự phòng hoặc đối tác khác? Giới hạn an toàn của chúng là gì? |
| **Ưu tiên** | Phải phục hồi cái gì trước để tránh hậu quả nặng nhất? Ai phê duyệt thứ tự đó? |

BIA cần được thực hiện **trước khi có thảm họa**, kiểm tra lại khi sản phẩm, nghĩa vụ, người dùng hoặc kiến trúc thay đổi. Chỉ dựa vào sơ đồ microservices mà không hỏi bộ phận nghiệp vụ thường dẫn đến thứ tự phục hồi sai.

### 5.1. Ví dụ thứ tự ưu tiên dựa trên BIA

Giả sử có ba quy trình:

| Quy trình | Hậu quả nếu gián đoạn | Phương án duy trì tạm | Ưu tiên khôi phục ví dụ |
|---|---|---|---|
| Xác nhận thanh toán | Giao dịch không rõ kết quả, nguy cơ ghi trùng và mất doanh thu | Dừng retry không an toàn, tra cứu trạng thái từ nhà cung cấp | Rất cao |
| Tra cứu trạng thái đơn | Khách hàng không biết tình trạng giao dịch, support quá tải | Status page hoặc kênh hỗ trợ có giới hạn | Cao |
| Dashboard phân tích nội bộ theo tuần | Quyết định nội bộ bị chậm, ít tác động tức thời nếu chưa tới hạn | Dùng báo cáo gần nhất có gắn thời điểm | Có thể thấp hơn |

Đây là **ví dụ minh họa**, không phải thứ tự áp dụng cho mọi công ty. Nếu dashboard phục vụ một nghĩa vụ tới hạn hôm đó, nó có thể trở thành hoạt động ưu tiên cao.

## 6. RTO, RPO, MTPD và mức phục vụ tối thiểu

Những khái niệm này giúp nối yêu cầu kinh doanh với phương án kỹ thuật; tất cả cần **định nghĩa phạm vi và phương pháp kiểm chứng**.

| Thuật ngữ | Ý nghĩa | Câu hỏi sử dụng |
|---|---|---|
| **RTO – Recovery Time Objective** | Thời gian mục tiêu để khôi phục chức năng hoặc dịch vụ sau gián đoạn, theo mốc do tổ chức quy định | Phải đưa chức năng trở lại trước thời điểm nào? |
| **RPO – Recovery Point Objective** | Mức mất dữ liệu tối đa theo thời gian được chấp nhận cho phương án khôi phục từ một điểm dữ liệu | Có thể phải phục hồi về bản dữ liệu cũ tối đa bao lâu? |
| **MTPD – Maximum Tolerable Period of Disruption** | Khoảng gián đoạn tối đa có thể chịu đựng trước khi hậu quả trở nên không thể chấp nhận | Bao lâu thì hoạt động kinh doanh sẽ vượt mức chịu đựng? |
| **MBCO – Minimum Business Continuity Objective** | Mức năng lực hoặc dịch vụ tối thiểu cần duy trì trong giai đoạn gián đoạn | Phải tiếp tục được bao nhiêu phần công việc, với những kiểm soát nào? |
| **SLI/SLO** | Chỉ số chất lượng và mục tiêu chất lượng trong cửa sổ đo | Dịch vụ đang đáp ứng kỳ vọng người dùng ở mức nào? |
| **SLA** | Cam kết mức dịch vụ theo thỏa thuận với bên nhận dịch vụ | Nghĩa vụ cụ thể về mức dịch vụ, hỗ trợ hoặc thông tin là gì? |

### 6.1. Ví dụ đọc các mục tiêu cùng nhau

Giả sử BIA cho quy trình nhận đơn chỉ ra:

- MTPD được xác định là **4 giờ** trong kịch bản mất môi trường chính.
- RTO mục tiêu của **hành trình nhận đơn tối thiểu** là **1 giờ**.
- MBCO yêu cầu duy trì ít nhất **30% năng lực nhận yêu cầu** trong giai đoạn khẩn cấp, với cách ghi nhận và đối soát hợp lệ.
- RPO mục tiêu đối với cơ sở dữ liệu đơn hàng là **5 phút** trong kịch bản đã phê duyệt.

Các con số trên là **giả định để học**, không phải chuẩn cho dịch vụ thanh toán. Ý nghĩa của chúng:

1. Đội phải chuẩn bị cách để hoạt động nhận đơn tối thiểu có thể trở lại trong mục tiêu 1 giờ, lý tưởng trước khi đạt giới hạn chịu đựng 4 giờ.
2. BCP cần chỉ rõ cách tiếp nhận phần đơn hàng có thể xử lý an toàn khi nền tảng chính chưa phục hồi.
3. DRP cần có kiến trúc, sao lưu/replication và diễn tập phù hợp để hướng tới mất dữ liệu không quá 5 phút theo định nghĩa đã thống nhất.
4. IC phải xem tiến độ thực tế và hậu quả dữ liệu trong incident; **RTO/RPO là mục tiêu đã thiết kế, không phải bằng chứng hoặc lời hứa chắc chắn sẽ đạt**.

### 6.2. Những nhầm lẫn nguy hiểm

**RTO khác thời gian thật sự phục hồi.** RTO 1 giờ không có nghĩa incident chắc chắn sẽ kết thúc sau 1 giờ; phải đo thực tế thời điểm bắt đầu tác động và thời điểm chức năng đạt tiêu chí đã thống nhất.

**RPO không có nghĩa dữ liệu nào cũng được phép mất.** RPO đo giới hạn khoảng thời gian mất dữ liệu trong kịch bản khôi phục; một số dữ liệu tài chính, hồ sơ bắt buộc hoặc giao dịch trạng thái chưa rõ có thể đòi hỏi đối soát và khôi phục đầy đủ theo yêu cầu riêng.

**RPO bằng 0 cần chứng minh bằng kiến trúc và phép thử.** Replication bất đồng bộ, backup hằng giờ hoặc snapshot định kỳ không thể tự bảo đảm RPO bằng 0 khi vùng chính mất đột ngột. Replication đồng bộ cũng có đánh đổi độ trễ, tính sẵn sàng và phạm vi lỗi chung.

**MBCO không có nghĩa có thể làm mọi thao tác thủ công.** Phương án nhận đơn bằng giấy hoặc bảng tính phải có kiểm soát về danh tính, phân quyền, chống trùng, dữ liệu nhạy cảm và đối soát khi hệ thống trở lại.

### 6.3. Khái niệm mục tiêu trước và sau khôi phục

Sử dụng một đường thời gian khái quát:

~~~text
T0                  T1                         T2
|-------------------|--------------------------|
Gián đoạn bắt đầu   Kích hoạt BCP/DRP          Dịch vụ đạt tiêu chí restored

RTO: mục tiêu cho khoảng từ mốc gián đoạn được định nghĩa đến
     lúc chức năng đạt mức khôi phục được định nghĩa.
MTPD: giới hạn chịu đựng của hoạt động kinh doanh trong kịch bản.
RPO: độ lùi thời gian của điểm dữ liệu phục hồi so với điểm mất dữ liệu,
     không phải thời gian hệ thống ngừng phục vụ.
~~~

Tùy tổ chức, mốc tính RTO có thể được quy định theo thời điểm sự cố bắt đầu hoặc mốc kích hoạt cụ thể; **cần ghi nguyên định nghĩa**. Không lấy thời gian chạy lệnh restore làm toàn bộ thời gian khôi phục nếu còn xác minh, chuyển tuyến và kiểm tra nghiệp vụ.

## 7. Khi nào kích hoạt BCP, khi nào kích hoạt DRP?

Kích hoạt là **quyết định vận hành có thẩm quyền**, không phải phản ứng tùy hứng khi thấy CPU tăng hoặc alert đỏ. Chính sách cần quy định người quyết định, người dự phòng, quyền tự động kích hoạt và ngưỡng được diễn đạt bằng tác động thực tế.

### 7.1. Bảng quyết định tham khảo

| Tình huống | Incident management | BCP | DRP | Lý do |
|---|---|---|---|---|
| Rollout lỗi, có rollback an toàn trong vài phút | Có nếu tác động đủ khai báo | Thường chưa cần | Thường chưa cần | Môi trường chính còn dùng được và có biện pháp giảm thiểu nhanh |
| Mất vùng chính, ETA phục hồi không rõ, năng lực nhận đơn bị ngừng | Có | Có thể cần ngay | Cần đánh giá kích hoạt | Phải vừa duy trì quy trình thiết yếu, vừa phục hồi công nghệ |
| Tòa nhà văn phòng không sử dụng được nhưng hệ thống IT còn hoạt động | Có thể có sự cố hoạt động kinh doanh | Có thể cần | Thường không cần nếu hệ thống IT vẫn an toàn | Gián đoạn nhân sự/địa điểm thuộc continuity |
| Database có dấu hiệu hỏng dữ liệu nhưng máy chủ vẫn chạy | Có, ưu tiên bảo toàn dữ liệu | Có thể cần chế độ hạn chế nghiệp vụ | Có thể cần khôi phục từ bản sao/backup | Tính đúng dữ liệu quan trọng hơn trạng thái up/down |
| Nhà cung cấp thanh toán ngừng đáp ứng trên diện rộng | Có | Có thể cần phương án tiếp nhận/hoãn đơn | Chỉ cần khi có chiến lược chuyển đổi công nghệ phù hợp | DR hạ tầng nội bộ không tự khắc phục được lỗi nhà cung cấp |
| Tấn công mã hóa dữ liệu, môi trường chính không còn tin cậy | Có; kích hoạt quy trình an ninh phù hợp | Thường cần bảo vệ quy trình thiết yếu | Có thể cần môi trường khôi phục sạch | Khôi phục kỹ thuật phải phối hợp điều tra/bảo toàn bằng chứng |
| Diễn tập vùng dự phòng theo lịch, không ảnh hưởng người dùng | Không tự động là incident | Diễn tập theo kế hoạch | Diễn tập DR | Kịch bản có kế hoạch, có tiêu chí dừng và rollback |

Không dùng bảng làm quy tắc máy móc. Đối với nhà cung cấp thanh toán, có thể tồn tại phương án kỹ thuật chuyển sang đối tác khác; khi đó DR hoặc kế hoạch ứng phó phụ thuộc có thể được kích hoạt theo thiết kế. Điều quyết định là **có phương án hợp lệ, an toàn và được phép thực hiện hay không**.

### 7.2. Thời điểm nên ra quyết định

Đội ứng phó nên xác định trước các **decision checkpoint**, ví dụ:

- Sau khi đánh giá ban đầu, có bằng chứng phục hồi bằng rollback hay tự sửa trong thời hạn chịu đựng không?
- Nếu môi trường chính mất hẳn, dự phòng đã sẵn sàng và dữ liệu có đáp ứng RPO yêu cầu không?
- Chậm kích hoạt thêm 15 phút có thể khiến bỏ lỡ RTO hoặc MTPD không?
- Nếu chuyển sang xử lý thủ công, năng lực MBCO và cơ chế chống sai/trùng có đáp ứng không?
- Nếu cùng lúc khôi phục IT và chuyển nghiệp vụ sang dự phòng, có nguy cơ tạo hai nguồn ghi hoặc mất dấu giao dịch không?

Các mốc thời gian là lựa chọn theo BIA và loại dịch vụ; không có ngưỡng “15 phút” phổ quát. **Chi phí chờ cũng là rủi ro**: một kế hoạch chuyển vùng cần 45 phút không thể chờ đến phút 55 mới bắt đầu nếu RTO là 60 phút.

## 8. Cơ cấu chỉ huy và phối hợp xuyên nhóm

Incident Command giúp nhóm kỹ thuật và nghiệp vụ có **bức tranh chung về tình hình**, tránh quyết định xung đột. Khi kích hoạt BCP hoặc DRP, cần phân định thêm chủ sở hữu và thẩm quyền:

| Vai trò | Trách nhiệm điển hình |
|---|---|
| **Incident Commander (IC)** | Điều phối tổng thể hoạt động incident theo phạm vi được giao, phân cấp, ưu tiên giảm tác hại, theo dõi quyết định và nhịp cập nhật |
| **Technical/Operations Lead** | Chẩn đoán, đề xuất giảm thiểu, xác nhận SLI/hành trình sau thao tác |
| **DR Lead** | Điều phối hạ tầng, khôi phục dữ liệu, chuyển vùng, kiểm chứng kỹ thuật và failback theo DRP |
| **Business Continuity Lead / Business Process Owner** | Xác định hoạt động thiết yếu, kích hoạt phương án thay thế, kiểm tra MBCO và quy tắc vận hành tạm |
| **Data Owner** | Đặt giới hạn mất dữ liệu, phê duyệt phương án đối soát và kiểm tra tính toàn vẹn theo chính sách |
| **Security Lead** | Đánh giá, cô lập và xử lý vấn đề an ninh khi có chỉ dấu liên quan; bảo vệ bằng chứng theo quy trình |
| **Communications Lead / Support Liaison** | Công bố thông tin đã xác nhận, hướng dẫn người dùng an toàn, tiếp nhận phản ánh và theo dõi hậu quả |
| **Scribe / Timeline Keeper** | Ghi thời điểm, giả thuyết, quyết định, người thực hiện, kết quả và các cam kết cần theo dõi |

Ở công ty nhỏ, một người có thể kiêm vai; ở tổ chức lớn, quản lý khủng hoảng hoặc chủ dịch vụ có thể giữ quyền quyết định cuối cùng cho BCP/DRP. **IC không mặc nhiên có quyền phê duyệt mọi thao tác dữ liệu hoặc quyết định kinh doanh**. Cần có ma trận thẩm quyền được thống nhất trước để vừa hành động nhanh, vừa không vượt quyền.

### 8.1. Nguồn trạng thái chung và các đường truyền thông

Một incident record hoặc kênh điều phối chung tối thiểu nên chứa:

- Mã incident, SEV, chức năng/người dùng bị ảnh hưởng, mốc thời gian và mức tin cậy của thông tin.
- Các vai trò và người dự phòng; phương thức liên hệ khi hệ thống chat chính bị gián đoạn.
- Trạng thái BCP và DRP: **chưa kích hoạt**, **đang chuẩn bị**, **đã kích hoạt**, **đang chuyển đổi**, **đang xác minh** hoặc **đã kết thúc**, với định nghĩa nội bộ rõ.
- Mốc RTO/RPO/MTPD liên quan và tiến độ thực tế; phân biệt mục tiêu với ETA ước tính.
- Các quyết định thay đổi, điều kiện dừng, dữ liệu có nguy cơ và đường rollback.
- Thông báo đến khách hàng/đối tác, mốc cập nhật tiếp, ticket và phần việc cần đối soát.

Nếu hệ thống quản lý incident nằm trên chính hạ tầng bị sự cố, cần **kênh liên lạc và nơi lưu bản kế hoạch ngoài phụ thuộc chính**, có kiểm soát truy cập phù hợp. Một DRP không thể truy cập khi vùng chính mất hoàn toàn là kế hoạch khó thực thi.

## 9. DRP phải giải quyết cả ứng dụng, dữ liệu và các phụ thuộc chung

Khôi phục thảm họa không đơn giản là “bật máy chủ ở region B”. Những thành phần cần xem xét:

1. **Compute/runtime:** máy ảo, container orchestration, image, registry, tài nguyên vùng dự phòng.
2. **Network/định tuyến:** DNS, load balancer, ingress, VPN, firewall, endpoint và đường kết nối tới khách hàng.
3. **Dữ liệu:** database, object storage, queue, search index, backup, replication lag, integrity checks.
4. **Danh tính và bí mật:** IAM, KMS/khóa mã hóa, secret manager, chứng chỉ; phải truy cập được theo quyền phù hợp.
5. **Phụ thuộc ngoài:** thanh toán, email/SMS, kho hàng, định danh, hệ thống của đối tác.
6. **Khả năng quan sát:** metric, log, trace, synthetic probes và quyền truy cập trong vùng mới.
7. **Khả năng vận hành:** on-call, tài khoản break-glass theo chính sách, runbook và quyền thực hiện thay đổi.
8. **Dữ liệu nghiệp vụ:** kiểm thử đầu cuối, tính nhất quán đơn hàng, tính duy nhất giao dịch và tác vụ bất đồng bộ.

Một vùng dự phòng có compute và database nhưng thiếu khóa KMS, không có cấu hình DNS hoặc không gửi được SMS xác thực có thể **không phục vụ được hành trình quan trọng**. Vì vậy, danh sách phụ thuộc phải xuất phát từ BIA và sơ đồ phục vụ người dùng, không chỉ từ thành phần hạ tầng chính.

### 9.1. Chiến lược khôi phục phổ biến

| Phương án | Đặc điểm | Đánh đổi cần đánh giá |
|---|---|---|
| **Backup & restore** | Khôi phục từ bản sao đã lưu, có thể dựng lại môi trường | Chi phí vận hành thấp hơn một số phương án thường trực; thời gian restore và khoảng dữ liệu mất có thể lớn |
| **Pilot light** | Duy trì lõi tối thiểu, mở rộng thành hệ thống phục vụ khi kích hoạt | Cần thời gian tăng năng lực, cấu hình phụ thuộc và kiểm chứng |
| **Warm standby** | Duy trì môi trường dự phòng một phần hoặc đầy đủ, chưa nhận toàn bộ lưu lượng | Chi phí dự phòng; cần kiểm tra độ mới dữ liệu và khả năng tăng tải |
| **Hot standby / active-passive** | Môi trường dự phòng luôn sẵn sàng chuyển đổi theo điều kiện | Chi phí cao hơn; khó khăn về replication, routing và chống split-brain |
| **Active-active** | Nhiều môi trường cùng phục vụ trong vận hành bình thường | Yêu cầu quản trị nhất quán, phân vùng dữ liệu, hành vi khi mạng chia cắt và phụ thuộc chung |

Tên gọi, thời gian khôi phục và mức mất dữ liệu **không có một chuẩn cố định cho mọi kiến trúc**. Phải chứng minh RTO/RPO dự kiến qua thiết kế và diễn tập trên khối lượng dữ liệu, lưu lượng và điều kiện thực tế.

### 9.2. Backup và replication giải quyết các rủi ro khác nhau

- **Replication** có thể giúp vùng dự phòng chứa dữ liệu gần hiện tại hơn, nhưng lỗi logic, thao tác xóa nhầm hoặc dữ liệu bị mã hóa độc hại cũng có thể được sao chép sang vùng dự phòng.
- **Backup có phiên bản/khả năng khôi phục độc lập** cho phép quay về điểm dữ liệu trước một lỗi logic hoặc hỏng dữ liệu, nhưng phải kiểm chứng backup đọc được, đủ dữ liệu và có thể restore trong thời gian phù hợp.
- **Bản sao không thay thế kiểm tra phục hồi.** Snapshot tồn tại không đảm bảo khóa giải mã, schema, phụ thuộc và quy trình tái tạo đều có thể dùng khi cần.

Đối với hệ thống quan trọng, cần xác định các miền lỗi độc lập, quyền thay đổi/xóa backup, độ mới bản sao, thử nghiệm restore và phương án xử lý dữ liệu phát sinh sau điểm phục hồi.

### 9.3. Split-brain và tính đúng dữ liệu khi failover

*Split-brain* có thể xảy ra khi hai phía đều tin rằng mình là nơi được phép ghi chính, đặc biệt khi kết nối giữa các vùng bị chia cắt. Điều này có thể làm phát sinh đơn hàng trùng, xung đột hoặc mất dữ liệu khi hợp nhất.

Trước khi mở ghi ở môi trường mới, cần đánh giá:

- Đã **fence** hoặc cô lập quyền ghi của môi trường cũ theo thiết kế chưa?
- Có xác định được **nguồn dữ liệu có thẩm quyền** và vị trí lưu bản ghi mới nhất không?
- Replication lag và RPO thực tế là bao nhiêu? Những giao dịch đang ở trạng thái không rõ cần đối soát thế nào?
- Thao tác retry/replay có khóa idempotency và cơ chế chống tác dụng phụ trùng không?
- Nếu môi trường cũ quay lại, ai được quyền mở ghi và theo trình tự nào?

Một chuyển vùng làm API trả 200 nhưng tạo giao dịch trùng **không phải khôi phục thành công**.

## 10. BCP khi công nghệ chưa thể phục hồi

BCP có thể giúp hoạt động kinh doanh tiếp tục **an toàn ở mức tối thiểu**, ngay cả khi kế hoạch DR cần thêm thời gian.

Các phương án có thể gồm:

- Chuyển tiếp yêu cầu qua đường tiếp nhận khác có kiểm soát: điện thoại, điểm giao dịch, biểu mẫu dự phòng hoặc đối tác thay thế.
- Ưu tiên nhóm người dùng/chức năng thiết yếu, giảm hoặc tạm dừng tính năng phụ.
- Duy trì chỉ đọc thông tin đã xác nhận trong khi tạm dừng ghi dữ liệu rủi ro cao.
- Chuyển ca làm việc, bố trí địa điểm/nhân sự thay thế hoặc sử dụng nhà cung cấp dự phòng.
- Ghi nhận công việc bị hoãn để theo dõi và khôi phục sau, thay vì “làm như chưa có gì xảy ra”.

### 10.1. Ví dụ nhận đơn thủ công có kiểm soát

Trong thời gian checkout điện tử ngừng hoạt động, đội kinh doanh có thể tiếp nhận yêu cầu qua một kênh dự phòng với các điều kiện:

| Kiểm soát | Lý do |
|---|---|
| Mỗi yêu cầu có **mã duy nhất** và timestamp | Tránh nhập trùng khi đồng bộ vào hệ thống chính |
| Chỉ nhận trường dữ liệu thực sự cần thiết | Giảm rủi ro bảo mật và sai sót |
| Tách rõ **“đã nhận yêu cầu”** với **“đã xác nhận thanh toán”** | Không báo thành công khi chưa có bằng chứng giao dịch |
| Đặt giới hạn số lượng/giá trị và phạm vi khách hàng | Bảo đảm năng lực tối thiểu an toàn, tránh quá tải |
| Có người phê duyệt các ngoại lệ | Không biến phương án tạm thành đường vượt kiểm soát |
| Có quy trình đối soát trước khi nhập lại | Ngăn trùng đơn, trùng tiền, sai tồn kho |
| Có thông điệp hướng dẫn rõ cho khách hàng | Người dùng biết giao dịch nào được ghi nhận, giao dịch nào còn chờ |

Không giả định “thủ công” đồng nghĩa “luôn an toàn”. Sử dụng bảng tính công khai, chia sẻ dữ liệu cá nhân qua chat hoặc không kiểm soát phiên bản có thể tạo sự cố thứ hai về bảo mật và dữ liệu.

### 10.2. Điểm kết thúc của BCP

BCP không nên bị tắt chỉ vì hệ thống IT đã khởi động lại. Chủ quy trình kinh doanh cần xác nhận:

- Năng lực xử lý thông thường đã đủ để tiếp nhận toàn bộ hoặc phần lớn khối lượng theo tiêu chí.
- Những công việc được ghi nhận trong chế độ tạm đã được đối soát và nhập lại theo quy tắc.
- Dữ liệu không còn hai nguồn trạng thái có thể gây xung đột.
- Khách hàng, nhà cung cấp và nhân viên đã nhận hướng dẫn trở về quy trình thường nhật.
- Rủi ro và đầu việc còn tồn có chủ sở hữu, mốc kiểm tra và phương án xử lý.

## 11. Failover khác failback và vì sao không nên vội quay về

**Failover** là chuyển khả năng phục vụ từ môi trường đang lỗi sang môi trường dự phòng. **Failback** là chuyển về môi trường chính ban đầu hoặc một môi trường mới được chỉ định làm chính sau khi tình hình ổn định.

Hai thao tác có rủi ro khác nhau:

| Hoạt động | Mục tiêu | Kiểm tra quan trọng |
|---|---|---|
| **Failover** | Khôi phục phục vụ tại một môi trường có thể hoạt động an toàn | Tính sẵn sàng vùng mới, độ mới và tính đúng dữ liệu, khả năng chặn ghi ở vùng cũ, định tuyến, năng lực tải |
| **Vận hành ở môi trường DR** | Giữ dịch vụ ổn định sau khi chuyển | SLI/SLO, giới hạn công suất, các tác vụ nền, backup tiếp tục chạy, hỗ trợ và monitoring |
| **Failback** | Trở về môi trường mục tiêu lâu dài theo kế hoạch | Hướng đồng bộ dữ liệu, không mất giao dịch đã phát sinh tại vùng DR, khả năng đảo ngược, cửa sổ chuyển và kiểm tra đầu cuối |

Không mặc định failback ngay khi vùng cũ có tín hiệu khỏe trở lại. Nếu vùng DR đã nhận hàng nghìn giao dịch mới, vùng cũ có thể đang chứa dữ liệu **cũ hơn**; chuyển vội có thể làm mất/ghi đè giao dịch. Failback nên là một thay đổi được lên kế hoạch, có đánh giá tính nhất quán, người chịu trách nhiệm, rollback và quyền phê duyệt tương xứng.

### 11.1. Một chuỗi quyết định an toàn

~~~mermaid
sequenceDiagram
    participant IC as Incident Commander
    participant DR as DR Lead
    participant DATA as Data Owner
    participant BC as Continuity Lead
    participant COM as Communications
    IC->>DR: Đánh giá khả năng phục hồi môi trường chính
    DR-->>IC: ETA, phương án failover, giới hạn hạ tầng
    IC->>DATA: Kiểm tra dữ liệu và rủi ro split-brain
    DATA-->>IC: Độ mới, nguồn ghi, điều kiện cho phép chuyển
    IC->>BC: Đánh giá tác động nghiệp vụ và MBCO
    BC-->>IC: Kích hoạt phương án kinh doanh tạm thời nếu cần
    IC->>COM: Công bố trạng thái đã xác nhận, mốc cập nhật
    DR->>DR: Chuyển đổi có kiểm soát theo thẩm quyền
    DR-->>IC: Năng lực vùng mới và tín hiệu kỹ thuật
    DATA-->>IC: Kết quả kiểm chứng tính toàn vẹn
    BC-->>IC: Các luồng nghiệp vụ đã hoạt động an toàn
    IC->>COM: Cập nhật phục hồi và hậu quả còn theo dõi
~~~

Sơ đồ thể hiện **thông tin phải đi qua các vai trò**; quyền cho phép failover/failback trong thực tế phụ thuộc chính sách doanh nghiệp và có thể không thuộc IC.

## 12. Tình huống xuyên suốt: gián đoạn toàn vùng của hệ thống bán hàng

**Bối cảnh giả định:** Nền tảng thương mại điện tử có ứng dụng tại vùng A; vùng B là môi trường dự phòng ở mức warm standby. Database được sao chép bất đồng bộ; BCP cho phép tiếp nhận một số yêu cầu qua kênh hỗ trợ nếu có thể bảo vệ tính đúng dữ liệu. Đây là kịch bản học tập, không phải mô tả một vụ việc có thật.

### 12.1. Mục tiêu đã thống nhất trong BIA

| Hoạt động | Mục tiêu minh họa | Điều kiện xác minh |
|---|---|---|
| Tiếp nhận yêu cầu mua hàng tối thiểu | MBCO: 30% năng lực bình thường với quy trình hợp lệ | Nhân viên tiếp nhận được yêu cầu có mã duy nhất và trạng thái rõ |
| Khôi phục hành trình tạo đơn điện tử | RTO: 60 phút sau mốc gián đoạn được định nghĩa | Người dùng có thể tạo đơn đúng và nhận trạng thái; SLI đạt ngưỡng khôi phục |
| Khôi phục dữ liệu đơn | RPO: 5 phút cho phương án DR đã thiết kế | Kiểm tra điểm đồng bộ, giao dịch phát sinh cuối cùng và phạm vi cần đối soát |
| Giới hạn gián đoạn kinh doanh | MTPD: 4 giờ cho hoạt động nhận đơn chính | Hoạt động chưa vượt giới hạn chịu đựng đã xác định |

Các con số dùng để học cách ra quyết định; mục tiêu thật phải do chủ quy trình và chuyên gia kỹ thuật xác nhận bằng BIA, kiến trúc và diễn tập.

### 12.2. Timeline ví dụ

| Thời điểm (UTC+7) | Dữ kiện và quyết định | Ai tham gia | Ý nghĩa |
|---|---|---|---|
| **09:00** | Vùng A mất khả năng phục vụ; giao dịch bắt đầu lỗi | Monitoring/on-call | Bắt đầu đo tác động thực |
| **09:04** | Alert, synthetic checks và support xác nhận nhiều luồng lỗi | On-call/support | Đối chiếu tín hiệu kỹ thuật với người dùng |
| **09:07** | Mở incident SEV1 theo tiêu chí giả định, chỉ định IC | IC, technical lead | Một đầu mối phối hợp |
| **09:12** | Phân tích thấy môi trường chính chưa có ETA phục hồi đáng tin cậy | Technical/DR lead | Đánh giá kịp RTO bằng cách thông thường |
| **09:15** | Continuity lead kích hoạt tiếp nhận yêu cầu tạm theo điều kiện MBCO | Chủ nghiệp vụ/support | Giảm gián đoạn hoạt động trong thời gian DR |
| **09:18** | DR lead đề xuất chuyển vùng B; Data Owner kiểm tra điểm đồng bộ và khả năng cô lập vùng A | DR lead/Data Owner | Tránh ghi hai nơi và giảm nguy cơ mất dữ liệu |
| **09:22** | Phê duyệt failover theo thẩm quyền, bắt đầu chuyển đổi | Chủ thẩm quyền/DR lead | Tiến hành phương án đã xác minh |
| **09:35** | Vùng B hoạt động; vẫn chưa mở ghi khi chưa hoàn thành kiểm tra dữ liệu | DR lead/Technical lead | Tách sẵn sàng hạ tầng khỏi phục hồi dịch vụ |
| **09:43** | Dữ liệu, kết nối nhà cung cấp và hành trình tạo đơn được kiểm tra | Data/Technical/Business | Đánh giá tính đúng và năng lực thực tế |
| **09:50** | Mở lưu lượng có kiểm soát; SLI phục hồi, theo dõi khả năng chịu tải | IC/DR lead | Tiến gần tiêu chí restored |
| **09:56** | IC xác nhận luồng tạo đơn điện tử restored với giới hạn được công bố | IC/Communications | Công bố kết quả dựa trên bằng chứng |
| **10:20** | Đối soát yêu cầu tiếp nhận thủ công và giao dịch ở vùng A chưa rõ trạng thái | Continuity/Data/Support | Xử lý hậu quả còn tồn |
| **Ngày tiếp theo** | Lên kế hoạch failback riêng; kiểm tra dữ liệu tạo mới ở vùng B | DR lead/Data Owner | Tránh tạo gián đoạn thứ hai |
| **Sau sự cố** | Postmortem, thay đổi DRP/BCP và diễn tập lại | Các chủ sở hữu | Nâng năng lực ứng phó lâu dài |

Ở ví dụ này, dịch vụ điện tử đạt tiêu chí restored vào **09:56**, tức **56 phút** sau mốc tác động 09:00 và nằm trong RTO mục tiêu 60 phút. Điều này **không tự chứng minh đạt RPO 5 phút**: phải đo riêng điểm dữ liệu phục hồi và những giao dịch cần đối soát.

### 12.3. Ba điểm dễ ra quyết định sai

**Sai lầm 1 — Chỉ nhìn uptime:** vùng B đã có pod Ready lúc 09:35, nhưng chưa chắc hệ thống thanh toán, dữ liệu và các phụ thuộc hoạt động đúng. Công bố restored ở mốc này sẽ thiếu bằng chứng.

**Sai lầm 2 — Giả định replication đồng nghĩa không mất dữ liệu:** nếu sao chép bất đồng bộ bị trễ, một số bản ghi ở vùng A có thể chưa tới vùng B. Cần phân loại giao dịch chưa rõ trạng thái và đối soát; không replay tất cả dữ liệu một cách mù quáng.

**Sai lầm 3 — Bỏ quên hoạt động thủ công:** 30% năng lực tiếp nhận yêu cầu theo BCP có thể giúp kinh doanh tiếp tục, nhưng những yêu cầu tạm cần được nhập lại và đối soát có kiểm soát. Nếu thiếu mã duy nhất, người dùng có thể nhận hai đơn hoặc không nhận đơn nào.

### 12.4. Thông điệp truyền thông ví dụ

Trong thời gian chuyển đổi:

> **09:25 (UTC+7) — Đang khôi phục.** Chúng tôi đang gặp gián đoạn với chức năng tạo đơn tại một khu vực hạ tầng. Đội kỹ thuật đã kích hoạt phương án khôi phục và đang xác minh dữ liệu giao dịch trước khi mở lại chức năng. Các yêu cầu đã gửi có trạng thái chưa rõ cần được kiểm tra qua kênh hỗ trợ; vui lòng không tạo lại giao dịch nếu chưa xác nhận kết quả. Chúng tôi sẽ cập nhật tiếp vào **09:40 (UTC+7)**.

Sau khi đạt tiêu chí:

> **09:56 (UTC+7) — Chức năng tạo đơn đã khôi phục.** Chúng tôi đã kiểm tra các hành trình tạo đơn mới và theo dõi chất lượng dịch vụ ở môi trường dự phòng. Một số yêu cầu phát sinh trong thời gian gián đoạn đang được đối soát và sẽ được thông báo riêng khi có kết quả. Chúng tôi tiếp tục theo dõi độ ổn định của dịch vụ.

Các thông điệp chỉ phù hợp khi nội dung tương ứng đã được xác minh. Communications lead cần tránh công bố RTO như một **giờ hứa chắc chắn** trước khi có bằng chứng, hoặc nói “mọi dữ liệu an toàn” khi chưa kiểm tra điểm đồng bộ.

## 13. Một kịch bản khác: dữ liệu bị hỏng, hệ thống vẫn trả HTTP 200

Giả sử triển khai một phiên bản có lỗi logic khiến trạng thái tồn kho bị cập nhật sai trong hai giờ. Hạ tầng vẫn chạy, các health check đều xanh. Tình huống này cho thấy **thảm họa về dữ liệu không đòi hỏi máy chủ phải ngừng hoạt động**.

Thứ tự cân nhắc:

1. Khai báo incident ngay khi có bằng chứng về tính sai lệch nghiêm trọng; phân cấp theo hậu quả dữ liệu.
2. Tạm dừng hoặc cô lập đường ghi gây sai dữ liệu, đồng thời bảo vệ bằng chứng phục vụ điều tra.
3. Xác định điểm bắt đầu dữ liệu sai, tập bản ghi bị ảnh hưởng, nguồn dữ liệu có thẩm quyền.
4. Đánh giá lựa chọn khôi phục từ bản sao trước lỗi, sửa tại chỗ hay tái dựng giao dịch; **không tự động restore toàn bộ database** nếu điều đó làm mất giao dịch hợp lệ phát sinh sau điểm phục hồi.
5. Nếu chức năng đặt hàng không thể bảo đảm đúng tồn kho, BCP có thể chuyển sang tiếp nhận yêu cầu có điều kiện hoặc tạm dừng xác nhận cuối cùng.
6. Xác minh trạng thái nghiệp vụ sau sửa: tồn kho, đơn hàng, thanh toán, báo cáo và các trường hợp ngoại lệ.

Trong trường hợp có dấu hiệu bị xâm nhập hoặc phá hoại, quy trình ứng phó an ninh phải phối hợp với Incident Command; cách bảo toàn bằng chứng và tiêu chí “môi trường đủ tin cậy để phục hồi” có thể khác sự cố cấu hình thông thường.

## 14. Đánh giá thành công: ba bộ tiêu chí khác nhau

Một tổ chức có thể hoàn thành một mục tiêu mà chưa hoàn thành hai mục tiêu còn lại:

| Bộ tiêu chí | Câu hỏi xác minh | Ví dụ bằng chứng |
|---|---|---|
| **Incident response** | Người dùng đã hết hoặc giảm đáng kể tác động? Dịch vụ đạt tiêu chí restored? | SLI phân đoạn, kiểm tra đầu cuối, timeline, trạng thái giao dịch và khoảng quan sát ổn định |
| **Business continuity** | Hoạt động thiết yếu có duy trì được MBCO và chưa vượt giới hạn chịu đựng? | Số yêu cầu được tiếp nhận/xử lý an toàn, năng lực nhân sự, thời gian hoạt động tạm, danh sách ngoại lệ |
| **Disaster recovery** | Hệ thống, dữ liệu và các phụ thuộc đã phục hồi với độ tin cậy phù hợp? | Kết quả restore/failover, so sánh trạng thái dữ liệu, độ trễ replication, quyền truy cập, báo cáo RTO/RPO thực tế |

### 14.1. “Restored” khác “fully recovered”

Một luồng tạo đơn mới có thể hoạt động lại, nhưng 200 đơn nhập thủ công chưa đối soát; vùng DR đã ổn định nhưng chưa thể failback; BCP vẫn còn nhân sự làm việc theo quy trình tạm. Có thể **tuyên bố restored cho chức năng được xác minh**, đồng thời duy trì công việc phục hồi phần còn lại.

Quyết định đóng incident hoặc tiếp tục giữ mở tùy mức hậu quả còn tồn và chính sách. Trong mọi trường hợp, phần việc còn lại cần **phạm vi, người phụ trách, mốc cập nhật và điều kiện đóng**. Không được để việc đóng incident xóa mất trách nhiệm đối soát.

### 14.2. Chỉ số cần theo dõi

| Chỉ số | Phù hợp nhất với | Lưu ý |
|---|---|---|
| Thời gian phát hiện, giảm thiểu, khôi phục; quy mô người dùng bị ảnh hưởng | Incident response | Định nghĩa mốc bắt đầu/kết thúc và không dùng đơn lẻ để đánh giá cá nhân |
| Tỷ lệ hoàn thành hoạt động thiết yếu, mức năng lực tối thiểu, thời gian chuyển sang phương án tạm | Business continuity | Phải tính cả chất lượng và rủi ro của xử lý thủ công |
| Thời gian failover/restore **bao gồm xác minh**, điểm dữ liệu phục hồi, replication lag và kết quả DR test | Disaster recovery | Phân biệt RTO/RPO mục tiêu với kết quả thực đo |
| Backlog, số giao dịch chưa đối soát, mức dữ liệu sai/trùng | Cả ba | Chỉ số của hậu quả còn tồn, không biến mất khi dịch vụ xanh |
| Tỷ lệ action items đã được kiểm chứng, kết quả diễn tập | Cả ba | Đo chất lượng cải tiến thay vì số tài liệu được tạo |

**Không dùng RPO làm thước đo “thời gian hệ thống downtime”** và không dùng “MTTR” khi chưa nói rõ đó là *restore*, *repair* hay *recover*. Tương tự, không dùng một tỷ lệ SLO rolling 30 ngày thay cho việc xác minh trạng thái người dùng ngay sau failover.

## 15. Runbook tích hợp cho sự cố mất môi trường chính

Runbook sau là **khung học tập**, không chứa lệnh thực thi trực tiếp trên production. Mọi đường dẫn, quyền và ngưỡng phải được điền, thử nghiệm và phê duyệt theo kiến trúc thực tế.

~~~text
RUNBOOK: Primary-region unavailable / business continuity and DR decision

Mục tiêu:
- Giảm ảnh hưởng tới người dùng; duy trì hoạt động thiết yếu an toàn.
- Khôi phục dịch vụ và dữ liệu với giới hạn rủi ro phù hợp.
- Không mở ghi hai nơi hoặc replay giao dịch chưa xác minh.

1. DETECT & DECLARE
   - Kiểm tra SLI, synthetic checks, support, cloud/provider status.
   - Xác nhận vùng, hành trình, thời điểm tác động, dữ liệu có nguy cơ.
   - Mở incident, gán SEV, chỉ định IC, technical lead, comms, scribe.

2. CONTINUITY CHECK
   - Tra BIA: quy trình thiết yếu, MTPD, MBCO, owner.
   - Đánh giá hoạt động có thể duy trì an toàn tại môi trường hiện tại?
   - Kích hoạt BCP theo đúng thẩm quyền nếu cần.
   - Ghi rõ cách tiếp nhận tạm, mã duy nhất, giới hạn và đối soát.

3. DR DECISION
   - Đánh giá ETA phục hồi thường, RTO/RPO, năng lực vùng dự phòng.
   - Xác minh replication lag, điểm backup/restore, nguồn dữ liệu chính.
   - Đánh giá split-brain, IAM/KMS, DNS, mạng, secret, provider, observability.
   - Quyết định kích hoạt DR theo quyền được ủy nhiệm; ghi thời điểm.

4. EXECUTE CONTROLLED RECOVERY
   - Dừng hoặc cô lập các đường ghi không an toàn theo thiết kế.
   - Thực hiện restore/failover theo DRP đã kiểm chứng.
   - Ghi người thao tác, từng thay đổi, kiểm tra trước/sau, điều kiện dừng.
   - Không replay các giao dịch chưa biết trạng thái khi chưa có phương án an toàn.

5. VALIDATE
   - Kiểm tra hạ tầng, kết nối, danh tính và nhà cung cấp.
   - Xác minh dữ liệu, giao dịch, hàng đợi, replication và nguồn ghi.
   - Kiểm tra luồng người dùng và SLI ở tất cả phạm vi bị ảnh hưởng.
   - Business owner xác nhận hoạt động thiết yếu đạt mức chấp nhận.

6. COMMUNICATE & HAND OVER
   - Công bố trạng thái dựa trên bằng chứng và hạn chế còn lại.
   - Ghi RTO/RPO thực đo theo định nghĩa; danh sách hậu quả tồn đọng.
   - Giao owner đối soát thủ công, xử lý ticket và kế hoạch failback.
   - Cập nhật BCP/DRP/runbook, postmortem, lịch diễn tập cải tiến.

Emergency contacts và nguồn cần lưu ngoài miền lỗi chính:
- on-call roster / IC backup / continuity lead / DR lead / data owner
- BIA + BCP + DRP + change authority
- dashboards / deployment history / backup inventory / recovery credentials
- provider contacts / support communications template
~~~

Điểm quan trọng: **runbook kỹ thuật và BCP phải truy cập được ngay cả khi hệ thống chính không hoạt động**, quyền sử dụng tài khoản khẩn cấp phải được quản lý, và từng bước khôi phục dữ liệu phải có phương án đối soát.

## 16. Diễn tập: kiểm tra năng lực thật, không chỉ tài liệu

Diễn tập là cách chứng minh RTO/RPO và tính khả thi của phương án liên tục kinh doanh. Nên kết hợp:

| Hình thức | Mục đích | Bằng chứng thu thập |
|---|---|---|
| **Tabletop exercise** | Các vai trò thảo luận quyết định trong một kịch bản giả định | Thời điểm escalation, mức rõ của quyền quyết định và giao tiếp |
| **Walkthrough/runbook review** | Đi từng bước tài liệu và phụ thuộc cần chuẩn bị | Link/tài khoản, thiếu quyền, thao tác mơ hồ, checklist |
| **Backup restore test** | Chứng minh dữ liệu thực sự phục hồi được và nhất quán | Thời gian restore, điểm dữ liệu, tính đủ/đúng, khóa giải mã |
| **Failover drill có kiểm soát** | Kiểm tra chuyển vùng, routing, năng lực, khôi phục dịch vụ | RTO/RPO thực đo, SLI, lỗi phụ thuộc, thủ tục fencing |
| **Full-scale continuity exercise** | Kiểm tra cả nhân sự, quy trình tạm, truyền thông, đối soát và khôi phục công nghệ | MBCO thực đạt, sai sót khi xử lý tạm, khả năng trở lại bình thường |

Diễn tập trên production có thể mang rủi ro lớn; cần kế hoạch, phạm vi, thời điểm, quyền phê duyệt, phương án dừng và kiểm soát an toàn tương ứng. Có thể bắt đầu bằng tabletop hoặc môi trường cô lập, sau đó tăng dần độ thực tế theo chính sách.

### 16.1. Một kịch bản diễn tập hoàn chỉnh

**Tình huống:** vùng A mất kết nối, vùng B còn dữ liệu nhưng replication lag không rõ; hệ thống chat nội bộ tại vùng A cũng không truy cập được.

Người điều phối diễn tập yêu cầu:

1. On-call xác minh ảnh hưởng với SLI và kênh kiểm tra độc lập.
2. IC chỉ định vai trò, công bố trạng thái bằng đường liên lạc dự phòng.
3. Continuity lead đánh giá MBCO, kích hoạt phương án tạm nếu dự kiến vượt thời hạn.
4. DR lead và Data Owner đánh giá nguồn ghi, độ mới dữ liệu và kế hoạch failover.
5. Communications lead nêu thông điệp khách hàng chính xác, không hứa ETA chưa kiểm chứng.
6. Nhóm xác nhận hành trình người dùng và đối soát dữ liệu trước khi tuyên bố restored.
7. Các bên ghi điều gì bị thiếu trong BIA, DRP, quyền truy cập hoặc runbook.

Kết quả diễn tập được đánh giá dựa trên **lỗ hổng được phát hiện, người chịu trách nhiệm sửa và việc kiểm chứng lại**, thay vì chỉ đếm số buổi đã tổ chức.

## 17. Postmortem không đổ lỗi và cải tiến xuyên ba kế hoạch

Một gián đoạn lớn không nên tạo ba bản báo cáo rời rạc và mâu thuẫn. Tổ chức có thể dùng **một timeline và tập dữ kiện chung**, sau đó theo dõi các nhóm hành động khác nhau:

| Góc nhìn | Câu hỏi postmortem | Ví dụ action item có thể kiểm chứng |
|---|---|---|
| **Incident response** | Vì sao phát hiện/kích hoạt/escalate mất thời gian? Ai điều phối và truyền thông? | Chỉnh alert theo hành trình người dùng, diễn tập trực và kênh fallback |
| **Business continuity** | Hoạt động thiết yếu có đạt MBCO không? Quy trình tạm có an toàn không? | Bổ sung mã yêu cầu duy nhất, diễn tập đối soát đơn thủ công |
| **Disaster recovery** | Failover có đạt RTO/RPO và không mất/trùng dữ liệu không? Phụ thuộc nào thiếu? | Tự động kiểm tra replication, kiểm chứng restore và DNS/KMS trong DR drill |

**Blameless** là nghiên cứu điều kiện hệ thống, thông tin và ràng buộc ra quyết định tại thời điểm đó, không quy mọi lỗi cho cá nhân. Ví dụ, “quy trình DR phụ thuộc tài khoản chỉ được mở qua SSO nằm trong vùng A” chỉ ra một điểm lỗi chung có thể sửa; “người trực không nhớ mật khẩu” không giải quyết được nguyên nhân hệ thống.

Mỗi action item cần:

- Chủ sở hữu cụ thể theo vai trò hoặc nhóm.
- Mốc hoàn thành và độ ưu tiên dựa trên rủi ro.
- Điều kiện kiểm chứng rõ, ví dụ restore hoàn tất trong cửa sổ mục tiêu với bộ dữ liệu đại diện.
- Liên kết incident/problem/change request và tài liệu BCP/DRP/runbook cần cập nhật.

Một cuộc điều tra tốt giúp giảm khả năng gặp cùng lỗi và giảm hậu quả của lần gián đoạn tiếp theo, ngay cả khi không thể loại bỏ hoàn toàn xác suất thảm họa.

## 18. Những nhầm lẫn và sai lầm thường gặp

| Nhầm lẫn | Hệ quả | Cách xử lý tốt hơn |
|---|---|---|
| “SEV1 thì phải failover ngay” | Có thể tăng rủi ro dữ liệu khi nguyên nhân chỉ là cấu hình | Cân nhắc biện pháp nhanh, an toàn; kích hoạt DR khi đúng điều kiện |
| “Đã có DRP thì không cần BCP” | Không có phương án duy trì nghiệp vụ trong lúc công nghệ chưa phục hồi | BIA, MBCO và kế hoạch thay thế cho quy trình thiết yếu |
| “Backup tồn tại nghĩa là đạt RPO” | Không biết độ mới, tính toàn vẹn và khả năng restore | Đo điểm phục hồi, diễn tập khôi phục và đối soát dữ liệu |
| “Vùng B đã up nghĩa là restored” | DNS, IAM, provider hoặc kết quả nghiệp vụ có thể còn hỏng | Kiểm thử luồng người dùng và dữ liệu trước khi công bố |
| “Chuyển vùng thì không cần chặn ghi vùng cũ” | Rủi ro split-brain và xung đột dữ liệu | Fencing, xác định nguồn ghi và quy trình failover/failback |
| “RTO là ETA chắc chắn để hứa với khách hàng” | Mất niềm tin khi kế hoạch không đạt | Phân biệt mục tiêu, tiến độ quan sát và mốc cập nhật tiếp |
| “Có thể khôi phục từ backup mà không kiểm tra các giao dịch mới” | Mất dữ liệu hợp lệ, trùng hoặc lệch trạng thái | Đánh giá điểm khôi phục và phương án đối soát trước thao tác |
| “Thao tác thủ công thì không cần kiểm soát dữ liệu” | Sai lệch, lộ thông tin hoặc trùng nghiệp vụ | Mã duy nhất, quyền truy cập, giới hạn và đối soát |
| “Failback ngay khi vùng cũ lên lại” | Ghi đè dữ liệu mới ở vùng DR, gián đoạn lần hai | Lập kế hoạch failback như thay đổi có rủi ro riêng |
| “Incident resolved tức là mọi hậu quả đã xong” | Ticket, dữ liệu tồn đọng, đối soát không ai theo dõi | Bàn giao với chủ sở hữu và điều kiện kết thúc riêng |

## 19. Bài tập ứng dụng

### Bài tập A — Rollback hay DR?

Sau một deployment, tỷ lệ lỗi 5xx tăng lên 25%. Hạ tầng và dữ liệu vùng chính vẫn bình thường; bản cấu hình trước đó tương thích và có thể rollback an toàn trong vài phút.

**Câu hỏi:** Cần dùng quy trình nào?

**Gợi ý:** Khai báo và phân cấp incident theo tác động; ưu tiên giảm thiểu bằng rollback có kiểm chứng. Chưa có cơ sở cần DR khi môi trường chính còn hoạt động và có phương án phục hồi an toàn. BCP chỉ kích hoạt nếu quy trình thiết yếu vượt ngưỡng chịu đựng hoặc cần phương án tạm.

### Bài tập B — RTO và thời điểm kích hoạt

Một dịch vụ có RTO mục tiêu 60 phút. Gián đoạn bắt đầu 08:00. DRP cần khoảng 40 phút từ lúc kích hoạt đến khi **đã xác minh được luồng phục vụ**. Đến 08:25, môi trường chính chưa có ETA đáng tin cậy.

**Câu hỏi:** Nếu chờ thêm 10 phút mới khởi động DRP, có rủi ro gì?

**Gợi ý:** Kích hoạt lúc 08:35 và mất 40 phút nghĩa là kỳ vọng hoàn tất 09:15, tức **75 phút sau 08:00**, vượt RTO 60 phút. Kể cả kích hoạt 08:25, mốc dự kiến 09:05 đã là **65 phút**. Đây là tín hiệu cần quyết định sớm hơn, cân nhắc chạy chuẩn bị song song, BCP và truyền thông; không giả định có thể “rút ngắn DR” mà chưa chứng minh.

### Bài tập C — RPO trong replication bất đồng bộ

Vùng chính mất lúc 10:00. Điểm dữ liệu chắc chắn nhất ở vùng dự phòng được ghi nhận lúc 09:53. RPO mục tiêu là 5 phút.

**Câu hỏi:** Có thể nói đã đáp ứng RPO không?

**Gợi ý:** Khoảng cách mốc là **7 phút**, lớn hơn mục tiêu 5 phút trong giả định này. Cần đối chiếu độ mới thực của dữ liệu và khả năng phục hồi giao dịch 09:53–10:00 từ nguồn khác. Không tuyên bố đạt RPO chỉ vì replication đang được bật.

### Bài tập D — DR xong, BCP chưa hoàn tất

API tạo đơn đã chạy lại ở vùng B và các đơn mới hợp lệ. Trong thời gian chờ, nhân viên đã tiếp nhận 300 yêu cầu thủ công, mới đối soát được 200.

**Câu hỏi:** Có thể tắt BCP và đóng mọi ticket không?

**Gợi ý:** Chưa. Còn **100 yêu cầu** phải đối soát có chủ sở hữu. Cần xác định điều kiện chuyển lại quy trình thường, chống nhập trùng và hỗ trợ khách hàng bị ảnh hưởng. Incident có thể đạt tiêu chí restored cho API mới nếu được xác minh, nhưng phần hậu quả này phải tiếp tục được theo dõi.

### Bài tập E — Thảm họa không phải lỗi IT

Nhân viên tại trung tâm hỗ trợ không thể đến làm việc do khu vực bị phong tỏa, nhưng ứng dụng và cloud đều bình thường. Người dùng cần hỗ trợ xử lý các giao dịch có thời hạn.

**Câu hỏi:** Nên kích hoạt điều gì?

**Gợi ý:** Đánh giá business continuity vì nguồn lực con người và khả năng hỗ trợ bị gián đoạn. Có thể chuyển sang địa điểm khác, hỗ trợ từ xa hoặc phân tuyến nhà cung cấp dự phòng. Không tự động kích hoạt DRP cho hạ tầng vẫn hoạt động bình thường.

### Bài tập F — Failback khi dữ liệu chưa đồng bộ

Sau failover, vùng B đã nhận các giao dịch mới trong 12 giờ. Vùng A hoạt động trở lại nhưng chỉ chứa dữ liệu đến thời điểm trước failover.

**Câu hỏi:** Có nên chuyển lưu lượng ngay về A?

**Gợi ý:** Không. Cần lập kế hoạch đồng bộ và kiểm tra nguồn dữ liệu có thẩm quyền, chống ghi hai nơi, đánh giá rủi ro và quyền thay đổi. Chỉ failback khi dữ liệu và các phụ thuộc có thể phục vụ đúng, với phương án hoàn tác và kiểm chứng end-to-end.

## 20. Checklist cuối bài: chọn đúng kế hoạch và xác nhận đúng kết quả

Khi một gián đoạn nghiêm trọng xảy ra, hãy kiểm tra:

- [ ] **Incident:** Có bằng chứng về tác động/rủi ro, phạm vi, mốc thời gian và cấp SEV phù hợp?
- [ ] **Command:** Ai giữ vai trò IC, DR lead, continuity lead, data owner, communications lead và người dự phòng?
- [ ] **BIA:** Hoạt động nào thiết yếu? Hậu quả kinh doanh tăng thế nào theo thời gian?
- [ ] **BCP:** Có cần giữ mức phục vụ tối thiểu bằng quy trình thay thế? Quy trình ấy có chống sai/trùng và bảo mật dữ liệu?
- [ ] **DRP:** Môi trường chính có thể khôi phục an toàn trong giới hạn không? Có phương án restore/failover thực sự được diễn tập?
- [ ] **RTO/RPO/MTPD:** Mục tiêu và mốc tính đã rõ? Tiến độ thực tế và giới hạn dữ liệu được đánh giá chưa?
- [ ] **Phụ thuộc:** IAM, DNS, KMS, nhà cung cấp, mạng, monitoring và khả năng truy cập runbook đã sẵn sàng ở miền lỗi khác?
- [ ] **Dữ liệu:** Đã xác định điểm phục hồi, nguồn ghi có thẩm quyền, nguy cơ split-brain và giao dịch chưa rõ trạng thái?
- [ ] **Kỹ thuật:** Thao tác có người phụ trách, điều kiện dừng, phương án hoàn tác và ghi nhận timeline?
- [ ] **Nghiệp vụ:** Hành trình quan trọng có hoạt động đúng? MBCO và các kiểm soát tạm thời có thực hiện được?
- [ ] **Truyền thông:** Đã cập nhật những điều xác nhận, phạm vi chưa rõ, hướng dẫn an toàn và mốc cập nhật tiếp?
- [ ] **Khôi phục:** Đã kiểm tra SLI, end-to-end, dữ liệu, backlog và khoảng ổn định trước khi tuyên bố restored?
- [ ] **Hậu quả:** Yêu cầu thủ công, ticket, giao dịch pending và kế hoạch failback có người sở hữu?
- [ ] **Học hỏi:** Postmortem không đổ lỗi và các việc cập nhật BCP/DRP/runbook, diễn tập lại có bằng chứng hoàn thành?

Hãy nhớ ba câu hỏi bổ trợ cho nhau:

> **Ứng phó sự cố:** Ai đang bị ảnh hưởng và làm thế nào giảm tác động, khôi phục dịch vụ an toàn ngay lúc này?  
> **Liên tục kinh doanh:** Hoạt động thiết yếu nào vẫn phải tiếp tục và cần duy trì mức tối thiểu nào trong thời gian gián đoạn?  
> **Khôi phục thảm họa:** Phải tái lập năng lực công nghệ và dữ liệu bằng phương án nào, trong mục tiêu thời gian và giới hạn mất dữ liệu nào?

Một dịch vụ đáng tin cậy không chỉ có khả năng sửa lỗi nhanh. Tổ chức còn phải **duy trì được hoạt động thiết yếu, phục hồi công nghệ mà không làm hỏng dữ liệu, bảo vệ người dùng và học hỏi sau gián đoạn**. Khi Incident Command, BCP và DRP phối hợp quanh cùng bức tranh tác động và tiêu chí khôi phục, đội DevOps có thể xử lý từ lỗi thông thường đến thảm họa nghiêm trọng một cách có trách nhiệm.
