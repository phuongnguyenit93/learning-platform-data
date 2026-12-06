# Phân biệt remote_write với sao lưu đầy đủ hoặc đồng bộ hai máy Prometheus

Một nhóm vận hành cấu hình **remote_write** từ Prometheus A sang một endpoint ở máy B rồi kết luận: “Chúng ta đã có backup đầy đủ, A hỏng thì B sẽ tự thay thế ngay và không mất metric nào.” Đây là **ba giả định khác nhau**, và không giả định nào được bảo đảm chỉ bằng một khối cấu hình **remote_write**.

**remote_write** chuyển tiếp dữ liệu time series đã được thu thập đến một receiver hỗ trợ giao thức. **Sao lưu TSDB** tạo một điểm khôi phục có thể giữ/copy/restore theo quy trình. **High availability (HA)** triển khai các Prometheus độc lập hoặc kiến trúc backend hỗ trợ replica/failover, bảo đảm năng lực giám sát trong sự cố. Các cơ chế có thể bổ trợ nhau nhưng **không thay thế nhau**.

Bài thuộc chương **Lưu trữ từ xa** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Module bao gồm thu thập metrics bằng scrape, service discovery và relabeling, truy vấn PromQL, recording/alerting rules, local TSDB, tích hợp Grafana và các bài toán hiệu năng/cardinality. Nội dung này đi sâu vào ranh giới giữa **luồng metrics gửi đi**, **tính đầy đủ của bản khôi phục**, **khả năng truy vấn và tính liên tục của hai Prometheus**, cùng cách thực hành kiểm chứng RPO/RTO.

**Mục tiêu học tập**

1. Mô tả đường đi **scrape → local TSDB/WAL → remote_write queue/shards → receiver**, nhận diện vị trí có thể mất dữ liệu.
2. So sánh rõ **remote_write**, **snapshot/backup**, **hai Prometheus HA scrape cùng targets**, **remote_read**, **federation** và **agent mode**.
3. Giải thích vì sao dữ liệu đã remote_write **không bao gồm nguyên trạng Prometheus TSDB, WAL, cấu hình, rule files, alert state hay dashboard**.
4. Hiểu retry/backoff, queue pressure, WAL retention horizon, mất samples sau gián đoạn dài, selective forwarding và tính tương thích giao thức.
5. Thiết kế **external_labels** và nhãn replica để không trộn series hoặc double-count khi có hai senders.
6. Xây dựng kiến trúc kết hợp **local HA + long-term remote storage + bản sao lưu được kiểm tra**, theo đúng nhu cầu RPO/RTO.
7. Diễn giải tình huống một Prometheus hỏng, receiver chậm, dashboard remote rỗng, receiver từ chối dữ liệu hoặc WAL đã bị truncate.
8. Dùng self-metrics, PromQL, lab và checklist để kiểm chứng những gì thực sự đã được bảo vệ — không đánh đồng **HTTP 2xx**, **remote backlog = 0** hay **up = 1** với một bản sao lưu đầy đủ.

## 1. Ba câu hỏi khác nhau: chuyển tiếp dữ liệu, khôi phục và HA

### 1.1. “Tôi muốn dữ liệu lịch sử ở trung tâm”

Nhu cầu: nhiều Prometheus địa phương gửi samples tới một backend chung để truy vấn dài hạn, ví dụ khi dữ liệu local retention ngắn hơn nhu cầu báo cáo.

Giải pháp có thể là **remote_write** từ từng Prometheus tới một hệ thống lưu trữ từ xa có **receiver, retention, query API, năng lực mở rộng và chính sách bảo vệ dữ liệu** riêng. Nó giải quyết luồng gửi metrics sau ingestion, không tự sao chép cả thư mục TSDB local.

### 1.2. “Tôi muốn khôi phục máy Prometheus đã hỏng”

Nhu cầu: tái tạo dữ liệu local tại một thời điểm nhất định, bảo toàn cấu hình và vận hành theo một kế hoạch khôi phục có thể kiểm thử.

Giải pháp: **snapshot/backup TSDB đúng cách**, sao lưu riêng cấu hình, rules, certificates/secrets và hạ tầng triển khai theo chính sách. Cần bản sao **ngoài node/volume bị hỏng**, backup integrity, retention, restore drill và kế hoạch xử lý phần dữ liệu mới hơn snapshot.

Chỉ có remote_write không tự cung cấp một tập file backup khôi phục trực tiếp thành một thư mục TSDB tương đương trên A.

### 1.3. “Tôi muốn cảnh báo vẫn hoạt động khi A chết”

Nhu cầu: không mất scrape/query/alerting chỉ vì một node Prometheus ngừng hoạt động.

Giải pháp HA điển hình: **A và B chạy độc lập, cùng scrape targets, cùng đánh giá rules cần thiết và gửi alerts tới một hệ thống Alertmanager HA phù hợp**. Cần hệ thống query/query-router/Grafana có failover hoặc backend có HA dedup để người dùng chuyển nguồn khi A không sẵn sàng.

**remote_write A → B** không tự biến B thành Prometheus HA tương đương A. Nếu B chỉ nhận samples, B không tự có scrape schedule, rule configuration hay alert evaluation state của A.

### 1.4. Bảng so sánh ngay từ đầu

| Thuộc tính | remote_write sang receiver | Snapshot/backup TSDB | Hai Prometheus HA độc lập |
|---|---|---|---|
| Mục tiêu chính | Chuyển samples tới hệ thống ngoài | Có điểm khôi phục dữ liệu | Giữ năng lực scrape/query/alert khi một instance hỏng |
| Đơn vị truyền | Time series samples, labels; metadata/exemplars/histograms tùy cấu hình/protocol | Tập dữ liệu TSDB tại thời điểm snapshot, sau đó sao lưu/copy | Hai chuỗi scrape/ingest/rule evaluation độc lập |
| Tự copy toàn bộ local TSDB files | **Không** | **Có thể**, bằng snapshot/backup đúng quy trình | **Không** |
| Tự copy cấu hình/rule files | **Không** | **Không**, phải backup riêng | **Không**, phải triển khai/configure cả hai |
| Tự đồng bộ WAL/snapshot giữa A và B | **Không** | Backup là điểm khôi phục, không phải continuous sync | **Không**, từng node có WAL riêng |
| Có truy vấn dữ liệu đã gửi không | Tùy receiver/query backend | Chỉ khi restore/mount vào hệ thống tương thích | Có, trên mỗi instance sống |
| Bảo đảm không mất sample khi outage dài | **Không** | Phụ thuộc tần suất/chất lượng backup | Không tuyệt đối; HA giảm rủi ro nếu cả hai còn scrape |
| Có thể truy vấn trong sự cố A | Nếu remote backend độc lập đã ingest đủ | Không tự động, cần restore trước | Có thể qua B nếu B độc lập sống và routing đã chuẩn bị |
| Alerting vẫn hoạt động khi A chết | **Không tự động** | **Không tự động** | Có thể, nếu B evaluate rules và Alertmanager được thiết kế HA |
| Có bản sao phục hồi ngoài node bị hỏng | Chỉ nếu remote backend có durability phù hợp | Có khi backup thực sự ở nơi độc lập | B có dữ liệu scrape riêng, không phải full backup A |
| Loại mất dữ liệu đặc trưng | Backlog/WAL truncate, write relabel drop, receiver reject | Khoảng sau lần snapshot, bản backup lỗi hoặc không đủ file | Khoảng cả hai scrape cùng thất bại, divergence labels |

**Một giải pháp bảo vệ dữ liệu tốt thường kết hợp nhiều cột**, không chọn một cột rồi tuyên bố đã giải quyết tất cả mục tiêu.

### 1.5. Sơ đồ ba con đường

~~~mermaid
flowchart TB
  Targets["Targets / Exporters"] --> A["Prometheus A: scrape + rules + TSDB A"]
  Targets --> B["Prometheus B: scrape + rules + TSDB B"]
  A -->|"remote_write samples"| RW["Remote receiver / long-term metrics backend"]
  B -->|"remote_write samples"| RW
  A -->|"TSDB snapshot, copy offsite"| Backup["Backup repository và restore drill"]
  B -->|"TSDB snapshot, copy offsite (nếu cần)"| Backup
  A --> Alerts["Alertmanager HA"]
  B --> Alerts
  RW --> Query["Grafana / query frontend + HA dedup khi hỗ trợ"]
  A -. "Local query/failover" .-> Query
  B -. "Local query/failover" .-> Query
~~~

Các mũi tên **remote_write** chỉ biểu diễn chuyển samples theo thời gian, không phải streaming đồng bộ block/WAL hay replicate file system hai chiều.

### 1.6. Những mệnh đề cần phân loại

- “Receiver có cùng metrics với A đến một thời điểm gần đây” → **có thể đúng**, cần kiểm tra completeness/lag/labels.
- “Receiver có toàn bộ local TSDB blocks, WAL, head và cấu hình của A” → **không suy ra từ remote_write**.
- “B tự scrape và alert khi A chết” → **chỉ đúng nếu B được triển khai để làm điều đó**.
- “A chết nhưng remote backend còn truy vấn lịch sử đã nhận” → **có thể đúng**, tùy availability/durability của backend.
- “Cấu hình remote_write làm A không thể mất dữ liệu” → **sai**; sender và receiver vẫn có failure windows.
- “Tôi có backup” → phải chứng minh bằng **artifact backup, checksum/validation, bản sao tách failure domain và một lần restore kiểm chứng**.

## 2. Local TSDB, head và WAL không phải một hàng đợi sao lưu vô hạn

### 2.1. Đường nhập một sample vào Prometheus

~~~mermaid
flowchart LR
  E["Exporter /metrics"] --> S["Scrape + relabel / parse"]
  S --> WAL["Local WAL + TSDB head"]
  WAL --> BL["TSDB compacted blocks"]
  WAL --> RE["Remote write WAL reader"]
  RE --> Q["Queue shards + retry"]
  Q --> R["Remote receiver"]
~~~

Luồng WAL/TSDB và luồng remote_write cùng bắt nguồn từ hoạt động ingest, nhưng **remote receiver không được gửi bản sao byte-for-byte của WAL hoặc block**.

### 2.2. Cấu trúc local TSDB khái quát

Thư mục data local có thể có:

~~~text
data/
  01...ULID-block/
    chunks/
    index
    meta.json
    tombstones
  chunks_head/
  wal/
  wbl/               # nếu có trong phiên bản/loại dữ liệu tương ứng
  snapshots/         # khi dùng TSDB snapshot API
~~~

- **Head** chứa dữ liệu đang ingest và được bảo vệ qua WAL.
- **WAL** cho phép phục hồi head sau restart/crash trong phạm vi còn giữ dữ liệu.
- **Blocks** chứa dữ liệu đã compact theo các khoảng thời gian.
- **Index/tombstones** là một phần của cấu trúc TSDB phục vụ tra cứu/xóa.
- **Snapshots** tạo điểm dữ liệu để backup/copy.

Một receiver remote_write nhận các mẫu đã được gửi và lưu theo định dạng riêng của nó; nó **không sao chép cấu trúc thư mục này** của sender.

### 2.3. Vì sao WAL không phải bản backup dài hạn?

WAL chủ yếu bảo vệ hoạt động ingest gần đây và là nguồn để remote_write reader đi theo dòng samples mới. Prometheus compact/rotate/checkpoint WAL theo hoạt động TSDB; những dữ liệu đã đi vào blocks **không đồng nghĩa còn tồn tại ở WAL để gửi lại tùy ý nhiều tuần sau**.

Tài liệu remote write tuning mô tả trường hợp receiver bị mất kết nối quá khoảng **hai giờ**: dữ liệu chưa gửi có thể bị mất sau WAL compaction/truncation. Đây là **đặc điểm vận hành cần lập kế hoạch**, không phải cam kết chính xác một điểm cắt dữ liệu 7.200 giây cho mọi workload, mọi phiên bản và mọi agent.

### 2.4. Local retention không kéo dài độ bền hàng đợi remote_write

Ví dụ:

~~~text
Local TSDB retention: 30 ngày
Remote receiver outage: 6 giờ
Remote write WAL replay horizon: hữu hạn, khoảng vài giờ theo tài liệu
~~~

Không được suy ra rằng “Prometheus vẫn có 30 ngày raw data, khi receiver hồi phục remote_write chắc chắn gửi bù 6 giờ đã mất”. Local TSDB giữ dữ liệu để query local, nhưng **remote_write thông thường không tự quét lại các blocks 30 ngày để backfill mọi lỗ hổng**.

Nếu cần lấp gap lịch sử, phải có quy trình backfill/import được backend hỗ trợ, xác minh timestamps, labels, duplicate handling và phạm vi dữ liệu; không mặc định remote_write sẽ tự làm.

### 2.5. Trạng thái dữ liệu ở hai tầng có thể khác nhau

Tại T:

~~~text
A local query:    sample {instance="api-a"} tại 12:00:00
Remote query:     sample mới nhất tại 11:58:30
Remote queue:     pending hoặc behind
~~~

Đây có thể là **remote ingestion lag**. Local A vẫn có dữ liệu mới trong TSDB, nhưng remote backend chưa nhận đến cùng mốc.

Ngược lại, khi A bị xóa local blocks do retention, remote backend có thể vẫn giữ dữ liệu lịch sử lâu hơn. Điều đó giúp báo cáo dài hạn nhưng **không tạo một snapshot khôi phục trực tiếp TSDB local A**.

### 2.6. Compaction và retention có phạm vi khác nhau

