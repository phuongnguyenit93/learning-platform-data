# Grafana là gì và giải quyết bài toán trực quan hóa dữ liệu nào?

## 1. Bối cảnh: hệ thống đang chạy nhưng khó biết điều gì đang xảy ra

Một hệ thống có thể gồm API, cơ sở dữ liệu, hàng đợi, dịch vụ nền và nhiều máy chủ hoặc container. Khi người dùng phản ánh thao tác thanh toán chậm, nhóm vận hành thường phải trả lời một chuỗi câu hỏi: sự cố bắt đầu lúc nào, ảnh hưởng tới bao nhiêu yêu cầu, dịch vụ nào có dấu hiệu bất thường và nguyên nhân nằm ở đâu?

Dữ liệu để trả lời các câu hỏi đó thường đã tồn tại nhưng nằm ở nhiều nơi:

- **Metrics (số liệu theo thời gian):** số yêu cầu mỗi giây, tỷ lệ lỗi, độ trễ, CPU, bộ nhớ, độ sâu hàng đợi.
- **Logs (nhật ký sự kiện):** thông báo lỗi, timeout, hoạt động của ứng dụng và thông tin ngữ cảnh khi xử lý yêu cầu.
- **Traces (vết thực thi phân tán):** đường đi của một yêu cầu qua các dịch vụ, thời lượng của từng bước và quan hệ giữa các bước.

Xem từng nguồn riêng lẻ dễ khiến người điều tra bỏ lỡ mối liên hệ giữa các tín hiệu. Chẳng hạn, biểu đồ độ trễ tăng cho biết **có vấn đề**, log timeout gợi ý **điều gì bất thường**, còn trace có thể giúp xác định **yêu cầu bị chậm ở bước nào**. Đây là bài toán mà Grafana được thiết kế để hỗ trợ.

## 2. Grafana là gì?

**Grafana là nền tảng truy vấn, trực quan hóa và khám phá dữ liệu** qua giao diện web. Grafana kết nối với các **data source** (nguồn dữ liệu), thực hiện truy vấn, hiển thị kết quả thành biểu đồ hoặc bảng và cho phép ghép nhiều góc nhìn vào một **dashboard**. Trong ngữ cảnh observability, Grafana giúp người học và kỹ sư quan sát trạng thái hệ thống, phát hiện bất thường và điều tra sự cố dựa trên metrics, logs và traces.

Ví dụ, một dashboard cho dịch vụ `checkout` có thể trình bày cùng lúc lượng truy cập, tỷ lệ lỗi HTTP 5xx, độ trễ p95 và mức sử dụng tài nguyên. Khi phát hiện đỉnh bất thường, người vận hành mở **Explore** để xem dữ liệu chi tiết, rồi dùng liên kết tới log hoặc trace tương ứng nếu các nguồn đã được cấu hình để liên kết với nhau.

Trong phạm vi module **`OBSERVABILITY_VISUALIZATION_GRAFANA`**, mục tiêu là biết cách thiết kế dashboard, truy vấn và trực quan hóa dữ liệu từ **Prometheus, Loki, Tempo hoặc nguồn tương thích**; sau đó dùng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phục vụ phân tích sự cố hệ thống.

Một phân biệt quan trọng: **Grafana không mặc nhiên thu thập và lưu trữ toàn bộ telemetry của ứng dụng**. Grafana thường là lớp truy vấn và hiển thị phía trên những hệ thống đang thu thập, xử lý hoặc lưu dữ liệu. Việc kết nối data source không tự động tạo ra metrics, logs hay traces nếu ứng dụng chưa phát sinh và chuyển chúng đến nguồn dữ liệu phù hợp.

## 3. Grafana giải quyết những bài toán gì?

