# Phân biệt màu ngưỡng, trạng thái cảnh báo và thông báo đã gửi

> **Chương:** Chú thích và cảnh báo  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Một panel `HTTP 5xx ratio` có thể chuyển **đỏ** ngay khi giá trị vượt 5%, nhưng **không có alert instance đang Alerting**; ngược lại, một alert rule có thể đang **Firing** trong khi panel hiển thị màu xanh do đang xem time range, service hoặc cách tính khác. Ngay cả khi cảnh báo đã chuyển sang Alerting, người trực ca **chưa chắc đã nhận được email, Slack hay thông báo on-call**: notification policy có thể còn đợi nhóm cảnh báo, có silence/mute timing, không khớp contact point mong muốn hoặc gửi thất bại.

Vì thế, phải phân biệt ba sự kiện độc lập:

1. **Màu ngưỡng (threshold color):** một lựa chọn **hiển thị** trong visualization, dựa trên giá trị và cấu hình field.
2. **Trạng thái cảnh báo (alert state):** kết quả **đánh giá một alert rule**, với cửa sổ truy vấn, chu kỳ đánh giá và trạng thái riêng cho từng alert instance.
3. **Thông báo đã gửi (notification delivery):** nỗ lực **định tuyến và gửi** một thông báo qua Alertmanager, notification policy và contact point; cần có lịch sử gửi để xác minh.

Bài học sử dụng Prometheus để tính tỷ lệ HTTP 5xx, Grafana Alerting để đánh giá điều kiện, Loki để điều tra logs nếu có và Tempo để truy dấu request nếu được cung cấp trace ID. Các ví dụ có thể dùng trong môi trường Grafana Cloud hoặc Grafana tự triển khai với những khác biệt UI/khả năng theo phiên bản.

**Kết quả học tập:** Người học không suy ra “đã gửi thông báo” từ màu đỏ hay chữ Firing; biết cấu hình threshold của panel tách khỏi alert rule; đọc Normal/Pending/Alerting/Recovering/No Data/Error đúng cấp; lần theo notification policy, group wait, silence và contact point; đối chiếu alert state history với notification history; thực hiện một thí nghiệm không gây gửi cảnh báo production.

## 1. Bản đồ tổng quan: ba đường xử lý khác nhau

~~~mermaid
flowchart TD
    SRC["Prometheus / nguồn metrics"] --> PQ["Panel query"]
    SRC --> AQ["Alert rule query"]
    PQ --> PANEL["Visualization: Stat / Time series / Gauge"]
    PANEL --> COLOR["Thresholds / Value mappings / Overrides: đổi màu"]
    AQ --> EVAL["Grafana-managed alert evaluator"]
    EVAL --> STATE["Alert instance: Normal / Pending / Alerting / Recovering / No Data / Error"]
    STATE --> HIST["Alert events / State history"]
    STATE --> ROUTE["Notification routing: direct contact point hoặc policy"]
    ROUTE --> WAIT["Group wait / grouping / silence / mute / active interval"]
    WAIT --> CP["Contact point: email / Slack / webhook / IRM..."]
    CP --> NH["Notification history: attempts và kết quả gửi"]
~~~

Trong sơ đồ, **màu panel không nối trực tiếp tới nút gửi thông báo**. Panel queries và alert rule queries có thể cùng dùng một nguồn metrics, nhưng là **hai cấu hình và lịch đánh giá khác nhau**. Khi người xem mở dashboard, màu được tính từ dữ liệu panel đang hiển thị; alert rule được đánh giá theo lịch của nó, ngay cả khi dashboard không mở.

| Câu nói | Có thể kết luận? | Nguồn bằng chứng cần xem |
|---|---|---|
| “Panel đỏ” | **Chỉ** biết màu ngưỡng/giá trị đang ở vùng cấu hình đỏ | Panel query, unit, thresholds, overrides |
| “Rule đang Pending” | Điều kiện đang được đánh giá là khớp nhưng chưa đủ pending period | Alert rule details, instance state |
| “Alert đang Firing” | Rule có ít nhất một instance Alerting theo nghĩa của Grafana | Alert rule state và danh sách instances |
| “Đã gửi email” | **Chưa** suy ra từ Firing | Notification history hoặc nhật ký gửi tới contact point |
| “Đã giao thành công” | Contact point/integration ghi nhận nỗ lực gửi thành công | Notification history, log tích hợp; cần thêm bằng chứng bên nhận |
| “Người trực đã đọc/ack” | **Không** được suy từ trạng thái gửi thành công | Hệ thống on-call/IRM hoặc xác nhận của người nhận |

**Cách nhớ:** **màu = cách nhìn**, **state = đánh giá**, **notification = truyền thông điệp**. Cả ba có liên quan nghiệp vụ nhưng không tự động đồng nhất.

## 2. Màu threshold của panel có ý nghĩa gì?

Trong Grafana, **Thresholds** là những mốc giá trị dùng để **tô màu hoặc đánh dấu vùng** trong visualization: Stat có thể đổi màu chữ/nền, Time series có đường/vùng ngưỡng, Gauge có vùng màu, Table có màu cell. Cấu hình này nằm trong **field options/overrides của panel**, không phải điều kiện phát cảnh báo.

### Ví dụ: tỷ lệ HTTP 5xx

Giả sử PromQL trả số thực `0.024` cho checkout, tức **2,4%**. Người thiết kế đặt:

| Thuộc tính | Ví dụ lab | Ý nghĩa |
|---|---|---|
| Field | `error_ratio` | Tỷ lệ lỗi trên tổng requests |
| Unit | **Percent (0.0–1.0)** | `0.024` hiển thị là `2,4%` |
| Threshold mode | **Absolute** | Ngưỡng là giá trị số thực của field |
| Base | Xanh | Vùng thấp hơn ngưỡng đầu |
| Warning | `0.02`, vàng | Từ khoảng 2% |
| Critical | `0.05`, đỏ | Từ khoảng 5% |

Với giá trị:

| error_ratio thực | Hiển thị | Màu dự kiến theo cấu hình |
|---:|---:|---|
| 0.010 | 1,0% | Xanh |
| 0.024 | 2,4% | Vàng |
| 0.065 | 6,5% | Đỏ |
| *null* / No data | Không có số hợp lệ | Cần cấu hình trạng thái không có dữ liệu riêng, **không coi là xanh** |

**Bẫy thường gặp:** Chọn Unit **Percent (0.0–1.0)** nhưng đặt threshold Absolute = `5` sẽ tương ứng với 500%, **không phải 5%**. Nếu muốn báo đỏ ở 5%, mốc phải là `0.05` trên thang dữ liệu 0–1.

### Threshold mode Percentage không phải đơn vị Percent

Grafana có hai loại threshold mode:

- **Absolute:** so trực tiếp với giá trị số, ví dụ `0.05`.
- **Percentage:** giá trị threshold được hiểu tương đối với **Min/Max** của field/display range, **không đồng nghĩa** “5% HTTP 5xx” theo ý nghĩa nghiệp vụ.

Với tỷ lệ lỗi có ngưỡng SLO, thường dùng **Absolute 0.05** và unit **Percent (0.0–1.0)**. Không chọn Percentage mode chỉ vì field biểu diễn phần trăm.

