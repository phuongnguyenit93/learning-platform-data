# Đặt nhịp cập nhật theo mức nghiêm trọng và diễn biến thực tế

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **nhịp cập nhật (update cadence)** trong Incident Command là gì và vì sao sự cố cần các mốc thông tin định kỳ bên cạnh cảnh báo theo sự kiện.
2. Thiết lập nhịp cập nhật dựa trên **severity, mức ảnh hưởng, tốc độ thay đổi, độ bất định, giai đoạn ứng phó và nhu cầu từng nhóm nhận tin**, thay vì áp một khoảng thời gian cho tất cả.
3. Phân biệt **mốc cập nhật nội bộ, mốc báo việc của từng owner, thông báo cho các bên liên quan, thông báo khách hàng** và **ETA khôi phục**.
4. Xác định các sự kiện buộc **cập nhật ngay** trước lịch; điều chỉnh nhịp khi nâng/hạ severity hoặc chuyển sang theo dõi phục hồi.
5. Viết thông điệp nhất quán khi có tin mới, không có tin mới, số liệu mâu thuẫn, công cụ giám sát mất dữ liệu hoặc người chịu trách nhiệm cập nhật vắng mặt.
6. Duy trì và đánh giá được cơ chế cập nhật từ lúc tuyên bố sự cố đến xác nhận khôi phục, bàn giao và postmortem không đổ lỗi.

Bài học thuộc chương **Điều phối ứng phó** của năng lực **DEVOPS_INCIDENT_MANAGEMENT**: quản lý sự cố dịch vụ từ phát hiện, phân cấp ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; truyền thông khẩn cấp, viết postmortem không đổ lỗi, cải tiến runbook và diễn tập. Nhịp cập nhật là cơ chế giữ **một bức tranh chung** khi nhiều nhóm đang hành động song song.

> **Nguyên tắc cốt lõi:** Cam kết **khi nào sẽ có bản cập nhật tiếp theo** ngay cả khi chưa biết khi nào dịch vụ phục hồi. Tin có ảnh hưởng lớn phải được báo **ngay khi được xác minh đủ để hành động**, còn nhịp định kỳ giúp mọi người biết quá trình ứng phó vẫn được điều phối.

## 1. Nhịp cập nhật là gì?

**Nhịp cập nhật** là lịch và quy tắc phát hành thông tin trong vòng đời sự cố. Nó gồm:

- **Tần suất/cadence:** khoảng cách dự kiến giữa các lần tổng hợp tình trạng.
- **Mốc kế tiếp (`next_update_at`):** thời điểm cụ thể mà người nhận có thể chờ một thông điệp mới.
- **Người chịu trách nhiệm:** ai tổng hợp, duyệt và gửi bản cập nhật.
- **Đối tượng/kênh:** chỉ huy ứng phó, nhóm kỹ thuật, hỗ trợ khách hàng, lãnh đạo, đối tác hay người dùng.
- **Sự kiện phá lịch:** điều gì phải thông báo ngay, không chờ đến mốc định kỳ.
- **Quy tắc đổi nhịp:** khi severity, tác động, rủi ro hoặc giai đoạn ứng phó thay đổi, ai quyết định điều chỉnh và công bố thế nào.

Nhịp cập nhật **không phải** lịch họp bắt buộc tất cả kỹ sư phải dừng để nói chuyện. IC có thể tổng hợp bằng bảng hành động, tin nhắn có cấu trúc và một cuộc đồng bộ ngắn; các nhóm vẫn tiếp tục điều tra hoặc giảm thiểu nếu không cần tham dự.

Một phản ứng tốt có cả **lịch định kỳ** và **đường báo khẩn theo sự kiện**. Chỉ dùng lịch sẽ khiến thay đổi quan trọng được thông báo quá muộn. Chỉ báo khi có tin mới sẽ khiến người liên quan không biết đội ngũ đang hoạt động hay đã mất liên lạc.

### 1.1. Mỗi nhịp trả lời một câu hỏi khác nhau

| Loại nhịp | Câu hỏi cần trả lời | Người phát hành chính |
| --- | --- | --- |
| **Báo công việc (`report_by`)** | Nhiệm vụ A đang ở đâu, có bằng chứng, blocker hay quyết định cần hỗ trợ không? | Owner từng nhiệm vụ gửi Ops/IC. |
| **Đồng bộ chỉ huy / SITREP** | Tác động, mục tiêu ưu tiên, rủi ro và hành động tiếp theo của toàn sự cố thay đổi ra sao? | IC hoặc Scribe theo phân công; IC chịu trách nhiệm nội dung quyết định. |
| **Cập nhật nội bộ cho các bên liên quan** | Các đội phụ thuộc, CS, vận hành kinh doanh hoặc người quản lý cần biết điều gì để phối hợp? | Communications Lead (Comms) với IC. |
| **Cập nhật khách hàng / status page** | Dịch vụ nào bị ảnh hưởng, tiến độ giảm thiểu, hướng dẫn an toàn và lần cập nhật sau là gì? | Người có quyền công bố theo chính sách, phối hợp Comms. |
| **Báo ngay theo sự kiện** | Có thay đổi nghiêm trọng nào cần hành động hoặc sửa thông tin đã phát? | Người phát hiện báo IC/owner liên quan ngay; Comms phát tin phù hợp sau xác minh/phê duyệt cần thiết. |
| **Bàn giao ca** | Người nhận trách nhiệm mới có đủ trạng thái, quyết định và mốc thông tin đang cam kết không? | Người bàn giao và người nhận ACK, IC/Scribe cập nhật. |

Những nhịp này có thể trùng giờ nhưng **không đồng nghĩa một người phải gửi cùng một bản tin cho tất cả**. Đối tượng khác nhau cần độ sâu và quyền truy cập khác nhau, còn **dữ kiện nền tảng phải nhất quán**.

### 1.2. Những mốc thời gian không được đánh đồng

- `detected_at`: khi phát hiện tín hiệu.
- `declared_at`: khi sự cố được tuyên bố chính thức.
- `as_of`: thời điểm bản tóm tắt mô tả tình trạng.
- `observed_window`: khoảng thời gian mà số liệu thống kê áp dụng.
- `published_at`: khi thông báo thực sự được gửi/hiển thị.
- `next_update_at`: mốc đã cam kết cập nhật lần tiếp.
- `report_by`: thời điểm chủ nhiệm vụ phải báo tình hình.
- **ETA khôi phục:** thời gian ước lượng dịch vụ phục hồi, chỉ nêu khi có cơ sở.

Ví dụ, “SITREP `as_of 09:20`, metrics cửa sổ `09:15–09:19`, phát lúc `09:22`, cập nhật tiếp `09:32 ICT`” là thông tin rõ. **`09:32` là giờ cập nhật, không phải cam kết khôi phục**.

Ưu tiên lưu timestamp ISO 8601 có offset hoặc UTC trong hệ thống (ví dụ `2026-04-16T09:22:00+07:00`). Nếu hiển thị cho đội tại Việt Nam, ghi **ICT (UTC+07:00)**. Khi khán giả ở nhiều múi giờ, nên dùng một múi giờ chuẩn và tránh các cụm “mười phút nữa” không có mốc tuyệt đối.

## 2. Cơ sở chọn nhịp: severity và những gì đang diễn ra

Severity là điểm xuất phát hợp lý: sự cố nghiêm trọng thường cần **ra quyết định và chia sẻ thông tin thường xuyên hơn**. Tuy vậy, severity không đủ để chọn cadence.

Một sự cố `SEV-2` đang lan rộng nhanh, xuất hiện khả năng mất dữ liệu có thể cần nhịp xử lý tức thời tương đương sự cố mức cao hơn trước khi việc đổi cấp chính thức hoàn tất. Ngược lại, sau khi giảm thiểu ổn định, sự cố còn theo dõi dài có thể giảm nhịp họp chỉ huy dù vẫn phải giữ cam kết cập nhật cho khách hàng.

### 2.1. Các biến cần cân nhắc

