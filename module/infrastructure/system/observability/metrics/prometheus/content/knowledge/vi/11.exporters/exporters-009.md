# Pushgateway cho một số tác vụ ngắn hạn và trách nhiệm dọn dữ liệu đã kết thúc

## 1. Mục tiêu bài học và vấn đề cần giải quyết

Prometheus thường **chủ động scrape** endpoint HTTP `/metrics` của ứng dụng hoặc exporter theo chu kỳ. Mô hình này phù hợp với service chạy liên tục: khi một instance biến mất, Prometheus không còn nhận mẫu mới từ instance đó; khi scrape thất bại, chỉ số `up` giúp nhận ra vấn đề.

Một tác vụ batch ngắn hạn lại khác. Ví dụ một job đối soát hóa đơn chạy trong 4 giây mỗi đêm, trong khi Prometheus scrape mỗi 30 giây. Job có thể bắt đầu và kết thúc giữa hai lần scrape, khiến dữ liệu về lần chạy đó không bao giờ được thu thập. **Pushgateway** là dịch vụ trung gian để job gửi kết quả tới một endpoint tồn tại đủ lâu cho Prometheus scrape.

Điểm khó nhất nằm ở vòng đời dữ liệu: **Pushgateway không tự quên metrics khi job đã hoàn thành**, cũng không tự xóa nhóm metrics do không nhận push mới. Nếu nhóm cũ còn tồn tại, Prometheus tiếp tục scrape chúng như dữ liệu hiện thời mặc dù giá trị đại diện cho lần chạy trước. Vì vậy người thiết kế job phải quyết định **nhóm nào được giữ để biểu diễn kết quả gần nhất, và nhóm nào phải xóa khi không còn hợp lệ**.

Bài thuộc chương **Exporter** của module `OBSERVABILITY_METRICS_PROMETHEUS`, tiếp nối việc vận hành thu thập metrics dạng chuỗi thời gian, scrape, discovery, relabeling, PromQL, thiết kế nhãn, recording/alerting rules, TSDB, Grafana và xử lý cardinality/hiệu năng.

Sau bài học, bạn có thể:

1. Giải thích chính xác Pushgateway nằm ở đâu trong mô hình Prometheus và khi nào nên dùng.
2. Thiết kế **grouping key** hữu hạn, ổn định và phù hợp với batch job cấp dịch vụ.
3. Phân biệt `PUT`, `POST`, `DELETE` và hệ quả khi thay thế hoặc để sót metric cũ.
4. Push kết quả batch từ lệnh HTTP đơn giản và cấu hình Prometheus scrape với `honor_labels: true`.
5. Dùng `push_time_seconds`, trạng thái lần chạy và `absent()` để phát hiện job bỏ lịch, chạy lỗi hoặc thiếu telemetry.
6. Xây dựng quy tắc dọn group khi job ngừng tồn tại, tránh xóa quá sớm hoặc làm mất dữ liệu cần quan sát.
7. Nhận biết các trường hợp nên dùng Node Exporter textfile collector, scrape trực tiếp hoặc phương án khác.

## 2. Pushgateway là gì và không phải là gì?

Pushgateway là một **bộ đệm metrics có thể được scrape**, đứng giữa ứng dụng batch và Prometheus:

~~~mermaid
flowchart LR
    A["Batch job ngắn hạn<br/>chạy rồi kết thúc"] -->|"HTTP PUT/POST<br/>push metrics"| B["Pushgateway<br/>giữ nhóm metrics"]
    P["Prometheus Server/Agent"] -->|"HTTP GET /metrics<br/>scrape định kỳ"| B
    P --> Q["TSDB hoặc remote_write<br/>tuỳ chế độ"]
    Q --> G["PromQL / Grafana / Alerts<br/>tại thành phần có query"]
    C["Job owner / bộ điều phối"] -->|"DELETE nhóm đã nghỉ hẳn"| B
~~~

- **Job** tự phát một snapshot về kết quả hoặc đại lượng của lần chạy.
- **Pushgateway** nhận và giữ các nhóm metrics; thông thường nó lắng nghe ở cổng `9091` và xuất metrics qua `/metrics`.
- **Prometheus** vẫn scrape Pull từ Pushgateway; Pushgateway không push thay Prometheus vào TSDB.
- **PromQL, recording rules và alerting rules** đọc dữ liệu đã ingest từ Prometheus Server hoặc hệ thống truy vấn tập trung. Pushgateway không phải nơi chạy PromQL.

**Pushgateway không phải** hệ thống thu thập push tổng quát cho mọi service chạy liên tục, không phải kho lưu sự kiện, không phải cơ sở dữ liệu time series dài hạn và **không cộng dồn các counter giữa nhiều lần push**. Một push thay thế snapshot theo quy tắc API; nó không mang semantics “cộng thêm 1 vào counter” giống một bộ tổng hợp sự kiện.

### 2.1. Vì sao cần giới hạn trường hợp sử dụng?

Khi nhiều nguồn đẩy metrics qua cùng một Pushgateway, nó trở thành một điểm phụ thuộc chung: lỗi hoặc quá tải tại gateway có thể cản trở nhiều job cùng lúc. Quan trọng hơn, `up{job="pushgateway"} == 1` chỉ cho biết **Prometheus scrape được Pushgateway**, không chứng minh mọi batch job đã chạy thành công.

Một job ngừng chạy nhưng metrics cũ còn được gateway giữ sẽ **không tự sinh `up=0` cho job đó**. Cần theo dõi lần push thành công, lịch chạy kỳ vọng và trạng thái nghiệp vụ.

### 2.2. Các lựa chọn thay thế

| Tình huống | Phương án thường phù hợp | Vì sao |
| --- | --- | --- |
| Service chạy liên tục, mở được endpoint metrics | Prometheus scrape ứng dụng hoặc exporter trực tiếp | Có `up` theo từng target và chuỗi thời gian đúng vòng đời instance |
| Batch job **cấp dịch vụ**, chạy quá nhanh để scrape; cần kết quả lần gần nhất | **Pushgateway** với grouping key ổn định | Giữ snapshot sau khi tiến trình kết thúc để Prometheus kịp scrape |
| Cron job **gắn với một máy** (dọn đĩa, cập nhật package cho node) | Node Exporter **textfile collector** | Dữ liệu gắn với vòng đời máy và target node |
| Chỉ bị firewall/NAT ngăn scrape | Di chuyển Prometheus về cùng vùng mạng hoặc cơ chế proxy phục vụ pull | Không biến mọi ứng dụng thành pusher chỉ vì khó định tuyến mạng |
| Cần nhật ký từng lần chạy, dữ liệu kiểm toán hoặc danh sách giao dịch | Logs, database, event store hoặc traces | Pushgateway lưu snapshot số đo, không lưu đầy đủ lịch sử sự kiện |
| Muốn xuất metrics từ Prometheus sang kho lưu tập trung | `remote_write` của Prometheus | Là luồng khác với API push vào Pushgateway |

