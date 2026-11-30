# Gửi một custom metric bằng DogStatsD

Custom metric giúp bổ sung những đại lượng mà hệ thống cần theo dõi nhưng chưa có sẵn từ integration: số công việc đang chờ, số giao dịch hoàn thành, kích thước một lô xử lý hoặc thời lượng của một thao tác nghiệp vụ. DogStatsD là một cách để ứng dụng gửi các phép đo này đến Datadog Agent, rồi Agent xử lý và chuyển tiếp đến Datadog.

Trong bài, người học gửi một metric tổng hợp tên `learning.lab.queue_depth`, biểu diễn số công việc đang chờ trong một hàng đợi giả lập. Metric dùng kiểu gauge với các tag ổn định. Cách chọn này giúp quan sát trực tiếp một giá trị, đồng thời học cách phân biệt thông điệp đã gửi, dữ liệu Agent nhận và điểm dữ liệu có thể truy vấn.

## 1. Luồng dữ liệu của bài thực hành

```mermaid
flowchart LR
    S[PowerShell hoặc ứng dụng thử] -->|Datagram DogStatsD| A[Đầu nhận DogStatsD của Agent]
    A --> G[Gom và xử lý metric]
    G --> F[Đường gửi của Agent]
    F --> D[Datadog organization và site đã chọn]
    D --> Q[Truy vấn trong Metrics]
```

Trong ví dụ cơ bản, PowerShell và Agent ở cùng một máy. PowerShell gửi một datagram UDP tới `127.0.0.1:8125`. Agent tiếp nhận thông điệp DogStatsD rồi gửi dữ liệu ra Datadog qua đường kết nối đã cấu hình.

API key và site thuộc cấu hình của Agent trong tuyến này. Thông điệp DogStatsD mẫu không chứa API key. Ứng dụng không cần biết khóa Datadog chỉ để gửi metric tới đầu nhận cục bộ đã được thiết kế.

Có những cách triển khai khác như Agent trong container, Agent ở node khác hoặc DogStatsD qua Unix domain socket khi được hỗ trợ. Những trường hợp đó thay đổi địa chỉ và phương tiện truyền, cần được xác nhận riêng.

## 2. Chuẩn bị trước khi gửi

Cần có:

- Một môi trường học hoặc thử nghiệm được phép sử dụng.
- Datadog Agent đang hoạt động và đã được cấu hình đúng organization/site.
- Đường gửi từ Agent tới Datadog hoạt động.
- Khả năng DogStatsD được bật và đầu nhận đúng địa chỉ, cổng hoặc socket.
- Quyền xem dữ liệu metrics trong Datadog.
- Một service và môi trường nhận diện riêng cho bài học.

Các giá trị dùng trong bài:

| Thuộc tính | Giá trị |
| --- | --- |
| Tên metric | `learning.lab.queue_depth` |
| Kiểu | Gauge |
| Ý nghĩa | Số công việc đang chờ, dữ liệu tổng hợp |
| Đơn vị nghiệp vụ | Job/công việc |
| Môi trường | `lab` |
| Service | `learning-checkout-api` |
| Đích cục bộ của ví dụ | `127.0.0.1`, UDP 8125 |

Tên và tag cần nhất quán ở các lần thử. Không thêm định danh request hoặc một giá trị ngẫu nhiên mỗi lần gửi làm tag, vì nó không giúp bài học này và có thể tạo nhiều chuỗi metric.

### 2.1. Xác nhận Agent và DogStatsD

Với cách cài Agent Linux thông dụng, có thể bắt đầu bằng:

```bash
sudo datadog-agent status
```

Đọc phần DogStatsD và thông tin gửi dữ liệu tương ứng trong trạng thái. Cách gọi lệnh có thể khác với Windows hoặc Agent trong container.

Nếu cần cấu hình cổng trong `datadog.yaml`, khóa liên quan có dạng:

```yaml
dogstatsd_port: 8125
```

