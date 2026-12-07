# Cảnh báo bằng Grafana hoặc thành phần bên ngoài cho InfluxDB 3

> **Chương:** Dashboard và cảnh báo  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Xây dựng cảnh báo cho InfluxDB 3 bằng Grafana Alerting hoặc các thành phần bên ngoài. Bài tập trung vào InfluxDB 3 Core, truy vấn SQL, quy tắc ngưỡng, trạng thái cảnh báo, định tuyến thông báo và Processing Engine; không giả định các cơ chế Tasks/Checks của InfluxDB 2.x tồn tại nguyên dạng trong InfluxDB 3.

## 1. Vì sao cần một hệ thống cảnh báo bên ngoài?

InfluxDB lưu trữ và truy vấn dữ liệu chuỗi thời gian. Một hệ thống cảnh báo còn cần thực hiện nhiều việc khác:

- Đánh giá điều kiện theo chu kỳ hoặc khi dữ liệu thay đổi.
- Theo dõi trạng thái Normal, Pending, Firing và Resolved.
- Phân biệt dữ liệu không có với giá trị đo bằng 0.
- Chống cảnh báo chập chờn khi một mẫu đo vượt ngưỡng trong thời gian rất ngắn.
- Gộp nhiều cảnh báo cùng nguyên nhân.
- Định tuyến tới đúng nhóm trực vận hành.
- Gửi thông báo qua email, Slack, webhook hoặc hệ thống quản lý sự cố.
- Theo dõi lịch sử gửi, retry và khoảng thời gian bảo trì.

Với InfluxDB 3, Grafana là lựa chọn phổ biến vì InfluxDB datasource của Grafana hỗ trợ truy vấn SQL/InfluxQL và Grafana Alerting cung cấp rule evaluator, contact points, notification policies, silences và mute timings.

InfluxDB 3 Core cũng có Processing Engine để chạy plugin Python theo sự kiện ghi, lịch hoặc HTTP request. Plugin có thể kiểm tra ngưỡng, ghi log, gọi dịch vụ bên ngoài hoặc tạo dữ liệu dẫn xuất. Đây là cơ chế mở rộng tự động hóa trong database; nếu cần quản lý escalation, lịch trực, nhóm nhận tin và lịch sử thông báo đầy đủ, nên để Grafana hoặc hệ thống quản lý cảnh báo bên ngoài đảm nhiệm.

Một luồng điển hình:

~~~mermaid
flowchart LR
    A["Telegraf / ứng dụng / cảm biến"] --> B["InfluxDB 3 Core"]
    B --> C["SQL query"]
    C --> D["Grafana Alerting"]
    D --> E["Alert rule và trạng thái"]
    E --> F["Notification policies"]
    F --> G["Email / Slack / Webhook / PagerDuty"]
    B -. "Scheduled plugin hoặc WAL trigger" .-> H["Processing Engine"]
    H --> I["Log / Webhook / dịch vụ cảnh báo"]
~~~

Không cần dựng thêm một hệ thống cảnh báo nếu dashboard chỉ phục vụ quan sát thủ công. Hãy thêm alert evaluator khi cần phát hiện sự cố và thông báo chủ động.

## 2. Phân biệt InfluxDB, Grafana và Alertmanager

Ba thành phần có trách nhiệm khác nhau:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| InfluxDB 3 Core | Lưu và truy vấn time-series data; cung cấp Processing Engine | SQL query trên bảng sensor_readings |
| Grafana Alerting | Đánh giá query, duy trì trạng thái alert, tính thời gian pending | Nhiệt độ trung bình vượt 80°C liên tục 5 phút |
| Alertmanager hoặc notification service | Nhóm, định tuyến, silence và chuyển thông báo | Gửi cảnh báo mức critical tới nhóm on-call |

Grafana có Alertmanager tích hợp để quản lý notification resources. Nếu dùng một Alertmanager bên ngoài như Prometheus Alertmanager, cần có thành phần đánh giá điều kiện và gửi alert vào Alertmanager. Alertmanager chủ yếu xử lý định tuyến/thông báo; nó không tự truy vấn SQL InfluxDB 3 để tính ngưỡng.

Trong mô hình Grafana-managed alert, Grafana truy vấn InfluxDB, đánh giá điều kiện và chuyển alert tới contact point hoặc notification policy. Không cần triển khai Prometheus chỉ để gửi email hoặc webhook nếu Grafana đã đáp ứng nhu cầu.

## 3. Phiên bản và ngôn ngữ truy vấn cần dùng

InfluxDB 3 không hỗ trợ Flux. Với InfluxDB 3 Core, chọn SQL cho triển khai mới; InfluxQL vẫn có thể dùng trong các tình huống tương thích.

| Sản phẩm | Ngôn ngữ truy vấn phù hợp | Ghi chú |
| --- | --- | --- |
| InfluxDB 1.x | InfluxQL | Flux có mặt từ một số phiên bản 1.x mới hơn |
| InfluxDB 2.x | Flux hoặc InfluxQL | InfluxQL cần DBRP mapping khi truy vấn bucket qua compatibility API |
| InfluxDB 3 Core | SQL hoặc InfluxQL | Không dùng Flux |
| InfluxDB 3 Enterprise | SQL hoặc InfluxQL | Kiểm tra tính năng theo edition/version |

Bài này dùng SQL và API của InfluxDB 3 Core. Không sao chép query Flux from(bucket: ...) từ tài liệu InfluxDB 2.x sang datasource SQL của InfluxDB 3.

### 3.1. Phiên bản Grafana

Tài liệu InfluxDB 3 Core hiện hướng dẫn dùng Grafana 12.2 trở lên với feature flag newInfluxDSConfigPageDesign để bật giao diện cấu hình InfluxDB datasource mới. InfluxDB datasource standalone mới yêu cầu Grafana 12.3 trở lên; từ Grafana 13.2, plugin được đóng gói sẵn theo mô hình standalone.

