# Tạo log-based metric, dashboard và monitor từ truy vấn

Một truy vấn Log Explorer thường bắt đầu từ câu hỏi tức thời: “Dịch vụ đang phát sinh lỗi gì?”. Khi truy vấn đã có ý nghĩa ổn định, ta có thể tái sử dụng nó để theo dõi xu hướng và cảnh báo.

Trong Datadog, ba kết quả có mục đích khác nhau:

- **Log-based metric** biến các log phù hợp khi ingest thành chuỗi số liệu.
- **Dashboard widget** trình bày một góc nhìn để con người theo dõi và điều tra.
- **Monitor** đánh giá điều kiện để phát hiện tình trạng cần hành động.

Bài này hướng dẫn chuyển một truy vấn đã hiểu rõ thành ba thành phần đó. Tình huống thực hành là theo dõi các sự kiện hoàn tất HTTP request của một dịch vụ, đếm phản hồi 5xx và quan sát độ trễ. Mọi cấu hình, ngưỡng và tên metric bên dưới đều là ví dụ cho môi trường lab.

## 1. Chọn kết quả cần tạo trước khi bấm Export

Một truy vấn không tự quyết định nó nên trở thành metric, widget hay monitor.

| Nhu cầu | Kết quả phù hợp | Câu hỏi cần trả lời |
|---|---|---|
| Mở lại bối cảnh điều tra | Saved View | Lọc gì, xem thời gian nào? |
| Theo dõi một góc nhìn từ log còn truy vấn được | Widget có nguồn Logs | Những log nào tạo ra đồ thị? |
| Có chuỗi số liệu từ luồng log mới để theo dõi liên tục | Log-based metric | Đếm hay đo gì, giữ những tag nào? |
| Cảnh báo dựa trên log được index | Log monitor | Có bao nhiêu log hoặc giá trị tổng hợp nào vượt ngưỡng? |
| Cảnh báo dựa trên chuỗi metric đã sinh | Metric monitor | Phép tính trong cửa sổ đánh giá là gì? |