Đoạn này chỉ minh họa cổng, không phải toàn bộ cấu hình Agent. Cần xác nhận DogStatsD thực sự được bật, địa chỉ lắng nghe phù hợp và thay đổi đã được áp dụng theo phương thức triển khai.

Đừng khởi chạy một Agent khác chỉ vì chưa thấy metric trước khi kiểm tra đầu nhận hiện có. Hai tiến trình cùng tranh cổng hoặc hai tuyến thu thập chồng nhau sẽ làm chẩn đoán khó hơn.

### 2.2. Loopback có phạm vi cụ thể

`127.0.0.1` là loopback của môi trường mạng nơi tiến trình gửi đang chạy. Nếu ứng dụng ở container còn Agent ở container khác, địa chỉ này có thể trỏ về container ứng dụng, không phải Agent.

Nếu bài học chạy ở nhiều môi trường mạng, hãy xác định đúng địa chỉ Agent và cách đầu nhận được công bố. Nhận lưu lượng ngoài loopback có thể cần tùy chọn như `dogstatsd_non_local_traffic` cùng cấu hình mạng phù hợp trong triển khai được hỗ trợ.

Cổng UDP không có cơ chế xác thực như một API HTTPS. Chỉ mở phạm vi cần thiết để những nguồn được phép tiếp cận đầu nhận, tránh công bố rộng chỉ để thử cho nhanh.

## 3. Chọn đúng loại metric

### 3.1. Vì sao queue depth là gauge?

Gauge biểu diễn một giá trị tại thời điểm quan sát. Nếu hàng đợi hiện có 7 công việc đang chờ, gửi giá trị 7. Lần sau còn 2 công việc, gửi 2. Không gửi chênh lệch `-5` để biểu diễn “hiện còn 2” theo cách của bộ đếm.

Một số ví dụ:

| Đại lượng | Loại phù hợp về mặt ý nghĩa |
| --- | --- |
| Số công việc đang chờ hiện tại | Gauge |
| Số kết nối đang mở | Gauge |
| Số thao tác vừa hoàn tất trong một lần ghi nhận | Counter hoặc loại đếm tương ứng |
| Phân bố thời lượng request | Loại dữ liệu phân bố/thời gian phù hợp với mục tiêu truy vấn |

Việc dùng đúng loại quyết định cách Agent tổng hợp và cách đọc dữ liệu. Counter qua DogStatsD có thể được biểu diễn dưới dạng tốc độ trong Datadog; các phép hiển thị số lượng theo khoảng cần được lựa chọn phù hợp. Bài này dùng gauge để tập trung vào một giá trị trạng thái.

### 3.2. Một tên metric nên có một hợp đồng ổn định

Với `learning.lab.queue_depth`, hợp đồng là:

```text
Ý nghĩa: số công việc đang chờ tại thời điểm đo
Loại: gauge
Đơn vị: job
Phạm vi: hàng đợi tổng hợp của bài học
```

Không dùng lại cùng tên để gửi lúc thì gauge, lúc thì counter, hoặc lúc thì số công việc, lúc thì mili giây. Khi đổi ý nghĩa hoặc đơn vị không tương thích, chọn tên mới hoặc có kế hoạch chuyển đổi rõ ràng.

Tên có cấu trúc giúp hiểu mục đích. Có thể dùng các thành phần ổn định với chữ, số, dấu chấm và gạch dưới theo quy tắc đặt tên được hỗ trợ. Các giá trị biến động thuộc ngữ cảnh phù hợp, không nối tất cả vào tên metric.

## 4. Đọc định dạng một thông điệp DogStatsD

Thông điệp gauge dùng trong bài:

```text
learning.lab.queue_depth:7|g|#env:lab,service:learning-checkout-api
```

Phân tích từng phần:

| Phần | Ý nghĩa |
| --- | --- |
| `learning.lab.queue_depth` | Tên metric |
| `:7` | Giá trị số được gửi |
| `|g` | Kiểu gauge |
| `|#` | Bắt đầu phần tag |
| `env:lab` | Tag môi trường |
| `service:learning-checkout-api` | Tag service |
| Dấu phẩy | Ngăn cách tag trong thông điệp này |

Đây là một thông điệp văn bản theo giao thức DogStatsD, không phải JSON và không phải một HTTP request. Gửi nguyên chuỗi này vào một HTTP endpoint không thay thế việc gửi đến đầu nhận DogStatsD.

### 4.1. Một số ký hiệu loại thường gặp

| Ký hiệu | Nhóm ý nghĩa |
| --- | --- |
| `g` | Gauge |
| `c` | Counter |
| `ms` | Giá trị thời gian theo giao thức tương ứng |
| `h` | Histogram |
| `d` | Distribution |

Mỗi loại có ngữ nghĩa và cách xử lý riêng. Khi học các phân bố hoặc lấy mẫu, cần đọc cách Agent và Datadog xử lý loại đó. Không đổi ký hiệu chỉ để biểu đồ hiển thị theo ý muốn nếu nó làm sai nghĩa đại lượng.

### 4.2. Tag và nguồn gốc dữ liệu

Các tag trong thông điệp bổ sung ngữ cảnh trực tiếp. Agent có thể bổ sung tag hoặc thông tin nguồn theo cấu hình và khả năng nhận diện workload.

Cần kiểm tra kết quả cuối cùng. Nếu Agent đã được cấu hình `env:prod` nhưng bài thử gửi `env:lab`, có thể xuất hiện ngữ cảnh mâu thuẫn theo cách tuyến thu thập xử lý. Môi trường học nên dùng một cấu hình thống nhất.

Thông điệp mẫu không có timestamp riêng. Thời gian dữ liệu được xử lý gắn với việc Agent tiếp nhận và chu kỳ xử lý của tuyến này. Nó không phải bản ghi lịch sử có timestamp tùy ý của một sự kiện trước đó.

## 5. Gửi một gauge bằng PowerShell

Trong terminal của môi trường có thể tiếp cận Agent, chạy đoạn sau sau khi xác nhận địa chỉ và cổng:

```powershell
$dogStatsdHost = '127.0.0.1'
$dogStatsdPort = 8125
$metricLine = 'learning.lab.queue_depth:7|g|#env:lab,service:learning-checkout-api'
$metricBytes = [System.Text.Encoding]::UTF8.GetBytes($metricLine)
$dogStatsdClient = [System.Net.Sockets.UdpClient]::new()

try {
    $sentBytes = $dogStatsdClient.Send(
        $metricBytes,
        $metricBytes.Length,
        $dogStatsdHost,
        $dogStatsdPort
    )
    Write-Output "UDP send returned $sentBytes bytes"
}
finally {
    $dogStatsdClient.Dispose()
}
```

Đoạn mã:

1. Tạo một thông điệp gauge có giá trị 7.
2. Mã hóa thông điệp thành byte.
3. Gửi một datagram UDP đến đầu nhận được chọn.
4. Đóng tài nguyên mạng sau khi gửi.

Không có khóa thật hoặc dữ liệu cá nhân trong thông điệp. Các tag chỉ mô tả service và môi trường học.

### 5.1. Giá trị trả về của Send chứng minh điều gì?

Một lệnh gửi UDP không có phản hồi xác nhận việc Datadog cuối cùng đã lưu metric. Giá trị byte trả về cho biết thao tác gửi ở lớp tương ứng đã thực hiện được, không chứng minh Agent đã phân tích đúng hoặc dữ liệu đã đi qua mọi chặng.

UDP có thể mất gói do nhiều nguyên nhân như đầu nhận không hoạt động, sai địa chỉ, bộ đệm đầy hoặc vấn đề mạng. Một lỗi có thể không hiện ngay ở phía gửi.

Vì vậy, bài thực hành phải có bước kiểm tra tại Agent và bước tìm metric trong Datadog.

