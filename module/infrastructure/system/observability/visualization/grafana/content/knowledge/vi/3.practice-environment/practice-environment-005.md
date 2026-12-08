# Tạo nguồn dữ liệu thử và kiểm tra truy vấn đầu tiên

## 1. Mục tiêu và kết quả cần đạt

Trong chương **Môi trường thực hành** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, bước đầu tiên để thiết kế dashboard và phân tích sự cố là kết nối Grafana với một **nguồn dữ liệu (data source)** có thể truy vấn được. Bài này xây dựng một bài thực hành độc lập, sử dụng **Prometheus** để tạo dữ liệu metrics thật và **Grafana** để kiểm tra truy vấn đầu tiên. Một lựa chọn dùng **TestData** cũng được giới thiệu cho trường hợp chưa có backend.

Sau khi hoàn thành, người học có thể:

1. Phân biệt nơi **lưu/đáp ứng truy vấn** dữ liệu với **data source cấu hình trong Grafana**.
2. Dựng một môi trường thử cục bộ có Prometheus tự thu thập metrics của chính nó và Grafana đọc các metrics ấy.
3. Tạo data source kiểu **Prometheus**, điền URL phù hợp với mạng chạy Grafana, kiểm tra **Save & test**.
4. Chạy truy vấn PromQL `up{job="prometheus"}` trong **Explore**, đọc kết quả và biết cách chẩn đoán `No data` hoặc lỗi kết nối.
5. Lưu một panel đơn giản từ truy vấn, đồng thời nhận biết cách mở rộng sang Loki (logs), Tempo (traces), variables, transformations và provisioning.

**Đầu ra tối thiểu cần thấy:** data source `Prometheus Lab` kết nối thành công; trang **Explore** trả về chuỗi `up{job="prometheus"}` có giá trị `1` sau khi Prometheus scrape thành công; dashboard có một panel kiểm tra tình trạng target.

> Bài sử dụng Docker Compose để người học có thể làm lại trong môi trường riêng. Đây là lab cục bộ, không phải cấu hình production; tên image `latest` giúp ví dụ khởi động dễ dàng nhưng khi triển khai thực tế cần pin phiên bản đã được kiểm thử, quản lý mật khẩu và rà soát bảo mật.

## 2. Hiểu luồng dữ liệu trước khi cấu hình

**Prometheus** là dịch vụ thu thập và lưu metrics. Nó định kỳ **scrape** HTTP endpoint `/metrics` của target rồi phục vụ truy vấn bằng PromQL. **Grafana** không thay Prometheus lưu metrics trong bài này: Grafana gửi truy vấn tới Prometheus và trực quan hóa kết quả. **Data source** là thông tin kết nối mà Grafana lưu lại, gồm loại nguồn, tên, URL và các cấu hình xác thực/kết nối nếu cần.

```mermaid
flowchart LR
    T[Prometheus /metrics<br/>của chính Prometheus] -->|Scrape 15 giây| P[(Prometheus<br/>metrics backend)]
    G[Grafana<br/>Explore / Dashboard] -->|PromQL qua data source| P
    P -->|Kết quả chuỗi thời gian| G
```

Trong những bài tiếp theo, mô hình tương tự có thể dùng **Loki** cho logs và **Tempo** cho traces. Ba loại tín hiệu được thu thập và truy vấn bằng các công cụ/ngôn ngữ thích hợp; sự tồn tại của ba data source chưa tự tạo ra liên kết log → trace hay metric → trace nếu thiếu trace context và cấu hình correlation.

| Thành phần | Nhiệm vụ trong lab | Địa chỉ dùng để kiểm tra |
|---|---|---|
| Grafana | Giao diện Explore và dashboard; gửi truy vấn đến backend | `http://localhost:3000` trên máy đang chạy Docker |
| Prometheus | Scrape metrics của chính nó và trả lời PromQL | `http://localhost:9090` trên máy đang chạy Docker |
| Data source `Prometheus Lab` | Khai báo đường Grafana đi tới Prometheus | `http://prometheus:9090` **từ container Grafana** |

