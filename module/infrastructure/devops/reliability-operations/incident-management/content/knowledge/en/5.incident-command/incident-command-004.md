# Vai trò người ghi chép, quản lý thời gian và theo dõi nhiệm vụ

Khi một dịch vụ ngừng hoạt động, nhóm ứng cứu thường phải đồng thời xử lý cảnh báo, phân tích log, điều phối thay đổi, trả lời khách hàng và chuyển ca trực. Dưới áp lực, một quyết định dễ bị quên, một lời hứa cập nhật có thể quá hạn và nhiều người có thể cùng nghĩ rằng “ai đó đang xử lý việc này”. **Người ghi chép sự cố (Scribe/Timeline Owner), người quản lý thời gian (Timekeeper) và người theo dõi nhiệm vụ (Task Tracker/Action Coordinator)** giúp Incident Commander (IC) duy trì một bức tranh chung, có thể truy vết và hành động được.

Bài thuộc chương **Tổ chức chỉ huy** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời rèn luyện truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Trọng tâm của bài là cách **ghi lại sự kiện, giữ nhịp thời gian và theo dõi cam kết** trong hoạt động ứng cứu; các biểu mẫu và tần suất nêu ra mang tính tham khảo, cần điều chỉnh theo chính sách của tổ chức.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt trách nhiệm và giới hạn thẩm quyền của Scribe, Timekeeper, Task Tracker với IC, Technical Lead (TL), người thực thi thay đổi và Communications Lead.
2. Tạo timeline sự cố có mốc thời gian đáng tin cậy, nguồn bằng chứng, phân biệt quan sát, giả thuyết, quyết định và hành động thực tế.
3. Thiết lập nhịp checkpoint, nhắc hạn và chuyển cấp khi hoạt động xử lý hoặc cập nhật bị trễ mà không tự tạo ETA khôi phục.
4. Duy trì danh sách nhiệm vụ với một owner rõ ràng, deadline/checkpoint, blocker, trạng thái và tiêu chí hoàn thành.
5. Bàn giao ca và cung cấp hồ sơ đủ chất lượng cho xác nhận khôi phục, truyền thông, postmortem không đổ lỗi và cải tiến runbook.

## 1. Vì sao một sự cố cần ba chức năng hỗ trợ?

Trong Incident Command, **IC chịu trách nhiệm điều phối**: xác định ưu tiên, chia vai, yêu cầu chuyển cấp, quyết định nhịp ứng cứu và trạng thái sự cố. TL phụ trách hướng kỹ thuật; người thực thi thao tác theo phạm vi và quyền được cấp; Communications Lead chuẩn hóa bản cập nhật cho bên liên quan. Ba chức năng hỗ trợ dưới đây bảo đảm quyết định của những vai trò đó **không bị thất lạc theo thời gian**.

| Chức năng | Câu hỏi phải trả lời | Đầu ra chính |
| --- | --- | --- |
| **Scribe / Timeline Owner** | “Chuyện gì đã xảy ra, vào lúc nào, theo nguồn nào và đã được xác minh đến đâu?” | Timeline có timestamp, nguồn dữ liệu, quyết định và liên kết bằng chứng. |
| **Timekeeper** | “Mốc rà soát, nhắc cập nhật hoặc chuyển cấp tiếp theo là khi nào?” | Lịch checkpoint, nhắc giờ, theo dõi trễ hạn và thông báo tới IC/đầu mối liên quan. |
| **Task Tracker / Action Coordinator** | “Ai cam kết làm việc gì, đến khi nào, đang bị chặn ở đâu, thế nào mới được coi là xong?” | Bảng nhiệm vụ sống với owner, trạng thái, deadline, blocker và kết quả kiểm chứng. |

Ba vai trò có thể do **một người kiêm nhiệm** trong sự cố nhỏ; trong sự cố nhiều nhóm, nên tách vai để người ghi chép không bỏ lỡ sự kiện khi đang nhắc giờ hoặc theo dõi hàng chục công việc. Dù tổ chức dùng ticket, bảng Kanban, tài liệu cộng tác hay bot, mỗi chức năng vẫn phải có **người chịu trách nhiệm rõ ràng**.

### Những quyền không tự động thuộc các vai trò này

- Scribe **không tự tuyên bố** nguyên nhân gốc, mức nghiêm trọng hoặc trạng thái resolved chỉ vì đã ghi nhận một tín hiệu.
- Timekeeper **không tự thay đổi** lịch checkpoint, ETA hoặc cam kết đối ngoại khi chưa thống nhất với IC/Communications Lead.
- Task Tracker **không tự phân công lại** kỹ sư, thay đổi thứ tự ưu tiên kỹ thuật, duyệt rollback hoặc đánh dấu hoàn thành thay owner.
- Cả ba **không có quyền đặc biệt** để truy cập production, dữ liệu khách hàng, thông tin bảo mật hay phê duyệt thay đổi khẩn cấp.

Họ có quyền **nhắc, yêu cầu xác nhận và báo blocker** đến người có trách nhiệm. Chẳng hạn, Scribe có thể hỏi “Ai phê duyệt rollback?”, Timekeeper có thể báo “Cập nhật status page sắp quá hạn”, Task Tracker có thể nhắc “Việc đối soát giao dịch chưa có owner”. Quyết định cần thiết vẫn thuộc người được phân quyền.

## 2. Thiết lập một nguồn sự thật chung

Sự cố dễ mất kiểm soát khi thông tin nằm rải rác ở nhiều kênh: một phần trong cuộc gọi, một phần trong chat, một phần ở bảng công việc và một phần trong dashboard. Nhóm nên có một **incident record chính** (mã sự cố và liên kết duy nhất), từ đó liên kết tới các nơi lưu dữ liệu liên quan.

Một cấu trúc tối thiểu:

| Thành phần | Chứa gì? | Người cập nhật thường gặp |
| --- | --- | --- |
| **Incident header** | ID, mức SEV hiện tại, dịch vụ/tác động, trạng thái, IC/TL/Comms, kênh ứng cứu, giờ checkpoint. | IC xác nhận, Scribe duy trì. |
| **Timeline** | Mốc quan sát, thông báo, thay đổi, quyết định, kết quả, chuyển vai và xác nhận phục hồi. | Scribe ghi cùng nguồn xác minh. |
| **Decision log** | Lựa chọn, căn cứ, rủi ro, thẩm quyền phê duyệt, owner, thời điểm đánh giá lại. | IC/TL quyết định; Scribe ghi. |
| **Action tracker** | Nhiệm vụ, owner, deadline, trạng thái, blocker, liên kết kết quả. | Owner báo; Task Tracker tổng hợp. |
| **Communication log** | Bản đã gửi, người duyệt, đối tượng nhận, mốc gửi và cập nhật tiếp theo. | Communications Lead và Scribe phối hợp. |
| **Evidence links** | Dashboard, query, log, trace, change ticket, phép kiểm tra nghiệp vụ, tài liệu runbook. | Người tạo chứng cứ cung cấp; Scribe liên kết. |

**Nguồn sự thật chung** không có nghĩa mọi dữ liệu phải sao chép vào một chỗ. Nên giữ link tới hệ thống chuyên dụng, với quyền truy cập phù hợp, và ghi rõ bản nào là bản chính khi thông tin được đính chính. Không đưa mật khẩu, token, chi tiết khai thác hoặc dữ liệu cá nhân vào timeline công khai.

### Sơ đồ luồng thông tin

