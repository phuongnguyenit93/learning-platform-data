# Truy vấn tức thời qua /api/v1/query với thời điểm đánh giá

**Prometheus HTTP API** cho phép đánh giá một biểu thức PromQL tại một thời điểm cụ thể bằng endpoint **/api/v1/query**. Nghe có vẻ chỉ là gửi một yêu cầu HTTP, nhưng kết quả đúng còn phụ thuộc **thời gian đánh giá, thời điểm sample thực tế được scrape, lookback, staleness, kiểu kết quả JSON** và tình trạng dữ liệu trong TSDB.

Ví dụ, câu hỏi “Lúc 07:00 sáng, checkout có bị lỗi scrape không?” phải làm rõ múi giờ; giá trị **up=0** khác với target đã biến mất khỏi discovery; và tại mốc 07:00:00, sample dùng trong truy vấn có thể được scrape lúc 06:59:45. Nếu một hệ thống tự động hóa không phân biệt các tình huống này, nó dễ phát cảnh báo sai hoặc bỏ sót sự cố.

Bài thuộc chương **HTTP API** của module **OBSERVABILITY_METRICS_PROMETHEUS**, trong bối cảnh quản lý scrape, service discovery, relabeling, truy vấn PromQL, recording/alerting rules, TSDB và tích hợp Grafana.

**Mục tiêu học tập**

1. Gửi GET/POST đến **/api/v1/query** với các tham số **query, time, timeout, limit, lookback_delta**.
2. Dùng RFC3339 hoặc Unix seconds để tái hiện kết quả tại một thời điểm cố định.
3. Phân biệt **evaluation timestamp** với timestamp raw sample và thời điểm dữ liệu được ingest.
4. Đọc đúng JSON **status, resultType, result, value/histogram, warnings, infos**.
5. Hiểu **lookback mặc định, stale markers, no data, up=0**, cùng quan hệ giữa **time**, **offset**, **@**, **rate([5m])**.
6. Phân biệt **/api/v1/query** với **/api/v1/query_range** và tránh sai lầm về hiệu năng, bảo mật.
7. Thực hành truy vấn có thời điểm, kiểm tra API errors và giải bài tập với dữ liệu mẫu.

## 1. Một instant query có nghĩa gì?

### 1.1. Một biểu thức được đánh giá tại một thời điểm

Endpoint Prometheus hỗ trợ:

~~~text
GET  /api/v1/query
POST /api/v1/query
~~~

Prometheus đánh giá **một biểu thức PromQL tại một mốc thời gian T**. Nếu không truyền **time**, query engine sử dụng **giờ hiện tại của server**.

~~~promql
up{job="checkout"}
~~~

Đây là một **instant-vector selector**. Ở T, nó trả các samples thuộc những series up có thể nhìn thấy, ví dụ một sample per instance. **up=1** thường biểu thị lần scrape gần nhất thành công; **up=0** là lần scrape thất bại của target vẫn còn được quản lý. Target đã biến mất khỏi discovery có thể **không còn series up nào trong kết quả**, khác với up=0.

~~~promql
sum by (job) (up)
~~~

Đây cũng là instant query: biểu thức chọn nhiều samples tại T, sau đó gộp theo job. Nó không phải một báo cáo về tổng số lần scrape thành công trong cả ngày.

### 1.2. Evaluation time không bắt buộc là scrape timestamp

Giả sử Prometheus scrape mỗi 15 giây:

~~~text
11:59:45Z    12:00:00Z        12:00:07Z       12:00:15Z
   |------------|----------------|----------------|
 sample trước  sample gần nhất    T của query     scrape tiếp theo
~~~

Một instant-vector selector thông thường tại **T=12:00:07Z** có thể lấy sample mới nhất ở **12:00:00Z**, miễn sample đó vẫn nằm trong **lookback** và không bị stale. Nó **không tự nội suy** giữa 12:00:00 và sample tương lai 12:00:15.

Tuy nhiên:

~~~promql
rate(http_requests_total{job="checkout"}[5m])
~~~

vẫn là **một instant query** dù hàm **rate()** sử dụng nhiều raw Counter samples trong cửa sổ năm phút trước T. Từ “instant” mô tả **số thời điểm đánh giá biểu thức**, không giới hạn biểu thức chỉ đọc một sample.

### 1.3. Bốn kiểu thời gian dễ bị nhầm

| Khái niệm | Ví dụ | Vai trò |
|---|---|---|
| **Client request time** | Khi curl gọi HTTP | Chỉ thời điểm gửi yêu cầu |
| **Evaluation time T** | Tham số time của API | Mốc PromQL cần đánh giá |
| **Raw sample timestamp** | Thời điểm scrape hoặc timestamp do exporter cung cấp | Mốc của observation trong TSDB |
| **Data availability time** | Khi Prometheus/backend đã ingest sample | Quyết định query có thể thấy sample hay chưa |

Với Prometheus local, ingest thường gần scrape. Với federation, remote write hoặc query backend tập trung, dữ liệu có thể đến muộn. Việc query T trong quá khứ **không tự bảo đảm tất cả samples của thời điểm đó đã đến đầy đủ**.

### 1.4. Instant query không đồng nghĩa resultType luôn vector

~~~promql
up
~~~

trả **instant vector** (API resultType **vector**).

~~~promql
time()
~~~

trả **scalar**.

~~~promql
up[5m]
~~~

là biểu thức **range vector**. Khi đánh giá tại một T bằng endpoint **/api/v1/query**, API có thể trả resultType **matrix** gồm nhiều raw samples của từng series.

Do đó **endpoint** quyết định mốc thực thi, còn **resultType** là kiểu giá trị PromQL tạo ra. Phần JSON ở mục 4 sẽ phân biệt các kiểu này.

## 2. Tham số của /api/v1/query

### 2.1. Bảng tham số

| Tham số | Bắt buộc | Ví dụ | Ý nghĩa |
|---|---|---|---|
| **query** | Có | up{job="checkout"} | Biểu thức PromQL |
| **time** | Không | 2025-01-01T00:00:00Z | Mốc T; mặc định thời điểm hiện tại của server |
| **timeout** | Không | 10s | Giới hạn thời gian thực thi query, chịu trần phía server |
| **limit** | Không | 100 | Số series tối đa trả về với vector/matrix; **0** nghĩa không giới hạn bởi tham số này |
| **lookback_delta** | Không | 2m hoặc 120 | Ghi đè lookback cho query này |
| **stats** | Theo phiên bản | true hoặc all | Thêm thống kê thực thi nếu phiên bản hỗ trợ |

**query** là PromQL, không phải SQL. Biểu thức chứa dấu cách, ngoặc, dấu nháy, ký tự **=**, **+** và regex phải được **URL-encode/form-encode**.

**time** nhận **RFC3339** hoặc **Unix timestamp tính bằng giây**, có thể có phần thập phân cho độ chính xác dưới giây.

**timeout** phải là duration hợp lệ và dương. Timeout do client yêu cầu có thể bị giới hạn bởi cấu hình Prometheus; không được dùng nó để vượt thời gian tối đa của server.

**limit** chỉ giới hạn **số series trong output** với vector/matrix. Nó **không** bắt query engine ngừng quét raw data sau 100 series và không phải cách tìm top N có thứ tự. Với scalar/string, limit không có tác dụng. Muốn xếp hạng dùng **topk()** hoặc toán tử sắp xếp phù hợp.

**lookback_delta** kiểm soát khoảng tìm sample cho instant selectors, không làm tăng retention và không hồi sinh series stale. Giá trị nhận dạng duration hoặc số giây tùy tài liệu phiên bản.

### 2.2. GET và POST

GET:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up'
~~~

POST gửi form URL-encoded:

~~~bash
curl -sS -X POST 'http://localhost:9090/api/v1/query' \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=up'
~~~

**POST đến endpoint này vẫn là truy vấn đọc**, không tự ghi metrics vào TSDB. POST hữu ích khi biểu thức quá dài cho giới hạn URL; tuy vậy proxy và lớp observability vẫn có thể log nội dung POST body. Không đưa credentials hoặc dữ liệu nhạy cảm vào metric labels/query.

### 2.3. Mặc định và tính tái lập

Hai lần gọi:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up'
~~~

có thể trả giá trị khác nhau vì thời điểm T mặc định thay đổi và các targets vừa được scrape ở các thời điểm khác nhau.

Nếu muốn so sánh trong một báo cáo hoặc debug incident, hãy **khai báo T tường minh**, ghi lại PromQL, server/datasource, Prometheus version, timezone, query timeout và điều kiện retention/ingestion.

### 2.4. Thời điểm đánh giá không phải khoảng thời gian

Với **/api/v1/query**, tham số quan trọng là **time**. Endpoint không cần **start/end/step** để chạy nhiều mốc. **/api/v1/query_range** là lựa chọn dành cho các lần đánh giá trải dọc một khoảng thời gian, được so sánh ở mục 8.

## 3. Gửi yêu cầu thực tế

Những câu lệnh dưới đây **chỉ đọc** từ một Prometheus giả định tại localhost:9090. Không cần sửa rule file, retention hay dữ liệu TSDB.

### 3.1. GET với evaluation time mặc định

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus"}'
~~~

Nếu job prometheus có mặt trong hệ thống, result có thể có một hoặc nhiều samples. Nếu không có, API vẫn có thể trả **status=success** cùng **result=[]**.

### 3.2. GET với RFC3339

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'time=2025-01-01T00:00:00Z'
~~~

Đây là mốc lịch sử cố định **2025-01-01T00:00:00 UTC**, không phải hiện tại. Nếu retention không còn dữ liệu đó, output rỗng là hợp lý và không chứng minh checkout chưa từng tồn tại.

### 3.3. GET với Unix seconds

Mốc tương đương:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'time=1735689600'
~~~

**1735689600** là số giây Unix của **2025-01-01T00:00:00Z**. Tránh nhầm **giây** với **mili-giây** trong JavaScript: **1735689600000** không phải tham số seconds đúng.

### 3.4. Phần thập phân của seconds

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up' \
  --data-urlencode 'time=1735689600.500'
~~~

Đây là **2025-01-01T00:00:00.500Z**, không phải 500 giây sau đó.

### 3.5. POST với query phức tạp

~~~bash
curl -sS -X POST 'http://localhost:9090/api/v1/query' \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=sum by (job) (rate(http_requests_total{environment="production"}[5m]))' \
  --data-urlencode 'time=1735689600' \
  --data-urlencode 'timeout=10s' \
  --data-urlencode 'limit=100'
~~~

Rate dùng raw samples ở khoảng 5 phút trước T; sum nhóm theo job; result chỉ là **một lần đánh giá tại T**. **limit=100** chỉ giới hạn output và không khiến raw selector bỏ qua samples thứ 101 khi tính aggregate.

### 3.6. PowerShell trong môi trường Windows

Trong Windows PowerShell 5.1, **curl** có thể là alias của **Invoke-WebRequest**, không phải executable curl.exe. Có thể gọi API bằng:

~~~powershell
$params = @{
  Method = 'Post'
  Uri = 'http://localhost:9090/api/v1/query'
  ContentType = 'application/x-www-form-urlencoded'
  Body = @{
    query = 'sum by (job) (up)'
    time = '2025-01-01T00:00:00Z'
    timeout = '10s'
  }
}

$response = Invoke-RestMethod @params
$response.status
$response.data.resultType
$response.data.result
~~~

