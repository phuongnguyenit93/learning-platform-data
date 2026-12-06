# Kiểm soát quyền thay đổi cấu hình, API quản trị và API vòng đời

## Mục tiêu học tập và nguyên tắc an toàn

Trong Prometheus, một thay đổi nhỏ ở `scrape_configs`, `relabel_configs`, `rule_files` hoặc URL remote write có thể khiến hệ thống mất giám sát, sai cảnh báo, lộ dữ liệu hoặc tăng chi phí TSDB hàng loạt. Ngoài cách sửa file, Prometheus còn cung cấp HTTP endpoints cho truy vấn, quan sát trạng thái, **reload/shutdown** và — khi được cho phép rõ ràng — **quản trị TSDB**. Những nhóm quyền này không nên được giao chung cho mọi người chỉ vì họ cần xem Grafana.

Bài thuộc chương **Bảo mật** của mô-đun `OBSERVABILITY_METRICS_PROMETHEUS`, nơi người học đang vận hành Prometheus từ scrape/discovery, relabeling, PromQL, recording/alerting rules đến TSDB, Grafana, hiệu năng và cardinality. Trọng tâm là bảo vệ *control plane* của Prometheus, đồng thời duy trì một quy trình thay đổi cấu hình có thể kiểm toán và khôi phục.

Sau bài này, người học sẽ:

1. Phân biệt quyền **đọc metrics/PromQL**, quyền **sửa config/rules**, quyền **reload/quit**, quyền **snapshot/xóa series** và quyền **điều khiển Pod/volume**.
2. Mô tả mô hình tin cậy của Prometheus: người có quyền sửa cấu hình hoặc service discovery có thể ảnh hưởng mạnh đến dữ liệu và các kết nối mạng của scraper.
3. Đọc ý nghĩa của `--web.enable-lifecycle`, `--web.enable-admin-api` và vì sao cả hai mặc định tắt.
4. Liệt kê đúng HTTP endpoints và phương thức HTTP của **Management API** và **TSDB Admin APIs**, không nhầm với các endpoint status/query.
5. Hiểu rằng TLS/Basic Auth ở Prometheus không thay thế **phân quyền theo vai trò và theo đường dẫn**; phân quyền chi tiết thường cần proxy/gateway hoặc hạ tầng bảo vệ tương đương.
6. Thiết kế GitOps/review/CI, quyền ghi files, quyền thay đổi flags/Deployment/Helm và nguyên tắc least privilege.
7. Thực hiện quy trình **validate → approve → deploy → reload → verify → rollback** với bằng chứng và bảo toàn khả năng cảnh báo.
8. Kiểm soát quyền trong Kubernetes bằng RBAC, ServiceAccount, NetworkPolicy, Operator CR selectors và admission policy.
9. Nhận diện nguy cơ từ `bearerTokenFile`, `honor_labels`, relabeling, service discovery và remote endpoints có thể dẫn đến lộ secret hoặc giả mạo metric identity.
10. Phân biệt bảo vệ endpoint truy vấn khỏi tải quá mức với bảo vệ endpoint thay đổi dữ liệu.
11. Đo tín hiệu về reload thất bại, config drift, TSDB admin exposure, lỗi scrape/rules sau thay đổi.
12. Áp dụng runbook, kiểm tra read-only, lab an toàn, bài tập có đáp án và checklist production.

**Giới hạn an toàn:** Các lệnh kiểm tra bên dưới mặc định là **read-only**. Bài mô tả ý nghĩa của các endpoint có thể xóa dữ liệu/dừng process nhưng **không hướng dẫn gửi yêu cầu phá hủy tới Prometheus thật**. Chỉ kích hoạt tính năng ghi khi có phê duyệt, xác thực/phân quyền và kế hoạch khôi phục phù hợp.

## 1. Bề mặt tấn công của một Prometheus Server

### 1.1. Không chỉ port 9090 mới quan trọng

Một instance Prometheus thường tương tác với:

- **File cấu hình chính:** `--config.file` chứa `scrape_configs`, `rule_files`, `alerting`, `remote_write`, `remote_read` và nhiều tùy chọn runtime.
- **Rule files:** recording/alerting rules có thể thay đổi dashboards, SLIs, thông báo và CPU query.
- **Command-line flags:** chế độ Server/Agent, storage path, enable lifecycle/admin/receivers, query limits.
- **Service discovery:** Kubernetes API, file SD, Consul/EC2/EC2-equivalent cloud discovery... cung cấp danh sách targets và metadata labels.
- **Targets/exporters:** endpoint HTTP(S) Prometheus chủ động kết nối tới, đôi khi kèm credentials.
- **HTTP listener:** UI, PromQL/status APIs, management và có thể là admin/ingest APIs.
- **TSDB filesystem:** dữ liệu time series, WAL, snapshots, rule outputs, volume permissions.
- **Remote systems:** Alertmanager, remote-write storage, remote-read endpoints, Grafana.
- **Deployment controller:** systemd, container runtime, Helm/GitOps, Kubernetes Operator và các ServiceAccounts.

Bảo vệ mỗi mắt xích riêng vì một thay đổi được phép ở **file SD** hoặc một **ServiceMonitor** vẫn có thể thay đổi targets thực tế, dù người thay đổi không được sửa `prometheus.yml` trực tiếp.

### 1.2. Sơ đồ ranh giới tin cậy

~~~mermaid
flowchart LR
  U["Viewer / Grafana"] --> Q["Query gateway<br/>AuthN + AuthZ + limits"]
  Q --> P["Prometheus HTTP listener<br/>query / status"]
  PR["Approved config pipeline<br/>review + CI + GitOps"] --> F["Config, Rules, Flags"]
  F --> P
  I["Ops controller / reloader<br/>private access"] --> M["Lifecycle reload<br/>if explicitly enabled"]
  M --> P
  A["Restricted DB operator<br/>break-glass + approval"] --> D["TSDB Admin API<br/>normally OFF"]
  D --> P
  P --> E["Exporters / Discovery"]
  P --> T[("TSDB / WAL")]
  P --> R["Alertmanager / remote storage"]
~~~

Một user được phép **truy vấn** không có lý do mặc định để **reload**, **quit** hoặc **xóa series**. Một service cần scrape `/metrics` không có lý do mặc định để gọi toàn bộ `/api/v1/query_range`. Và một GitOps bot cần update config không nhất thiết được đọc mọi secret và xóa PV.

### 1.3. Security Model của Prometheus

Tài liệu chính thức mô tả giả định đáng chú ý: người không đáng tin cậy có thể thấy HTTP endpoint, logs và thông tin timeseries; còn người sửa command line/config/rules/runtime được coi là **đáng tin cậy**. Vì thế Prometheus **không cung cấp một hệ RBAC đầy đủ tích hợp sẵn** kiểu “viewer A chỉ đọc job X, operator B chỉ gọi reload”.

Trong môi trường multi-tenant hoặc yêu cầu bảo mật cao, cần **đặt xác thực, phân quyền, giới hạn mạng, giới hạn truy vấn và data isolation ở trước Prometheus**, hoặc dùng backend hỗ trợ tenancy rõ ràng. Không xem HTTP 200 của endpoint là phép thử quyền hợp lệ.

### 1.4. Ma trận quyền tối thiểu

| Vai trò | Nhu cầu điển hình | Không nên được tự động cấp |
|---|---|---|
| Dashboard viewer | PromQL đọc dữ liệu cần thiết qua Grafana/gateway | Config write, reload, admin delete, đọc secret |
| SRE analyst | Xem status/targets/rules và troubleshoot | TSDB deletion, SSH/root, sửa flags ngoài review |
| Observability developer | Đề xuất thay đổi scrape/rules bằng PR | Push thẳng production, ghi mounted config |
| GitOps/controller identity | Áp manifest cấu hình đã phê duyệt | Xóa PVC, đọc secrets không liên quan, mở API công khai |
| Reload automation | Trigger reload cho một instance theo policy | Gọi quit, delete_series hoặc bypass GitOps |
| Database maintainer | Snapshot/restore theo change ticket | Admin API thường trực cho toàn nhóm developers |
| Security/auditor | Đọc audit trail, review quyền và config diffs | Truy cập credential plaintext hoặc mutation |
| Break-glass operator | Quyền nâng cao có thời hạn, có log | Permanent unlogged admin access |

Các dòng là **mẫu phân tách trách nhiệm**, không phải các RBAC roles Prometheus có sẵn. Một reverse proxy và Kubernetes RBAC mới là nơi thực hiện hợp đồng quyền tùy hạ tầng.

## 2. Bản đồ HTTP endpoints và mức nguy hiểm

### 2.1. Chia nhóm theo hiệu ứng thật

| Nhóm | Endpoint điển hình | Phương thức | Đặc tính | Điều kiện |
|---|---|---|---|---|
| Health | `/-/healthy` | GET, HEAD | Chỉ health endpoint; không khẳng định scrape tốt | Thường sẵn có |
| Readiness | `/-/ready` | GET, HEAD | 200 khi sẵn sàng trả queries | Thường sẵn có |
| Truy vấn | `/api/v1/query`, `/api/v1/query_range` | GET/POST | Đọc timeseries; có rủi ro tải/lộ dữ liệu | Thường sẵn có |
| Discovery/status | `/api/v1/targets`, `/api/v1/status/config`, `/api/v1/status/flags` | GET | Đọc config/flags/targets; có metadata nhạy cảm | Thường sẵn có |
| Rules/alerts | `/api/v1/rules`, `/api/v1/alerts` | GET | Đọc rule/alert state, không sửa rule file | Thường sẵn có |
| Lifecycle | `/-/reload` | POST, PUT | Reload config và rule files | `--web.enable-lifecycle` |
| Lifecycle | `/-/quit` | POST, PUT | Graceful shutdown server | `--web.enable-lifecycle` |
| TSDB Admin | `/api/v1/admin/tsdb/snapshot` | POST, PUT | Tạo snapshot trên disk TSDB | `--web.enable-admin-api` |
| TSDB Admin | `/api/v1/admin/tsdb/delete_series` | POST, PUT | Đánh dấu xóa các samples được chọn | `--web.enable-admin-api` |
| TSDB Admin | `/api/v1/admin/tsdb/clean_tombstones` | POST, PUT | Dọn các tombstones/deleted data | `--web.enable-admin-api` |
| Ingestion | `/api/v1/write` | POST | Nhận Remote Write theo format riêng | `--web.enable-remote-write-receiver` |
| Ingestion | `/api/v1/otlp/v1/metrics` | POST | Nhận OTLP metrics | `--web.enable-otlp-receiver` |

**Đọc/truy vấn không đồng nghĩa vô hại:** user có quyền query rộng có thể xem labels chứa topology/tên khách hàng hoặc chạy PromQL tốn CPU/RAM. **Ingest không đồng nghĩa admin:** ingest APIs nhận samples, có quyền **ghi dữ liệu** và cần chính sách mạng/tenant/throughput riêng.

### 2.2. Health và readiness không dùng làm “đã được phân quyền”

`GET /-/healthy` luôn báo 200 theo contract Management API; điều này **không chứng minh** Prometheus đã nhận rules mới, các targets UP hay Grafana có dữ liệu đúng.

`GET /-/ready` báo 200 khi Prometheus sẵn sàng trả queries, nhưng cũng **không chứng minh** remote write đang gửi được hoặc rule evaluation thành công. Cả hai endpoints thường cần health probes từ hạ tầng; tránh mở toàn bộ API cho Internet chỉ để load balancer kiểm tra readiness.

### 2.3. GET query có thể được gửi bằng POST mà vẫn là read

`/api/v1/query` và `query_range` có thể dùng HTTP POST để tránh URL dài, nhưng đó vẫn là **truy vấn**, không phải action sửa dữ liệu. Đừng viết rule WAF kiểu “chặn mọi POST” rồi tưởng đã bảo vệ admin đầy đủ; cần **route allowlist và HTTP method chính xác** cùng phân quyền người gọi.

### 2.4. Phân biệt các flags độc lập

~~~text
--web.enable-lifecycle
  Cho phép HTTP reload và HTTP quit.

--web.enable-admin-api
  Cho phép TSDB administrative APIs.

--web.enable-remote-write-receiver
  Nhận Prometheus Remote Write samples.

--web.enable-otlp-receiver
  Nhận OTLP metrics.

--web.config.file=web.yml
  Nạp web server TLS/auth config.
~~~

Bật một trong các flags **không tự bật** các flags còn lại. Các loại receiver mở thêm bề mặt gửi dữ liệu, không phải cơ chế phân quyền.

Theo tài liệu command-line hiện hành, lifecycle/admin/remote-write-receiver/OTLP-receiver đều có **mặc định false**. Đối chiếu flags/version đang chạy bằng `prometheus --version` và `/api/v1/status/flags`, vì chart/Operator có thể sinh command line khác file người quản trị tưởng đã cấu hình.

## 3. API vòng đời: `reload` và `quit`

### 3.1. Reload hoạt động thế nào?

Prometheus Server hỗ trợ:

~~~text
POST /-/reload
PUT  /-/reload
~~~

