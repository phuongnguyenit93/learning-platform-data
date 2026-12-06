# TSDB cục bộ lưu mẫu, nhãn và chỉ mục như thế nào

Một exporter công bố metric `http_requests_total` với các nhãn `job`, `instance`, `method` và `route`. Khi Prometheus scrape mỗi 15 giây, nó không ghi lại một dòng JSON đầy đủ gồm tên metric và tất cả nhãn cho **từng** mẫu. Thay vào đó, Prometheus nhận diện một **time series** bằng bộ nhãn, giữ các samples liên tiếp theo thời gian trong **chunks nén**, dùng **index** để tìm series theo nhãn, và có cơ chế **Head + Write-Ahead Log (WAL)** để tiếp nhận dữ liệu mới và phục hồi sau sự cố.

Đó là nền tảng của **Time Series Database (TSDB) cục bộ** trong Prometheus. Thiết kế này phục vụ hai yêu cầu tưởng như đối lập: ghi liên tục rất nhiều samples theo chu kỳ scrape và cho phép truy vấn linh hoạt như `rate(http_requests_total{job="api"}[5m])`, `sum by(route)(...)` hoặc tìm các labels qua HTTP API.

Bài thuộc chương **TSDB** của module `OBSERVABILITY_METRICS_PROMETHEUS`: vận hành Prometheus từ chuỗi thời gian, scrape, discovery, relabeling đến PromQL, thiết kế labels, recording/alerting rules, tích hợp Grafana và giải quyết cardinality/hiệu năng. Trọng tâm ở đây là **mô hình lưu trữ**: cái gì nằm trong mỗi sample, cái gì nằm trong định danh series, cách index dẫn tới chunks, và vì sao cách đặt nhãn quyết định chi phí TSDB.

**Ý chính cần nhớ:** **labels xác định series; samples là các giá trị theo timestamp của series đó; index ánh xạ điều kiện nhãn thành tập series; chunks chứa dữ liệu mẫu đã nén**. Head/WAL xử lý đoạn dữ liệu đang ghi, còn các block trên đĩa giúp lưu và đọc dữ liệu lịch sử hiệu quả.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Biểu diễn chính xác một time series bằng `__name__` và tập cặp nhãn; phân biệt metric name với labelset và sample.
2. Giải thích sample gồm **timestamp + giá trị**, với kiểu float hoặc native histogram phù hợp, không phải một object lặp toàn bộ nhãn mỗi scrape.
3. Vẽ luồng từ exporter → scrape/relabel → append → Head/WAL → persistent block → PromQL.
4. Nhận diện các thành phần trong thư mục dữ liệu: `wal/`, `chunks_head/`, thư mục block có ID và `chunks/`, `index`, `meta.json`, `tombstones`.
5. Giải thích WAL là gì, khôi phục ra sao và vì sao WAL **không phải kho lưu trữ lịch sử dài hạn**.
6. Mô tả vai trò của **symbol table**, **series entries**, **postings lists** và **chunk references** trong index từng block.
7. Theo dõi ví dụ truy vấn có nhiều label matchers: chọn candidates bằng postings, xác định chunks theo thời gian, giải nén samples, đánh giá PromQL.
8. Phân biệt **head series**, **active/visible time series**, **sample ingestion rate**, **cardinality** và **series churn**.
9. Hiểu compaction, tombstones, retention và giới hạn durability của TSDB cục bộ.
10. Dùng API và công cụ quan sát phù hợp để khám phá labels/series/blocks mà không sửa các tệp TSDB đang chạy.

## 2. Cần phân biệt metric, series, sample và label

Xem một số dòng exposition nhận được từ exporter:

```text
# HELP http_requests_total Total HTTP requests.
# TYPE http_requests_total counter
http_requests_total{method="GET",route="/orders",code="200"} 120
http_requests_total{method="POST",route="/orders",code="201"} 32
http_requests_total{method="GET",route="/orders",code="500"} 3
```

Sau khi scrape, Prometheus thường bổ sung các nhãn đích như `job` và `instance` (theo target labels/relabeling đã cấu hình). Ví dụ series đầu có thể được định danh bằng:

```text
{__name__="http_requests_total",
 job="checkout",
 instance="checkout-a:8080",
 method="GET",
 route="/orders",
 code="200"}
```

Một sample của series đó tại một thời điểm:

```text
timestamp: 2026-12-06T10:00:00Z
value:     120
```

Lần scrape tiếp theo:

```text
timestamp: 2026-12-06T10:00:15Z
value:     124
```

**Hai mẫu trên thuộc cùng một series**, vì bộ nhãn giống hệt nhau. Giá trị có thể thay đổi theo thời gian (Counter thường tăng, có thể reset khi restart); **giá trị không phải một phần định danh series**.

| Khái niệm | Ví dụ | Vai trò |
|---|---|---|
| Metric name | `http_requests_total` | Tên đại lượng; được biểu diễn bằng nhãn đặc biệt `__name__` trong TSDB |
| Label name | `route` | Tên một chiều phân loại |
| Label value | `/orders` | Giá trị của chiều phân loại đó |
| Labelset | `{__name__="http_requests_total",job="checkout",instance="checkout-a:8080",route="/orders",method="GET",code="200"}` | **Định danh duy nhất của series** trong cùng tập dữ liệu |
| Sample | `(timestamp, 120)` | Quan sát tại một thời điểm của series |
| Chunk | Nhiều samples liên tiếp của **một series** | Đơn vị lưu/đọc dữ liệu được nén |
| Index entry | Label pairs và references tới chunks | Giúp tìm đúng series và địa chỉ dữ liệu |

### 2.1. Tên metric là nhãn `__name__`

Hai cách chọn sau tương đương về tập series trong trường hợp tên metric thông thường:

```promql
http_requests_total
```

```promql
{__name__="http_requests_total"}
```

`__name__` là **nhãn đặc biệt biểu diễn metric name**, không phải một cột vật lý độc lập được bắt buộc lưu cạnh mỗi giá trị. Prometheus có những quy tắc riêng khi phép toán PromQL giữ hoặc bỏ metric name; điều đó thuộc **kết quả truy vấn**, không làm thay đổi series gốc đang được lưu.

### 2.2. Thứ tự nhãn không làm thay đổi định danh

Hai biểu diễn:

```text
http_requests_total{job="checkout",route="/orders",code="200"} 120
http_requests_total{code="200",route="/orders",job="checkout"} 120
```

định danh **cùng một series** nếu những nhãn khác cũng giống nhau. TSDB chuẩn hóa/sắp xếp labels cho việc so sánh và encode; **thứ tự viết nhãn trong exposition không tạo series mới**.

Ngược lại, chỉ cần **một giá trị nhãn khác** thì là series khác:

```text
{__name__="http_requests_total",job="checkout",instance="a",code="200"}
{__name__="http_requests_total",job="checkout",instance="b",code="200"}
```

Hai series có thể có cùng timestamp và cùng value, nhưng vẫn khác vì `instance` khác.

## 3. Từ scrape tới local TSDB: đường đi ghi dữ liệu

```mermaid
flowchart TD
    EX["Exporter /metrics<br/>metric + labels + value"] --> SD["Target discovery & relabeling"]
    SD --> SC["Scrape & parse exposition"]
    SC --> MR["Metric relabeling / validation"]
    MR --> APP["TSDB append<br/>nhận diện series + sample"]
    APP --> HEAD["Head: index đang hoạt động<br/>chunks mới"]
    APP --> WAL["WAL: log phục hồi"]
    HEAD --> COMPACT["Ghi block / compaction"]
    WAL -. "Replay sau restart" .-> HEAD
    COMPACT --> BLOCKS["Blocks bất biến<br/>index + chunks + meta"]
    HEAD --> QUERY["Querier PromQL"]
    BLOCKS --> QUERY
```

Một chuỗi hoạt động điển hình:

1. **Service discovery** xác định target; target relabeling có thể giữ/bỏ target và biến đổi nhãn.
2. Prometheus **scrape** endpoint, phân tích metric families, labels, samples; thêm nhãn đích theo cấu hình.
3. **Metric relabeling** có thể loại một sample hoặc thay đổi nhãn trước khi local ingest.
4. TSDB **append** sample vào series được nhận diện bằng bộ nhãn hoàn chỉnh. Với một labelset chưa gặp trong Head hiện tại, TSDB phải tạo cấu trúc series/index thích hợp.
5. Dữ liệu mới được xử lý trong **Head** và cơ chế **WAL** hỗ trợ phục hồi.
6. Theo chu kỳ, Head tạo các **persistent blocks**; compaction gộp các blocks để tối ưu lưu trữ/lịch sử.
7. PromQL query dữ liệu từ **Head và các blocks liên quan**, hợp nhất theo series/time range.

**Không hiểu nhầm:** `relabel_configs` trước scrape và `metric_relabel_configs` sau scrape có thể thay đổi **cardinality được ingest**, nhưng không sửa các blocks lịch sử đã lưu. `write_relabel_configs` của remote write lại nằm trên đường gửi ra external storage; nó **không** tự xóa series khỏi TSDB cục bộ.

## 4. Một sơ đồ vật lý: các thành phần trong data directory

Prometheus Server dùng data path xác định bởi `--storage.tsdb.path` (thường là `data/` trong cài đặt mặc định). Một layout minh họa:

```text
data/
├── 01JH0000000000000000000001/
│   ├── chunks/
│   │   ├── 000001
│   │   └── 000002
│   ├── index
│   ├── meta.json
│   └── tombstones
├── 01JH0000000000000000000002/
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
```

**Tên block ID trên chỉ minh họa dạng ULID**, không phải IDs có thật. Số file/entry thực tế và việc xuất hiện `tombstones`/`chunks_head`/`lock` phụ thuộc phiên bản, dữ liệu và trạng thái runtime. Một số bản có thêm thư mục `wbl/` cho chức năng out-of-order hoặc các artifacts khác; không nên coi ví dụ là sơ đồ bất biến của mọi release.

