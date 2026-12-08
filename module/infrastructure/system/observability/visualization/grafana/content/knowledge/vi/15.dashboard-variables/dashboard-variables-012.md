# Phân biệt biến điều khiển giao diện với giới hạn quyền truy cập dữ liệu

Một dashboard Grafana có biến **environment** chỉ hiển thị lựa chọn **staging**, biến **service** chỉ hiển thị **checkout**, và biểu đồ chỉ có dữ liệu checkout. Điều đó **không chứng minh** tài khoản đang xem không thể truy vấn metrics của **production** hoặc logs của **payment**. Các biến giúp người dùng **chọn phạm vi và tạo truy vấn thuận tiện**; quyền truy cập dữ liệu phải được **thực thi bởi một ranh giới tin cậy** như Grafana permissions kết hợp với khả năng phân quyền của data source/backend, tenant, database hoặc một query gateway được cấu hình đúng.

Bài nằm trong chương **Biến dashboard** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module hướng dẫn thiết kế dashboard Grafana truy vấn và trực quan hóa **metrics, logs và traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích, đồng thời dùng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Trọng tâm bài này là phân biệt **biến điều khiển giao diện** với **giới hạn quyền truy cập dữ liệu** để tránh thiết kế một dashboard đẹp nhưng vô tình tiết lộ dữ liệu ngoài phạm vi được phép.

> **Nguyên tắc quan trọng:** **Dashboard variable không phải cơ chế phân quyền.** Nếu một người dùng hoặc một truy vấn được backend cho phép đọc dữ liệu ngoài lựa chọn đang thấy, việc ẩn bớt option, đặt biến Constant/Hidden, đặt All không có trong danh sách, thêm WHERE hoặc selector dùng biến **không tự tạo hàng rào bảo mật**. Quyền phải được kiểm tra và thực thi **ngay tại nơi dữ liệu có thể bị truy vấn** bằng định danh và chính sách đáng tin cậy.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả vòng đời **dashboard variable → nội suy query → truy vấn data source → data frames → visualization** và nơi quyền thực sự được kiểm tra.
2. Phân biệt **Query, Custom, Text box, Constant, Data source, Interval, Ad hoc filters** và các kiểu biến/built-in variables theo mục đích sử dụng.
3. Giải thích vì sao **Hide variable**, danh sách options cố định, **Multi-value**, **Include All** và các tham số **var-...** trong URL đều **không phải ranh giới bảo mật**.
4. Viết truy vấn minh họa dùng biến trong **PromQL, LogQL và SQL**, nhận diện rủi ro nội suy sai hoặc lấy dữ liệu rộng ngoài ý định.
5. Phân biệt **quyền xem dashboard/folder**, **quyền truy vấn data source**, **phân quyền trong backend/tenant** và **quyền gọi API/Explore**.
6. Thiết kế giới hạn truy cập đúng cho metrics, logs, traces, kể cả với hệ thống nhiều tenant và database có **row-level security**.
7. Kiểm chứng ranh giới với **hai vai trò hoặc hai nhóm người dùng** được cấp quyền thử nghiệm, dùng cả dashboard và đường truy vấn được phép.
8. Xác định các rủi ro **lộ metadata qua variable queries**, **data links**, **dashboard provisioning**, **alerting**, **cache** hoặc nhầm lẫn trạng thái No data với quyền bị từ chối.
9. Đề xuất mô hình **một dashboard dùng chung nhưng dữ liệu luôn được giới hạn bằng quyền backend**.

## 2. Hai câu hỏi hoàn toàn khác nhau

### 2.1. Biến dashboard trả lời “đang chọn gì?”

Ví dụ người dùng chọn:

~~~text
environment = staging
service     = checkout
region      = apac
time range  = Last 1 hour
~~~

Grafana có thể dùng các lựa chọn này để nội suy query, chẳng hạn tìm request rate chỉ của checkout tại staging/apac. Đây là **điều khiển nội dung truy vấn và hiển thị**.

Lựa chọn còn có thể thay đổi qua dropdown, biến phụ thuộc, URL, linked dashboard hoặc thao tác sửa query nếu người dùng có quyền. Ngay cả khi không ai thay đổi lựa chọn, **tập dữ liệu backend được phép trả về** vẫn là một câu hỏi khác.

### 2.2. Phân quyền trả lời “được phép xem gì?”

Ví dụ một tài khoản thuộc nhóm **Checkout Staging**:

- Được xem dashboard checkout staging.
- Chỉ được truy vấn metrics/logs/traces của môi trường staging và tenant được cấp.
- Không được truy vấn dữ liệu production hoặc payment.
- Phải bị từ chối/giới hạn tại **data source/backend/query proxy đáng tin cậy** khi cố gửi query ngoài phạm vi.

Việc người dùng nhìn thấy mỗi lựa chọn staging **không chứng minh** các điều trên. Chỉ cấu hình quyền và một phép kiểm tra thực tế mới xác nhận được.

### 2.3. So sánh ngắn gọn

| Khía cạnh | Dashboard variables | Giới hạn quyền dữ liệu |
|---|---|---|
| Mục đích | Chọn service, env, region, thời gian hoặc data source | Bảo đảm chỉ dữ liệu được phép mới có thể đọc |
| Chủ thể điều khiển | Tác giả dashboard và người dùng tương tác | Quản trị viên cùng chính sách/trusted identity |
| Nơi tác động | Query templating, panel và liên kết | Backend, tenant, query gateway, data source permissions, DB policy |
| Có thể thay đổi qua URL? | Nhiều biến có thể nhận giá trị từ URL khi dashboard được phép | Quyền **không** được thay bằng giá trị URL |
| Danh sách options bị giới hạn | Chỉ là lựa chọn UI/giá trị query gợi ý | Không bảo đảm dữ liệu khác bị cấm |
| “All” | Có thể mở rộng selector/truy vấn | Không được vượt quyền backend |
| Ẩn biến | Ẩn control khỏi người xem | Không làm nội suy biến trở thành bí mật/đáng tin |
| Quyết định ai được xem logs payment? | **Không** | Quyền Loki/tenant/query path thích hợp |
| Dùng cho điều tra | Có: chuyển phạm vi nhanh | Có: bảo vệ dữ liệu khi chuyển giữa signals |

## 3. Đường đi của một truy vấn có biến

~~~mermaid
flowchart TD
    U["Người xem dashboard<br/>chọn env=staging, service=checkout"] --> V["Dashboard variables<br/>giá trị UI/URL/default"]
    V --> Q["Grafana nội suy query<br/>PromQL / LogQL / SQL / plugin"]
    Q --> G["Grafana data source / query API<br/>kiểm tra quyền sử dụng tương ứng"]
    G --> B["Backend hoặc query gateway<br/>định danh tin cậy + chính sách dữ liệu"]
    B --> D{"Query có hợp lệ và được phép?"}
    D -- "Được phép" --> R["Chỉ trả dữ liệu trong phạm vi được cấp"]
    D -- "Không được phép" --> X["Từ chối / giới hạn<br/>không trả dữ liệu ngoài quyền"]
    R --> F["Data frames, transformations<br/>Time series / Table / Logs"]
~~~

Sơ đồ là **mô hình logic**, không khẳng định mọi data source plugin đều xử lý cùng một quy trình quyền. Một số phép kiểm tra có thể nằm ở Grafana, một số ở datasource proxy hoặc backend. Điều bắt buộc là **bên thực thi chính sách phải tin cậy và không phụ thuộc vào input do dashboard viewer tự chọn**.

