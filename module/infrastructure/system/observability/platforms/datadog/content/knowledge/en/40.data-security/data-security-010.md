# Audit Trail và kiểm tra thay đổi cấu hình

Một monitor của `checkout-api` ngừng cảnh báo dù tỷ lệ lỗi vẫn cao. Trước khi đổi ngưỡng, nhóm vận hành cần biết monitor có bị sửa không, giá trị nào đã đổi, danh tính nào thực hiện và thay đổi có trùng với thời điểm mất cảnh báo hay không. Audit Trail cung cấp bằng chứng về hoạt động trên Datadog để bắt đầu trả lời những câu hỏi đó.

Bài học hướng dẫn kiểm tra thay đổi cấu hình bằng Audit Trail, từ chọn phạm vi tìm kiếm, đọc event và diff đến đối chiếu với metrics, logs, traces và lịch triển khai. Các ID, thời điểm và JSON bên dưới là ví dụ giả lập; chúng không mô tả sự cố hoặc tài khoản thực tế.

## 1. Audit Trail trả lời phần nào của cuộc điều tra?

Datadog Audit Trail ghi nhận hoạt động sử dụng Datadog trong organization, gồm request events cho API và product-specific events. Nó giúp kiểm tra ai làm gì, khi nào và với tài nguyên nào trong phạm vi sự kiện được sản phẩm cung cấp. [Datadog Audit Trail](https://docs.datadoghq.com/account_management/audit_trail/).

Audit event là một nguồn bằng chứng. Để kết luận thay đổi nào gây ra triệu chứng, cần kết hợp nó với trạng thái cấu hình, kết quả thực thi và tín hiệu vận hành.

| Nguồn bằng chứng | Câu hỏi điển hình |
| --- | --- |
| Audit Trail | Có hoạt động nào trên cấu hình Datadog trong thời gian cần điều tra? |
| Diff và trạng thái tài nguyên | Thuộc tính nào đã đổi và giá trị hiện tại là gì? |
| Metrics, logs, APM traces | Hệ thống và đường quan sát thay đổi ra sao? |
| CI/CD, IaC hoặc hồ sơ thay đổi | Vì sao automation/người dùng dự định tạo thay đổi đó? |
| Kiểm tra sau khắc phục | Hành vi thực tế đã trở lại kỳ vọng chưa? |

Một lần gọi API ghi không tự chứng minh cấu hình đích đã được cập nhật thành công. Một product event về chỉnh monitor cũng không tự chứng minh ứng dụng bắt đầu lỗi vì thay đổi đó. Giữ hai mối liên hệ này riêng để tránh kết luận dựa chỉ vào sự gần nhau về thời gian.

### Không đồng nhất với mọi loại audit log

Audit Trail của Datadog không thay thế audit log của hệ điều hành, Kubernetes, cloud provider hoặc ứng dụng nghiệp vụ. Khi điều tra cấu hình AWS hoặc quyền trong cluster, cần các nguồn bằng chứng tương ứng; chỉ thấy hoạt động ở Datadog chưa mô tả mọi hành động bên ngoài nền tảng.

Tương tự, việc một người mở dashboard không có cùng ý nghĩa với việc họ sửa dashboard. Query phải chọn đúng hành động, không chỉ chọn đúng tên tài nguyên.

## 2. Chuẩn bị phạm vi và quyền trước khi điều tra

Một hồ sơ bắt đầu điều tra nên có organization/site, tài nguyên cần kiểm tra, khoảng thời gian và câu hỏi cần trả lời. Tìm trong sai organization hoặc khoảng thời gian quá ngắn dễ dẫn đến kết luận “không có thay đổi”.

### 2.1. Quyền xem khác với quyền thay cấu hình audit

Datadog có các quyền `audit_logs_read` và `audit_logs_write` cho xem dữ liệu và cấu hình Audit Trail. Người điều tra cần quyền đọc phù hợp; việc bật/tắt hoặc thay cấu hình audit là một trách nhiệm quản lý riêng. [Recommended Secure Configuration](https://docs.datadoghq.com/account_management/guide/secure-configuration/).

Việc thiết lập Audit Trail nằm trong Organization Settings, phần Audit Trail Settings. Người triển khai cần xác nhận trạng thái đã bật cùng cấu hình retention/archiving thực tế. Tài liệu hiện liệt kê các lựa chọn retention 3, 7, 15, 30 hoặc 90 ngày khi bật; không suy từ một tài khoản khác rằng organization đang điều tra có cùng cửa sổ dữ liệu. [Audit Trail setup and configuration](https://docs.datadoghq.com/account_management/audit_trail/#configuration).

Đây là thông tin thiết lập cho người có trách nhiệm, không phải yêu cầu thay retention trong một lần kiểm tra chỉ đọc. Khi cần xem một khoảng thời gian đã hết retention, ghi nhận giới hạn bằng chứng và kiểm tra nơi lưu được cấu hình trước đó.

### 2.2. Chuẩn hóa thời gian và định danh

Ghi rõ múi giờ của triệu chứng, query audit và log triển khai. Ví dụ `2026-11-29T02:00:00Z` tương ứng 09:00 tại UTC+07:00. Một timeline không ghi múi giờ có thể làm hai sự kiện cùng lúc trông như cách nhau nhiều giờ.

Tài nguyên cần có ID ngoài tên hiển thị. Tên monitor có thể được đổi hoặc có hai monitor tên gần giống nhau. ID giúp kiểm tra đúng đối tượng trong event, URL và cấu hình hiện tại.

Mẫu phạm vi giả lập:

```text
Câu hỏi: vì sao monitor kiểm tra tỷ lệ lỗi checkout không cảnh báo?
Organization/site: đã xác nhận trong môi trường điều tra
Tài nguyên: monitor ID 123456789, tên hiển thị đã ghi nhận
Khoảng thời gian ban đầu: 01:30–02:30 UTC ngày 2026-11-29
Triệu chứng: tỷ lệ lỗi cao từ 02:00 UTC, chưa thấy notification kỳ vọng
Người phụ trách: nhóm vận hành checkout và nhóm quản lý Datadog
```

Mẫu này là hồ sơ điều tra, không phải schema một audit event và không phải query có thể dán nguyên vào API.

## 3. Đọc một audit event theo lớp bằng chứng

Không phải event nào cũng có đủ mọi field. Mở event thật, xem attributes và đối chiếu với loại sự kiện trước khi xây bộ lọc chi tiết.

Tài liệu dataset audit mô tả các attributes như `@usr.email`, `@http.method`, `@http.status_code`, `@metadata.api_key.id`, cùng các trường event/asset. HTTP response status thuộc request; `status` của event là thông tin trạng thái audit riêng. [Audit Trail dataset](https://docs.datadoghq.com/ddsql_reference/data_directory/dd/dd.audit.dataset/).

| Lớp đọc | Nội dung cần lấy | Cách dùng trong hồ sơ |
| --- | --- | --- |
| Thời gian | Timestamp của event và múi giờ | Đặt vào timeline chung |
| Tài nguyên | Event name, asset type, ID/tên nếu có | Xác nhận đúng đối tượng |
| Hành động | Created, modified, deleted hoặc hành động khác | Phân biệt thay đổi với truy cập |
| Danh tính | User/actor, credential ID, thông tin delegation nếu có | Tìm người/automation chịu trách nhiệm |
| Request | Method, path, response status nếu có | Phân biệt một request với kết quả của nó |
| Cấu hình | Các giá trị trước/sau hoặc diff được hỗ trợ | Xác định thay đổi có ý nghĩa vận hành |

### 3.1. Danh tính xác thực chưa phải toàn bộ lời giải thích

Nếu một automation dùng service account, event có thể dẫn tới danh tính đó. Cần nối tiếp với lần chạy CI/CD, cấu hình IaC, phiên bản code và hồ sơ thay đổi để biết vì sao automation tạo request.

Một API key ID là định danh để đối chiếu, không phải giá trị secret cần thu thập. Không đưa khóa thật vào query, ảnh chụp hoặc báo cáo điều tra. Không kết luận một cá nhân trực tiếp thao tác chỉ vì credential thuộc phạm vi quản lý của họ.

### 3.2. Hoạt động có agent thực hiện thay người dùng

Với những Datadog AI agents và loại hành động đã hỗ trợ attribution, `@usr.*` mô tả agent thực hiện, còn người ủy quyền nằm trong `@delegator.*`. Query chỉ theo user trực tiếp có thể bỏ sót hoạt động được ủy quyền. Độ bao phủ khác nhau theo agent/action; không xem việc thiếu field delegation là bằng chứng chắc chắn có người tự thao tác. [Track Agentic Usage in Your Organization](https://docs.datadoghq.com/account_management/audit_trail/guides/track_agentic_usage_in_your_organization/).

Ví dụ query theo ID người dùng, thay placeholder bằng ID thực đã xác nhận:

```text
(@usr.id:<USER_ID> OR @delegator.id:<USER_ID>)
```

Không mặc định mọi agent tự xây bên ngoài Datadog đều được phân loại theo cùng mô hình. Với các luồng không có attribution tương ứng, cần kiểm tra credential, client và hệ thống thực hiện ở nguồn.

## 4. Tìm từ loại hành động đến một tài nguyên cụ thể

Bắt đầu với query chọn đúng họ sự kiện trong cửa sổ thời gian liên quan, mở một event rồi dùng facets/attributes để thu hẹp. Đừng thêm ngay nhiều điều kiện phỏng đoán khiến query không trả kết quả.

### 4.1. Kiểm tra thay đổi monitor

```text
@evt.name:Monitor @asset.type:monitor @action:modified
```

Query trên chọn sự kiện sửa monitor. Trong Audit Explorer, dùng Asset ID hoặc Asset Name để chọn monitor đang điều tra, rồi kiểm tra chi tiết event. Tài liệu cũng có các hành động `created`, `deleted` và `resolved`; `resolved` không đồng nghĩa một cấu hình monitor vừa được sửa. [Track Monitor Access and Configuration Changes](https://docs.datadoghq.com/account_management/audit_trail/guides/track_monitor_access_and_configuration_changes/).

Nếu chưa có kết quả, bỏ bớt filter tài nguyên, mở rộng thời gian và xác nhận schema của event trước khi kết luận không có thay đổi. Lưu query cuối cùng cùng time range để người khác tái hiện đúng phép tìm.

### 4.2. Phân biệt với việc đọc monitor

Ví dụ tìm request GET thành công cho monitor ID giả lập:

```text
@http.status_code:200 @http.method:GET @http.url_details.path:/api/v1/monitor/123456789
```

Đây là truy cập đọc endpoint monitor, không phải query thay đổi cấu hình. Hướng dẫn monitor của Datadog dùng cách lọc theo path và HTTP status để xem usage. [View monitor usage in Audit Trail](https://docs.datadoghq.com/account_management/audit_trail/guides/track_monitor_access_and_configuration_changes/#view-monitor-usage-in-audit-trail).

Một dashboard hoặc công cụ kiểm tra có thể đọc monitor nhiều lần. Số request đọc tăng không tự chứng minh có ai sửa ngưỡng. Ngược lại, khi đang tìm các lần thử request ghi bị lỗi, không dùng filter `@http.status_code:200` rồi coi phần bị loại là không tồn tại.

### 4.3. Kiểm tra thay đổi dashboard

```text
@evt.name:Dashboard @asset.type:dashboard @action:modified
```

Chọn Asset ID/tên của dashboard cần điều tra. Mở event và dùng Inspect Changes (Diff) khi có để xem cấu hình đã đổi. Ví dụ, một biểu đồ mất dữ liệu có thể liên quan query hoặc template variable vừa sửa, trong khi đường thu thập vẫn hoạt động. [Track Dashboard Access and Configuration Changes](https://docs.datadoghq.com/account_management/audit_trail/guides/track_dashboard_access_and_configuration_changes/).

Đối chiếu bằng cách giữ cùng service/env và time range khi xem dữ liệu. Nếu vừa đổi query vừa đổi khoảng thời gian quan sát, rất khó biết yếu tố nào làm kết quả khác đi.

## 5. Đọc diff theo ý nghĩa vận hành

Ở sự kiện hỗ trợ Inspect Changes (Diff), so sánh cấu hình trước/sau để xác định thay đổi cụ thể. Với dashboard và monitor, đừng dừng ở thông báo “modified”; cần đọc các thuộc tính liên quan đến triệu chứng. [Inspect dashboard changes](https://docs.datadoghq.com/account_management/audit_trail/guides/track_dashboard_access_and_configuration_changes/).

Các nhóm thuộc tính cần chú ý phụ thuộc tài nguyên:

| Nhóm thay đổi | Câu hỏi kiểm tra |
| --- | --- |
| Query và bộ lọc | Có đổi metric, service/env, phép tổng hợp hoặc cửa sổ thời gian không? |
| Ngưỡng | Giá trị có cùng đơn vị với tín hiệu đang xem không? |
| Grouping | Cảnh báo được tính theo toàn bộ hệ thống hay từng nhóm? |
| Xử lý thiếu dữ liệu | Hành vi khi không có dữ liệu có thay đổi không? |
| Thông báo | Người nhận, routing hoặc renotify có đổi không? |
| Quyền và chia sẻ | Danh tính nào còn xem/sửa tài nguyên được? |

Bảng là gợi ý đọc cấu hình, không khẳng định một loại audit event luôn chứa diff cho tất cả những trường trên. Nếu event không có dữ liệu trước/sau cần thiết, ghi thiếu bằng chứng và đối chiếu với nguồn cấu hình được quản lý.

### 5.1. Ví dụ thay ngưỡng monitor

Hai JSON dưới là trích đoạn cấu hình giả lập để giải thích cách đọc diff, không phải payload đầy đủ để tạo monitor. Trong ví dụ này, `checkout.error_rate` được định nghĩa có giá trị từ 0 đến 1; `0.05` là 5%.

Trước:

```json
{
  "query": "avg(last_5m):avg:checkout.error_rate{service:checkout-api,env:prod} > 0.05",
  "options": {
    "thresholds": { "critical": 0.05 },
    "notify_no_data": true
  }
}
```

Sau:

```json
{
  "query": "avg(last_5m):avg:checkout.error_rate{service:checkout-api,env:prod} > 0.20",
  "options": {
    "thresholds": { "critical": 0.20 },
    "notify_no_data": false
  }
}
```

Có hai thay đổi cần phân tích riêng:

- Ngưỡng từ 5% lên 20%: cùng một tín hiệu 8% có thể vượt ngưỡng cũ nhưng chưa vượt ngưỡng mới.
- `notify_no_data` chuyển sang `false`: liên quan tình huống thiếu dữ liệu; nó không giải thích trực tiếp một cửa sổ đang có đủ dữ liệu nhưng giá trị chưa vượt ngưỡng mới.

Để kết luận về ngưỡng, kiểm tra tín hiệu bằng cùng query, phép tổng hợp, cửa sổ và nhóm của monitor. Một điểm tức thời 8% trên dashboard không tự chứng minh giá trị trung bình năm phút của monitor cũng là 8%.

### 5.2. Diff không phải nút rollback an toàn cho mọi tình huống

Không áp lại toàn bộ cấu hình cũ chỉ vì tìm thấy một diff gần thời điểm sự cố. Có thể có các thay đổi hợp lệ sau đó hoặc tài nguyên do automation quản lý sẽ ghi đè lần sửa tay.

Trước khi sửa, xác nhận mục tiêu khắc phục, trạng thái hiện tại và nguồn cấu hình có thẩm quyền. Sau khi sửa, chạy phép xác minh hành vi, đọc lại cấu hình và kiểm tra automation không đưa giá trị sai trở lại. Một audit event mới chứng minh có thao tác, chưa đủ chứng minh sự cố đã kết thúc.

## 6. Dựng timeline và kiểm tra giả thuyết

Một timeline tốt đặt audit events cùng tín hiệu vận hành, nhưng vẫn ghi rõ loại bằng chứng. Ví dụ giả lập:

| Thời điểm UTC | Bằng chứng | Ý nghĩa ban đầu |
| --- | --- | --- |
| 01:50 | Bản cấu hình được quản lý ghi ngưỡng 0.05 | Một mốc tham chiếu cần đối chiếu |
| 01:55 | Audit event sửa đúng monitor, diff ngưỡng lên 0.20 | Có thay đổi cấu hình trước triệu chứng |
| 02:00–02:15 | Giá trị theo đúng query/cửa sổ monitor xấp xỉ 0.08 | Có tín hiệu vượt ngưỡng cũ nhưng chưa vượt ngưỡng mới |
| 02:15 | Không thấy thông báo kỳ vọng trong kênh được kiểm tra | Cần đối chiếu cả trạng thái monitor và routing |
| 02:20 | Job triển khai cấu hình được nối với danh tính audit | Có ứng viên giải thích nguồn thay đổi |

Giả thuyết hợp lý là thay ngưỡng làm điều kiện alert không còn được thỏa trong cửa sổ quan sát. Để tăng độ tin cậy, xác nhận monitor không có thay đổi khác, dữ liệu đúng đơn vị và không bị ảnh hưởng bởi grouping, lịch đánh giá hoặc tình trạng thiếu dữ liệu.

Nếu điều kiện alert đã thỏa mà không có notification, hướng điều tra chuyển sang trạng thái monitor, thời gian đánh giá, downtime/muting và routing. Audit Trail giúp tìm thay đổi liên quan; bằng chứng trạng thái và thông báo vẫn phải được kiểm tra riêng.

### 6.1. Nối với automation và IaC

Giả sử actor là service account của một pipeline IaC. Kiểm tra lần chạy đúng thời điểm, commit và cấu hình đã render. Nếu sửa tay monitor trong UI rồi job kế tiếp áp lại giá trị 0.20, thay đổi chưa được giải quyết tại nguồn.

Hồ sơ nên nối được chuỗi:

```mermaid
flowchart LR
    A["Thay đổi trong nguồn cấu hình"] --> B["Lần chạy automation"]
    B --> C["Request / product audit event"]
    C --> D["Cấu hình hiệu lực"]
    D --> E["Hành vi monitor / telemetry"]
```

Đây là chuỗi cần xác minh, không phải giả định mọi hệ thống đều có đủ các liên kết. Nếu thiếu commit hoặc không truy được lần chạy, ghi rõ phần chưa xác nhận thay vì điền nguyên nhân từ tên service account.

### 6.2. Phân biệt việc tạo lỗi ứng dụng và làm mất khả năng phát hiện

Trong ví dụ, thay monitor không được coi là nguyên nhân tạo lỗi thanh toán. Nó có thể giải thích vì sao lỗi không tạo alert như trước. Để tìm nguyên nhân tỷ lệ lỗi tăng, tiếp tục dùng APM traces, error logs, metrics và lịch deploy ứng dụng.

Tương tự, thay exclusion filter của logs có thể làm người điều tra không tìm được log; việc đó không tự chứng minh ứng dụng đã ngừng tạo log. Tách trạng thái hệ thống khỏi trạng thái đường quan sát để chọn đúng hành động khắc phục.

## 7. Ưu tiên những cấu hình có tác động lớn

Một nhóm vận hành có thể bắt đầu bằng các tài nguyên gắn trực tiếp với cảnh báo, khả năng điều tra, quyền truy cập và khối lượng dữ liệu. Danh sách ưu tiên phải dựa trên cách organization sử dụng Datadog.

Các query dưới theo catalog sự kiện của Datadog; cần chọn time range và đối chiếu với event thật trong organization. [Audit Trail Events](https://docs.datadoghq.com/account_management/audit_trail/events/).

| Phạm vi kiểm tra | Query khởi đầu |
| --- | --- |
| Exclusion filters của Log Management | `@evt.name:"Log Management" @asset.type:exclusion_filter` |
| Cấu hình log indexes | `@evt.name:"Log Management" @asset.type:index` |
| Scanning groups của Sensitive Data Scanner | `@evt.name:"Sensitive Data Scanner" @asset.type:sensitive_data_scanner_scanning_group` |
| Cấu hình Audit Trail | `@evt.name:"Organization Management" @asset.type:audit_logs_settings` |

Những query này chọn nhóm sự kiện, không tự phân loại từng thay đổi là trái phép. Mở event để xem hành động, tài nguyên, actor và giá trị thay đổi khi có.

### 7.1. Log index và exclusion filter

Khi số indexed logs hoặc chi phí thay đổi, kiểm tra filter, retention và những cấu hình liên quan có bị sửa không. Đặt audit event cạnh lượng ingest/index theo cùng khoảng thời gian và nguồn dữ liệu.

Một thay đổi filter là ứng viên cần điều tra, không phải phép tính hóa đơn. Lưu lượng nguồn, dịch vụ mới hoặc cách ghi log cũng có thể làm khối lượng khác đi. Đối chiếu usage và cấu hình thực tế trước khi quy kết toàn bộ biến động cho một event.

### 7.2. Quy tắc bảo vệ dữ liệu

Nếu một scanning group bị tắt hoặc phạm vi đổi, cần xác định dữ liệu nào phát sinh sau thay đổi và đường dữ liệu còn lớp xử lý nào khác. Đừng chỉ khôi phục giao diện rồi bỏ qua khoảng thời gian cấu hình không đáp ứng yêu cầu.

Catalog cũng có sự kiện thay đổi scanning rules. Khi điều tra một rule cụ thể, chọn đúng asset type từ event/catalog hiện tại; không dùng query group rồi coi mọi thay đổi rule đã nằm trong kết quả.

### 7.3. Tự theo dõi cấu hình Audit Trail

Cấu hình audit là tài nguyên cần quản lý: người nào được thay, thay đổi có tác động tới cửa sổ bằng chứng ra sao và đích lưu nào vẫn nhận dữ liệu. Gắn việc kiểm tra này với người chịu trách nhiệm rõ ràng.

Không có event trong một query hẹp không chứng minh hệ thống audit luôn hoạt động. Kiểm tra trạng thái hiện tại, khoảng thời gian dữ liệu, quyền truy cập và nơi lưu ngoài Explorer theo thiết kế đã triển khai.

## 8. Tạo cảnh báo thay đổi có thể xử lý được

Audit Trail monitors đếm sự kiện khớp query trong một khoảng thời gian và so với ngưỡng cấu hình. Chúng dùng search syntax tương tự Log Explorer và được tạo tại Monitors > New Monitor > Audit Trail. [Audit Trail Monitor](https://docs.datadoghq.com/monitors/types/audit_trail/).

Ví dụ thiết kế: theo dõi việc xóa một nhóm monitor quan trọng. Bắt đầu từ query:

```text
@evt.name:Monitor @asset.type:monitor @action:deleted
```

Sau đó giới hạn đúng các tài nguyên cần theo dõi bằng attributes/facets thực tế. Không sao chép một tên môi trường từ telemetry vào audit query khi event audit không chứa trường đó.

Một điều kiện minh họa là count lớn hơn 0 trong năm phút, nghĩa là có ít nhất một event khớp trong cửa sổ được đánh giá. Kiểm tra preview và cách grouping trước khi lưu. Đây là ví dụ ngưỡng, không phải cam kết notification tức thời sau mỗi request.

Hồ sơ thiết kế cảnh báo:

```text
Mục đích: phát hiện xóa monitor thuộc danh sách cần bảo vệ.
Query: hành động deleted, asset type monitor, phạm vi tài nguyên đã xác minh.
Điều kiện: ít nhất một event khớp trong cửa sổ được chọn.
Grouping: lựa chọn theo nhu cầu xử lý, dựa trên field thực có.
Owner nhận: nhóm quản lý Datadog và owner tài nguyên.
Nội dung: tài nguyên, thời điểm, actor và liên kết điều tra.
Runbook: xác minh thay đổi được lên kế hoạch hay bất thường,
kiểm tra tác động và phối hợp khôi phục theo nguồn cấu hình có thẩm quyền.
```

Đếm events không đồng nghĩa đếm các thay đổi nghiệp vụ độc lập. Một automation có thể tạo nhiều request, retries hoặc product events liên quan. Nếu mục tiêu là một thông báo theo tài nguyên/sự cố, kiểm tra grouping và hành vi thông báo trên dữ liệu thử.

Không coi một audit monitor là cơ chế ngăn thay đổi xảy ra. Quyền truy cập, quản lý cấu hình và quy trình triển khai vẫn quyết định ai có thể sửa tài nguyên. Alert là bước phát hiện để bắt đầu đánh giá và xử lý.

## 9. Tìm kiếm qua API và kiểm tra độ đầy đủ của kết quả

Khi cần tái hiện một cuộc điều tra hoặc thu thập kết quả theo quy trình, có thể dùng Audit API. Endpoint `POST /api/v2/audit/events/search` tìm audit events theo query và hỗ trợ pagination; quyền cần thiết là `audit_logs_read`. Chọn API host đúng site và dùng cơ chế xác thực mà client hiện tại hỗ trợ. [Search Audit Logs events](https://docs.datadoghq.com/api/latest/audit/search-audit-logs-events/).

Body ví dụ cho một cửa sổ giả lập cố định:

```json
{
  "filter": {
    "from": "2026-11-29T01:30:00Z",
    "to": "2026-11-29T02:30:00Z",
    "query": "@evt.name:Monitor @asset.type:monitor @action:modified"
  },
  "options": {
    "timezone": "UTC"
  },
  "page": {
    "limit": 100
  },
  "sort": "timestamp"
}
```

JSON trên là ví dụ request body, không tự thực hiện request. Nó chọn các monitor được sửa trong cửa sổ, chưa thu hẹp tới monitor ID của tình huống. Khi dùng thật, chọn thêm điều kiện tài nguyên theo attributes đã xác minh ở event và giữ lại query đó trong hồ sơ.

### 9.1. Một trang không phải toàn bộ cuộc điều tra

Response có thể có cursor cho phần kết quả tiếp theo. Tài liệu API mô tả `meta.page.after` và trạng thái/warnings; warnings hoặc timeout có thể khiến kết quả chưa đầy đủ. Đừng báo “đã lấy mọi event” chỉ vì HTTP request thành công. [Get a list of Audit Logs events — response and pagination](https://docs.datadoghq.com/api/latest/audit/get-a-list-of-audit-logs-events/).

Luồng xử lý khái niệm:

```text
Cố định query, from, to và thứ tự sắp xếp.
Gửi request trang đầu.
Kiểm tra response, trạng thái và warnings.
Ghi nhận các event và ID tương ứng.
Nếu có cursor tiếp theo, dùng cursor với cùng phạm vi đã cố định.
Lặp đến khi hết trang; nếu lỗi, ghi phần đã lấy và phần chưa xác minh.
Đối chiếu số trang, thời gian và các tài nguyên có trong kết quả.
```

Không thay `to` thành `now` ở mỗi vòng khi mục tiêu là một tập bằng chứng ổn định cho cùng cửa sổ. Nếu cần chạy thêm để nhận event đến muộn, coi đó là một lượt thu thập bổ sung và ghi rõ thời điểm, rồi đối chiếu theo event ID.

Một query rất rộng có thể trả lượng kết quả lớn mà phần cần điều tra chỉ chiếm ít. Thu hẹp bằng loại event và tài nguyên đã biết, nhưng giữ lại bước tìm rộng ban đầu để tránh loại nhầm các sự kiện quan trọng.

### 9.2. Không để công cụ thu thập làm lộ thêm dữ liệu

Công cụ chỉ cần quyền đọc audit tương ứng với công việc. Không cấp quyền sửa monitor hoặc quản trị organization cho một script xuất audit events chỉ để hết lỗi permission.

Không log credential, toàn bộ request headers hoặc URL có thông tin xác thực. Event, query và diff có thể chứa thông tin nội bộ như email, IP, tên tài nguyên hoặc cấu hình; lưu kết quả trong vị trí có quyền truy cập phù hợp. Một thao tác chỉ đọc vẫn có thể tạo bản sao dữ liệu ở máy chạy công cụ.

## 10. Lưu giữ bằng chứng và chuyển tới đích khác

Cửa sổ audit có thể ngắn hơn thời gian nhóm phát hiện một vấn đề. Xác định từ trước thời gian cần điều tra, nơi lưu và cách đọc lại; không chờ sự cố xảy ra mới tìm xem organization có archive hay không.

Với forwarding, Datadog hỗ trợ gửi audit events dạng JSON tới custom destinations và dùng query để chọn event cần chuyển. Cấu hình HTTP destination yêu cầu HTTPS; cần kiểm tra khả năng hỗ trợ trên site đang dùng. [Forwarding Audit Events to Custom Destinations](https://docs.datadoghq.com/account_management/audit_trail/forwarding_audit_events/).

### 10.1. Đích được cấu hình chưa chứng minh đã nhận đầy đủ

Sau khi triển khai đường lưu hoặc forwarding, kiểm tra một event thử có ID/thời điểm đã biết xuất hiện tại đích. Kiểm tra filter chuyển tiếp, quyền của bên nhận và cách xử lý lỗi của toàn bộ đường truyền. Một filter chỉ chọn login sẽ không tự cung cấp bằng chứng về sửa monitor.

Ghi rõ đường nào phục vụ tìm kiếm tại Datadog, đường nào phục vụ lưu ở nơi khác và ai chịu trách nhiệm từng đích. Retention hoặc quyền của một đích không tự áp dụng cho các bản sao khác.

Nếu xuất CSV hoặc JSON để điều tra, lưu kèm phạm vi query, múi giờ và thời điểm xuất. Không coi một ảnh chụp vài hàng là bản sao đầy đủ của toàn bộ dữ liệu trong cửa sổ.

### 10.2. Giữ dữ kiện và kết luận riêng trong báo cáo

Mẫu hồ sơ nội bộ, không phải schema audit của Datadog:

```text
Case: checkout-monitor-threshold-demo
Phạm vi: organization/site, monitor ID, time range UTC đã xác nhận
Query: query cuối cùng dùng để tìm event
Bằng chứng: event ID, thời điểm, actor/credential ID phù hợp
Thay đổi: thuộc tính trước/sau đã thấy trong diff hoặc nguồn cấu hình
Đối chiếu: cùng query/cửa sổ monitor cho giá trị vận hành nào
Nguồn thay đổi: lần chạy automation/commit đã xác minh, hoặc chưa xác minh
Kết luận: giả thuyết được bằng chứng hỗ trợ tới mức nào
Khắc phục: thay đổi được thực hiện tại đâu và người chịu trách nhiệm
Xác minh sau khắc phục: cấu hình hiệu lực, hành vi và thông báo thực tế
Giới hạn: phần dữ liệu, thời gian hoặc nguồn chưa kiểm chứng được
```

Một báo cáo có thể kết luận “event cho thấy ngưỡng đã đổi” trong khi vẫn để mở “chưa xác minh được ai khởi chạy pipeline”. Ghi điều chưa biết giúp người tiếp nhận tiếp tục đúng chỗ, thay vì hiểu một giả thuyết là kết luận cuối cùng.

## 11. Chẩn đoán khi không tìm được thay đổi

| Hiện tượng | Kiểm tra tiếp | Kết luận còn quá sớm |
| --- | --- | --- |
| Không có event trong query monitor | Organization/site, time range, Asset ID, action và quyền đọc | Monitor chưa từng bị sửa |
| Có nhiều GET nhưng không thấy diff | Đang xem request đọc hay product change event? | Người truy cập đã thay cấu hình |
| Có request ghi lỗi | HTTP response, event liên quan, cấu hình đích | Request đã áp dụng thành công |
| Có event modified nhưng không có before/after cần tìm | Loại event có dữ liệu đó không, nguồn cấu hình còn lịch sử nào? | Có thể tự dựng lại diff bị thiếu |
| Actor là service account | Lần chạy, commit, secret/credential inventory và owner automation | Không thể tìm nguồn thay đổi |
| Thấy người dùng trong hồ sơ nhưng query user không đủ | Delegation và độ bao phủ attribution của agent/action | Hoạt động được ủy quyền không tồn tại |
| API chỉ trả một phần kết quả | Pagination, cursor, warnings, timeout và phạm vi query | Không còn event nào khác |
| Sửa tay xong cấu hình đổi lại | Automation, IaC, lần chạy sau đó và nguồn có thẩm quyền | Thay đổi thủ công đã giải quyết lâu dài |
| Cấu hình đúng nhưng chưa có notification | Trạng thái monitor, cửa sổ, dữ liệu, downtime/muting và routing | Audit Trail bị lỗi |

Không tìm thấy event có thể phản ánh giới hạn dữ liệu, thời gian, quyền hoặc query. Khi đã loại được những nguyên nhân đó mà vẫn thiếu bằng chứng, ghi rõ phạm vi chưa xác nhận và tìm nguồn hỗ trợ phù hợp; không biến kết quả rỗng thành bảo đảm không có hoạt động.

### Không lấy IP hoặc email làm bằng chứng độc lập về người thực hiện

IP có thể thuộc NAT, proxy hoặc runner dùng chung. Email/user ID giúp nối với danh tính Datadog, nhưng một luồng automation hoặc delegation còn cần ngữ cảnh. Đối chiếu những thông tin này với cách xác thực và hệ thống tạo hành động.

Mục đích của việc kiểm tra là xác định chuỗi thay đổi để khôi phục vận hành và cải thiện kiểm soát. Tránh kết luận trách nhiệm cá nhân khi mới có một thuộc tính actor hoặc một mốc thời gian gần sự cố.

## 12. Bài thực hành trong môi trường riêng

Bài thực hành dùng một monitor thử không gửi thông báo tới kênh vận hành thật và một tài nguyên dashboard riêng. Người thực hành cần quyền phù hợp với từng thao tác; phần kiểm tra audit dùng quyền đọc. Không thử bằng cách xóa hoặc làm yếu monitor production.

### Bước 1 — Ghi phạm vi và mốc tham chiếu

Ghi organization/site, ID của monitor thử, cấu hình cần theo dõi và thời điểm UTC. Chọn một thay đổi dễ quan sát, chẳng hạn ngưỡng trong monitor thử hoặc tiêu đề một dashboard thử.

Ghi kỳ vọng trước khi sửa: sẽ tìm loại event nào, tài nguyên nào và thuộc tính nào cần thấy khác trong diff. Việc này giúp tránh chỉ tìm những gì xác nhận giả thuyết sau khi đã xem kết quả.

### Bước 2 — Thực hiện một thay đổi có kiểm soát

Thay một thuộc tính của tài nguyên thử, ghi thời điểm và danh tính sử dụng. Đọc lại cấu hình ở tài nguyên để xác nhận thay đổi được lưu.

Không sửa nhiều yếu tố cùng lúc nếu mục tiêu là học cách đối chiếu. Với thử nghiệm về ngưỡng, giữ query, đơn vị và cửa sổ ổn định để giải thích kết quả rõ hơn.

### Bước 3 — Tìm và đọc audit event

Dùng query đúng họ sự kiện, chọn time range rồi lọc tài nguyên bằng ID/facet. Mở event, ghi ID/thời gian/actor và xem diff khi có.

Tìm thêm một lần đọc tài nguyên nếu cần để phân biệt usage request với thay đổi. Giải thích vì sao query GET không thể thay query modified trong câu hỏi ban đầu.

### Bước 4 — Đối chiếu trạng thái và nguồn cấu hình

So sánh event với trạng thái tài nguyên sau thay đổi. Nếu tài nguyên do automation quản lý, xác định nguồn cấu hình và cách nó có thể cập nhật lại tài nguyên.

Khôi phục giá trị thử theo quy trình của môi trường thực hành rồi kiểm tra event và cấu hình hiệu lực lần nữa. Ghi đây là một thay đổi mới; không giả định khôi phục sẽ làm lịch sử thay đổi trước đó biến mất.

### Bước 5 — Thiết kế cảnh báo và hồ sơ bàn giao

Soạn query/điều kiện cho một thay đổi quan trọng trong phạm vi thử, xác minh query khớp đúng event và chọn người nhận thử phù hợp. Không cần gửi thông báo ra bên ngoài để hoàn tất phần thiết kế.

Hồ sơ kết thúc phải cho người khác tái hiện được phép tìm, đọc được thuộc tính đã đổi và hiểu tác động nào đã được kiểm chứng. Phân biệt rõ bằng chứng cấu hình, bằng chứng runtime và phần còn cần điều tra.

Với `checkout-api`, một cuộc kiểm tra đạt mục tiêu khi nhóm biết monitor nào đổi, đổi thuộc tính gì, danh tính/automation nào liên quan và hành vi cảnh báo sau khắc phục ra sao. Audit Trail cung cấp mốc truy vết; việc đối chiếu đúng tài nguyên, thời gian và tín hiệu vận hành làm những mốc đó trở thành bằng chứng hữu ích.