khi khởi động với `--web.enable-lifecycle`. Reload làm Prometheus đọc lại **file cấu hình chính và rule files**, kiểm tra chúng, rồi áp các thay đổi hợp lệ mà không cần khởi động lại process.

Một cách khác trên hệ điều hành hỗ trợ tín hiệu Unix là gửi **`SIGHUP`** đến process. Cách này không cần mở HTTP lifecycle endpoint, nhưng người gửi tín hiệu phải có quyền điều khiển process/container tương ứng.

Nếu file cấu hình không hợp lệ, Prometheus **không áp** cấu hình hỏng; tuy vậy điều này **không có nghĩa một thay đổi hợp cú pháp nhưng sai nghiệp vụ sẽ bị chặn**. Ví dụ một `relabel_configs` đúng YAML nhưng drop tất cả targets vẫn có thể được áp dụng.

### 3.2. Quit có tác dụng lớn hơn restart tiện lợi

~~~text
POST /-/quit
PUT  /-/quit
~~~

khi lifecycle được bật làm Prometheus **gracefully shutdown**. Đây không phải nút “pause query” và không nên truy cập bởi dashboard viewer hoặc một endpoint public. Nếu orchestration có restart policy, process có thể được khởi động lại, nhưng có thể gây gián đoạn query, WAL recovery/replay và alerts.

**Không kiểm thử `/-/quit` trên production chỉ để xem endpoint có mở không.** Kiểm tra flag/route policy/authorization bằng phương pháp không gây thay đổi trạng thái.

### 3.3. Reload và restart không tương đương

| Loại thay đổi | Reload thường đủ? | Ghi chú |
|---|---|---|
| Thêm/sửa `scrape_configs` | Có | Kiểm tra targets và samples sau đó |
| Thêm/sửa `rule_files` hoặc nội dung rule | Có | Verify rules/evaluations/alerts |
| Sửa `remote_write`, `alerting` trong main config | Thường có | Verify queues/connections/label changes |
| Đổi command-line flag `--web.enable-admin-api` | Không | Cần thay process args/deploy và restart theo controller |
| Đổi `--web.listen-address` | Không | Cần thay listener/startup flags |
| Đổi storage path, server/agent mode | Không | Cần restart và migration plan riêng |
| Sửa `web.yml` trong `--web.config.file` | Server web config được đọc mỗi HTTP request theo docs | TLS/Basic Auth changes không tương đương main config reload |
| Thay Secret/ConfigMap chứa file qua Kubernetes | Tùy volume/update/reloader | File được cập nhật không có nghĩa Prometheus đã reload |

Đặc biệt, **file web TLS/Basic Auth và file main Prometheus config có vòng đời reload khác nhau**. Không dùng một loại event báo “đã reload” để suy mọi nguồn cấu hình đã đổi đúng.

### 3.4. Vì sao không mở HTTP lifecycle ra Ingress public?

Nếu route có thể bị gọi trái phép, một request `/-/quit` đủ làm process shutdown và có thể gây outage. `/-/reload` cũng rủi ro: attacker không cần tự sửa file để kích hoạt một thay đổi cấu hình đang chờ hoặc gây reload liên tục làm rối automation.

Một thiết kế an toàn hơn:

- Giữ listener chỉ trên loopback/nội mạng khi phù hợp, hoặc route qua proxy có xác thực và kiểm soát quyền theo path.
- **Không publish** `/-/reload` và `/-/quit` qua Ingress của Grafana/viewer.
- Dùng process signal/reloader nội bộ có quyền hẹp, hoặc một private admin gateway chuyên biệt.
- Ghi nhận ai yêu cầu reload, commit/hash config đã apply, request/response và kết quả reload.
- Bảo vệ cả **đường truy cập trực tiếp tới Pod:9090** để không bypass proxy.

### 3.5. Không có bảo đảm HTTP 2xx là SLI đạt

Một reload trả thành công không xác minh target list, PromQL queries hoặc alerts đúng. Sau reload phải kiểm tra **loaded config**, reload success metrics, target health và rule evaluations. Một config thay đổi đúng cú pháp nhưng mất một `job` quan trọng là lỗi vận hành thật dù HTTP request thành công.

## 4. TSDB Admin API: nguy cơ dữ liệu và tải lưu trữ

### 4.1. Admin API tắt mặc định

`--web.enable-admin-api` mở một số endpoint quản trị TSDB. Theo tài liệu Prometheus, mặc định **disabled**. Đặc tính của chúng **không giống** query/status APIs: có thể tạo file lớn hoặc xóa dữ liệu đã ingest.

Không bật admin chỉ để truy vấn metric name, xem `/api/v1/status/tsdb` hoặc đọc rules — các tác vụ quan sát này không đòi `--web.enable-admin-api`.

### 4.2. Snapshot

~~~text
POST /api/v1/admin/tsdb/snapshot
PUT  /api/v1/admin/tsdb/snapshot

Optional: skip_head=<true|false>
~~~

Snapshot tạo thư mục dưới `<data-dir>/snapshots/…`. Nếu `skip_head` được bật, phần dữ liệu đang ở head chưa compact có thể **không nằm trong snapshot**. Snapshot là một bước tạo bản chụp tại chỗ, **không tự đưa dữ liệu sang nơi backup độc lập**, và bản snapshot có thể chứa timeseries/labels nhạy cảm.

Rủi ro nếu ai cũng được gọi:

- Phình dung lượng disk và gây áp lực IO.
- Tạo nhiều bản snapshot khi không có retention/cleanup.
- Lưu lại data nhạy cảm trong directory có quyền file sai.
- Nhầm “snapshot API thành công” với “backup có thể restore ở failure domain khác”.

Quy trình đúng: có ticket, ước tính dung lượng, quota/disk headroom, quản trị nơi sao lưu, quyền truy cập, lifecycle và thử restore, thay vì coi snapshot là endpoint vô hại.

### 4.3. Delete series

~~~text
POST /api/v1/admin/tsdb/delete_series
PUT  /api/v1/admin/tsdb/delete_series

Required: match[]=<series_selector>
Optional: start=<timestamp>, end=<timestamp>
~~~

Endpoint đánh dấu xóa samples được chọn trên một khoảng thời gian; thao tác có thể gây **mất dữ liệu lịch sử phục vụ điều tra/SLO/billing**, không chỉ “dọn cache”.

Tài liệu API nêu nếu không cung cấp `start/end` thì phạm vi có thể là **toàn thời gian** cho các series match. Đây là lý do phải có **quyền phê duyệt bổ sung, chọn phạm vi cụ thể, kiểm tra số series và backup**, không cung cấp một nút xóa tự do cho mọi người dùng.

**Bài này không cung cấp lệnh curl thực thi delete_series.** Chỉ vận hành bởi người sở hữu TSDB theo runbook phá hủy đã được phê duyệt, với xác minh selectors/range trong môi trường kiểm thử.

### 4.4. Clean tombstones

~~~text
POST /api/v1/admin/tsdb/clean_tombstones
PUT  /api/v1/admin/tsdb/clean_tombstones
~~~

Sau khi delete series, Prometheus có thể giữ dữ liệu trên disk và tombstones cho tới compaction. Clean tombstones yêu cầu xóa các data đã được đánh dấu và dọn tombstones, có thể tiêu thụ IO và ảnh hưởng khả năng xử lý/retention.

Không chạy nó chỉ vì disk usage tăng mà chưa hiểu tombstones và compaction; quá trình này **không thay backup/restore** và không cứu dữ liệu đã bị delete nhầm.

### 4.5. Admin API không phải API quản trị người dùng

Prometheus TSDB Admin API **không chứa** chức năng “thêm viewer”, “gán role chỉ đọc”, “sửa scrape job” hay “đổi Grafana permission”. Nó là API thao tác **database**, khác với Kubernetes RBAC, GitOps hoặc phân quyền gateway.

### 4.6. Ma trận blast radius

| Action | Phạm vi thay đổi | Nguy cơ chính |
|---|---|---|
| Query/status | Không ghi TSDB trực tiếp | Lộ dữ liệu, query CPU/RAM DoS |
| Reload | Đổi scrape/rules/runtime config reloadable | Mất targets, rules, remote pipeline |
| Quit | Dừng process | Availability/alerts gap |
| Snapshot | Tạo bản sao dữ liệu local | Disk exhaustion, data exposure |
| Delete series | Đánh dấu xóa samples theo selector/time | Mất data/SLI/audit trail |
| Clean tombstones | Dọn dữ liệu đã delete | IO, giảm khả năng rollback dữ liệu |
| Modify main config file | Thay behavior sau reload/restart | Toàn bộ scrape/network/credentials |
| Modify startup flags/Pod spec | Thay API exposure/mode/storage | Có thể mở admin/lifecycle/receivers ngoài ý muốn |
| Modify TSDB/PVC files | Dữ liệu local trực tiếp | Corruption, data loss, phục hồi khó |

**Kết luận:** Quyền sửa flags, quyền gọi admin HTTP và quyền trực tiếp ghi PV **đều là quyền cao**, cần tách khỏi quyền truy vấn thông thường.


## 5. Quyền sửa cấu hình là quyền thay đổi hệ thống giám sát

### 5.1. Quyền ghi file khác quyền gọi reload

Một người chỉ được phép gọi `/-/reload` nhưng không có quyền sửa file không đương nhiên kiểm soát nội dung config. Tuy nhiên, nếu một người khác có quyền ghi `prometheus.yml`/`rule_files` ngoài GitOps, lần reload hoặc restart kế tiếp có thể áp cấu hình chưa được review.

Tương tự, quyền sửa `--web.enable-admin-api` trong startup args/systemd unit/Helm values có thể **mở** những API có khả năng xóa dữ liệu, dù hôm nay admin API vẫn đang tắt.

Cần bảo vệ các nơi có thể thay đổi:

1. Repository cấu hình, rules, Docker image, Helm values/Operator CR.
2. Pipeline CI/CD/GitOps và quyền phê duyệt.
3. File chính `--config.file`, rule files, web config, secret files.
4. File SD, cloud tags hoặc Kubernetes labels/ServiceMonitor làm nguồn discovery.
5. Command-line flags, process service/unit và container/pod arguments.
6. TSDB/WAL volume, snapshots, secret mounts và backup destination.
7. Routes/policy của proxy, Ingress, Service, NetworkPolicy.
8. Receiver/remote-storage/Alertmanager endpoints và credentials.

### 5.2. Scrape config có thể làm thay đổi phạm vi mạng và dữ liệu

Một `scrape_config` có thể khiến Prometheus thực hiện HTTP(S) GET tới targets mới. Nếu có auth/proxy credentials không đúng phạm vi, hoặc writer có thể chọn target tùy ý, nguy cơ gửi token/credential tới endpoint không tin cậy xuất hiện. `remote_write` trỏ sai nơi có thể chuyển dữ liệu metrics ra ngoài vùng được phép.

Một `relabel_configs` đúng YAML có thể xóa nhãn phân biệt series; một `rule_files` hợp lệ có thể vô hiệu hóa alert bằng selector sai hoặc gây query nặng. Vì vậy **promtool syntax PASS không đồng nghĩa security policy PASS**.

### 5.3. Quyền file trên host và container

Một bố trí tham khảo:

~~~text
/etc/prometheus/prometheus.yml     đọc bởi Prometheus, chỉ config deployer được ghi
/etc/prometheus/rules/             đọc bởi Prometheus, CI/CD quản lý nội dung
/etc/prometheus/web.yml            chỉ process và người quản trị auth được đọc
/etc/prometheus/credentials/        secrets theo nhu cầu tối thiểu
/var/lib/prometheus/               TSDB writable bởi Prometheus, riêng với config
~~~

Khi có thể, mount config/rules **read-only** vào container; TSDB PVC có quyền write riêng. Không mount host filesystem hoặc root secrets toàn cluster vào Prometheus chỉ để hỗ trợ một target scrape. Trên Kubernetes, các quyền ghi còn phụ thuộc controller/PVC/Secret update; chmod trong container không tự ngăn một người có quyền sửa Pod spec hoặc mount hostPath khác.

### 5.4. File SD và Kubernetes label writer cũng có quyền ảnh hưởng targets

Ví dụ:

~~~yaml
scrape_configs:
  - job_name: edge-nodes
    file_sd_configs:
      - files:
          - /etc/prometheus/discovery/edge-nodes.json
~~~

Người chỉnh `edge-nodes.json` có thể thêm/bớt targets mà không chạm `prometheus.yml`. Tương tự, Service Discovery từ Kubernetes/cloud có thể dùng labels/tags do một team khác quản lý. Các relabel rules chuyển metadata thành target labels phải được coi là **một phần security boundary**.

Không trao quyền sửa file SD hoặc resource selectors rộng cho đối tượng chưa được tin cậy nếu Prometheus có thể mang credentials khi scrape hoặc export data.

### 5.5. Rule files cần review về đúng ngữ nghĩa

Ví dụ:

~~~yaml
groups:
  - name: checkout
    rules:
      - alert: CheckoutUnavailable
        expr: up{job="checkout-api"} == 0
        for: 2m
~~~

Đổi selector `job` thành tên không tồn tại vẫn có thể đúng cú pháp nhưng khiến alert không fire. Đổi `for` hoặc recording rule expression có thể gây false positive/false negative và thay đổi SLIs.

