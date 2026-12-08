# Phân biệt liên kết điều hướng với action gọi API

Trên dashboard Grafana theo dõi dịch vụ `checkout`, người trực thấy tỷ lệ HTTP 5xx tăng và bấm vào một điểm trên biểu đồ. Từ đây có thể xảy ra hai thao tác nhìn giống nhau vì đều bắt đầu bằng cú nhấp chuột:

- **Mở một dashboard chi tiết, Explore Loki hoặc trace Tempo** để đọc thêm dữ liệu của đúng dịch vụ và khoảng thời gian: đây là **liên kết điều hướng**.
- **Gửi một HTTP request tới API** của hệ thống vận hành để ghi nhận sự kiện, yêu cầu thao tác hoặc thay đổi trạng thái: đây là **action gọi API**. Một action có thể có tác dụng phụ, quyền truy cập và rủi ro hoàn toàn khác việc mở trang.

Không nên biến một cú nhấp trên dashboard giám sát thành thao tác thay đổi sản xuất chỉ vì nó “thuận tiện”. Người thiết kế phải phân biệt **đi đâu để xem?** với **gửi lệnh gì để làm?**, rồi đặt kiểm soát kỹ thuật và trải nghiệm tương ứng.

Bài thuộc chương **Liên kết tương tác** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Trong phạm vi module, Grafana dùng để thiết kế dashboard truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Trọng tâm bài này là **liên kết điều hướng và action gọi API**, cách truyền ngữ cảnh từ visualization, những điều kiện an toàn và cách thử nghiệm không gây thay đổi ngoài ý muốn.

Sau bài học, bạn có thể:

- Phân biệt **data link, panel link, dashboard/navigation link** với **action gửi request tới API** theo mục đích và hành vi.
- Hiểu vì sao **HTTP method không phải tiêu chí duy nhất** để kết luận một thao tác chỉ đọc hay thay đổi trạng thái.
- Truyền đúng **service, environment, time range, trace ID** vào đường dẫn, phân biệt dashboard variables với field/series variables.
- Thiết kế liên kết giữa metrics → logs → traces có đúng nguồn dữ liệu, thời gian và phạm vi.
- Nhận diện yêu cầu về **authorization, browser CORS, CSRF, xác nhận thao tác, idempotency, audit và quyền tối thiểu** khi cấu hình API action.
- Kiểm tra khả năng hỗ trợ Actions theo **Grafana version, visualization và quyền cấu hình**; không mặc định mọi panel đều có cùng tính năng.
- Viết checklist, kịch bản kiểm thử và quy trình xử lý lỗi “click được nhưng link/action sai ngữ cảnh”.

## 1. Hai thao tác có vẻ giống nhau nhưng khác mục đích

| Tiêu chí | Liên kết điều hướng (navigation) | Action gọi API |
| --- | --- | --- |
| **Câu hỏi** | “Tôi cần mở đâu để **xem thêm**?” | “Tôi muốn **yêu cầu hệ thống thực hiện** điều gì?” |
| **Kết quả kỳ vọng** | Mở dashboard, Explore, trace, trang tài liệu hoặc tài nguyên để đọc | Gửi request tới API endpoint; nhận success/error/response |
| **Ví dụ Grafana** | Data link từ điểm p95 sang Explore, panel link tới runbook | Action gọi một endpoint trong môi trường lab để ghi nhận yêu cầu |
| **Ngữ cảnh truyền đi** | URL parameters, variable values, timestamp, trace ID | URL, method, headers, payload/query parameters được cấu hình |
| **Quyền** | Quyền xem trang đích và data source/tenant | Quyền gọi endpoint và, nếu có, quyền thực hiện tác vụ mà endpoint cho phép |
| **Tác dụng phụ** | Nên là chỉ đọc hoặc điều hướng; đích web vẫn có thể có hành vi riêng | Có thể đọc, tạo, cập nhật hoặc yêu cầu thực hiện lệnh tùy hợp đồng API |
| **Kiểm thử thành công** | Mở đúng đích, đúng bộ lọc và thời gian, dữ liệu không bị đổi | Request đúng phương thức/body/auth; backend xác nhận và trạng thái được ghi nhận đúng |
| **Rủi ro chính** | Sai bộ lọc, mất thời gian, link hỏng, lộ thông tin trong URL | Thực hiện nhầm tác vụ, gọi lặp, vượt quyền, lộ thông tin, CORS/CSRF/auth |
| **Khả năng làm lại** | Người xem thường có thể mở lại để điều tra | Gọi lại có thể tạo tác dụng phụ thêm; cần thiết kế idempotency/retry |

**Lưu ý:** một thao tác điều hướng cũng có thể gây HTTP GET để tải trang; một action cũng có thể dùng HTTP GET để đọc dữ liệu. Vì vậy **“có HTTP request hay không” không phải ranh giới**. Phân loại dựa trên **ý định, cơ chế sử dụng, hợp đồng endpoint và tác dụng phụ thực tế**.

### 1.1. Sơ đồ quyết định

```mermaid
flowchart TD
    U["Người trực chọn đối tượng trong Grafana"] --> Q{"Muốn xem thêm hay yêu cầu thao tác?"}
    Q -->|Xem thêm| N["Navigation link"]
    N --> D["Dashboard / Explore / Runbook / Tempo"]
    D --> V["Xác minh dịch vụ, thời gian, quyền"]
    Q -->|Gọi chức năng hệ thống| A{"Endpoint có side effect?"}
    A -->|Không| R["Read-only API: cân nhắc cách trình bày và auth"]
    A -->|Có / Chưa rõ| S["Quy trình thay đổi: quyền, xác nhận, audit, idempotency"]
    R --> G["Action (nếu Grafana hỗ trợ) hoặc trang đích"]
    S --> G
    G --> P["Kiểm tra request/response và hậu quả"]
```

Khi tính năng Actions không được phiên bản/visualization hỗ trợ hoặc endpoint yêu cầu quy trình phê duyệt phức tạp, lựa chọn an toàn có thể là **điều hướng đến một công cụ có cơ chế xác thực, xác nhận và audit đầy đủ**, thay vì cố thực hiện tác vụ trực tiếp từ Grafana.

## 2. Những loại liên kết điều hướng thường dùng trong Grafana

Grafana có nhiều cách đưa người xem tới thông tin liên quan. Tên menu/tùy chọn có thể thay đổi theo phiên bản và visualization; hãy xác minh trên instance đang dùng.

### 2.1. Data link: điều hướng từ một điểm hoặc giá trị dữ liệu

**Data links** thường được gắn vào các trường/điểm/hàng của visualization và có thể sử dụng **giá trị của điểm, field, series, labels và dashboard variables** ở nơi Grafana hỗ trợ. Ví dụ, trong Table “Dịch vụ có lỗi”, người trực chọn hàng checkout để mở dashboard chi tiết đã lọc service.

Data link phù hợp khi cần ngữ cảnh **gắn với hàng/điểm đã chọn**, như:

- Dịch vụ có 5xx tăng trong Table.
- Một timestamp có p95 cao trên Time series.
- Một pod hoặc instance có lỗi trong State timeline.
- Một dòng log có `trace_id` để mở trace chi tiết.

Không mặc định data link của mọi visualization đều có cùng tập variables: biến dữ liệu điểm, series, field và biểu thức time range có thể khác theo loại panel. Kiểm tra menu link thực tế và giá trị đã nội suy.

### 2.2. Panel link: đi từ panel tới nguồn tham khảo chung

**Panel links** thường đặt ở mức panel, không nhất thiết phụ thuộc điểm dữ liệu được bấm. Ví dụ:

- Mở runbook xử lý lỗi 5xx của hệ thống.
- Mở một dashboard phụ liên quan tới panel hiện tại.
- Mở trang tài liệu về ngưỡng SLO, mapping metrics hoặc quy trình trực.

Vì panel link có thể thiếu **ngữ cảnh của một data point cụ thể**, không nên giả định nó tự có `trace_id` hoặc timestamp của điểm được click. Nếu cần link theo từng trace, hãy dùng cơ chế data link có giá trị từ hàng/field được chọn hoặc cơ chế truy vết được nguồn hỗ trợ.

### 2.3. Dashboard link: điều hướng giữa các dashboard

**Dashboard links** giúp tạo liên kết tới dashboard khác, URL ngoài hoặc danh sách dashboard theo cơ chế được Grafana hỗ trợ. Chúng có thể giữ **khoảng thời gian và template variable values** tùy cấu hình.

Ví dụ một dashboard tổng quan:

```text
Service overview
  ├── Dashboard: HTTP errors & latency
  ├── Dashboard: Kubernetes workloads
  └── Dashboard: Database dependencies
```

Nếu nguồn dùng biến Name `app`, đích dùng Name `service`, không phải cứ bật “include variables” là liên kết được ánh xạ tự động. Đường dẫn đích phải dùng **Name của biến đích** và **Value mà backend đích hiểu**.

