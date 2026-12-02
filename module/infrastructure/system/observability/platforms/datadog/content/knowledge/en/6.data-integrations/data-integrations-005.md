# Thu thập Prometheus/OpenMetrics bằng integration tương ứng

Nhiều ứng dụng và exporter công bố metrics qua một HTTP endpoint theo định dạng Prometheus hoặc OpenMetrics. Datadog Agent có thể đọc endpoint bằng integration phù hợp, chuyển các mẫu thành dữ liệu Datadog rồi gửi về organization đã cấu hình.

Đường này giúp tận dụng instrumentation hiện có mà không phải viết lại mọi phép đo. Tuy nhiên, cần chọn đúng metric, hiểu cách chuyển loại dữ liệu và quản lý labels. Một endpoint trả được văn bản chưa chứng minh dữ liệu đã được chuyển đúng tên, kiểu và ngữ cảnh.

Bài học dùng một endpoint tổng hợp có hai gauge để thực hành từ nguồn đến truy vấn. Sau đó xem các điểm cần lưu ý khi nguồn có counter, histogram và nhiều labels.

## 1. Mô hình scrape trực tiếp

```mermaid
flowchart LR
    A[Ứng dụng hoặc exporter] -->|HTTP metrics endpoint| G[OpenMetrics hoặc integration chuyên biệt của Agent]
    G --> T[Ánh xạ tên, loại và labels]
    T --> D[Datadog]
    D --> Q[Truy vấn metrics và dashboard]
```

Agent là bên chủ động đọc endpoint theo lịch của check. Nguồn cần lắng nghe và trả dữ liệu khi được yêu cầu.

Trong mô hình này, không bắt buộc phải có một Prometheus server đứng giữa chỉ để Agent đọc endpoint được hỗ trợ. Nếu hệ thống đã có Prometheus server, cần xác định Agent đang đọc exporter trực tiếp, một endpoint trung gian hay một tuyến khác. Những đường này không nên bị trộn thành một giả định chung.

### 1.1. Định dạng xuất khác với ngôn ngữ truy vấn

Prometheus/OpenMetrics mô tả cách xuất các mẫu dữ liệu. PromQL là ngôn ngữ truy vấn của hệ sinh thái Prometheus. Danh sách metric trong cấu hình Agent không phải nơi đặt một biểu thức PromQL tùy ý.

Sau khi dữ liệu vào Datadog, truy vấn dùng cơ chế và cú pháp của Datadog phù hợp với loại dữ liệu. Không mặc định một biểu thức `rate()` hoặc `histogram_quantile()` của PromQL có thể được dán nguyên vào truy vấn metrics Datadog.

### 1.2. Chọn integration chuyên biệt hay OpenMetrics tổng quát?

| Tình huống | Hướng lựa chọn |
| --- | --- |
| Datadog có integration chuyên biệt hỗ trợ nguồn và kiểu endpoint đang dùng | Xem khả năng, mapping và dữ liệu được integration đó cung cấp |
| Ứng dụng có endpoint Prometheus/OpenMetrics tùy chỉnh | Có thể dùng integration OpenMetrics tổng quát nếu định dạng và loại dữ liệu được hỗ trợ |
| Exporter có nhiều metric nhưng chỉ cần một phần | Chọn danh sách có mục đích, kiểm tra mapping và cardinality |
| Endpoint có định dạng hoặc tính năng đặc biệt | Xác nhận mức hỗ trợ trước khi dùng cấu hình tổng quát |

Một số integration chuyên biệt cũng dùng cơ chế OpenMetrics bên trong. Dù vậy, chúng có schema, mapping và phạm vi riêng; không dùng cấu hình của một integration khác chỉ vì đều đọc HTTP.

## 2. Đọc một endpoint metrics

Một payload mẫu:

```text
# HELP lab_queue_depth Number of synthetic jobs waiting.
# TYPE lab_queue_depth gauge
lab_queue_depth{queue="payment"} 7
lab_queue_depth{queue="email"} 2
# HELP lab_worker_busy Number of synthetic busy workers.
# TYPE lab_worker_busy gauge
lab_worker_busy 3
```

| Thành phần | Ý nghĩa |
| --- | --- |
| `# HELP` | Mô tả metric |
| `# TYPE ... gauge` | Khai báo loại metric |
| `lab_queue_depth` | Tên metric nguồn |
| `{queue="payment"}` | Labels của mẫu |
| `7` | Giá trị mẫu |