### 5.2. Có thể gửi từ ứng dụng khác không?

Có. Các ngôn ngữ có thể dùng thư viện DogStatsD phù hợp để cung cấp API cho gauge, counter, tag, buffer và đóng/flush tài nguyên. Ví dụ gửi datagram thô giúp nhìn rõ giao thức, chưa phải mẫu đầy đủ cho việc quản lý telemetry trong một ứng dụng production.

Khi dùng thư viện, cần hiểu nó gửi ngay hay gom lô, xử lý lỗi thế nào và làm gì khi ứng dụng kết thúc. Một ứng dụng ngắn có thể thoát trước khi dữ liệu trong bộ đệm của thư viện được gửi nếu không tuân theo vòng đời được hỗ trợ.

## 6. Tạo một dãy giá trị dễ quan sát

Một điểm đơn lẻ có thể khó nhìn trên biểu đồ hoặc rơi vào một mức tổng hợp rộng. Có thể gửi lại cùng metric với vài giá trị, vẫn giữ nguyên tên và tag:

```powershell
$dogStatsdHost = '127.0.0.1'
$dogStatsdPort = 8125
$queueDepthSamples = @(3, 7, 2)
$dogStatsdClient = [System.Net.Sockets.UdpClient]::new()

try {
    foreach ($queueDepth in $queueDepthSamples) {
        $metricLine = "learning.lab.queue_depth:${queueDepth}|g|#env:lab,service:learning-checkout-api"
        $metricBytes = [System.Text.Encoding]::UTF8.GetBytes($metricLine)
        [void]$dogStatsdClient.Send(
            $metricBytes,
            $metricBytes.Length,
            $dogStatsdHost,
            $dogStatsdPort
        )
        Write-Output "Sent synthetic queue depth: $queueDepth"
        Start-Sleep -Seconds 15
    }
}
finally {
    $dogStatsdClient.Dispose()
}
```

Vòng lặp hữu hạn và chỉ gửi ba datagram. Khoảng chờ 15 giây là lựa chọn minh họa cho bài học, không phải bảo đảm rằng mọi biểu đồ sẽ hiển thị đúng ba điểm riêng biệt.

Agent có chu kỳ gom và gửi, còn truy vấn có phép tổng hợp theo thời gian. Với gauge, nhiều giá trị của cùng ngữ cảnh trong một khoảng xử lý có thể được rút gọn theo ngữ nghĩa gauge, thay vì giữ mọi lần gửi như ba bản ghi sự kiện.

Nếu chỉ thấy một vài điểm hoặc giá trị được làm phẳng, hãy kiểm tra cửa sổ, độ rộng biểu đồ và rollup trước khi gửi thêm dữ liệu liên tục.

## 7. Xác minh tại Agent

### 7.1. Kiểm tra đầu nhận

Trạng thái Agent có thể cho biết DogStatsD có hoạt động, có nhận gói và có lỗi xử lý hay không theo thông tin bản triển khai cung cấp.

Khi gửi bài thử, quan sát thay đổi tương ứng trong một khoảng thời gian ngắn. Nếu môi trường có nhiều ứng dụng cùng gửi, bộ đếm tổng tăng không tự chứng minh gói của bài học đã được parse đúng. Cần kết hợp với việc tìm đúng tên metric ở phía Datadog.

Có thể dùng công cụ hệ điều hành để kiểm tra UDP listener. Ví dụ trên Windows:

```powershell
Get-NetUDPEndpoint -LocalPort 8125
```

Quyền, công cụ và kết quả phụ thuộc môi trường. Một socket đang lắng nghe chưa chứng minh thông điệp hợp lệ, đường gửi đi Datadog khỏe hoặc Agent đó thuộc đúng organization.

### 7.2. Phân biệt lỗi đầu vào và lỗi đầu ra

