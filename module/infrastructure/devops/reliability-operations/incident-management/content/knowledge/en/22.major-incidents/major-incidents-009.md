# Quản lý ca làm việc, nghỉ ngơi và chuyển giao trong sự cố kéo dài

> **Mô-đun:** DEVOPS_INCIDENT_MANAGEMENT  
> **Chương:** Sự cố nghiêm trọng

Một sự cố nghiêm trọng có thể kéo dài qua nhiều giờ, nhiều ca trực hoặc nhiều ngày. Trong thời gian đó, đội ứng phó phải duy trì khả năng ra quyết định, điều tra và giảm thiểu, đồng thời bảo đảm người tham gia có thể nghỉ ngơi và bàn giao trách nhiệm an toàn. Nếu một người giữ vai trò điều phối quá lâu, thiếu ngủ hoặc phải theo dõi nhiều luồng thông tin liên tục, chất lượng phán đoán và khả năng phát hiện rủi ro sẽ suy giảm.

Quản lý ca làm việc trong incident không chỉ là thay người trực. Đó là cách duy trì **tính liên tục của chỉ huy, quyền sở hữu hành động, tri thức tình huống và cam kết truyền thông** khi con người luân phiên. Một lần bàn giao tốt giúp người nhận hiểu trạng thái hiện tại, lý do của các quyết định, điều gì cần làm tiếp và những rủi ro không được bỏ sót.

Bài học này thuộc năng lực quản lý sự cố dịch vụ: phát hiện, phân cấp ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Nội dung tập trung vào các sự cố kéo dài, nơi lịch ca, thời gian nghỉ và chuyển giao là một phần của năng lực ứng phó.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Thiết kế lịch ca và luân phiên vai trò phù hợp với thời lượng, mức độ căng thẳng và quy định của tổ chức.
2. Nhận biết dấu hiệu mệt mỏi có thể làm giảm chất lượng quyết định và chủ động yêu cầu hỗ trợ hoặc nghỉ.
3. Duy trì quyền chỉ huy, quyền quyết định và ownership trong lúc đổi ca.
4. Chuẩn bị và thực hiện bàn giao hai chiều giữa người giao và người nhận.
5. Sử dụng incident log, timeline, decision log, action tracker và status update để bảo toàn bối cảnh.
6. Xác định thời điểm bàn giao, thời gian overlap và các điều kiện không được để trống vai trò.
7. Xử lý bàn giao khi tình hình đang biến động, có hành động rủi ro cao hoặc đang chờ quyết định khẩn cấp.
8. Tổ chức nghỉ ngơi, luân phiên và chuyển giao mà vẫn giữ an toàn, bảo mật và chất lượng truyền thông.

## 2. Vì sao sự cố kéo dài cần quản lý ca riêng?

Trong một sự cố ngắn, người trực đầu tiên có thể theo dõi từ lúc phát hiện đến khi khôi phục. Với incident kéo dài, cách làm đó tạo ra rủi ro:

- Người giữ vai trò liên tục bị gián đoạn giấc ngủ và thời gian hồi phục.
- Sự chú ý giảm, khiến tín hiệu quan trọng bị bỏ qua hoặc một giả thuyết cũ tiếp tục được tin dù bằng chứng đã đổi.
- Nhiều quyết định được lưu trong trí nhớ hoặc tin nhắn riêng, không có hồ sơ chung.
- Các nhóm ở múi giờ khác nhau không có cùng bức tranh tình hình.
- Người thay ca không biết vì sao một biện pháp giảm thiểu được chọn hoặc rủi ro nào đang được chấp nhận.
- Cam kết cập nhật cho khách hàng, lãnh đạo hoặc bộ phận hỗ trợ có thể bị quên khi người phụ trách rời ca.

Mục tiêu của quản lý ca là duy trì **năng lực ứng phó bền vững**. Đội cần đủ người để điều tra và quyết định, đủ thời gian nghỉ để giảm sai sót do mệt mỏi, và đủ tài liệu để không phụ thuộc vào trí nhớ của một cá nhân.

## 3. Nguyên tắc tổ chức ca và nghỉ ngơi

### 3.1. Tổ chức theo vai trò và năng lực

Lịch ca nên xác định người dự phòng cho các vai trò quan trọng như Incident Commander (IC), Technical Lead, Communications Lead và Scribe. Người thay thế cần có quyền truy cập, kiến thức và thẩm quyền phù hợp. Một danh sách tên mà không có xác nhận sẵn sàng hoặc không có quyền thực hiện công việc sẽ không bảo đảm tính liên tục.

### 3.2. Không để vai trò quan trọng mất chủ sở hữu

