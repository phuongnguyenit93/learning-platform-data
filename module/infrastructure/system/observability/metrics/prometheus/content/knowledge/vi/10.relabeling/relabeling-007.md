# `hashmod` để hỗ trợ chia đích cho các máy thu thập

## Mục tiêu bài học

Trong một hệ thống lớn, một Prometheus duy nhất có thể phải scrape quá nhiều target, giải mã lượng metrics lớn, duy trì nhiều chuỗi thời gian trong TSDB và đánh giá nhiều biểu thức PromQL. Một lựa chọn mở rộng là **chia danh sách target thành những phần (*shard*) và giao mỗi phần cho một Prometheus**. Quy tắc relabeling `hashmod` giúp gán target vào shard bằng phép băm và phép chia lấy dư; quy tắc `keep` tiếp theo quyết định Prometheus hiện tại có scrape target ấy hay không.

Bài học thuộc chương **Tái gán nhãn** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Kiến thức được sử dụng cùng với scrape, service discovery, thiết kế nhãn, TSDB, recording/alerting rules, Grafana, truy vấn PromQL và tối ưu hiệu năng/cardinality. Bài này tập trung vào **target sharding**: chia **đích cần thu thập** giữa nhiều Prometheus, không phải tự động chia dữ liệu của một target thành nhiều phần.

Sau bài học, bạn có thể:

1. Giải thích `action: hashmod` sử dụng `source_labels`, `separator`, `modulus` và `target_label` như thế nào.
2. Kết hợp `hashmod` với `keep` để tạo hai hoặc nhiều Prometheus scraper có tập target tách biệt.
3. Chọn một khóa băm ổn định, hiểu thời điểm áp dụng target relabeling và vai trò của `__address__`, `job`, `__tmp_*`.
4. Phân biệt **sharding**, **high availability (HA)**, deduplication, federation và remote write.
5. Kiểm tra việc phân phối target, phát hiện cấu hình không nhất quán và lập kế hoạch khi tăng/giảm số shard.

## 1. Bài toán: khi nào cần chia target?

Giả sử nhóm vận hành có 600 API/exporter, mỗi endpoint được scrape 15 giây một lần. Nếu mọi target đều được một server thu thập, server đó phải xử lý cả **lưu lượng scrape**, **parsing**, **ingest**, **WAL/TSDB**, **rule evaluation** và **queries**. Khi số lượng series, CPU, RAM hoặc ổ đĩa chạm giới hạn, các lần scrape có thể kéo dài hoặc gây timeout; đồng thời việc truy vấn dashboard trở nên chậm hơn.

Một cách giảm tải trên **mỗi server** là chia 600 target thành ba phần:

| Máy thu thập | Shard | Tập target dự kiến (chỉ minh họa) |
|---|---|---|
| Prometheus A | 0 | Khoảng 200 target |
| Prometheus B | 1 | Khoảng 200 target |
| Prometheus C | 2 | Khoảng 200 target |

Con số 200 là ước lượng nếu dữ liệu được phân phối khá đều, **không phải bảo đảm của `hashmod`**. Một số shard có thể nhận nhiều target hoặc các target có độ nặng khác nhau. Ví dụ một endpoint xuất 200.000 series và một endpoint khác chỉ xuất 200 series vẫn được tính là **một target** mỗi bên.

### 1.1. Hashing giải quyết điều gì?

Thay vì duy trì thủ công ba danh sách địa chỉ, tất cả Prometheus có thể nhận **cùng tập target từ service discovery** và chạy **cùng phép băm**, sau đó mỗi máy chỉ giữ phần target được gán cho mình.

```mermaid
flowchart LR
    SD["Service discovery: toàn bộ target"] --> PA["Prometheus A: hashmod 3, keep 0"]
    SD --> PB["Prometheus B: hashmod 3, keep 1"]
    SD --> PC["Prometheus C: hashmod 3, keep 2"]
    PA --> A["Targets có bucket 0"]
    PB --> B["Targets có bucket 1"]
    PC --> C["Targets có bucket 2"]
    A --> TA[("TSDB A")]
    B --> TB[("TSDB B")]
    C --> TC[("TSDB C")]
```

Về ý tưởng, **một target có cùng khóa băm sẽ rơi vào cùng bucket** trên các máy nếu chúng dùng cùng thuật toán, `modulus` và thứ tự xử lý labels. Do đó không cần một bộ điều phối trung tâm phân công từng địa chỉ trong sơ đồ cơ bản này.

### 1.2. Hashmod không tự mang lại những khả năng nào?

- **Không tự tạo high availability:** nếu Prometheus A tắt, phần target bucket 0 thường **không được B và C tự scrape thay**.
- **Không tự hợp nhất truy vấn:** Grafana hỏi trực tiếp Prometheus B chỉ thấy dữ liệu mà B lưu, trừ các metric được cung cấp từ nơi khác.
- **Không tự giảm cardinality toàn hệ thống:** tổng số chuỗi của tất cả target vẫn tồn tại; chúng chỉ được phân tán giữa nhiều TSDB.
- **Không cân bằng theo số series hoặc tốc độ ingest:** các target có chi phí khác nhau có thể làm một shard quá tải.
- **Không phải consistent hashing:** đổi số shard thường khiến nhiều target chuyển sang shard khác, cần kế hoạch chuyển đổi.

Đây là các giới hạn kiến trúc cần hiểu trước khi thiết lập hệ thống sản xuất.

## 2. `hashmod` hoạt động ra sao?

Prometheus hỗ trợ `hashmod` trong định dạng relabeling. Cấu trúc cơ bản:

```yaml
relabel_configs:
  - action: hashmod
    source_labels: [__address__]
    modulus: 3
    target_label: __tmp_shard
```

Các bước diễn ra cho **mỗi target**:

1. Đọc giá trị của các nhãn trong `source_labels` theo đúng thứ tự đã khai báo.
2. Ghép các giá trị bằng `separator`, mặc định là dấu chấm phẩy `;`.
3. Tính hash của chuỗi vừa tạo. Triển khai Prometheus hiện dùng một phép băm dựa trên **MD5** để tạo giá trị phục vụ phân nhóm; không cần tự tính tay giá trị băm.
4. Tính phần dư theo `modulus`, ở đây là `hash % 3`.
5. Ghi kết quả dạng chuỗi thập phân vào `target_label`, ở đây là `__tmp_shard`.

Với `modulus: 3`, kết quả chỉ có thể là **`"0"`, `"1"` hoặc `"2"`**.

| Thuộc tính | Vai trò | Điểm cần lưu ý |
|---|---|---|
| `action: hashmod` | Thực hiện băm và chia lấy dư | Nó chỉ **tạo/ghi nhãn kết quả**, chưa tự loại target. |
| `source_labels` | Chọn khóa để phân phối target | Cần có giá trị ổn định và giống nhau trên các scraper. |
| `separator` | Nối nhiều nhãn nguồn, mặc định `;` | Khác separator sẽ cho khóa băm khác. |
| `modulus` | Số bucket | Phải là số nguyên dương; thường chọn bằng tổng số shard logic. |
| `target_label` | Nơi ghi số bucket | Dùng `__tmp_shard` để giá trị tạm không trở thành nhãn TSDB. |

Ví dụ ghép hai nhãn:

```yaml
relabel_configs:
  - action: hashmod
    source_labels: [job, __address__]
    separator: ";"
    modulus: 3
    target_label: __tmp_shard
```

Nếu `job="api"` và `__address__="api-1:8080"`, đầu vào băm là `api;api-1:8080`. Việc đổi thứ tự thành `[__address__, job]` sẽ tạo đầu vào khác và **có thể đổi bucket**. Nếu một nhãn không tồn tại, Prometheus coi giá trị của nó là **chuỗi rỗng** trong thao tác ghép; nhiều target thiếu cùng một khóa có nguy cơ cùng rơi vào một bucket.

> `hashmod` **không** phân phối theo vòng tròn, không dựa vào thứ tự target được discovery trả về và không bảo đảm target thứ nhất vào shard 0, thứ hai vào shard 1. Giá trị hash được quyết định bởi **nội dung khóa**.

## 3. Kết hợp `hashmod` và `keep`: chia hai máy

Để chọn một phần trong các bucket, cần **hai quy tắc theo thứ tự**:

```yaml
- action: hashmod
  source_labels: [job, __address__]
  modulus: 2
  target_label: __tmp_shard

- action: keep
  source_labels: [__tmp_shard]
  regex: "0"
```

Rule đầu tạo nhãn `__tmp_shard` bằng `"0"` hoặc `"1"`. Rule thứ hai giữ target khi kết quả bằng `"0"` và loại target còn lại. Một Prometheus khác dùng **cùng hashmod** nhưng `regex: "1"`.

### 3.1. Cấu hình đầy đủ của Prometheus A

Giả sử hai máy đều truy cập được ba endpoint giả định `api-1:8080`, `api-2:8080`, `api-3:8080`.

```yaml
# prometheus-a.yml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  external_labels:
    cluster: example-prod
    shard: "0"

scrape_configs:
  - job_name: api
    metrics_path: /metrics
    static_configs:
      - targets:
          - api-1:8080
          - api-2:8080
          - api-3:8080
    relabel_configs:
      - action: hashmod
        source_labels: [job, __address__]
        modulus: 2
        target_label: __tmp_shard
      - action: keep
        source_labels: [__tmp_shard]
        regex: "0"
```

### 3.2. Cấu hình đầy đủ của Prometheus B

```yaml
# prometheus-b.yml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  external_labels:
    cluster: example-prod
    shard: "1"

scrape_configs:
  - job_name: api
    metrics_path: /metrics
    static_configs:
      - targets:
          - api-1:8080
          - api-2:8080
          - api-3:8080
    relabel_configs:
      - action: hashmod
        source_labels: [job, __address__]
        modulus: 2
        target_label: __tmp_shard
      - action: keep
        source_labels: [__tmp_shard]
        regex: "1"
```

Hai máy có **cùng `job_name`, tập target, khóa băm, `modulus`, scrape interval, phương pháp discovery và mọi relabel rule liên quan**. Chúng chỉ khác giá trị shard muốn giữ và nhãn nhận diện máy khi giao tiếp bên ngoài.

**Lưu ý:** `external_labels.shard` hỗ trợ phân biệt nguồn ngoài như remote write/query layer; nó **không** phải biến tự động được Prometheus đọc để tính kết quả `hashmod`. Muốn dùng giá trị từ cấu hình ngoài để sinh `regex`, cần một hệ thống cấu hình/templating thay thế giá trị đó trước khi Prometheus nạp file. Các tên máy trong ví dụ là minh họa và phải có DNS/mạng/endpoint thật mới chạy được.

### 3.3. Dự đoán kết quả mà không đoán giá trị hash

Giả sử sau khi thực hiện `hashmod` ta **đã quan sát được** kết quả sau (giá trị chỉ minh họa, không khẳng định hash thực của những hostname này):

| Target | Kết quả `__tmp_shard` | A giữ `0` | B giữ `1` |
|---|---|---|---|
| `api-1:8080` | `"0"` | Có | Không |
| `api-2:8080` | `"1"` | Không | Có |
| `api-3:8080` | `"1"` | Không | Có |

Điều quan trọng là **mỗi target chỉ được một shard giữ**, vì hai tập điều kiện `hash % 2 = 0` và `hash % 2 = 1` không giao nhau, đồng thời bao phủ mọi phần dư. Số target ở hai máy **không nhất thiết bằng nhau**.

Sau target relabeling, nhãn `__tmp_shard` bị loại khỏi bộ nhãn cuối vì bắt đầu bằng `__`. Tên `job` và `instance` vẫn dùng được để truy vấn những target được giữ.

