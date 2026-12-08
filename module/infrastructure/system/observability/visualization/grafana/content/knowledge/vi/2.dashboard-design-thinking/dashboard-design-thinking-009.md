# Đặt tiêu chí hoàn thành trước khi xây dựng dashboard

Một dashboard Grafana có thể đẹp, nhiều panel và truy vấn chạy được nhưng vẫn **chưa hoàn thành** nếu người trực vận hành không tìm ra dịch vụ đang lỗi, người quản lý không hiểu chỉ số, hoặc nhóm phát triển không kiểm chứng được dữ liệu. Vì vậy, trước khi tạo panel đầu tiên, cần thống nhất **tiêu chí hoàn thành có thể quan sát và kiểm thử**.

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học sử dụng Grafana để thiết kế dashboard truy vấn và trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; đồng thời dùng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** phục vụ phân tích sự cố. Với bối cảnh này, “xong dashboard” không chỉ là “đã vẽ được biểu đồ”, mà là “đáp ứng một tập quyết định vận hành đã thống nhất, từ dữ liệu đầu vào đến thao tác điều tra và cách duy trì sau bàn giao”.

## 1. Tiêu chí hoàn thành là gì và vì sao phải xác định sớm?

**Tiêu chí hoàn thành (acceptance criteria)** là những điều kiện cụ thể để bên sử dụng hoặc bên chịu trách nhiệm vận hành chấp nhận dashboard. Mỗi điều kiện cần đủ rõ để hai người độc lập có thể thử và phần lớn sẽ đưa ra cùng kết luận **đạt / không đạt**.

Cần phân biệt ba khái niệm dễ bị dùng lẫn:

| Khái niệm | Trả lời câu hỏi | Ví dụ với dashboard dịch vụ thanh toán |
|---|---|---|
| **Mục tiêu sử dụng** | Dashboard giúp ai quyết định điều gì? | Trong 5 phút, on-call xác định dịch vụ nào gây tăng lỗi thanh toán |
| **Tiêu chí nghiệm thu** | Quan sát hoặc kiểm tra điều gì để xác nhận mục tiêu? | Có panel tỷ lệ lỗi 5xx theo dịch vụ, lọc được theo môi trường, click sang logs và trace tương ứng khi có trace ID |
| **Definition of Done (DoD) của nhóm** | Những bước kỹ thuật và bàn giao nào phải xong ở mọi dashboard? | Truy vấn được kiểm tra với dữ liệu thật, quyền truy cập được thử, JSON/provisioning vào version control, có người sở hữu |

**SLO/SLI không đồng nghĩa với tiêu chí hoàn thành dashboard.** Chẳng hạn “99,9% yêu cầu thành công mỗi tháng” có thể là mục tiêu chất lượng dịch vụ (SLO); còn “panel thể hiện chính xác tỷ lệ thành công dùng cùng định nghĩa SLI, cùng cửa sổ thời gian và nguồn dữ liệu đã thống nhất” mới là một tiêu chí nghiệm thu dashboard.

Nếu thiết kế panel trước rồi mới hỏi tiêu chí nghiệm thu, nhóm thường mắc ba lỗi: thu thập nhiều số nhưng thiếu quyết định cần hỗ trợ; sử dụng dữ liệu chưa đủ chất lượng; và tranh luận về “đã xong” dựa vào sở thích bố cục thay vì bằng chứng.

## 2. Bắt đầu từ người dùng, quyết định và tình huống thực tế

Trước khi mở Grafana, xác định rõ bốn câu hỏi:

1. **Ai sẽ sử dụng?** On-call SRE, developer, trưởng nhóm dịch vụ, quản lý vận hành hay người xem báo cáo?
2. **Họ cần quyết định gì?** Có phải rollback, tăng replica, mở incident, tìm nguyên nhân timeout hay đánh giá SLO?
3. **Họ thực hiện quyết định trong hoàn cảnh nào?** Trong sự cố khẩn cấp, họp rà soát tuần, sau deploy hay điều tra lỗi theo trace ID?
4. **Họ cần bằng chứng gì để tin dashboard?** Độ trễ lấy mẫu, độ phủ service, khả năng truy cập logs/traces, định nghĩa tỷ lệ lỗi, độ chính xác timestamp?

Một bản mô tả bài toán ngắn có thể viết như sau:

> **Người dùng:** kỹ sư trực vận hành checkout.  
> **Tình huống:** khách hàng phản ánh thanh toán thất bại sau một đợt triển khai.  
> **Quyết định:** xác định vấn đề toàn hệ thống hay một service/instance, đánh giá mức ảnh hưởng, điều tra yêu cầu lỗi và chuyển cho nhóm chịu trách nhiệm.  
> **Kết quả mong muốn:** từ dashboard vào được chuỗi metrics → logs → traces trong giới hạn thời gian được đội thống nhất.

Mọi yêu cầu panel nên phục vụ ít nhất một quyết định trong bản mô tả này. Nếu một chỉ số “trông hay” nhưng không ai nói được sẽ dùng nó để quyết định điều gì, chỉ số đó chưa có lý do ưu tiên xây dựng.

### 2.1. Xác định phạm vi ngay từ đầu

Ví dụ phạm vi **có** gồm: dịch vụ `checkout`, môi trường `production`, HTTP requests, lỗi 5xx, độ trễ p95, log có trace ID và trace waterfall. Phạm vi **chưa** gồm: báo cáo tài chính, cảnh báo gửi điện thoại, tracing các batch job không thuộc đường đi checkout.

Tài liệu phạm vi nên ghi rõ:

- Các environment, cluster, service và nhóm người dùng cần hỗ trợ.
- Các nguồn Prometheus/Loki/Tempo đã có, chưa có hoặc cần instrument bổ sung.
- Khoảng thời gian phân tích mong muốn, ví dụ 1 giờ để điều tra và 24 giờ để đối chiếu.
- Mục nào là điều kiện bắt buộc, mục nào chỉ là cải tiến sau nghiệm thu.
- Người chịu trách nhiệm định nghĩa metric, quản lý backend, duyệt nội dung và tiếp nhận bàn giao.

**Đầu vào không tồn tại phải được ghi nhận là phụ thuộc cần giải quyết**, thay vì định nghĩa một tiêu chí mà không ai có cách kiểm chứng. Ví dụ, chưa có trace ID trong log thì không thể nghiệm thu hành trình log → trace như thể tính năng ấy đã sẵn sàng.

## 3. Viết tiêu chí theo dạng đo lường được

Tiêu chí tốt thường có cấu trúc:

**Trong [điều kiện/kịch bản], [người dùng] thực hiện [hành động] thì [kết quả quan sát được] phải [điều kiện đo/đối chiếu], dựa trên [nguồn và cách kiểm tra].**

So sánh:

| Tiêu chí mơ hồ | Tiêu chí có thể kiểm tra |
|---|---|
| Dashboard dễ dùng | Người mới thuộc nhóm trực tìm được service `checkout` bằng variable `service` và chỉ ra panel tỷ lệ lỗi trong quy trình thử được thống nhất |
| Dữ liệu chính xác | Với cùng khoảng thời gian, nhãn lọc và biểu thức, giá trị panel được đối chiếu với Prometheus trong Explore; đơn vị và cách làm tròn được ghi rõ |
| Tải nhanh | Trong môi trường thử và tập dữ liệu đại diện, thời gian tải các panel chính đạt ngưỡng nhóm thống nhất và được ghi nhận qua phép đo |
| Có logs và traces | Từ một log có trace ID hợp lệ, người kiểm thử mở được trace tương ứng trong Tempo khi data source và liên kết đã được cấp quyền |
| An toàn | Tài khoản chỉ xem không có quyền sửa dashboard; truy cập dữ liệu đúng phạm vi quyền đã cấu hình và kiểm chứng |
| Dễ bảo trì | Dashboard được quản lý bằng phương thức provisioning được chọn, có version control, người sở hữu và quy trình cập nhật được diễn tập |

Không phải mọi tiêu chí đều cần đặt một con số. Với tính năng định tính như “nhãn rõ nghĩa”, có thể định nghĩa bằng **kiểm thử sử dụng có kịch bản**, ví dụ yêu cầu người nhận bàn giao giải thích đúng ý nghĩa của mỗi panel cốt lõi. Khi đặt ngưỡng thời gian, độ trễ hoặc tỷ lệ sai khác, nhóm phải **chọn ngưỡng theo nhu cầu và điều kiện hệ thống**; không nên tự gán một ngưỡng phổ quát cho mọi dashboard.

## 4. Bảy nhóm tiêu chí cần xem xét

### 4.1. Tính đúng và đầy đủ của dữ liệu

Đặt câu hỏi: “Các phép đo có đại diện đúng điều đang khẳng định hay không?”