| Chặng | Lỗi có thể xảy ra |
| --- | --- |
| Ứng dụng/terminal đến Agent | Sai địa chỉ, sai port, nhầm TCP với UDP, khác network namespace |
| Parse DogStatsD | Tên/giá trị/kiểu hoặc định dạng tag không hợp lệ |
| Xử lý tại Agent | Giới hạn hoặc dữ liệu bị bỏ theo tình trạng hệ thống |
| Agent đến Datadog | Site, API key, proxy, TLS, mạng hoặc lỗi tiếp nhận |
| Datadog đến truy vấn | Sai khoảng thời gian, tên metric, tag, quyền hoặc độ trễ |

Agent nhận được gói không đủ để bỏ qua các chặng phía sau. Ngược lại, Agent gửi metrics hạ tầng tốt không chứng minh đầu nhận DogStatsD đã nhận gói từ ứng dụng.

### 7.3. Kiểm tra đúng Agent

Nếu có nhiều Agent trong cùng môi trường, cần biết thông điệp đang đến tiến trình nào. Loopback, port mapping hoặc địa chỉ service có thể khiến dữ liệu đi khác dự kiến.

Gắn tag ổn định để nhận diện bài học và đối chiếu với nguồn host/container khi thông tin đó có sẵn. Tránh sửa hostname tùy ý chỉ để ép kết quả trông giống nguồn mong muốn.

## 8. Tìm custom metric trong Datadog

Sau khi gửi, chờ đường thu thập và xử lý có thời gian hoạt động. Mở chức năng khám phá hoặc truy vấn metrics trong đúng organization, chọn khoảng thời gian chứa bài thử và tìm:

```text
learning.lab.queue_depth
```

Một truy vấn minh họa:

```text
avg:learning.lab.queue_depth{env:lab,service:learning-checkout-api}
```

Truy vấn lọc môi trường và service của bài học, rồi lấy trung bình giữa các chuỗi phù hợp tại mức tổng hợp tương ứng. Với một nguồn duy nhất, nó giúp nhìn giá trị gauge đó. Nếu có nhiều nguồn cùng tên và tag, kết quả là trung bình của phạm vi khớp, không tự đại diện một hàng đợi riêng.

### 8.1. Xác nhận những gì?

- Tên metric đúng, không có tên gần giống do lỗi gõ.
- Metric có dữ liệu sau thời điểm thử.
- Tag `env` và `service` có giá trị dự kiến.
- Giá trị có quy mô phù hợp, chẳng hạn quanh 3, 7 hoặc 2 tùy tổng hợp.
- Nguồn liên quan phù hợp nếu hệ thống cung cấp host hoặc ngữ cảnh workload.
- Kiểu và đơn vị được hiểu đúng.

Có thể đặt đơn vị metadata phù hợp cho metric theo khả năng được cung cấp. Việc thay nhãn đơn vị không tự chuyển đổi giá trị nguồn. Nếu nguồn gửi mili giây nhưng người dùng chỉ đổi nhãn thành giây, số liệu vẫn cần được xử lý đúng về mặt đơn vị.

### 8.2. Chọn phép tổng hợp theo ý nghĩa hàng đợi

Giả sử nhiều worker cùng gửi giá trị của một hàng đợi dùng chung. Cộng chúng có thể đếm lặp cùng lượng backlog. Nếu mỗi worker có hàng đợi riêng, tổng có thể là đại lượng cần xem.

Phải xác định metric đang đo cái gì trước khi chọn `sum`, `avg` hay phân nhóm. Một biểu đồ hợp lệ về cú pháp vẫn có thể trả lời sai câu hỏi nghiệp vụ.

Khi cần tách nguồn, có thể phân nhóm theo thuộc tính phù hợp đã có, chẳng hạn host hoặc một tên hàng đợi có tập giá trị được quản lý. Tránh dùng định danh mỗi job làm một chiều metric.

### 8.3. Khoảng trống và nội suy

