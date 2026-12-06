# Head block, chunks, WAL và quá trình ghi mẫu mới

## 1. Bài toán: một sample từ exporter được Prometheus lưu ở đâu?

Bạn vừa triển khai một exporter cho dịch vụ thanh toán. Endpoint `/metrics` trả:

~~~text
# HELP checkout_requests_total Total checkout requests.
# TYPE checkout_requests_total counter
checkout_requests_total{route="/api/checkout",status="200"} 15807
checkout_requests_total{route="/api/checkout",status="500"} 42
~~~

Prometheus có thể scrape thành công, nhưng sau khi máy lưu trữ bị restart, dashboard Grafana vẫn phải truy vấn được phần lớn các sample đã ghi. Lúc khác, dung lượng `wal/` tăng mạnh; một người định xóa nó vì nghĩ “dữ liệu đã ở chunks rồi”. Đây là một thao tác có nguy cơ làm mất dữ liệu đang chờ được chuyển thành block.

Muốn vận hành Prometheus an toàn, cần hiểu vai trò của bốn thành phần:

- **Head block (Head):** vùng dữ liệu gần đây còn có thể ghi thêm, gồm cấu trúc chỉ mục trong bộ nhớ và chunks mới/đang hoạt động.
- **Chunks:** định dạng gom nhiều samples của **một time series** để nén và truy xuất hiệu quả; có cả chunks thuộc Head và chunks trong blocks trên đĩa.
- **Write-ahead log (WAL):** log để phục hồi những ghi nhận còn thuộc phần dữ liệu gần đây sau crash/restart; không phải kho tối ưu để query lịch sử.
- **Persistent TSDB blocks:** các thư mục block chủ yếu bất biến, chứa chunks, index và metadata theo khoảng thời gian; kết quả của việc chuyển dữ liệu từ Head và các lần compaction.

Bài nằm trong chương **TSDB**, thuộc module `OBSERVABILITY_METRICS_PROMETHEUS`: vận hành Prometheus từ thu thập chuỗi thời gian (scrape, discovery, relabeling), thiết kế nhãn và PromQL đến rules, lưu trữ, Grafana, hiệu năng và cardinality.

**Mục tiêu:** Sau bài học, bạn có thể giải thích vòng đời một mẫu mới; biết vì sao Head, `chunks_head/` và `wal/` cùng tồn tại; đọc cấu trúc dữ liệu trên đĩa mà không phá hoại storage; phân tích Counter reset, duplicate/out-of-order samples, memory/disk và recovery; thực hành bằng Docker Compose có volume bền vững.

## 2. Từ metric đến time series và sample

Prometheus lưu **time series**, không lưu toàn bộ văn bản `/metrics` thành một tài liệu duy nhất. Một series được xác định bởi **tên metric + bộ labels**:

~~~text
checkout_requests_total{service="checkout",route="/api/checkout",status="200",instance="api-a:8000"}
checkout_requests_total{service="checkout",route="/api/checkout",status="500",instance="api-a:8000"}
checkout_requests_total{service="checkout",route="/api/checkout",status="200",instance="api-b:8000"}
~~~

Ba dòng trên là **ba series riêng biệt**, dù tên metric giống nhau. Mỗi series gồm các samples dạng:

\[
(\text{timestamp},\ \text{value})
\]

Ví dụ một Counter series:

~~~text
Series: checkout_requests_total{instance="api-a:8000",status="200",...}

timestamp UTC              value
2026-12-06T03:00:00Z       15100
2026-12-06T03:00:15Z       15137
2026-12-06T03:00:30Z       15189
2026-12-06T03:00:45Z       15215
~~~

Nếu exporter không cung cấp timestamp riêng (trường hợp thông dụng), Prometheus gắn timestamp phù hợp với lần scrape. Với exporter cung cấp timestamp và cấu hình cho phép tin timestamp ấy, ý nghĩa timestamp có thể khác; cần kiểm tra `honor_timestamps` và chất lượng dữ liệu đầu vào khi điều tra lỗi thứ tự mẫu.

Trong TSDB, những gì quan trọng là **identity của series**, **thời điểm** và **giá trị**, không phải định dạng text mà exporter xuất ra. Native histograms còn có loại sample phức tạp hơn float thông thường; các khái niệm Head/WAL/chunks vẫn áp dụng nhưng mã hóa cụ thể có thể khác.

### 2.1. Một phép tính cardinality nhỏ

Giả sử một metric có 4 services, 10 instances mỗi service, 20 route templates, 5 HTTP methods và 4 status classes:

\[
4\times10\times20\times5\times4=16.000\ \text{series}
\]

**nếu mọi tổ hợp thực sự xuất hiện**. Với scrape interval 15 giây:

\[
16.000\times\frac{60}{15}=64.000\ \text{samples/phút}
\]

cho riêng metric ấy, chưa tính histogram buckets, metadata và các metrics khác. Tăng cardinality vừa làm Head phải quản lý thêm series, vừa tăng công việc nạp WAL, index/chunks và thời gian query. Thiết kế `route="/orders/{id}"` thay vì `route="/orders/12345"` là một quyết định **lưu trữ**, không chỉ là thẩm mỹ dashboard.

## 3. Hành trình một mẫu mới: discovery → scrape → Head/WAL → block

~~~mermaid
flowchart TD
    SD["Target discovery + target relabeling"] --> SCR["Scrape /metrics từ exporter"]
    SCR --> PARSE["Parse + kiểm tra limits / timestamps"]
    PARSE --> MR["Metric relabeling / chọn samples giữ lại"]
    MR --> ID["Xác định series từ metric name + labels"]
    ID --> APPEND["TSDB appender: kiểm tra thứ tự / ghi giao dịch"]
    APPEND --> HEAD["Head: active series, index, chunks"]
    APPEND --> WAL["WAL: bản ghi phục hồi"]
    HEAD --> MCH["Head chunks cũ memory-mapped / chunks_head"]
    HEAD --> COMPACT["Đóng dữ liệu Head theo khoảng thời gian"]
    MCH --> COMPACT
    COMPACT --> BLK["Persistent block: chunks + index + meta.json"]
    BLK --> BC["Compaction blocks lớn hơn / retention"]
    HEAD --> Q["Query engine: dữ liệu mới"]
    BLK --> Q
    Q --> GF["PromQL / recording/alerting / Grafana"]
~~~

Sơ đồ thể hiện **luồng logic**, không quy định chính xác thứ tự các thao tác ghi/fsync nội bộ hay khẳng định rằng mỗi sample đều đi qua từng mũi tên một cách đồng bộ. Các chi tiết thực thi phụ thuộc phiên bản Prometheus.

### 3.1. Khâu discovery và relabeling

Prometheus tìm targets bằng `static_configs`, Kubernetes SD hoặc cơ chế discovery khác. `relabel_configs` xử lý target labels trước scrape, còn `metric_relabel_configs` có thể đổi/bỏ samples sau scrape và trước ingest.

Ví dụ:

~~~yaml
scrape_configs:
  - job_name: checkout
    scrape_interval: 15s
    static_configs:
      - targets: ["api-a:8000", "api-b:8000"]
        labels:
          service: checkout
          environment: prod
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_.*'
        action: drop
~~~

Một `debug_*` bị drop ở metric relabeling **không tạo sample ứng dụng mới trong TSDB**. Điều này khác với sample đã được ingest rồi bị retention xóa về sau. Nếu query metric trống, kiểm tra scrape output và relabeling trước khi kết luận block/WAL lỗi.

### 3.2. Scrape và kiểm tra ingestion

Một lượt scrape có thể gồm hàng nghìn samples. Prometheus xử lý tên metric, labels, loại sample, timestamp và các điều kiện hợp lệ trước khi ghi vào TSDB. Các giới hạn như `sample_limit` hoặc label limits có thể khiến scrape bị từ chối theo chính sách. Kết quả scrape thành công thường được biểu thị bằng `up=1`; khi scrape lỗi, `up=0` đối với target còn được quản lý.

**Lưu ý:** `up` là metric do Prometheus tạo khi scrape, không phải một dòng exporter bắt buộc xuất. `up=1` cho biết đường thu thập metrics thành công, không chứng minh mọi business request đã được đo hoặc dịch vụ hoạt động đúng.

### 3.3. TSDB appender và commit

Sau khi xác định series và samples hợp lệ, TSDB sử dụng một appender để ghi các samples. Ở mức khái niệm:

1. Xác định hoặc tạo **series identity** dựa trên metric name và bộ labels.
2. Kiểm tra timestamp có hợp lệ đối với series và khoảng thời gian mà Head chấp nhận hay không.
3. Đưa samples vào cấu trúc Head, tạo/tiếp tục chunks theo thời gian.
4. Ghi những bản ghi WAL cần thiết để có thể **replay** phần dữ liệu gần đây sau crash.
5. Commit một nhóm ghi, từ đó dữ liệu được xử lý theo cơ chế bền vững và hiển thị của TSDB.

Không được suy rằng đây luôn là **năm syscall tuần tự** hoặc mỗi sample được `fsync` xuống ổ ngay trước khi scrape trả thành công. Mức bền vững trước mất điện và các cơ chế flush phụ thuộc môi trường lưu trữ, filesystem và phiên bản.

### 3.4. Query nhìn thấy cả dữ liệu mới và lịch sử

Khi Grafana chạy:

~~~promql
sum by (service) (
  rate(checkout_requests_total{environment="prod"}[5m])
)
~~~

engine có thể đọc dữ liệu từ **Head** (mới) và **persistent blocks** (cũ) để trả lời, tùy time range. Dashboard không cần tự chỉ định “đọc WAL” hay “đọc chunk”; chọn dữ liệu là việc của TSDB và query engine.

## 4. Head block là gì?

### 4.1. Head là vùng đang mở để ghi

Head quản lý phần dữ liệu tương đối mới của TSDB, thường bao gồm:

- Map/index để nhận diện các series hiện diện và tìm kiếm theo labels.
- Cấu trúc postings/symbols và metadata phục vụ truy vấn.
- Các **active chunks** đang nhận thêm samples.
- Các chunks gần đây không còn active nhưng vẫn thuộc Head, có thể được **memory-map từ tệp trên đĩa** tùy thiết kế/phiên bản.
- Các thông tin liên quan đến timestamp, series references và thứ tự samples.

Trong thiết kế TSDB thông thường, Head giữ dữ liệu gần đây, thường quanh **một vài giờ**, và các khoảng đã đủ điều kiện sẽ được compact thành block trên đĩa. Không hiểu câu “Head ~2 giờ” thành một cam kết cố định rằng mọi sample ở độ tuổi 2h00m01s đều đã chuyển ngay sang block: scheduling/compaction, độ dài block và ingest có thể làm ranh giới biến đổi.

### 4.2. “Head block” không phải thư mục ULID block thông thường

Trên đĩa, bạn có thể thấy:

~~~text
/prometheus/
  wal/
  chunks_head/
  01XXXXXXXXXXXX.../
  01YYYYYYYYYYYY.../
~~~

`wal/` và `chunks_head/` phục vụ phần dữ liệu gần đây của Head. Các thư mục tên ULID là **persistent blocks** đã được tạo. Không gọi `chunks_head/` là “một block ULID đang được ghi”; Head và persistent blocks có vai trò khác nhau.

### 4.3. Head không hoàn toàn nằm trong RAM

Cách giải thích “Head = RAM” giúp nhớ nhanh nhưng thiếu chính xác. Các cấu trúc **series index và active chunks** tiêu thụ bộ nhớ; chunks cũ thuộc Head có thể được ghi ra `chunks_head/` và memory-map. WAL cũng là tệp trên đĩa.

Vì vậy:

- Tăng số **active series** có thể làm RAM/CPU tăng, ngay cả khi số samples/series thấp.
- Tăng samples/giây làm WAL/chunk data phát triển và thúc đẩy công việc ghi/compaction.
- Dung lượng `chunks_head/` không có nghĩa toàn bộ nội dung tệp luôn nằm đồng thời trong resident RAM.
- RAM bị áp lực không thể giải thích chỉ bằng `du -sh /prometheus`; cần nhìn metrics về Head, process memory và workload truy vấn.

### 4.4. Một series biến mất khỏi scrape không xóa ngay identity

Sau rollout, target cũ có thể bị loại khỏi service discovery. Prometheus ngừng nhận samples mới của series có `instance="old-pod:8000"`, nhưng dữ liệu đã ghi có thể còn trong Head hoặc blocks tới khi retention/compaction xử lý. Series cũ có thể trở thành stale cho **instant query**, trong khi range query vẫn đọc được samples cũ trong một số khoảng.

Không kết luận số series đang có kết quả instant query bằng **toàn bộ số series còn nằm trong TSDB Head**.

## 5. Chunks: cách nhiều samples được nén chung

### 5.1. Chunk thuộc một series, không phải một metric family

Giả sử:

~~~text
checkout_requests_total{instance="a",status="200"}:
  t0=100, t1=115, t2=120, t3=138, ...

checkout_requests_total{instance="a",status="500"}:
  t0=1, t1=1, t2=2, t3=2, ...
~~~

Mỗi series có tiến trình chunks riêng. Một chunk giữ **nhiều samples của một series**, không gộp giá trị 200/500 hoặc các instances vào cùng một chuỗi đo. Query `sum by(service)` là phép tổng hợp tại thời điểm truy vấn hoặc recording rule, **không phải cách chunks tự trộn labels khi ghi**.

### 5.2. Vì sao cần nén?

Time series thường có:

- Timestamp tương đối đều (ví dụ mỗi 15 giây), nên có thể mã hóa chênh lệch thời điểm hiệu quả.
- Giá trị float thay đổi theo cấu trúc, có thể dùng kỹ thuật nén XOR/delta và các mã hóa khác.
- Nhiều samples có thể được lưu trong một đơn vị dữ liệu có thể scan/seek theo time range.

Classic float samples được Prometheus lưu bằng những dạng chunk encoding tối ưu cho chuỗi thời gian, thường nhắc tới **XOR encoding**. Native histogram samples có encoding và cấu trúc riêng; không giả định mọi sample đều là một float 8 byte sau nén hoặc mọi chunks luôn chứa đúng một số lượng observations.

### 5.3. Active chunk, Head mmap chunk và block chunk

| Loại/địa điểm | Vai trò | Đặc điểm vận hành |
| --- | --- | --- |
| **Active Head chunk** | Nhận samples mới của series | Liên quan tới RAM và ứng dụng ghi liên tục |
| **Memory-mapped Head chunk** trong `chunks_head/` | Chứa chunks cũ hơn nhưng còn thuộc Head | Nằm trên đĩa và có thể được memory-map để đọc |
| **Persistent block chunk** trong `<ULID>/chunks/` | Chứa dữ liệu đã compact thành block | Chủ yếu bất biến, truy vấn qua index/chunks |

Sự khác biệt quan trọng: **WAL cũng là file trên đĩa nhưng không phải chunk store để query lịch sử**. Chunks được tối ưu cho lưu các samples nén và đọc range; WAL được tối ưu cho log ghi phục hồi.

### 5.4. Kích thước và ngưỡng chunk không phải cam kết dữ liệu

Bạn có thể thấy mô tả “float chunk thường chứa khoảng 120 samples” ở nhiều tài liệu triển khai TSDB. Đây là **chi tiết/heuristic theo encoding, phiên bản và kiểu sample**, không phải ràng buộc mà application hoặc exporter phải đáp ứng. Chunk có thể đóng theo số samples, độ dài thời gian, thay đổi encoding và những điều kiện khác.

Không thiết kế retention hay ước tính dung lượng bằng công thức “mỗi 120 samples là một file cố định” vì thực tế còn index, symbols, metadata, WAL, Head mmap chunks, checkpoint và compaction overhead.

## 6. WAL: nhật ký để khôi phục phần dữ liệu đang ghi

### 6.1. Write-ahead log có gì?

WAL lưu các bản ghi cần thiết để TSDB **khôi phục trạng thái Head** sau khi khởi động lại. Ở mức logic, chúng bao gồm:

- Thông tin về **series** mới và bộ labels của chúng.
- Các bản ghi **samples** theo series references và timestamps.
- Những loại bản ghi khác phục vụ các kiểu sample/hành vi TSDB theo phiên bản.

WAL không phải file log con người có thể mở bằng trình soạn thảo và đọc từng dòng exposition. Nó là cấu trúc **nhị phân theo segments**. Không sửa trực tiếp, không cắt/xóa bằng tay khi Prometheus đang chạy.

### 6.2. Vì sao WAL tồn tại khi đã có chunks?

Hai mục đích khác nhau:

| WAL | Chunks |
| --- | --- |
| Ghi log phục hồi các thay đổi gần đây | Lưu nhiều samples dạng nén để truy vấn |
| Hỗ trợ replay sau crash khi Head cần khôi phục | Dùng làm dữ liệu đọc theo time range |
| Ghi theo segments/checkpoints | Gom/đóng chunk, sau đó thuộc Head hoặc persistent block |
| Đường đi dữ liệu gần đây chưa compact | Chứa dữ liệu mới/cũ đã được sắp theo series và thời gian |

Chỉ có chunks không đủ để suy ra toàn bộ những series definitions và samples gần đây đã commit. Chỉ có WAL cũng không phải cách tốt để query các khoảng dài. **Head, WAL và chunks phối hợp để vừa ghi nhanh, vừa đọc hiệu quả, vừa có khả năng phục hồi.**

### 6.3. Segments và checkpoints

Trong nhiều phiên bản Prometheus, `wal/` có các segment được đánh số liên tiếp, ví dụ:

~~~text
/prometheus/wal/
  000000000
  000000001
  000000002
  ...
  checkpoint.000000XYZ/
~~~

Tên cụ thể, số lượng segment, dung lượng mỗi segment và cơ chế tạo checkpoint phụ thuộc phiên bản/cấu hình. Tài liệu thường mô tả segment khoảng **128 MiB theo mặc định** ở các phiên bản Prometheus truyền thống; không lấy số này làm giới hạn cứng của toàn thư mục WAL.

Checkpoint lưu thông tin cần thiết để giảm lượng log phải replay khi có thể bỏ segments cũ. **Không tự xóa những segments “trông có vẻ cũ”**: checkpoint/WAL truncation là phần của chu trình TSDB, có liên hệ với compaction và khả năng recovery.

### 6.4. WAL dùng dung lượng đĩa ngay cả khi retention rất ngắn

Ví dụ bạn đặt:

~~~text
--storage.tsdb.retention.time=6h
~~~

Không có nghĩa thư mục data chỉ cần một lượng bytes bằng đúng “6 giờ samples đã nén trong blocks”. WAL, Head mmap chunks, các blocks đang compact, dữ liệu tạm và overhead có thể chiếm dung lượng đáng kể ngoài phép ước tính đó.

Ngay cả khi giới hạn retention theo size, cần **headroom** để WAL/compaction tiến hành và filesystem không bị lấp đầy. Tùy phiên bản Prometheus, retention size có phạm vi tính toán và cách thực hiện riêng, nên không coi nó là một bộ giới hạn tổng disk usage chính xác đến byte.

### 6.5. Bền vững không đồng nghĩa “không thể mất bất kỳ sample nào”

WAL giúp giảm rủi ro mất phần dữ liệu gần đây khi process gặp lỗi, nhưng không thay thế:

- Volume/ổ đĩa có đặc tính flush và persistence đúng.
- Quy trình backup/snapshot phù hợp.
- Cấu hình Prometheus HA hoặc gửi dữ liệu sang hệ thống lưu dài hạn khi cần.
- Giám sát ghi lỗi/disk-full/corruption.

