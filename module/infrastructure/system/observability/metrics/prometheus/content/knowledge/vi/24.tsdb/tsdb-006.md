# Giữ dữ liệu theo thời gian hoặc dung lượng và giới hạn của từng chính sách

Một Prometheus phục vụ dashboard Grafana, recording rules và alerting rules đang lưu quá nhiều time series. Nhóm trực vận hành muốn giữ lịch sử **30 ngày** để phân tích sự cố, nhưng PVC chỉ có **100 GiB**. Có người đề xuất chỉ đặt retention 30 ngày; người khác cho rằng giới hạn dung lượng **80 GiB** sẽ bảo đảm đĩa không bao giờ đầy. Cả hai lập luận đều thiếu một phần quan trọng: **retention theo thời gian quyết định tuổi dữ liệu, retention theo dung lượng quyết định lượng dữ liệu được phép giữ trong các khối TSDB**, và **không chính sách nào thay thế việc dự phòng WAL, head chunks, compaction, snapshot và sự tăng cardinality**.

Bài này thuộc chương **TSDB** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Kiến thức nối mô hình time series với scrape, discovery/relabeling, PromQL, recording/alerting rules, Grafana và vận hành hiệu năng. Sau bài, bạn sẽ chọn retention phù hợp với mục tiêu truy vấn và dung lượng thật, dự báo chi phí, cấu hình theo phiên bản Prometheus, giải thích thời điểm một block bị xóa, nhận diện lúc retention không thể bảo vệ đĩa, và đưa ra một runbook thay đổi an toàn.

> **Phạm vi:** bài nói về **local TSDB của Prometheus Server**. Chính sách lưu trữ của remote write/read backend, Thanos/Mimir/Cortex, HA replica, object storage, snapshots và backup là những phạm vi riêng. Không tự áp dụng hướng dẫn về local TSDB như một lời hứa giữ hoặc xóa dữ liệu ở mọi nơi.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích retention theo **thời gian** và theo **dung lượng**, cùng ý nghĩa khi đặt cả hai.
2. Phân biệt mốc tuổi của samples với thời gian sống của **TSDB block**, và hiểu vì sao xóa dữ liệu không diễn ra chính xác từng giây.
3. Xác định vai trò của head, WAL, chunks_head, persistent blocks, index, tombstones và compaction khi tính dung lượng.
4. Đọc cấu hình <code>storage.tsdb.retention.time</code>, <code>storage.tsdb.retention.size</code> trong phiên bản mới và hai CLI flag tương ứng ở những phiên bản cũ.
5. Nêu mặc định retention 15 ngày trong trường hợp không cấu hình cả time và size, và ý nghĩa của việc tắt từng giới hạn.
6. Giải thích tại sao **retention size không phải quota cứng của toàn PVC** dù Prometheus có tính cả phần head/WAL vào ngân sách quyết định dọn persistent blocks.
7. Tính dung lượng thô từ sample ingestion rate, thời gian lưu và bytes/sample; dự phòng index, WAL/head, churn, compaction và snapshot.
8. Chẩn đoán các tình huống disk đầy, giảm cửa sổ lịch sử, mất mẫu ở truy vấn quá khứ và tăng cardinality.
9. Biết thời điểm nên giảm retention, tăng volume, giảm series/nhãn, điều chỉnh scrape interval hoặc dùng remote long-term storage.
10. Xác minh phiên bản, cấu hình hiệu lực, các blocks, head series, ingestion rate và không gian đĩa bằng API/metrics chỉ đọc.
11. Hiểu tác động tới dashboard Grafana, PromQL, recording/alerting rules và dữ liệu giữ tại remote storage.
12. Lập kế hoạch rollout, giám sát, backup/restore và rollback khi điều chỉnh retention trên hệ thống thật.

## 2. Retention trong TSDB là gì?

**Retention** là chính sách quyết định **phần lịch sử được giữ lại** trong local TSDB. Prometheus liên tục nhận samples mới qua scrape/ingest và tổ chức dữ liệu cũ trong các blocks; sau đó background maintenance có thể xóa những blocks đủ điều kiện theo chính sách giữ dữ liệu.

Hai cách định nghĩa giới hạn:

| Chính sách | Câu hỏi trả lời | Điều kiện dọn dữ liệu | Cam kết không có |
|---|---|---|---|
| **Theo thời gian** (<code>retention.time</code>) | Cần truy vấn lịch sử tối đa bao lâu? | Blocks cũ **đã hoàn toàn nằm ngoài** khoảng giữ | Không bảo đảm đĩa luôn còn trống |
| **Theo dung lượng** (<code>retention.size</code>) | Ngân sách local TSDB khoảng bao nhiêu bytes? | Bỏ các **persistent blocks cũ nhất** khi vượt ngưỡng | Không bảo đảm có đủ N ngày lịch sử; không là hard disk quota |
| **Cả hai** | Không muốn quá cũ và không muốn quá lớn | **Điều kiện nào chạm trước** có thể làm dữ liệu bị loại sớm hơn | Không có cam kết đạt đồng thời 30 ngày và 80 GiB |
| **Không đặt chính sách** | Dùng mặc định phiên bản | Thường mặc định **15 ngày** cho local TSDB server | Không có nghĩa dữ liệu được giữ vĩnh viễn |

Không có một cấu hình retention duy nhất phù hợp mọi workload. Một hệ thống ít time series có thể giữ lịch sử hàng tháng trên cùng PVC; nếu nhãn động tạo hàng triệu series, ngân sách dung lượng tương đương có thể chỉ giữ được vài ngày hoặc gây áp lực lên WAL/head trước khi cleanup kịp phản ứng.

## 3. Retention không phải bộ lọc metrics theo service

Một series gồm tên metric và tập nhãn:

~~~text
http_requests_total{
  service="checkout",
  environment="prod",
  instance="checkout-pod-a",
  code="200"
}
~~~

Retention của Prometheus server áp dụng ở mức **local TSDB**, không có quy tắc riêng kiểu:

~~~text
Giữ metric A trong 60 ngày,
metric B trong 7 ngày,
service checkout trong 30 ngày,
nhưng service billing trong 90 ngày.
~~~

Đây **không phải** cách <code>retention.time</code>/<code>retention.size</code> chọn dữ liệu. Nếu cần nhiều thời hạn cho các nhóm metrics, hãy cân nhắc tách các Prometheus/tenant theo kiến trúc phù hợp hoặc hệ thống lưu trữ dài hạn hỗ trợ chính sách tương ứng. Nếu muốn bỏ metrics khỏi **ingest tương lai**, xử lý tại exporter, <code>metric_relabel_configs</code> hoặc pipeline; chỉnh retention không lọc riêng metric name.

Tương tự, <code>relabel_configs</code> ở service discovery thay đổi nhãn target trước scrape, không giúp TSDB đặt retention 90 ngày cho một người dùng. Nên ưu tiên nhãn hữu hạn, có ích cho truy vấn, không chứa <code>user_id</code>, <code>session_id</code>, token, email hoặc raw path có ID.

## 4. Những thành phần trên đĩa cần biết

Một TSDB path minh họa:

~~~text
data/
├── 01BLOCK_OLDER.../
│   ├── meta.json
│   ├── index
│   └── chunks/
├── 01BLOCK_NEWER.../
│   ├── meta.json
│   ├── index
│   └── chunks/
├── chunks_head/
├── wal/
└── snapshots/                 # chỉ xuất hiện khi có snapshot
~~~

Tên thư mục block thực tế thường là ULID, không phải những chuỗi <code>01BLOCK_OLDER</code> minh họa. Cấu trúc có thể có tombstones, checkpoints và các files khác tùy phiên bản.

| Thành phần | Chứa gì? | Ảnh hưởng retention |
|---|---|---|
| **Head** | Samples gần hiện tại đang được ingest/chưa tạo persistent block đầy đủ | Không thể dọn giống một historical block bất kỳ |
| **WAL** | Write-ahead log giúp khôi phục phần head sau restart | Có mức dung lượng tối thiểu và mức đỉnh; không bị xóa chỉ vì đã tới hạn size |
| <code>chunks_head</code> | Chunks memory-mapped của phần head | Có thể chiếm nhiều dung lượng ngay khi chưa có block để xóa |
| **Persistent blocks** | Index, chunks, metadata của những dải thời gian đã ghi | Đơn vị chính để TSDB xóa khi hết retention |
| **Tombstones** | Phạm vi samples bị đánh dấu xóa logic | Không tương đương giải phóng bytes ngay lập tức |
| **Snapshots** | Bản dữ liệu backup tại một thời điểm | Cần chính sách backup/lifecycle riêng; không giả định retention dọn hộ |

Một điều then chốt: **retention size có tính tới WAL và m-mapped head chunks khi tính ngân sách, nhưng chỉ có thể xóa persistent blocks** để thực thi chính sách. Nếu phần không thể dọn ấy đã chiếm quá nhiều đĩa, giảm <code>retention.size</code> không thể tự giải quyết toàn bộ áp lực.

## 5. Từ samples đến TSDB blocks

Prometheus thu data theo scrape interval, ví dụ mỗi 15 giây. Phần head ghi các samples mới; sau đó TSDB tạo những blocks ban đầu thường có dải **2 giờ**, và compaction có thể hợp nhất chúng thành những blocks dài hơn.

~~~mermaid
flowchart TD
    A["Exporters / scraping<br/>mỗi 15s (ví dụ)"] --> B["TSDB Head + WAL + chunks_head<br/>samples mới"]
    B --> C["Block ban đầu<br/>thường khoảng 2 giờ"]
    C --> D["Compaction<br/>blocks dài hơn"]
    D --> E["Local TSDB persistent blocks<br/>index/chunks/meta"]
    E --> F{"Retention maintenance"}
    F -->|"Block hết hạn thời gian"| G["Xóa block cũ"]
    F -->|"Vượt ngân sách size"| G
    F -->|"Chưa chạm điều kiện"| H["Tiếp tục giữ"]
    E --> I["PromQL / recording rules / Grafana"]
    B --> I
~~~

Đừng hình dung retention là một cron job xóa từng sample có timestamp đúng <code>now-30d</code>. **Các blocks phải đủ điều kiện bị xóa nguyên khối**; một block có vài samples vẫn nằm trong hạn sẽ có thể được giữ đến khi toàn block hết hạn.

## 6. Retention theo thời gian: định nghĩa và ví dụ

Ví dụ chính sách **15 ngày**:

~~~text
retention.time = 15d
evaluation now = 2026-12-16 12:00 UTC
cutoff        = 2026-12-01 12:00 UTC
~~~

Nếu có hai blocks:

| Block (minTime → maxTime) | So với cutoff | Xử lý về thời gian |
|---|---|---|
| 2026-12-01 08:00 → 10:00 | Toàn bộ trước cutoff | Đủ điều kiện bị dọn |
| 2026-12-01 10:00 → 14:00 | Một phần trước, một phần sau cutoff | **Chưa** xóa nguyên block |
| 2026-12-02 00:00 → 04:00 | Toàn bộ sau cutoff | Giữ |

Vì thế <code>15d</code> là **mục tiêu tuổi giữ dữ liệu của local TSDB**, không phải điểm cắt chính xác tới từng sample hoặc giờ dọn cố định. Nếu compaction đã tạo block dài, block cũ hơn cutoff một phần vẫn có thể còn được truy vấn.

Tài liệu Prometheus ghi rằng việc dọn các blocks hết hạn chạy trong nền, **có thể mất tới khoảng hai giờ** để xóa sau khi đủ điều kiện theo lịch maintenance thông thường; blocks phải hết hạn **hoàn toàn** trước khi bị xóa. Khi kiểm tra tác động thay đổi cấu hình, đừng kỳ vọng dung lượng disk giảm ngay sau khi lưu file.

## 7. Cấu hình mới trong <code>prometheus.yml</code>

Trong các phiên bản Prometheus hiện hành có hỗ trợ cấu hình retention trong YAML, sử dụng:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

storage:
  tsdb:
    retention:
      time: 30d
      size: 80GB

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
~~~

Ở đây:

- <code>time: 30d</code> là ngưỡng giữ theo tuổi.
- <code>size: 80GB</code> là ngưỡng dung lượng với cú pháp và hệ đơn vị do Prometheus định nghĩa; theo tài liệu, suffix <code>GB</code> dùng bội số **1024** trong tính kích thước, không phải gigabyte thập phân.
- **Điều kiện nào chạm trước** sẽ có thể khiến các blocks cũ bị xóa; không bảo đảm giữ đủ 30 ngày nếu size nhỏ.
- <code>scrape_interval</code> và <code>evaluation_interval</code> là các lịch độc lập với retention. 15s scrape không có nghĩa 15s sau hạn thì samples bị xóa.

**Tương thích phiên bản:** một bản Prometheus cũ có thể **không hỗ trợ** <code>storage.tsdb.retention</code> trong cấu hình YAML; bản mới có thể đánh dấu các CLI flags retention deprecated. Trước khi áp dụng, luôn kiểm tra <code>/api/v1/status/buildinfo</code>, tài liệu release đang chạy và <code>promtool check config</code> tương ứng. Đừng chép cú pháp mới vào bản cũ rồi ép reload.

### Chỉ giới hạn theo thời gian

~~~yaml
storage:
  tsdb:
    retention:
      time: 30d
      size: 0              # tắt giới hạn theo dung lượng
~~~

Không có size cap nghĩa là dung lượng có thể tăng cho tới khi storage chạm giới hạn thực tế. Chỉ dùng cách này nếu năng lực lưu trữ được tính toán/giám sát đủ.

### Chỉ giới hạn theo dung lượng

~~~yaml
storage:
  tsdb:
    retention:
      time: 0              # theo docs hiện hành: tắt time-based retention
      size: 80GB
~~~

Khi time disabled và size active, tuổi dữ liệu được giữ phụ thuộc tốc độ ingest. Ngày ít samples có thể giữ lâu; tăng cardinality hay scrape throughput khiến lịch sử rút ngắn mạnh. Đừng dùng <code>time: 0</code> theo thói quen nếu tổ chức vẫn cần một hạn tuổi tuân thủ dữ liệu.

## 8. CLI flags truyền thống và điểm dễ nhầm về quyền ưu tiên

Trong nhiều deployment cũ, retention được đặt từ tham số khởi động:

~~~bash
# Minh họa flags cho Prometheus SERVER ở phiên bản tương thích.
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/prometheus \
  --storage.tsdb.retention.time=30d \
  --storage.tsdb.retention.size=80GB
~~~

Ở tài liệu command-line Prometheus phiên bản mới, các flags <code>--storage.tsdb.retention.time</code> và <code>--storage.tsdb.retention.size</code> đã được đánh dấu **DEPRECATED**, với hướng dẫn dùng các fields retention trong cấu hình YAML. Một triển khai có thể vẫn chấp nhận flags nhưng không nên coi đây là giao diện cấu hình lâu dài nhất cho mọi phiên bản.

Khi đồng thời dùng field YAML và flag cũ, **field YAML có precedence** theo tài liệu cấu hình hiện hành. Đây là một lý do khiến việc chỉ đọc <code>ps</code> hoặc biểu đồ của chart Helm để đoán retention **chưa đủ**: giá trị hiệu lực có thể được cấu hình ở nhiều nơi.

Những nguyên tắc triển khai:

1. Xác định phiên bản đang chạy trước.
2. Chỉ dùng **một nguồn cấu hình ưu tiên** trong hệ thống quản lý cấu hình (GitOps/Helm/operator/systemd).
3. Dùng <code>promtool check config</code> của phiên bản tương thích.
4. Kiểm tra cấu hình/flags đã nạp bằng API read-only.
5. Không tự thay flags của container đang chạy rồi kỳ vọng quy trình rollout/Operator không ghi đè.

### Runtime reload hay restart?

Ở các phiên bản hỗ trợ <code>storage.tsdb.retention</code> như cấu hình có thể reload, thay đổi settings được nạp khi reload cấu hình thành công; việc xóa blocks theo policy mới **không đồng thời xảy ra ngay trong HTTP reload**. Ở một bản dùng **CLI flags**, thay đổi flags thường cần restart/rollout tiến trình để áp dụng. Hãy kiểm tra đặc tính phiên bản, cơ chế reload và monitoring thực tế; đừng coi mọi thay đổi retention đều có thể thực hiện bằng <code>/-/reload</code>.

## 9. Mặc định 15 ngày và cách hiểu khi không cấu hình

Theo tài liệu chính thức, nếu không thiết lập **cả time và size retention**, local Prometheus Server thường mặc định **<code>15d</code>**. Không có nghĩa mọi deployment thực tế đều 15 ngày: chart Helm, Prometheus Operator, command-line flags hoặc YAML cấu hình hiện tại có thể đã đổi thời hạn.

| Cấu hình logic | Điều kiện áp dụng | Ý nghĩa |
|---|---|---|
| Không time, không size | Dùng default của phiên bản, điển hình 15d | Đừng suy đây là lưu trữ vô hạn |
| <code>time: 30d</code>, <code>size: 0</code> | Thời gian | Disk có thể hết trước 30 ngày nếu ingest tăng |
| <code>time: 0</code>, <code>size: 80GB</code> | Dung lượng | Thời gian lưu phụ thuộc tỷ lệ tạo data |
| <code>time: 30d</code>, <code>size: 80GB</code> | **Bên chạm giới hạn trước** | Có thể giữ ít hơn 30 ngày |
| <code>time: 0</code>, <code>size: 0</code> | Không dùng hai giới hạn trên, nếu version cho phép | **Rủi ro hết disk**, không khuyến nghị cho một TSDB tăng liên tục |

Không dùng “0” mà chưa đọc semantics của **phiên bản thực**; trong tài liệu mới, <code>time: 0</code> dùng để tắt time-based retention còn <code>size: 0</code> là disabled. Những bản cũ có thể có khác biệt cú pháp hoặc các giá trị ngầm định riêng.

## 10. Retention theo dung lượng: đụng giới hạn nào?

<code>storage.tsdb.retention.size</code> là một **ngân sách dung lượng cho local TSDB retention**, không phải “giới hạn PVC còn trống”. Theo mô tả storage:

1. Size accounting xem xét **persistent blocks** cùng ảnh hưởng dung lượng từ WAL, checkpoints và memory-mapped head chunks.
2. Khi cần giảm dữ liệu theo size, Prometheus **xóa persistent blocks cũ nhất**.
3. Dữ liệu trong head/WAL **không thể bị cắt tùy tiện theo cap của blocks**, nên một workload ingest rất mạnh có thể khiến disk vẫn vượt target dù không còn block cũ nào để xóa.
4. Compaction có thể cần tạm thời giữ **block nguồn và block đích cùng lúc**, làm usage vượt retention target trong một khoảng.
5. Snapshot hoặc files khác trong cùng filesystem, sidecar logs, container data và OS filesystem overhead cũng có thể dùng dung lượng mà retention không quản lý.

**Không thể diễn giải <code>size: 80GB</code> là khẳng định <code>du -sh /prometheus ≤80GB</code> mọi lúc hoặc disk usage không bao giờ vượt 80%.** Đây là giới hạn chính sách của TSDB maintenance, không thay quota filesystem, cảnh báo disk, giới hạn ingest hay capacity planning.

### Ví dụ ngân sách khi không còn block để xóa

~~~text
Allocated disk:                100 GiB
Configured retention.size:      80 GiB
WAL + chunks_head:              23 GiB  (giả định)
Persistent blocks:             50 GiB  (giả định)
Snapshot/other files:          10 GiB  (giả định)
Filesystem total used:         83 GiB  (trước overhead khác)
~~~

Nếu ingest đột ngột làm WAL/head tăng thêm 20 GiB, disk có thể đầy trong khi cleanup không giảm kịp. Ngay cả khi retention xóa được vài old blocks, **WAL/head và snapshot vẫn tiếp tục chiếm đĩa**. Không thể “sửa tức thì” bằng cách giảm <code>retention.size</code> một cách mù quáng.

## 11. Khi đặt cả thời gian và dung lượng: điều kiện nào chạm trước?

Giả sử retention:

~~~yaml
storage:
  tsdb:
    retention:
      time: 30d
      size: 80GB
~~~

**Tình huống A: tốc độ tạo dữ liệu thấp**

~~~text
Dung lượng dữ liệu local đã compact (ước lượng): 2 GiB/ngày
30 ngày × 2 GiB/ngày ≈ 60 GiB
~~~

Nếu tổng dung lượng tính cho retention không vượt ngưỡng size và không có đột biến, giới hạn **30 ngày** có thể chạm trước. Những blocks đã hết hạn thời gian bị dọn dần, còn mức 80 GiB chưa cần kích hoạt.

**Tình huống B: tốc độ tạo dữ liệu cao**

