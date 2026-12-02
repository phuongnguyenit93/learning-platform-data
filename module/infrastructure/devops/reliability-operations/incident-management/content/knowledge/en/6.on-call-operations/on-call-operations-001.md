# Thiết kế lịch trực chính, trực dự phòng và phạm vi hỗ trợ

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt trách nhiệm của người **trực chính (primary on-call)**, **trực dự phòng (secondary/backup on-call)**, chuyên gia hỗ trợ và **Incident Commander (IC)**.
- Xác định ranh giới hỗ trợ theo dịch vụ, môi trường, mức độ sự cố, khung giờ và đội sở hữu.
- Thiết kế lịch trực có người chịu trách nhiệm rõ ràng, có dự phòng khi người trực chính không phản hồi và có cơ chế bàn giao an toàn.
- Xây dựng chính sách cảnh báo, xác nhận tiếp nhận (acknowledge), leo thang (escalation), thay ca và xử lý ngoại lệ.
- Đánh giá tính khả thi, mức công bằng và khả năng duy trì lịch trực bằng các chỉ số vận hành.

Bài học thuộc mạch **quản lý sự cố dịch vụ (DEVOPS_INCIDENT_MANAGEMENT)**: phát hiện, phân cấp ảnh hưởng, chỉ huy ứng phó, giảm thiểu, xác nhận khôi phục và cải tiến sau sự cố. Một lịch trực tốt giúp đúng người nhận tín hiệu khẩn cấp đúng lúc; nó không tự thay thế quy trình Incident Command, runbook, truyền thông hay postmortem không đổ lỗi.

## 1. Vì sao phải thiết kế lịch trực như một hệ thống ứng phó?

Một dịch vụ có giám sát và cảnh báo vẫn có thể gián đoạn lâu nếu cảnh báo được gửi đến hộp thư không ai theo dõi, người nhận đang nghỉ phép hoặc cả hai người được gọi đều thiếu quyền khắc phục. Thiết kế trực vận hành cần trả lời đồng thời năm câu hỏi:

1. **Cái gì được hỗ trợ?** Dịch vụ, thành phần phụ thuộc, môi trường và loại sự cố nào?
2. **Khi nào được hỗ trợ?** 24 giờ mỗi ngày, 7 ngày mỗi tuần (24×7), theo giờ làm việc hay theo khung giờ cam kết khác?
3. **Ai tiếp nhận đầu tiên?** Một người trực chính đã được phân công, có quyền truy cập và có đủ kỹ năng.
4. **Nếu người đó không phản hồi thì sao?** Người trực dự phòng, tuyến leo thang tiếp theo và kênh liên hệ thay thế phải được định nghĩa trước.
5. **Khi đã nhận cảnh báo thì làm gì?** Đánh giá mức độ ảnh hưởng, mở hoặc tham gia quy trình incident, điều tra theo runbook, gọi thêm nguồn lực và cập nhật trạng thái.

Phân biệt ba loại thời gian:

| Khái niệm | Ý nghĩa | Sai lầm thường gặp |
| --- | --- | --- |
| **Thời gian phát hiện** | Từ khi vấn đề xuất hiện đến khi tín hiệu giám sát nhận ra | Coi phát hiện nhanh đồng nghĩa với ứng phó nhanh |
| **Thời gian xác nhận tiếp nhận (time to acknowledge, TTA)** | Từ khi cảnh báo được phát đến khi người có trách nhiệm xác nhận | Coi nút “ACK” đồng nghĩa với đã sửa xong |
| **Thời gian giảm thiểu/khôi phục** | Từ khi sự cố bắt đầu đến khi giảm ảnh hưởng hoặc dịch vụ hồi phục theo tiêu chí | Đóng incident ngay khi biểu đồ vừa giảm mà chưa xác minh trải nghiệm người dùng |

Lịch trực và leo thang tác động trực tiếp nhất đến giai đoạn **tiếp nhận và huy động ứng phó**. Kết quả sửa chữa còn phụ thuộc năng lực điều tra, kiến trúc, quyền truy cập và phối hợp nhiều đội.

## 2. Các vai trò trong ca trực và trong incident

