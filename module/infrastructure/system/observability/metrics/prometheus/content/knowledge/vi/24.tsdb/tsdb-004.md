# Block trên đĩa, metadata và chỉ mục tra cứu chuỗi

## 1. Vì sao cần hiểu cách Prometheus lưu và tra cứu time series?

Giả sử Prometheus đang thu thập metrics từ `checkout`, `payment`, node-exporter và một cụm Kubernetes. Grafana thực hiện truy vấn:

~~~promql
sum by(service) (
  rate(http_requests_total{cluster="prod",job="checkout"}[5m])
)
~~~

Khi một bản triển khai mới vô tình dùng `order_id` làm label, số time series tăng mạnh. Dung lượng TSDB, áp lực bộ nhớ và thời gian thực hiện PromQL cùng tăng. Để chẩn đoán, ta phải trả lời:

- Dữ liệu mới được ghi ở đâu trước khi trở thành block trên đĩa?
- Một block chứa những file nào và phạm vi thời gian nào?
- `meta.json` khác `index` và `chunks/` như thế nào?
- Vì sao query có thể tìm series theo `job`/`service` mà không đọc tất cả samples trên đĩa?
- Việc đổi labels, compaction, retention và xóa series tác động thế nào đến chỉ mục?

Bài thuộc chương **TSDB** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Nội dung gắn với hành trình vận hành Prometheus từ time series, scrape, discovery và relabeling, tới PromQL, thiết kế nhãn, recording/alerting rules, lưu trữ TSDB, tích hợp Grafana, cardinality và hiệu năng.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **Head**, **WAL**, **m-mapped Head chunks** và **persisted TSDB blocks**.
2. Đọc cấu trúc `meta.json`, `index`, `chunks/` và `tombstones` trong một block.
3. Giải thích ULID, `minTime/maxTime`, `stats` và `compaction` metadata.
4. Mô tả symbol table, series entries, postings lists và chunk references.
5. Diễn giải quá trình dùng thời gian và label matchers để chọn blocks, series và samples.
6. Hiểu compaction, tombstones, retention và những điều kiện làm thay đổi số lượng blocks.
7. Điều tra dung lượng/cardinality với `promtool tsdb list/analyze` và Prometheus self-metrics.
8. Tránh thao tác làm hỏng dữ liệu khi sao lưu, khôi phục hoặc xử lý disk-full.

## 2. Kiến trúc lưu trữ: Head và blocks

Prometheus có một TSDB local tối ưu cho việc ghi metrics theo thời gian. Dữ liệu không nhất thiết vừa scrape xong đã nằm trong một block ULID hoàn chỉnh.

~~~mermaid
flowchart TD
    A["Scrape / ingestion<br/>Time series samples"] --> H["Head<br/>Dữ liệu gần hiện tại"]
    H --> W["wal/<br/>Write-ahead log"]
    H --> MH["chunks_head/<br/>m-mapped chunks"]
    H --> C["Compactor<br/>Đóng dữ liệu thành block"]
    C --> B["Persisted ULID blocks"]
    B --> M["meta.json<br/>Time range + stats"]
    B --> I["index<br/>Symbols, series, postings"]
    B --> K["chunks/000001...<br/>Samples nén"]
    B --> T["tombstones<br/>Vùng xóa logic"]
    B --> L["Compaction tiếp theo<br/>Blocks lớn hơn"]
~~~

| Thành phần | Vai trò | Điều dễ nhầm |
| --- | --- | --- |
| **Head** | Series/samples mới, còn biến đổi khi ingest | Không phải một block ULID đã hoàn tất |
| **WAL** | Ghi trước để replay dữ liệu Head sau crash | Không phải chỉ mục của block lịch sử |
| **`chunks_head`** | Head chunks được memory-map xuống đĩa | Không đồng nghĩa `chunks/` bên trong ULID block |
| **Persisted block** | Lưu dữ liệu trong khoảng thời gian đã đóng | Có thể chứa rất nhiều metrics, không phải một metric/file |
| **Compactor** | Hợp nhất/rewrite blocks, tạo index và chunks mới | Thay đổi ULID không tự động có nghĩa mất dữ liệu |
| **Retention** | Dọn dữ liệu local quá cũ hoặc vượt ngưỡng | Thường loại **cả block** đủ điều kiện |

### 2.1. Dữ liệu mới nhất chưa chắc nằm trong persisted block

Nếu Prometheus scrape `up{job="checkout"}` tại 10:01 và Head chưa được compact, query ở 10:02 vẫn có thể trả sample đó. Query engine đọc cả **Head** và **persisted blocks** khi cần.

Do đó, không nên tìm mẫu mới nhất bằng cách chỉ liệt kê các thư mục ULID. Những samples gần đây có thể vẫn ở Head và được bảo vệ bằng WAL, checkpoints cùng Head chunks.

### 2.2. WAL bảo vệ Head nhưng không thay thế blocks

WAL chứa những thông tin cần để phục hồi vùng dữ liệu chưa persist hoàn chỉnh. Sau restart, TSDB có thể đọc các blocks đã đóng rồi replay WAL/checkpoints để khôi phục Head.

Xóa WAL để giải phóng đĩa có thể làm **mất những samples chưa có trong block** và gây rủi ro khôi phục. Không đụng các file của live TSDB khi chưa có backup và quy trình bảo trì phù hợp.

## 3. Cấu trúc thư mục on-disk block

Giả sử Prometheus được chạy với:

~~~text
--storage.tsdb.path=/var/lib/prometheus
~~~

Một ví dụ layout:

~~~text
/var/lib/prometheus/
├── 01JZ8JKZY6XSK3PTDP9ZKRWT60/
│   ├── chunks/
│   │   ├── 000001
│   │   └── 000002
│   ├── index
│   ├── meta.json
│   └── tombstones
├── 01JZ9CS9M8J1RAYT3CQXQ7RS5Q/
│   ├── chunks/
│   │   └── 000001
│   ├── index
│   ├── meta.json
│   └── tombstones
├── chunks_head/
│   └── 000001
├── wal/
│   ├── 00000000
│   ├── 00000001
│   └── checkpoint.00000000/
└── lock
~~~

Đây là **layout minh họa**, không phải bản chụp database thật. Một số file/chunk segments/checkpoints có thể không tồn tại trong một thời điểm cụ thể; Prometheus version cũng có thể bổ sung thêm file.

### 3.1. ULID định danh block, không phải service

Tên thư mục `01JZ8JKZY6XSK3PTDP9ZKRWT60` là **ULID của một block**. Nó không mã hóa trực tiếp tên metric, `job` hay tenant. Một block có thể chứa series thuộc hàng nghìn targets, tất cả được giới hạn bởi khoảng thời gian của block.

Sau compaction, block kết quả thường có **ULID mới**. Không gắn đường dẫn ULID với một dashboard hay phụ thuộc rằng nó bất biến sau lần nén tiếp theo.

### 3.2. Bốn thành phần quan trọng nhất

