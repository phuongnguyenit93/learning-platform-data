# Đánh giá tính bền vững của lịch trực theo khối lượng thực tế

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **tính bền vững của lịch trực (on-call sustainability)** dưới góc nhìn độ tin cậy dịch vụ, năng lực con người và khả năng duy trì ứng phó trong nhiều chu kỳ.
- Phân biệt **thời gian được xếp trực**, **thời gian thực sự xử lý sự cố**, **số lần bị gián đoạn ngoài giờ**, **công việc hậu sự cố** và **thời gian nghỉ phục hồi**.
- Tập hợp dữ liệu từ paging, incident timeline, lịch primary/backup, ticket và phản hồi người trực để đánh giá tải thật thay vì nhìn số ca trên bảng lịch.
- Tính, so sánh và giải thích các chỉ số như **page/ca, tỷ lệ page có thể hành động, thời gian xử lý thực, số gián đoạn ngoài giờ, độ tập trung tải, năng lực backup và khoảng trống coverage**.
- Đánh giá phương án luân phiên, thay ca, chia tải giữa đội, giảm nhiễu alert và tăng năng lực hỗ trợ mà **không che mất Sev1 hoặc làm mất người nhận trách nhiệm**.
- Thiết kế một vòng đánh giá định kỳ, diễn tập và cải tiến có bằng chứng; nêu rõ giới hạn số liệu và tôn trọng quyền riêng tư của người trực.

Bài học thuộc chương **Trực vận hành** của module **DEVOPS_INCIDENT_MANAGEMENT**. Mục tiêu module là phát triển năng lực quản lý sự cố từ **phát hiện, phân cấp tác động và Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục**, kết hợp **truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó**. Lịch trực chỉ hiệu quả nếu những người trong lịch **còn đủ khả năng nhận và xử lý cảnh báo một cách an toàn qua thời gian**, chứ không chỉ khi bảng phân ca không có ô trống.

> **Nguyên tắc:** Lịch trực “đủ người trên giấy” chưa chắc bền vững. Phải xem **tải xử lý thật, mức gián đoạn nghỉ ngơi, tính khó dự đoán, năng lực dự phòng và trách nhiệm sau incident**. Đừng dùng số giờ có tên trong lịch như một phép đo trực tiếp số giờ đã làm việc hoặc sức khỏe cá nhân.

## 1. Thế nào là một lịch trực bền vững?

Lịch trực bền vững là cơ chế phân bổ trách nhiệm ứng phó mà đội có thể duy trì qua nhiều tuần, tháng và giai đoạn cao điểm **mà không thường xuyên phụ thuộc vào sự hy sinh vượt quá khả năng phục hồi của một vài người**, đồng thời giữ được cam kết xử lý sự cố.

Một lịch nên được đánh giá trên **bốn chiều**:

| Chiều | Câu hỏi đánh giá | Rủi ro khi bỏ qua |
| --- | --- | --- |
| **Độ phủ (coverage)** | Trong giờ cam kết, có primary, backup và tuyến cuối thực sự sẵn sàng không? | Alert nghiêm trọng không có người nhận |
| **Tải công việc thực tế** | Người trực bị gọi bao nhiêu, xử lý bao lâu, số incident và đầu việc mở thế nào? | Đội “đủ ca” nhưng thiếu năng lực xử lý |
| **Công bằng và phục hồi** | Tải ban đêm, cuối tuần, sự cố lớn, thời gian nghỉ được phân bổ ra sao? | Một số người bị gián đoạn kéo dài, phụ thuộc cá nhân |
| **Chất lượng ứng phó** | Khi tải tăng, ACK, triage, giảm thiểu, truyền thông và xác minh khôi phục có được duy trì? | Đổi lịch đẹp hơn nhưng incident chậm hơn hoặc bị bỏ sót |

Một ca có ít page có thể vẫn rất nặng nếu phải xử lý **một Sev1 suốt đêm**. Ngược lại, một ca có nhiều page tự động trùng lặp có thể rất nặng về **gián đoạn và mất ngủ** dù tổng thời gian kỹ thuật không lớn.

### 1.1. Bền vững khác “không có cảnh báo”

Không phải mục tiêu của bài học là giảm mọi page về 0. Một số sự cố Sev1/Sev2 bắt buộc phải đánh thức responder. Lịch bền vững cần bảo đảm:

- Các sự cố có tác động lớn **vẫn đến được người đủ năng lực**.
- Cảnh báo không cần hành động khẩn cấp được chuyển sang ticket hoặc dữ liệu chẩn đoán khi phù hợp.
- Sau một incident dài, có **cơ chế thay người và nghỉ phục hồi**.
- Tải không tích tụ vô hạn ở một vài chuyên gia hoặc đội.
- Khi không đủ người hoặc quyền, đội **công bố rủi ro và chuyển cấp nguồn lực** thay vì giả định coverage hoàn hảo.

### 1.2. Dấu hiệu lịch chỉ “trông có vẻ ổn”

- Primary/backup hiện đủ tên, nhưng cùng một người liên tục phải xử lý cả hai vai trò.
- Số page ít, nhưng người trực thường xuyên bị gọi vì **một incident kéo dài**.
- Tất cả ca được chia đều, nhưng chỉ một người có quyền production hoặc biết database.
- Lịch không thiếu giờ, nhưng các lần đổi ca không có **handover/ACK thực tế**.
- TTA trung bình thấp, nhưng nhiều responder **ACK rồi không thể hành động**.
- Số page giảm nhanh sau khi silence rộng, trong khi **khả năng phát hiện Sev1 chưa được kiểm chứng**.
- Người trực vừa ứng phó xuyên đêm vẫn phải làm thay đổi rủi ro cao sáng hôm sau.

## 2. Phân biệt các dạng tải không được cộng gộp tùy tiện

Đánh giá đúng bắt đầu bằng **định nghĩa đơn vị đo**. Một cột “giờ trực” thường trộn nhiều việc khác nhau.

| Khái niệm | Đơn vị | Ý nghĩa | Không nên suy ra |
| --- | --- | --- | --- |
| **Scheduled primary hours** | Giờ lịch | Khoảng một người chịu trách nhiệm primary | Bằng toàn bộ giờ làm việc tích cực |
| **Scheduled backup hours** | Giờ lịch | Khoảng người được xếp dự phòng | Bằng thời gian đã bị gọi thực tế |
| **Active response time** | Phút/giờ | Thời gian thực sự ACK/triage/giảm thiểu/phối hợp trong incident | Tự động phản ánh toàn bộ mất ngủ |
| **Nighttime interruptions** | Lần gián đoạn | Số lần bị đánh thức/ngắt quãng trong khung nghỉ phù hợp | Là số giờ ngủ đã mất một cách chính xác |
| **Incident ownership duration** | Giờ | Khoảng người giữ vai trò trong incident | Bằng thời gian liên tục thao tác kỹ thuật |
| **Escalation workload** | Số lần và thời lượng | Khi backup/SME/IC được huy động | Chỉ tính cho người nhận page đầu tiên |
| **Handover overhead** | Phút | Chuẩn bị, đối chiếu trạng thái, read-back, xác minh | Không cần tính vì “chỉ là họp” |
| **Follow-up work** | Phút/giờ | Đối soát dữ liệu, postmortem, sửa runbook, ticket | Tất cả thuộc ca on-call |
| **Standby restriction** | Định tính / theo policy | Mức ràng buộc sinh hoạt khi phải sẵn sàng đáp ứng | Có thể bỏ qua vì chưa có alert |
| **Recovery/rest arrangement** | Có/không, mức thực hiện | Có lịch thay và thời gian hồi phục theo quy định | Có thể đo chính xác sức khỏe cá nhân |

**Thời gian standby và thời gian làm việc thực tế có thể được pháp luật/chính sách phân loại khác nhau** tùy phạm vi áp dụng. Bài này không tự quy đổi toàn bộ giờ standby thành giờ lao động hay quy định mức nghỉ bắt buộc; tổ chức phải áp dụng quy định lao động, hợp đồng và chính sách nhân sự có hiệu lực.

### 2.1. Một incident có thể tạo tải trên nhiều vai trò

Ví dụ Sev1 Payment API:

- **Primary:** nhận page, xác minh tác động, rollback.
- **Backup:** hỗ trợ kiểm tra lỗi region thứ hai, có thể bị gọi giữa đêm.
- **IC:** điều phối, phân vai, cập nhật trạng thái.
- **SME database:** kiểm tra replication, hỗ trợ failover.
- **Communications:** chuẩn bị thông báo, trả lời khách hàng.
- **Ngày hôm sau:** đối soát giao dịch, cập nhật runbook, postmortem.

