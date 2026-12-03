# Continuity strategy

Continuity strategy (chiến lược liên tục kinh doanh) là tập hợp lựa chọn và phương án được tổ chức thiết kế để duy trì hoặc khôi phục các hoạt động ưu tiên khi xảy ra gián đoạn. Chiến lược xác định tổ chức sẽ tiếp tục cung cấp sản phẩm, dịch vụ và quy trình trọng yếu bằng cách nào, sử dụng con người, địa điểm, công nghệ, dữ liệu, nhà cung cấp và nguồn lực thay thế nào, trong giới hạn thời gian và mức dịch vụ đã xác định.

Chiến lược liên tục kinh doanh được xây dựng dựa trên Business Impact Analysis (BIA), đánh giá rủi ro và yêu cầu của các bên liên quan. BIA giúp xác định hoạt động nào quan trọng, gián đoạn gây tác động ra sao theo thời gian và mức gián đoạn tối đa có thể chấp nhận. Từ đó, tổ chức lựa chọn phương án như làm việc từ địa điểm thay thế, vận hành thủ công, chuyển tải sang hệ thống dự phòng, khôi phục dữ liệu, sử dụng nhà cung cấp thay thế hoặc giảm tạm thời mức dịch vụ.

Trong module **SECURITY_GOVERNANCE_RISK**, continuity strategy kết nối quản trị rủi ro, an toàn thông tin, quản lý nhà cung cấp, vận hành và quyết định của lãnh đạo. Chiến lược phải tính đến cả sự cố an ninh mạng, mất dữ liệu, lỗi hạ tầng, gián đoạn nhân sự, sự cố tại địa điểm, nhà cung cấp không sẵn sàng và các sự kiện đồng thời. Mục tiêu không chỉ là khởi động lại hệ thống mà là khôi phục hoạt động kinh doanh theo thứ tự ưu tiên, với mức độ an toàn và bằng chứng phù hợp.

## 1. Mục tiêu và phạm vi của continuity strategy

Một chiến lược liên tục tốt giúp tổ chức biết trước cần duy trì điều gì, chấp nhận gián đoạn trong bao lâu, sử dụng phương án thay thế nào và ai có quyền kích hoạt. Khi sự cố xảy ra, đội ứng phó có thể hành động theo các quyết định đã chuẩn bị thay vì phải tự thiết kế phương án trong tình huống áp lực.

Chiến lược liên tục kinh doanh nhằm:

- duy trì các hoạt động và dịch vụ ưu tiên ở mức tối thiểu chấp nhận được;
- giới hạn tác động tới khách hàng, nhân viên, đối tác và cộng đồng;
- khôi phục hoạt động trong thời gian mục tiêu;
- bảo vệ con người, dữ liệu, tài sản và nghĩa vụ pháp lý;
- xác định nguồn lực thay thế khi địa điểm, nhân sự hoặc hệ thống chính không sẵn sàng;
- quản lý phụ thuộc giữa quy trình, công nghệ và nhà cung cấp;
- phối hợp Business Continuity Plan (BCP), Disaster Recovery (DR), incident response và crisis management;
- tạo cơ sở cho đầu tư dự phòng, phục hồi và bảo hiểm;
- duy trì khả năng kiểm tra, diễn tập và cải tiến.

Phạm vi có thể bao gồm toàn doanh nghiệp, một pháp nhân, một đơn vị kinh doanh, một sản phẩm, một dịch vụ, một địa điểm hoặc một quy trình. Phạm vi cần được xác định rõ để tránh một kế hoạch chỉ bao phủ hệ thống CNTT nhưng bỏ sót con người, đối tác, địa điểm hoặc quy trình nghiệp vụ.

## 2. Phân biệt BCP, DR, incident response và crisis management

Các năng lực này liên quan nhưng có mục tiêu và phạm vi khác nhau. Chúng cần được phối hợp trong một mô hình quản trị sự cố và liên tục.

| Năng lực | Mục tiêu | Câu hỏi chính |
|---|---|---|
| Business Continuity Management (BCM) | Quản trị khả năng duy trì hoạt động trong gián đoạn | Tổ chức chuẩn bị và cải tiến năng lực liên tục như thế nào? |
| Business Continuity Plan (BCP) | Hướng dẫn duy trì/khôi phục hoạt động nghiệp vụ | Đội nghiệp vụ tiếp tục công việc bằng cách nào? |
| Disaster Recovery (DR) | Khôi phục hệ thống CNTT, dữ liệu và hạ tầng | Công nghệ và dữ liệu được khôi phục ra sao? |
| Incident response | Phát hiện, phân tích, ngăn chặn và xử lý sự cố | Sự cố đang xảy ra là gì và cần kiểm soát thế nào? |
| Crisis management | Điều phối quyết định cấp lãnh đạo trong khủng hoảng | Ai ra quyết định chiến lược, truyền thông và phân bổ nguồn lực? |
| Emergency response | Bảo vệ con người và ứng phó tình huống khẩn cấp | Làm thế nào bảo đảm an toàn tức thời? |

Ví dụ, một cuộc tấn công ransomware có thể kích hoạt incident response để cô lập hệ thống và điều tra; crisis management để quyết định thông báo và phân bổ nguồn lực; BCP để tiếp tục xử lý nghiệp vụ qua phương án thay thế; DR để khôi phục hệ thống và dữ liệu sau khi đã xác minh an toàn.

Không nên đồng nhất việc khôi phục máy chủ với việc khôi phục kinh doanh. Hệ thống có thể hoạt động trở lại nhưng nhân viên chưa có quyền truy cập, dữ liệu chưa được đối soát, nhà cung cấp chưa sẵn sàng hoặc khách hàng chưa thể sử dụng dịch vụ.

## 3. Cơ sở xây dựng chiến lược: BIA và đánh giá rủi ro

Continuity strategy phải dựa trên hiểu biết về tác động của gián đoạn và các kịch bản có thể gây gián đoạn.

### 3.1. Business Impact Analysis

BIA là quá trình xác định hoạt động, sản phẩm và dịch vụ quan trọng; đánh giá hậu quả khi chúng bị gián đoạn theo thời gian; xác định nguồn lực cần thiết và mục tiêu phục hồi.

BIA thường xem xét:

- tác động tài chính và doanh thu;
- tác động tới khách hàng và dịch vụ;
- nghĩa vụ pháp lý, quy định và hợp đồng;
- an toàn con người và tác động xã hội;
- uy tín và niềm tin;
- tác động vận hành và chuỗi cung ứng;
- phụ thuộc vào hệ thống, dữ liệu, địa điểm và nhân sự;
- mức độ tác động tăng theo thời gian.

### 3.2. Xác định hoạt động ưu tiên

Không nên chọn hoạt động ưu tiên chỉ dựa trên chức danh hoặc mức độ hiển thị của đơn vị. Cần xem hoạt động nào tạo ra dịch vụ trọng yếu, đáp ứng nghĩa vụ bắt buộc, hỗ trợ hoạt động khác hoặc có tác động lớn nếu dừng.

Ví dụ:

| Hoạt động | Tác động khi gián đoạn | Ưu tiên tham khảo |
|---|---|---|
| Xử lý giao dịch thanh toán | Giao dịch khách hàng bị dừng, phát sinh nghĩa vụ đối soát và hỗ trợ | Rất cao |
| Hỗ trợ khách hàng qua kênh chính | Khách hàng không nhận được hướng dẫn hoặc hỗ trợ | Cao |
| Báo cáo quản trị nội bộ định kỳ | Chậm quyết định hoặc báo cáo nội bộ | Trung bình |
| Phân tích dữ liệu không thiết yếu | Trì hoãn phân tích nhưng không dừng dịch vụ cốt lõi | Thấp hơn |

Mức ưu tiên phải được xác nhận theo bối cảnh tổ chức, nghĩa vụ và tác động thực tế.

### 3.3. Đánh giá rủi ro gián đoạn

Đánh giá rủi ro xem xét nguyên nhân, khả năng xảy ra, điểm yếu và hiệu lực kiểm soát. Kịch bản có thể gồm:

- mất điện hoặc hạ tầng tại địa điểm;
- mất kết nối mạng hoặc viễn thông;
- lỗi cloud region hoặc dịch vụ nền tảng;
- hỏng dữ liệu hoặc lỗi triển khai;
- ransomware, phá hoại hoặc xâm nhập;
- nhân sự chủ chốt không thể làm việc;
- nhà cung cấp trọng yếu mất khả năng cung cấp dịch vụ;
- sự cố vật lý, thiên tai hoặc dịch bệnh;
- lỗi quy trình, gian lận hoặc sai sót con người;
- sự cố đồng thời tại địa điểm chính và dự phòng.