## 4. Chia ba hoặc nhiều shard: điều kiện để phân hoạch đúng

Với `N` shard, quy tắc tổng quát cho máy thứ `i` là:

```text
bucket(target) = hash(key(target)) mod N
prometheus_shard_i_scrapes(target) nếu bucket(target) == i
0 <= i < N
```

**Ví dụ với ba shard:** trên cả ba máy phải đặt `modulus: 3`, còn `keep` tương ứng:

| Shard | `modulus` | `regex` ở rule `keep` | Khoảng bucket |
|---|---|---|---|
| Prometheus A | `3` | `"0"` | `0` |
| Prometheus B | `3` | `"1"` | `1` |
| Prometheus C | `3` | `"2"` | `2` |

Mỗi máy dùng cùng đoạn:

```yaml
relabel_configs:
  - action: hashmod
    source_labels: [job, __address__]
    modulus: 3
    target_label: __tmp_shard
  - action: keep
    source_labels: [__tmp_shard]
    regex: "2" # Chỉ ở Prometheus C; A là "0", B là "1"
```

Điều kiện để một target được **đúng một** shard giám sát:

1. Cả ba máy nhìn thấy **cùng danh sách target** từ discovery vào cùng thời điểm xét (trong thực tế cập nhật discovery có độ trễ).
2. Các bước xử lý nhãn trước `hashmod` là **tương đương** trên ba máy.
3. `source_labels`, `separator` và `modulus` **giống hệt nhau**.
4. Mỗi shard logic chọn một giá trị `keep.regex` **khác nhau**, toàn bộ các giá trị từ `0` đến `N-1` đều có máy chịu trách nhiệm.
5. Không có rule `keep`/`drop` sau đó vô tình loại thêm target trên một máy.

Nếu cùng bucket `2` bị cả B và C giữ, target bị **scrape trùng**. Nếu không ai giữ bucket `1`, những target rơi vào bucket đó sẽ **không được scrape**. Nếu một máy đặt `modulus: 2` còn các máy khác đặt `modulus: 3`, các bucket không còn cùng nghĩa và có thể xảy ra **trùng hoặc thiếu** target.

### 4.1. Vì sao chọn `__address__` thay vì `instance`?

Trong **target relabeling**, Prometheus đã có `__address__` (địa chỉ từ discovery). Trong khi đó nhãn `instance` **thường chỉ được gán mặc định bằng `__address__` sau khi relabeling hoàn tất**, nếu chưa được thiết lập trước. Vì vậy một rule:

```yaml
- action: hashmod
  source_labels: [instance]
  modulus: 3
  target_label: __tmp_shard
```

có thể nhận **giá trị rỗng cho nhiều target** nếu không có rule trước đó đặt `instance`. Hệ quả: các target cùng chia một giá trị hash, và phần lớn hoặc toàn bộ target có thể vào **một shard**. Dùng `__address__` hoặc tạo nhãn nguồn có giá trị rõ ràng **trước** bước hash.

Nếu muốn định danh mỗi target theo cả công việc và địa chỉ, `[job, __address__]` là lựa chọn thường dễ giải thích. Nếu cùng endpoint được scrape ở nhiều job với các cấu hình khác nhau, thành phần `job` giúp phân phối **từng cặp job-target** thay vì dồn mọi job của cùng địa chỉ vào một shard.

### 4.2. Điều gì xảy ra nếu IP/port thay đổi?

Nếu khóa dựa trên `__address__` và một Pod được tạo lại với IP mới, khóa băm có thể đổi nên target mới có thể được giao sang shard khác. **Điều này không phải lỗi** của phép băm: target được nhận diện từ khóa đầu vào.

Nếu cần hạn chế chuyển shard khi địa chỉ đổi, có thể chọn khóa ổn định hơn phù hợp nguồn discovery. Tuy nhiên cần giữ **tính duy nhất** giữa các mục tiêu cần scrape. Ví dụ cùng một `service` có 20 Pod mà chỉ hash theo `service` sẽ khiến cả 20 Pod có thể nằm trên cùng một shard; nếu hash theo tên Pod hay UID, mức phân phối khác. UID lại thay đổi khi Pod được tạo mới. Không có một khóa duy nhất tối ưu cho mọi hệ thống.

## 5. Sử dụng `hashmod` với Kubernetes service discovery

Kubernetes có danh sách Pod thay đổi thường xuyên. Một scrape job có thể khám phá Pod, lọc Pod có annotation cho phép scrape, kiểm tra cổng tên `metrics`, rồi dùng `hashmod` để phân phối những target đủ điều kiện:

```yaml
scrape_configs:
  - job_name: kubernetes-pods
    scrape_interval: 15s
    kubernetes_sd_configs:
      - role: pod

    relabel_configs:
      # Chỉ scrape Pod có annotation prometheus.io/scrape=true
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        regex: "true"
        action: keep

      # Chỉ chọn container port được khai báo tên metrics
      - source_labels: [__meta_kubernetes_pod_container_port_name]
        regex: metrics
        action: keep

      # Chuyển metadata cần dùng thành nhãn thông thường
      - source_labels: [__meta_kubernetes_namespace]
        target_label: namespace
      - source_labels: [__meta_kubernetes_pod_label_app]
        regex: (.+)
        target_label: app

      # Chia toàn bộ target đã chọn thành 3 shard
      - action: hashmod
        source_labels: [job, __address__]
        modulus: 3
        target_label: __tmp_shard

      # Máy này chịu trách nhiệm shard 0
      - action: keep
        source_labels: [__tmp_shard]
        regex: "0"
```

Muốn dùng job trên cho shard `1` hoặc `2`, đổi duy nhất điều kiện `keep.regex` và các nhãn nhận diện replica/shard bên ngoài; **giữ nguyên những rule khác**. Cần cấu hình RBAC và quyền kết nối Kubernetes API, DNS/Pod IP, network policy và endpoint metrics trong môi trường chạy thật. Nếu Pod không khai báo cổng tên `metrics`, rule `keep` về cổng sẽ loại nó dù ứng dụng có thể vẫn mở một HTTP listener khác.

