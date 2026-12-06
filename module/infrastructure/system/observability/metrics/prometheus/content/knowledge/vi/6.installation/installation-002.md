# Chạy Prometheus bằng tệp thực thi và cấu hình khởi động tối thiểu

## 1. Mục tiêu của bài thực hành

Prometheus là hệ thống thu thập và lưu trữ metrics dạng chuỗi thời gian theo mô hình **pull**: máy chủ Prometheus chủ động gọi HTTP đến các endpoint xuất metrics theo chu kỳ. Trước khi cấu hình service discovery, relabeling, PromQL, recording/alerting rules, tích hợp Grafana hoặc tối ưu TSDB, cần biết cách chạy được một tiến trình Prometheus độc lập và xác minh nó đang thu thập dữ liệu.

Bài này xây dựng môi trường tối thiểu bằng **tệp thực thi (binary)** được phát hành chính thức. Ta sẽ cấu hình Prometheus tự scrape endpoint `/metrics` của chính nó. Cách này không cần Docker, Kubernetes, cơ sở dữ liệu bên ngoài hoặc exporter bổ sung, nên rất phù hợp để hiểu rõ các thành phần cơ bản.

Kết quả cần đạt:

- Có tệp thực thi `prometheus` và công cụ `promtool` phù hợp hệ điều hành/kiến trúc CPU.
- Có tệp `prometheus.yml` hợp lệ với **một job** và **một target**.
- Khởi chạy Prometheus bằng các cờ `--config.file`, `--storage.tsdb.path` và `--web.listen-address`.
- Mở được giao diện HTTP trên `http://127.0.0.1:9090` và truy vấn `up{job="prometheus"}` có giá trị `1` sau khi scrape thành công.
- Phân biệt được lỗi cấu hình, lỗi mở cổng, lỗi quyền ghi TSDB và lỗi scrape.

### Phạm vi và giả định

Các lệnh chính minh họa trên **Linux x86-64**, chạy trong terminal tại thư mục đã giải nén Prometheus, với quyền ghi vào thư mục làm việc. Trên macOS có cách làm tương tự sau khi chọn đúng binary; trên Windows, dùng tệp `prometheus.exe` và PowerShell. Bài viết không cố định số phiên bản vì phiên bản phát hành thay đổi theo thời gian. Hãy chọn **bản stable** tương thích hệ thống từ trang tải chính thức và thay tên tệp tương ứng trong ví dụ.

**Lưu ý môi trường:** ở ví dụ này, Prometheus và HTTP client chạy trên cùng máy, cùng ngữ cảnh mạng. Vì vậy việc chỉ lắng nghe `127.0.0.1:9090` vừa đủ cho bài thực hành; từ một máy khác sẽ không truy cập trực tiếp được giao diện này.

## 2. Hiểu mô hình tối thiểu trước khi cài đặt

```mermaid
flowchart LR
    C["prometheus.yml<br/>global + scrape_configs"] --> P["Prometheus process"]
    P -->|"GET /metrics mỗi 15s"| T["Target: 127.0.0.1:9090"]
    T -->|"HTTP metrics"| P
    P --> S["TSDB local: ./data"]
    P --> U["Web UI và HTTP API<br/>127.0.0.1:9090"]
    U --> Q["PromQL: up, scrape_duration_seconds"]
```

Trong sơ đồ:

1. `prometheus.yml` khai báo cấu hình scrape.
2. Binary `prometheus` là máy chủ thu thập, đánh giá truy vấn và lưu chuỗi thời gian.
3. Target là chính HTTP endpoint của Prometheus tại `127.0.0.1:9090/metrics`.
4. `scrape_interval` quyết định chu kỳ lấy mẫu, ví dụ mỗi 15 giây.
5. `./data` là thư mục TSDB cục bộ. Dữ liệu vẫn còn sau khi tiến trình dừng đúng cách và khởi động lại với cùng đường dẫn.
6. Web UI và HTTP API hỗ trợ kiểm tra target, chạy PromQL và quan sát sức khỏe của tiến trình.

Đây là mô hình học tập nhỏ nhất vẫn thể hiện được đường đi từ **endpoint → scrape → time series → TSDB → truy vấn**.

## 3. Chuẩn bị môi trường và xác định bản binary phù hợp

### 3.1. Điều kiện cần có

| Thành phần | Yêu cầu cho bài thực hành | Vì sao cần |
| --- | --- | --- |
| Hệ điều hành | Linux, macOS hoặc Windows có binary phù hợp | Binary được biên dịch theo OS và CPU |
| Quyền chạy | Có quyền thực thi chương trình và đọc cấu hình | Khởi chạy máy chủ Prometheus |
| Quyền ghi | Có thể tạo và cập nhật thư mục dữ liệu | TSDB phải ghi WAL, head và block |
| Cổng HTTP | `9090/tcp` chưa bị tiến trình khác chiếm | Web UI, API và endpoint tự scrape cùng dùng cổng này |
| Thời gian hệ thống | Đồng hồ hệ thống vận hành bình thường | Dữ liệu chuỗi thời gian phụ thuộc timestamp |
| Trình duyệt hoặc curl | Truy cập `http://127.0.0.1:9090` | Kiểm tra quá trình khởi chạy và truy vấn |

