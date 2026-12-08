# Kiểm tra trạng thái dashboard sau khi khởi động lại Grafana

## 1. Mục tiêu của phép kiểm tra sau restart

Một dashboard có thể hiển thị tốt trước khi khởi động lại Grafana nhưng sau đó gặp một trong nhiều vấn đề: không tìm thấy dashboard đã lưu, panel báo `No data`, biến lọc không còn đúng, data source bị thay đổi hoặc liên kết từ metrics sang logs/traces không hoạt động. Vì vậy, mở được trang chủ Grafana sau restart **chưa đủ** để kết luận hệ thống quan sát đã khôi phục bình thường.

Trong chương **Môi trường thực hành** của module **`OBSERVABILITY_VISUALIZATION_GRAFANA`**, người học cần biết cách giữ và xác minh dashboard dùng để truy vấn, trực quan hóa metrics, logs và traces từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích. Dashboard còn giá trị khi người vận hành có thể dùng panels, Explore, variables, transformations và data links để điều tra sự cố, với phân quyền và provisioning phù hợp.

Sau bài học, bạn có thể:

1. Ghi nhận trạng thái dashboard **trước khi restart** để làm căn cứ đối chiếu.
2. Phân biệt việc **dịch vụ Grafana chạy**, **dashboard đã lưu vẫn tồn tại** và **panel truy vấn được dữ liệu**.
3. Thực hiện phép thử restart đúng phạm vi trong môi trường thực hành.
4. Kiểm tra dashboard bằng UI, Explore và, nếu có quyền, HTTP API.
5. Xác định vì sao một dashboard bị mất hoặc khác nội dung khi database, volume hay provisioning thay đổi.
6. Lập báo cáo PASS/FAIL dựa trên bằng chứng, không chỉ dựa vào việc giao diện xuất hiện.

Ví dụ trong bài sử dụng Grafana chạy bằng Docker Compose; quy trình xác minh áp dụng tương tự cho dịch vụ cài trực tiếp, Kubernetes hoặc môi trường managed khi thay cách restart phù hợp.

## 2. Những lớp trạng thái cần kiểm tra

| Lớp | Đối tượng kiểm tra | Câu hỏi chính |
| --- | --- | --- |
| **Tiến trình và HTTP** | Grafana service, logs, endpoint health | Grafana đã sẵn sàng phục vụ yêu cầu chưa? |
| **Cấu hình đã lưu** | Database, dashboard UID, folder, panels, queries, variables | Dashboard mình đã lưu có được tải lại nguyên vẹn không? |
| **Nguồn dữ liệu** | Prometheus, Loki, Tempo, các data source tương thích | Grafana còn truy vấn được dữ liệu cần quan sát không? |
| **Giao diện điều tra** | Time range, panel units, transformations, data links, Explore | Người trực ca còn phân tích được dữ liệu theo đúng ngữ cảnh không? |
| **Quyền và khả năng tái tạo** | Organization, folder permissions, provisioning, volumes | Đúng người có thể xem, và cấu hình có thể tồn tại qua restart không? |

Sơ đồ sau mô tả thứ tự kiểm tra. Nếu một bước không đạt, cần phân loại lỗi ngay tại lớp đó trước khi đánh giá các lớp sâu hơn.

```mermaid
flowchart TD
  A["Restart Grafana"] --> B{"Grafana health OK?"}
  B -->|Không| C["Kiểm tra service, logs và database"]
  B -->|Có| D{"Dashboard theo UID còn tồn tại?"}
  D -->|Không| E["Kiểm tra organization, quyền, lưu trữ và provisioning"]
  D -->|Có| F{"Data source và panel có dữ liệu?"}
  F -->|Không| G["Kiểm tra query, variables, time range và nguồn telemetry"]
  F -->|Có| H["Kiểm tra Explore, links, quyền xem và ghi kết quả"]
```

**Ví dụ:** dashboard `Checkout Overview` còn trong danh sách nhưng panel p95 latency trống. Đó có thể là lỗi nguồn Prometheus, metric đổi nhãn, khoảng thời gian không còn mẫu hoặc data source UID không khớp. Không nên xóa hoặc tạo lại dashboard trước khi xác định nguyên nhân.