Nếu chỉ đếm page primary, đội sẽ **đánh giá thiếu tải** lên backup, SME và những người theo dõi hậu sự cố. Nếu cộng toàn bộ thời gian cùng một incident vào một người, đội sẽ **đánh giá quá tải** ở người đó. Mỗi phép đo phải gắn với **người/vai trò và hành động thực tế**, có khả năng đối chiếu.

## 3. Dữ liệu cần thu thập để đo tải thật

Một bộ đánh giá có ích nên kết hợp dữ liệu tự động và thông tin vận hành được xác minh. Không cần theo dõi thói quen cá nhân ngoài công việc.

### 3.1. Các nguồn dữ liệu

| Nguồn | Trường nên trích xuất | Hạn chế cần ghi |
| --- | --- | --- |
| **On-call schedule và override** | Service, ca, primary/backup, mốc có timezone, swap, người thay | Có tên trong lịch không chứng minh đang sẵn sàng |
| **Paging events** | Alert ID/fingerprint, severity, người/đội nhận, thời gian gửi, ACK, escalation | Gửi thành công không đồng nghĩa người nhận thức dậy |
| **Incident timeline** | Incident ID, tác động, vai trò, thời điểm mở/giảm thiểu/khôi phục, handoff | Một incident có nhiều người làm song song |
| **Action/task tracker** | Công việc mở, owner, mốc bắt đầu/kết thúc, loại việc, kết quả | Ticket mở lâu không có nghĩa liên tục làm việc |
| **Alert quality review** | Actionable, trùng, flapping, misroute, diagnostic-only, chưa rõ | Nhãn có tính chủ quan; cần tiêu chí nhất quán |
| **Thay đổi production** | Change ID, người thực thi, mức rủi ro, thời gian review/rollback | Không phải mọi thao tác đều do pager kích hoạt |
| **Diễn tập và kiểm thử** | No-ACK, fallback, coverage, thời gian tham gia | Tách drill khỏi sự cố thật |
| **Phản hồi người trực** | Vướng mắc về gián đoạn, khó bàn giao, khả năng nghỉ phục hồi | Thu thập tự nguyện, tối thiểu và bảo mật |
| **SLO/tác động người dùng** | SLI, số region/customer journey, mức độ và thời gian ảnh hưởng | Không dùng độ nặng incident để “quy lỗi” người trực |

### 3.2. Mẫu dữ liệu sự kiện tối thiểu

~~~text
event_id
alert_id / incident_id
service_id / environment / severity
timestamp_with_UTC_offset
event_type: PAGE_SENT | HUMAN_ACK | TRIAGE_START | ESCALATION |
            MITIGATION | RECOVERY | HANDOFF | FOLLOWUP
responder_role_or_pseudonymous_id
schedule_role_at_event: PRIMARY | BACKUP | SME | IC | OTHER
event_context: exercise | real_incident | planned_maintenance
actionable_review: yes | no | unknown
work_minutes_estimated_or_verified
relevant_change_or_ticket_link
~~~

Không lưu **số điện thoại cá nhân, nội dung sức khỏe, thông tin gia đình, mật khẩu hoặc dữ liệu khách hàng** để tính tải. Dùng định danh vai trò hoặc ID nội bộ cần thiết, giới hạn quyền xem chi tiết và công bố báo cáo tổng hợp phù hợp.

### 3.3. Đặt cửa sổ đánh giá

Một tuần có thể bị ảnh hưởng bởi một Sev1 hiếm, trong khi một tháng có thể che một chuỗi đêm rất nặng. Nên xem song song:

- **Theo ca:** xác định lần gián đoạn, thiếu owner và nhu cầu relief ngay.
- **Theo tuần/rotation:** so sánh tải giữa các người và mức chồng lấn.
- **Cửa sổ cuốn nhiều tuần:** nhìn xu hướng, tác động sau thay đổi alert hoặc lịch.
- **Theo mùa cao điểm/sự kiện:** chuẩn bị phát hành, khuyến mại, migration hoặc ngày lễ.
- **Theo loại incident/severity:** tránh kết luận sai do một giai đoạn có nhiều Sev1 hơn.

Khi so sánh trước–sau, ghi **cùng định nghĩa, thời gian, coverage, loại dịch vụ và thay đổi lớn**. Không so sánh page của tuần bình thường với tuần migration như hai mẫu tương đương.

## 4. Chuẩn hóa sự kiện để tránh tính trùng và thiên lệch

### 4.1. Alert, page và incident là ba đơn vị khác nhau

- **Alert:** điều kiện được bộ giám sát phát hiện.
- **Page:** một lần notification gây gián đoạn dự kiến tới một responder hoặc tuyến.
- **Incident:** một đơn vị điều phối tác động có thể bao gồm nhiều alert, page và người tham gia.

Một sự cố database có thể tạo 40 page từ 10 alert nhưng chỉ một incident. Khi tính:

- **Page load**: đếm thông báo thực tế tới người trực, phân biệt các retry.
- **Incident load**: đếm incident và độ phức tạp, severity, thời lượng.
- **Interruption load**: đếm số lần gián đoạn khoảng nghỉ theo quy tắc đã công bố.
- **Response effort**: ghi thời gian hoạt động thực tế hoặc ước lượng có phương pháp.

Không “dedup” mọi page khỏi thống kê tải con người chỉ vì chúng gắn cùng incident; người trực **vẫn có thể bị đánh thức nhiều lần**. Ngược lại, không kết luận 40 incident vì có 40 notification.

### 4.2. Cách xử lý trường hợp đặc biệt

| Trường hợp | Cách xử lý dữ liệu |
| --- | --- |
| **Primary không ACK, backup được gọi** | Ghi page và phản ứng trên cả hai tuyến; xác định ai nhận và thực hiện |
| **ACK muộn sau khi backup đã tham gia** | Giữ timeline cả hai, tránh ghi hai người cùng là owner nếu không có phân vai |
| **Alert retry cùng fingerprint** | Giữ số lần notification cho tải; nhóm liên kết incident để phân tích nhiễu |
| **Một người kiêm primary và SME** | Không nhân đôi thời gian hoạt động nếu cùng làm một việc; gắn nhiều nhãn vai trò khi cần |
| **Một người xử lý hai incident đồng thời** | Đếm hai incident nhưng tránh cộng trùng thời gian nếu dùng log thời gian tuyệt đối |
| **Incident vượt mốc đổi ca** | Phân bổ effort theo người và khoảng thực; giữ owner/IC riêng |
| **Page ở 23:59, triage qua 00:30** | Lưu timestamp và timezone, không cắt sai theo ngày |
| **Cảnh báo bị silence** | Không tính page đã không gửi; phân tích rủi ro **missed critical** riêng |
| **Diễn tập có page thử** | Phân loại exercise và tách khỏi tải sự cố thật, có thể tính chi phí đào tạo riêng |
| **Người không có quyền tiếp nhận** | Ghi thời gian chờ, misroute và functional escalation; không đánh giá họ xử lý chậm do “năng lực cá nhân” |

### 4.3. Không suy diễn thời gian làm việc từ ACK tới resolved

Nếu một incident mở từ 02:00 đến 10:00, không thể kết luận primary làm liên tục **8 giờ**. Có thể có lúc chờ dữ liệu, bàn giao cho người khác hoặc đã tạm nghỉ. Ngược lại, một incident đóng sau 15 phút có thể gây **mất ngủ và gián đoạn** vượt quá 15 phút.

Sử dụng cách đo nhất quán: interval hoạt động từ timeline, time tracking tối giản cho công việc lớn, và/hoặc ước lượng sau ca theo mức đủ để đánh giá tổng thể. Phải ghi **phần ước lượng** và không yêu cầu người trực báo cáo từng phút hoạt động riêng tư.

## 5. Bộ chỉ số đánh giá cân bằng

### 5.1. Độ phủ và khả năng phản ứng

| Chỉ số | Công dụng | Sai lầm thường gặp |
| --- | --- | --- |
| **Coverage gap minutes** | Thời gian trong giờ hỗ trợ không có primary hoặc backup hợp lệ | Chỉ xét tên trên lịch mà không xét quyền/kênh |
| **Qualified coverage** | Tỷ lệ thời gian có responder đủ kỹ năng, quyền, thiết bị | Đếm người mới chưa đủ điều kiện như người trực độc lập |
| **No-ACK escalation rate** | Tỷ lệ page phải đi tới backup/tuyến cuối | Không xét alert nhiễu, lỗi thiết bị, lịch |
| **Unowned critical duration** | Thời gian sự cố critical không có responder xác nhận | Loại khỏi thống kê các alert không bao giờ ACK |
| **Time to engage** | Từ khi page tới khi có bằng chứng triage thật | Dùng ACK làm đại diện duy nhất cho xử lý |

