# Dùng biến dashboard trong phép biến đổi có chủ đích

> **Chương:** Biến đổi dữ liệu  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Trong dashboard quan sát hệ thống, người trực ca thường muốn **đổi góc nhìn ngay trên một panel**: chọn xem requests/s hay tỷ lệ lỗi, chỉ giữ các đường của một vài dịch vụ, hoặc tập trung bảng vào nhóm log có cùng mức độ. Tạo một panel mới cho mọi tổ hợp lựa chọn khiến dashboard khó bảo trì. Grafana cho phép sử dụng **dashboard variables ngay trong cấu hình một số phép biến đổi dữ liệu (transformations)**, giúp hình dạng đầu ra của panel thay đổi theo lựa chọn người dùng.

Tuy nhiên, **biến trong transformation không đồng nghĩa với biến trong truy vấn nguồn**. Một biến có thể được nội suy vào PromQL, LogQL, SQL trước khi dữ liệu được trả về; biến khác có thể chỉ quyết định **cột/hàng nào của dữ liệu đã trả về** đi tiếp vào visualization. Nhầm lẫn hai tầng này có thể dẫn đến panel trống, số liệu bị loại quá sớm, chi phí query cao hoặc hiểu nhầm rằng ẩn field là kiểm soát bảo mật.

Bài học đi từ ví dụ bảng sức khỏe dịch vụ, sang Time series của Prometheus và bảng logs của Loki; giải thích hai cách dùng biến trong **Filter fields by name**, phép lọc giá trị theo regex, điều kiện multi-value/All, thứ tự transformations, kiểm tra input/output và các giới hạn khi tạo data links sang Tempo.

**Kết quả học tập:** Người học biết chọn biến đúng loại và tên; nội suy biến trong các input văn bản của transformation; dùng **From variable** hoặc regex để chọn fields; phân biệt lọc field với lọc row/nguồn; giữ nguyên field khóa và timestamp; thử Single/Multi/All, giá trị không hợp lệ và thay đổi query; đánh giá hiệu năng/quyền; bàn giao một panel điều khiển được mà không làm sai ngữ nghĩa số liệu.

## 1. Biến dashboard can thiệp ở đâu trong luồng dữ liệu?

~~~mermaid
flowchart TD
    V["Dashboard variables: environment, service, kpi_field"] --> Q["Query interpolation nếu query có dùng biến"]
    Q --> DS["Prometheus / Loki / SQL / Tempo"]
    DS --> F["Data frames trả về"]
    V --> I["Interpolation trong input văn bản của transformation"]
    F --> T["Transformations theo thứ tự"]
    I --> T
    T --> P["Time series / Table / Stat"]
    P --> L["Data links tới dashboard, Explore, logs/traces"]
~~~

Có **hai điểm ứng dụng** cần phân biệt:

| Điểm ứng dụng | Ví dụ | Hệ quả |
|---|---|---|
| **Trong truy vấn nguồn** | `environment=~"${environment:regex}"` trong PromQL | Backend nhận một truy vấn theo scope lựa chọn; dữ liệu không khớp có thể không được trả về |
| **Trong transformation** | `Filter fields by name` với `${kpi_field:regex}` | Grafana chọn fields của **kết quả đã trả về**; các field bị lọc không đi tiếp vào các bước sau |
| **Trong tiêu đề/field display** | `Service Health — $environment` | Chỉ đổi nhãn/hiển thị khi được nội suy tại ngữ cảnh đó |
| **Trong data link** | Tham số service, time range ở dashboard đích | Giữ ngữ cảnh điều tra; không đổi quyền truy cập |

Tài liệu Grafana hiện hành nêu rằng **các ô nhập văn bản trong transformations chấp nhận cú pháp biến**, và biến được **nội suy trước khi phép biến đổi thực thi**. Nhưng không phải **mọi loại điều khiển** của mọi transformation là ô văn bản: một danh sách field cố định, một checkbox, lựa chọn refId, một ô số hoặc một tùy chọn màu có thể có cơ chế riêng. **Đừng giả định mọi thuộc tính của mọi transformation đều nhận `$variable`**; hãy kiểm tra UI và kết quả từ phiên bản đang dùng.

### Nội suy không phải là “biến tạo ra một field”

Giả sử query trả về fields `service`, `request_rate`, `error_ratio`, `p95_seconds`. Biến `kpi_field` có giá trị `error_ratio` có thể được dùng để **chọn field có sẵn**. Nó **không tạo ra** field tên error_ratio nếu query chưa trả về trường đó. Nếu field bị đổi tên, bị loại bởi bước trước, hoặc chỉ tồn tại trong labels mà chưa được chuyển thành field, một phép chọn theo tên có thể không khớp gì.

**Nguyên tắc trọng tâm:** Chỉ dùng biến để điều khiển một transformation khi bạn đã biết **input data frame**, **giá trị biến sau nội suy** và **output mong đợi**.

## 2. Đặt câu hỏi trước khi chọn biến và phép biến đổi

| Mong muốn của người dùng | Ưu tiên kỹ thuật | Vì sao |
|---|---|---|
| Chọn Environment/Cluster để giảm số series từ Prometheus | **Variable trong query nguồn** | Giảm phạm vi dữ liệu truy vấn và tránh trộn môi trường |
| Chuyển giữa cột Requests/s, HTTP 5xx và p95 trong một bảng | **Variable trong Filter fields by name** | Dữ liệu đã có ba cột; chỉ đổi field hiển thị |
| Hiện nhiều service trong một Time series rộng | **Variable + Filter fields by name**, nếu tên fields thực khớp | Chọn những đường đã có trong kết quả |
| Chọn một số log rows từ bảng đã parse | **Filter data by values**, có thể dùng regex text chứa biến | Lọc các hàng đã trả về, không đổi truy vấn Loki |
| Chỉ giữ kết quả query A hoặc B | **Filter data by query refId** với lựa chọn UI hỗ trợ | RefId khác field name; không mặc định input này nhận biến |
| Tính p95 cho đúng service và thời gian | **PromQL/histogram hoặc query có ngữ nghĩa đúng** | Transformation không sửa được phép tính đã sai ở nguồn |
| Ngăn người dùng xem production | **Quyền Grafana/data source/backend** | Biến không phải hàng rào phân quyền |

Khi bài toán là **lọc ít dữ liệu hơn ở nguồn**, chọn query có selector trước. Khi bài toán là **đổi cách trình bày cùng bộ dữ liệu đã hợp lệ**, dùng transformation với biến là lựa chọn linh hoạt.

## 3. Bộ dữ liệu ví dụ: Service Health

Giả sử backend trả một data frame Table như sau, với field types rõ ràng:

| environment (string) | service (string) | request_rate (number) | error_ratio (number) | p95_seconds (number) | owner (string) |
|---|---|---:|---:|---:|---|
| staging | checkout | 125.7 | 0.024 | 0.82 | commerce |
| staging | payment | 68.2 | 0.004 | 0.24 | payments |
| staging | inventory | 41.0 | 0.000 | 0.12 | supply |
| staging | search | 23.5 | *null* | 0.42 | discovery |
| production | checkout | 180.0 | 0.070 | 1.90 | commerce |
| production | payment | 95.0 | 0.013 | 0.75 | payments |

Đây là **số liệu giả lập**, chỉ để kiểm tra logic biến đổi. `request_rate` tính bằng requests/s; `error_ratio` dùng thang 0–1; `p95_seconds` tính bằng **giây**. `null` không phải 0% lỗi.

Ta muốn người dùng được chọn:

1. **Environment** = staging hoặc production: giới hạn **những hàng của nguồn**.
2. **KPI field** = request_rate, error_ratio, p95_seconds: điều khiển **cột xuất hiện**.
3. **Focus service** = checkout, payment, inventory, search: có thể chọn **hàng** cần chú ý, nhưng chỉ sau khi định nghĩa rõ scope.

### Tạo các dashboard variables

| Name kỹ thuật | Type khuyến nghị cho lab | Values minh họa | Tầng sử dụng |
|---|---|---|---|
| `environment` | Custom hoặc Query đã kiểm chứng | staging, production | Query nguồn |
| `kpi_field` | **Custom**, Single-value trước | request_rate, error_ratio, p95_seconds | Field selection trong transformation |
| `focus_service` | Custom/Query theo nguồn danh mục | checkout, payment, inventory, search | Row filtering hoặc query/legend |

Với biến `kpi_field`, **giá trị kỹ thuật phải đúng tên field**; tên người dùng nhìn thấy có thể thân thiện hơn (nếu loại variable hỗ trợ tách Text/Value), nhưng không thay thế việc khớp field thật. Nên dùng danh sách đóng, đã duyệt thay vì cho người dùng tự gõ regex tùy ý.

**Đừng dùng biến Query để liệt kê mọi field một cách vòng vo** nếu ba field cố định đã đủ. Một biến Custom nhỏ dễ kiểm tra hơn, không phải gọi thêm backend chỉ để biết người xem muốn hiển thị RPS hay p95.

## 4. Cách chuẩn: Filter fields by name với **From variable**

Theo hướng dẫn Grafana, **Filter fields by name** có ba cách chọn: regex, chọn thủ công, hoặc **From variable**. Cách From variable phù hợp khi muốn người dùng chọn trực tiếp một hoặc nhiều fields đã tồn tại.

### Thao tác trong panel editor

1. Tạo hoặc mở panel **Service Health** và chọn visualization **Table**.
2. Chạy query trả về những fields thật của phần 3; mở **Table view** hoặc **Inspect → Data** để xác nhận field name và type.
3. Trong dashboard settings, tạo variable `kpi_field` với những giá trị **trùng tên** các field số: request_rate, error_ratio, p95_seconds.
4. Mở **Transformations → Add transformation → Filter fields by name**.
5. Bật lựa chọn **From variable** và chọn dashboard variable `kpi_field`.
6. Trở lại dashboard, đổi KPI field giữa ba lựa chọn.
7. Kiểm tra output ở mỗi giá trị để biết transformation giữ đúng field dự kiến.

**Kết quả mong đợi ở lớp chọn field:**

| KPI field được chọn | Field số mong đợi được giữ |
|---|---|
| request_rate | `request_rate` |
| error_ratio | `error_ratio` |
| p95_seconds | `p95_seconds` |
| error_ratio + p95_seconds (nếu bật Multi-value) | Cả `error_ratio` và `p95_seconds` |

**Giới hạn cần nhớ:** Chỉ chọn `kpi_field` bằng From variable **không tự đảm bảo** field `service` hay `Time` được giữ. Đây có thể là lựa chọn đủ tốt cho một **Stat panel** đã lọc service ở query; với **Table** cần cột định danh, phải thiết kế thêm cách giữ `service` như phần tiếp theo. Kiểm tra output thực của phiên bản bạn dùng trước khi kết luận.

### Khi nào chọn From variable?

- Người học muốn **danh sách field được chọn tường minh**, không phải viết regex.
- Dashboard có nhiều visualization cùng dùng lựa chọn field động.
- Số field có ý nghĩa nghiệp vụ ít và tên ổn định.
- Không cần giữ thêm một số field ngoài lựa chọn đó, hoặc đã có cách bảo toàn chúng.

Nếu `From variable` không hiện, kiểm tra phiên bản Grafana, loại transformation và chế độ editor. Không đổi tên field ở nguồn một cách tùy tiện để cố làm một tính năng không có xuất hiện.

## 5. Cách linh hoạt: regex chứa biến nhưng vẫn giữ cột Service

Với Table cần định danh hàng, chọn riêng KPI mà **không có `service`** khiến số đo mất ngữ cảnh. Một cách khác là dùng **Regular expression** của Filter fields by name để giữ **field định danh + field được chọn**.

~~~regex
^(service|${kpi_field:regex})$
~~~

Giải nghĩa:

| Thành phần | Tác dụng |
|---|---|
| `^` và `$` | Neo đầu/cuối để match **trọn tên field** |
| `service` | Luôn giữ cột định danh |
| `|` | Hoặc |
| `${kpi_field:regex}` | Giá trị dashboard variable sau khi Grafana nội suy theo định dạng regex |

### Ví dụ với staging

Nếu query nguồn đã giới hạn environment = staging và `kpi_field=error_ratio`, output của filter có thể là:

| service | error_ratio |
|---|---:|
| checkout | 0.024 |
| payment | 0.004 |
| inventory | 0.000 |
| search | *null* |

Chọn `kpi_field=p95_seconds`:

| service | p95_seconds |
|---|---:|
| checkout | 0.82 |
| payment | 0.24 |
| inventory | 0.12 |
| search | 0.42 |

**Số hàng không thay đổi** chỉ vì ta chọn một field khác. Transformation đã đổi **số lượng/tên cột**, không tự chọn service nào còn trong bảng. Nếu mục tiêu vừa chọn KPI vừa loại một số service, cần thêm điều kiện lọc hàng hoặc bộ lọc ở query.

### Điều kiện áp dụng

1. Data frame thật phải có field tên `service` và `error_ratio`/`p95_seconds`; **đừng thay tên bằng display label rồi tưởng field name nội bộ luôn đã đổi**.
2. Chọn loại đầu vào **Regular expression** trong transformation. Chuỗi ví dụ có nghĩa khi ô đó hỗ trợ cú pháp regex và nội suy.
3. Nếu `kpi_field` là Multi-value, kiểm tra kết quả định dạng `:regex` của phiên bản Grafana đang dùng; thường nhiều giá trị được ghép thành một biểu thức thay thế nhau.
4. Nếu dùng kiểu Auto/From variable thay vì regex, không dán nguyên biểu thức regex vào ô chọn field rồi chờ nó tự hiểu.