Người được sửa `rule_files` cần owner của alert/SLO phê duyệt, không chỉ người có quyền sửa file.

## 6. GitOps/CI và kiểm soát phê duyệt thay đổi

### 6.1. Luồng đề xuất

~~~mermaid
flowchart LR
  D["PR + change ticket"] --> V["Validate syntax + rule tests"]
  V --> S["Review semantics + security"]
  S --> T["Staging/canary"]
  T --> A["Approved merge"]
  A --> C["CD/GitOps deploy"]
  C --> R["Controlled reload/rollout"]
  R --> O["Runtime checks + audit"]
~~~

Các cổng review gồm:

- Jobs/targets/namespaces mới có thuộc allowlist không?
- `scrape_interval`, `sample_limit`, `target_limit`, `label_limit` có hợp lý?
- Có xóa `cluster`/`instance`/tenant labels hoặc bật `honor_labels` ngoài chính sách?
- Có thay đổi credentials, TLS verification, proxy URL, remote write/read destinations?
- `rule_files` có tác động đến alerts, SLIs hoặc query cardinality?
- Có bật `--web.enable-admin-api`/`--web.enable-lifecycle`/ingest receivers ngoài quyết định được duyệt?
- Config/rule reviewer có độc lập với người đề xuất trong môi trường rủi ro cao?

### 6.2. Validation chính thức

~~~bash
promtool check config prometheus.yml
promtool check rules /etc/prometheus/rules/availability.yml
~~~

`promtool check config` kiểm tra YAML và một số file tham chiếu tùy chế độ; `promtool check rules` kiểm tra rule syntax. `promtool test rules` có thể kiểm thử output của expressions theo samples giả định. Sử dụng phiên bản promtool tương thích Server triển khai.

CI host có thể không mount cùng đường dẫn secrets/rules như runtime; phải tạo môi trường kiểm chứng phù hợp, không lặng lẽ bỏ qua tất cả file references để “PASS”.

### 6.3. Review có thể kiểm toán

Một PR/changeticket nên ghi:

| Hạng mục | Bằng chứng cần giữ |
|---|---|
| Người sở hữu | Người đề xuất, reviewer, approver |
| Mục tiêu | SLO/incident/target/rule cụ thể |
| Diff | Config/rule/flag/image/version và labels |
| Blast radius | Jobs, namespaces, tenant, remote endpoints |
| Capacity | Dự báo samples/s, series churn, query cost |
| Secret impact | New Secret refs, quyền đọc/ghi, TLS |
| Validation | promtool, rule tests, staging canary |
| Rollback | Last-known-good artifact và cách reload lại |
| Runtime | Commit ID, loaded config, reload status, UTC time |

CI identity chỉ cần đọc repo và test, không cần `cluster-admin`. CD/GitOps identity nên có quyền hẹp trên namespace/resource types cần sửa; không dùng human root token cố định. Branch protection/CODEOWNERS và hạn chế bypass giúp tránh sửa policy bằng chính quyền của người muốn bỏ qua review.

### 6.4. Không sửa trực tiếp trên Pod rồi gọi reload

Một thay đổi chạy bằng `kubectl exec` rồi sửa file container thường:

- Không vào Git/audit trail.
- Có thể bị ghi đè khi Pod restart/GitOps reconcile.
- Chỉ áp một replica, gây config drift giữa cặp HA.
- Bỏ qua CI/rule tests và secret scanning.

Nếu cần break-glass, phải có approval/log, phạm vi và thời hạn; sau sự cố, đưa bản thay đổi đã kiểm chứng về source-of-truth và tái đồng bộ các replicas.

### 6.5. HA rollout tránh gián đoạn đồng thời

Một cập nhật flags hoặc storage path thường cần restart, không chỉ reload. Với hai Prometheus replicas, dùng rollout strategy và N-1 capacity phù hợp; không để cả hai cùng reload file hỏng hoặc restart đồng thời trong sự cố.

Một cấu hình reload đúng cú pháp nhưng drop hàng loạt targets có thể ảnh hưởng cả hai replicas nếu pipeline áp cùng lúc. Canary và baseline raw metrics/rules làm giảm correlated failure.


## 7. Quy trình reload/rollout an toàn và rollback

### 7.1. Năm trạng thái phải phân biệt

~~~text
A. Commit/PR đã được duyệt
B. Artifact đã render + Secret references hợp lệ
C. File thực đã có trên Pod/VM
D. Prometheus đã nạp file mới sau reload/restart
E. Targets/rules/query/remote pipelines đạt điều kiện chấp nhận
~~~

A không suy ra C; C không suy ra D; D không suy ra E. Một chart đang hiển thị dữ liệu quá khứ không chứng minh file mới tạo ra metric mới đúng.

### 7.2. Chuỗi thao tác chuẩn

1. **Lưu baseline**: jobs/target counts, alert status, remote-write queue, PromQL canaries, `prometheus_config_last_reload_successful`.
2. **Review diff**: jobs, labels, intervals, relabeling, rule expressions, credentials, URLs, flags.
3. **Validate**: `promtool check config`, `promtool check rules`, rule unit tests.
4. **Canary/staging**: thử trên một replica hoặc vùng metrics có blast radius nhỏ, có phân quyền phù hợp.
5. **Đưa file vào runtime**: dùng ConfigMap/Secret revision hoặc cơ chế atomic write/rename, tránh đọc file đang ghi dở.
6. **Reload qua kênh được phê duyệt**: SIGHUP từ controller nội bộ hoặc private HTTP reloader khi lifecycle được bật và route được bảo vệ.
7. **Readback**: đối chiếu `/api/v1/status/config` với desired config và `/status/flags` với command-line flags.
8. **Behavior checks**: `/targets`, raw `up`, business metrics, rule groups, alerts, remote write health.
9. **Rollback**: nếu fail, quay về last-known-good artifact, reload/rollout theo đúng kênh và xác minh lại.
10. **Audit**: ghi commit hash, người phê duyệt, UTC timestamp, instance IDs, kết quả và follow-up.

### 7.3. Reload fail không đồng nghĩa config sai đã bị xóa

Prometheus docs xác nhận config mới **không được apply nếu malformed**. Tuy nhiên file hỏng vẫn có thể đang nằm trên filesystem và **lần restart kế tiếp có thể không khởi động được**. Đừng dựa vào việc instance hiện tại vẫn trả query để kết luận pipeline an toàn.

Khi reload thất bại:

- Không kill instance đang còn query/scrape tốt nếu chưa có kế hoạch.
- Xem logs/reload metrics và quyền đọc file/Secret/rule references.
- So file trên disk với `/api/v1/status/config` của instance đang chạy.
- Khôi phục bản đã được review rồi validate/reload lại.
- Xác minh active targets/rules không bị drift.
- Nếu một trong hai HA replicas đã nạp config khác, lập kế hoạch đưa chúng về cùng version.

### 7.4. Config hợp cú pháp nhưng vẫn mất metric

Một `metric_relabel_configs` như sau là **ví dụ không được áp dụng**:

~~~yaml
metric_relabel_configs:
  - source_labels: [__name__]
    regex: '.*'
    action: drop
~~~

Nó có thể drop toàn bộ scraped application metrics, trong khi `up` — self-metric do Prometheus tạo — vẫn tồn tại. Vì vậy sau reload không chỉ xem `up==1`, còn phải query **metrics nghiệp vụ mong đợi** và số mẫu sau metric relabeling.

### 7.5. Các self-metrics reload

~~~promql
prometheus_config_last_reload_successful
~~~

~~~promql
prometheus_config_last_reload_success_timestamp_seconds
~~~

Giá trị successful bằng 1 chỉ phản ánh reload config đã thành công về mặt kỹ thuật, **không chứng minh commit cần deploy đã được nạp** hoặc rules đúng nghĩa. Timestamp so với deploy window; nếu timestamp cũ nhưng successful=1, có thể instance chưa reload như kế hoạch.

Trên Prometheus version có metric names khác hoặc label additions, xác minh thực qua `/metrics`, không tự coi ví dụ là số liệu production đã được đo.

### 7.6. Rollback không tự backfill dữ liệu thiếu

Nếu job bị drop 10 phút rồi rollback, Prometheus không tự tạo lại samples đã không scrape. Nếu alerting rule bị sửa sai rồi quay lại, notification đã bỏ lỡ cũng không tự được gửi lại theo timeline cũ. Điều này phải nằm trong post-change review và RPO/RTO, không chỉ kiểm tra trạng thái đang UP.

## 8. TLS và Basic Auth: cấu hình bảo vệ HTTP của Prometheus

### 8.1. Một lớp bảo vệ native nhưng không phải RBAC chi tiết

Prometheus hỗ trợ TLS và HTTP Basic Authentication thông qua `--web.config.file`. Theo tài liệu HTTPS/Authentication, web config được đọc cho **mỗi HTTP request** để nhận thay đổi file/certificates mà không cần reload main Prometheus config.

Mẫu `web.yml`:

~~~yaml
tls_server_config:
  cert_file: /etc/prometheus/tls/server.crt
  key_file: /etc/prometheus/tls/server.key

basic_auth_users:
  ops: "<bcrypt_hash_from_secret_manager>"
~~~

`<bcrypt_hash_from_secret_manager>` là placeholder **không phải bcrypt hash hợp lệ** và file trên chưa thể chạy cho đến khi cấp certificate/key/hash thật trong lab. Không commit plaintext password. Chỉ process và controller cần thiết có quyền đọc private key và auth hashes.

Tham số khởi động:

~~~bash
./prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --web.config.file=/etc/prometheus/web.yml \
  --web.listen-address=127.0.0.1:9090
~~~

Với `web.yml` TLS như trên, client phải dùng `https://127.0.0.1:9090` và chứng thư phù hợp hostname/certificate trust. `127.0.0.1` làm listener chỉ truy cập được từ cùng network namespace; trong Kubernetes, Pod khác không thể tự tới loopback đó. Dùng topology/proxy phù hợp và **không đặt insecureSkipVerify** chỉ để kiểm thử production.

### 8.2. Basic Auth của Prometheus không tự chia role theo endpoint

Theo schema chính thức, users trong `basic_auth_users` được cấp quyền sử dụng **web server**. Nó không phân biệt `viewer` chỉ có `/api/v1/query` hay `operator` được gọi `/-/quit`. Nếu bật lifecycle/admin và một người dùng có credentials toàn server, Basic Auth **không bảo đảm** tách quyền theo path.

Vì vậy:

- Dùng native TLS/Basic Auth làm lớp identity/network bảo vệ HTTP, không tuyên bố nó đủ RBAC cho mọi role.
- Nếu cần read-only vs lifecycle/admin roles, triển khai **gateway/proxy xác thực và phân quyền per-path/per-method** ở trước endpoint.
- Chặn truy cập trực tiếp tới Prometheus backend ngoài gateway, nếu không người dùng có thể bypass policy.
- Không dùng chung một mật khẩu Basic Auth cho Grafana datasource và emergency DB operator.

### 8.3. TLS chỉ có ý nghĩa nếu xác minh server

Basic Auth qua HTTP plaintext để lộ credentials khi đi qua mạng không tin cậy. TLS cần certificate hợp lệ, hostname đúng, CA được tin cậy và private key được bảo vệ.

Một số mục cần review:

- TLS termination ở gateway và khả năng mã hóa **gateway → backend** nếu đi qua mạng không tin cậy.
- Certificate rotation/expiry monitoring.
- Client credentials và machine-to-machine identity.
- Redirect HTTP→HTTPS, HSTS theo policy domain; không tự bật HSTS cho toàn subdomain nếu chưa review.
- NetworkPolicy/firewall và listener bind address.
- Không đưa password vào CLI arguments, shell history, dashboards, URLs hoặc logs.

Nếu dùng mTLS/SSO/OIDC để phân quyền, thường cần **reverse proxy/identity provider** phù hợp; đừng mặc định mọi version Prometheus hỗ trợ OIDC role mapping native.

### 8.4. Kiểm tra xác thực an toàn

Có thể dùng `HEAD` hoặc `GET` trên **đường chỉ đọc** ở môi trường lab:

~~~bash
# Kỳ vọng 401/403 nếu thiếu identity mà gateway/native auth yêu cầu
curl -I 'https://prometheus.example.invalid/-/ready'

# Chỉ khi có quyền và host/cert hợp lệ; nhập mật khẩu tương tác
curl -u readonly 'https://prometheus.example.invalid/api/v1/status/buildinfo'
~~~

`prometheus.example.invalid` là tên giả định, không phải endpoint thật. Không đưa mật khẩu vào `curl -u user:password` trên shared host để tránh lộ qua history/process list. HTTP 401 cho request chưa xác thực là một tín hiệu, nhưng cần test policy **theo từng role** và kiểm tra đường bypass.

### 8.5. Đừng nhầm CORS, TLS và authentication

`--web.cors.origin` là chính sách CORS cho một số browser interactions, không phải ACL mạng, token authentication hay RBAC. Chặn origin không ngăn curl từ host khác hoặc một backend service gửi request trực tiếp.