**Phân biệt ba địa chỉ:** `localhost:9090` trong trình duyệt trên máy cá nhân đi tới cổng được Docker publish ra máy. `http://prometheus:9090` là tên dịch vụ trong mạng Compose, được Grafana container phân giải. Nếu đặt URL của data source là `http://localhost:9090` khi Grafana đang chạy trong container khác, nó sẽ trỏ vào **chính container Grafana** và thường báo `connection refused`.

## 3. Chuẩn bị môi trường

### 3.1. Điều kiện trước khi làm

- Có **Docker Engine/Docker Desktop** và lệnh `docker compose` (Compose V2) hoạt động; máy có thể tải image từ registry.
- Hai cổng `3000` và `9090` trên máy chưa bị ứng dụng khác sử dụng; nếu đã bị chiếm, đổi **cổng phía máy** trong `ports` nhưng giữ nguyên cổng dịch vụ nội bộ.
- Có trình duyệt web và terminal; ví dụ terminal bên dưới dùng **PowerShell trên Windows**, có thể áp dụng tương đương trên Linux/macOS với cú pháp đặt biến môi trường thích hợp.
- Chỉ sử dụng dữ liệu thử; không nhập dữ liệu nhạy cảm, secrets, token production hay thông tin cá nhân vào lab.

Nếu đã có một Grafana và một Prometheus đang chạy, có thể bỏ qua phần Docker Compose, rồi dùng địa chỉ Prometheus **mà server Grafana thực sự truy cập được** ở bước tạo data source.

### 3.2. Tạo hai file cấu hình trong thư mục lab của riêng bạn

Tạo một thư mục bất kỳ, ví dụ `grafana-first-query`, với đúng cấu trúc sau:

```text
grafana-first-query/
├── compose.yaml
└── prometheus.yml
```

**File `prometheus.yml`:**

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets:
          - prometheus:9090
```

`job_name: prometheus` tạo nhãn `job="prometheus"` để truy vấn sau đó lọc chính xác target. `targets: [prometheus:9090]` sử dụng DNS nội bộ Compose; Prometheus sẽ scrape endpoint `/metrics` của chính dịch vụ này theo chu kỳ 15 giây.

**File `compose.yaml`:**

```yaml
services:
  prometheus:
    image: prom/prometheus:latest
    command:
      - --config.file=/etc/prometheus/prometheus.yml
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
    ports:
      - "127.0.0.1:9090:9090"

  grafana:
    image: grafana/grafana:latest
    depends_on:
      - prometheus
    ports:
      - "127.0.0.1:3000:3000"
    environment:
      GF_SECURITY_ADMIN_USER: admin
      GF_SECURITY_ADMIN_PASSWORD: ${GRAFANA_ADMIN_PASSWORD:?Set_GRAFANA_ADMIN_PASSWORD_before_starting}
    volumes:
      - grafana_data:/var/lib/grafana

volumes:
  grafana_data:
```

Hai dịch vụ nằm cùng mạng mặc định do Compose tạo; do đó Grafana gọi tới `prometheus:9090` được. Việc bind `127.0.0.1` chỉ publish hai cổng đến máy đang làm lab, giảm khả năng truy cập từ máy khác trên mạng. Volume `grafana_data` giữ cấu hình Grafana khi container được tạo lại. Ví dụ chưa thiết lập TLS hay authentication cho Prometheus vì nó chỉ dành cho mạng lab cục bộ; môi trường khác phải thiết kế bảo vệ riêng.

### 3.3. Chạy Docker Compose và kiểm tra backend

Từ PowerShell tại thư mục chứa hai file, đặt mật khẩu admin **riêng cho lab** rồi khởi chạy:

```powershell
$env:GRAFANA_ADMIN_PASSWORD = 'thay-bang-mat-khau-lab-du-dai-va-rieng'
docker compose up -d
docker compose ps
```

Chuỗi trong dấu nháy chỉ là **chỗ điền giá trị**, không dùng nguyên văn như mật khẩu thực. `docker compose ps` cần cho thấy `grafana` và `prometheus` ở trạng thái `Up`/`running`. Lệnh `depends_on` đảm bảo thứ tự khởi động, **không** cam kết Prometheus đã sẵn sàng trả lời truy vấn ngay lập tức.

Mở `http://localhost:9090/targets` trên máy chạy Docker. Trong trang **Targets**, tìm target thuộc job `prometheus`; sau một chu kỳ scrape, cột **State** cần là `UP`. Nếu chưa UP, kiểm tra thông tin lỗi tại trang Targets và nhật ký:

```powershell
docker compose logs --tail=100 prometheus
docker compose logs --tail=100 grafana
```

Sau đó mở `http://localhost:3000`, đăng nhập bằng tên `admin` và mật khẩu vừa cấu hình. Grafana có thể yêu cầu thay đổi mật khẩu hoặc hiển thị bước khởi tạo tùy phiên bản. Với **volume cũ**, thay `GF_SECURITY_ADMIN_PASSWORD` trong Compose thường không đặt lại mật khẩu của tài khoản đã được khởi tạo; cần dùng quy trình reset mật khẩu riêng nếu quên, không xóa volume chứa dashboard để xử lý tùy tiện.

**Điểm kiểm tra 1:** cả hai container chạy; target Prometheus tự scrape có State `UP`; trình duyệt mở được trang Grafana và đăng nhập thành công.

## 4. Tạo nguồn dữ liệu Prometheus đầu tiên trong Grafana

### 4.1. Thao tác bằng giao diện

1. Trong Grafana, mở **Connections → Data sources**; một số phiên bản hiển thị **Connections → Add new connection** hoặc có thể tìm mục **Data sources** trong ô tìm kiếm điều hướng.
2. Chọn **Add new data source** và chọn loại **Prometheus**.
3. Đặt **Name** là `Prometheus Lab` để phân biệt với nguồn production; có thể chọn nguồn mặc định nếu đây là data source Prometheus duy nhất của lab.
4. Tại phần cấu hình kết nối, điền **Prometheus server URL** là `http://prometheus:9090`.
5. Giữ cấu hình authentication/TLS mặc định cho mô hình nội bộ không xác thực của lab. Với backend thật, phải cấu hình đúng TLS, thông tin đăng nhập, header, private connectivity và quyền truy cập theo yêu cầu tổ chức.
6. Chọn **Save & test** hoặc nút xác nhận tương đương của phiên bản Grafana.

Thông báo thành công có thể có nội dung như **“Successfully queried the Prometheus API”**, **“Data source is working”** hoặc biến thể khác tùy phiên bản. Điều này chứng minh Grafana kết nối được API mà nó kiểm tra; **chưa khẳng định** có metrics đúng job, thời gian và nhãn cần dùng. Vì vậy cần sang Explore kiểm tra truy vấn thực.

### 4.2. Tại sao URL này đúng?

Thông thường việc truy vấn Prometheus được thực hiện bởi backend Grafana qua kết nối server-side, nên URL phải được **server Grafana** truy cập được:

| Grafana đang chạy ở đâu? | URL Prometheus cần cân nhắc | Giải thích |
|---|---|---|
| Cả Grafana và Prometheus trong Compose như bài này | `http://prometheus:9090` | DNS tên dịch vụ trên cùng mạng Compose |
| Grafana chạy trực tiếp trên cùng máy với Prometheus | `http://localhost:9090` | `localhost` trỏ về máy chạy Grafana |
| Grafana container, Prometheus trên máy host Docker | URL gateway host được Docker hỗ trợ, ví dụ `http://host.docker.internal:9090` trong môi trường tương thích | Phụ thuộc hệ điều hành/cấu hình host; không phải mọi Docker Engine đều có tên này mặc định |
| Grafana Cloud, Prometheus trong mạng riêng | Endpoint từ xa có xác thực và phương thức kết nối an toàn được hỗ trợ | `prometheus:9090` của Compose và `localhost` trên laptop không tự truy cập được từ Cloud |

Không đưa địa chỉ nội bộ hoặc cổng thử ra Internet chỉ để **Save & test** thành công. Tạo đường kết nối phù hợp như reverse proxy an toàn, private connectivity hay giải pháp truyền dữ liệu được triển khai đúng chính sách.

