# Chia sẻ truy vấn cùng thời gian và bộ lọc đủ để tái hiện

Trong quá trình trực vận hành, một người có thể tìm thấy biểu đồ tỷ lệ lỗi tăng mạnh, lọc log theo dịch vụ, rồi mở trace liên quan trong Grafana Explore. Người khác nhận được câu nhắn “checkout lỗi, xem dashboard này” nhưng khi mở ra lại thấy hệ thống bình thường. Hai người không nhất thiết đang xem cùng dữ liệu: link có thể giữ **Last 15 minutes** tương đối, mất bộ lọc `environment` hoặc `region`, chọn nhầm data source hay được mở sau khi dữ liệu cũ đã hết thời gian lưu.

Vì vậy, **chia sẻ một truy vấn có thể tái hiện** là chuyển đủ ngữ cảnh để người nhận biết *đã hỏi hệ thống điều gì, ở đâu, trong khoảng thời gian nào, với các điều kiện lọc nào và kết quả ban đầu là gì*. Một đường dẫn đơn lẻ chỉ đủ nếu nó thực sự lưu được những thông tin này, người nhận có quyền truy cập và dữ liệu vẫn tồn tại.

Bài thuộc chương **Explore và Drilldown** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module hướng dẫn thiết kế dashboard Grafana để truy vấn, trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết các tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Trọng tâm bài này là biến một lần điều tra cá nhân thành **hướng dẫn tái hiện có thể kiểm chứng** cho đồng nghiệp.

Sau bài học, bạn có thể:

- Phân biệt link dashboard, link panel, link Explore và link trace; biết dữ liệu nào cần được lưu kèm từng loại.
- Chia sẻ truy vấn với **khoảng thời gian tuyệt đối**, data source và bộ lọc đã được xác minh.
- Phân biệt dashboard variables, labels trong query, ad hoc filters và các tùy chọn truy vấn ảnh hưởng đến kết quả.
- Dẫn người nhận từ metrics sang logs và traces, giữ đúng dịch vụ, môi trường, vùng và thời điểm.
- Viết một biên bản điều tra ngắn chứa đủ bằng chứng để người khác chạy lại query và hiểu giới hạn của dữ liệu.
- Chẩn đoán vì sao cùng link nhưng hai người nhận được kết quả khác nhau.

## 1. Điều gì khiến một truy vấn “tái hiện được”?

Một truy vấn có thể tái hiện khi người nhận có thể **thực thi lại trong điều kiện tương đương** và đánh giá được mức độ khớp của kết quả. Điều này không có nghĩa kết quả phải giống hệt mãi mãi: dữ liệu có thể bị cập nhật trễ, sửa nhãn, hết retention hoặc thay đổi do recording rules, sampling và phiên bản backend. Vì vậy cần lưu cả **ngữ cảnh** lẫn **điều đã quan sát**.

| Thành phần cần chia sẻ | Ví dụ với sự cố checkout | Rủi ro nếu thiếu |
| --- | --- | --- |
| **Đích Grafana** | Instance, organization/tenant hoặc workspace thích hợp | Người nhận mở một môi trường khác |
| **Data source** | Prometheus UID, Loki UID, Tempo UID tương ứng | Query cùng cú pháp nhưng đọc dữ liệu khác |
| **Truy vấn** | PromQL/LogQL/TraceQL hoặc trace ID | Không biết chính xác điều kiện đã chạy |
| **Time range tuyệt đối** | 10:12–10:32 theo UTC, ngày sự cố | Link tương đối trôi sang thời điểm mới |
| **Bộ lọc** | `service=checkout`, `environment=prod`, `region=ap-southeast-1`, route | Nhìn sai nhóm request hoặc dịch vụ |
| **Query options** | Instant/Range, step, window `rate`, Max data points nếu ảnh hưởng | Khác độ phân giải, cửa sổ tính và kết quả |
| **Bằng chứng kết quả** | Error rate đạt 8%, các log timeout, một trace mẫu | Không biết cần đối chiếu điều gì |
| **Giới hạn dữ liệu** | Scrape trễ, log sampling, trace retention | Diễn giải nhầm sự vắng mặt của dữ liệu |
| **Quyền truy cập** | Dashboard/data sources/tenant dành cho người nhận | Link mở được nhưng query bị từ chối |

Ví dụ một đường dẫn chỉ giữ lựa chọn `service=checkout` mà bỏ `environment=prod` có thể khiến người nhận xem cả staging. Một truy vấn giữ đúng bộ lọc nhưng dùng `now-15m` có thể cho thấy khoảng thời gian hoàn toàn khác nếu người nhận mở sau một giờ.

### Mô hình điều tra có thể chuyển giao

```mermaid
flowchart TD
    A["Phát hiện bất thường trên dashboard"] --> B["Cố định thời gian và bộ lọc"]
    B --> C["Mở Explore với đúng data source"]
    C --> D["Ghi truy vấn + query options + kết quả"]
    D --> E["Lấy link được Grafana tạo"]
    E --> F["Thử mở link trong ngữ cảnh người nhận"]
    F --> G{"Cùng dữ liệu và phạm vi?"}
    G -->|Có| H["Gửi link + tóm tắt quan sát + giới hạn"]
    G -->|Không| I["Kiểm tra time, variables, UID, quyền, retention"]
    I --> C
```

Không phải sự cố nào cũng cần một báo cáo dài. Nhưng **các thông tin làm thay đổi tập dữ liệu được truy vấn** phải được giữ lại hoặc ghi thành lời.

## 2. Chọn đúng loại link cho câu hỏi muốn chia sẻ

