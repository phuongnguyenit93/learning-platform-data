# API quản trị snapshot hoặc xóa dữ liệu: điều kiện bật, phạm vi và hậu quả

Prometheus đang lưu metrics phục vụ điều tra sự cố, dashboard Grafana và alerting rules. Ổ đĩa sắp đầy; một thành viên đề xuất “gọi API xóa metrics cũ cho nhanh”. Một người khác muốn sao lưu dữ liệu để chuyển máy bằng API snapshot. Hai thao tác đều nằm trong **TSDB Admin API**, nhưng có rủi ro và hậu quả rất khác nhau: **snapshot tạo một bản dữ liệu để sao lưu**, còn **delete_series đánh dấu các samples được chọn là đã xóa khỏi tập dữ liệu truy vấn được**, với khả năng mất lịch sử giám sát cần thiết.

Bài học này thuộc chương **HTTP API** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Nó kết nối vòng đời metrics (scrape → TSDB → PromQL → recording/alerting rules → Grafana) với thao tác quản trị dữ liệu. Mục tiêu không phải khuyến khích gọi API xóa trên production; mục tiêu là **hiểu điều kiện kích hoạt, quyền truy cập, phạm vi thao tác, cách kiểm tra trước và sau, hậu quả/giới hạn phục hồi**, và biết khi nào nên chọn cách vận hành an toàn khác.