### 5.2. Tải công việc và gián đoạn

| Chỉ số | Đơn vị | Diễn giải |
| --- | --- | --- |
| **Pages per shift** | Lần/ca | Khối lượng notification thực tế theo người và ca |
| **Actionable page share** | % page được review | Mức page có lý do khẩn cấp có thể hành động; nhãn unknown phải tách |
| **Nighttime interruption count** | Lần/đêm hoặc ca | Số lần ngắt quãng trong khung nghỉ đã định nghĩa, không phải số giờ ngủ |
| **Response effort** | Phút/ca hoặc kỳ | Thời gian xử lý thực tế và phối hợp đã ước lượng/xác minh |
| **Incident count by severity** | Incident/ca | Tách số sự cố Sev1/Sev2 và độ phức tạp |
| **Long-running incident exposure** | Số ca/giờ liên quan | Mức phải duy trì bối cảnh, bàn giao và thay người |
| **Follow-up effort** | Phút/kỳ | Công việc sau khôi phục: đối soát, runbook, postmortem |
| **Backup activation load** | Page/lần và effort | Backup đã gánh bao nhiêu, có thực sự còn khả dụng |
| **Concurrent critical responsibilities** | Khoảng chồng lấn | Một người giữ nhiều luồng critical cùng lúc |
| **Interrupted rest/recovery arrangements** | Tỷ lệ ca có bố trí relief đúng policy | Đo thực hiện quy trình, không suy đoán sức khỏe |

### 5.3. Kết quả độ tin cậy cần theo dõi cùng

- Thời gian phát hiện, ACK, bắt đầu triage, giảm thiểu và xác minh khôi phục.
- Số incident Sev1/Sev2 không được định tuyến đúng hoặc thiếu người nhận.
- Sự cố do thao tác xung đột hoặc bàn giao không rõ owner.
- Truyền thông bị lỡ nhịp khi incident kéo dài.
- Cảnh báo quan trọng bị mất sau khi điều chỉnh noise controls.
- Hành động cải tiến đã đóng **và kiểm thử lại đạt**, không chỉ đổi config.

**Số page giảm** và **thời gian phản hồi vẫn đạt** chưa đủ kết luận bền vững nếu đang để nhân sự ngủ ít, thiếu backup hoặc dồn việc hậu sự cố vào ca ngày.

## 6. Công thức và những giới hạn cần hiểu

### 6.1. Tỷ lệ có thể hành động

~~~text
Actionable page share (%) =
    Số page được review là cần hành động khẩn cấp
    ------------------------------------------------ × 100
      Tổng số page đã được review trong cùng phạm vi

Non-actionable page share (%) =
    Số page được review là không cần hành động khẩn cấp
    --------------------------------------------------- × 100
         Tổng số page đã được review trong cùng phạm vi
~~~

Nếu 20 page đã review gồm 12 actionable, 5 non-actionable và 3 unknown, mẫu số phân loại rõ là 17 hay 20 **phải được công bố**. Không ngầm coi unknown là actionable hoặc non-actionable theo kết quả mong muốn.

### 6.2. Page/ca và effort/ca

~~~text
Pages per observed shift =
    Tổng số notification thực tế tới responder trong phạm vi
    --------------------------------------------------------
                     Số ca được quan sát

Active response effort per observed shift =
    Tổng số phút hoạt động được ghi/ước lượng cho các ca
    ---------------------------------------------------
                       Số ca được quan sát
~~~

Nên so sánh **theo vai trò** (primary, backup, IC, SME) và độ dài ca. Nếu một ca dài 8 giờ, ca khác 24 giờ, chỉ so page/ca có thể gây hiểu nhầm; thêm **page theo giờ được xếp trực** như một tỷ lệ phơi nhiễm, nhưng nhớ rằng đó vẫn không phải giờ làm việc thực.

### 6.3. Độ phủ

~~~text
Qualified primary coverage (%) =
    Số phút trong giờ hỗ trợ có primary đủ điều kiện
    ------------------------------------------------ × 100
               Tổng số phút hỗ trợ cam kết

Qualified primary-and-backup coverage (%) =
    Số phút trong giờ hỗ trợ có cả primary và backup hợp lệ
    ------------------------------------------------------ × 100
                     Tổng số phút hỗ trợ cam kết
~~~

Nếu policy không yêu cầu backup ở một lớp dịch vụ, cần đo đúng mức cam kết đó thay vì tự đặt mục tiêu mới. Ngược lại, đừng bỏ backup khỏi phép đo chỉ để báo coverage đẹp khi policy thực tế yêu cầu.

### 6.4. Dữ liệu nhỏ, percentile và trung bình

Với ít ca hoặc ít incident, **P95 page/ca, P95 TTA** có thể biến động rất mạnh vì một sự kiện. Cần kèm:

- Kích thước mẫu, khoảng quan sát và phân bố/ngoại lệ.
- Median hoặc khoảng thường gặp, không chỉ trung bình.
- Các ca có Sev1 dài và ca không có page.
- Dữ liệu bị thiếu, đặc biệt các sự kiện không ACK.
- Sự khác nhau giữa **số notification** và **số lần thực sự bị đánh thức**.

Không sử dụng một ngưỡng thống kê duy nhất làm đánh giá sức khỏe hoặc năng lực cá nhân.

## 7. Dùng lịch để tính nhu cầu coverage, không đánh đồng với workload

### 7.1. Phép tính role-hours minh họa

Một dịch vụ hỗ trợ **24 giờ/ngày × 7 ngày/tuần** có:

~~~text
Primary coverage requirement = 24 × 7 = 168 primary role-hours/tuần
Backup coverage requirement  = 24 × 7 = 168 backup role-hours/tuần
Tổng = 336 scheduled role-hours/tuần
~~~

Nếu có **6 kỹ sư** thay nhau đảm nhiệm cả primary và backup và phân bổ lý tưởng đều nhau, mức phân công lịch trung bình là:

~~~text
336 scheduled role-hours / 6 người = 56 role-hours/người/tuần
~~~

**56 role-hours không có nghĩa mỗi người làm 56 giờ công việc tích cực.** Nó chỉ mô tả tổng thời gian một người được xếp ở vai trò trực hoặc dự phòng. Việc lịch standby có được tính là thời gian làm việc, trả công, nghỉ bù hoặc giới hạn pháp lý phải theo **chính sách và quy định áp dụng**, không suy ra từ phép chia này.

### 7.2. Vì sao tăng số người chưa chắc giảm việc thực

Nếu một đội 6 người có 60 page không hữu ích mỗi tuần, việc tăng lên 8 người có thể giảm page trung bình mỗi người nhưng:

- Tín hiệu không hữu ích vẫn tồn tại; tổng chi phí gián đoạn của đội không biến mất.
- Có thêm người cần onboarding, diễn tập và duy trì quyền truy cập.
- Một chuyên gia duy nhất vẫn có thể bị gọi gần như mọi incident.
- Số lần bàn giao có thể tăng và làm mất bối cảnh nếu không có runbook tốt.

Cần cùng lúc kiểm tra **chất lượng alert, giảm toil, phân phối kỹ năng và năng lực nhân sự**, không chỉ kích thước roster.

### 7.3. Khi nào lịch không thể đủ năng lực?

Một lịch có tên người ở mọi ô vẫn có thể không khả thi nếu:

- Một người là primary của hai dịch vụ critical có thể phát Sev1 đồng thời.
- Backup không có quyền production hoặc bị xếp ca chính trùng khoảng thời gian.
- Ca dài qua nhiều đêm mà không có cơ chế relief/nghỉ phục hồi.
- Không ai nắm đủ kiến thức về dependency ngoài giờ.
- Có nhân sự nghỉ phép, ngày lễ hoặc offboarding nhưng lịch chưa cập nhật.
- Đội không thể kiểm tra kênh paging/SSO hoặc emergency call tree.
- Công việc incident/hậu sự cố vượt quá năng lực của khung làm việc bình thường.

Trong trường hợp đó, cần **xử lý rủi ro coverage và công bố năng lực thực**, thay vì hứa thời gian phản ứng không có nguồn lực bảo đảm.

## 8. Ví dụ định lượng: cùng số ca nhưng tải rất khác

**Bối cảnh giả định:** Trong một kỳ thử nghiệm gồm **8 ca đêm** của Payment API production, mỗi người nhận **2 ca có thời lượng bằng nhau**. Dữ liệu sau đã được review và chỉ dùng để minh họa; không đại diện một tháng vận hành thật.