Nếu dùng giao diện cấu hình mới trên phiên bản Grafana cần feature flag, thêm vào grafana.ini:

~~~ini
[feature_toggles]
enable = newInfluxDSConfigPageDesign
~~~

Khởi động lại Grafana sau khi thay đổi. Tên mục Product trong giao diện có thể khác giữa các bản plugin; đối chiếu tài liệu đúng phiên bản và xác nhận bằng nút Save & test trước khi tạo alert rule.

## 4. Kết nối Grafana với InfluxDB 3 Core

### 4.1. Chuẩn bị endpoint và token

InfluxDB 3 Core thường lắng nghe HTTP API ở port 8181. Ví dụ endpoint nội bộ:

~~~text
https://influxdb.example.internal:8181
~~~

Dùng token có quyền đọc database mà Grafana cần truy vấn. Không dùng token ghi hoặc token quản trị rộng hơn mức cần thiết chỉ để vẽ biểu đồ. Nếu môi trường chỉ cung cấp admin token, giới hạn quyền truy cập secret đó vào Grafana server và không chia sẻ nó với người xem dashboard.

Grafana server kết nối tới InfluxDB bằng server-side datasource access. Người dùng dashboard không cần biết token hoặc gửi token trực tiếp từ trình duyệt.

### 4.2. Thêm InfluxDB datasource

Trong Grafana:

1. Mở **Connections → Data sources**.
2. Chọn **Add data source** và tìm **InfluxDB**.
3. Đặt tên datasource dễ nhận biết, ví dụ InfluxDB3-Core.
4. Nhập URL của InfluxDB 3 Core.
5. Chọn query language **SQL**.
6. Nhập tên database, ví dụ telemetry.
7. Cấu hình token đọc database trong phần xác thực.
8. Lưu bằng **Save & test**.

Các trường chính:

| Trường | Giá trị ví dụ | Ý nghĩa |
| --- | --- | --- |
| URL | https://influxdb.example.internal:8181 | Endpoint InfluxDB 3 Core |
| Query language | SQL | Ngôn ngữ truy vấn |
| Database | telemetry | Database chứa dữ liệu |
| Token | Token có quyền Read | Xác thực datasource |
| Output format | Time series | Dùng cho biểu đồ và alert query |

Trong tài liệu cấu hình InfluxDB 3 Core, giao diện mới có thể chưa hiển thị lựa chọn Product mang tên Core; hướng dẫn hiện tại nêu lựa chọn Enterprise 3.x cho một số phiên bản giao diện đó. Đây là khác biệt của menu datasource, không phải chỉ dấu để thay đổi edition của server. Hãy xác nhận endpoint và quyền bằng Save & test, sau đó chạy một SQL query nhỏ trong Explore.

### 4.3. SQL dùng Flight SQL và yêu cầu HTTP/2

Với query SQL, Grafana dùng Flight SQL qua gRPC. Vì vậy:

- Kết nối trực tiếp tới InfluxDB phải hỗ trợ HTTP/2.
- Nếu đi qua HAProxy, nginx, ingress hoặc load balancer, proxy phải chuyển tiếp HTTP/2/gRPC đúng cách.
- Nếu TLS chưa được cấu hình, datasource có tùy chọn Insecure Connection cho môi trường thử nghiệm; production nên dùng TLS hợp lệ.
- InfluxQL dùng HTTP/1.1 nên không chịu cùng yêu cầu HTTP/2 của Flight SQL.

Một proxy chỉ chuyển tiếp HTTP/1.1 có thể làm SQL query thất bại dù endpoint HTTP của InfluxDB vẫn truy cập được bằng curl.

## 5. Kiểm tra dữ liệu trước khi tạo alert

Giả sử database telemetry có bảng sensor_readings với các cột:

| Cột | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| time | Timestamp của phép đo | 2026-12-07T08:15:00Z |
| site | Tag vị trí | plant-a |
| sensor_id | Tag thiết bị | sensor-17 |
| temperature_c | Field nhiệt độ | 28.4 |
| humidity_pct | Field độ ẩm | 61.2 |

Trong Grafana Explore, chọn datasource InfluxDB3-Core và chạy query kiểm tra:

~~~sql
SELECT
    time,
    site,
    sensor_id,
    temperature_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '15 minutes'
  AND site = 'plant-a'
ORDER BY time DESC
LIMIT 100
~~~

Kiểm tra:
- Query trả dữ liệu trong khoảng thời gian dự kiến.
- time là cột timestamp và được trả về trong kết quả.
- Tên bảng/cột đúng với schema thực tế.
- Giá trị field có kiểu số, không phải chuỗi.
- Timestamp được ghi theo thời gian sự kiện, không phải thời gian dashboard nhận dữ liệu.
- Token có quyền đọc đúng database.

Grafana cần cột thời gian để dựng time series. Khi query chỉ trả một bảng tổng hợp không có cột timestamp, chọn output Table nếu phù hợp; alert time-series thường cần timestamp và một hoặc nhiều cột số.

## 6. Viết SQL query phù hợp cho alert

Alert query cần nhỏ, có time range và trả về dữ liệu mà Grafana có thể đánh giá. Với InfluxDB 3 SQL datasource, Grafana hỗ trợ macro $__timeFilter(time) và $__dateBin(time).

Ví dụ tính nhiệt độ trung bình theo từng phút cho mỗi cảm biến:

~~~sql
SELECT
    $__dateBin(time) AS time,
    sensor_id,
    AVG(temperature_c) AS avg_temp_c
FROM sensor_readings
WHERE $__timeFilter(time)
  AND site = 'plant-a'
GROUP BY $__dateBin(time), sensor_id
ORDER BY time
~~~

Giải thích:

- $__timeFilter(time) giới hạn query theo khoảng thời gian của alert rule.
- $__dateBin(time) gom timestamp thành các khoảng đều nhau theo cấu hình query interval.
- AVG(temperature_c) làm mượt dao động ngắn.
- sensor_id tạo dimension để Grafana có thể tạo alert instance theo cảm biến.
- time phải có mặt trong kết quả để Grafana diễn giải dữ liệu là time series.

Nếu chỉ cần kiểm tra nhiệt độ cực đại, có thể dùng MAX(temperature_c). Nếu cần phát hiện điều kiện kéo dài, hãy chọn cách tổng hợp và pending period phù hợp thay vì chỉ kiểm tra một điểm đo bất kỳ.

### 6.1. Ví dụ cảnh báo CPU cao

~~~sql
SELECT
    $__dateBin(time) AS time,
    host,
    AVG(usage_system) AS avg_cpu
FROM system_cpu
WHERE $__timeFilter(time)
GROUP BY $__dateBin(time), host
ORDER BY time
~~~

Ví dụ điều kiện: CPU trung bình của host vượt 90% trong thời gian pending 5 phút. Tên bảng và field phụ thuộc cấu hình Telegraf hoặc pipeline ghi dữ liệu thực tế.

### 6.2. Không dùng dashboard template variable trong alert query

Grafana đánh giá alert rule ở backend, không có ngữ cảnh dashboard của người xem. Các template variable như sensor, site hoặc region không được giải quyết trong alert query.

Nếu dashboard dùng biến để chọn thiết bị, hãy tạo alert query riêng với filter cố định hoặc trả nhiều series và dùng tag/column làm dimension của từng alert instance.

## 7. Tạo Grafana-managed alert rule

Trong Grafana:

1. Mở **Alerting → Alert rules**.
2. Chọn **New alert rule**.
3. Đặt tên mô tả rõ đối tượng và điều kiện, ví dụ PlantA_SensorTemperature_High.
4. Chọn InfluxDB datasource.
5. Nhập SQL query đã kiểm tra trong Explore.
6. Chọn output dạng Time series.
7. Thêm expression Reduce để chuyển mỗi series thành một giá trị đánh giá.
8. Thêm điều kiện Threshold, ví dụ avg_temp_c IS ABOVE 80.
9. Đặt evaluation interval, ví dụ 1 phút.
10. Đặt pending period, ví dụ 5 phút.
11. Thêm labels và annotations.
12. Chọn contact point trực tiếp hoặc notification policy.
13. Lưu rule và kiểm tra trạng thái đánh giá.

Ví dụ cấu hình logic:

| Thành phần | Giá trị ví dụ |
| --- | --- |
| Query A | SQL trung bình nhiệt độ theo phút |
| Reduce | Last để lấy bucket gần nhất |
| Condition | A IS ABOVE 80 |
| Evaluation interval | 1m |
| Pending period | 5m |
| Severity label | warning |
| Service label | sensor-platform |
| Site label | plant-a |

Nếu cần cảnh báo ngay khi bất kỳ mẫu đo nào vượt ngưỡng, dùng phép tổng hợp Max hoặc query tương ứng. Nếu cần phát hiện nhiệt độ cao kéo dài, dùng trung bình theo cửa sổ và pending period. Chọn ngữ nghĩa phù hợp với hậu quả của việc cảnh báo muộn hoặc quá nhạy.

## 8. Hiểu trạng thái alert và điều kiện pending

Một cảnh báo có thể chuyển qua các trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> Normal
    Normal --> Pending: Điều kiện vượt ngưỡng
    Pending --> Normal: Điều kiện hết trước pending period
    Pending --> Firing: Điều kiện duy trì đủ lâu
    Firing --> Normal: Giá trị phục hồi
    Normal --> NoData: Không có mẫu dữ liệu
    Firing --> NoData: Mất dữ liệu khi đang cảnh báo
    NoData --> Normal: Dữ liệu trở lại
~~~

Pending period giúp tránh gửi cảnh báo chỉ vì một spike ngắn. Ví dụ cảm biến có một mẫu 82°C trong 10 giây nhưng trung bình nhanh chóng trở lại bình thường; pending 5 phút có thể ngăn một cảnh báo không cần thiết.

Không đặt pending period dài hơn thời gian mà đội vận hành có thể chấp nhận để phát hiện sự cố. Với điều kiện an toàn nghiêm trọng, có thể cần rule tức thời riêng bên cạnh rule xu hướng.

## 9. Phân biệt No Data, Error và giá trị bằng 0

Ba trường hợp này mang ý nghĩa khác nhau:

| Trạng thái | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Giá trị 0 | Có mẫu dữ liệu và phép đo bằng 0 | Công suất thiết bị bằng 0 |
| No Data | Query không trả hàng nào trong khoảng đánh giá | Cảm biến ngừng gửi |
| Error | Query không chạy được hoặc datasource lỗi | Timeout, HTTP 401, proxy không hỗ trợ HTTP/2 |

Không biến No Data thành 0 một cách mặc định. Nếu cảm biến mất kết nối, hiển thị nhiệt độ 0°C có thể che giấu sự cố.

Nên có hai nhóm rule độc lập:

- **Threshold alert:** kiểm tra giá trị đo vượt ngưỡng.
- **Deadman/no-data alert:** kiểm tra cảm biến hoặc host không gửi dữ liệu trong khoảng thời gian mong đợi.

Trong Grafana, cấu hình phần No data and error handling rõ ràng. Với lỗi truy vấn tạm thời, có thể chọn Keep Last State để tránh một lần timeout làm hàng loạt alert giả chuyển trạng thái. Tuy nhiên, cần có giám sát riêng cho datasource/query error; Keep Last State không có nghĩa lỗi được bỏ qua.

### 9.1. Deadman query

Có thể kiểm tra thời điểm cuối cùng một cảm biến gửi dữ liệu:

~~~sql
SELECT
    sensor_id,
    MAX(time) AS last_seen
