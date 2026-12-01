# Chuyển cấp theo thời gian, mức tác động và năng lực chuyên môn

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **chuyển cấp (escalation)** là gì trong ca trực vận hành và phân biệt chuyển cấp thông báo, chuyên môn, điều phối incident và thẩm quyền quyết định.
- Xác định **ba nhóm tín hiệu kích hoạt chuyển cấp**: mốc thời gian, mức tác động thực tế/tiềm tàng và giới hạn năng lực của responder.
- Thiết kế một chính sách có **điều kiện, người nhận, hành động, thời hạn xác nhận, đường dự phòng và bằng chứng** rõ ràng.
- Quyết định khi nào phải gọi backup, chuyên gia (SME), đội phụ thuộc, Incident Commander (IC), đầu mối bảo mật hoặc cấp quản lý thích hợp.
- Chuyển giao an toàn giữa các người tham gia, tránh mất chủ sở hữu incident, xử lý trùng lặp hoặc kéo dài ảnh hưởng vì chờ quá một ngưỡng máy móc.
- Đánh giá hiệu quả chuyển cấp bằng diễn tập, mốc thời gian và postmortem không đổ lỗi.

Bài học thuộc chương **Trực vận hành** của module **DEVOPS_INCIDENT_MANAGEMENT**. Mục tiêu module là xây dựng năng lực quản lý sự cố dịch vụ từ **phát hiện, phân cấp ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục** đến **truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó**. Chuyển cấp là cách đưa **đúng năng lực và đúng thẩm quyền vào đúng thời điểm** để rút ngắn ảnh hưởng của sự cố.

> **Nguyên tắc:** Chuyển cấp không phải kết luận người trực làm kém. Đây là một phần được thiết kế trước của hệ thống ứng phó. Khi sự cố có tác động lớn hoặc vượt quá khả năng hiện tại, **gọi hỗ trợ sớm là hành vi đúng quy trình**.

## 1. Hiểu đúng khái niệm chuyển cấp

Trong vận hành sự cố, **escalation** là việc kích hoạt cấp phản hồi, nguồn lực, chuyên môn hoặc quyền quyết định tiếp theo khi một điều kiện được định nghĩa xảy ra. Đích đến không nhất thiết là người có chức danh cao hơn. Có thể là:

- **Backup đang trực** khi primary không nhận cảnh báo.
- **Chuyên gia cơ sở dữ liệu hoặc mạng** khi vấn đề cần kiến thức/đặc quyền đặc thù.
- **Incident Commander** khi sự cố cần điều phối nhiều nhóm và truyền thông tập trung.
- **Đầu mối bảo mật** khi có dấu hiệu xâm nhập, lộ bí mật hoặc rủi ro dữ liệu.
- **Người có thẩm quyền phê duyệt** khi phương án giảm thiểu mang rủi ro lớn hoặc vượt quyền của responder.
- **Tuyến dự phòng khẩn cấp** khi hệ thống paging hoặc cả primary/backup đều không khả dụng.

### 1.1. Các kiểu chuyển cấp

| Kiểu | Điều kích hoạt | Người/nhóm tiếp nhận | Kết quả cần có |
| --- | --- | --- | --- |
| **Notification escalation** | Không có ACK hợp lệ trước hạn, kênh gửi lỗi | Backup, tuyến trực cuối, kênh liên lạc thay thế | Có người tiếp nhận cảnh báo và bắt đầu triage |
| **Functional/technical escalation** | Cần chuyên môn, quyền, công cụ hay quyền sở hữu thành phần khác | SME, đội phụ thuộc, người được cấp quyền | Đầu việc kỹ thuật có chủ sở hữu và cách phối hợp |
| **Impact/severity escalation** | Tác động lớn hơn dự kiến, lan rộng, có nguy cơ dữ liệu/an ninh | IC, responder bổ sung, đội chuyên trách | Điều phối incident theo mức tác động mới |
| **Authority/management escalation** | Cần phê duyệt rủi ro, nguồn lực, quyết định nghiệp vụ hoặc phối hợp bên ngoài | Người có thẩm quyền đã định nghĩa | Có quyết định hợp lệ và người thực thi rõ |
| **Communication escalation** | Cần thông tin tới khách hàng, đối tác hoặc nhiều stakeholder theo chính sách | Incident communications, support, lãnh đạo liên quan | Truyền thông đúng vai trò, đúng mức chắc chắn |

**Tuyên bố tăng mức severity** không đồng nghĩa mọi tuyến escalation phải chạy lần lượt. Với Sev1 diện rộng, hệ thống hoặc responder có thể **kích hoạt IC, backup và SME đồng thời**, ngay cả khi primary đã ACK rất nhanh.

### 1.2. Chuyển cấp khác chuyển giao toàn bộ sự cố

- **Chuyển cấp để thêm nguồn lực:** người đang sở hữu phần việc tiếp tục chịu trách nhiệm, một người/đội khác nhận nhiệm vụ hỗ trợ.
- **Chuyển giao trách nhiệm (handoff):** người nhận mới xác nhận nhận nhiệm vụ/phạm vi rõ ràng; người giao chỉ rời sau khi trách nhiệm đã được ghi nhận.
- **Điều phối chung:** IC giữ bức tranh incident và phân công, trong khi nhiều responder sở hữu các đầu việc kỹ thuật.
- **Tăng mức nghiêm trọng:** thay đổi phân loại dựa trên dữ kiện mới; kéo theo yêu cầu ứng phó và truyền thông theo chính sách.

Không dùng cụm “đã chuyển cho đội database” để thay cho câu trả lời: **đội đó đã nhận gì, ai đang giữ trách nhiệm tác động khách hàng và ai xác minh khôi phục?**

## 2. Ba trục quyết định: thời gian, tác động, năng lực

Một chính sách tốt xét **ba trục song song**. Nếu một trục đã đạt ngưỡng khẩn cấp, không chờ hai trục còn lại.

~~~mermaid
flowchart TD
    A["Cảnh báo hoặc incident đang được xử lý"] --> B{"Tác động vượt ngưỡng hoặc đang tăng?"}
    A --> C{"Quá thời hạn ACK, cập nhật hay tiến triển?"}
    A --> D{"Thiếu chuyên môn, quyền hoặc nguồn lực?"}
    B -- "Có" --> E["Tăng severity / huy động IC và người cần thiết"]
    C -- "Có" --> F["Gọi backup, tuyến kế tiếp hoặc kiểm tra tiến độ"]
    D -- "Có" --> G["Gọi SME, đội phụ thuộc, người có thẩm quyền"]
    B -- "Chưa" --> H["Tiếp tục triage và theo dõi"]
    C -- "Chưa" --> H
    D -- "Chưa" --> H
    E --> I["Phân vai và ghi nhận điều phối chung"]
    F --> I
    G --> I
    I --> J["Giảm thiểu, cập nhật, xác minh khôi phục"]
    H --> J
~~~

Sơ đồ chỉ mô tả quyết định ở mức khái niệm. Trên thực tế, **nhiều nhánh có thể đúng cùng lúc**. Ví dụ sự cố thanh toán Sev1 kéo dài và phụ thuộc database lỗi: vừa cần IC, vừa cần SME, vừa cần báo cáo tiến độ cho stakeholder.

### 2.1. Trục thời gian: có đang mất thời gian nguy hiểm không?

Thời gian có ít nhất bốn ý nghĩa khác nhau:

| Đồng hồ | Bắt đầu khi nào | Tín hiệu để chuyển cấp |
| --- | --- | --- |
| **Không ACK** | Từ mốc page đầu tiên do policy định nghĩa | Chưa có người nhận trách nhiệm trước hạn |
| **Không bắt đầu xử lý** | Từ khi có ACK hoặc mốc giao việc | Người đã ACK không thể xác nhận đang triage/không còn liên lạc |
| **Không có tiến triển hữu ích** | Từ mốc đánh giá/triage đã thống nhất | Ảnh hưởng vẫn đáng kể nhưng chưa có phương án giảm thiểu khả thi, hoặc giả thuyết hiện tại bế tắc |
| **Quá nhịp cập nhật** | Từ mốc thông tin cuối theo lịch incident | Không có bản cập nhật/đầu mối sở hữu thông tin đúng hạn |

**Không đặt lại timer no-ACK mỗi khi hệ thống gửi lại notification.** Retry phải giữ mốc gốc để không kéo dài vô hạn. Đồng thời cần đo **độ trễ từ khi phát hiện đến page**; nếu router chậm, một chỉ số ACK đẹp tính từ lúc gửi page có thể che nguyên nhân thực.

Một hạn “không có tiến triển” không có nghĩa người trực buộc phải sửa xong trước một số phút cố định. Nó là **mốc đánh giá và huy động thêm năng lực**. Khi có bằng chứng cần chờ (ví dụ quá trình failover mất thời gian), IC quyết định theo dõi có điều kiện, người phụ trách và thời điểm xem lại.

### 2.2. Trục tác động: mức độ ảnh hưởng đến người dùng và nghiệp vụ

Mức severity phải căn cứ **tác động hiện tại hoặc nguy cơ đáng tin cậy**, không chỉ trạng thái CPU hay một cảnh báo hạ tầng.

| Mức minh họa | Tình huống tác động | Chuyển cấp gợi ý |
| --- | --- | --- |
| **Sev1 – Nghiêm trọng** | Mất/suy giảm nặng chức năng thiết yếu diện rộng; giao dịch quan trọng không thực hiện được; nguy cơ mất dữ liệu/an ninh đáng kể | Kích hoạt quy trình incident ngay, IC, responder đủ kỹ năng, truyền thông theo chính sách; không chờ timer no-ACK |
| **Sev2 – Lớn** | Suy giảm đáng kể, có thể có phương án tạm thời nhưng cần phản ứng kịp thời | Primary cùng các đội liên quan; huy động IC/backup nếu phạm vi, độ phức tạp hoặc chính sách yêu cầu |
| **Sev3 – Hạn chế** | Ảnh hưởng nhỏ, có workaround, không cần đánh thức ngoài giờ theo phạm vi cam kết | Ticket hoặc xử lý trong giờ hỗ trợ, theo dõi dấu hiệu tăng tác động |

Các nhãn Sev1/2/3 **chỉ minh họa**; mỗi tổ chức có tiêu chí chính thức khác nhau. Không tự động ánh xạ P1 thành Sev1 nếu “P” tại tổ chức đó là mức ưu tiên ticket.

**Tăng tác động cần đánh giá lại ngay**, kể cả khi người trực vừa ACK hay chưa quá mốc kiểm tra tiến độ. Dấu hiệu đặc biệt gồm lỗi lan sang nhiều region/dịch vụ, tăng số người dùng bị ảnh hưởng, sai lệch dữ liệu, tác động bảo mật hoặc phương án dự phòng bắt đầu thất bại. Khi tác động giảm, **hạ severity** cần dựa trên bằng chứng và thẩm quyền; không hạ chỉ vì đã có nhiều người tham gia xử lý.

### 2.3. Trục năng lực: ai thực sự có thể làm bước tiếp theo?

Người trực có thể biết rất rõ triệu chứng nhưng vẫn thiếu năng lực để giảm thiểu. Cần chuyển cấp khi:

- **Thiếu kiến thức miền:** lỗi xảy ra ở database, message broker, network, IAM, cloud provider hoặc hệ thống đối tác.
- **Thiếu quyền hợp lệ:** thao tác production yêu cầu quyền tạm thời, phê duyệt hoặc người có trách nhiệm độc lập.
- **Thiếu điều kiện an toàn:** runbook không áp dụng với phiên bản hiện tại, không biết cách rollback, dữ liệu có nguy cơ bị hỏng.
- **Thiếu khả năng thực thi:** cùng lúc nhiều incident, người trực kiệt sức, mất kết nối, môi trường làm việc không đáp ứng.
- **Vượt ranh giới sở hữu:** dịch vụ phụ thuộc thuộc đội khác; phải có đầu mối nhận phần việc chuyên môn.
- **Cần quyết định nghiệp vụ:** dừng một hành trình thanh toán, chuyển lưu lượng làm tăng chi phí, chấp nhận chế độ suy giảm có kiểm soát.

**Giới hạn quyền truy cập là ranh giới cần tôn trọng.** Không mượn tài khoản hay bỏ qua phê duyệt vì đang có incident. Hãy huy động người có quyền, chuẩn bị bằng chứng, mô tả tác động và phương án giảm thiểu/rollback.

## 3. Thiết kế chính sách có thể thực thi

Chỉ dẫn “nếu nghiêm trọng thì báo cấp trên” quá mơ hồ. Mỗi quy tắc nên quy định ít nhất:

1. **Điều kiện kích hoạt:** đo được bằng sự kiện, thời gian, tác động hoặc thiếu năng lực.
2. **Nguồn dữ kiện:** alert, SLI/SLO, tác động khách hàng, timeline, trạng thái responder.
3. **Đối tượng được gọi:** lịch backup, IC, SME, đội phụ thuộc, bảo mật hay người phê duyệt.
4. **Kênh và hình thức:** page, call, bridge, ticket, thông báo stakeholder; theo mức khẩn cấp.
5. **Thời hạn xác nhận:** lúc nào được xem là người được gọi đã nhận nhiệm vụ.
6. **Hành động mong đợi:** triage, điều phối, phê duyệt, giảm thiểu, xác minh hoặc truyền thông.
7. **Nếu tuyến mới không đáp ứng:** fallback hoặc tuyến tiếp theo, không để sự cố rơi vào khoảng trống.
8. **Trách nhiệm sau chuyển cấp:** ai vẫn sở hữu incident, ai sở hữu đầu việc cụ thể, ai đưa bản cập nhật tiếp.
9. **Dấu vết:** alert/incident ID, severity, rule áp dụng, thời gian, người gọi/nhận, quyết định và kết quả.

### 3.1. Ví dụ ma trận quyết định

Giả sử nhóm Core Payment chịu trách nhiệm Payment API production, nhóm Data Platform sở hữu database dùng chung, nhóm Security sở hữu tuyến ứng cứu an ninh.

