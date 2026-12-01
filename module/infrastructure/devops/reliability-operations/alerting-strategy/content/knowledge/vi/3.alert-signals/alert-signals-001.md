# Chọn tín hiệu phản ánh trải nghiệm người dùng

Một cảnh báo có giá trị phải cho biết người dùng đang gặp vấn đề gì hoặc có nguy cơ sớm gặp vấn đề gì. CPU tăng, bộ nhớ gần đầy hay một pod khởi động lại là những tín hiệu hữu ích để vận hành điều tra, nhưng chúng chưa tự chứng minh rằng người dùng không thể hoàn thành công việc. Ngược lại, một dịch vụ có thể trả lời mọi yêu cầu với mã HTTP 200 nhưng vẫn khiến người dùng chờ quá lâu, nhận dữ liệu cũ hoặc không hoàn tất được giao dịch.

Trong module `DEVOPS_ALERTING_STRATEGY`, việc chọn tín hiệu bắt đầu từ sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Vì vậy, cần xác định hành trình hoặc cam kết cần bảo vệ, đo chất lượng mà người dùng thực sự nhận được, rồi bổ sung tín hiệu nội bộ để giải thích và dự báo vấn đề. Bài học này tập trung vào cách chọn các tín hiệu đó và kiểm tra xem chúng có đại diện đúng cho trải nghiệm hay không.

## 1. Bắt đầu từ hành vi người dùng và hành trình quan trọng

Trước khi chọn metric, hãy mô tả điều người dùng cần hoàn thành. Ví dụ với một cửa hàng trực tuyến, các hành vi quan trọng có thể là:

- Mở trang sản phẩm và xem được thông tin còn hiệu lực.
- Thêm sản phẩm vào giỏ hàng.
- Hoàn tất thanh toán và nhận được xác nhận đơn hàng.
- Tra cứu trạng thái đơn hàng sau khi đặt.

Mỗi hành vi có thể đi qua nhiều thành phần: trình duyệt hoặc ứng dụng, API gateway, dịch vụ nghiệp vụ, cơ sở dữ liệu, hệ thống thanh toán và hàng đợi xử lý nền. Một thành phần báo trạng thái khỏe mạnh không đảm bảo toàn bộ hành trình thành công. Ví dụ, API tạo đơn có thể trả về nhanh nhưng thông điệp gửi sang hệ thống thanh toán bị kẹt trong hàng đợi; người dùng vẫn chưa nhận được xác nhận.

Với từng hành vi, hãy làm rõ:

1. **Điều kiện thành công:** người dùng nhận được kết quả nào thì được xem là hoàn tất?
2. **Điều kiện thất bại:** timeout, lỗi nghiệp vụ, dữ liệu sai hoặc kết quả không xuất hiện sau thời hạn nào?
3. **Thời gian chấp nhận được:** người dùng có thể chờ bao lâu trước khi trải nghiệm bị xem là suy giảm?
4. **Phạm vi cần bảo vệ:** toàn bộ dịch vụ, một luồng nghiệp vụ, một vùng, một nền tảng hay một nhóm người dùng?
5. **Mức độ quan trọng:** hành vi này ảnh hưởng đến chức năng cốt lõi hay chỉ là tiện ích phụ?

Ví dụ: với thao tác thanh toán, thành công không chỉ là API trả về HTTP 200. Hệ thống cần ghi nhận giao dịch hợp lệ, gửi yêu cầu tới cổng thanh toán và tạo được trạng thái mà người dùng có thể tra cứu. Định nghĩa thành công phải phù hợp với hợp đồng nghiệp vụ của hệ thống; nếu chỉ đo phản hồi HTTP, cảnh báo có thể bỏ sót lỗi ở bước xử lý phía sau.

Một bản đồ hành trình đơn giản giúp tìm đúng điểm đo:

```text
Người dùng
   |
   v
Trình duyệt / ứng dụng
   |
   v
API tạo đơn
   |
   +------> Cơ sở dữ liệu
   |
   v
Hàng đợi xử lý thanh toán
   |
   v
Cổng thanh toán
   |
   v
Trạng thái đơn hàng và xác nhận
```

Tại mỗi bước, xác định tín hiệu nào chứng minh bước đó hoạt động và tín hiệu nào chứng minh toàn bộ hành trình đã hoàn tất. Nếu có thao tác bất đồng bộ, cần đo cả thời gian từ lúc người dùng gửi yêu cầu đến lúc kết quả cuối cùng có thể sử dụng được.

