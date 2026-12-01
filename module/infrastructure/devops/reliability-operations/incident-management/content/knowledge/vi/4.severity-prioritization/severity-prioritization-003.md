# Đánh giá ảnh hưởng đến tính sẵn sàng, độ trễ và tính đúng đắn

Một hệ thống trả về mã HTTP 200 không có nghĩa người dùng đã hoàn thành công việc. Trang thanh toán có thể tải thành công nhưng mất 20 giây; giao dịch có thể được xác nhận nhanh nhưng bị ghi hai lần; dịch vụ có thể hoạt động bình thường ở phần lớn khu vực trong khi một nhóm khách hàng hoàn toàn không truy cập được. Khi phân cấp sự cố, cần nhìn qua ba chiều tác động bổ trợ cho nhau:

- **Tính sẵn sàng (availability):** Người dùng có thể thực hiện tác vụ cần thiết hay không?
- **Độ trễ (latency):** Tác vụ có hoàn thành trong khoảng thời gian còn hữu ích với người dùng hay không?
- **Tính đúng đắn (correctness):** Kết quả và trạng thái dữ liệu có đúng theo quy tắc nghiệp vụ, nhất quán và an toàn hay không?

Bài này thuộc chương **Phân cấp và ưu tiên** của module **DEVOPS_INCIDENT_MANAGEMENT**. Mục tiêu là đánh giá tác động từ tín hiệu kỹ thuật đến trải nghiệm thực tế, dùng bằng chứng để đề xuất severity, hỗ trợ Incident Commander (IC) điều phối điều tra và giảm thiểu, truyền thông có căn cứ, xác nhận phục hồi và cải tiến qua postmortem không đổ lỗi.

> **Nguyên tắc thực hành:** Đo cả ba chiều ở ranh giới hành trình người dùng; không suy ra “dịch vụ khỏe” từ một chỉ số tổng hợp. Khi có nhiều chiều bị ảnh hưởng, phân cấp theo **hậu quả nghiêm trọng nhất đã được hỗ trợ bởi bằng chứng**, đồng thời ghi đầy đủ các chiều còn lại.

Các thang SEV và ngưỡng trong bài chỉ là **ví dụ minh họa**, không phải chuẩn bắt buộc. Chính sách của tổ chức quyết định ngưỡng phân loại, nhóm người dùng trọng yếu, quyền nâng/hạ mức và quy trình thông báo.

## 1. Định nghĩa tác động theo hành trình người dùng

### 1.1. Một hành trình có thể “thành công” theo nhiều nghĩa

Xét hành trình mua hàng: người dùng mở trang → thêm sản phẩm vào giỏ → xác nhận đơn → thanh toán → nhận thông báo đơn thành công.

| Chiều quan sát | Câu hỏi ở hành trình mua hàng | Ví dụ thất bại |
|---|---|---|
| Tính sẵn sàng | Người dùng đủ điều kiện có tạo và thanh toán đơn được không? | Không tạo được đơn do timeout hoặc service unavailable |
| Độ trễ | Người dùng hoàn thành đơn trong thời gian chấp nhận được không? | Checkout mất 25 giây, nhiều người bỏ dở |
| Tính đúng đắn | Đơn, tiền, tồn kho và xác nhận có khớp thực tế không? | Khách bị trừ tiền hai lần, đặt thành công nhưng hệ thống ghi “thất bại” |

Một yêu cầu API trả `200` có thể thỏa điều kiện thành công của giao thức nhưng **không thỏa điều kiện thành công của nghiệp vụ**. Ngược lại, một mã `4xx` do người dùng nhập sai thông tin có thể là xử lý hợp lệ, không phải sự cố availability. Vì vậy, trước khi xây dashboard hoặc quy tắc severity, cần viết rõ **người dùng định làm gì** và **điều kiện nào chứng minh đã hoàn tất chính xác**.

### 1.2. Phạm vi, hậu quả và thời lượng vẫn là bối cảnh bắt buộc

Không thể gán severity đáng tin cậy chỉ từ một phần trăm.

1. **Phạm vi:** số người dùng duy nhất, phiên hoặc giao dịch đủ điều kiện; vùng, tenant, nền tảng, phiên bản; độ tập trung của lỗi.
2. **Hậu quả:** hành trình trọng yếu bị ngăn, chậm đến mức không dùng được, dữ liệu sai, thiệt hại tài chính, an toàn hoặc bảo mật.
3. **Thời lượng:** đang diễn ra bao lâu, liên tục hay gián đoạn, có backlog hoặc hậu quả kéo dài sau khi mã lỗi đã hết không?
4. **Tính đảo ngược:** có workaround an toàn và đã được kiểm chứng không; kết quả sai có sửa được mà không gây tác động mới không?
5. **Mức tin cậy:** đo trực tiếp hay suy luận; dữ liệu có thiếu vùng/kênh nào; cần kiểm tra gì tiếp?

Với các dấu hiệu ảnh hưởng dữ liệu, an toàn hoặc bảo mật, không chờ tỷ lệ người dùng vượt ngưỡng mới escalation. Phải dùng quy trình chuyên biệt của tổ chức và ghi severity tạm thời theo bằng chứng hiện có.

### 1.3. Mối quan hệ giữa SLI, SLO và severity

- **SLI (Service Level Indicator)** là phép đo chất lượng quan sát được: tỷ lệ thao tác thành công, tỷ lệ trả kết quả trong thời hạn, tỷ lệ đối soát đúng.
- **SLO (Service Level Objective)** là mục tiêu chất lượng áp dụng cho SLI trong một khoảng thời gian: ví dụ “ít nhất 99,9% lượt thử thanh toán đủ điều kiện hoàn thành đúng trong 30 ngày”.
- **Severity (SEV)** biểu diễn mức nghiêm trọng của **tác động sự cố cụ thể** tới người dùng và dữ liệu; phụ thuộc cả phạm vi, hậu quả, thời gian và các ngoại lệ.
- **Priority (P)** cho biết hành động nào cần làm trước trong tình hình đang diễn tiến; có thể rất cao khi phải ngăn lỗi lan rộng dù severity hiện tại mới ở mức trung bình.