**Cảnh báo regex:** Khi tên field có dấu chấm, ngoặc hoặc ký tự đặc biệt, formatter `:regex` giúp escape các giá trị; không dùng `:raw` tùy tiện. Một Custom all value không được escape theo cùng cách với danh sách giá trị thông thường; phải kiểm tra thực tế với All.

## 6. Multi-value và Include All: phải định nghĩa phạm vi rõ

Ban đầu hãy bật Single-value cho `kpi_field`. Khi người học đã xác minh đúng, mới bật **Multi-value** và tùy chọn **Include All** nếu có nhu cầu.

### Bảng thử nghiệm tối thiểu

| Lựa chọn KPI field | Regex sau nội suy (minh họa) | Các fields dự kiến |
|---|---|---|
| request_rate | `^(service|request_rate)$` | service, request_rate |
| error_ratio | `^(service|error_ratio)$` | service, error_ratio |
| error_ratio + p95_seconds | `^(service|(error_ratio|p95_seconds))$` | service, error_ratio, p95_seconds |
| All mặc định với ba giá trị | Regex tập hợp ba fields (cú pháp cụ thể tùy formatter) | service và ba fields KPI |

**Không cam kết chuỗi sau nội suy luôn có đúng cặp ngoặc minh họa** trong mọi nguồn/phiên bản. Điều cần kiểm thử là **bộ fields thực còn lại**, không phải so regex bằng mắt với một mẫu cố định.

### Vì sao `Custom all value = .*` có thể nguy hiểm?

Với regex:

~~~regex
^(service|${kpi_field:regex})$
~~~

nếu All thực sự được nội suy thành `.*`, biểu thức có thể trở thành:

~~~regex
^(service|.*)$
~~~

Và khi đó **mọi field** sẽ khớp, kể cả `owner`, `environment` hoặc field nhạy cảm khác có trong data frame. Nếu mục tiêu All chỉ là **ba KPI được duyệt**, ưu tiên **để Custom all value trống** để Grafana ghép các lựa chọn có trong danh sách, rồi xác minh đầu ra. Đừng dùng một wildcard rộng vì tiện mà quên tác động.

### Thêm một KPI sau này

Khi backend bổ sung `saturation_ratio`, cần:

1. Kiểm chứng metric/field có thật và đơn vị/tỷ lệ đúng.
2. Thêm nó vào danh sách `kpi_field` đã được duyệt.
3. Cấu hình field override cho unit, decimals và nhãn hiển thị.
4. Thử Single/Multi/All và cả trường hợp dịch vụ không có giá trị này.
5. Kiểm tra kết quả trên các panel khác cùng tái sử dụng biến; đừng giả định field mới có mặt trong mọi query/frame.

## 7. Lọc **hàng** bằng biến khác với lọc **cột**

Biến `kpi_field` ở hai phần trên điều khiển **columns**. Muốn tập trung một hay nhiều service, có thể:

- Lọc **ở query nguồn** theo label/WHERE khi dữ liệu lớn hoặc cần giới hạn phạm vi.
- Lọc **sau query** bằng **Filter data by values** khi đang dùng một kết quả bảng nhỏ được tái sử dụng trong panel.

### Dùng Filter data by values theo một field chuỗi

Giả sử Table có field `service`, muốn giữ các hàng có tên trùng variable `focus_service`. Trong **Filter data by values**, chọn:

~~~text
Filter type: Include
Match: All
Field: service
Condition: Regex
Expression: ^${focus_service:regex}$
~~~

Nếu `focus_service=checkout`, kết quả từ bảng staging chỉ có dòng checkout. Nếu chọn checkout + payment, giữ cả hai. Nếu giá trị service có dấu chấm hoặc ký tự regex, sử dụng formatter `:regex` và kiểm tra nội suy thay vì sử dụng `:raw` không kiểm soát.

### Biến Focus service khác biến KPI field

| Biến | Đối tượng điều khiển | Output thay đổi |
|---|---|---|
| `kpi_field` | Tên field | **Cột**: request_rate / error_ratio / p95_seconds |
| `focus_service` | Giá trị của field `service` | **Hàng**: checkout / payment / ... |
| `environment` | Bộ lọc truy vấn nguồn | **Tập dữ liệu từ backend** |

Với data frame của cả staging lẫn production, điều kiện `service=checkout` sẽ giữ **cả hai hàng checkout ở hai môi trường**. Vì vậy **không bỏ selector environment ở nguồn** chỉ vì đã có Filter data by values trên service.

### Khi biến trong một ô số không hoạt động

Đôi khi người học muốn dùng variable `latency_limit` để nhập điều kiện **p95_seconds Greater** một ngưỡng số. Theo tài liệu, cú pháp biến được hỗ trợ trong các **ô nhập văn bản** của transformations; một control so sánh số có thể không cho nhập nội suy giống ô regex. Nếu UI/phiên bản không nhận `${latency_limit}`, đừng cố ép một chuỗi thành số.

Giải pháp thực dụng: đặt phép so ngưỡng trong **query nguồn** với cú pháp/kiểu dữ liệu được backend hỗ trợ, hoặc dùng một transformation có input văn bản phù hợp rồi **kiểm tra kết quả**. Đảm bảo ngưỡng có đơn vị đúng và danh sách giá trị được kiểm soát; không tự thay text bằng SQL không có quote/validation.

## 8. Ví dụ query nguồn: chỉ lấy Environment được chọn

Một ví dụ SQL cho PostgreSQL **giả định** có bảng tổng hợp `service_health_current`, với **một dòng cho mỗi service/environment**:

~~~sql
SELECT
  service,
  request_rate,
  error_ratio,
  p95_seconds,
  owner
FROM service_health_current
WHERE environment = ${environment:sqlstring}
ORDER BY service;
~~~

`${environment:sqlstring}` trong Grafana SQL query được nội suy thành một **chuỗi đã quote/escape** như `'staging'`. **Không bọc nó thêm trong cặp dấu nháy đơn** vì sẽ double-quote. Bảng này chỉ là mô hình dữ liệu minh họa, không có sẵn trong Grafana.

Sau đó dùng `Filter fields by name` với regex:

~~~regex
^(service|${kpi_field:regex})$
~~~

Ví dụ khi Environment=staging và KPI field=error_ratio, query trả **4 hàng staging** và transformation giữ đúng `service` cùng `error_ratio`. Nếu Environment=production, query chỉ trả các hàng production. Không cần viết một query SQL mới cho mỗi KPI.