BIA trả lời điều gì quan trọng và tác động theo thời gian; đánh giá rủi ro giúp hiểu sự kiện nào có thể làm gián đoạn và kiểm soát nào cần thiết. Hai hoạt động bổ sung cho nhau.

## 4. Các thuật ngữ và mục tiêu phục hồi

Các mục tiêu thời gian và dữ liệu phải được định nghĩa rõ để lựa chọn chiến lược và kiểm tra khả năng đáp ứng.

### 4.1. Maximum Tolerable Period of Disruption (MTPD)

MTPD là khoảng thời gian tối đa mà tổ chức có thể chịu gián đoạn một hoạt động trước khi tác động trở nên không thể chấp nhận theo tiêu chí đã xác định. Một số tổ chức sử dụng thuật ngữ Maximum Tolerable Downtime (MTD) hoặc Maximum Acceptable Outage (MAO) với cách định nghĩa riêng. Cần thống nhất thuật ngữ trong chính sách và không mặc định các khái niệm luôn hoàn toàn giống nhau.

### 4.2. Recovery Time Objective (RTO)

RTO là mục tiêu thời gian khôi phục một hoạt động, hệ thống hoặc dịch vụ sau khi gián đoạn. RTO cần ngắn hơn giới hạn gián đoạn có thể chịu đựng, đồng thời tính đến thời gian phát hiện, quyết định, kích hoạt, phục hồi, xác minh và đưa dịch vụ trở lại.

RTO không chỉ là thời gian chạy xong bản backup. Nếu cần 2 giờ để khôi phục máy chủ nhưng mất thêm 5 giờ để xác minh dữ liệu, khôi phục quyền truy cập và đối soát nghiệp vụ, thời gian phục hồi dịch vụ thực tế phải tính cả các bước này.

### 4.3. Recovery Point Objective (RPO)

RPO là mức mất dữ liệu tối đa có thể chấp nhận, thường được biểu diễn bằng khoảng thời gian dữ liệu có thể bị mất khi phục hồi. Ví dụ, RPO 15 phút nghĩa là tổ chức đặt mục tiêu giới hạn lượng dữ liệu mất tương đương tối đa khoảng 15 phút hoạt động, tùy điểm tham chiếu và cơ chế đo đã thống nhất.

RPO cần gắn với dữ liệu và quy trình nghiệp vụ. Một hệ thống có thể có nhiều loại dữ liệu với yêu cầu khác nhau: giao dịch tài chính cần mức mất dữ liệu rất thấp, trong khi dữ liệu phân tích có thể chấp nhận khoảng thời gian dài hơn.

### 4.4. Minimum Business Continuity Objective (MBCO)

MBCO là mức sản phẩm/dịch vụ hoặc hoạt động tối thiểu mà tổ chức cần duy trì trong thời gian gián đoạn để đáp ứng nhu cầu ưu tiên. MBCO có thể mô tả số lượng giao dịch, tỷ lệ dịch vụ, nhóm khách hàng, chức năng hoặc năng lực xử lý tối thiểu.

Ví dụ, trong thời gian khôi phục đầy đủ, trung tâm hỗ trợ có thể duy trì kênh tiếp nhận yêu cầu khẩn cấp và xử lý các trường hợp ưu tiên, trong khi chức năng báo cáo nâng cao tạm thời bị hạn chế.

### 4.5. WRT và thời gian phục hồi thực tế

Work Recovery Time (WRT) là thời gian cần để hoàn tất các công việc sau khi hệ thống hoặc hoạt động đã được phục hồi, ví dụ đối soát, nhập lại dữ liệu, xử lý tồn đọng và xác nhận tính chính xác. Khi lập kế hoạch, cần tính WRT để không nhầm thời điểm hạ tầng hoạt động với thời điểm nghiệp vụ trở lại trạng thái ổn định.

### 4.6. Quan hệ giữa các mục tiêu

~~~text
MTPD / MAO: giới hạn gián đoạn có thể chịu đựng
RTO: mục tiêu khôi phục hoạt động/dịch vụ
RPO: mức mất dữ liệu có thể chấp nhận
MBCO: mức hoạt động tối thiểu cần duy trì
WRT: thời gian hoàn tất công việc sau phục hồi
~~~

RTO phải được đặt trong giới hạn MTPD theo cách tổ chức định nghĩa. RPO không phải thời gian khôi phục; MBCO không phải một con số thời gian. Các mục tiêu cần được xác nhận với business owner và kiểm tra tính khả thi về kỹ thuật, chi phí và năng lực vận hành.

### 4.7. Ví dụ mục tiêu

| Hoạt động | MTPD minh họa | RTO mục tiêu | RPO mục tiêu | MBCO |
|---|---:|---:|---:|---|
| Xử lý giao dịch trọng yếu | 4 giờ | 1 giờ | 5 phút | Duy trì kênh giao dịch tối thiểu đã phê duyệt |
| Hỗ trợ khách hàng khẩn cấp | 8 giờ | 2 giờ | 30 phút | Tiếp nhận và xử lý yêu cầu ưu tiên |
| Báo cáo phân tích nội bộ | 3 ngày | 1 ngày | 24 giờ | Có thể trì hoãn báo cáo không thiết yếu |

Các số liệu chỉ minh họa cách diễn đạt, không phải chuẩn chung. Mục tiêu thực tế phải được xác định bằng BIA, nghĩa vụ và khả năng phục hồi.

## 5. Từ BIA đến lựa chọn chiến lược

Sau BIA, tổ chức cần xác định chiến lược phù hợp cho từng hoạt động ưu tiên và nguồn lực hỗ trợ.

Quy trình tổng quát:

~~~mermaid
flowchart TD
    A[Phạm vi và bối cảnh] --> B[Business Impact Analysis]
    B --> C[Đánh giá rủi ro gián đoạn]
    C --> D[Xác định MTPD, RTO, RPO, MBCO]
    D --> E[Phân tích nguồn lực và phụ thuộc]
    E --> F[Phát triển phương án liên tục]
    F --> G[Đánh giá chi phí, lợi ích và rủi ro]
    G --> H[Phê duyệt chiến lược]
    H --> I[BCP, DR và playbook]
    I --> J[Diễn tập, đo lường và cải tiến]
    J --> B
~~~

### 5.1. Xác định yêu cầu hoạt động

Với mỗi hoạt động ưu tiên, cần ghi:

- dịch vụ và đầu ra;
- khách hàng hoặc đối tượng nhận dịch vụ;
- giờ hoạt động và mùa vụ;
- MTPD, RTO, RPO và MBCO;
- nhân sự và kỹ năng cần thiết;
- ứng dụng, dữ liệu và hạ tầng;
- địa điểm và thiết bị;
- nhà cung cấp và kết nối;
- nghĩa vụ pháp lý và hợp đồng;
- quy trình phụ thuộc trước/sau.

### 5.2. Phát triển nhiều phương án

Không nên chọn ngay một phương án trước khi hiểu các lựa chọn. Có thể so sánh vận hành thủ công, địa điểm thay thế, năng lực dự phòng, cloud failover, nhà cung cấp thay thế hoặc ưu tiên dịch vụ theo nhóm khách hàng.

### 5.3. Đánh giá trade-off

Mỗi chiến lược cần đánh giá:

- thời gian triển khai và thời gian phục hồi;
- chi phí đầu tư và vận hành;
- độ phức tạp;
- khả năng mở rộng;
- mức độ phụ thuộc vào nhà cung cấp;
- rủi ro an ninh và quyền riêng tư;
- khả năng đáp ứng RTO/RPO;
- khả năng kiểm thử;
- rủi ro tập trung và sự kiện chung;
- yêu cầu nhân lực và kỹ năng.

### 5.4. Phê duyệt và ghi nhận

Business owner xác nhận yêu cầu, risk owner đánh giá rủi ro, IT/operations xác nhận tính khả thi, finance xem xét chi phí, legal/compliance kiểm tra nghĩa vụ và cấp có thẩm quyền phê duyệt chiến lược. Quyết định cần có căn cứ và ngày rà soát.

## 6. Các nhóm chiến lược liên tục

Chiến lược thường kết hợp nhiều phương án. Không có một lựa chọn duy nhất phù hợp cho mọi hoạt động.

### 6.1. Chiến lược con người

- đào tạo chéo để giảm phụ thuộc vào một cá nhân;
- xác định người thay thế và quyền ủy nhiệm;
- duy trì danh sách liên hệ khẩn cấp;
- thiết lập khả năng làm việc từ xa;
- cung cấp thiết bị và kết nối dự phòng;
- bảo đảm sức khỏe, an toàn và hỗ trợ nhân viên;
- xác định nhân sự tối thiểu cho MBCO;
- kiểm soát quyền truy cập khi huy động nhân sự thay thế.

