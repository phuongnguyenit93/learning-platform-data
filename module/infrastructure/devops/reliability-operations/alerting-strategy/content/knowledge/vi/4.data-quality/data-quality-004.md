# Ảnh hưởng của chu kỳ lấy mẫu và chu kỳ đánh giá

Một cảnh báo chỉ phản ánh đúng tình trạng dịch vụ khi dữ liệu được thu thập đủ thường xuyên và điều kiện cảnh báo được đánh giá đúng nhịp. Nếu lấy mẫu quá thưa, một đợt lỗi ngắn có thể xảy ra rồi biến mất giữa hai lần thu thập. Nếu đánh giá rule quá chậm, dữ liệu đã có trong hệ thống nhưng cảnh báo vẫn được phát hiện muộn. Nếu đánh giá quá nhanh so với tốc độ dữ liệu mới, hệ thống chỉ lặp lại việc đọc cùng một mẫu cũ và tiêu tốn tài nguyên mà không tăng thêm thông tin.

Trong `DEVOPS_ALERTING_STRATEGY`, chu kỳ lấy mẫu và chu kỳ đánh giá là hai quyết định ảnh hưởng trực tiếp tới chất lượng tín hiệu, thời gian phát hiện, độ ổn định của cảnh báo và chi phí quan sát. Chúng cần được thiết kế dựa trên tốc độ thay đổi của tín hiệu, mức độ ảnh hưởng tới người dùng, SLO và hành động mà đội trực cần thực hiện.

## Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt chu kỳ lấy mẫu/thu thập, chu kỳ đánh giá rule, cửa sổ truy vấn và thời gian giữ điều kiện `for`.
- Giải thích cách các chu kỳ ảnh hưởng tới độ phân giải dữ liệu, khả năng bỏ lỡ sự cố và độ trễ phát hiện.
- Chọn chu kỳ phù hợp cho metric nhanh, metric chậm, synthetic check và tác vụ batch.
- Phát hiện dữ liệu cũ, mẫu bị thiếu, scrape thất bại, độ lệch đồng hồ và tình huống không có dữ liệu.
- Thiết kế cửa sổ truy vấn và thời gian giữ cảnh báo sao cho cân bằng giữa phản ứng nhanh, độ ổn định và nhiễu.
- Kiểm tra chất lượng đường thu thập và đường đánh giá trước khi đưa rule vào vận hành.

## 1. Phân biệt các mốc thời gian trong đường đi của cảnh báo

Một tín hiệu thường đi qua nhiều bước trước khi tạo thông báo:

```mermaid
flowchart LR
    A[Ứng dụng phát metric] --> B[Thu thập / scrape]
    B --> C[Lưu mẫu theo timestamp]
    C --> D[Đánh giá rule định kỳ]
    D --> E[Điều kiện pending / for]
    E --> F[Alert routing]
    F --> G[Thông báo đội trực]
```

Các mốc thời gian dưới đây có vai trò khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Chu kỳ lấy mẫu (sampling interval) | Khoảng cách giữa các lần đo một tín hiệu | Probe kiểm tra endpoint mỗi 30 giây |
| Chu kỳ thu thập (scrape/collection interval) | Khoảng cách giữa các lần hệ thống quan sát lấy dữ liệu từ nguồn | Prometheus scrape một target mỗi 15 giây |
| Chu kỳ đánh giá (evaluation interval) | Khoảng cách giữa hai lần chạy biểu thức rule | Nhóm alert rule được đánh giá mỗi 30 giây |
| Cửa sổ truy vấn (range window) | Khoảng thời gian dữ liệu được dùng để tính toán một giá trị | `rate(requests_total[5m])` dùng mẫu trong 5 phút gần nhất |
| Thời gian giữ điều kiện (`for`) | Thời gian điều kiện phải tiếp tục đúng trước khi alert chuyển sang firing | Rule phải ở trạng thái pending ít nhất 3 phút |
| Độ trễ định tuyến và gửi | Thời gian từ lúc alert firing tới lúc người nhận nhận thông báo | Alertmanager nhóm thông báo rồi gửi tới kênh trực |