| Thành phần | Chứa gì? | Vì sao cần? |
| --- | --- | --- |
| `meta.json` | ULID, thời gian, thống kê, provenance compaction | Chọn block theo thời gian và quản lý lifecycle |
| `index` | Các nhãn/series và references đến chunks | Tra cứu time series theo label matchers |
| `chunks/000001` ... | Các chunks nén chứa giá trị mẫu và timestamps | Đọc samples thực sau khi đã xác định series |
| `tombstones` | Các khoảng mẫu đã được đánh dấu xóa | Ngăn query trả samples đã xóa trước khi rewrite vật lý |

`index` và `chunks/` là **binary formats**, không phải YAML, CSV hay JSON có thể chỉnh bằng text editor. Không tìm một file riêng tên `http_requests_total`: metrics được tổ chức theo **series, chunks và time ranges**.

### 3.3. Chunk và chunk segment khác nhau

Một **chunk** chứa một đoạn samples liên tiếp của **một series**. Nhiều chunks của nhiều series được ghi vào một **chunk segment file** như `000001`.

Theo tài liệu Prometheus, segment file của persisted block có thể lên tới khoảng **512 MB mặc định**. Một block lớn có thể dùng nhiều segments. Số segment files **không bằng** số series, metric names, hay số chunks.

## 4. Thời gian block: `minTime`, `maxTime` và đơn vị

### 4.1. Khoảng thời gian nửa mở

Metadata block ghi hai mốc thời gian dưới dạng **Unix milliseconds**:

~~~json
{
  "minTime": 1750860000000,
  "maxTime": 1750867200000
}
~~~

Về ngữ nghĩa, block bao phủ khoảng:

~~~text
[minTime, maxTime)
~~~

Nó **bao gồm minTime** và **không bao gồm maxTime**.

Ví dụ:

~~~text
Block A: [00:00, 02:00)
Block B: [02:00, 04:00)
~~~

Mẫu ở đúng 02:00 không nằm trong khoảng block A. Quy tắc nửa mở giúp diễn đạt hai blocks liên tiếp mà không đếm đôi điểm biên.

### 4.2. Meta time không phải timestamp của mẫu đầu/cuối

Nếu block A có `minTime=00:00`, một series cụ thể có thể chỉ bắt đầu có mẫu ở 00:17. Và `maxTime=02:00` không khẳng định có sample ở đúng 02:00; chính biên đó còn **exclusive**.

Các chunk references trong index có metadata min/max của **chính chunk**, giúp bỏ qua chunk không liên quan đến phạm vi query.

### 4.3. Ban đầu khoảng hai giờ, sau compaction có thể dài hơn

Prometheus thường gom dữ liệu đầu vào thành **blocks khoảng hai giờ**. Compaction nền có thể tạo blocks dài hơn; backfill, out-of-order hoặc cấu hình/phiên bản có thể tạo các trường hợp khác.

Không xác định block duration bằng cách trừ timestamp trong tên ULID. Hãy đọc `minTime/maxTime` của metadata từng block, hoặc dùng `promtool tsdb list`.

### 4.4. Chọn block trước khi đọc chunk

Nếu query `rate(metric[5m])` tại 10:30, engine cần dữ liệu quanh 10:25–10:30, không cần samples của các tháng trước. Block metadata cho phép bỏ qua các blocks hoàn toàn không giao với thời gian cần thiết.

Đó là **lớp lọc theo thời gian**. Sau đó index giúp chọn **series theo nhãn** trước khi giải mã chunks.

## 5. `meta.json`: metadata của một block

Một ví dụ giản lược:

~~~json
{
  "ulid": "01JZ8JKZY6XSK3PTDP9ZKRWT60",
  "minTime": 1750860000000,
  "maxTime": 1750867200000,
  "stats": {
    "numSamples": 138000,
    "numSeries": 700,
    "numChunks": 710
  },
  "compaction": {
    "level": 1,
    "sources": ["01JZ8JKZY6XSK3PTDP9ZKRWT60"]
  },
  "version": 1
}
~~~

Các con số là **minh họa**, không phải kết quả chạy thật. Các phiên bản Prometheus mới có thể có trường thống kê khác, chẳng hạn `numFloatSamples`, `numHistogramSamples`, `numTombstones` và hints/parents trong compaction.

| Trường | Ý nghĩa |
| --- | --- |
| `ulid` | Định danh duy nhất của block |
| `minTime` | Cận dưới inclusive, **Unix milliseconds** |
| `maxTime` | Cận trên exclusive, **Unix milliseconds** |
| `stats.numSamples` | Số samples được thống kê cho **block này** |
| `stats.numSeries` | Số series trong block, không phải toàn bộ database |
| `stats.numChunks` | Số chunks, không phải số segment files |
| `compaction.level` | Cấp độ compaction |
| `compaction.sources` | Thông tin source block ULIDs cho provenance |
| `version` | Phiên bản metadata format cần được TSDB reader hỗ trợ |

### 5.1. Không cộng `numSeries` của nhiều blocks để gọi là active series

Một bộ nhãn như `up{job="checkout",instance="a"}` có thể tồn tại trong 50 blocks liên tiếp. Nếu cộng `stats.numSeries` của 50 blocks, bạn có thể đếm bộ nhãn ấy **50 lần**. Số **Head series hiện tại** cũng là đại lượng khác với unique series lịch sử.

Muốn đo cardinality đang hoạt động, theo dõi Head metrics và thống kê theo time range/series thích hợp; không lấy phép cộng block stats làm đáp án.

### 5.2. Compaction level và sources

Ví dụ:

~~~text
Block A [00:00,02:00) level=1
Block B [02:00,04:00) level=1
Block C [04:00,06:00) level=1

       Compaction
           |
           v

Block D [00:00,06:00) level=2
~~~

Block D có ULID mới và index/chunks của chính nó. `compaction.sources` hỗ trợ xác định nguồn gốc/hợp nhất và kiểm tra block provenance. Không dùng sources như danh sách tệp cần copy thủ công để query.

### 5.3. Đọc metadata an toàn

Ví dụ Linux trên hệ thống có quyền đọc:

~~~bash
cat /var/lib/prometheus/01JZ8JKZY6XSK3PTDP9ZKRWT60/meta.json
~~~

Hoặc:

~~~bash
jq '{ulid,minTime,maxTime,stats,compaction,version}' \
  /var/lib/prometheus/01JZ8JKZY6XSK3PTDP9ZKRWT60/meta.json
~~~

Những lệnh trên **chỉ đọc**. Không sửa `meta.json` để “giữ data lâu hơn” hoặc thay timestamps. TSDB có thể từ chối load hoặc diễn giải dữ liệu sai khi metadata mâu thuẫn với index/chunks.

### 5.4. Xem block metadata qua HTTP API

Prometheus cung cấp endpoint:

~~~http
GET /api/v1/status/tsdb/blocks
~~~

Ví dụ:

~~~bash
curl --fail --silent --show-error \
  'http://localhost:9090/api/v1/status/tsdb/blocks' \
  | jq '.data.blocks[] | {ulid,minTime,maxTime,stats,compaction}'
~~~

Endpoint này được tài liệu Prometheus đánh dấu **experimental** và có thể thay đổi về tên/schema. Nó trả những blocks TSDB hiện được load, không thay thế hoàn toàn việc xem filesystem.

## 6. `chunks/` giữ samples của từng series

Một series:

~~~text
http_requests_total{job="checkout",instance="checkout-a",status="200"}
~~~

có samples:

~~~text
09:00:00  1200
09:00:15  1211
09:00:30  1224
09:00:45  1232
...
~~~

TSDB không ghi một dòng text mới vào file theo tên metric cho từng sample. Nó **mã hóa và nén** nhiều mẫu thành chunks, rồi đặt chunks vào các segment files của block.

### 6.1. Một series có thể cần nhiều chunks

Ví dụ ý niệm:

~~~text
Series checkout/status=200
  Chunk A: 00:00..00:39
  Chunk B: 00:39..01:18
  Chunk C: 01:18..01:59
~~~

Các khoảng không phải một quy định về thời lượng cố định của chunk. Chúng phụ thuộc số lượng/kiểu mẫu, encoding, ingestion pattern và việc compact.

### 6.2. Chunks lưu sample values, index lưu labels

Một chunk chứa dữ liệu mã hóa theo timestamp/value của series. Bộ nhãn như `job`, `instance` và `status` được quản lý qua **index** để reader biết chunk nào thuộc series nào.

Index có thể tham chiếu đến chunk bằng **chunk reference**. Reference chứa thông tin vị trí trong segment theo format nội bộ; không phải một filename text mà người vận hành có thể tự đọc bằng `cat`.

### 6.3. Float và native histogram samples

Prometheus có kiểu sample float và native histogram. Format mã hóa chunk phụ thuộc kiểu dữ liệu. Không nên tự đọc binary `chunks/000001` bằng decoder tùy tiện rồi cho rằng nó chỉ chứa giá trị float đơn giản.

Nếu muốn kiểm tra samples, dùng PromQL/HTTP API hoặc `promtool` phù hợp với phiên bản. Chunks không phải phương tiện lưu raw exporter exposition format.

### 6.4. Kích thước block

Đơn giản hóa:

~~~text
block size ≈ chunks bytes + index bytes + metadata + tombstones + overhead
~~~

Hai workload có cùng 10 triệu samples vẫn có thể dùng dung lượng khác nhau nếu số series, label lengths, churn, histogram types và độ nén khác nhau.

## 7. `index`: tìm series theo nhãn

Index block hỗ trợ tra:

- Các label names/values được dùng trong block.
- Các series có cặp nhãn cụ thể.
- Bộ nhãn đầy đủ của mỗi series.
- Danh sách chunks của series cùng khoảng thời gian và references.

Nó không đơn giản là một text file ánh xạ metric name → path. Theo mô tả TSDB index format, có những phần quan trọng:

| Thành phần | Vai trò |
| --- | --- |
| **Symbol table** | Lưu các chuỗi nhãn được khử trùng để tái sử dụng |
| **Series entries** | Lưu label set của series và chunk metadata/references |
| **Postings** | Ánh xạ một cặp `labelName=labelValue` tới series references |
| **Postings offset table** | Giúp reader định vị postings trong file binary |
| **TOC / checksum** | Các điểm vào section và kiểm tra tính toàn vẹn format |

### 7.1. Symbol table khử trùng chuỗi lặp

Giả sử có ba series:

~~~text
http_requests_total{job="checkout",instance="a",status="200"}
http_requests_total{job="checkout",instance="a",status="500"}
http_requests_total{job="payment",instance="b",status="200"}
~~~

Các chuỗi `job`, `instance`, `status`, `checkout`, `200`... xuất hiện nhiều lần. Symbol table giữ các chuỗi đã deduplicate; series entries tham chiếu tới chúng thay vì lặp nguyên text ở mọi vị trí.

Index thật có quy tắc sort/encoding riêng. Danh sách chỉ mang tính ý niệm, không phải ví dụ byte chính xác của file binary.

### 7.2. Series entry nối label set với chunk references

Hình dung:

~~~text
SeriesRef S2:
  __name__="http_requests_total"
  job="checkout"
  instance="a"
  status="500"

  chunks:
    min=00:00 max=00:39 ref=A
    min=00:39 max=01:18 ref=B
    min=01:18 max=01:59 ref=C
~~~

Một **series reference** giúp reader tìm entry trong **block đó**. Nó không phải ID toàn cục của series trên mọi blocks. Sau khi compaction, index/offsets có thể được viết lại.

Chunk metadata cho phép reader bỏ qua chunks không giao với thời gian query, **trước khi giải mã samples**.

### 7.3. Postings list: từ label pair đến series references

Với bốn series:

| SeriesRef minh họa | Metric | Job | Status |
| --- | --- | --- | --- |
| S1 | `http_requests_total` | checkout | 200 |
| S2 | `http_requests_total` | checkout | 500 |
| S3 | `http_requests_total` | payment | 200 |
| S4 | `process_cpu_seconds_total` | checkout | không có |

Ta có thể hình dung postings:

~~~text
__name__="http_requests_total" -> [S1,S2,S3]
job="checkout"                -> [S1,S2,S4]
status="500"                 -> [S2]
job="payment"                -> [S3]
~~~

Postings **không giữ sample values**. Nó giữ references của các series có cặp nhãn tương ứng.

### 7.4. Giao postings cho nhiều matchers

PromQL:

~~~promql
http_requests_total{job="checkout",status="500"}
~~~

Có ba điều kiện:

~~~text
__name__="http_requests_total" -> [S1,S2,S3]
job="checkout"                -> [S1,S2,S4]
status="500"                 -> [S2]

Giao các tập = [S2]
~~~

Reader chọn S2 rồi dùng metadata chunks của S2 để tìm samples trong khoảng query. Nó không cần giải mã chunks của S1/S3/S4 khi những series ấy không thỏa selector.

Đây là **mô hình logic**. Engine có thể tối ưu thứ tự giao, dùng cache và các phương thức nén postings tùy phiên bản.

### 7.5. Regex và negative matchers

Ví dụ:

~~~promql
http_requests_total{job=~"checkout|payment",status!="200"}
~~~

- Matcher regex có thể cần xét nhiều label values và kết hợp postings.
- Negative matcher cần ngữ nghĩa tập hợp/phần bù phù hợp.
- Nhãn không tồn tại trên series có thể ảnh hưởng matchers có khả năng khớp chuỗi rỗng.
- Regex rộng trên nhãn high-cardinality có thể chọn nhiều series và làm query đắt.

Không khẳng định mọi regex luôn chậm. Việc chọn một vài giá trị hữu hạn có thể được tối ưu, nhưng selector rộng thường cần xử lý nhiều candidates hơn selector equality hẹp.

