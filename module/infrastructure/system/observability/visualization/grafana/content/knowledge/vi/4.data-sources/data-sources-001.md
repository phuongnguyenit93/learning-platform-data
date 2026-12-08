# Nguồn dữ liệu là kết nối đến backend và có định danh như thế nào

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **data source** trong Grafana là một cấu hình kết nối và truy vấn backend, phân biệt nó với hệ thống lưu trữ telemetry và với chính plugin data source.
- Phân biệt **name**, **UID**, **type**, định danh số nội bộ, URL và phạm vi organization của một data source.
- Mô tả cách panel, Explore, dashboard variable và liên kết giữa metrics, logs, traces tham chiếu một data source.
- Thực hiện quy trình cấu hình nguồn Prometheus, Loki, Tempo, kiểm tra truy vấn và nhận diện lỗi kết nối phổ biến.
- Giải thích vì sao cần giữ UID ổn định, bảo vệ thông tin xác thực và quản lý cấu hình bằng provisioning khi triển khai nhiều môi trường.

## 1. Data source trong Grafana thực chất là gì?

Trong hệ sinh thái quan sát hệ thống, **backend** là hệ thống cung cấp API và dữ liệu mà ta muốn truy vấn. Chẳng hạn:

- **Prometheus** lưu metrics dạng chuỗi thời gian và cung cấp API truy vấn PromQL.
- **Loki** tiếp nhận/lưu logs và cung cấp API truy vấn LogQL.
- **Tempo** lưu traces và cung cấp các API truy vấn, tìm kiếm traces.

**Data source trong Grafana** là một đối tượng cấu hình để Grafana biết **sử dụng plugin nào, kết nối đến endpoint nào, xác thực ra sao và dùng kết nối đó cho truy vấn nào**. Nó không đồng nghĩa với máy chủ Prometheus, Loki hay Tempo; cũng không tự thu thập, lưu trữ hoặc tạo ra telemetry của các hệ thống ấy.

Một data source có thể hiểu như một **kết nối có tên và định danh** trong Grafana. Người tạo dashboard chọn kết nối đó để chạy truy vấn, nhưng bản ghi metrics/logs/traces vẫn do backend tương ứng hoặc hạ tầng telemetry liên quan quản lý.

~~~mermaid
flowchart LR
    U["Người dùng trên trình duyệt"] --> G["Grafana: dashboard / Explore"]
    G --> C["Cấu hình data source<br/>type, UID, URL, auth..."]
    C --> P["Prometheus<br/>metrics"]
    C --> L["Loki<br/>logs"]
    C --> T["Tempo<br/>traces"]
~~~

Sơ đồ mô tả quan hệ logic. Thực tế Grafana sử dụng **plugin data source** để chuẩn bị, gửi và diễn giải truy vấn; lưu lượng đi qua Grafana server hoặc thành phần backend plugin tùy kiến trúc plugin và cấu hình. Không nên suy từ sơ đồ rằng trình duyệt luôn có quyền gọi trực tiếp API của các backend.

### Phân biệt ba khái niệm dễ nhầm