Các mốc này không thay thế nhau. Ví dụ, giảm evaluation interval không làm exporter phát metric thường xuyên hơn. Tăng range window không làm dữ liệu mới xuất hiện nhanh hơn. Tăng thời gian `for` không làm phép đo chính xác hơn; nó chỉ yêu cầu điều kiện tồn tại lâu hơn trước khi cảnh báo.

Trong hệ thống pull-based như Prometheus, chu kỳ scrape quyết định tần suất thu thập mẫu. Với hệ thống push hoặc event-based, cần xem xét cả chu kỳ phát sự kiện, chu kỳ flush/export và thời điểm backend đánh giá dữ liệu. Tên cấu hình có thể khác nhau giữa các nền tảng, nhưng cần xác định rõ mỗi khoảng thời gian điều khiển bước nào.

## 2. Chu kỳ lấy mẫu ảnh hưởng tới chất lượng dữ liệu

### Độ phân giải thời gian và khả năng nhìn thấy sự cố

Mỗi lần lấy mẫu chỉ ghi nhận trạng thái tại một thời điểm. Nếu một lỗi bắt đầu và kết thúc giữa hai lần lấy mẫu, hệ thống có thể không quan sát được lỗi đó.

Ví dụ, một probe chạy mỗi 60 giây. Một lỗi DNS kéo dài 10 giây xảy ra ngay sau lần probe trước rồi tự phục hồi trước lần tiếp theo. Cả hai lần kiểm tra đều thành công, nên chuỗi dữ liệu không thể hiện sự cố. Tăng tần suất probe làm tăng cơ hội quan sát sự cố ngắn, nhưng không bảo đảm bắt được mọi biến động.

Với tín hiệu biến đổi nhanh, chu kỳ quá dài có thể:

- Bỏ qua spike độ trễ hoặc tỷ lệ lỗi ngắn nhưng ảnh hưởng lớn.
- Làm giá trị trung bình che mất đỉnh tải.
- Khiến đội trực phát hiện muộn khi sự cố kéo dài hoặc lan rộng.
- Làm khó xác định thứ tự giữa nguyên nhân và triệu chứng khi các tín hiệu chỉ có vài điểm dữ liệu.

Với tín hiệu biến đổi chậm, lấy mẫu quá dày thường chỉ tạo thêm dữ liệu tương tự. Ví dụ, dung lượng một volume tăng dần trong nhiều giờ có thể không cần được thu thập mỗi giây. Tuy nhiên, nếu volume có tốc độ tăng đột biến hoặc thời gian còn lại trước khi đầy rất ngắn, cần đo thường xuyên hơn hoặc bổ sung tín hiệu dự báo.

### Nguy cơ aliasing và lấy mẫu không đại diện

Nếu một tín hiệu có biến động theo chu kỳ mà lịch lấy mẫu luôn rơi vào cùng một pha, các điểm thu thập có thể tạo ra ấn tượng sai về trạng thái thực. Ví dụ, một job định kỳ làm CPU tăng cao trong 20 giây mỗi phút. Probe luôn chạy ngay sau khi job kết thúc có thể không bao giờ ghi nhận đỉnh tải.

Để giảm rủi ro:

- Chọn tần suất đủ nhanh so với thời gian tồn tại của hiện tượng cần phát hiện.
- Đặt probe ở nhiều vùng hoặc nhiều điểm quan sát nếu ảnh hưởng có thể khác nhau theo mạng.
- Cân nhắc jitter cho synthetic check để tránh mọi probe đồng bộ cùng thời điểm.
- Dùng histogram hoặc thống kê phân phối khi cần hiểu độ trễ và đỉnh tải, thay vì chỉ giữ một giá trị trung bình.
- Đối chiếu metric định kỳ với log, trace hoặc sự kiện nghiệp vụ khi cần tái dựng một sự cố cụ thể.

### Chu kỳ lấy mẫu và chi phí

Lấy mẫu càng thường xuyên thì số điểm dữ liệu, số lần gọi endpoint, tải exporter, tải mạng và chi phí lưu trữ thường càng tăng. Với metric có nhiều chiều nhãn, số chuỗi thời gian có thể tăng mạnh. Tăng tần suất trên hàng triệu chuỗi sẽ có tác động lớn hơn nhiều so với tăng tần suất cho một vài tín hiệu quan trọng.