| Biến | Khi nào nên tăng nhịp? | Khi nào có thể xem xét giảm nhịp? |
| --- | --- | --- |
| **Severity và quy mô ảnh hưởng** | Chức năng trọng yếu ngừng trên diện rộng, tác động tài chính/dữ liệu hoặc người dùng lớn | Ảnh hưởng đã được kiểm soát, phạm vi thu hẹp có chứng cứ. |
| **Tốc độ thay đổi** | Error rate, latency, backlog hoặc phạm vi vùng thay đổi nhanh | Chỉ số ổn định qua cửa sổ quan sát phù hợp. |
| **Độ bất định và rủi ro** | Chưa rõ tính toàn vẹn dữ liệu, khả năng lan rộng, tính hiệu quả của biện pháp | Các giả thuyết/rủi ro chính đã được kiểm tra và có guardrail. |
| **Giai đoạn** | Vừa tuyên bố, đang chọn mitigation, thay đổi production có nguy cơ cao | Đang monitoring sau mitigation, chưa có dấu hiệu tái phát. |
| **Số nhóm và phụ thuộc** | Nhiều nhóm phải ra quyết định phối hợp, thay đổi tài nguyên chung | Owner, hành động và phụ thuộc đã rõ; phần lớn việc có thể theo dõi bất đồng bộ. |
| **Nhu cầu người nhận** | CS cần hướng dẫn an toàn, khách hàng đang chịu ảnh hưởng lớn, quyết định kinh doanh đang chờ | Chỉ còn theo dõi theo mốc được hứa, không cần hành động tức thời. |
| **Quy định/chính sách** | SLO, SLA, cam kết status page hoặc nghĩa vụ thông báo đặt yêu cầu riêng | Chỉ được thay đổi khi chính sách cho phép và đã công bố lại mốc. |

Một số biến có thể xung đột. Chẳng hạn IC cần nhận tin rất nhanh để quyết định rollback, nhưng việc buộc toàn bộ SME điền báo cáo dài mỗi vài phút có thể **làm chậm khắc phục**. Giải pháp là cập nhật ngắn, rõ người tổng hợp và báo sự kiện lớn ngay; điều chỉnh độ dài và kênh, không tăng số cuộc họp một cách máy móc.

### 2.2. Ma trận cadence tham khảo, không phải tiêu chuẩn bắt buộc

Bảng dưới đây **chỉ là ví dụ thiết kế runbook**. Các khoảng thời gian không phải yêu cầu mặc định của ngành, không thay thế severity policy, SLO/SLA, hợp đồng khách hàng hoặc nghĩa vụ pháp lý của tổ chức.

| Trạng thái minh họa | Đồng bộ IC/SITREP nội bộ | Bản tin bên liên quan/khách hàng* | Cách vận hành |
| --- | --- | --- | --- |
| **SEV-1, ảnh hưởng lớn và biến động nhanh** | Có thể cần bản tin ngắn mỗi **5–10 phút** cùng báo khẩn theo sự kiện | Ví dụ **15–30 phút**, hoặc nhanh hơn theo chính sách và ảnh hưởng | IC ưu tiên tình trạng, quyết định, blocker; Comms có nguồn dữ kiện hiện hành. |
| **SEV-2, ảnh hưởng đáng kể nhưng có thể điều phối theo nhịp** | Ví dụ **10–20 phút** | Ví dụ **30–60 phút**, nếu chính sách yêu cầu thông báo | Theo dõi task `report_by` và điều chỉnh nhanh nếu rủi ro tăng. |
| **SEV-3, ảnh hưởng giới hạn/đã kiểm soát** | Có thể cập nhật theo cột mốc hoặc ví dụ **30–60 phút** khi đang xử lý | Theo ngưỡng ảnh hưởng và quy tắc công bố riêng | Tránh họp không cần thiết; vẫn giữ owner và mốc kiểm tra. |
| **Đã giảm thiểu, đang xác minh/monitoring** | Theo cửa sổ quan sát và rủi ro tái phát | Tiếp tục đúng mốc đã hứa; thông báo trạng thái khi đủ bằng chứng | Ghi rõ ai theo dõi và điều kiện mở lại nhịp dày. |

\* Không phải mọi incident đều cần status page công khai. **Một khi đã cam kết thông báo với đối tượng nào**, phải thực hiện hoặc công bố rõ thay đổi lịch theo quyền được giao. Các tổ chức có thể dùng dải khác hoàn toàn; **nguy cơ dữ liệu/an ninh và quy định pháp lý** có thể yêu cầu một luồng thông báo chuyên biệt, hạn chế người nhận.

Những con số minh họa chỉ giúp thấy quan hệ: tần suất cho **quyết định nội bộ** thường dày hơn thông tin **đối ngoại**, vì các bên cần lượng chi tiết khác nhau. Không suy ra mọi bản tin nội bộ phải chờ đúng 5 phút hay thông báo đối ngoại luôn chậm hơn.

### 2.3. Không lấy nhịp làm mục tiêu riêng

Mục đích cadence là hỗ trợ **giảm thời gian ảnh hưởng, giảm độ bất định và giữ niềm tin của người liên quan**. Một nhịp “mỗi 5 phút” không hữu ích nếu IC phải dừng Ops làm việc chỉ để hỏi lại cùng một câu. Có thể điều chỉnh bằng:

- Chỉ yêu cầu **thay đổi kể từ lần trước**, không đọc toàn bộ timeline.
- Cho owner báo bất đồng bộ theo mẫu một đoạn, Scribe/IC tổng hợp.
- Tách cuộc họp xử lý blocker ngắn khỏi cập nhật status page.
- Giữ nguồn dữ kiện chuẩn với link dashboard/timeline.
- Dồn câu hỏi không khẩn của stakeholder về Comms để giảm gián đoạn Ops.

## 3. Phân loại các sự kiện phải thông báo ngay

**Cập nhật theo sự kiện (event-driven update)** có ưu tiên hơn lịch định kỳ khi sự kiện thay đổi hành động, đánh giá rủi ro hoặc thông tin đã công bố. Nó không nhất thiết là một bản SITREP dài: người phát hiện gửi tín hiệu rõ, IC quyết định phối hợp, Comms xử lý đối tượng nhận.

### 3.1. Những trigger điển hình

| Sự kiện | Phải báo ai ngay? | Nội dung tối thiểu |
| --- | --- | --- |
| Ảnh hưởng lan sang vùng/dịch vụ mới hoặc tăng mạnh | IC, Ops, chủ dịch vụ; Comms khi tác động đến người nhận tin | Nguồn, thời điểm, phạm vi mới, mức chắc chắn, hành động trước mắt. |
| Phát hiện rủi ro mất/ghi trùng/lộ dữ liệu | IC, người phụ trách an toàn dữ liệu/Security và Ops theo playbook | Bằng chứng phù hợp quyền, guardrail, việc cần dừng, người có thẩm quyền. |
| Severity thay đổi hoặc chính sách yêu cầu escalation | IC, các vai trò nhận điều phối, Comms và đầu mối quản lý | Cấp cũ/mới, căn cứ, thời điểm, tác động lên cadence và lực lượng. |
| Mitigation không hiệu quả hoặc làm xấu tình hình | IC, Ops, owner hành động xung đột | Kết quả đo trước/sau, điều kiện dừng, phương án đảo ngược/escalation. |
| Có quyết định thay đổi production quan trọng | IC, Ops, Scribe; Comms nếu ảnh hưởng khách hàng | Phương án, quyền phê duyệt, executor, blast radius, điểm đo. |
| Có bằng chứng quan trọng bác bỏ giả thuyết | IC, Investigation/Ops | Nguồn, giả thuyết bị loại, hệ quả với kế hoạch. |
| Đạt điều kiện giảm thiểu/khôi phục hoặc tái phát | IC, Ops, Comms | Bằng chứng, cửa sổ xác minh, còn rủi ro nào và trạng thái chính thức. |
| Mất kênh/công cụ thông tin chính | IC, Scribe, Comms và người trực liên quan | Kênh dự phòng, owner, mốc tiếp, cách đồng bộ lại timeline. |