FROM sensor_readings
GROUP BY sensor_id
~~~

Một thành phần đánh giá bên ngoài có thể so sánh last_seen với thời điểm hiện tại và ngưỡng tuổi dữ liệu. Khi dùng Grafana, có thể tạo rule No Data theo time range thích hợp hoặc thiết kế query trả một series số về độ trễ kể từ lần cuối nhận mẫu. Không dùng một dashboard variable để chọn sensor trong alert rule.

## 10. Chọn threshold, cửa sổ và độ trễ cảnh báo

Ngưỡng cảnh báo cần phản ánh hành vi hệ thống và hậu quả vận hành, không chỉ là một con số tùy ý.

| Cách đánh giá | Khi phù hợp | Rủi ro |
| --- | --- | --- |
| Giá trị hiện tại | Phát hiện tức thời, ví dụ áp suất nguy hiểm | Dễ nhạy với spike |
| Max trong cửa sổ | Không được bỏ sót bất kỳ lần vượt ngưỡng nào | Một outlier có thể kích hoạt |
| Average trong cửa sổ | Theo dõi tình trạng kéo dài | Có thể làm trễ cảnh báo |
| Percentile | Theo dõi latency/tail behavior | Cần đủ mẫu và query phù hợp |
| Tốc độ thay đổi | Phát hiện tăng/giảm đột ngột | Nhạy với timestamp không đều |
| No data | Phát hiện nguồn ngừng gửi | Cần biết chu kỳ gửi mong đợi |

Ví dụ cảm biến gửi mỗi 10 giây:
- Evaluation interval: 1 phút.
- Query window: 5 phút.
- Pending period: 2 phút.
- No-data threshold: 3 phút kể từ mẫu cuối.

Các giá trị này chỉ minh họa. Hãy điều chỉnh theo tần suất ghi, thời gian chịu lỗi và SLA phát hiện của hệ thống. Nếu thiết bị chỉ gửi mỗi 15 phút, ngưỡng no-data 3 phút sẽ tạo cảnh báo giả.

## 11. Contact points và notification policies

Alert rule xác định điều kiện. Contact point xác định nơi nhận thông báo. Notification policy quyết định alert được định tuyến như thế nào.

### 11.1. Contact point

Grafana hỗ trợ các đích thông báo như email, Slack, webhook, PagerDuty hoặc các integration có sẵn trong Grafana theo phiên bản và edition.

Tạo contact point trong **Alerting → Notification configuration → Contact points**. Cấu hình credential và URL đích trong phần bảo mật; không đưa API key vào label hoặc annotation.

Sau khi tạo contact point, dùng chức năng Test để xác nhận đường gửi trước khi gắn vào alert rule.

### 11.2. Notification policy

Dùng labels để định tuyến:

| Label | Ví dụ | Mục đích |
| --- | --- | --- |
| severity | critical, warning, info | Mức độ ưu tiên |
| service | sensor-platform | Nhóm sở hữu |
| site | plant-a | Khu vực vận hành |
| team | industrial-ops | Nhóm nhận thông báo |

Ví dụ:
- severity=critical gửi tới PagerDuty/on-call.
- severity=warning gửi tới Slack của nhóm vận hành.
- site=plant-a định tuyến tới nhóm phụ trách nhà máy A.
- Các alert cùng service và site có thể được gộp thành một notification.

Notification policy có cấu trúc cây và dùng label matcher để định tuyến. Thiết kế nhãn ổn định; không đưa event ID hoặc timestamp riêng của từng mẫu vào label vì điều đó làm mất hiệu quả grouping.

## 12. Giảm alert noise bằng grouping, silence và mute timing

Một hệ thống cảnh báo tốt không chỉ phát hiện sự cố mà còn tránh làm người trực bị quá tải.

- **Grouping:** gộp nhiều alert có cùng service/site/severity thành một thông báo.
- **Group wait:** đợi một khoảng ngắn để gom các alert liên quan trước khi gửi.
- **Repeat interval:** giới hạn tần suất gửi lại khi alert vẫn đang firing.
- **Silence:** tạm dừng thông báo cho một tập alert trong một khoảng thời gian cụ thể.
- **Mute timing:** định nghĩa khung giờ thường xuyên không gửi thông báo, ví dụ ngoài giờ làm việc đối với cảnh báo không khẩn cấp.
- **Inhibition:** chặn alert phụ khi alert gốc đã firing, ví dụ không gửi hàng chục cảnh báo thiết bị con khi cả site mất mạng.

Silence và mute timing chỉ ảnh hưởng việc gửi thông báo; chúng không dừng query hoặc xóa trạng thái đánh giá của alert rule.

Không mute cảnh báo an toàn quan trọng chỉ vì đang bảo trì dashboard. Tạo silence có matcher và thời hạn rõ ràng, có người chịu trách nhiệm và kiểm tra tự động hết hạn.

## 13. Xử lý lỗi truy vấn và timeout

Grafana đánh giá alert định kỳ. Nếu query lỗi do InfluxDB chậm, network hoặc proxy, alert rule có thể chuyển sang Error. Cần phân biệt lỗi datasource với điều kiện dữ liệu thực sự vượt ngưỡng.

Kiểm tra theo thứ tự:

1. Datasource Save & test còn thành công không?
2. SQL query có chạy được trong Explore không?
3. Query có time filter giới hạn dữ liệu không?
4. Kết quả có cột timestamp và cột số không?
5. Proxy có hỗ trợ HTTP/2/gRPC nếu dùng SQL Flight SQL không?
6. Token còn quyền Read database không?
7. Timeout datasource có đủ cho query không?
8. Query có scan quá nhiều bảng hoặc quá nhiều khoảng thời gian không?