**Điểm kiểm tra 2:** data source hiển thị với tên `Prometheus Lab`; thao tác Save & test thành công; URL được nhập từ góc nhìn của nơi chạy Grafana.

## 5. Chạy truy vấn đầu tiên trong Explore

### 5.1. Truy vấn kiểm tra target

1. Mở menu **Explore** trong Grafana.
2. Ở bộ chọn data source, chọn **Prometheus Lab**.
3. Chuyển sang trình chỉnh sửa truy vấn dạng **Code** nếu giao diện đang ở Builder.
4. Nhập PromQL sau:

   ```promql
   up{job="prometheus"}
   ```

5. Chọn khoảng thời gian **Last 15 minutes**, chạy truy vấn bằng **Run query** (hoặc nút tương đương). Có thể chọn hiển thị dạng **Time series** và **Table** để so sánh.

Ví dụ kết quả dạng bảng tại một thời điểm:

| Nhãn (labels) | Giá trị |
|---|---:|
| `{job="prometheus", instance="prometheus:9090"}` | `1` |

Đây là **kết quả minh họa**, không phải số liệu được lấy từ máy của người học. `instance` có thể khác nếu đổi địa chỉ target. Metric `up` là trạng thái scrape của Prometheus: `1` khi lần scrape target gần nhất thành công; `0` khi target được cấu hình nhưng scrape thất bại. **Không có chuỗi `up`** có thể do sai nhãn/job, chọn sai data source, chưa có target, sai thời gian hoặc dữ liệu chưa được thu thập. `up=1` chứng minh target scrape được, **không** chứng minh ứng dụng nghiệp vụ hay mọi endpoint của nó đều khỏe mạnh.

**Tại sao `up` là truy vấn đầu tiên tốt?** Prometheus tự tạo metric này cho các target scrape, nên không cần cài ứng dụng mẫu hay phụ thuộc metric tên riêng của hệ thống. Nếu Prometheus tự scrape chính nó, sau khoảng một chu kỳ sẽ có dữ liệu để xác minh toàn bộ đường đi: target → Prometheus → Grafana.

### 5.2. Hai truy vấn xác minh thêm

**Số target hiện có theo job:**

```promql
count by (job) (up)
```

Với cấu hình lab chỉ có một target, kết quả dự kiến của job `prometheus` là `1`. Đây là **số chuỗi/target** được báo cáo, không phải số lần scrape thành công; `count` vẫn tính chuỗi có giá trị `0`.

**Thời gian thực hiện một lần scrape:**

```promql
scrape_duration_seconds{job="prometheus"}
```

Kết quả thường là một giá trị thời gian dương nhỏ, đơn vị giây; giá trị cụ thể thay đổi theo môi trường. Nếu muốn hiển thị xu hướng, dùng **Time series** và khoảng thời gian có nhiều mẫu (ví dụ Last 15 minutes).

| Truy vấn | Điều cần quan sát | Khi nào dùng |
|---|---|---|
| `up{job="prometheus"}` | Có series; giá trị mới nhất là `1` | Kiểm tra target đang scrape được |
| `count by (job) (up)` | Số series theo từng job | Kiểm tra discovery và số target |
| `scrape_duration_seconds{job="prometheus"}` | Thời gian scrape tính bằng giây | Kiểm tra thời gian phản hồi của endpoint metrics |

### 5.3. Instant query và range query khác nhau thế nào?

Grafana có thể hiển thị một giá trị tại **một thời điểm** (instant) hoặc lấy các điểm dữ liệu trong **một khoảng** (range). Với cùng biểu thức `up{job="prometheus"}`:

- **Instant:** trả về giá trị gần thời điểm đánh giá; thích hợp kiểm tra trạng thái hiện tại.
- **Range:** đánh giá biểu thức tại nhiều thời điểm trong cửa sổ; thích hợp vẽ biểu đồ `up` đổi từ `1` sang `0` rồi phục hồi.

