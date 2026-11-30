# Tạo dashboard và monitor cho sức khỏe database

Một dashboard database có nhiều biểu đồ vẫn có thể bỏ sót câu hỏi quan trọng: database có phục vụ được ứng dụng không, vấn đề nằm ở instance nào và người trực cần làm gì tiếp theo?

Tương tự, một monitor báo CPU cao chưa chắc đủ để đánh thức đội vận hành. Nó cần phạm vi đúng, dữ liệu đủ mới, điều kiện phản ánh rủi ro và một hành động có thể thực hiện.

Bài học thuộc phần **Cơ sở dữ liệu** của chương trình học Datadog. Bạn sẽ xây dựng một thiết kế dashboard cùng các monitor theo sức khỏe database, kết hợp integration metrics, Database Monitoring, metrics hạ tầng, logs và APM. Mục tiêu là phát hiện vấn đề và đi vào điều tra bằng cùng một ngữ cảnh.

Ví dụ sử dụng PostgreSQL để minh họa. Với MySQL, SQL Server hoặc engine khác, phải thay dữ liệu bằng những metrics, service checks và khả năng được hỗ trợ trong môi trường thực tế.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Chuyển câu hỏi vận hành thành các nhóm widgets và monitor.
- Xác định nguồn, đơn vị, tags và phép tổng hợp của mỗi biểu đồ.
- Thiết kế dashboard đi từ tác động ứng dụng tới instance và truy vấn.
- Chọn metric monitor, integration check monitor hoặc DBM monitor theo dữ liệu.
- Cấu hình cửa sổ đánh giá, grouping, recovery và missing data có chủ đích.
- Viết thông báo có phạm vi, chủ sở hữu và bước điều tra.
- Kiểm chứng query, logic cảnh báo, notification và recovery bằng các bước riêng.

Đây là bài hướng dẫn thiết kế và thực hành trong tài khoản được phép sử dụng. Những ngưỡng ví dụ là dữ liệu học tập, cần được điều chỉnh từ baseline và mục tiêu của hệ thống.

## 2. Định nghĩa sức khỏe bằng khả năng phục vụ

Sức khỏe database có nhiều khía cạnh:

| Khía cạnh | Câu hỏi cần trả lời |
|---|---|
| Khả dụng từ điểm quan sát | Agent hoặc ứng dụng có kết nối và thực hiện hoạt động cần thiết không? |
| Hiệu năng ứng dụng | Request hoặc tác vụ có đáp ứng thời gian mong muốn không? |
| Workload database | Số lần gọi, thời gian thực thi và hoạt động thay đổi ra sao? |
| Contention | Có lock, wait hoặc transaction làm hoạt động khác bị chặn không? |
| Capacity | Connections, CPU, memory và storage còn khoảng an toàn không? |
| Replication và vai trò | Replica có đáp ứng yêu cầu của tác vụ đọc hoặc phục hồi không? |
| Khả năng quan sát | Dữ liệu có đang đến đúng và đủ mới để đánh giá không? |

Một trạng thái xanh chỉ đại diện cho điều kiện đã được kiểm tra.

Ví dụ, check kết nối thành công không chứng minh endpoint checkout nhanh. CPU thấp không loại trừ lock contention. Không có log lỗi không chứng minh pipeline logs đang hoạt động.

Viết phạm vi ngay trên dashboard:

> Dashboard theo dõi database phục vụ checkout production, gồm khả năng kết nối từ Agent, hoạt động và tài nguyên của từng instance. APM và DBM được dùng để điều tra workload liên quan.

Nếu một phần chưa triển khai, ghi rõ phần đó thay vì tạo widget trống rồi gọi cả dashboard là hoàn chỉnh.

## 3. Phân biệt vai trò dashboard và monitor

| Dashboard | Monitor |
|---|---|
| Hỗ trợ con người nhìn bối cảnh và thay đổi theo thời gian | Đánh giá điều kiện tự động theo cấu hình |
| Cho phép đổi biến và khoảng thời gian | Có query, scope và cửa sổ đánh giá riêng |
| Dùng nhiều góc nhìn để tìm giả thuyết | Cần tiêu chí kích hoạt và phục hồi rõ |
| Có thể ưu tiên giá trị tổng hợp hoặc xu hướng | Phải quyết định cách xử lý missing data và nhóm mới |
| Dẫn đến DBM, APM, logs hoặc runbook | Gửi người trực vào ngữ cảnh phù hợp |

Một đường màu đỏ trong dashboard không tự tạo cảnh báo. Một Query Value màu xanh cũng chưa có nghĩa monitor đang OK.

Bộ lọc template trên dashboard chỉ tác động tới widgets được cấu hình sử dụng nó. Nó không tự sửa scope của monitor mà bạn đã tạo từ trước.

Khi một người chọn staging trên dashboard rồi mở monitor production, hai màn hình có thể đang xem hai phạm vi khác nhau. Vì vậy, tiêu đề, tags và liên kết phải giúp người xem nhận ra ngữ cảnh.

## 4. Lập danh mục dữ liệu trước khi bố trí widgets

Với mỗi dữ liệu, tạo một mô tả ngắn:

```text
Câu hỏi vận hành:
Nguồn:
Metric/check hoặc loại dữ liệu:
Instance và vai trò:
Tags có thật:
Đơn vị:
Loại metric:
Phép tổng hợp:
Tần suất/độ trễ:
Điều kiện dữ liệu được kỳ vọng tồn tại:
Chủ sở hữu:
```

Ví dụ:

| Câu hỏi | Nguồn dự kiến | Điều phải xác nhận |
|---|---|---|
| Có kết nối được không? | Database integration service check | Điểm xuất phát, credential và grouping của check |
| Connections tăng không? | Database integration | Phạm vi server/database và tags trạng thái |
| Query đang chờ không? | DBM hoặc activity metrics | Tùy chọn thu và ngữ nghĩa wait |
| Query nào tạo tải? | DBM Query Metrics | Signature, instance và giới hạn collection |
| Tài nguyên có áp lực không? | Host Agent hoặc cloud integration | Đúng database host, không nhầm host chạy collector |
| Ứng dụng có bị ảnh hưởng không? | APM và metrics ứng dụng | Service, env, traffic và instrumentation |
| Có lỗi cụ thể nào? | Database/application logs | Pipeline, timestamp và khả năng truy vấn |

Datadog graph editor cho phép xem metadata như unit, type, interval và tags của metric. Hãy dùng thông tin này khi chọn dữ liệu, thay vì suy đoán ý nghĩa chỉ từ tên. [Dashboard Querying](https://docs.datadoghq.com/dashboards/querying/).

### 4.1. Không dùng CPU của collector làm CPU database

Với managed database, Agent có thể chạy trên một host riêng và kết nối từ xa. Khi đó, system metrics của host Agent không đại diện cho tài nguyên database server.

Đặt nhãn nguồn rõ ràng, chẳng hạn:

- CPU database instance từ cloud integration.
- CPU máy chạy collector.
- Connections từ PostgreSQL integration.
- Query time từ DBM.

Một widget “CPU” không có nguồn và phạm vi dễ dẫn người trực tới sai kết luận.

### 4.2. Không giả định mọi tag có trên mọi nguồn

DBM có thể dùng identity của database, cloud metrics có resource identifier riêng và APM dùng service. Không mặc định một tag tùy chỉnh đã có trên cả ba.

Trước khi tạo biến chung, tìm một điểm dữ liệu của từng nguồn và xem tags thật.

Nếu cần mapping, mô tả mapping đó. Đừng thêm bộ lọc không tồn tại chỉ để mọi query trông giống nhau.

## 5. Thiết kế dashboard theo đường điều tra

Một bố cục phù hợp có thể gồm sáu nhóm:

```text
1. Phạm vi và hướng dẫn
2. Tác động ứng dụng và trạng thái cảnh báo
3. Connections, waits và transactions
4. Tài nguyên và capacity
5. Query workload và replication
6. Logs, thay đổi và đường vào điều tra
```

Thứ tự giúp người trực đi từ “có ảnh hưởng không?” tới “phạm vi và loại vấn đề nào đáng kiểm tra?”.

Không bắt buộc mọi hệ thống có đủ sáu nhóm. Chỉ thêm widget khi có câu hỏi, dữ liệu và hành động tiếp theo.

### 5.1. Nhóm phạm vi và hướng dẫn

Dùng text widget để ghi:

- Mục đích và chủ sở hữu dashboard.
- Engine và loại hosting.
- Ý nghĩa các biến.
- Độ trễ đáng chú ý của nguồn cloud.
- Các phần dữ liệu chưa triển khai.
- Liên kết runbook và DBM/APM phù hợp.

Một người mới tham gia ca trực phải hiểu dashboard đang nói về tập database nào.

### 5.2. Nhóm tác động và cảnh báo

Gợi ý:

| Widget | Mục đích |
|---|---|
| Monitor Summary | Biết monitor hoặc group nào đang có trạng thái cần chú ý |
| Request latency theo service liên quan | Kiểm tra tác động ứng dụng |
| Error rate cùng request volume | Phân biệt lỗi khi có tải với khoảng không hoạt động |
| Check status | Thấy trạng thái kết nối ở điểm quan sát được thiết kế |

Monitor Summary có chế độ xem monitor, group hoặc kết hợp. Với multi alert, xem theo group giúp phân biệt instance bị ảnh hưởng thay vì chỉ nhìn trạng thái tổng của monitor. [Monitor Summary Widget](https://docs.datadoghq.com/dashboards/widgets/monitor_summary/).

Không gắn nhãn “toàn bộ database khỏe” cho một summary chỉ bao gồm ba monitors chưa kiểm tra đủ các khía cạnh.

### 5.3. Nhóm hoạt động và contention

Dùng timeseries cho:

- Connections theo trạng thái hoặc nhóm phù hợp.
- Active waiting queries.
- Tuổi transaction theo dữ liệu có.
- Pool pending ở ứng dụng nếu đã thu.
- Các chỉ số blocking được hỗ trợ.

Đặt các biểu đồ trên cùng trục thời gian để đọc thứ tự phát sinh. Connections tăng sau lock waits có ý nghĩa khác việc số replica tăng trước rồi database hết connection slots.

### 5.4. Nhóm tài nguyên

Chọn dữ liệu đúng hosting:

| Loại | Nội dung cần xem |
|---|---|
| CPU | Mức sử dụng cùng workload hoặc throughput |
| Memory | Available/freeable, swap hoặc dấu hiệu áp lực theo nguồn |
| Storage | Dung lượng trống và tốc độ thay đổi |
| I/O | Latency, IOPS, throughput hoặc queue phù hợp |
| Giới hạn | Cấu hình hoặc capacity của đúng tài nguyên |

Đừng chỉ vẽ một con số phần trăm. Mức trống 10% trên hai volume có kích thước và tốc độ tăng khác nhau tạo rủi ro khác nhau.

### 5.5. Nhóm query workload và replication

DBM giúp đi vào query metrics, samples và ngữ cảnh thực thi khi được cấu hình. Các bảng query không phải bản ghi đầy đủ của mọi lần chạy; giữ giới hạn collection trong cách diễn giải. [Database Monitoring Data Collected](https://docs.datadoghq.com/database_monitoring/data_collected/).

Gợi ý:

- Xu hướng số lần gọi.
- Tổng thời gian theo những chiều phù hợp.
- Đường tới top queries trên đúng instance.
- Replication metrics đúng vai trò và topology.

Không vẽ replication lag cho mọi host mà không biết host nào là replica hoặc metric đó được lấy ở đâu.

### 5.6. Nhóm logs và thay đổi

Nếu có logs, thêm một đường dẫn hoặc widget có phạm vi liên quan, cùng deployment/change context khi nguồn đã được thiết lập.

Giữ timestamp và múi giờ thống nhất. Sự kiện gần thời điểm latency tăng là đầu mối, chưa phải kết luận nguyên nhân.

## 6. Chọn widget theo câu hỏi

| Widget | Phù hợp khi | Điểm phải ghi rõ |
|---|---|---|
| Timeseries | Xem diễn biến và quan hệ thời gian | Scope, unit, rollup và grouping |
| Query Value | Xem một giá trị tổng hợp nổi bật | Last, avg, max hay giá trị nào trong cửa sổ |
| Top List/Table | So instance hoặc workload nổi bật | Tiêu chí xếp hạng và giới hạn kết quả |
| Monitor Summary | Xem trạng thái monitor/group | Bộ lọc monitor và cách hiển thị group |
| Text/Note | Giải thích phạm vi, giới hạn và bước điều tra | Chủ sở hữu và nội dung còn hiệu lực |

Query Value có thể hiển thị giá trị cuối hoặc giá trị tổng hợp trong khoảng; nó không mặc định là phép đo tức thời. Màu điều kiện còn phải dựa trên raw value, dù giao diện tự đổi đơn vị hiển thị. [Query Value Widget](https://docs.datadoghq.com/dashboards/widgets/query_value/).

Ví dụ, widget hiển thị giây sau autoformat không có nghĩa ngưỡng màu luôn nhập bằng giây nếu metric gốc dùng nanosecond.

Timeseries cũng tổng hợp dữ liệu thành các khoảng theo độ phân giải. Khi mở rộng từ 15 phút sang nhiều ngày, các đỉnh ngắn có thể trông khác. [Timeseries Widget](https://docs.datadoghq.com/dashboards/widgets/timeseries/).

### 6.1. Đặt tiêu đề có thể hiểu độc lập

Thay vì:

```text
Connections
CPU
Time
```

Dùng:

```text
PostgreSQL connections theo trạng thái — instance đã chọn
CPU database instance từ cloud — %
Tuổi transaction lớn nhất đã quan sát — giây
```

Nếu widget dùng một time override khác thời gian chung, ghi rõ. Nếu lấy giá trị max trong cửa sổ, đừng gọi nó là “hiện tại”.

### 6.2. Bắt đầu bằng dashboard có sẵn rồi chỉnh có mục đích

Datadog cho phép clone dashboard để tạo bản độc lập và thay widgets theo nhu cầu. Đây là cách khởi đầu hữu ích nếu dashboard integration đã có dữ liệu phù hợp. [Getting Started with Dashboards](https://docs.datadoghq.com/getting_started/dashboards/).

Sau clone:

1. Kiểm tra từng nguồn dữ liệu.
2. Xóa widgets không thuộc phạm vi.
3. Sửa tiêu đề và đơn vị.
4. Thêm ngữ cảnh ứng dụng.
5. Tạo biến phù hợp tags thực tế.
6. Kiểm chứng toàn bộ với một instance đã biết.

Clone thành công không chứng minh mọi widget trong bản mới có dữ liệu đúng.

## 7. Template variables và tính nhất quán phạm vi

Một bộ biến khởi đầu có thể gồm:

- `env`: môi trường.
- `host` hoặc identity phù hợp: database host/instance theo nguồn.
- `db`: database logic khi dữ liệu có chiều này.
- `service`: ứng dụng, chỉ áp dụng ở những nguồn hỗ trợ.

Ví dụ query timeseries cho metrics đã xác nhận có các tags tương ứng:

```text
sum:postgresql.connections{$env,$host} by {state}
```

Đây là query minh họa khi đã tạo các biến `env`, `host` và xác nhận metric có tags cần thiết. Phải xem kết quả tại môi trường thực tế trước khi dùng.

Nếu Agent báo `host` là một identity khác mong đợi, chỉnh thiết kế dựa trên dữ liệu và cấu hình đúng; không coi tên máy collector luôn là database instance.

Template variables chỉ lọc/group những widgets tham chiếu chúng. Các nguồn cũng có quy tắc truy vấn khác nhau; monitor summary hoặc logs cần cấu hình riêng theo loại dữ liệu. [Template Variables](https://docs.datadoghq.com/dashboards/template_variables/).

### 7.1. Kiểm tra biến bằng tài nguyên đối chứng

Chọn hai tài nguyên A và B đã có dữ liệu.

1. Chọn A trong biến.
2. Kiểm tra mọi widget dự kiến chỉ còn phạm vi A.
3. Xác nhận B không bị đưa vào vì query thiếu biến.
4. Thử lại với B.
5. Kiểm tra trạng thái khi chọn một giá trị không có dữ liệu.

Không dùng giá trị `*` để nghiệm thu scope. Nó có thể che lỗi widget chưa dùng biến.

### 7.2. Monitor tags khác tags dữ liệu

Tags của monitor dùng để quản lý monitor, chẳng hạn:

```text
team:payments
env:production
component:database
purpose:health
```

Chúng không tự thêm bộ lọc `env:production` vào query dữ liệu. Query phải có scope tương ứng.

Tương tự, Monitor Summary có thể lọc bằng tags của monitor, trong khi timeseries lọc bằng tags trên metric. Hai cơ chế cần được kiểm tra riêng.

## 8. Chọn bộ monitor tối thiểu có hành động

Một bộ khởi đầu có thể là:

| Mục tiêu | Loại monitor | Người xử lý |
|---|---|---|
| Agent không kết nối được database | Integration check monitor | Đội quản lý database/integration |
| Connections tiến gần ngân sách | Metric monitor | Database và ứng dụng liên quan |
| Active query waits tăng kéo dài | Metric hoặc DBM monitor theo nguồn | Đội database cùng chủ workload |
| Dung lượng còn thấp | Metric monitor từ nguồn storage đúng | Database/platform |
| Replication không đáp ứng yêu cầu | Metric monitor theo topology | Đội quản lý database |
| Dữ liệu giám sát ngừng tới | Monitor theo tín hiệu báo đều phù hợp | Đội observability/platform |

Không cần biến mọi metric thành monitor. Với mỗi monitor, hỏi:

> Khi nhận thông báo này, ai cần thực hiện việc gì và trong bao lâu?

Nếu chưa trả lời được, dữ liệu đó có thể phù hợp với dashboard hoặc báo cáo hơn là paging.

Các mức severity và kênh thông báo nên theo quy trình của tổ chức. Chỉ gửi cảnh báo cấp khẩn khi cần phản ứng khẩn.

## 9. Monitor mẫu 1: kiểm tra kết nối PostgreSQL

Postgres integration có service check `postgres.can_connect`: CRITICAL khi Agent không kết nối được instance được theo dõi, OK khi kết nối được. [Postgres Service Checks](https://docs.datadoghq.com/integrations/postgres/#service-checks).

Phạm vi phát biểu là:

> Từ điểm đặt Agent, bằng cấu hình và credential của check, kết nối tới instance có thành công không?

Nó không trực tiếp chứng minh mọi ứng dụng đều kết nối được từ mọi mạng.

### Cách thiết kế

1. Vào **Monitors → New Monitor → Integration**.
2. Chọn Postgres và service check phù hợp.
3. Giới hạn môi trường cùng instance cần theo dõi.
4. Xác nhận các group thực tế của check.
5. Chọn số lần thất bại liên tiếp để cảnh báo.
6. Chọn số lần thành công liên tiếp để phục hồi.
7. Cấu hình xử lý không còn check và người nhận theo khả năng giao diện.
8. Xem preview rồi lưu trong phạm vi thực hành.

Integration check monitor hỗ trợ điều kiện theo các trạng thái liên tiếp; grouping của integration phải được xác nhận, chẳng hạn các chiều được Postgres check báo. [Integration Monitor](https://docs.datadoghq.com/monitors/types/integration/).

Một phương án học tập là cảnh báo sau 3 CRITICAL liên tiếp và phục hồi sau 2 OK liên tiếp. Đây là ví dụ, không phải khuyến nghị mặc định cho mọi hệ thống.

Nếu chu kỳ check thực tế khác dự kiến, thời gian phát hiện cũng khác. Không gọi “3 lần” là “45 giây” nếu chưa xác nhận chu kỳ và khoảng cách dữ liệu.

### Diễn giải khi lỗi

Các giả thuyết gồm database không sẵn sàng, credential sai, network/TLS gặp lỗi hoặc quyền/cấu hình check thay đổi.

Không đặt thông báo “database đã chết” chỉ từ check này. Viết đúng bằng chứng rồi dẫn người trực tới kiểm tra.

## 10. Monitor mẫu 2: active query waits tăng

Giả sử đã xác nhận:

- `postgresql.active_waiting_queries` đang được thu.
- Các chuỗi được cộng là những nhóm phân tách hợp lệ, không phải bản thu trùng.
- Instance thử có tag `host:db-staging-01`.
- Dữ liệu xuất hiện đều ở mức phù hợp.

Query mẫu:

```text
avg(last_5m):sum:postgresql.active_waiting_queries{env:staging,host:db-staging-01} by {host} > 5
```

Cách đọc:

- Scope giới hạn staging và host đã nêu.
- `sum` tổng hợp các chuỗi trong mỗi group host.
- `avg(last_5m)` đánh giá giá trị trung bình trong 5 phút.
- Điều kiện ví dụ là lớn hơn 5.

Điều kiện này **không** có nghĩa mọi điểm trong 5 phút đều lớn hơn 5. Nếu mục đích là “tất cả các điểm đều cao”, phải chọn phép đánh giá phản ánh mục đích đó và xem dữ liệu có đủ hay không.

Ngưỡng 5 là ví dụ học tập. Tài nguyên nhỏ và lớn, tải tương tác và batch có baseline khác nhau.

### Không cộng gauge qua thời gian như đếm giao dịch

Metric này là gauge về số query tại lúc quan sát. Cộng các điểm qua một cửa sổ không tự tạo ra số query duy nhất đã chờ.

Đừng viết thông báo:

> Có đúng 500 truy vấn riêng biệt bị chặn.

nếu monitor chỉ tổng hợp snapshots.

### Hướng điều tra

Thông báo nên dẫn tới:

1. Đúng instance và khoảng cảnh báo.
2. Wait types và active connections.
3. Blocking activity.
4. Transaction đang giữ tài nguyên.
5. Pool và tác động ứng dụng.

Waits cao cần được phân loại. Nó chưa tự chứng minh tăng CPU hoặc tăng connections sẽ giải quyết được vấn đề.

## 11. Monitor mẫu 3: connection utilization và storage

### 11.1. Connections: xác nhận mẫu số trước

Có thể dùng metric fraction được integration cung cấp nếu phù hợp câu hỏi. Nếu tự tính, phải xác nhận phạm vi numerator/denominator.

Một mô hình khái niệm:

```text
Connection utilization
  = connections thuộc phạm vi đã chọn
    / giới hạn tương ứng cùng phạm vi
```

Những điều cần tránh:

- Cộng `max_connections` lặp theo nhiều database logic.
- Dùng số connections của một database làm số connections toàn server.
- Trộn writer với replica.
- Bỏ qua reserved slots hoặc ngân sách cho client khác.
- So fraction 0,85 với ngưỡng nhập nhầm là 85.

Ví dụ thiết kế từ metric fraction đã xác minh:

| Thuộc tính | Giá trị minh họa |
|---|---|
| Cửa sổ | Trung bình 10 phút |
| Warning | Trên 0,75 |
| Alert | Trên 0,85 |
| Recovery cho alert | Về hoặc dưới 0,75 nếu điều kiện là `>` |
| Group | Instance phù hợp dữ liệu |
| Hành động | Xem nguồn connections, pool và workload |

Các số minh họa cần thay bằng ngân sách thật. Nếu một instance có nhiều pool và rollout chồng phiên bản, cần kiểm tra capacity trước khi chỉ tăng giới hạn.

### 11.2. Storage: tách mức khẩn và xu hướng

Một monitor dung lượng nên biết metric là dung lượng trống, đã dùng, tỷ lệ hay giới hạn logic.

Ví dụ định nghĩa:

- Monitor khẩn: dung lượng trống dưới mức đội vận hành cần để xử lý an toàn.
- Monitor xu hướng: dự báo hoặc tốc độ tăng cho thấy cần lập kế hoạch mở rộng.

Chọn dữ liệu đúng volume hoặc managed instance. `postgresql.database_size` là kích thước database, không trực tiếp cho biết filesystem còn bao nhiêu chỗ.

Không dùng ngưỡng “10%” mà không xem giá trị tuyệt đối và tốc độ tăng. Cũng đừng coi một đường storage tự mở rộng là vô hạn; xem giới hạn và thời gian phản ứng thực tế của dịch vụ.

## 12. Monitor mẫu 4: DBM waiting hoặc long running queries

Nếu đã có DBM data phù hợp:

1. Vào **Monitors → New Monitor → Database Monitoring**.
2. Chọn tình huống có sẵn như Waiting Queries hoặc Long Running Queries, hoặc chọn dữ liệu cần dùng.
3. Giới hạn engine, instance, môi trường và các facets có thật.
4. Xác nhận đối tượng đang được đếm hoặc tổng hợp.
5. Chọn cửa sổ và grouping theo người xử lý.
6. Xem lịch sử cùng evaluated data.
7. Viết hành động điều tra rồi cấu hình trạng thái thiếu dữ liệu.

DBM monitor có thể đánh giá Query Samples hoặc Explain Plans theo cấu hình; không xem count từ snapshots như tổng mọi lần thực thi query. [Database Monitoring Monitor](https://docs.datadoghq.com/monitors/types/database_monitoring/).

### 12.1. Metric waits và DBM monitor không luôn cùng câu hỏi

Một metric gauge có thể mô tả số hoạt động chờ tại lúc check. Một DBM monitor có thể dựa trên tập samples và các facets được chọn.

Hai monitor có thể cùng giúp phát hiện contention nhưng không bắt buộc trả cùng giá trị. Trước khi so, kiểm tra nguồn, cách thu và phép tính.

Chỉ giữ cả hai khi chúng có mục đích khác nhau rõ ràng. Nếu cả hai tạo cùng một thông báo cho cùng người trực mà không thêm thông tin, xem lại thiết kế để giảm trùng lặp.

### 12.2. Query signature cần vòng đời quản lý

Nếu monitor gắn một signature cụ thể, cấu trúc SQL đổi sau rollout có thể tạo identity query khác.

Theo dõi thay đổi đó trong quy trình phát hành. Sự vắng mặt của signature cũ có thể do workload đổi, collection thay đổi hoặc query được thay thế; chưa đủ để gọi là tối ưu thành công.

Với cảnh báo sức khỏe toàn instance, tránh chia nhỏ theo mọi signature nếu người trực thực tế xử lý theo instance.

## 13. Cửa sổ đánh giá, grouping và recovery

### 13.1. Space aggregation khác time aggregation

Metric monitor có thể tổng hợp giữa các chuỗi và trong cửa sổ thời gian. Avg, min, max hoặc sum tạo ý nghĩa khác nhau. [Metric Monitor](https://docs.datadoghq.com/monitors/types/metric/).

Ví dụ:

| Điều kiện | Ý nghĩa cần hiểu |
|---|---|
| Avg trong 5 phút cao | Trung bình cửa sổ vượt ngưỡng |
| Max trong 5 phút cao | Có giá trị cao trong cửa sổ |
| Min trong 5 phút cao | Các giá trị được đánh giá đều ở phía cao |
| Sum count trong cửa sổ | Tổng hoạt động theo cách metric count được xử lý |

Một avg toàn fleet có thể che instance xấu. Một max có thể quá nhạy với spike ngắn. Chọn theo rủi ro và hành động.

### 13.2. Simple alert và multi alert

| Cách | Phù hợp khi | Rủi ro |
|---|---|---|
| Một trạng thái cho phạm vi chung | Đội xử lý theo tổng workload | Instance xấu có thể bị che nếu tổng hợp không phù hợp |
| Multi alert theo instance | Mỗi instance cần điều tra riêng | Nhiều group có thể tạo nhiều notifications |
| Group thêm database/user | Trách nhiệm hoặc vấn đề cần phân biệt tới mức đó | Tăng số group và độ khó quản lý |

Group chỉ theo chiều dữ liệu tồn tại và giúp hành động. Không thêm user, app, query signature cùng mọi tag chỉ vì sản phẩm cho phép.

### 13.3. Recovery threshold giảm dao động

Với một metric monitor alert khi `value > 0,85`, có thể chọn recovery ở `value <= 0,75` để tạo khoảng phân biệt giữa kích hoạt và phục hồi.

Recovery threshold là điều kiện bổ sung để chuyển khỏi trạng thái cảnh báo; không phải một phép đo database đã hồi phục về mọi mặt. [Recovery Thresholds](https://docs.datadoghq.com/monitors/guide/recovery-thresholds/).

Đối với check monitor, có thể dùng số lần OK liên tiếp. Với loại monitor khác, dùng các tùy chọn được hỗ trợ thay vì mặc định mọi loại đều có cùng cơ chế recovery.

Sau cảnh báo database, vẫn kiểm tra request, backlog hoặc workload còn tồn đọng. Metric về dưới ngưỡng chưa chắc người dùng đã hết lỗi.

## 14. Dữ liệu thiếu và dữ liệu đến chậm

### 14.1. Zero khác missing

| Trạng thái | Cách hiểu |
|---|---|
| Giá trị 0 | Nguồn đã báo một giá trị bằng 0 |
| Không có điểm | Chưa đủ kết luận về giá trị thực |
| Không có nhóm | Query không tìm được group để đánh giá |
| Dữ liệu đến trễ | Cửa sổ gần hiện tại có thể chưa hoàn chỉnh |

Không thêm `default_zero()` cho mọi metric để làm dashboard đẹp. Với dung lượng hoặc CPU, thiếu dữ liệu bị đổi thành 0 có thể tạo cảnh báo hoặc trạng thái khỏe sai ý nghĩa.

Các hàm interpolation/default zero thay đổi cách biểu diễn hoặc đánh giá khoảng trống; chúng không khôi phục phép đo chưa được thu. [Interpolation](https://docs.datadoghq.com/dashboards/functions/interpolation/).

### 14.2. Chọn missing-data behavior theo kỳ vọng

Ví dụ:

- Metric collection báo đều từ instance luôn hoạt động: thiếu dữ liệu cần điều tra.
- Samples về query chậm: không có sample khớp có thể là bình thường.
- Replica chỉ hoạt động theo lịch: cần scope và kỳ vọng phù hợp lịch đó.
- Instance đã ngừng theo kế hoạch: kiểm tra quy trình vòng đời và downtime.

Các tùy chọn như Show NO DATA, notify, giữ trạng thái hoặc coi là zero phụ thuộc loại monitor và cấu hình. Chọn bằng câu mô tả mong muốn trước, rồi đối chiếu UI. [Configure Monitors](https://docs.datadoghq.com/monitors/configuration/).

Monitor mới chưa từng nhận một group không tự chứng minh việc missing-data alert sẽ phát hiện mọi instance chưa được onboard. Cần một inventory hoặc danh sách mục tiêu để xác nhận coverage.

### 14.3. Evaluation delay khác new group delay

- **Evaluation delay:** lùi thời điểm đánh giá để chờ dữ liệu đến.
- **New group delay:** trì hoãn đánh giá nhóm mới trong khoảng được cấu hình.

Ví dụ, với delay 10 phút và cửa sổ 5 phút, tại 10:30 monitor nhìn khoảng 10:15–10:20. Đây là ví dụ số học để hiểu độ trễ phát hiện.

Với cloud metrics, tham khảo độ trễ nguồn và xem khoảng dữ liệu thực tế. Không lấy cấu hình của Agent metrics áp dụng cho mọi crawler metric.

### 14.4. Require full window cần phù hợp độ thưa

Nếu dữ liệu thưa mà yêu cầu cửa sổ đầy đủ, một số lần đánh giá có thể bị bỏ qua. Kiểm tra source data và evaluated data để thấy monitor thực sự đánh giá được gì. [Troubleshooting No Data in Monitors](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/).

Không tăng hàng loạt delay để che lỗi collection. Trước hết xác nhận dữ liệu có tại nguồn và đường thu đang hoạt động.

## 15. Viết thông báo để người trực bắt đầu được ngay

Một thông báo nên trả lời:

1. Điều gì vượt điều kiện?
2. Instance và môi trường nào?
3. Trong cửa sổ nào?
4. Tác động hoặc rủi ro là gì?
5. Bắt đầu kiểm tra ở đâu?
6. Ai chịu trách nhiệm?
7. Khi nào coi là phục hồi?

Ví dụ nội dung cho monitor được group theo host:

```text
{{#is_alert}}
Database active waits vượt điều kiện trên {{host.name}}.
Giá trị đánh giá: {{value}}. Ngưỡng: {{threshold}}.

Kiểm tra:
1. Xác nhận instance và khoảng thời gian.
2. Mở active connections và blocking activity.
3. Đối chiếu pool pending, request errors và transaction kéo dài.

Dashboard: <DASHBOARD_URL>
Runbook: <RUNBOOK_URL>
Chủ sở hữu: đội database và service liên quan.
{{/is_alert}}

{{#is_recovery}}
Điều kiện active waits đã phục hồi trên {{host.name}}.
Xác nhận thêm request thành công và backlog được xử lý.
{{/is_recovery}}

{{#is_no_data}}
Chưa đủ dữ liệu để đánh giá điều kiện.
Kiểm tra Agent/check, tags và độ mới của dữ liệu.
{{/is_no_data}}
```

Các URL là chỗ giữ cần thay bằng tài nguyên thật. Các tag variables phải được kiểm tra theo group monitor thực tế; không giả định một biến host luôn có trong mọi loại monitor.

Datadog hỗ trợ variables, conditional blocks và cấu hình người nhận để tạo thông báo có ngữ cảnh. [Monitor Notifications](https://docs.datadoghq.com/monitors/notify/).

Người nhận phải được chọn theo cơ chế và tên đích hợp lệ của tổ chức. Ghi tên đội trong văn bản chưa bảo đảm notification đã được định tuyến đến đội đó.

Không đưa hành động “kill blocker” hay “restart database” làm bước mặc định. Hướng dẫn người trực xác minh phạm vi và tác động trước khi can thiệp.

## 16. Kiểm chứng dashboard và monitor theo bốn lớp

### 16.1. Kiểm chứng dữ liệu

Với mỗi widget/monitor:

- Query có điểm dữ liệu thật không?
- Tags và instance có đúng không?
- Đơn vị và loại metric có đúng không?
- Có hai collector hoặc nguồn trùng đang được cộng không?
- Timestamp và độ trễ có phù hợp không?

So ít nhất một tài nguyên dương tính với một tài nguyên đối chứng. Một query trả dữ liệu chưa đủ chứng minh scope.

### 16.2. Kiểm chứng logic đánh giá

Dùng preview để xem monitor đã tính giá trị và chuyển trạng thái thế nào trên lịch sử có sẵn.

Datadog tách Source Data và Evaluated Data; phần evaluated cho thấy tác động của query, ngưỡng và logic đánh giá, không chỉ biểu đồ nguồn. [Monitor Configuration Preview](https://docs.datadoghq.com/monitors/configuration/#preview-graphs).

Chọn các đoạn biết trước:

| Kịch bản | Kết quả cần xác nhận |
|---|---|
| Bình thường | Không tạo cảnh báo sai |
| Vượt điều kiện | Đúng group chuyển trạng thái |
| Về vùng recovery | Phục hồi theo thiết kế |
| Thiếu dữ liệu | Trạng thái và thông báo đúng kỳ vọng |
| Nhóm mới | Delay và phạm vi được áp dụng đúng |
| Một instance xấu trong nhiều instance | Không bị che bởi phép tổng hợp |

Không chỉ kéo ngưỡng để biểu đồ “có màu đỏ”. Giữ lý do chọn ngưỡng và đánh giá lịch sử hợp lý.

### 16.3. Kiểm chứng notification

Test Notifications giúp kiểm tra nội dung và đường gửi. Nó không chứng minh metric đã vượt ngưỡng hoặc monitor phát hiện được sự cố thật.

Khi làm bài trong môi trường được phép gửi thông báo thử, chọn đích test phù hợp, xác nhận người nhận và nhãn thử. Không gửi vào kênh trực production chỉ để kiểm tra định dạng.

Kiểm tra link, variables, ALERT, RECOVERY và NO DATA. Một nội dung đẹp nhưng link mở sai instance vẫn không đạt yêu cầu.

### 16.4. Kiểm chứng vận hành

Trong môi trường thực hành, dùng dữ liệu lịch sử hoặc tình huống kiểm soát phù hợp để kiểm tra toàn bộ đường.

Không tạo sự cố production bằng cách làm đầy disk, cạn connections hoặc giữ lock để ép cảnh báo. Có thể sử dụng monitor thử giới hạn scope và ngưỡng test riêng rồi ghi rõ kết quả cùng cách hoàn nguyên.

Tách các trạng thái báo cáo:

```text
Query có dữ liệu:
Logic đã xem bằng preview:
Notification đã test:
Đã kiểm chứng điều kiện thực tế:
Recovery đã kiểm chứng:
Phần chưa kiểm chứng:
```

Không ghi “monitor đã được test đầy đủ” nếu chỉ hoàn thành một trong các dòng.

## 17. Bảo trì, downtime và coverage

### 17.1. Downtime không làm database khỏe

Downtime dùng để im thông báo trong phạm vi và thời gian được chọn, nhưng không ngăn monitor chuyển trạng thái. [Datadog Downtimes](https://docs.datadoghq.com/monitors/downtimes/).

Khi bảo trì:

- Chọn đúng monitor và group.
- Có thời điểm kết thúc rõ ràng.
- Xem preview phạm vi bị ảnh hưởng.
- Giữ khả năng xem trạng thái và dữ liệu.
- Sau bảo trì, xác nhận collection và monitor hoạt động trở lại.

Không mute toàn bộ database monitors vô thời hạn vì một sự cố gây nhiều cảnh báo.

### 17.2. Manual resolve không phải bằng chứng xử lý xong

Resolve thủ công có thể đổi trạng thái hiện tại; lần đánh giá tiếp theo vẫn dựa trên dữ liệu. Nó không sửa metric, query hay database. [Monitor Status Page](https://docs.datadoghq.com/monitors/status/).

Khi đóng sự cố, ghi bằng chứng phục hồi thực tế, không chỉ trạng thái đã được người dùng đặt về OK.

### 17.3. Coverage cần inventory

Lập bảng database mục tiêu:

| Instance | Vai trò | Integration | DBM | Dashboard | Monitor cốt lõi | Chủ sở hữu |
|---|---|---|---|---|---|---|
| Writer A | Ghi | Đã xác nhận | Đã xác nhận | Có | Có, đã kiểm chứng | Đội A |
| Replica B | Đọc | Đã xác nhận | Theo nhu cầu | Có | Đúng topology | Đội A |
| Instance C | Mới onboard | Chưa kiểm chứng | Chưa triển khai | Chưa | Chưa | Đội B |

Một Monitor Summary không biết instance C tồn tại nếu nó chưa nằm trong dữ liệu hoặc phạm vi theo dõi. Inventory giúp phát hiện khoảng trống đó.

Khi đổi hostname, endpoint, tags hoặc topology, kiểm tra lại scope. Khi xóa instance, kiểm tra monitor/group còn lại thay vì chỉ để alerts cũ tồn tại.

## 18. Tình huống: dashboard xanh nhưng người dùng vẫn lỗi

Giả sử dashboard ban đầu chỉ có CPU, memory và một Query Value connections. Ba widget đều màu xanh.

Trong khi đó, checkout có nhiều timeout.

Nhóm bổ sung ngữ cảnh:

1. Xác nhận CPU thuộc đúng database.
2. Thêm request errors và pool pending.
3. Xem active waits, transaction và blocking.
4. Mở DBM trên đúng writer.
5. Đối chiếu phiên bản cùng thời điểm rollout.

Họ phát hiện một transaction giữ tài nguyên làm các request chờ. CPU thấp là kết quả hợp lý vì nhiều hoạt động không tiến triển.

### Thiết kế sau điều tra

| Thành phần | Thay đổi |
|---|---|
| Dashboard | Thêm tác động ứng dụng, waits và đường vào blocking |
| Monitor | Điều kiện active waits có baseline và hành động |
| Notification | Dẫn tới instance, pool và transaction |
| Coverage | Xác nhận cả writer và replicas có monitor đúng vai trò |
| Kiểm chứng | Xem lại lịch sử sự cố và trạng thái recovery |

Nhóm không thêm cảnh báo cho mọi chỉ số vừa tìm thấy. Họ chọn những tín hiệu giúp phát hiện sớm và có người phản ứng rõ.

Sau khắc phục, kiểm tra request thành công, pool hết pending và workload tồn đọng được xử lý. Một metric trở về ngưỡng chưa thay thế các bằng chứng đó.

## 19. Bài thực hành và tiêu chí hoàn thành

### Nhiệm vụ

Chọn một database staging hoặc một tập dữ liệu đã được phép dùng.

1. Viết phạm vi và mục đích dashboard.
2. Lập danh mục nguồn, units và tags.
3. Clone dashboard có sẵn hoặc tạo dashboard theo các nhóm đã chọn.
4. Thêm ít nhất một đường đi từ tổng quan tới DBM/APM/logs phù hợp.
5. Kiểm tra template variables bằng hai tài nguyên.
6. Thiết kế một integration check monitor.
7. Thiết kế một metric monitor có scope và phép tính được giải thích.
8. Nếu có DBM, thiết kế một monitor theo dữ liệu hỗ trợ.
9. Ghi warning/alert/recovery và missing-data behavior.
10. Viết notification cùng owner, links và bước điều tra.
11. Kiểm chứng dữ liệu, preview, notification và recovery theo phạm vi cho phép.
12. Lập bảng coverage cùng những phần chưa hoàn thành.

Nếu chưa có tài khoản hoặc môi trường, làm bản thiết kế và giữ trạng thái “chưa triển khai/chưa kiểm chứng”. Không ghi đã tạo monitor khi mới có query trong tài liệu.

### Mẫu hồ sơ monitor

```text
Tên và mục đích:
Database/engine/hosting:
Loại monitor:
Nguồn và query:
Scope:
Group:
Đơn vị và phép tổng hợp:
Cửa sổ đánh giá:
Độ trễ dữ liệu/evaluation delay:
New group behavior nếu có:
Warning:
Alert:
Recovery:
Missing-data behavior:
Owner và notification destination:
Dashboard/runbook:
Bằng chứng dữ liệu:
Bằng chứng logic:
Notification test:
Recovery test:
Giới hạn/chưa kiểm chứng:
Ngày và người xem lại:
```

### Tiêu chí hoàn thành

Bài thực hành đạt yêu cầu khi:

- Mỗi widget trả lời một câu hỏi cụ thể.
- Nguồn hạ tầng và database được phân biệt đúng.
- Scope thống nhất, biến dashboard có tác dụng thật.
- Monitor có query riêng, không phụ thuộc việc người xem đang chọn gì trên dashboard.
- Đơn vị, grouping và cửa sổ đánh giá được giải thích.
- Missing data không bị nhầm với zero hoặc trạng thái khỏe.
- Notification mở được đúng ngữ cảnh và có người chịu trách nhiệm.
- Preview, gửi thử và kiểm chứng điều kiện được ghi thành các bằng chứng riêng.
- Coverage cho biết tài nguyên nào còn chưa được bảo vệ.

Kết quả là một dashboard hỗ trợ điều tra và một bộ monitor có thể vận hành: biết điều gì được theo dõi, tại đâu, khi nào cần hành động và bằng chứng nào xác nhận hệ thống đã phục hồi.