| Đường dẫn | Vai trò chính | Cần hiểu |
|---|---|---|
| `wal/` | Nhật ký append phục vụ khôi phục dữ liệu Head | Không phải kho truy vấn lịch sử dài hạn |
| `chunks_head/` | Các chunks thuộc Head được memory-map ra đĩa | Không tự thay thế toàn bộ persistent block |
| `<ULID>/chunks/` | Dữ liệu samples đã nén của persistent block | Chunks thuộc từng series/time ranges |
| `<ULID>/index` | Symbol table, series entries, postings và references | Tìm series theo label matchers và địa chỉ chunks |
| `<ULID>/meta.json` | Metadata block, thời gian, thống kê/compaction | Không chứa bản sao toàn bộ samples |
| `<ULID>/tombstones` | Dấu xóa series/time intervals | Xóa logic trước khi dữ liệu được loại vật lý |
| `lock` (nếu có) | Kiểm soát quyền mở thư mục dữ liệu | Không chạy nhiều Prometheus writers chung một TSDB path |

### 4.1. Vì sao block có ULID thay vì tên metric?

Mỗi **block** chứa dữ liệu của **nhiều series trong một khoảng thời gian**, chứ không phải một thư mục riêng cho mỗi metric. Block ID dạng ULID giúp phân biệt các block generations; `meta.json` cho biết thời gian hiệu lực và quá trình compaction. Một query có thể đọc nhiều blocks lịch sử và Head, trong mỗi block lại chọn các series/chunks thỏa label matchers.

**Sai lầm thường gặp:** mở thư mục `data/` và mong thấy `http_requests_total.csv`. TSDB là định dạng nhị phân riêng, không có file “mỗi metric một CSV”.

## 5. Head: phần dữ liệu đang thay đổi

**Head** là vùng TSDB chịu trách nhiệm nhận các samples mới nhất. Nó có một index/cấu trúc series đang hoạt động, duy trì labels và chunks chưa trở thành persistent block hoàn chỉnh. Head vừa cần xử lý append liên tục vừa phải trả dữ liệu cho query theo thời gian gần hiện tại.

Một chuỗi hoạt động minh họa:

```text
t=10:00:00   {job="api",instance="a"} → value=100
t=10:00:15   {job="api",instance="a"} → value=108
t=10:00:30   {job="api",instance="a"} → value=116

Head index: series A ↔ labelset
Head chunks: [100,108,116,...] + timestamps (được encode)
WAL: records cần thiết cho replay
```

**Không chính xác khi gọi toàn bộ Head là RAM thuần túy.** Các phiên bản Prometheus hiện đại có **memory-mapped Head chunks** trong `chunks_head/`. Một phần trạng thái Head/index vẫn cần bộ nhớ, và WAL giúp phục hồi nếu tiến trình dừng bất thường. Head/Head chunks/WAL có chức năng khác nhau, không phải ba bản sao tương đương của cùng một định dạng.

### 5.1. Head series count có đồng nghĩa số series đang hiển thị không?

`prometheus_tsdb_head_series` là metric thường được dùng để quan sát **số series được TSDB Head giữ/track**, không phải chắc chắn số series hiện trả về bởi instant selector `up` hoặc tất cả các series từng tồn tại trên đĩa.

Ví dụ một series vừa ngừng được scrape có thể chưa bị loại khỏi cấu trúc Head nhưng đã **stale**, nên instant query không còn hiển thị. Ngược lại, query theo dữ liệu lịch sử vẫn có thể tìm series trong các blocks. Vì thế:

- **Head series** nói về tập series mà TSDB Head đang quản lý.
- **Series trả về ở timestamp T** phụ thuộc dữ liệu và **staleness/lookback** tại T.
- **Tổng series lịch sử** bao gồm những labelsets có thể đã hoàn toàn biến mất khỏi Head.

Không dùng một con số `prometheus_tsdb_head_series` để khẳng định chính xác “bao nhiêu targets đang up”.

## 6. WAL (Write-Ahead Log) giúp khôi phục như thế nào?

WAL là nhật ký append có thứ tự, lưu các records cần thiết để tái dựng state chưa được đưa đầy đủ vào persistent blocks. Khi Prometheus restart, TSDB có thể replay WAL cùng những thành phần Head liên quan để phục hồi dữ liệu mới.

```mermaid
flowchart LR
    ING["Samples vừa ingest"] --> APP["Append transaction"]
    APP --> W["WAL records: series / samples"]
    APP --> H["Head chunks + in-memory index"]
    STOP["Process crash / restart"] --> REPLAY["Open TSDB; replay WAL"]
    W --> REPLAY
    REPLAY --> H2["Khôi phục Head khả dụng"]
```

Theo tài liệu format, WAL có các **segment đánh số tuần tự**, kích thước segment mặc định thường **128 MiB**, cùng checkpoints phục vụ rút gọn/replay. Ghi chú “write-ahead” nghĩa là nhật ký phục vụ khôi phục trạng thái ghi; nó **không có nghĩa mỗi sample đã có bản sao an toàn trên một cụm phân tán**.

### 6.1. Điều WAL có và không có

| Phát biểu | Đúng? | Giải thích |
|---|---|---|
| WAL hỗ trợ khôi phục Head sau crash | **Đúng** | Replay records chưa được lưu đủ vào blocks |
| WAL là cơ chế replication tới Prometheus khác | **Không** | TSDB cục bộ không tự đồng bộ giữa các nodes |
| WAL là lưu trữ toàn bộ lịch sử theo retention 30 ngày | **Không** | Blocks giữ lịch sử; WAL là nhật ký các append gần đây |
| WAL luôn có thể cứu dữ liệu nếu ổ đĩa hỏng hoàn toàn | **Không** | WAL thường nằm cùng local disk, có thể mất cùng đĩa |
| Xóa `wal/` khi Prometheus đang chạy là cách dọn disk an toàn | **Không** | Có thể làm mất dữ liệu và phá khả năng recover |
| Cứ thấy nhiều WAL files là chắc chắn leak | **Không** | Churn/throughput/checkpoint/compaction ảnh hưởng WAL, cần đo cụ thể |

**Lưu ý tính bền vững:** WAL cải thiện khả năng phục hồi sau restart, nhưng data durability còn phụ thuộc flush/sync, filesystem, storage medium và thời điểm sự cố. Để có backup nhất quán, dùng snapshot/backup procedure chính thức; không cam kết “không mất một sample nào” chỉ vì WAL được bật.

## 7. Chunks: nén dãy timestamp và giá trị của một series

Khi một series có các mẫu:

```text
(10:00:00, 100)
(10:00:15, 103)
(10:00:30, 108)
(10:00:45, 112)
(10:01:00, 114)
```

Prometheus lưu các samples liền nhau trong **chunks** thay vì ghi mỗi sample thành một record văn bản đầy đủ. Chunks được encode/nén theo định dạng phù hợp loại sample. Với nhiều **float series**, TSDB dùng kỹ thuật nén timestamp và giá trị theo các pattern chênh lệch, thường được mô tả là XOR-based compression; với **native histogram**, có định dạng phù hợp cho count, sum và buckets.

### 7.1. Vì sao nén hiệu quả?

Metric scrape định kỳ thường có:

- Timestamp tương đối đều đặn, nên chênh thời gian giữa samples gần nhau.
- Giá trị Counter tăng dần, hoặc Gauge thay đổi trong miền không quá hỗn loạn.
- Labels **không đổi giữa hai samples của cùng series**.

TSDB tận dụng cấu trúc đó. Dù vậy, mức nén thực tế phụ thuộc sample types, tốc độ thay đổi, số chunks, histogram schemas và dữ liệu ingest; đừng giả định mọi hệ luôn chính xác “2 bytes/sample”.

### 7.2. Chunks không phải công cụ tìm nhãn

Nếu hỏi:

```promql
http_requests_total{
  job="checkout",
  method="GET",
  route="/orders"
}
```

TSDB không mở tất cả chunks rồi đọc từng sample để xem có label `job="checkout"` hay không. Điều kiện nhãn được xử lý qua **index** trước; chunks chứa các timestamps và values cần đọc sau khi đã xác định series tương ứng.

**Một chunk thuộc một series**, nhưng một series có thể có **nhiều chunks**, và các chunks của cùng series có thể nằm trong nhiều blocks khi truy vấn dải thời gian dài.

## 8. Block bất biến: dữ liệu lịch sử theo thời gian

Sau một khoảng ghi vào Head, Prometheus tạo **persistent block** từ các samples được gom theo time range. Tài liệu Prometheus mô tả các block đầu với thời lượng điển hình khoảng **hai giờ**; các block lớn hơn có thể hình thành nhờ compaction.

Một block lịch sử chứa:

```text
Block B (ví dụ một khoảng hai giờ)
  ├── index:
  │     tập labelsets, postings, chunk metadata
  ├── chunks:
  │     các compressed samples của nhiều series
  ├── meta.json:
  │     block ID, min/max time, thống kê và compaction metadata
  └── tombstones:
        các khoảng dữ liệu đã được đánh dấu xóa
```

**Block “bất biến”** nghĩa là các files chunks/index của block không được dùng như nơi append thêm từng sample mới theo mỗi scrape. Các tác vụ như compaction hoặc áp dụng tombstones thường **tạo block thay thế** thay vì sửa trực tiếp từng chunk đang tồn tại.

### 8.1. Metadata của block

`meta.json` thường mô tả:

| Trường/khái niệm | Ý nghĩa |
|---|---|
| `ulid` | ID của block |
| `minTime` | Mốc thời gian đầu của block, Unix milliseconds |
| `maxTime` | Mốc giới hạn trên cho range block, Unix milliseconds |
| `stats.numSamples` | Số samples được ghi trong block |
| `stats.numSeries` | Số series có trong block |
| `stats.numChunks` | Số chunks trong block |
| `compaction.level` | Mức gộp khi block được compact |
| `compaction.sources` | Các source block IDs liên quan |