- **Nguồn:** metric, log và trace lấy từ data source nào; UID/tên cấu hình là gì; dữ liệu thuộc môi trường nào?
- **Định nghĩa:** tỷ lệ lỗi là 5xx / tổng HTTP requests, hay gồm cả 4xx? p95 tính từ histogram nào? Các đơn vị là giây, millisecond, byte hay request/giây?
- **Nhãn:** `service`, `namespace`, `cluster`, `environment` có tồn tại, đầy đủ và tương thích với biến dashboard không?
- **Thời gian:** phạm vi dữ liệu thực có khớp time range không? Timestamp, múi giờ hiển thị và độ trễ ingest được xử lý thế nào?
- **Trường hợp biên:** không có request, backend gián đoạn, metric counter reset, log không có trace ID, service mới chưa có dữ liệu.

Ví dụ: tiêu chí “tỷ lệ lỗi hiển thị đúng” phải chỉ rõ mẫu số. Chỉ dùng tổng 5xx mà không chia tổng request sẽ cho *lượng lỗi*, không phải *tỷ lệ lỗi*. Ngược lại, thiếu mẫu số có thể dẫn đến *No data*, không nhất thiết là 0%.

### 4.2. Khả năng trả lời câu hỏi và điều hướng

Panel phải giúp người dùng đi từ tổng quan đến nguyên nhân:

- Nhìn tổng quan thấy **mức ảnh hưởng**: lượng traffic, tỷ lệ lỗi, độ trễ.
- Lọc theo **service, environment, cluster** khi cần; mỗi variable chỉ nhận giá trị hợp lệ với query.
- Phân biệt được biểu đồ **giá trị tức thời, trung bình, p95, tổng tích lũy**.
- Có cách mở **Explore** hoặc panel chi tiết để kiểm chứng; có data links hoặc điều hướng sang logs/traces khi nguồn dữ liệu hỗ trợ.
- Empty state và label cho biết **chưa có dữ liệu** thay vì khiến người xem tưởng rằng hệ thống khỏe.

Một panel độc lập có thể đúng nhưng dashboard vẫn chưa đạt nếu toàn bộ luồng điều tra buộc người dùng phải tự đoán tên metric, tự ghép trace ID hoặc đổi thủ công năm bộ lọc.

### 4.3. Khả năng quan sát và liên kết nhiều tín hiệu

Nếu use case là điều tra sự cố, yêu cầu về metrics, logs và traces nên viết riêng:

| Tín hiệu | Kết quả người dùng cần | Điều kiện nghiệm thu |
|---|---|---|
| Metrics — Prometheus | Xác định thời điểm và mức tăng lỗi/độ trễ | Query rõ ràng, loại metric và đơn vị đúng, so khớp kết quả Explore |
| Logs — Loki | Tìm thông điệp liên quan trong cùng khoảng thời gian | Filter stream/line thực sự khớp nhãn đã ingest; xem được timestamp và nội dung |
| Traces — Tempo | Xem đường đi và thời lượng spans của request cụ thể | Tìm/mở được trace hợp lệ theo ID hoặc TraceQL nếu backend hỗ trợ |
| Liên kết tín hiệu | Chuyển từ bối cảnh tổng hợp đến request chi tiết | Data link, derived field, exemplar hoặc cơ chế liên kết được cấu hình và thử end-to-end |

Không đặt tiêu chí “click trace luôn hoạt động” khi sampling có thể làm thiếu trace hoặc log không mang trace ID. Viết điều kiện rõ: **“Đối với log có trace ID hợp lệ đang tồn tại trong Tempo và tài khoản có quyền xem, liên kết phải mở đúng trace.”**

### 4.4. Trình bày và ngữ nghĩa biểu đồ

Cần nghiệm thu các chi tiết ảnh hưởng đến quyết định:

- Tiêu đề và mô tả nói rõ đại lượng, phạm vi và đơn vị: “HTTP 5xx rate (%) — checkout”.
- Time series dùng trục thời gian đúng; Stat chọn phép reduction phù hợp; Table có cột và thứ tự dễ đọc.
- Đơn vị cấu hình theo dữ liệu query, ví dụ giá trị giây không bị gắn nhãn millisecond.
- Legend phân biệt chuỗi nếu panel hiển thị nhiều service/instance.
- Threshold, màu sắc và value mapping có giải thích; người dùng không chỉ dựa vào màu để hiểu trạng thái.
- Trường hợp *No data*, *Error*, *Zero* được diễn giải tách biệt.

Threshold màu đỏ trong panel là lựa chọn hiển thị, **không tự động tạo quy tắc Grafana Alerting**. Nếu nhóm cần alert, hãy tạo một yêu cầu alert riêng với cơ chế đánh giá, ngưỡng, contact point và quy trình thử tương ứng.