~~~text
Dung lượng data local ước lượng: 4 GiB/ngày
Ngân sách size: 80 GiB
80 / 4 ≈ 20 ngày (ước lượng rất thô, bỏ qua WAL/head/index)
~~~

Size có thể chạm trước **30 ngày**, khiến block lịch sử bị loại sớm hơn kỳ vọng; với overhead WAL/head và compaction, số ngày thực còn có thể thấp hơn 20. Nếu ứng dụng vừa thêm nhãn cardinality cao, 4 GiB/ngày có thể tăng lên 12 GiB/ngày và historical horizon rút xuống nhanh.

**Không cộng** <code>30d + 80GB</code> như hai ngân sách độc lập hoặc coi retention size chỉ dọn sau 30 ngày. Chúng là **hai điều kiện đồng thời**, dữ liệu chịu tác động bởi điều kiện nghiêm ngặt hơn trong thực tế.

| Tình huống | Time cap | Size cap | Quan sát |
|---|---|---|---|
| Ingest thấp, volume còn rộng | Có thể kích hoạt trước | Chưa chạm | Horizon gần mục tiêu 30d, có sai lệch theo blocks |
| Ingest tăng mạnh | Chưa đến 30d | Kích hoạt sớm | Dashboard không còn đủ 30d dữ liệu |
| Snapshot rất lớn cùng disk | Time vẫn như cũ | Không dọn snapshot | Disk có thể đầy dù retention đang hoạt động |
| Head/WAL tăng không tương xứng | Time chưa chạm | Không đủ old blocks để giải phóng | Nguy cơ hết disk trước cleanup |

## 12. Vì sao không xóa chính xác khi sample tròn 30 ngày?

Prometheus lưu historical samples trong những **blocks bao phủ dải thời gian**. Để xóa bằng retention time, block phải **hoàn toàn cũ hơn hạn**.

~~~mermaid
flowchart LR
    A["Block A<br/>00:00–02:00<br/>toàn bộ trước cutoff"] --> D["Có thể dọn"]
    B["Block B<br/>02:00–06:00<br/>cutoff ở 03:00"] --> E["Giữ vì còn dữ liệu sau cutoff"]
    C["Block C<br/>06:00–08:00<br/>hoàn toàn sau cutoff"] --> F["Giữ"]
~~~

Compaction có thể tạo blocks dài hơn block ban đầu 2 giờ. Theo tài liệu storage, khoảng thời gian tối đa của block đã compact phụ thuộc retention, thường không lớn hơn **10% retention time hoặc 31 ngày**, lấy mức thấp hơn. Vì vậy một block dài có thể giữ lại cả một phần lịch sử đã vượt tuổi yêu cầu cho tới khi **cả block** đủ cũ.

Ngoài giới hạn block, cleanup là **background maintenance**; có thể mất thêm thời gian tới khi vòng dọn tiếp theo thực thi. Do đó:

- <code>retention.time=30d</code> **không phải** đảm bảo “không có sample nào cổ hơn đúng 30 ngày”.
- <code>retention.time=30d</code> cũng **không phải** cam kết dữ liệu *luôn* đủ tới đúng 30 ngày nếu đồng thời có size cap nhỏ.
- Không nên dùng retention TSDB đơn lẻ như cơ chế **xóa đúng thời điểm tới từng sample** trong một yêu cầu tuân thủ pháp lý; cần quy trình dữ liệu/backup/remote khác.
- Nếu thấy một block còn tồn tại sau cutoff, kiểm tra <code>minTime</code>/<code>maxTime</code>, compaction và khoảng chờ cleanup trước khi coi là lỗi.

## 13. Compaction và phần dung lượng phát sinh tạm thời

Compaction thường hợp nhất các blocks nguồn thành block mới để giảm chi phí lưu trữ/truy vấn.

~~~text
Trước compaction:
  Block A = 10 GiB
  Block B = 10 GiB

Trong compaction:
  Block A + Block B + Block AB mới cùng tồn tại tạm thời
  Có thể cần >20 GiB thay vì 20 GiB, chưa kể WAL/head/index khác

Sau compaction/cleanup:
  Khi block mới an toàn và blocks nguồn được dọn, usage giảm
~~~

Số GiB là ví dụ minh họa, không phải dự báo chính xác overhead hay compression ratio. Vì **source và destination blocks có thể cùng tồn tại**, dung lượng trên đĩa có thể **tạm vượt** <code>storage.tsdb.retention.size</code> dù Prometheus đang hoạt động đúng.

### Khuyến nghị về buffer

Tài liệu Prometheus khuyến nghị khi dùng size retention, đặt mức retention **nhiều nhất khoảng 80–85% dung lượng đĩa cấp cho Prometheus**, để còn **15–20% buffer** cho compaction. Đây là **khuyến nghị thực hành, không phải quota cứng hoặc cam kết an toàn trong mọi workload**.

Ví dụ với volume 100 GiB:

~~~text
Dung lượng volume cấp: 100 GiB
Size retention tham khảo: tối đa khoảng 80–85 GiB
Buffer dự phòng: 15–20 GiB trở lên khi workload yêu cầu
~~~

Nếu WAL/head lớn, có snapshots, tần suất churn cao hoặc có tiến trình khác cùng sử dụng filesystem, **buffer có thể cần lớn hơn**. Đừng chép ngưỡng 85% vào mọi cluster mà không đo workload đỉnh.

## 14. WAL và head: giới hạn sàn của nhu cầu lưu trữ

WAL bảo vệ phần samples chưa trở thành các blocks ổn định. Theo tài liệu Prometheus, WAL có các segment files và giữ một phần tối thiểu cần thiết cho replay; <code>chunks_head</code> cũng chứa dữ liệu đầu gần đây. Cả hai có thể phình lớn với ingest throughput hoặc series churn cao.

Vì size retention chỉ loại persistent blocks, có một **mức dung lượng gần như không thể giảm bằng việc xóa lịch sử blocks**: đỉnh chi phí <code>wal</code> + checkpoints + <code>chunks_head</code> cần cho head đang vận hành.

Ví dụ:

| Phân vùng | Tình trạng |
|---|---|
| PVC 40 GiB | Giới hạn vật lý |
| WAL + checkpoints + chunks_head đỉnh 32 GiB | Nhu cầu ingest chưa thể giảm ngay |
| Persistent blocks chỉ 4 GiB | Retention xóa hết cũng giải phóng tối đa số block cũ này |
| Disk usage khác 5 GiB | Tổng đã khoảng 41 GiB, vượt khả năng PVC |

Giảm <code>retention.size</code> từ 30 xuống 10 GiB **không giải quyết tận gốc** tình huống đó. Phải giảm ingestion rate/cardinality, tăng dung lượng, xử lý logging/snapshots hoặc thay đổi kiến trúc.

Không trực tiếp xóa files <code>wal</code>, <code>chunks_head</code>, ULID block directories của một Prometheus đang hoạt động để “cứu đĩa”. Việc can thiệp thủ công có thể gây corruption, mất dữ liệu và hỏng khả năng khởi động; cần runbook recovery với backup, đánh giá ảnh hưởng và thao tác an toàn theo tài liệu phiên bản.

## 15. Một giới hạn theo phần trăm mới: cần kiểm tra phiên bản

Tài liệu cấu hình Prometheus hiện hành có giới thiệu <code>storage.tsdb.retention.percentage</code> như **tùy chọn experimental** thay thế cho size tuyệt đối:

~~~yaml
# CHỈ minh họa cho phiên bản có hỗ trợ; không dùng đồng thời với size.
storage:
  tsdb:
    retention:
      time: 30d
      percentage: 80
~~~

Khác <code>size: 80GB</code>, percentage được tính theo tổng dung lượng filesystem; nó có thể tự điều chỉnh khi storage volume thay đổi. Nhưng nó vẫn chỉ là **chính sách TSDB retention**, không tạo ra quota hay bảo đảm disk không đầy do WAL/head, compaction, snapshots hoặc workload khác.

Vì cấu hình này còn experimental, **không dùng như mặc định production khi chưa kiểm tra** phiên bản, validation, điều kiện truy vấn filesystem size và cách vận hành qua resize. Trong tài liệu hiện hành, Prometheus có thể **không khởi động** nếu đã bật chế độ phần trăm mà không thể lấy dung lượng filesystem. Cần kiểm soát rủi ro đó trong startup/rollout.

Nếu có cả <code>percentage</code> và <code>size</code>, đây là hai cách biểu diễn **thay thế** cho ngân sách size, không nên kết hợp theo suy luận riêng. Hãy dùng một trong hai trong phiên bản hỗ trợ và xác minh cấu hình hợp lệ bằng <code>promtool</code>.

## 16. Ước lượng dung lượng từ tốc độ ingest

Tài liệu Prometheus đưa ra một ước lượng cơ bản cho dữ liệu nén trong persistent blocks:

~~~text
needed_disk_space ≈ retention_seconds × ingested_samples_per_second × bytes_per_sample
~~~

Đây là **xấp xỉ cho samples nén**, không phải dự báo tổng PVC gồm index, WAL, m-mapped chunks, churn, exemplars, filesystem overhead, blocks tạm và snapshots. Theo tài liệu storage, giá trị tham khảo phổ biến cho samples nén là khoảng **1–2 bytes/sample** trong nhiều tình huống; workload thật có thể khác.

### Ví dụ tính tay

Giả sử:

~~~text
Ingest rate:       20.000 samples/giây
Retention time:   15 ngày
Bytes/sample:      1,5 B (giả định để tính sơ bộ)
~~~

~~~text
15 ngày × 86.400 giây/ngày = 1.296.000 giây

Tổng samples ≈ 20.000 × 1.296.000
             = 25.920.000.000 samples

Dung lượng nén ≈ 25.920.000.000 × 1,5 B
               = 38.880.000.000 bytes
               ≈ 38,9 GB thập phân
               ≈ 36,2 GiB
~~~

Kết quả **không có nghĩa volume 40 GiB là đủ**. Cần dự phòng TSDB index, WAL, chunks_head, labels, compaction, rủi ro rate tăng và disk OS. Nếu tần suất scrape hoặc số series tăng gấp đôi, mức samples/giây cũng có thể tăng gần tương ứng.

### Số series và scrape interval

Một ước lượng cho **scraped float series** thông thường:

~~~text
samples_per_second ≈ active_series / scrape_interval_seconds
~~~

Giả sử có 500.000 active series, mỗi series được scrape mỗi 15 giây:

~~~text
500.000 / 15 ≈ 33.333 samples/giây
~~~