### 2.4. Explore và trace link: truy vấn để đọc bằng chứng

Từ metrics, người trực có thể dùng liên kết tới:

- **Explore Prometheus:** mở một query hoặc điều tra series tại một khoảng thời gian.
- **Explore Loki:** tìm logs cùng service/environment và khoảng tăng lỗi.
- **Tempo trace detail:** mở một trace ID cụ thể có thật, đúng data source/tenant.
- **Runbook:** xem bước chẩn đoán và quy định escalation.

Đây là các bước **điều hướng phục vụ điều tra**, không mặc định thực hiện lệnh lên hạ tầng. Tuy nhiên, URL tới Explore có thể mang query, biến hoặc thông tin nhạy cảm; vẫn phải giữ nguyên tắc chia sẻ tối thiểu.

## 3. Truyền ngữ cảnh trong navigation link

Một link hữu ích không chỉ mở đúng màn hình: nó phải giữ **đối tượng, thời gian và nguồn** của điểm đang điều tra.

### 3.1. Bốn thành phần phải có

| Thành phần | Ví dụ | Lỗi dễ mắc |
| --- | --- | --- |
| Định danh đối tượng | `service=checkout`, `environment=prod` | Truyền chữ hiển thị “Checkout API” khi backend cần `checkout` |
| Khoảng thời gian | `from`, `to`, timezone | Đích dùng “Last 15 minutes” dù sự cố xảy ra hôm qua |
| Data source / tenant | UID của Loki/Tempo/Prometheus đích | Chuyển sang nguồn staging hoặc tenant khác |
| Vị trí trong dữ liệu | Timestamp, route, trace ID, span ID khi hợp lệ | Mở toàn bộ log tháng thay vì đúng request |

Với service observability, liên kết từ panel lỗi của checkout phải có thể giải thích: **“Tôi đang đọc log/trace của checkout trong production, vào đúng cửa sổ lỗi”**.

### 3.2. Name, Label, Text, Value của biến dashboard

Giả sử variable:

```text
Name: app
Label: Dịch vụ
Selected Text: Checkout API
Selected Value: checkout
```

Dashboard đích có Name `service` và `environment`. URL mang giá trị tĩnh minh họa:

```text
https://grafana.example.test/d/service-detail/example
  ?var-service=checkout
  &var-environment=prod
  &from=1794009600000
  &to=1794013200000
```

Đây là **mẫu cấu trúc để học**, đã xuống dòng cho dễ đọc; không phải đường dẫn trực tiếp có thật. Các số `from/to` minh họa dạng Unix epoch **milliseconds**, không dùng chúng như mốc sự cố thực. Khi triển khai, hãy dùng URL do Grafana hỗ trợ và xác nhận đúng dashboard UID, encoding, biến đích và thời gian. Đừng quên **URL encoding** các ký tự như khoảng trắng, `&`, `?`, `#` hoặc dấu phân cách trong Value.

**Không dùng Label của biến để tạo `var-...`.** Tham số `var-service` là theo **Name ở dashboard đích**, không phải chữ “Dịch vụ” trên giao diện. Nếu đích dùng Name `app`, key phải là `var-app`. Nếu Value cần ánh xạ từ `checkout` sang `checkout-api`, phải có quy tắc mapping rõ ràng; không tự thay bằng `:text`.

### 3.3. Variables trong link: không phải mọi biến đều giống nhau

| Phạm vi | Ví dụ cú pháp Grafana thường gặp | Vai trò |
| --- | --- | --- |
| Dashboard variable | `${service}`, `${service:text}` | Giá trị đã chọn ở dashboard |
| Giá trị điểm được chọn | `${__value.raw}` | Giá trị thô của điểm/field khi được hỗ trợ |
| Timestamp của điểm | `${__value.time}` | Mốc gắn với điểm trong một số visualization |
| Thông tin field | `${__field.name}` | Tên field đang chọn khi có context |
| Label của field | `${__field.labels.service}` | Giá trị nhãn `service` nếu field có label tương ứng |
| Field khác cùng hàng | `${__data.fields["trace_id"]}` | Giá trị field `trace_id` trong context row khi được hỗ trợ |
| Khoảng thời gian dashboard | `${__from}`, `${__to}` | Mốc From/To trong URL/time context có hỗ trợ |

Đây là **những dạng tham chiếu cần kiểm tra trong trình biên tập Data links của Grafana đang dùng**. Không phải mọi series/field/row có đủ các variables trên, và cách nội suy/formatter có thể khác theo visualization/version. Với link sang Tempo, chỉ dùng `trace_id` **thực sự tồn tại ở dữ liệu**, không tự lấy giá trị field rate hoặc ngẫu nhiên tạo ID.

### 3.4. Multi-value và All

Nếu người dùng chọn `checkout` và `payment`, liên kết sang một dashboard có biến multi-value cần giữ **tập Values**, không chỉ chữ hiển thị “All” hoặc một chuỗi text đã ghép tùy tiện.

Một số URLs của dashboard Grafana hỗ trợ **lặp tham số `var-<name>`** để chỉ nhiều Values:

```text
?var-service=checkout&var-service=payment
```

Hãy kiểm tra phiên bản và variable options ở dashboard đích. Nếu link được xây từ **một hàng** của Table, có thể chủ ý chỉ truyền Value của **hàng đó** thay vì toàn bộ các dashboard variables. Hai hành vi trả lời câu hỏi khác nhau: “đi tới cùng tập đang chọn” và “đi tới đối tượng tôi vừa click”.

### 3.5. Thời gian của điểm và thời gian của dashboard

Nếu người trực click một điểm lỗi tại 10:05 trên dashboard có time range 24 giờ, có hai lựa chọn hợp lệ:

- **Giữ toàn bộ dashboard range** để người nhận thấy diễn biến trước và sau lỗi.
- **Thu hẹp theo điểm**, ví dụ mở cửa sổ ±5 phút quanh timestamp đã chọn nếu có cơ chế link/tính toán hợp lệ và người dùng biết đó là range mới.

Không tự gửi `from = to = timestamp` nếu Explore cần một khoảng có dữ liệu quanh điểm. Không suy rằng biến timestamp từ một field nào cũng có đơn vị milliseconds; kiểm tra nguồn/format và URL thật.

## 4. Cơ chế action gọi API

Ở những phiên bản và visualization hỗ trợ, Grafana có khả năng cấu hình **Actions** trên một số tương tác dữ liệu để gửi HTTP request tới endpoint bên ngoài. Khả năng chọn method, headers, query parameters, body, thông báo xác nhận hoặc hiển thị kết quả **phụ thuộc phiên bản, plugin và UI thực tế**.

Một action không đơn thuần “dẫn tới một URL”: nó diễn đạt một **lệnh hoặc yêu cầu tới một dịch vụ**. Ví dụ trong môi trường lab, một action có thể gửi một request để ghi nhận “đã xem sự kiện thử nghiệm”, trong khi một navigation link đưa người trực sang trang runbook để tự quyết định bước tiếp theo.

### 4.1. Những thành phần của HTTP request

```text
HTTP method : POST
URL         : https://api.lab.example.test/observations
Headers     : Content-Type: application/json
Body        : {"service":"checkout","environment":"lab",
               "event":"acknowledge-test","source":"grafana-lab"}
Expected    : HTTP success + record ID from lab backend
```

Đây chỉ là **mẫu hợp đồng API giả định**, không phải endpoint thật. Không thực hiện request này nếu không có API lab do bạn kiểm soát. Endpoint thực tế có thể yêu cầu authentication, CSRF protection, schema và kiểm soát quyền khác. Việc một plugin cho nhập header không có nghĩa có thể hoặc nên đặt **API secret** vào dashboard.

### 4.2. HTTP method không đủ mô tả mức nguy hiểm

| Method/hành vi | Ý nghĩa HTTP thông thường | Quy tắc khi thiết kế action |
| --- | --- | --- |
| **GET** | Dự kiến chỉ đọc theo semantics HTTP | Không gọi GET tới endpoint có tác dụng xóa/đổi trạng thái; tránh thiết kế backend vi phạm tính an toàn |
| **POST** | Gửi dữ liệu hoặc yêu cầu xử lý | Có thể tạo, thực hiện lệnh, hoặc chỉ đọc tùy API; cần hiểu side effect |
| **PUT** | Cập nhật/thay thế theo hợp đồng endpoint | Cần chính sách quyền và retry/idempotency rõ |
| **PATCH** | Cập nhật một phần | Không giả định mọi Actions UI/plugin hỗ trợ |
| **DELETE** | Yêu cầu xóa | Tác vụ nhạy cảm; dùng công cụ được kiểm soát thay vì một click vô tình |

Một **action GET** tới API chỉ đọc vẫn là *action* nếu UI gửi request để nhận dữ liệu; một **navigation link** tới trang web cũng có GET để tải trang. Không dùng method làm tiêu chí duy nhất. Đối với mọi endpoint có side effect, phải có cơ chế phòng thao tác nhầm và đảm bảo người gọi có quyền.

