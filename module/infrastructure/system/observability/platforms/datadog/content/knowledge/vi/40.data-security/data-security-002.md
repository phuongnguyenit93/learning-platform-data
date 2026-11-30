# Quyền RBAC và giới hạn dữ liệu theo sản phẩm

## 1. Mục tiêu: cấp đủ quyền để vận hành và biết phạm vi được xem

Trong Datadog, một kỹ sư có thể cần xem metrics để nhận biết sự cố, mở trace để tìm đoạn chậm, xem logs để hiểu lỗi rồi sửa monitor hoặc dashboard. Các bước đó liên quan đến nhiều loại dữ liệu và nhiều quyền khác nhau. Khi thiết kế truy cập, cần trả lời được cả hai câu hỏi: **người này được làm gì** và **người này được xem dữ liệu nào**.

Bài thuộc chương **Bảo mật dữ liệu**, tập trung vào RBAC, quyền trên tài nguyên và giới hạn telemetry theo sản phẩm. Mục tiêu là xây dựng ma trận truy cập có thể kiểm chứng, phục vụ công việc quan sát hạ tầng và ứng dụng mà không nhầm một filter giao diện với ranh giới phân quyền.

Sau bài học, bạn cần:

- Phân biệt quyền chức năng, quyền tài nguyên và quyền dữ liệu.
- Hiểu tác động khi người dùng có nhiều role.
- Chọn cách giới hạn logs, APM traces, custom metrics và RUM phù hợp.
- Nhận diện các vùng cần kiểm tra riêng như monitor, chia sẻ dashboard và API.
- Thiết kế phép kiểm tra cho cả trường hợp được phép và không được phép.
- Ghi rõ hạn chế còn lại khi một sản phẩm hoặc tính năng chưa hỗ trợ cách giới hạn mong muốn.

Tên nhóm, tài khoản, dữ liệu và kết quả trong bài là **ví dụ giả lập**. Các nội dung tính năng được đối chiếu với tài liệu Datadog ngày 29/11/2026; cần kiểm tra khả năng hiện hành trên site và organization thực tế trước khi áp dụng.

## 2. Ba lớp truy cập cần tách rõ