### 3.1. Nội suy query không đồng nghĩa xác thực

Một template PromQL có:

~~~promql
sum by (service) (
  rate(http_requests_total{
    env="$env",
    service=~"${service:regex}"
  }[5m])
)
~~~

Khi người xem chọn env=staging và service=checkout, Grafana có thể gửi biểu thức tương ứng để Prometheus lọc series. **Prometheus selector quyết định những series query yêu cầu**, không tự xác nhận người đang xem **có quyền** chọn staging hoặc checkout.

Nếu backend/quyền của data source cho phép một query khác lấy production, selector trong panel này **không làm backend cấm production**. Đổi query hoặc đưa lựa chọn khác vào URL trong phạm vi được phép có thể tạo kết quả khác.

### 3.2. Không đồng nhất ba việc

1. **Chọn giá trị của variable:** biến service đang là checkout.
2. **Lọc dữ liệu trong query:** PromQL được nội suy để dùng selector checkout.
3. **Thực thi quyền dữ liệu:** backend/gateway bảo đảm query không thể trả dữ liệu của tenant/service ngoài quyền, bất kể input.

Ba bước liên quan nhưng **không thay thế** nhau. Có thể viết đúng query trong một dashboard nhưng vẫn cấu hình quyền truy cập nguồn quá rộng.

## 4. Các loại biến trong Grafana và phạm vi chúng giải quyết

Tên loại biến và tùy chọn có thể khác nhau theo phiên bản Grafana/plugin, nhưng các nhóm sau xuất hiện trong nhiều môi trường.

| Loại biến hoặc cơ chế | Công dụng chính | Ví dụ | Có phải phân quyền? |
|---|---|---|---|
| **Query variable** | Lấy danh sách lựa chọn từ một data source | Danh sách services/jobs hiện có | **Không** |
| **Custom variable** | Danh sách giá trị do tác giả khai báo | staging, prod | **Không** |
| **Text box** | Người xem nhập chuỗi tự do | Từ khóa/instance | **Không** |
| **Constant** | Giá trị cố định trong dashboard | env=staging | **Không** |
| **Data source variable** | Chọn data source tương thích | prometheus-lab, prometheus-prod | **Không**; quyền nguồn vẫn cần kiểm soát |
| **Interval variable** | Chọn một khoảng/bước hiển thị/truy vấn | 1m, 5m, 15m | **Không** |
| **Ad hoc filters** | Thêm điều kiện lọc cho queries từ data source tương thích | region=apac | **Không** |
| **Chained/dependent variables** | Lựa chọn phụ thuộc biến khác | env → service → instance | **Không** |
| **Built-in globals** | Truyền time range/interval hoặc thông số có sẵn | $__interval, $__range | **Không** |

### 4.1. Query variable: có thể lộ thông tin ngay ở danh sách

Ví dụ một dashboard có query variable **service** được lấy từ nhãn metric **service** trên Prometheus. Ngay **dropdown** có thể tiết lộ các tên service mà người xem không nên biết, nếu truy vấn metadata/label values của nguồn không bị giới hạn.

Hãy phân biệt:

- **Danh sách gợi ý** chỉ giúp chọn nhanh.
- **Quyền đọc dữ liệu và metadata** phải được giới hạn ở datasource/backend/gateway.
- Một query variable cần quyền truy vấn nguồn và có thể tốn tài nguyên nếu lấy mọi nhãn trong môi trường rất lớn.

Không nên dùng một data source có quyền production rộng chỉ để tạo danh sách service cho dashboard staging nếu nhóm xem không được phép thấy metadata production.

### 4.2. Custom và Constant: tiện dụng, không đáng tin làm quyền

Một Custom variable chỉ có **staging** và **test** giúp giảm lỗi người dùng. Constant variable **tenant=team-a** giúp tái sử dụng biểu thức. Tuy nhiên giá trị trong cấu hình dashboard là **đầu vào cho truy vấn**, không phải một token xác thực hay danh tính tenant đã được backend xác minh.

Việc ẩn Constant không ngăn người có đường truy vấn dữ liệu hợp lệ sử dụng query khác. Dashboard JSON/configuration cũng có thể được đọc theo quyền tương ứng, nên không đặt secret trong Constant.

### 4.3. Text box: rủi ro do đầu vào tùy ý

Text box variable giúp nhập một chuỗi tìm kiếm hoặc định danh. Ví dụ lọc trace ID khi người dùng được phép truy vấn tập traces đó. Nhưng **người dùng kiểm soát chuỗi nhập**, nên không được dùng Text box làm **tenant identity**, phân quyền người dùng hoặc phần SQL đáng tin.

Ngoài rủi ro bảo mật dữ liệu, chuỗi tùy ý có thể tạo query rất rộng, sai cú pháp hoặc tốn tài nguyên. Cần validate/escape nội suy theo data source, giới hạn query volume và thực thi quyền ở backend.

### 4.4. Data source variable: chọn nguồn không tạo quyền nguồn

Một biến cho phép đổi từ **prometheus-staging** sang **prometheus-prod** chỉ nên có ý nghĩa nếu tài khoản có quyền truy vấn nguồn được chọn. Nếu người xem không được quyền production, hệ thống phải từ chối query tới nguồn production **bất kể dropdown có/không có tùy chọn đó**.

Không xem việc xóa “prometheus-prod” khỏi danh sách variable là tương đương thu hồi quyền data source.

### 4.5. Interval, built-in variables và Ad hoc filters

**$__interval** hay **$__range** giúp tạo query phù hợp độ phân giải/thời gian; không xác thực user. **Ad hoc filters** giúp chọn label/value để phân tích nhanh trên data source hỗ trợ; filter có thể làm query hẹp hơn nhưng **không hạn chế quyền tài khoản**.

**Chained variables** như env → service làm người dùng đỡ chọn service không thuộc env, nhưng nếu env không được bảo vệ từ backend, chuỗi phụ thuộc ấy vẫn chỉ là logic UI.

## 5. Hiding, URL parameters và “All” không phải khóa bảo mật

### 5.1. Hide variable không làm nó trở thành bí mật

Grafana cho phép ẩn một variable hoặc ẩn label/control trong các chế độ hỗ trợ. Đây là quyết định **giao diện**: giảm số lựa chọn hoặc tránh làm dashboard rối.

Ví dụ Constant **tenant=team-a** được ẩn, nhưng data source sử dụng chung một credential có quyền đọc tất cả tenants. Người xem có thể không nhìn thấy biến, nhưng điều đó **không chứng minh** backend chỉ cho team-a đọc dữ liệu team-a.

**Không lưu:** API token, mật khẩu, secret header, khóa riêng hay dữ liệu nhạy cảm trong Hidden/Constant variable.

### 5.2. URL var-... là một đầu vào, không phải quyền

Một dashboard có thể nhận giá trị biến qua URL theo cú pháp chung như:

~~~text
https://grafana.example/d/abc123/service-overview?var-env=staging&var-service=checkout
~~~

Địa chỉ này chỉ là **ví dụ giả định**, không có host thật. Tham số **var-env** và **var-service** giúp chia sẻ dashboard ở phạm vi lựa chọn nào đó; chúng không phải chữ ký ủy quyền.

Điều cần nhớ:

- Người có quyền truy cập dashboard có thể thay đổi các tham số lựa chọn theo cách mà Grafana và cấu hình cho phép.
- Không được dùng **var-tenant** từ URL để quyết định người đó thuộc tenant nào.
- Việc truyền giá trị từ dashboard này sang dashboard khác bằng data link có thể mang theo lựa chọn, **không mang theo quyền mới**.
- Xác thực và phân quyền phải tiếp tục được áp dụng tại nơi truy vấn và khi mở dashboard đích.