**Nguyên tắc phân quyền:** với nghi vấn an ninh, dữ liệu cá nhân hoặc thông tin pháp lý nhạy cảm, dùng playbook và kênh hạn chế phù hợp. “Báo ngay” không có nghĩa phát công khai chi tiết chưa được phê duyệt; có thể thông báo ảnh hưởng ở mức được phép trong lúc xử lý chứng cứ ở kênh riêng.

### 3.2. Sự kiện lớn xảy ra giữa hai kỳ: xử lý lịch thế nào?

Ví dụ bản tin nội bộ tiếp theo đã hẹn **09:30 ICT**, nhưng lúc **09:23** Ops phát hiện rollback gây lỗi mới:

1. Người phát hiện gửi `[RISK]` hoặc `[EVENT]` vào kênh chính **ngay**.
2. IC quyết định hành động, cập nhật SITREP hoặc phát cảnh báo ngắn với dữ kiện đã biết.
3. Comms xác định bên nào phải nhận tin ngay theo chính sách; không để họ đợi tới 09:30 nếu rủi ro làm thay đổi hướng dẫn an toàn.
4. **Mốc 09:30 vẫn còn hiệu lực nếu chưa có thông báo thay đổi lịch rõ ràng.** Bản tin 09:23 không tự động “xóa” lời hứa 09:30.
5. Nếu IC/Comms chủ động đặt nhịp mới, công bố chính xác mốc cập nhật mới, kênh và người chịu trách nhiệm.

Điều này giải quyết một lỗi thường gặp: đội ngũ có tin đột xuất rồi âm thầm tính lại đồng hồ, khiến khách hàng/CS chờ đến giờ đã hứa mà không thấy bản tin.

## 4. Thiết lập cadence ở thời điểm tuyên bố sự cố

Trình tự có thể dùng trong runbook:

1. **Tra cứu chính sách:** lấy severity hiện hành, yêu cầu status page/hợp đồng và cadence theo từng đối tượng. Nếu severity còn tạm, dùng đánh giá rủi ro thận trọng và xem lại khi có chứng cứ.
2. **Chọn người chịu trách nhiệm:** IC chốt nhịp chỉ huy; Comms sở hữu lịch gửi đến stakeholder/khách hàng; Ops/Investigation giao các task có `report_by`. Scribe duy trì timeline.
3. **Chọn điểm cập nhật đầu tiên:** thời điểm cụ thể, có múi giờ; không dùng “sẽ cập nhật sớm” mà không có giới hạn.
4. **Xác định nguồn thông tin:** incident ID, kênh, bản SITREP hiện hành, metrics/nguồn kiểm chứng, quyết định và danh sách task mở.
5. **Công bố trigger báo ngay:** ảnh hưởng mở rộng, severity thay đổi, rủi ro dữ liệu, rollback thất bại, khôi phục được xác nhận.
6. **Kiểm tra tính khả thi:** owner có ACK không, có backup không, mốc báo của Ops có đủ sớm để Comms tổng hợp không?
7. **Ghi vào incident record:** giờ, cadence, người sở hữu, đường dẫn, lý do hoặc điều kiện đổi nhịp.

### 4.1. Mẫu ghi lịch cập nhật ban đầu

```text
[UPDATE CADENCE] INC-20260416-0042 | 09:15 ICT (UTC+07:00)
Severity: SEV-2 (tạm) | State: INVESTIGATING
IC: @ic-oncall (đã ACK)
SITREP kênh chỉ huy: cập nhật tiếp trước 09:25 ICT, owner @ic-oncall
Ops/Investigation: các task then chốt báo lại trước 09:23 ICT,
  hoặc NGAY khi phát hiện tác động mở rộng/rủi ro giao dịch.
Bản tin CS/stakeholder: trước 09:30 ICT, owner @comms-oncall (đã ACK)
Status page: theo chính sách công bố và approval của tổ chức;
  Comms xác nhận lịch nếu kích hoạt.
Các trigger: dữ liệu có rủi ro, severity đổi, mitigation xấu đi,
  dịch vụ tái phát hoặc xác minh khôi phục.
Nguồn dữ kiện: <incident record/SITREP> | Timeline: <link>
```

Mẫu chỉ minh họa cơ chế. Nếu Comms chưa nhận vai, không ghi như đã có owner: IC chỉ định người kiêm tạm và gọi dự phòng. Nếu doanh nghiệp có cam kết công bố nhanh hơn, phải tuân theo cam kết ấy.

### 4.2. Sắp nhịp task để phục vụ nhịp công bố

Giả sử IC cần SITREP **09:25**, Comms phát bản tin CS **09:30**. Không nên bắt owner kỹ thuật gửi dữ kiện đầu tiên đúng **09:30**, khi Comms không còn thời gian kiểm chứng/duyệt. Cách phối hợp:

| Mốc minh họa | Chủ việc | Sản phẩm |
| --- | --- | --- |
| **09:21** | Investigation | Bằng chứng mới nhất, điều chưa rõ, mức chắc chắn. |
| **09:23** | Ops | Hành động đã làm, hiệu quả, rủi ro, quyết định cần IC. |
| **09:25** | IC/Scribe | Chốt SITREP và mục tiêu trước mắt. |
| **Trước 09:30** | Comms và người có quyền duyệt | Bản tin phù hợp đối tượng, trạng thái đã gửi/được duyệt. |
| **09:30** | Comms | Phát bản tin CS theo cam kết; ghi mốc tiếp theo. |

Đây không phải một quy trình tuần tự cứng: nếu có tình huống khẩn lúc 09:19, tất cả vai trò liên quan phải được báo ngay.

## 5. Cấu trúc một bản cập nhật ngắn nhưng có thể hành động

SITREP cho Incident Command phải đủ thông tin để IC trả lời: **ảnh hưởng hiện tại là gì, từ lần trước đã thay đổi gì, ai đang làm gì, điều gì cần quyết định và khi nào biết thêm?**

Các phần chính:

| Trường | Yêu cầu |
| --- | --- |
| **ID, severity, trạng thái, `as_of`** | Khớp incident record; có múi giờ. |
| **Impact và trend** | Dịch vụ/người dùng/vùng, số liệu có đơn vị/mẫu số/cửa sổ đo. |
| **New since last update** | Phát hiện, thay đổi kỹ thuật, ảnh hưởng hoặc rủi ro mới. |
| **Confirmed vs unknown** | Tách dữ kiện đã kiểm chứng, ước lượng và giả thuyết. |
| **Actions và owner** | Việc đang làm, kết quả, blocker, quyết định đang chờ. |
| **Guardrails** | Điều không được làm khi chưa được phép; rủi ro lớn phải theo dõi. |
| **Next update** | Giờ cụ thể và người chịu trách nhiệm. |
| **Evidence links** | Timeline, dashboard, quyết định, ticket đã cấp quyền. |

### 5.1. Cập nhật có tiến triển

```text
[SITREP] INC-20260416-0042 | as of 09:25 ICT
Severity: SEV-2 | State: MITIGATING
Impact: Checkout APAC còn lỗi, một phần giao dịch không hoàn tất.
Evidence: Gateway 5xx giảm từ ~16% (09:15–09:19)
          xuống ~9% (09:22–09:24); synthetic vẫn lỗi tại một vùng.
New: Đã dừng rollout và chuyển traffic từng phần theo quyết định D-03.
Unknown: Backlog callback và tính toàn vẹn giao dịch vẫn đang đối soát.
In progress: @ops-lead đo sau thay đổi; @db-oncall kiểm tra timeout/commit.
Risk: Không replay batch trước khi xác minh an toàn và được phê duyệt.
Decision needed: Có mở rộng traffic shift không? Ops báo đề xuất trước 09:29.
Next SITREP: 09:35 ICT | Record/timeline: <link>
```

**“Error rate giảm” không bằng “dịch vụ đã khôi phục”.** Cần kiểm tra trải nghiệm người dùng, thời gian quan sát, hàng đợi, giao dịch và điều kiện riêng của runbook.