### 5.1. Thứ tự các rule quyết định khóa băm

Trong ví dụ trên, các bước lọc và gán nhãn được xử lý **trước** hash. Nếu cấu hình của bạn sửa `__address__`, nên có một vị trí nhất quán cho thao tác sửa:

```yaml
relabel_configs:
  - source_labels: [__address__]
    regex: '(.+):8080'
    target_label: __address__
    replacement: '$1:9090'
    action: replace

  - action: hashmod
    source_labels: [job, __address__]
    modulus: 3
    target_label: __tmp_shard

  - action: keep
    source_labels: [__tmp_shard]
    regex: "1"
```

Đây chỉ là minh họa thao tác đổi cổng từ 8080 sang 9090 trong lab, **không áp dụng máy móc** cho mọi target. Khóa hash trong ví dụ là **địa chỉ cuối đã được sửa**. Khi có hai cụm Prometheus, nếu một cụm hash trước khi sửa địa chỉ còn cụm kia hash sau, kết quả có thể khác nhau.

### 5.2. `__meta_*` chỉ tồn tại ở giai đoạn relabel target

Các nhãn metadata như `__meta_kubernetes_namespace` có mặt trong **target relabeling**, rồi bị loại khỏi bộ nhãn target sau giai đoạn này, trừ khi được chuyển sang một nhãn thông thường. Ví dụ:

```yaml
- action: hashmod
  source_labels: [__meta_kubernetes_namespace, __address__]
  modulus: 3
  target_label: __tmp_shard
```

Quy tắc hợp lệ ở `relabel_configs` vì cả metadata và địa chỉ đều còn sẵn ở thời điểm đó. Tuy nhiên, nếu dùng cùng biểu thức trong `metric_relabel_configs` sau scrape, `__meta_kubernetes_namespace` không còn nguyên trạng; đây **không** phải cách đúng để phân chia target trước scrape.

## 6. Chia target khác gì chia time series?

Cùng định dạng relabeling có thể xuất hiện ở các giai đoạn khác nhau, nhưng tác động rất khác nhau:

| Vị trí cấu hình | Dữ liệu được xử lý | Tác dụng khi dùng hashmod/keep |
|---|---|---|
| `scrape_configs[].relabel_configs` | **Target trước HTTP scrape** | Chia target giữa các Prometheus, có thể giảm số request và lượng ingest mỗi server. |
| `scrape_configs[].metric_relabel_configs` | **Samples sau khi scrape, trước ingest** | Lọc series đã nhận; endpoint vẫn phải phục vụ request và payload; không chuyển trách nhiệm scrape target. |
| `remote_write[].write_relabel_configs` | **Samples chuẩn bị gửi tới remote write** | Chọn series gửi tới backend ngoài; không đổi việc Prometheus scrape và lưu local TSDB. |
| `alert_relabel_configs` | **Alerts trước khi gửi Alertmanager** | Thay đổi tập nhãn alert, không phân bổ target. |

**Phạm vi bài này là hàng đầu tiên**. Nếu mục tiêu là chia công việc HTTP/parse/ingest giữa nhiều máy, cần đặt `hashmod` + `keep` vào **target relabeling** trong `scrape_configs`.

### 6.1. Vì sao metric relabeling không thay thế được target sharding?

Giả sử endpoint trả 10.000 mẫu mỗi 15 giây. Hai Prometheus đều scrape toàn bộ payload, rồi mỗi máy dùng `metric_relabel_configs` để giữ một nửa sample. Cả hai vẫn **tải và parse cùng 10.000 mẫu**, nên chi phí scrape ở mỗi máy gần như chưa được chia. Cách này có thể giảm ingest cục bộ cho một tập metric, nhưng không phải target sharding.

Ngược lại, khi target sharding, một Prometheus không được chọn **không gửi HTTP scrape** tới target đó. Chi phí scrape theo target được phân phối, nhưng một target nặng vẫn có thể gây quá tải cho shard được giao.

### 6.2. Cardinality và chi phí thực tế

Giả sử toàn bộ hệ thống có 900.000 time series đang hoạt động và chia ba shard:

- Trong kịch bản lý tưởng, mỗi shard giữ khoảng 300.000 series.
- Trong thực tế, số lượng series của từng target khác nhau; phân phối theo số target có thể lệch nhiều so với phân phối theo số series.
- Các metrics của một target vẫn tạo series theo tổ hợp `metric name + labels`. Nếu xuất nhãn `user_id`, `session_id` hay URL đầy đủ, cardinality vẫn tăng mạnh.
- Nếu mỗi shard có **hai replica HA**, tổng chi phí scrape/TSDB trên toàn bộ hệ thống **tăng thêm** vì mỗi replica chủ động thu thập lại dữ liệu của shard mình.

Để tối ưu, hãy kết hợp target sharding với thiết kế labels, lựa chọn histogram buckets, `scrape_interval`, giới hạn samples, kiểm soát retention và theo dõi tải TSDB. `hashmod` không thay thế các quyết định đó.

## 7. Target sharding không đồng nghĩa high availability

### 7.1. Một server cho mỗi shard: vẫn có điểm lỗi

```mermaid
flowchart TB
  D["Cùng danh sách target"] --> S0["Shard 0 / Prometheus A"]
  D --> S1["Shard 1 / Prometheus B"]
  D --> S2["Shard 2 / Prometheus C"]
  S0 --> T0[("TSDB A")]
  S1 --> T1[("TSDB B")]
  S2 --> T2[("TSDB C")]
```