~~~mermaid
flowchart TD
    A["Monitoring, Support, TL và Operator"] --> B["Quan sát và bằng chứng"]
    B --> C["Scribe: timeline có nguồn và timestamp"]
    D["IC: ưu tiên và quyết định điều phối"] --> E["Decision log"]
    E --> C
    D --> F["Task Tracker: owner, trạng thái, blocker"]
    G["Timekeeper: lịch checkpoint / mốc truyền thông"] --> D
    F --> H["Nhóm thực hiện và xác minh"]
    H --> B
    C --> I["Incident record chung"]
    E --> I
    F --> I
    J["Communications Lead: nội dung đã duyệt"] --> K["Communication log"]
    K --> I
    I --> L["Handoff, khôi phục, postmortem và cải tiến"]
~~~

Sơ đồ thể hiện **dòng trách nhiệm**, không phải công cụ hoặc chuỗi phê duyệt bắt buộc. Trong thực tế, các vai trò có thể cùng chỉnh một bảng, nhưng quyền xác nhận nội dung vẫn phải rõ.

## 3. Người ghi chép: xây dựng timeline đáng tin cậy

### 3.1. Ghi sự kiện gì?

Timeline hữu ích phải giúp người đọc không tham gia cuộc gọi vẫn hiểu được **diễn biến, quyết định và hậu quả**. Các loại sự kiện nên ưu tiên:

1. **Tín hiệu ban đầu:** alert, phản ánh người dùng, phát hiện của support hoặc chỉ số có thời điểm và nguồn.
2. **Tác động và phạm vi:** dịch vụ, vùng, luồng nghiệp vụ, số liệu và mốc bắt đầu *được xác minh*.
3. **Quyết định chỉ huy:** tuyên bố incident, SEV, phân vai, thay đổi ưu tiên, chuyển cấp, nhịp cập nhật.
4. **Giả thuyết và kết luận trung gian:** ai đề xuất, dựa trên chứng cứ nào, đã kiểm chứng hay chưa.
5. **Thay đổi kỹ thuật:** người thực thi, đối tượng, phiên bản/cấu hình trước–sau, quyền phê duyệt, lúc bắt đầu/kết thúc và kết quả.
6. **Checkpoint:** kết quả đo, hành động tiếp theo, blocker, quyết định đổi hướng hoặc tiếp tục.
7. **Truyền thông:** thời điểm và nơi gửi cập nhật, khi nào hẹn cập nhật tiếp theo.
8. **Khôi phục và bàn giao:** bằng chứng từ chỉ số và luồng người dùng, trạng thái monitoring/resolved, owner của việc tồn dư.

Không nhất thiết chép từng lời nói trong cuộc gọi. Scribe cần tóm tắt **đủ dữ kiện để tái dựng bối cảnh** và đưa liên kết đến nguồn chi tiết. Những lời nói chưa kiểm chứng phải được gắn nhãn phù hợp.

### 3.2. Phân biệt các loại thời điểm

Một sự cố có nhiều “thời điểm bắt đầu”, dễ bị trộn lẫn:

| Mốc | Ý nghĩa | Rủi ro khi nhầm |
| --- | --- | --- |
| **First known impact** | Mốc sớm nhất có bằng chứng xác minh người dùng bị ảnh hưởng; đôi khi được suy ngược từ dữ liệu. | Không được tự coi là thời điểm lỗi thực sự bắt đầu nếu chưa có chứng cứ. |
| **Detection time** | Lúc đội hoặc hệ thống phát hiện bất thường. | Khác thời điểm tác động bắt đầu. |
| **Acknowledged time** | Lúc người trực xác nhận đã nhận cảnh báo. | Không bảo đảm đã kiểm tra toàn bộ phạm vi. |
| **Declared time** | Lúc IC hoặc người có quyền tuyên bố và phân cấp sự cố. | Không đồng nghĩa dịch vụ mới bắt đầu lỗi. |
| **Action start/end** | Thời điểm bắt đầu và kết thúc thao tác cụ thể. | “Lệnh hoàn tất” chưa đồng nghĩa “dịch vụ đã phục hồi”. |
| **Mitigated time** | Khi tác động đã giảm xuống ngưỡng được chấp nhận theo tiêu chí ứng cứu. | Có thể còn tồn đọng hoặc rủi ro. |
| **Recovered/verified time** | Khi các tiêu chí kiểm chứng kỹ thuật và nghiệp vụ đạt. | Phải nêu ai xác nhận và dùng dữ liệu nào. |
| **Resolved/closed time** | Khi IC chuyển trạng thái sự cố theo quy trình. | Khác với thời điểm cuối cùng có lỗi trong dữ liệu. |

Các thuật ngữ như MTTD và MTTR cũng có thể khác nhau giữa tổ chức: MTTR có nơi tính đến *mitigation*, nơi khác đến *recovery* hoặc *resolution*. Scribe phải ghi **mốc thô cùng định nghĩa**; việc tổng hợp số liệu sau sự cố cần dùng cùng một chuẩn, không tự đổi nghĩa để có số đẹp.

### 3.3. Chuẩn hóa timestamp, nguồn và độ tin cậy

Thực hành tốt:

- Dùng **ISO 8601 kèm múi giờ** (ví dụ: 2026-12-01T10:12:35+07:00) hoặc UTC nhất quán; nêu rõ quy ước của đội.
- Tách **thời điểm sự kiện xảy ra** khỏi **thời điểm được ghi lại**. Nếu nguồn log chỉ cho biết “khoảng 10:02”, ghi là ước lượng; không bịa giây chính xác.
- Với mốc suy ngược từ dashboard, ghi “theo query/dashboard X” và cửa sổ tổng hợp, bởi dữ liệu metric có thể bị trễ hoặc làm tròn.
- Kiểm tra lệch đồng hồ giữa hệ thống nếu log của nhiều nguồn không khớp; không tự sắp lại sự kiện chỉ dựa trên timestamp chưa đáng tin.
- Ghi người cung cấp, link bằng chứng và mức xác minh; nếu chưa rõ, dùng **đang xác minh**, không khẳng định.
- Khi bổ sung thông tin sau đó, đánh dấu “ghi bổ sung” với thời gian chỉnh sửa và liên kết nguồn; không sửa âm thầm lịch sử quan trọng.

### 3.4. Phân biệt sự thật, giả thuyết, quyết định và kết quả

| Loại bản ghi | Cách viết phù hợp | Không nên viết |
| --- | --- | --- |
| **Quan sát** | “10:02 ICT: dashboard cho thấy checkout 5xx tăng từ 0,4% lên 27% tại region-a.” | “10:02: release mới làm hỏng thanh toán” khi chưa kiểm chứng. |
| **Giả thuyết** | “TL nghi thay đổi connection pool gây tăng timeout; đang kiểm tra trace.” | “Đã tìm ra root cause” chỉ vì thời điểm trùng release. |
| **Quyết định** | “IC ưu tiên rollback sau khi TL kiểm tra tương thích; cần approval từ change owner.” | “Cả nhóm thống nhất” mà không rõ ai quyết định và điều kiện gì. |
| **Hành động** | “Operator bắt đầu rollback tại region-a 10:18; change ticket CH-012.” | “Đang sửa” không có owner, đích và thời điểm. |
| **Kết quả** | “10:24: 5xx còn 0,6%; TL tiếp tục kiểm tra giao dịch và queue lag.” | “Đã xong” chỉ vì dashboard tạm xanh. |

Trong tình huống không đủ nhân lực, Scribe có thể cập nhật sau một vài phút dựa trên ghi chú thô, nhưng cần đánh dấu lúc ghi bổ sung và xác nhận với người có liên quan. Ưu tiên tính trung thực hơn sự đầy đủ giả tạo.

### 3.5. Mẫu dòng timeline

