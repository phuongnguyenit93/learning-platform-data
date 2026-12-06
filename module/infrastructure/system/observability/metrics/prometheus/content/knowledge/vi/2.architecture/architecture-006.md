# Mỗi máy Prometheus tự quản dữ liệu cục bộ và tác động đến thiết kế dự phòng

Prometheus được thiết kế theo nguyên tắc **mỗi server có vòng đời thu thập, lưu trữ và truy vấn riêng**. Một server tự khám phá target, scrape endpoint metrics, ghi mẫu vào TSDB trên đĩa của chính mình, chạy PromQL, recording rules và alerting rules. Nếu triển khai hai máy Prometheus cùng giám sát một tập dịch vụ, **chúng không tự đồng bộ các block TSDB, WAL hoặc lịch sử scrape với nhau**.

Bài học thuộc chương **Kiến trúc** của **OBSERVABILITY_METRICS_PROMETHEUS**. Đây là nền tảng để vận hành Prometheus từ discovery, relabeling, labels, rules, TSDB, PromQL đến Grafana, xử lý hiệu năng và cardinality. Mục tiêu là lý giải điều xảy ra khi một Prometheus hoặc ổ đĩa của nó hỏng và lựa chọn dự phòng phù hợp cho **thu thập, dữ liệu lịch sử, truy vấn và cảnh báo**.

## 1. Vòng đời dữ liệu của một Prometheus độc lập

~~~mermaid
flowchart TB
  SD["Service discovery / static targets"] --> REL["Target relabeling"]
  REL --> SCR["Prometheus A: scrape /metrics"]
  SCR --> MREL["Metric relabeling"]
  MREL --> HEAD["TSDB Head + WAL của A"]
  HEAD --> BLOCK["Blocks / index / retention của A"]
  BLOCK --> QUERY["PromQL / recording rules"]
  QUERY --> GRAF["HTTP API / Grafana"]
  QUERY --> ALERT["Alerting rules / Alertmanager"]
  HEAD --> RW["Remote write nếu cấu hình"]
  RW --> REMOTE["Remote storage ngoài Prometheus"]
~~~

Một lần thu thập đi qua các bước chính:

1. **Khám phá target:** dùng cấu hình tĩnh, Kubernetes service discovery hoặc nguồn được hỗ trợ để xác định các endpoint cần theo dõi.
2. **Relabel target:** giữ/bỏ target, đổi địa chỉ hoặc gắn nhãn dựa trên metadata trước khi scrape.
3. **Scrape:** gửi HTTP request đến ứng dụng hoặc exporter, nhận các mẫu chuỗi thời gian. Một target có thể có nhiều series với cùng metric name nhưng khác label.
4. **Relabel metric:** có thể loại bỏ hoặc điều chỉnh mẫu đã scrape trước khi ingest.
5. **Ingest cục bộ:** ghi mẫu vào cấu trúc đang hoạt động trong bộ nhớ và WAL trên đĩa; các block dữ liệu được tạo, compact và quản lý theo retention.
6. **Truy vấn/đánh giá rules:** PromQL và rules đọc tập dữ liệu mà chính server đang có.
7. **Giao tiếp bên ngoài:** gửi alert tới Alertmanager, gửi mẫu qua remote write hoặc trả HTTP API cho Grafana.

Nếu có Prometheus B, B thực hiện lại **toàn bộ chu trình trên** với lịch scrape, RAM, CPU, WAL, TSDB, lỗi mạng, quyền discovery và retention riêng. Tên metric và nhãn có thể giống nhau giữa A và B nhưng mẫu được ghi lại không phải những bản sao đồng bộ theo từng byte.

### 1.1. Cục bộ không đồng nghĩa ổ đĩa chỉ có một máy vật lý

Cục bộ là **quyền sở hữu dữ liệu của một tiến trình Prometheus**:

- Thư mục lưu trữ do tham số **--storage.tsdb.path** xác định.
- Head/WAL lưu phần dữ liệu gần đây; block, index và metadata phục vụ lưu trữ và truy vấn.
- Retention theo thời gian hoặc dung lượng được áp dụng cho từng TSDB.
- Server có thể dùng persistent volume (PVC) trong Kubernetes, nhưng **mỗi replica cần một volume riêng**.
- Một query chỉ chạy trên Prometheus A không tự truy vấn các block nằm trên máy B.

Không được cho hai Prometheus đang chạy cùng ghi vào một TSDB path hoặc một PVC chung với kỳ vọng chúng hình thành cluster. TSDB cục bộ không được thiết kế như một kho có hai writer độc lập; làm vậy có nguy cơ lỗi khóa, dữ liệu sai hoặc corruption.

### 1.2. Tại sao A và B không có mẫu giống hệt nhau?

