# Điều chỉnh mức nghiêm trọng khi xuất hiện bằng chứng mới

Trong một incident, đánh giá tác động không đứng yên. Những phút đầu có thể chỉ thấy một cảnh báo `5xx`, sau đó phát hiện cả một khu vực không thanh toán được; hoặc một sự cố tưởng nghiêm trọng hóa ra chỉ là phép đo bị lỗi. Khi rollback hoàn tất, chỉ số kỹ thuật có thể trở lại bình thường nhưng một số giao dịch vẫn phải đối soát. Nếu **severity** không được xem xét lại theo bằng chứng mới, đội ứng cứu có thể huy động thiếu nguồn lực, duy trì mức báo động không cần thiết, truyền thông sai phạm vi hoặc đóng incident trước khi hậu quả thực sự được xử lý.

Trong chương **Phân cấp và ưu tiên** của module **DEVOPS_INCIDENT_MANAGEMENT**, bài này tập trung vào **quy trình điều chỉnh mức nghiêm trọng có truy vết**. Kỹ năng này gắn trực tiếp với Incident Command, điều tra và giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cập nhật runbook và diễn tập.

> **Nguyên tắc trọng tâm:** Mỗi thay đổi severity phải gắn với **bằng chứng mới, tác động được đánh giá lại, người có thẩm quyền, thời điểm hiệu lực và lý do**. Nâng mức đủ sớm khi dấu hiệu thiệt hại nghiêm trọng xuất hiện; chỉ hạ mức khi có chứng cứ tích cực rằng hậu quả đã được giới hạn hoặc phục hồi, chứ không phải chỉ vì biểu đồ đẹp lên.

Các nhãn `SEV1–SEV4`, `P0–P3` và số liệu trong bài là **ví dụ minh họa**, không phải thang chuẩn hay ngưỡng bắt buộc cho mọi tổ chức. Có tổ chức cho phép severity hiện tại tăng/giảm trong lúc incident mở; có tổ chức **giữ nguyên nhãn severity của incident sau khi nâng** và ghi tác động hiện tại bằng trường riêng. Hai cách đều có thể hợp lý nếu chính sách được định nghĩa rõ, lưu **severity đỉnh** và không làm mất lịch sử.

## 1. Khi nào cần đánh giá lại severity?

### 1.1. Severity là kết luận tại một thời điểm, không phải bản chất cố định của cảnh báo

Một đánh giá ban đầu thường dựa trên dữ liệu chưa hoàn chỉnh. Ví dụ:

- **09:02:** Một điểm synthetic báo checkout thất bại; chưa có số liệu người dùng. IC khai báo incident và tạm thời phân cấp theo bằng chứng đang có.
- **09:08:** Phát hiện 36% lượt checkout đủ điều kiện tại khu vực A thất bại trong 10 phút; bằng chứng về phạm vi lớn hơn buộc xem xét **nâng mức**.
- **09:19:** Rollback dừng phát sinh lỗi mới, nhưng giao dịch pending và khả năng thu tiền trùng chưa được đối soát; **chưa đủ bằng chứng hạ mức chỉ từ HTTP 200**.
- **09:42:** Tỷ lệ checkout trở lại mức kỳ vọng trên các kênh, giao dịch cần đối soát đã được xác minh; có cơ sở chuyển sang theo dõi hoặc đánh giá lại tác động hiện tại theo chính sách.
- **Sau khi đóng:** Một cuộc đối soát muộn phát hiện dữ liệu đã sai trong incident. Cần bổ sung sự kiện, đánh giá ảnh hưởng và quyết định có mở lại/khai báo incident tiếp theo hay không; không âm thầm sửa lịch sử.

Vì vậy, mỗi mốc đánh giá lại phải trả lời: **Điều gì mới được biết? Điều đó làm thay đổi hậu quả hoặc mức chắc chắn ra sao? Hành động và người nhận thông tin có cần thay đổi không?**

### 1.2. Năm nhóm sự kiện kích hoạt xem xét lại

| Nhóm sự kiện mới | Ví dụ | Câu hỏi phải trả lời |
|---|---|---|
| **Mở rộng phạm vi** | Từ một tenant sang nhiều tenant; từ canary sang production; từ một vùng sang các vùng khác | Bao nhiêu người dùng/hành trình **đã** chịu tác động, có nhóm nào mất dịch vụ toàn phần? |
| **Thay đổi bản chất hậu quả** | Ban đầu là timeout, sau đó phát hiện giao dịch trùng hoặc dữ liệu bị lộ | Hậu quả đã xác minh nghiêm trọng hơn chỉ số khả dụng ban đầu không? |
| **Thay đổi thời lượng/xu hướng** | Lỗi kéo dài vượt ngưỡng, backlog tăng hoặc phục hồi ngắt quãng | Tổn thất tích lũy và khả năng khôi phục có khác đánh giá trước? |
| **Bằng chứng giảm hoặc bác bỏ tác động** | Phát hiện alert lỗi do exporter; kiểm tra end-to-end cho thấy hành trình vẫn hoạt động | Điều kiện nào đã được chứng minh không còn đúng? Có nguồn độc lập xác nhận? |
| **Khống chế/khôi phục được xác minh** | Rollback, failover, đối soát dữ liệu, thu hồi quyền thành công | Người dùng đã dùng được thật, dữ liệu đúng và hậu quả tồn dư đã được xử lý thế nào? |

Một thay đổi cấu hình, một cuộc họp hoặc một lần bấm nút rollback **không tự thân** là sự kiện đủ để đổi severity. Đó chỉ là hành động; phải quan sát **kết quả tác động**.

### 1.3. Đừng đồng nhất severity với priority hoặc trạng thái

| Trường | Câu hỏi | Có thể thay đổi khi nào? |
|---|---|---|
| **Severity của incident** | Sự cố nghiêm trọng đến đâu theo phạm vi/hậu quả đã biết? | Khi bằng chứng về tác động thay đổi theo chính sách |
| **Priority của hành động** | Việc gì cần được làm trước để giảm tổn hại? | Khi deadline, nguy cơ lan rộng hoặc cách khống chế thay đổi |
| **Incident state** | Đang điều tra, giảm thiểu, theo dõi hay đã giải quyết? | Khi quy trình ứng cứu và tiêu chí chuyển trạng thái đạt |
| **Confidence** | Mức tin cậy của từng kết luận là bao nhiêu? | Khi nguồn đo, phép kiểm tra hoặc độ bao phủ được cải thiện |
| **Peak severity** | Mức nghiêm trọng cao nhất đã được ghi nhận trong vòng đời incident? | Khi có mức nghiêm trọng cao hơn được xác nhận/ghi nhận theo chính sách |

Ví dụ canary chỉ ảnh hưởng 0,3% lưu lượng nhưng sắp rollout toàn hệ thống: việc dừng rollout có thể là **P0**, dù tác động hiện tại chưa phù hợp SEV1. Sau khi dừng rollout, **priority P0** có thể được hoàn thành, nhưng mức nghiêm trọng của tác động **đã xảy ra** không vì thế biến mất khỏi lịch sử.