**Nguyên tắc chọn Pushgateway:** ưu tiên các **service-level batch jobs**, ví dụ lịch chạy đối soát toàn dịch vụ, không có ý nghĩa cố định theo một máy hoặc một process instance cụ thể.

## 3. Dữ liệu tồn tại bao lâu? Ai chịu trách nhiệm xóa?

Giả sử tác vụ `nightly_reconciliation` chạy mỗi ngày. Lúc 02:00 ngày thứ Hai, job push:

~~~text
batch_last_run_success{job="nightly_reconciliation",environment="prod"} 1
~~~

Nếu hôm sau job không chạy, Pushgateway **vẫn phục vụ giá trị 1 đó**. Prometheus tiếp tục nhận mẫu qua những lần scrape mới. Một dashboard chỉ hiện `batch_last_run_success == 1` có thể gây hiểu nhầm rằng lịch chạy hôm nay đã thành công.

Để phát hiện bỏ lịch, phải lưu **thời gian lần chạy/push gần nhất** như một giá trị gauge riêng hoặc dùng `push_time_seconds` tự sinh. Đây là sự khác biệt giữa **giá trị sample được scrape ở thời điểm hiện tại** và **thời điểm sự kiện batch thật sự đã xảy ra**.

Pushgateway cố ý **không có TTL tự động để xóa các nhóm**. Chính tổ chức sử dụng phải có cơ chế quản lý vòng đời:

- **Giữ nhóm ổn định** khi một batch job còn tồn tại và tiếp tục được kỳ vọng chạy: mỗi lần chạy thay snapshot bằng `PUT`, cho phép kiểm tra kết quả và độ mới của lần chạy gần nhất.
- **Xóa nhóm** khi job được dừng vĩnh viễn, bị đổi tên, mất owner, thay đổi thiết kế hoặc một grouping key không còn được sử dụng.
- **Nếu buộc tạo nhóm theo từng execution**, phải quản lý việc dọn chính xác từng nhóm và thời điểm xóa. Nhưng đây thường là thiết kế kém vì tăng cardinality và khó đảm bảo Prometheus kịp scrape trước khi xóa.

Về mặt tổ chức, **owner của batch job** có trách nhiệm đưa ra grouping key, cập nhật trạng thái chạy, công bố lịch kỳ vọng và quyết định khi nào group kết thúc vòng đời. **Đội vận hành Pushgateway** cung cấp khả năng xóa/kiểm kê, giám sát nhóm quá hạn và hỗ trợ dọn rác. Không nên trông chờ Prometheus tự suy luận rằng “Pod đã bị xóa thì xóa metrics” — gateway không biết trạng thái Pod gốc.

## 4. Grouping key: danh tính của một nhóm metrics

Pushgateway quản lý metrics theo **grouping key** trong đường dẫn HTTP:

~~~text
/metrics/job/<JOB_NAME>{/<LABEL_NAME>/<LABEL_VALUE>}
~~~

Phần `job` là bắt buộc. Có thể thêm nhãn ổn định để phân biệt môi trường hoặc đơn vị nghiệp vụ:

~~~text
/metrics/job/nightly_reconciliation
/metrics/job/nightly_reconciliation/environment/prod
/metrics/job/nightly_reconciliation/environment/staging
/metrics/job/nightly_reconciliation/environment/prod/region/vn
~~~

Những URL này đại diện **những group khác nhau**. Đường dẫn có `/environment/prod` không trùng group chỉ có `/job/nightly_reconciliation`, dù cùng nhãn `job`.

| Quy tắc | Ví dụ nên dùng | Vì sao |
| --- | --- | --- |
| `job` đại diện chức năng batch | `nightly_reconciliation` | Giữ ý nghĩa ổn định qua các lần chạy |
| Chỉ thêm nhãn nhóm thật cần tách | `environment=prod`, `region=vn` nếu lịch chạy khác nhau | Có thể theo dõi lịch riêng |
| Tránh ràng buộc vào Pod hoặc node tạm | Không dùng `pod_uid`, `hostname`, `instance` ngẫu nhiên | Tránh nhóm mồ côi sau rollout |
| Tránh nhóm theo execution | Không mặc định dùng `run_id=2026-12-06-0200` | Mỗi lần chạy tạo group mới phải tự xóa |
| Tránh dữ liệu nhạy cảm | Không đưa token, email, order ID hay URL chứa bí mật | Nhãn có thể lộ qua UI, API, logs, TSDB và remote storage |

**Grouping key trong URL được ưu tiên** nếu phần thân metrics cũng cung cấp nhãn trùng tên. Ví dụ URL chứa `environment/prod` sẽ quyết định `environment="prod"` cho group đó.

Một nhãn trong grouping key phải có **tên hợp lệ và giá trị được encode đúng**. Những giá trị có dấu `/` hoặc giá trị rỗng cần cách mã hóa đặc biệt (hậu tố `@base64` cho tên nhãn và base64url cho giá trị). Với script thủ công, nên chọn job/label values ngắn, ổn định, không có dấu phân cách; client libraries thường xử lý việc encode giúp bạn.

### 4.1. `job` của Pushgateway và job scrape của Prometheus

Đây là hai khái niệm khác nhau:

- `job="nightly_reconciliation"` trong **grouping key** định danh batch job được push.
- `job_name: pushgateway` trong **scrape config** định danh target Pushgateway được Prometheus scrape.

Nếu không xử lý xung đột nhãn, Prometheus có thể dùng `job="pushgateway"` cho mẫu và đổi nhãn do gateway cung cấp thành `exported_job`. Vì vậy cấu hình scrape Pushgateway cần `honor_labels: true` để giữ nhãn job thực của batch.

## 5. Thực hành tối thiểu: từ job tới Prometheus

Giả sử service-level batch chạy mỗi đêm và cần công bố:

- Lần chạy cuối thành công hay thất bại.
- Thời điểm kết thúc lần chạy cuối.
- Thời lượng lần chạy gần nhất.
- Số bản ghi được xử lý ở lần chạy đó.

Những đại lượng trên phù hợp với **Gauge** biểu diễn snapshot của lần chạy gần nhất. Không nên mặc định dùng Counter và kỳ vọng Pushgateway tự cộng giá trị giữa các execution độc lập.

### 5.1. Khởi chạy Pushgateway trong môi trường lab