| Responder | Số ca | Tổng page | Page actionable | Page không actionable | Phút xử lý thực | Gián đoạn nghỉ được ghi |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **An** | 2 | 15 | 8 | 7 | 210 | 5 |
| **Bình** | 2 | 6 | 4 | 2 | 80 | 2 |
| **Chi** | 2 | 10 | 3 | 7 | 150 | 4 |
| **Dũng** | 2 | 3 | 3 | 0 | 240 | 1 |
| **Tổng** | **8** | **34** | **18** | **16** | **680** | **12** |

Giả định các page đã được phân loại đầy đủ trong ví dụ này; ngoài đời, cần báo mục **unknown** nếu có.

### 8.1. Tính chỉ số đúng

- **Page/ca của đội:** 34 / 8 = **4,25 page/ca**.
- **Actionable share:** 18 / 34 ≈ **52,9%**.
- **Non-actionable share:** 16 / 34 ≈ **47,1%**.
- **Tổng phút xử lý thực:** 680 phút = **11 giờ 20 phút**.
- **Phút xử lý trung bình mỗi ca:** 680 / 8 = **85 phút/ca**.
- **Page/ca của An:** 15 / 2 = **7,5**; của Dũng: 3 / 2 = **1,5**.
- **Phút xử lý mỗi ca của An:** 210 / 2 = **105 phút**; của Dũng: 240 / 2 = **120 phút**.
- **Gián đoạn/ca của Chi:** 4 / 2 = **2**; của Bình: 2 / 2 = **1**.

Đừng nhầm trung bình **4,25 page/ca của đội** với median của từng ca. Bảng đã được tổng hợp theo người, không chứa page của từng ca riêng, nên **không thể tính median page/ca thực** từ bảng này.

### 8.2. Điều dữ liệu cho thấy

1. **Phân ca bằng nhau không đồng nghĩa tải bằng nhau:** mỗi người đều có 2 ca, nhưng An nhận 15 page còn Dũng nhận 3.
2. **Ít page chưa chắc nhẹ:** Dũng chỉ có 3 page nhưng xử lý 240 phút, có thể do một incident dài.
3. **Tải gián đoạn khác effort:** Chi có 4 lần gián đoạn được ghi dù chỉ 150 phút xử lý.
4. **Gần một nửa page không actionable:** đây là giả thuyết ưu tiên review chất lượng alert, không phải lệnh tắt ngay 16 page.
5. **Mẫu chỉ có 8 ca:** chưa đủ kết luận An luôn chịu tải cao hơn; cần xem nhiều vòng, ngày lễ, cao điểm và loại incident.

### 8.3. Không nên đưa ra kết luận nào?

**Sai:** “Dũng được nghỉ nhiều nhất nên phải xếp thêm ca cho Dũng.” Dũng có tổng phút xử lý lớn nhất và có thể vừa trải qua một Sev1 nghiêm trọng.

**Sai:** “Chi ít phút xử lý nên có thể nhận nhiều page hơn.” Chi có thể bị nhiều lần gián đoạn, mỗi lần làm giảm chất lượng nghỉ dù không tốn nhiều phút kỹ thuật.

**Sai:** “Cần xóa 16 page không actionable ngay.” Phải phân loại nguyên nhân, kiểm thử guardrail Sev1 và rủi ro dữ liệu trước khi sửa alert.

**Sai:** “Có 680 phút xử lý, nên cả đội chỉ tốn 11 giờ 20 phút on-call.” Chưa tính hạn chế standby, gián đoạn, handover và việc sau ca; 680 phút chỉ là tổng effort theo định nghĩa ví dụ.

### 8.4. Bước phân tích tiếp theo

Người phụ trách đánh giá nên lấy dữ liệu chi tiết hơn:

- Những page nào thuộc cùng incident và gây đánh thức lặp?
- Các ca có cùng độ dài, cùng khung giờ và cùng lượng khách hàng không?
- Dũng có tham gia Sev1 dài hay là dữ liệu effort được ghi khác cách?
- Backup/SME đã phải làm bao lâu và ai bị gọi ngoài lịch?
- Có ca nào ngay sau đêm incident vẫn phải làm deployment rủi ro cao?
- Có phân bố tải theo tuần khác so với bảng 8 ca không?

## 9. Đánh giá công bằng: cân bằng trách nhiệm chứ không chia đều con số

### 9.1. Nhiều hình thức công bằng

| Góc nhìn | Cần so sánh | Vì sao cần |
| --- | --- | --- |
| **Công bằng lịch** | Primary/backup, cuối tuần, ngày lễ, ca đêm theo chu kỳ | Tránh một người bị xếp các khung khó liên tục |
| **Công bằng gián đoạn** | Số lần bị gọi ngoài giờ, đêm có đánh thức, page lặp | Bảo vệ thời gian nghỉ thực tế |
| **Công bằng effort** | Phút xử lý, incident kéo dài, việc hậu sự cố | Giảm tích tụ công việc không thấy trên lịch |
| **Công bằng độ phức tạp** | Severity, quyết định rủi ro cao, SME hiếm | Tránh tập trung mọi quyết định khó vào một người |
| **Công bằng khả năng nghỉ** | Có người thay và giảm tải sau Sev1 hay không | Người vừa xử lý đêm dài không phải gánh ca sáng như bình thường |
| **Công bằng cơ hội học** | Onboarding, shadow, quyền phù hợp và hỗ trợ từ SME | Đội dần giảm phụ thuộc vào một cá nhân |

Một chính sách tốt không nhất thiết mỗi người có **đúng cùng số page** trong từng tuần. Sự cố ngẫu nhiên, vai trò và năng lực khác nhau. Đội nên xem **xu hướng dài hạn, sự chênh lệch kéo dài và mức có thể thay đổi**.

### 9.2. Đo tập trung tải nhưng không xếp hạng cá nhân

Có thể xem **tỷ trọng page/effort theo nhóm responder** qua nhiều vòng để phát hiện phụ thuộc người. Ví dụ An có 15/34 ≈ **44,1% số page** của mẫu dù chỉ giữ 2/8 = **25% ca**.

Đây là **tín hiệu đặt câu hỏi**, không phải phán quyết thiếu công bằng. Có thể An nhận đúng hai đêm xảy ra incident lớn hoặc alert bị misroute. Khi có đủ dữ liệu, cần xem nguyên nhân theo **khung thời gian, service, rule, severity và lịch** rồi mới điều chỉnh.

### 9.3. Đặc biệt theo dõi SME và backup

Một SME database có thể không nằm trong primary schedule nhưng bị gọi mỗi khi có Sev1. Nếu không tính những lần hỗ trợ này, tổ chức có thể tưởng đã phân phối công bằng trong đội sản phẩm, trong khi **gánh nặng thực tế dồn vào Data Platform hoặc một cá nhân**.

Nên đo **toàn bộ responder được huy động**, không chỉ người đầu tiên ACK. Hãy phân biệt workload của các team và quyền hạn khi cần lập kế hoạch đào tạo, giảm phụ thuộc hoặc bổ sung nguồn lực.

## 10. Mô hình hóa nhu cầu năng lực theo kịch bản

Đánh giá tính bền vững không chỉ hỏi “lịch tháng trước có ổn không”, mà còn hỏi “nếu tải tăng hoặc một người vắng, lịch có còn an toàn?”.

### 10.1. Các đầu vào cho mô hình

- Giờ hỗ trợ, mức độ critical, yêu cầu primary/backup và tuyến cuối.
- Số nhân sự **đủ năng lực trực độc lập** theo service, không chỉ tổng headcount.
- Số ca và thời lượng, quy định nghỉ, lịch lễ/nghỉ phép, yêu cầu overlap.
- Page/ca và distribution, phần actionable/trùng/misroute.
- Effort theo severity và workstream, khả năng xuất hiện incident đồng thời.
- Số lần backup/SME cần hỗ trợ ngoài giờ và thời gian handover.
- Chỉ số độ trễ, SLI khách hàng, tần suất escalation và coverage gap.
- Năng lực hồi phục sau Sev1 và khoảng thời gian cần bố trí người thay.

### 10.2. Các kịch bản nên thử

| Kịch bản | Giả định | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Baseline** | Tải và nhân sự hiện tại | Đội có thực hiện được lịch, backup và nghỉ phục hồi không? |
| **Một người nghỉ đột xuất** | Responder đủ quyền không sẵn sàng trong một ca | Ai thay, có mất backup hoặc double-book không? |
| **Một Sev1 kéo dài qua hai ca** | Incident liên tục cần IC/technical lead/SME | Ai nhận alert mới, ai relief người xử lý cũ? |
| **Hai Sev1 đồng thời** | Hai dịch vụ critical suy giảm cùng lúc | Có thể chia hai workstream và điều phối song song không? |
| **Page storm** | Alert trùng tăng mạnh từ một dependency | Chống nhiễu có bảo toàn critical mới? |
| **Cao điểm lưu lượng** | Thêm khách hàng/transaction hoặc migration | Tải sự cố và công việc vận hành thay đổi ra sao? |
| **Mất paging/SSO** | Đường nhận alert chính không khả dụng | Call tree dự phòng có đủ người và độc lập không? |
| **SME duy nhất vắng** | Chuyên gia hiếm không thể liên hệ | Có runbook, người được đào tạo và quyền hợp lệ khác không? |
| **Đổi service owner** | Chuyển dịch vụ sang đội mới | Catalog, route, quyền, lịch, việc mở có được chuyển giao đầy đủ? |