Hai dòng `lab_queue_depth` là hai ngữ cảnh label khác nhau. Đây không phải hai giá trị cần tự động cộng vào nhau trong mọi truy vấn; phép gộp phụ thuộc câu hỏi cần trả lời.

Payload trên minh họa định dạng exposition Prometheus dạng văn bản. OpenMetrics có những quy tắc định dạng và content type tương ứng. Endpoint phải trả một định dạng mà integration hỗ trợ, không chỉ một đoạn văn bản có tên metric.

### 2.1. Labels nguồn và tags đích

Label `queue="payment"` có thể trở thành tag tương ứng trên metric được thu theo cấu hình và khả năng integration. Tên metric có thể được thêm prefix hoặc đổi tên.

Cần kiểm tra kết quả cuối cùng. Một label bị đổi tên, loại bỏ hoặc không được hỗ trợ theo đường xử lý sẽ ảnh hưởng truy vấn ở Datadog.

### 2.2. Nhịp scrape khác nhịp thay đổi dữ liệu

Nguồn có thể cập nhật mỗi giây nhưng Agent đọc theo khoảng dài hơn. Gauge thường chỉ phản ánh giá trị ở những lần đọc; các đỉnh rất ngắn giữa hai lần scrape có thể không được thấy.

Tăng tần suất có thể tăng độ chi tiết nhưng cũng tăng tải lên endpoint, Agent và đường dữ liệu. Chọn theo yêu cầu quan sát cùng khả năng của nguồn.

## 3. Chuẩn bị một endpoint tổng hợp

Có thể dùng một ứng dụng đã có endpoint được phép quan sát. Nếu chưa có, ví dụ Node.js dưới đây tạo endpoint cục bộ với dữ liệu cố định, không chứa thông tin người dùng.

Lưu thành `metrics-demo.mjs` trong thư mục thực hành:

```javascript
import http from 'node:http';

const body = [
  '# HELP lab_queue_depth Number of synthetic jobs waiting.',
  '# TYPE lab_queue_depth gauge',
  'lab_queue_depth{queue="payment"} 7',
  'lab_queue_depth{queue="email"} 2',
  '# HELP lab_worker_busy Number of synthetic busy workers.',
  '# TYPE lab_worker_busy gauge',
  'lab_worker_busy 3',
  ''
].join('\n');

const server = http.createServer((request, response) => {
  if (request.method !== 'GET' || request.url !== '/metrics') {
    response.writeHead(404);
    response.end('Not found\n');
    return;
  }

  response.writeHead(200, {
    'content-type': 'text/plain; version=0.0.4; charset=utf-8'
  });
  response.end(body);
});

server.listen(9105, '127.0.0.1', () => {
  console.log('Synthetic metrics endpoint: http://127.0.0.1:9105/metrics');
});
```

Khởi động trong môi trường có Node.js hỗ trợ các API dùng trong ví dụ:

```powershell
node .\metrics-demo.mjs
```

Endpoint chỉ phục vụ dữ liệu tổng hợp trên loopback. Các số 7, 2 và 3 không được đọc từ một hàng đợi thật. Mục đích là kiểm tra cơ chế thu thập và mapping trước khi thay bằng một nguồn thực.

### 3.1. Kiểm tra từ vị trí có ý nghĩa

Từ môi trường có thể truy cập endpoint, kiểm tra:

```powershell
Invoke-WebRequest -Uri 'http://127.0.0.1:9105/metrics'
```

Hoặc với curl:

```bash
curl --fail --max-time 5 http://127.0.0.1:9105/metrics
```

Kết quả cần có HTTP status phù hợp và payload exposition như đã thiết kế. Một trang HTML đăng nhập hoặc trang lỗi reverse proxy không phải endpoint metrics hợp lệ dù request trả được nội dung.

Nếu Agent ở container, `127.0.0.1` trong container Agent không tự trỏ đến ứng dụng chạy trên host hoặc container khác. Cần dùng địa chỉ và cách công bố endpoint phù hợp với mạng được phép.

## 4. Cấu hình OpenMetrics integration

Với Agent cài trực tiếp trên Linux theo cấu trúc thông dụng, file cấu hình thường được tổ chức dưới:

```text
/etc/datadog-agent/conf.d/openmetrics.d/conf.yaml
```

Đường dẫn thực tế phụ thuộc hệ điều hành và cách đóng gói Agent. Với Helm, operator hoặc quản lý cấu hình tập trung, cần đặt nội dung ở nguồn chuẩn của công cụ đó thay vì sửa một file sẽ bị ghi đè.