Nếu đã có Pushgateway trong hệ thống, sử dụng endpoint nội bộ được cấp. Trong môi trường phát triển cục bộ, có thể chạy:

~~~bash
docker run --rm --name prometheus-pushgateway \
  -p 127.0.0.1:9091:9091 \
  prom/pushgateway
~~~

Ví dụ này mở cổng trên loopback của host để thử nghiệm, không thiết lập persistence. Production cần quản lý version, quyền truy cập, TLS, tài nguyên, backup/kịch bản khôi phục và các giới hạn vận hành tương ứng.

Kiểm tra thử endpoint:

~~~bash
curl --fail --silent --show-error http://127.0.0.1:9091/-/healthy
curl --fail --silent --show-error http://127.0.0.1:9091/metrics
~~~

Lệnh thứ hai sẽ thấy metrics tự giám sát của gateway và các nhóm đã push, nếu có.

### 5.2. Push một snapshot bằng HTTP PUT

Ví dụ dữ liệu sau là **kết quả giả định của một lần chạy đã kết thúc**, không phải code thực thi nghiệp vụ:

~~~bash
completed_at=$(date +%s)

cat <<EOF | curl --fail --silent --show-error \
  --request PUT \
  --header 'Content-Type: text/plain; version=0.0.4' \
  --data-binary @- \
  http://127.0.0.1:9091/metrics/job/nightly_reconciliation/environment/prod
# HELP batch_last_run_success Whether the most recent batch run succeeded (1=yes, 0=no).
# TYPE batch_last_run_success gauge
batch_last_run_success 1
# HELP batch_last_run_timestamp_seconds Unix completion time of the most recent batch run.
# TYPE batch_last_run_timestamp_seconds gauge
batch_last_run_timestamp_seconds $completed_at
# HELP batch_last_run_duration_seconds Duration of the most recent batch run in seconds.
# TYPE batch_last_run_duration_seconds gauge
batch_last_run_duration_seconds 4.2
# HELP batch_last_run_processed_records Number of records processed in the most recent run.
# TYPE batch_last_run_processed_records gauge
batch_last_run_processed_records 18750
EOF
~~~

**Điểm cần lưu ý khi thực thi:**

- Script ví dụ dùng cú pháp shell Bash/Unix; trên Windows PowerShell cần cách tạo body và HTTP request tương đương.
- Mỗi dòng trong Prometheus text exposition format kết thúc bằng ký tự LF; nếu tự tạo payload cần giữ định dạng đúng.
- Không gắn timestamp Prometheus sau giá trị sample (ví dụ `metric 1 1760000000000`): Pushgateway **từ chối pushes chứa timestamp của sample**. Nếu cần nhớ thời điểm nghiệp vụ, xuất thời điểm đó **làm giá trị gauge**, như `batch_last_run_timestamp_seconds`.
- `--request PUT` cùng `--data-binary @-` gửi **toàn bộ snapshot** vào group tương ứng. Trong lần chạy tiếp theo, body PUT phải chứa tất cả metric muốn giữ trong group.
- Trạng thái thành công của `curl` phải được kiểm tra trong chính batch pipeline. Nếu push thất bại, cần log/báo lỗi và có chiến lược retry hoặc xử lý bù. Không đánh đồng job nghiệp vụ thành công với telemetry đã gửi thành công.

### 5.3. Prometheus scrape Pushgateway

Trong tệp cấu hình của Prometheus Server:

~~~yaml
scrape_configs:
  - job_name: pushgateway
    honor_labels: true
    scrape_interval: 15s
    static_configs:
      - targets: ["pushgateway.monitoring.svc:9091"]
~~~

Địa chỉ `pushgateway.monitoring.svc:9091` mang tính minh họa cho một Service trong Kubernetes. Nếu Prometheus chạy trên cùng host với container được publish loopback, thay bằng địa chỉ có thể truy cập thực tế từ tiến trình Prometheus; `localhost` bên trong một container khác **không mặc định** chỉ tới container Pushgateway.

Sau khi reload cấu hình hợp lệ, kiểm tra:

~~~promql
# Kiểm tra khả năng scrape Pushgateway.
up{job="pushgateway"}

# Snapshot của batch job do Pushgateway giữ.
batch_last_run_success{job="nightly_reconciliation",environment="prod"}

# Thời điểm run cuối được chính batch công bố.
batch_last_run_timestamp_seconds{job="nightly_reconciliation",environment="prod"}
~~~

Với `honor_labels: true`, các metrics đã push giữ `job="nightly_reconciliation"`. Trong trường hợp không có nhãn `instance` từ job, Pushgateway xuất `instance=""` để tránh Prometheus tự gắn địa chỉ gateway vào mỗi metric của batch. Ngược lại, `up{job="pushgateway"}` là metric do Prometheus tạo cho target scrape và tiếp tục dùng danh tính của gateway.

## 6. PUT, POST và DELETE khác nhau thế nào?

API Pushgateway dùng các phương thức HTTP nhưng **không** có ý nghĩa “thêm số mới vào counter” khi gọi POST.

| Thao tác | Phạm vi tác động | Dữ liệu cũ cùng group còn không? | Tình huống dùng |
| --- | --- | --- | --- |
| `PUT /metrics/job/...` | Thay **tất cả metrics của group** bằng body mới | Chỉ metric trong body mới được giữ; các metric khác của group bị xóa | Cập nhật trọn snapshot kết quả batch |
| `POST /metrics/job/...` | Thay những **metric family có tên trùng** trong group | Các metric family có tên khác vẫn được giữ | Cập nhật một phần có chủ đích, cần quản lý stale metrics |
| `DELETE /metrics/job/...` | Xóa **toàn bộ group có grouping key đúng** | Không; các group khác không bị xóa | Job/group ngừng tồn tại hoặc cần dọn group mồ côi |
| `PUT` với body rỗng | Xóa các metrics của group nhưng vẫn cập nhật metadata lần push | Khác với DELETE về `push_time_seconds` | Không dùng để giả lập cleanup trọn vẹn |
| `POST` với body rỗng | Giữ metric family cũ, chỉ cập nhật thời điểm push | Có | Không chứng minh batch nghiệp vụ đã chạy |

Ví dụ, group `{job="nightly_reconciliation",environment="prod"}` ban đầu có `batch_last_run_success`, `batch_last_run_duration_seconds` và `batch_last_run_processed_records`.

Nếu lần sau bạn `POST` chỉ một `batch_last_run_success`, các metric family có tên khác có thể vẫn giữ **giá trị của lần chạy trước**. Dashboard có thể hiển thị cùng lúc trạng thái mới và duration cũ. Với một snapshot kết quả được tính nhất quán sau mỗi execution, **PUT thường dễ quản trị hơn**.

