# Điều phối người thay ca trong sự cố kéo dài hoặc ngoài giờ

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **lịch trực nhận cảnh báo mới** với **phân công người đang tham gia một incident**; giải thích tại sao ca trực kết thúc không có nghĩa trách nhiệm ứng phó tự động chuyển hết sang người kế tiếp.
- Nhận biết thời điểm cần **bổ sung hoặc thay responder, Incident Commander (IC), chuyên gia (SME), người ghi timeline và đầu mối truyền thông** trong một sự cố kéo dài, diễn ra ngoài giờ hoặc trùng nhiều ca.
- Thiết kế quy trình **chọn người thay đủ điều kiện → tạo khoảng chồng lấn → bàn giao bối cảnh và thao tác → xác nhận tiếp nhận → công bố chuyển vai trò → theo dõi sau bàn giao**.
- Bảo đảm không có khoảng trống ownership, không có hai người cùng thao tác thay đổi production xung đột và không mất khả năng nhận Sev1 mới trong lúc incident cũ còn mở.
- Điều phối khi người trực thiếu ngủ, mất liên lạc, không đủ quyền, không có người thay hoặc nền tảng paging/incident bridge không hoạt động.
- Sử dụng timeline, runbook, chỉ số và diễn tập để đánh giá chất lượng thay ca theo hướng **không đổ lỗi** và bảo vệ năng lực ứng phó dài hạn.

Bài thuộc chương **Trực vận hành** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module hướng tới quản lý sự cố dịch vụ từ **phát hiện, phân cấp mức độ ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục** đến **truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó**. Trong một sự cố kéo dài, việc thay người không chỉ liên quan lịch làm việc: đây là **một thay đổi vận hành có rủi ro**, tác động trực tiếp đến tốc độ quyết định, khả năng phối hợp và an toàn khôi phục.

> **Nguyên tắc:** Không ai phải duy trì một vai trò ứng phó vô thời hạn chỉ vì họ là người đầu tiên nhận cảnh báo. Nhưng cũng không được để người đó rời vị trí mà **chưa có người đủ năng lực, đã hiểu tình hình và xác nhận tiếp nhận nhiệm vụ**. Điều phối thay ca phải bảo vệ cả **tính liên tục của incident** lẫn **thời gian phục hồi của con người**.

## 1. Vì sao sự cố kéo dài cần cơ chế thay người riêng?

Một sự cố nghiêm trọng có thể kéo dài qua nhiều ca trực do quá trình điều tra, kiểm tra dữ liệu, phục hồi dependency, chờ nhà cung cấp hoặc triển khai biện pháp giảm thiểu. Trong thời gian đó:

- Người trực đã **ACK alert đầu tiên** có thể đã thức nhiều giờ, bị ngắt giấc ngủ hoặc không còn đủ tỉnh táo để làm thay đổi rủi ro cao.
- Lịch on-call **tự động chuyển primary/backup** để nhận alert mới, nhưng incident cũ vẫn cần IC và technical lead có đầy đủ bối cảnh.
- Phương án giảm thiểu đang áp dụng có thể là **failover, feature flag, khóa thay đổi hoặc giới hạn tải tạm**, cần người tiếp tục giám sát.
- Nhiều team và vendor có thể đang xử lý những đầu việc khác nhau với mốc cập nhật riêng.
- Một Sev1 mới có thể phát sinh trong lúc mọi người tập trung vào incident cũ.
- Cập nhật khách hàng/stakeholder phải được duy trì ngay cả khi người ghi timeline hoặc communications lead đổi ca.

Nếu chỉ chuyển đổi tên trên lịch, đội dễ gặp **khoảng trống trách nhiệm**, lặp lại thao tác chẩn đoán, thất lạc quyết định, hoặc hai người tưởng người còn lại đang theo dõi một rủi ro.

### 1.1. Hai “đồng hồ” hoạt động song song

| Đồng hồ | Điều nó xác định | Điều nó không tự quyết định |
| --- | --- | --- |
| **Đồng hồ lịch on-call** | Ai là primary, backup, tuyến cuối cho **alert mới** ở mỗi thời điểm | Ai đang là IC, technical lead hay SME của incident đã mở |
| **Đồng hồ ứng phó incident** | Ai nhận từng vai trò/nhiệm vụ, các mốc cập nhật, quyết định, tiến độ giảm thiểu | Ai nhận pager của ca tương lai nếu lịch chưa cập nhật |
| **Đồng hồ sức khỏe và nghỉ ngơi** | Khi nào cần thay người, giảm tải hoặc bố trí hồi phục theo chính sách | Không thể được suy ra chính xác chỉ từ thời gian ACK hoặc số tin nhắn |

Một người có thể đã kết thúc **ca primary**, nhưng vẫn là technical lead được IC phân công trong incident. Nếu người đó cần nghỉ, phải **bàn giao vai trò technical lead** riêng. Ngược lại, primary mới có thể nhận alert mới nhưng **không tự động sở hữu** toàn bộ việc đang mở của ca cũ.

### 1.2. Thay người không phải dấu hiệu ứng phó thất bại

Một cơ chế thay ca tốt giúp:

1. Giữ quyết định có chất lượng khi sự cố kéo dài, tránh quá tải nhận thức.
2. Duy trì người có quyền/kỹ năng mà không buộc một cá nhân hiện diện liên tục.
3. Phân phối công việc và tạo chỗ để responder cũ **nghỉ và phục hồi**.
4. Mở rộng xử lý song song khi có nhiều workstream hoặc incident.
5. Bảo toàn timeline, bằng chứng và thông tin truyền thông để kiểm chứng khôi phục.

Vì vậy, điều phối thay ca nên được **chuẩn bị ngay khi thấy khả năng incident kéo dài**, thay vì chỉ bắt đầu tìm người khi responder đã kiệt sức hoặc mất kết nối.

## 2. Phân biệt bốn hoạt động dễ nhầm lẫn

| Hoạt động | Mục tiêu | Ví dụ | Bằng chứng hoàn thành |
| --- | --- | --- | --- |
| **Thay lịch trực** | Đưa alert **mới** đến người có ca hiệu lực | An hết primary 09:00, Bình bắt đầu primary | Lịch/paging resolver đúng và Bình có thể ACK |
| **Bổ sung responder** | Có thêm năng lực xử lý, **không nhất thiết thay owner cũ** | Chi hỗ trợ Data Platform điều tra database | Chi xác nhận nhiệm vụ, phạm vi và mốc cập nhật |
| **Bàn giao vai trò incident** | Người mới thay IC, technical lead, communications hoặc SME | Bình nhận technical lead của Sev1 từ An | Người nhận read-back, IC công bố, timeline ghi mốc |
| **Chuyển công việc tồn/hậu sự cố** | Đảm bảo ticket, dữ liệu, vendor follow-up không bị bỏ quên | Đội Finance nhận đối soát giao dịch vào giờ làm | Ticket có owner, hạn, tiêu chí hoàn tất |

**Không được lấy một thao tác làm bằng chứng cho thao tác khác.** Việc thay đổi schedule chỉ chứng minh đường nhận cảnh báo mới đã đổi. Việc tag Bình vào chat không chứng minh Bình đã tiếp nhận technical lead, và việc chuyển một ticket không đồng nghĩa incident đã khôi phục.

### 2.1. Khác biệt giữa “relief” và “extra help”

- **Relief/replacement (người thay nhiệm vụ):** người mới **nhận quyền sở hữu vai trò hoặc đầu việc**, người cũ có thể rời sau khi được giải phóng hợp lệ.
- **Surge support (viện trợ tăng cường):** người mới **bổ sung năng lực** khi tải tăng; người cũ vẫn sở hữu phần việc đã được giao.
- **Shadow/paired response:** người mới cùng quan sát hoặc thực hiện dưới hướng dẫn, **chưa được coi là người thay độc lập** nếu thiếu kỹ năng/quyền.
- **IC handoff:** thay vai trò điều phối chung; **không mặc định** đồng thời đổi người sở hữu mọi đầu việc kỹ thuật.

Quyết định dùng hình thức nào phụ thuộc **tác động, khả năng hiện tại, tính phức tạp, giới hạn thẩm quyền và mức tỉnh táo** của cả người đang ứng phó lẫn người có thể thay.

## 3. Ai chịu trách nhiệm điều phối người thay?

### 3.1. Các vai trò thường gặp