Giả sử checkout xuất Counter **http_requests_total**. A scrape lúc 12:00:00 khi giá trị bằng 1.000, B scrape lúc 12:00:04 khi giá trị bằng 1.005. Sau 15 giây, hai máy lại có thể nhận giá trị khác nhau. Dù cả hai cùng scrape target, **timestamp và giá trị mỗi lần scrape có thể chênh lệch**. Lệnh **rate()** ở hai máy có thể trả kết quả hơi khác nhau mà không hề có lỗi.

~~~text
checkout:8000/metrics
   |                       |
   +-- scrape 12:00:00 --> Prometheus A --> TSDB A
   |
   +-- scrape 12:00:04 --> Prometheus B --> TSDB B

TSDB A: counter=1000 lúc 12:00:00
TSDB B: counter=1005 lúc 12:00:04
~~~

Do đó, hệ thống truy vấn hợp nhất cần hiểu hai chuỗi này đại diện cho cùng mục tiêu quan sát và biết cách **deduplicate** hoặc chọn replica phù hợp. Cộng cơ học hai lần **rate()** của A và B có thể làm lưu lượng ứng dụng bị đếm gấp đôi.

## 2. Local TSDB lưu những gì?

| Thành phần | Chức năng | Khi gặp sự cố |
|---|---|---|
| **Head** | Dữ liệu gần đây đang được ingest và truy vấn | Dữ liệu chưa đưa vào block cần khôi phục sau khởi động lại |
| **Write-ahead log (WAL)** | Ghi nhật ký phục vụ phục hồi dữ liệu head sau một số dạng crash | WAL giúp phục hồi nếu volume còn; không khôi phục được dữ liệu khi mất cả volume |
| **Block** | Lưu các chunks, index và metadata theo khoảng thời gian; các block được compact | Mất volume có thể mất lịch sử cục bộ chưa được sao lưu |
| **Retention** | Giới hạn khoảng thời gian/kích thước dữ liệu | Dữ liệu bị loại theo chính sách của từng instance |
| **Query engine** | Đọc các chuỗi hiện diện trên local TSDB | Không tự tìm dữ liệu chỉ có trong TSDB của máy khác |

WAL là cơ chế phục hồi **tại chỗ**, không phải bản sao WAL sang Prometheus B. Việc A có thể phục hồi các mẫu gần đây sau restart **không** có nghĩa A nhận lại mọi sample mà B đã scrape trong lúc A tắt. Nếu ổ đĩa hỏng hoàn toàn, cả WAL và block trên ổ đó có thể mất.

Ba giới hạn kiến trúc quan trọng:

- **Không có replication ngang hàng mặc định** giữa các TSDB Prometheus độc lập.
- **Không có leader election/quorum cho các local TSDB** để đồng thuận một chuỗi dữ liệu.
- **Không có backfill tự động từ B sang A** sau khi A hỏng rồi chạy lại.

Federation, remote write, backup và hệ thống như Thanos hoặc Grafana Mimir có thể giúp truy vấn/dự phòng theo cách riêng, nhưng không thay đổi ba giới hạn trên nếu chưa cấu hình thêm các thành phần tương ứng.

## 3. Một sự cố ảnh hưởng đến những tầng nào?

| Sự cố | Prometheus A | Prometheus B | Hệ quả |
|---|---|---|---|
| A ngừng 10 phút, B còn chạy | Không scrape, query hoặc evaluate rules khi tắt | Vẫn scrape và evaluate rules B | Có thể tiếp tục giám sát qua B; A có khoảng trống riêng |
| A restart, giữ nguyên volume | Có thể recover dữ liệu từ WAL/block | Tiếp tục độc lập | A không được B tự bù phần lịch sử bỏ lỡ |
| Mất toàn bộ volume A | Mất các mẫu chỉ còn trên volume A | Lịch sử trên volume B còn nếu độc lập | Tính bền dữ liệu phụ thuộc B hoặc backup/backend ngoài |
| Cả hai ở cùng node, node hỏng | Dừng | Dừng | Hai process không tạo HA cho lỗi node |
| Target checkout hỏng | Thấy **up=0** nếu target vẫn được cấu hình | Thường thấy **up=0** tương tự | HA Prometheus không sửa được lỗi target |
| Đường mạng A → target lỗi | Có thể thấy **up=0** | Có thể thấy **up=1** | Số liệu phản ánh hai đường mạng khác nhau |
| Remote write endpoint không nhận | TSDB A có thể vẫn ingest cục bộ | TSDB B có thể vẫn ingest cục bộ | Kho ngoài thiếu/chậm mẫu dù local vẫn khỏe |

Cần tách bốn mục tiêu vận hành:

- **High availability:** một máy hỏng thì còn đường truy vấn/cảnh báo hoạt động?
- **Durability:** mất ổ đĩa vẫn giữ được bao nhiêu dữ liệu lịch sử?
- **Continuity:** đồ thị có xem được liên tục trong thời gian failover hay mất đoạn?
- **Alert reliability:** sự cố còn được phát hiện và thông báo không bị nhân đôi không cần thiết?