### Lúc nào không nên dùng cách này?

- Backend chỉ hỗ trợ trả **một** chỉ số và việc lấy đồng thời mọi KPI rất tốn tài nguyên.
- Dữ liệu chứa trường nhạy cảm không nên gửi tới người xem; hãy giới hạn **SELECT tại nguồn** và áp dụng quyền phù hợp.
- Bảng có hàng triệu rows khiến transformation phải xử lý quá nhiều dữ liệu.
- Cấu trúc metric/label thay đổi theo service khiến lựa chọn field không ổn định.

Khi đó, dùng **query theo KPI được chọn**, một mô hình dữ liệu chuẩn hóa khác hoặc dashboard chuyên biệt. Biến trong transformation không bắt buộc là giải pháp cho mọi bài toán động.

## 9. Ví dụ Prometheus: biến chọn những đường service trên Time series

Với metrics Prometheus, một service thường xuất hiện như **label của series**, chứ không phải cột có tên service trong Table. Để Filter fields by name dùng `focus_service`, có thể cần **chuyển nhãn thành fields** trước.

Giả sử metric `http_requests_total` có labels `environment`, `service`, `status`. Query giả định:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}"
    }[$__rate_interval]
  )
)
~~~

Đặt legend theo service nếu plugin hỗ trợ:

~~~text
{{service}}
~~~

**Không giả định** rằng sau query, mỗi field thực sự tên checkout/payment. Nhiều định dạng trả về field `Value` kèm label `service`. Cần mở **Inspect → Data** để xem **field name, labels và display name**.

### Chuyển labels thành fields khi cần

Trong **Transformations → Labels to fields**, nếu chế độ và phiên bản hỗ trợ **Value field name = service**, Grafana có thể tạo một field theo **từng giá trị của label service**. Đầu ra dạng rộng minh họa:

| Time | checkout | payment | inventory |
|---|---:|---:|---:|
| 10:20:00 | 120 | 72 | 42 |
| 10:20:30 | 126 | 68 | 41 |
| 10:21:00 | 128 | 69 | 40 |

Sau đó mới dùng regex:

~~~regex
^(Time|${focus_service:regex})$
~~~

Lưu ý field thời gian có thể mang tên khác `Time` tùy data frame/transform; hãy **thay bằng tên thật**. Giữ field thời gian nếu muốn vẽ **Time series**. Chọn checkout + payment sẽ giữ Time và hai đường đó, không giữ inventory.

**Quan trọng:** Transformation **Labels to fields** có bước merge nội bộ khi chuyển nhiều series thành bảng. Nếu service xuất hiện ở nhiều cluster, có thể có nhiều series cùng service name; bạn cần giữ scope cluster trong PromQL hoặc aggregation để tránh gộp nhầm. Nếu muốn xem riêng hai cluster, tên field phải đủ thông tin để phân biệt.

### Khi nên lọc ngay trong PromQL

Nếu dashboard đã có biến `focus_service` và chỉ cần dữ liệu các service được chọn, query nguồn thường nên lọc:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${focus_service:regex}"
    }[$__rate_interval]
  )
)
~~~

Ở đây backend được yêu cầu trả ít series hơn, không cần lấy tất cả rồi Filter fields by name. Cách này phù hợp với dashboard thật có nhiều services/instances và chi phí query đáng kể.

**Nhận xét thực dụng:** Biến trong transformation phù hợp khi bạn **cố ý tái sử dụng một tập dữ liệu đã có trong panel**, có nhu cầu chọn cách hiển thị sau query, hoặc cần một bộ điều khiển dùng chung cho nhiều visualization. Nếu chỉ muốn giảm dữ liệu từ Prometheus, dùng **label selector** là cách trực tiếp hơn.

## 10. Loki và dữ liệu log: chọn trường sau khi parse

Một log event JSON minh họa:

~~~json
{
  "environment": "staging",
  "service": "checkout",
  "level": "error",
  "duration_ms": 950,
  "message": "payment timeout",
  "trace_id": "example-trace-id"
}
~~~

Trong Loki có stream labels tương ứng, có thể lọc phạm vi **ngay từ nguồn**:

~~~logql
{environment="staging",service="checkout"} | json | __error__ = ""
~~~

Loki không bảo đảm field JSON được trả về trong mọi hình dạng data frame mà Table transformation mong đợi. Trong Grafana, hãy:

1. Mở **Explore** để xem log lines và kết quả parse.
2. Khi cần Table, chọn định dạng query/transform **Extract fields** phù hợp để tách message JSON thành fields `level`, `duration_ms`, `trace_id`...
3. Xem **Inspect → Data** để kiểm tra `duration_ms` đã là number hay còn là string.
4. Nếu muốn tập trung một trường, dùng `Filter fields by name` theo variable được cấu hình **sẵn danh sách field an toàn**.
5. Nếu muốn lọc **hàng theo level**, dùng Filter data by values với regex hay condition được phiên bản hỗ trợ; với dữ liệu lớn ưu tiên lọc LogQL tại nguồn.

### Không vô tình loại trường phục vụ điều tra

Nếu người dùng chỉ chọn `duration_ms`, một phép Filter fields by name có thể bỏ `Time`, `message`, `service` và `trace_id`. Khi đó:

- Không thể biết dòng latency 950 ms thuộc sự kiện nào nếu mất Time/Service.
- Một **data link** sang Tempo có thể mất giá trị `trace_id` dùng để xây URL.
- Việc nhìn thấy một số không đồng nghĩa có đủ thông tin để kết luận nguyên nhân.

Do đó, với log Table hãy xác định **những field bất biến phải giữ** (thường Time, Service, Message hoặc ID liên kết) trước khi cho phép chọn field động. Có thể dùng một regex rõ ràng cho tập field cần giữ hoặc thiết kế **panel summary** và **panel chi tiết** tách riêng.

### Data links sang Tempo

Trace ID của một log không tự bảo đảm Tempo có trace: còn phụ thuộc instrumentation, sampling, retention, time range và quyền. Nếu chọn field bằng variable làm mất `trace_id` hoặc `service`, phải kiểm thử link trên dữ liệu thật trước khi bàn giao dashboard.

## 11. Dùng biến trong transformations khác: hiểu phạm vi hỗ trợ

Tài liệu Grafana mô tả rằng **text inputs** trong transformations được nội suy biến, nhưng việc đó không có nghĩa một biến thích hợp về ngữ nghĩa cho mọi phép biến đổi.