Không nên dùng một chu kỳ duy nhất cho mọi metric. Hãy chia tín hiệu theo mục đích và tốc độ thay đổi:

| Loại tín hiệu | Chu kỳ khởi điểm để xem xét | Lý do và lưu ý |
|---|---:|---|
| Hành trình cốt lõi hoặc endpoint rất quan trọng | 10–30 giây | Phát hiện nhanh; kiểm soát tải do probe tạo ra và chọn timeout phù hợp |
| Metric request/error/latency của dịch vụ | 10–30 giây | Hỗ trợ phân tích xu hướng và alert theo SLI; phụ thuộc tải và năng lực hệ thống metrics |
| Tài nguyên hạ tầng thay đổi tương đối nhanh | 15–60 giây | Theo dõi bão hòa, restart và suy giảm tài nguyên |
| Dung lượng, trạng thái nền tảng thay đổi chậm | 1–5 phút | Thường đủ để nhận biết xu hướng; cần điều chỉnh nếu tốc độ tăng có thể gây sự cố nhanh |
| Tác vụ batch hoặc đồng bộ theo lịch | Theo chu kỳ job và SLA của job | Đo tuổi dữ liệu, thời gian hoàn tất và độ trễ sau lịch chạy thay vì scrape dày một giá trị ít thay đổi |

Các khoảng trên chỉ là điểm bắt đầu để thảo luận, không phải chuẩn áp dụng cho mọi hệ thống. Chu kỳ cuối cùng phải dựa trên thời gian sự cố có thể gây hại, SLO, chi phí và khả năng xử lý dữ liệu.

## 3. Chu kỳ đánh giá rule ảnh hưởng tới thời điểm phát hiện

### Rule được kiểm tra theo nhịp riêng

Chu kỳ đánh giá quyết định hệ thống chạy biểu thức cảnh báo bao lâu một lần. Giả sử dữ liệu mới được scrape mỗi 15 giây nhưng rule chỉ được đánh giá mỗi 60 giây. Một điều kiện vừa xuất hiện sau lần đánh giá có thể phải chờ gần một phút mới được phát hiện.

Ngược lại, nếu dữ liệu chỉ được scrape mỗi 60 giây nhưng rule chạy mỗi 5 giây, phần lớn lần đánh giá sẽ đọc lại dữ liệu cũ. Hệ thống có thể tiêu tốn CPU để chạy truy vấn lặp lại mà không cải thiện độ phân giải của tín hiệu.

Vì vậy, cần phối hợp hai chu kỳ:

- Evaluation interval không nên nhanh hơn đáng kể so với lượng dữ liệu mới có thể đến, trừ khi biểu thức cần đánh giá trạng thái khác ngoài metric scrape.
- Evaluation interval phải đủ ngắn để đáp ứng thời gian phát hiện mà đội vận hành mong muốn.
- Rule quan trọng và rule ít khẩn cấp có thể được tổ chức ở các nhóm đánh giá khác nhau nếu nền tảng hỗ trợ.
- Theo dõi thời gian chạy truy vấn và độ trễ ingest; một evaluation interval ngắn không có ích nếu truy vấn thường xuyên chạy lâu hơn chu kỳ đó.

### Độ trễ phát hiện được tạo bởi nhiều thành phần

Thời gian từ lúc sự cố bắt đầu tới lúc người trực nhận cảnh báo không chỉ phụ thuộc vào một con số cấu hình. Có thể hình dung gần đúng:

\[
T_{notify} \approx T_{wait\_sample} + T_{collect} + T_{wait\_evaluation} + T_{for} + T_{route}
\]

Trong đó:

- `T_wait_sample`: thời gian chờ tới lần lấy mẫu thành công tiếp theo.
- `T_collect`: thời gian scrape, truyền và ghi dữ liệu vào backend.
- `T_wait_evaluation`: thời gian chờ tới lần đánh giá rule kế tiếp.
- `T_for`: thời gian giữ điều kiện nếu rule có cấu hình `for`.
- `T_route`: thời gian nhóm, định tuyến và gửi thông báo.