TLS xác thực/encrypt kênh tùy cấu hình nhưng không tự hạn chế người đã được xác thực gọi `/-/quit`. **Authorization theo action** vẫn cần chính sách riêng.

## 9. Gateway/proxy: phân quyền theo route và phương thức

### 9.1. Ba mặt phẳng nên tách rõ

~~~mermaid
flowchart TB
  V["Grafana / viewer"] --> Q["Read-only Query Gateway"]
  O["Controller / reloader"] --> L["Private Lifecycle Access"]
  A["Break-glass DBA"] --> D["Private TSDB Admin Access"]
  Q --> P["Prometheus Server"]
  L --> P
  D --> P
  P --> T[("TSDB")]
~~~

Một cấu hình tốt **không publish cùng một origin/backend path cho mọi role**. Gateway read-only chỉ cho những endpoints cần thiết; lifecycle ở private network; admin API thường OFF và chỉ có đường bảo vệ trong maintenance window có phê duyệt.

### 9.2. Ví dụ ma trận policy khái niệm

| Identity | Read Query API | Read status/targets | Reload | Quit | TSDB Admin |
|---|---|---|---|---|---|
| Grafana datasource | Cho phép theo tenant/data scope | Chỉ nếu cần | Từ chối | Từ chối | Từ chối |
| Viewer trực tiếp | Cho phép giới hạn | Giới hạn | Từ chối | Từ chối | Từ chối |
| SRE diagnostics | Có, có giới hạn | Có | Theo quy trình riêng | Từ chối | Từ chối |
| Reload automation | Không cần | Health check nếu cần | Cho phép có log | Từ chối | Từ chối |
| Break-glass DB operator | Có nếu cần | Có | Chỉ khi được ủy quyền | Theo thủ tục riêng | Maintenance-only có log |

Đây là **bảng thiết kế policy**, không phải cấu hình được Prometheus thực thi trực tiếp. Việc chặn theo path/method phải được implement/test bằng gateway phù hợp (Ingress/Envoy/NGINX/auth proxy/service mesh), không chỉ ghi tài liệu.

### 9.3. Allowlist tốt hơn blacklist đơn giản

Một reverse proxy chỉ blacklist `/api/v1/admin/tsdb/delete_series` có thể quên `/clean_tombstones`, `/snapshot`, `/-/quit` hoặc endpoints mới sau upgrade. Với viewer, nên **allowlist các đường cần dùng**, hạn chế methods, và từ chối mọi route khác theo default-deny.

Cẩn trọng:

- Normalization URL và encoded paths phải được proxy/backend diễn giải nhất quán.
- Nếu Prometheus được đặt sau `--web.external-url`/`--web.route-prefix`, kiểm tra đường dẫn thực; không suy path rewrite luôn giống.
- Không dựa vào WAF bắt từ khóa “admin” trong query string.
- Bảo vệ direct Pod IP/NodePort/port-forward/Service/Ingress cùng với đường proxy chính.
- Áp policy cho mọi HTTP methods/verbs hỗ trợ; lifecycle/admin hỗ trợ **POST và PUT** trong tài liệu hiện hành.
- Không publish `/debug/pprof` và các introspection routes rộng chỉ vì Grafana query hoạt động; kiểm tra các paths thực theo version.

### 9.4. Rate limits và query budgets

Một user chỉ có quyền query vẫn có thể chạy PromQL phạm vi dài/series rất nhiều làm quá tải CPU/RAM hoặc scan dữ liệu nhạy cảm. Cần:

- Per-identity query rate/concurrency/time-range limits tại gateway nếu hỗ trợ.
- Backend `--query.timeout`, `--query.max-concurrency`, `--query.max-samples` theo flags thực.
- Alerting/recording rules có evaluation budgets/limits và kiểm thử hiệu năng.
- Grafana datasource permissions và tenant data isolation.
- HTTP connection limits/request-body limits và logging metadata tối thiểu.
- Query canary và monitoring của HTTP 429/5xx/latency.
- Không đưa secrets/raw query results có PII vào request/response logs không kiểm soát.

**Query API không phải destructive TSDB Admin API**, nhưng quyền query quá rộng vẫn là vấn đề **bảo mật dữ liệu và tính sẵn sàng**.

### 9.5. Chống bypass quan trọng hơn ẩn endpoint

Nếu proxy từ chối `/-/quit` nhưng Pod/Service vẫn được truy cập trực tiếp từ namespace của người dùng, chính sách thực tế không có hiệu lực. Có thể dùng NetworkPolicy, firewall, private listener, service mesh authorization hoặc hạn chế `kubectl port-forward`/`pods/exec` theo RBAC để ngăn bypass.

Không coi một URL “không được ghi trong tài liệu” là biện pháp bảo mật. Có thể scan/đoán các routes hoặc lấy từ docs public, nên phải dựa vào identity + authorization + network isolation.


## 10. Kubernetes: RBAC và NetworkPolicy bảo vệ control plane

### 10.1. Kubernetes RBAC khác Prometheus HTTP authorization

**Kubernetes RBAC** kiểm soát ai được tạo/sửa `ConfigMap`, `Secret`, `Prometheus` CR, `ServiceMonitor`/`PodMonitor`, `PrometheusRule`, `StatefulSet` và `Ingress`. **Prometheus HTTP authorization** kiểm soát ai được truy vấn, reload, quit hoặc gọi Admin APIs khi server chạy.

Hai hệ thống không thay thế nhau:

- Không có quyền `patch ConfigMap` không chứng minh không thể gọi HTTP `/-/reload` nếu endpoint bị mở.
- Không có mật khẩu Basic Auth không có nghĩa không thể thay Pod args bằng quyền `patch` trên Kubernetes resource tương ứng.
- Quyền `pods/exec` và `pods/portforward` có thể cho phép tiếp cận process HTTP/files từ trong cluster, bypass Ingress policy nếu kiểm soát kém.
- Người sửa `ServiceMonitor` có thể thay đổi scrape targets mà không cần ghi `prometheus.yml`.

### 10.2. Ma trận các quyền nhạy cảm

| Kubernetes resource/action | Blast radius tiềm ẩn |
|---|---|
| `get/list` Prometheus CR/ConfigMaps | Đọc targets, flag, paths, topology |
| `patch/update` ConfigMaps/Secrets | Đổi config/rules/credentials được nạp |
| `patch/update` Prometheus CR/HelmRelease | Thay selectors, flags, volumes, web API exposure |
| `create/update` ServiceMonitor/PodMonitor | Thêm targets, outbound auth, relabelings |
| `create/update` PrometheusRule | Đổi alert/recording results |
| `patch/update` StatefulSet/Pod | Thay image, args, ServiceAccount hoặc mounts |
| `create` pods/exec/portforward | Có thể vượt một số network/gateway boundaries |
| `get/list` Secrets | Đọc credentials nếu được cấp quá rộng |
| `delete` PVC hoặc Pods | Data loss/availability |
| `patch` NetworkPolicies/Ingress/Services | Mở ports/bypass policy hoặc chặn scrape |

Khả năng thực phụ thuộc admission, PodSecurity, namespace scope, các controllers và network enforcement; bảng là tài liệu **đánh giá quyền**, không chứng minh một permission riêng lẻ luôn đủ khai thác.

### 10.3. Hỏi quyền an toàn với `kubectl auth can-i`

Với identity giả định:

~~~bash
kubectl auth can-i patch prometheuses.monitoring.coreos.com \
  -n monitoring \
  --as=system:serviceaccount:monitoring:prometheus-deployer

kubectl auth can-i update configmaps \
  -n monitoring \
  --as=system:serviceaccount:monitoring:prometheus-deployer

kubectl auth can-i create pods/exec \
  -n monitoring \
  --as=system:serviceaccount:monitoring:prometheus-deployer

kubectl auth can-i get secrets \
  -n monitoring \
  --as=system:serviceaccount:monitoring:prometheus-deployer
~~~

Đây là **câu hỏi read-only** gửi API authorization check. Người chạy cần quyền impersonate `--as`; nếu bị `Forbidden` vì không có quyền impersonate, không được suy quyền service account đích là deny. Thay ServiceAccount name theo môi trường thực.

### 10.4. ServiceAccount của Prometheus nên tối thiểu

Prometheus Server thường cần `get/list/watch` cho Kubernetes SD: Services, Pods, Endpoints/EndpointSlices, Namespaces, Nodes tùy jobs và scope. Nó không mặc định cần tạo ClusterRoleBindings, cập nhật Deployments hay đọc toàn bộ Secrets cluster.

Review `automountServiceAccountToken` và credential injection theo nhu cầu: tắt mount token trong khi Kubernetes SD còn phụ thuộc token có thể làm scrape không còn targets. Không áp một quy tắc cứng mà chưa kiểm tra identity mechanism.

### 10.5. Bảo vệ network paths và direct access

~~~mermaid
flowchart TB
  G["Grafana/viewer"] --> GW["AuthN+AuthZ Query Gateway"]
  GW --> S["Prometheus Service"]
  R["Private config reloader"] --> S
  S --> P["Prometheus Pod :9090"]
  P --> T["Approved exporters"]
  P --> A["Alertmanager/remote store"]
  X["Untrusted namespace"] -. "deny direct access" .-> P
~~~

Thiết kế nên:

- Không public một `:9090` NodePort/LoadBalancer trong môi trường nhạy cảm.
- Query gateway chỉ mở những paths/methods cần thiết.
- NetworkPolicy giới hạn ingress vào Prometheus Pod từ gateway/reloader/health probes.
- Egress chỉ tới exporters/discovery/Alertmanager/remote systems cần thiết.
- Giới hạn RBAC cho `pods/portforward`/`pods/exec`.
- Xác minh CNI thực sự **enforce** NetworkPolicy; object policy tồn tại không đủ làm bằng chứng.
- Kiểm tra gateway và reloader cũng HA/được giám sát theo nhu cầu.

### 10.6. Đừng phá health probes khi khóa HTTP

Nếu thay đổi TLS/Basic Auth khiến kubelet không gọi được `/-/healthy` hoặc `/-/ready`, Pod có thể bị restart/loại khỏi Service liên tục. Hãy thiết kế health route/internal listener hoặc auth phù hợp, nhưng **không mở toàn bộ public API** để giải quyết một vấn đề readiness. Kiểm tra liveness/readiness của cả hai HA replicas sau rollout.

## 11. Prometheus Operator: bảo vệ CRDs và Monitor selectors

### 11.1. Operator có thể điều khiển admin exposure

Trong CR `Prometheus` có trường `enableAdminAPI`:

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: observability
  namespace: monitoring
spec:
  enableAdminAPI: false
~~~

Đây chỉ là đoạn manifest minh họa. Trong production, kiểm tra actual CRD schema, Operator/Prometheus version, rendered Helm chart và Pod args để xác nhận **thực sự không bật admin API**.

Người được quyền thay `enableAdminAPI` hay Pod flags phải được xem là người có **privileged deployment control**. Không coi nó ngang với quyền tạo dashboard.

### 11.2. Tường lửa cho filesystem credentials do Monitor tham chiếu

Prometheus Operator API cảnh báo `bearerTokenFile` trong ServiceMonitor/PodMonitor/Probe có thể cho đối tượng được phép sửa Monitor tham chiếu arbitrary file trên filesystem của Prometheus rồi gửi token tới target không đáng tin.

Một tùy chọn hardening (tùy CRD version):

~~~yaml
spec:
  arbitraryFSAccessThroughSMs:
    deny: true
~~~

Khi hỗ trợ, `deny: true` giảm quyền truy cập các arbitrary file references trong Monitor. Dùng Secret references/phạm vi phù hợp thay cho file paths không kiểm soát; không cho tenant mount/đọc secret của monitoring plane chỉ vì họ sở hữu một scrape endpoint.

### 11.3. Ngăn giả mạo target identity

Một exporter không đáng tin có thể xuất labels `job`, `instance` nhằm mạo danh nguồn khác nếu hệ thống tôn trọng labels xung đột. `honor_labels: true` có thể thay đổi chính sách xử lý conflicts.

Operator có `overrideHonorLabels` (theo schema/version) để cưỡng chế behavior `honor_labels:false` cho các targets từ Monitors:

~~~yaml
spec:
  overrideHonorLabels: true
~~~

Cần review label relabeling, service discovery và `external_labels` cùng lúc; một flag không thay thế data isolation, RBAC và ownership của exporters.

### 11.4. Giới hạn scope cross-namespace

Operator có `ignoreNamespaceSelectors` để giới hạn các Monitors chỉ discover targets trong namespace của Monitor, theo API reference phù hợp:

~~~yaml
spec:
  ignoreNamespaceSelectors: true
~~~

Đổi trường này có thể làm các Monitors tập trung ở namespace `monitoring` **mất các targets khác namespace** nếu họ đang dựa vào `namespaceSelector.matchNames/any`. Chỉ bật sau khi inventory cross-namespace targets và thử staging.

### 11.5. Label selectors không phải ACL

Nếu Prometheus CR chọn tất cả Monitors qua `serviceMonitorSelector: {}` và `serviceMonitorNamespaceSelector: {}`, một team có quyền tạo Monitor ở namespace phù hợp có thể thêm targets ngoài ý định nếu không có policy.

Bảo vệ bằng:

- Kubernetes RBAC và admission policy cho Monitor/Prometheus CR.
- Namespace scoping và ownership labels có người quản lý.
- Giới hạn `namespaceSelector.any` và secret references.
- `arbitraryFSAccessThroughSMs.deny` khi hỗ trợ.
- Kiểm thử generated scrape configs, target inventory, sample/cardinality limits.
- Giám sát Prometheus Operator reconcile failures và thay đổi CRDs.

### 11.6. Operator reloader có thể cần lifecycle endpoint

Một số triển khai Operator/config-reloader sử dụng HTTP reload **nội bộ**. Không thể khẳng định mọi Prometheus do Operator quản lý phải tắt `--web.enable-lifecycle`; cần xem Pod args, reloader wiring và network boundaries thực.

Nếu lifecycle được bật để controller vận hành:

1. Chỉ private reloader/gateway có thể truy cập endpoint.
2. Ingress cho viewer/Grafana không route tới `/-/reload`/`/-/quit`.
3. Người sửa ConfigMap/Secret/PrometheusRule đều qua approval.
4. Reload result và config drift được giám sát.
5. Từ namespace không tin cậy không thể trực tiếp gọi Pod:9090.


## 12. Secrets, outbound authentication và rò rỉ qua cấu hình

### 12.1. Nhiều đường dùng secrets khác nhau

Prometheus có thể cần credentials khi:

- Scrape HTTPS endpoints bằng bearer token, Basic Auth hoặc mTLS.
- Truy cập Kubernetes API/cloud discovery.
- Gửi samples qua remote write hoặc đọc remote storage.
- Gửi alert tới Alertmanager qua HTTP có xác thực.
- Phục vụ UI/API với TLS key hoặc web Basic Auth.

Không nên dùng một shared admin credential cho tất cả đường. Nếu một target bị compromise, token chỉ nên có quyền tới **target cụ thể**, không đọc cluster Secrets hoặc ghi TSDB Admin API.

### 12.2. Tham chiếu secret file, không commit password

Ví dụ Prometheus scrape config:

~~~yaml
scrape_configs:
  - job_name: secure-exporter
    static_configs:
      - targets: ["secure-exporter.internal:9443"]
    scheme: https
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/exporter-token
    tls_config:
      ca_file: /etc/prometheus/tls/internal-ca.pem
~~~

Lệnh chỉ là **manifest minh họa**. `secure-exporter.internal` và đường dẫn files không phải tài nguyên thật. Secrets phải được cấp bởi secret manager/CSI/Kubernetes Secret có scope tối thiểu. Không tự dùng `insecure_skip_verify: true` để xử lý lỗi TLS trong production; sửa CA, SAN/certificate và hostname trust.

### 12.3. Secret rotation là một thay đổi vận hành

Khi rotate token/cert:

1. Cấp credential mới với scope đã review và bảo đảm target/receiver chấp nhận.
2. Cập nhật Secret references/mounts và kiểm tra file permissions.
3. Phân biệt config reload, runtime secret-file update, web TLS config reload hoặc process restart theo implementation.
4. Quan sát HTTP 401/403, TLS errors, remote-write retries, scrape failures.
5. Revoke credential cũ sau khi đường mới hoạt động ổn định.
6. Ghi secret name/version và UTC time, **không ghi raw secret vào log/ticket**.

Không kết luận “Secret đã đổi trong Kubernetes” nghĩa Prometheus đang dùng token mới. Một số mounts/subPath hoặc controller patterns có semantics update riêng, cần đọc cấu hình triển khai thực.

### 12.4. Tránh chuyển bí mật vào config/status/logs

`/api/v1/status/config` trả loaded YAML và `/api/v1/status/flags` trả startup flags. Một số fields bí mật được Prometheus xử lý redact trong các versions; **không hứa rằng toàn bộ output đều an toàn để public**. Topology, target URLs, remote endpoints, paths và labels có thể vẫn nhạy cảm.

Review:

- Tránh in `curl -v` với Authorization headers hoặc token vào shared logs.
- Không đưa username/password vào URL/query string.
- Không đặt raw bearer token trong command-line flags hoặc shell history.
- Bảo vệ credentials file từ process read access ngoài dự kiến.
- Không lưu full config dump vào hệ thống ticket public.
- Xác định ai được đọc `/debug/pprof`/debug endpoints khi bật và hạn chế dữ liệu phân tích nội bộ.

### 12.5. Metrics cũng có thể mang dữ liệu nhạy cảm

Một label `email`, `user_id` hoặc raw `url_path` có thể làm lộ dữ liệu khi user có quyền query TSDB, đồng thời gây cardinality tăng nhanh. Điều này không thể sửa chỉ bằng khóa lifecycle.

Phải có chính sách về **instrumentation, accepted labels, remote-write tenant, retention và query scopes**. Nếu cần xóa thông tin đã ingest, xem cả remote copies/backups và thủ tục privacy; **không tự bấm admin delete_series để che dấu audit trail**.

### 12.6. Cùng một thay đổi có thể mở hai hướng truyền dữ liệu

Một config update thay `scrape_configs`/`remote_write` có thể vừa:
- Tăng quyền **egress từ Prometheus tới targets** với credentials.
- Thay đổi **đích metrics rời Prometheus** qua remote storage.

Vì vậy review security phải xem cả **outbound connections, credentials scope và data classification**, không chỉ inbound port 9090.

## 13. Query, ingestion và service discovery: những cửa khác admin API

### 13.1. Query API có nguy cơ lộ dữ liệu và resource exhaustion

Một người có quyền read `/api/v1/query_range` vẫn có thể:

- Đọc labels/timeseries của workload/tenant khác nếu không có isolation.
- Query time range quá dài hoặc series cardinality lớn.
- Chạy nhiều range queries đồng thời làm CPU/RAM/quá tải TSDB.
- Lấy topology, service names, alert expressions từ status/rules endpoints.
- Khiến Grafana và recording rules chậm hơn do cạnh tranh tài nguyên.

Biện pháp gồm giới hạn request body/time range, rate/concurrency/query budget ở gateway, và các flags Prometheus như `--query.timeout`, `--query.max-concurrency`, `--query.max-samples` theo version. Ở backend multi-tenant cần authZ theo namespace/tenant/labels hoặc query service trung gian, không chỉ một Basic Auth chung.

### 13.2. Ingestion APIs là quyền ghi dữ liệu

`--web.enable-remote-write-receiver` và `--web.enable-otlp-receiver` mở các endpoints nhận samples. Dù chúng không phải TSDB Admin APIs, caller có thể **gửi metrics vào storage**; cần giới hạn:

- Sender identities và tenant mapping.
- TLS/auth và network allowlist.
- Sample/label/cardinality limits và ingestion quotas nếu backend hỗ trợ.
- Rate limiting, payload sizes và rejection logs.
- Metric names/labels tránh giả mạo application/cluster.
- Retention/remote storage policy.

Prometheus Server receiver trong một số tình huống không được khuyến nghị làm general-purpose high-volume ingest gateway; không bật chỉ vì thấy có flag. Nếu cần central ingest quy mô lớn, chọn backend và HA/tenant controls phù hợp.

### 13.3. Service discovery và relabeling không phải môi trường đáng tin cậy tuyệt đối

Một người không sửa được main config vẫn có thể tạo/đổi Kubernetes Service/Pod labels trong một namespace. Nếu `scrape_configs` hoặc Monitor selectors mở rộng và nhận các labels đó, Prometheus có thể:

- Scrape target mới không có trong allowlist.
- Kết nối tới dịch vụ nội bộ theo URL/port lạ.
- Nhập metadata nhạy cảm vào labels.
- Tạo hàng nghìn series do `pod_uid`/`request_id` thay đổi liên tục.
- Thay `job`/`instance` identity nếu `honor_labels` hoặc relabeling cho phép.

Phòng vệ gồm namespace/target selectors hẹp, network egress filtering, Operator admission, `overrideHonorLabels` khi phù hợp, review relabel rules và giới hạn cardinality. **Kubernetes label selector là công cụ chọn object, không phải authorization system**.

### 13.4. Thao tác xóa không đồng nghĩa “bảo vệ khỏi query”

Xóa một phần series ở TSDB local không đảm bảo dữ liệu đã biến mất khỏi:

- Remote write backend.
- Thanos object storage blocks.
- Backups/snapshots.
- Grafana query caches hoặc exported dashboards.
- Logs/traces hoặc down-stream data warehouses.

Đây là vấn đề **data lifecycle/governance**, không thể dùng TSDB Admin API như cơ chế xóa dữ liệu toàn cục một bước. Cần policy pháp lý, retention và backup redaction/erasure nếu có yêu cầu hợp lệ.

### 13.5. Tách quyền theo hành động, không theo kiểu HTTP

Một endpoint query có thể hỗ trợ POST nhưng vẫn đọc; một endpoint Admin có thể hỗ trợ PUT và POST. Phân quyền theo `path + method + identity + network + version`, chứ không dùng quy tắc “GET=read, POST=write” đơn giản.

Ví dụ query gateway cho Grafana có thể chỉ chấp nhận `/api/v1/query`, `/api/v1/query_range` và một số metadata endpoints theo nhu cầu. Những endpoint khác nên deny-by-default. Sau Prometheus upgrade, test routes mới/đổi semantics trước khi mở thêm.

### 13.6. Grafana datasource permissions không tự bảo vệ Prometheus origin

Người dùng Grafana có thể bị giới hạn chỉ xem dashboards; nhưng nếu Prometheus `:9090` vẫn public hoặc reachable trực tiếp, họ có thể bypass Grafana và gọi PromQL endpoints khác.

Tương tự, một máy trong cluster có thể không qua Ingress; NetworkPolicy/firewall và direct listener authentication vẫn cần thiết. Bảo mật phải được kiểm tra từ **các đường đi khác nhau**, không chỉ từ UI chính.


## 14. Audit và giám sát những thay đổi nhạy cảm

### 14.1. Ba lớp bằng chứng khác nhau

Một audit trail hiệu quả phải ghép:

1. **Desired changes:** Git PR, reviewers, approvals, CI results, GitOps sync/Helm releases và Kubernetes audit events.
2. **Applied runtime:** Pod args, loaded config, reload status/timestamp, Operator reconciliation, rule group state.
3. **Observed behavior:** targets, business metrics, recording/alerting rules, query availability, remote storage queue và TSDB health.

Commit đã merge **không chứng minh** Pod đã nạp file. Reload success **không chứng minh** các targets và rules đúng. Grafana hiển thị dữ liệu cũ **không chứng minh** scrape mới vẫn hoạt động.

### 14.2. Tự giám sát reload và query

Một số PromQL minh họa:

~~~promql
prometheus_config_last_reload_successful
~~~

~~~promql
prometheus_config_last_reload_success_timestamp_seconds
~~~

~~~promql
up{job="prometheus"}
~~~

~~~promql
prometheus_tsdb_head_series
~~~

~~~promql
rate(prometheus_http_requests_total[5m])
~~~

`prometheus_http_requests_total` có thể mang labels `handler`/`code` tùy version, nhưng nó **không phải audit log ghi tên người dùng**. Đừng lấy self-metrics làm bằng chứng ai đã gửi `/-/reload`.

### 14.3. Audit gateway có chủ thể và hành động

Với những paths nhạy cảm, gateway audit nên lưu:

~~~text
UTC timestamp, request ID, authenticated principal,
source identity/address, normalized path, method,
allow/deny decision, response status, policy version,
correlation change ticket (nếu có)
~~~

Không log Authorization header, cookies, raw bearer token, Secret contents, full PromQL result bodies hoặc password. Đặt retention/access phù hợp, clock đồng bộ UTC và tách quyền thay đổi policy khỏi quyền xóa logs.

### 14.4. Các tín hiệu nên cảnh báo

- Admin API hoặc lifecycle được bật ngoài maintenance plan.
- Viewer/non-reloader cố truy cập `/-/reload`, `/-/quit` hoặc `/api/v1/admin/*`.
- Một instance HA có config/rule version khác replica còn lại.
- Reload thất bại, hoặc không có sự kiện reload sau một approved deploy.
- Jobs/active targets giảm bất thường ngay sau change.
- Scrape health vẫn 1 nhưng business metrics đột ngột biến mất.
- Remote write URL/labels/queue behavior đổi ngoài change ticket.
- TSDB head series/sample rate tăng mạnh do selector/relabel mới.
- Query p99/5xx tăng vì một user chạy range queries nặng.
- ClusterRole/Secret/Ingress/NetworkPolicy thay đổi ngoài review.

### 14.5. Một dashboard kiểm soát tối thiểu

| Dữ liệu | Nguồn | Phát hiện |
|---|---|---|
| Last reload success + timestamp | Prometheus self-metrics | Config fail/stale |
| Desired/applied version | GitOps controller + runtime inventory | Drift |
| Admin/lifecycle flags | Pod args/status flags | Surface được mở |
| Route deny/allow | Gateway audit | Unauthorized action attempts |
| Target count/health | Targets API, `up` | Jobs mất sau change |
| Rule evaluation/firing | Rules API/self-metrics | SLI/alert regression |
| Query latency/concurrency | Gateway + Prometheus | Abuse/overload |
| Remote-write failures | Remote storage metrics | Exfil/misconfig/connectivity |
| TSDB series/volume | TSDB metrics/disk | Cardinality/IO/disk pressure |
| RBAC/Secret changes | Kubernetes audit | Credential/permission drift |