| Khi xảy ra (ICT) | Khi ghi (ICT) | Loại | Nội dung | Nguồn/xác nhận | Liên kết |
| --- | --- | --- | --- | --- | --- |
| 10:02 | 10:04 | Quan sát | Checkout 5xx khoảng 27% ở region-a, bắt đầu tăng vào khoảng 10:02. | Dashboard theo region, TL xác nhận. | Metric query |
| 10:06 | 10:06 | Quyết định | IC tuyên bố SEV-2 tạm thời, giao TL kiểm tra thay đổi gần đây. | IC. | Incident channel |
| 10:11 | 10:12 | Giả thuyết | TL nghi connection pool; chưa loại trừ phụ thuộc DB. | TL/trace. | Trace link |
| 10:17 | 10:18 | Phê duyệt | Change approver cho phép rollback đúng region-a sau preflight. | Ticket/approver. | Change ticket |
| 10:18 | 10:19 | Hành động | Operator bắt đầu rollback r42 về r41 tại region-a. | Operator. | Deploy log |
| 10:24 | 10:26 | Kết quả | 5xx giảm còn 0,6%, giao dịch mới vẫn đang kiểm thử. | Metric và TL. | Dashboard |

Nếu quá trình xử lý có thông tin không nên lưu công khai, chỉ ghi mức mô tả an toàn và đặt liên kết đến chứng cứ ở khu vực được kiểm soát truy cập.

## 4. Nhật ký quyết định: vì sao và ai đã chọn cách làm?

Timeline ghi **chuyện gì xảy ra**; decision log ghi **tại sao một phương án được chọn trong điều kiện thông tin chưa đầy đủ**. Hai bản ghi liên kết nhưng không thay thế nhau.

Mỗi quyết định quan trọng nên có:

- **Mã/timestamp và người ra quyết định**, thẩm quyền liên quan; nếu cần, người phê duyệt thay đổi kỹ thuật.
- **Dữ kiện có tại thời điểm quyết định**, gồm giới hạn dữ liệu, tác động và mức chắc chắn.
- **Các lựa chọn được cân nhắc**, lợi ích, rủi ro, phạm vi, khả năng hoàn tác.
- **Lựa chọn được chấp thuận**, owner thực hiện, những điều kiện tiên quyết và giới hạn thao tác.
- **Tiêu chí thành công/thất bại**, nơi kiểm chứng, giờ đánh giá lại, kế hoạch chuyển hướng.
- **Liên kết chứng cứ** để hậu kiểm có thể hiểu lại tình huống lúc đó.

Ví dụ:

~~~text
DEC-07 | 10:15 ICT | Loại: biện pháp giảm thiểu
Người quyết định ưu tiên: IC
Đề xuất kỹ thuật: TL checkout
Thông tin hiện có: 5xx 27% vùng A; vùng B chưa thấy lỗi; release r42 vừa triển khai;
                    giả thuyết connection pool chưa được chứng minh.
Phương án: rollback chỉ vùng A sau khi xác nhận r41 tương thích schema.
Rủi ro: giao dịch đang dở, phiên bản ứng dụng/DB không tương thích, tác động vùng khác.
Phê duyệt bắt buộc: change approver theo quy trình khẩn cấp.
Người thực thi: Operator on-call vùng A.
Tín hiệu thành công: lỗi, latency và tỷ lệ giao dịch hoàn tất đạt ngưỡng đã thống nhất.
Điều kiện dừng: trạng thái dữ liệu bất thường hoặc lỗi tăng khi rollout.
Checkpoint: 10:25 ICT | Liên kết: change ticket + dashboard.
~~~

Scribe **không trở thành người phê duyệt** khi ghi dòng này. Nếu chưa có approver, cần ghi trạng thái “đang chờ” và báo IC; không tự suy rằng việc IC ưu tiên một phương án đồng nghĩa người thực thi đã được cấp quyền.

## 5. Người quản lý thời gian: bảo vệ nhịp ứng cứu

Timekeeper giữ các mốc liên quan được **nhìn thấy và được nhắc đúng lúc**. Mục tiêu không phải ép kỹ sư đoán thời gian sửa xong mà là tránh để nhóm mất nhịp: cập nhật muộn, blocker không được chuyển cấp, quyết định bị trì hoãn mà không có ai nhận trách nhiệm.

### 5.1. Ba loại đồng hồ

| Loại đồng hồ | Gắn với ai? | Ví dụ |
| --- | --- | --- |
| **Checkpoint nội bộ** | IC, TL, các nhánh điều tra, người thực thi. | “10:15 tổng hợp bằng chứng; 10:25 đánh giá rollback.” |
| **Cập nhật stakeholder** | Communications Lead, người duyệt, Support hoặc status page. | “10:20 ICT cập nhật ảnh hưởng và việc đang làm, dù chưa có tiến triển.” |
| **Deadline/điều kiện chuyển cấp** | Owner của việc, IC hoặc người phê duyệt. | “Nếu tới 10:30 chưa xác minh được tính toàn vẹn dữ liệu, gọi DBA/data owner.” |

Một con số như “cập nhật sau 15 phút” là **lịch liên lạc**, không phải cam kết **ETA khôi phục**. Timekeeper phải nhắc lại điều này nếu người nhận hiểu nhầm.

### 5.2. Lập lịch theo mức độ nghiêm trọng

Tần suất thực cần dựa trên runbook/SEV của tổ chức. Trong một ví dụ diễn tập, với sự cố ảnh hưởng thanh toán ở mức đáng kể, nhóm có thể chọn checkpoint nội bộ 5–10 phút và thông báo stakeholder 15–30 phút; đây **không phải chuẩn bắt buộc**.

Ví dụ lịch hoạt động:

| Mốc giờ (ICT) | Loại | Owner | Timekeeper thực hiện |
| --- | --- | --- | --- |
| 10:05 | Tuyên bố sự cố, phân vai | IC | Ghi giờ, tạo các lịch checkpoint. |
| 10:15 | Kiểm tra kết quả phân tích lần đầu | TL | Nhắc trước mốc, yêu cầu owner báo một câu kết luận và blocker. |
| 10:20 | Thông báo tác động | Communications Lead | Báo Comms trước hạn, xác nhận nội dung đã được kiểm chứng/duyệt. |
| 10:25 | Đánh giá biện pháp rollback | TL/Operator/IC | Nhắc yêu cầu metric trước–sau và quyết định tiếp tục hay đổi hướng. |
| 10:35 | Chuyển cấp nếu dữ liệu chưa rõ | IC/DBA | Cảnh báo IC trước khi vượt ngưỡng; ghi kết quả escalations. |
| 10:40 | Cập nhật stakeholder tiếp theo | Communications Lead | Theo dõi đã gửi hay bị chặn; nếu trễ báo IC ngay. |

### 5.3. Cách nhắc mà không làm gián đoạn

Timekeeper nên:

1. Dùng một danh sách **mốc tiếp theo** có giờ cụ thể, owner và mục đích.
2. Nhắc sớm vừa đủ để người phụ trách chuẩn bị dữ liệu, tùy quy trình, tránh ping liên tục.
3. Khi tới mốc, hỏi “đã có kết quả, blocker hoặc giờ đánh giá lại chưa?” thay vì “bao giờ sửa xong?”.
4. Nếu owner đang xử lý thao tác nguy hiểm, nhắc qua kênh điều phối phù hợp; không ép dừng thao tác giữa chừng để báo cáo dài.
5. Khi một mốc bị trễ, ghi **thực tế trễ**, nguyên nhân đã biết, ai quyết định mốc mới, ai cần được thông báo.
6. Với thời điểm thông báo công khai, phối hợp Communications Lead thay vì tự đăng bài.

