# Dùng bộ lọc tùy biến theo khả năng của nguồn dữ liệu

## 1. Tình huống: một dashboard có nhiều cách lọc nhưng không cùng ngữ nghĩa

Nhóm SRE theo dõi dịch vụ `checkout` trong Grafana bằng một dashboard gồm:

- **Prometheus:** RPS, HTTP 5xx ratio, p95 latency theo `service`, `namespace`, `instance`.
- **Loki:** dòng log timeout với các stream labels `service`, `namespace`, `environment`.
- **Tempo:** traces có thuộc tính `resource.service.name` và `resource.deployment.environment`.

Khi có sự cố ở namespace `team-a`, người trực muốn chọn một bộ lọc **`namespace = team-a`** để các panel phù hợp cùng thu hẹp phạm vi, thay vì mở từng query và viết thêm điều kiện. Lúc khác, người trực cần lọc nhanh một instance, bỏ một môi trường hoặc chuyển từ tổng thể sang các nhóm theo `service`.

Grafana có **bộ lọc tùy biến theo khóa – toán tử – giá trị**, thường gọi là **Ad hoc filters** trong các phiên bản và tài liệu trước đây; ở các phiên bản mới, cơ chế này được mở rộng thành **Filter and Group by**. Nhưng không phải mọi data source đều hỗ trợ cách lọc, toán tử hoặc tính năng nhóm giống nhau.

Ví dụ, Prometheus dùng **labels trong PromQL**; Loki có **stream labels** và **fields được parse trong LogQL** — hai lớp này khác nhau; còn Tempo dùng **TraceQL attributes** chứ không mặc nhiên được lọc bằng cùng ad hoc control. Nếu đặt một bộ lọc tên `service` rồi mong toàn bộ metrics, logs và traces đều tự hiểu giống nhau, dashboard có thể trả `No data` hoặc hiển thị những tập dữ liệu không tương đương.

Bài học thuộc chương **Biến dashboard** của module **`OBSERVABILITY_VISUALIZATION_GRAFANA`**. Module hướng đến thiết kế dashboard Grafana truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; kết hợp **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** để phân tích sự cố hệ thống.

Sau bài học, người học có thể:

1. Phân biệt **Ad hoc filters / Filter and Group by** với **Query, Custom, Textbox và Data source variables**.
2. Thiết lập điều kiện lọc `key – operator – value` cho nguồn có hỗ trợ, hiểu phạm vi áp dụng tới các panel.
3. Giải thích vì sao Prometheus, Loki, Tempo và các nguồn khác có **các khả năng khác nhau**.
4. Dùng hoặc thay thế tính năng **Group by** theo phiên bản Grafana và khả năng của data source.
5. Kiểm chứng query được thực thi, labels/fields và thời gian, không chỉ tin vào giao diện filter.
6. Xử lý xung đột filters, `No data`, cardinality, chi phí truy vấn, phân quyền và chia sẻ URL.
7. Tạo một dashboard có đường đi đúng từ metrics → logs → traces khi điều tra checkout.

> **Thông điệp chính:** Bộ lọc tùy biến chỉ đáng tin khi người thiết kế biết **nguồn nào nhận filter**, **filter áp vào trường nào**, **các panel nào bị ảnh hưởng** và **điều kiện nào chưa được chuyển sang nguồn khác**.

## 2. “Bộ lọc tùy biến” trong Grafana là gì?

Một bộ lọc tùy biến cho phép người xem chọn một hoặc nhiều điều kiện ngay trên dashboard, ví dụ:

```text
namespace  =   team-a
service    =   checkout
instance   !=  checkout-02
```

Thay vì viết tay `namespace="team-a"` vào từng query, Grafana có thể **áp điều kiện thông qua data source plugin có hỗ trợ** tới các queries dùng **data source được chọn cho control**.

Khái niệm cần phân biệt:

| Thành phần | Tác dụng | Có tự sửa tất cả query trong dashboard? |
| --- | --- | --- |
| **Ad hoc filters / Filters** | Chọn cặp key, operator, value linh hoạt từ các dimension của data source | **Có thể tự áp dụng** cho các queries dùng data source đã chọn |
| **Filter and Group by** | Mở rộng filters bằng chức năng nhóm theo dimension với nguồn hỗ trợ | Có thể áp dụng lọc/nhóm theo cơ chế của phiên bản và nguồn |
| **Query variable** | Tải một danh sách lựa chọn bằng query, ví dụ danh sách services | **Không**; query panel phải tham chiếu biến |
| **Custom variable** | Danh sách giá trị định trước | **Không**; phải dùng biến trong query |
| **Textbox variable** | Người dùng nhập chuỗi hoặc giá trị | **Không**; phải nội suy đúng cú pháp từng nguồn |
| **Data source variable** | Cho đổi data source được dùng trong các panel đã cấu hình tham chiếu | Không tạo label filters; thay nguồn truy vấn |
| **Time picker** | Chọn khoảng From/To | Không phải bộ lọc labels hay fields |
| **Panel/Explore filter** | Có thể là bộ lọc cục bộ hoặc tương tác khám phá | Phụ thuộc panel, plugin và khả năng liên kết |

### 2.1. Filter control không phải placeholder thông thường

Với Query variable tên `service`, thường cần viết:

```promql
sum(
  rate(
    http_requests_total{
      environment="prod",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

Người dùng chọn service nào, Grafana thay giá trị vào biểu thức tương ứng.

Với **Ad hoc filter**, người thiết kế **không cần gõ `$filters` vào từng PromQL query**. Filter control dùng khả năng của Prometheus data source để thêm điều kiện labels vào những query liên quan. Đó là một **cơ chế áp dụng tự động theo data source**, không phải phép nội suy biến thông thường.

### 2.2. Không phải mọi filter đều có cùng phạm vi

Nếu dashboard có bốn panel:

| Panel | Data source | Có bị ảnh hưởng bởi control chọn Prometheus A? |
| --- | --- | --- |
| RPS — checkout | **Prometheus A** | Có, khi query/data source hỗ trợ |
| HTTP 5xx ratio | **Prometheus A** | Có, với những selectors phù hợp |
| Logs timeout | **Loki A** | Không tự động; đây là data source khác |
| Checkout p95 từ Prometheus B | **Prometheus B** | Không nên giả định, dù cùng loại Prometheus |

Cơ chế thường áp dụng **theo data source instance được chọn**, không chỉ theo tên công nghệ. Khi một panel dùng **Mixed** data source với nhiều targets, cần kiểm tra **từng query target** xem có bị tác động hay không.

Một hệ quả quan trọng: trong cơ chế ad hoc thông thường, bạn **không thể bật filter cho một panel Prometheus rồi tắt filter ở một panel khác cũng dùng đúng Prometheus ấy** chỉ bằng cách không ghi biến vào query. Nếu cần một panel baseline không đổi, cân nhắc bố cục dashboard, một data source khác được quản lý phù hợp, hoặc một giải pháp biến thủ công có phạm vi rõ ràng.

## 3. Kiểm tra khả năng của nguồn trước khi tạo filter

Không có một chuẩn query áp dụng đồng nhất cho mọi backend. Một bộ lọc thông minh cần được **dịch** thành cú pháp và thao tác mà data source hiểu.

| Nguồn | Cơ chế lọc thường dùng | Ad hoc/Filter control | Điểm cần xác minh |
| --- | --- | --- | --- |
| **Prometheus / tương thích PromQL** | Label matchers `=`, `!=`, `=~`, `!~` | Có hỗ trợ trong plugin Prometheus | Label phải tồn tại và query phải trả được dữ liệu phù hợp |
| **Loki** | Stream-label matchers trong LogQL | Có hỗ trợ | Không nhầm indexed stream labels với JSON parsed fields |
| **Elasticsearch** | Field filters theo backend/query mode | Có hỗ trợ theo plugin/mode | Field mapping, indexed fields, kiểu dữ liệu |
| **OpenSearch** | Field filters theo plugin và khả năng backend | Có hỗ trợ theo plugin/mode | Phiên bản plugin, field types, query mode |
| **InfluxDB** | Tags/keys, cú pháp tùy ngôn ngữ query | **Phụ thuộc phiên bản/mode**; tài liệu InfluxDB chỉ rõ hỗ trợ ad hoc với **InfluxQL** | Không mặc định Flux/SQL mode hoạt động giống InfluxQL |
| **Tempo** | TraceQL trên resource/span/trace attributes | **Không được liệt kê là nguồn native cho Filter control trong danh sách hỗ trợ đang tham khảo** | Dùng biến nội suy trong TraceQL hoặc tìm kiếm chuyên biệt |
| **SQL / plugin khác** | `WHERE`/cú pháp nguồn | Không nên mặc định hỗ trợ tự động | Dùng Query/Custom variable hoặc phương án khác |
| **Special Dashboard data source** | Áp lọc trên data frame được tham chiếu từ panel nguồn | Có thể là cách bổ trợ ở các phiên bản hỗ trợ | Lọc **sau khi dữ liệu được lấy**, không có quyền phép thay đổi query nguồn |

Danh sách này **không thay thế tài liệu của chính version Grafana và data source plugin đang cài**. Ví dụ, Grafana 13.x có giao diện **Filter and Group by**, bổ sung khả năng Group by cho Prometheus và Loki; giao diện cũ có thể chỉ thấy **Ad hoc filters**. Ngay cả khi tên control thay đổi, dashboard schema vẫn có thể dùng định danh `AdhocVariable`.

### 3.1. Mô hình kiểm chứng ba lớp

Trước khi tạo filter, cần trả lời:

1. **Data source type/plugin:** hỗ trợ lọc tự động không?
2. **Dữ liệu thực:** dimension đó tồn tại và có kiểu đúng không?
3. **Query thực tế:** cơ chế filter có thể thêm điều kiện đúng nơi mà không đổi nghĩa truy vấn không?

Ví dụ, Loki hỗ trợ ad hoc filters nhưng một `trace_id` chỉ nằm trong nội dung JSON log **không phải** mặc nhiên là stream label mà filter control có thể dùng. Đây là khác biệt **trong cùng một nguồn**.

## 4. Mô hình key – operator – value và các toán tử

Một filter thường gồm:

```text
key        operator    value
namespace  =           team-a
service    =~          checkout|payment
instance   !=          checkout-02
```

Trong ngữ cảnh Prometheus và Loki label matchers, những toán tử quen thuộc là:

| Toán tử | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `=` | Khớp chính xác giá trị | `service = checkout` |
| `!=` | Loại giá trị khớp chính xác | `instance != checkout-02` |
| `=~` | Khớp regex | `service =~ checkout|payment` |
| `!~` | Không khớp regex | `instance !~ test-.*` |

Các nguồn khác có thể hỗ trợ tập toán tử, kiểu field và cách escaping khác. Không sử dụng regex chỉ vì giao diện có ô nhập text; xác minh nguồn đang chạy thật sự hiểu regex.

### 4.1. Nhiều filters thường thu hẹp tập dữ liệu theo AND

Với Prometheus, hai điều kiện:

```text
namespace = team-a
service   = checkout
```

có thể được hiểu về mặt điều kiện label như:

```promql
http_requests_total{namespace="team-a", service="checkout"}
```

Nhưng đó là **minh họa ý nghĩa của filter**, không phải đảm bảo Grafana chỉ thay từng chuỗi ký tự theo một cách duy nhất ở mọi query.

Nếu thêm một điều kiện thứ ba không có nhãn phù hợp, toàn bộ query có thể trả **No data**. Không nên hiểu “No data” là “0 request lỗi”.

### 4.2. Regex và các giá trị đặc biệt

Giả sử service muốn chọn là `checkout|payment`:

- Dùng `=` sẽ tìm **đúng chuỗi chứa dấu `|`**, không phải hai service.
- Dùng `=~` với pattern phù hợp có thể khớp hai service.
- Các ký tự `.`, `*`, `+`, `(`, `)` có ý nghĩa trong regex, cần escaping khi chúng là ký tự thật trong tên.

**Không sao chép tên label chưa được kiểm tra** vào regex rồi kỳ vọng mọi nguồn tự escape giống nhau. Khi dùng Query variable multi-value của Prometheus/Loki, cú pháp `${service:regex}` giúp trình nội suy xử lý regex; nhưng đó là **cơ chế template variable**, khác với ad hoc control.

### 4.3. Filters loại trừ và nhãn bị thiếu

Một số toán tử phủ định trong mô hình nhãn PromQL có thể tạo hành vi không trực giác đối với **series thiếu label**. Đừng hiểu `!=` luôn có nghĩa “label tồn tại và có giá trị khác”. Nếu điều kiện yêu cầu nhãn phải tồn tại, hãy kiểm tra ngữ nghĩa matchers ở nguồn và bổ sung ràng buộc phù hợp.

Khi nhận kết quả bất ngờ, đối chiếu labels của các series trong Explore và query thực tế ở inspector, không suy từ cảm giác về toán tử.

## 5. Chuẩn bị dashboard trước khi áp Ad hoc filters

**Tình huống thực hành:** Prometheus có metric counter `http_requests_total` với labels `namespace`, `service`, `environment` và `status`. Loki có logs với các stream labels tương ứng. Đây là giả định lab; cần kiểm tra tên metric/labels thực tế, vì chúng **không được Grafana tạo tự động**.

### Bước 1 — Lập danh sách panels và nguồn

| Panel | Query nền | Data source | Trạng thái kiểm chứng |
| --- | --- | --- | --- |
| RPS | PromQL rate theo service | Prometheus production | Query có dữ liệu |
| HTTP 5xx (%) | PromQL tử số / mẫu số | Prometheus production | Mẫu số hợp lệ |
| p95 | Histogram query theo service | Prometheus production | Đơn vị giây đúng |
| Timeout logs | LogQL stream selector | Loki production | Có logs trong time range |
| Trace search | TraceQL filter theo service | Tempo production | Có quyền truy vấn traces |

### Bước 2 — Kiểm tra labels/fields

Trong **Explore**, chạy query mỗi nguồn trên cùng một khoảng thời gian:

- Prometheus: xem `namespace`, `service`, `status`, `instance` có ở các metric cần dùng không.
- Loki: xem **stream labels** nào được index; field nào chỉ được trích từ JSON sau `| json`.
- Tempo: xem tên resource/span attributes thực tế, ví dụ `resource.service.name`, không tự coi nó là nhãn `service` giống Prometheus.

### Bước 3 — Đặt baseline không có filter

Lưu một vài giá trị truy vấn không có filter để kiểm tra:

- RPS toàn bộ namespaces = bao nhiêu requests/s?
- Khi nhóm theo service, có những series nào?
- HTTP 5xx ratio có mẫu số rõ và tính đúng đơn vị?
- Loki có các dòng timeout nào trong khoảng?
- Tempo có trace tìm được trong khung điều tra không?

Nếu chưa có baseline, người học khó biết “lọc xong ít dữ liệu hơn” là đúng hay do tất cả queries bị `No data`.

## 6. Tạo Ad hoc filters / Filter and Group by theo phiên bản Grafana

**Tên giao diện có thể khác.** Với Grafana phiên bản trước, thường vào dashboard settings/Variables và tạo biến loại **Ad hoc filters**. Ở giao diện mới thuộc Grafana 13.x, có thể chọn **Edit dashboard → Add new element → Filter and Group by**. Không nên đánh giá một dashboard bị lỗi chỉ vì phiên bản UI chưa dùng tên mới.

### 6.1. Thao tác chung

1. Mở dashboard có quyền chỉnh sửa.
2. Chọn **Edit** hoặc chế độ chỉnh sửa của phiên bản.
3. Thêm control loại **Ad hoc filters**, **Filters** hoặc **Filter and Group by**.
4. Đặt **Name** dễ hiểu, ví dụ `metrics_filter`; **Label** hiển thị là **Bộ lọc metrics**.
5. Chọn **Data source** là đúng instance Prometheus production đã dùng trong các panel RPS/5xx/p95.
6. Nếu UI có **Default filters**, có thể đặt `environment = prod` để hỗ trợ người xem lúc mở dashboard; đây không phải rào cản bảo mật.
7. Nếu phiên bản hỗ trợ, cân nhắc **Static key dimensions**, **Allow custom values** và **Enable group by** theo mục tiêu, không bật tất cả vô điều kiện.
8. Save control/dashboard; trở về view mode.
9. Trên thanh filter, chọn key, operator, value; ví dụ `namespace = team-a`.
10. Kiểm tra các panels Prometheus có được làm mới và có thực sự thu hẹp dữ liệu không.

### 6.2. Ý nghĩa các tùy chọn

| Tùy chọn | Tác dụng | Khi nên cẩn thận |
| --- | --- | --- |
| **Name / Label** | Định danh control và nhãn người dùng nhìn thấy | Tên kỹ thuật không phải dữ liệu metric |
| **Data source** | Chọn nguồn mà filter sẽ tác động | Chọn sai UID khiến panel không đổi |
| **Default filters** | Gợi ý bộ lọc lúc mở dashboard | Người dùng có thể thay nếu có quyền; không phải ACL |
| **Static key dimensions** | Giới hạn/định trước danh sách keys gợi ý thay vì khám phá mọi key | Keys có thể không tồn tại ở mọi metric |
| **Allow custom values** | Cho nhập giá trị ngoài lựa chọn gợi ý | Tăng linh hoạt nhưng dễ lọc nhầm hoặc tạo regex tốn chi phí |
| **Enable group by** | Bật nhóm động khi nguồn/phiên bản hỗ trợ | Có thể làm thay đổi số series và chi phí query |
| **Default group by** | Gợi ý chiều nhóm ban đầu | Phải xác minh cả query/visualization có ngữ nghĩa nhóm |

**Kiểm tra bằng giao diện thực tế:** các tùy chọn cụ thể có thể thay đổi theo phiên bản Grafana, plugin và chính sách quản trị. Không nên ghi hướng dẫn “ấn nút X tại tọa độ Y” như một giả định bất biến.

### 6.3. Filter áp vào tất cả queries của cùng nguồn

Giả sử có hai panel **RPS** và **HTTP 5xx (%)** cùng dùng Prometheus production, còn một panel là **tổng lưu lượng toàn cụm** mà bạn muốn giữ nguyên.

Khi kích hoạt `namespace=team-a` trên control gắn Prometheus production, tổng lưu lượng toàn cụm **cũng có thể bị thu hẹp**. Không có chỗ viết `$metrics_filter` trong query tổng không có nghĩa nó miễn nhiễm.

Để tránh nhầm:

- Đặt tiêu đề dashboard/panels thể hiện phạm vi lọc chung.
- Nếu cần baseline không đổi, dùng một cơ chế riêng có chủ đích và kiểm chứng (query variable riêng, data source instance phù hợp, hoặc dashboard thứ hai).
- Ghi rõ trong mô tả những panels nào **có chủ đích** nằm ngoài phạm vi.
- Không dùng filter control của production để “giấu” dữ liệu staging thay cơ chế quyền.

## 7. Prometheus: kiểm chứng bằng labels và PromQL

Prometheus là nguồn tự nhiên cho ad hoc label filters. Giả sử metric `http_requests_total` có các labels sau:

```text
http_requests_total{
  environment="prod",
  namespace="team-a",
  service="checkout",
  status="200",
  instance="checkout-01"
}
```

### 7.1. Query gốc: Requests/s theo service

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod"
    }[$__rate_interval]
  )
)
```