Nếu B hỏng, target của bucket `1` không tự được A hoặc C tiếp quản: `hashmod` không có cơ chế leader election, health check để cấp lại bucket hoặc đồng bộ WAL/TSDB. Việc đặt tất cả targets cùng một nguồn discovery chỉ giúp các máy **biết** danh sách, không có nghĩa chúng **scrape thay** những target bị rơi vào bucket của máy hỏng.

### 7.2. Hai replica độc lập cho mỗi shard

Để tăng tính sẵn sàng, có thể chạy **hai Prometheus cho mỗi shard**, cả hai dùng **cùng bucket keep**:

| Shard logic | Replica A | Replica B | Bucket được scrape |
|---|---|---|---|
| `0` | `prom-0a` | `prom-0b` | `hash % 3 = 0` |
| `1` | `prom-1a` | `prom-1b` | `hash % 3 = 1` |
| `2` | `prom-2a` | `prom-2b` | `hash % 3 = 2` |

```mermaid
flowchart TB
    SD["Targets từ discovery"] --> A["Shard 0: replica A + B"]
    SD --> B["Shard 1: replica A + B"]
    SD --> C["Shard 2: replica A + B"]
    A --> QA["Query / remote storage"]
    B --> QA
    C --> QA
    QA --> G["Grafana / truy vấn toàn hệ"]
```

Trong mỗi cặp, hai replica cùng scrape một tập target (lịch scrape thực tế không hoàn toàn đồng bộ). Mỗi server phải dùng **TSDB path và volume riêng**, và nên tách node/zone nếu yêu cầu chịu lỗi tương ứng. Đây là **dự phòng scrape**: một replica tắt, replica còn lại của shard vẫn thu thập.

### 7.3. Nhãn `shard`, `replica` và deduplication

Ví dụ nhận diện cho replica `prom-1a`:

```yaml
global:
  external_labels:
    cluster: production
    shard: "1"
    replica: prom-1a
```

Replica `prom-1b` dùng cùng `cluster` và `shard: "1"`, nhưng `replica: prom-1b`. Các nhãn này giúp hệ thống nhận dữ liệu ở bên ngoài phân biệt nguồn; `external_labels` không biến hai TSDB thành một kho chung.

Nếu hai replica gửi cùng metrics tới remote write/backend truy vấn hợp nhất, backend phải có cơ chế **HA deduplication** phù hợp. Nếu không, phép `sum(rate(...))` trên cả hai replica có thể đếm lưu lượng gấp đôi. Deduplication còn cần nhất quán về labels, timestamps và cấu hình query layer.

Với alerting rules giống nhau trên hai replica, Alertmanager có thể nhận hai bản alert. Để hai bản này được nhận diện là một alert logic, một thiết kế thường dùng là **loại nhãn `replica` trong `alert_relabel_configs`** trước khi gửi đi:

```yaml
# Áp dụng tương đương trên hai replica của cùng shard.
alert_relabel_configs:
  - action: labeldrop
    regex: replica
```

Cần bảo đảm các nhãn quan trọng khác vẫn giống nhau và alert labels đủ định danh sự cố; hai replica không được vô tình làm mất nhãn phân biệt những cảnh báo khác nhau. `alert_relabel_configs` chỉ tác động đến **alerts gửi Alertmanager**, không đổi labels trong TSDB hoặc series remote write. Ngoài ra rules chạy trên **dữ liệu cục bộ của shard**: một rule tính tổng toàn dịch vụ sẽ không nhìn thấy target của các shard khác nếu không truy vấn qua lớp tổng hợp.

### 7.4. Truy vấn toàn hệ thống và Grafana

Khi mỗi Prometheus giữ một phần target, một Grafana datasource trỏ vào riêng `prom-0a` không thể trả lời chính xác câu hỏi “Tổng request/giây của tất cả target trong ba shard” từ local TSDB đó.

Có những cách thiết kế một lớp truy vấn chung, chẳng hạn một hệ thống tổng hợp phù hợp như **Thanos**, **Grafana Mimir** hoặc remote-write backend có khả năng truy vấn toàn bộ dữ liệu. Federation cũng có thể sử dụng cho nhu cầu tổng hợp chọn lọc nhưng **không phải phép màu** thay thế mọi tính năng lưu trữ/phân mảnh và dedup.

Khi dùng các giải pháp trên, cần kiểm tra:

1. Có đọc được **tất cả shard** hay không?
2. Có nhận diện và loại trừ **bản sao HA** khi truy vấn hay không?
3. Các nhãn `cluster`, `shard`, `replica` được áp dụng nhất quán không?
4. Dữ liệu khi một shard gặp sự cố có được bảo vệ bởi replica hoặc lưu trữ bên ngoài không?

## 8. Tăng hoặc giảm số shard: thay đổi không hề nhỏ

Giả sử đang chạy hai shard (`modulus: 2`), cần chuyển thành ba shard (`modulus: 3`). Nếu áp dụng cấu hình theo từng máy riêng lẻ, trong giai đoạn chuyển tiếp một số target sẽ:

- Được scrape **ở cả hai cấu hình cũ và mới**, gây tạm thời trùng dữ liệu.
- **Không được scrape ở đâu** vì server giữ bucket cũ đã ngừng trong khi máy mới chưa sẵn sàng.
- Chuyển sang TSDB khác; history trên server mới **không tự có** phần đã ghi trên server cũ.

Ngay cả khi `source_labels` giữ nguyên, phép `hash(key) % 2` và `hash(key) % 3` có thể cho bucket khác. Do đó **đổi `modulus` là tái phân phối toàn bộ tập mục tiêu**, không chỉ thêm một máy nhận “phần còn dư”.

### 8.1. Phương án chuyển đổi có kiểm soát