Log Explorer có thể xuất hoặc lưu góc nhìn thành Saved View, dashboard widget, monitor hoặc metric tùy kiểu tổng hợp hiện tại. Các lựa chọn này là những đích khác nhau, không phải các tên gọi tương đương. [Tài liệu Export Logs](https://docs.datadoghq.com/logs/explorer/export/)

Ví dụ, xuất một timeseries của log sang dashboard giúp lưu cách nhìn đó. Nó chưa chứng minh đã có một log-based metric chạy trên luồng ingest. Khi cần metric, phải kiểm tra cấu hình metric và datapoint của chính metric ấy.

## 2. Hiểu hai đường dữ liệu trước khi đối chiếu kết quả

Log-based metric được tính trên luồng log tại ingest, có thể bao gồm log không được giữ trong index. Trong khi đó, log monitor đánh giá indexed logs và hiện chỉ hỗ trợ Standard Tier, không hỗ trợ Flex Tier. [Tài liệu tạo metric từ log](https://docs.datadoghq.com/logs/log_configuration/logs_to_metrics/), [Tài liệu Log Monitor](https://docs.datadoghq.com/monitors/types/log/)

Sơ đồ dưới đây chỉ mô tả quan hệ phân tích, không thể hiện mọi bước của kiến trúc Datadog:

```mermaid
flowchart TD
    A["Log tới Datadog"] --> B["Luồng log với các trường cần dùng"]
    B --> C["Bộ lọc tạo metric khi ingest"]
    C --> D["Log-based metric"]
    D --> E["Widget nguồn Metrics"]
    D --> F["Metric monitor"]
    B --> G["Chính sách index và retention"]
    G --> H["Log có thể truy vấn"]
    H --> I["Widget nguồn Logs"]
    H --> J["Log monitor với dữ liệu được hỗ trợ"]
```

Một log bị loại bởi exclusion filter có thể vẫn đóng góp vào metric được sinh từ log. Bởi vậy, số đếm metric và số đếm trong index không nhất thiết bằng nhau. [Tài liệu Indexes](https://docs.datadoghq.com/logs/log_configuration/indexes/)

Cũng cần hiểu ranh giới của lợi ích này: log-based metric không thể khôi phục sự kiện chưa bao giờ đến được luồng ingest phù hợp, chẳng hạn log đã bị ứng dụng bỏ qua hoặc bị loại trước đó trên đường thu thập.

## 3. Xây dựng hợp đồng sự kiện cho ví dụ

Dịch vụ mẫu là `shop-api`, môi trường `lab`. Ứng dụng ghi một sự kiện hoàn tất cho mỗi HTTP request:

```json
{
  "service": "shop-api",
  "env": "lab",
  "event": {
    "name": "http_request_completed"
  },
  "http": {
    "route": "/checkout",
    "status_code": 500
  },
  "duration_ms": 840,
  "request_id": "lab-r17",
  "message": "HTTP request completed"
}
```

Trong ví dụ, `env` đã được đưa vào tag có thể tìm bằng `env:lab`; `service` là thuộc tính dịch vụ. Các trường còn lại giữ cấu trúc như trên.

Hợp đồng cần thống nhất:

1. Một request tạo đúng một sự kiện `http_request_completed`.
2. HTTP status được ghi bằng số.
3. `duration_ms` là số và mọi nguồn dùng mili giây.
4. `http.route` là mẫu route ổn định, chẳng hạn `/orders/{order_id}`.
5. Request ID dùng để điều tra, không dùng làm chiều metric.
6. Cách xử lý retry được xác định rõ: trong bài, mỗi lần phục vụ HTTP request là một lần đếm.

Nếu một request tạo nhiều log debug và một log hoàn tất, Count của mọi log không phải số request. Điều kiện theo `event.name` giữ cho đơn vị đếm có ý nghĩa.

### Truy vấn nền

```text
env:lab service:shop-api @event.name:http_request_completed
```

### Truy vấn phản hồi 5xx

```text
env:lab service:shop-api @event.name:http_request_completed
@http.status_code:[500 TO 599]
```

Bài dùng “5xx” làm tiêu chí lỗi phía máy chủ. Một hệ thống khác có thể cần theo dõi thêm lỗi nghiệp vụ hoặc lỗi phụ thuộc; khi đó phải thiết kế trường và điều kiện tương ứng, không chỉ thay tên biểu đồ.

## 4. Kiểm tra truy vấn có thể dùng tại ingest

Trước khi tạo metric, đọc một vài log phù hợp và kiểm tra từng trường. Một truy vấn thấy kết quả trong Log Explorer chưa bảo đảm bộ lọc metric sẽ nhận đúng luồng sự kiện mới.

Full-text search với cú pháp `*:...` không dùng được trong bộ lọc log-based metric. Tìm theo trường cụ thể giúp diễn đạt điều kiện rõ hơn. [Tài liệu Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/#full-text-search)

Ví dụ chuyển từ tìm kiếm điều tra sang điều kiện bền vững:

| Truy vấn điều tra | Thiết kế nên cân nhắc cho metric |
|---|---|
| `*:checkout_failed` | Một trường sự kiện đã được chuẩn hóa, ví dụ `@event.name:checkout_failed` |
| Tìm một request ID cụ thể | Lọc loại sự kiện chung, giữ ID để điều tra log |
| Chọn riêng một index | Lọc theo thuộc tính hoặc tag của luồng log |
| Tìm mọi message chứa “error” | Chọn định nghĩa lỗi rõ ràng, như HTTP 5xx |

Các cách viết này không tự tương đương về tập kết quả. Trước khi chuyển, xác nhận trường mới thực sự tồn tại và mô tả đúng sự kiện cần đo.

Theo tài liệu hiện tại, quá trình tạo metric chỉ xét log ingest có timestamp trong 20 phút gần nhất; bộ lọc không nên chứa index. Hãy kiểm tra bằng log mới với timestamp đúng, rồi xác nhận datapoint trong Metrics Explorer. [Tài liệu tạo metric từ log](https://docs.datadoghq.com/logs/log_configuration/logs_to_metrics/#add-a-new-log-based-metric)

Do metric được tạo khi ingest, không coi thao tác tạo mới là một yêu cầu tính lại mọi log lịch sử đang xem. Khi đánh giá biểu đồ trước và sau thời điểm tạo, đánh dấu rõ mốc bắt đầu quan sát của metric.

## 5. Thiết kế bộ metric tối thiểu

Bộ metric thực hành gồm:

| Metric mẫu | Bộ lọc | Kiểu dữ liệu | Mục đích |
|---|---|---|---|
| `lab.shop.http.completed` | Truy vấn nền | Count | Đếm sự kiện hoàn tất |
| `lab.shop.http.server_error` | Truy vấn 5xx | Count | Đếm sự kiện hoàn tất có 5xx |
| `lab.shop.http.duration_ms` | Truy vấn nền | Distribution trên `duration_ms` | Phân tích độ trễ |

API tạo log-based metric phân biệt hai kiểu `count` và `distribution`; distribution chỉ định đường dẫn đến giá trị số cần đo. [Tài liệu API Create a log-based metric](https://docs.datadoghq.com/api/latest/logs-metrics/create-a-log-based-metric/)

Tên ở đây do người học lựa chọn cho lab, không phải metric mặc định Datadog tự cung cấp. Khi triển khai thật, dùng quy ước tên của tổ chức và ghi mô tả về đơn vị, loại sự kiện, phạm vi.

### Chọn tag theo câu hỏi vận hành

Giữ ba chiều ban đầu:

```text
env
service
http.route
```

Những câu hỏi có thể trả lời:

- Môi trường nào đang gặp vấn đề?
- Dịch vụ nào chịu ảnh hưởng?
- Route nào có thay đổi rõ nhất?

Không thêm `request_id`, `session_id`, timestamp hoặc đường dẫn chứa ID chỉ vì chúng đã có trong log.

Metric sinh từ log không tự nhận toàn bộ tag của log; cần thêm các chiều cần giữ trong cấu hình group by. Với cách đặt mặc định, tên tag metric lấy từ tên trường hoặc tag gốc, bỏ tiền tố `@` của thuộc tính. [Tài liệu tạo metric từ log](https://docs.datadoghq.com/logs/log_configuration/logs_to_metrics/#add-a-new-log-based-metric)

Ví dụ:

| Chiều chọn từ log | Tag metric dự kiến |
|---|---|
| `env` | `env` |
| `service` | `service` |
| `@http.route` | `http.route` |

Sau khi có dữ liệu, kiểm tra tag thực tế trong Metrics Explorer. Không thêm một bộ lọc metric theo tag chưa được sinh rồi kết luận metric không hoạt động.

## 6. Tạo metric Count đầu tiên

Có thể bắt đầu ở trang Generate Metrics hoặc từ lựa chọn tạo metric trong Export của Log Explorer. [Tài liệu tạo metric từ log](https://docs.datadoghq.com/logs/log_configuration/logs_to_metrics/#generate-a-log-based-metric)

Một quy trình thực hành:

1. Mở truy vấn nền và kiểm tra vài bản ghi.
2. Chọn tạo metric mới.
3. Đặt bộ lọc là truy vấn nền, không mang điều kiện index sang.
4. Chọn đếm tất cả log phù hợp, thay vì chọn một thuộc tính để đo.
5. Đặt tên `lab.shop.http.completed`.
6. Chọn các chiều `env`, `service`, `@http.route`.
7. Kiểm tra lại phạm vi lab và lưu cấu hình.
8. Cho ứng dụng thử nghiệm tạo một số sự kiện mới.
9. Mở Metrics Explorer và tìm metric vừa tạo.

Nếu công cụ hoặc tài khoản không cho phép lưu, kiểm tra quyền tương ứng. API tạo metric yêu cầu quyền `logs_generate_metrics`; không nên xử lý thiếu quyền bằng cách chuyển cấu hình sang tài khoản khác mà chưa rõ phạm vi quản lý. [Tài liệu API Create a log-based metric](https://docs.datadoghq.com/api/latest/logs-metrics/create-a-log-based-metric/)

Sau khi có datapoint, lần lượt kiểm tra:

- Metric có đúng loại dữ liệu mong đợi không?
- Có tag `env:lab` và `service:shop-api` không?
- Route có giữ dạng ổn định không?
- Mốc thời gian có gần lúc phát sinh thử nghiệm không?
- Phép hiển thị đang là số đếm hay tốc độ?

Một truy vấn metric minh họa:

```text
sum:lab.shop.http.completed{env:lab,service:shop-api}.as_count()
```

Để chia theo route:

```text
sum:lab.shop.http.completed{env:lab,service:shop-api} by {http.route}.as_count()
```

Đây là cú pháp truy vấn Metrics, khác truy vấn Log Explorer. Không đặt `@http.status_code:[500 TO 599]` vào phần tag filter của metric rồi mong hệ thống tự tìm lại log.

## 7. Tạo metric 5xx và metric độ trễ

### Count của phản hồi 5xx

Tạo `lab.shop.http.server_error` giống metric Count đầu tiên, nhưng thêm điều kiện HTTP 5xx vào bộ lọc.

Giữ cùng bộ tag để dễ đối chiếu:

```text
env, service, http.route
```

Tử số và mẫu số của tỷ lệ sau này phải cùng định nghĩa sự kiện, cùng nhóm và cùng phạm vi. Không dùng một metric đếm mọi request của nhiều dịch vụ làm mẫu số cho một metric chỉ đếm lỗi của một route, trừ khi đó đúng là câu hỏi muốn đo.

### Distribution của duration

Với `lab.shop.http.duration_ms`:

```text
Filter: truy vấn nền
Value: @duration_ms
Type: Distribution
Group by: env, service, @http.route
Unit thực tế của giá trị: millisecond
```

Distribution hỗ trợ thống kê phân bố và percentile khi được bật, giúp quan sát đuôi độ trễ thay vì chỉ xem average. [Tài liệu Distributions](https://docs.datadoghq.com/metrics/distributions/)

Ví dụ truy vấn p95, sau khi khả năng percentile đã được cấu hình:

```text
p95:lab.shop.http.duration_ms{env:lab,service:shop-api} by {http.route}
```

Đối chiếu đơn vị trước khi đặt ngưỡng. Nếu giá trị gửi vào là 840 ms nhưng biểu đồ hoặc monitor được hiểu như 840 giây, hệ thống có thể hiển thị và cảnh báo sai dù số liệu gốc chưa đổi.

Không cần bật mọi percentile ngay khi tạo. Bắt đầu từ câu hỏi cần trả lời, chẳng hạn p95 có giúp phát hiện đuôi độ trễ mà average đang che khuất hay không.

## 8. Tạo dashboard theo hai nguồn dữ liệu

### Widget trực tiếp từ log

Từ góc nhìn Log Explorer đã kiểm tra, dùng Export để thêm widget vào dashboard phù hợp. Mở lại widget sau khi lưu để xác nhận nguồn dữ liệu vẫn là Logs và các điều kiện đã được giữ đúng. [Tài liệu Export Logs](https://docs.datadoghq.com/logs/explorer/export/)

Widget này hữu ích cho việc xem nhóm log cần điều tra. Nó tiếp tục phụ thuộc phạm vi log có thể truy vấn, retention và cách chọn dữ liệu.

Đặt tên rõ:

> “5xx của shop-api — log hoàn tất được index, theo route”.

### Widget từ log-based metric

Trong dashboard, tạo widget nguồn Metrics và chọn metric đã sinh. Trình chỉnh sửa cho phép chọn metric, filter, phép tổng hợp và hình thức hiển thị. [Tài liệu Dashboard Querying](https://docs.datadoghq.com/dashboards/querying/)

Một dashboard lab nhỏ có thể gồm:

| Widget | Nguồn | Nội dung |
|---|---|---|
| Số hoàn tất theo route | Metrics | `lab.shop.http.completed` |
| Số 5xx theo route | Metrics | `lab.shop.http.server_error` |
| Tỷ lệ 5xx | Metrics | Công thức từ hai Count cùng phạm vi |
| p95 duration | Metrics | `lab.shop.http.duration_ms` |
| Log 5xx để đọc chi tiết | Logs | Truy vấn 5xx |

Cách bố trí này kết nối xu hướng với bằng chứng: metric giúp nhận ra thời điểm và nhóm bất thường, danh sách log giúp đọc nguyên nhân cụ thể trong phần dữ liệu còn được giữ.

### Thiết kế tỷ lệ 5xx

Trong trình soạn thảo widget:

```text
a = Count của lab.shop.http.server_error
b = Count của lab.shop.http.completed

Formula = 100 * a / b
```

Cả hai truy vấn cần cùng filter và cùng cách chia nhóm. Nếu đang xem từng route, hai bên đều phải giữ chiều route tương ứng.

Cần đọc rõ ý nghĩa theo thời gian. Một đường tỷ lệ của từng bucket khác với một con số tỷ lệ của toàn cửa sổ. Để tính tỷ lệ toàn cửa sổ theo số sự kiện:

```text
100 × tổng số 5xx trong cửa sổ
    / tổng số hoàn tất trong cửa sổ
```

Không lấy trung bình đơn giản các tỷ lệ khi số request trong từng bucket khác nhau.

Ví dụ:

```text
Phút A: 1 lỗi / 2 request = 50%
Phút B: 9 lỗi / 98 request ≈ 9,18%

Trung bình hai tỷ lệ ≈ 29,59%
Tỷ lệ toàn hai phút = 10 / 100 = 10%
```

Một dashboard đúng cần giúp người xem phân biệt hai phép tính này bằng nhãn và cấu hình, không chỉ bằng màu sắc.

## 9. Tạo log monitor trực tiếp từ truy vấn

Log monitor phù hợp khi điều kiện cảnh báo dựa trên tập log được index và được monitor hỗ trợ.

Ví dụ:

> Cảnh báo khi có hơn 20 sự kiện hoàn tất HTTP 5xx của shop-api trong 5 phút.

Thiết kế ban đầu:

```text
Monitor type: Logs
Query: truy vấn 5xx của lab
Compute: Count
Evaluation window: 5 phút
Critical: above 20
Grouping: chưa chia nhóm
```

Có thể bắt đầu từ Export của Log Explorer hoặc mục tạo Logs monitor. Sau khi mở trình tạo monitor, kiểm tra lại query, phép tính và nguồn dữ liệu thay vì chỉ dựa vào hình xem trước.

Ví dụ năm phút có số lỗi:

```text
2, 3, 2, 4, 14
```

Tổng là 25. Điều kiện “hơn 20 trong 5 phút” cần đánh giá tổng số sự kiện phù hợp trong cửa sổ đó, không phải kiểm tra mỗi phút riêng có hơn 20 hay không.

Ngưỡng 20 chỉ dùng cho bài tập. Khi áp dụng thật, cân nhắc mức ảnh hưởng, lưu lượng, khả năng phản ứng của đội trực và mức biến động bình thường.

### Simple alert hay multi alert?

- Simple alert phù hợp khi cần một trạng thái cho tổng thể phạm vi.
- Multi alert phù hợp khi mỗi nhóm, chẳng hạn từng route, cần trạng thái riêng.

Nhóm cảnh báo càng chi tiết càng cần quản lý số nhóm và người nhận. Đừng chia theo request ID để nhận một cảnh báo cho từng sự kiện.

Log monitor có giới hạn các nhóm được xét; các giá trị đứng đầu được chọn theo chiều chia nhóm. Vì vậy, không coi monitor nhiều chiều như phép kiểm tra không giới hạn cho mọi tổ hợp có thể xuất hiện. [Tài liệu Log Monitor](https://docs.datadoghq.com/monitors/types/log/)

### Không có log cần được cấu hình rõ

Với Count, thiếu dữ liệu có thể được đánh giá như 0 theo hành vi mặc định của log monitor. Có tùy chọn thay đổi sang hiển thị NO DATA và thông báo. [Tài liệu Log Monitor](https://docs.datadoghq.com/monitors/types/log/#no-data-and-below-alerts)

“Không thấy log lỗi” có thể là ứng dụng khỏe, cũng có thể là nguồn log đã ngừng gửi. Một monitor đếm lỗi đơn thuần không tự phân biệt được hai tình huống này.

Nếu cần giám sát hoạt động thu thập, thiết kế tín hiệu riêng cho sự có mặt của dữ liệu hoặc tình trạng dịch vụ. Với hệ thống ít lưu lượng, xác định rõ lúc nào việc không có request là bình thường trước khi dùng điều kiện “dưới 1”.

## 10. Tạo metric monitor trên metric đã sinh

Metric monitor dùng chuỗi metric làm đầu vào. Một ví dụ đếm 5xx:

```text
sum(last_5m):sum:lab.shop.http.server_error{env:lab,service:shop-api}.as_count() > 20
```

Ý nghĩa mong muốn:

- Lấy metric 5xx của lab và shop-api.
- Cộng qua các chuỗi phù hợp.
- Diễn giải dưới dạng số đếm.
- Cộng trong cửa sổ 5 phút.
- So sánh với 20.

Trong giao diện tạo Metric monitor, chọn phép tính và điều kiện tương ứng rồi kiểm tra truy vấn hệ thống tạo ra. Metric monitor cho phép đánh giá ngưỡng trong một khoảng thời gian với phép tổng hợp phù hợp. [Tài liệu Metric Monitor](https://docs.datadoghq.com/monitors/types/metric/)

### Tỷ lệ trên cả cửa sổ

Để phát hiện tỷ lệ 5xx trên 5%, thiết kế công thức từ hai Count. Dạng minh họa:

```text
sum(last_5m):
  sum:lab.shop.http.server_error{env:lab,service:shop-api}.as_count()
  /
  sum:lab.shop.http.completed{env:lab,service:shop-api}.as_count()
> 0.05
```

Các dòng xuống hàng nhằm trình bày. Khi nhập, dùng định dạng mà trình soạn thảo hỗ trợ.

Trong monitor có phép chia và `.as_count()`, thứ tự đánh giá có thể tổng hợp theo thời gian trước khi thực hiện phép chia. Đây là điểm quan trọng khi mục tiêu là tỷ lệ giữa tổng số lỗi và tổng số request trong cửa sổ. [Hướng dẫn as_count trong monitor](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/)

Ngưỡng `0.05` là tỷ lệ 5%. Nếu nhân công thức với 100 thì ngưỡng tương ứng là 5. Không dùng công thức trả phần trăm với ngưỡng dành cho tỷ lệ thập phân.

Tử số bằng 0, tử số không có datapoint và mẫu số bằng 0 là các tình huống khác nhau. Hãy kiểm tra hành vi dữ liệu thưa thực tế; không mặc định rằng metric Count sẽ luôn tự tạo một datapoint 0 cho mọi nhóm.

### Tránh cảnh báo tỷ lệ từ mẫu quá nhỏ

Một lỗi trên một request là 100%, nhưng cách phản ứng có thể khác 1000 lỗi trên 1000 request.

Cần thiết kế điều kiện lưu lượng tối thiểu hoặc một monitor bổ sung khi phù hợp. Mô tả rõ chính sách, ví dụ:

```text
Tỷ lệ 5xx cao hơn 5%
và có đủ số request trong cửa sổ để đánh giá
```

Đây là yêu cầu thiết kế, không phải lời khẳng định mọi trình soạn thảo monitor tự thêm điều kiện đó. Chọn cách hiện thực phù hợp với khả năng monitor của tài khoản và kiểm tra kết quả đánh giá trước khi vận hành.

## 11. Kiểm chứng từ sự kiện thử đến trạng thái monitor

Dùng một tập thử nhỏ và có thể đếm được. Giả sử sau khi metric đã bắt đầu hoạt động, ứng dụng lab tạo trong năm phút:

| Phút | Hoàn tất | 5xx |
|---|---:|---:|
| 1 | 100 | 2 |
| 2 | 100 | 3 |
| 3 | 100 | 2 |
| 4 | 100 | 4 |
| 5 | 100 | 14 |
| Tổng | 500 | 25 |

Giả định mọi sự kiện cần đo đều tới Datadog và phù hợp bộ lọc.

Kết quả mong muốn theo logic bài tập:

```text
Tổng hoàn tất: 500
Tổng 5xx: 25
Tỷ lệ toàn cửa sổ: 25 / 500 = 5%

Count monitor: >20 → vượt ngưỡng
Ratio monitor: >5% → bằng ngưỡng, chưa vượt
Ratio monitor: >=5% → đạt điều kiện
```

Sự khác biệt giữa `>` và `>=` có thể thay đổi trạng thái ngay cả khi phép tính đúng.

Các bước xác nhận:

1. Kiểm tra thời điểm phát sinh và ingest của log thử.
2. Xem datapoint metric từ sau khi cấu hình được lưu.
3. Dùng cùng phạm vi và cửa sổ để đối chiếu số đếm.
4. Kiểm tra tag của từng nhóm.
5. Quan sát phần dữ liệu nguồn và phần giá trị đã đánh giá của monitor.
6. Xác nhận trạng thái khi vượt ngưỡng, hồi phục và khi không còn dữ liệu.
7. Thực hiện thông báo thử vào đích thử nghiệm phù hợp với quy trình của tổ chức.

Monitor preview có thể hiển thị cả dữ liệu nguồn và dữ liệu đã được đánh giá theo cấu hình. Dùng nó để phát hiện sai điều kiện trước khi lưu hoặc thay đổi vận hành. [Tài liệu Configure Monitors](https://docs.datadoghq.com/monitors/configuration/#preview-graphs)

Không coi đồ thị có đường đi lên là đủ. Cần kiểm tra con số mà monitor thực sự đem so sánh với ngưỡng và thời điểm nó làm việc đó.

### Vì sao số đếm log có thể nhỏ hơn metric?

Giả sử index giữ toàn bộ 25 lỗi nhưng chỉ giữ 95 trong 475 sự kiện thành công:

```text
Indexed logs: 25 + 95 = 120
Log-based completed metric: 500 sự kiện
Log-based error metric: 25 sự kiện
```

Tỷ lệ trong tập log được index là:

```text
25 / 120 ≈ 20,83%
```

Tỷ lệ từ hai metric của toàn luồng quan sát là:

```text
25 / 500 = 5%
```

Hai kết quả khác nhau do tập đầu vào. Một dashboard đặt chúng cạnh nhau phải ghi rõ ý nghĩa. Việc log-based metric dùng luồng ingest giúp tránh sai lệch do exclusion tại index, nhưng vẫn cần xác nhận độ đầy đủ của chính luồng đó.

## 12. Viết thông báo để người trực có thể hành động

Một monitor có ngưỡng đúng nhưng thiếu ngữ cảnh vẫn làm chậm xử lý.

Mẫu nội dung thông báo cho lab:

```text
Tiêu đề:
Shop API có nhiều phản hồi HTTP 5xx

Phạm vi:
Môi trường lab, dịch vụ shop-api

Điều kiện:
Hơn 20 sự kiện http_request_completed có HTTP 5xx trong 5 phút

Cần kiểm tra:
1. Mở dashboard của dịch vụ và xác định route tăng mạnh.
2. Mở truy vấn 5xx trong cùng cửa sổ thời gian.
3. Đọc nhóm lỗi nổi bật và đối chiếu trace nếu có.
4. Kiểm tra sự kiện triển khai hoặc thay đổi cấu hình liên quan.

Giới hạn:
Monitor này đo số sự kiện theo định nghĩa đã ghi,
không tự xác nhận nguyên nhân gốc hoặc tính đầy đủ của mọi request.
```

Khi triển khai thật, thay phạm vi lab, thêm liên kết dashboard, truy vấn điều tra, runbook và người sở hữu phù hợp. Ghi rõ người trực cần xác nhận gì trước khi chọn hành động khắc phục.

Các biến, điều kiện theo trạng thái và tuyến thông báo phải được kiểm tra trong giao diện monitor. Không sao chép một mẫu có tên nhóm hoặc biến chưa tồn tại rồi giả định thông báo sẽ có đủ thông tin.

Nếu cần nhắc lại cảnh báo, đặt tần suất gắn với nhu cầu vận hành. Một monitor chưa có người chịu trách nhiệm hoặc chưa có bước xử lý cụ thể thường chưa đủ sẵn sàng để đánh thức người trực.

## 13. Kiểm soát tag và chi phí trước khi mở rộng

Log-based metrics được tính là custom metrics. Chính sách tính phí cụ thể phụ thuộc hợp đồng và mô hình pricing của tổ chức; không thể suy ra hóa đơn chỉ từ số tên metric. [Tài liệu tạo metric từ log](https://docs.datadoghq.com/logs/log_configuration/logs_to_metrics/), [Tài liệu Custom Metrics Billing](https://docs.datadoghq.com/account_management/billing/custom_metrics/)

Một ước lượng tổ hợp để cân nhắc thiết kế:

```text
2 môi trường × 4 dịch vụ × 30 route = 240 tổ hợp tiềm năng
```

Không phải mọi tổ hợp đều phát sinh, và số này chưa phải dự báo hóa đơn. Nó giúp nhận ra tác động khi thêm một chiều mới.

Nếu thêm request ID với giá trị khác nhau gần như mỗi sự kiện, số tổ hợp sẽ tăng theo lượng request thay vì theo cấu trúc dịch vụ. Điều đó ít giúp các câu hỏi tổng quan đã đặt ra.

Một cách rà soát thiết kế:

| Chiều | Câu hỏi vận hành | Quyết định mẫu |
|---|---|---|
| env | Phân biệt lab với production | Giữ |
| service | Chọn dịch vụ bị ảnh hưởng | Giữ |
| route chuẩn hóa | Tìm endpoint có vấn đề | Giữ |
| version | So sánh thay đổi phiên bản | Chỉ thêm khi cần và có quản lý |
| request_id | Đọc một request cụ thể | Giữ ở log, không đưa vào metric này |
| timestamp từng sự kiện | Không giúp chia nhóm ổn định | Không dùng làm tag |
| URL chứa ID | Quá chi tiết cho câu hỏi hiện tại | Chuẩn hóa thành route |

Với distribution, cân nhắc cả nhu cầu percentile. Kiểm tra mức sử dụng thực tế sau một thời gian chạy, thay vì chỉ đánh giá số lượng cấu hình vừa tạo.

Cũng tránh tạo nhiều metric trùng nghĩa cho cùng một câu hỏi. Hai đội có thể dùng chung một định nghĩa đã được quản lý tốt, còn dashboard và monitor thể hiện phạm vi họ cần.

## 14. Xử lý các lỗi thường gặp

| Hiện tượng | Khả năng cần kiểm tra | Hướng xác minh |
|---|---|---|
| Explorer có log nhưng metric trống | Đang xem log cũ, filter không phù hợp ingest, timestamp không đạt điều kiện | Tạo sự kiện mới đúng thời gian và kiểm tra từng điều kiện |
| Metric có dữ liệu nhưng lọc theo service lại trống | Chưa giữ service làm tag | Xem tag thực tế của metric |
| Tổng metric lớn hơn tổng log | Exclusion, phạm vi index hoặc thời gian đối chiếu khác | So sánh tập dữ liệu trước khi sửa phép tính |
| Metric đếm nhiều hơn số request | Nhiều log phù hợp cho một request, retry hoặc gửi trùng | Kiểm tra hợp đồng event và request ID mẫu |
| Duration cao gấp 1000 | Nhầm đơn vị hoặc nguồn dữ liệu dùng đơn vị khác nhau | Đối chiếu giá trị số trong log và đơn vị dự kiến |
| Dashboard có vẻ vượt ngưỡng nhưng monitor chưa alert | Khác cửa sổ, phép tổng hợp, delay hoặc điều kiện ngưỡng | Xem Evaluated Data và query của monitor |
| Monitor không báo khi log ngừng gửi | Chính sách thiếu dữ liệu chưa phù hợp | Kiểm tra cấu hình và tín hiệu giám sát thu thập |
| Không thấy một route trong kết quả nhóm | Giới hạn nhóm, tag thiếu hoặc filter sai | Lọc trực tiếp route và kiểm tra trường/tag |
| Tỷ lệ quá cao dù lỗi ít | Mẫu số thiếu dữ liệu, sai phạm vi hoặc lưu lượng quá thấp | Xem cả tử số, mẫu số và số mẫu |
| Sau khi đổi filter, xu hướng nhảy bậc | Định nghĩa metric đã đổi | Đối chiếu thời điểm thay đổi cấu hình |

Không sửa đồng thời filter, tag, đơn vị và ngưỡng khi chưa rõ nguyên nhân. Thay đổi từng giả thuyết có thể quan sát để biết điều gì tạo ra kết quả mới.

## 15. Quản lý thay đổi và bài tập

Một metric có tên cố định nên có ý nghĩa ổn định. Nếu thay định nghĩa lỗi từ HTTP 5xx sang mọi `status:error`, chuỗi trước và sau thay đổi không còn mô tả cùng tập sự kiện.

Khi điều chỉnh, ghi lại:

```text
Tên metric hoặc monitor
Người sở hữu
Định nghĩa sự kiện và đơn vị
Filter
Các tag được giữ
Thời điểm bắt đầu hoặc thay đổi
Ngưỡng và cửa sổ monitor
Dashboard và runbook liên quan
Giả định về độ đầy đủ của dữ liệu
```

Nếu cần đổi loại metric hoặc tên, tạo cấu hình mới thay vì giả định đó là thao tác chỉnh sửa tại chỗ. Kiểm tra tham chiếu ở dashboard và monitor trước khi ngừng dùng định nghĩa cũ. [Tài liệu tạo metric từ log](https://docs.datadoghq.com/logs/log_configuration/logs_to_metrics/#update-a-log-based-metric)

### Bài tập thực hành

Thiết kế một bộ theo dõi cho `shop-api` trong lab gồm:

1. Count của sự kiện hoàn tất.
2. Count của phản hồi 5xx.
3. Distribution của duration theo mili giây.
4. Dashboard có số hoàn tất, số lỗi, tỷ lệ và p95.
5. Một log monitor đếm 5xx.
6. Một metric monitor đếm 5xx từ metric đã sinh.
7. Mô tả cách kiểm chứng hai monitor khi index loại bớt log thành công.

Sản phẩm bài tập cần có truy vấn, bộ tag, nguồn của từng widget, điều kiện đánh giá và kết quả mong muốn của tập thử. Không chỉ nộp ảnh dashboard.

### Câu hỏi tự kiểm tra

1. Xuất widget từ Log Explorer có tự tạo log-based metric không?
2. Vì sao không mang điều kiện index vào bộ lọc metric tại ingest?
3. Điều gì xảy ra khi chỉ kiểm tra metric mới bằng các log lịch sử?
4. Tại sao tag có trong log chưa chắc có trong metric?
5. Vì sao request ID thích hợp để điều tra nhưng không phù hợp với bộ tag trong ví dụ?
6. Khi nào nên chọn log monitor, khi nào nên chọn metric monitor?
7. Phép tính tỷ lệ trên toàn cửa sổ khác trung bình các tỷ lệ từng phút ra sao?
8. Số 0 và không có datapoint có thể dẫn đến quyết định cảnh báo khác nhau thế nào?
9. Làm sao biết monitor đang đánh giá cùng câu hỏi với dashboard?
10. Khi metric và log count lệch nhau, bạn sẽ kiểm tra tập dữ liệu và thời gian trước như thế nào?

Bạn đã nắm được quy trình khi có thể đi từ một sự kiện được định nghĩa rõ, tạo các góc nhìn và cảnh báo tương ứng, rồi giải thích nguồn dữ liệu, đơn vị, tag và điều kiện đánh giá của từng kết quả.