Nếu nhiều tiến trình push **đồng thời vào cùng một group**, request sau có thể thay nội dung request trước. Cần điều phối để một owner duy nhất ghi group tại một thời điểm, hoặc thiết kế nhóm ổn định theo các đơn vị thực sự độc lập.

### 6.1. Thử cập nhật bằng PUT

Giả sử lần chạy tiếp theo thất bại. Thay toàn bộ snapshot, ví dụ:

~~~bash
cat <<'EOF' | curl --fail --silent --show-error \
  --request PUT \
  --header 'Content-Type: text/plain; version=0.0.4' \
  --data-binary @- \
  http://127.0.0.1:9091/metrics/job/nightly_reconciliation/environment/prod
# TYPE batch_last_run_success gauge
batch_last_run_success 0
# TYPE batch_last_run_duration_seconds gauge
batch_last_run_duration_seconds 8.1
# TYPE batch_last_run_processed_records gauge
batch_last_run_processed_records 0
EOF
~~~

**Chú ý:** đoạn này cố ý bỏ `batch_last_run_timestamp_seconds` để minh họa cơ chế PUT — metric đó sẽ **biến mất khỏi group**. Trong triển khai đúng, mỗi lần push phải gửi **đủ cả bốn metric**, bao gồm thời điểm kết thúc mới, nếu dashboard/alert phụ thuộc chúng.

### 6.2. Xóa đúng group

Nếu nhiệm vụ `nightly_reconciliation` ngừng chạy vĩnh viễn và không còn cần công bố kết quả, xóa group:

~~~bash
curl --fail --silent --show-error \
  --request DELETE \
  http://127.0.0.1:9091/metrics/job/nightly_reconciliation/environment/prod
~~~

Không dùng URL thiếu `/environment/prod` rồi kỳ vọng xóa cả group có nhãn đó:

~~~text
DELETE /metrics/job/nightly_reconciliation
~~~

URL trên chỉ xóa nhóm có grouping key `{job="nightly_reconciliation"}`, **không** xóa nhóm `{job="nightly_reconciliation",environment="prod"}`.

Theo API, DELETE thành công trả HTTP **202 Accepted** vì việc xóa được đưa vào hàng đợi xử lý. Hãy **đọc lại nhóm** qua UI/API hoặc `/metrics` sau khi yêu cầu được xử lý; mã 202 một mình chưa chứng minh dữ liệu đã biến mất khỏi tất cả thành phần downstream.

### 6.3. Vì sao không dùng chức năng wipe toàn gateway?

Pushgateway có Admin API có thể xóa toàn bộ dữ liệu, nhưng phải bật riêng và có phạm vi tác động trên **mọi group**. Không dùng nó để dọn một job kết thúc. Hãy xóa đúng grouping key bằng DELETE và quản lý quyền ai được phép gọi API.

## 7. Chọn chiến lược vòng đời cho từng loại batch

Một câu hỏi rất dễ gây sai lầm: “Batch job đã kết thúc, có phải DELETE ngay không?” Câu trả lời tùy **ý nghĩa dữ liệu và vòng đời của group**.

### 7.1. Job định kỳ còn hoạt động: giữ kết quả lần gần nhất

Với tác vụ chạy hằng đêm:

~~~text
Ngày 1  02:00  success=1, timestamp=T1  ── PUT cùng group
Ngày 2  02:00  success=1, timestamp=T2  ── PUT cùng group
Ngày 3  02:00  job không chạy         ── không có PUT mới
Ngày 4  02:00  success=0, timestamp=T4  ── PUT cùng group
~~~

Group vẫn phải tồn tại ở ngày 3 để Prometheus có thể đọc `push_time_seconds` hoặc `batch_last_run_timestamp_seconds` và phát hiện **bỏ lịch**. Nếu DELETE ngay sau mỗi run thành công, Prometheus có thể chưa kịp scrape snapshot mới; đồng thời bạn mất khả năng xem kết quả lần gần nhất.

**Thiết kế khuyến nghị:** dùng grouping key ổn định `job + environment`; mỗi lần kết thúc (thành công hoặc thất bại) PUT kết quả mới; giữ group trong suốt thời gian job còn là trách nhiệm vận hành.

### 7.2. Job chỉ chạy một lần rồi bị hủy vĩnh viễn

Một tác vụ migration chỉ chạy một lần có thể không còn ý nghĩa giám sát sau khi hoàn tất. Nếu dùng Pushgateway, cần xác định:

1. **Thời điểm cần quan sát:** chỉ sau khi Prometheus đã scrape hay cần duy trì trạng thái trong vài giờ?
2. **Điều kiện kết thúc:** có chứng cứ job đã hoàn tất, kết quả được ghi vào hệ thống kiểm toán và không có consumer PromQL/alert còn cần group?
3. **Người có quyền dọn:** owner hoặc automation nào gọi DELETE group đúng khóa?
4. **Bằng chứng đã dọn:** endpoint Pushgateway không còn group; dashboard/alert được sửa hoặc ngừng theo dõi group cũ.

Không nên push rồi DELETE ngay trong cùng vài mili giây chỉ để “giữ sạch”: Pushgateway có thể chưa được Prometheus scrape trong khoảng ngắn đó nên dữ liệu **không bao giờ tới TSDB**.

### 7.3. Job có nhiều execution đồng thời

Nếu cùng một job chạy nhiều shard độc lập, không nên để các shard ghi đè vào một grouping key duy nhất. Có thể dùng nhãn shard **hữu hạn và ổn định**, ví dụ `shard="00"`, `shard="01"`, nếu có nhu cầu giám sát từng shard. Đừng dùng UUID của execution làm grouping key nếu không có chính sách dọn theo vòng đời.

Khi số shard thay đổi, phải **xóa group của shard đã bị loại bỏ**. Nếu không, các series `shard="old"` vẫn hiện diện, làm tổng các bản ghi hoặc số shard quan sát được lớn hơn thực tế.

### 7.4. Dọn khi đổi tên job hoặc môi trường

Nếu đổi tên từ `nightly_reconciliation` sang `billing_reconciliation`, hệ thống mới sẽ push vào group mới. **Group cũ vẫn còn** vì Pushgateway không biết rằng tên mới thay thế tên cũ. Việc triển khai phải bao gồm:

- Xác định grouping key cũ và key mới.
- Xác nhận dashboard/alert và recording rule đã chuyển qua định danh mới.
- DELETE group cũ khi không còn consumer cần nó.
- Kiểm tra không còn cron/pod cũ tiếp tục push khiến group cũ xuất hiện trở lại.