## 3. Dashboard được lưu ở đâu, và vì sao có thể mất?

Grafana không mặc nhiên lưu mọi thứ bên trong file JSON trên máy người dùng. Khi tạo dashboard từ UI, bản đã lưu thường nằm trong **database cấu hình của Grafana**. Với cài đặt Grafana phổ biến dùng SQLite, database đặt trong thư mục dữ liệu của Grafana; ở container Docker, đường dẫn mặc định là `/var/lib/grafana`. Cài đặt khác có thể sử dụng PostgreSQL hoặc MySQL.

| Cách chạy | Hành vi cần lưu ý |
| --- | --- |
| Restart cùng một container | Writable layer của container vẫn tồn tại khi chỉ restart; dashboard đã lưu trong database thường còn |
| Xóa rồi tạo container mới, không có persistent storage | Database nằm trong writable layer cũ có thể mất, dẫn tới mất dashboard lưu qua UI |
| Dùng Docker **named volume** cho `/var/lib/grafana` | Nội dung trên volume được giữ độc lập với vòng đời container thông thường |
| Dùng PostgreSQL/MySQL bên ngoài | Trạng thái phụ thuộc database bên ngoài và chính sách lưu trữ của nó |
| Provision dashboard từ file | Cấu hình dashboard được Grafana đọc/đồng bộ từ JSON trên đĩa; cần bảo đảm file và mount được giữ |

Một named volume giúp tăng độ bền qua thao tác thay container, **không thay thế backup**. Nếu cố ý xóa volume hoặc database, dữ liệu vẫn có thể mất. Lệnh `docker compose down -v` có thể xóa các named volume mà Compose quản lý; không sử dụng lệnh này trong bài kiểm tra restart.

Metrics, logs và traces nằm tại **hệ thống lưu trữ telemetry** tương ứng. Restart Grafana không bảo đảm Prometheus, Loki hoặc Tempo còn chạy, còn kết nối được hay giữ đủ dữ liệu lịch sử. Chính vì thế, bài thực hành phải kiểm tra hai việc riêng: **dashboard được lưu** và **dashboard có thể truy vấn**.

## 4. Chuẩn bị môi trường thực hành

### 4.1. Điều kiện trước khi bắt đầu

Người học cần có:

- Quyền đăng nhập vào Grafana và mở dashboard mục tiêu; nếu muốn thử lưu/chỉnh sửa cần quyền tương ứng.
- Một dashboard đã lưu, ví dụ `Checkout Overview`, có ít nhất một panel từ data source Prometheus.
- UID của dashboard, ví dụ `checkout-overview`. Với URL dạng `/d/checkout-overview/checkout-overview`, đoạn ngay sau `/d/` là UID; dùng UID thật của môi trường.
- Một khoảng thời gian đã biết có telemetry để so sánh kết quả trước/sau restart.
- Quyền hoặc người phụ trách thực hiện restart Grafana, xem trạng thái service và logs khởi động.
- Nếu đã cấu hình Loki/Tempo, một truy vấn log và trace ID mẫu để thử liên kết trong Explore.

Không bắt buộc phải có đủ Prometheus, Loki và Tempo cho bài thử ban đầu. Ghi rõ mục nào **N/A** nếu môi trường chưa triển khai, không đánh dấu PASS cho chức năng chưa được kiểm tra.

### 4.2. Docker Compose minh họa lưu trữ bền vững

Ví dụ cấu hình Grafana với named volume:

```yaml
services:
  grafana:
    image: grafana/grafana:${GRAFANA_VERSION}
    ports:
      - "3000:3000"
    environment:
      GF_SECURITY_ADMIN_USER: admin
      GF_SECURITY_ADMIN_PASSWORD: ${GRAFANA_ADMIN_PASSWORD}
    volumes:
      - grafana_data:/var/lib/grafana
    restart: unless-stopped

volumes:
  grafana_data:
```

Đặt `GRAFANA_VERSION` thành phiên bản được kiểm thử và `GRAFANA_ADMIN_PASSWORD` thành giá trị bí mật qua biến môi trường hoặc secret manager; không đưa mật khẩu thật vào tài liệu. Cấu hình trên chỉ chạy Grafana, **chưa khởi tạo Prometheus, Loki hoặc Tempo**. Những nguồn này phải tồn tại và có URL truy cập được từ Grafana.