Mỗi vai trò cần có một người đang giữ trách nhiệm và một người nhận thay thế đã được chỉ định. Trong thời điểm chuyển ca, phải xác định rõ ai đang có quyền quyết định. Tránh trạng thái cả người cũ lẫn người mới đều nghĩ người kia đang điều phối.

### 3.3. Nghỉ ngơi là một biện pháp giảm rủi ro vận hành

Mệt mỏi có thể làm giảm khả năng tập trung, trí nhớ làm việc, kiểm soát cảm xúc và đánh giá rủi ro. Cho phép người tham gia báo mệt, rời ca và nghỉ ngơi theo kế hoạch là một phần của ứng phó chuyên nghiệp. Không đánh giá cam kết của cá nhân dựa trên việc họ có thức xuyên đêm hay không.

### 3.4. Không dùng một lịch cố định cho mọi incident

Thời lượng ca, thời gian nghỉ tối thiểu, giới hạn giờ làm, quy tắc trực đêm và yêu cầu nghỉ bù phải theo chính sách nhân sự, quy định pháp luật áp dụng và đặc thù công việc. Bài học này không đưa ra một con số giờ chung. IC hoặc người phụ trách vận hành cần phối hợp với quản lý trực, nhân sự hoặc bộ phận liên quan để lập lịch phù hợp.

### 3.5. Chuyển giao trách nhiệm phải có xác nhận

Bàn giao chỉ hoàn tất khi người nhận xác nhận đã tiếp nhận vai trò, hiểu tình trạng và biết hành động tiếp theo. Gửi một tin nhắn rồi rời ca không phải là bàn giao đầy đủ.

## 4. Thiết kế cấu trúc ca cho incident

Cấu trúc ca phải phản ánh quy mô và độ phức tạp của sự cố. Với incident nhỏ, một người có thể kiêm nhiệm một số vai trò nếu chính sách cho phép. Với incident nghiêm trọng, nên tách vai trò để giảm tải nhận thức và tạo kiểm tra chéo.

| Vai trò | Trách nhiệm trong ca | Điểm cần bàn giao |
|---|---|---|
| **Incident Commander (IC)** | Điều phối tổng thể, đặt ưu tiên, phân công, quyết định và escalation | Severity, mục tiêu incident, quyết định còn hiệu lực, rủi ro, owner và cam kết tiếp theo |
| **Technical Lead** | Điều phối điều tra kỹ thuật và biện pháp giảm thiểu | Facts, hypotheses, kết quả kiểm tra, thay đổi đã thực hiện và rollback/stop condition |
| **Communications Lead** | Quản lý thông điệp theo nhóm người nhận | Nội dung đã gửi, người nhận, thời điểm cập nhật tiếp, điều chưa được công bố |
| **Scribe** | Ghi timeline, decision log, action tracker và liên kết evidence | Hồ sơ mới nhất, mục chưa ghi, action quá hạn và vị trí lưu trữ |
| **Service Owner / SME** | Cung cấp hiểu biết sâu về service và dependency | Trạng thái service, giới hạn vận hành, người liên hệ và việc đang chờ |
| **Operations / On-call** | Thực hiện kiểm tra và hành động theo runbook, theo dõi telemetry | Trạng thái hệ thống, quyền truy cập, lệnh/thao tác đã chạy và kết quả |

Không phải vai trò nào cũng cần đổi ca cùng một thời điểm. Ví dụ, Technical Lead có thể cần overlap với người mới để giải thích trạng thái một thay đổi đang triển khai; Communications Lead có thể giữ nguyên qua một lần cập nhật quan trọng nếu chính sách và tải công việc cho phép. IC chịu trách nhiệm bảo đảm mỗi vai trò đều có chủ sở hữu rõ ràng.

### Sơ đồ luân phiên và tính liên tục

~~~mermaid
flowchart TD
    A["Ca hiện tại: IC, Technical Lead, Comms, Scribe"] --> B["Chuẩn bị hồ sơ và xác nhận người thay thế"]
    B --> C["Overlap: đọc status, timeline, decisions, actions và risks"]
    C --> D{"Người nhận xác nhận hiểu và nhận trách nhiệm?"}
    D -- "Chưa" --> E["Làm rõ, bổ sung hồ sơ hoặc gọi người hỗ trợ"]
    E --> C
    D -- "Rồi" --> F["Công bố thay đổi vai trò và thời điểm hiệu lực"]
    F --> G["Ca mới tiếp tục điều phối theo mục tiêu hiện tại"]
    G --> H["Ca cũ nghỉ ngơi; sẵn sàng liên hệ theo chính sách nếu cần"]
