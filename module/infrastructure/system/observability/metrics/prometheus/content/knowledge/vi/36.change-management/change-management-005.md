# Nạp lại cấu hình và xác minh trên từng máy hoặc replica

Nhóm SRE chỉnh <code>scrape_interval</code> của job <code>payments-api</code> từ 30 giây xuống 15 giây và bổ sung alerting rule. Sau khi CI báo cấu hình hợp lệ, một kỹ sư gửi yêu cầu <code>POST /-/reload</code> qua địa chỉ load balancer. HTTP trả thành công và dashboard tổng hợp vẫn hiển thị <code>up=1</code>. Tuy nhiên, cụm Prometheus có hai replicas: replica A đã nạp cấu hình mới còn replica B vẫn scrape mỗi 30 giây, chưa nạp rules mới. Một thời gian sau, truy vấn qua lớp HA/dedup thấy dữ liệu “gần như bình thường” nhưng alerts phân kỳ.

Sự cố này cho thấy cần phân biệt **cấu hình được lưu trong Git**, **cấu hình hiện nằm trên filesystem**, **cấu hình Prometheus đã nạp vào bộ nhớ** và **hiệu quả thực sự khi scrape/evaluate**. Reload chỉ là **một sự kiện trên một tiến trình**; không có cơ chế mặc định bảo đảm mọi máy/replica đều đổi cùng lúc. Nghiệm thu phải chứng minh **đúng revision và đúng tác động trên từng instance**, không chỉ nhận một HTTP 200.

Bài thuộc chương **Quản lý thay đổi** của module <code>OBSERVABILITY_METRICS_PROMETHEUS</code>, liên kết kiến thức về scrape, service discovery/relabeling, PromQL, recording/alerting rules, TSDB, Grafana, cardinality và khả năng vận hành HA. Nội dung là hướng dẫn thiết kế quy trình có kiểm soát: preflight → kiểm thử → reload/canary → readback từng replica → rollback nếu cần.

> **Phạm vi an toàn:** các lệnh <code>GET</code>, <code>promtool check</code> và inventory dùng để kiểm tra ở môi trường được cấp quyền. <code>SIGHUP</code>, <code>POST /-/reload</code>, thay ConfigMap/Secret, sửa PrometheusRule hoặc restart Pod là **thao tác thay đổi trạng thái**; chỉ thực hiện khi có ticket/phê duyệt, thông số target rõ ràng và rollback plan. Ví dụ đều dùng tên, IP, revision giả lập; không có hành động nào lên Prometheus production được thực hiện khi viết bài.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích khác biệt giữa **file mong muốn**, **file được mount**, **cấu hình đang hoạt động** và **behavior hiện tại**.
2. Nêu cơ chế reload Prometheus qua <code>SIGHUP</code> và <code>POST/PUT /-/reload</code>, cùng điều kiện bật HTTP lifecycle.
3. Phân biệt những thay đổi đọc lại được từ <code>prometheus.yml</code>/<code>rule_files</code> với thay đổi command-line flags hoặc pod spec cần restart/rollout.
4. Kiểm cấu hình bằng <code>promtool check config</code>, <code>promtool check rules</code>, unit tests và lưu ý khi dùng <code>--syntax-only</code>.
5. Lập danh sách đầy đủ **mọi Prometheus server, replica, shard và failure domain** trước khi rollout.
6. Reload có kiểm soát **một instance tại một thời điểm** và xác định đúng PID/endpoint đích.
7. Đọc <code>prometheus_config_last_reload_successful</code>, <code>prometheus_config_last_reload_success_timestamp_seconds</code> và <code>/api/v1/status/runtimeinfo</code>.
8. Dùng <code>/api/v1/status/config</code> để kiểm cấu hình **đang nạp** chứ không chỉ file trên disk.
9. Kiểm các tác động thực qua Targets API, rules API, Alertmanagers API, PromQL và logs.
10. Hiểu Prometheus Operator: CRD/selector → generated config/Secret → config-reloader sidecar → Prometheus process.
11. Phân tích lỗi update ConfigMap/Secret, mount <code>subPath</code>, reload rejection, reloader sidecar lỗi và nhiều replica lệch revision.
12. Dùng alerting/monitoring độc lập để phát hiện reload failed, reload stale và drift giữa replicas.
13. Thực hiện rollback có bảo toàn trạng thái, kiểm sau rollback và lưu bằng chứng change audit.

## 2. Sơ đồ toàn bộ đường đi của thay đổi

~~~mermaid
flowchart TD
  G["Git / GitOps revision<br/>desired state"] --> CI["Review + CI validation<br/>promtool + tests + policy"]
  CI --> DIST["Phân phối YAML/rules/Secret<br/>đến từng host/Pod"]
  DIST --> AFILE["File mới trên filesystem replica A"]
  DIST --> BFILE["File mới trên filesystem replica B"]
  AFILE --> ARELOAD["Reload A<br/>SIGHUP hoặc lifecycle endpoint"]
  BFILE --> BRELOAD["Reload B<br/>SIGHUP hoặc lifecycle endpoint"]
  ARELOAD --> AACTIVE["Active config A"]
  BRELOAD --> BACTIVE["Active config B"]
  AACTIVE --> AOBS["Targets + rules + alerts A"]
  BACTIVE --> BOBS["Targets + rules + alerts B"]
  AOBS --> GATE["Nghiệm thu: tất cả replicas<br/>đúng revision, đúng behavior"]
  BOBS --> GATE
  GATE --> DONE{"PASS?"}
  DONE -->|Có| CLOSE["Complete + evidence"]
  DONE -->|Không| ROLLBACK["Quyết định rollback<br/>có kiểm soát"]
~~~

Không có mũi tên nào bảo đảm “reload A thành công thì B cũng thành công”. Việc reload **có thể** do sidecar/Operator tự động, nhưng vẫn phải quan sát từng điểm A/B nếu yêu cầu chính là đồng nhất toàn cụm.

## 3. Bốn mức trạng thái không được đánh đồng

| Mức | Nguồn sự thật | Câu hỏi phải trả lời |
|---|---|---|
| **Desired revision** | Git commit/PR hoặc config package được phê duyệt | Chúng ta muốn chạy cấu hình nào? |
| **Distributed files** | ConfigMap/Secret/volume/file trên từng host | Mỗi process đọc được tệp revision mới chưa? |
| **Loaded configuration** | API <code>/api/v1/status/config</code>, runtimeinfo, reload metrics | Mỗi process có nạp phiên bản mong muốn chưa? |
| **Observed behavior** | Targets/rules/alertmanagers APIs, PromQL, logs, self-metrics | Cấu hình mới thực sự có hiệu quả đúng mục tiêu không? |

Một change chỉ được đánh dấu **COMPLETED** khi có bằng chứng phù hợp ở cả bốn mức. Thí dụ file có <code>scrape_interval: 15s</code> chưa đủ nếu Prometheus vẫn dùng 30s trong bộ nhớ; ngược lại, active config mới chưa đủ nếu job bị drop bởi relabeling và không scrape target nào.

## 4. Nạp lại cấu hình khác khởi động lại tiến trình

Theo tài liệu Prometheus, reload từ <code>prometheus.yml</code> và các rule files được tham chiếu có thể thực hiện **không restart** bằng:

~~~text
SIGHUP  → signal gửi tới đúng Prometheus process.
POST/PUT /-/reload → Prometheus management API;
                     HTTP lifecycle phải được bật trước bằng
                     --web.enable-lifecycle.
~~~

Reload đúng cách giúp cập nhật scrape/rule configuration mà không cố ý dừng process. Tuy vậy:

- Reload **không tạo lịch sử series** cho thời gian trước khi job/recording rule xuất hiện.
- Reload **không tự restart** exporter hoặc làm một target đang lỗi thành khỏe.
- Reload không thay thế việc restart khi đổi **command-line flags**, binary, OS environment, Pod resources, persistent volume hoặc những tham số chỉ thiết lập khi process khởi động.
- Reload lỗi cấu hình có thể bị từ chối; Prometheus tiếp tục dùng cấu hình hợp lệ trước đó.
- Restart không phải lựa chọn tương đương vô hại: có thể gây scrape gaps, rule evaluation delays, WAL replay và ảnh hưởng HA nếu cả replicas bị restart đồng thời.

## 5. Những thay đổi nào thường có thể reload?

| Thành phần | Thường áp dụng bằng reload? | Ghi chú nghiệm thu |
|---|---|---|
| <code>global.scrape_interval</code>, <code>evaluation_interval</code> | Có | Kiểm job/rule group cadence thật |
| <code>scrape_configs</code> | Có | Kiểm target URL, labels, health, scrape interval |
| <code>relabel_configs</code> | Có | Kiểm discovered/active/dropped targets và output labels |
| <code>metric_relabel_configs</code> | Có | Kiểm samples post relabel và data thật |
| <code>rule_files</code> và file recording/alerting rules | Có | Kiểm Rules API và firing/pending state |
| <code>alerting.alertmanagers</code> | Có | Kiểm discovered/active Alertmanager endpoints |
| <code>remote_write</code>, <code>remote_read</code> | Cấu hình YAML có thể reload | Kiểm queue, receiver, credentials, compatibility/version |
| <code>--config.file</code> path | **Không** | Flag khởi động, phải cập nhật process invocation |
| <code>--storage.tsdb.path</code>, retention flags | **Không qua YAML reload** | Thuộc command-line flags/runtime setup |
| <code>--web.enable-lifecycle</code> | **Không** | Cần đã được bật khi start process |
| Binary version, Pod env/resources, mount specs | **Không** | Yêu cầu rollout/restart có kiểm soát |
| Prometheus web TLS/auth <code>--web.config.file</code> | Cơ chế cập nhật riêng | Không mặc định coi outbound scrape reload là web TLS reload |

Luôn đối chiếu docs của **release đang chạy**. Bảng không thay thế schema/config reload semantics của các phiên bản cụ thể.

## 6. Vì sao xác minh từng replica là bắt buộc?

Giả sử:

~~~text
prometheus-0:
  config revision: rev-2026-12-06-01
  reload status: success
  scrape interval payments-api: 15s

prometheus-1:
  config revision: rev-2026-12-05-07
  reload status: success (lần reload cũ)
  scrape interval payments-api: 30s
~~~

Một truy vấn qua LB có thể tình cờ chạm A, trả cấu hình mới. Một truy vấn qua Thanos/Mimir HA dedup có thể trả time series nhìn liên tục từ hai replicas và **che B chưa cập nhật**. Tương tự, metric <code>prometheus_config_last_reload_successful=1</code> trên B có thể chỉ nói **lần reload gần nhất của B thành công, không nói nó là revision mới**.

Do đó, kiểm reload success **phải gắn** với một revision/timestamp dự kiến và **đúng instance**. Địa chỉ LB không bảo đảm trúng từng replica; cần endpoint hoặc kênh kiểm độc lập của mỗi process.

## 7. Checklist trước khi có thay đổi

Ghi change plan:

~~~text
Change ID: CHG-2026-1206
Desired Git revision/commit: <revision-id>
Target clusters/namespaces: <scope>
Shards: <N>
Replicas mỗi shard: <R>
Expected endpoints: <inventory>
Owner / approver: <team>
Pre-change active status per instance: <evidence>
Pre-change scrape/rule baseline: <evidence>
Change type: reloadable YAML / flags restart required / Operator CRDs
Canary first: <instance>
Rollback commit/config package: <last-known-good>
Rollback trigger: <health, missing targets, alerts, sample loss>
Monitoring window: <multiple scrape and rule evaluation cycles>
~~~

Không gửi token/private key vào ticket hoặc diff công khai. Quy trình rollback phải xác định người chịu trách nhiệm và nguồn cấu hình **đã chạy tốt** — không lấy một file “trông giống bản cũ” làm rollback source.

## 8. Preflight: xác định đúng phiên bản và process thực