1. **Đo tải trước khi đổi:** target count, sample/s, head series, CPU, RAM, scrape duration, số rule và tải query của từng shard.
2. **Chuẩn bị cấu hình N mới** trên tất cả node theo cùng bộ discovery, hash key, relabel rules và danh sách bucket.
3. **Khởi động hoặc triển khai đủ tập scraper mới** trước khi ngừng tập cũ; kiểm tra network, RBAC, volume, Alertmanager và backend truy vấn.
4. **Xác minh target coverage:** nhìn từ cả hai tập, so sánh các target đang active và số target kỳ vọng; cân nhắc khoảng scrape trùng trong lúc chuyển.
5. **Chuyển nguồn query/remote write/rules** sang cấu hình mới có kiểm soát; đảm bảo backend hiểu thay đổi nhãn `shard` và không đếm đôi.
6. **Chỉ ngừng cấu hình cũ** sau khi các shard mới được xác nhận hoạt động; tiếp tục theo dõi gaps, duplicates và sức khỏe scrape.

Không có cách chuyển shard hoàn toàn không tác động trong mọi kiến trúc. Một giai đoạn chạy song song có thể **duy trì coverage** nhưng cần thiết kế chống đếm trùng; giai đoạn ngắt cũ trước có thể tạo lỗ hổng. Một lớp điều phối hoặc giải pháp sharding chuyên dụng có thể giúp thao tác dễ hơn, nhưng phải kiểm chứng hành vi cụ thể của công cụ đó.

### 8.2. Vì sao `hashmod` không phải consistent hashing?

Với modulo N, khi N thay đổi, số dư thay đổi với phần lớn khóa. Consistent hashing thiết kế để chỉ một phần dữ liệu dịch chuyển khi số node thay đổi; `hashmod` đơn thuần là **hash chia dư** và không đảm bảo đặc tính đó.

Vì vậy chọn số shard dựa trên năng lực dự kiến, kế hoạch mở rộng và giới hạn tài nguyên. Không tăng/giảm N nhiều lần trong ngày chỉ vì dao động traffic ngắn hạn.

## 9. Kiểm tra và giám sát phân phối target

Một cấu hình YAML qua được kiểm tra cú pháp vẫn có thể chia target sai do tên nguồn trống hoặc các máy dùng discovery khác nhau.

### 9.1. Kiểm tra cấu hình trước khi nạp

```bash
promtool check config /etc/prometheus/prometheus.yml
```

Lệnh xác nhận schema và các file rules được tham chiếu theo khả năng công cụ; nó **không tính giúp chính xác tập target runtime** khi Kubernetes/Consul đang thay đổi, cũng không kiểm chứng rằng mọi shard của bạn đã được triển khai.

### 9.2. Quan sát target đang active

Trên **từng Prometheus**:

- **Status → Configuration:** xem cấu hình đang chạy, `modulus` và `keep.regex`.
- **Status → Service Discovery:** xem target được phát hiện, tập nhãn trước/sau relabeling, target bị drop.
- **Status → Targets:** xem những target được giữ, `Last Scrape`, `Last Error` và trạng thái.
- **PromQL:** dùng `up` để kiểm tra target còn được cấu hình và trạng thái scrape; kết hợp với dữ liệu kỳ vọng để phát hiện thiếu target.

Ví dụ ở một shard:

```promql
# Bao nhiêu target hiện có chuỗi up trong job?
count(up{job="api"})

# Bao nhiêu target có lần scrape gần nhất thành công?
sum(up{job="api"})

# Những target còn được giữ nhưng scrape thất bại?
up{job="api"} == 0

# Tải ingest / số chuỗi trong local TSDB
prometheus_tsdb_head_series
```

`count(up)` bao gồm target có `up=0`; `sum(up)` cộng các giá trị 0/1, nên chỉ đếm target đang scrape thành công. Nếu một target **bị loại bởi relabeling**, nó không xuất hiện trong `up`; chỉ kiểm tra một shard không cho biết toàn bộ coverage.

### 9.3. Kiểm tra qua API

Có thể xem API trên từng instance:

```bash
curl -sS 'http://prometheus-a:9090/api/v1/targets?state=active'
curl -sS 'http://prometheus-b:9090/api/v1/targets?state=active'
```

Thay host thật của các scraper. API trả các target active và thông tin như `discoveredLabels`, `labels`, `scrapeUrl`, `health`. Nếu dùng nhiều shard, lấy **khóa target đã chuẩn hóa** (ví dụ `job` + `scrapeUrl` hoặc bộ nhãn cuối có đủ định danh) rồi kiểm tra hai điều kiện:

1. **Không thiếu target:** hợp của các tập active target của những shard bao phủ **toàn bộ target kỳ vọng sau các rule lọc chung**.
2. **Không scrape trùng ngoài ý muốn:** giao của hai tập active target thuộc **hai shard logic khác nhau** rỗng; nếu có nhiều replica **cùng shard** thì giao nhau là **dự kiến**.

Khi so sánh, hãy tính đến độ trễ service discovery: hai server không nhất thiết đồng thời nhận cùng một snapshot Kubernetes. Kiểm tra lại trong khoảng đủ dài khi các danh sách đã ổn định.

### 9.4. Không kiểm tra bằng cách truy vấn `__tmp_shard` trong TSDB

Nếu `target_label` là `__tmp_shard`, nhãn này chỉ là **trung gian trong relabeling**, nên bị loại sau bước target relabeling. Truy vấn:

```promql
up{__tmp_shard="1"}
```

thường không cho thấy kết quả shard vì nhãn đó **không được lưu vào TSDB**. Hãy kiểm tra trên **Service Discovery/Targets** hoặc dùng `external_labels.shard` trong một query layer bên ngoài có tiếp nhận nhãn đó.

Nếu thực sự cần nhãn shard trên mọi time series cục bộ, có thể chủ động dùng một nhãn thông thường, nhưng điều đó làm tăng cardinality/chiều phân tích và có thể tạo sự khác biệt khi target bị chuyển shard. Trong nhiều kiến trúc, nhãn nhận diện từ `external_labels` là đủ cho backend bên ngoài.