### 5.2. Không có phát hiện mới vẫn phải giữ cam kết

```text
[SITREP — NO MATERIAL CHANGE] INC-20260416-0042 | 09:35 ICT
Ảnh hưởng và severity chưa có thay đổi đã xác minh so với 09:25.
Ops tiếp tục theo dõi traffic shift; DB tiếp tục đối soát callback.
Chưa đủ bằng chứng xác nhận khôi phục; các guardrail giữ nguyên.
Blocker: Chờ log hàng đợi trong phạm vi quyền được phê duyệt.
Owner gỡ blocker: @queue-oncall, báo lại trước 09:40.
Next SITREP: 09:45 ICT | Timeline: <link>
```

Nội dung “chưa có thay đổi” vẫn có ích nếu nêu **việc đang diễn ra, điều cần chờ và mốc kế**. Không sao chép nguyên văn bản cũ rồi gắn timestamp mới nếu nguồn số liệu đã lỗi thời hoặc các hành động đã thay đổi.

### 5.3. Dữ kiện mâu thuẫn hoặc thiếu telemetry

```text
[SITREP — INCOMPLETE EVIDENCE] INC-20260416-0042 | 09:45 ICT
Gateway 5xx giảm theo metrics 09:39–09:43; chưa thể xác nhận
checkout end-to-end vì synthetic Singapore vẫn thất bại 4/5 lần.
Telemetry từ cụm B bị thiếu từ 09:41, chưa kết luận cụm B khỏe.
Owner: @ops-lead xác minh vùng/client và độ trễ collector.
Giữ state MITIGATING, chưa báo RESOLVED.
Cập nhật tiếp: 09:55 ICT hoặc ngay khi phát hiện ảnh hưởng mở rộng.
```

**Không đồng nhất “không có dữ liệu” với “không có lỗi”.** Khi nguồn đo không đáng tin, công bố giới hạn và chỉ định chủ việc tìm dữ kiện thay thế.

## 6. Điều chỉnh nhịp theo giai đoạn ứng phó

Một quy trình ứng phó thường có những pha khác nhau. Nhịp cập nhật nên được **đánh giá lại** tại các điểm chuyển pha có chứng cứ:

```mermaid
flowchart TD
    A["Tuyên bố incident: chọn cadence ban đầu theo policy/severity"] --> B["Đang điều tra: phát SITREP, owner/task report_by"]
    B --> C{"Ảnh hưởng/rủi ro thay đổi đáng kể?"}
    C -- "Có" --> D["Báo ngay, đánh giá severity và tăng nhịp nếu cần"]
    D --> B
    C -- "Không" --> E["Đang giảm thiểu: đo trước/sau, giữ cadence phù hợp"]
    E --> F{"Đã giảm tác động và đủ an toàn để theo dõi?"}
    F -- "Chưa" --> B
    F -- "Có" --> G["MONITORING: công bố nhịp mới và điều kiện quay lại"]
    G --> H{"Tái phát hoặc kết quả xác minh thất bại?"}
    H -- "Có" --> D
    H -- "Không" --> I["Xác nhận khôi phục theo runbook, Comms phát thông báo"]
    I --> J["Đóng lịch sự cố, bàn giao việc hậu kiểm"]
```

### 6.1. Giai đoạn mới tuyên bố hoặc ảnh hưởng tăng nhanh

Ưu tiên **thông tin ngắn, thường xuyên, ra quyết định được**. IC cần biết ảnh hưởng, các nhóm đã ACK, nhiệm vụ nào bị chặn, phương án nào cần quyền duyệt. Nếu nhận quá nhiều tín hiệu, giao Scribe tổng hợp; Ops chỉ cần báo sự khác biệt và rủi ro.

Một nhịp quá thưa khiến các nhóm không biết phương án nào đang được thực hiện. Một nhịp quá dày có thể khiến thao tác quan trọng bị phân mảnh; chọn cadence dựa trên tốc độ thay đổi và năng lực thực tế.

### 6.2. Đang giảm thiểu

Có thể đặt **điểm kiểm tra theo hành động**: trước thao tác, ngay khi chạm guardrail, khi thao tác hoàn tất và sau cửa sổ đo phù hợp. Đừng suy ra rằng cứ đủ 5 phút là đã đủ mẫu để kết luận. Thời gian đo phụ thuộc traffic volume, độ trễ telemetry, chu kỳ hàng đợi và tính chất dịch vụ.

Khi thao tác làm tình hình xấu đi, **báo ngay**, xem xét dừng/rollback theo quyền và runbook. Mốc SITREP tiếp theo có thể cần kéo gần lại; IC ghi lịch thay đổi rõ ràng.

### 6.3. Đang theo dõi sau giảm thiểu

Có thể **giảm tần suất đồng bộ chỉ huy** nếu:

- Chức năng trọng yếu đã cải thiện có bằng chứng, rủi ro lan rộng thấp hơn.
- Các tác vụ xác minh, backlog và dữ liệu còn mở có owner/`report_by` rõ.
- Phạm vi và nguồn monitoring còn đáng tin; tiêu chí tái phát được xác định.
- Comms biết lịch công bố tiếp theo và những điều chưa được xác nhận.
- IC công bố điều kiện quay lại cadence dày, ví dụ lỗi tăng vượt ngưỡng runbook hoặc kiểm tra transaction thất bại.

**Không giảm nhịp chỉ vì nhóm mệt hoặc số lượng message đã nhiều**; cần điều kiện an toàn và một người trực vẫn chịu trách nhiệm.

### 6.4. Xác nhận khôi phục và kết thúc nhịp

Khi Ops/chủ dịch vụ đã cung cấp bằng chứng đáp ứng tiêu chí runbook và người có quyền chốt trạng thái, IC/Comms gửi bản thông báo phù hợp: dịch vụ đã phục hồi theo phạm vi nào, thời điểm xác minh, còn phần hậu xử lý nào và nơi tìm thông tin tiếp. Đối với incident đã kết thúc, **kết thúc lịch cập nhật khẩn công khai** và chuyển action items hậu kiểm sang lịch làm việc riêng.

Không đóng kênh nhắc cập nhật trước khi đã hoàn tất trách nhiệm thông tin đã hứa; cũng không duy trì nhịp khẩn vô thời hạn cho việc hậu kiểm không còn tác động tức thời.

## 7. Quyền sở hữu, ACK và phương án dự phòng cho lịch cập nhật

Một lịch chỉ hoạt động khi có người phụ trách **thực sự nhận trách nhiệm**. IC có thể đặt nhịp chung nhưng không nên tự viết mọi bản tin trong khi điều phối. Nên phân vai như sau:

| Vai trò | Trách nhiệm với cadence |
| --- | --- |
| **Incident Commander** | Chọn và điều chỉnh nhịp điều phối, quyết định sự kiện nào cần nâng cấp/đổi hướng, bảo đảm SITREP phản ánh trạng thái hiện hành. |
| **Operations/Investigation Lead** | Đặt thời điểm báo việc, tổng hợp bằng chứng và rủi ro cho SITREP; báo ngay khi chạm điều kiện nguy hiểm. |
| **Communications Lead** | Quản lý lịch thông báo từng nhóm, kiểm tra thông tin và phê duyệt, duy trì lời hứa `next_update_at`. |
| **Scribe / Timeline Keeper** | Lưu thời điểm hẹn, thời điểm thực gửi, phiên bản SITREP, link bản tin và các quyết định đổi nhịp. |
| **Backup/on-call kế nhiệm** | Nhận ACK bàn giao, biết bản tin nào đang hẹn và thông điệp nào đã phát; bảo đảm không bỏ khoảng trống. |

### 7.1. Mẫu xác nhận lịch

```text
[CADENCE ASSIGN] INC-20260416-0042 | 09:16 ICT
@comms-primary: nhận lịch cập nhật CS trước 09:30 ICT,
theo SITREP của IC; dùng quy trình duyệt đang áp dụng.
Xin [ACK COMMS CADENCE] hoặc [DECLINE COMMS CADENCE].

[ACK COMMS CADENCE] INC-20260416-0042
Tôi nhận lịch CS từ 09:16 ICT. Mốc tiếp 09:30 ICT.
Nếu cần đổi mốc hoặc không đủ dữ kiện, tôi sẽ báo IC trước deadline.
```