Grafana cung cấp nhiều cách điều hướng. Tên nút và cấu trúc URL thay đổi theo phiên bản, nên hãy ưu tiên **Share/Copy link** hoặc chức năng tạo link của chính Grafana thay vì tự ghép một URL phức tạp.

| Loại link | Khi nào phù hợp | Điều cần kiểm tra |
| --- | --- | --- |
| **Dashboard link** | Người khác cần xem bức tranh tổng thể và nhiều panels | Dashboard UID, time range, variables, panel overrides |
| **Panel link / data link** | Bắt đầu từ một metric hoặc hàng trong Table cần drilldown | Nhãn của series/hàng, mốc thời gian, đích dashboard/Explore |
| **Explore link** | Cần chạy lại query chi tiết, đổi bộ lọc hoặc xem raw logs | Data source, query, time range, query type/options |
| **Trace link** | Đã có Trace ID và muốn xem waterfall | Tempo data source, trace ID, retention, quyền và tenant |
| **Snapshot hoặc ảnh chụp** | Cần ghi nhận hình ảnh kết quả tại một thời điểm | Đây là bằng chứng lịch sử; không đồng nghĩa query đang cập nhật |

Một **snapshot** có thể giữ dữ liệu đã hiển thị mà không yêu cầu nguồn gốc đang hoạt động, nhưng nó không thay thế bản query và nguồn dữ liệu nếu mục tiêu là **thực thi lại**. Ảnh chụp đơn lẻ cũng không cho biết toàn bộ filter hoặc time range bị ẩn trong giao diện.

**Quy trình chia sẻ trong Explore:** chọn data source, thiết lập time picker và query, kiểm tra dữ liệu, sau đó dùng chức năng **Share** để sao chép link phù hợp nếu phiên bản hỗ trợ. Kiểm tra link vừa tạo trong tab/phiên người dùng có quyền phù hợp. Cấu trúc Explore URL đã thay đổi giữa các đời Grafana và có thể chứa trạng thái truy vấn được mã hóa; không nên tự viết tay đối tượng trạng thái nếu không có lý do kỹ thuật và không kiểm thử.

Nếu bản triển khai có **short link**, đây là cách rút gọn đường dẫn được Grafana quản lý theo khả năng cấu hình của instance. Short link không tự cấp quyền đọc data source, không làm dữ liệu tồn tại lâu hơn và không nhất thiết phù hợp để gửi ngoài tổ chức.

## 3. Cố định thời gian: khác biệt giữa relative và absolute

Đây thường là nguyên nhân khiến hai người nhìn thấy hai kết quả khác nhau dù dùng chung link.

### 3.1. Khoảng thời gian tương đối

Ví dụ, `Last 15 minutes` hoặc `now-15m to now` nghĩa là **15 phút trước thời điểm mở/đánh giá**. Link loại này hữu ích cho dashboard giám sát hiện tại, nhưng không phù hợp làm mốc duy nhất để tái hiện một sự cố đã qua.

Giả sử cảnh báo xảy ra lúc **10:20 UTC**, người A gửi link lúc 10:25 với `Last 15 minutes`. Người B mở lúc 11:30 sẽ xem khoảng 11:15–11:30. Câu truy vấn có thể vẫn đúng nhưng **thời gian điều tra đã thay đổi**.

### 3.2. Khoảng thời gian tuyệt đối

Để tái hiện sự cố, đặt **From** và **To** theo thời điểm cụ thể, ví dụ:

```text
Incident date: 2026-12-07
Timezone: UTC
From: 2026-12-07 10:12:00 UTC
To:   2026-12-07 10:32:00 UTC
```

Thời điểm trên chỉ minh họa, không phải số liệu của hệ thống thực. Khi gửi biên bản, dùng ISO 8601 rõ múi giờ như `2026-12-07T10:12:00Z` và `2026-12-07T10:32:00Z`. Ghi timezone giúp người ở các múi giờ khác không nhầm UTC với giờ địa phương.

Grafana có thể sử dụng `from`/`to` trên dashboard links và trạng thái riêng trong Explore URLs. Với dashboard, các giá trị epoch thường dùng đơn vị **mili giây**, nhưng phải kiểm tra cấu trúc link do phiên bản Grafana tạo. Đừng đoán định dạng JSON/URL của Explore dựa trên một ảnh hướng dẫn cũ.

### 3.3. Chọn khoảng đủ bằng chứng

Không nên cắt sát đúng đỉnh lỗi nếu điều tra cần hiểu quan hệ trước/sau. Ví dụ cảnh báo 10:20:

- 10:00–10:15: baseline trước sự cố.
- 10:15–10:25: khoảng bất thường.
- 10:25–10:40: quá trình hồi phục hoặc diễn biến tiếp theo.

Ghi rõ cửa sổ chính và **cửa sổ mở rộng** nếu người nhận cần đối chiếu deploy, thay đổi cấu hình hoặc lệch ingest. Khi chuyển từ metric sang raw logs, có thể thu hẹp quanh đỉnh nhưng phải lưu lại khoảng gốc để quay về.

### 3.4. Thời gian của dashboard không luôn là thời gian của panel

Một số panels có **Relative time**, **Time shift** hoặc query overrides. Dashboard hiển thị cùng time picker chưa chắc đồng nghĩa mọi panel truy vấn cùng khoảng tuyệt đối. Khi chia sẻ một phát hiện ở panel có override, ghi rõ khoảng thực mà **panel/query sử dụng**.