Thực tế cần cộng recording rule outputs, native histogram/exemplars theo cách đo ingestion thích hợp, target churn, remote write receiver và các nguồn có nhịp khác. Series không nhất thiết có sample ở **mọi** scrape; failed scrapes, staleness, missing metrics cũng làm số thực khác phép chia sơ bộ.

## 17. Giám sát ingest rate và head cardinality

Để kiểm chứng số liệu thay vì chỉ ước lượng, query các self-metrics của Prometheus:

~~~promql
# Tổng samples được append vào head mỗi giây.
# Một số phiên bản có nhãn type (float, histogram...), sum để gộp.
sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))

# Số series đang có trong head.
prometheus_tsdb_head_series

# Tốc độ tạo series mới trong head (churn).
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

Đây là các metric self-monitoring của Prometheus; phải xác minh tên/nhãn từ <code>/metrics</code> của **phiên bản đang vận hành** trước khi tạo alert. Chúng phản ánh ingest vào TSDB head, không trực tiếp là dung lượng total của PVC và không phải số samples được giữ trong toàn bộ blocks.

So sánh với mục tiêu:

- <code>samples/giây</code> tăng đột ngột → disk pressure và chi phí WAL/compaction có thể tăng.
- <code>head_series</code> tăng nhưng throughput requests không tăng → nghi ngờ labels/cardinality.
- <code>head_series_created_total</code> tăng nhanh liên tục → churn cao, xem pod churn, ID động hoặc nhãn version/build.
- Disk trống giảm nhanh nhưng ingestion ổn định → kiểm tra snapshot, compaction, logs, head/WAL và dung lượng non-TSDB.

**Không cần đọc trực tiếp tệp TSDB bằng cách scan disk liên tục** để có các chỉ số này. Dùng self-metrics, HTTP status API và filesystem metrics để hạn chế I/O trên volume đang áp lực.

## 18. Cardinality có thể ăn hết retention trước deadline

Ví dụ một classic histogram có nhiều nhãn:

~~~text
http_server_request_duration_seconds_bucket{
  service, instance, route, method, status, le
}
~~~

Giả sử 10 services, mỗi service 10 instances, 5 methods, 6 status groups, 20 bucket boundaries:

~~~text
10 × 10 × 5 × 6 × 20 = 60.000 bucket time series
~~~

Chưa kể <code>_sum</code> và <code>_count</code>, <code>region</code>, <code>environment</code>, churn và các metrics khác. Nếu thêm <code>user_id</code> có hàng triệu giá trị, số series tăng bùng nổ; chỉ giảm <code>retention.time</code> không loại được **dung lượng head/WAL đang cần cho các series hiện tại**.

Khi cần giải quyết vấn đề này:

1. Bỏ nhãn mang ID vô hạn khỏi instrumentation.
2. Dùng <code>route</code> template thay raw HTTP path.
3. Chỉ giữ các status/outcome groups có ý nghĩa vận hành.
4. Giảm những bucket cardinality không cần thiết; cân nhắc native histogram khi hệ sinh thái hỗ trợ và đo được lợi ích thực tế.
5. Đặt giới hạn scrape/ingest theo chính sách có kiểm soát, không âm thầm drop metrics SLO quan trọng.
6. Chỉ sau đó chọn time/size retention dựa trên ingest rate còn lại.

Giảm retention size trong khi nguồn vẫn tạo vô số series chỉ làm **lịch sử mất sớm hơn**. Nó không giải quyết tại sao một pod xuất hàng triệu bộ nhãn mới mỗi giờ.

## 19. Recording rules và alerting rules có nằm trong retention?

Recording rule có thể tạo series mới:

~~~yaml
groups:
  - name: api-rate
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total[5m])
          )
~~~

Samples của <code>service:http_requests:rate5m</code> là **series được ghi vào cùng local TSDB**, nên cũng nằm trong phạm vi time/size retention như các samples scrape trực tiếp.

Nhưng chúng **không thay thế hoàn toàn** raw data:

- Một recorded rate đã tính sẵn có cửa sổ và interval cố định.
- Nhãn <code>instance/route</code> đã được <code>sum by</code> loại bỏ không thể hồi phục từ recorded series.
- Nếu raw data đã hết hạn, recorded series có thể còn một phần lịch sử tùy thời điểm tồn tại/metadata, nhưng không có cơ chế tự giữ lâu hơn với retention riêng trên cùng TSDB.
- Query recording metric có thể ít tốn CPU hơn, nhưng **không giảm** số bytes local nếu bạn vẫn ghi cả raw và recorded series; nó tạo thêm series.

**Alerting rules** đọc dữ liệu tại thời điểm đánh giá. Khi một cửa sổ PromQL dùng raw samples đã bị loại do retention, alert có thể không có dữ liệu; không thể giả định “không có lỗi” từ một vector rỗng.

## 20. Retention không phải downsampling

Retention theo thời gian hoặc dung lượng quyết định **lịch sử nào còn giữ**, không tự tạo mẫu tổng hợp 5 phút thay thế toàn bộ raw samples 15 giây khi dữ liệu cũ.

Phân biệt:

| Khái niệm | Tác động |
|---|---|
| **Scrape interval** | Tần suất nhận samples từ targets |
| **Recording rule** | Ghi thêm series đã tính theo lịch |
| **Retention** | Xóa các blocks cũ theo tuổi/dung lượng |
| **Compaction** | Hợp nhất blocks TSDB, tăng hiệu quả lưu/truy vấn; không tự tương đương downsampling nghiệp vụ |
| **Downsampling** ở hệ thống long-term | Có thể lưu rollups ở độ phân giải thấp hơn, tùy công nghệ |

Giữ 30 ngày không có nghĩa những ngày cuối được tự chuyển từ samples 15 giây thành “samples một giờ” như một chức năng mặc định của local Prometheus TSDB. Nếu cần dashboard lịch sử nhiều năm với độ phân giải khác nhau, thiết kế remote long-term storage, rollups/recording series có hợp đồng và chính sách retention riêng.

## 21. Remote storage và HA có retention riêng

~~~mermaid
flowchart LR
    T["Targets / exporters"] --> P1["Prometheus A<br/>local retention 15d"]
    T --> P2["Prometheus B<br/>local retention 15d"]
    P1 -->|remote write| REM["Long-term backend<br/>retention độc lập"]
    P2 -->|remote write| REM
    P1 --> S1["Snapshot/backup A"]
    P2 --> S2["Snapshot/backup B"]
    REM --> G["Grafana / query layer"]
    P1 --> G
    P2 --> G
~~~

Một thay đổi retention local tại Prometheus A:

- Không tự đổi retention của Prometheus B.
- Không gửi lệnh xóa tương ứng tới Thanos/Mimir/Cortex hoặc remote write backend.
- Không tự xóa object storage hay snapshots đã sao lưu.
- Không bảo đảm Grafana đang đọc Prometheus A; datasource có thể là query proxy/long-term store.
- Không thay chính sách dữ liệu/tombstones của remote backend.

Đôi khi Grafana vẫn hiển thị dữ liệu 90 ngày dù local Prometheus chỉ giữ 15 ngày, vì dữ liệu đến từ remote backend. Ngược lại, nếu query chỉ vào local TSDB, lịch sử >15 ngày có thể trống ngay cả khi remote đã lưu đủ. Chọn datasource **đúng phạm vi truy vấn** trước khi kết luận retention không hoạt động.

### Snapshots là một khoản mục riêng

Snapshot API tạo bản backup trong thư mục snapshots dưới data path. Snapshot nằm trên cùng volume **không tự biến thành một cơ chế long-term retention an toàn** và có thể chiếm thêm disk. Cần chuyển backup sang failure domain độc lập, kiểm tra restore, đặt retention/lifecycle riêng cho backups và không nhầm local TSDB retention với backup retention.

## 22. Tác động lên Grafana và PromQL

Giả sử local retention là 15 ngày:

~~~promql
# Xem 5xx rate trong cửa sổ 5 phút tại mỗi evaluation timestamp.
sum by (service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
~~~

Nếu Grafana chọn “Last 30 days” nhưng datasource chỉ có 15 ngày local, đường chart có thể trống ở nửa đầu. Điều đó **không chứng minh không có 5xx trước 15 ngày** — chỉ nói local TSDB không còn nguồn samples để tính tại các mốc ấy.

Khi chọn vùng ở ranh giới retention:

- <code>rate(counter[5m])</code> cần đủ raw samples trong cửa sổ; nếu phần đầu cửa sổ không còn, kết quả có thể khác hoặc vắng.
- <code>histogram_quantile</code> cần bucket/histogram samples; thiếu dữ liệu lịch sử làm quantile query rỗng hoặc không đại diện.
- <code>increase(counter[30d])</code> trên local 15 ngày **không** cho một tổng 30 ngày tin cậy chỉ vì expression có range selector 30d.
- Grafana có thể hiển thị <code>No data</code>; không nên ép thành số 0 rồi coi service khỏe mạnh.
- Một recording rule mới bật không tự backfill 30 ngày lịch sử dù local retention 30 ngày.

**Tập dữ liệu có sẵn quyết định điều bạn có thể chứng minh**. Khi thiết kế SLO report tháng, retention local phải đủ bao trùm cả thời gian đánh giá/độ trễ nhập dữ liệu hoặc báo cáo phải truy vấn kho dài hạn phù hợp.

## 23. Theo dõi disk thật, không chỉ đọc ngưỡng retention

Một policy tốt vẫn cần **cảnh báo sớm** về capacity. Khi có node exporter/volume metrics, có thể dựng các panel về tổng dung lượng, dung lượng còn dùng được và tốc độ cạn disk.

Ví dụ với Node Exporter (nhãn <code>mountpoint</code> minh họa, cần thay đúng path):

~~~promql
# GiB còn lại mà process không đặc quyền có thể dùng trên filesystem.
node_filesystem_avail_bytes{mountpoint="/var/lib/prometheus"} / 1024^3

# Tỷ lệ capacity đã sử dụng theo filesystem.
100 * (
  1 -
  node_filesystem_avail_bytes{mountpoint="/var/lib/prometheus"}
  /
  node_filesystem_size_bytes{mountpoint="/var/lib/prometheus"}
)

# Xu hướng còn đủ disk sau 24h? Chỉ là dự báo tuyến tính.
predict_linear(
  node_filesystem_avail_bytes{mountpoint="/var/lib/prometheus"}[6h],
  24 * 3600
) < 0
~~~

**Điều kiện:** metrics phải thật sự đo filesystem gắn volume TSDB. Ở Kubernetes, Node Exporter của host có thể không có mountpoint đúng PVC; nên dùng metrics volume từ kubelet/CSI, ví dụ <code>kubelet_volume_stats_available_bytes</code> và <code>kubelet_volume_stats_capacity_bytes</code> nếu cluster cung cấp, rồi lọc đúng PVC.

<code>predict_linear()</code> trên disk usage không dự báo chính xác những đợt compaction, snapshot, retention cleanup hoặc burst cardinality; nó là tín hiệu sớm, không phải giấy bảo đảm disk còn đủ. Nếu chỉ có 20 phút samples hoặc traffic vừa biến động đột ngột, kết quả sẽ càng kém ổn định.

### Panel cần theo dõi cùng nhau

| Panel | Chỉ tiêu | Vì sao hữu ích? |
|---|---|---|
| Disk free và usage | Bytes và % của **volume TSDB** | Capacity vật lý thực |
| Head series | <code>prometheus_tsdb_head_series</code> | Cardinality hiện tại |
| Ingest samples/giây | <code>sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))</code> | Tốc độ phát sinh bytes |
| Series churn | <code>rate(prometheus_tsdb_head_series_created_total[5m])</code> | Nhãn động/replica churn |
| Retention config | Time/size config hiệu lực | Contract đang vận hành |
| Dải thời gian blocks | Min/max time của loaded blocks | Quan sát historical horizon thực |
| Compaction/TSDB logs | Thành công/lỗi/duration | Nguyên nhân usage dao động |
| Snapshots/backup usage | Bytes của các thư mục backup | Tránh hiểu nhầm là TSDB blocks |

