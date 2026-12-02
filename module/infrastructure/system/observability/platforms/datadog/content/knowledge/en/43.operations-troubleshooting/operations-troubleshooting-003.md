# Điều tra metrics thiếu, sai đơn vị, sai tag hoặc ghi trùng

Một biểu đồ không có dữ liệu chưa đủ để kết luận ứng dụng không tạo metric. Một đường tăng gấp đôi cũng chưa đủ để kết luận hệ thống xử lý gấp đôi công việc. Kết quả trong Datadog phụ thuộc vào nguồn đo, đường gửi, kiểu metric, các dimension nhận diện series và cách truy vấn.

Khi vận hành hạ tầng và ứng dụng, cần giải thích được cả đường đi lẫn ý nghĩa của số liệu. Nếu chưa rõ hai điều đó, quyết định về cảnh báo, mở rộng tài nguyên hoặc giảm chi phí thu thập có thể dựa trên dữ liệu sai.

Bài học xây dựng quy trình điều tra bốn nhóm biểu hiện: metric thiếu, đơn vị hoặc giá trị sai, tag sai và ghi trùng. Các lệnh là ví dụ cho môi trường phù hợp, không phải danh sách phải chạy trên mọi hệ thống.

## 1. Mô tả kỳ vọng trước khi tìm nguyên nhân

Thay câu “metric không đúng” bằng một mô tả có thể kiểm tra:

- Tên metric chính xác và đường gửi dự kiến.
- Organization và Datadog site đang kiểm tra.
- Phạm vi host, container, service hoặc môi trường.
- Khoảng thời gian, múi giờ và thời điểm cuối còn đúng.
- Giá trị hoặc nhịp gửi mong đợi, cùng nguồn đối chứng.
- Query đang dùng: filter, group, function và rollup.
- Thay đổi gần thời điểm bắt đầu lỗi.

Ví dụ:

```text
Metric: shop.queue.depth
Nguồn: tiến trình đọc queue, gửi qua DogStatsD
Ý nghĩa: số item đang chờ, không phải tổng job đã xử lý
Kỳ vọng: khoảng 5–20 item trong giai đoạn kiểm tra
Scope: env:lab, service:queue-worker
Hiện tượng: query không filter có dữ liệu, dashboard không có
Thời điểm bắt đầu: sau deploy cấu hình tag mới
Đối chứng: bộ đếm queue tại nguồn trong cùng cửa sổ
```

Mô tả này giúp ưu tiên kiểm tra query và tag trước khi kiểm tra lại toàn bộ đường mạng.

Với ghi trùng, cần nói rõ đối tượng bị trùng: cùng event được đếm hai lần, endpoint bị scrape hai tuyến, hay một tài nguyên xuất hiện dưới hai identity. Các tình huống ấy cần bằng chứng khác nhau.

## 2. Vẽ đường đi thực tế của metric

Một số đường thường gặp:

```text
Ứng dụng → DogStatsD → Agent hoặc Agent Data Plane → intake → query
Endpoint metrics → Agent check → forwarder → intake → query
Ứng dụng → OpenTelemetry SDK → Collector/exporter → intake → query
Hệ thống riêng → Metrics HTTP API → intake → query
```

Không phải metric nào cũng qua Agent cục bộ. Agent khỏe không chứng minh request HTTP do ứng dụng gửi trực tiếp đã thành công. Metric sinh từ logs hoặc spans trong Datadog cũng cần bắt đầu điều tra tại nguồn sinh và cấu hình liên quan.

Đánh dấu ba điểm cần bằng chứng:

1. Nguồn đã tạo giá trị gì?
2. Collector hoặc exporter đã nhận và xử lý gì?
3. Query đang đọc tập dữ liệu nào?

Khoảng giữa hai điểm chưa được chứng minh là nơi kiểm tra tiếp. Giữ nguyên những lớp khác trong lúc thử một giả thuyết để có thể giải thích kết quả.

## 3. Phân loại nhanh hiện tượng

| Biểu hiện | Kiểm tra đầu tiên | Giả thuyết ưu tiên |
| --- | --- | --- |
| Không thấy metric ở query nào | Tên, site/org, thời gian và nguồn | Chưa phát, sai đích hoặc đường gửi lỗi |
| Bỏ filter thì có dữ liệu | Tag thực nhận so với filter | Tag đổi, thiếu tag hoặc scope sai |
| Một host/container bị thiếu | So với một nguồn khỏe | Cấu hình, quyền hoặc kết nối cục bộ |
| Giá trị nhỏ hơn kỳ vọng | Type, interval và timestamp | Count/rate, va chạm series hoặc mất một phần |
| Lệch 100 hoặc 1.000 lần | Giá trị thô và đơn vị | Fraction/percent, second/millisecond |
| Tổng tăng sau khi thêm collector | Liệt kê tuyến và identity | Thu thập hai lần |
| Zoom biểu đồ làm số thay đổi | Rollup và function | Đang so các bucket khác nhau |
| Chỉ dashboard hoặc monitor sai | Query đối chứng độc lập | Template variable, công thức hoặc cửa sổ |