| Vai trò | Trách nhiệm chính | Không nên mặc định |
| --- | --- | --- |
| **Trực chính (primary)** | Theo dõi kênh pager của phạm vi được giao, xác nhận cảnh báo, đánh giá tác động, bắt đầu runbook, tuyên bố/đề xuất phân cấp sự cố và gọi hỗ trợ | Một mình xử lý mọi sự cố hoặc luôn kiêm chỉ huy |
| **Trực dự phòng (backup/secondary)** | Sẵn sàng tiếp nhận khi primary không phản hồi/không thể làm việc; hỗ trợ xử lý song song khi incident lớn hoặc nhiều sự cố đồng thời | Chỉ là tên trong lịch, không cần kỹ năng hay quyền truy cập |
| **Chuyên gia theo miền (SME)** | Phân tích các thành phần chuyên biệt như cơ sở dữ liệu, mạng, bảo mật, nhà cung cấp hoặc nền tảng | Luôn phải có mặt ngay khi mọi cảnh báo nhỏ xuất hiện |
| **Incident Commander (IC)** | Chịu trách nhiệm điều phối mục tiêu ứng phó, phân công vai trò, giữ nhịp cập nhật và quyết định khi cần leo thang | Mặc định là người trực chính; trong Sev1 nên tách khi đủ người |
| **Phụ trách truyền thông** | Cập nhật các bên liên quan theo nhịp và kênh đã xác định, quản lý nội dung thông báo | Có quyền tự công bố nguyên nhân chưa xác minh |
| **Quản lý trực/đầu mối leo thang cuối** | Huy động năng lực bổ sung khi cả primary và backup không đáp ứng hoặc thiếu quyền xử lý | Là một “backup thứ hai” không cần lịch và kiểm thử |

Một người có thể kiêm nhiều vai trò trong sự cố nhỏ, nhưng **trách nhiệm phải được công bố rõ** trong kênh incident. Khi ảnh hưởng lớn, IC nên tập trung chỉ huy; người trực chính và backup tập trung khắc phục kỹ thuật. Quyền quyết định các thay đổi rủi ro cao vẫn theo chính sách triển khai/ứng phó của tổ chức.

**Năng lực tối thiểu của một người trực:** biết nhận cảnh báo, tra cứu sơ đồ hệ thống và runbook, truy cập dashboard/log/traces, thao tác giảm thiểu được phép, đánh giá mức độ ảnh hưởng, gọi đúng đội hỗ trợ và ghi lại diễn biến. Chỉ đưa thành viên vào lịch sau khi đã diễn tập hoặc trực kèm có đánh giá.

## 3. Thu thập đầu vào trước khi xếp lịch

Thiết kế lịch trực phải dựa trên yêu cầu của dịch vụ và khả năng thực tế của đội.

| Nhóm đầu vào | Điều cần làm rõ | Tài liệu/đầu ra |
| --- | --- | --- |
| Danh mục dịch vụ | API, database, queue, job, thành phần ngoài, đội sở hữu, độ quan trọng | Service catalog và bản đồ phụ thuộc |
| Tác động kinh doanh | Hành trình người dùng trọng yếu, SLI/SLO, khung giờ cao điểm, các rủi ro giao dịch và dữ liệu | Tiêu chí xác định Sev1–Sev3 theo chính sách tổ chức |
| Phạm vi cam kết | Production hay cả staging; 24×7 hay giờ làm; có hỗ trợ ngày lễ không | Bảng phạm vi hỗ trợ và thời gian phục vụ |
| Dữ liệu lịch sử | Số lần pager, số incident, thời gian xử lý, cảnh báo nhiễu, sự cố ngoài giờ | Dự báo tải trực và điểm nghẽn |
| Nhân lực | Năng lực, quyền truy cập, múi giờ, nghỉ phép, giới hạn làm việc, quy tắc bù nghỉ | Danh sách nhân sự đủ điều kiện trực |
| Công cụ | Hệ thống giám sát/paging, kênh chat/bridge, liên hệ khẩn cấp, fallback khi hệ thống paging lỗi | Chính sách routing/escalation có thể kiểm thử |

Không nên quyết định “24×7” chỉ vì hệ thống luôn chạy. Nếu sản phẩm đòi hỏi phản hồi suốt ngày đêm, tổ chức phải bố trí năng lực thực thi phù hợp. Một người được ghi tên trên lịch nhưng thường xuyên không thể nghe máy hoặc không có quyền khắc phục sẽ tạo ra **khoảng trống hỗ trợ trên thực tế**.

## 4. Xác định phạm vi hỗ trợ bằng hợp đồng vận hành

“Đội A trực hệ thống” là định nghĩa quá mơ hồ. Một phạm vi tốt ghi rõ **đối tượng, tín hiệu kích hoạt, thời gian, người chịu trách nhiệm, phần việc được phép và điểm chuyển giao**.

### 4.1. Ví dụ ma trận phạm vi

Giả sử nhóm Core Service sở hữu **Payment API** cho môi trường production, còn nhóm Data Platform sở hữu nền tảng cơ sở dữ liệu dùng chung.