### 6.2. Chiến lược quy trình

- quy trình thủ công có kiểm soát;
- biểu mẫu và danh sách công việc ngoại tuyến;
- ưu tiên khách hàng và giao dịch;
- giảm tạm thời chức năng không thiết yếu;
- chuyển giao giữa nhóm hoặc địa điểm;
- đối soát và nhập lại dữ liệu sau gián đoạn;
- cơ chế phê duyệt thay thế;
- quy trình xử lý backlog.

Quy trình thủ công cần giới hạn dữ liệu được ghi, người có quyền truy cập, cách bảo vệ hồ sơ và cách nhập lại sau khi hệ thống phục hồi. Không nên dùng spreadsheet hoặc email cá nhân không kiểm soát để xử lý dữ liệu nhạy cảm.

### 6.3. Chiến lược địa điểm

- làm việc từ xa;
- chuyển sang văn phòng hoặc cơ sở thay thế;
- sử dụng không gian làm việc dự phòng;
- chuyển hoạt động sang đơn vị hoặc địa điểm khác;
- bố trí thiết bị, kết nối và kiểm soát vật lý;
- xác định khoảng cách địa lý và rủi ro chung giữa địa điểm chính/dự phòng.

Địa điểm thay thế phải có điện, mạng, thiết bị, quyền truy cập, năng lực và an toàn vật lý. Nếu hai địa điểm cùng nằm trong vùng có thể chịu ảnh hưởng của một sự kiện, mức độ độc lập có thể không đủ.

### 6.4. Chiến lược công nghệ

- dự phòng phần cứng hoặc hạ tầng;
- failover sang site/region khác;
- active-active hoặc active-passive;
- cluster và high availability;
- backup/restore;
- image hoặc infrastructure-as-code để dựng lại;
- môi trường thay thế;
- chuyển sang dịch vụ SaaS hoặc nền tảng khác;
- phương án giảm tải hoặc vận hành ở chế độ degraded.

High availability giảm gián đoạn do một số lỗi thành phần, nhưng không tự thay thế backup hoặc DR. Một lỗi logic, mã độc hoặc thao tác xóa nhầm có thể được nhân bản sang cả hai phía.

### 6.5. Chiến lược dữ liệu

- backup theo lịch và theo mức thay đổi;
- bản sao độc lập hoặc immutable khi phù hợp;
- replication;
- point-in-time recovery;
- lưu bản sao ngoại tuyến hoặc tách quyền;
- kiểm tra tính toàn vẹn;
- phục hồi theo thứ tự phụ thuộc;
- đối soát dữ liệu và xử lý giao dịch dở dang.

Replication không phải lúc nào cũng là backup. Nếu dữ liệu bị xóa hoặc mã hóa trái phép, thay đổi có thể được replicate. Cần có bản sao và điểm phục hồi cho phép quay lại trạng thái an toàn.

### 6.6. Chiến lược nhà cung cấp

- nhà cung cấp thay thế đã được thẩm định;
- hợp đồng dự phòng hoặc capacity reservation;
- quyền chuyển dữ liệu và cấu hình;
- phương án dùng dịch vụ khác;
- cơ chế hỗ trợ ưu tiên;
- quy trình escalation;
- quyền nhận bằng chứng và kiểm tra;
- kế hoạch thoát và chuyển đổi.

Không nên giả định nhà cung cấp có thể tăng capacity ngay trong khủng hoảng. Khả năng, SLA, quota, vùng cung cấp và phụ thuộc của nhà cung cấp cần được xác minh.

### 6.7. Chiến lược truyền thông

- kênh liên lạc nội bộ dự phòng;
- danh sách liên hệ được cập nhật;
- thông điệp cho khách hàng, đối tác và nhân viên;
- đầu mối phát ngôn;
- mẫu thông báo;
- cơ chế phê duyệt và rà soát pháp lý;
- phương án khi email, điện thoại hoặc nền tảng cộng tác chính bị gián đoạn.

Truyền thông phải chính xác, đúng thẩm quyền và phù hợp nghĩa vụ thông báo. Không nên công bố thông tin chưa xác minh hoặc chi tiết có thể làm tăng rủi ro an ninh.

## 7. Chiến lược dự phòng công nghệ

Các mô hình dự phòng thường được phân biệt theo mức độ sẵn sàng và thời gian cần để đưa hoạt động trở lại.

### 7.1. Backup and restore

Backup and restore lưu bản sao dữ liệu/cấu hình và khôi phục khi cần. Phương án có thể có chi phí thấp hơn site dự phòng luôn sẵn sàng, nhưng thời gian dựng lại, truyền dữ liệu, kiểm tra và đối soát có thể dài.

Phù hợp với hoạt động có RTO/RPO cho phép thời gian khôi phục dài hơn, nếu việc backup và restore được kiểm tra thường xuyên.

### 7.2. Cold site

Cold site là địa điểm hoặc môi trường thay thế có hạ tầng cơ bản nhưng cần thời gian để lắp đặt, cấu hình hoặc nạp dữ liệu trước khi hoạt động. Chi phí duy trì thường thấp hơn nhưng RTO có thể dài.

### 7.3. Warm site

Warm site có sẵn một phần hạ tầng, cấu hình hoặc dữ liệu được đồng bộ định kỳ. Cần hoàn tất một số bước trước khi chuyển hoạt động, do đó thời gian phục hồi thường ngắn hơn cold site.

### 7.4. Hot site

Hot site có hạ tầng và cấu hình gần sẵn sàng, dữ liệu được đồng bộ theo cơ chế phù hợp. Có thể đưa hoạt động trở lại nhanh hơn nhưng chi phí và độ phức tạp cao hơn.

### 7.5. Active-passive

Hệ thống chính xử lý lưu lượng, hệ thống dự phòng ở trạng thái chờ hoặc nhận dữ liệu đồng bộ. Khi hệ thống chính gặp sự cố, đội vận hành chuyển tải sang phía dự phòng theo quy trình.

Cần kiểm tra:

- replication lag;
- khả năng kích hoạt và chuyển vùng;
- cấu hình mạng, DNS và identity;
- năng lực phía dự phòng;
- khả năng chuyển ngược (failback);
- tính nhất quán dữ liệu.

### 7.6. Active-active

Nhiều site/region cùng xử lý lưu lượng. Mô hình có thể giảm thời gian chuyển đổi nhưng đòi hỏi thiết kế nhất quán dữ liệu, định tuyến, xử lý lỗi và vận hành phức tạp hơn.

Active-active không tự bảo đảm không mất dữ liệu hoặc không gián đoạn. Cần đánh giá failure mode, split-brain, xung đột dữ liệu, phụ thuộc chung và khả năng điều phối.

### 7.7. So sánh chiến lược

| Chiến lược | Mức sẵn sàng | RTO tương đối | Chi phí/độ phức tạp | Lưu ý |
|---|---|---|---|---|
| Backup/restore | Thấp đến trung bình | Dài hơn | Thấp đến trung bình | Cần kiểm thử restore và bảo vệ backup |
| Cold site | Thấp | Dài | Thấp hơn | Cần chuẩn bị nhiều khi kích hoạt |
| Warm site | Trung bình | Trung bình | Trung bình | Cần hoàn tất cấu hình/dữ liệu |
| Hot site | Cao | Ngắn hơn | Cao | Cần đồng bộ, vận hành và kiểm thử |
| Active-passive | Cao | Ngắn đến trung bình | Cao | Cần kiểm thử failover/failback |
| Active-active | Rất cao trong một số thiết kế | Có thể rất ngắn | Rất cao | Phức tạp về dữ liệu và failure mode |

Thứ tự trên chỉ mang tính tương đối. RTO/RPO thực tế phụ thuộc kiến trúc, dữ liệu, dung lượng, quy trình và kết quả thử nghiệm.

## 8. Chiến lược khôi phục dữ liệu và bảo vệ backup

Dữ liệu là thành phần trọng yếu của nhiều dịch vụ. Một chiến lược liên tục cần bảo đảm bản sao có thể phục hồi và không bị phá hủy cùng hệ thống chính.

### 8.1. Nguyên tắc backup

- xác định dữ liệu và cấu hình cần bảo vệ;
- đặt lịch theo RPO;
- xác định retention và nhu cầu lưu trữ;
- mã hóa khi lưu và truyền;
- giới hạn quyền đọc, xóa và thay đổi;
- tách biệt danh tính quản trị backup;
- bảo vệ bản sao trước ransomware và xóa trái phép;
- theo dõi job, lỗi và dung lượng;
- kiểm tra tính toàn vẹn;
- thực hiện restore test.