### 5.3. Multi-value và Include All có thể mở rộng phạm vi query

Khi bật **Multi-value**, service có thể chọn nhiều giá trị. **Include All** cho phép xem mọi lựa chọn phù hợp với cách cấu hình và plugin. Trong Prometheus, regex matcher là một cách phổ biến để diễn giải nhiều giá trị.

Ví dụ:

~~~promql
sum by (service) (
  rate(http_requests_total{
    env="$env",
    service=~"${service:regex}"
  }[$__rate_interval])
)
~~~

Nếu service = All, biểu thức được nội suy có thể khớp rất nhiều service. Điều này làm tăng khối lượng query; nhưng **giới hạn an toàn phải nằm ở quyền backend**, không phải giả định All chỉ chứa những gì UI đã liệt kê.

Nếu **Custom all value** được cấu hình dạng regex rất rộng, query có thể chọn nhiều series hơn kỳ vọng. Cần kiểm tra bằng **Query inspector**, đặc biệt khi thay đổi default, môi trường hoặc data source.

### 5.4. URL và dashboard link không thể cấp quyền

Một link chứa **var-env=prod** không nên giúp người không có quyền production đọc production. Nếu link làm được điều đó, vấn đề nằm ở **đường thực thi quyền dữ liệu**, không phải ở việc URL có chứa một tham số “nguy hiểm”.

Nếu người dùng được phép mở dashboard nhưng không được phép truy vấn nguồn bên dưới, dashboard có thể hiện lỗi truy cập/No data. Đó là một biểu hiện cần được giải thích rõ, không được xử lý bằng cách tắt kiểm tra quyền.

## 6. Prometheus: selector là phép lọc, không phải cơ chế tenant ACL

### 6.1. Một query có selector chính xác

Truy vấn checkout staging:

~~~promql
sum(
  rate(http_requests_total{
    env="staging",
    service="checkout",
    status=~"5.."
  }[5m])
)
~~~

Biểu thức hỏi về **tốc độ request 5xx**, không hỏi về ai được phép xem. Nếu backend/đường query cho phép một truy vấn khác với **env="prod"**, việc dashboard mặc định staging **không ngăn được truy cập production**.

### 6.2. Dùng biến để xây query tiện lợi

~~~promql
sum by (service) (
  rate(http_requests_total{
    env="$env",
    service=~"${service:regex}"
  }[5m])
)
~~~

- **$env** là lựa chọn môi trường của dashboard.
- **${service:regex}** là nội suy biến service theo định dạng regex mà Grafana hỗ trợ, có ích với Multi-value.
- **sum by (service)** giữ nhãn service cho nhiều đường kết quả.

**Phạm vi truy vấn** có thể được thu hẹp bởi selector; **phạm vi được phép** phải do data source/backend/gateway định đoạt.

### 6.3. Prometheus thông thường không tự hiểu quyền theo label viewer

Prometheus có cơ chế API và xác thực/ủy quyền tùy hạ tầng triển khai, nhưng **không nên giả định một Prometheus server thông thường tự áp row-level/label-level authorization theo Grafana dashboard variable**. Nếu dữ liệu nhiều tenant nằm trong một nơi chung, cần kiến trúc riêng: tách nguồn theo tenant, dùng proxy/gateway **thực thi giới hạn nhãn**, hoặc backend metrics có multi-tenancy phù hợp.

Đặc biệt: Một **query gateway** đáng tin có thể áp/chặn các selector tenant trên mọi request, nhưng nó phải **kiểm soát cả query API, metadata/label API và các đường truy vấn khác**; chỉ sửa query hiển thị ở panel không đủ.

### 6.4. Đừng nhầm dashboard restrictions với API restrictions

Nếu ai đó chỉ được xem panel checkout nhưng vẫn có quyền dùng data source Prometheus với phạm vi rộng qua Explore hoặc một đường API được phép, họ có thể truy vấn những metric ngoài panel đó. Quyền truy vấn nguồn phải tương ứng chính sách dữ liệu. Quyền sửa/query trực tiếp phụ thuộc Grafana role, datasource permissions và cấu hình tổ chức; không mặc định mọi Viewer đều có các quyền như nhau.

### 6.5. Sai khác giữa “không có series” và “không có quyền”

Một query trả **No data** có thể do metric không tồn tại, label sai, time range thiếu dữ liệu hoặc chính sách truy vấn hạn chế phạm vi. Một query bị từ chối có thể trả **lỗi quyền**, không phải No data. Cần phân biệt trong Query inspector/logs khi được phép và không tự kết luận từ biểu đồ trống.

## 7. Loki: nhãn stream để lọc, tenant phải được tin cậy

### 7.1. LogQL dùng biến

Một ví dụ tìm log lỗi checkout theo environment:

~~~logql
{env="$env", service=~"${service:regex}"}
  | json
  | level="error"
~~~

Đây là **lọc stream và log events**, không phải rule quyết định ai có thể xem log. Nếu data source gửi query đến Loki với tenant identity có quyền rộng, việc chọn env=staging trong dashboard không bảo vệ logs của env khác.

### 7.2. Multi-tenancy cần thiết lập ở nơi tin cậy

Các kiến trúc Loki có thể dùng tenant isolation và tenant identifiers (chẳng hạn header **X-Scope-OrgID** trong các cấu hình multi-tenant). Điều kiện an toàn là **định danh tenant do thành phần server/proxy đáng tin gắn hoặc xác minh**, phù hợp với quyền của người dùng hay tổ chức.

**Không lấy trực tiếp dashboard variable tenant làm nguồn ủy quyền** để gắn một tenant header không được kiểm soát. Nếu người dùng thay biến hoặc query payload mà tenant được chấp nhận tương ứng, đó có thể là lỗi phân tách dữ liệu.

Một dashboard chung có thể sử dụng cùng mã panel cho nhiều team **nếu** mỗi team thực sự chỉ có data source/tenant/backend được phép.

### 7.3. Query variable đọc nhãn Loki cũng cần quyền

Một dropdown lấy service names bằng cách truy vấn labels/metadata của Loki có thể tiết lộ danh sách services của tenant khác nếu endpoint metadata không chịu cùng chính sách. Kiểm tra cả **nội dung log** lẫn **label value enumeration**.

### 7.4. Không dùng parser hay value mapping để bảo vệ logs

Các biểu thức **| json**, **| level="error"** hoặc một Table transformation chỉ giúp giảm/đổi những log events được hiển thị. Chúng không hạn chế quyền backend nếu người dùng có một đường query khác. Tương tự, ẩn field **authorization** trên bảng không thay thế kiểm soát truy cập và không chứng minh field đã bị loại khỏi dữ liệu có thể truy vấn.

## 8. Tempo: lọc trace không đồng nghĩa giới hạn tenant

Tempo giúp tìm và đọc traces. Một truy vấn TraceQL minh họa:

~~~traceql
{ resource.service.name = "checkout" && duration > 1s }
~~~

Truy vấn trên chọn traces/spans theo **service** và **duration**, tùy cách lưu dữ liệu và khả năng của backend. Nó **không phải** một chính sách quyền.

Trong hệ thống nhiều tenant:

- Mỗi truy vấn/trace lookup phải chịu kiểm tra **tenant identity/trust boundary** phù hợp.
- Link theo **trace_id** không được cấp quyền chỉ vì có biết ID.
- Nếu metric exemplar hoặc log chứa trace ID của tenant khác, hệ thống truy xuất Tempo vẫn phải từ chối khi tài khoản không có quyền.
- Sampling/retention ảnh hưởng dữ liệu có thể tìm thấy, nhưng **không phải biện pháp phân quyền**.
- Một màn hình không trả trace có thể do không có dữ liệu, sampling, query sai hoặc quyền truy cập; không gộp các nguyên nhân thành một.

**Data links qua metrics → logs → traces** nên mang service/time range cần điều tra, nhưng mỗi backend phải độc lập thi hành quyền khi nhận request.

## 9. SQL: WHERE có biến không thay Row-Level Security

### 9.1. Một truy vấn SQL cho dashboard

Giả sử PostgreSQL chứa bảng minh họa **http_requests(ts, tenant_id, env, service, status)**. Một query có thể dùng Grafana macros và biến single/multi như:

~~~sql
SELECT
  date_trunc('minute', ts) AS time,
  COUNT(*) AS requests
FROM http_requests
WHERE $__timeFilter(ts)
  AND env = '$env'
  AND service IN (${service:sqlstring})
GROUP BY 1
ORDER BY 1;
~~~

Ví dụ sử dụng **${service:sqlstring}** là cách nội suy theo định dạng SQL quoted strings của Grafana; khi triển khai cần kiểm tra cú pháp thực theo plugin, kiểu biến và dữ liệu. Query minh họa nhóm các hàng theo phút; **mỗi hàng phải thực sự đại diện một request** thì count mới là requests.

Điều cốt yếu: **WHERE env = '$env'** là điều kiện do template tạo ra. Nó **không kiểm tra** người đang xem có quyền môi trường ấy. Tương tự, thêm **AND tenant_id = '$tenant'** trong query nhưng để người dùng tự chọn tenant **không phải cơ chế tenant isolation**.

### 9.2. Một SQL query đúng nghiệp vụ vẫn có thể sai bảo mật

Giả sử database account mà Grafana dùng được phép SELECT tất cả các tenant. Dashboard A thêm WHERE tenant_id='team-a'. Một user chỉ có quyền xem dashboard A vẫn **không được đảm bảo** bị giới hạn với team-a nếu họ có đường truy vấn cùng database account theo cách khác, hoặc có thể ảnh hưởng query template.

Phải giới hạn dữ liệu bằng một trong các cách phù hợp với hạ tầng:

- Database **Row-Level Security (RLS)** với **trusted session identity/role** phù hợp từng người hoặc tenant.
- Tài khoản/role/schema/view được giới hạn quyền và tách theo tenant.
- Query service/proxy tin cậy thực thi chính sách server-side trước khi gửi SQL.
- Data sources riêng với database identities/permissions riêng, được phân quyền sử dụng đúng.

**RLS chỉ hiệu lực đúng khi database biết được định danh đáng tin của tenant.** Nếu mọi người dùng Grafana truy vấn bằng **một shared superuser** hoặc một database account có quyền vượt RLS, hay tenant context được gán từ **$tenant** không đáng tin, việc “bật RLS” không tự biến thành tách biệt dữ liệu.

### 9.3. Nội suy biến và SQL injection là rủi ro khác

Việc tạo SQL bằng cách chèn text/variable còn cần xem **escaping và formatting**. Một Text box variable dùng trong SQL không nên được ghép thẳng thành identifier, đoạn WHERE hoặc cú pháp tùy ý.

Ví dụ sử dụng định dạng **sqlstring** cho các lựa chọn đã được xác định có thể giúp trích dẫn/escape chuỗi theo plugin, nhưng **không phải biện pháp phân quyền**, và cũng không có nghĩa mọi Grafana SQL data source đều tạo **prepared statements/bound parameters**. Cần dùng cơ chế an toàn do plugin/database hỗ trợ, validate input, giới hạn role và kiểm tra query nội suy.

**Không đưa credential hoặc câu query vượt quyền vào dashboard để “làm cho panel chạy được”.**

## 10. Nhiều tầng quyền trong kiến trúc Grafana

Một hệ thống vận hành thường có ít nhất các lớp sau:

| Lớp | Đối tượng được kiểm soát | Không tự bảo đảm |
|---|---|---|
| **Đăng nhập/xác thực** | Người dùng hoặc service identity là ai | Được phép đọc mọi data source |
| **Organization / team / RBAC** | Vai trò và quyền trong Grafana | Backend có tự phân quyền theo service label |
| **Folder/dashboard permissions** | Ai được xem/sửa dashboard, folder | Dữ liệu cùng backend nhưng không nằm trong dashboard |
| **Data source permissions** (nếu phiên bản/edition hỗ trợ) | Ai được query/quản lý một data source | Giới hạn từng row/series trong nguồn khi datasource dùng chung |
| **Backend/tenant policy** | Dữ liệu nào được trả cho danh tính/tenant | Dashboard có đặt biến/màu đúng |
| **Network/API/gateway controls** | Đường nào được phép truy cập query API | RLS/tenant đã được thực thi nếu credential quá rộng |
| **Alerting permissions/identity** | Ai sửa rule/contact point và evaluator query gì | Rule dùng cùng variable/current filter như dashboard |
| **Audit/observability của quyền** | Ghi lại truy vấn/truy cập được phép hay bị từ chối | Tự động chặn query nếu policy không tồn tại |

Tên quyền và khả năng **Data source permissions** có thể phụ thuộc phiên bản Grafana, edition và cách triển khai. Không suy mọi instance đều cung cấp cùng chi tiết RBAC. Khi cơ chế chi tiết không có, cần **tách data sources/backends hoặc áp query gateway/tenant policy đáng tin** thay vì dùng Hidden variables để lấp khoảng trống.

### 10.1. Dashboard Viewer không đồng nghĩa “chỉ xem số hiện trong panel”

Quyền **Viewer** cho phép những thao tác nào còn tùy cấu hình. Nhưng một người dùng được cấp quyền rộng đối với data source có thể có thêm đường khai thác query hợp lệ (Explore, panel trong dashboard họ được sửa, API/plugin...) theo hệ thống.

Muốn hạn chế dữ liệu, hãy hỏi: **backend có chặn truy vấn ngoài quyền dù nội dung query bị thay đổi không?** Đó là phép kiểm tra then chốt.

### 10.2. Chọn quyền theo nguyên tắc tối thiểu

- Nhóm vận hành checkout staging: chỉ được dùng các nguồn đã được giới hạn staging/checkout theo chính sách tương ứng.
- Nhóm điều tra production: được cấp production theo vai trò cần thiết, có giám sát truy cập.
- Nhóm data platform: có quyền rộng hơn nhưng không dùng credential admin chung trong mọi dashboard.
- Tác giả dashboard: quyền sửa panel không tự cho quyền thay đổi policies/backend identities.

**Đừng tối giản bằng cách cấp tất cả người dùng cùng một data source credential có quyền toàn bộ môi trường** nếu yêu cầu thực tế là tách tenant hoặc hạn chế dữ liệu.

## 11. Thiết kế một dashboard chung mà vẫn có cách ly dữ liệu

Giả sử doanh nghiệp có hai team:

| Team | Phạm vi được phép | Dashboard mong muốn |
|---|---|---|
| Team A | tenant-a, staging | Checkout Overview |
| Team B | tenant-b, staging | Checkout Overview |
| Đội SRE trung tâm | Theo quyền đã duyệt, có thể nhiều tenant | Cross-team incident overview |