~~~

Sơ đồ chỉ mô tả nguyên tắc bàn giao. Cơ chế liên hệ lại người đã rời ca phải tôn trọng thời gian nghỉ và quy định on-call của tổ chức; không mặc định người vừa bàn giao vẫn luôn sẵn sàng làm việc.

## 5. Lập kế hoạch ca và người dự phòng

Khi incident có dấu hiệu kéo dài, IC hoặc Incident Management Team nên lập kế hoạch ca trước khi người tham gia bắt đầu kiệt sức. Kế hoạch cần có:

- Danh sách vai trò và người giữ vai trò hiện tại.
- Người thay thế chính và người dự phòng nếu người đó không sẵn sàng.
- Thời điểm bắt đầu/kết thúc dự kiến và khoảng overlap.
- Yêu cầu về kỹ năng, quyền truy cập và quyền quyết định.
- Người quản lý lịch trực hoặc điều phối nhân sự.
- Cách xử lý khi người thay thế không phản hồi.
- Phương án duy trì vai trò trong lúc thiếu nhân sự.
- Quy tắc nghỉ, nghỉ bù và giới hạn liên hệ ngoài ca.

### Ma trận năng lực và dự phòng

| Vai trò | Người hiện tại | Người thay thế | Người dự phòng | Đã xác nhận sẵn sàng? |
|---|---|---|---|---|
| IC | IC-A | IC-B | Duty Manager | Có/Chưa |
| Technical Lead | TL-A | TL-B | Service Owner | Có/Chưa |
| Communications Lead | Comms-A | Comms-B | Support Lead | Có/Chưa |
| Scribe | Scribe-A | Scribe-B | Operations Coordinator | Có/Chưa |

Bảng trên là mẫu. Không điền tên người chưa xác nhận khả năng tham gia. Thông tin liên hệ, lịch trực và quyền truy cập cần được lưu trong hệ thống nội bộ phù hợp.

### Khi thiếu người

Nếu không có người thay thế đủ năng lực, báo cấp quản lý trực hoặc người chịu trách nhiệm staffing để bổ sung. IC cần giảm số luồng công việc song song, ưu tiên bảo vệ dịch vụ và phân công rõ ràng. Không tự động kéo dài ca của một cá nhân chỉ vì chưa tìm được người thay thế; phải đánh giá rủi ro, thẩm quyền và phương án hỗ trợ.

## 6. Nhận biết và quản lý mệt mỏi

Mệt mỏi không phải lúc nào cũng thể hiện bằng việc một người nói rằng họ buồn ngủ. Các dấu hiệu có thể gồm:

- Đọc lại cùng một thông tin nhiều lần nhưng khó nhớ.
- Bỏ sót bước trong runbook hoặc lặp lại thao tác đã thử.
- Khó theo dõi cuộc trao đổi, phản ứng chậm hoặc nhầm thứ tự sự kiện.
- Đưa ra quyết định vội, thay đổi ưu tiên liên tục hoặc bám chặt một giả thuyết.
- Dễ cáu gắt, giảm khả năng lắng nghe hoặc giao tiếp thiếu rõ ràng.
- Không nhận ra mình cần nghỉ hoặc ngại yêu cầu người khác thay thế.

Khi thấy các dấu hiệu này, hãy trao đổi trực tiếp và tôn trọng. Người quản lý ca có thể đề xuất đổi nhiệm vụ, thêm người kiểm tra chéo, tạm ngừng công việc rủi ro cao hoặc tổ chức bàn giao. Nếu người tham gia cảm thấy không đủ tỉnh táo để tiếp tục một nhiệm vụ an toàn, họ cần có thể báo điều đó mà không bị quy kết.

### Biện pháp hỗ trợ

- Lên lịch nghỉ và thay ca chủ động, không chờ đến lúc có lỗi.
- Bảo đảm người nghỉ có thể rời kênh incident và giảm gián đoạn theo chính sách.
- Có người dự phòng để xử lý escalation trong lúc người khác nghỉ.
- Tránh giao một người đồng thời theo dõi dashboard, ghi chép, họp và thực hiện thay đổi production kéo dài.
- Với hành động có hậu quả lớn, dùng review hoặc xác nhận chéo theo runbook.
- Ghi lại trạng thái bàn giao trước khi người tham gia nghỉ.

Không dùng checklist này để chẩn đoán sức khỏe cá nhân. Nếu người tham gia cần hỗ trợ y tế hoặc điều chỉnh công việc, xử lý theo quy trình phù hợp của tổ chức.

## 7. Chuẩn bị hồ sơ trước khi bàn giao

