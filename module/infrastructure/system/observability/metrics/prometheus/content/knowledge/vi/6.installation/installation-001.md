# Lựa chọn phiên bản Prometheus và kiểm tra tính tương thích của công cụ đi kèm

## Mục tiêu bài học

Prometheus là trung tâm của một hệ thống giám sát metrics dạng chuỗi thời gian: nó **scrape** endpoint của ứng dụng và exporter, dùng **service discovery/relabeling** để quản lý target, lưu dữ liệu trong **TSDB**, thực thi **PromQL**, đánh giá **recording/alerting rules** và cung cấp dữ liệu cho **Grafana**. Vì thế, lựa chọn phiên bản Prometheus không chỉ là chọn một Docker image; đó còn là quyết định về các giao thức, định dạng dữ liệu, cấu hình, phiên bản client/exporter, API và khả năng nâng cấp của cả hệ thống.

Sau bài học, bạn có thể:

- Phân biệt phiên bản phát hành ổn định, bản vá LTS và bản thử nghiệm.
- Chọn phiên bản dựa trên yêu cầu ổn định, hỗ trợ, bảo mật và tính năng cần dùng.
- Lập ma trận tương thích giữa Prometheus, `promtool`, exporter, client library, Alertmanager, Grafana, Operator, Helm và remote storage.
- Kiểm tra một cấu hình bằng đúng công cụ của phiên bản sẽ triển khai, sau đó xác nhận scrape, query, alert và dashboard thực sự hoạt động.
- Phát hiện những thay đổi quan trọng khi nâng cấp Prometheus 2.x lên 3.x.
- Lập kế hoạch thử nghiệm, chuyển đổi và khôi phục khi nâng cấp.

> **Phạm vi:** Bài thuộc chương **Cài đặt** của mô-đun `OBSERVABILITY_METRICS_PROMETHEUS`. Các lệnh dùng để minh họa quy trình lựa chọn và xác minh tương thích; một hệ thống production còn cần thiết kế storage, HA, phân quyền và cấu hình mạng riêng.

## 1. Hiểu đúng các loại phiên bản

Prometheus công bố các bản phát hành từ kho chính thức, có bản binary theo hệ điều hành/kiến trúc và Docker image. Các phiên bản có dạng `major.minor.patch`; cần phân biệt **chất lượng phát hành** và **chính sách hỗ trợ**.

| Loại | Ý nghĩa | Khi phù hợp | Lưu ý |
|---|---|---|---|
| **Stable release** | Bản chính thức của một minor release | Cần tính năng, cải tiến và bản sửa lỗi mới của nhánh ổn định | Minor release bình thường có chu kỳ sửa lỗi ngắn; phải theo dõi các bản phát hành tiếp theo |
| **LTS (Long-Term Support)** | Nhánh được chọn để nhận các bản vá ưu tiên trong thời gian dài hơn | Production kiểm soát thay đổi chặt, muốn giảm tần suất nâng minor | Không đồng nghĩa tất cả lỗi đều được sửa; chủ yếu chọn lọc lỗi mức độ cao |
| **Patch release** | Bản sửa lỗi trong cùng nhánh minor, ví dụ `3.13.5 → 3.13.6` | Nhận bản sửa lỗi bảo mật hoặc sửa lỗi quan trọng | Vẫn đọc release notes và thử nghiệm |
| **Release candidate / prerelease** | Bản trước khi stable, ví dụ `-rc.0` | Phòng lab, staging, thử tích hợp trước phát hành | Tránh dùng trực tiếp cho production quan trọng nếu chưa có lý do và đánh giá rủi ro riêng |

Theo chính sách hiện hành, Prometheus thường bắt đầu một chu kỳ minor mới khoảng **6 tuần**. LTS nhận các bản vá được chọn trong khoảng **một năm**, nhất là các vấn đề nghiêm trọng; các bản minor thông thường thường không tiếp tục nhận bản vá sau khi chu kỳ minor kế tiếp bắt đầu. Kiểm tra danh sách LTS còn được hỗ trợ trước mỗi đợt nâng cấp.

### 1.1. Ảnh chụp phiên bản tại ngày 06/12/2026

Thông tin sau được đối chiếu tại trang tải về và chính sách release chính thức vào ngày **06/12/2026**. Đây là dữ liệu có thời điểm, **không phải bảng phiên bản cố định cho mọi năm**.

| Nhánh | Phiên bản được niêm yết | Ngày phát hành ghi trên trang tải | Trạng thái |
|---|---|---|---|
| Stable mới nhất | **Prometheus 3.16.0** | 04/11/2026 | Latest stable |
| LTS còn hỗ trợ | **Prometheus 3.13.6** | 02/12/2026 | LTS, nhánh `3.13` được hỗ trợ đến **31/07/2027** |
| Bản thử nghiệm | **Prometheus 3.17.0-rc.0** | 30/11/2026 | Pre-release, không phải bản stable |

**Cách diễn giải:** `3.17.0-rc.0` có số minor lớn hơn `3.16.0` nhưng vẫn là **release candidate**. `3.13.6` được phát hành sau `3.16.0` nhưng là **bản vá của một nhánh LTS cũ hơn**. Không được chọn bằng cách sắp xếp số version hoặc ngày phát hành mà bỏ qua nhãn stable/LTS/prerelease.

**Ví dụ quyết định:**

- Một hệ thống thanh toán vận hành 24/7, cần thay đổi có kiểm soát, không phụ thuộc tính năng chỉ có ở `3.16`: có thể ưu tiên **3.13.6 LTS** sau khi kiểm tra các thành phần đi kèm.
- Một hệ thống cần tính năng đã phát hành chính thức ở `3.16` và có môi trường staging/đội trực vận hành: cân nhắc **3.16.0 stable** sau khi đọc release notes.
- Muốn kiểm thử một thay đổi ở `3.17.0-rc.0`: chạy trong **lab/staging**, lập báo cáo tương thích và chỉ chuyển sang production khi có bản stable phù hợp và được phê duyệt.