### Thay màu không tạo alert rule

Một panel **Time series** có đường đỏ tại mức 5% không có nghĩa Grafana đã tạo rule. Có thể dashboard chưa có bất kỳ alert rule nào, hoặc rule theo dõi một metric khác. Ngược lại, một alert rule Firing không bắt buộc làm panel đỏ; panel có thể đang dùng màu cố định theo service, hoặc đang lọc sai cluster/time range.

**Không dùng màu đơn độc như trạng thái vận hành:** đặt title, unit, legend, tooltip, ghi chú SLO và dấu hiệu **No data** rõ ràng.

## 3. Từ metric tới điều kiện alert: công thức phải nhất quán

Để học, giả sử Prometheus có counter `http_requests_total` với nhãn `environment`, `cluster`, `service`, `status`. Một query ratio theo từng triển khai:

~~~promql
sum by (environment, cluster, service) (
  rate(
    http_requests_total{
      environment="staging",
      status=~"5.."
    }[5m]
  )
)
/
sum by (environment, cluster, service) (
  rate(
    http_requests_total{
      environment="staging"
    }[5m]
  )
)
~~~

**Metric/labels chỉ là ví dụ**, phải thay bằng tên metric và các nhãn đã xác minh bằng Explore. Query trả tỷ số 0–1 **khi cả tử và mẫu tồn tại, khớp labels và có mẫu số phù hợp**. Nếu không có series 5xx cho một service, phép chia có thể không trả series đó; **không tự mặc định bằng 0%**. Nếu số requests bằng 0, phép chia có thể không tạo giá trị hữu hạn; cần xử lý No Data/NaN theo định nghĩa telemetry.

### Query panel và query alert có thể khác thời gian

Một panel có thể dùng:

~~~promql
rate(http_requests_total[$__rate_interval])
~~~

vì Grafana chọn `$__rate_interval` theo độ rộng panel, time range và scrape interval. Trong **Grafana-managed alert rule**, không được mặc định sao chép dashboard-only macro `$__rate_interval`, dashboard variables hay dashboard time picker vào query của rule. Hãy chọn **cửa sổ tính cố định và có cơ sở**, ví dụ `[5m]`, cùng time range evaluation tương thích.

**Cần ghi lại cùng một định nghĩa KPI**: numerator, denominator, labels, aggregation, cửa sổ 5 phút, đơn vị 0–1 và điều kiện `> 0.05`. Nếu panel dùng 1 phút còn rule dùng 5 phút, các màu đỏ có thể xuất hiện **sớm hơn** alert Firing mà không hề có lỗi.

## 4. Đánh giá rule: RefID, expression và lịch thực thi

Trong Grafana-managed alerting, một rule có **data source queries** và có thể có **server-side expressions** như Math, Reduce hoặc Threshold, tùy cách thiết kế. Alert rule được đánh giá trong **evaluation group** theo một chu kỳ đã cấu hình.

Ví dụ cách chia query rõ ràng:

~~~text
Query A: tỷ lệ HTTP 5xx của từng (environment,cluster,service)
Expression B: Reduce Last từ A nếu query trả time series
Expression C: Threshold B > 0.05 (hoặc điều kiện alert tương ứng)
Evaluation interval: 1 phút
Pending period: 2 phút
Keep firing for: 1 phút (ví dụ)
~~~

Nếu A là **instant vector** hoặc number data thích hợp, có thể không cần Reduce; nếu A trả range series, Reduce giúp tạo một giá trị để đánh giá. Thiết kế thực tế phải theo UI/phiên bản và định nghĩa của data source, không ghép các expressions một cách thừa.

**Hai bẫy:**

1. **Field override của panel** không được alert evaluator sử dụng làm threshold cho rule.
2. **Panel transformations** như Join by field, Add field from calculation hay Organize fields không tự trở thành phép tính trong Grafana-managed alert rule. Rule phải tự chạy query/expressions của chính nó.

Một rule có thể trả **nhiều alert instances**: checkout và payment mỗi service là một instance nếu query giữ nhãn nhận diện. Một instance đang Alerting không buộc tất cả service trong cùng rule đều Alerting.

## 5. Đọc đúng Alert instance state, Alert rule state và Health

Grafana phân biệt:

- **Alert instance state:** trạng thái của *một* thực thể theo bộ labels.
- **Alert rule state:** trạng thái tổng quát của rule, được tổng hợp từ các instances.
- **Alert rule health:** kết quả đánh giá có gặp lỗi hoặc không có dữ liệu không.

### Các trạng thái của alert instance

| State | Ý nghĩa | Có thể kết luận đã gửi notification? |
|---|---|---|
| **Normal** | Không có điều kiện cảnh báo đang thỏa theo evaluation | **Không**; nếu vừa chuyển từ firing có thể có notification Resolved |
| **Pending** | Điều kiện đã khớp nhưng chưa qua pending period | **Không**; chưa chuyển Alerting |
| **Alerting** | Điều kiện vượt ngưỡng đủ thời gian | **Không chắc**; chỉ mới đủ điều kiện được định tuyến gửi |
| **Recovering** | Điều kiện không còn vượt ngưỡng nhưng còn trong `Keep firing for` | **Không chắc**; chưa kết thúc hẳn vòng đời |
| **No Data** | Query không trả điểm dữ liệu hoặc toàn null sau điều kiện kiểm soát thích hợp | **Không tự hiểu là khỏe**; chính sách có thể sinh cảnh báo riêng |
| **Error** | Đánh giá query thất bại hoặc timeout | **Không tự hiểu là khỏe**; có chính sách xử lý riêng |

Theo tài liệu Grafana, No Data và Error là trạng thái đặc biệt của **Grafana-managed alert rules** và có thể được cấu hình cách xử lý. Mặc định có thể tạo các alert riêng kiểu `DatasourceNoData` hoặc `DatasourceError`; hành vi phụ thuộc cài đặt Rule.

### Rule state và rule health không đồng nghĩa

| Mức quan sát | Giá trị thường gặp | Ý nghĩa |
|---|---|---|
| **Alert rule state** | Normal, Pending, **Firing** | Tổng hợp liệu có instance Pending/Alerting |
| **Alert instance state** | Normal, Pending, **Alerting**, Recovering, No Data, Error | Chi tiết một bộ labels |
| **Rule health** | Ok, No Data, Error, trạng thái KeepLast tùy cấu hình | Chất lượng/điều kiện đánh giá nguồn |

Một rule hiện chữ **Firing** thường có ít nhất một instance ở **Alerting**, nhưng đó **không phải bảng ghi “notification delivered”**. Một rule có nhiều instances cũng có thể có health/status khác nhau giữa các nguồn/tập nhãn.

### Ví dụ nhiều instances

~~~text
Rule: High5xxRatio
  checkout / stg-a → Alerting
  payment  / stg-a → Normal
  inventory/ stg-b → No Data
~~~

Khi đọc tiêu đề rule, phải mở **Alert instances** hoặc trang chi tiết để biết **service nào** đang gặp vấn đề. Không diễn giải rule Firing là mọi service đều lỗi.