Hồ sơ phải giúp người nhận tiếp tục công việc mà không cần hỏi lại từ đầu. Trước khi bàn giao, rà soát ít nhất các mục sau:

| Thành phần | Nội dung cần có |
|---|---|
| **Incident summary** | ID, severity hiện tại, thời điểm bắt đầu, trạng thái và mục tiêu ưu tiên |
| **Impact** | Hành trình/service/region/tenant bị ảnh hưởng, số liệu đã xác nhận và phần chưa rõ |
| **Current status** | Điều gì đang xảy ra ngay lúc bàn giao; xu hướng tăng, giảm hay ổn định |
| **Timeline** | Sự kiện chính, mốc quyết định, deploy, mitigation và cập nhật truyền thông |
| **Facts** | Quan sát đã xác nhận cùng nguồn, thời gian và phạm vi |
| **Hypotheses** | Giả thuyết, confidence, bằng chứng ủng hộ/trái chiều và trạng thái kiểm tra |
| **Unknowns** | Câu hỏi quan trọng, owner và bước xác minh |
| **Decisions** | Quyết định còn hiệu lực, người quyết định, lý do và điều kiện xem xét lại |
| **Actions** | Việc đang làm/chờ, owner, deadline, dependency và trạng thái |
| **Mitigations** | Thay đổi đã áp dụng, phạm vi, kết quả, rủi ro và cách rollback |
| **Communications** | Thông điệp đã gửi, đối tượng, thời gian và cam kết cập nhật tiếp |
| **Contacts** | Service owner, on-call, vendor contact và người có thẩm quyền |
| **Links and access** | Dashboard, logs, traces, runbook, ticket và kênh liên lạc |
| **Next checkpoint** | Thời điểm đánh giá tiếp, tiêu chí escalation hoặc thay đổi severity |

Mỗi liên kết cần đủ quyền cho người nhận và không chứa credential trong URL hoặc nội dung ghi chú. Nếu quyền truy cập chưa sẵn sàng, ghi rõ ai cần cấp quyền và cách liên hệ.

## 8. Quy trình bàn giao hai chiều

### Bước 1 — Chọn thời điểm và người nhận

Thông báo trước cho người nhận theo lịch ca. Xác nhận người nhận đang sẵn sàng, có quyền truy cập và không bị phân công một nhiệm vụ xung đột. Nếu người nhận chưa sẵn sàng, kích hoạt người dự phòng hoặc báo người điều phối staffing.

### Bước 2 — Cập nhật hồ sơ chung

Scribe hoặc người đang giữ vai trò cập nhật status, timeline, decision log, action tracker và liên kết bằng chứng. Hoàn tất những ghi chép quan trọng trước khi kể lại, để người nhận có thể đọc theo và đánh dấu mục chưa rõ.

### Bước 3 — Tóm tắt có cấu trúc

Người giao trình bày theo thứ tự: tác động và trạng thái hiện tại; điều đã xác nhận; giả thuyết và điều chưa biết; quyết định đang có hiệu lực; hành động và rủi ro; cam kết truyền thông; việc cần làm tiếp. Bắt đầu bằng những điều có thể làm thay đổi quyết định ngay.

### Bước 4 — Người nhận đọc lại và đặt câu hỏi

Người nhận không chỉ nghe. Họ cần tự tóm tắt lại:

- Mục tiêu ưu tiên của incident hiện tại là gì?
- Điều gì đang ảnh hưởng người dùng?
- Quyết định nào đã được đưa ra và giới hạn nào đang áp dụng?
- Hành động nào đang chạy hoặc có thể gây rủi ro?
- Ai đang sở hữu mỗi action?
- Điều gì cần escalation ngay nếu thay đổi?
- Khi nào và bằng kênh nào cập nhật tiếp?

Đây là kỹ thuật read-back giúp phát hiện chỗ hiểu sai hoặc hồ sơ thiếu.

### Bước 5 — Xác nhận thời điểm chuyển quyền

Người giao và người nhận xác nhận rõ thời điểm có hiệu lực. IC hoặc người có quyền điều phối thông báo thay đổi vai trò trong kênh incident. Cập nhật roster, contact và decision log nếu cần. Với vai trò IC, phải nói rõ ai là IC kể từ thời điểm nào.

### Bước 6 — Kết thúc ca và nghỉ

Người giao xác nhận các mục đã bàn giao, cập nhật thông tin còn thiếu và rời trách nhiệm theo thỏa thuận. Người mới bắt đầu ca theo mục tiêu và cadence hiện hành. Người vừa bàn giao được nghỉ theo lịch; chỉ liên hệ lại theo quy định và trong tình huống cần thiết đã xác định.