Nếu chưa có ACK, ghi người chịu trách nhiệm tạm và gọi backup theo runbook. Khi cần escalte, không tiếp tục hứa mốc mới nếu không có ai được giao và có khả năng thực hiện.

### 7.2. Khi sắp đến deadline nhưng chưa có dữ kiện

Comms có thể báo **trạng thái đã kiểm chứng gần nhất**, nêu đang điều tra điều gì, không tự phát ETA. Nếu còn chờ một số liệu quyết định, gửi bản tin hiện tại đúng mốc hoặc thông báo rõ việc đổi lịch theo quyền phù hợp **trước khi quá hạn**. Không lặng im chỉ vì “đợi số liệu tốt hơn”.

Một bản cập nhật đúng giờ có nội dung “chưa có thông tin mới đã xác minh, vẫn đang xử lý” có thể hữu ích; nhưng phải đi kèm owner, hành động và mốc tiếp theo, không dùng như câu trả lời mặc định kéo dài mà không đánh giá blocker.

### 7.3. Khi một người vắng mặt hoặc lịch bị trễ

Quy trình:

1. Scribe/Comms phát hiện mốc sắp trễ hoặc đã trễ, báo IC và người dự phòng.
2. Xác định **ai hiện có thể phát tin có thẩm quyền** và dữ kiện nào còn hiệu lực.
3. Gửi thông báo cập nhật hoặc thông báo trễ rõ ràng qua kênh phù hợp, kèm mốc mới có người nhận trách nhiệm.
4. Ghi nguyên nhân vận hành thực tế: thiếu owner ACK, approval, dữ kiện hay sự cố công cụ; không sửa timestamp cũ để che trễ.
5. IC sửa lịch, quyền hoặc đầu mối để không tái diễn; phục vụ postmortem không đổ lỗi.

**Không tự động phát lại dữ liệu cũ** chỉ để đạt SLA cập nhật nếu nội dung khiến người nhận hiểu sai tình trạng hiện tại.

### 7.4. Bàn giao ca và nhiều múi giờ

```text
[CADENCE HANDOFF] INC-20260416-0042 | 10:00 ICT
Comms cũ: @comms-a -> đề xuất Comms mới: @comms-b
Bản đã gửi: CS 09:30, nội bộ 09:45, status page 09:50.
Severity/state hiện hành: SEV-2 / MONITORING.
Điều còn chưa rõ: Tình trạng callback backlog; owner @db-oncall.
Cam kết: CS trước 10:15 ICT; status page theo lịch đã công bố.
Bản dự thảo chờ duyệt: <link>.
Cần thông báo ngay nếu synthetic thất bại hoặc severity tăng.
@comms-b xin phản hồi [ACK CADENCE HANDOFF] sau khi kiểm tra nguồn dữ kiện.

[ACK CADENCE HANDOFF] Tôi nhận từ 10:00 ICT, đã kiểm tra bản đã gửi,
mốc còn mở, quyền công bố và người duyệt.

[ROLE UPDATE] Comms chuyển @comms-a -> @comms-b lúc 10:00 ICT.
```

Đến khi có ACK, người đang chịu trách nhiệm theo runbook vẫn phải bảo đảm lịch không bị bỏ trống; không coi “đã tag ca mới” là bàn giao xong.

## 8. Một bản nguồn, nhiều đối tượng, nhiều lịch

Thực tế có thể có **ba đồng hồ thông tin**:

1. **Đồng hồ kỹ thuật:** nhiệm vụ và tín hiệu thay đổi theo giây/phút; chủ việc báo rủi ro ngay.
2. **Đồng hồ chỉ huy:** IC chốt mục tiêu và tình trạng theo nhịp phù hợp với quyết định.
3. **Đồng hồ stakeholder:** nội bộ/khách hàng cần thông tin đã xác minh, đúng người nhận và cam kết đã công bố.

Đây là ba tần suất khác nhau **cùng tham chiếu một nguồn sự thật hiện hành**: incident record, SITREP, decision log và dashboard có quyền truy cập phù hợp.

### 8.1. Chuyển dữ kiện thành thông điệp theo đối tượng

| Khía cạnh | Kênh kỹ thuật/chỉ huy | CS và người phụ trách nghiệp vụ | Khách hàng/status page |
| --- | --- | --- | --- |
| Tác động | Phân đoạn, số liệu và nguồn đo | Chức năng, khách hàng liên quan và hướng dẫn hỗ trợ | Tác động khách hàng ở mức được xác nhận. |
| Nguyên nhân | Có thể nêu giả thuyết được gắn nhãn và bằng chứng | Chỉ nêu phần phù hợp để định hướng xử lý | Không công bố giả thuyết thành kết luận. |
| Hành động | Thao tác, owner, guardrail và approval | Tiến trình có thể ảnh hưởng hoạt động kinh doanh | Nêu đang điều tra/giảm thiểu/giám sát khi được phép. |
| Mốc | Owner report_by, điểm quyết định, SITREP tiếp | Lần cập nhật CS và hành động cần phối hợp | Thời điểm cập nhật tiếp, tránh hứa ETA thiếu cơ sở. |
| Dữ liệu nhạy cảm | Phân quyền tối thiểu theo nhiệm vụ | Loại chi tiết không cần thiết | Không đưa dữ liệu nội bộ/PII/token/chứng cứ bảo mật. |

Ví dụ Comms có thể nói “Dịch vụ checkout đang cải thiện, vẫn kiểm tra giao dịch tồn đọng” dù nội bộ Ops đang tranh luận về routing hay connection pool. Đó là **cùng dữ kiện nền**, được diễn đạt vừa đủ cho đối tượng khác nhau.

### 8.2. Cập nhật đồng thời mà không gây ra ba sự thật

Nên tạo một bản SITREP có `as_of` rõ rồi dẫn xuất thông tin cho các kênh. Khi có sự kiện ngay sau khi duyệt bản tin, Comms kiểm tra liệu nội dung còn đúng không; nếu không, dừng phiên bản lỗi thời, soạn lại và ghi rõ sự thay đổi. Đừng phát “dịch vụ đã phục hồi” dựa trên SITREP cũ khi IC vừa xác minh lỗi tái phát.

Nếu hệ thống hỗ trợ tự động xuất bản, phải có kiểm tra phiên bản và quyền duyệt; bot không nên suy ra trạng thái khôi phục từ một metric hoặc gửi lại dữ liệu đã stale.

## 9. Case study xuyên suốt: checkout suy giảm, severity tăng rồi giảm

Kịch bản mô phỏng một nền tảng thương mại điện tử có Checkout API, Payments Service và hàng đợi callback. Tất cả số liệu, thời gian và quy tắc nhịp bên dưới **chỉ dùng để học tập**.

Sự cố `INC-20260416-0042` được tuyên bố lúc **09:12 ICT** vì một phần checkout APAC thất bại. IC đã được xác nhận. Theo chính sách **giả định của đội diễn tập**, lúc `SEV-2` nhóm dùng SITREP khoảng 10 phút và cập nhật CS theo mốc đã công bố; khi `SEV-1` cần nhịp nội bộ dày hơn. Thực tế phải tra runbook của tổ chức.

### 9.1. Dòng thời gian và nhịp cam kết