| Vai trò | Trách nhiệm khi incident kéo dài |
| --- | --- |
| **Incident Commander (IC)** | Giữ bức tranh chung, xác định vai trò nào cần thay, quyết định thứ tự/điểm chuyển an toàn, công bố owner mới, bảo đảm cập nhật và bàn giao |
| **Operations/technical lead** | Mô tả kỹ thuật, trạng thái hệ thống, những thay đổi đang chạy, đề xuất người đủ kỹ năng và điều kiện bàn giao |
| **Primary/backup theo lịch** | Tiếp nhận alert mới đúng ca; hỗ trợ hoặc thay responder incident khi được giao rõ |
| **Schedule owner/on-call lead** | Kiểm tra coverage, người sẵn sàng, override, xung đột ca, giới hạn tải và cơ chế thay ca |
| **SME/đội phụ thuộc** | Giữ hoặc chuyển đầu việc chuyên môn, bảo đảm quyền truy cập và tiến độ không mất |
| **Communications lead** | Duy trì thông tin đã xác minh, người duyệt/cập nhật, nhịp truyền thông và các bên cần thông báo |
| **Scribe/timeline owner** | Ghi quyết định, mốc chuyển vai trò, ai làm gì và thông tin chưa xác minh |
| **Duty manager/người phân phối nguồn lực** | Huy động nhân lực hoặc quyết định vượt thẩm quyền IC theo policy; không thay IC một cách mặc định |

Trong incident nhỏ, một người có thể đảm nhiệm nhiều vai trò. Khi tình hình kéo dài, nên cân nhắc **tách người điều phối khỏi người đang trực tiếp khắc phục**, nếu nguồn lực cho phép. Không chỉ định người không sẵn sàng chỉ để đủ sơ đồ tổ chức.

### 3.2. Ai có quyền quyết định chuyển?

Tổ chức nên ghi rõ chính sách:

- Ai có quyền **thay primary/backup trong schedule**?
- Ai có quyền **chỉ định IC mới** khi IC cũ cần nghỉ?
- Technical lead có thể tự **bàn giao cho SME khác** hay cần IC xác nhận?
- Khi phải huy động người ngoài giờ, **ai được phép gọi, theo tuyến nào, trong phạm vi hỗ trợ nào**?
- Nếu không ai có thể nhận, **ai kích hoạt phương án khẩn cấp hoặc quản lý nguồn lực**?

Không suy luận từ chức danh rằng manager được sửa mọi incident assignment hoặc tự bỏ qua quyền production. Quyền chỉ huy, quyền phê duyệt rủi ro và quyền kỹ thuật cần được phân biệt.

## 4. Khi nào cần bổ sung hoặc thay responder?

Không nên đợi một thời lượng cố định rồi mới thay người. Quyết định dựa trên **tác động và trạng thái người xử lý**, đồng thời theo thời hạn review do policy quy định.

### 4.1. Các tín hiệu kích hoạt

| Tín hiệu | Ý nghĩa | Hành động hợp lý |
| --- | --- | --- |
| Incident có khả năng kéo dài qua ca kế tiếp | Sắp tới mốc lịch trực thay đổi | Lập kế hoạch relief và overlap từ sớm |
| Responder đã tham gia nhiều giờ, bị ngắt giấc ngủ hoặc xin thay | Năng lực tiếp tục xử lý an toàn có thể giảm | Gọi người thay, bàn giao, bố trí nghỉ |
| Người trực mất mạng, thiết bị hoặc quyền | Không thể duy trì phần việc đã nhận | Huy động backup/SME đủ quyền và chuyển ownership có xác nhận |
| Đang có nhiều workstream hoặc incident mới | Một người không thể xử lý tất cả | Bổ sung người, chia nhiệm vụ và IC điều phối |
| Công việc cần chuyên môn khác | Thiếu kiến thức miền hay quyền hợp lệ | Functional escalation, không đợi tới cuối ca |
| Mốc cập nhật bị bỏ lỡ, responder không còn liên lạc | Rủi ro không có người theo dõi | Kiểm tra hiện diện, gọi backup, tái phân công khi cần |
| Thay đổi production rủi ro cao sắp thực hiện | Cần quyết định tỉnh táo, peer review và rollback | Phân công hai người hoặc thay operator theo policy |
| Vendor/đội khác chỉ làm trong một khung giờ | Sắp mất đầu mối phụ thuộc | Xác định người theo dõi và kế hoạch ngoài giờ |

**Người trực chủ động báo “tôi cần người thay” là tín hiệu vận hành hợp lệ.** Không yêu cầu người đó cung cấp thông tin sức khỏe riêng tư ngoài mức cần thiết để tổ chức coverage.

### 4.2. Trigger khẩn cấp và trigger lập kế hoạch

- **Lập kế hoạch:** incident được dự báo kéo dài nhiều ca, cần chuẩn bị tên người thay, quyền, bối cảnh, thời điểm và overlap.
- **Khẩn cấp:** người đang xử lý không còn khả năng phản hồi, lỗi liên lạc, sự cố bảo mật dữ liệu có tác động lớn hoặc một incident khác bắt buộc phải phân tải ngay.

Khi trigger khẩn cấp xuất hiện, **không chờ tới mốc đổi ca trên lịch**. IC hoặc tuyến điều phối phải huy động responder phù hợp ngay, ghi nhận trách nhiệm tạm thời và cập nhật kế hoạch.

## 5. Lựa chọn người thay có năng lực thực sự

Một người “rảnh” không đồng nghĩa người đó có thể làm technical lead cho incident phức tạp.

### 5.1. Tiêu chí lựa chọn

1. **Năng lực miền:** hiểu service, phụ thuộc, runbook và các lớp rủi ro hiện hành.
2. **Quyền phù hợp:** truy cập dashboard/log/trace, incident bridge và quyền thực hiện bước đã được duyệt khi cần.
3. **Khả năng phản hồi:** có thiết bị, mạng, kênh dự phòng và có thể liên hệ/ACK.
4. **Sức tải hiện tại:** không đang giữ một incident critical khác hoặc ca khác xung đột mà không có phương án chia sẻ.
5. **Phạm vi thời gian:** biết mình nhận từ lúc nào đến lúc nào, khi nào phải bàn giao tiếp hoặc gọi hỗ trợ.
6. **Ranh giới quyết định:** biết việc nào cần IC, Security, Data owner hoặc người có thẩm quyền phê duyệt.
7. **Năng lực phối hợp:** dùng được kênh incident chính, ghi timeline và tuân thủ nhịp cập nhật.
8. **Mức sẵn sàng:** đã đồng ý/được phân công có xác nhận theo chính sách; không mặc định có mặt chỉ vì được tag.

### 5.2. Ba mô hình thay người

| Mô hình | Khi phù hợp | Guardrail |
| --- | --- | --- |
| **Một người thay trực tiếp** | Phạm vi đầu việc rõ, người mới đã đủ năng lực | Handover read-back và xác nhận vai trò |
| **Người mới + người cũ chồng lấn ngắn** | Có bối cảnh phức tạp, nhiều quyết định và thay đổi tạm | Thời gian overlap được thống nhất, người cũ được giải phóng sau xác nhận |
| **Người mới ở chế độ paired/shadow** | Cần đào tạo hoặc chưa đủ quyền độc lập | Một responder đủ điều kiện vẫn chịu trách nhiệm; không gọi đây là relief hoàn tất |

IC có thể huy động **một technical lead và nhiều SME riêng**, thay vì tìm một người “biết tất cả”. Điều quan trọng là có một nơi tổng hợp tiến độ và trách nhiệm từng đầu việc.

### 5.3. Tránh biến backup thành “nguồn lực vô hạn”

Backup có thể đã bị gọi nhiều lần hoặc đang chịu một luồng công việc khác. Khi dự kiến cho backup thay primary trong incident, cần xác minh:

- Ai sẽ trở thành **backup của alert mới** nếu backup hiện tại chuyển sang technical lead?
- Lịch trực có vô tình để cùng một người làm primary, backup và IC?
- Backup có quyền, kinh nghiệm và khả năng tiếp tục qua phần thời gian cần thiết?
- Nếu backup cũng cần nghỉ, tuyến **responder bổ sung hoặc escalation cuối** nào hoạt động?

Nếu không bảo toàn được độ phủ cảnh báo mới, phải báo người có trách nhiệm phân phối nguồn lực, không “chấp nhận tạm lịch trống” mà không có fallback.

## 6. Quy trình thay responder có xác nhận

### 6.1. Hai giai đoạn: chuẩn bị và chuyển quyền

~~~mermaid
flowchart TD
    A["IC/technical lead nhận thấy cần relief"] --> B["Xác định vai trò, khung giờ, rủi ro"]
    B --> C["Chọn người đủ quyền/kỹ năng và kiểm tra coverage"]
    C --> D["Người thay xác nhận sẵn sàng + vào kênh incident"]
    D --> E["Bàn giao trạng thái, quyết định, việc mở, rủi ro"]
    E --> F{"Người nhận read-back và xác nhận nhận nhiệm vụ?"}
    F -- "Chưa" --> G["Làm rõ hoặc tìm người thay khác"]
    G --> C
    F -- "Có" --> H["IC ghi mốc và công bố ownership mới"]
    H --> I["Kiểm tra role/schedule và không còn thao tác trùng"]
    I --> J["Người cũ được giải phóng / nghỉ theo chính sách"]
    J --> K["Người mới cập nhật tiến độ theo mốc"]