SLO vượt ngưỡng hoặc burn rate của error budget tăng là tín hiệu mạnh để điều tra, nhưng **không tự động đồng nghĩa SEV1**. Ví dụ một tỷ lệ lỗi 1% có thể nghiêm trọng với một luồng thanh toán rất lớn, nhưng ít tác động trong một môi trường thử nghiệm không có người dùng thật. Ngược lại, một ghi đè dữ liệu không thể phục hồi có thể có severity cao ngay cả khi SLI yêu cầu HTTP vẫn đẹp.

## 2. Thiết kế phép đo chung trước khi đánh giá ba chiều

### 2.1. Xác định “sự kiện đủ điều kiện” và mẫu số

Chỉ số cần gắn với một đơn vị nhất quán, chẳng hạn **lượt thử thanh toán hợp lệ**, **phiên đăng nhập đủ điều kiện** hoặc **đơn hàng đã nhận xử lý**. Không trộn số request ở gateway, số lần retry và số người dùng thành cùng một tỷ lệ.

| Trường định nghĩa | Ví dụ cho checkout | Lý do cần ghi rõ |
|---|---|---|
| Đơn vị đo | Một checkout attempt có mã định danh nghiệp vụ duy nhất | Retry của cùng thao tác không làm tăng giả mẫu số |
| Điều kiện đủ | Người dùng đã xác thực, giỏ hàng hợp lệ, bước thanh toán được gửi | Loại yêu cầu không thuộc trách nhiệm dịch vụ |
| Thành công | Thanh toán được chấp nhận, trạng thái đơn nhất quán và hiển thị kết quả đúng | Không coi HTTP 200 là đủ nếu dữ liệu sai |
| Thời hạn hữu ích | Ví dụ 3 giây cho phản hồi tương tác | Đo chậm theo kỳ vọng của người dùng |
| Phân tổ | Vùng, web/mobile, tenant, phiên bản, loại thanh toán | Phát hiện nhóm nhỏ bị outage toàn phần |
| Cửa sổ | Ví dụ cửa sổ trượt 5 phút và 30 phút | Vừa phát hiện nhanh vừa tránh nhiễu |
| Nguồn dữ liệu | Client RUM, synthetic, tracing, server và sự kiện nghiệp vụ | Đối chiếu khi một nguồn đo bị thiếu |

**Không lấy tổng số request làm mẫu số** nếu một hành trình tạo 8 request, trong đó 7 thành công còn bước cuối thất bại. Người dùng vẫn thất bại một hành trình, không phải “7/8 thành công”.

### 2.2. Đối chiếu nhiều nguồn đo

| Nguồn | Mạnh ở đâu | Giới hạn thường gặp |
|---|---|---|
| **Real User Monitoring (RUM)** | Đo trải nghiệm thiết bị và đường mạng thực; thấy việc bỏ dở | Có thể bị chặn telemetry, thiếu người dùng rời trang ngay hoặc offline |
| **Synthetic monitoring** | Kiểm tra định kỳ hành trình end-to-end, phát hiện outage trước khi nhiều khách hàng vào | Chỉ chạy theo kịch bản và các điểm đo có sẵn |
| **Gateway/server metrics** | Số lượng lớn, tính ổn định và đối chiếu thay đổi kỹ thuật tốt | Không thấy toàn bộ thời gian client và kết quả nghiệp vụ |
| **Distributed tracing** | Khoanh vùng bước chậm/lỗi giữa các service | Sampling, mất span và tracing context có thể che dấu một nhóm |
| **Business events/đối soát** | Xác minh giao dịch, tiền, trạng thái và tính nhất quán | Có thể trễ, thiếu dữ liệu hoặc chỉ phát hiện lỗi sau một đợt batch |
| **Customer support/phản ánh** | Phát hiện tác động mà telemetry chưa mô tả | Không đại diện đầy đủ cho mẫu người dùng, cần xác minh |

Khi nguồn đo mâu thuẫn, không chọn nguồn “trông tốt” nhất. Ghi rõ **thời điểm, độ trễ thu thập, phạm vi phân tổ, tỷ lệ mất mẫu** và người đang kiểm chứng. Khi telemetry gián đoạn, đó là **độ bất định cần xử lý**, không phải bằng chứng “không có ảnh hưởng”.

## 3. Đánh giá ảnh hưởng đến tính sẵn sàng

### 3.1. Đo khả năng hoàn thành tác vụ

Với một tập thao tác đủ điều kiện trong cửa sổ đo:

```text
Availability SLI (%) =
  100 × số thao tác hoàn thành thành công
      / tổng số thao tác đủ điều kiện

Failure rate (%) =
  100 × số thao tác không hoàn thành do lỗi thuộc phạm vi hệ thống
      / tổng số thao tác đủ điều kiện
```

Trong thực tế, `availability SLI` và `1 - failure rate` **chỉ bổ sung cho nhau nếu các trạng thái được định nghĩa đầy đủ và không trùng lặp**. Một thao tác đang chờ, bị người dùng hủy, nhận phản hồi mơ hồ hoặc mất telemetry có thể cần nhóm trạng thái riêng. Không tự tính tất cả các nhóm đó thành thành công.

Ví dụ trong 10 phút có 20.000 lượt thử checkout đủ điều kiện, 19.400 lượt hoàn thành, 600 lượt thất bại do service:

- Availability SLI = `19.400 / 20.000 = 97%`.
- Failure rate = `600 / 20.000 = 3%`, nếu không có trạng thái chưa phân loại.
- Muốn biết **bao nhiêu người** ảnh hưởng, cần khử nhiều lượt thử cùng người; 600 lượt lỗi không mặc nhiên là 600 khách hàng.

Cần phân biệt thêm **không truy cập được toàn bộ hệ thống** với **mất một hành trình quan trọng**. Trang chủ vẫn vào được không đồng nghĩa checkout khả dụng; health check ở pod xanh không có nghĩa cơ sở dữ liệu thực hiện được giao dịch.

### 3.2. Những bẫy đo availability

**Mã HTTP không khớp trải nghiệm.** HTTP 200 chứa thông báo “thanh toán thất bại” là thất bại nghiệp vụ. HTTP 429 do rate limit có thể là chủ đích bảo vệ hệ thống nhưng vẫn làm người dùng không hoàn thành tác vụ; phải đánh giá hậu quả chứ không chỉ loại khỏi biểu đồ lỗi máy chủ.

