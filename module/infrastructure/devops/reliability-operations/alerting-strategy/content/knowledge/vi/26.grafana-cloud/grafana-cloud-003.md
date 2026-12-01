# Thiết kế hành vi khi không có dữ liệu hoặc truy vấn thất bại

Trong **Grafana Cloud**, một alert rule có thể không nhận được dữ liệu vì metric thực sự không xuất hiện, vì không có traffic, hoặc vì truy vấn không thể chạy. Ba tình huống này có ý nghĩa vận hành khác nhau. Nếu coi mọi trường hợp không có kết quả là giá trị 0, hệ thống có thể báo khỏe trong lúc telemetry đã mất. Nếu coi mọi lần không có dữ liệu là sự cố critical, người trực sẽ nhận page không cần thiết vào giờ ít tải hoặc khi một series hợp lệ chưa được tạo.

Bài học này hướng dẫn thiết kế hành vi của alert rule khi query trả về rỗng, dữ liệu bị thiếu hoặc datasource báo lỗi. Bạn sẽ phân biệt zero, No Data và Error; chọn trạng thái phù hợp; phát hiện telemetry mất; xử lý alert nhiều chiều; định tuyến cảnh báo dữ liệu và kiểm thử từ query đến notification.

## 1. Phân biệt các tình huống đầu vào

Trước khi chọn cấu hình, xác định query đang gặp tình huống nào:

| Tình huống | Điều quan sát được | Ý nghĩa vận hành |
|---|---|---|
| Zero hợp lệ | Query trả về một giá trị số bằng 0 | Có dữ liệu và kết quả thực sự bằng 0 |
| No Data | Query chạy thành công nhưng không trả về series/điểm phù hợp | Không có kết quả để đánh giá; có thể bình thường hoặc telemetry bị mất |
| Null hoặc thiếu giá trị | Có frame/series nhưng trường giá trị không có mẫu hợp lệ | Có thể thiếu sample, phép tính không xác định hoặc dữ liệu không đủ |
| Query Error | Datasource trả lỗi, timeout, lỗi quyền hoặc lỗi thực thi | Không thể đánh giá điều kiện vì truy vấn thất bại |
| Partial data | Một số series có kết quả, một số series mong đợi biến mất | Query tổng thể vẫn có dữ liệu nhưng một phần phạm vi có thể đang mù |
| Stale data | Có sample cũ nhưng không có cập nhật mới | Dashboard có thể trông vẫn có dữ liệu trong khi nguồn đã ngừng cập nhật |

Ví dụ, `sum(rate(http_requests_total[5m]))` có thể trả về 0 nếu các series tồn tại và rate bằng 0; cũng có thể không trả series nếu selector không khớp dữ liệu. Đây không phải cùng một trạng thái. Query lỗi do token hết hạn hoặc datasource timeout lại là một tình huống khác: Grafana không thể xác định kết quả.

Không dùng từ “No Data” để chỉ mọi trường hợp không có traffic. Hãy ghi rõ điều kiện dữ liệu kỳ vọng, chu kỳ cập nhật và thời gian cho phép mất sample trước khi quyết định có cần alert hay không.

## 2. Phân biệt trạng thái panel và trạng thái alert rule

Panel trong dashboard và alert rule có hành vi riêng. Panel có thể hiển thị “No data” hoặc “Error” trong khi alert rule có cấu hình xử lý trạng thái khác. Việc panel trống không tự động chứng minh alert đã firing; ngược lại, panel có đường biểu đồ cũ không chứng minh alert query hiện tại vẫn chạy.

Trong Grafana-managed alerting, các trạng thái thường gặp của alert instance/rule gồm:

- **Normal:** điều kiện không vi phạm và query có kết quả hợp lệ.
- **Pending:** điều kiện alert đã đúng nhưng chưa đủ thời gian `for`.
- **Alerting:** điều kiện đã duy trì đủ lâu theo policy.
- **Recovering:** trạng thái chuyển tiếp khi cấu hình giữ firing trước khi resolve.
- **No Data:** evaluation không có dữ liệu phù hợp để kết luận.
- **Error:** evaluation không hoàn tất do query hoặc datasource lỗi.

Tên hiển thị và cách chuyển trạng thái có thể khác nhẹ theo phiên bản và loại rule. Khi vận hành Grafana Cloud, kiểm tra trạng thái trong trang alert rule, lịch sử evaluation và notification log của đúng stack.

## 3. Cấu hình hành vi khi không có dữ liệu