## 8. Metrics theo dõi độ mới và thất bại

Pushgateway tự tạo cho mỗi group các gauge:

| Metric | Ý nghĩa | Chú ý |
| --- | --- | --- |
| `push_time_seconds` | Unix timestamp của lần `PUT`/`POST` thành công gần nhất | Do gateway tạo; **không phải** thời gian event trong payload |
| `push_failure_time_seconds` | Unix timestamp của lần `PUT`/`POST` thất bại gần nhất liên quan group | Có những lỗi payload không liên kết được với group nên không xuất hiện tại đây |
| `batch_last_run_success` | Gauge do batch tự định nghĩa, 1/0 theo kết quả nghiệp vụ | Không được gateway tự tính |
| `batch_last_run_timestamp_seconds` | Gauge do batch tự định nghĩa cho thời điểm kết thúc | Hữu ích nếu batch có độ trễ giữa hoàn tất và push |
| `up{job="pushgateway"}` | Kết quả Prometheus scrape gateway | Không đại diện thành công từng batch job |

### 8.1. Độ mới của lần push

~~~promql
time() - push_time_seconds{
  job="nightly_reconciliation",
  environment="prod"
}
~~~

`time()` là Unix timestamp tại thời điểm đánh giá PromQL. Hiệu số trên là **số giây kể từ lần push thành công cuối**, không phải thời gian từ lần scrape gần nhất.

Ví dụ yêu cầu job chạy một lần mỗi ngày, cho phép trễ tối đa 3 giờ so với chu kỳ 24 giờ:

~~~promql
(
  time() - push_time_seconds{
    job="nightly_reconciliation",
    environment="prod"
  }
) > 27 * 3600
~~~

Ngưỡng 27 giờ chỉ là minh họa. Nếu scheduler chỉ chạy các ngày làm việc, kiểm tra “cứ 27 giờ” sẽ cảnh báo sai vào cuối tuần. Lúc đó cần mô hình lịch mong đợi phù hợp, thay vì xem age threshold là lịch tuyệt đối.

### 8.2. Phân biệt không có group với group đã cũ

Nếu group bị xóa hoặc chưa bao giờ push, truy vấn age trên **không trả series**, chứ không tự có giá trị vô cùng lớn. Cần kiểm tra sự vắng mặt riêng:

~~~promql
absent(push_time_seconds{
  job="nightly_reconciliation",
  environment="prod"
})
~~~

`absent()` trả kết quả khi không có series phù hợp, nhưng **cũng có thể kích hoạt trước lần chạy đầu tiên**. Khi triển khai mới, quyết định rõ thời điểm bắt đầu có kỳ vọng group phải hiện diện.

### 8.3. Phát hiện lần chạy thất bại

~~~promql
batch_last_run_success{
  job="nightly_reconciliation",
  environment="prod"
} == 0
~~~

Nếu job bị crash trước khi push trạng thái lỗi, metric này có thể tiếp tục hiển thị giá trị thành công cũ. Vì thế phải giám sát **cả kết quả được push lẫn độ mới của push** và sự tồn tại của group.

### 8.4. Phát hiện push thất bại

~~~promql
push_failure_time_seconds{
  job="nightly_reconciliation",
  environment="prod"
}
>
push_time_seconds{
  job="nightly_reconciliation",
  environment="prod"
}
~~~

Biểu thức nhận diện tình huống gateway biết lần push thất bại gần nhất mới hơn lần push thành công. Một số yêu cầu push bị từ chối vì body sai tới mức không thể xác định group sẽ không cập nhật `push_failure_time_seconds` cho group; quan sát thêm metric HTTP và logs của gateway, ví dụ:

~~~promql
sum(
  rate(pushgateway_http_requests_total{
    handler="push",
    code="400"
  }[5m])
)
~~~

Tên và nhãn tự giám sát cần đối chiếu phiên bản Pushgateway đang chạy. Ngoài gateway, script phát metrics nên có log và báo lỗi khi HTTP push không thành công.

## 9. Alerting rules thực tế cho một job theo lịch

Giả sử cần có kết quả từ `nightly_reconciliation` trong khoảng 27 giờ. Bộ rule minh họa:

~~~yaml
groups:
  - name: nightly-reconciliation
    interval: 1m
    rules:
      - alert: ReconciliationLastRunFailed
        expr: |
          batch_last_run_success{
            job="nightly_reconciliation",
            environment="prod"
          } == 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Lần đối soát gần nhất thất bại"

      - alert: ReconciliationNotPushedRecently
        expr: |
          time() - push_time_seconds{
            job="nightly_reconciliation",
            environment="prod"
          } > 27 * 3600
        for: 15m
        labels:
          severity: page
        annotations:
          summary: "Không có kết quả đối soát mới trong hơn 27 giờ"

      - alert: ReconciliationMetricsMissing
        expr: |
          absent(push_time_seconds{
            job="nightly_reconciliation",
            environment="prod"
          })
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Nhóm metrics đối soát không còn được Pushgateway cung cấp"

      - alert: ReconciliationPushFailed
        expr: |
          push_failure_time_seconds{
            job="nightly_reconciliation",
            environment="prod"
          }
          >
          push_time_seconds{
            job="nightly_reconciliation",
            environment="prod"
          }
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Lần push metrics gần nhất của đối soát thất bại"
~~~

Các ngưỡng, nhãn severity, lịch nghỉ và thời gian chờ phải được điều chỉnh theo lịch thật, số lần chạy dự kiến, SLO nghiệp vụ và quy trình trực vận hành. Tạo alert trước khi job có lần push đầu tiên có thể kích hoạt `ReconciliationMetricsMissing`; khi job nghỉ hẳn, phải **gỡ/cập nhật các rule kỳ vọng group còn tồn tại** cùng với thao tác DELETE.

Bên cạnh đó cần cảnh báo tình trạng chính Pushgateway không scrape được:

~~~promql
up{job="pushgateway"} == 0
~~~

Nếu Pushgateway biến mất hoàn toàn khỏi service discovery, có thể cần thêm kiểm tra missing targets hoặc số target kỳ vọng; chỉ `up==0` không bao phủ mọi trường hợp.

## 10. Dọn group đúng và xác minh kết quả

### 10.1. Quy trình dọn có kiểm soát

Dọn một group không chỉ là gửi DELETE. Quy trình sau giúp tránh xóa nhầm hoặc gây dashboard lỗi:

1. **Lập danh mục:** tên job, grouping key chính xác, owner, lịch chạy, nơi push và nơi đọc metrics (Prometheus, remote storage, Grafana, alerts).
2. **Xác định lý do dọn:** batch job đã ngừng vĩnh viễn, shard đã bị bỏ, tên/môi trường đã thay đổi hay nhóm do thử nghiệm để lại.
3. **Ngăn nguồn tạo group trở lại:** tắt cron/workflow cũ hoặc điều chỉnh job đang push theo khóa cũ.
4. **Di chuyển hoặc gỡ consumer:** sửa recording rules, dashboards, alerts và runbook phụ thuộc group cũ.
5. **DELETE đúng grouping key** bằng API; ghi nhận kết quả HTTP và logs.
6. **Readback:** xem UI hoặc API của Pushgateway, sau đó theo dõi các lần scrape kế tiếp để chắc chắn group không còn được xuất.
7. **Kiểm tra hậu quả:** xác nhận không có alert sai do metric vắng mặt; không có job cũ push làm group tái xuất hiện.

### 10.2. Ví dụ kiểm kê và kiểm chứng

Dùng API read-only của Pushgateway:

~~~bash
# Lấy danh sách nhóm và metadata liên quan (JSON).
curl --fail --silent --show-error \
  http://127.0.0.1:9091/api/v1/metrics
~~~

Trong JSON, kiểm tra group có label `job="nightly_reconciliation"` và `environment="prod"`. Không suy ra một group không tồn tại chỉ vì một PromQL instant query không trả series (có thể do Prometheus chưa scrape, query selector sai, hoặc remote backend đang trễ).

Sau DELETE, lặp lại GET:

~~~bash
curl --fail --silent --show-error \
  http://127.0.0.1:9091/api/v1/metrics
~~~

Nếu group đã biến mất khỏi Pushgateway nhưng Prometheus vẫn còn dữ liệu **lịch sử**, đó là bình thường: xóa group khỏi gateway **không xóa các mẫu quá khứ khỏi TSDB**, và dữ liệu lịch sử được giữ tới khi retention/compaction xử lý. Sau khi các scrape tiếp theo không còn sample, instant query sẽ dừng cho thấy series hiện tại theo cơ chế stale của Prometheus; biểu đồ lịch sử vẫn có thể hiển thị các mẫu cũ.

### 10.3. Nếu DELETE xong group lại xuất hiện

Nguyên nhân thường là cron, instance cũ, retry queue hoặc automation vẫn tiếp tục push vào cùng grouping key. Hãy tìm nguồn còn hoạt động và ngừng nó ở cấp scheduler/deployment; một thao tác DELETE đơn lẻ không thể ngăn các lần PUT/POST tương lai tạo group mới.

Nếu có nhiều chủ sở hữu cùng push vào group, phải giải quyết tranh chấp ownership trước khi xoá; nếu không group sẽ liên tục bị ghi đè hoặc tái tạo.

### 10.4. Dọn nhóm mồ côi hàng loạt

Có thể viết một công cụ quản trị đọc GET `/api/v1/metrics`, so sánh với registry job/scheduler hiện còn, lập danh sách group đã nghỉ và gọi DELETE. Nhưng công cụ cần có:

- **Nguồn sự thật** về owner và lịch kỳ vọng, vì một nhóm chưa push nhiều ngày có thể thuộc job chỉ chạy mỗi tháng.
- Chế độ **dry-run / review** để xem nhóm nào sẽ bị xóa và vì sao.
- Quy tắc exclude cho các group thử nghiệm/chạy một lần còn cần kết quả.
- Quyền tối thiểu và audit log ghi lại grouping key đã xóa.
- Cơ chế kiểm chứng sau DELETE, retry có giới hạn và cảnh báo nếu group tái xuất hiện.

Không suy đoán “quá 24 giờ thì xóa tất cả” vì Pushgateway không có TTL chính là để tránh tự động loại bỏ dữ liệu trong những trường hợp có ngữ nghĩa lịch chạy phức tạp.

## 11. Rủi ro đặc thù với cardinality, dữ liệu và hiệu năng

### 11.1. Đưa run ID vào grouping key có thể gây bùng nổ series

Giả sử một job chạy mỗi 5 phút (288 lần/ngày) và mỗi run push 20 series vào nhóm chứa `run_id`. Nếu không xóa nhóm cũ:

~~~text
288 runs/ngày × 20 series = 5.760 series mới mỗi ngày
30 ngày ≈ 172.800 series do riêng các run group còn lưu
~~~

Đây là phép tính minh họa giả sử mỗi run có nhãn riêng và không group nào được xóa; thực tế còn có metadata như `push_time_seconds` nên số series có thể cao hơn.

Ngay cả khi Prometheus đã có retention, nhóm cũ vẫn được Pushgateway tiếp tục xuất và scrape, làm lượng active series, dữ liệu truyền mạng và chi phí TSDB/remote write tăng. **Retention TSDB không giải quyết việc Pushgateway còn giữ group cũ.**

### 11.2. Counter bị reset và lý do nên dùng Gauge cho last run

Nếu mỗi lần job là một process mới, counter nội bộ như `records_processed_total` có thể bắt đầu từ 0 lại trong từng execution. Khi được đẩy liên tục vào một group cố định, Prometheus nhìn thấy chuỗi giá trị kiểu 100 → 300 → 80 → 120. Các hàm `rate()` có thể diễn giải việc giảm là reset của counter, nhưng đây không phải một quá trình tăng tích lũy liên tục, nên kết quả khó dùng để đo throughput qua thời gian.

Với **kết quả lần chạy gần nhất**, một gauge `batch_last_run_processed_records` có nghĩa rõ ràng hơn. Nếu muốn tổng số bản ghi đã xử lý qua nhiều execution, phải thiết kế nơi tích lũy hoặc phép tổng hợp phù hợp, không kỳ vọng Pushgateway tự cộng.

### 11.3. Không đẩy sample timestamp trực tiếp

Pushgateway từ chối sample có timestamp kèm theo khi push. Việc ép thời điểm event làm timestamp của sample phá mô hình scrape: thời gian của sample trong TSDB phản ánh **lần scrape gateway**, còn thời điểm sự kiện dùng **giá trị gauge**. Điều này cũng giải thích vì sao một biểu đồ giá trị có thể “phẳng” nhiều giờ sau khi job đã chạy — gateway vẫn công bố cùng snapshot.

### 11.4. Kết quả push không bảo đảm lưu trữ vĩnh viễn

Pushgateway có thể được cấu hình file persistence, nhưng mặc định không bảo đảm một Pushgateway vừa khởi động lại vẫn có đủ dữ liệu. Dù có bật persistence, nó không phải hệ thống lưu trữ kiểm toán với cam kết bền vững như database giao dịch. Batch result quan trọng cần được lưu ở nơi nghiệp vụ thích hợp; Pushgateway cung cấp **tín hiệu quan sát** về kết quả đó.