**Hai Prometheus cùng scrape chỉ giải quyết một phần của các mục tiêu này**. Nếu Grafana chỉ kết nối A, A hỏng thì Grafana vẫn lỗi dù B còn sống. Nếu A và B chạy rules giống nhau nhưng gửi alerts với nhãn replica khác nhau, Alertmanager có thể coi đó là hai alerts riêng.

## 4. Thiết kế HA cơ bản: hai Prometheus cùng scrape

Mô hình phổ biến là **hai replica độc lập cùng giám sát toàn bộ target**. Đặt mỗi máy và volume vào các failure domains khác nhau nếu hạ tầng cho phép.

~~~mermaid
flowchart TB
  subgraph T["Targets chung"]
    X["checkout-1 /metrics"]
    Y["checkout-2 /metrics"]
  end
  subgraph AA["Node / zone A"]
    PA["Prometheus A"] --> DA[("TSDB A")]
  end
  subgraph BB["Node / zone B"]
    PB["Prometheus B"] --> DB[("TSDB B")]
  end
  X --> PA
  X --> PB
  Y --> PA
  Y --> PB
  PA --> Q["Query / failover / dedup layer"]
  PB --> Q
  Q --> GF["Grafana"]
  PA --> AM["Alertmanager"]
  PB --> AM
~~~

Yêu cầu để mô hình phát huy tác dụng:

1. A và B cùng nhận danh sách target từ các nguồn discovery đáng tin cậy; cấu hình scrape và relabeling nhất quán.
2. Mỗi replica có **storage path và PVC riêng**, tránh dùng chung node hoặc zone nếu cần chịu lỗi vùng đó.
3. Mỗi replica tự chạy các rule cần dự phòng; quy tắc dedup alert phải được xác định.
4. Grafana hoặc API consumers cần đường **query failover**, tốt hơn là query layer biết **HA dedup** nếu muốn chuỗi thời gian hợp nhất.
5. Phải chấp nhận **lưu lượng scrape/ingest tăng**: mỗi target phục vụ A và B; mỗi máy giữ một bản series riêng.

### 4.1. Ví dụ prometheus-a.yml

~~~yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: production-vn
    replica: prom-a