Nếu muốn curl theo cú pháp Bash trên Windows, sử dụng **curl.exe** và đúng quy tắc quoting của shell hiện tại. Mốc lịch sử trên phải nằm trong retention của Prometheus được thử mới có samples.

### 3.7. Yêu cầu chỉ đọc vẫn có thể tạo tải

Một query rộng như **sum(rate(metric[30d]))** trên hàng triệu series có thể tốn CPU/RAM/IO dù không sửa dữ liệu. Vì vậy môi trường production cần giới hạn query concurrency, timeout, truy cập qua reverse proxy/TLS/auth và tránh thí nghiệm query quá rộng trên shared Prometheus.

Không lộ URL có token, query chứa nhãn thông tin nhạy cảm hoặc response nội bộ ra báo cáo công khai.

## 4. Đọc JSON response: vector, scalar, matrix và native histogram

### 4.1. Cấu trúc JSON chung

Một phản hồi thành công từ API có dạng:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  }
}
~~~

**status** ở cấp ngoài là tình trạng xử lý của API, không phải nhãn metric **status** trong PromQL và không phải **up** của target.

**data.resultType** cho biết dạng kết quả PromQL. **data.result** là payload cần đọc theo đúng kiểu đó. Không dùng quy tắc “mọi response thành công đều có result[0].value” vì scalar, matrix và native histogram có cấu trúc khác.

### 4.2. Một instant vector kết quả float

Giả sử truy vấn tại T=**1735689600**:

~~~promql
up{job="checkout"}
~~~

Và giả định data availability tại T có hai targets. JSON minh họa:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {
          "__name__": "up",
          "job": "checkout",
          "instance": "checkout-a:9090"
        },
        "value": [1735689600, "1"]
      },
      {
        "metric": {
          "__name__": "up",
          "job": "checkout",
          "instance": "checkout-b:9090"
        },
        "value": [1735689600, "0"]
      }
    ]
  }
}
~~~

Các mảng **value** có dạng:

~~~text
[evaluation_timestamp_unix_seconds, "float_sample_value"]
~~~

**"1"** và **"0"** là chuỗi JSON, không phải các số JSON nguyên bản. Khi dùng trong chương trình, cần chuyển đổi có kiểm tra.

**Điểm quan trọng:** timestamp trong cặp value thường là **evaluation time** của kết quả, không nhất thiết timestamp raw sample. Ví dụ result của checkout-a có **value[0]=1735689600**, nhưng sample thực tế được chọn có thể được scrape **15 giây trước**.

### 4.3. Một scalar không có metric labels

Truy vấn:

~~~promql
time()
~~~

là một biểu thức scalar trả thời gian đánh giá tính bằng Unix seconds. Với T=1735689600, JSON minh họa:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "scalar",
    "result": [1735689600, "1735689600"]
  }
}
~~~

**data.result** là một mảng **[timestamp, "value"]**, không phải danh sách các đối tượng metric. Một client dùng vòng lặp **for each result[] as metric** cho mọi resultType sẽ đọc sai scalar.

Muốn chuyển scalar thành instant vector trong PromQL để tương tác với một số phép vector, có thể dùng:

~~~promql
vector(time())
~~~

Kết quả là một vector với một sample không nhãn có value bằng T.

### 4.4. Range vector tại một T có thể trả matrix

Truy vấn:

~~~promql
up{job="checkout",instance="checkout-a:9090"}[1m]
~~~

với endpoint **/api/v1/query** có thể trả:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "matrix",
    "result": [
      {
        "metric": {
          "__name__": "up",
          "job": "checkout",
          "instance": "checkout-a:9090"
        },
        "values": [
          [1735689555, "1"],
          [1735689570, "1"],
          [1735689585, "1"],
          [1735689600, "1"]
        ]
      }
    ]
  }
}
~~~

Các mốc thời gian trong **values** là raw samples thuộc cửa sổ, không phải các timestamps được query_range sinh theo step. Tên endpoint vẫn là **query**, nhưng vì biểu thức trả range vector nên **resultType=matrix**.

Trong PromQL, range **[1m]** là khoảng **mở ở đầu, đóng ở cuối** đối với samples trong cửa sổ: sample đúng mốc T-1m bị loại, sample đúng T được tính. Nếu không có các sample timestamp trên thực tế, không tự kỳ vọng JSON mẫu này xuất hiện.

### 4.5. Native histogram trong instant vector

Khi sample là native histogram thay vì float, một phần tử vector có thể dùng khóa **histogram** thay cho **value**:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {
          "__name__": "request_duration_seconds",
          "service": "checkout"
        },
        "histogram": [
          1735689600,
          {
            "count": "100",
            "sum": "21.5",
            "buckets": [
              [0, "0.0", "0.1", "30"],
              [0, "0.1", "0.5", "70"]
            ]
          }
        ]
      }
    ]
  }
}
~~~

Đây là JSON **minh họa cấu trúc**, không phải benchmark phân phối latency thật. Các bucket boundaries và quy tắc đóng/mở phải được giải mã theo schema native histogram.

Với matrix chứa native histograms, khóa thường là **histograms** (số nhiều), tương tự **values** cho float series. Một client hỗ trợ metrics hiện đại cần kiểm tra có **value** hay **histogram** (hoặc values/histograms đối với matrix), không giả định mọi sample đều là float.

### 4.6. Khi result rỗng, đừng ép về 0

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  }
}
~~~

Có nhiều nguyên nhân có thể dẫn tới vector rỗng:

- Metric/labelset chưa từng tồn tại.
- Time T nằm ngoài retention.
- Sample gần nhất vượt lookback, hoặc đã có stale marker.
- Regex/labels trong selector không khớp.
- Phép so sánh không có phần tử thỏa điều kiện.
- Phép chia vector-vector không có cặp ghép.
- Hàm rate thiếu đủ samples ở window.
- Rules chưa được đánh giá thành công ở thời gian đó.

**result=[]** khác với:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {"__name__": "up", "instance": "checkout-a:9090"},
        "value": [1735689600, "0"]
      }
    ]
  }
}
~~~

Trường hợp thứ hai có một sample **thực sự bằng 0**. Trong runbook, phải điều tra khác nhau: scrape failed của target còn quản lý so với thiếu series/dữ liệu.

### 4.7. Warnings và infos có thể đi kèm success

Ví dụ cấu trúc minh họa:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  },
  "warnings": [
    "A query warning returned by the engine"
  ],
  "infos": [
    "An informational annotation returned by the engine"
  ]
}
~~~

Hai chuỗi trên chỉ minh họa vị trí trường, **không phải thông báo lỗi chính xác của Prometheus**. Các annotations có thể xuất hiện khi một phép toán có dữ liệu không tương thích, một nhóm mẫu bị bỏ qua hoặc engine phát hiện vấn đề khác không cản trở toàn bộ truy vấn.

Client production nên log/tổng hợp warnings/infos theo cách không làm lộ nhãn nhạy cảm. **Không coi warning là HTTP 5xx**, và không coi HTTP 200 thành công là bằng chứng mọi sample đã được xử lý hoàn hảo.

### 4.8. Thứ tự kết quả không bảo đảm

Với instant vector, các phần tử **không được bảo đảm theo thứ tự cố định** nếu query không dùng hàm sắp xếp thích hợp. Không giả định **result[0]** luôn là instance có giá trị cao nhất, hoặc là một service cụ thể.

Muốn tìm một phần tử theo job/instance, hãy chọn bằng **metric labels**. Muốn top N theo giá trị, viết PromQL **topk(N, ...)**, không lấy N phần tử đầu của một query không sắp xếp.

## 5. Chọn mốc thời gian chính xác: UTC, RFC3339 và Unix seconds

### 5.1. Một mốc có thể viết theo nhiều cách

Chọn mốc chuẩn:

~~~text
UTC:        2025-01-01T00:00:00Z
Unix:       1735689600 giây
UTC+07:00:  2025-01-01T07:00:00+07:00
~~~

Ba biểu diễn trỏ đến **cùng một instant T**, không phải ba lần scrape khác nhau. Khi gửi RFC3339 có ký tự **+** trong offset, dùng **--data-urlencode** hoặc encoder tương đương để tránh **+** bị diễn giải thành dấu cách trong form URL encoding.

### 5.2. Lỗi quy đổi timezone phổ biến

Giả sử một incident xảy ra lúc **07:00 giờ Việt Nam**, tức UTC+07:00. Nếu nhập:

~~~text
time=2025-01-01T07:00:00Z
~~~

thì đang query **07:00 UTC**, tương ứng **14:00 tại Việt Nam**, lệch 7 giờ so với sự kiện.

Đúng với cùng sự kiện là:

~~~text
time=2025-01-01T07:00:00+07:00
~~~

hoặc:

~~~text
time=2025-01-01T00:00:00Z
~~~

Khi có thể, lưu timestamp UTC hoặc epoch seconds ở hệ thống tự động, và chuyển timezone **chỉ tại giao diện hiển thị**.

### 5.3. Unix milliseconds trong JavaScript

Một cách chuyển epoch milliseconds thành seconds trong JavaScript:

~~~javascript
const when = new Date("2025-01-01T00:00:00Z");
const unixSeconds = when.getTime() / 1000; // 1735689600
~~~

**Date.getTime()** trả mili-giây. Truyền thẳng kết quả đó vào time của Prometheus mà không chia 1000 là lỗi chuyển đổi đơn vị.

### 5.4. time() là đồng hồ của biểu thức

~~~promql
time()
~~~

trả Unix seconds tương ứng evaluation time T. Có thể dùng nó kiểm tra một yêu cầu query ở mốc cố định:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=time()' \
  --data-urlencode 'time=1735689600'
~~~

Kết quả scalar dự kiến có value **1735689600**, miễn API/engine chạy đúng. Thao tác này kiểm tra Prometheus hiểu tham số time theo mốc mong muốn, **không kiểm tra có sample metric ở mốc đó**.

### 5.5. timestamp(metric) không giống time()

Nếu sample gần nhất của **up{instance="checkout-a:9090"}** được scrape lúc **T-15s**, query:

~~~promql
timestamp(up{instance="checkout-a:9090"})
~~~

có thể cho sample value bằng timestamp raw sample:

~~~text
1735689585
~~~

Tại cùng evaluation time T=1735689600, phần timestamp trong JSON output **value[0]** vẫn có thể là T, còn phần giá trị **value[1]** là **"1735689585"**.

Đó là cách tách biệt:

- **time()** → thời điểm engine đánh giá.
- **timestamp(metric)** → timestamp của sample thực tế được selector chọn.
- **value[0] của API response** → mốc gắn với sample kết quả query.

### 5.6. Chênh lệch giữa T và raw sample có ý nghĩa gì?

Một phép tham khảo:

~~~promql
time() - timestamp(up{job="checkout"})
~~~

cho biết tuổi của sample **up** được chọn tính bằng giây, ở thời điểm đánh giá. Ví dụ **15** nghĩa sample gần nhất cách T khoảng 15 giây.

Tuy nhiên nếu target biến mất khỏi instant vector do stale/lookback, nó **không tạo sample tuổi vô hạn**; phần tử đó vắng luôn. Muốn giám sát mất target phải có inventory và alert riêng, không chỉ tính tuổi trên những series còn hiện diện.

### 5.7. Query thời điểm tương lai hoặc ngoài retention

Nếu gửi time nằm ở tương lai xa, instant selector có thể không có sample nào trong lookback, dù **time()** vẫn trả T bạn yêu cầu. Nếu chọn T quá xa trong quá khứ, TSDB có thể đã xóa blocks theo retention.