Sau ba giá trị thử, chương trình dừng gửi. Khoảng trống sau đó có thể là hành vi dự kiến của lab. Các lựa chọn nội suy hoặc hiển thị có thể làm đường trông liền hơn; cần đọc cấu hình truy vấn trước khi diễn giải là nguồn vẫn đang đo.

Trong ứng dụng thật, metric trạng thái như queue depth thường cần một nhịp đo phù hợp. Không có điểm mới khác với việc nguồn đã chủ động gửi giá trị 0. Nếu hàng đợi trống, gửi 0 khi đó là kết quả đo đúng và chính sách thu thập yêu cầu.

## 9. Tag, cardinality và chi phí custom metrics

Một metric có thể tạo nhiều chuỗi theo tổ hợp tag và ngữ cảnh nguồn. Chẳng hạn, service, môi trường, region và tên queue tạo các chiều phân loại; số tổ hợp thực sự xuất hiện ảnh hưởng số lượng chuỗi.

Trong bài, tập tag nhỏ và ổn định:

```text
env:lab
service:learning-checkout-api
```

Một thiết kế kém phù hợp cho metric trạng thái là thêm:

```text
request_id:<một giá trị mới cho mỗi request>
customer_email:<địa chỉ riêng>
full_url:<URL có tham số thay đổi>
```

Những giá trị này có thể tạo cardinality cao và mang dữ liệu không cần thiết. Một định danh có ích trong log hoặc trace không mặc nhiên cần trở thành tag của metric.

Khối lượng datagram gửi và số custom metric được ghi nhận sử dụng không phải cùng một đại lượng. Cần theo dõi cách tài khoản tính và báo cáo sử dụng thực tế, đồng thời quản lý số chuỗi, tag và chính sách thu thập. Gửi ít datagram nhưng tạo nhiều ngữ cảnh duy nhất vẫn có thể là một thiết kế khó vận hành.

## 10. Những lỗi thường gặp trong lần gửi đầu

| Triệu chứng | Khả năng cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Lệnh gửi trả byte nhưng không có metric | UDP chưa được nhận hoặc pipeline phía sau lỗi | Kiểm tra listener, Agent và nơi nhận đầu cuối |
| Agent ở container không nhận từ máy khác | Địa chỉ, port mapping, non-local traffic hoặc chính sách mạng | Vẽ đúng network namespace và chỉ mở tuyến cần thiết |
| Metric không xuất hiện với tag dự kiến | Định dạng tag hoặc tag bị cấp từ nhiều lớp | Kiểm tra thông điệp và ngữ cảnh cuối cùng |
| Thấy giá trị trung bình khác số vừa gửi | Có nhiều nguồn hoặc tổng hợp theo thời gian | Tách nguồn, thu hẹp thời gian và đọc phép tổng hợp |
| Gửi ba giá trị nhanh nhưng chỉ thấy một | Gauge được gom theo khoảng | Giãn bài thử có giới hạn, hiểu chu kỳ gom và rollup |
| Tìm ở organization hiện tại không thấy | Agent gửi khác site/organization | Kiểm tra cấu hình đích và khóa tương ứng |
| Counter hiển thị số nhỏ khác kỳ vọng | Đang đọc tốc độ thay vì số lượng theo khoảng | Dùng đúng loại và phép biểu diễn; không đổi metric thành gauge để che sai nghĩa |
| Không có điểm sau khi script dừng | Bài thử đã ngừng đo | Phân biệt dữ liệu thiếu với giá trị 0 |
| Số chuỗi tăng mạnh | Tag quá nhiều giá trị hoặc nguồn bị nhân | Xem các chiều tag và cách triển khai |

Nếu đổi tên hoặc kiểu metric để thử, ghi lại thay đổi để không nhầm dữ liệu cũ với dữ liệu mới. Tránh tạo hàng loạt tên metric ngẫu nhiên khi mục tiêu chỉ là kiểm tra một lỗi định dạng.

## 11. Đưa bài học vào ứng dụng thật