| Transformation | Ý tưởng dùng biến | Khi nào nên/cần tránh |
|---|---|---|
| **Filter fields by name** | **From variable** hoặc regex chứa `${kpi_field:regex}` | **Use case chính** để chọn field động |
| **Filter data by values** | Regex text theo tên service/level | Hợp với data frame nhỏ; kiểm tra Include/Exclude, Match all/any |
| **Rename by regex** | Một input regex text có thể chứa biến, nếu cấu hình khớp | Chỉ khi muốn đổi tên có quy tắc; kiểm tra tên sau rename |
| **Add field from calculation** | Một số ô cấu hình/alias có thể chịu ảnh hưởng của interpolation | Đừng giả định mọi control số đều chấp nhận biến; đặt alias cố định nếu muốn tên ổn định |
| **Filter data by query refId** | UI chọn refId query A/B/C | **Không coi refId selector là ô text nhận biến** nếu editor không hỗ trợ |
| **Group by / Join / Reduce** | Thay logic theo field và hình dạng dữ liệu | Kiểm tra type, input frames và việc biến đổi thay schema |
| **Config from query results** | Cấu hình unit/threshold từ một query trả metadata | Đây là cơ chế dùng **dữ liệu query**, không đồng nghĩa nội suy một dashboard variable |

### Vấn đề alias động

Tài liệu Grafana về **Add field from calculation** lưu ý: nếu dùng variable trong transformation, **alias mặc định có thể thay đổi theo giá trị biến**. Nếu downstream transformation/field override/data link đang dựa vào tên field, điều đó có thể làm mất matcher sau khi người xem đổi variable.

**Giải pháp:** Đặt một **Alias tường minh và ổn định** cho output được dùng như giao diện giữa các bước, ví dụ `selected_kpi`, rồi hiển thị **giá trị lựa chọn** trong tiêu đề/description nếu cần. Đừng để tên field kỹ thuật thay đổi một cách ngầm định chỉ vì người xem đổi tên KPI.

### Vấn đề refId

Một query A/B/C có refId riêng. Nếu một Merge/Join tạo frame mới, refId có thể thay đổi hoặc được sinh tự động. **Variable chọn KPI không tự biến thành query refId A/B/C**. Muốn điều khiển “lấy kết quả query nào”, hãy sử dụng cơ chế có hỗ trợ rõ ràng trong editor; đừng dùng text variable để thay tên refId nếu không có hợp đồng được kiểm chứng.

## 12. Thứ tự transformation: điều kiện tiên quyết cho biến động

Grafana áp dụng transformations **theo thứ tự đã cấu hình**. Output của bước trước là input của bước sau. Vì vậy, dù variable nội suy đúng, đặt transformation không đúng chỗ vẫn có thể làm panel trống.

### Pipeline hợp lý cho Table

~~~mermaid
flowchart TD
    Q["Query nguồn: chỉ environment hợp lệ"] --> J["Join/Merge nếu nhiều query và cần"]
    J --> R["Filter data by values: focus_service (nếu chọn lọc ở frontend)"]
    R --> F["Filter fields by name: service + kpi_field"]
    F --> O["Organize fields / field options"]
    O --> T["Table panel"]
~~~

**Vì sao filter rows trước filter fields?** Nếu bước lọc field bỏ `service` trước khi Filter data by values so tên service, điều kiện sau không còn trường để đối chiếu.

### Pipeline hợp lý cho Time series

~~~text
PromQL theo environment
  → Labels to fields (Value field name = service, nếu cần)
  → Filter fields by name (Time + focus_service)
  → Time series với unit requests/second
~~~

**Vì sao Labels to fields trước?** Nếu field còn tên `Value` kèm label service, phép chọn field bằng tên checkout sẽ không match; sau khi chuyển label service thành các field đúng tên, variable mới điều khiển đúng.

### Trường hợp phá vỡ pipeline

| Thứ tự sai | Hệ quả có thể xảy ra | Cách sửa |
|---|---|---|
| Filter fields bỏ `service` → Filter data by values so service | Không còn field điều kiện, không lọc đúng hàng | Đảo hai bước |
| Reduce → Filter data by values theo từng row gốc | Các rows gốc đã bị tổng hợp | Lọc trước Reduce nếu muốn chọn rows |
| Rename fields → Filter fields theo tên cũ | Regex không khớp | Sửa regex hoặc lọc trước rename |
| Filter fields bỏ `Time` → Time series | Không còn trục thời gian hợp lệ | Giữ Time trong tập field |
| Join/Merge → lọc query refId A | RefId có thể đã đổi | Lọc query trước Join, hoặc kiểm tra static refId được hỗ trợ |
| Chọn KPI field không tồn tại → Organize fields | Panel có thể không còn field số | Kiểm tra dữ liệu/variable và xử lý No data |

Khi một panel có nhiều queries, **Organize fields by name** thường dùng cho dữ liệu từ một query/frame thích hợp; có thể cần Join/Merge trước. Không tự tạo Join chỉ vì UI cho phép: khóa join phải chính xác, tránh nhân bản hàng hoặc gộp hai service cùng tên ở các môi trường khác nhau.

## 13. Đọc đúng định dạng biến: `$var`, `${var:regex}`, `${var:raw}`

Trong Grafana, biến có thể viết `$name` hoặc `${name}`; dạng mở rộng `${name:format}` điều khiển cách biến được định dạng khi nội suy.

| Cú pháp | Mục đích | Lưu ý |
|---|---|---|
| `$kpi_field` | Giá trị theo cách formatter mặc định | Với Multi-value, format phụ thuộc ngữ cảnh/data source |
| `${kpi_field:regex}` | Định dạng nhiều giá trị thành regex, escape thích hợp | Hợp với ô regex; vẫn phải kiểm tra giá trị All |
| `${kpi_field:raw}` | Không dùng escape/format đặc thù của data source | Dễ sai khi field có ký tự regex; chỉ dùng khi thực sự hiểu input |
| `${environment:sqlstring}` | Quote/escape giá trị cho SQL tương thích | Không thêm cặp nháy ngoài formatter |
| `${focus_service:csv}` | Nhiều giá trị thành chuỗi phân tách dấu phẩy | **Không phải regex** và không tự tạo SQL an toàn |
| `${__all_variables}` | Chuyển các biến dashboard theo cơ chế link hỗ trợ | Không phải macro PromQL hoặc bộ lọc transformation |

### Đừng nhầm “giá trị người dùng thấy” và “giá trị kỹ thuật”

Ví dụ một biến có display text **“HTTP 5xx”** nhưng value **`error_ratio`**:

- Filter fields by name cần **`error_ratio`** để match field.
- Title có thể dùng text thân thiện “HTTP 5xx”.
- Unit phải là **Percent (0.0–1.0)** nếu field trả 0.024.

Nếu vô tình nội suy text “HTTP 5xx” vào regex chọn tên field `error_ratio`, phép lọc sẽ không tìm thấy cột. Kiểm tra **Text/Value** trong cấu hình variable nếu loại biến hỗ trợ tách hai giá trị; đừng dựa vào label đẹp trong dropdown để đoán chuỗi nội suy.