Nếu Prometheus chạy trong container khác, dùng địa chỉ mạng mà **container Grafana** có thể truy cập, chẳng hạn tên dịch vụ Compose trong cùng mạng. `localhost` bên trong container Grafana thường trỏ về chính Grafana, không trỏ sang container Prometheus.

Khi môi trường dùng database bên ngoài, việc bảo toàn volume `/var/lib/grafana` không thay thế yêu cầu lưu trữ bền vững cho database đó.

## 5. Lập baseline trước khi restart

**Baseline** là mô tả trạng thái mong đợi để đối chiếu. Trước khi restart, hãy lưu các thay đổi dashboard bằng chức năng **Save**, tải lại dashboard và kiểm tra nội dung thực sự đã được lưu.

| Thông tin baseline | Giá trị minh họa | Mục đích |
| --- | --- | --- |
| Dashboard title/UID | `Checkout Overview` / `checkout-overview` | Tìm đúng dashboard sau restart |
| Organization, folder | Tổ chức đang dùng / `Operations` | Tránh kiểm tra nhầm phạm vi hoặc quyền |
| Panels | `Requests/s`, `Error rate`, `p95 latency` | So sánh số lượng, tên và kiểu panel |
| Data sources | Prometheus; Loki, Tempo nếu có | Xác minh panel tham chiếu đúng nguồn |
| Variables mặc định đã lưu | `environment=prod`, `service=checkout` | Đối chiếu cấu hình mặc định của dashboard |
| Time range kiểm thử | Khoảng thời gian **tuyệt đối** có dữ liệu | Tránh sai lệch do thời gian tương đối trôi đi |
| Query, đơn vị, transformations | PromQL, `requests/s`, `%`, `ms` | Đảm bảo hiển thị không bị đổi ý nghĩa |
| Data links | Metrics → Explore logs; log → Tempo trace | Kiểm tra đường điều tra sự cố |
| Quyền truy cập | Viewer mở được dashboard | Xác minh trải nghiệm người sử dụng |

### 5.1. Vì sao cần một khoảng thời gian tuyệt đối?

Nếu dashboard hiển thị `Last 15 minutes`, dữ liệu và giá trị thống kê có thể thay đổi chỉ vì 15 phút đã trôi đi, không liên quan tới restart. Khi cần so sánh một truy vấn trước/sau, chọn khoảng thời gian **tuyệt đối** có dữ liệu đã biết, bảo đảm dữ liệu chưa bị retention loại bỏ.

Ngoài time range, cần giữ giống nhau những thông số ảnh hưởng tới truy vấn như data source, filters, interval/resolution và giá trị variables. Đối với phép đo sử dụng `rate()`, cửa sổ tính rate cũng ảnh hưởng kết quả.

### 5.2. Ví dụ panel metric để kiểm chứng

Nếu hệ thống đã instrument counter `http_requests_total` và nhãn `job="checkout"`, truy vấn minh họa:

```promql
sum(rate(http_requests_total{job="checkout"}[5m]))
```

Đặt panel là **Time series**, đơn vị **requests/s**. Trước restart, ghi rõ panel có dữ liệu trong khoảng kiểm thử hay không. Tên metric và nhãn trên chỉ là **giả định cho bài học**; phải chọn tên thật trong Prometheus/Explore của môi trường.

Trường hợp không có mẫu trước restart cần được ghi là **chưa đủ dữ kiện** cho phép thử dữ liệu, thay vì coi kết quả sau restart là lỗi mới phát sinh.

### 5.3. Phân biệt “đã lưu” và “đang thấy trên trình duyệt”

Lựa chọn biến tại một thời điểm có thể tồn tại trong URL hoặc trạng thái giao diện trình duyệt. Điều đó **không nhất thiết là giá trị mặc định được lưu trong dashboard JSON**. Các chỉnh sửa panel chưa Save cũng không được bảo đảm tồn tại sau tải lại. Vì vậy:

1. Save dashboard nếu vừa thay đổi cấu hình.
2. Reload trang, mở lại theo UID và xác nhận nội dung.
3. Ghi riêng biến mặc định đã lưu và giá trị bạn tạm chọn để kiểm thử.
4. Nếu có quyền, export dashboard JSON để đối chiếu cấu hình, xử lý dữ liệu nhạy cảm theo chính sách của nhóm.