### 4.5. Trải nghiệm khi tương tác

- Variable có giá trị mặc định hợp lý, tên và cách lọc nhất quán giữa các panel.
- Cấu hình *All* và chọn nhiều giá trị được kiểm thử; khi query dùng regex phải sử dụng đúng toán tử.
- Time range mặc định phù hợp tình huống; zoom và thay khoảng thời gian không phá query.
- Nếu có dashboard links/data links, các tham số service, environment, time range được truyền đúng theo nhu cầu.
- Bố cục còn hiểu được trên độ rộng màn hình mà nhóm sẽ sử dụng; chữ và nhãn không bị cắt khó hiểu.
- Refresh interval đủ đáp ứng nhu cầu quan sát mà không vượt ngân sách truy vấn.

### 4.6. Phân quyền, bảo mật và vận hành

- Người xem chỉ truy cập các dashboard, folder và nguồn dữ liệu họ được phép sử dụng.
- Vai trò xem/chỉnh sửa/quản trị được thử với **tài khoản đại diện cho từng vai trò**, thay vì chỉ thử bằng admin.
- Quyền chi tiết với data source tùy thuộc phiên bản, edition và cấu hình RBAC của Grafana; không mặc định mọi môi trường hỗ trợ cùng một tập quyền.
- Không đưa token, mật khẩu hoặc chuỗi kết nối bí mật vào JSON dashboard, query, biến hay ảnh chụp minh họa.
- Có người sở hữu dashboard, lịch rà soát, hướng xử lý data source lỗi và kỳ vọng về tần suất cập nhật.

### 4.7. Hiệu năng, triển khai và khả năng bảo trì

- Xác định giới hạn chấp nhận về độ trễ tải/truy vấn với **tập dữ liệu, phạm vi thời gian và số người xem đại diện**.
- Tránh panel truy vấn rộng, cardinality cao hoặc refresh quá dày; kiểm tra thực tế bằng Query inspector/backend monitoring.
- Dashboard có UID ổn định và cách triển khai lặp lại được; các môi trường dùng data source UID/mapping phù hợp.
- Nếu dùng **provisioning**, cấu hình dashboard/data source được quản lý theo cách đội đã chọn và có thể kiểm chứng sau cập nhật; không dựa vào một chỉnh sửa tạm trên UI làm nguồn sự thật duy nhất.
- Có bản mô tả cách sửa query, biến, link, quyền và rollback về phiên bản trước khi triển khai gây lỗi.

## 5. Mẫu tài liệu tiêu chí hoàn thành trước khi mở Grafana

Thay vì viết một danh sách dài chung chung, lập một **bảng nghiệm thu có thể truy vết**. Mỗi hàng nên có mã, giá trị người dùng, điều kiện thử, nguồn chứng cứ, độ ưu tiên và người xác nhận.

| Trường | Ý nghĩa | Giá trị minh họa |
|---|---|---|
| Dashboard / UID dự kiến | Định danh phục vụ quản lý | `checkout-operations` |
| Người dùng mục tiêu | Ai nghiệm thu kịch bản | On-call checkout |
| Quyết định cần hỗ trợ | Lý do tồn tại | Phân biệt lỗi toàn bộ dịch vụ và lỗi một instance |
| Mức ưu tiên | Điều kiện chặn nghiệm thu hay cải tiến | Must / Should / Later |
| Data source phụ thuộc | Backend và dữ liệu yêu cầu | Prometheus + Loki + Tempo |
| Mã tiêu chí | Khóa dùng để phản hồi/lưu bằng chứng | `AC-01` |
| Cách thử | Bước thực hiện và kỳ vọng | So sánh query panel với Explore cùng time range |
| Bằng chứng | Cái gì chứng minh đạt | Query inspector, kết quả đối chiếu, ảnh chụp, phiên bản cấu hình |
| Chủ sở hữu | Ai chịu trách nhiệm | Chủ dịch vụ + reviewer vận hành |
| Trạng thái | Kết quả theo từng vòng | Chưa kiểm tra / Đạt / Không đạt / Bị chặn |

Bản tối thiểu có thể viết như sau:

```yaml
dashboard:
  title: "Checkout Operations"
  uid: "checkout-operations"
  audience: "Checkout on-call"
  decision: "Xác định phạm vi và nguyên nhân sơ bộ khi HTTP 5xx tăng"
  environments: ["production"]
  primary_time_range: "1h"
  data_sources:
    metrics: "Prometheus"
    logs: "Loki"
    traces: "Tempo"
acceptance:
  - id: "AC-01"
    priority: "Must"
    statement: "Tỷ lệ 5xx theo service hiển thị đúng định nghĩa"
    evidence: "Đối chiếu PromQL với Explore trên cùng time range"
    owner: "Checkout team"
  - id: "AC-02"
    priority: "Must"
    statement: "Có thể lọc service và environment"
    evidence: "Thử một, nhiều và không có kết quả phù hợp"
    owner: "On-call reviewer"
  - id: "AC-03"
    priority: "Must"
    statement: "Log có trace ID hợp lệ mở đúng trace trong Tempo"
    evidence: "Kiểm tra end-to-end bằng request thử có trace ID"
    owner: "Observability team"
```

Đây là **mẫu tài liệu yêu cầu**, không phải file cấu hình Grafana có thể dùng trực tiếp cho provisioning. Cách đặt tên, đường dẫn triển khai và UID data source phải theo hệ thống thực tế.

### 5.1. Áp dụng quy tắc “có bằng chứng thì mới đạt”

Với mỗi tiêu chí, ghi thêm **điều kiện kiểm thử**, **người xác nhận** và **đường dẫn/kết quả bằng chứng**. Ví dụ:

- **Đạt:** người review đã thực hiện kịch bản trên môi trường đã định, ghi kết quả và xác nhận.
- **Không đạt:** kết quả quan sát khác mong đợi hoặc query sai ngữ nghĩa.
- **Bị chặn:** thiếu metric, thiếu trace ID, chưa được cấp quyền hay backend không sẵn sàng; ghi phụ thuộc và người xử lý.
- **Chưa thử:** chưa có bằng chứng. Không chuyển thành “đạt” chỉ vì panel đã được tạo.

Việc ghi “bị chặn” giúp tránh che khuất lỗi dữ liệu dưới nhãn “dashboard chưa đẹp”.

## 6. Ví dụ hoàn chỉnh: tiêu chí cho dashboard checkout

Giả định nhóm muốn phát hiện sự cố thanh toán bằng dashboard kết hợp Prometheus, Loki, Tempo. Các metric và nhãn sau đây **chỉ là ví dụ**; khi làm thực tế phải thay bằng tên đang được instrument và lưu tại backend.

### 6.1. Mô tả kết quả cần đạt

**Tình huống:** sau deployment, số HTTP 500 của `checkout` tăng. On-call phải xác định sự cố xảy ra lúc nào, tỷ lệ ảnh hưởng, nhóm request gặp timeout và trace của ít nhất một request lỗi có lưu trong Tempo.

**Định nghĩa thống nhất:**

- **Error ratio:** số HTTP 5xx / tổng request HTTP trong cùng cửa sổ; đơn vị phần trăm.
- **Latency p95:** phân vị 95% của thời lượng request HTTP theo histogram đã instrument; đơn vị giây hoặc millisecond, được cấu hình hiển thị nhất quán.
- **Logs:** dòng log có `service_name="checkout"` và nội dung lỗi theo định dạng thu thập thực tế.
- **Trace:** trace ID được truyền từ context của request vào log; Tempo có dữ liệu tương ứng trong phạm vi retention.

### 6.2. Những truy vấn cần kiểm chứng trước

**Tỷ lệ HTTP 5xx (%), với counter minh họa:**

```promql
100 *
sum(
  rate(http_server_requests_total{
    service="checkout",
    status=~"5.."
  }[$__rate_interval])
)
/
sum(
  rate(http_server_requests_total{
    service="checkout"
  }[$__rate_interval])
)
```

Ghi rõ: nếu không có request hoặc mẫu dữ liệu thiếu, kết quả có thể trống/không xác định; không tự diễn giải *No data* thành 0% lỗi. Nếu cần xử lý riêng trường hợp lưu lượng bằng 0, phải quyết định và ghi cách xử lý trong định nghĩa chỉ số.