### 4.3. Khác nhau giữa request được gửi và tác vụ đã hoàn thành

Một request trả HTTP `200` hoặc `202 Accepted` không nhất thiết có nghĩa tác vụ nghiệp vụ đã hoàn tất:

- `200 OK` có thể là kết quả thành công của thao tác được API định nghĩa.
- `201 Created` có thể báo tài nguyên mới được tạo.
- `202 Accepted` có thể chỉ xác nhận **đã nhận yêu cầu xử lý bất đồng bộ**, chưa hoàn thành.
- `4xx` có thể liên quan payload sai, thiếu quyền hoặc request trùng theo hợp đồng API.
- `5xx` có thể là lỗi phía backend; **không tự retry các thao tác có side effect** nếu chưa biết trạng thái request đầu đã được xử lý hay chưa.

Nếu người trực cần biết “đã thao tác xong chưa?”, backend phải cung cấp **trạng thái xác minh** hoặc dẫn người dùng tới công cụ hiển thị tiến trình. Dashboard không nên hiện thông điệp “đã hoàn tất” chỉ vì click đã được thực hiện.

## 5. Bảng so sánh theo một ca trực thật

Giả sử Time series có điểm 5xx ratio tăng của `checkout` trong production:

| Ý định của người trực | Cách làm hợp lý | Vì sao |
| --- | --- | --- |
| Xem requests/s và latency cùng service | Dashboard link/data link | Điều hướng sang dữ liệu đọc thêm |
| Đọc log lỗi trong khoảng 10:00–10:10 | Data link tới Explore Loki | Giữ service, environment, From–To |
| Mở một trace của request lỗi | Data link từ log có `trace_id` tới Tempo | Theo đúng định danh sự kiện |
| Đọc quy trình xử lý 5xx | Panel link tới runbook | Không cần tác dụng phụ |
| Tra trạng thái một ticket hiện có | Navigation tới hệ thống ticket hoặc read-only API đã được bảo vệ | Mục tiêu là xem thông tin, không sửa |
| Tạo yêu cầu xử lý thử nghiệm trên môi trường lab | Action (nếu hỗ trợ) hoặc đi tới công cụ chuyên dụng | Phải có backend, quyền, xác nhận và audit |
| Yêu cầu rollback/restart dịch vụ production | Ưu tiên công cụ thay đổi chuyên dụng có approval/guardrails | Không biến một điểm trên biểu đồ thành lệnh thay đổi hệ thống |
| “Acknowledge” sự cố trong hệ thống bên ngoài | Action có kiểm soát hoặc điều hướng tới hệ thống sự cố | Side effect dù không tác động trực tiếp server |

**Không nên xem Grafana visualization là bảng điều khiển quyền lực mặc định.** Quyền xem một dashboard không đồng nghĩa quyền restart service, cập nhật ticket hoặc tạo yêu cầu cho môi trường production.

## 6. Bảo mật: action không thừa hưởng quyền của dashboard

Một dashboard được chia sẻ cho nhóm trực có thể hiển thị thông tin từ nhiều hệ thống. Nhưng quyền **xem dữ liệu** và quyền **thực hiện hành động** là hai quyền khác nhau.

### 6.1. Phân quyền ở nơi tác vụ thật sự được thực hiện

Ví dụ:

```text
Người dùng: chỉ có quyền xem dashboard Grafana
Dashboard: có nút action "ghi nhận xử lý"
API đích: phải tự xác thực và kiểm tra quyền người gọi
Kết quả: từ chối nếu người dùng không có quyền ghi nhận
```

Ẩn nút trong Grafana, giấu URL trong panel JSON hoặc giới hạn một dropdown **không thay thế** authorization ở API. Backend phải tự trả lời: “Người gọi này có được làm tác vụ này với service và environment này tại thời điểm này không?”

Áp dụng **least privilege**:

- Cấp quyền chỉ đọc cho mục tiêu điều tra khi có thể.
- Tách quyền ghi nhận sự cố khỏi quyền thay đổi dịch vụ.
- Tách quyền lab/staging khỏi production.
- Không tin `service`, `tenant` hay `environment` trong request chỉ vì chúng đến từ Grafana; chúng là **đầu vào phía client**, phải xác minh.
- Không dựa vào biến dashboard ẩn để ngăn người xem chọn tài nguyên ngoài phạm vi.
- Với endpoint có tác dụng hệ thống, cần chính sách theo người dùng/role/tài nguyên, và quy trình phê duyệt nếu tổ chức yêu cầu.

### 6.2. CORS không phải cơ chế phân quyền

Nếu action phát request từ trình duyệt tới API khác origin, **Cross-Origin Resource Sharing (CORS)** có thể ảnh hưởng việc request được gửi hoặc phản hồi có thể đọc được. Khi phương thức, headers hoặc content type kích hoạt **preflight**, trình duyệt có thể gửi request `OPTIONS` và chỉ tiếp tục theo chính sách CORS của API.

Những điểm dễ nhầm:

1. **CORS blocked** không có nghĩa người dùng không có quyền backend; đó có thể là chính sách trình duyệt/origin chưa cho phép tình huống request.
2. **CORS allowed** không chứng minh request an toàn hay người dùng được phép tác vụ.
3. Chỉ thêm header `Access-Control-Allow-Origin` phía client **không giải quyết** CORS: server đích phải cấu hình response phù hợp.
4. Các trường hợp credentialed cross-origin request có quy tắc cookie/headers riêng; không mặc định cookie Grafana được gửi cho API ngoài domain.
5. Nếu một tích hợp/plugin gửi request qua server/proxy thay vì browser, hành vi CORS và yêu cầu chống SSRF sẽ khác; cần xác minh **đường thực thi thực tế**.

Không vô hiệu hóa bảo vệ trình duyệt hoặc cấu hình wildcard CORS quá rộng chỉ để một action chạy được.

### 6.3. CSRF và thao tác thay đổi trạng thái

**Cross-Site Request Forgery (CSRF)** là rủi ro khi trình duyệt gửi một request được xác thực ngoài ý muốn. Backend thay đổi trạng thái cần kiểm soát phù hợp như:

- Không dùng **GET** làm thao tác thay đổi trạng thái.
- Kiểm soát authorization cho từng đối tượng.
- Chính sách cookie `SameSite` và yêu cầu CSRF token / Origin check khi kiến trúc dựa trên cookie cần.
- Tái xác thực hoặc xác nhận bổ sung cho tác vụ nhạy cảm theo chính sách tổ chức.
- Chống thao tác được nhúng hoặc gọi từ trang ngoài không được ủy quyền.

Các kiểm soát cụ thể phụ thuộc kiến trúc auth; Grafana không tự thay thế các biện pháp bảo vệ endpoint chỉ vì request bắt đầu từ một visualization.

### 6.4. Đừng đặt bí mật vào dashboard

Không đặt **API keys, bearer tokens, mật khẩu, session cookies hoặc secrets** vào:

- URL query parameters của data link.
- Body/header của action nếu những cấu hình đó có thể bị người xem nhìn thấy hoặc xuất theo dashboard JSON.
- Custom variables, hidden variables hay field mappings.
- Tên service “thân thiện” hoặc panel description để tránh kiểm soát truy cập.

Dashboard có thể được export/provisioned, quyền đọc cấu hình có thể rộng, và URL có thể bị lưu trong browser history, log của reverse proxy hoặc ticket. Những giá trị được nội suy từ dữ liệu cũng có thể chứa thông tin nhạy cảm.

Nếu API cần credential, hãy dùng một **cơ chế tích hợp được hỗ trợ và kiểm soát ở tầng thích hợp**, đảm bảo credential không được phát tán cho người xem, có rotation và audit. Đừng tự tạo một proxy công khai bỏ qua xác thực chỉ để action hoạt động.

### 6.5. Endpoint có được gọi từ phía nào?

Không phải mọi phiên bản Grafana, plugin hoặc loại Action đều dùng cùng một đường thực thi. Trước khi kết luận CORS/auth, ghi rõ:

| Câu hỏi | Tác động |
| --- | --- |
| Request đi trực tiếp từ **browser** hay qua **Grafana/plugin backend**? | CORS, địa chỉ mạng đích, credential, log và chính sách proxy khác nhau |
| Người dùng có thể xem URL/header/body của action không? | Quyết định điều gì không được đặt vào cấu hình |
| Endpoint có chỉ cho phép hostname/path cụ thể không? | Giảm rủi ro gọi sai đích/SSRF ở tầng server |
| API xác thực **ai**? | Không dùng chung quyền ghi mạnh cho mọi người xem dashboard |
| Request timeout/retry ra sao? | Tác vụ có side effect cần chống gọi trùng |
| API ghi audit theo người dùng và request ID không? | Cần cho điều tra và trách nhiệm |

Nếu việc gọi API đòi hỏi nhiều chính sách bảo mật hoặc phê duyệt, một navigation link tới **hệ thống nghiệp vụ chuyên dụng** thường là thiết kế tốt hơn.