## 6. Khởi động lại Grafana

Với Docker Compose, từ thư mục chứa cấu hình dự án, phép thử thông thường là:

```powershell
docker compose restart grafana
```

Kiểm tra trạng thái service và logs khởi động:

```powershell
docker compose ps grafana
docker compose logs --tail=100 grafana
```

Không cần restart cả Prometheus/Loki/Tempo nếu mục tiêu là đánh giá việc **Grafana tự khôi phục trạng thái**. Một số môi trường dùng Kubernetes, systemd hoặc dịch vụ managed; chọn phương pháp restart tương ứng và ghi lại thao tác đã thực hiện.

| Phép thử | Mục tiêu | Giới hạn |
| --- | --- | --- |
| `docker compose restart grafana` | Kiểm tra Grafana khởi động lại cùng container | Chưa chứng minh database sẽ tồn tại khi container bị thay |
| Tạo lại container nhưng **giữ volume/database** | Kiểm tra cấu hình lưu trữ bền vững | Chỉ thực hiện trong lab có thể phục hồi và được kiểm soát |
| Xóa volume/database | Không thuộc bài thực hành | Có thể mất dữ liệu, không dùng để kiểm tra restart |

### 6.1. Xác minh dịch vụ hoạt động trở lại

Truy cập UI qua URL được cấu hình; với ví dụ Compose là `http://localhost:3000`. Có thể kiểm tra health endpoint bằng PowerShell:

```powershell
Invoke-RestMethod -Uri "http://localhost:3000/api/health"
```

Kết quả phụ thuộc phiên bản nhưng cần có phản hồi thành công; thông tin database health và logs khởi động giúp đánh giá thành phần cấu hình nội bộ. Nếu Grafana không khởi động, kiểm tra cổng mạng, cấu hình database, quyền đọc/ghi volume và lỗi provisioning trước khi thử dashboard.

**Health thành công chỉ xác nhận dịch vụ**, không xác nhận rằng một dashboard cụ thể vẫn tồn tại hoặc panel còn dữ liệu.

## 7. Kiểm tra dashboard sau khi Grafana khởi động lại

### 7.1. Bước 1: dashboard có tồn tại và đúng bản đã lưu?

Đăng nhập vào đúng organization, mở dashboard **theo UID**, sau đó so sánh với baseline:

- Title, UID và folder có đúng?
- Số lượng, tên và loại panel có giống bản trước restart?
- Các queries và data source tham chiếu có còn không?
- Variables, transformations, panel units và data links đã lưu còn hợp lệ?
- Tải lại trang một lần nữa có giữ nguyên cấu hình không?

Nếu dashboard không thấy khi tìm theo tên, đừng tạo lại dashboard mới ngay. Kiểm tra trực tiếp UID, organization, folder permissions, database và cấu hình provisioning. Việc tài khoản viewer không được phép mở dashboard **khác** với việc dashboard bị mất khỏi nơi lưu trữ.

### 7.2. Bước 2: data sources và panel có hoạt động?

Chọn lại **cùng khoảng thời gian tuyệt đối** và giá trị biến như baseline. Kiểm tra từng loại tín hiệu:

| Nguồn | Thao tác kiểm tra | Diễn giải kết quả |
| --- | --- | --- |
| Prometheus | Mở panel metrics và chạy query tương ứng trong Explore | Truy vấn đúng metric, nhãn và thời gian phải trả kết quả khi nguồn có dữ liệu |
| Loki | Mở panel logs hoặc Explore, lọc theo service và time range | Đọc được sự kiện log đã biết tồn tại, nếu còn trong retention |
| Tempo | Mở trace ID mẫu hoặc truy vấn trace phù hợp | Waterfall trace hiển thị được khi trace có tồn tại và được phép truy cập |
| Variables | Chọn `environment`, `service`, `route` có dữ liệu | Panel đổi theo giá trị được nội suy vào truy vấn |
| Transformations | Đối chiếu tên cột, phép tính và bảng kết quả | Kết quả được trình bày theo đúng ý nghĩa trước restart |
| Data links | Bấm từ panel metrics sang logs hoặc từ log sang trace | Đích mở được và giữ service, environment, time range, trace ID phù hợp |

