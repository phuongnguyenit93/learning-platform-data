# Gửi metrics qua HTTP API và hiểu trách nhiệm tổng hợp

HTTP API cho phép một ứng dụng hoặc collector gửi metrics đến Datadog theo payload được hỗ trợ. Đường này hữu ích khi không dùng đầu nhận DogStatsD của Agent hoặc khi một hệ thống tập trung đã có dữ liệu cần chuyển tiếp.

Đổi lại, bên gửi phải quản lý nhiều việc mà một đường thu qua Agent hoặc thư viện có thể làm sẵn: timestamp, kiểu metric, interval, ngữ cảnh, batching, retry và giới hạn bộ đệm. Gửi một request thành công chưa chứng minh phép đo có nghĩa đúng hoặc không bị đếm lặp.

Bài học gửi một gauge tổng hợp qua Metrics API v2, sau đó phân tích trách nhiệm tổng hợp và độ tin cậy. Các đoạn mã là hướng dẫn cho môi trường thực hành được phép; cần dùng endpoint đúng site và thông tin xác thực được cấp phù hợp.

## 1. So sánh đường gửi trực tiếp và đường qua Agent

```mermaid
flowchart LR
    A[Ứng dụng hoặc collector] -->|HTTP API| D[Datadog intake]
    B[Ứng dụng] -->|DogStatsD| G[Agent]
    G --> D
    D --> Q[Truy vấn metrics]
```

Trong đường trực tiếp, thành phần gửi phải biết điểm đến và có cơ chế xác thực. Nó không tự nhận toàn bộ metadata mà Agent có thể bổ sung ở một tuyến khác.

| Trách nhiệm | Cần xác định khi gửi trực tiếp |
| --- | --- |
| Nguồn đo | Đại lượng được tạo đúng ở đâu? |
| Kiểu/đơn vị | Gauge, count, rate hoặc API cho loại dữ liệu tương ứng |
| Thời gian | Timestamp của điểm và interval khi cần |
| Ngữ cảnh | Service, môi trường, nguồn và những tag đúng với dữ liệu |
| Gom dữ liệu | Điểm nào được giữ, gộp theo quy tắc nào? |
| Đóng gói | Bao nhiêu điểm/series trong một request? |
| Độ tin cậy | Buffer, retry, bản sao, dữ liệu bị bỏ |
| Kiểm chứng | Kết quả HTTP và dữ liệu mới có thể truy vấn |

Không chọn đường HTTP chỉ để tránh hiểu mô hình metric. API nhận được payload vẫn có thể chứa một tổng tích lũy bị gửi sai nghĩa hoặc một giá trị sai đơn vị.

## 2. Chọn đúng endpoint và thông tin xác thực

### 2.1. Endpoint phải khớp site

Metrics API v2 có đường dẫn:

```text
/api/v2/series
```

API base URL phải thuộc site của organization nhận dữ liệu. Ví dụ `https://api.datadoghq.com` là một base URL cho một site cụ thể; không dùng giá trị đó cho mọi tổ chức theo thói quen.

Lấy base URL hợp lệ từ cấu hình tài khoản và tài liệu áp dụng. Không suy endpoint ingest từ một hostname đăng nhập hoặc đổi site để vượt một lỗi kết nối.

### 2.2. Xác thực thao tác gửi

Đường gửi metric này dùng cơ chế xác thực API key phù hợp với organization. Thông tin được truyền qua header được API hỗ trợ, chẳng hạn `DD-API-KEY` trong ví dụ.

Không ghi giá trị khóa vào source code, payload metric, tag hoặc log chẩn đoán. Cấp qua hệ thống quản lý bí mật của môi trường hoặc cơ chế triển khai phù hợp.

Quyền gửi metrics khác quyền quản lý dashboard, monitor hoặc truy vấn dữ liệu. Không mặc định một loại khóa có mọi quyền chỉ vì một thao tác đã thành công.

### 2.3. TLS và mạng là một phần của tuyến

Thành phần gửi cần kết nối được endpoint từ chính môi trường chạy của nó. Proxy, DNS, CA và chính sách mạng có thể khác với laptop của người cấu hình.

Giữ xác thực TLS. Một lỗi chứng thư cần được xử lý theo hostname, chuỗi tin cậy, thời gian và proxy, không bằng cách tắt kiểm tra mặc định.