| Đối tượng/tình huống | Mức hỗ trợ | Điểm tiếp nhận | Hành động hoặc tuyến chuyển |
| --- | --- | --- | --- |
| Payment API production lỗi diện rộng, giao dịch thanh toán thất bại | Paging 24×7 theo mức độ nghiêm trọng | Primary Core Service | Giảm thiểu, kích hoạt incident và gọi IC/backup nếu cần |
| Database dùng chung suy giảm làm Payment API lỗi | Core Service tiếp nhận triệu chứng dịch vụ; Data Platform nhận phần phụ thuộc | Primary Core Service và tuyến on-call Data Platform | Xác nhận phạm vi ảnh hưởng, cùng điều tra; công bố rõ ai xử lý thành phần nào |
| Một tác vụ staging thất bại, không ảnh hưởng production | Ticket/giờ làm việc | Hàng đợi nhóm Core Service | Xử lý theo mức ưu tiên đã công bố |
| Yêu cầu thay đổi tính năng, tối ưu hiệu năng dài hạn | Quy trình lập kế hoạch | Product/engineering backlog | Không dùng pager sự cố |
| Dấu hiệu lộ khóa truy cập hoặc xâm nhập | Tuyến khẩn cấp theo chính sách bảo mật | Security on-call và đội sở hữu dịch vụ | Bảo toàn bằng chứng, phối hợp cô lập theo quyền hạn được giao |

Ma trận chỉ là **ví dụ**, không phải chính sách mặc định cho mọi hệ thống. Khi một triệu chứng chưa rõ thuộc đội nào, người nhận ban đầu vẫn giữ trách nhiệm điều phối cho đến khi đội nhận chuyển giao **xác nhận đã tiếp nhận**. Tránh chuyển ticket/pager vòng quanh rồi không ai còn sở hữu.

### 4.2. Kết hợp phạm vi với mức độ ảnh hưởng

| Mức độ minh họa | Tiêu chí tác động | Đường tiếp nhận gợi ý |
| --- | --- | --- |
| **Sev1 – Nghiêm trọng** | Mất hoặc suy giảm nặng chức năng thiết yếu cho nhiều người dùng; rủi ro cao cho dữ liệu/giao dịch | Page ngay primary 24×7; huy động backup/IC theo chính sách; cập nhật liên tục |
| **Sev2 – Lớn** | Suy giảm đáng kể nhưng còn phương án thay thế, hoặc ảnh hưởng tập trung vào nhóm người dùng quan trọng | Page primary trong phạm vi cam kết; gọi chuyên gia nếu vượt năng lực xử lý |
| **Sev3 – Hạn chế** | Ảnh hưởng nhỏ, có cách xử lý tạm và không đòi hỏi đánh thức người ngoài giờ | Tạo ticket, xếp hàng cho giờ hỗ trợ đã công bố |

**Độ nghiêm trọng phản ánh tác động đến người dùng/kinh doanh**, không chỉ mức đỏ của một dashboard. Chính sách của tổ chức có thể dùng thang Sev0–Sev4 hoặc P0–P3; cần ánh xạ nhất quán, tránh dùng cùng một nhãn cho cả độ nghiêm trọng và độ ưu tiên của ticket.

### 4.3. Mẫu “hợp đồng hỗ trợ” cần có

Một mô tả phạm vi đủ dùng cho từng dịch vụ nên chứa:

- **Tên dịch vụ và chủ sở hữu:** đội chịu trách nhiệm đầu-cuối, liên kết catalog/kiến trúc.
- **Môi trường và chức năng được bao phủ:** production, vùng triển khai, hành trình giao dịch quan trọng; ngoại lệ ghi tường minh.
- **Giờ hỗ trợ và múi giờ:** ví dụ 24×7 theo UTC hoặc giờ hành chính 08:00–17:00 Asia/Ho_Chi_Minh, nêu rõ thứ bảy, chủ nhật, ngày lễ.
- **Điều kiện page:** tín hiệu liên quan tới ảnh hưởng khách hàng, ngưỡng cảnh báo gắn SLO, sự cố bảo mật và phụ thuộc quan trọng.
- **Lịch primary/backup và chính sách leo thang:** người/nhóm chịu trách nhiệm thay đổi theo ca, mốc ACK, tuyến liên hệ thay thế.
- **Quyền và giới hạn khắc phục:** thao tác được phép, thay đổi cần duyệt, cách gọi chuyên gia/nhà cung cấp.
- **Kênh vận hành:** pager, incident bridge/chat, status page, ticket, nơi lưu runbook và nhật ký.
- **Tiêu chí bàn giao và đóng vòng:** ai xác nhận nhận trách nhiệm, xác minh khôi phục và xử lý việc tồn đọng.

## 5. Thiết kế lịch primary và backup

### 5.1. Chọn mô hình ca trực phù hợp

| Mô hình | Khi phù hợp | Rủi ro cần kiểm soát |
| --- | --- | --- |
| **Luân phiên theo tuần** (ví dụ thứ hai 09:00 → thứ hai kế tiếp 09:00) | Tần suất page ngoài giờ thấp, nhóm có đủ người và chính sách nghỉ bù | Ca kéo dài dễ gây mệt nếu page dày hoặc xảy ra incident xuyên đêm |
| **Ca 8–12 giờ** | Tải cảnh báo cao, yêu cầu phản hồi nhanh và có nhiều người trực | Nhiều lần bàn giao; phải kiểm soát giao ca, thời gian nghỉ và khoảng hở |
| **Follow-the-sun** giữa các múi giờ | Có các đội ở nhiều khu vực, muốn giảm trực ban đêm | Cần ghi rõ mốc UTC, giao ca có chồng lấn và trách nhiệm xuyên khu vực |
| **Kết hợp giờ làm + ngoài giờ** | Dịch vụ chỉ cần 24×7 cho Sev1/Sev2, ticket ít nghiêm trọng được xử lý trong giờ | Phải cấu hình routing theo mức độ đúng, tránh mọi alert đều đánh thức người trực |