## 2. Chuẩn hóa bằng chứng trước khi thay đổi mức

### 2.1. Một bằng chứng phải có nguồn, phạm vi và thời gian

Thay vì “lỗi đã lan rộng”, hãy ghi:

> “Trong cửa sổ 09:05–09:15 ICT, 1.800/5.000 lượt checkout đủ điều kiện ở vùng Đông thất bại do lỗi dịch vụ (36%); sự kiện nghiệp vụ và synthetic độc lập cùng xác nhận. Vùng Tây hiện chưa có dấu hiệu ảnh hưởng theo dữ liệu đến 09:15, nhưng log mobile trễ 4 phút.”

Bằng chứng tối thiểu cần các thành phần:

1. **Quan sát:** phép đo hoặc sự kiện cụ thể; số tuyệt đối và mẫu số nếu là tỷ lệ.
2. **Nguồn:** dashboard, truy vấn sự kiện nghiệp vụ, audit, synthetic, phản ánh khách hàng đã xác minh, chủ dữ liệu.
3. **Phạm vi:** hành trình, người dùng/tenant/vùng/service, kênh và đối tượng dữ liệu.
4. **Thời gian sự kiện:** lúc tác động thực sự xảy ra; phân biệt với lúc nhóm ứng cứu mới nhận được thông tin.
5. **Chất lượng:** telemetry còn mới không, lấy mẫu bao nhiêu, có khử retry, có mất dữ liệu đo?
6. **Kết luận:** bằng chứng hỗ trợ hoặc bác bỏ tiêu chí severity nào; phần nào vẫn chưa xác định?
7. **Người xác minh:** ai chịu trách nhiệm kiểm tra và khi nào sẽ có bản cập nhật.

### 2.2. Phân loại thông tin: xác nhận, dự báo và chưa biết

| Loại | Ý nghĩa | Ứng dụng vào quyết định |
|---|---|---|
| **Confirmed impact** | Đã có bằng chứng người dùng/dữ liệu chịu hậu quả trong phạm vi xác định | Dùng trực tiếp đối chiếu tiêu chí severity |
| **Credible suspected impact** | Có chỉ dấu đáng tin về hậu quả nhưng thiếu kiểm chứng đầy đủ | Có thể kích hoạt escalation, phân loại tạm thời thận trọng và phép kiểm tra ưu tiên |
| **Projected risk** | Điều có thể xảy ra nếu không can thiệp: rollout tăng, job chạy lại, backlog tiếp tục phình | Dùng đặt priority khống chế và xem xét ngoại lệ; không báo là hậu quả đã xảy ra |
| **Verified unaffected** | Tập đã được loại trừ bằng phép kiểm tra đủ tin cậy | Có thể thu hẹp phạm vi nếu phương pháp kiểm tra bao phủ đúng đối tượng |
| **Unknown** | Thiếu telemetry, chưa kiểm tra, log bị khuyết hoặc định danh không đáng tin | Không đổi thành 0; giao owner và mốc thu hẹp bất định |

Không đánh đồng **“không thấy lỗi”** với **“đã chứng minh không có lỗi”**. Chẳng hạn, khi mất exporter ở khu vực A, tỷ lệ `0% 5xx` không có giá trị nếu số request quan sát cũng bằng 0.

### 2.3. Thời điểm xảy ra khác thời điểm phát hiện

Dữ liệu đến muộn có thể khiến mức nghiêm trọng được đánh giá lại **cho một khoảng thời gian đã qua**. Ví dụ lúc 10:00 mới nhận được bản đối soát xác nhận các giao dịch bị ghi sai từ 09:10 đến 09:20.

Phải lưu tách:

- `event_time`: mốc dữ liệu cho thấy tác động xảy ra;
- `observed_at`: khi tín hiệu đến hoặc được kiểm tra;
- `decision_at`: khi IC ra quyết định phân cấp lại;
- `decision_effective_at` nếu chính sách có trường hiệu lực riêng.

Không sửa thời điểm ra quyết định thành 09:10 để tạo cảm giác đội đã biết sớm hơn. Timeline trung thực giúp postmortem phân biệt **độ trễ phát hiện** với **độ trễ quyết định**.

### 2.4. Nguồn đo mâu thuẫn phải được điều tra, không lấy trung bình

Synthetic checkout thất bại 100% ở vùng A trong khi dashboard server báo thành công 99,9% có thể do:

- Backend không nhận được request từ thiết bị;
- Synthetic dùng kênh/tenant khác luồng production;
- Dashboard chỉ đo request đã tới server, bỏ qua timeout ở edge;
- Một nguồn trễ hoặc mất mẫu;
- Thao tác trả HTTP 200 nhưng kết quả nghiệp vụ không hoàn tất.

Không lấy trung bình `100%` và `0,1%` để suy ra tỷ lệ lỗi thật. Định nghĩa đối tượng, cửa sổ, đường đi và phương pháp của từng phép đo, ưu tiên kiểm chứng **outcome người dùng end-to-end**.

## 3. Quy tắc nâng mức severity khi bằng chứng cho thấy tác động nặng hơn

### 3.1. Các tín hiệu nâng mức thường gặp

| Bằng chứng mới | Tác động đến đánh giá | Điều cần làm ngay |
|---|---|---|
| Tỷ lệ thất bại của hành trình trọng yếu tăng rõ, đủ mẫu và vượt ngưỡng đã quy định | Mức mất khả dụng nghiêm trọng hơn ban đầu | Đối chiếu tiêu chí, thông báo IC và tăng nguồn lực theo mức mới |
| Một vùng/tenant bị chặn gần như toàn phần dù lỗi toàn cục thấp | Phạm vi tập trung có hậu quả lớn | Tính số tuyệt đối và tỷ lệ **trong nhóm**, xem nghĩa vụ |
| Đã xác nhận sai tiền, trùng giao dịch, mất dữ liệu hoặc kết quả không thể đảo ngược | Bản chất hậu quả chuyển từ availability sang correctness/data | Escalate chủ dữ liệu/nghiệp vụ, bảo toàn chứng cứ, chặn đường ghi sai |
| Phát hiện đường đọc ngoài quyền tới dữ liệu nhạy cảm | Có khả năng phơi nhiễm bí mật dù chưa rõ người truy cập | Escalate quy trình bảo mật, khống chế và lưu audit có quyền phù hợp |
| Biện pháp giảm thiểu thất bại, lỗi lan sau failover hoặc backlog không thể xử lý đúng hạn | Thời gian/độ rộng và hậu quả tích lũy tăng | Xác minh lại tác động, lập phương án và truyền thông |
| Hạn nghiệp vụ xác nhận sắp bị bỏ lỡ hoặc đã bị bỏ lỡ | Hậu quả có thể lớn dù rất ít người dùng | Mời chủ nghiệp vụ, ưu tiên hành động kịp hạn, xét ngoại lệ severity |

**Không chờ ngưỡng phần trăm** khi có dấu hiệu tổn hại dữ liệu/an toàn đặc biệt nghiêm trọng. Tuy nhiên, sự hiện diện của rủi ro chưa xác nhận **không tự động đồng nghĩa SEV1** ở mọi tổ chức; cần áp chính sách, ghi mức tin cậy và người quyết định.