Ngoài ra, một số queries có thể dùng các biến động như `$__range`, `$__interval` hoặc `$__rate_interval`. Cùng một khoảng From–To chưa đủ để có kết quả tương đương nếu độ rộng panel, step và cấu hình Min interval/scrape ảnh hưởng cửa sổ tính. Khi giá trị số cần kiểm chứng chính xác, lưu thêm query đã nội suy và các options liên quan.

## 4. Chia sẻ bộ lọc: variables khác labels và ad hoc filters

Một dashboard Grafana thường có dropdown như `service`, `environment`, `region`, `route`. Đây là **dashboard variables**, có thể được chèn vào query. Còn labels là thuộc tính của dữ liệu backend, và **ad hoc filters** là cơ chế lọc bổ sung khi plugin/data source hỗ trợ.

### Ba lớp điều kiện lọc

| Lớp | Ví dụ | Cần chia sẻ điều gì |
| --- | --- | --- |
| Dashboard variable | `$service = checkout`; `$environment = prod` | Tên biến và giá trị đã chọn; cả Multi-value/All nếu dùng |
| Selector/filter trong query | `{service="checkout",environment="prod"}` | Query cuối cùng hoặc điều kiện sau khi nội suy |
| Ad hoc filter / điều kiện giao diện | `region = ap-southeast-1` | Tên field, toán tử, giá trị và nơi áp dụng; kiểm tra link có lưu không |

Hai dashboard có cùng dropdown `service=checkout` vẫn có thể truy vấn khác nhau nếu một dashboard sử dụng nhãn `service`, còn nguồn Loki dùng `service_name`. Vì vậy cần xác minh **query thực**, không chỉ đọc chữ trong dropdown.

Ví dụ selector PromQL có variables:

```promql
http_requests_total{
  service=~"${service:regex}",
  environment=~"${environment:regex}",
  region=~"${region:regex}"
}
```

Để tái hiện, người nhận phải có các variables này, giá trị tương ứng và cùng data source. Khi chia sẻ qua dashboard links, có thể dùng tùy chọn **Include current template variable values** hoặc cách tương đương tùy loại link/phiên bản. Với các giá trị multi-select, cần kiểm tra cách Grafana mã hóa và nội suy thành matcher regex.

Nếu dùng **All**, hỏi ngay: All nghĩa là **tất cả các giá trị hiện có**, hay một regex tùy chỉnh? Tập giá trị có thể thay đổi khi có thêm region hoặc service. Khi cần báo cáo cố định, ghi rõ những nhóm được bao gồm hoặc lưu truy vấn đã nội suy tại thời điểm điều tra.

### Data links từ một điểm hoặc một hàng

Trong Table hoặc Time series, data link có thể lấy giá trị/labels của **điểm được chọn** để truyền sang đích. Với một hàng có `service=checkout` và `region=ap-southeast-1`, liên kết nên giữ hai giá trị đó, cộng environment và time range.

Các biến điều hướng do Grafana cung cấp cho data links có thể bao gồm ngữ cảnh thời gian hoặc labels của field, nhưng **cú pháp cụ thể phụ thuộc vị trí link và phiên bản**. Hãy dùng trình chỉnh sửa data link, xem preview URL và bấm thử điểm dữ liệu thật. Không giả định mọi field đều có mặt trong mọi loại panel.

**Không dùng label có cardinality lớn để làm bộ lọc dashboard rộng**: trace ID hoặc request ID thường thích hợp để mở một bản ghi/trace cụ thể; lọc metric theo trace ID chưa chắc có dữ liệu và có thể gây chi phí cardinality cao nếu instrument sai.

## 5. Data source và quyền: cùng query chưa chắc cùng backend

Một Grafana instance có thể chứa nhiều cấu hình **Prometheus-Lab**, **Prometheus-Prod**, **Loki-Prod** và **Tempo-Prod**. Mỗi cấu hình là một data source instance, có UID, endpoint, xác thực hoặc tenant riêng.

Trước khi gửi link, ghi:

- **Grafana base URL/organization hoặc workspace:** người nhận đang ở đúng instance và ngữ cảnh tổ chức nào?
- **Data source name và UID:** Prometheus/Loki/Tempo nào đang được chọn? Tên hiển thị có thể thay đổi; UID thuận tiện cho đối chiếu cấu hình.
- **Tenant hoặc cluster:** có được chọn bằng token/header/proxy routing hay namespace không? Chỉ ghi định danh không nhạy cảm; không gửi token.
- **Quyền người nhận:** có quyền đọc dashboard, folder và query các data sources tương ứng không?
- **Retention:** dữ liệu ở khoảng thời gian sự cố còn tồn tại tới khi người nhận mở link không?

**Link không phải giấy phép truy cập.** Người nhận có thể mở dashboard nhưng gặp lỗi truy vấn vì không có quyền data source hoặc tenant. Việc thấy “No data” cũng có thể do chính sách bảo mật, không nên kết luận hệ thống không có lỗi.

Khi báo cáo cho người ngoài nhóm hoặc tổ chức, chỉ chia sẻ thông tin đã được phép: URL nội bộ, tên môi trường, log message, trace attributes hay thông tin khách hàng có thể nhạy cảm. Không chèn credential, token, session cookie hay dữ liệu cá nhân vào URL, screenshot hoặc bảng bằng chứng. Một URL có thể được ghi vào lịch sử trình duyệt, log proxy và các hệ thống theo dõi liên kết.

## 6. Ví dụ metrics: đóng gói một truy vấn PromQL tái hiện được

Giả sử đang điều tra lỗi HTTP 5xx ở `checkout` trong production vùng `ap-southeast-1`. Hệ thống lab dùng counter minh họa `http_requests_total` với labels `service`, `environment`, `region`, `route`, `status`. **Đây là tên ví dụ**, cần thay bằng metric/labels có thật trong hệ thống.