## 7. Tính an toàn của thao tác: xác nhận, idempotency và audit

Một action có khả năng thay đổi trạng thái phải được thiết kế như một **quy trình vận hành**, không chỉ như một đường link.

### 7.1. Xác nhận rõ tác vụ, đối tượng và môi trường

Thông điệp xác nhận (nếu UI/action hỗ trợ hoặc qua công cụ đích) nên giúp người dùng kiểm tra:

```text
Hành động: Ghi nhận sự kiện thử nghiệm
Môi trường: lab
Dịch vụ: checkout
Đối tượng: event ID được chọn
Tác dụng: tạo một bản ghi lab; không thay đổi workload
```

“Bạn có chắc không?” là lời xác nhận quá mơ hồ khi payload thực tế có thể trỏ sang production do một biến sai. Với tác vụ nhạy cảm, **xác nhận trong cùng giao diện không thay thế approval ở backend**.

### 7.2. Idempotency: bấm hai lần có tạo hai tác vụ không?

Một request có thể được gửi lại vì:

- Người dùng nhấp hai lần.
- Trình duyệt mất phản hồi và người dùng nhấn lại.
- Hạ tầng retry khi timeout.
- Dashboard refresh hoặc một cơ chế phía client bị cấu hình sai.

Với API ghi, backend nên có **idempotency key** hoặc quy tắc chống trùng phù hợp. Ví dụ request chứa một `incident_id` và một `operation_id` duy nhất, endpoint đảm bảo cùng operation không tạo tác vụ mới khi lặp lại. Cách này cần được xây dựng **tại backend**, không chỉ kiểm tra một nút đã được nhấn trên giao diện.

**Lưu ý:** POST không tự idempotent; PUT thường được thiết kế idempotent theo semantics HTTP nhưng vẫn phải xem hợp đồng API thực tế. Thao tác “tăng một bộ đếm” hoặc “tạo một ticket mới” gọi lại có thể sinh thay đổi mới nếu không có chống trùng.

### 7.3. Request ID, audit và theo dõi tiến trình

Với action quan trọng, log backend nên ghi:

- Ai gọi và thông qua cơ chế auth nào (theo chính sách bảo vệ dữ liệu).
- Khi nào, nguồn action/đường đi, request hoặc correlation ID.
- Tác vụ và đối tượng được yêu cầu, với service/environment/tenant.
- Kết quả authorization và validation.
- Trạng thái nhận yêu cầu, tiến trình và kết quả cuối.
- Lý do từ chối và dữ kiện rollback khi có.

Không log bí mật; có thể cần redaction theo chính sách. Với `202 Accepted`, cung cấp **đường dẫn xem trạng thái** thay vì hiển thị thông báo thành công cuối cùng ngay lập tức.

### 7.4. Điều gì xảy ra khi mất phản hồi?

```mermaid
flowchart TD
    C["Người dùng xác nhận action"] --> R["Gửi request có operation ID"]
    R --> B{"Backend nhận được?"}
    B -->|Không rõ do timeout| X["Tra trạng thái bằng operation ID"]
    B -->|Có| A{"Được phép và hợp lệ?"}
    A -->|Không| E["Hiển thị lỗi; không tuyên bố hoàn tất"]
    A -->|Có| S["Ghi audit và xử lý"]
    S --> T{"Đã hoàn tất?"}
    T -->|Chưa| P["Đang xử lý; mở trang trạng thái"]
    T -->|Rồi| F["Xác minh trạng thái cuối"]
    X --> T
```

**Không tự retry một side-effect action sau timeout** khi chưa xác minh trạng thái request đầu hoặc chưa có idempotency. Đây là điểm khác căn bản với việc người xem mở lại một dashboard điều tra.

## 8. Gắn action với một hàng/điểm: cần chuẩn hóa payload

Nếu một visualization hỗ trợ Actions với dữ liệu được nội suy, người thiết kế cần đảm bảo payload lấy **đúng trường dữ liệu**, không phải chữ tình cờ hiển thị trên màn hình.

Giả sử Table trong môi trường lab có:

| service_id | service_name | environment | event_id | error_ratio |
| --- | --- | --- | --- | ---: |
| `checkout` | Checkout API | `lab` | `evt-1001` | 0.08 |
| `inventory` | Inventory API | `lab` | `evt-1002` | 0.03 |

API lab định nghĩa (giả định) lệnh ghi nhận một sự kiện:

```http
POST /v1/lab-observations HTTP/1.1
Host: api.lab.example.test
Content-Type: application/json

{
  "event_id": "evt-1001",
  "service_id": "checkout",
  "environment": "lab",
  "kind": "acknowledge-test"
}
```

**Không phải mọi Action UI cho phép nhập body hoặc cùng cú pháp nội suy từ Table.** Ở nơi có hỗ trợ dynamic field values, người tạo có thể ánh xạ `event_id` và `service_id` từ **hàng được click**. Cần xác minh body/request thực trước khi sử dụng; nếu một panel chỉ hỗ trợ link mà không hỗ trợ action, dùng công cụ đích thay vì cố biến data link thành API mutation.

### 8.1. Những lỗi payload thường gặp

| Lỗi | Hậu quả | Cách kiểm tra |
| --- | --- | --- |
| Dùng `service_name` thay `service_id` | API tìm sai đối tượng | So backend contract với field thực |
| Lấy `error_ratio` làm `event_id` | Sai định danh tác vụ | Kiểm tra field mapping ở hàng được click |
| Chọn cả dashboard variable `app` thay vì giá trị của hàng | Nhấp inventory nhưng request gửi checkout | Thử ít nhất hai rows khác nhau |
| Gửi số `0.08` với key `error_percent` | API hiểu 0,08% thay vì 8% | Chuẩn hóa 0–1 hay 0–100 theo schema |
| Gửi `from/to` sai đơn vị epoch | API hiểu khoảng thời gian không hợp lệ | Xác định seconds vs milliseconds |
| Dùng giá trị raw chứa ký tự đặc biệt mà không encode/escape | URL, header hoặc JSON không hợp lệ | Dùng encoder và formatter được hỗ trợ |
| Không có event ID duy nhất | Gọi lặp hoặc gửi nhầm sự kiện | Bổ sung key chuẩn và kiểm tra một–một |
| Cho field Text của người dùng tự quyết định endpoint | Có thể gửi request sai đích | Chỉ dùng endpoint allowlist/định tuyến đáng tin |

### 8.2. Không tin raw field từ telemetry là lệnh

Labels trong metrics, fields trong logs hoặc URLs có thể chứa nội dung do hệ thống bên ngoài hoặc người dùng tạo. Không dùng giá trị không đáng tin để:

- Ghép tùy ý hostname, path và method gọi endpoint nhạy cảm.
- Chèn JSON/headers mà không xác thực schema và escaping.
- Chọn tenant/cluster production từ một field mà người gọi không có quyền.
- Bỏ qua bước xác nhận vì “field đã đến từ data source”.

**Data link** cần encoding và quyền xem; **API action** cần thêm input validation và authorization độc lập. Nếu endpoint là proxy phía server, giới hạn địa chỉ đích để tránh khả năng **Server-Side Request Forgery (SSRF)** khi có đầu vào điều khiển URL.

## 9. Tình huống tương tác từ metrics → logs → traces

Mô hình khuyến nghị cho điều tra observability là **chuyển từ chỉ số tổng hợp sang bằng chứng chi tiết**, không thực hiện thay đổi trạng thái giữa các bước đọc.

### 9.1. Bước 1: từ Prometheus Time series

Panel “HTTP 5xx ratio — checkout” dùng PromQL giả định:

```promql
sum(
  rate(
    http_requests_total{
      environment="prod",
      service="checkout",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum(
  rate(
    http_requests_total{
      environment="prod",
      service="checkout"
    }[$__rate_interval]
  )
)
```

Giá trị thô của ratio là **0–1**; unit Grafana Percent (0.0–1.0) có thể hiển thị 8% khi raw = `0.08`. Điểm có lỗi tại 10:05 là **tỷ lệ dựa trên một cửa sổ rate**, không phải trace ID.

**Link phù hợp:** mở dashboard “Checkout detail” giữ service/environment và From–To, hoặc chuyển tới Explore Loki trong một khoảng quanh điểm lỗi.

### 9.2. Bước 2: tìm log liên quan

Trong Loki, LogQL minh họa:

```logql
{service_name="checkout", environment="prod"} |= "timeout"
```

Truy vấn log dùng label `service_name` thay vì `service` nếu Loki được instrument như vậy. Những log lines khớp trong khoảng có thể chứa `trace_id`, `request_id` hoặc thông điệp lỗi giúp thu hẹp giả thuyết.

**Link phù hợp:** từ một log **có trace_id hợp lệ**, mở Tempo trace tương ứng. Không truyền chuỗi `timeout` hoặc p95 làm trace ID.