**Một deadline không tự động kéo theo việc dừng thao tác production.** Nếu rủi ro cao hoặc đang có thay đổi bất đồng bộ, TL/Operator quyết định an toàn kỹ thuật, IC điều phối ưu tiên; Timekeeper chỉ nêu rõ mốc đã đến và tình trạng thực tế.

### 5.4. Nhắc hạn và escalations

Một nhắc hạn có ích mang đủ bốn thành phần: **mốc — việc — owner — cần phản hồi gì**.

~~~text
10:13 ICT | Nhắc checkpoint 10:15
TL checkout: xin cập nhật giả thuyết còn lại, bằng chứng mới và biện pháp đề xuất.
Operator: xin trạng thái preflight rollback, approval và rủi ro phát hiện.
Nếu chưa thể đưa kết luận, vui lòng nêu blocker + mốc đánh giá lại cho IC.
~~~

Nếu đến hạn mà không có phản hồi, Timekeeper không tự đánh dấu “quá hạn nên thất bại”. Cần **báo IC** về khoảng trống thông tin và yêu cầu quyết định: giữ ưu tiên, đổi owner, gia hạn có lý do hoặc chuyển cấp. Một quyết định gia hạn cần được ghi vào timeline/action tracker; không xóa mốc đã hứa.

## 6. Người theo dõi nhiệm vụ: từ lời nói thành việc có chủ

Trong kênh sự cố, câu “ai đó kiểm tra DB nhé” chưa phải một nhiệm vụ đủ rõ. Một action cần ít nhất **động từ cụ thể, một owner chịu trách nhiệm, kết quả cần giao và mốc kiểm tra**. Task Tracker giúp IC thấy việc đang chạy và việc còn thiếu, nhưng owner chuyên môn vẫn chịu trách nhiệm thực hiện.

### 6.1. Cấu trúc một thẻ nhiệm vụ tốt

| Field | Mô tả | Ví dụ |
| --- | --- | --- |
| **ID** | Mã duy nhất liên kết timeline và quyết định. | ACT-014 |
| **Action** | Hành động cụ thể, không mơ hồ. | Kiểm tra lỗi timeout DB vùng A theo phiên bản checkout. |
| **Owner** | Một người chịu trách nhiệm báo kết quả; có thể có nhiều người hỗ trợ. | TL phụ thuộc dữ liệu. |
| **Priority** | Mức ưu tiên do IC/TL thống nhất, có thể thay đổi khi tác động đổi. | Cao – hỗ trợ quyết định giảm thiểu. |
| **Due/checkpoint** | Khi nào phải báo kết quả hoặc blocker; không nhất thiết là khi sửa xong. | 10:15 ICT. |
| **Status** | Chưa bắt đầu/Đang làm/Bị chặn/Chờ kiểm chứng/Hoàn tất/Đã hủy. | Đang làm. |
| **Blocker/dependency** | Điều kiện thiếu và người có thể tháo gỡ. | Chờ cấp quyền đọc trace DB; Security/DBA. |
| **Definition of done (DoD)** | Bằng chứng cụ thể để kết thúc việc. | Kết luận với link trace và phạm vi lỗi. |
| **Evidence/result** | Liên kết và tóm tắt kết quả; ai xác nhận. | Dashboard, query, nhận xét TL. |

Một task gán cho “Team Backend” mà không có người chịu trách nhiệm theo dõi thường dễ bị bỏ quên. Nếu chưa xác định được owner, ghi **UNASSIGNED** và nhắc IC giao người; không tự đặt tên đại diện.

### 6.2. Trạng thái công việc và quy tắc chuyển

~~~mermaid
flowchart LR
    A["Chưa bắt đầu"] --> B["Đang làm"]
    B --> C["Bị chặn"]
    C --> B
    B --> D["Chờ xác minh"]
    D --> B
    D --> E["Hoàn tất"]
    A --> F["Đã hủy"]
    B --> F
    C --> F
    D --> F
~~~

- **Chưa bắt đầu:** có owner, mốc kiểm tra và phạm vi, chưa thực hiện.
- **Đang làm:** owner chủ động xử lý và có nơi cập nhật tiến độ.
- **Bị chặn:** không thể tiếp tục vì thiếu quyền, thông tin, phê duyệt hoặc phụ thuộc; phải có người chịu trách nhiệm tháo blocker.
- **Chờ xác minh:** hành động đã thực hiện nhưng kết quả chưa đủ để xác nhận hoàn tất.
- **Hoàn tất:** đạt DoD; có bằng chứng và người xác nhận phù hợp.
- **Đã hủy:** không còn cần thiết hoặc rủi ro vượt lợi ích; ghi người quyết định và lý do.

**Thực thi xong không đồng nghĩa xác minh xong.** Ví dụ, operator đã rollback hoàn tất nhưng action “phục hồi checkout” vẫn cần TL và người phụ trách nghiệp vụ kiểm tra lỗi, latency, tỷ lệ giao dịch thành công và tác động phụ.

### 6.3. Nhóm nhiệm vụ trong incident

Để tránh chỉ tập trung vào debug, Task Tracker nên bao gồm cả:

- **Điều tra:** đo phạm vi, thu thập log/trace, so sánh giả thuyết.
- **Giảm thiểu:** chuẩn bị và thực hiện change đã được phép, kiểm tra rủi ro, fallback.
- **Kiểm chứng khôi phục:** kiểm tra luồng nghiệp vụ, latency, backlog, tác động vùng khác và dữ liệu.
- **Truyền thông:** chuẩn bị/duyệt/phát bản cập nhật, FAQ cho Support, thông báo đối tác.
- **Quản lý rủi ro và chuyển cấp:** quyền truy cập, approver, DBA/Security, nhà cung cấp.
- **Việc sau sự cố:** đối soát giao dịch tồn, postmortem, cải tiến runbook, bổ sung telemetry, diễn tập.

Việc sau sự cố nên được **tách hoặc chuyển sang hệ thống theo dõi lâu dài** khi incident đã resolved, với owner/hạn riêng; không để chúng biến mất khi đóng kênh ứng cứu.

### 6.4. Bảng theo dõi minh họa

| ID | Việc và DoD | Owner | Checkpoint | Trạng thái | Blocker/kết quả |
| --- | --- | --- | --- | --- | --- |
| ACT-01 | Phân vùng tác động checkout bằng metric và log. | TL checkout | 10:15 | Đang làm | Chờ trace vùng A. |
| ACT-02 | Xác nhận rollback r42→r41 không gây bất tương thích schema. | DBA + TL, TL làm owner | 10:16 | Bị chặn | Chờ DBA xác nhận compatibility. |
| ACT-03 | Đánh giá/phê duyệt emergency change theo policy. | Change approver | 10:18 | Chưa bắt đầu | Phụ thuộc ACT-02. |
| ACT-04 | Thực thi rollback và lưu trạng thái trước/sau. | Operator | 10:25 | Chưa bắt đầu | Phụ thuộc ACT-03. |
| ACT-05 | Kiểm chứng 5xx, p95 và giao dịch mới sau rollback. | TL checkout | 10:30 | Chưa bắt đầu | Phụ thuộc ACT-04; DoD: metric + test. |
| ACT-06 | Gửi trạng thái tới Support và status page. | Communications Lead | 10:20 | Đang làm | Chờ IC xác nhận tác động. |

Trong bảng, dòng “DBA + TL, TL làm owner” thể hiện **một chủ trách nhiệm rõ** và một người hỗ trợ; tốt hơn ghi hai người ở cột owner mà không ai chịu trách nhiệm chốt kết quả. Với thao tác đã duyệt nhưng quá hạn, không tự động thực thi thay thế hoặc chuyển giao quyền cho người khác; báo IC/TL đánh giá lại.