Giải pháp thường hiệu quả:
- Giới hạn time range.
- Lọc theo site, host hoặc sensor cần thiết.
- Tăng kích thước bucket thời gian vừa đủ.
- Trả ít cột và ít series.
- Dùng query tổng hợp thay vì trả hàng triệu mẫu raw.
- Tách query dashboard phức tạp khỏi alert query tối giản.

Không tăng timeout vô hạn để che query kém hiệu quả. Query alert nên hoàn tất ổn định trước lần evaluation tiếp theo.

## 14. Dùng Processing Engine trong InfluxDB 3 Core

InfluxDB 3 Core có Processing Engine nhúng Python. Trigger có thể chạy khi dữ liệu được ghi, theo lịch hoặc khi có HTTP request.

| Trigger | Thời điểm chạy | Dùng cho cảnh báo |
| --- | --- | --- |
| table:TABLE_NAME | Khi dữ liệu được ghi vào một bảng cụ thể và xử lý theo WAL trigger | Kiểm tra giá trị đến ngay |
| all_tables | Khi có dữ liệu ghi vào bất kỳ bảng nào | Tích hợp chung; cần lọc bảng sớm |
| every:DURATION | Theo chu kỳ | Kiểm tra cửa sổ 5 phút, deadman hoặc tổng hợp |
| cron:EXPRESSION | Theo lịch cron 6 trường | Báo cáo hoặc kiểm tra theo giờ |
| request:PATH | Khi có HTTP request | Endpoint kiểm tra hoặc thao tác theo yêu cầu |

Processing Engine cần được bật và cấu hình plugin directory theo kiểu cài đặt InfluxDB 3 Core. Docker và DEB/RPM thường bật sẵn với plugin directory mặc định; binary/source build cần cấu hình --plugin-dir hoặc INFLUXDB3_PLUGIN_DIR.

Plugin có thể:
- Query SQL bằng influxdb3_local.query().
- Ghi log bằng info(), warn() hoặc error().
- Ghi dữ liệu dẫn xuất bằng LineBuilder.
- Dùng cache trong bộ nhớ giữa các lần chạy.
- Gọi hệ thống hoặc API bên ngoài nếu môi trường và plugin dependency cho phép.

Processing Engine là nơi chạy code trong tiến trình InfluxDB. Không thực hiện HTTP call chậm hoặc vòng lặp vô hạn trong plugin; không để logic cảnh báo làm nghẽn quá trình ghi dữ liệu. Nếu cần retry mạng phức tạp, escalation và quản lý on-call, chuyển phần gửi thông báo sang service chuyên trách.

## 15. Ví dụ Processing Engine: kiểm tra ngưỡng theo lịch

Ví dụ plugin sau kiểm tra nhiệt độ cực đại của mỗi cảm biến trong 5 phút gần nhất. Plugin chỉ ghi log khi trạng thái chuyển từ bình thường sang vượt ngưỡng hoặc ngược lại.

File temperature_alert.py:

~~~python
def process_scheduled_call(influxdb3_local, schedule_time, args=None):
    args = args or {}
    threshold = float(args.get("threshold_c", "80"))

    rows = influxdb3_local.query("""
        SELECT
            sensor_id,
            MAX(temperature_c) AS max_temp_c
        FROM sensor_readings
        WHERE time >= now() - INTERVAL '5 minutes'
        GROUP BY sensor_id
    """)

    for row in rows:
        sensor_id = str(row.get("sensor_id", "unknown"))
        value = row.get("max_temp_c")

        if value is None:
            continue

        cache_key = f"temperature-alert:{sensor_id}"
        was_firing = bool(
            influxdb3_local.cache.get(cache_key, False)
        )
        is_firing = float(value) > threshold

        if is_firing and not was_firing:
            influxdb3_local.warn(
                "TEMP_HIGH",
                sensor_id,
                "max_temp_c=",
                value,
                "threshold_c=",
                threshold
            )
        elif was_firing and not is_firing:
            influxdb3_local.info(
                "TEMP_RECOVERED",
                sensor_id,
                "max_temp_c=",
                value
            )

        influxdb3_local.cache.put(
            cache_key,
            is_firing,
            ttl=86400
        )
~~~

Tạo trigger chạy mỗi phút:

~~~bash
influxdb3 create trigger \
  --trigger-spec "every:1m" \
  --path "temperature_alert.py" \
  --trigger-arguments threshold_c=80 \
  --database telemetry \
  temperature_alert
~~~

Cần hiểu các giới hạn của ví dụ:

- influxdb3_local.query() trả về danh sách dictionary; cột SQL NULL được biểu diễn bằng None.
- schedule_time được truyền cho plugin dưới dạng datetime không timezone, theo múi giờ cục bộ của server và bị cắt đến giây. Ví dụ này không dùng nó để so sánh timestamp.
- Cache của Processing Engine là cache trong bộ nhớ, bị xóa khi server restart. Nó giúp giảm log lặp trong ví dụ nhưng không phải kho lưu trạng thái incident bền vững.
- Khi cache hết TTL hoặc server khởi động lại, một cảnh báo đang tồn tại có thể được ghi log lại.
- warn() ghi vào system.processing_engine_logs; một log collector hoặc hệ thống giám sát log có thể theo dõi các sự kiện TEMP_HIGH và TEMP_RECOVERED.
- Nếu cần gửi webhook, hãy chuyển event tới một relay có xác thực và retry; không nhúng token production trong source code hoặc trigger arguments.

Với cảnh báo tức thời trên từng lần ghi, có thể dùng table:sensor_readings và process_writes(). Với điều kiện dựa trên cửa sổ nhiều phút hoặc phát hiện không có dữ liệu, scheduled trigger thường dễ diễn giải hơn.

## 16. Dùng HTTP SQL API với một alert evaluator bên ngoài

Một dịch vụ bên ngoài có thể chạy theo lịch, gọi SQL HTTP API của InfluxDB 3 Core, kiểm tra kết quả rồi gửi alert tới webhook, Alertmanager hoặc incident service.