## 14. Ba bẫy thường gặp khi dùng biến trong transformation

### 14.1. “Mỗi lần đổi KPI thì số liệu lại thay đổi”

Nếu query trả ba đại lượng khác nhau, chọn `error_ratio` thay cho `p95_seconds` **đúng là thay đại lượng**; nhưng không được diễn giải như “độ trễ giảm từ 0,82 xuống 0,024”. Cần luôn cập nhật **unit, tên panel và mô tả** tương ứng.

**Cách tránh:** Với các KPI khác đơn vị, có thể đặt unit thông qua **field overrides theo tên**. Nếu một panel Stat đang dùng một field được chọn và tất cả fields có cùng tên hiển thị sau rename, phải xem liệu overrides còn match đúng và unit có bị gán sai không. Đôi khi **ba panels riêng** dễ đọc hơn một panel chuyển KPI.

### 14.2. “All hiển thị thêm cột không được duyệt”

Nếu Custom all value `.*` được dùng trong regex chọn field, mọi field có thể được giữ, kể cả metadata thô. Dùng danh sách KPI được duyệt và để Custom all value mặc định khi phù hợp; kiểm thử với dữ liệu chứa thêm field lạ như `debug_payload`.

### 14.3. “Variable chọn đúng nhưng không có dữ liệu”

Đầu vào thiếu field, tên khác case, query khác data source, query đã gộp service thành một giá trị hoặc transformation trước đổi schema. **Variable không tự suy ra đồng nghĩa** giữa `p95_seconds` với `latency_p95_ms`. Xem input/output và sửa mapping hợp đồng.

## 15. Kiểm tra có hệ thống bằng Debug transformation và Inspect

Tài liệu Grafana mô tả công cụ **Debug** (biểu tượng bug) ở transformation card để xem **input và output** của bước. Ngoài ra có biểu tượng **eye** để tạm disable transformation khi gỡ lỗi. Vị trí UI có thể thay đổi theo phiên bản.

### Quy trình 10 bước

1. Ghi **mục tiêu**: “Khi KPI field = error_ratio, Table chỉ hiện Service và HTTP 5xx trong môi trường staging”.
2. Ghi **danh sách các variables**: Name, Type, Current value, Multi-value/All, Refresh.
3. Mở **Explore/Inspect → Data** xem raw frame: field names, labels, types, rows, time range, query refIds.
4. Chạy panel với **transformations tạm tắt** để xác định dữ liệu từ nguồn đã đúng.
5. Bật lại phép biến đổi đầu tiên, mở **Debug transformation** để xem input/output.
6. Xem giá trị biến sau nội suy qua preview/field matching; nếu editor không hiện chuỗi regex thực, thử các giá trị kiểm soát và đối chiếu fields còn lại.
7. Lặp lại từng transformation **theo thứ tự**, đặc biệt sau Labels to fields, Merge/Join và Rename.
8. Thử Single/Multi/All; ghi số fields/rows còn lại, kiểm tra null và Time.
9. Mở **Query inspector** để xem query gửi tới data source và latency; nó giúp phân biệt **nguồn bị lọc** với **output bị lọc**, nhưng không phải mọi version hiển thị toàn bộ text nội suy bên trong transformations ở đây.
10. Lưu dashboard, reload và kiểm tra lại với các lựa chọn biến; nếu có provisioning, xuất cấu hình từ phiên bản đích theo quy trình tổ chức.

### Bảng kiểm input và output

| Trạng thái | Input đã biết | Output mong đợi |
|---|---|---|
| Source environment = staging | 4 hàng, fields service/request_rate/error_ratio/p95_seconds/owner | 4 hàng staging |
| KPI field = error_ratio | 4 hàng staging, 5 fields | 4 hàng, 2 fields: service + error_ratio |
| KPI field = p95_seconds | Cùng input | 4 hàng, 2 fields: service + p95_seconds |
| KPI field = error_ratio + p95_seconds | Cùng input | 4 hàng, 3 fields |
| Focus service = checkout | 4 hàng staging | 1 hàng checkout trước khi lọc field |
| Focus service = không tồn tại | 4 hàng staging | 0 hàng, cần giải thích No data rõ |

**Một phép thử PASS** khi **kết quả đúng ngữ nghĩa** và không có field quan trọng bị loại ngoài dự kiến; không chỉ khi panel không báo lỗi.

## 16. Hiệu năng và quyền: biến đổi động không thay thế query đúng

### Chi phí

Nếu backend trả 100.000 hàng và 20 cột, sau đó Filter fields by name chỉ giữ 2 cột, phần lớn chi phí truy vấn và vận chuyển dữ liệu **có thể đã phát sinh**. Hãy đo Query inspector và backend, đừng kết luận load giảm chỉ vì Table trông gọn.

Với Prometheus có hàng trăm service, lựa chọn All có thể khiến panel trả rất nhiều series rồi mới lọc theo field; cân nhắc dùng `service=~"${focus_service:regex}"` **ngay trong PromQL** khi mục tiêu là giới hạn nguồn.

### Quyền

Một variable dạng Custom chỉ hiển thị `staging` không ngăn người có quyền truy vấn source mở Explore để đọc production. Tương tự, Filter fields by name ẩn một field nhạy cảm **không phải một bước redaction**. Dữ liệu có thể đã tới trình duyệt hoặc tồn tại trong các truy vấn khác.

Để hạn chế truy cập, dùng **phân quyền Grafana/data source/backend**, lọc dữ liệu nhạy cảm ở nguồn và bảo đảm link không đưa secrets/trace attributes nhạy cảm vào URL. Đừng đặt mật khẩu, token hoặc danh sách nội bộ nhạy cảm vào dashboard variables.

### Khả năng bảo trì

Nếu dashboard do provisioning/Git quản lý, phần variables và transformations thuộc **cấu hình dashboard** cần được review cùng nhau. Khi đổi tên field, thêm service hoặc nâng cấp Grafana:

- Kiểm tra selector và default values của variables.
- Kiểm tra Filter fields by name/regex, field overrides và query labels.
- Kiểm tra thứ tự transformations, static refIds nếu có, unit và Data links.
- Test bảng KPI và các panel chi tiết trên quyền người dùng dự kiến.
- Đồng bộ trở lại nguồn cấu hình, không chỉ sửa UI rồi để lần deploy sau ghi đè.