### 8.2. 3-2-1 và biến thể

Nguyên tắc 3-2-1 thường được dùng như một hướng dẫn: duy trì nhiều bản sao, trên nhiều loại phương tiện hoặc miền lưu trữ, và có ít nhất một bản sao tách biệt khỏi môi trường chính. Một số tổ chức mở rộng bằng bản sao offline/immutable và kiểm tra khả năng khôi phục. Cần chọn thiết kế phù hợp với threat model, nền tảng và RPO/RTO.

### 8.3. Immutable và offline backup

Immutable backup hạn chế thay đổi hoặc xóa trong thời hạn được bảo vệ. Offline backup tách khỏi kết nối thông thường. Hai phương án có thể giảm rủi ro ransomware nhưng cần quản lý quyền, thời hạn, quy trình khôi phục và kiểm tra tính khả dụng.

### 8.4. Restore validation

Kiểm tra restore cần xác minh:

- dữ liệu phục hồi có đọc được không;
- tính nhất quán và toàn vẹn;
- ứng dụng có hoạt động với dữ liệu đó không;
- quyền và cấu hình có chính xác không;
- dữ liệu có đáp ứng điểm RPO không;
- thời gian phục hồi có đạt RTO không;
- nghiệp vụ có thể đối soát và tiếp tục không.

Một job backup báo thành công không chứng minh dữ liệu có thể khôi phục.

### 8.5. Thứ tự phục hồi

Một số hệ thống phụ thuộc lẫn nhau. Thứ tự có thể gồm identity, network, DNS, key management, database, middleware, application, monitoring và kênh phục vụ khách hàng. Cần lập bản đồ phụ thuộc và xác định thứ tự phục hồi đã kiểm thử.

## 9. Chiến lược duy trì hoạt động nghiệp vụ

Không phải mọi hoạt động đều có thể chuyển ngay sang công nghệ dự phòng. Nhiều quy trình cần phương án thủ công hoặc mức dịch vụ tối thiểu.

### 9.1. Manual workaround

Phương án thủ công có thể gồm:

- nhận yêu cầu qua kênh thay thế;
- dùng biểu mẫu được phê duyệt;
- ghi nhận giao dịch vào sổ kiểm soát;
- xử lý ưu tiên theo tiêu chí;
- áp dụng phê duyệt kép;
- lưu bằng chứng và đánh số giao dịch;
- nhập lại và đối soát sau phục hồi.

### 9.2. Giới hạn rủi ro của quy trình thủ công

Quy trình thủ công có thể làm tăng nguy cơ gian lận, sai sót, lộ dữ liệu và thiếu audit trail. Cần xác định:

- dữ liệu tối thiểu được ghi;
- nơi lưu và người có quyền truy cập;
- cơ chế kiểm tra chéo;
- hạn mức và loại giao dịch được phép;
- cách bảo vệ biểu mẫu;
- cách xử lý bản ghi trùng hoặc không đầy đủ;
- cách nhập lại và đối soát;
- thời điểm dừng phương án thủ công.

### 9.3. Degraded service

Degraded service là trạng thái cung cấp dịch vụ ở mức giảm nhưng vẫn duy trì chức năng ưu tiên. Ví dụ, một nền tảng có thể tạm dừng báo cáo nâng cao hoặc chức năng không thiết yếu để duy trì giao dịch cốt lõi.

MBCO cần mô tả rõ chức năng nào được giữ, chức năng nào tạm dừng, khách hàng nào được ưu tiên và điều kiện quay lại mức dịch vụ bình thường.

### 9.4. Backlog recovery

Sau khi hệ thống phục hồi, tổ chức cần xử lý backlog. Phải xác định thứ tự ưu tiên, nguồn dữ liệu, chống xử lý trùng, đối soát và thông báo khách hàng. Nếu chỉ khôi phục hệ thống mà không xử lý backlog, hoạt động kinh doanh vẫn có thể chưa trở lại bình thường.

## 10. Chiến lược nhân sự và địa điểm

Khả năng liên tục phụ thuộc vào người có kỹ năng và điều kiện làm việc.

### 10.1. Nhân sự thay thế

- xác định vai trò trọng yếu và người dự phòng;
- đào tạo chéo;
- lưu tài liệu thao tác;
- xác định quyền ủy nhiệm;
- quản lý danh sách liên hệ;
- duy trì lịch trực và cơ chế gọi hỗ trợ;
- kiểm soát truy cập khi huy động nhân sự thay thế.

### 10.2. Làm việc từ xa

Chiến lược remote work cần:

- thiết bị được quản lý;
- MFA và endpoint protection;
- kết nối an toàn;
- quyền truy cập tối thiểu;
- kênh cộng tác dự phòng;
- hỗ trợ người dùng;
- quy tắc bảo vệ thông tin khi làm việc tại địa điểm không kiểm soát.

Làm việc từ xa không phải phương án phù hợp cho mọi vai trò. Một số hoạt động cần thiết bị chuyên dụng, truy cập vật lý hoặc yêu cầu phân tách nhiệm vụ.

### 10.3. Địa điểm thay thế

Đánh giá địa điểm thay thế theo:

- khả năng tiếp cận và an toàn;
- điện, mạng và thiết bị;
- năng lực chỗ ngồi;
- khoảng cách và rủi ro chung;
- quyền truy cập và bảo mật vật lý;
- hỗ trợ và dịch vụ thiết yếu;
- khả năng duy trì trong thời gian cần thiết.

### 10.4. Sự kiện ảnh hưởng nhiều địa điểm

Thiên tai, mất điện diện rộng, sự cố viễn thông hoặc khủng hoảng y tế có thể ảnh hưởng đồng thời địa điểm chính và dự phòng. Cần xem xét đa dạng địa lý, nhà cung cấp điện/mạng độc lập, làm việc từ xa và phân tán nhân sự.

## 11. Chiến lược nhà cung cấp và chuỗi cung ứng

Nhà cung cấp cloud, viễn thông, thanh toán, định danh, trung tâm dữ liệu và dịch vụ hỗ trợ có thể là phụ thuộc trọng yếu. BCP nội bộ không đủ nếu nhà cung cấp không thể tiếp tục dịch vụ.

### 11.1. Xác định phụ thuộc

Với mỗi dịch vụ, cần biết:

- nhà cung cấp trực tiếp và nhà thầu phụ;
- dịch vụ và tài sản được cung cấp;
- dữ liệu và quyền truy cập;
- SLA và cam kết phục hồi;
- vùng địa lý và failure domain;
- khả năng thay thế;
- thời gian chuyển đổi;
- phụ thuộc kỹ thuật và hợp đồng;
- kênh liên lạc khẩn cấp.

### 11.2. Đánh giá continuity capability

Yêu cầu nhà cung cấp cung cấp bằng chứng phù hợp:

- BCP/DR overview;
- kết quả diễn tập hoặc báo cáo assurance;
- mục tiêu RTO/RPO của dịch vụ;
- cơ chế backup, failover và phục hồi;
- thông báo sự cố và escalation;
- danh sách nhà thầu phụ trọng yếu;
- khả năng tăng capacity;
- phương án hoàn trả/xuất dữ liệu;
- kế hoạch exit và chuyển đổi.

Không nên chỉ dựa vào lời xác nhận “dịch vụ có HA”. Cần xác minh phạm vi, kỳ, giới hạn và trách nhiệm của khách hàng trong mô hình shared responsibility.

### 11.3. Multi-provider và alternative supplier

Sử dụng nhiều nhà cung cấp có thể giảm phụ thuộc nhưng cũng làm tăng độ phức tạp, chi phí và rủi ro tích hợp. Cần đánh giá:

- dữ liệu có thể chuyển đổi không;
- định dạng và API có tương thích không;
- danh tính và quyền có thể thay thế không;
- hợp đồng có cho phép chuyển không;
- năng lực dự phòng đã được giữ chỗ chưa;
- nhà cung cấp thay thế có độc lập về hạ tầng không.

### 11.4. Concentration risk

Hai nhà cung cấp có thể cùng phụ thuộc vào một nền tảng cloud, trung tâm dữ liệu hoặc nhà mạng. Cần xem phụ thuộc cấp dưới để tránh giả định rằng có hai nhà cung cấp đồng nghĩa có hai failure domain độc lập.

## 12. Chiến lược truyền thông và crisis coordination

Trong gián đoạn, thiếu thông tin hoặc thông tin mâu thuẫn có thể làm tăng tác động. Chiến lược truyền thông cần được chuẩn bị trước.

### 12.1. Nhóm đối tượng

- nhân viên và quản lý;
- khách hàng;
- đối tác và nhà cung cấp;
- cơ quan quản lý;
- cổ đông hoặc hội đồng quản trị;
- đơn vị ứng cứu và bảo hiểm;
- truyền thông/công chúng khi cần.