### 6.1. Truy vấn có phạm vi tường minh

```promql
sum by (route) (
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      region="ap-southeast-1",
      status=~"5.."
    }[5m]
  )
)
/
sum by (route) (
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      region="ap-southeast-1"
    }[5m]
  )
)
```

Query trả tỷ lệ lỗi theo route, dạng tỷ lệ **0.0–1.0**. Cả tử và mẫu phải dùng cùng điều kiện dịch vụ/môi trường/vùng. Đơn vị panel có thể đặt **Percent (0.0–1.0)**; panel chỉ định dạng số, không thay công thức.

Để người nhận tái hiện:

1. Chọn đúng Prometheus data source UID.
2. Chọn time range tuyệt đối như đã ghi trong báo cáo.
3. Chạy query ở **Range** nếu muốn diễn biến theo thời gian; ghi step hoặc query options nếu so khớp từng điểm.
4. Kiểm tra bộ nhãn của các series trả về, đặt unit phù hợp và đối chiếu thời điểm đỉnh lỗi.
5. Nếu muốn lấy một giá trị hiện tại/tại mốc cụ thể, xác định rõ **Instant** tại thời điểm đánh giá thay vì vô tình dùng Reduce → Last.

Khi lưu lại query **sau nội suy** như trên, người nhận không cần tạo các dashboard variables giống người gửi. Điều này rất hữu ích trong biên bản sự cố, dù link dashboard gốc vẫn nên giữ variables để người khác khám phá thêm.

### 6.2. Trường hợp query dùng các biến thời gian

Một panel động có thể dùng:

```promql
sum(
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}"
    }[$__rate_interval]
  )
)
```

`$__rate_interval` được Grafana dùng trong truy vấn Prometheus để chọn cửa sổ tính `rate` phù hợp với interval/scrape đã cấu hình. Kết quả khi người nhận mở panel rộng hơn hoặc dùng query options khác **có thể thay đổi độ mịn** ngay cả khi time range giống nhau.

Nếu cần so một con số tại một thời điểm:

- Ghi time range và timestamp điểm đã chọn.
- Ghi interval/step, khoảng `rate` cuối cùng được nội suy, và query gốc.
- Giải thích vì sao đã chọn cửa sổ 5 phút hay cửa sổ động.
- Nếu định nghĩa SLI yêu cầu cửa sổ cố định, dùng `[5m]` hoặc khoảng cố định phù hợp thay vì trông chờ màn hình của người nhận giống hệt.

### 6.3. Một bộ lọc sai có thể làm tỷ lệ khác đi

Ví dụ người A xem `region="ap-southeast-1"`, người B bỏ region và lấy toàn bộ production. Cả hai đều đang hỏi “checkout có lỗi không?” nhưng **tập request khác nhau**. Không nên dùng một dòng kết quả toàn cầu để bác bỏ lỗi chỉ xuất hiện ở một region.

Nếu mẫu số bằng 0 hoặc thiếu dữ liệu, lỗi chia có thể thành kết quả không xác định hoặc series trống. Không tự hiểu đó là “0% lỗi”; người nhận cần kiểm tra traffic và trạng thái scrape.

## 7. Ví dụ logs: giữ time range, nhãn và ngữ cảnh request

Giả sử một panel metrics chỉ ra đỉnh lỗi vào khoảng 10:20 UTC. Trong Explore, chọn **Loki-Prod** và dùng query:

```logql
{service_name="checkout", environment="prod", region="ap-southeast-1"}
  |= "timeout"
```

Đây là LogQL **log stream query** tìm dòng chứa `timeout` trong các streams khớp nhãn. Bộ labels và cách phát log thực tế có thể khác; việc copy query từ hệ thống khác mà không kiểm tra `service_name` sẽ dễ trả rỗng.

### Những gì cần chia sẻ cùng LogQL

- Khoảng tuyệt đối đã chọn, có thể rộng hơn đỉnh metrics vài phút để xét log đến trễ hoặc sự kiện trước/sau.
- Data source UID/tenant, tên nhãn và query nguyên văn.
- Các giới hạn hiển thị như log line limit, filters, deduplication nếu được áp dụng; kết quả ở UI có thể chỉ là một phần bản ghi.
- Một vài timestamp/log message tiêu biểu đã được **loại thông tin nhạy cảm**.
- Trace ID nếu log thực sự có trường đó, cùng cơ chế mở Tempo.

Giả sử log dạng JSON có trường `trace_id`, có thể tiếp tục:

```logql
{service_name="checkout", environment="prod"}
  | json
  | trace_id = "0123456789abcdef0123456789abcdef"
```

Trace ID 32 ký tự trên chỉ minh họa. Query chỉ áp dụng khi logs là JSON hợp lệ và parser trích được trường `trace_id`. Trace ID không nên được đưa thành stream label có cardinality cao chỉ để hỗ trợ tìm kiếm một request; cách instrument và lưu metadata phải được thiết kế phù hợp.

**Đừng suy ra:** “Không có log timeout trong 10 phút” đồng nghĩa không có lỗi HTTP. Loki có thể chưa ingest kịp, ứng dụng không ghi đầy đủ, logs bị lọc hoặc trace/log không có correlation.

### Kết quả tìm kiếm có thể thay đổi sau khi chia sẻ

Ngay cả với thời gian và query bất biến, logs có thể đến muộn, bị xóa theo retention hoặc thay đổi do pipeline sửa lỗi. Vì vậy nên lưu *một mẫu sự kiện*, count khi kiểm tra và thời điểm quan sát. Nếu cần audit nghiêm ngặt, sử dụng quy trình lưu chứng cứ của tổ chức; một đường Explore link không phải kho lưu trữ bất biến.