Endpoint SQL:

~~~text
POST http://localhost:8181/api/v3/query_sql
~~~

Ví dụ gọi bằng curl:

~~~bash
curl --request POST "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: application/json" \
  --data-raw '{
    "db": "telemetry",
    "q": "SELECT sensor_id, MAX(temperature_c) AS max_temp_c FROM sensor_readings WHERE time >= now() - INTERVAL '\''5 minutes'\'' GROUP BY sensor_id",
    "format": "jsonl"
  }'
~~~

Trong script shell thực tế, cần kiểm tra cách shell quoting khi tạo JSON; dùng JSON encoder hoặc file payload nếu câu SQL phức tạp. jsonl phù hợp khi kết quả cần stream; json có thể thuận tiện hơn cho một tập kết quả nhỏ.

Dịch vụ đánh giá bên ngoài nên thực hiện các bước:

1. Chạy query theo chu kỳ đã định.
2. Đọc kết quả theo từng sensor_id.
3. So sánh max_temp_c với threshold.
4. Duy trì trạng thái firing/resolved ở một kho bền vững hoặc trong alert engine.
5. Tạo alert có fingerprint ổn định theo rule và sensor.
6. Gửi trạng thái firing hoặc resolved tới webhook/Alertmanager.
7. Retry lỗi mạng có backoff và chống gửi lặp.
8. Ghi log query latency, số series, số alert và lỗi gửi.

Nếu dùng Prometheus Alertmanager, thành phần evaluator vẫn phải tính điều kiện và gửi alert qua API Alertmanager. Alertmanager chịu trách nhiệm routing/grouping/silence; nó không thay thế SQL evaluator.

### 16.1. Khi nào chọn HTTP poller?

Phù hợp khi:
- Đã có service scheduler hoặc workflow engine.
- Muốn tách query load khỏi tiến trình InfluxDB.
- Cần tích hợp hệ thống cảnh báo nội bộ.
- Muốn kiểm soát retry, deduplication và trạng thái incident trong database riêng.
- Cần dùng cùng một alert engine cho nhiều nguồn dữ liệu.

Không poll quá thường xuyên so với độ phân giải dữ liệu. Ví dụ cảm biến ghi mỗi 10 giây thì poll mỗi giây thường không tăng giá trị phát hiện, nhưng lại tạo query load và alert evaluation trùng lặp.

## 17. So sánh ba lựa chọn

| Tiêu chí | Grafana Alerting | Processing Engine | HTTP poller / external evaluator |
| --- | --- | --- | --- |
| Query dữ liệu | SQL/InfluxQL datasource | SQL qua API plugin | SQL HTTP API hoặc client |
| Rule lifecycle | Có trạng thái alert, pending, resolved | Plugin tự quản lý | Evaluator tự quản lý hoặc dùng alert engine khác |
| Notification routing | Contact points và notification policies | Plugin gọi relay hoặc ghi log | Theo hệ thống tích hợp |
| Deduplication | Có alert instance/fingerprint và grouping | Phải tự thiết kế | Phải tự thiết kế hoặc giao cho Alertmanager |
| Vận hành | Grafana server/Cloud | Chạy trong InfluxDB process | Thêm service/scheduler |
| Phù hợp | Dashboard và cảnh báo tập trung | Kiểm tra theo write/schedule gần database | Hệ thống cảnh báo dùng chung hoặc quy trình đặc thù |

Khuyến nghị thực tế:

- Chọn Grafana khi cần cách tạo rule trực quan, contact points, grouping và silence.
- Chọn Processing Engine khi điều kiện gắn chặt với dữ liệu mới ghi hoặc cần lịch kiểm tra đơn giản ngay trong InfluxDB 3 Core.
- Chọn external evaluator khi tổ chức đã có alert platform hoặc cần logic retry/escalation/state bền vững riêng.

Không triển khai đồng thời cả ba cho cùng một điều kiện nếu chưa có mục đích rõ ràng; nhiều evaluator độc lập dễ gửi trùng cảnh báo.

## 18. Thiết kế alert không gây nhiễu

### 18.1. Một alert phải trả lời được câu hỏi vận hành

Một alert tốt nên cho người nhận biết:
- Điều gì đang lỗi?
- Tài nguyên nào bị ảnh hưởng?
- Giá trị hiện tại và threshold là bao nhiêu?
- Bắt đầu từ khi nào?
- Mức độ nghiêm trọng?
- Cần kiểm tra dashboard hoặc runbook nào?

Ví dụ annotation:

~~~text
Summary:
Nhiệt độ vượt ngưỡng tại sensor-17

Description:
Nhiệt độ trung bình hiện tại là 82 °C.
Ngưỡng cảnh báo: 80 °C.
Site: plant-a.
Kiểm tra nguồn làm mát và trạng thái cảm biến.

Runbook:
https://runbooks.example.internal/sensors/high-temperature
~~~

Tên template variable trong notification phụ thuộc cấu hình query và expression của alert rule; kiểm tra preview trước khi bật production. Không đưa API token hoặc thông tin xác thực vào annotation.

### 18.2. Chọn mức severity

| Mức | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| info | Thông tin, chưa cần hành động khẩn cấp | Thiết bị vừa kết nối lại |
| warning | Có xu hướng xấu, cần theo dõi | CPU trung bình vượt 80% trong 5 phút |
| critical | Có nguy cơ ảnh hưởng dịch vụ hoặc an toàn | Nhiệt độ vượt ngưỡng an toàn liên tục |
| resolved | Điều kiện đã phục hồi | Nhiệt độ giảm dưới ngưỡng |

Severity phải dựa trên tác động và thời gian phản ứng cần thiết, không chỉ dựa vào con số tuyệt đối.

### 18.3. Hysteresis và ngưỡng phục hồi