Không dùng một query empty để kết luận workload ngừng hoạt động tại mốc đó khi chưa xác nhận **retention, dữ liệu đã ingest, lookback, stale** và thời gian hệ thống.

## 6. Lookback và staleness: vì sao T không có dữ liệu?

### 6.1. Quy tắc chọn sample gần nhất

Trong cách dùng instant selector thông thường, engine tìm **sample mới nhất tại hoặc trước T** trong một khoảng lookback. Lookback mặc định thường là **5 phút** và có thể được điều chỉnh bằng cấu hình hoặc tham số **lookback_delta** của truy vấn.

Nếu sample quá cũ, series không được trả. Nếu có **stale marker** mới hơn sample hợp lệ, engine cũng ngừng xem series đó hiện diện sau mốc stale.

**Không hiểu lookback là cơ chế tự gia hạn thời gian sống của ứng dụng**: nó chỉ là quy tắc PromQL chọn dữ liệu đã được quan sát.

### 6.2. Bảng tình huống tại T cố định

Giả sử:

~~~text
T = 2025-01-01T00:00:00Z = 1735689600
Lookback = 5 phút
~~~

| Series | Sample cuối | Giá trị | Tình trạng tại T |
|---|---|---:|---|
| checkout-a | 23:59:45Z (T-15s) | 1 | Có thể chọn, còn trong lookback |
| checkout-b | 23:56:00Z (T-4m) | 0 | Có thể chọn nếu không có stale marker |
| checkout-c | 23:54:00Z (T-6m) | 1 | Quá lookback, vắng |
| checkout-d | 23:59:30Z (T-30s) | 1 | Có stale marker ở 23:59:55Z, nên vắng |

Bảng được xây dựng để suy luận cơ chế PromQL, **không phải snapshot của hệ thống thật**.

Checkout-b có thể xuất hiện với up=0 đã cũ bốn phút nếu không có mẫu hay marker mới hơn. Không suy ra checkout-b vừa thất bại đúng lúc T chỉ từ giá trị 0 này.

### 6.3. Điều chỉnh lookback_delta

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'time=1735689600' \
  --data-urlencode 'lookback_delta=1m'
~~~

Với bảng trên, checkout-b có sample cuối T-4m, nên **không còn được chọn** khi lookback=1m. Checkout-a vẫn có thể được chọn. Checkout-d vẫn vắng do stale marker. Checkout-c cũng vắng.

Đây là thay đổi **quy tắc hiển thị dữ liệu cũ**, không phải khắc phục scrape thất bại hoặc tái tạo samples.

### 6.4. Stale marker khác với sample 0

Khi một target còn được scrape nhưng scrape lỗi, Prometheus có thể cập nhật **up=0**, đồng thời metrics ứng dụng không còn sample mới và có thể bị đánh dấu stale theo hành vi scrape.

Khi target bị xóa khỏi discovery, các series gắn với target có thể bị đánh dấu stale và biến mất khỏi instant queries. Một query:

~~~promql
sum by (job) (up{job="checkout"})
~~~

chỉ cộng các **up series hiện diện**, không tự biết số targets lẽ ra phải có trong inventory. Một job mất hết targets có thể trả **empty vector** thay vì sample 0.

### 6.5. Rate window không giống lookback instant selector

~~~promql
up{job="checkout"}
~~~

lấy sample tại hoặc trước T theo lookback/staleness.

~~~promql
count_over_time(up{job="checkout"}[5m])
~~~

đếm số samples trong cửa sổ năm phút của từng series, **không phải số targets hay số lần ứng dụng hoạt động tốt**. Range selector xem nhiều samples trong window, xử lý stale markers khác với instant selector.

~~~promql
rate(http_requests_total{job="checkout"}[5m])
~~~

cần đủ samples Counter trong cửa sổ để tính tốc độ. Một series không xuất hiện ở instant selector vẫn có thể có samples lịch sử trong range vector; không dùng sự tồn tại của giá trị rate trong một window làm bằng chứng target **đang up tại T**.

### 6.6. Lỗi hay gặp khi “chữa” dữ liệu thiếu

- Đổi lookback từ 5 phút lên 1 giờ để biểu đồ không trống: có thể hiển thị dữ liệu cũ như trạng thái mới.
- Thêm **or vector(0)** cho mọi query: có thể che scrape failure bằng số 0.
- Chỉ dùng **avg(up)** để đo uptime: mẫu số là số target series **còn hiện diện**, không phải số targets dự kiến.
- Truy vấn lúc T nhưng quên kiểm tra ingest delay: query chạy trước khi samples đến có thể khác query chạy lại sau đó.

Cần giám sát scrape health, discovery inventory và data freshness riêng với ý nghĩa metric ứng dụng.

## 7. Viết PromQL đúng ở một thời điểm T: rate, offset và @

### 7.1. Kiểm tra trạng thái scrape

~~~promql
up{job="checkout"}
~~~

trả tất cả samples up còn hợp lệ trong lookback ở T.

~~~promql
up{job="checkout"} == 0
~~~

chỉ giữ các target còn series **up** nhưng có giá trị **0**. Phép so sánh không có **bool** lọc các giá trị không thỏa điều kiện; nó không tự biến những series up=1 thành 0.

~~~promql
count by (job) (up{job="checkout"})
~~~

đếm số up series hiện diện theo job.

~~~promql
sum by (job) (up{job="checkout"})
~~~

đếm số targets scrape thành công **trong tập up series hiện diện**, vì mỗi series up mang giá trị 0 hoặc 1. Phép sum này không biết số targets đã bị xóa khỏi service discovery.

### 7.2. Query tỷ lệ scrape thành công của các targets hiện diện

~~~promql
avg by (job) (up{job="checkout"})
~~~

Ở một thời điểm T, **avg(up)** có thể bằng 0,75 nếu trong bốn targets có up series, ba targets up=1 và một target up=0. Đây **không phải SLA uptime 30 ngày**, và không tự phát hiện target thứ năm đã biến mất hoàn toàn khỏi discovery.

Để có một SLA availability đáng tin, cần xác định expected targets, lịch sử samples và chiến lược xử lý missing/stale phù hợp.

### 7.3. Query throughput vẫn là instant query

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="production"
  }[5m])
)
~~~

Tại T, Prometheus sử dụng Counter samples trong cửa sổ **(T-5m, T]**, ước lượng rate cho từng series (có xử lý reset), rồi cộng các rates theo service. Nó trả **một giá trị tại T cho mỗi service**, không phải một chuỗi 5 phút points từ API.

**Rate trước sum** là thứ tự quan trọng đối với Counter có reset riêng theo instance. Nếu cộng raw Counter trước rồi rate, lần restart một instance có thể bị hiểu sai hoặc tạo spike giả.

### 7.4. Kiểm tra lỗi/throughput ratio với cùng T

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="production",
    status_class="5xx"
  }[5m])
)
/
on(service)
sum by (service) (
  rate(http_requests_total{
    environment="production"
  }[5m])
)
~~~

Tử và mẫu được đánh giá tại **cùng T và cùng cửa sổ 5 phút**, với grouping labels tương thích. Nếu đang có nhiều clusters hoặc tenants dùng cùng tên service, phải giữ thêm các nhãn phân biệt nguồn trong **by** và **on**.

Nếu tử số không tồn tại vì không có Counter series 5xx, kết quả có thể rỗng dù mẫu số có traffic. Không mặc định rỗng = 0% lỗi mà không kiểm tra instrumentation và telemetry availability.

### 7.5. Phép tính Histogram tại một instant

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{
      environment="production"
    }[5m])
  )
)
~~~

Dù truy vấn dùng buckets và cửa sổ [5m], đây vẫn là **instant query** tính một p95 ước lượng tại T cho mỗi service.

Lưu ý classic histogram cần giữ nhãn **le** trước khi gọi **histogram_quantile()**. Giá trị p95 là **đơn vị giây** nếu metric duration_seconds có đơn vị seconds, không phải phần trăm.

### 7.6. offset dịch điểm lấy dữ liệu của selector

~~~promql
up{job="checkout"} offset 5m
~~~

Khi API đánh giá ở T, selector lấy dữ liệu tương ứng **T-5 phút**, không phải T. Tương tự:

~~~promql
rate(http_requests_total{job="checkout"}[5m] offset 1h)
~~~

đánh giá rate trên một cửa sổ năm phút **cách T một giờ**.

**offset** gắn ngay sau selector hoặc range selector. Ví dụ hợp lệ:

~~~promql
sum(up{job="checkout"} offset 5m)
~~~

Không viết:

~~~promql
sum(up{job="checkout"}) offset 5m
~~~

vì offset không áp dụng ở vị trí đó trên biểu thức tổng hợp.

### 7.7. Tham số API time và offset không hoàn toàn giống nhau

Xét query:

~~~promql
up{job="checkout"} offset 5m
~~~

được đánh giá tại **time=T**. Với riêng selector đó, dữ liệu được lấy tương tự cách query **up{job="checkout"}** tại **T-5m**, nếu bỏ qua các khác biệt do ngữ cảnh.

Nhưng với biểu thức:

~~~promql
time() - timestamp(up{job="checkout"} offset 5m)
~~~

**time() vẫn trả T**, trong khi selector đọc sample quanh **T-5m**. Nếu thay **toàn bộ API time=T-5m**, giá trị time() cũng đổi. Do đó hai cách không tương đương đối với biểu thức có hàm phụ thuộc evaluation time hoặc nhiều selectors dùng offsets khác nhau.

### 7.8. @ khóa evaluation time của selector

PromQL hỗ trợ cú pháp **@** trên selector:

~~~promql
up{job="checkout"} @ 1735689600
~~~

Nó cố định timestamp mà selector nhìn dữ liệu ở mốc **2025-01-01T00:00:00Z**. Khi gọi API mà không truyền time, selector được neo theo @ nhưng những thành phần khác như **time()** vẫn phụ thuộc outer evaluation time.

Ví dụ:

~~~promql
sum(up{job="checkout"} @ 1735689600)
~~~

là hợp lệ; còn:

~~~promql
sum(up{job="checkout"}) @ 1735689600
~~~

không hợp lệ vì @ không gắn vào phép sum.

Range selector có thể dùng:

~~~promql
rate(http_requests_total[5m] @ 1735689600)
~~~

và kết hợp offset khi cần:

~~~promql
rate(http_requests_total[5m] @ 1735689600 offset 1h)
~~~

Ở ví dụ cuối, cửa sổ range được neo **một giờ trước mốc @**, không phải một giờ trước thời điểm HTTP request được gửi.

### 7.9. @ start() và @ end() trong instant query

~~~promql
up @ start()
~~~

~~~promql
up @ end()
~~~

Với **instant query**, **start()** và **end()** đều được giải thành evaluation time T, không tạo hai giá trị “đầu và cuối một ngày”. Với **range query**, chúng lần lượt là các mốc start/end của dải được yêu cầu và có thể giữ nguyên qua nhiều bước.

### 7.10. Một quy tắc bảo toàn tính tái hiện

Khi debug một dashboard hoặc alert, nên ghi lại:

~~~text
PromQL expression nguyên văn
API endpoint
Evaluation timestamp T
Prometheus/backend và phiên bản
Cửa sổ range selectors
offset/@ modifiers
Các label selectors
Datasource, HA dedup và mức trễ ingestion
~~~