| Bài toán thực tế | Khi chưa có góc nhìn thống nhất | Grafana hỗ trợ như thế nào |
| --- | --- | --- |
| Quan sát sức khỏe dịch vụ | Phải kiểm tra nhiều công cụ hoặc nhiều câu truy vấn riêng | Dashboard gộp các chỉ số quan trọng trên cùng mốc thời gian |
| Phát hiện xu hướng và bất thường | Khó nhận ra tỷ lệ lỗi tăng dần hay độ trễ tăng theo đợt | Biểu đồ theo thời gian, ngưỡng hiển thị và khả năng thay đổi khoảng thời gian |
| So sánh môi trường, cụm và dịch vụ | Phải tạo nhiều dashboard gần giống nhau | **Variables** cho phép chọn `environment`, `cluster` hoặc `service` bằng bộ lọc |
| Điều tra một sự cố | Biết CPU tăng nhưng chưa rõ người dùng bị ảnh hưởng ra sao | **Explore**, truy vấn chi tiết và liên kết giữa metrics, logs, traces giúp thu hẹp giả thuyết |
| Phối hợp giữa các nhóm | Mỗi người dùng hình ảnh và định nghĩa chỉ số khác nhau | Dashboard chung, cách đặt đơn vị, mô tả panel và quyền truy cập theo vai trò |
| Duy trì cấu hình ổn định | Dashboard bị thay đổi thủ công hoặc khó tái tạo ở môi trường mới | **Provisioning** và API hỗ trợ quản lý data source, dashboard dưới dạng cấu hình có thể kiểm soát phiên bản |

Grafana vì vậy đặc biệt hữu ích khi dữ liệu có tính **thời gian**, đến từ **nhiều nguồn** và cần được biến thành góc nhìn vận hành có thể chia sẻ. Tuy nhiên, một dashboard đẹp không thay thế cho dữ liệu đầu vào chính xác, instrumentation đầy đủ hay quá trình phân tích nguyên nhân gốc.

## 4. Grafana nằm ở đâu trong kiến trúc observability?

Một kiến trúc thông dụng có các lớp: **phát sinh tín hiệu → thu thập/chuyển tiếp → lưu và truy vấn → trực quan hóa, điều tra**. Mỗi lớp giải quyết một nhiệm vụ khác nhau.

```mermaid
flowchart LR
    A["Ứng dụng, dịch vụ, hạ tầng"]
    P["Prometheus<br/>Metrics"]
    L["Loki<br/>Logs"]
    T["Tempo<br/>Traces"]
    G["Grafana<br/>Dashboard · Explore"]
    U["Kỹ sư phát triển và vận hành"]

    A -->|"Expose metrics / được scrape"| P
    A -->|"Đẩy logs qua agent hoặc collector"| L
    A -->|"Gửi spans qua SDK / collector"| T
    P -->|"Truy vấn PromQL"| G
    L -->|"Truy vấn LogQL"| G
    T -->|"Tra cứu trace / TraceQL"| G
    G --> U
```

Sơ đồ mô tả **vai trò logic**, không bắt buộc mọi hệ thống phải dùng đúng ba sản phẩm trên hoặc đúng một tuyến thu thập. Chẳng hạn, ứng dụng có thể xuất metrics để Prometheus scrape, còn logs và traces được đưa qua agent hoặc OpenTelemetry Collector. Một số triển khai dùng nguồn tương thích khác như hệ thống metrics hỗ trợ PromQL, database SQL hoặc API phù hợp với data source plugin của Grafana.

| Thành phần | Trách nhiệm chính | Điều không nên nhầm lẫn |
| --- | --- | --- |
| **Instrumentation / exporter / collector** | Tạo, thu thập hoặc chuyển các tín hiệu quan sát | Không tự động cung cấp dashboard nghiệp vụ |
| **Prometheus** | Thu thập, lưu và truy vấn chuỗi thời gian metrics; thường dùng **PromQL** | Không phải công cụ lưu logs chi tiết hay traces phân tán |
| **Loki** | Lưu và truy vấn logs theo mô hình nhãn; thường dùng **LogQL** | Một dòng log không tự thay thế được biểu đồ độ trễ tổng thể |
| **Tempo** | Lưu và tra cứu distributed traces; hỗ trợ tìm kiếm/truy vấn trace | Trace riêng lẻ không cho biết trực tiếp tỷ lệ lỗi của toàn dịch vụ |
| **Grafana** | Kết nối data sources, truy vấn, trực quan hóa, điều tra và liên kết tín hiệu | Không tự đảm bảo dữ liệu nguồn có sẵn, đúng hoặc đủ độ chi tiết |

**Data source** trong Grafana là cấu hình cho biết Grafana truy vấn hệ thống nào và truy cập bằng cách nào. Khi chọn data source Prometheus cho một panel, Grafana gửi truy vấn thích hợp tới Prometheus và hiển thị kết quả; khi chọn Loki, câu truy vấn và dạng dữ liệu có thể khác hẳn. Grafana không biến mọi loại dữ liệu thành một mô hình lưu trữ duy nhất.