Sau khi đã chứng minh đường đi, việc instrument ứng dụng cần thêm một số quyết định:

### 11.1. Đặt điểm đo đúng nơi

Queue depth cần đo trạng thái của đúng hàng đợi. Counter cho số giao dịch thành công cần được tăng ở mốc thành công đã thống nhất, tránh tăng ở mỗi lần retry nếu đại lượng cần là kết quả nghiệp vụ duy nhất.

Định nghĩa này quan trọng hơn câu lệnh gửi. Một metric truyền được nhưng đếm sai vẫn dẫn đến dashboard và cảnh báo sai.

### 11.2. Quản lý vòng đời thư viện

Thư viện có thể gom lô hoặc gửi bất đồng bộ. Ứng dụng cần tuân theo cơ chế flush/close được hỗ trợ khi kết thúc, đặc biệt với job ngắn. Theo dõi thông tin lỗi hoặc dữ liệu bị bỏ nếu thư viện cung cấp.

Telemetry cũng tiêu thụ CPU, bộ nhớ và mạng. Cần chọn nhịp đo cùng cách gom phù hợp, tránh gửi quá dày mà không tạo thêm giá trị quan sát.

### 11.3. Có nguồn chân lý cho trường hợp cần độ chính xác cao

UDP và pipeline metrics có mục tiêu quan sát với các giới hạn truyền, tổng hợp và lưu giữ. Không mặc định custom metric là sổ cái đầy đủ để khôi phục từng giao dịch.

Với chỉ tiêu nghiệp vụ quan trọng, cần hiểu yêu cầu độ chính xác và cơ chế đối chiếu với dữ liệu giao dịch phù hợp. Metrics có thể giúp phát hiện bất thường nhanh; việc xác nhận từng kết quả có thể cần nguồn dữ liệu khác.

### 11.4. Từ metric đến dashboard và monitor

Sau bài học, có thể đưa gauge lên một dashboard với tên, đơn vị và phạm vi rõ ràng. Khi thiết kế monitor, cần chọn ngưỡng, cửa sổ, cách xử lý dữ liệu thiếu cùng nơi nhận phù hợp.

Đừng dùng ngay một ngưỡng production từ các giá trị tổng hợp 3, 7, 2. Dữ liệu lab giúp xác nhận cơ chế, còn ngưỡng vận hành cần dựa trên công suất, baseline và mức ảnh hưởng của hệ thống thật.

## 12. Bài thực hành và tiêu chí hoàn thành

Thực hiện trong môi trường được phép:

1. Xác định Agent nhận DogStatsD ở đâu và đường gửi đến organization/site nào.
2. Viết hợp đồng cho `learning.lab.queue_depth`: ý nghĩa, kiểu, đơn vị và nguồn.
3. Gửi gauge giá trị 7 bằng đoạn PowerShell.
4. Kiểm tra đầu nhận Agent và tình trạng gửi liên quan.
5. Tìm đúng tên metric cùng tag trong Datadog.
6. Gửi dãy tổng hợp 3, 7, 2 với số lần hữu hạn rồi giải thích biểu đồ.
7. Xác định phép tổng hợp giữa các nguồn và theo thời gian đang dùng.
8. Giải thích vì sao byte gửi thành công chưa chứng minh dữ liệu đã được lưu.
9. Nêu một tag phù hợp và một tag nên tránh cho metric này.
10. Dừng script, ghi thời gian và giải thích khoảng không có dữ liệu mới sau đó.

Báo cáo kết quả nên có tên metric, tag, môi trường gửi, khoảng thử, bằng chứng tại Agent và một truy vấn Datadog có dữ liệu mới. Nếu chưa thành công, chỉ rõ ranh giới đã xác nhận và bước còn thiếu. Khi làm được điều đó, người học đã hoàn thành một đường custom metric từ nguồn qua DogStatsD đến khả năng truy vấn, đồng thời hiểu các giới hạn cần giữ khi mở rộng sang ứng dụng thật.