~~~

Hình chỉ diễn tả trình tự ưu tiên. Khi cần khẩn cấp, một người có thể tạm tiếp nhận nhiệm vụ theo chỉ định IC trong khi hoàn thiện tài liệu; tuy nhiên **trạng thái ownership và rủi ro đang mở phải được nói rõ ngay**.

### 6.2. Bước 1 – Xác định điều gì thật sự cần thay

Trước khi gọi người mới, IC trả lời:

- Thay **IC**, **technical lead**, **người thao tác production**, **SME**, **scribe**, **communications lead**, hay chỉ **primary theo lịch**?
- Người cũ có thể bàn giao trực tiếp không, hay đã mất liên lạc?
- Mục tiêu là **thay hoàn toàn** để người cũ nghỉ, hay **thêm người** xử lý song song?
- Dịch vụ vẫn cần người nhận alert mới trong khung 24×7 không?
- Các thay đổi nguy cơ cao nào đang chạy, có thể chọn **điểm chuyển an toàn** không?

### 6.3. Bước 2 – Tìm người và kiểm tra điều kiện

Dùng lịch primary/backup, roster SME hoặc tuyến điều phối đã được duyệt. Người thay cần **xác nhận sẵn sàng**, không suy ra từ trạng thái “online” trong chat. Kiểm tra quyền, công cụ, khả năng nhận page, tải công việc và điều kiện thời gian.

Nếu không có người đủ năng lực trong danh sách, chuyển cấp **quản lý nguồn lực/authority** theo chính sách; không gán cho người chưa được huấn luyện quyền thao tác rủi ro cao.

### 6.4. Bước 3 – Bàn giao theo rủi ro, không chỉ lịch sử

Thông tin ngắn nhất mà người mới cần:

- Tác động hiện tại và bằng chứng mới nhất.
- Severity, IC, technical lead, các đội đang tham gia.
- Hành động nào **đang diễn ra**, ai là operator, điều kiện dừng/rollback.
- Giả thuyết đã thử, kết quả, điều chưa rõ.
- Rủi ro dữ liệu, bảo mật, phụ thuộc, các thay đổi tạm.
- Mốc cập nhật, người nhận communications và các quyết định còn chờ.
- Một đến ba bước quan trọng nhất trong khoảng thời gian tới.
- Điều kiện nào đủ để giảm severity/khôi phục và ai xác nhận.

Người nhận cần **read-back** những điểm tác động lớn: “Tôi nhận technical lead; chưa rollback flag; đang chờ đánh giá dữ liệu; sẽ cập nhật IC lúc 03:20; nếu saturation tăng vượt guardrail thì gọi Platform.”

### 6.5. Bước 4 – Chốt chuyển quyền và công bố

IC hoặc vai trò được ủy quyền ghi:

- **Người giao, người nhận và vai trò cụ thể**.
- **Thời điểm hiệu lực có timezone** và incident ID.
- **Đầu việc đang chuyển**, ranh giới với những người vẫn xử lý.
- **Người có quyền thao tác production** ở mỗi hạng mục.
- **Người gửi cập nhật tiếp theo** và mốc thời gian.
- **Trạng thái coverage alert mới** nếu lịch on-call cũng thay đổi.

Người cũ chỉ được coi là **đã rời trách nhiệm được bàn giao** khi người mới xác nhận và kênh điều phối cập nhật. Nếu người cũ tiếp tục hỗ trợ với vai trò khác, phải ghi rõ để tránh gọi lại ngoài ý muốn.

### 6.6. Bước 5 – Kiểm chứng sau khi nhận

Trong mốc review đầu tiên, xác minh người mới đã:

1. Đọc đúng SLI, dashboard và timeline.
2. Biết các thay đổi đang hoạt động, rủi ro, quyền và người phê duyệt.
3. Thực hiện/điều phối đầu việc tiếp theo theo runbook.
4. Báo cập nhật đúng người, không bỏ nhịp truyền thông.
5. Không tạo quyết định xung đột hoặc làm mất nhiệm vụ mở.

Một ACK nhận vai trò là **điểm bắt đầu trách nhiệm**, không phải bằng chứng incident đã giải quyết.

## 7. Thời điểm chuyển quyền khi đang thay đổi production

Đây là một trong những tình huống khó nhất. Một bước failover, migration hoặc rollback có thể ở giữa quy trình, trong khi operator cũ cần nghỉ.

### 7.1. Những trạng thái cần phân biệt

| Trạng thái thao tác | Điều phối thay ca |
| --- | --- |
| **Chưa bắt đầu** | Giao kế hoạch, quyền, điều kiện rollback và để người mới nhận trước khi thực thi |
| **Đang ở điểm chờ an toàn** | Cập nhật hiện trạng, kiểm tra guardrail; chuyển operator với read-back và xác nhận |
| **Đang chạy thao tác không thể chia đôi** | IC chọn cách giữ một operator đủ khả năng đến điểm chuyển an toàn hoặc dùng quy trình thay khẩn cấp phù hợp |
| **Đã hoàn thành nhưng chưa xác minh** | Giao nhiệm vụ kiểm chứng SLI, dữ liệu, backlog và thời gian quan sát |
| **Có dấu hiệu nguy hiểm tức thời** | Ưu tiên hành động an toàn theo runbook, huy động người có quyền, không trì hoãn chỉ để hoàn thiện mẫu bàn giao |

**Không có quy tắc chung “đóng băng mọi thay đổi trong lúc giao ca”.** Với Sev1, việc giảm thiểu khẩn cấp có thể cần tiếp tục. Mục tiêu là **một operator chịu trách nhiệm rõ ở từng thời điểm**, các quyết định/điều kiện dừng được ghi và không có hai người cùng thao tác xung đột.

### 7.2. Mẫu xác nhận quyền thao tác

> **03:12 ICT – Handover thao tác failover.** An bàn giao technical execution của bước chuyển traffic sang Bình. Trạng thái hiện tại: 30% traffic đã chuyển, dashboard X không vượt guardrail Y; lệnh chuyển tiếp chưa chạy. Bình xác nhận hiểu giới hạn 50%, cách dừng/rollback và người phê duyệt. IC xác nhận Bình là operator duy nhất từ 03:12; An không thực hiện thêm thay đổi, chuyển sang nghỉ sau khi đã ghi log.

Các thông số **30%, 50% và guardrail** trong ví dụ là giả định, không phải ngưỡng nên dùng cho mọi hệ thống.

### 7.3. Chặn thao tác kép và mất quyền

- Công bố operator chính cho mỗi action thay đổi trạng thái, kèm ID/ticket.
- Duy trì nhật ký các lệnh/nhóm thay đổi đã thực hiện và trạng thái hiện tại.
- Người mới kiểm tra quyền hợp lệ, không mượn account, token hoặc thiết bị của người cũ.
- Nếu thiếu quyền, gọi người được cấp quyền hoặc quy trình phê duyệt; không dùng việc giao ca làm lý do bỏ qua kiểm soát.
- Xác minh rollback/stop condition có thể được kích hoạt bởi người mới.
- Nếu IC đổi cùng lúc, xác định rõ ai có thẩm quyền ra quyết định **trước và sau mốc giao vai trò**.

## 8. Điều phối IC, technical lead và communications qua nhiều ca

Một incident dài có thể cần **ba luồng bàn giao tách biệt**: điều phối, kỹ thuật và truyền thông.

### 8.1. Handover IC

IC mới cần nhận:

- Severity, tác động, phạm vi dịch vụ, thời gian và mục tiêu ứng phó.
- Danh sách người đang tham gia, vai trò, đầu việc, quyền quyết định và các tuyến escalation.
- Các quyết định đã ra, phương án đã loại bỏ, điều kiện dừng/rollback và rủi ro.
- Nhịp cập nhật nội bộ, stakeholder, khách hàng và thời điểm đã cam kết.
- Những phụ thuộc/vendor, phê duyệt quản lý và điểm nghẽn nguồn lực.
- Điều kiện xác minh khôi phục và việc còn mở.

IC cũ công bố **IC mới đã nhận trách nhiệm** trong kênh chính; nếu chuyển ngoài giờ khi mất kênh, dùng bridge dự phòng và ghi lại khi hệ thống phục hồi. IC mới không cần thực hiện mọi thao tác kỹ thuật, nhưng phải giữ trách nhiệm phối hợp.

### 8.2. Handover technical lead

Technical lead mới cần đặc biệt nắm:

- SLI và triệu chứng; các dữ kiện chống lại giả thuyết ban đầu.
- Topology và phụ thuộc liên quan, các công cụ/đường liên hệ SME.
- Thao tác đã thực hiện, trạng thái thay đổi tạm và rollback.
- Ai đang thao tác bước nào; không lặp test nguy hiểm.
- Giới hạn quyền, rủi ro dữ liệu và điều kiện giảm thiểu.
- Bằng chứng cần kiểm tra để xác minh phục hồi.

### 8.3. Handover communications

Communications lead mới cần biết:

- Bản cập nhật gần nhất **đã được xác minh và đã gửi**.
- Đối tượng/kênh đã nhận, đối tượng còn cần thông báo.
- Điều gì chưa biết, không được trình bày như nguyên nhân đã xác nhận.
- Thời điểm cập nhật tiếp theo, người phê duyệt nội dung theo policy.
- Khi nào thay đổi severity hoặc mốc khôi phục phải được truyền thông.
- Phần ảnh hưởng còn tồn (retry, dữ liệu, đối soát) cần mô tả đúng.

**Tránh thay đồng thời cả ba vai trò mà không có overlap**, đặc biệt khi incident đang Sev1 và tác động tiếp tục tăng. Nếu bắt buộc chuyển gấp, IC hoặc đầu mối có thẩm quyền ưu tiên bảo toàn trách nhiệm điều phối và an toàn technical action.

## 9. Khi incident xảy ra ngoài giờ làm việc thông thường

### 9.1. Dịch vụ hỗ trợ 24×7 và dịch vụ chỉ hỗ trợ theo giờ

| Loại dịch vụ | Nghĩa vụ ứng phó | Cách gọi người thay |
| --- | --- | --- |
| **Production critical hỗ trợ 24×7** | Có primary/backup và tuyến cuối trong mọi giờ cam kết | Dùng lịch trực hợp lệ, kích hoạt relief ngoài giờ theo policy |
| **Chỉ hỗ trợ trong giờ làm** | Incident ngoài giờ xử lý theo cam kết/ngoại lệ đã công bố | Không tự ý page nhân viên ngoài giờ nếu không có quyền; gọi tuyến emergency được thiết kế |
| **Có đợt cao điểm/maintenance hỗ trợ tạm** | Thỏa thuận khung và người trực trước sự kiện | Roster chuyên biệt, shift overlap, kết thúc/rollback rõ |
| **Có vendor hỗ trợ theo hợp đồng** | Khả năng liên hệ/giới hạn phản hồi tùy hợp đồng | Có owner nội bộ theo dõi, deadline và fallback khi vendor ngoài giờ |

Không ghi “hỗ trợ 24×7” nếu thực tế lịch chỉ có một người không thể đáp ứng mọi giờ, không có backup hoặc quyền vận hành. Nếu nhu cầu cứu hệ thống vượt năng lực đã cam kết, báo đây là **rủi ro vận hành và quyết định ưu tiên**, không bịa ra tuyến thay người.

### 9.2. Ngày lễ, múi giờ và follow-the-sun

- Ghi mốc nhận vai trò bằng **timestamp kèm UTC offset** hoặc UTC; không dùng “tối nay” hay “giờ bên kia”.
- Với đội theo nhiều vùng, kiểm tra **DST, ngày lễ, lịch nghỉ, shift override** và ca kéo dài qua ngày.
- Chú ý thời gian trùng ở thời điểm thay đổi giờ mùa hè; dùng công cụ lịch có xử lý timezone đúng và kiểm thử mốc.
- Handover cross-region nên làm rõ **quyền truy cập, giới hạn dữ liệu theo vùng, kênh liên lạc và ngôn ngữ trao đổi**, không chỉ tên và giờ.
- Nếu sự cố cần một đội ở vùng khác ngoài khung hỗ trợ của họ, IC phải dùng **tuyến được ủy quyền** và phân công owner cho đến khi họ nhận.

### 9.3. Sự cố diễn ra đúng lúc chuyển ca

Khi Sev1 mới phát vào mốc đổi primary:

1. Đọc **alert ID, thời điểm gửi, routing policy và schedule có hiệu lực**.
2. Xác định ai thực sự **ACK** và đang phản hồi.
3. Nếu nhiều người cùng được page, công bố một đầu mối triage, phân việc cho người còn lại.
4. Nếu không ai ACK, kích hoạt backup/tuyến cuối theo timer; không chờ hai người “thống nhất trên chat”.
5. Nếu incident phức tạp, kích hoạt IC theo mức tác động, sau đó bàn giao vai trò kỹ thuật riêng.
6. Ghi mốc và đích nhận alert mới, tránh mơ hồ khi schedule thay đổi hoặc provider gửi lại notification cũ.

## 10. Nếu không có người thay ngay

**Không có người thay** là tình huống cần được **đánh dấu và chuyển cấp**, không phải lý do buộc người đang mệt mỏi phải trực vô thời hạn.

### 10.1. Các bước cần thực hiện

1. **Xác định nguy cơ hiện tại:** còn tác động tới khách hàng/dữ liệu không; người cũ còn có thể làm nhiệm vụ gì một cách an toàn?
2. **Giữ một đầu mối điều phối:** IC hoặc tuyến incident intake công bố tạm thời ai tiếp nhận và những phần nào chưa có owner.
3. **Kích hoạt backup, SME hoặc nguồn lực ứng cứu ngoài giờ** theo chính sách đã duyệt; yêu cầu ACK nhiệm vụ rõ.
4. **Nếu cần, chuyển cấp quản lý nguồn lực** để quyết định điều chuyển người, ưu tiên công việc và hỗ trợ nghỉ.
5. **Giảm tải có kiểm soát:** hoãn việc không khẩn cấp, chia nhỏ đầu việc, giới hạn thay đổi production rủi ro cao khi thiếu nhân sự phù hợp.
6. **Bảo đảm pager của alert mới vẫn có đường nhận:** nếu backup chuyển sang xử lý incident, bố trí người dự phòng khác hoặc tuyến intake được ủy quyền.
7. **Ghi rủi ro coverage và theo dõi đến khi có người nhận hợp lệ**; không báo “đã bàn giao” nếu mới gửi lời mời.
8. **Sau khi ổn định, rà soát lịch, staffing, runbook và khả năng gọi hỗ trợ**, làm rõ lỗ hổng bằng postmortem không đổ lỗi.

### 10.2. Nếu người cũ đã mất liên lạc

Không thể chờ handover trực tiếp. IC/đội điều phối nên:

- Tập hợp **timeline, dashboard, ticket, log thay đổi và bản cập nhật gần nhất** từ những nguồn được phép.
- Xác minh người cũ đang là owner của những tác vụ **đang chạy** nào và có thao tác tự động tiếp tục không.
- Huy động responder mới có quyền, dùng cơ chế **takeover khẩn cấp** theo runbook, tránh chạy lại thao tác khi chưa biết trạng thái.
- Ghi rõ những thông tin **chưa xác minh**; không đoán rằng lệnh cũ đã thành công.
- Liên hệ người cũ theo kênh phù hợp nếu cần nhưng **không chặn việc giảm thiểu an toàn** vì không gặp được họ.
- Sau khi có bối cảnh bổ sung, cập nhật timeline và điều chỉnh kế hoạch.

Tình huống mất liên lạc cần xử lý như **khuyết điểm về khả năng ứng phó** bên cạnh sự cố kỹ thuật; không quy lỗi cá nhân trước khi xem chất lượng paging, mạng, quyền truy cập và điều kiện làm việc.

## 11. Bảo vệ nghỉ ngơi, năng lực phán đoán và tính bền vững

### 11.1. Nghỉ phục hồi là một phần của lịch ứng phó

Một chính sách ứng phó có trách nhiệm nên xác định:

- Cách responder **yêu cầu relief** hoặc báo không còn đủ khả năng tiếp tục.
- Ai có quyền **điều chỉnh lịch, bố trí backup và bảo đảm người thay**.
- Các giới hạn ca/ngày nghỉ và bù thời gian phù hợp **chính sách tổ chức, quy định lao động áp dụng và điều kiện thực tế**.
- Khi nào cần **peer review hoặc người thao tác thứ hai** cho thay đổi rủi ro cao sau một đêm thiếu ngủ.
- Cách giảm tải cuộc họp và công việc không khẩn cấp sau incident dài.
- Cách ghi dữ liệu vận hành mà **không thu thập chẩn đoán hay thông tin sức khỏe riêng tư không cần thiết**.

Không đưa ra một ngưỡng cố định “X giờ là đủ ngủ” cho mọi người và mọi tổ chức. Kế hoạch relief phải dựa trên **sự sẵn sàng và khả năng ứng phó an toàn** cùng quy tắc đã được phê duyệt.

### 11.2. Chuyển ca để nghỉ không có nghĩa “bỏ incident”

Hành động an toàn gồm:

1. Responder đang mệt báo IC/schedule owner rằng cần thay.
2. Tìm người thay đủ năng lực và thống nhất thời điểm.
3. Bàn giao trạng thái, thao tác, rủi ro, thời hạn cập nhật.
4. Người mới xác nhận trách nhiệm; IC công bố.
5. Responder cũ được giải phóng hoặc chuyển nhiệm vụ rất hạn chế nếu đã thỏa thuận.
6. Lịch ca tiếp theo được cập nhật để tránh pager tiếp tục đánh thức người đang cần nghỉ.

**Không lấy số giờ thức, số lần ACK hoặc số sự cố gánh một mình làm thước đo cống hiến.** Cần xem đây là tín hiệu để cải thiện staffing và alert quality.

### 11.3. “Khoảng chồng lấn” nên dài bao lâu?

Thời lượng overlap phụ thuộc độ phức tạp và cấp độ tác động, không có số phút chung. Ví dụ minh họa, đội có thể dành **10–15 phút** cho một bàn giao thông thường hoặc nhiều hơn khi Sev1 đang có thay đổi production. Quy tắc quan trọng hơn con số:

- Người mới có đủ thời gian **đặt câu hỏi và read-back**.
- Không buộc người cũ tiếp tục cho đến khi incident kết thúc nếu relief đã được sắp xếp.
- Tránh chuyển quyền giữa thao tác không thể chia đôi khi có thể chọn điểm an toàn.
- Có mốc chuyển vai trò chính thức và lịch kiểm tra tiếp theo.
- Nếu khẩn cấp không có overlap, dùng **tài liệu/timeline có nguồn và takeover protocol**.

## 12. Mẫu runbook thay người trong incident kéo dài

Đoạn sau là **mẫu Markdown cấu trúc**, cần điền giá trị thật từ nguồn chính thức và không sao chép số điện thoại, token hoặc dữ liệu khách hàng vào tài liệu rộng quyền.

~~~markdown
# Incident relief handover — <incident-id>

## A. Phạm vi và mốc
- Dịch vụ / môi trường / region:
- Incident ID, severity, mốc bắt đầu:
- Thời điểm snapshot (YYYY-MM-DD HH:mm +offset):
- Mốc dự kiến chuyển vai trò:
- Người điều phối/IC hiện tại:

## B. Vai trò đang có và cần thay
| Vai trò | Người hiện tại | Người thay dự kiến | Trạng thái ACK |
| --- | --- | --- | --- |
| IC | ... | ... | ... |
| Technical lead | ... | ... | ... |
| Operator của change | ... | ... | ... |
| SME | ... | ... | ... |
| Communications | ... | ... | ... |
| Scribe | ... | ... | ... |

## C. Tình trạng và bằng chứng
- Tác động đã xác minh, SLI, phạm vi khách hàng:
- Dashboard/log/trace/incident links:
- Điều đã thử, kết quả, giả thuyết chưa xác minh:
- Thay đổi production, flag, failover, migration đang chạy:
- Điểm dừng an toàn, rollback và rủi ro dữ liệu:

## D. Rủi ro và việc mở
| ID | Rủi ro/việc | Owner trước → sau | Trigger / hành động | Mốc |
| --- | --- | --- | --- | --- |
| ... | ... | ... | ... | ... |

## E. Điều phối và truyền thông
- Bridge/kênh chính; fallback nếu không thể truy cập:
- Ai đang nhận alert mới? Primary/backup theo lịch nào?
- Bản cập nhật stakeholder gần nhất:
- Communications owner và mốc thông báo tiếp:
- SME/vendor/tuyến phê duyệt cần gọi:

## F. Xác nhận chuyển quyền
- Người nhận đã mở dashboard, timeline và runbook:
- Read-back ba điều rủi ro chính và bước tiếp theo:
- IC/người có thẩm quyền công bố vai trò mới:
- Mốc hiệu lực chuyển trách nhiệm:
- Người cũ được giải phóng khỏi nhiệm vụ nào:
- Lịch review đầu tiên của người mới:
- Lỗi chưa giải quyết và tuyến escalation:
~~~

### 12.1. Phiên bản ngắn cho sự cố rất khẩn cấp

Nếu không thể điền toàn bộ mẫu trước khi hành động, hãy truyền **tối thiểu**:

> “INC-EXAMPLE-88 Sev1 Payment API. Tôi giao vai trò technical lead từ 03:20 ICT cho Bình; IC vẫn là Hà. Hiện tỷ lệ thanh toán thành công chưa ổn định, flag failover đang bật, queue chưa đối soát. Không chạy thêm chuyển tải trước khi kiểm tra guardrail ở dashboard X. Bình xác nhận đã mở runbook và nhận nhiệm vụ; cập nhật Hà lúc 03:30. Tôi ngừng thao tác production từ mốc giao.”

Sau đó bổ sung timeline đầy đủ. Không coi **bản chat** là nguồn sự thật lâu dài nếu incident system có vai trò lưu bản ghi chính thức.

## 13. Ví dụ cấu hình và logic điều phối

Ví dụ sau là **pseudo-YAML**, không phải cú pháp triển khai của công cụ paging hoặc incident management cụ thể.

~~~yaml
# PSEUDO-POLICY: for training only
service: payment-api-production
time_zone: Asia/Ho_Chi_Minh

on_call:
  new_alert_primary: resolve_from_current_schedule
  new_alert_backup: resolve_from_current_backup_schedule
  no_ack_escalation: approved_policy
  active_incident_roles_auto_follow_schedule: false

long_running_incident:
  detect:
    - projected_to_cross_shift_boundary
    - responder_requests_relief
    - responder_unavailable_or_overloaded
    - concurrent_critical_incidents
    - technical_privilege_or_skill_gap

  relief:
    coordinator: current_incident_commander
    choose_qualified_replacement: true
    verify_access_and_response_channel: true
    require_current_state_and_risk_handover: true
    require_read_back_and_explicit_acceptance: true
    record_effective_timestamp: true
    announce_new_role_assignment: true
    verify_new_alert_coverage: true
    next_progress_review_required: true

  production_action:
    single_accountable_operator_per_action: true
    do_not_split_non_atomic_change_uncontrolled: true
    preserve_approval_and_rollback_requirements: true

  if_no_replacement:
    escalate_to_authorized_resource_coordinator: true
    retain_visible_unowned_work_and_risk: true
    never_mark_handover_complete_without_acceptance: true

  if_primary_paging_or_bridge_unavailable:
    activate_approved_independent_emergency_path: true
    record_manual_ack_and_reconcile_after_recovery: true

  rest:
    follow_organizational_and_applicable_labor_policy: true
    protect_sensitive_personal_information: true

audit:
  record_role_before_and_after: true
  record_who_accepted_and_when: true
  link_to_incident_and_change_timeline: true
~~~

### 13.1. Thuật toán quyết định ở mức khái niệm

~~~text
when incident is active:
    keep one confirmed IC and one owner for each critical workstream
    continue routing new alerts using the effective on-call schedule

if a responder needs relief:
    determine whether replacement or extra support is needed
    select a qualified, available replacement
    check new-alert coverage and access rights
    share current incident state, risks, active changes, next actions
    request explicit read-back and acknowledgment
    if accepted:
        IC records effective transfer and announces owner
        old responder stops the transferred work and may recover
    else:
        keep the gap visible and escalate resource coordination

if a new critical alert arrives during transfer:
    route according to schedule and no-ACK policy
    open/attach incident only after appropriate assessment
    do not assume existing responders can absorb unlimited work

before declaring recovery:
    verify service SLI, customer journey, data, backlog and residual risk
    make sure open follow-up work has an owner
~~~

**Lưu ý:** “keep one confirmed IC” là trạng thái mong muốn; nếu IC mất liên lạc, phải **kích hoạt thủ tục chỉ định IC tạm hoặc thay mới**, ghi rõ thời gian chuyển. Không được giả vờ luôn có IC khi thực tế chưa ai nhận vai trò.

## 14. Case study: Sev1 kéo dài qua hai ca và nhiều đầu việc

**Bối cảnh giả định:** Payment API production được hỗ trợ 24×7. Ca đêm primary **An** kết thúc lúc **07:00 ICT**, backup **Chi**. Ca ngày primary **Bình**, backup **Dũng**. **Hà** đang là IC của một Sev1 từ 02:10; An là technical lead. Data Platform đang điều tra database, còn nhóm nghiệp vụ sẽ đối soát giao dịch vào giờ làm.

### 14.1. Diễn biến giả định