Trước khi cài đặt thực tế ở một ngày khác, xem lại:

- [Prometheus Download](https://prometheus.io/download/)
- [Release cycle và LTS](https://prometheus.io/docs/introduction/release-cycle/)
- [Prometheus releases](https://github.com/prometheus/prometheus/releases)

## 2. Chọn phiên bản dựa trên yêu cầu, không chỉ dựa trên “latest”

Một quyết định phiên bản nên bắt đầu từ **bộ yêu cầu có thể kiểm tra**.

### 2.1. Năm câu hỏi trước khi chọn

1. **Môi trường nào?** Lab, học tập, staging hay production? Production cần SLA/SLO, thời gian bảo trì, phương án rollback và kế hoạch hỗ trợ.
2. **Cần tính năng nào?** PromQL, service discovery, remote write, native histogram, Agent mode, tính năng experimental hay các cờ cấu hình mới?
3. **Hệ thống tích hợp gồm gì?** Grafana, Alertmanager, exporter, client library, Prometheus Operator, Helm chart, Thanos/Mimir, OTel Collector và nền tảng Kubernetes nào?
4. **Đường nâng cấp từ đâu?** Hiện đang ở v2.x hay v3.x? TSDB đang lưu ở đâu, có dữ liệu lâu dài không, có cần giữ rules hoặc dashboard cũ?
5. **Cần hỗ trợ tới lúc nào?** Nhánh LTS đang còn hạn? Có bản vá bảo mật được phát hành sau bản đang chạy không?

### 2.2. Quy trình lựa chọn

~~~mermaid
flowchart TD
    A["Thu thập yêu cầu và inventory stack"] --> B{"Có tính năng cần một phiên bản mới hơn LTS?"}
    B -->|"Không"| C["Xem nhánh LTS đang được hỗ trợ"]
    B -->|"Có"| D["Xem stable release đáp ứng tính năng"]
    C --> E["Kiểm tra bản vá mới nhất trong nhánh LTS"]
    D --> F["Kiểm tra release notes và feature flags"]
    E --> G["Lập ma trận tương thích"]
    F --> G
    G --> H{"Exporter, API, rules, Grafana, storage đều tương thích?"}
    H -->|"Chưa"| I["Nâng công cụ đi kèm hoặc điều chỉnh lựa chọn"]
    I --> G
    H -->|"Có"| J["Thử staging, canary và phương án rollback"]
    J --> K["Chốt version + artifact digest"]
~~~

Không có yêu cầu bắt buộc **Prometheus, Grafana và Alertmanager phải có cùng số phiên bản**. Chúng là những dự án độc lập. Điều quan trọng là tổ hợp phiên bản phải tương thích qua giao thức, cấu hình, API và các tính năng thực sự sử dụng.

### 2.3. Ghi quyết định phiên bản

Một bản ghi quyết định nên tối thiểu có:

| Trường | Ví dụ minh họa |
|---|---|
| Environment | `prod` |
| Server dự kiến | `Prometheus 3.13.6 LTS` |
| Lý do | Cần thay đổi ổn định và còn thời hạn hỗ trợ |
| Platform | `linux/amd64`, Docker/Kubernetes cụ thể |
| Deployment | Binary hoặc image; tag và digest được khóa |
| Phụ thuộc | Grafana, Alertmanager, exporter, client, Operator/Helm, remote storage |
| Tính năng bắt buộc | `scrape`, relabeling, PromQL và một bộ rules đã định |
| Bằng chứng | Link release notes, matrix tương thích và kết quả chạy thử |
| Rollback | Version dự phòng + dữ liệu snapshot và quy trình khôi phục |
| Người duyệt | Chủ sở hữu vận hành và người chịu trách nhiệm bảo mật |

Đây là **mẫu tài liệu**, không phải xác nhận rằng các công cụ trong môi trường cụ thể đã được thử nghiệm.

## 3. Các lớp tương thích cần kiểm tra

### 3.1. Bản đồ hệ thống

~~~mermaid
flowchart LR
    APP["Ứng dụng + client library"] -->|"Metrics exposition"| PROM["Prometheus Server"]
    EX["Node / Blackbox / DB exporters"] -->|"Metrics exposition"| PROM
    SD["Kubernetes / Cloud SD"] -->|"Target metadata"| PROM
    PROM -->|"Prometheus HTTP API"| G["Grafana"]
    PROM -->|"Alerts API"| AM["Alertmanager"]
    PROM -->|"Remote write/read"| RS["Mimir / Thanos / kho metrics"]
    P["promtool"] -->|"Validate config và rules"| PROM
    OP["Prometheus Operator / Helm"] -->|"Tạo cấu hình, StatefulSet"| PROM
~~~

Hệ thống có thể không dùng tất cả thành phần này. Chỉ đưa những công cụ thực sự có mặt vào ma trận tương thích, nhưng cần kiểm tra đến **phiên bản cụ thể và cấu hình tính năng**, không chỉ ghi “có hỗ trợ Prometheus”.

### 3.2. Ma trận kiểm tra theo thành phần

| Thành phần | Điểm tương thích cần kiểm tra | Cách xác minh thực tế |
|---|---|---|
| **Prometheus binary/image** | OS, CPU architecture, image tag/digest, cấu hình lưu TSDB, các CLI flags | `prometheus --version`, release notes, platform metadata, staging start |
| **promtool** | Parser config/rules và tập cú pháp PromQL của đúng phiên bản server | Dùng `promtool` đi kèm **cùng bản release** để `check config`, `check rules` và `test rules` |
| **Client library** (Go, Java, Python, v.v.) | Kiểu metric, exposition format, Content-Type, metric naming, native histogram/exemplars nếu cần | Test endpoint `/metrics` và kiểm tra `up`/series trong Prometheus đích |
| **Exporters** | Metric exposition, Content-Type, auth/TLS, exporter flags, tên metric/label đổi khi nâng bản | Scrape thử từng job, kiểm tra `up`, metric contract và logs |
| **Alertmanager** | API cảnh báo, labels/annotations, route và receiver, auth/TLS, webhook integrations | Gửi alert thử an toàn; xem Alertmanager nhận, group và route đúng |
| **Grafana** | Prometheus data source, HTTP API, PromQL, query range, exemplars/native histograms, provisioning | `Save & test`, query `up`, mở dashboard và thử panel trọng yếu |
| **Prometheus Operator** | Bản Operator ↔ Kubernetes ↔ Prometheus ↔ Alertmanager ↔ CRD schema | Đọc ma trận chính thức, kiểm tra CRDs, thử tạo/sửa Prometheus CR và reconcile |
| **Helm chart** | **Chart version** khác **appVersion** và image thực, giá trị `values.yaml`, CRD migration | `helm show chart`, `helm show values`, `helm template` và kiểm tra image được render |
| **Remote storage / remote write** | Giao thức v1/v2, native histograms, exemplars, metadata, xác thực, retention, HA/dedup | Gửi sample thử, kiểm tra queue lag/failures và truy vấn ở backend |
| **Thanos sidecar/querier, OTel Collector** | Phiên bản API/giao thức, TSDB access nếu đọc block, sample type và chuyển đổi dữ liệu | Dùng tài liệu tương thích riêng từng dự án, kiểm tra ingest/query end-to-end |

**Lưu ý về Grafana:** Prometheus data source được tích hợp sẵn; cần cấu hình đúng loại backend (Prometheus, Mimir, Thanos...) và URL. Grafana có thể sử dụng HTTP API chuẩn của Prometheus mà không cần “cùng major version”. Một số tính năng như native histogram và exemplar cần cả **server + data source/backend + panel/query** hỗ trợ.

**Lưu ý về Alertmanager:** Phiên bản Alertmanager có vòng đời phát hành riêng. Tại ngày 06/12/2026, trang download chính thức niêm yết **Alertmanager 0.35.1** là bản latest. Đây là ví dụ minh họa về hai hệ thống có số phiên bản khác nhau, **không có nghĩa** mọi tổ hợp Prometheus 3.x và Alertmanager 0.35.1 đã được chứng minh tương thích trong môi trường của bạn.

### 3.3. Prometheus Operator và Kubernetes cần kiểm tra theo ma trận

Operator điều khiển các resource như `Prometheus`, `ServiceMonitor`, `PodMonitor` và `PrometheusRule`. Cần xem tối thiểu ba trục:

1. **Kubernetes version ↔ Operator version:** API/CRD và các tính năng Kubernetes mà Operator sử dụng.
2. **Operator version ↔ Prometheus/Alertmanager version:** khả năng sinh cấu hình, các trường trong CRD và phiên bản được thử nghiệm end-to-end.
3. **Operator/Chart ↔ image thực tế:** phiên bản được cài trong cluster có thể khác kỳ vọng nếu giá trị override sai.

Ví dụ dựa trên ma trận công bố tại thời điểm viết: **Prometheus Operator ≥ 0.84.0 yêu cầu Kubernetes ≥ 1.25.0** trong cấu hình thông thường (có ngoại lệ dùng feature gate ở một số Kubernetes cũ). Đây là quan hệ **Operator–Kubernetes**, không phải giới hạn Kubernetes do Prometheus server độc lập đặt ra.

Danh sách “supported” và danh sách **đã chạy end-to-end test** có thể khác nhau. Với production, ưu tiên tổ hợp gần phiên bản mà bộ thử nghiệm của Operator sử dụng; luôn tra bảng mới nhất tại [Prometheus Operator compatibility](https://prometheus-operator.dev/docs/getting-started/compatibility/).

### 3.4. Helm: chart version khác phiên bản server

Khi cài `prometheus-community/prometheus` hoặc `prometheus-community/kube-prometheus-stack`, người vận hành thường thấy nhiều phiên bản:

- **Helm chart version:** đóng gói template, values, CRDs hoặc dependencies.
- **Chart appVersion:** mô tả ứng dụng chính theo cách chart chọn; không được suy ra chắc chắn là version của **mọi** container.
- **Image tag/digest:** giá trị thực tế được render cho Prometheus, Operator, Alertmanager, sidecar và exporter.
- **CRD API version:** cấu trúc resource mà Operator nhận.

Các bước chỉ đọc để kiểm tra chart:

~~~bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update

helm search repo prometheus-community/kube-prometheus-stack --versions
helm show chart prometheus-community/kube-prometheus-stack --version CHART_VERSION
helm show values prometheus-community/kube-prometheus-stack --version CHART_VERSION
~~~

Thay `CHART_VERSION` bằng một **phiên bản chart có thật** đã chọn. Sau khi chuẩn bị file values, render trước khi áp dụng:

~~~bash
helm template observability prometheus-community/kube-prometheus-stack \
  --version CHART_VERSION \
  --namespace monitoring \
  --values values.yaml
~~~

Kiểm tra các `image:` trong manifest được render, kiểu CRD/PrometheusSpec được sử dụng, PVC và các cấu hình liên quan. **Không** lấy `helm show chart` làm bằng chứng duy nhất của version server đang chạy.

## 4. Kiểm tra release chính thức và nguồn cài đặt

### 4.1. Chọn artifact đúng nền tảng

Trước khi tải:

- Kiểm tra `linux/amd64`, `linux/arm64`, `windows/amd64` hoặc kiến trúc phù hợp.
- Chọn nguồn chính thức từ `prometheus.io/download` hoặc kho release `prometheus/prometheus`.
- Lưu release notes, checksum/signature và version vào tài liệu triển khai.
- Khi dùng image, khóa **tag cụ thể**, và trong production nên khóa thêm **image digest** đã xác minh thay vì dùng `latest`.
- Kiểm tra thư mục lưu TSDB có đủ dung lượng, quyền ghi và retention phù hợp; đây là dữ liệu có trạng thái, không phải container hoàn toàn stateless.

Ví dụ kiểm tra **bản Linux amd64 3.13.6 LTS**. Các lệnh dưới đây là minh họa cho máy Linux có `curl`, `sha256sum` và `tar`:

~~~bash
curl -fL -o prometheus-3.13.6.linux-amd64.tar.gz \
  https://github.com/prometheus/prometheus/releases/download/v3.13.6/prometheus-3.13.6.linux-amd64.tar.gz

# SHA256 tham chiếu từ trang download chính thức (kiểm tra lại khi tải).
sha256sum prometheus-3.13.6.linux-amd64.tar.gz
# 19b5624e7a7af7459131b8187264e2bc9a00babc5400b556c73134307985e7af

tar -xzf prometheus-3.13.6.linux-amd64.tar.gz
./prometheus-3.13.6.linux-amd64/prometheus --version
./prometheus-3.13.6.linux-amd64/promtool --version
~~~

**Quan trọng:** Dòng SHA256 sau dấu `#` là giá trị tham chiếu, không phải đầu ra tự động đã được xác thực từ máy người đọc. Chỉ coi file tải về hợp lệ khi **checksum thực tế trùng hoàn toàn** với checksum được công bố và nguồn phát hành đáng tin cậy. Nếu checksum không khớp, dừng triển khai.

### 4.2. Kiểm tra chính xác binary đang chạy

~~~bash
prometheus --version
promtool --version
~~~

Với Docker:

~~~bash
docker image inspect prom/prometheus:v3.13.6
docker run --rm prom/prometheus:v3.13.6 --version
~~~

Với Kubernetes:

~~~bash
kubectl -n monitoring get pods
kubectl -n monitoring get statefulsets
kubectl -n monitoring describe pod PROMETHEUS_POD
~~~

Các lệnh Kubernetes cần thay `PROMETHEUS_POD` bằng Pod đã xác nhận. `describe` giúp xem image tag/digest và trạng thái thực tế. Nếu quản lý bằng Operator, cần kiểm tra thêm CR/Helm release và manifest sinh ra. Trong Prometheus, metric `prometheus_build_info` cũng có label `version` để kiểm tra version đang phục vụ truy vấn.

Không dựa duy nhất vào tên file cấu hình hoặc image trong manifest trước triển khai: **binary đang chạy** mới là nguồn bằng chứng của môi trường hiện tại.

## 5. Ví dụ cài một phiên bản được khóa để kiểm tra tương thích

Phần này trình bày một môi trường lab tối thiểu. Ví dụ chọn `3.13.6` vì đó là LTS còn hỗ trợ tại thời điểm bài học. Khi tái sử dụng sau này, hãy **cập nhật version** trước khi chạy.

### 5.1. File `prometheus.yml`

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["localhost:9090"]
~~~

Target `localhost:9090` đúng trong trường hợp Prometheus tự scrape chính container của mình. Nếu target là ứng dụng khác trong Docker network, dùng **DNS service/container tương ứng**, không dùng `localhost`.

### 5.2. File `compose.yaml`

~~~yaml
services:
  prometheus:
    image: prom/prometheus:v3.13.6
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --storage.tsdb.retention.time=15d

volumes:
  prometheus-data:
~~~

Chạy trong thư mục chứa đúng hai file trên:

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs --tail=50 prometheus
~~~

`127.0.0.1:9090:9090` chỉ công bố cổng về loopback của **máy host**. Với production, đặt Prometheus sau cơ chế mạng và bảo vệ truy cập phù hợp; tránh đưa giao diện quản trị/query trực tiếp ra Internet.

**Đây là lab**: không tự bao gồm HA, snapshot/backup, Alertmanager, exporters, TLS, persistent storage policy chi tiết hoặc cấu hình lưu trữ dài hạn. Những phần đó phải được thiết kế theo yêu cầu triển khai thực tế.

### 5.3. Kiểm tra cấu hình bằng `promtool` cùng release

Chạy `promtool` bên trong image Prometheus vừa chọn để tránh lỗi do bản công cụ và server khác nhau:

~~~bash
docker compose exec prometheus /bin/promtool --version

docker compose exec prometheus \
  /bin/promtool check config /etc/prometheus/prometheus.yml
~~~

Với cấu hình ngoài container, cũng có thể dùng binary `promtool` đi kèm bản tarball của server. Khi thêm file rules (ví dụ `payment-rules.yml`):

~~~bash
promtool check config prometheus.yml
promtool check rules payment-rules.yml
~~~

Một cấu hình **pass cú pháp** vẫn có thể thất bại khi kết nối target, do TLS, DNS, xác thực hoặc do exporter trả định dạng không hợp lệ. Vì vậy cần bước kiểm tra runtime tiếp theo.

### 5.4. Health, readiness, target và PromQL

~~~bash
curl -fsS http://127.0.0.1:9090/-/healthy
curl -fsS http://127.0.0.1:9090/-/ready

curl -G -fsS \
  --data-urlencode 'query=up{job="prometheus"}' \
  http://127.0.0.1:9090/api/v1/query

curl -G -fsS \
  --data-urlencode 'query=prometheus_build_info' \
  http://127.0.0.1:9090/api/v1/query
~~~

Kỳ vọng trong lab:

| Kiểm tra | Kỳ vọng |
|---|---|
| `/-/healthy` | HTTP 200 khi process khỏe; endpoint không chứng minh mọi scrape thành công |
| `/-/ready` | HTTP 200 khi server sẵn sàng phục vụ query |
| `up{job="prometheus"}` | Giá trị **1** sau một lần self-scrape thành công |
| `prometheus_build_info` | Có label phiên bản phù hợp binary đã triển khai |
| Trang `/targets` | Target `prometheus` ở trạng thái **UP** |

Nếu `up=0`, cần kiểm tra endpoint, logs, DNS, TLS và scrape error. Nếu Prometheus chưa kịp hoàn thành lần scrape đầu tiên, có thể chưa thấy series `up`; đừng suy ra cấu hình sai chỉ từ một lần query ngay sau khi process khởi động.

## 6. Kiểm tra phiên bản đi kèm theo đường đi dữ liệu

### 6.1. Exporter và client library: kiểm tra giao thức thật

Ví dụ một exporter Node Exporter tại `http://node-exporter:9100/metrics`:

~~~bash
curl -sS -D - -o /dev/null http://node-exporter:9100/metrics
~~~

Lệnh ví dụ cần chạy **từ nơi có thể phân giải DNS `node-exporter`**. Kiểm tra:

- HTTP status và `Content-Type` của endpoint.
- Endpoint có trả metrics Prometheus/OpenMetrics hợp lệ không.
- `up{job="node-exporter"}` có giá trị 1 không.
- Các metric từng dùng trong recording/alerting rules còn xuất hiện với cùng tên/nhãn không.
- Sau khi nâng exporter, có metric nào đổi tên, đổi đơn vị, thay bộ label hoặc bị bỏ không.

**Thay đổi quan trọng ở Prometheus 3.x:** server nghiêm ngặt hơn với header `Content-Type`. Một endpoint thiếu hoặc trả header không hợp lệ mà Prometheus 2.x từng chấp nhận có thể bị **scrape fail** trong 3.x. Cách sửa ưu tiên là cập nhật exporter/client library để trả header chuẩn; cấu hình `fallback_scrape_protocol` chỉ nên dùng có chủ đích khi đã kiểm tra định dạng dữ liệu thực.

Ví dụ công cụ kiểm tra theo job:

~~~bash
promtool check service-discovery prometheus.yml node-exporter
~~~

Lệnh trên kiểm tra kết quả discovery và relabeling theo file config/job được chọn; không thay thế bước scrape thực tế.

### 6.2. PromQL và rules: tương thích cú pháp chưa đủ

Một rule có thể dùng cú pháp hợp lệ nhưng thay đổi kết quả do semantics của PromQL. Ví dụ:

~~~yaml
groups:
  - name: api-slo
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total[5m]))

      - alert: APIServerErrorsHigh
        expr: |
          sum by (job) (rate(http_requests_total{code=~"5.."}[5m]))
          /
          clamp_min(sum by (job) (rate(http_requests_total[5m])), 1e-9)
          > 0.05
        for: 5m
        labels:
          severity: warning
~~~

Kiểm tra bằng:

~~~bash
promtool check rules api-slo.rules.yml
~~~

Sau đó đánh giá các truy vấn trên dữ liệu staging thực tế và dùng `promtool test rules` với unit-test fixture cho các tình huống biên như **counter reset**, traffic bằng 0 và lỗi 5xx tăng. `check rules` xác nhận file hợp lệ theo công cụ đang dùng; **không** xác nhận SLO hay alert behavior đúng với dữ liệu thực.

Khi nâng cấp major, rà soát **functions, feature flags, query range và subqueries** được dashboard/rules sử dụng. Ví dụ trong migration lên v3, hàm `holt_winters` đã được đổi thành `double_exponential_smoothing` và thuộc nhóm tính năng experimental. Rule/dashboard dùng hàm cũ cần được chỉnh sửa trước khi rollout.

### 6.3. Grafana: kiểm tra HTTP API và cấu hình data source

Grafana cung cấp Prometheus data source sẵn có. Một số phép kiểm tra quan trọng:

1. Chọn đúng data source type: **Prometheus** nếu backend là Prometheus server, hoặc loại tương ứng khi dùng Mimir/Thanos.
2. Cấu hình URL mà **Grafana server** có thể truy cập. Nếu Prometheus và Grafana ở hai container khác nhau, `localhost:9090` trong Grafana **không** chỉ sang Prometheus.
3. Bấm **Save & test** để xác nhận có thể truy vấn HTTP API.
4. Mở Explore và chạy `up`, `rate(prometheus_http_requests_total[5m])` nếu metric có mặt, sau đó kiểm tra dashboard thực tế.
5. Nếu cần **native histograms/exemplars**, thử truy vấn tương ứng và panel hỗ trợ; tránh suy ra chỉ từ việc data source kết nối thành công.
6. Kiểm tra biến dashboard, template labels, annotation, query step và retention có làm dữ liệu hiển thị khác sau nâng cấp không.

Theo tài liệu Grafana, các tính năng khả dụng phụ thuộc **Prometheus type** đã chọn. Cấu hình đúng loại backend còn ảnh hưởng API metadata, exemplars và các tính năng đặc biệt. Tham khảo [Grafana Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/).

### 6.4. Alertmanager: kiểm tra luồng alert end-to-end

Một cấu hình server tối giản tham khảo:

~~~yaml
alerting:
  alertmanagers:
    - static_configs:
        - targets: ["alertmanager:9093"]
~~~

Cần bảo đảm:

- Endpoint `alertmanager:9093` truy cập được từ Prometheus.
- Các rule đã tải thành công, alert có nhãn và annotation dự kiến.
- Alertmanager nhận alert, group và route đến receiver **thử nghiệm**.
- Firewall/TLS/auth được cấu hình tương ứng với môi trường.
- Khi nâng Alertmanager, kiểm tra routing/template/receiver integrations có thay đổi không.

Việc `/-/ready` của Prometheus trả 200 hoặc rule hiển thị trên Prometheus **không chứng minh** Alertmanager đã gửi thông báo thành công. Nên kiểm tra ít nhất một alert an toàn, không gây ảnh hưởng tác nghiệp.

### 6.5. Remote write, TSDB và hệ thống lưu trữ khác

Nếu dùng Thanos, Mimir hoặc remote storage:

- Đọc chính sách tương thích của **bên nhận** và phiên bản của giao thức remote write.
- Kiểm tra hỗ trợ đối với **native histograms**, exemplars, metadata, sample compression và khả năng giữ labels.
- Đo queue lag, failed samples, retry, throughput và độ trễ dữ liệu tới backend.
- Thử truy vấn cùng metric ở Prometheus nguồn và storage đích để kiểm tra không mất hoặc nhân đôi dữ liệu.
- Với HA/replica, xác nhận cơ chế dedup, external labels và khả năng chịu lỗi.

Đừng suy ra **backend hỗ trợ mọi tính năng mới của Prometheus** chỉ vì nó nhận được HTTP request remote write. Phiên bản format/giao thức và kiểu dữ liệu phải được thử đúng.

## 7. Các thay đổi đáng kiểm tra khi nâng Prometheus 2.x lên 3.x

Nâng major version là lúc cần đọc migration guide, dù API có các cam kết ổn định.

| Chủ đề | Điều cần chú ý | Tác động có thể xảy ra |
|---|---|---|
| **Scrape Content-Type** | v3 yêu cầu header hợp lệ hoặc fallback được cấu hình có chủ đích | Exporter cũ đang UP ở v2 chuyển thành DOWN ở v3 |
| **Flags** | Một số `--enable-feature` cũ đã thành hành vi mặc định hoặc bị thay bằng CLI flag chuyên dụng | Container không khởi động như kỳ vọng hoặc chỉ còn warning |
| **Tên metric/label UTF-8** | v3 hỗ trợ UTF-8 trong metric và label names | Truy vấn, relabeling hoặc hệ thống parsing downstream có giả định ASCII cũ |
| **PromQL** | Một số hàm và hành vi range/subquery thay đổi | Dashboard/rule có thể báo lỗi hoặc đổi kết quả |
| **TSDB và downgrade** | Cần xem ranh giới tương thích on-disk trước khi rollback | Không thể mở dữ liệu cũ bằng mọi bản Prometheus thấp hơn |
| **Remote read** | Hợp đồng storage/query có thay đổi liên quan selector | Một số storage adapter bên thứ ba có thể hoạt động sai |
| **Native histogram** | Ở v3.9+, feature flag `native-histograms` không còn tác dụng; scrape cần `scrape_native_histograms: true` | Metric histogram không xuất hiện dưới kiểu sample mong đợi |

### 7.1. Vì sao Content-Type là thay đổi thực tế quan trọng?

Prometheus 2.x có thể mặc định đọc payload như Prometheus text protocol khi header thiếu/sai. Prometheus 3.x coi những trường hợp đó là scrape error nếu không có cấu hình fallback phù hợp.

Ví dụ cấu hình **tạm thời cho exporter cũ mà đã xác minh thực sự trả text 0.0.4**:

~~~yaml
scrape_configs:
  - job_name: legacy-exporter
    fallback_scrape_protocol: PrometheusText0.0.4
    static_configs:
      - targets: ["legacy-exporter:9100"]
~~~

**Không áp dụng fallback chung cho mọi target.** Kiểm tra payload và header trước, ưu tiên sửa client/exporter tại nguồn. Fallback sai định dạng có thể dẫn tới lỗi parsing hoặc che vấn đề thật.

### 7.2. Flags và chức năng đổi theo phiên bản

Một số ví dụ từ migration guide Prometheus 3.0:

- Agent mode: dùng `--agent` thay cho feature flag `agent` cũ.
- Remote write receiver: dùng `--web.enable-remote-write-receiver` thay cho feature flag tương ứng.
- Các flag như `promql-at-modifier` và `promql-negative-offset` được đưa vào hành vi mặc định của v3.
- Với native histogram trên v3.8+, muốn ingest histogram samples cần thiết lập `scrape_native_histograms: true`; từ v3.9, flag `native-histograms` cũ không còn công dụng bật ingest.

Điểm quan trọng không phải ghi nhớ tất cả tên flag: hãy **so sánh các lệnh khởi động hiện có với `prometheus --help` của phiên bản đích** và migration guide theo đúng nhánh.

### 7.3. TSDB và kế hoạch rollback

Hướng dẫn migration nêu rằng Prometheus v3 TSDB chỉ có thể đọc bởi **Prometheus v2.55 hoặc mới hơn**. Vì vậy, từ v3 không thể đơn giản đưa binary xuống một bản v2 cũ hơn `2.55` rồi giả định toàn bộ dữ liệu vẫn đọc được.

Quy trình rollback cần:

1. Xác định cặp phiên bản **nâng lên/rollback xuống** được hỗ trợ về dữ liệu on-disk.
2. Có bản sao dữ liệu/snapshot và xác minh khôi phục trước khi nâng cấp.
3. Lưu config/rules, image digest và secrets theo cơ chế quản lý an toàn.
4. Phân biệt rollback **binary/config** với rollback **TSDB**; hai thao tác có thể cần kế hoạch khác nhau.
5. Không chạy hai tiến trình Prometheus độc lập cùng ghi vào **một thư mục TSDB**.
6. Kiểm thử rollback ở staging; không thử trực tiếp trên dữ liệu production duy nhất.

Trong môi trường cần retention dài, hãy xem xét chiến lược lưu trữ dài hạn và bản sao dữ liệu thay vì đặt toàn bộ khả năng khôi phục vào một volume của container.

## 8. Quy trình kiểm thử tương thích trước khi rollout

### 8.1. Inventory và baseline

Ghi các thông tin hiện có:

~~~text
Prometheus:       <current-version>, mode=server/agent, image digest
promtool:         <version>
Deployment:       binary / Docker Compose / Helm / Operator
Kubernetes:       <version-if-used>
Operator/chart:   <versions-if-used>
Alertmanager:     <version>
Grafana:          <version>, datasource type, configured version
Exporters:        <job -> exporter version>
Client libraries: <service -> library version>
Remote storage:   <backend, version, protocol>
TSDB:             <retention, storage size, snapshot policy>
Rules/dashboards: <number, required PromQL features>
~~~

Các dấu `<...>` là ô cần điền, không phải cú pháp cấu hình để chạy trực tiếp.

Baseline cần lưu: số target UP/DOWN, scrape duration, lỗi scrape, số active series, CPU/memory/disk, rule evaluation duration/failures, độ trễ remote write, dashboard quan trọng và các alert đang firing.

### 8.2. Test bắt buộc trong staging

| Bước | Kiểm tra | Điều kiện PASS |
|---|---|---|
| 1 | Artifact và binary version | Đúng release, architecture, checksum/digest |
| 2 | Cấu hình/rules | `promtool check config` và `promtool check rules` PASS bằng bản đích |
| 3 | Server startup | `/-/healthy`, `/-/ready` trả 200 đúng kỳ vọng |
| 4 | Targets/discovery | Target dự kiến có mặt, nhãn relabel đúng, `up` ổn định |
| 5 | Query | Query PromQL chính trả dữ liệu hợp lý, không có warning mới |
| 6 | Rules | Recording rules sinh series; alerting rules chạy và có test với dữ liệu biên |
| 7 | Alertmanager | Alert thử tới receiver thử nghiệm; route/group/resolve đúng |
| 8 | Grafana | Data source `Save & test`; dashboard không có lỗi query/biến |
| 9 | Storage/remote write | Sample không mất bất thường; queue không backlog tăng mãi; kiểm tra dữ liệu ở backend |
| 10 | Rollback | Tái triển khai version dự phòng và khôi phục dữ liệu theo phương án đã thử |

Bảng trên là **tiêu chuẩn nghiệm thu**; chưa được coi là PASS khi chưa có kết quả kiểm tra cho phiên bản và môi trường cụ thể.

### 8.3. Canary và triển khai theo từng đợt

Một cách triển khai thận trọng:

1. Tạo Prometheus staging độc lập với dữ liệu/target đại diện; ưu tiên snapshot hoặc dữ liệu mô phỏng, không tạo gánh nặng scrape ngoài dự kiến.
2. Dùng phiên bản đích và cấu hình production tương đương; chạy đủ chu kỳ scrape/rules để bộc lộ lỗi.
3. Đối chiếu song song số target, `up`, cardinality, dữ liệu chính, p95 và cảnh báo giữa bản cũ và mới.
4. Nếu dùng HA, thực hiện rolling upgrade từng replica trong khuôn khổ thiết kế HA; bảo đảm external labels, route và dedup đúng.
5. Theo dõi runtime, storage và remote write sau rollout; có sẵn thủ tục quay lại bản đã phê duyệt.
6. Ghi phiên bản thực chạy và ngày nâng cấp vào inventory.

Không nên để hai hệ thống scrape chung target với chu kỳ quá dày mà không đánh giá chi phí và sự ảnh hưởng lên exporter. Khi chạy song song để so sánh, giữ kiểm thử ở phạm vi kiểm soát được.

## 9. Các tình huống lỗi thường gặp

| Triệu chứng | Nguyên nhân nên kiểm tra | Hướng xử lý |
|---|---|---|
| `promtool` báo trường YAML lạ nhưng server vẫn khởi động hoặc ngược lại | `promtool` khác phiên bản server | Chạy tool từ **cùng release/image** rồi kiểm tra lại |
| Tất cả target exporter cũ DOWN sau v2 → v3 | `Content-Type` thiếu/sai hoặc protocol negotiation khác | Xem scrape error và response headers; nâng exporter hoặc cấu hình fallback đúng |
| Grafana báo kết nối thất bại | URL không truy cập được, dùng `localhost` sai network namespace, auth/TLS lỗi | Kiểm tra DNS/network từ Grafana, thử `Save & test` |
| Rule đã nạp nhưng không cảnh báo | PromQL trả vector rỗng, metric đổi nhãn, điều kiện chưa đủ `for` | Truy vấn biểu thức trực tiếp, xem rules và trạng thái Alertmanager |
| Không thấy native histogram | Client không xuất native, protocol scrape không hỗ trợ, chưa bật ingest | Xác nhận sample type, `scrape_native_histograms`, client và backend |
| Helm nâng xong nhưng server version không đổi | Chart version, `appVersion` và image override bị nhầm | Xem manifest render, Pod spec, `prometheus_build_info` |
| Operator báo lỗi CRD hoặc reconciliation | Kubernetes/Operator/CRD không tương thích | Đối chiếu compatibility matrix, kiểm tra CRD và Operator logs |
| Remote write backlog tăng | Receiver/protocol không tương thích, quota mạng, auth, cấu hình queue | Xem lỗi send, retry, lag và kết quả query bên nhận |
| Downgrade không đọc TSDB | Phiên bản on-disk không tương thích | Dùng đường rollback đã kiểm tra và snapshot phù hợp |
| Dung lượng TSDB tăng sau nâng cấp | Series/churn, retention hoặc histogram mới, scrape interval thay đổi | So baseline, cardinality và bucket/sample; điều chỉnh tại instrumentation |

## 10. Bài tập ứng dụng

### Bài tập 1 — Chọn nhánh phát hành

Một đội cần giám sát payment API production, thay đổi nhỏ và có người trực bảo trì hàng tháng. Đội chưa cần tính năng chỉ xuất hiện ở Prometheus 3.16.0.

**Câu hỏi:** Tại ngày 06/12/2026, bạn ưu tiên nhánh nào? Cần ghi điều kiện nào trước khi quyết định?

**Hướng giải:** Cân nhắc `3.13.6 LTS` vì còn được hỗ trợ tới 31/07/2027. Tuy nhiên, vẫn phải kiểm tra bản vá mới nhất của nhánh, release notes, Grafana/Alertmanager/exporters/backend, kế hoạch backup và test staging. LTS không thay thế compatibility test.

### Bài tập 2 — Exporter DOWN khi nâng v3

Một exporter đang có `up=1` trên Prometheus 2.55. Sau khi chạy Prometheus 3.x, `up=0` mặc dù truy cập URL `/metrics` bằng curl vẫn được HTTP 200. Response không có `Content-Type`.

**Câu hỏi:** Nêu nguyên nhân và cách sửa ưu tiên.

**Hướng giải:** Prometheus v3 xử lý header `Content-Type` nghiêm ngặt hơn. Ưu tiên nâng/sửa exporter trả đúng header. Nếu chưa thể sửa, xác minh payload thật rồi cân nhắc `fallback_scrape_protocol` cho đúng job, kiểm tra lại `up` và dữ liệu.

### Bài tập 3 — Helm chart mới nhưng Prometheus cũ

Một quản trị viên nâng version của chart `kube-prometheus-stack` nhưng metric `prometheus_build_info` vẫn báo phiên bản Prometheus cũ.

**Câu hỏi:** Những nơi cần kiểm tra là gì?

**Hướng giải:** Kiểm tra chart version, values override, image tag/digest trong manifest render, StatefulSet/Pod thực tế, Operator reconciliation và hiệu lực rollout. Không xem số version của Helm chart như số version của Prometheus server.

### Bài tập 4 — Kiểm thử trước khi mở rộng

Một nhóm muốn bật native histogram và gửi lên remote storage. Kết nối remote write trả HTTP thành công nhưng Grafana không hiển thị phân vị.

**Câu hỏi:** Mốc nào trong chuỗi dữ liệu phải xác minh?

**Hướng giải:** Từ client library → exposition format → scrape protocol và `scrape_native_histograms` → kiểu sample trong Prometheus TSDB → remote write protocol/backend hỗ trợ histogram → PromQL và data source Grafana. Kết nối thành công chỉ chứng minh một bước của chuỗi.

## 11. Checklist trước khi chốt phiên bản

- [ ] Đã xác nhận release mới nhất, LTS còn hạn và bản vá theo **ngày triển khai thực tế**.
- [ ] Version được chọn đáp ứng tính năng cần thiết, chính sách hỗ trợ và yêu cầu bảo mật.
- [ ] OS/architecture, binary checksum hoặc image digest được xác minh.
- [ ] `prometheus` và `promtool` đúng cặp phiên bản; config/rules đã được kiểm tra.
- [ ] Mọi exporter/client library quan trọng trả exposition và `Content-Type` hợp lệ.
- [ ] Grafana data source truy cập đúng Prometheus; dashboard/PromQL chính đã được thử.
- [ ] Alertmanager nhận, route và resolve được alert thử đúng cách.
- [ ] Nếu dùng Helm/Operator: chart, Operator, Kubernetes, CRDs và image thực được đối chiếu.
- [ ] Remote storage/remote write và các loại sample mới đã được kiểm tra end-to-end.
- [ ] Đã đọc migration notes giữa **phiên bản hiện tại và phiên bản đích**.
- [ ] Đã kiểm tra backup/snapshot, đường rollback và tính tương thích TSDB.
- [ ] Có kết quả staging/canary, baseline và bằng chứng nghiệm thu từ môi trường thực.
- [ ] Các version và digest đã được ghi vào inventory để có thể tái dựng.

**Nguyên tắc vận hành:** Chọn phiên bản Prometheus theo **hỗ trợ, tính năng và bằng chứng tương thích của toàn stack**. Dù là stable hay LTS, một phiên bản chỉ sẵn sàng triển khai khi các đường đi **scrape → TSDB → PromQL/rules → Alertmanager/Grafana/remote storage** đã được kiểm tra và có phương án khôi phục.

## Tài liệu tham khảo

1. [Prometheus — Download và release artifacts](https://prometheus.io/download/)
2. [Prometheus — Release cycle và chính sách LTS](https://prometheus.io/docs/introduction/release-cycle/)
3. [Prometheus — Release notes](https://github.com/prometheus/prometheus/releases)
4. [Prometheus — Migration guide 2.x → 3.x](https://prometheus.io/docs/prometheus/latest/migration/)
5. [Prometheus — Configuration reference](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
6. [Prometheus — promtool reference](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
7. [Prometheus — Management API: health và readiness](https://prometheus.io/docs/prometheus/latest/management_api/)
8. [Prometheus Operator — Compatibility matrix](https://prometheus-operator.dev/docs/getting-started/compatibility/)
9. [Grafana — Configure the Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/)
10. [Prometheus — Native histograms specification](https://prometheus.io/docs/specs/native_histograms/)