## 10. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Tất cả target vào một shard | `source_labels` không tồn tại, ví dụ `instance` chưa được đặt trong target relabeling | Dùng `__address__` hoặc tạo nguồn hash trước bước `hashmod`; xem discovered labels. |
| Không có target nào ở một máy | `keep.regex` sai, hoặc quy tắc trước đã drop target | Kiểm tra giá trị bucket, regex, thứ tự relabel và target coverage. |
| Một target được scrape trên hai shard khác nhau | Hai máy dùng `modulus`/khóa hash khác nhau; hoặc cùng `keep.regex` | Đồng bộ cấu hình chung, chỉ thay bucket keep, kiểm tra giao các tập active. |
| Một số target bị bỏ quên | Thiếu scraper cho một số bucket, dữ liệu discovery khác nhau, hoặc shard hỏng | Kiểm tra đủ các bucket, SD và khả năng sẵn sàng của từng shard. |
| Đổi `modulus` xong đồ thị mất đoạn | Target chuyển TSDB, query layer chưa đọc shard mới hoặc có downtime | Chuyển đổi có kiểm soát, hợp nhất query và theo dõi gaps. |
| Grafana chỉ thấy một phần API | Datasource chỉ trỏ vào một local Prometheus | Dùng lớp truy vấn hợp nhất, kiểm tra dedup nếu có HA. |
| Tốc độ request bị đếm đôi | Backend tổng hợp cả hai replica HA mà chưa dedup | Thiết lập external labels/replica và cơ chế dedup đúng. |
| Phân phối target cân nhưng RAM vẫn lệch | Một số target có nhiều series/bucket lớn hơn các target khác | Đo samples/series theo target, chia lại những nhóm nặng phù hợp. |
| Dùng `metric_relabel_configs` mà vẫn scrape trùng | Chia mẫu sau scrape, không chia target trước HTTP request | Đặt hashmod/keep trong `relabel_configs`. |
| Hai shard có kết quả khác nhau dù cùng `modulus` | Khác separator, thứ tự source labels, replace địa chỉ, hoặc config trước hash | Đặt relabel chung một template/version và kiểm tra đầu vào từng máy. |
| `hashmod` phân phối ra quá nhiều shard “mà không có máy nhận” | `modulus` lớn hơn số shard đã triển khai và không map đủ các remainder | Mỗi bucket phải có máy chịu trách nhiệm hoặc được ánh xạ có chủ đích. |

### 10.1. Regex trong `keep` được neo toàn chuỗi

Prometheus sử dụng regex theo quy tắc relabeling, mặc định **khớp toàn chuỗi**. Vì bucket được ghi bằng chuỗi thập phân, `regex: "1"` chọn đúng bucket 1; nó **không** chọn bucket 10 hoặc 11. Khi dùng `modulus: 12`, một máy có thể được giao nhiều bucket bằng regex:

```yaml
- action: keep
  source_labels: [__tmp_shard]
  regex: "0|1|2"
```

Đây là ví dụ một scraper chịu trách nhiệm ba bucket. Cần kiểm tra các regex của toàn bộ máy không chồng chéo, và bao phủ mọi bucket còn lại. Nếu có HA, các replica của cùng shard logic **cố ý** dùng regex giống nhau.

### 10.2. Tránh dùng nhãn nhân bản dữ liệu để làm khóa

Giả sử target có `environment`, `cluster`, `job` và `__address__`. Nếu chọn `source_labels: [environment]`, tất cả target trong `production` có chung một khóa và cùng bucket. Nếu chọn `[job, __address__]`, mỗi endpoint trong từng job có khả năng được phân phối riêng.

**Thiết kế khóa dựa trên đơn vị muốn chia**. Nếu muốn mọi endpoint của cùng dịch vụ nằm chung shard để phục vụ recording rule cục bộ, có thể cân nhắc hash theo nhãn service, nhưng điều đó làm **phân phối tải kém hơn** nếu một service quá lớn. Nếu muốn cân bằng tải rộng hơn, hash theo địa chỉ/ID mục tiêu ổn định là lựa chọn phù hợp hơn.

## 11. Bài thực hành: thiết kế ba shard và một cặp HA

**Bối cảnh:** một hệ thống có 120 target thuộc job `api`, tất cả được ba Prometheus A/B/C khám phá giống nhau. Sau này cần thêm replica A2 cho shard 0. Mục tiêu là mỗi target được scrape **một lần trên ba shard logic**, sau đó **hai lần trong shard 0 để dự phòng**.

### 11.1. Yêu cầu

1. Viết `relabel_configs` chung để tính `hash(job, __address__) % 3` vào `__tmp_shard`.
2. Chọn regex tương ứng trên A, B, C; giải thích vì sao không cần tính tay MD5 của 120 target.
3. Chỉ ra điều kiện để cùng một target không bị cả B và C scrape.
4. Bổ sung A2 làm replica dự phòng cho shard 0 mà không thay đổi bucket của A, B, C.
5. Mô tả cách Grafana hỏi được request/giây **toàn bộ 120 target**.
6. Đề xuất quy trình khi một máy bị lỗi và khi chuyển từ ba sang bốn shard.

### 11.2. Lời giải mẫu

**Quy tắc chung trên tất cả các máy:**

```yaml
relabel_configs:
  - action: hashmod
    source_labels: [job, __address__]
    separator: ";"
    modulus: 3
    target_label: __tmp_shard
  - action: keep
    source_labels: [__tmp_shard]
    regex: "0"
```

Trong ba máy, chỉ thay `keep.regex` như bảng:

| Máy | Bucket được giữ |
|---|---|
| A | `"0"` |
| B | `"1"` |
| C | `"2"` |
| A2 (HA của A) | `"0"` |

A2 phải có cùng discovery, target labels và relabel logic với A, nhưng **TSDB riêng** và nhãn `replica` riêng. Trong backend hợp nhất, cấu hình dedup giữa A/A2. B và C có thể được bổ sung replica tương tự nếu cần HA đầy đủ.