**Retry che lỗi ban đầu.** Nếu client gửi 5 lần và thành công ở lần cuối, request-level success rate thấp hơn user-journey success rate; tuy vậy retry gây chậm trễ và chi phí tài nguyên. Nên giữ cả hai phép đo.

**Cửa sổ tổng thể che outage theo vùng.** Toàn hệ thống có 99% thành công nhưng một vùng chiếm 1% traffic đang thất bại 100%; phân tổ theo vùng và nhóm khách hàng là bắt buộc.

**Hàng đợi làm trễ tác động.** API nhận thông điệp và trả `202 Accepted`, nhưng consumer chết khiến tác vụ không bao giờ hoàn thành. Với công việc bất đồng bộ, availability của hành trình cần xét việc **hoàn tất trong thời hạn**, không chỉ việc nhận vào queue.

**Một số đường thay thế không khả thi.** “Dùng web thay mobile” không hẳn là workaround nếu nhóm khách hàng mục tiêu không có quyền/thiết bị thích hợp hoặc thao tác web tạo dữ liệu không an toàn.

### 3.3. Cách mô tả ảnh hưởng cho Incident Command

Thay vì “service A xuống 3 node”, hãy viết:

> “Từ 09:02 đến 09:12 ICT, 18% lượt đăng nhập đủ điều kiện thất bại trên Android phiên bản X; ảnh hưởng ước tính 1.200 người dùng duy nhất. Web không bị ảnh hưởng theo mẫu đã đo. Chưa xác minh Android phiên bản cũ hơn.”

Câu này nối **tín hiệu kỹ thuật với đối tượng, hành trình, phạm vi, thời gian và mức tin cậy**. IC có thể dùng để đánh giá severity sơ bộ, quyết định người phụ trách và nội dung cập nhật tiếp theo.

## 4. Đánh giá ảnh hưởng đến độ trễ

### 4.1. Đo thời gian người dùng phải chờ, không chỉ thời gian một service xử lý

Độ trễ end-to-end có thể bao gồm DNS/kết nối, thời gian ở client, network, gateway, service, truy vấn dữ liệu, xử lý queue và chờ phản hồi giao diện. Tùy hành trình, thời điểm “kết thúc” cần là khi **người dùng nhìn thấy kết quả có ích**, không phải khi service đã gửi bytes đầu tiên.

| Chỉ số | Nói lên điều gì | Dễ bị hiểu sai khi nào |
|---|---|---|
| **p50 latency** | Trung vị, trải nghiệm điển hình của phần lớn thao tác đã đo | Không thấy nhóm bị chậm cực nặng |
| **p95/p99 latency** | Ngưỡng mà lần lượt khoảng 95%/99% quan sát có thời gian không vượt quá | Không phải thời gian chờ của mọi người; thiếu mẫu có thể làm sai lệch |
| **Tỷ lệ thao tác dưới ngưỡng** | Tỷ lệ hoàn thành trước hạn hữu ích, ví dụ ≤ 3 giây | Phải định nghĩa mẫu số và thao tác thất bại riêng |
| **Timeout/abandonment rate** | Tỷ lệ hết hạn hoặc người dùng rời trước khi hoàn tất | Có yếu tố hành vi và bên ngoài; cần so với baseline |
| **Thời gian chờ queue/backlog age** | Tiến độ tác vụ bất đồng bộ, nguy cơ công việc bị chậm kéo dài | API accept nhanh vẫn có thể dẫn đến xử lý cuối rất chậm |

Đối với tác vụ tương tác, một latency SLI dễ giải thích là:

```text
Latency-good fraction (%) =
  100 × số thao tác hoàn tất trong thời hạn D
      / số thao tác đã hoàn tất có thời gian đo hợp lệ

Ví dụ D = 3 giây, với cửa sổ 10 phút.
```

Phép đo trên **chỉ xét thao tác hoàn tất có thời gian đo**. Cần hiển thị availability và tỷ lệ thao tác thất bại **cạnh** nó, vì nếu loại toàn bộ timeout khỏi mẫu số, latency có thể “cải thiện” giả tạo trong lúc outage. Một lựa chọn bổ sung là **good-journey fraction**: số thao tác vừa đúng vừa hoàn thành trước hạn, chia cho **tất cả** thao tác đủ điều kiện; khi đó sự kiện không hoàn thành được tính là không tốt. Không trộn hai định nghĩa mà không đổi nhãn.

### 4.2. Vì sao p95, p99 không thể đứng một mình?

Ví dụ cùng một ngày:

- Hệ thống A có p50 = 300 ms, p99 = 12 s: đa số thao tác nhanh, 1% chậm cực đoan.
- Hệ thống B có p50 = 4 s, p99 = 6 s: đa số thao tác đã chậm đáng kể.
- Nếu 2% request timeout và không có duration recorded, dashboard p99 chỉ của các request trả về thành công còn có thể đẹp.

Sự nghiêm trọng phụ thuộc vào **nhóm người dùng bị chậm, hành trình, thời hạn hữu ích và hậu quả**. Ví dụ 2 giây tăng thêm ở trang gợi ý có thể gây ít thiệt hại hơn 2 giây ở một quy trình xác thực có hạn giao dịch rất ngắn.

Khi phân tổ latency, không lấy **trung bình các p99 của từng pod** để suy ra p99 toàn hệ thống. Percentile không cộng gộp bằng phép trung bình đơn giản; cần gộp quan sát/histogram tương thích hoặc dùng công cụ hỗ trợ tính percentile đúng. Cũng cần kiểm tra:

- **Coordinated omission:** hệ thống đo chỉ gửi yêu cầu mới khi yêu cầu cũ hoàn tất, nên bỏ sót thời gian bị kẹt trong lúc quá tải.
- **Sampling bias:** chỉ lưu trace thành công hoặc chỉ lấy mẫu request ngắn, khiến tail latency thấp giả tạo.
- **Time window:** trung bình 24 giờ che đợt p99 30 giây trong 8 phút; xem cả cửa sổ sự cố và baseline tương ứng.
- **Client-vs-server:** p95 server 200 ms nhưng p95 người dùng 8 giây có thể do mạng, trình duyệt, nhiều call nối tiếp, retry hoặc trạng thái UI.