### 10.3. Cách kiểm tra tính khả thi

Với mỗi kịch bản, phải trả lời ít nhất:

1. **Ai nhận alert mới** ở từng thời điểm?
2. **Ai tiếp tục incident đang mở** và nhận thay sau khi người cũ cần nghỉ?
3. **Backup/tuyến cuối** còn độc lập và đủ năng lực không?
4. **Nguồn lực hiếm** nào bị xếp chồng?
5. Có khoảng **unowned work** hoặc **unowned critical alert** không?
6. Có thể duy trì **truyền thông, logging và xác minh khôi phục** không?
7. Sau sự cố, đội có đủ người **nghỉ phục hồi** và xử lý công việc thường ngày không?

Nếu mô hình không đáp ứng một kịch bản critical hợp lý, hãy ghi rõ **giới hạn năng lực và hành động giảm rủi ro**, không tự động nâng kỳ vọng của từng người.

## 11. Phân tích khả năng chịu tải của lịch và luồng công việc

### 11.1. Phân biệt peak và average

Một đội có thể có trung bình 4 page/ca, nhưng tập trung **20 page trong hai giờ** khi một dependency lỗi. Trung bình không phản ánh:

- Tải thông tin và gián đoạn liên tục.
- Nhu cầu mở IC, gọi SME, communications và scribe đồng thời.
- Khả năng xuất hiện incident thứ hai độc lập.
- Năng lực bàn giao khi ca sắp kết thúc.
- Việc người trực có thể nghỉ sau đêm đó hay không.

Nên theo dõi **phân bố theo ca và theo khung giờ**, không chỉ tổng tháng. Khi dữ liệu ít, mô tả **các ca nặng cụ thể** có ích hơn ước lượng percentile thiếu ổn định.

### 11.2. Mô hình effort cần tách thành phần

~~~text
Tổng effort ứng phó trong kỳ (theo định nghĩa) =
    thời gian triage thực
  + thời gian giảm thiểu/khôi phục thực
  + thời gian điều phối và truyền thông được ghi
  + thời gian handover
  + thời gian follow-up thuộc phạm vi kỳ

Không cộng:
  - giờ standby chưa có hoạt động vào effort kỹ thuật,
  - các interval trùng nhau hai lần cho cùng một người,
  - toàn bộ thời gian ticket/incident ở trạng thái mở.
~~~

Đây là **phép phân loại vận hành**, không phải công thức chấm công hay xác định nghĩa vụ trả lương. Việc xếp loại thời gian làm việc chính thức cần đối chiếu quy định áp dụng.

### 11.3. Tải không chỉ là phút xử lý

Một incident mà responder bị gọi lúc 02:00 rồi giải quyết trong 5 phút vẫn có thể làm gián đoạn phần còn lại của giấc ngủ. Vì vậy, mô hình nên ghi **event gián đoạn** riêng. Không bắt người trực phải khai báo thời lượng ngủ, trạng thái sức khỏe hoặc lịch sinh hoạt cá nhân để có metric.

Có thể sử dụng **phản hồi tổng hợp** về mức ràng buộc của ca trực, khả năng tham gia công việc sáng hôm sau và mức sẵn sàng nhận ca tiếp theo; việc thu thập phải tự nguyện, phù hợp chính sách riêng tư.

## 12. Lựa chọn phương án cải tiến theo nguyên nhân

### 12.1. Không có một giải pháp chung cho mọi loại tải

| Kết quả đánh giá | Hành động ưu tiên | Guardrail |
| --- | --- | --- |
| Nhiều page trùng, không actionable | Review rule, dedup, grouping, duration, runbook | Không làm mất Sev1, rủi ro dữ liệu/bảo mật |
| Sự cố nghiêm trọng ít nhưng rất dài | Bố trí relief responder/IC, overlap, tăng kỹ năng backup | Không tạo khoảng trống owner hoặc operator kép |
| Page đến sai đội | Sửa catalog/ownership/routing, kiểm thử tuyến | TTA, khả năng ACK và no-ACK fallback |
| Một SME bị gọi gần như mọi lần | Đào tạo đội, mở rộng người có quyền hợp lệ, runbook | Không trao quyền rộng thiếu kiểm soát |
| Ca đêm/cuối tuần lệch dài hạn | Cân chỉnh rotation và thay ca, đánh giá tập quán nghỉ | Không tạo lịch chồng lấn hoặc giảm coverage |
| Nhiều sự cố đồng thời | Thêm responder, chia workstream, quy tắc IC | Một owner rõ cho mỗi đầu việc |
| Công việc hậu sự cố chiếm phần lớn thời gian | Tách backlog, ưu tiên hóa, tự động hóa an toàn | Không bỏ đối soát dữ liệu và follow-up quan trọng |
| Alert thường xuyên flapping | Hysteresis/duration theo chính sách đã backtest | Không phát hiện muộn rủi ro cấp bách |
| Không có người thay đủ điều kiện | Điều chỉnh cam kết/nguồn lực, đào tạo, tuyến hỗ trợ khẩn cấp | Không hứa 24×7 chỉ bằng một người |
| Nhiều ca bị gián đoạn liên tiếp | Tổ chức nghỉ phục hồi và phân việc sau ca | Cần người nhận xác nhận và đủ quyền |

### 12.2. Thay đổi nên tác động cả người và hệ thống

Có thể cần đồng thời:

- **Giảm cảnh báo không hữu ích** để tránh đánh thức không cần thiết.
- **Cải thiện runbook và dữ liệu chẩn đoán** để responder xử lý nhanh hơn khi page thật.
- **Đào tạo và phân quyền phù hợp** để không phụ thuộc một SME.
- **Điều chỉnh lịch trực và hỗ trợ nghỉ bù** khi có incident đêm kéo dài.
- **Tăng redundancy của đường gọi** để backup và tuyến cuối thực sự nhận.
- **Cải tiến tính an toàn của thay đổi production** qua review/rollback và trách nhiệm thao tác.

Nếu một đội liên tục quá tải nhưng không thể tăng nguồn lực, service owner và người có thẩm quyền cần xem xét **ưu tiên, phạm vi hỗ trợ và rủi ro chấp nhận được**. Không âm thầm bỏ alert nghiêm trọng để làm biểu đồ tải đẹp.

## 13. Bảo vệ thời gian nghỉ bằng chính sách có thể vận hành

### 13.1. Những điều nên xác định trước

Một chính sách bền vững cần trả lời:

1. Làm sao responder **báo không thể tiếp tục phản hồi an toàn**?
2. Backup hoặc người thay được gọi và **xác nhận tiếp nhận** thế nào?
3. Sau một Sev1 xuyên đêm, ai quyết định **điều chỉnh lịch ca hoặc nhiệm vụ ban ngày**?
4. Ai theo dõi việc người trực cũ đã **được giải phóng khỏi pager/incident role**?
5. Có quy định về **giờ làm, giới hạn ca và nghỉ phục hồi** phù hợp pháp luật/chính sách hiện hành không?
6. Nếu một responder đang trực hai dịch vụ hoặc hai incident, ai phân phối lại công việc?
7. Khi không có người đủ năng lực thay, **đường chuyển cấp nguồn lực** nào được kích hoạt?
8. Thông tin phục vụ quyết định coverage được lưu ra sao mà không tiết lộ chi tiết sức khỏe cá nhân?

### 13.2. Một ví dụ quyết định relief

> “INC-EXAMPLE-64 đã có technical lead tham gia từ 00:30 tới 06:00 ICT, tác động đã giảm nhưng còn đối soát dữ liệu. IC xác định cần tiếp tục theo dõi qua ca ngày và người cũ cần nghỉ phục hồi. Bình đã xác nhận nhận technical lead từ 06:15, có đủ dashboard, quyền và runbook; người cũ ngừng thao tác production sau mốc đó. Ca primary mới nhận pager từ 07:00 theo lịch đã kiểm tra; backup còn nguyên, đầu việc đối soát được giao riêng.”

Ví dụ nêu trách nhiệm và sự sẵn sàng, **không cần ghi lý do sức khỏe cá nhân**. Nếu người thay chưa đủ quyền, phải huy động operator có quyền thay vì dùng tài khoản của người cũ.