### 6.5. Theo dõi phụ thuộc và đường găng

Task Tracker cần thấy **chuỗi điều kiện tiên quyết**, nhất là các việc ngăn cản mục tiêu khôi phục. Ví dụ:

~~~mermaid
flowchart LR
    A["Xác minh rollback tương thích dữ liệu"] --> B["Phê duyệt change khẩn cấp"]
    B --> C["Operator thực thi rollback"]
    C --> D["TL kiểm tra metric và giao dịch"]
    D --> E["IC cân nhắc chuyển monitoring"]
    F["Communications Lead chuẩn bị thông báo"] --> G["Thông báo theo trạng thái được xác nhận"]
    E --> G
~~~

Nếu ACT-02 bị chặn vì không tìm được DBA, vấn đề cần báo IC là **“chưa thể quyết định rollback an toàn”**, không chỉ “ACT-02 đang chậm”. Gắn blocker vào quyết định tiếp theo giúp IC ưu tiên escalations đúng chỗ.

## 7. Vòng hoạt động của ba vai trò qua từng giai đoạn

| Giai đoạn | Scribe làm gì? | Timekeeper làm gì? | Task Tracker làm gì? |
| --- | --- | --- | --- |
| **Tiếp nhận/tuyên bố** | Ghi alert, mốc xác minh đầu tiên, incident ID, IC, SEV và phạm vi hiện biết. | Đặt checkpoint đầu và giờ cập nhật thông tin. | Ghi các việc khởi đầu, tìm owner cho điều tra và truyền thông. |
| **Thiết lập Incident Command** | Lưu vai trò, kênh, nguồn metric chính và quyết định ưu tiên. | Hiển thị lịch IC/TL/Comms, thống nhất cách nhắc. | Dựng bảng hành động, deadline và phụ thuộc. |
| **Điều tra** | Ghi dữ kiện mới và giả thuyết có nguồn, thay đổi phạm vi. | Nhắc các nhánh báo kết quả khi tới mốc. | Cập nhật trạng thái/owner/blocker, loại bỏ việc không còn giá trị theo quyết định IC/TL. |
| **Giảm thiểu** | Ghi quyết định, phê duyệt, thời điểm thực thi và bằng chứng trước–sau. | Nhắc mốc kiểm tra guardrail và đo kết quả. | Theo dõi việc preflight, change, fallback, verification. |
| **Theo dõi** | Ghi bằng chứng phục hồi và tác động tồn dư. | Đặt mốc quan sát ổn định và cập nhật stakeholder. | Không đánh dấu xong trước DoD; giao owner cho backlog/tác động phụ. |
| **Resolved/bàn giao** | Ghi IC xác nhận đóng, timeline cuối và phần chưa chắc chắn. | Xác nhận không còn cam kết cập nhật nào bị bỏ quên. | Chuyển việc còn lại sang hệ thống follow-up và giao owner/hạn. |
| **Postmortem/diễn tập** | Cung cấp timeline có liên kết và phiên bản đính chính. | Cung cấp lịch thực tế, trễ hạn và điểm nghẽn. | Cung cấp lịch sử blocker, nhiệm vụ đổi ưu tiên và hành động cải tiến. |

### Vòng lặp ngắn tại checkpoint

1. **Trước checkpoint:** Timekeeper nhắc các owner; Task Tracker kiểm tra việc sắp hạn/bị chặn; Scribe mở sẵn timeline và nguồn số liệu.
2. **Trong checkpoint:** IC hỏi tác động hiện tại, thay đổi từ lần trước, giả thuyết quan trọng, phương án tiếp theo và quyết định cần đưa ra. TL/Operator/Comms trả lời phần mình.
3. **Ngay sau checkpoint:** Scribe ghi quyết định và bằng chứng; Task Tracker cập nhật owner/DoD/mốc mới; Timekeeper công bố lịch tiếp theo và nhắc Comms về giờ thông báo.
4. **Giữa các checkpoint:** chỉ thêm sự kiện có ý nghĩa, ghi blocker mới và chuyển cấp rủi ro kịp thời; tránh spam tin nhắn không giúp ra quyết định.

### Mẫu lời điều phối ngắn

~~~text
Timekeeper: Còn 2 phút đến checkpoint 10:25. Nhờ TL và Operator chuẩn bị
            trạng thái rollback và số liệu trước/sau.
TL: Rollback hoàn tất, 5xx giảm nhưng đang kiểm tra backlog giao dịch.
Scribe: Đã ghi rollback kết thúc lúc 10:22, metric lúc 10:24, chưa xác minh resolved.
Task Tracker: ACT-04 chuyển Chờ xác minh/Hoàn tất theo DoD riêng;
             ACT-05 đang làm, owner TL, checkpoint 10:30.
IC: Tiếp tục monitoring, Comms cập nhật tình trạng cải thiện nhưng còn kiểm chứng.
Timekeeper: Cập nhật stakeholder đến hạn 10:30; checkpoint kỹ thuật tiếp 10:35.
~~~

Trong ví dụ này, **không ai tự tuyên bố đã phục hồi** chỉ vì lệnh rollback thành công. Mỗi vai bổ sung một phần cần thiết để IC đưa ra quyết định có căn cứ.

## 8. Công cụ và cách ghi chép trong điều kiện khẩn cấp

Không bắt buộc phải có hệ thống quản lý incident phức tạp. Một mẫu tài liệu cộng tác, issue board và bot nhắc lịch cũng có thể vận hành nếu đáp ứng các nguyên tắc:

- **Dễ mở và chỉnh khi cần:** người on-call biết link từ runbook; có cơ chế dự phòng nếu công cụ chính đang lỗi.
- **Có quyền phù hợp:** người có nhiệm vụ được đọc/ghi, thay đổi quan trọng có audit hoặc version history.
- **Tìm kiếm nhanh:** sự kiện, quyết định, owner, deadline, blocker và chỉ số phục hồi được nhìn thấy ngay.
- **Không trùng nguồn sự thật:** liên kết giữa bảng nhiệm vụ, timeline và kênh chat; tránh ba bảng cùng khẳng định trạng thái khác nhau.
- **Ghi được giờ thực tế:** có timezone, người sửa và khả năng xem lịch sử chỉnh sửa/đính chính.
- **Bảo vệ dữ liệu:** không dán token, dữ liệu thanh toán, dữ liệu cá nhân hoặc thông tin an ninh nhạy cảm vào biểu mẫu mở rộng quyền.
- **Sử dụng được khi call chập chờn:** có thể ghi chú tạm và nhập bổ sung với thời điểm ghi thực tế, không giả vờ ghi theo thời gian thực.

Bot có thể hỗ trợ nhắc giờ, lấy đường dẫn ticket hoặc chụp mốc trạng thái. Tuy nhiên **không tự coi mọi lời chat là quyết định**, không tự đánh dấu task hoàn tất từ exit code, và không suy ra root cause từ một đồ thị. Người được phân quyền phải xác nhận các kết luận quan trọng.

### Mẫu incident record tối thiểu