rule_files:
  - /etc/prometheus/rules/*.yml

scrape_configs:
  - job_name: checkout
    static_configs:
      - targets:
          - checkout-1:8000
          - checkout-2:8000
        labels:
          service: checkout
          environment: production

  - job_name: linux_nodes
    static_configs:
      - targets:
          - node-1:9100
          - node-2:9100
~~~

Cấu hình của B có **cùng các job, targets và rule files**, nhưng đổi nhãn replica:

~~~yaml
# Đây chỉ là phần khác nhau ở cấu hình B, không phải file hoàn chỉnh.
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s
  external_labels:
    cluster: production-vn
    replica: prom-b
~~~

Địa chỉ host trong ví dụ chỉ là giả định; triển khai thật cần DNS và network policy cho phép cả hai scraper đến target. Kiểm tra cấu hình bằng **promtool check config** và kiểm tra mục **Status → Targets** trên **từng** replica.

### 4.2. Tác dụng của external_labels

Hai nhãn có vai trò khác nhau:

- **cluster=production-vn:** nhóm HA logic mà dữ liệu thuộc về.
- **replica=prom-a/prom-b:** định danh nguồn scrape cụ thể để hệ thống bên ngoài phân biệt các bản sao.

**external_labels** được thêm khi Prometheus giao tiếp với các hệ thống bên ngoài như remote storage, federation và đường alerting phù hợp. Chúng **không tự động hiện diện trong PromQL truy vấn local TSDB**, trừ khi các nhãn cũng được tạo theo đường khác. Vì vậy, khi xem **up{job="checkout"}** trên local Prometheus, có thể chưa thấy label **replica**; nhưng khi mẫu được gửi ra backend dùng HA dedup, label replica giúp nhận diện nguồn.

Nếu cùng một metric từ A và B đi vào kho tập trung với hai bộ label khác nhau, kho sẽ thấy hai time series trước khi dedup. Một biểu thức **sum(rate(http_requests_total[5m]))** trên cả hai nguồn mà không dedup có thể **đếm gấp đôi request thực tế**. Nếu xóa replica label trước khi ingest vào hệ thống nhận chưa được thiết kế cho mẫu HA, dữ liệu lại có nguy cơ xung đột hoặc trùng thời gian. Quy tắc đúng phụ thuộc backend và phải thống nhất **external labels + cấu hình HA receiver/query**.

### 4.3. HA khác sharding

**HA scrape:** A và B **đều scrape tất cả target** để một máy hỏng máy khác vẫn đo được.

**Sharding:** A scrape nhóm target X, B scrape nhóm Y để chia tải. Khi A hỏng, nhóm X không có scraper dự phòng nếu không triển khai thêm.

~~~text
HA:
  prom-a --> targets X, Y
  prom-b --> targets X, Y

Sharding đơn thuần:
  prom-a --> targets X
  prom-b --> targets Y

Sharding + HA:
  shard-X: prom-x1 và prom-x2 cùng scrape X
  shard-Y: prom-y1 và prom-y2 cùng scrape Y
~~~

Không dùng từ “hai replica” để khẳng định HA nếu thực chất mỗi máy chỉ thu một nửa target. Quyết định số shard và số replica mỗi shard cần dựa trên tải, ranh giới lỗi và yêu cầu tiếp tục thu thập.

## 5. Truy vấn và hiển thị khi một máy hỏng

Giả sử Grafana đặt datasource đến **http://prom-a:9090**. Nếu A tắt, dashboard có thể không tải dữ liệu dù B còn chạy. Sự tồn tại của B không tự sửa URL hoặc cấu hình datasource của Grafana.

| Cách triển khai | Đáp ứng được | Hạn chế |
|---|---|---|
| Chuyển datasource thủ công sang B | Khôi phục query bằng thao tác vận hành | Phụ thuộc người vận hành; lịch sử A/B không giống hệt nhau |
| Load balancer có health check | Giữ một URL và chuyển sang replica còn sống | Chỉ chọn nguồn, không hợp nhất lịch sử hoặc khử bản sao |
| Query layer có HA dedup | Hợp nhất series từ các replica cho Grafana/API | Cần thêm dịch vụ và cấu hình replica labels |
| Remote backend có query API và HA ingest | Có thể truy vấn dữ liệu dài hạn, nhiều nguồn | Cần kiểm soát tính bền dữ liệu và chi phí backend |

Một reverse proxy hoặc load balancer đơn thuần **không phải cơ chế merge TSDB**. Khi A và B có các khoảng lịch sử khác nhau, chuyển từ A sang B có thể làm đồ thị thay đổi hoặc thấy một khoảng dữ liệu trước đó bị thiếu trên A.

### 5.1. Các thành phần bên ngoài giúp mở rộng kiến trúc

- **Thanos Sidecar, Store, Query và object storage:** có thể kết hợp dữ liệu từ nhiều Prometheus và lưu block dài hạn; query layer có chế độ dedup dựa trên replica labels khi được cấu hình thích hợp.
- **Thanos Receive hoặc một backend remote write:** nhận mẫu từ Prometheus để lưu trữ/truy vấn ngoài local TSDB.
- **Grafana Mimir và các hệ thống tương thích:** cung cấp mô hình lưu trữ và truy vấn tập trung hoặc phân tán, với cơ chế quản lý HA ở phía receiver tùy triển khai.

Các sản phẩm đó có kiến trúc riêng. Chúng không làm hai tiến trình Prometheus cùng sở hữu một WAL hoặc khiến A tự tải những sample bị thiếu từ B.

### 5.2. Federation không phải bản sao lưu

Prometheus federation cho phép một server khác scrape **một tập series được chọn** từ endpoint **/federate**. Nó hữu ích để gom số liệu từ các vùng hoặc lớp giám sát, nhưng không tự chuyển toàn bộ lịch sử block và không khôi phục mọi mẫu trong khoảng downtime của server nguồn. Không thay kế hoạch backup TSDB bằng một job federation.

## 6. Recording rules và alerting rules trong mô hình dự phòng

### 6.1. Recording rules được tính ở từng replica

Recording rule chạy trên A ghi **series kết quả vào TSDB A**. Cùng một rule chạy trên B ghi kết quả riêng vào **TSDB B**. Hai kết quả có thể hơi khác nhau do lịch scrape và tập sample nhận được.

~~~yaml
groups:
  - name: checkout-recordings
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="checkout"}[5m])
          )
~~~

Nếu A hỏng, recording rule trên A ngừng tính; B tiếp tục tính theo các sample nó có. Khi đẩy series đã ghi vào kho tập trung, hệ thống nhận phải biết đây có thể là **hai bản của cùng một recording rule** để tránh đếm trùng. Không nên giả định file rules được triển khai hai nơi thì chỉ được đánh giá một lần.

### 6.2. Tránh cảnh báo trùng khi hai replica gửi tới Alertmanager

Giả sử cả hai replica có alerting rule:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutScrapeDown
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Không scrape được target checkout"
~~~

Khi target hỏng, A và B có thể cùng tạo một alert. Alertmanager khử trùng dựa trên **tập label của alert nhận được**. Nếu A gửi label **replica=prom-a**, còn B gửi **replica=prom-b**, hai alert có bộ nhãn khác nhau và có thể được xử lý như hai alert khác nhau.

Một phương án thường dùng là giữ replica label khi gửi mẫu tới remote storage, nhưng **loại replica label ở đường alert**:

~~~yaml
alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: replica
~~~

Đây là ví dụ cho tình huống hai alert HA thật sự tương đương. Cần so sánh **toàn bộ nhãn cuối cùng** của alert; các nhãn **cluster**, **service**, **severity** vẫn phải được giữ để định tuyến đúng. Nếu hai replica quan sát hai lỗi khác nhau, có thể cần alert riêng để biết chính xác nguồn lỗi.