Các trường chi tiết có thể thay theo phiên bản và loại block; **không viết script sửa trực tiếp `meta.json`** để “đổi thời gian lưu trữ”. Time ranges thường được biểu diễn dạng **nửa mở [minTime, maxTime)**; kiểm tra schema/version nếu xây công cụ chuyên dụng, không cộng trừ tùy ý với timestamp của samples.

### 8.2. Nhiều blocks cùng có cùng metric name

Một series `http_requests_total{job="checkout",instance="a"}` tồn tại 24 giờ sẽ có samples trải qua nhiều blocks. Query 24 giờ phải xét **từng block chồng lấp khoảng truy vấn** và Head nếu đến thời hiện tại.

Tên metric không quyết định block duy nhất. TSDB chia theo **thời gian và block generation**, rồi trong mỗi block index xác định series.

## 9. Index: cách lưu nhãn và tìm series nhanh

Đây là phần cốt lõi của câu hỏi “TSDB lưu **nhãn và chỉ mục** như thế nào”. Index mỗi persistent block có cấu trúc để:

1. Lưu các strings nhãn dùng lại nhiều lần mà không phải lặp toàn bộ.
2. Lưu danh sách series cùng labelset đã chuẩn hóa.
3. Lập **postings lists** từ cặp `label name = label value` sang các series references.
4. Lưu **metadata của chunks** (thời gian min/max và references) để đọc đúng đoạn samples.

### 9.1. Symbol table

Giả sử ba series:

```text
S1: {__name__="http_requests_total",job="api",instance="a",code="200"}
S2: {__name__="http_requests_total",job="api",instance="b",code="200"}
S3: {__name__="http_requests_total",job="api",instance="a",code="500"}
```

Các chuỗi `__name__`, `http_requests_total`, `job`, `api`, `instance`, `code`... xuất hiện lặp lại rất nhiều. **Symbol table** chứa tập strings được deduplicate và cho các entries khác tham chiếu. Nhờ vậy, mỗi series entry có thể dùng các references thay vì lưu tất cả các string UTF-8 một cách ngây thơ.

*Lưu ý:* các ví dụ dưới dùng ký hiệu S1/S2/S3 để học; reference/offset thực tế trong index nhị phân **không phải** chuỗi ký tự “S1”.

### 9.2. Series entries

Mỗi series entry ghi tập **label pairs** và metadata về các chunks thuộc series trong block. Label pairs được sắp xếp theo tên; chunk metadata chứa thời gian đầu/cuối cùng pointer đến chunk data trong segment.

```text
Series entry S1:
  labels: (__name__, http_requests_total), (code,200), (instance,a), (job,api)
  chunks:
    [t0..t1] -> chunk-ref C1
    [t2..t3] -> chunk-ref C2
```

**Kết quả:** sau khi index xác định S1, querier biết **đọc chunk nào** cho dải thời gian đang hỏi mà không phải giải nén toàn bộ tất cả chunks của S1.

### 9.3. Postings lists: index đảo theo label pair

Index dạng **inverted index**. Với mỗi cặp nhãn phổ biến:

```text
(__name__="http_requests_total") -> [S1, S2, S3]
(job="api")                    -> [S1, S2, S3]
(instance="a")                 -> [S1, S3]
(instance="b")                 -> [S2]
(code="200")                  -> [S1, S2]
(code="500")                  -> [S3]
```

Đây là **hình minh họa logic**, không phải nội dung text thật của file `index`. Danh sách thực chứa các references được encode nhị phân, tối ưu cho giao/intersection và các thao tác khác.

#### Ví dụ truy vấn giao các postings

```promql
http_requests_total{job="api",instance="a",code="500"}
```

TSDB có thể xử lý theo hướng:

```text
P(__name__="http_requests_total") = {S1, S2, S3}
P(job="api")                     = {S1, S2, S3}
P(instance="a")                  = {S1, S3}
P(code="500")                    = {S3}

Giao các tập = {S3}
Sau đó lấy metadata chunks của S3 và đọc samples.
```

Nếu query chọn `code=~"5.."`, engine cần xác định các label values khớp regex rồi kết hợp postings thích hợp. Một regex trên nhãn có **rất nhiều giá trị phân biệt** có thể tốn bộ nhớ/CPU dù cuối cùng chỉ trả ít series.

### 9.4. Index không lưu sẵn mọi kết quả PromQL

Index trả lời “**những series nào phù hợp labels?**”, không lưu sẵn:

- `rate(http_requests_total[5m])` cho mọi timestamp.
- `sum by(job)(...)` của mọi thời điểm.
- p95 từ histogram buckets.
- Kết quả join nhiều vectors.

Các phép `rate`/`sum`/vector matching vẫn do PromQL engine thực hiện trên samples đã được truy xuất. **Recording rules** nếu được cấu hình sẽ ghi những **series mới** vào TSDB; đó là dữ liệu được materialize qua rule evaluation, không phải một chức năng mặc định của postings.

## 10. Lộ trình đọc một truy vấn: từ matchers tới samples

Xét:

```promql
rate(
  http_requests_total{
    job="api",
    instance="a",
    code=~"5.."
  }[5m]
)
```

Một mô hình đơn giản hóa của đường truy vấn:

```mermaid
flowchart TD
    Q["PromQL selector + time range"] --> RANGE["Chọn Head và blocks giao với thời gian"]
    RANGE --> POST["Index postings theo name/job/instance/code"]
    POST --> SET["Tập series phù hợp nhãn"]
    SET --> REFS["Chunk metadata: minTime/maxTime + references"]
    REFS --> READ["Đọc/giải mã chunks cần thiết"]
    READ --> SAMPLES["Samples theo timestamp + series"]
    SAMPLES --> EVAL["PromQL rate, reset handling, filters"]
    EVAL --> RESULT["Vector/matrix kết quả"]
```

Diễn giải theo từng chặng:

1. Tại thời điểm đánh giá `T`, `[5m]` đòi samples trong khoảng liên quan **năm phút trước T**.
2. TSDB xác định các **persistent blocks và Head** có thời gian chồng lấp.
3. Với từng block phù hợp, index giúp tìm series có metric name/labels khớp `job`, `instance` và `code`.
4. Mỗi series entry cung cấp **chunk references và time bounds**, giúp loại chunks nằm ngoài khoảng cần đọc.
5. Querier đọc và giải nén chunks cần thiết, thu samples theo timestamp.
6. PromQL engine thực hiện `rate` cho Counter: tính tốc độ, có xét reset và extrapolation theo semantics.

**Không khẳng định từng bước được thực thi luôn đúng thứ tự tuần tự ở mọi version.** Prometheus có nhiều tối ưu về postings, caching, mmap và query execution. Sơ đồ nêu **vai trò logic**: index tìm series, metadata chọn chunks, chunks cung cấp samples, engine tính biểu thức.

### 10.1. Label matcher khác time range

Hai bộ lọc khác nhau:

| Điều kiện | Cơ chế chủ yếu | Đơn vị |
|---|---|---|
| `job="api"`, `code=~"5.."` | Label matcher qua index/postings | **Series** |
| `[5m]`, `start/end`, `@`, `offset` | Time range và chunk bounds | **Samples/chunks theo thời gian** |

Một query với selector hẹp nhưng range rất dài vẫn phải đọc **nhiều chunks trên một số ít series**. Ngược lại, query tại một mốc nhưng matcher rất rộng có thể phải xét **rất nhiều series** dù mỗi series chỉ cung cấp một sample gần thời điểm đó.

### 10.2. Query range lặp nhiều lần trên cùng dữ liệu

```bash
curl -sS --get 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=rate(http_requests_total{job="api"}[5m])' \
  --data-urlencode 'start=2026-12-06T08:00:00Z' \
  --data-urlencode 'end=2026-12-06T09:00:00Z' \
  --data-urlencode 'step=60s'
```

API sẽ đánh giá biểu thức theo các mốc thời gian cách nhau 60 giây; mỗi bước tính `rate` trên cửa sổ 5 phút phù hợp. Nó **không** chuyển toàn bộ chunks thành “giá trị mỗi phút” khi lưu trữ. `step` thuộc tầng **đánh giá/response**, không phải tần suất samples gốc trong TSDB.

## 11. Label matchers và hiệu ứng index/cost

PromQL hỗ trợ:

```promql
http_requests_total{job="api",code="500"}
```

```promql
http_requests_total{job="api",code=~"5.."}
```

```promql
http_requests_total{job="api",code!="200"}
```

```promql
http_requests_total{job="api",route!~"/health|/metrics"}
```

Sự khác nhau:

- **Equality matcher** như `job="api"` thường liên quan tới postings của một cặp nhãn xác định.
- **Regex matcher** như `code=~"5.."` phải xét tập label values phù hợp; với nhãn cardinality thấp `code` chi phí thường dễ kiểm soát.
- **Negative matcher** như `code!="200"` mô tả tập bổ sung, có thể phải xét nhiều series hơn; không nên giả định nó nhanh/ít tốn hơn equality.
- **Regex rất rộng** trên `route`/`user_id` có thể tạo tập candidates lớn hoặc phải kiểm tra nhiều label values.

### 11.1. Nhãn vắng mặt và chuỗi rỗng

Một chi tiết PromQL dễ gây hiểu sai: matcher có thể khớp giá trị rỗng cũng có thể khớp **series thiếu nhãn ấy**, theo semantics của các matchers cho nhãn trống.

```promql
# Có thể chọn các series có environment="" hoặc không có label environment.
http_requests_total{environment=""}
```

Vì vậy không thể mặc định mọi kết quả `environment=""` là exporter đã ghi nguyên một cặp nhãn `environment=""`. Kiểm tra labelsets thực bằng API. TSDB dùng labels hiện hữu sau chuẩn hóa; **nhãn thiếu** và giá trị rỗng có những quy tắc match riêng ở tầng query.

### 11.2. Chỉ số không phải là bảng kết quả đã được aggregate

`sum by(job)(http_requests_total)` vẫn phải đọc dữ liệu cần thiết của các series phù hợp; index không giữ sẵn cột “total by job”.