Nếu toàn bộ monitoring plane chết, một dashboard do chính nó cung cấp cũng có thể biến mất. Cần external synthetic monitors/out-of-band alert path khi yêu cầu SLO cao.

### 14.6. Đừng coi mọi request admin là tấn công

Một `POST /-/reload` từ reloader trong change window có approval là hoạt động bình thường. Một security incident được nhận diện từ **principal, path, method, time, source, context, affected changes**, không chỉ từ chữ “reload” trong log. Thông tin audit phải đủ để phân biệt thao tác hợp pháp với truy cập không được ủy quyền.

## 15. Lab read-only: kiểm chứng quyền và ranh giới API

### 15.1. Quy tắc lab

Thực hành trên Prometheus lab hoặc hệ thống cho phép **read-only diagnostics**. Không bật flags lifecycle/admin, không gửi `/-/quit`, `delete_series`, `clean_tombstones` hoặc `snapshot` vào production để thử.

Các địa chỉ `127.0.0.1` chỉ áp dụng khi Prometheus ở cùng network namespace với terminal. Với Kubernetes, dùng gateway/Service DNS được cho phép, không tự mở port-forward ngoài chính sách.

### 15.2. Bước A — Lấy version và flags đang hoạt động

~~~bash
prometheus --version
prometheus --help
~~~

Qua API read-only cho phép:

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'
~~~

Ghi:

~~~text
Prometheus version:
web.listen-address:
web.enable-lifecycle:
web.enable-admin-api:
web.enable-remote-write-receiver:
web.enable-otlp-receiver:
web.config.file:
config.file:
storage.tsdb.path:
~~~

Nếu thiếu thông tin do version/proxy, ghi `UNKNOWN` và hỏi owner về Pod args/systemd, không thử gọi endpoint phá hủy để suy status.

### 15.3. Bước B — Health/readiness/config/targets

~~~bash
curl -I 'http://127.0.0.1:9090/-/healthy'
curl -I 'http://127.0.0.1:9090/-/ready'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'
~~~

Trích riêng thông tin cần thiết; không đưa loaded config có topology/credential metadata vào ticket công khai. `/-/healthy` 200 không đảm bảo `up`/rule health; config loaded cần so với approved artifact.

### 15.4. Bước C — RBAC hỏi bằng impersonation nếu có quyền

~~~bash
kubectl auth can-i patch prometheuses.monitoring.coreos.com \
  -n monitoring \
  --as=system:serviceaccount:monitoring:prometheus-deployer

kubectl auth can-i create pods/portforward \
  -n monitoring \
  --as=system:serviceaccount:monitoring:prometheus-viewer

kubectl auth can-i get secrets \
  -n monitoring \
  --as=system:serviceaccount:monitoring:prometheus-viewer
~~~

Kỳ vọng một viewer không có quyền sửa Prometheus CR, port-forward tùy ý hoặc đọc Secret. Nếu bị từ chối impersonate, đó chưa chắc là quyền thực của viewer — cần kiểm tra qua cluster admin/RBAC review.

### 15.5. Bước D — Xác minh route policy mà không kích hoạt admin

1. Đọc gateway/Ingress policy cho identity Viewer/Operator.
2. Xem lifecycle/admin flags có đúng trạng thái đã được duyệt không.
3. So firewall/NetworkPolicy và direct backend access.
4. Dùng GET trên endpoint read-only để chứng minh auth flow.
5. Xem audit log của GET request này có principal/timestamp/path.
6. Với testing harness **staging riêng**, kiểm tra các protected routes bị deny trước backend mà không thực thi phá hủy.

Không dựa trên HTTP HEAD tới một endpoint không hỗ trợ HEAD để kết luận admin disabled. Dùng flags + path policy + audit + deployment args là bằng chứng an toàn hơn.

### 15.6. Bước E — Validate một bản config trên CI/lab

~~~bash
promtool check config prometheus.yml
promtool check rules example.rules.yml
~~~

Chỉ chạy trên file test và tool version phù hợp. `promtool` kiểm tra syntax/rules, không chứng minh network/TLS/authorization hay cardinality production đủ điều kiện.

### 15.7. Bước F — So reload và business canary

~~~promql
prometheus_config_last_reload_successful
~~~

~~~promql
prometheus_config_last_reload_success_timestamp_seconds
~~~

~~~promql
up{job="checkout-api"}
~~~

~~~promql
scrape_samples_post_metric_relabeling{job="checkout-api"}
~~~

`checkout-api` là tên minh họa, thay bằng labels thực. Nếu một series biến mất hoàn toàn, query có thể trả rỗng thay vì 0; phải xử lý absence và inventory.

### 15.8. Ghi biên bản kiểm chứng

~~~text
Time UTC / environment:
Prometheus version / deployment:
Query gateway / direct backend policy:
Lifecycle enabled? Admin enabled?:
Config/rules/flags writer identities:
Viewer / reloader / DB operator identities:
Kubernetes RBAC findings:
Web auth/TLS policy:
Applied config vs desired version:
Promtool check results:
Reload metrics / targets / rules:
Gateway deny evidence:
Residual exposure and owner:
PASS / FAIL / UNKNOWN:
~~~

Một bài lab đạt khi quyền và deployment đúng theo policy, loaded config có thể truy nguyên, canary queries/rules còn hoạt động và không có path bypass chưa kiểm soát.


## 16. Runbook khi nghi ngờ thay đổi cấu hình/API ngoài quyền

### 16.1. Mục tiêu ưu tiên

Khi thấy lifecycle/admin bất thường, config drift hoặc dữ liệu biến mất, không nên ngay lập tức xóa TSDB/restart mọi replicas. Mục tiêu:

1. Chặn hành động tiếp theo **mà không phá monitoring plane còn sống**.
2. Bảo toàn evidence: timestamps, identity, audit logs, config versions, Pod arguments.
3. Xác định phạm vi: queries, scrape targets, rules, local TSDB, remote copies và secrets.
4. Phục hồi file/permission/gateway policy từ source-of-truth.
5. Xác minh data integrity và alert continuity.
6. Ghi lại root cause, policy gap và hành động khắc phục.

### 16.2. Khoanh vùng theo triệu chứng

| Quan sát | Điều tra đầu tiên |
|---|---|
| Reload failed sau deploy | Syntax, file permissions, secret mounts, rule files |
| Config trên disk khác loaded config | Reloader/SIGHUP, controller sync, runtime hash |
| Targets biến mất sau reload | Service discovery, relabel, target identity |
| Alerts ngừng firing dù `up=1` | Rules/PromQL/job labels, evaluation state |
| Lifecycle/admin suddenly enabled | Pod args, Prometheus CR, Helm release, config change |
| HTTP requests tới `/-/quit` | Proxy audit, identity, route direct bypass |
| TSDB time range trống bất thường | Retention, deletion, compaction, snapshots, remote data |
| Snapshots directory tăng dung lượng | Admin calls, disk quota, backup job schedule |
| Query latency/HTTP 5xx tăng | Gateway logs, heavy users, query concurrency |
| External token dùng ngoài scope | Secret access logs, target URL changes, remote write |
| Hai HA replicas cùng drift | Shared GitOps/chart/Secret/Operator rollout |

**Không kết luận một người cụ thể đã thao tác** chỉ từ metric count; cần principal/audit evidence. Không coi missing series luôn là `delete_series`, vì scrape outage/retention/relabeling cũng gây no-data.

### 16.3. Bước 1 — Bảo toàn bằng chứng trước khi thay đổi

Ghi ngay:

~~~text
Incident ID / severity:
UTC first signal:
Prometheus version(s), Pod/VM identities:
Gateway identity/path/method/status/request ID:
Config commit and approved ticket:
Loaded config hash / deployment artifact:
Enabled flags:
Affected jobs/rules/series/time range:
Remote-write/backup/snapshot status:
Auth token/Secret version references (no plaintext):
~~~

Lưu immutable/audited copies của logs và config **đã redact** theo quy trình SOC. Không để người có thể sửa config có toàn quyền xóa audit logs liên quan.

### 16.4. Bước 2 — Thu hẹp bề mặt truy cập

- Revoke/rotate credentials nghi bị lộ qua secret-management workflow.
- Block public/bypass lifecycle/admin paths bằng gateway/firewall policy đã phê duyệt.
- Tạm ngừng untrusted config writers/automation nếu có evidence về quyền bị lạm dụng.
- Giữ ít nhất một Prometheus replica còn query/scrape nếu có HA; tránh restart đồng thời.
- Đảm bảo Kubernetes probes, Alertmanager, exporters và reloader hợp pháp vẫn có đường cần thiết.
- Không bật admin API public để snapshot dữ liệu điều tra.
- Nếu cần break-glass, cấp quyền có thời hạn và log từng thao tác.

### 16.5. Bước 3 — Xác minh config và data impact

Nếu nghi **reload/config change**:

- So `/api/v1/status/config` với desired artifact.
- Kiểm tra `prometheus_config_last_reload_successful`, timestamp và logs.
- Xem active targets, dropped targets, scrape errors, samples after metric relabeling.
- Xem Prometheus rules, Alertmanager path, remote-write queue và dashboard SLIs.

Nếu nghi **TSDB Admin**:

- Dùng gateway audit logs xác định method/path/request ID và scope (nếu log hợp pháp chứa metadata).
- Kiểm tra TSDB time ranges/series counts, snapshots/backup/remote store theo quyền.
- Xác định deletion tombstones/compaction/retention behavior với người quản trị TSDB.
- Đánh giá RPO/khả năng restore trước khi áp thay đổi tiếp.
- **Không thử lại delete_series/clean_tombstones trên production** để tái hiện.

Nếu nghi **data exposure**:

- Xác định thông tin labels/timeseries có thể đã truy cập, user/tenant scope và remote copies.
- Review query/access logs theo chính sách privacy.
- Rotate secrets bị ảnh hưởng, ngăn đường truy cập và phối hợp security incident response.

### 16.6. Bước 4 — Phục hồi và xác minh

1. Khôi phục last-known-good config/rules/flags từ approved release.
2. Validate config và rule files ở CI/canary.
3. Apply qua controller có quyền hẹp và reload/restart theo runbook được phép.
4. Đọc lại loaded config, flags và rule status.
5. Chạy query canaries, kiểm tra target inventory, metrics nghiệp vụ và alert delivery.
6. Verify gateway authZ deny theo identity khác nhau, kể cả direct backend paths.
7. Đối chiếu RPO/data gaps và remote stores; ghi rõ dữ liệu không thể tự backfill.
8. Gỡ break-glass rights, kết thúc maintenance window, cập nhật audit rules.

### 16.7. Biên bản sau sự cố

~~~text
Start / detection / containment / recovery UTC:
Root cause: wrong config / unauthorized change / API exposure / data deletion:
Change/identity evidence:
Affected Prometheus replicas / namespaces:
Business impact: targets/rules/query/SLO:
Data loss / remote copies / RPO:
Exposure scope:
Restored config version/secret rotation:
Route/RBAC controls now enforced:
Validation and synthetic test results:
Follow-up owners and deadlines:
~~~

Không kết luận “đã an toàn” chỉ vì Pod Ready: kiểm tra quyền đã thu hẹp, đường direct bypass bị chặn, metric semantics đúng và các alerts hoạt động.

## 17. Tình huống vận hành và bảng xử lý lỗi

### 17.1. Tình huống A — Grafana query được nhưng `/-/quit` cũng truy cập được

**Quan sát:** Viewer có Basic Auth của Prometheus, admin bật lifecycle và gateway public dùng chung HTTP origin.

**Nguyên nhân:** Native Basic Auth xác thực user cho web server nhưng **không cấp RBAC per-route**. Viewer có thể có đường tới lifecycle nếu không có proxy authorization.

**Khắc phục:** Tắt lifecycle nếu không cần hoặc private-route reloader, phân tách gateway viewer và admin, deny direct Pod:9090 ngoài danh sách cần thiết. Kiểm thử bằng policy test harness, không gửi quit request tới production.

### 17.2. Tình huống B — Reload success nhưng checkout dashboard no-data

**Nguyên nhân khả dĩ:** Config hợp lệ nhưng relabel/metric relabel drop metric, thay job labels hoặc selector query mismatch. `promtool` và reload success không kiểm chứng tính đúng của SLI.

**Điều tra:** loaded config diff, targets API, `up` raw, `scrape_samples_post_metric_relabeling`, metric names/labels, recording rules và Grafana datasource. Rollback nhanh qua artifact đã approved nếu mất telemetry.

### 17.3. Tình huống C — Một team không có quyền ConfigMap nhưng vẫn thêm target

**Nguyên nhân:** Team sửa file SD, Kubernetes Service/Pod labels hoặc một `ServiceMonitor` được selector rộng của Prometheus chọn. Đây là **quyền điều khiển discovery** ngoài main config.

**Khắc phục:** Review writer của discovery source, Operator CR selectors, admission policy, RBAC trên Monitors và egress network allowlist. Không cho team tùy ý chọn exporter endpoint có credentials rộng.