Nếu ổ đĩa hỏng vật lý, filesystem mất dữ liệu, bị xóa volume hoặc thao tác trực tiếp vào tệp WAL/chunks, một số samples vẫn có thể mất. Không mô tả WAL như cơ chế đảm bảo **exactly-once, zero-loss** trong mọi tình huống.

## 7. Crash, restart và khôi phục Head bằng WAL

### 7.1. Quy trình khôi phục ở mức khái niệm

~~~mermaid
flowchart TD
    A["Prometheus được khởi động lại"] --> B["Mở TSDB và các persistent blocks"]
    B --> C["Đọc metadata / Head mmap chunks"]
    C --> D["Replay WAL/checkpoints hợp lệ"]
    D --> E["Khôi phục series refs, timestamps và Head"]
    E --> F["Tiếp tục scrape và evaluation"]
    F --> G["PromQL queries trở lại"]
~~~

Thứ tự nội bộ có thể thay đổi theo phiên bản; sơ đồ nhấn mạnh vai trò của các thành phần. Khi WAL lớn hoặc có rất nhiều active series, quá trình replay có thể cần đáng kể CPU, RAM và I/O. Đó là một lý do high-cardinality workloads làm **thời gian khởi động** tăng.

### 7.2. Ba kiểu gián đoạn thường nhầm

1. **Restart Prometheus container nhưng giữ volume TSDB:** dữ liệu đã được lưu hợp lệ trong volume có thể được mở/replay, dù có khoảng trống scrape trong thời gian process dừng.
2. **Restart ứng dụng/exporter:** Counter ứng dụng thường reset về 0; Prometheus lưu cả các samples trước/sau restart nếu tiếp tục scrape. Hàm `rate()` xử lý resets nhận diện được, không phải WAL tự điều chỉnh Counter.
3. **Xóa volume TSDB rồi chạy Prometheus mới:** dữ liệu local cũ thực sự không còn; WAL/Head/blocks trong volume cũ đều mất. Prometheus không thể tự khôi phục lịch sử từ exporter đang chạy.

### 7.3. WAL replay không lấp được các samples chưa từng scrape

Nếu Prometheus dừng từ 10:00 tới 10:03, mọi thay đổi Counter phía exporter trong khoảng ấy **không tự được ghi thành samples ở các mốc 15 giây đã bỏ lỡ**. Khi scraper hoạt động lại, nó đọc giá trị Counter hiện tại và ghi một sample mới.

Nếu Counter vẫn tăng liên tục, một phép tính `increase()` trên cửa sổ đủ rộng có thể ước lượng được một phần thay đổi tổng sau gap, nhưng không thể khôi phục chính xác diễn biến từng giây hoặc thứ tự các burst trong lúc Prometheus dừng.

### 7.4. Tại sao không xóa WAL để khởi động nhanh?

Xóa WAL có thể làm mất dữ liệu của Head chưa được bảo toàn thành persistent blocks và có thể gây vấn đề consistency/recovery. **Đây không phải một bước troubleshooting thông thường.** Khi nghi WAL bị corrupt:

1. Ghi nhận phiên bản Prometheus, log lỗi và dung lượng/health của volume.
2. Bảo toàn bản sao/backup của dữ liệu quan trọng, ngừng các thao tác nguy hiểm.
3. Tham khảo hướng dẫn chính thức tương ứng với lỗi và phiên bản.
4. Tạo kế hoạch khôi phục có người phê duyệt, kiểm tra trên bản sao nếu có thể.

Không khuyến khích người học sử dụng `rm -rf /prometheus/wal` hoặc sửa live blocks/chunks làm “lệnh thử nhanh”.

## 8. Persistent blocks và compaction liên hệ thế nào với Head?

### 8.1. Block lưu những gì?

Một persistent block trên đĩa có thể có cấu trúc kiểu:

~~~text
/prometheus/
  01JEXAMPLEBLOCKULID00000001/
    meta.json
    index
    chunks/
      000001
      ...
    tombstones
  wal/
  chunks_head/
~~~

Tên thư mục ULID ở trên là **minh họa** (không phải ULID được xác thực). Các tệp/tên thực tế và tính hiện diện của `tombstones` có thể khác theo block/phiên bản:

- `meta.json`: metadata block, như giới hạn minTime/maxTime, compaction information và các thông tin khác.
- `index`: chỉ mục liên kết labels/series với chunks để truy vấn.
- `chunks/`: các tệp chunk data nén của các series.
- `tombstones`: dữ liệu đánh dấu các khoảng bị xóa logic khi có thao tác xóa series/interval theo cơ chế TSDB.

Block chủ yếu **bất biến sau khi tạo**, với ngoại lệ liên quan tới tombstones/cơ chế quản lý. Compaction thường tạo **block mới** từ các blocks đầu vào rồi thay thế chúng theo quy trình của engine, thay vì sửa mọi chunk cũ tại chỗ.

### 8.2. Khi nào dữ liệu rời Head?

Prometheus thường xây các block đầu theo khoảng thời gian khoảng **2 giờ theo cấu hình mặc định truyền thống**, sau đó tiếp tục gộp thành blocks lớn hơn. Đây là hành vi **theo chính sách TSDB và phiên bản**, không phải một timer cứng cứ hai giờ là chuyển toàn bộ Head.

Trong lúc Head chuyển một khoảng sang block:

1. Dữ liệu được đọc theo những chunks/series liên quan.
2. Một block mới với chunks, index và metadata được tạo và sắp xếp nhất quán.
3. Sau khi block mới đã sẵn sàng, dữ liệu Head/WAL cũ đủ điều kiện mới dần được giải phóng/truncate theo quy trình.
4. Các queries trong thời gian chuyển đổi phải nhận được góc nhìn nhất quán do engine quản lý.

Đừng tự di chuyển tệp `chunks_head` vào thư mục ULID hoặc xóa WAL segments theo thời gian đoán trước.

### 8.3. Compaction giữa các blocks

Sau thời gian dài hơn, TSDB có thể gộp nhiều blocks nhỏ thành block lớn, giúp tối ưu query/index và hiệu quả lưu trữ. Compaction cũng là lúc một số thay đổi như tombstones được xử lý tùy thiết kế.

Một số hậu quả vận hành:

- CPU/I/O tăng theo từng đợt compaction.
- Cần disk headroom vì block mới có thể tồn tại **song song tạm thời** với blocks nguồn.
- Khi storage quá đầy, compaction có thể thất bại, kéo theo tích tụ dữ liệu/trễ và nguy cơ ingestion disruption.
- Số block directories không tỷ lệ trực tiếp với số series hiện tại.

### 8.4. Retention không phải WAL truncate

**Retention** là chính sách loại bỏ dữ liệu cũ sau thời hạn hoặc theo dung lượng được hỗ trợ. **WAL truncation/checkpoint** là công việc quản lý log phục hồi cho Head. Hai thứ liên hệ qua tuổi dữ liệu/compaction nhưng không đồng nhất.

Ví dụ:

~~~text
retention.time = 15d
head/compaction thường xử lý dữ liệu mới trong vài giờ
WAL giữ phần log cần thiết cho khôi phục Head
blocks già hơn retention được loại theo chính sách
~~~

Không thể đặt retention 15 ngày rồi mong tất cả WAL segments được giữ đúng 15 ngày, hoặc đặt retention 6 giờ rồi kỳ vọng WAL tự co về chính xác 6 giờ disk size.

## 9. Cấu trúc thư mục TSDB: đọc đúng và đừng sửa nhầm

Ví dụ sau khi Prometheus đã chạy đủ lâu:

~~~text
/prometheus/
├── lock
├── queries.active
├── wal/
│   ├── 000000123
│   ├── 000000124
│   └── checkpoint.000000122/
├── chunks_head/
│   ├── 000001
│   └── 000002
├── 01J.../
│   ├── chunks/
│   ├── index
│   └── meta.json
└── 01K.../
    ├── chunks/
    ├── index
    └── meta.json
~~~

**Đây là sơ đồ minh họa, không phải snapshot một máy đang chạy.** Một thư mục có thể chưa có `chunks_head/` hoặc block ULID ở thời điểm mới khởi động, còn tên tệp, lock và WAL checkpoint thay đổi liên tục.

| Đường dẫn | Công dụng | Có được sửa/xóa trực tiếp không? |
| --- | --- | --- |
| `/prometheus/wal/` | Log phục hồi Head | **Không**, đặc biệt khi process chạy |
| `/prometheus/chunks_head/` | Chunks mmapped thuộc Head | **Không**, dễ mất dữ liệu/corrupt |
| `/prometheus/<ULID>/` | Persistent blocks theo range thời gian | **Không**; quản lý qua TSDB/retention |
| `/prometheus/<ULID>/index` | Chỉ mục series/chunks | Không |
| `/prometheus/<ULID>/chunks/` | Các chunks nén | Không |
| `/prometheus/<ULID>/meta.json` | Metadata của block | Chỉ đọc để kiểm tra, không tự sửa |
| `/prometheus/lock` | Tránh nhiều tiến trình ghi cùng thư mục | Không xóa để “ép chạy hai Prometheus” |

**Không chạy hai Prometheus processes cùng ghi trực tiếp vào một TSDB data directory.** Nếu cần HA, dùng hai instances có storage riêng, rồi dùng hệ thống query/dedup phía trên theo kiến trúc phù hợp.

## 10. Những mẫu không được chấp nhận khi ingest

### 10.1. Out-of-order sample

Xét cùng một series:

~~~text
t=100, value=42      đã được ghi
t=115, value=46      đã được ghi
t=110, value=44      đến muộn
~~~

Theo cách ingest **mặc định**, một sample có timestamp cũ hơn sample gần nhất của series có thể bị từ chối là **out-of-order**. Điều này thường xuất hiện khi:

- Exporter tự gắn timestamp sai hoặc đồng hồ nguồn lệch.
- Hai nguồn cùng công bố **trùng metric name + labels**, nhưng timestamps đến không theo thứ tự.
- Các mẫu được replay qua remote write/custom integration với thời gian cũ.
- Job được cấu hình `honor_timestamps` nhưng dữ liệu upstream có timestamp không đáng tin.

Một số phiên bản/cấu hình TSDB hỗ trợ **cửa sổ ingest out-of-order có giới hạn**; đó là khả năng **tùy chọn**, không phải mặc định để mọi timestamp cũ đều được chấp nhận. Nếu bật, phải review giới hạn, hiệu năng và tác động block/query; không coi việc bật tùy chọn như giải pháp thay cho sửa đồng hồ hoặc nguồn trùng.

### 10.2. Duplicate sample for timestamp

~~~text
t=100, value=42
t=100, value=43   (trùng timestamp nhưng khác value)
~~~

Hai samples cùng identity và timestamp nhưng **khác giá trị** có thể bị từ chối vì conflict. Với giá trị **giống hệt** ở cùng timestamp, TSDB có thể coi là duplicate/no-op tùy đường ingest, không tạo một sample “mới hơn”.

Ví dụ hai exporter cùng gắn `instance="api:8000"`, `job="app"` và các labels khác giống nhau dù chúng thực chất là hai tiến trình khác nhau. Cả hai đẩy samples về cùng series và timestamp rất gần có thể gây conflict hoặc kết quả không mong muốn. **Đảm bảo identity của từng nguồn là duy nhất và ổn định**.

### 10.3. Sample quá cũ, quá mới hoặc nằm ngoài khoảng Head hỗ trợ

Prometheus có thể từ chối những timestamps nằm ngoài khoảng ghi cho phép của TSDB. Một số log liên quan có thể nhắc tới **out of bounds** hoặc **timestamp too far in future**, tùy phiên bản và tình huống.

Khi gặp lỗi:

1. So thời gian hệ điều hành của Prometheus, exporters, node/VM/container, NTP.
2. Kiểm tra raw exposition có chứa explicit timestamp hay không.
3. Đọc `honor_timestamps` và các scrape/remote write integrations.
4. Xem duplicate targets và labels sau relabeling.
5. Kiểm tra liệu ứng dụng đang phát lại dữ liệu cũ vào pipeline ingest realtime.

Đừng xóa WAL hoặc tăng retention chỉ để giải quyết mọi lỗi timestamp: nguyên nhân có thể nằm **trước TSDB**.

### 10.4. Counter reset không phải lỗi duplicate

Một Counter có chuỗi:

~~~text
t=100, value=5000
t=115, value=5040
t=130, value=12      (process restart, Counter reset)
t=145, value=65
~~~

là mẫu có **giá trị giảm nhưng timestamps vẫn tăng**. Đây là trường hợp hợp lệ cho một Counter sau restart. `rate(counter[5m])` và `increase(counter[1h])` thường xử lý reset nhận diện được. TSDB **không tự tính lại giá trị 5040+12 thành 5052 rồi ghi vào Head**.

Không nhầm “giá trị Counter giảm” với lỗi sample out-of-order: thứ tự timestamp và ngữ nghĩa Counter là hai trục kiểm tra khác nhau.

## 11. Đo trạng thái Head, WAL và lưu trữ bằng metrics

### 11.1. Head active series và chunks

Prometheus tự xuất các metrics quan sát TSDB. Những tên thường gặp (hãy xác minh tại `/metrics` của phiên bản đang chạy):

~~~promql
# Số series mà Head đang quản lý.
prometheus_tsdb_head_series

# Số chunks hiện do Head quản lý.
prometheus_tsdb_head_chunks

# Tốc độ samples được append vào Head.
rate(prometheus_tsdb_head_samples_appended_total[5m])
~~~

**Đọc đúng ý nghĩa:** `prometheus_tsdb_head_series` không nhất thiết bằng `count({__name__=~".+"})` hay số series đang hiện ở query instant. Query instant phụ thuộc lookback/staleness và filters; Head còn giữ series/chunks phục vụ khoảng dữ liệu gần đây.

### 11.2. Samples từ scrape khác samples thực sự ingest

~~~promql
# Số samples exporter trả về ở lần scrape (theo từng target).
scrape_samples_scraped{job="app-http"}

# Số samples còn lại sau metric relabeling.
scrape_samples_post_metric_relabeling{job="app-http"}

# Scrape có thành công không.
up{job="app-http"}
~~~

Nếu `scrape_samples_scraped` cao nhưng `scrape_samples_post_metric_relabeling` thấp, metric relabeling đang loại nhiều samples (có thể đúng thiết kế). Nếu `up=0`, đầu vào TSDB từ target có thể bị gián đoạn. Hai metrics này mô tả **một lần scrape**, không phải tổng số series Head hoặc lượng bytes WAL.

Vì Prometheus còn tự ingest các metrics quản trị khác, **không mong** tổng `scrape_samples_post_metric_relabeling` của riêng một job luôn đúng bằng `rate(prometheus_tsdb_head_samples_appended_total) × S`.

### 11.3. WAL, compaction, disk và bộ nhớ

Tùy phiên bản có các metrics như:

~~~promql
# Tín hiệu về WAL corruption đã được ghi nhận.
prometheus_tsdb_wal_corruptions_total

# Số lần compaction gặp lỗi, nếu phiên bản cung cấp.
prometheus_tsdb_compactions_failed_total

# Dung lượng lưu trữ blocks (nếu có ở phiên bản).
prometheus_tsdb_storage_blocks_bytes

# Resident memory của process Prometheus.
process_resident_memory_bytes{job="prometheus"}
~~~

**Không sao chép tất cả tên metrics để làm alert nếu chưa kiểm tra chúng tồn tại.** Metrics tự giám sát TSDB, cách đặt tên, labels và loại metric có thể thay đổi. Tại nơi không có metric, query sẽ rỗng; điều đó **không chứng minh** WAL hoặc compaction hoàn toàn khỏe.

Ngoài metrics TSDB, cần theo dõi **filesystem available bytes**, disk I/O latency, filesystem errors và volume mount status bằng node exporter/host monitoring. Prometheus không thể tiếp tục ghi bình thường nếu storage bị hết chỗ, read-only hoặc mất kết nối.

### 11.4. Chuẩn đoán cardinality bằng PromQL

~~~promql
# Đếm series thỏa metric name selector trong query instant.
count(checkout_requests_total)

# Đếm series theo các label values hiện có.
count by (service, instance) (checkout_requests_total)

# Count over time đếm số samples trong mỗi series,
# KHÔNG phải số requests.
count_over_time(checkout_requests_total[5m])
~~~

`count(checkout_requests_total)` là **số series có kết quả tại mốc query**, khác `sum(checkout_requests_total)` (cộng Counter tích lũy) và khác `prometheus_tsdb_head_series` (series Head trên toàn TSDB). Khi báo cáo cardinality, ghi chính xác bạn đang đếm tập nào.

### 11.5. Ước tính tốc độ ingest và dung lượng có giới hạn

Ví dụ 100.000 active series, scrape trung bình mỗi 15 giây:

\[
\frac{100.000}{15}\approx6.667\ \text{samples/giây}.
\]

Số samples/ngày xấp xỉ:

\[
100.000\times\frac{86.400}{15}
=576.000.000\ \text{samples/ngày}.
\]

Nếu giả sử **chỉ riêng encoded sample chunks** tốn trung bình 2 bytes/sample thì phần đó xấp xỉ 1,152 GB/ngày (decimal). Nhưng đây **chỉ là giả thiết minh họa**, không phải tổng dung lượng thật hoặc hứa hẹn một mức bytes/sample. Phải tính thêm:

- Labels/index/symbol tables và postings.
- WAL/checkpoints, Head chunks và replay overhead.
- Compaction working space và tombstones.
- Filesystem metadata, retention, compression thực tế và samples dạng histogram.
- Recording rules, remote-write queues và các metric khác.

Vì vậy hãy đo **bytes trên disk thực**, chứ không dùng một tỷ lệ nén hằng số để bảo đảm không đầy storage.

## 12. Lab Docker Compose: quan sát Head, WAL và tính bền vững

Mục tiêu lab:

1. Scrape synthetic Counter từ **hai exporters** vào Prometheus.
2. Quan sát `prometheus_tsdb_head_series`, tốc độ append samples và `up`.
3. Mở **volume inspector chỉ đọc** để nhìn `wal/` và `chunks_head/` mà không sửa dữ liệu.
4. Restart **chỉ Prometheus**, giữ volume rồi kiểm tra raw metrics/historical samples.
5. Restart **một exporter** để thấy Counter reset và hiểu vì sao đó khác WAL replay.
6. Thấy giới hạn của việc tạo persistent blocks: không buộc người học chờ compaction hai giờ mới kết luận lab thành công.

Lab **không tạo yêu cầu business thật**; các Counters tăng bằng lịch giả lập. Người học tự tạo các file dưới đây **trong thư mục lab riêng**, không phải file được worker ghi vào module tài liệu.

### 12.1. Đầu vào và kỳ vọng toán học

Mỗi 5 giây, các exporters cộng:

| Exporter | Route | Status | Events/tick | RPS kỳ vọng |
| --- | --- | --- | ---: | ---: |
| `api-a` | `/api/checkout` | 200 | 40 | 8 |
| `api-a` | `/api/checkout` | 500 | 2 | 0,4 |
| `api-b` | `/api/checkout` | 200 | 60 | 12 |
| `api-b` | `/api/checkout` | 500 | 5 | 1 |
| **Tổng** | | | **107** | **21,4** |

HTTP 5xx rate kỳ vọng `(2+5)/5=1,4 RPS`; 5xx ratio `7/107≈6,54%`. Với scrape mỗi 5 giây, các values đo thực có thể lệch ít do lịch scrape không trùng tick, Counter resets và `rate()` extrapolation.