**P95 request latency cho histogram cổ điển:**

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_request_duration_seconds_bucket{
      service="checkout"
    }[$__rate_interval])
  )
)
```

Truy vấn này cần histogram với bucket `le` và chỉ phù hợp khi exporter phát đúng metric đó. Với native histogram hoặc dữ liệu chỉ có summary, biểu thức phải thay đổi. Đối chiếu với Prometheus/Explore để xác nhận ngữ nghĩa trước khi chọn unit panel.

**Logs trong Loki:**

```logql
{service_name="checkout"} |= "timeout"
```

Đây là filter theo nhãn stream và chuỗi nội dung log. Nếu hệ thống thực dùng nhãn `app` hay `service`, hoặc log ở dạng JSON cần lọc theo field, phải sửa query tương ứng. Nhãn metrics `service` không nhất thiết trùng tên nhãn logs `service_name`.

**Traces trong Tempo:**

```traceql
{ resource.service.name = "checkout" }
```

Ngoài tìm kiếm bằng TraceQL, có thể tra cứu trực tiếp theo trace ID lấy từ log nếu Tempo còn giữ trace. Liên kết log → trace cần cấu hình derived field/data link phù hợp với cấu trúc log và data source Tempo.

### 6.3. Bảng tiêu chí nghiệm thu mẫu

Các giá trị số dưới đây là **yêu cầu minh họa do nhóm giả định đặt ra**, không phải giới hạn mặc định hoặc đảm bảo hiệu năng của Grafana.

| ID | Must/Should | Điều kiện nghiệm thu cụ thể | Bằng chứng |
|---|---|---|---|
| **AC-01** | Must | Dashboard có các panel traffic (req/s), error ratio (%) và p95 latency; tiêu đề, unit và phép tính đúng định nghĩa đã duyệt | Chạy query tương đương trong Explore với cùng time range và bộ lọc |
| **AC-02** | Must | Biến `environment` và `service` lọc đúng các panel liên quan; thử một service, nhiều service nếu được hỗ trợ và một giá trị không có dữ liệu | Ghi kết quả từng trường hợp |
| **AC-03** | Must | Khi xuất hiện dữ liệu 5xx trong tập kiểm thử, có thể nhận ra thời điểm tăng và drill down đến logs cùng bối cảnh thời gian/dịch vụ | Kịch bản sự cố đã biết hoặc dữ liệu thử có kiểm soát |
| **AC-04** | Must | Với log thử có trace ID hợp lệ và trace còn trong Tempo, mở được chính xác trace đó; trace ID không tồn tại phải có hành vi thất bại rõ ràng | Ghi ID thử, so khớp trace mở được |
| **AC-05** | Must | Tài khoản viewer đọc được dashboard theo quyền cấp, không chỉnh sửa được dashboard; tài khoản không được phép không xem được nội dung thuộc phạm vi hạn chế | Thử bằng các tài khoản kiểm thử đại diện |
| **AC-06** | Must | Khi data source mất kết nối hoặc không trả dữ liệu, người xem phân biệt được lỗi truy vấn và không có dữ liệu; không hiển thị giả thành “bình thường” | Thử trường hợp query lỗi và time range không có mẫu |
| **AC-07** | Should | Trong môi trường và tải đại diện do nhóm mô tả, các panel cốt lõi hiển thị trong ngưỡng mục tiêu nhóm chấp thuận, ví dụ ≤ 3 giây ở p95 của các lượt thử; ghi điều kiện đo | Kết quả đo được lặp lại, ghi rõ time range và số người dùng |
| **AC-08** | Must | Dashboard được lưu theo phương thức quản lý đã chọn; áp dụng lại provisioning thành công, giữ UID và data source mapping mong muốn | Bản cấu hình version control và kết quả triển khai thử |
| **AC-09** | Should | Người trực lần đầu được cung cấp dashboard trả lời đúng ba câu: dịch vụ nào lỗi, lúc nào, ở bước nào cần điều tra tiếp | Phiếu thử nghiệm có kịch bản và nhận xét từ người dùng |

Để tiêu chí không bị “qua mặt”, cần thử cả dữ liệu bình thường **và** trường hợp âm: không traffic, service thiếu dữ liệu, trace đã hết retention, variable không khớp nhãn, user không có quyền. Các trường hợp âm phải có **kỳ vọng được viết trước**, không suy diễn sau khi nhìn thấy kết quả.

### 6.4. Kịch bản nghiệm thu dạng Given–When–Then

Có thể viết một phần tiêu chí thành kịch bản dễ tái hiện:

```gherkin
Tình huống: Điều tra lỗi HTTP 5xx qua metrics và logs
  Cho trước Prometheus có request metric của checkout
  Và Loki có log lỗi của checkout trong cùng khoảng thời gian
  Khi người trực mở dashboard Checkout Operations
  Và chọn environment=production, service=checkout
  Và chọn khung thời gian có sự cố
  Thì panel error ratio hiển thị tỷ lệ 5xx đúng định nghĩa
  Và người trực có thể mở logs tương ứng để điều tra

