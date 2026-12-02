# Phân biệt integration metrics và Database Monitoring

Một dashboard cho thấy database có 120 kết nối, cache hit ratio ổn định và CPU đang tăng. Những dữ liệu đó giúp xác định hệ thống đang có áp lực, nhưng chưa trả lời được truy vấn nào tạo ra áp lực, truy vấn chậm vì đâu hoặc ứng dụng nào đang đóng góp nhiều tải nhất.

Datadog cung cấp cả **integration metrics** và **Database Monitoring**, thường viết tắt là **DBM**. Hai khái niệm có liên quan: DBM sử dụng khả năng của integration và bổ sung dữ liệu cùng quy trình phân tích chuyên sâu ở mức truy vấn. Chúng không phải hai hệ thống hoàn toàn tách rời, cũng không phải hai tên gọi của cùng một bộ biểu đồ.

Bài học thuộc phần **Cơ sở dữ liệu** của chương trình học Datadog. Bạn sẽ phân biệt phạm vi của từng lớp dữ liệu, chọn công cụ theo câu hỏi vận hành và phối hợp chúng với APM traces, logs cùng metrics hạ tầng để điều tra lỗi hoặc độ trễ.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Giải thích integration metrics cho biết gì về sức khỏe database.
- Phân biệt metrics tổng thể với query metrics, query samples và explain plans.
- Nhận biết việc cài database integration chưa chứng minh DBM đã được cấu hình đầy đủ.
- Chọn giữa integration metrics, DBM, APM và logs theo câu hỏi cần trả lời.
- Đọc dữ liệu truy vấn có xét normalization, sampling và phạm vi được thu.
- Lập một bài thử để nghiệm thu từng lớp dữ liệu mà không thay đổi đồng thời quá nhiều cấu hình.

Ví dụ chủ yếu dùng PostgreSQL để giữ ngữ cảnh nhất quán. Cách thiết lập, metric và khả năng DBM phải được đối chiếu riêng với engine, phiên bản, kiểu hosting và Agent thực tế.

## 2. Integration metrics là gì?

Database integration là thành phần kết nối với database hoặc nguồn dữ liệu tương ứng để thu các phép đo được hỗ trợ.

Những nhóm dữ liệu thường cần quan tâm gồm:

| Nhóm | Câu hỏi vận hành |
|---|---|
| Connections và sessions | Số kết nối đang tăng hay gần giới hạn? |
| Transactions hoặc hoạt động chung | Lưu lượng hoặc nhịp hoạt động thay đổi như thế nào? |
| Cache, buffer hoặc bộ nhớ nội bộ | Hành vi sử dụng dữ liệu và cache có thay đổi không? |
| Locks, waits hoặc deadlocks được hỗ trợ | Có dấu hiệu tranh chấp tài nguyên không? |
| Replication | Replica có theo kịp hay đang trễ? |
| Storage và trạng thái database | Dung lượng hoặc tình trạng nội bộ có bất thường không? |

Không phải mọi integration đều có toàn bộ các nhóm trên với cùng mức chi tiết. Một số metrics cần quyền, cấu hình hoặc tùy chọn thu thập bổ sung.