### 12.2. File `app.py` — synthetic exporter

~~~python
import os
import time
from prometheus_client import Counter, Gauge, start_http_server

PROFILE = os.getenv("PROFILE", "a")
PROFILES = {
    "a": {"200": 40, "500": 2},
    "b": {"200": 60, "500": 5},
}
if PROFILE not in PROFILES:
    raise ValueError("PROFILE must be a or b")

requests = Counter(
    "demo_http_requests",
    "Synthetic requests counted per tick.",
    ["route", "status"],
)
tick = Gauge(
    "demo_tick_number",
    "Synthetic tick count since exporter process start.",
)
ok = requests.labels(route="/api/checkout", status="200")
failed = requests.labels(route="/api/checkout", status="500")

start_http_server(8000, addr="0.0.0.0")
ticks = 0
while True:
    ticks += 1
    ok.inc(PROFILES[PROFILE]["200"])
    failed.inc(PROFILES[PROFILE]["500"])
    tick.set(ticks)
    time.sleep(5)
~~~

Python `Counter("demo_http_requests")` thường được xuất thành `demo_http_requests_total`. Với exporter restart, Counter và Gauge tick được khởi tạo lại; TSDB vẫn biết các samples cũ nếu Prometheus volume còn nguyên.

### 12.3. File `prometheus.yml`

~~~yaml
global:
  scrape_interval: 5s
  evaluation_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]

  - job_name: app-http
    scrape_interval: 5s
    static_configs:
      - targets: ["api-a:8000", "api-b:8000"]
        labels:
          service: checkout
          environment: lab
~~~

Nhãn `service` và `environment` đến từ target metadata của Prometheus. `instance` khác nhau theo target address. Prometheus cũng scrape **chính nó** để tự giám sát TSDB; nếu bỏ job này, `prometheus_tsdb_head_series` vẫn xuất ở endpoint của Prometheus nhưng không được lưu vào TSDB qua scrape self-job.

### 12.4. File `compose.yaml`

~~~yaml
services:
  api-a:
    image: python:3.12-slim
    environment:
      PROFILE: a
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  api-b:
    image: python:3.12-slim
    environment:
      PROFILE: b
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro

  prometheus:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=12h
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"
    depends_on:
      - api-a
      - api-b

  inspector:
    image: busybox:1.36
    command: ["true"]
    volumes:
      - prometheus-data:/data:ro

volumes:
  prometheus-data:
~~~

**Cấu hình lab:** Prometheus port 9090 chỉ bind `127.0.0.1` trên host; exporters không publish port. Inspector chỉ mount **read-only** volume, để có thể xem tên tệp và dung lượng mà không chạy lệnh sửa TSDB.

**Không copy nguyên vào production:** image `latest`, tải package lúc container khởi động, thiếu resource limits/TLS/auth, retention chỉ 12h và secrets/network không cứng hóa đều chỉ phù hợp lab. Với production, pin image digests và package versions, đặt retention/volume theo dự báo, bảo vệ API và kiểm soát quyền vận hành.

### 12.5. Chạy và xác nhận scrape

Trong thư mục chứa ba file:

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=40 api-a
docker compose logs --tail=40 api-b
docker compose logs --tail=40 prometheus

docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
~~~

Mở:

~~~text
http://127.0.0.1:9090/targets
http://127.0.0.1:9090/
~~~

Kiểm tra trong Prometheus Table:

~~~promql
up{job="app-http"}

demo_http_requests_total{job="app-http"}

sum by (service) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)
~~~

Hai targets cần UP để thấy tốc độ gần **21,4 RPS**. Khi containers mới boot, có thể chưa có đủ hai samples trong `[1m]`. Nếu exporter đang `pip install`, cần kiểm tra logs và tình trạng scrape; **đừng thay No data thành RPS bằng 0**.

### 12.6. Đọc chỉ số Head và tốc độ ghi

~~~promql
prometheus_tsdb_head_series

prometheus_tsdb_head_chunks

rate(prometheus_tsdb_head_samples_appended_total[5m])

scrape_samples_scraped{job="app-http"}

scrape_samples_post_metric_relabeling{job="app-http"}
~~~

Một số metrics có thể khác tên/không xuất tùy phiên bản; xem raw `prometheus_tsdb_...` trong Prometheus self-metrics nếu cần. **Đừng kỳ vọng `prometheus_tsdb_head_series=4`**: Head còn chứa hàng loạt series khác từ Python client (process metrics, GC, Python runtime) và Prometheus tự scrape chính nó.

### 12.7. Xem volume an toàn bằng inspector

~~~bash
docker compose run --rm inspector sh -c \
  'ls -la /data; echo WAL; ls -la /data/wal; echo HEAD; if [ -d /data/chunks_head ]; then ls -la /data/chunks_head; else echo "chunks_head not present yet"; fi'
~~~

Lệnh chỉ **liệt kê tên tệp**. Có thể thấy một hoặc nhiều WAL segment và thư mục `chunks_head`. **Không bắt buộc đã có block ULID** ngay sau vài phút chạy: mặc định việc hình thành block đầu cần dữ liệu đủ tuổi và quy trình compact.

Xem dung lượng ước lượng:

~~~bash
docker compose run --rm inspector sh -c \
  'du -sh /data; du -sh /data/wal; if [ -d /data/chunks_head ]; then du -sh /data/chunks_head; fi'
~~~

`du` đo phần tệp đang nằm trên volume tại thời điểm đọc; không tách được chính xác “RAM của Head” và “disk overhead của compaction”, cũng không đưa ra một giới hạn retention cứng.

**Không dùng `cat` hoặc trình sửa text để thay đổi WAL segment.** Đây là dữ liệu nhị phân và đang được TSDB quản lý. Inspector dùng read-only là có chủ ý.

### 12.8. Restart riêng Prometheus, giữ volume

Trước khi restart, ghi lại timestamp/sample values của Counter bằng một query range ngắn:

~~~promql
demo_http_requests_total{instance="api-a:8000",status="200"}
~~~

Thực hiện:

~~~bash
docker compose restart prometheus
docker compose logs --tail=80 prometheus
docker compose ps
~~~

Kiểm tra lại cùng series và time range bao gồm các phút trước restart. Nếu volume bền vững, các samples đã lưu hợp lệ có thể được truy vấn tiếp sau khi TSDB hoàn tất startup/replay. Có thể có **khoảng trống scrape** trong lúc Prometheus dừng. Không mong mỗi sample trước crash trong mọi kiểu disk failure đều được bảo toàn tuyệt đối.

Chạy:

~~~promql
prometheus_tsdb_head_series

sum by (instance) (
  rate(demo_http_requests_total{job="app-http"}[1m])
)
~~~

Đây là thao tác restart **Prometheus**, không restart các exporters; Counter phía ứng dụng có thể tiếp tục tăng. WAL replay phục hồi Head của Prometheus, không phục hồi giá trị biến Python của exporters.

### 12.9. Restart một exporter để quan sát Counter reset

~~~bash
docker compose restart api-b
~~~

Sau khi exporter trở lại UP:

~~~promql
# Counter thô đã được reset ở exporter, đây không phải corruption.
demo_http_requests_total{instance="api-b:8000"}

# Đếm số lần Counter reset nhận diện được trên từng series.
resets(demo_http_requests_total{instance="api-b:8000"}[10m])

# Rate thường xử lý reset thay vì tạo RPS âm.
sum by (instance) (
  rate(demo_http_requests_total{job="app-http"}[5m])
)
~~~

Lưu ý một lần restart rất nhanh giữa hai scrapes có thể không được nhận diện rõ trong samples (ví dụ Counter mới đã vượt giá trị cũ trước lần scrape kế tiếp). `resets()` trả số reset **quan sát được từ samples**, không phải bộ đếm hoàn hảo mọi process restarts.

### 12.10. Quan sát block metadata nếu lab chạy đủ lâu

Sau khi Prometheus đã chạy đủ lâu để tạo persistent blocks, có thể dùng inspector liệt kê các file `meta.json`:

~~~bash
docker compose run --rm inspector sh -c \
  'for p in /data/01*; do if [ -f "$p/meta.json" ]; then echo "BLOCK $p"; cat "$p/meta.json"; fi; done'
~~~

Chỉ đọc metadata, không sửa. Trong `meta.json`, `minTime`/`maxTime` thường dùng milliseconds từ Unix epoch để mô tả khoảng block; `compaction` chứa thông tin liên quan đến việc tạo/gộp block.

**Không cần đợi nhiều giờ để hoàn thành những câu hỏi về WAL/Head**. Nếu chưa thấy block ULID, đó là tình huống bình thường của lab mới khởi động; dùng sơ đồ/phần lý thuyết mục 8 để hiểu bước kế tiếp. Không chỉnh các flags TSDB thử nghiệm nguy hiểm chỉ để buộc compaction sớm.

### 12.11. Kết thúc lab an toàn

~~~bash
docker compose down
~~~

Theo mặc định, lệnh này **không xóa named volume** `prometheus-data`, nên dữ liệu TSDB có thể còn trong lần chạy tiếp theo. Chỉ xóa volume khi chắc chắn đó là dữ liệu lab không cần giữ; đừng áp dụng lệnh xóa dữ liệu vào production.

## 13. Phân biệt bốn hiện tượng nhìn như “mất dữ liệu”

### 13.1. No data do scrape hoặc ingest

- Target đã biến mất khỏi service discovery hoặc `up=0`.
- Exporter không còn xuất metric trước kia hoặc tên/labels đổi.
- Metric relabeling drop samples.
- Samples bị từ chối vì timestamp không hợp lệ, duplicate hoặc ngoài phạm vi.
- Scrape limit làm một lần scrape thất bại.

**Hướng điều tra:** `/targets` → raw `/metrics` → scrape sample metrics → logs ingestion → PromQL raw series. Không vội kết luận WAL/compaction lỗi.