~~~yaml
# Ví dụ dữ liệu ghi chú; không phải cấu hình dùng trực tiếp cho hệ thống.
incident_id: "INC-2026-042"
title: "Tỷ lệ lỗi checkout tăng tại region-a"
severity: "SEV-2 (tạm thời theo chính sách nội bộ)"
state: "mitigating"
timezone: "Asia/Ho_Chi_Minh"
first_known_impact: "2026-12-01T10:02:00+07:00 (ước lượng từ dashboard)"
detected_at: "2026-12-01T10:04:00+07:00"
declared_at: "2026-12-01T10:06:00+07:00"
incident_commander: "IC trực"
technical_lead: "TL checkout"
communications_lead: "Comms trực"
scribe: "Scribe trực"
timekeeper: "Timekeeper trực"
task_tracker: "Action Coordinator trực"
impact: "Một phần yêu cầu checkout vùng A trả lỗi; phạm vi đang xác minh"
next_technical_checkpoint: "2026-12-01T10:25:00+07:00"
next_stakeholder_update: "2026-12-01T10:30:00+07:00"
timeline: "[link đến timeline]"
actions: "[link đến action tracker]"
evidence: "[link đến dashboard được kiểm soát truy cập]"
~~~

Trường **first_known_impact** có chữ “ước lượng” để người đọc không nhầm mốc metric tổng hợp thành thời điểm tuyệt đối của request đầu tiên. Khi dữ kiện mới làm thay đổi mốc này, phải lưu nguồn và ghi rõ việc đính chính.

## 9. Tình huống thực hành: checkout lỗi sau triển khai

*Đây là tình huống giả định. Mức SEV, giờ, chỉ số, hành động và vai trò chỉ nhằm minh họa cách ghi chép và điều phối; không phải quy trình áp dụng máy móc cho production.*

### Bối cảnh

Lúc **10:02 ICT**, theo dữ liệu metric được truy vấn sau đó, tỷ lệ lỗi checkout ở vùng A tăng từ khoảng **0,4% lên 27%**. Hệ thống giám sát gửi alert lúc **10:04**. Nhóm nhận phản ánh có giao dịch thanh toán không rõ trạng thái, vì vậy cần tránh khuyên khách hàng thử lại nhiều lần khi chưa kiểm chứng tính an toàn. **10:06**, IC tuyên bố sự cố với SEV tạm thời, chỉ định TL, Operator, Communications Lead và ba vai ghi chép/thời gian/nhiệm vụ.

### Timeline được cập nhật trong lúc ứng cứu

| Giờ sự kiện (ICT) | Loại | Điều Scribe ghi | Chứng cứ hoặc điều còn thiếu |
| --- | --- | --- | --- |
| **10:02 (ước lượng)** | Quan sát | Từ đồ thị tổng hợp, checkout 5xx vùng A bắt đầu tăng mạnh. | Link dashboard; khoảng lấy mẫu cần nêu rõ. |
| **10:04** | Phát hiện | Alert checkout được gửi tới on-call. | Alert ID. |
| **10:06** | Chỉ huy | IC tuyên bố SEV-2 tạm thời, mở kênh và chỉ định vai trò. | Tin nhắn IC, runbook SEV. |
| **10:10** | Giả thuyết | TL nghi thay đổi kết nối DB trong release mới; chưa loại trừ sự cố phụ thuộc. | Trace và diff chưa đủ kết luận. |
| **10:15** | Quyết định | IC ưu tiên đánh giá rollback giới hạn vùng A; TL phải xác minh tương thích dữ liệu. | DEC-07, owner TL, giờ kiểm tra 10:17. |
| **10:17** | Phê duyệt | Người có thẩm quyền phê duyệt change khẩn cấp theo quy trình sau preflight. | Change ticket và approver. |
| **10:18** | Hành động | Operator bắt đầu rollback vùng A, không chạm vùng B. | Change/deploy log. |
| **10:22** | Hành động | Rollback hoàn tất theo công cụ; chưa kết luận khôi phục. | Rollout status. |
| **10:24** | Quan sát | 5xx giảm còn 0,6%; giao dịch mới đang được kiểm thử, backlog chưa rõ. | Dashboard, TL đang xác minh. |
| **10:30** | Truyền thông | Comms gửi cập nhật: dịch vụ cải thiện nhưng vẫn đang kiểm chứng. | Link nội dung đã duyệt. |
| **10:38** | Kiểm chứng | Giao dịch thử nghiệm đạt yêu cầu; backlog được đối soát có owner. | TL và người phụ trách nghiệp vụ xác nhận. |
| **10:45** | Quyết định | IC chuyển resolved sau khoảng theo dõi đáp ứng tiêu chí đội đã thống nhất. | Decision log, metric, thông báo cuối. |

### Timekeeper bảo vệ những mốc nào?

Tại 10:06, Timekeeper nhận từ IC lịch checkpoint 10:15 và từ Communications Lead lịch cập nhật 10:20. Trước 10:15, Timekeeper nhắc TL đưa ra đề xuất có rủi ro và điều kiện kiểm chứng. Đến 10:17, nếu phê duyệt chưa xong, Timekeeper **không tự cấp phép rollback**, mà báo IC “phê duyệt đang chặn phương án, cần điều phối approver”.

Lúc 10:20, nếu không có thông tin mới, Timekeeper vẫn nhắc Comms gửi bản cập nhật đúng hạn với tác động đã xác minh và mốc tiếp theo. Trong tình huống minh họa, lịch thực tế có thể được IC/Comms điều chỉnh và ghi rõ lý do; bảng trên chỉ ghi bản cập nhật đã phát lúc 10:30. **Không được tự giả định** bản gửi 10:30 là đúng hạn nếu trước đó đã hẹn 10:20 và chưa có quyết định đổi lịch. Khoảng trễ phải được ghi lại.

### Task Tracker giúp IC thấy điều gì?

| ID | Việc / tiêu chí giao | Owner | Hạn/checkpoint | Trạng thái lúc 10:19 |
| --- | --- | --- | --- | --- |
| ACT-01 | Phân vùng tác động: link metric theo vùng/phiên bản. | TL checkout | 10:12 | Hoàn tất, có dashboard. |
| ACT-02 | Kiểm tra rollback r42→r41 tương thích dữ liệu. | TL + DBA hỗ trợ; TL là owner | 10:17 | Hoàn tất, có xác nhận. |
| ACT-03 | Phê duyệt change khẩn cấp, lưu ticket. | Change approver | 10:18 | Hoàn tất. |
| ACT-04 | Rollback chỉ vùng A, ghi phiên bản trước/sau. | Operator | 10:25 | Đang làm. |
| ACT-05 | Kiểm tra 5xx/p95, checkout mới và backlog. | TL checkout | 10:38 | Chưa bắt đầu, chờ ACT-04. |
| ACT-06 | Cập nhật status page/Support theo thông tin đã duyệt. | Communications Lead | 10:20 | Đang làm. |
| ACT-07 | Đối soát các giao dịch treo sau khôi phục. | Product/Payments owner | Sau resolved, hạn do owner xác nhận | Chưa bắt đầu, chuyển follow-up. |

Nếu operator nói “rollback đã xong” lúc 10:22, Task Tracker cập nhật **ACT-04 hoàn tất theo DoD thao tác** nhưng **không đóng ACT-05**. Đây là sự phân tách quan trọng giữa **hành động kỹ thuật** và **xác nhận trải nghiệm người dùng**.

### Khi giả thuyết sai

Giả sử rollback hoàn tất nhưng đến 10:25 tỷ lệ lỗi vẫn 27%. Scribe phải ghi **kết quả không cải thiện**, không sửa timeline cũ thành “rollback chưa bao giờ được đề xuất”. TL đánh giá lại giả thuyết; IC chốt nhánh điều tra kế tiếp; Task Tracker hủy hoặc đổi nhiệm vụ theo quyết định đã ghi; Timekeeper đặt mốc kiểm tra và cập nhật thông tin mới. Dữ kiện không ủng hộ giả thuyết ban đầu là một phần quan trọng của postmortem không đổ lỗi.