Với PostgreSQL, tài liệu phân biệt rõ standard Agent integration và Database Monitoring. Standard integration cung cấp metrics sức khỏe, hiệu năng để dùng với dashboard và monitor; DBM bổ sung các khả năng phân tích truy vấn. [Postgres integration](https://docs.datadoghq.com/integrations/postgres/).

### 2.1. Integration metrics hữu ích cho phát hiện vấn đề

Ví dụ, bạn có thể tạo dashboard để theo dõi:

- Số kết nối theo môi trường và database instance.
- Tốc độ giao dịch hoặc hoạt động của hệ thống.
- Dấu hiệu replication lag theo khả năng của engine.
- Sức khỏe database cùng CPU, memory hoặc disk từ nguồn hạ tầng.
- Trạng thái check và lỗi thu thập.

Nếu số kết nối tăng đột biến sau rollout, integration metrics giúp phát hiện thời điểm thay đổi và tài nguyên liên quan.

Tuy nhiên, một con số kết nối không tự cho biết mỗi kết nối đang chạy câu SQL nào. Một metric về lock tổng thể cũng không nhất thiết cho biết đầy đủ quan hệ truy vấn đang chặn truy vấn nào.

### 2.2. Database metrics khác host metrics và cloud metrics

Ba nguồn có thể cùng xuất hiện trong dashboard:

```text
Host Agent:
  CPU, memory, disk, network của host có Agent

Cloud integration:
  các phép đo do nhà cung cấp cloud công bố

Database integration:
  các phép đo nội bộ mà database cung cấp cho check
```

Đối với database được quản lý trên cloud, Agent chạy ở máy khác không đo trực tiếp CPU của máy chủ database như thể nó được cài trên máy chủ đó. Metrics hệ thống của managed database cần nguồn phù hợp, chẳng hạn cloud integration.

Ghi rõ nguồn của mỗi biểu đồ. Một widget mang tiêu đề “Database CPU” nhưng lấy CPU của máy chạy Agent từ xa sẽ dẫn đến kết luận sai.

## 3. Database Monitoring bổ sung điều gì?

DBM tập trung vào khả năng quan sát database ở mức truy vấn và hoạt động thực thi. Trang tổng quan mô tả những dữ liệu như hiệu năng truy vấn theo lịch sử, query samples, explain plans và ngữ cảnh database; hỗ trợ phụ thuộc engine và hình thức triển khai. [Database Monitoring](https://docs.datadoghq.com/database_monitoring/).

Các câu hỏi điển hình là:

- Nhóm truy vấn nào chiếm nhiều thời gian database nhất?
- Một truy vấn chậm lên từ lúc nào?
- Mức gọi tăng hay thời gian mỗi lần chạy tăng?
- Trong thời điểm sự cố, database đang chạy hoặc chờ điều gì?
- Có plan nào cần được so sánh để giải thích thay đổi hiệu năng?
- Với cấu hình liên kết phù hợp, ứng dụng nào đang tạo workload liên quan?

### 3.1. DBM không chỉ là thêm vài widgets

Một dashboard metrics tổng thể có thể cho thấy “database bận hơn”. DBM cung cấp cách đi sâu vào nhóm truy vấn, mẫu thực thi và thông tin liên quan.

Ví dụ, với cùng một thời điểm CPU tăng:

| Chỉ có dữ liệu tổng thể | Có thêm dữ liệu theo truy vấn |
|---|---|
| Biết CPU tăng và hoạt động database tăng | Xác định nhóm truy vấn nào tăng số lần gọi |
| Biết độ trễ chung tăng | Kiểm tra nhóm truy vấn nào thay đổi latency |
| Biết có dấu hiệu chờ hoặc khóa | Tìm ngữ cảnh hoạt động và blocking theo hỗ trợ |
| Biết sự cố bắt đầu gần rollout | Đối chiếu workload, dịch vụ gọi và query pattern liên quan |

DBM vẫn cần kết hợp các dữ liệu khác để kết luận nguyên nhân. Một truy vấn có total time cao có thể là hệ quả của lưu lượng tăng hợp lệ, chưa chắc là một truy vấn cần sửa.

### 3.2. DBM sử dụng cả lớp integration metrics

Khi cấu hình DBM, Agent thu các metrics của integration tương ứng cùng dữ liệu hiệu năng truy vấn. Những metrics này có thể được sử dụng trong dashboard hoặc monitor như các metrics Datadog khác. [Database Monitoring Data Collected](https://docs.datadoghq.com/database_monitoring/data_collected/).

Vì vậy, cách hiểu phù hợp là:

```text
Integration metrics:
  lớp dữ liệu sức khỏe và hoạt động database

DBM:
  sử dụng lớp integration
  + dữ liệu và góc nhìn chuyên sâu theo truy vấn
  + trải nghiệm điều tra database
```

Không cần dựng một bộ thu integration trùng lặp chỉ vì bật DBM. Cần xem cấu hình thực tế để tránh hai Agent cùng thu một instance ngoài dự định.

## 4. So sánh theo câu hỏi cần trả lời

| Nội dung | Integration metrics | Database Monitoring |
|---|---|---|
| Trọng tâm | Sức khỏe và hoạt động database theo các phép đo được hỗ trợ | Hiệu năng và hoạt động theo truy vấn cùng ngữ cảnh database |
| Đối tượng thường xem | Instance, database, tài nguyên hoặc nhóm được gắn tag | Instance, normalized query, hoạt động và mẫu truy vấn |
| Ví dụ câu hỏi | “Connections có tăng không?” | “Nhóm query nào tạo nhiều thời gian thực thi?” |
| Phân tích xu hướng chung | Phù hợp | Có thể kết hợp cùng dữ liệu truy vấn |
| Mẫu thực thi cụ thể | Không phải mục tiêu chính của metrics tổng thể | Query samples theo khả năng và cơ chế thu |
| Explain plans | Không suy ra chỉ từ việc có metrics | Có khả năng thu theo engine, quyền và cấu hình |
| Điều kiện cấu hình | Kết nối, quyền và tùy chọn của standard integration | Thêm các yêu cầu DBM theo engine/hosting |
| Liên hệ request ứng dụng | Cần APM hoặc bằng chứng bổ sung | Có thể liên kết với APM khi cấu hình phù hợp |
| Mức đầy đủ | Phụ thuộc nguồn và tùy chọn thu metrics | Phụ thuộc thống kê nguồn, phạm vi chọn và sampling |

Bảng không có nghĩa standard integration tuyệt đối không thể tạo một metric liên quan đến query. Một số integration hoặc custom queries có thể lấy những thống kê do bạn chỉ định. Khác biệt nằm ở tập khả năng và quy trình phân tích DBM, không chỉ ở việc tên metric có chữ “query”.

## 5. Ba loại dữ liệu quan trọng trong DBM

### 5.1. Query metrics: xu hướng của nhóm truy vấn

Query Metrics thể hiện hiệu năng theo thời gian của các truy vấn được chuẩn hóa. Các cột như số lần thực thi, average latency, total time hoặc percent time giúp xác định hướng điều tra. Bạn có thể lọc theo phạm vi rồi đi sâu vào query details. [Exploring Query Metrics](https://docs.datadoghq.com/database_monitoring/query_metrics/).

Đây là nơi thích hợp để hỏi:

> Trong khoảng sự cố, nhóm truy vấn nào đóng góp nhiều thời gian nhất và mức đóng góp thay đổi vì số lần gọi hay vì mỗi lần chạy chậm hơn?

Cần xác nhận đã chọn đúng instance, môi trường và khoảng thời gian trước khi so các truy vấn.

### 5.2. Query samples: ảnh chụp hoạt động ở những thời điểm được thu

Query Samples cung cấp những mẫu truy vấn đang chạy hoặc vừa hoàn tất theo cơ chế được hỗ trợ. Chúng không phải bản ghi đầy đủ của mọi lần thực thi. Các mẫu giúp xem ngữ cảnh của hoạt động cụ thể và so với hành vi thông thường. [Exploring Query Samples](https://docs.datadoghq.com/database_monitoring/query_samples/).

Một query sample có thể giúp bạn tìm:

- Truy vấn liên quan.
- Thời điểm và phạm vi database.
- Thông tin user hoặc client được hỗ trợ.
- Ngữ cảnh plan hoặc hoạt động đi kèm nếu có.

Không đếm số samples rồi mặc định đó là số lần query thực sự chạy. Một truy vấn chạy nhanh có thể ít xuất hiện trong samples dù được gọi nhiều.

### 5.3. Explain plans: cách database dự định hoặc đã thực hiện truy vấn theo dữ liệu thu được

Explain plan cho biết cấu trúc thao tác mà engine sử dụng để giải quyết truy vấn, chẳng hạn cách truy cập dữ liệu hoặc kết hợp các nguồn.

Không phải mọi query đều có plan. Kiểu query, quyền, cấu hình và cơ chế của engine đều có thể ảnh hưởng khả năng thu. [Explain plans trong Query Metrics](https://docs.datadoghq.com/database_monitoring/query_metrics/#explain-plans).

Khi đọc plan:

| Điều cần xem | Câu hỏi |
|---|---|
| Kiểu thao tác | Database đang scan, lọc hoặc join như thế nào? |
| Số hàng và ước lượng | Có chênh lệch hoặc lượng dữ liệu đáng chú ý không? |
| Plan giữa các thời điểm | Cấu trúc thực thi có thay đổi không? |
| Ngữ cảnh workload | Tập dữ liệu và tham số có tương đương không? |

Plan cost là giá trị ước lượng phục vụ so sánh trong ngữ cảnh engine, không phải số mili giây. Không xếp hạng hiệu năng giữa các engine bằng cách so trực tiếp các giá trị cost. [Explain plan cost](https://docs.datadoghq.com/database_monitoring/query_samples/#explain-plan-cost).

Một thao tác scan cũng chưa tự chứng minh “thiếu index”. Phải xem kích thước dữ liệu, độ chọn lọc, mục đích truy vấn và bằng chứng thực tế trước khi đề xuất thay đổi.

## 6. Normalized query giúp nhìn xu hướng như thế nào?

Giả sử ứng dụng thực hiện:

```sql
SELECT total_amount FROM orders WHERE order_id = 4101;
SELECT total_amount FROM orders WHERE order_id = 4102;
SELECT total_amount FROM orders WHERE order_id = 4103;
```

Về cấu trúc, ba câu lệnh cùng tìm một đơn hàng theo ID. Khi chuẩn hóa, chúng có thể được biểu diễn như một nhóm:

```sql
SELECT total_amount FROM orders WHERE order_id = ?;
```

Dấu `?` ở đây minh họa tham số đã được thay thế, không phải cú pháp chạy trực tiếp bắt buộc của mọi driver.

Theo mặc định được tài liệu DBM mô tả, query text và plans được làm mờ tham số, chuẩn hóa trong Agent trước khi gửi. Việc thu giá trị tham số thật là một khả năng cấu hình riêng được hỗ trợ ở những phạm vi cụ thể, không phải giả định cho mọi môi trường. [Capturing SQL Query Parameter Values](https://docs.datadoghq.com/database_monitoring/guide/parameterized_queries/).

### 6.1. Lợi ích của việc nhóm

Nhóm truy vấn giúp so sánh:

- Số lần gọi cùng một cấu trúc query.
- Thay đổi latency theo thời gian.
- Mức đóng góp tổng thể.
- Khác biệt giữa các instance chạy cùng workload.

Nếu mỗi giá trị order ID bị xem như một query hoàn toàn khác, việc nhận ra một pattern được gọi hàng nghìn lần sẽ khó hơn.

### 6.2. Giới hạn cần giữ khi diễn giải

Một normalized query có thể chứa nhiều hành vi khác nhau theo tham số hoặc phân bố dữ liệu. Cùng cấu trúc SQL không bảo đảm mọi lần chạy có cùng chi phí.

Do đó, average latency ổn định chưa loại trừ một nhóm nhỏ các lần chạy rất chậm. Khi điều tra outlier, cần xem samples và ngữ cảnh phù hợp, đồng thời thừa nhận giới hạn của dữ liệu đã thu.

Không suy ra việc normalize sẽ tự ẩn mọi nội dung. Tên schema, bảng hoặc comments có thể cần được xem xét riêng; đường database logs cũng có thể chứa SQL nguyên văn và tham số. [Thông tin dữ liệu DBM thu thập](https://docs.datadoghq.com/database_monitoring/data_collected/#sensitive-information).

Trong bài thực hành, dùng tên và dữ liệu giả lập. Không cần đưa thông tin giao dịch thật vào ví dụ để chứng minh hiểu normalization.

## 7. Query chậm nhất chưa chắc tạo tải lớn nhất

Giả sử trong cùng một cửa sổ quan sát, bạn đã có dữ liệu đầy đủ cho ba nhóm query giả định:

| Nhóm | Số lần chạy | Thời gian trung bình mỗi lần | Thời gian thực thi tích lũy minh họa |
|---|---:|---:|---:|
| A | 100 | 200 ms | 20 giây |
| B | 8.000 | 5 ms | 40 giây |
| C | 10 | 1.000 ms | 10 giây |

Nhóm C chậm nhất theo mỗi lần chạy, nhưng nhóm B tạo thời gian thực thi tích lũy lớn nhất.

Phép tính minh họa là:

```text
Thời gian tích lũy
  = số lần thực thi × thời gian trung bình mỗi lần
```

Đây là phép tính từ dữ liệu giả định đã biết đầy đủ, không phải hướng dẫn nhân tùy ý hai metrics có cách tổng hợp khác nhau trong Datadog.

### 7.1. Hai mục tiêu tối ưu khác nhau

Nếu mục tiêu là giảm tác động đến người dùng bị chậm, nhóm C có thể cần ưu tiên.

Nếu mục tiêu là giảm workload chung, nhóm B có thể đáng quan tâm vì được gọi quá nhiều lần. Ví dụ, ứng dụng có thể lặp query thay vì dùng một cách truy cập phù hợp hơn.

Với nhóm A, cả số lần gọi và thời gian từng lần đều có thể có ý nghĩa.

Không dùng một bảng xếp hạng duy nhất cho mọi quyết định. Hãy viết rõ mục tiêu:

- Giảm độ trễ của một endpoint.
- Giảm tổng thời gian database.
- Giảm chờ khóa.
- Giảm tải do một tác vụ nền.
- Xác định thay đổi sau rollout.

### 7.2. Total time khác thời gian đồng hồ và CPU time

Nhiều query có thể chạy đồng thời. Vì vậy, tổng thời gian thực thi tích lũy có thể lớn hơn số giây của cửa sổ quan sát mà không phải lỗi dữ liệu.

Đồng thời, thời gian query không phải luôn là CPU time. Query có thể chịu ảnh hưởng của chờ I/O, khóa hoặc các yếu tố khác theo engine và metric.

Đừng dùng total time như một phép đo trực tiếp số lõi CPU đã sử dụng.

## 8. Giới hạn thu thập: DBM không phải audit log đầy đủ

Cơ chế được mô tả trong trang Data Collected chọn per-query metrics cho **top 200 normalized queries theo tổng thời gian thực thi trên host ở mỗi khoảng thu**, mặc định được mô tả là 10 giây. Vì tập top có thể thay đổi, số query khác nhau nhìn thấy trong khoảng dài có thể vượt 200. Query ngoài nhóm top có thể được tổng hợp vào Other Queries. [Which queries are tracked](https://docs.datadoghq.com/database_monitoring/data_collected/#which-queries-are-tracked).

Điều cần nhớ:

- Một query không có hàng riêng trong Query Metrics chưa chứng minh nó không chạy.
- Một sample xuất hiện chưa bảo đảm query đó có metrics riêng cho toàn bộ khoảng.
- Khoảng thời gian, bộ lọc và instance làm thay đổi tập kết quả.
- Engine và tính năng cụ thể phải được kiểm tra theo tài liệu riêng.

### 8.1. Không suy luận quá mức từ sự vắng mặt

Ví dụ, một tác vụ chạy một lần rất nhanh có thể không nổi bật trong dữ liệu được chọn. Không thể dùng “không thấy trong DBM” làm bằng chứng chắc chắn “tác vụ chưa từng thực hiện”.

Nếu câu hỏi là “tài khoản nào đã đọc bản ghi này vào một thời điểm”, cần một cơ chế audit phù hợp. Query samples phục vụ điều tra hiệu năng không tự trở thành hệ thống audit đầy đủ.

### 8.2. Lưu giữ khác với sampling

Dữ liệu không được thu và dữ liệu đã hết thời gian lưu là hai nguyên nhân khác nhau.

Khi điều tra một sự cố cũ, xác nhận loại dữ liệu còn được giữ trong tổ chức: metrics lịch sử không bảo đảm samples hoặc plans của cùng thời điểm vẫn còn đầy đủ.

Ghi mốc thời gian ngay khi bắt đầu sự cố và lưu bằng chứng cần thiết trong quy trình điều tra của đội.

## 9. Cấu hình integration và DBM khác nhau ở đâu?

### 9.1. Một cấu hình standard integration minh họa

Ví dụ PostgreSQL dưới đây cho thấy thông tin kết nối của một instance:

```yaml
init_config:

instances:
  - host: db-staging.internal
    port: 5432
    username: datadog
    password: 'ENC[db_observer_password]'
    tags:
      - env:staging
      - team:payments
```

Đây là khung minh họa, chưa phải cấu hình production hoàn chỉnh. Credential reference `ENC[...]` cần secret backend đã được cấu hình đúng; nó không tự đọc một biến môi trường chỉ vì có tên giống nhau.

Các yêu cầu về quyền database, kết nối mạng, TLS và tùy chọn thu thập phải được hoàn thiện theo môi trường.

### 9.2. Bật DBM là thêm một lựa chọn cùng các điều kiện phía database

Trong cấu hình PostgreSQL DBM, lựa chọn `dbm: true` xuất hiện ở cấp instance:

```yaml
init_config:

instances:
  - dbm: true
    host: db-staging.internal
    port: 5432
    username: datadog
    password: 'ENC[db_observer_password]'
    tags:
      - env:staging
      - team:payments
```

Tuy nhiên, chỉ thêm một dòng này chưa đáp ứng mọi điều kiện. Hướng dẫn PostgreSQL DBM yêu cầu chuẩn bị database parameters, quyền và các thành phần như `pg_stat_statements` theo phiên bản, sau đó cấu hình Agent. Một số thay đổi tham số cần restart theo quy trình vận hành của database. [Setting Up DBM for Self-Hosted Postgres](https://docs.datadoghq.com/database_monitoring/setup_postgres/selfhosted/).

Đối với managed database, dùng hướng dẫn đúng nhà cung cấp và engine. Không sao chép nguyên quy trình self-hosted vào mọi dịch vụ cloud.

### 9.3. Kiểm tra điều kiện theo lớp

| Lớp | Standard integration | DBM cần xác nhận thêm theo engine |
|---|---|---|
| Mạng | Agent kết nối được endpoint | Endpoint đúng instance cần quan sát |
| Identity | User đọc được thống kê cần thiết | Đủ quyền cho dữ liệu truy vấn và tính năng đã chọn |
| Database | Các view/counters cần thiết | Các thiết lập hoặc extension theo hướng dẫn DBM |
| Agent | Check đúng cấu hình | Phiên bản và tùy chọn DBM phù hợp |
| Datadog | Nhận metrics đúng tag | Có dữ liệu và khả năng sử dụng DBM trong tổ chức |
| Nghiệm thu | Metric và trạng thái check | Instance, query metrics, samples và phần khác đã chọn |

Không dùng tài khoản quản trị database chỉ để tránh tìm hiểu quyền còn thiếu. Xác định chính xác điều kiện của check hoặc tính năng đang kiểm tra.

### 9.4. Một lưu ý về endpoint

DBM cần gắn thống kê với đúng instance. Hướng dẫn PostgreSQL nhấn mạnh kết nối trực tiếp đến host cần quan sát thay vì qua proxy, load balancer hoặc pooler làm luân chuyển giữa các host; nếu không, việc so chênh lệch thống kê có thể sai. [Yêu cầu kết nối của PostgreSQL DBM](https://docs.datadoghq.com/database_monitoring/setup_postgres/selfhosted/#before-you-begin).

Trong bản thiết kế, ghi endpoint đang đại diện cho writer, replica hay một lớp phân phối kết nối. Tên endpoint thân thiện cho ứng dụng chưa chắc là endpoint đúng cho collection theo instance.

## 10. Managed database: cloud integration và DBM là hai đường liên quan

Đối với database được quản lý như RDS hoặc dịch vụ tương tự, Agent thường chạy trên một host riêng và kết nối từ xa vào database. Cloud integration bổ sung dữ liệu từ nền tảng quản lý. [DBM Setup Architectures](https://docs.datadoghq.com/database_monitoring/architecture/).

```mermaid
flowchart LR
    D[Managed database] -->|SQL và thống kê được cấp quyền| A[Agent ở môi trường có kết nối phù hợp]
    A --> B[Integration metrics và dữ liệu DBM]

    C[Cloud provider APIs] --> I[Cloud integration]
    I --> M[Cloud metrics và ngữ cảnh tài nguyên]

    B --> V[Điều tra database]
    M --> V
```

Điều này giải thích hai tình huống thường gặp:

- Có CPU và storage cloud metrics nhưng chưa có query samples.
- Có query metrics qua Agent nhưng cloud metadata hoặc metric hạ tầng chưa được liên kết như dự định.

Một đường hoạt động không chứng minh đường kia đã hoạt động.

Trong bài thử, kiểm tra định danh database instance để tránh gộp nhầm hai instance hoặc tạo nhiều định danh cho cùng một instance.

## 11. DBM, APM và database logs bổ sung nhau

### 11.1. APM nhìn từ hoạt động của ứng dụng

APM giúp trả lời:

- Endpoint hoặc tác vụ nào gọi database?
- Request bị chậm ở đoạn nào được instrument?
- Có lỗi driver hoặc dependency nào không?
- Một request thực hiện nhiều lần gọi database hay không?

DBM giúp nhìn workload và hành vi bên database trong phạm vi được thu. Nó có thể cho thấy tải từ client không có APM nếu database cung cấp thống kê và Agent thu được phần đó.

Một database span trong APM không thay thế mọi thống kê của database. Ngược lại, query metrics không mô tả toàn bộ hành trình request qua các service.

### 11.2. Liên kết cần điều kiện riêng

Datadog có khả năng liên kết DBM với APM qua cơ chế propagation và các SDK/driver được hỗ trợ. Chế độ `service` phục vụ nhận diện dịch vụ đóng góp tải; `full` truyền thông tin để liên hệ với trace cụ thể theo hỗ trợ. Khả năng mở trace còn phụ thuộc dữ liệu trace thực sự được thu và giữ. [Correlate Database Monitoring and Traces](https://docs.datadoghq.com/database_monitoring/connect_dbm_and_apm/).

Không cần APM để bắt đầu dùng DBM. APM trở thành điều kiện khi mục tiêu là liên kết với request hoặc dịch vụ ứng dụng ở mức đó.

Cùng đặt `env:production` cho hai nguồn chưa tự tạo một liên kết tới từng request.

### 11.3. Đừng trừ hai loại latency một cách máy móc

Giả sử APM cho thấy một database call mất 250 ms còn dữ liệu DBM hiển thị average latency 80 ms cho normalized query.

Chưa thể kết luận 170 ms còn lại chắc chắn là network latency. Có thể:

- Hai dữ liệu không cùng một lần thực thi.
- Một bên là sample, bên kia là trung bình.
- Cửa sổ thời gian hoặc phạm vi instance khác nhau.
- Driver và instrumentation đo những đoạn khác nhau.
- Có chờ ở lớp ứng dụng cần span hoặc metric riêng để chứng minh.

Đối chiếu context và cách đo trước khi thực hiện phép tính nguyên nhân.

### 11.4. Database logs có nhiệm vụ khác

Logs có thể chứa lỗi, cảnh báo, nội dung chẩn đoán hoặc thông tin hoạt động theo cấu hình engine.

Slow query logs cũng không đồng nghĩa DBM. Chúng phụ thuộc ngưỡng, cấu hình nguồn, đường vận chuyển và cách xử lý log.

Một mô hình sử dụng phù hợp:

| Tín hiệu | Vai trò |
|---|---|
| Integration metrics | Phát hiện và theo dõi trạng thái tổng thể |
| DBM | Khoanh vùng workload và phân tích truy vấn |
| APM | Đặt hoạt động database trong hành trình ứng dụng |
| Logs | Bổ sung thông báo, lỗi và chi tiết theo nguồn |
| Host/cloud metrics | Giải thích tài nguyên và nền tảng thực thi |

## 12. Custom query metrics không phải DBM tự động

PostgreSQL integration có tùy chọn `custom_queries` để chạy truy vấn do bạn định nghĩa và chuyển kết quả thành metrics. Quyền truy cập dữ liệu bổ sung cần được cấp tương ứng. [Postgres Custom Metric Collection](https://docs.datadoghq.com/integrations/faq/postgres-custom-metric-collection-explained/).

Ví dụ về nhu cầu:

> Theo dõi số tác vụ đang chờ trong một bảng của ứng dụng.

Bạn có thể thiết kế một custom metric cho nhu cầu đó, nhưng kết quả không tự mang lại query samples, explain plans hoặc toàn bộ trải nghiệm DBM.

Phân biệt:

```text
Custom query:
  SQL do bạn chọn → các cột kết quả → metric/tag theo cấu hình

DBM:
  cơ chế thu hiệu năng và hoạt động database
  → dữ liệu query và trải nghiệm điều tra được hỗ trợ
```

Không biến mọi query nghiệp vụ thành custom query metrics. Đánh giá chi phí chạy, quyền, cardinality và mục đích sử dụng trước khi thêm.

Một metric tùy chỉnh có tên chứa “query_latency” cũng chưa chứng minh đó là metric DBM. Nguồn dữ liệu và cách thu mới quyết định ý nghĩa.

## 13. Chi phí và overhead cần đánh giá riêng

### 13.1. Overhead tồn tại ở nhiều nơi

Việc thu dữ liệu có thể sử dụng:

- CPU, memory và network của Agent.
- Công việc đọc thống kê ở database.
- Tài nguyên cho tính năng hoặc collection bổ sung.
- Dữ liệu được nhập và lưu trong Datadog.

Datadog công bố benchmark overhead với cấu hình thử cụ thể. Các kết quả đó là tham chiếu, không phải cam kết một tỷ lệ cố định cho mọi workload. Tần suất thu và sampling là những yếu tố cần đánh giá theo môi trường. [DBM Agent Integration Overhead](https://docs.datadoghq.com/database_monitoring/agent_integration_overhead/).

Trong bài thử, đo trước và sau với tải tương đương. Đừng kết luận collection tối ưu chỉ vì CPU Agent thấp khi database gần như không hoạt động.

### 13.2. Định danh instance ảnh hưởng quản lý sử dụng

DBM có định danh riêng cho instance. Tài liệu nêu mỗi định danh instance khác nhau được tính như một host cho DBM. Vì vậy, cần xác nhận cách nhận diện khi có nhiều instance trên một máy hoặc nhiều endpoint cùng đại diện một hệ thống. [Identifying Databases for Database Monitoring](https://docs.datadoghq.com/database_monitoring/guide/database_identifier/).

Không suy ra số database logic trong một server luôn bằng số đơn vị tính phí DBM. Hãy đối chiếu identity được báo cáo, nguồn usage và điều kiện sản phẩm của tổ chức.

Bài học này không cần một con số giá cố định. Quyết định triển khai nên dựa trên phạm vi instance, nhu cầu điều tra, mức dữ liệu và chi phí thực tế được xác nhận.

## 14. Tình huống: endpoint chậm sau rollout

Giả sử endpoint tra cứu đơn hàng tăng latency sau một lần phát hành.

### 14.1. Bước đầu với integration và hạ tầng

Đội vận hành kiểm tra:

- Đúng database instance hay replica.
- Connections và hoạt động chung có thay đổi không.
- Tài nguyên host/cloud có áp lực không.
- Có lỗi check hoặc khoảng mất dữ liệu không.

Họ thấy số kết nối ổn định nhưng lưu lượng database tăng.

Kết luận lúc này chỉ là database nhận nhiều hoạt động hơn. Chưa đủ để nói “thiếu index” hoặc “cần tăng máy”.

### 14.2. Đi sâu với DBM

Trong đúng khoảng rollout, nhóm so query metrics và thấy một normalized query được gọi nhiều lần hơn trước, trong khi latency trung bình của mỗi lần không tăng đáng kể.

Hướng điều tra trở thành:

> Vì sao ứng dụng gọi cùng cấu trúc query nhiều hơn cho cùng một request?

Nhóm xem samples và ngữ cảnh database để xác nhận query và instance liên quan.

### 14.3. Dùng APM tìm điểm phát sinh

APM cho thấy endpoint thực hiện nhiều database calls trong một vòng lặp sau thay đổi ứng dụng.

Bằng chứng bổ sung:

| Nguồn | Điều quan sát được |
|---|---|
| Integration metrics | Hoạt động database tăng, connections không tăng tương ứng |
| DBM query metrics | Một query pattern tăng mạnh số lần gọi |
| APM | Một request có nhiều calls liên quan |
| Logs hoặc thông tin rollout | Xác nhận phiên bản và thời điểm thay đổi |

Giả thuyết có cơ sở là thay đổi cách truy cập dữ liệu làm tăng số lần gọi. Việc sửa cần được kiểm tra bằng workload và kết quả ứng dụng, không chỉ bằng việc bảng DBM bớt một dòng.

### 14.4. Một tình huống khác: latency tăng nhưng query volume ổn định

Nếu số lần gọi gần như không đổi nhưng latency tăng, hướng điều tra sẽ khác:

- Chờ khóa hoặc blocking.
- I/O hay tài nguyên nền tảng.
- Thay đổi plan.
- Thay đổi dữ liệu.
- Dependency hoặc mạng ở phía ứng dụng.

DBM giúp thu hẹp, nhưng không tự chọn một nguyên nhân duy nhất từ một biểu đồ.

## 15. Chọn lớp quan sát theo nhu cầu

| Nhu cầu | Điểm bắt đầu phù hợp | Bổ sung khi cần |
|---|---|---|
| Cảnh báo database mất kết nối hoặc số kết nối bất thường | Integration và check phù hợp | Host/cloud metrics |
| Theo dõi dung lượng hoặc replication | Metrics được hỗ trợ theo nguồn | Logs và thông tin nền tảng |
| Tìm query pattern tạo nhiều tải | DBM Query Metrics | Samples, APM |
| Điều tra một lần thực thi bất thường | Samples và ngữ cảnh DBM nếu có | APM, logs |
| Biết endpoint nào tạo database calls | APM | Liên kết DBM nếu được cấu hình |
| Biết thông báo lỗi của engine | Database logs | Metrics và DBM để đặt ngữ cảnh |
| Theo dõi một chỉ số nghiệp vụ từ bảng | Custom metric được thiết kế riêng | Dashboard/monitor theo nhu cầu |
| Lưu vết đầy đủ phục vụ audit | Cơ chế audit được thiết kế cho mục đích đó | Không mặc định query sampling đáp ứng |

Một hệ thống nhỏ vẫn có thể cần DBM nếu việc tìm query bottleneck thường xuyên quan trọng. Một hệ thống lớn vẫn cần integration metrics để phát hiện trạng thái tổng thể.

Hãy chọn theo câu hỏi và bằng chứng cần có, thay vì chỉ theo kích thước database.

## 16. Bài thực hành: chứng minh hai mức dữ liệu

### Nhiệm vụ A: kiểm tra standard integration

Trong môi trường thực hành đã được chuẩn bị:

1. Ghi engine, phiên bản và kiểu hosting.
2. Xác định instance và endpoint.
3. Xác nhận user, network và cấu hình check.
4. Tìm ít nhất hai metrics có ý nghĩa tại nguồn.
5. Ghi tag, đơn vị và cửa sổ thời gian.
6. Viết một kết luận mà metrics hỗ trợ được.
7. Viết một câu hỏi về truy vấn mà chúng chưa trả lời được.

Ví dụ kết luận hợp lệ:

> Trong khoảng thử nghiệm, số kết nối tăng ở instance staging A.

Ví dụ kết luận chưa được chứng minh:

> Query tìm đơn hàng thiếu index nên số kết nối tăng.

### Nhiệm vụ B: đánh giá hoặc kiểm chứng DBM

1. Đối chiếu hỗ trợ của engine, hosting và Agent.
2. Liệt kê điều kiện DBM bổ sung phía database.
3. Xác nhận cấu hình DBM ở đúng instance.
4. Dùng workload thử nghiệm có dữ liệu giả lập.
5. Tìm normalized query liên quan nếu nằm trong dữ liệu được thu.
6. Đối chiếu số lần gọi, latency và total time.
7. Tìm sample hoặc plan nếu có.
8. Ghi rõ phần không có dữ liệu và giả thuyết cần kiểm tra.
9. Nếu có APM correlation, chứng minh bằng một liên kết thực tế.
10. Đo overhead và xác nhận định danh instance.

Không tạo tải nặng hoặc thay đổi database production chỉ để hoàn thành bài. Nếu chưa có môi trường phù hợp, lập kế hoạch và giữ trạng thái “chưa kiểm chứng”.

### Mẫu biên bản

```text
Engine/version/hosting:
Database instance:
Endpoint collection:
Agent và phiên bản integration:
Metrics standard đã xác nhận:
Câu hỏi standard metrics chưa trả lời:
Điều kiện DBM đã xác nhận:
Query pattern kiểm chứng:
Khoảng thời gian:
Query metrics có:
Query samples có:
Explain plan có:
APM correlation có:
Giới hạn và dữ liệu chưa có:
Overhead đã quan sát:
Chủ sở hữu:
```

### Tiêu chí hoàn thành

Bài thực hành đạt yêu cầu khi bạn có thể:

- Giải thích khác biệt bằng một ví dụ cụ thể của môi trường.
- Chỉ rõ nguồn của integration, host và cloud metrics.
- Phân biệt query metrics, samples và plans.
- Không coi số samples là số lần thực thi đầy đủ.
- Không suy luận DBM đã hoạt động chỉ từ một dashboard metrics.
- Chỉ ra những điều kiện cấu hình bổ sung của DBM.
- Ghi nhận giới hạn, mức sử dụng và cách liên kết với APM/logs.

Khi đó, bạn có thể dùng metrics để phát hiện vấn đề, DBM để khoanh vùng workload và các tín hiệu ứng dụng để đi đến kết luận có bằng chứng.