**HA Alertmanager là một bài toán riêng.** Hai Prometheus gửi tới một Alertmanager đơn lẻ vẫn phụ thuộc vào khả năng hoạt động của Alertmanager đó. Với nhu cầu HA cảnh báo, triển khai cụm Alertmanager và cấu hình kết nối/định tuyến phù hợp.

## 7. Remote write, snapshot và retention giải quyết các nhu cầu khác nhau

### 7.1. Remote write không phải đồng bộ TSDB ngang hàng

Mỗi Prometheus có thể vừa ghi local TSDB vừa gửi mẫu sang hệ thống khác qua **remote_write**:

~~~yaml
global:
  external_labels:
    cluster: production-vn
    replica: prom-a

remote_write:
  - url: https://metrics-backend.example.net/api/v1/write
    queue_config:
      max_shards: 20
      capacity: 5000
~~~

Địa chỉ và tham số queue là ví dụ, phải điều chỉnh theo backend, throughput và phiên bản đang dùng.

Đường remote write thường dùng hàng đợi, retries và dữ liệu WAL để gửi mẫu ra ngoài. Nếu backend ngoài bị gián đoạn, backlog có thể tăng; khi gián đoạn kéo dài hoặc dữ liệu cục bộ không còn giữ được phần cần gửi, **có nguy cơ mất một số mẫu ở hệ thống nhận**. Đường query local vẫn có thể hoạt động nếu Prometheus tiếp tục ingest và đĩa còn tài nguyên.

Không suy luận rằng khi A bị xóa đĩa, remote write sẽ **tự tải dữ liệu ngược lại vào TSDB A**. Remote write là đường xuất dữ liệu; bootstrap/restore TSDB và remote query là những chức năng riêng nếu có.

### 7.2. Snapshot để khôi phục khi mất đĩa

Prometheus có endpoint quản trị tạo snapshot của dữ liệu TSDB; cần bật admin API mới sử dụng được:

~~~bash
# Minh họa cách khởi động Prometheus:
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/var/lib/prometheus \
  --web.enable-admin-api

# Tạo snapshot bằng API từ nơi có quyền truy cập:
curl -X POST http://localhost:9090/api/v1/admin/tsdb/snapshot
~~~

Snapshot được tạo trong vùng lưu trữ Prometheus; việc tạo snapshot **chưa phải là bản backup an toàn** nếu nó vẫn nằm trên chính volume có nguy cơ hỏng. Cần sao chép snapshot tới storage độc lập, giới hạn quyền API quản trị và **thử phục hồi** trong môi trường phù hợp. Với dữ liệu gần nhất ở head, phải hiểu tùy chọn API có đưa head vào snapshot hay không vì điều đó ảnh hưởng RPO.

Sao chép tùy ý những file trong thư mục TSDB khi server đang ghi có thể tạo một bản backup không nhất quán. Dùng snapshot API hoặc một cơ chế snapshot filesystem được thiết kế để bảo đảm tính nhất quán và kiểm thử restore.

### 7.3. Retention tại mỗi server

Ví dụ chạy Prometheus với chính sách lưu local 15 ngày:

~~~bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/var/lib/prometheus \
  --storage.tsdb.retention.time=15d
~~~

Prometheus A có chính sách retention và mức dùng đĩa riêng; B cũng vậy. Khi dữ liệu cũ bị loại khỏi A, **không tự truy vấn được trên A** nữa. Nếu hệ thống cần xem dữ liệu nhiều tháng, phải bố trí retention đủ dài trên nơi truy vấn hoặc một backend lưu trữ dài hạn riêng.

Có thể giới hạn retention theo dung lượng theo khả năng phiên bản; khi cấu hình, phải để khoảng trống an toàn cho WAL, head, compaction và những đột biến cardinality. Đừng cấp đúng bằng mức dung lượng block ước lượng rồi để filesystem đầy.

## 8. Chọn dự phòng dựa trên RTO, RPO và vùng lỗi

- **RTO (Recovery Time Objective):** thời gian tối đa chấp nhận mất khả năng truy vấn/cảnh báo trước khi khôi phục.
- **RPO (Recovery Point Objective):** lượng dữ liệu gần nhất chấp nhận mất khi gặp sự cố.
- **Failure domain:** phạm vi có thể hỏng cùng lúc, ví dụ tiến trình, node, volume, vùng khả dụng hoặc mạng liên vùng.

Giả sử một tổ chức đặt yêu cầu mất một máy vẫn truy vấn được metrics trong vài phút. Khi đó hai Prometheus cùng scrape, đặt ở node/zone khác nhau, và query failover là lựa chọn phù hợp hơn hai process trên cùng một node. Tuy nhiên yêu cầu **không mất dữ liệu lịch sử khi xóa cả hai volume** cần thêm bảo vệ ở backend dài hạn/backup và failure domain tách biệt.