```promql
sum by (job) (
  rate(http_requests_total{environment="production"}[5m])
)
```

Trong biểu thức này:

1. Label selector xác định các series.
2. `rate` xử lý từng Counter series.
3. `sum by(job)` gộp các series kết quả theo job.

**Không dùng `rate(sum(counter))` để tối ưu index**: cộng Counter trước thường làm sai reset semantics. Chi phí TSDB và tính đúng của PromQL là hai vấn đề riêng; không đánh đổi tính đúng để rút ngắn biểu thức.

## 12. Nhiều kiểu sample nhưng vẫn cùng mô hình series/nhãn

TSDB Prometheus hiện đại hỗ trợ không chỉ sample float mà còn **native histogram samples** và những loại dữ liệu liên quan. Tất cả vẫn có **series identity qua labels**, nhưng **payload một sample** có thể khác.

| Sample type | Payload khái niệm | Điều cần nhớ |
|---|---|---|
| Float sample | Timestamp và một giá trị số | Counter/Gauge thường biểu diễn kiểu này |
| Native histogram sample | Timestamp + histogram với count, sum, buckets/schema | Một sample phức hợp mô tả phân phối |
| Staleness marker | Mẫu đánh dấu series đã stale, biểu diễn bằng marker đặc biệt | Không phải numeric 0 hoặc request count |

### 12.1. Classic histogram khác native histogram khi lưu

Classic Histogram ở định dạng exposition truyền thống:

```text
http_request_duration_seconds_bucket{le="0.1",job="api"} 100
http_request_duration_seconds_bucket{le="0.3",job="api"} 170
http_request_duration_seconds_bucket{le="+Inf",job="api"} 200
http_request_duration_seconds_sum{job="api"} 21.2
http_request_duration_seconds_count{job="api"} 200
```

TSDB nhìn thấy **nhiều float time series**, mỗi `le` là một nhãn phân biệt series, cùng `_sum`/`_count`.

Native Histogram ở backend tương thích có thể lưu **một histogram sample phức hợp** cho một labelset, không cần một float series cho từng bucket boundary. Điều này có thể giảm số series so với classic buckets, nhưng một native histogram sample **có kích thước/chi phí khác float**, nên không lấy số series giảm rồi kết luận CPU/disk giảm cùng một tỷ lệ.

### 12.2. Float và histogram trong cùng một dải thời gian

Trong migration từ metric float sang native histogram, một series có thể chứa các loại mẫu khác nhau theo thời gian. Một số hàm PromQL khi gặp **mixed float/histogram samples trong cùng range vector** có thể loại phần tử và trả `warnings`/`infos` qua HTTP API.

**TSDB hỗ trợ lưu không đồng nghĩa mọi phép toán PromQL đều trộn hai kiểu mẫu một cách hợp lệ**. Khi nâng cấp instrumentation, kiểm tra samples type, recording rules và dashboard.

## 13. Timestamp, tính thứ tự và xử lý duplicate/out-of-order

TSDB được tối ưu cho các samples của một series đến **theo thứ tự thời gian tăng**, thường tương ứng scrape mới.

```text
S1:
  (t0=10:00:00, v0=100)
  (t1=10:00:15, v1=105)
  (t2=10:00:30, v2=110)
```

Nếu một sender đưa sample cũ hơn `t2`, việc nhận/loại phụ thuộc cấu hình out-of-order ingestion và quy tắc của phiên bản. Đừng xem out-of-order samples là hành vi bình thường không có chi phí.

### 13.1. Ba lỗi cần phân biệt

| Tình huống | Ví dụ | Vấn đề |
|---|---|---|
| Timestamp tăng đúng | `t=0s,15s,30s` | Đường ghi thông thường |
| Cùng timestamp, khác value | `(30s,110)` rồi `(30s,120)` | Duplicate sample cho cùng series/timestamp, không thể coi là hai quan sát độc lập |
| Timestamp lùi | `(30s,110)` rồi `(15s,100)` | Out-of-order, có thể bị từ chối nếu không được cấu hình hỗ trợ |

Prometheus có cơ chế chấp nhận out-of-order trong một **window cấu hình** ở những phiên bản tương ứng, nhưng có giới hạn và overhead lưu trữ/truy vấn. Một request gửi mẫu quá cũ hoặc trùng timestamp sai giá trị vẫn có thể bị reject. **Đừng đổi flag out-of-order để che bug exporter/đồng hồ** mà chưa xác định nguồn timestamp.

### 13.2. Không mặc định scrape timestamp = exporter timestamp

Prometheus có thể dùng thời điểm scrape nếu exporter **không cung cấp timestamp tường minh**; nếu exporter đính kèm timestamp, cách chấp nhận phụ thuộc giao thức và `honor_timestamps`. Vì vậy:

- Clock skew ở exporter có thể làm samples “đến trễ”, “đến tương lai” hoặc lùi timestamp.
- Hai exporters vô tình tạo **cùng labelset** có thể gây duplicate/out-of-order conflict.
- Việc bỏ nhãn phân biệt qua relabeling có thể biến hai nguồn độc lập thành một series và gây lỗi append.

Kiểm tra nhãn sau relabeling, thời gian scrape, đồng bộ clock và loại metric trước khi thay TSDB flags.

## 14. Staleness: series có thể không còn hiển thị dù vẫn có dữ liệu trên đĩa

Khi một target hoặc một metric ngừng được scrape, Prometheus có cơ chế **staleness markers** để biểu thị series không còn dữ liệu hiện hành. Instant selector không cứ lấy mẫu cũ vô hạn; query mặc định có **lookback** thường 5 phút, và stale marker có thể làm series biến mất sớm hơn.

```text
T=10:00:00   up{instance="a"} = 1
T=10:00:15   up{instance="a"} = 1
T=10:00:30   stale marker (minh họa)
T=10:00:45   instant query: không trả series này
```

**Stale không phải sample giá trị 0.** `up=0` là một giá trị có ý nghĩa “scrape thất bại” cho target còn nằm trong tập targets. Khi target bị remove khỏi discovery, series `up` có thể ngừng tồn tại trong kết quả instant. Để phát hiện thiếu target, cần theo dõi expected inventory/discovery thay vì chỉ viết `up == 0`.

### 14.1. Range query vẫn có thể xem lịch sử

Một series stale ở hiện tại vẫn có thể có samples trong các blocks cũ. Ví dụ:

```promql
up{job="api"} @ 1796541600
```

`@` cố định evaluation timestamp (giây Unix trong ví dụ minh họa). Query theo thời gian quá khứ có thể trả series khi nó còn hoạt động; điều này **không chứng minh target còn online hiện tại**. Kiểm tra timestamp cụ thể và dữ liệu thực tế.

### 14.2. Series metadata API khác với samples API

`GET /api/v1/series` trả danh sách labelsets phù hợp với khoảng thời gian được hỏi, nhưng theo tài liệu có thể trả cả metadata series **không có sample trong khoảng** hoặc dữ liệu đã bị đánh dấu xóa. Do vậy số series từ API metadata không nhất thiết bằng `count(metric)` tại một timestamp.

## 15. Compaction: hợp nhất blocks, không phải tổng hợp PromQL

Compaction là quá trình TSDB **gộp các blocks nhỏ thành các blocks lớn hơn** theo phạm vi thời gian, tối ưu hóa storage/index/chunks và có thể áp dụng những tombstones tương ứng.

```mermaid
flowchart LR
    B1["Block 00:00–02:00"] --> C["TSDB compaction"]
    B2["Block 02:00–04:00"] --> C
    B3["Block 04:00–06:00"] --> C
    C --> OUT["Block lớn hơn, index/chunks mới"]
```

Các mốc trên chỉ là ví dụ, không cam kết compactor luôn gộp **đúng ba block**. Cấp compaction và thời lượng thực tế thay đổi theo config/version/lịch sử dữ liệu.

### 15.1. Compaction có và không có

| Khẳng định | Đúng? |
|---|---|
| Có thể tạo block mới từ các blocks cũ | Có |
| Có thể giảm overhead số blocks, tối ưu chunks/index | Có, tùy dữ liệu |
| Có thể áp dụng tombstones và loại dữ liệu bị đánh dấu xóa | Có, tùy thời điểm/mức compaction |
| Tự tính `rate` hoặc `sum by(job)` rồi thay sample gốc | **Không** |
| Mặc định downsample mọi series thành điểm 5 phút | **Không** |
| Cứ compaction thành công là không cần backup | **Không** |

Một số hệ như Thanos/Mimir có các chiến lược object storage và downsampling riêng; **đừng mang đặc tính của chúng áp vào local TSDB của Prometheus**.

### 15.2. Vì sao compaction liên quan tới hiệu năng truy vấn?

Query lịch sử phải xét index/chunks của những blocks chồng lấp time range. Quá nhiều blocks nhỏ, overlap không mong muốn hoặc compaction chậm có thể tăng overhead. Compaction cũng sử dụng CPU/I/O và có thể ảnh hưởng ingest/query nếu disk yếu.

Tuy nhiên **nhiều block chưa chắc là root cause** của mọi query chậm: cardinality cao, matcher regex quá rộng và range quá dài vẫn có thể là nguyên nhân chính. Cần đo bằng TSDB metrics và query stats.

## 16. Tombstones và xóa logic

Khi quản trị viên dùng API xóa series trong một khoảng thời gian, TSDB có thể tạo **tombstones** để đánh dấu những samples bị xóa logic mà chưa rewrite ngay toàn bộ chunks.

```text
Block chứa samples S1 trong [t0..t100]
Yêu cầu delete S1 trong [t20..t40]

Tombstone: S1 [t20..t40] đã bị xóa logic
Query thông thường: không trả các samples đã đánh dấu
Chunks cũ: có thể còn bytes trên đĩa đến khi cleanup/compaction
```

**Đừng nhầm xóa logic với thu hồi dung lượng tức thời**. Quá trình giải phóng bytes có thể đòi compaction hoặc endpoint cleanup được quản lý đúng.