| Tình huống | Trục kích hoạt | Hành động | Trách nhiệm duy trì |
| --- | --- | --- | --- |
| Sev2 được page, primary chưa ACK trước hạn | **Thời gian** | Hệ thống page backup; nếu tiếp tục không ACK gọi tuyến cuối | Người ACK đầu tiên xác nhận làm responder |
| Primary ACK, nhưng database bị nghẽn kết nối | **Năng lực/ownership** | Gọi Data Platform để điều tra thành phần; cung cấp log/SLI | Core Payment theo dõi tác động thanh toán |
| Thanh toán lỗi diện rộng, đạt Sev1 ngay | **Tác động** | Kích hoạt IC, đội phản ứng và truyền thông theo chính sách | IC điều phối, responder giảm thiểu |
| Sev2 tăng từ một region sang ba region | **Tác động tăng** | Đánh giá lại severity, mở rộng nguồn lực | IC/owner ghi quyết định phân cấp |
| Người trực không thể chạy rollback vì thiếu quyền | **Năng lực và thẩm quyền** | Gọi người có quyền/phê duyệt, không vượt quyền | Responder giữ thông tin và giám sát tác động |
| Incident chưa có phương án giảm thiểu sau mốc xem lại | **Thời gian và năng lực** | Tổ chức lại giả thuyết, gọi SME khác, đổi chiến thuật | IC ghi quyết định và mốc đánh giá tiếp |
| Incident vẫn diễn ra khi người trực hết ca | **Thời gian/khả dụng** | Chuyển giao có xác nhận, duy trì người xử lý | IC giữ continuity, ca mới nhận phần việc |
| Có dấu hiệu lộ khóa/token | **Rủi ro an ninh** | Gọi Security ngay, bảo vệ chứng cứ, phối hợp service owner | Phân vai theo chính sách bảo mật |

**Các trục là tín hiệu bổ sung cho nhau.** Một incident có thể đồng thời kích hoạt chuyển cấp theo impact và năng lực, do đó cần thiết kế quy tắc phối hợp để không page trùng lặp hoặc tạo các cuộc điều phối độc lập.

### 3.2. Ưu tiên hành động khi nhiều quy tắc cùng khớp

Thứ tự ưu tiên gợi ý:

1. **Bảo vệ an toàn, dữ liệu và tác động khách hàng cấp bách:** kích hoạt incident và nguồn lực cần thiết ngay.
2. **Bảo đảm có người chịu trách nhiệm:** nếu chưa ACK, tự động leo thang; nếu ACK rồi mất liên lạc, tái phân công.
3. **Bổ sung năng lực/thẩm quyền:** gọi SME, đội phụ thuộc và người duyệt thay đổi rủi ro cao.
4. **Điều phối và truyền thông:** IC giữ tiến độ, kênh thông tin và stakeholder theo chính sách.
5. **Đánh giá lại kế hoạch:** tại các mốc kiểm tra tiến triển hoặc sau thay đổi phạm vi/tác động.

Thứ tự không có nghĩa phải thực hiện tuần tự. Trong Sev1, **một số hành động được kích hoạt song song**. IC hoặc quy trình incident cần hợp nhất các nhánh thành một kế hoạch chung, tránh “ba nhánh escalation sinh ba nhóm cùng sửa production”.

## 4. Chuyển cấp theo thời gian: từ ACK đến tiến độ

### 4.1. Quy tắc cho cảnh báo chưa có người nhận

Ví dụ sau dùng **mốc giả định** cho alert nghiêm trọng thuộc phạm vi 24×7; phải thay bằng chính sách thực tế.

| Mốc từ page đầu tiên | Trạng thái | Hành động |
| --- | --- | --- |
| **T+0** | Page primary hiện tại | Bắt đầu timer có ghi vết |
| **T+5 phút** | Chưa có ACK hợp lệ | Tự động page backup, ghi lý do chuyển cấp |
| **T+10 phút** | Vẫn không có ACK | Page tuyến cuối/incident intake theo kênh thay thế |
| **Sau T+10 nếu vẫn không có responder** | Tình trạng critical unowned | Tiếp tục kích hoạt fallback có người nhận và báo lỗi năng lực ứng phó; không đánh dấu đã xử lý |
| **Bất cứ lúc nào có ACK** | Người đủ điều kiện nhận trách nhiệm | Triage; dừng nhánh no-ACK theo policy, nhưng vẫn cần chuyển cấp theo tác động/năng lực nếu có |

Điểm khởi động timer phải nhất quán: từ **alert fired**, **first page attempt** hay mốc khác đã được tổ chức quy định. Để phân tích toàn chuỗi, nên ghi cả thời điểm phát hiện, định tuyến, page và ACK. Retry thông báo không được âm thầm tạo đồng hồ mới.

### 4.2. Quy tắc khi đã ACK nhưng chưa tiến triển

Sau ACK, chỉ theo dõi “no-ACK timer” không đủ. Cần các **mốc đánh giá hoạt động** tùy severity:

- Đã có xác minh tác động và người điều phối chưa?
- Runbook có bước giảm thiểu khả thi không?
- Có cần người khác để song song điều tra hoặc quyết định?
- Giả thuyết hiện tại có bị dữ liệu bác bỏ, nhưng vẫn bị bám theo?
- Trạng thái và mốc cập nhật tiếp theo có được thông báo không?
- Có điều kiện dừng, rollback hoặc thay chiến thuật chưa?

**Ví dụ tình huống:** sau khi mở Sev1, IC quy định cứ mỗi 10 phút nhìn lại tiến độ; khi qua hai lần đánh giá chưa có phương án giảm thiểu, IC yêu cầu thêm SME và rà soát giải pháp khác. Đây là **cơ chế quản trị ứng phó**, không phải cam kết mọi sự cố phải khôi phục trong 20 phút. Nếu có dấu hiệu mất dữ liệu ở phút thứ 2, không chờ đến phút thứ 10 mới gọi hỗ trợ.

### 4.3. Quy tắc quá nhịp cập nhật

Trong sự cố nghiêm trọng, trạng thái truyền thông thường theo chu kỳ đã thỏa thuận, ví dụ mỗi 15–30 phút tùy tổ chức. Nếu không có cập nhật, **người phụ trách truyền thông/IC** cần kiểm tra dữ liệu và công bố trạng thái đã biết/chưa biết; responder kỹ thuật không nhất thiết phải ngừng giảm thiểu để viết nhiều bản tin.

Không suy đoán nguyên nhân hoặc hứa thời gian khôi phục để “đủ cập nhật”. Một cập nhật tốt gồm **tác động, điều đã xác minh, việc đang làm, rủi ro/chưa rõ, thời điểm cập nhật tiếp và người phụ trách**.

## 5. Chuyển cấp theo mức tác động: khi severity thay đổi

### 5.1. Tác động khách hàng là tín hiệu ưu tiên

Cần nhìn các chỉ số đầu-cuối:

- Tỷ lệ yêu cầu/giao dịch thành công, độ trễ, khả năng đăng nhập/thanh toán/tra cứu.
- Số khách hàng/tenant/region bị ảnh hưởng, thời điểm bắt đầu và xu hướng.
- Rủi ro mất dữ liệu, sai lệch số liệu, giao dịch trùng, rò rỉ thông tin.
- Mức độ tồn tại của workaround/failover, giới hạn tải và khả năng lan rộng.
- Cam kết SLO, khung nghiệp vụ cao điểm và nghĩa vụ truyền thông theo quy trình.

Chỉ số hạ tầng như CPU cao, nhiều pod restart hoặc queue dài là **dữ kiện chẩn đoán**, không phải bằng chứng đủ để xếp severity. Một lỗi giao dịch nặng có thể xảy ra khi CPU bình thường.

### 5.2. Đánh giá tăng severity

Ví dụ Payment API ban đầu có lỗi ở một nhóm khách hàng, được đánh giá Sev2. Sau 6 phút, tỷ lệ thất bại tăng 45% trên toàn bộ region và cơ chế dự phòng không xử lý được.

Hành động cần làm **ngay tại thời điểm dữ liệu mới được xác minh**:

1. Cập nhật mức ảnh hưởng và severity theo chính sách (ví dụ Sev2 → Sev1).
2. Kích hoạt Incident Command hoặc điều chỉnh mức chỉ huy nếu chưa có.
3. Gọi backup và SME cần thiết; kiểm tra khả năng xử lý song song.
4. Đặt mục tiêu giảm thiểu an toàn, xác định bước rollback/chặn tác động lan rộng.
5. Cập nhật thông tin cho stakeholder đúng kênh và độ chắc chắn.
6. Ghi **mốc thay đổi severity và bằng chứng**, không xóa mất phân loại trước đó.

Không chờ timer no-ACK nếu primary đã có mặt. Cũng không chờ “thử hết runbook” khi rủi ro dữ liệu hoặc ảnh hưởng diện rộng đòi hỏi bổ sung nguồn lực ngay.

### 5.3. Giảm severity và kết thúc chuyển cấp

Severity chỉ giảm khi có bằng chứng tác động đã giảm, không đơn giản vì “đã tìm ra nguyên nhân” hoặc “đã rollback”. Cần xác minh:

- SLI và hành trình người dùng quan trọng trở lại điều kiện chấp nhận.
- Các region/nhóm khách hàng bị ảnh hưởng đã phục hồi.
- Giao dịch đang xử lý, hàng đợi tồn, retry và dữ liệu có hướng xử lý rõ.
- Chưa còn dấu hiệu lan rộng, yếu tố an ninh hoặc nguy cơ tái phát tức thời chưa được kiểm soát.
- IC hoặc người có thẩm quyền xác nhận mốc khôi phục và trách nhiệm theo dõi.

Giảm severity **không xóa nghĩa vụ hậu sự cố**: timeline, quyết định, truyền thông và postmortem vẫn cần hoàn thành khi incident thuộc phạm vi yêu cầu.

## 6. Chuyển cấp theo chuyên môn và thẩm quyền

### 6.1. Huy động SME hiệu quả

Chuyển cấp kỹ thuật có ích khi lời đề nghị trả lời được **đang bị ảnh hưởng gì, đã kiểm tra gì và cần người nhận làm gì**. Mẫu ngắn:

> **Nhờ Data Platform hỗ trợ incident Payment API, Sev1 tạm thời, từ 14:12 ICT.** Giao dịch thành công giảm còn 63% tại region A. Trace cho thấy timeout truy vấn tới cluster dữ liệu dùng chung tăng nhanh; chưa khẳng định nguyên nhân. Core Payment đã kiểm tra deployment gần đây và không thấy bản phát hành mới. Nhờ một responder Data Platform xác nhận nhận đầu việc kiểm tra connection pool/saturation và cập nhật kết quả trong kênh incident. IC đang điều phối.

Mẫu nêu **bằng chứng và yêu cầu hành động**, tránh mệnh lệnh mơ hồ như “DB hỏng, sửa ngay”. Chuyên gia được gọi cần **xác nhận nhận đầu việc**, không chỉ được tag trong chat.

### 6.2. Ma trận năng lực và tuyến gọi

| Loại giới hạn | Hành động của primary | Tuyến chuyên môn hoặc quyền hạn |
| --- | --- | --- |
| Database/query/replication | Thu thập lỗi, trace, thay đổi gần đây; không sửa dữ liệu tùy tiện | Data Platform/DBA đang trực |
| Network/DNS/load balancer | Ghi region, đường mạng, timeout, phạm vi khách hàng | Network/SRE phụ trách |
| CI/CD và rollout | Xem phiên bản và thay đổi vừa áp dụng; đánh giá rollback theo runbook | Người phụ trách deployment có quyền |
| IAM/permission | Xác minh lỗi truy cập; dừng bước cần quyền ngoài phạm vi | IAM/Security hoặc quy trình cấp quyền tạm thời |
| Bảo mật và nghi lộ bí mật | Hạn chế phát tán thông tin, lưu bằng chứng theo quy trình | Security incident response |
| Dữ liệu/giao dịch có nguy cơ sai | Đánh giá phạm vi, ngừng thao tác phá hủy, yêu cầu kiểm tra tính nhất quán | Data owner, nghiệp vụ và người có thẩm quyền |
| Nhà cung cấp bên ngoài | Thu thập thời điểm, lỗi, request ID đã ẩn dữ liệu nhạy cảm | Vendor escalation contact qua hợp đồng |
| Quá tải nhân lực/incident đồng thời | Báo rõ khối lượng và ưu tiên tác động | Backup, IC, quản lý điều phối nguồn lực |

Tuyến chuyên môn không nhất thiết thay toàn bộ trách nhiệm ứng phó. Ví dụ **Data Platform điều tra kết nối**, còn **Core Payment xác minh thanh toán và khách hàng**. Nếu nhiều dịch vụ bị ảnh hưởng, IC phải chỉ định rõ ai chịu trách nhiệm thành phần chung và ai xác minh từng hành trình nghiệp vụ.

### 6.3. Phân biệt thiếu kỹ năng với thiếu quyền

**Thiếu kỹ năng** → gọi người hiểu miền kỹ thuật, yêu cầu hướng dẫn hoặc nhận phần việc. **Thiếu quyền** → gọi người được cấp quyền đúng chính sách hoặc kích hoạt thủ tục phê duyệt. Hai trường hợp có thể cùng tồn tại nhưng không được dùng tài khoản chung, chia sẻ token hoặc tự mở rộng đặc quyền để tiết kiệm thời gian.

Đối với thay đổi rủi ro cao (xóa dữ liệu, can thiệp giao dịch, sửa schema, vô hiệu bảo vệ an ninh), cần quyết định của người được ủy quyền, có ranh giới tác động, điều kiện dừng và phương án rollback. Nếu không an toàn, responder có trách nhiệm **dừng và báo rủi ro**, kể cả khi đang chịu áp lực giảm MTTR.

## 7. Incident Command và phân vai khi chuyển cấp

Khi incident phức tạp, việc liên hệ nhiều người mà thiếu một đầu mối dễ gây xung đột: hai đội cùng rollback, mỗi nhóm truyền thông một trạng thái, hoặc không ai theo dõi tác động khách hàng.

### 7.1. Vai trò tối thiểu

| Vai trò | Trách nhiệm | Câu hỏi cần làm rõ |
| --- | --- | --- |
| **Incident Commander (IC)** | Điều phối mục tiêu ứng phó, ưu tiên, phân vai, mốc cập nhật và quyết định leo thang | Ai giữ bức tranh chung và công bố thay đổi phân công? |
| **Technical responder/lead** | Điều tra, đề xuất và thực hiện giảm thiểu theo quyền | Ai phụ trách từng hành động? |
| **SME/đội phụ thuộc** | Xử lý phần việc chuyên sâu | Đã nhận nhiệm vụ cụ thể nào? |
| **Communications lead** | Thông báo theo thông tin đã xác minh và quy trình | Ai cập nhật stakeholder/khách hàng, khi nào? |
| **Scribe/timeline owner** | Ghi quyết định, hành động, trạng thái và mốc quan trọng | Ai giữ nhật ký dễ tra cứu? |

Trong sự cố nhỏ, một người có thể kiêm vai trò, nhưng cần **công bố rõ**. Với Sev1 nhiều đội, ưu tiên tách IC khỏi người trực tiếp khắc phục để hai luồng không cản trở nhau.

### 7.2. Kênh liên lạc và một nguồn sự thật