## 17. Những lỗi thường gặp và hướng xử lý

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý |
|---|---|---|
| Chọn KPI nhưng panel trống | Giá trị variable không trùng field name | Inspect → Data, sửa Value/matcher |
| Chỉ còn cột KPI, mất tên service | From variable chỉ chọn field KPI | Dùng regex giữ `service` hoặc chọn phương án trình bày khác |
| Chọn All thì xuất hiện `owner`/`debug_payload` | Custom all value `.*` match mọi field | Bỏ wildcard rộng, dùng danh sách được duyệt |
| Chọn Multi-value chỉ hiện một field | Regex nội suy/formatter hoặc chế độ editor sai | Dùng `:regex` ở ô regex, thử danh sách một và nhiều lựa chọn |
| KPI field tên `HTTP 5xx` không match `error_ratio` | Đã đưa display text thay vì value | Tách Text/Value đúng và kiểm tra output |
| Filter data by values không còn thấy field `service` | Field bị lọc ở bước trước | Đổi thứ tự, giữ khóa cho đến khi hoàn tất lọc rows |
| Time series mất trục thời gian | Filter fields loại `Time` | Giữ Time và field numeric cần vẽ |
| Label service có trong PromQL nhưng không có field checkout | Series có field `Value` và label `service` | Dùng Labels to fields với Value field name, hoặc lọc ở query |
| Chọn KPI p95 nhưng unit vẫn là phần trăm | Field override áp chung một unit | Override theo field, kiểm tra tên sau rename |
| Chọn service checkout nhưng cả staging/prod xuất hiện | Filter rows theo service, thiếu scope environment | Thêm selector environment ở nguồn |
| Một service không có KPI bị mất khỏi panel | Field không tồn tại hoặc dữ liệu null | Phân biệt missing vs zero; xem raw result |
| Thay biến không thay panel | Transformation không tham chiếu đúng variable hoặc chưa refresh | Kiểm tra name/regex, Save/Reload, debug input/output |
| Sau Merge/Join refId filter không hoạt động | RefId đã thay đổi | Filter trước Join hoặc dùng refId ổn định khi hỗ trợ |
| Panel nhận quá nhiều data dù chỉ còn hai cột | Transformation không hạn chế query backend | Đẩy bộ lọc sang PromQL/SQL/LogQL khi cần |
| Data link sang Tempo không còn trace ID | Chọn field làm mất khóa tương quan | Giữ trace_id tới giai đoạn tạo link, thử link thật |
| Dashboard được sửa nhưng reload về cấu hình cũ | Provisioning/Git ghi đè | Chỉnh và triển khai từ nguồn được quản lý |
| Dropdown chứa giá trị field đã xóa | Biến Custom chưa cập nhật cùng schema | Sửa danh sách, kiểm tra Default/All |
| Regex tên field không khớp | Case, dấu cách, rename, escaping | Neo `^...$`, xem names tại đúng bước |
| Nhập threshold biến nhưng ô Number không nhận `$var` | Control đó không phải ô text hỗ trợ nội suy | Chuyển logic vào query hoặc đường cấu hình được hỗ trợ |

**Trình tự chẩn đoán ngắn:** biến hiện tại → query đã nội suy → raw frames → transformation trước → regex/From variable → transformation sau → field overrides/unit → data links → quyền và hiệu năng.

## 18. Bài thực hành tổng hợp: dashboard đổi KPI theo lựa chọn

**Bối cảnh:** Nhóm SRE muốn một **Table Service Health** cho staging, dùng cùng một khối dữ liệu hợp lệ và cho người xem đổi KPI hiển thị mà không nhân bản panel. Nếu có Prometheus/Loki/Tempo, phần mở rộng sẽ kết nối các tín hiệu trong môi trường lab.

### Phần A — Chuẩn bị dữ liệu và biến

1. Trong data source có thể truy vấn, xác nhận một bảng hoặc data frame có tối thiểu `service`, `request_rate`, `error_ratio`, `p95_seconds` và dữ liệu không nhạy cảm. Nếu không có bảng `service_health_current` trong hệ thật, dùng một query hoặc bộ dữ liệu lab **tương đương**, không giả định bảng SQL minh họa tồn tại.
2. Ghi tên field, type, unit và số hàng ở **Inspect → Data**. Với dữ liệu mẫu staging có **4 hàng**.
3. Tạo variable `environment` chọn staging/production, áp dụng ở query nguồn theo syntax của data source.
4. Tạo Custom variable `kpi_field`: request_rate, error_ratio, p95_seconds. Chọn Single-value và mặc định error_ratio.
5. Tạo `focus_service` phù hợp danh sách nguồn; mặc định checkout.

### Phần B — Thử From variable

6. Tạo Table panel và áp dụng Filter fields by name với **From variable = kpi_field**.
7. Đổi ba lựa chọn, ghi fields nào còn lại. Quan sát việc `service` có mất không.
8. Đưa ra quyết định: dùng panel Stat chỉ có KPI hoặc chọn regex để giữ định danh trên Table.

### Phần C — Thử regex động và Multi-value

9. Trong bản sao panel thực hành, dùng Filter fields by name ở chế độ **Regular expression**:

~~~regex
^(service|${kpi_field:regex})$
~~~

10. Chọn lần lượt request_rate, error_ratio, p95_seconds. Kiểm tra mỗi lần luôn có `service` và một KPI.
11. Bật Multi-value, chọn error_ratio + p95_seconds: kết quả mong đợi **3 cột**, dữ liệu có đơn vị hợp lệ.
12. Bật Include All nhưng **không** đặt Custom all value `.*` một cách vô thức. Kiểm tra chính xác các fields được giữ.
13. Thêm một field không nằm trong danh mục `debug_note` vào data frame lab (nếu có thể) và xác minh All không tự làm lộ nó. Không sửa dữ liệu ngoài phạm vi thực hành khi không có quyền.

### Phần D — Kết hợp lọc hàng

14. Tạo Filter data by values trước Filter fields by name: Include + Regex trên field `service` với:

~~~regex
^${focus_service:regex}$
~~~

15. Chọn checkout, payment và cả hai. Kiểm tra số hàng; với dữ liệu staging minh họa là **1, 1, 2**.
16. Đổi thứ tự hai transformations trong bản sao lab để quan sát sai khác; khôi phục đúng thứ tự.
17. Thử focus_service không tồn tại; phân biệt **0 hàng** do lọc với **query nguồn No data**.

### Phần E — Mở rộng metrics, logs, traces

18. Với Prometheus thật, viết PromQL có selector environment/service phù hợp, kiểm tra `Labels to fields` chỉ khi cần field theo service.
19. Với Loki thật, lấy JSON logs đã parse; nếu muốn chọn field hiển thị theo variable, **giữ Time, Service và khóa trace** cần thiết cho điều tra.
20. Nếu có Tempo và trace ID hợp lệ, thử data link tới trace; ghi rõ lý do nếu không thể mở do sampling/retention hoặc quyền.
21. Mở Query inspector và Debug transformation để xác nhận **chỗ dữ liệu bị lọc**; đo sơ bộ độ trễ khi chọn một giá trị so với All.