Nếu chỉ ghi lại “query tại 07:00” nhưng không có timezone, expression và backend, rất khó chứng minh vì sao lần chạy lại cho kết quả khác.

## 8. /api/v1/query và /api/v1/query_range khác nhau ra sao?

### 8.1. Hai endpoint có nhiệm vụ khác nhau

| Tiêu chí | /api/v1/query | /api/v1/query_range |
|---|---|---|
| Số evaluation instants | Một T | Nhiều T từ start đến end theo step |
| Tham số thời gian | **time** (tùy chọn) | **start, end, step** |
| Mục tiêu phổ biến | Health snapshot, tra cứu một mốc, automation | Vẽ biểu đồ, phân tích xu hướng |
| Dữ liệu kết quả | vector/scalar/matrix/string tùy expression | Thường matrix cho dải đánh giá |
| Query dùng rate([5m])? | Có | Có |
| Tính toán tại một giây tùy chọn? | Có | Một trong nhiều steps |
| Rủi ro khi step quá dày | Không có step nhưng expression vẫn có thể nặng | Rất nhiều evaluations và output points |

### 8.2. Cùng biểu thức, cách đánh giá khác nhau

Instant:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=sum(rate(http_requests_total[5m]))' \
  --data-urlencode 'time=1735689600'
~~~

Range:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query_range' \
  --data-urlencode 'query=sum(rate(http_requests_total[5m]))' \
  --data-urlencode 'start=2024-12-31T23:50:00Z' \
  --data-urlencode 'end=2025-01-01T00:00:00Z' \
  --data-urlencode 'step=1m'
~~~

Range query đánh giá biểu thức tại nhiều mốc từ start đến end (có tính các điểm cuối theo bước phù hợp). Nó **không có nghĩa** hàm rate([5m]) được tính một lần rồi lặp lại trên mọi points; mỗi evaluation step có cửa sổ quá khứ tương ứng.

### 8.3. Ví dụ số evaluation timestamps

Nếu:

~~~text
start = 2025-01-01T00:00:00Z
end   = 2025-01-01T00:10:00Z
step  = 1m
~~~

sẽ có **11 mốc đánh giá** nếu đủ cả hai đầu và bước chia đều đoạn: 00:00, 00:01, …, 00:10.

Trong khi đó:

~~~text
/api/v1/query?query=up&time=2025-01-01T00:10:00Z
~~~

chỉ đánh giá **một mốc 00:10**. Không sử dụng query_range để hỏi “target nào đang down ngay lúc này?” nếu không cần cả chuỗi thời gian.

### 8.4. Instant query với range selector khác range query

Ba biểu thức/yêu cầu:

1. **query=up** → vector các giá trị hiện diện tại T.
2. **query=up[5m]** → matrix raw samples trong năm phút trước T.
3. **query_range=up**, start/end/step → matrix các **giá trị tức thời được lấy lại tại nhiều T**.

Chúng có thể cho JSON resultType trông giống nhau nhưng **khác cách chọn timestamps**. Khi cần kiểm tra raw samples bị miss scrape, cách 2 có thể giúp xem chúng thực sự tồn tại ở mốc nào; cách 3 phục vụ biểu đồ theo steps.

### 8.5. Truy vấn lịch sử có thể khác kết quả chạy ngày xưa

Nếu query một mốc T trong quá khứ khi dữ liệu đã đến muộn, cấu hình relabeling thay đổi, hoặc backend remote đã hoàn thiện ingest, kết quả hôm nay tại T có thể khác kết quả một client nhìn thấy **ngay vào ngày T**. Vì vậy tính tái lập cần ghi rõ trạng thái dữ liệu backend, không chỉ timestamp.

Không tự xem **query tại T** như snapshot bất biến đã được lưu từ đúng thời gian T, trừ khi kiến trúc có bảo đảm đó.

## 9. HTTP status, Prometheus status và các nhóm lỗi

### 9.1. Ba lớp trạng thái cần đọc

Một client phải tách:

1. **HTTP status code** của request (200, 400, 422, 503…).
2. **JSON status** do API trả: **success** hoặc **error**.
3. **Metric sample values**: up=0, tỷ lệ lỗi, NaN, Inf, hay result=[].

**HTTP 200 không đồng nghĩa up=1.** Một truy vấn có thể thành công và trả metric cho thấy ứng dụng down. Ngược lại HTTP 503 của API cho biết query bị timeout/abort, không trực tiếp chứng minh checkout bị lỗi.

### 9.2. Mã lỗi phổ biến theo tài liệu Prometheus

| HTTP code | Ý nghĩa phổ biến | Ví dụ nguyên nhân |
|---|---|---|
| **2xx** | Request API xử lý thành công | Có result hoặc result=[] |
| **400 Bad Request** | Tham số thiếu hoặc không hợp lệ | Thiếu query, timestamp parse không hợp lệ |
| **422 Unprocessable Entity** | Biểu thức không thể thực thi | Lỗi biểu thức PromQL hoặc matching/type evaluation |
| **503 Service Unavailable** | Query timeout hoặc bị abort | Expression quá tốn tài nguyên, timeout/cancel |

Những lỗi xảy ra **trước khi request vào API handler** (proxy, authentication, routing) có thể trả mã khác như 401, 403, 404, 429, 502 tùy kiến trúc. Không kỳ vọng mọi lỗi đều được bọc JSON Prometheus chuẩn khi có reverse proxy phía trước.

### 9.3. Envelope khi API báo error

~~~json
{
  "status": "error",
  "errorType": "execution",
  "error": "A representative query execution failure"
}
~~~

Đây là **JSON giả lập cấu trúc**, không phải chuỗi lỗi nguyên văn Prometheus. Khi có lỗi, trường **errorType** và **error** giải thích loại và nội dung. Một số trường hợp có thể kèm data partial theo phiên bản/hành vi; không dùng dữ liệu partial như kết quả kiểm chứng đầy đủ khi status=error.

### 9.4. Ví dụ các nhóm lỗi cần phân biệt

**Sai tham số time:**

~~~bash
curl -i -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up' \
  --data-urlencode 'time=khong-phai-timestamp'
~~~

Mong đợi lỗi parse tham số, thường thuộc nhóm **400**.

**Sai PromQL:**

~~~bash
curl -i -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=sum by (job) ('
~~~

Mong đợi lỗi biểu thức; HTTP code phụ thuộc lỗi cụ thể/API version nhưng thường được biểu diễn qua errorType và JSON status=error. Không tự gán một mã HTTP duy nhất cho mọi lỗi cú pháp và lỗi runtime.

**Query quá tải hoặc timeout:**

~~~bash
curl -i -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up' \
  --data-urlencode 'timeout=1ms'
~~~

Ví dụ timeout ngắn có thể không đủ để query hoàn thành, nhưng **không được khẳng định chắc chắn up đơn giản sẽ timeout**. Cấu hình server và độ tải quyết định kết quả; không chạy thử những query gây quá tải trên production.

### 9.5. Lỗi API khác với không có dữ liệu

Một response thành công:

~~~json
{
  "status": "success",
  "data": {"resultType": "vector", "result": []}
}
~~~

**không phải exception**. Khi metric của một service không xuất hiện, client cần báo **NO_DATA** hoặc **MISSING_SERIES** tùy contract, không tự biến nó thành lỗi kết nối.

Trong một dashboard kiểm tra availability, có thể cần ba trạng thái độc lập:

~~~text
API_ERROR     = không thực thi được yêu cầu API
NO_DATA       = API thành công nhưng không có series phù hợp
SAMPLE_ZERO   = có sample hợp lệ với giá trị 0
~~~

Với metric **up**, SAMPLE_ZERO gợi ý scrape failed; với metric khác, 0 có thể là trạng thái hoàn toàn khỏe (như số errors bằng 0). Ý nghĩa số 0 phụ thuộc metric semantics.

### 9.6. Warnings/infos phải được xem cùng data

Response có thể chứa **warnings** và **infos** ngay khi **status=success**, nhất là các phép toán với dữ liệu native histograms hoặc nhóm samples không tương thích. Nếu client chỉ parse **data.result** và bỏ hoàn toàn annotations, một số trường hợp dữ liệu bị bỏ có thể âm thầm làm thay đổi dashboard.

Khi dùng results cho cảnh báo hoặc báo cáo chi phí, cần lưu warnings/infos ở mức phù hợp, không để lộ sensitive label values ra log không kiểm soát.

## 10. limit, timeout và chi phí của một truy vấn tức thời

### 10.1. Instant query vẫn có thể rất đắt

Một câu:

~~~promql
sum(
  rate(http_requests_total{environment="production"}[30d])
)
~~~

chỉ có một thời điểm đánh giá, nhưng có thể phải đọc **30 ngày Counter samples từ rất nhiều series**, nếu retention backend có đủ. **Một instant không đồng nghĩa query rẻ**.

Ví dụ quy mô giả định:

~~~text
100.000 Counter series
Scrape interval 15s
Range window [5m] ≈ 20 raw sample slots/series
~2.000.000 raw sample slots trước khi xét thiếu samples
~~~

Đây là phép ước lượng thô về khối lượng dữ liệu có thể cần xử lý, không phải số sample chính xác engine đọc hoặc CPU tiêu tốn. Query engine có index, cache, chunk processing và các tối ưu hóa khác.

### 10.2. limit là giới hạn result size, không phải bảo vệ CPU toàn diện

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up' \
  --data-urlencode 'limit=10'
~~~

có thể chỉ trả tối đa **10 series** trong result, nhưng Prometheus vẫn cần thực thi biểu thức để tính result. **Đừng dùng limit=10 để kiểm tra “mười targets lỗi nhất”**; thứ tự phần tử không được bảo đảm.

Nếu thực sự muốn top 10 mức CPU usage theo instance:

~~~promql
topk(
  10,
  sum by (instance) (
    rate(process_cpu_seconds_total[5m])
  )
)
~~~

Công thức chỉ minh họa. Process CPU seconds Counter có thể có nhiều series theo labels khác nhau; định nghĩa “top instance” cần khớp tập nguồn và nhãn.

### 10.3. timeout và client-side deadline khác nhau

~~~bash
curl --max-time 12 -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=sum(rate(http_requests_total[5m]))' \
  --data-urlencode 'timeout=10s'
~~~

- **timeout=10s**: tham số server-side query timeout, không vượt trần Prometheus.
- **--max-time 12**: hạn mức thời gian tổng của curl phía client, bao gồm kết nối/truyền dữ liệu.

Một client có thể timeout trong khi server còn xử lý/cancel query tùy kiến trúc. Nếu timeout trong proxy, HTTP code và body có thể khác lỗi Prometheus chuẩn. Không lặp retry dồn dập một truy vấn cực nặng mà chưa xử lý nguyên nhân.

### 10.4. stats nếu được hỗ trợ

Một số phiên bản Prometheus cung cấp tham số **stats=true** hoặc **stats=all** để xem thông tin thực thi, chẳng hạn timings hay sample counts. Cần kiểm tra tài liệu của phiên bản đang chạy vì response và mức độ chi tiết có thể thay đổi.

**stats không làm truy vấn rẻ hơn**, chỉ là công cụ quan sát chi phí. Dữ liệu stats có thể không có trên remote API tương thích PromQL hoặc các proxy che trường này.

### 10.5. Cardinality và truy vấn broad selector

~~~promql
{__name__=~".+"}
~~~

là selector rộng, có thể chọn số lượng series rất lớn. Dùng nó để khám phá production mà không có giới hạn hạ tầng có thể gây tải đáng kể; để xem tên metric hoặc label values nên sử dụng những endpoint metadata phù hợp và policy truy cập của hệ thống.

Khi biết job/service, chọn cụ thể:

~~~promql
up{job="checkout"}
~~~

và với Counter:

~~~promql
sum by (service) (
  rate(http_requests_total{job="checkout",environment="production"}[5m])
)
~~~

Tránh regex “mọi thứ” chỉ vì API chấp nhận một instant query. Tính đúng và hiệu năng đều tốt hơn khi scope được xác định rõ.

### 10.6. Query cache và recording rules

Nếu cùng truy vấn phức tạp được gọi liên tục bởi Grafana, có thể cân nhắc **recording rules** để tính sẵn hoặc query frontend cache tại backend hỗ trợ. Recording rule tạo thêm time series, có CPU evaluation và storage cost; không phải cứ query nhiều lần là miễn phí khi dùng rule.

Một endpoint tức thời rất nhẹ như **up{job="checkout"}** thường không cần recording rule chỉ để đọc một sample. Với rate+sum trên hàng trăm nghìn Counter series được dùng trong nhiều dashboards, việc tính sẵn có thể hợp lý sau khi đo query cost, label grouping và số series mới.

Không dùng việc tạo recording rule để che metrics nguồn bị cardinality cao do nhãn không giới hạn như request_id/raw URL; raw TSDB vẫn phải ingest các series đó.

## 11. Áp dụng instant query trong Grafana, alerts và hệ thống nhiều Prometheus

### 11.1. Một dashboard trạng thái tại thời điểm T

Bộ query dùng trong một trang kiểm tra checkout:

~~~promql
up{job="checkout"}
~~~

~~~promql
sum by (service) (
  rate(http_requests_total{
    job="checkout",
    environment="production"
  }[5m])
)
~~~

~~~promql
sum by (service) (
  rate(http_requests_total{
    job="checkout",
    environment="production",
    status_class="5xx"
  }[5m])
)
~~~

Mỗi expression được đánh giá ở T; hai expression rate dùng nhiều mẫu quá khứ trong [5m]. Nếu dashboard gọi các panel lần lượt tại những thời điểm “now” khác nhau, có thể xảy ra chênh lệch vì scrape/rule evaluation diễn ra giữa các calls. Để tạo snapshot so sánh nghiêm ngặt, các truy vấn cần dùng **cùng T** và **cùng datasource**.

### 11.2. Truy vấn tại lúc alert firing

Một alerting rule minh họa:

~~~yaml
groups:
  - name: checkout-availability
    rules:
      - alert: CheckoutTargetDown
        expr: |
          up{job="checkout",environment="production"} == 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Scrape thất bại: {{ $labels.instance }}"
~~~

Khi alert xảy ra, một kỹ sư có thể query cùng biểu thức qua **/api/v1/query** tại evaluation timestamp gần thời điểm báo động để xem output labels.

Nhưng **for: 2m** mô tả trạng thái pending/firing qua **nhiều lần rule evaluation**, nên một instant query tại T không tự tái hiện được toàn bộ lịch sử “for”. Muốn debug alert kéo dài liên tục bao lâu, phải xem nhiều evaluation timestamps, alert state và lịch sử metrics/rules.

### 11.3. Recording rule và thời điểm ghi mẫu

Giả sử rule:

~~~yaml
groups:
  - name: checkout-rate
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{
              job="checkout",
              environment="production"
            }[5m])
          )