### Nguyên tắc overlap

Overlap giúp người mới tiếp nhận trong khi người cũ vẫn còn hiện diện để giải đáp. Độ dài overlap phụ thuộc mức độ phức tạp, số lượng action đang mở và rủi ro của incident; tổ chức nên quy định hoặc điều chỉnh theo thực tế. Nếu không thể overlap trực tiếp, dùng hồ sơ viết đầy đủ, read-back qua kênh chính thức và xác nhận từ người điều phối.

## 9. Chuyển giao vai trò Incident Commander

Bàn giao IC có rủi ro cao hơn vì nó thay đổi người chịu trách nhiệm điều phối và quyết định. Người giao IC cần truyền đạt:

1. Mục tiêu incident và tiêu chí thành công hiện tại.
2. Severity và căn cứ, cùng điều kiện tăng/giảm mức.
3. Những quyết định quan trọng đã ban hành và các giới hạn đang có hiệu lực.
4. Các nhóm đang tham gia, owner, người đang chờ phản hồi và đường escalation.
5. Hành động rủi ro cao, mitigation đang chạy, cửa sổ thay đổi và stop condition.
6. Trạng thái truyền thông, người phát ngôn, cam kết và thời điểm cập nhật tiếp.
7. Các unknown có thể làm thay đổi ưu tiên hoặc quyết định.
8. Rủi ro về staffing, fatigue, coverage và thời điểm bàn giao kế tiếp.

IC mới cần xác nhận quyền quyết định và phạm vi trách nhiệm. Nếu cần, IC cũ có thể ở lại trong overlap với vai trò cố vấn kỹ thuật hoặc cung cấp bối cảnh, nhưng không giữ quyền điều phối ngầm sau khi đã chuyển giao.

Không để hai người cùng phát lệnh hoặc thay đổi ưu tiên mà không thống nhất. Khi có bất đồng, dùng cơ chế quyết định và escalation của tổ chức; ghi quyết định cuối cùng và người chịu trách nhiệm.

## 10. Bàn giao khi đang có hành động quan trọng

Không phải mọi thời điểm đều thuận lợi để đổi người. Ví dụ: đang rollback, chuyển traffic, chạy migration, thay đổi firewall hoặc chờ xác nhận từ provider. Không nên bỏ trống trách nhiệm giữa hành động. Cũng không nên trì hoãn nghỉ vô hạn nếu người thực hiện đã mệt mỏi.

Trước khi chuyển giao, ghi rõ:

- Mục đích và phạm vi hành động.
- Người phê duyệt và người thực hiện.
- Trạng thái hiện tại, bước đã hoàn thành và bước tiếp theo.
- Lệnh/job/change ID hoặc liên kết tới hệ thống theo dõi.
- Tín hiệu cần quan sát và tiêu chí dừng.
- Cách rollback hoặc phục hồi.
- Hệ thống/phụ thuộc có thể bị ảnh hưởng.
- Ai có quyền tiếp tục, dừng hoặc hoàn tác.

Nếu hành động có rủi ro cao, yêu cầu người nhận xem lại trạng thái và xác nhận trước khi tiếp tục. Không để một người mới tự tiếp tục thao tác production chỉ dựa trên lời kể miệng. Dùng phê duyệt và kiểm tra chéo theo runbook, đặc biệt với thay đổi dữ liệu hoặc hành động khó đảo ngược.

Nếu cần dừng an toàn để bàn giao, chỉ dừng khi có thể làm vậy mà không tăng nguy cơ; nếu không chắc, gọi người có chuyên môn và quyền hạn để quyết định. Bảo toàn trạng thái và bằng chứng trước khi chuyển.

## 11. Nhịp cập nhật và quản lý công việc qua nhiều ca

Incident kéo dài cần một nhịp hoạt động rõ ràng để các ca không phải tự đoán khi nào cần cập nhật. Nhịp này có thể gồm:

- **Operational checkpoint:** rà soát tác động, telemetry, action và rủi ro.
- **Leadership/status update:** thông tin tóm tắt theo cadence được quy định.
- **Customer/support update:** cập nhật theo cam kết truyền thông đã thống nhất.
- **Shift handover:** chuyển giao vai trò, trạng thái và trách nhiệm.
- **Decision review:** xem lại các quyết định tạm thời khi có bằng chứng mới.

Cadence phụ thuộc severity, tốc độ thay đổi và chính sách truyền thông. Không dùng một lịch chung cho mọi incident. Nếu chưa có cadence, IC cần đặt thời điểm cập nhật tiếp theo và ghi rõ người chịu trách nhiệm.