Đội **không nên suy ra một mô hình là đủ nhân lực chỉ từ số người có tên trong danh sách**. Khả năng trực phụ thuộc tần suất page, thời gian khắc phục, nghỉ phép, ngày lễ, hạn chế giờ làm và năng lực backup. Người trực dự phòng cũng phải sẵn sàng thực sự, vì vậy lịch backup tiêu tốn năng lực con người chứ không “miễn phí”.

### 5.2. Ví dụ lịch bốn tuần

Giả sử bốn kỹ sư An, Bình, Chi, Dũng **đã đạt chuẩn trực** cho cùng phạm vi dịch vụ. Các ca chạy từ **09:00 thứ hai đến 09:00 thứ hai tuần kế tiếp, múi giờ Asia/Ho_Chi_Minh**.

| Tuần | Trực chính | Trực dự phòng | Ghi chú |
| --- | --- | --- | --- |
| 1 | An | Chi | Hai người khác nhau, cùng nắm runbook |
| 2 | Bình | Dũng | Giao ca có xác nhận |
| 3 | Chi | An | Người backup tuần 1 trở thành primary tuần 3 |
| 4 | Dũng | Bình | Hoàn tất một chu kỳ, rà soát trước khi lặp |

Trong chu kỳ minh họa, mỗi người có một tuần primary và một tuần backup. Tính cân bằng **về số ca** chưa chứng minh cân bằng **về tải**: tuần có ngày lễ, đợt phát hành lớn hoặc nhiều page có thể nặng hơn. Cần theo dõi cả số cuộc gọi ngoài giờ, tổng giờ tham gia incident và số đêm bị gián đoạn giấc ngủ.

Đây là ví dụ để hiểu cách ghép hai lịch độc lập, **không phải khuyến nghị mặc định dùng bốn người cho dịch vụ 24×7**. Nếu cường độ trực cao, cần chia ca ngắn hơn, mở rộng lực lượng hoặc giảm pager không cần thiết.

### 5.3. Các bất biến khi phát hành lịch

Một lịch được chấp nhận khi:

1. Mọi thời điểm trong phạm vi cam kết có **đúng một primary có hiệu lực** và **một backup khác người**, hoặc có cơ chế tương đương được phê duyệt.
2. Hai người đều đủ kỹ năng, có quyền truy cập, thông tin liên hệ và khả năng phản hồi.
3. Không xếp trùng nghỉ phép, đào tạo không thể gián đoạn, thời gian bù nghỉ hoặc ca trực khác làm mất khả năng phản hồi.
4. Ca không có khoảng hở hoặc giao nhau gây mơ hồ người chịu trách nhiệm; thời gian được ghi kèm múi giờ.
5. Có đường leo thang khi **cả primary và backup** không nhận được cảnh báo.
6. Hoán đổi ca được ghi trên hệ thống paging thực tế, thông báo các bên và kiểm tra trước khi có hiệu lực.
7. Mỗi ca có runbook, dashboard, quyền hệ thống, kênh gọi chuyên gia và cách mở incident sẵn dùng.

Trong hệ thống đa khu vực, nên lưu thời gian chuẩn theo UTC rồi hiển thị theo múi giờ từng thành viên. Kiểm tra thay đổi giờ mùa hè (DST) ở nơi áp dụng; không dùng một chuỗi giờ địa phương mơ hồ để đại diện ca quốc tế.

### 5.4. Tính sức chứa và tải trực

Dịch vụ cam kết 24×7 cần phủ **168 giờ trong một tuần**. Với ca 8 giờ sẽ có **21 ca primary/tuần**, chưa tính các ca backup và thời gian giao ca. Công thức này chỉ đếm lượng thời gian cần phủ; không cho biết số người đủ để vận hành bền vững.

Khi chọn số thành viên, xem cả:

- **Tải phản ứng:** page/người/tuần, số page đánh thức ban đêm, giờ điều tra/khắc phục và incident đồng thời.
- **Khả dụng thực tế:** nghỉ phép, nghỉ bù, đào tạo, trách nhiệm dự án và sự khác biệt chuyên môn.
- **Độ dày dự phòng:** backup có thể nhận 100% quyền xử lý tối thiểu hay phải cần chuyên gia thứ ba?
- **Tính công bằng:** phân bố ca đêm, cuối tuần, ngày lễ, khoảng cách giữa hai ca và thời gian nghỉ phục hồi.