| Giờ ICT | Diễn biến | Nhịp và thông tin cần làm |
| --- | --- | --- |
| **09:12** | Tuyên bố `SEV-2`, checkout APAC lỗi, chưa rõ nguyên nhân. | IC chỉ định owner, Comms nhận vai; chốt SITREP đầu lúc 09:15. |
| **09:15** | SITREP đầu: Gateway 5xx ~16%, synthetic thất bại, chưa rõ giao dịch đã commit hay chưa. | Hẹn SITREP **09:25**, bản tin CS **09:30**; task dữ liệu báo trước 09:23. |
| **09:20** | DB phát hiện một số timeout đã commit; rủi ro replay chưa rõ. | **Báo ngay** cho IC/Ops, ghi guardrail không replay; cập nhật diễn biến trước lịch. |
| **09:21** | IC đánh giá tăng rủi ro, chuyển severity tạm lên `SEV-1` theo giả định chính sách diễn tập. | Công bố đổi cadence: SITREP ngắn tiếp **09:25** rồi theo mốc mới; Comms xem đối tượng cần cập nhật ngay. |
| **09:25** | Ops đã dừng rollout; có phương án chuyển traffic có giới hạn. | SITREP theo lịch, nêu nguồn, owner, quyết định chờ; công bố tiếp **09:35** nếu chính sách và diễn biến cho phép. |
| **09:28** | Traffic shift được thực thi theo quyền; Gateway 5xx giảm nhưng synthetic chưa ổn định. | Ops báo kết quả và rủi ro ngay, IC ghi “đang cải thiện”, không báo đã phục hồi. |
| **09:30** | Đến mốc CS đã cam kết. | Comms phát thông điệp đã xác minh đúng hạn, dù chưa có ETA khôi phục. |
| **09:35** | SITREP theo nhịp: backlog vẫn đang đối soát, không có dấu hiệu rủi ro mới. | Giữ lịch quan sát, bổ sung bằng chứng; chưa giảm nhịp nếu xác minh còn thiếu. |
| **09:42** | Synthetic tại các vùng kiểm thử cải thiện; tiếp tục kiểm tra callback. | Có thể báo tiến triển ngay nếu làm thay đổi kỳ vọng người nhận; IC đánh giá chuyển sang monitoring. |
| **09:45** | IC chốt chuyển sang `MONITORING` theo điều kiện diễn tập, vẫn còn task xác minh. | Công bố nhịp SITREP thưa hơn, ví dụ mốc tiếp **10:05**, và trigger quay lại khẩn nếu lỗi tăng. |
| **09:50** | Đến mốc status page đã công bố trong tình huống diễn tập. | Comms cập nhật “đang theo dõi”, chưa gọi là resolved khi backlog chưa đạt tiêu chí. |
| **10:05** | Ops xác nhận kết quả kiểm tra end-to-end và đối soát đáp ứng runbook giả định. | IC xem xét xác nhận phục hồi, Comms chuẩn bị cập nhật kết thúc; giữ timeline. |
| **10:10** | Người có quyền xác nhận khôi phục và công bố theo quy trình. | Kết thúc lịch khẩn khi đã làm tròn các cam kết cập nhật; chuyển sang action items hậu kiểm. |

**Điểm học tập quan trọng:**

- Lúc **09:20**, rủi ro dữ liệu phải báo ngay, dù đã hẹn SITREP lúc 09:25.
- Lúc **09:30**, việc đã có tin trước lịch **không xóa cam kết** gửi bản tin CS.
- Lúc **09:45**, chỉ giảm tần suất sau khi có bằng chứng cải thiện và các chủ việc theo dõi đã rõ; công bố **mốc mới** cùng điều kiện tăng nhịp trở lại.
- Lúc **10:05**, chỉ số lỗi giảm chưa tự động đóng sự cố; cần xác nhận chức năng và dữ liệu theo runbook.
- Trong toàn bộ quá trình, `INC-20260416-0042` vẫn là định danh chuẩn, không đổi theo severity hoặc giai đoạn.

### 9.2. Đổi severity và cadence một cách minh bạch

```text
[SEVERITY / CADENCE CHANGE] INC-20260416-0042 | 09:21 ICT
Severity: SEV-2 -> SEV-1 (theo policy giả định của diễn tập)
Lý do: Phát hiện rủi ro giao dịch timeout đã commit; cần điều tra
        phạm vi và phòng tránh replay không an toàn.
State: INVESTIGATING / MITIGATING theo trạng thái chính thức của công cụ.
Đã làm: Dừng mọi replay tự phát, phân công DB đối soát và Ops giảm lỗi.
SITREP tiếp: 09:25 ICT, sau đó IC công bố mốc phù hợp diễn biến.
Bản tin CS đã hứa: trước 09:30 ICT, không tự thay đổi.
Báo NGAY nếu phát hiện ghi trùng, mất dữ liệu hoặc ảnh hưởng mở rộng.
IC: @ic-oncall | Comms: @comms-oncall | Timeline: <link>
```

Trong vận hành thật, phần `State` phải là **một trạng thái chính thức hiện hành**; ví dụ trên thể hiện hai loại pha có thể đang chồng nhau, không nên để dấu “/” gây mơ hồ trong registry.

### 9.3. Công bố giảm nhịp sau khi đã an toàn hơn

```text
[CADENCE CHANGE] INC-20260416-0042 | 09:45 ICT
Severity: theo đánh giá hiện hành, không tự suy ra đã hạ cấp.
State: MONITORING (đã chốt theo tiêu chí chuyển pha)
Căn cứ: Lỗi và synthetic đang cải thiện, không có dấu hiệu lan rộng;
        vẫn cần hoàn tất đối soát backlog.
IC/SITREP: chuyển mốc tiếp sang 10:05 ICT.
Ops @ops-lead: giám sát synthetic/error rate, báo ngay khi tái phát.
DB @db-oncall: xác minh backlog, báo lại trước 10:00 ICT.
Comms: tiếp tục cập nhật CS/status page theo mốc đã cam kết.
Điều kiện tăng nhịp lại: kiểm tra giao dịch thất bại, lỗi tăng,
                       xuất hiện rủi ro dữ liệu hoặc severity thay đổi.
Timeline: <link>
```

Giảm nhịp **không phải hạ severity**. Severity chỉ được điều chỉnh theo định nghĩa và quyền của tổ chức. Chuyển sang monitoring cũng không tự động có nghĩa đã khôi phục đầy đủ.

## 10. Lịch cập nhật trong công cụ: mẫu cấu hình và kiểm tra

Một incident-management tool có thể lưu cadence riêng cho từng loại bản tin. Ví dụ **YAML vận hành minh họa**:

```yaml
incident_id: INC-20260416-0042
severity: SEV-2
state: INVESTIGATING
cadence_updated_at: "2026-04-16T09:15:00+07:00"
streams:
  command_sitrep:
    owner: ic-oncall
    acknowledged: true
    last_published_at: "2026-04-16T09:15:00+07:00"
    next_update_at: "2026-04-16T09:25:00+07:00"
    channel: "<incident-command-channel>"
  customer_support:
    owner: comms-oncall
    acknowledged: true
    last_published_at: null
    next_update_at: "2026-04-16T09:30:00+07:00"
    channel: "<internal-cs-channel>"
    approval_required: true
  technical_tasks:
    - task_id: INV-03
      owner: db-oncall
      report_by: "2026-04-16T09:23:00+07:00"
    - task_id: MIT-02
      owner: ops-lead
      report_by: "2026-04-16T09:23:00+07:00"
immediate_update_triggers:
  - "Ảnh hưởng lan rộng hoặc severity tăng"
  - "Nghi vấn mất/ghi trùng/lộ dữ liệu"
  - "Mitigation làm xấu hệ thống hoặc chạm điều kiện dừng"
  - "Phát hiện khôi phục hoặc tái phát có bằng chứng"
fallback:
  owner: comms-backup
  channel: "<approved-backup-channel>"
source_of_truth: "<incident-record-and-timeline>"
```

Cấu trúc là **ví dụ**, không phải metadata của bài học hay schema bắt buộc. Khi triển khai thật, các trường owner/ACK, severity và state phải lấy từ nguồn có thẩm quyền. Không cho bot tự suy ra owner đã nhận việc chỉ vì được nhắc tên.

### 10.1. Logic nhắc cập nhật nên bảo vệ điều gì?

Một scheduler hoặc bot nhắc việc nên:

1. Theo dõi **mốc cụ thể** của từng đối tượng/kênh thay vì một đồng hồ chung.
2. Nhắc owner và backup phù hợp **trước mốc**, theo thiết lập của tổ chức.
3. Đánh dấu đã gửi chỉ sau khi có **bằng chứng phát hành thành công**, kèm thời gian thực.
4. Khi không phát được, báo IC/Comms và kích hoạt kênh dự phòng; không tự đánh dấu hoàn tất.
5. Giữ lịch sử đổi cadence, người chốt, nguyên nhân và mốc cũ/mới.
6. Không tự xóa một lời hứa đã công bố khi nhận event update, trừ khi có thao tác đổi lịch rõ.
7. Kiểm tra tránh phát hai phiên bản mâu thuẫn khi một bản đang chờ phê duyệt.
8. Ngăn xuất bản dữ liệu stale; ghi `as_of` và yêu cầu người có trách nhiệm xác minh.

Cần **chống gửi trùng** với mỗi lần xuất bản: một thông báo retry sau timeout phải kiểm tra tin nhắn đã được gửi chưa, dùng ID bản tin/khóa idempotency khi công cụ hỗ trợ. Điều này khác với việc tự động hóa nội dung: bản tin bên ngoài vẫn cần tuân quyền phê duyệt.

## 11. Đo chất lượng nhịp và cải tiến runbook

Một lịch cập nhật tốt không được đánh giá chỉ bằng “gửi càng nhiều càng tốt”. Các chỉ số nên phản ánh **độ kịp thời, độ tin cậy, ích lợi và chi phí gián đoạn**.

| Chỉ số/câu hỏi | Dùng để cải tiến điều gì? | Cảnh báo khi diễn giải |
| --- | --- | --- |
| **Tỷ lệ cập nhật đúng mốc cam kết** | Chủ sở hữu, backup, vòng duyệt và công cụ nhắc | Đúng giờ nhưng nội dung sai hoặc cũ vẫn là thất bại về chất lượng. |
| **Độ trễ báo sự kiện quan trọng** | Tốc độ truyền rủi ro đến người ra quyết định | Không đánh giá nếu thiếu dữ liệu thời điểm sự kiện và khi được xác minh. |
| **Tỷ lệ bản tin có `as_of`, nguồn và `next_update_at`** | Tính rõ ràng và khả năng truy vết | Điền đủ trường không bảo đảm thông tin hữu ích. |
| **Số lần stakeholder phải hỏi lại “tình trạng hiện tại?”** | Tính dễ tìm và đầy đủ của bản tin | Có thể do khả năng truy cập hoặc đối tượng chưa được xác định. |
| **Số bản tin phải sửa vì mâu thuẫn/chưa kiểm chứng** | Vòng xác nhận giữa Ops, IC, Comms | Cần xem nguyên nhân dữ liệu, deadline và quyền duyệt; không quy lỗi cá nhân. |
| **Thời gian chuyên gia bị gián đoạn bởi các cuộc họp cập nhật** | Điều chỉnh độ dài, tần suất và cách báo bất đồng bộ | Giảm gián đoạn quá mức có thể làm IC mất bức tranh chung. |
| **Tính liên tục khi bàn giao** | Đào tạo backup, danh sách thông báo đã gửi và còn hẹn | ACK nhanh chưa đủ nếu người mới thiếu nguồn dữ kiện hoặc quyền. |

Trong postmortem **không đổ lỗi**, câu hỏi nên là: “Vì sao chúng ta không thể gửi thông tin đúng mốc và đáng tin? Cơ chế phân công, quyền, sự chậm của telemetry hoặc vòng phê duyệt tạo điều kiện gì?” Tránh biến tỷ lệ gửi đúng giờ thành công cụ đánh giá cá nhân tách khỏi bối cảnh.

### 11.1. Các phản mẫu hay gặp

| Phản mẫu | Hậu quả | Cách sửa |
| --- | --- | --- |
| Cố định nhịp 5 phút cho mọi severity | Thừa tiếng ồn, làm gián đoạn việc quan trọng | Dựa vào policy, độ biến động, pha và đối tượng. |
| Chỉ thông báo khi có kết luận nguyên nhân | Mất liên lạc khi điều tra kéo dài | Cam kết mốc cập nhật ngay khi tuyên bố; nêu điều chưa biết. |
| Tin khẩn tới rồi tự lùi mọi deadline | Bỏ lỡ lời hứa thông tin | Giữ mốc cũ hoặc công bố lịch mới rõ ràng. |
| Hứa “sẽ khôi phục lúc 10:00” vì đã hẹn cập nhật 10:00 | Tạo ETA không có cơ sở | Tách giờ cập nhật và dự báo phục hồi. |
| Nói “không có lỗi” khi monitoring mất dữ liệu | Đánh giá sai an toàn của người dùng | Ghi telemetry thiếu; tìm nguồn thay thế. |
| Chỉ nói “không có gì mới” nhiều kỳ | Người nhận không biết công việc có tiến triển | Nêu owner, blocker, việc đang làm và điểm đánh giá. |
| Hạ nhịp ngay sau khi 5xx giảm | Bỏ lỡ tái phát, backlog và vấn đề dữ liệu | Giảm nhịp sau khi có điều kiện và owner monitoring rõ. |
| Comms không biết quyết định Ops | Bản tin sai trạng thái hoặc chậm | Dùng SITREP chuẩn, trigger event và đường đồng bộ. |
| Không có backup khi Comms hết ca | Trễ lịch, bỏ đối tượng nhận | Bàn giao lịch đã cam kết có ACK và người dự phòng. |
| Phát số liệu kỹ thuật chưa duyệt cho khách hàng | Rủi ro bảo mật, nhầm lẫn và mất niềm tin | Chia thông điệp theo đối tượng, dùng quyền duyệt và bằng chứng. |
| Chỉ xem nhịp gửi mà quên nội dung | Lịch “đúng” nhưng không ai quyết định được | Kiểm tra bản tin có tác động, rủi ro, hành động và mốc tiếp. |

## 12. Checklist dùng ngay trong Incident Command

**Khi bắt đầu sự cố:**

- [ ] Có incident ID, severity tạm/chính thức, IC và kênh điều phối chuẩn.
- [ ] Đã xác định đối tượng nhận: đội ứng phó, CS, nghiệp vụ, quản lý, khách hàng/đối tác nếu áp dụng.
- [ ] Đã tra severity policy, yêu cầu thông báo, quyền phát hành và giới hạn nhạy cảm.
- [ ] Có lịch SITREP, lịch Comms và `report_by` các task quan trọng; các mốc có múi giờ.
- [ ] Mỗi luồng cập nhật có owner ACK, backup và kênh dự phòng khi cần.
- [ ] Đã công bố lần cập nhật tiếp theo và trigger báo ngay.
- [ ] Scribe ghi các cam kết vào bản ghi sự cố chuẩn.

**Trong khi ứng phó:**

- [ ] Mỗi bản tin có `as_of`, ảnh hưởng, thay đổi, điều chưa biết, hành động, rủi ro và mốc tiếp.
- [ ] Owner kỹ thuật báo đúng `report_by` dù chưa hoàn tất, báo ngay khi có thay đổi nghiêm trọng.
- [ ] IC điều chỉnh cadence khi severity, rủi ro, mức biến động hoặc trạng thái thay đổi.
- [ ] Tin khẩn không làm mất mốc đã cam kết, trừ khi thông báo đổi lịch rõ ràng.
- [ ] Comms chỉ phát thông tin phù hợp đối tượng và quyền, không biến giả thuyết thành kết luận.
- [ ] Metrics có cửa sổ, mẫu số và giới hạn; không suy “không có lỗi” từ “không có dữ liệu”.
- [ ] Nếu mốc bị trễ, ghi sự thật về giờ phát và báo người nhận/backup kịp thời.

**Khi giảm thiểu, phục hồi và bàn giao:**