Nếu không đo được đầy đủ các tín hiệu này, không nên tuyên bố retention size đang bảo vệ filesystem một cách chắc chắn.

## 24. HTTP API chỉ đọc để xác minh retention

Các endpoint dưới đây **không xóa dữ liệu**; thay URL cho đúng target management và quyền truy cập. Không cần bật <code>--web.enable-admin-api</code> để gọi các status endpoints thông thường.

### Bước 1 — Phiên bản và trạng thái flags

~~~bash
# READ-ONLY: kiểm tra server/version trước khi chọn cú pháp cấu hình.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'

# READ-ONLY: xem command-line flags thực.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'
~~~

Nếu CLI flags retention không có hoặc được đánh dấu deprecated, đọc **cấu hình YAML hiệu lực** và tài liệu đúng phiên bản. Đừng suy <code>retention.time</code> bằng cách tìm một string trong lời mô tả Helm chart.

### Bước 2 — Cấu hình đang được load

~~~bash
# READ-ONLY: YAML config Prometheus hiện có hiệu lực, không có comments.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'

# READ-ONLY: runtime info, có thể có storageRetention/reloadConfigSuccess.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/runtimeinfo'
~~~

Trường <code>storageRetention</code> có mặt trong tài liệu ví dụ của một số phiên bản, nhưng **không cam kết mọi phiên bản đều trả cùng schema**, đặc biệt khi time/size được cấu hình đồng thời. Cần đối chiếu các fields đang được hỗ trợ cùng flags và logs của server.

### Bước 3 — Head cardinality

~~~bash
# READ-ONLY: thống kê head series, label values và những metric lớn.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb'
~~~

Response có thể có <code>headStats</code>, <code>seriesCountByMetricName</code>, <code>labelValueCountByLabelName</code> và <code>seriesCountByLabelValuePair</code>. Đây là **thống kê cardinality của TSDB**, không phải báo cáo đầy đủ số bytes của mọi block.

### Bước 4 — Phân tích loaded TSDB blocks theo thời gian

~~~bash
# READ-ONLY: API block metadata; có thể experimental/khác giữa versions.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb/blocks'
~~~

Ở các phiên bản có endpoint này, mỗi block có thể mang <code>ulid</code>, <code>minTime</code>, <code>maxTime</code> (**Unix milliseconds**), số series/samples/chunks và compaction level. Khi kiểm tra age, nhớ chuyển timestamps milliseconds về thời gian UTC; không nhầm seconds với milliseconds.

Đây là **endpoint experimental** với schema có thể đổi. Nếu server không hỗ trợ, dùng công cụ quan sát TSDB/Prometheus logs theo runbook, không tự động bật admin API và càng không sửa trực tiếp block files.

### Bước 5 — Đối chiếu truy vấn lịch sử

~~~bash
# READ-ONLY: query range ví dụ trên local Prometheus.
# Thay mốc start/end thành một khoảng có thể đã được ingest.
curl -fsS --get 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="prometheus"}' \
  --data-urlencode 'start=2026-12-01T00:00:00Z' \
  --data-urlencode 'end=2026-12-02T00:00:00Z' \
  --data-urlencode 'step=300s'
~~~

Kết quả có hay không còn phụ thuộc việc target thực sự có mặt, scrape thành công, labels, staleness và thời gian lịch sử. **No data không đủ để kết luận block đã bị retention xóa**, phải đối chiếu blocks/TSDB logs và một series được biết chắc tồn tại trước đó.

## 25. Đổi retention cần hiểu việc “áp dụng” và “xóa” là hai mốc khác nhau

Giả sử bạn đổi time retention từ 30 ngày xuống 7 ngày:

1. Cấu hình mới được validate và nạp vào Prometheus (qua reload hoặc rollout phù hợp phiên bản).
2. Giá trị retention hiệu lực thay đổi.
3. Background maintenance đánh giá các blocks nào đủ điều kiện.
4. Khi một block **hoàn toàn nằm ngoài** phạm vi 7 ngày và tới vòng cleanup phù hợp, block đó bị xóa.
5. Grafana, PromQL và recording/alerting rules có thể không còn truy vấn được những samples ấy.

Theo tài liệu cấu hình hiện hành, khi retention runtime-reloadable thay đổi, chính sách mới có thể được áp dụng ngay sau reload, nhưng block deletion sẽ xảy ra ở **block reload cycle tiếp theo** hoặc compaction; phần storage docs cũng lưu ý việc cleanup expired blocks có thể chậm. Không nhìn thấy disk giảm ngay trong giây đầu là điều bình thường.

### Chiều ngược lại: tăng retention không hồi sinh dữ liệu đã mất

Nếu local Prometheus đã giữ 7 ngày, rồi đổi thành 30 ngày:

- Các samples của ngày thứ 8–30 đã bị xóa trước đó **không tự xuất hiện trở lại**.
- Từ thời điểm đổi policy trở đi, Prometheus có thể giữ những blocks mới lâu hơn, nếu storage còn đủ và size policy không cắt trước.
- Muốn truy vấn lịch sử đã mất phải có remote store/backup khác hoặc quy trình restore tương thích; không nên giả định có thể khôi phục tất cả từ WAL.

**Giảm retention là một thay đổi làm mất lịch sử theo thời gian; tăng retention chỉ bảo vệ tương lai.** Đây là lý do phải có phê duyệt của chủ dashboard/SLO và kiểm tra backup trước khi thu hẹp chính sách.

## 26. Quy trình thay đổi cấu hình an toàn

Một quy trình cho Prometheus production:

| Giai đoạn | Việc thực hiện | Điều kiện PASS |
|---|---|---|
| **Khảo sát** | Xác định bản Prometheus, deployment owner, TSDB path/volume/datasource | Không nhầm giữa các replicas/clusters |
| **Baseline** | Ghi ingest rate, head series, disk usage, hiện trạng blocks, dashboards bị ảnh hưởng | Có số liệu trước thay đổi |
| **Yêu cầu** | Định nghĩa mục tiêu giữ ngày và giới hạn dung lượng, cam kết với SLO/troubleshooting | Owner và policy được phê duyệt |
| **Sizing** | Ước lượng bytes/sample + index/WAL/head + compaction buffer | Không đặt size bằng 100% volume |
| **Backup** | Snapshot/copy backup ra nơi độc lập khi thay đổi có thể mất lịch sử | Khôi phục thử được, RPO/RTO rõ |
| **Cấu hình** | Chọn YAML mới hoặc flags tương thích; thay qua GitOps/Helm/operator | Không có hai nguồn cấu hình trái ngược |
| **Validate** | <code>promtool check config</code> phiên bản tương thích | Không báo lỗi cú pháp/chế độ |
| **Rollout** | Reload config/rollout đúng quản trị | Runtime config/flags và logs xác nhận |
| **Quan sát** | Disk, WAL/head, blocks, query/alert data gaps, compaction failures | Không phá SLO hoặc không có khả năng restore |
| **Đóng change** | Ghi mốc hiệu lực, historical horizon và exception | Có evidence, owner chấp nhận |

Với bản hỗ trợ YAML reload:

~~~bash
# Ví dụ validation trên môi trường đã có tệp cấu hình.
promtool check config /etc/prometheus/prometheus.yml

# MUTATING CONFIG: chỉ khi đã có quyền, --web.enable-lifecycle và endpoint bảo vệ.
# Không gọi ở production nếu chưa qua change/rollout process.
curl -fsS -X POST 'http://127.0.0.1:9090/-/reload'
~~~

**Reload** khác **TSDB Admin API**. <code>/-/reload</code> cần được bật và bảo vệ theo chính sách lifecycle; nó nạp cấu hình, **không** phải lệnh yêu cầu xóa series chọn lọc. Nếu version dùng flags thay YAML, thay CLI thường đòi restart/rollout và giám sát replay WAL, readiness.

### Không chỉnh trực tiếp trên pod rồi hy vọng tồn tại mãi

Trong Kubernetes, config Prometheus có thể được reconcile từ Prometheus Operator/Helm. Sửa file ngay trong container có thể biến mất sau restart. Hãy thay tại nguồn cấu hình được quản lý, làm diff/approval và dùng cơ chế rollout của platform. Không tự chỉnh persistent blocks, WAL hoặc chạy Admin API delete chỉ để thấy disk giảm nhanh.

## 27. Trường hợp A — Giữ 30 ngày, size không chạm

Giả sử retention <code>time: 30d</code>, <code>size: 80GB</code>, lượng data tăng ổn định sau khi đã tính overhead ở khoảng 50 GiB/30d, trong khi WAL/head luôn nằm trong ngân sách và không có đột biến.