Ví dụ sử dụng schema có `openmetrics_endpoint`:

```yaml
init_config: {}

instances:
  - openmetrics_endpoint: http://127.0.0.1:9105/metrics
    namespace: learning
    metrics:
      - lab_queue_depth: queue.depth
      - lab_worker_busy: worker.busy
    tags:
      - env:lab
      - service:learning-checkout-api
```

Ý nghĩa:

| Khóa | Vai trò trong ví dụ |
| --- | --- |
| `openmetrics_endpoint` | Địa chỉ Agent đọc dữ liệu |
| `namespace` | Prefix cho tên metric Datadog theo cơ chế integration |
| `metrics` | Những metric nguồn được chọn và tên ánh xạ |
| `tags` | Ngữ cảnh bổ sung cho instance |

Ví dụ dùng gauge nên tên đích kỳ vọng theo mapping là:

```text
lab_queue_depth → learning.queue.depth
lab_worker_busy → learning.worker.busy
```

Kiểm chứng tên thực tế bằng kết quả check và dữ liệu nhận được. Không suy tên mọi loại metric từ quy tắc đơn giản này, nhất là counter và histogram có hậu tố hoặc chuyển đổi theo loại.

### 4.1. Namespace ở đây không phải Kubernetes namespace

`namespace: learning` trong cấu hình OpenMetrics phục vụ tổ chức tên metric. Nó không khai báo namespace của Kubernetes và không tự gắn workload vào một namespace triển khai.

Nếu cần `kube_namespace` hoặc metadata Kubernetes khác, phải có quan hệ nguồn và cơ chế làm giàu phù hợp. Hai khái niệm cùng dùng từ namespace nhưng có vai trò khác nhau.

### 4.2. Không trộn schema giữa các thế hệ hoặc integration

Cấu hình OpenMetrics có thể khác với cơ chế Prometheus/OpenMetrics cũ hoặc integration chuyên biệt. Những khóa như URL nguồn và tùy chọn thu thập phải được dùng theo schema thực sự được bản triển khai hỗ trợ.

Ví dụ trong bài chọn đường cấu hình `openmetrics_endpoint`; không thêm một khóa của cơ chế khác chỉ vì thấy trong một file mẫu cũ. Trước khi chuyển cấu hình, xác định integration và khả năng tương ứng.

### 4.3. Bắt đầu bằng danh sách nhỏ

Hai metric nguồn là đủ để xác nhận đường đi và mapping. Chọn toàn bộ endpoint ngay từ đầu có thể thu hàng nghìn tổ hợp không cần thiết hoặc chạm giới hạn.

Sau khi có dữ liệu đúng, mở rộng theo câu hỏi: cần quan sát throughput, queue, lỗi hay tài nguyên nào. Mỗi metric được thêm nên có người dùng và ý nghĩa rõ.

## 5. Áp dụng và kiểm tra tại Agent

Sau khi đưa cấu hình vào đúng nguồn quản lý, áp dụng theo phương thức triển khai Agent. Một số thay đổi cần nạp lại hoặc khởi động lại theo khả năng được hỗ trợ; không giả định sửa file là đã có hiệu lực.

Với cách cài Linux thông dụng, các lệnh chẩn đoán thường dùng:

```bash
sudo datadog-agent configcheck
sudo datadog-agent check openmetrics
sudo datadog-agent status
```

Cách gọi có thể khác ở Windows hoặc trong container. Lệnh chạy check thực sự đọc các mục tiêu của integration, nên dùng trong phạm vi được phép và biết instance nào sẽ được kiểm tra.

### 5.1. Kiểm tra cấu hình được nạp

Tìm instance có endpoint `http://127.0.0.1:9105/metrics`, namespace và danh sách metrics đúng. Nếu không thấy, kiểm tra đường dẫn, nguồn sinh cấu hình, YAML và việc áp dụng.

Cấu hình được nhận diện chưa chứng minh endpoint truy cập được hoặc payload parse được.

### 5.2. Kiểm tra lần chạy check

Kỳ vọng thấy check đọc được endpoint và phát các metric gauge đã chọn. Nếu lỗi, phân loại:

- Không kết nối được: địa chỉ, port, network namespace hoặc nguồn chưa chạy.
- HTTP không phù hợp: route, xác thực, reverse proxy hoặc trạng thái nguồn.
- TLS thất bại: hostname, CA, chứng thư, thời gian hoặc tuyến proxy.
- Parse thất bại: định dạng exposition hoặc nội dung không như kỳ vọng.
- Không có metric được chọn: tên nguồn và cấu hình chọn/mapping.