~~~

Nếu query **service:http_requests:rate5m** tại T nằm giữa hai lần evaluation, engine có thể chọn sample recorded gần nhất còn hợp lệ. Nó không tự chạy lại rate+sum đúng tại T.

Ngược lại, query trực tiếp:

~~~promql
sum by (service) (
  rate(http_requests_total{
    job="checkout",
    environment="production"
  }[5m])
)
~~~

tính expression mới tại T. Hai giá trị có thể khác do cadence, lookback hoặc độ trễ dữ liệu; không mặc định recording rule sai khi nó có sample cũ hơn T một nhịp.

### 11.4. Grafana Instant và Range

Một panel **Stat** chỉ muốn giá trị hiện tại thường thích hợp với instant query. Panel **Time series** thường cần **query_range** để vẽ nhiều points. Tuy nhiên giao diện Grafana có thể hỗ trợ lựa chọn query type; để xác nhận endpoint thực tế, sử dụng **Query inspector**.

Biến Grafana:

~~~promql
sum(rate(http_requests_total[$__rate_interval]))
~~~

được Grafana thay trước khi gửi đến Prometheus. Nếu copy nguyên sang curl gọi trực tiếp **/api/v1/query**, Prometheus không tự biết biến **$__rate_interval**. Hãy thay bằng duration thật, chẳng hạn **[5m]**.

### 11.5. Labels, discovery và external_labels

Nhãn **job** và **instance** có thể phát sinh từ scrape target/relabeling; **environment** hoặc **cluster** có thể đến từ pipeline khác. **external_labels** trong cấu hình Prometheus chủ yếu áp dụng khi giao tiếp bên ngoài (như remote write/federation), không mặc nhiên xuất hiện trên mọi raw series trong local PromQL.

Ví dụ:

~~~promql
up{cluster="vn-a"}
~~~

có thể rỗng trên Prometheus local nếu cluster chỉ tồn tại trong external_labels, nhưng có giá trị ở backend remote sau ingest. Khi debug khác biệt, phải so **labels thực tế** ở mỗi datasource, không suy ra từ tên cấu hình.

### 11.6. Multi-cluster và HA

Nếu hai clusters có cùng **service="checkout"**, query:

~~~promql
sum by (service) (rate(http_requests_total[5m]))
~~~

có thể cộng cả hai nguồn nếu data được truy vấn chung. Trong những hệ thống cần tách cụm, dùng selectors và grouping phù hợp:

~~~promql
sum by (cluster, environment, service) (
  rate(http_requests_total{
    environment="production"
  }[5m])
)
~~~

Những labels này phải có thật trong dữ liệu được query. Trong HA, backend có thể dedup hai replicas; **bỏ nhãn replica trong một phép sum không phải dedup**, mà có thể double-count.

Ngoài ra, backend remote có thể ingest trễ nên kết quả query ở cùng T giữa local và remote khác nhau cho tới khi dữ liệu đầy đủ.

### 11.7. Bảo mật truy cập và dữ liệu nhạy cảm

Dù endpoint **/api/v1/query** có mục đích đọc, nó vẫn có thể tiết lộ nhãn, định danh máy chủ, tên service/tenant và metadata nội bộ; đồng thời query quá rộng có thể tạo áp lực tài nguyên. Trong production nên:

- Giới hạn truy cập qua mạng nội bộ, reverse proxy, TLS và authentication/authorization phù hợp.
- Dùng danh tính có quyền tối thiểu cho automation, tách quyền giữa tenants khi kiến trúc hỗ trợ.
- Áp dụng timeout, concurrency/rate limits và theo dõi query load.
- Không đưa secrets, tokens hoặc PII vào labels/query, URL logs hoặc response công khai.
- Không coi POST body chắc chắn an toàn khỏi logging; không thay TLS bằng POST.
- Không để các dashboard công khai gọi tùy ý PromQL vào backend production không có kiểm soát.

Việc API trả HTTP 200 không chứng minh tác nhân gọi có quyền xem dữ liệu từ mọi tenant; quyền phải được quản lý ở lớp kiểm soát truy cập của hệ thống.

## 12. Đọc API trong chương trình một cách chắc chắn

Một ứng dụng tự động hóa không nên chỉ lấy **data.result[0].value[1]** và kết luận. Cần phân biệt HTTP errors, JSON errors, resultType, vector rỗng, histogram sample, số không hữu hạn và dữ liệu stale.

### 12.1. Python requests: ví dụ parse an toàn

~~~python
import math
import requests

base_url = "http://localhost:9090"
query_params = {
    "query": 'up{job="checkout"}',
    "time": "2025-01-01T00:00:00Z",
    "timeout": "10s",
    "limit": "100",
}

response = requests.get(
    base_url + "/api/v1/query",
    params=query_params,
    timeout=12,
)
response.raise_for_status()

payload = response.json()
if payload.get("status") != "success":
    raise RuntimeError(payload.get("error", "Prometheus query failed"))

for warning in payload.get("warnings", []):
    print("PROMQL WARNING:", warning)

for info in payload.get("infos", []):
    print("PROMQL INFO:", info)

data = payload.get("data", {})
if data.get("resultType") != "vector":
    raise TypeError("Expected an instant vector")

rows = data.get("result", [])
if not rows:
    print("NO_DATA: no matching series at evaluation time")
else:
    for row in rows:
        labels = row.get("metric", {})

        if "histogram" in row:
            print("native histogram:", labels)
            continue

        pair = row.get("value")
        if not pair:
            continue

        evaluated_at = float(pair[0])
        sample_value = float(pair[1])

        if not math.isfinite(sample_value):
            print("Non-finite float sample:", labels, pair[1])
        else:
            print(labels, evaluated_at, sample_value)
~~~

Đây là **mã minh họa trong tài liệu**, không phải chương trình đã được thực thi trong workspace. Ví dụ chưa có cơ chế credentials/TLS production, request pooling, retries, timeout budgets và structured logging; bổ sung chúng theo tiêu chuẩn tổ chức.

Thời điểm 2025 chỉ minh họa cú pháp. Với một môi trường không còn dữ liệu ở mốc đó, **NO_DATA là kết quả có thể dự đoán**.

### 12.2. Quy trình parse theo đúng lớp

Một client production có thể kiểm tra:

1. **Kết nối** có thành công không; TCP, TLS, DNS, proxy có lỗi không?
2. **HTTP status code** có thuộc 2xx không?
3. **Body** có parse được thành JSON hay proxy trả HTML/text lỗi?
4. Trường **status** của Prometheus là success hay error?
5. **data.resultType** có đúng kiểu biểu thức mong đợi?
6. **warnings/infos** có cần ghi log hoặc làm giảm độ tin cậy không?
7. **data.result** có rỗng hay có series?
8. Mỗi sample là **value** float hay **histogram** native?
9. Giá trị float có phải NaN/Inf hay không?
10. Labels có tương ứng đúng job/instance/service/cluster cần kiểm tra không?

Khi gặp HTTP 503 từ proxy, body có thể không theo JSON schema của Prometheus. Không viết client mặc định mọi lỗi đều có **payload.errorType**.

### 12.3. JavaScript: form encoding bằng URLSearchParams

~~~javascript
const endpoint = "http://localhost:9090/api/v1/query";

const body = new URLSearchParams({
  query: 'up{job="checkout"}',
  time: "2025-01-01T00:00:00Z",
  timeout: "10s"
});

async function getInstant() {
  const response = await fetch(endpoint, {
    method: "POST",
    headers: {
      "Content-Type": "application/x-www-form-urlencoded"
    },
    body: body.toString()
  });

  if (!response.ok) {
    throw new Error("HTTP status " + response.status);
  }

  const payload = await response.json();
  if (payload.status !== "success") {
    throw new Error(payload.error || "query failed");
  }
  if (payload.data?.resultType !== "vector") {
    throw new Error("unexpected resultType");
  }
  return payload.data.result;
}
~~~

**URLSearchParams** xử lý URL encoding cho query và RFC3339 offset chứa ký tự +. Khi làm ứng dụng thật cần thêm timeout/cancellation và giới hạn số request song song.