## 2. Chuyển trải nghiệm thành SLI có thể đo

SLI (Service Level Indicator) là phép đo định lượng cho một khía cạnh chất lượng dịch vụ. Một SLI tốt có định nghĩa rõ, nguồn dữ liệu xác định, mẫu số hợp lý và liên hệ trực tiếp với điều người dùng trải nghiệm.

Các nhóm SLI thường gặp:

| Khía cạnh trải nghiệm | Câu hỏi cần trả lời | Ví dụ phép đo |
|---|---|---|
| Availability / Success | Người dùng có hoàn thành thao tác hợp lệ không? | Tỷ lệ yêu cầu đủ điều kiện được xử lý thành công |
| Latency | Người dùng phải chờ bao lâu? | p95 thời gian phản hồi API hoặc thời gian hoàn tất hành trình |
| Correctness | Kết quả có đúng và nhất quán không? | Tỷ lệ giao dịch có kết quả hợp lệ, không bị ghi nhận sai |
| Freshness | Dữ liệu người dùng nhìn thấy có đủ mới không? | Tuổi của dữ liệu hoặc độ trễ đồng bộ |
| Completion | Công việc bất đồng bộ có hoàn tất không? | Tỷ lệ tác vụ hoàn tất trong thời hạn đã cam kết |

Không phải dịch vụ nào cũng cần tất cả các SLI này. Hãy chọn những khía cạnh gắn với hành vi quan trọng. Một dịch vụ tìm kiếm có thể cần latency, success và freshness; một dịch vụ xử lý thanh toán cần success, correctness và completion; một hệ thống phân phối nội dung có thể cần availability, latency và freshness.

### Tỷ lệ thành công và định nghĩa mẫu số

Tỷ lệ thành công thường được tính bằng:

`success ratio = số yêu cầu hợp lệ thành công / tổng số yêu cầu hợp lệ`

Điểm khó nằm ở việc xác định “hợp lệ” và “thành công”. Không nên đưa mọi yêu cầu vào mẫu số một cách máy móc. Các request thăm dò sức khỏe, request nội bộ, request bị hủy có chủ đích hoặc thao tác không thuộc cam kết dịch vụ có thể cần được phân loại riêng. Tuy nhiên, cũng không nên loại bỏ lỗi chỉ vì chúng mang mã 4xx: nếu lỗi đó do dịch vụ trả sai hợp đồng hoặc do dữ liệu hợp lệ bị từ chối, người dùng vẫn bị ảnh hưởng.

Nên định nghĩa kết quả bằng nhãn nghiệp vụ hoặc phân loại có chủ đích, ví dụ `outcome="good"` và `outcome="bad"`, thay vì phụ thuộc hoàn toàn vào mã HTTP. Các trường hợp timeout, kết nối bị đóng, lỗi dependency và kết quả không xác định cần có quy tắc phân loại nhất quán.

Ví dụ truy vấn Prometheus minh họa tỷ lệ thành công của các request checkout đã được phân loại:

```promql
sum(rate(http_requests_total{
  service="checkout",
  outcome="good"
}[5m]))
/
clamp_min(
  sum(rate(http_requests_total{
    service="checkout",
    outcome=~"good|bad"
  }[5m])),
  0.000001
)
```

Tên metric và nhãn trong ví dụ cần được điều chỉnh theo instrumentation thực tế. Giá trị mẫu số nhỏ nhất chỉ tránh phép chia cho 0; nó không giải quyết trường hợp không có lưu lượng. Khi không có request, tỷ lệ có thể không mang ý nghĩa thống kê. Hãy xử lý tình huống đó riêng, chẳng hạn bằng synthetic check hoặc cảnh báo thiếu telemetry, thay vì diễn giải nó thành 100% thành công.

### Độ trễ và phân vị

Thời gian phản hồi trung bình có thể che giấu trải nghiệm rất tệ của một nhóm nhỏ người dùng. Nếu phần lớn request nhanh nhưng một số request bị treo nhiều giây, trung bình vẫn có thể trông bình thường. Vì vậy, nên quan sát phân vị:

- **p50:** thời gian của request ở giữa phân phối, đại diện cho trải nghiệm điển hình.
- **p95:** 95% request nhanh hơn hoặc bằng giá trị này; giúp nhìn thấy phần đuôi chậm đáng kể.
- **p99:** tập trung vào nhóm request chậm nhất, hữu ích với dịch vụ có yêu cầu nghiêm ngặt hoặc lưu lượng lớn.

Ví dụ truy vấn p95 từ histogram:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout"
    }[5m])
  )
)
```

Đơn vị của metric ví dụ là giây. Cần xác nhận histogram có bucket phù hợp với ngưỡng SLO và metric được thu thập trên đúng ranh giới request. Nếu chỉ đo thời gian ở một handler nhưng người dùng phải chờ cả gateway, database và dependency, phép đo đó không đại diện đầy đủ cho thời gian họ trải nghiệm.

Đối với hành trình nhiều bước hoặc xử lý bất đồng bộ, đo thời gian đầu-cuối (end-to-end) từ lúc nhận yêu cầu đến lúc kết quả có thể sử dụng. Có thể bổ sung thời gian từng chặng để tìm nguyên nhân, nhưng SLI chính nên phản ánh cam kết người dùng quan tâm.

## 3. Chọn các tín hiệu nền tảng: traffic, errors, latency và saturation

Bốn nhóm tín hiệu thường được gọi là golden signals. Chúng tạo khung tham khảo tốt cho dịch vụ, nhưng không phải danh sách bắt buộc phải cảnh báo ở mọi nơi.

### Traffic — nhu cầu thực tế

Traffic cho biết dịch vụ đang nhận bao nhiêu yêu cầu hoặc công việc. Có thể đo request per second, số giao dịch, số tác vụ được đưa vào hàng đợi hoặc số người dùng hoạt động.

Traffic giúp trả lời:

- Lưu lượng có giảm đột ngột so với mô hình bình thường không?
- Có đợt tăng tải vượt năng lực phục vụ không?
- Một luồng nghiệp vụ quan trọng có ngừng phát sinh yêu cầu không?

Traffic thấp không phải lúc nào cũng là lỗi. Vào ban đêm, lưu lượng có thể giảm tự nhiên. Ngược lại, một luồng thanh toán thường có nhu cầu liên tục nhưng đột nhiên không có giao dịch nào có thể báo hiệu lỗi ở frontend, gateway hoặc quy trình đăng nhập. Cần hiểu lịch hoạt động, mùa vụ và baseline trước khi đặt ngưỡng.

### Errors — kết quả không đạt yêu cầu

Errors đo tỷ lệ hoặc số lượng thao tác thất bại. Nên phân loại theo nguyên nhân và tác động:

- Lỗi do dịch vụ hoặc dependency.
- Timeout và kết nối bị ngắt.
- Lỗi nghiệp vụ khiến người dùng không hoàn thành thao tác.
- Lỗi đầu vào thực sự do người dùng gửi dữ liệu không hợp lệ.
- Lỗi nền tảng hoặc client có ảnh hưởng tới một nhóm người dùng cụ thể.

Tỷ lệ lỗi thường hữu ích hơn số lỗi tuyệt đối khi traffic biến động. Tuy nhiên, số lượng lỗi tuyệt đối vẫn có giá trị khi cần ước lượng số người hoặc giao dịch bị ảnh hưởng. Một tỷ lệ lỗi cao trên ba request có thể ít nghiêm trọng hơn một tỷ lệ nhỏ trên hàng triệu giao dịch; cần xem cả tỷ lệ lẫn quy mô.

### Latency — thời gian chờ

Latency nên đo tại ranh giới người dùng quan tâm. Với API đồng bộ, đó có thể là thời gian từ lúc nhận request đến lúc gửi response. Với luồng xử lý nền, đó có thể là thời gian từ lúc chấp nhận công việc đến lúc kết quả hoàn tất.

Cần phân biệt:

- Thời gian xử lý ở ứng dụng.
- Thời gian chờ trong hàng đợi hoặc connection pool.
- Thời gian gọi dependency.
- Thời gian đầu-cuối mà client quan sát được.

Nếu chỉ đo thời gian xử lý nội bộ, hệ thống có thể báo khỏe trong khi request đã chờ lâu ở gateway hoặc hàng đợi.

### Saturation — mức gần chạm giới hạn

Saturation cho biết tài nguyên hoặc thành phần đang tiến gần giới hạn. Các tín hiệu thường dùng gồm:

- CPU utilization và CPU throttling.
- Bộ nhớ khả dụng, áp lực bộ nhớ và tình trạng OOM.
- Độ dài hàng đợi, tuổi của phần tử cũ nhất và thời gian chờ.
- Mức sử dụng connection pool hoặc worker pool.
- I/O, giới hạn file descriptor hoặc giới hạn kết nối.

Saturation thường là tín hiệu sớm giúp dự báo sự cố. Nó trở thành cảnh báo có mức khẩn cấp cao khi có bằng chứng rằng giới hạn đang làm giảm success, tăng latency hoặc đe dọa luồng quan trọng. Ví dụ, queue depth tăng chưa chắc là sự cố nếu worker vẫn xử lý nhanh; nhưng tuổi tác vụ cũ nhất tăng liên tục và vượt thời hạn hoàn tất là dấu hiệu trực tiếp hơn về trải nghiệm.

## 4. Đo đúng ranh giới: client, service và dependency

Một dịch vụ có nhiều điểm quan sát. Mỗi điểm trả lời một câu hỏi khác nhau.

| Vị trí đo | Tín hiệu tiêu biểu | Điều có thể bỏ sót |
|---|---|---|
| Trình duyệt / ứng dụng | Thời gian tải, lỗi client, thao tác người dùng hoàn tất | Không phải lúc nào cũng xác định được thành phần backend gây lỗi |
| Synthetic monitoring | Kết quả một hành trình mô phỏng từ vị trí kiểm tra | Không đại diện mọi thiết bị, mạng và người dùng thật |
| API gateway / edge | Request rate, status, latency từ góc nhìn biên | Có thể chưa phản ánh kết quả xử lý nền sau response |
| Service | SLI theo endpoint, lỗi nghiệp vụ, thời gian xử lý | Có thể bỏ sót độ trễ ở client hoặc gateway |
| Dependency | Lỗi, latency, pool và giới hạn của hệ thống phụ thuộc | Một dependency chậm chưa chắc ảnh hưởng mọi hành trình |
| Business workflow | Tỷ lệ hoàn tất, trạng thái cuối, tuổi tác vụ | Cần instrumentation nghiệp vụ và định nghĩa trạng thái chính xác |

### Real User Monitoring và synthetic monitoring

**Real User Monitoring (RUM)** thu thập trải nghiệm từ phiên sử dụng thật. Nó giúp phát hiện khác biệt theo trình duyệt, thiết bị, phiên bản ứng dụng, khu vực hoặc chất lượng mạng. RUM hữu ích khi backend khỏe nhưng một nhóm người dùng vẫn gặp lỗi JavaScript, thời gian hiển thị chậm hoặc request thất bại do mạng.

**Synthetic monitoring** chủ động chạy một hành trình kiểm tra theo lịch hoặc từ nhiều vị trí. Nó giúp phát hiện mất khả năng truy cập ngay cả khi chưa có người dùng thật gửi request. Một synthetic check có thể đăng nhập bằng tài khoản kiểm thử, mở trang quan trọng và xác nhận thao tác hoàn tất. Tài khoản kiểm thử phải được giới hạn quyền, bảo vệ thông tin xác thực và không tạo giao dịch thật ngoài ý muốn.

Hai phương pháp bổ sung cho nhau. Synthetic kiểm tra có kiểm soát và dễ lặp lại; RUM phản ánh môi trường thực tế đa dạng. Không nên xem một probe ở một khu vực là bằng chứng mọi người dùng đều có trải nghiệm tốt.

### Tín hiệu trải nghiệm web

Với ứng dụng web, các chỉ số Web Vitals có thể bổ sung góc nhìn về trải nghiệm tải và tương tác:

- **LCP (Largest Contentful Paint):** thời gian phần nội dung lớn nhất trong vùng nhìn thấy được hiển thị.
- **INP (Interaction to Next Paint):** độ trễ phản hồi sau tương tác của người dùng.
- **CLS (Cumulative Layout Shift):** mức độ dịch chuyển bố cục bất ngờ trong quá trình tải.

Nên phân tích theo phân vị và phân nhóm phù hợp, chẳng hạn thiết bị, loại trang hoặc phiên bản phát hành. Các chỉ số này giúp đánh giá chất lượng frontend; chúng không thay thế SLI cho kết quả nghiệp vụ như hoàn tất thanh toán.

## 5. Tín hiệu cho tác vụ bất đồng bộ và dữ liệu

Không phải mọi thao tác đều kết thúc khi API trả response. Một API có thể chấp nhận tác vụ nhanh nhưng công việc thực tế vẫn đang chờ xử lý. Với queue, worker và pipeline dữ liệu, cần chọn tín hiệu gắn với thời hạn mà người dùng hoặc hệ thống phụ thuộc mong đợi.

Các tín hiệu hữu ích:

- **Completion ratio:** tỷ lệ tác vụ hoàn tất thành công trong tổng số tác vụ hợp lệ.
- **Queue age:** tuổi của tác vụ cũ nhất chưa được xử lý.
- **End-to-end completion time:** thời gian từ lúc nhận công việc đến lúc kết quả sẵn sàng.
- **Freshness:** độ mới của dữ liệu được hiển thị hoặc cung cấp cho hệ thống tiếp theo.
- **Backlog growth:** tốc độ công việc mới đến so với tốc độ xử lý.

Ví dụ: một pipeline đồng bộ dữ liệu có thể xử lý hàng nghìn bản ghi mỗi phút nhưng vẫn tụt lại phía sau nếu tốc độ đầu vào cao hơn tốc độ xử lý. Queue depth chỉ cho biết số lượng đang chờ; queue age cho biết người dùng phải chờ bao lâu. Nếu hợp đồng yêu cầu dữ liệu cập nhật trong vòng 10 phút, tuổi bản ghi mới nhất đã xử lý là tín hiệu gần với cam kết hơn.

Đối với tác vụ có thời hạn, có thể định nghĩa SLI là tỷ lệ tác vụ hoàn tất trước deadline. Cần xác định rõ cách xử lý retry, tác vụ bị hủy, tác vụ trùng và lỗi vĩnh viễn để phép đo không bị làm đẹp giả tạo bởi việc loại bỏ các công việc thất bại.

## 6. Chọn chiều phân tích đủ hữu ích

Một tín hiệu tổng hợp toàn dịch vụ có thể che giấu vấn đề cục bộ. Ví dụ, 99% request thành công toàn hệ thống vẫn có thể đi cùng với việc một vùng địa lý hoặc một endpoint quan trọng bị lỗi gần như hoàn toàn.

Các chiều phân tích có thể hữu ích:

- Dịch vụ, endpoint hoặc route template.
- Môi trường, cluster, region hoặc availability zone.
- Nền tảng client, phiên bản ứng dụng hoặc nhóm thiết bị.
- Loại thao tác nghiệp vụ hoặc nhóm dependency.

Chọn chiều dựa trên cách đội vận hành có thể hành động. Nếu đội có thể chuyển traffic giữa hai region, phân tách theo region có ích. Nếu không có cách phân biệt hoặc xử lý theo một nhãn, việc thêm nhãn đó có thể làm dashboard phức tạp mà không cải thiện phản ứng.

Tránh đưa user ID, session ID, email, URL tùy ý hoặc giá trị không giới hạn vào label metrics. Những nhãn có cardinality cao làm tăng chi phí lưu trữ và truy vấn, đồng thời có thể đưa dữ liệu cá nhân vào hệ thống telemetry. Nếu cần điều tra một request cụ thể, dùng trace ID hoặc correlation ID trong logs/traces có kiểm soát truy cập; không biến chúng thành nhãn metric.

## 7. Từ tín hiệu đến cảnh báo có ý nghĩa

Không phải mọi SLI đều cần một cảnh báo độc lập. Hãy chọn cảnh báo khi tín hiệu cho thấy có ảnh hưởng hoặc nguy cơ cần hành động trong một khoảng thời gian xác định.

Một quy trình thực tế:

1. Chọn hành vi quan trọng và xác định điều kiện thành công.
2. Chọn SLI phản ánh trực tiếp hành vi đó, cùng nguồn dữ liệu đáng tin cậy.
3. Xác định SLO, cửa sổ đo và mức suy giảm cần phản ứng.
4. Kiểm tra phân phối bình thường, lưu lượng tối thiểu, mùa vụ và các trường hợp không có dữ liệu.
5. Chọn tín hiệu bổ trợ giúp khoanh vùng nguyên nhân, như saturation hoặc dependency latency.
6. Xác định đội sở hữu, severity, hành động ban đầu và runbook.
7. Kiểm thử với dữ liệu bình thường, dữ liệu bất thường, lưu lượng thấp và tình trạng mất telemetry.

Ví dụ, với checkout, một thiết kế có thể gồm:

| Mục đích | SLI hoặc tín hiệu | Vai trò trong cảnh báo |
|---|---|---|
| Phát hiện người dùng không thanh toán được | Tỷ lệ giao dịch checkout thành công | Tín hiệu triệu chứng chính |
| Phát hiện người dùng phải chờ lâu | p95 thời gian hoàn tất checkout | Tín hiệu triệu chứng chính |
| Phát hiện công việc xử lý bị trễ | Tuổi tác vụ thanh toán cũ nhất | Tín hiệu hoàn tất bất đồng bộ |
| Khoanh vùng nguyên nhân | Latency và lỗi của payment provider | Tín hiệu chẩn đoán |
| Dự báo nguy cơ quá tải | Queue age, worker utilization | Tín hiệu sớm |

Khi tỷ lệ giao dịch thành công giảm, người trực cần biết có bao nhiêu giao dịch bị ảnh hưởng, luồng nào bị ảnh hưởng và bắt đầu kiểm tra ở đâu. Tín hiệu latency của payment provider và queue age có thể giúp khoanh vùng. Cảnh báo nên ưu tiên biểu hiện người dùng đang gặp; các tín hiệu nội bộ cung cấp bằng chứng và hướng điều tra.

### Tách cảnh báo triệu chứng và tín hiệu chẩn đoán

Cảnh báo triệu chứng dựa trên điều người dùng trải nghiệm, ví dụ tỷ lệ yêu cầu thành công giảm hoặc thời gian hoàn tất vượt SLO. Nó phù hợp để kích hoạt phản ứng sự cố.

Tín hiệu chẩn đoán giúp giải thích vì sao, ví dụ CPU throttling, pool kết nối cạn hoặc dependency chậm. Chúng thường xuất hiện trong dashboard và runbook; có thể trở thành cảnh báo riêng khi chúng dự báo rõ ràng một sự cố sắp xảy ra và có hành động phòng ngừa cụ thể.

Nếu chỉ cảnh báo theo nguyên nhân, có thể bỏ sót sự cố mà nguyên nhân chưa được mô hình hóa. Nếu chỉ cảnh báo theo triệu chứng, người trực có thể mất nhiều thời gian khoanh vùng. Một thiết kế tốt kết hợp cả hai nhưng giữ rõ vai trò của từng tín hiệu.

## 8. Các sai lầm thường gặp khi chọn tín hiệu

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ cảnh báo CPU hoặc memory | Có thể đánh thức người trực khi người dùng vẫn bình thường; bỏ sót lỗi nghiệp vụ | Dùng SLI người dùng làm tín hiệu chính, tài nguyên làm tín hiệu hỗ trợ |
| Chỉ dùng HTTP 5xx | Bỏ sót timeout, lỗi nghiệp vụ, kết quả sai hoặc xử lý nền thất bại | Định nghĩa success theo hợp đồng nghiệp vụ và đo completion |
| Chỉ dùng latency trung bình | Che giấu nhóm request chậm | Theo dõi p95/p99 và histogram phù hợp |
| Gộp mọi endpoint vào một số đo | Endpoint quan trọng có thể lỗi trong khi endpoint khác vẫn tốt | Phân tách route hoặc hành trình quan trọng với cardinality được kiểm soát |
| Bỏ qua lưu lượng thấp | Một vài request làm tỷ lệ dao động mạnh | Đặt điều kiện số mẫu tối thiểu hoặc dùng synthetic checks |
| Xem không có dữ liệu là bình thường | Pipeline telemetry lỗi nhưng không ai biết | Có tín hiệu riêng cho scrape failure, missing heartbeat hoặc probe không chạy |
| Chỉ đo response của API | Bỏ sót kết quả bất đồng bộ không hoàn tất | Đo thời gian và tỷ lệ hoàn tất đầu-cuối |
| Gắn quá nhiều label | Cardinality và chi phí tăng, truy vấn khó vận hành | Chỉ giữ các chiều có giá trị điều tra và hành động |

Một cảnh báo không nên dựa trên dữ liệu có chất lượng không rõ ràng. Khi instrumentation thay đổi, metric bị reset, label bị đổi hoặc sampling làm mất tính đại diện, cần kiểm tra lại SLI trước khi dùng nó làm căn cứ cho SLO.

## 9. Phiếu đặc tả tín hiệu trước khi triển khai

Trước khi tạo rule, ghi lại đặc tả ngắn cho từng tín hiệu. Ví dụ với SLI tỷ lệ thanh toán thành công:

| Trường | Nội dung mẫu |
|---|---|
| Hành vi cần bảo vệ | Người dùng hoàn tất thanh toán cho đơn hợp lệ |
| SLI | Tỷ lệ giao dịch có kết quả thành công cuối cùng |
| Định nghĩa good event | Giao dịch được xác nhận thành công theo trạng thái nghiệp vụ |
| Định nghĩa bad event | Giao dịch thất bại do dịch vụ, timeout hoặc không hoàn tất trong thời hạn |
| Mẫu số | Tất cả giao dịch thanh toán đủ điều kiện trong cửa sổ |
| Nguồn dữ liệu | Event nghiệp vụ đã chuẩn hóa và metrics tổng hợp |
| Phân nhóm | Dịch vụ, phương thức thanh toán, region nếu có thể hành động |
| SLO | Mục tiêu do chủ dịch vụ và bên liên quan thống nhất |
| Cảnh báo | Burn rate hoặc mức suy giảm đủ lớn trong cửa sổ phù hợp |
| Chủ sở hữu | Đội vận hành dịch vụ thanh toán |
| Runbook | Kiểm tra tỷ lệ thất bại, dependency, queue và trạng thái giao dịch |

Đặc tả này giúp nhóm phát triển, vận hành và chủ sản phẩm hiểu cùng một định nghĩa. Nó cũng giúp review xem metric có thực sự đo chất lượng người dùng nhận được hay chỉ đo một bước nội bộ thuận tiện để thu thập.

## 10. Kiểm chứng tín hiệu trước khi tin cậy

Sau khi instrument và tạo SLI, hãy xác minh bằng những tình huống có thể dự đoán kết quả:

- Một request thành công có làm tăng good event đúng một lần không?
- Một request timeout hoặc bị ngắt kết nối có được tính là bad event không?
- Retry có làm đếm trùng request hoặc che giấu lỗi ban đầu không?
- Tác vụ bất đồng bộ được chấp nhận nhưng không hoàn tất có bị phát hiện không?
- Khi traffic bằng không, SLI và cảnh báo biểu hiện như thế nào?
- Khi một region hoặc route gặp lỗi, phép tổng hợp có làm mất dấu vấn đề không?
- Khi telemetry ngừng gửi, hệ thống có phân biệt được mất dữ liệu với dịch vụ khỏe mạnh không?

So sánh metric với logs, traces, event nghiệp vụ và kiểm tra tổng hợp để xác nhận phép đo. Trong thử nghiệm, tạo cả trường hợp tốt và xấu có kiểm soát, sau đó đối chiếu số lượng sự kiện kỳ vọng với số đo thu được. Nếu không thể giải thích cách SLI thay đổi theo từng tình huống, chưa nên dùng nó làm căn cứ tự động cho page.

Một tín hiệu đáng tin cậy cần được duy trì khi hệ thống thay đổi. Khi thêm endpoint, thay đổi luồng nghiệp vụ, chuyển dependency hoặc phát hành client mới, hãy xem lại định nghĩa success, ranh giới đo, nhãn và baseline. Chủ sở hữu SLI cần chịu trách nhiệm về tính đúng đắn của phép đo, còn đội vận hành cần chịu trách nhiệm kiểm tra nó vẫn tạo ra cảnh báo có thể hành động.

Chọn tín hiệu phản ánh trải nghiệm người dùng là bước nền tảng để xây dựng chiến lược cảnh báo. Khi hành vi cần bảo vệ, SLI, nguồn telemetry, chiều phân tích và cách kiểm chứng được định nghĩa rõ, đội ngũ có thể phát hiện sự cố theo tác động thực tế, dùng tín hiệu nội bộ để khoanh vùng và bảo vệ SLO một cách nhất quán.