### 13.2. No data do query/staleness

- Instant query không còn thấy series vì samples đã stale hoặc lookback không tìm thấy sample gần.
- Query `rate(v[W])` không có ít nhất hai samples trong cửa sổ.
- Selector job/instance/route không còn match sau relabeling.
- Query dashboard đang xem một khoảng trước thời điểm metric xuất hiện.

**Hướng điều tra:** cùng selector với raw instant/range, `count_over_time`, `up`, đổi time range, xem labels thực tế.

### 13.3. No data do TSDB retention

Prometheus local retention hết hạn và các blocks cũ đã bị xóa theo chính sách; nếu không có remote/backup, không thể truy vấn lại dữ liệu đã mất. Đừng tăng `retention.time` sau sự kiện rồi mong blocks đã bị xóa xuất hiện trở lại.

**Hướng điều tra:** startup flags, volume, metadata block min/max time, lịch thực thi retention và backup/remote storage.

### 13.4. No data do crash/recovery lỗi

Các biểu hiện có thể gồm Prometheus startup lâu bất thường, logs nhắc WAL replay/truncation/corruption, TSDB open error hoặc disk read-only/full. Trường hợp này cần runbook lưu trữ và recovery riêng; **không thử xóa WAL**.

**Hướng điều tra:** logs, disk filesystem, volume mount, block/WAL status, quyền truy cập và backup/HA. Một tệp `wal/` lớn riêng lẻ không chứng minh file đã hỏng.

## 14. Dòng thời gian chi tiết: một sample sống qua nhiều giai đoạn

Giả sử exporter của checkout tiếp tục chạy từ 10:00, Prometheus scrape 15 giây/lần và block duration ở cấu hình thông thường. Đây là **ví dụ khái niệm**, không phải lời hứa mỗi giai đoạn hoàn tất tại đúng phút được ghi:

| Mốc | Đầu vào/trạng thái | Vai trò TSDB |
| --- | --- | --- |
| 10:00:00 | Exporter trả Counter mới | Scrape parser và appender nhận sample |
| 10:00:00+ | Series được xác định, sample được ghi | Head được cập nhật; WAL ghi thông tin recovery |
| 10:00:15 | Sample kế tiếp cùng labels | Tiếp tục một series; active chunk tăng mẫu |
| 10:30 | Nhiều samples đã có | Một số chunks Head có thể đã đóng và trở thành mmapped chunks |
| Sau một khoảng đủ dài | Head chứa dữ liệu mới và dữ liệu đủ tuổi | Compaction có thể tạo persistent block cho khoảng cũ |
| Sau compaction | Block ULID chứa chunks/index/meta | WAL/head data cũ tương ứng có thể được checkpoint/truncate khi an toàn |
| Sau nhiều giờ/ngày | Nhiều blocks tồn tại | Compaction gộp blocks; retention loại những block đủ cũ |
| Khi query 30 phút | Có thể cần Head và/hoặc blocks | Engine chọn dữ liệu theo time range |
| Khi query 7 ngày | Nhiều blocks lịch sử | Engine đọc các blocks phù hợp; retention quyết định còn bao nhiêu dữ liệu |

### 14.1. Sự khác nhau giữa “sample đã được nhận” và “block đã hình thành”

**Không** chờ một persistent block được tạo mới kết luận ingestion thành công. Samples trong Head đã có thể xuất hiện trong PromQL trước khi compaction. Tương tự, không thể lấy việc chưa thấy một ULID block sau 10 phút làm dấu hiệu WAL hỏng.

### 14.2. Recording/alerting rules cũng sử dụng TSDB

Ví dụ recording rule:

~~~yaml
groups:
  - name: checkout-traffic
    interval: 30s
    rules:
      - record: service:checkout_requests:rate5m
        expr: |
          sum by (service) (
            rate(checkout_requests_total[5m])
          )
~~~

Rule đọc raw samples từ TSDB, tính một kết quả và ghi **recorded samples mới** vào TSDB qua cơ chế ghi dữ liệu. Đây là **một metric riêng**, có lifecycle Head/WAL/chunks/blocks như các series khác.

Khi bạn thêm rule mới, Prometheus không tự chạy ngược 30 ngày để tạo prehistory cho recorded metric. `[5m]` chỉ là cửa sổ input của từng lần evaluation. Điều này rất quan trọng khi dashboard Grafana chuyển từ raw PromQL sang recording rules.

### 14.3. Alerting state không phải bản ghi WAL của Counter

Alerting rule cũng đọc dữ liệu TSDB và thay đổi trạng thái pending/firing. Alertmanager nhận các alert objects để route/group/silence/inhibit. Không gọi WAL là “kho lưu trạng thái gửi email”; **WAL TSDB** phục vụ lưu dữ liệu chuỗi thời gian và phục hồi Head, còn Alertmanager có các trạng thái/đường lưu trữ riêng cho notifications và silences.

## 15. Vận hành: sizing memory, disk và khả năng phục hồi

### 15.1. Chỉ số sizing tối thiểu

Trước khi tăng retention hoặc thêm hàng trăm exporters, ghi lại:

| Đại lượng | Cách đo gần đúng | Tác động |
| --- | --- | --- |
| Active Head series | `prometheus_tsdb_head_series` | Memory/series metadata, query cost, replay |
| Head chunks | `prometheus_tsdb_head_chunks` | Memory và mmap footprint |
| Append samples/s | `rate(prometheus_tsdb_head_samples_appended_total[5m])` | Ingestion/write throughput |
| Samples/scrape target | `scrape_samples_scraped` | Chất lượng & khối lượng exporter |
| Sau metric relabeling | `scrape_samples_post_metric_relabeling` | Volume samples thực dự kiến ingest |
| Process RSS | `process_resident_memory_bytes` | Memory pressure |
| Volume disk used/free | Node exporter / hệ điều hành | Disk full, compaction headroom |
| WAL replay/startup duration | Logs và startup timing thực | RTO khi restart |
| Compaction failures | TSDB self-metrics/logs | Block lifecycle health |
| Query duration/series touched | Prometheus engine metrics | Độ trễ dashboard/alerts |

Các metrics không có ở phiên bản đang chạy cần được thay bằng tín hiệu tương đương; không gán query rỗng là zero.

### 15.2. Cardinality “churn” gây tốn kém hơn chỉ số series hiện tại

Giả sử một ứng dụng dùng:

~~~text
checkout_requests_total{request_id="6ce09...",status="200"} 1
checkout_requests_total{request_id="df312...",status="200"} 1
...
~~~

Mỗi request tạo một series mới. Dù cùng một thời điểm chỉ có một ít requests đang xử lý, TSDB vẫn phải tạo series identities và lưu metadata/index/WAL cho rất nhiều series trong khoảng gần đây. Head có thể tăng mạnh; restart phải replay một khối lượng series rất lớn.

Nên đo/sửa từ instrumentation:

~~~text
checkout_requests_total{route="/api/checkout",status="200"} 90000
~~~

Sử dụng Counter cộng dồn theo **labels hữu hạn**, không tạo series per request. Với request trace cụ thể, dùng logs/tracing có kiểm soát thay vì đưa request ID vào metric labels.

### 15.3. Một sự cố thực tế: disk có 5 GiB trống nhưng ghi vẫn lỗi

Trong một workload lớn, TSDB có thể cần dung lượng tạm để viết block mới trong quá trình compaction, song song với blocks nguồn và WAL/Head chunks. Không nên đặt `retention.size` bằng sát **100% dung lượng filesystem**; phải còn headroom theo đo đạc thực tế.

Một quy trình capacity planning tốt:

1. Đo sample ingest rate và series churn trong các giờ cao điểm.
2. Đo lượng bytes thực tăng theo ngày và theo chu kỳ compaction.
3. Đặt retention theo nhu cầu SLO/debug và ổ lưu trữ.
4. Dự trữ không gian cho WAL, Head mmap chunks, compaction và đợt cardinality spike.
5. Alert sớm khi filesystem free giảm hoặc WAL/compaction errors tăng.
6. Kiểm tra recovery time khi restart với dataset có quy mô gần production.

Không có một tỷ lệ “WAL luôn chiếm 10% tổng storage” đúng cho mọi hệ thống.

### 15.4. Retention time và retention size

Ví dụ flags thường dùng:

~~~text
--storage.tsdb.path=/prometheus
--storage.tsdb.retention.time=15d
--storage.tsdb.retention.size=80GB
~~~

Các ví dụ này thể hiện **tham số của Prometheus server**, không phải khuyến nghị áp dụng đồng loạt. Khi cả time và size retention được cấu hình, việc xóa blocks phải tuân theo chính sách phiên bản đang chạy. Kích thước dưới `retention.size` không nhất thiết bao gồm mọi tệp WAL/chunks_head, và limit không phải hard quota cho toàn bộ ổ.

**Đừng giảm retention đột ngột trong production** nếu chưa xác định dữ liệu lịch sử nào có thể bị loại, có bản sao/remote backend hay không và các báo cáo 30 ngày/90 ngày có cần dữ liệu ấy không.

### 15.5. Backup/restore không đồng nghĩa copy từng file lúc TSDB đang ghi

Với mục tiêu phục hồi:

- Nếu cần backup nhất quán, ưu tiên cơ chế snapshot/backup **được nhà cung cấp hỗ trợ**, phối hợp với filesystem/storage snapshot theo quy trình.
- Một số phiên bản Prometheus có TSDB snapshot thông qua administrative API khi được bật có kiểm soát. Đây là **API nhạy cảm**, không bật công khai để tiện backup.
- Đừng copy các tệp `wal/` và `chunks_head/` tùy tiện vào một volume khác đang được process ghi rồi khẳng định backup nhất quán.
- Kiểm thử restore trên một Prometheus **riêng**, với data directory riêng; đo thời gian có thể query lại dữ liệu.
- Với HA, mỗi replica có storage riêng, dùng downstream query/dedup phù hợp; không chia sẻ writable TSDB directory.