### Phần F — Nghiệm thu và bàn giao

22. Lưu dashboard, reload, thử tất cả giá trị và kiểm tra thứ tự transformations/overrides còn nguyên.
23. Đổi Environment sang production rồi quay về staging; xác nhận không trộn dữ liệu giữa hai môi trường.
24. Kiểm tra unit: error_ratio theo percent (0–1), p95_seconds theo seconds, request_rate theo requests/second.
25. Nếu dashboard được provisioning, ghi thay đổi vào cấu hình nguồn trong phạm vi được phép và kiểm thử sau triển khai.

### Bảng bằng chứng cần nộp

| Bằng chứng | Tiêu chí đạt |
|---|---|
| Input data frame | Có tên/type/đơn vị các field; biết số hàng ở nguồn |
| Biến KPI field | Value trùng chính xác field name có thật |
| From variable | Chỉ được field lựa chọn; nêu giới hạn giữ ID/Time |
| Regex chọn field | Giữ `service` và KPI đã chọn; không match field lạ |
| Multi-value/All | Chọn nhiều KPI đúng; không tự mở rộng `.*` ngoài danh mục |
| Filter hàng | Focus service chọn đúng hàng trong scope |
| Thứ tự transformations | Lọc rows trước khi bỏ field điều kiện; giữ Time/ID cần thiết |
| Prometheus/Loki (nếu có) | Biết biến trong query khác biến trong transformation |
| Định dạng số | KPI nào dùng unit đó; không nhầm giây, ms và phần trăm |
| Debug | Có input/output hoặc ảnh/bảng trước và sau một transformation |
| Hiệu năng/quyền | Không coi ẩn field là giảm tải chắc chắn hay bảo mật |
| Readback | Chọn lại biến và reload vẫn đúng |

### Câu hỏi tự đánh giá

1. Vì sao dùng `$kpi_field` trong transformation không có nghĩa Grafana đã đổi query backend?
2. Phân biệt **From variable** với **regex chứa biến** trong Filter fields by name.
3. Khi kpi_field=error_ratio và cần giữ tên dịch vụ, vì sao regex phải có cả `service`?
4. Với Multi-value chọn error_ratio + p95_seconds, số fields đầu ra được kỳ vọng là bao nhiêu nếu có thêm cột service?
5. Vì sao đặt Custom all value `.*` có thể làm lộ nhiều fields hơn dự định?
6. Tại sao một label Prometheus `service="checkout"` không nhất thiết là field tên checkout?
7. `Labels to fields` có vai trò gì trước khi lọc field theo service?
8. Nếu Filter fields by name bỏ field Time, điều gì có thể xảy ra với Time series?
9. Nếu muốn lọc checkout thuộc staging chứ không phải production, phải bảo đảm điều kiện nào ở query hoặc pipeline?
10. Unit của error_ratio=0.024 là gì nếu hiển thị 2,4%?
11. Nếu chọn p95_seconds mà panel vẫn để Percent, nên sửa biến, query hay field options?
12. Khi một giá trị biến không còn khớp field nào, làm sao phân biệt query No data với filter đã bỏ mọi field?
13. Vì sao biến trong một ô nhập số không được bảo đảm hỗ trợ như một ô regex text?
14. Filter fields by name đã loại owner khỏi Table. Điều đó có chứng minh backend không trả owner không?
15. Khi muốn giảm tải Prometheus, dùng selector trong PromQL hay lọc trường sau query sẽ hợp lý hơn?
16. Sau Rename/Merge, tại sao một regex hoặc refId filter có thể ngừng khớp?
17. Vì sao một data link sang Tempo cần thử với trace ID hợp lệ và đủ quyền?
18. Nếu làm dashboard có provisioning, cần kiểm tra lại những gì sau khi sửa variable?

## 19. Checklist triển khai trong dashboard vận hành

1. **Viết mục tiêu chính xác:** chọn field, hàng, toàn bộ query hay chỉ đổi display?
2. **Chọn một nguồn dữ liệu đúng:** labels, kiểu field và đơn vị phải được xác minh.
3. **Đặt variables rõ tên:** tên kỹ thuật, display label, Current value, Single/Multi/All.
4. **Dùng From variable khi chọn field tường minh**, regex khi cần giữ field khóa/Time cùng các KPI động.
5. **Giữ danh sách lựa chọn được duyệt:** không mở wildcard All quá rộng.
6. **Nội suy đúng ngữ cảnh:** `:regex` cho regex, `:sqlstring` cho SQL, không trộn formatter.
7. **Giữ scope ở nguồn:** environment/cluster/service phải không bị trộn ngoài ý định.
8. **Đặt transformations theo đúng thứ tự:** field cần cho lọc/tính/link phải tồn tại tới lúc sử dụng.
9. **Không làm sai unit:** requests/s, percent (0–1), seconds khác nhau về ngữ nghĩa.
10. **Xử lý null và No data rõ:** không gán thiếu telemetry thành 0 hoặc healthy.
11. **Kiểm tra mọi trạng thái biến:** Single, Multi, All, giá trị không tồn tại, reload và thay time range.
12. **Debug từng bước:** input/output của transformations và query nguồn phải có bằng chứng.
13. **Đo tải thật:** lọc ở frontend không mặc định giảm truy vấn backend.
14. **Không coi field ẩn là bảo mật:** giới hạn dữ liệu và phân quyền ở nguồn.
15. **Kiểm thử liên tín hiệu:** data links sang Loki/Tempo giữ đúng service, thời gian và quyền.
16. **Bảo trì cấu hình:** nếu dùng dashboard JSON/provisioning/Git, cập nhật và kiểm tra lại toàn bộ variables, transformations và overrides.

**Ghi nhớ:** Biến dashboard trong transformation hữu ích nhất khi nó **điều khiển một thay đổi hiển thị có chủ đích trên dữ liệu đã được hiểu rõ**. Hãy biết field nào đang được chọn, biến được nội suy thành gì, transformation chạy tại bước nào và điều gì **không** thay đổi ở query nguồn. Một dashboard tốt cho phép người trực ca đổi góc nhìn linh hoạt mà vẫn giữ đúng đơn vị, phạm vi, dữ liệu và đường đi điều tra.

### Tài liệu tham khảo chính thức

- [Grafana — Transform data: Dashboard variables in transformations, Filter fields by name và Debug](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/).
- [Grafana — Variable syntax and advanced formatting](https://grafana.com/docs/grafana/latest/dashboards/variables/variable-syntax/).
- [Grafana — Add variables, Multi-value và Include All](https://grafana.com/docs/grafana/latest/dashboards/variables/add-template-variables/).
- [Grafana — Query and transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/).
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-overrides/).
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/).
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/).