| Phương án | Mất một process Prometheus | Mất một volume | Truy vấn lịch sử |
|---|---|---|---|
| **Một Prometheus + local TSDB** | Scrape/query/rules dừng | Có nguy cơ mất lịch sử chỉ còn trên volume đó | Giới hạn bởi local retention |
| **Hai Prometheus + volume độc lập** | Replica còn lại vẫn scrape và evaluate rules | Bản ghi trên replica còn lại có thể còn | Dữ liệu và retention khác nhau giữa replicas |
| **Hai Prometheus + query HA/dedup** | Có thể truy vấn qua replica khỏe | Có thể dùng dữ liệu của replica còn lại | Cần bảo đảm query layer và nguồn dữ liệu vẫn phục vụ |
| **HA scrape + backend lưu trữ dài hạn** | Có thể tiếp tục ingest/truy vấn nếu backend cũng khả dụng | Bản ghi đã gửi/lưu ở ngoài còn tùy độ bền backend | Có thể kéo dài hơn local retention |
| **Backup snapshot định kỳ** | Không tự giúp query/scrape liên tục | Có thể phục hồi từ bản backup | Chỉ truy cập sau khi restore bằng quy trình phù hợp |

**Ví dụ RPO:** nếu chỉ backup snapshot mỗi 6 giờ và volume bị mất trước lần backup tiếp theo, những mẫu mới hơn snapshot gần nhất có thể không khôi phục được từ backup đó. Có B đang scrape giảm rủi ro đối với khả năng giám sát, nhưng không mặc nhiên đồng nghĩa RPO bằng 0 cho mọi loại sự cố.

## 9. Dự phòng làm tăng tải và chi phí như thế nào?

Khối lượng mẫu ingest gần đúng cho một Prometheus:

~~~text
samples_per_second ≈ tổng theo job của
  (số target × số active series mỗi target) / scrape_interval_giây
~~~

Ví dụ có **100 targets**, mỗi target xuất khoảng **500 series**, thời gian scrape **15 giây**:

- Một server có khoảng **50.000 active series** với giả định labels và target ổn định.
- Một server có khoảng **3.333 samples/giây**, tương đương **288 triệu samples/ngày**.
- Hai replica cùng scrape tạo tổng cộng khoảng **576 triệu samples/ngày trên hai TSDB**, chưa tính recording rules, biến động nhãn hoặc dạng mẫu phức tạp.

Đây là **phép ước lượng để lập kế hoạch**, không phải số đo thực tế. Dung lượng lưu phụ thuộc độ nén, WAL/head, index, churn, retention, số nhãn và loại dữ liệu. **Native histogram samples** có thể chứa nhiều buckets trong một mẫu nên không nên dùng một hằng số bytes/sample cho mọi metric.

Những lưu ý khi tăng quy mô:

1. **Cardinality theo nhãn:** nhãn như **user_id**, **request_id**, URL động và email có thể nhân số series; hai replica còn nhân chi phí ingest cho các series đó.
2. **Scrape interval:** giảm từ 30 giây xuống 15 giây thường làm tăng xấp xỉ gấp đôi số mẫu theo thời gian nếu mọi yếu tố khác giữ nguyên.
3. **Recording rules:** các series mới do rules tạo cũng chiếm local TSDB và có thể được remote write.
4. **Remote storage và HA dedup:** hai replica có thể tạo hai luồng gửi; backend phải có năng lực nhận và chính sách dedup tương ứng.
5. **Vùng lỗi:** hai volume trên cùng node có thể ít bảo vệ trước sự cố node hơn hai volume độc lập ở zone khác nhau.
6. **Kubernetes:** StatefulSet có thể cấp PVC riêng từng replica; kết hợp topology spread/anti-affinity để hạn chế lỗi chung. Những biện pháp scheduler không thay thế HA của đường query hoặc storage ngoài.

## 10. Giám sát chính Prometheus để phát hiện lỗi sớm

Một Prometheus không thể bảo đảm tự gửi alert khi **chính tiến trình của nó đã dừng hoàn toàn**. Cần một scraper khác hoặc hệ thống theo dõi độc lập kiểm tra liveness, kết nối hoặc kết quả API.

Một số chỉ số vận hành nên xem:

| Chỉ số | Ý nghĩa |
|---|---|
| **up{job="prometheus"}** khi một Prometheus khác scrape | Server được theo dõi còn trả metrics không? |
| **prometheus_tsdb_head_series** | Số series ở head tăng đột biến không? |
| **prometheus_tsdb_head_samples_appended_total** | Tốc độ ingest tăng/giảm bất thường không? |
| **scrape_duration_seconds** | Scrape có đang sát timeout không? |
| **scrape_samples_scraped** | Mỗi target trả bao nhiêu mẫu? |
| **prometheus_remote_storage_samples_pending** | Remote write có backlog không? |
| **process_resident_memory_bytes** | Tiến trình dùng bao nhiêu RAM resident? |

Tùy phiên bản Prometheus, tên metric nội bộ và nhãn có thể khác; hãy kiểm tra endpoint **/metrics** của bản đang triển khai.

Các truy vấn gợi ý:

**Đếm số target checkout scrape lỗi trên mỗi Prometheus:**

~~~promql
sum by (job) (1 - up{job="checkout"})
~~~

**Tốc độ số mẫu được ingest vào head trong 5 phút:**

~~~promql
rate(prometheus_tsdb_head_samples_appended_total[5m])
~~~

**Theo dõi cardinality của local head:**

~~~promql
prometheus_tsdb_head_series
~~~

**Theo dõi hàng đợi remote write khi có cấu hình tương ứng:**

~~~promql
prometheus_remote_storage_samples_pending
~~~

Chú ý **up{job="checkout"}** cho biết trạng thái scrape target checkout từ góc nhìn của Prometheus đang truy vấn. Còn **up{job="prometheus"}** phải đến từ một scraper độc lập để có thể phát hiện Prometheus khác bị tắt.

### 10.1. Runbook: Grafana không hiện dữ liệu sau khi A hỏng

1. Xác định Grafana đang hỏi **A, B, load balancer hay query layer**.
2. Xác minh Prometheus B còn sống, **Status → Targets** và endpoint API B hoạt động.
3. Kiểm tra các target checkout trên B có **up=1** và series mong muốn xuất hiện không.
4. Nếu query layer trả dữ liệu trùng hoặc rỗng, kiểm tra external labels, tập replicas và cấu hình HA/dedup.
5. Kiểm tra Prometheus A còn volume/WAL và đủ disk, RAM khi khởi động lại; không xóa WAL tùy tiện.
6. Nếu dùng remote write, kiểm tra backlog/error và khả năng nhận dữ liệu của backend.
7. Kiểm tra alerting rules chạy trên B và kết nối Alertmanager. Đối chiếu label set cuối cùng nếu có hai thông báo trùng.

Runbook phân biệt lỗi **target**, **scraper**, **TSDB**, **đường query** và **đường alert**; mỗi loại cần cách xử lý khác nhau.

## 11. Các ngộ nhận và sai lầm thiết kế

| Ngộ nhận hoặc lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| “Hai Prometheus cùng dùng một PVC sẽ tự dự phòng” | Đụng độ quyền ghi TSDB, rủi ro corruption | Mỗi Prometheus dùng storage path và volume riêng |
| “Có replica B thì A restart sẽ tự có lại dữ liệu thiếu” | Khoảng trống trong local TSDB A vẫn còn | Dùng query layer/backend ngoài nếu cần đọc lịch sử đã được B thu |
| “Dùng load balancer là đã gộp dữ liệu” | Các lịch sử và mẫu HA vẫn phân tách | Dùng query layer có cơ chế dedup nếu cần |
| “Không cần replica label ở backend chung” | Nguy cơ trùng series hoặc double-counting | Thiết kế external labels và HA receiver/query phù hợp |
| “HA scrape giống sharding” | Hỏng một shard vẫn mất thu thập một phần target | Mỗi shard cần replica dự phòng nếu yêu cầu HA |
| “Federation tương đương backup TSDB” | Chỉ lấy dữ liệu được lựa chọn, không sao chép toàn bộ lịch sử | Dùng snapshot hoặc lưu trữ dài hạn đúng mục đích |
| “Chỉ cần hai Prometheus là alerting HA” | Alertmanager đơn lẻ vẫn là điểm lỗi chung; alert có thể nhân đôi | Thiết kế Alertmanager và alert dedup riêng |
| “WAL có thể khôi phục ổ đĩa đã mất” | WAL cũng mất theo volume | Backup ngoài vùng lỗi và kiểm thử restore |
| “Retention 15 ngày vẫn truy vấn được 1 năm nhờ HA” | Hai replica giữ dữ liệu với retention riêng | Lưu trữ dài hạn nếu yêu cầu truy vấn 1 năm |

## 12. Bài thực hành: mô phỏng HA và giới hạn local TSDB

**Bối cảnh:** có hai ứng dụng checkout, hai Prometheus và một Grafana. Mỗi Prometheus scrape cùng tập endpoint checkout và sử dụng volume của riêng mình.

### 12.1. Chuẩn bị và kiểm tra

1. Chạy A với **--storage.tsdb.path=/data/prom-a** và **replica=prom-a**; B với **/data/prom-b** và **replica=prom-b**.
2. Cấu hình cùng các scrape job và recording/alerting rules trên hai máy.
3. Kiểm tra **up{job="checkout"}** trên A và B khi ứng dụng hoạt động bình thường.
4. So sánh timestamp và giá trị **http_requests_total** trên hai máy. Sự khác biệt nhỏ có thể xảy ra do lịch scrape.
5. Nếu có query layer, xác nhận nó biết cả hai replica và có cơ chế dedup khi tính **rate()** tổng hợp.

### 12.2. Mô phỏng lỗi

**Thí nghiệm A — dừng Prometheus A:**