## 5. Ba tín hiệu cần hiểu khi trực quan hóa sự cố

| Tín hiệu | Câu hỏi phù hợp | Ví dụ quan sát | Điểm cần lưu ý |
| --- | --- | --- | --- |
| **Metrics** | *Hệ thống đang hoạt động tốt đến đâu? Xu hướng đổi từ lúc nào?* | Requests/s, error rate, latency p95, CPU | Thường là dữ liệu tổng hợp; một điểm trên biểu đồ không cho biết đầy đủ từng yêu cầu |
| **Logs** | *Sự kiện hoặc lỗi cụ thể nào đã xảy ra?* | `upstream timeout`, lỗi kết nối DB, mã lỗi | Có thể rất nhiều dòng và thiếu ngữ cảnh nếu không kèm nhãn, timestamp hoặc correlation ID |
| **Traces** | *Một yêu cầu đi qua những dịch vụ và bước nào? Bước nào chậm?* | Trace `checkout → payment → database` | Cần instrumentation và liên kết span phù hợp; lấy mẫu có thể khiến một số yêu cầu không có trace |

Ba tín hiệu bổ sung cho nhau. Ví dụ, một tỷ lệ lỗi 5xx tăng trên dashboard **không đủ để kết luận** cơ sở dữ liệu là nguyên nhân. Cần đối chiếu mốc thời gian, log liên quan và trace thực tế trước khi đưa ra kết luận. Một trace chậm cũng không chứng minh mọi yêu cầu đều chậm; phải kiểm tra metrics trên tập yêu cầu tương ứng.

Liên kết giữa các tín hiệu cũng **không tự xuất hiện chỉ vì kết nối đủ ba data source**. Để đi từ log sang trace, hệ thống thường cần ghi `trace_id` vào log và cấu hình liên kết hoặc trích xuất trường tương ứng. Để đi từ biểu đồ metrics tới logs, có thể cấu hình **data links** dựa trên nhãn dịch vụ, môi trường và khoảng thời gian. Khả năng liên kết cụ thể phụ thuộc dữ liệu, plugin và cấu hình triển khai.

## 6. Những khái niệm Grafana người mới cần nắm

### 6.1. Dashboard và panel

- **Dashboard:** trang chứa nhiều panel để trả lời một bộ câu hỏi cụ thể, ví dụ “Dịch vụ `checkout` có đang đáp ứng mục tiêu vận hành không?”.
- **Panel:** một thành phần trên dashboard, có truy vấn, kiểu hiển thị, đơn vị và tùy chọn riêng. Ví dụ: biểu đồ time series của p95 latency, stat tổng số lỗi hoặc bảng các endpoint có tỷ lệ lỗi cao.
- **Time range:** khoảng thời gian đang xem như “15 phút gần nhất” hay khoảng thời gian tuyệt đối; chọn sai khoảng thời gian có thể bỏ lỡ sự cố.
- **Refresh:** tần suất dashboard thực hiện lại truy vấn khi tự cập nhật. Làm mới liên tục có thể tăng tải lên data source.

Một dashboard hiệu quả thường trình bày theo thứ tự: **trạng thái tổng quan → tín hiệu bất thường → chi tiết để điều tra**. Nhiều panel không đồng nghĩa với quan sát tốt hơn nếu người xem không biết phải nhìn vào đâu trước.

### 6.2. Explore

**Explore** phù hợp với thao tác điều tra mang tính tương tác: đổi nhanh câu truy vấn, xem log theo mốc thời gian, thử bộ lọc hoặc mở trace liên quan. Dashboard ưu tiên một góc nhìn ổn định, dùng lặp lại; Explore ưu tiên các câu hỏi phát sinh trong lúc phân tích sự cố. Một quy trình phổ biến là **thấy bất thường trên dashboard → mở Explore → kiểm chứng giả thuyết → lưu truy vấn hoặc cải thiện dashboard khi nhận ra tín hiệu quan trọng**.

### 6.3. Variables (biến dashboard)

Variable cho phép sử dụng cùng một dashboard với các giá trị khác nhau. Ví dụ, tạo biến `$service` để lựa chọn `checkout`, `catalog` hoặc `payment`; khi đó truy vấn metrics có thể lọc theo dịch vụ được chọn. Có thể kết hợp biến `$environment` (`dev`, `staging`, `prod`) để tránh tạo riêng một dashboard cho mỗi môi trường.