Lệnh read-only khi có quyền:

~~~bash
# Cho từng instance được kiểm bằng direct endpoint, không qua LB.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/runtimeinfo'
~~~

<code>/status/flags</code> cho biết các flags runtime như <code>config.file</code>, <code>web.enable-lifecycle</code> (nếu hiện diện) và storage settings. <code>/status/buildinfo</code> xác định Prometheus version; cùng một YAML có thể được validate khác ở hai versions. <code>/status/runtimeinfo</code> cung cấp các trạng thái tổng quát, gồm <code>reloadConfigSuccess</code> và <code>lastConfigTime</code> ở nhiều releases, nhưng response fields có thể thay đổi.

Nếu <code>127.0.0.1</code> là laptop hoặc bastion chứ **không** cùng network namespace với Prometheus, những ví dụ URL localhost **không đại diện** cho server cần kiểm. Hãy thiết lập direct port-forward/tunnel an toàn và ghi rõ mapping endpoint ↔ replica.

## 9. Kiểm cấu hình bằng promtool trước khi phân phối

~~~bash
# Chạy trong sandbox/CI có chính YAML và referenced files.
promtool --version
promtool check config prometheus.yml
promtool check rules alerts.rules.yml recordings.rules.yml

# Chỉ kiểm cú pháp cấu hình; KHÔNG kiểm đầy đủ referenced files:
promtool check config --syntax-only prometheus.yml
~~~

**Phân biệt hai chế độ:**

- <code>check config</code> bình thường có thể kiểm tra rule files và một số file referenced theo version. Phải bảo đảm đường dẫn/file thực sự tồn tại từ môi trường promtool chạy; với paths khác nhau giữa CI và Pod có thể cần staging layout mô phỏng.
- <code>--syntax-only</code> bỏ qua kiểm file và nội dung được tham chiếu; PASS **không bảo đảm** Secret, file-SD, rule file hoặc cert paths sẵn sàng tại runtime.
- <code>check rules</code> phát hiện lỗi cú pháp và lint; chưa chứng minh PromQL trả đúng labelset/value khi có dữ liệu thực.
- Với rule logic có SLO/alert quan trọng, chạy <code>promtool test rules</code> với fixtures tương ứng trước khi rollout.
- Nếu mỗi replica chạy version khác, dùng validator phù hợp version target, không chỉ một promtool mới nhất trong CI.

Không dùng <code>promtool check config</code> như bằng chứng cuối cùng rằng new config **đã được Prometheus process nạp**; đó là hai bước khác nhau.

## 10. Chứng minh artifacts được phân phối đúng revision

Giả sử CI đã chốt revision <code>abc1234</code>. Ở từng host/Pod:

~~~text
Git desired revision:         abc1234
Config distributor revision:  abc1234
Prometheus config file path:  /etc/prometheus/prometheus.yml
Rules paths:                  /etc/prometheus/rules/*.yml
Config visible to process:    abc1234
Loaded config/behavior:       [chưa xác nhận]
~~~

**Lưu ý revision marker:** Prometheus không tự cung cấp một API field “Git SHA đã nạp”. Có thể lưu Git SHA ở config deployment metadata, ConfigMap/Secret annotations, manifest hash hoặc checksum inventory **ngoài Prometheus**, nhưng đừng nhét một label SHA thay đổi thường xuyên vào mọi metric vì gây cardinality churn.

Trong các môi trường được phép, có thể tính **hash của bản YAML/rules đã phân phối** mà không in nội dung nhạy cảm; hash chỉ chứng minh **bytes của file**, không tự chứng minh process đã reload. Đồng thời chú ý YAML có nhiều dạng tương đương (comments/order/format) và <code>/status/config</code> thường không giữ comments, nên checksum raw file và checksum YAML API **không nhất thiết trùng**.

## 11. Reload qua HTTP: endpoint quản trị phải được bảo vệ

Prometheus hỗ trợ management endpoint:

~~~text
POST /-/reload
PUT  /-/reload
~~~

Nó chỉ được bật khi process đã chạy với <code>--web.enable-lifecycle</code>. **Đừng bật lifecycle endpoint công khai qua Ingress/Internet** chỉ để pipeline có thể gọi reload: cùng nhóm management API còn có endpoint shutdown <code>/-/quit</code> (khi lifecycle được bật). Đặt quyền truy cập ở mạng quản trị riêng, proxy xác thực mạnh, policy RBAC/network và logging phù hợp.

Ví dụ **mô phỏng trong sandbox đã được cho phép**, không chạy trên production không có approval:

~~~bash
# STATE-CHANGING — chỉ chạy sau preflight, owner approval, backup/rollback.
# Endpoint phải định danh DUY NHẤT một Prometheus process.
curl --fail --silent --show-error \
  --request POST \
  'http://127.0.0.1:9090/-/reload'
~~~

**Một HTTP status thành công xác nhận request reload ở endpoint vừa gọi**, chưa chứng minh mọi replica được reload, hay target/rule thay đổi như mong muốn. Cần kiểm subsequent metrics, active config và behavior tại **chính instance đó**.

## 12. Reload qua SIGHUP: không được đoán PID

Trên Linux khi được phép quản trị process:

~~~bash
# READ-ONLY preflight: xác định PID thực từ service manager/process list.
# Ví dụ ps chỉ để xem, không khẳng định PID 1 luôn là Prometheus.
ps -ef

# STATE-CHANGING: CHỈ với PID đã được chủ hệ thống xác minh.
# kill -s SIGHUP <VERIFIED_PROMETHEUS_PID>
~~~

Điểm cần tránh:

- Trong container, PID 1 **có thể** là wrapper/init process chứ không phải Prometheus.
- <code>kill -HUP</code> gửi cho nhầm process có thể khiến wrapper chết hoặc không reload server.
- Trong Kubernetes, việc gửi signal cho container từ host có namespace/cgroup riêng, không suy từ <code>ps</code> trên laptop.
- Nếu Operator/config-reloader đã điều phối reload, tự gửi thêm signal có thể tạo nhiều reload attempts hoặc làm khó truy vết.
- SIGHUP chỉ được gửi **sau khi file mong muốn thực sự hiện diện**; gửi sớm có thể reload phiên bản cũ hoàn toàn hợp lệ.

Không cần bật lifecycle endpoint chỉ vì bạn có cách gửi SIGHUP qua supervisor được phép; chọn một cơ chế phù hợp với security policy và chịu trách nhiệm duy nhất cho mỗi thay đổi.

## 13. Preflight: snapshots trạng thái trước khi reload

Cho từng replica, ghi lại giá trị trước change:

~~~promql
prometheus_config_last_reload_successful
prometheus_config_last_reload_success_timestamp_seconds
prometheus_build_info
process_start_time_seconds
~~~

Ghi **một baseline theo từng process**, không tổng hợp fleet thành một số trung bình. Dùng trực tiếp endpoint <code>/metrics</code> hoặc PromQL với nhãn monitor đủ xác định replica.

Ví dụ bảng:

| Process | Reload success trước | Last successful reload (UTC) | Start time | Revision file |
|---|---:|---|---|---|
| prometheus-a | 1 | 10:00:11 | 07:00 | abc1234 |
| prometheus-b | 1 | 09:59:40 | 07:02 | abc1234 |

Nếu reload sau change thất bại ở B, <code>last_reload_successful</code> có thể chuyển 0 nhưng <code>last_reload_success_timestamp_seconds</code> vẫn ghi 09:59:40 vì đó là **lần thành công gần nhất**, không phải timestamp của lần thất bại.

## 14. Đọc metric reload success đúng cách

Các metrics được Prometheus tự xuất:

~~~promql
# Gauge 1 = lần reload/config load cuối thành công; 0 = thất bại.
prometheus_config_last_reload_successful

# Unix timestamp của lần reload thành công gần nhất.
prometheus_config_last_reload_success_timestamp_seconds
~~~

Giả sử trước change:

~~~text
Replica A: success=1, timestamp=1733490000
Replica B: success=1, timestamp=1733490005
~~~

Sau reload:

~~~text
Replica A: success=1, timestamp=1733490600
Replica B: success=1, timestamp=1733490005
~~~

**Hai success gauges cùng bằng 1 nhưng B chưa chứng minh đã reload.** Cần so timestamp với baseline và thời điểm change. Nếu B reload lại **file cũ**, timestamp mới cũng không chứng minh đúng revision. Vì vậy phải kết hợp active config và behavior.

Với reload attempt lỗi, một số tiến trình có thể vẫn đang chạy cấu hình trước đó. Không kết luận “dịch vụ chết” chỉ từ success=0; kiểm readiness, active config và TSDB health để biết mức ảnh hưởng.

## 15. Query tình trạng reload trên từng replica

Khi monitoring Prometheus thu thập metrics từ từng process với <code>instance</code> đủ phân biệt:

~~~promql
# Giữ danh tính process.
prometheus_config_last_reload_successful{job="prometheus-self"}

# Timestamp của mỗi process.
prometheus_config_last_reload_success_timestamp_seconds{
  job="prometheus-self"
}

# Tuổi (seconds) kể từ lần successful reload của mỗi process.
time() - prometheus_config_last_reload_success_timestamp_seconds{
  job="prometheus-self"
}
~~~

**Không alert chỉ vì “reload đã lâu hơn 24h”**: một Prometheus có thể không cần reload nhiều ngày. Alert drift nên có một **expected deployment revision/time** từ GitOps/change controller, không dựa vào ngưỡng tuổi tùy tiện.

Nếu dữ liệu được query qua tầng HA dedup (ví dụ Thanos Query), một số replicas có thể đã bị **dedup ẩn**. Để nghiệm thu đầy đủ, ưu tiên direct <code>/metrics</code>/<code>status</code> từng Prometheus, hoặc một nguồn monitor giữ nhãn replica identity không bị loại.

## 16. Runtime info: trạng thái active bên trong mỗi process

GET endpoint read-only:

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/runtimeinfo'
~~~

Những fields cần quan tâm khi có trong response:

~~~json
{
  "status": "success",
  "data": {
    "reloadConfigSuccess": true,
    "lastConfigTime": "2026-12-06T04:30:00Z",
    "startTime": "2026-12-06T01:00:00Z",
    "hostname": "prometheus-a"
  }
}
~~~

Đây là **response được rút gọn để minh họa**, không phải schema ổn định bắt buộc. API docs cảnh báo runtime fields có thể thay đổi giữa versions. Dùng <code>startTime</code> để phân biệt reload (không restart) với restart ngoài dự kiến; dùng <code>hostname</code> như một bằng chứng bổ sung chứ không là khóa duy nhất nếu hostname có thể tái sử dụng.

Một số hệ thống reverse proxy/cache có thể che endpoint identity. Đối chiếu Pod UID/process identity, direct endpoint và labels từ <code>/metrics</code>, không tin rằng hai request khác nhau qua cùng LB chắc chắn trỏ hai instances khác nhau.

## 17. <code>/api/v1/status/config</code> trả cấu hình đang nạp

~~~bash
# READ-ONLY: YAML cấu hình ĐANG ĐƯỢC PROMETHEUS SỬ DỤNG.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
~~~

Response điển hình có field <code>data.yaml</code>. Nó có thể được dump với cách chuẩn hóa YAML khác source file:

- Comments từ file không được giữ.
- Tên key, default values và ordering có thể khác layout file.
- Rule file contents được nạp thông qua references; API config không nhất thiết hiển thị nội dung từng rule.
- Tùy phiên bản, các secret fields có thể được che; vẫn coi output là **nhạy cảm** vì chứa topology, endpoints, labels và cấu hình.

Ví dụ phải xác minh trong YAML:

~~~yaml
scrape_configs:
  - job_name: payments-api
    scrape_interval: 15s
    metrics_path: /metrics
    scheme: https
~~~

Nếu API vẫn có <code>scrape_interval: 30s</code>, process **chưa dùng thay đổi** dù file mới trên host là 15s. Nguyên nhân có thể là chưa gửi reload, đọc nhầm config path, lỗi load hoặc request reload đi tới replica khác.

## 18. Tại sao hash file và API config không luôn giống nhau?

Một file YAML:

~~~yaml
# PR-ABC1234, thay đổi nhịp scrape của payments-api
global:
  scrape_interval: 30s
scrape_configs:
  - job_name: payments-api
    scrape_interval: 15s
    static_configs:
      - targets: ["payments.example.internal:9100"]
~~~

Khi Prometheus parse và dump lại YAML, comments có thể mất, defaults có thể hiện ra, thứ tự/format có thể bị chuẩn hóa. Vì vậy:

~~~text
sha256(raw file on disk) != sha256(API data.yaml)
~~~

**không tự chứng minh lỗi**. Có thể compare parsed content cho các trường quan trọng, hoặc tạo deterministic canonical representation theo schema/version đã kiểm; không coi hash là phép thay thế cho kiểm behavior và loaded config.

Khi cần audit, giữ cả **source revision**, **hash distributed artifact** và **bảng active-config fields per replica**. Không lưu plaintext secrets vào artifact CI công khai hoặc incident ticket.

## 19. <code>/api/v1/status/flags</code>: nhận biết những thay đổi chưa áp dụng

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'
~~~

Ví dụ change request đổi:

~~~text
--storage.tsdb.retention.time=30d
--web.enable-lifecycle
--query.max-concurrency=40
~~~

Những giá trị này là **command-line flags**, không phải keys trong <code>prometheus.yml</code>. SIGHUP/HTTP reload YAML **không** thay giá trị process flags. Nếu change yêu cầu flags, nó phải được triển khai qua service manager/Deployment/StatefulSet process restart theo runbook (có đánh giá HA/PVC/WAL replay).

Đừng cố thêm unknown YAML keys tương tự để khiến <code>promtool check config</code> PASS; schema config không thay thế flags. Với Operator, flags thường được sinh từ Prometheus CRD và pod spec; hãy kiểm generated args và Pod rollout strategy thay vì chỉ reload.

## 20. Đóng vòng bằng kiểm hiệu quả, không chỉ kiểm YAML

Sau khi thấy active config đúng và reload success:

~~~text
Changes requested:
  scrape job interval: 30s -> 15s
  add a new relabel label: region="vn"
  add recording rule: service:http_requests:rate5m
  Alertmanager endpoint: /alertmanager changed

Effect checks:
  Targets API: scrapeInterval=15s, desired active targets.
  Query metrics: region label exists with expected samples.
  Rules API: recorded rule loaded; evaluation succeeds.
  Alertmanagers API: new receiver discovered/active.
  Logs/metrics: no scrape/rule/reload errors; no cardinality surprise.
~~~

Điều kiện nghiệm thu phải bao gồm cả **expected additions và expected removals**. Ví dụ một target phải được drop vì relabel: xác nhận nó thực sự không còn active và các targets hợp lệ không bị drop nhầm; không chỉ đếm active targets tăng/giảm mà bỏ qua identities.

## 21. Targets API: kiểm số lượng, danh tính và scrape cadence

~~~bash
# READ-ONLY, thực hiện trên direct endpoint của một replica cụ thể.
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=dropped'
~~~

Trong response theo version:

~~~text
activeTargets[]
  discoveredLabels
  labels
  scrapePool
  scrapeUrl
  health
  lastError
  lastScrape
  scrapeInterval
  scrapeTimeout
~~~

**Nghiệm thu job thay đổi 30s → 15s** không chỉ là có <code>scrapeInterval=15s</code> ở một dòng. Phải kiểm:

1. Tất cả target **dự kiến** thuộc job đã xuất hiện.
2. Target labels <code>job</code>, <code>instance</code>, <code>service</code>, <code>namespace</code>, <code>region</code> đúng hợp đồng.
3. <code>scrapeUrl</code>, scheme HTTPS, metrics path và port đúng; không vô tình hướng token tới host khác.
4. <code>scrapeInterval</code> và <code>scrapeTimeout</code> theo config mới.
5. <code>lastError</code> không phát sinh lỗi do auth/TLS, network hoặc parse.
6. Sau vài chu kỳ scrape, metrics xuất hiện với giá trị và cardinality mong đợi.

<code>state=dropped</code> giúp tìm target bị loại bởi relabeling, nhưng danh sách dropped targets có thể bị giới hạn bằng flag/config để tránh tốn bộ nhớ; không xem thiếu target trong dropped list là bằng chứng “chưa từng được discover”.

## 22. Target discovery và relabeling có thể che một lỗi reload

Giả sử revision mới:

~~~yaml
scrape_configs:
  - job_name: payments-api
    static_configs:
      - targets: ["payments-a.example.internal:9100"]
    relabel_configs:
      - target_label: region
        replacement: vn
~~~

Trường <code>region</code> trong active target labels **có thể** xuất hiện sau reload. Nhưng để kiểm data thực đã được ingest:

~~~promql
up{job="payments-api",region="vn"}

scrape_samples_scraped{job="payments-api",region="vn"}
~~~

Nếu Targets API có <code>region="vn"</code> mà series ứng dụng không có region như mong đợi, cần kiểm metric relabeling/nhãn exporter, <code>honor_labels</code>, duplicate label conflicts và TSDB sample timestamps. Nếu active config chưa hề có relabel mới, hãy quay lại reload stage.

**Lưu ý:** ví dụ này không tự chọn phương thức discovery production; với Kubernetes ServiceMonitor, Operator sinh scrape job và relabeling từ CRDs, không nên tự chỉnh generated YAML.

## 23. Recording rules: API <code>/api/v1/rules</code> là nguồn readback

~~~bash
# READ-ONLY trên mỗi replica.
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=record'
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=alert'
~~~

Tùy release, response mô tả rule groups, rule name/query, health, evaluation duration/time, group interval và các trường liên quan. Cần đối chiếu:

| Tiêu chí | Ví dụ expected |
|---|---|
| Group tồn tại | <code>payments-slis</code> |
| Recording rule name | <code>service:http_requests:rate5m</code> |
| Expression | <code>sum by(service)(rate(http_requests_total[5m]))</code> |
| Evaluation interval | <code>30s</code> |
| Rule health | Không có lỗi evaluate |
| Output | <code>service:http_requests:rate5m{service="payments"}</code> có samples |

Một rule xuất hiện trong API nhưng chưa có samples có thể do **chưa đủ input trong cửa sổ**, expression trả empty, rule chưa evaluate đến lần đầu hoặc output labels khác. Đợi đủ **ít nhất vài evaluation cycles và rate window** trước khi kết luận.

Đối với alerting rule, test cả logic và hiệu ứng: một alert có <code>for: 5m</code> không chuyển sang firing ngay sau reload, và reload/sửa alert expression có thể thay đổi pending state tùy implementation. Không tự kích hoạt sự cố thật để “test alert”; dùng rule tests hoặc canary nhãn/route được phê duyệt.

## 24. Alertmanager discovery và notification path cần kiểm riêng

Prometheus đang dùng Alertmanager endpoints được expose qua:

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/alertmanagers'
~~~

Tùy response schema, phân biệt <code>activeAlertmanagers</code> với <code>droppedAlertmanagers</code>. Một thay đổi cấu hình alerting có thể reload thành công nhưng service discovery không tìm được Alertmanager mới do selectors, DNS/network policy hoặc credentials.

Checklist xác minh:

- Tất cả destinations dự kiến được discover với scheme/port/path đúng.
- Kết nối TLS/auth tới Alertmanager hợp lệ.
- Alerts firing được Prometheus gửi đi theo route mong muốn, không bị duplicate hoặc mất.
- Silence/inhibition/dedup behavior thuộc **Alertmanager config riêng**, không phải do Prometheus reload YAML bảo đảm.

**Cảnh báo phân ranh giới:** Reload Prometheus không đồng nghĩa **reload cấu hình của tiến trình Alertmanager**. Nếu cùng PR đổi cả Prometheus và Alertmanager, quản lý từng dịch vụ và xác minh độc lập.

## 25. Remote write thay đổi: “reload success” chưa phải “delivery success”

Một thay đổi:

~~~yaml
remote_write:
  - url: https://metrics-receiver.example.internal/api/v1/write
    queue_config:
      capacity: 10000
~~~

trong <code>prometheus.yml</code> có thể được nạp lại, nhưng remote receiver vẫn có thể trả HTTP 429/5xx, TLS failure hoặc auth rejected. Để nghiệm thu phải xem:

1. Config active có endpoint mới (tránh tiết lộ credentials).
2. Logs và remote write self-metrics theo **tên metric có thật trong release**: pending samples, retries, failed/dropped/lag và sent samples.
3. Remote backend có thể truy vấn một số metric canary được phép và đúng labels.
4. Không phát sinh unbounded queue memory/disk pressure hoặc WAL retention pressure.
5. Không có duplicate remote writes trong thời gian hai endpoints overlap nếu backend không dedup.

Đừng kiểm <code>up=1</code> của Prometheus rồi tuyên bố remote write thành công: đó là **đường dữ liệu khác**. Tương tự, reload thành công không tự backfill dữ liệu bị mất trước change.

## 26. File-based service discovery có cơ chế theo dõi file riêng

Một scrape job:

~~~yaml
scrape_configs:
  - job_name: linux-nodes
    file_sd_configs:
      - files:
          - /etc/prometheus/file_sd/nodes*.json
        refresh_interval: 1m
~~~

Prometheus file-SD có cơ chế watch/refresh targets files; khi **nội dung discovery file** thay đổi, targets có thể được cập nhật **không cần reload toàn bộ prometheus.yml** theo behavior của release. Nhưng nếu bạn thay định nghĩa job, pattern file path hoặc các scrape/relabel options trong <code>prometheus.yml</code>, vẫn cần reload config.

Nghiệm thu phân biệt:

~~~text
Change type A: chỉnh nodes.json → kiểm file-SD refresh và targets.
Change type B: chỉnh file_sd_configs files pattern → reload YAML, rồi targets.
~~~

Đừng dùng file-SD auto refresh như bằng chứng rằng **mọi file loại khác** (rules, Secret/TLS cert, web config) đều tự cập nhật giống nhau; mỗi subsystem có lifecycle riêng.

## 27. Mô hình Prometheus Operator: CRD → generated config → sidecar

~~~mermaid
flowchart TD
  PR["PR / GitOps"] --> CRD["Prometheus CRD<br/>ServiceMonitor, PodMonitor,<br/>Probe, PrometheusRule"]
  CRD --> OP["Prometheus Operator controller<br/>reconcile"]
  OP --> GEN["Generated config/rules Secret<br/>và mounted volumes"]
  GEN --> SIDE["config-reloader sidecar<br/>quan sát file changes"]
  SIDE --> PROM["Prometheus container<br/>reload configuration"]
  PROM --> API["status/config + reload metrics<br/>Targets/Rules/Alertmanagers APIs"]
  API --> VERIFY["Verify EACH Pod/replica/shard"]
~~~

Operator API reference xác nhận Operator tạo StatefulSet(s), chọn ServiceMonitor/PodMonitor/Probe/PrometheusRule qua label/namespace selectors và dùng sidecar trong Prometheus pods để trigger reload khi cần.

**Quan trọng:** Người vận hành nên thay **CRDs theo GitOps**, không sửa thủ công generated <code>prometheus.yml</code> bên trong Pod. Controller có thể reconcile ghi đè lại file; chỉnh generated YAML bỏ qua source-of-truth và khó audit.

## 28. Prometheus Operator không làm mất nhu cầu preflight

Các thành phần có thể lệch:

| Lớp Operator | Sự cố |
|---|---|
| Git/Argo CD/Flux | PR đã merge nhưng sync chưa chạy hoặc lỗi |
| Prometheus CRD | Selector không chọn ServiceMonitor/PrometheusRule mới |
| ServiceMonitor | Sai namespace selector, endpoints port name, labels |
| PrometheusRule | Rule CRD rejected hoặc không được selector chọn |
| Generated Secret/config | Config chưa được reconcile hoặc generated content sai |
| ConfigMap/Secret projection | Pod chưa nhìn thấy volume data mới |
| config-reloader sidecar | Watch lỗi, permission lỗi, reload request bị từ chối |
| Prometheus process | Parse/reload lỗi, vẫn giữ config trước |
| Target/rule behavior | Config mới hợp lệ nhưng không tạo đúng data |

Một alert của Operator có tên thường gặp **ConfigReloaderSidecarErrors** cảnh báo sidecar không áp cấu hình. Nhưng cách định nghĩa rule/metric cụ thể tùy kube-prometheus stack; hãy xác minh rules đang triển khai thay vì cho rằng luôn có alert này.

Không giới hạn chẩn đoán ở một lớp; ví dụ sidecar logs “reload successful” nhưng PrometheusRule không có ở generated config vì selector sai là một **thay đổi chưa được triển khai**, không phải lỗi HTTP reload.

## 29. Kiểm Kubernetes objects mà không lộ Secret

Ví dụ read-only trong namespace đã được phép:

~~~bash
# Inventory các CRDs/pods - KHÔNG xuất plaintext secrets.
kubectl get prometheus -n monitoring
kubectl get servicemonitors -n monitoring
kubectl get podmonitors -n monitoring
kubectl get prometheusrules -n monitoring
kubectl get pods -n monitoring -o wide
~~~

Để kiểm CRD selector, labels và desired replicas, có thể dùng <code>kubectl describe</code> hoặc <code>kubectl get ... -o json</code> trên đúng **resource được phép**, nhưng cẩn trọng: command output có thể chứa topology, endpoints hoặc cấu hình nhạy cảm. **Không dump nội dung Kubernetes Secret** vào chat, logs, ticket.

Nếu cluster không có một loại CRD hoặc RBAC thiếu quyền xem, báo rõ hạn chế và phối hợp owner. Không tự mở rộng Kubernetes permissions chỉ vì cần đọc thông tin reload.

## 30. ConfigMap/Secret projection và <code>subPath</code>

Với Kubernetes volumes từ ConfigMap/Secret:

- Dữ liệu file mới được cập nhật **eventually**, không bảo đảm ngay tại thời điểm API object cập nhật.
- Volume mount thông thường thường nhận dữ liệu mới khi kubelet sync; ứng dụng còn cần **đọc lại file** hoặc reload.
- Mount một file qua <code>subPath</code> **không nhận cập nhật tự động** của projected ConfigMap/Secret theo Kubernetes docs; đây là nguyên nhân kinh điển khiến một Pod nhìn thấy version cũ.
- Một Pod/reloader gặp sự cố có thể không nạp secret mới dù object Secret đã đổi.
- Quyền truy cập file, UID/GID, TLS cert chain và token rotation có thể làm reload runtime thất bại sau khi content được phân phối.

Vì vậy:

~~~text
kubectl get configmap/secret cho thấy resourceVersion mới
    KHÔNG KÉO THEO
mọi Pod có mounted bytes mới
    KHÔNG KÉO THEO
mọi Prometheus process đã reload thành công.
~~~

Nếu một replica không update, kiểm mount type, Pod age/revisions, sidecar logs và **loaded config**; không coi một lần redeploy toàn bộ HA cùng lúc là lựa chọn mặc định.

## 31. Tách thay đổi ConfigMap/Secret với process reload

Có ba thời điểm:

~~~text
T1: ConfigMap/Secret resource được cập nhật (etcd/API).
T2: Pod volume/projection thực tế chứa bytes mới.
T3: Process Prometheus reload và dùng bytes mới.
~~~

Trong điều kiện bình thường <code>T1 ≤ T2 ≤ T3</code>, nhưng latency, lỗi reconcile hoặc hệ thống trigger thay đổi có thể khiến T2/T3 bị trì hoãn hoặc không xảy ra. Trong incident cần ghi **từng mốc theo replica** nếu có data.

Đối với mTLS/token rotation, thêm bước T4: **target/remote receiver đã chấp nhận identity mới**. Reload YAML hợp lệ và metrics reload success=1 không bảo đảm một bearer token hết hạn hoặc client certificate không được target tin.

## 32. Xây inventory tất cả replicas và shards trước khi bắt đầu

Với Prometheus Operator, một Prometheus resource có thể tạo nhiều StatefulSets khi bật sharding. Nếu có 2 shards × 2 replicas:

~~~text
cluster-a / monitoring
  shard-0
    prometheus-main-0          replica-0
    prometheus-main-1          replica-1
  shard-1
    prometheus-main-shard-1-0  replica-0
    prometheus-main-shard-1-1  replica-1
~~~

Tên Pod ở đây là **minh họa**, naming convention phụ thuộc Operator version/release. Đừng sinh tên bằng cách nối chuỗi mà không đọc inventory thật.

Một bảng nghiệm thu cần có:

| Cluster | Shard | Replica/Pod UID | Direct endpoint | Desired revision | Actual revision | Verdict |
|---|---|---|---|---|---|---|
| cluster-a | 0 | pod-A/UID-A | endpoint-A | abc1234 | pending | Pending |
| cluster-a | 0 | pod-B/UID-B | endpoint-B | abc1234 | pending | Pending |
| cluster-a | 1 | pod-C/UID-C | endpoint-C | abc1234 | pending | Pending |
| cluster-a | 1 | pod-D/UID-D | endpoint-D | abc1234 | pending | Pending |

**Không đồng nhất shard và replica:** shards scrape các tập targets khác nhau còn HA replicas của cùng shard thường scrape trùng tập targets. Kiểm behavior phải đối chiếu expected target set **theo shard**, không yêu cầu tất cả shards có cùng targets. Nhưng những replicas **cùng shard** phải chạy đúng revision và chính sách scrape/rules nhất quán.

## 33. Kiểm trực tiếp từng Pod bằng port-forward có kiểm soát

Đây là **ví dụ hướng dẫn**, không thực hiện trên production nếu thiếu quyền. Người vận hành đã lấy tên Pod từ inventory trước đó:

~~~bash
# TERMINAL 1 - direct tới Pod A (tunnel cục bộ).
kubectl -n monitoring port-forward \
  pod/prometheus-example-0 19090:9090

# TERMINAL 2 - direct tới Pod B (tunnel cục bộ khác).
kubectl -n monitoring port-forward \
  pod/prometheus-example-1 19091:9090
~~~

Sau khi cả hai tunnels hoạt động, ở Terminal thứ ba:

~~~bash
# READ-ONLY, mỗi port đại diện cho MỘT Pod cụ thể.
curl -fsS 'http://127.0.0.1:19090/api/v1/status/runtimeinfo'
curl -fsS 'http://127.0.0.1:19091/api/v1/status/runtimeinfo'

curl -fsS 'http://127.0.0.1:19090/api/v1/status/config'
curl -fsS 'http://127.0.0.1:19091/api/v1/status/config'

curl -fsS 'http://127.0.0.1:19090/api/v1/targets?state=active'
curl -fsS 'http://127.0.0.1:19091/api/v1/targets?state=active'
~~~

<code>kubectl port-forward</code> là thao tác tạo local tunnel và cần Kubernetes RBAC, nhưng không phải một lời gọi reload. Bảo vệ localhost port và phiên tunnel; không mở <code>--address 0.0.0.0</code> trừ khi có security approval. Khi Pod restart, tunnel có thể chết hoặc kết nối tới process mới; phải tái kiểm Pod UID/endpoint mapping, không tái sử dụng bảng kết quả cũ.

Không dùng <code>kubectl port-forward service/prometheus ...</code> để nghiệm thu **từng replica**: Service chọn một backend, không bảo đảm chuyển đều qua mỗi Pod.

## 34. Vì sao kiểm qua LoadBalancer hoặc global query là sai mục tiêu

Giả sử:

~~~text
LB prometheus.example.internal → A hoặc B
A loaded: abc1234
B loaded: old5678
~~~

Gọi liên tiếp <code>GET /api/v1/status/config</code> qua LB có thể ba lần đều đến A do sticky routing. Kết luận cả A/B giống nhau là **không có bằng chứng**.

Tương tự, global HA query layer có thể:

- Dedup hai replicas theo labels như <code>replica</code>.
- Chọn samples của A khi B scrape thiếu.
- Có query cache, nên hiển thị samples của trạng thái cũ một thời gian.
- Trộn dữ liệu từ nhiều shards/clusters không tương đương.

Để xác minh reload, **direct per process** là ưu tiên. Nếu policy không cho port-forward, dùng monitor/exporter đã được cấp quyền thu thập mỗi instance qua các endpoints riêng và chứng minh identity không bị dedup.

## 35. Bảng readback cho mỗi replica

Với target revision <code>abc1234</code>:

| Bằng chứng | Replica A | Replica B | Điều kiện |
|---|---|---|---|
| Process/Pod identity | UID-A | UID-B | Hai processes khác nhau |
| Desired revision | abc1234 | abc1234 | Cùng change |
| File revision/distributor | abc1234 | abc1234 | File đã đến đúng target |
| Reload successful (0/1) | 1 | 1 | Lần nạp gần nhất thành công |
| Successful timestamp | sau change | sau change | Có attempt mới thành công |
| Loaded scrape interval | 15s | 15s | API status/config khớp yêu cầu |
| Rule group mới | có | có | Rules API khớp expected |
| Target health | healthy | healthy | Sau vài scrape cycles |
| Last config errors | không | không | Logs/reloader metrics |
| Process startTime | không đổi | không đổi | Nếu chỉ reload, không restart |

Nếu B chưa PASS, trạng thái rollout là **PARTIAL**, không được đánh dấu COMPLETED. Quyết định tiếp tục hoặc rollback phụ thuộc risk policy; **không** vội reload tất cả cùng lúc để “làm đều” khi chưa biết vì sao B khác.

## 36. Query PromQL để giữ danh tính replica

Giả sử Monitor B độc lập scrape trực tiếp mỗi Prometheus replica, có labels:

~~~text
job="prometheus-replicas"
instance="10.0.0.11:9090", replica="a", shard="0"
instance="10.0.0.12:9090", replica="b", shard="0"
~~~

PromQL:

~~~promql
# Không sum/avg bỏ mất instance.
prometheus_config_last_reload_successful{
  job="prometheus-replicas"
}

# Latest successful reload per process.
prometheus_config_last_reload_success_timestamp_seconds{
  job="prometheus-replicas"
}

# Đếm các instances đang reporting (không bảo đảm expected inventory).
count by(shard) (
  prometheus_config_last_reload_successful{
    job="prometheus-replicas"
  }
)
~~~

Nếu <code>replica</code> và <code>shard</code> chỉ là **external labels** ở mỗi source, chúng có thể không tồn tại trên local self-scrape metrics. Monitor B cần tự gắn nhãn identity/target một cách ổn định. Tránh lấy số count từ global query đã dedup rồi so với số replicas mong muốn.

Khi số replicas kỳ vọng là N nhưng monitor chỉ thấy N−1, đó có thể là **một instance mất khỏi discovery**, không phải “mọi reload đều thành công” vì gauges đang còn đều bằng 1.

## 37. Alert khi reload failed và khi replica biến mất

Ví dụ cấu hình rule chạy trong **Monitor B độc lập**:

~~~yaml
groups:
  - name: prometheus-config-rollout-health
    interval: 30s
    rules:
      - alert: PrometheusConfigReloadFailed
        expr: |
          prometheus_config_last_reload_successful{
            job="prometheus-replicas"
          } == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Reload failed on {{ $labels.instance }}"

      - alert: PrometheusInstanceScrapeFailed
        expr: |
          up{job="prometheus-replicas"} == 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Cannot scrape Prometheus {{ $labels.instance }}"
~~~

**Hai cảnh báo này chưa đủ bắt mọi trường hợp**: khi instance mất khỏi discovery, cả <code>up</code> và reload gauge có thể trở thành stale. Dùng expected inventory/blackbox theo replica hoặc rules kiểm missing series với danh tính đã biết. Không tự động biến absence thành 0 để giữ chart xanh.

Thời gian <code>for: 2m</code> là minh họa, điều chỉnh theo evaluation interval và chính sách response. Nếu Prometheus instance bị down, alert chạy **trên chính instance đó** không đáng tin; hệ thống giám sát ngoài failure domain cần xử lý.

## 38. Drift detection cần expected revision ngoài Prometheus

Một bộ controller/GitOps có thể xuất một Gauge inventory:

~~~text
prometheus_deployment_revision_info{
  cluster="cluster-a",shard="0",replica="a",revision="abc1234"
} 1
~~~

Đây là **custom metric giả lập**, không phải metric chuẩn Prometheus. Nó mô tả *desired revision* và chỉ có ý nghĩa khi source GitOps được tin cậy.

Không có built-in metric phổ quát <code>prometheus_config_git_sha</code> do Prometheus tự sinh. Để so revisions thực tế có thể:

1. Controller lưu desired Git commit + checksum artifact.
2. Per-Pod reloader/distributor ghi checksum mounted file (không lộ file content).
3. Agent kiểm fields loaded config và attach identity; so với desired policy.
4. Dashboard/alert đánh dấu drift khi một process không matching.

Chỉ xem <code>prometheus_config_last_reload_successful=1</code> là **validation của lần reload**, không phải drift detector theo revision. Custom labels chứa Git SHA phải gắn vào ít series có mục đích rõ ràng, không gắn lên mọi application series gây churn.

## 39. Rollout canary từng replica có checkpoint rõ ràng

Ví dụ cụm 2 shards × 2 replicas, thứ tự được change owner phê duyệt:

| Pha | Action được phê duyệt | Gate trước khi tiếp tục |
|---|---|---|
| P0 | Freeze revision và kiểm all artifacts | promtool/config/tests PASS, baseline đầy đủ |
| P1 | Phân phối file/Secret tới một canary Pod | Revision đúng trong mount |
| P2 | Reload canary qua cơ chế được phép | Success metric 1, timestamp mới, API active config khớp |
| P3 | Quan sát canary | Targets/rules/samples/alerts và error metrics khỏe |
| P4 | Phân phối/reload replica tiếp cùng shard | Checks giống P2/P3, không drop HA coverage |
| P5 | Lần lượt các shards còn lại | Mỗi shard giữ đúng expected target set |
| P6 | Fleet-wide readback direct | 100% expected processes PASS; no drift |
| P7 | Hậu kiểm sau nhiều cycles | Không phát sinh errors, cardinality/performance ổn |
| P8 | Close change | Evidence, rollback route, owner, timestamps |

Đừng cố áp thứ tự này máy móc nếu Operator đã tự đồng bộ mọi Pods đồng thời; trong mô hình reconcile tự động, **canary** có thể là staging Prometheus CRD, một stack song song hoặc một group có blast radius hạn chế. Chọn blast-radius controls phù hợp triển khai thật, không giả vờ điều khiển từng Pod khi controller không hỗ trợ.

## 40. Điều kiện dừng triển khai và rollback

Dừng hoặc rollback theo change policy khi:

- Một replica báo <code>prometheus_config_last_reload_successful=0</code>.
- Active YAML chưa khớp revision/phạm vi mà rollout tuyên bố.
- Sai scrape URL, TLS config, labels hoặc dropped targets vượt expected change.
- Recording/alerting rule mới không xuất hiện/không evaluate/alert routing sai.
- Cardinality, scrape duration/failures, rule evaluation time hoặc remote write lag tăng bất thường.
- Cụm mất HA redundancy (nhiều replicas/shards simultaneously unreachable).
- Bằng chứng chỉ đến từ LB/global query, không xác định được replica identity.

Nếu blast radius nhỏ và rollback đã được duyệt, **ưu tiên trở về last-known-good source revision**, phân phối lại đúng target rồi reload/rollout theo cơ chế tương ứng. Đừng chỉ gửi lại <code>POST /-/reload</code> cho một file vẫn sai và kỳ vọng nó tự trở về phiên bản trước.

## 41. Bẫy “reload trả HTTP 200” và bằng chứng không đủ

| Kết quả nhìn thấy | Có thể vẫn sai ở đâu? |
|---|---|
| POST reload qua LB trả 200 | Chỉ một replica được gọi |
| HTTP reload 200 trên A | File của A vẫn là config cũ; reload cũ thành công |
| <code>last_reload_successful=1</code> trên B | Lần thành công gần nhất từ trước change |
| Timestamp mới trên B | Reload file cũ thành công |
| File YAML mới có trên B | Process chưa đọc file mới |
| Active config mới trên B | Rule file đang lỗi hoặc expected target bị drop |
| <code>up=1</code> | Exporter scrape OK nhưng metric bị metric relabel drop |
| Rules API có rule mới | Rule chưa có samples / eval errors |
| Grafana hiển thị data | Query từ replica khác hoặc đã dedup, cache |

**Kết luận:** thành công của một endpoint/metric là một **bằng chứng cục bộ**, không tự tạo ra chứng cứ tính nhất quán của toàn cụm.

## 42. Runbook xử lý reload không áp dụng hoặc áp dụng không đồng nhất

### Bước 1 — Khóa scope thay đổi

Ghi change ID, Git SHA, clusters/shards/replicas, loại config, file/rules paths, UTC time và rollback revision. **Không** tạo thêm thay đổi khác trong cùng cửa sổ khi chưa có nguyên nhân rõ.

### Bước 2 — Xác định failure domain

~~~text
Chỉ Prometheus A sai? → file/reloader/process A.
Toàn bộ một shard sai?  → generated config/selectors của shard.
Toàn cluster sai?      → GitOps/Operator/common Secret/validation.
Chỉ alerts sai?        → Rules API/for/Alertmanager integration.
Chỉ Grafana sai?       → datasource/dedup/cache/recorded labels.
~~~

### Bước 3 — Chứng minh direct identity

Lấy Pod UID/process identity và direct endpoint của từng process. Nếu chỉ có LB URL, trạng thái phải là **INSUFFICIENT_EVIDENCE**, chưa đủ xác minh fleet.

### Bước 4 — Đọc baseline và current status

~~~bash
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/runtimeinfo'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
~~~

Các APIs có thể tiết lộ topology. Chỉ trích fields phục vụ điều tra vào ticket; không paste YAML chứa endpoints/secrets lên kênh công khai.

### Bước 5 — Kiểm file/rules trên target

Chạy <code>promtool check config</code> và <code>check rules</code> trong sandbox hoặc môi trường được phép với **cùng Prometheus version** và path layout phù hợp. Kiểm <code>config.file</code>, permissions, symlink/mount, referenced Secret/rule files. CI xanh trên một file khác path không bảo đảm runtime nhìn thấy file mới.

### Bước 6 — Xem logs theo time window

Đối chiếu Prometheus logs (reload parse/rule/IO errors) và config-reloader sidecar/Operator reconciliation events. Logs của một replica không đại diện cho replica khác.

### Bước 7 — Nếu reload failed, không retry vô hạn

Phân loại lỗi YAML/schema, file missing, permission, TLS cert/key, invalid PromQL hoặc dependencies. Giữ last-known-good active config, sửa nguồn Git và validate lại trước khi retry có approval. Retry cùng bytes lỗi thường không giải quyết nguyên nhân.

### Bước 8 — Nếu success=1 nhưng active YAML cũ

Kiểm request có đến **đúng instance**, process đọc path <code>--config.file</code> nào, mounted files đã cập nhật chưa. So revision source/artifact và active YAML fields; timestamp success mới không đồng nghĩa revision mới.

### Bước 9 — Nếu active config mới nhưng behavior sai

Đọc Targets/Rules/Alertmanagers APIs; xác minh selectors, dropped targets, group health, remote delivery. Đây là lỗi correctness/downstream integration, không phải lý do để gửi thêm SIGHUP.

### Bước 10 — Quyết định canary tiếp tục hoặc rollback

Nếu blast radius vượt ngưỡng, quay về last-known-good revision qua cùng distributor/GitOps. Rollback từng replica cũng cần reload/readback như rollout; Git revert alone chưa chứng minh đã rollback runtime.

### Bước 11 — Theo dõi nhiều chu kỳ

Sau change, chờ đủ nhiều **scrape intervals, rule evaluations và rate windows**. Kiểm sample ingestion, alerts, dropped targets, remote queue. Một <code>up=1</code> tức thời chưa đủ.

### Bước 12 — Chốt change audit

~~~text
Desired revision: abc1234
Affected replicas: A,B,C,D
Loaded config match: A PASS, B PASS, C PASS, D PASS
Reload metrics/timestamp: verified per process
Targets/rules/alerts/remote: verified
No remaining reload errors
Rollback revision: old5678
Actual impact UTC: ...
Result: COMPLETED / ROLLED_BACK / PARTIAL / BLOCKED
~~~

## 43. Lỗi 1: YAML mới không hợp lệ, Prometheus giữ cấu hình cũ

Ví dụ một config:

~~~yaml
global:
  scrape_interval: definitely-not-a-duration
~~~

<code>promtool check config</code> phải phát hiện duration sai theo schema. Nếu thử reload trong sandbox, Prometheus thông thường từ chối config mới và giữ active config tốt trước đó (theo docs).

**Tín hiệu:**

- <code>prometheus_config_last_reload_successful=0</code> sau lần thất bại.
- <code>prometheus_config_last_reload_success_timestamp_seconds</code> vẫn là **lần thành công trước đó**.
- <code>/api/v1/status/config</code> vẫn có active YAML trước change.
- Logs ghi lỗi parser/schema/file paths, trong khi process có thể vẫn ready/query được.

**Ứng phó:** sửa YAML tại source, chạy promtool, phân phối bản hợp lệ, reload theo gate đã duyệt. Giữ active config cũ **không đồng nghĩa** Git tự rollback hoặc mounted file cũ đã được khôi phục.

## 44. Lỗi 2: reload thành công nhưng nhầm file/path

Giả sử:

~~~text
File mới:     /etc/prometheus/config/prometheus.yml
Flag process: --config.file=/etc/prometheus/prometheus.yml
~~~

Reload có thể **thành công** nhưng chỉ đọc file cũ mà process vẫn dùng. Kiểm:

1. Lấy <code>config.file</code> từ <code>/api/v1/status/flags</code>.
2. Xác nhận file mounted tại **path thực** trong filesystem namespace của process.
3. Đọc <code>/api/v1/status/config</code> và so active fields.
4. Nếu có symlink/atomic rename, kiểm reload xảy ra **sau** cập nhật.

**Giải pháp:** sửa path/distribution trong source, không chỉ tăng số lần reload. Nếu chính flag <code>--config.file</code> cần đổi, phải qua rollout/restart.

## 45. Lỗi 3: config-reloader sidecar bị kẹt

Triệu chứng:

~~~text
GitOps: Applied
ServiceMonitor/PrometheusRule: Updated
Generated Secret: May be updated
Prometheus A: loaded new config
Prometheus B: still old config
~~~

**Điều tra tách lớp:**

- Operator reconciliation và selector CRD.
- Revision projected volume/Secret tại Pod B, không in secret.
- config-reloader logs/metrics (nếu có).
- Reload success/timestamp và <code>/status/config</code> trực tiếp B.
- Targets/Rules API B.

Không sửa generated file thủ công vì Operator sẽ reconcile ghi đè. Nếu cần retry/rollout theo quy trình, giữ HA coverage; không restart cả hai replicas cùng lúc chỉ để sidecar “bắt kịp”.

## 46. Lỗi 4: thay command-line flag nhưng chỉ reload YAML

Nhóm muốn nâng retention 15d → 30d nhưng chỉ gửi yêu cầu reload cấu hình. Prometheus vẫn dùng retention cũ.

**Nguyên nhân:** storage retention flags là process invocation, không phải key có thể đổi bằng YAML reload. Tương tự, flag <code>--web.enable-lifecycle</code> không thể bật bằng cách thêm một trường vào <code>prometheus.yml</code>.

**Ứng phó:** phân loại change type ngay từ đầu, chỉnh manifest/service manager/Prometheus CRD đúng schema, kiểm capacity, backup/HA coverage và rolling restart/rollout có phê duyệt. Sau restart, đọc <code>/status/flags</code> cho giá trị mới, so <code>process_start_time_seconds</code> để xác nhận restart dự kiến.

## 47. Lỗi 5: reload thành công nhưng số targets giảm

Một relabel rule mới:

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    regex: observability
    action: keep
~~~

Nếu áp nhầm cho job của namespaces ứng dụng, targets <code>payments</code> hoặc <code>checkout</code> sẽ bị drop. Reload **thành công** về cú pháp nhưng coverage sai.

1. So expected target inventory với active/dropped targets từng replica/shard.
2. Kiểm discoveredLabels, source_labels và regex.
3. Kiểm <code>up</code> cho targets còn lại và **absence** của targets mong đợi.
4. Kiểm recording/alerting rule downstream No data/partial ratios.
5. Rollback relabel change nếu sai, xác nhận coverage trở lại.

Không dùng <code>sum(up)</code> toàn fleet làm bằng chứng duy nhất; 100 targets sau change có thể là **100 identities khác** trước change, chưa kể HA dedup.

## 48. Vì sao không restart đồng loạt để thay reload?

Prometheus local TSDB:

- Restart cần khởi động lại process, có thể phải replay WAL/Head.
- Trong khi down, nó không scrape hoặc evaluate rules.
- Khi HA replicas restart cùng lúc, không replica nào giữ continuity.
- Một rollback image/version có thể gặp khác biệt storage schema/compatibility.
- Kubernetes Pod mới đổi Pod UID và endpoint labels, cần làm lại identity mapping.

**Phương án đúng:** reload khi đổi YAML/rules được hỗ trợ; rolling restart khi đổi flags/binary/resources; xác minh HA coverage liên tục. Với Operator, kiểm StatefulSet strategy, PV behavior và controllers thay vì giả định mình có quyền điều khiển từng Pod độc lập.

## 49. Quy tắc an toàn khi bảo vệ HTTP lifecycle

Vì bật <code>--web.enable-lifecycle</code> cũng mở endpoint điều khiển tiến trình, cần:

- Không expose raw Prometheus HTTP API ra Internet.
- Giới hạn network ingress tới local loopback hoặc management network.
- Dùng TLS/auth ở reverse proxy hoặc cơ chế tương đương, phân quyền thực hiện reload riêng với read-only monitoring.
- Không gửi token qua URL query params hoặc in ra logs/CI artifacts.
- Audit ai reload instance nào, revision nào, lúc nào và kết quả gì.
- Nếu dùng SIGHUP thay HTTP, kiểm quyền truy cập PID/container tương đương.
- Bảo đảm quên một replica không bị che bởi LB, Service hay dedup.

**HTTP 200 từ endpoint quản trị không thay đổi nghĩa vụ kiểm tra hậu triển khai.** Nếu HTTP reload bị chặn vì lý do bảo mật, không nên nới quyền production chỉ để “dễ thao tác”; phối hợp giải pháp SIGHUP hoặc reloader đã được kiểm soát.

## 50. Lab A — Xây bảng readback per replica, hoàn toàn chỉ đọc

**Mục tiêu:** phát hiện một replica chưa áp dụng thay đổi mà không sửa cấu hình. Chuẩn bị hai endpoints đã được cấp quyền (ví dụ qua hai tunnels riêng):

~~~text
Replica A direct: http://127.0.0.1:19090
Replica B direct: http://127.0.0.1:19091
Change desired: scrape_interval payments-api 15s
~~~

### Bước 1 — Ghi danh tính

~~~bash
# READ-ONLY trên chính mỗi direct endpoint.
curl -fsS 'http://127.0.0.1:19090/api/v1/status/buildinfo'
curl -fsS 'http://127.0.0.1:19091/api/v1/status/buildinfo'

curl -fsS 'http://127.0.0.1:19090/api/v1/status/runtimeinfo'
curl -fsS 'http://127.0.0.1:19091/api/v1/status/runtimeinfo'
~~~

### Bước 2 — Đọc active config và Targets

~~~bash
curl -fsS 'http://127.0.0.1:19090/api/v1/status/config'
curl -fsS 'http://127.0.0.1:19091/api/v1/status/config'

curl -fsS 'http://127.0.0.1:19090/api/v1/targets?state=active'
curl -fsS 'http://127.0.0.1:19091/api/v1/targets?state=active'
~~~

### Bước 3 — Điền bảng

| Evidence | A | B |
|---|---|---|
| Pod/process identity | ... | ... |
| Active job interval | ... | ... |
| Reload success | ... | ... |
| Last success timestamp UTC | ... | ... |
| Active targets match expected | ... | ... |
| Rule groups match expected | ... | ... |
| Conclusion | PASS/PARTIAL | PASS/PARTIAL |

**PASS lab A:** trả lời được “replica nào đang dùng cấu hình mới?” dựa trên loaded config/behavior chứ không chỉ HTTP response, và không che B nếu A đã PASS.

## 51. Lab B — Validator có bắt file sai trước reload không?

**Mục tiêu:** phân biệt check cú pháp với check dependencies trong một thư mục **sandbox riêng của người học**.

Tệp YAML giả lập hợp lệ:

~~~yaml
global:
  scrape_interval: 30s
scrape_configs:
  - job_name: lab-prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]
~~~

Tệp lỗi:

~~~yaml
global:
  scrape_interval: invalid-duration
scrape_configs:
  - job_name: lab-prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]
~~~

### Thực hành

~~~bash
# Chỉ chạy trên file sandbox đã tự tạo.
promtool --version
promtool check config prometheus-good.yml
promtool check config prometheus-bad.yml
~~~

Expected: good PASS; bad FAIL vì duration không hợp lệ. Sau đó tạo config tham chiếu một file rules không tồn tại; so:

~~~bash
promtool check config prometheus-with-missing-rules.yml
promtool check config --syntax-only prometheus-with-missing-rules.yml
~~~

<code>--syntax-only</code> có thể PASS cho trường hợp rule file referenced missing vì bỏ qua kiểm referenced file; <code>check config</code> đầy đủ phải phát hiện lỗi phù hợp. Không dùng kết quả syntax-only làm cổng duy nhất trước production.

**PASS lab B:** giải thích tại sao validate **đúng layout referenced files** và version mới cần cho điều kiện rollback an toàn.

## 52. Lab C — Canary reload trong một Prometheus sandbox

**Điều kiện bắt buộc:** Prometheus sandbox do người học quản lý, không truy cập production và đã bật lifecycle endpoint ở loopback hoặc có quyền gửi SIGHUP an toàn. Nếu không có sandbox, làm bài **trên giấy**, không tự tạo Prometheus instance ở môi trường người dùng chưa được phép.

### Pha 1 — Baseline

~~~bash
# READ-ONLY.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/runtimeinfo'
curl -fsS 'http://127.0.0.1:9090/metrics'
~~~

Ghi interval 30s, timestamp reload và startTime.

### Pha 2 — Chuẩn bị và validate

Đổi config sandbox có job <code>lab-prometheus</code> từ <code>30s</code> sang <code>15s</code>. Chạy:

~~~bash
promtool check config prometheus-sandbox.yml
~~~

### Pha 3 — Reload có phê duyệt trong sandbox

~~~bash
# STATE-CHANGING, CHỈ SANDBOX VÀ SAU KHI VALIDATION PASS.
curl -fsS --request POST 'http://127.0.0.1:9090/-/reload'
~~~

Nếu chưa bật lifecycle từ khi start, endpoint sẽ không cho reload; không tự expose endpoint lên public network. Có thể dùng SIGHUP đúng PID theo policy.

### Pha 4 — Đối chiếu ba lớp

1. Reload metric success = 1 và successful timestamp đã tiến so với baseline.
2. <code>/api/v1/status/config</code> có job interval 15s.
3. Targets API cho job lab có scrapeInterval 15s, sau vài cycles không xuất hiện scrape errors bất thường.
4. <code>startTime</code> không thay đổi nếu chỉ reload và không có restart ngoài ý muốn.

**PASS lab C:** có bằng chứng từ cả loaded config và behavior, không kết luận thành công chỉ từ response <code>POST</code>.

## 53. Lab D — Nhận biết drift ở Operator với dữ kiện giả định

Cho inventory:

~~~text
GitOps revision: abc1234
Prometheus CRD: applied
Config Secret generation: latest
Pod A volume content: abc1234
Pod B volume content: old5678
Pod A reload successful timestamp: after deployment
Pod B reload successful timestamp: before deployment
Pod A Targets: 15s
Pod B Targets: 30s
~~~

### Hỏi

1. Change đã hoàn tất chưa?
2. Nên gửi <code>POST</code> qua Service hay kiểm Pod B trước?
3. Điều gì chứng minh Pod B chưa nhận bytes mới?
4. Những nguồn logs/events nào nên xem?
5. Nếu Pod B dùng ConfigMap <code>subPath</code> thì update sẽ xảy ra tự động chứ?

### Đáp án

1. **PARTIAL**, chưa hoàn tất.
2. Kiểm direct Pod B, volume projection/reloader. Reload qua Service có thể chỉ đến A.
3. Mounted content vẫn old5678, nên dù reload B cũng có thể nạp file cũ.
4. Operator reconciliation, Pod/Kubelet volume projection, config-reloader sidecar, Prometheus logs.
5. <code>subPath</code> không nhận projected updates tự động như mount bình thường; cần đổi cơ chế distribution/rollout theo policy.

**PASS lab D:** giải thích đúng ranh giới CRD → mounted files → reload → active config mà không sửa production resource.

## 54. Lab E — Xác minh một rule và target mới trên từng instance

Giả sử change thêm:

~~~yaml
scrape_configs:
  - job_name: inventory-api
    scrape_interval: 30s
    static_configs:
      - targets: ["inventory.example.internal:9100"]
~~~

và recording rule giả lập:

~~~yaml
groups:
  - name: inventory-slis
    interval: 1m
    rules:
      - record: service:inventory_up:sum
        expr: sum(up{job="inventory-api"})
~~~

### Yêu cầu kiểm

~~~bash
# READ-ONLY, chạy trên từng replica direct endpoint.
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=record'
~~~

~~~promql
up{job="inventory-api"}
service:inventory_up:sum
~~~

Kiểm active config chứa job và <code>rule_files</code> tương ứng, Targets API có chính xác target kỳ vọng, Rules API có rule, evaluation health đúng và samples có mặt **sau đủ thời gian**. Nếu trước đó chưa có data, không yêu cầu rule sinh lịch sử.

**PASS lab E:** đủ bằng chứng riêng trên **mỗi replica** cho config, target và rule. Không lấy một replica có rule làm đại diện toàn fleet.

## 55. Lab F — Rollback decision drill không làm gián đoạn hệ thống

**Bài tập tabletop**, không thực hiện thao tác restart/rollout thật. Dữ liệu giả lập:

~~~text
Revision mới abc1234:
  A active config new, healthy
  B active config new, target scrape error
  C active config old, healthy
  D active config old, healthy
SLO error budget remaining: low
Rollback revision old5678: already validated
~~~

### Lập phương án

1. Đánh dấu rollout là **PARTIAL/UNHEALTHY**, ngừng mở rộng change.
2. Kiểm B <code>lastError</code> để phân biệt TLS/auth vs port/path/label drop.
3. Quyết định rollback theo mức ảnh hưởng được phê duyệt; tránh reboot tất cả processes.
4. Phân phối old5678 tới A/B theo cơ chế GitOps/Distributor đúng quyền.
5. Reload/rollout A/B theo canary gates, xác minh loaded old config và targets healthy.
6. Kiểm C/D đã chạy old5678 thực sự, không chỉ dựa vào trạng thái success=1.
7. Chốt evidence rõ change không hoàn tất và nguyên nhân cần fix trước lần thử sau.

**PASS lab F:** phân biệt rollback source, rollback distribution, runtime reload và readback; không coi “đã git revert” là đã rollback production.

## 56. Case study A — Reload qua Load Balancer chỉ cập nhật một replica

Cụm HA có hai Prometheus Servers A/B cùng shard. Một script CI gọi:

~~~bash
# Minh họa anti-pattern, KHÔNG KHUYẾN NGHỊ CHẠY:
# curl -X POST https://prometheus-lb.example.internal/-/reload
~~~

Script nhận HTTP 200 và change ticket đóng. A thực tế vừa nạp rule mới, B vẫn dùng bản cũ vì LB route request tới A.

~~~text
A: reload_successful=1, last_success=11:02:10, new rule present
B: reload_successful=1, last_success=09:55:00, new rule absent
LB: 200 response at 11:02:11
~~~

**Nguyên nhân:** nhầm endpoint của **một dịch vụ được cân bằng tải** với endpoint của **toàn bộ tiến trình**. Một LB không mặc định fan-out một POST đến mọi backend.

### Bằng chứng và khắc phục

1. Khóa inventory A/B và direct endpoint mapping.
2. Đọc <code>status/config</code>, reload metrics và Rules API từ từng instance.
3. So B file revision và loaded config; xác định B chưa reload hoặc chưa nhận file.
4. Khi có approval, thực hiện reload B đúng path/target qua cơ chế quản lý, kiểm data/rules.
5. Thêm gate vào CI: **100% expected replicas** có revision/behavior mới, không chỉ một request success.

**Bài học:** HA dedup làm dữ liệu nhìn tốt hơn nhưng cũng có thể **che cấu hình phân kỳ**; cần một control-plane inventory riêng.

## 57. Case study B — Secret cập nhật nhưng một Pod vẫn dùng cấu hình cũ

Một nhóm cấu hình tự quản lý Prometheus mounts:

~~~yaml
volumeMounts:
  - name: prometheus-config
    mountPath: /etc/prometheus/prometheus.yml
    subPath: prometheus.yml
~~~

Sau khi ConfigMap được cập nhật, một Pod đã được restart thủ công thấy file mới, Pod còn lại không. Cả hai replicas vẫn healthy nhưng một replica không có scrape job mới.

**Nguyên nhân có thể:** file mount qua <code>subPath</code> không tự nhận cập nhật ConfigMap/Secret projected volume, cộng với rollout/reloader không nhất quán.

### Điều tra

- Confirm Pod spec/mount mode và age/revisions của **từng** Pod.
- Đối chiếu resourceVersion của ConfigMap với **mounted bytes** (không in secrets).
- Kiểm Prometheus loaded YAML qua <code>/status/config</code>.
- Kiểm có config-reloader hay không và sidecar có nhìn đúng path không.
- Sửa distribution/mount strategy trong source-of-truth và rollout tuần tự theo owner.

**Bài học:** Kubernetes API object đổi không có nghĩa bytes trong mọi Pod đổi; ngay cả khi bytes đổi, process vẫn cần **reload**.

## 58. Case study C — Recording rule mới không xuất hiện dù PrometheusRule đã được apply

Prometheus Operator có một <code>PrometheusRule</code> resource mới trong namespace <code>apps</code>, nhưng Prometheus CRD chỉ chọn rules từ namespace <code>monitoring</code> hoặc thiếu labels cần thiết.

~~~text
kubectl apply: success
PrometheusRule API object: exists
Prometheus Operator selection: not matched
Generated rules: missing
Prometheus /api/v1/rules: missing
~~~

Người vận hành gửi thêm <code>POST /-/reload</code> nhiều lần nhưng rule vẫn vắng.

**Nguyên nhân:** rule không nằm trong **generated configuration**, nên reload một file không có rule đó không thể tạo rule mới. Cần đối chiếu Prometheus CRD <code>ruleSelector</code>/<code>ruleNamespaceSelector</code>, namespace labels, object labels và Operator reconcile.

**Cách xử lý:** sửa selector/labels theo GitOps, xác minh Operator sinh file rules mới, sidecar reload, rồi kiểm Rules API **từng replica**. Sau đó kiểm expression output với đủ input samples và evaluation intervals. Đừng chỉ dựa vào trạng thái <code>kubectl apply</code>.

## 59. Case study D — Remote write endpoint đổi hợp lệ nhưng backlog tăng

Một thay đổi chuyển remote receiver từ cluster X sang cluster Y. Reload thành công trên tất cả Prometheus replicas và active config chứa URL mới. Tuy nhiên, endpoint Y đòi token audience khác hoặc có quota rate limit:

~~~text
Reload success: 1 on all replicas
Remote write HTTP: 401 / 429
Queue pending: rising
Remote query: recent samples missing
Local scraping: up=1
~~~

**Nguyên nhân:** config reload chỉ xác minh Prometheus đã chấp nhận cấu hình, không chứng minh **downstream receiver chấp nhận data**. Một receiver rejecting authentication hoặc throttling là lỗi của đường remote-write delivery.

**Điều tra:** metrics/logs remote write client theo version, last error/status, token scope/expiry, queue parameters, receiver health và canary series end-to-end. Nếu không thể đạt SLO, rollback remote endpoint/credentials theo plan, chú ý không gửi duplicate samples hoặc tạo gap trong lúc chuyển tiếp.

## 60. Case study E — Thay scrape interval nhưng cardinality/disk pressure tăng

Một nhóm giảm scrape interval từ 60s xuống 15s cho các jobs lớn. Reload toàn bộ replicas thành công:

~~~text
Targets healthy: true
Scrape interval: 15s
Sample ingest rate: khoảng 4 lần trước (nếu số series ổn định)
WAL/TSDB writes: tăng
CPU/query/remote write pressure: tăng
~~~

Thay đổi là **đúng về cú pháp và reload**, nhưng tác động năng lực hệ thống chưa được kiểm trong review. Nếu xuất hiện scrape timeouts, rule missed iterations hoặc WAL/remote backlog, change có thể cần rollback hoặc mở rộng capacity.

**Bài học:** nghiệm thu reload phải kiểm **vận hành sau thay đổi**, đặc biệt sample rate/cardinality/retention/IO và remote receiver bandwidth, không chỉ healthy endpoint.

## 61. Case study F — HTTP reload bị 403 nhưng tự động restart cả HA

Một pipeline không được phép gọi <code>/-/reload</code> qua ingress và nhận HTTP 403. Thay vì kiểm security policy và cách reloader đã thiết kế, đội vận hành restart đồng loạt cả hai replicas.

Hệ quả có thể:

- Không còn Prometheus server sẵn sàng query/scrape khi cả hai khởi động lại.
- WAL replay gây startup delay, tạm mất rule evaluations.
- Canaries/monitoring alert có thể im lặng trong thời gian downtime.
- Cấu hình mới vẫn có thể **chưa được phân phối**, nên restart lại đọc file cũ.

**Cách xử lý:** HTTP 403/404/405 phải được phân loại là vấn đề endpoint lifecycle/auth/route trước. Xác định process có hỗ trợ reload qua SIGHUP hoặc sidecar nội bộ không, kiểm file distribution và change approval. Chỉ rolling restart có gate khi change thực sự thuộc loại restart-required và HA coverage được đảm bảo.

**Bài học:** không hạ security hoặc làm mất HA continuity để thay một thao tác reload vốn có thể được điều phối an toàn.

## 62. Câu hỏi tự đánh giá (40 câu) có đáp án

**1. Reload Prometheus dùng những cơ chế chính nào?**

**Đáp án:** gửi <code>SIGHUP</code> đến đúng Prometheus process hoặc gọi HTTP <code>POST/PUT /-/reload</code> khi <code>--web.enable-lifecycle</code> đã được bật.

**2. HTTP reload endpoint mặc định có được bật không?**

**Đáp án:** không. Lifecycle HTTP API bị vô hiệu theo mặc định và phải được bật từ lúc process khởi động.

**3. Reload qua load balancer có cập nhật toàn bộ replicas không?**

**Đáp án:** không mặc định. Request thường chỉ được route đến một backend; cần fan-out có kiểm soát hoặc reloader của từng process.

**4. Lý do phải xác minh từng replica sau reload?**

**Đáp án:** các replicas có file mounts, reloader attempts, active configs và errors khác nhau; HA dedup/LB có thể che replica cũ.

**5. Bốn mức cần kiểm sau change là gì?**

**Đáp án:** desired Git revision → distributed file revision → loaded active config → observed targets/rules/alerts/data behavior.

**6. <code>promtool check config</code> có chứng minh Prometheus đã reload không?**

**Đáp án:** không. Nó kiểm cấu hình như một artifact, không xác nhận process runtime đã dùng.

**7. <code>--syntax-only</code> của promtool bỏ qua điều gì?**

**Đáp án:** bỏ qua kiểm referenced files và nội dung liên quan, nên không đủ chứng minh rule files/Secret paths tồn tại ở runtime.

**8. Khi có alerting rule mới, cần thêm test nào?**

**Đáp án:** <code>promtool check rules</code>, <code>promtool test rules</code> cho logic/labels, và kiểm Rules API/evaluation health sau triển khai.

**9. Nếu file mới invalid, Prometheus thường làm gì khi reload?**

**Đáp án:** từ chối cấu hình mới và tiếp tục dùng cấu hình hợp lệ trước đó; phải kiểm loaded config/errors để xác nhận thực tế.

**10. <code>prometheus_config_last_reload_successful</code> bằng 1 có chứng minh revision mới đã nạp không?**

**Đáp án:** không. Nó chỉ mô tả kết quả lần config load/reload gần nhất trên process, có thể là trước change hoặc reload file cũ.

**11. <code>prometheus_config_last_reload_success_timestamp_seconds</code> lưu thời điểm nào?**

**Đáp án:** Unix timestamp của **lần thành công gần nhất**, không phải thời điểm lần reload thất bại gần nhất.

**12. Một timestamp reload mới có chứng minh source revision đúng không?**

**Đáp án:** không. Process có thể reload thành công **file cũ**. Cần readback active fields và revision distribution.

**13. API nào cho YAML đang nạp?**

**Đáp án:** <code>GET /api/v1/status/config</code>, trả YAML serialized ở <code>data.yaml</code> theo version.

**14. Vì sao checksum raw file có thể khác checksum YAML API?**

**Đáp án:** Prometheus parse/dump YAML có thể bỏ comments, dùng định dạng/defaults khác. So fields có ý nghĩa hoặc canonicalization tương thích version.

**15. API nào đọc startup flags của process?**

**Đáp án:** <code>GET /api/v1/status/flags</code>; dùng để xác nhận <code>config.file</code> và các flag restart-required.

**16. <code>GET /api/v1/status/runtimeinfo</code> hữu ích gì?**

**Đáp án:** khi fields có mặt, cung cấp reloadConfigSuccess, lastConfigTime, startTime và runtime metadata; response schema có thể đổi theo release.

**17. Một config mới thay <code>--storage.tsdb.path</code> bằng reload YAML được không?**

**Đáp án:** không. Đây là flag process, cần thay invocation và triển khai/khởi động lại có quản lý.

**18. Đổi <code>--web.enable-lifecycle</code> bằng reload YAML được không?**

**Đáp án:** không. Phải được bật từ khi process start; có ảnh hưởng security.

**19. Vì sao không nên expose <code>/-/reload</code> công khai?**

**Đáp án:** là management endpoint thay đổi runtime config; cùng lifecycle flag còn liên quan endpoint shutdown, cần network restriction/auth/audit.

**20. Reload YAML có tự backfill metric cho thời gian trước khi recording rule xuất hiện không?**

**Đáp án:** không. Recording rules tạo samples từ những lần evaluation sau khi được nạp, trừ khi có workflow backfill riêng được phép.

**21. Thay <code>scrape_interval</code> cần kiểm gì sau reload?**

**Đáp án:** active config, Targets API <code>scrapeInterval</code>, target health và sample rate/scrape duration sau vài chu kỳ.

**22. Nếu Targets API có job mới nhưng dữ liệu ứng dụng vắng, nghĩ tới gì?**

**Đáp án:** exporter metric name/labels, metric relabel/drop, scrape failure, sample window và <code>honor_labels</code> conflicts.

**23. Một target <code>up=1</code> có chứng minh toàn bộ metric không bị drop không?**

**Đáp án:** không; metric relabeling có thể loại application metrics trong khi <code>up</code> vẫn có.

**24. API nào xem recording/alerting rules đã nạp?**

**Đáp án:** <code>GET /api/v1/rules?type=record</code> hoặc <code>?type=alert</code> theo version.

**25. Vì sao Rules API có rule nhưng output metric chưa có?**

**Đáp án:** chưa đến lượt evaluate, expression empty, rate window thiếu samples, rule errors hoặc output labels khác selector.

**26. API nào kiểm Alertmanagers mà Prometheus đã discover?**

**Đáp án:** <code>GET /api/v1/alertmanagers</code>; cần phân biệt active/dropped và kiểm delivery thực.

**27. Reload Prometheus có tự reload config của Alertmanager process không?**

**Đáp án:** không. Đây là một dịch vụ có config lifecycle riêng.

**28. Remote write receiver trả 401 sau reload có nghĩa YAML parse lỗi không?**

**Đáp án:** không. Cấu hình có thể đã nạp hợp lệ, nhưng remote receiver từ chối auth; phải kiểm delivery/queue riêng.

**29. File-SD target file đổi có bắt buộc reload mọi YAML không?**

**Đáp án:** không trong các cấu hình file-SD có watcher/refresh hoạt động; nhưng thay job/file pattern trong prometheus.yml cần reload.

**30. Operator chọn ServiceMonitors và PrometheusRules bằng gì?**

**Đáp án:** label/namespace selectors trong Prometheus CRD, theo schema của Operator release.

**31. config-reloader sidecar làm gì?**

**Đáp án:** theo dõi generated config/rule files trong Pod và trigger reload khi cần; controller/operator vẫn chịu trách nhiệm generate/distribute.

**32. <code>kubectl apply</code> thành công có chứng minh rule đã nạp không?**

**Đáp án:** không. CRD có thể không được selector chọn, generated file chưa đổi hoặc sidecar/reload thất bại.

**33. Một mounted ConfigMap bằng <code>subPath</code> có tự nhận update không?**

**Đáp án:** không theo cơ chế projected update thông thường; đây là lý do cần kiểm mount/update strategy.

**34. Vì sao phải phân biệt resourceVersion của Secret và mounted bytes?**

**Đáp án:** cập nhật Kubernetes API object không bảo đảm mọi Pod đã nhận file data mới và process đã reload.

**35. Kiểm qua Kubernetes Service thay vì Pod direct có chứng minh hết replicas không?**

**Đáp án:** không. Service có thể route tới một backend; dùng direct Pod identity hoặc monitor bảo toàn nhãn replica.

**36. Shard và HA replica có khác nhau không?**

**Đáp án:** có. Shards thường phân chia targets; HA replicas cùng shard thường scrape cùng tập. Verification so coverage phải theo shard.

**37. Vì sao <code>up</code> qua Thanos Query có thể che một replica lỗi?**

**Đáp án:** lớp HA dedup có thể chọn dữ liệu replica còn khỏe, không phản ánh health của từng process.

**38. Một Git revert có đồng nghĩa runtime đã rollback không?**

**Đáp án:** không. Phải phân phối lại bytes, reload/rollout, đọc active config và kiểm behavior trên từng target.

**39. Khi Prometheus reload failed, có nên restart cả hai HA replicas cùng lúc không?**

**Đáp án:** không mặc định. Giữ continuity, kiểm nguyên nhân và dùng canary/rolling procedure; restart có thể gây WAL replay và scrape gaps.

**40. Điều kiện nghiệm thu change sau cùng là gì?**

**Đáp án:** 100% expected processes xác nhận đúng source/distributed revision, reload status và active config, đồng thời targets/rules/alerting/remote delivery khỏe sau đủ cycles; có rollback/evidence/owner.

## 63. Checklist nghiệm thu thay đổi cấu hình Prometheus

| Giai đoạn | Kiểm tra | Tiêu chí PASS |
|---|---|---|
| **Preflight** | Change ID, Git SHA và owner | Có revision đã duyệt |
| Preflight | Scope clusters/namespaces | Xác định đúng blast radius |
| Preflight | Inventory shards và replicas | Có đủ Pod UID/process identity |
| Preflight | Direct endpoint per process | Không chỉ LoadBalancer |
| Preflight | Prometheus/promtool version | Validator tương thích runtime |
| Preflight | Baseline reload/config/targets/rules | Có bằng chứng trước change |
| **Validation** | promtool check config/rules | PASS với file layout thích hợp |
| Validation | promtool test rules | Có expected outputs khi đổi SLO/alerts |
| Validation | Referenced files/Secrets | Kiểm thực, không chỉ --syntax-only |
| Validation | Lifecycle security | Không expose API quản trị công khai |
| Validation | Canary/rollback | Last-known-good revision đã rõ |
| **Distribution** | File revision per host/Pod | Đúng desired artifact |
| Distribution | Rule files, Secret refs | Được mount và đọc được |
| Distribution | ConfigMap/Secret projection | Không bị subPath chặn update |
| Distribution | Operator CRD selectors | Generated config thực sự có change |
| **Reload** | SIGHUP đúng PID hoặc HTTP direct | Không gửi qua LB |
| Reload | Reload success per process | Bằng 1 sau attempt đúng |
| Reload | Successful timestamp per process | Sau mốc change và khác baseline |
| Reload | /api/v1/status/config | Active fields đúng revision |
| Reload | /api/v1/status/flags | Không nhầm flags với YAML |
| Reload | Process startTime | Không restart ngoài dự kiến |
| **Functional** | Targets API | Target identities/labels/intervals đúng |
| Functional | Scrape và samples | Không có errors, data đúng |
| Functional | Rules API | Group/query/health đúng |
| Functional | Recording/alerting | Có output và routing sau đủ cycles |
| Functional | Alertmanagers API | Active endpoints đúng |
| Functional | Remote write nếu liên quan | Delivery/queue/receiver khỏe |
| Functional | Cardinality và TSDB pressure | Không vượt giới hạn đã dự kiến |
| **Fleet** | 100% expected instances có readback | Không bỏ qua Pod down/stale |
| Fleet | Target sets theo từng shard | Không nhầm shard với replica |
| Fleet | HA replicas cùng shard đồng nhất | Không có revision drift |
| Fleet | External monitoring | Không bị HA dedup che lỗi |
| **Rollback** | Trigger/owner và old revision | Đã kiểm và có phê duyệt |
| Rollback | Distribution, reload, readback | Không chỉ Git revert |
| Rollback | Behavior sau rollback | Targets/rules/alerts khôi phục |
| **Audit** | Timeline UTC per process | Tái dựng được change |
| Audit | Secret hygiene | Không lộ credentials trong logs/ticket |
| Audit | Final status | COMPLETED/PARTIAL/BLOCKED/ROLLED_BACK |

**Điều kiện dừng:** nếu một process nằm trong expected inventory nhưng không có bằng chứng revision đang dùng, trạng thái là **PENDING/INSUFFICIENT_EVIDENCE**. Không suy nó đã hoàn thành từ các replicas còn lại.

## 64. Tài liệu tham khảo chính thức và lưu ý phiên bản

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): YAML, CLI flags, SIGHUP, reload endpoint và xử lý cấu hình không hợp lệ.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): health, readiness, POST/PUT /-/reload và /-/quit với --web.enable-lifecycle.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): /status/config, /status/flags, /status/runtimeinfo, /targets, /rules, /alertmanagers.
- [Prometheus — promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): check config/rules, --syntax-only, unit testing.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): nạp rules và reload.
- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): kiểm labels, values, firing behavior trong CI.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/): rủi ro lifecycle/HTTP management APIs.
- [Prometheus — Source: config reload metrics](https://github.com/prometheus/prometheus/blob/main/cmd/prometheus/main.go): tên chính xác của reload-success Gauge và timestamp Gauge.
- [Prometheus Operator — API reference](https://prometheus-operator.dev/docs/api-reference/api/): Prometheus CRD, shards/replicas, ServiceMonitor/PodMonitor/PrometheusRule selectors và config-reloader.
- [Prometheus Operator — ConfigReloaderSidecarErrors runbook](https://runbooks.prometheus-operator.dev/runbooks/prometheus-operator/configreloadersidecarerrors/): xử lý stale/failed config reload.
- [Kubernetes — ConfigMap volume usage](https://kubernetes.io/docs/tasks/configure-pod-container/configure-pod-configmap/): volume projection và cập nhật khi có subPath.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): quyền, mounted Secret updates, lifecycle.
- [Kubernetes — kubectl port-forward](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_port-forward/): direct tunneling tới Pod.
- [Kubernetes — StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): Pod identity và rollout.

**Lưu ý phiên bản:** đối chiếu docs với release thực; các fields của runtimeinfo, promtool flags, Operator CRDs và sidecar behavior có thể khác. Những tên Pod, domain example.internal, Git SHA abc1234/old5678, sample values và timestamps trong bài là fixtures. Không có credential thật và không có lệnh reload/restart lên production nào được thực thi khi viết.

## 65. Kết luận

Reload Prometheus là **thao tác trên một tiến trình cụ thể**, không phải cam kết rằng toàn cụm HA đã đồng nhất. Có thể dùng SIGHUP hoặc HTTP /-/reload với lifecycle được bật cho cấu hình YAML và rule files; những thay đổi ở command-line flags/binary/Pod spec vẫn phải đi qua process rollout/restart thích hợp. Một cấu hình invalid có thể bị từ chối trong khi process tiếp tục dùng active config hợp lệ cũ.

Nghiệm thu phải bám bốn lớp: **Git revision mong muốn → file thực được phân phối → active config trong process → behavior quan sát được**. Trước thay đổi cần promtool và rule tests. Sau thay đổi, kiểm từng process bằng prometheus_config_last_reload_successful, prometheus_config_last_reload_success_timestamp_seconds, /api/v1/status/runtimeinfo và /api/v1/status/config; cuối cùng xác minh Targets, Rules, Alertmanagers, labels, samples và remote write delivery. Reload success=1 hoặc HTTP 200 chưa đủ chứng minh desired revision đã áp dụng.

Với nhiều replicas/shards, phải có **inventory và direct readback per process**; Service/LB hoặc global HA dedup không thay bằng chứng này. Với Operator, theo dõi chuỗi **CRD selector → generated config/Secret → volume projection → config-reloader → active process**, tránh sửa generated YAML thủ công. Nếu chỉ một Pod không cập nhật, rollout vẫn là **PARTIAL**, cần dừng mở rộng hoặc rollback dựa trên last-known-good revision đã được phê duyệt.

Change chỉ thực sự **COMPLETED** khi mọi expected instance đã nạp đúng revision, hành vi scrape/rule/alerting/remote đúng sau đủ cycles, không còn lỗi mới, và có audit evidence cùng rollback plan rõ ràng. Đó là khác biệt giữa “đã gửi lệnh reload” và “đã vận hành thay đổi thành công”.