### 4.3. Ví dụ tính tác động độ trễ

Từ 20.000 lượt checkout đủ điều kiện, 19.400 hoàn thành. Trong các lượt hoàn thành, 400 mất hơn 3 giây, 19.000 hoàn thành trong tối đa 3 giây.

- Availability SLI = `19.400 / 20.000 = 97%`.
- Latency-good fraction **trên thao tác hoàn thành** = `19.000 / 19.400 ≈ 97,94%`.
- Good-journey fraction **trên toàn bộ lượt đủ điều kiện**, chỉ xét hoàn thành trong hạn = `19.000 / 20.000 = 95%`, **chưa kiểm tra correctness**.

Ba con số trả lời ba câu hỏi khác nhau. Nếu chỉ báo “97,94% đủ nhanh” mà bỏ qua 600 checkout thất bại, nhóm ứng phó có thể đánh giá thấp ảnh hưởng người dùng.

Với hệ thống bất đồng bộ, thay “≤ 3 giây” bằng hạn có ý nghĩa nghiệp vụ: ví dụ xử lý hoàn tất báo cáo trước giờ đối tác đóng sổ. Tác vụ nhận vào queue trước hạn nhưng xử lý sau hạn vẫn là thất bại về tính kịp thời đối với người dùng.

## 5. Đánh giá ảnh hưởng đến tính đúng đắn

### 5.1. Correctness là điều kiện của kết quả nghiệp vụ

Correctness trả lời: kết quả có **đúng nội dung, đúng đối tượng, đúng số lượng, đúng trạng thái và đúng thời điểm nghiệp vụ** hay không? Các dạng sai thường gặp:

- **Sai giá trị:** tổng tiền, thuế, giá, tồn kho, điểm thưởng hoặc dữ liệu báo cáo bị tính sai.
- **Sai quan hệ:** thanh toán thành công nhưng đơn hàng không được xác nhận; dữ liệu giữa service không nhất quán ngoài khoảng cho phép.
- **Sai tính duy nhất/idempotency:** retry gây thu tiền hai lần, tạo nhiều đơn hoặc kích hoạt cùng một job nhiều lần.
- **Sai quyền/đối tượng:** dữ liệu tenant A xuất hiện trong kết quả của tenant B.
- **Sai thời điểm:** dữ liệu quá cũ so với mức chấp nhận, báo cáo đã hết hạn nhưng vẫn được hiển thị như dữ liệu hiện hành.
- **Sai do tính toàn vẹn:** bản ghi bị mất, ghi đè hoặc không thể khôi phục với độ tin cậy cần thiết.

Correctness cần được đánh giá bằng **bất biến nghiệp vụ (invariants)**, đối soát nguồn dữ liệu, kiểm thử end-to-end, đối chiếu event và phản ánh khách hàng; không thể suy ra đầy đủ từ status HTTP, CPU hay latency.

### 5.2. Xây chỉ số correctness và biết rõ giới hạn đo

Ví dụ với giao dịch thanh toán:

```text
Verified-correct rate (%) =
  100 × số giao dịch được kiểm tra và đáp ứng bất biến nghiệp vụ
      / số giao dịch đã kiểm tra có kết quả xác minh

Incorrect-observed count =
  số giao dịch xác minh có sai lệch
```

Các chỉ số này chỉ có giá trị nếu ghi rõ **mức bao phủ**: kiểm tra bao nhiêu giao dịch trong toàn bộ giao dịch đã xử lý, chọn mẫu ra sao, có thiên lệch theo vùng/kênh/loại giao dịch hay không, kiểm tra kết quả ở thời điểm nào. Một mẫu kiểm tra 1% không đủ để tuyên bố 99% còn lại chắc chắn đúng.

Các bất biến minh họa:

| Hành trình | Bất biến cần xác minh | Phương pháp kiểm tra |
|---|---|---|
| Thanh toán | Ghi nhận tiền và trạng thái đơn phù hợp; retry không tạo thu trùng trái quy định | Đối soát theo mã nghiệp vụ và idempotency key |
| Đặt hàng/tồn kho | Số lượng giữ chỗ, xuất kho và đơn hợp lệ nhất quán | So sánh event, kho và trạng thái đơn |
| Chuyển dữ liệu | Bản ghi mục tiêu đủ, đúng và không phá dữ liệu không thuộc phạm vi | Count theo khóa + checksum/kiểm tra mẫu có chọn lọc |
| API tra cứu | Kết quả thuộc đúng tenant và tuân thủ quyền truy cập | Kiểm thử phân quyền và kiểm tra log truy cập |
| Báo cáo | Tổng hợp khớp dữ liệu nguồn trong sai số đã định nghĩa | Reconciliation và đối chiếu mẫu có thể truy nguyên |
| Xử lý bất đồng bộ | Mỗi công việc hoàn tất đúng một lần về **hiệu ứng nghiệp vụ**, hoặc có xử lý idempotent | Audit event + trạng thái cuối + kiểm tra trùng |

Không nhầm “message được giao ít nhất một lần” với “hiệu ứng nghiệp vụ được tạo đúng một lần”. Trong hệ thống phân tán, cơ chế delivery có thể lặp; bất biến cần kiểm chứng tác dụng cuối sau retry, idempotency và reconciliation.

### 5.3. Ví dụ: có lỗi correctness dù độ trễ và availability tốt

Một dịch vụ phát hành hóa đơn trong 10 phút:

- 99,98% yêu cầu HTTP trả phản hồi thành công.
- p95 phản hồi dưới 300 ms.
- Đối soát phát hiện 70 hóa đơn ghi sai thuế, trong đó một số đã phát hành ra bên ngoài.

**Không kết luận dịch vụ ổn định từ hai metric đầu.** Cần hỏi: số hóa đơn sai so với tổng hóa đơn đủ điều kiện, loại sai, có thể sửa hợp lệ không, đã gửi cho ai, phát sinh nghĩa vụ thông báo/đối soát nào, lỗi còn tiếp diễn hay không. Tùy mức thiệt hại và chính sách, incident có thể được phân loại rất nghiêm trọng dù availability và latency nhìn tốt.