### 3.2. Ví dụ nâng mức dựa trên bằng chứng mới

Giả sử tổ chức có thang minh họa:

- `SEV3`: suy giảm hẹp của một hành trình, hậu quả giới hạn.
- `SEV2`: gián đoạn đáng kể hành trình trọng yếu ở một nhóm khách hàng/vùng.
- `SEV1`: outage cốt lõi trên diện rộng hoặc hậu quả dữ liệu đặc biệt nghiêm trọng.

Lúc **08:02**, mới xác nhận lỗi checkout của 30 người dùng; chưa biết số lượng đủ điều kiện, IC khai báo `SEV3 tạm thời`.

Lúc **08:09**, số liệu nghiệp vụ cho thấy 3.600/12.000 lượt checkout trong vùng Đông bị lỗi (30%) trong 10 phút, 1.800 người dùng duy nhất gặp thất bại, không có workaround đã kiểm chứng. Theo chính sách minh họa, điều đó có thể đạt **SEV2** hoặc **SEV1** tùy mức trọng yếu, thời gian và ngưỡng đã duyệt. IC ghi rõ vì sao mức mới phù hợp, **không chỉ ghi “tăng traffic nên nâng SEV”**.

Lúc **08:12**, đối soát bổ sung phát hiện một số giao dịch có nguy cơ thu tiền trùng. Điều này buộc mở nhánh điều tra correctness và có thể cần escalation ngay; **không khẳng định đã thu tiền trùng** khi mới có tín hiệu nghi ngờ.

### 3.3. Tách quyết định khẩn với việc xác minh đầy đủ

Có những việc cần làm **trước** khi đủ chứng cứ để ấn định SEV cuối:

- Chặn rollout sắp tăng phạm vi khi canary đã lỗi.
- Dừng an toàn luồng ghi đang có dấu hiệu làm mất dữ liệu.
- Thu hồi quyền sai hoặc token có nguy cơ lộ theo runbook an ninh.
- Chuyển kênh dự phòng đã kiểm chứng trước hạn nghiệp vụ.

Những việc này được giao **priority cao theo hậu quả của việc trì hoãn**. Severity vẫn được xét theo tác động đã xác minh và cơ chế phân cấp tạm thời. Không phải nâng nhãn SEV thiếu căn cứ mới được quyền thực hiện biện pháp an toàn đã ủy quyền.

### 3.4. Khi nâng mức, điều gì thay đổi ngoài nhãn?

Tùy quy định, mức mới có thể kéo theo:

- IC hoặc quản lý ứng cứu cấp phù hợp;
- Bổ sung chuyên gia cơ sở dữ liệu, hạ tầng, thanh toán, an ninh, nghiệp vụ hoặc truyền thông;
- Điều chỉnh nhịp cập nhật và danh sách stakeholder;
- Ưu tiên nguồn lực và hạn ra quyết định;
- Kiểm tra điều kiện ngoại lệ về nghĩa vụ/bảo mật;
- Ghi cập nhật timeline, báo cáo tác động và mốc kiểm chứng tiếp.

Cần mô tả **hành động thực tế** sau khi nâng mức, không dừng ở việc thay field trên ticket.

## 4. Quy tắc hạ mức: cần chứng cứ tích cực, không chỉ vắng lỗi

### 4.1. Ba trường hợp có thể tạo cơ sở hạ mức

1. **Bác bỏ phạm vi hoặc hậu quả đã suy đoán:** một cảnh báo đến từ môi trường kiểm thử, hoặc một dashboard bị cấu hình sai; phép kiểm tra độc lập chứng minh production không bị tác động như giả định.
2. **Khoanh vùng đáng tin:** sau khi đối chiếu tenant, vùng và journey, lỗi chỉ ở một tính năng phụ; không có dấu hiệu dữ liệu sai hoặc hậu quả đặc biệt trong phạm vi đã kiểm tra.
3. **Phục hồi và xử lý hậu quả được xác minh:** đường gây lỗi đã dừng, người dùng trong các nhóm ảnh hưởng hoàn thành tác vụ, dữ liệu và backlog đã được đối soát hoặc có xử lý tồn dư theo chính sách.

Với trường hợp thứ ba, cần **kiểm tra quy tắc vòng đời của tổ chức**: có nơi không hạ nhãn incident từ SEV1 xuống SEV3 sau khi hồi phục, mà chuyển trạng thái sang `monitoring` và lưu `current_impact=low`. Không ép mọi công ty dùng cách “đổi nhãn khi phục hồi”.

### 4.2. Những tín hiệu không đủ để hạ mức

| Tín hiệu | Vì sao chưa đủ | Cần kiểm chứng thêm |
|---|---|---|
| `5xx` trở về 0 | Lỗi có thể xảy ra trước API; traffic hoặc telemetry có thể biến mất | Lưu lượng, dữ liệu edge, synthetic, hành trình người dùng |
| CPU/pod trở lại bình thường | Infrastructure health không chứng minh giao dịch cuối đúng | SLI nghiệp vụ, backlog, invariant dữ liệu |
| Rollback “thành công” | Code đã quay về nhưng dữ liệu được ghi sai vẫn còn | Kết quả end-to-end, đối soát dữ liệu, kiểm tra downstream |
| Đối tác ngừng báo lỗi | Không có phản ánh mới chưa chứng minh đã phục hồi | Kiểm tra nghiệp vụ chủ động, nguồn độc lập |
| Đã chuyển vùng | Vùng đích có thể thiếu dữ liệu, timeout hoặc tiếp tục phát lỗi | Khả dụng, độ trễ, tính đúng đắn tại vùng mới |
| Không thấy truy cập trái phép trong audit | Audit có thể thiếu khoảng thời gian, kênh hoặc log đã lấy mẫu | Độ bao phủ log, đường truy cập, quy trình đánh giá bảo mật |
| Chỉ còn một tenant | Một tenant có thể vẫn bị outage toàn phần hoặc có nghĩa vụ trọng yếu | Hậu quả trong tenant và phương án phục hồi |

**Quy tắc:** Hạ mức dựa trên **kết quả được chứng minh**. Nếu một nhánh dữ liệu hoặc bảo mật vẫn chưa kết luận, nói rõ đó là phần tồn dư; quyết định hạ hoặc giữ severity cần do vai trò có thẩm quyền theo chính sách.

### 4.3. Chống dao động severity (severity flapping)

Một tỷ lệ lỗi gần ngưỡng có thể đổi qua lại do cửa sổ đo ngắn, số mẫu nhỏ, retry hoặc trễ ingestion. Nếu cứ thấy 4,9% thì hạ, 5,1% thì nâng, nhóm sẽ liên tục đổi nhịp ứng cứu.

Có thể dùng những biện pháp sau trong chính sách:

- **Ngưỡng và cửa sổ khác nhau cho nâng và hạ** khi phù hợp: dễ nâng sớm ở rủi ro nặng, yêu cầu phục hồi ổn định trước khi hạ.
- **Tối thiểu số mẫu và kiểm tra độ tươi**: không dùng tỷ lệ từ 1/1 thao tác như bằng chứng chắc chắn cho toàn hệ thống.
- **Xác minh nhiều nguồn:** journey SLI, synthetic, sự kiện nghiệp vụ, đối soát.
- **Điều kiện ổn định có giới hạn:** ví dụ một số cửa sổ liên tục đạt SLO/đường cơ sở theo runbook.
- **Quyết định bằng con người có ủy quyền** ở ranh giới hậu quả đặc biệt, dữ liệu hoặc an toàn.

**Không đặt cooldown làm trì hoãn nâng mức khi đã có bằng chứng tổn hại nghiêm trọng.** Cơ chế chống dao động chủ yếu hữu ích cho việc **hạ mức hoặc kết luận ổn định**; dấu hiệu mất dữ liệu, lộ thông tin hay an toàn cần được xử lý ngay theo quy trình.

### 4.4. Kiểm chứng thời gian hồi phục và tác động tích lũy

Nếu incident kéo dài 25 phút rồi ngừng phát sinh lỗi, vẫn cần đo:

- Có bao nhiêu người dùng/tenant thực sự có thể hoàn thành hành trình sau mitigation?
- Có giao dịch nào **pending, trùng, mất hoặc sai** từ cửa sổ lỗi?
- Các queue/backlog, cache, replica hoặc bên thứ ba đã về trạng thái nhất quán chưa?
- Có người dùng bỏ lỡ hạn không thể bù lại dù chức năng đã chạy lại?
- Có phát hiện tái phát trong thời gian theo dõi do runbook quy định không?

Việc “hiện tại không còn lỗi mới” khác “đã xử lý toàn bộ hậu quả đã xảy ra”. Nếu chính sách cho phép đóng incident với remediation còn mở, các đầu việc tồn dư cần owner, hạn và tiêu chí nghiệm thu.

## 5. Quy trình ra quyết định điều chỉnh severity

### 5.1. Vòng lặp ra quyết định có truy vết

```mermaid
flowchart TD
    A["Bằng chứng mới xuất hiện"] --> B["Xác nhận nguồn, thời điểm, phạm vi, độ tin cậy"]
    B --> C["Cập nhật confirmed / suspected / unknown"]
    C --> D["Đối chiếu tiêu chí tác động và ngoại lệ severity"]
    D --> E{"Hậu quả hoặc phạm vi nghiêm trọng hơn?"}
    E -->|"Có"| F["Escalate sớm; đề xuất nâng mức với căn cứ"]
    E -->|"Không"| G{"Có chứng cứ tích cực tác động giảm/bị bác bỏ?"}
    G -->|"Chưa"| H["Giữ mức; tiếp tục kiểm tra và mốc xét lại"]
    G -->|"Có"| I["Kiểm tra đủ điều kiện hạ theo chính sách và hậu quả tồn dư"]
    F --> J["IC hoặc người được ủy quyền ra quyết định"]
    I --> J
    H --> K["Ghi quyết định giữ mức và điều chưa biết"]
    J --> L["Ghi mức cũ/mới, severity đỉnh, bằng chứng, thời điểm"]
    L --> M["Điều chỉnh nguồn lực, priority và truyền thông"]
    K --> M
    M --> N["Mitigate, xác minh kết quả, đánh giá lại khi có bằng chứng"]
    N --> A
```

Sơ đồ là khung phối hợp. Với incident bảo mật, quy trình chuyên biệt có thể quy định người ra quyết định, phân loại hoặc thông báo riêng; IC kỹ thuật phải phối hợp và không tự vượt quyền.

### 5.2. Sáu bước thực hành trong một cuộc cập nhật

**Bước 1 — Khóa mốc đánh giá:** xác nhận bằng chứng thuộc cửa sổ nào, tránh so metric 5 phút với số liệu 24 giờ mà không giải thích.

**Bước 2 — Cập nhật tác động:** đếm lại hành trình đủ điều kiện, người dùng/tenant/vùng, mức chậm/sai dữ liệu, khả năng đảo ngược; phân biệt số liệu mới với số đã báo.

**Bước 3 — Đánh giá độ tin cậy:** nguồn có trễ/mất mẫu? Bằng chứng trực tiếp hay suy luận? Có nguồn độc lập và phép kiểm chứng/bác bỏ không?

**Bước 4 — Áp policy:** tìm điều kiện nâng/hạ, ngưỡng đặc biệt, vai trò cần mời. Nếu chưa đủ, giữ hoặc điều chỉnh mức tạm thời có giải trình, không buộc phải giả định mọi trường chưa rõ đều bằng 0.

**Bước 5 — Ra quyết định và thực thi:** người được ủy quyền chọn `upgrade`, `downgrade` hoặc `no_change`; ghi mục đích, phương án giảm thiểu, priority của hành động và người chịu trách nhiệm.

**Bước 6 — Truyền thông và đặt mốc kế tiếp:** báo mức mới/tác động mới, lý do, điều còn chưa biết, hệ quả đối với nguồn lực và thời điểm cập nhật tiếp.

### 5.3. Nếu quyết định là giữ nguyên thì vẫn cần ghi lại

Một bản ghi `no_change` có giá trị khi chứng minh nhóm đã xem xét bằng chứng mới. Ví dụ:

> “09:18 — Gateway 5xx đã giảm, nhưng kiểm tra checkout cuối người dùng còn thất bại ở vùng Đông và 120 giao dịch pending chưa đối soát. **Giữ SEV2** theo hậu quả đang diễn ra; kiểm tra lại sau khi xác nhận journey success và trạng thái giao dịch.”

Không có trường `no_change`, người đọc timeline có thể tưởng đội ứng cứu đã bỏ qua tín hiệu hồi phục hoặc ngược lại đã quên đánh giá lại.

## 6. Thẩm quyền, vai trò và nhịp đánh giá lại

### 6.1. Ai đề xuất, ai xác nhận, ai được thông báo?

| Vai trò | Trách nhiệm chính |
|---|---|
| **On-call/technical lead** | Thu thập tín hiệu, khoanh vùng, đề xuất thay đổi severity kèm bằng chứng; thực hiện mitigation được ủy quyền |
| **Incident Commander (IC)** | Điều phối quyết định severity/priority theo chính sách, bảo đảm owner và thời điểm xét lại, duy trì bức tranh tác động |
| **Impact/observability lead** | Xác nhận định nghĩa mẫu số, độ tươi telemetry, ảnh hưởng theo vùng/tenant, nguồn đo độc lập |
| **Chủ nghiệp vụ/chủ dữ liệu** | Xác minh hậu quả hợp đồng, tiền, dữ liệu, khả năng đảo ngược và tiêu chí nghiệp vụ phục hồi |
| **Security/privacy lead** | Đánh giá lộ thông tin, chứng cứ an ninh và quyết định theo quy trình riêng |
| **Comms/scribe** | Ghi timeline, quyết định, thông báo cho stakeholder và chuẩn bị bản cập nhật tiếp theo |

Quyền **đổi field severity** không nhất thiết thuộc người có quyền sửa ticket. Runbook phải phân biệt **quyền thao tác công cụ** và **thẩm quyền phê duyệt mức phân cấp**.