Một lần chạy thủ công thành công vẫn cần được đối chiếu với lịch chạy thực và đường gửi Agent đến Datadog.

### 5.3. Kiểm tra trạng thái dài hơn một lần

Đảm bảo check tiếp tục chạy, không lỗi lặp và Agent gửi được dữ liệu. Nếu endpoint thỉnh thoảng chậm, cần quan sát timeout và tài nguyên của nguồn, không chỉ một lần gọi nhanh ở terminal.

Đầu ra chẩn đoán có thể chứa địa chỉ, cấu hình hoặc thông tin hạ tầng. Chỉ chia sẻ phần cần thiết và không đưa giá trị bí mật vào báo cáo.

## 6. Truy vấn metric trong Datadog

Mở chức năng khám phá hoặc truy vấn metrics trong đúng organization, chọn khoảng thời gian sau khi check hoạt động.

Tìm hai tên đích của ví dụ:

```text
learning.queue.depth
learning.worker.busy
```

Truy vấn minh họa:

```text
avg:learning.queue.depth{env:lab,service:learning-checkout-api} by {queue}
```

Với một nguồn lab duy nhất, kỳ vọng có nhóm `payment` gần 7 và `email` gần 2 theo mức tổng hợp đang xem.

Truy vấn cho worker:

```text
avg:learning.worker.busy{env:lab,service:learning-checkout-api}
```

Kỳ vọng giá trị gần 3 trong khoảng nguồn hoạt động. Dữ liệu cố định nên biểu đồ không có biến động nghiệp vụ; điều này giúp kiểm tra tên, tag và tuyến trước.

### 6.1. Xác nhận label đã thành tag đúng nghĩa

Kiểm tra `queue` có mặt trên queue metric, trong khi worker metric không cần có label đó. Cần phân biệt thiếu tag do lỗi với việc nguồn không có chiều đó theo thiết kế.

Các tag chung của Agent và ngữ cảnh nguồn có thể được bổ sung. Nếu thấy service/env mâu thuẫn, tìm nơi gán giá trị thay vì sửa truy vấn để chấp nhận cả hai.

### 6.2. Chọn tổng hợp phù hợp

Nếu hai queue là độc lập, tổng có thể mô tả tổng backlog. Nếu nhiều exporter cùng đo một queue dùng chung, cộng mọi chuỗi có thể đếm lặp.

Cần biết mỗi mẫu đại diện tài nguyên nào, rồi chọn lọc/phân nhóm/tổng hợp. Một metric gauge không tự chỉ định phải dùng `sum` hay `avg` cho mọi câu hỏi.

## 7. Khi nguồn có counter

Counter thường biểu diễn một tổng tăng dần và có thể reset khi tiến trình hoặc nguồn khởi động lại. Một metric đếm request nguồn có thể mang hậu tố `_total` theo quy ước exposition.

Integration cần chuyển nó theo ngữ nghĩa được hỗ trợ, thay vì xem tổng tích lũy như số request mới ở mỗi lần đọc. Tên lựa chọn và tên đích có thể có quy tắc xử lý hậu tố theo loại cùng phiên bản integration.

Khi thêm counter:

1. Đọc phần `TYPE` và ý nghĩa nguồn.
2. Xác nhận quy tắc chọn tên, đặc biệt với hậu tố như `_total`.
3. Xem check thực sự phát metric nào và kiểu gì.
4. Tạo một số sự kiện hữu hạn để quan sát sự thay đổi.
5. Kiểm tra hành vi khi nguồn reset trong lab nếu đó là yêu cầu quan trọng.
6. Dùng phép biểu diễn count/rate phù hợp trong truy vấn.

Không sửa counter thành gauge chỉ để tránh một tên hậu tố chưa hiểu. Việc đó thay ý nghĩa và có thể tạo biểu đồ sai về throughput.

## 8. Khi nguồn có histogram hoặc summary

### 8.1. Histogram tạo nhiều chuỗi nguồn

Một histogram cổ điển có thể xuất các bucket cùng tổng giá trị và số quan sát. Nếu một nhóm label có `b` bucket, riêng các bucket cộng với `_sum` và `_count` đã tạo nhiều chuỗi nguồn.