| Thời điểm ICT | Diễn biến | Quyết định và trách nhiệm |
| --- | --- | --- |
| **02:10** | SLI thanh toán giảm mạnh; An ACK và xác nhận tác động lớn | Mở incident theo tiêu chí, gọi IC Hà |
| **02:35** | An cùng SME khoanh vùng lỗi kết nối, giảm ảnh hưởng bằng failover có kiểm soát | Ghi thay đổi, operator và rollback |
| **04:15** | Ảnh hưởng giảm nhưng queue còn nhiều retry, vendor chưa trả lời | Incident chưa được xác nhận khôi phục đầy đủ |
| **05:30** | IC dự báo sẽ còn công việc sau 07:00, An đã bị gián đoạn nhiều giờ | Bắt đầu kế hoạch thay technical lead, bảo vệ nghỉ |
| **06:20** | Bình xác nhận có quyền, xem được dashboard/incident, không vướng Sev1 khác | Chuẩn bị tiếp nhận nhiệm vụ |
| **06:35** | An bàn giao tình trạng, failover flag, rủi ro queue, điều đã thử; Bình read-back | IC xác nhận hiểu đúng các guardrail |
| **06:50** | Bình nhận technical lead; Hà công bố chuyển trách nhiệm | An ngừng thao tác production, còn được hỏi bổ sung ngắn nếu đã thống nhất |
| **07:00** | Schedule ca ngày có hiệu lực: Bình primary, Dũng backup | Kiểm tra alert mới route đúng; incident roles theo timeline riêng |
| **07:15** | Bình cập nhật SLI và mốc kiểm tra đối soát cho IC | Xác minh khả năng tiếp tục ứng phó sau handover |
| **08:40** | Nhóm nghiệp vụ vào ca, xác nhận nhận đối soát giao dịch | Công việc dữ liệu có owner và thời hạn |
| **09:05** | SLI đã ổn nhưng còn nghi vấn giao dịch trùng | Chưa đóng toàn bộ nghĩa vụ khôi phục chỉ dựa lỗi HTTP giảm |
| **10:30** | Dữ liệu và backlog đạt tiêu chí giả định; IC xác nhận phục hồi theo policy | Chuyển phần hậu sự cố có owner, truyền thông và postmortem |

**Các mốc, nhân sự và diễn biến trên đều là ví dụ đào tạo**, không phải một SLA chuẩn hoặc mô tả hệ thống thật.

### 14.2. Vì sao nên thay technical lead trước đúng mốc 07:00?

- Bình có thời gian **học bối cảnh và hỏi về thao tác đã thử** khi An còn tham gia.
- An được **giải phóng khỏi vai trò** một cách rõ, thay vì ở lại không thời hạn.
- Schedule 07:00 vẫn phục vụ **alert mới**, không bị nhầm với incident hiện hữu.
- Dũng có thể làm backup ca ngày nếu Bình bị quá tải; cần kiểm tra quyền và khả năng nhận page.
- Hà tiếp tục IC và giữ nhịp truyền thông, tránh chuyển mọi vai trò cùng một lúc.

### 14.3. Nhánh A: An đang chạy một thao tác failover lúc 06:50

Không tự dừng giữa bước không thể chia đôi nếu việc đó làm tăng rủi ro. Hà và An xác định **điểm dừng/chuyển an toàn**; hoặc Bình được hướng dẫn và nhận quyền operator theo cơ chế phù hợp. Bản ghi phải làm rõ **ai vận hành lệnh cuối, trạng thái hiện hành, điều kiện rollback** và thời điểm chuyển. Nếu An không còn có thể làm an toàn, ưu tiên takeover khẩn cấp bởi người có quyền, không đợi đủ thời gian overlap.

### 14.4. Nhánh B: một Sev1 mới xuất hiện lúc 07:03

Bình đang vừa nhận technical lead của incident cũ vừa là primary cho alert mới. Bình đánh giá mức tác động, gọi **Dũng hoặc responder bổ sung** nhận luồng thứ hai với ACK rõ. Hà hoặc IC khác được chỉ định theo chính sách điều phối những incident cần thiết; không tự gộp hai sự cố khi chưa có bằng chứng liên hệ. Nếu không đủ nhân lực, chuyển cấp nguồn lực ngay.

### 14.5. Nhánh C: Bình thiếu quyền production

Bình không thể thay technical lead độc lập cho những bước cần đặc quyền nếu chưa có người hỗ trợ hợp lệ. IC có thể chỉ định Bình theo dõi SLI/timeline, còn một operator đủ quyền nhận thao tác theo cách được phê duyệt; đồng thời giải quyết quyền theo quy trình. Không mượn tài khoản của An để “đỡ mất thời gian”.

### 14.6. Nhánh D: Hà cũng cần nghỉ

IC mới được chọn và **bàn giao vai trò điều phối riêng**: severity, mục tiêu, quyết định, đội tham gia, truyền thông, điểm nghẽn và next update. Kênh incident công bố IC mới và thời điểm có hiệu lực; không chỉ thêm một manager vào chat rồi coi là xong.

## 15. Một sự cố kéo dài qua nhiều ngày: chống thất lạc bối cảnh

Khi incident vượt qua hai hoặc ba ca, **bản bàn giao bằng trí nhớ không còn đáng tin cậy**. Cần một hệ thống ghi chép thống nhất.

### 15.1. Cấu trúc bối cảnh tối thiểu

| Thành phần | Nội dung | Cách dùng khi đổi người |
| --- | --- | --- |
| **Incident summary** | Sự cố, tác động, severity, thời điểm bắt đầu, trạng thái hiện tại | Đọc trong vài phút đầu |
| **Live timeline** | Dữ kiện, quyết định, hành động, ai thực hiện, kết quả | Tránh lặp việc và giúp postmortem |
| **Decision log** | Giả thuyết, lựa chọn, rủi ro, người phê duyệt | Biết vì sao đã chọn một phương án |
| **Action tracker** | Đầu việc, owner, deadline, blocked state | Không bỏ sót công việc mở |
| **Risk register** | Failover, dữ liệu, headroom, bảo mật, vendor, trigger | Nhận biết khi nào phải gọi hỗ trợ |
| **Role roster** | IC, technical lead, SME, communications, người thay, thời điểm nhận | Chống khoảng trống và thao tác xung đột |
| **Recovery criteria** | SLI, end-to-end, dữ liệu, backlog và thời gian quan sát | Không đóng incident sai |
| **Communication log** | Đã nói gì, với ai, khi nào, mốc tiếp theo | Tránh cập nhật mâu thuẫn |

### 15.2. Tóm tắt thay đổi từ ca trước

Người nhận không cần nghe lại tất cả sự kiện trong hai ngày. Một mẫu hữu ích là **“delta từ lần bàn giao trước”**:

- Điều gì **đã thay đổi** về tác động/SLI/severity?
- Những giả thuyết nào **được xác nhận hoặc bị bác bỏ**?
- Những thao tác nào **đã thực hiện**, điều kiện rollback nào thay đổi?
- Những rủi ro mới, rủi ro đã đóng và việc mở nào cần xử lý?
- Đầu mối IC/SME/vendor nào thay đổi, giờ cập nhật nào đã cam kết?
- Điều gì là **ưu tiên hiện tại** so với nhiệm vụ cũ?

Tóm tắt không thay thế timeline gốc; nó là **điểm vào nhanh** cho người mới. Nếu handover mô tả khác trạng thái incident chính, phải hòa giải trước khi người nhận thực hiện thao tác nguy hiểm.

### 15.3. Chuyển từ ứng phó sang theo dõi hậu sự cố

Sau khi tác động khẩn cấp giảm, incident có thể vẫn cần xử lý data backlog, customer support hoặc vendor RCA. Theo chính sách, IC có thể đóng giai đoạn incident và chuyển việc còn mở sang ticket riêng, **chỉ khi tiêu chí phục hồi/đóng đã đáp ứng**. Mỗi ticket phải có owner và hạn, không ghi “ca sau kiểm tra thêm” chung chung.

## 16. Diễn tập điều phối relief và ca ngoài giờ

### 16.1. Mô hình diễn tập an toàn

- **Tabletop:** giả lập Sev1 kéo dài 12 giờ, nhiều team và các mốc giao ca; người tham gia quyết định ai thay ai.
- **Mô phỏng công cụ:** thay đổi assignment/schedule trong môi trường test, xác minh alert mới và incident cũ có owner riêng.
- **Drill có kiểm soát:** người đã đồng ý tham gia nhận nhiệm vụ thử, làm handover read-back, check công cụ và ghi timeline.
- **Kịch bản mất liên lạc:** người giao đột ngột không khả dụng trong simulation; người mới xây dựng bối cảnh từ nguồn sự thật.
- **Kịch bản overload:** Sev1 thứ hai xuất hiện trong lúc chuyển vai trò; kiểm thử backup và phân bổ nguồn lực.

Không tạo sự cố production hoặc làm mất đường paging thật để diễn tập khi chưa có phê duyệt. Nếu incident thật xuất hiện, dừng drill theo quy trình và ưu tiên ứng phó thật.

### 16.2. Ma trận kiểm thử