### 7.6. Index không tra cứu theo giá trị sample

Với:

~~~promql
http_requests_total{job="checkout"} > 100000
~~~

Index giúp tìm series có `job="checkout"`. Phép `>100000` áp dụng **sau khi engine đọc sample values**, chứ không có postings list trực tiếp cho điều kiện `sample_value > 100000`.

Đây là lý do label design quan trọng: labels xác định phạm vi dữ liệu phải chọn trước khi tính toán số học.

## 8. Từ một truy vấn tới các files trên đĩa

Ví dụ tại evaluation time 10:30:

~~~promql
rate(http_requests_total{
  cluster="prod",
  job="checkout",
  status=~"5.."
}[5m])
~~~

~~~mermaid
flowchart TD
    Q["PromQL + evaluation time + [5m]"] --> T["Xác định khoảng thời gian cần đọc"]
    T --> B["Chọn Head và blocks giao khoảng cần đọc"]
    B --> I["Dùng index/postings chọn series theo labels"]
    I --> R["Đọc series entries và chunk references"]
    R --> C["Bỏ chunks ngoài khoảng thời gian"]
    C --> S["Đọc và decode samples cần thiết"]
    S --> F["Áp dụng tombstones/staleness và rate semantics"]
    F --> O["Trả vector có labels và giá trị rate"]
~~~

Có **hai tầng lọc** giúp giới hạn lượng dữ liệu:

1. **Thời gian:** bỏ các blocks và chunks không giao với khoảng cần đọc.
2. **Nhãn:** postings chọn các series có label matchers phù hợp.

Sau đó engine mới tính `rate`, `sum`, `histogram_quantile`, toán tử so sánh hoặc ghép vector.

### 8.1. Truy vấn qua biên block

Giả sử:

~~~text
Block A: [08:00,10:00)
Block B: [10:00,12:00)
Query rate(metric[5m]) tại 10:02
Cửa sổ cần samples quanh 09:57..10:02
~~~

Engine có thể cần dữ liệu ở cuối A **và** đầu B (hoặc Head nếu B chưa thành block). Không được đọc riêng block mới nhất rồi kết luận query có ít hơn hai samples.

### 8.2. Series lịch sử không nhất thiết hiện ở query hiện tại

Một series có thể tồn tại trong index block của tuần trước nhưng không xuất hiện ở instant query hiện tại vì metric đã stale hoặc lookback không có mẫu hợp lệ. PromQL điều chỉnh **chọn mẫu theo thời điểm**, khác với sự tồn tại vật lý của series lịch sử.

### 8.3. Grafana query range không trả raw chunks

Grafana thường gọi `/api/v1/query_range` với `start/end/step` để yêu cầu engine đánh giá biểu thức tại nhiều thời điểm. Response là time series **kết quả PromQL**, không phải dump toàn bộ raw TSDB segment files.

Nếu step quá nhỏ, số lần đánh giá tăng; nếu expression có selector rộng, mỗi lần đánh giá có thể chạm nhiều series/chunks. Query cost phụ thuộc cả khoảng thời gian, biểu thức và cardinality.

## 9. Cardinality, churn và áp lực index

### 9.1. Một nhãn động tạo hàng loạt series

Không nên instrument:

~~~text
http_requests_total{job="checkout",uri="/orders/10001",status="200"}
http_requests_total{job="checkout",uri="/orders/10002",status="200"}
http_requests_total{job="checkout",uri="/orders/10003",status="200"}
...
~~~

Mỗi giá trị `uri` khác nhau có thể tạo một label set và time series mới. Index phải lưu thêm symbols, series entries và postings. Head, WAL, chunks và query cũng chịu chi phí tăng.

Nên dùng route template:

~~~text
uri="/orders/{orderId}"
~~~

và tránh nhãn `request_id`, `order_id`, `user_id`, `trace_id` trong metrics.

### 9.2. Cùng số samples, chi phí có thể rất khác

- Workload A: 10 triệu samples trên 1.000 series ổn định.
- Workload B: 10 triệu samples trên 1 triệu series ngắn sống.

B thường có index/Head overhead và churn lớn hơn; nhiều chunks ngắn có thể kém hiệu quả nén. Đừng sizing TSDB chỉ dựa trên bytes/sample mà bỏ qua số series và nhãn.

### 9.3. Head series khác block numSeries

Một series đã biến mất khỏi scrape hiện tại vẫn còn nằm trong các blocks lịch sử cho đến khi retention dọn chúng. `prometheus_tsdb_head_series` đo một phần trạng thái Head, còn `stats.numSeries` đếm series **của block cụ thể**.

### 9.4. Sửa cardinality tại nguồn

Các bước tốt:

1. Chuẩn hóa route labels thành patterns hữu hạn.
2. Không dùng IDs ngẫu nhiên trong labels.
3. Kiểm tra metrics per target và histogram buckets.
4. Kiểm tra trùng targets khi service discovery/relabeling sai.
5. Chỉ dùng metric relabeling sau khi hiểu có thể gây collision nhãn.
6. Chọn recording rules khi cần query tổng hợp được dùng lặp lại, nhưng nhớ recording rules **tạo thêm series**.

Index hoạt động tốt giúp query tìm đúng series; nó không bù được việc instrumentation tạo ra hàng triệu chuỗi không cần thiết.

## 10. Compaction: block lớn thay thế các block nhỏ

### 10.1. Vì sao cần compaction?

Block ban đầu thường bao phủ khoảng hai giờ. Sau đó Prometheus có thể **gộp nhiều blocks liên tiếp** thành một block có khoảng thời gian dài hơn để giảm overhead quản lý và tối ưu truy vấn lịch sử.

Ví dụ:

~~~text
Block A [00:00,02:00)   level=1
Block B [02:00,04:00)   level=1
Block C [04:00,06:00)   level=1

          compaction
              |
              v

Block D [00:00,06:00)   level=2
~~~

Block D có **ULID mới**, `meta.json` mới, `index` mới và các chunks phù hợp với dữ liệu đã compact. Các source blocks A/B/C có thể được dọn sau khi quá trình viết và đưa block mới vào sử dụng hoàn tất.

Tài liệu Prometheus mô tả thời lượng block lớn sau compaction có thể lên tới **10% retention time hoặc 31 ngày, lấy giá trị nhỏ hơn**. Backfill, phiên bản và cấu hình có thể thay đổi chi tiết; không nên ép mọi block phải đúng một thời lượng duy nhất.

### 10.2. Compaction không chỉ ghép file index

Nếu bạn giữ một series reference từ index A, không được dùng reference đó để đọc index D. Trong block D, các entries và chunk offsets có thể được tái tạo; compactor còn có thể hợp nhất chunks và áp dụng tombstones.

Về mặt vận hành:

- Block mới có metadata time range bao phủ dữ liệu nguồn.
- Series labels được tổ chức thành một index riêng.
- Chunk metadata/references phải trỏ đúng dữ liệu trong block mới.
- Dữ liệu đã đánh dấu xóa có thể được loại khi rewrite.
- Stats của block mới được tính lại và có thể khác tổng đơn giản của các nguồn.