- **Local retention** quyết định local blocks giữ bao lâu hoặc đến giới hạn dung lượng.
- **Remote backend retention** do backend quản lý độc lập.
- **Remote_write queue/WAL horizon** quyết định có thể retry dữ liệu chưa gửi trong bao lâu.
- **Backup retention** quyết định có thể phục hồi dữ liệu từ những thời điểm snapshot nào.

Bốn hạn mức này không nên gộp thành một biến “retention=30d” trên sơ đồ vận hành.

## 3. remote_write thật sự làm gì và không làm gì?

### 3.1. Dòng gửi samples

Prometheus **scrape** targets bằng pull model, xử lý labels và đưa samples vào local TSDB/WAL. Khi cấu hình **remote_write**, mỗi destination có **WAL reader, queue shards, batching và HTTP sender** riêng để chuyển dữ liệu đã ingest đi xa.

~~~mermaid
flowchart LR
  T["Scrape targets"] --> P["Prometheus local TSDB + WAL"]
  P --> F["external_labels và write_relabel_configs"]
  F --> W["WAL reader / per-destination queue"]
  W --> A["Shard 1"]
  W --> B["Shard 2"]
  W --> C["Shard n"]
  A --> R["Receiver HTTP remote write"]
  B --> R
  C --> R
~~~

Thứ tự đơn giản này diễn giải điều quan trọng: **external_labels có hiệu lực trong giao tiếp bên ngoài, còn write_relabel_configs lọc/chỉnh trước khi gửi**. Không dùng sơ đồ để suy đoán từng hàm nội bộ luôn chạy đúng một thứ tự code ở mọi version.

### 3.2. Remote write chuyển loại dữ liệu nào?

Tối thiểu là **samples với timestamps, values và label sets**. Tùy phiên bản/giao thức/cấu hình có thể gửi **metric metadata, exemplars và native histograms**. Remote Write 2.0 cải thiện hỗ trợ metadata, start/created timestamps và native histograms, nhưng cần tương thích sender/receiver.

**Không tự đi kèm**: scrape targets inventory đúng nghĩa, cấu hình Prometheus YAML, rule files, Alertmanager routing/silences, Grafana dashboards, notification state, TSDB block files, WAL segments, SSH/TLS secrets hoặc hệ thống triển khai.

### 3.3. Nó không phải protocol đồng bộ storage hai chiều

Một sender A và receiver R không thiết lập quan hệ “A là primary, B là standby có block TSDB copy hoàn toàn”. Giao thức remote write được thiết kế để **đẩy các batches theo thời gian**; không có cơ chế built-in để:

- Đồng bộ tất cả files của TSDB theo block generation/compaction.
- Đồng bộ hai chiều các thay đổi TSDB khi hai node hoạt động.
- Đồng bộ configs/rules/alerts giữa hai Prometheus.
- Đảm bảo một target chỉ bị scrape đúng một lần giữa các nodes.
- Tự phục hồi tất cả gaps vượt hạn backlog.
- Tự chuyển Grafana/alerting sang receiver khi A chết.

Do đó, gọi remote_write là “replication của metrics samples” trong kiến trúc dữ liệu có thể chấp nhận như một cách diễn đạt **data propagation**, nhưng không được nâng nó thành **full-state database replication hay HA Prometheus failover**.

### 3.4. Remote write không phải remote read

| Thành phần | Hướng | Dùng khi |
|---|---|---|
| **remote_write** | Prometheus sender → receiver | Gửi samples để storage backend giữ |
| **remote_read** | Prometheus query → remote read endpoint | Đọc samples từ remote qua giao thức khác |
| **/api/v1/query** | HTTP client → query engine | Chạy PromQL trên backend có API query |
| **/api/v1/write** | Receiver hỗ trợ → nhận remote write | Endpoint nhận samples, không phải read/query |
| **/api/v1/admin/tsdb/snapshot** | Client admin → local Prometheus | Tạo snapshot TSDB để backup |

**Remote write không tự làm local Prometheus đọc lại remote backend**. Muốn query ở nơi chứa data cần cấu hình datasource/backend/query API phù hợp; remote_read nếu sử dụng có hành vi/cấu hình riêng và không phải lệnh restore TSDB.

### 3.5. Sender có thể gửi tới nhiều destinations nhưng không phải quorum write

~~~yaml
remote_write:
  - url: "https://metrics-primary.example.net/api/v1/push"
    name: "primary"
  - url: "https://metrics-secondary.example.net/api/v1/push"
    name: "secondary"
~~~

Đây là **YAML minh họa topology**, không cam kết hai URLs thuộc cùng loại backend hoặc chính xác path của nhà cung cấp. Mỗi destination có queue/retry riêng; một destination healthy không chứng minh destination kia đã nhận đủ dữ liệu.

Prometheus không biến hai endpoints thành một giao dịch distributed database với commit quorum hai phía. Cần kiểm tra lag/failures và retention của từng remote, cùng chính sách duplicate/cost.

### 3.6. Có thể lọc bỏ một phần dữ liệu trước khi gửi

~~~yaml
remote_write:
  - url: "https://metrics.example.net/api/v1/write"
    name: "central"
    write_relabel_configs:
      - source_labels: [environment]
        regex: production
        action: keep
~~~

Đây là cấu hình **chỉ gửi series có environment=production** (sau external labels), trong phạm vi các series có nhãn đó.

Hệ quả: receiver **không có staging** chỉ vì nó được gọi là “bản sao metric đầy đủ”. Nếu muốn một bản backup toàn bộ local TSDB, dùng remote_write với **write_relabel_configs** lọc production không đáp ứng tiêu chí đó.

### 3.7. Dữ liệu cũ trước khi bật remote_write

Giả sử A đã thu thập 30 ngày, sau đó hôm nay mới thêm remote_write.

~~~text
A trước hôm nay: local TSDB có 30 ngày
A sau khi bật: remote_write theo luồng WAL đang được đọc
Remote backend: không tự xuất hiện đầy đủ 30 ngày quá khứ
~~~

Không tự kết luận remote backend được “clone 30 ngày lịch sử” chỉ từ việc cấu hình remote_write thành công. Việc backfill lịch sử phải được thiết kế riêng và kiểm thử với backend đích.

### 3.8. Receiver chịu trách nhiệm gì?

Endpoint nhận samples chịu trách nhiệm **xác thực, giới hạn tenant, xử lý duplicates/out-of-order, retention và lưu trữ** theo hợp đồng của chính backend.

Khi Prometheus nhận remote write qua flag **--web.enable-remote-write-receiver**, endpoint **/api/v1/write** có thể nhận samples. Tuy nhiên tài liệu Prometheus cảnh báo đó **không phải cách ingest hiệu quả để thay hẳn scrape**, đặc biệt ở quy mô lớn. Không coi “Prometheus B có endpoint /write” là bằng chứng B đã trở thành một dịch vụ remote storage HA/long-term chuyên dụng.

### 3.9. Một số nhầm lẫn thường thấy

- **A query local được, R query rỗng:** có thể do write relabel, lag, target/labels, auth hoặc receiver reject; không suy A hỏng.
- **R query được lịch sử, A local mất do retention:** remote giúp giữ lịch sử nhưng chưa chắc backup cấu hình/TSDB.
- **R có metrics giống A, A chết:** R vẫn có thể phục vụ history; không tự chuyển sang scrape/alert.
- **A và B đều remote_write cùng dữ liệu:** cần dedup/replica labels; không có nghĩa hai local TSDB được đồng bộ.
- **B có các samples do A push tới:** không có nghĩa B đã tạo rules/alert state tương đương A.


## 4. WAL, remote-write queue và giới hạn gửi bù

### 4.1. Một remote endpoint có một hàng đợi riêng

~~~text
Prometheus local WAL
  |
  v
Remote-write WAL reader
  +--> shard queue 1 --> HTTP batch --> Receiver
  +--> shard queue 2 --> HTTP batch --> Receiver
  +--> shard queue N --> HTTP batch --> Receiver
~~~

Prometheus đọc samples từ local WAL, phân phối theo các shards, gửi batches tới receiver, và retry/backoff khi gặp lỗi có thể khắc phục. Số shards được điều chỉnh dựa trên nhu cầu; mỗi destination có queue riêng.

Đây là **pipeline truyền samples**, không phải một bản sao byte-for-byte của local TSDB hoặc một hàng đợi được lưu vô thời hạn. Dữ liệu chưa gửi vẫn phụ thuộc WAL horizon và khả năng xử lý backlog.

### 4.2. Các trạng thái khác nhau của cùng một sample

~~~text
SCRAPED -> INGESTED_LOCAL -> WAL_AVAILABLE
  -> READ_FOR_REMOTE -> QUEUED -> HTTP_SENT
  -> HTTP_ACCEPTED -> RECEIVER_INGESTED
  -> RECEIVER_QUERYABLE/DURABLE (tùy backend)
~~~

Một sample **đã scrape** không có nghĩa nó đã vào remote; **HTTP gửi thành công** không đồng nghĩa backend đã đảm bảo mọi thuộc tính truy vấn, replication và retention mà đội vận hành mong muốn.

### 4.3. Retry và permanent errors

| Trạng thái | Hành vi thông thường | Ý nghĩa vận hành |
|---|---|---|
| **HTTP 2xx** | Xem request thành công theo giao thức | Kiểm tra durability/visibility của receiver riêng |
| **HTTP 5xx** | Retry với backoff | Receiver lỗi tạm thời, backlog có thể tăng |
| **HTTP 429** | Retry tùy cấu hình/giao thức sender | Receiver quá tải; xem policy Retry-After và throttling |
| **HTTP 4xx khác 429** | Thường không retry | Sai auth/schema/tenant; samples có thể bị loại |
| **Timeout/TLS/network** | Retry phù hợp triển khai | Có nguy cơ backlog, không nên retry dồn dập |

**Không nói mọi lỗi đều được retry cho đến khi thành công.** Ví dụ token sai khiến receiver trả HTTP 401: dù local TSDB còn dữ liệu, WAL có thể không giữ chúng mãi để gửi lại sau khi sửa token.

### 4.4. Timeline receiver gián đoạn ngắn

Giả sử receiver dừng 30 phút:

~~~text
12:00  Receiver unreachable
12:01  Sender retry, queue pending tăng
12:20  Highest sent timestamp vẫn quanh 12:00
12:30  Receiver phục hồi
12:35  Remote write tiếp tục gửi cả mẫu mới và tồn đọng
12:45  Backlog có thể giảm hết nếu receiver đủ capacity
~~~

Nếu những WAL records cần thiết còn tồn tại và receiver xử lý đủ nhanh, samples bị trễ **có thể được gửi bù**. Nhưng receiver phục hồi lúc 12:30 không đồng nghĩa mọi samples đã query được ngay 12:30; phải đo thời gian **catch-up** và sự đầy đủ của dữ liệu nhận.

### 4.5. Timeline receiver gián đoạn sáu giờ

~~~text
00:00  Remote endpoint ngừng nhận
00:00–02:00 A vẫn scrape, ingest local và retry
02:00+ Local WAL có thể checkpoint/truncate các records cũ
06:00  Endpoint phục hồi
06:00+ Sender tiếp tục từ phần WAL vẫn còn, không tự đọc lại blocks
~~~

Tài liệu remote-write tuning mô tả khả năng **mất samples chưa gửi khi remote endpoint bị lỗi quá khoảng hai giờ** do WAL compaction. Đây là **giới hạn thiết kế**, không phải SLA đảm bảo giữ chính xác 7.200 giây ở mọi phiên bản/workload.

Ngay cả khi local Prometheus A vẫn giữ 30 ngày data trong TSDB blocks, remote_write thông thường **không tự hồi quét lại 30 ngày từ blocks** để lấp mọi gap. Cần backfill/import có kiểm soát và chỉ khi backend hỗ trợ.

### 4.6. Có thể mất dữ liệu ngay khi receiver vẫn online

- **write_relabel_configs** cố ý loại một phần series.
- Receiver reject vì auth, tenant/quota, schema, out-of-order/duplicate timestamps.
- Sender có **sample_age_limit** khiến samples quá cũ không được gửi.
- Sender disk full, WAL corruption, nhiều series churn khiến sender chậm.
- Receiver có retention nhỏ, compaction hoặc downsampling theo chính sách riêng.
- Target đã không scrape thành công; không có raw sample để gửi.
- Remote backend ingest/chỉ mục bất đồng bộ nên query thấy dữ liệu chậm.
- Sender restart/reconfig trong lúc tồn nhiều samples, hoặc đồng hồ lệch.

Một backend có retention 365 ngày **không đảm bảo từng sample trong 365 ngày đã đi tới đó đầy đủ**.

### 4.7. Tăng queue không vô hạn kéo dài thời gian giữ dữ liệu

Ví dụ minh họa:

~~~yaml
remote_write:
  - url: "https://metrics.example.net/api/v1/write"
    queue_config:
      capacity: 10000
      max_samples_per_send: 2000
      max_shards: 50
~~~

Bộ nhớ queues xấp xỉ tỷ lệ:

~~~text
number_of_shards × (capacity + max_samples_per_send)
~~~

cộng với cache **series ID → labelset**, rất đáng kể nếu cardinality/churn cao. Tăng capacity lên hàng triệu items có thể làm sender hết RAM mà **không tăng được WAL retention hay sức chứa receiver**.

### 4.8. Throughput catch-up cần vượt tốc độ ingest mới

Ví dụ:

~~~text
Samples ingest mới = 100.000/s
Backlog = 60.000.000 samples
Receiver sustainable ingest = 150.000/s
Capacity còn cho backlog = 50.000/s
Thời gian tối thiểu lý tưởng = 60.000.000/50.000 = 1.200s = 20 phút
~~~