Trong phần cấu hình alert rule, Grafana cung cấp lựa chọn cho trạng thái khi query không có dữ liệu. Các lựa chọn thường có tên hiển thị:

| Lựa chọn | Hành vi | Khi cân nhắc |
|---|---|---|
| No Data | Đặt trạng thái thành No Data | Mặc định an toàn khi không thể kết luận từ dữ liệu |
| Alerting | Coi tình trạng không có dữ liệu là alert | Khi dữ liệu phải luôn tồn tại và mất dữ liệu là sự cố cần xử lý |
| Normal | Coi No Data như trạng thái bình thường | Chỉ khi rỗng là kết quả hợp lệ đã được định nghĩa |
| Keep Last State | Giữ trạng thái trước lần evaluation hiện tại | Khi muốn tránh đổi trạng thái do gián đoạn rất ngắn, kèm monitor độc lập |

Không có một lựa chọn đúng cho mọi rule. Hãy chọn theo semantics của metric:

- **Heartbeat, scrape health, ingestion pipeline:** dữ liệu mất thường là dấu hiệu sự cố; No Data cần được phát hiện và định tuyến.
- **Số lượng sự kiện có thể bằng 0:** No Data có thể hợp lệ nếu nguồn chỉ tạo series khi có sự kiện; cần xác nhận instrumentation và lịch hoạt động.
- **Traffic theo giờ:** không có request vào giờ thấp điểm có thể bình thường; nên dùng lịch hoặc synthetic check để xác định có thực sự mất dịch vụ.
- **Metric bắt buộc phải tồn tại:** cân nhắc Alerting khi No Data, hoặc tạo rule riêng kiểm tra sự hiện diện.

### Trade-off của từng lựa chọn

Chọn **Alerting** giúp mất telemetry không bị bỏ qua, nhưng có thể tạo page khi service không có traffic hoặc series chưa được khởi tạo. Chọn **Normal** có thể che giấu việc nguồn dữ liệu ngừng hoạt động. Chọn **Keep Last State** tránh nhấp nháy trong một số gián đoạn ngắn, nhưng trạng thái cũ có thể không còn phản ánh sức khỏe hiện tại nếu lỗi kéo dài. Vì vậy, Keep Last State chỉ nên dùng khi có một cảnh báo độc lập theo dõi query/datasource và freshness.

Trong Grafana, việc xử lý No Data có thể tạo alert instance đặc biệt, thường được nhận diện bằng tên như `DatasourceNoData`, thay vì chỉ thay đổi instance gốc. Hãy kiểm tra labels và payload thực tế ở phiên bản đang chạy để cấu hình routing chính xác.

## 4. Cấu hình hành vi khi query lỗi

Query Error có nghĩa Grafana không thể thực thi evaluation. Các nguyên nhân thường gặp:

- Datasource hoặc Grafana Cloud service tạm thời không truy cập được.
- Token, credential hoặc quyền truy vấn hết hạn/thay đổi.
- Query timeout, quá tải hoặc vượt giới hạn truy vấn.
- Lỗi cú pháp, biểu thức không tương thích hoặc plugin lỗi.
- Network, DNS, TLS hoặc kết nối giữa Grafana và datasource bị gián đoạn.
- Backend trả lỗi giới hạn tốc độ hoặc lỗi nội bộ.

Các lựa chọn thường có cho trạng thái execution error/timeout:

| Lựa chọn | Hành vi | Rủi ro cần hiểu |
|---|---|---|
| Error | Đặt trạng thái Error | Phải có route và quy trình xử lý trạng thái Error |
| Alerting | Coi query failure là alert | Có thể page khi datasource có gián đoạn ngắn; cần phân loại severity |
| Normal | Coi lỗi thực thi như bình thường | Có thể che việc mất khả năng quan sát |
| Keep Last State | Giữ trạng thái trước đó | Có thể giữ một trạng thái cũ không còn đúng |

Với alert critical bảo vệ SLO, thường nên giữ trạng thái Error có thể quan sát và tạo đường cảnh báo riêng cho lỗi datasource/evaluation. Tránh đặt Error thành Normal chỉ để giảm notification. Nếu query không chạy, không có cơ sở để kết luận dịch vụ đang khỏe.

Grafana có thể phát sinh alert instance đặc biệt cho datasource error, thường có tên `DatasourceError`. Hãy kiểm tra labels như rule name, datasource UID và thông tin lỗi trong alert payload; không giả định mọi phiên bản dùng cùng một tập label.

## 5. Thiết kế quyết định theo loại tín hiệu