Datadog phân biệt RBAC cho quyền sử dụng chức năng, Granular Access Control cho từng tài nguyên và Data Access Control cho telemetry theo tag. Scope của thông tin xác thực có thể thu hẹp thêm quyền gọi API. Các cơ chế cần được đánh giá cùng nhau. [Creating Access Policies](https://docs.datadoghq.com/getting_started/access_for_enterprises/creating_access_policies/)

| Lớp | Câu hỏi | Ví dụ yêu cầu của nhóm vận hành |
| --- | --- | --- |
| Quyền chức năng | Có được dùng thao tác này không? | Đọc logs, xem replay, sửa monitor |
| Quyền tài nguyên | Có được xem hoặc sửa đối tượng cụ thể không? | Sửa dashboard checkout, xem notebook điều tra |
| Quyền dữ liệu | Có được thấy các bản ghi hoặc chuỗi dữ liệu này không? | Logs của checkout, traces của payment |
| Danh tính và kênh gọi | Đang gọi thay ai, qua kênh nào, với scope nào? | Người dùng trên UI, automation gọi API |

Ví dụ, yêu cầu “kỹ sư checkout được chỉnh dashboard của nhóm nhưng không được xem logs payment” chứa ít nhất hai quyết định. Phần chỉnh dashboard liên quan đến tài nguyên. Phần logs payment liên quan đến dữ liệu. Một chính sách chỉ đáp ứng phần đầu chưa hoàn thành yêu cầu.

Mô hình đọc một yêu cầu truy cập:

```mermaid
flowchart TD
    A["Danh tính và organization"] --> B["Quyền chức năng từ các role"]
    B --> C["Quyền trên tài nguyên được yêu cầu"]
    C --> D["Giới hạn dữ liệu của sản phẩm"]
    D --> E["Scope và điều khiển của kênh truy cập"]
    E --> F["Kết quả quan sát bằng danh tính kiểm tra"]
```

Sơ đồ dùng để tổ chức việc rà soát. Nó không thay thế quy tắc chi tiết của từng sản phẩm và không diễn tả thứ tự xử lý nội bộ của Datadog.

Một saved view có `service:checkout`, một dashboard chỉ đặt biến `env:prod`, hoặc một bộ lọc theo team giúp tập trung điều tra. Nếu người dùng có thể đổi query để mở dữ liệu khác, đó chưa phải giới hạn dữ liệu được thực thi bằng quyền.

## 3. RBAC và ảnh hưởng của nhiều role

Datadog có các role mặc định và cho phép tạo custom role. Người dùng nhận các permission của những role họ được gán; khi có nhiều role, quyền được cộng dồn. Role trong organization cha và con không tự dùng chung. Người có `user_access_manage` có thể tạo hoặc chỉnh role. [Access Control](https://docs.datadoghq.com/account_management/rbac/)

Xét mô hình giả lập chỉ có hai quyền:

```text
Role Observe:
  - đọc dữ liệu cần cho trực vận hành

Role Configure:
  - sửa cấu hình monitor

User Minh có Observe + Configure:
  - nhận quyền được cấp từ cả hai role
```

Nếu muốn Minh chỉ được quan sát, thêm một role tên “Limited” nhưng vẫn giữ Configure không chứng minh được quyền sửa đã bị thu hồi. Phải xác định toàn bộ nơi cấp quyền sửa và sửa assignment hoặc permission tương ứng.

| Thay đổi | Điều cần đánh giá |
| --- | --- |
| Thêm role mới | Có mở thêm quyền ngoài nhu cầu không? |
| Bỏ một permission khỏi một role | Role khác có cấp lại quyền đó không? |
| Chỉnh role dùng chung | Những người dùng nào cùng nhận thay đổi? |
| Gán role qua nhóm danh tính | Mapping nào sẽ tiếp tục gán lại role? |
| Chuyển nhóm công việc | Các quyền cũ có còn cần thiết không? |
| Cho quyền tạm thời | Ai thu hồi và dựa vào mốc nào? |

Tên role là nhãn để con người quản lý. Một role tên “Read Only Checkout” chỉ có ý nghĩa khi permission và giới hạn dữ liệu thực tế đúng với tên đó.

Tương tự, một team là đơn vị tổ chức. Hãy phân biệt việc hiển thị tài sản theo team với chính sách cho phép truy cập. Tài liệu Datadog nêu Personalized Team Views là cách lọc hiển thị, còn các cơ chế access control mới quyết định quyền. [Teams và access](https://docs.datadoghq.com/account_management/guide/teams-and-access/)

## 4. Lập danh sách thao tác theo công việc

Một số permission cần nhận diện:

| Nhu cầu | Ví dụ permission identifier |
| --- | --- |
| Đọc APM | `apm_read` |
| Đọc dữ liệu logs | `logs_read_data` |
| Xem dữ liệu RUM application | `rum_apps_read` |
| Xem Session Replay | `rum_session_replay_read` |
| Đọc dashboard | `dashboards_read` |
| Đọc monitor | `monitors_read` |
| Quản lý quyền người dùng | `user_access_manage` |

Danh mục permission có thể có trạng thái Preview hoặc quyền mặc định đặc biệt; cần đọc mô tả và tình trạng thực thi hiện hành khi tạo role, nhất là các quyền nền tảng liên quan metrics. [Datadog Role Permissions](https://docs.datadoghq.com/account_management/rbac/permissions/)

Bắt đầu từ công việc thay vì bắt đầu từ một role rộng:

```text
Công việc: Trực checkout trong giờ làm.
Cần:
- Nhận biết lỗi và độ trễ.
- Xem logs và traces checkout.
- Xem dashboard vận hành chung.
- Cập nhật monitor thuộc checkout nếu được giao.

Không có nhu cầu đã xác định:
- Chỉnh quyền tổ chức.
- Quản lý key của người khác.
- Đọc dữ liệu nghiệp vụ payment.
- Xem Session Replay của ứng dụng không liên quan.
```

Sau đó ghi từng thao tác vào bảng:

| Thao tác | Loại dữ liệu hoặc tài nguyên | Phạm vi dự kiến | Người xác nhận |
| --- | --- | --- | --- |
| Xem request lỗi | APM traces | Checkout production | Chủ service |
| Tìm log exception | Logs | Checkout production | Chủ dữ liệu |
| Xem latency | Metrics | Các số đo vận hành đã thống nhất | Chủ nền tảng |
| Chỉnh threshold | Monitor | Monitor của checkout | Chủ monitor |
| Xem thông tin người dùng cuối | RUM hoặc replay | Chỉ khi có nhiệm vụ cụ thể | Chủ ứng dụng |

Bảng công việc không phải cấu hình API. Nó là đầu vào để người quản trị chọn permission, resource policy và data policy có sẵn. Ghi rõ yêu cầu chưa được sản phẩm hỗ trợ thay vì giả định một tag sẽ giải quyết tất cả.

## 5. Chọn mô hình giới hạn telemetry

Có thể chặn toàn bộ một loại dữ liệu bằng việc không cấp quyền đọc tương ứng; khi cần phân chia bên trong loại dữ liệu, dùng giới hạn telemetry theo phạm vi nghiệp vụ. Datadog hướng dẫn phân loại nhu cầu theo loại dữ liệu, nguồn service hoặc lớp nhạy cảm. [Protecting Sensitive Data](https://docs.datadoghq.com/getting_started/access_for_enterprises/protecting_sensitive_data/)

**Restricted Dataset** định nghĩa phạm vi telemetry và các nhóm được phép truy cập. Trong **Organization Settings > Access Control**, chọn **New Policy**, chọn sản phẩm, tag và đối tượng nhận quyền rồi lưu. Mỗi telemetry type dùng một tag key hoặc attribute cho chiến lược dataset. [Data Access Control](https://docs.datadoghq.com/account_management/rbac/data_access/)

Cần phân biệt hai chế độ cho dữ liệu nằm ngoài dataset:

| Chế độ | Ý nghĩa |
| --- | --- |
| Unrestricted | Dữ liệu ngoài dataset, gồm dữ liệu không có tag khớp, vẫn có thể được người có quyền phù hợp xem |
| Restricted | Dữ liệu ngoài dataset được ẩn mặc định; cần có cấp quyền phù hợp để xem |

Lựa chọn này thay đổi cách xử lý dữ liệu chưa được phân loại. Đánh giá độ bao phủ trước khi chuyển sang Restricted. [Cách chọn chế độ dữ liệu](https://docs.datadoghq.com/getting_started/access_for_enterprises/protecting_sensitive_data/)

Ngoài ra, **unrestricted access** theo telemetry type cho phép nhóm được chỉ định vượt ranh giới dataset của loại đó; permission và Logs Restriction Queries vẫn có thể áp dụng. [Unrestricted User Groups](https://docs.datadoghq.com/account_management/rbac/data_access/)

Trong thực hành, ghi riêng:

```text
Sản phẩm: Logs
Tag key dùng cho data boundary: access_domain
Giá trị cần phân chia: checkout, payment, platform
Chế độ dữ liệu ngoài dataset: cần được quyết định rõ
Nhóm có unrestricted access: cần liệt kê rõ
Người có thể thay membership hoặc policy: cần xác định
```

`access_domain` là tên tag do ví dụ tự đặt. Không phải trường đặc biệt tự tạo ra quyền trong Datadog. Chỉ có tag mà chưa có policy áp dụng thì chưa hình thành giới hạn truy cập.

## 6. Ma trận khả năng theo sản phẩm

Trong phạm vi bài học, tài liệu Data Access Control hiện liệt kê:

| Telemetry | Restricted Dataset |
| --- | --- |
| Logs | Được hỗ trợ |
| APM traces | Được hỗ trợ |
| Custom metrics | Được hỗ trợ |
| Standard metrics | Không được hỗ trợ bởi cơ chế này |
| RUM sessions | Được hỗ trợ |
| Database Monitoring, hosts, processes, containers, serverless | Preview theo yêu cầu |

Đây là khả năng của cơ chế dataset, không phải toàn bộ quyền của từng sản phẩm. [Supported telemetry types](https://docs.datadoghq.com/account_management/rbac/data_access/)

Khi thiết kế, lập thêm bảng kiểm tra của tổ chức:

| Sản phẩm đang dùng | Cần xác định trước khi nghiệm thu |
| --- | --- |
| Logs | Cơ chế dữ liệu đang dùng, index legacy nếu còn, Live Tail, archive |
| APM | Trace cụ thể, service entry, dữ liệu liên quan được tạo ở nơi khác |
| Metrics | Metric thuộc loại nào; tag có mặt trên series cần giới hạn hay không |
| RUM | Dữ liệu session, quyền replay và cấu hình thu thập |
| Dashboard | Quyền tài nguyên, dữ liệu trong widget, hình thức chia sẻ |
| Monitor | Người tạo hoặc chỉnh, phạm vi query, nội dung gửi tới người nhận |
| API hoặc automation | Danh tính thực thi, quyền, scope và đường xuất kết quả |

Tình trạng hỗ trợ có thể thay đổi. Một dòng “Preview” trong tài liệu không có nghĩa organization của bạn đã bật tính năng, và việc thử thành công trên một sản phẩm không xác nhận các sản phẩm còn lại.

## 7. Logs: restriction query, index và quyền cấu hình

Logs có `logs_read_data` và cơ chế restriction query. Quyền log từ nhiều role được cộng dồn theo tập dữ liệu được cấp; một role có thể gắn tối đa một restriction query. Legacy index permissions có thể giới hạn thêm phần indexed data. Quyền đọc archive, search hoặc rehydrate là các quyền riêng cần xem khi sử dụng dữ liệu lưu trữ. [Logs RBAC Permissions](https://docs.datadoghq.com/logs/guide/logs-rbac-permissions/)

Ví dụ giả lập về cách kết hợp:

```text
Role CheckoutLogs:
  được đọc logs, restriction query = service:checkout-api

Role ProdLogs:
  được đọc logs, restriction query = env:prod

User có cả hai role:
  có thể nhận phần logs khớp checkout-api HOẶC phần logs khớp prod,
  trong các điều kiện truy cập liên quan của hệ thống.
```

Muốn giới hạn đồng thời checkout và production trong mô hình này, phải diễn đạt điều kiện mong muốn trong query thích hợp và kiểm tra không còn role cấp rộng hơn. Không coi hai role là hai điều kiện bắt buộc cùng đúng.

Restriction query được áp dụng khi truy vấn log, bao gồm Log Explorer, Live Tail, rehydration và widget logs; tài liệu API nêu các thành phần hỗ trợ gồm reserved attributes, message và tags. [Logs Restriction Queries API](https://docs.datadoghq.com/api/latest/logs-restriction-queries/)

Dataset và restriction query là hai cơ chế khác nhau; khi dùng cả hai, cả hai giới hạn đều áp dụng. Datadog khuyến nghị chọn một giải pháp để giới hạn logs. [Logs và Data Access Control](https://docs.datadoghq.com/account_management/rbac/data_access/)

Với môi trường đã có cấu hình cũ, đừng xóa ngay các quyền index hoặc restriction query. Trước hết ghi lại tác dụng hiện tại, nhóm người dùng và đường truy cập. Sau đó chọn chiến lược đích và kiểm chứng kết quả trước khi bỏ cơ chế cũ.

Một quyền sửa pipeline hoặc index có thể làm thay đổi đường đi dữ liệu, retention hoặc khả năng xử lý. Vì vậy, nhu cầu đọc logs để trực vận hành không tự kéo theo nhu cầu quản lý mọi cấu hình logs.

## 8. APM và metrics: theo dấu cùng một thông tin qua nhiều nơi lưu

Giả sử một request checkout tạo ra ba đầu ra:

```text
Request
  ├─ Trace: resource, error, thời gian và span attributes
  ├─ Log: thông báo exception cùng trace ID
  └─ Metric tự tạo: số lỗi theo service và access_domain
```

Trong thiết kế thực hành, lập ba dòng bảo vệ tương ứng. Chính sách cho trace không tự chứng minh log hoặc metric liên quan đã được giới hạn đúng. Việc chúng mô tả cùng request chỉ giúp liên kết điều tra, không thay thế cấu hình truy cập của từng nơi.

Ví dụ nhu cầu giả lập:

| Dữ liệu | Điều nhóm checkout cần | Điều cần kiểm tra riêng |
| --- | --- | --- |
| Trace checkout | Đọc để tìm đoạn chậm | Có thấy span hoặc thuộc tính ngoài phạm vi dự kiến không? |
| Log checkout | Đọc exception và request context | Có chứa trường nhạy cảm không cần cho trực vận hành không? |
| Custom metric lỗi checkout | Xem số lỗi và tỷ lệ | Series có tag dùng làm ranh giới không? |
| Metric hạ tầng chung | Xem sức khỏe dùng chung đã được thống nhất | Loại metric và khả năng giới hạn có phù hợp yêu cầu không? |

Đối với APM, quyền đọc và quyền chỉnh ingestion hoặc retention cần được xem riêng trong danh mục permission. Ví dụ `apm_retention_filter_write` cho phép tạo, chỉnh và xóa retention filter. [APM permissions](https://docs.datadoghq.com/account_management/rbac/permissions/)

Đừng dùng sampling hoặc retention để mô phỏng phân quyền. Nếu một trace không còn được giữ, mọi người có thể đều không tìm được trace đó; điều này khác với việc chỉ một nhóm được phép đọc. Khi điều tra truy cập, cần phân biệt “dữ liệu không tồn tại trong nguồn đang tìm” và “dữ liệu tồn tại nhưng danh tính này không được xem”.

Trong bài tập, nếu yêu cầu là “ẩn mọi dữ liệu liên quan payment khỏi nhóm ngoài payment”, bảng sản phẩm ở mục trước cho thấy cần xác định rõ phạm vi của từ “mọi”. Chốt loại metric, trace, log và các tài nguyên dẫn xuất; ghi nhận phần chưa đáp ứng thay vì khẳng định một policy đã bao phủ toàn bộ.

Giảm dữ liệu nhạy cảm ngay lúc thu thập cũng là một lớp riêng. Datadog cho phép cấu hình SDK hoặc Agent để xử lý dữ liệu trace trước khi gửi, và có cơ chế tại ingestion. [APM Data Security](https://docs.datadoghq.com/tracing/configure_data_security/)

Quyền đọc quyết định ai được xem phần dữ liệu còn tồn tại. Thu thập và làm sạch quyết định thông tin nào đi vào hệ thống. Hai việc cần có chủ sở hữu và kiểm tra riêng.

## 9. RUM và Session Replay: tách quyền xem với lựa chọn thu thập

Datadog có quyền RUM theo chức năng, bao gồm quyền xem Session Replay riêng. Tài liệu RUM còn mô tả các lựa chọn thu thập và bảo vệ riêng tư; masking của Session Replay diễn ra trên thiết bị và phần đã mask không thể khôi phục để xem lại. [RUM Data Security](https://docs.datadoghq.com/data_security/real_user_monitoring/)

Từ đó, khi thiết kế truy cập cần ghi ba dòng khác nhau:

| Quyết định | Câu hỏi thực hành |
| --- | --- |
| Thu thập | Có cần lấy dữ liệu tương tác hoặc thuộc tính người dùng này không? |
| Phạm vi session | Nhóm nào cần xem dữ liệu của application nào? |
| Replay | Ai có nhiệm vụ cần mở bản ghi phiên? |

Ví dụ, kỹ sư cần kiểm tra lỗi JavaScript chưa chắc cần xem replay của mọi ứng dụng. Nhóm hỗ trợ cần xem một session phục vụ ca hỗ trợ cũng chưa chắc cần sửa cấu hình RUM application.

Một phép kiểm tra nên dùng dữ liệu giả:

```text
Tài khoản A: có nhiệm vụ đọc RUM, chưa được cấp xem replay.
Tài khoản B: có nhiệm vụ đọc RUM và replay trong phạm vi được giao.

Kiểm tra:
- Hai tài khoản có truy cập đúng application dự kiến không?
- A có bị ngăn mở replay theo permission thực tế không?
- B có mở được replay giả được phép không?
- Đường dẫn trực tiếp tới session ngoài phạm vi cho kết quả gì?
- Các thuộc tính được phép xem có còn chứa dữ liệu không cần thiết không?
```

Không ghi một kết quả kỳ vọng thành kết quả đã xác nhận. Chỉ đánh dấu đạt sau khi thực sự kiểm tra trên organization có cấu hình tương ứng.

Trong sự cố, người không xem được replay vẫn có thể tiếp tục bằng metrics, lỗi frontend hoặc traces được phép. Hồ sơ điều tra nên ghi giới hạn quan sát để người nhận biết vì sao một nguồn chưa được sử dụng.

## 10. Dashboard và notebook: quyền tài nguyên khác với nội dung dữ liệu

Granular Access Control cho phép giới hạn một số tài nguyên theo role, team, người dùng hoặc danh tính được hỗ trợ. Người có `user_access_manage` có thể elevate access trên các tài nguyên đủ điều kiện; vì vậy cần biết cả đường quản trị bên cạnh danh sách được cấp trực tiếp. [Granular Access Control](https://docs.datadoghq.com/account_management/rbac/granular_access/)

Với dashboard, có thể đặt quyền chỉnh tại **Configure > Permissions**. Tài liệu hiện ghi hạn chế View trên từng dashboard cần được yêu cầu bật cho paid plan. Việc chỉ giới hạn chỉnh sửa không đồng nghĩa đã giới hạn người xem. [Dashboard permissions](https://docs.datadoghq.com/dashboards/configure/#permissions)

Trong một thiết kế giả lập:

```text
Dashboard checkout-operations:
- Nhóm CheckoutMaintainers: cần chỉnh.
- Nhóm Observers: cần xem.
- Dữ liệu trong từng widget: phải kiểm tra theo danh tính người xem.
```

Nếu muốn một nhóm chỉ thấy số liệu tổng hợp, hãy thiết kế nội dung và quyền cho đúng nhu cầu đó. Đừng đưa bảng log chi tiết vào dashboard rồi cho rằng quyền “Viewer” đã biến bảng thành thông tin ít nhạy cảm.

Các phần cần xem khi chia sẻ một tài nguyên:

| Thành phần | Câu hỏi |
| --- | --- |
| Tên và mô tả | Có thông tin nhạy cảm được viết trực tiếp không? |
| Query widget | Đọc loại telemetry nào và phạm vi nào? |
| Nội dung tĩnh | Có đoạn log, token hoặc dữ liệu khách hàng được dán vào không? |
| Link điều tra | Người nhận có cần và được phép mở nguồn đích không? |
| Export hoặc ảnh | Bản sao sẽ được lưu và chia sẻ ở đâu? |
| Quyền chỉnh | Ai có thể thay query hoặc thêm widget mới? |

Bản sao văn bản hoặc ảnh được đưa ra ngoài hệ thống có vòng đời riêng. Việc thay một role sau đó không tự thu hồi bản sao đã tải về hoặc gửi đi.

Shared Dashboard là một đường truy cập riêng: người xem thấy dữ liệu hiển thị theo permission của người tạo. Nội dung phải được kiểm tra trước khi chia sẻ. [Shared Dashboards](https://docs.datadoghq.com/dashboards/sharing/shared_dashboards/)

Do đó, bài thực hành không cần tạo public link. Chỉ cần lập danh sách các hình thức chia sẻ đang có, chủ sở hữu và phạm vi người nhận để đánh giá đúng ranh giới.

## 11. Monitor: kiểm tra cả query lẫn thông tin gửi ra

Tài liệu Data Access Control lưu ý monitor chạy như system user có quyền dữ liệu đầy đủ, khác với truy vấn trực tiếp của người dùng. Vì thế cần kiểm soát việc tạo monitor đọc dữ liệu nhạy cảm. [Giới hạn liên quan monitor](https://docs.datadoghq.com/account_management/rbac/data_access/#monitors)

Ví dụ giả lập: một người không đọc được log payment trực tiếp nhưng có thể đề xuất monitor đếm lỗi payment rồi gửi kết quả đến kênh rộng. Dù chỉ là số đếm, nó có thể chứa thông tin tổ chức muốn giới hạn. Cần đánh giá monitor như một nơi tạo và phân phối kết quả.

Mẫu rà soát:

```text
Monitor: payment-sensitive-error-count
Chủ sở hữu: đội payment
Query: dữ liệu giả có access_domain:payment
Người cần tạo/chỉnh: nhóm đã được giao quản lý
Người nhận kết quả: kênh phản ứng được xác nhận
Nội dung message: đủ phục vụ triage, tránh dữ liệu nghiệp vụ chi tiết
Điều cần kiểm tra: query, group-by, mẫu dữ liệu, tiêu đề và link đích
```

Một group-by theo giá trị nhạy cảm có thể đưa giá trị đó vào tên nhóm hoặc thông báo. Vì vậy, kiểm tra cả nội dung kết quả, biến template và nơi nhận; không chỉ kiểm tra ai mở được trang monitor.

Khi tạo monitor cho hệ thống dùng chung, có thể cần tách cảnh báo tổng quan phục vụ nền tảng với cảnh báo chi tiết cho chủ dữ liệu. Đó là lựa chọn thiết kế nội dung và người nhận. Kết quả cuối cùng vẫn cần được xác nhận bằng dữ liệu giả trước khi đưa vào vận hành.

Ngoài thay threshold, hãy xét quyền mute, resolve, sửa notification hoặc thay phạm vi query. Các thao tác này có tác động vận hành khác nhau; nhu cầu nhận cảnh báo không đồng nghĩa cần được thay mọi cấu hình.

## 12. API, service account và scope

Application key gắn với danh tính sở hữu; scope thu hẹp những thao tác key được dùng. Key không cấp được quyền mà chủ sở hữu không có. Tài liệu hiện khuyến nghị dùng PAT hoặc SAT cho integration mới, gồm AI agent và MCP client, thay application key. [API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/)

Service Access Token thuộc service account, yêu cầu scope và có thể cấu hình thời hạn. Hoạt động API được gắn với service account sở hữu thay vì một cá nhân. [Service Access Tokens](https://docs.datadoghq.com/account_management/service-access-tokens/)

Khi lập ma trận cho automation, ghi danh tính thực thi thay vì tên người viết script:

| Mục | Ví dụ giả lập |
| --- | --- |
| Công việc | Đọc trạng thái monitor checkout |
| Danh tính | Service account checkout-reporting |
| Quyền cần | Chỉ những thao tác đọc phục vụ báo cáo |
| Scope | Các API thực sự dùng |
| Phạm vi tài nguyên | Monitor hoặc tài nguyên đã giao |
| Kết quả xuất | Báo cáo không kèm dữ liệu ngoài nhiệm vụ |
| Vòng đời | Chủ sở hữu, thời hạn, cách thu hồi |
| Kiểm tra | Trường hợp được phép và ngoài phạm vi |

Không suy từ việc một lệnh UI thành công sang việc automation chắc chắn có cùng quyền. Nó có thể dùng tài khoản khác, token khác, scope khác hoặc organization khác.

Ngược lại, nếu automation đang dùng credential của tài khoản có quyền rộng, việc script hiện chỉ có một query hẹp chưa chứng minh credential đã bị giới hạn. Query là hành vi hiện tại của chương trình; scope và policy mới giới hạn những gì danh tính đó có thể yêu cầu.

Không đưa secret thật vào bài thực hành, ảnh chụp hay ticket quyền. Sổ kiểm tra chỉ cần loại credential, ID quản lý, chủ sở hữu và scope, không cần nội dung secret.

## 13. Tag dùng làm ranh giới phải được quản lý như một phần của thiết kế

Một policy dựa trên tag phụ thuộc vào dữ liệu khớp tag đó. Nếu nhóm đổi tên service, pipeline làm mất attribute hoặc nguồn mới không thêm tag, phạm vi thực tế có thể khác dự kiến.

Dùng bảng tự soạn để quản lý tag:

| Nội dung | Ví dụ trong tổ chức giả lập |
| --- | --- |
| Key canonical | `access_domain` |
| Giá trị hợp lệ | `checkout`, `payment`, `platform` |
| Chủ quyết định giá trị | Chủ service và nhóm nền tảng |
| Nơi gán | Instrumentation hoặc pipeline đã xác nhận |
| Nguồn kiểm tra | Mẫu logs, spans và metric series |
| Xử lý thiếu tag | Phải có quyết định rõ theo chế độ dữ liệu |
| Xử lý đổi tên | Cập nhật dữ liệu, policy và phép kiểm tra theo kế hoạch |
| Người có thể sửa | Nhóm có quyền thay cấu hình liên quan |

Một dữ liệu có `service:checkout-api` không có nghĩa nó đã có `access_domain:checkout`. Không có quan hệ tự động giữa hai key chỉ vì con người hiểu chúng liên quan.

Tình huống cần kiểm tra:

```text
Bản ghi L1: service=checkout-api, access_domain=checkout
Bản ghi L2: service=checkout-api, thiếu access_domain
Bản ghi L3: service=payment-api, access_domain=checkout
Bản ghi L4: service=payment-api, access_domain=payment
```

L2 kiểm tra dữ liệu chưa được phân loại. L3 kiểm tra sai phân loại. Kết quả policy có thể đúng theo tag nhưng vẫn sai theo ý định nghiệp vụ nếu tag đầu vào sai. Vì thế, xác nhận mapping là một phần của nghiệm thu, không chỉ xác nhận nút cấu hình đã lưu.

Tag xác định quyền nên có giá trị ổn định, dễ kiểm tra. Tránh dùng thông tin cá nhân làm giá trị chỉ để tạo ranh giới. Trong metrics, việc thêm nhiều giá trị chi tiết còn cần được đánh giá cùng thiết kế series và chi phí thu thập.

## 14. Tình huống thiết kế: checkout, payment và nền tảng dùng chung

Giả sử tổ chức có ba nhóm. Mục tiêu là hỗ trợ điều tra nhanh nhưng giới hạn thông tin theo nhiệm vụ.

| Nhóm | Nhiệm vụ | Nhu cầu chính |
| --- | --- | --- |
| Checkout | Vận hành checkout-api | Logs và traces checkout; chỉnh tài nguyên checkout được giao |
| Payment | Vận hành payment-api | Logs và traces payment; xem dữ liệu liên quan của nhóm |
| Platform | Vận hành hạ tầng chung | Số liệu sức khỏe dùng chung, xử lý sự cố nền tảng |
| Contractor | Hỗ trợ xây dashboard | Chỉ các tài nguyên và dữ liệu đã chọn cho công việc |

Không suy từ nhiệm vụ Platform rằng nhóm tự động cần mọi dữ liệu nghiệp vụ payment. Nếu cần quyền rộng để ứng cứu, ghi thành yêu cầu riêng, có người xác nhận và quy trình sử dụng.

Một thiết kế dự kiến có thể được mô tả bằng YAML dùng cho thảo luận:

```yaml
# Mô hình yêu cầu do bài học tự soạn.
# Không phải schema của Datadog API hoặc Terraform.
access_plan:
  checkout_engineer:
    capabilities:
      - investigate_checkout
      - edit_assigned_checkout_monitors
    telemetry:
      logs_domain: checkout
      apm_domain: checkout
      custom_metrics_domain: checkout
    assets:
      checkout_dashboard: edit
      platform_overview: view

  payment_engineer:
    capabilities:
      - investigate_payment
    telemetry:
      logs_domain: payment
      apm_domain: payment
      custom_metrics_domain: payment

  contractor:
    capabilities:
      - view_selected_operational_summary
    telemetry:
      raw_logs: not_required
      raw_traces: not_required
      session_replay: not_required
    assets:
      contractor_summary: view
```

Mẫu tránh đưa credential hoặc ID thật vào bài học. Khi triển khai, phải chuyển từng dòng thành cơ chế được sản phẩm hỗ trợ và kiểm tra lại.

Lập bảng quyết định bổ sung:

| Câu hỏi | Quyết định cần chốt |
| --- | --- |
| Dữ liệu không có access_domain xử lý ra sao? | Chế độ và nơi phát hiện thiếu tag |
| Người ở cả Checkout và Payment nhận quyền nào? | Quyền hợp nhất theo các assignment thực tế |
| Contractor cần sửa dashboard không? | Nếu có, chỉ rõ tài nguyên và loại nội dung được thêm |
| Platform cần nhìn thấy log nghiệp vụ trong sự cố nào? | Nhiệm vụ, người cấp và cách ghi nhận |
| Tài nguyên nào đã có link chia sẻ? | Người nhận, nội dung và vòng đời link |
| Sản phẩm Preview chưa bật xử lý ra sao? | Giới hạn còn lại và phương án phân tách phù hợp |

Một phương án chưa thể đáp ứng toàn bộ yêu cầu vẫn có thể được mô tả rõ. Phần chưa được hỗ trợ phải xuất hiện trong quyết định triển khai, tránh tạo kỳ vọng rằng đã có sự cô lập tuyệt đối.

## 15. Nghiệm thu bằng các trường hợp được phép và bị giới hạn

Để đánh giá chính sách, cần có dữ liệu giả đã biết tồn tại và danh tính kiểm tra có assignment đúng dự kiến. Một query trả về rỗng chưa đủ chứng minh policy đúng: có thể query sai, chọn sai thời gian hoặc dữ liệu chưa được ingest.

Bộ dữ liệu giả lập:

| ID | Loại | access_domain | Mục đích |
| --- | --- | --- | --- |
| L-C | Log | checkout | Trường hợp được phép cho checkout |
| L-P | Log | payment | Trường hợp ngoài phạm vi checkout |
| L-U | Log | Thiếu | Kiểm tra dữ liệu chưa phân loại |
| T-C | Trace | checkout | Mở trace cụ thể được phép |
| T-P | Trace | payment | Mở trực tiếp đối tượng ngoài phạm vi |
| M-C | Custom metric series | checkout | Kiểm tra truy vấn metrics theo loại được hỗ trợ |
| R-C | RUM session giả | Theo mapping ứng dụng đã thống nhất | Kiểm tra RUM và replay riêng |

Với từng trường hợp, ghi expected trước khi quan sát actual:

| Danh tính kiểm tra | Thao tác | Expected | Actual |
| --- | --- | --- | --- |
| CheckoutOnly | Tìm L-C | Xem được | Chưa kiểm tra |
| CheckoutOnly | Tìm L-P hoặc mở link trực tiếp | Không được thấy dữ liệu ngoài phạm vi | Chưa kiểm tra |
| CheckoutOnly | Tìm L-U | Theo quyết định dữ liệu chưa phân loại | Chưa kiểm tra |
| CheckoutOnly | Mở T-C | Xem được trong phạm vi | Chưa kiểm tra |
| CheckoutOnly | Mở T-P | Theo giới hạn APM đã đặt | Chưa kiểm tra |
| CheckoutOnly | Sửa monitor payment | Không được sửa nếu không được giao | Chưa kiểm tra |
| CheckoutAndPayment | Tìm dữ liệu hai nhóm | Theo quyền hợp nhất đã thiết kế | Chưa kiểm tra |
| Contractor | Mở raw logs | Không có nhu cầu được cấp | Chưa kiểm tra |

“Chưa kiểm tra” là trạng thái chủ ý của ví dụ. Bài học không khẳng định đã chạy các kiểm tra này trên tài khoản thật.

Một phép kiểm tra đạt cần lưu:

```text
Danh tính:
Organization và thời điểm:
Toàn bộ role và membership liên quan:
Sản phẩm / đường truy cập:
Policy hoặc resource đang đánh giá:
Dữ liệu giả đã biết tồn tại:
Kết quả mong đợi:
Kết quả quan sát:
Bằng chứng tối thiểu:
Người xác minh:
```

Dùng tài khoản quản trị để xác nhận dữ liệu giả tồn tại và xem cấu hình, sau đó chuyển sang danh tính cần kiểm tra. Không dùng việc quản trị viên xem được dữ liệu để kết luận người dùng giới hạn cũng có trải nghiệm đúng.

## 16. Kiểm tra các đường truy cập liên quan

Một giới hạn dữ liệu cần được đánh giá ở các đường thực sự dùng trong công việc: explorer, link trực tiếp, widget, API và báo cáo. Bộ kiểm tra không cần cố sử dụng mọi tính năng Datadog, nhưng phải bao phủ các đường đang được tổ chức vận hành.

| Đường | Điều cần kiểm tra |
| --- | --- |
| Explorer | Query rộng và query đúng dữ liệu được phép |
| Link trực tiếp | Không phụ thuộc việc đã ẩn danh sách |
| Dashboard hoặc notebook | Các widget và nội dung tĩnh |
| API | Danh tính, scope, dữ liệu trả về |
| Monitor | Phạm vi query và kết quả gửi người nhận |
| Chia sẻ hoặc export | Người nhận và nội dung bản sao |
| Công cụ AI | Danh tính thực thi và nơi hiển thị kết quả |

Với Datadog MCP Server, quyền của kênh MCP được đánh giá cùng role, scope, resource và data restrictions. MCP không cấp thêm quyền vượt quyền Datadog của danh tính đang gọi. [Access Control for MCP](https://docs.datadoghq.com/account_management/rbac/mcp_access/)

Trong bài tập, nếu chatbot dùng credential của service account, phải đánh giá quyền của service account đó. Không chỉ nhìn role của người đang mở cửa sổ chat.

Một tình huống phân tích:

```text
Service account A được phép đọc dữ liệu payment.
Người dùng B không được đọc payment trực tiếp.
Một ứng dụng dùng A để trả lời câu hỏi của B.

Câu hỏi thiết kế:
- Ứng dụng xác định B là ai như thế nào?
- Có kiểm soát người sử dụng ứng dụng và nội dung trả lời không?
- Dữ liệu được lưu hoặc gửi tiếp ở đâu?
- Ai chịu trách nhiệm cho quyền của A?
```

Tình huống minh họa việc cần xem cả nguồn dữ liệu lẫn đầu ra. Không giả định mọi công cụ AI dùng cùng danh tính hay cùng mô hình quyền.

Với sản phẩm AI có dữ liệu riêng, cũng phải đọc giới hạn riêng. Ví dụ Agent Observability phân biệt restriction theo project và application; một số trường hợp có giới hạn cụ thể với spans, annotation queue và managed prompt. [Agent Observability access control](https://docs.datadoghq.com/llm_observability/data_governance/access_control/)

Bài học không mở rộng cấu hình các sản phẩm này. Điểm cần giữ là: quyền đọc của một ứng dụng hoặc agent phải được đánh giá tại danh tính thực thi và nơi kết quả được cung cấp.

## 17. Thay đổi quyền theo từng bước có thể phục hồi

Một thay đổi role dùng chung có thể ảnh hưởng nhiều người. Một thay đổi chế độ dữ liệu có thể làm các nguồn biến mất khỏi màn hình của nhóm trực. Trước khi áp dụng, chuẩn bị phạm vi ảnh hưởng và đường phục hồi cụ thể.

Quy trình đề xuất cho môi trường thực hành:

1. Chốt yêu cầu truy cập bằng ngôn ngữ công việc.
2. Ghi cấu hình hiện tại của các role, resource và data policy liên quan.
3. Xác nhận dữ liệu giả và danh tính dùng để kiểm tra.
4. Chuẩn bị một thay đổi nhỏ có mục tiêu rõ.
5. Kiểm tra cả trường hợp được phép và ngoài phạm vi.
6. Xác nhận các tác vụ điều tra cần thiết vẫn thực hiện được.
7. Ghi kết quả và phần hạn chế còn lại.
8. Mở rộng phạm vi sau khi người chịu trách nhiệm chấp nhận kết quả.

Mẫu thay đổi:

```text
Mục tiêu:
Checkout engineer đọc được logs checkout, không thấy logs payment.

Hiện trạng:
Cần liệt kê tất cả role, restriction query và dataset liên quan.

Thay đổi dự kiến:
Theo cơ chế logs đã được tổ chức lựa chọn.

Tài khoản kiểm tra:
CheckoutOnly, CheckoutAndPayment và quản trị viên xác minh dữ liệu.

Tác vụ cần giữ:
Điều tra lỗi checkout, mở trace và dashboard được giao.

Điều kiện phục hồi:
Nếu tác vụ trực checkout bị mất quyền ngoài thiết kế,
khôi phục cấu hình đã ghi và phân tích nguyên nhân.

Bằng chứng hoàn tất:
Kết quả kiểm tra cùng assignment và thời điểm.
```

Không dùng việc “nút Save thành công” làm tiêu chí nghiệm thu duy nhất. Nó cho biết cấu hình được lưu, chưa chứng minh quyền hiệu lực đúng với ý định.

Khi cần quyền tạm thời trong sự cố, hồ sơ nên có lý do, phạm vi, người chịu trách nhiệm và thời điểm thu hồi hoặc rà soát. Sau sự cố, xác nhận quyền tạm không còn tồn tại qua role khác, membership khác hoặc credential do automation giữ.

## 18. Chẩn đoán khi người dùng nhìn thấy kết quả khác nhau

Hai kỹ sư mở cùng một màn hình nhưng có thể thấy kết quả khác nhau do danh tính, dữ liệu và phạm vi truy vấn. Chẩn đoán có thứ tự giúp tránh mở rộng quyền chỉ để làm biến mất lỗi.

| Triệu chứng | Các khả năng cần kiểm tra |
| --- | --- |
| Không thấy log nào | Thời gian, query, ingest, role, restriction query, dataset, index |
| Thấy checkout nhưng không thấy payment | Có thể đúng theo policy; đối chiếu yêu cầu trước |
| Explorer có dữ liệu nhưng widget rỗng | Query widget, thời gian, nguồn dữ liệu và danh tính |
| UI được nhưng API thất bại | Token owner, scope, site, organization và resource |
| Người dùng thấy rộng hơn dự kiến | Role khác, membership khác, unrestricted access, sai tag |
| Không sửa được dashboard | Permission chức năng và quyền tài nguyên |
| Dữ liệu vẫn xuất hiện trong thông báo | Kiểm tra monitor và nội dung gửi ra |
| Đã bỏ quyền nhưng automation vẫn chạy | Automation có thể dùng danh tính khác |

Một trình tự thực hành:

```text
1. Xác định đúng user hoặc service account.
2. Xác nhận organization và site.
3. Liệt kê role và membership thực tế.
4. Kiểm tra permission cho thao tác.
5. Kiểm tra quyền trên resource.
6. Xác nhận dữ liệu giả tồn tại và có tag đúng.
7. Kiểm tra policy của sản phẩm và chế độ dữ liệu.
8. Kiểm tra scope hoặc điều khiển của kênh gọi.
9. Ghi nguyên nhân, thay đổi tối thiểu và kết quả kiểm tra lại.
```

Tránh xử lý bằng cách gán role Admin cho tài khoản đang gặp vấn đề. Cách đó có thể làm thao tác thành công nhưng không chỉ ra chính xác lớp quyền thiếu, đồng thời thay đổi phạm vi truy cập nhiều hơn nhu cầu.

Nếu nguyên nhân là dữ liệu thiếu tag, việc thêm quyền rộng có thể che đi lỗi phân loại. Nếu nguyên nhân là dữ liệu chưa được thu, tăng permission sẽ không tạo lại dữ liệu. Cần sửa đúng lớp gây vấn đề.

Các thay đổi quyền và cấu hình cần được ghi nhận. Datadog mô tả Audit Trail là nguồn theo dõi các thay đổi như assignment role, permission và cấu hình truy cập. [Governance và auditing](https://docs.datadoghq.com/getting_started/access_for_enterprises/creating_access_policies/#governance-and-auditing)

## 19. Bài thực hành và câu hỏi tự kiểm tra

### Bài tập 1: Tìm quyền cấp rộng hơn dự kiến

Người dùng có hai role:

```text
CheckoutReader: logs_read_data với restriction checkout.
ProductionReader: logs_read_data với restriction production.
```

Yêu cầu nghiệp vụ là chỉ xem checkout production. Hãy giải thích vì sao hai role chưa thể được coi là hai filter bắt buộc cùng đúng. Đề xuất cách ghi một điều kiện đích và các assignment phải kiểm tra.

Kết quả cần nộp: phạm vi mong muốn, phạm vi có thể được cấp từ từng role, dữ liệu giả cho checkout staging và payment production, cùng expected cho mỗi trường hợp.

### Bài tập 2: Phát hiện phần dữ liệu chưa được bảo vệ

Nhóm đã giới hạn traces payment nhưng vẫn có log chứa cùng request context, custom metric theo nhóm nghiệp vụ và một dashboard chia sẻ ra ngoài.

Hãy lập bảng nguồn dữ liệu, danh tính truy cập, nơi dữ liệu xuất hiện và cơ chế cần kiểm tra. Không khẳng định mọi phần đã an toàn chỉ vì trace gốc bị giới hạn.

### Bài tập 3: Đánh giá dữ liệu thiếu tag

Dùng L1–L4 ở mục 13. Xác định kết quả mong muốn cho từng bản ghi ở chiến lược của tổ chức. Ghi riêng trường hợp thiếu tag với trường hợp tag sai. Giải thích vì sao cả hai đều cần được kiểm tra.

### Bài tập 4: Rà soát yêu cầu API

Một automation chỉ cần đọc monitor checkout nhưng đang dùng credential của tài khoản có quyền quản trị. Hãy viết yêu cầu thay đổi gồm danh tính đích, thao tác cần, scope, resource, người sở hữu và phép kiểm tra ngoài phạm vi.

Không tạo credential thật để làm bài. Mục tiêu là mô tả quyền cần thiết và chứng minh kế hoạch kiểm tra đủ cụ thể.

### Câu hỏi tự kiểm tra

| Câu hỏi | Hướng trả lời |
| --- | --- |
| Thêm role hẹp có thu hồi quyền từ role rộng không? | Cần xét toàn bộ quyền được cấp; role được cộng dồn |
| Dashboard có filter team đã là data policy chưa? | Filter hiển thị không đủ chứng minh enforcement |
| Quyền xem replay có đồng nghĩa được sửa RUM app không? | Đây là các thao tác cần quyền riêng |
| Không tìm được trace có chứng minh bị chặn quyền không? | Cần loại trừ thời gian, query, thu thập và retention |
| Giới hạn custom metrics có áp dụng cho mọi metric không? | Đối chiếu loại metric và cơ chế hỗ trợ |
| Chỉ giới hạn editor có ẩn dashboard không? | Quyền chỉnh và quyền xem phải được đánh giá riêng |
| Người nhận thông báo có luôn cùng quyền với người tạo không? | Cần kiểm tra nội dung và đường phân phối |
| Script dùng query hẹp có nghĩa token đã hẹp chưa? | Phải kiểm tra quyền danh tính và scope thực tế |
| Khi đổi tên service cần xem những gì? | Dữ liệu, mapping, policy, resource và phép kiểm tra |

Một hồ sơ hoàn thành bài cần có ít nhất một trường hợp được phép, một trường hợp ngoài phạm vi, một trường hợp thiếu tag và một đường truy cập qua API hoặc widget. Kết quả phải phân biệt expected với actual; phần chưa kiểm tra giữ nguyên trạng thái chưa xác nhận.

## 20. Tài liệu đối chiếu và đầu ra cần lưu

Các nguồn chính thức để kiểm tra cấu hình hiện hành:

- [Access Control](https://docs.datadoghq.com/account_management/rbac/): role, custom role và quyền cộng dồn.
- [Datadog Role Permissions](https://docs.datadoghq.com/account_management/rbac/permissions/): tên quyền và trạng thái thực thi.
- [Creating Access Policies](https://docs.datadoghq.com/getting_started/access_for_enterprises/creating_access_policies/): chọn và kết hợp các cơ chế.
- [Data Access Control](https://docs.datadoghq.com/account_management/rbac/data_access/): dataset, telemetry hỗ trợ và các giới hạn.
- [Protecting Sensitive Data](https://docs.datadoghq.com/getting_started/access_for_enterprises/protecting_sensitive_data/): lựa chọn mô hình giới hạn dữ liệu.
- [Logs RBAC Permissions](https://docs.datadoghq.com/logs/guide/logs-rbac-permissions/): quyền logs và cấu hình legacy.
- [Granular Access Control](https://docs.datadoghq.com/account_management/rbac/granular_access/): giới hạn từng tài nguyên.
- [Shared Dashboards](https://docs.datadoghq.com/dashboards/sharing/shared_dashboards/): đường chia sẻ dữ liệu.
- [API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/): danh tính và scope.
- [Service Access Tokens](https://docs.datadoghq.com/account_management/service-access-tokens/): automation theo service account.
- [Access Control for MCP](https://docs.datadoghq.com/account_management/rbac/mcp_access/): các lớp quyền khi gọi qua MCP.

Lưu ma trận công việc, assignment thực tế, policy được áp dụng, kết quả kiểm tra bằng dữ liệu giả và các giới hạn theo sản phẩm còn tồn tại. Hồ sơ đó giúp người trực biết phạm vi quan sát và giúp người quản trị thay đổi quyền mà không làm mất khả năng điều tra cần thiết.