Đây là mô hình toán học **giả định**; không tính retry, batching, WAL read, network và load thay đổi. Nếu receiver chỉ xử lý 90.000 samples/s trong khi sender tiếp tục tạo 100.000/s, backlog **không tự giảm**.

### 4.9. Nhiều destinations không tạo giao dịch đồng bộ

Hai remote_write endpoints có **queue và lỗi độc lập**. Receiver A khỏe không chứng minh receiver B nhận đủ. Cả hai vẫn phụ thuộc scrape và WAL tại cùng sender; nếu sender mất trước khi gửi mẫu, cả hai có thể cùng thiếu.

Không có commit quorum hay two-phase commit tự động giữa hai remote_write destinations.

### 4.10. Checklist điều kiện kết luận “remote đã nhận đủ”

- Xác minh targets đã được scrape và local samples hợp lệ.
- Kiểm tra external labels và write relabel rules đang áp dụng.
- Giám sát pending, lag, retry, failed, dropped theo từng endpoint.
- Xác nhận backlog đã catch up, không chỉ receiver HTTP health=200.
- Query đúng backend/tenant tại **cùng timestamps và labels**.
- Kiểm tra lỗ hổng lịch sử, retention và receiver rejection.
- Ghi rõ cách xử lý gap vượt WAL horizon và chính sách backfill.

**Pending=0 không phải chứng chỉ backup hoàn chỉnh**: có thể có samples đã bị drop hoặc bị truncate trước đó.


## 5. Sao lưu TSDB là quy trình tạo điểm khôi phục

### 5.1. Backup khác remote_write về mục tiêu

**Backup** nhằm giữ một tập dữ liệu nhất quán có thể phục hồi sau khi mất disk/node. **remote_write** nhằm chuyển các time series samples đến backend khác, thường để truy vấn tập trung hoặc giữ lịch sử dài hạn.

Một backend nhận metrics có thể rất bền vững, nhưng **giao thức remote_write không tự sinh file snapshot TSDB để lắp vào máy A**, cũng không gửi prometheus.yml, rule files, secrets, Alertmanager/Grafana configuration hay trạng thái alert.

### 5.2. Vì sao không copy nóng data directory tùy ý?

Local TSDB liên tục cập nhật head/WAL, compact blocks, index/tombstones. Copy file đang chạy không tạo điểm nhất quán và có thể dẫn tới dữ liệu thiếu/corruption khi restore.

Prometheus **khuyến nghị dùng snapshot** để backup. Việc chỉ sao chép các compacted blocks và loại **wal/, chunks_head/, wbl/** có thể giữ tính nhất quán hơn nhưng đánh đổi bằng việc **mất dữ liệu gần hiện tại chưa được compact**. Không gọi đó là backup đầy đủ đến đúng thời điểm hiện tại.

### 5.3. Snapshot Admin API

Cần bật admin API trong cấu hình khởi chạy Prometheus:

~~~text
--web.enable-admin-api
~~~

Endpoint:

~~~text
POST /api/v1/admin/tsdb/snapshot
~~~

Ví dụ dùng **trên lab có quyền**, không thực thi trong workflow viết bài:

~~~bash
curl -sS -X POST 'http://127.0.0.1:9090/api/v1/admin/tsdb/snapshot'
~~~

Response minh họa:

~~~json
{
  "status": "success",
  "data": {
    "name": "20250101T120000Z-example"
  }
}
~~~

Snapshot nằm dưới đường dẫn **storage.tsdb.path/snapshots/<name>**. Tên trên là ví dụ, không phải kết quả thật của lệnh.

**Admin API không bật mặc định và có quyền thao tác dữ liệu nhạy cảm.** Không bật public ra Internet hoặc cấp quyền cho mọi người chỉ cần xem metrics. Cần network policy, authentication/authorization, TLS và audit theo tổ chức.

### 5.4. skip_head ảnh hưởng RPO

~~~text
POST /api/v1/admin/tsdb/snapshot?skip_head=true
~~~

Với **skip_head=true**, dữ liệu còn ở head chưa compact có thể bị bỏ qua. Local query có thể thấy samples mới nhất mà snapshot đã bỏ, khiến điểm khôi phục **cũ hơn thời điểm gọi snapshot**.

Nếu mục tiêu giữ dữ liệu sát thời điểm backup, cần kiểm chứng head coverage và raw timestamps sau restore. Không chỉ kiểm tra snapshot API trả status=success.

### 5.5. Snapshot nằm cùng disk không phải offsite backup

Nếu snapshot nằm cùng PVC/volume A, sự cố làm mất volume có thể phá hủy cả primary và snapshots. Sao lưu đầy đủ cần **copy snapshot ra kho độc lập failure domain**, có manifest, checksums, encryption, retention và rotation/immutability phù hợp.

Một snapshot có tên file nhưng chưa upload thành công ra nơi an toàn chỉ chứng minh **snapshot local đã tạo**, không chứng minh DR đã sẵn sàng.

### 5.6. Những thứ snapshot không tự chứa

| Hạng mục | Có trong TSDB snapshot? | Cách bảo vệ |
|---|---|---|
| TSDB data thuộc phạm vi snapshot | Có | Copy offsite và restore test |
| prometheus.yml và config scrape | Không | Backup/IaC riêng |
| Recording/alerting rule files | Không | Version control/backup riêng |
| File SD/service discovery configs | Không | Backup riêng |
| TLS/auth credentials và secrets | Không | Secret manager và backup bảo mật |
| Alertmanager routes/silences/state | Không | HA/backup Alertmanager riêng |
| Grafana dashboards/datasources | Không | Grafana provisioning/export/backup |
| Deployment manifests/PVC/DNS | Không | IaC/DR plan |
| Remote backend config và lưu trữ | Không | Chính sách bảo vệ riêng backend đó |

**Full Prometheus TSDB backup** khác **full observability platform backup**. Cần chỉ định rõ phạm vi khi ký nghiệm thu backup.

### 5.7. Quy trình backup/restore drill

1. Ghi Prometheus version, TSDB path, retention và thời điểm backup.
2. Tạo snapshot theo quyền admin đã phê duyệt; ghi có skip_head hay không.
3. Kiểm tra artifact snapshot tồn tại, copy sang nơi độc lập.
4. Lưu checksums, size, timestamps, quyền truy cập và retention.
5. Backup config, rules và manifests tương ứng bằng quy trình khác.
6. Chọn một môi trường restore **cách ly production**, có data directory sạch.
7. Dừng server restore trước khi đưa dữ liệu snapshot vào TSDB path.
8. Không trộn WAL/blocks từ các Prometheus khác nhau hoặc copy đè lên database đang được ghi.
9. Khởi động bản restore và query dữ liệu tại vài timestamps để chứng minh completeness.
10. Ghi restore duration, gaps, errors và corrective actions; lặp định kỳ.

### 5.8. RPO/RTO của snapshot

**RPO**: mức dữ liệu theo thời gian được chấp nhận mất khi thảm họa xảy ra. **RTO**: thời gian mục tiêu để khôi phục dịch vụ chức năng.

Ví dụ giả định:

~~~text
Snapshot và copy offsite mỗi 6 giờ
Last successful snapshot: 06:00
Primary volume mất: 11:50
Khoảng sau snapshot có rủi ro mất: 5 giờ 50 phút
Thời gian restore lab đo được: 45 phút
~~~

Nếu chỉ dựa vào snapshot, RPO thực tế trong sự cố có thể gần **5h50**, RTO thực tế là **45m** trong mô hình đó. **Remote-write lag 30s không tự sửa RPO của snapshot thành 30s.**

### 5.9. Nhiều loại retention không thể gộp một số

~~~text
Local TSDB retention: 15d
Remote metrics backend retention: 365d
Backup snapshots retained: 90d
Remote-write replay: bounded WAL horizon
~~~

Bốn giá trị có thể cùng đúng. Remote giữ một năm data không có nghĩa một năm ấy có thể restore trực tiếp thành TSDB local với cấu hình cũ. Backup 90 ngày không có nghĩa Prometheus query local tự đọc tất cả snapshots offsite.

### 5.10. Kiểm soát backup độc lập với remote-write

Một quy trình nên tự ghi:

~~~text
last_successful_snapshot
last_successful_offsite_copy
backup_integrity_checksum
last_successful_restore_drill
restore_duration
last_restored_sample_timestamp
~~~

Đây là **những chỉ tiêu cần thiết kế**, không phải tất cả tên self-metrics chuẩn Prometheus. Nếu snapshot/upload/restore test lỗi nhưng remote_write vẫn hoạt động, trạng thái đúng vẫn là **BACKUP_INCOMPLETE**.


## 6. Hai Prometheus HA: cùng scrape, khác local TSDB

### 6.1. Cấu hình HA thường bắt đầu từ hai scraper độc lập

Một mô hình HA có Prometheus A và B:

~~~mermaid
flowchart LR
  T["Targets / Exporters"] --> A["Prometheus A<br>scrape + rules + TSDB A"]
  T --> B["Prometheus B<br>scrape + rules + TSDB B"]
  A -->|"remote_write: replica=a"| R["Remote metrics backend"]
  B -->|"remote_write: replica=b"| R
  R --> D["Query layer: HA dedup khi hỗ trợ"]
  D --> G["Grafana"]
  A --> M["Alertmanager HA"]
  B --> M
~~~

**A và B không đồng bộ WAL/blocks cho nhau**. Chúng **tự tạo hai dòng quan sát** của cùng mục tiêu. Nhờ vậy B có thể tiếp tục thu thập khi A chết, nếu B có mạng, quyền, target discovery và resources độc lập tương đối với A.

### 6.2. Tại sao hai Prometheus cùng scrape không có dữ liệu bit-for-bit giống nhau?

Ngay cả khi A và B có cùng cấu hình:

- Thời điểm scrape có thể lệch vài giây.
- Một scrape có thể thành công ở A nhưng thất bại ở B vì network.
- Service discovery refresh có thể lệch nhau.
- Recording rules được đánh giá ở timestamps khác nhau.
- WAL/head/blocks và compaction của hai máy độc lập.
- Retention/capacity/disk failures có thể khác.
- Receiver có thể thấy remote-write lag khác cho mỗi replica.

Vì vậy **HA nghĩa có năng lực độc lập và bù rủi ro**, không phải một giao thức đồng bộ chính xác hai local TSDB.

### 6.3. Vai trò của external_labels trong remote backend

Ví dụ **Prometheus A**:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: production-vn
    replica: prometheus-a

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets:
          - "checkout-a.example.net:9100"
          - "checkout-b.example.net:9100"

remote_write:
  - name: metrics-central
    url: "https://metrics.example.net/api/v1/write"
~~~

**Prometheus B** triển khai cùng scrape targets/rules/remote backend nhưng khác external label:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: production-vn
    replica: prometheus-b

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets:
          - "checkout-a.example.net:9100"
          - "checkout-b.example.net:9100"

remote_write:
  - name: metrics-central
    url: "https://metrics.example.net/api/v1/write"
~~~

Hai cấu hình trên chỉ là ví dụ, target ports và receiver URL tùy hạ tầng thật. Để có HA đầy đủ, **rule files, Alertmanager routing, TLS/auth và deployment resources** cũng phải được triển khai trên B bằng config management/IaC riêng.

### 6.4. Ý nghĩa từng nhãn

| Nhãn | A | B | Vai trò |
|---|---|---|---|
| **cluster** | production-vn | production-vn | Xác định cùng population |
| **replica** | prometheus-a | prometheus-b | Phân biệt hai chuỗi quan sát |
| **job** | checkout | checkout | Nhãn scrape |
| **instance** | checkout-a... | checkout-a... | Target cùng loại |
| **service** | Theo metric nguồn | Theo metric nguồn | Phạm vi nghiệp vụ nếu có |

**external_labels** thường được áp dụng khi giao tiếp bên ngoài và chỉ bổ sung nếu time series chưa mang nhãn đó. Nó **không mặc nhiên có mặt trong mọi local PromQL selector**. Ví dụ local A query:

~~~promql
up{replica="prometheus-a"}
~~~

có thể rỗng vì **replica chỉ được thêm khi remote_write**, còn raw local **up** chưa có nhãn replica. Ở backend remote, label này có thể hiện diện đúng như cấu hình.

### 6.5. Cùng metric từ hai replicas không được tự cộng đôi

Giả sử hai Prometheus cùng scrape một target:

~~~text
remote: {job="checkout",instance="checkout-a",replica="prometheus-a"} 100 req/s
remote: {job="checkout",instance="checkout-a",replica="prometheus-b"} 100 req/s
~~~

Một query:

~~~promql
sum without(replica) (
  rate(http_requests_total{job="checkout"}[5m])
)
~~~

nếu input có hai Counter series tương ứng và không có HA dedup ở tầng query/ingestion có thể cho khoảng **200 req/s**, tức **double-count**.

**Bỏ replica label bằng aggregation không giống dedup**. Dedup cần chính sách chọn/hợp nhất observations đúng ngữ nghĩa và khả năng backend tương thích, không chỉ đổi grouping.

### 6.6. HA dedup là tính năng của backend/query layer, không của remote_write

Một số backend như Thanos hoặc các hệ thống nhận remote write hỗ trợ HA dedup dựa vào nhãn cluster/replica/tenant, với quy tắc riêng.

Cần xác minh:

- Backend có hỗ trợ dedup không và bật ở đâu?
- Replica label name và cluster label name có khớp cấu hình backend không?
- Tenant isolation và nhóm HA được định nghĩa thế nào?
- Query API có bật dedup cho dashboard/report không?
- Recording rules chạy **trước hay sau** dedup?
- Khi một replica chậm/missing samples, backend chọn dữ liệu nào?
- Dữ liệu lịch sử đã được ingest trước khi sửa nhãn có được dedup tương tự không?

Nếu thiếu dedup, hai streams là hai series khác nhau; cần thiết kế query rõ ràng, không tự kỳ vọng mọi phép sum cho số “đã xử lý HA”.

### 6.7. Alert dedup và metric dedup độc lập nhau

Hai Prometheus đều evaluate alert rules. Chúng có thể gửi cùng một alert đến **Alertmanager**, nơi thực hiện grouping/dedup notifications khi labels nhận diện alert tương ứng.

Nhưng A/B có **external label replica khác nhau**, nên alert labels sau external labels cũng có thể khác. Muốn hai alerts có danh tính giống nhau cho Alertmanager dedup, có thể dùng **alert_relabel_configs** để bỏ nhãn replica chỉ trong đường gửi alert:

~~~yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
  alertmanagers:
    - static_configs:
        - targets:
            - "alertmanager-a.example.net:9093"
            - "alertmanager-b.example.net:9093"
~~~

Đây là ví dụ, cần kiểm thử alert labels/dedup thật. **alert_relabel_configs** được áp dụng **sau external labels**. Bỏ replica khỏi alert không xóa replica khỏi time series remote_write, nên không làm mất khả năng backend nhận hai dòng HA.

### 6.8. Hai Prometheus cùng remote_write tới một Prometheus B

Nếu B vừa làm **receiver**, vừa scrape một số targets giống A, có thể xuất hiện:

- Samples A gửi tới B qua remote-write endpoint.
- Samples B tự scrape local.
- Hai labelsets khác nhau (replica/cluster) hoặc các collision/out-of-order tùy cấu hình.
- Hai phiên rule evaluation độc lập nếu B có rules.
- Tải ingest từ receiver tăng lên cùng với scrape local.
- Không có cơ chế tự sao chép cấu hình/rules qua remote write.

Vì vậy không coi sơ đồ A → remote_write → B là “B standby A” trừ khi đã có **thiết kế failover, dedup, storage, alerting và query** riêng.

### 6.9. Cần tránh failure domain chung

Hai Prometheus HA trên cùng một host, cùng volume hoặc cùng availability zone mất điện có thể cùng chết. Khi thiết kế, cân nhắc:

- Node/zone khác nhau, có kế hoạch khi mất cluster.
- Service discovery và DNS đủ độc lập.
- Resource requests/limits, storage và retention có headroom.
- Alertmanager và Grafana/query path có dự phòng.
- Kết nối receiver đi qua các tuyến đủ tin cậy.
- Configuration/rules được quản lý nhất quán qua IaC.
- Monitoring chính hệ thống monitoring từ một đường ngoài băng khi cần.

HA chỉ có ý nghĩa khi đã chỉ rõ những failure scenarios mà kiến trúc thật sự chịu được.

### 6.10. Local query failover không tự xảy ra

Nếu Grafana datasource chỉ trỏ:

~~~text
http://prometheus-a:9090
~~~

thì A chết có thể làm dashboard mất dữ liệu dù B vẫn scrape khỏe. Phải thiết kế **routing/failover hoặc query backend** độc lập. Một load balancer đơn giản có thể chuyển query sang B nhưng không bảo đảm mọi mốc lịch sử/labels giống A và không tự dedup data tập trung.

HA cần được kiểm thử end-to-end từ **target → scrape B → query → alert → notification**, không chỉ thấy process B đang chạy.

## 7. Những công nghệ thường bị nhầm với đồng bộ Prometheus

### 7.1. Remote read không phục hồi TSDB

**remote_read** cho Prometheus truy vấn raw samples qua remote read endpoint. Nó là **read protocol**, không phải lệnh copy remote blocks/WAL trở lại local disk.

Một Prometheus có remote_read có thể query thêm dữ liệu ở backend ngoài tùy cấu hình, nhưng:

- Không tự khôi phục dữ liệu local đã mất.
- Không đồng bộ scrape schedules/rules với một instance khác.
- Có thể phụ thuộc network/latency và required matchers.
- Xử lý **external_labels** trong remote read có quy tắc riêng.
- Không phải lựa chọn tương đương một backup/restore offline.

### 7.2. Federation là scrape dữ liệu qua một endpoint khác

Prometheus Federation thông thường dùng:

~~~text
/federate
~~~

để một Prometheus **scrape một tập series chọn lọc** từ Prometheus khác. Federation có thể tổng hợp dữ liệu theo tầng, nhưng không copy toàn bộ TSDB/WAL và không tự bảo đảm RPO/RTO như backup. Cần chọn **match[]** và giữ nhãn thích hợp; nguồn A chết thì federation từ A cũng dừng nếu không có nguồn thay thế.

### 7.3. Agent mode khác server mode

**Prometheus Agent Mode** dành cho scrape và remote_write:

- Vẫn dùng scrape/service discovery/relabeling để thu thập metrics.
- Tối ưu WAL buffer phục vụ gửi.
- Không cung cấp local querying/alerting/rule evaluations như server mode.
- Chỉ giữ data đệm tạm thời theo giới hạn, không phải TSDB retention dài hạn.
- Phụ thuộc remote backend để query metrics sau khi gửi.

Không dùng agent mode làm một máy “standby Prometheus” có local query/alerts nếu chưa có các thành phần khác chịu trách nhiệm. Agent mode có thể phù hợp hệ thống tập trung, nhưng **không phải full backup hay local HA**.

### 7.4. Object storage block shipping khác remote_write

Một số hệ thống như Thanos sử dụng các thành phần đưa **TSDB blocks** vào object storage và query/dedup qua dịch vụ riêng. Đây là **một kiến trúc lưu trữ/thu thập khác** với việc Prometheus remote_write gửi samples theo WAL.

Nếu sử dụng block shipping, phải xét độ trễ giữa block compaction/upload, retention, sidecar và query layer; không tự đồng nhất tính chất RPO/RTO với remote_write. Việc block shipping cũng không tự sao lưu cấu hình/rules/Alertmanager.

### 7.5. Replica của backend không phải replica của Prometheus scraper

Một remote backend có 3 storage replicas có thể bảo vệ **những samples nó đã nhận** tốt hơn. Nhưng nếu Prometheus sender duy nhất chết trước khi scrape một target, ba replicas đó đều không tự tạo được sample chưa từng được thu thập.

Ngược lại, hai Prometheus scrapers HA giúp tăng khả năng có samples khi một scraper chết, nhưng nếu chỉ có một backend remote không được bảo vệ, backend đó vẫn là failure domain. **Hai lớp HA giải quyết hai rủi ro khác nhau**.

### 7.6. Ranh giới của hệ thống hai chiều

Không có cấu hình đơn giản nào kiểu:

~~~yaml
remote_write:
  - url: "http://prometheus-b:9090/api/v1/write"
remote_read:
  - url: "http://prometheus-b:9090/api/v1/read"
~~~

tự biến A và B thành một database phân tán đồng bộ hai chiều có consensus, block replication và failover rules. Remote read/write là interfaces truyền/đọc samples, không phải một protocol quản lý cluster TSDB với chính sách nhất quán và leader election.

Cần mô tả rõ bên nào sở hữu scrape, labels, rules, query, retention, durable storage và backup.


## 8. Giám sát remote-write pipeline bằng self-metrics

### 8.1. Không chỉ theo dõi HTTP 200 của receiver

Receiver trả healthy không có nghĩa tất cả senders đã gửi đủ mọi sample. Cần xem **pending backlog, highest sent timestamp, retries, permanent failures, dropped samples, shards và ingest throughput** theo từng destination.

Các tên self-metrics bên dưới phổ biến ở Prometheus hiện hành, nhưng phiên bản/backend có thể đổi tên hoặc labels. Xác minh trên endpoint **/metrics** của sender trước khi copy alert expression.