> **Phân loại rủi ro:** mọi lệnh POST/PUT đến <code>/api/v1/admin/tsdb/*</code> trong bài chỉ là **ví dụ cho máy lab cô lập**. Chúng **không được thực thi trên hệ thống đang chạy** bởi tài liệu này. Với production, cần xác nhận instance, backup, người duyệt thay đổi, nhãn/time range cụ thể, tác động downstream và kế hoạch khôi phục trước khi thực hiện thao tác có thể mất dữ liệu.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt HTTP API chỉ đọc với TSDB Admin API có quyền thay đổi dữ liệu.
2. Nêu đúng flag <code>--web.enable-admin-api</code>, trạng thái mặc định, và khác biệt với <code>--web.enable-lifecycle</code>.
3. Đọc các endpoint <code>snapshot</code>, <code>delete_series</code>, <code>clean_tombstones</code>, method, tham số và phản hồi.
4. Giải thích <code>skip_head</code> và sự khác biệt giữa TSDB blocks đã compact với dữ liệu đang nằm trong head/WAL.
5. Thiết kế một quy trình backup có xác minh: tạo snapshot → kiểm tra thư mục → copy ra nơi lưu độc lập → thử restore.
6. Dự đoán phạm vi xóa khi dùng <code>match[]</code>, <code>start</code>, <code>end</code>; hiểu hậu quả nếu bỏ giới hạn thời gian.
7. Phân biệt xóa logic bằng tombstone với làm sạch dữ liệu vật lý qua <code>clean_tombstones</code>/compaction.
8. Hiểu vì sao xóa tại Prometheus **không tự xóa** bản sao ở remote storage, replica, snapshots và backups.
9. Biết vì sao một series có thể vẫn xuất hiện trong metadata dù samples đã được đánh dấu xóa.
10. Xác minh tác động tới Grafana, recording/alerting rules, truy vấn PromQL, cardinality và dữ liệu kiểm toán.
11. Dùng các API chỉ đọc để điều tra một thay đổi **trước khi** cho phép thao tác ghi.
12. Thiết kế runbook với quyền quản trị tối thiểu, giám sát, kiểm chứng, rollback và phương án thay thế.

## 2. Phạm vi: TSDB local của một Prometheus server

Prometheus có TSDB riêng lưu time series theo **metric name + bộ nhãn**, và mỗi series có nhiều samples theo thời gian:

~~~text
http_requests_total{
  service="checkout",
  environment="prod",
  job="checkout-api",
  instance="pod-a"
}

2026-12-01T12:00:00Z  1000
2026-12-01T12:00:15Z  1017
2026-12-01T12:00:30Z  1031
~~~

Đó là một Counter **gồm các snapshots tích lũy** qua các lần scrape. Thao tác xóa samples trong một khoảng thời gian có thể làm mất cơ sở tính <code>rate()</code>, <code>increase()</code>, cảnh báo tỷ lệ lỗi và biểu đồ lịch sử. Việc xóa chỉ một vài samples còn có thể tạo **lỗ hổng dữ liệu** ở giữa cửa sổ tính toán.

TSDB local gồm hai miền cần phân biệt:

| Thành phần | Chức năng | Hệ quả đối với snapshot/xóa |
|---|---|---|
| **Head** | Dữ liệu gần đây đang được ghi, thường ở bộ nhớ và các head chunks | Có thể được bao gồm khi tạo snapshot; <code>skip_head=true</code> cố ý bỏ phần này |
| **WAL** | Nhật ký ghi giúp TSDB phục hồi dữ liệu head khi server restart | Không xem copy file tùy tiện khi server chạy là backup nhất quán |
| **Persistent blocks** | Các khối dữ liệu trên disk với index/chunks/metadata | Snapshot sao lưu blocks; tombstones có thể đánh dấu samples trong blocks đã xóa |
| **Tombstones** | Thông tin khoảng samples bị xóa logic | Query có thể không còn thấy samples, nhưng dữ liệu vật lý chưa nhất thiết được thu hồi |
| **Compaction/cleanup** | Hợp nhất blocks, xử lý phần bị xóa và retention | Chi phí I/O/disk có thể tăng trong thời gian chạy |

**Phạm vi thao tác là TSDB của Prometheus instance nhận request**, không mặc nhiên bao trùm toàn bộ hệ thống giám sát nếu có hai Prometheus HA replicas, Thanos/Mimir/Cortex/VictoriaMetrics, remote write/read, dữ liệu Grafana hay snapshot ở nơi khác.

## 3. Một bảng phân loại API để tránh gọi nhầm

| Nhóm API | Ví dụ endpoint | Method điển hình | Gây thay đổi TSDB? |
|---|---|---|---|
| Truy vấn mẫu | <code>/api/v1/query</code>, <code>/api/v1/query_range</code> | GET/POST tùy endpoint | Không |
| Khảo sát series/labels | <code>/api/v1/series</code>, <code>/api/v1/labels</code>, <code>/api/v1/label/.../values</code> | GET (một số hỗ trợ POST) | Không |
| Trạng thái TSDB | <code>/api/v1/status/tsdb</code> | GET | Không |
| Snapshot | <code>/api/v1/admin/tsdb/snapshot</code> | **POST/PUT** | **Có: tạo snapshot trên disk** |
| Xóa theo selector/time range | <code>/api/v1/admin/tsdb/delete_series</code> | **POST/PUT** | **Có: đánh dấu dữ liệu bị xóa** |
| Làm sạch tombstones | <code>/api/v1/admin/tsdb/clean_tombstones</code> | **POST/PUT** | **Có: viết lại/xóa phần dữ liệu trên disk** |
| Reload config | <code>/-/reload</code> | POST/PUT | Thay config/rules đang áp dụng, **không phải delete_series** |

Điểm phân biệt: **<code>/api/v1/series</code> chỉ liệt kê series metadata; nó không phải API xóa series**. Cũng không có lý do dùng HTTP <code>DELETE</code> trên <code>/api/v1/series</code> theo API Prometheus hiện đại. Hãy dựa vào method và endpoint **được tài liệu phiên bản đang chạy hỗ trợ**.

## 4. Điều kiện bật: <code>--web.enable-admin-api</code>

TSDB Admin API **tắt mặc định**. Muốn sử dụng snapshot/delete/clean qua HTTP, tiến trình Prometheus phải được khởi động với:

~~~text
--web.enable-admin-api
~~~

Đây là **command-line flag của tiến trình Prometheus**, không phải một <code>scrape_config</code> hoặc thuộc tính <code>global:</code> trong <code>prometheus.yml</code>. Tùy cách triển khai, flag có thể được khai báo ở systemd unit, tham số container hoặc cấu hình deployment/Prometheus Operator tương thích.

So sánh:

| Flag | Mặc định | Mở quyền nào? |
|---|---|---|
| <code>--web.enable-admin-api</code> | **false** | Bật TSDB Admin APIs như snapshot, delete_series, clean_tombstones |
| <code>--web.enable-lifecycle</code> | **false** | Bật management endpoints <code>/-/reload</code> và <code>/-/quit</code> |

**Bật lifecycle không đồng nghĩa đã bật admin API**, và ngược lại. Các endpoint admin không tự được bảo vệ bằng một quy trình xác nhận thứ hai sau khi bật flag; truy cập HTTP cần được kiểm soát ở lớp xác thực/phân quyền/network.

### Xác minh flag đang áp dụng

Trên một Prometheus instance được phép đọc, có thể kiểm tra **trạng thái flags**:

~~~bash
# Chỉ đọc; trả trạng thái command-line flags đang có hiệu lực.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'
~~~

Trong kết quả, tìm khóa <code>web.enable-admin-api</code> và <code>web.enable-lifecycle</code>. Tên/kiểu biểu diễn ở JSON phụ thuộc bản server. Endpoint status phản ánh **server mà URL đang kết nối tới**; nếu có reverse proxy hoặc nhiều replicas, đừng suy ra mọi instance đều giống nhau.

Với production, **không bật flag chỉ để “thử xem API chạy không”**. Bật flag là mở thêm một bề mặt thay đổi dữ liệu; cần thay đổi được phê duyệt, bảo vệ network và ghi nhận audit ở reverse proxy/hệ thống quản trị.

## 5. Mô hình an toàn truy cập

Prometheus HTTP endpoints chứa dữ liệu quan sát hạ tầng và có thể gây ảnh hưởng availability; tài liệu bảo mật của Prometheus **không khuyến nghị mở API trực tiếp ra Internet công khai**.

Các lớp bảo vệ nên có:

1. **Network isolation:** chỉ cho truy cập admin API từ management network hoặc một môi trường kiểm soát; tránh expose cổng quản trị qua public load balancer.
2. **Authentication và authorization:** reverse proxy/API gateway hoặc cơ chế HTTP TLS/auth được triển khai đúng phiên bản; chỉ nhân sự có trách nhiệm mới được phép thực hiện POST/PUT mutating requests.
3. **TLS:** bảo vệ dữ liệu/query/credentials trên đường truyền; kiểm tra chứng chỉ thay vì vô hiệu hóa xác minh TLS để tiện thao tác.
4. **Phân quyền theo hành động nếu có gateway:** người cần xem dashboards không nên tự nhiên được quyền xóa TSDB.
5. **Change approval:** ghi instance, namespace/cluster, selector, mốc thời gian, mục tiêu, owner và ticket/incident trước khi thao tác.
6. **Audit trail:** lưu danh tính người/automation đã thực hiện, thời điểm, method, path, response và phạm vi được phê duyệt; không ghi token bí mật vào log.
7. **Giới hạn tác động:** kiểm tra quyền trên backup bucket/disk, dung lượng, rate limits và hạ tầng mạng.
8. **Kiểm chứng điều kiện:** không tin rằng có quyền GET API thì cũng hợp lý để được POST/PUT xóa.

Trong một deployment mà mọi request tới Prometheus đi chung một reverse proxy không phân quyền riêng theo endpoint/method, **bật admin API có thể cho mọi người được truy cập HTTP tới server khả năng thay đổi dữ liệu**. Đây là rủi ro cần xử lý trước khi đưa flag lên môi trường dùng chung.

## 6. Sơ đồ quyết định an toàn

~~~mermaid
flowchart TD
    A["Nhu cầu quản trị dữ liệu TSDB"] --> B{"Cần backup hay xóa?"}
    B -->|Backup| C["Đánh giá snapshot<br/>head, disk, scope"]
    B -->|Xóa| D["Xác nhận lý do<br/>series + time range"]
    C --> E["Approval & quyền hạn<br/>admin API chỉ trong mạng tin cậy"]
    D --> F["Preview bằng GET API<br/>và lưu bằng chứng"]
    F --> G["Backup/snapshot có thể khôi phục<br/>và kế hoạch rollback"]
    G --> E
    E --> H{"Môi trường lab hoặc thay đổi được duyệt?"}
    H -->|Chưa| I["Dừng: chỉ tiếp tục điều tra read-only"]
    H -->|Đã duyệt| J["Gọi POST/PUT đúng API<br/>giám sát phản hồi"]
    J --> K["Readback bằng query/API/disk<br/>kiểm tra downstream"]
    K --> L["Xác nhận và đóng change<br/>hoặc khôi phục có kiểm soát"]
~~~

**Dừng ở bước đọc và chuẩn bị** nếu không biết rõ selector đang match bao nhiêu series, không có khả năng restore, thiếu dung lượng cho snapshot, chưa hiểu topology remote/HA, hoặc không có quyền phê duyệt thao tác xóa.

## 7. Snapshot API: chức năng và response

Endpoint:

~~~http
POST /api/v1/admin/tsdb/snapshot
PUT /api/v1/admin/tsdb/snapshot
~~~

Ví dụ **minh họa trên lab cô lập đã bật admin API**:

~~~bash
# MUTATING: chỉ chạy trên LAB được phép; KHÔNG chạy ở production.
curl -fsS -X POST 'http://127.0.0.1:9090/api/v1/admin/tsdb/snapshot'
~~~

Phản hồi thành công có dạng:

~~~json
{
  "status": "success",
  "data": {
    "name": "20261206T030000Z-EXAMPLE"
  }
}
~~~

Chuỗi <code>EXAMPLE</code> chỉ là minh họa; giá trị thật do Prometheus sinh. Tên trả về là **tên thư mục snapshot**, không phải dữ liệu metrics nhúng trong HTTP response. Snapshot nằm dưới:

~~~text
<storage.tsdb.path>/snapshots/<data.name>
~~~

Nếu server sử dụng <code>--storage.tsdb.path=/prometheus</code>, một ví dụ đường dẫn bên trong container là:

~~~text
/prometheus/snapshots/<data.name>
~~~

Điều cần nhớ:

- API **tạo snapshot ở phía server**; curl trên laptop không tự tải tất cả block files về laptop.
- Snapshot bao phủ **dữ liệu của TSDB local tại thời điểm snapshot**, không thể đưa <code>match[]</code> vào để yêu cầu snapshot chỉ một service như delete_series.
- Phản hồi JSON báo thành công **chưa đủ chứng minh** đã sao lưu an toàn sang một nơi độc lập với ổ đĩa/node.
- Phải xác minh thư mục có dữ liệu, có quyền truy cập để copy, đủ dung lượng và có quy trình restore thử nghiệm.
- Snapshots cũng phải có retention và kiểm soát truy cập riêng; nếu để mãi trong chính data directory, chúng có thể chiếm thêm dung lượng và khiến sự cố gần đầy đĩa trầm trọng hơn.

## 8. <code>skip_head</code>: một thay đổi nhỏ nhưng có thể mất dữ liệu mới

Snapshot API hỗ trợ query parameter:

~~~http
POST /api/v1/admin/tsdb/snapshot?skip_head=true
~~~

Ý nghĩa:

- **Không dùng <code>skip_head</code> hoặc đặt <code>false</code>:** yêu cầu snapshot bao gồm phần dữ liệu hiện có trong head theo cơ chế snapshot của Prometheus.
- **Đặt <code>skip_head=true</code>:** bỏ qua dữ liệu **chỉ đang nằm trong head, chưa được compact thành persistent block**; snapshot vì vậy có thể **thiếu dữ liệu gần hiện tại**.

Ví dụ:

~~~bash
# MUTATING: minh họa nếu chủ động chấp nhận thiếu phần head.
curl -fsS -X POST 'http://127.0.0.1:9090/api/v1/admin/tsdb/snapshot?skip_head=true'
~~~

<code>skip_head=true</code> có thể phù hợp nếu mục tiêu backup là những blocks đã ổn định trên disk, muốn giảm chi phí xử lý phần head và **chấp nhận khoảng dữ liệu bị bỏ**. Nó **không phù hợp** khi yêu cầu recovery point gần sát hiện tại và không thể mất metrics vài giờ gần nhất.

Thời gian head cụ thể có thể thay đổi theo lịch compaction, version và workload; không tự hứa rằng bật skip_head “chỉ mất tối đa 5 phút”. Hãy kiểm tra min/max timestamps của các blocks được snapshot và so với yêu cầu RPO.

### Snapshot và copy thư mục trực tiếp khác nhau

Nếu copy <code>/prometheus/data</code> tùy tiện khi TSDB đang ghi, bạn có thể có các files ở những mốc trạng thái không nhất quán. Tài liệu storage khuyến nghị dùng **snapshot** cho backup. Khi copy dữ liệu backup, cần tránh lấy đồng thời các thư mục WAL/head đang biến động rồi coi là một snapshot nhất quán.

Một bản backup có giá trị khi **đọc được, độc lập với node hiện tại và restore được**. Chỉ có <code>data.name</code> mà không thể copy/restore là chưa đáp ứng yêu cầu khôi phục.

## 9. Hậu quả của snapshot: không tự động là “backup đã xong”

| Rủi ro | Cơ chế | Cách kiểm soát |
|---|---|---|
| Đầy disk | Snapshot tạo/cập nhật cấu trúc files ở data dir, tăng chi phí lưu trữ | Dự trù dung lượng và giám sát disk trước/sau |
| Backup chung failure domain | Snapshot còn trên cùng PV/host | Copy sang storage độc lập, kiểm tra checksum/objects |
| Thiếu dữ liệu gần nhất | Dùng <code>skip_head=true</code> | Chốt RPO và kiểm tra coverage của blocks |
| Bảo mật metadata | Labels có thể chứa thông tin hạ tầng hoặc dữ liệu không phù hợp | Giới hạn quyền truy cập, mã hóa, retention |
| Gián đoạn hiệu năng | Snapshot/backup copy chiếm I/O/bandwidth | Chọn khung giờ, giới hạn concurrency và giám sát |
| Tưởng rằng remote data cũng được backup | Snapshot chỉ là TSDB local của instance | Lập chiến lược riêng cho long-term remote store/HA |
| Restore chưa kiểm chứng | Chỉ kiểm tra HTTP success | Định kỳ test restore vào môi trường cô lập |
| Snapshot cũ nằm lại | Không có lifecycle riêng | Xác định chính sách xóa snapshot an toàn sau khi đã có bản backup kiểm chứng |

**Snapshot không ngăn các lần scrape tiếp theo**, không đóng băng cả hệ thống Prometheus để tạo một ảnh của Grafana/Alertmanager/ConfigMap cùng lúc. Nếu mục tiêu là disaster recovery đầy đủ, ngoài TSDB cần sao lưu cấu hình Prometheus, rule files, alert routing, dashboard definitions, secrets theo cơ chế quản trị riêng và chính sách phù hợp.

## 10. Checklist khôi phục từ snapshot

Khi cần restore, ưu tiên một runbook kiểm soát thay vì lệnh copy-paste phá dữ liệu đang chạy:

1. **Xác định nguồn:** snapshot ID, vị trí backup ngoài node, ngày tạo, version Prometheus, min/max thời gian và retention.
2. **Xác định đích:** một Prometheus **cô lập**, đang stop hoặc chưa khởi động, dùng một **TSDB path mới rỗng**.
3. **Bảo toàn bản gốc:** không ghi đè trực tiếp lên TSDB production đang hoạt động.
4. **Chuẩn bị blocks:** sao chép các block directories của snapshot theo định dạng tài liệu storage, bảo đảm ownership/permissions và **không trộn các blocks chồng lấp tùy tiện**.
5. **Tránh head/WAL không nhất quán:** đừng giả định có thể ghép WAL live từ một thời điểm khác vào snapshot blocks một cách an toàn.
6. **Khởi động đích:** chạy version tương thích, xem logs lỗi TSDB/compaction và readiness.
7. **Đối chiếu:** query một số metrics/time ranges quan trọng với expected, đặc biệt recording rule samples, buckets, nhãn <code>job/instance/service</code> và các khoảng đã biết có traffic.
8. **Kiểm thử RPO/RTO:** dữ liệu có tới thời điểm cam kết không, khôi phục có đủ nhanh cho nhu cầu không?
9. **Diễn tập failover:** nếu cần chuyển Grafana/alerts sang đích, có kế hoạch DNS/datasource/Alertmanager tránh duplicate paging.
10. **Lưu log change:** thành công, giới hạn, khoảng thiếu và cách hoàn nguyên.

Tài liệu này **không đưa lệnh xóa/copy trực tiếp lên TSDB production đang chạy** vì cấu trúc blocks và thời điểm thay đổi là những yếu tố phải được kiểm tra theo môi trường cụ thể.

## 11. Delete Series API: không phải delete metric ở exporter

Endpoint:

~~~http
POST /api/v1/admin/tsdb/delete_series
PUT /api/v1/admin/tsdb/delete_series
~~~

Nó **đánh dấu samples của những series match selector trong một khoảng thời gian được chỉ định là đã xóa khỏi truy vấn TSDB local**. Nó không sửa code instrumentation, không xóa <code>Meter</code> trong Spring Boot, không thay scrape/discovery configuration và không ngăn một target tiếp tục phát cùng metric name.

### Các tham số

| Tham số | Bắt buộc? | Ý nghĩa | Rủi ro |
|---|---|---|---|
| <code>match[]</code> | **Có, ít nhất một** | PromQL series selector xác định tập series bị tác động | Selector quá rộng match hàng nghìn/millions series |
| <code>start</code> | Không | Mốc bắt đầu xóa, chấp nhận RFC3339 hoặc Unix timestamp | Bỏ đi nghĩa là bắt đầu từ mốc nhỏ nhất có thể |
| <code>end</code> | Không | Mốc kết thúc xóa, RFC3339 hoặc Unix timestamp | Bỏ đi nghĩa là tới mốc lớn nhất có thể |

**Nguy hiểm:** nếu không truyền <code>start</code> lẫn <code>end</code>, API có thể xóa **toàn bộ lịch sử samples của các series đã match** trong TSDB local. Cố định selector không đủ an toàn nếu metric chứa dữ liệu lịch sử cần bảo toàn.

Chính sách thực hành nên là **luôn cung cấp cả start và end** cho một thao tác xóa có thời hạn; yêu cầu xóa toàn bộ lịch sử phải có change approval riêng, không thực hiện vì quên tham số.

### Ví dụ đối chiếu phạm vi

| Selector/time range | Kết quả có thể tác động |
|---|---|
| <code>match[]=http_requests_total</code> + bỏ start/end | **Mọi labels** của metric và **mọi thời gian** hiện lưu |
| <code>match[]={__name__="http_requests_total",job="api"}</code> | Mọi series metric của job api, vẫn rất rộng |
| <code>match[]={__name__="lab_requests_total",job="admin-api-lab",instance="sandbox-a"}</code> | Chỉ labelsets match ba điều kiện; vẫn cần start/end |
| <code>start=2026-12-01T10:00:00Z</code> + <code>end=2026-12-01T10:05:00Z</code> | Chỉ đoạn thời gian chỉ định của series match |

Một <code>match[]</code> là **series selector**, không phải tên file. Việc ghi <code>{job="api"}</code> có thể match **tất cả metrics của job**, không chỉ một metric; hãy thêm <code>__name__</code> khi muốn giới hạn tên metric cụ thể.

### Lặp <code>match[]</code>

API cho phép nhiều đối số <code>match[]</code>. Chúng được dùng để chọn các tập series theo từng selector; **không được giả định** rằng gửi hai selector là “AND hai điều kiện” để thu hẹp phạm vi. Để yêu cầu một labelset thỏa đồng thời job và instance, hãy đưa chúng **trong cùng một selector**:

~~~promql
{__name__="lab_requests_total",job="admin-api-lab",instance="sandbox-a"}
~~~

Điều này đặc biệt quan trọng trong automation. Nhiều selectors có thể làm **mở rộng** phạm vi tác động, không phải giảm phạm vi như một filter chain.

## 12. Ví dụ chỉ đọc để preview trước khi xóa

Thao tác đầu tiên phải là **đọc** và ghi nhận evidence. Trên một Prometheus giả định có job <code>admin-api-lab</code>, query:

~~~bash
# READ-ONLY: liệt kê labelsets match cùng selector.
# -g tắt curl URL globbing, hữu ích khi tên query parameter có [].
curl -g -fsS --get 'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]={__name__="lab_requests_total",job="admin-api-lab",instance="sandbox-a"}' \
  --data-urlencode 'start=2026-12-01T10:00:00Z' \
  --data-urlencode 'end=2026-12-01T10:05:00Z'
~~~

Kiểm tra <code>data</code> trả danh sách **labelsets**, ví dụ:

~~~json
{
  "status": "success",
  "data": [
    {
      "__name__": "lab_requests_total",
      "job": "admin-api-lab",
      "instance": "sandbox-a"
    }
  ]
}
~~~

Đây là **JSON minh họa**, không phải kết quả đã chạy. Một endpoint metadata cho biết có series matching, **không bảo đảm có samples trong đúng khoảng**, đặc biệt sau các thao tác xóa. Vì vậy phải query cả mẫu thực:

~~~bash
# READ-ONLY: xem raw Counter tại một timestamp nằm trong cửa sổ mong muốn.
curl -fsS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=lab_requests_total{job="admin-api-lab",instance="sandbox-a"}' \
  --data-urlencode 'time=2026-12-01T10:03:00Z'
~~~

Hoặc dùng <code>/api/v1/query_range</code> với <code>start/end/step</code> để kiểm tra mẫu qua nhiều thời điểm; lưu baseline đầu vào làm bằng chứng cho readback. **Đừng coi preview metadata là dry-run có bảo đảm xóa đúng số samples** — admin endpoint không có chế độ dry-run tích hợp tương đương.

## 13. Ví dụ Delete Series chỉ dành cho lab, cần xác nhận trước

Sau khi đã có dữ liệu thực trong lab, snapshot backup riêng, selector match đúng một series và phê duyệt phạm vi, một lệnh minh họa là:

~~~bash
# MUTATING / DANGEROUS: CHỈ LAB CÔ LẬP. KHÔNG chạy trên production.
# --get đặt tham số vào query string, -X POST giữ HTTP method là POST.
# Chỉ gửi MỘT request; -w in HTTP status của chính request này.
curl -g -sS -o /dev/null -w '%{http_code}\n' -X POST --get \
  --data-urlencode 'match[]={__name__="lab_requests_total",job="admin-api-lab",instance="sandbox-a"}' \
  --data-urlencode 'start=2026-12-01T10:00:00Z' \
  --data-urlencode 'end=2026-12-01T10:05:00Z' \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/delete_series'
~~~

Đối với API Prometheus được tài liệu mô tả, thành công trả HTTP **<code>204 No Content</code>** (body rỗng). Vì vậy ví dụ sử dụng <code>-w</code> để in mã phản hồi của **chính request duy nhất**. Sau đó chỉ dùng GET API để readback; không gửi lại DELETE/POST chỉ vì muốn xem status code. Không dùng <code>curl -I</code> (HEAD) để suy ra thao tác xóa thành công.

### Không bỏ tham số thời gian khi copy-paste

~~~text
NGUY HIỂM:
POST /api/v1/admin/tsdb/delete_series?match[]=http_requests_total

An toàn hơn về phạm vi (vẫn là MUTATING):
POST /api/v1/admin/tsdb/delete_series
  match[]={__name__="lab_requests_total",job="admin-api-lab",instance="sandbox-a"}
  start=<RFC3339 đã xác minh>
  end=<RFC3339 đã xác minh>
~~~

Ngay cả với selector chính xác và thời gian hẹp, thao tác vẫn **làm mất khả năng truy vấn những samples đã được đánh dấu xóa**; không có nút undo chung bảo đảm phục hồi tức thì.

## 14. Xóa được chọn không ngăn việc scrape tiếp tục

Một lỗi vận hành điển hình:

1. Nhóm vận hành xóa lịch sử metric <code>http_requests_total{job="api"}</code> ở TSDB.
2. Exporter vẫn phát <code>http_requests_total</code> tại <code>/metrics</code> mỗi 15 giây.
3. Prometheus tiếp tục scrape và tạo các **samples mới** sau khoảng đã xóa.
4. Grafana có thể lại nhìn thấy metric sau ít phút, khiến người thực hiện tưởng delete_series “không hoạt động”.

**Delete_series là thao tác trên dữ liệu đã lưu**, không phải rule lọc dữ liệu tương lai. Nếu thực sự muốn ngừng ingest một metric hoặc giảm cardinality, cần sửa instrumentation, <code>metric_relabel_configs</code>, scrape targets hoặc pipeline một cách có kiểm soát, rồi để retention/compaction xử lý lịch sử theo chính sách.

Trong trường hợp dữ liệu nhãn sai hoặc nhạy cảm đã xuất hiện:

- Ngăn việc ingest tiếp tục tại nguồn/pipeline.
- Đánh giá phạm vi dữ liệu tại các hệ thống local, remote, backups, snapshots và replicas.
- Chỉ xóa theo quy trình bảo mật/tuân thủ phù hợp; đừng tuyên bố đã “xóa ở mọi nơi” sau một lệnh local API.

## 15. Tombstones: tại sao <code>204</code> không có nghĩa disk đã trống?

Khi gọi <code>delete_series</code>, Prometheus có thể ghi **tombstones** biểu thị những đoạn dữ liệu được coi là đã xóa. Query engine loại bỏ chúng khỏi kết quả, nhưng các chunk files có thể vẫn chứa phần dữ liệu gốc trên disk cho tới khi compaction hoặc cleanup phù hợp xử lý.

~~~text
Trước delete_series:
TSDB block → chunks giữ [t1, t2, t3, t4, t5]
PromQL query → thấy những samples hợp lệ trong cửa sổ

Sau delete_series trên [t2, t4]:
TSDB block + tombstones báo samples thuộc [t2, t4] bị loại
PromQL query → không dùng samples đã đánh dấu xóa
Disk → không nhất thiết giảm bytes ngay

Sau compaction hoặc clean_tombstones:
Các block/chunks liên quan được dọn theo cơ chế TSDB
Disk → có thể thu hồi dung lượng, tùy kích thước và điều kiện
~~~

Điều này dẫn tới ba khái niệm:

| Tác động | Sau <code>delete_series</code> | Sau cleanup/compaction |
|---|---|---|
| Khả năng query samples bị chọn | **Bị loại** khỏi tập dữ liệu dùng cho query | Tiếp tục bị loại |
| Bytes bị chiếm bởi chunk gốc | **Có thể còn** | Có thể được thu hồi |
| Label metadata của series | **Có thể vẫn xuất hiện** | Không có bảo đảm biến mất ngay theo API contract |
| Bản sao ở remote storage/backup | Không bị xóa bởi local API | Vẫn không bị xóa bởi local cleanup |
| Samples tương lai từ scrape | Vẫn có thể được ghi | Vẫn có thể được ghi |

Nếu chỉ cần giảm dung lượng disk ngay, <code>delete_series</code> **không phải một nút giải phóng dung lượng tức thời**. Hãy xem retention, số series đang ingest, độ lớn WAL/head, compaction và disk headroom trước.

## 16. Clean Tombstones API: bước làm sạch vật lý riêng biệt

Endpoint:

~~~http
POST /api/v1/admin/tsdb/clean_tombstones
PUT /api/v1/admin/tsdb/clean_tombstones
~~~

Thao tác này không nhận <code>match[]</code> hay time range; nó kích hoạt xử lý dữ liệu đã bị đánh dấu xóa và làm sạch tombstones trên TSDB local. Khi thành công, trả HTTP **204 No Content**.

Ví dụ **CHỈ LAB** đã có một thao tác <code>delete_series</code> được phê duyệt:

~~~bash
# MUTATING / DANGEROUS: chỉ lab cô lập, sau khi backup và có disk headroom.
curl -sS -o /dev/null -w '%{http_code}\n' -X POST \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/clean_tombstones'
~~~

**Đừng gọi chỉ vì API xóa trả 204.** Trong nhiều tình huống, bạn có thể để compaction xử lý tombstones theo chu kỳ và tránh I/O spike. Trước một lần clean thủ công, cân nhắc:

- Khối lượng dữ liệu bị xóa và số blocks ảnh hưởng.
- Dung lượng đĩa còn trống đủ để rewrite/compact blocks không?
- CPU, I/O và các truy vấn đang chạy có bị cạnh tranh tài nguyên?
- Cơ chế lưu trữ (local SSD, PVC, container) có hỗ trợ các thao tác file của Prometheus phù hợp không?
- Có lịch backup, compaction hoặc remote shipper chạy cùng thời điểm không?
- Đã ghi nhận rollback và phương án phục hồi nếu thao tác không hoàn tất?

Một lệnh <code>clean_tombstones</code> không phải thủ thuật rẻ tiền “chạy nhiều lần để dọn nhanh”; nếu chưa có tombstones cần dọn, nó có thể không mang lại lợi ích đáng kể.

## 17. Metadata vẫn hiện sau khi xóa: phân biệt chỉ mục và samples

Tài liệu API của Prometheus nêu rõ: xóa samples bằng <code>delete_series</code> **không nhất thiết ngăn series metadata xuất hiện trong các truy vấn metadata**, kể cả sau khi clean tombstones.

Ví dụ:

~~~bash
# READ-ONLY: xem các labelsets theo selector và khoảng thời gian.
curl -g -fsS --get 'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]={__name__="lab_requests_total",job="admin-api-lab"}' \
  --data-urlencode 'start=2026-12-01T10:00:00Z' \
  --data-urlencode 'end=2026-12-01T10:05:00Z'
~~~

Nếu metadata vẫn có tên metric sau khi xóa, **không thể chỉ nhìn kết quả này để kết luận delete thất bại**. Cần:

1. Ghi nhận snapshot/readback của **raw sample query** trước thay đổi.
2. Query raw samples trong **đúng time range bị xóa** sau thay đổi.
3. Query một khoảng **ngoài phạm vi xóa** để xác minh dữ liệu còn được giữ.
4. Kiểm tra TSDB/logs/compaction để hiểu mức hoàn tất vật lý.
5. Xem các replicas/remote endpoints riêng nếu dashboard đọc nhiều nguồn.

### Không dùng query hiện tại để chứng minh lịch sử đã xóa

~~~promql
lab_requests_total{job="admin-api-lab"}
~~~

Instant query tại hiện tại có thể trả series do exporter đã được scrape lại; nó **không kiểm tra** đoạn lịch sử bạn vừa xóa. Hãy dùng query_range với <code>start/end</code> cụ thể và xét samples/timestamps; đừng dựa duy nhất vào việc một tên metric còn/không còn trong autocomplete của Grafana.

## 18. Readback bằng query_range: kiểm tra cả phần đã xóa lẫn phần giữ lại

Giả sử phạm vi được duyệt là 10:00–10:05 UTC ngày 1/12/2026:

~~~bash
# READ-ONLY: xem dữ liệu trong cửa sổ đã xử lý.
curl -fsS --get 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=lab_requests_total{job="admin-api-lab",instance="sandbox-a"}' \
  --data-urlencode 'start=2026-12-01T10:00:00Z' \
  --data-urlencode 'end=2026-12-01T10:05:00Z' \
  --data-urlencode 'step=15s'

# READ-ONLY: kiểm tra đoạn ngoài scope, ví dụ 10:10–10:15 UTC.
curl -fsS --get 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=lab_requests_total{job="admin-api-lab",instance="sandbox-a"}' \
  --data-urlencode 'start=2026-12-01T10:10:00Z' \
  --data-urlencode 'end=2026-12-01T10:15:00Z' \
  --data-urlencode 'step=15s'
~~~

**Lưu ý về instant selectors trong query_range:** tại mỗi evaluation timestamp, một instant selector có thể dùng sample gần nhất **theo lookback**. Vì vậy, nếu vừa xóa samples trong một cửa sổ hẹp, query_range vẫn có thể hiển thị giá trị cũ kéo từ sample trước khoảng xóa ở một số timestamp. Điều này không nhất thiết chứng minh sample gốc trong cửa sổ còn tồn tại.

Để xác minh chính xác hơn, kết hợp:

- <code>query_range</code> kiểm tra giá trị biểu đồ và xem timestamps được trả.
- Range selector PromQL <code>lab_requests_total{...}[5m]</code> qua instant query tại mốc đã chọn để xem **raw samples trong cửa sổ**, tránh nhầm sample được lookback reuse.
- So sánh dữ liệu baseline đã ghi trước thay đổi và kiểm tra cả hai biên.
- Xem query range step có đủ mịn so với scrape interval không.

Trong Grafana, ghi rõ việc một panel có thể interpolation/step/lookback; visual gap và số samples gốc không luôn trùng nhau tuyệt đối.

## 19. Hậu quả với Counter, histogram và PromQL

Xóa samples của một Counter có thể thay đổi:

~~~promql
rate(http_requests_total[5m])
increase(http_requests_total[1h])
resets(http_requests_total[1h])
~~~

Tùy lượng dữ liệu còn lại, rate có thể trở nên rỗng khi không đủ **hai samples**, hoặc được tính từ tập samples thưa hơn. Prometheus nhận diện Counter resets trên những mẫu **còn được chọn**, không thể phục hồi những biến động đã bị xóa.

Với classic histogram:

~~~text
http_request_duration_seconds_bucket{le="0.1",...}
http_request_duration_seconds_bucket{le="0.3",...}
http_request_duration_seconds_bucket{le="+Inf",...}
http_request_duration_seconds_count{...}
http_request_duration_seconds_sum{...}
~~~

Nếu xóa chỉ các <code>_bucket</code> của một thời đoạn mà giữ <code>_count</code>/<code>_sum</code>, kết quả <code>histogram_quantile()</code> có thể sai/rỗng, còn mean từ sum/count vẫn có dữ liệu. Ngược lại, xóa <code>_count</code> mà giữ buckets có thể làm tỷ lệ latency SLO sai vì numerator và denominator không còn cùng coverage.

### Ví dụ tác động lên alert

~~~promql
histogram_quantile(
  0.95,
  sum by (service, environment, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
) > 0.8
~~~

Nếu dữ liệu buckets biến mất, expression có thể **không trả element**; alert đang Pending có thể reset, alert đang Firing có thể Resolved hoặc bước vào thời gian giữ theo <code>keep_firing_for</code>. Điều đó **không có nghĩa latency thực sự đã hồi phục**. Sau thao tác xóa, phải theo dõi cả scrape health/rule evaluation và nêu rõ tính sẵn có của telemetry trong incident timeline.

## 20. Hậu quả với recording rules và alerting rules

Recording rule thường tổng hợp raw metrics theo lịch:

~~~yaml
groups:
  - name: api-rates
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_requests_total[5m])
          )
~~~

Từ đó:

~~~promql
service:http_requests:rate5m
~~~

cho recorded series riêng trong TSDB. Xóa **raw** <code>http_requests_total</code> lịch sử **không tự động tìm rồi xóa mọi recorded sample từng được tính từ raw đó**; recorded samples đã ghi là dữ liệu riêng. Điều ngược lại cũng đúng: xóa recorded series không tự xóa raw Counter.

Hệ quả:

- Dashboard sử dụng raw query có thể trống, còn dashboard sử dụng recorded series vẫn có số.
- Nếu xóa samples trong cửa sổ hiện tại, lần evaluate recording mới có thể trả ít dữ liệu/rỗng, làm xuất hiện gap.
- Rule và alerting dùng recorded metric có thể thấy số cũ theo lookback tới khi stale/không còn hợp lệ.
- Alertmanager không biết “vì có API delete_series nên hãy tự thông báo maintenance”; cần kế hoạch truyền thông/silence theo quy trình nếu telemetry dự kiến mất.
- Xóa metrics không phải cách sửa một recording rule sai; sửa biểu thức/nhãn/tên rule mới có thể giải quyết nguyên nhân và bảo vệ dữ liệu cần phân tích.

## 21. Hậu quả với Grafana: mất dữ liệu không giống hệ thống khỏe

Một dashboard có:

~~~promql
sum by (service) (rate(http_requests_total{job="api"}[5m]))
~~~

Sau khi xóa samples trong cửa sổ, panel có thể chuyển sang **No data**, chứ không nhất thiết là <code>0 req/s</code>. Không nên cấu hình “No data” thành màu xanh hoặc 0 một cách mặc định rồi kết luận API không có lỗi.

Kiểm tra:

1. Grafana datasource đang trỏ tới Prometheus instance nào? Có HA query proxy/Thanos không?
2. Panel sử dụng raw metrics hay recording series đã được ghi riêng?
3. Time picker, query_range step, PromQL lookback và range selector có phù hợp đoạn đã xóa không?
4. Remote-read có thể bổ sung dữ liệu từ backend khác không?
5. Khi dùng Grafana alerting, quy tắc No data/Error được cấu hình thế nào?

**Với sự cố mất telemetry do thao tác quản trị**, người trực cần incident note phân biệt **data unavailable** với **service healthy**. Không tự suy từ một panel trống rằng người dùng không bị ảnh hưởng.

## 22. Remote write, remote read, HA và các bản sao

Trong kiến trúc thực tế:

~~~mermaid
flowchart LR
    APP["Exporters / targets"] --> A["Prometheus replica A<br/>TSDB local A"]
    APP --> B["Prometheus replica B<br/>TSDB local B"]
    A --> R["Remote write / long-term store"]
    B --> R
    A --> SA["Snapshot A"]
    B --> SB["Snapshot B"]
    R --> Q["Grafana / query proxy"]
    A --> Q
    B --> Q
~~~

Một request <code>POST /api/v1/admin/tsdb/delete_series</code> tới replica A chỉ thay đổi TSDB local nơi API được xử lý. Nó **không tự gửi lệnh xóa tương ứng** đến replica B hoặc remote backend, cũng không vô hiệu hóa snapshot đã tạo trước đó.

| Nơi lưu | Có bị xóa bởi API tại replica A? | Việc cần kiểm tra |
|---|---|---|
| Local TSDB A | Có, trong phạm vi selector/time range | Readback sample query và tombstones |
| Local TSDB B | **Không mặc nhiên** | Quy trình riêng, nếu thật sự cần |
| Remote write backend | **Không mặc nhiên** | API xóa/retention riêng của backend; chính sách tuân thủ |
| Remote read endpoint | Không trực tiếp | Query có thể tái xuất dữ liệu đã “xóa” tại A |
| Object storage/Thanos blocks | Không trực tiếp | Quy trình quản trị blocks và retention riêng |
| Snapshots/backups A/B | Không trực tiếp | Lưu trữ, bảo mật, lịch xóa backup |
| Grafana cache/query layer | Không trực tiếp | Cơ chế cache/expiry, refresh và truy cập downstream |

Do đó, “API trả 204” không đồng nghĩa “mọi bản sao của dữ liệu đã bị xóa vĩnh viễn”. Trong trường hợp dữ liệu nhạy cảm hoặc yêu cầu xóa theo pháp lý, cần điều phối **toàn bộ data lineage** và chứng minh theo tiêu chuẩn/luật áp dụng; API local không thay thế quy trình đó.

## 23. Snapshot và delete cùng lúc: thứ tự thao tác quyết định khả năng phục hồi

Một kế hoạch xóa dữ liệu có thể cần **snapshot được kiểm tra** trước, bởi vì:

- Nếu selector bị viết sai, một phần lịch sử quan trọng có thể bị đánh dấu xóa.
- Khi clean tombstones hoặc compaction loại dữ liệu vật lý, khôi phục đòi backup có coverage phù hợp.
- Một backup chỉ nằm trên cùng ổ sắp đầy không bảo đảm an toàn khi node/PV bị hỏng.
- Nếu snapshot được tạo **sau khi xóa**, nó có thể đã không còn chứa các samples bị xóa trong view nhất quán của TSDB.

Trình tự khuyến nghị cho một thay đổi cần sao lưu để có rollback:

~~~text
1. Ghi scope + approval
2. READ-ONLY preview labelsets và raw samples
3. Tạo snapshot phù hợp (bao gồm head khi cần)
4. Copy snapshot sang nơi độc lập, xác minh restore
5. Kiểm tra đủ dung lượng và thời gian bảo trì
6. Thực thi delete_series MỘT LẦN theo selector+start+end đã duyệt
7. Readback đoạn đã xóa + đoạn ngoài scope
8. Chỉ clean tombstones khi có lý do và đủ điều kiện
9. Kiểm tra Grafana/recording/alerting/remote copies
10. Cập nhật audit/change record; rollback nếu cần
~~~

**Không dùng snapshot như “giấy phép xóa tùy ý”**. Restore một TSDB lớn có thể đòi downtime, filesystem mới và thay đổi routing, không phải thao tác undo một-click trên một vài samples.

## 24. Trường hợp sử dụng hợp lý và trường hợp nên chọn cách khác

| Nhu cầu | Công cụ/cách tiếp cận phù hợp hơn | Vì sao |
|---|---|---|
| Cần backup local TSDB để chuyển node | Snapshot và sao lưu ngoài node, test restore | Giảm rủi ro copy dữ liệu live không nhất quán |
| Cần kiểm tra một metric có tồn tại không | <code>GET /api/v1/series</code>, query, Targets API | Không cần admin API |
| Muốn xóa một đoạn dữ liệu thử nghiệm đã ingest sai | Delete series **trên lab/được duyệt**, selector hẹp + time range | Trường hợp admin API được thiết kế để xử lý |
| Muốn xóa toàn bộ dữ liệu production vì disk đầy | Xem retention/ingest/cardinality và capacity trước | Delete không thu hồi disk ngay; nguy cơ mất lịch sử lớn |
| Muốn giảm số series tương lai | Sửa instrumentation, nhãn, scrape hoặc metric relabeling | Delete chỉ tác động samples đã lưu |
| Muốn lưu dữ liệu ít ngày hơn | Retention time/size theo version & policy | Làm sạch có quy tắc, không thao tác thủ công |
| Muốn xóa metrics nhạy cảm ở mọi nơi | Quy trình data governance toàn pipeline | Local delete không chạm remote/backups/HA |
| Muốn sửa panel lỗi do PromQL sai | Sửa PromQL, labels, type hoặc recording rule | Xóa lịch sử không sửa logic |
| Muốn lọc metric trong query | PromQL selector/aggregation | Không cần xóa dữ liệu |
| Muốn ngừng nhận data từ một target | Sửa service discovery/scrape config phù hợp | Không cần đụng lịch sử TSDB |
| Muốn đặt lại Counter về 0 | Sửa instrumentation hoặc reset ứng dụng theo runbook nghiệp vụ | Delete không reset Counter đang chạy trên exporter |

**Khi không có lý do rõ ràng để xóa lịch sử**, lựa chọn an toàn hơn là giữ dữ liệu theo retention đã phê duyệt và tối ưu nguồn ingest.

## 25. Lab A — Kiểm tra API và phạm vi chỉ bằng GET

Lab A **không cần bật admin API và không thay đổi dữ liệu**.

### Tiền điều kiện

- Có Prometheus được phép truy vấn tại <code>http://127.0.0.1:9090</code> hoặc URL mà tổ chức cung cấp.
- Có quyền đọc status/series/TSDB metrics, không yêu cầu quyền xóa.
- Có một vài time series hiện diện; ví dụ <code>up</code> từ self-scrape.
- Không gửi request mang thông tin xác thực lên host không tin cậy.

### Bước 1 — Readiness

~~~bash
# READ-ONLY: kiểm tra server sẵn sàng phục vụ query.
curl -fsS 'http://127.0.0.1:9090/-/ready'
~~~

Nếu readiness thất bại, điều tra server/network trước, không chạy admin API như cách “sửa”.

### Bước 2 — Xác định phiên bản và flags

~~~bash
# READ-ONLY:
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'
~~~

Ghi lại **Prometheus version**, <code>storage.tsdb.path</code> và trạng thái <code>web.enable-admin-api</code>. Chỉ dùng quyền truy vấn ở đây; nếu flag tắt, bài lab A vẫn làm được.

### Bước 3 — Thống kê TSDB

~~~bash
# READ-ONLY: thông tin TSDB và series cardinality.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb'
~~~

Các trường như số head series, các label/value pairs nổi bật và series count giúp xác định vấn đề có liên quan cardinality hay không. Đây là API **thống kê**, không phải API xóa.

### Bước 4 — Preview một selector

~~~bash
# READ-ONLY: xem labelsets của metric up theo một job đã biết.
curl -g -fsS --get 'http://127.0.0.1:9090/api/v1/series' \
  --data-urlencode 'match[]=up{job="prometheus"}'

# READ-ONLY: xem giá trị up hiện tại.
curl -fsS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus"}'
~~~

Nếu job thật không tên <code>prometheus</code>, thay selector theo <code>/api/v1/targets</code>. Đừng lấy <code>match[]=up</code> làm mẫu để xóa, vì <code>up</code> là metric quan trọng cho theo dõi scrape.

### Bước 5 — Viết bảng quyết định

| Bằng chứng | Cần ghi lại |
|---|---|
| Build/version | Phiên bản server đang trả lời |
| Admin API flag | Đã bật hay chưa; có được quản trị phê duyệt không |
| TSDB path | Path trong tiến trình/container |
| Chọn series | Bao nhiêu labelsets match, có đúng job/instance không |
| Giới hạn thời gian | Hai mốc RFC3339 UTC đã được xác minh |
| Ảnh hưởng dự kiến | Dashboard/alerts/recording/remote copy nào dùng series |

**Đầu ra PASS của lab A:** bạn mô tả được trạng thái server và phạm vi một selector **mà không hề gọi một endpoint làm thay đổi TSDB**.

## 26. Lab B — Diễn tập snapshot trên sandbox cô lập

**Không dùng một production Prometheus đang phục vụ người dùng cho lab này.** Chuẩn bị riêng một môi trường test, một PV/TSDB path không chứa dữ liệu quan trọng, có đủ dung lượng và cơ chế xóa lab sau khi hoàn tất theo quy trình của tổ chức.

### Bước 1 — Chuẩn bị sandbox

Đảm bảo Prometheus **được khởi động** với <code>--web.enable-admin-api</code> trong sandbox, chỉ bind vào loopback/internal network với access controls, không public internet. Nếu không có môi trường được cấp quyền, **dừng ở lab A**; không tự bật flag ở production.

Ví dụ **dòng lệnh ý tưởng** (không phải lệnh đầy đủ để khởi động server, vì thiếu config/data path của môi trường):

~~~text
prometheus --config.file=<LAB_CONFIG_PATH> \
           --storage.tsdb.path=<EMPTY_LAB_DATA_DIR> \
           --web.listen-address=127.0.0.1:9090 \
           --web.enable-admin-api
~~~

Lưu ý một dịch vụ quản lý bởi Kubernetes Operator có thể cấu hình CLI flags theo CRD/Helm chart của phiên bản tương ứng; không được sửa cấu hình container đang chạy ngầm rồi coi đó là cấu hình lâu dài.

### Bước 2 — Ghi nhận input

- Xem ít nhất một sample bằng <code>GET /api/v1/query</code>.
- Xem <code>GET /api/v1/status/flags</code> để xác nhận admin API flag đã bật.
- Kiểm tra dung lượng còn trống ở data volume.
- Xác định backup destination **khác failure domain** với sandbox.
- Tắt/bảo vệ tự động xóa dữ liệu lab cho tới khi snapshot/restore test hoàn tất.

### Bước 3 — Gọi snapshot **một lần**

~~~bash
# MUTATING: chỉ sandbox cô lập, đã kiểm tra quyền và dung lượng.
curl -fsS -X POST 'http://127.0.0.1:9090/api/v1/admin/tsdb/snapshot'
~~~

Đọc trường <code>data.name</code> và tìm:

~~~text
<storage.tsdb.path>/snapshots/<data.name>
~~~

Nếu dùng <code>skip_head=true</code>, ghi rõ đã **chấp nhận mất head-only samples** trong backup.

### Bước 4 — Tạo một bản sao lưu ngoài sandbox

Tổ chức lab dùng phương pháp copy/checksum/permissions phù hợp hạ tầng. **Không tạo shortcut bằng cách chỉ ghi lại đường dẫn snapshot trên cùng volume**. Dùng checksum/file inventory và thống kê các block timestamps để xác minh đã chuyển đủ dữ liệu.

### Bước 5 — Restore thử vào TSDB khác

Khởi tạo Prometheus test khác trên **data path mới rỗng**; khôi phục snapshot blocks theo runbook và phiên bản tương thích, rồi query lại dữ liệu mẫu. Không ghi đè Prometheus đang chạy; không copy các files WAL/head live tùy tiện.

### Bước 6 — Đánh giá

~~~text
PASS nếu:
  - Snapshot API trả success và tên thư mục hợp lệ.
  - Có files/blocks hợp lệ trong snapshot.
  - Bản backup đã tồn tại trên nơi lưu độc lập.
  - Restore trên sandbox khác khởi động và query được dữ liệu kỳ vọng.
  - Coverage thời gian phù hợp RPO đã chọn.

FAIL nếu:
  - Chỉ có HTTP 200 nhưng không tìm được snapshot.
  - Không thể copy ra khỏi node hoặc restore.
  - Mất toàn bộ dữ liệu gần nhất do dùng skip_head sai.
  - Disk sắp đầy hoặc có quyền truy cập quá rộng.
~~~

**Kết luận lab B:** chức năng snapshot là một bước **tạo dữ liệu để backup**, không phải một hệ thống backup hoàn chỉnh có kiểm chứng.

## 27. Lab C — Diễn tập delete_series có giới hạn thời gian

**Điều kiện bắt buộc:** dùng một Prometheus sandbox riêng đã được cấp quyền và dữ liệu *synthetic*, ví dụ metric <code>lab_requests_total</code> với nhãn <code>job="admin-api-lab"</code>, <code>instance="sandbox-a"</code>; có ít nhất vài samples trước, trong và sau thời đoạn muốn xóa.

### Bộ dữ liệu minh họa

~~~text
{__name__="lab_requests_total",job="admin-api-lab",instance="sandbox-a"}

10:00:00Z  10
10:01:00Z  20
10:02:00Z  30
10:03:00Z  40
10:04:00Z  50
10:05:00Z  60
10:06:00Z  70
10:07:00Z  80
10:08:00Z  90
~~~

Đây **không** phải dữ liệu có sẵn từ Prometheus: cần có exporter/fixture lab chủ động tạo series tương ứng ở mốc test. Chọn thời đoạn xóa thực tế sao cho còn **ít nhất một đoạn trước và một đoạn sau** để kiểm tra không xóa rộng.

### Bước 1 — Ghi baseline (READ-ONLY)

~~~bash
curl -fsS --get 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=lab_requests_total{job="admin-api-lab",instance="sandbox-a"}' \
  --data-urlencode 'start=2026-12-01T10:00:00Z' \
  --data-urlencode 'end=2026-12-01T10:08:00Z' \
  --data-urlencode 'step=60s'
~~~

Lưu JSON baseline. Tiếp theo preview <code>/api/v1/series</code> với **cùng selector và cùng phạm vi**. Không dùng query hiện tại để đoán các samples ở thời điểm trong quá khứ.

### Bước 2 — Snapshot + xác minh khả năng rollback

Thực hiện theo lab B và được phê duyệt; bảo đảm snapshot được copy ra một nơi khác và có thể restore trên sandbox. **Nếu không khôi phục được, không làm bước 3.**

### Bước 3 — Gửi một yêu cầu delete có scope hẹp

Giả sử phạm vi được duyệt là 10:02–10:04 UTC:

~~~bash
# MUTATING / DANGEROUS: CHỈ SANDBOX CÔ LẬP, tuyệt đối không prod.
# Chỉ gửi một lần, in mã HTTP để tránh vô tình gửi request lần hai.
curl -g -sS -o /dev/null -w '%{http_code}\n' -X POST --get \
  --data-urlencode 'match[]={__name__="lab_requests_total",job="admin-api-lab",instance="sandbox-a"}' \
  --data-urlencode 'start=2026-12-01T10:02:00Z' \
  --data-urlencode 'end=2026-12-01T10:04:00Z' \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/delete_series'
~~~

Kỳ vọng response code **204**. Nếu code khác, đọc thông báo lỗi và cấu hình server. Không tự động retry nhiều lần trong automation khi chưa biết trạng thái của request ban đầu và phạm vi còn hợp lệ.

### Bước 4 — Readback (chỉ GET)

- Query samples thực sự trong cửa sổ 10:02–10:04 và so với baseline.
- Query đoạn 10:00–10:01 và 10:06–10:08 để chắc những đoạn ngoài scope vẫn còn.
- Kiểm tra behavior lookback của instant selector khi có lỗ hổng.
- Xem metrics scrape mới được ghi sau 10:08 còn xuất hiện không.
- So số series metadata với raw sample query, không nhầm index/metadata với chunks.

### Bước 5 — Clean tombstones (TÙY CHỌN, không mặc định)

Chỉ khi lab cần khảo sát dung lượng/cleanup, có đủ disk headroom và phê duyệt, gửi **một lần**:

~~~bash
# MUTATING / DANGEROUS: chỉ sandbox, KHÔNG chạy vì tò mò ở prod.
curl -sS -o /dev/null -w '%{http_code}\n' -X POST \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/clean_tombstones'
~~~

So trước/sau số bytes của **TSDB files thực** ở sandbox, nhưng không hứa sẽ giảm đúng số samples × bytes vì compaction, index, WAL và chunk compression.

### Bước 6 — Restore và ghi nhận

Khôi phục từ bản backup vào một sandbox **khác**, đối chiếu các giá trị 10:02–10:04 trước xóa. Đây là một bài diễn tập backup/restore, **không phải API undo**. Giữ lại evidence của từng bước để hiểu giới hạn phục hồi.

## 28. Bảng đối chiếu ba endpoint chính

| Thuộc tính | Snapshot | Delete Series | Clean Tombstones |
|---|---|---|---|
| Endpoint suffix | <code>/snapshot</code> | <code>/delete_series</code> | <code>/clean_tombstones</code> |
| HTTP method | POST/PUT | POST/PUT | POST/PUT |
| Cần admin flag | Có | Có | Có |
| Tham số | <code>skip_head</code> tùy chọn | <code>match[]</code> bắt buộc; <code>start/end</code> tùy chọn nhưng **nên bắt buộc trong SOP** | Không có body/params |
| Phạm vi | Toàn bộ dữ liệu TSDB local snapshot được chọn | Samples của series match trong time range | Dữ liệu đã đánh dấu xóa/tombstones cần dọn |
| Phản hồi thành công | JSON <code>status=success</code>, <code>data.name</code> | **204**, body rỗng | **204**, body rỗng |
| Disk | Có thể cần nhiều dung lượng cho snapshot/backup | Không đảm bảo thu hồi ngay | Có thể cần disk/I/O tạm và giải phóng tùy trường hợp |
| Tác động query | Không xóa samples live | Samples bị xóa khỏi truy vấn TSDB local | Giữ hiệu ứng xóa và thu hồi dữ liệu vật lý khi phù hợp |
| Remote/HA | Không backup tự động | Không xóa tự động | Không dọn tự động |
| Tính đảo ngược | Snapshot có thể dùng làm nguồn restore khi đúng quy trình | Không có undo trực tiếp | Phụ thuộc backup/restore ngoài hệ thống |
| Rủi ro chính | Backup chưa copy ra ngoài, thiếu head, full disk | Selector/time range sai, mất dữ liệu lịch sử | I/O/disk pressure và xóa vật lý thêm |

**Không bỏ qua câu hỏi “endpoint này nhận request trên instance nào?”**. Đặc biệt khi DNS/load balancer đứng trước hai replicas, một admin request có thể chỉ chạm một replica. Cần chủ động trỏ đích quản trị có danh tính rõ và kiểm tra routing, không thực hiện thao tác mù qua một địa chỉ ngẫu nhiên.

## 29. Mã HTTP và lỗi thường gặp

| Hiện tượng | Diễn giải có thể có | Hành động |
|---|---|---|
| Snapshot trả JSON <code>status="success"</code> kèm <code>data.name</code> | Server đã tạo snapshot theo API contract | Kiểm tra đường dẫn server và restore, chưa kết luận backup an toàn |
| Delete/clean trả <code>204</code> | Request được xử lý thành công, **không có body** | Readback bằng GET, xem disk/metadata tùy mục tiêu |
| <code>404</code> hoặc endpoint không tồn tại | Flag chưa bật, URL route prefix/proxy sai hoặc phiên bản không hỗ trợ | Xem status flags, proxy, server version; không bật ngay trên prod |
| <code>405 Method Not Allowed</code> | Gọi GET/DELETE/HEAD vào endpoint chỉ cho POST/PUT | Dừng; kiểm tra method trong tài liệu, không thử bừa trên production |
| <code>400 Bad Request</code> | Selector/time format không hợp lệ hoặc thiếu <code>match[]</code> | Kiểm tra URL encoding, RFC3339 UTC, nhãn và phạm vi |
| <code>401/403</code> (ở proxy/gateway) | Không có quyền truy cập | Xin quyền đúng quy trình; không bypass proxy |
| <code>5xx</code> | Server/proxy/TSDB gặp lỗi | Xem logs và trạng thái trước khi retry; đừng tạo nhiều snapshot/xóa lặp |
| Request timeout, không biết server đã nhận chưa | Kết quả **không xác định** | Kiểm tra snapshot directory hoặc readback samples; không retry mutation vô điều kiện |
| <code>curl</code> không in gì | Thành công 204 **hoặc** lỗi không xuất body trên đường truyền | In HTTP status/logs an toàn, xem exit code và readback |
| GET metadata vẫn thấy series sau delete | Metadata không bảo đảm biến mất | So raw samples trong time range với baseline |
| Disk chưa giảm sau delete | Tombstones chưa được compact/clean | Đo disk/retention/compaction, không xóa rộng thêm |

Trạng thái HTTP cụ thể có thể khác tùy phiên bản Prometheus, reverse proxy và API gateway. Không đánh giá kết quả chỉ từ một con số; luôn nhìn **request context + response + dữ liệu sau thao tác**.

### Vì sao <code>curl --fail</code> chưa đủ cho an toàn?

<code>curl -f</code> giúp trả exit code lỗi cho nhiều HTTP 4xx/5xx, nhưng không bảo đảm biết điều gì đã xảy ra nếu connection mất sau khi server đã thực hiện mutation. Ví dụ snapshot được tạo thành công trên server nhưng client timeout trước lúc nhận tên thư mục. Với endpoint làm thay đổi dữ liệu, automation cần **kiểm tra trạng thái server trước khi retry** để tránh snapshots trùng lặp, disk pressure hoặc deletion scope không còn phù hợp.

## 30. Một change request an toàn cần những trường nào?

Một biểu mẫu thay đổi nên đủ cụ thể để người duyệt và người thực hiện hiểu **chính xác phạm vi**. Không nhất thiết dùng công cụ form trong mọi tổ chức; có thể là nội dung ticket chuẩn:

~~~text
CHANGE TYPE:          SNAPSHOT / DELETE_SERIES / CLEAN_TOMBSTONES
ENVIRONMENT:          lab / staging / production
PROMETHEUS IDENTITY:  cluster, namespace, pod/host, URL nội bộ
PROMETHEUS VERSION:   ...
TSDB DATA PATH:       ...
REQUESTER / APPROVER: người sở hữu hệ thống có thẩm quyền
BUSINESS REASON:      vì sao cần làm, phương án thay thế đã xét
WINDOW:               thời gian bảo trì, giới hạn tác động
MATCH SELECTOR:       nguyên văn selector đã preview (nếu delete)
START / END:          RFC3339 UTC, cả hai bắt buộc trong SOP xóa hữu hạn
PREVIEW EVIDENCE:     matched labelsets, sample ranges, baseline JSON
BACKUP:               snapshot ID, vị trí ngoài node, restore test
DATA LINEAGE:         local A/B, remote backend, backups, Grafana
RISK ASSESSMENT:      disk headroom, query impact, recording/alerting
EXECUTION PLAN:       method/path/query, chỉ một request đã duyệt
READBACK:             samples đã xóa, samples ngoài scope còn đủ
CLEANUP:              có/không clean tombstones, lý do
ROLLBACK:             phục hồi trên sandbox/đích thay thế, RPO/RTO
AUDIT:                người thực hiện, thời gian, response, kết luận
~~~

Nguyên tắc **four-eyes review**: người viết selector và người xác nhận phạm vi nên độc lập trong thao tác production quan trọng. Nếu cần xóa dữ liệu nhạy cảm, dùng thêm quy trình bảo mật/tuân thủ và inventory của các bản sao ngoài Prometheus local.

## 31. Case study — “Disk 95%, có nên xóa series lập tức?”

Một Prometheus local lưu 15 ngày metrics và có disk usage 95%. Người trực phát hiện một số metrics application mới gắn nhãn <code>request_id</code>, khiến cardinality tăng rất cao. Đề xuất ban đầu:

~~~text
POST /api/v1/admin/tsdb/delete_series?match[]={job="api"}
~~~

Đây **không phải lựa chọn an toàn** vì:

1. Selector <code>{job="api"}</code> match **mọi metrics của job**, gồm cả <code>up</code> nếu job label tương ứng, Counter HTTP requests, histograms và metrics quan trọng.
2. Không có start/end nên phạm vi là **toàn bộ lịch sử** các series matched.
3. Deletion logic **không bảo đảm disk giảm ngay**, và có thể cần clean tombstones đòi thêm I/O/dung lượng.
4. Scrape vẫn tiếp tục; metric nhãn động <code>request_id</code> sẽ lại sinh series mới.
5. Dashboard/alerts có thể đứt dữ liệu đúng lúc đang điều tra sự cố dung lượng.

### Phân tích nguyên nhân trước khi xóa

~~~bash
# READ-ONLY: thống kê cardinality hiện tại.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb'

# READ-ONLY: xem các giá trị của label có nghi ngờ cardinality lớn.
curl -fsS 'http://127.0.0.1:9090/api/v1/label/request_id/values'
~~~

Nếu có thể, điều tra cả TSDB head series, ingestion rate, disk WAL/head, active series và per-job metrics. API <code>/api/v1/status/tsdb</code> chỉ là một phần ảnh chụp; kết hợp với filesystem/disk metrics và log compaction.

### Phương án xử lý theo thứ tự

1. **Chặn phát sinh thêm nhãn động** ở instrumentation hoặc metric relabeling được kiểm soát (không drop những metrics thiết yếu).
2. Đánh giá capacity, retention time/size và khả năng mở rộng PV có đủ để hệ thống ổn định không.
3. Xác minh đường dẫn backup, policy retention và khả năng phục hồi.
4. Nếu cần xóa lịch sử **một nhóm series cụ thể** để tuân thủ/yêu cầu khẩn cấp, lập selector chính xác theo <code>__name__</code>/<code>job</code>/<code>label</code>, kiểm tra nhãn/time range bằng GET.
5. Chỉ sau review và approval mới dùng delete_series trong phạm vi đã duyệt, không dùng selector cả job.
6. Đánh giá cleanup trong điều kiện đủ disk headroom và monitoring.
7. Kiểm tra upstream remote storage/HA và ghi nhận sự kiện thiếu dữ liệu.

**Bài học:** TSDB Admin API là công cụ sửa dữ liệu tồn tại, không phải chính sách quản trị cardinality. Nguyên nhân series bùng nổ phải được xử lý ở nguồn hoặc pipeline.

## 32. Bài tập tự đánh giá có đáp án

**1. Flag nào bật snapshot và delete series qua HTTP?**

**Đáp án:** <code>--web.enable-admin-api</code>; mặc định tắt.

**2. <code>--web.enable-lifecycle</code> có tự bật TSDB Admin API không?**

**Đáp án:** không. Flag này điều khiển <code>/-/reload</code>, <code>/-/quit</code>, khác admin API.

**3. <code>GET /api/v1/series</code> có thể xóa samples không?**

**Đáp án:** không; nó trả metadata các series matching để điều tra.

**4. Snapshot API trả <code>data.name</code>. Máy chạy curl đã có backup chưa?**

**Đáp án:** chưa. Snapshot được tạo trong data directory **phía Prometheus server**; cần copy ra nơi lưu độc lập và test restore.

**5. Đặt <code>skip_head=true</code> có hậu quả gì?**

**Đáp án:** bỏ phần dữ liệu chỉ đang nằm trong head chưa được compact; có thể mất coverage gần hiện tại.

**6. Bỏ cả <code>start</code> và <code>end</code> trong delete_series có an toàn không?**

**Đáp án:** rất nguy hiểm: áp dụng toàn bộ phạm vi thời gian đang lưu cho các series match.

**7. Gửi hai <code>match[]</code> có đồng nghĩa lọc AND hai điều kiện không?**

**Đáp án:** không nên giả định như vậy. Đưa các điều kiện cần thỏa đồng thời vào **cùng một series selector**.

**8. Selector <code>{job="api"}</code> có chỉ match một metric HTTP request không?**

**Đáp án:** không. Nó có thể match mọi metric cùng nhãn job, nên nên giới hạn bằng <code>__name__</code> khi mục tiêu là một metric.

**9. Delete_series thành công thường trả mã nào?**

**Đáp án:** HTTP **204 No Content**; body rỗng.

**10. Snapshot thành công trả mã 204 và body rỗng giống delete_series?**

**Đáp án:** không. Snapshot trả JSON <code>status=success</code> và <code>data.name</code> xác định thư mục.

**11. Vì sao disk không giảm ngay sau delete_series?**

**Đáp án:** tombstones đánh dấu samples bị xóa logic, chunk data vật lý có thể còn cho tới compaction/cleanup.

**12. Clean tombstones có yêu cầu <code>match[]</code>/<code>start</code>/<code>end</code> không?**

**Đáp án:** không. Đây là một endpoint riêng không nhận body/params để làm sạch dữ liệu đã đánh dấu xóa của TSDB local.

**13. Clean tombstones có thể chạy bất cứ lúc nào vì luôn nhẹ?**

**Đáp án:** không. Nó có thể đòi I/O và dung lượng trong quá trình xử lý, phải đánh giá resource headroom.

**14. Sau delete, <code>/api/v1/series</code> còn trả metadata. Chứng tỏ xóa thất bại?**

**Đáp án:** không nhất thiết; metadata có thể còn theo API contract. Kiểm tra raw samples trong time range với baseline.

**15. Xóa một cửa sổ Counter có ảnh hưởng <code>rate()</code>/<code>increase()</code> không?**

**Đáp án:** có. Thiếu samples làm rate có thể rỗng, thay đổi hoặc không đủ dữ liệu để tính chính xác.

**16. Xóa local ở replica A có xóa tại replica B và remote storage không?**

**Đáp án:** không tự động. Các hệ thống đó có quy trình xóa/retention riêng.

**17. Xóa metric <code>http_requests_total</code> có ngăn exporter tiếp tục phát metric không?**

**Đáp án:** không; cần sửa instrumentation/scrape pipeline nếu muốn ngừng dữ liệu mới.

**18. Có thể dùng metric metadata làm dry-run đảm bảo sẽ xóa đúng N samples không?**

**Đáp án:** không. Preview chỉ giúp biết tập labelsets; cần kiểm tra raw samples, selector/time scope và backup.

**19. Một Grafana panel lại hiện metric sau khi xóa đoạn lịch sử. Có nghĩa API sai?**

**Đáp án:** chưa chắc. Có thể exporter scrape samples mới, remote read, replica khác hoặc instant selector reuse sample theo lookback.

**20. Nếu cần xóa dữ liệu nhạy cảm ở mọi nơi, delete_series local đã đủ chưa?**

**Đáp án:** chưa. Cần xử lý remote copies, HA, snapshots, backups, cache/metadata và quy trình quản trị dữ liệu.

**21. Backup snapshot nằm cùng volume với TSDB và chưa test restore có đạt DR requirement chưa?**

**Đáp án:** thường chưa. Failure của volume có thể mất cả live và snapshot; cần bản sao độc lập có kiểm chứng.

**22. Khi mutation bị timeout, có nên retry ngay lập tức không?**

**Đáp án:** không. Trạng thái có thể không xác định; cần kiểm tra server/readback trước khi gửi lại.

**23. Muốn giảm cardinality vĩnh viễn, có nên gọi delete_series hàng giờ không?**

**Đáp án:** không. Xử lý nhãn động, instrumentation, metric relabeling và retention ở nguồn/pipeline.

**24. Xóa history của <code>_bucket</code> nhưng giữ <code>_count</code> có thể làm hỏng p95?**

**Đáp án:** có. <code>histogram_quantile()</code> phụ thuộc bucket coverage, nên xóa không nhất quán làm thay đổi phân phối ước lượng.

**25. Vì sao bản sao recorded metrics có thể còn sau khi raw metric đã bị xóa?**

**Đáp án:** recording rule đã ghi kết quả vào series **riêng**, không có cơ chế cascading delete từ raw Counter.

## 33. Checklist trước, trong và sau một thao tác TSDB Admin API

| Giai đoạn | Kiểm tra | Điều kiện PASS |
|---|---|---|
| **Trước** | Đúng instance, cluster, namespace và URL nội bộ? | Có inventory, không dựa vào load balancer ngẫu nhiên |
| Trước | Biết Prometheus version, <code>storage.tsdb.path</code> và admin flag? | Đã readback bằng flags/version/status API |
| Trước | API được bảo vệ bằng network/TLS/auth phù hợp? | Không public; chỉ vai trò quản trị được phép mutate |
| Trước | Mục tiêu có thực sự cần snapshot/delete hay có cách ít rủi ro hơn? | Lý do và phương án thay thế được duyệt |
| Trước | Có baseline metrics/labels trong và ngoài phạm vi thay đổi? | Read-only query/series đã lưu evidence |
| Trước | Với delete: một selector chứa đầy đủ điều kiện cùng lúc? | Không nhầm nhiều <code>match[]</code> thành AND |
| Trước | Với delete: <code>start</code> và <code>end</code> cụ thể? | RFC3339 UTC/Unix timestamp chính xác, phạm vi hữu hạn |
| Trước | Với snapshot: chọn <code>skip_head</code> đúng RPO? | Biết rõ head-only samples có được backup không |
| Trước | Biết remote write/read, HA replicas, backups, object storage? | Có data lineage và scope riêng cho từng nơi |
| Trước | Disk/I/O headroom đủ cho snapshot/cleanup? | Được xác nhận bằng số liệu vận hành |
| Trước | Backup đã sao chép độc lập và test restore? | Có bằng chứng, không chỉ có HTTP success |
| Trước | Đã phê duyệt theo change process? | Có owner/approver, thời gian và rollback |
| **Trong** | Chỉ gọi endpoint/method đã duyệt một lần? | Có log request/response, không tự retry mù |
| Trong | Kiểm tra HTTP status, lỗi và timeout? | Không tuyên bố thành công chỉ từ body rỗng |
| Trong | Giám sát I/O/disk/query latency/TSDB compaction? | Không gây outage ngoài phạm vi |
| **Sau** | Snapshot có thư mục hợp lệ và được copy ngoài node? | Restore test và RPO/RTO đạt |
| Sau | Delete không còn raw samples trong time range? | Query/readback đúng mốc với baseline |
| Sau | Những samples ngoài scope vẫn còn? | Read-only kiểm chứng các mốc trước/sau |
| Sau | Metadata còn có gây hiểu nhầm không? | Đã phân biệt metadata và raw samples |
| Sau | Grafana/alerting/recording có bị mất tín hiệu không? | Đã rà datasource, No data và SLO |
| Sau | Remote/HA/backups đã được xem xét? | Không kết luận xóa toàn hệ thống chỉ bằng local 204 |
| Sau | Có quyết định rõ cần clean tombstones hay chờ compaction? | Ghi lý do, I/O và disk headroom |
| Sau | Change record đã lưu đầy đủ? | Có kết quả, exception và owner chịu trách nhiệm |

### Ba điều kiện khiến phải dừng thao tác xóa

**Dừng ngay** nếu (1) selector quá rộng hoặc chưa preview được, (2) không đủ backup/restore assurance, hoặc (3) không biết datasource/replica/remote copy nào đang phụ thuộc dữ liệu. Không dùng việc “chỉ cần một lệnh curl” làm lý do bỏ qua một trong ba điều kiện.

## 34. Tài liệu chính thức và phạm vi áp dụng

Đọc tài liệu tương ứng **với phiên bản Prometheus đang triển khai**, vì cấu hình flags, API phụ trợ và storage behavior có thể phát triển:

- [Prometheus — HTTP API, TSDB Admin APIs](https://prometheus.io/docs/prometheus/latest/querying/api/#tsdb-admin-apis): <code>--web.enable-admin-api</code>, <code>snapshot</code>, <code>delete_series</code>, <code>clean_tombstones</code>, tham số và phản hồi.
- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): <code>--web.enable-admin-api</code>, <code>--web.enable-lifecycle</code>, <code>--storage.tsdb.path</code> và các tùy chọn runtime.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB blocks, head, WAL, tombstones, compaction, retention, snapshot/backup và các cảnh báo khi tự sửa filesystem.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/): vì sao Prometheus endpoints không nên public và rủi ro của mutating API.
- [Prometheus — HTTPS and authentication](https://prometheus.io/docs/prometheus/latest/configuration/https/): triển khai bảo vệ kết nối, xác thực đối với HTTP endpoint theo version.
- [Prometheus — HTTP API, status](https://prometheus.io/docs/prometheus/latest/querying/api/#status): xem flags, TSDB stats, build info và các endpoint chỉ đọc.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, lookback và staleness khi raw samples thiếu.
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): <code>rate</code>, <code>increase</code>, histogram functions và ảnh hưởng của missing samples.
- [Prometheus — Management API](https://prometheus.io/docs/prometheus/latest/management_api/): phân biệt reload/lifecycle với TSDB Admin APIs.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): kiến trúc dữ liệu gửi tới remote storage và cân nhắc vận hành.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): tránh cardinality cao, quyết định thiết kế nhãn từ đầu.

Trong bài này, các example timestamps, metric names, snapshot names và topology đều là **mô hình học tập**. Không có truy vấn HTTP nào đã được thực thi trên Prometheus thật, không có thay đổi cấu hình production và không có dữ liệu nào bị xóa.

## 35. Kết luận

TSDB Admin API là **giao diện có khả năng thay đổi dữ liệu local** của Prometheus, **tắt mặc định** và chỉ được bật khi có yêu cầu vận hành chính đáng, quyền quản trị phù hợp và cơ chế bảo vệ HTTP. <code>snapshot</code> tạo thư mục backup dưới data directory, có tùy chọn <code>skip_head</code> có thể làm thiếu dữ liệu mới. Nó chưa phải một bản backup có thể khôi phục cho tới khi được copy ra nơi độc lập và test restore.

<code>delete_series</code> đánh dấu samples của các labelsets matching trong khoảng <code>start</code>/<code>end</code>; bỏ giới hạn thời gian có thể làm mất **toàn bộ lịch sử** series match. Kết quả <code>204</code> là thành công ở mức API, **không bảo đảm disk giảm ngay**; <code>clean_tombstones</code> là thao tác làm sạch vật lý riêng, có chi phí và rủi ro I/O. Metadata có thể vẫn hiện, raw metric có thể được scrape lại, còn remote stores/HA/backups không tự bị xóa.

Hãy luôn đi từ **mục tiêu → preview chỉ đọc → xác nhận phạm vi → backup/restore → quyền/approval → mutation có kiểm soát → readback các samples → kiểm tra downstream**. Với nhu cầu giảm cardinality hoặc retention thông thường, ưu tiên sửa instrumentation, nhãn và chính sách lưu trữ thay vì xóa dữ liệu lịch sử bằng tay. Cách tiếp cận này giữ cho Prometheus, TSDB, Grafana và recording/alerting rules tiếp tục cung cấp bằng chứng đáng tin cậy khi sự cố xảy ra.