Đừng coi `No data` là `0`. `No data` có thể do bộ lọc không khớp, metric không có trong nguồn, dữ liệu đến muộn, retention, kết nối hoặc thiếu quyền. Nếu xuất hiện `Data source not found`, kiểm tra UID data source và tham chiếu của panel. Nếu truy vấn trong **Explore** có dữ liệu nhưng panel lại trống, kiểm tra time range, variables, transformations và các tùy chọn hiển thị.

### 7.3. Bước 3: viewer có tiếp tục sử dụng được dashboard?

Nếu có tài khoản chỉ có quyền xem, hãy kiểm thử bằng tài khoản đó. Người quản trị xem được dashboard không chứng minh mọi người vận hành có thể xem. Kiểm tra organization, folder/dashboard permissions và quyền truy vấn data source thích hợp.

Việc trình duyệt yêu cầu đăng nhập lại sau restart **không đồng nghĩa** dashboard mất cấu hình. Sau khi xác thực lại, đối chiếu theo UID và dữ liệu thực tế.

## 8. Kiểm tra dashboard đã lưu bằng HTTP API

API có thể hỗ trợ xác nhận dashboard vẫn còn trong cơ sở dữ liệu cấu hình. Ví dụ PowerShell sau sử dụng **Grafana service account token** được cấp quyền đọc dashboard; token được đặt trong biến môi trường `GRAFANA_TOKEN`:

```powershell
$baseUrl = "http://localhost:3000"
$uid = "checkout-overview"
$headers = @{ Authorization = "Bearer $env:GRAFANA_TOKEN" }

# Kiểm tra health; trường database thường phản ánh kết nối DB
$health = Invoke-RestMethod -Uri "$baseUrl/api/health"
if ($health.database -ne "ok") {
    throw "Grafana database is not healthy"
}

# Xác nhận UID và các panel trong bản dashboard được lưu
$saved = Invoke-RestMethod -Uri "$baseUrl/api/dashboards/uid/$uid" -Headers $headers
if ($saved.dashboard.uid -ne $uid) {
    throw "Dashboard UID mismatch"
}

$saved.dashboard | Select-Object uid, title, version
$saved.dashboard.panels | Select-Object title, type
$saved.meta | Select-Object folderTitle
```

Thay URL và UID bằng môi trường thật; điều chỉnh phương thức xác thực theo cơ chế triển khai. Lỗi HTTP **401** thường liên quan xác thực, **403** liên quan quyền và **404** liên quan dashboard không được tìm thấy trong phạm vi truy vấn. Các lỗi này cần được phân biệt trước khi kết luận mất dữ liệu.

Không ghi token hoặc mật khẩu vào báo cáo, ảnh chụp hay source control. API chỉ xác nhận bản cấu hình server trả về; **API không thay thế** kiểm tra panel rendering, Explore và data links trên UI.

## 9. Trường hợp dashboard được quản lý qua provisioning

Một môi trường có thể quản lý dashboard bằng file JSON và một **file provider** để Grafana tải dashboard khi khởi động và đồng bộ thay đổi. Khi đó, file cấu hình và đường dẫn mount cần tồn tại bên ngoài vòng đời container.

Ví dụ nội dung provider Grafana (được đặt trong thư mục provisioning dashboards, thường là `/etc/grafana/provisioning/dashboards/`):

```yaml
apiVersion: 1

providers:
  - name: lab-dashboards
    orgId: 1
    folder: Observability Lab
    type: file
    disableDeletion: false
    allowUiUpdates: false
    updateIntervalSeconds: 30
    options:
      path: /var/lib/grafana/dashboards
```

Provider chỉ định nơi tìm **dashboard JSON hợp lệ**; nó không tự tạo dashboard từ tên file hoặc tên folder. Nếu dùng Compose, có thể bổ sung các mount sau vào service Grafana:

```yaml
volumes:
  - grafana_data:/var/lib/grafana
  - ./provisioning:/etc/grafana/provisioning:ro
  - ./dashboards:/var/lib/grafana/dashboards:ro
```