Nếu các mốc ACK liên tục bị trượt hoặc người trực phải thức nhiều đêm, đó là tín hiệu phải **điều chỉnh hệ thống**: làm sạch cảnh báo, giảm thao tác thủ công, rút ngắn ca, tăng nhân lực hoặc thay đổi phạm vi cam kết; không chỉ nhắc cá nhân “phản hồi nhanh hơn”.

## 6. Chính sách paging và leo thang

### 6.1. Hai loại leo thang cần phân biệt

- **Leo thang không phản hồi (notification escalation):** primary chưa xác nhận trong thời hạn; hệ thống tự gọi backup, sau đó tuyến tiếp theo.
- **Leo thang nghiệp vụ/kỹ thuật (functional escalation):** đã có người ACK nhưng không đủ quyền, chuyên môn, năng lực xử lý hoặc tác động tăng; người phụ trách chủ động gọi IC/SME/đội phụ thuộc.

**ACK chỉ xác nhận đã có người nhận trách nhiệm tiếp nhận**, không có nghĩa tác động đã giảm hay incident được đóng. Ngược lại, một người ACK rồi mất liên lạc cũng không được xem là có ứng phó hữu hiệu; chính sách cần có cách phát hiện và chuyển giao tình huống này.

### 6.2. Quy tắc leo thang mẫu

Ví dụ cho cảnh báo nghiêm trọng thuộc phạm vi 24×7; các mốc là **giả định để diễn tập**, phải hiệu chỉnh theo năng lực thực tế và yêu cầu dịch vụ:

| Mốc từ lúc phát page đầu tiên | Điều kiện | Hành động |
| --- | --- | --- |
| **T+0 phút** | Alert đáp ứng điều kiện page | Gọi primary theo kênh khẩn cấp; mở bản ghi alert |
| **T+5 phút** | Chưa có ACK từ người đủ điều kiện | Tự động gọi backup; tiếp tục theo dõi xác nhận |
| **T+10 phút** | Vẫn chưa có ACK hợp lệ | Gọi đầu mối leo thang cuối/đội trực chung đã định nghĩa, sử dụng kênh thay thế |
| **Ngay khi ACK** | Có responder nhận điều phối ban đầu | Đánh giá ảnh hưởng, thực hiện runbook, tuyên bố incident khi đạt tiêu chí; gọi IC/SME theo mức độ |
| **Trong incident** | Tác động tăng, quá khả năng hoặc nhiều sự cố cùng lúc | Chủ động huy động backup và đội liên quan, phân vai rõ ràng |

~~~mermaid
flowchart TD
    A["Cảnh báo đủ điều kiện page"] --> B["Page primary: T+0"]
    B --> C{"Primary ACK trong 5 phút?"}
    C -- "Có" --> F["Đánh giá ảnh hưởng, chạy runbook"]
    C -- "Không" --> D["Page backup: T+5"]
    D --> E{"Có ACK hợp lệ trước T+10?"}
    E -- "Có" --> F
    E -- "Không" --> G["Kích hoạt tuyến leo thang cuối và kênh thay thế"]
    G --> F
    F --> H{"Đủ tiêu chí mở incident?"}
    H -- "Có" --> I["Huy động IC, responder/SME và truyền thông"]
    H -- "Không" --> J["Xử lý alert, ghi nhận và theo dõi"]
    I --> K["Giảm thiểu, xác minh khôi phục, bàn giao hậu sự cố"]
    J --> K
~~~

Hệ thống paging phải ghi **ai được gọi, lúc nào, kênh nào, ai ACK và chuyển cấp ra sao**. Đừng để alert lặp liên tục chỉ tạo nhiễu; nên gom nhóm theo cùng nguyên nhân/incident, khử trùng lặp và giới hạn spam mà vẫn giữ tín hiệu Sev1 có đường đến người thật.

### 6.3. Cấu hình routing minh họa

Đoạn dưới mô tả **ý tưởng cấu hình**, không phải cú pháp chạy được của một sản phẩm paging cụ thể:

~~~yaml
service: payment-api-production
time_zone: Asia/Ho_Chi_Minh
coverage:
  critical: "24x7"
  routine: "business-hours"
  holidays: "included-for-critical"
schedules:
  primary: core-service-primary
  backup: core-service-backup
routing:
  sev1:
    first_notify: primary
    no_ack_after_5m: backup
    no_ack_after_10m: incident-escalation-lead
    start_incident_command: on_declaration
  sev2:
    first_notify: primary
    no_ack_after_5m: backup
  sev3:
    create_ticket: core-service-backlog
    page_outside_business_hours: false
fallback:
  paging_unavailable: documented-emergency-contact-tree
~~~

Đối với Sev1 đã **xác định rõ ảnh hưởng diện rộng**, tổ chức có thể quy định page primary và backup đồng thời ngay khi tuyên bố incident, dù đã có ACK. Đó là quy tắc huy động nhân lực, khác với leo thang vì primary không phản hồi. Cần quy định rành mạch để tránh hai người cùng tự ý triển khai biện pháp xung đột.