## 8. Ví dụ traces: ưu tiên Trace ID cụ thể khi đã tìm thấy

Trong Tempo, truy vấn TraceQL minh họa để tìm traces có span từ dịch vụ checkout:

```traceql
{ resource.service.name = "checkout" }
```

Tính khả dụng của TraceQL search và thuộc tính cần kiểm tra theo phiên bản Tempo/Grafana đang dùng. Kết quả trace search phụ thuộc thời gian, sampling, retention và search capabilities; không có trace khớp chưa chứng minh request không tồn tại.

Khi đã có **Trace ID** từ log hoặc exemplars, một link tới trace cụ thể thường tái hiện chính xác hơn một query tìm kiếm rộng, với điều kiện trace chưa hết retention và người nhận có quyền truy cập.

### Bộ ngữ cảnh cần đi cùng trace

| Trường | Mục đích |
| --- | --- |
| Tempo data source UID và tenant | Đảm bảo tra cứu đúng backend |
| Trace ID | Mở đúng chuỗi spans của một request |
| Thời điểm bắt đầu trace (UTC) và duration | Xác nhận request thuộc sự cố |
| `service.name` / môi trường | Liên kết với metric và log đúng dịch vụ |
| Span chậm/lỗi, tên operation | Giải thích vì sao trace được chọn làm bằng chứng |
| Sampling/retention nếu biết | Nêu giới hạn độ bao phủ và khả năng mở lại |

Một trace cho thấy lời gọi `inventory/reserve` chậm 2 giây là bằng chứng về đường thực thi của **request đó**. Chưa đủ để kết luận tất cả lỗi checkout do inventory; cần đối chiếu nhiều traces, metrics của dependency và log tương ứng.

### Giữ liên kết khi chuyển nguồn

Các tên nhãn giữa các nguồn có thể khác nhau:

| Prometheus | Loki | Tempo |
| --- | --- | --- |
| `service="checkout"` | `service_name="checkout"` | `resource.service.name="checkout"` |
| `environment="prod"` | `environment="prod"` | Resource attribute môi trường theo instrumentation |
| `region="ap-southeast-1"` | `region="ap-southeast-1"` | Resource/span attribute vùng nếu có |

Hệ thống phải định nghĩa mapping rõ. Khi cấu hình Loki **derived fields** hoặc Tempo **trace-to-logs/trace-to-metrics**, hãy kiểm tra link trỏ đúng data source UID, biến thời gian và thuộc tính thực tế. Không giả định các nhãn chỉ vì cùng mô tả bằng tiếng Anh là tự liên kết được.

## 9. Tạo data links giúp người nhận không phải nhập lại bộ lọc

Thao tác điều tra càng ít nhập thủ công, nguy cơ lọc sai càng thấp. Một thiết kế drilldown tốt tạo liên kết ngay tại panel/series/hàng có vấn đề.

### 9.1. Dashboard → dashboard chi tiết

Từ một panel tổng quan checkout, tạo link đến dashboard chi tiết theo route. Trong cấu hình liên kết, chọn hoặc truyền:

- **Time range hiện tại**, ví dụ bằng tùy chọn **Include current time range** nếu loại link hỗ trợ.
- **Current template variable values**, như `service=checkout`, `environment=prod`, `region=ap-southeast-1`.
- Giá trị `route` của series hoặc hàng đã nhấp, nếu link có thể lấy nhãn tại điểm chọn.

Với dashboard URLs, biến đích thường được biểu diễn trong query string bằng khóa `var-<tên-biến>`. Ví dụ cấu trúc minh họa:

```text
https://grafana.example.test/d/checkout-detail/checkout-detail
  ?from=<epoch-ms>&to=<epoch-ms>
  &var-service=checkout
  &var-environment=prod
  &var-region=ap-southeast-1
```

Đây là **mẫu để đọc cấu trúc**, không phải URL hoạt động: dấu xuống dòng, placeholders và mã hóa URL phải được Grafana xử lý đúng. Nên để trình chỉnh sửa link của Grafana tạo và kiểm tra URL thay vì copy trực tiếp mẫu trên.

### 9.2. Metrics → Loki Explore

Từ đỉnh error rate hoặc một hàng route, link lý tưởng mở Loki Explore ở cùng khoảng thời gian, với bộ lọc `service_name`/`environment`/`region` phù hợp.

Vì Explore URLs chứa trạng thái data source, query và layout theo định dạng có thể thay đổi, cách bảo trì tốt là:

1. Tạo query Loki mẫu trong Explore với dữ liệu và thời gian hợp lệ.
2. Dùng tính năng chia sẻ để lấy URL do Grafana tạo.
3. Nếu muốn link động theo hàng/series, cấu hình bằng khả năng link/variables được phiên bản hỗ trợ và **kiểm tra URL cuối cùng**.
4. Bấm thử từ một điểm có nhãn cụ thể; xác nhận đích đã nhận đủ service, environment, region và time range.
5. Ghi lại trường nào không thể truyền tự động; người nhận cần sửa gì.

Không dùng cách “chọn lại khoảng thời gian gần đúng” khi đang phối hợp điều tra một sự cố ngắn. Sai lệch vài phút có thể khiến người nhận bỏ qua log hoặc trace quan trọng.

### 9.3. Loki → Tempo

Nếu log có `trace_id`, cấu hình **derived field/internal link** trong Loki data source để mở Tempo; với JSON logs, nguồn trích ID có thể là một field đã parse hoặc vị trí trong dòng log, tùy cấu hình. Kiểm tra:

- Trace ID có được instrument và ghi vào logs không?
- Cấu hình regex/field extraction có trả **đúng ID** và không thêm ký tự ngoài không?
- Tempo data source UID có phải instance chứa trace tương ứng không?
- Link có mở trace thành công trong thời gian retention không?

Nếu một link chỉ có URL tĩnh tới trang Tempo nhưng không truyền Trace ID, nó chưa đạt mục tiêu drilldown tới request cụ thể.

### 9.4. Tempo → dashboard metrics hoặc logs

Trace view có thể có các thao tác sang logs/metrics khi data source hỗ trợ và được cấu hình. Việc chuyển dịch vụ phải giữ đúng tên resource, môi trường và khung thời gian phù hợp với span. Nếu trace từ `checkout` gọi `inventory`, người nhận cần biết dashboard đích đang lọc **checkout hay inventory** để tránh suy luận sai về nguồn gây lỗi.

## 10. Chia sẻ câu truy vấn nhưng vẫn phải giữ cách đọc kết quả

Hai người dùng cùng PromQL, cùng time range và cùng data source vẫn có thể thấy khác nhau vì **query options** hoặc cách panel xử lý kết quả.

### 10.1. Instant, Range, step và cửa sổ tính

| Cấu hình | Ảnh hưởng đến kết quả | Khi bàn giao cần ghi |
| --- | --- | --- |
| **Instant** | Một lần đánh giá tại thời điểm cụ thể | Thời điểm đánh giá và giá trị |
| **Range** | Nhiều lần đánh giá theo step trong From–To | Time range, step/resolution |
| `rate(metric[5m])` | Mỗi điểm nhìn lùi cửa sổ 5 phút | Độ dài cửa sổ và nhịp scrape |
| `rate(metric[$__rate_interval])` | Cửa sổ được Grafana nội suy theo cấu hình | Giá trị rate interval thực tế |
| Panel transformations | Có thể join/reduce/filter/đổi kiểu kết quả | Phép biến đổi và thứ tự |
| Field options | Thay đơn vị hoặc cách hiển thị | Unit, ngưỡng quan trọng nếu đang diễn giải kết quả |

Ví dụ **Mean của error rate theo phút** khác **tổng lỗi chia tổng request của cả 20 phút** khi traffic không đều. Nếu chỉ chia sẻ con số “5%” mà không nói cửa sổ, cách tổng hợp và mẫu số, người khác rất khó đánh giá.

Một biểu đồ dùng `rate` trên cửa sổ 1 phút có thể có đỉnh cao hơn biểu đồ cùng dữ liệu nhưng `rate` trên 15 phút. Đó không nhất thiết là lỗi truy vấn; chỉ số trả lời câu hỏi ở thang thời gian khác nhau.

### 10.2. Transformations và giới hạn hiển thị

Giả sử một panel Table lấy query A trả request/s, query B trả error/s, rồi **Join by field** và **Add field from calculation** để tạo cột error rate. Một link Explore chỉ mang A/B có thể **không tái hiện cột cuối** nếu transformations chỉ nằm ở panel.

Khi mục tiêu là tái hiện **con số xuất hiện trên panel**, ghi rõ:

- Các query Ref IDs A/B/C và data source của từng query.
- Grafana expressions nếu có, ví dụ Math `$B / $A`.
- Transformations dùng để join, reduce, calculate, sort hoặc filter.
- Đơn vị hiển thị, cách format và cách xử lý null/No data.

Nếu phép tính là định nghĩa SLI quan trọng, cân nhắc ghi lại query nguồn tính được trực tiếp thay vì chỉ trông chờ vào một phép tính hiển thị nằm trong dashboard JSON.

### 10.3. Sampling, retention và dữ liệu cập nhật trễ

Metrics thường được scrape theo chu kỳ; logs có thể bị giới hạn số dòng trong Explore; traces có thể chỉ chứa một tập request do sampling. Khoảng query cũ có thể trả thêm log/trace khi backend nhận dữ liệu trễ, hoặc trả ít hơn khi hết retention. Do đó:

**Tái hiện query ≠ bảo đảm kết quả bất biến.** Khi cần so sánh chính xác, lưu thời điểm chạy query, ví dụ `2026-12-07T10:40:00Z`, và một số giá trị/thông điệp đại diện đã được phép lưu.

## 11. Bài tập tình huống: chuyển giao sự cố checkout

**Kịch bản giả định:** lúc 10:20 UTC ngày 7/12/2026, error rate của `checkout` ở production vùng `ap-southeast-1` tăng từ 0,3% lên 8%; p95 latency cũng tăng. Người A tìm thấy nhiều log `inventory timeout` và một trace có span gọi `inventory/reserve` kéo dài bất thường. Bạn cần giúp người B kiểm chứng phát hiện.

### Đường điều tra của người A

1. Chọn dashboard sức khỏe checkout và **cố định** range `2026-12-07T10:00:00Z` đến `2026-12-07T10:40:00Z`.
2. Chọn `service=checkout`, `environment=prod` và `region=ap-southeast-1`. Ghi rõ route có ảnh hưởng, ví dụ `POST /orders` nếu dữ liệu xác nhận.
3. Mở panel error rate trong Explore với Prometheus-Prod. Ghi query sau nội suy, kiểu Range, `rate` window và step.
4. Tại đỉnh 10:20, mở Loki-Prod với cùng range hoặc khoảng hẹp hợp lý; ghi LogQL và một vài timestamps của log timeout.
5. Từ một log có trace ID, mở Tempo-Prod; ghi Trace ID, start time, span chậm và các dependency.
6. Sao chép link được Grafana sinh cho từng bước; **thử mở lại** từ một phiên/người có quyền tương ứng.
7. Gửi người B cả links lẫn một biên bản ngắn về điều đã thấy và điều chưa xác minh.