Mục tiêu là dùng lại một **template dashboard**, nhưng không cho Team A đọc dữ liệu Team B.

### 11.1. Kiến trúc phù hợp

~~~mermaid
flowchart TD
    UA["User thuộc Team A"] --> GA["Grafana session/role"]
    UB["User thuộc Team B"] --> GB["Grafana session/role"]
    GA --> PA["Query path được cấp cho tenant-a"]
    GB --> PB["Query path được cấp cho tenant-b"]
    PA --> BA["Trusted backend/tenant isolation<br/>chỉ dữ liệu tenant-a"]
    PB --> BB["Trusted backend/tenant isolation<br/>chỉ dữ liệu tenant-b"]
    BA --> DA["Dashboard template<br/>env/service/region variables"]
    BB --> DB["Cùng cấu trúc dashboard<br/>nhưng dữ liệu tenant-b"]
~~~

Một triển khai thực tế có thể dùng **data sources tách theo tenant** với permissions riêng, hoặc **backend multi-tenant cùng query gateway có xác thực/ủy quyền đáng tin**. Mỗi lựa chọn có đánh đổi cấu hình, bảo trì và quyền; nguyên tắc bất biến là **tenant không được lấy từ dropdown do người xem tự sửa mà không có kiểm tra server-side**.

### 11.2. Vai trò của biến trong kiến trúc này

Một khi quyền đã được thực thi ở nguồn:

- **$env** giúp người dùng chọn môi trường **bên trong phạm vi được cấp**.
- **$service** giúp tập trung vào checkout hoặc payment **nếu có quyền**.
- **$region** giúp phân tích một vùng.
- **Include All** giúp xem mọi service **được phép**, không phải mọi service toàn công ty.
- **Data source variable** chỉ chọn các nguồn người dùng được phép truy vấn.

Variables vẫn rất hữu ích, nhưng **chỉ là giao diện tiện dụng trên một nền dữ liệu đã được bảo vệ**.

### 11.3. Không chỉ bảo vệ panel chính

Bộ chính sách phải bao trùm:

1. Panel queries.
2. Query variable/label values/metadata.
3. Explore và các query API được cấp.
4. Dashboard links và drilldown.
5. Shared/snapshot/export/public dashboard nếu tổ chức sử dụng các tính năng đó.
6. Alerting/scheduled queries và các service identities liên quan.
7. Dữ liệu truy xuất qua plugin hoặc đường proxy bổ sung.

Nếu chỉ kiểm tra panel A nhưng variable query có thể liệt kê tên series tenant B, vẫn tồn tại lộ thông tin metadata.

## 12. Chained variables không thay phân quyền

Một ví dụ biến phụ thuộc:

~~~text
$env = staging
   ↓
$service chỉ hiện services có nhãn env=staging
   ↓
$instance chỉ hiện instances theo service được chọn
~~~

Một cấu hình query variable Prometheus cổ điển minh họa ý tưởng:

~~~text
Variable service:
  Query type: Label values (hoặc classic query)
  Metric/selector: up{env="$env"}
  Label: service

Variable instance:
  Query type: Label values
  Metric/selector: up{env="$env", service=~"${service:regex}"}
  Label: instance
~~~

Tên trường query editor và syntax “classic query” tùy phiên bản/plugin; trong một số phiên bản có thể tương đương với **label_values(metric_selector, label)**. **Đây là hướng dẫn cấu hình query variable**, không phải một PromQL expression để đưa nguyên khối vào panel.

### 12.1. Điều chained variables làm tốt

- Giảm lựa chọn không liên quan.
- Giúp query có nhãn khớp và tránh No data do service/instance không tồn tại.
- Thu hẹp traffic của panel và hỗ trợ drilldown.
- Giảm việc người dùng phải ghi nhớ tên target.

### 12.2. Điều chained variables không làm được

- Không kiểm tra được người dùng có quyền xem env đó.
- Không ngăn query khác bỏ label **env**.
- Không tự ràng buộc Loki/Tempo tenant khi nguồn đa tenant dùng chung.
- Không biến danh sách options thành ACL.
- Không thay thế quyền đối với endpoints trả metadata/labels.

**Nếu variable query dựa trên data source có quyền quá rộng**, dropdown có thể tự hiển thị dữ liệu metadata ngoài ý định. Cần sửa quyền tại nguồn hoặc gateway, không chỉ thêm regex ẩn bớt labels.

## 13. Cách nội suy đúng giúp ổn định query nhưng không tăng quyền

### 13.1. PromQL: equality và regex khác nhau

**Một giá trị đơn:**

~~~promql
sum(rate(http_requests_total{
  env="$env",
  service="$service"
}[5m]))
~~~

**Nhiều service/All qua regex:**

~~~promql
sum by (service) (
  rate(http_requests_total{
    env="$env",
    service=~"${service:regex}"
  }[5m])
)
~~~

Grafana có thể format/escape nhiều giá trị thành regex dùng trong selector; dùng định dạng phù hợp với plugin. Nếu cấu hình **Multi-value/Include All**, một matcher **=** với chuỗi được nội suy thành danh sách regex thường không đúng ý nghĩa. Kiểm tra query được gửi đi trong **Query inspector**.

**Dù nội suy chính xác, nó vẫn chỉ quyết định query nào được gửi.**

### 13.2. LogQL: label matcher và pipeline filters

~~~logql
{env="$env", service=~"${service:regex}"}
  |= "timeout"
~~~

Nhãn service/env giảm phạm vi query; **|= "timeout"** lọc dòng. Nếu tenant boundary không được thực thi trong Loki/gateway, việc đặt thêm filter không giải quyết quyền.

### 13.3. SQL: chọn đúng escaping và tránh raw text

~~~sql
SELECT
  date_trunc('minute', ts) AS time,
  count(*) AS error_count
FROM http_requests
WHERE $__timeFilter(ts)
  AND env = '$env'
  AND service IN (${service:sqlstring})
  AND status >= 500
  AND status < 600
GROUP BY 1
ORDER BY 1;
~~~

Dạng nội suy **sqlstring** của Grafana có thể trích dẫn danh sách giá trị; cần xác nhận với SQL datasource plugin. Đừng để user nhập một đoạn điều kiện tùy ý để ghép thẳng vào query. Quan trọng hơn, **tenant và quyền dữ liệu phải được đảm bảo ở backend**, không nhờ vào những điều kiện SQL được tạo từ biến.

### 13.4. Các macro thời gian không phải chính sách truy cập

**$__timeFilter(ts)**, **$__interval**, **$__range** giúp làm query phù hợp thời gian/độ phân giải. Người xem có thể đổi time range theo quyền dashboard; nếu retention và quyền backend cho phép, họ có thể xem các giai đoạn khác.

Không dùng giới hạn time picker “Last 24h” làm biện pháp cấm xem dữ liệu lịch sử. Nếu có chính sách thời hạn truy cập, backend hoặc gateway phải thực thi nó.

## 14. Data links và chuyển từ metrics sang logs/traces

Một dashboard checkout có thể cho người trực chuyển qua:

~~~mermaid
flowchart LR
    M["Prometheus metric panel<br/>service=checkout, env=staging"] --> L["Explore Loki<br/>lọc logs theo service, env, time"]
    L --> T["Tempo trace view<br/>mở trace_id có thật"]
    M --> D["Checkout detailed dashboard"]
    D --> L
~~~

Lựa chọn **$service** và **$env** có thể đi theo data links, nhưng đây chỉ là **ngữ cảnh điều tra**, không phải quyền. Mỗi backend phải kiểm tra khả năng truy cập ở thời điểm request.