### 6.2. Nhịp họp không thay thế trigger khẩn

Một nhịp cập nhật định kỳ giúp giảm nhiễu, nhưng bằng chứng như **mất dữ liệu đang tiếp diễn, lộ thông tin nhạy cảm, outage lan vùng** cần được báo ngay mà không đợi cuộc họp kế tiếp. Một cơ chế hợp lý:

- Có **mốc đánh giá định kỳ** theo chính sách khi tác động ổn định.
- Có **trigger ngoài lịch** cho dữ liệu, an toàn, mở rộng phạm vi, mất mitigation hoặc hết hạn nghiệp vụ.
- Mỗi giả thuyết chưa rõ có **owner và hạn kiểm chứng** dựa trên hậu quả nếu chậm.
- Khi đổi mức, nhịp thông báo và nhóm tham gia được cập nhật tương ứng.

Không áp một số phút cố định cho mọi môi trường; thang thời gian phải dựa vào SLO, nghiệp vụ, mức độ đảo ngược và quy trình công ty.

### 6.3. Tranh luận về SEV phải có điểm kết thúc

Nếu hai nhóm bất đồng, IC có thể yêu cầu trả lời ngắn:

1. **Mỗi bên đang dùng chứng cứ nào và định nghĩa mẫu số gì?**
2. **Tiêu chí policy nào bị/được thỏa?**
3. **Phép kiểm tra nào có thể phân xử nhanh?**
4. **Rủi ro nếu tiếp tục giữ mức hiện tại là gì?**
5. **Trong lúc chờ, hành động giảm hại nào không được trì hoãn?**

Quyết định tạm thời cần người chịu trách nhiệm và mốc xem lại. Mục tiêu không phải tìm “nhãn đẹp”, mà là **huy động đúng để giảm hại và mô tả sự cố trung thực**.

## 7. Truyền thông khi severity thay đổi

### 7.1. Khi nâng mức

Thông báo phải cho thấy **vì sao** mức thay đổi, không chỉ gửi “SEV2 → SEV1”.

Một bản cập nhật nội bộ tốt:

> **09:16 ICT — Nâng SEV2 lên SEV1 (ví dụ theo chính sách nội bộ)**
>
> - **Bằng chứng mới:** 4.200/10.000 lượt checkout đủ điều kiện tại vùng Đông thất bại trong 10 phút, lan sang một nhóm tenant quan trọng; số liệu nghiệp vụ và synthetic đã xác nhận.
> - **Hậu quả:** Nhiều khách hàng không hoàn tất thanh toán; đang kiểm tra giao dịch pending.
> - **Quyết định:** IC nâng mức do tác động rộng hơn so với đánh giá 09:08.
> - **Hành động:** Bổ sung đội payment và database, đẩy rollback có kiểm soát, mở nhịp cập nhật theo mức mới.
> - **Chưa rõ:** Có thu tiền trùng hoặc thiếu đơn hàng hay không.
> - **Cập nhật tiếp:** Sau khi có kết quả rollback và đối soát ban đầu.

Đừng báo phạm vi dự báo như sự thật đã xác nhận; ghi “nguy cơ lan” riêng nếu traffic chưa thực sự mở rộng.

### 7.2. Khi hạ mức hoặc chuyển sang theo dõi

Nên nêu bằng chứng **phục hồi ở chính nhóm từng lỗi**, và trạng thái hậu quả tồn dư:

> **10:05 ICT — Tác động hiện tại giảm; chuyển sang monitoring**
>
> - **Bằng chứng mới:** Checkout vùng Đông trở lại đường cơ sở trên ba cửa sổ quan sát theo runbook; synthetic ở web/mobile thành công và không có lỗi giao dịch mới.
> - **Dữ liệu:** Danh sách giao dịch pending đã được đối soát; hai giao dịch cần hỗ trợ khách hàng có owner và hạn xử lý riêng.
> - **Quyết định:** IC ghi tác động hiện tại ở mức thấp/đề xuất hạ severity theo chính sách. **Severity đỉnh trong incident vẫn là SEV1**.
> - **Tiếp theo:** Theo dõi tái phát và thông báo trạng thái cuối sau đủ thời gian quan sát.

Nếu tổ chức giữ nguyên SEV1 cho cả incident thì viết rõ **“SEV1 (historical), state=monitoring, current impact reduced”**, không gán một trường `current_severity=SEV3` trái chính sách.

### 7.3. Với khách hàng và bên ngoài

Thông báo bên ngoài cần tập trung vào **trải nghiệm và tác động đã xác minh**: khu vực, chức năng, thời gian, biện pháp khắc phục và lần cập nhật tiếp theo. Không bắt người dùng hiểu nhãn SEV nội bộ; cũng không tuyên bố “sự cố nghiêm trọng đã hết” chỉ vì vừa hạ mức.

Nếu có dấu hiệu lộ dữ liệu, sai tiền, nghĩa vụ hợp đồng hoặc pháp lý, thông tin phải được kiểm duyệt theo luồng có thẩm quyền. Không đưa dữ liệu nhạy cảm, thông tin truy cập hoặc chi tiết điều tra chưa được kiểm chứng vào bản tin rộng.

### 7.4. Gửi cập nhật cho đúng người, tránh mất đồng bộ

Khi nâng/hạ mức, kiểm tra:

- Có cập nhật **incident channel, timeline, dashboard, ticket** và status page nếu đang sử dụng?
- Các nhóm đã được huy động ở mức trước có biết điều gì thay đổi?
- Nhóm tiếp nhận handoff có hiểu **severity đỉnh, tác động hiện tại, việc còn mở và trigger nâng lại**?
- Người dùng/đối tác có nhận thông báo theo quy trình nếu mức tác động hoặc phạm vi thay đổi đáng kể?

Một incident có thể bị “hạ trên ticket” nhưng vẫn đang được báo là SEV1 ở kênh khác. Thông tin không nhất quán gây nhầm quyền điều phối và quyết định.

## 8. Bảy tình huống ứng dụng phân cấp lại

### Tình huống A — Outage thực tế rộng hơn biểu đồ ban đầu

**Lúc đầu:** 150 người dùng đăng nhập thất bại ở vùng Đông; tạm phân cấp `SEV3` theo phạm vi hẹp.

**Bằng chứng mới:** Edge và RUM cho thấy 95% lượt đăng nhập đủ điều kiện của toàn vùng Đông thất bại trong 12 phút. Số người dùng duy nhất và tenant tăng mạnh.

**Quyết định:** IC xem xét **nâng mức** vì outage gần như toàn vùng; ghi tử số/mẫu số của vùng và mức độ tin cậy, áp chính sách. Không chỉ báo “5xx toàn cầu tăng 2%”.

**Xác minh tiếp:** Một phần traffic có đến vùng dự phòng không? Lỗi đang tiếp diễn? Người dùng vùng Đông có thật đăng nhập được sau failover?

### Tình huống B — Phát hiện giao dịch trùng sau khi availability hồi phục

**Lúc đầu:** Checkout timeout, được phân cấp theo availability và đã rollback.