Đây là mô hình ước lượng để lập ngân sách phát hiện, không phải cam kết thời gian chính xác. Scrape thất bại, ingest backlog, truy vấn chậm, retry, lịch bảo trì và độ trễ của kênh thông báo có thể làm thời gian thực tế dài hơn.

Một số bộ máy rule chỉ xác nhận `for` đã đủ thời gian tại lần đánh giá kế tiếp. Khi đó có thể phát sinh thêm tối đa gần một evaluation interval; trong mô hình trên, phần chờ này được tính cùng `T_for`.

Ví dụ: probe chạy mỗi 30 giây, rule đánh giá mỗi 30 giây, `for: 2m`. Nếu sự cố bắt đầu ngay sau một lần probe, hệ thống có thể chờ gần 30 giây để lấy được mẫu thể hiện lỗi, chờ thêm gần 30 giây để rule đánh giá, rồi giữ điều kiện khoảng 2 phút trước khi firing. Độ trễ định tuyến được cộng thêm sau đó. Tổng thời gian có thể xấp xỉ 3 phút trước khi alert firing, chưa tính thời gian gửi thông báo.

Khi một SLO yêu cầu phát hiện trong 1 phút, cấu hình có `for: 5m` rõ ràng không đáp ứng mục tiêu đó dù scrape mỗi 5 giây. Ngược lại, bỏ `for` và scrape mỗi giây có thể làm alert chớp tắt vì một spike vô hại. Cần thiết kế toàn bộ chuỗi thời gian theo mục tiêu phản ứng.

### Đánh giá nhanh hơn không tự tạo thêm độ chính xác

Evaluation interval ngắn có thể hữu ích khi dữ liệu được cập nhật liên tục, biểu thức cần phản ứng nhanh hoặc rule đánh giá trạng thái hệ thống khác. Nhưng nó không thể khôi phục một mẫu đã bị bỏ lỡ ở bước lấy mẫu. Nếu một đợt lỗi kéo dài 5 giây và probe chạy mỗi phút, đánh giá rule mỗi giây cũng không nhìn thấy lỗi đó nếu không có mẫu hay sự kiện nào ghi nhận.

Mặt khác, với range query như `rate(counter[5m])`, mỗi lần đánh giá sử dụng cửa sổ 5 phút gần nhất. Nếu rule chạy mỗi 30 giây, các cửa sổ liên tiếp chồng lấn nhau. Rule có thể cập nhật kết quả mỗi 30 giây, nhưng vẫn phản ánh dữ liệu đã được làm mượt trên 5 phút.

## 4. Phân biệt cửa sổ truy vấn và thời gian giữ `for`

Hai tham số thường bị nhầm với chu kỳ lấy mẫu và chu kỳ đánh giá:

### Cửa sổ truy vấn quyết định dữ liệu nào được tổng hợp

Với counter, thường dùng `rate()` hoặc `increase()` trên một khoảng thời gian để tính tốc độ thay đổi. Cửa sổ ngắn phản ứng nhanh hơn nhưng nhạy với mẫu ít, scrape bị trễ hoặc mất mẫu. Cửa sổ dài làm kết quả ổn định hơn nhưng có thể làm chậm việc nhận ra thay đổi mới.

Với Prometheus, một kinh nghiệm khởi điểm thường dùng là cửa sổ `rate()` dài ít nhất khoảng bốn lần scrape interval để có đủ mẫu và chịu được một số lần scrape bị trễ hoặc thất bại. Đây là heuristic, cần kiểm tra theo tần suất thực tế, lưu lượng, độ dài chu kỳ đánh giá và loại tín hiệu. Cửa sổ 5 phút không tự động phù hợp cho mọi counter.

Với gauge như queue depth, nhiệt độ hoặc số kết nối đang mở, truy vấn instant có thể phù hợp để xem giá trị hiện tại. Nếu cần phát hiện tình trạng kéo dài hoặc xu hướng, hãy dùng hàm tổng hợp theo khoảng thời gian như `avg_over_time`, `max_over_time` hoặc `min_over_time` với mục đích rõ ràng.

### `for` quyết định điều kiện phải tồn tại bao lâu