## 10. Bàn giao giữa các ca và khi đổi người giữ vai trò

Người nhận ca phải biết **tình trạng thực tế**, **những quyết định đang chờ** và **các cam kết thời gian còn hiệu lực**. Handoff không thể chỉ nói “đọc log nhé”.

### Scribe bàn giao

- Incident ID, trạng thái, IC/TL/Comms đang nhận trách nhiệm và link record chính.
- Mốc thời gian nào được xác minh, mốc nào ước lượng hoặc có độ lệch đồng hồ.
- Giả thuyết còn mở, quyết định/approval quan trọng, change đang chạy, bằng chứng cần bổ sung.
- Dòng timeline chưa được xác nhận hoặc chưa kịp nhập, ai có thể xác minh.
- Link chứng cứ nhạy cảm ở nơi được phân quyền, không sao chép bí mật vào bản bàn giao.

### Timekeeper bàn giao

- Checkpoint và hạn cập nhật stakeholder tiếp theo với **múi giờ rõ ràng**.
- Mốc nào đã trễ, lý do biết được và IC/Comms đã thống nhất đổi lịch hay chưa.
- Escalation trigger còn hiệu lực và owner chịu phản hồi.
- Kênh nhắc, người dự phòng nếu bot/công cụ gặp lỗi.

### Task Tracker bàn giao

- Tất cả nhiệm vụ chưa đóng, owner, thời hạn, DoD và trạng thái.
- Phụ thuộc nào nằm trên đường găng, blocker nào cần IC chuyển cấp.
- Thay đổi đang chạy và ai là operator duy nhất có quyền điều khiển.
- Những task đã hoàn tất nhưng chưa được kiểm chứng, các việc chuyển sang follow-up.

### Mẫu handoff chung

~~~text
INCIDENT: [ID] | SEV: [...] | TRẠNG THÁI: [...]
IC/TL/COMMS hiện tại: [...]
Scribe/Timekeeper/Task Tracker cũ -> mới: [...]
NGUỒN CHÍNH: [incident record, timeline, action board]
MỐC ĐÃ XÁC MINH: [...]
MỐC ƯỚC LƯỢNG / CẦN ĐÍNH CHÍNH: [...]
QUYẾT ĐỊNH / APPROVAL / CHANGE ĐANG CHẠY: [...]
NHIỆM VỤ CHƯA HOÀN TẤT: [ID, owner, deadline, DoD, blocker]
CHECKPOINT KỸ THUẬT TIẾP: [giờ + múi giờ]
CẬP NHẬT STAKEHOLDER TIẾP: [giờ + múi giờ, owner]
NGƯỠNG ESCALATION: [...]
RỦI RO / TÁC ĐỘNG TỒN DƯ: [...]
NGƯỜI NHẬN XÁC NHẬN: "Tôi đã nhận vai và các mốc kể từ [giờ]".
~~~

Người nhận nên **đọc lại các mốc sắp đến và blocker quan trọng** để tránh mất cam kết khi chuyển ca. Nếu người giữ vai đi vắng đột ngột, IC chỉ định tạm vai thay thế và công bố trong kênh điều phối.

## 11. Bảo toàn bằng chứng và phục vụ postmortem không đổ lỗi

Một timeline tốt **không nhằm tìm người phạm lỗi**. Nó giúp tái dựng môi trường quyết định lúc sự cố diễn ra: nhóm đã nhìn thấy dữ liệu nào, công cụ nào chậm, quyền nào thiếu, tại sao một hướng xử lý có vẻ hợp lý khi đó, rào cản nào khiến khôi phục kéo dài.

Đối với postmortem, ba chức năng cần đóng góp:

| Chức năng | Bằng chứng cung cấp | Câu hỏi cải tiến |
| --- | --- | --- |
| **Scribe** | Trình tự quan sát, thay đổi, quyết định, thông báo và kết quả; độ chắc chắn của timestamp. | “Tại sao lần đầu chưa nhìn thấy tác động vùng B? Dashboard/trace thiếu phân đoạn nào?” |
| **Timekeeper** | Mốc đặt ra, mốc thực tế, cập nhật trễ và escalations. | “Vì sao approver khẩn cấp mất nhiều thời gian phản hồi? Cần người dự phòng hay luồng tự động hóa nào?” |
| **Task Tracker** | Tác vụ, owner, blocker, dependency, thời gian chờ xác minh, việc hủy/đổi hướng. | “Việc nào thiếu owner hoặc DoD, cần sửa runbook ra sao?” |

Các con số như **thời gian phát hiện**, **thời gian giảm thiểu**, **thời gian khôi phục** phải được tính từ mốc rõ định nghĩa và dữ kiện đủ tin cậy. Nếu thiếu dữ liệu, ghi rõ “không đủ bằng chứng”. Đừng điền ngược một timestamp cho khớp mục tiêu SLA.

Ví dụ cách chuyển phát hiện thành cải tiến cụ thể:

- **Phát hiện:** bảng task không có owner cho việc kiểm tra queue lag. **Cải tiến:** thêm bước “giao owner xác minh backlog” trong runbook checkout; diễn tập kiểm chứng luôn có người nhận.
- **Phát hiện:** status page trễ do không có người duyệt dự phòng. **Cải tiến:** bổ sung escalations và người ủy quyền; thử tình huống approver chính không phản hồi.
- **Phát hiện:** timeline dùng giờ địa phương khác nhau, thứ tự sự kiện mâu thuẫn. **Cải tiến:** thống nhất ISO 8601 có offset, thêm hai trường occurred_at/recorded_at, kiểm tra đồng bộ đồng hồ.
- **Phát hiện:** operator hoàn tất thay đổi nhưng task “dịch vụ khôi phục” được đóng ngay. **Cải tiến:** tách DoD thao tác và DoD nghiệp vụ; yêu cầu bằng chứng kiểm chứng.

Mỗi cải tiến cần owner, thời hạn và cách thử hiệu quả trong game day/diễn tập hoặc sự cố lần sau.

## 12. Các sai lệch thường gặp và cách khắc phục

| Sai lệch | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Scribe viết gần như biên bản họp đầy đủ từng câu. | Mất thời gian, khó tìm quyết định, bỏ lỡ sự kiện trọng yếu. | Ghi mốc có ý nghĩa, người quyết định, nguồn và link chi tiết. |
| Ghi giả thuyết dưới dạng sự thật. | Bias điều tra, truyền thông sai, postmortem lệch. | Đánh nhãn “giả thuyết/đang xác minh”, bổ sung trạng thái sau kiểm tra. |
| Trộn giờ tác động, giờ alert và giờ tuyên bố. | Sai phép đo thời gian và nhận định quá trình ứng cứu. | Ghi mốc thô riêng, nêu nguồn/độ chắc chắn. |
| Chỉnh ngược dòng timeline để “đẹp” hơn. | Mất dấu vết, khó tái dựng quyết định. | Ghi bổ sung/đính chính có thời điểm và lý do, giữ lịch sử theo chính sách. |
| Timekeeper chỉ nhắc “nhanh lên”, không có mốc. | Gián đoạn kỹ sư mà không tạo quyết định. | Nhắc giờ cụ thể, owner, thông tin cần trả và escalations. |
| Đồng nhất giờ cập nhật với ETA khôi phục. | Tạo cam kết sai cho khách hàng. | Luôn tách lịch thông báo và ETA, không tự đặt ETA. |
| Task ghi “team X xử lý” không có owner. | Không ai chịu trách nhiệm báo kết quả. | Chỉ định một owner hoặc báo IC rằng nhiệm vụ chưa được phân công. |
| Task “hoàn tất” khi lệnh deploy trả exit code 0. | Bỏ sót tác động người dùng và hậu quả dữ liệu. | Tách bước thao tác và xác minh, yêu cầu DoD cùng bằng chứng. |
| Bị chặn vì approval nhưng không báo IC. | Mất thời gian chờ, không có escalations. | Gắn blocker với quyết định bị chặn, nhắc đúng người có quyền. |
| Người ghi chép tự đổi SEV, đóng incident hoặc duyệt change. | Vượt ranh giới thẩm quyền và sai trạng thái. | Chỉ cập nhật sau xác nhận từ IC/người có thẩm quyền. |
| Chat, bảng task và status page có các trạng thái khác nhau. | Người nhận mất tin tưởng, hành động trên dữ liệu cũ. | Một record chính, liên kết bản phát và đồng bộ sau quyết định. |
| Đóng incident rồi để việc tồn đọng không có chủ. | Giao dịch lỗi hoặc cải tiến không được xử lý tiếp. | Chuyển follow-up sang hệ thống theo dõi và giao owner/hạn cụ thể. |