### Điều người B phải kiểm tra

| Kiểm tra | Kết quả mong đợi |
| --- | --- |
| Grafana instance và data source UIDs | Trùng môi trường người A dùng |
| Time range | Cùng From–To tuyệt đối và timezone |
| Variables/filters | Service, environment, region, route không bị mất |
| PromQL | Cùng metric, numerator/denominator, cửa sổ `rate` |
| Loki | Có thể truy vấn log đúng khoảng thời gian và stream |
| Tempo | Mở được Trace ID nếu còn lưu và có quyền |
| Kết quả | Tìm được đỉnh lỗi/những bản ghi tương ứng hoặc ghi rõ sai lệch |
| Giới hạn | Thấy rõ sampling, retention, ingest delay và quyền |

**Một biên bản không đạt:** “Checkout lỗi nặng, vào dashboard xem.” Không có thời gian, nguồn hoặc filter.

**Một biên bản có thể dùng để tái hiện:** “Ngày 7/12/2026, 10:00–10:40 UTC, Prometheus-Prod, `service=checkout`, `environment=prod`, `region=ap-southeast-1`. Query 5xx/total dùng `rate(...[5m])` theo route; đỉnh tỷ lệ lỗi khoảng 8% lúc 10:20. Loki-Prod cùng cửa sổ có log `inventory timeout`; trace ID đính kèm mở trong Tempo-Prod cho thấy span `inventory/reserve` chậm. Đây là bằng chứng liên quan, chưa xác nhận nguyên nhân gốc. Kèm ba links Grafana đã kiểm tra, query nguyên văn và thông tin retention/sampling nếu biết.”

Người nhận có đủ thông tin để kiểm chứng, và có thể báo lại **khác biệt có nguyên nhân cụ thể** nếu dữ liệu thay đổi.

## 12. Mẫu bàn giao truy vấn tái hiện

Dùng cấu trúc dưới khi gửi qua tài liệu sự cố, ticket hoặc trao đổi nội bộ được phép. Không cần tạo file riêng trong bài thực hành; có thể điền trực tiếp vào nội dung báo cáo.

```text
Tên phát hiện:
Thời điểm phát hiện (ISO 8601 + timezone):
Grafana instance / organization:
Mục tiêu điều tra (câu hỏi cần trả lời):

Time range tuyệt đối:
  From:
  To:
  Timezone:

Nguồn và quyền:
  Prometheus data source name / UID:
  Loki data source name / UID:
  Tempo data source name / UID:
  Environment / tenant / cluster (không chứa secret):

Filters / variables:
  service:
  environment:
  region:
  route / operation:
  ad hoc filters, nếu có:

Queries:
  PromQL nguyên văn và Ref ID:
  LogQL nguyên văn:
  TraceQL hoặc Trace ID:
  Instant / Range, step, rate window, panel overrides:
  Transformations / expressions ảnh hưởng giá trị:

Links do Grafana tạo:
  Dashboard:
  Explore metrics:
  Explore logs:
  Trace:

Bằng chứng quan sát:
  Thời điểm chạy query:
  Giá trị / đồ thị / log mẫu / span liên quan:
  Điều đã kiểm chứng:
  Giả thuyết cần kiểm chứng tiếp:

Giới hạn:
  Sampling / retention / ingest delay:
  Quyền người nhận / dữ liệu nhạy cảm:
  Tính năng hoặc kết quả chưa xác minh:
```

### Vì sao cần cả link và câu truy vấn?

Link giúp mở nhanh **đúng giao diện và trạng thái**. Query bằng văn bản giúp kiểm chứng logic lọc, phân biệt biến đã nội suy với biến dashboard và phục hồi trong trường hợp link cũ không còn hoạt động. Một bản tóm tắt giá trị/timestamps giúp người nhận hiểu khác biệt do lưu trữ hay cập nhật dữ liệu khi thực thi lại.

**Không đưa token vào mẫu báo cáo** và tránh dán raw log chứa thông tin cá nhân. Nếu tổ chức dùng hệ thống ticket có quyền riêng, vẫn cần kiểm soát việc ai được xem liên kết/trace chi tiết theo chính sách.

## 13. Các lỗi tái hiện thường gặp và cách sửa

| Triệu chứng | Nguyên nhân hay gặp | Cách xác minh |
| --- | --- | --- |
| Người B mở link nhưng không thấy đỉnh | Link dùng `now-15m` nên thời gian đã trôi | Đổi sang From–To tuyệt đối của sự cố |
| Tổng lỗi khác dù cùng range | Sai region, route, variable All hoặc môi trường | So sánh query sau nội suy và filters |
| Cùng PromQL nhưng số điểm khác | Step, Max data points, Min interval hoặc rate window khác | Ghi Query Inspector và query options |
| Explore mở đúng nguồn nhưng log trống | Sai nhãn `service_name`, range, ingest trễ, retention | Kiểm tra labels, timestamps và log stream query |
| Dashboard hiển thị tỷ lệ nhưng Explore chỉ thấy A/B | Ratio nằm ở Grafana expression hoặc transformation | Chép Ref IDs, công thức và transforms; hoặc tính tại nguồn |
| Trace link không mở | Sai UID/tenant/Trace ID, trace hết retention hoặc thiếu quyền | Thử lookup trực tiếp bằng ID đúng nguồn |
| Link mở dashboard khác | UID/slug/organization không đúng, dashboard bị thay | Đối chiếu UID và instance; cập nhật link sau provisioning |
| Người gửi xem được, người nhận không | Quyền data source/folder hoặc tài khoản khác | Kiểm tra bằng vai trò người nhận, không chia sẻ credential |
| Mốc 10:20 trong log lệch 7 giờ | Lẫn UTC và timezone hiển thị | Chuyển về ISO 8601 kèm offset/UTC |
| Log xuất hiện thêm sau khi đã gửi | Ingest trễ hoặc index mới | Ghi thời điểm chạy truy vấn và quan sát mới |
| Ảnh chụp hiển thị 0 nhưng query trả No data | Transformation/fill null hoặc range thay đổi | Kiểm tra dữ liệu gốc và cài đặt panel |