**Correctness có thể tác động sau thời điểm lỗi được sửa.** Dừng ghi sai chỉ là mitigation; phải xác minh và khắc phục dữ liệu đã sai, xác nhận hệ thống phụ thuộc đã đồng bộ và có lịch theo dõi cho các bản ghi chưa xử lý.

### 5.4. Một truy vấn kiểm chứng minh họa

Ví dụ giả định mỗi đơn trong một hệ thống **chỉ được có một capture thành công** và bảng `payment_captures` chứa `order_id`, `capture_id`, `status`, `created_at`. Có thể kiểm tra trường hợp nghi ngờ thu trùng:

```sql
SELECT
    order_id,
    COUNT(DISTINCT capture_id) AS successful_captures
FROM payment_captures
WHERE status = 'succeeded'
  AND created_at >= :incident_start
  AND created_at < :incident_end
GROUP BY order_id
HAVING COUNT(DISTINCT capture_id) > 1;
```

Đây là truy vấn **minh họa để điều tra**, không dùng trực tiếp khi hệ thống cho phép nhiều capture/đơn, có partial capture hợp lệ hoặc sơ đồ dữ liệu khác. Cần xác minh kết quả với sổ giao dịch của bên thanh toán trước khi khẳng định đã thu trùng tiền hay thực hiện hoàn tiền. Truy vấn chỉ tìm **dấu hiệu bất thường**, không tự động chứng minh ảnh hưởng tài chính.

## 6. Kết hợp ba chiều để đánh giá severity

### 6.1. Đọc ba chiều cùng lúc, nhưng không lấy trung bình

| Tình trạng minh họa | Availability | Latency | Correctness | Cách hiểu tác động |
|---|---|---|---|---|
| Gateway mất kết nối | Kém | Có thể không đo được cho request thất bại | Chưa rõ | Người dùng bị chặn thao tác; cần đo thời lượng và phạm vi |
| Cơ sở dữ liệu quá tải | Có thể vẫn khá cao | Tăng mạnh, timeout | Có thể đúng nếu hoàn tất | Tác vụ đủ chậm có thể không còn hữu ích dù HTTP 200 |
| Lỗi tính phí/thuế | Gần như bình thường | Bình thường | Sai | Nguy cơ tổn hại tài chính, không thể che bằng metric request |
| Queue nghẽn | API nhận thông điệp bình thường | End-to-end hoàn tất chậm hoặc không hoàn tất | Có thể stale | Cần nhìn mục tiêu cuối chứ không chỉ API `202` |
| Sai quyền truy cập | Bình thường | Bình thường | Sai nghiêm trọng | Có khả năng lộ dữ liệu; kích hoạt quy trình bảo mật |
| Rollback đã khôi phục API | Đang cải thiện | Đang cải thiện | Có thể còn bản ghi sai | Chưa kết luận resolved khi chưa kiểm tra tính nhất quán |

**Không gán trọng số tùy ý như 40% availability + 30% latency + 30% correctness để sinh SEV**. Một điểm trung bình đẹp có thể che mất một lỗi dữ liệu không thể đảo ngược. Phân cấp theo từng chiều tác động, rồi chọn severity phản ánh hậu quả nghiêm trọng nhất **đang có căn cứ**, cùng phạm vi và thời lượng thực tế.

### 6.2. Ma trận đánh giá hậu quả tham khảo

| Chiều | Tác động giới hạn | Tác động đáng kể | Tác động đặc biệt nghiêm trọng |
|---|---|---|---|
| **Availability** | Một tính năng phụ lỗi ở nhóm nhỏ; có workaround an toàn | Hành trình cốt lõi không dùng được ở một vùng/nhóm đáng kể | Hành trình thiết yếu ngừng diện rộng hoặc cả nhóm trọng yếu mất truy cập |
| **Latency** | Chậm nhẹ nhưng người dùng còn hoàn thành tác vụ | Nhiều phiên vượt thời hạn hữu ích, bỏ dở hoặc không kịp hạn nghiệp vụ | Độ trễ làm tê liệt hành trình thiết yếu trên diện rộng, gây thiệt hại nghiêm trọng |
| **Correctness** | Sai lệch nhỏ đã khoanh vùng, sửa được, chưa tạo hậu quả đáng kể | Nhiều kết quả nghiệp vụ sai hoặc khó sửa, ảnh hưởng dữ liệu/giao dịch | Nguy cơ mất dữ liệu không thể phục hồi, lộ thông tin nhạy cảm, hậu quả tài chính/an toàn lớn |

Bảng mô tả **tác động**, chưa phải ánh xạ cứng sang SEV. Khi triển khai, tổ chức cần thêm ngưỡng theo **hành trình, loại người dùng/tenant, số liệu lịch sử, nghĩa vụ và mức độ đảo ngược**. Nếu mức nguy hại chưa rõ, ghi nhãn tạm thời và đặt lịch xác minh; không mặc định mức thấp.

### 6.3. Ví dụ quyết định theo bằng chứng

Một dịch vụ checkout có 20.000 lượt đủ điều kiện trong 10 phút. Số liệu tạm thời:

- 19.400 hoàn tất → availability 97%.
- Trong 19.400 lượt hoàn tất, 400 mất hơn 3 giây → tỷ lệ hoàn thành trong 3 giây là 97,94% **trên lượt hoàn thành**.
- Trong 1.000 giao dịch đã đối soát, 8 giao dịch sai trạng thái đơn → 992/1.000 = 99,2% **đúng trong tập đã kiểm tra**; chưa biết mức đại diện của mẫu.
- Một vùng duy nhất có 35% giao dịch lỗi; chưa biết có sai tiền hay không.

Không thể kết luận “tổng chất lượng 98% nên SEV3”. IC cần:
1. Xác định **tác động tới checkout trong vùng bị lỗi** và liệu đó là outage một hành trình trọng yếu.
2. Giao người kiểm tra **8 giao dịch sai** có nghĩa gì: hiển thị sai, ghi sai trạng thái, hay thực sự thu tiền/đơn sai; còn phát sinh không.
3. Phân loại severity **tạm thời** theo tiêu chí tác động cao nhất của chính sách; đồng thời ưu tiên hành động giảm thiểu, không chờ kết quả mọi phép đo.
4. Ghi mỗi con số kèm **mẫu số, khoảng thời gian, nguồn đo và độ tin cậy**; hẹn mốc đánh giá lại khi biết bản chất sai dữ liệu.