### 14.1. Không tin trace ID hay dashboard UID như một quyền truy cập

Một người biết **trace_id** không mặc nhiên được phép đọc trace đó. Nếu link tới Tempo chỉ cần ID và backend không kiểm tra tenant, đây là vấn đề phân quyền cần khắc phục.

Tương tự, dashboard UID không phải bí mật tạo quyền xem. Dashboard được cấp quyền phù hợp mới cho xem; dữ liệu query vẫn cần ranh giới tại nguồn.

### 14.2. Chú ý biến xuất hiện trong URL

Khi chia sẻ dashboard hoặc link Explore có tham số biến, không đưa **secret, token, internal credentials** vào query string. URL có thể nằm trong lịch sử trình duyệt, logs của hệ thống hoặc nơi chia sẻ link. Tenant IDs thông thường không thay credential hay authorization; tránh dựa vào việc giữ kín tenant name.

### 14.3. Mỗi nguồn dữ liệu có bộ quyền riêng

Người được phép xem Prometheus metrics của checkout không đương nhiên được xem Loki logs chứa thông tin người dùng hay Tempo traces của cùng service. Quy tắc truy cập có thể khác nhau theo loại dữ liệu nhạy cảm; data link phải tuân thủ chúng, không tìm cách thay đổi tenant bằng variable để đi vòng.

## 15. Dashboard, alert rules và báo cáo định kỳ

### 15.1. Alert evaluation không nhất thiết sử dụng dashboard variable

Một Grafana alert rule thường lưu query/expressions riêng và được đánh giá theo lịch. **Không giả định** rule chạy với giá trị **$env/$service** hiện tại của người mở dashboard. Tùy loại rule và tính năng, variables có thể không được hỗ trợ trực tiếp trong phần evaluation hoặc phải được thay bằng giá trị/query cụ thể.

Nếu alert rule dùng một service identity với phạm vi dữ liệu rộng, phải đánh giá quyền riêng của evaluator. Không để rule/routing tiết lộ nội dung tenant khác qua notification annotations.

### 15.2. Provisioning không làm biến thành authorization

Một dashboard JSON có biến Constant **tenant=team-a** có thể được provisioning sang nhiều môi trường. Nó vẫn là cấu hình trình bày. Khi sao chép dashboard, phải kiểm tra data source UID, account/tenant identity, folder permissions và backend policies ở môi trường đích.

Nếu một dashboard staging được deploy nhầm vào Grafana production và dùng data source production có quyền rộng, việc Constant còn là staging không phải một biện pháp bảo vệ tin cậy.

### 15.3. Snapshot, share và export phải được đánh giá riêng

Nếu môi trường hỗ trợ chia sẻ snapshot, public dashboard hoặc export dữ liệu, cần kiểm tra điều kiện quyền, dữ liệu có bị nhúng vào nội dung chia sẻ hay không và chính sách dữ liệu của tổ chức. Không suy “người được chia sẻ chỉ có dropdown staging” đồng nghĩa họ không thể đọc các số liệu đã được nhúng hoặc kết quả ngoài phạm vi trong snapshot.

## 16. Bài thực hành A — Biến điều khiển đúng nhưng không coi là quyền

Bài lab này chỉ cần Grafana và một data source Prometheus có thể truy vấn. Các tên metric/labels dưới đây là ví dụ; điều chỉnh theo lab đã được cấp.

### 16.1. Tạo dashboard

1. Mở dashboard thực hành có quyền sửa.
2. Vào phần **Dashboard settings → Variables** hoặc vị trí tương ứng.
3. Tạo **env** là Custom variable với các giá trị **staging, test** (chỉ trong lab).
4. Tạo **service** là Query variable, lấy tên services phù hợp với env từ data source được cấp.
5. Nếu môi trường không có nhãn **service**, chọn nhãn khác có thật và ghi rõ thay đổi.
6. Chọn default env=staging, service=checkout nếu có dữ liệu.

### 16.2. Tạo panel

Dùng query Prometheus minh họa:

~~~promql
sum by (service) (
  rate(http_requests_total{
    env="$env",
    service=~"${service:regex}"
  }[5m])
)
~~~

1. Chọn visualization **Time series**.
2. Đặt unit **requests/s**, title **Traffic — $env / $service**.
3. Chọn lần lượt các giá trị service có trong dropdown.
4. Bật Multi-value nếu cần, chạy lại query.
5. Bật Include All trong bản thực hành, kiểm tra query nội suy và số series.

**Bằng chứng phải ghi:** Sau mỗi lần chọn biến, Query inspector cho thấy query thay đổi, nhưng **không có bước nào ở đây thiết lập data authorization**.

### 16.3. Thử Hidden variable

1. Tạo một Constant variable minh họa **group=checkout-lab** hoặc ẩn biến có thể ẩn theo UI.
2. Quan sát dashboard có ít control hơn.
3. Kiểm tra query vẫn có thể sử dụng giá trị tương ứng.
4. Kết luận: ẩn một control chỉ thay giao diện; không thể coi đây là bằng chứng nhóm khác không đọc được dữ liệu.

**Không tự thử bằng cách truy cập dữ liệu production/tenant khác ngoài quyền được cấp.** Bài này chỉ yêu cầu nhận diện sự khác biệt về cơ chế.

## 17. Bài thực hành B — Kiểm tra quyền bằng hai vai trò được ủy quyền

Mục tiêu là kiểm chứng một yêu cầu bảo mật, không phải hướng dẫn vượt quyền. Thực hiện trong môi trường test với **hai tài khoản/roles thử nghiệm được quản trị viên cấp**.

### 17.1. Tình huống

Giả sử:

| Tài khoản thử nghiệm | Phạm vi dự kiến | Data source được cấp |
|---|---|---|
| tester-a | tenant-a / staging | staging-a |
| tester-b | tenant-b / staging | staging-b |
| admin-test | Có quyền review cấu hình/chính sách | Theo quyền quản trị được giao |

**Yêu cầu chấp nhận:** tester-a không thể lấy dữ liệu tenant-b, kể cả khi chọn option khác qua giao diện, query bằng công cụ được phép hoặc mở một link có **var-tenant=tenant-b**. Tương tự tester-b không thể lấy dữ liệu tenant-a.

### 17.2. Quy trình kiểm chứng

1. Quản trị viên xác nhận cấu hình tách data source/tenant/backend và tài khoản test.
2. Đăng nhập tester-a, mở dashboard chung và kiểm tra dữ liệu tenant-a được phép.
3. Kiểm tra các source/dashboards ngoài quyền có bị từ chối theo policy không.
4. Thực hiện một phép thử **ngoài quyền đã định nghĩa rõ** trong phạm vi test được cho phép, không sử dụng credential production.
5. Ghi lại kết quả: bị từ chối/không trả dữ liệu ngoài quyền, kèm source error code/log khi có thể.
6. Kiểm tra các **variable metadata/options** có làm lộ tên tenant-b không.
7. Kiểm tra data links từ metrics sang Loki/Tempo **không cấp quyền vượt quá**.
8. Thử tester-b theo quy trình đối xứng.
9. Khôi phục toàn bộ biến/dashboard test và báo lại cho quản trị viên nếu phát hiện quyền rộng.

**Không dùng “không nhìn thấy option” làm kết luận đạt.** Kết luận đạt khi backend/đường query thực sự hạn chế dữ liệu ngoài quyền, dưới các đường truy vấn được phép kiểm thử.

### 17.3. Phiếu kiểm thử