Tình huống: Từ log mở trace
  Cho trước log có trace ID hợp lệ
  Và Tempo còn giữ trace mang ID đó
  Và tài khoản có quyền truy cập các nguồn liên quan
  Khi người trực chọn liên kết trace trong log
  Thì Grafana mở đúng trace tương ứng trong Tempo

Tình huống: Không có request
  Cho trước không có dữ liệu request trong khoảng đang xem
  Khi người trực xem panel error ratio
  Thì panel không khẳng định hệ thống có 0% lỗi khi
       dữ liệu thực tế không cho phép kết luận đó
```

Các kịch bản chỉ có ý nghĩa khi có **dữ liệu kiểm thử có thể tái hiện**, danh sách tài khoản phù hợp và cách xác định kỳ vọng. Gherkin ở trên là mô tả hành vi bằng văn bản; muốn chạy tự động cần công cụ và bước triển khai riêng.

## 7. Liên kết yêu cầu với cách xây dựng và kiểm tra trong Grafana

Khi đã có tiêu chí, ánh xạ chúng vào thành phần Grafana cụ thể:

| Yêu cầu | Thành phần/hoạt động Grafana | Kiểm chứng |
|---|---|---|
| Xem mức độ lỗi theo thời gian | Time series panel + PromQL `rate()` và phép tính tỷ lệ | So query với Explore, xác minh unit (%) và time range |
| Lọc nhiều dịch vụ | Dashboard variables + query matcher thích hợp | Thử giá trị đơn/đa chọn và *All* nếu dùng; xác nhận query thực |
| So sánh kết quả nhiều query | Panel query targets, transformations, field options | Kiểm tra data frames, khóa ghép và dữ liệu trước/sau transformation |
| Điều tra log lỗi | Loki data source + Explore/Logs visualization | Thử bộ lọc đúng nhãn, timestamp và nội dung thực |
| Mở trace | Tempo data source + derived field/data link/exemplar khi có | Kiểm tra end-to-end với trace ID đã biết |
| Chặn truy cập không phù hợp | Folder/dashboard permissions, RBAC và kiểm soát backend | Đăng nhập bằng tài khoản theo vai trò |
| Triển khai lặp lại | Dashboard JSON/provisioning hoặc quy trình API/IaC được chọn | Áp dụng cấu hình trên môi trường thử và đối chiếu UID/panel |
| Chứng minh hiệu năng | Query inspector và số đo theo môi trường | Đối chiếu thời gian truy vấn, độ lớn kết quả, số lần refresh |

**Đừng đặt transformation làm tiêu chí thay cho kết quả.** Chẳng hạn “có transformation Reduce” chỉ xác nhận đã cấu hình thao tác; tiêu chí đúng là “panel Stat hiển thị giá trị cuối của chuỗi metric đã chọn với đơn vị phù hợp”. Một truy vấn được chỉnh tốt có thể không cần transformation nào.

Tương tự, **không ép mọi dashboard phải có đủ Prometheus, Loki và Tempo**. Nếu use case chỉ là theo dõi dung lượng lưu trữ, traces có thể không cần thiết. Trong ví dụ checkout, hành trình ba tín hiệu là bắt buộc vì mục tiêu đã nêu cần truy vết request.

## 8. Trình tự thiết kế dựa trên tiêu chí hoàn thành

```mermaid
flowchart TD
    A["Người dùng + quyết định cần hỗ trợ"] --> B["Phạm vi, data source và phụ thuộc"]
    B --> C["Định nghĩa metric / logs / traces"]
    C --> D["Acceptance criteria có mã và cách đo"]
    D --> E["Storyboard: bố cục và hành trình drill down"]
    E --> F["Thử query trong Explore"]
    F --> G["Xây panel, variables và links"]
    G --> H["Thử kịch bản + trường hợp biên"]
    H --> I{"Tất cả tiêu chí Must đã đạt?"}
    I -->|Chưa| J["Ghi lỗi / phụ thuộc, sửa và thử lại"]
    J --> H
    I -->|Đã đạt| K["Bàn giao, phân quyền, provisioning, owner"]