**Remote write không tự động bảo đảm đã backup mọi sample**, đặc biệt nếu queue/network có vấn đề. Với hệ thống dùng long-term storage, monitor backlog, failed samples và semantics của backend; thử khôi phục có kế hoạch.

## 16. Troubleshooting: từ metric rỗng đến WAL và compaction

| Triệu chứng | Nguyên nhân có thể | Bước kiểm chứng an toàn |
| --- | --- | --- |
| Metric mất ngay sau relabeling | `metric_relabel_configs` drop hoặc đổi tên labels | Raw `/metrics`, scrape config, `scrape_samples_post_metric_relabeling` |
| `up=0` sau deploy | Scrape endpoint lỗi/network/auth | Targets UI, scrape logs, exporter health |
| `up=1` nhưng thiếu Counter | Chưa instrument, metric name khác, relabel drop | Raw exposition, instant query, labels |
| Query `rate` rỗng ngay sau startup | Chưa có ≥2 samples trong cửa sổ | `count_over_time`, scrape interval, cửa sổ W |
| Counter đột ngột giảm | Process exporter restart/reset | `resets(counter[W])`, exporter start logs |
| Logs out-of-order samples | Timestamp không tăng, duplicate source | Explicit timestamps, NTP, relabel identity |
| Logs duplicate timestamp conflict | Hai values khác nhau cùng timestamp/labels | Kiểm tra exporter/remote source và labels uniqueness |
| WAL directory lớn | Ingestion rate cao, series churn, chưa checkpoint/compact | Dung lượng, Head cardinality, TSDB logs, disk trend |
| Prometheus restart chậm | WAL replay/Head nhiều series, disk I/O | Startup logs, RAM, disk throughput và cardinality |
| Prometheus restart mất lịch sử local | Volume không được mount bền vững/nhầm data path | Compose/Kubernetes mounts, `--storage.tsdb.path`, backup |
| Mất dữ liệu ở giữa dashboard nhưng raw nguồn khỏe | Scrape/query gaps hoặc rules evaluator bỏ mốc | `up`, count_over_time, query step, rule logs |
| Disk full mặc dù retention.size đã đặt | WAL/chunks_head/compaction overhead | `df`/node exporter, disk tree read-only, retention docs |
| Không thấy thư mục ULID sau vài phút | Head chưa đến kỳ tạo block | Kiểm tra runtime, chờ kỳ compaction bình thường |
| Compaction thường thất bại | Thiếu dung lượng/quyền filesystem/I/O | Prometheus logs, TSDB compaction metrics, free space |
| Head series tăng liên tục sau deploy | Nhãn động từ user/request/pod churn | Kiểm tra schema labels, `head_series`, ingestion |
| Query 30 ngày chậm | Nhiều blocks/chunks, cardinality cao | Scope PromQL, step hợp lý, recording rules |
| Grafana không thấy dữ liệu cũ | Retention hết hạn hoặc recording rule mới | Xem raw series và thời điểm rule tạo, retention |
| Chunks_head lớn sau số samples tăng | Head đang giữ chunks gần đây/mmap | Đo Head chunks, sample rate, log compaction |
| WAL corruption trong logs | Data corruption/storage issue | Backup, log, quy trình recovery chính thức; **không tự xóa WAL** |
| Dữ liệu giữa hai Prometheus HA khác nhau | Mỗi replica scrape và lưu riêng, có thể có gaps | So `up` và storage riêng; dedup/query layer |
| Query từ remote backend không đủ mới | Remote write lag/failure | Queue/backlog, remote receive health, ingest source |

### 16.1. Runbook mười bước

1. **Xác định phạm vi:** metric nào, service/instance nào, từ thời điểm nào và trên Prometheus nào?
2. **Đọc raw exposition:** metric name, labels, timestamp và giá trị thực từ exporter.
3. **Kiểm tra scrape:** `/targets`, `up`, scrape interval, error, sample limits và relabeling.
4. **Kiểm tra thứ tự samples:** timestamp, duplicate series identity, Counter reset và out-of-order errors.
5. **Truy vấn source trong TSDB:** raw series, `count_over_time`, `rate` đúng cửa sổ; phân biệt no-data với zero.
6. **Đo Head:** `head_series`, `head_chunks`, samples appended và process RSS.
7. **Đo storage an toàn:** filesystem free, `wal/` và `chunks_head/` qua công cụ chỉ đọc, logs.
8. **Kiểm tra lifecycle:** block dirs/metadata, compaction errors, retention và restart/replay logs.
9. **Kiểm tra downstream:** recording/alerting rules, Grafana time range, query step và remote backend.
10. **Khôi phục có kiểm soát:** bảo toàn backup trước sửa dữ liệu, xử lý đúng nguyên nhân, kiểm tra query sau thay đổi và ghi rõ khoảng mất quan sát.

**Điểm dừng an toàn:** nếu xuất hiện lỗi WAL corruption hoặc block lỗi, không tiếp tục tự xóa tệp. Phân loại mức độ ảnh hưởng, bảo toàn dữ liệu và chuyển sang runbook recovery chuyên biệt theo phiên bản Prometheus.

## 17. Các câu hỏi nâng cao về Head/WAL và hệ sinh thái metrics

### 17.1. Native histograms khác classic float samples ở đâu?

Một classic histogram trên Prometheus có nhiều series `*_bucket{le="..."}`, `*_sum` và `*_count`. Mỗi series cổ điển thực chất có samples float riêng. Native histogram sử dụng **histogram samples** có cấu trúc đa thành phần trong một series, và Head/WAL/chunk encodings cần hỗ trợ kiểu sample tương ứng.

Hệ quả:

- Dung lượng/encoding và query behavior có thể khác float Counters.
- Công cụ/PromQL cũ có thể không hiểu kiểu sample mới.
- Trộn kiểu float và histogram trong cùng một range có thể khiến một số query bỏ series hoặc phát warnings/infos.
- Cardinality giảm ở một số trường hợp so với hàng chục bucket series cổ điển, nhưng kích thước mỗi histogram sample có thể lớn hơn float sample.

Không lấy “mỗi sample = 8 bytes” làm định nghĩa kỹ thuật bao trùm mọi kiểu metrics sau khi bật native histogram.

### 17.2. Exemplar có phải là một time series Counter khác?

Exemplars có thể liên kết một observation với metadata như trace ID để điều tra từ metrics sang traces. Chúng có storage và lifecycle hỗ trợ riêng tùy phiên bản/cấu hình, không được hiểu giống một chuỗi Counter bình thường chỉ vì chúng liên quan tới histograms. Không đưa raw trace/user ID thành labels chính của request Counter để thay thế exemplar.

### 17.3. Remote write đọc dữ liệu ở đâu?

Prometheus có thể chuyển samples tới remote storage thông qua cơ chế remote write và các thành phần queue/WAL liên quan tùy phiên bản. Điều quan trọng khi vận hành:

- **Local scrape/ingest** và **remote shipping** là hai công việc có thể có sức khỏe khác nhau.
- Remote write lag không có nghĩa Head local không có dữ liệu; query local vẫn có thể thấy samples mới.
- Remote backend có thể chậm, bỏ lỡ dữ liệu hoặc khác mức retention.
- Khi remote write queue backlog tăng, phải quan sát metrics của remote write và disk, không tự xóa WAL để “giải phóng queue”.

Với triển khai remote write 1.x/2.x hoặc agent mode, các thành phần lưu tạm có thể khác local TSDB server; bài này tập trung vào **Prometheus server-mode local TSDB**.

### 17.4. Query PromQL xử lý dữ liệu Head và blocks

Hãy xem:

~~~promql
# Counter series raw (có thể nằm trong Head hoặc blocks theo thời gian).
checkout_requests_total{service="checkout"}

# RPS theo service; TSDB đọc các samples lịch sử trong range.
sum by (service) (
  rate(checkout_requests_total[5m])
)

# Tổng mức tăng Counter trong 1 giờ.
sum by (service) (
  increase(checkout_requests_total[1h])
)

# Cửa sổ 7 ngày cần đủ dữ liệu lịch sử/retention.
sum by (service) (
  increase(checkout_requests_total[7d])
)
~~~

`increase(...[7d])` sẽ dùng **những samples có mặt**, không tự thông báo rằng mọi mục tiêu đã được scrape liên tục suốt 7 ngày. Khi tính SLO/error budget, phải có kiểm soát coverage, source-of-truth, missing cohorts và retention.

### 17.5. Giao diện Grafana không cho biết file dữ liệu nằm ở đâu

Grafana gửi PromQL tới Prometheus hoặc remote query backend; response là các kết quả đánh giá chứ không phải tên tệp chunk/WAL. Hai panel có cùng metric name nhưng khác time range/`step` có thể hiển thị khác do độ phân giải query, ngay khi TSDB vẫn giữ cùng các samples.

Đừng chữa một vấn đề Grafana `$__rate_interval`/query step bằng cách đụng vào thư mục WAL. Điều tra từ **query request** và dữ liệu nguồn trước.

## 18. Câu hỏi và bài tập tự kiểm tra