| Mốc | Tình trạng | Kết luận |
|---|---|---|
| Ngày 1 | Blocks đầu tiên hình thành | Còn quá sớm để kiểm tra hiệu quả 30d |
| Ngày 15 | Có khoảng 15 ngày dữ liệu | Size chưa chạm |
| Ngày 30 | Có khoảng 30 ngày, trừ sai lệch block/cleanup | Time retention chuẩn bị chi phối |
| Ngày 31 | Blocks đủ cũ dần được loại | Size không phải nguyên nhân mất dữ liệu |

Kết quả khác nhau nếu ingest giảm về 0 trong vài ngày: có thể không có samples ở những ngày đó. Đó là **không ingest**, không phải retention tự xóa riêng khoảng trống.

Để xác minh phải có các timestamp có dữ liệu thực, block min/max time, disk trend và runtime config; không chỉ vẽ một dashboard Last 30d rồi coi đường bị trống ở đầu là bằng chứng retention.

## 28. Trường hợp B — Size retention cắt lịch sử trước time limit

Một hệ thống có <code>time: 30d</code>, <code>size: 80GB</code>, nhưng ingest khoảng **3,2 GiB/ngày** chỉ tính một thành phần dữ liệu nén. Ước lượng 30 ngày đã cần khoảng 96 GiB, chưa tính các overhead khác.

~~~text
Ngân sách size: 80 GiB
Tốc độ tăng data thô giả định: 3,2 GiB/ngày
Số ngày ước lượng tối đa = 80 / 3,2 = 25 ngày
~~~

Đây **không phải kết quả đúng tuyệt đối của TSDB**: size calculation có WAL/head, compaction, index và churn, blocks bị xóa nguyên khối, nên lịch sử thực có thể ngắn hơn/dài hơn tùy thời điểm.

Khi người dùng yêu cầu dashboard xem đủ 30 ngày, không “sửa” bằng cách chỉ tăng <code>time: 90d</code> — size vẫn chạm trước. Những lựa chọn đúng bao gồm:

- Tăng dung lượng local volume (có kiểm soát).
- Giảm ingestion/cardinality không cần thiết.
- Thay đổi scrape interval nếu yêu cầu độ phân giải cho phép.
- Thiết kế remote long-term storage phục vụ lịch sử dài hơn.
- Điều chỉnh cam kết giữ lịch sử cho đúng với ngân sách và ưu tiên nghiệp vụ.

Đối chiếu SLO: nếu alert đánh giá 5 phút gần nhất, local 25 ngày chưa chắc ảnh hưởng tức thì; nhưng báo cáo trend 30 ngày và điều tra sự cố cũ **có thể mất dữ liệu**.

## 29. Trường hợp C — Disk đầy dù size cap đang bật

Ví dụ:

~~~text
Filesystem/PVC capacity:            100 GiB
Configured retention.size:          80 GiB
WAL/head tăng vọt:                 +15 GiB trong 2 giờ
Compaction đang ghi block mới:      +8 GiB tạm thời
Snapshot cùng volume:               +10 GiB
~~~

Trường hợp này có thể hết disk ngay cả khi Prometheus vừa xóa được một số blocks cũ. Policy retention chỉ có phạm vi **persistent TSDB blocks**, không quản lý snapshots, logs hoặc volume khác, và phải để head/WAL hoạt động.

**Cách xử lý đúng về thứ tự:**

1. Kiểm tra filesystem thật sự đầy, đúng PVC/mountpoint và lượng bytes còn lại.
2. Bảo vệ availability của Prometheus, kiểm tra ingest rate, churn, compaction và WAL.
3. Xác định có snapshot/backup/log nào chiếm dung lượng ngoài TSDB blocks hay không.
4. Nếu có thể, mở rộng volume hoặc thêm capacity an toàn trước khi chạy công việc I/O nặng.
5. Ngăn metrics tạo cardinality vô hạn tại nguồn; chỉ thay đổi scrape/metric relabeling có xét ảnh hưởng SLO.
6. Đánh giá giảm retention **như thay đổi có thể mất dữ liệu**, không phải một lệnh giải quyết tức thời.
7. Giám sát tiến trình, xác minh server khỏe và ghi nhận historical horizon bị ảnh hưởng.

**Không xóa thủ công WAL/head/block directories của Prometheus đang chạy.** Không bật Admin API delete_series để xóa tràn lan — nó có thể ghi tombstones trước khi giải phóng dung lượng vật lý và gây mất bằng chứng điều tra.

## 30. Lab A — Xác minh retention không cần sửa cấu hình

Lab này chỉ dùng **GET API**, phù hợp làm bài khảo sát trên môi trường được cho phép đọc.

### Bước 1 — Lấy version

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'
~~~

Ghi version, xác định nhánh tài liệu storage/config phù hợp. Nếu môi trường có proxy/TLS/auth, thay URL và xác thực theo chính sách, không tắt TLS verification.

### Bước 2 — Lấy config/flags

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/runtimeinfo'
~~~

Tạo bảng:

| Trường | Ghi nhận |
|---|---|
| Prometheus version | Phiên bản thực |
| Nguồn cấu hình | YAML mới, CLI flags cũ, Operator/Helm |
| Effective time retention | Kết quả xác minh |
| Effective size retention | Kết quả xác minh |
| Data path | Path server/container |
| Local disk/PVC | Capacity và bytes còn lại |
| Queried datasource | Local Prometheus hay remote query layer |

### Bước 3 — Kiểm tra head & blocks

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb'

# API block metadata có thể experimental, tùy version.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb/blocks'
~~~

Nếu endpoint <code>blocks</code> không có, ghi nhận <code>UNSUPPORTED</code> và dùng quy trình quan sát khác có sẵn; không đổi config server chỉ để thực hiện lab.

### Bước 4 — Query ingest rate từ dữ liệu server

~~~promql
sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))

prometheus_tsdb_head_series

rate(prometheus_tsdb_head_series_created_total[5m])
~~~

Kiểm tra self-scrape <code>up{job="prometheus"}</code> trước nếu các metrics không có. Đừng kết luận ingest=0 khi không match nhãn/metric.

### Bước 5 — Phân tích

Viết ngắn gọn:

1. Nếu chỉ bật time, cái gì bảo vệ disk khi ingest tăng?
2. Nếu size đang ở 90–95% PVC, liệu compaction buffer còn đủ?
3. Nếu có cả time và size, từ tốc độ ingest hiện tại **bên nào có thể chạm trước**?
4. Block oldest có nằm ngoài thời gian giữ không? Nó đã hoàn toàn quá hạn chưa?
5. Remote backend và dashboard query layer có retention khác không?

**PASS** khi bạn có bằng chứng đọc được về config/version/series/disk và mô tả các giới hạn đúng mà **không thay đổi dữ liệu TSDB**.

## 31. Lab B — So sánh ba chính sách trên một Prometheus sandbox

**Giới hạn an toàn:** mọi thay đổi cấu hình trong lab B chỉ được thực hiện trên **Prometheus thử nghiệm riêng**, dùng TSDB path/PVC không chứa dữ liệu nghiệp vụ và không liên kết tới Alertmanager production. Nếu không có sandbox, chỉ làm bài toán giấy và phần GET của lab A.

### Bước 1 — Xác nhận phiên bản và phương thức cấu hình

Trên một bản Prometheus hỗ trợ cấu hình YAML runtime reloadable, bạn có thể xây ba phương án:

~~~yaml
# Phương án A — chỉ giới hạn theo tuổi:
storage:
  tsdb:
    retention:
      time: 7d
      size: 0
~~~

~~~yaml
# Phương án B — chỉ giới hạn theo size:
storage:
  tsdb:
    retention:
      time: 0
      size: 10GB
~~~

~~~yaml
# Phương án C — cả hai:
storage:
  tsdb:
    retention:
      time: 7d
      size: 10GB
~~~

**Đây là ba mẩu config thay thế, không phải ba khối được nối liên tục trong một tệp**; hãy chèn đúng một <code>storage:</code> vào Prometheus config hoàn chỉnh của sandbox. Nếu bản Prometheus lab không hỗ trợ fields này, dùng CLI flags phù hợp hoặc nâng cấp theo quy trình; **không tự chèn YAML chưa được version hỗ trợ**.

### Bước 2 — Kiểm tra cấu hình

~~~bash
# Chạy trên hệ thống lab với đường dẫn thật của bạn.
promtool check config /etc/prometheus/prometheus.yml
~~~

Nếu báo lỗi schema, đọc docs tương ứng Prometheus version. Không cố “sửa” bằng cách xóa toàn bộ retention settings rồi kết luận lab đã xác minh.

### Bước 3 — Áp dụng trên sandbox

Dùng cơ chế reload/rollout của sandbox, kiểm tra kết quả bằng:

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/runtimeinfo'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb/blocks'
~~~

Không yêu cầu đợi đúng 7 ngày để chứng minh mỗi policy. Nếu sandbox chỉ mới chạy 20 phút, không có block 7 ngày tuổi để cleanup; lab có thể **chỉ xác nhận việc config được nạp và dự đoán tác động**, không chứng minh cơ chế xóa hoạt động.

Để kiểm chứng retention thực sự trong một bài thử nâng cao, phải dùng dữ liệu lịch sử synthetic và quy trình tạo blocks/backup được version hỗ trợ, tránh backfill dữ liệu chồng lấp lên head/WAL đang chạy. Không dùng TSDB production làm fixture.

### Bước 4 — So sánh rủi ro

| Câu hỏi | A: 7d | B: 10GB | C: 7d + 10GB |
|---|---|---|---|
| Có mục tiêu tuổi dữ liệu? | Có | Không | Có |
| Có ngân sách size? | Không | Có | Có |
| Có bảo đảm giữ đủ 7 ngày nếu ingest tăng? | Không, disk có thể đầy | Không | Không, size có thể chạm trước |
| Có bảo đảm disk không vượt 10GB? | Không | Không, vì head/WAL/compaction | Không, cùng nguyên nhân |
| Khi không còn new samples? | Blocks cũ dần hết tuổi | Size có thể không kích hoạt | Time vẫn có thể kích hoạt |
| Có cần capacity monitoring? | Có | Có | Có |

**PASS** khi diễn giải được các khác biệt và chọn đúng config theo mục tiêu, **không phải** khi xóa được nhiều blocks nhất.

## 32. Lab C — Bài toán sizing trước khi ký cam kết 30 ngày

Một đội đề xuất:

~~~text
Targets:              250
Series/target:        2.000
Scrape interval:      15s
Retention yêu cầu:    30 ngày
Storage volume:       100 GiB
Kế hoạch size cap:    80 GiB
Đơn giá nén giả định: 1,5 bytes/sample
~~~