Đây là thứ tự điều tra, không phải kết luận. Một metric có thể vừa thiếu tag vừa bị thu thập hai lần.

## 4. Kiểm tra query trước khi sửa đường thu thập

Trong Metrics Explorer, chọn đúng tên và khoảng thời gian bao phủ lúc nguồn gửi. Bắt đầu với query đơn giản:

```text
avg:shop.queue.depth{*}
```

Sau đó thêm từng điều kiện:

```text
avg:shop.queue.depth{env:lab}
avg:shop.queue.depth{env:lab,service:queue-worker}
avg:shop.queue.depth{env:lab,service:queue-worker} by {host}
```

Metric và tag ở đây là ví dụ giả định đã được xác minh tại nguồn. Chọn aggregator theo ý nghĩa khi phân tích giá trị. Dùng average để tìm sự hiện diện không tự xác định được tổng queue của hệ thống.

Trình query của Datadog có thông tin type, unit, interval và tags. Filter, tổng hợp theo thời gian, tổng hợp theo không gian và function là các phần riêng của query. [Querying](https://docs.datadoghq.com/dashboards/querying/)

Nếu query tối giản có dữ liệu mà dashboard không có, xem:

- Template variable đang chọn giá trị nào.
- Filter loại trừ có loại nhầm nguồn không.
- Group có dùng dimension thực sự tồn tại không.
- Công thức có query thành phần thiếu hoặc mẫu số bằng không không.
- Cửa sổ có quá ngắn so với nhịp gửi không.
- Widget đang hiển thị giá trị của khoảng nào.
- Có interpolation hoặc phép điền dữ liệu làm che khoảng trống không.

Giữ query lỗi và query đối chứng trong cùng cửa sổ. Không sửa nhiều điều kiện đồng thời chỉ để dữ liệu xuất hiện.

## 5. Kiểm tra thời gian, lịch gửi và freshness

Job chạy mỗi giờ có thể không có điểm trong cửa sổ năm phút. Gauge chỉ phát khi trạng thái đổi có nhịp khác gauge phát định kỳ. Trước khi gọi là thiếu, xác định hợp đồng phát sinh của nguồn.

Phân biệt ba thời điểm:

| Thời điểm | Ý nghĩa |
| --- | --- |
| Đo | Khi trạng thái hoặc sự kiện được quan sát |
| Gửi | Khi client/exporter chuyển dữ liệu |
| Nhìn thấy | Khi query đọc được dữ liệu phù hợp |

Chênh lệch có thể đến từ buffer, lịch scrape, flush, retry hoặc nguồn ngoài cập nhật trễ. Không áp một thời gian chờ cố định cho mọi integration.

Với payload chứa timestamp, kiểm tra schema của đúng endpoint. Unix seconds và milliseconds khác nhau; giao thức khác còn có cách biểu diễn riêng. Không cắt chữ số timestamp trước khi hiểu schema.

Đối chiếu đồng hồ nguồn với UTC. Múi giờ hiển thị không sửa timestamp sai trong payload. Mở rộng query quanh thời điểm đo để phân biệt tới trễ với chưa tới.

Không thay khoảng trống thành số không chỉ để biểu đồ liên tục. “Không có event” và “không nhận được báo cáo” là hai trạng thái khác nhau. Chỉ xử lý thiếu như không khi hợp đồng nguồn và sức khỏe đường báo cáo cho phép.

## 6. Xác minh giá trị tại nguồn

Lấy một phép đo cụ thể:

```text
Tên: shop.queue.depth
Giá trị: 7
Đơn vị: item
Loại quan sát: trạng thái hiện tại
Tag: env:lab, service:queue-worker
Thời điểm: một thời điểm UTC đã ghi lại
Đường gửi: DogStatsD tại địa chỉ đã cấu hình
```

Nếu chưa tạo được giá trị này, điều tra instrumentation hoặc integration: nhánh code chưa chạy, tính năng bị tắt, quyền đọc thiếu, endpoint đổi, xác thực lỗi hoặc đầu vào không hợp lệ.

Log “metrics client initialized” không chứng minh metric đã được phát. Request ứng dụng thành công cũng không chứng minh instrumentation đã chạy. Cần bằng chứng gần điểm đo: output check, bộ đếm tại nguồn hoặc telemetry của exporter.

Với lỗi chỉ ở một instance, so với instance khỏe có phiên bản và cấu hình mong đợi tương đương. Khác biệt identity, biến môi trường và endpoint thường giúp thu hẹp nhanh hơn restart toàn bộ.

## 7. Đọc Agent status và cấu hình runtime

Trên Linux có Agent cài theo cách hỗ trợ các lệnh sau:

```shell
sudo datadog-agent status
sudo datadog-agent configcheck
sudo datadog-agent hostname
```

Status cho biết Agent và integration; configcheck hiển thị cấu hình đã resolve; hostname cho biết identity Agent dùng. Kiểm tra tùy chọn với help của binary đang cài. [Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/)

Chỉ trích phần output cần thiết và loại thông tin xác thực trước khi chia sẻ. Cấu hình runtime có thể được sinh từ Autodiscovery hoặc cơ chế triển khai; file nhìn thấy chưa chắc là nguồn đang có hiệu lực.

Agent status có các phần Running Checks, config errors, clocks, hostname, forwarder và DogStatsD, tùy phiên bản. Metric Samples cung cấp bằng chứng tại check; Success, Errors, RetryQueueSize và Dropped giúp đánh giá hoạt động gửi. [Agent Status Page](https://docs.datadoghq.com/agent/configuration/agent-status-page/)

Đọc theo câu hỏi:

1. Check cần thiết có được nạp và chạy không?
2. Instance đúng endpoint có xuất hiện không?
3. Lần chạy gần nhất có lấy được sample không?
4. Forwarder gửi được hay đang retry/drop?
5. Hostname có đúng nguồn đang tìm không?
6. Đồng hồ, site và endpoint có phù hợp không?

Agent hoạt động không đồng nghĩa mọi check đều hoạt động. Một số transaction gửi thành công cũng chưa chứng minh metric đang lỗi nằm trong số đó. Theo dõi cùng cửa sổ và đúng đường dữ liệu.

## 8. Chạy check mục tiêu khi cần

Chọn tên check từ tài liệu integration. Ví dụ Linux:

```shell
sudo -u dd-agent datadog-agent check <CHECK_NAME>
```

Ví dụ PowerShell trên Windows với Agent hỗ trợ đường dẫn này, dùng quyền phù hợp:

```powershell
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" check <CHECK_NAME>
```

Tài liệu có tùy chọn --check-rate khi cần kiểm tra rate metrics. Lệnh check thực hiện thu thập, vì vậy xem xét tác động lên endpoint có giới hạn truy cập. [Troubleshoot an Agent Check](https://docs.datadoghq.com/agent/troubleshooting/agent_check_status/)

Đối chiếu output: tên metric, tag, giá trị, instance và lỗi. Nếu endpoint đọc được nhưng metric mục tiêu không có, xem mapping, danh sách được thu thập và điều kiện metric xuất hiện.

Đọc được một metric của endpoint không chứng minh đã đọc được tất cả. Nếu file cấu hình khác configcheck, tìm đúng nguồn cấu hình trước khi sửa. Không restart Agent để thay cho việc hiểu cấu hình nào có hiệu lực.

## 9. Điều tra DogStatsD theo từng chặng

DogStatsD hỗ trợ UDP và Unix domain socket. Cổng UDP mặc định của Agent tiêu chuẩn là 8125; client phải khớp địa chỉ và cổng đã cấu hình. UDP không chờ phản hồi xác nhận từ DogStatsD. [DogStatsD](https://docs.datadoghq.com/extend/dogstatsd/)

| Chặng | Bằng chứng | Chưa chứng minh được |
| --- | --- | --- |
| Code gọi client | Nhánh đo chạy, giá trị hợp lệ | Buffer đã được gửi |
| Client gửi packet | Telemetry gửi tại client | Listener đã nhận |
| Listener nhận | Bộ đếm nhận tăng | Packet parse thành metric |
| Metric được xử lý | Sample hoặc tên tại collector | Backend đã nhận |
| Pipeline gửi lên | Kết quả gửi liên quan | Query đúng scope |

Trong container, loopback thường thuộc network namespace của ứng dụng. Không mặc định 127.0.0.1 là Agent trên node. Kiểm tra topology thực tế: sidecar, host IP, service, socket mount hoặc tuyến đã thiết kế.

Nếu packet không tới, kiểm tra địa chỉ, nhầm UDP/TCP, port mapping, routing và chính sách mạng. Với socket, kiểm tra đường mount và quyền của tiến trình. Không mở listener rộng hơn topology cần thiết chỉ để thử.

Nếu listener nhận nhưng parse lỗi, kiểm tra payload và type. Nếu chỉ mất ở tải cao, xem client buffer, hàng đợi và drop ở từng chặng. Tăng mọi buffer cùng lúc không chỉ ra điểm nghẽn và có thể tăng tài nguyên sử dụng.

Khi Agent Data Plane được bật, nó xử lý DogStatsD thay main Agent, còn checks vẫn ở main Agent. ADP có status/log riêng; một số bộ đếm DogStatsD cũ ở main Agent có thể bằng không. Dùng công cụ tương ứng chế độ đang chạy. [Agent Data Plane](https://docs.datadoghq.com/agent/configuration/agent-data-plane/)

Ghi phiên bản và kiến trúc vào hồ sơ. Một lệnh debug của kiến trúc khác trả rỗng không đủ chứng minh mất metric.

## 10. Dùng probe có phạm vi nhỏ

Nếu môi trường lab đã xác nhận listener UDP ở loopback, có thể gửi gauge thử. Dùng tên riêng và tag hữu hạn.

DogStatsD datagram có tên, giá trị, type và tags; g là gauge, phần tags bắt đầu bằng |#. [Datagram Format](https://docs.datadoghq.com/extend/dogstatsd/datagram_shell/)

```powershell
$probeClient = [System.Net.Sockets.UdpClient]::new()
try {
    $probeClient.Connect('127.0.0.1', 8125)
    foreach ($probeValue in @(7, 8, 9)) {
        $probeMessage = "lab.metric_path_probe:$probeValue|g|#env:lab,service:metric-check"
        $probeBytes = [System.Text.Encoding]::UTF8.GetBytes($probeMessage)
        [void]$probeClient.Send($probeBytes, $probeBytes.Length)
        Start-Sleep -Seconds 12
    }
}
finally {
    $probeClient.Dispose()
}
```

Đây là ví dụ cho người học, không phải yêu cầu phát dữ liệu vào production. Thay endpoint theo cấu hình đã xác minh.

Tìm lab.metric_path_probe trong đúng organization, ban đầu không filter rồi thêm env:lab và service:metric-check. Ghi thời điểm chạy và dành thời gian cho pipeline.

Ba lần gửi không bảo đảm có đúng ba điểm nguyên vẹn trên mọi biểu đồ vì còn aggregation và rollup. Probe nhằm tìm chặng hoạt động, không đo tỷ lệ mất packet của tải production.

Probe hiện chỉ chứng minh đường thử hoạt động trong phạm vi đó. Nếu metric ứng dụng vẫn thiếu, so network namespace, payload, client và cấu hình của ứng dụng.

## 11. Với HTTP và OTLP, kiểm tra đúng pipeline

Thu thập mã phản hồi, thời điểm, endpoint và thông tin lỗi có liên quan. Không ghi API key vào hồ sơ. Log “export completed” chưa đủ nếu thư viện vẫn có đường báo retry hoặc drop riêng.

Kiểm tra site/org, endpoint của đúng giao thức, nguồn xác thực, schema, type, interval, timestamp và dimensions. Xem processor có lọc, đổi tên, chuyển đơn vị hoặc bỏ dữ liệu không. Liệt kê exporter để tìm đường gửi trùng.

Không áp schema HTTP Metrics API cho OTLP, hoặc giả định header và timestamp giống nhau. Đọc lỗi theo đúng endpoint.

Với OTLP cumulative, trạng thái giữa các điểm liên tiếp có ý nghĩa. Datadog lưu ý các điểm cùng series cần đi qua cùng Agent/exporter khi xử lý cumulative; điểm đầu sau restart có thể thiếu nếu chưa xác định được điểm bắt đầu. [OTLP Delta Temporality](https://docs.datadoghq.com/opentelemetry/guide/otlp_delta_temporality/)

Nếu thiếu điểm sau mỗi restart hoặc sau khi phân phối qua nhiều Collector, kiểm tra temporality và định tuyến trước khi tăng timeout. Không đổi mọi instrument sang delta bằng một quy tắc chung; kiểm tra hỗ trợ của SDK và đường nhập cụ thể.

## 12. Phân biệt type, unit và aggregation

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Type | Diễn giải và tổng hợp số đo thế nào? | Gauge, count, rate, distribution |
| Unit | Giá trị biểu diễn đại lượng gì? | Byte, second, item |
| Aggregation | Gom nguồn hoặc thời điểm thế nào? | Sum theo nguồn, average theo thời gian |

Datadog phân biệt gauge là trạng thái, count là lượng trong khoảng và rate chuẩn hóa theo giây. Histogram tổng hợp phía Agent, distribution phục vụ phân bố toàn tập phân tán. Type gửi và type trong ứng dụng có thể khác; đổi type trong metadata có thể ảnh hưởng biểu đồ và monitor hiện có. [Metric Types](https://docs.datadoghq.com/metrics/types/)

Không sửa type dùng chung chỉ để làm một biểu đồ hợp mắt. Xác định hợp đồng nguồn trước:

- Đây là trạng thái hay số event?
- Nguồn gửi phần tăng hay tổng tích lũy từ khi khởi động?
- Các instance đo phần độc lập hay cùng tài nguyên?
- Nguồn đã chuẩn hóa theo thời gian chưa?
- Đang xem phân bố toàn bộ hay thống kê cục bộ?

Tên có chữ requests không bảo đảm đơn vị là request. Nó có thể đang thể hiện request/giây hoặc số lần thử, khác số giao dịch thành công.

## 13. Count và rate: nhỏ hơn có thể đang đúng

DogStatsD count được lưu dạng rate sau chuẩn hóa theo flush interval, nên có thể có số thập phân. [Metric Submission: DogStatsD](https://docs.datadoghq.com/metrics/custom_metrics/dogstatsd_metrics_submission/)

Ví dụ giả định một cửa sổ 10 giây có 60 event:

```text
Lượng trong khoảng = 60 event
Tốc độ trung bình = 60 / 10 = 6 event/giây
```

Thấy khoảng 6 trên biểu đồ tốc độ không chứng minh mất 54 event. Ngược lại, nguồn đã tính 6 event/giây nhưng gửi như 6 event trong cả khoảng sẽ tạo lỗi khác.

Datadog có as_count() và as_rate() để đổi cách biểu diễn phù hợp. Count phụ thuộc rollup; modifier cũng ảnh hưởng aggregation và interpolation. [Metric Type Modifiers](https://docs.datadoghq.com/metrics/custom_metrics/type_modifiers/)

Ví dụ sau chỉ dùng khi đã xác minh type và ngữ nghĩa:

```text
sum:shop.orders.accepted{env:lab}.as_count()
```

Đọc mỗi điểm theo bucket đang dùng. Zoom cửa sổ có thể làm bucket đổi, nên số event trên mỗi điểm có thể đổi.

Đối chiếu count với bộ đếm nghiệp vụ trong cùng cửa sổ hoàn chỉnh và scope. Số lần thử xử lý, số request HTTP và số đơn hàng thành công không nhất thiết bằng nhau.

## 14. Điều tra sai đơn vị từ số thô

Metric unit trong Datadog hỗ trợ hiển thị độ lớn và đơn vị. Khi không đặt unit, k, M, G có thể chỉ là ký hiệu độ lớn. Có thể xem và chỉnh unit trong metadata của metric. [Metric Units](https://docs.datadoghq.com/metrics/units/)

Kiểm tra bốn lớp:

```text
Giá trị tại nguồn → chuyển đổi instrumentation/exporter
→ unit metadata → công thức và cách hiển thị widget
```

Một phép đo 250 milliseconds có thể được gửi là 250 millisecond hoặc 0,25 second, miễn hợp đồng nhất quán. Nếu nguồn gửi 250 nhưng consumer coi là second, tiêu đề widget “ms” không sửa được ngữ nghĩa của các monitor khác.

| Nhầm lẫn | Quan hệ để kiểm tra |
| --- | --- |
| Second/millisecond | 1 second = 1.000 milliseconds |
| Byte/bit | 1 byte = 8 bits |
| Fraction/percent | 0,25 tương ứng 25% |
| Theo giây/theo phút | Tốc độ ổn định 1/giây tương ứng 60/phút |
| GB/GiB | Quy ước thập phân và nhị phân khác nhau |

Hệ số là đầu mối; lệch 1.000 lần cũng có thể do interval hoặc aggregation.

Lấy một phép đo đối chứng, tìm số thô đã gửi, theo mọi phép chuyển đổi và chọn unit chuẩn. Sửa đúng lớp rồi kiểm tra dashboard, monitor và báo cáo liên quan. Ghi thời điểm chuyển đổi và cách đọc lịch sử.

Nếu tên cũ có đơn vị trái với hợp đồng mới, đánh giá một tên mới và kế hoạch chuyển consumer. Tránh để cùng tên mang hai nghĩa mà người dùng không biết.

## 15. Điều tra tag thực nhận

Tag phải kiểm tra ở đầu nhận, không chỉ trong manifest. Datadog chuẩn hóa metric tags về chữ thường; Agent có thể tập hợp nhiều giá trị cùng key từ các nguồn cấu hình thay vì một giá trị thắng tuyệt đối. [Getting Started with Tags](https://docs.datadoghq.com/getting_started/tagging/)

| Key | Mong đợi | Thực nhận minh họa | Nguồn cần kiểm tra |
| --- | --- | --- | --- |
| env | prod | production | Cấu hình deploy |
| service | checkout | checkout và shared-host | Client và tag host |
| region | ap-southeast-1 | Thiếu | Mapping/enrichment |
| version | Bản đang chạy | Bản cũ | Runtime và rollout |

Các metric không tự có cùng bộ tag chỉ vì nằm trong cùng hệ thống. Logs có service không chứng minh metric có service theo cùng cách.

Quy trình:

1. Xem metric không filter trong cửa sổ có điểm.
2. Xem tag của nguồn đang lỗi.
3. Thêm lại từng filter.
4. Tìm điều kiện làm dữ liệu biến mất.
5. Truy nguồn cấu hình tạo key/value đó.
6. Kiểm tra consumer dùng giá trị cũ trước khi chuẩn hóa.

env:prod và env:production có thể cùng ý định với con người nhưng vẫn khác giá trị trong query. Một lần đổi tag có thể làm monitor no-data trong khi metric vẫn tới đều.

## 16. Kiểm tra kế thừa, origin và tag indexing

Tag có thể đến từ client, container, host hoặc enrichment. Nếu một container thiếu tag còn container khác có, so đường đi: origin có được nhận diện không, metadata có sẵn không và cấu hình có áp vào workload không?

Với một key nhiều giá trị, tìm từng nguồn đã đặt key. Ví dụ host dùng service:shared-host còn ứng dụng dùng service:checkout. Thêm giá trị mới không chắc xóa giá trị cũ. Thống nhất key mô tả hạ tầng và key mô tả ứng dụng.

Metrics without Limits có thể giới hạn tag còn query được. Tag không được index có thể vẫn được gửi nhưng không còn là dimension truy vấn tương ứng. [Metrics without Limits](https://docs.datadoghq.com/metrics/metrics-without-limits/)

Do đó, payload có tag nhưng không group được có thể do tag chưa tới như kỳ vọng hoặc do cấu hình indexing. Xác minh đúng nhánh trước khi sửa.

Không bật lại tất cả tag chỉ để thử. Xác định dimension cần thiết, consumer phụ thuộc và tác động usage. Định danh từng request hoặc người dùng không phải cách sửa mặc định cho lỗi identity.

## 17. Phân biệt thu thập trùng với va chạm series

Mô tả identity đang điều tra bằng:

```text
Tên metric + identity nguồn/resource/host có liên quan
+ dimensions thực tế + nguồn telemetry/đường nhập nếu áp dụng
```

Sau đó theo dõi các điểm theo thời gian. Hai dòng cùng tên metric chưa đủ nói trùng.

Datadog lưu ý điểm cùng timestamp trong cùng series có thể ghi đè theo điểm đến sau. OTLP Metrics Intake mô tả rõ trường hợp cùng timestamp theo giây và cùng dimensions chỉ giữ điểm cuối. [Metrics](https://docs.datadoghq.com/metrics/), [OTLP Metrics Intake](https://docs.datadoghq.com/opentelemetry/setup/otlp_ingest/metrics/)

| Tình huống | Kết quả có thể thấy | Điều tra |
| --- | --- | --- |
| Hai tuyến đo cùng đối tượng dưới hai identity | Tổng tăng | Group và liệt kê tuyến |
| Hai nguồn độc lập bị ép cùng identity/timestamp | Một số giá trị mất hoặc bị thay | Kiểm tra identity và payload gốc |
| Event vào bộ cộng hai lần trước khi gửi | Count/rate cao | Kiểm tra instrumentation và collector |
| Cộng các gauge đo lại cùng tài nguyên | Tổng cao hơn thực tế | Kiểm tra đối tượng và aggregator |

Không dựa vào ghi đè để coi retry hoặc hai collector là an toàn; đây không phải hợp đồng deduplication cho mọi đường gửi.

Không thêm tag ngẫu nhiên mỗi điểm để né va chạm. Phân biệt nguồn bằng identity có ý nghĩa hoặc gom các quan sát đúng cách trước khi gửi. Giữ dimension hữu hạn theo mô hình cần đo.

## 18. Lập bản đồ tuyến nghi trùng

Các cặp cần xem xét:

- Integration và OpenMetrics cùng đọc một endpoint.
- Cấu hình static và cấu hình tự phát hiện cùng nhắm một nguồn.
- Host Agent và collector workload cùng đo tài nguyên dùng chung.
- Hai Collector nhận cùng dữ liệu rồi export cùng đích.
- SDK và code thủ công cùng đếm một sự kiện.
- Metric sinh từ logs/spans trùng ngữ nghĩa metric ứng dụng.
- Scrape toàn cluster được thực hiện ở nhiều nơi ngoài dự kiến.

Đây là giả thuyết. Một số cơ chế có thể tránh trùng trong phạm vi nhất định; xác minh cấu hình runtime và phiên bản thực tế.

Với mỗi tuyến, ghi nguồn quan sát, đối tượng đo, collector, cơ chế phát hiện cấu hình, check/receiver, exporter, đích, tên metric, identity/tag, nhịp thu thập và owner.

Không chỉ đếm file: một file có thể sinh nhiều instance; nhiều file chưa chắc đều được nạp. So configcheck, status và tập series thực nhận.

Nếu cần thử bỏ một tuyến, chọn phạm vi nhỏ có owner, giữ tuyến còn lại và có cách khôi phục. Không dừng toàn Agent vì một metric nghi trùng. Một thay đổi tốt phải chứng minh giảm phần đo dư mà vẫn giữ độ bao phủ cần thiết.

## 19. Cộng sai không luôn là gửi trùng

Hai worker cùng đọc queue chung, mỗi worker báo depth 20. Cộng thành 40 không tạo thêm item. Nếu hai worker sở hữu hai queue độc lập, tổng 40 lại có thể đúng.

Câu hỏi quyết định là: “Mỗi series đo một phần độc lập hay đo lại cùng một phần?”

Với count, nếu nguồn đối chứng có 100 lần nhận việc nhưng hai nhánh instrumentation đều cộng cùng 100 lần, kết quả 200 là ghi hai lần trước aggregation. Chia query cho hai che triệu chứng và sẽ sai khi một nhánh thay đổi.

Với distribution, lặp một phần quan sát làm phần đó có trọng số lớn hơn. Đường average tình cờ giống trước không đủ chứng minh không trùng; cần kiểm tra lượng quan sát và tập nguồn.

Đối với thống kê tổng hợp cục bộ, không coi trung bình các percentile của instance là percentile toàn hệ thống. Khi thiếu đủ thông tin về tập quan sát và trọng số, một phép cộng hoặc average đơn giản có thể không trả lời câu hỏi mong muốn.

## 20. Dùng logs và traces làm đối chứng có điều kiện

Các tín hiệu có thể khác sampling, retention và filter. Đối chiếu cần cùng thời gian, môi trường, định nghĩa event và hiểu độ bao phủ.

Log “job started” khác số job hoàn tất. Trace có retry khác số giao dịch thành công. Logs chỉ còn một phần trong index không đại diện mọi event đã phát tại nguồn.

Dùng mốc deploy và log cấu hình để tìm thời điểm thay đổi. So identity giữa metric, log và trace để phát hiện tuyến enrichment khác nhau. Với unit, một thao tác có thời lượng biết trước là đầu mối, sau đó vẫn cần kiểm tra số metric thô.

Không thêm dữ liệu nhạy cảm hoặc định danh vô hạn vào metric để nối một log riêng lẻ. Đối chứng theo scope, thời gian và nguồn phù hợp thường đủ để kiểm tra giả thuyết.

## 21. Ba tình huống điều tra

### A. Dashboard trống sau deploy

Query shop.queue.depth không filter vẫn có điểm mới; thêm env:prod làm mất dữ liệu. Tag thực là env:production, khớp cấu hình vừa thay.

Nguyên nhân nằm ở quy ước tag. Thống nhất giá trị, chuyển cấu hình và consumer liên quan, rồi xác minh nguồn mới. Không cần restart mọi Agent hoặc bỏ mọi filter production.

Hoàn tất khi tag đúng, dashboard và monitor đúng scope hoạt động, và không vô tình kéo nguồn khác vào.

### B. Latency lệch 1.000 lần

Một thao tác khoảng 200 ms trước đây được gửi là 0,2 second. Bản mới gửi 200 nhưng giữ tên, metadata và ngưỡng cũ. Exporter không có chuyển đổi bù.

Nguyên nhân là hợp đồng nguồn đổi. Sửa instrumentation hoặc chuyển sang tên mới theo kế hoạch tương thích; không chỉ chia một widget cho 1.000.

Hoàn tất khi source, query và consumer cùng diễn giải đúng, có ghi chú mốc lịch sử và ngưỡng cảnh báo đúng unit.

### C. Tổng tăng sau khi thêm collector

Queue chung không tăng nhưng dashboard cộng hai nhóm identity cùng dao động. Cấu hình runtime cho thấy hai tuyến đọc cùng endpoint. Thử có phạm vi bỏ một tuyến làm tổng đúng mà độ bao phủ vẫn đủ.

Nguyên nhân là mô hình thu thập và phép cộng quan sát cùng đối tượng. Giữ tuyến có owner rõ, loại cấu hình dư và ghi trách nhiệm đo.

Hoàn tất khi tập series đúng dự kiến, giá trị khớp đối chứng, consumer không mất dữ liệu và usage được theo dõi sau đủ cửa sổ.

## 22. Mẫu hồ sơ điều tra và thay đổi

```text
Metric / site / organization:
Scope và thời gian:
Ý nghĩa, type, unit, interval dự kiến:
Query lỗi:
Query đối chứng:
Nguồn và đường gửi:
Phiên bản Agent/SDK/exporter:

Bằng chứng tại nguồn:
Bằng chứng collector/check:
Bằng chứng gửi/intake:
Tag và identity thực nhận:
Thay đổi gần thời điểm bắt đầu:

Giả thuyết:
Phép thử có phạm vi:
Kết quả:
Nguyên nhân được xác nhận:
Thay đổi:
Owner:
Cách khôi phục và điều kiện dừng:
Kiểm chứng source/query/monitor/usage:
Hạn chế còn lại:
```

Tách điều quan sát được khỏi suy luận. “Tổng tăng sau deploy” là quan sát; “collector mới gây trùng” còn cần kiểm chứng.

Nếu cần hỗ trợ, chuẩn bị query đã lược bỏ dữ liệu nhạy cảm, timestamps, phiên bản, lỗi có liên quan và các phép thử đã làm. Không tự động gửi flare hoặc toàn bộ cấu hình ra ngoài. Công cụ thu thập chẩn đoán có thể bao gồm thêm dữ liệu; chỉ sử dụng theo phạm vi hỗ trợ đã được thống nhất.

## 23. Kiểm chứng sau khi sửa

| Trục kiểm chứng | Bằng chứng đạt |
| --- | --- |
| Hiện diện | Điểm mới tới trong nhịp dự kiến |
| Giá trị | Khớp nguồn đối chứng cùng scope/cửa sổ |
| Type và unit | Phép đo biết trước được đọc nhất quán |
| Tag | Filter/group cần thiết trả đúng tập nguồn |
| Identity | Các nguồn độc lập được phân biệt đúng |
| Thu thập trùng | Mỗi phần cần đo có tuyến chịu trách nhiệm rõ |
| Consumer | Dashboard, monitor và SLO liên quan còn đúng |
| Chi phí | Không tăng dimension/volume ngoài dự kiến |

Chờ đủ chu kỳ phát, gửi và tổng hợp của nguồn. Một điểm đúng chưa chứng minh hành vi ổn định qua restart, rollout hoặc thay đổi tải.

Nếu đổi tag/type/unit của metric dùng chung, kiểm tra consumer và ghi mốc thay đổi. Nếu không có khả năng diễn giải lịch sử nhất quán, nêu giới hạn và dùng kế hoạch chuyển metric phù hợp.

Monitor xanh không tự chứng minh nguồn khỏe: nó có thể xanh do mất dữ liệu hoặc scope sai. Tiêu chí hoàn tất phải dựa trên hợp đồng metric và bằng chứng đã thống nhất.

## 24. Bài thực hành

Trong môi trường lab hoặc trên giấy, chọn một gauge và một count giả định. Với mỗi metric, viết ý nghĩa, type, unit, tag, identity, nhịp gửi và query đối chứng.

Giải thích cách điều tra lần lượt:

1. Query không filter có dữ liệu, filter env thì không.
2. Nguồn gửi thời lượng 500 nhưng consumer chờ second.
3. Count trong cửa sổ nhỏ hơn số event vì đang xem rate.
4. Hai collector đo cùng queue dưới hai identity.
5. Hai nguồn độc lập gửi vào cùng identity/timestamp.
6. Metric mất một số điểm ngay sau restart Collector.

Với mỗi tình huống, ghi một bằng chứng tại nguồn, một phép thử có phạm vi và tiêu chí hoàn tất. Không sửa bằng cách điền zero, chia đôi mọi query hoặc thêm tag ngẫu nhiên.

Sản phẩm bài tập là một lập luận nối từ triệu chứng tới điểm lỗi, thay đổi và kiểm chứng. Quy trình này giúp giữ độ tin cậy của dashboard và cảnh báo, đồng thời tránh phát sinh thêm dữ liệu hoặc chi phí chỉ để che một sai sót trong cách đo.