### 17.4. Tình huống D — Snapshot được tạo thành công nhưng disk gần đầy

**Nguyên nhân:** Snapshot API tạo bản chụp local và tiêu thụ disk, không upload tự động. Quyền gọi snapshot thiếu quota/maintenance process có thể gây disk pressure.

**Khắc phục:** Không gọi snapshot thêm. Kiểm tra chỗ trống, directory ownership, backup lifecycle/retention và query/TSDB health. Cleanup theo thủ tục quản trị filesystem/backup được duyệt, không xóa tùy tiện dữ liệu đang sử dụng.

### 17.5. Tình huống E — Viewer được chặn ở Ingress nhưng vẫn gọi được Pod

**Nguyên nhân:** Gateway có policy nhưng Service/PodIP/NodePort hoặc quyền port-forward cho phép bypass. **Bảo vệ chỉ một URL** không bảo vệ toàn bộ API.

**Khắc phục:** Siết network policy/listener/Service exposure, RBAC `pods/portforward`/`pods/exec`, kiểm tra các routes bên ngoài gateway. Xác minh CNI enforce và health probes không bị chặn.

### 17.6. Tình huống F — Secret rotation làm `up=0`

**Nguyên nhân có thể:** Token mới chưa được target chấp nhận, file không mount đúng, certificate CA mismatch, hoặc config đọc secret cũ. Đây là **credential lifecycle failure**, không phải bằng chứng exporter hỏng.

**Khắc phục:** So Secret version/permissions/cert chain, loaded config, TLS/401/403 logs và rollback/dual-token window theo policy. Không bật `insecure_skip_verify` để chữa tạm.

### 17.7. Tình huống G — Operator security hardening làm mất targets khác namespace

**Nguyên nhân:** Bật `ignoreNamespaceSelectors: true` khiến Monitors tập trung không còn discover targets ở các namespaces khác theo cơ chế trước.

**Khắc phục:** Inventory Monitors/target namespaces, design lại ownership hoặc cập nhật policy được duyệt. Security control tốt phải được rollout với canary/test, không chấp nhận silent loss of telemetry.

### 17.8. Tình huống H — Admin API tắt nhưng người dùng vẫn xóa PVC

**Nguyên nhân:** Người đó có Kubernetes quyền `delete persistentvolumeclaims` hoặc quyền ghi filesystem/volume. `--web.enable-admin-api=false` chỉ tắt **HTTP TSDB Admin API**, không ngăn thao tác hạ tầng.

**Khắc phục:** RBAC/PodSecurity/storage permissions, backup tests, separate responsibilities và audit. Không nhầm API toggle với database access control toàn diện.

### 17.9. Tình huống I — Query API chỉ đọc nhưng Prometheus OOM

**Nguyên nhân:** PromQL range queries quá rộng/cardinality lớn, concurrency vượt capacity hoặc traffic không có rate limiting. Read-only không đồng nghĩa rủi ro availability bằng 0.

**Khắc phục:** Query budgets, concurrency/timeouts/max samples theo version, per-user gateway limits, dashboards tối ưu và recording rules. Giữ alerts/rules có capacity riêng để không bị query burst ảnh hưởng.

### 17.10. Bảng chẩn đoán ngắn

| Triệu chứng | Tầng nghi ngờ | Kiểm tra |
|---|---|---|
| GET /-/healthy 200 nhưng scrape không có | Health vs targets | `/targets`, raw `up` |
| Reload HTTP disabled | `--web.enable-lifecycle=false` hoặc gateway deny | Runtime flags, route policy |
| Reload trả lỗi | Invalid config/rules/permission | Logs, promtool, loaded config |
| HTTP quit xuất hiện | Lifecycle enabled và truy cập không được phép | Proxy audit, identity, Pod exposure |
| Admin snapshot 403/404 | Admin disabled hoặc proxy policy | Flags, policy; không gọi destructive |
| Disk tăng sau snapshot | Local data-dir snapshots | Disk/backup lifecycle |
| Data mất trong time range | Retention/deletion/scrape gap | TSDB/backup/remote views |
| Query 200 nhưng data rỗng sau reload | Job/label/rule regression | Config diff, target inventory |
| Reload metric success 1, commit chưa nạp | Controller/file/version drift | Runtime config vs desired |
| Basic Auth user gọi được nhiều paths | Không có role separation native | Proxy per-route AuthZ |
| CORS chặn browser nhưng curl vẫn được | CORS không phải auth | Network/proxy policies |
| Viewer bypass qua Pod IP | Direct backend route mở | NetworkPolicy, Service, RBAC |
| Prometheus SA đọc Secret rộng | Overprivileged RBAC | SA, mounts, role bindings |
| Monitor tham chiếu token file lạ | Arbitrary filesystem access | Monitor policy, Operator fields |
| Alert biến mất sau hardening | Cross-namespace selectors/target scopes | Operator config/Monitors |
| Remote write gửi sang domain khác | Unauthorized config change | Config diff, egress, audit |
| Query p99 tăng đột ngột | Resource exhaustion | Concurrency/timeout/user queries |
| Grafana bị 401 sau rotate | Web/Gateway auth mismatch | Certs, token versions, policies |
| Admin API OFF nhưng PVC bị xóa | K8s/storage privileges | RBAC/audit/backup |
| Health probe fail sau TLS rollout | Kubelet không có auth/port | Internal probe route |
| Một HA replica khác config | Staggered/drifted deployment | Version/config hash per replica |
| Rule file syntactically valid nhưng alert sai | Semantic drift | Unit tests và raw PromQL |

### 17.11. Chẩn đoán trong 60 giây đầu

1. Đây là **query outage**, **config drift**, **unauthorized API**, **TSDB deletion** hay **Secret exposure**?
2. HTTP flags admin/lifecycle trên actual instance là gì?
3. Gateway policy và direct access đang cho phép identities nào?
4. GitOps/Operator/cert rotation có change trùng UTC time không?
5. Có Prometheus replica còn scrape/query/alerting khỏe cần bảo vệ không?
6. Metric/target/rule nào bị ảnh hưởng theo baseline?
7. Có audit/backup/RPO evidence trước khi thay đổi tiếp không?
8. Ai là incident owner/security approver cho quyền khôi phục?

Ghi `UNKNOWN` khi thiếu bằng chứng thay vì suy từ một HTTP status code.


## 18. Bài tập tình huống có đáp án

### Bài A — Vì sao tách Viewer và Operator?

Người dùng Grafana chỉ cần `rate(http_requests_total[5m])`. Có cần cấp quyền `/-/reload`, `/-/quit` hoặc admin TSDB cho họ không?

**Đáp án:** Không. Query read permission phải tách khỏi lifecycle/admin mutation. Dùng proxy/gateway per-path/per-method và ngăn direct backend access.

### Bài B — Hai flags khác nhau thế nào?

`--web.enable-lifecycle` và `--web.enable-admin-api` có cùng mở API xóa series không?

**Đáp án:** Không. Lifecycle mở reload/quit; Admin API mở các thao tác TSDB như snapshot/delete_series/clean_tombstones. Cả hai mặc định false theo CLI docs hiện hành.

### Bài C — Reload HTTP method nào?

Theo Management API hiện hành, `/-/reload` được chấp nhận bằng GET hay POST/PUT?

**Đáp án:** **POST hoặc PUT** khi `--web.enable-lifecycle` được bật; không có quyền HTTP lifecycle vẫn có thể reload bằng SIGHUP do operator được phép gửi tới process.

### Bài D — GET /-/healthy 200 có đủ không?

Một Prometheus `/-/healthy` trả 200 nhưng checkout targets không có. Có thể đánh dấu “monitoring OK” không?

**Đáp án:** Không. Health endpoint không chứng minh target health; kiểm tra readiness, targets, `up`, sample freshness và rules.

### Bài E — Quit có phải endpoint read-only?

Người xem dashboard gọi `POST /-/quit` thì có thể xảy ra điều gì nếu lifecycle bật và proxy không chặn?

**Đáp án:** Prometheus sẽ graceful shutdown theo API. Đây là quyền vận hành cao cần bảo vệ, không phải endpoint xem trạng thái.

### Bài F — Snapshot là backup hoàn chỉnh?

Một script gọi TSDB snapshot rồi để directory `snapshots/` trên cùng volume Prometheus. Khi mất cả volume, đã có offsite backup chưa?

**Đáp án:** Chưa. Snapshot là bản chụp local; phải chuyển đến nơi lưu độc lập theo backup policy và **test restore**. `skip_head` còn có thể loại dữ liệu head khỏi snapshot.

### Bài G — Delete series mặc định thời gian nào?

`delete_series` với matcher hợp lệ nhưng không có `start`/`end` có thể ảnh hưởng một khoảng vài phút mặc định không?

**Đáp án:** Không; theo docs nó có thể áp lên **toàn thời gian** của các series match. Chỉ DB operator có quyền được thao tác theo runbook đã được review. Không thực hành endpoint này trên production.

### Bài H — Clean tombstones là khôi phục dữ liệu?

`clean_tombstones` có undo một thao tác delete_series không?

**Đáp án:** Không. Nó dọn dữ liệu/tombstones đã đánh dấu xóa, thường dùng giải phóng disk theo chính sách; không phải restore/undo.

### Bài I — Basic Auth có roles sẵn không?

Trong `web.yml` có hai users `viewer` và `ops`. Basic Auth native có tự chặn viewer khỏi admin endpoints còn cho ops dùng không?

**Đáp án:** Không. Native Basic Auth xác thực users cho web server, không phải RBAC per-route. Cần proxy/AuthZ/gateway riêng hoặc tắt admin/lifecycle.

### Bài J — TLS có thay RBAC không?

Prometheus UI dùng HTTPS với cert hợp lệ. Có thể cho mọi TLS client được gọi mọi endpoint không?

**Đáp án:** Không. TLS bảo vệ kênh, authentication/authorization xác định chủ thể và hành động được phép. Cần network isolation/allowlist và route policy.

### Bài K — CORS là cơ chế xác thực?

Chỉnh `--web.cors.origin` chỉ cho một domain sẽ ngăn mọi `curl` từ host lạ?

**Đáp án:** Không. CORS chủ yếu tác động đến browser cross-origin policy, không thay token auth, firewall, TLS hay gateway authorization.

### Bài L — Config hợp cú pháp nhưng mất metrics

`promtool check config` PASS, reload PASS, `up==1`; nhưng `http_requests_total` không còn vì metric relabel drop. Đã đạt điều kiện rollout chưa?

**Đáp án:** Chưa. Cần xác minh business metrics, sample counts, rules/alerts và labels; syntax/reload/`up` chưa chứng minh semantic correctness.

### Bài M — Sửa file chưa reload

CI đã đồng bộ config mới vào volume, nhưng `/api/v1/status/config` vẫn phản ánh bản cũ. Có thể tuyên bố deploy thành công không?

**Đáp án:** Không. File trên disk và **loaded runtime config** là hai trạng thái khác; kiểm tra reloader/SIGHUP, permissions và version, không restart bừa trước khi giữ baseline.

### Bài N — Reload file hỏng

Lần reload gần nhất thất bại, Prometheus vẫn query được bằng config cũ. Có thể bỏ qua file hỏng trên disk không?

**Đáp án:** Không. Một restart sau đó có thể thất bại. Rollback file/version đã phê duyệt, validate/reload và đọc lại loaded config.

### Bài O — Quyền ServiceMonitor có liên quan security?

Developer không được sửa `prometheus.yml` nhưng được tạo ServiceMonitor chọn target khác namespace, trong khi Prometheus selector rộng. Có cần kiểm soát không?

**Đáp án:** Có. Monitor có thể thay đổi scrape targets, paths, credentials và labels; cần RBAC/admission/namespace scoping và egress allowlist.

### Bài P — BearerTokenFile nguy hiểm thế nào?

Một Monitor do tenant tạo được phép tham chiếu arbitrary file dưới filesystem của Prometheus làm token scrape. Có rủi ro gì?

**Đáp án:** Có thể gửi credential không được phép tới target mà tenant kiểm soát. Operator `arbitraryFSAccessThroughSMs.deny` khi được hỗ trợ, Secret references và RBAC/admission giúp giảm rủi ro.

### Bài Q — honor_labels có thể gây gì?

Một exporter không đáng tin cố xuất labels `job=payment-prod`. Cấu hình tôn trọng label xung đột có thể gây hậu quả gì?

**Đáp án:** Metric identity/source có thể bị giả mạo/gộp nhầm khi `honor_labels`/relabeling thiếu bảo vệ. Giữ target identity tin cậy và cân nhắc `overrideHonorLabels` theo Operator version.

### Bài R — Bật admin API bằng Operator

Một team có quyền `patch prometheuses.monitoring.coreos.com` và thay `enableAdminAPI=false` thành true. Đây có phải quyền chỉ sửa metadata vô hại?

**Đáp án:** Không. Có thể mở mutating TSDB APIs, nên quyền sửa Prometheus CR phải review như privileged deployment control, kiểm tra args/routes/gateway.

### Bài S — Bypass qua port-forward