### Bước 1 — Tính series và ingestion rate

~~~text
Active series ≈ 250 × 2.000 = 500.000
Samples/giây ≈ 500.000 / 15 = 33.333,33
~~~

### Bước 2 — Dự báo sample bytes trong 30 ngày

~~~text
30 ngày = 2.592.000 giây
Samples ≈ 33.333,33 × 2.592.000
        = 86.400.000.000 samples

Sample bytes ≈ 86,4 tỷ × 1,5
             = 129,6 tỷ bytes
             ≈ 120,7 GiB
~~~

Đây đã là **ước lượng samples nén** lớn hơn cả volume 100 GiB, **chưa cộng** index/WAL/head/compaction, vì vậy mục tiêu 30 ngày local **không khả thi** theo các giả định đang có.

### Bước 3 — Đánh giá các phương án

| Phương án | Tác động kỳ vọng | Điều phải kiểm tra |
|---|---|---|
| Giảm scrape 15s → 30s | Giảm khoảng một nửa lượng samples của những series scrape đều | SLO/alert vẫn đủ độ phân giải, rate windows đủ raw samples? |
| Giảm active series 500k → 250k | Giảm ingest và head cardinality | Không drop metrics/buckets cần cho SLO? |
| Nới volume 100 → 250 GiB | Có ngân sách local lớn hơn | Cost, compaction buffer, WAL, snapshots? |
| Dùng remote long-term storage | Lưu lịch sử 30 ngày ở backend riêng | Latency, retention/HA/backup tại remote? |
| Chỉ đổi <code>time: 30d</code> | Không làm tốc độ ingest nhỏ hơn | Disk vẫn có thể hết, nhất là khi không size cap |
| Chỉ tăng <code>size: 120GB</code> trên PVC 100 GiB | Tăng một ngưỡng cấu hình trên giấy | **Không giải quyết** capacity vật lý |

### Bước 4 — Xác minh mô hình

So dự báo với self-metrics thực (nếu có): <code>sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))</code>, head series và tốc độ tăng disk qua nhiều ngày. Nếu workload có peaks vào cuối tháng, cần dùng giá trị an toàn hơn số trung bình của một buổi sáng.

**Đáp án cốt lõi:** retention 30 ngày là yêu cầu lịch sử; muốn cam kết nó, phải có **capacity tương thích và ingestion có kiểm soát**, không thể chỉ chọn một con số <code>30d</code>.

## 33. Runbook khi retention không đạt kỳ vọng

### Kịch bản: “Đặt 30d nhưng chỉ query được 12d”

1. **Xác nhận datasource:** Grafana query local Prometheus hay một query proxy/remote backend?
2. **Xem config hiệu lực:** <code>storage.tsdb.retention.time</code>, <code>size</code>, flags và version.
3. **Kiểm tra có size cap kích hoạt trước không:** đối chiếu disk trend và block cleanup.
4. **Xem loaded block min/max times:** ghi oldest block; nếu dữ liệu đã mất do size, time 30d không hồi sinh nó.
5. **Xem selector:** metric/labels có bị đổi trong 12 ngày gần đây khiến query cũ không match không?
6. **Xem scrape/discovery:** target có thật sự thu dữ liệu ở các ngày cũ không?
7. **Xem ingestion/cardinality:** có thêm label động/histogram buckets dẫn tới data tăng không?
8. **Xem backup/remote:** dữ liệu dài hạn có ở nguồn khác không? Không dùng retention local để suy retention của remote.
9. **Đề xuất sửa:** giảm series, tăng storage hoặc chọn nguồn query long-term; xác nhận bằng tính toán.
10. **Ghi nhận lỗ hổng:** nếu dữ liệu đã bị xóa, nêu rõ phạm vi và ảnh hưởng reporting/SLO.

### Kịch bản: “Giảm retention nhưng disk không giảm ngay”

1. Xác nhận config đã load/reload thành công, không chỉ thay file trên Git.
2. Xác nhận blocks nào **đã hoàn toàn quá hạn**, không chỉ một phần.
3. Xem background retention/compaction logs, khoảng chờ cleanup.
4. Đo bytes của WAL, head, persistent blocks, snapshot và data khác trên cùng volume.
5. Xem ingestion rate trong lúc chờ: nếu write throughput lớn hơn lượng blocks được dọn, tổng disk vẫn có thể tăng.
6. Không xóa thủ công block dirs/WAL hoặc gọi Admin API xóa bừa.
7. Nếu gần hết dung lượng, ưu tiên ổn định capacity và giảm phát sinh data; escalate cho storage owner.
8. Chỉ đóng incident khi filesystem có margin và Prometheus query/scrape bình thường, không chỉ khi config báo <code>time: 7d</code>.

## 34. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra |
|---|---|---|
| Prometheus không nhận <code>storage.tsdb.retention</code> | Phiên bản cũ chưa hỗ trợ YAML retention | <code>buildinfo</code>, <code>promtool check config</code> |
| CLI nói retention 15d nhưng YAML đặt 30d | YAML field mới có precedence | <code>status/config</code>, flags, runtime info |
| Grafana chỉ thấy 10d dù time 30d | Size chạm trước hoặc datasource khác | Disk trend, loaded blocks, datasource |
| Disk đầy với size 80GB | WAL/head/churn/compaction/snapshots ngoài khả năng cleanup | Volume metrics, head series, WAL bytes |
| Xóa block không diễn ra ngay | Block chưa fully expired hoặc chờ background cleanup | <code>minTime/maxTime</code>, TSDB logs |
| Disk tăng trong compaction | Source blocks và output block cùng tồn tại tạm | Compaction duration, disk free margin |
| Retention >0 nhưng không có dữ liệu cũ | Metric không từng được scrape/labels đã đổi | Targets, query trên mốc cũ, labels |
| Tăng time retention không thấy dữ liệu đã mất | Retention không tự restore | Backup/remote, time of policy change |
| <code>rate(...[30d])</code> chỉ thấy local 15d | Range selector không tạo samples đã hết hạn | Kiểm tra datasource và data availability |
| Self-metric head samples tăng mạnh | Ingest throughput hoặc cardinality tăng | <code>head_series</code>, created_total, per-metric stats |
| <code>head_series</code> cao sau rollout | Label động/route ID/pod churn | <code>/api/v1/status/tsdb</code> |
| Snapshot chiếm hết PVC | Backup ở cùng failure domain, thiếu lifecycle | Snapshot inventory, off-node copy |
| Local đã xóa nhưng remote còn | Mỗi backend có retention riêng | Remote store/query layer |
| Alert “khỏi bệnh” sau khi data hết retention | Vector rỗng do thiếu samples | Raw/recorded metric coverage, scrape alert |
| Size/percentage config không load | Schema experimental/không tương thích | Check config, version, logs |
| NFS PV gặp lỗi TSDB | Filesystem không đáp ứng đặc tính POSIX cần thiết | Storage support matrix, logs/corruption |
| One-off delete API làm disk không giảm | Tombstones không phải giải phóng disk tức thời | TSDB maintenance, không xóa thêm mù quáng |

### Thứ tự xử lý khi production đang có nguy cơ đầy disk

**Đừng bắt đầu bằng lệnh xóa.** Thứ tự ưu tiên: xác minh filesystem thật → bảo đảm availability → xem ingestion/cardinality/WAL/snapshot/compaction → nới capacity hoặc giảm nguồn phát sinh nếu cần → đánh giá retention change/backup có phê duyệt → quan sát/đối chiếu thực tế. Trong tình huống ảnh hưởng dữ liệu quan trọng, ưu tiên chỉ dẫn khôi phục chính thức của hệ thống hơn mẹo xóa files trên Internet.

## 35. Bài tập tự đánh giá có đáp án

**1. Retention theo thời gian trả lời câu hỏi gì?**

**Đáp án:** local TSDB được cấu hình giữ lịch sử trong khoảng thời gian nào, với việc xóa theo **blocks đã hoàn toàn hết hạn**, không phải xóa từng sample đúng từng giây.

**2. Retention theo dung lượng có bảo đảm volume 100 GiB không bao giờ vượt 80 GiB nếu <code>size: 80GB</code>?**

**Đáp án:** không. WAL, head chunks, compaction, snapshots và files khác có thể khiến disk vượt mức ấy. Size retention không phải filesystem quota.

**3. Cả <code>time: 30d</code> và <code>size: 80GB</code> cùng có hiệu lực. Nếu size chạm khi chỉ có 18 ngày dữ liệu, có cần đợi tới ngày 30 mới xóa không?**

**Đáp án:** không. **Điều kiện nào chạm trước** có thể khiến blocks cũ bị loại sớm hơn.

**4. Nếu cả time và size đều không được cấu hình, local Prometheus Server thường mặc định bao nhiêu?**

**Đáp án:** **15 ngày** theo tài liệu chính thức; vẫn phải xác minh phiên bản và config của deployment thật.

**5. Trong cấu hình hiện hành, <code>retention.time: 0</code> nghĩa là gì?**

**Đáp án:** tắt time-based retention theo docs phiên bản hỗ trợ; không có nghĩa tự động giữ dữ liệu mãi vì size/đĩa vẫn có giới hạn.

**6. Trong cấu hình hiện hành, <code>retention.size: 0</code> nghĩa là gì?**

**Đáp án:** tắt size-based retention; data vẫn có thể bị dọn theo thời gian nếu time cap còn bật.

**7. Tại sao một sample cũ hơn 30 ngày vẫn có thể query được dù time retention 30d?**

**Đáp án:** sample nằm trong block chưa **fully expired**, hoặc cleanup chưa tới vòng xử lý. Retention xử lý theo block, không phải chính xác mỗi sample.

**8. Lúc compaction, vì sao disk có thể tăng tạm?**

**Đáp án:** có thể cần giữ **blocks nguồn và block đích** đồng thời cho tới khi cleanup an toàn.

**9. Prometheus khuyến nghị size retention tối đa khoảng bao nhiêu phần trăm disk được cấp?**

**Đáp án:** khoảng **80–85%** theo tài liệu tham khảo, để dự phòng 15–20% cho compaction; workload WAL/head lớn có thể cần margin hơn.

**10. Vì sao không thể chỉ giảm size retention để làm nhỏ WAL/head ngay tức thì?**

**Đáp án:** khi enforce size, Prometheus chủ yếu **xóa persistent blocks cũ**, còn WAL/head đang chứa samples cần thiết cho ingestion/replay.

**11. 500.000 active series được scrape mỗi 15s tạo khoảng bao nhiêu samples/giây?**