## 6. Pending và Recovering tạo độ trễ có chủ đích

Hai tham số của rule thường dễ bị bỏ qua:

- **Pending period:** điều kiện phải liên tục được đánh giá là đúng đủ lâu trước khi Alerting.
- **Keep firing for:** sau khi điều kiện hết vi phạm, giữ instance ở Recovering một thời gian để tránh cảnh báo bật/tắt liên tục.

~~~mermaid
flowchart LR
    N["Normal"] -->|"Điều kiện bắt đầu khớp"| P["Pending"]
    P -->|"Đủ pending period"| A["Alerting"]
    P -->|"Điều kiện hết khớp sớm"| N
    A -->|"Điều kiện hết khớp"| R["Recovering"]
    R -->|"Hết keep firing for"| N
    R -->|"Vi phạm trở lại"| A
~~~

### Dòng thời gian minh họa

Giả sử rule được evaluate **mỗi 30 giây**, **Pending = 90 giây**, **Keep firing for = 60 giây**. Các mốc sau chỉ là mô phỏng, không phải lịch sử của một hệ thật:

| Thời điểm | Điều kiện HTTP 5xx > 5% | Instance state | Diễn giải |
|---|---|---|---|
| 10:00:00 | Không | Normal | Không có vi phạm |
| 10:00:30 | Có, lần đầu | Pending | Bộ đếm pending bắt đầu |
| 10:01:00 | Có | Pending | Mới 30 giây |
| 10:01:30 | Có | Pending | Mới 60 giây |
| 10:02:00 | Có | **Alerting** | Đủ 90 giây, đủ điều kiện định tuyến |
| 10:02:30 | Không | **Recovering** | Bắt đầu keep firing for |
| 10:03:00 | Không | Recovering | Chưa đủ 60 giây |
| 10:03:30 | Không | **Normal / Resolved** | Có thể phát sinh thông báo resolved theo policy |

Mốc Alerting ở 10:02:00 **không có nghĩa email đã đến lúc 10:02:00**. Việc gửi còn phụ thuộc nhóm thông báo, `group wait`, suppression và tích hợp nhận.

Nếu tình trạng vi phạm trở lại trong khi Recovering, instance có thể quay về Alerting **không tạo một vòng notification mới ngay** nếu quy tắc giữ trạng thái và grouping không yêu cầu. Không xem biến động màu của panel như bản sao chính xác của state machine.

## 7. Notification routing: vì sao Alerting không đồng nghĩa “đã gửi”?

Grafana Alerting có thể định tuyến notification **trực tiếp tới contact point** được gắn ở alert rule, hoặc qua **notification policy tree** có label matchers. Đối với policy tree, nhãn như `team=checkout`, `severity=critical` hoặc `environment=staging` quyết định thông báo đi tới đâu.

~~~mermaid
flowchart TD
    A["Alert instance → Alerting"] --> B{"Routing cách nào?"}
    B -->|"Trực tiếp"| C["Contact point của rule"]
    B -->|"Notification policies"| P["Match labels, group alerts, apply timings"]
    P --> M{"Silence / mute / active interval / suppression?"}
    M -->|"Có"| S["Không tạo notification trong khoảng áp dụng"]
    M -->|"Không"| C
    C --> R{"Gửi qua integration"}
    R -->|"Success ở phía gửi"| H["Notification history: success"]
    R -->|"Failed / retry"| F["Notification history: failure và error details"]
~~~

**Contact point** chứa cấu hình email, Slack, Teams, webhook, PagerDuty/Grafana IRM hoặc loại tích hợp khác. **Notification policy** quyết định chọn contact point nào, nhóm thông báo ra sao và khi nào gửi; không phải nơi đổi màu threshold của Time series.

### Thông báo được gom nhóm

Một group có thể chứa **nhiều alert instances**, nên người trực nhận **một notification gồm nhiều services**, chứ không phải một email cho từng đường đỏ. Ngược lại, một instance liên tục Alerting không đồng nghĩa nhận email **mỗi lần evaluation**.

### Ba bộ hẹn giờ của notification policy

| Bộ hẹn giờ | Ý nghĩa | Ví dụ mặc định thường gặp trong Grafana |
|---|---|---|
| **Group wait** | Đợi trước notification đầu tiên của một nhóm | 30 giây |
| **Group interval** | Khoảng trước khi thông báo những thay đổi trong nhóm | 5 phút |
| **Repeat interval** | Nhắc lại khi một nhóm không thay đổi và vẫn có firing alerts | 4 giờ |

Các giá trị trên là **mặc định được tài liệu Grafana mô tả cho notification policy**, không phải SLA thời gian gửi được bảo đảm. Quy tắc thực tế có thể bị chỉnh; check đúng Alertmanager, policy, phiên bản và đồng hồ hệ thống.

### Ví dụ group wait

Instance checkout chuyển **Alerting lúc 10:02:00**, group wait là 30 giây. Một **nỗ lực gửi đầu tiên có thể được lên lịch quanh 10:02:30**, nếu không bị mutes/silences/routing khác. Nếu checkout **Resolved trước khi group wait kết thúc**, có trường hợp **không có notification firing nào được gửi**, dù state history vẫn cho thấy instance từng Alerting.

**Kết luận:** khoảng trễ giữa đỏ panel, Alerting state và notification là **một phần thiết kế**, không tự là “Grafana quên gửi”.

## 8. Silence, mute timing, active interval và pause evaluation

Các cơ chế này tác động khác nhau:

| Cơ chế | Cảnh báo còn được evaluate? | Tạo notification? | Mục đích |
|---|---|---|---|
| **Silence** | **Có** | Bị chặn cho alerts khớp labels trong thời gian đặt | Bảo trì/sự cố đã có người xử lý |
| **Mute timing** | **Có** | Bị chặn theo lịch lặp của policy | Khung giờ bảo trì định kỳ |
| **Active time interval** | **Có** | Chỉ cho gửi trong các giờ chủ động; ngoài thời gian bị chặn | Chọn lịch nhận |
| **Pause evaluation** của rule | **Không** khi rule bị pause | Không có đánh giá mới theo lịch bình thường | Tạm ngừng chính rule |
| **Panel threshold đổi màu** | Không liên quan | Không tự ảnh hưởng | Chỉ sửa hiển thị |

Silences và mute timings **không xóa state history**. Instance có thể vẫn Alerting và xuất hiện trong Grafana, nhưng thông báo **bị suppress có chủ đích**. Một silence thường là **khoảng thời gian một lần** kèm label matchers; mute timing là khoảng có thể lặp. Active interval có cách chặn ngược lại. **Silence/mute không đồng nghĩa resolved.**

### Khi không thấy notification

Đừng chỉ đi tìm lỗi ở SMTP/Slack. Kiểm tra lần lượt:

1. Instance có thực sự đến Alerting không?
2. Alert rule đang active hay bị paused?
3. Route dùng **đúng Alertmanager** không?
4. Label matchers có đưa instance tới notification policy mong muốn không?
5. Group wait/group interval có còn đang chờ không?
6. Có silence/mute/active interval hoặc inhibition nào chặn không?
7. Contact point có tích hợp và cấu hình hợp lệ không?
8. Có notification attempt trong history không? Thành công, thất bại hay không có entry?