### 9.3. Bước 3: mở Tempo trace detail

Trong Tempo, người trực cần đúng **Trace ID, data source UID, tenant và thời gian liên quan**. TraceQL tìm kiếm service trong phiên bản hỗ trợ có dạng minh họa:

```traceql
{ resource.service.name = "checkout" }
```

Nhưng để mở **một trace cụ thể**, dùng Trace ID thật từ log hoặc kết quả tìm trace và đường dẫn mà plugin/data source cung cấp. Một query theo service trả tập traces, không tự xác định request gây lỗi.

**Link phù hợp:** mở trace detail để xem span duration, retry và liên hệ giữa services. Đây là tác vụ đọc, không phải action gọi API nhằm restart một workload.

### 9.4. Bước 4: khi muốn thao tác vận hành

Nếu sau khi xem bằng chứng, người trực muốn mở một ticket, acknowledgement hoặc yêu cầu can thiệp:

1. Đọc runbook và chính sách thay đổi.
2. Kiểm tra sự cố có đúng production/tenant và quyền của người dùng.
3. Chọn **điều hướng đến hệ thống quản lý sự cố/thay đổi** nếu ở đó có approval và audit đầy đủ.
4. Chỉ dùng **Grafana Action** nếu endpoint và phiên bản hỗ trợ cùng một cơ chế auth/confirmation/audit/idempotency phù hợp.
5. Xem kết quả bên hệ thống nghiệp vụ; không giả định một phản hồi HTTP chứng minh hậu quả mong muốn đã hoàn thành.

Ranh giới giữa **xem bằng chứng** và **thực hiện thay đổi** cần được thể hiện rõ bằng tên nút, vị trí và thiết kế thao tác.

## 10. Cấu hình navigation link theo quy trình có thể kiểm tra

Các tên menu/controls có thể khác giữa Grafana truyền thống, phiên bản mới và từng visualization. Quy trình này là **các bước nghiệp vụ cần xác minh**, không phải khẳng định mọi instance có cùng vị trí nút bấm.

### 10.1. Chọn đúng loại link

1. **Định nghĩa đích:** dashboard, Explore, trang runbook hay trace detail?
2. **Định nghĩa nguồn context:** một điểm trên Time series, một hàng trong Table hay toàn panel?
3. Nếu cần field của hàng/điểm, ưu tiên **Data link** ở visualization hỗ trợ.
4. Nếu liên kết mang ý nghĩa chung cho cả panel, cân nhắc **Panel link**.
5. Nếu chỉ muốn lối đi từ dashboard tổng quan sang dashboard khác, cân nhắc **Dashboard link**.
6. Tạo tiêu đề link nêu rõ hành vi, ví dụ **“Mở logs của dịch vụ này”**, **“Mở trace”**, **“Xem runbook”**.
7. Thiết lập URL, variable interpolation, from/to và data source theo chức năng phiên bản hỗ trợ.
8. Lưu và **click thử từ ít nhất hai đối tượng khác nhau** rồi xác minh URL đích thực nhận.

### 10.2. Link phải chuyển đúng đối tượng

Một Table có hai hàng:

| service | 5xx ratio |
| --- | ---: |
| checkout | 8% |
| inventory | 3% |

Khi click checkout phải mở checkout, click inventory phải mở inventory. Nếu cả hai cùng mở checkout, có thể link đang dùng **dashboard variable hiện tại** thay vì **field của hàng được click**, hoặc đã hard-code service.

Với những visualization cung cấp `${__data.fields["service"]}` trong data link context, có thể dùng field đó để truyền service. Nhưng cần kiểm tra **field thật sự tên `service` còn tồn tại sau transformations**, và cách URL encoding hỗ trợ. Không suy rằng chỉ vì Table hiển thị cột “Dịch vụ” thì field nội bộ cũng tên `service`.

### 10.3. Link phải chuyển đúng time range

Giả sử người trực đang điều tra 10:00–10:15 UTC. Nếu link mở Explore với mặc định “Last 15 minutes”, người xem lúc 11:30 sẽ không thấy sự cố cũ. Với sự cố đã xảy ra, nên giữ:

```text
From: 2026-12-01T10:00:00Z
To:   2026-12-01T10:15:00Z
Time zone: UTC
Service: checkout
Environment: prod
```

Nếu chuyển sang URL parameters của dashboard Grafana, time values có thể dùng epoch milliseconds; các API ngoài Grafana có thể dùng ISO 8601 hoặc epoch seconds. **Phải chuyển đúng định dạng theo API đích**, không chỉ gửi nguyên timestamp đang hiện trong tooltip.

### 10.4. Có thể mở tab mới nhưng không được làm mất trạng thái

Một số liên kết có tùy chọn mở tab mới, giúp người trực giữ dashboard tổng quan. Đây là lựa chọn trải nghiệm, không phải yếu tố bảo mật. Dù mở cùng tab hay tab mới, vẫn phải kiểm tra:

- Người dùng có quyền xem tài nguyên đích hay không.
- Query và biến đích có nạp đúng Value.
- Đường dẫn có bị redirect làm rơi `from/to` hoặc `var-...` không.
- Data source/tenant ở trang đích có thực sự là nguồn mong muốn.
- Link có chứa thông tin nhạy cảm không nên xuất hiện trong browser history.

### 10.5. Thiết kế link sau transformation

Ví dụ Query A trả field `service_id`, sau đó transformation **Organize fields** xóa field này, chỉ còn `service_name`. Một data link muốn lấy `${__data.fields["service_id"]}` có thể không còn đủ dữ liệu để nội suy.

Trước khi loại cột định danh:

1. Xác minh context data link nhìn thấy những fields nào.
2. Phân biệt **ẩn khi trình bày** với **xóa khỏi dữ liệu** theo khả năng visualization.
3. Nếu API/dashboard đích cần ID, bảo toàn cách truy cập ID qua field, label hoặc variable có kiểm chứng.
4. Không dùng display name làm ID chỉ để tránh sửa pipeline.

Đây là điểm tương tác trực tiếp giữa chương **Biến đổi dữ liệu** và **Liên kết tương tác**.

## 11. Cấu hình API action trên môi trường lab

Một Action cần được thiết kế từ **hợp đồng endpoint**, không phải từ vị trí nút trong Grafana.

### 11.1. Bước chuẩn bị ở API

Trước khi tạo action trong Grafana, phải có API lab do nhóm kiểm soát, với hợp đồng rõ:

| Thuộc tính | Ví dụ an toàn trong lab |
| --- | --- |
| Mục tiêu | Ghi một bản ghi thử nghiệm, không thay đổi workload |
| Endpoint | `POST https://api.lab.example.test/v1/observations` |
| Schema | `event_id`, `service_id`, `environment`, `kind` |
| Phạm vi | Chỉ cho phép `environment="lab"` |
| Authentication | Xác thực theo người dùng hoặc cơ chế được tổ chức phê duyệt |
| Authorization | Chỉ role có quyền ghi nhận sự kiện lab |
| Chống trùng | Idempotency key hoặc unique operation ID |
| Audit | Ghi người gọi, operation ID, trạng thái theo quy định |
| Kết quả | Trả record ID hoặc trạng thái tác vụ |
| Tài nguyên thay đổi | Chỉ dữ liệu thử nghiệm được phép |

Nếu chưa có API lab hoặc permission hợp lệ, **dừng ở bước thiết kế/preview**, không gửi request tới endpoint bên ngoài được phỏng đoán. Không dùng production làm môi trường thử nghiệm.

### 11.2. Bước cấu hình ở Grafana

1. Xác minh **Grafana version và visualization** có hỗ trợ Actions tại nơi bạn định gắn thao tác.
2. Chọn một Table trong lab có **event ID** và **service ID** xác định.
3. Mở editor của panel và phần Actions/Data links tương ứng trong phiên bản của bạn.
4. Đặt nhãn rõ: **“Ghi nhận sự kiện thử nghiệm (lab)”**, không chỉ ghi “Run” hoặc “Action”.
5. Chọn method và URL đúng hợp đồng API. Nếu UI không hỗ trợ method/body/headers cần thiết, **không tự thay method** để vượt hạn chế.
6. Ánh xạ các trường từ **hàng được chọn** hoặc variable phù hợp; ưu tiên ID kỹ thuật, không lấy một chuỗi tên hiển thị làm khóa nếu API yêu cầu ID.
7. Cấu hình authentication/CSRF/authorization qua cơ chế an toàn được hệ thống hỗ trợ; **không nhúng secrets vào dashboard**.
8. Nếu sản phẩm hỗ trợ xác nhận thao tác, nêu rõ service/environment và kết quả; nếu không đủ khả năng xác nhận cho tác vụ có side effect, **điều hướng đến công cụ chuyên dụng**.
9. Lưu bản cấu hình lab và kiểm thử một lần từ hàng có sự kiện thử nghiệm hợp lệ.
10. Quan sát request thực tại phía client/backend được phép, response, audit record và trạng thái tác vụ.

