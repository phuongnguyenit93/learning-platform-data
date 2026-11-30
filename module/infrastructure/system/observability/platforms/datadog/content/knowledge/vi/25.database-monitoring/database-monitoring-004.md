# Theo dõi query metrics, normalized query và query samples

Một database có hàng nghìn lần thực thi truy vấn nhưng bảng Query Metrics chỉ hiển thị các nhóm truy vấn. Một nhóm có average latency thấp vẫn đứng đầu về tổng thời gian thực thi. Một sample rất chậm có thể xuất hiện trong khi biểu đồ metrics của nó trống.

Những tình huống này không nhất thiết là lỗi thu thập. Chúng thường xuất phát từ việc các loại dữ liệu mô tả những đối tượng và phạm vi khác nhau.

Bài học thuộc phần **Cơ sở dữ liệu** của chương trình học Datadog. Bạn sẽ dùng query metrics để tìm workload đáng chú ý, normalized query để theo dõi cùng một cấu trúc truy vấn và query samples để xem bằng chứng thực thi. Mục tiêu là điều tra hiệu năng có căn cứ, rồi kết nối với metrics hạ tầng, logs hoặc APM khi cần.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt một lần thực thi, một normalized query và một query sample.
- Đọc số lần gọi, average latency, total time và tỷ trọng thời gian đúng ngữ cảnh.
- Chọn phạm vi instance, database, user và thời gian trước khi xếp hạng truy vấn.
- Dùng query signature để theo dõi nhóm truy vấn trong quá trình điều tra.
- Giải thích vì sao samples không phải bản ghi đầy đủ của mọi lần chạy.
- Phân biệt sự thay đổi workload, sự thay đổi latency và thay đổi khả năng thu thập.
- Lưu một biên bản đủ để đồng nghiệp kiểm chứng kết luận.

Các ví dụ dùng PostgreSQL và dữ liệu giả lập. Tên trường, dữ liệu có sẵn và cơ chế thu có thể khác theo engine, hosting, phiên bản Agent và cấu hình DBM. Các chi tiết sản phẩm được đối chiếu tại mốc 29/11/2026.

## 2. Ba đối tượng phải phân biệt

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| Lần thực thi | Một lần database xử lý một câu lệnh | Request A gọi query tìm đơn hàng 4101 |
| Normalized query | Nhóm biểu diễn cấu trúc query sau chuẩn hóa | Các lần tìm đơn hàng theo ID được nhóm cùng pattern |
| Query sample | Bản ghi quan sát một hoạt động thực thi tại thời điểm được thu | Một snapshot của query đang chạy trong lúc sự cố |

Query metrics là dữ liệu hiệu năng tổng hợp theo nhóm truy vấn và các chiều ngữ cảnh được hỗ trợ. Nó không có nghĩa mỗi hàng trên màn hình đại diện một lần chạy.

Một sample cũng không phải chính normalized query. Nhiều samples có thể cùng liên quan một nhóm; một nhóm có thể không có sample phù hợp với cửa sổ bạn đang xem.

Sơ đồ tư duy:

```mermaid
flowchart LR
    A[Nhiều lần thực thi] --> B[Chuẩn hóa và nhận diện nhóm]
    B --> C[Query metrics theo nhóm và ngữ cảnh]

    A --> D[Cơ chế thu hoạt động thực thi]
    D --> E[Query samples]

    C --> F[Chọn nhóm cần điều tra]
    F --> E
    E --> G[Kiểm tra thời điểm và bằng chứng cụ thể]
```

Hai nhánh có liên quan nhưng không phải cùng một danh sách dữ liệu được trình bày theo hai kiểu.

## 3. Normalized query: giữ cấu trúc, giảm khác biệt tham số

Giả sử ứng dụng có các câu lệnh:

```sql
SELECT status, total_amount
FROM orders
WHERE order_id = 4101;

SELECT status, total_amount
FROM orders
WHERE order_id = 4102;
```

Về mục đích và cấu trúc, chúng cùng tìm đơn hàng theo ID. Một biểu diễn chuẩn hóa minh họa là:

```sql
SELECT status, total_amount
FROM orders
WHERE order_id = ?;
```

Dấu `?` biểu diễn tham số đã được thay thế trong ví dụ. Đây không phải yêu cầu đổi cú pháp SQL trong ứng dụng.