### 12.2. Nguyên tắc

- chỉ người được ủy quyền mới phát ngôn;
- thông tin phải được xác minh;
- thông điệp rõ về dịch vụ bị ảnh hưởng và hành động cần thiết;
- không tiết lộ chi tiết nhạy cảm không cần thiết;
- tuân thủ thời hạn thông báo theo luật và hợp đồng;
- cập nhật theo nhịp đã thống nhất;
- lưu bản sao và thời điểm thông báo.

### 12.3. Kênh liên lạc dự phòng

Nếu email hoặc công cụ cộng tác chính bị ảnh hưởng, tổ chức cần kênh thay thế được kiểm soát, danh sách liên hệ ngoại tuyến, cơ chế xác minh người nhận và quy trình bảo vệ thông tin. Không nên chuyển sang kênh cá nhân không được phê duyệt mà không đánh giá rủi ro.

### 12.4. Crisis management team

Đội quản lý khủng hoảng có thể gồm sponsor/CEO, business owner, operations, CISO, legal, communications, HR và vendor management. Đội này quyết định ưu tiên, nguồn lực, thông điệp và mức độ chấp nhận tác động ở cấp tổ chức.

## 13. Chiến lược theo kịch bản gián đoạn

Một chiến lược cần được kiểm tra với nhiều kịch bản, không chỉ một tình huống đơn lẻ.

### 13.1. Mất hệ thống hoặc cloud region

Phương án có thể gồm:

- kích hoạt DR theo thứ tự phụ thuộc;
- chuyển lưu lượng sang vùng dự phòng;
- xác minh dữ liệu và replication lag;
- kiểm tra identity, DNS, network và key;
- kiểm tra ứng dụng và tích hợp;
- thông báo trạng thái dịch vụ;
- theo dõi backlog và đối soát.

### 13.2. Ransomware hoặc xâm nhập

Chiến lược cần phối hợp:

- incident response để cô lập và điều tra;
- bảo vệ bản backup và thông tin xác thực;
- xác định điểm phục hồi sạch;
- khôi phục trong môi trường được kiểm tra;
- xác minh tính toàn vẹn và an toàn trước khi kết nối lại;
- xử lý nghĩa vụ thông báo;
- theo dõi dấu hiệu tái xâm nhập.

Không nên khôi phục ngay từ bản sao chưa được kiểm tra vì có thể đưa mã độc hoặc dữ liệu đã bị sửa trở lại hệ thống.

### 13.3. Mất địa điểm hoặc điện

Phương án có thể gồm:

- bảo đảm an toàn con người;
- kích hoạt làm việc từ xa hoặc địa điểm thay thế;
- kiểm tra thiết bị và kết nối;
- phân công nhân sự tối thiểu;
- chuyển hoạt động theo ưu tiên;
- phối hợp nhà cung cấp điện, mạng và cơ sở.

### 13.4. Nhà cung cấp trọng yếu ngừng hoạt động

Phương án có thể gồm:

- kích hoạt escalation và liên lạc khẩn cấp;
- xác định phạm vi dịch vụ/dữ liệu bị ảnh hưởng;
- chuyển sang phương án thay thế hoặc chế độ suy giảm;
- kích hoạt quyền hỗ trợ theo hợp đồng;
- xuất dữ liệu nếu còn khả năng;
- đánh giá nghĩa vụ thông báo;
- cập nhật rủi ro tập trung và kế hoạch exit.

### 13.5. Thiếu nhân sự chủ chốt

Phương án có thể gồm:

- kích hoạt người thay thế;
- chuyển giao quyền và trách nhiệm;
- dùng tài liệu thao tác;
- ưu tiên chức năng cốt lõi;
- điều phối nhân sự từ đơn vị khác;
- bảo đảm phê duyệt và phân tách nhiệm vụ.

### 13.6. Sự kiện đồng thời hoặc kéo dài

Một sự kiện kéo dài có thể làm cạn nguồn lực, pin thiết bị, năng lực nhà cung cấp hoặc nhân sự trực. Cần xác định cách duy trì nhiều ca, bổ sung nguồn lực, phân phối vật tư và luân chuyển người. Kịch bản cần xem xét sự cố kết hợp như mất cloud cùng mất nhà mạng hoặc địa điểm dự phòng không thể tiếp cận.

## 14. Xây dựng chiến lược phục hồi theo cấp độ

Không phải mọi hoạt động đều cần cùng mức dự phòng. Có thể phân cấp dựa trên BIA.

| Tier | Mô tả minh họa | Chiến lược có thể phù hợp |
|---|---|---|
| Tier 0 / Critical | Hoạt động không thể gián đoạn lâu, tác động nghiêm trọng | Active-active/active-passive, failover tự động hoặc chuyển đổi rất nhanh, giám sát liên tục |
| Tier 1 / High | Hoạt động ưu tiên cao, có giới hạn gián đoạn ngắn | Warm/hot standby, replication và DR test thường xuyên |
| Tier 2 / Moderate | Có thể gián đoạn trong khoảng thời gian dài hơn | Backup/restore, môi trường thay thế và quy trình thủ công |
| Tier 3 / Low | Hoạt động có thể trì hoãn hoặc xử lý sau | Khôi phục theo lịch ưu tiên và dữ liệu backup phù hợp |

Tier là mô hình phân nhóm nội bộ, không phải chuẩn bắt buộc. Mỗi tổ chức cần định nghĩa ngưỡng và liên kết với mục tiêu RTO/RPO/MBCO.

### 14.1. Phục hồi theo phụ thuộc

Hoạt động ưu tiên có thể phụ thuộc vào:

- danh tính và xác thực;
- DNS và mạng;
- hệ thống khóa và secrets;
- database và message queue;
- API và nhà cung cấp;
- nhân sự và quyền phê duyệt;
- thiết bị và địa điểm.

Nếu chỉ xếp hạng ứng dụng mà không xếp hạng các dịch vụ nền tảng, kế hoạch phục hồi có thể không thực hiện được.

### 14.2. Capacity và giới hạn dự phòng

Môi trường dự phòng phải có đủ năng lực để đáp ứng MBCO hoặc mức tải mục tiêu. Nếu chỉ đủ capacity cho một phần người dùng, cần xác định quy tắc ưu tiên, giới hạn và truyền thông.

## 15. Quản trị và kích hoạt chiến lược

Chiến lược chỉ có giá trị khi người có trách nhiệm biết lúc nào và cách nào kích hoạt.

### 15.1. Trigger kích hoạt

Trigger có thể gồm:

- hoạt động vượt ngưỡng gián đoạn;
- RTO dự kiến có nguy cơ không đạt;
- địa điểm chính không an toàn hoặc không thể sử dụng;
- dữ liệu hoặc hệ thống bị xâm phạm;
- nhà cung cấp trọng yếu không thể cung cấp;
- thiếu nhân sự dưới mức tối thiểu;
- cơ quan quản lý hoặc lãnh đạo yêu cầu;
- sự kiện làm mất khả năng phục vụ khách hàng.

### 15.2. Ai có quyền kích hoạt

Chính sách cần xác định:

- người phát hiện và báo cáo;
- incident commander;
- business continuity coordinator;
- crisis management team;
- người có quyền tuyên bố gián đoạn nghiêm trọng;
- người có quyền chuyển hoạt động hoặc kích hoạt DR;
- người thay thế khi người chính không sẵn sàng.

Không nên để quyết định kích hoạt phụ thuộc vào một cá nhân duy nhất. Cần cơ chế ủy quyền và escalation.

### 15.3. Cấp độ sự cố

Có thể định nghĩa các mức:

- **Level 1:** gián đoạn cục bộ, xử lý trong nhóm;
- **Level 2:** ảnh hưởng một dịch vụ hoặc đơn vị, cần điều phối liên nhóm;
- **Level 3:** ảnh hưởng dịch vụ trọng yếu, cần kích hoạt BCP/DR;
- **Level 4:** khủng hoảng diện rộng, cần crisis management và lãnh đạo.

Đây là ví dụ. Tổ chức cần định nghĩa ngưỡng theo tác động, phạm vi, thời gian và nghĩa vụ.

### 15.4. Quy trình kích hoạt

~~~mermaid
flowchart TD
    A[Phát hiện gián đoạn] --> B[Đánh giá an toàn và tác động]
    B --> C{Có vượt ngưỡng kích hoạt?}
    C -- Không --> D[Xử lý theo quy trình sự cố thông thường]
    C -- Có --> E[Thông báo người có thẩm quyền]
    E --> F[Kích hoạt BCP / DR / Crisis]
    F --> G[Ưu tiên con người và hoạt động trọng yếu]
    G --> H[Triển khai phương án liên tục]
    H --> I[Theo dõi MBCO, RTO, RPO]
    I --> J[Khôi phục và xác minh]
    J --> K[Chuyển về hoạt động bình thường]
    K --> L[Đánh giá sau sự kiện]