### 6.4. Cơ chế dự phòng khi kênh paging hỏng

Hãy kiểm thử cả tình huống hệ thống tạo cảnh báo/paging bị lỗi: giám sát có thể phát hiện bằng tuyến độc lập, đầu mối có thể gọi qua điện thoại hoặc kênh khẩn cấp dự phòng, và danh sách liên hệ được kiểm soát truy cập. Kịch bản fallback phải nêu người khởi động, cách kiểm tra đã có người nhận, cách ghi nhận diễn biến sau khi hệ thống chính phục hồi.

Không đưa số điện thoại cá nhân, token hay mật khẩu vào runbook công khai. Dẫn tới danh bạ/bí mật có kiểm soát truy cập và rà soát định kỳ.

## 7. Bàn giao ca và xử lý các ngoại lệ

Một ca không kết thúc chỉ bằng việc đổi tên trên lịch. **Giao ca là chuyển giao trách nhiệm có xác nhận.**

### 7.1. Checklist bàn giao

| Hạng mục | Người giao phải truyền đạt | Người nhận phải xác nhận |
| --- | --- | --- |
| Incident đang mở | Mức độ, IC, diễn biến, tác động hiện tại, bước kế tiếp và người phụ trách | Đã tham gia đúng kênh và hiểu nhiệm vụ |
| Thay đổi đang diễn ra | Triển khai, migration, feature flag, thời điểm rủi ro cao, rollback | Biết điều kiện dừng hoặc rollback |
| Tín hiệu đặc biệt | Cảnh báo đã tạm tắt, ngưỡng đang tinh chỉnh, dashboard bất thường | Biết thời hạn và chủ sở hữu của mọi ngoại lệ |
| Tồn đọng cần theo dõi | Ticket, vendor đang xử lý, workaround, điểm chưa chắc chắn | Có người theo dõi và mốc kiểm tra tiếp |
| Công cụ và quyền | Pager routing, dashboard, quyền truy cập, kết nối bridge | Có thể nhận alert và sử dụng công cụ thiết yếu |

Nên có **khoảng chồng lấn giao ca ngắn** cho các dịch vụ quan trọng, ví dụ 10–15 phút tùy điều kiện. Nếu một Sev1 vẫn hoạt động, ưu tiên sự liên tục: IC chỉ định người đang giữ trách nhiệm, thời điểm chuyển giao rõ ràng, và yêu cầu người mới xác nhận nhận ca trước khi người cũ rời đi. Không để hai người đều nghĩ “người kia đang chịu trách nhiệm”.

### 7.2. Các tình huống ngoại lệ phải có chính sách

| Tình huống | Cách xử lý có kiểm soát |
| --- | --- |
| **Primary nghỉ đột xuất hoặc mất kết nối** | Backup tiếp nhận tạm; quản lý lịch chỉ định primary/backup mới và cập nhật hệ thống ngay |
| **Đổi ca do nghỉ phép hoặc ngày lễ** | Hai bên đồng ý, người duyệt kiểm tra năng lực và xung đột, thay đổi trên nguồn lịch chính thức, thử routing |
| **Primary và backup cùng không phản hồi** | Kích hoạt tuyến leo thang cuối và kênh khẩn cấp đã diễn tập |
| **Hai incident xảy ra đồng thời** | Chia responder theo mức độ/tác động; backup xử lý luồng thứ hai, IC điều phối tài nguyên hoặc huy động đội khác |
| **Incident kéo dài qua nhiều ca** | Bàn giao chủ động về trạng thái hệ thống, giả thuyết, hành động đã thử, rủi ro, mốc cập nhật và nhiệm vụ còn mở |
| **Người trực thiếu quyền production** | Chuyển sang người có quyền được cấp hợp lệ, khắc phục vấn đề quyền trong cải tiến hệ thống; không dùng tài khoản dùng chung trái chính sách |
| **Phụ thuộc thuộc đội khác** | Người sở hữu incident vẫn giữ phối hợp đến khi đội chuyên môn xác nhận tiếp nhận hạng mục cụ thể |

Thực hiện hoán đổi bằng hệ thống lịch chính thức. Thỏa thuận riêng trong tin nhắn nhưng không cập nhật routing là nguồn gây sự cố rất phổ biến: tên trên trang lịch và người thực sự được page sẽ không khớp.

## 8. Từ lịch trực đến quy trình Incident Command

Với cảnh báo đơn lẻ, primary có thể tự xử lý theo runbook. Khi tác động đạt tiêu chí incident nghiêm trọng, một dòng công việc khác phải bắt đầu:

1. **Xác định và công bố mức ảnh hưởng:** dịch vụ nào, người dùng nào, từ khi nào, còn tiếp diễn không; ghi rõ thông tin chưa chắc chắn.
2. **Chỉ định IC:** người điều phối mục tiêu và nhịp ứng phó; primary chịu trách nhiệm kỹ thuật ban đầu cho đến khi có phân công rõ hơn.
3. **Tách luồng xử lý và truyền thông:** responder giảm thiểu sự cố; IC duy trì quyết định, nhật ký và việc cần làm; người phụ trách truyền thông cập nhật theo chính sách.
4. **Gọi đúng nguồn lực:** backup, đội database, network, security, nhà cung cấp hoặc lãnh đạo vận hành tùy ảnh hưởng và quyền hạn.
5. **Xác minh khôi phục:** kiểm tra SLI, giao dịch đầu cuối, hàng đợi tồn, dữ liệu và phản hồi người dùng; theo dõi đủ lâu theo runbook.
6. **Hậu sự cố:** viết postmortem không đổ lỗi, phân tích đường phát hiện–ACK–leo thang–khắc phục; chỉnh lịch, routing, runbook và diễn tập.

Ví dụ nhịp cập nhật có thể là mỗi 15–30 phút trong Sev1, nhưng cần bám chính sách và nhu cầu thực tế. Tránh biến người đang sửa lỗi thành người phải liên tục viết nhiều bản báo cáo; IC và đầu mối truyền thông nên gánh phần điều phối.

## 9. Tình huống thực hành: Payment API lỗi ngoài giờ

Giả sử đang ở **tuần 1** của bảng lịch: **An trực chính, Chi trực dự phòng**. Payment API production có tỷ lệ giao dịch thất bại tăng mạnh, ảnh hưởng rõ rệt đến thanh toán; hệ thống phân loại sự cố theo tiêu chí Sev1 đã duyệt.

| Thời điểm ví dụ | Điều xảy ra | Điều hệ thống/quy trình cần bảo đảm |
| --- | --- | --- |
| **21:07** | Giám sát phát alert, pager gọi An | Alert gắn đúng dịch vụ và runbook; ghi mốc bắt đầu |
| **21:12** | An chưa ACK sau 5 phút | Routing tự gọi Chi; không chờ ai “nhớ” nhắn thủ công |
| **21:13** | Chi ACK, xác nhận An không liên lạc được và đánh giá tác động | Chi trở thành responder ban đầu; có quyền truy cập cần thiết |
| **21:15** | Incident Sev1 được công bố; Bình được phân vai IC, nhóm Data Platform được gọi vì có dấu hiệu nghẽn kết nối database | IC điều phối, responder tìm cách giảm thiểu, quyền sở hữu từng luồng được nêu rõ |
| **21:24** | Chi thực hiện phương án giảm thiểu đã phê duyệt theo runbook; nhóm dữ liệu điều tra giới hạn kết nối | Nhật ký ghi hành động, giả thuyết, hệ quả và điều kiện rollback |
| **21:39** | Tỷ lệ lỗi giảm, giao dịch mới thành công; còn backlog cần xử lý | Chưa đóng incident cho đến khi kiểm tra luồng đầu cuối, backlog và tính nhất quán dữ liệu |
| **22:05** | IC xác nhận tiêu chí khôi phục đạt, giao nhiệm vụ theo dõi và điều tra sau sự cố | Có chủ sở hữu các việc còn mở, kế hoạch cập nhật stakeholder và postmortem |

Các thời điểm và diễn biến đều **giả định để minh họa**. Điểm quyết định là quy trình vẫn vận hành khi primary vắng mặt. Nếu Chi cũng không phản hồi trước **21:17** (T+10), tuyến leo thang cuối đã được định nghĩa phải được kích hoạt. Nếu An xuất hiện sau khi Chi nhận trách nhiệm, hai người cần trao đổi và IC quyết định phân công mới, tránh giẫm chân.

Bài học từ tình huống không chỉ là “backup phải bắt máy”. Cần phân tích liệu alert gắn đúng tác động khách hàng, escalation có hoạt động đúng, responder được cấp quyền đủ, runbook có giúp giảm thiểu, truyền thông có được cập nhật và tiêu chí khôi phục có đủ chặt chẽ.

## 10. Đo lường và cải tiến lịch trực

Các chỉ số dưới đây nên được xem theo **xu hướng và phân bố theo ca/người/dịch vụ**, phục vụ cải tiến hệ thống thay vì dùng riêng lẻ để quy trách nhiệm cá nhân.