### 16.1. Tính nguy hiểm của Admin API

Các API như `/api/v1/admin/tsdb/delete_series` và `clean_tombstones` là **tác vụ quản trị có khả năng mất dữ liệu** và cần bật `--web.enable-admin-api` theo phiên bản. Trong bài học này, chỉ giải thích semantics, **không yêu cầu gọi API xóa trên production**.

Nếu có nhu cầu tuân thủ/xóa dữ liệu nhạy cảm, dùng quy trình có backup, review phạm vi matchers/time range và xác nhận replica/remote storage; xóa local TSDB **không tự xóa** copies ở remote write backend hoặc backups.

## 17. Retention: giới hạn block theo thời gian và kích thước

Prometheus có chính sách **retention theo thời gian** và **dung lượng**. Tài liệu các phiên bản hiện hành cho phép cấu hình retention trong `storage.tsdb.retention` của file config; các command-line flags `--storage.tsdb.retention.time`/`.size` có thể vẫn tồn tại nhưng đã được ghi là **deprecated** ở những phiên bản mới.

Thông số điển hình của local TSDB:

- **Time retention**: thường mặc định **15 ngày** nếu không đặt time/size retention khác, theo tài liệu hiện hành.
- **Size retention**: nếu cấu hình, xóa các blocks cũ khi vượt giới hạn dung lượng của chính sách.
- **Không phải “TTL trên từng sample ngay đúng giây hết hạn”**: retention thực thi chủ yếu **theo blocks** và lịch dọn dẹp/compaction.
- WAL và `chunks_head` có thể chiếm dung lượng đáng kể; không được lập kế hoạch disk chỉ dựa trên kích thước các persistent blocks đã compact.

### 17.1. Ví dụ về policy theo file config

```yaml
# Minh họa cấu hình storage tại Prometheus Server hỗ trợ schema hiện hành.
# Xác nhận bằng prometheus --version và promtool check config trước khi dùng.
storage:
  tsdb:
    retention:
      time: 15d
      size: 20GB
```

Nếu cả time và size được cấu hình, retention có thể xóa data theo **điều kiện giới hạn chạm trước**, nhưng xóa theo block nên không bảo đảm sử dụng disk luôn thấp hơn ngưỡng tuyệt đối từng giây. Thay đổi chính sách có thể có thời điểm áp dụng/cleanup khác nhau theo version.

**Không nhầm retention với downsampling.** Retention quyết định khi nào dữ liệu cũ không còn được giữ; TSDB local không tự “lấy trung bình 1h” thay mọi samples cũ. Hệ thống lưu metrics lâu năm thường cần thiết kế external storage, retention và cost riêng.

## 18. Sizing: samples/giây, series, bytes/sample là ba biến khác nhau

Một ước lượng nền tảng:

```text
samples_per_day ≈ active_series × (86,400 / scrape_interval_seconds)
```

Giả sử **12.000 series có sample mỗi 15 giây**:

```text
Số điểm/series/ngày = 86,400 / 15 = 5,760
Số samples/ngày = 12,000 × 5,760 = 69,120,000
```

Chỉ phần **compressed sample payload** có thể ước lượng thô theo mức nén 1–2 bytes/float sample trong những hoàn cảnh phù hợp:

```text
~69–138 MB/ngày chỉ cho payload mẫu theo giả định đơn giản.
```

**Không phải dung lượng tổng cần cấp.** Dự toán thật còn có:

- Metadata/index và các strings/series references.
- WAL/checkpoints, `chunks_head`, head memory và trạng thái đang ingest.
- Compaction workspace và peaks khi có blocks cũ/mới cùng tồn tại.
- Series churn tạo metadata/index overhead.
- Native histograms với payload lớn hơn float samples.
- Disk filesystem overhead, lưu backups/snapshots và retention policy.

Tài liệu Prometheus có công thức sizing dựa trên `retention_time_seconds × ingested_samples_per_second × bytes_per_sample`, nhưng cần hệ số dự phòng cho index/WAL/head/compaction và đo giá trị thực. Đừng dùng 1–2 bytes/sample như hằng số cho mọi workload.

### 18.1. Cardinality cao là bài toán **số labelsets**, không chỉ mẫu/giây

Giả sử instrumentation tạo các labels:

```text
route   : 20 giá trị
method  : 4 giá trị
code    : 5 nhóm
instance: 30 replica

Số tổ hợp tối đa giả định:
20 × 4 × 5 × 30 = 12,000 series cho một metric family
```

Nếu thêm `user_id` có **10.000 giá trị phân biệt**, số **tổ hợp lý thuyết tối đa** có thể tăng thêm hệ số 10.000. Thực tế không phải mọi tổ hợp đều xuất hiện; điều quan trọng là **mỗi nhãn thay đổi tạo labelset mới**, và các labelsets đã xuất hiện có thể cần metadata/index, Head memory và block storage.

**Không nên đưa** request ID, session token, email hoặc raw URL có ID động vào metric labels. Chúng vừa gây cardinality cao vừa có thể làm lộ dữ liệu nhạy cảm qua HTTP API/TSDB.

## 19. Series churn: một sự cố khác với “số series hiện tại”

Hai hệ thống có cùng **số series Head tại thời điểm T**, nhưng rất khác về tốc độ tạo/mất series:

```text
Hệ A: 100,000 series, labels ổn định cả ngày.
Hệ B: 100,000 series hiện diện, nhưng mỗi phút tạo hàng chục nghìn
      labelsets mới vì dùng request_id hoặc pod/job labels churn.
```

Hệ B có thể gây:

- Tăng số series metadata/chunks mới và postings cần quản lý.
- WAL/index/chunk overhead lớn hơn so với một tập series ổn định.
- Query lịch sử tìm thấy rất nhiều labelsets ngắn ngủi.
- Tốn CPU/RAM xử lý append/churn/compaction, dù số series “đang hoạt động” lúc hiện tại không tăng đột ngột.

Đo số series được tạo/mất theo thời gian (khi metrics có mặt):

```promql
rate(prometheus_tsdb_head_series_created_total[5m])
```

```promql
rate(prometheus_tsdb_head_series_removed_total[5m])
```

**Đơn vị:** series/s theo cửa sổ. Đây là các Counter của Head, không nhất thiết bằng số metric labels từng được tạo toàn bộ đời Prometheus; sau restart các counters reset, nên dùng `rate`/`increase`.

**Giảm churn hiệu quả:** loại labels biến động không cần thiết tại instrumentation; tránh cố chữa bằng retention 1 giờ vì index/Head/WAL vẫn phải xử lý chuỗi vừa tạo.

## 20. Các metrics TSDB nên xem đầu tiên

Prometheus tự công bố metrics TSDB tại endpoint `/metrics` của chính Prometheus Server. Những tên thường gặp:

| Metric | Câu hỏi |
|---|---|
| `prometheus_tsdb_head_series` | Head hiện track bao nhiêu series? |
| `prometheus_tsdb_head_samples_appended_total` | Tốc độ append samples vào Head ra sao? |
| `prometheus_tsdb_head_series_created_total` | Có bao nhiêu series mới được tạo? |
| `prometheus_tsdb_head_series_removed_total` | Có bao nhiêu series rời cấu trúc Head? |
| `prometheus_tsdb_head_chunks` | Số chunks trong Head, nếu metric/version có |
| `prometheus_tsdb_compactions_total` | Có bao nhiêu compactions đã chạy? |
| `prometheus_tsdb_compactions_failed_total` | Có lỗi compaction không, nếu tên/metric tồn tại? |
| `prometheus_tsdb_storage_blocks_bytes` | Kích thước persistent blocks được phản ánh bằng metric, tùy phiên bản |

**Không coi bảng là cam kết tất cả tên đều có ở mọi version.** Kiểm tra `/metrics`, `# HELP`, `# TYPE` và labels của version đang chạy; nhất là các metrics compaction/WAL có thể đổi tên hoặc cấu trúc qua các release.

### 20.1. Mẫu PromQL cho bảng TSDB

```promql
# Số series được Head track ở thời điểm đánh giá.
prometheus_tsdb_head_series
```

```promql
# Tốc độ append samples/s.
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

```promql
# Series mới/s trong năm phút gần đây.
rate(prometheus_tsdb_head_series_created_total[5m])
```

```promql
# Series rời Head/s trong năm phút gần đây.
rate(prometheus_tsdb_head_series_removed_total[5m])
```

```promql
# Tốc độ lỗi compaction, nếu metric tồn tại ở bản Prometheus đang chạy.
rate(prometheus_tsdb_compactions_failed_total[1h])
```

Đừng tổng `prometheus_tsdb_head_series` của nhiều Prometheus replicas rồi gọi là cardinality unique của **toàn hệ**: mỗi replica có thể scrape cùng metric labels hoặc chia scope; cần xác định topology và mức trùng.

### 20.2. Những tín hiệu quan trọng ngoài TSDB

```promql
# Tình trạng scrape target của chính Prometheus Server.
up{job="prometheus"}
```

```promql
# Tổng số samples được scrape sau metric relabeling per target, nếu tồn tại.
scrape_samples_post_metric_relabeling
```

```promql
# Mức sử dụng RAM của Prometheus process, nếu metric được xuất.
process_resident_memory_bytes{job="prometheus"}
```

Các metrics này giải thích một phần workload; ví dụ `scrape_samples_post_metric_relabeling` là **samples trong lần scrape**, không phải số **unique series toàn TSDB**. Một target có nhiều samples sau relabeling và nhiều targets scrape thường dẫn đến ingestion rate cao, nhưng duplicate/rejected/out-of-order samples có thể làm số thực append khác phép nhân ước lượng.

## 21. HTTP API để quan sát labels và series mà không mở file index

Nếu Prometheus đang chạy, cách đầu tiên để khám phá series/index là **HTTP API read-only**.

### 21.1. Liệt kê series phù hợp selector

```bash
curl -sS --get 'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]=http_requests_total{job="api"}' \
  --data-urlencode 'start=2026-12-06T08:00:00Z' \
  --data-urlencode 'end=2026-12-06T09:00:00Z'