Không cần chạy bằng quyền root/Administrator chỉ để sử dụng cổng `9090` và ghi vào một thư mục do người dùng sở hữu.

Kiểm tra nền tảng trên Linux:

```bash
uname -s
uname -m
```

Ví dụ thường gặp: `Linux` và `x86_64` tương ứng gói `linux-amd64`; `aarch64` thường tương ứng `linux-arm64`. Trên macOS, lựa chọn thường có `darwin-amd64` hoặc `darwin-arm64`. Trên Windows, chọn gói theo kiến trúc được trang phát hành hỗ trợ.

### 3.2. Tải đúng nguồn

Truy cập **[Prometheus Downloads](https://prometheus.io/download/)**, tìm thành phần **prometheus**, rồi chọn một **stable release** và asset phù hợp:

- Linux x86-64: gói thường có hậu tố `linux-amd64.tar.gz`.
- Linux ARM64: gói thường có hậu tố `linux-arm64.tar.gz`.
- macOS: gói có hậu tố `darwin-amd64.tar.gz` hoặc `darwin-arm64.tar.gz`.
- Windows: gói tương ứng thường là tệp `.zip` chứa `prometheus.exe`.

Trang tải công bố tên asset và SHA256 checksum. Hãy ghi lại đúng giá trị checksum ứng với **chính tệp và phiên bản** vừa chọn. Không lấy checksum của bản phát hành hoặc kiến trúc khác.

Không dùng ngẫu nhiên liên kết tải từ một website thứ ba khi có bản phát hành chính thức; không dùng binary khác kiến trúc chỉ vì có tên tương tự.

## 4. Xác minh SHA256 trước khi giải nén

Checksum giúp phát hiện tệp đã bị hỏng hoặc không khớp với bản phát hành công bố. Đây là bước quan trọng, đặc biệt khi tải binary để chạy trên máy chủ vận hành.

Trong thư mục đang chứa gói vừa tải, với Linux:

```bash
sha256sum prometheus-*.tar.gz
```

Trên macOS:

```bash
shasum -a 256 prometheus-*.tar.gz
```

Trên Windows PowerShell, khi đứng ở thư mục chứa file ZIP:

```powershell
Get-FileHash .\prometheus-*.zip -Algorithm SHA256
```

Ví dụ lệnh trả về chuỗi hash dạng hex. **So sánh toàn bộ chuỗi hash** với giá trị SHA256 được công bố cho đúng asset trên trang phát hành. Nếu không khớp, không chạy binary đó; tải lại và kiểm tra nguyên nhân.

Các lệnh dùng ký tự `*` ở đây giả định thư mục chỉ có **một gói Prometheus đang kiểm tra**. Nếu có nhiều bản, chỉ định tên tệp cụ thể để tránh nhầm kết quả.

Checksum kiểm tra sự khớp với giá trị đã công bố; trong môi trường yêu cầu độ tin cậy cao còn cần bảo vệ nguồn tải, hệ thống nhận tệp và chuỗi cung ứng phần mềm.

## 5. Giải nén và nhận diện các tệp cần dùng

Ví dụ Linux, với một gói `prometheus-<version>.linux-amd64.tar.gz` đã tải và xác minh:

```bash
# Đổi <version> thành phiên bản stable thực sự đã tải.
tar -xzf prometheus-<version>.linux-amd64.tar.gz
cd prometheus-<version>.linux-amd64

./prometheus --version
./promtool --version
```

Các dấu `<version>` là chỗ thay thế trong tài liệu, không phải chuỗi gõ nguyên vào shell. Trên macOS, dùng tên thư mục tương ứng `darwin-amd64` hoặc `darwin-arm64`. Nếu không thấy thư mục theo tên ví dụ, xem tên thư mục thật vừa được giải nén.

Bộ phát hành thông thường chứa các tệp đáng chú ý:

| Tệp | Vai trò |
| --- | --- |
| `prometheus` (hoặc `prometheus.exe`) | Chạy máy chủ thu thập, truy vấn và lưu trữ metrics |
| `promtool` (hoặc `promtool.exe`) | Kiểm tra cấu hình, rules và hỗ trợ chẩn đoán |
| `prometheus.yml` (nếu gói có sẵn ví dụ) | Cấu hình khởi đầu có thể dùng làm tham khảo |
| `LICENSE` / `NOTICE` hoặc các tệp phát hành kèm theo | Thông tin pháp lý/phụ trợ, tùy gói |

Ở bước đầu, có thể chạy binary trực tiếp trong thư mục giải nén. Không bắt buộc phải cài vào `/usr/local/bin` hay tạo systemd service.

Nếu shell báo `Permission denied` khi chạy `./prometheus`, hãy kiểm tra quyền thực thi của **tệp đúng nguồn**:

```bash
ls -l ./prometheus
```

Trong môi trường yêu cầu chính sách bảo mật riêng, quyền thực thi và cơ chế bảo vệ OS cần được xử lý theo quy định của máy. Không tắt cơ chế bảo vệ hệ thống chỉ để ép một binary chưa được kiểm chứng chạy.

### 5.1. Ghi chú cho Windows

Sau khi giải nén ZIP, mở PowerShell tại thư mục chứa `prometheus.exe` và `promtool.exe`:

```powershell
.\prometheus.exe --version
.\promtool.exe --version
```

Lệnh khởi chạy ở các bước sau dùng cùng các cờ cấu hình, nhưng đường dẫn và cách xuống dòng trong PowerShell khác Bash. Ví dụ bài học tập trung ở Bash; bạn có thể đặt toàn bộ cờ trên một dòng trong PowerShell.

## 6. Viết prometheus.yml tối thiểu để Prometheus tự thu thập metrics

Tạo hoặc thay nội dung tệp `prometheus.yml` **trong thư mục bài thực hành**, ở cùng nơi sẽ chạy binary:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets:
          - "127.0.0.1:9090"
```

Đây là cấu hình YAML hoàn chỉnh, đủ để chạy Prometheus ở chế độ máy chủ thông thường. Tệp không cần khai báo database engine hay exporter bên ngoài.

Giải thích từng trường:

| Trường | Ý nghĩa |
| --- | --- |
| `global` | Cấu hình áp dụng mặc định cho các job |
| `scrape_interval: 15s` | Cứ khoảng 15 giây Prometheus scrape mỗi target |
| `evaluation_interval: 15s` | Chu kỳ mặc định để đánh giá recording/alerting rules, khi có rule |
| `scrape_configs` | Danh sách các job thu thập metrics |
| `job_name: prometheus` | Tên job, thông thường trở thành nhãn `job="prometheus"` |
| `static_configs` | Nguồn target khai báo tĩnh |
| `targets: ["127.0.0.1:9090"]` | Endpoint HTTP mà Prometheus sẽ scrape |

Vì không chỉ định `metrics_path` hoặc `scheme`, Prometheus mặc định dùng `/metrics` và `http`. Vì thế URL scrape thực tế trong ví dụ là:

```text
http://127.0.0.1:9090/metrics
```

Với cấu hình này, một số series có nhãn target:

```text
job="prometheus"
instance="127.0.0.1:9090"
```

Giá trị `instance` mặc định lấy địa chỉ target sau target relabeling. Ví dụ chưa dùng service discovery động hay relabeling, nên chính là địa chỉ đã khai báo.

### 6.1. Vì sao không cần rule_files ngay?

`rule_files` dùng để nạp recording và alerting rules. Chúng không bắt buộc để Prometheus khởi chạy hoặc tự scrape. Khi có nhu cầu thực hành rules ở các bài học tiếp theo, có thể bổ sung:

```yaml
rule_files:
  - "rules/*.yml"
```

Nhưng **không thêm đoạn này vào cấu hình tối thiểu** nếu chưa có các file rules cần thiết; tránh để bài cài đặt phụ thuộc một thư mục hoặc tệp chưa tạo.

### 6.2. Kiểm tra cú pháp thụt lề

YAML dùng thụt lề bằng khoảng trắng. Các key `scrape_configs`, `global` phải ở cấp gốc; phần tử danh sách job bắt đầu bằng dấu `-`; phần tử `targets` nằm trong danh sách group của `static_configs`.

Ví dụ **sai cấu trúc**:

```yaml
scrape_configs:
  job_name: prometheus # SAI: scrape_configs cần một danh sách job
  static_configs:
    targets: ["127.0.0.1:9090"]
```

Nếu có lỗi cú pháp, nên phát hiện bằng `promtool` trước khi khởi động server.

## 7. Kiểm tra cấu hình bằng promtool trước khi chạy

Tại thư mục chứa binary và `prometheus.yml`, chạy:

```bash
./promtool check config ./prometheus.yml
```

Nếu cấu hình hợp lệ, lệnh sẽ báo kiểm tra thành công và trả exit code thành công. Nội dung log chính xác có thể khác giữa các phiên bản.

Nếu thất bại:

1. Đọc số dòng và lý do được `promtool` báo.
2. Kiểm tra dấu `:`, dấu `-`, cặp ngoặc và thụt lề YAML.
3. Xác minh `job_name` và `static_configs` ở đúng cấp.
4. Chạy lại `promtool check config` sau khi sửa.

**Phân biệt:** cấu hình đúng cú pháp không bảo đảm endpoint target hoạt động. `promtool` kiểm tra tính hợp lệ của cấu hình, còn `up` và trang Targets cho biết kết quả scrape khi server thực sự chạy.

Nếu đã khai báo `rule_files`, kiểm tra config còn có thể xem xét các file tham chiếu tùy lệnh và phiên bản. Với cấu hình tối thiểu ở đây, không có rule file phụ thuộc.

## 8. Khởi chạy Prometheus từ binary

Trong terminal, chạy:

```bash
./prometheus \
  --config.file=./prometheus.yml \
  --storage.tsdb.path=./data \
  --web.listen-address=127.0.0.1:9090
```

Các cờ chính:

| Cờ | Giá trị ở bài thực hành | Mục đích |
| --- | --- | --- |
| `--config.file` | `./prometheus.yml` | Chỉ đến tệp cấu hình cần nạp |
| `--storage.tsdb.path` | `./data` | Nơi lưu TSDB và các tệp nội bộ |
| `--web.listen-address` | `127.0.0.1:9090` | Chỉ mở giao diện/API trên loopback của máy hiện tại |

Với PowerShell trên Windows, có thể dùng một dòng (tại thư mục có binary và YAML):

```powershell
.\prometheus.exe --config.file=.\prometheus.yml --storage.tsdb.path=.\data --web.listen-address=127.0.0.1:9090
```

Trên Linux/macOS, terminal sẽ hiện log của tiến trình. Dấu hiệu mong đợi gồm việc nạp cấu hình, khởi tạo TSDB và thông báo máy chủ sẵn sàng nhận yêu cầu web. Không nên chốt chính xác một chuỗi log duy nhất vì cách diễn đạt log có thể thay đổi theo phiên bản.

Với chế độ chạy trực tiếp, terminal này đang giữ tiến trình Prometheus. Để kiểm tra HTTP, **mở terminal thứ hai** hoặc truy cập trình duyệt. Nếu đóng terminal hoặc bấm Ctrl+C, tiến trình chạy foreground sẽ dừng.

### 8.1. Hai lý do chọn localhost cho bản thực hành

- `127.0.0.1` giúp truy cập từ chính máy đang chạy, giảm nguy cơ mở giao diện quản trị ra mạng ngoài khi chưa cấu hình xác thực, TLS và kiểm soát truy cập.
- Vì Prometheus tự scrape, cùng một endpoint `127.0.0.1:9090` vừa là máy chủ Prometheus, vừa là target được khai báo trong YAML.

Đừng nhầm hai cách sử dụng địa chỉ: `--web.listen-address` chỉ định địa chỉ **máy chủ Prometheus lắng nghe**, còn `targets` trong YAML là địa chỉ **Prometheus sẽ kết nối để scrape**. Trong bài này hai địa chỉ giống nhau có chủ đích.

### 8.2. Nơi dữ liệu được ghi

Vì dùng `--storage.tsdb.path=./data`, Prometheus tạo/cập nhật dữ liệu TSDB trong thư mục `data` dưới thư mục làm việc hiện tại. Thư mục này có thể chứa WAL, dữ liệu head và các block đã được tạo/compact theo quá trình vận hành.

Chạy binary từ một thư mục làm việc khác với đường dẫn tương đối có thể khiến Prometheus dùng một thư mục `./data` **khác**. Khi quản trị lâu dài, nên dùng đường dẫn tuyệt đối cho cả config và storage để tránh nhầm.

## 9. Xác nhận tiến trình đã sẵn sàng và tự scrape thành công

Chỉ thấy trang web mở được chưa đủ để khẳng định Prometheus đang thu thập dữ liệu. Cần xác minh **độ sẵn sàng của máy chủ** và **kết quả scrape**.

### 9.1. Kiểm tra HTTP và endpoint sức khỏe

Từ terminal khác trên cùng máy:

```bash
curl -fsS http://127.0.0.1:9090/-/healthy
curl -fsS http://127.0.0.1:9090/-/ready
```

Các endpoint này hỗ trợ kiểm tra tình trạng máy chủ. `/-/healthy` phản ánh health check cơ bản; `/-/ready` phản ánh trạng thái sẵn sàng nhận yêu cầu. Hai endpoint không thay thế cho việc kiểm tra target scrape.

Nếu `curl` báo không thể kết nối, xem lại terminal chạy Prometheus, cổng `9090` và cờ listen address.

### 9.2. Kiểm tra endpoint metrics

Mở:

```text
http://127.0.0.1:9090/metrics
```

Hoặc dùng:

```bash
curl -fsS http://127.0.0.1:9090/metrics
```

Bạn sẽ thấy nhiều dòng metric dạng text/OpenMetrics do chính Prometheus xuất ra. Ví dụ đầu ra có thể có thông tin Go runtime, HTTP, TSDB và process; danh sách metric chính xác thay đổi theo phiên bản.

Việc nhìn thấy endpoint `/metrics` chứng minh server đang **xuất** metrics. Để chứng minh nó đang **scrape** chính mình, cần kiểm tra bước tiếp theo.

### 9.3. Kiểm tra trang Targets

Mở giao diện:

```text
http://127.0.0.1:9090
```

Tìm mục **Targets** trong giao diện (vị trí menu có thể khác theo phiên bản). Với cấu hình tối thiểu, kết quả kỳ vọng:

| Thuộc tính | Kỳ vọng |
| --- | --- |
| Job | `prometheus` |
| Scrape target | `http://127.0.0.1:9090/metrics` |
| Labels | `job="prometheus"`, `instance="127.0.0.1:9090"` |
| State | `UP` sau lần scrape thành công |
| Last scrape | Có thời gian scrape gần nhất |
| Error | Không có lỗi scrape đang xảy ra |

Thông tin này giúp phân biệt target có được cấu hình/discovery hay không và endpoint có hoạt động hay không.

### 9.4. Kiểm tra bằng PromQL

Trong giao diện truy vấn PromQL, chạy:

```promql
up{job="prometheus"}
```

Khi scrape thành công, một mẫu sẽ có giá trị `1`:

```text
up{instance="127.0.0.1:9090", job="prometheus"} 1
```

Đây là biểu diễn minh họa kết quả truy vấn, không phải dòng thô nhất thiết giống hoàn toàn phần hiển thị của UI.

- `up = 1`: lần scrape gần nhất thành công.
- `up = 0`: target đang được quan sát nhưng scrape gần nhất thất bại.
- Không có series `up` khớp: có thể target chưa được cấu hình, đã bị loại hoặc chưa có dữ liệu tại thời điểm truy vấn; phải kiểm tra Targets và cấu hình.

Thử tiếp:

```promql
scrape_duration_seconds{job="prometheus"}
```

```promql
scrape_samples_scraped{job="prometheus"}
```

```promql
prometheus_tsdb_head_series
```

Các metric này lần lượt hỗ trợ xem thời gian scrape, số mẫu lấy từ target và số series trong phần head của TSDB.

**Lưu ý thời gian:** sau lần khởi chạy đầu tiên, hãy để qua ít nhất một chu kỳ scrape và vài chu kỳ nếu cần. Một máy chủ có `/-/ready` thành công chưa chắc đã có dữ liệu `up` ngay lập tức.

### 9.5. Kiểm tra bằng HTTP API

Không cần mở trình duyệt cũng có thể truy vấn:

```bash
curl -fsS -G \
  --data-urlencode 'query=up{job="prometheus"}' \
  http://127.0.0.1:9090/api/v1/query
```

Phản hồi JSON thành công có trường `status` cho biết yêu cầu API hoàn tất và dữ liệu chứa một instant vector. Kiểm tra giá trị mẫu là `"1"` để xác nhận self-scrape thành công; `status="success"` của HTTP API **không tự động có nghĩa target đang UP**.

## 10. Đọc trạng thái và ý nghĩa của một job tự giám sát

Cấu hình chỉ có một job:

```yaml
scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]
```

Từ đó:

- Prometheus tạo một target thuộc `job="prometheus"`.
- `instance` mặc định là `127.0.0.1:9090`.
- Mỗi lần HTTP scrape thành công, Prometheus thu thập các metric do endpoint trả về và lưu dưới dạng time series.
- Prometheus tự tạo `up` và các metric liên quan đến scrape cho target.
- Các metric lưu cục bộ có thể được truy vấn qua PromQL, làm nguồn dashboard Grafana hoặc recording/alerting rules sau này.

Đây mới là cơ sở thu thập. Không suy ra rằng mọi service nghiệp vụ đều khỏe mạnh chỉ vì `up{job="prometheus"} == 1`. Nó chỉ phản ánh khả năng scrape endpoint Prometheus.

Trong giai đoạn học tập, có thể thử thêm target một exporter ở bài khác; khi đó Prometheus dùng cùng cơ chế để thu thập dữ liệu từ endpoint bên ngoài.

## 11. Thay đổi cấu hình và nạp lại an toàn

Sau khi sửa `prometheus.yml`, các thay đổi không mặc nhiên áp dụng cho một tiến trình đang chạy nếu chưa kích hoạt cơ chế reload tương ứng.

Quy trình đơn giản:

1. Lưu tệp YAML mới.
2. Chạy lại `./promtool check config ./prometheus.yml`.
3. Nếu hợp lệ, nạp cấu hình bằng một trong các cách được hỗ trợ.
4. Kiểm tra log Prometheus và trang Targets sau khi nạp.
5. Xác nhận truy vấn `up` cùng các nhãn `job`/`instance` vẫn đúng.

### 11.1. Hai cách phổ biến để áp dụng cấu hình

**Cách dễ hiểu trong môi trường bài tập:** dừng foreground bằng Ctrl+C, rồi chạy lại cùng câu lệnh. Cách này gây một khoảng gián đoạn ngắn, nhưng ít thành phần và dễ quan sát.

**Cách reload khi máy chủ đang chạy:** trên hệ điều hành hỗ trợ tín hiệu, gửi `SIGHUP` đến tiến trình Prometheus. Prometheus cũng hỗ trợ HTTP `POST /-/reload` khi đã chủ động bật cờ `--web.enable-lifecycle`. Endpoint lifecycle thay đổi trạng thái tiến trình, nên không bật công khai nếu chưa kiểm soát truy cập.

Với bài chạy local tối thiểu, không cần `--web.enable-lifecycle`. Khi cấu hình phức tạp và không thể gián đoạn, hãy thiết kế cơ chế reload qua dịch vụ quản lý tiến trình và xác nhận trạng thái sau reload.

### 11.2. Ví dụ bổ sung target thứ hai để thấy job/instance

Nếu có **node exporter thật sự đang chạy** trên chính máy tại `127.0.0.1:9100`, có thể mở rộng:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["127.0.0.1:9090"]

  - job_name: node-exporter
    static_configs:
      - targets: ["127.0.0.1:9100"]
```

Đây chỉ là bước mở rộng minh họa. **Bài học không cài node exporter**; nếu không có tiến trình xuất metrics ở cổng `9100`, target `node-exporter` sẽ scrape thất bại. Vì thế để hoàn thành bài cài đặt cơ bản, giữ một job `prometheus` là đủ.

`127.0.0.1` luôn là loopback **theo góc nhìn tiến trình Prometheus**. Trong container, VM hoặc môi trường mạng tách biệt, loopback có thể không trỏ tới exporter trên host như người dùng kỳ vọng.

## 12. Dừng và khởi động lại: hiểu vòng đời dữ liệu

### 12.1. Dừng tiến trình foreground

Trong terminal đang chạy Prometheus, dùng Ctrl+C để yêu cầu dừng. Prometheus cần kết thúc các hoạt động lưu trữ đang diễn ra; không xóa `./data` chỉ vì muốn tắt máy chủ.

Sau khi dừng, chạy lại với **cùng `--storage.tsdb.path`** để tiếp tục sử dụng dữ liệu cũ:

```bash
./prometheus \
  --config.file=./prometheus.yml \
  --storage.tsdb.path=./data \
  --web.listen-address=127.0.0.1:9090
```

Series lịch sử vẫn được lưu theo chính sách retention và khả năng đọc của TSDB. Dữ liệu không được scrape trong khoảng tiến trình dừng sẽ không tự xuất hiện sau khi khởi động lại.

### 12.2. Tránh chạy hai Prometheus trên cùng thư mục TSDB

Không chạy đồng thời hai tiến trình Prometheus cùng ghi vào **một** thư mục TSDB. Ngoài xung đột cổng web, chúng còn có thể xung đột khóa và việc ghi dữ liệu. Mỗi instance Prometheus cần một đường dẫn lưu trữ riêng hoặc một kiến trúc lưu trữ được thiết kế tương ứng.

Nếu thấy thông báo không thể lock thư mục dữ liệu, hãy kiểm tra tiến trình còn đang chạy và đường dẫn cấu hình; không xóa thủ công các tệp dữ liệu hoặc khóa trước khi xác định trạng thái tiến trình.

### 12.3. Retention khác thư mục lưu trữ

`--storage.tsdb.path` xác định **lưu ở đâu**. Cờ retention như `--storage.tsdb.retention.time` xác định chính sách **giữ dữ liệu trong bao lâu**. Đó là hai quyết định khác nhau.

Ví dụ chỉ dùng cho môi trường thử nghiệm có dữ liệu không quan trọng:

```bash
./prometheus \
  --config.file=./prometheus.yml \
  --storage.tsdb.path=./data \
  --storage.tsdb.retention.time=7d \
  --web.listen-address=127.0.0.1:9090
```

Cấu hình retention nhỏ có thể làm mất dữ liệu lịch sử cũ ngoài khoảng đã đặt. Với môi trường thực tế, hãy tính theo dung lượng đĩa, lưu lượng mẫu, yêu cầu lưu giữ và khả năng sao lưu trước khi quyết định.

## 13. Từ chạy thủ công đến dịch vụ lâu dài

Cách chạy foreground rất phù hợp để học và chẩn đoán; nhưng trên máy chủ production, tiến trình thường cần tự khởi động sau reboot, có log tập trung và quyền truy cập ổn định. Điều này thường được thực hiện bằng systemd hoặc cơ chế quản lý tiến trình của nền tảng.

### 13.1. Các đường dẫn nên tách biệt

Ví dụ bố trí trên Linux:

```text
/usr/local/bin/prometheus
/usr/local/bin/promtool
/etc/prometheus/prometheus.yml
/var/lib/prometheus/
```

Ý nghĩa:

- Binary ở thư mục chỉ quản trị viên được thay đổi.
- Cấu hình ở vị trí quản lý rõ ràng, có quy trình review.
- Dữ liệu TSDB ở thư mục bền vững có quyền ghi cho tài khoản chạy dịch vụ.
- Không để thư mục TSDB phụ thuộc thư mục tạm hoặc working directory tình cờ.

### 13.2. Ví dụ systemd unit để tham khảo

Giả sử quản trị viên **đã tạo** tài khoản hệ thống `prometheus`, cài binary tại `/usr/local/bin/prometheus`, đặt file YAML tại `/etc/prometheus/prometheus.yml` và cấp quyền ghi `/var/lib/prometheus` cho tài khoản đó. Một unit minh họa:

```ini
[Unit]
Description=Prometheus metrics server
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=prometheus
Group=prometheus
ExecStart=/usr/local/bin/prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/var/lib/prometheus \
  --web.listen-address=127.0.0.1:9090
Restart=on-failure
RestartSec=5s

[Install]
WantedBy=multi-user.target
```

Đây là cấu hình tham khảo **không phải bước bắt buộc để hoàn thành bài thực hành**. Nếu dùng systemd, cần lưu unit tại đường dẫn dịch vụ phù hợp, nạp lại cấu hình systemd, bật và khởi động dịch vụ với quyền quản trị theo quy trình môi trường. Quyền sở hữu thư mục, tài khoản và các giới hạn tài nguyên cần được xác nhận riêng.

Khi service chạy, kiểm tra log và trạng thái bằng công cụ quản lý tiến trình; sau đó vẫn phải kiểm tra `/-/ready` và `up` như ở phần trước. Trạng thái systemd “active” không thay cho bằng chứng scrape thành công.

### 13.3. Bảo vệ Web UI và metrics

Trong ví dụ bài tập, `--web.listen-address=127.0.0.1:9090` chỉ cho phép truy cập cục bộ. Nếu cần truy cập từ mạng khác, thiết kế một lớp bảo vệ phù hợp, chẳng hạn reverse proxy có TLS/xác thực, mạng quản trị riêng và firewall.

Không đổi ngay sang `0.0.0.0:9090` để “thấy được từ xa” nếu chưa kiểm soát mạng. Cổng Web UI/API và một số endpoint thao tác vận hành cần được xem như giao diện quản trị.

## 14. Bảng xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và cách xử lý |
| --- | --- | --- |
| `./prometheus: No such file or directory` | Sai thư mục, sai tên binary, tải nhầm kiến trúc hoặc tệp không thể chạy trên OS hiện tại | Xác nhận `pwd`, tên tệp, `uname -m` và gói tải đúng nền tảng |
| `Permission denied` khi chạy binary | Thiếu quyền thực thi hoặc chính sách OS chặn | Xem quyền tệp, nguồn tải và chính sách OS; không bỏ qua kiểm tra checksum |
| `promtool check config` báo lỗi YAML | Sai thụt lề, dấu `:`, cấu trúc danh sách | Sửa đúng dòng báo lỗi, chạy lại promtool |
| Không tìm thấy `prometheus.yml` | Cờ `--config.file` trỏ sai hoặc working directory khác | Kiểm tra đường dẫn hiện tại và dùng đường dẫn tuyệt đối khi cần |
| `bind: address already in use` | Cổng `9090` đã có tiến trình khác sử dụng | Xác định tiến trình chiếm cổng, dừng đúng tiến trình hoặc chọn cổng khác nhất quán ở listener và target tự scrape |
| Web UI không truy cập từ máy khác | Listener gắn `127.0.0.1` | Đây là hành vi có chủ đích cho bài local; muốn truy cập từ xa cần thiết kế bảo mật và định tuyến phù hợp |
| Web UI mở được nhưng `up=0` | Target `/metrics` không truy cập được, cấu hình địa chỉ/path sai, lỗi scrape | Xem trang Targets, last scrape error, URL và cổng đang lắng nghe |
| Không thấy `up` ngay sau khởi động | Chưa qua lần scrape, job chưa được nạp hoặc matcher sai | Kiểm tra cấu hình, Targets, đợi qua chu kỳ scrape và chạy `up` không kèm matcher |
| Không ghi được TSDB | Thư mục `./data` không có quyền ghi, ổ đĩa đầy hoặc bị khóa | Kiểm tra quyền/dung lượng, đúng đường dẫn và tiến trình đang sử dụng |
| Log báo lỗi lock dữ liệu | Một tiến trình khác có thể đang mở cùng TSDB | Xác định các tiến trình Prometheus và đường dẫn storage trước khi can thiệp |
| Sau khi sửa YAML, target vẫn cũ | Tiến trình chưa reload hoặc khởi động lại | Chạy promtool, reload/restart rồi kiểm tra Targets |
| `curl /-/healthy` được nhưng không có metric mong đợi | Health của máy chủ khác với kết quả self-scrape | Kiểm tra thêm `/metrics`, Targets và `up` |
| Sau restart, không thấy dữ liệu lịch sử | Đã đổi `--storage.tsdb.path`, dùng thư mục làm việc khác hoặc retention đã xóa dữ liệu cũ | Đối chiếu đường dẫn dữ liệu, log TSDB và chính sách retention |

### 14.1. Quy trình chẩn đoán theo thứ tự

Khi không thấy dữ liệu, đi từ lớp dưới lên:

1. **Tiến trình:** binary có chạy và còn sống không? Terminal có lỗi gì?
2. **Cấu hình:** `promtool check config` có PASS không? `--config.file` trỏ đúng YAML chưa?
3. **HTTP:** `127.0.0.1:9090/-/ready` và `/metrics` có trả lời không?
4. **Discovery/target:** trang Targets có target `127.0.0.1:9090` không?
5. **Scrape:** `up{job="prometheus"}` bằng `1`, `0` hay không có series?
6. **TSDB:** `./data` có quyền ghi và đủ dung lượng không?
7. **PromQL:** matcher có dùng đúng `job` và `instance` sau relabeling không?

Ví dụ, trường hợp `up=0` trong khi trang Web UI vẫn hoạt động có thể do cấu hình nhầm `targets: ["localhost:9100"]`, khi không có exporter lắng nghe cổng đó. Chẩn đoán đúng là sửa địa chỉ target, không cần gỡ cài đặt toàn bộ Prometheus.

## 15. Bài thực hành tự kiểm tra

Hãy hoàn thành các bước sau trên môi trường thử nghiệm:

1. Tải bản stable đúng kiến trúc và kiểm tra SHA256.
2. Giải nén, chạy `./prometheus --version` và `./promtool --version`.
3. Tạo `prometheus.yml` chỉ chứa một job `prometheus` scrape `127.0.0.1:9090` mỗi 15 giây.
4. Chạy `./promtool check config ./prometheus.yml`.
5. Khởi chạy binary với `--storage.tsdb.path=./data` và listener loopback.
6. Kiểm tra `/-/ready`, `/metrics`, Targets và `up{job="prometheus"} == 1`.
7. Xem `scrape_duration_seconds` cùng `prometheus_tsdb_head_series`.
8. Dừng bằng Ctrl+C rồi chạy lại với đúng đường dẫn storage; xác minh Prometheus tiếp tục hoạt động.

### Câu hỏi tư duy

**Câu 1.** Vì sao một target `127.0.0.1:9090` có thể hoạt động tốt khi chạy binary trực tiếp nhưng không hoạt động trong container?

*Gợi ý:* `127.0.0.1` luôn chỉ network namespace của tiến trình; nơi Prometheus chạy quyết định host nào là “localhost”.

**Câu 2.** Nếu YAML đúng nhưng trang Targets báo `DOWN`, `promtool check config` có đủ để kết luận hệ thống khỏe mạnh không?

*Gợi ý:* Không. Cấu hình hợp lệ và kết nối HTTP scrape thành công là hai phép kiểm tra khác nhau.

**Câu 3.** Cờ nào quyết định cổng web, cờ nào quyết định nơi TSDB lưu dữ liệu, và trường YAML nào quyết định chu kỳ scrape?

*Gợi ý:* `--web.listen-address`, `--storage.tsdb.path` và `global.scrape_interval`.

**Câu 4.** Tại sao `/-/ready` trả mã thành công chưa chứng minh `up=1`?

*Gợi ý:* Endpoint ready đo trạng thái sẵn sàng của máy chủ; `up` đo lần scrape của một target cụ thể.

**Câu 5.** Sau khi chạy lại Prometheus từ thư mục khác, người học thấy TSDB trống. Họ nên kiểm tra điều gì trước tiên?

*Gợi ý:* Đường dẫn tương đối `./data` được giải nghĩa theo thư mục làm việc. Kiểm tra `--storage.tsdb.path` và đường dẫn dữ liệu thực tế.

## 16. Những điểm cần ghi nhớ

- Bản cài tối thiểu chỉ cần **binary Prometheus**, một `prometheus.yml` hợp lệ và thư mục TSDB có quyền ghi.
- `promtool check config` kiểm tra cấu hình trước khi chạy. Sau khi chạy, phải kiểm tra thêm **HTTP readiness, Targets và PromQL `up`**.
- `job_name: prometheus` tạo nhãn `job="prometheus"`; target `127.0.0.1:9090` tạo `instance="127.0.0.1:9090"` theo mặc định.
- `--config.file` chỉ định YAML; `--storage.tsdb.path` chỉ định đường dẫn dữ liệu; `--web.listen-address` chỉ định địa chỉ lắng nghe cho Web UI/API.
- Dùng listener trên `127.0.0.1` cho bài thực hành local. Khi vận hành thực tế, cần bảo vệ endpoint, quyền ghi TSDB, quá trình khởi động, lưu giữ và giám sát chính Prometheus.
- Có một Prometheus **UP** chỉ là bước đầu: các bài tiếp theo sẽ mở rộng sang exporters, service discovery, relabeling, PromQL, rules, Grafana và quản trị cardinality.

### Tài liệu tham khảo chính thức

- [Prometheus — Download](https://prometheus.io/download/): chọn binary stable theo hệ điều hành, kiến trúc và kiểm tra SHA256.
- [Prometheus — First steps](https://prometheus.io/docs/introduction/first_steps/): cài đặt binary, cấu hình một job tự scrape và truy vấn đầu tiên.
- [Prometheus — Getting started](https://prometheus.io/docs/prometheus/latest/getting_started/): cấu hình và chạy Prometheus cơ bản.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): cấu hình YAML, reload và scrape jobs.
- [Prometheus — Command-line flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): ý nghĩa các cờ khởi động.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): kiểm tra cấu hình và công cụ chẩn đoán.