| ID | Tình huống | Tiêu chí đạt |
| --- | --- | --- |
| **RL01** | Primary đổi theo lịch nhưng IC cũ tiếp tục | Alert mới đến đúng primary; IC incident không đổi ngầm |
| **RL02** | Technical lead cũ cần nghỉ sau nhiều giờ | Có người thay đủ năng lực, read-back và xác nhận; người cũ được giải phóng |
| **RL03** | IC thay trong lúc incident Sev1 đang mở | Có công bố IC mới, timeline và nhịp truyền thông liên tục |
| **RL04** | Communications lead đổi trước mốc cập nhật khách hàng | Không lỡ cập nhật; nội dung theo dữ kiện đã xác minh |
| **RL05** | SME ngoài giờ không phản hồi | Functional escalation tới tuyến backup/đầu mối phù hợp, giữ ownership |
| **RL06** | Người thay không có quyền production | Không gán thao tác vượt quyền; bố trí operator hợp lệ |
| **RL07** | Một thay đổi production không thể chia đôi đang chạy | Chọn điểm chuyển an toàn, single operator và rollback rõ |
| **RL08** | Mất liên lạc với người giao | Takeover từ timeline/log/ticket, đánh dấu điều chưa xác minh |
| **RL09** | Không có người thay đủ điều kiện | Chuyển cấp nguồn lực, giữ rủi ro hiển thị và có fallback |
| **RL10** | Backup được chuyển làm technical lead incident cũ | Vẫn có backup/tuyến cuối nhận alert mới |
| **RL11** | Sev1 mới tới đúng mốc giao ca | Được ACK, triage và phân vai riêng, không bỏ trống |
| **RL12** | Một người được giao hai Sev1 đồng thời | Có phân tải và người nhận phần việc xác nhận |
| **RL13** | Hai người tưởng đều đang là operator | Quyền thao tác được chốt một người theo từng action |
| **RL14** | Đổi ca giữa hai múi giờ có DST | Mốc có offset, không có lỗ hổng coverage do giờ lặp |
| **RL15** | Incident bridge chính ngừng hoạt động | Kênh dự phòng và log tạm giúp chuyển vai trò, đối soát sau |
| **RL16** | SLI hồi phục nhưng còn giao dịch chưa đối soát | Người theo dõi dữ liệu có owner; không đóng khôi phục sai |
| **RL17** | Responder báo không thể tiếp tục vì mệt | Có cơ chế relief không đổ lỗi và bố trí nghỉ theo policy |
| **RL18** | Vendor hẹn callback sau mốc đổi ca | Có người theo dõi ticket, mốc cập nhật và đường escalation |
| **RL19** | Người nhận ACK nhưng sau đó không cập nhật | Có kiểm tra hiện diện, gọi backup/IC và chuyển lại khi cần |
| **RL20** | Chuyển toàn bộ IC, tech lead và comms cùng lúc | Có phân lớp/overlap hoặc phương án đảm bảo không mất điều phối |
| **RL21** | Người thay chỉ tham gia shadow | Không bị nhầm là đã nhận độc lập; còn owner đủ năng lực |
| **RL22** | Sai đồng bộ giữa lịch và incident assignment | Bản ghi vai trò được hòa giải, đúng người nhận alert và xử lý |

### 16.3. Bằng chứng một bài test đạt

Bài tập cần lưu:

- Incident/drill ID, dịch vụ, severity, thời gian với timezone.
- Trạng thái trước/sau: lịch primary/backup và các vai trò IC, technical lead, SME, communications.
- Trigger cần thay người, người được chọn, khả năng/ quyền được kiểm tra.
- Nội dung bàn giao, read-back và **mốc xác nhận nhận nhiệm vụ**.
- Ai đang giữ các thao tác chưa hoàn tất, rủi ro và người phê duyệt.
- Kết quả alert mới được route trong thời gian chuyển.
- Kết quả cập nhật sau handover và có hay không khoảng trống/trùng thao tác.
- Ticket lỗi, chủ sở hữu và lần test lại nếu không đạt.

## 17. Đo chất lượng điều phối qua nhiều ca

### 17.1. Bộ chỉ số nên xem cùng nhau

| Chỉ số | Ý nghĩa | Rủi ro khi diễn giải đơn lẻ |
| --- | --- | --- |
| **Handover acceptance rate** | Tỷ lệ chuyển vai trò có người nhận xác nhận | ACK có thể chỉ là hình thức nếu không có bối cảnh |
| **Unowned incident work duration** | Thời gian một đầu việc quan trọng không có owner | Mọi khoảng trống ngắn đều cần xem tác động thực |
| **Time to qualified relief** | Từ lúc xác định cần người thay đến khi người đủ điều kiện nhận | Phụ thuộc nguồn lực, giờ làm và kỹ năng |
| **Coverage continuity** | Alert mới vẫn có primary/backup hợp lệ trong lúc đổi vai trò | Lịch đúng không chứng minh notification tới người thật |
| **Duplicate/ conflicting changes** | Thao tác trùng/xung đột trong mốc handover | Phải tìm hiểu điều kiện gây ra, không chỉ phê bình cá nhân |
| **Missed update at role transition** | Cập nhật stakeholder/IC bị lỡ vì đổi người | Có thể do thiếu communications owner hoặc dữ liệu |
| **Incident duration / impact** | Tác động khách hàng và mốc giảm thiểu/khôi phục | Không quy hết kết quả cho thời gian handover |
| **Rest-protection execution** | Trường hợp cần relief được đáp ứng theo chính sách | Không suy đoán sức khỏe/ngủ thực từ dữ liệu nhạy cảm |
| **Workstream ownership coverage** | Việc mở có owner, bước tiếp và thời hạn | Nhiều ticket có owner vẫn có thể không tiến triển |
| **Re-escalation after handoff** | Tần suất phải gọi lại người cũ vì thiếu dữ kiện | Có thể là incident quá phức tạp; cần xem tài liệu và overlap |

### 17.2. Công thức tham khảo

~~~text
Time to qualified relief =
    Thời điểm người thay đủ điều kiện xác nhận nhận vai trò
    - Thời điểm nhu cầu thay người được ghi nhận

Role handover acceptance rate (%) =
    Số lần chuyển vai trò có read-back/ACK hợp lệ
    --------------------------------------------- × 100
           Tổng số lần chuyển vai trò cần xác nhận

Critical-work ownership coverage (%) =
    Số đầu việc quan trọng có owner xác nhận và mốc tiếp theo
    -------------------------------------------------------- × 100
                Tổng số đầu việc quan trọng đang mở
~~~

Không loại những trường hợp **không tìm được người thay** ra khỏi dữ liệu một cách im lặng. Cần báo riêng tỷ lệ và thời gian chưa có người nhận. Không dùng KPI để gây áp lực “ACK càng nhanh càng tốt” khi người mới chưa có đủ quyền hoặc chưa đọc guardrail.

### 17.3. Phân tích sau incident không đổ lỗi

Khi thay ca góp phần kéo dài tác động, hỏi:

- Có dự đoán incident kéo dài và bắt đầu chuẩn bị relief đủ sớm không?
- Người thay được chọn theo **kỹ năng và quyền thật**, hay chỉ vì đang online?
- Bản bàn giao nêu rõ quyết định, thay đổi tạm, điều kiện rollback và dữ liệu chưa xác minh chưa?
- Có đủ overlap và một thời điểm công bố ownership chính thức?
- Schedule primary/backup có còn đủ coverage cho incident mới?
- IC, technical lead và communications lead có bị đổi nhầm cùng lúc không?
- Người trực có thể báo mệt và nhận thay an toàn không?
- Công cụ/lịch/SSO/paging có cản người mới nhận nhiệm vụ không?
- Có thể tự động tạo snapshot/role timeline để giảm trí nhớ thủ công không?
- Runbook và chính sách staffing cần cải tiến thế nào để diễn tập lần sau đạt?

Đầu ra nên là **hành động có owner, thời hạn và tiêu chí test lại**. Mục đích của postmortem là sửa điều kiện vận hành, không đánh giá đạo đức cá nhân vì họ cần nghỉ hoặc không thể tiếp tục.

## 18. Bài tập tổng hợp: quyết định ai thay và khi nào

### 18.1. Bối cảnh giả định

Dịch vụ Checkout API production hỗ trợ 24×7 đang có incident Sev1 từ **23:40 ICT**. **Lan** là primary ca đêm đến **07:00**, **Minh** là backup. **Huy** là IC, **Phương** phụ trách truyền thông; đội Data Platform đang hỗ trợ. Đến **06:15**:

- Hệ thống đã chuyển một phần traffic, nhưng tỷ lệ thanh toán thành công chưa ổn định.
- Còn backlog retry và nghi vấn giao dịch trùng chưa được giải quyết.
- Lan đang là technical lead và đã xử lý liên tục trong nhiều giờ; Lan đề nghị được nghỉ sau khi bàn giao.
- Ca ngày primary là **Nga**, backup là **Sơn**; Nga có quyền đọc monitoring nhưng chưa có quyền thực hiện rollback.
- Huy cũng sắp cần nghỉ, nhưng chưa có IC mới xác nhận.
- Data Platform hẹn cập nhật lúc 07:30.
- Một alert critical mới từ dịch vụ khác có thể xảy ra trong quá trình giao ca.

### 18.2. Câu hỏi

1. Vì sao lịch tự chuyển sang Nga lúc 07:00 **không đủ** để kết luận Nga đã nhận technical lead?
2. Cần thay Lan bằng Nga hay phân người khác làm operator có quyền? Những điều kiện nào quyết định?
3. IC Huy cần làm gì trước khi giao vai trò điều phối, và ai công bố IC mới?
4. Điều gì nhất thiết phải bàn giao về failover, rollback, backlog và dữ liệu?
5. Ai nhận alert critical **mới** lúc 07:05, và nếu Nga đang bận Sev1 cũ thì sao?
6. Nếu không có ai đủ quyền thay Lan trước 07:00, cần escalate như thế nào mà không yêu cầu Lan trực vô hạn?
7. Phương cần bàn giao những gì nếu mốc cập nhật khách hàng là 07:15?
8. Hãy viết một thông điệp read-back nhận nhiệm vụ technical lead có nêu rõ điều chưa thể tự làm.
9. Cần lưu bằng chứng nào để chứng minh người nhận đã tiếp nhận và có thể xử lý?
10. Sự cố chưa đóng dù 5xx giảm: tiêu chí xác minh nào cần thiết?

### 18.3. Hướng giải

**Câu 1:** Lịch mới chỉ điều khiển alert mới. Vai trò technical lead trong incident phải do IC hoặc đầu mối có thẩm quyền **chỉ định và được người nhận xác nhận**; timeline cần ghi mốc.

**Câu 2:** Nga có thể nhận phần giám sát và điều phối kỹ thuật theo khả năng, nhưng không được tự thực hiện rollback khi thiếu quyền. Phải chọn operator đủ quyền hoặc dùng thủ tục cấp quyền/phê duyệt hợp lệ. Nếu Nga chỉ ở chế độ paired, ghi rõ người sở hữu chính.

**Câu 3:** Huy chuẩn bị severity, mục tiêu, vai trò, quyết định, rủi ro, nhịp cập nhật và việc còn mở; tìm IC mới đủ năng lực, nhận read-back rồi công bố trong kênh incident. Người có thẩm quyền theo policy xác nhận nếu Huy không thể tiếp tục.

**Câu 4:** Nêu tỷ lệ traffic đã chuyển, thao tác nào đang chạy, người phê duyệt, trạng thái flag, điều kiện dừng/rollback, SLI và dữ liệu chưa đối soát. Không bàn giao bằng câu “hệ thống gần ổn”.

**Câu 5:** Nga là primary theo lịch 07:00, Sơn là backup. Nếu Nga đang chịu tải, cần Sơn hoặc responder khác **nhận alert mới có ACK**, phân vai/IC theo tác động; không im lặng bỏ cảnh báo mới.

**Câu 6:** Gọi SME/operator đủ quyền, backup/tuyến cuối và người điều phối nguồn lực theo chính sách; công bố các bước đang thiếu owner và guardrail, giảm tải thao tác không cần thiết; bố trí relief xác nhận để Lan có thể nghỉ an toàn.

**Câu 7:** Phương hoặc người thay cần truyền trạng thái đã xác minh, các bên đã thông báo, điều chưa biết, kênh và mốc 07:15; không hứa nguyên nhân/thời gian khôi phục chưa có bằng chứng.

**Câu 8:** Ví dụ: “Tôi, Nga, nhận technical lead của INC-EXAMPLE-99 từ 06:50 ICT. Tôi đã xem dashboard, hiểu failover đang bật và backlog chưa đối soát; sẽ cập nhật IC lúc 07:10. Tôi **không có quyền rollback**, nên operator được cấp quyền là Sơn/SME theo phân công, chưa thao tác thêm khi thiếu phê duyệt.” Tên và giờ giả định.

**Câu 9:** Ghi incident ID, người giao/nhận, vai trò, timestamp có timezone, read-back, quyền/tool đã xác minh, việc mở, IC công bố và mốc review đầu tiên.

**Câu 10:** Kiểm tra SLI và hành trình end-to-end, giao dịch retry, dữ liệu trùng/mất, khả năng dự phòng, phạm vi khách hàng và thời gian quan sát theo policy. IC/người được ủy quyền xác nhận khôi phục khi đủ điều kiện, giao owner cho việc hậu sự cố còn mở.

### 18.4. Tiêu chí đạt

Bài làm đạt khi người học:

- Tách đúng **schedule** và **active incident assignments**.
- Bảo vệ tính liên tục của IC, technical lead, communications và các workstream.
- Chọn người thay theo năng lực/quyền/tải, không chỉ theo tên.
- Có **read-back và thời điểm chuyển trách nhiệm rõ ràng**.
- Không cho phép thao tác production xung đột hoặc vượt quyền.
- Không làm mất coverage của alert mới.
- Có relief/nghỉ phục hồi phù hợp cho người trực bị gián đoạn nhiều giờ.
- Chỉ đóng incident sau khi xác minh tác động, dữ liệu và việc còn mở.

## 19. Checklist điều phối người thay ca

### Trước khi mời người thay

- [ ] Đã xác định incident ID, severity, tác động và lý do cần người thay.
- [ ] Đã phân biệt cần thay primary schedule, IC, technical lead, operator, SME hay communications.
- [ ] Đã kiểm tra quyền, kỹ năng, pager, tải và khả năng sẵn sàng của người được chọn.
- [ ] Có lịch primary/backup tiếp tục nhận alert mới trong toàn bộ khoảng chuyển.
- [ ] Đã rà soát tác vụ đang chạy, điểm chuyển an toàn, rủi ro dữ liệu và rollback.
- [ ] Có phương án khẩn cấp nếu người cũ không thể bàn giao trực tiếp.

### Trong lúc bàn giao

- [ ] Snapshot có timestamp, SLI, tác động và bằng chứng liên kết.
- [ ] Những gì đã thử, quyết định và điều chưa xác minh được ghi rõ.
- [ ] Rủi ro, thay đổi tạm, việc mở, owner và mốc cập nhật được chuyển đầy đủ.
- [ ] Người nhận đọc lại ba rủi ro chính, nhiệm vụ và điều không được tự ý làm.
- [ ] Mỗi action rủi ro cao chỉ có một operator được chỉ định tại một thời điểm.
- [ ] IC hoặc vai trò được ủy quyền xác nhận và công bố ownership mới.
- [ ] Communications owner, bridge, vendor và SME biết người mới cần liên hệ.

### Sau chuyển giao

- [ ] Timeline ghi người giao/nhận, vai trò, thời điểm hiệu lực, trạng thái xác nhận.
- [ ] Người mới truy cập được dashboard, runbook, incident system và công cụ cần thiết.
- [ ] Đã thực hiện một lần review cập nhật sau khi người mới nhận.
- [ ] Người cũ được giải phóng đúng phạm vi và có cơ chế nghỉ phục hồi theo policy.
- [ ] Alert mới và escalation no-ACK vẫn route tới primary/backup phù hợp.
- [ ] Không có ticket, rủi ro hoặc stakeholder update thiếu owner.
- [ ] Đã chuẩn bị lần relief tiếp theo nếu sự cố còn kéo dài qua một ca nữa.
- [ ] Sau incident có đánh giá chất lượng thay ca, staffing, runbook và postmortem không đổ lỗi khi cần.

## Tổng kết

**Điều phối người thay ca trong sự cố kéo dài hoặc ngoài giờ là một hoạt động quản lý trách nhiệm, năng lực và an toàn**, không chỉ chỉnh lịch pager. Cần tách **người nhận alert mới** khỏi **IC, technical lead, operator, SME và communications lead** đang giữ vai trò trong incident. Người thay phải đủ năng lực, nhận bối cảnh bằng chứng, xác nhận qua read-back và được công bố thời điểm chuyển quyền.

Khi tổ chức được overlap, handover có cấu trúc, quản lý thao tác production một cách nhất quán, giữ backup cho alert mới và bảo vệ thời gian nghỉ, incident có thể tiếp tục qua nhiều ca mà không đánh mất tiến độ hoặc làm quá tải một cá nhân. Kết hợp với Incident Command, truyền thông, kiểm tra giảm thiểu/khôi phục, diễn tập và postmortem không đổ lỗi, đây là nền tảng cho khả năng ứng phó bền vững của đội trực vận hành.