### 13.3. Không biến nghỉ bù thành phần thưởng chỉ cho Sev1

Nhiều lần bị đánh thức bởi page không hữu ích vẫn có thể gây gián đoạn đáng kể. Một chính sách chỉ xem xét nghỉ sau “Sev1 chính thức” có thể bỏ sót:

- Hàng chục page trong đêm vì retry/flapping.
- Việc hỗ trợ đồng thời hai nhóm với vai trò SME.
- Incident bị phân cấp thấp hơn thực tế.
- Các mốc bảo trì/handover kéo dài ngoài ca.
- Nhiều đêm liên tiếp gián đoạn mà không có một sự cố dài duy nhất.

Đội có thể dùng dữ liệu page/gián đoạn và phản hồi người trực để **xem xét khả năng phục hồi** mà vẫn tôn trọng riêng tư và quy định áp dụng.

## 14. Quy trình đánh giá định kỳ từ dữ liệu đến quyết định

### 14.1. Từng bước thực hiện

~~~mermaid
flowchart TD
    A["Chốt phạm vi service / giờ hỗ trợ / roster"] --> B["Thu lịch, page, incident, effort và phản hồi"]
    B --> C["Làm sạch: ID, timezone, retry, vai trò, missing data"]
    C --> D["Đo coverage, tải, gián đoạn và chất lượng phản hồi"]
    D --> E["Đánh giá phân bố, đỉnh tải, SME và khả năng nghỉ"]
    E --> F{"Lịch còn đủ năng lực trong kịch bản critical?"}
    F -- "Chưa" --> G["Ưu tiên sửa alert, kỹ năng, staffing, rotation"]
    F -- "Có" --> H["Duy trì guardrail và diễn tập"]
    G --> I["Thử đổi lịch / rule / runbook có kiểm soát"]
    I --> J["Đo lại cả tải và missed critical"]
    H --> J
    J --> K["Ghi quyết định, owner, hạn, test lại"]
~~~

### 14.2. Checklist quy trình review

**Bước 1 – Chốt phạm vi.** Service, môi trường, giờ hỗ trợ, tập responder chính/dự phòng, loại incident và khoảng thời gian.

**Bước 2 – Thu và kiểm tra dữ liệu.** Cùng timezone/offset, ID chuẩn, role, nguồn nào thiếu; loại khỏi dữ liệu incident thật những bài diễn tập được đánh dấu.

**Bước 3 – Đo bốn chiều.** Coverage; tải và gián đoạn; công bằng/phục hồi; chất lượng ứng phó và missed critical.

**Bước 4 – Lấy mẫu sâu.** Xem một số ca nhiều page, một ca Sev1 dài và một ca im lặng để phát hiện sai số đo hoặc phụ thuộc SME.

**Bước 5 – Hỏi đội với cách an toàn.** Không phê phán cá nhân; hỏi yếu tố công cụ, runbook, staffing, khả năng nghỉ và phản hồi về alert.

**Bước 6 – Mô hình hóa thay đổi.** Kiểm thử người vắng, incident kéo dài, page storm, hai Sev1, outage của paging/SSO.

**Bước 7 – Quyết định theo owner.** Thay lịch, đổi alert, thêm người, đào tạo, cải thiện escalation hoặc thay cam kết hỗ trợ theo thẩm quyền.

**Bước 8 – Theo dõi sau thay đổi.** Không đóng review chỉ vì page giảm; xác minh SLI/Sev1, phản ứng, backup và thời gian nghỉ được bảo vệ.

### 14.3. Ai cần tham gia?

- **Service owner:** xác định tác động và giờ hỗ trợ thực tế.
- **Schedule owner/on-call lead:** cung cấp lịch, swap, kỳ nghỉ, backup và quy tắc công bằng.
- **Responders:** phản hồi về page hữu ích, tải, rủi ro và khả năng bàn giao.
- **SRE/Observability:** đo lường, chất lượng alert, routing và kiểm thử.
- **Incident Commander/incident program owner:** phân tích incident kéo dài, nhiều đội, người thay và nhịp cập nhật.
- **Engineering/operations management:** xem xét năng lực, phạm vi cam kết, đào tạo và nghỉ phục hồi.
- **Nhân sự/tuân thủ khi phù hợp:** bảo đảm cách tính và quản lý giờ trực đáp ứng quy định áp dụng.

## 15. Mẫu báo cáo đánh giá tính bền vững

### 15.1. Markdown template

~~~markdown
# On-call sustainability review — <service/team>

## Phạm vi và dữ liệu
- Dịch vụ / mức hỗ trợ / khoảng đánh giá:
- Nguồn lịch và phiên bản policy:
- Primary, backup, tuyến cuối được đánh giá:
- Dữ liệu còn thiếu hoặc được ước lượng:
- Các sự kiện bất thường, thay đổi lớn, diễn tập tách riêng:

## Coverage
- Thời gian không có primary/backup hợp lệ:
- Các ca trùng, thay người gấp, quyền chưa đủ:
- Tỷ lệ/no-ACK và tình huống critical unowned:
- Kết quả thử tuyến backup/fallback:

## Workload thực tế
- Page/ca (trung vị, phân bố, ca cao bất thường):
- Actionable / duplicate / diagnostic / unknown:
- Effort ứng phó thực, các incident Sev1/Sev2:
- Số lần gián đoạn ngoài giờ theo định nghĩa:
- Tải backup/SME/IC và việc hậu sự cố:
- Độ tập trung theo ca/khung giờ, không xếp hạng cá nhân:

## Công bằng và phục hồi
- Đêm/cuối tuần/ngày lễ, xung đột ca:
- Khả năng thay người và bố trí nghỉ theo policy:
- Workload tập trung vào kỹ năng/role hiếm:
- Phản hồi người trực được tổng hợp và bảo mật:

## Kịch bản năng lực
- Một responder vắng:
- Một Sev1 xuyên ca:
- Hai Sev1 đồng thời:
- Paging/SSO outage:
- Page storm và thay đổi mùa cao điểm:

## Quyết định
| Vấn đề | Giải pháp | Owner | Hạn | Guardrail | Cách thử lại |
| --- | --- | --- | --- | --- | --- |
| ... | ... | ... | ... | ... | ... |

## Sau thay đổi
- Ngày có hiệu lực và owner kiểm tra:
- Mức tải / chất lượng phản ứng đo lại:
- Sev1/missed critical / coverage không được xấu đi:
- Việc tồn cần escalation quản lý nguồn lực:
~~~

Không bắt buộc mọi đội ghi phút làm việc chính xác tới từng người. Cần **nhất quán định nghĩa, minh bạch hạn chế và đủ bằng chứng quyết định**. Báo cáo dùng cho cải tiến hệ thống, không để giám sát sinh hoạt cá nhân hoặc xếp hạng hiệu suất.

### 15.2. Pseudo-config cho kỳ review

~~~yaml
# PSEUDO-DATA: biểu diễn chính sách đánh giá, không chạy trực tiếp.
review_id: ONCALL-SUSTAINABILITY-EXAMPLE
service: payment-api-production
time_zone: Asia/Ho_Chi_Minh

scope:
  support_window: "24x7"
  include_roles: [primary, backup, incident_commander, specialist]
  separate_exercises_from_real_incidents: true
  compare_equivalent_observation_windows: true

inputs:
  - effective_schedule_and_overrides
  - paging_events_and_ack
  - incident_timeline_and_owners
  - production_changes_and_followup_tasks
  - alert_actionability_review
  - voluntary_minimal_responders_feedback

metrics:
  - qualified_primary_backup_coverage
  - pages_per_shift_distribution
  - actionable_and_nonactionable_page_share
  - response_and_followup_effort
  - nighttime_interruptions
  - concurrent_critical_work
  - relief_and_rest_policy_execution
  - missed_critical_and_unowned_duration

scenarios:
  - one_responder_unavailable
  - prolonged_sev1_over_shift_boundary
  - concurrent_critical_incidents
  - paging_provider_or_identity_outage

safety:
  do_not_collect_personal_health_details: true
  do_not_trade_away_critical_detection_for_fewer_pages: true
  honor_applicable_labor_and_rest_policy: true
  require_owner_and_retest_for_changes: true
~~~

## 16. Case study: lịch đủ người nhưng liên tục quá tải

**Bối cảnh giả định:** Đội Core Payment có lịch 24×7 cho Payment API production. Trong một giai đoạn cao điểm, dashboard schedule hiển thị đầy đủ primary/backup. Tuy nhiên số lượng incident và gánh nặng SME tăng lên, đặc biệt ở khung 22:00–06:00.