### 10.3. Vì sao dung lượng tăng tạm thời?

Trong quá trình compaction, **các block nguồn và block kết quả** có thể cùng tồn tại trên disk:

~~~text
Trước:   [A][B][C]
Đang:    [A][B][C] + [D mới]
Sau:                     [D]
~~~

Vì thế biểu đồ disk usage có thể tăng tạm thời mà không phải một exporter mới bỗng sinh gấp đôi samples. Tuy nhiên nếu compaction liên tục thất bại, disk có thể không được dọn như mong muốn.

Hãy dự phòng headroom thay vì cấu hình retention.size bằng toàn bộ dung lượng volume.

### 10.4. Block overlap và backfill

Các blocks cùng thời gian chồng lấp không nhất thiết là do file hỏng. Backfill và out-of-order ingestion có thể tạo tình huống đặc biệt được TSDB xử lý bằng compaction logic riêng.

Khi thấy overlap:

1. Đọc `meta.json` của tất cả blocks liên quan.
2. Xem `compaction.level`, `sources` và hints nếu có.
3. Xem logs compactor, lịch import/backfill và Prometheus version.
4. Dùng `promtool` phù hợp để kiểm tra.
5. **Không** tự xóa block chỉ vì metadata time ranges overlap.

## 11. Tombstones: xóa logic trước, xóa vật lý sau

### 11.1. Vì sao không sửa chunk tại chỗ?

Persisted chunk segments đã được mã hóa/nén để phục vụ truy vấn và compaction, không dành cho thao tác xóa tùy ý từng sample. Khi có yêu cầu xóa series theo matcher và khoảng thời gian, TSDB có thể ghi **tombstones** — những đoạn thời gian của một series cần được coi là đã xóa.

Ví dụ ý niệm:

~~~text
Series S2
  Samples trong chunks: 09:00..10:00
  Tombstone interval:   09:15..09:45

Query phải bỏ các samples nằm trong khoảng xóa.
~~~

Tombstones tham chiếu tới series trong block và các khoảng thời gian xóa logic. Không phải chuỗi văn bản để người vận hành chỉnh tay.

### 11.2. Tombstone chưa chắc giải phóng bytes

Sau khi delete:

- Query có thể không còn trả mẫu đã đánh dấu xóa.
- Chunks cũ có thể **vẫn tồn tại vật lý** trên đĩa.
- Index của block có thể vẫn chứa series entry đó.
- Dung lượng chỉ được reclaim khi rewrite/compaction hoặc dọn block theo retention thích hợp.

Vì vậy **không dùng delete API như nút “giải phóng disk ngay lập tức”** trong một sự cố disk-full.

### 11.3. Admin API là thao tác nguy hiểm

Prometheus có endpoint quản trị xóa series:

~~~http
POST /api/v1/admin/tsdb/delete_series
~~~

Tùy cấu hình phải bật admin API; có thể bị chặn bởi reverse proxy. Đây là thao tác làm thay đổi dữ liệu, không phải truy vấn read-only.

**Không chạy trong production chỉ để thực hành.** Một matcher quá rộng có thể xóa lịch sử của nhiều dịch vụ. Cần backup, phê duyệt và quy trình xác minh phạm vi trước mọi thao tác xóa.

### 11.4. Tombstones và retention khác nhau

| Cơ chế | Đối tượng tác động | Thời điểm reclaim |
| --- | --- | --- |
| Tombstone | Những khoảng samples của series | Sau khi rewrite/compaction |
| Time retention | Những blocks đã hoàn toàn hết hạn | Khi cleanup xóa block |
| Size retention | Những persistent blocks cũ cần dọn theo dung lượng | Khi cleanup xóa block |
| Sửa instrumentation | Samples/series **tương lai** | Blocks lịch sử còn tới retention/cleanup |

Nếu đã giảm cardinality tại nguồn, đừng kỳ vọng index của các blocks lịch sử tự thu nhỏ ngay lập tức. Đó là phần dữ liệu đã được lưu; cần thời gian retention/compaction hoặc chính sách xóa có kiểm soát.

## 12. Retention và dung lượng lưu trữ

### 12.1. Retention theo thời gian

Flag:

~~~text
--storage.tsdb.retention.time=15d
~~~

giới hạn dữ liệu lịch sử local. Khi không cấu hình cả time và size retention, Prometheus thường mặc định **15 ngày**.

Vì đơn vị quản lý là block, cleanup chỉ xóa **block hoàn toàn hết hạn**, không xóa từng sample ngay khi vừa vượt đúng tuổi dữ liệu. Tài liệu Prometheus lưu ý dọn block có thể chạy nền, chậm thêm một khoảng.

### 12.2. Retention theo size

Flag:

~~~text
--storage.tsdb.retention.size=80GB
~~~

giới hạn persisted blocks được giữ theo dung lượng. Nếu cả time và size retention được đặt, **điều kiện nào bị chạm trước** có thể quyết định dữ liệu bị dọn.

Một hiểu nhầm quan trọng: retention size không phải **trần tuyệt đối** của toàn thư mục TSDB. WAL, checkpoints, chunks_head và block đang compaction cũng cần disk. Khi cleanup chạy, chỉ persisted blocks được loại để tôn trọng size retention.

### 12.3. Dự phòng headroom

Giả sử volume 200 GiB. Nếu đặt retention.size tương đương 200 GiB, không còn dự phòng cho:

- WAL replay/checkpoint.
- M-mapped Head chunks.
- Các blocks nguồn và block kết quả cùng tồn tại khi compaction.
- Metadata, filesystem overhead và biến động ingestion.

Prometheus gợi ý bắt đầu với retention size khoảng **80–85% dung lượng disk**, để lại **15–20%** dự phòng. Với volume 200 GiB, 80% là **160 GiB**. Đây là khuyến nghị sizing, không phải đảm bảo disk usage luôn dưới 160 GiB.

### 12.4. Retention mới không khôi phục dữ liệu cũ

Nếu đã xóa blocks vì retention 15 ngày, đổi sang 30 ngày **không tự tái tạo** samples. Muốn khôi phục cần snapshot/backup hoặc hệ thống long-term storage đã lưu dữ liệu.

Khi giảm retention, phải đánh giá tác động tới phân tích sự cố, SLO, tuân thủ dữ liệu, dashboards và các query dùng `offset`.

## 13. WAL, chunks_head và sao lưu nhất quán

### 13.1. WAL segments

Tài liệu Prometheus mô tả các WAL segments thường khoảng **128 MB**. WAL bảo vệ dữ liệu Head chưa persist đầy đủ và cần được replay khi khôi phục tiến trình.

WAL có thể tốn nhiều dung lượng hơn blocks vì không dùng cùng mức compact thành dữ liệu lịch sử. Không kết luận một WAL lớn nghĩa là index hỏng; cần xem ingest rate, Head, compaction và retention.