Nếu alert firing khi nhiệt độ trên 80°C và resolved ngay khi xuống dưới 80°C, giá trị dao động quanh 80°C có thể làm trạng thái bật/tắt liên tục.

Có thể dùng hai ngưỡng:
- Firing khi temperature > 80.
- Resolved khi temperature < 77.

Grafana rule hoặc external evaluator cần biểu diễn được logic recovery/hysteresis phù hợp. Với rule chỉ có một threshold, có thể dùng pending period, evaluation interval và keep-firing behavior để giảm flapping; không giả định mọi phiên bản hỗ trợ cùng một tùy chọn.

## 19. Bảo mật và phân quyền

- Tạo token chỉ có quyền Read database cho Grafana datasource.
- Dùng token riêng cho từng môi trường và datasource.
- Bật TLS giữa Grafana và InfluxDB khi đi qua mạng không tin cậy.
- Giới hạn người có quyền chỉnh sửa alert rule và contact point.
- Bảo vệ URL webhook, API key và password trong secret store.
- Không đặt token trong SQL query, label, annotation hoặc dashboard variable.
- Không cho dashboard viewer sửa datasource credentials.
- Nếu dùng Processing Engine, kiểm soát ai được upload plugin và tạo trigger vì plugin có thể thực thi Python trong InfluxDB process.
- Giới hạn outbound network của plugin và external evaluator theo chính sách tổ chức.

Grafana datasource server-side access giúp giữ credential ở phía server. Contact point protected fields cũng cần được quản lý bởi người có quyền phù hợp để tránh việc đổi đích gửi thông báo sang endpoint không đáng tin cậy.

## 20. Kiểm thử và diễn tập cảnh báo

Không chỉ kiểm tra query trả dữ liệu. Hãy kiểm tra toàn bộ đường đi từ điều kiện đến người nhận.

Checklist kiểm thử:

1. Chạy query trong Explore với khoảng thời gian có dữ liệu bình thường.
2. Kiểm tra kết quả khi có mẫu vượt threshold.
3. Kiểm tra kết quả khi không có mẫu dữ liệu.
4. Kiểm tra query timeout và datasource unavailable.
5. Xác nhận Reduce expression trả đúng một số cho mỗi series.
6. Kiểm tra pending period không phát alert quá sớm.
7. Test contact point.
8. Kiểm tra notification policy chọn đúng contact point.
9. Kiểm tra grouping không gộp nhầm hai site khác nhau.
10. Tạo silence có thời hạn và xác nhận hết hạn đúng.
11. Kiểm tra thông báo resolved khi dữ liệu phục hồi.
12. Diễn tập token hết hạn hoặc quyền Read bị thu hồi trong môi trường thử nghiệm.

Dùng database và contact point thử nghiệm. Không cố tình tạo cảnh báo critical trên hệ thống production để kiểm tra email nếu chưa có cửa sổ diễn tập được phê duyệt.

## 21. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Save & test thất bại | URL/port sai, token thiếu quyền, TLS lỗi | Kiểm tra endpoint, quyền Read và certificate |
| SQL query không kết nối qua proxy | Proxy không chuyển tiếp HTTP/2/gRPC | Cấu hình HTTP/2 cho Flight SQL hoặc dùng InfluxQL qua HTTP/1.1 khi phù hợp |
| Query trả dữ liệu nhưng panel không vẽ | Thiếu cột time hoặc output format sai | Trả timestamp và chọn Time series |
| Alert rule không nhận template variable | Alert evaluator không có dashboard context | Tạo alert query riêng với filter cố định |
| Rule báo No Data | Không có mẫu trong time range hoặc sai time filter | Kiểm tra ingest, timestamp và khoảng query |
| Rule báo Error | Query timeout, quyền hoặc datasource lỗi | Chạy lại query trong Explore và xem datasource health |
| Alert firing liên tục | Threshold quá nhạy, pending quá ngắn, grouping sai | Xem lịch sử dữ liệu và điều chỉnh cửa sổ/threshold |
| Alert không gửi thông báo | Contact point/policy không khớp hoặc integration lỗi | Kiểm tra notification preview và delivery history |
| Nhiều alert trùng | Grafana, Processing Engine và poller cùng đánh giá một điều kiện | Chọn một evaluator chính hoặc thống nhất fingerprint |
| Plugin cảnh báo lặp lại sau restart | Cache trong Processing Engine bị xóa khi server restart | Lưu incident state ở nơi bền vững hoặc chấp nhận gửi lại có kiểm soát |
| Alert không phát hiện cảm biến ngừng gửi | Chỉ có threshold rule, chưa có no-data/deadman rule | Thêm rule theo last-seen hoặc No Data |

## 22. Bài thực hành có đáp án

**Bài 1 — Chọn query language.** Một hệ thống đang chạy InfluxDB 3 Core. Nên dùng Flux hay SQL trong Grafana?

**Đáp án:** Dùng SQL hoặc InfluxQL; InfluxDB 3 không hỗ trợ Flux. Với triển khai mới, SQL là lựa chọn được khuyến nghị.

**Bài 2 — Kết nối Grafana.** Datasource SQL kết nối InfluxDB 3 qua proxy nhưng query lỗi gRPC. Kiểm tra gì trước?

**Đáp án:** Kiểm tra proxy/load balancer có hỗ trợ HTTP/2 cho Flight SQL hay không.

**Bài 3 — Cột thời gian.** Vì sao SQL query cho time-series panel phải trả cột time?

**Đáp án:** Grafana cần timestamp để gắn giá trị số vào trục thời gian và dựng time series frame.

**Bài 4 — Pending period.** Một sensor có một spike 2 giây trên ngưỡng. Pending period 5 phút có tác dụng gì?

**Đáp án:** Điều kiện phải duy trì đủ 5 phút mới firing; spike ngắn sẽ trở về Normal trước khi thông báo.