Một panel có thể hiển thị **Stat** bằng phép reduce lấy giá trị cuối từ time series, hoặc truy vấn instant tùy nhu cầu. Chọn khoảng thời gian quá hẹp so với chu kỳ scrape và thời điểm mẫu có thể làm biểu đồ thiếu điểm; ưu tiên Last 15 minutes trong lần kiểm tra đầu tiên.

**Điểm kiểm tra 3:** Explore nhận đúng data source; truy vấn `up{job="prometheus"}` trả về mẫu có giá trị `1`; người học giải thích được ý nghĩa của `1`, `0` và `No data`.

## 6. Lưu truy vấn thành panel trên dashboard

Khi truy vấn đã có dữ liệu trong Explore, có thể dùng **Add to dashboard** nếu phiên bản giao diện hỗ trợ. Một cách phổ biến khác là:

1. Vào **Dashboards → New → New dashboard** (tên menu có thể thay đổi theo phiên bản).
2. Chọn **Add visualization** rồi chọn data source `Prometheus Lab`.
3. Nhập `up{job="prometheus"}` vào query editor và chạy truy vấn.
4. Chọn visualization **Stat** nếu muốn nhìn ngay tình trạng target, hoặc **Time series** nếu muốn thấy lịch sử scrape; đặt tiêu đề `Prometheus Lab - Self Scrape`.
5. Với Stat, chọn cách lấy **Last (not null)** hoặc giá trị mới nhất phù hợp; đặt đơn vị kiểu **none** vì `up` là 0/1, không phải phần trăm. Có thể cấu hình ngưỡng để `1` là trạng thái tốt và `0` là trạng thái cần chú ý.
6. **Apply** để trở lại dashboard và **Save dashboard** với tên `Grafana First Query Lab`.

Kết quả mong đợi: dashboard hiển thị `1` khi Prometheus đang tự scrape thành công. Nếu panel rỗng nhưng Explore có dữ liệu, kiểm tra data source panel, khung thời gian dashboard, kiểu truy vấn, phép reduce và điều kiện filter/variable.

### Bài tập nâng cao nhỏ: thêm variable `job`

Trong phần **Dashboard settings → Variables**, tạo variable `job` với data source `Prometheus Lab`, query type **Label values**, label `job` và metric `up` nếu UI hỗ trợ cách chọn này. Sau đó thay truy vấn panel bằng:

```promql
up{job="$job"}
```

Chỉ có một job trong lab nên lựa chọn chưa đa dạng; khi thêm ứng dụng mới, variable cho phép đổi job trên cùng dashboard. **Variable không phải cơ chế phân quyền**: không dựa vào giá trị variable để che dữ liệu nhạy cảm. Nếu variable bật nhiều lựa chọn hoặc tùy chọn `All`, cần điều chỉnh bộ lọc regex cho phù hợp (ví dụ `job=~"$job"`) và kiểm tra nhãn thực tế.

## 7. Lựa chọn nhanh khi chưa có Prometheus: TestData

Trong một số bản dựng Grafana có sẵn nguồn dữ liệu thử **TestData** (còn được gọi là **TestData DB**). Nó sinh dữ liệu mô phỏng trong Grafana, hữu ích để thử panel, table, time series và transformations mà **không cần** một Prometheus/Loki/Tempo thật.

1. Tại **Connections → Data sources**, chọn **Add new data source** và tìm `TestData` hoặc `TestData DB` nếu tính năng/plugin được cung cấp trong môi trường.
2. Đặt tên `TestData Lab`, lưu cấu hình.
3. Sang **Explore**, chọn `TestData Lab` và chọn kịch bản dữ liệu như **Random Walk** theo các tùy chọn có sẵn, sau đó **Run query**.
4. Kiểm tra biểu đồ trả về các điểm dữ liệu; thử hiển thị Table hoặc Time series và tạo panel tương tự bước 6.

**Giới hạn:** TestData cho kết quả mô phỏng, không xác minh PromQL, kết nối Prometheus thật, ingestion pipeline, LogQL hay TraceQL. Nếu plugin không có sẵn hoặc bị vô hiệu hóa trong môi trường hiện tại, dùng bài thực hành Prometheus ở phần trên; không phải cài plugin không rõ nguồn gốc để hoàn thành bài.