Nếu hệ thống dùng **external Alertmanager** hoặc Prometheus/Mimir-managed rules, đường kiểm tra notification có thể ở hệ quản lý đó chứ không chỉ trong lịch sử Grafana-managed rules.

## 9. Thông báo “đã gửi” có những mức xác nhận khác nhau

Đây là ranh giới dễ hiểu sai nhất:

| Cấp bằng chứng | Điều được chứng minh | Chưa chứng minh |
|---|---|---|
| **Alert instance = Alerting** | Evaluator xác định vi phạm | Notification đã được tạo |
| **Matched policy/contact point** | Đã có đường định tuyến theo cấu hình | Nỗ lực gửi đã bắt đầu |
| **Active notifications / pending group** | Có nhóm đang chờ gửi theo policy | Contact point đã được gọi |
| **Notification history: attempt** | Hệ thống đã thử gửi một notification tới integration | Integration đã nhận thành công |
| **Delivery outcome: Success** | Grafana/Alertmanager ghi nhận gửi thành công theo phản hồi integration | Email đã vào inbox, Slack user đã thấy, người trực đã đọc |
| **Delivery outcome: Failed** | Nỗ lực gặp lỗi được ghi nhận | Lỗi đã được sửa hoặc sẽ tự khôi phục |
| **Acknowledged trong IRM/on-call** | Người hoặc hệ thống nhận đã xác nhận theo workflow | Sự cố đã được xử lý xong |

Đừng viết “người trực đã nhận cảnh báo” chỉ vì Grafana cho biết **notification attempt Success**. Với email, còn có bộ lọc spam và hàng đợi mail server; với Slack/webhook, API nhận thành công không đồng nghĩa một cá nhân đang có mặt để xử lý.

### Resolved notification khác Firing notification

Khi instance chuyển từ Alerting/Recovering về **Normal (Resolved)**, Grafana có thể tạo **resolved notification**. Một contact point có thể cấu hình không gửi resolved messages; chính sách grouping/timing cũng ảnh hưởng thời điểm. History có thể chứa cả **Firing** và **Resolved**, kể cả khi alert hiện đã Normal.

**Một notification success trước đó không chứng minh alert đang firing lúc này**; phải xem thời điểm, loại Firing/Resolved và instance state hiện tại.

## 10. Kiểm tra state history và notification history ở đâu?

Với Grafana-managed alerting trong giao diện gần đây:

### Alert rule và instance state

1. Vào **Alerts & IRM → Alerting → Alert rules** (tên điều hướng có thể khác theo phiên bản).
2. Tìm rule theo tên/nhãn rồi mở **Details**.
3. Xem **rule state**, **health**, **alert instances**, query, evaluation interval, pending và keep firing for.
4. Mở **State history** hoặc lịch sử sự kiện; đối chiếu các mốc Normal → Pending → Alerting → Recovering → Normal.

### Notification history

1. Vào **Alerts & IRM → Alerting → History**.
2. Mở tab **Notifications** (nếu môi trường hỗ trợ và có dữ liệu history).
3. Lọc theo **time range, status Firing/Resolved, contact point, delivery outcome và labels**.
4. Mở một bản ghi để xem group labels, những alert instances nằm trong nhóm, kết quả gửi và thông báo lỗi nếu có.
5. Đối chiếu thời gian attempt với state history, policy timers và silences.

**Lưu ý triển khai:** Grafana Cloud có quản lý notification history phù hợp. Với **Grafana OSS/Enterprise**, tài liệu hiện hành yêu cầu cấu hình ghi **notification history vào Loki** (ví dụ phần `[unified_alerting.notification_history]`) để sử dụng trang này. Khi tab History không hiện, không thể khẳng định “chưa từng gửi notification”; cần kiểm tra **khả năng ghi history, quyền và logs của Alertmanager/contact point**.

### Đối chiếu ba thời điểm

~~~text
10:00:30  Panel 5xx ratio chuyển đỏ (query/dashboard)
10:02:00  Alert instance chuyển Alerting (state history)
10:02:31  Contact point nhận nỗ lực gửi (notification history)
~~~

Đây là **dòng thời gian giả lập**. Sự lệch thời điểm có thể do cửa sổ rate, evaluation interval, pending, group wait, độ trễ data source hoặc đồng hồ; không quy kết lỗi gửi trước khi kiểm tra các yếu tố đó.

## 11. Chú thích (annotations) trên biểu đồ không phải thông báo

Trong Grafana có hai khái niệm dùng từ **annotation**:

1. **Dashboard annotations:** dấu mốc/sự kiện hiển thị trên biểu đồ để giải thích triển khai, sự cố hoặc alert state history.
2. **Alert rule annotations:** metadata như `summary`, `description`, `runbook_url` được gắn vào một alert để giúp người nhận hiểu sự cố.

Chúng có liên quan nhưng **không phải notification**.

### Dashboard annotations

Một người vận hành có thể thêm annotation `Deploy checkout v2.4` tại 10:02, hoặc bật annotation query lấy sự kiện liên quan. Tài liệu Grafana mô tả **built-in annotation query** sử dụng data source đặc biệt `-- Grafana --`, có thể hiển thị các annotations gốc từ dashboard và **alert state history annotations** khi được cấu hình/hỗ trợ.

**Dấu mốc trên Time series không chứng minh đã gửi message.** Nó có thể do người dùng thêm tay, query từ nguồn logs, hoặc tự động sinh từ alert state history. Phải kiểm tra **nguồn annotation, tags, timestamp và tác giả/cơ chế tạo**.

### Alert rule annotations

Ví dụ metadata để hỗ trợ triage:

~~~yaml
summary: "HTTP 5xx ratio vượt 5% cho checkout"
description: "Kiểm tra traffic, lỗi theo route và logs trong cùng time range."
runbook_url: "https://example.invalid/runbooks/checkout-5xx"
~~~

Đây là **minh họa nội dung** chứ không phải cấu hình alert rule YAML hoàn chỉnh; URL dùng tên miền không hoạt động có chủ đích. `summary`/`description` được đưa vào thông điệp nếu template sử dụng chúng. Thay đổi annotation text **không đồng nghĩa sửa threshold, state hoặc đảm bảo một notification đã được gửi**.

### Tác dụng tốt nhất của annotations

Khi phân tích incident, xếp **mốc deploy**, **mốc vi phạm ngưỡng**, **mốc rule Alerting** và **mốc notification attempt** trên cùng một timeline. Các mốc đó có thể khác nhau và cần nhãn riêng để tránh nhầm một dấu đỏ trên đồ thị với một tin nhắn gửi đi.

## 12. Ví dụ điển hình: panel đỏ nhưng rule vẫn Normal

Giả sử dashboard và rule không cùng cửa sổ:

| Thành phần | Cấu hình |
|---|---|
| Time series panel | `rate(http_requests_total[1m])`, threshold đỏ khi error_ratio > 0.05 |
| Alert rule | Cùng công thức nhưng cửa sổ 5 phút, pending 2 phút |
| Tình huống | Một đợt 5xx tăng lên 12% trong 30 giây rồi giảm về bình thường |