## 13. Checklist cho ba vai trò

### Khi bắt đầu nhận vai

- [ ] Xác nhận với IC ai là Scribe, Timekeeper và Task Tracker; nếu kiêm nhiệm, nêu rõ.
- [ ] Có incident ID, kênh chính, SEV/trạng thái hiện tại và nguồn metric đáng tin cậy.
- [ ] Ghi vai IC, TL, Communications Lead, người phê duyệt và operator khi đã được chỉ định.
- [ ] Đặt mốc checkpoint kỹ thuật, cập nhật stakeholder và điều kiện escalations.
- [ ] Tạo action tracker có người nhận trách nhiệm, DoD và mốc kiểm tra.
- [ ] Thống nhất quy ước timestamp/múi giờ và chỗ lưu liên kết bằng chứng.

### Trong khi ứng cứu

- [ ] Timeline phân biệt quan sát, giả thuyết, quyết định, hành động, kết quả.
- [ ] Mốc suy ngược hoặc ghi bổ sung được đánh dấu, có nguồn/độ chắc chắn.
- [ ] Mọi quyết định quan trọng ghi ai quyết định, vì sao, ai phê duyệt, khi nào kiểm tra lại.
- [ ] Mọi nhiệm vụ đang hoạt động có một owner, trạng thái, deadline, blocker và DoD.
- [ ] Change đang chạy có operator, phạm vi, start/end, link ticket và bằng chứng trước/sau.
- [ ] Timekeeper nhắc các hạn còn hiệu lực và báo IC khi có nguy cơ trễ/escalation.
- [ ] Communications Lead biết giờ cập nhật kế tiếp và trạng thái đã được xác minh.
- [ ] Không sao chép dữ liệu nhạy cảm vào kênh có quyền truy cập không phù hợp.

### Trước khi bàn giao hoặc đóng

- [ ] Timeline, decision log và action tracker khớp nhau ở những mốc quan trọng.
- [ ] Người nhận bàn giao đọc lại các mốc sắp đến, blocker và việc đang chạy.
- [ ] IC/TL đã xác nhận tiêu chí phục hồi bằng chứng cứ kỹ thuật và nghiệp vụ.
- [ ] Truyền thông cuối đã được người có quyền xác nhận/phát theo quy trình.
- [ ] Các action tồn dư đã có owner/hạn ở hệ thống follow-up.
- [ ] Lịch sử cập nhật, mốc trễ và nguồn chứng cứ đủ để postmortem không đổ lỗi.

## 14. Bài tập thực hành và gợi ý đánh giá

### Bài tập A — Phân loại bản ghi

Bạn nhận bốn tin nhắn: (1) “Có vẻ release mới làm DB quá tải”; (2) “Metric cho thấy p95 tăng lên 4 giây từ khoảng 09:15”; (3) “IC quyết định ưu tiên tắt feature flag sau khi được kiểm tra”; (4) “Operator tắt flag lúc 09:24, error rate chưa đổi”. Hãy phân loại thành **giả thuyết, quan sát, quyết định, hành động/kết quả** và nêu dữ liệu còn thiếu ở mỗi dòng.

*Gợi ý:* (1) là giả thuyết cần TL và trace xác minh; (2) là quan sát có nguồn/cửa sổ metric; (3) là quyết định cần owner, phạm vi, quyền và điều kiện dừng; (4) là hành động có timestamp và kết quả ban đầu, cần link change/metric để kết luận.

### Bài tập B — Giải quyết cập nhật trễ

Status page đã hứa cập nhật **11:00 ICT**. Đến 10:59, TL đang làm thay đổi production và chưa có số liệu mới. Timekeeper nên làm gì?

*Gợi ý:* Nhắc Communications Lead dùng thông tin đã xác minh, hỏi IC/TL ngắn gọn nếu an toàn, phát cập nhật đúng lịch nêu rõ “chưa có thay đổi đáng kể” nếu đúng thực tế. Nếu không thể phát, báo IC và ghi thời gian trễ cùng giờ hẹn mới; không tự đặt ETA khôi phục.

### Bài tập C — Tìm việc thiếu owner

Trong chat có lời nhắn “cần kiểm tra giao dịch trùng trước khi đóng”. Không ai nhận nhiệm vụ; IC chuẩn bị tuyên bố resolved vì 5xx đã trở về bình thường. Task Tracker cần làm gì?

*Gợi ý:* Ghi một action chưa có owner với DoD là kiểm tra duplicate và tác động nghiệp vụ; báo IC/TL đây là **khoảng trống kiểm chứng** cần xử lý hoặc chấp nhận rủi ro có thẩm quyền. Không tự đóng action cũng không tự thay IC quyết định resolved.

### Bài tập D — Tái dựng timeline

Log ứng dụng ghi thời gian **03:05 UTC**, dashboard người trực hiển thị **10:06 ICT**, còn Scribe nhập vào tài liệu lúc **10:09 ICT**. Cần lưu những mốc nào?

*Gợi ý:* 03:05 UTC tương đương 10:05 ICT nếu đồng hồ đồng bộ và timestamp có cùng ý nghĩa; 10:06 có thể là thời điểm quan sát trên dashboard, 10:09 là lúc ghi lại. Cần kiểm tra nguồn, độ trễ/cửa sổ lấy mẫu, ghi occurred_at/observed_at/recorded_at phù hợp và đánh dấu giả định thay vì coi mọi giờ là cùng một sự kiện.

### Bài tập E — Diễn tập chuyển ca

Hãy chuẩn bị handoff một phút từ một bản timeline và action tracker thật hoặc giả lập. Người nhận phải đọc lại **hai checkpoint gần nhất, ba blocker quan trọng và các nhiệm vụ còn chờ xác minh**. Tập đo xem có bỏ lỡ bản cập nhật khách hàng hay task nào bị đánh dấu hoàn tất khi chưa đạt DoD không.

## Ghi nhớ

**Scribe giữ lại điều đã xảy ra và bằng chứng; Timekeeper giữ nhịp các cam kết; Task Tracker bảo đảm mỗi việc có chủ, điều kiện hoàn thành và mốc kiểm tra.** Ba vai trò phục vụ IC, TL, Operator và Communications Lead bằng cách tạo một nguồn sự thật chung, tránh quyết định bị thất lạc và giúp các nhóm phối hợp dưới áp lực. Timeline trung thực, lịch cập nhật rõ và bảng nhiệm vụ kiểm chứng được là nền tảng để **giảm thiểu tác động, xác nhận khôi phục, bàn giao an toàn và học từ sự cố không đổ lỗi**.