Trong Prometheus alert rule, `for` yêu cầu biểu thức tiếp tục trả về kết quả đúng qua các lần đánh giá trong một khoảng thời gian trước khi alert chuyển từ pending sang firing. Nó giúp loại bỏ những biến động ngắn, nhưng cũng làm tăng thời gian phát hiện.

Không dùng `for` để bù cho một cửa sổ truy vấn được chọn sai. Nếu biểu thức quá nhiễu do dữ liệu ít hoặc mẫu bị thiếu, cần xử lý cách đo, mẫu số, cửa sổ và điều kiện dữ liệu trước. Thêm `for` dài có thể chỉ che giấu vấn đề và khiến cảnh báo quan trọng đến muộn.

| Tham số | Tác dụng | Cái giá khi tăng quá mức |
|---|---|---|
| Scrape/sample interval | Thu thập trạng thái thường xuyên hơn | Tải và chi phí tăng; vẫn có thể lấy mẫu sai pha |
| Evaluation interval | Kiểm tra điều kiện thường xuyên hơn | Tăng tải truy vấn; ít lợi ích nếu dữ liệu không mới |
| Range window | Làm mượt hoặc tổng hợp nhiều mẫu | Thay đổi mới bị pha loãng và phát hiện chậm |
| `for` duration | Yêu cầu vi phạm kéo dài trước khi firing | Sự cố ngắn hoặc mới bắt đầu có thể bị phát hiện muộn hoặc không được paging |

## 5. Dữ liệu thiếu, cũ và không đồng bộ

### Không có dữ liệu không đồng nghĩa với giá trị bằng không

Đây là một lỗi thiết kế phổ biến. Nếu không nhận được mẫu của tỷ lệ lỗi, hệ thống không thể kết luận tỷ lệ lỗi bằng 0%. Tương tự, không có mẫu queue depth không có nghĩa là hàng đợi rỗng.

Hãy phân biệt:

- **Giá trị bằng 0:** nguồn đã được đo và báo cáo rằng số lượng thực sự bằng 0.
- **Không có mẫu:** chưa có dữ liệu, series chưa xuất hiện hoặc series đã stale.
- **Scrape thất bại:** hệ thống thu thập không lấy được dữ liệu từ target.
- **Dữ liệu đến muộn:** mẫu có timestamp cũ hoặc bị chậm trên đường truyền/ingest.
- **Nguồn ngừng hoạt động:** ứng dụng hoặc exporter không còn phát dữ liệu.

Không nên tự động thay mọi giá trị thiếu bằng 0. Chỉ dùng giá trị mặc định khi hợp đồng dữ liệu quy định rõ rằng thiếu mẫu tương đương với không có sự kiện. Trong các trường hợp còn lại, hãy tạo tín hiệu riêng cho chất lượng dữ liệu hoặc trạng thái thu thập.

### Theo dõi tình trạng thu thập

Với Prometheus, một số tín hiệu hữu ích gồm:

- `up`: cho biết lần scrape gần nhất của target thành công (`1`) hay thất bại (`0`).
- `scrape_duration_seconds`: thời gian scrape target.
- `scrape_samples_scraped`: số mẫu thu được từ target trong lần scrape.
- `scrape_samples_post_metric_relabeling`: số mẫu còn lại sau metric relabeling.

Các tín hiệu này giúp phân biệt dịch vụ không phát dữ liệu với hệ thống thu thập không lấy được dữ liệu. Cần theo dõi cả tình huống target biến mất khỏi service discovery, vì khi không còn series `up`, rule chỉ kiểm tra `up == 0` có thể không phát hiện được việc mất target.

Ví dụ, có thể tạo hai rule riêng: một rule báo scrape thất bại khi `up == 0`; một rule khác dùng phép kiểm tra sự vắng mặt trong một cửa sổ thời gian để phát hiện target không còn được quan sát. Cú pháp và nhãn cụ thể phải được điều chỉnh theo cách tổ chức job và service discovery của hệ thống.

### Timestamp, clock skew và độ trễ ingest

Khi nguồn tự gắn timestamp, đồng hồ giữa ứng dụng, collector và backend cần được đồng bộ. Clock skew có thể làm mẫu bị xem là đến từ tương lai hoặc quá cũ, khiến truy vấn theo thời gian cho kết quả sai. Với event-based telemetry, cần phân biệt thời điểm sự kiện xảy ra và thời điểm backend nhận sự kiện.