Giá trị biến cần khớp với labels hoặc trường thực tế trong dữ liệu nguồn. Biến giúp tái sử dụng nhưng **không phải cơ chế phân quyền bảo mật**: người xem không nên được xem dữ liệu nhạy cảm chỉ vì giao diện ẩn một lựa chọn.

### 6.4. Transformations (biến đổi kết quả truy vấn)

Transformation xử lý dữ liệu trả về cho panel, chẳng hạn đổi tên cột, chọn trường, tính trường dẫn xuất hoặc kết hợp kết quả trong phạm vi được hỗ trợ. Đây là bước hữu ích để biến dữ liệu kỹ thuật thành bảng hoặc biểu đồ dễ đọc.

Transformation **khác với việc thay đổi dữ liệu ở nguồn**. Nó không sửa series trong Prometheus, dòng log trong Loki hay trace trong Tempo. Một transformation phức tạp cũng không bù được cho một truy vấn nguồn sai về ý nghĩa thống kê hoặc sai nhãn.

### 6.5. Data links và liên kết tín hiệu

**Data links** giúp chuyển từ điểm dữ liệu hoặc panel sang một dashboard khác, Explore hay URL có ngữ cảnh. Ví dụ, người xem bấm vào đường biểu diễn độ trễ của `checkout` để mở góc nhìn logs cho đúng dịch vụ và mốc thời gian. Với dữ liệu và cấu hình phù hợp, có thể liên kết log chứa `trace_id` tới trace tương ứng trong Tempo.

Mục tiêu là giữ nguyên **ngữ cảnh điều tra**: dịch vụ nào, môi trường nào, thời điểm nào và dấu vết nào. Nếu liên kết làm mất các thông tin đó, người vận hành sẽ phải tìm lại từ đầu.

### 6.6. Phân quyền, provisioning và alerting

**Phân quyền** giúp quản lý ai có thể xem hoặc sửa dashboard, thư mục và các tài nguyên được hỗ trợ; mô hình quyền cụ thể phụ thuộc phiên bản, cấu hình và gói sản phẩm. Quyền trong Grafana không thay thế cho cơ chế kiểm soát truy cập ở data source hoặc hệ thống lưu trữ. Cần xem xét cả hai lớp khi dữ liệu chứa thông tin nhạy cảm.

**Provisioning** cho phép khai báo các cấu hình như data sources và dashboards theo cách có thể tái tạo, thay vì cấu hình mọi môi trường hoàn toàn bằng tay. Tùy trường hợp có thể dùng tệp cấu hình, API hoặc quy trình quản lý hạ tầng phù hợp. Cách làm này hỗ trợ kiểm soát phiên bản, đánh giá thay đổi và giảm sai lệch giữa các môi trường.

**Alerting** cho phép định nghĩa quy tắc đánh giá dữ liệu và thông báo khi điều kiện được thỏa mãn; hiệu quả phụ thuộc chất lượng tín hiệu, nguồn dữ liệu và tuyến thông báo. Bài học này tập trung vào bài toán trực quan hóa và điều tra: một alert hữu ích nên dẫn người trực ca tới dashboard và dữ liệu đủ ngữ cảnh để kiểm chứng.

## 7. Ví dụ xuyên suốt: điều tra dịch vụ thanh toán chậm

Giả sử một hệ thống bán hàng có các dịch vụ `frontend`, `checkout`, `payment` và `inventory`. Người dùng bắt đầu phản ánh thao tác thanh toán chậm. Nhóm vận hành đã có Prometheus cho metrics, Loki cho logs và Tempo cho traces; ứng dụng có ghi nhãn dịch vụ và trace ID cần thiết.

### Bước 1: Nhận biết phạm vi ảnh hưởng bằng dashboard

Dashboard **Checkout Overview** gồm bốn panel nền tảng:

| Panel | Ý nghĩa | Kiểu hiển thị gợi ý |
| --- | --- | --- |
| Request rate | Lượng yêu cầu phục vụ mỗi giây, có giảm hay tăng đột ngột không | Time series |
| Error rate | Tỷ lệ yêu cầu lỗi trên tổng yêu cầu | Time series, đơn vị % |
| Latency p95 | 95% yêu cầu có độ trễ không vượt quá giá trị quan sát được; cho biết phần đuôi độ trễ | Time series, đơn vị ms hoặc s |
| Saturation | Số kết nối đang chờ, độ sâu hàng đợi, CPU hoặc chỉ số nghẽn phù hợp | Time series / stat |

Chẳng hạn, p95 latency tăng trong khi request rate ít thay đổi. Điều này gợi ý hiệu năng suy giảm, nhưng chưa chỉ ra nguồn gốc. Người vận hành chọn cùng khoảng thời gian cho các panel và kiểm tra tỷ lệ lỗi có tăng đồng thời hay không.

Ví dụ truy vấn **PromQL**, với giả định ứng dụng có metrics `http_requests_total`, `http_request_duration_seconds_bucket`, nhãn `job="checkout"` và `status`:

```promql
# Requests per second của checkout
sum(rate(http_requests_total{job="checkout"}[5m]))
```

```promql
# Tỷ lệ HTTP 5xx; nhân 100 nếu panel hiển thị theo thang 0–100%
sum(rate(http_requests_total{job="checkout",status=~"5.."}[5m]))
/
sum(rate(http_requests_total{job="checkout"}[5m]))
```

```promql
# p95 từ classic histogram (đơn vị giây)
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
  )
)
```

Đây là **tên metric và nhãn giả định để minh họa**, không phải bộ metric có sẵn trong mọi hệ thống. Khi thực hành phải kiểm tra tên metric, labels và loại histogram thực tế. Đối với tỷ lệ lỗi, nếu không có yêu cầu trong khoảng truy vấn thì mẫu số bằng 0; cần hiển thị và diễn giải trạng thái thiếu dữ liệu đúng cách. Với panel được cấu hình đơn vị **Percent (0.0–1.0)**, biểu thức tỷ lệ từ 0 đến 1 có thể được định dạng thành phần trăm mà không phải nhân 100 trong truy vấn.

### Bước 2: Mở Explore để tìm logs bất thường

Nếu độ trễ tăng sau khi gọi `payment`, kỹ sư mở Explore với data source Loki, thu hẹp thời gian quanh khoảng bất thường và lọc log dịch vụ liên quan:

```logql
{app="payment"} |= "timeout"
```

Ví dụ này giả định Loki có nhãn `app="payment"` và log chứa từ `timeout`. Có thể đổi bộ lọc theo nhãn, thông báo lỗi hoặc correlation ID thực tế. Nếu log không chứa ngữ cảnh cần thiết thì **không được tự kết luận** rằng mọi yêu cầu chậm đều do timeout.

### Bước 3: Mở trace để xác định bước tiêu tốn thời gian

Từ một log có `trace_id`, nếu data link đã cấu hình, mở trace tương ứng trong Tempo. Một trace ví dụ có thể cho thấy luồng `frontend → checkout → payment → database`, trong đó span truy vấn cơ sở dữ liệu của `payment` kéo dài bất thường. Trace cung cấp bằng chứng cụ thể cho **một yêu cầu**; nhóm cần kiểm tra nhiều mẫu và metrics phù hợp trước khi kết luận mức độ ảnh hưởng toàn hệ thống.

### Bước 4: Tổng hợp bằng chứng và cải thiện khả năng quan sát

Sau điều tra, nhóm có thể bổ sung panel về độ trễ phụ thuộc `payment`, thêm biến chọn môi trường và cấu hình liên kết từ panel lỗi sang Explore. Nếu phát hiện thiếu `trace_id` trong logs, cần cập nhật instrumentation hoặc pipeline log trước; chỉ thay đổi dashboard không thể tạo ra dữ liệu chưa được thu thập.

Từ một phản ánh “thanh toán chậm”, Grafana hỗ trợ chuyển thành chuỗi kiểm chứng **mức độ ảnh hưởng → thời điểm bất thường → sự kiện liên quan → đường đi của yêu cầu → giả thuyết có bằng chứng**.

## 8. Nguyên tắc thiết kế dashboard có ích trong vận hành