- Mọi người tham gia biết **incident ID, bridge/chat chính, severity, IC và người sở hữu từng đầu việc**.
- Bản cập nhật trung tâm phân biệt **sự thật đã xác minh, giả thuyết, hành động, người phụ trách và giờ cập nhật kế tiếp**.
- Nếu có nhiều cuộc gọi song song, kết quả cần được cập nhật về kênh điều phối chính.
- Không cho phép đội hỗ trợ thực hiện thay đổi production xung đột mà chưa đồng bộ với technical lead/IC.
- Khi yêu cầu cấp quản lý hoặc vendor, xác định **quyết định mong đợi**: phê duyệt, thêm người, đổi chính sách tạm thời hay tương tác hợp đồng.

Sự minh bạch trong chuyển cấp giảm thời gian chuyển ngữ cảnh và giúp viết postmortem **không đổ lỗi**, có dữ liệu để cải tiến chính sách.

## 8. Cấu hình ví dụ cho ba loại điều kiện

Đoạn dưới đây là **YAML giả lập** minh họa ý tưởng, **không phải cấu hình chạy trực tiếp** của một công cụ paging/incident cụ thể. Tên lịch, nhóm và ngưỡng chỉ là dữ liệu bài tập.

~~~yaml
# PSEUDO-CONFIG: cần chuyển sang schema của công cụ thật khi triển khai.
service: payment-api-production
time_zone: Asia/Ho_Chi_Minh

ownership:
  service_team: core-payment
  primary_schedule: core-payment-primary
  backup_schedule: core-payment-backup
  incident_commander_pool: incident-command
  specialist_routes:
    database: data-platform-oncall
    security: security-incident-response
    network: network-oncall

escalation:
  no_ack:
    timer_origin: first_page_attempt
    at_0m: page_primary
    after_5m: page_backup
    after_10m: page_incident_intake
    retry_resets_timer: false
    require_human_ack: true

  impact:
    on_sev1_declaration:
      activate_incident_command: true
      notify_service_responder: true
      consider_parallel_backup: true
      start_communications_workflow: true
    on_severity_increase:
      reevaluate_responders_and_update_stakeholders: true

  capability:
    on_missing_privilege:
      request_authorized_operator_or_approval: true
    on_dependency_indicators:
      request_sme_with_evidence: true
    on_responder_unavailable:
      confirm_handoff_to_backup: true
    on_unresolved_high_impact_at_review:
      incident_commander_requests_additional_options: true

  fallback:
    paging_unavailable: independent_emergency_call_tree
    no_valid_schedule: incident-intake-oncall

audit:
  record_alert_incident_ids: true
  record_trigger_and_timestamp: true
  record_recipient_ack_and_assignment: true
  record_decision_and_next_review: true
~~~

**Điểm quan trọng:** chuyển cấp theo **thời gian** có thể tự động hóa bằng timer; chuyển cấp theo **tác động** có thể dựa severity được khai báo/xác minh; chuyển cấp theo **năng lực** thường cần người trực quyết định và gọi đúng chuyên gia. Tự động hóa không thể thay thế phán đoán rủi ro và quá trình phối hợp.

### 8.1. Logic quyết định minh họa

~~~text
when alert is page-worthy:
    resolve current primary and backup from approved schedule
    page primary
    start no-ACK timer once

on no valid ACK at deadline:
    page backup, then last-resort according to policy
    keep alert unowned until a qualified responder confirms

on severity confirmed as critical or increased:
    activate required incident-command and communication paths
    summon additional responders based on impact
    do not wait for no-ACK deadline

on responder reporting skill, access or capacity gap:
    call authorized SME/owner/approver
    record the requested task and acknowledgment
    preserve incident and customer-impact ownership

at agreed progress-review checkpoint:
    examine remaining impact and confidence in mitigation
    if stalled or risk increasing:
        broaden expertise, revise plan, record decision

on handoff:
    require receiving owner confirmation
    document state, risks, next steps and update time
~~~

Nếu timer no-ACK trùng với một ACK đến muộn, cần lưu cả lịch sử chuyển cấp và trạng thái người nhận thực tế. Hệ thống có thể đã gửi page backup trước khi ACK tới server; **không xóa dấu vết** và không cho phép mất ownership vì sự kiện gần đồng thời.

## 9. Phối hợp khi có nhiều trục kích hoạt cùng lúc

### 9.1. Sev1 và primary chưa ACK

Khi tác động Sev1 đã được xác minh trong lúc primary chưa ACK, có thể cần:

- Tiếp tục **notification escalation** để tìm responder.
- Kích hoạt **Incident Command/incident intake** theo policy mà không đợi chuỗi timer kết thúc.
- Huy động đúng **đội phụ thuộc** theo bằng chứng.
- Đảm bảo một người nhận trách nhiệm điều phối ngay khi có người đáp ứng.

Không đánh dấu “đã có người xử lý” chỉ vì IC được page; cần ACK hoặc xác nhận từ người đủ năng lực thực sự.

### 9.2. Primary ACK, lỗi lan rộng và thiếu quyền

Đây là trường hợp đồng thời **impact escalation + functional escalation**. Responder:

1. Công bố tác động tăng và đề xuất tăng severity.
2. Gọi IC để điều phối và phụ trách truyền thông.
3. Gọi người/đội có quyền hoặc chuyên môn cần thiết.
4. Thu thập bằng chứng và xác nhận điều kiện an toàn trước khi giảm thiểu.
5. Giữ ownership rõ cho từng nhiệm vụ; không chờ ngưỡng no-ACK vì đã ACK.

### 9.3. Hai incident đồng thời

Khi primary nhận một Sev1 đang xử lý và một Sev2 mới xuất hiện, người trực/IC cần:

- Đánh giá ảnh hưởng từng incident độc lập, không mặc định sự cố mới ít ưu tiên.
- Điều phối backup hoặc responder khác nhận luồng thứ hai có xác nhận.
- Xác định liệu chúng có chung nguyên nhân hay chỉ tình cờ đồng thời; không gộp quá sớm.
- Duy trì kênh và ID incident riêng hoặc một cấu trúc điều phối rõ theo quyết định IC.
- Theo dõi năng lực nhân sự, mệt mỏi và thời gian nghỉ phục hồi.

Không nên dùng cùng một người làm primary của nhiều dịch vụ critical đồng thời mà không có kế hoạch tải và backup phù hợp.

## 10. Chuyển giao có xác nhận và nhật ký quyết định

### 10.1. Handoff đủ thông tin

Dù chuyển từ primary sang backup hay sang đội chuyên môn, cần ghi:

| Trường | Nội dung bắt buộc |
| --- | --- |
| **Incident/alert ID** | Định danh, mức severity, dịch vụ, môi trường |
| **Tác động đã xác minh** | Khách hàng, tỷ lệ lỗi, region, SLI, rủi ro dữ liệu |
| **Điều chưa biết** | Giả thuyết, dữ liệu chưa kiểm tra, nguy cơ còn mở |
| **Đã làm gì** | Lệnh/chẩn đoán, thay đổi production, kết quả, rollback đang sẵn |
| **Nhiệm vụ được chuyển** | Điều tra thành phần nào, quyết định nào cần đưa ra, tiêu chí hoàn thành |
| **Ai nhận** | Người/đội được giao, timestamp và xác nhận |
| **Bước tiếp theo** | Điều kiện xem lại, người cập nhật, mốc thời gian, kênh liên lạc |

Ví dụ:

> **Bàn giao đầu việc lúc 22:26 ICT:** Data Platform đã xác nhận nhận nhiệm vụ kiểm tra giới hạn kết nối database của Payment API. Core Payment tiếp tục phụ trách xác minh giao dịch và tác động khách hàng. IC giữ điều phối Sev1. Đã kiểm tra deployment, chưa thay đổi dữ liệu; giả thuyết saturation cần xác minh. Đầu mối Data Platform cập nhật trong kênh incident lúc 22:35 hoặc sớm hơn nếu phát hiện nguy cơ dữ liệu.

“Đã tag team” không phải bàn giao. **Người được giao phải xác nhận đã nhận nhiệm vụ**; khi chưa xác nhận, người gọi vẫn giữ trách nhiệm theo dõi và tiếp tục escalation nếu cần.

### 10.2. Một dòng timeline hữu ích

~~~text
2026-12-01 22:26 +07:00
Incident: INC-EXAMPLE-42
Severity: Sev1 (upgraded from Sev2 at 22:23)
Trigger: customer-impact increased + database specialization needed
Action: IC activated; Data Platform on-call requested
Evidence: payment success < 70% in region A; DB timeouts rising
Owner: IC coordinates, Core Payment owns customer impact
Assignment: Data Platform accepted database investigation at 22:27
Next review: 22:35 +07:00
~~~

Dữ liệu trên **hoàn toàn giả định**. Phải dùng giờ có timezone và không đưa thông tin cá nhân nhạy cảm, token, mật khẩu hoặc dữ liệu khách hàng vào các kênh không được phép.

## 11. Case study: cùng một sự cố kích hoạt ba trục

**Bối cảnh giả định:** Payment API production có cam kết hỗ trợ Sev1/Sev2 24×7. An đang trực chính, Chi trực dự phòng. Data Platform trực riêng cho database dùng chung. Hệ thống dùng timer no-ACK giả định: primary T+0, backup T+5, tuyến cuối T+10.

### 11.1. Diễn biến

| Giờ ICT | Quan sát | Trục chuyển cấp | Hành động nên thực hiện |
| --- | --- | --- | --- |
| **21:10** | Tỷ lệ thanh toán thành công giảm tại một region, cảnh báo Sev2 được phát | Thời gian bắt đầu | Page An và ghi mốc |
| **21:13** | An ACK, xem dashboard; chưa có đủ bằng chứng nguyên nhân | Không có no-ACK; triage tiếp | An giữ ownership, mở runbook |
| **21:16** | Trace cho thấy lỗi kết nối đến database, An không có quyền kiểm tra cluster DB | **Năng lực/ownership** | Gọi Data Platform nhận việc; gửi số liệu và yêu cầu cụ thể |
| **21:19** | Lỗi lan sang ba region, phần lớn thanh toán thất bại; đánh giá đạt Sev1 | **Tác động** | Nâng severity, gọi IC và nguồn lực bổ sung ngay |
| **21:22** | IC xác nhận tham gia; Data Platform đã nhận việc điều tra DB | Điều phối đa đội | IC phân vai, chốt mốc cập nhật |
| **21:29** | Đường giảm thiểu đầu tiên không làm giảm lỗi; không rõ phương án tiếp | **Mốc kiểm tra tiến triển + năng lực** | IC yêu cầu đánh giá lại giả thuyết, gọi chuyên gia failover, cân nhắc phương án an toàn |
| **21:38** | Phương án định tuyến dự phòng đã được phê duyệt làm SLI cải thiện | Giảm thiểu | Theo dõi tác động, kiểm tra rollback nếu cần |
| **21:52** | Giao dịch mới thành công, còn backlog retry và nghi vấn giao dịch trùng | Xác minh khôi phục | Không đóng incident chỉ vì biểu đồ xanh; phân người kiểm tra dữ liệu |
| **22:15** | SLI, giao dịch end-to-end và dữ liệu đạt tiêu chí khôi phục giả định | Điều phối kết thúc | IC xác nhận mốc khôi phục, truyền thông, việc tồn và postmortem |

**Điểm mấu chốt:** An ACK sớm nên **không cần no-ACK escalation**. Tuy nhiên An vẫn phải gọi Data Platform vì thiếu chuyên môn/quyền và phải nâng severity, gọi IC khi tác động tăng. Không có bất kỳ timer “chờ 5 phút” nào cho việc gọi SME nếu bằng chứng đã đủ sớm hơn.

### 11.2. Nhánh thay thế: primary không phản hồi

Nếu An **không ACK** trước 21:15, hệ thống tự page Chi. Đến 21:20 nếu vẫn không có ACK, gọi tuyến cuối theo policy. Nếu tác động đã thành Sev1 tại 21:19, **Incident Command/intake phải được kích hoạt theo mức ảnh hưởng** mà không cần chờ hết T+10. Người điều phối phải tiếp tục tìm người có năng lực kỹ thuật đến khi có xác nhận tiếp nhận.

### 11.3. Nhánh thay thế: SME chưa phản hồi

An gọi Data Platform lúc 21:16 nhưng đến mốc đã quy định chưa ai nhận phần việc. Đây là **chưa tiếp nhận functional escalation**, khác với no-ACK của pager đầu tiên. Người trực phải sử dụng đường liên hệ/escalation chính thức của đội chuyên môn, cung cấp incident ID và báo IC về khoảng trống; không coi một tin nhắn tag tên là đã có SME.

### 11.4. Nhánh thay thế: không có quyền thực thi phương án failover

Nếu một thao tác có thể ảnh hưởng tính nhất quán thanh toán và người trực chưa được ủy quyền, cần **đánh giá rủi ro, yêu cầu người có quyền quyết định và ghi rõ rollback**. Không mượn đặc quyền hoặc thực hiện thay đổi phá hủy chỉ vì sự cố đã kéo dài. IC phải biết rào cản và cân nhắc cách giảm thiểu thay thế.

Các mốc, tên và dữ kiện trên đều là **ví dụ học tập**.

## 12. Runbook chuyển cấp cho người đang trực

Runbook không nên chỉ có danh sách số điện thoại. Cần nêu **điều kiện gọi, loại thông tin phải cung cấp và cách biết người nhận đã tiếp nhận**.

### 12.1. Mẫu cấu trúc

~~~markdown
# Escalation runbook: <service> / <alert-class>

## Phạm vi
- Dịch vụ / môi trường:
- Chủ sở hữu service và giờ hỗ trợ:
- Mức severity áp dụng:

## Chuyển cấp theo thời gian
- Mốc timer bắt đầu:
- Primary schedule:
- Backup schedule + no-ACK threshold:
- Tuyến cuối + no-ACK threshold:
- Kênh dự phòng nếu paging lỗi:

## Chuyển cấp theo tác động
- Tín hiệu khách hàng / SLI:
- Tiêu chí nâng severity:
- Khi nào kích hoạt IC / truyền thông / bảo mật:
- Hành động khẩn cấp cần xét:

## Chuyển cấp theo năng lực
- Các dependency và owner:
- Thiếu quyền hoặc rủi ro thay đổi: gọi ai?
- Bằng chứng bắt buộc khi gọi SME:
- Thời hạn xác nhận đầu việc và fallback:

## Trách nhiệm và xác minh
- Người giữ điều phối:
- Handoff bắt buộc:
- Tiêu chí giảm thiểu / khôi phục:
- Kênh ghi timeline, liên kết dashboard:
~~~