Trong môi trường Kubernetes, quản lý volume và restart/pod reschedule theo yêu cầu giữ trạng thái Pushgateway; nếu không, mất trạng thái gateway có thể kích hoạt `absent()` trong khi job chưa tới lịch chạy tiếp theo.

### 11.5. Kiểm tra tính nhất quán metric families

Gateway xuất các metrics từ nhiều nhóm trong cùng một endpoint. Các metric cùng tên phải có kiểu dữ liệu nhất quán và không được tạo các series có cùng tên/tập nhãn trùng nhau. Pushgateway có thể từ chối push bằng HTTP 400 nếu dữ liệu mâu thuẫn hoặc trùng metrics nội bộ.

Không nên tắt consistency checks chỉ để tăng thông lượng khi chưa đánh giá hệ quả: dữ liệu không nhất quán có thể khiến **lần scrape của Prometheus thất bại**, ảnh hưởng nhiều job cùng lúc. Khi lỗi, xem phản hồi HTTP, log gateway và các nhóm đã push; sửa nguồn hoặc xóa nhóm gây xung đột có chủ đích.

## 12. Bảo mật và phân quyền

Pushgateway có API HTTP cho cả ghi và xóa, vì vậy việc cho phép một client ngoài tin cậy truy cập có thể dẫn tới **ghi đè hoặc xóa metrics của nhóm khác**.

- Chỉ mở endpoint push cho các batch jobs được cho phép; sử dụng NetworkPolicy/firewall hoặc mạng riêng.
- Cấu hình TLS và xác thực HTTP phù hợp. Pushgateway có hỗ trợ cấu hình qua `--web.config.file` ở các bản phát hành tương thích; bảo vệ cả đường scrape và đường ghi/xóa.
- Không public Admin API hay endpoints quản trị khi không có nhu cầu vận hành cụ thể.
- Không chứa token, password, email hoặc mã định danh nhạy cảm trong URL grouping key hoặc nhãn metrics.
- Đừng coi `job` hay `environment` tự khai báo bởi pusher là cơ chế phân quyền; Pushgateway không tự tạo ranh giới bảo mật per team chỉ từ giá trị nhãn.
- Giới hạn số group/series bằng thiết kế và giám sát, tránh các job tạo nhãn động hoặc ghi quá nhanh.

Phân biệt rõ **quyền của Prometheus scrape Pushgateway** và **quyền của batch job push/DELETE group**. Nếu dùng reverse proxy, có thể giới hạn method và path theo chức năng từng client.

## 13. Tình huống sự cố và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `up{job="pushgateway"}=1` nhưng batch đã bỏ lịch | Gateway còn chạy, group cũ còn dữ liệu | Alert theo `time()-push_time_seconds` hoặc timestamp nghiệp vụ |
| `batch_last_run_success=1` suốt nhiều ngày dù job không chạy | Đọc snapshot cũ như kết quả mới | Hiển thị age và kiểm tra lịch chạy kỳ vọng |
| Job thành công nhưng metrics không thấy | Push thất bại, URL sai group, Prometheus chưa scrape, hoặc `honor_labels` sai | Kiểm tra HTTP push, UI/API gateway, target scrape và nhãn thực tế |
| Push trả HTTP 400 | Payload sai format, timestamp kèm sample, type conflict hoặc duplicate series | Đọc body response, logs, kiểm tra metric families và newline |
| `batch_last_run_duration_seconds` vẫn là giá trị cũ sau POST | POST chỉ thay metric families cùng tên | Dùng PUT cho snapshot đầy đủ hoặc chủ động cập nhật mọi family |
| Xóa group nhưng query lịch sử vẫn có số | TSDB còn giữ mẫu cũ | Kiểm tra instant query sau scrape mới, phân biệt với range query |
| DELETE trả 202 nhưng group vẫn hiện nhất thời | Thao tác được xếp hàng, cần thời gian xử lý | Kiểm tra lại qua API/UI rồi điều tra lỗi nếu vẫn còn |
| Group cũ xuất hiện lại sau DELETE | Cron/job cũ vẫn push | Ngừng nguồn push cũ, xác nhận ownership |
| Mỗi run tạo một group mới | Dùng run_id/pod_uid hoặc nhãn động trong grouping key | Dùng group ổn định; dọn các group cũ theo danh mục |
| Label `job` bị đổi thành `exported_job` | Chưa bật `honor_labels: true` khi scrape gateway | Sửa scrape config, reload và kiểm tra selector PromQL |
| `instance` là hostname gateway | Nhãn target scrape ghi đè nhãn của batch | Dùng `honor_labels: true`; tránh gắn instance vào service-level job |
| `up=0` nhưng `push_time_seconds` trong UI gateway vẫn mới | Lỗi scrape Prometheus → gateway, có thể khác với đường push | Kiểm tra target URL, DNS, TLS, mạng, auth và logs |
| Pushgateway restart làm mất group | Chưa có persistence phù hợp hoặc volume mất | Đánh giá yêu cầu lưu trạng thái, cấu hình persistence và kế hoạch phục hồi |
| Một job đẩy metrics khiến toàn gateway scrape fail | Metric families không nhất quán, consistency check bị tắt hoặc dữ liệu lỗi | Xác định group mâu thuẫn, sửa nguồn, xóa nhóm hỏng |
| Alert `absent()` bật sau khi chủ động nghỉ hưu job | Rule vẫn kỳ vọng group phải tồn tại | Gỡ/cập nhật alert đồng thời với retirement và cleanup |

Chẩn đoán từ ngoài vào trong: **scheduler/batch result → HTTP push status → Pushgateway UI/API → Prometheus Targets → nhãn metric đã ingest → PromQL/dashboard/rules**. Cách đi này giúp phân biệt dữ liệu cũ với sự cố thực sự.

## 14. Bài thực hành tổng hợp

Giả sử hệ thống có lịch chạy đối soát mỗi 24 giờ và bạn là owner của job.

**Bước 1 — Thiết kế grouping key.** Chọn `{job="nightly_reconciliation",environment="prod"}`. Giải thích vì sao không thêm `run_id`, tên Pod hay hostname.

**Bước 2 — Push snapshot mô phỏng thành công.** Dùng PUT ở mục 5 với trạng thái thành công, timestamp, duration và số bản ghi xử lý. Kiểm tra GET `/api/v1/metrics`.

**Bước 3 — Cấu hình scrape.** Thêm job Pushgateway với `honor_labels: true`, chạy `promtool check config` rồi reload qua cơ chế vận hành đang có. Kiểm tra `up{job="pushgateway"}` và các metric của job.