### Action tracker qua nhiều ca

| ID | Hành động | Owner | Trạng thái | Hạn/mốc | Điều kiện hoàn tất |
|---|---|---|---|---|---|
| A-01 | Đo tỷ lệ lỗi theo tenant | Service owner | Đang làm | Checkpoint tiếp theo | Có số liệu và query link |
| A-02 | Kiểm tra latency provider | Payment on-call | Chờ phản hồi | Theo escalation policy | Có kết quả từ nguồn độc lập |
| A-03 | Xác nhận trạng thái giao dịch | Data owner | Chưa bắt đầu | Ưu tiên cao | Đối chiếu transaction IDs |
| A-04 | Chuẩn bị status update | Communications Lead | Đang làm | Trước lần phát tiếp | Nội dung được duyệt |

Action phải có một owner rõ ràng, dù có nhiều người hỗ trợ. Khi owner đổi ca, cập nhật owner mới và xác nhận tiếp nhận. Không để action ở trạng thái “team đang xử lý” mà không có người chịu trách nhiệm cụ thể.

## 12. Tình huống thực hành: incident thanh toán kéo dài qua ba ca

Giả sử dịch vụ checkout bị timeout ở nhiều region. Incident đã được tuyên bố, IC-A điều phối ca đầu, Technical Lead đang điều tra dependency và Communications Lead đã gửi thông báo nội bộ. Sự cố kéo dài qua đêm.

### Trước khi bàn giao ca đầu

Facts đã xác nhận:

- Tỷ lệ checkout timeout tăng tại hai region.
- Synthetic test thất bại ở cả hai region.
- Nhiều trace lỗi có span downstream tới payment adapter.
- Một mitigation giới hạn concurrency đã được áp dụng theo runbook và làm tỷ lệ timeout giảm, nhưng chưa về baseline.

Hypotheses:

- Provider có thể đang phản hồi chậm.
- Connection pool của adapter có thể góp phần làm request timeout.

Unknowns:

- Chưa xác nhận toàn bộ giao dịch đã được provider xử lý có được ghi nhận trong order database hay không.
- Chưa đo đủ phạm vi theo tenant.

Actions đang mở:

- Payment owner tiếp tục đối chiếu outbound timing.
- Data owner kiểm tra trạng thái giao dịch.
- Communications Lead chuẩn bị cập nhật tiếp theo.

### Trong buổi overlap

IC-A trình bày status, severity, quyết định mitigation, điều kiện dừng và các cam kết truyền thông. IC-B đọc lại mục tiêu: duy trì checkout trong giới hạn an toàn, xác minh trạng thái giao dịch và không tăng concurrency khi chưa có dữ liệu. IC-B xác nhận đã mở được dashboard, ticket, decision log và kênh provider escalation.

Hai IC thống nhất thời điểm chuyển quyền. Scribe ghi IC-B là người điều phối từ thời điểm đã xác nhận; IC-A kết thúc ca và nghỉ.

### Ca thứ hai phát hiện dữ liệu mới

Data owner phát hiện một nhóm transaction có trạng thái pending ở order database nhưng provider report cho thấy đã được authorize. Đây là fact mới và một unknown quan trọng cần giải quyết. IC-B giữ mitigation hiện tại, chuyển cấp cho payment/data owner theo quy trình và yêu cầu đánh giá tính toàn vẹn giao dịch trước khi thực hiện thao tác sửa dữ liệu. Hypothesis provider latency được cập nhật bằng bằng chứng mới; không tự động kết luận đây là nguyên nhân duy nhất.

### Bàn giao sang ca thứ ba

IC-B bàn giao IC-C với điểm nhấn mới: ngoài lỗi timeout, còn có rủi ro trạng thái giao dịch không đồng nhất. Hồ sơ phải ghi các transaction ID qua tham chiếu được kiểm soát, người có quyền quyết định về reconciliation, hành động nào bị tạm dừng và điều kiện cho phép tiếp tục. IC-C đọc lại các giới hạn và xác nhận nhận trách nhiệm.

Ví dụ cho thấy bàn giao cần chuyển cả **trạng thái kỹ thuật lẫn bối cảnh quyết định**. Nếu chỉ nói “timeout đã giảm, tiếp tục theo dõi”, ca mới có thể bỏ sót rủi ro dữ liệu vừa được phát hiện.

## 13. Mẫu tài liệu bàn giao ca

Có thể dùng mẫu sau trong incident ticket hoặc tài liệu vận hành chung. Thay dữ liệu minh họa bằng thông tin thật; không ghi credential hoặc dữ liệu cá nhân nhạy cảm.