| Chọn cách nào? | Ưu điểm | Điều chưa được kiểm chứng |
|---|---|---|
| **TestData** | Nhanh, không cần metrics backend, phù hợp thử giao diện | Mạng, authentication, scrape và truy vấn Prometheus thật |
| **Prometheus tự scrape** | Xác minh trọn đường metrics thật và PromQL cơ bản | Pipeline logs/traces và nguồn dữ liệu ứng dụng thật |

## 8. Mở rộng tới Loki, Tempo và liên kết tín hiệu

Sau khi hiểu quy trình Prometheus, tạo data source cho backend khác sẽ dùng cùng nguyên tắc: **chọn loại**, **đặt tên**, **cấu hình endpoint từ nơi chạy Grafana**, **xác thực**, **Save & test**, rồi **Explore** để chạy truy vấn phù hợp.

| Loại data source | Ví dụ tên | Kiểu truy vấn cần kiểm tra | Điều kiện bắt buộc |
|---|---|---|---|
| Prometheus | `Prometheus Lab` | PromQL, ví dụ `up{job="prometheus"}` | Prometheus đang scrape target thành công |
| Loki | `Loki Lab` | LogQL, ví dụ `{service_name="checkout"} |= "error"` | Loki đã ingest log có nhãn `service_name="checkout"`; giá trị chỉ minh họa |
| Tempo | `Tempo Lab` | Tìm trace theo ID hoặc TraceQL được backend hỗ trợ | Tempo đã ingest trace và Grafana truy cập được Tempo |

**Không chạy truy vấn Loki/Tempo mẫu rồi kết luận lỗi nếu `No data`:** lab chỉ dựng Prometheus, **chưa cài Loki, Tempo** và chưa gửi logs/traces. Khi các backend ấy có sẵn, cấu hình nguồn tương ứng và xác nhận dữ liệu trước khi kỳ vọng liên kết giữa metrics, logs và traces.

Khi ứng dụng cung cấp trace context trong logs và traces, có thể cấu hình **derived fields/correlations** từ log đến trace, **exemplars** để đi từ metric đến trace và các cài đặt trace-to-logs/trace-to-metrics được hỗ trợ. Một panel Grafana có thể kết hợp nhiều truy vấn hoặc transformations để xử lý kết quả, nhưng transformations **không tạo ra dữ liệu nguồn** nếu backend không gửi kết quả.

### Ghi nhớ về quyền truy cập

Người dùng được mở dashboard chưa chắc có quyền truy vấn mọi data source. Trong môi trường doanh nghiệp, quyền trên **folder/dashboard**, quyền **data source** và quyền tại **backend** là các lớp cần xem xét riêng. Kiểm tra data source bằng tài khoản quản trị viên không đảm bảo tài khoản Viewer của đội vận hành có cùng quyền. Khi làm lab cùng nhau, nên dùng nguồn dữ liệu thử và tránh chia sẻ mật khẩu/tokens quản trị.

## 9. Mẫu provisioning để có thể lặp lại cấu hình

Việc thêm data source bằng UI phù hợp để học. Khi cần nhân bản môi trường hoặc đưa vào Git, bản **Grafana tự vận hành** có thể nạp YAML provisioning lúc khởi động. Ví dụ khai báo lại nguồn đã tạo bằng tay:

```yaml
apiVersion: 1

datasources:
  - name: Prometheus Lab
    uid: prometheus-lab
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
```

File này cần được đặt/mount trong thư mục data source provisioning của Grafana server (thường `/etc/grafana/provisioning/datasources/`) và áp dụng theo cơ chế provisioning của phiên bản đang dùng. Trong lab, **không cần** tạo file provisioning mới để hoàn thành truy vấn đầu tiên: đoạn mã chỉ minh họa cách tự động hóa bước UI. Nếu đã có data source tạo bằng UI với cùng tên, cần quản lý UID và cấu hình thống nhất để tránh trùng lặp hoặc xung đột.