### 12.4. Kết quả value có hai thông tin khác nhau

Một phần tử float instant vector:

~~~json
{
  "metric": {
    "__name__": "up",
    "job": "checkout",
    "instance": "checkout-a"
  },
  "value": [1735689600, "1"]
}
~~~

**value[0]** là timestamp của **sample kết quả query** tại T; **value[1]** là giá trị của biểu thức. Muốn biết raw sample được scrape lúc nào, sử dụng **timestamp(metric)** thay vì giả định value[0] trùng scrape timestamp.

Nếu query resultType=scalar, data.result trực tiếp là cặp [timestamp,"value"], không phải mảng các đối tượng metric. Nếu series chứa native histogram, cặp timestamp và histogram object nằm trong trường **histogram**, không phải **value**.

### 12.5. Retry, circuit breaker và xử lý no data

| Trạng thái | Retry ngay cùng request? | Hướng xử lý |
|---|---|---|
| HTTP 400 | Thường không | Sửa tham số/encoding |
| HTTP 422 | Thường không | Sửa PromQL hoặc matching/type |
| HTTP 503 | Có thể retry hữu hạn | Backoff, hạn mức concurrency, xem tải engine |
| Client timeout | Có thể, giới hạn | Xác minh proxy/server, không nhân tải |
| HTTP 200, result=[] | Không mặc định | Xem lookback, staleness, scope và retention |
| HTTP 200, sample=0 | Không phải lỗi API | Diễn giải theo semantics metric |
| HTTP 200, warnings/infos | Cần ghi nhận | Kiểm tra annotation và mức ảnh hưởng |

Không dùng retry loop vô hạn cho một query luôn timeout vì quá đắt; nó chỉ tăng tải. Automation nên có ba trạng thái tối thiểu **API_ERROR**, **NO_DATA**, **SAMPLE_PRESENT**, rồi gắn semantics nghiệp vụ lên SAMPLE_PRESENT.

## 13. Runbook: điều tra truy vấn sai giờ, rỗng hoặc trả số không mong muốn

### 13.1. Bảng triệu chứng và nguyên nhân

| Hiện tượng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| Query hiện tại có data, T lịch sử rỗng | T ngoài retention hoặc labelset cũ đã đổi | Kiểm tra thời điểm và dữ liệu lịch sử |
| Query ở 07:00 nhưng thấy sự kiện lúc 14:00 | Nhầm Z với UTC+07 | Ghi T bằng RFC3339 có offset hoặc Unix seconds |
| value[0] đúng T nhưng dữ liệu cũ | Lookback chọn sample gần nhất trước T | Query timestamp(metric) |
| Một target không có trong up, nhưng avg(up)=1 | Target đã mất khỏi discovery | So target inventory và stale markers |
| API 200 trả result=[] | No match, lookback, staleness, rate thiếu mẫu | Chạy selectors raw và count_over_time |
| API 400 | Sai/mất tham số hoặc time malformed | Dùng --data-urlencode, kiểm tra RFC3339 |
| API 422 | PromQL không chạy được | Đọc errorType/error |
| API 503 | Timeout/abort | Thu hẹp query, xem tải engine |
| limit=10 mà không phải top10 | Limit chỉ cắt output series | Dùng topk và grouping đúng |
| POST lỗi nhưng GET chạy | Body encoding/Content-Type khác | Dùng x-www-form-urlencoded |
| Scalar bị parse thành vector | Không kiểm tra resultType | Branch theo resultType |
| Native histogram bị coi là thiếu value | Parser chỉ hỗ trợ float | Xử lý trường histogram |
| Grafana khác curl | Khác mode, biến, datasource, T | Xem Query inspector |
| Kết quả tại cùng T thay đổi sau vài phút | Dữ liệu backend đến muộn hoặc cấu hình thay đổi | Kiểm tra ingestion lag, backend |
| API có warnings nhưng vẫn success | Query engine trả annotation | Đọc warnings/infos |

### 13.2. Bước 1 — cố định T, timezone và datasource

Ghi:

~~~text
HTTP method: GET hoặc POST
Endpoint: http://localhost:9090/api/v1/query
Expression: up{job="checkout"}
T (UTC): 2025-01-01T00:00:00Z
T (Unix seconds): 1735689600
Datasource/cluster: Prometheus đã chọn
~~~

Đây là mốc minh họa. Với incident thật, lấy T từ alert/log và chuyển chính xác sang UTC. Không chọn ngẫu nhiên “7 giờ” mà không ghi múi giờ.

### 13.3. Bước 2 — dùng time() xác nhận tham số

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=time()' \
  --data-urlencode 'time=1735689600'
~~~

Nếu scalar value đúng **1735689600**, engine đã hiểu thời điểm đánh giá. Điều này không chứng minh Prometheus có raw metrics ở mốc đó.

### 13.4. Bước 3 — kiểm tra selectors và nhãn

~~~promql
up
~~~

~~~promql
up{job="checkout"}
~~~

~~~promql
count by (job) (up)
~~~

Nếu job label khác dự tính sau relabeling, selector có thể rỗng. Nếu target bị gỡ khỏi discovery, không có up series cho target dù trước đây từng có.

### 13.5. Bước 4 — xem tuổi sample và sample có stale không

~~~promql
timestamp(up{job="checkout"})
~~~

~~~promql
time() - timestamp(up{job="checkout"})
~~~

Khi sample còn trong instant vector, phép thứ hai trả tuổi của raw sample ở T (theo giây). Nếu nó đã stale, series hoàn toàn vắng khỏi phép tính này; cần xem lịch sử qua range vector hoặc query_range và inventory.

### 13.6. Bước 5 — xem dữ liệu trong cửa sổ

~~~promql
up{job="checkout"}[5m]
~~~

~~~promql
count_over_time(up{job="checkout"}[5m])
~~~

Count_over_time trả **số raw samples trong cửa sổ**, không phải uptime ratio hay số requests. Nếu cần xem nhiều timestamps, dùng **/api/v1/query_range** với bước phù hợp và phạm vi hẹp.

### 13.7. Bước 6 — xử lý rate bị rỗng

~~~promql
rate(http_requests_total{job="checkout"}[5m])
~~~

Nếu không có output, thử:

~~~promql
count_over_time(http_requests_total{job="checkout"}[5m])
~~~

~~~promql
resets(http_requests_total{job="checkout"}[1h])
~~~

Rate Counter thông thường cần tối thiểu hai samples hợp lệ trong cửa sổ. Một series mới sinh, mất scrape hoặc nhãn thay đổi có thể thiếu đủ samples. **resets()** phát hiện Counter giảm được quan sát, không khôi phục mọi restart nếu không có scrape data.

### 13.8. Bước 7 — đọc đủ JSON và HTTP status

Ghi lại các trường:

~~~text
HTTP code
JSON status
errorType / error
data.resultType
số series trong data.result
warnings / infos nếu có
~~~

Không ghi thông tin nhạy cảm từ response vào log công khai. Nếu status=success và result=[], xử lý như NO_DATA thay vì biến thành API_ERROR.

### 13.9. Bước 8 — so Grafana, Prometheus local và remote backend

Kiểm tra:

1. Grafana đang gọi Instant hay Range, có cùng T không?
2. Query có biến Grafana đã được nội suy chưa?
3. Backend có retention đủ để query T lịch sử không?
4. Local metrics có cluster label thật hay chỉ external_labels?
5. Remote write có độ trễ hoặc HA dedup khác local không?
6. Recording rule đánh giá mỗi bao lâu, có sample tại T không?
7. Cùng biểu thức đã giữ những nhãn cần phân biệt tenant/environment chưa?

Sau khi đối chiếu những điểm này, mới xác định khác biệt phản ánh workload thực sự chứ không phải do API/scope/time.

### 13.10. Tiêu chí đóng runbook

Một cuộc điều tra có kết luận khi đã ghi **expression, T, timezone, datasource, loại kết quả, HTTP status**, xác nhận raw sample timestamp hoặc lý do mất series, và phân biệt lỗi query với lỗi scrape hay dữ liệu đến muộn. Nếu cần sửa hệ thống, sửa ở đúng tầng (instrumentation, discovery/relabeling, query, backend hoặc dashboard), không dùng zero-fill hoặc kéo lookback thật dài để che sự cố.

## 14. Thực hành: tái hiện một snapshot tại T

### 14.1. Mục tiêu và điều kiện

Lab này có hai phần:

- **Phần A:** suy luận trên dữ liệu mẫu đã cho, không cần Prometheus thật.
- **Phần B:** gọi một Prometheus được cấp quyền và chọn T **nằm trong retention** của chính môi trường đó.

Trong workflow soạn bài, tất cả đoạn code chỉ là **tài liệu minh họa**, không thực thi thử trên production, không ghi thêm tệp hay sửa TSDB.

### 14.2. Dữ liệu mô phỏng tại một thời điểm

Quy ước:

~~~text
Evaluation time T = 2025-01-01T00:00:00Z
                  = 1735689600 Unix seconds
Lookback mặc định = 5 phút
Metric           = up{job="checkout",instance="..."}
~~~

Giả sử TSDB có các thông tin sau:

| Instance | Sample hợp lệ cuối trước T | Giá trị | Thông tin bổ sung |
|---|---|---:|---|
| checkout-a | T-15s = 23:59:45Z | 1 | Không có stale marker |
| checkout-b | T-240s = 23:56:00Z | 0 | Không có stale marker |
| checkout-c | T-360s = 23:54:00Z | 1 | Không có stale marker |
| checkout-d | T-30s = 23:59:30Z | 1 | Có stale marker tại T-5s |

Đây là **dữ liệu giả định cho bài học**, không phải trạng thái sống của một Prometheus thật.

### 14.3. Tính instant selector với lookback năm phút

~~~promql
up{job="checkout"}
~~~

Tại T, kết quả giả định gồm:

~~~text
{job="checkout",instance="checkout-a"} 1
{job="checkout",instance="checkout-b"} 0
~~~

Giải thích:

- checkout-a có sample T-15s, còn trong lookback.
- checkout-b có sample T-4m, vẫn còn trong lookback nếu không có stale marker.
- checkout-c có sample T-6m, quá lookback.
- checkout-d có stale marker mới hơn raw sample, nên không còn hiện diện.

**Số series output = 2, không phải 4**. Không tự tạo giá trị 0 cho checkout-c/d.

### 14.4. JSON response cho A/B

Trong ví dụ mô phỏng, response của instant query có thể tương đương:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {
          "__name__": "up",
          "job": "checkout",
          "instance": "checkout-a"
        },
        "value": [1735689600, "1"]
      },
      {
        "metric": {
          "__name__": "up",
          "job": "checkout",
          "instance": "checkout-b"
        },
        "value": [1735689600, "0"]
      }
    ]
  }
}
~~~

**Cả hai result samples mang timestamp đánh giá T** dù raw samples xuất hiện ở T-15s và T-240s. Kết quả không nhất thiết xuất hiện theo thứ tự A/B trong một API thực tế.

### 14.5. Tính aggregation tại T

~~~promql
count(up{job="checkout"})
~~~

Kỳ vọng scalar-like instant-vector output có **giá trị 2** (một phần tử vector không nhãn), vì có hai series hiện diện. Không nhầm **count()** (aggregation, trả vector) với việc đọc trường **data.result** của API có hai phần tử.

~~~promql
sum(up{job="checkout"})
~~~

Kỳ vọng **1**, vì 1+0=1.