**Bằng chứng mới:** Đối soát từ nguồn thanh toán độc lập xác nhận 24 đơn có dấu hiệu thu tiền trùng; một số đã được ghi nhận hai lần.

**Quyết định:** **Không hạ severity chỉ vì API đã phục hồi.** Escalate chủ thanh toán và dữ liệu, đánh giá mức hậu quả tài chính/correctness, có thể cần nâng hoặc giữ mức nghiêm trọng cao theo chính sách.

**Xác minh tiếp:** Tập giao dịch còn có nguy cơ, idempotency, tính đúng đắn của xử lý bù trừ và tác động tới khách hàng.

### Tình huống C — Ban đầu nghi lộ dữ liệu, bằng chứng sau đó bác bỏ một phần

**Lúc đầu:** Cảnh báo thay đổi quyền làm nghi một kho đối tượng nhạy cảm công khai; nhóm bảo mật được huy động, severity tạm thời thận trọng.

**Bằng chứng mới:** Chủ hệ thống chứng minh policy không cho truy cập từ ngoài và thử nghiệm có kiểm soát xác nhận các đường đọc ngoài quyền bị từ chối; tuy nhiên vẫn còn một khoảng audit thiếu.

**Quyết định:** Có thể **thu hẹp giả thuyết hoặc hạ mức theo quy trình bảo mật** nếu bằng chứng đủ bao phủ. Không tuyên bố “chắc chắn không có truy cập” trong khoảng log khuyết; phải để security lead phê duyệt phạm vi kết luận.

**Xác minh tiếp:** Các đường truy cập khác, bản sao/cache, loại dữ liệu và giới hạn log; ghi rủi ro tồn dư.

### Tình huống D — Dashboard lỗi làm tỷ lệ thất bại cao giả

**Lúc đầu:** Dashboard báo 60% payment failures, IC gán mức cao vì nghi outage.

**Bằng chứng mới:** Xác định một collector lặp sự kiện thất bại và không ghi sự kiện thành công. Business-event store, synthetic checkout và đối soát độc lập cho thấy không có tác động tương ứng.

**Quyết định:** Có căn cứ **hạ/bác bỏ severity về tác động người dùng** sau khi xác minh, đồng thời mở đầu việc sửa hệ thống quan sát. Không cần giữ huy động mức cao chỉ để tránh thừa nhận phép đo ban đầu sai.

**Hậu kiểm:** Vì sao rule không kiểm tra freshness, mẫu số và dữ liệu nguồn độc lập?

### Tình huống E — Traffic chuyển vùng làm lỗi “biến mất”

**Lúc đầu:** Cụm vùng A mất khả dụng, được phân cấp mức cao.

**Bằng chứng mới:** Sau failover, request count tại vùng A về 0 và biểu đồ lỗi vùng A không còn vạch đỏ. Vùng B nhận lưu lượng, nhưng 15% phiên ở một nhóm tenant vẫn không hoàn tất do dữ liệu không đồng bộ.

**Quyết định:** **Giữ hoặc nâng mức theo tác động còn diễn ra**, không hạ do `0 errors` tại vùng A. Xác minh user journey tại vùng B, khả năng xử lý backlog và tính nhất quán dữ liệu.

**Xác minh tiếp:** Giao dịch pending, thông tin phiên, replication lag và fallback của các tenant trọng yếu.

### Tình huống F — Canary được cô lập trước khi tăng traffic

**Lúc đầu:** Canary 0,5% traffic lỗi, 8 người dùng đã xác nhận bị ảnh hưởng. Kế hoạch tự động tăng lên 100% sau 5 phút.

**Bằng chứng mới:** Release owner dừng rollout và khẳng định không có traffic ngoài canary chuyển sang bản mới; hành trình canary trở lại bình thường sau rollback; không có tác động dữ liệu trong tập đã đối soát.

**Quyết định:** **Priority P0 đã hoàn thành**, severity tác động hiện tại và trạng thái incident được đánh giá theo bằng chứng. Không ghi rằng 100% khách hàng từng bị outage; severity đỉnh và lịch sử quyết định giữ nguyên.

**Hậu kiểm:** Điều kiện tự ngừng canary và telemetry trước khi tăng traffic có đủ không?

### Tình huống G — Bằng chứng muộn xuất hiện sau khi incident đã đóng

**Lúc đầu:** Một sự cố kéo dài 7 phút đã được đóng, impact ghi là lỗi hiển thị hẹp.

**Bằng chứng mới vào ngày hôm sau:** Reconciliation cho thấy một batch đã tạo hóa đơn sai trong chính cửa sổ đó.

**Quyết định:** Không âm thầm thay toàn bộ sự kiện và phát biểu cũ. Ghi **bằng chứng đến muộn**, xác định thời gian tác động thực, đánh giá theo chính sách về mở lại incident, khai báo incident mới có liên kết hoặc cập nhật phân loại hậu kiểm. Mời chủ dữ liệu/nghiệp vụ; thông báo bổ sung nếu được yêu cầu.

**Hậu kiểm:** Vì sao phải đến ngày hôm sau mới đối soát? Tiêu chí `resolved` có thiếu bước kiểm tra correctness không?

Các tình huống đều có điểm chung: **thay đổi mức phải dựa trên sự thay đổi trong hiểu biết có căn cứ**, không phải tâm lý lo ngại hoặc mong muốn kết thúc nhanh.

## 9. Timeline ví dụ: một incident được phân cấp lại nhiều lần

Đây là ví dụ **giả định**, minh họa chính sách cho phép ghi cả `current_severity` và `peak_severity` trong khi incident mở:

| Thời điểm ICT | Bằng chứng đến lúc đó | Đánh giá/ra quyết định | Việc tiếp theo |
|---|---|---|---|
| **10:02** | Có 3 synthetic checkout thất bại; chưa biết ảnh hưởng khách hàng | `SEV3 tạm thời`, confidence thấp; khai báo điều tra | Kiểm tra business events, edge và vùng |
| **10:09** | 2.100/7.000 lượt checkout vùng Đông thất bại trong 10 phút (30%), đủ dữ liệu đối chiếu | IC **nâng lên SEV2** theo chính sách minh họa; peak=SEV2 | Rollback; mời chủ payment; thông báo phạm vi |
| **10:17** | Phát hiện 2 tenant trọng yếu cũng mất checkout toàn phần; không có workaround an toàn | IC **nâng lên SEV1** theo tiêu chí nhóm trọng yếu; peak=SEV1 | Tăng nguồn lực và nhịp cập nhật |
| **10:26** | Sau rollback, request lỗi giảm nhưng 140 giao dịch pending chưa đối soát | **Giữ SEV1**; không suy phục hồi từ dashboard | Đối soát transaction ID và kiểm tra failover |
| **10:44** | Checkout thành công ổn định ở các nhóm đã lỗi; 140 giao dịch được đối soát, chưa phát hiện thu trùng | Theo chính sách minh họa: `current_severity=SEV3`, `peak=SEV1`, `state=monitoring` | Theo dõi tái phát; cập nhật stakeholder |
| **11:15** | Đủ cửa sổ theo dõi; hành trình và dữ liệu đúng; tồn dư có owner | `state=resolved`; hồ sơ lịch sử ghi **peak SEV1** | Postmortem, cải tiến telemetry/runbook |