Với **Grafana Cloud** (dịch vụ managed), bạn không tự mount file lên hệ thống của nhà cung cấp; thông thường quản lý data source, dashboards, alerting bằng giao diện, API hoặc Terraform được hỗ trợ, cùng các chính sách quyền/tokens phù hợp. Dù dùng OSS, Enterprise hay Cloud, hãy dùng endpoint mạng mà dịch vụ Grafana thực sự truy cập được và quản lý secrets ngoài Git.

## 10. Xử lý lỗi thường gặp

### 10.1. Bảng chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/sửa |
|---|---|---|
| `Save & test` báo `connection refused` | URL dùng `localhost` sai ngữ cảnh container, sai cổng hoặc Prometheus chưa chạy | Dùng `http://prometheus:9090` khi chung Compose; kiểm tra `docker compose ps` và logs |
| `Save & test` lỗi `no such host` | Grafana và Prometheus không cùng mạng; sai tên dịch vụ DNS | Kiểm tra cùng project/mạng Compose và tên service `prometheus` |
| `Save & test` báo `401`/`403` | Backend khác có auth, token thiếu/hết hạn hoặc quyền không đủ | Kiểm tra cấu hình xác thực, scope quyền, bảo vệ secrets; lab Prometheus này không dùng auth |
| Prometheus trang Targets báo `DOWN` | Target `prometheus:9090` không scrape được | Đọc lỗi chi tiết trên `/targets`, xem nội dung cấu hình Prometheus, mạng và logs |
| Grafana Explore báo `No data` | Sai data source, job label, khoảng thời gian; chưa có lần scrape | Chọn `Prometheus Lab`, dùng Last 15 minutes; thử `up` không lọc trước, sau đó `up{job="prometheus"}` |
| Truy vấn báo lỗi cú pháp | Viết sai PromQL hoặc nhập cú pháp LogQL/TraceQL vào Prometheus | Thử đúng `up{job="prometheus"}` trong chế độ Code và xem dòng báo lỗi |
| Explore có dữ liệu, panel rỗng | Panel dùng nguồn khác, time range sai, transformation/filter loại hết dữ liệu | Kiểm tra lại data source, query, variable, time range, transformations và kiểu visualization |
| Không đăng nhập được Grafana | Dùng sai mật khẩu; volume Grafana đã có user từ lần chạy trước | Kiểm tra mật khẩu thực tế của instance; không cho rằng env password mới sẽ ghi đè dữ liệu user cũ |
| Docker báo không bind được cổng | Cổng máy `3000` hoặc `9090` đã được dùng | Đổi phần **bên trái** trong `127.0.0.1:3001:3000` hoặc `127.0.0.1:9091:9090`; sửa URL trình duyệt, giữ kết nối container nội bộ |

### 10.2. Kiểm tra từng lớp, không đoán nguyên nhân

Khi phát sinh lỗi, đi theo thứ tự:

1. **Container:** `docker compose ps` xác nhận dịch vụ đã chạy; xem logs khi có lỗi.
2. **Backend:** `http://localhost:9090/targets` báo `UP`; vào giao diện Prometheus và thử biểu thức `up` tại trang truy vấn nếu cần.
3. **Kết nối Grafana:** data source đúng loại, URL và `Save & test` thành công.
4. **Truy vấn:** Explore chọn đúng data source, khoảng thời gian rộng và PromQL đơn giản.
5. **Hiển thị:** chỉ sau khi Explore có dữ liệu mới kiểm tra panel, variables, transformations và thresholds.

Cách tách lớp này giúp xác định vấn đề thuộc **thu thập dữ liệu**, **kết nối**, **truy vấn** hay **trực quan hóa**. Ví dụ `Save & test` thành công nhưng `up{job="checkout"}` không trả về gì có thể chỉ vì Prometheus lab chưa hề cấu hình job `checkout`.

## 11. Dọn lab an toàn

Khi không còn cần chạy các container thử nghiệm, ở đúng thư mục Compose dùng:

```powershell
docker compose down
```