| Chỉ số | Cách hiểu/đo | Điều nên điều tra khi xấu đi |
| --- | --- | --- |
| **Độ phủ thực tế của lịch** | Tỷ lệ phút trong khung cam kết có primary và backup hợp lệ, khác người và có khả năng tiếp nhận | Thiếu nhân sự, ca trống, người nghỉ phép, định tuyến khác lịch |
| **TTA trung vị và P95** | Thời gian từ page đến ACK của người nhận trách nhiệm, tách theo Sev và khung giờ | Kênh page kém, thời hạn quá ngắn, trực quá tải, nhiễu alert |
| **Tỷ lệ leo thang vì không ACK** | Số alert phải gọi backup/tuyến cuối chia cho alert có yêu cầu page | Routing lỗi, liên hệ chưa cập nhật, lịch không khả thi |
| **Pager load/người/ca** | Số page, số lần thức giấc, số giờ trực tiếp xử lý ngoài giờ | Chất lượng giám sát, thiếu tự động hóa, chia ca không công bằng |
| **Tỷ lệ alert hành động được** | Tỷ lệ page dẫn đến quyết định/hành động hữu ích | Alert nhiễu, ngưỡng sai, trùng lặp, thiếu SLO định hướng |
| **Tỷ lệ bàn giao và diễn tập đạt yêu cầu** | Ca có xác nhận giao nhận; lần thử paging và fallback thành công | Runbook/đầu mối lạc hậu, thiếu quyền truy cập, thao tác khó thực hiện |

Ví dụ công thức độ phủ:

~~~text
Độ phủ lịch (%) =
    Số phút có primary và backup hợp lệ trong khung cam kết
    ------------------------------------------------------- × 100
          Tổng số phút thuộc khung hỗ trợ đã cam kết
~~~

Một mục tiêu giả định có thể là **không có phút thiếu người trực trong khung cam kết** và theo dõi **P95 thời gian ACK của Sev1** dưới ngưỡng do tổ chức định nghĩa. Không áp dụng máy móc một ngưỡng chung cho mọi đội. Chỉ số cần phản ánh cả chất lượng ứng phó và sức khỏe của người trực; mục tiêu ACK thấp đến mức buộc mọi người luôn thức là không bền vững.

Cách cải tiến cụ thể sau một incident hoặc buổi diễn tập:

- Tìm nơi mất thời gian: phát hiện, định tuyến, ACK, chẩn đoán, phân quyền, gọi SME hay bàn giao.
- Loại alert không hành động được, gộp cảnh báo trùng và sửa ngưỡng theo tác động người dùng.
- Bổ sung lệnh kiểm tra, rollback, đường dẫn dashboard và thông tin phụ thuộc vào runbook.
- Diễn tập tuyến backup, tuyến cuối và trường hợp paging thất bại; cập nhật danh bạ, quyền, lịch.
- Rà soát tổng tải trực, phân bổ cuối tuần/ngày lễ và khả năng nghỉ phục hồi; tăng nhân lực hoặc đổi mô hình ca khi cần.

## 11. Checklist phát hành lịch trực mới

Trước khi đưa lịch vào vận hành, người phụ trách có thể dùng checklist kiểm tra sau:

- [ ] Danh mục dịch vụ, môi trường, mức độ sự cố và thời gian cam kết đã được chủ sở hữu xác nhận.
- [ ] Mọi ca có primary và backup **khác người**, đủ quyền và năng lực.
- [ ] Ca được tạo trên **nguồn lịch duy nhất**; múi giờ, ngày lễ, nghỉ phép và đổi ca không gây khoảng hở.
- [ ] Routing từ alert → primary → backup → tuyến cuối được cấu hình theo mức độ và giờ hỗ trợ.
- [ ] Cảnh báo thường và ticket không cần phản hồi khẩn cấp không đánh thức người ngoài giờ.
- [ ] Có điều kiện huy động IC, chuyên gia và đầu mối truyền thông khi tuyên bố incident.
- [ ] Runbook, dashboard, hệ thống log, quyền truy cập, liên hệ khẩn cấp và rollback đã được kiểm tra.
- [ ] Đã gửi alert thử tới **đúng người trực thực tế**, mô phỏng primary không ACK và kiểm tra backup/tuyến cuối.
- [ ] Có quy trình giao ca, xử lý incident kéo dài, đổi ca và mất khả năng liên lạc.
- [ ] Đã thống nhất cách đo độ phủ, tải trực, TTA và lịch rà soát cải tiến.

## Kết luận

Thiết kế lịch trực là thiết kế **năng lực ứng phó có thể kiểm chứng**. Trực chính tạo một điểm chịu trách nhiệm đầu tiên; trực dự phòng bảo đảm tính liên tục khi điểm đó không sẵn sàng; phạm vi hỗ trợ xác định hệ thống và mức độ nào thực sự được cam kết; chính sách leo thang, giao ca và Incident Command nối các mắt xích thành quy trình ứng phó trọn vẹn.

Lịch trực chỉ đáng tin cậy khi đã được **thử bằng cảnh báo thật hoặc diễn tập kiểm soát**, có người nhận được page và hành động được. Sau mỗi sự cố, dùng dữ liệu từ quá trình phát hiện, phân cấp, điều phối, giảm thiểu, truyền thông, xác minh khôi phục và postmortem để làm rõ chỗ cần cải tiến trong lịch, đường leo thang và runbook.