**Bài 5 — No Data.** Cảm biến ngừng gửi, query không có hàng. Có nên coi giá trị là 0°C không?

**Đáp án:** Không. Đây là No Data; cần rule deadman riêng để phát hiện mất telemetry.

**Bài 6 — Template variable.** Alert rule dùng biến sensor lấy từ dashboard. Vì sao không hoạt động?

**Đáp án:** Alert evaluator chạy ở backend không có dashboard context. Tạo query alert riêng với filter cố định hoặc trả nhiều series theo sensor.

**Bài 7 — Processing Engine.** Muốn kiểm tra nhiệt độ cực đại mỗi 5 phút bằng plugin, nên dùng trigger nào?

**Đáp án:** Scheduled trigger, ví dụ every:1m để query cửa sổ dữ liệu 5 phút; tần suất thực tế phải phù hợp SLA.

**Bài 8 — Contact point.** Contact point và notification policy khác nhau thế nào?

**Đáp án:** Contact point xác định đích gửi; notification policy định tuyến alert tới contact point dựa trên labels, grouping và thời gian gửi.

**Bài 9 — Duplicate notification.** Grafana và external poller cùng đánh giá một threshold. Điều gì có thể xảy ra?

**Đáp án:** Cùng một sự cố có thể tạo hai thông báo. Cần chọn evaluator chính hoặc chia sẻ fingerprint/deduplication strategy.

**Bài 10 — SQL API.** Một poller bên ngoài cần truy vấn InfluxDB 3 Core. Endpoint SQL nào được dùng?

**Đáp án:** POST /api/v3/query_sql hoặc GET; cần truyền database, câu SQL và token trong Authorization header.

## 23. Checklist triển khai production

| Hạng mục | Câu hỏi | Tiêu chí đạt |
| --- | --- | --- |
| Version | Server là InfluxDB 3 Core hay edition khác? | Chọn SQL/InfluxQL đúng phiên bản |
| Grafana | Phiên bản/plugin có hỗ trợ SQL datasource? | Giao diện và feature flag phù hợp |
| Network | Proxy có hỗ trợ HTTP/2 cho Flight SQL? | Save & test và query thành công |
| Authentication | Token có quyền Read database? | Không dùng quyền rộng hơn cần thiết |
| Query | Có time filter và filter dimension? | Query nhanh, giới hạn kết quả |
| Time column | Query có trả timestamp? | Time series frame hợp lệ |
| Reduce | Có một giá trị số cho mỗi alert instance? | Reduce/threshold hoạt động |
| Evaluation | Evaluation interval và pending period phù hợp? | Phát hiện đúng SLA |
| No Data | Có phân biệt No Data với 0? | Deadman alert được thiết kế |
| Error | Có xử lý query timeout/datasource error? | Không phát alert giả hàng loạt |
| Labels | Labels có dimension ổn định? | Routing/grouping chính xác |
| Contact point | Đã test email/webhook/Slack? | Có delivery thành công |
| Notification policy | Có route theo severity/service/site? | Đúng nhóm trực |
| Noise | Có grouping, repeat interval, silence? | Hạn chế thông báo trùng |
| Processing Engine | Có bật plugin engine và kiểm soát plugin? | Trigger chạy đúng, không chặn ingest |
| External poller | Có retry, dedup và state bền vững? | Không gửi lặp không kiểm soát |
| Security | Token, webhook secret được bảo vệ? | Không lộ credential |
| Recovery | Có thông báo resolved và runbook? | Người trực biết cách xử lý |
| Testing | Có diễn tập firing, no-data, error và recovery? | Toàn bộ đường đi được xác minh |

## 24. Tài liệu chính thức để tra cứu

1. [InfluxDB 3 Core — Use Grafana to visualize data](https://docs.influxdata.com/influxdb3/core/visualize-data/grafana/) — cấu hình datasource, SQL/InfluxQL, Grafana version và yêu cầu HTTP/2.
2. [Grafana — Configure the InfluxDB data source](https://grafana.com/docs/grafana/latest/datasources/influxdb/configure/) — phiên bản InfluxDB, query language, database và token.
3. [Grafana — InfluxDB alerting](https://grafana.com/docs/grafana/latest/datasources/influxdb/alerting/) — SQL macros, query examples, alert rule, pending period và xử lý lỗi.
4. [Grafana — Introduction to Grafana Alerting](https://grafana.com/docs/grafana/latest/alerting/fundamentals/) — alert rules, contact points, notification policies, grouping, silences và mute timings.
5. [Grafana — Configure alert rules](https://grafana.com/docs/grafana/latest/alerting/alerting-rules/) — Grafana-managed alert rules và cấu hình rule.
6. [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/) — date_bin, date_trunc và time-window aggregation.
7. [InfluxDB 3 Core — HTTP query API](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v3-api/) — /api/v3/query_sql, GET/POST, database, token và response formats.
8. [InfluxDB 3 Core — Processing Engine and Python plugins](https://docs.influxdata.com/influxdb3/core/plugins/) — write/scheduled/HTTP triggers và ví dụ alerting.
9. [InfluxDB 3 Core — Processing Engine Python API reference](https://docs.influxdata.com/influxdb3/core/plugins/python-api-reference/) — influxdb3_local.query(), log, cache và trigger signatures.
10. [Grafana — Configure contact points](https://grafana.com/docs/grafana/latest/alerting/configure-notifications/manage-contact-points/) — email, Slack, webhook, protected fields và test notification.

> **Nguyên tắc vận hành:** InfluxDB 3 Core cung cấp dữ liệu và khả năng tự động hóa; Grafana hoặc một alert evaluator bên ngoài chịu trách nhiệm đánh giá rule và gửi thông báo. Hãy thiết kế query có time filter, phân biệt No Data với giá trị 0, dùng pending period hợp lý, bảo vệ token và kiểm thử cả firing lẫn recovery trước khi đưa cảnh báo vào trực vận hành.