Nên kiểm tra:

- Đồng hồ các node và collector có được đồng bộ bằng cơ chế thời gian đáng tin cậy không.
- Độ trễ giữa event timestamp và ingestion timestamp có tăng bất thường không.
- Có mẫu trùng, đảo thứ tự hoặc đến muộn vượt giới hạn lưu trữ không.
- Exporter có bị timeout hoặc mất kết nối theo chu kỳ không.
- Pipeline có queue backlog khiến dữ liệu tới sau thời điểm rule cần đánh giá không.

Nếu hệ thống chỉ quan sát timestamp nhận dữ liệu mà không giữ timestamp sự kiện, đội trực có thể nhầm sự cố vừa xảy ra với dữ liệu cũ vừa được gửi tới. Ngược lại, nếu dữ liệu đến muộn, rule có thể đã đánh giá một cửa sổ chưa đầy đủ.

## 6. Chọn chu kỳ theo mục tiêu dịch vụ

Không có một bộ chu kỳ đúng cho mọi dịch vụ. Hãy bắt đầu từ thời gian mà người dùng có thể chịu được trước khi sự cố gây hậu quả, sau đó chia ngân sách cho thu thập, đánh giá, thời gian giữ điều kiện và định tuyến.

### Các câu hỏi cần trả lời

1. Sự cố có thể gây ảnh hưởng đáng kể sau bao lâu?
2. Hiện tượng cần phát hiện thường kéo dài vài giây, vài phút hay nhiều giờ?
3. Metric có thay đổi liên tục hay chỉ thay đổi theo lịch batch?
4. Một mẫu đơn lẻ có đủ tin cậy hay cần tổng hợp nhiều mẫu?
5. SLO hoặc error budget cho phép độ trễ phát hiện bao nhiêu?
6. Bao nhiêu target và chuỗi thời gian sẽ chịu tác động nếu tăng tần suất?
7. Đội trực cần bao nhiêu thời gian để xác nhận và hành động?

### Ví dụ lựa chọn

| Tình huống | Thiết kế có thể xem xét | Lý do |
|---|---|---|
| Lỗi đăng nhập diện rộng | Synthetic check 15–30 giây; rule đánh giá 15–30 giây; dùng cửa sổ ngắn vừa đủ và `for` ngắn | Cần phát hiện nhanh; có thể xác nhận từ nhiều vùng để tránh probe đơn lẻ gây nhiễu |
| Tỷ lệ lỗi API tăng | Scrape metric 15–30 giây; tính `rate()` trên vài phút; đánh giá rule 30 giây; `for` theo mức độ ảnh hưởng | Cần nhiều mẫu để tỷ lệ ổn định nhưng vẫn cập nhật đều |
| Dung lượng đĩa tăng dần | Scrape 30–60 giây hoặc vài phút; dùng xu hướng và thời gian dự kiến tới ngưỡng | Cần đủ thời gian xử lý trước khi đầy, không cần phản ứng từng giây |
| Job đồng bộ chạy mỗi giờ | Ghi thời điểm hoàn tất, tuổi dữ liệu và deadline; đánh giá theo nhịp phù hợp với SLA job | Metric tài nguyên không cho biết dữ liệu đã được cập nhật đúng hạn hay chưa |
| Hàng đợi xử lý sự kiện | Thu thập queue depth và tuổi message đủ thường xuyên; đánh giá tuổi message cùng tốc độ tiêu thụ | Queue depth lớn có thể bình thường khi có burst; tuổi message cho biết công việc đang chậm tới đâu |

Những ví dụ này là cấu hình khởi điểm để thử nghiệm. Hãy đo thời gian phát hiện thực tế trong diễn tập và so sánh với mục tiêu đã đặt.

## 7. Ví dụ cấu hình Prometheus

Giả sử dịch vụ checkout cần theo dõi tỷ lệ lỗi HTTP 5xx. Một cấu hình minh họa:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: checkout
    scrape_interval: 15s
    scrape_timeout: 10s
    static_configs:
      - targets: ["checkout-metrics:9090"]

rule_files:
  - "checkout-alerts.yml"