### 8.2. Metrics quan trọng

| Metric | Ý nghĩa | Giới hạn diễn giải |
|---|---|---|
| **prometheus_remote_storage_samples_pending** | Samples chờ trong queue shards | Không phải toàn bộ WAL chưa được đọc |
| **prometheus_remote_storage_samples_total** | Samples đã gửi thành công | Không chứng minh mọi raw series đã được gửi |
| **prometheus_remote_storage_samples_in_total** | Samples nhận vào remote-write pipeline | Chịu ảnh hưởng của lọc và phiên bản |
| **prometheus_remote_storage_samples_failed_total** | Samples gửi lỗi không hồi phục | Dùng tăng counter để cảnh báo |
| **prometheus_remote_storage_samples_dropped_total** | Samples bị drop trong remote-write pipeline | Điều tra WAL/unknown reference |
| **prometheus_remote_storage_samples_retried_total** hoặc alias phiên bản | Samples phải retry | Lỗi tạm thời, không nhất thiết mất |
| **prometheus_remote_storage_queue_highest_timestamp_seconds** | Timestamp lớn nhất vào queue | Có thể 0 khi chưa từng có samples |
| **prometheus_remote_storage_queue_highest_sent_timestamp_seconds** | Timestamp lớn nhất gửi thành công | Không khẳng định đã queryable ở receiver |
| **prometheus_remote_storage_shards** | Shards đang chạy | Đo concurrency |
| **prometheus_remote_storage_shards_desired** | Shards mong muốn để theo kịp | So với shards_max |
| **prometheus_remote_storage_sent_batch_duration_seconds** | Histogram latency gửi batch | Cần dùng rate/quantile hợp lệ |

Một số versions có tên **retried_samples_total** thay cho **samples_retried_total**. Nếu metric không tồn tại, trước tiên xác minh phiên bản, không mặc định phép so với 0 là tình trạng khỏe.

### 8.3. Pending backlog

~~~promql
prometheus_remote_storage_samples_pending
~~~

Nếu tăng liên tục, có thể receiver chậm, lỗi auth/429/5xx, network, queue shard bị kẹt hoặc CPU/RAM sender quá tải.

**pending=0 không phải bằng chứng dữ liệu lịch sử đầy đủ**. Samples có thể đã bị drop, relabel hoặc mất vì WAL truncate trước đó.

### 8.4. So timestamps trong queue

~~~promql
prometheus_remote_storage_queue_highest_timestamp_seconds
-
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

Một giá trị dương lớn cho biết mẫu mới nhất đã queue có timestamp đi trước mốc gửi thành công. Đây là **độ trễ theo timestamp samples**, không phải RPO backup và không tự đo receiver durability.

Khi chưa từng có samples, gauges có thể bằng 0; khi scrape dừng hẳn, cả hai mốc có thể đứng yên. Nên bổ sung kiểm tra nguồn metric/target inventory để tránh diễn giải sai tình huống không có input.

### 8.5. Failed và dropped cần cảnh báo khác retry

~~~promql
increase(prometheus_remote_storage_samples_failed_total[15m])
~~~

~~~promql
increase(prometheus_remote_storage_samples_dropped_total[15m])
~~~

Đây là counters của những vấn đề **không tự khôi phục qua retry thông thường**. Một đợt retries ngắn có thể thành công sau đó; cần kết hợp **pending, lag, sent throughput và failure trend**, không chỉ alert trên bất kỳ retry nào.

### 8.6. Throughput theo destination

~~~promql
rate(prometheus_remote_storage_samples_total[5m])
~~~

Một endpoint có samples sent rate giảm gần 0 trong khi local ingest vẫn nhiều là tín hiệu cần kiểm tra. Không cộng throughput của hai remote destinations rồi gọi thành **số raw samples duy nhất từ targets**; có thể cùng samples được gửi đến hai nơi.

### 8.7. Alerts minh họa trên lab

~~~yaml
groups:
  - name: remote-write-health
    rules:
      - alert: PrometheusRemoteWriteQueueGrowing
        expr: |
          prometheus_remote_storage_samples_pending > 50000
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Remote write pending cao"
      - alert: PrometheusRemoteWritePermanentFailures
        expr: |
          increase(prometheus_remote_storage_samples_failed_total[5m]) > 0
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Remote write có samples lỗi không hồi phục"
~~~

**Các ngưỡng chỉ minh họa**, cần hiệu chỉnh theo sample rate, buffer, lag budget và remote name. Nếu Prometheus A chết, self-metrics A cũng có thể ngừng xuất hiện; B hoặc một hệ thống ngoài cần giám sát A để phát hiện mất nguồn độc lập.

### 8.8. Kiểm tra end-to-end data completeness

Một tiêu chí tốt phải vượt qua self-metrics:

1. Local A đã scrape sample tại T.
2. Sender đã qua write relabel và external labels.
3. Queue không còn lỗ hổng mất sample.
4. Receiver đã ingest và truy vấn được sample với labelset đúng.
5. HA dedup không làm double count.
6. Retention/durability của backend đã được kiểm tra.
7. Nếu sample bị thiếu, runbook biết phân loại scrape/missing/WAL/receiver.

Không dựa trên một chỉ số duy nhất để tuyên bố hệ thống có full backup hoặc không thể mất dữ liệu.


## 9. Tình huống sự cố: phân biệt phần nào vẫn hoạt động

### 9.1. A chết nhưng B còn sống và tự scrape

Giả sử:

~~~text
A = Prometheus replica a
B = Prometheus replica b, cùng scrape targets và rules
R = remote backend nhận cả A và B
AM = Alertmanager HA
~~~

Khi A chết:

- A dừng scrape; dữ liệu WAL/head A chưa bảo vệ có thể mất nếu disk A hỏng.
- **B vẫn scrape độc lập**, nếu network/discovery/CPU của B khỏe.
- B tiếp tục gửi samples đến R nếu R đang hoạt động.
- Query layer có HA dedup có thể dùng samples từ B.
- B có thể tiếp tục evaluate rules/alerts nếu cấu hình đã được triển khai.
- Alertmanager có thể tiếp tục gửi notifications.
- **Local TSDB A không tự được khôi phục từ B**.

Muốn phục hồi lịch sử của A, cần snapshot backup hoặc quy trình data migration phù hợp; không dùng remote_write như lệnh copy blocks.

### 9.2. A chết và chỉ có A remote_write sang receiver R

Không có B scraper độc lập thì:

- R có thể tiếp tục **query lịch sử đã ingest**.
- R không tự thu thập samples mới từ exporter.
- Rule evaluations chỉ chạy trên A có thể dừng.
- Những samples cuối chỉ trong WAL A chưa gửi có thể mất.
- Grafana cần có datasource tới R để xem lịch sử; nếu chỉ trỏ A, có thể mất query.
- Phục hồi đầy đủ A cần config/rules/deployment/backups riêng.

Đây là ranh giới giữa **lưu dữ liệu ở xa** và **high availability thu thập metrics**.

### 9.3. Receiver R gián đoạn 30 phút

Nếu local A/B vẫn scrape, WAL còn đủ và R có đủ throughput catch-up, gửi bù có thể khép gap. Nhưng:

- Phải chờ queue drain.
- Phải xác minh sample timestamps trong R.
- RTO của remote query backend là vấn đề của R.
- Local query/alerts A/B có thể tiếp tục, nếu chạy server mode.
- Một receiver HTTP 200 sau phục hồi chưa chứng minh remote history đã đầy đủ.

### 9.4. Receiver R gián đoạn sáu giờ

Ví dụ:

~~~text
00:00–06:00: R không nhận dữ liệu
Local A: có thể giữ toàn bộ dữ liệu trong TSDB
Local B: có thể giữ observations độc lập
Remote R: có thể thiếu đoạn do WAL truncate
06:00+: sender gửi phần còn trong WAL nếu có
~~~

Không thể khẳng định R tự được backfill toàn bộ vì local TSDB còn data. Cần xem quy trình backfill/import riêng của backend, duplicate handling, remote labels và time range.

### 9.5. Mất hoàn toàn disk A

Nếu snapshot chỉ ở cùng disk, snapshot cũng có thể mất. Nếu đã copy offsite, có thể restore dữ liệu tới điểm snapshot đã chứng minh.

B scraper có thể tiếp tục cung cấp metrics trong thời gian khôi phục, và R có thể giữ samples đã nhận. Nhưng **tập samples B scrape, data R nhận và snapshot A không tự ghép thành một local TSDB nhất quán** nếu chưa có công cụ/migration procedure phù hợp.

### 9.6. Receiver trả 2xx nhưng Grafana không thấy metric

Các nguyên nhân thường gặp:

- write_relabel_configs đã drop metric hoặc environment.
- Grafana query sai tenant/backend/cluster/replica labels.
- R chưa index hoặc ingest xong.
- Chưa bật remote_write tại thời điểm dữ liệu lịch sử được tạo.
- Receiver không hỗ trợ message format hoặc native histograms đúng cách.
- Remote retention đã loại phần dữ liệu cũ.
- Sender bị mất một số samples do permanent failures.
- Một recording rule metric chưa từng tồn tại.

Kiểm tra labels, timestamps, receiver errors, backlog và raw data trước khi kết luận metric ứng dụng không tồn tại.

### 9.7. Alerts trùng dù remote dedup đúng

Metric dedup là cơ chế của remote query/backend. Nếu alerts A/B đi tới Alertmanager với **replica external label khác nhau**, Alertmanager có thể xem là hai alert identities. Cần **alert_relabel_configs** để thống nhất labels trước khi gửi và xác minh cấu hình grouping/dedup.

Việc remote metrics đã dedup **không tự ảnh hưởng alert labels**.

### 9.8. Remote aggregate gần gấp đôi requests

A/B đều scrape cùng targets và remote_write cùng Counter. Query layer chưa dedup:

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

có thể cộng cả hai replicas. Thêm **without(replica)** vào sum vẫn cộng cả hai sample sets, không giải quyết. Phải cấu hình đúng chức năng HA dedup/replica tracking của backend hoặc viết query phù hợp trường hợp không có dedup với ý nghĩa rõ.

### 9.9. Cấu hình auth remote_write bị sai nhiều giờ

Receiver trả 401/403, sender không thể gửi. Nếu operator sửa token sau sáu giờ, chỉ phần WAL còn tồn tại có thể được gửi bù theo cơ chế bình thường. Dữ liệu đã bị bỏ hoặc WAL truncate cần điều tra gap/backfill; không ghi “khôi phục thành công” chỉ vì retry error rate giảm về 0.

### 9.10. Một matrix đánh giá kết quả sự cố

| Tình huống | Local query | Remote history | Scrape liên tục | Snapshot restore |
|---|---|---|---|---|
| R tạm ngừng, A/B khỏe | Có trên A/B | Có thể tạm cũ/thiếu | Có trên A/B | Không liên quan trực tiếp |
| A chết, B khỏe | Có trên B | Có thể tiếp tục qua B | Có qua B | Cần nếu muốn khôi phục TSDB A |
| A chết, không có B | Không trên A | Có phần đã ingest | Không nếu không có scraper khác | Cần để phục hồi A |
| Disk A mất, backup offsite có | Không trên A ban đầu | Tùy R | B nếu có | Có, đến thời điểm backup |
| Hai sender cùng chết | Không có samples mới | Chỉ lịch sử đã nhận | Không | Backup không tự scrape |
| Receiver nhận dữ liệu sai tenant | Local có thể đúng | Query tenant đích sai | Có | Không sửa lỗi tenant |

### 9.11. Sáu câu hỏi khi đóng incident

1. Có **scrape/ingest** sample ở nguồn tại T không?
2. Sender có **gửi thành công** mẫu tới endpoint cụ thể không?
3. Receiver có **ingest/query được** đúng nhãn và thời điểm không?
4. Có **HA scraper thực sự độc lập** còn hoạt động không?
5. **Rules/Alertmanager/Grafana** có failover đúng không?
6. Có **snapshot offsite đã restore-test** và đáp ứng RPO/RTO không?

Nếu không trả lời được một trong sáu, chưa nên tuyên bố “remote_write đã cung cấp backup đầy đủ và HA”.


## 10. Cấu hình remote_write an toàn và tương thích giao thức

### 10.1. Cấu hình cơ bản có nhãn và queue minh bạch

Một cấu hình minh họa cho sender **không phải tài liệu production copy-paste**:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  external_labels:
    cluster: production-vn
    replica: prometheus-a

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets:
          - "checkout-a.example.net:9100"

remote_write:
  - name: central-metrics
    url: "https://metrics.example.net/api/v1/write"
    remote_timeout: 30s
    queue_config:
      min_shards: 1
      max_shards: 20
      capacity: 10000
      max_samples_per_send: 2000
      batch_send_deadline: 5s
      min_backoff: 30ms
      max_backoff: 5s
~~~

**Các giá trị chỉ để đọc hiểu**. Endpoint API path thuộc receiver cụ thể; một số nhà cung cấp dùng **/api/v1/push** hoặc path khác. Cấu hình TLS/auth/tenant headers phải được triển khai theo tài liệu backend. Không đặt token plaintext vào repo bài học.

### 10.2. Các tham số queue phục vụ mục tiêu khác nhau

| Tham số | Tác dụng | Rủi ro nếu tăng vô hạn |
|---|---|---|
| **capacity** | Bộ đệm mẫu trong mỗi shard | Dùng RAM cao, không tăng WAL horizon |
| **max_samples_per_send** | Số samples tối đa mỗi batch | Batch quá lớn có thể gây receiver reject/latency |
| **min_shards** | Song song tối thiểu khi bắt đầu | Thêm overhead khi không có tải |
| **max_shards** | Trần số shards đồng thời | Gây RAM/network/receiver overload |
| **batch_send_deadline** | Thời gian chờ batch được gửi khi chưa đầy | Trade-off giữa latency và hiệu suất |
| **min_backoff/max_backoff** | Trì hoãn giữa retry | Quá nhỏ gây retry storm; quá lớn tăng lag |
| **sample_age_limit** | Loại samples quá già nếu bật | Có thể bỏ dữ liệu backlog trước khi gửi |
| **remote_timeout** | Timeout của HTTP request remote | Cần phù hợp network/receiver SLO |

Chỉnh queue theo **measurements** (pending, lag, sent rate, batch duration, shards), không tăng tất cả cùng lúc. Quan sát một endpoint có throughput thấp chưa chứng minh cần max_shards lớn hơn; receiver có thể đang bị throttling.

### 10.3. Remote Write 1.0 và 2.0 khác nhau

Tài liệu Prometheus hiện hành mô tả hai protobuf messages:

~~~text
prometheus.WriteRequest         # Remote Write 1.0
io.prometheus.write.v2.Request  # Remote Write 2.0
~~~

Remote Write 1.0 là giao thức đã được chuẩn hóa và dùng rộng rãi. Remote Write 2.0 có định dạng cải tiến và hỗ trợ truyền **metadata, start/created timestamp, native histogram** hiệu quả hơn, nhưng phiên bản spec 2.0 được công bố với trạng thái **experimental**; phải kiểm tra **sender/receiver versions và interoperability** trước khi bật.

### 10.4. Chọn protobuf_message có chủ đích

Ví dụ sau chỉ hợp lệ nếu backend đích xác nhận hỗ trợ Remote Write 2.0:

~~~yaml
remote_write:
  - name: metrics-v2
    url: "https://metrics-v2.example.net/api/v1/write"
    protobuf_message: io.prometheus.write.v2.Request
~~~

Theo cấu hình Prometheus hiện hành, message v2 gửi native histograms/metadata theo cơ chế v2, còn **send_native_histograms** là no-op khi đã chọn message v2. Với message v1, việc gửi native histograms/exemplars có các flags/điều kiện hỗ trợ riêng.

Không tự đổi protobuf_message trong production nếu receiver chỉ hiểu v1; có thể gây permanent errors và mất samples sau khi WAL horizon trôi qua.

### 10.5. Remote write không đồng nghĩa archive mọi loại thông tin

| Nội dung | Remote Write 1.0 | Remote Write 2.0 | Có phải full backup? |
|---|---|---|---|
| Float samples/labels/timestamps | Có | Có | Không |
| Metric metadata | Tùy cấu hình/implementation | Gửi theo thiết kế v2 | Không |
| Exemplars | Tùy hỗ trợ/cấu hình | Hỗ trợ trong v2 | Không |
| Native histograms | Tùy hỗ trợ/flag | Hỗ trợ trong v2 | Không |
| Counter start/created timestamp | Không là bảo đảm chung của v1 | Có cơ chế v2 | Không |
| TSDB blocks/WAL segment files | Không | Không | Không |
| prometheus.yml, rules, alert state | Không | Không | Không |

Giao thức nâng cấp khả năng biểu diễn **samples/metadata**, không thêm một chức năng backup filesystem và config replication.

### 10.6. Kiểm tra receiver hỗ trợ trước khi triển khai

Một checklist tương thích:

1. Receiver có xác nhận hỗ trợ message v1 hoặc v2 cụ thể?
2. Có cần custom endpoint path, auth headers, tenant ID không?
3. Receiver hỗ trợ metadata/exemplars/native histograms ở mức nào?
4. Có giới hạn out-of-order, duplicate samples hoặc old samples không?
5. Có max batch/body size, timeout, rate limit?
6. Có trả 429/5xx theo retry policy tương thích sender không?
7. Có lưu sample timestamps và labels giữ nguyên semantics không?
8. Có HA dedup/replica label support không?
9. Retention/query API/backup policies của receiver là gì?
10. Có chứng minh ingest và query một bộ metric thử nghiệm trước cutover không?

Một receiver có HTTP endpoint tồn tại không đồng nghĩa nó là một full remote storage implementation an toàn cho production.

### 10.7. Bảo mật không được phụ thuộc việc remote_write là “push”

- Dùng HTTPS/TLS, xác minh certificate/CA.
- Đặt authorization credentials trong secret store/file được bảo vệ theo cấu hình được hỗ trợ.
- Phân quyền từng tenant/sender, tránh token dùng chung cho mọi Prometheus khi không cần.
- Giới hạn egress và endpoint access; kiểm soát proxy/retry.
- Không đưa sensitive labels, PII, raw user IDs trong metrics.
- Kiểm tra logs/query inspector không lộ token/headers.
- Theo dõi certificate/token expiry để không bị lỗi 401/403 kéo dài vượt WAL horizon.

Remote write có thể tiết lộ topology và nhiều labelsets nội bộ; xem đó là luồng dữ liệu cần bảo vệ, không phải bản backup ẩn danh.

### 10.8. Cấu hình mới không tự backfill dữ liệu cũ

Bật remote_write vào hôm nay nghĩa sender bắt đầu đọc luồng WAL theo cơ chế runtime, **không tự có lịch sử 30 ngày trong remote backend**. Nếu cần migration lịch sử, xác định công cụ hỗ trợ backfill/import của receiver, series label identity và cách tránh duplicate/out-of-order.

Không copy toàn bộ TSDB directory A sang receiver R tùy ý: remote receiver có thể dùng một storage layout khác hoàn toàn. Đồng thời tránh tái gửi một đoạn lịch sử đã có mà không có chính sách duplicate handling.

### 10.9. Những câu hỏi trước khi đổi queue