~~~

## 16. BCP và DR plan phải chuyển chiến lược thành hành động

Continuity strategy mô tả lựa chọn và nguyên tắc. BCP/DR plan mô tả ai làm gì, theo thứ tự nào, với thông tin và nguồn lực nào.

### 16.1. Nội dung BCP

- phạm vi và mục tiêu;
- tiêu chí kích hoạt và cấp độ;
- vai trò, đầu mối và người thay thế;
- danh sách hoạt động ưu tiên;
- MBCO và thứ tự ưu tiên;
- phương án con người, địa điểm và quy trình;
- kênh truyền thông;
- nhà cung cấp và phụ thuộc;
- checklist hành động;
- điều kiện chuyển về hoạt động bình thường;
- biểu mẫu ghi nhận và bằng chứng.

### 16.2. Nội dung DR plan

- hệ thống và tài sản thuộc phạm vi;
- kiến trúc phục hồi;
- RTO/RPO;
- thứ tự khôi phục;
- bản backup và điểm phục hồi;
- danh tính, quyền và thông tin cấu hình;
- network, DNS, key và secrets;
- quy trình failover/failback;
- kiểm tra dữ liệu và ứng dụng;
- người phê duyệt và đầu mối hỗ trợ;
- log, bằng chứng và điều kiện kết thúc.

### 16.3. Runbook

Runbook cung cấp các bước kỹ thuật hoặc vận hành chi tiết cho một nhiệm vụ. Runbook cần có owner, phiên bản, điều kiện tiên quyết, quyền cần thiết, bước xác minh và cách xử lý lỗi. Không nên chỉ lưu trong tài khoản cá nhân hoặc nơi không thể truy cập khi hệ thống chính bị gián đoạn.

### 16.4. Bảo vệ kế hoạch

Kế hoạch liên tục có thể chứa sơ đồ hệ thống, thông tin liên hệ, vị trí backup và điểm yếu. Cần kiểm soát quyền truy cập, lưu bản ngoại tuyến hoặc bản có thể truy cập độc lập, bảo vệ tính toàn vẹn và kiểm tra khả năng truy cập trong tình huống sự cố.

## 17. Thử nghiệm và diễn tập

Một chiến lược chưa được kiểm tra chỉ là giả định. Tổ chức cần xác minh cả quy trình, con người, công nghệ, dữ liệu và phụ thuộc.

### 17.1. Các hình thức thử nghiệm

| Hình thức | Mô tả | Mục tiêu |
|---|---|---|
| Document review | Rà soát tài liệu và danh sách liên hệ | Xác minh kế hoạch còn đúng và đủ |
| Checklist test | Kiểm tra từng điều kiện, quyền và nguồn lực | Phát hiện thiếu sót cơ bản |
| Tabletop exercise | Thảo luận kịch bản và quyết định | Kiểm tra vai trò, phối hợp và escalation |
| Walkthrough | Đi qua các bước theo trình tự | Xác minh khả năng hiểu và thực hiện |
| Technical recovery test | Thực hiện restore/failover trong phạm vi kiểm soát | Kiểm tra kỹ thuật và thời gian phục hồi |
| Functional exercise | Một nhóm thực hiện nhiệm vụ thực tế | Kiểm tra quy trình và phối hợp |
| Full-scale exercise | Diễn tập rộng với nhiều nhóm và địa điểm | Kiểm tra khả năng phối hợp toàn diện |
| Supplier exercise | Tham gia hoặc đánh giá diễn tập của nhà cung cấp | Xác minh phụ thuộc bên ngoài |

### 17.2. Thiết kế diễn tập

Mỗi bài diễn tập cần:

- mục tiêu và phạm vi;
- kịch bản và giả định;
- người điều phối;
- người tham gia và người quan sát;
- điều kiện an toàn và dừng;
- tiêu chí thành công;
- dữ liệu và môi trường thử nghiệm;
- cách ghi nhận thời gian và quyết định;
- phương pháp đánh giá;
- kế hoạch khắc phục sau diễn tập.

### 17.3. Kiểm tra RTO và RPO

Đo thời gian từ lúc xác định sự kiện theo điểm bắt đầu đã thống nhất đến khi dịch vụ đáp ứng tiêu chí phục hồi. Đo RPO bằng cách xác định điểm dữ liệu cuối cùng được khôi phục và so sánh với điểm mất dữ liệu cho phép. Cần ghi cả thời gian phát hiện, phê duyệt, kích hoạt, phục hồi, xác minh và WRT.

### 17.4. Test restore độc lập

Khôi phục dữ liệu trong môi trường thử nghiệm riêng giúp xác minh backup mà không ảnh hưởng production. Cần kiểm tra ứng dụng, quyền, key, tính toàn vẹn và khả năng xử lý nghiệp vụ.

### 17.5. Diễn tập không gây rủi ro mới

Không nên thử nghiệm failover, restore hoặc quy trình thủ công trên production mà không có phê duyệt, phạm vi, cửa sổ, giám sát và phương án dừng. Kịch bản ransomware cần tránh đưa mã độc thật vào môi trường không được cô lập.

## 18. Đánh giá kết quả và cải tiến

Sau diễn tập hoặc sự kiện thật, tổ chức cần xác định điều gì hoạt động, điều gì thất bại và cần thay đổi ra sao.

### 18.1. Nội dung đánh giá

- mục tiêu RTO/RPO/MBCO có đạt không;
- trigger và quyết định kích hoạt có đúng thời điểm không;
- danh sách liên hệ và vai trò có chính xác không;
- người thay thế có đủ năng lực và quyền không;
- backup có khôi phục được không;
- phụ thuộc và nhà cung cấp có sẵn sàng không;
- truyền thông có kịp thời và chính xác không;
- quy trình thủ công có bảo vệ dữ liệu và kiểm soát giao dịch không;
- có phát sinh rủi ro mới hoặc vi phạm nghĩa vụ không;
- kế hoạch có thể được truy cập và sử dụng trong sự cố không.

### 18.2. After Action Review

Một báo cáo sau diễn tập/sự kiện nên ghi:

- mục tiêu và kịch bản;
- timeline;
- quyết định và người đưa ra;
- kết quả so với tiêu chí;
- điểm mạnh và điểm cần cải thiện;
- nguyên nhân của sai lệch;
- hành động, owner và deadline;
- bằng chứng hoàn thành;
- ngày tái kiểm tra.

### 18.3. Quản lý hành động

Hành động khắc phục cần có người chịu trách nhiệm, thời hạn và tiêu chí đóng. Hành động trọng yếu quá hạn phải được escalated. Không nên đóng phát hiện chỉ vì đã cập nhật tài liệu; cần xác minh thay đổi đã hoạt động.

## 19. Quản trị rủi ro còn lại và chi phí

Chiến lược liên tục tạo ra lựa chọn giữa mức phục hồi, chi phí và độ phức tạp. Không phải mọi hoạt động đều cần active-active hoặc RTO rất ngắn.

### 19.1. So sánh chi phí và lợi ích

Chi phí có thể gồm:

- hạ tầng dự phòng;
- bản quyền và phí dịch vụ;
- dung lượng backup/replication;
- nhân sự trực và kỹ năng;
- địa điểm và thiết bị;
- kiểm thử và diễn tập;
- hợp đồng nhà cung cấp;
- chi phí chuyển đổi và vận hành.

Lợi ích có thể gồm:

- giảm downtime và thiệt hại;
- duy trì doanh thu và dịch vụ;
- giảm tác động pháp lý và hợp đồng;
- tăng khả năng đáp ứng khách hàng;
- bảo vệ dữ liệu và uy tín;
- giảm phụ thuộc vào một điểm lỗi.

### 19.2. Chiến lược phù hợp mức rủi ro

Tổ chức nên đầu tư theo mức trọng yếu, tác động, nghĩa vụ và khả năng chịu đựng. Nếu không đủ nguồn lực đạt mục tiêu, cần escalated để thay đổi mục tiêu kinh doanh, thiết kế dịch vụ hoặc ngân sách; không tự ý ghi nhận một RTO không khả thi.

### 19.3. Residual risk

Ngay cả khi có DR site, backup và nhà cung cấp thay thế, vẫn còn rủi ro như sự kiện ảnh hưởng đồng thời, dữ liệu bị hỏng trước khi backup, lỗi quy trình, thiếu nhân sự hoặc phụ thuộc identity. Rủi ro còn lại cần được ghi nhận, giám sát và chấp nhận đúng thẩm quyền.