Trong tổ chức **không cho hạ nhãn severity** sau khi từng là SEV1, hàng 10:44 sẽ ghi `severity=SEV1`, `current_impact=low`, `state=monitoring` và ghi nguyên lý do phục hồi; các bước còn lại giữ ý nghĩa. **Không thay đổi policy chỉ để áp timeline ví dụ.**

Cách tính `2.100 / 7.000 = 30%` phải dùng cùng cửa sổ, hành trình và điều kiện đủ; số lượt thử không phải số người dùng duy nhất. Các ngưỡng SEV trong ví dụ có tính giả định, cần được chủ dịch vụ và Incident Command chuẩn hóa trước khi vận hành.

## 10. Mẫu hồ sơ quyết định thay đổi severity

### 10.1. Bản ghi hiện tại và lịch sử thay đổi

Định dạng YAML dưới đây chỉ để minh họa cấu trúc dữ liệu, không phải schema hoặc chính sách đang có hiệu lực:

```yaml
incident_id: INC-SEV-CHANGE-EXAMPLE
module: DEVOPS_INCIDENT_MANAGEMENT
state: mitigating

classification:
  initial_severity: SEV3
  current_severity: SEV1
  peak_severity: SEV1
  policy_version: "severity-policy-example-v1"
  classification_mode: "dynamic-current-and-peak"

current_impact:
  journey: checkout
  region: "East"
  eligible_attempts: 7000
  failed_attempts: 2100
  failure_rate_percent: 30.0
  affected_tenants_confirmed: 2
  correctness_status: "Đang đối soát"
  evidence_window: "10:00-10:10 ICT"

latest_decision:
  decision_id: "D-003"
  decision_type: upgrade
  from_severity: SEV2
  to_severity: SEV1
  decision_at: "10:17 ICT"
  owner: incident-commander
  evidence:
    - "Checkout lỗi toàn phần ở hai tenant trọng yếu"
    - "Chưa có workaround an toàn đã xác minh"
  confidence: medium
  unknowns:
    - "Số người dùng duy nhất đã bị chặn"
    - "Giao dịch pending có tạo trùng không"
  next_review: "Sau kết quả rollback và đối soát ban đầu"

history:
  - decision_id: "D-001"
    decision_at: "10:02 ICT"
    from_severity: null
    to_severity: SEV3
    reason: "Sự cố tạm thời dựa vào synthetic checkout"
  - decision_id: "D-002"
    decision_at: "10:09 ICT"
    from_severity: SEV3
    to_severity: SEV2
    reason: "30% checkout attempts vùng Đông thất bại"
  - decision_id: "D-003"
    decision_at: "10:17 ICT"
    from_severity: SEV2
    to_severity: SEV1
    reason: "Phát hiện outage toàn phần ở nhóm tenant trọng yếu"
```

Nếu đang vận hành theo **severity cố định theo đỉnh**, thay `current_severity` bằng `incident_severity` và lưu `current_impact` riêng; không tự sửa một quy trình đã ban hành.

Một bản ghi thực cần ID nguồn chứng cứ, thời gian tuyệt đối có timezone, người phê duyệt, đường dẫn bằng chứng được kiểm soát quyền, quyết định truyền thông và phần việc còn mở. **Không dán token, dữ liệu cá nhân hay danh sách giao dịch nhạy cảm lên kênh incident rộng.**

### 10.2. Mã giả quy trình đánh giá lại

```text
evidence = validate_new_evidence(
    source, event_time, observed_at,
    journey, scope, sample_quality, confidence
)

impact = reassess_user_and_business_impact(
    confirmed=evidence.confirmed,
    suspected=evidence.suspected,
    unknowns=evidence.unknowns
)

if impact.indicates_urgent_irreversible_harm:
    escalate_according_to_specialist_policy()
    prioritize_safe_containment()  # Không đợi đủ số liệu mới chặn hại

proposal = compare_with_severity_policy(
    impact, current_classification, policy_version
)

if proposal.is_upgrade:
    request_authorized_decision_without_unnecessary_delay()
elif proposal.is_downgrade:
    require_verified_recovery_or_disproved_impact()
    check_residual_data_and_security_risks()
else:
    record_no_change_reason()

record_decision_with_evidence_and_time()
preserve_peak_severity_and_history()
update_owners_priority_communications_next_review()
```

Mã giả dùng để thiết kế checklist, **không phải chương trình tự động đánh giá severity**. Hệ thống tự động có thể gợi ý, nhưng các ngoại lệ về dữ liệu, bảo mật, thời hạn và tác động nghiệp vụ vẫn cần cơ chế phê duyệt tương ứng.

## 11. Lỗi phổ biến khi phân cấp lại và cách khắc phục

| Cách làm sai | Hệ quả | Cách khắc phục |
|---|---|---|
| Nâng mức theo một metric chưa xác minh mẫu số | Báo động sai, huy động nguồn lực sai, giảm niềm tin | Kiểm tra freshness, phân tổ, hành trình và nguồn độc lập |
| Chậm nâng mức vì đợi họp định kỳ | Tổn hại tiếp tục tăng, mất cửa sổ khống chế | Trigger khẩn cho hại dữ liệu/an toàn và phạm vi lan rộng |
| Hạ mức ngay sau thao tác rollback | Hậu quả tồn dư như giao dịch trùng vẫn chưa xử lý | Xác minh business outcome, backlog, correctness và stability |
| Hạ mức khi exporter mất log | Đánh đồng thiếu quan sát với phục hồi | Kiểm tra sample volume, nguồn edge, RUM và synthetic |
| Đổi SEV nhưng không đổi điều phối/truyền thông | Stakeholder và đội kỹ thuật dùng nhịp ứng cứu cũ | Checklist thay đổi mức gắn role, owner, cadence, notification |
| Ghi đè mức cũ trong ticket | Mất timeline và mức đỉnh, hậu kiểm sai sự thật | Dùng append-only decision log, peak severity và lý do |
| Giữ SEV cao dù đã bác bỏ tác động bằng chứng tốt | Nhiễu vận hành, báo cáo thiếu trung thực | Hạ/điều chỉnh theo policy, vẫn lưu quyết định ban đầu |
| Cho severity và priority là một | Đổi nhãn incident để thúc việc gấp, thống kê sai | Dùng trường riêng cho tác động và hành động khẩn |
| Không ghi quyết định “giữ nguyên” | Khó biết đội đã xem xét bằng chứng mới chưa | Lưu `no_change` với bằng chứng, unknowns và mốc xét lại |
| Chỉ đếm số lượng người dùng, bỏ qua một bản ghi dữ liệu nhạy cảm | Đánh giá thấp hậu quả rất lớn | Nhánh ngoại lệ dữ liệu, an toàn và nghiệp vụ |
| Thay đổi lịch sử khi có dữ liệu muộn | Che độ trễ phát hiện và làm sai postmortem | Tách event time/observation time/decision time |