Giả sử remote lag tăng:

- Receiver có đang trả 429/5xx hay timeouts không?
- Network throughput và TLS handshake có bottleneck không?
- Sender có CPU/RAM headroom không?
- Shards actual/desired/max hiện thế nào?
- Pending tăng bao lâu và WAL reader có bị chặn không?
- Receiver có quotas theo tenant và ingest limits?
- High-cardinality label churn có làm series cache lớn không?
- R có thể xử lý throughput lớn hơn scrape rate khi hồi phục không?
- Cần gửi mọi series hay có write relabel policy được phê duyệt?
- Có nhu cầu HA scrapers độc lập nếu sender chính chết không?

Nếu receiver đang bị quá tải, tăng max_shards ở sender có thể **làm tình hình xấu hơn**.

## 11. Kiến trúc phối hợp HA, long-term storage và backup theo mục tiêu

### 11.1. Thiết kế từ failure scenarios, không từ số lượng thành phần

Trước khi chọn hệ thống, lập bảng:

| Sự cố cần chịu được | Thành phần bảo vệ chính | Điều kiện nghiệm thu |
|---|---|---|
| A process crash vài phút | A restart + local WAL/head recovery | Local query/scrape hồi phục trong RTO |
| Mất node/volume A | B scraper HA + snapshot offsite cho A | Không ngừng giám sát; restore TSDB A theo RPO |
| Một remote endpoint down | Local A/B + retry WAL; remote destination thứ hai nếu cần | Lag/backlog phục hồi trong horizon |
| Remote down vượt WAL horizon | Backfill/import quy trình riêng, hoặc kiến trúc chống gián đoạn | Không tuyên bố tự gửi lại đầy đủ |
| Mất cả A và B cùng zone | Scrapers phân tán failure domains, backup | Có nguồn thu thập ở domain khác nếu yêu cầu |
| Query backend chết | HA/query routing của backend | Dashboard/query SLO giữ được |
| Alertmanager instance chết | Alertmanager HA cluster | Notifications vẫn được gửi, dedup đúng |
| Config/rules bị xóa | Git/IaC/backup config | Khôi phục rule evaluation đúng |
| Data corruption local | Snapshot có integrity và restore drill | Query được lịch sử backup đã nghiệm thu |

**Không có một thành phần duy nhất giải quyết toàn bộ hàng trong bảng.**

### 11.2. Một kiến trúc có ba lớp bảo vệ

~~~mermaid
flowchart TB
  App["Services / exporters"] --> PA["Prometheus A - zone 1"]
  App --> PB["Prometheus B - zone 2"]
  PA -->|"samples + replica=a"| RW["Remote metrics backend / HA dedup"]
  PB -->|"samples + replica=b"| RW
  PA --> AM["Alertmanager HA"]
  PB --> AM
  PA --> BA["TSDB snapshot / offsite backup"]
  PB --> BB["TSDB snapshot / offsite backup (nếu yêu cầu)"]
  Cfg["IaC: configs, rules, secrets refs"] --> PA
  Cfg --> PB
  Cfg --> Rec["Restore process"]
  BA --> Rec
  BB --> Rec
  RW --> Q["Grafana / query layer"]
  PA -. "fallback local query" .-> Q
  PB -. "fallback local query" .-> Q
~~~

Lớp bảo vệ:

1. **Scrape HA**: A/B độc lập tiếp tục thu thập và evaluate rules.
2. **Remote metrics backend**: lưu trữ và query long-term, có HA dedup/durability riêng.
3. **Backup/restore**: dữ liệu TSDB snapshots + configs/rules và recovery drill.

### 11.3. Chọn RPO theo từng loại dữ liệu

Ví dụ một tổ chức đặt:

~~~text
Critical alerts: monitoring outage < 2 phút
Local TSDB DR: mất dữ liệu tối đa 1 giờ
Remote long-term metrics: lag thông thường < 1 phút
Dashboard query: availability 99,9%
Config/rule restore: 30 phút
~~~

Đây là các **mục tiêu minh họa**, cần review. Chúng không thể chứng minh bằng một counter remote_write_samples_total.

Đối với critical alerts, phải kiểm tra **lúc A chết B còn alert được**, không chỉ xem remote storage nhận data.

### 11.4. RTO có thể khác giữa các chức năng

- **Query lịch sử remote** có thể tiếp tục ngay nếu R sống.
- **Local query A** phải chờ A phục hồi hoặc query failover.
- **Scrape** tiếp tục qua B nếu đã triển khai HA.
- **Rule evaluation** chỉ tiếp tục nếu B có rules được triển khai.
- **Snapshot restore** có thể lâu tùy dung lượng/IO.
- **Alert delivery** còn phụ thuộc Alertmanager và routes.

Vì vậy một câu “RTO Prometheus = 5 phút” quá chung chung nếu không chỉ rõ người dùng cần chức năng nào.

### 11.5. Tránh nhầm giữa RPO và freshness

**Remote freshness/lag**: độ trễ samples ở receiver so với nguồn.

**Backup RPO**: khoảng dữ liệu có thể không khôi phục được khi mất primary, theo snapshot/DR mechanism.

**Monitoring availability RTO**: thời gian để tiếp tục scrape/query/alert.

Ba chỉ số có thể khác nhau:

~~~text
Remote lag hiện tại = 20 giây
Last snapshot offsite = 6 giờ trước
B HA scraper đang sống và alerting bình thường
~~~

Không có gì mâu thuẫn; nhưng không được nói backup RPO=20 giây hoặc local restore RTO=20 giây.

### 11.6. Khi có receiver durable, có thể không cần backup local?

Đây là **quyết định theo mục tiêu**, không phải kết luận tự động. Nếu tổ chức không cần khôi phục local TSDB A và chỉ cần long-term history ở R, có thể không backup từng local TSDB như một yêu cầu bắt buộc, **nhưng vẫn phải bảo vệ cấu hình, rules, alerts và dữ liệu ở R** theo RPO/RTO.

Điều kiện phải rõ:

- R có ingest đủ, durable/replicated/backup theo SLA?
- Có HA scrapers độc lập để giảm missing data?
- Dữ liệu sau outage vượt WAL horizon xử lý thế nào?
- R có retention, access controls và restore/export capabilities phù hợp?
- Có khả năng hoạt động khi R không truy cập được?
- Audit/compliance có yêu cầu backup local TSDB không?

Không dùng remote_write làm lý do để bỏ backup nếu policy yêu cầu khả năng restore local historical TSDB.

### 11.7. Cách kiểm nghiệm thiết kế end-to-end

Một test DR có kiểm soát nên chứng minh:

1. A/B cùng scrape đúng targets và không double-count sau dedup.
2. B vẫn query/alert khi A bị cô lập.
3. R nhận metrics tiếp từ B và có timestamps mới.
4. Alertmanager không gửi trùng thông báo do replica labels.
5. R phục hồi sau outage ngắn, backlog đã drain đủ.
6. Với outage dài, runbook nhận ra gap và quy trình backfill.
7. Snapshot từ A được copy offsite, restore riêng.
8. Config/rules và deployment sau restore khớp phiên bản đã backup.
9. Grafana tự/được chuyển datasource có thể query trong kịch bản A chết.
10. Có kết quả RPO/RTO thực đo và các hành động khắc phục.

Không chạy test cô lập hoặc phá volume production ngoài change approval; trên lab có thể mô phỏng failures một cách an toàn.


## 12. Lab: tìm cơ chế đúng cho từng sự cố

### 12.1. Phạm vi và an toàn

Lab gồm các tình huống giả định có dữ liệu cho sẵn. **Không cần thật sự làm chết Prometheus, xóa disk hoặc chặn remote_write production**. Nếu có môi trường demo được cấp quyền, người học có thể quan sát self-metrics, query samples và mô phỏng lỗi mạng không phá hoại dưới sự giám sát của người phụ trách.

Mục tiêu của lab: không được trả lời “remote_write đã đủ” nếu chưa chứng minh **scrape continuity, data transmission, remote query, local restore và alerting**.

### 12.2. Dữ liệu mô phỏng ban đầu

~~~text
A: Prometheus-a, zone 1
B: Prometheus-b, zone 2
Scrape: cả A và B scrape checkout mỗi 15 giây
Remote R: nhận samples từ cả A và B
HA labels: cluster="production-vn", replica="a" hoặc "b"
Local retention: 15 ngày
Remote retention: 365 ngày
TSDB snapshot A: tạo và copy offsite mỗi 6 giờ
Alertmanager: HA, đã thử dedup alert sau alert_relabel_configs
~~~

Đây là một cấu trúc giả định có nhiều thành phần độc lập, không phải mô tả một hệ thống đã thực sự được triển khai.

### 12.3. Bài A — chỉ có remote_write A → R, không có B

**Sự kiện:** A mất toàn bộ disk lúc 12:00, R vẫn sống.

**Câu hỏi:** R có thể giúp gì và không thể giúp gì?

**Đáp án:** R có thể query các metrics A đã gửi/ingest trước khi hỏng. Nhưng không tự scrape targets mới sau 12:00, không tự evaluate alert rules của A, không có đầy đủ config/WAL/TSDB files để restore A. Samples chưa gửi trước khi A chết có thể mất. Cần một scraper HA khác hoặc khôi phục A bằng backup/IaC.

### 12.4. Bài B — có hai scrapers HA

**Sự kiện:** A mất hoàn toàn lúc 12:00, B vẫn đang scrape cùng targets.

**Đáp án kỳ vọng:** B có thể tiếp tục ingest, query/alert nếu có rules và network phù hợp. R có thể tiếp tục nhận dữ liệu từ B. Phải kiểm tra remote HA dedup và Grafana datasource routing. Không suy B có local TSDB byte-for-byte giống A.

### 12.5. Bài C — số liệu từ hai replicas bị cộng đôi

Giả sử cùng một target checkout có request throughput:

~~~text
replica=a: 100 requests/s
replica=b: 100 requests/s
~~~

Backend R chưa có HA dedup và query:

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

**Đáp án:** Có thể ra gần **200 requests/s** dù workload thật là 100 requests/s. Cấu hình dedup ở backend/query layer là giải pháp đúng. Chỉ bỏ replica bằng **sum without(replica)** vẫn cộng hai luồng, không khắc phục.

### 12.6. Bài D — remote outage 45 phút

Giả sử:

~~~text
12:00 R ngừng nhận
12:45 R hoạt động lại
12:50 R queue backlog bắt đầu giảm mạnh
13:05 R catch-up hoàn toàn theo sample timestamps
~~~

Nếu WAL chưa mất phần cần gửi và R nhận bù thành công, **dữ liệu có thể đầy đủ trở lại**. Không kết luận đã đầy đủ ngay lúc 12:45.

Muốn chứng minh, so **queue highest timestamp vs highest sent**, permanent failures, và query R theo timestamps 12:00–12:45; nếu labels đã HA dedup, so output theo scope tương ứng.

### 12.7. Bài E — remote outage sáu giờ

Giả sử A local retention=15d và R down 6h. Câu hỏi: R tự gửi bù cả 6h sau khi phục hồi không?

**Đáp án:** **Không được bảo đảm.** Remote write WAL horizon hữu hạn (tài liệu nêu rủi ro sau khoảng hai giờ). Local TSDB A có thể vẫn chứa toàn bộ sáu giờ, nhưng sender không tự backfill từ compacted blocks. Cần xác minh gap và kế hoạch backfill/import nếu backend hỗ trợ, hoặc chấp nhận mất dữ liệu theo chính sách đã được phê duyệt.

### 12.8. Bài F — tính catch-up throughput

Giả sử:

~~~text
New ingestion demand: 100.000 samples/s
Remote receiver sustainable: 150.000 samples/s
Pending backlog: 60.000.000 samples
Ideal spare capacity: 50.000 samples/s
~~~

Tính:

~~~text
Time to drain = 60.000.000 / 50.000
              = 1.200 giây
              = 20 phút
~~~

Đây là **thời gian lý tưởng** khi throughput ổn định và không có thêm lỗi. Nếu receiver chỉ nhận 90.000 samples/s thì backlog không thể tự giảm khi ingestion đang 100.000/s.

### 12.9. Bài G — kiểm tra timestamp lag

Giả sử:

~~~text
queue_highest_timestamp_seconds      = 1735732800
queue_highest_sent_timestamp_seconds = 1735732755
~~~

Độ lệch timestamps:

~~~text
1735732800 - 1735732755 = 45 giây
~~~

Đó là **sender queue timestamp lag xấp xỉ 45s**, không phải backup RPO 45s. Cần lưu ý hai gauges có thể là 0/không có data khi pipeline mới khởi động hoặc stopped.

### 12.10. Bài H — snapshot lịch sáu giờ

Giả sử:

~~~text
Last offsite snapshot A: 06:00
Disk A mất: 11:50
Restore từ snapshot mất: 45 phút
~~~

Kết quả:

- Khoảng dữ liệu có rủi ro không được restore từ snapshot: **5h50**.
- Thời gian restore minh họa: **45 phút**.
- R remote có thể giữ thêm samples nhưng **không tự biến chúng thành local TSDB restore**.
- B HA có thể tiếp tục scrape, **không sửa bản snapshot A cũ**.

Từ đó phân biệt **RPO**, **RTO**, **remote lag** và **HA availability**.

### 12.11. Bài I — skip_head=true

**Sự kiện:** API snapshot trả 2xx nhưng operator dùng skip_head=true.

**Đáp án:** Một phần dữ liệu mới chỉ nằm trong TSDB head có thể không có trong snapshot. Cần query trên bản restore ở timestamps gần hiện tại để đo gap và so với RPO. Không dựa vào API 2xx để kết luận backup đủ toàn bộ samples tới thời điểm snapshot.