Viewer bị gateway chặn `/-/quit` nhưng có `pods/portforward` tới Prometheus Pod. Security policy có chắc còn hiệu lực không?

**Đáp án:** Chưa chắc. Người đó có thể đi thẳng tới backend. Cần bảo vệ direct routes bằng NetworkPolicy/listener auth và RBAC port-forward/exec; test theo identity.

### Bài T — Who can audit reload?

`prometheus_config_last_reload_successful=1` có ghi người đã reload không?

**Đáp án:** Không. Nó cho biết trạng thái reload, không có human identity. Cần gateway/audit logs và GitOps/deployment records có UTC timestamps.

### Bài U — Remote Write receiver có phải admin API?

`--web.enable-remote-write-receiver` mở endpoint nhận samples; có đồng nghĩa cho phép gọi `/api/v1/admin/tsdb/delete_series` không?

**Đáp án:** Không. Flags độc lập; tuy nhiên ingestion cũng là một quyền **ghi dữ liệu** và cần AuthN/AuthZ/rate/tenant limits.

### Bài V — Hardening ảnh hưởng kubelet probes

Sau khi bật Basic Auth cho tất cả endpoints, readiness probes trở thành 401 và Pods restart. Cách xử lý đúng?

**Đáp án:** Thiết kế health route/identity nội bộ cho kubelet hoặc cấu hình probes phù hợp, không tắt xác thực toàn public API để chữa triệu chứng. Test canary trước rollout.

### Bài W — Một backup còn giữ sensitive labels

TSDB Admin đã xóa local series chứa `customer_email` nhưng backup/object store vẫn giữ. Có thể tuyên bố đã xóa dữ liệu toàn hệ thống?

**Đáp án:** Không. Phải theo data lifecycle/retention/erasure policy cho local, remote write backends, snapshots/backups và downstream copies.

### Bài X — Thiết kế đường quyền tối thiểu

Hệ thống gồm Grafana, reloader, SRE và DB operator. Một shared password cho port 9090 có đáp ứng least privilege không?

**Đáp án:** Không. Nên tách query gateway chỉ đọc, private lifecycle reloader, admin TSDB mặc định OFF, break-glass có approval và audit, đồng thời chặn direct backend access và giới hạn Kubernetes RBAC.


## 19. Checklist production: kiểm soát quyền thay cấu hình, Admin và Lifecycle APIs

### 19.1. Ranh giới quyền và bề mặt API

- [ ] Có danh sách các Prometheus Server/Agent instances, listeners, ports và origins.
- [ ] Phân biệt Viewer, SRE analyst, config deployer, reloader và DB operator.
- [ ] Có ma trận **principal × path × method × environment** được quản lý bằng policy.
- [ ] Query users không được quyền reload, quit hoặc TSDB Admin mặc định.
- [ ] `--web.enable-admin-api` giữ false trong vận hành bình thường.
- [ ] `--web.enable-lifecycle` giữ false nếu không có yêu cầu reloader; nếu cần bật thì có private access.
- [ ] `--web.enable-remote-write-receiver`/`--web.enable-otlp-receiver` chỉ bật khi cần và có kiểm soát sender.
- [ ] Runtime args/`/api/v1/status/flags` được so với desired state sau deploy.
- [ ] Có kiểm tra các routes `/-/reload`, `/-/quit`, `/api/v1/admin/tsdb/*` không bị publish tới viewer.
- [ ] Phân quyền chi tiết do gateway/identity/network enforcement thực thi, không chỉ ghi trong runbook.
- [ ] Direct PodIP/Service/NodePort/port-forward paths không bypass bảo vệ gateway.
- [ ] Thay đổi `--web.external-url`/`--web.route-prefix` được test với path-policy normalization.

### 19.2. Authentication, TLS và Secrets

- [ ] TLS certificate/CA/hostname và expiration monitoring đúng.
- [ ] Không gửi Basic Auth credentials qua HTTP plaintext trên mạng không tin cậy.
- [ ] Native `web.yml` được bảo vệ filesystem, hashed passwords không được coi là quyền per-role.
- [ ] Nếu cần OIDC/SSO/mTLS per-role, đã triển khai proxy/gateway hỗ trợ đúng.
- [ ] Secrets được lưu qua secret manager/Kubernetes Secret có encryption/ACL phù hợp.
- [ ] Không commit plaintext token/password hoặc đưa chúng vào URL, CLI history và logs.
- [ ] Credential scopes khác nhau cho exporters, discovery, remote storage và query API.
- [ ] Secret file references không trỏ arbitrary paths do untrusted tenants chọn.
- [ ] Secrets rotation/expired cert runbook đã test với scrape/remote write health.
- [ ] Không dùng `insecure_skip_verify: true` làm workaround production.
- [ ] Config/status API output được coi là metadata nội bộ và redact trước khi chia sẻ.
- [ ] CORS policy không bị dùng như sự thay thế authentication hoặc authorization.

### 19.3. Quyền sửa config/rules và deploy pipeline

- [ ] Repo config/rules/Helm values có branch protection và CODEOWNERS/approval.
- [ ] CI có `promtool check config`, `promtool check rules` và rule unit tests theo nhu cầu.
- [ ] Có review semantic cho jobs, labels, relabeling, Alertmanager, remote write endpoints.
- [ ] Có security review cho thay đổi admin/lifecycle flags, targets và credential paths.
- [ ] CI identity không giữ production admin credentials không cần thiết.
- [ ] GitOps/CD identity chỉ có quyền thay resources/namespaces cần thiết.
- [ ] Prometheus process được đọc config/rules nhưng không cần quyền sửa trực tiếp chúng.
- [ ] TSDB/PVC write permissions được tách khỏi config/rules secrets.
- [ ] File SD, Kubernetes labels và Monitor metadata/namespace scopes có ownership rõ.
- [ ] Direct Pod edits/`kubectl exec` không trở thành cách thay đổi config thông thường.
- [ ] Có approve, audit và expiry cho break-glass; source-of-truth được reconcile sau incident.
- [ ] Có kế hoạch canary/HA staggered rollout để tránh correlated config outage.

### 19.4. Lifecycle và reload/rollback

- [ ] Trước deploy có baseline target inventory, query canary, alert/rule health.
- [ ] Config được render và validate với đúng phiên bản Prometheus/promtool.
- [ ] File được mount/ghi atomically, không bị đọc giữa chừng.
- [ ] Reload dùng SIGHUP hoặc private lifecycle route được phê duyệt.
- [ ] Nếu dùng Operator config-reloader, đường vào `/-/reload` được giới hạn.
- [ ] Sau reload, `prometheus_config_last_reload_successful` được kiểm tra.
- [ ] Timestamp reload và loaded `/api/v1/status/config` được so với deployment artifact.
- [ ] Sau reload có kiểm tra **business metrics**, không chỉ `up` hoặc HTTP 200.
- [ ] Rule evaluation và Alertmanager delivery được kiểm chứng.
- [ ] Remote write queues/receiver ingestion được kiểm tra.
- [ ] Có last-known-good config và rollback procedure đã thử trong lab.
- [ ] Có ghi rõ dữ liệu bị mất trong scrape gap không tự backfill khi rollback.

### 19.5. Kubernetes Operator và RBAC

- [ ] Người sửa `Prometheus.spec.enableAdminAPI`/Pod args được xem là privileged.
- [ ] Prometheus Server ServiceAccount chỉ có Kubernetes SD permissions cần thiết.
- [ ] Operator ServiceAccount và Prometheus ServiceAccount không bị nhầm quyền.
- [ ] Viewer không có `pods/exec`, `pods/portforward`, `patch Prometheus CR` hoặc `get secrets` ngoài nhu cầu.
- [ ] Admission/RBAC kiểm soát `ServiceMonitor`/`PodMonitor`/`PrometheusRule` và selectors.
- [ ] `arbitraryFSAccessThroughSMs.deny` được đánh giá/bật khi phù hợp version và tenant model.
- [ ] `overrideHonorLabels`/target relabel policy được kiểm tra với untrusted exporters.
- [ ] `ignoreNamespaceSelectors` và namespace restrictions có test không mất targets.
- [ ] NetworkPolicy/Ingress/firewall thực sự được enforce bởi CNI/hạ tầng.
- [ ] Health probes vẫn hoạt động sau web auth/TLS hardening.
- [ ] Các thay đổi Helm/Operator render cuối được so với runtime args/loaded config.
- [ ] HA replicas giữ capacity/query/alerting khi một replica reload hoặc rollout.

### 19.6. TSDB Admin, data governance và audit

- [ ] TSDB Admin API thường OFF; break-glass có owner, approval, expiry và audit.
- [ ] Snapshot được coi là local copy cần disk budget/backup offsite/restore test.
- [ ] `delete_series` có nguy cơ xóa toàn time range nếu không giới hạn start/end.
- [ ] `clean_tombstones` không được coi là undo hoặc maintenance vô hại.
- [ ] Không có automation production gọi destructive endpoints theo cron không được review.
- [ ] RPO/backup/retention cho local và remote data có chủ sở hữu.
- [ ] Data-erasure/privacy process xét cả remote backend, object storage, backups, caches.
- [ ] Audit gateway ghi principal/path/method/decision/time và không chứa credentials.
- [ ] Có cảnh báo unauthorized API attempts và config/flag drift.
- [ ] Query/concurrency/sample limits hạn chế resource exhaustion từ read-only clients.
- [ ] Có external monitoring nếu Prometheus down thì self-metrics cũng biến mất.
- [ ] Post-incident đánh giá data gaps, wrong alerts, credential exposure và cải thiện controls.

**Tổng kết cần nhớ:** Quyền **đọc PromQL**, quyền **sửa config/rules**, quyền **reload/quit**, quyền **xóa/snapshot TSDB**, quyền **thay flags/Pod/volume** là những quyền khác nhau. Prometheus cung cấp các feature flags để giữ lifecycle/admin APIs tắt theo mặc định, nhưng bảo vệ production đòi **source-of-truth GitOps, TLS/AuthN, gateway per-route AuthZ, Kubernetes RBAC/NetworkPolicy, kiểm soát secrets, audit và rollback đã được kiểm chứng**. Không lấy trạng thái HTTP 200 hoặc một lần reload thành công làm bằng chứng đã duy trì data integrity/alerting SLO.

## Tài liệu tham khảo chính thức

1. [Prometheus — Security Model: HTTP trust, config authority, admin/lifecycle flags](https://prometheus.io/docs/operating/security/)
2. [Prometheus — Management API: healthy, ready, reload, quit](https://prometheus.io/docs/prometheus/latest/management_api/)
3. [Prometheus — HTTP API: TSDB Admin APIs, status/config, status/flags, query](https://prometheus.io/docs/prometheus/latest/querying/api/)
4. [Prometheus — Command-line flags: enable-lifecycle, enable-admin-api, receivers](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
5. [Prometheus — HTTPS and authentication: web.config.file, TLS, basic_auth_users](https://prometheus.io/docs/prometheus/latest/configuration/https/)
6. [Prometheus — Securing UI/API endpoints with Basic Auth](https://prometheus.io/docs/guides/basic-auth/)
7. [Prometheus — Configuration: file reload, scrape, relabeling, authentication](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
8. [Prometheus — Defining recording rules và promtool check rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
9. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
10. [Prometheus — Promtool command line: check config, check rules, test rules](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
11. [Prometheus — Storage: TSDB, WAL, snapshots, retention](https://prometheus.io/docs/prometheus/latest/storage/)
12. [Prometheus — Remote Write tuning, queue/backpressure/retention](https://prometheus.io/docs/practices/remote_write/)
13. [Prometheus — Data model: metric identity và labels](https://prometheus.io/docs/concepts/data_model/)
14. [Prometheus Operator — API reference: enableAdminAPI, arbitraryFSAccessThroughSMs, overrideHonorLabels](https://prometheus-operator.dev/docs/api-reference/api/)
15. [Prometheus Operator — RBAC](https://prometheus-operator.dev/docs/platform/rbac/)
16. [Prometheus Operator — Troubleshooting: reconcile và targets](https://prometheus-operator.dev/docs/platform/troubleshooting/)
17. [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
18. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
19. [Kubernetes — Secrets: usage và limitations](https://kubernetes.io/docs/concepts/configuration/secret/)
20. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/)
21. [Prometheus — Querying basics: selectors và lookback](https://prometheus.io/docs/prometheus/latest/querying/basics/)

**Ghi chú phiên bản và phạm vi:** Nội dung dựa trên tài liệu Prometheus, Prometheus Operator và Kubernetes được đối chiếu ngày 06/12/2026. `--web.enable-lifecycle`/`--web.enable-admin-api`, các HTTP routes và fields Operator có thể thay đổi giữa versions hoặc bản phân phối; ưu tiên kiểm chứng `--help`, HTTP API docs, CRD OpenAPI và *actual runtime flags/loaded config* của môi trường. Đặc biệt, Operator reloader có thể cần lifecycle route nội bộ; không áp dụng hardening bằng cách tắt endpoint mà không hiểu cơ chế reload đang sử dụng. Các manifests và commands trong bài là ví dụ giảng dạy, không có TSDB Admin/Lifecycle destructive action nào được thực thi khi viết bài.