**Có thể xảy ra:** Panel vẽ một điểm đỏ hoặc một vùng lỗi rõ; alert rule 5 phút không vượt 5%, hoặc chỉ Pending chưa đủ thời gian rồi trở lại Normal. **Không có notification là hành vi hợp lệ**, không tự đồng nghĩa mất cảnh báo.

### Quy trình chứng minh

1. Đối chiếu queries đã nội suy, time range và metric labels.
2. Kiểm tra **giá trị raw** ở panel, không chỉ màu.
3. Xem rule query 5 phút và condition, cùng evaluation timestamps.
4. Xem state history; nếu instance chưa từng Alerting, không chờ notification Firing.
5. Nếu vấn đề là mất những spike ngắn quan trọng, review **định nghĩa SLO/alert policy** với nhóm vận hành; không rút pending chỉ để panel đỏ và alert đồng bộ về mặt hình ảnh.

**Thông điệp:** Màu có thể nhạy hơn rule vì thiết kế khác; đó là một quyết định cần công khai chứ không nhất thiết là lỗi.

## 13. Ví dụ ngược: rule Firing nhưng panel vẫn xanh

Các nguyên nhân thường gặp:

| Dấu hiệu | Lý do khả dĩ | Kiểm tra |
|---|---|---|
| Rule Firing cho `production` nhưng dashboard chọn `staging` | Khác environment | Xem labels instance và variable hiện tại |
| Rule còn Recovering, panel đã dưới ngưỡng | Keep firing for | Xem state transition và khoảng keep firing |
| Dashboard hiển thị range 1h đã aggregate | Panel làm mượt/giảm resolution | So query step, time range, raw values |
| Panel override màu cố định cho `checkout` | Không dùng threshold color | Xem field overrides, palette, threshold config |
| Rule dùng 5m, panel dùng 15m hoặc ngược lại | Khác phép tính | So cửa sổ rate/aggregation |
| Rule alert cho một instance/cluster khác | Nhãn không trùng | Xem label set của từng instance |
| Panel đang No data nhưng mapping thành xanh | Sai value mapping/fallback | Phân biệt missing telemetry với 0 |

**Không nên sửa màu panel để “khớp” một cảnh báo chưa hiểu rõ.** Trước hết chứng minh cùng scope, cùng metric, cùng time range và cùng cách giảm/tổng hợp dữ liệu.

## 14. No Data và Error: trạng thái riêng, không phải màu xanh

### Bốn tình huống nguồn khác nhau

| Dữ liệu | Ý nghĩa | Hành vi phải thiết kế |
|---|---|---|
| `error_ratio = 0` thật | Không có lỗi theo metric tại mẫu đó | Có thể là xanh nếu query hợp lệ |
| **No Data** | Query không trả series/điểm hoặc all null | Xác minh scrape/labels/retention và chính sách No Data |
| **Error** | Query timeout, permission denied, lỗi kết nối/parser | Phải theo dõi health và chính sách Error |
| **Stale** | Dữ liệu cũ, query vẫn hiển thị điểm gần nhất | Kiểm tra freshness và time range |

Trong Grafana-managed rule, hành vi No Data/Error **có thể được cấu hình** như gửi cảnh báo riêng, coi là Alerting, Normal hoặc giữ trạng thái gần nhất theo chính sách. Không nên đặt mặc định **No Data → Normal** để dashboard luôn xanh nếu mất telemetry là rủi ro vận hành.

### Ví dụ thực hành sai

~~~promql
sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

Nếu numerator không có series, query có thể **không trả số**. Một số người thêm fallback trả 0 mà không xác minh liệu “không thấy lỗi” hay “không thấy telemetry”. Kết quả là panel xanh và rule không cảnh báo trong khi source đang hỏng.

**Cách xử lý tốt hơn:** Quy định rõ dữ liệu vắng nghĩa là gì, kiểm tra metric total và target up/ingest health, rồi xây query/alert condition cho từng tình huống. Đừng tự coi mọi thiếu dữ liệu là “zero errors”.

## 15. Kiểm thử Contact point: “Test” không phải bài kiểm tra end-to-end

Grafana có hành động **Test** cho một số contact points (đặc biệt khi dùng Grafana Alertmanager). Nó gửi **test notification** với nội dung mẫu hoặc custom labels/annotations. Đây là công cụ kiểm tra endpoint/integration.

### Test contact point kiểm chứng được gì?

| Điều được thử | Được chứng minh? |
|---|---|
| Grafana có thể gửi thông điệp thử tới integration | **Có thể xác minh** qua kết quả test và phản hồi |
| Credentials/URL/API endpoint của contact point hợp lệ tại thời điểm thử | **Có thể xác minh** ở mức độ integration phản hồi |
| Alert rule query/threshold có đúng | **Không** |
| Pending period và condition có hoạt động | **Không** |
| Notification policy có match đúng labels thật | **Không mặc định**; test thường bỏ qua toàn bộ đường production |
| Silence/group wait/repeat interval có tác động đúng | **Không mặc định** |
| Người trực đã xem hoặc ack message | **Không** |

### Test end-to-end phải gồm các bước khác

1. Tạo **rule lab riêng**, dùng một metric lab và một contact point thử nghiệm được phép nhận thông báo.
2. Cấu hình threshold, evaluation interval và pending period.
3. Quan sát trạng thái Normal → Pending → Alerting trong **Alert rules**.
4. Xem routing/notification policy match labels của instance.
5. Chờ group wait theo cấu hình và kiểm tra **Notification history**.
6. Kiểm tra contact point nhận test thật, sau đó **Resolved** khi điều kiện hồi phục.
7. Xóa/tắt cấu hình lab hoặc giữ lại theo quy trình, tránh tạo cảnh báo rác cho đội trực production.

**Không giả lập sự cố production hoặc bắn hàng loạt tin nhắn tới kênh thật** chỉ để làm bài. Dùng môi trường thử nghiệm và người nhận được cho phép.

## 16. Khi không thấy notification: quy trình chẩn đoán theo lớp

Giả sử người dùng báo: “Panel đỏ và trang Alerting cũng ghi Firing, nhưng tôi không nhận được Slack.”

### Bước 1 — Xác nhận panel

Ghi dashboard/panel UID, data source, time range, service labels, unit và threshold. Một panel đỏ ở production không đủ chứng minh rule đang Firing cho production.

### Bước 2 — Xác nhận alert instance

Mở rule details; ghi instance labels `service`, `cluster`, `environment`, thời điểm chuyển Alerting, Health, Pending và Keep firing for. Nếu instance thực sự Pending thì chưa nên trông đợi notification Firing.

### Bước 3 — Xác nhận Alertmanager

Kiểm tra rule dùng Grafana Alertmanager hay external Alertmanager; policy/contact points/silences của **Alertmanager khác nhau không dùng chung**. Tìm đúng UI/log tương ứng.

### Bước 4 — Xác nhận routing

Đọc labels `team`, `severity`, `environment`. Xem policy matchers có trùng các labels thật không; kiểm tra đường **direct contact point** nếu rule dùng hình thức này.