Một lỗi correctness xác nhận có mức thiệt hại lớn có thể quyết định severity cao hơn mức suy ra từ availability. Đây là **quy tắc lựa chọn theo hậu quả**, không phải cộng các phần trăm hay cộng nhãn severity.

## 7. Những tình huống dễ bỏ sót tác động

### Tình huống A — Trả 200, nhưng người dùng không hoàn thành checkout

Trong 15 phút, tỷ lệ HTTP 5xx vẫn 0,1%; p95 trang checkout tăng từ 700 ms lên 11 giây, tỷ lệ bỏ dở tăng từ 3% lên 24% trên các phiên đủ điều kiện.

- **Availability kỹ thuật:** chưa có dấu hiệu outage rộng chỉ từ HTTP status.
- **Latency/trải nghiệm:** có dấu hiệu suy giảm nghiêm trọng, có thể khiến hành trình không hoàn thành hữu ích.
- **Correctness:** chưa thấy bằng chứng sai kết quả, nhưng phải kiểm tra đơn bị ghi trùng khi người dùng retry.
- **Hành động:** so sánh RUM theo vùng/kênh, trace phần chậm, giảm tải hoặc rollback an toàn; đánh giá severity theo số phiên thực sự bị ảnh hưởng.
- **Tiêu chí khôi phục:** latency end-to-end, tỷ lệ checkout hoàn tất và abandonment trở lại mức kỳ vọng; kiểm chứng giao dịch không bị trùng.

### Tình huống B — Outage hẹp theo tenant nhưng nghiêm trọng đối với nhóm đó

Toàn hệ thống có availability 99,3%, nhưng một tenant phải nộp báo cáo trong 20 phút tới đang có 100% giao dịch xuất báo cáo thất bại.

- **Availability:** lỗi tập trung, không được che bằng tỷ lệ tổng.
- **Latency:** nếu có retry kéo dài, cần đo khả năng hoàn thành trước hạn.
- **Correctness:** phải bảo đảm không tạo hai báo cáo hoặc dữ liệu thiếu do retry.
- **Hành động:** phân tổ tenant, xác minh nghĩa vụ thời hạn, thử workaround an toàn, ghi severity theo tiêu chí hậu quả vùng/khách hàng và priority hành động theo hạn chót.

### Tình huống C — Ghi trùng dù request thành công nhanh

Sau thay đổi cơ chế retry, hệ thống phát hiện 25 đơn có hai bản ghi thanh toán thành công. p99 API là 450 ms, gần như không có lỗi HTTP.

- **Correctness:** nghi ngờ ghi trùng có thể gây thiệt hại tài chính và yêu cầu đối soát.
- **Availability/latency:** có thể bình thường nhưng không đại diện mức hại.
- **Hành động:** chặn đường ghi gây trùng, bảo toàn log/bằng chứng, đối soát với nguồn thanh toán, phối hợp nghiệp vụ; đánh giá severity theo số tiền, khách hàng, khả năng đảo ngược và nghĩa vụ thông báo.
- **Tiêu chí khôi phục:** không phát sinh ghi trùng mới; mọi giao dịch bị ảnh hưởng đã được xác minh và xử lý theo quy trình đúng.

### Tình huống D — API nhận hàng đợi khỏe, công việc không hoàn tất

Gateway trả `202 Accepted` trong 120 ms, nhưng consumer dừng xử lý và 70.000 sự kiện còn chờ; tuổi backlog cao nhất vượt 50 phút so với mục tiêu xử lý 5 phút.

- **Availability ở ranh giới API nhận:** có vẻ bình thường.
- **Latency end-to-end:** bị vi phạm; với các báo cáo có thời hạn, cũng là thất bại chức năng.
- **Correctness:** chưa biết sự kiện xử lý lại có idempotent và kết quả có đúng thứ tự không.
- **Hành động:** đo backlog age, throughput và khả năng replay; kiểm tra trùng/mất sự kiện trước khi tăng worker hoặc replay.
- **Tiêu chí khôi phục:** backlog được xử lý đến ngưỡng chấp nhận, sự kiện không bị mất/trùng và kết quả nghiệp vụ đúng.

### Tình huống E — Rollback xong nhưng kết quả sai còn tồn tại

Tính năng định giá sai trong 12 phút; rollback chấm dứt tính giá sai, nhưng 430 đơn trong khoảng đó cần đối soát.

- **Availability:** trở lại mức nền.
- **Latency:** bình thường sau rollback.
- **Correctness:** hậu quả tồn lưu; chưa có chứng cứ tất cả 430 đơn đều đã đúng hoặc được sửa.
- **Hành động:** lập danh sách giao dịch bị ảnh hưởng, bảo toàn thay đổi, kiểm tra tính đầy đủ, xây phương án sửa có phê duyệt, cập nhật khách hàng theo chính sách.
- **Tiêu chí khôi phục:** vừa dừng nguồn gây sai **vừa** hoàn tất yêu cầu kiểm chứng và xử lý tác động tồn dư; nếu chính sách cho phép đóng incident trước khi mọi remediation hoàn tất, phải ghi rõ các đầu việc và rủi ro còn mở.

### Tình huống F — Mất dữ liệu đo khiến dashboard trở nên “tốt”

Exporter metric của một vùng bị ngắt; dashboard toàn hệ thống bất ngờ tăng availability từ 98% lên 99,9%, trong khi hỗ trợ khách hàng vẫn nhận phản ánh truy cập lỗi tại vùng đó.

- **Availability:** số liệu đẹp có thể do mất quan sát từ vùng lỗi.
- **Latency/correctness:** chưa đủ dữ liệu, không được ghi là bình thường.
- **Hành động:** kiểm tra freshness, số mẫu, volume theo vùng, synthetic test và sự kiện nghiệp vụ; ghi mức tin cậy thấp.
- **Quyết định:** severity tạm thời dựa trên bằng chứng tác động sẵn có; yêu cầu người khôi phục telemetry nhưng không trì hoãn mitigation.

## 8. Quy trình triage và Incident Command