Nhân thêm các tổ hợp route, status hoặc nhóm khác, số mẫu có thể tăng nhanh. Đây là mô hình số liệu nguồn, không phải công thức tính phí trực tiếp trong Datadog.

### 8.2. Xác định cách chuyển trước khi thu rộng

Các lựa chọn thu bucket, chuyển thành dạng dữ liệu phù hợp hoặc giữ các phần thống kê phụ thuộc integration, phiên bản và cấu hình. Cần biết kết quả đích hỗ trợ câu hỏi nào, chẳng hạn percentile gộp hay trung bình từ tổng/số lượng.

Không mặc định các bucket tự trở thành một distribution có thể truy vấn mọi percentile theo đúng ý định. Xác nhận cấu hình chuyển đổi và truy vấn thực tế.

### 8.3. Summary và percentile không cộng gộp đơn giản

Một summary có thể xuất quantile được tính ở nguồn. Trung bình p95 của nhiều instance không tạo ra p95 toàn hệ thống.

Nếu mục tiêu là phân vị của tập request gộp, cần dữ liệu và cơ chế tổng hợp phù hợp. Thu một giá trị tên p95 dưới dạng gauge chỉ giữ giá trị đó, không khôi phục được toàn bộ phân bố đã tạo nên nó.

## 9. Kiểm soát labels và cardinality

Một endpoint có thể có ít tên metric nhưng rất nhiều tổ hợp labels. Ví dụ:

```text
route × status × region × customer_id
```

Nếu `customer_id` hoặc request ID có nhiều giá trị, số chuỗi có thể tăng mạnh. Các labels chứa URL đầy đủ hoặc mã riêng cũng dễ tạo nhóm liên tục mới.

### 9.1. Chọn các chiều có giá trị quan sát

| Label | Lợi ích | Điều cần cân nhắc |
| --- | --- | --- |
| Route chuẩn hóa | Nhóm hành vi endpoint | Dùng `/orders/{id}` thay vì mỗi URL riêng khi mục tiêu là route |
| Kết quả/status | Phân biệt thành công và lỗi | Hiểu mức nhóm cùng ý nghĩa của mã |
| Queue hoặc component ổn định | Định vị thành phần | Tập giá trị có được quản lý không |
| Request/customer ID | Điều tra chi tiết | Thường phù hợp hơn ở logs/traces, tránh đưa vào mọi metric |
| Token, email hoặc nội dung nhạy cảm | Hiếm khi cần cho metric | Không thu chỉ để tiện lọc |

### 9.2. Bỏ label có thể làm mất khả năng phân biệt nguồn

Không xóa label chỉ vì nó nhiều giá trị mà chưa hiểu mỗi chuỗi đang đại diện cái gì. Nếu hai nguồn khác nhau bị gộp thành cùng một ngữ cảnh, có thể mất nghĩa hoặc có hành vi tổng hợp không mong muốn.

Chọn cách giảm tại nguồn, chuẩn hóa route hoặc dùng tùy chọn xử lý được hỗ trợ. Sau thay đổi, kiểm tra kết quả và phép tổng hợp, không chỉ số chuỗi giảm.

### 9.3. Không mặc định có các labels của Prometheus server

Khi Agent đọc exporter trực tiếp, một số labels từng được thêm bởi cấu hình target hoặc relabeling trong Prometheus server có thể không tự xuất hiện. Cần xác định nguồn của từng label và bổ sung ngữ cảnh bằng cơ chế phù hợp.

Việc payload exporter có các metric giống nhau không bảo đảm toàn bộ ngữ cảnh truy vấn trước đó được giữ nguyên khi đổi tuyến thu thập.

## 10. Mạng, xác thực và bảo vệ endpoint

Endpoint metrics có thể chứa thông tin nội bộ về service, tài nguyên hoặc cấu trúc triển khai. Chỉ công bố phạm vi cần để thành phần thu thập được phép truy cập.

Nếu nguồn cần HTTPS hoặc xác thực, cấu hình theo khả năng integration và cơ chế quản lý bí mật của môi trường. Không ghi mật khẩu/token thật vào ví dụ hoặc dùng tùy chọn bỏ xác thực TLS làm giải pháp mặc định.

Kiểm tra từ nơi Agent chạy. Laptop gọi được endpoint không chứng minh Agent ở một network namespace khác có cùng đường truy cập.

Với Kubernetes hoặc container, có thể dùng tự động phát hiện theo cơ chế được hỗ trợ. Nếu đồng thời giữ một cấu hình tĩnh trỏ cùng mục tiêu, cần kiểm tra nguy cơ scrape lặp.