## 3. Hình dạng payload scalar của Metrics API v2

Ví dụ một series gauge:

```json
{
  "series": [
    {
      "metric": "learning.queue.depth.http",
      "type": 3,
      "points": [
        {
          "timestamp": 0,
          "value": 7
        }
      ],
      "tags": [
        "env:lab",
        "service:learning-checkout-api",
        "queue:payment"
      ]
    }
  ]
}
```

`timestamp: 0` ở đây chỉ là chỗ minh họa trường, không phải timestamp cần gửi trong bài thực hành. Đoạn PowerShell ở phần sau tạo timestamp hiện tại theo Unix seconds.

| Trường | Vai trò |
| --- | --- |
| `series` | Danh sách các series trong request |
| `metric` | Tên metric |
| `type` | Kiểu intake scalar của API |
| `points` | Danh sách điểm gồm timestamp và giá trị |
| `tags` | Ngữ cảnh phân loại của series |

Các trường nguồn/tài nguyên có thể được API hỗ trợ để biểu diễn ngữ cảnh phù hợp. Chỉ thêm theo schema và ý nghĩa thực tế; không tạo một host giả chỉ để có một tên phân nhóm.

### 3.1. Kiểu intake cần được chọn rõ

Trong schema scalar v2, các giá trị loại gồm unspecified, count, rate và gauge với các mã tương ứng. Gauge dùng mã `3` trong ví dụ.

Count và rate có yêu cầu interval theo schema. Chúng không phải ba cách hiển thị tùy ý của cùng một giá trị. Cần chọn theo định nghĩa nguồn và cách API diễn giải giá trị.

Không dùng unspecified để né việc chưa biết metric là gì. Hợp đồng dữ liệu phải rõ trước khi gửi.

### 3.2. API series không phải nơi gửi tùy ý mọi dạng phân bố

Một mean hoặc p95 gửi như gauge chỉ giữ con số thống kê đó. Nó không khôi phục được các quan sát ban đầu.

Nếu cần distribution, dùng API hoặc đường thu tương ứng được hỗ trợ và đúng schema. Không tự thêm một mã loại mới vào scalar series để biến một điểm thành phân bố.

## 4. Gửi một gauge bằng PowerShell

Bài thử dùng:

```text
Metric: learning.queue.depth.http
Ý nghĩa: số công việc đang chờ trong queue tổng hợp
Kiểu: gauge
Đơn vị nghiệp vụ: job
Giá trị: 7
Môi trường: lab
```

Chuẩn bị API key bằng cơ chế bí mật của môi trường để tiến trình có thể đọc biến `DD_API_KEY`. Trong bài, `DD_METRICS_API_BASE_URL` là một biến do ví dụ tự đặt để chỉ base URL đã chọn, không phải lời khẳng định đây là tên biến cấu hình chuẩn của mọi sản phẩm Datadog.

Sau khi cấp đúng hai biến cho phiên làm việc, có thể dùng:

```powershell
$metricsApiBaseUrl = $env:DD_METRICS_API_BASE_URL
$metricsApiKey = $env:DD_API_KEY

if ([string]::IsNullOrWhiteSpace($metricsApiBaseUrl)) {
    throw 'Missing approved metrics API base URL'
}
if ([string]::IsNullOrWhiteSpace($metricsApiKey)) {
    throw 'Missing Datadog API key'
}

$metricsUri = [System.Uri]::new(
    $metricsApiBaseUrl.TrimEnd('/') + '/api/v2/series'
)
if ($metricsUri.Scheme -ne 'https') {
    throw 'The approved API endpoint must use HTTPS'
}

$metricTimestamp = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
$metricPayload = @{
    series = @(
        @{
            metric = 'learning.queue.depth.http'
            type = 3
            points = @(
                @{
                    timestamp = $metricTimestamp
                    value = 7
                }
            )
            tags = @(
                'env:lab'
                'service:learning-checkout-api'
                'queue:payment'
            )
        }
    )
}

$metricJson = $metricPayload | ConvertTo-Json -Depth 8
$metricHeaders = @{ 'DD-API-KEY' = $metricsApiKey }

$metricsResponse = Invoke-WebRequest `
    -Method Post `
    -Uri $metricsUri `
    -Headers $metricHeaders `
    -ContentType 'application/json' `
    -Body $metricJson `
    -UseBasicParsing `
    -ErrorAction Stop