### Bước 5 — Xác nhận thời gian và suppression

Đọc `group wait`, `group interval`, `repeat interval`, silence, mute timing, active time interval và inhibition. Nếu rule vừa firing trong vài giây và group wait 30s, chưa có attempt là hợp lý.

### Bước 6 — Xác nhận contact point

Kiểm tra integration, kênh/địa chỉ nhận, credential/cấu hình endpoint (không in secrets), webhook status, rate limit, log lỗi. Đảm bảo contact point **đang được route tới**, chứ không chỉ đã tồn tại trong danh sách.

### Bước 7 — Xác nhận history

Trong Notification history nếu được cấu hình, tìm theo labels/contact point/time. Nếu có **Failed**, mở error details. Nếu có **Success**, xem log bên nhận và đường xử lý inbox/Slack/IRM. Nếu **không có entry**, quay lại bước state/routing/timing hoặc kiểm tra việc ghi history có bật không.

### Bước 8 — Viết kết luận có bằng chứng

Ví dụ kết luận tốt:

> “Instance `checkout/stg-a` chuyển Alerting lúc 10:02; policy `team=commerce` có group wait 30 giây; notification history ghi một attempt lúc 10:02:31 và lỗi 429 từ integration. Đây là lỗi gửi, không phải lỗi đánh giá ngưỡng.”

Không viết “Grafana không gửi vì panel đỏ” hay “Slack chặn” nếu chưa có log/error/route để chứng minh.

## 17. Ma trận kịch bản kiểm thử ba lớp

| ID | Hiện tượng | Panel color | Instance state | Notification dự kiến |
|---|---|---|---|---|
| S01 | Ratio 1%, mọi thứ bình thường | Xanh | Normal | Không có Firing mới |
| S02 | Ratio 3%, chỉ vượt ngưỡng cảnh báo vàng của panel | Vàng | Normal nếu rule đặt >5% | Không có Firing mới |
| S03 | Ratio 8% mới một lần evaluation | Đỏ | Pending | Chưa gửi Firing |
| S04 | Ratio 8% liên tục đủ pending period | Đỏ | Alerting | Được đưa vào routing, **chưa chắc đã gửi** |
| S05 | Alerting mới 10 giây, group wait 30 giây | Đỏ | Alerting | Có thể đang chờ |
| S06 | Alerting nhưng có silence khớp | Đỏ hoặc tùy panel | Alerting | Bị suppress |
| S07 | Alerting nhưng contact point trả HTTP 429 | Đỏ hoặc tùy panel | Alerting | Attempt **Failed** |
| S08 | Alerting, notification history Success | Đỏ hoặc tùy panel | Alerting | Integration nhận/ack thành công theo cơ chế gửi, **chưa chứng minh người đã đọc** |
| S09 | Ratio giảm dưới 5%, `Keep firing for` chưa hết | Xanh/vàng | Recovering | Chưa nhất thiết có Resolved |
| S10 | Hết Keep firing for | Xanh/vàng | Normal / Resolved | Có thể gửi Resolved theo policy |
| S11 | Panel không có dữ liệu | No data | No Data/giữ trạng thái/tùy cấu hình rule | Theo No Data policy |
| S12 | Prometheus query timeout | Có thể panel Error/No data | Error/giữ trạng thái/tùy rule | Theo Error policy |
| S13 | Panel mở staging, rule firing production | Xanh | Alerting ở instance production | Notification có thể đã gửi cho production |
| S14 | Rule có nhiều instances, chỉ checkout lỗi | Tùy service được chọn | Một instance Alerting, các instance khác Normal | Routing có thể gom nhiều alerts |
| S15 | Contact point test gửi thành công, rule chưa Alerting | Tùy panel | Normal/Pending | Không chứng minh rule end-to-end |
| S16 | Có annotation “Deploy checkout” trên chart | Tùy metric | Không xác định chỉ từ annotation | Không suy ra có notification |

**Không dùng bảng như quy tắc tuyệt đối về màu:** cột màu dựa trên **cấu hình threshold minh họa** và query trùng scope. Nếu panel dùng palette cố định, màu thực có thể không giống; điều cần kiểm chứng là raw value và policy.

## 18. Bài thực hành: từ một vùng đỏ tới bằng chứng gửi thành công

**Bối cảnh lab:** Grafana kết nối Prometheus; nếu có Loki/Tempo, dùng chúng để tìm nguyên nhân 5xx. Người học cần chứng minh ba lớp khác nhau trên một dashboard `Checkout incident lab` mà không gửi vào kênh production.

### Phần A — Tạo panel có màu đúng

1. Trong **Explore**, xác minh metric counter thật có đủ labels cho service và status; nếu không có `http_requests_total`, dùng metric tương đương có ý nghĩa.
2. Tạo **Stat** `HTTP 5xx ratio`, query trả ratio 0–1 theo phạm vi lab.
3. Đặt unit **Percent (0.0–1.0)**.
4. Đặt Threshold mode **Absolute**, warning `0.02` (vàng), critical `0.05` (đỏ), Base (xanh).
5. Thử một series ratio nhỏ hơn 2%, giữa 2–5% và cao hơn 5% bằng dữ liệu lab đã kiểm chứng; ghi raw values và màu.
6. Thử No data/null; ghi cách panel hiển thị và bảo đảm không tự diễn giải thành 0%.

### Phần B — Tạo rule riêng

7. Tạo một **Grafana-managed alert rule** trong folder lab được phép; đặt nhãn `team=training` và `environment=staging`.
8. Dùng query/Reduce/Threshold hợp lệ để nhận `error_ratio`, điều kiện `>0.05`.
9. Đặt evaluation interval (ví dụ 30 giây hoặc 1 phút), pending period (ví dụ 90 giây) và keep firing for nếu cần.
10. Cấu hình **No Data/Error** theo yêu cầu lab, không để thiếu dữ liệu tự trở thành healthy vô điều kiện.
11. Kiểm tra rule đã tạo các instances theo đúng labels; nếu không có dữ liệu vượt ngưỡng, không ép thay đổi traffic production.
12. Dùng dữ liệu lab/metric test được cấp phép để tạo một khoảng vượt ngưỡng đủ lâu, rồi quan sát **Normal → Pending → Alerting**.
13. Giảm giá trị về mức bình thường và quan sát Recovering/Resolved nếu đã cấu hình.

### Phần C — Kiểm thử notification routing

14. Tạo **contact point thử nghiệm** an toàn, ví dụ email/kênh webhook lab được người nhận đồng ý.
15. Nếu Grafana Alertmanager hỗ trợ, thử **Test contact point** và ghi kết quả như một bài kiểm tra integration riêng.
16. Cấu hình direct contact point hoặc notification policy route dành riêng cho nhãn `team=training`; bảo đảm không match nhãn production.
17. Đặt/ghi group wait và các timing options; thực hiện thử end-to-end khi rule lab Alerting.
18. Đối chiếu thời điểm instance Alerting với **Notification history**. Nếu history không có, kiểm tra feature/permissions và logs thay thế.
19. Kiểm tra **một notification Firing** và, nếu được cấu hình, **một notification Resolved**.
20. Chỉ đánh dấu “đã nhận” khi có bằng chứng từ phía integration/recipient; History Success một mình không tương đương con người đã đọc.