Không coi một lần hiện toast “success” là đủ nếu backend không có record hoặc trả `202` nhưng tác vụ vẫn pending.

### 11.3. Mapping input đúng trường

Giả sử API chấp nhận body JSON:

```json
{
  "event_id": "evt-1001",
  "service_id": "checkout",
  "environment": "lab",
  "kind": "acknowledge-test"
}
```

Nếu Action version hỗ trợ nội suy field values, người tạo có thể dùng các trường của hàng được click để tạo request tương đương. Tuy nhiên, đoạn JSON trên là **payload kỳ vọng sau khi nội suy**, không phải cú pháp cấu hình Actions áp dụng cho mọi Grafana.

Kiểm tra riêng từ hàng inventory. Nếu backend tiếp tục nhận `service_id="checkout"`, action đang tham chiếu sai context, dù người trực đã click đúng hàng inventory.

### 11.4. Kiểm thử lỗi có chủ đích

Một API integration chỉ đáng tin khi đã thử cả đường lỗi:

| Kiểm thử | Kết quả mong đợi |
| --- | --- |
| Gửi một sự kiện lab hợp lệ | Backend ghi đúng một bản ghi, trả ID |
| Gửi event ID không tồn tại | API từ chối theo hợp đồng, không ghi nhầm |
| Gửi environment `prod` khi chỉ có quyền lab | Backend từ chối, không tạo thay đổi |
| Người xem dashboard không có quyền ghi | API trả lỗi quyền phù hợp, không đổi trạng thái |
| Bấm lại cùng operation ID | Không tạo bản ghi/tác vụ trùng nếu API hỗ trợ idempotency |
| Request timeout | Có cách tra trạng thái trước khi retry |
| CORS preflight bị từ chối | Action không thể hoàn thành qua browser; không nới CORS bừa |
| API trả `202 Accepted` | UI không tuyên bố tác vụ đã hoàn tất |
| Payload sai kiểu/đơn vị | API validation từ chối và hiển thị thông báo rõ |

Các kiểm thử có side effect chỉ thực hiện với **mock/lab endpoint đã được cho phép**. Với hệ thống thật, phải theo chính sách của nhóm sở hữu API.

## 12. Case study: một nút “Xử lý lỗi” gây hiểu nhầm

**Bối cảnh giả định:** nhóm vận hành có dashboard “Checkout SLO”. Panel lỗi hiển thị nút **“Xử lý”**, ban đầu là navigation link mở runbook. Sau một lần chỉnh sửa, người cấu hình biến nút thành một action gọi API ghi nhận acknowledgement trong hệ thống sự cố.

### 12.1. Hành vi trước khi thay đổi

```text
Click "Xử lý"
→ Mở trang runbook
→ Người trực đọc điều kiện escalation
→ Không thay đổi trạng thái sự cố tại backend
```

### 12.2. Hành vi sau khi thay đổi

```text
Click "Xử lý"
→ Gửi POST tới API sự cố
→ Backend có thể chuyển incident sang Acknowledged
→ Đội trực khác nhìn thấy trạng thái mới
```

**Khác biệt cốt lõi:** cùng một chữ “Xử lý”, nhưng từ **đọc hướng dẫn** chuyển thành **thay đổi trạng thái nghiệp vụ**. Nếu không đổi nhãn/nội dung xác nhận và không cập nhật quyền, người trực có thể bấm theo thói quen và tạo tác dụng phụ.

### 12.3. Vấn đề thứ hai: mất service/environment

Giả sử action hard-code `service_id="checkout"`, còn Table có nhiều rows. Người trực bấm hàng inventory và API vẫn ghi acknowledgement cho checkout. Lỗi này không nằm ở quyền mà ở **mapping ngữ cảnh hàng được chọn**.

### 12.4. Cách thiết kế lại

1. Giữ hai thao tác **tách biệt bằng nhãn**: “Xem runbook” (navigation) và “Ghi nhận sự cố” (action).
2. Với action, hiển thị rõ **incident ID, service, environment và hậu quả**.
3. Ánh xạ đúng field/Value của **hàng được click**, không dùng giá trị mặc định hard-code.
4. Backend xác minh người gọi có quyền với incident hiện tại và môi trường tương ứng.
5. Dùng idempotency hoặc ngăn gọi trùng theo hợp đồng API.
6. Có audit record và cách xác minh state sau request.
7. Với production, nếu cần phê duyệt hoặc reauthentication, **đưa thao tác sang hệ thống quản lý sự cố**, không bỏ qua policy vì Grafana tiện hơn.

### 12.5. Bằng chứng để kết luận

Nhận định hợp lệ: “Link trước đây là điều hướng, nay là action POST có tác dụng acknowledgement; phải thay thiết kế và kiểm tra payload theo hàng.”

Nhận định chưa chứng minh: “POST trả 200 nên sự cố đã được xử lý xong.” Acknowledgement là **trạng thái tiếp nhận trách nhiệm**, không đồng nghĩa nguyên nhân kỹ thuật đã được khắc phục.

## 13. Chẩn đoán link và action khi tương tác không như mong đợi

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| Link mở dashboard đúng nhưng sai service | Dùng Text thay Value hoặc biến đích Name khác | Xem URL `var-...` và Current selection tại đích |
| Click inventory nhưng mở checkout | Link hard-code hoặc dùng dashboard variable thay field của hàng | Thử ít nhất hai hàng, đọc URL nội suy |
| Dashboard đích dùng time range hiện tại | Không truyền From/To hoặc dùng relative range | Xem URL và time picker đích |
| Link Tempo mở sai trace | Truyền request ID/field không phải Trace ID | Kiểm tra log field, ID format và Tempo UID |
| Link vào Explore trả No data | Sai nhãn Loki, môi trường, data source hoặc thời gian | Chạy query literal trong Explore |
| Field macro không được thay thế | Visualization/plugin không hỗ trợ context đó | Kiểm tra editor suggestions và data frame thực |
| Link từ Table hỏng sau transformation | Field ID bị đổi tên/loại khỏi output | Inspect Data và các transformations |
| Link có ký tự `&` hoặc khoảng trắng bị cắt | URL chưa được encode đúng | Kiểm tra URL cuối cùng và API đích |
| Action không xuất hiện trong editor | Phiên bản/visualization chưa hỗ trợ hoặc thiếu quyền | Xác minh tính năng thực, không suy từ tài liệu của version khác |
| Action báo CORS | Cross-origin/preflight bị chính sách browser chặn | Xem request và server CORS policy |
| Action trả 401 | Chưa xác thực hoặc token không hợp lệ | Kiểm tra auth path, không nhúng secret vào dashboard |
| Action trả 403 | Người dùng không có quyền với tài nguyên | Kiểm tra authorization ở API |
| Action trả 404 | URL/path/resource ID sai | Đối chiếu backend contract và payload đã nội suy |
| Action trả 400/422 | Payload sai schema, kiểu, giá trị hoặc encoding | Xem validation errors an toàn và schema |
| Action trả 409 | Xung đột trạng thái hoặc duplicate theo API | Tra operation ID, không blind retry |
| Action trả 202 | Backend chỉ chấp nhận công việc bất đồng bộ | Mở trạng thái/polling theo công cụ được phép |
| Bấm hai lần tạo hai ticket | API thiếu idempotency/confirmation | Xây chống trùng ở backend |
| Dashboard viewer thao tác được ở production | API dựa vào quyền UI thay vì auth thật | Khóa quyền ở API và kiểm tra audit |
| Link/action lộ token hoặc customer ID | Cấu hình đưa bí mật vào URL/header/JSON | Ngừng chia sẻ, xử lý lộ lọt theo quy trình |
| Sau provisioning link/action khác trước | UID/hostname/schema/variables bị thay đổi | Kiểm tra cấu hình xuất/nhập và bản lab |

### Trình tự gỡ lỗi theo tầng

1. **Intent:** thao tác phải xem trang hay gửi một request tới API?
2. **Context:** đang click hàng/điểm nào? ID, service, environment, time và datasource nào?
3. **Interpolation:** URL, headers, body hoặc query parameters sau nội suy là gì? Không hiện secrets khi ghi bằng chứng.
4. **Transport:** browser hay backend gửi request, có preflight/CORS/redirect/timeout không?
5. **Authentication và authorization:** endpoint xác thực ai, có quyền với đối tượng không?
6. **Backend semantics:** API làm gì, method và schema có đúng không?
7. **Kết quả:** thành công, được chấp nhận để xử lý, lỗi, hay không rõ vì timeout?
8. **Audit và idempotency:** có ghi nhận operation ID, có trùng hay ảnh hưởng ngoài ý muốn không?
9. **UI/đích:** người dùng có thấy trạng thái phù hợp, data link có giữ From–To và bộ lọc không?

Nếu ở tầng 1 câu trả lời chỉ là “xem log lỗi”, không cần đi tiếp tới thiết kế mutation endpoint. Chọn đúng kiểu tương tác trước giúp tránh nhiều lỗi bảo mật phức tạp về sau.