Không cần đoán trước bucket của từng target: sau khi có danh sách discovery thật, Prometheus tự tính hash. Điều cần kiểm tra là **hợp các tập active target của A/B/C bằng tập được discovery sau các bộ lọc chung**, và **giao của các tập ở khác shard logic rỗng**. Giao của A/A2 là **dự kiến**.

Để xem tổng request/giây của tất cả target:

```promql
sum(rate(http_requests_total{job="api"}[5m]))
```

Truy vấn này chỉ đúng cho **toàn hệ thống** khi chạy qua một nguồn dữ liệu có đủ **tất cả shard và đã deduplicate các replica HA**. Chạy riêng trên A sẽ chỉ thấy bucket 0. Metric `http_requests_total` là ví dụ, phải được ứng dụng instrument và xuất thật.

**Khi một máy lỗi:** A2 có thể tiếp tục scrape shard 0; nếu B lỗi và chưa có B2, shard 1 mất khả năng thu thập. `hashmod` không tự chuyển shard 1 sang A/C.

**Khi tăng lên bốn shard:** chuẩn bị đủ bộ cấu hình `modulus: 4`, triển khai các bucket 0..3, giám sát coverage, chuyển nguồn query/rules/remote storage có kiểm soát, rồi ngừng bộ shard cũ. Không chỉ thêm D với `regex: "3"` trong khi A/B/C vẫn dùng `modulus: 3`.

### 11.3. Câu hỏi tự đánh giá

**Câu 1.** `hashmod` có tự loại target sau khi tính hash không?

**Đáp án:** Không. Nó ghi phần dư vào `target_label`; phải có `keep` hoặc `drop` thích hợp nếu muốn chọn target.

**Câu 2.** Trong `relabel_configs`, vì sao không nên mặc định hash theo `instance`?

**Đáp án:** `instance` thường chỉ được gán sau target relabeling nếu chưa được đặt trước đó. Nhiều target có thể thiếu nhãn này trong lúc hash và cùng dùng đầu vào rỗng.

**Câu 3.** `modulus: 4` trả về các giá trị nào?

**Đáp án:** `"0"`, `"1"`, `"2"`, `"3"`. Không có giá trị `"4"`.

**Câu 4.** Vì sao hai replica của cùng shard phải dùng cùng `regex`?

**Đáp án:** Để cùng scrape phần target đó làm dự phòng. Chúng có TSDB riêng và cần cơ chế query/alert dedup phù hợp.

**Câu 5.** Khi thay `modulus: 2` thành `modulus: 3`, các target cũ có chắc giữ bucket không?

**Đáp án:** Không. Kết quả chia dư thay đổi, nhiều target được gán lại. Cần chuyển đổi toàn bộ cấu hình có kiểm soát.

**Câu 6.** Với 300 target, ba shard có phải mỗi shard chắc chắn 100 target không?

**Đáp án:** Không. Hashing giúp phân phối dự kiến tương đối đều khi khóa đa dạng, nhưng không bảo đảm số target bằng nhau hoặc tải CPU/RAM tương đương.

**Câu 7.** Dùng `metric_relabel_configs` để giữ 50% series đã scrape có giảm số HTTP scrape tới target không?

**Đáp án:** Không. Metric relabeling diễn ra sau scrape; target sharding cần `relabel_configs` trước scrape.

**Câu 8.** Một query local trên shard 1 có thể tự tính tổng lưu lượng của cả shard 0 và 2 không?

**Đáp án:** Không. Phải dùng nguồn dữ liệu/query layer có đầy đủ các shard hoặc thiết kế federation/tổng hợp phù hợp.

## 12. Ghi nhớ

- `hashmod` băm chuỗi ghép từ `source_labels`, lấy phần dư theo `modulus` và ghi kết quả vào `target_label`. **Nó không tự loại target**; dùng `keep` hoặc `drop` để quyết định.
- Để **chia target trước scrape**, đặt `hashmod` + `keep` trong `scrape_configs[].relabel_configs`. Nên dùng khóa có sẵn trong target relabeling như `__address__`, có thể kết hợp `job`. Tránh dựa vào `instance` chưa được đặt.
- Mỗi shard phải dùng **cùng discovery, cùng hash key, separator, modulus và các bước relabel trước đó**; chỉ bucket keep khác nhau giữa các shard logic.
- Nhãn tạm `__tmp_shard` bị loại khỏi bộ nhãn cuối; kiểm tra bằng Service Discovery/Targets và API, không trông đợi truy vấn `up{__tmp_shard="..."}` trong TSDB.
- **Sharding chia tải**, còn **HA nhân bản việc scrape trong từng shard**. Dữ liệu từ các shard/replica chỉ được tổng hợp chính xác khi thiết kế lớp truy vấn và deduplication phù hợp.
- **Thay số shard làm đổi phân phối**, có thể gây gaps hoặc duplicates trong quá trình chuyển; triển khai có kiểm soát và kiểm tra coverage.
- `hashmod` không giải quyết cardinality label hoặc target nặng; tiếp tục tối ưu instrumentation, histogram, scrape interval, TSDB và quy tắc truy vấn/cảnh báo.

## Tài liệu tham khảo

- [Prometheus — Configuration / relabel_config](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config): các trường `source_labels`, `separator`, `modulus`, `target_label`, action `hashmod` và thời điểm relabel.
- [PromLabs — Hashing and Sharding on Label Values](https://training.promlabs.com/training/relabeling/writing-relabeling-rules/hashing-and-sharding-on-label-values/): ví dụ `hashmod` kết hợp `keep` để chia target.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): giới hạn phạm vi đánh giá rules trên nguồn dữ liệu mà server truy vấn được.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): chi phí và hành vi của remote write.
- [Prometheus — Querying API / Targets](https://prometheus.io/docs/prometheus/latest/querying/api/#targets): danh sách targets, nhãn khám phá và nhãn cuối.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): thực hành nhãn và cardinality.