Lệnh này dừng và gỡ container/network của project; **named volume** `grafana_data` được giữ lại nên dashboard và tài khoản Grafana còn tồn tại nếu khởi động lại. Chỉ khi bạn **chủ động muốn xóa dữ liệu lab**, có thể dùng `docker compose down --volumes`; thao tác này xóa named volume và làm mất cấu hình Grafana lưu trong volume ấy. Trước khi xóa, cần chắc chắn đây là project lab và dữ liệu không cần giữ lại.

## 12. Bài tập và tiêu chí hoàn thành

### Bài tập A — Tự kiểm tra đường metrics

Giữ hai container hoạt động, chạy ba truy vấn trong Explore:

```promql
up{job="prometheus"}
```

```promql
count by (job) (up)
```

```promql
scrape_duration_seconds{job="prometheus"}
```

Ghi lại tên data source, khoảng thời gian, các nhãn `job`/`instance` và giá trị thấy được. Trả lời: nếu số liệu `up` bằng `0` thì sự cố nằm ở **khả năng Prometheus scrape target** hay việc **Grafana dựng panel**? Giải thích vì sao.

### Bài tập B — Tạo panel và giải thích thay đổi

Tạo dashboard `Grafana First Query Lab` với panel Stat từ `up{job="prometheus"}`. Đổi hiển thị từ Stat sang Time series để quan sát các điểm theo thời gian. Khi Prometheus không scrape được target, giá trị `up` có thể về `0`; nhưng nếu dừng **hẳn Prometheus**, Grafana có thể báo **lỗi kết nối** thay vì có giá trị `0`. Hãy giải thích sự khác nhau; không cần cố ý làm gián đoạn dịch vụ để đạt yêu cầu bài.

### Bài tập C — Chọn loại nguồn đúng

Với mỗi nhiệm vụ sau, cho biết cần dùng loại data source nào và điều kiện tối thiểu trước khi truy vấn:

1. Đếm tỉ lệ HTTP 5xx từ metrics đã scrape.
2. Tìm các log chứa `ERROR` của dịch vụ `checkout`.
3. Mở một trace bằng `trace_id` để kiểm tra độ trễ của các span.

**Đáp án định hướng:** (1) Prometheus/nguồn metrics tương thích với PromQL và metric đã tồn tại; (2) Loki/nguồn logs tương thích với log đã được ingest và có nhãn phù hợp; (3) Tempo/nguồn traces tương thích với trace đã được thu thập và có ID có thể truy vấn.

### Checklist đánh giá hoàn thành

- [ ] Có Prometheus self-scrape đang `UP` hoặc, nếu không có Docker, có TestData trả về chuỗi mô phỏng (ghi rõ chọn nhánh nào).
- [ ] Với nhánh Prometheus: `Prometheus Lab` Save & test thành công và Explore trả `up{job="prometheus"} = 1`.
- [ ] Người học phân biệt địa chỉ backend từ **host** và địa chỉ từ **Grafana container**.
- [ ] Có panel đã lưu trong dashboard và giải thích được `up = 0`, `up = 1`, `No data` và lỗi kết nối.
- [ ] Biết vì sao bài Prometheus **chưa** chứng minh logs/traces đã sẵn sàng, và nêu được bước cần làm để kết nối Loki/Tempo sau này.

## 13. Tài liệu tham khảo để học tiếp

- [Grafana — Configure data sources](https://grafana.com/docs/grafana/latest/datasources/).
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/).
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/).
- [Grafana — Dashboard panels](https://grafana.com/docs/grafana/latest/panels-visualizations/).
- [Grafana — Provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/).
- [Prometheus — Getting started](https://prometheus.io/docs/prometheus/latest/getting_started/).
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/).

**Ghi nhớ:** `Save & test` xác nhận khả năng kết nối, còn **Explore với truy vấn trả dữ liệu thực** mới xác minh luồng quan sát cho trường hợp cần dùng. Trong lab này, `up{job="prometheus"}` là phép thử ngắn nhất để chứng minh Prometheus đang scrape được target và Grafana đang đọc được metrics từ Prometheus.