## 14. Thiết kế trải nghiệm và trách nhiệm vận hành

Một dashboard có thể có cả navigation links lẫn actions. Để không khiến người trực nhầm lẫn, nên phân biệt ngay trên giao diện:

| Thiết kế | Navigation | Action có side effect |
| --- | --- | --- |
| Nhãn | “Mở logs”, “Xem trace”, “Đọc runbook” | “Ghi nhận sự cố”, “Tạo yêu cầu trong lab” |
| Mô tả | Nói rõ sẽ mở trang/nguồn nào | Nói rõ tác vụ và trạng thái sẽ thay đổi |
| Đích | Dashboard UID, Explore, documentation | Endpoint có hợp đồng và chủ sở hữu rõ |
| Ngữ cảnh | service, environment, time, trace ID | Định danh nghiệp vụ, environment, operation ID |
| Xác nhận | Thường không cần với hành vi đọc thông thường | Cần xác nhận phù hợp mức rủi ro, qua UI hoặc công cụ đích |
| Phản hồi | Trang đích hiện dữ liệu đúng | Trạng thái request và kết quả nghiệp vụ có kiểm chứng |
| Quyền | Quyền xem trang/data source | Quyền riêng cho thao tác/tài nguyên tại API |
| Audit | Thường theo chính sách truy cập | Nên có audit nghiệp vụ chi tiết |

### 14.1. Không dùng màu sắc hoặc icon làm tín hiệu duy nhất

Người xem có thể dùng màn hình nhỏ, chế độ tương phản khác hoặc không nhận ra một icon. Nhãn **“Xem runbook”** khác hẳn **“Ghi nhận sự cố”** là thông điệp rõ hơn một nút màu xanh/đỏ không có văn bản. Với hành động nhạy cảm, nên hiển thị **môi trường, đối tượng và hậu quả** bằng chữ.

### 14.2. Đọc dữ liệu và làm thay đổi hệ thống là hai luồng công việc

Trong quy trình điều tra sự cố:

```text
Nhận diện bất thường
  ↓  navigation
Xem dashboard chi tiết
  ↓  navigation
Truy vấn logs / traces / runbook
  ↓  quyết định có căn cứ
Mở công cụ quản lý thay đổi / sự cố
  ↓  kiểm tra quyền, phê duyệt
Gửi yêu cầu thao tác nếu được phép
  ↓  xác minh trạng thái, audit, thông báo
```

Nếu có Grafana Action được tổ chức phê duyệt, nó có thể thay một phần đoạn “gửi yêu cầu” này, nhưng **không xóa bỏ những kiểm soát trước và sau tác vụ**.

### 14.3. Lợi ích và giới hạn của một điểm điều hướng tốt

Điều hướng đúng service, region và time range giúp:

- Giảm thời gian tìm lại ngữ cảnh trong Explore.
- Tránh so nhầm metrics production với logs staging.
- Giữ liên hệ giữa thời điểm lỗi tăng và trace cụ thể.
- Giúp ca trực khác tái hiện query/cửa sổ lỗi.

Tuy nhiên, navigation link không đảm bảo:

- Có đủ logs/traces cho toàn bộ requests.
- Dashboard đích có quyền với người nhận.
- Một trace phản ánh p95 của toàn dịch vụ.
- Một query hiện tại tái hiện đúng tình trạng cũ nếu retention/instrumentation đã thay.

**Link là phương tiện đưa người dùng tới bằng chứng, không phải chính bằng chứng.**

## 15. Provisioning và thay đổi phiên bản

Dashboard Grafana có thể được quản lý bằng JSON/provisioning. Một cấu hình link hoặc Action cần được xem như **một phần giao diện tích hợp** giữa dashboard và các hệ thống bên ngoài.

### 15.1. Điều gì cần kiểm tra sau deploy?

1. **UID của dashboard đích:** đường dẫn còn đúng sau import không?
2. **Data source UID:** Loki/Tempo/Prometheus có khác giữa lab và prod không?
3. **Variable Names:** `app` ở nguồn có tương ứng `service` ở đích không?
4. **Option Values:** `checkout` trong lab có được backend production gọi bằng cùng mã không?
5. **Cú pháp field/data link:** phiên bản mới có còn hỗ trợ context macro đang dùng không?
6. **Transformations:** các fields `trace_id`, `service_id` còn trong data frame để nội suy không?
7. **Origin/hostname của API:** action có còn trỏ tới lab endpoint không hay đã bị đổi ngoài ý muốn?
8. **HTTP methods và body:** phiên bản/plugin hiện tại có giữ cách cấu hình cũ không?
9. **CORS/auth/permissions:** môi trường mới có chính sách endpoint phù hợp không?
10. **Thao tác nguy hiểm:** đã vô hiệu hóa các cấu hình mutation không được phê duyệt trước khi triển khai chưa?

**Không giả định** mảnh dashboard JSON của Grafana phiên bản cũ có thể mang nguyên cấu hình Action sang mọi version hoặc mọi loại dashboard schema. Cần xuất cấu hình từ instance thật, triển khai thử vào lab được phép, đọc lại cấu hình và thử các trường hợp tương tác.

### 15.2. Tách URL cấu hình theo môi trường

Với các dashboard có cả lab và production:

| Phần | Lab | Production |
| --- | --- | --- |
| Data source | Loki/Tempo lab UID | Loki/Tempo production UID |
| Navigation link | Dashboard/Explore lab | Dashboard/Explore prod có quyền |
| API Action | Chỉ mock/lab endpoint | Không bật nếu chưa có approval |
| Credentials | Cơ chế lab an toàn | Cơ chế prod và policy riêng nếu triển khai |
| Bộ lọc | `environment=lab` | `environment=prod` |

Hạn chế hard-code endpoint lẫn môi trường trong các dashboard sao chép. **Không cho phép cùng một Action dùng biến tùy ý để chuyển từ lab sang production mà không qua kiểm soát quyền ở backend.**

### 15.3. Tài liệu cần bàn giao cho người vận hành

Một dashboard có API actions nên đi kèm:

- Danh sách các actions và **endpoint owner**.
- Mục đích và hậu quả của từng action.
- Phạm vi người dùng được phép.
- Cơ chế xác thực/ủy quyền mà không tiết lộ secrets.
- Cách xác nhận trạng thái và xử lý timeout.
- Idempotency, retry policy và audit location.
- Quy trình rollback/escalation (nếu tác vụ có thể ảnh hưởng hệ thống).
- Checklist khi version Grafana/plugin hoặc schema API thay đổi.

Với navigation links, tài liệu thường đơn giản hơn: dashboard/data source UIDs, mapping Name/Value, thời gian và điều kiện truy cập.

## 16. Bài thực hành: navigation và action không giống nhau

### Chuẩn bị

Dùng **Grafana lab** đã có dashboard/panel và, nếu có, Prometheus, Loki, Tempo lab. Một bảng sự kiện giả lập với hai rows `checkout` và `inventory` là đủ cho phần link. Phần API action **chỉ được thực hiện khi có mock/lab endpoint được phép**; nếu không có endpoint này, hoàn thành phần thiết kế và đánh dấu `NOT_VERIFIED`, không tự gọi API bên ngoài.

### Phần A — Tạo navigation link từ Table

1. Tạo một Table có các fields `service_id`, `environment`, `error_ratio` và, nếu có, `trace_id`.
2. Xác nhận trong **Inspect → Data** các fields cần cho link có tồn tại sau transformations.
3. Tạo một **Data link** từ `service_id` tới dashboard chi tiết có variable Name `service`.
4. Dùng **giá trị ID thực** của hàng được click để truyền tham số `var-service`, không dùng Text hiển thị.
5. Truyền đúng `environment` và From–To.
6. Bấm vào hàng checkout, xác minh dashboard đích được lọc đúng checkout.
7. Bấm vào hàng inventory, xác minh đích đổi đúng inventory; so URL cuối cùng.
8. Thử một Value có dấu gạch chéo hoặc khoảng trắng trong lab; kiểm tra URL encoding.
9. Đổi Name biến đích trong một bản thử nghiệm, quan sát liên kết cũ có thể mất bộ lọc.

### Phần B — Điều hướng metrics → logs → traces

10. Trong Prometheus Explore, xác nhận metric và label service thực tế, không dùng tên ví dụ khi dữ liệu không có.
11. Tạo link từ panel metrics sang dashboard logs hoặc Explore Loki với cùng service/environment/From–To.
12. Kiểm tra khi mở sau sự cố, **absolute time range** vẫn giữ mốc cũ.
13. Nếu Loki có log chứa `trace_id` hợp lệ, tạo data link mở Tempo theo ID đó.
14. Thử log **không có trace_id**; link không được bịa hoặc gửi ID sai.
15. Với một trace thật, kiểm tra Tempo UID/tenant và thời gian của span.
16. Ghi các trường hợp liên kết không có dữ liệu do retention, sampling hoặc quyền, phân biệt với link sai cú pháp.