Một ma trận quyết định giúp tránh cấu hình tùy tiện:

| Loại query | Khi không có dữ liệu | Khi query lỗi |
|---|---|---|
| Service heartbeat | Alert hoặc No Data được route tới đội vận hành | Error/alert riêng cho datasource |
| Request rate | Đánh giá theo lịch traffic; không mặc định coi là lỗi | Theo dõi Error riêng |
| Error ratio | No Data cần phân tích cùng volume và telemetry health | Không coi là tỷ lệ 0 |
| Queue oldest age | Nếu queue phải tồn tại, kiểm tra metric presence | Theo dõi lỗi query độc lập |
| Business event count | Zero có thể hợp lệ; phân biệt zero với absent series | Theo dõi Error riêng |
| Synthetic journey | Mất probe là lỗi kiểm tra liên tục | Error của datasource/probe phải được phát hiện |
| Cloud usage/cost | Có thể trễ theo chu kỳ ingest; đặt freshness window | Kiểm tra lỗi API và quyền truy cập |

Viết policy theo từng rule hoặc nhóm rule. Một dashboard query để phân tích ad hoc có thể chấp nhận No Data; alert cho heartbeat bắt buộc không nên âm thầm coi No Data là Normal.

## 6. Bảo vệ trước dữ liệu rỗng trong PromQL

PromQL phân biệt series có giá trị 0 với vector rỗng. Một số hàm hữu ích:

- `absent(metric_selector)`: trả về vector nếu selector không có series phù hợp tại thời điểm đánh giá.
- `absent_over_time(metric[5m])`: phát hiện không có sample phù hợp trong toàn bộ cửa sổ 5 phút.
- `count_over_time(metric[5m])`: đếm số sample trong cửa sổ.
- `present_over_time(metric[5m])`: trả về giá trị khi có ít nhất một sample trong cửa sổ.
- `up == 0`: phát hiện target được scrape nhưng scrape thất bại.

Ví dụ phát hiện checkout exporter không có sample trong 5 phút:

~~~promql
absent_over_time(
  up{job="checkout-api", environment="prod"}[5m]
)
~~~

Ví dụ phát hiện target liên tục scrape thất bại trong cửa sổ:

~~~promql
max_over_time(
  up{job="checkout-api", environment="prod"}[5m]
) == 0
~~~

Truy vấn thứ hai phát hiện series `up` còn tồn tại và mọi sample trong cửa sổ đều bằng 0. Nếu series `up` biến mất hoàn toàn, biểu thức có thể không trả kết quả; cần rule khác dùng `absent_over_time` hoặc kiểm tra inventory target mong đợi.

### Cẩn trọng với `or vector(0)`

Đôi khi có thể dùng `or vector(0)` để chuyển vector rỗng thành 0. Chỉ làm vậy khi metric vắng mặt thực sự có nghĩa là số lượng bằng 0 và việc mất telemetry đã được giám sát riêng. Nếu áp dụng cho heartbeat, queue lag hoặc metric SLO, nó có thể biến lỗi mất dữ liệu thành kết quả trông bình thường.

Ví dụ không nên dùng một cách máy móc:

~~~promql
sum(rate(http_requests_total{service="checkout-api"}[5m])) or vector(0)
~~~

Biểu thức này có thể hữu ích cho một bảng thống kê sự kiện khi không có series nghĩa là không có sự kiện. Nhưng nó không chứng minh exporter, scrape hoặc ingestion vẫn hoạt động. Ngoài ra, `vector(0)` không mang cùng labels như các series bị thiếu; khi join hoặc group theo labels, cần kiểm tra kết quả.

## 7. Phát hiện mất một phần series

Với alert nhiều chiều, một số series có thể biến mất trong khi các series khác vẫn còn. Khi đó query tổng thể vẫn trả dữ liệu và rule có thể không vào No Data.

Ví dụ: checkout có hai region. `ap-southeast-1` vẫn có metric, còn `ap-southeast-2` mất hoàn toàn. Query `sum(rate(...))` trên toàn service vẫn trả một giá trị, nên Grafana không nhất thiết báo No Data.

Các cách xử lý:

1. Giữ nhãn `region` trong query và alert để quan sát từng vùng.
2. Có inventory hoặc metric kỳ vọng liệt kê region/target đang phải tồn tại.
3. Tạo rule riêng kiểm tra sự vắng mặt của từng nhóm bắt buộc.
4. Dùng synthetic probe từ bên ngoài từng region.
5. Theo dõi số lượng series hiện có so với số lượng dự kiến.