**Đáp án:** <code>500000/15 ≈ 33333</code> samples/giây trong mô hình mỗi series có một sample thành công mỗi scrape.

**12. 20.000 samples/s trong 15 ngày, 1,5 bytes/sample cần bao nhiêu dung lượng nén thô?**

**Đáp án:** <code>20.000 × 1.296.000 × 1,5 = 38,88 tỷ bytes ≈ 36,2 GiB</code>, chưa tính index/WAL/churn/compaction.

**13. Với 100 GiB volume, <code>size: 120GB</code> giải quyết disk pressure không?**

**Đáp án:** không. Ngưỡng retention lớn hơn capacity vật lý không tạo thêm disk.

**14. Khi đổi từ retention 7d sang 30d, samples của ngày thứ 20 đã bị xóa có tự quay lại không?**

**Đáp án:** không. Cần nguồn backup hoặc remote storage còn dữ liệu; tăng retention chỉ giữ lại dữ liệu tương lai lâu hơn.

**15. Local retention 15d có xóa những samples đã remote write tới long-term backend không?**

**Đáp án:** không tự động. Remote retention và policy xóa là phạm vi riêng.

**16. Local Prometheus A đổi retention. Replica B trong HA có tự đổi theo không?**

**Đáp án:** không trừ khi cùng management system triển khai chính sách đến B. Mỗi TSDB local có config thực riêng.

**17. Retention có tự hạ độ phân giải của samples 15s thành 1h cho ngày dữ liệu cũ không?**

**Đáp án:** không. Compaction local TSDB không tự tương đương downsampling nghiệp vụ; long-term storage/recording metrics cần thiết kế riêng.

**18. Vì sao label <code>user_id</code> làm giảm historical horizon khi size cap bật?**

**Đáp án:** rất nhiều giá trị label tạo rất nhiều series, tăng head/index/WAL và bytes ingest; size cap vì thế có thể dọn blocks lịch sử sớm.

**19. Nếu dashboard Last 30d chỉ hiện 15d, có thể kết luận service không hoạt động ở 15d đầu không?**

**Đáp án:** không. Có thể dữ liệu đã hết retention ở local datasource, labels/target thay đổi hoặc remote data nằm ở nguồn khác.

**20. Query <code>increase(counter[30d])</code> có phục hồi 30 ngày nếu local chỉ giữ 15 ngày không?**

**Đáp án:** không. Range selector không tự tạo raw samples đã bị xóa; kết quả có thể không đủ phạm vi cần báo cáo.

**21. Một recording rule có được hưởng retention 90d riêng trong cùng local TSDB không?**

**Đáp án:** không bằng cấu hình time/size retention chung; recording outputs cũng là TSDB series, không phải ngoại lệ tự động.

**22. Tại sao snapshot được tạo trong data path có thể làm tăng nguy cơ disk đầy?**

**Đáp án:** snapshot sử dụng thêm dung lượng ở cùng failure domain và có lifecycle riêng; TSDB retention không mặc định dọn snapshot như historical blocks.

**23. Cần dùng endpoint nào để xem thống kê head cardinality mà không xóa dữ liệu?**

**Đáp án:** <code>GET /api/v1/status/tsdb</code>, kết hợp self-metrics và metrics filesystem.

**24. Endpoint nào có thể hiển thị min/max time của từng loaded block?**

**Đáp án:** <code>GET /api/v1/status/tsdb/blocks</code> trên phiên bản hỗ trợ; đây là endpoint experimental, schema có thể đổi.

**25. Vì sao <code>promtool check config</code> thành công chưa đủ kết luận retention rollout thành công?**

**Đáp án:** validation chỉ kiểm tra cấu hình; còn phải load/reload/rollout và readback runtime config, metrics, TSDB blocks và disk behavior.

**26. Có nên xóa trực tiếp WAL/block files của Prometheus đang chạy khi disk 95%?**

**Đáp án:** không. Hành động đó có thể gây corruption hoặc mất dữ liệu; theo runbook khôi phục chính thức và ưu tiên capacity/ingestion.

**27. <code>percentage: 80</code> có luôn được hỗ trợ trên mọi bản Prometheus không?**

**Đáp án:** không. Tài liệu hiện hành đánh dấu chế độ này **experimental**; phải xác minh version/schema và điều kiện đọc filesystem size.

**28. Vì sao <code>predict_linear</code> trên disk free không bảo đảm dự báo chính xác trong một đợt compaction?**

**Đáp án:** xu hướng tuyến tính không mô tả tốt các thay đổi bậc thang của retention cleanup, snapshot hoặc compaction. Cần buffer và giám sát thực tế.

## 36. Checklist nghiệm thu chính sách retention

| Lĩnh vực | Câu hỏi/đầu ra cần xác minh |
|---|---|
| **Mục tiêu** | Cần bao nhiêu ngày history cho incident, SLO, báo cáo và audit? |
| **Phạm vi** | Local TSDB nào, replica nào, remote backend/datasource nào? |
| **Version** | Có hỗ trợ YAML <code>storage.tsdb.retention</code> và optional percentage không? |
| **Nguồn cấu hình** | YAML/CLI/Operator/Helm có xung đột hoặc precedence không? |
| **Giới hạn thời gian** | Mục tiêu tuổi dữ liệu, mặc định 15d, time disabled nếu đặt 0? |
| **Giới hạn dung lượng** | Size đã tính WAL/head nhưng chỉ xóa được persistent blocks? |
| **Cả hai** | Chính sách nào có thể chạm trước với ingestion hiện tại? |
| **Đơn vị** | B, GB/GiB và duration <code>d/h/m</code> được diễn giải đúng? |
| **Block granularity** | Đã xét full expiry, compaction và độ trễ cleanup? |
| **Ingestion** | Có sample rate và head series/churn đo thật? |
| **Chi phí** | Đã tính bytes/sample, index, WAL, chunks_head và snapshots? |
| **Buffer** | Size cap có dự phòng ít nhất khoảng 15–20% theo khuyến nghị, điều chỉnh theo workload? |
| **Cardinality** | Có ID nhãn động/bucket bùng nổ hoặc metric trùng lặp? |
| **Storage** | PV/local filesystem đủ ổn định và tương thích yêu cầu POSIX của TSDB? |
| **Backup** | Dữ liệu có thể cần restore trước khi giảm retention đã có snapshot/off-node backup? |
| **Version test** | <code>promtool check config</code> của bản tương ứng PASS? |
| **Rollout** | Reload/flags restart và operator reconciliation rõ ràng? |
| **Readback** | Config hiệu lực, oldest blocks, disk, query data cùng timestamp đã xác minh? |
| **Grafana/SLO** | Query quá khứ/recording/alerting hiểu đúng No data và retention horizon? |
| **Long-term** | Remote write/read, HA và backup có retention, quyền và SLA riêng? |
| **Recovery** | Có owner, changelog, rollback, disk incident runbook và mốc ngừng thao tác? |

## 37. Tài liệu tham khảo chính thức

Đọc tài liệu tương ứng **đúng phiên bản Prometheus đang vận hành** khi cấu hình hoặc thay đổi retention:

- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB layout, head/WAL, blocks, compaction, retention theo time/size, thứ tự điều kiện, buffer 80–85%, công thức sizing, snapshot và cảnh báo filesystem.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): phần <code>storage.tsdb.retention</code>, precedence với CLI flags cũ, runtime reload và trường <code>percentage</code> experimental.
- [Prometheus — Command-line prometheus](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): CLI flags <code>--storage.tsdb.path</code>, <code>--storage.tsdb.retention.time</code> và <code>--storage.tsdb.retention.size</code>, trạng thái deprecated theo release.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): <code>/api/v1/status/buildinfo</code>, <code>/status/config</code>, <code>/status/flags</code>, <code>/status/runtimeinfo</code>, <code>/status/tsdb</code>, <code>/status/tsdb/blocks</code>.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): cách reload config và điều kiện bảo vệ endpoint lifecycle.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): range selectors, lookback, staleness khi dữ liệu lịch sử vắng mặt.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): <code>rate</code>, <code>increase</code>, <code>predict_linear</code> và giới hạn khi thiếu samples.
- [Prometheus — Naming best practices](https://prometheus.io/docs/practices/naming/): giảm series churn, thiết kế nhãn và cardinality.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): recorded time series cũng ghi vào TSDB, lựa chọn tên/nhãn/cửa sổ.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): áp lực remote write và tác động ingestion/WAL.
- [Prometheus — Promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): validation config và công cụ TSDB hỗ trợ điều tra khi cần.

## 38. Kết luận

**Retention theo thời gian** giúp giới hạn tuổi lịch sử local TSDB; **retention theo dung lượng** giúp giới hạn ngân sách lưu trữ cho blocks bằng cách loại các blocks cũ nhất. Khi dùng cả hai, **điều kiện nào chạm trước có thể làm mất dữ liệu sớm hơn**. Không có cơ chế nào giữ chính xác từng sample tới một timestamp tuyệt đối: Prometheus dọn **blocks đã hoàn toàn đủ điều kiện**, theo các vòng maintenance và compaction trong nền.

Giới hạn size **không phải quota cứng của toàn bộ filesystem**: WAL, head chunks, compaction, snapshots và workload khác có thể làm disk vượt mức, thậm chí khi không còn blocks cũ để dọn. Sizing cần dựa trên **samples/giây × thời gian × bytes/sample** và cả cardinality, index, WAL/head, compaction buffer; khuyến nghị của Prometheus là giữ **khoảng 15–20% hoặc nhiều hơn** dung lượng dự phòng khi đặt size retention. Trong các phiên bản mới, hãy dùng cấu hình YAML <code>storage.tsdb.retention</code> khi được hỗ trợ; với bản cũ kiểm tra flags và precedence qua buildinfo/config/runtime.

Trước khi đổi retention production, hãy **đo ingestion và disk thật, kiểm tra version/config, dự báo historical horizon, backup dữ liệu có nguy cơ mất, validate/rollout có phê duyệt và readback từ TSDB/Grafana**. Nếu mục tiêu là 30 ngày nhưng volume không đủ, không thể giải quyết bằng cách tăng <code>time: 30d</code> trên giấy: phải giảm cardinality/ingest, cấp thêm dung lượng hoặc đưa lịch sử dài hạn sang backend có retention phù hợp. Cách này giúp Prometheus tiếp tục cung cấp dữ liệu đáng tin cậy cho PromQL, recording/alerting rules và điều tra sự cố.