**Bước 4 — Mô phỏng lỗi nghiệp vụ.** PUT một snapshot mới với `batch_last_run_success=0`, cập nhật mọi metric của lần chạy. Xem `ReconciliationLastRunFailed` có điều kiện firing sau `for` không.

**Bước 5 — Mô phỏng bỏ lịch.** Không push thêm; kiểm tra `time()-push_time_seconds` tăng theo thời gian. Dùng ngưỡng ngắn trong lab để quan sát alert age; không đổi ngưỡng production mà chưa kiểm soát.

**Bước 6 — Kiểm tra dọn.** Giả sử job được nghỉ hẳn. Cập nhật/gỡ dashboard và alert kỳ vọng, ngừng scheduler, DELETE đúng nhóm, đọc lại API gateway. Xác nhận nhóm mất và không tự tái xuất hiện.

**Bước 7 — Quan sát dữ liệu lịch sử.** Truy vấn một cửa sổ chứa các lần scrape trước DELETE. Giải thích vì sao dữ liệu cũ còn trong TSDB dù Pushgateway đã xóa group.

**Bước 8 — Đánh giá một thay đổi sai.** Thử thêm một nhãn `run_id` mới ở mỗi lần chạy trên môi trường lab, rồi giải thích sự tăng số group và tác động đến series cardinality. Dọn tất cả các nhóm thử nghiệm bằng đúng grouping key của từng nhóm.

### Câu hỏi kiểm tra nhanh

**1.** Một job 5 giây chạy mỗi đêm, nhưng Prometheus scrape mỗi phút. Có nhất thiết phải dùng Pushgateway?

*Gợi ý:* Không tuyệt đối. Nếu job cấp dịch vụ và không thể được scrape đủ lâu, Pushgateway là lựa chọn phù hợp; nhưng cũng có thể dùng công cụ khác, ví dụ textfile collector khi job gắn với node, hoặc log/event phù hợp với nhu cầu.

**2.** Vì sao không nên DELETE ngay sau mỗi lần job định kỳ chạy xong?

*Gợi ý:* Prometheus có thể chưa kịp scrape; không giữ được kết quả lần gần nhất và không đo được lần push cuối để phát hiện bỏ lịch.

**3.** PUT và POST khác gì đối với các metrics không nằm trong body mới?

*Gợi ý:* PUT thay cả group và loại các metric family không có trong snapshot mới. POST giữ các metric family tên khác.

**4.** Khi DELETE `/metrics/job/example` có tự xóa group `/metrics/job/example/environment/prod` không?

*Gợi ý:* Không. Hai grouping key khác nhau và phải xóa bằng đúng URL.

**5.** `up=1` nhưng `push_time_seconds` cách hiện tại 72 giờ. Bạn suy ra điều gì?

*Gợi ý:* Prometheus scrape được Pushgateway, còn job chưa có push thành công mới trong 72 giờ. Có thể job ngừng chạy, push lỗi hoặc lịch kỳ vọng dài hơn; cần đối chiếu lịch.

**6.** Vì sao một metric `batch_run_finish_timestamp_seconds` nên là Gauge có giá trị Unix time chứ không dùng timestamp kèm theo sample?

*Gợi ý:* Pushgateway từ chối timestamp đính kèm sample; Prometheus dùng thời gian scrape làm thời điểm sample.

**7.** Có nên lưu `run_id` làm grouping key để truy cứu mọi execution?

*Gợi ý:* Thường không. Pushgateway không phải event store; group theo từng execution tạo dữ liệu mồ côi và tăng cardinality. Dùng logs/database cho lịch sử từng lần chạy.

## 15. Checklist triển khai

- [ ] Batch job thực sự ngắn hạn, không scrape ổn định và có ý nghĩa cấp dịch vụ.
- [ ] Đã cân nhắc scrape trực tiếp, Node Exporter textfile collector hoặc logs/events tùy bài toán.
- [ ] Grouping key hữu hạn, ổn định và có owner rõ ràng.
- [ ] Không gắn `run_id`, Pod UID, host động hoặc dữ liệu nhạy cảm vào grouping key.
- [ ] Chọn PUT để thay toàn bộ snapshot kết quả, có đầy đủ trạng thái và thời điểm lần chạy.
- [ ] Client kiểm tra HTTP push response, có log/retry phù hợp và không im lặng bỏ qua lỗi.
- [ ] Prometheus scrape Pushgateway với `honor_labels: true`.
- [ ] Phân biệt `up` của gateway với `batch_last_run_success` của nghiệp vụ.
- [ ] Alert bao phủ thất bại, push quá hạn và metric/group vắng mặt.
- [ ] Giữ nhóm trong vòng đời job định kỳ còn được kỳ vọng chạy.
- [ ] Có quy trình DELETE đúng grouping key khi job/shard/environment đã nghỉ hẳn.
- [ ] Sau DELETE, xác minh qua UI/API Pushgateway và kiểm tra không có nguồn push cũ tái tạo group.
- [ ] Có chính sách quản lý dữ liệu cũ trong TSDB và dashboard/rule sau khi group được dọn.
- [ ] Kiểm soát quyền push/delete, TLS/auth, mạng và tài nguyên của Pushgateway.
- [ ] Theo dõi số group/series, lỗi HTTP, scrape health và ngưỡng tải hệ thống.
- [ ] Có bằng chứng quản trị/kiểm toán cho các thao tác dọn dữ liệu quan trọng.

**Ghi nhớ:** Pushgateway làm cho kết quả của batch job ngắn hạn có thể được Prometheus scrape **sau khi job đã kết thúc**, nhưng nó **không tự biết lúc nào dữ liệu không còn hợp lệ**. Hãy giữ một nhóm ổn định khi cần quan sát kết quả và độ mới của lần chạy gần nhất; hãy xóa đúng group khi job thật sự kết thúc vòng đời hoặc một danh tính không còn được sử dụng. Trong cả hai trường hợp, trách nhiệm thiết kế nhãn, kiểm tra lần push, phát hiện bỏ lịch và dọn dữ liệu thuộc về người vận hành job cùng hệ thống giám sát.

## Tài liệu tham khảo

- [Prometheus — When to use the Pushgateway](https://prometheus.io/docs/practices/pushing/)
- [Prometheus — Pushing metrics](https://prometheus.io/docs/instrumenting/pushing/)
- [Prometheus Pushgateway — README và HTTP API](https://github.com/prometheus/pushgateway)
- [Prometheus — Configuration, scrape và honor_labels](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/)
- [Prometheus Node Exporter — Textfile collector](https://github.com/prometheus/node_exporter#textfile-collector)