## 12. Diễn tập và kiểm tra chất lượng quy trình điều chỉnh

### 12.1. Bài tập theo từng lượt phát bằng chứng

Cho một nhóm on-call và một người đóng vai IC cùng xử lý kịch bản checkout. Không đưa tất cả dữ liệu ngay từ đầu; chia thành **vòng công bố bằng chứng**:

1. **Vòng A:** Một phản ánh checkout lỗi, synthetic thất bại; chưa có mẫu số. Nhóm khai báo, ghi tạm severity, người xác minh và mốc xem lại.
2. **Vòng B:** Business-event metrics cho thấy 28% checkout vùng Đông thất bại, số lượng đủ mẫu. Nhóm quyết định nâng/giữ theo policy, xác định hành động và người nhận thông tin.
3. **Vòng C:** Rollback thành công, API không còn 5xx, nhưng queue có 200 giao dịch pending. Nhóm phải giải thích vì sao chưa đủ để hạ/đóng.
4. **Vòng D:** Giao dịch pending đã đối soát, journey success trong từng nhóm trở lại ngưỡng, không có lỗi mới trong cửa sổ theo runbook. Nhóm chọn chuyển trạng thái hoặc hạ current impact theo policy.
5. **Vòng E:** Một bản ghi muộn báo sai giá trị tài chính. Nhóm quyết định kích hoạt điều tra/incident bổ sung và giữ toàn bộ lịch sử.

Đánh giá dựa trên **bằng chứng, tốc độ khống chế đúng lúc, lý do ra quyết định, nhịp truyền thông, quyền hạn và sự trung thực của timeline**, không chỉ việc chọn trùng một nhãn SEV từ đáp án.

### 12.2. Thước đo cải tiến có thể theo dõi

- **Thời gian từ bằng chứng đủ căn cứ tới quyết định nâng mức:** đo theo các mốc `observed_at` và `decision_at`, không trộn với thời gian tác động.
- **Độ nhất quán giữa IC:** với cùng dữ liệu/policy, hai nhóm có chọn mức tương tự và giải thích giống nhau không?
- **Tỷ lệ đổi mức không kèm nguồn/lý do:** phát hiện chỗ timeline thiếu chứng cứ.
- **Số lần hạ mức rồi tái nâng do kết luận phục hồi vội:** xem chất lượng điều kiện ổn định, không dùng làm chỉ tiêu gây áp lực giữ mức cao.
- **Độ bao phủ của chỉ số user journey và correctness:** bao nhiêu incident có chứng cứ từ trải nghiệm người dùng, đối soát và phân tổ.
- **Sự đúng hạn của cập nhật stakeholder:** có gửi thông báo khi phân cấp thay đổi, không chỉ khi issue được đóng?
- **Chất lượng việc xử lý hậu quả tồn dư:** số việc có owner, hạn và chứng cứ hoàn tất.

Không tối ưu “ít lần nâng SEV” hay “số phút ở SEV1 càng ít càng tốt” như mục tiêu độc lập: những chỉ số đó có thể khuyến khích **đánh giá thấp và hạ vội**. Mục tiêu là phân loại đúng, ứng cứu kịp và minh bạch.

### 12.3. Postmortem không đổ lỗi

Sau incident, cần hỏi:

- Vì sao bằng chứng nghiêm trọng xuất hiện muộn: telemetry, định nghĩa SLI, sampling hay liên hệ giữa kỹ thuật và nghiệp vụ?
- Điều kiện nâng/hạ có đủ rõ cho on-call và IC không, hay phụ thuộc vào suy đoán cá nhân?
- Có bị trì hoãn nâng mức vì muốn tránh huy động, hoặc hạ mức vì áp lực báo cáo không?
- Khi đổi mức, runbook có tự động nhắc cập nhật communication, owner và cadence không?
- Quyết định hạ có kiểm tra những hậu quả chậm phát hiện như sai dữ liệu, thanh toán trùng, backlog không?
- Có giữ `peak_severity` và timeline quyết định, kể cả những đánh giá ban đầu sau đó được bác bỏ?
- Có thử nghiệm khả năng hệ thống báo cáo khi metric mất dữ liệu, vùng lỗi hoặc quyền truy cập thay đổi không?

Đầu ra nên là cải tiến **có owner, hạn và tiêu chí nghiệm thu**: quy tắc phân cấp có phiên bản, checklist hạ mức, chỉ số hoàn tất hành trình, đối soát dữ liệu, quan sát telemetry freshness, kịch bản tabletop và mẫu thông báo đổi mức.

## 13. Checklist trước khi chấp nhận một quyết định đổi SEV

- [ ] **Bằng chứng mới** có nguồn, thời điểm sự kiện, thời điểm quan sát, hành trình và phạm vi rõ ràng.
- [ ] Đã ghi **tử số/mẫu số, cửa sổ đo, chất lượng telemetry và độ tin cậy**, không dùng một phần trăm không rõ định nghĩa.
- [ ] Đã tách **confirmed impact, suspected impact, projected risk, verified unaffected và unknown**.
- [ ] Đã đối chiếu **hậu quả thật đối với người dùng/nghiệp vụ/dữ liệu**, không chỉ CPU, `5xx` hoặc số lượng cảnh báo.
- [ ] Với **nâng mức**, đã xác minh điều kiện policy hoặc ngoại lệ nguy hiểm, không trì hoãn khống chế an toàn.
- [ ] Với **hạ mức**, đã có chứng cứ tích cực về khoanh vùng hoặc phục hồi; không chỉ thấy traffic/log biến mất.
- [ ] Đã xem xét **backlog, dữ liệu sai/mất/lộ, giao dịch tồn dư, vùng/tenant trọng yếu và khả năng tái phát**.
- [ ] Đã xác định policy **cho phép severity động hay giữ nhãn incident theo đỉnh**.
- [ ] Có **người ra quyết định, mức cũ/mới hoặc `no_change`, lý do và thời điểm**, kèm ID bằng chứng.
- [ ] **Severity đỉnh và toàn bộ lịch sử** được giữ nguyên, không bị ghi đè hồi tố.
- [ ] Đã kiểm tra tác động của quyết định tới **priority hành động, nguồn lực, owner, nhịp cập nhật và đối tượng thông báo**.
- [ ] Có **mốc xét lại** theo nguy cơ và deadline, không chỉ theo thói quen họp.
- [ ] Khi đủ điều kiện khôi phục, đã xác minh **người dùng và dữ liệu thực sự trở lại trạng thái chấp nhận được**.

**Ghi nhớ:** Điều chỉnh severity là **quá trình học từ bằng chứng trong lúc sự cố diễn ra**. Nâng đủ sớm khi hậu quả có căn cứ trở nên nghiêm trọng hơn, hạ khi đã có chứng cứ phục hồi hoặc bác bỏ tác động, và luôn giữ nguyên lịch sử cùng mức đỉnh. Một quyết định đúng không chỉ đổi nhãn: nó phải thay đổi cách điều phối, giảm thiểu, truyền thông và kiểm chứng sao cho phù hợp với những gì đội ứng cứu thực sự biết tại thời điểm đó.