### Phần D — Thử suppression và failure có kiểm soát

21. Đặt silence theo nhãn `team=training` trong thời gian ngắn, ghi instances vẫn được evaluate nhưng không tạo notification.
22. Gỡ silence sau thử nghiệm, tránh để cấu hình lab chặn các rule khác.
23. Thử một tình huống gửi lỗi bằng **contact point lab giả lập** nếu môi trường cho phép, không dùng endpoint production. Ghi attempt Failed và error details.
24. Kiểm tra trường hợp Alerting **ngắn hơn group wait**; giải thích vì sao có thể không có notification Firing.
25. Kết thúc bằng việc dừng rule lab/contact point thử theo quy trình và xác nhận không còn gửi thông báo ngoài ý muốn.

### Phần E — Gắn annotations và điều tra

26. Thêm một dashboard annotation `Lab deploy/incident marker` tại mốc thử nghiệm.
27. Nếu có state history annotations, đối chiếu các mốc với state history thật; không suy ra thời điểm gửi notification từ mốc annotation.
28. Với Loki, truy vấn logs của service theo đúng environment/cluster và thời gian có 5xx; với Tempo, chỉ mở trace khi có trace ID hợp lệ và dữ liệu được lưu.
29. Thêm một Data link hoặc dashboard link từ panel tỷ lệ lỗi tới trang điều tra, giữ đúng scope/time range.
30. Ghi kết luận rõ nguyên nhân, trạng thái rule và delivery outcome, phân biệt kết quả thật với cấu hình đã đặt.

### Bằng chứng phải nộp

| Thành phần | Bằng chứng PASS |
|---|---|
| Panel threshold | Raw ratio, Unit, Threshold mode/values, màu ở các mức |
| Rule evaluation | Query/Expressions, nhãn instances, Pending/Keep firing for |
| State history | Timestamp Normal/Pending/Alerting/Recovering/Resolved khi có |
| Notification routing | Alertmanager, policy matchers, contact point, group timers |
| Delivery | Notification history attempt, status Success/Failed và thời gian |
| Test contact point | Có bằng chứng integration hoạt động nhưng không nhầm với rule E2E |
| Suppression | Silence/mute ngăn notification nhưng không dừng evaluation |
| No Data/Error | Không tự hiểu là 0/healthy; có chính sách xử lý |
| Annotations | Phân biệt dấu mốc trên chart và metadata của alert |
| Observability | Logs/trace correlation có thời gian, labels và quyền đúng nếu có |
| An toàn lab | Không gửi production, không làm rò secrets hoặc gây spam |

## 19. Tình huống chẩn đoán thực tế và lời giải

### Tình huống A — Panel đỏ nhưng không có alert rule

**Hiện tượng:** Time series tô đỏ khi p95 latency vượt ngưỡng. Trang Alert rules không có rule tương ứng.

**Kết luận:** Đây là **màu threshold của visualization**, không phải một alert đang chờ gửi. Nếu muốn notification, phải thiết kế alert rule độc lập, với metric, condition, evaluation, labels, No Data/Error policy và contact point.

### Tình huống B — Rule Firing 2 phút nhưng không có email

**Kiểm tra:** Notification policy có group wait 30 giây và silence đang hoạt động cho `team=commerce`.

**Kết luận:** Rule vẫn đánh giá bình thường, nhưng **silence suppress notifications**; không được sửa threshold của panel để chữa vấn đề này. Gỡ hoặc điều chỉnh silence theo quy trình được phép.

### Tình huống C — Slack thông báo đã gửi nhưng người trực không thấy

**Bằng chứng:** Notification history Success, contact point Slack phù hợp nhưng không có xác nhận phía người nhận.

**Kết luận:** Grafana đã ghi nhận **gửi thành công tới integration**, chưa chứng minh Slack hiển thị tới đúng kênh/người hoặc có ai ack. Kiểm tra routing downstream, channel, quyền, bộ lọc và workflow on-call.

### Tình huống D — Nhận email Resolved nhưng dashboard vẫn có vùng đỏ

**Giải thích có thể:** Dashboard time range 24 giờ còn hiển thị **các điểm đỏ trong lịch sử**, trong khi rule hiện đã Normal/Resolved; hoặc query panel khác cửa sổ/aggregation. Xem mốc thời gian hiện tại và rule state thay vì suy màu lịch sử là cảnh báo đang Firing.

### Tình huống E — Biểu đồ không có dữ liệu nhưng không ai được cảnh báo

**Kiểm tra:** Query của rule có No Data policy đặt `Normal`, trong khi Prometheus target đang không scrape. Đây có thể là **khoảng trống phát hiện lỗi giám sát**. Cần review rule health/No Data handling và bổ sung cảnh báo về ingest/target `up` phù hợp, không che null bằng màu xanh.

### Tình huống F — Contact point Test PASS, rule thật không gửi

**Giải thích:** Test chứng minh endpoint có thể nhận thông điệp thử; rule có thể chưa Alerting, policy label match sai hoặc có silence. Kiểm tra **state history → routing → notification history** để tìm đúng mắt xích.

## 20. Troubleshooting: bảng tra nhanh

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/sửa |
|---|---|---|
| Panel đỏ, Alert rules không Firing | Panel threshold khác rule condition; pending hoặc rule chưa tồn tại | So raw value, window, rule config |
| Panel xanh, rule Firing | Khác environment/cluster/step/window, color override, Recovering | Đối chiếu labels và data source |
| Ratio `0.06` nhưng panel không đỏ ở 5% | Threshold Absolute đặt `5` thay vì `0.05` | Sửa unit/threshold đúng thang 0–1 |
| Màu đỏ nghĩa là “warning” ở một panel | Field overrides tùy chỉnh màu | Đọc threshold bands, không đoán màu |
| Rule còn Pending | Chưa qua pending period | Kiểm tra evaluation interval và thời điểm đầu tiên vi phạm |
| Rule đã Alerting nhưng chưa gửi | Group wait, policy, silence/mute, contact point | Tìm Active notifications, policy và history |
| Rule Firing nhưng notification history rỗng | History chưa bật/thiếu Loki/permission hoặc chưa có attempt | Xác minh cấu hình history và delivery logs |
| Notification history Failed | Endpoint lỗi, credential/rate limit/network | Mở error details, kiểm tra contact point |
| Notification history Success nhưng người không đọc | Thông báo đến integration chưa chắc đến/được ack | Kiểm tra downstream/IRM/inbox |
| Nhận một email chứa nhiều services | Notification grouping | Xem Group by và group labels |
| Không được nhắc lại sau mỗi evaluation | Repeat interval không phải evaluation interval | Xem repeat/group interval |
| Alert chấm dứt nhưng chưa Resolved | Keep firing for/Recovering | Xem lifecycle và thời gian |
| Không nhận resolved message | Contact point/policy không gửi resolved hoặc suppression | Kiểm tra cấu hình và history |
| No Data bị hiểu thành healthy | Rule No Data policy Normal, value mappings che trạng thái | Review policy và telemetry freshness |
| Query timeout gây Error | Backend chậm, network/quyền | Kiểm tra rule health, datasource logs |
| Silence xong rule vẫn Firing | Silence chỉ suppress notifications | Đúng cơ chế; không nhầm với pause |
| Rule paused không cập nhật state | Đã tắt evaluation | Kiểm tra pause config, không coi là resolved |
| Có annotation đỏ trên Time series nhưng không có email | Annotation không phải notification | Xem nguồn annotation và history |
| Sau thay đổi dashboard alert vẫn như cũ | Rule và panel config độc lập | Review cả rule/queries và panel |
| Không tìm thấy contact point đúng | Sai Alertmanager hoặc policy match | Chọn đúng manager, xem direct/policy routing |
| Logs/Tempo trống trong khoảng alert | Nhãn/time range/retention/sampling khác | Mở Explore và kiểm tra data links |