Ví dụ, nếu có metric inventory `expected_checkout_region` được xuất độc lập:

~~~promql
expected_checkout_region
unless on (region)
count by (region) (
  up{job="checkout-api", environment="prod"}
)
~~~

Biểu thức trả về region được kỳ vọng nhưng không có series `up` tương ứng. Metric inventory phải độc lập với target đang kiểm tra; nếu nó mất cùng nguồn, phép so sánh cũng mất khả năng phát hiện.

Không tạo labels có cardinality cao để theo dõi từng người dùng hoặc giao dịch. Chỉ phân đoạn theo chiều vận hành hữu hạn như service, environment, region, cluster hoặc component.

## 8. Xử lý dữ liệu cũ và freshness

Dữ liệu có thể còn tồn tại nhưng đã quá cũ. Một query range có thể vẫn đọc sample cũ trong lookback window; dashboard tiếp tục hiển thị đường biểu đồ nhưng không có điểm mới.

Hãy định nghĩa freshness SLI cho từng nguồn:

- Chu kỳ cập nhật kỳ vọng của metric hoặc heartbeat.
- Độ trễ ingest bình thường.
- Khoảng chờ cho scrape retry hoặc batch delay.
- Tuổi tối đa trước khi coi dữ liệu là stale.
- Hành động khi vượt ngưỡng và owner nhận cảnh báo.

Ví dụ, heartbeat dự kiến mỗi phút. Có thể cảnh báo khi không có sample trong 5 phút:

~~~promql
absent_over_time(
  checkout_heartbeat_timestamp_seconds{environment="prod"}[5m]
)
~~~

Nếu metric là timestamp Unix được cập nhật theo thời gian, có thể đo tuổi sample:

~~~promql
time() - checkout_last_success_timestamp_seconds
~~~

Ngưỡng cần xét đến cách metric được cập nhật và đồng bộ clock. Với metric timestamp không được ghi mới khi không có event, tuổi lớn có thể là hành vi hợp lệ; heartbeat độc lập thường phù hợp hơn để xác minh exporter còn sống.

## 9. Cấu hình trong Grafana Cloud Alerting

Trong giao diện Grafana Cloud, mở Alerting, chọn alert rule cần cấu hình và tìm phần xử lý No data và Error/timeout. Tên menu có thể thay đổi theo phiên bản giao diện, nhưng cần xác nhận các trường sau:

1. **No data state:** chọn No Data, Alerting, Normal hoặc Keep Last State theo semantics của query.
2. **Execution error/timeout state:** chọn Error, Alerting, Normal hoặc Keep Last State.
3. **Pending period (`for`):** thời gian điều kiện phải duy trì trước khi firing; không dùng để che lỗi query kéo dài.
4. **Keep firing for:** nếu dùng, thời gian giữ alert firing sau khi điều kiện không còn đúng; đây là cơ chế chống flapping, không phải cách xử lý No Data.
5. **Evaluation group/interval:** tần suất đánh giá; cần tương thích với scrape và freshness window.
6. **Labels và annotations:** service, environment, team, severity, summary, dashboard và runbook.
7. **Notification policy:** route alert gốc, No Data và Error tới đúng owner.

Đừng chỉ cấu hình state rồi bỏ qua notification policy. Trạng thái No Data hoặc Error chỉ có ích khi người chịu trách nhiệm nhìn thấy nó và biết bước kiểm tra tiếp theo.

### Ví dụ policy lựa chọn

| Rule | No Data | Error | Lý do |
|---|---|---|---|
| Checkout SLO burn rate | No Data | Error | Không thể kết luận SLO nếu SLI mất hoặc query lỗi |
| Exporter heartbeat | Alerting hoặc No Data được route như cảnh báo | Error | Heartbeat bắt buộc phải cập nhật |
| Optional business event count | Normal sau khi xác nhận absent tương đương zero | Error | Không có sự kiện có thể hợp lệ |
| Synthetic checkout | Alerting/No Data | Error | Mất probe cũng làm mất kiểm chứng hành trình |
| Dashboard exploratory | No Data | Error hiển thị | Chủ yếu phục vụ người xem; không phải page rule |

Đây là policy mẫu, không phải cấu hình bắt buộc. Mỗi rule cần owner xác nhận semantics, đặc biệt khi query chỉ có dữ liệu trong một số giờ hoặc một số region.

## 10. Định tuyến No Data và Error

Alert No Data/Error có thể cần receiver khác với alert dịch vụ:

- **Service owner:** xử lý khi query cho thấy service hoặc dependency suy giảm.
- **Observability/platform team:** xử lý datasource, query engine, credential, scrape, ingestion hoặc rule evaluation.
- **Data pipeline owner:** xử lý metric bị trễ, dropped sample, remote write hoặc stream ingest.

Ví dụ labels nên giúp phân biệt loại lỗi:

~~~yaml
labels:
  service: checkout-api
  environment: prod
  team: payments-platform
  severity: warning
  alert_kind: telemetry
annotations:
  summary: "Checkout SLI query returned no data"
  description: >-
    The alert query completed without a usable series.
    Check scrape health, metric presence, labels and ingestion delay.
  runbook_url: "https://runbooks.example.invalid/checkout/no-data"
~~~

Đây là ví dụ annotation/label cho một alert do tổ chức tự định nghĩa. Nếu Grafana tạo alert instance đặc biệt `DatasourceNoData` hoặc `DatasourceError`, hãy kiểm tra labels thực tế của instance đó trước khi viết matcher. Không giả định alert hệ thống tự động kế thừa mọi label của rule gốc.

Group alert theo service, datasource, rule và region khi các lỗi cần được điều tra cùng nhau. Tránh gom mọi datasource error vào một incident nếu chúng ảnh hưởng các đội khác nhau. Không dùng inhibition để che alert dịch vụ chỉ vì datasource đang lỗi; hai vấn đề có thể cần hai owner phối hợp.

## 11. Kiểm thử hành vi No Data và Error

Thử nghiệm trong folder hoặc stack staging với datasource và contact point thử nghiệm. Không cố ý làm hỏng datasource production hoặc xóa metric sản xuất để kiểm tra.

| Tình huống | Cách tạo dữ liệu thử | Kết quả cần xác nhận |
|---|---|---|
| Giá trị bằng 0 | Query trả series với value 0 | Rule xử lý giá trị số đúng điều kiện |
| No Data toàn bộ | Query hợp lệ nhưng selector không khớp series | Rule vào state đã cấu hình; notification đúng route |
| Null/thiếu sample | Query có frame nhưng không có điểm hợp lệ | Hành vi rõ ràng, không coi nhầm là zero |
| Một region mất series | Giữ region A, bỏ series region B | Rule phát hiện partial absence theo inventory |
| Scrape thất bại | Target còn tồn tại, `up=0` | Target-down alert firing |
| Series biến mất | Không còn cả series `up` | Absent/heartbeat alert phát hiện |
| Query timeout | Dùng datasource thử nghiệm với timeout có kiểm soát | Error state và đường cảnh báo datasource hoạt động |
| Credential lỗi | Thu hồi quyền ở datasource test | Error được phân loại và route đúng |
| Datasource phục hồi | Khôi phục kết nối và dữ liệu | Evaluation hoạt động lại, state resolve theo policy |
| Keep Last State | Tạo gián đoạn ngắn rồi kéo dài | Trạng thái giữ đúng kỳ vọng và monitor độc lập vẫn báo lỗi kéo dài |

### Kiểm tra đầu cuối

1. Ghi lại trạng thái ban đầu của rule, datasource và contact point.
2. Chạy query trực tiếp trong Explore để biết query trả zero, empty result hay error.
3. Mở alert rule preview/evaluation để xác nhận data frame và trạng thái.
4. Tạo tình huống thử trong staging.
5. Xác nhận alert instance, labels, annotations và trạng thái No Data/Error.
6. Xác nhận notification policy chọn đúng contact point.
7. Kiểm tra provider chấp nhận, thiết bị thử nghiệm nhận và người trực acknowledge.
8. Khôi phục datasource/series; xác nhận rule đánh giá lại và notification resolve phù hợp.
9. Lưu timestamp, query result, rule state history và notification delivery evidence.

## 12. Runbook khi không có dữ liệu hoặc query lỗi

Runbook nên bắt đầu bằng việc phân loại kết quả:

1. **Kiểm tra query trực tiếp:** query có chạy thành công không? Kết quả là zero, empty, null hay error?
2. **Kiểm tra phạm vi selector:** service, environment, region, label và time range có đúng không?
3. **Kiểm tra freshness:** sample mới nhất xuất hiện khi nào? Có vượt quá chu kỳ scrape/ingest dự kiến không?
4. **Kiểm tra target:** `up`, service discovery và trạng thái exporter có còn không?
5. **Kiểm tra datasource:** quyền, token, query timeout, rate limit, network, DNS và backend health.
6. **Kiểm tra partial series:** có region, cluster hoặc partition nào mất trong khi phần còn lại vẫn có dữ liệu không?
7. **Đối chiếu synthetic/business signal:** người dùng thực sự có thể hoàn tất hành trình không?
8. **Khôi phục và xác minh:** chạy lại query, xác nhận sample mới, kiểm tra alert state và notification resolve.
9. **Ghi nhận nguyên nhân:** phân biệt lỗi service, instrumentation, scrape, ingestion, datasource và rule configuration.

Không đổi No Data thành Normal chỉ để đóng incident. Trước khi thay đổi policy, phải chứng minh không có dữ liệu là kết quả hợp lệ và có kiểm soát độc lập cho tình trạng mất telemetry.

## 13. Theo dõi chất lượng truy vấn và alert

Đưa các chỉ số sau vào dashboard observability:

- Số alert rule ở No Data và Error theo datasource/team.
- Tuổi sample mới nhất cho metric/heartbeat quan trọng.
- Tỷ lệ evaluation thành công và evaluation duration.
- Query timeout, rate limit và lỗi xác thực.
- Số series kỳ vọng so với series đang có theo region/cluster.
- Thời gian từ datasource recovery đến khi alert trở lại trạng thái bình thường.
- Số notification phát ra do No Data/Error và tỷ lệ false positive.

Monitor datasource phải có đường quan sát độc lập. Nếu dashboard và alert kiểm tra datasource A cũng phụ thuộc datasource A, một lỗi của A có thể làm mất cả tín hiệu phát hiện lỗi. Có thể dùng heartbeat ngoài băng, health check của nền tảng hoặc một datasource khác để giám sát.

## 14. Các lỗi cấu hình thường gặp

- **Coi No Data là zero:** che giấu exporter hoặc scrape đã ngừng hoạt động.
- **Coi mọi No Data là critical:** page khi traffic thấp hoặc metric tùy chọn không được tạo.
- **Đặt Error thành Normal:** che giấu query không thể đánh giá.
- **Dùng Keep Last State vô thời hạn:** giữ trạng thái cũ mà không có cảnh báo telemetry độc lập.
- **Chỉ kiểm tra toàn service:** bỏ sót một region hoặc partition mất series.
- **Dùng `or vector(0)` cho mọi query:** làm mất phân biệt giữa zero hợp lệ và telemetry bị mất.
- **Không theo dõi freshness:** dashboard còn đường biểu đồ cũ nhưng không có sample mới.
- **Chỉ test query trong Explore:** chưa chứng minh alert state, routing và notification.
- **Route alert hệ thống sai owner:** datasource error tới service team trong khi platform team mới xử lý được.
- **Dùng `for` để che query lỗi:** kéo dài thời gian phát hiện mà không xử lý nguồn gây lỗi.

## 15. Checklist trước khi triển khai

- [ ] Đã xác định query trả zero, empty, null, partial data hay execution error.
- [ ] Đã định nghĩa liệu series có bắt buộc tồn tại và chu kỳ cập nhật kỳ vọng.
- [ ] No Data state được chọn theo semantics của từng rule.
- [ ] Error/timeout state được chọn và có owner xử lý.
- [ ] Không dùng Normal để che lỗi telemetry hoặc datasource.
- [ ] Keep Last State có monitor độc lập và giới hạn vận hành rõ.
- [ ] Có alert riêng cho missing/stale telemetry và datasource health.
- [ ] Có kiểm tra partial series theo region/cluster/partition.
- [ ] Mọi `or vector(0)` đều có lý do nghiệp vụ và missing-data monitor.
- [ ] Alert No Data/Error được route tới đúng đội.
- [ ] Runbook phân biệt lỗi service, query, datasource và ingestion.
- [ ] Đã test zero, No Data, Error, partial absence, recovery và notification trong staging.

## Kết luận

Thiết kế hành vi khi không có dữ liệu hoặc truy vấn thất bại bắt đầu bằng việc phân biệt zero hợp lệ, No Data, stale/partial data và Query Error. Chọn trạng thái theo semantics của từng tín hiệu, tạo monitor độc lập cho telemetry và datasource, định tuyến lỗi tới đúng owner và kiểm thử toàn bộ vòng đời notification. Không có dữ liệu không đồng nghĩa dịch vụ khỏe; query lỗi cũng không phải bằng chứng dịch vụ hỏng. Phải có đủ tín hiệu để phân biệt và hành động đúng.