```

Rule cảnh báo có thể như sau:

```yaml
groups:
  - name: checkout-service
    interval: 30s
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          sum(rate(http_requests_total{service="checkout", code=~"5.."}[5m]))
          /
          sum(rate(http_requests_total{service="checkout"}[5m])) > 0.05
        for: 3m
        labels:
          severity: page
          service: checkout
        annotations:
          summary: "Tỷ lệ lỗi checkout vượt 5%"
          description: "Kiểm tra SLI checkout và trace theo từng phụ thuộc."
```

Trong ví dụ:

- Metric được scrape mỗi 15 giây.
- Rule được đánh giá mỗi 30 giây.
- `rate(...[5m])` tính tốc độ tăng counter trên cửa sổ 5 phút gần nhất.
- `for: 3m` yêu cầu điều kiện tiếp tục đúng trước khi alert firing.
- Nhãn và annotation cung cấp ngữ cảnh cho định tuyến và người trực.

Vì cửa sổ 5 phút và `for: 3m` đều góp phần làm mượt hoặc trì hoãn phản ứng, cấu hình này phù hợp hơn với vi phạm kéo dài. Nó không phải cấu hình tối ưu cho một lỗi cần được phát hiện trong vài chục giây. Cũng cần xử lý riêng trường hợp lưu lượng bằng không hoặc metric không có mẫu; biểu thức tỷ lệ không thể tự chứng minh dịch vụ khỏe khi không có request.

Có thể thêm rule theo dõi chất lượng scrape:

```yaml
      - alert: CheckoutMetricsScrapeFailed
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: ticket
          service: checkout
        annotations:
          summary: "Không thu thập được metric từ checkout"
          description: "Kiểm tra target, exporter, mạng và cấu hình scrape."