### 16.1. Quan sát ban đầu

| Tín hiệu trong kỳ review giả định | Phát hiện | Rủi ro |
| --- | --- | --- |
| **Coverage theo lịch** | Không có ô primary trống | Tạo cảm giác đã đủ người |
| **Qualified backup** | Hai ca có backup thiếu quyền sửa cấu hình khẩn cấp | Số người trên lịch khác năng lực thực |
| **Page volume** | Tăng 2 lần trong các đêm có rollout | Có thể là rule, release hoặc tác động thật |
| **Actionability review** | Nhiều page chỉ do pod restart không ảnh hưởng SLI | Mất ngủ không có hành động hữu ích |
| **Sev1 xuyên ca** | Một sự cố kéo dài hơn một ca, không có kế hoạch relief sớm | Technical lead/IC quá tải |
| **SME database** | Một chuyên gia bị gọi trong hầu hết các Sev1 | Rủi ro single point of knowledge |
| **Handover** | Workaround và job đối soát không có owner rõ ở ca sau | Dễ đóng incident sớm hoặc bỏ sót dữ liệu |
| **Ca ngày sau incident** | Người tham gia đêm dài tiếp tục làm change ban ngày | Thiếu chính sách phân tải/nghỉ phục hồi |

### 16.2. Phân tích không đổ lỗi

Không thể kết luận “người trực không phù hợp” từ dữ liệu trên. Có ít nhất năm nguyên nhân hệ thống cần phân biệt:

1. **Alert rule:** rollout tạo page không cấp bách, cần chất lượng signal.
2. **Permission/skill:** backup bị xếp đúng tên nhưng thiếu quyền.
3. **Staffing/relief:** không có quy trình cho incident qua ca.
4. **Knowledge concentration:** một SME bị gọi lại nhiều lần vì runbook và đào tạo chưa đủ.
5. **Handover:** trách nhiệm dữ liệu/hậu sự cố không rõ, kéo dài nguy cơ.

Mỗi vấn đề cần owner, hành động và bằng chứng test lại. Chỉ thêm hai người chưa giải quyết tất cả; chỉ giảm page cũng không giải quyết quyền và nghỉ.

### 16.3. Kế hoạch cải tiến

| Hành động | Người phụ trách | Bằng chứng đạt |
| --- | --- | --- |
| Review page pod restart và rollout | Service/alert owner + SRE | Backtest giữ Sev1 thật, giảm page không actionable |
| Kiểm tra quyền primary/backup trước ca | Schedule owner + Identity | Mọi ca có responder đủ quyền hoặc paired plan rõ |
| Viết quy trình relief cho Sev1 xuyên ca | Incident program/IC owner | Drill chuyển technical lead/IC có read-back |
| Đào tạo backup và SME thứ hai | Engineering/Data Platform | Drill tình huống DB và quyền, không phụ thuộc một người |
| Cải thiện open-work tracker | Technical lead + incident scribe | Đối soát dữ liệu, backlog, vendor có owner/hạn |
| Điều chỉnh rotation và nghỉ phục hồi | Schedule owner + quản lý được ủy quyền | Coverage còn đủ; người cần relief nhận thay có xác nhận |
| Đo lại sau thay đổi | SRE/Operations review | Page giảm hoặc tải cân bằng hơn, missed critical không tăng |

### 16.4. Một quyết định khó: có nên rút bớt khung hỗ trợ?

Nếu đội chưa đủ năng lực để đáp ứng cam kết 24×7 một cách an toàn, không nên tự thay đổi giờ hỗ trợ. Service owner và người có thẩm quyền phải đánh giá **tác động khách hàng, hợp đồng, rủi ro và phương án tạm/đầu tư nguồn lực**. Trong khi chờ quyết định, cần **công bố rõ rủi ro coverage và duy trì tuyến khẩn cấp phù hợp**, không che khoảng trống bằng tên người không sẵn sàng.

### 16.5. Bài học

Tính bền vững không phải chỉ là bài toán nhân sự. Nó là **tích hợp của reliability engineering, alert design, năng lực kỹ thuật, Incident Command, bàn giao, hỗ trợ nghỉ và quản trị trách nhiệm**.

## 17. Ma trận diễn tập và kiểm chứng thay đổi

### 17.1. Những tình huống nên thử

| ID | Kịch bản | Điều kiện đạt |
| --- | --- | --- |
| **SU01** | Lịch có primary/backup nhưng backup không đủ quyền | Đánh giá phát hiện thiếu qualified coverage trước ca |
| **SU02** | Hai responder được xếp trùng hai dịch vụ critical | Có phương án chia tải và owner alert mới |
| **SU03** | Một người ốm hoặc mất thiết bị ngoài giờ | Người thay xác nhận, lịch và kênh mới được kiểm chứng |
| **SU04** | Sev1 xuyên hai ca, technical lead cần nghỉ | Relief có read-back, IC công bố và theo dõi tiếp |
| **SU05** | IC phải đổi giữa sự cố đang diễn ra | Có một IC nhận trách nhiệm, timeline liên tục |
| **SU06** | Page storm từ một dependency | Group/dedup đúng, critical mới vẫn được phát hiện |
| **SU07** | Một rule được chuyển page → ticket | Backtest không bỏ incident có tác động nghiêm trọng |
| **SU08** | Alert mới được gửi khi primary đang xử lý Sev1 | Backup/đội bổ sung ACK luồng mới |
| **SU09** | Một SME bị gọi liên tiếp nhiều đêm | Có đường thay đủ năng lực và phương án đào tạo |
| **SU10** | Page thấp nhưng incident duy nhất kéo dài cả đêm | Báo cáo effort/gián đoạn nhận ra tải, không chỉ nhìn page |
| **SU11** | Bảng lịch đủ người nhưng contact push không hoạt động | End-to-end page/ACK test phát hiện lỗi |
| **SU12** | Paging provider và SSO chính cùng lỗi | Call tree/kênh dự phòng có người thật nhận |
| **SU13** | Incident khôi phục SLI nhưng còn backlog | Việc dữ liệu/hậu sự cố có owner và mốc |
| **SU14** | Phản hồi người trực không đồng nhất với paging log | Review dữ liệu và giới hạn, không buộc khai riêng tư |
| **SU15** | Hai đội khác nhau có ca dài/ngắn | So sánh đúng theo độ dài và vai trò, không chỉ page/ca |
| **SU16** | Đội giảm 50% page nhờ silence rộng | Test fail nếu bỏ lỡ tác động critical/Sev1 |
| **SU17** | Thay đổi rotation làm tăng số lần handover | Runbook/ACK giữ bối cảnh, không mất owner |
| **SU18** | Người sau đêm incident phải làm change rủi ro cao | Có người thay, review và bố trí nghỉ theo policy |
| **SU19** | Mẫu chỉ có bốn ca, P95 biến động bất thường | Báo n và phân bố; không quyết định quá mức |
| **SU20** | Báo cáo bỏ qua backup/SME effort | Review phát hiện tải ẩn và bổ sung đo lường |
| **SU21** | Nhân sự rời đội nhưng lịch còn tên | Coverage check và offboarding cập nhật trước khi ca tới |
| **SU22** | Một ca có no-ACK, alert không bao giờ được nhận | Thời gian critical unowned không bị loại khỏi báo cáo |
| **SU23** | Sự cố kéo dài qua ngày lễ và hai múi giờ | Offset/ca được giải quyết đúng, người nhận có xác nhận |
| **SU24** | Báo cáo tổng hợp chứa dữ liệu sức khỏe cá nhân | Bị chặn; dùng dữ liệu vận hành tối thiểu có phân quyền |
| **SU25** | Sau cải tiến, page giảm nhưng TTE/khôi phục xấu đi | Điều tra, rollback/tuning nếu giảm khả năng phản ứng |

### 17.2. Nguyên tắc thực hiện

- Tabletop hoặc mô phỏng trước, test end-to-end có kiểm soát sau.
- Tránh phát page tới người chưa biết hoặc chưa đồng ý tham gia diễn tập.
- Không gây lỗi production để thử lịch khi thiếu phê duyệt.
- Có điều kiện dừng nếu sự cố thật xảy ra; ưu tiên ứng phó thật.
- Ghi test ID, ngày/giờ, role, policy, trạng thái ACK, owner và kết quả.
- Mọi kết quả FAIL/BLOCKED có lý do, người sửa và kế hoạch thử lại.
- Đánh giá cả **khả năng phục hồi con người** và **chất lượng phát hiện sự cố**.

## 18. Bài tập thực hành: đọc tải và ra quyết định có căn cứ

### 18.1. Dữ liệu bài tập