Các trường thời gian, quyền và severity phải liên kết tới **chính sách đang có hiệu lực**, tránh sao chép vào nhiều runbook khiến sai khác khi đổi lịch.

### 12.2. Câu hỏi 30 giây trước khi gọi

- Hiện tại **ai bị ảnh hưởng, nghiêm trọng đến đâu**?
- Đã có **người thực sự ACK và đang xử lý** chưa?
- Tôi đang thiếu **thời gian, chuyên môn, quyền hay nguồn lực** nào?
- Tôi muốn người được gọi **làm điều gì cụ thể**?
- Ai giữ **trách nhiệm chung** và khi nào cần cập nhật lại?
- Nếu người này không nhận, **tuyến tiếp theo** là gì?

Nếu có đủ dữ liệu tối thiểu và dấu hiệu nghiêm trọng, hãy gọi; không đợi viết bản phân tích dài trong khi tác động vẫn tăng.

## 13. Kiểm thử escalation bằng diễn tập

### 13.1. Hai loại kiểm thử

**Mô phỏng chính sách:** tạo alert giả, chọn timestamp, severity, trạng thái ACK và thiếu năng lực để kiểm tra rule mà không phát page thật.

**Diễn tập end-to-end có kiểm soát:** tạo alert thử trên tuyến được phê duyệt, xác nhận page đến primary/backup, thử callback ACK, diễn tập IC/SME nhận đầu việc và phương án fallback. Người tham gia phải biết đây là diễn tập; không làm gián đoạn dịch vụ production khi chưa có phê duyệt phù hợp.

### 13.2. Ma trận tình huống

| ID | Kịch bản | Tiêu chí đạt |
| --- | --- | --- |
| **E01** | Primary không ACK hết hạn | Backup được gọi đúng ngưỡng và có audit |
| **E02** | Primary, backup đều không ACK | Tuyến cuối/fallback hoạt động; tình trạng chưa có owner không bị che |
| **E03** | Primary ACK rồi thiếu quyền production | Gọi người được ủy quyền; không thực hiện thao tác ngoài quyền |
| **E04** | Alert Sev2 tăng thành Sev1 trước hạn no-ACK | Kích hoạt IC/impact escalation ngay theo chính sách |
| **E05** | Cần DB SME, đội phụ thuộc không nhận phần việc | Đi qua functional escalation của đội đó và vẫn giữ ownership dịch vụ |
| **E06** | ACK trùng sát mốc page backup | Lưu đầy đủ timeline, phân công rõ, không tạo thay đổi xung đột |
| **E07** | Incident không giảm tác động tại mốc review | IC đánh giá lại phương án, huy động nguồn lực mới |
| **E08** | Sev1 liên quan dữ liệu hoặc bảo mật | Gọi tuyến đặc thù và bảo toàn chứng cứ |
| **E09** | Hai incident xảy ra đồng thời | Có người nhận từng luồng, ưu tiên dựa tác động, không bỏ trống |
| **E10** | Incident kéo dài qua ca | Bàn giao có xác nhận; IC và timeline liên tục |
| **E11** | Paging platform không khả dụng | Kênh độc lập được kiểm thử, có người tiếp nhận thực |
| **E12** | Đã rollback, SLI cải thiện nhưng backlog còn | Chưa kết thúc sai; có người theo dõi dữ liệu và tiêu chí khôi phục |
| **E13** | SME trả lời nhưng chưa nhận việc | Escalation chưa hoàn tất nếu thiếu xác nhận ownership |
| **E14** | Thay đổi severity nhiều lần | Có bằng chứng và mốc, nhánh thông báo phù hợp từng thay đổi |
| **E15** | Runbook/chính sách cũ trỏ lịch không còn tồn tại | Fallback có người trực và ticket cập nhật cấu hình |

### 13.3. Bằng chứng cần lưu

Ghi rõ **incident/alert ID, mốc có timezone, trigger, severity, trạng thái ACK, người/đội được gọi, kênh, thời điểm nhận đầu việc, quyết định, hành động, kết quả và thời điểm xem lại**. Một bài test không đạt cần chủ sở hữu sửa, bản thay đổi và kết quả test lại; không chỉ đánh dấu “đã diễn tập”.

## 14. Đo lường chất lượng và tránh chỉ số gây hiểu lầm

| Chỉ số | Cách sử dụng | Rủi ro khi chỉ nhìn con số |
| --- | --- | --- |
| **TTA median/P95** | Thời gian từ mốc page theo policy đến ACK hợp lệ | ACK nhanh chưa chứng minh đang xử lý |
| **No-ACK escalation rate** | Tỷ lệ page phải gọi backup/tuyến cuối | Có thể cao vì lịch/công cụ lỗi hoặc alert nhiễu |
| **Time to appropriate escalation** | Từ khi điều kiện tác động/năng lực được nhận ra đến khi gọi đúng tuyến | Dễ sai nếu không ghi mốc “được nhận ra” |
| **Time to accepted ownership** | Từ lúc gọi hỗ trợ tới khi đầu việc có người xác nhận nhận | Tag trong chat không phải tiếp nhận |
| **Severity-change latency** | Từ bằng chứng thay đổi ảnh hưởng đến cập nhật phân cấp | Mức tác động có thể chưa rõ; cần xem bối cảnh |
| **Progress-review adherence** | Tỷ lệ mốc xem lại có quyết định/đầu việc mới khi cần | Nhiều cập nhật hình thức không đồng nghĩa tiến bộ |
| **Misroute/fallback rate** | Alert/chuyển cấp tới sai đội hoặc tuyến dự phòng | Catalog, quyền sở hữu và lịch trực có thể lỗi |
| **Concurrent-response load** | Số incident, số giờ xử lý, page ngoài giờ trên từng ca | Tải quá sức dễ kéo dài sự cố |
| **Mitigation/recovery time** | Thời gian giảm tác động/khôi phục theo tiêu chí | Không quy toàn bộ kết quả cho tốc độ escalation |
| **Repeat escalation gaps** | Vấn đề lặp lại trong nhiều postmortem hoặc diễn tập | Cho thấy hành động cải tiến chưa xử lý nguyên nhân |

Nên phân tích theo **severity, dịch vụ, khung giờ, đội và loại điều kiện chuyển cấp**. Không dùng một số đo để xếp hạng cá nhân: thiếu quyền, tài liệu lỗi, lịch trống, phụ thuộc chung và quá tải cảnh báo là nguyên nhân hệ thống quan trọng.

### 14.1. Công thức minh họa

~~~text
Thời gian đến đầu việc được tiếp nhận =
    thời điểm SME/đội được gọi xác nhận nhận nhiệm vụ
    - thời điểm yêu cầu chuyển cấp được phát ra

Tỷ lệ chuyển cấp đúng tuyến (%) =
    số lần chuyển cấp đến người/đội phù hợp theo đánh giá
    ----------------------------------------------------- × 100
             số lần chuyển cấp được đánh giá
~~~

Mẫu số cần xác định rõ: chỉ đánh giá Sev1 có thể bỏ qua lỗi thường gặp của Sev2 hoặc ca ngoài giờ. Với các trường hợp không ai nhận nhiệm vụ, phải báo cáo riêng **tỷ lệ không tiếp nhận và thời gian chưa có owner**, không âm thầm loại khỏi phép tính thời gian trung bình.

### 14.2. Học từ postmortem không đổ lỗi

Câu hỏi sau sự cố nên hướng vào **thiết kế hệ thống**:

- Policy có nêu trigger dễ nhận biết, hay người trực phải suy đoán?
- Có đủ dữ liệu để nhận ra severity tăng không?
- Số điện thoại, lịch on-call, tuyến SME và quyền truy cập có hoạt động đúng?
- Đường no-ACK, functional escalation và Impact/IC có bị lẫn?
- Đầu việc đã có người xác nhận, nhưng owner tác động khách hàng có còn rõ?
- Runbook hỗ trợ quyết định an toàn, rollback, xác minh khôi phục chưa?
- Có phải page nhiễu, ca kéo dài hoặc thiếu nhân sự khiến người trực phản hồi chậm?
- Test nào có thể phát hiện lỗi này trước incident thật?

Đầu ra có thể là sửa policy, bổ sung dashboard, diễn tập, giảm nhiễu, cấp quyền hợp lệ, cập nhật danh bạ và điều chỉnh năng lực trực. Không dùng postmortem để quy trách nhiệm cá nhân vì “không đủ nhanh” khi hệ thống chưa tạo điều kiện ứng phó.

## 15. Bài thực hành: chọn đường chuyển cấp

**Bối cảnh:** Checkout API production đang được hỗ trợ 24×7 cho sự cố lớn. Người trực chính là Lan; backup là Minh; database do Data Platform vận hành; IC pool có lịch riêng. Một policy minh họa quy định page backup khi primary chưa ACK sau 5 phút và gọi tuyến cuối sau 10 phút.

| Tình huống | Câu hỏi thực hành |
| --- | --- |
| **A.** Alert Sev2 từ 08:00, Lan chưa ACK lúc 08:06 | Cần kích hoạt tuyến nào, đồng hồ tính từ đâu? |
| **B.** Lan ACK 08:01 nhưng chưa có quyền rollback cấu hình từ database | Đây là chuyển cấp thời gian hay năng lực? Ai được gọi? |
| **C.** Đến 08:03, lỗi thanh toán từ 5% lên 70%, nhiều region | Có chờ đến 08:05 hoặc tìm xong nguyên nhân mới gọi IC không? |
| **D.** Minh đã nhận incident, Lan ACK muộn lúc 08:07 | Ai là owner, làm sao tránh thao tác trùng? |
| **E.** Data Platform được tag 08:08 nhưng đến 08:14 chưa ai xác nhận nhận việc | Có được xem là functional escalation thành công không? |
| **F.** Failover thành công, nhưng 2.000 giao dịch ở hàng đợi chưa đối soát | Đã khôi phục hoàn toàn chưa và ai sở hữu việc tồn? |

### 15.1. Hướng giải

- **A:** Đúng policy, page backup Minh ở T+5. Giữ mốc first page để timer không bị reset bởi retry; nếu không có ACK tới T+10, gọi tuyến cuối và duy trì trạng thái chưa có responder.
- **B:** Là **năng lực/quyền hạn**, không đợi no-ACK. Gọi người có quyền hợp lệ, phối hợp đội sở hữu database và ghi điều kiện an toàn/rollback.
- **C:** Là **impact escalation**. Đánh giá ngay tăng severity, kích hoạt IC/nguồn lực theo tiêu chí; có thể song song triage, không chờ hết timer.
- **D:** Xác nhận Minh đang sở hữu phản hồi ban đầu; Lan nhận đầu việc hỗ trợ theo phân công của IC hoặc người điều phối. Ghi timeline, không đồng thời thay đổi cấu hình mà thiếu đồng bộ.
- **E:** Chưa. Việc chuyển cấp chỉ hoàn tất ở khía cạnh **tiếp nhận nhiệm vụ** khi đội đó xác nhận; phải dùng tuyến trực/SME escalation thích hợp và giữ ownership.
- **F:** Chưa đủ bằng chứng. Cần xác minh giao dịch end-to-end, dữ liệu, backlog, retry và các phụ thuộc; giao người xử lý tồn đọng và để IC/người có thẩm quyền xác nhận khôi phục.

Người học nên vẽ **sơ đồ quyết định 3 trục** và nộp thêm một timeline có mốc, trigger, đối tượng được gọi, xác nhận tiếp nhận, owner, hành động và kết quả. Đánh giá theo khả năng đưa ra quyết định **có lý do và có bằng chứng**, không chỉ gọi đúng tên chức danh.

## 16. Checklist trước khi áp dụng chính sách chuyển cấp

### Chính sách và trách nhiệm

- [ ] Có tiêu chí chuyển cấp tách biệt **thời gian**, **tác động** và **năng lực/thẩm quyền**.
- [ ] Policy ghi rõ khung giờ hỗ trợ, severity, mốc timer, đối tượng gọi và hành động mong đợi.
- [ ] Primary, backup, tuyến cuối, SME, IC và tuyến an ninh có người trực/đường liên hệ còn hiệu lực.
- [ ] Chuyển cấp đa đội có người điều phối chung, owner phần việc và owner tác động khách hàng rõ ràng.
- [ ] Có tiêu chí handoff có xác nhận và quy trình ACK muộn/trùng, incident qua ca.

### Tự động hóa và an toàn

- [ ] Timer no-ACK có mốc bắt đầu rõ, retry không reset vô hạn.
- [ ] Alert Sev nghiêm trọng có thể kích hoạt IC/nguồn lực ngay, không phụ thuộc timer no-ACK.
- [ ] Cảnh báo thiếu owner/lịch hoặc paging hỏng có fallback **đã kiểm thử**.
- [ ] Quyền production, phê duyệt, rollback và dữ liệu nhạy cảm được bảo vệ.
- [ ] Alert bị gom nhóm, silence hoặc auto-resolve không che mất dấu hiệu tác động mới.
- [ ] Mọi hành động thay đổi production có người chịu trách nhiệm, ghi quyết định và điều kiện dừng.

### Diễn tập, đo lường, cải tiến

- [ ] Đã thử no-ACK, thiếu chuyên môn/quyền, tăng severity, nhiều incident và mất kênh.
- [ ] Đã xác minh người/đội được page **thực sự nhận nhiệm vụ**.
- [ ] Có nhật ký trigger, thời điểm, severity, người được gọi, ACK, phân công, quyết định và mốc xem lại.
- [ ] Theo dõi TTA, time to accepted ownership, chuyển cấp sai tuyến, tải trực và khả năng giảm thiểu.
- [ ] Sau diễn tập/incident, cập nhật runbook, service catalog, chính sách, lịch, quyền và hành động postmortem.

## Tổng kết

**Chuyển cấp theo thời gian** bảo vệ sự cố khỏi tình trạng không có người nhận hoặc không có tiến độ; **chuyển cấp theo mức tác động** huy động chỉ huy, nguồn lực và truyền thông khi rủi ro tăng; **chuyển cấp theo năng lực chuyên môn** đưa đúng kỹ năng, quyền và trách nhiệm vào quá trình giảm thiểu.

Ba trục phải hoạt động **song song và có điều phối**, thay vì chờ một chuỗi cấp bậc hành chính. Một chuyển cấp có ích phải nêu **vì sao gọi, gọi ai, yêu cầu gì, đã được nhận hay chưa, ai giữ trách nhiệm và khi nào đánh giá tiếp**. Kết hợp các quyết định này với Incident Command, runbook, xác minh khôi phục, diễn tập và postmortem không đổ lỗi giúp đội vận hành giảm thời gian ảnh hưởng mà vẫn giữ an toàn và khả năng duy trì ca trực.