### 8.1. Chu trình đánh giá theo ba chiều

```mermaid
flowchart TD
    A["Phát hiện tín hiệu hoặc phản ánh"] --> B["Xác định hành trình và tập người dùng đủ điều kiện"]
    B --> C["Đo availability, latency, correctness và độ tin cậy"]
    C --> D{"Có dấu hiệu mất dữ liệu, lộ dữ liệu hoặc an toàn?"}
    D -->|"Có/nghi ngờ"| E["Escalate theo quy trình chuyên biệt; ghi severity tạm thời"]
    D -->|"Chưa thấy"| F["Đánh giá phạm vi, hậu quả, thời lượng và workaround"]
    F --> G["Chọn SEV có căn cứ; xác định priority của hành động giảm thiểu"]
    E --> G
    G --> H["IC phân công kỹ thuật, nghiệp vụ và truyền thông"]
    H --> I["Mitigate, đo lại cả ba chiều"]
    I --> J{"Đáp ứng tiêu chí phục hồi và kiểm tra hậu quả tồn dư?"}
    J -->|"Chưa"| C
    J -->|"Có"| K["Xác nhận khôi phục, lưu severity đỉnh, chuyển hậu kiểm"]
```

**Bước 1 — Khai báo phạm vi:** chỉ rõ hành trình, đơn vị đo, vùng/kênh/tenant, thời điểm bắt đầu, bằng chứng đầu tiên. Tránh câu “hệ thống chậm” thiếu đối tượng.

**Bước 2 — Đánh giá ba chiều:** mỗi chiều ghi `healthy/degraded/unknown` với con số, nguồn và mức chắc chắn. Chẳng hạn “availability 92% ở web checkout, latency p95 9 s trên request thành công, correctness chưa kiểm tra”.

**Bước 3 — Xác định hậu quả và phân cấp:** hỏi “người dùng không làm được gì, phải chờ quá bao lâu, kết quả có hại gì, có đảo ngược được không?”. Đặt **severity tạm thời** theo chính sách; đồng thời chọn **priority hành động** dựa trên nguy cơ nếu chậm, không tự đồng nhất hai nhãn.

**Bước 4 — Tổ chức Incident Command:** IC xác nhận mức khai báo, phân công người phục hồi dịch vụ, người đánh giá hậu quả dữ liệu, người theo dõi số liệu, người ghi timeline và người truyền thông. Nếu correctness liên quan tiền hoặc dữ liệu nhạy cảm, mời chủ nghiệp vụ/bảo mật tương ứng.

**Bước 5 — Giảm thiểu có kiểm chứng:** cân nhắc rollback, cô lập lưu lượng, vô hiệu hóa đường ghi, giảm tải hoặc chuyển vùng phù hợp runbook. Sau mỗi thao tác, đo lại cả ba chiều; việc một pod trở lại trạng thái ready không chứng minh kết quả nghiệp vụ đúng.

**Bước 6 — Xác nhận khôi phục và cập nhật:** dùng điều kiện đã thống nhất, kiểm tra backlog/tác động tồn dư, ghi thời điểm phục hồi và severity đỉnh. Chuyển những vấn đề sửa lâu dài sang remediation có owner, hạn và tiêu chí nghiệm thu.

### 8.2. Phân biệt severity hiện tại, severity đỉnh và priority

Một sự cố có thể **SEV1 ở thời điểm đỉnh**, rồi sau rollback availability/latency phục hồi. Trong hồ sơ hậu kiểm vẫn cần lưu tác động đỉnh. Công việc hậu sự cố có thể được xếp ưu tiên khác nếu không còn rủi ro cấp bách, nhưng sự cố cũ không vì thế bị xóa lịch sử.

Nếu correctness còn nguy cơ gây mất dữ liệu, **priority ngăn tổn hại** có thể tiếp tục rất cao ngay cả khi availability đã phục hồi. Quy tắc giữ nguyên hoặc hạ severity của incident đang mở phụ thuộc chính sách; phải ghi minh bạch trạng thái tác động hiện tại và rủi ro tồn dư.

## 9. Mẫu ghi nhận và cập nhật cho người liên quan

### 9.1. Bản ghi nội bộ có cấu trúc

Ví dụ dưới đây là **mẫu tài liệu**, không phải schema bắt buộc của một hệ thống quản lý incident:

```yaml
incident_id: INC-EXAMPLE-003
service: checkout
state: mitigating
severity_current: SEV2
severity_peak: SEV2
severity_confidence: medium
user_journey: "Hoàn tất thanh toán"
affected_scope:
  region: "APAC-2"
  eligible_attempts: 20000
  observed_window: "10 phút"
availability:
  succeeded: 19400
  eligible: 20000
  sli_percent: 97.0
latency:
  threshold_seconds: 3
  fast_completed: 19000
  completed_with_duration: 19400
  fast_completed_percent: 97.94
correctness:
  checked: 1000
  verified_correct: 992
  coverage_note: "Mẫu đối soát chưa chắc đại diện toàn bộ giao dịch"
impact_summary: "Checkout thất bại/chậm; đang xác minh sai trạng thái đơn"
priority_next_action: "Ngăn sai lệch mới và khôi phục checkout"
next_review: "Sau khi đối soát và xác nhận hiệu quả mitigation"
```

Khi ghi các tỷ lệ vào log/timeline, phải giữ **tử số, mẫu số, cửa sổ, phân tổ và định nghĩa**, vì chỉ lưu “97%” khó kiểm tra về sau. Giá trị `97.94` chỉ đại diện thao tác hoàn tất có duration; không đại diện 100% lượt thử.

### 9.2. Ví dụ cập nhật cho Incident Command

> **09:18 ICT — Checkout vùng APAC-2 đang giảm thiểu**
>
> - **Tác động được xác nhận:** 600/20.000 lượt checkout đủ điều kiện không hoàn tất trong 10 phút; 400/19.400 lượt hoàn tất mất hơn 3 giây.
> - **Rủi ro correctness:** 8/1.000 giao dịch mẫu đối soát sai trạng thái đơn; đang xác minh mức đại diện, nguyên nhân và ảnh hưởng tài chính.
> - **Severity tạm thời:** SEV2 theo tiêu chí checkout nội bộ giả định; IC sẽ đánh giá lại khi có kết quả đối soát.
> - **Hành động:** Đội on-call rollback có kiểm soát; chủ thanh toán xác nhận giao dịch; đầu mối truyền thông chuẩn bị cập nhật.
> - **Chưa rõ:** Số người dùng duy nhất, phạm vi của sai lệch và backlog ở kênh mobile.
> - **Mốc tiếp theo:** Sau xác minh rollback và kết quả đối soát ban đầu.