| Khái niệm | Bản chất | Ví dụ | Nếu thay đổi sẽ ảnh hưởng gì? |
| --- | --- | --- | --- |
| **Backend dữ liệu** | Dịch vụ cung cấp API/dữ liệu thực tế | Một cụm Prometheus | Dữ liệu, khả năng truy vấn, mạng, xác thực hoặc tính sẵn sàng |
| **Plugin data source** | Thành phần Grafana hiểu loại backend và ngôn ngữ truy vấn | Plugin loại \`prometheus\`, \`loki\`, \`tempo\` | Các tính năng trình soạn truy vấn, cách giao tiếp API, cách hiển thị |
| **Data source instance** | Bản ghi cấu hình cụ thể trong Grafana sử dụng plugin, URL và thông tin kết nối | \`Metrics - Production\` với UID \`metrics-prod\` | Dashboard và Explore tham chiếu instance này để biết truy vấn tới đâu |

Một plugin Prometheus có thể phục vụ **nhiều data source instance**: một tới Prometheus của production, một tới môi trường staging, một tới backend tương thích Prometheus API. Chúng có cùng **type** nhưng khác **UID**, URL và quyền truy cập.

Ngược lại, một backend có thể được cấu hình thành nhiều data source instance nếu có yêu cầu tổ chức, xác thực hoặc cách sử dụng khác nhau. Tuy nhiên việc nhân bản kết nối cần có lý do rõ ràng để tránh người dùng chọn nhầm.

## 2. Grafana định danh data source như thế nào?

Mỗi data source có nhiều thuộc tính. Một số được dùng để con người đọc, một số được dùng để Grafana xác định chính xác kết nối cần sử dụng.

| Thuộc tính | Ý nghĩa | Ví dụ | Cách sử dụng |
| --- | --- | --- | --- |
| **Name** | Tên hiển thị để người dùng nhận biết | \`Metrics - Production\` | Chọn từ danh sách trong UI, đọc khi vận hành |
| **UID** | Định danh ổn định của một instance trong phạm vi quản lý Grafana | \`metrics-prod\` | Dashboard JSON, tham chiếu panel, API, links và provisioning |
| **Type** | Mã plugin data source | \`prometheus\` | Chỉ Grafana cách xây dựng và xử lý truy vấn |
| **ID số nội bộ** | Khóa số do hệ thống quản lý, nếu API/cấu trúc dữ liệu trả về | Ví dụ \`12\` | Chủ yếu phục vụ thao tác nội bộ hoặc API cũ; không nên dùng làm khóa mang sang các môi trường |
| **URL/endpoint** | Địa chỉ dịch vụ backend mà Grafana sẽ kết nối | \`http://prometheus:9090\` | Đích kết nối mạng |
| **Organization** | Phạm vi tổ chức trong Grafana chứa đối tượng data source | Organization của đội vận hành | Giới hạn phạm vi quản lý và tra cứu theo tổ chức |
| **Default** | Data source được chọn mặc định trong một số luồng tạo truy vấn/panel | \`Metrics - Production\` | Tiện lợi lúc tạo mới; không làm các panel có tham chiếu riêng tự động đổi nguồn |

### 2.1. Name là nhãn dành cho con người

Ví dụ \`Prometheus\` quá mơ hồ khi đội ngũ có nhiều cụm và môi trường. Tên \`Metrics - Prod - APAC\` hoặc \`Logs - Staging\` gợi rõ **tín hiệu, môi trường, phạm vi**.

Tên data source không phải tên database, tên service hoặc tên panel. Đổi tên hiển thị không có nghĩa backend đã đổi. Với những tham chiếu hiện đại dựa trên UID, đổi tên thường không làm thay đổi UID; tuy vậy vẫn cần kiểm tra các script, cấu hình cũ hoặc tích hợp đang tra cứu theo **name**.

### 2.2. UID là khóa tham chiếu của data source

**UID (unique identifier)** giúp Grafana phân biệt các data source instance trong phạm vi Grafana/organization tương ứng. Khi tạo bằng giao diện, Grafana có thể tạo UID nếu người quản trị không đặt; khi provisioning, thường nên khai báo UID rõ ràng, có quy tắc và giữ ổn định.

Ví dụ hai kết nối:

| Name | Type | UID | URL |
| --- | --- | --- | --- |
| Metrics - Production | \`prometheus\` | \`metrics-prod\` | \`http://prometheus-prod:9090\` |
| Metrics - Staging | \`prometheus\` | \`metrics-staging\` | \`http://prometheus-staging:9090\` |

Chúng cùng type nhưng **không thể thay thế tùy ý**: dữ liệu của production và staging thuộc hai phạm vi khác nhau. Nếu panel checkout của production trỏ sang \`metrics-staging\`, đồ thị có thể vẫn hiển thị và truy vấn vẫn hợp lệ nhưng trả lời **sai câu hỏi vận hành**.

UID cũng không phải một mã định danh toàn cầu áp dụng mặc nhiên cho mọi cài đặt Grafana. Hai Grafana độc lập có thể dùng cùng chuỗi UID để chỉ hai kết nối khác nhau. Khi chuyển dashboard giữa các môi trường, cần bảo đảm UID bên đích trỏ đúng backend đã dự kiến.

### 2.3. Type không phải UID, và ID số không phải UID

Type trả lời câu hỏi *cần dùng plugin nào?* Một plugin \`prometheus\` có thể kết nối nhiều backend metrics. UID trả lời câu hỏi *chính xác bản ghi data source nào?*.

Định danh số nội bộ như \`12\` có thể khác ở các instance Grafana hoặc thay đổi khi tạo lại dữ liệu. Vì vậy, khi quản lý dashboard bằng mã nguồn hoặc chuyển giữa môi trường, dùng **UID có chủ đích** thường đáng tin cậy hơn số ID tự tăng.

### 2.4. Default không đồng nghĩa với duy nhất

Một organization có thể có nhiều data source. Data source mặc định hỗ trợ lựa chọn khởi đầu trong những tình huống UI cần một nguồn, nhưng panel được cấu hình chỉ rõ UID vẫn dùng nguồn đó. Đừng dựa vào cờ **Default** để bảo đảm mọi truy vấn trong dashboard chạy trên production; hãy kiểm tra tham chiếu thực tế của từng panel và biến.

## 3. Data source xuất hiện ở đâu khi tạo dashboard?

Trong Grafana, luồng công việc điển hình là:

1. Người quản trị hoặc người được cấp quyền tạo data source kết nối đến backend.
2. Người dùng mở **Explore** hoặc thêm **panel** trên dashboard.
3. Trình soạn truy vấn chọn data source và giao diện truy vấn thích hợp với plugin của nguồn đó.
4. Grafana gửi truy vấn theo cấu hình, nhận kết quả, sau đó biểu diễn trong panel hoặc Explore.

### 3.1. Tham chiếu trong panel

Một đoạn JSON minh họa thuộc tính quan trọng của panel metrics:

~~~json
{
  "datasource": {
    "type": "prometheus",
    "uid": "metrics-prod"
  },
  "targets": [
    {
      "refId": "A",
      "expr": "sum(rate(http_requests_total{service=\"checkout\"}[5m]))"
    }
  ]
}
~~~

Đây **chỉ là đoạn cấu hình minh họa**, không phải dashboard JSON đầy đủ để import. Điểm cần đọc là:

- \`datasource.type\` cho biết loại plugin được dùng.
- \`datasource.uid\` chọn **đúng instance** đã cấu hình; đây không phải URL backend.
- \`targets\` chứa các truy vấn theo ngôn ngữ mà plugin tương ứng hỗ trợ.
- \`refId: "A"\` là mã tham chiếu **truy vấn trong panel** để kết hợp biểu thức và transformations; nó **không phải UID của data source**.

Nếu xóa data source có UID \`metrics-prod\` rồi tạo một kết nối khác chỉ cùng tên \`Metrics - Production\` nhưng UID mới, các panel tham chiếu UID cũ có thể báo lỗi không tìm thấy data source. Việc tạo lại tên hiển thị không tự khôi phục quan hệ tham chiếu.

### 3.2. Tham chiếu trong Explore

Explore cho phép chọn một data source rồi gửi truy vấn trực tiếp từ giao diện:

| Data source được chọn | Truy vấn minh họa | Ý nghĩa |
| --- | --- | --- |
| \`metrics-prod\` (Prometheus) | \`up{job="checkout"}\` | Xem trạng thái scrape của những target phù hợp trong Prometheus; không đồng nhất với sức khỏe nghiệp vụ |
| \`logs-prod\` (Loki) | \`{service_name="checkout"} |= "timeout"\` | Tìm các dòng log chứa chữ timeout trong stream có nhãn đã cấu hình |
| \`traces-prod\` (Tempo) | \`{ resource.service.name = "checkout" }\` | Tìm traces theo thuộc tính resource của span nếu telemetry có trường đó |

> Các tên metric, nhãn log, thuộc tính trace là ví dụ. Backend thật có thể sử dụng cách đặt tên khác. Một truy vấn trả về rỗng chưa đủ chứng minh rằng không có sự cố; cần đối chiếu thời gian, quyền, dữ liệu đã ingest và nhãn thực tế.

Explore đặc biệt hữu ích khi cần thay đổi truy vấn, mở log đầy đủ, xem trace và xác nhận một giả thuyết điều tra. Một data source khai báo thành công nhưng không có telemetry liên quan trong khoảng thời gian đã chọn vẫn có thể trả về **No data**.

### 3.3. Variables, links và chuyển giữa tín hiệu

Dashboard variables có thể tham chiếu data source để điền danh sách giá trị lọc, hoặc thuộc loại **Data source** nhằm cho phép chọn giữa các kết nối cùng plugin. Khi thiết kế bộ lọc giữa production và staging, phải ghi rõ ai được quyền chuyển và khi nào việc chuyển là hợp lệ; chọn sai môi trường tạo ra kết quả hợp lệ về kỹ thuật nhưng sai về ngữ cảnh.

Các liên kết từ metrics sang logs/traces có thể sử dụng UID của data source đích trong cấu hình tương ứng, chẳng hạn derived fields của Loki hoặc các liên kết được Grafana/plugin hỗ trợ. Nếu đổi UID của Tempo mà không cập nhật liên kết, một nút “View trace” có thể mất khả năng mở đúng nơi, dù Tempo vẫn hoạt động.

Vì thế khi nói **liên kết tín hiệu**, cần kiểm tra cả hai phần: dữ liệu có mã tương quan (trace ID, service, thời gian...) **và** các data source được tham chiếu đúng theo UID, quyền, môi trường.

## 4. Quy trình tạo một data source

Tên màn hình cụ thể có thể khác theo phiên bản và quyền. Trong nhiều giao diện Grafana, người có quyền phù hợp vào **Connections → Data sources → Add new data source**; sau đó:

**Bước 1 — Chọn plugin phù hợp backend.** Ví dụ Prometheus cho API metrics tương thích Prometheus, Loki cho logs, Tempo cho traces. Cần bảo đảm plugin được cài đặt/hỗ trợ nếu sử dụng nguồn khác.

**Bước 2 — Đặt name và UID.** Đặt tên rõ môi trường và vai trò. Khi quản lý cấu hình bằng code, chọn UID ổn định, có quy tắc, ví dụ \`metrics-prod\`, \`logs-prod\`, \`traces-prod\`. Không tái sử dụng cùng UID cho các data source khác nhau trong cùng phạm vi nơi UID phải duy nhất.

**Bước 3 — Cấu hình URL và kết nối.** Ví dụ \`http://prometheus:9090\`, \`http://loki:3100\`, \`http://tempo:3200\` **chỉ là endpoint minh họa trong mạng lab**. Grafana server hoặc thành phần backend plugin phải có đường mạng và DNS tới endpoint, không phải chỉ máy tính của người đang mở trình duyệt.

**Bước 4 — Cấu hình xác thực và bảo mật khi cần.** Có thể cần TLS, CA, basic auth, token, proxy hoặc thông số mạng khác tùy backend. Quyền của tài khoản/backend token nên đúng mức tối thiểu cần cho truy vấn. Không chèn mật khẩu hoặc token vào tên hiển thị, ảnh chụp dashboard hoặc file cấu hình công khai.

**Bước 5 — Lưu và kiểm tra kết nối.** Dùng thao tác như **Save & test** khi plugin cung cấp. Kết quả thành công chứng minh một số kiểm tra kết nối/API của plugin đã đạt; không bảo đảm metric, log hoặc trace mong muốn đang tồn tại hay việc phân quyền dữ liệu đã đúng cho mọi truy vấn.

**Bước 6 — Kiểm tra bằng Explore.** Chọn đúng data source và khoảng thời gian, chạy truy vấn đơn giản có dữ liệu kỳ vọng. Tiếp tục kiểm tra panel, variables và các liên kết xuyên tín hiệu trong dashboard thực tế.

### Chú ý về \`localhost\`, container và địa chỉ backend

Một lỗi rất phổ biến: Grafana chạy trong container, Prometheus chạy trong container khác, nhưng URL data source lại đặt \`http://localhost:9090\`. Khi truy vấn chạy từ Grafana server/container, \`localhost\` có thể trỏ về **chính môi trường chạy Grafana**, không phải container Prometheus.

Trong môi trường container có cùng mạng và DNS nội bộ, URL dạng \`http://prometheus:9090\` thường phù hợp hơn nếu \`prometheus\` là tên dịch vụ có thể phân giải. Khi backend ở máy hoặc mạng khác, cần URL thực tế từ nơi Grafana gửi truy vấn, đồng thời kiểm tra firewall, chứng chỉ và cơ chế xác thực. Không sao chép các URL lab vào production.

## 5. Thiết kế định danh và quyền truy cập cho nhiều môi trường

Tổ chức vận hành có thể cần kết nối nhiều cụm và nhiều loại dữ liệu. Một quy ước nhất quán giảm nguy cơ người dùng xem nhầm dữ liệu.

| Môi trường | Tín hiệu | Name gợi ý | UID gợi ý | Type |
| --- | --- | --- | --- | --- |
| Production | Metrics | Metrics - Production | \`metrics-prod\` | \`prometheus\` |
| Production | Logs | Logs - Production | \`logs-prod\` | \`loki\` |
| Production | Traces | Traces - Production | \`traces-prod\` | \`tempo\` |
| Staging | Metrics | Metrics - Staging | \`metrics-staging\` | \`prometheus\` |
| Staging | Logs | Logs - Staging | \`logs-staging\` | \`loki\` |
| Staging | Traces | Traces - Staging | \`traces-staging\` | \`tempo\` |

Quy ước trên chỉ để minh họa; trong thực tế có thể cần thêm region, cluster hoặc tenant. Điều quan trọng là **tên cho người đọc dễ nhận biết, UID bền vững và endpoint/credential đúng với phạm vi dữ liệu**.

### 5.1. Phạm vi organization và quyền

Grafana có khái niệm **organization** để tổ chức người dùng và các đối tượng như data source. Một UID chỉ có ý nghĩa trong phạm vi Grafana và organization phù hợp; không nên xem UID là địa chỉ truy cập dữ liệu bất kể ngữ cảnh.

Được phép xem dashboard không tự động chứng minh người đó được phép truy vấn mọi data source hay mọi dữ liệu backend. Khả năng quản lý quyền truy vấn và quyền sửa data source phụ thuộc mô hình phân quyền, phiên bản và gói Grafana; các tính năng data source permissions chuyên biệt có thể không có ở mọi phiên bản. Quyền tại Grafana cần kết hợp với quyền ở backend/tenant.

**Ẩn một panel, biến lọc hoặc option khỏi giao diện không phải một cơ chế bảo vệ dữ liệu.** Nếu cần cách ly production, tenants hoặc dữ liệu nhạy cảm, hãy đánh giá quyền truy vấn thật, credentials mà Grafana dùng để gọi backend và thiết kế môi trường riêng khi cần.

### 5.2. Mối liên hệ giữa quyền, liên kết và vận hành

Giả sử dashboard checkout có panel Prometheus và nút chuyển sang log liên quan ở Loki:

1. Panel phải trỏ đúng UID nguồn metrics.
2. Link phải chuyển sang UID nguồn logs thích hợp và giữ cùng time range, service, environment.
3. Người xem cần có quyền thực tế với data source logs và dữ liệu trong backend.
4. Logs cần mang nhãn/mã tương quan phù hợp; nếu thiếu, liên kết đúng kỹ thuật vẫn có thể không tìm thấy bản ghi.

Một lỗi “permission denied” khi mở Explore là khác với lỗi “data source not found” hoặc truy vấn trả về “No data”. Phân biệt được những lớp lỗi này giúp khoanh vùng sự cố cấu hình nhanh hơn.

## 6. Provisioning để giữ định danh ổn định

Khi chỉ có một môi trường lab, tạo data source trong UI là cách dễ học. Khi vận hành nhiều Grafana, cần tái tạo kết nối nhất quán hoặc triển khai bằng hạ tầng dạng code, có thể sử dụng **provisioning** từ file YAML được quản lý phiên bản.

Ví dụ file cấu hình provisioning data sources:

~~~yaml
apiVersion: 1

datasources:
  - name: Metrics - Production
    uid: metrics-prod
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false

  - name: Logs - Production
    uid: logs-prod
    type: loki
    access: proxy
    url: http://loki:3100
    isDefault: false
    editable: false

  - name: Traces - Production
    uid: traces-prod
    type: tempo
    access: proxy
    url: http://tempo:3200
    isDefault: false
    editable: false
~~~

**Cách đọc ví dụ:**

- \`apiVersion: 1\` là trường phiên bản cấu trúc file provisioning data source.
- Mỗi phần tử trong \`datasources\` là **một instance cấu hình**, không phải một plugin mới.
- \`type\` xác định plugin; \`uid\` ổn định để dashboard tham chiếu; \`url\` chỉ endpoint cần truy cập.
- \`access: proxy\` biểu thị kiểu truy cập qua backend Grafana trong cấu hình provisioning tương ứng, không phải địa chỉ proxy mạng cụ thể.
- \`isDefault\` xác định data source mặc định trong tổ chức/phạm vi liên quan; ví dụ này chỉ chọn một mặc định.
- \`editable: false\` thể hiện mong muốn quản lý từ cấu hình được provision thay vì người dùng chỉnh sửa trực tiếp qua UI.

Các URL trên là **địa chỉ lab giả định**, không dùng nguyên xi cho production. File provisioning thường được đặt ở vị trí cấu hình provisioning của Grafana (ví dụ thư mục \`provisioning/datasources\` trong cấu trúc cài đặt tương ứng), sau đó được Grafana đọc theo quy trình khởi động/cập nhật được hỗ trợ. Cách nạp lại cấu hình và hành vi cập nhật/xóa tùy phiên bản, nên cần thử trong môi trường kiểm soát.

**Không ghi thông tin bí mật thật vào YAML được commit công khai.** Với cấu hình cần token hoặc mật khẩu, hãy dùng cách quản lý bí mật phù hợp và cơ chế trường bảo mật của plugin/provisioning (chẳng hạn \`secureJsonData\` với giá trị được cấp an toàn ở môi trường chạy). Không nhầm \`jsonData\` thông thường với nơi giữ bí mật.

### 6.1. UID ổn định giúp dashboard có thể di chuyển

Giả sử dashboard có panel:

~~~json
{
  "datasource": {
    "type": "loki",
    "uid": "logs-prod"
  }
}
~~~

Nếu môi trường Grafana đích đã có data source với UID \`logs-prod\` trỏ tới Loki phù hợp, tham chiếu được duy trì theo thiết kế. Nếu UID khác, cần ánh xạ hoặc sửa cấu hình dashboard trong quy trình import/deploy; **cùng name không đủ để bảo đảm hoạt động**.

Khi dùng cùng UID trên nhiều Grafana độc lập, hãy bảo đảm nó mang cùng **ý nghĩa môi trường**. Ví dụ \`logs-prod\` không nên âm thầm chỉ staging ở một Grafana mà production ở Grafana khác. Mức độ nhất quán về semantics quan trọng ngang với việc tránh lỗi “data source not found”.

### 6.2. Thay đổi và vòng đời data source

- **Đổi name:** thường giữ được các tham chiếu dựa trên UID; kiểm tra các tích hợp tra cứu theo name.
- **Đổi URL/backend:** UID không đổi nhưng **nguồn dữ liệu thực tế đã thay đổi**; cần đánh giá tác động tới dashboard, alert rules và liên kết trước khi triển khai.
- **Đổi UID:** có thể phá vỡ dashboard JSON, variables, liên kết logs/traces hoặc các cấu hình khác tham chiếu UID cũ; cần kế hoạch thay thế tham chiếu.
- **Xóa rồi tạo lại:** không mặc định có UID cũ; cần chủ động khai báo UID nếu muốn giữ tính liên tục.
- **Thay plugin type:** không chỉ là đổi tên kết nối; ngôn ngữ truy vấn và khả năng hiển thị có thể không còn tương thích.

Với provisioning qua nhiều phiên bản Grafana, nên quản lý thay đổi có kiểm soát và kiểm tra các tham chiếu đã triển khai, tránh để cấu hình từ một bản deploy cũ ghi đè thay đổi mới.

## 7. Chẩn đoán sự cố: lỗi nằm ở lớp nào?

Khi một panel không hiện dữ liệu, hãy phân biệt lỗi kết nối backend, lỗi định danh data source, lỗi truy vấn và lỗi dữ liệu. Không nên kết luận ngay rằng Prometheus hoặc ứng dụng đang hỏng.

| Triệu chứng | Khả năng cần kiểm tra | Hành động phù hợp |
| --- | --- | --- |
| **Data source not found** | UID đã bị đổi, xóa hoặc dashboard import sang Grafana chưa có nguồn tương ứng | Kiểm tra UID trong panel/dashboard và danh sách data source của organization hiện tại; sửa mapping đúng môi trường |
| Không thấy data source trong danh sách chọn | Quyền, organization, plugin, cách cấu hình biến lọc hoặc nguồn chưa được tạo | Xác nhận đúng tổ chức, quyền truy cập và data source được cấu hình |
| **Save & test** thất bại vì kết nối | URL không reachable từ Grafana server, DNS sai, cổng đóng, TLS/proxy sai | Kiểm tra endpoint từ môi trường chạy Grafana; xác nhận route mạng và chứng chỉ |
| **401/403** từ backend | Token, basic auth hoặc quyền tenant không đúng | Kiểm tra phương thức xác thực và quyền trên backend; không ghi token vào log chia sẻ |
| Kết nối thành công nhưng **No data** | Sai khung thời gian, nhãn/metric không tồn tại, ingest trễ, scrape lỗi, chọn nhầm môi trường | Chạy truy vấn đơn giản trong Explore; kiểm tra nguồn thu thập và nhãn thực tế |
| Truy vấn báo lỗi cú pháp | Dùng ngôn ngữ không phù hợp plugin, nhầm label hoặc hàm | Kiểm tra type của data source và cú pháp PromQL/LogQL/TraceQL tương ứng |
| Panel hiển thị dữ liệu staging trên dashboard production | Chọn nhầm UID, cấu hình default hoặc variable cho phép chuyển nguồn | Kiểm tra UID từng panel, biến và endpoint; đặt quy ước và quyền phù hợp |
| Liên kết mở log/trace bị lỗi | UID đích sai, thiếu trace ID, không có dữ liệu cùng thời gian hoặc thiếu quyền | Kiểm tra tham chiếu data source đích, trường tương quan và quyền truy cập |
| Query chạy rất chậm | Khoảng thời gian quá rộng, cardinality cao, backend quá tải hoặc truy vấn chưa tối ưu | Giới hạn phạm vi/tính toán; kiểm tra hiệu năng nguồn và query inspector khi thích hợp |

### Quy trình kiểm tra có thứ tự

1. **Kiểm tra định danh:** Panel đang dùng \`type\` và \`uid\` nào? Data source đó có tồn tại trong đúng Grafana/organization không?
2. **Kiểm tra cấu hình kết nối:** UID đó trỏ tới URL nào? Backend thực sự có thể truy cập từ Grafana không? Có lỗi xác thực không?
3. **Kiểm tra truy vấn:** Truy vấn có dùng đúng ngôn ngữ/plugin, metric/label/attribute và đơn vị không?
4. **Kiểm tra ngữ cảnh:** Time range, biến \`environment\`, \`service\`, tenant, cluster và sampling có đúng không?
5. **Kiểm tra dữ liệu gốc:** Explore trả gì? Backend đã nhận telemetry hay chưa? Bản ghi có thể bị trễ hoặc ngoài thời gian lưu không?

Nếu data source trả về số liệu hợp lệ nhưng sai môi trường, vấn đề có thể **nguy hiểm hơn một thông báo lỗi rõ ràng**, vì người trực sẽ đưa ra quyết định dựa trên dữ liệu nhầm lẫn.

## 8. Thực hành: tạo kết nối và xác nhận tham chiếu

**Bối cảnh:** Một đội vận hành checkout có Prometheus, Loki và Tempo cho production, đồng thời có môi trường staging riêng. Đội muốn một dashboard production với metrics, link logs và trace để điều tra HTTP 5xx.

**Phần A — Thiết kế định danh.**

1. Lập bảng gồm \`name\`, \`type\`, \`uid\`, \`url\`, môi trường cho sáu data source (ba production, ba staging).
2. Chọn một quy tắc tên và UID; giải thích vì sao cùng \`type=prometheus\` vẫn cần hai UID khác nhau.
3. Chỉ định kết nối mặc định cho dashboard production và giải thích vì sao vẫn phải chỉ rõ UID trong các panel quan trọng.

**Phần B — Cấu hình và truy vấn.**

4. Cấu hình một data source Prometheus với UID \`metrics-prod\`, endpoint chỉ định trong lab và thông tin xác thực cần thiết. Dùng **Save & test**, sau đó mở Explore.
5. Chạy một truy vấn có ý nghĩa với dữ liệu lab; nếu có metric \`up\`, có thể thử \`up\` để xác nhận Prometheus trả về series. Ghi rõ \`up\` phản ánh scrape target chứ không tự chứng minh transaction checkout thành công.
6. Thực hiện tương tự cho Loki/Tempo với truy vấn tương ứng khi có dữ liệu; ghi lại UID thực tế được sử dụng.

**Phần C — Kiểm chứng tham chiếu.**

7. Tạo hoặc xem một panel có \`datasource.uid = "metrics-prod"\`. Thử đổi **name** mà giữ UID, kiểm tra tác động; sau đó mô tả điều gì có thể xảy ra nếu một môi trường khác chỉ có UID \`metrics-staging\`.
8. Thiết kế một data link dẫn từ log có \`trace_id\` sang nguồn Tempo có UID \`traces-prod\`. Nêu điều kiện để link hoạt động và quyền cần có.
9. Giả lập trường hợp kết nối thành công nhưng truy vấn trả rỗng; phân biệt ba giả thuyết: sai source, sai time range, chưa có dữ liệu.

**Tiêu chí đạt:**

- Người học phân biệt được backend, plugin và instance; biết **UID là khóa để tham chiếu instance**, type là loại plugin, name là tên hiển thị.
- Các data source production và staging không trùng mục đích, UID được quản lý ổn định và không trỏ nhầm backend.
- Một panel có thể truy vấn dữ liệu thật qua Explore; biết phân biệt lỗi kết nối, lỗi định danh và không có dữ liệu.
- Không đưa bí mật xác thực vào dashboard hay tài liệu chia sẻ; có cách kiểm chứng liên kết giữa logs và traces.

## 9. Những điều cần ghi nhớ

1. **Data source là một kết nối được cấu hình trong Grafana tới backend dữ liệu**, thường thông qua một plugin tương ứng; nó không phải chính kho metrics, logs hay traces.
2. **Name để con người đọc, type để chọn plugin, UID để tham chiếu đúng instance, URL để tới backend**. Định danh số nội bộ không thích hợp làm khóa ổn định khi chuyển giữa môi trường.
3. **Một plugin có thể có nhiều data source instance**, vì các môi trường, cluster và quyền truy cập khác nhau cần được phân biệt.
4. **Panel, Explore, variables và liên kết tín hiệu phụ thuộc vào cấu hình nguồn và ngữ cảnh truy vấn**; kết quả đúng cú pháp chưa chắc đã đúng môi trường.
5. **Provisioning và quy ước UID ổn định** giúp quản lý dashboard có thể tái tạo, nhưng vẫn cần kiểm soát URL, credentials, quyền và mapping giữa các Grafana độc lập.
6. Khi panel không có dữ liệu, hãy kiểm tra **UID → endpoint/permission → truy vấn → time range/labels → telemetry gốc** để xác định đúng lớp xảy ra sự cố.