Mặc định, DBM chuẩn hóa và làm mờ giá trị tham số trong SQL text và plans trước khi gửi từ Agent. Khả năng thu giá trị tham số thật là một lựa chọn riêng với phạm vi hỗ trợ, không phải mặc định của mọi database. [Capturing SQL Query Parameter Values](https://docs.datadoghq.com/database_monitoring/guide/parameterized_queries/).

### 3.1. Tại sao cần nhóm?

Nếu mỗi order ID được xem như một query hoàn toàn khác, bạn khó trả lời “pattern tìm đơn hàng đang được gọi nhiều hơn hay đang chậm hơn?”.

Nhóm truy vấn giúp nhìn một hành vi ứng dụng qua thời gian, ngay cả khi dữ liệu đầu vào thay đổi.

Ví dụ:

| Thời điểm | Hoạt động nghiệp vụ | Điều cần theo dõi |
|---|---|---|
| Trước rollout | Một lần tìm đơn hàng mỗi request | Số lần thực thi của pattern |
| Sau rollout | Tìm lại đơn hàng nhiều lần trong một request | Mức tăng số lần gọi của cùng pattern |
| Khi dữ liệu tăng | Cùng pattern nhưng đọc nhiều hơn | Thay đổi thời gian và số hàng liên quan |

### 3.2. Cùng pattern không có nghĩa cùng chi phí

Hai lần chạy cùng normalized query có thể khác nhau về:

- Lượng dữ liệu cần xem xét.
- Trạng thái cache.
- Tranh chấp tài nguyên tại thời điểm chạy.
- Phân bố dữ liệu ứng với tham số.
- Plan hoặc điều kiện thực thi.
- Instance và database thực hiện.

Do đó, một mức average latency không đại diện cho mọi lần chạy. Nhóm có trung bình thấp vẫn có thể chứa outlier quan trọng với người dùng.

### 3.3. Query signature là định danh phục vụ điều tra

Datadog dùng `query_signature` làm định danh của normalized query. Khi lọc một query cụ thể, dùng signature hoặc thao tác **Filter to This Query**; không dựa duy nhất vào tag `query`, vì văn bản query trong tag có thể bị rút ngắn. [Exploring Query Metrics](https://docs.datadoghq.com/database_monitoring/query_metrics/).

Ví dụ bộ lọc minh họa trong ngữ cảnh Query Metrics:

```text
query_signature:<SIGNATURE_COPIED_FROM_DATADOG>
```

Thay phần giữ chỗ bằng giá trị lấy từ dữ liệu thật. Không tự hash văn bản SQL trong một script rồi giả định kết quả phải giống signature của sản phẩm.

Cũng không dùng signature một mình để kết luận hai điểm dữ liệu thuộc cùng database instance. Một pattern có thể chạy ở nhiều instance.

## 4. Giữ phạm vi instance cùng với signature

Trước khi so hiệu năng, ghi ít nhất:

```text
Engine/source:
Environment:
Database instance:
Database hoặc schema nếu phù hợp:
User hoặc client nếu cần:
Query signature:
Khoảng thời gian:
Múi giờ:
```

Trong mô hình API DBM, `query_signature` nhận diện nhóm query và `database_instance` giúp liên hệ metrics, samples cùng instance. Hai khóa này có vai trò khác nhau khi cùng pattern chạy trên nhiều host. [Building applications with the DBM API](https://docs.datadoghq.com/database_monitoring/guide/build_apps_with_dbm_api/).

### 4.1. Một ví dụ về gộp nhầm

Giả sử cùng pattern tìm đơn hàng chạy trên:

- Instance A: production, lượng dữ liệu lớn.
- Instance B: staging, lượng dữ liệu nhỏ.

Nếu gộp cả hai rồi xem latency chung, kết quả có thể thay đổi chỉ vì lưu lượng staging tăng. Không có thay đổi nào ở query production nhưng biểu đồ tổng vẫn khác.

Hãy bắt đầu từ production và instance cần điều tra. Chỉ mở rộng phạm vi sau khi đã hiểu từng phần.

### 4.2. Tên host, endpoint và instance không luôn đồng nghĩa

Một endpoint có thể đại diện cho lớp proxy, cụm hoặc một instance cụ thể tùy kiến trúc. Biên bản điều tra cần mô tả endpoint collection thực sự trỏ tới đâu.

Không đổi tùy tiện identity để làm hai biểu đồ “khớp tên”. Việc nhận diện sai có thể khiến các workload khác nhau bị gộp hoặc cùng instance xuất hiện thành nhiều đối tượng.

Giữ các tags nghiệp vụ như `env` hoặc `team`, đồng thời bảo toàn những định danh nguồn cần thiết.

## 5. Query metrics: đọc từng chỉ số theo câu hỏi

Trong Query Metrics, các cột như Requests, Average latency, Total time và Percent time phục vụ những góc nhìn khác nhau. Các cột bổ sung tùy engine; sử dụng mô tả của cột để xác nhận ý nghĩa đang xem. [Query Metrics của Datadog](https://docs.datadoghq.com/database_monitoring/query_metrics/#exploring-the-metrics).

| Chỉ số hoặc cách nhìn | Câu hỏi chính | Nhầm lẫn cần tránh |
|---|---|---|
| Số lần thực thi | Pattern được gọi bao nhiêu lần trong phạm vi? | Số lần gọi database không phải số HTTP requests |
| Tần suất thực thi | Pattern được gọi nhanh đến mức nào? | Không so trực tiếp rate với tổng count |
| Average latency | Một lần thực thi mất bao lâu về trung bình? | Không đại diện cho mọi lần hoặc tail latency |
| Total time | Tổng thời gian thực thi tích lũy là bao nhiêu? | Không đồng nhất với CPU time |
| Percent time | Pattern chiếm tỷ trọng bao nhiêu trong phạm vi được tính? | Không gọi đó là phần trăm CPU |
| Rows/query hoặc dữ liệu tương ứng | Mỗi lần tác động hoặc trả về lượng dữ liệu thế nào? | Không coi cùng ý nghĩa ở mọi engine |

### 5.1. Tổng thời gian và thời gian đồng hồ

Giả sử hai query cùng chạy trong 5 giây theo thời gian đồng hồ. Nếu mỗi query thực thi 5 giây, tổng thời gian tích lũy của chúng là 10 giây.

Vì vậy, tổng thời gian query lớn hơn độ dài cửa sổ không tự chứng minh dữ liệu sai. Các hoạt động có thể chồng lấn.

Tương tự, query có thể mất thời gian trong những trạng thái khác CPU, chẳng hạn chờ tài nguyên theo engine và metric. “Chiếm 60% total time” không có nghĩa “dùng 60% CPU”.

### 5.2. Số lần gọi tăng khác latency tăng

Trong cùng cửa sổ giả định 10 phút:

| Giai đoạn | Số lần chạy | Latency trung bình | Tổng thời gian tích lũy |
|---|---:|---:|---:|
| Trước | 10.000 | 10 ms | 100 giây |
| Sau | 30.000 | 10 ms | 300 giây |

Pattern tạo gấp ba thời gian tích lũy vì được gọi nhiều hơn. Chưa có bằng chứng mỗi lần chạy chậm đi.

Một tình huống khác:

| Giai đoạn | Số lần chạy | Latency trung bình | Tổng thời gian tích lũy |
|---|---:|---:|---:|
| Trước | 10.000 | 10 ms | 100 giây |
| Sau | 10.000 | 30 ms | 300 giây |

Tổng thời gian cũng gấp ba nhưng nguyên nhân số học nằm ở thời gian mỗi lần. Hướng điều tra cần chuyển sang hoạt động thực thi và các điều kiện liên quan.

Đây là dữ liệu giả lập đã biết đầy đủ. Trong hệ thống thật, phải xác nhận các số được tổng hợp trên cùng tập dữ liệu trước khi áp dụng phép tính.

## 6. Query chậm, query đắt và query thường xuyên

Giả sử ba pattern có dữ liệu giả định sau trong cùng khoảng:

| Pattern | Số lần chạy | Latency trung bình | Thời gian tích lũy |
|---|---:|---:|---:|
| Tìm trạng thái đơn hàng | 20.000 | 8 ms | 160 giây |
| Báo cáo cuối ca | 10 | 2.000 ms | 20 giây |
| Tổng hợp theo khách hàng | 500 | 100 ms | 50 giây |

Nếu chỉ sắp theo latency, báo cáo đứng đầu. Nếu mục tiêu là giảm tổng workload, pattern tìm trạng thái có thể là điểm bắt đầu đáng quan tâm.

Tuy nhiên, không phải pattern có total time cao nhất luôn cần sửa trước. Một báo cáo chậm có thể trực tiếp gây timeout cho một tác vụ quan trọng, còn lookup phổ biến có thể đang hoạt động đúng thiết kế.

Trước khi chọn, viết mục tiêu:

- Giảm latency của endpoint cụ thể.
- Giảm số lần gọi không cần thiết.
- Giảm tải trong giờ cao điểm.
- Điều tra một outlier.
- Xác định chờ hoặc blocking.
- So sánh trước và sau rollout.

Một bảng xếp hạng giúp ưu tiên điều tra; nó chưa tự đưa ra quyết định tối ưu.

### 6.1. Percent time phụ thuộc mẫu số

Giả sử pattern A luôn tạo 50 giây thời gian thực thi trong hai giai đoạn:

```text
Giai đoạn 1:
  A = 50 giây
  Tổng phạm vi = 100 giây
  Tỷ trọng A = 50%

Giai đoạn 2:
  A = 50 giây
  Tổng phạm vi = 200 giây
  Tỷ trọng A = 25%
```

Tỷ trọng giảm nhưng A chưa nhanh hơn. Workload khác đã tăng.

Vì vậy, xem tỷ trọng cùng giá trị tuyệt đối, số lần gọi và latency. Không tuyên bố tối ưu thành công chỉ từ việc một query tụt hạng.

## 7. Tổng hợp đúng khi nhiều instance có tải khác nhau

Giả sử cùng normalized query chạy trên hai instance trong một cửa sổ:

| Instance | Số lần chạy | Latency trung bình | Thời gian tích lũy |
|---|---:|---:|---:|
| A | 9.000 | 10 ms | 90 giây |
| B | 1.000 | 100 ms | 100 giây |

Trung bình cộng của hai latency là 55 ms. Nhưng đó không phải latency trung bình theo các lần thực thi.

Nếu dữ liệu đầy đủ và cùng phạm vi:

```text
Trung bình theo số lần thực thi
  = (90.000 ms + 100.000 ms) / (9.000 + 1.000)
  = 19 ms
```

Ngay cả 19 ms cũng có thể che mất vấn đề tại B. Instance B chỉ xử lý 10% số lần nhưng mỗi lần chậm hơn nhiều.

Quy trình phù hợp:

1. Nhìn tổng thể để nhận ra thay đổi.
2. Tách theo instance hoặc chiều liên quan.
3. So count, latency và total time.
4. Chọn instance bất thường.
5. Tìm samples và ngữ cảnh của instance đó.

Không tính trung bình các percentile của nhiều nhóm rồi gọi đó là percentile toàn hệ thống.

### 7.1. Kiểm tra đơn vị trước khi tạo công thức

Trong PostgreSQL integration, `postgresql.queries.count` mô tả số lần thực thi và `postgresql.queries.time` mô tả thời gian thực thi tích lũy theo các chiều như signature, database và user; tài liệu hiển thị đơn vị thời gian là nanosecond. [Postgres Data Collected](https://docs.datadoghq.com/integrations/postgres/#data-collected).

Nếu tạo một widget riêng, bảo đảm:

- Hai nguồn cùng bộ lọc.
- Cùng nhóm chiều dữ liệu.
- Cùng cửa sổ thời gian và phép tổng hợp phù hợp loại metric.
- Đơn vị được chuyển đổi rõ ràng.
- Không chia khi số lần bằng 0 hoặc thiếu dữ liệu.

Công thức “tổng thời gian chia tổng lần chạy” là quan hệ số học. Cú pháp và cách tổng hợp trong sản phẩm phải được chọn đúng; không sao chép phép tính thành một widget mà chưa kiểm tra kết quả.

## 8. Query samples: bằng chứng về hoạt động đã quan sát

Query Samples hiển thị snapshots của query đang chạy hoặc vừa hoàn tất theo dữ liệu được hỗ trợ. Một sample có thể giúp xem nguồn, host, client, database, user hoặc plan khi có. Nó không bảo đảm đại diện cho mọi lần thực thi. [Exploring Query Samples](https://docs.datadoghq.com/database_monitoring/query_samples/).

Khi mở một sample, đọc theo thứ tự:

1. Sample thuộc engine và instance nào?
2. Thời điểm quan sát có nằm trong sự cố không?
3. Signature và statement có khớp pattern đang điều tra không?
4. Các trường thời gian đang biểu diễn điều gì?
5. Có trạng thái, wait, client hoặc thông tin bổ sung nào?
6. Có liên hệ được với metrics cùng phạm vi không?
7. Plan hoặc trace có sẵn hay không?

Không giả định mọi trường luôn có ở mọi engine.

### 8.1. Một timeline minh họa sampling

Giả sử chỉ để minh họa, bộ quan sát nhìn tại các mốc 0, 1 và 2 giây:

```text
Thời gian:        0s         1s         2s
Lần quan sát:     |          |          |

Query dài:          [--------------------]
Query ngắn:             []
```

Query dài có thể trùng nhiều thời điểm quan sát, còn query ngắn có thể kết thúc giữa hai mốc.

Đây không phải mô tả chu kỳ cố định cho mọi DBM integration. Nó giải thích vì sao ảnh chụp hoạt động có thiên lệch quan sát: query tồn tại lâu thường có nhiều cơ hội được thấy hơn.

Không lấy “80% samples thuộc query A” rồi kết luận “80% tất cả lần thực thi là A” nếu chưa có cơ sở thống kê và cơ chế thu phù hợp.

### 8.2. Duration của sample cần ngữ cảnh

Một snapshot của query đang chạy có thể phản ánh thời gian đã trải qua ở thời điểm quan sát. Một bản ghi hoàn tất có thể có ngữ nghĩa khác theo nguồn.

Vì vậy, kiểm tra kiểu bản ghi và mô tả trường trước khi xem duration đó là toàn bộ thời gian cuối cùng của lần chạy.

Nếu hai samples trông giống nhau, cũng chưa đủ để đếm đó là hai giao dịch nghiệp vụ độc lập. Cần hiểu nguồn và các định danh thực thi sẵn có.

### 8.3. Query samples khác query completions

Một số engine có thêm cơ chế thu sự kiện hoàn tất. Ví dụ, hướng dẫn SQL Server mô tả query completion/error capture qua Extended Events, với điều kiện và bộ lọc riêng. Đây là dữ liệu bổ sung cần được cấu hình, không phải lý do xem mọi sample như một completion đầy đủ. [SQL Server Query Completion and Error Capture](https://docs.datadoghq.com/database_monitoring/guide/sql_extended_events/).

Với ClickHouse Cloud, tài liệu cũng tách live query samples và completed query records. Hỗ trợ, phiên bản và trạng thái phát hành phải được kiểm tra riêng. [Database Monitoring for ClickHouse Cloud](https://docs.datadoghq.com/database_monitoring/setup_clickhouse/cloud/).

Bài học sử dụng phương pháp chung để đọc dữ liệu. Khi chuyển engine, giữ câu hỏi phân tích nhưng đối chiếu lại cơ chế tạo dữ liệu.

## 9. Quan hệ giữa query metrics và samples

Một quy trình điều tra thường đi theo:

```text
Query Metrics
  → chọn pattern và instance
  → xem xu hướng trong khoảng sự cố
  → mở samples cùng phạm vi
  → kiểm tra bằng chứng cụ thể
  → quay lại metrics để đánh giá mức ảnh hưởng
```

Bạn cũng có thể bắt đầu từ một sample rất chậm rồi tìm metrics để biết pattern có thường xuyên gây vấn đề không.

### 9.1. Có sample nhưng không có metrics riêng

Tài liệu Data Collected mô tả per-query metrics cho top 200 normalized queries theo tổng thời gian trên host ở mỗi khoảng thu, mặc định 10 giây. Tập top có thể thay đổi; phần ngoài top được thể hiện trong Other Queries. Samples có cơ chế chọn khác và có thể tồn tại khi pattern chưa có metrics riêng. [Which Queries Are Tracked](https://docs.datadoghq.com/database_monitoring/data_collected/#which-queries-are-tracked).

Trong sample details, biểu đồ metrics có thể trống nếu query không thuộc tập có metrics tương ứng. Điều đó chưa đủ chứng minh sample sai. [Sample Details](https://docs.datadoghq.com/database_monitoring/query_samples/#sample-details).

Ví dụ:

- Một query ít gặp chậm đột ngột trong thời gian ngắn.
- Bộ thu quan sát được một sample.
- Tổng đóng góp chưa đủ nổi bật để có metrics riêng trong tập được chọn.

Bạn có bằng chứng về sample đó, nhưng chưa có một chuỗi metrics đầy đủ cho pattern trong mọi thời điểm.

### 9.2. Có metrics nhưng không có sample mong đợi

Một pattern có thể được gọi nhiều, thời gian từng lần rất ngắn và ít rơi vào các thời điểm lấy mẫu.

Các khả năng khác cần kiểm tra:

- Bộ lọc samples không khớp.
- Sample ngoài cửa sổ đang xem.
- Loại dữ liệu đã hết thời gian lưu.
- Cơ chế hoặc tùy chọn collection khác với kỳ vọng.
- Lỗi thu hoặc gửi ở một phần đường dữ liệu.

Không tăng sampling ngay trước khi loại trừ các nguyên nhân phạm vi và thời gian đơn giản.

### 9.3. Không dùng dữ liệu top queries làm danh sách mọi SQL

Một query không xuất hiện không chứng minh nó chưa từng chạy. Các bảng về hiệu năng có mục tiêu và giới hạn thu riêng.

Nếu mục đích là audit đầy đủ, cần thiết kế cơ chế audit phù hợp. Không chuyển một hệ thống sampling thành bằng chứng “không có hoạt động” chỉ bằng cách mở rộng thời gian tìm kiếm.

## 10. Quy trình thao tác trong Datadog

Các bước dưới đây là một phương pháp điều tra. Tên tab hoặc vị trí nút có thể thay đổi theo phiên bản giao diện.

### Bước 1: Chọn phạm vi trước

Mở Database Monitoring và Query Metrics. Chọn engine/source rồi giới hạn môi trường, instance hoặc cluster phù hợp.

Dùng một khoảng tuyệt đối, chẳng hạn từ 10:00 đến 10:15, khi cần phối hợp với người khác. Ghi múi giờ.

Không bắt đầu bằng toàn bộ các database của tổ chức rồi mặc định query đầu bảng liên quan sự cố.

### Bước 2: Chọn cách xếp hạng theo mục tiêu

- Muốn giảm tổng workload: xem total time hoặc tỷ trọng cùng số tuyệt đối.
- Muốn tìm lần chạy trung bình chậm: xem average latency.
- Muốn tìm pattern gọi bất thường: xem count/rate.
- Muốn điều tra outlier: chuyển sang samples và ngữ cảnh thích hợp.

Sử dụng nhiều cột để tránh chọn theo một chỉ số duy nhất.

### Bước 3: Giữ lại identity của query

Mở query details, lấy signature và xác nhận statement chuẩn hóa. Giữ bộ lọc instance khi chuyển qua các tab hoặc màn hình khác.

Nếu pattern chạy ở nhiều host, tách theo host/instance trước khi kết luận phạm vi ảnh hưởng.

### Bước 4: So sánh trước và sau

Chọn hai cửa sổ có ý nghĩa:

| Nội dung | Cửa sổ trước | Cửa sổ sau |
|---|---|---|
| Thời lượng | Cùng độ dài hoặc có cách chuẩn hóa | Cùng nguyên tắc |
| Tài nguyên | Cùng tập instance cần đánh giá | Ghi thay đổi nếu có |
| Workload | Ghi số request hoặc hoạt động tham chiếu | Ghi mức tương ứng |
| Collection | Agent và cấu hình đã biết | Ghi restart hoặc thay đổi |
| Phát hành | Phiên bản đang chạy | Phiên bản mới |

Nếu dùng khoảng khác độ dài, không so tổng count mà bỏ qua sự khác biệt đó. Nếu workload khác loại, cùng request volume cũng chưa bảo đảm tải database tương đương.

### Bước 5: Tìm samples trong khoảng bất thường

Lọc source, instance, thời gian và query theo ngữ cảnh được sản phẩm cung cấp. Mở một vài samples liên quan thay vì chọn tùy ý sample có duration lớn nhất của cả ngày.

Ghi lại các trường thực sự có. Nếu plan hoặc trace không có, giữ trạng thái “chưa có dữ liệu” và xác định bước tiếp theo.

### Bước 6: Kiểm tra các giả thuyết khác

Kết hợp:

- Host/cloud metrics để xem tài nguyên.
- Integration metrics về connections, hoạt động hoặc replication.
- Wait/blocking theo khả năng engine.
- Logs cho lỗi và sự kiện liên quan.
- APM cho request và lần gọi từ ứng dụng.

Các tín hiệu phải cùng phạm vi và thời gian. Sự trùng thời điểm chỉ là đầu mối, chưa phải kết luận nhân quả.

## 11. Đọc samples cùng plans và APM

### 11.1. Explain plan là bằng chứng bổ sung

Plan giúp đặt câu hỏi về cách truy cập dữ liệu, join, lọc hoặc ước lượng. Không phải mọi sample có plan và không phải mọi plan thể hiện cùng loại số liệu.

Giữ các nguyên tắc:

- Cost không phải mili giây.
- Không so cost giữa các engine như cùng đơn vị hiệu năng.
- Một scan chưa tự chứng minh thiếu index.
- Một index xuất hiện trong plan chưa tự chứng minh query đã tối ưu.
- Không có sample dùng một index chưa đủ để kết luận có thể xóa index đó.

Muốn thay đổi query hoặc index, cần kiểm tra thêm workload và tác động ghi/đọc trong môi trường phù hợp.

### 11.2. Liên kết với APM cần được thiết lập

DBM và APM có cơ chế correlation theo engine, SDK, driver và propagation mode được hỗ trợ. Nếu sample liên quan một trace được APM thu, giao diện có thể đưa bạn sang ngữ cảnh request đó. Không mặc định mọi query sample đều có trace. [Correlate Database Monitoring and Traces](https://docs.datadoghq.com/database_monitoring/connect_dbm_and_apm/).

Một trình tự phù hợp là:

```text
Pattern tạo tải
  → instance bị ảnh hưởng
  → sample trong thời điểm sự cố
  → trace liên quan nếu có
  → endpoint/tác vụ và phiên bản ứng dụng
```

Nếu trace không có, bạn vẫn có thể điều tra DBM trong giới hạn dữ liệu database. Không cần bật một tính năng khác chỉ để làm đầy mọi ô trong biên bản.

### 11.3. Không trừ latency khác tập để kết luận network

APM database span 200 ms và DBM average latency 40 ms có thể không đo cùng lần chạy, cùng tập hoặc cùng đoạn hoạt động.

Không coi 160 ms chênh lệch chắc chắn là network. Trước hết xác định ngữ nghĩa, correlation và những phần thời gian được instrumentation bao phủ.

## 12. Khi số liệu thiếu hoặc khác kỳ vọng

### 12.1. Giữ nguyên mẫu điều tra

Chọn một signature, một instance và một khoảng thời gian. Nếu liên tục thay cả ba, bạn khó phân biệt dữ liệu thay đổi với cách truy vấn thay đổi.

Sau đó phân loại:

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Không có DBM data | Agent, cấu hình DBM, quyền, nguồn và đường gửi |
| Có metrics hệ thống nhưng thiếu query metrics | Điều kiện DBM phía database và check |
| Chỉ thiếu một pattern | Phạm vi, tập top, nguồn thống kê, workload thực tế |
| Có sample nhưng biểu đồ trống | Pattern có query metrics riêng trong khoảng không? |
| Có query metrics nhưng không có sample | Sampling, thời gian, bộ lọc và đường samples |
| Statement bị cắt | Giới hạn text và cấu hình nguồn theo engine |
| Nhiều database bị gộp | Tags hoặc identity có ghi đè chiều dữ liệu không? |
| Số liệu gián đoạn sau restart | Trạng thái collection và thống kê nguồn |
| So native stats thấy khác | Cumulative/delta, khoảng thời gian, đơn vị và tập query |

### 12.2. Bắt đầu bằng trạng thái check

Với PostgreSQL, hướng dẫn troubleshooting đề xuất kiểm tra Agent status, lỗi cấu hình và các mục collection riêng cho query metrics/query samples. Có system metrics chưa chứng minh check DBM đang thu đúng. [Troubleshooting DBM for Postgres](https://docs.datadoghq.com/database_monitoring/setup_postgres/troubleshooting/).

Có thể dùng lệnh kiểm tra trạng thái theo cách cài Agent của môi trường. Chỉ đọc phần liên quan; tránh đưa credential hoặc nội dung nhạy cảm từ log chẩn đoán vào báo cáo chia sẻ.

Khi Agent thu được nhưng Datadog chưa có dữ liệu, kiểm tra đường đến các DBM intake tương ứng với site. Không chỉ thử một endpoint metrics tổng quát rồi kết luận mọi đường DBM đều thông. [Troubleshooting Database Monitoring](https://docs.datadoghq.com/database_monitoring/troubleshooting/).

### 12.3. So với thống kê nguồn phải cùng ngữ nghĩa

Trong PostgreSQL, `pg_stat_statements` cung cấp thống kê theo các chiều như database ID, user ID và query ID; đây không chỉ là một hàng cho mỗi chuỗi văn bản. Nguồn này có các counters và cơ chế quản lý thống kê của nó. [PostgreSQL 18: pg_stat_statements](https://www.postgresql.org/docs/18/pgstatstatements.html).

Nếu được cấp quyền trong môi trường thực hành, một truy vấn đọc minh họa là:

```sql
SELECT dbid,
       userid,
       queryid,
       calls,
       total_exec_time
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 5;
```

Kết quả này không phải báo cáo mặc định “top 5 trong 15 phút vừa rồi”. Các số phụ thuộc lịch sử thống kê tại nguồn. Muốn so một cửa sổ, phải hiểu cách lấy chênh lệch, reset và phạm vi theo phiên bản.

Không coi `queryid` của engine là cùng giá trị với `query_signature` của Datadog. Sử dụng mapping và ngữ cảnh được công cụ cung cấp, không nối bằng cách đoán hai số hash giống nhau.

Không reset thống kê chỉ để làm dữ liệu trông thuận tiện cho bài thử. Reset có thể làm mất ngữ cảnh của những người đang vận hành database.

## 13. Từ điều tra sang dashboard và cảnh báo

Một dashboard hữu ích nên giữ được hai mức:

| Mức | Nội dung |
|---|---|
| Workload tổng thể | Hoạt động, tài nguyên, số lần gọi và thời gian tích lũy |
| Pattern cần theo dõi | Signature, instance, xu hướng và đường đi tới samples |

Không đưa mọi signature thành một widget riêng. Chọn các pattern có lý do vận hành và ghi người sở hữu.

Khi query text thay đổi cấu trúc sau phát hành, nhận diện nhóm có thể thay đổi. Một monitor gắn cứng signature cũ cần được xem lại trong quy trình rollout; không mặc định không còn dữ liệu là query đã được tối ưu.

### 13.1. Chọn điều kiện theo loại dữ liệu

DBM monitor có thể theo dõi dữ liệu như query samples hoặc explain plans, với các tình huống như query chờ hoặc duration vượt ngưỡng. Query metrics cũng có thể được dùng theo các khả năng metric tương ứng. [Database Monitoring Monitor](https://docs.datadoghq.com/monitors/types/database_monitoring/).

Phải hiểu monitor đang đếm:

- Metrics về số lần thực thi.
- Samples được quan sát.
- Events hoặc records theo loại được chọn.

Một điều kiện dựa trên samples không tự trở thành điều kiện “mọi request chậm đều được đếm”.

### 13.2. Mất dữ liệu cần một kỳ vọng hợp lý

Một pattern chạy mỗi đêm không nên được kỳ vọng báo liên tục ban ngày.

Tách hai câu hỏi:

1. Query quan trọng có hành vi bất thường không?
2. Đường collection có còn khỏe không?

Kết hợp trạng thái Agent, lỗi check và các nguồn khỏe dự kiến với monitor hiệu năng. Đừng dùng sự vắng mặt của một sample hiếm làm health check duy nhất.

## 14. Tình huống thực hành: query tăng tải sau rollout

Giả sử endpoint kiểm tra đơn hàng tăng total database time sau phát hành.

### 14.1. Quan sát đầu tiên

Trong hai cửa sổ giả định cùng độ dài và cùng instance:

| Giai đoạn | Calls của pattern A | Average latency | Total time |
|---|---:|---:|---:|
| Trước | 6.000 | 10 ms | 60 giây |
| Sau | 18.000 | 10 ms | 180 giây |

Nhóm không kết luận query chậm hơn. Dữ liệu gợi ý pattern được gọi nhiều hơn.

Họ kiểm tra lưu lượng ứng dụng. Nếu request volume chỉ tăng nhẹ, cần điều tra số database calls trên mỗi request hoặc tác vụ.

### 14.2. Dùng samples và APM

Samples giúp xác nhận query, instance và client liên quan. Khi có correlation, APM cho thấy một phiên bản ứng dụng thực hiện lặp truy vấn trong quá trình xử lý.

Bằng chứng cần lưu gồm:

- Signature và normalized statement.
- Hai cửa sổ thời gian.
- Instance, database và user liên quan.
- Số calls, latency, total time.
- Samples hoặc trace chứng minh đường gọi.
- Phiên bản và thời điểm rollout.

### 14.3. Đánh giá sau thay đổi

Sau khi sửa cách gọi, nhóm kiểm tra:

- Kết quả nghiệp vụ vẫn đúng.
- Calls trên mỗi request giảm.
- Total time giảm trong tải tương đương.
- Không có một pattern khác tăng bất thường.
- Error rate hoặc latency người dùng không xấu đi.
- Collection vẫn hoạt động với cấu hình đã biết.

Một query tụt khỏi top chưa đủ để chứng minh thay đổi thành công. Có thể query đổi signature, workload chuyển sang nơi khác hoặc đường collection gặp lỗi.

### 14.4. Một kết quả khác dẫn tới hướng điều tra khác

Nếu calls giữ nguyên nhưng latency tăng mạnh, nhóm sẽ ưu tiên samples trong thời điểm chậm, wait/blocking, plan và tài nguyên.

Nếu chỉ một instance chậm, họ sẽ giữ phạm vi đó thay vì sửa query toàn hệ thống ngay.

Cùng một pattern có thể cần nhiều giả thuyết. Mục tiêu của DBM là thu hẹp bằng chứng, không thay thế việc xác nhận nguyên nhân.

## 15. Bài thực hành và tiêu chí hoàn thành

### Nhiệm vụ

Chọn một database có DBM đã được cấu hình trong môi trường thực hành, hoặc dùng dữ liệu giả lập nếu chưa có môi trường.

1. Ghi engine, instance, môi trường và cửa sổ thời gian.
2. Chọn một pattern có dữ liệu.
3. Lấy normalized statement và signature từ Datadog.
4. Ghi số lần gọi, latency và tổng thời gian theo ý nghĩa cột.
5. Giải thích vì sao bạn ưu tiên pattern đó.
6. Tách theo instance hoặc chiều liên quan nếu có nhiều nguồn.
7. Tìm samples cùng phạm vi.
8. Ghi một sample có gì và chưa có gì.
9. Kiểm tra plan hoặc APM nếu tính năng và dữ liệu có sẵn.
10. So một cửa sổ trước/sau phù hợp.
11. Nêu ít nhất một giả thuyết khác có thể giải thích dữ liệu.
12. Ghi bước kiểm chứng tiếp theo và chủ sở hữu.

Không tạo tải nặng, bật thu thập tham số thật hoặc thay đổi database production chỉ để hoàn thành bài.

### Mẫu báo cáo

```text
Câu hỏi vận hành:
Engine và phiên bản:
Database instance:
Database/user/phạm vi:
Khoảng thời gian và múi giờ:
Query signature:
Normalized statement:
Số lần gọi hoặc tần suất:
Latency và loại thống kê:
Total time:
Tỷ trọng và phạm vi mẫu số:
Sample đã xem:
Thời điểm và ngữ cảnh sample:
Plan hoặc APM liên quan:
Giới hạn collection/sampling:
Điều đã có bằng chứng:
Điều còn là giả thuyết:
Bước kiểm chứng tiếp theo:
Chủ sở hữu:
```

### Tiêu chí hoàn thành

Bạn hoàn thành bài khi:

- Không nhầm một pattern với một lần thực thi.
- Dùng signature cùng instance và thời gian để giữ ngữ cảnh.
- Phân biệt tăng số lần gọi với tăng thời gian mỗi lần.
- Không lấy trung bình các trung bình khi tải giữa nhóm khác nhau.
- Không dùng sample count làm execution count đầy đủ.
- Giải thích được trường hợp có sample nhưng thiếu metrics riêng.
- Không gọi total time hoặc percent time là CPU usage.
- Lưu kết luận và giới hạn đủ để đồng nghiệp kiểm chứng.

Với cách làm này, query metrics giúp nhận ra xu hướng, normalized query giữ đối tượng phân tích nhất quán và query samples cung cấp bằng chứng cụ thể để tiến tới nguyên nhân.