Hai thư mục cục bộ `./provisioning` và `./dashboards` phải tồn tại, đúng cấu trúc và có quyền đọc phù hợp. Named volume `grafana_data` vẫn cần được định nghĩa ở cấp Compose. Giữ **UID dashboard ổn định** trong JSON để URL và các liên kết tiếp tục hoạt động khi deploy lại.

### 9.1. Chọn nguồn cấu hình nào để đối chiếu?

| Dashboard được tạo bằng UI | Dashboard provisioned từ file |
| --- | --- |
| Bản đã Save nằm trong database Grafana | File JSON được quản lý là nguồn cấu hình dự kiến |
| Cần bảo vệ database hoặc persistent volume | Cần bảo vệ file, mount và cấu hình provider |
| Sửa bằng UI rồi Save nếu có quyền | Sửa file nguồn, cho Grafana đồng bộ theo cấu hình |
| Khi mất database có thể mất bản UI chưa export | Có thể khôi phục từ file nguồn còn nguyên, nếu cấu hình hợp lệ |

Với `allowUiUpdates: false`, thông thường dashboard provisioned không cho phép lưu chỉnh sửa từ UI. Nếu cho phép chỉnh sửa trong UI, cần biết rằng bản sửa có thể bị **ghi đè khi file nguồn được đồng bộ lại**. Không nên dùng các thay đổi tạm trên UI làm bằng chứng rằng file provisioning đã được cập nhật.

Sau restart, nếu dashboard provisioned không xuất hiện, kiểm tra logs provisioning, đường dẫn mount, cú pháp provider, JSON, organization ID và quyền đọc file. Đối chiếu UID, title, số panel và data source UID giữa file nguồn với dashboard trong Grafana.

## 10. Xử lý lỗi thường gặp sau restart

| Triệu chứng | Nguyên nhân cần kiểm tra | Hành động tiếp theo |
| --- | --- | --- |
| Grafana không mở được | Service, database, cổng, logs startup | Khôi phục sức khỏe dịch vụ trước |
| Dashboard biến mất | UID/organization/quyền, volume/database, provisioning | Xác nhận đúng phạm vi; kiểm tra lưu trữ và file nguồn |
| Dashboard còn nhưng sửa đổi mới mất | Chưa Save, file provisioned ghi đè, DB thay đổi | Đối chiếu bản đã Save, nguồn JSON và logs |
| Panel báo `Data source not found` | Data source UID bị đổi, thiếu provisioning, organization khác | Kiểm tra data source và tham chiếu của panel |
| Panel báo `No data` | Time range, query, label, ingestion, retention | Thử query tương ứng trong Explore và kiểm tra dữ liệu nguồn |
| Panel báo timeout hoặc unauthorized | Network, DNS, credentials, RBAC, nguồn telemetry | Kiểm tra data source và quyền kết nối |
| Log có `trace_id` nhưng liên kết Tempo lỗi | Field mapping, TraceQL/link, nguồn Tempo, trace đã hết retention | Xác minh ID và thử mở trace trực tiếp |
| Biến lọc khác trước | Giá trị trong URL, default đã lưu, query của biến | Phân biệt lựa chọn tạm với dashboard JSON và sửa bộ lọc |
| Admin xem được, viewer không xem được | Organization, folder/dashboard permissions, data source | Kiểm tra phân quyền đúng vai trò |
| Panel nhìn khác nhưng query trả dữ liệu | Đơn vị, transformations, plugin/version, time range | Đối chiếu cấu hình hiển thị với baseline |

Ba nhóm lỗi cần phân biệt khi đánh giá:

- **Cấu hình Grafana không còn:** dashboard không tìm thấy theo UID và không có bản từ provisioning; cần kiểm tra database, volume và backup.
- **Cấu hình Grafana còn nhưng telemetry không sẵn sàng:** dashboard và panels đúng nhưng Prometheus/Loki/Tempo không trả dữ liệu; cần kiểm tra hệ thống lưu trữ và truy vấn.
- **Truy vấn có dữ liệu nhưng panel thể hiện sai:** Explore trả kết quả trong cùng phạm vi, còn panel không đúng; tập trung vào variables, transformations, cách chọn đơn vị và các bộ lọc của panel.

## 11. Bài thực hành kiểm chứng với dashboard Checkout