Không có filter, query tổng hợp tất cả series phù hợp `environment="prod"`, nhóm theo `service`.

Khi người xem thêm **`namespace = team-a`**, ý nghĩa mong muốn tương đương với:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      namespace="team-a"
    }[$__rate_interval]
  )
)
```

**Đây là biểu thức mô tả tác động dự kiến**, không yêu cầu người học phải sửa query gốc bằng tay. Grafana và Prometheus plugin đảm nhiệm việc áp điều kiện theo cơ chế hỗ trợ. Truy vấn thực tế cần được kiểm tra ở **Query inspector / request**.

### 7.2. Query tỷ lệ lỗi: bảo toàn tử số và mẫu số

```promql
100 *
sum(
  rate(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
/
sum(
  rate(
    http_requests_total{
      environment="prod"
    }[5m]
  )
)
```

Khi bộ lọc `namespace = team-a` tác động tới cả hai selectors, kết quả có thể biểu diễn **tỷ lệ 5xx trong team-a**, chứ không còn là tỷ lệ toàn production. Đặt tên panel hoặc mô tả phù hợp.

Điểm cần xem:

- Tử số 5xx và mẫu số toàn requests phải có **cùng bộ lọc service, namespace, environment**.
- Unit: query đã nhân 100, dùng **Percent (0–100)**.
- Khi không có traffic hoặc không có series 5xx, kết quả có thể thiếu/null/không xác định; không mặc định là 0%.
- Nếu metric của tử số và mẫu số khác nhau về nhãn `namespace`, ad hoc filter có thể khiến một vế trống và cho kết quả sai hoặc No data.

### 7.3. Truy vấn có nhiều selectors, aggregations và recording rules

Bộ lọc tự động tác động lên khả năng mà data source plugin hiểu trong biểu thức. Không thể đảm bảo mọi truy vấn phức tạp hoặc recording-rule result có đủ labels.

Ví dụ:

```promql
checkout:http_requests:rate5m
```

Nếu recording rule `checkout:http_requests:rate5m` đã tổng hợp và **loại mất label namespace**, bộ lọc `namespace=team-a` không thể “tái dựng” dữ liệu từng namespace. Nó có thể khiến series bị loại hoặc không phù hợp.

**Quy tắc:** Các dimension muốn lọc phải tồn tại ở **mức dữ liệu mà query thật sự đang dùng**. Lọc sau khi đã mất chiều dữ liệu không khôi phục được phân tích chi tiết.

### 7.4. Các operators trong PromQL không độc lập với regex

| Mục đích | Label matcher ví dụ | Dùng ở đâu |
| --- | --- | --- |
| Một namespace | `namespace="team-a"` | `=` |
| Bỏ instance thử nghiệm | `instance!="checkout-test"` | `!=` |
| Checkout hoặc payment | `service=~"checkout|payment"` | `=~` |
| Loại instance bắt đầu bằng test | `instance!~"test-.*"` | `!~` |

Nếu một panel không có label `service`, thêm `service=checkout` có thể khiến nó trống. Đây là hệ quả của **phạm vi filter**, không phải bằng chứng Grafana không kết nối được Prometheus.

## 8. Loki: stream labels khác fields parse từ log

Loki cũng hỗ trợ ad hoc filters nhưng cần phân biệt:

- **Stream labels:** được lưu/index và dùng trong selector `{...}`.
- **Fields được parse trong pipeline**: trích từ log line bằng `| json`, `| logfmt` hoặc parser khác.
- **Structured metadata/fields:** có thể tồn tại trong log nhưng không đồng nghĩa một indexed stream label.

### 8.1. Ví dụ lọc stream labels

Query gốc:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

Nếu Loki stream có label `namespace`, filter `namespace = team-a` có thể được áp về mặt ngữ nghĩa như:

```logql
{service="checkout", environment="prod", namespace="team-a"} |= "timeout"
```

Khi dùng ad hoc filter của Loki, bạn không cần tự thêm `namespace` vào mọi LogQL query nếu plugin hỗ trợ và control chọn đúng Loki data source.

### 8.2. Field `level` có phải label không?

Giả sử log JSON:

```json
{
  "level": "error",
  "service": "checkout",
  "message": "payment upstream timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Nếu `level` chỉ tồn tại **bên trong message JSON** và không phải stream label, bộ lọc ad hoc `level = error` áp vào **stream selector** không tự tương đương một phép lọc trường JSON.

Khi cần lọc theo field parse, dùng LogQL rõ ràng:

```logql
{service="checkout", environment="prod"}
  | json
  | level="error"
```

Nếu Loki của bạn **thật sự** có stream label `level`, dùng filter label có thể phù hợp. Nhưng trước khi khuyến nghị, cần kiểm tra **labels trong Explore và cấu hình ingestion**. Đặc biệt, không nên đưa `trace_id`, request ID hay user ID thành stream label có cardinality rất cao chỉ để chúng xuất hiện trong danh sách ad hoc filter.

### 8.3. Đếm log cũng chịu cùng filter nguồn

Một Loki metric query:

```logql
sum by (service) (
  count_over_time(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

Khi ad hoc filter `namespace=team-a` thực sự áp lên selector, kết quả chỉ đếm những log streams phù hợp namespace đó. Đây là **số dòng log có chứa “timeout” trên mỗi cửa sổ năm phút**, không phải số request HTTP lỗi hoặc tỷ lệ lỗi ứng dụng.

### 8.4. Khi nhãn không đồng nhất giữa metrics và logs

Prometheus có thể dùng `namespace="team-a"` nhưng Loki dùng `k8s_namespace_name="team-a"`, hoặc Prometheus dùng `service` trong khi Loki dùng `app`. Hai nguồn đều có khả năng lọc nhưng **không tự ánh xạ tên key cho nhau**.

Cần:

1. Kiểm tra tên nhãn thật ở hai nguồn.
2. Cân nhắc chuẩn hóa telemetry ở ingest/instrumentation.
3. Nếu chưa chuẩn hóa được, dùng **hai control riêng**, mỗi control chọn đúng source/key.
4. Khi chia sẻ hoặc drilldown, **ánh xạ rõ** `service` ↔ `app` và `namespace` ↔ `k8s_namespace_name`.
5. Kiểm chứng một service cụ thể ở cả Prometheus và Loki trước khi gọi kết quả là cùng phạm vi.

## 9. Tempo: TraceQL có filter, nhưng không tự nhận ad hoc control của Prometheus

Tempo hỗ trợ lọc traces theo các thuộc tính bằng **TraceQL**, nhưng điều đó không đồng nghĩa dashboard **Filter and Group by control** tự áp vào TraceQL queries. Tài liệu filter control đang liệt kê các nguồn như Prometheus, Loki, InfluxDB, Elasticsearch và OpenSearch, **không liệt kê Tempo là nguồn native** cho cơ chế ấy.

Ví dụ TraceQL:

```traceql
{
  resource.service.name = "checkout"
  && resource.deployment.environment = "production"
  && status = error
}
```

**Tên attributes là ví dụ theo OpenTelemetry semantic conventions.** Môi trường thật có thể ghi environment hoặc trạng thái lỗi ở thuộc tính khác; cần kiểm tra qua Explore.

### 9.1. Muốn dùng service chung cho Tempo, tạo biến nội suy có chủ đích

Một Query/Custom variable `service` có thể được dùng trực tiếp trong TraceQL được Grafana hỗ trợ:

```traceql
{ resource.service.name = "$service" && status = error }
```

Với **một giá trị** service, mẫu trên tương đối rõ ràng. Khi bật Multi-value hoặc All, **đừng mặc định** cú pháp `= "$service"` sẽ biểu diễn đúng nhiều dịch vụ trong TraceQL; cần xác minh toán tử và cách format biến mà phiên bản Tempo plugin hỗ trợ, hoặc dùng bộ lọc khác đã được kiểm thử.

### 9.2. Phân biệt filter và tìm trace theo ID

Nếu một log Loki có `trace_id` chính xác, mở trực tiếp Tempo bằng trace ID sẽ phù hợp để xem **một request** hơn là tìm kiếm mọi traces mang `service=checkout`. Filter theo service giúp **thu hẹp tập trace tìm kiếm**; trace ID giúp **định danh một trace cụ thể**.

Khi điều tra metrics → logs → traces, luôn giữ **time range thực tế, environment, service và trace ID**, không chỉ chia sẻ một tên biến.

## 10. Những nguồn khác: hỗ trợ tùy query language và plugin

### 10.1. InfluxDB

InfluxDB có nhiều ngôn ngữ query và kiểu lưu trữ theo phiên bản: **InfluxQL**, **Flux**, **SQL**. Tài liệu template variables của Grafana nêu rõ **Ad hoc filter hỗ trợ ở InfluxQL**, không phải mặc nhiên ở mọi mode.

Nếu plugin InfluxDB trong môi trường đang chạy bằng SQL hoặc Flux, hãy:

1. Xác minh có hiện tùy chọn tương ứng và có áp được filter không.
2. Nếu không, dùng Query/Custom/Textbox variable và viết điều kiện theo cú pháp nguồn.
3. Kiểm tra dữ liệu đầu vào, tag keys, field keys và query options.
4. Không đổi query language chỉ vì muốn một nút filter mà không đánh giá tác động.

### 10.2. Elasticsearch và OpenSearch

Các nguồn tìm kiếm thường có mô hình **field mapping, keyword vs analyzed text, aggregations và time filter**. Filter tùy biến có thể dựa vào fields được index/được plugin công bố.

Ví dụ chọn một field `service.keyword` có thể khác `service` dạng analyzed text, tùy mapping. Cần kiểm tra trong query inspector và chính data source/query mode; không tự chuyển PromQL `=~` sang Lucene query rồi kỳ vọng cùng ý nghĩa.

### 10.3. SQL và các plugin không hỗ trợ auto filters

Nếu một data source không hỗ trợ ad hoc filtering native, **Query variable** thường là lựa chọn minh bạch:

```sql
SELECT time, service, error_count
FROM service_events
WHERE environment = 'prod'
  AND service = $service
```

Đây chỉ là **minh họa vị trí điều kiện**, không phải SQL chuẩn dùng được nguyên dạng ở mọi driver Grafana. Cần nội suy/escaping, parameterization và cú pháp variable đúng theo **plugin SQL thực tế**; không đưa input người dùng vào truy vấn dạng raw thiếu kiểm soát.

Đừng kết luận có thể dùng cùng Query variable ở SQL, PromQL và TraceQL **mà không đổi cách biểu diễn**. Cùng giá trị nghiệp vụ có thể cần ba cú pháp khác nhau.

## 11. Special Dashboard data source: giải pháp lọc khi nguồn không hỗ trợ

Ở các phiên bản Grafana có hỗ trợ, **Dashboard data source** có thể tham chiếu dữ liệu đã được một panel khác lấy. Kết hợp với tùy chọn filter tương ứng, bạn có thể lọc **data frames của panel tham chiếu** ngay trong dashboard ngay cả khi backend gốc không hỗ trợ ad hoc filter native.

```mermaid
flowchart LR
  S["Nguồn chưa hỗ trợ auto filter"] --> P["Panel nguồn<br/>Truy vấn lấy data frames"]
  P --> D["Dashboard data source<br/>Tham chiếu panel nguồn"]
  D --> F["Filter control trên data frames"]
  F --> V["Panel kết quả đã lọc"]
```

### 11.1. Cách hoạt động khác với filter tại nguồn

- **Filter tại nguồn:** điều kiện được data source/plugin áp vào query, có thể giảm dữ liệu backend trả về.
- **Filter qua Dashboard data source:** lấy dữ liệu từ một panel đã chạy rồi **lọc các fields/frames được tham chiếu**. Không có nghĩa truy vấn gốc tự động rẻ hơn hoặc dữ liệu nhạy cảm không được tải tới client.

Trong UI mới có thể thực hiện đại ý: tạo panel thứ hai → Data source **Dashboard** → chọn **Source panel** → dùng **All Data** và bật **Filters** khi tùy chọn hỗ trợ.

**Giới hạn:** chỉ lọc trên fields đã có trong data frame. Nếu panel nguồn đã giảm toàn bộ theo service và bỏ mất namespace thì Dashboard data source không thể khôi phục từng namespace. Cần xem kỹ schema và các transformations trước/sau.

### 11.2. Không dùng fallback này thay thế phân quyền

Ẩn một row hoặc lọc dữ liệu sau query **không phải** rào cản RBAC hoặc tenant isolation. Nếu người dùng không được phép xem logs production, phải chặn ở quyền Grafana/data source/backend, không dùng Dashboard data source filter như một lớp “che” giao diện.

### 11.3. Khi nào nên cân nhắc fallback?

| Tình huống | Hướng xử lý |
| --- | --- |
| Chỉ cần lọc một bảng nhỏ đã tải và không có dữ liệu nhạy cảm | Dashboard data source có thể phù hợp |
| Truy vấn nguồn trả hàng triệu dòng log, mong filter giúp bớt tải | Cần lọc **tại nguồn** hoặc chỉnh query; post-query filter không giải quyết |
| Các source không hỗ trợ filter nhưng panel có fields đầy đủ | Có thể thử trong staging, kiểm tra hiệu năng |
| Cần filter qua nhiều data sources, dữ liệu lớn, cùng ngữ nghĩa | Tốt hơn chuẩn hóa dữ liệu hoặc dùng variables/query theo từng nguồn |
| Muốn bảo vệ thông tin người dùng khác | Dùng RBAC/LBAC/backend policy, **không** dùng filter giao diện |

## 12. Group by tùy biến: không phải chỉ là thêm một filter

Trong các phiên bản có **Filter and Group by**, tính năng nhóm hỗ trợ **Prometheus và Loki** theo tài liệu đang tham khảo. Nó giúp người xem đổi dimension phân nhóm mà không sửa query trong từng panel, ví dụ:

- Lọc namespace `team-a`.
- Nhóm theo `service` để thấy RPS theo service.
- Nhóm theo `instance` để xác định target riêng.

### 12.1. Filter giảm tập dữ liệu; Group by đổi cách chia tập

Ví dụ một query Prometheus tổng:

```promql
sum(
  rate(
    http_requests_total{
      environment="prod"
    }[5m]
  )
)
```

**Filter `namespace=team-a`** trả tổng trong phạm vi team-a, nếu query source có label namespace.

**Group by `service`** hướng tới trả nhiều series theo các service trong tập đang lọc, tương đương về ý định với:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      namespace="team-a"
    }[5m]
  )
)
```

Biểu thức sau **chỉ diễn giải mục tiêu phân nhóm**. Việc Grafana chuyển đổi query như thế nào phụ thuộc plugin/phiên bản và cấu trúc query. Không kết luận mọi PromQL hoặc mọi LogQL aggregation đều tự viết lại chính xác theo pattern này.

### 12.2. Group by ảnh hưởng cardinality và biểu đồ

Một query trả một series tổng có thể trở thành hàng trăm series nếu nhóm theo `instance` hoặc `pod`. Điều đó làm tăng:

- Số time series phải render.
- Kích thước dữ liệu gửi từ Prometheus/Loki.
- Số legend/rows trong panel.
- Độ khó đọc và thời gian tải dashboard.
- Khả năng query chạm giới hạn cardinality/timeout.

**Nhóm nhiều hơn không mặc nhiên cung cấp thông tin tốt hơn.** Dùng `service` cho tổng quan, chỉ mở rộng tới `instance` khi cần khoanh vùng. Nếu muốn một bảng được xếp hạng theo giá trị, cân nhắc query/visualization chuyên biệt thay vì chọn group by động quá nhiều chiều.

### 12.3. Group by từ panel

Ở giao diện mới, có thể có khả năng chọn **Group by** ngay từ panel đang dùng cùng data source; một số tương tác còn cho **Filter on this value / Filter out this value** từ series khi field được cấu hình **Filterable** qua overrides.

Đó là tiện ích drilldown. Khi thử:

1. Xác định label/field nào đang được chọn.
2. Quan sát filter có xuất hiện trong dashboard controls không.
3. Kiểm tra **các panel khác dùng cùng source** có thay đổi không.
4. Đặt lại filter sau thí nghiệm để tránh bàn giao dashboard ở một phạm vi hẹp không được ghi chú.

Không giả định thao tác trên panel chỉ ảnh hưởng panel đó — tương tác có thể cập nhật **bộ lọc chung của dashboard**.

## 13. Khi nên dùng Query variable thay cho Ad hoc filter?

**Ad hoc filter** phù hợp khi người dùng cần tự thêm/bớt các label conditions bất kỳ trong một data source được hỗ trợ. **Query variable** phù hợp khi người thiết kế muốn **một bộ điều khiển có tên, ngữ nghĩa và phạm vi dùng rõ**.

| Nhu cầu | Gợi ý |
| --- | --- |
| Người trực muốn lọc nhanh theo namespace, instance, cluster mà không sửa panel | Ad hoc / Filter control nếu nguồn hỗ trợ |
| Cần một bộ chọn `service` chung cho cả Prometheus, Loki và Tempo | Query/Custom variable và nội suy theo cú pháp từng nguồn |
| Một panel phải giữ baseline không bị filter chung | Biến tham chiếu có chủ đích hoặc thiết kế tách phạm vi |
| Cần đảm bảo chỉ có lựa chọn được phê duyệt | Custom variable hoặc Query variable có danh sách kiểm soát; **vẫn không thay thế quyền** |
| Cần chọn một hoặc nhiều services trong PromQL | Query variable + `=~` với format phù hợp |
| Cần linh hoạt lọc trên fields của một bảng nhỏ từ nguồn không hỗ trợ | Dashboard data source fallback nếu phiên bản hỗ trợ |
| Cần truy vấn traces Tempo theo service | Query variable trong TraceQL hoặc Search/Traces Drilldown |
| Cần thay nguồn Prometheus production/staging | Data source variable với quyền và cấu hình đúng |

### 13.1. Query variable đa giá trị trong Prometheus/Loki

Một variable `service` có Multi-value/Include All bật thường được nội suy thành regex phù hợp với backend. Vì vậy:

```promql
sum by (service) (
  rate(
    http_requests_total{
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

và

```logql
{service=~"${service:regex}", environment="prod"} |= "timeout"
```

có thể được dùng để cho cả hai nguồn nhận cùng **danh sách service**. Tuy nhiên tên label, kiểu lọc và tập giá trị ở hai nguồn phải thực sự tương ứng. `=~` dùng cho regex; `=` dùng cho so khớp chính xác một giá trị. Không đưa `:raw` từ input không tin cậy vào regex/SQL mà chưa đánh giá escaping.

### 13.2. Chained variables khi các giá trị phụ thuộc nhau

Nếu chọn environment trước rồi mới chọn service, có thể cấu hình **Query variable service** phụ thuộc `$environment`. Điều này giảm danh sách không liên quan. Nhưng vì variable query **tự chạy lên data source**, cần cân nhắc:

- Khi nào refresh: on dashboard load hay on time range change?
- Backend có cần quét nhiều labels để trả danh sách không?
- Một label có cardinality cao (request_id, trace_id) có gây chậm không?
- Trong Loki, variable label values thường lấy từ **indexed labels**, không từ mọi field `| json`.
- Khi chọn `All`, pattern được tạo có quá dài hoặc nặng không?

Một biến danh sách service được kiểm soát và một ad hoc filter có thể cùng tồn tại; hãy ghi rõ tương tác giữa chúng để người xem không lọc hai lớp mâu thuẫn.

## 14. Mặc định, xung đột và ý nghĩa của No data

### 14.1. Filter mặc định không phải quyền truy cập

Nếu bạn đặt **Default filter = environment=prod**, mục tiêu là giúp người dùng khởi đầu ở production. Người dùng có thể đổi hoặc bỏ filter theo khả năng UI và quyền. Đây **không** phải biện pháp ngăn truy vấn staging hoặc tenant khác.

Muốn giới hạn đối tượng, phải thực hiện phân quyền ở Grafana/data source/backend (RBAC, LBAC hoặc cơ chế phù hợp), không phụ thuộc vào giá trị mặc định của một variable.

### 14.2. Xung đột filter với query có sẵn

Ví dụ query panel:

```promql
up{namespace="team-a", job="checkout"}
```

Người dùng thêm ad hoc filter `namespace=team-b`. Không có series nào đồng thời mang `namespace="team-a"` và `namespace="team-b"`, nên panel có thể trống hoặc hiển thị kết quả không phù hợp tùy cách plugin áp điều kiện.

Hãy giải thích tại sao:

- Query panel đã khóa namespace team-a.
- Filter chung lại yêu cầu team-b.
- Sự xung đột không có nghĩa checkout đang down.
- Cần loại một lớp điều kiện hoặc thiết kế query có mục đích rõ ràng.

### 14.3. Một filter mới có thể làm nhiều panel trống

Ví dụ thêm `route=/checkout` vào Prometheus. Panel HTTP metrics có label `route` nhưng panel `process_resident_memory_bytes` hoặc `up` có thể **không có** label route. Một filter áp chung có thể khiến các panel bộ nhớ/scrape biến mất.

Không nên phản ứng bằng cách ép `No data` thành 0. Các hướng xử lý:

1. Chỉ cho chọn key phù hợp với các panel trong phạm vi control.
2. Dùng **Static key dimensions** nếu cần giới hạn keys dễ gây xung đột.
3. Tách dashboard hoặc data source/biến theo nhóm panel có ngữ nghĩa khác nhau.
4. Ghi rõ trong tiêu đề filter rằng nó áp lên nhóm queries nào.
5. Nếu có nhiều nguồn khác, kiểm tra mỗi nguồn một lần.

### 14.4. Tập nhãn có thể thay đổi theo thời gian

Khi deploy mới, label `service` hoặc `namespace` có thể đổi; một filter trước đó từng có kết quả có thể trở thành No data. Hãy kiểm tra time picker, retention, label discovery, query source và thay đổi instrumentation trước khi kết luận dữ liệu bị mất.

## 15. Nguồn dữ liệu cùng tên không có nghĩa filter sẽ lan sang nhau

Một dashboard checkout có thể dùng hai instances Prometheus:

- `Prometheus PROD`: metrics production.
- `Prometheus STAGING`: metrics staging.

Hai nguồn cùng loại Prometheus nhưng khác UID/config/tenant. Filter control gắn **Prometheus PROD** không nên được coi như một “global regex” tự tác động lên mọi nguồn Prometheus.

Tương tự:

- Control gắn **Prometheus PROD** không áp vào **Loki PROD**.
- Control gắn **Loki PROD** không làm Tempo hiểu thêm một điều kiện TraceQL.
- Cùng key `service` nhưng hai nguồn có giá trị khác nhau có thể thu hẹp ra các tập không tương đương.
- Khi dùng data source variable để đổi instance nguồn, cần kiểm tra control ad hoc có còn gắn đúng source sau chuyển đổi không.

### 15.1. Ví dụ quy ước ánh xạ labels

| Ngữ nghĩa | Prometheus | Loki | Tempo |
| --- | --- | --- | --- |
| Dịch vụ | `service` | `service` hoặc `app` | `resource.service.name` |
| Môi trường | `environment` | `environment` | `resource.deployment.environment` |
| Namespace | `namespace` | `namespace` hoặc `k8s_namespace_name` | Resource attribute tương ứng nếu có |
| Instance | `instance` | `pod` hoặc `instance` nếu ingest | Service instance ID hoặc span/resource attrs |
| Mã HTTP | `status` hoặc `code` | Indexed label hoặc JSON field | Span attribute tương ứng |
| Trace ID | Thường không làm metric label | Trường trong log | Trace identity |

Đây là **khả năng ánh xạ**, không phải schema mặc định. Nếu Loki thiếu stream label `namespace`, không nên tạo label high-cardinality ngẫu nhiên; cần quyết định ở ingestion và kiểm tra hậu quả vận hành.

### 15.2. Xây “một bộ chọn service chung” theo cách minh bạch

Nếu các nguồn không hỗ trợ chia sẻ cùng một Ad hoc control, tạo **Query/Custom variable `service`** rồi tham chiếu tại từng query:

- Prometheus: `service=~"${service:regex}"`.
- Loki: `service=~"${service:regex}"` hoặc ánh xạ sang `app`.
- Tempo: `resource.service.name = "$service"` với một giá trị, và xử lý multi-select theo khả năng TraceQL/plugin.

Khi đó bộ chọn **không tự động áp toàn dashboard**; người thiết kế phải chủ động đưa nó vào các panel cần ảnh hưởng. Đây có thể là một lợi ích khi muốn một panel baseline vẫn giữ nguyên.

## 16. Hiệu năng, cardinality và giới hạn khám phá label values

Ad hoc filters giảm thao tác chỉnh sửa query, nhưng việc khám phá keys/values và refresh nhiều panels có thể tạo chi phí đáng kể.

### 16.1. Danh sách giá trị lớn không phải trải nghiệm tốt

Nếu người dùng mở filter `request_id` với hàng triệu ID khác nhau, danh sách có thể khó tải, nặng backend hoặc tạo cardinality lớn nếu ID được đưa vào Prometheus/Loki index. Thông thường những nhãn như `service`, `namespace`, `cluster`, `job` phù hợp với filter hơn; `trace_id` hoặc `user_id` cần được xem xét kỹ theo policy cardinality/bảo mật.

### 16.2. Lọc ở nguồn và lọc sau nguồn có chi phí khác

| Kiểu lọc | Điều được giảm | Điều không nên giả định |
| --- | --- | --- |
| Prometheus matcher tại nguồn | Thu hẹp series phù hợp trước/tại query | Mọi regex sẽ rẻ hoặc được index tối ưu như nhau |
| Loki stream selector | Thu hẹp streams/chunks theo labels | Field JSON không cần parse hoặc scan |
| LogQL pipeline `| json` | Thu hẹp các dòng sau khi đã chọn streams | Sẽ giống chi phí indexed label filter |
| Tempo TraceQL | Thu hẹp traces theo attributes/search | Traces có đủ instrumentation/sampling như metrics |
| Dashboard data source post-filter | Thu hẹp data frames hiển thị ở panel tham chiếu | Backend nguồn đã truy vấn ít hơn hoặc bảo mật được tăng |
| Query variable discovery | Lấy danh sách options | Không tốn network/cache/backend |

### 16.3. Cách kiểm thử hiệu năng

1. Ghi thời gian tải dashboard **không có filter**.
2. Thêm filter đơn giản `namespace=team-a`, quan sát số queries/latency qua inspector.
3. Thêm một điều kiện regex rộng; đo xem có chậm hơn không.
4. Đổi group by sang `instance` trên một tập có nhiều targets, quan sát series count và response size.
5. Thu hẹp time range và số lượng dimensions, kiểm chứng nguồn có còn đủ dữ liệu để trả lời câu hỏi.
6. Nếu UI có static dimensions, cân nhắc giới hạn keys được đề xuất để tránh người dùng vô tình chọn nhãn có cardinality quá cao.
7. Không dùng một biến chọn `All` với hàng nghìn lựa chọn nếu pattern tạo ra quá dài hoặc khó tối ưu.

Mục tiêu không phải tìm một bộ lọc “nhanh nhất” mà là **đủ nhanh và có nghĩa vận hành đúng** với dữ liệu production.

## 17. Bảo mật: bộ lọc dashboard không phải hàng rào quyền

Một viewer có thể thay các giá trị filter trong giới hạn UI; họ cũng có thể mở Explore, sửa URL hoặc dùng query editor nếu quyền của họ cho phép. Vì vậy:

- **Default filter không giới hạn tenant.**
- **Hidden variable không phải cơ chế che secret.**
- **Allow custom values** không cấp quyền mới, nhưng có thể giúp người dùng yêu cầu phạm vi rộng hơn những lựa chọn được gợi ý nếu backend cho phép.
- **Dữ liệu nhạy cảm trong URL** (ID, email, thông tin người dùng) có thể bị lưu trong lịch sử trình duyệt hoặc log proxy.
- **Data source RBAC/LBAC hoặc kiểm soát backend** mới là nơi cần cưỡng chế ranh giới dữ liệu.

### 17.1. Rủi ro regex và input tùy ý

Regex rộng như `.*` có thể thu hút nhiều series/chunks hơn dự kiến; một biểu thức phức tạp có thể làm chậm query. Dù nguồn thường có cơ chế tránh một số pattern tốn kém, không nên coi giao diện filter là bộ giới hạn an toàn tuyệt đối.

Tại production, cần quota và giới hạn query thích hợp ở backend, time range hợp lý, cùng quy trình giám sát chi phí. Với SQL/Texbox variable phải tuân thủ escaping/parameterization của plugin để tránh lỗi query injection.

### 17.2. Kiểm tra bằng hai vai trò người dùng

Người thiết kế có quyền Editor/Admin có thể nhìn thấy mọi labels/options; viewer bị hạn chế quyền có thể chỉ thấy một phần hoặc gặp 403. Khi test:

1. Đăng nhập tài khoản viewer được phép.
2. Mở dashboard với filter mặc định.
3. Thử chọn các service/namespace trong phạm vi được phép.
4. Xác minh không truy vấn được môi trường không được cấp quyền, **dù bỏ filter**.
5. Kiểm tra data links mở Loki/Tempo theo quyền thực tế.

Nếu không đạt, sửa chính sách data source/tenant, **không giấu một lựa chọn trong dropdown rồi coi đó là phân quyền**.

## 18. Giữ bộ lọc khi chia sẻ URL hoặc drilldown

Grafana có thể đồng bộ giá trị variables lên URL. Với bộ lọc, một cách biểu diễn theo tài liệu hiện hành dùng query parameter có tiền tố `var-` và giá trị **key|operator|value**.

Ví dụ một dashboard có Filter variable tên `filters`, muốn truyền `namespace = team-a`:

```text
https://grafana.example/d/checkout-observability?var-filters=namespace%7C%3D%7Cteam-a
```

Trong đó `%7C` là dấu `|` đã URL-encode, `%3D` là dấu `=`. Đây là **URL minh họa**; phải thay domain, dashboard UID và tên variable theo thực tế.

### 18.1. Bộ lọc và thời gian phải đi cùng nhau

Một dashboard điều tra sự cố không tái hiện được chỉ nhờ `namespace=team-a` nếu time range vẫn là `Last 15 minutes` của thời điểm mở link.

Khi cần so sánh kết quả lịch sử, truyền hoặc ghi:

- Dashboard UID.
- Data source/tenant mà người xem có quyền.
- Bộ lọc đang hoạt động.
- **From/To tuyệt đối và timezone**.
- Nếu có Query variable khác, giá trị được chọn.
- Mô tả mục tiêu, ví dụ “checkout 5xx tại team-a trong 14:00–14:20”.

Có thể tạo link có tham số thời gian như `from`/`to` (hỗ trợ epoch ms hoặc cách biểu diễn phù hợp). Không để URL chứa secret hoặc thông tin nhạy cảm.

### 18.2. Link từ panel và filter context

Ở các phiên bản mới, data links có thể giữ các filters hiện có và truyền variables. Nhưng **đừng giả định** một link tới dashboard khác, Explore hoặc Tempo sẽ mang mọi ngữ cảnh đồng nhất:

- Link cần giữ time range; có cấu hình “Include current time range” khi khả dụng.
- Link dashboard có thể cần “Include current template variable values” tùy cách thiết kế.
- Panel có Relative time hoặc Time shift có thể dùng khoảng **hiệu lực** khác time picker chung.
- Tempo thường cần TraceQL filter hoặc trace ID, không tự đọc mọi filter Prometheus.

Sau khi bấm link từ một panel đã lọc, **kiểm tra tên source, service, namespace và From/To ở trang đích**.

## 19. Thực hành A — Ad hoc filters cho Prometheus

**Mục tiêu:** áp `namespace = team-a` vào nhiều panel Prometheus mà không sửa từng PromQL query; xác định đúng panel bị ảnh hưởng và xử lý xung đột.

**Điều kiện lab:** Grafana có quyền Edit dashboard, data source Prometheus hoặc tương thích, có ít nhất một metric với label `namespace`. Các tên `checkout`, `team-a`, `prod` và `http_requests_total` chỉ minh họa. Nếu khác, dùng labels thực của lab.

### Bước 1 — Lấy baseline

Trong Explore, dùng cùng data source và time range tuyệt đối có dữ liệu. Chạy:

```promql
sum by (namespace, service) (
  rate(
    http_requests_total{
      environment="prod"
    }[5m]
  )
)
```

Ghi số series theo `namespace` và `service`. Nếu metric thiếu `namespace`, không tạo filter trước khi giải quyết cấu trúc dữ liệu.

### Bước 2 — Hai panel cùng Prometheus

Tạo **Panel A — Requests/s** từ query RPS theo service ở mục 7.1 và **Panel B — HTTP 5xx (%)** từ mục 7.2. Không viết tay `namespace="team-a"` trong queries này để quan sát rõ tác dụng của ad hoc control.

Save dashboard và ghi giá trị/trạng thái trước khi lọc.

### Bước 3 — Tạo control và áp filter

Thêm Filters/Ad hoc filters/Filter and Group by control theo UI phiên bản đang dùng, chọn đúng Prometheus data source. Đặt tên `metrics_filter` và nhập filter:

```text
namespace = team-a
```

Kỳ vọng A và B cùng thu hẹp tới namespace team-a nếu tất cả selectors có label đó. Quan sát labels, số series và giá trị thay đổi.

### Bước 4 — Chứng minh tác động tới cùng nguồn

Thêm **Panel C — Scrape status** với query:

```promql
up{job="checkout"}
```

Nếu `up` không có label `namespace`, panel C có thể bị No data khi filter chung `namespace=team-a`. **Đó là ca kiểm thử thiết kế**, không phải lỗi scrape target. Ghi rõ cách tổ chức dashboard để các queries chịu cùng filter có dimension tương thích.

### Bước 5 — Thử toán tử phủ định và regex

Trên bộ dữ liệu được phép, thử:

- `namespace != team-b`.
- `service =~ checkout|payment`, nếu các services tồn tại.
- `instance !~ test-.*` khi có nhãn instance.

Mỗi lần chạy, xác minh labels/kết quả trong Explore hoặc inspector, không chỉ màu hay tổng số hiện trên Stat.

### Bước 6 — Kiểm thử xung đột

Cố tình tạo một query trong lab khóa `namespace="team-a"`, rồi chọn ad hoc `namespace=team-b`. Nếu query trống, giải thích vì sao hai điều kiện mâu thuẫn. Bỏ filter test sau khi xong để dashboard không bị giữ ở trạng thái khó hiểu.

### Bước 7 — Save, reload và bàn giao

Save dashboard, reload, quan sát control và thiết lập còn đúng. Nếu dashboard được quản lý bằng provisioning, thay đổi cần được cập nhật ở nguồn cấu hình được quản lý theo quy trình; sửa UI có thể bị ghi đè khi đồng bộ.

**Tiêu chí đạt:** không chỉnh PromQL từng panel nhưng chứng minh được filter áp vào đúng Prometheus instance, có dữ liệu phù hợp và biết giải thích trường hợp No data do thiếu label.

## 20. Thực hành B — Bộ lọc Loki và giới hạn của fields JSON

**Mục tiêu:** chứng minh ad hoc filter Loki áp lên stream labels, không tự thay thế LogQL pipeline filters.

### Bước 1 — Xem labels thật

Trong Explore → Loki production, chạy một selector có dữ liệu:

```logql
{service="checkout", environment="prod"}
```

Kiểm tra logs và labels: có `namespace` không, `level` có là stream label hay chỉ là field trong JSON?

### Bước 2 — Tạo panel log và metric log

**Panel L1 — Logs timeout:**

```logql
{service="checkout", environment="prod"} |= "timeout"
```

**Panel L2 — Timeout lines per 5m:**

```logql
sum(
  count_over_time(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

Nhớ rằng L2 là **số dòng log** trên cửa sổ năm phút, không phải request rate.

### Bước 3 — Tạo control gắn Loki

Tạo một bộ lọc riêng tên `logs_filter`, Data source = Loki production. Chọn `namespace=team-a` nếu Loki thực sự có stream label này. Theo dõi cả L1 và L2.

Nếu không có namespace label ở Loki, **không tự đưa namespace vào stream selector rồi ép kết luận No data là service khỏe**. Điều chỉnh dữ liệu/nhãn hoặc ghi giới hạn của lab.

### Bước 4 — Kiểm thử `level` trong JSON

Nếu log có `level` chỉ trong JSON và không có stream label `level`, thử ad hoc `level=error` có thể không hoạt động như `| json | level="error"`.

Dùng LogQL tường minh khi cần:

```logql
{service="checkout", environment="prod"}
  | json
  | level="error"
```

Ghi rõ **điều kiện nào là stream label** và **điều kiện nào là field được parse**. Không tạo indexed label `trace_id` chỉ để filter ở dashboard.

### Bước 5 — Kiểm tra độc lập với Prometheus

Thay `logs_filter` ở Loki, quan sát panel Prometheus có đổi không. Nếu có, kiểm tra xem panel đó thực sự đang truy vấn Loki hoặc còn một control/biến khác tác động. Đừng giả định mọi thay đổi dashboard là do một filter duy nhất.

### Bước 6 — Liên kết tới Tempo

Nếu log có `trace_id`, dùng data link/Explore để mở đúng Tempo trace theo ID; giữ khoảng thời gian sự cố. Nếu không có trace hoặc Tempo chưa kết nối, ghi **N/A** kèm lý do, không giả định filter Loki đã tự chuyển sang TraceQL.

## 21. Thực hành C — Group by theo version và nguồn không hỗ trợ

**Mục tiêu:** hiểu chức năng mở rộng Group by và giới hạn của nguồn.

### Phần 1 — Prometheus/Loki Group by

Nếu phiên bản Grafana của lab có **Filter and Group by** và nguồn hỗ trợ:

1. Bật **Enable group by** trên control Prometheus.
2. Dùng một query aggregation có thể kiểm chứng, ví dụ RPS tổng.
3. Chọn Group by `service` rồi `instance` nếu source có labels.
4. Quan sát số series và nhãn thay đổi; kiểm tra query thực hiện qua inspector.
5. Nếu group by `instance` tạo quá nhiều chuỗi hoặc lỗi tải, giảm phạm vi/cấu hình.
6. Thử tương tự với Loki nếu có LogQL metric query phù hợp, không mặc định logs raw có thể group theo cùng cách.

**Nếu control chỉ có Ad hoc filters mà không có Group by**, ghi “N/A — phiên bản/tính năng không hỗ trợ” thay vì coi lab thất bại.

### Phần 2 — Tempo

Tạo Query/Custom variable `service` một giá trị, sau đó thử một TraceQL phù hợp trong Tempo:

```traceql
{ resource.service.name = "$service" && status = error }
```

So sánh với filter trên Prometheus: Tempo cần **một biểu thức TraceQL có nội suy**, không tự nhận ad hoc filter Prometheus. Đảm bảo service được chọn thực sự tồn tại trong traces và time range có dữ liệu.

### Phần 3 — Dashboard data source fallback

Nếu phiên bản có hỗ trợ đặc tính Dashboard data source filters:

1. Tạo panel nguồn trả data frame với cột `service` và numeric value.
2. Tạo panel thứ hai dùng **Dashboard data source**, tham chiếu panel nguồn.
3. Bật Filters trên dữ liệu tham chiếu khi khả dụng.
4. Chọn `service=checkout`, kiểm tra các rows/fields hiển thị thay đổi.
5. Quan sát **query gốc vẫn phải lấy dữ liệu**, không mặc định backend giảm chi phí.
6. Ghi rõ vì sao cách này không phải cơ chế phân quyền hay thay thế lọc tại nguồn.

**Tiêu chí đạt:** phân biệt được Group by, ad hoc auto filtering, Query variable trong TraceQL và post-query filtering ở Dashboard data source.

## 22. Kịch bản tổng hợp: điều tra checkout theo namespace

Bài tập tổng hợp dùng cùng một tình huống:

> “Khoảng 14:00–14:20, error ratio của checkout tăng. Hãy xác nhận sự cố có tập trung ở namespace team-a không, tìm logs cùng phạm vi và một trace liên quan nếu có.”

### 22.1. Quy trình điều tra

```mermaid
flowchart TD
  A["Dashboard: HTTP 5xx tăng"] --> B["Metrics filter: namespace=team-a"]
  B --> C["Prometheus: xác minh 5xx và RPS"]
  C --> D["Loki filter: namespace/team-a<br/>Key được ánh xạ đúng"]
  D --> E["LogQL: lọc timeout/level"]
  E --> F{"Có trace_id?"}
  F -->|Có| G["Tempo: mở đúng trace ID"]
  F -->|Không| H["Ghi giới hạn bằng chứng"]
  G --> I["Ghi chú: source, labels, time, query, kết quả"]
  H --> I
```

### 22.2. Bản ghi điều tra mẫu

```text
Incident: checkout-team-a-lab (minh họa)
Time: 14:00–14:20, ghi ngày và timezone cụ thể khi thực hành
Prometheus source: [UID thực tế]
Prometheus filters:
  namespace = team-a
  environment = prod (nếu metric hỗ trợ)
Metrics: RPS, HTTP 5xx ratio, p95 latency; query đã kiểm chứng

Loki source: [UID thực tế]
Loki stream filter:
  namespace = team-a (hoặc key thực được ánh xạ)
LogQL pipeline:
  |= "timeout" hoặc | json | level="error"

Tempo source: [UID thực tế]
TraceQL/trace ID:
  Không suy rằng Prometheus ad hoc filter tự áp vào Tempo
  Dùng service variable/trace_id và khoảng thời gian phù hợp

Observations:
  - [Số liệu có thật và timestamp]
  - [Trường hợp không có dữ liệu hoặc không có trace]
Hypotheses:
  - [Chưa kết luận root cause chỉ từ filter]
Next checks:
  - [Những bước kiểm chứng tiếp]
```

### 22.3. Cách đánh giá đúng/sai

Một kết luận **đúng** là: “Khi áp `namespace=team-a` vào Prometheus, 5xx ratio trong tập metric mang namespace đó tăng; Loki có/không có logs khớp selector tương ứng trong cùng khoảng; trace đã/không tìm thấy theo ID”.

Một kết luận **không đủ cơ sở** là: “Tất cả panel đều có filter nên toàn bộ request lỗi do team-a và Tempo đã được lọc giống metrics”. Cần kiểm chứng phạm vi từng nguồn, semantics của labels và mẫu số của tỷ lệ.

## 23. Những lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Không thấy loại Ad hoc filters | UI đổi tên thành Filter and Group by hoặc version không hỗ trợ | Xem Grafana version và Dashboard controls/Variables |
| Thêm filter mà không panel nào thay đổi | Chọn sai data source instance, query/plugin không hỗ trợ | Kiểm tra source UID, query inspector |
| Chỉ một số panel đổi | Một số panel dùng data source khác hoặc Mixed target khác | Lập inventory data source/queries |
| Một panel baseline cũng bị lọc | Ad hoc áp tất cả queries dùng cùng source | Tách phạm vi hoặc dùng query variable |
| Thêm `namespace=team-a` rồi toàn bộ metrics trống | Metrics không có label namespace hoặc filter mâu thuẫn | Kiểm tra labels từng metric và query gốc |
| Filter `level=error` không tác động như mong đợi trong Loki | `level` chỉ là JSON field, không phải stream label | Dùng `| json | level="error"` khi đúng dữ liệu |
| Logs Loki còn nhưng Prometheus trống | Hai nguồn có labels/retention khác nhau | Kiểm tra riêng từng source, không đồng nhất |
| Tempo không thay khi chọn filter metrics | Tempo không tự nhận Prometheus ad hoc filter | Dùng TraceQL/variable hoặc direct trace ID |
| `All` ở Query variable tạo regex quá dài | Quá nhiều lựa chọn/regex hoặc custom all sai | Thu hẹp nguồn hoặc lựa chọn, kiểm thử escaping |
| Regex ad hoc cho kết quả bất ngờ | Dùng `=` thay `=~`, thiếu escaping hoặc phủ định | Kiểm tra operator và query thực |
| Group by không hiện | Version chưa hỗ trợ hoặc nguồn không thuộc Prometheus/Loki | Đối chiếu khả năng của plugin |
| Group by instance làm dashboard chậm | Tăng cardinality và số series | Thu hẹp filter, giảm dimensions |
| Filter của nguồn A áp sai tên label ở nguồn B | Key names/semantics khác nhau | Tách controls, tạo mapping rõ |
| Panel sau filter hiện 0 thay vì No data | Transformation hoặc mapping biến thiếu dữ liệu thành 0 | Xem raw frames, không suy “khỏe” |
| Query variable service không cập nhật | Refresh/chained dependency sai | Kiểm tra variable preview và refresh |
| Link mở dashboard nhưng thiếu bộ lọc | Link không mang variables/filters hoặc encoding sai | Kiểm tra URL `var-...`, time range |
| Link mở đúng filter nhưng sai thời điểm | Dùng Last 15m hiện tại thay cho sự cố lịch sử | Chuyển From/To tuyệt đối, kiểm tra timezone |
| Viewer không có dữ liệu nhưng admin có | Quyền data source/tenant khác, không phải filter | Kiểm tra RBAC/LBAC và source |
| Default filter prod bị bỏ và lộ staging | Coi filter như cơ chế quyền | Cưỡng chế phân quyền ở backend |
| Dashboard data source filter không giảm query latency | Lọc sau khi panel nguồn lấy dữ liệu | Lọc ở backend hoặc thu nhỏ query nguồn |
| Sau redeploy filter biến mất | Dashboard provisioning chưa cập nhật | Cập nhật file nguồn, reload và test |
| List filter values thiếu một số giá trị | Time range, index labels hoặc backend query giới hạn | Mở Explore, so sánh time và labels |

## 24. Checklist trước khi đưa bộ lọc vào dashboard production

1. **Nguồn:** filter control gắn đúng data source instance/UID chưa?
2. **Hỗ trợ:** data source và query mode của phiên bản hiện tại có hỗ trợ filter/group by không?
3. **Dữ liệu:** key là label/indexed field thật, hay chỉ là parsed field trong log?
4. **Phạm vi:** tất cả queries cùng source có nên chịu filter không?
5. **Ngữ nghĩa:** filter có làm tử số/mẫu số của tỷ lệ cùng phạm vi?
6. **Xung đột:** query hardcode label có mâu thuẫn với control hay không?
7. **Missing:** No data/null/stale sample có bị đọc nhầm thành 0 hoặc “Healthy” không?
8. **Operators:** `=`/`!=`/`=~`/`!~` được dùng đúng và escape regex hợp lý?
9. **Group by:** chỉ bật khi source/version hỗ trợ và dimensions không gây số series quá lớn?
10. **Cardinality:** tránh key/value high-cardinality và regex quá rộng?
11. **Hiệu năng:** đã đo query time và refresh tải toàn dashboard trước/sau filter?
12. **Cross-source:** Prometheus/Loki/Tempo có key mapping rõ và kiểm chứng mỗi nguồn riêng?
13. **Quyền:** filter mặc định không thay RBAC/LBAC/backend policy?
14. **Chia sẻ:** link có lưu filter, source, time range và timezone cần thiết?
15. **Drilldown:** link đi sang Explore/Loki/Tempo có giữ mốc sự cố thực tế và trace ID đúng?
16. **Fallback:** với nguồn không hỗ trợ, đã chọn Query variable hoặc Dashboard data source đúng mục tiêu?
17. **Save:** filter, default group by và variables được lưu, reload vẫn đúng?
18. **Provisioning:** có được quản lý trong dashboard JSON/nguồn cấu hình chính thức?
19. **Test:** đã có một ca filter thành công, một ca không có dữ liệu và một ca cross-source?
20. **Bàn giao:** người xem có hiểu bộ lọc đang tác động lên những panel nào?

## 25. Câu hỏi tự kiểm tra

**Câu 1.** Bạn tạo ad hoc filter chọn `Prometheus production`. Panel Loki trên cùng dashboard có tự bị lọc không?

*Trả lời:* Không tự động. Loki là một data source khác. Cần control riêng hoặc biến/query phù hợp với Loki và nhãn của nguồn ấy.

**Câu 2.** Dùng `service=checkout` trong Query variable khác gì dùng ad hoc `service=checkout`?

*Trả lời:* Query variable phải được tham chiếu vào query (ví dụ `service="$service"`); ad hoc filter có thể tự áp tới mọi query dùng data source đã chọn, không cần placeholder.

**Câu 3.** Prometheus `up` không có label `route`. Nếu thêm ad hoc `route=/checkout`, panel `up` trống. Có được kết luận target down không?

*Trả lời:* Không. Filter yêu cầu nhãn không phù hợp và có thể khiến query không trả series. Cần kiểm tra raw labels và query.

**Câu 4.** Vì sao ad hoc filter `level=error` không tương đương LogQL `| json | level="error"` khi field `level` chỉ ở log JSON?

*Trả lời:* Ad hoc Loki filter hoạt động với stream-label matchers; LogQL parser truy cập field trong dòng log. Chúng là hai lớp dữ liệu khác nhau.

**Câu 5.** Filter and Group by có nghĩa mọi data source đều hỗ trợ nhóm động?

*Trả lời:* Không. Theo tài liệu hiện hành, group by của control được triển khai cho Prometheus và Loki; những nguồn khác cần kiểm tra riêng và có thể phải dùng query/grouping cụ thể.

**Câu 6.** Bạn muốn “chọn service một lần, tất cả Prometheus/Loki/Tempo panels đổi”. Nên làm gì?

*Trả lời:* Chuẩn hóa tên/giá trị, dùng Query/Custom variable và nội suy đúng ở từng nguồn; hoặc dùng controls nguồn riêng và bảo đảm cùng phạm vi. Không mặc định một ad hoc control tự lọc cả ba.

**Câu 7.** Đặt default filter `environment=prod` đã đủ chặn viewer xem staging chưa?

*Trả lời:* Chưa. Default filter chỉ là lựa chọn giao diện; phải áp quyền tại data source/backend.

**Câu 8.** Vì sao khi group by `instance` một query chậm hơn nhiều so với khi nhóm theo `service`?

*Trả lời:* Tập kết quả có thể tạo nhiều series và data frames hơn, tăng cardinality/query/render cost. Cần chọn dimension theo câu hỏi và nguồn lực.

**Câu 9.** URL có `var-filters=namespace%7C%3D%7Cteam-a` là gì?

*Trả lời:* Một cách biểu diễn filter key/operator/value trong dashboard URL có biến tên `filters`. Phải kiểm tra dashboard đích có control phù hợp và giữ đúng time range.

## 26. Tài liệu tham khảo và cách kiểm chứng phiên bản

Những phần khả năng hỗ trợ và UI thay đổi theo Grafana release. Khi dùng trong production, hãy đối chiếu các nguồn chính thức theo **version được triển khai**, không chỉ mục “latest”:

- [Grafana — Filter and Group by controls](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/filter-group-by/): nguồn hỗ trợ, setup, group by, tương tác từ panel, Dashboard data source fallback.
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): query variables, label matchers, filter control và `$__rate_interval`.
- [Grafana — Loki template variables](https://grafana.com/docs/grafana/latest/datasources/loki/template-variables/): stream labels, ad hoc filters, multi-value và giới hạn label discovery.
- [Grafana — Dashboard URL variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard-url-variables/): cú pháp truyền filters/time range.
- [Grafana — InfluxDB template variables](https://grafana.com/docs/grafana/latest/datasources/influxdb/template-variables/): hỗ trợ ad hoc theo query language.
- [Grafana — Tempo TraceQL query examples](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/traceql-query-examples/): lọc traces bằng TraceQL và dùng dashboard variables.

Các tài liệu này giúp kiểm chứng **khả năng đang tồn tại**, nhưng không bảo đảm dữ liệu lab có các nhãn/metric giả định trong bài. Hãy dùng **Explore, Panel inspect và quyền viewer thực tế** để kiểm tra các bước.

## 27. Tổng kết

**Bộ lọc tùy biến** trong Grafana giúp người xem thêm điều kiện **key – operator – value** mà không sửa từng query, miễn là data source và query mode hỗ trợ. Với **Prometheus**, đó thường là label filters trong PromQL; với **Loki**, đó là stream-label filters trong LogQL, không đồng nghĩa field đã parse từ JSON. Ở các Grafana phiên bản mới, **Filter and Group by** bổ sung nhóm động cho Prometheus và Loki. Với **Tempo** và nguồn chưa hỗ trợ filter native, cần dùng Query variables/TraceQL hoặc mô hình tham chiếu **Dashboard data source** thích hợp.

Thiết kế tốt phải chủ động xác định **phạm vi theo data source instance**, khả năng áp chung lên tất cả queries, xung đột với selector có sẵn, sự đồng nhất của labels giữa các tín hiệu, chi phí query và quyền dữ liệu. Bộ lọc chỉ đáng tin khi kết quả có thể được kiểm chứng ở **raw query, time range và labels** — và khi thao tác drilldown từ Prometheus sang Loki rồi Tempo không làm mất mốc sự cố hay đánh tráo ngữ nghĩa trạng thái.

Một dashboard có filter tốt không phải dashboard “lọc được mọi thứ”, mà là dashboard cho người trực biết **đang lọc nguồn nào, ở mức dữ liệu nào, phạm vi nào, và khi nào phải mở Explore để kiểm chứng trước khi kết luận**.