```

Response `data` là danh sách labelsets:

```json
{
  "status": "success",
  "data": [
    {
      "__name__": "http_requests_total",
      "job": "api",
      "instance": "a",
      "code": "200"
    },
    {
      "__name__": "http_requests_total",
      "job": "api",
      "instance": "a",
      "code": "500"
    },
    {
      "__name__": "http_requests_total",
      "job": "api",
      "instance": "b",
      "code": "200"
    }
  ]
}
```

**Đây là JSON minh họa.** API metadata có thể trả series đã stale hoặc đã bị đánh dấu xóa, thậm chí series **không có sample** trong time range được yêu cầu theo đặc tính triển khai; không dùng `/series` thay thế hoàn toàn query samples.

### 21.2. Khám phá label names

```bash
curl -sS --get 'http://127.0.0.1:9090/api/v1/labels' \
  --data-urlencode 'match[]=http_requests_total{job="api"}'
```

Ví dụ các tên: `__name__`, `job`, `instance`, `code`, `route`. Đây là API nhìn vào **metadata labels**, không phải trả các samples của từng chuỗi.

### 21.3. Khám phá label values

```bash
curl -sS --get \
  'http://127.0.0.1:9090/api/v1/label/code/values' \
  --data-urlencode 'match[]=http_requests_total{job="api"}'
```

Ví dụ: `["200","201","500","503"]`. Với nhãn có cardinality rất lớn, endpoint trả nhiều giá trị và có thể tốn CPU/RAM/network; áp dụng scope và những giới hạn API phù hợp. Đừng cố liệt kê toàn bộ `user_id` của production chỉ để “kiểm tra index”.

### 21.4. So metadata với instant sample

```bash
curl -sS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=http_requests_total{job="api"}'
```

Instant query trả series có sample phù hợp tại thời điểm đánh giá và semantics lookback/staleness. Một labelset xuất hiện trong `/api/v1/series` nhưng không có trong instant query có thể là series lịch sử/stale, không mặc định là lỗi lưu index.

## 22. Xem thống kê TSDB qua API

Endpoint `/api/v1/status/tsdb` cung cấp thông tin trạng thái/cardinality liên quan TSDB, tùy phiên bản có những nhóm như:

- `headStats`: thống kê Head hiện hành.
- `seriesCountByMetricName`: metric names có nhiều series.
- `labelValueCountByLabelName`: labels có nhiều giá trị phân biệt.
- `memoryInBytesByLabelName`: chi phí liên quan labels/index theo cách thống kê của API.
- `seriesCountByLabelValuePair`: những cặp label name/value có nhiều series.

```bash
curl -sS --get 'http://127.0.0.1:9090/api/v1/status/tsdb' \
  --data-urlencode 'limit=10'
```

**Lưu ý:** đây là **status endpoint**, không phải truy vấn samples hoặc một API “xuất index nguyên bản”. Những trường/limits có thể khác nhau theo phiên bản; phải kiểm tra response thật trước khi xử lý tự động.

### 22.1. Cách dùng kết quả

| Phát hiện | Giả thuyết điều tra | Bước xác minh |
|---|---|---|
| `http_requests_total` có rất nhiều series | Nhiều route/status/method/instances | Xem labels thực, thiết kế metric family |
| `user_id` có hàng trăm nghìn giá trị | High-cardinality label sai mục đích | Gỡ tại instrumentation và cân nhắc quyền riêng tư |
| `pod`/`instance` biến đổi nhanh | Ephemeral workload churn | So series created/removed rate, metadata labels |
| `route="/users/123"`, `"/users/124"`... | Raw path không chuẩn hóa | Dùng route template `/users/{id}` |
| Head series cao sau deploy | Có thể thêm nhãn/metric mới | So diff release + ingest/churn + retention |

**Nhìn vào thống kê để định vị nguồn**, không sửa labels theo phỏng đoán. Cần đánh giá tính đúng của dashboards/alerts nếu bỏ label hoặc làm aggregation mới.

## 23. `promtool tsdb`: quan sát block/index ở bản sao an toàn

Prometheus phân phối `promtool` có các subcommands TSDB:

```bash
promtool --version
promtool tsdb --help
promtool tsdb analyze --help
promtool tsdb list --help
promtool tsdb dump --help
```

**Không sử dụng `promtool tsdb` như công cụ sửa chữa tự động trên thư mục dữ liệu production.** Nếu muốn phân tích toàn bộ block/chunks chi tiết, hãy dùng **snapshot/copy nhất quán** trong môi trường cho phép, và giữ tách khỏi thư mục TSDB đang được Prometheus ghi.

### 23.1. Liệt kê các blocks

```bash
# Đường dẫn mẫu: bản sao TSDB chỉ đọc trong lab.
promtool tsdb list /lab/prometheus-tsdb-copy
```

Kết quả có thể cho biết block ID, phạm vi thời gian và thống kê size/samples. Đọc các timestamps theo đơn vị được tool hiển thị, không tự chuyển Unix milliseconds thành seconds thiếu kiểm tra.

### 23.2. Phân tích cardinality và churn của block

```bash
promtool tsdb analyze --limit=20 /lab/prometheus-tsdb-copy
```

Theo tài liệu CLI, `promtool tsdb analyze` phân tích label-pair cardinality, churn và hiệu quả compaction; có thể chọn block ID cụ thể. Một block nhiều series nhưng ít samples mỗi series có thể gợi ý **churn cao**, trong khi block ít series nhưng samples dày phản ánh **ingestion rate** khác.

### 23.3. Dump một tập series để học cấu trúc mẫu

```bash
promtool tsdb dump \
  --match '{__name__="http_requests_total",job="api"}' \
  /lab/prometheus-tsdb-copy