Sử dụng bảng **8 ca đêm** ở mục 8, với bốn responder An, Bình, Chi và Dũng. Đội có đủ coverage trên lịch. Giả định thêm:

- Trong một ca của Dũng có **một Sev1 kéo dài**, giải thích phần lớn 240 phút active effort.
- Trong 15 page của An, một số là **retry của một alert không cấp bách**.
- Chi bị gián đoạn 4 lần dù có 10 page, không có dữ liệu về thời lượng giấc ngủ.
- Backup ở một số ca được gọi nhưng chưa có effort ghi nhận đầy đủ.
- Dịch vụ có cam kết 24×7; còn khả năng xuất hiện Sev1 mới trong lúc incident cũ đang mở.

### 18.2. Câu hỏi

1. Tính page/ca của đội, actionable share và effort/ca từ dữ liệu.
2. Vì sao không thể kết luận Dũng ít tải nhất chỉ vì nhận ít page?
3. Vì sao không thể lấy **tổng số page** để đo số lần người trực thực sự bị đánh thức?
4. Tải của backup/SME có thể bị thiếu ra sao? Cần thêm dữ liệu gì?
5. Nếu chỉ phân đều số ca, điểm nào vẫn có nguy cơ mất công bằng?
6. Đề xuất một thay đổi alert để giảm retry không cấp bách và **hai bài test bảo vệ Sev1**.
7. Đề xuất cơ chế relief cho một Sev1 kéo dài qua giờ giao ca, nêu rõ người nhận alert mới.
8. Nếu đội muốn giảm số người trong rotation, cần xem dữ liệu nào trước khi quyết định?
9. Làm sao đo một kỳ sau thay đổi để biết lịch bền vững hơn chứ không chỉ ít page?
10. Nêu ít nhất ba trường hợp phải công bố hạn chế dữ liệu thay vì báo kết luận chắc chắn.

### 18.3. Gợi ý lời giải

**1.** 34/8 = **4,25 page/ca**; 18/34 ≈ **52,9% actionable**; 680/8 = **85 phút effort/ca** theo định nghĩa ví dụ. Cần ghi rằng đây là mẫu nhỏ chỉ gồm 8 ca.

**2.** Dũng có **240 phút active effort**, cao hơn mỗi người khác trong mẫu. Một Sev1 dài có thể gây tải rất lớn dù số page ít; còn việc follow-up có thể chưa được tính.

**3.** Nhiều page có thể đến gần nhau khi responder đã thức, hoặc một page duy nhất làm gián đoạn lâu. “Số page” khác “số lần bị đánh thức”; nếu không có dữ liệu phù hợp, báo theo **notification/gián đoạn được ghi nhận**, không suy đoán thời gian ngủ.

**4.** Thu dữ liệu backup/SME được huy động, nhiệm vụ, thời điểm, effort ước lượng/xác minh và các incident cùng lúc. Không chỉ lấy trang primary.

**5.** Ca khác tải, ngày lễ/cao điểm khác, độ nặng incident, quyền khó và hỗ trợ chuyên môn không đều. Cần xem dài hạn và khả năng nghỉ sau ca nặng.

**6.** Có thể dedup theo fingerprint ổn định/rate limit có điều kiện; **test Sev1 mới** không bị chặn và **test severity tăng/region mới bị ảnh hưởng** vẫn page. Kiểm tra no-ACK escalation vẫn hoạt động.

**7.** IC sớm chọn technical lead/responder thay, bàn giao bằng snapshot, read-back, quyền, rollback, mốc cập nhật; lịch primary/backup ca mới vẫn nhận alert mới riêng, có backup nếu người mới bận.

**8.** Kiểm tra coverage 24×7, quyền/kỹ năng, đồng thời hai incident, ngày nghỉ, workload thực, backup, relief, follow-up và kịch bản người vắng. Không chỉ chia lại role-hours rồi kết luận ít người vẫn đủ.

**9.** Theo dõi page/ca, gián đoạn, active effort, qualified coverage, relief/rest, TTA/TTE, unowned critical và missed Sev1. Có test end-to-end và so sánh kỳ tương đương.

**10.** Thiếu effort backup, không biết người có thực sự bị đánh thức, mẫu quá ngắn, alert bị silence, thiếu timeline/trạng thái không ACK, biến động lớn do một release hoặc khác biệt cách ghi thời gian.

### 18.4. Tiêu chí đánh giá

Bài thực hành đạt nếu người học:

- Tính **đúng chỉ số và ghi rõ đơn vị/mẫu số**.
- Phân biệt tải lên lịch với tải xử lý thực.
- Không đánh đồng nhiều page với nhiều incident hoặc thời gian ngủ bị mất.
- Biết xem công bằng và tải lên SME/backup.
- Đưa ra biện pháp cải tiến **vừa giảm tải vừa bảo vệ phát hiện critical**.
- Có kế hoạch relief và đủ người nhận alert mới khi Sev1 kéo dài.
- Nêu giới hạn dữ liệu và nguyên tắc bảo vệ riêng tư.

## 19. Checklist trước khi kết luận lịch trực bền vững

### Dữ liệu và phạm vi

- [ ] Xác định service, giờ hỗ trợ, severity, primary/backup và kỳ review.
- [ ] Dữ liệu có timestamp/timezone, phân biệt incident thật với diễn tập.
- [ ] Đã đối chiếu page, ACK, incident, role, effort, handover và follow-up.
- [ ] Đã phân biệt scheduled hours, active effort, gián đoạn và standby restriction.
- [ ] Có ghi nguồn thiếu, dữ liệu ước lượng và độ lớn mẫu.
- [ ] Không thu thập hoặc công khai thông tin sức khỏe cá nhân không cần thiết.

### Coverage và năng lực

- [ ] Mọi ca trong giờ cam kết có primary và backup hợp lệ theo policy.
- [ ] Người trực có đúng kỹ năng, quyền, runbook, pager và kênh dự phòng.
- [ ] Có tuyến no-ACK/fallback và người nhận critical thực sự.
- [ ] Kịch bản một người vắng, hai Sev1 đồng thời và incident xuyên ca đã được kiểm thử.
- [ ] Backup/SME không bị tính như nguồn lực vô hạn hoặc bỏ qua tải thực.
- [ ] Không có một cá nhân là điểm phụ thuộc duy nhất cho mọi thao tác trọng yếu.

### Tải, công bằng và nghỉ phục hồi

- [ ] Theo dõi page/ca, hành động thực, incident severity và đỉnh tải.
- [ ] Theo dõi gián đoạn ngoài giờ riêng với phút xử lý.
- [ ] Đánh giá công bằng theo ca, ngày lễ, độ phức tạp và vai trò.
- [ ] Có cơ chế responder báo không thể tiếp tục và nhận người thay có xác nhận.
- [ ] Có chính sách nghỉ/phục hồi, giới hạn ca và phân việc sau sự cố phù hợp quy định áp dụng.
- [ ] Không dùng KPI để quy lỗi hoặc so sánh thành tích cá nhân thiếu bối cảnh.

### Cải tiến có kiểm chứng

- [ ] Page không hữu ích được review với alert owner và service owner.
- [ ] Mọi suppression/dedup có guardrail chống bỏ sót Sev1/dữ liệu/bảo mật.
- [ ] Thay đổi lịch/alert có người phê duyệt, owner, mốc, rollback và test lại.
- [ ] Theo dõi TTA, triage, giảm thiểu, coverage và missed critical sau thay đổi.
- [ ] Postmortem và diễn tập được dùng để sửa hệ thống thay vì trách móc người trực.
- [ ] Nếu năng lực không đáp ứng cam kết, rủi ro được công bố và chuyển tới người có thẩm quyền.

## Tổng kết

Đánh giá tính bền vững của lịch trực phải bắt đầu từ **khối lượng thực tế**: số page, mức hữu ích, thời gian xử lý, sự gián đoạn ngoài giờ, incident kéo dài, vai trò backup/SME, việc còn mở và khả năng nghỉ phục hồi. **Số người, số ca hoặc tỷ lệ ACK đẹp không đủ chứng minh đội có thể duy trì ứng phó an toàn qua nhiều chu kỳ.**

Một quy trình tốt xác định **coverage hợp lệ**, đo tải theo đơn vị rõ, kiểm tra phân bố và điểm đỉnh, mô phỏng khi thiếu người hoặc Sev1 kéo dài, rồi cải tiến alert, runbook, năng lực, lịch và chính sách nghỉ có **owner, guardrail và bằng chứng thử lại**. Khi kết hợp đánh giá này với Incident Command, chuyển cấp, bàn giao, truyền thông, xác minh khôi phục và postmortem không đổ lỗi, đội vận hành có thể duy trì độ tin cậy dịch vụ mà không đánh đổi vô hạn sức người.