## 20. Vai trò và trách nhiệm trong continuity strategy

| Vai trò | Trách nhiệm |
|---|---|
| Board/Executive management | Phê duyệt chính sách, mức ưu tiên, nguồn lực và rủi ro trọng yếu |
| Business owner | Xác định hoạt động ưu tiên, MBCO và mục tiêu phục hồi |
| BCM manager/coordinator | Điều phối BIA, chiến lược, kế hoạch, diễn tập và cải tiến |
| Process owner | Duy trì quy trình và phương án thay thế |
| CISO/security | Đưa rủi ro an ninh vào continuity, phối hợp incident response và phục hồi an toàn |
| IT/DR owner | Thiết kế, vận hành và kiểm thử giải pháp phục hồi công nghệ |
| Operations/SRE | Duy trì runbook, monitoring, capacity và hỗ trợ phục hồi |
| Data owner | Xác định yêu cầu dữ liệu, RPO, retention và xác minh tính toàn vẹn |
| HR | Nhân sự thay thế, an toàn và truyền thông nhân viên |
| Facilities | Địa điểm, điện, thiết bị và an toàn cơ sở |
| Procurement/vendor manager | Quản lý năng lực liên tục và cam kết nhà cung cấp |
| Legal/compliance/privacy | Xác định nghĩa vụ, thông báo và yêu cầu lưu trữ |
| Communications | Chuẩn bị thông điệp và điều phối phát ngôn |
| Internal audit | Đánh giá độc lập tính đầy đủ và hiệu lực của BCM |

### 20.1. RACI tham khảo

| Hoạt động | Executive | BCM coordinator | Business owner | IT/DR | CISO/GRC | Supplier owner |
|---|---|---|---|---|---|---|
| Phê duyệt BCM policy | A | R | C | C | C | I |
| Thực hiện BIA | I | R | A | C | C | C |
| Xác định MBCO/RTO | I | R | A | R | C | C |
| Thiết kế continuity strategy | A | R | R | R | C | C |
| Xây BCP/DR plan | I | A | R | R | C | C |
| Diễn tập và kiểm thử | I | A/R | R | R | C | C |
| Kích hoạt khủng hoảng | A | R | R | R | C | C |
| Phê duyệt rủi ro còn lại | A theo thẩm quyền | C | R | C | C | I |
| Cải tiến sau diễn tập | I | A/R | R | R | C | C |

RACI cần điều chỉnh theo cơ cấu tổ chức và ma trận thẩm quyền.

## 21. Hồ sơ và bằng chứng

Một chương trình liên tục cần lưu bằng chứng để chứng minh chiến lược đã được phân tích, phê duyệt, triển khai và kiểm thử.

Hồ sơ có thể gồm:

- BCM policy và scope;
- danh sách hoạt động/sản phẩm/dịch vụ;
- BIA và tiêu chí tác động;
- risk assessment và scenario register;
- RTO, RPO, MTPD/MAO và MBCO;
- continuity strategy và quyết định đầu tư;
- BCP, DR plan, crisis plan và runbook;
- danh sách liên hệ và vai trò;
- hợp đồng và bằng chứng nhà cung cấp;
- kết quả backup/restore và failover test;
- kế hoạch, biên bản và báo cáo diễn tập;
- action tracker và bằng chứng khắc phục;
- quyết định kích hoạt và timeline sự kiện thật;
- báo cáo sau sự kiện và bài học.

### 21.1. Chất lượng bằng chứng

Bằng chứng cần đúng phạm vi, có ngày, nguồn, người thực hiện và kết quả. Ví dụ, báo cáo backup thành công không thay thế kết quả restore test; biên bản tabletop không chứng minh failover kỹ thuật đã hoạt động.

### 21.2. Bảo vệ kế hoạch và thông tin

Kế hoạch có thể chứa số điện thoại cá nhân, sơ đồ hạ tầng, vị trí dự phòng, cấu hình và thông tin nhạy cảm. Cần kiểm soát quyền, mã hóa, lưu bản truy cập độc lập và rà soát danh sách người nhận. Bản kế hoạch cần sẵn có khi hệ thống quản lý tài liệu chính bị gián đoạn.

## 22. Chỉ số quản trị liên tục

Chỉ số cần phản ánh cả mức sẵn sàng và kết quả phục hồi.

| Chỉ số | Ý nghĩa |
|---|---|
| BIA coverage | Tỷ lệ hoạt động trọng yếu đã có BIA còn hiệu lực |
| Strategy coverage | Tỷ lệ hoạt động ưu tiên có chiến lược được phê duyệt |
| Plan coverage | Tỷ lệ hoạt động có BCP/DR plan phù hợp |
| RTO attainment | Tỷ lệ thử nghiệm/sự kiện đạt RTO |
| RPO attainment | Tỷ lệ thử nghiệm/sự kiện đạt RPO |
| Restore success rate | Tỷ lệ kiểm thử restore thành công |
| Exercise completion | Tỷ lệ diễn tập hoàn thành theo kế hoạch |
| Action closure | Tỷ lệ hành động sau diễn tập được đóng đúng hạn |
| Contact accuracy | Tỷ lệ đầu mối liên hệ chính xác |
| Supplier continuity coverage | Tỷ lệ nhà cung cấp trọng yếu được đánh giá continuity |
| Plan freshness | Tỷ lệ kế hoạch được rà soát đúng chu kỳ |
| MBCO achievement | Mức duy trì dịch vụ tối thiểu trong thử nghiệm/sự kiện |

Không nên dùng một chỉ số đơn lẻ để kết luận tổ chức có khả năng liên tục. Ví dụ, tỷ lệ diễn tập cao không có ý nghĩa nếu kịch bản đơn giản, không kiểm tra phụ thuộc hoặc không xác minh RTO/RPO.

## 23. Ví dụ: chiến lược liên tục cho nền tảng thanh toán

Một doanh nghiệp cung cấp nền tảng thanh toán trực tuyến. Dịch vụ xử lý giao dịch khách hàng, tích hợp ngân hàng và nhà cung cấp định danh, đồng thời có yêu cầu đối soát và báo cáo.

### 23.1. BIA

Hoạt động ưu tiên:

- xác thực và tiếp nhận giao dịch;
- ghi nhận trạng thái giao dịch;
- đối soát với ngân hàng;
- hỗ trợ khách hàng về giao dịch;
- phát hiện và xử lý gian lận.

Tác động khi gián đoạn gồm giao dịch bị dừng, trạng thái không rõ, tồn đọng đối soát, khiếu nại và nghĩa vụ thông báo. Business owner xác định RTO/RPO/MBCO dựa trên dữ liệu, hợp đồng và mức độ chịu đựng.

### 23.2. Chiến lược

- **Công nghệ:** triển khai hạ tầng dự phòng ở failure domain độc lập; replication dữ liệu theo mục tiêu; backup bất biến; runbook failover.
- **Quy trình:** nếu hệ thống chính ngừng, chỉ tiếp nhận loại giao dịch được phép qua phương án thay thế; giao dịch cần đối soát sau phục hồi.
- **Nhân sự:** duy trì đội trực vận hành, security, đối soát và hỗ trợ khách hàng.
- **Nhà cung cấp:** xác nhận SLA, đầu mối escalation, năng lực vùng dự phòng và khả năng cung cấp bằng chứng.
- **Truyền thông:** thông báo trạng thái dịch vụ theo kênh dự phòng và nội dung đã phê duyệt.

### 23.3. Kiểm thử

Diễn tập giả định một vùng cloud không khả dụng. Đội kiểm tra khả năng kích hoạt, chuyển DNS/lưu lượng, xác minh dữ liệu, kiểm tra quyền, đối soát giao dịch và khôi phục kênh hỗ trợ. Kết quả được so với RTO/RPO/MBCO và ghi nhận sai lệch.

### 23.4. Điều kiện quay lại bình thường

Không chuyển lại hệ thống chính chỉ vì vùng đó hoạt động trở lại. Cần xác minh an toàn, tính nhất quán dữ liệu, backlog, khả năng xử lý và nguy cơ sự cố tái diễn. Failback phải có kế hoạch và phê duyệt tương ứng.

## 24. Ví dụ: gián đoạn dịch vụ cloud và phương án thủ công

Một hệ thống quản lý hồ sơ khách hàng sử dụng SaaS bị gián đoạn kéo dài. Nhà cung cấp chưa khôi phục được dịch vụ và khách hàng cần tiếp tục tiếp nhận yêu cầu ưu tiên.

### 24.1. Kích hoạt