```

Thứ tự này giúp phát hiện **thiếu instrumentation hoặc sai định nghĩa dữ liệu trước khi đầu tư công vào bố cục**. Có thể phác thảo storyboard rất sớm, nhưng chỉ coi là hoàn thành khi từng luồng điều tra đã được kiểm thử từ dữ liệu thật.

### 8.1. Quy tắc ưu tiên và thay đổi phạm vi

Khi các bên đề xuất thêm panel trong lúc xây dựng, tự hỏi:

1. Panel đó giúp một quyết định đã có hay phát sinh quyết định mới?
2. Nếu thêm, **tiêu chí nghiệm thu nào sẽ thay đổi hoặc được bổ sung?**
3. Dữ liệu và người xác nhận có sẵn không?
4. Đây là **Must** chặn bàn giao hay **Should/Later** đưa vào backlog?

Không cần chờ dashboard “đẹp hoàn hảo” mới bàn giao, nhưng mọi tiêu chí **Must** của phiên bản mục tiêu phải có bằng chứng đạt hoặc được điều chỉnh phạm vi minh bạch và được người phụ trách chấp thuận. Tiêu chí bị chặn không nên bị đánh dấu đạt để kịp lịch.

## 9. Những sai lầm thường khiến nghiệm thu thất bại

### “Có panel là hoàn thành”

Một panel hiển thị hình dạng hợp lý vẫn có thể tính sai đơn vị hoặc lọc nhầm environment. Nghiệm thu phải dựa vào nguồn, định nghĩa và kết quả đối chiếu.

### “Có dữ liệu lúc demo nghĩa là luôn có dữ liệu”

Dữ liệu phụ thuộc collector, scrape interval, retention, sampling, quyền truy cập và thời gian truy vấn. Cần đặt tiêu chí cho các tình huống thiếu dữ liệu và kiểm chứng khả năng chẩn đoán.

### “Tỷ lệ lỗi dưới ngưỡng thì dashboard đạt”

Ngưỡng chất lượng dịch vụ và tính đúng của dashboard là hai chuyện khác nhau. Một dịch vụ đang lỗi nghiêm trọng nhưng dashboard phản ánh chính xác thì dashboard có thể **đạt nghiệm thu**, còn hệ thống vận hành đang gặp sự cố.

### “Tất cả người dùng đều có quyền như admin”

Chỉ test với admin có thể che lỗi phân quyền và hỏng data links cho người trực thực tế. Cần thử đúng role và phạm vi dữ liệu.

### “Vẽ một trace mẫu là đủ chứng minh liên kết”

Một trace tồn tại không đồng nghĩa log nào cũng có trace ID hoặc retention của Tempo phù hợp. Hãy thử từ log có ID thật, đồng thời kiểm tra hành vi với ID không tồn tại.

### “Đã lưu trong Grafana UI là đã sẵn sàng vận hành”

Nếu dashboard được quản lý qua file provisioning hoặc GitOps, phải kiểm chứng cách thay đổi được ghi và tái triển khai. Nếu cách triển khai có thể ghi đè thay đổi trên UI, cần quy định nguồn cấu hình chính và trách nhiệm cập nhật.

## 10. Checklist trước khi bắt đầu xây panel

Có thể dùng checklist dưới đây trong cuộc họp chốt yêu cầu. Mỗi ô chỉ được đánh dấu sau khi có thông tin cụ thể.

- [ ] Đã xác định **người dùng, quyết định và kịch bản sự cố** mà dashboard cần phục vụ.
- [ ] Đã thống nhất **phạm vi**: service, environment, thời gian, điều bắt buộc và điều ngoài phạm vi.
- [ ] Đã liệt kê **data sources** và xác nhận metric/log/trace hoặc instrumentation đang có; ghi rõ dữ liệu còn thiếu.
- [ ] Đã chốt **định nghĩa SLI/metric**: mẫu số, cửa sổ thời gian, aggregation, unit, nhãn lọc và cách xử lý *No data*.
- [ ] Đã mô tả **hành trình điều tra** qua Explore, panel, variables và liên kết logs/traces khi use case cần.
- [ ] Đã có **bảng tiêu chí mã hóa** kèm Must/Should, kỳ vọng quan sát được, bằng chứng và người nghiệm thu.
- [ ] Đã xác định **vai trò truy cập, mô hình triển khai/provisioning, owner và yêu cầu hiệu năng** phù hợp thực tế.
- [ ] Đã chuẩn bị **kịch bản thử bình thường và trường hợp biên**, dữ liệu thử và cách ghi kết quả.

Sau khi hoàn tất checklist, nhóm có thể bắt đầu dựng dashboard với đích đến rõ ràng. Tại thời điểm bàn giao, không đánh giá bằng số lượng panel mà dựa vào **khả năng đưa ra quyết định đúng, tính đáng tin của dữ liệu và bằng chứng đã vượt qua các tiêu chí nghiệm thu đã thống nhất**.