## 11. Những lỗi thường gặp

| Triệu chứng | Khả năng cần kiểm tra | Cách xác minh |
| --- | --- | --- |
| HTTP trả 200 nhưng check parse lỗi | Payload không phải exposition hợp lệ | Xem content type và nội dung thực, tránh trang HTML trung gian |
| Check không kết nối được loopback | Agent và exporter khác phạm vi mạng | Địa chỉ từ môi trường Agent và cách công bố endpoint |
| Check chạy nhưng không có metric đã chọn | Tên nguồn hoặc mapping không khớp | Payload thực, quy tắc loại/hậu tố, đầu ra check |
| Metric có prefix khác mong đợi | Namespace hoặc mapping | Cấu hình hiệu lực và tên metric đích |
| Gauge có giá trị khác số nguồn vừa nhìn | Nhiều nguồn, thời điểm hoặc tổng hợp | Tách theo tag, cùng cửa sổ và phép tổng hợp |
| Counter tăng không đúng tốc độ | Hiểu sai tổng tích lũy/count/rate/reset | Hợp đồng nguồn và kiểu metric đích |
| Số nhóm tăng mạnh | Labels động hoặc chọn quá nhiều metric | Số tổ hợp thực tế và thay đổi nguồn |
| Dữ liệu lặp | Scrape tĩnh và discovery cùng mục tiêu | Danh sách instance hiệu lực và địa chỉ nguồn |
| Có log nhưng không có metrics endpoint | Hai tuyến cấu hình độc lập | Kiểm tra integration OpenMetrics riêng |
| Check khỏe nhưng Datadog không thấy | Đường gửi, site/organization hoặc truy vấn | Trạng thái Agent và dữ liệu mới theo tag/thời gian |

## 12. Mở rộng từ lab sang nguồn thật

Sau khi hai gauge mẫu đã hoạt động:

1. Chọn một endpoint thật được phép quan sát.
2. Lấy một tập metric nhỏ gắn với câu hỏi vận hành.
3. Ghi tên nguồn, loại, đơn vị, labels và tên đích mong đợi.
4. Kiểm tra counter/histogram theo quy tắc của integration, không suy từ gauge mẫu.
5. Đánh giá cardinality trước và sau thu thập.
6. Xác nhận không có tuyến khác đang thu trùng ngoài ý muốn.
7. Kiểm tra dashboard hoặc monitor quan trọng bằng dữ liệu mới.
8. Ghi chủ sở hữu, nhịp scrape và cách xử lý khi endpoint lỗi.

Thu qua OpenMetrics tổng quát có thể tạo dữ liệu thuộc phạm vi custom metrics theo sản phẩm và cấu hình sử dụng. Cần xem thông tin sử dụng thực tế của tài khoản, không ước lượng chi phí chỉ từ số tên xuất hiện trong file nguồn.

Khi không còn dùng nguồn lab, dừng ứng dụng và cập nhật cấu hình check theo vòng đời bài học. Một check tiếp tục gọi endpoint đã dừng sẽ tạo lỗi không có giá trị vận hành.

## 13. Bài thực hành và tiêu chí hoàn thành

Thực hiện trên nguồn tổng hợp hoặc môi trường được phép:

1. Đọc endpoint và chỉ ra tên, loại, labels cùng giá trị của từng mẫu.
2. Cấu hình OpenMetrics integration với hai gauge được chọn.
3. Áp dụng thay đổi ở nguồn cấu hình Agent chuẩn.
4. Kiểm tra instance và lần chạy check.
5. Tìm tên metric đích trong Datadog.
6. Phân nhóm `learning.queue.depth` theo `queue`, giải thích hai giá trị nguồn.
7. Xác nhận tag môi trường/service và ngữ cảnh nguồn phù hợp.
8. Giải thích khác biệt giữa namespace metric và Kubernetes namespace.
9. Mô tả điều phải kiểm tra trước khi thêm một counter hoặc histogram.
10. Chỉ ra một label có thể làm cardinality tăng và cách xử lý có giữ ngữ nghĩa.

Báo cáo kết quả cần có endpoint nguồn, metric được chọn, mapping, bằng chứng check hoạt động và truy vấn thấy dữ liệu mới. Khi nối được những phần này, người học đã có một đường thu Prometheus/OpenMetrics có thể giải thích, kiểm chứng và mở rộng theo nhu cầu quan sát thực tế.