Write-Output ('HTTP_STATUS=' + $metricsResponse.StatusCode)
```

Không in `$metricHeaders` hoặc giá trị khóa. Trước khi chạy, xác nhận base URL là đích Datadog đã được phép; kiểm tra HTTPS trong script không tự xác nhận organization/site là đúng.

### 4.1. Script này làm và chưa làm gì?

Script tạo một điểm gauge có timestamp hiện tại rồi gửi một request. Nó chưa triển khai hàng đợi bền vững, retry/backoff, gom nhiều nguồn hay giám sát chính client.

Dùng nó để kiểm tra payload và đường kết nối. Khi chuyển thành collector dài hạn, cần thiết kế thêm các phần vận hành ở các mục sau.

### 4.2. Không gửi lặp vô hạn để tìm metric

Nếu chưa thấy dữ liệu, ghi thời điểm gửi, HTTP status và kiểm tra từng chặng. Một vài điểm hữu hạn đủ cho bài học; gửi dồn lặp có thể tạo nhiễu mà không giải quyết được sai site, tag hoặc timestamp.

## 5. HTTP thành công và dữ liệu truy vấn là hai bằng chứng

API có thể trả trạng thái chấp nhận xử lý, chẳng hạn phản hồi 202 theo endpoint. Điều đó cho biết request đã được tiếp nhận theo cơ chế API, không tự xác nhận hợp đồng nghiệp vụ hay mọi kết quả truy vấn.

Cần đọc cả status và nội dung phản hồi theo schema, bao gồm thông tin lỗi/cảnh báo nếu có. Sau đó tìm dữ liệu mới trong đúng organization và khoảng thời gian.

Truy vấn minh họa:

```text
avg:learning.queue.depth.http{env:lab,service:learning-checkout-api,queue:payment}
```

Kỳ vọng giá trị quanh 7 theo cửa sổ và phép tổng hợp đang xem. Nếu có nhiều nguồn cùng gửi tên/context này, kết quả có thể phản ánh nhiều chuỗi hoặc tương tác nguồn cần được hiểu.

Kiểm tra tên, type, tag, timestamp và ngữ cảnh nguồn. Một API key của tổ chức khác có thể khiến người học tìm ở nơi không nhận dữ liệu.

## 6. Timestamp và interval là trách nhiệm dữ liệu

### 6.1. Timestamp phải dùng đúng đơn vị

Trong payload ví dụ, timestamp là Unix seconds. Không gửi giá trị mili giây vào một trường yêu cầu giây. Nhầm đơn vị làm thời điểm lệch rất lớn.

Đồng hồ nguồn cần đủ chính xác. Khi replay dữ liệu cũ hoặc gửi dữ liệu đến muộn, kiểm tra khả năng và giới hạn timestamp của API thay vì giả định cho phép backfill không giới hạn.

### 6.2. Thời điểm đo khác thời điểm gửi

Nếu queue được đo lúc 10:00 nhưng batch gửi lúc 10:02, phải quyết định timestamp phản ánh mốc nào theo hợp đồng. Gắn mọi dữ liệu cũ bằng giờ gửi có thể làm sai tương quan với sự cố và deployment.

Đối với dữ liệu tổng hợp theo khoảng, xác định quy tắc timestamp cùng ranh giới khoảng theo schema được dùng. Giữ nhất quán giữa các nguồn.

### 6.3. Interval không phải một tag

Count/rate có thể cần interval cho biết khoảng thời gian tương ứng theo API. Nó thuộc ngữ nghĩa của giá trị, không chỉ là metadata trang trí.

Cần phân biệt:

```text
Tổng tích lũy từ lúc khởi động
Phần tăng trong một khoảng
Tốc độ đã chuẩn hóa theo đơn vị thời gian
```

Ba con số có thể khác nhau hoàn toàn. Không chia hoặc nhân thêm theo interval khi chưa hiểu giá trị nguồn và cách endpoint diễn giải loại được chọn.

Một bài kiểm chứng nên dùng số sự kiện đã biết trong khoảng đã biết rồi đối chiếu cả count/rate theo cách biểu diễn phù hợp ở Datadog.

## 7. Batching khác tổng hợp

### 7.1. Batching giữ nhiều điểm trong một request

Có thể gom nhiều series hoặc nhiều điểm vào payload để giảm số request, trong giới hạn API được hỗ trợ.

Ví dụ khái niệm:

```text
Điểm A tại t1
Điểm A tại t2
Điểm B tại t1
  → đóng vào một batch phù hợp