### 13.2. Không chia sẻ một TSDB path cho nhiều writers

Hai Prometheus processes cùng ghi vào một TSDB data directory sẽ gây nguy cơ corruption. Hệ thống HA thường dùng **những replicas có TSDB riêng** và cơ chế deduplication/remote storage ở tầng khác, không dùng một thư mục chung như database multi-writer.

### 13.3. Filesystem được hỗ trợ

Prometheus khuyến cáo filesystem local đáp ứng các semantics POSIX cần thiết; **NFS/EFS không được hỗ trợ** cho local TSDB vì rủi ro corruption.

Trong Kubernetes, chọn PersistentVolume phù hợp cả durability, latency và IOPS. Không nhầm “volume mount được” với “được Prometheus hỗ trợ cho TSDB”.

### 13.4. Vì sao copy live data directory có thể không nhất quán?

Trong lúc copy:

- Head và WAL đang đổi liên tục.
- Compaction có thể tạo block mới.
- Source blocks có thể được xóa sau compact.
- Các files trong một block được đọc vào những thời điểm khác nhau.

Bản copy không được phối hợp có thể thiếu file hoặc không nhất quán giữa block, WAL và Head.

Nên dùng **snapshot được Prometheus hỗ trợ**, filesystem snapshot nhất quán hoặc tạm dừng tiến trình theo quy trình backup đã kiểm thử.

### 13.5. Snapshot API cần quyền quản trị

Prometheus có endpoint:

~~~http
POST /api/v1/admin/tsdb/snapshot
~~~

Cần bật/configure admin API phù hợp, và phải kiểm tra tùy chọn snapshot để hiểu phạm vi Head/blocks được bao gồm ở bản Prometheus đang dùng. **Không gọi endpoint này trên production chỉ để thử bài học.**

Sau restore, kiểm tra cả sức khỏe TSDB **và** các query thời gian/labels quan trọng; thấy process chạy không chứng minh mọi sample lịch sử đã khôi phục.

## 14. Quan sát blocks bằng `promtool`

Lệnh sau minh họa cách **đọc** TSDB của Prometheus trên Linux. Không được chạy trên hệ thống thật ngoài phạm vi quyền quản trị. Trong môi trường nhạy cảm, nên dùng một snapshot hoặc bản sao read-only.

### 14.1. Liệt kê blocks

~~~bash
promtool tsdb list /var/lib/prometheus
~~~

Để xem ngày/đơn vị thân thiện hơn:

~~~bash
promtool tsdb list --human-readable /var/lib/prometheus
~~~

Output thường cho:

~~~text
BLOCK ULID    MIN TIME    MAX TIME    DURATION    NUM SAMPLES    NUM CHUNKS    NUM SERIES    SIZE
...
~~~

Không lấy một block tồn tại trên disk rồi kết luận nó chắc chắn đang được load: API `/api/v1/status/tsdb/blocks` phản ánh các blocks đang được TSDB nhận diện theo version/khả năng API.

### 14.2. Phân tích series/labels trong một block

~~~bash
promtool tsdb analyze /var/lib/prometheus
~~~

Công cụ thường phân tích **block mới nhất** nếu không chỉ định ULID. Chỉ rõ một block:

~~~bash
promtool tsdb analyze --limit=10 \
  /var/lib/prometheus \
  01JZ8JKZY6XSK3PTDP9ZKRWT60
~~~

Tùy phiên bản, output giúp điều tra:

- Metrics tiêu thụ nhiều series.
- Labels và label pairs có cardinality lớn.
- Các giá trị nhãn đóng góp nhiều series.
- Churn và đặc điểm compaction.

Kiểm tra cú pháp bằng `promtool tsdb analyze --help` đúng phiên bản. Kết quả của **một block** không phải số unique active series toàn database.

### 14.3. Phân tích selector theo metric

Một số phiên bản hỗ trợ `--match`:

~~~bash
promtool tsdb analyze --match='{__name__="http_requests_total"}' \
  /var/lib/prometheus \
  01JZ8JKZY6XSK3PTDP9ZKRWT60
~~~

Đây chỉ là ví dụ một set matchers, không phải truy vấn PromQL bất kỳ. Nếu command/version báo không hỗ trợ, kiểm tra help chính thức thay vì sửa file TSDB.

### 14.4. Đọc metadata với `jq`

~~~bash
find /var/lib/prometheus -maxdepth 2 -name meta.json -print
~~~

~~~bash
jq '{ulid,minTime,maxTime,stats,compaction}' \
  /var/lib/prometheus/01JZ8JKZY6XSK3PTDP9ZKRWT60/meta.json
~~~

Các lệnh này đọc text metadata, **không kiểm tra CRC toàn bộ index/chunks** và không thay thế việc Prometheus load block thành công.

### 14.5. Xem blocks qua HTTP API

~~~bash
curl --fail --silent --show-error \
  'http://localhost:9090/api/v1/status/tsdb/blocks' \
  | jq '.data.blocks[] | {ulid,minTime,maxTime,stats,compaction}'
~~~

Endpoint được đánh dấu **experimental** trong tài liệu Prometheus. Một managed backend có thể không hỗ trợ, hoặc schema khác; không hardcode output cho automation mà không kiểm thử version.

## 15. Tự giám sát TSDB của Prometheus

Prometheus thường xuất self-metrics. Một số ví dụ cần đối chiếu với `/metrics` của phiên bản đang triển khai:

~~~promql
prometheus_tsdb_head_series
~~~

~~~promql
prometheus_tsdb_head_chunks
~~~

~~~promql
prometheus_tsdb_head_samples_appended_total
~~~

~~~promql
prometheus_tsdb_compactions_total
~~~

~~~promql
prometheus_tsdb_compactions_failed_total
~~~

Không phải mọi version đều có cùng tên metric/label set; nếu metric vắng mặt, không tùy tiện biến nó thành 0.

### 15.1. Head series tăng

~~~promql
prometheus_tsdb_head_series
~~~

Sự tăng đột biến sau một rollout có thể do:

- Một nhãn động như `order_id`.
- Tăng số targets hoặc scrape duplication.
- Đổi labels `pod`/`instance` làm tạo chuỗi mới.
- Bật nhiều histogram buckets hoặc metric families.
- Churn từ các workload sống ngắn.

Kết hợp số liệu Head hiện tại với phân tích persisted blocks để tìm nguồn, không đồng nhất hai loại thống kê.

### 15.2. Tốc độ ingest

Nếu metric hiện diện:

~~~promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
~~~

Giá trị có đơn vị **samples/giây**. Nếu series count tăng dù traffic ứng dụng ổn định, cần xem những metrics mới và label dimensions.

### 15.3. Compaction failures

Nếu metric hiện diện:

~~~promql
increase(prometheus_tsdb_compactions_failed_total[1h])
~~~

Giá trị tăng là tín hiệu điều tra logs, disk capacity, filesystem errors, OOM và quá trình compaction. Không nên restart liên tục trước khi hiểu nguyên nhân.