```

**Cảnh báo:** `dump` có thể in rất nhiều samples và labels, gồm dữ liệu có thể nhạy cảm. Chỉ dùng với snapshot lab nhỏ hoặc selector hẹp; không copy toàn bộ production TSDB ra stdout/log CI. Cú pháp và flags khác nhau theo phiên bản; xem `promtool tsdb dump --help`.

### 23.4. Vì sao không grep trực tiếp file `index`?

`index` là **định dạng nhị phân**, gồm symbol table, postings, series data, tables/offsets và checksums. `grep`, `cat` hoặc tự sửa bytes không cho diễn giải đáng tin và có thể rò rỉ dữ liệu; dùng APIs và promtool cho nhu cầu vận hành. Muốn nghiên cứu ở cấp byte, cần hiểu **format spec đúng phiên bản** và dùng một bản sao an toàn.

## 24. Local durability: backup, snapshot và replica

**TSDB local không phải hệ phân tán tự replication**. Mỗi Prometheus Server ghi bộ dữ liệu của chính nó trên local disk; một ổ bị mất có thể làm mất dữ liệu local dù các targets vẫn đang chạy.

### 24.1. Snapshot là công cụ sao lưu được khuyến nghị

Prometheus có **TSDB snapshot API** trong nhóm admin APIs khi được bật, cho phép tạo snapshot nhất quán để backup. Việc bật admin API là một quyết định bảo mật vì cũng có các endpoints gây thay đổi dữ liệu.

**Quy trình production phải có:**

1. Policy truy cập giới hạn tới Admin API; không mở Internet.
2. Snapshot/copy theo tài liệu version tương ứng.
3. Copy snapshot tới storage độc lập có kiểm soát quyền và encryption.
4. Kiểm tra restore trong môi trường cách ly.
5. Tài liệu hóa RPO/RTO và giới hạn dữ liệu Head/WAL tại thời điểm backup.

**Không copy nóng toàn bộ `data/` bằng công cụ tệp bất kỳ rồi mặc định nhất quán**: compaction có thể thay đổi blocks trong lúc copy, WAL/Head đang ghi liên tục. Nếu dùng backup filesystem-level, phải có cơ chế snapshot consistent của tầng storage hoặc quy trình đóng băng phù hợp.

### 24.2. Retention không phải backup

Một chính sách giữ 30 ngày chỉ nói dữ liệu **không bị retention xóa sớm hơn quy tắc tương ứng**; nó không bảo vệ trước hỏng đĩa, xóa nhầm, ransomware hoặc lỗi volume. Ngược lại, snapshot/backup không bảo đảm hệ query được mở rộng ngang/hợp nhất series across nodes.

### 24.3. HA Prometheus vẫn cần hiểu dữ liệu

Hai Prometheus replicas có thể scrape cùng targets để tăng khả dụng. Tuy nhiên mỗi replica có **local TSDB riêng**, không có shared disk replication mặc định. Query từ một replica có thể khác replica kia khi scrape jitter, downtime hoặc external labels khác nhau. Nếu cần long-term HA query/remote store, phải dùng thiết kế phân tán phù hợp và hiểu dedup semantics.

**Không cho hai tiến trình Prometheus cùng ghi một `--storage.tsdb.path`**. Đây không phải cách tạo cluster; có nguy cơ xung đột file và dữ liệu.

## 25. Server mode, Agent mode và remote write không giống local TSDB

Trong module Prometheus có thể gặp:

| Chế độ/đường dữ liệu | Local storage và query |
|---|---|
| **Prometheus Server mode** | Local TSDB gồm Head/WAL/blocks, hỗ trợ local PromQL |
| **Prometheus Agent mode** | Dùng WAL/flow tối ưu để scrape và remote write; **không vận hành local queryable TSDB theo mô hình Server** |
| **Remote write** | Gửi samples tới backend ngoài; tùy cấu hình, local TSDB của Server vẫn tiếp tục nhận dữ liệu |
| **Thanos/Mimir/Cortex** | Kiến trúc lưu/query phân tán riêng, không đồng nhất với local TSDB của một Server |

Vì vậy, mở đường dẫn Agent mode rồi mong thấy đủ block/index như Server mode là sai mô hình. Tương tự, remote write backend có thể lưu dữ liệu theo format hoàn toàn khác; bài này chỉ mô tả **Prometheus local TSDB**.

## 26. Các ngộ nhận cần sửa

| Ngộ nhận | Hiểu đúng |
|---|---|
| “Mỗi sample lưu cả bộ nhãn thành JSON.” | Labels định danh series, còn chunks giữ samples được encode/nén |
| “Mỗi metric có một file trên đĩa.” | Blocks chứa dữ liệu của nhiều series theo thời gian, không tạo file một-metric |
| “`index` chứa samples.” | Index chứa strings/series/postings/chunk references; chunks giữ dữ liệu mẫu |
| “`wal/` là toàn bộ lịch sử 30 ngày.” | WAL phục hồi Head gần đây; persistent blocks giữ lịch sử |
| “Head chỉ nằm trong RAM.” | Head có cả in-memory state và memory-mapped chunks trên đĩa |
| “Cùng tên metric luôn là một series.” | Mỗi labelset khác tạo một series mới |
| “Dùng cùng labels nhưng đổi thứ tự là hai series.” | Thứ tự nhãn không đổi định danh |
| “Postings list chứa các timestamp.” | Postings dẫn tới **series references**, không phải danh sách timestamps |
| “Index có `job` nên `sum by(job)` không cần đọc samples.” | Aggregation vẫn do PromQL engine xử lý trên mẫu |
| “`prometheus_tsdb_head_series` bằng số targets đang up.” | Head series và `up`/target inventory là đại lượng khác |
| “Compaction tự downsample dữ liệu 15s thành 1m.” | Local TSDB compaction không phải query/downsampling mặc định |
| “Retention 15d xóa từng sample đúng mốc 15d.” | Retention thường thực thi theo block |
| “TSDB đã có WAL nên ổ đĩa mất vẫn phục hồi chắc chắn.” | WAL thường nằm trên cùng local volume, không thay thế backup/replication |
| “Xóa tombstones sẽ làm sample quay trở lại.” | Tombstones đánh dấu dữ liệu bị xóa logic; không phải công tắc hoàn tác |
| “Thêm label `user_id` không ảnh hưởng nhiều nếu vẫn chỉ một metric.” | Tăng số labelsets/series và churn; metric family name không giới hạn cardinality |
| “Native histogram là nhiều series `_bucket` như classic.” | Native histogram có histogram samples phức hợp; classic dùng float bucket series |

## 27. Bài thực hành A — tính series identity từ exposition

Một exporter công bố:

```text
http_requests_total{method="GET",code="200"} 100
http_requests_total{method="GET",code="500"} 2
http_requests_total{method="POST",code="201"} 40
http_requests_total{method="GET",code="200"} 105
```

**Giả định:** bốn dòng được quan sát ở **hai thời điểm scrape khác nhau** theo thứ tự hợp lý; dòng thứ tư là lần scrape sau của series đầu tiên, không phải hai mẫu trùng timestamp trong cùng scrape. Prometheus thêm `job="api"`, `instance="a"` nhất quán.

**Câu hỏi:**

1. Có bao nhiêu series phân biệt? **3 series**: GET/200, GET/500 và POST/201.
2. Có bao nhiêu sample observations được nêu? **4 samples**, vì GET/200 có hai mẫu ở hai thời điểm.
3. Nếu instance đổi từ `a` thành `b`, có bao nhiêu series mới? Mỗi bộ nhãn với `instance="b"` được tạo sẽ là **series mới** so với `instance="a"`.
4. Có thể lấy Counter value 105 từ một series rồi coi đó là số series không? **Không**: value 105 thuộc dữ liệu mẫu, không phải cardinality.
5. Nếu đảo thứ tự `method` và `code` trong một dòng exposition, có tạo series mới không? **Không**.

### Đáp án theo bảng

| Series | Định danh rút gọn | Samples từ ví dụ |
|---|---|---|
| S1 | `api,a,GET,200` | 100 rồi 105 |
| S2 | `api,a,GET,500` | 2 |
| S3 | `api,a,POST,201` | 40 |

Kết quả tập trung vào **định danh theo nhãn**, không phải thứ tự dòng hay số lượng lần xuất hiện tên metric.

## 28. Bài thực hành B — mô phỏng postings và chọn chunks

Có bốn series:

```text
S1 {__name__="http_requests_total",job="api",route="/orders",code="200"}
S2 {__name__="http_requests_total",job="api",route="/orders",code="500"}
S3 {__name__="http_requests_total",job="api",route="/payments",code="200"}
S4 {__name__="http_requests_total",job="worker",route="/orders",code="500"}
```

### Phần 1: lập postings

**Yêu cầu:** viết postings logic cho:

- `(__name__="http_requests_total")`
- `(job="api")`
- `(route="/orders")`
- `(code="500")`

**Đáp án:**

```text
metric name -> {S1,S2,S3,S4}
job=api     -> {S1,S2,S3}
route=orders-> {S1,S2,S4}
code=500    -> {S2,S4}
```

### Phần 2: giao postings

Query:

```promql
http_requests_total{
  job="api",
  route="/orders",
  code="500"
}
```

Giao `{S1,S2,S3} ∩ {S1,S2,S4} ∩ {S2,S4} = {S2}`. **Chỉ S2 phù hợp**. Sau đó TSDB đọc những chunks có time bounds giao với khoảng query cần, không cần đọc giá trị của S1/S3/S4 để biết chúng không khớp labels.

### Phần 3: chọn chunks theo thời gian

Giả sử metadata của S2:

```text
C1: [08:00, 08:20]
C2: [08:20, 08:40]
C3: [08:40, 09:00]
```

Query cần samples `[08:45, 08:55]`. Chunks nào cần đọc? **C3** có khoảng thời gian giao với cửa sổ này; C1/C2 không liên quan. Các mốc là sơ đồ logic về time bounds, không phải format chunk metadata byte-for-byte.

## 29. Bài thực hành C — quan sát một Prometheus lab qua API

**Điều kiện:** có quyền query một Prometheus Server lab/read-only. Thay địa chỉ/metric/labels nếu `http_requests_total` không tồn tại. Không cần truy cập thư mục data của server để hoàn thành phần này.

### Phần 1: khám phá metadata

```bash
curl -sS --get 'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]=up{job="prometheus"}'

curl -sS 'http://127.0.0.1:9090/api/v1/labels'