- Để B tiếp tục scrape, dừng A trong khoảng thời gian đủ dài hơn nhiều chu kỳ scrape.
- Kiểm tra B vẫn query và evaluate rules; A không còn phục vụ API khi đang tắt.
- Khởi động lại A với volume cũ; kiểm tra phần lịch sử đã có vẫn tồn tại và **khoảng thời gian A không scrape không được B tự bù vào**.

**Thí nghiệm B — thay đổi nguồn truy vấn:**

- Cấu hình Grafana chỉ truy vấn A rồi dừng A: quan sát lỗi dữ liệu.
- Chuyển sang B hoặc một query layer có failover để thấy tính liên tục phụ thuộc đường truy vấn.
- Nếu query layer đọc cả hai nguồn, so sánh **sum(rate(http_requests_total[5m]))** có và không có HA dedup; ghi nhận nguy cơ double-count.

**Thí nghiệm C — kiểm tra alerting:**

- Đặt cùng alert trên A và B, sau đó mô phỏng checkout không scrape được.
- Kiểm tra Alertmanager nhận nhãn nào và có tạo hai alert do replica label hay không.
- Thử cấu hình **alert_relabel_configs** phù hợp để alerts tương đương có cùng label set.

**Thí nghiệm D — thử restore trên dữ liệu thí nghiệm:**

- Tạo snapshot, sao lưu bản snapshot **ra ngoài volume A**.
- Trên một môi trường thí nghiệm riêng, mô phỏng mất volume A; xác nhận tạo Prometheus A mới không tự nhận lại lịch sử từ B.
- Thực hiện restore snapshot theo quy trình vận hành và kiểm tra dữ liệu nào trở lại, dữ liệu nào nằm ngoài RPO backup.

Không thử xóa volume/WAL trên hệ thống đang cung cấp dịch vụ thực tế. Thí nghiệm phục hồi chỉ dùng dữ liệu và môi trường có thể tạo lại.

### 12.3. Câu hỏi tự đánh giá

1. **Vì sao hai máy scrape một endpoint không tạo hai TSDB giống từng byte?** Vì các lần scrape diễn ra ở thời điểm và trạng thái ứng dụng khác nhau, mỗi máy có xử lý và lưu trữ riêng.
2. **Nếu A chết, B có còn scrape không?** Có, nếu B khỏe và vẫn truy cập được target/discovery; B không cần A để scrape.
3. **Nếu A khởi động lại, khoảng downtime có được B đổ vào A không?** Không tự động.
4. **Tại sao external label replica có ích?** Hệ thống bên ngoài nhận biết nguồn mẫu HA để quản lý các bản sao và dedup đúng chỗ.
5. **Hai máy scrape hai nửa target có phải HA không?** Không; đó là sharding, cần replica riêng cho từng shard nếu yêu cầu chịu lỗi.
6. **Snapshot thay thế HA real-time không?** Không; snapshot giúp phục hồi dữ liệu tại thời điểm sao lưu, còn HA real-time cần nhiều scraper và đường query/alert hoạt động.

**Tiêu chí hoàn thành:** có thể mô tả đường mẫu vào TSDB độc lập, dựng hai Prometheus với volume riêng, giải thích ranh giới của WAL/retention, cấu hình nhãn replica và đường truy vấn, lập kế hoạch dự phòng theo RTO/RPO và chẩn đoán trường hợp mất một Prometheus.

## Ghi nhớ

- **Mỗi Prometheus server tự quản TSDB, WAL, retention, scraping và rule evaluation.**
- **Hai replica cùng scrape giúp dự phòng thu thập**, nhưng không tự đồng bộ lịch sử hoặc backfill sau downtime.
- **HA, dữ liệu bền vững, query continuity và alert dedup là các yêu cầu khác nhau**; kiến trúc phải giải quyết từng yêu cầu.
- **Hai replica phải có storage độc lập**, tốt nhất nằm ở failure domains khác nhau.
- **external_labels và HA dedup** giúp backend ngoài nhận biết bản sao; Alertmanager cần kiểm soát nhãn cuối cùng để tránh thông báo trùng.
- **Remote write, snapshot, federation và query layer** có chức năng riêng. Chọn theo RTO/RPO, retention, cardinality và chi phí thực tế.

## Tài liệu tham khảo

- [Prometheus – Storage](https://prometheus.io/docs/prometheus/latest/storage/): local TSDB, WAL, retention, snapshot.
- [Prometheus – Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): external labels, scrape, alert relabeling, remote write.
- [Prometheus – Remote write tuning](https://prometheus.io/docs/practices/remote_write/): gửi mẫu, backlog và vận hành hàng đợi.
- [Prometheus – Federation](https://prometheus.io/docs/prometheus/latest/federation/): mục đích và phạm vi federation.
- [Prometheus – Alertmanager high availability](https://prometheus.io/docs/alerting/latest/alertmanager/#high-availability): mô hình HA cho đường xử lý cảnh báo.
- [Thanos – Documentation](https://thanos.io/tip/thanos/getting-started.md/): query, sidecar, lưu trữ dài hạn và xử lý dữ liệu HA.