1. Một dòng `checkout_requests_total{status="200"} 100` chưa đầy đủ những thành phần nào để trở thành sample lưu trong TSDB?
2. Metric name và bộ labels tạo thành điều gì?
3. Vì sao `status="200"` và `status="500"` là hai series khác nhau?
4. Liệt kê các giai đoạn chính từ service discovery đến persistent block.
5. Phân biệt `relabel_configs` với `metric_relabel_configs` về điểm tác động.
6. Nếu metric bị metric relabeling drop, nó còn tạo samples trong TSDB không?
7. `up=1` xác nhận điều gì và không xác nhận điều gì?
8. Vì sao không thể gọi Head hoàn toàn là RAM?
9. Active Head chunk khác mmapped Head chunk và block chunk như thế nào?
10. Chunks chứa samples của cùng series hay có thể trộn mọi series của metric family?
11. WAL tồn tại để phục vụ mục tiêu gì khi đã có chunks?
12. WAL segment có phải một file text mà bạn có thể sửa thủ công không?
13. Checkpoint giúp WAL replay/cleanup theo nguyên tắc nào?
14. Khi restart Prometheus mà giữ volume, những thành phần nào phục vụ recovery?
15. Restart exporter làm Counter reset. Vì sao đó không phải WAL corruption?
16. Nếu Prometheus ngừng scrape ba phút, WAL replay có tạo lại 12 samples scrape lẽ ra phải có không?
17. Khi nào một persistent block có thể được tạo từ dữ liệu Head?
18. Một block thường có các tệp/thư mục `meta.json`, `index` và `chunks/` để làm gì?
19. Compaction giữa các blocks có thể cần thêm disk headroom vì sao?
20. Retention xóa dữ liệu cũ khác WAL truncation thế nào?
21. Vì sao `retention.time=6h` không chứng minh WAL cũng chiếm đúng sáu giờ dung lượng đĩa?
22. Thế nào là out-of-order sample? Tại sao timestamps explicit có thể gây lỗi?
23. Hai samples cùng timestamp/identity nhưng values khác nhau có thể gặp vấn đề gì?
24. Counter giảm giá trị có đồng nghĩa timestamp giảm không?
25. `prometheus_tsdb_head_series` có phải số targets `up=1` không?
26. `scrape_samples_scraped` khác `scrape_samples_post_metric_relabeling` thế nào?
27. Đếm số series theo service và tổng requests theo service khác nhau ở PromQL như thế nào?
28. Trong lab, tính RPS api-a, api-b, tổng và tỷ lệ 5xx.
29. Vì sao `prometheus_tsdb_head_series` trong lab thường lớn hơn bốn?
30. Vì sao chưa thấy thư mục block ULID sau 10 phút vẫn có thể bình thường?
31. Cách liệt kê tệp trong named volume mà không vô tình sửa chúng?
32. Vì sao không nên chạy hai Prometheus cùng ghi vào một data directory?
33. Cách phát hiện một restart exporter qua Counter samples là gì và giới hạn của `resets()` ra sao?
34. Tại sao một Grafana graph có thể hiển thị No data dù TSDB không hỏng?
35. Metric 4 services × 10 instances × 20 routes × 5 methods × 4 status classes có tối đa bao nhiêu series theo giả định mọi tổ hợp tồn tại?
36. Với 100.000 series mỗi 15 giây, bao nhiêu samples/ngày gần đúng?
37. Vì sao dynamic `request_id` labels làm WAL/replay/Head memory nặng?
38. Native histogram khác classic histogram ở cách tổ chức time series/chunks nào?
39. Tại sao một snapshot backup nhất quán đáng tin hơn việc copy tùy tiện thư mục WAL đang được ghi?
40. Một runbook điều tra disk full/WAL corruption nên tránh thao tác nguy hiểm nào?

**Đáp án định hướng:**

- (1) Timestamp và labels cuối cùng sau scrape/relabeling. (2) Identity của một time series. (3) Khác bộ labels.
- (4) Discovery → target relabel → scrape → parse/limits → metric relabel → appender → Head/WAL/chunks → compact block.
- (5) Trước target scrape vs sau scrape trước ingestion. (6) Không. (7) Scrape endpoint thành công, không chứng minh business availability.
- (8) Head có mmapped chunks và WAL file trên đĩa. (9) Đang ghi / chunks cũ còn trong Head / chunks đã thuộc persistent blocks.
- (10) Một series mỗi chunk. (11) Phục hồi Head gần đây sau crash. (12) Không; nhị phân.
- (13) Giảm thông tin cần replay và cho phép quản lý segments cũ an toàn. (14) Persistent blocks, Head mmap chunks, WAL/checkpoints.
- (15) Reset giá trị ứng dụng hợp lệ theo timestamp tăng. (16) Không. (17) Khi đủ điều kiện theo chính sách block/compaction.
- (18) Metadata/index/encoded samples. (19) Tạo block mới song song với blocks nguồn. (20) Loại lịch sử cũ vs quản lý log recovery Head.
- (21) Overhead WAL/Head/compaction độc lập hạn retention chính xác. (22) Timestamp đến sau nhưng cũ hơn sample series đã ghi; đồng hồ nguồn sai.
- (23) Duplicate sample conflict. (24) Không; giảm value là Counter reset. (25) Không, là series Head trên toàn TSDB.
- (26) Samples scrape nhận được vs sau metric relabeling. (27) `count by(service)(metric)` vs `sum by(service)(metric)`; nếu đo RPS thì `sum by(service)(rate(counter[W]))`.
- (28) `8,4 RPS`, `13,0 RPS`, tổng `21,4 RPS`; 5xx `7/107≈6,54%`.
- (29) Các process/runtime/self metrics khác. (30) Head chưa đến kỳ compact. (31) Read-only volume mount/inspector.
- (32) TSDB data directory được thiết kế cho một writer; có nguy cơ lock/corruption. (33) `resets(counter[W])`, nhưng không bắt được mọi restart nếu scrape bỏ qua lúc reset.
- (34) Scrape gaps, selectors, lookback/staleness, `rate` thiếu samples, time range hoặc retention. (35) `16.000 series`.
- (36) `576.000.000 samples/ngày`. (37) Mỗi request tạo identity mới, index/WAL/replay churn.
- (38) Classic buckets là nhiều float series, native histogram là mẫu histogram có cấu trúc trong series phù hợp. (39) Đảm bảo tính nhất quán khi các tệp đang được cập nhật.
- (40) Không tự xóa/sửa WAL, `chunks_head/`, blocks hay lock file; ưu tiên backup, logs và recovery đúng phiên bản.

## 19. Checklist trước khi quản lý một TSDB Prometheus production

### 19.1. Thiết kế nguồn và ingestion

- [ ] Metric name, labels và kiểu sample được định nghĩa ổn định; không có raw IDs/PII/secrets trong labels.
- [ ] Biết scrape interval, sample_limit/label limits và trạng thái `up`.
- [ ] Phân biệt target relabeling với metric relabeling, ghi rõ metric nào bị drop.
- [ ] Các timestamps được quản lý; không tạo duplicate identity hay out-of-order samples.
- [ ] Counter reset được xử lý trong truy vấn bằng `rate()`/`increase()` phù hợp.
- [ ] Theo dõi series cardinality và churn từ phiên bản ứng dụng mới.

### 19.2. Head, WAL, chunks và blocks

- [ ] Hiểu Head là vùng đang ghi, có cả RAM structures và mmapped Head chunks.
- [ ] Hiểu WAL để phục hồi, không phải kho query hoặc file log text.
- [ ] Không xóa/sửa thủ công `wal/`, `chunks_head/` hay block ULID directories.
- [ ] Biết rằng block creation/compaction diễn ra theo lifecycle, không ngay sau một lần scrape.
- [ ] Giám sát Head series/chunks, append rate, compaction và startup replay.
- [ ] Có disk headroom cho WAL, Head chunks và compaction ngoài dữ liệu retention.
- [ ] Mỗi Prometheus writer có data directory/volume riêng.

### 19.3. Khả năng phục hồi và quan sát

- [ ] Chọn retention theo SLO/debug requirements và dung lượng đã đo, không dùng số đoán.
- [ ] Có backup/snapshot nhất quán được hỗ trợ, đã thực hành restore trên bản sao.
- [ ] Đã kiểm thử restart với volume bền vững và ghi nhận khoảng scrape gap.
- [ ] Có giám sát filesystem read-only/full, disk I/O, WAL corruption và compaction failures.
- [ ] Phân biệt mất samples do scrape/query với mất dữ liệu do storage/retention.
- [ ] Nếu dùng remote write/long-term storage, theo dõi shipping lag và xác minh dữ liệu ở đích.
- [ ] Recording/alerting rules và Grafana không đánh đồng no data với rate 0.
- [ ] Có runbook cụ thể khi Prometheus restart chậm hoặc WAL/block corruption, tránh thao tác xóa dữ liệu tùy tiện.

## 20. Tài liệu tham khảo chính thức và kết luận

Hành vi lưu trữ và tên metrics tự giám sát có thể thay đổi theo phiên bản; đối chiếu tài liệu của **Prometheus đang chạy**:

- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/) — TSDB blocks, WAL, retention, snapshot và local storage.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — scrape intervals, relabeling và sample limits.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/) — metric name, labels và samples.
- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/) — Counter, Gauge và Histogram.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — instant/range queries và staleness.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `rate`, `increase`, `resets`, `count_over_time`.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/) — `check config` và các chức năng đọc/phân tích TSDB theo phiên bản.
- [Prometheus — Remote write](https://prometheus.io/docs/practices/remote_write/) — backlog, resource planning và khác biệt local/remote ingestion.
- [Prometheus TSDB source code](https://github.com/prometheus/prometheus/tree/main/tsdb) — hiện thực Head, WAL, chunks, blocks và compaction; dành cho người cần đọc sâu hành vi version-specific.

**Kết luận:** Một sample mới đi từ exporter qua scrape/relabeling vào appender của TSDB, được quản lý trong **Head** và có thông tin cần thiết cho phục hồi qua **WAL**. Samples của từng series được gom thành **chunks**, gồm active/memory-mapped Head chunks và chunks trong các **persistent blocks** hình thành qua compaction. WAL **không thay chunks**, Head **không chỉ là RAM**, và một lần reload/restart **không tự tạo lại các mẫu chưa từng được scrape**. Vận hành an toàn đòi hỏi quản lý labels/cardinality, kiểm tra timestamps, giám sát Head/WAL/compaction và filesystem, thiết kế retention/backup/HA, đồng thời **không bao giờ coi xóa thủ công WAL hoặc block files là biện pháp dọn dẹp mặc định**.