~~~promql
avg(up{job="checkout"})
~~~

Kỳ vọng **0,5**, vì (1+0)/2=0,5. Đây là tỷ lệ targets scrape thành công **trên hai targets hiện diện trong dữ liệu giả định**, không phải tỷ lệ của toàn bộ bốn targets dự kiến.

~~~promql
up{job="checkout"} == 0
~~~

Chỉ giữ checkout-b (với sample value 0), vì so sánh không có bool lọc checkout-a nhưng không sinh phần tử cho checkout-c/d.

### 14.6. Tính tuổi raw sample

~~~promql
timestamp(up{job="checkout"})
~~~

Kỳ vọng:

~~~text
checkout-a: 1735689585
checkout-b: 1735689360
~~~

Và:

~~~promql
time() - timestamp(up{job="checkout"})
~~~

trả:

~~~text
checkout-a: 15 giây
checkout-b: 240 giây
~~~

Lúc này có thể thấy sample của checkout-b đã cũ bốn phút, nên việc nó xuất hiện với up=0 không có nghĩa Prometheus vừa scrape thất bại đúng tại T.

### 14.7. Thay đổi lookback_delta thành một phút

Truy vấn:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'time=1735689600' \
  --data-urlencode 'lookback_delta=1m'
~~~

Với dữ liệu mô phỏng:

~~~text
checkout-a: vẫn có sample T-15s
checkout-b: vắng vì sample T-240s quá 1 phút
checkout-c: vắng vì quá thời gian
checkout-d: vắng vì stale marker
~~~

Kết quả chỉ còn checkout-a với value 1. Do đó:

~~~promql
avg(up{job="checkout"})
~~~

tại T với lookback 1m sẽ có giá trị **1**, dù **không có bằng chứng mọi checkout instances khỏe hơn**. Chỉ có tập input thay đổi. Đây là lý do không dùng avg(up) trên các targets hiện diện làm đại diện duy nhất cho availability toàn hệ thống.

### 14.8. Thử time() với hai cách biểu diễn mốc T

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=time()' \
  --data-urlencode 'time=2025-01-01T00:00:00Z'
~~~

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=time()' \
  --data-urlencode 'time=1735689600'
~~~

Cả hai phản ánh cùng T. Có thể thử thêm:

~~~bash
curl -sS -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=time()' \
  --data-urlencode 'time=2025-01-01T07:00:00+07:00'
~~~

**--data-urlencode** bảo đảm ký tự + trong offset timezone được xử lý đúng.

### 14.9. Thực hành trên một Prometheus thật được cấp quyền

Các bước nên thực hiện trên Prometheus lab hoặc một instance có quyền đọc hợp lệ:

1. Kiểm tra API endpoint **/api/v1/query** bằng biểu thức **time()** không truyền time.
2. Chọn T nằm gần hiện tại nhưng đã qua ít nhất vài lần scrape, ví dụ một mốc gần đó nằm trong retention.
3. Lưu lại T ở định dạng RFC3339 UTC và Unix seconds.
4. Gọi query **up** ở T, đọc resultType và số phần tử.
5. Gọi query **timestamp(up)** ở T để xem raw sample timestamps.
6. So timestamp của result với timestamp raw sample.
7. Chạy **count by(job)(up)** và **sum by(job)(up)**.
8. Thử **lookback_delta=1m** và so số series, không cho rằng việc ít series hơn nghĩa Prometheus đã sửa lỗi.
9. Chạy **rate(http_requests_total[5m])** nếu metric tồn tại; nếu không, dùng một Counter có thật trong lab.
10. Chạy **up[5m]** bằng instant API và quan sát resultType matrix.
11. Gọi **/api/v1/query_range** với cùng expression và cửa sổ ngắn; xem sự khác nhau về timestamps.
12. Đọc warnings/infos và kiểm tra thời điểm/lý do khi một query trả result=[].
13. Ghi kết quả vào báo cáo mà không lộ tokens, PII hay nhãn nhạy cảm.

Nếu lab không có metric **http_requests_total**, hãy thay bằng Counter thật với tên/nhãn được xác minh. Không tự tạo ra kết quả đo hay yêu cầu thay đổi production chỉ để khớp ví dụ trong bài.

### 14.10. Kiểm tra POST form trong lab

~~~bash
curl -sS -X POST 'http://localhost:9090/api/v1/query' \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'query=count by(job)(up)' \
  --data-urlencode 'time=1735689600'
~~~

Kết quả sẽ phụ thuộc dữ liệu lịch sử thật. Nếu API trả kết quả rỗng vì retention không còn mốc 2025, đây không phải lỗi POST; hãy thay bằng một T gần hiện tại trong lab rồi thử lại.

### 14.11. Tiêu chí hoàn thành lab

Người học hoàn thành khi có thể:

- Chỉ ra T trong cả UTC và Unix seconds, không nhầm milliseconds.
- Gửi đúng GET/POST với URL/form encoding.
- Đọc resultType/vector/matrix/scalar và phân biệt empty result với sample 0.
- Giải thích vì sao raw sample cũ vẫn được chọn tại T.
- Tính đúng **count=2**, **sum=1**, **avg=0,5** từ bảng giả định.
- Dự đoán việc lookback 1m chỉ giữ checkout-a mà không đồng nghĩa toàn bộ hệ thống khỏe.
- Dùng timestamp() và time() để kiểm tra tuổi sample.
- Biết khi nào dùng query_range cho xu hướng và khi nào dùng query cho một snapshot.

## 15. Bài tập về thời điểm đánh giá có đáp án

Dùng bộ dữ liệu A/B/C/D ở mục 14 khi bài tập không nêu dữ liệu riêng. Với mọi bài, coi **T=2025-01-01T00:00:00Z**, tương ứng **1735689600 Unix seconds**, và lookback mặc định là 5 phút.

### 15.1. Bài 1 — RFC3339 và Unix giây

**Đề:** hai giá trị time sau có tương đương không?

~~~text
2025-01-01T00:00:00Z
1735689600
~~~

**Đáp án:** Có. Chúng là cùng một instant UTC. Nhưng **1735689600000** là giá trị milliseconds thường gặp trong JavaScript, không tương đương Unix seconds của mốc này.

### 15.2. Bài 2 — chuyển múi giờ

**Đề:** sự kiện xảy ra lúc **07:00 sáng theo giờ Việt Nam** ngày 01/01/2025. Hãy viết hai giá trị time hợp lệ.

**Đáp án:**

~~~text
2025-01-01T07:00:00+07:00
2025-01-01T00:00:00Z
~~~

Gửi giá trị đầu bằng URL/form encoding để ký tự + không bị đổi thành dấu cách.

### 15.3. Bài 3 — timestamps của response và scrape

**Đề:** API trả:

~~~json
{
  "metric": {"__name__": "up", "instance": "checkout-a"},
  "value": [1735689600, "1"]
}
~~~

Có được khẳng định sample được scrape đúng T không?

**Đáp án:** Không. Đây là timestamp của **kết quả đánh giá**. Raw sample có thể là **T-15s**, còn được chọn từ lookback. Query **timestamp(up{instance="checkout-a"})** để lấy timestamp raw sample được chọn.

### 15.4. Bài 4 — tính tuổi dữ liệu

**Đề:** raw sample timestamp là **1735689585**, T là **1735689600**. Tuổi raw sample?

**Đáp án:** **15 giây**. Biểu thức:

~~~promql
time() - timestamp(up{instance="checkout-a"})
~~~

có thể cho giá trị 15 khi sample còn hợp lệ tại T.

### 15.5. Bài 5 — lookback quá giới hạn

**Đề:** checkout-c có sample cuối T-6 phút, không có stale marker. Nó có xuất hiện trong instant vector theo lookback mặc định 5 phút không?

**Đáp án:** Không. Nó đã cũ hơn lookback. Không tự chuyển phần tử vắng thành sample 0.

### 15.6. Bài 6 — stale marker

**Đề:** checkout-d có raw sample up=1 ở T-30s và stale marker ở T-5s. Query up tại T có trả giá trị 1 không?

**Đáp án:** Không. Stale marker mới hơn raw sample làm series không còn hiện diện ở thời điểm T.

### 15.7. Bài 7 — count, sum và avg tại T

**Đề:** chỉ checkout-a=1 và checkout-b=0 còn trong instant vector. Tính:

~~~promql
count(up{job="checkout"})
~~~

~~~promql
sum(up{job="checkout"})
~~~

~~~promql
avg(up{job="checkout"})
~~~

**Đáp án:** **count=2**, **sum=1**, **avg=0,5**. Đây không phải kết luận về toàn bộ bốn targets trong inventory, vì c/d không có series trong kết quả.

### 15.8. Bài 8 — lookback_delta=1m

**Đề:** checkout-a có sample T-15s, checkout-b có sample T-4m. Đổi lookback thành 1m thì count và avg là bao nhiêu?

**Đáp án:** chỉ a còn hiện diện, nên **count=1** và **avg=1**. Tăng từ 0,5 lên 1 **không chứng minh hệ thống được sửa**, mà chỉ do input vector bị loại một phần tử.

### 15.9. Bài 9 — phân biệt API success với up=0

**Đề:** HTTP status 200, JSON status=success, result có một sample up=0. Đây có phải API error không?

**Đáp án:** Không. API hoạt động và trả kết quả. Với metric up, giá trị 0 cho biết scrape thất bại của target còn được giám sát. Cần đánh giá riêng tính sẵn có của ứng dụng và target inventory.

### 15.10. Bài 10 — response rỗng

**Đề:** HTTP 200, JSON status=success, data.result=[]. Có được nói mọi checkout instances đều down không?

**Đáp án:** Không. Có thể label matcher sai, metrics stale, target bị gỡ khỏi discovery, T ngoài retention, hoặc dữ liệu chưa ingest. Không có sample khác với up=0.

### 15.11. Bài 11 — rate trong instant query

**Đề:** có phải dùng query_range cho câu này vì có range selector [5m]?

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

**Đáp án:** Không. Biểu thức trả instant vector tại T, nhưng đọc raw Counter samples từ cửa sổ quá khứ để tính rate tại T.

### 15.12. Bài 12 — query trả matrix ở một T

**Đề:** gọi /api/v1/query với biểu thức **up[5m]** có thể trả resultType nào?

**Đáp án:** **matrix**, vì biểu thức trả range vector. Nó không phải cùng thao tác với query_range=up, nơi Prometheus chạy nhiều instant evaluations theo start/end/step.

### 15.13. Bài 13 — limit không phải topk

**Đề:** gọi query=container_memory_usage_bytes và limit=5 có bảo đảm đây là 5 containers dùng RAM lớn nhất không?

**Đáp án:** Không. limit giới hạn số series trả về, không xếp hạng theo giá trị. Nếu cần top N, viết PromQL thích hợp:

~~~promql
topk(5, container_memory_usage_bytes)
~~~

Trên metric thật có thể cần lọc container rỗng/tên nhãn và tổng hợp trước khi xếp hạng.

### 15.14. Bài 14 — time và offset

**Đề:** query **up offset 5m** tại API time=T có hoàn toàn tương đương query **up** tại time=T-5m trong mọi biểu thức không?

**Đáp án:** Với riêng selector up, cả hai nhìn dữ liệu quanh T-5m. Nhưng trong:

~~~promql
time() - timestamp(up offset 5m)
~~~

**time() vẫn trả T** khi API time=T, trong khi nếu đổi toàn bộ API time thành T-5m thì time() cũng đổi. Không coi hai cách tương đương cho mọi biểu thức phức hợp.