### 12.12. Bài J — endpoint B chỉ bật remote write receiver

**Sự kiện:** Prometheus B bật **--web.enable-remote-write-receiver** và A gửi samples tới B, nhưng B không có scrape configs/rules được triển khai.

**Đáp án:** B không tự trở thành HA scraper. Khi A chết, B có thể còn một phần data đã nhận, nhưng không tự thực hiện scrape/alert liên tục. Tài liệu Prometheus cũng không khuyến nghị receiver này như lựa chọn ingest thay thế scrape quy mô lớn.

### 12.13. Bài K — hai cách sao lưu được gọi là “đủ”

Đội 1 chỉ tạo TSDB snapshot ở chính disk A; đội 2 tạo snapshot, copy sang kho độc lập, test restore và backup configs/rules riêng.

**Đáp án:** Đội 2 có bằng chứng tốt hơn cho DR. Đội 1 có thể mất cả snapshot khi mất disk; cũng chưa chứng minh snapshot phục hồi được hay config/rules vẫn còn.

### 12.14. Thực hành API trên lab có quyền

Chỉ trên lab, có thể quan sát sender:

~~~promql
prometheus_remote_storage_samples_pending
~~~

~~~promql
prometheus_remote_storage_queue_highest_timestamp_seconds
-
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
~~~

~~~promql
rate(prometheus_remote_storage_samples_total[5m])
~~~

Và so một metric thực ở local/R:

~~~promql
up{job="checkout"}
~~~

Vì remote có thể thêm **replica/cluster** trong external labels, phải xác nhận nhãn trước khi so. Nếu backend có dedup, bật dedup theo thiết kế để không double-count.

### 12.15. Mẫu báo cáo lab

~~~text
CASE:
  Failure scenario:
  A scrape/query/alert status:
  B scrape/query/alert status:
  Remote sender queue/retry/lag:
  Receiver query time-range completeness:
  External label/HA dedup config:
  Last successful offsite snapshot:
  Restore test outcome:
  Actual or expected RPO:
  Actual or expected RTO:
  Gaps and non-goals:
  Required corrective actions:
~~~

Người học hoàn thành khi giải thích được **cơ chế bảo vệ nào xử lý lỗi nào**, không dùng một kết quả “remote backend có metric” làm bằng chứng backup hoặc HA hoàn chỉnh.


## 13. Bài tập kiểm tra có đáp án

### 13.1. Bài 1 — định nghĩa remote_write

**Đề:** remote_write có tự tạo một snapshot TSDB chứa đầy đủ WAL, blocks và prometheus.yml hay không?

**Đáp án:** Không. Nó chuyển time series samples và một số metadata/exemplars/histograms theo giao thức/cấu hình. TSDB snapshot, cấu hình và rules là các artifact khác cần bảo vệ bằng quy trình riêng.

### 13.2. Bài 2 — hai Prometheus có tự đồng bộ storage?

**Đề:** A và B cùng có remote_write trỏ vào một backend R. Có nghĩa WAL/local blocks A và B đồng bộ byte-for-byte không?

**Đáp án:** Không. Mỗi server vẫn có TSDB/WAL riêng, scrape timestamps có thể khác. Remote backend có thể ingest cả hai streams, dedup nếu hỗ trợ/cấu hình đúng; không có local block synchronization hai chiều.

### 13.3. Bài 3 — receiver sống, scraper chết

**Đề:** A là scraper duy nhất, R là remote receiver. A chết nhưng R sống. Có samples mới tự xuất hiện ở R không?

**Đáp án:** Không nếu không còn scraper/sender khác tạo chúng. R chỉ giữ/truy vấn các samples đã nhận và có thể có độ trễ; muốn tiếp tục quan sát cần scraper/agent/HA riêng.

### 13.4. Bài 4 — backup trên cùng volume

**Đề:** admin snapshot API đã tạo thư mục dưới data/snapshots nhưng chưa copy đi. Disk mất toàn bộ. Backup có còn an toàn không?

**Đáp án:** Không. Snapshot nằm cùng failure domain có thể mất cùng primary. Cần offsite copy, integrity và restore drill.

### 13.5. Bài 5 — skip_head=true

**Đề:** có thể mất dữ liệu mới nhất trong snapshot nếu skip_head=true không?

**Đáp án:** Có. Dữ liệu chỉ có trong head chưa compact sẽ bị bỏ qua. Phải đo độ phủ timestamps của bản restore, không chỉ xem snapshot API status=success.

### 13.6. Bài 6 — cấu hình và alert rules

**Đề:** TSDB snapshot restore thành công nhưng Prometheus không scrape/cảnh báo được. Nguyên nhân có thể là gì?

**Đáp án:** Snapshot không chứa prometheus.yml, rule files, service discovery/secret references hoặc deployment configuration. Phải backup và restore riêng những thành phần đó.

### 13.7. Bài 7 — local retention dài hơn WAL horizon

**Đề:** local retention=30d, receiver remote lỗi 6h. Khi receiver hồi phục, có tự gửi bù 6h từ TSDB blocks không?

**Đáp án:** Không được bảo đảm; remote-write theo WAL có replay horizon hữu hạn và có thể mất samples chưa gửi sau khoảng hai giờ theo tài liệu tuning. Backfill lịch sử cần phương án riêng được backend hỗ trợ.

### 13.8. Bài 8 — backlog catch-up

**Đề:** sender tạo mới 100.000 samples/s, receiver xử lý tối đa 150.000/s, backlog 60 triệu samples. Thời gian giảm backlog tối thiểu theo mô hình đơn giản?

**Đáp án:** 60.000.000/(150.000−100.000)=**1.200 giây = 20 phút**. Thực tế còn retry/network/throughput thay đổi. Nếu receiver chỉ xử lý 90.000/s, backlog không tự giảm khi ingestion vẫn 100.000/s.

### 13.9. Bài 9 — pending bằng 0

**Đề:** prometheus_remote_storage_samples_pending=0. Có thể tuyên bố mọi sample lịch sử đã ở remote không?

**Đáp án:** Không. Samples có thể đã bị write_relabel drop, permanent error, WAL truncate, sai tenant hoặc receiver retention. Pending chỉ mô tả queue đang chờ trong các shards tại thời điểm đo.

### 13.10. Bài 10 — timestamp lag

**Đề:** highest queued timestamp=1735732800, highest sent=1735732755. Lag bằng bao nhiêu và có phải backup RPO không?

**Đáp án:** **45 giây**. Đây là chênh lệch sample timestamps trong sender queue, không phải độ tuổi bản backup snapshot hoặc bảo đảm queryability của receiver.

### 13.11. Bài 11 — permanent HTTP 401

**Đề:** receiver trả 401 liên tục sáu giờ. Có chắc sender retry vô hạn và khôi phục toàn bộ data khi sửa token?

**Đáp án:** Không. HTTP 4xx không phải nhóm được retry mặc định như 5xx; dữ liệu có thể bị reject/drop và WAL horizon vẫn hữu hạn. Cần alert/điều tra permanent failures, sửa auth sớm, kiểm tra gaps và backfill nếu có quy trình.

### 13.12. Bài 12 — tăng queue capacity

**Đề:** receiver outage dài, tăng queue capacity gấp 100 có tạo backup bền vững vô hạn không?

**Đáp án:** Không. Queue in-memory và WAL retention vẫn hữu hạn; tăng capacity có thể làm Prometheus hết RAM, ảnh hưởng scrape/local query mà chưa giải quyết được receiver capacity.

### 13.13. Bài 13 — write relabel loại staging

**Đề:** remote_write có write_relabel_configs chỉ keep environment=production. Remote backend không có staging. Đây có phải lỗi backend mất dữ liệu?

**Đáp án:** Chưa chắc; đây là **chủ đích lọc** trong sender. Không gọi receiver là bản sao đầy đủ của local TSDB nếu data đã được lọc trước khi gửi.

### 13.14. Bài 14 — remote_write bật muộn

**Đề:** Prometheus A có 30 ngày local history; hôm nay mới bật remote_write. Receiver có tự có 30 ngày trước đó không?

**Đáp án:** Không. Remote_write đi theo cơ chế WAL mới, không tự quét toàn bộ compacted blocks lịch sử. Cần backfill/import riêng nếu backend hỗ trợ.

### 13.15. Bài 15 — hai replicas double-count

**Đề:** A và B cùng scrape checkout=100 req/s, đều gửi remote với replica labels khác nhau. Backend chưa dedup. Sum rate across both có thể là bao nhiêu?

**Đáp án:** Gần **200 req/s**, vì hai observations được cộng. Xóa replica bằng sum without(replica) vẫn cộng cả hai. Cần HA dedup/query strategy đúng.

### 13.16. Bài 16 — external labels ở local query

**Đề:** external_labels.replica="a" được khai báo tại Prometheus A. Query local up{replica="a"} nhất định có data?

**Đáp án:** Không. External labels thường thêm khi giao tiếp bên ngoài, không tự thêm vào mọi local TSDB series. Nếu local raw metric chưa có replica, selector đó có thể rỗng.

### 13.17. Bài 17 — alert labels của hai replicas

**Đề:** R đã HA dedup metrics nhưng Alertmanager gửi hai notifications cho cùng service. Có phải remote storage dedup lỗi?

**Đáp án:** Không nhất thiết. Alertmanager dedup dựa vào alert labels, khác metrics dedup. Nếu external labels replica làm alert labels khác nhau, cần xem alert_relabel_configs sau external labels và Alertmanager grouping/HA.

### 13.18. Bài 18 — B chỉ nhận samples

**Đề:** B bật --web.enable-remote-write-receiver và A remote_write tới B. B không tự scrape và không có rule files. A chết thì B có alert giống A không?

**Đáp án:** Không. Receiver không tự trở thành Prometheus HA scraper/rule evaluator. Phải cấu hình scrape, rules, Alertmanager và query failover riêng.

### 13.19. Bài 19 — remote_read có phải restore?

**Đề:** cấu hình remote_read vào R có tự mang toàn bộ TSDB blocks về local A không?

**Đáp án:** Không. Remote read là đường query raw samples từ endpoint ngoài, không phải lệnh restore data files hay đồng bộ config/rules.

### 13.20. Bài 20 — Agent Mode

**Đề:** một Prometheus chạy Agent Mode, scraper khỏe và remote_write tốt. Có thể dùng nó để query local 30 ngày và evaluate alert rules như server mode không?

**Đáp án:** Không. Agent mode tối ưu scrape và remote write, không cung cấp local full TSDB query/rule evaluation/alerting giống server mode. Muốn query cần backend phù hợp và components khác.

### 13.21. Bài 21 — protobuf Remote Write 2.0

**Đề:** nâng protobuf_message lên io.prometheus.write.v2.Request có tự biến remote_write thành full backup không?

**Đáp án:** Không. 2.0 mở rộng/cải thiện định dạng samples/metadata/histograms và cần receiver tương thích; không gửi WAL/blocks/config hoặc alert state.

### 13.22. Bài 22 — snapshot schedule và RPO

**Đề:** last offsite snapshot lúc 06:00, disk mất 11:50, restore 45 phút. Snapshot-only gap và restore duration là bao nhiêu?

**Đáp án:** Gap có nguy cơ mất **5 giờ 50 phút**; restore duration **45 phút**. Đây là hai con số khác nhau. Remote_write lag nếu có không thay đổi kết quả snapshot-only.

### 13.23. Bài 23 — query lúc A chết

**Đề:** B vẫn scrape nhưng Grafana datasource cố định URL Prometheus A. A chết, dashboard không hiện dữ liệu. Có phải B không HA?

**Đáp án:** B có thể vẫn scrape khỏe nhưng **query failover chưa được thiết kế**. HA cần được kiểm thử cả đường query datasource/routing và Alertmanager, không chỉ có hai processes.

### 13.24. Bài 24 — receiver có ba storage replicas

**Đề:** R replicate storage ba lần, nhưng A là scraper duy nhất. A chết trước khi scrape metric error, ba replicas R có sinh được sample error không?

**Đáp án:** Không. Backend replication bảo vệ **những samples đã được ingest**, không tự thu thập dữ liệu chưa từng tồn tại. Cần scraper redundancy.

### 13.25. Bài 25 — chọn cách xử lý một mục tiêu

**Đề:** yêu cầu: “A mất disk, phải có thể restore local TSDB và các alert rules của A trong 1 giờ.” Chỉ cấu hình remote_write A→R có đạt không?

**Đáp án:** Không. Cần snapshot/backup offsite với RPO phù hợp, backup config/rules, restore drill đáp ứng RTO 1h; có thể thêm B HA để alerts không gián đoạn trong khi A restore.

### 13.26. Bài 26 — chỉ muốn lịch sử dài hạn để báo cáo

**Đề:** không cần local TSDB restore của từng agent, nhưng cần query metrics 365 ngày. Có thể dùng remote_write tới backend durable 365 ngày không?

**Đáp án:** Có thể là một phần kiến trúc phù hợp **nếu** receiver có capacity/durability/retention/query và HA/scrape continuity được kiểm chứng, đồng thời config/rules, data gaps và backup policy backend được xử lý. Không được tuyên bố remote_write tự bảo đảm 365 ngày dữ liệu hoàn chỉnh.

### 13.27. Tiêu chí vượt qua kiểm tra

Người học đạt yêu cầu khi trả lời đúng:

- **remote_write** gửi samples chứ không clone TSDB/config.
- **Snapshot** cần copy offsite và restore drill.
- **HA A/B** là hai scrapers độc lập, không đồng bộ local TSDB.
- Queue/WAL chỉ giúp retry có giới hạn, không phải backup vô hạn.
- RPO, RTO và remote freshness là ba chỉ tiêu khác nhau.
- Metrics HA dedup và alert dedup là hai cơ chế khác nhau.
- R cung cấp lịch sử đã ingest nhưng không tự tạo samples/rules.
- Các chức năng phải được kiểm chứng từ targets đến queries/alerts/restore.


## 14. Checklist triển khai và nghiệm thu

### 14.1. Đã xác định đúng mục tiêu cần bảo vệ?

- [ ] Nhu cầu chính là **long-term query**, **backup/restore TSDB**, **HA scrape/alert** hay kết hợp?
- [ ] Phạm vi “backup đầy đủ” là **TSDB data** hay cả **Prometheus config/rules/Grafana/Alertmanager**?
- [ ] RPO/RTO được định nghĩa theo chức năng và failure scenario, không dùng một con số chung?
- [ ] Có xác định data retention, data freshness và backup retention độc lập?
- [ ] Có business owner đồng ý những gaps được chấp nhận?
- [ ] Có mô tả trách nhiệm của local Prometheus, sender, receiver, query layer, backup tool, Alertmanager?

### 14.2. Remote write có đúng điều kiện an toàn?

- [ ] Sender đang scrape targets đúng và local metrics tồn tại?
- [ ] Receiver URL/path/TLS/auth/tenant được xác minh?
- [ ] protobuf_message tương thích backend đích (1.0 hoặc 2.0)?
- [ ] Với native histograms/exemplars/metadata, hai phía hỗ trợ và cấu hình đúng?
- [ ] Có hiểu write_relabel_configs lọc dữ liệu nào sau external labels?
- [ ] Có kiểm tra metric cần báo cáo không bị drop, sample_age_limit không loại backlog quan trọng?
- [ ] Có theo dõi remote_name/destination riêng?
- [ ] Pending, queue lag, send throughput, retry/permanent failures và drops được theo dõi?
- [ ] Có alert sớm trước khi backlog vượt khả năng retry WAL?
- [ ] Có phân biệt local TSDB retention với WAL replay horizon?
- [ ] Có quy trình xử lý gap lịch sử nếu outage dài, thay vì tin remote_write tự backfill?
- [ ] Có sizing queue/shards/CPU/RAM/network và receiver catch-up capacity?
- [ ] Không coi HTTP 2xx là bằng chứng của full TSDB backup?

### 14.3. HA scrapers có thực sự độc lập?

- [ ] Hai Prometheus A/B chạy trên failure domains hợp lý, không cùng single point of failure?
- [ ] A/B đều tự scrape đúng targets và tự ghi local TSDB/WAL?
- [ ] Cấu hình scrape/rules được phân phối và version kiểm soát bằng IaC?
- [ ] external_labels có **cluster** chung, **replica** khác nhau theo quy ước backend?
- [ ] Local queries đã hiểu external_labels không mặc nhiên xuất hiện trên raw series?
- [ ] Remote backend/query layer có **HA dedup** đúng labels/tenant?
- [ ] Aggregation không cộng đôi streams HA sau khi remote_write?
- [ ] A/B gửi alerts tới Alertmanager HA theo đường đi đã được kiểm thử?
- [ ] alert_relabel_configs xử lý replica labels nếu cần để dedup alerts?
- [ ] Khi A chết, B vẫn scrape/query/alert chứ không chỉ process alive?
- [ ] Grafana/query layer có failover khi endpoint A hỏng?
- [ ] Có giám sát A/B ngoài băng để phát hiện một Prometheus biến mất?

### 14.4. Backup/restore có đủ bằng chứng?

- [ ] TSDB snapshot được tạo bằng phương thức được hỗ trợ?
- [ ] Admin API được hạn chế quyền/network và audited?
- [ ] Đã chọn skip_head dựa trên RPO, không dùng mặc định mù quáng?
- [ ] Snapshot đã **copy offsite**, không chỉ nằm trên cùng disk?
- [ ] Có checksum/integrity/manifest/version và retention?
- [ ] Backup config, rules, service discovery, auth secrets và deployment manifests riêng?
- [ ] Backup Alertmanager/Grafana theo chính sách của từng sản phẩm?
- [ ] Có khả năng restore vào data directory **sạch, server dừng**?
- [ ] Không ghép dữ liệu WAL/blocks từ hai Prometheus tùy tiện?
- [ ] Đã đo actual restore duration trên môi trường cách ly?
- [ ] Đã query dữ liệu restore ở nhiều timestamps và xác nhận gaps/head coverage?
- [ ] Có immutable/versioned backup khi yêu cầu chống xóa/ransomware?
- [ ] Có cảnh báo khi last successful snapshot/offsite copy/restore drill quá cũ?
- [ ] Có kế hoạch khôi phục local data khác với khôi phục remote backend data?

### 14.5. Cần kiểm tra những tình huống sự cố nào?

- [ ] Receiver lỗi 5xx/429 ngắn: backlog tăng rồi catch-up?
- [ ] Receiver lỗi 401/403: permanent failure được phát hiện và xử lý trước WAL horizon?
- [ ] Receiver không nhận vài giờ: đã đo/diễn giải rõ phần có thể mất?
- [ ] Sender A crash/restart: local WAL replay và remote sender state có khỏe?
- [ ] Disk/volume A mất: B độc lập vẫn scrape và alert?
- [ ] Cả A/B gặp network partition: expected failure được ghi?
- [ ] Remote query backend lỗi: local query/alerts có đường tiếp tục?
- [ ] Alertmanager một node lỗi: vẫn nhận notifications?
- [ ] Replica label khác khiến alert dedup hoặc metric dedup sai: đã được thử?
- [ ] Receiver retention cleanup: query lịch sử theo yêu cầu business còn đúng?
- [ ] Restore snapshot: RPO/RTO và data integrity đạt policy?
- [ ] Lỗ hổng lịch sử do WAL truncate: đã có gap detection/backfill policy?

### 14.6. Mẫu biên bản nghiệm thu

~~~text
Service/module:
  OBSERVABILITY_METRICS_PROMETHEUS

Protection goals:
  Long-term query:
  Local TSDB restore:
  HA scrape/alert:
  Required RPO:
  Required RTO:

Data pipeline:
  Sender versions:
  Remote Write message versions:
  Receiver/backend versions:
  Endpoint/tenant scope:
  external_labels:
  write_relabel_configs:
  HA dedup config:

Evidence:
  A/B scrape and alert success:
  Remote pending/lag/failures:
  Remote query sample completeness:
  Alertmanager dedup check:
  Last offsite TSDB snapshot:
  Backup integrity:
  Restore drill and duration:
  Observed data gap:
  Known unsupported scenarios:

Decision:
  PASS / FAIL / CONDITIONAL
  Reviewer:
  Date/time in UTC:
  Follow-up actions:
~~~

Nếu còn bất kỳ chỗ nào chưa được chứng minh, đánh dấu **CONDITIONAL** hoặc **NOT VERIFIED** thay vì viết “remote_write bảo đảm zero data loss”.

## 15. Tóm tắt kiến thức và nguồn tham khảo

### 15.1. Mười quy tắc ghi nhớ

1. **remote_write chuyển samples**, không clone local TSDB blocks/WAL/config/rules.
2. **Remote receiver là hệ thống nhận dữ liệu**, không tự là một Prometheus HA scraper.
3. **Local WAL có horizon hữu hạn**; outage kéo dài có thể làm mất samples remote chưa gửi, dù local blocks còn giữ dữ liệu.
4. **Snapshot TSDB là điểm khôi phục**, nhưng phải copy offsite, quản lý quyền/retention và restore thử.
5. **skip_head=true** có thể bỏ dữ liệu mới nhất khỏi snapshot.
6. **Hai Prometheus HA cùng scrape độc lập**, không có đồng bộ local DB hai chiều mặc định.
7. **Metric HA dedup** thuộc backend/query layer; **alert dedup** thuộc Alertmanager/alert labels.
8. **Remote read/federation/agent mode** có mục tiêu khác nhau, không thay snapshot hoặc HA scrapers.
9. **RPO backup, remote data freshness và RTO monitoring** là ba đại lượng riêng.
10. **Kết luận dựa trên restore drill, query consistency và failover test**, không dựa trên một HTTP 200 hoặc queue pending=0.

### 15.2. Bảng quyết định nhanh

| Mục tiêu | Chọn thành phần phù hợp | Không nên nhầm với |
|---|---|---|
| Giữ metric history lâu ở trung tâm | remote_write + backend durable/queryable | Full TSDB backup |
| Restore local TSDB khi mất disk | snapshot + offsite backup + restore drill | Receiver còn samples |
| Tiếp tục scrape khi một Prometheus chết | hai Prometheus độc lập ở hai failure domains | Hai remote URLs trên một sender |
| Alert vẫn đến người trực khi một server lỗi | HA rule evaluation + Alertmanager HA | Remote storage tự gửi alert |
| Tránh double-count hai streams HA | HA dedup tại backend/query layer | sum without(replica) |
| Không gửi trùng alert của A/B | alert_relabel_configs/Alertmanager dedup | Remote metric dedup |
| Query thêm dữ liệu remote | remote_read hoặc remote query API phù hợp | Restore local WAL/blocks |
| Thu thập và gửi về trung tâm với footprint nhỏ | Prometheus Agent Mode | Full local server query/alert |
| Mất data remote vì outage lâu | Gap detection + backend-supported backfill | Tăng queue capacity sau sự cố |
| Đáp ứng DR/compliance | Backup đa artifact, RPO/RTO và restore drills | Chỉ bật remote_write |

### 15.3. Tài liệu Prometheus chính thức

1. [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): WAL reader, queues, shards, retry/backpressure và rủi ro mất data khi remote endpoint down quá lâu.
2. [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): local TSDB/WAL/blocks, snapshots, backup consistency, retention và filesystem.
3. [Prometheus — HTTP API, TSDB snapshot](https://prometheus.io/docs/prometheus/latest/querying/api/#snapshot): flag admin API, POST snapshot, skip_head và thư mục snapshot.
4. [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): remote_write, write_relabel_configs, external_labels, queue_config, alert_relabel_configs và remote_read.
5. [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/): protocol, timestamps, labels, retries và HTTP semantics.
6. [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/): protobuf v2, metadata, histograms, start timestamps và yêu cầu tương thích.
7. [Prometheus — Prometheus Agent Mode](https://prometheus.io/docs/prometheus/latest/prometheus_agent/): scrape/remote write tối ưu và các tính năng local bị vô hiệu.
8. [Prometheus — Remote Read API](https://prometheus.io/docs/prometheus/latest/querying/remote_read_api/): raw samples remote read, external_labels handling và giới hạn API.
9. [Prometheus — Frequently asked questions](https://prometheus.io/docs/introduction/faq/): chạy hai Prometheus servers HA, remote/backend dedup và Alertmanager dedup.
10. [Prometheus — Architecture overview](https://prometheus.io/docs/introduction/overview/): scrape pull model, local TSDB, rules và độc lập của Prometheus node.
11. [Prometheus — Federation](https://prometheus.io/docs/prometheus/latest/federation/): scrape chọn lọc series giữa Prometheus servers, không phải full TSDB sync.
12. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule evaluation và recorded series.
13. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): expr, for và labels của alerts.
14. [Prometheus — Alertmanager high availability](https://prometheus.io/docs/alerting/latest/high_availability/): HA notifications và Alertmanager clustering.
15. [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): labelsets, time series identity và timestamps.
16. [Prometheus — Native histograms](https://prometheus.io/docs/specs/native_histograms/): khả năng tương thích và các lựa chọn gửi histograms qua remote write.

### 15.4. Tham khảo bổ sung

17. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): truy vấn instant/range, lookback và staleness khi kiểm chứng gaps.
18. [Grafana Labs — Troubleshoot remote write issues](https://grafana.com/blog/how-to-troubleshoot-remote-write-issues-in-prometheus/): các metrics backlog, WAL watcher, highest sent timestamps và hành vi retry.
19. [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): chọn datasource/query layer đúng khi kiểm chứng dữ liệu local và remote.
20. [Prometheus — Remote storage integrations](https://prometheus.io/docs/prometheus/latest/storage/#remote-storage-integrations): phân biệt remote write/read/receive và storage backend.

**Lưu ý phiên bản:** Remote Write 2.0, native histograms, metadata, labels/self-metrics và chi tiết queue có thể khác theo Prometheus sender version, receiver version và feature support. Remote Write 2.0 được tài liệu specification mô tả với trạng thái experimental; không bật chỉ vì tài liệu có ví dụ. **Hãy dùng đúng tài liệu và kết quả kiểm thử trên phiên bản hệ thống đang chạy.**

**Kết luận:** **remote_write là cơ chế chuyển tiếp time series samples**, không phải một bản backup TSDB đầy đủ, cũng không phải giao thức đồng bộ hai Prometheus. Muốn **lưu metrics lâu**, cần receiver/backend durable với kiểm soát lag, retention và ingestion gaps. Muốn **khôi phục sau mất disk**, cần snapshot/backup offsite, cấu hình/rules được bảo vệ và restore drill. Muốn **không ngừng giám sát khi một server chết**, cần hai Prometheus HA thực sự độc lập, query failover, đúng HA dedup và Alertmanager. Chỉ khi chứng minh được **ba mục tiêu khác nhau** này bằng thử nghiệm, đội vận hành mới có thể đưa ra cam kết RPO/RTO và monitoring availability đáng tin.