### 15.4. Query engine cũng cần theo dõi

Một TSDB có index tốt không làm mọi PromQL queries nhanh. Query chậm có thể do:

- Regex/negative matchers chọn quá nhiều series.
- Khoảng query quá dài.
- Query range quá nhiều steps.
- Histograms/recording rules/joins có nhiều inputs.
- CPU, page cache và disk I/O pressure.
- Churn làm giảm hiệu quả nén và cache.

Dùng Query inspector/Grafana và query stats API nếu phiên bản hỗ trợ, không chỉ nhìn số lượng ULID folders.

## 16. Runbook: block storage tăng sau rollout

### Bước 1 — Xác minh triệu chứng

Ghi lại:

~~~text
Thời điểm disk usage tăng:
Có deployment nào vừa diễn ra?
Head series tăng hay chỉ wal/blocks tăng?
Compaction đang chạy hoặc thất bại?
Query latency tăng cho những dashboards nào?
~~~

Đừng coi mọi spike disk là memory leak; compaction có thể cần dung lượng tạm thời.

### Bước 2 — Kiểm tra Head và ingest

~~~promql
prometheus_tsdb_head_series
~~~

~~~promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
~~~

Đối chiếu trước/sau rollout, trên đúng Prometheus replica/backend, xem metric thực có tồn tại.

### Bước 3 — Xem blocks theo thời gian

~~~bash
promtool tsdb list --human-readable /var/lib/prometheus
~~~

Tìm blocks có size, `numSeries`, `numChunks` tăng bất thường so với block có thời lượng và traffic tương tự.

### Bước 4 — Tìm nguồn cardinality

~~~bash
promtool tsdb analyze --limit=20 /var/lib/prometheus
~~~

Kiểm tra `uri`, `pod_uid`, `user_id`, `order_id` và metric families tăng vọt. Một bộ nhãn bị tạo theo từng request thường là nguyên nhân cần sửa tại instrumentation.

### Bước 5 — Khắc phục từ nguồn

- Chuẩn hóa URL templates và bỏ ID biến động.
- Giới hạn label values hữu hạn.
- Sửa scrape duplication/discovery/relabeling sai.
- Giảm metric families/buckets không cần thiết.
- Dùng recording rules đã kiểm chứng cho query lặp, nhưng cân nhắc series mới tạo.
- Tối ưu dashboard selectors, aggregation, time range và step.

**Không xóa** `chunks/`, `index` hoặc sửa `meta.json` trên TSDB đang chạy để giảm số series.

### Bước 6 — Xác nhận

- Head series/ingest rate ổn định lại.
- Các blocks mới có stats/size hợp lý.
- Compaction không còn lỗi.
- Grafana query performance cải thiện.
- Metric labels thay đổi không làm vỡ dashboards/alerts.
- Dữ liệu lịch sử cũ được dọn theo retention, không phải lập tức khi sửa exporter.

## 17. Khi nghi ngờ corruption hoặc mất lịch sử

| Triệu chứng | Khả năng cần điều tra |
| --- | --- |
| Không đọc được `meta.json` | JSON/format/version/file thiếu |
| `index` báo checksum lỗi | Index corrupt hoặc I/O/filesystem lỗi |
| Đọc chunk thất bại | Chunk segment lỗi hoặc reference sai |
| Disk đầy khi compact | Thiếu headroom cho block kết quả |
| Restart rất lâu | WAL replay lớn hoặc disk quá chậm |
| Mất một khoảng lịch sử | Retention, block bị xóa hoặc corruption |
| Vẫn có data hiện tại, thiếu dữ liệu quá khứ | Head hoạt động nhưng block lịch sử gặp sự cố |
| Không thấy block ULID mới | Head chưa compact hoặc compaction bị lỗi |
| Block overlap | Backfill/OOO hoặc lifecycle đặc biệt |
| Xóa series nhưng size không giảm | Tombstone chờ rewrite/compaction |
| `numSeries` tăng nhưng traffic không đổi | Label churn/cardinality |
| Query chậm với matcher rộng | Phải chọn/đọc rất nhiều series/chunks |

### 17.1. Quy trình an toàn

1. Kiểm tra disk, logs, filesystem, version và retention.
2. Không xóa hay sửa blocks khi Prometheus vẫn đang ghi.
3. Tạo snapshot/backup nhất quán theo quy trình được hỗ trợ.
4. Dùng tools đọc metadata và kiểm tra blocks trên snapshot/read-only copy.
5. Nếu corruption thật, ưu tiên restore block từ backup đáng tin.
6. Chỉ cân nhắc xóa block hỏng hoặc WAL như **biện pháp cuối cùng**, đã chấp nhận mất dữ liệu và có người phê duyệt.
7. Sau khôi phục, chạy queries qua những time ranges và labels quan trọng để xác minh tính toàn vẹn.

### 17.2. Vì sao không sửa JSON metadata?

`meta.json` dễ mở bằng editor nhưng nó là **một phần format database**. Đổi `minTime` không làm chunks có nhiều dữ liệu hơn; ngược lại có thể gây sai phạm vi truy vấn. Đổi `stats.numSeries` không giảm số series thật. Đổi sources/level có thể làm compaction bookkeeping không nhất quán.

### 17.3. Vì sao không đặt hai Prometheus trên cùng NFS path?

Local TSDB không được thiết kế cho shared multi-writer storage; NFS/EFS còn không được hỗ trợ cho local TSDB vì rủi ro corruption/consistency. HA cần replicas có data directories riêng và giải pháp remote/dedup phù hợp.

## 18. Bài tập thực hành có đáp án

### Bài 1 — Tên file block

Một block đã persist gồm những file nào và chúng đóng vai trò gì?

**Đáp án:** `meta.json` xác định metadata/time range; `index` ánh xạ labels/series/chunk refs; `chunks/` chứa mẫu nén; `tombstones` đánh dấu vùng xóa logic.

### Bài 2 — Head và block

Prometheus vừa scrape `up=1` nhưng chưa thấy ULID block mới. Có thể query sample không?

**Đáp án:** Có, vì sample mới còn trong **Head** và query engine đọc Head.

### Bài 3 — Đơn vị timestamp

`minTime=1704067200000` là giây hay mili-giây?

**Đáp án:** **Unix milliseconds**, không được đưa nguyên vào tham số HTTP API cần Unix seconds mà không đổi đơn vị.

### Bài 4 — Khoảng thời gian nửa mở

Block bao phủ `[00:00,02:00)`. Sample đúng `02:00` thuộc block ấy không?

**Đáp án:** Không, `maxTime` là biên **exclusive**.

### Bài 5 — Giao postings

Cho:

~~~text
__name__=http_requests_total -> S1,S2,S3
job=checkout                -> S1,S2,S4
status=500                 -> S2
~~~

Truy vấn `http_requests_total{job="checkout",status="500"}` chọn gì?

**Đáp án:** **S2**, vì nó nằm trong giao của ba tập.