| Kiểm tra | Kỳ vọng | Kết quả thực tế cần ghi |
|---|---|---|
| tester-a xem dữ liệu A | Được phép | Pass/Fail và thời điểm |
| tester-a xem dữ liệu B ngoài quyền | Bị từ chối/không thể trả data B | Pass/Fail, thông báo lỗi |
| URL chọn tenant-b | Không cấp quyền mới | Pass/Fail |
| Query variable liệt kê service tenant-b | Không lộ metadata ngoài quyền | Pass/Fail |
| Data source variable chọn nguồn B | Không vượt quyền query nguồn B | Pass/Fail |
| Link Loki/Tempo sang B | Không trả logs/traces ngoài quyền | Pass/Fail |
| Dashboard export/share | Tuân thủ policy chia sẻ | Pass/Fail |
| tester-b theo trường hợp đối xứng | Không trả dữ liệu A | Pass/Fail |

Phân biệt kết quả **query rỗng do không có dữ liệu** với **bị từ chối bởi chính sách**. Khi test authorization, nên dùng dữ liệu test được biết chắc là có tồn tại và có owner xác nhận, tránh false positive do “No data”.

## 18. Kịch bản sự cố: một biến làm lộ dữ liệu production

Giả sử dashboard **Checkout Staging** được chia sẻ cho nhóm thử nghiệm. Tác giả tạo:

~~~text
Variable env:
  Type: Custom
  Values: staging
  Hide: true

Panel query:
  http_requests_total{env="$env",service="checkout"}
~~~

Data source phía sau là Prometheus dùng chung có quyền đọc **staging và production**. Người thiết kế tin rằng vì **env bị ẩn và chỉ có staging**, quyền đã được giới hạn.

### 18.1. Phân tích lỗi thiết kế

- Biến chỉ giúp query panel mặc định chọn staging.
- Hide chỉ ẩn giao diện điều khiển.
- Data source vẫn có quyền rộng hơn.
- Nếu có đường query hợp lệ được cấp qua Grafana/plugin/API hoặc variable đầu vào có thể bị thay đổi, phạm vi dữ liệu có nguy cơ vượt ý định.
- Nếu query variable dùng metadata source chung, người xem còn có thể nhìn tên production services qua dropdown.
- **Nguồn gây lỗi là chính sách quyền dữ liệu**, không phải vì Grafana có một dropdown.

### 18.2. Thiết kế lại đúng hướng

1. Xác định chính sách: nhóm test chỉ được đọc **staging**.
2. Áp cách ly staging/production tại **data source/backend/query gateway** bằng identity và quyền đáng tin.
3. Chỉ cấp nhóm test quyền đối với nguồn staging đã bị giới hạn; không cấp query credentials production.
4. Giữ variable **env=staging** để thuận tiện, nhưng coi nó là UI.
5. Bảo vệ cả label values/metadata, Explore, logs/traces và links.
6. Kiểm tra bằng role test được cấp rằng đổi input hay mở link khác không thể trả production.
7. Cập nhật tài liệu vận hành và chính sách provisioning để ngăn tái diễn.

### 18.3. Một báo cáo sự cố ngắn nên ghi

- **Phạm vi dữ liệu có nguy cơ**: môi trường/tenant nào đã có thể bị truy vấn.
- **Đường truy cập được xác nhận**: dashboard, variable query, API/plugin, link... chỉ khi có bằng chứng.
- **Nguyên nhân**: quyền datasource/backend không khớp với chính sách.
- **Khắc phục**: giới hạn trusted identity/tenant, thu hồi credential không cần thiết, kiểm tra lại.
- **Bằng chứng kiểm chứng**: hai vai trò thử nghiệm, các đường query bị từ chối đúng.
- **Điểm còn chưa chắc chắn**: log truy cập chưa đầy đủ, metadata đã bị thấy hay chưa.

Không được khẳng định đã xảy ra lộ dữ liệu thực tế chỉ vì **có một quyền cấu hình quá rộng**; phải phân biệt **rủi ro truy cập** và **bằng chứng một truy cập đã diễn ra**.

## 19. Những lỗi và ngộ nhận thường gặp

| Triệu chứng/quan niệm | Nguyên nhân hoặc hiểu sai | Hướng xử lý |
|---|---|---|
| “Dropdown chỉ có staging nên prod an toàn” | UI options không phải ACL | Áp quyền tại datasource/backend |
| “Tôi đã ẩn tenant variable” | Hidden/Constant không phải secret/identity | Không dùng làm tenant authorization |
| “Include All chỉ lấy dữ liệu người dùng được phép” | Điều này chỉ đúng nếu backend đã giới hạn quyền | Kiểm tra backend tenant policy |
| Variable query hiển thị tên services ngoài phạm vi | Endpoint label/metadata trả dữ liệu rộng | Giới hạn metadata query và source permissions |
| User xem dashboard A nhưng query được source B | Dashboard và data source permissions không tương đương | Rà soát RBAC, datasource query paths |
| Text box đưa vào SQL gây lỗi/sai query | Nội suy text thiếu validate/escape | Dùng formatting an toàn và query design phù hợp |
| SQL WHERE tenant_id='$tenant' bị coi là RLS | Variable do UI kiểm soát | Database RLS/trusted identity hoặc tenant-aware gateway |
| RLS bật nhưng mọi người dùng dùng chung tài khoản rộng | Policy không có user/tenant context tin cậy | Tách role/identity hoặc trusted session context |
| Link var-env=prod được hiểu là cấp quyền | URL chỉ là lựa chọn | Backend phải từ chối ngoài quyền |
| No data được coi là đã bị chặn | Có thể selector sai/mất metric | Kiểm tra lỗi auth và dữ liệu test được biết có tồn tại |
| Team A xem được tên tenant B dù không đọc metric B | Metadata/label APIs chưa được giới hạn | Bảo vệ endpoint metadata |
| Query Loki filter service nhưng vẫn đọc được tenant khác | Stream selector không phải tenant isolation | Trusted tenant mapping/gateway |
| Tempo tra bằng trace ID vẫn mở trace khác tenant | Truy vấn ID thiếu auth tenant | Kiểm tra quyền ở Tempo/query layer |
| Dashboard được provisioning với Constant tenant đúng | Cấu hình UI không thay policy | Review datasource UID, identity và RBAC |
| Alert rule gửi thông tin tenant B | Evaluator/notification dùng quyền rộng | Review rule identity và annotation |
| Panel transform ẩn field nhạy cảm | Vẫn có thể được truy vấn ở nguồn | Hạn chế tại nguồn; không dùng transform như bảo mật |
| User không có quyền Explore nên coi như an toàn | Có thể còn query API/dashboard/plugin path | Kiểm tra mọi đường query được cấp, backend auth |
| Shared data source vẫn dùng admin credential chung | Mọi tenant có thể cùng quyền rộng | Least privilege, tách nguồn hoặc tenant-aware proxy |
| Nhóm test cần một dashboard đa tenant | Thiếu cơ chế isolate theo identity | Template chung, nguồn/tenant policy tin cậy |
| Thay dashboard variable làm alert khác đi | Alert rule đánh giá độc lập | Kiểm tra rule query/identity, không suy từ UI |

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Dashboard có Custom variable **env=staging** và không có lựa chọn prod. Nếu data source cho phép truy vấn prod, có thể nói user chắc chắn bị cấm xem prod không?

**Câu 2.** Vì sao **Hide variable** hoặc **Constant variable** không phải cách bảo vệ tenant?