Đặc biệt tránh suy luận “không tái hiện được” đồng nghĩa người gửi đã sai. Cần phân biệt **query không còn thực thi được**, **query thực thi nhưng trả kết quả khác** và **người nhận thiếu quyền**. Ba trường hợp có cách xử lý khác nhau.

## 14. Thực hành: gửi cho người khác một lần drilldown có thể kiểm chứng

### Chuẩn bị

Sử dụng Grafana lab có Prometheus; nếu có Loki/Tempo thì thêm logs và traces. Nếu không có nguồn đó, có thể làm phần metrics và ghi rõ phần correlation chưa thực thi. Không cần tạo sự cố production hay dùng dữ liệu người dùng thật.

### Các bước

1. Chọn một dịch vụ lab có dữ liệu và một khoảng thời gian chứa thay đổi quan sát được.
2. Trên dashboard, chọn time range **tuyệt đối**, service và environment. Nếu có region/route, chọn một nhóm cụ thể.
3. Mở panel trong Explore, ghi loại data source, UID, query nguyên văn, Instant/Range, step và cửa sổ tính nếu liên quan.
4. Tạo một link chia sẻ từ Explore; mở lại và xác nhận query/time range không mất. Thử tương tự với dashboard link có truyền variables.
5. Cố tình chuyển link sang dạng relative (trong lab) để giải thích vì sao sau một khoảng thời gian kết quả khác.
6. Với Loki, nếu có, tạo một query log ở cùng dịch vụ/thời gian. Ghi log sample và đích datasource.
7. Với Tempo, nếu có Trace ID, mở trace trực tiếp và kiểm tra derived field/link. Nếu không có, mô tả instrumentation cần bổ sung thay vì bịa Trace ID.
8. Điền mẫu bàn giao ở mục 12 và nhờ một người khác (hoặc kiểm tra lại trong phiên được cấp quyền phù hợp) tái hiện bằng các links.
9. So sánh query, filters, kết quả và giới hạn giữa hai phía; ghi khác biệt cụ thể cùng nguyên nhân nếu xác định được.
10. Đánh dấu **PASS** khi người nhận mở đúng dữ liệu và giải thích được kết quả, **PARTIAL** nếu chỉ tái hiện một phần, **BLOCKED** nếu không đủ quyền hoặc dữ liệu đã hết retention.

### Tiêu chí đạt

Người khác có thể trả lời được **sự cố được quan sát khi nào, từ data source nào, với query và filters nào, kết quả kỳ vọng là gì, và đã kiểm chứng tới mức nào**. Tài liệu bàn giao phải làm rõ khi nào dữ liệu không đủ để kết luận và không để người nhận phải đoán lại môi trường hoặc thời gian.

### Câu hỏi tự kiểm tra

**1. Tại sao link `Last 15 minutes` không thích hợp làm bằng chứng duy nhất cho một sự cố đã qua?**  
Vì khoảng thời gian tương đối dịch chuyển theo thời điểm mở. Cần mốc From–To tuyệt đối.

**2. Cùng link Grafana có bảo đảm người nhận thấy cùng dữ liệu không?**  
Không. Quyền, UID data source, tenant, retention, sampling, ingest delay và query options vẫn có thể làm kết quả khác.

**3. Tại sao lưu query sau nội suy có ích?**  
Vì nó ghi rõ bộ lọc và cửa sổ tính thực tế, ngay cả khi dashboard variables thay đổi hoặc dashboard gốc không còn.

**4. Link metric có truyền `service` sang Loki là đủ chưa?**  
Chưa chắc. Loki có thể dùng `service_name`, cần map nhãn, giữ environment, time range và đúng data source.

**5. Có Trace ID nhưng Tempo báo không tìm thấy, có thể kết luận trace chưa từng được tạo không?**  
Không. Trace có thể bị sampling, hết retention, gửi sang tenant khác hoặc liên kết sai.

**6. Vì sao nên lưu cả giá trị quan sát được và thời điểm chạy query?**  
Vì dữ liệu có thể đến trễ, bị xóa theo retention hoặc thay đổi sau khi báo cáo; thông tin này giúp giải thích sai khác khi tái hiện.

## Ghi nhớ

**Một truy vấn chia sẻ tốt là một đường dẫn kèm ngữ cảnh có thể kiểm chứng.** Hãy cố định **From–To và timezone**, lưu **data source/UID, query thực, variables và bộ lọc**, kiểm tra **step, calculation window và transformations**, giữ đường từ **metrics sang logs và traces**, đồng thời ghi **điều đã quan sát và giới hạn dữ liệu**. Khi người nhận có thể mở đúng nơi, chạy lại đúng câu hỏi và giải thích được điểm giống hoặc khác, việc chia sẻ đã thực sự hỗ trợ điều tra sự cố thay vì chỉ chuyển tiếp một đường dẫn.