Khi truyền thông ra bên ngoài, dùng ngôn ngữ hành trình người dùng: “một số khách hàng thanh toán chậm hoặc chưa hoàn tất”, cùng phạm vi đã xác minh, biện pháp đang thực hiện và lần cập nhật tiếp theo. Không tuyên bố “đã hoàn toàn khôi phục” khi kết quả correctness hoặc giao dịch tồn đọng còn chưa xác nhận.

## 10. Tiêu chí xác nhận khôi phục theo từng chiều

Một checklist kết thúc incident cần tránh coi “không còn 5xx” là đủ:

| Chiều | Điều kiện có thể kiểm chứng | Bằng chứng cần lưu |
|---|---|---|
| **Availability** | Hành trình quan trọng hoạt động trở lại trong các nhóm đã ảnh hưởng; tỷ lệ thất bại về mức mục tiêu hoặc baseline được phê duyệt | SLI theo vùng/tenant, synthetic end-to-end và xác nhận nghiệp vụ |
| **Latency** | Thời gian hoàn tất ở client và end-to-end trở lại ngưỡng; không còn timeout/queue age vượt mức chấp nhận | RUM, p95/p99, good fraction, backlog age và thời gian quan sát |
| **Correctness** | Không phát sinh sai lệch mới; dữ liệu/giao dịch trong cửa sổ bị ảnh hưởng được xác minh hoặc có kế hoạch remediation được phê duyệt | Kết quả đối soát, kiểm tra bất biến, danh sách phần tồn dư có owner |
| **Tính ổn định** | Không tái phát trong khoảng theo dõi do runbook quy định; không gây tải bất thường cho đường dự phòng | Dashboard, lịch sử rollout, tín hiệu capacity và error budget |
| **Truyền thông** | Người liên quan nhận được thông tin tác động, mức chắc chắn và trạng thái cuối cùng | Timeline cập nhật, chủ quyết định và thông báo đóng incident |

Mục tiêu là xác nhận **người dùng và dữ liệu** đã trở về trạng thái chấp nhận được, không chỉ health check “xanh”. Nếu tổ chức cho phép đóng incident khi còn remediation dài hạn, phải tách rõ **đã khôi phục dịch vụ** và **các hậu quả cần xử lý tiếp**, có owner và lịch theo dõi.

## 11. Hậu kiểm không đổ lỗi và diễn tập

Sau khi incident ổn định, postmortem nên hỏi điều gì khiến nhóm không nhìn thấy tác động sớm hơn:

- Chỉ đo request status mà chưa đo **thành công của hành trình**?
- Đã loại timeout khỏi mẫu latency và vô tình khiến p99 trông đẹp?
- Thiếu phân tổ vùng/tenant nên outage tập trung bị pha loãng?
- Thiếu kiểm tra correctness nên hóa đơn/đơn hàng sai chỉ phát hiện sau phản ánh?
- Bản ghi incident có đủ mẫu số, nguồn, timestamp, độ tin cậy và lý do thay đổi severity?
- Runbook có tiêu chí riêng để xác nhận **dữ liệu và backlog** được xử lý an toàn sau rollback?

Biến kết luận thành công việc cụ thể: bổ sung SLI nghiệp vụ, gắn correlation ID, hoàn thiện idempotency, làm đối soát tự động, kiểm tra telemetry freshness, viết tiêu chí escalation và diễn tập tình huống “HTTP 200 nhưng kết quả sai”. Phân công owner, hạn và điều kiện nghiệm thu.

Để diễn tập, cho nhóm ba dashboard giả định: (1) 5xx tăng đột biến, (2) 5xx bình thường nhưng tail latency và tỷ lệ bỏ dở tăng, (3) mọi latency bình thường nhưng đối soát phát hiện ghi trùng. Yêu cầu mỗi người đánh giá tác động theo **cả ba chiều**, ghi phần chưa chắc chắn, đề xuất severity và hành động khẩn, rồi giải thích bằng dữ liệu. Sự khác biệt giữa các đánh giá chỉ ra chỗ cần làm rõ trong chính sách và runbook.

## 12. Checklist khi triage một sự cố mới

- [ ] Đã xác định **hành trình người dùng** và điều kiện hoàn thành thành công, đúng đắn, kịp thời.
- [ ] Có **tử số/mẫu số đúng**, cửa sổ thời gian, baseline, nguồn đo và độ tin cậy.
- [ ] Đã phân tổ theo **vùng, kênh, tenant hoặc nhóm trọng yếu** để không che tác động tập trung.
- [ ] Có bằng chứng về **availability của hành trình**, không chỉ số pod khỏe hoặc HTTP status.
- [ ] Có bằng chứng về **latency end-to-end, tail latency, timeout và backlog**, không chỉ p50 server.
- [ ] Đã kiểm tra **correctness/invariants, đối soát, dữ liệu sai/mất/trùng và mức bao phủ kiểm tra**.
- [ ] Đã đánh giá **phạm vi, thời lượng, tính đảo ngược và hậu quả đặc biệt** để đề xuất severity có căn cứ.
- [ ] IC đã phân công **người giảm thiểu, người xác nhận kết quả, người truyền thông** và mốc xem lại.
- [ ] Tiêu chí phục hồi bao gồm **cả ba chiều và hậu quả tồn dư**, có bằng chứng và owner.

**Ghi nhớ:** Availability trả lời *có làm được không*; latency trả lời *có kịp không*; correctness trả lời *có đúng và an toàn không*. Một chiều xanh không thể phủ nhận một chiều khác đang gây hại. Đánh giá tác động theo hành trình và phạm vi người dùng, giữ nguyên bằng chứng và độ bất định, rồi dùng kết quả đó để phân cấp sự cố, điều phối Incident Command và xác nhận khôi phục có trách nhiệm.