~~~yaml
incident_id: INC-EXAMPLE-001
handover:
  from_role: Incident Commander
  from_person: IC-A
  to_role: Incident Commander
  to_person: IC-B
  effective_at: "2026-12-01T18:00:00+07:00"
  overlap_completed: true
  receiver_acknowledged: true
incident_status:
  severity: "High - provisional"
  state: "Mitigating"
  objective: "Giữ checkout ổn định và xác minh trạng thái giao dịch"
  impact: "Timeout tại hai region; phạm vi tenant đang được đo"
confirmed_facts:
  - "Synthetic checkout thất bại tại hai region"
  - "Mitigation concurrency đã làm tỷ lệ timeout giảm"
hypotheses:
  - statement: "Provider có thể phản hồi chậm"
    confidence: medium
    status: testing
unknowns:
  - "Có transaction nào provider authorize nhưng order chưa cập nhật?"
decisions_in_force:
  - "Giữ giới hạn concurrency theo change record đã duyệt"
  - "Không chạy reconciliation thủ công khi chưa có phê duyệt"
open_actions:
  - id: A-01
    owner: "Payment owner"
    next_step: "Đối chiếu outbound timing"
  - id: A-02
    owner: "Data owner"
    next_step: "Kiểm tra transaction state"
communications:
  last_update: "2026-12-01T17:30:00+07:00"
  next_update_due: "Theo cadence incident"
  owner: "Communications Lead mới được xác nhận"
risks:
  - "Trạng thái giao dịch có thể không đồng nhất"
next_checkpoint: "Theo lịch điều phối"
acknowledgement:
  receiver_summary: "Đã hiểu mục tiêu, mitigation, action và giới hạn hiện tại"
  recorded_by: "Incident scribe"
~~~

Một mẫu tốt không cần chứa mọi log. Nó phải chỉ tới nơi lưu bằng chứng, ghi rõ điều đang có hiệu lực và giúp người nhận biết chính xác việc nào cần tiếp tục. Lưu hồ sơ tại nơi chung mà ca sau có thể truy cập, theo quyền hạn của tổ chức.

## 14. Những lỗi bàn giao thường gặp

| Lỗi | Hệ quả | Cách phòng tránh |
|---|---|---|
| Chỉ gửi tin nhắn “đã bàn giao” | Người nhận không có bối cảnh và chưa xác nhận trách nhiệm | Bàn giao hai chiều, read-back và acknowledgement |
| Bàn giao dựa trên trí nhớ | Bỏ sót action, rủi ro và quyết định cũ | Cập nhật timeline, decision log và action tracker |
| Không nói rõ thời điểm đổi IC | Hai người cùng chỉ huy hoặc không ai chỉ huy | Ghi thời điểm hiệu lực và công bố trong kênh |
| Người nhận không có quyền truy cập | Mất thời gian tìm evidence và không thể hành động | Kiểm tra access trong lúc overlap |
| Rời ca khi action chưa có owner | Công việc quan trọng bị bỏ dở | Gán owner mới và xác nhận tiếp nhận |
| Chỉ bàn giao triệu chứng, bỏ qua unknowns | Ca sau lặp lại điều tra hoặc bỏ rủi ro chưa biết | Bàn giao facts, hypotheses và unknowns |
| Không ghi quyết định đã có hiệu lực | Người mới đảo ngược hoặc lặp lại quyết định | Ghi rationale, approver, phạm vi và stop condition |
| Coi nghỉ ngơi là tùy chọn | Mệt mỏi làm tăng nguy cơ sai sót | Lập lịch nghỉ và người dự phòng |
| Gọi người vừa nghỉ liên tục để hỏi lại | Thời gian nghỉ mất tác dụng, incident phụ thuộc cá nhân | Hồ sơ đủ rõ và escalation path thay thế |
| Không cập nhật thông điệp đang chờ phát | Bỏ lỡ cam kết với khách hàng/lãnh đạo | Bàn giao comms owner, nội dung và deadline |

## 15. Khi nào cần bàn giao khẩn cấp?

Đôi khi người đang giữ vai trò phải rời vị trí đột xuất do sức khỏe, mất kết nối, sự kiện cá nhân hoặc không còn đủ khả năng tiếp tục. Khi đó:

1. Báo ngay cho IC hoặc người điều phối đang hoạt động.
2. Chỉ định người thay thế theo roster và escalation policy.
3. Chia sẻ status ngắn: mục tiêu, tác động, hành động đang chạy, rủi ro và liên kết hồ sơ.
4. Nếu có thể, yêu cầu người nhận xác nhận ownership qua kênh chính thức.
5. Người điều phối cập nhật vai trò và thông báo cho các nhóm.
6. Bổ sung hồ sơ chi tiết sau khi vai trò đã được bảo đảm.