## 21. Câu hỏi tự đánh giá

1. Panel `error_ratio=0.06` màu đỏ có chứng minh notification đã được gửi không? Vì sao?
2. Nếu field dùng Unit Percent (0.0–1.0), ngưỡng đỏ ở 5% nên đặt Absolute bao nhiêu?
3. Ngưỡng mode Percentage có đồng nghĩa tính tỷ lệ lỗi HTTP không?
4. Phân biệt **alert instance state**, **alert rule state** và **alert rule health**.
5. Vì sao một rule Firing không có nghĩa tất cả services trong rule đều Alerting?
6. Pending period tác động thế nào tới thời điểm instance chuyển Alerting?
7. Keep firing for tác động thế nào khi metrics trở lại bình thường?
8. Group wait khác Group interval và Repeat interval như thế nào?
9. Tại sao một alert có thể Alerting nhưng không tạo notification vì silence?
10. Vì sao Contact point Test PASS không chứng minh rule thực được định tuyến đúng?
11. Notification history Success chứng minh những gì và chưa chứng minh những gì?
12. Trong trường hợp không có notification history ở Grafana OSS, điều gì phải được kiểm tra?
13. Dashboard annotation “Deploy” có phải bằng chứng người trực đã nhận cảnh báo không?
14. Alert rule annotation `summary` có giống điều kiện Threshold ở panel không?
15. Vì sao Không có dữ liệu khác tỷ lệ lỗi bằng 0, và cần cấu hình gì?
16. Khi rule gửi Resolved nhưng Time series vẫn có đoạn đỏ, giải thích thế nào?
17. Tại sao Grafana-managed alert rule không mặc định dùng dashboard variable `$__rate_interval`?
18. Khi cần liên hệ Prometheus, Loki và Tempo, làm sao kiểm tra service/time range/trace ID đúng?

## 22. Checklist trước khi bàn giao dashboard và cảnh báo

1. **Định nghĩa chỉ số bằng số học:** tử, mẫu, labels, cửa sổ và thang dữ liệu rõ.
2. **Kiểm tra màu riêng:** threshold mode, unit, field overrides, value mapping và trạng thái No data.
3. **Kiểm tra rule riêng:** Grafana-managed hay data-source-managed, query/expressions và evaluation group.
4. **Đọc đúng trạng thái:** instance Normal/Pending/Alerting/Recovering; rule Normal/Pending/Firing; health Ok/No Data/Error.
5. **So định nghĩa panel và rule:** không giả định cùng time range, scrape/step và threshold.
6. **Kiểm tra mỗi alert instance:** labels environment/cluster/service đủ để không báo nhầm đối tượng.
7. **Giữ Pending/Keep firing for có mục tiêu:** giảm nhiễu nhưng không làm mất cảnh báo đáng quan tâm.
8. **Kiểm tra direct contact point hoặc notification policy:** labels match, đúng Alertmanager và group timing.
9. **Kiểm tra suppression:** silence, mute, active interval, inhibition và pause là những cơ chế khác nhau.
10. **Phân biệt attempted/success/received/acknowledged:** History Success không thay thế xác nhận con người.
11. **Quan sát state history và notification history:** nếu history chưa bật, nêu hạn chế và dùng nguồn logs phù hợp.
12. **Không dùng annotation thay bằng chứng gửi:** marker triển khai và metadata summary chỉ hỗ trợ điều tra.
13. **Không biến null thành healthy:** thiết kế No Data/Error policies và giám sát freshness.
14. **Không dùng URL/notification chứa secrets:** phân quyền truy vấn ở Grafana/backend, bảo vệ dữ liệu người nhận.
15. **Kiểm thử an toàn trong lab:** contact point riêng, nhãn phân biệt, không spam production.
16. **Bảo trì cấu hình:** nếu dashboard/alerting được quản lý bằng provisioning/Git/IaC, cập nhật nguồn đúng quy trình và thử lại sau deploy.
17. **Bàn giao có bằng chứng:** tên rule, UID, nguồn, ví dụ raw values, mốc state, route, delivery outcome, PASS/FAIL và người chịu trách nhiệm.

**Ghi nhớ:** Một vùng đỏ trong Grafana **chỉ nói điều gì đó về cách hiển thị một giá trị**. Một instance **Alerting** nói rằng evaluator đã xác nhận điều kiện theo rule và lịch đánh giá. Một notification **thực sự đã gửi** phải có bằng chứng từ hệ thống định tuyến/liên lạc; một người **đã đọc hoặc phản hồi** lại cần bằng chứng từ phía nhận. Hiểu đúng ba lớp này giúp người trực ca tránh kết luận nhầm, phát hiện cảnh báo không đến nơi và xây dashboard observability có thể tin cậy trong sự cố thực.

### Tài liệu Grafana chính thức để đối chiếu

- [Configure thresholds — màu ngưỡng của visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-thresholds/).
- [Alert rule evaluation — Normal, Pending, Alerting, Recovering, No Data, Error](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/).
- [Alert rule state and health — trạng thái rule khác trạng thái instance](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/alert-rule-state-and-health/).
- [No Data and Error states — cách cấu hình hành vi khi không có dữ liệu hoặc lỗi](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/nodata-and-error-states/).
- [Notification policies — định tuyến và timing](https://grafana.com/docs/grafana/latest/alerting/configure-notifications/create-notification-policy/).
- [Group alert notifications — Group wait, interval, repeat](https://grafana.com/docs/grafana/latest/alerting/fundamentals/notifications/group-alert-notifications/).
- [Contact points — cấu hình và kiểm thử integration](https://grafana.com/docs/grafana/latest/alerting/configure-notifications/manage-contact-points/).
- [Silences và mute timings — chặn gửi nhưng vẫn evaluate](https://grafana.com/docs/grafana/latest/alerting/configure-notifications/mute-timings/).
- [View alert state history — lịch sử sự kiện của alert](https://grafana.com/docs/grafana/latest/alerting/monitor-status/view-alert-state-history/).
- [View notification history — những nỗ lực gửi và kết quả](https://grafana.com/docs/grafana/latest/alerting/monitor-status/view-notification-history/).
- [Annotate visualizations — chú thích sự kiện lên biểu đồ](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/annotate-visualizations/).