### Phần C — Thiết kế action trên giấy trước

17. Chọn một tác vụ **không gây thay đổi hạ tầng**, ví dụ tạo bản ghi thử nghiệm “acknowledge-test” trong mock API.
18. Ghi method, endpoint, schema input, authentication, authorization, idempotency key, expected response và audit fields.
19. Ghi ranh giới: chỉ `environment="lab"`; production requests bị từ chối.
20. Thiết kế nhãn action có hậu quả rõ ràng và kế hoạch xác nhận trước khi gửi.
21. Xác minh Grafana version/visualization có thực sự hỗ trợ loại Action bạn cần.

### Phần D — Kiểm thử API action khi **đã có quyền**

22. Cấu hình Action tới đúng mock/lab API; không nhúng token hoặc secrets vào dashboard JSON.
23. Ánh xạ `event_id` và `service_id` từ row đang click, không hard-code checkout.
24. Gửi một event lab hợp lệ sau khi đã xác nhận thao tác; xem request và API response.
25. Kiểm tra backend ghi **đúng một bản ghi** với event/service/environment đã chọn.
26. Click một hàng khác và kiểm tra ID được gửi khác.
27. Nếu lab backend hỗ trợ, thử gửi cùng `operation_id` lần nữa và xác nhận cơ chế chống trùng.
28. Thử một payload sai schema hoặc một người dùng thiếu quyền ở lab; API phải từ chối theo chính sách.
29. Nếu thấy lỗi CORS, phân tích origin, preflight và chính sách của endpoint; **không tắt bảo vệ** để “cho chạy được”.
30. Thử phản hồi `202 Accepted` hoặc tình huống timeout giả lập trên mock backend và nêu cách tra trạng thái thay vì blind retry.

### Phần E — Bàn giao cấu hình

31. So sánh **nhãn, luồng thao tác và kết quả** của navigation link so với Action.
32. Xác minh người chỉ có quyền xem dashboard **không mặc định có quyền thao tác ở API**.
33. Ghi dashboard UID, data source UID, Grafana version, URL đích, variables và quyền (không ghi secrets).
34. Nếu dùng provisioning, reload bản dashboard lab và thử lại hai rows/links cùng một action được phép.
35. Tổng hợp các tình huống PASS, FAIL, NOT_VERIFIED; không tuyên bố Action đã triển khai thành công nếu chỉ cấu hình UI mà chưa xác minh backend.

### Phiếu kết quả

| Mục cần ghi | Kết quả |
| --- | --- |
| Grafana version và visualization | … |
| Dashboard/source và destination UIDs | … |
| Data source UIDs, tenant/environment | … |
| Biến nguồn, biến đích và option Values | … |
| From–To tuyệt đối và timezone | … |
| Data link checkout và inventory có đúng Value? | PASS / FAIL |
| Link Loki/Tempo giữ đúng context? | PASS / FAIL / NOT_VERIFIED |
| Data point/field macros đã nội suy đúng? | PASS / FAIL |
| Action support trên instance thực tế | Có / Không / NOT_VERIFIED |
| Mock endpoint, method, schema, side effect | … |
| Authentication và authorization của backend | PASS / FAIL / NOT_VERIFIED |
| Confirmation và idempotency | PASS / FAIL / NOT_VERIFIED |
| Request ID/audit và kết quả cuối | … |
| CORS/network errors đã được giải thích? | PASS / FAIL / NOT_VERIFIED |
| Không có secrets/production side effect | PASS / FAIL |
| Trạng thái cuối | PASS / FAIL / NOT_VERIFIED |

**Tiêu chí đạt:** người học chứng minh được một **navigation link** mở đúng dashboard/Explore cho hai services khác nhau, giữ time range và ngữ cảnh; giải thích được vì sao một **API action** cần hợp đồng method/body/auth/side effect/confirmation/audit và không chỉ là URL. Nếu có mock API lab, họ xác minh request đến backend và xử lý lỗi/duplicate có kiểm soát. Không cần và không được thực hiện thao tác nguy hiểm trên production để chứng minh đã hiểu khái niệm.

## 17. Câu hỏi tự kiểm tra

**1. Data link và API Action khác nhau ở đâu?**  
Data link nhằm **điều hướng** sang tài nguyên để xem; API Action **gửi request tới endpoint**, có thể có tác dụng phụ. Cần xét mục đích và hợp đồng API, không chỉ cú nhấp chuột.

**2. Mở runbook từ panel có phải action gọi API không?**  
Đó là navigation/panel link nếu chỉ mở trang hướng dẫn. Việc trình duyệt dùng HTTP GET để tải trang không làm nó trở thành một Action theo nghĩa cấu hình gọi API.

**3. HTTP GET có luôn an toàn và POST có luôn thay đổi trạng thái không?**  
Không thể kết luận từ method đơn lẻ. Theo semantics HTTP, GET được kỳ vọng an toàn/chỉ đọc, nhưng backend phải tuân thủ; POST có thể phục vụ nhiều loại yêu cầu. Phải đọc hợp đồng endpoint và side effects thực tế.

**4. Người dùng có quyền View dashboard thì có quyền gọi API cập nhật sự cố không?**  
Không. API phải xác thực, ủy quyền từng hành động và đối tượng; UI permission không thay thế backend authorization.

**5. CORS bị chặn có nghĩa API đã xác nhận người dùng không đủ quyền không?**  
Không. Đó có thể là chính sách cross-origin/preflight ở trình duyệt. CORS và authorization là hai vấn đề khác nhau.

**6. Vì sao không nhúng API token vào header Action trong dashboard JSON?**  
Vì cấu hình có thể được người xem/export/provisioning hoặc logs tiếp cận. Secrets phải nằm ở cơ chế tích hợp được bảo vệ thích hợp.

**7. Dashboard nguồn có variable Name `app`, đích có Name `service`. URL dùng `var-app` hay `var-service`?**  
Dùng `var-service` với Value hợp lệ, vì parameter gọi **Name của biến ở đích**.

**8. Một Table có hai rows; click row inventory nhưng link luôn mở checkout. Kiểm tra gì?**  
Xem link có hard-code checkout hoặc lấy dashboard variable thay vì field của **hàng được click**; kiểm tra URL sau nội suy và transformations.

**9. Data link mở Tempo từ HTTP error ratio 8% có tự biết trace ID không?**  
Không. Ratio là số đo tổng hợp, không phải định danh request. Cần Trace ID thật từ log, exemplar hoặc dữ liệu trace phù hợp.

**10. Action trả `202 Accepted` đã chứng minh rollback/acknowledgement hoàn tất chưa?**  
Chưa. Chỉ xác nhận đã nhận yêu cầu xử lý theo hợp đồng API; cần truy cập trạng thái cuối.

**11. Vì sao cần idempotency khi một action có tác dụng phụ?**  
Vì người dùng hoặc mạng có thể gửi lại request; không chống trùng sẽ có nguy cơ tạo nhiều tác vụ/tickets ngoài ý muốn.

**12. Đặt một nút “Xử lý” cho cả mở runbook và tạo sự cố mới có tốt không?**  
Không. Hai ý định có tác dụng khác nhau; cần nhãn/điều khiển rõ ràng và cơ chế xác nhận phù hợp.

**13. Một link sang logs có đúng service nhưng không giữ From–To thì hậu quả gì?**  
Người nhận có thể xem khoảng hiện tại thay vì khoảng sự cố, dẫn tới kết luận sai rằng không có logs lỗi.

**14. Nếu Grafana không hỗ trợ Actions trong panel đang dùng thì nên làm gì?**  
Dùng navigation tới công cụ chuyên dụng hoặc chọn workflow được phiên bản hỗ trợ; không cố biến một link thường thành lệnh thay đổi trạng thái.

**15. Có thể tin một toast “Success” của action mà không kiểm tra backend không?**  
Không với tác vụ quan trọng. Cần đối chiếu response semantics, trạng thái thực tế và audit record.

## Ghi nhớ

**Liên kết điều hướng trả lời “mở đâu để xem?”; action gọi API trả lời “gửi yêu cầu gì để làm?”**. Navigation giúp giữ service, environment, time range, data source và trace ID khi chuyển giữa dashboard, Explore, Loki và Tempo; nó không tự thay đổi trạng thái nghiệp vụ. Một API action có thể đọc hoặc tạo tác dụng phụ tùy endpoint, vì thế cần **hợp đồng request, xác thực, ủy quyền, input validation, xác nhận phù hợp, idempotency, audit và xử lý lỗi**. Không suy quyền thực hiện thao tác từ quyền xem dashboard, không nhúng secrets vào links/config và không biến Grafana thành đường tắt bỏ qua quy trình production. Từ một cú click, thiết kế tốt phải giúp người trực biết **mình đang xem thêm bằng chứng hay thực sự yêu cầu hệ thống thay đổi điều gì**, và có thể kiểm chứng kết quả.