- [ ] Chỉ giảm nhịp sau khi có bằng chứng và điều kiện tăng lại đã được công bố.
- [ ] Có người theo dõi synthetic, error rate, backlog và tính toàn vẹn theo runbook.
- [ ] Người nhận ca mới ACK cả các mốc đã hứa và bản tin đang chờ duyệt.
- [ ] Có quyết định xác nhận khôi phục theo quyền và bằng chứng; Comms phát thông báo kết thúc phù hợp.
- [ ] Các action items hậu kiểm được giao riêng; lịch cập nhật khẩn được kết thúc rõ.
- [ ] Timeline đủ để phục vụ postmortem không đổ lỗi và cải tiến cadence/runbook.

## 13. Bài tập thực hành và tự đánh giá

### Bài tập A — Thiết kế lịch cho hai tình huống khác nhau

**Tình huống 1:** Checkout toàn khu vực ngừng phần lớn giao dịch, có nguy cơ ghi trùng, đội điều tra chưa rõ nguyên nhân.  
**Tình huống 2:** Một chức năng báo cáo nội bộ suy giảm nhẹ, đã có workaround, chỉ ảnh hưởng một nhóm người dùng.

**Yêu cầu:** Nêu cách chọn nhịp cập nhật cho IC và stakeholder ở mỗi tình huống, theo **nguyên tắc** thay vì một số phút bắt buộc. Chỉ ra hai trigger yêu cầu cập nhật ngay.

*Gợi ý đáp án:* Tình huống 1 cần cập nhật IC thường xuyên hơn, có owner Comms/CS và escalation theo chính sách; ưu tiên thông tin an toàn dữ liệu, phương án giảm thiểu, người có thẩm quyền. Tình huống 2 có thể báo theo cột mốc hoặc nhịp thưa hơn nếu phạm vi ổn định. Cả hai vẫn cần mốc cập nhật rõ. Trigger: mất/ghi trùng dữ liệu, ảnh hưởng lan rộng, mitigation thất bại hoặc severity đổi.

### Bài tập B — Có tin khẩn trước giờ đã hứa

Comms hẹn cập nhật CS **14:30 ICT**. Lúc **14:23**, Ops xác nhận lỗi lan sang khu vực thứ hai và IC tăng severity.

**Yêu cầu:** Nêu các bước phối hợp ngay lúc 14:23 và xử lý cam kết 14:30.

*Gợi ý đáp án:* Ops báo IC ngay với nguồn và phạm vi; IC cập nhật severity/quyết định và thông báo các vai trò liên quan; Comms phát cảnh báo phù hợp chính sách cho người cần biết sớm. Mốc 14:30 không tự biến mất: vẫn cập nhật theo hẹn, hoặc công bố thay đổi lịch chính thức với người nhận và mốc mới, bảo đảm owner ACK.

### Bài tập C — Đến giờ cập nhật mà chưa biết root cause

Đến giờ SITREP, chưa có nguyên nhân gốc. Metrics vẫn xấu, nhóm DB đang kiểm tra transaction, Ops đã dừng rollout nhưng chưa biết hiệu quả.

**Yêu cầu:** Soạn một SITREP 6–10 dòng có incident ID, ảnh hưởng, dữ liệu đã biết, điều chưa rõ, owner, blocker/rủi ro và thời gian cập nhật mới.

*Gợi ý đáp án:* Nêu các ảnh hưởng có nguồn/cửa sổ, “nguyên nhân chưa xác minh”, “Ops dừng rollout và đang theo dõi trước/sau”, “DB kiểm tra transaction để loại trừ ghi trùng”; tránh tuyên bố phục hồi hoặc ETA, cam kết mốc tiếp theo. Một bản tin thiếu phát hiện mới vẫn có thể chính xác và hữu ích.

### Bài tập D — Giảm cadence hay chưa?

Sau rollback, lỗi 5xx giảm nhưng synthetic checkout tại một vùng vẫn thất bại; backlog chưa đối soát. IC đề nghị giảm nhịp từ 10 phút xuống 1 giờ vì “đã đỡ hơn”.

**Yêu cầu:** Nêu bằng chứng còn thiếu, quyết định phù hợp và cách điều chỉnh khi thực sự đủ điều kiện.

*Gợi ý đáp án:* Cần kiểm tra hành trình end-to-end, các vùng ảnh hưởng, tính toàn vẹn giao dịch và backlog; giữ nhịp phù hợp với rủi ro đang mở. Nếu sau đó đủ điều kiện chuyển monitoring theo runbook, IC công bố mốc mới, owner theo dõi và trigger quay lại nhịp dày; Comms vẫn giữ các mốc đã cam kết.

### Bài tập E — Bàn giao Comms giữa hai múi giờ

Comms ca trước đã gửi status page lúc **09:50 ICT**, cam kết cập nhật tiếp **10:20 ICT**. Ca mới nhận lúc 10:00 nhưng chưa ACK, trong khi bản dự thảo 10:20 đang chờ phê duyệt.

**Yêu cầu:** Viết tin nhắn bàn giao và nêu điều gì phải xảy ra trước khi ca cũ rời trách nhiệm.

*Gợi ý đáp án:* Ghi ID, severity/state, bản đã gửi, lịch tiếp theo, ai duyệt, link SITREP, các trigger báo khẩn và kênh dự phòng. Người mới phải ACK nhận lịch, có quyền truy cập nguồn và biết bản nào đang chờ duyệt. Nếu chưa ACK, người được chính sách quy định tiếp tục giữ trách nhiệm tạm/escalate.

### Bài tập F — Diễn tập cadence thích ứng

Chia thành IC, Ops, Investigation, Communications Lead và Scribe. Người hướng dẫn đưa bốn sự kiện mô phỏng:

1. Incident `SEV-2` mới tuyên bố, chưa rõ nguyên nhân.
2. Sau một phần nhịp, có rủi ro dữ liệu và severity tăng.
3. Rollback có dấu hiệu cải thiện nhưng synthetic vẫn lỗi.
4. Sau xác minh, hệ thống ổn định và đủ điều kiện monitoring rồi khôi phục.

Tại từng sự kiện, nhóm phải công bố **mốc SITREP**, **mốc stakeholder**, các **`report_by`**, **trigger báo ngay**, **owner ACK** và **lý do đổi hoặc giữ cadence**. Scribe ghi những mốc đã hứa và thực gửi.

Người quan sát chỉ cần mở incident record/timeline để trả lời: **SITREP mới nhất là bản nào? Điều gì đã đổi? Ai phải cập nhật tiếp, lúc nào, cho ai? Nếu có rủi ro mới ngay bây giờ thì báo theo đường nào?** Nếu không trả lời được, kịch bản điều phối chưa đạt yêu cầu.

### Câu hỏi ôn tập

1. Vì sao cadence phải dựa trên cả severity **và** diễn biến thực tế?
2. `report_by`, `next_update_at` và ETA khôi phục khác nhau thế nào?
3. Tại sao một event update không tự động xóa cam kết cập nhật định kỳ?
4. Khi chưa có phát hiện mới, bản tin đúng giờ cần chứa những gì để hữu ích?
5. Các điều kiện nào cho phép giảm nhịp khi chuyển sang monitoring?
6. Vì sao không thể suy “dịch vụ khỏe” khi telemetry thiếu dữ liệu?
7. Cách bảo đảm Comms không phát một bản tin cũ sau khi severity vừa tăng là gì?
8. Khi người phụ trách hết ca, những mốc và bằng chứng nào phải bàn giao?
9. Những chỉ số nào giúp đánh giá nhịp cập nhật mà không khuyến khích gửi thông báo vô ích?
10. Dữ kiện nào cần lưu để postmortem đánh giá việc trễ thông báo theo hướng không đổ lỗi?

**Kết quả mong đợi:** Người học có thể thiết kế, vận hành và điều chỉnh **nhịp cập nhật phù hợp mức nghiêm trọng và diễn biến**, bảo đảm thay đổi quan trọng được báo đúng lúc, các cam kết thông tin được giữ, và mọi thông báo dựa trên dữ kiện đáng tin, có người chịu trách nhiệm rõ ràng. Khi ấy, Incident Command duy trì được quyết định nhất quán mà không làm gián đoạn quá mức công việc điều tra, giảm thiểu và xác nhận khôi phục.