Service owner xác định thời gian gián đoạn có nguy cơ vượt ngưỡng và kích hoạt BCP. Vendor manager liên hệ nhà cung cấp, xác minh phạm vi và ETA. Crisis coordinator thông báo nhóm liên quan.

### 24.2. Duy trì MBCO

Nhóm hỗ trợ sử dụng biểu mẫu dự phòng đã được phê duyệt để ghi nhận thông tin tối thiểu, phân loại yêu cầu và ưu tiên trường hợp khẩn cấp. Quy trình yêu cầu quyền truy cập giới hạn, phê duyệt kép cho thao tác nhạy cảm và lưu hồ sơ có kiểm soát.

### 24.3. Phục hồi

Khi SaaS hoạt động lại, nhóm nhập dữ liệu theo batch, kiểm tra trùng lặp, đối soát trạng thái và xác nhận không mất yêu cầu. Dữ liệu tạm được xử lý theo thời hạn lưu và quy trình xóa đã xác định.

### 24.4. Cải tiến

Sau sự kiện, tổ chức đánh giá khả năng xuất dữ liệu, điều khoản hỗ trợ, phụ thuộc nhà cung cấp và hiệu quả phương án thủ công. Nếu MBCO không đạt, cần cập nhật chiến lược và xem xét phương án thay thế.

## 25. Những sai lầm thường gặp

- **Chỉ có DR mà không có BCP:** khôi phục máy chủ nhưng nghiệp vụ, nhân sự và khách hàng chưa thể hoạt động. Cần gắn DR với quy trình kinh doanh.
- **Đặt RTO/RPO theo mong muốn:** không dựa trên BIA hoặc khả năng thực tế. Cần xác minh chi phí, kiến trúc và thử nghiệm.
- **Nhầm RTO với thời gian khởi động máy chủ:** bỏ qua xác minh, WRT và đối soát. Cần đo thời gian phục hồi dịch vụ thực tế.
- **Coi replication là backup:** dữ liệu hỏng hoặc bị mã hóa có thể được sao chép. Cần bản sao độc lập và điểm phục hồi.
- **Không kiểm thử restore:** backup có thể không đọc được hoặc thiếu key. Cần restore test có bằng chứng.
- **Hai site dùng chung failure domain:** một sự kiện ảnh hưởng cả chính và dự phòng. Cần đánh giá phụ thuộc chung.
- **Không xác định MBCO:** không biết hoạt động tối thiểu nào phải duy trì. Cần thống nhất chức năng và nhóm khách hàng ưu tiên.
- **Phương án thủ công không có kiểm soát:** tăng sai sót, gian lận và lộ dữ liệu. Cần hạn mức, phân quyền và đối soát.
- **Không kiểm tra nhà cung cấp:** BCP nội bộ phụ thuộc một SaaS hoặc cloud chưa được xác minh. Cần đánh giá continuity của bên thứ ba.
- **Danh sách liên hệ lỗi thời:** không kích hoạt được người có trách nhiệm. Cần rà soát định kỳ và thử liên lạc.
- **Kế hoạch chỉ lưu trong hệ thống chính:** không truy cập được khi hệ thống bị gián đoạn. Cần bản sao độc lập được bảo vệ.
- **Diễn tập chỉ mang tính hình thức:** không đo thời gian, dữ liệu hoặc phụ thuộc. Cần mục tiêu và tiêu chí thành công.
- **Không xử lý hành động sau diễn tập:** cùng lỗi lặp lại. Cần owner, deadline và tái kiểm tra.
- **Không tính sự kiện đồng thời:** giả định địa điểm hoặc nhà cung cấp dự phòng luôn sẵn sàng. Cần scenario stress test.
- **Không quản lý failback:** chuyển về hệ thống chính quá sớm gây mất dữ liệu hoặc tái gián đoạn. Cần tiêu chí an toàn và phê duyệt.

## 26. Checklist xây dựng continuity strategy

Phạm vi và phân tích:

- phạm vi sản phẩm, dịch vụ, pháp nhân và địa điểm đã rõ;
- hoạt động ưu tiên và owner đã xác định;
- BIA đã đánh giá tác động theo thời gian;
- kịch bản rủi ro và phụ thuộc đã được phân tích;
- MTPD/MAO, RTO, RPO và MBCO đã được thống nhất;
- yêu cầu pháp lý, hợp đồng và khách hàng đã được xem xét.

Thiết kế chiến lược:

- phương án cho con người, quy trình và địa điểm đã có;
- công nghệ, dữ liệu và backup có chiến lược phù hợp;
- nhà cung cấp và nhà thầu phụ được xem xét;
- truyền thông và crisis coordination đã xác định;
- chi phí, lợi ích và residual risk được đánh giá;
- strategy có owner và phê duyệt.

Triển khai và kiểm thử:

- BCP, DR plan và runbook được cập nhật;
- vai trò, liên hệ và quyền kích hoạt rõ;
- kế hoạch có thể truy cập khi hệ thống chính gián đoạn;
- restore/failover và phương án thủ công được kiểm tra;
- diễn tập có tiêu chí và kết quả;
- hành động khắc phục có owner và deadline.

Vận hành và cải tiến:

- kế hoạch được rà soát sau thay đổi;
- chỉ số và ngưỡng cảnh báo có owner;
- nhà cung cấp được đánh giá lại;
- ngoại lệ và rủi ro còn lại được theo dõi;
- bài học từ sự cố và diễn tập được đưa vào chiến lược.

## 27. Mẫu hồ sơ continuity strategy

~~~text
Strategy ID:
Business unit / legal entity:
Product / service / process:
Business owner:
BCM coordinator:
Scope and assumptions:
Critical activities:
Impact over time:
MTPD / MAO:
RTO:
RPO:
MBCO:
WRT:
People requirements:
Process/manual workaround:
Location requirements:
Technology and infrastructure:
Data and backup strategy:
Supplier / subprocessor dependencies:
Communication strategy:
Activation trigger:
Decision authority:
Recovery sequence:
Failover / failback:
Residual risks:
Cost and resource estimate:
Test method and schedule:
Evidence location:
Approver:
Review date:
~~~

Mẫu cần được điều chỉnh theo loại hoạt động và chính sách BCM. Mỗi mục tiêu phải có định nghĩa, điểm bắt đầu/kết thúc đo lường và owner xác nhận.

## 28. Câu hỏi kiểm tra chất lượng continuity strategy

1. Chiến lược có xuất phát từ BIA và đánh giá rủi ro không?
2. Hoạt động ưu tiên và phụ thuộc đã được xác định chưa?
3. MTPD/MAO, RTO, RPO, MBCO và WRT có được phân biệt rõ không?
4. Mục tiêu có khả thi và được kiểm tra bằng thử nghiệm không?
5. Chiến lược có bao phủ con người, quy trình, địa điểm, công nghệ, dữ liệu và nhà cung cấp không?
6. Có phương án cho sự cố an ninh mạng và phục hồi an toàn không?
7. Backup có độc lập và có thể restore không?
8. Thứ tự phục hồi có tính đến identity, network, key và các phụ thuộc nền tảng không?
9. Phương án thủ công có kiểm soát dữ liệu, quyền và đối soát không?
10. Nhà cung cấp có cam kết và bằng chứng continuity phù hợp không?
11. Trigger, người kích hoạt và cơ chế thay thế đã rõ chưa?
12. BCP, DR plan và runbook có thể truy cập khi hệ thống chính gián đoạn không?
13. Diễn tập có đo RTO/RPO/MBCO và ghi nhận sai lệch không?
14. Hành động sau diễn tập có owner, deadline và tái kiểm tra không?
15. Residual risk, chi phí và quyết định phê duyệt có được ghi nhận không?

Nếu chưa thể xác minh một mục tiêu hoặc phụ thuộc trọng yếu, cần ghi nhận khoảng trống và giao người xử lý trước khi tuyên bố chiến lược đã sẵn sàng.

## Kết luận

Continuity strategy xác định cách tổ chức duy trì hoạt động ưu tiên và khôi phục dịch vụ khi xảy ra gián đoạn. Chiến lược cần dựa trên BIA và đánh giá rủi ro, phân biệt rõ MTPD/MAO, RTO, RPO, MBCO và WRT, sau đó lựa chọn phương án phù hợp cho con người, quy trình, địa điểm, công nghệ, dữ liệu, nhà cung cấp và truyền thông. BCP, DR plan và runbook chuyển chiến lược thành hành động; diễn tập và restore test kiểm chứng khả năng thực tế. Khi vai trò, trigger, bằng chứng, residual risk và hành động cải tiến được quản trị xuyên suốt, tổ chức có thể duy trì dịch vụ có kiểm soát và phục hồi theo mức độ ưu tiên đã cam kết.