curl -sS 'http://127.0.0.1:9090/api/v1/label/job/values'
```

Ghi lại:

1. Những labelsets nào xuất hiện?
2. Có bao nhiêu nhãn khác nhau cho metric `up`?
3. Có series nào chỉ còn metadata lịch sử không?
4. Selector nào giúp giới hạn scope để không liệt kê mọi labels có cardinality cao?

### Phần 2: so series metadata với samples

```promql
up{job="prometheus"}
```

```promql
count(up{job="prometheus"})
```

So kết quả tại một thời điểm với `/api/v1/series` ở một time range. Nếu khác nhau, trình bày các lý do có thể có: timestamp không đồng bộ, stale, lookback, series mới/chưa có samples tại T và semantics metadata API.

### Phần 3: xem metrics Head

```promql
prometheus_tsdb_head_series
```

```promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
```

```promql
rate(prometheus_tsdb_head_series_created_total[5m])
```

Ghi rõ:

- Đơn vị của từng query: **series**, **samples/s**, **series/s**.
- Vì sao chúng không thay thế lẫn nhau.
- Điều gì xảy ra nếu Pod churn làm nhiều instance labels mới xuất hiện.

Nếu metrics không có, xác định phiên bản/metric name thực có trong `/metrics`; **không tự gán kết quả 0** cho metric chưa được xuất.

## 30. Bài thực hành D — block, retention và thiết kế cardinality

### Phần 1: đọc block metadata trên snapshot

Với một bản sao TSDB **được phép và nhất quán**:

```bash
promtool tsdb list /lab/prometheus-tsdb-copy
promtool tsdb analyze --limit=10 /lab/prometheus-tsdb-copy
```

**Yêu cầu:**

1. Ghi block IDs, min/max times, số samples/series/chunks nếu tool công bố.
2. Chọn một block và giải thích vì sao nó chứa nhiều metric names thay vì một metric.
3. Tìm label-pair cardinality cao nhất; nếu là route/raw ID, đề xuất cách sửa instrumentation.
4. Giải thích tại sao block vừa compact có thể có size/time range khác các block ban đầu.
5. Không sửa/xóa file nhị phân hoặc `meta.json`, không chạy hai writers chung data path.

### Phần 2: dự toán dung lượng

Giả sử **50.000 series ổn định**, scrape interval **30 giây**, retention **7 ngày**:

```text
samples/series/ngày = 86.400 / 30 = 2.880
samples/ngày = 50.000 × 2.880 = 144.000.000
samples/7 ngày = 144.000.000 × 7 = 1.008.000.000
```

Nếu lấy mức nén **1,5 bytes/float sample** chỉ để ước lượng payload:

```text
1.008.000.000 × 1,5 bytes ≈ 1,512 GB (thập phân)
```

**Không cấp phát volume chỉ 1,512 GB.** Cần thêm index, WAL, Head chunks, compaction workspace, churn, snapshots, filesystem overhead, native histograms và vùng đệm vận hành. Với scrape failures/target churn, ingestion thật có thể thấp/cao khác giả định.

### Phần 3: lựa chọn nhãn

Một nhóm đưa ra hai thiết kế metric:

```text
A: http_requests_total{route="/users/43219",method="GET",code="200"}
B: http_requests_total{route="/users/{id}",method="GET",code="200"}
```

**Đáp án:** B thích hợp hơn cho metrics tổng hợp; A tạo một label value mới cho mỗi user ID, tăng series/churn và có thể chứa dữ liệu nhận dạng. Nếu cần truy vết request cụ thể, dùng logs/traces và exemplars có giới hạn, không biến user ID thành chiều label cardinality lớn.

## 31. Runbook chẩn đoán TSDB khi có dấu hiệu bất thường

### Tình huống A — RAM tăng sau deploy

1. Kiểm tra `process_resident_memory_bytes` và memory limit; xác định tăng thật hay do tải/container limits thay đổi.
2. Xem `prometheus_tsdb_head_series` trước/sau deploy, tốc độ `created_total` và `removed_total`.
3. Đối chiếu `scrape_samples_post_metric_relabeling` và lượng targets mới.
4. Dùng `/api/v1/status/tsdb` để tìm metric/label-pair cardinality tăng.
5. Nếu có nhãn động, sửa instrumentation hoặc metric relabeling có kiểm soát; rà soát dashboards/alerts phụ thuộc.
6. Không giảm retention trước tiên nếu nguyên nhân là **Head churn**; retention chủ yếu ảnh hưởng blocks lịch sử.

### Tình huống B — disk tăng nhanh/WAL lớn

1. Kiểm tra free disk, quota/inodes và trạng thái volume; bảo đảm Prometheus còn khả năng ghi.
2. Đối chiếu ingest sample rate và series churn với thời điểm WAL tăng.
3. Kiểm tra compaction failures/logs; một backlog có thể khiến blocks/WAL/chunks_head giữ dung lượng lâu hơn.
4. Xem retention policy và kích thước blocks, Head chunks, WAL; **không xóa thủ công các directories**.
5. Nếu IO không đủ, tối ưu storage và cardinality; đánh giá tính nhất quán của backup.
6. Nếu disk thực sự gần hết, xử lý theo runbook sự cố storage và escalation có phê duyệt, không tùy tiện dọn `wal/`.

### Tình huống C — query rất chậm

1. Kiểm tra selector, label cardinality và query range/step.
2. Xem `/api/v1/status/tsdb` và labels nhiều giá trị; regex quá rộng có thể tạo nhiều postings candidates.
3. So instant query selector cụ thể với range query dài; phân biệt chi phí **số series** và **số chunks/samples**.
4. Xem Prometheus query stats/logs nếu được bật.
5. Tăng step hoặc thu hẹp range theo nghiệp vụ; không dùng API `limit` như cách giảm engine cost.
6. Cân nhắc recording rules cho biểu thức lặp lại nhưng kiểm soát cardinality các series mới.
7. Kiểm tra TSDB compaction/disk I/O nếu nhiều queries lịch sử đều chậm.

### Tình huống D — một series biến mất

1. Query `up` và Service Discovery để xem target còn được scrape không.
2. Đối chiếu labelsets sau target/metric relabeling.
3. Kiểm tra exposition exporter còn metric đó không.
4. Xem query instant vs query lịch sử, staleness/lookback và timestamp.
5. Nếu series có trong `/api/v1/series` mà không có sample hiện tại, đừng kết luận index hỏng.
6. Nếu cần phát hiện target mất hoàn toàn, dùng expected inventory/absent logic đúng phạm vi.

## 32. Câu hỏi tự kiểm tra

1. **Định danh một time series gồm gì?** Metric name biểu diễn bằng `__name__` và tập labels; giá trị sample không tham gia định danh.
2. **Đổi thứ tự labels có tạo series mới không?** Không.
3. **Một series có nhiều samples không?** Có; mỗi sample là quan sát gắn timestamp.
4. **Chunks chứa gì?** Samples được encode/nén của series, không phải danh sách matchers.
5. **Symbol table giúp gì?** Dùng lại các label strings/values trong block index thay vì lặp nhiều lần.
6. **Postings list ánh xạ gì tới gì?** Một cặp label name/value tới tập series references.
7. **Làm sao tìm series thỏa ba matchers?** Kết hợp/giao các postings candidates và kiểm tra labels theo semantics.
8. **Chunk metadata phục vụ gì?** Xác định time range và vị trí chunks cần đọc.
9. **WAL có phải kho lịch sử retention 30 ngày không?** Không; chủ yếu hỗ trợ phục hồi Head.
10. **Head có hoàn toàn nằm trên RAM không?** Không; có memory-mapped Head chunks trên disk ở các phiên bản hiện đại.
11. **Compaction có tính `rate`/`sum` thay query không?** Không.
12. **Tại sao một metric tạo hàng nghìn series?** Nhiều labelsets phân biệt, không phải vì metric name có nhiều lần scrape.
13. **`prometheus_tsdb_head_series` có bằng `count(up)` không?** Không; Head series và instant visible targets khác nhau.
14. **Classic histogram lưu một series cho mọi buckets không?** Không; classic có nhiều series `_bucket{le}`, `_sum`, `_count`.
15. **Native histogram có cấu trúc sample gì?** Histogram sample phức hợp, không phải mỗi bucket một float series bắt buộc.
16. **Một series stale có thể còn trong blocks lịch sử không?** Có.
17. **Retention theo thời gian xóa mẫu ngay đúng thời điểm hết hạn không?** Thường không; thực thi theo block.
18. **Xóa series bằng Admin API có thu hồi disk lập tức không?** Không nhất thiết; tombstones và compaction/cleanup liên quan.
19. **Nếu thêm `user_id` 100.000 giá trị, index có thể chịu ảnh hưởng gì?** Nhiều labelsets/postings/metadata, cardinality/churn và chi phí tăng.
20. **Dùng WAL để backup an toàn khi mất cả volume được không?** Không; cần snapshot/backup độc lập và thiết kế HA theo yêu cầu.
21. **Vì sao query label matcher rất hẹp vẫn có thể nặng?** Có thể phải đọc thời gian rất dài với nhiều samples/chunks trên mỗi series.
22. **Vì sao `/api/v1/series` có thể nhiều kết quả hơn instant query?** Metadata không đồng nhất với samples còn hiện hành; có series stale/lịch sử.
23. **Có nên chạy hai Prometheus Server cùng `--storage.tsdb.path` để tăng HA không?** Không; dùng TSDB riêng cho mỗi process.
24. **`write_relabel_configs` của remote write có xóa local samples không?** Không; nằm trên đường gửi tới remote backend.
25. **Nếu local disk đầy, xóa `wal/` là biện pháp mặc định an toàn?** Tuyệt đối không.

## 33. Checklist vận hành local TSDB

| Hạng mục | Điều kiện đạt |
|---|---|
| Mô hình dữ liệu | Phân biệt metric name, labelset, sample và type |
| Label semantics | Không có raw IDs/secret/URL động, labels ổn định theo nghiệp vụ |
| Scrape | Interval và target labels được kiểm soát; không có duplicate targets không mong muốn |
| Head | Đo `head_series`, append sample rate và churn |
| WAL | Được lưu trên disk phù hợp, theo dõi lỗi ghi/replay; không xóa thủ công |
| Chunks | Hiểu float/native histogram encoding và chi phí khác nhau |
| Block | Xác định data path, ULID blocks, `index`/`chunks`/`meta.json` |
| Index | Hiểu symbols/postings/series/chunk references; query theo labels rõ |
| Query | Tránh regex rộng/range dài không cần thiết; đo query-cost |
| Retention | Time/size policy đúng phiên bản; biết cleanup theo block |
| Compaction | Theo dõi failures, disk I/O, space headroom |
| Tombstones | Xóa dữ liệu theo quy trình, không sửa file nhị phân trực tiếp |
| Time | Đồng bộ clocks; quản trị out-of-order/duplicate/staleness |
| Cardinality | Có dashboard label-value/series counts và threshold thực tế |
| Churn | Theo dõi series created/removed, xử lý nguồn nhãn động |
| Backups | Snapshot nhất quán, lưu độc lập, thử restore |
| HA | Mỗi Prometheus Server có TSDB riêng; biết giới hạn local durability |
| Remote | Không nhầm remote write/Agent mode với local Server TSDB |
| Observability | API TSDB status, `promtool tsdb` và Prometheus internal metrics |
| Incident response | Có runbook cho RAM/disk/query/churn/stale |
| Security | Bảo vệ API, local disk, snapshots và metadata labels |

## 34. Tài liệu tham khảo chính thức

- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): local TSDB, thư mục Head/WAL/chunks/index/tombstones, block duration, retention, snapshots và sizing. Đây là tham khảo chính về layout.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): time series được nhận diện bằng metric name và labels; samples theo thời gian.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors theo nhãn, instant/range vectors, lookback, `offset`, `@` và staleness.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/series`, `/api/v1/labels`, `/api/v1/label/<name>/values`, `/api/v1/status/tsdb` và query endpoints.
- [Prometheus — promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool tsdb list`, `analyze`, `dump` với flags theo phiên bản.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): cấu hình `storage.tsdb.retention`, scrape và relabeling.
- [Prometheus — Prometheus command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--storage.tsdb.path`, WAL/TSDB flags, retention và options theo phiên bản.
- [Prometheus — Native histograms](https://prometheus.io/docs/specs/native_histograms/): kiểu mẫu và encoding/schemas của histogram trong storage/query.
- [Prometheus source — TSDB index disk format](https://github.com/prometheus/prometheus/blob/main/tsdb/docs/format/index.md): symbol table, series entries, postings và chunk references.
- [Prometheus source — TSDB chunk disk format](https://github.com/prometheus/prometheus/blob/main/tsdb/docs/format/chunks.md): chunks segment files, offsets và encoding.
- [Prometheus source — WAL disk format](https://github.com/prometheus/prometheus/blob/main/tsdb/docs/format/wal.md): records, pages, segment names và checkpoints.

**Ghi nhớ:** TSDB cục bộ không lưu “mỗi sample = metric name + nhãn + số” như dữ liệu văn bản. **Mỗi labelset tạo một series**, mỗi series có **các samples theo timestamp** được encode trong chunks. **Index** dùng symbols, series entries và postings để tìm labelsets phù hợp; metadata trong index dẫn tới những chunks cần đọc theo time range. **Head + WAL** tiếp nhận/khôi phục dữ liệu mới, các **blocks** chứa dữ liệu lịch sử, compaction/retention quản lý vòng đời blocks. Hiệu năng và độ bền phụ thuộc cardinality, churn, lượng samples, query pattern, disk và backup; **không chỉnh tay file TSDB** để giải quyết một triệu chứng chưa được xác minh.