Nếu người đang giữ IC đột ngột mất liên lạc, dùng cơ chế succession đã định trước. Không chờ người đó quay lại mới tiếp tục điều phối. Nếu không có succession plan, báo Duty Manager hoặc cấp quản lý trực theo quy trình khẩn cấp của tổ chức và ghi lại quyết định tạm thời.

## 16. Bài tập tự kiểm tra

**Câu 1.** IC đã điều phối incident liên tục trong thời gian dài và bắt đầu bỏ sót action. Người đó muốn tiếp tục vì nghĩ chỉ mình hiểu toàn bộ bối cảnh. Đội nên làm gì?

**Gợi ý:** Chuẩn bị bàn giao có overlap, cập nhật hồ sơ và chỉ định IC thay thế đủ năng lực. Người cũ có thể cung cấp bối cảnh trong overlap hoặc làm cố vấn nếu phù hợp, sau đó nghỉ theo chính sách. Tri thức cần được chuyển vào hồ sơ chung, không giữ trong trí nhớ một người.

**Câu 2.** Người nhận ca nói đã đọc ticket nhưng chưa hiểu vì sao concurrency bị giới hạn. Có thể xác nhận bàn giao không?

**Gợi ý:** Chưa. Cần giải thích quyết định, bằng chứng, người phê duyệt, phạm vi và điều kiện dừng; người nhận phải read-back và xác nhận hiểu trước khi tiếp nhận hành động liên quan.

**Câu 3.** Một rollback đang chạy khi ca sắp kết thúc. Người thực hiện có nên rời đi ngay sau khi gửi lệnh cho người mới?

**Gợi ý:** Không. Ghi trạng thái job, phạm vi, kết quả, tiêu chí dừng và cách rollback; người mới cần xem lại và xác nhận quyền tiếp tục. Nếu hành động rủi ro cao, tuân thủ kiểm tra chéo và phê duyệt theo runbook.

**Câu 4.** Người đã bàn giao được gọi liên tục trong thời gian nghỉ để giải thích các chi tiết đã có thể ghi vào ticket. Đây có phải cách vận hành tốt?

**Gợi ý:** Không. Bổ sung hồ sơ, xác định người dự phòng và dùng escalation path. Chỉ liên hệ người đang nghỉ trong trường hợp cần thiết theo chính sách, không dùng họ như nguồn tri thức mặc định.

**Câu 5.** Ca mới phát hiện một fact làm thay đổi đánh giá severity. Ai cần được thông báo?

**Gợi ý:** IC hiện tại, các owner có hành động liên quan và Communications Lead nếu ảnh hưởng đến thông điệp hoặc cam kết. Ghi fact, nguồn, thời điểm và quyết định điều chỉnh trong hồ sơ chung.

## 17. Checklist quản lý ca và bàn giao

- [ ] Có roster vai trò, người thay thế và người dự phòng đã xác nhận.
- [ ] Có kế hoạch ca, overlap, thời gian nghỉ và cơ chế gọi hỗ trợ theo policy.
- [ ] Mỗi vai trò quan trọng luôn có một owner tại mọi thời điểm.
- [ ] Người nhận có quyền truy cập, kỹ năng và thẩm quyền cần thiết.
- [ ] Incident summary, impact, status và severity đã được cập nhật.
- [ ] Facts, hypotheses, unknowns và evidence links có thể truy nguyên.
- [ ] Decision log nêu quyết định còn hiệu lực, rationale và stop condition.
- [ ] Action tracker có owner mới, trạng thái và mốc tiếp theo.
- [ ] Mitigation/change đang chạy có trạng thái, rủi ro và phương án hoàn tác.
- [ ] Cam kết truyền thông và Communications Lead được bàn giao.
- [ ] Người nhận read-back và xác nhận tiếp nhận.
- [ ] Thời điểm chuyển quyền được ghi và thông báo trong kênh incident.
- [ ] Người giao được giải phóng khỏi trách nhiệm và có thời gian nghỉ phù hợp.
- [ ] Ca mới biết khi nào cần escalation hoặc gọi người dự phòng.

**Đầu ra của quản lý ca tốt** là một incident tiếp tục được điều phối liền mạch dù người tham gia thay đổi. Người mới có thể tiếp tục từ trạng thái hiện tại, hiểu vì sao các quyết định được đưa ra và biết việc gì cần làm tiếp; người cũ có thể nghỉ ngơi mà không khiến hệ thống phụ thuộc vào sự hiện diện liên tục của họ.