```

Rule này báo tình trạng thu thập metric. Nó không đồng nghĩa người dùng chắc chắn không truy cập được checkout. Nếu target biến mất hoàn toàn khỏi service discovery, cần thêm kiểm tra vắng mặt series phù hợp với mô hình nhãn của target.

## 8. Làm cho cảnh báo ổn định mà không che giấu sự cố

Chu kỳ và cửa sổ cần phối hợp với các kỹ thuật ổn định cảnh báo:

- **Smoothing:** dùng rate hoặc thống kê theo cửa sổ để giảm nhiễu ngẫu nhiên; không chọn cửa sổ dài tới mức che mất suy giảm cần phản ứng.
- **`for`:** loại bỏ vi phạm thoáng qua; chọn thời gian theo mức độ khẩn cấp và thời gian chịu đựng của người dùng.
- **Hysteresis:** dùng ngưỡng phục hồi khác ngưỡng kích hoạt nếu hệ thống hỗ trợ, để tránh alert bật tắt quanh một ranh giới.
- **Grouping:** gom các alert liên quan để người trực nhận một thông báo có ngữ cảnh.
- **Inhibition:** giảm cảnh báo thứ cấp khi đã có cảnh báo nguyên nhân hoặc sự cố cấp cao hơn, nhưng phải giữ lại thông tin hữu ích.
- **No-data alert:** cảnh báo khi pipeline hoặc target không còn gửi dữ liệu, thay vì diễn giải sự im lặng là trạng thái tốt.

Không nên tăng `for` chỉ để giảm số lượng thông báo mà không đo thời gian phát hiện. Nếu một cảnh báo quan trọng mất 10 phút mới firing trong khi người dùng đã bị ảnh hưởng từ phút đầu tiên, đó là một vấn đề chất lượng cảnh báo.

## 9. Kiểm thử chu kỳ và chất lượng dữ liệu

Trước khi phát hành rule, hãy kiểm thử ít nhất các trường hợp sau:

1. **Sự cố kéo dài:** điều kiện vi phạm liên tục; đo thời gian từ lúc bắt đầu đến lúc alert firing và đến lúc notification được gửi.
2. **Spike ngắn:** sự cố xuất hiện giữa hai lần scrape; xác nhận hệ thống có chủ đích bỏ qua hay cần tăng tần suất.
3. **Mất một vài mẫu:** scrape timeout hoặc exporter tạm ngắt; kiểm tra rate, range query và `for` phản ứng như dự kiến.
4. **Target biến mất:** service discovery loại bỏ target hoặc collector không còn nhận series; xác nhận no-data rule hoạt động.
5. **Lưu lượng thấp hoặc bằng không:** tỷ lệ lỗi không có mẫu số; xác nhận rule không báo khỏe giả hoặc tạo cảnh báo sai.
6. **Dữ liệu đến muộn:** tạo độ trễ ingest hoặc timestamp lệch; kiểm tra rule có đánh giá dữ liệu chưa đầy đủ không.
7. **Tải tăng đột biến:** kiểm tra thời gian chạy query và độ trễ evaluation khi số chuỗi tăng.
8. **Phục hồi:** điều kiện trở lại bình thường; xác nhận alert resolve đúng và không bật tắt liên tục.

Ghi nhận tối thiểu các số liệu: chu kỳ dự kiến và thực tế, tỷ lệ scrape thành công, độ trễ ingest, thời gian chạy rule, số lần evaluation lỗi, thời gian phát hiện, thời gian gửi thông báo và số alert bị lặp hoặc chớp tắt.

Một số metric Prometheus hữu ích để quan sát pipeline gồm `up`, `scrape_duration_seconds`, `scrape_samples_scraped`, `scrape_samples_post_metric_relabeling`, cùng các metric về thời gian và lỗi đánh giá rule do phiên bản Prometheus cung cấp. Cần xác minh tên metric có sẵn trong phiên bản và cấu hình đang chạy.

## 10. Checklist lựa chọn chu kỳ

Trước khi chốt cấu hình, hãy kiểm tra:

- [ ] Chu kỳ lấy mẫu phù hợp với thời gian tồn tại của sự cố cần phát hiện.
- [ ] Chu kỳ đánh giá đáp ứng mục tiêu phát hiện và không chạy dày hơn dữ liệu mới một cách lãng phí.
- [ ] Cửa sổ truy vấn có đủ mẫu, đúng loại hàm và không làm chậm phản ứng quá mức.
- [ ] Thời gian `for` phù hợp với mức độ nghiêm trọng và thời gian chịu đựng của người dùng.
- [ ] Có phân biệt giá trị bằng 0 với không có dữ liệu hoặc scrape thất bại.
- [ ] Có cảnh báo khi target mất khỏi hệ thống thu thập hoặc telemetry pipeline bị gián đoạn.
- [ ] Đã kiểm tra tải, cardinality, chi phí lưu trữ và thời gian chạy truy vấn.
- [ ] Đã diễn tập spike ngắn, mất mẫu, dữ liệu đến muộn và phục hồi.
- [ ] Người nhận biết được alert phản ánh sức khỏe dịch vụ hay chỉ phản ánh chất lượng phép đo.

## 11. Bài tập thực hành

Chọn một tín hiệu đang được dùng để cảnh báo cho dịch vụ quan trọng. Có thể là tỷ lệ lỗi API, độ trễ p95, queue age, CPU hoặc kết quả synthetic check. Thực hiện các bước:

1. Ghi chu kỳ lấy mẫu/thu thập hiện tại, chu kỳ đánh giá, cửa sổ truy vấn và thời gian `for`.
2. Mô tả một sự cố ngắn mà cấu hình hiện tại có thể bỏ lỡ.
3. Ước lượng độ trễ từ lúc sự cố bắt đầu tới khi alert firing và notification tới đội trực.
4. Đề xuất một cấu hình khác, giải thích ảnh hưởng tới độ phân giải, độ trễ, nhiễu và chi phí.
5. Mô phỏng một lần scrape thất bại, một lần target biến mất và một giai đoạn không có traffic. Xác nhận mỗi trường hợp được diễn giải đúng.
6. Ghi lại kết quả kiểm thử và quyết định cấu hình cuối cùng cùng chủ sở hữu rule.

Một cấu hình tốt cần giúp đội trực phát hiện đủ sớm để hành động, giữ được bằng chứng đáng tin cậy và cho biết khi chính dữ liệu quan sát đang gặp vấn đề. Khi chọn chu kỳ, hãy luôn nhìn toàn bộ đường đi từ lúc tín hiệu phát sinh đến lúc người có trách nhiệm nhận được thông báo.