```

Việc đóng gói không tự thay 3 điểm bằng một giá trị trung bình. Batching giảm overhead request nhưng không tự giảm cardinality của các series.

### 7.2. Tổng hợp làm thay đổi dữ liệu

Tổng hợp có thể gộp các phần tăng counter, giữ một trạng thái gauge hoặc tạo biểu diễn phân bố được hỗ trợ. Nó cần quy tắc rõ theo loại.

Nếu ứng dụng có 100 lần cập nhật gauge trong một giây nhưng chỉ gửi một mean, đỉnh và trạng thái cuối không còn nguyên vẹn. Chọn phép gộp theo câu hỏi, không theo mục tiêu làm payload nhỏ nhất.

### 7.3. Nhiều điểm cùng timestamp không tự là một phép cộng

Không gửi nhiều phần tăng riêng dưới cùng danh tính và timestamp rồi mặc định intake sẽ cộng chúng theo đúng ý định. Cách xử lý trùng phụ thuộc loại và đường tiếp nhận.

Nếu cần tổng số sự kiện trong một cửa sổ, thiết kế bộ tổng hợp theo cửa sổ và dùng ngữ nghĩa metric phù hợp. Việc API chấp nhận một danh sách điểm không thay cho hợp đồng tổng hợp.

## 8. Trách nhiệm tổng hợp ở collector

Một collector trực tiếp có thể cần quản lý các nhóm theo:

```text
Tên metric + kiểu + nguồn + tập tags + cửa sổ thời gian
```

### 8.1. Với counter hoặc count theo khoảng

Ý tưởng thiết kế:

1. Xác định sự kiện và đơn vị đếm.
2. Gán vào một cửa sổ rõ ràng, chẳng hạn khoảng nửa mở theo quy ước đã chọn.
3. Cộng phần tăng của cùng ngữ cảnh.
4. Tạo giá trị cùng interval và timestamp phù hợp với API.
5. Gửi và quản lý trạng thái batch theo chính sách độ tin cậy.

Không trộn nhiều cửa sổ có độ dài khác nhau thành một rate mà chưa chuyển đổi đúng. Không đổi tổng tích lũy thành phần tăng bằng cách bỏ qua reset của nguồn.

### 8.2. Với gauge

Cần chọn gửi mỗi mẫu, mẫu cuối hoặc thống kê nào theo hợp đồng. Một queue depth bằng 0 là giá trị đo hợp lệ; một nguồn không đọc được không nên bị biến thành 0.

Nếu chỉ giữ cuối mỗi khoảng, đỉnh ở giữa có thể không còn thấy. Nếu cần đỉnh, có thể thiết kế đại lượng riêng hoặc cơ chế phân bố phù hợp, với tên và đơn vị rõ.

### 8.3. Với latency và percentile

Giữ mean theo từng máy rồi gửi chúng như một gauge không cho phép tính p95 toàn hệ thống. Gửi p95 cục bộ rồi lấy trung bình cũng không giải quyết được.

Nếu câu hỏi cần percentile của các quan sát gộp, dùng dữ liệu phân bố cùng API/đường thu hỗ trợ khả năng đó. Chấp nhận mất thông tin chỉ khi đó là một lựa chọn có chủ đích và được đặt tên đúng.

### 8.4. Với nhiều nguồn

Hai tiến trình cùng gửi metric, tags và ngữ cảnh nguồn giống nhau có thể gây tương tác không đúng ý định. Cần xác định mỗi nguồn độc lập hay đang đo lặp cùng tài nguyên.

Không tự thêm một ID ngẫu nhiên mỗi lần gửi để tránh trùng; cách đó tạo cardinality lớn. Chọn danh tính nguồn ổn định và mức tổng hợp có ý nghĩa.

## 9. Retry và nguy cơ gửi lặp

### 9.1. Kết quả không xác định có thể xảy ra

Ví dụ, Datadog đã tiếp nhận một batch nhưng phản hồi bị mất trên đường về. Client chỉ thấy timeout và có thể gửi lại.

Không mặc định Metrics API cung cấp bảo đảm đúng một lần cho mọi payload hoặc tự hiểu một header idempotency do client nghĩ ra. Dùng những cơ chế thực sự được endpoint hỗ trợ, và ghi rõ mức bảo đảm của thiết kế.

### 9.2. Phân loại lỗi trước khi retry

| Tình huống | Hướng xử lý |
| --- | --- |
| Payload/schema không hợp lệ | Sửa dữ liệu; gửi lại nguyên payload liên tục thường không giúp |
| Xác thực hoặc quyền thất bại | Kiểm tra khóa, organization/site và cấu hình; tránh retry dồn |
| Bị giới hạn request | Tuân theo thông tin chờ nếu được trả, dùng backoff có giới hạn |
| Lỗi tạm thời phía dịch vụ hoặc mạng | Retry theo chính sách, cân nhắc bản sao và độ trễ |
| Payload quá lớn | Chia batch theo giới hạn nhưng giữ đúng danh tính và ngữ nghĩa điểm |
| Timestamp không được chấp nhận | Kiểm tra đơn vị, đồng hồ và giới hạn dữ liệu lịch sử |

Với backoff, cần giới hạn thời gian/số lần, thêm cơ chế tránh các client cùng gửi lại đồng loạt nếu phù hợp và theo dõi dữ liệu cuối cùng không gửi được.

### 9.3. Trạng thái buffer cần được quản lý

Phải quyết định khi nào một batch được xem là đã hoàn tất, khi nào giữ để retry và điều gì xảy ra khi tiến trình khởi động lại.

Buffer chỉ trong RAM có thể mất khi tiến trình dừng. Buffer bền vững có thêm chi phí, độ phức tạp và nhu cầu xử lý dữ liệu cũ. Không chọn cơ chế chỉ từ tên “reliable”; hãy gắn với yêu cầu quan sát thực tế.

## 10. Theo dõi chính thành phần gửi

Một collector không nên âm thầm bỏ dữ liệu khi đầu ra lỗi. Các thông tin hữu ích gồm:

- Số request theo kết quả.
- Lỗi xác thực, rate limit và lỗi payload.
- Thời gian gửi và số lần retry.
- Số batch/điểm trong hàng đợi.
- Dữ liệu bị bỏ theo chính sách.
- Tuổi dữ liệu cũ nhất còn chờ.
- Tài nguyên CPU, RAM và đĩa liên quan.

Những thông tin này cũng cần tránh tạo một vòng telemetry lỗi không giới hạn. Nếu cùng đường gửi bị mất, dữ liệu sức khỏe đi qua đường đó cũng có thể không tới; cần có khả năng kiểm tra tại chỗ hoặc cơ chế vận hành bổ sung phù hợp.

Logs chẩn đoán nên giữ mã lỗi, loại lỗi và định danh batch có chủ đích, tránh in khóa, headers hoặc payload có dữ liệu nhạy cảm.

## 11. Thiết kế tags và kiểm soát sử dụng

HTTP API không tự ngăn một thiết kế tag tạo nhiều chuỗi. Giữ các chiều ổn định như service, môi trường, queue hoặc region đúng nguồn.

Tránh đưa các giá trị sau vào mọi metric:

```text
request_id
trace_id
email
full_url chứa mã riêng
timestamp được tạo như một tag
```

Một request lớn chứa nhiều series không làm các series đó trở thành một metric duy nhất về cách sử dụng. Batching tối ưu số request; kiểm soát cardinality cần tối ưu danh tính và các chiều dữ liệu.

Tính toán chi phí cụ thể phải dựa trên cấu hình cùng báo cáo sử dụng thực tế của tài khoản. Không suy từ số lần gọi API hoặc số tên metric đơn lẻ.

## 12. Kiểm chứng một đường gửi trực tiếp

Thực hiện với một tập nhỏ có kỳ vọng rõ:

### Lượt 1: gauge đơn

Gửi giá trị 7 như ví dụ, xác nhận HTTP status, đọc nội dung phản hồi phù hợp và tìm điểm mới ở Datadog.

### Lượt 2: nhiều điểm cùng một series

Tạo vài mẫu ở các thời điểm thực khác nhau, giữ cùng tên/tags. Kiểm tra cửa sổ cùng phép tổng hợp khi đọc biểu đồ.

### Lượt 3: hai ngữ cảnh hữu hạn

Dùng hai queue tổng hợp có danh tính rõ. Xác nhận phân nhóm tách đúng và giải thích khi nào sum/avg có nghĩa.

### Lượt 4: count/rate theo hợp đồng

Nếu cần loại đếm, dùng một số sự kiện đã biết trong một khoảng đã biết, schema và interval đúng. Kiểm tra kết quả ở cả góc nhìn tốc độ/số lượng phù hợp, thay vì chỉ so một điểm bất kỳ.

### Lượt 5: tình huống lỗi trong lab

Mô phỏng lỗi kết nối hoặc payload được kiểm soát trong phạm vi cho phép. Xác nhận client không retry vô hạn, không lộ khóa và giữ hoặc bỏ dữ liệu theo chính sách đã ghi.

Không cần thực hiện một lỗi bằng cách dùng bí mật sai trên môi trường chia sẻ nếu đã có cách kiểm tra logic bằng phản hồi giả trong môi trường phát triển.

## 13. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Dùng API base URL của site khác | Không thấy dữ liệu hoặc lỗi xác thực | Xác nhận đúng organization/site |
| Gửi mili giây vào timestamp seconds | Dữ liệu lệch thời gian hoặc bị từ chối | Tạo timestamp đúng đơn vị |
| Gửi tổng tích lũy như số mới mỗi khoảng | Count/rate sai lớn | Hiểu nguồn, reset và interval |
| Gọi batching là aggregation | Kỳ vọng sai về dữ liệu | Tách đóng gói và phép gộp |
| Retry mọi lỗi không giới hạn | Tăng tải, backlog và nhiễu | Phân loại lỗi, backoff và giới hạn |
| Timeout được hiểu là chắc chắn chưa nhận | Có thể gửi lặp | Thiết kế mức bảo đảm và xử lý trạng thái không xác định |
| Gửi mean/p95 gauge rồi kỳ vọng phân bố gộp | Không tính được percentile đúng | Dùng dữ liệu và API phân bố phù hợp |
| Không có danh tính nguồn rõ | Nhiều nguồn tương tác ngoài ý định | Ngữ cảnh ổn định và phạm vi thu thập rõ |
| In headers để chẩn đoán | Lộ thông tin xác thực | Chỉ log dữ liệu chẩn đoán đã chọn |
| HTTP accepted được coi là đã hoàn tất mọi kiểm chứng | Bỏ sót sai tên/tag/đơn vị/truy vấn | Xác nhận dữ liệu mới đầu cuối |

## 14. Bài thực hành và đầu ra

Trong môi trường được phép:

1. Viết hợp đồng một gauge không nhạy cảm.
2. Chọn API base URL cùng cách cấp khóa đúng phạm vi.
3. Tạo payload scalar v2 với timestamp hiện tại đúng đơn vị.
4. Gửi một request và ghi kết quả HTTP mà không ghi khóa.
5. Tìm metric mới theo tên/tags trong Datadog.
6. Giải thích khác biệt giữa tiếp nhận request và có dữ liệu truy vấn đúng nghĩa.
7. Mô tả cách mở rộng sang batch mà không đổi ý nghĩa điểm.
8. Viết chính sách tổng hợp cho một counter hoặc gauge theo khoảng.
9. Xác định hành vi khi timeout sau một lần gửi có kết quả không rõ.
10. Đề xuất cách quan sát hàng đợi, retry và dữ liệu bị bỏ của client.

Báo cáo cần có metric, kiểu, đơn vị, thời gian thử, phạm vi tag, kết quả API và truy vấn thấy dữ liệu mới. Khi giải thích được cả payload lẫn những phép xử lý trước khi gửi, người học đã nắm trách nhiệm của một đường HTTP metrics trực tiếp và có cơ sở để mở rộng nó thành thành phần vận hành đáng tin cậy.