1. **Bắt đầu từ câu hỏi vận hành.** Dashboard tổng quan dịch vụ nên trả lời “Có lỗi không?”, “Chậm không?”, “Có đang quá tải không?” trước khi liệt kê hàng chục chỉ số kỹ thuật.
2. **Chọn đúng cách tổng hợp và đơn vị.** Counters thường được xem dưới dạng tốc độ hoặc tỷ lệ; latency cần ghi rõ giây, mili giây và phân vị; tỷ lệ phần trăm cần đúng thang giá trị.
3. **Giữ mốc thời gian nhất quán.** Khi so sánh metrics với log và trace, phải kiểm tra time range, múi giờ, độ phân giải và độ trễ đưa dữ liệu vào hệ thống.
4. **Tạo đường đi tới dữ liệu gốc.** Panel báo đỏ cần giúp người dùng mở truy vấn, log hoặc trace liên quan; một dashboard chỉ có các con số tổng hợp thường chưa đủ để điều tra.
5. **Chọn labels và variables có chủ đích.** Labels có độ phân biệt quá cao, ví dụ gắn một user ID riêng cho mỗi chuỗi metric, có thể gây bùng nổ số chuỗi và tăng chi phí lưu/truy vấn.
6. **Giải thích tình trạng thiếu dữ liệu.** `No data`, dữ liệu đến muộn hoặc exporter ngừng hoạt động không đồng nghĩa hệ thống đang khỏe. Xác định rõ ý nghĩa của khoảng trống và trạng thái nguồn truy vấn.
7. **Tách quyền xem và quyền sửa phù hợp.** Dashboard dùng chung cần nhất quán; các thao tác sửa, provisioning và truy cập nguồn dữ liệu phải được quản lý theo vai trò.

Một panel có thể trông hợp lý nhưng sai về mặt phân tích nếu dùng sai mẫu số, cộng nhầm các series có ý nghĩa khác nhau hoặc so sánh dữ liệu từ hai khoảng thời gian không tương thích. Trực quan hóa tốt đòi hỏi hiểu dữ liệu và câu hỏi trước khi chọn biểu đồ.

## 9. Khi nào Grafana phù hợp và đâu là giới hạn?

**Phù hợp** khi nhóm cần dashboard vận hành theo thời gian, theo dõi service health, khám phá logs/traces, liên kết tín hiệu và chia sẻ một góc nhìn chung giữa phát triển, SRE và vận hành. Grafana cũng có thể trực quan hóa các nguồn dữ liệu khác nếu có data source plugin tương ứng, nhưng trong module này trọng tâm là **observability cho hệ thống**.

**Những giới hạn cần nhận biết:**

- **Không có telemetry đầu vào thì không có sự quan sát đầy đủ.** Muốn phân tích logs, traces hoặc metrics cần cấu hình ứng dụng, agent/collector và hệ thống lưu trữ thích hợp.
- **Dashboard không tự chứng minh nguyên nhân gốc.** Biểu đồ tương quan là dấu hiệu để điều tra; cần bằng chứng khác để kết luận quan hệ nhân quả.
- **Tốc độ và phạm vi truy vấn phụ thuộc nguồn dữ liệu.** Retention, sampling, cardinality, phân quyền và chi phí lưu trữ đều ảnh hưởng đến những gì Grafana có thể hiển thị.
- **Không phải tính năng nào cũng có trong mọi cấu hình.** Plugin, phiên bản, bản phân phối và gói sản phẩm có thể quyết định những lựa chọn tích hợp, phân quyền hoặc quản trị hiện có.

## 10. Tóm lược kiến thức cần nhớ

Grafana là **lớp truy vấn, khám phá và trực quan hóa** giúp biến dữ liệu quan sát phân tán thành các góc nhìn phục vụ vận hành. Trong kiến trúc điển hình, **Prometheus** cung cấp metrics, **Loki** cung cấp logs, **Tempo** cung cấp traces, còn **Grafana** kết nối các nguồn đó để hiển thị dashboard, tìm hiểu dữ liệu trong Explore và hỗ trợ lần theo sự cố.

Người mới nên phân biệt rõ **data source**, **dashboard**, **panel**, **Explore**, **variable**, **transformation** và **data link**, đồng thời hiểu rằng phân quyền và provisioning giữ cho góc nhìn quan sát có thể vận hành lâu dài. Giá trị lớn nhất của Grafana xuất hiện khi các biểu đồ trả lời được câu hỏi cụ thể và người dùng có thể đi tiếp từ một bất thường đến dữ liệu gốc để kiểm chứng.