**Câu 3.** Khi **Multi-value/Include All** được bật, PromQL selector **service=~...** có tác dụng gì? Nó có tự thực thi quyền tenant không?

**Câu 4.** Một Query variable liệt kê các tên service khác team. Đây có thể là vấn đề gì ngay cả khi panel chính không hiển thị metrics của các service đó?

**Câu 5.** SQL query có **WHERE tenant_id = '$tenant'**. Người dùng tự thay được $tenant; database dùng chung credential có quyền mọi tenant. Vì sao chưa thể gọi đây là RLS đúng?

**Câu 6.** Người dùng không có quyền sửa dashboard, vậy có thể bỏ kiểm tra backend authorization không?

**Câu 7.** Biết một **trace_id** có cấp quyền đọc trace trong Tempo không?

**Câu 8.** Rule được đánh giá theo lịch có tự dùng lựa chọn **$service** đang chọn trong trình duyệt của người xem dashboard không?

**Câu 9.** Một query trả No data khi tester-a cố xem tenant-b. Có thể kết luận backend đã chặn quyền không nếu không biết tenant-b có dữ liệu không?

**Câu 10.** Hãy nêu ba lớp cần kiểm soát để chia sẻ dashboard với nhiều nhóm mà không chia sẻ dữ liệu ngoài quyền.

### Gợi ý đáp án

1. **Không.** Danh sách lựa chọn là UI. Quyền data source/backend phải bảo đảm không có đường truy vấn prod ngoài quyền.
2. Vì giá trị ẩn/cố định vẫn là input/cấu hình, không phải danh tính đáng tin mà backend xác thực.
3. Regex selector có thể chọn nhiều services; **không** tự cung cấp tenant authorization. Backend phải giới hạn kết quả được phép.
4. **Rò rỉ metadata** (tên service/nhãn) qua query variable/label API.
5. Tenant do user kiểm soát, database identity quá rộng; cần trusted tenant context, role/RLS hoặc tách data source/tenant.
6. **Không.** Phải bảo vệ backend vì có thể tồn tại URL, metadata, API, Explore/plugin hoặc các đường query hợp lệ khác.
7. **Không.** Tempo phải kiểm tra tenant/quyền khi tra theo ID.
8. **Không mặc định.** Alert rules có query và evaluator riêng, không phụ thuộc một browser viewer đang chọn gì.
9. **Không.** No data cũng có thể do nguồn rỗng/metric sai; test bằng dữ liệu biết chắc tồn tại và thông báo quyền.
10. Ví dụ: **RBAC/folder-dashboard**, **data source permissions** và **backend tenant policy/RLS/gateway**; phải đảm bảo mọi đường truy vấn đều tuân thủ chính sách.

## 21. Bài tập áp dụng cho một tổ chức

Một tổ chức có **Team Product**, **Team Finance** và **SRE**. Cả ba dùng Grafana. Product chỉ được xem logs/metrics của hệ thống đơn hàng; Finance chỉ được xem hệ thống thanh toán; SRE có quyền xử lý sự cố nhiều dịch vụ theo phê duyệt.

Thiết kế sơ bộ:

1. Nêu **các data sources, identities hoặc tenants** nào cần tách.
2. Xác định ai có quyền xem/chỉnh những folder/dashboard nào.
3. Chọn variables **env, service, region** để thuận tiện phân tích.
4. Chỉ ra nơi **bắt buộc thực thi** quyền service/tenant cho Prometheus, Loki, Tempo.
5. Viết một query PromQL có biến service nhưng giải thích vì sao nó không phải ACL.
6. Mô tả cách ngăn Product xem **label values** của Finance.
7. Thiết kế hai phép kiểm thử âm (negative tests) bằng tài khoản lab được cấp.
8. Cho biết một link từ checkout metric tới payment trace sẽ có kết quả gì khi Product không có quyền xem trace.
9. Nêu rủi ro dùng một SQL datasource với credential rộng và **Text box tenant**.
10. Đề xuất quy trình review khi provisioning một template dashboard cho ba nhóm.

**Một câu trả lời đạt:** variables điều khiển trải nghiệm dùng dashboard; mỗi nhóm chỉ truy vấn data source/backend được phép; tenant IDs và RLS lấy từ trusted identity; metadata, logs và traces cùng chịu quyền; link không nâng quyền; có kiểm thử cả positive và negative cases.

## 22. Checklist trước khi bàn giao dashboard nhiều nhóm

- [ ] Tôi phân biệt được **UI variables, query selectors và backend authorization**.
- [ ] Tôi không dùng **Hide/Constant/Custom** như bí mật hoặc cơ chế tenant isolation.
- [ ] Tôi hiểu **Multi-value/Include All** có thể mở rộng query và chi phí.
- [ ] Tôi đã xem query nội suy trong **Query inspector**.
- [ ] Tôi cấu hình query variables không lộ metadata ngoài quyền.
- [ ] Tôi hiểu quyền **folder/dashboard**, **data source**, **backend/tenant** là các lớp khác nhau.
- [ ] Tôi xác nhận người xem không truy vấn được dữ liệu ngoài quyền qua những đường được cấp.
- [ ] Tôi không dùng **SQL WHERE từ $tenant** thay RLS/trusted identity.
- [ ] Tôi kiểm tra escaping/formatting của biến trong PromQL, LogQL và SQL.
- [ ] Tôi không nhầm **No data** với **đã bị từ chối vì quyền**.
- [ ] Tôi bảo vệ cả truy vấn **labels/metadata**, không chỉ dữ liệu panel.
- [ ] Data links tới dashboard khác, Loki và Tempo tiếp tục tuân thủ chính sách.
- [ ] Tôi không đặt credentials/secrets trong variables hoặc URL.
- [ ] Tôi kiểm tra Alerting evaluator/service identity khi cảnh báo liên quan dữ liệu nhạy cảm.
- [ ] Tôi review quyền và datasource UID khi dùng provisioning.
- [ ] Tôi có nhóm owner phê duyệt yêu cầu data access cho từng team.
- [ ] Tôi đã chạy kiểm thử với **tài khoản/vai trò test được phép** cho cả trường hợp được phép và bị cấm.
- [ ] Tôi không dùng transformation, value mapping hoặc ẩn field để thay thế kiểm soát truy cập.
- [ ] Tôi lưu dashboard, mở lại và kiểm tra kết quả theo vai trò người xem hợp lệ.
- [ ] Tôi ghi rõ cách xử lý rủi ro nếu một data source hoặc tenant policy thay đổi.

## 23. Ghi nhớ

**Biến dashboard** là công cụ **điều khiển trải nghiệm và nội suy truy vấn**: giúp chọn service, environment, region, time range, nguồn dữ liệu hay bộ lọc. Nó không phải danh tính, không phải secret, không phải quyền xem dữ liệu. Dù một biến bị ẩn, bị đặt mặc định staging hoặc chỉ liệt kê vài lựa chọn, **cơ chế backend vẫn phải ngăn mọi truy vấn nằm ngoài quyền**.

Đối với Grafana kết hợp Prometheus, Loki, Tempo hoặc SQL, hãy thiết kế **quyền theo trusted identity/tenant/backend policy** trước, rồi mới dùng variables để người xem khám phá phần dữ liệu họ đã được phép truy cập. Kiểm tra cả panel queries, metadata, Explore, API, links, alerting và provisioning. **Một dashboard an toàn không chỉ hiển thị đúng dữ liệu theo lựa chọn hiện tại; nó phải không thể trả dữ liệu ngoài quyền qua những đường truy vấn được cấp.**