### 15.15. Bài 15 — @ ghim mốc selector

**Đề:** query:

~~~promql
up @ 1735689600
~~~

được gọi với API time=1735776000. Selector up nhìn dữ liệu theo mốc nào?

**Đáp án:** **1735689600**, do @ ghi đè timestamp của selector. Nhưng **time()** bên ngoài vẫn phản ánh API evaluation time=1735776000.

### 15.16. Bài 16 — lỗi HTTP và lỗi nghiệp vụ

**Đề:** phân loại ba phản hồi:

~~~text
A: HTTP 503, query timeout
B: HTTP 200, status=success, result=[]
C: HTTP 200, status=success, result có up=0
~~~

**Đáp án:** A là **API_ERROR**; B là **NO_DATA**; C là **SAMPLE_PRESENT** với up=0, nghĩa là scrape thất bại theo metric semantics. Không trộn ba trường hợp thành một giá trị false.

### 15.17. Bài 17 — parse native histogram

**Đề:** client chỉ đọc row.value, nhưng phần tử vector có row.histogram và không có row.value. Đây là lỗi dữ liệu Prometheus không?

**Đáp án:** Không nhất thiết. Native histogram samples được trả qua **histogram**, khác float **value**. Client cần kiểm tra sample type. Không cho rằng sample không có value là missing data.

### 15.18. Bài 18 — tính số bước của query_range

**Đề:** start=00:00, end=00:10 và step=1m, bao nhiêu timestamps được đánh giá?

**Đáp án:** **11** mốc (00:00, 00:01, …, 00:10), nếu khoảng chia đều và gồm hai đầu. Một instant query time=00:10 chỉ có một evaluation instant.

### 15.19. Bài 19 — cùng T nhưng backend trả khác

**Đề:** tại sao query ở cùng T, cùng PromQL vào remote backend có thể khác nhau sau vài phút?

**Đáp án:** Data có thể đến muộn qua remote write hoặc HA dedup, khiến lúc đầu backend chưa có đủ samples. Query T cố định không làm data availability bất biến; cần theo dõi ingestion lag, TSDB retention, replica labels và backend configuration.

### 15.20. Bài 20 — POST và limit có bảo vệ tài nguyên?

**Đề:** một script POST query rất nặng mỗi giây và thêm **limit=10**. Có chắc Prometheus không quá tải không?

**Đáp án:** Không. POST chỉ thay phương thức truyền tham số; limit thường chỉ giới hạn số output series. Query vẫn có thể đọc rất nhiều raw samples. Cần giảm scope/window, giới hạn concurrency/rate, dùng timeout và caching/recording rule khi có căn cứ.

### 15.21. Tiêu chí hoàn thành bài tập

Người học phải giải thích được **T, sample timestamp và lookback**, dự đoán đúng output từ bộ dữ liệu mẫu, đọc đủ JSON và mã lỗi, chọn query_range khi cần xu hướng, dùng offset/@ đúng chỗ và viết chương trình không đánh đồng empty result, sample 0 hay API_ERROR.

## 16. Checklist triển khai, tổng kết và nguồn tham khảo

### 16.1. Checklist trước khi tích hợp /api/v1/query

**Thời gian và phạm vi**

- [ ] Có khai báo **evaluation time T** nếu cần tái hiện sự kiện?
- [ ] Thời gian được truyền là RFC3339 có múi giờ rõ hoặc Unix **seconds**, không phải milliseconds?
- [ ] Nếu không truyền time, đã hiểu kết quả phụ thuộc **giờ hiện tại phía server**?
- [ ] T có nằm trong retention của Prometheus/backend đang được truy vấn?
- [ ] Đã xác nhận datasource, tenant, environment, cluster và nhãn selectors?
- [ ] Với dữ liệu remote, đã tính đến ingestion delay/HA dedup?
- [ ] Có phân biệt **timestamp kết quả** với **timestamp scrape raw sample**?
- [ ] Có kiểm tra sample age bằng **time()-timestamp(metric)** khi freshness quan trọng?
- [ ] Có giám sát stale markers và target inventory khi output thiếu một instance?

**Cú pháp và loại truy vấn**

- [ ] Dùng **/api/v1/query** khi cần một evaluation instant?
- [ ] Dùng **/api/v1/query_range** khi cần xu hướng qua start/end/step?
- [ ] Biết rằng **rate(metric[5m])** vẫn có thể chạy ở instant endpoint?
- [ ] Đã phân biệt range vector resultType matrix với query_range output?
- [ ] Có dùng **offset** và **@** trên đúng selector/range selector, không gắn lên phép sum?
- [ ] Với Counter, đã áp dụng **rate trước sum** để giữ reset detection?
- [ ] Với vector matching/aggregations, có giữ đủ nhãn cách ly dữ liệu?
- [ ] Trước khi gọi API, các biến Grafana đã được nội suy thành PromQL hợp lệ chưa?

**HTTP và JSON**

- [ ] Đã URL/form encode cả query và time, đặc biệt dấu **+** trong offset timezone?
- [ ] POST dùng **Content-Type: application/x-www-form-urlencoded** đúng?
- [ ] Đã tách **HTTP code**, **JSON status** và **metric sample value**?
- [ ] Đã xử lý **400/422/503** cũng như lỗi proxy/network không có JSON chuẩn?
- [ ] Đã kiểm tra **data.resultType** trước khi parse?
- [ ] Có xử lý **vector**, **matrix**, **scalar** và **native histogram** khi phạm vi client yêu cầu?
- [ ] Có phân biệt **result=[]**, **sample value=0**, **NaN/Inf**?
- [ ] Có đọc **warnings/infos** thay vì chỉ xem status=success?
- [ ] Có tránh phụ thuộc thứ tự không bảo đảm của instant-vector results?
- [ ] Có kiểm tra **limit** chỉ cắt output series, không phải topk hay scan budget?

**Vận hành, chi phí và bảo mật**

- [ ] Có giới hạn timeout phía query server và client, cũng như concurrency/retry budget?
- [ ] Query được lọc đúng job/service/environment và cửa sổ cần thiết, tránh quét TSDB rộng?
- [ ] Có kiểm tra retained raw samples/rule evaluation cadence khi so với recording rules?
- [ ] Có cơ chế giám sát dữ liệu thiếu độc lập với một phép kiểm tra up=0?
- [ ] Có kiểm tra TLS/auth/authorization và hạn chế public API exposure?
- [ ] Có tránh ghi credentials, PII và labels nhạy cảm trong URL/log?
- [ ] Nếu dùng trong alert/automation, có đường fallback khi API_ERROR hoặc NO_DATA?
- [ ] Có kiểm thử trên môi trường được cấp quyền thay vì tạo tải nặng trên production?

### 16.2. Bảng ghi nhớ nhanh

| Chủ đề | Ghi nhớ |
|---|---|
| **Endpoint** | GET/POST **/api/v1/query** đánh giá PromQL tại **một T** |
| **query** | Biểu thức PromQL bắt buộc, phải encode khi gửi qua HTTP |
| **time** | Tùy chọn; RFC3339 hoặc Unix seconds, mặc định giờ server |
| **timestamp trong result.value[0]** | Timestamp gắn với kết quả, thường chính là T |
| **timestamp(metric)** | Trả raw sample timestamp mà selector đã chọn |
| **time()** | Trả evaluation time T dưới dạng Unix seconds |
| **lookback** | Cho instant selector dùng sample gần nhất trước/ở T còn hợp lệ; mặc định thường 5 phút |
| **stale** | Series đã stale không tự trở thành giá trị 0 |
| **rate(metric[5m])** | Đọc range samples trong 5 phút trước T nhưng vẫn có thể là instant query |
| **offset** | Dịch thời điểm lấy dữ liệu của selector tương đối với T hoặc @ |
| **@** | Ghim mốc lấy dữ liệu cho selector/range selector |
| **query_range** | Nhiều evaluations ở các bước start/end/step |
| **vector value** | [evaluation timestamp, "float as string"] |
| **native histogram** | Phần tử vector có thể dùng histogram thay cho value |
| **result=[]** | Query thành công nhưng không có phần tử phù hợp |
| **up=0** | Có sample scrape thất bại; không đồng nghĩa API error |
| **timeout** | Giới hạn thực thi, còn bị chặn bởi server |
| **limit** | Giới hạn output series, không phải topk hoặc giới hạn quét raw data |
| **HTTP 400/422/503** | Tham số sai / expression không chạy được / timeout hoặc abort |
| **warnings/infos** | Annotations có thể xuất hiện cùng JSON status=success |

### 16.3. Tài liệu tham khảo chính thức

1. [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): endpoint /api/v1/query, GET/POST, tham số time/timeout/limit/lookback_delta, response envelope, result formats, warnings/infos và error codes.
2. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vectors, evaluation timestamps, lookback, staleness, offset và @ modifier.
3. [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): aggregation, vector matching, comparison và các phép toán giữa samples.
4. [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): time(), timestamp(), rate(), count_over_time(), resets(), histogram_quantile() và các hàm xử lý dữ liệu.
5. [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): sample timestamps, metric name, labels và danh tính time series.
6. [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): job/instance, up và các metrics scrape.
7. [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape_interval, evaluation_interval, scrape configs và external_labels.
8. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): cadence và cách recording rules tạo samples tại những evaluation timestamps.
9. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): expr, for, labels và cách alerting engine đánh giá điều kiện theo thời gian.
10. [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB, retention, WAL và tác động của dữ liệu lịch sử tới truy vấn.
11. [Prometheus — Native histograms specification](https://prometheus.io/docs/specs/native_histograms/): định dạng và ngữ nghĩa histogram samples.
12. [Prometheus — TLS and basic authentication](https://prometheus.io/docs/guides/basic-auth/): một số phương pháp bảo vệ Prometheus HTTP endpoints; lựa chọn triển khai phụ thuộc chính sách hệ thống.
13. [Prometheus — Best practices for instrumentation](https://prometheus.io/docs/practices/instrumentation/): thiết kế metrics, tính đầy đủ và ngữ nghĩa dữ liệu quan sát.
14. [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): cấu hình datasource, biểu thức PromQL và kết nối dashboard.
15. [Grafana — Query inspector](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/inspect-query/): đối chiếu HTTP queries/datasource calls khi kiểm tra dashboard.

**Lưu ý về phiên bản:** bảng và ví dụ dựa trên tài liệu Prometheus HTTP API hiện hành. Một backend tương thích PromQL hoặc Prometheus cũ có thể khác về các tùy chọn như **stats**, dữ liệu native histogram, annotations hoặc tham số bổ sung. Luôn xác minh chức năng trên phiên bản đang vận hành; không coi mọi tính năng mới là có sẵn trên mọi backend.

**Kết luận:** để truy vấn tức thời đáng tin, hãy **cố định thời điểm đánh giá T**, gửi PromQL đúng cú pháp qua GET/POST, đọc kết quả theo **resultType**, và hiểu rằng sample được chọn có thể cũ hơn T theo lookback hoặc đã stale. Khi query rỗng, đừng tự điền 0; khi API báo lỗi, đừng xem đó là lỗi ứng dụng; khi metric up=0, đừng nhầm với HTTP status của API. Thực hành tốt là kết hợp **time(), timestamp(metric), kiểm tra target inventory, dữ liệu raw và HTTP errors** trước khi đưa một instant query vào dashboard, alerting hoặc automation production.