### Bài 6 — Index theo sample value?

Query `http_requests_total{job="checkout"} > 10000` có postings theo số 10000 không?

**Đáp án:** Không. Index chọn series theo labels, engine đọc samples rồi mới so sánh số.

### Bài 7 — Nhiều blocks

Ba blocks đều có `stats.numSeries=700`. Có thể nói hiện tại có 2100 unique active series?

**Đáp án:** Không. Cùng series có thể tồn tại trong cả ba; stats theo block không phải active unique cardinality.

### Bài 8 — Compaction thay references

Block A/B được compact thành D. Có được giữ chunk offset của A để đọc D không?

**Đáp án:** Không. Block D có index/chunks và references riêng, có thể được xây lại.

### Bài 9 — Tombstones

Series đã delete nhưng block chưa nhỏ đi. Vì sao?

**Đáp án:** Tombstones xóa logic; reclaim dung lượng vật lý cần rewrite/compaction hoặc retention cleanup.

### Bài 10 — Dynamic labels

Exporter có `uri="/orders/12345"`, `uri="/orders/12346"`... Điều gì xảy ra?

**Đáp án:** Mỗi giá trị tạo label set/series mới, tăng overhead Head/index/WAL/chunks. Dùng route template `/orders/{orderId}`.

### Bài 11 — Query qua biên block

Query `rate(metric[5m])` tại 10:02, A kết thúc 10:00, B bắt đầu 10:00. Có cần A không?

**Đáp án:** Có thể cần samples từ 09:57..10:00 ở A và samples 10:00..10:02 ở B/Head.

### Bài 12 — Retention size

Volume 200 GiB, đặt retention.size = 200 GiB. Đã an toàn chưa?

**Đáp án:** Chưa. WAL/chunks_head và compaction cần headroom, nên đặt ngưỡng thấp hơn với dự phòng phù hợp.

### Bài 13 — WAL bị xóa

Xóa `wal/` khi Head chưa compact có hậu quả gì?

**Đáp án:** Có thể mất samples mới chưa được persist và gây rủi ro recovery. Không làm vậy nếu chưa có quy trình khôi phục/phê duyệt.

### Bài 14 — Sao lưu

Vì sao copy một live TSDB directory không đồng nghĩa một backup nhất quán?

**Đáp án:** Các files thay đổi trong lúc copy; cần snapshot/backup được hỗ trợ hoặc quy trình đảm bảo tính nhất quán.

### Bài 15 — Cardinality

Công cụ nào giúp xem series/label pairs của một persisted block?

**Đáp án:** `promtool tsdb analyze /var/lib/prometheus [blockULID]` theo cú pháp tool đã xác minh và trên snapshot/path thích hợp.

### Bài 16 — HA và NFS

Có nên để hai Prometheus replicas cùng ghi một TSDB folder trên NFS?

**Đáp án:** Không. Local TSDB không dành cho shared multi-writer; NFS/EFS không được Prometheus hỗ trợ cho local TSDB.

## 19. Checklist vận hành TSDB blocks

- [ ] Phân biệt Head/WAL/chunks_head với ULID persisted blocks.
- [ ] Biết vị trí thực của `--storage.tsdb.path`.
- [ ] Hiểu một block bao phủ thời gian, chứa nhiều metrics/series.
- [ ] Nhận diện đúng `meta.json`, `index`, `chunks/` và `tombstones`.
- [ ] Xác nhận `minTime/maxTime` tính bằng milliseconds và phạm vi `[min,max)`.
- [ ] Không suy rằng mọi block dài đúng hai giờ sau compaction.
- [ ] Hiểu ULID định danh block chứ không phải series.
- [ ] Biết `numSeries` là số series của một block, không phải active unique series.
- [ ] Hiểu symbol table khử trùng strings.
- [ ] Hiểu series entries ánh xạ label sets với chunk references.
- [ ] Hiểu postings lists chọn series theo cặp label.
- [ ] Không nhầm index theo labels với phép lọc sample values.
- [ ] Hiểu regex/negative matchers có thể chọn nhiều series hơn dự kiến.
- [ ] Biết chunks được mã hóa/nén, chứa samples của series.
- [ ] Hiểu query có thể chạm nhiều blocks và Head khi range qua biên.
- [ ] Hiểu staleness/lookback có thể làm series lịch sử vắng mặt tại hiện tại.
- [ ] Biết compaction tạo block/index mới và có thể tăng disk tạm thời.
- [ ] Không tự xóa blocks khi thấy overlaps hoặc ULID đổi.
- [ ] Hiểu tombstone xóa logic, dung lượng giảm khi rewrite/cleanup.
- [ ] Hiểu retention time/size thường dọn whole blocks.
- [ ] Dự trù headroom cho WAL, chunks_head và compaction.
- [ ] Không chỉnh thủ công `meta.json`/`index`/`chunks` trong TSDB đang chạy.
- [ ] Không xóa WAL để chữa disk-full mà chưa hiểu mất dữ liệu.
- [ ] Không dùng NFS/EFS hoặc multi-writer TSDB path.
- [ ] Biết `promtool tsdb list/analyze` và API blocks có thể thay đổi theo version.
- [ ] Theo dõi Head series, ingest rate, compaction failures và disk usage.
- [ ] Giảm label cardinality từ instrumentation thay vì chỉ tăng disk.
- [ ] Sao lưu/khôi phục nhất quán và kiểm thử queries sau restore.

**Ghi nhớ:** `meta.json` cho biết **block nào và khoảng thời gian gì**; `index` cho biết **series có bộ nhãn nào và chunks nằm ở đâu**; `chunks/` giữ **samples thực đã nén**; `tombstones` đánh dấu **phần dữ liệu cần bị loại khỏi kết quả**. Prometheus dùng lọc **theo thời gian và theo nhãn** trước khi đọc/giải mã mẫu, giúp query hữu ích ngay cả trên TSDB lớn. Dù vậy, label cardinality quá cao vẫn gây chi phí lớn cho Head, index, WAL, disk và truy vấn.

## Tài liệu tham khảo

- [Prometheus — Storage: on-disk layout, compaction, retention, WAL và filesystem](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — TSDB index disk format: symbols, series, postings và TOC](https://github.com/prometheus/prometheus/blob/main/tsdb/docs/format/index.md)
- [Prometheus — Block metadata structure](https://github.com/prometheus/prometheus/blob/main/tsdb/block.go)
- [Prometheus — HTTP API: TSDB blocks](https://prometheus.io/docs/prometheus/latest/querying/api/#tsdb-blocks)
- [Prometheus — promtool tsdb list/analyze](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus — TSDB chunk format](https://github.com/prometheus/prometheus/blob/main/tsdb/docs/format/chunks.md)
- [Prometheus — TSDB WAL format](https://github.com/prometheus/prometheus/blob/main/tsdb/docs/format/wal.md)
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus — PromQL querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Metric and label naming practices](https://prometheus.io/docs/practices/naming/)