**Tình huống giả định:** Lab có dashboard `Checkout Overview`, một panel `Checkout requests/s` từ Prometheus, hai biến `environment` và `service`; nếu có tích hợp Loki/Tempo, có thêm đường mở log hoặc trace.

### Bước 1: Lưu và ghi baseline

Mở dashboard, Save các thay đổi, reload trang để xác minh, ghi UID, folder, số lượng panel và tên data source. Chọn khoảng thời gian tuyệt đối có dữ liệu và lưu truy vấn/giá trị quan sát. Ghi rõ các mục logs/traces nào đã có trước khi restart.

### Bước 2: Xác định cách lưu trữ

Kiểm tra Grafana đang dùng database nào và có persistent storage hay không. Trong ví dụ Compose, xác nhận mount `grafana_data:/var/lib/grafana`. Nếu dashboard đến từ provisioning, xác nhận provider và file JSON tồn tại ở vị trí mount tương ứng.

### Bước 3: Restart và kiểm tra health

Chạy `docker compose restart grafana` trong đúng lab, kiểm tra `docker compose ps grafana` và logs startup. Xác nhận UI và `/api/health` sẵn sàng. Không xóa volume hoặc tái tạo nguồn telemetry.

### Bước 4: Đối chiếu dashboard đã lưu

Đăng nhập, mở dashboard theo UID, đối chiếu title, folder, panels, queries và variables. Có thể truy xuất bằng API với token có quyền đọc, nhưng vẫn cần kiểm tra bằng UI.

### Bước 5: Đối chiếu dữ liệu

Chọn lại time range tuyệt đối, thử query Prometheus trong Explore và so với panel. Kiểm tra biến `environment`/`service`. Nếu có Loki/Tempo, thử mở một log hoặc trace đã ghi trong baseline và kiểm tra data links. Lưu ý dữ liệu có thể bị giới hạn bởi retention hoặc việc ingest diễn ra muộn.

### Bước 6: Lập bảng kết quả

| Hạng mục | Baseline trước restart | Quan sát sau restart | Kết quả |
| --- | --- | --- | --- |
| Grafana UI / health | OK | … | PASS / FAIL |
| Dashboard UID / folder | … | … | PASS / FAIL |
| Số panel và cấu hình | … | … | PASS / FAIL |
| Prometheus data source | Có truy vấn thành công | … | PASS / FAIL |
| Panel metrics trong cùng time range | Có dữ liệu đã kiểm chứng | … | PASS / FAIL |
| Loki và truy vấn log | … | … | PASS / FAIL / N/A |
| Tempo và truy vấn trace | … | … | PASS / FAIL / N/A |
| Variables / transformations | … | … | PASS / FAIL / N/A |
| Data links / Explore | … | … | PASS / FAIL / N/A |
| Quyền viewer | … | … | PASS / FAIL / N/A |
| Provisioning | … | … | PASS / FAIL / N/A |

Một mục đạt **PASS** khi đã được kiểm tra và kết quả khớp kỳ vọng hợp lý. Nếu không có đủ dữ liệu hoặc quyền để xác minh, ghi rõ **N/A** hoặc tình trạng chưa xác minh. Khi có FAIL, bổ sung thông báo lỗi, thao tác tái hiện và lớp nghi ngờ (dịch vụ, cấu hình, data source, UI hoặc quyền).

## 12. Giới hạn của bài kiểm tra và kết luận

Restart thành công **không thay thế** việc thử backup/restore hoặc xử lý mất host, mất volume, lỗi database và sự cố mạng diện rộng. Bài thực hành kiểm tra khả năng khôi phục **trạng thái quan sát** trong một tình huống có kiểm soát. Môi trường sản xuất còn cần quy trình thay đổi, sao lưu, quyền thao tác và lịch bảo trì phù hợp.

Để xác nhận dashboard còn dùng được sau restart, hãy theo chuỗi **Grafana hoạt động → dashboard đúng UID còn tồn tại → data sources truy vấn được → panels, variables, transformations và liên kết hoạt động đúng → người xem có quyền phù hợp**. Baseline giúp phân biệt cấu hình bị mất với dữ liệu biến động bình thường. Kết quả kiểm tra phải đi kèm bằng chứng để người khác có thể lặp lại và phân tích nguyên nhân nếu có sai lệch.
