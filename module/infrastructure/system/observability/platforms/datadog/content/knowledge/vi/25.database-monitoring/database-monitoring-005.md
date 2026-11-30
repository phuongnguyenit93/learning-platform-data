# Đọc explain plan và tìm truy vấn chậm

Một truy vấn chậm có thể đọc quá nhiều hàng, chọn sai thứ tự join, phải sort lượng dữ liệu lớn hoặc chờ một transaction khác. Cũng có trường hợp SQL chạy nhanh trong database nhưng ứng dụng mất nhiều thời gian chờ connection pool hay truyền kết quả. Explain plan giúp hiểu đường thực thi của database; cần đặt nó cạnh metrics, activity, query samples và APM để tìm đúng nguyên nhân.

Bài học thuộc chương **Cơ sở dữ liệu**, sử dụng Datadog Database Monitoring (DBM) để chọn truy vấn đáng điều tra, đọc plan PostgreSQL/MySQL và kiểm chứng một thay đổi. Các query, plan và số liệu dưới đây là ví dụ tự dựng cho môi trường thử nghiệm, không phải kết quả đo trên database của người học. Tên field, loại plan và khả năng thu thập còn tùy engine, phiên bản và cấu hình DBM.

## 1. Chọn đúng câu hỏi trước khi mở plan

“Truy vấn chậm” có ít nhất ba nghĩa vận hành khác nhau:

| Câu hỏi | Dữ liệu cần nhìn | Hướng ưu tiên |
| --- | --- | --- |
| Người dùng nào đang chờ lâu? | Trace, latency đầu cuối, query liên quan | Tác động tới yêu cầu cụ thể |
| Query nào chiếm nhiều thời gian database? | Số lượt, thời gian mỗi lượt, tổng thời gian | Giảm tải chung |
| Vì sao một nhóm query vừa chậm hơn? | Timeline, plan, workload và thay đổi triển khai | Tìm nguyên nhân hồi quy |

Một query mất 20ms nhưng chạy hàng trăm nghìn lần có thể đóng góp tổng thời gian lớn. Một query báo cáo mất vài giây nhưng chỉ chạy một lần có thể ít ảnh hưởng tải chung, dù vẫn quan trọng với người dùng của báo cáo ấy.

Xác định mục tiêu: giảm thời gian phản hồi, giảm tải database, giảm timeout hay bảo đảm một tác vụ hoàn tất. Chọn query theo tác động đó, không chỉ theo dòng có cost lớn nhất hoặc thời gian mẫu dài nhất.

## 2. Từ Query Metrics đến một ứng viên điều tra

Trong DBM, chọn engine và lọc đúng environment, instance, database và cửa sổ thời gian. Dùng Query Metrics để tìm xu hướng trên normalized query: số lượt thực thi, duration và mức đóng góp thời gian trong phạm vi dữ liệu được theo dõi. Không coi danh sách này là kho lưu mọi SQL đã từng chạy. [Datadog: Exploring Query Metrics](https://docs.datadoghq.com/database_monitoring/query_metrics/).

Một bảng giả định trong mười phút:

| Nhóm query | Số lượt | Thời gian trung bình/lượt | Tổng thời gian minh họa |
| --- | --- | --- | --- |
| A: tra đơn hàng | 100.000 | 20ms | 2.000 giây |
| B: báo cáo tháng | 20 | 5 giây | 100 giây |
| C: cập nhật giỏ hàng | 2.000 | 150ms | 300 giây |

Các phép nhân giúp hình dung tác động, không thay thế định nghĩa metric thực tế của engine. Tổng thời gian có thể lớn hơn thời gian đồng hồ của cửa sổ vì nhiều query chạy đồng thời. Nó cũng không đồng nhất với số giây CPU.

Nếu A tăng số lượt nhưng thời gian mỗi lượt ổn định, điều tra lượng gọi hoặc N+1 trước. Nếu C giữ số lượt nhưng thời gian mỗi lượt tăng mạnh, ưu tiên plan, waits và tài nguyên. Nếu B vi phạm thời hạn nghiệp vụ, vẫn có lý do ưu tiên B dù tổng tải thấp hơn.

## 3. Khóa phạm vi để tránh so hai workload khác nhau

Ghi lại engine/version, instance, primary/replica, database/schema, query signature, thời gian và múi giờ. Nối thêm version ứng dụng, user/role và nguồn gọi nếu có. Một normalized query có thể gom nhiều giá trị tham số với hành vi rất khác nhau.

Ví dụ cùng dạng query lấy đơn hàng theo tenant: tenant nhỏ có vài trăm hàng, tenant lớn có hàng triệu hàng. Trung bình của cả hai có thể thay đổi chỉ vì tỷ trọng tenant lớn tăng. Một plan phù hợp cho nhóm nhỏ chưa chắc tốt cho nhóm lớn.

Khi so trước/sau, giữ tương đương các yếu tố có ảnh hưởng: loại tham số, khối lượng dữ liệu, concurrency, cache, tài nguyên instance và cấu hình phiên. Nếu không giữ được, ghi rõ khác biệt và giới hạn kết luận.

Đừng mang query text có thông tin thật vào tài liệu hoặc kênh chia sẻ. Sử dụng định danh quan sát, cấu trúc SQL đã kiểm tra và dữ liệu giả khi tái hiện. Request ID và giá trị tham số gần như duy nhất phù hợp tra cứu có kiểm soát, không nên trở thành metric tag tạo cardinality lớn.

## 4. Query metrics, sample và plan trả lời ba việc khác nhau

```mermaid
flowchart LR
    A[Query Metrics: chọn nhóm có tác động] --> B[Activity và Samples: tìm ngữ cảnh]
    B --> C[Explain Plan: đọc đường xử lý dự kiến]
    C --> D[Waits, tài nguyên và APM: kiểm tra nguyên nhân]
    D --> E[Thử một thay đổi và đo lại]
```

Query metrics mô tả thống kê theo thời gian. Sample là ảnh chụp ở một thời điểm, không phải nhật ký đầy đủ mọi lần thực thi. Plan mô tả cách engine dự kiến xử lý; chỉ những field actual được thu đúng cơ chế mới là số liệu thực thi ở node. [Datadog: Exploring Query Samples](https://docs.datadoghq.com/database_monitoring/query_samples/).

Một query dài dễ xuất hiện trong ảnh chụp activity hơn query rất ngắn. Không đếm sample rồi dùng làm số lượt thực thi toàn hệ thống. Nếu query không có plan, kiểm tra tính năng thu, quyền, loại query và giới hạn hỗ trợ trước khi kết luận nó không quan trọng.

Khi mở sample, ghi timestamp, instance và plan liên quan. Đừng ghép một plan ở replica hôm qua với một timeout ở primary hôm nay chỉ vì SQL chuẩn hóa giống nhau.

## 5. Phân biệt estimated plan và actual execution

`EXPLAIN` thông thường cung cấp dự kiến của optimizer. Nó cho biết scan, join, sort và ước lượng rows/cost, nhưng không chứng minh query đã chạy mất bao lâu trong hoàn cảnh sự cố.

`EXPLAIN ANALYZE` thực thi câu lệnh rồi bổ sung thống kê thực tế theo cơ chế engine. Với PostgreSQL, `ANALYZE` có thể thực thi cả câu lệnh thay đổi dữ liệu; rollback không hoàn tác mọi loại tác động bên ngoài hoặc mọi chi phí đã phát sinh. Chỉ chạy trong phạm vi được phép và hiểu rõ query. [PostgreSQL 16: EXPLAIN](https://www.postgresql.org/docs/16/sql-explain.html).

Ngay cả query SELECT cũng có thể tiêu tốn CPU/I/O, giữ snapshot hoặc gọi function có side effect. Dùng database thử, dữ liệu giả, giới hạn thời gian và kế hoạch dừng. `EXPLAIN` không có ANALYZE vẫn cần quyền, planning và truy cập metadata; không xem nó là thao tác hoàn toàn miễn phí.

Plan hiển thị trong Datadog không mặc nhiên là kết quả `EXPLAIN ANALYZE`. Nếu chỉ có startup cost, total cost, plan rows và plan width, đọc chúng là ước lượng. Không đổi nhãn “cost” thành mili giây trong báo cáo.

## 6. Cách đọc một cây plan

Bắt đầu bằng hình dạng cây: dữ liệu đến từ bảng/index nào, được lọc ở đâu, join thế nào rồi sort/aggregate/limit ở đâu. Với plan dạng cây thông thường, node con cung cấp dữ liệu cho node cha; đọc đường đi từ nguồn dữ liệu tới kết quả.

Một cấu trúc minh họa:

```text
Limit
  Sort theo thời gian tạo giảm dần
    Nested Loop
      Scan orders theo tenant
      Lookup customers cho từng hàng phù hợp
```

Không phải engine luôn chạy toàn bộ node con tới hết. `LIMIT`, EXISTS hoặc cơ chế thực thi khác có thể dừng sớm. Parallelism, nhánh không chạy và materialization cũng làm cách suy luận khác một pipeline tuần tự đơn giản.

Tìm nơi lượng dữ liệu còn lớn khi đi lên cây, nơi một công việc bị lặp nhiều lần và nơi cần gom đủ dữ liệu trước khi trả kết quả. Không chọn node “ở cuối trang” làm thủ phạm chỉ theo vị trí hiển thị.

## 7. PostgreSQL: đọc các field cốt lõi

Ví dụ cú pháp rút gọn:

```text
Index Scan ... (cost=0.42..85.10 rows=20 width=48)
               (actual time=0.030..0.120 rows=18 loops=1)
```

`cost` dùng đơn vị ước lượng của planner; cặp số thể hiện startup và tổng cost dự kiến. `rows` trong phần ước lượng là số hàng node dự kiến phát ra, không phải luôn là số hàng đã đọc từ bảng. `width` là độ rộng hàng dự kiến. Trong actual, thời gian dùng mili giây; khi node chạy nhiều lần, time và rows được trình bày theo trung bình mỗi lần, cùng `loops`. [PostgreSQL 16: Using EXPLAIN](https://www.postgresql.org/docs/16/using-explain.html).

Hai hệ quả thực hành:

- Muốn hiểu lượng công việc lặp, xem cả `rows` và `loops`; một lookup nhỏ có thể trở thành rất nhiều lookup.
- Cost và time ở node cha có tính bao hàm công việc con theo cách báo cáo plan, nên không cộng mọi node để ra tổng thời gian.

Với parallel plan, còn có worker và thời gian chồng lấp. Không dùng phép trừ time cha trừ mọi time con như một công thức self time luôn đúng. Xem chú thích engine và dạng plan thực tế trước khi tính toán sâu.

## 8. Đọc rows, filter và loops như lượng công việc

Xét một node scan có 60.000 hàng đầu ra nhưng đã loại thêm 1.740.000 hàng bằng filter. Query chỉ trả 50 hàng cuối cùng, nhưng trước đó có thể phải kiểm tra lượng dữ liệu lớn. Con số 50 trên kết quả không mô tả toàn bộ công việc.

Một node inner lookup có `actual rows=1`, `loops=80.000` cho thấy nó được gọi rất nhiều lần. Nếu mỗi lần tốn khoảng 0.01ms, đóng góp lặp có thể đáng kể. Đây là cách nhận diện khu vực cần phân tích, không phải lý do cộng thời gian node này thêm lần nữa vào tổng node cha.

Tỷ lệ ước lượng/thực tế lệch mạnh là đầu mối, nhưng kiểm tra điều kiện đọc: rows có được lấy trung bình theo loop không, node có bị dừng sớm do LIMIT không và nhánh có thực sự chạy không? So một estimate cho toàn bộ node với actual của một nhánh chỉ chạy một phần dễ dẫn tới kết luận sai.

Tập trung vào nơi sai lệch bắt đầu rồi xem nó lan tới lựa chọn join, cấp bộ nhớ hoặc thứ tự xử lý. Một node phía trên có estimate sai có thể chỉ thừa hưởng lỗi từ node con.

## 9. Scan nào cũng cần ngữ cảnh

| Kiểu quan sát | Điều nó gợi ý | Việc cần xác minh |
| --- | --- | --- |
| Sequential/table scan | Đọc phạm vi bảng thay vì lookup chọn lọc | Bảng nhỏ, trả nhiều hàng hay thiếu đường lọc? |
| Index scan/range scan | Dùng index giới hạn hoặc truy cập theo thứ tự | Đọc bao nhiêu entry và bao nhiêu hàng bảng? |
| Bitmap scan trong PostgreSQL | Gom vị trí phù hợp rồi truy cập heap | Tỷ lệ chọn lọc, recheck và lượng page |
| Index-only/covering path | Có khả năng lấy cột từ index | Điều kiện engine và việc còn phải đọc bảng |

Không đặt mục tiêu loại bỏ mọi table scan. Với bảng nhỏ hoặc query lấy phần lớn dữ liệu, scan tuần tự có thể hợp lý. Ngược lại, thấy tên index không chứng minh query nhanh: nó có thể phải đi qua rất nhiều entry hoặc lookup bảng ngẫu nhiên.

Hỏi câu cụ thể: “Cần trả bao nhiêu hàng, đã phải đọc bao nhiêu, và có thể giới hạn sớm hơn bằng điều kiện hoặc thứ tự index không?” Sau đó đo lại thay vì ép optimizer dùng index chỉ để plan trông đẹp.

## 10. Join: xem kích thước hai phía và số lần lặp

Nested loop có thể tốt khi phía ngoài nhỏ và phía trong lookup hiệu quả. Nếu estimate phía ngoài quá thấp nhưng actual rất lớn, phần lookup có thể bị lặp vượt dự kiến. Truy nguyên độ chọn lọc phía ngoài, điều kiện join và index phía trong.

Hash join cần xây cấu trúc hash và có thể phát sinh spill khi tài nguyên không phù hợp. Merge join cần đầu vào theo thứ tự cần thiết, có thể phải sort trước. Tên join tự nó không quyết định tốt/xấu; kích thước dữ liệu, phân phối, điều kiện và tài nguyên mới giải thích chi phí.

Một join làm tăng số hàng bất ngờ cũng có thể xuất phát từ lỗi logic: thiếu điều kiện, quan hệ nhiều-nhiều ngoài dự kiến hoặc dữ liệu trùng. Kiểm tra ý nghĩa và tính đúng trước khi thêm index để chạy nhanh một kết quả sai.

Khi dự kiến sửa thứ tự join hoặc thêm hint, dùng thay đổi đó như thử nghiệm có giới hạn. Một hint có lợi cho một tham số hôm nay có thể kém cho tập dữ liệu ngày mai. Ưu tiên hiểu thống kê và đường truy cập trước khi khóa lựa chọn optimizer.

## 11. Sort, aggregate, LIMIT và spill

Sort có thể cần xử lý nhiều hàng trước khi trả những hàng đầu. `LIMIT 50` không bảo đảm engine chỉ đọc 50 hàng nếu chưa có đường lấy đúng thứ tự. Aggregate cũng có thể phải đọc lượng dữ liệu lớn để tạo kết quả nhỏ.

Tìm dấu hiệu sort/hash dùng tài nguyên ngoài bộ nhớ, lượng dữ liệu tạm và thời gian tương ứng. Một top-N sort có thể dùng ít bộ nhớ nhưng vẫn phải đọc tất cả hàng ứng viên trước đó. Tăng memory không giảm được phần scan quá lớn ấy.

Trong PostgreSQL, `work_mem` liên quan các thao tác như sort/hash, không phải một ngân sách duy nhất chia chung cho mọi query. Nhiều thao tác và phiên đồng thời có thể cùng tiêu thụ bộ nhớ. Không tăng toàn cục chỉ từ một plan spill. [PostgreSQL 16: Resource Consumption](https://www.postgresql.org/docs/16/runtime-config-resource.html).

Với MySQL, `Using filesort` mô tả bước sắp xếp bổ sung, không tự chứng minh có ghi ra đĩa. Đọc thêm phương thức thực thi, dữ liệu tạm và I/O trước khi kết luận storage chậm. [MySQL 8.0: ORDER BY Optimization](https://dev.mysql.com/doc/refman/8.0/en/order-by-optimization.html).

## 12. Ước lượng sai: thống kê, dữ liệu lệch và tương quan

Optimizer dựa vào thống kê để chọn plan. Sau thay đổi dữ liệu lớn, hoặc khi dữ liệu phân phối rất lệch, estimate có thể không còn phản ánh nhóm query cần điều tra. Các cột tương quan cũng có thể khiến ước lượng kết hợp khác nhiều thực tế.

Ví dụ tenant lớn có tỷ lệ `status='pending'` khác hẳn toàn bảng. Ước lượng riêng từng cột rồi kết hợp có thể kém cho tenant ấy. Điều tra mức cập nhật thống kê và khả năng dùng thống kê mở rộng của engine, thay vì kết luận một lần ANALYZE chắc chắn sửa được mọi query. [PostgreSQL 16: Statistics Used by the Planner](https://www.postgresql.org/docs/16/planner-stats.html).

ANALYZE là một thao tác bảo trì cần quyền, tài nguyên và phạm vi phù hợp. Không chạy lại liên tục trên mọi bảng trong lúc incident chỉ để tìm một plan khác. Trong lab, thay đổi có kiểm soát và lưu cả estimate lẫn actual trước/sau.

Một estimate sai lớn cũng chưa tự chứng minh thời gian chậm do lỗi ấy. Nếu runtime đang chờ lock, thay thống kê có thể không giải quyết triệu chứng hiện tại. Cần ghép plan với activity và waits.

## 13. MySQL: đọc output theo định dạng đang dùng

MySQL có dạng bảng, JSON và TREE tùy phiên bản/lệnh. Bắt đầu bằng các field của output truyền thống:

| Field | Cách đọc ngắn |
| --- | --- |
| `type` | Cách truy cập/join của bảng trong plan |
| `possible_keys` | Index có thể được xem xét, không phải đã dùng |
| `key` | Index được chọn |
| `rows` | Ước lượng hàng cần kiểm tra |
| `filtered` | Ước lượng phần trăm còn qua điều kiện |
| `Extra` | Thông tin bổ sung về xử lý |

`rows × filtered / 100` giúp hình dung hàng còn lại cho bước tiếp, nhưng vẫn là ước lượng. `type=index` có thể là scan index, khác một lookup trả rất ít hàng. [MySQL 8.0: EXPLAIN Output Format](https://dev.mysql.com/doc/refman/8.0/en/explain-output.html).

Đừng đọc `Using index` và `Using index condition` như cùng một điều. Một bên liên quan khả năng đáp ứng từ index; bên kia liên quan đẩy điều kiện xuống bước truy cập index. Đối chiếu định nghĩa và cột thực tế cần lấy của query, không chỉ tên index.

`EXPLAIN ANALYZE` của MySQL thực thi câu lệnh và đưa timing/rows/loops theo output được hỗ trợ. Trên MySQL 8.0, không suy mọi format của EXPLAIN đều dùng được với ANALYZE. [MySQL 8.0: EXPLAIN Statement](https://dev.mysql.com/doc/refman/8.0/en/explain.html).

## 14. Ví dụ: lấy đơn hàng mới nhất của một tenant

Query giả định:

```sql
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = 42
  AND status = 'pending'
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

Giả sử bảng lớn, chưa có index phù hợp và lab thu được plan **minh họa rút gọn** sau. Các số dùng để tập cách đọc, không phải kết quả benchmark:

```text
Limit   (actual time=780.000..780.020 rows=50 loops=1)
  Sort  (actual time=779.990..780.000 rows=50 loops=1)
    Sort Key: created_at DESC, id DESC
    Sort Method: top-N heapsort  Memory: 32kB
    Seq Scan on orders
      (estimated rows=1200)
      (actual time=0.080..778.000 rows=60000 loops=1)
      Filter: tenant_id = 42 AND status = 'pending'
      Rows Removed by Filter: 1740000
```

Đọc theo chuỗi bằng chứng:

1. Kết quả cuối là 50 hàng, nhưng scan đã kiểm tra khoảng 1,8 triệu hàng.
2. Scan phát ra 60.000 hàng phù hợp rồi sort chọn nhóm đầu.
3. Top-N sort không cần giữ toàn bộ kết quả trong memory, nhưng nguồn vẫn đọc nhiều.
4. Ước lượng 1.200 so với actual 60.000 là đầu mối về độ chọn lọc/thống kê.
5. Phần lớn thời gian quan sát nằm trên đường scan, nên chỉ tăng memory sort không phải giả thuyết đầu tiên.

Một ứng viên kiểm chứng là index phù hợp điều kiện lọc và thứ tự. Một hướng khác cần kiểm tra là thống kê của tenant/status. Hai việc có thể cùng hữu ích nhưng nên thử lần lượt để biết điều gì tạo khác biệt.

## 15. Đề xuất index như một giả thuyết

Trong database lab PostgreSQL, một index ứng viên cho query trên là:

```sql
CREATE INDEX orders_tenant_status_created_id_idx
ON orders (tenant_id, status, created_at DESC, id DESC);
```

Ý tưởng là giới hạn theo tenant/status trước rồi duyệt theo thứ tự thời gian và id để tìm những hàng đầu. Đây là giả thuyết dựa trên query cụ thể, cần kiểm chứng với phân phối dữ liệu và các workload còn lại. Quy tắc multicolumn phụ thuộc loại index và phiên bản engine. [PostgreSQL 16: Multicolumn Indexes](https://www.postgresql.org/docs/16/indexes-multicolumn.html).

Plan tốt hơn có thể bỏ bước sort riêng và giảm lượng hàng phải đọc. Không hứa một mức tốc độ cố định hoặc khẳng định luôn được chọn. Với query lấy `total_amount`, index trên chưa chứa mọi cột được chọn, nên đừng mặc định kết quả là index-only scan.

Đo thêm kích thước index, overhead ghi, thời gian build và ảnh hưởng các query khác. DDL trên production cần phương án triển khai, xử lý lock và thu hồi theo engine; câu CREATE INDEX trong lab không phải chỉ thị chạy trực tiếp trên hệ thống đang phục vụ.

Nếu thay SQL, kiểm tra vẫn trả đúng tập hàng, thứ tự và quy tắc phân trang. Giảm latency bằng cách vô tình bỏ dữ liệu hoặc đổi nghiệp vụ không được xem là tối ưu thành công.

## 16. Buffers và I/O: đọc đúng lớp cache

Trong PostgreSQL, thông tin BUFFERS có thể giúp phân biệt vùng phải truy cập nhiều block và vùng chủ yếu dùng cache. Nhưng shared block read không tự chứng minh mỗi block đều được đọc từ thiết bị vật lý: còn có cache hệ điều hành và storage. Shared hit cũng không có nghĩa query không tốn CPU.

Đối chiếu buffer metrics, I/O timing khi được bật, latency/throughput storage và trạng thái cache. Không cộng buffer ở mọi node như các block vật lý duy nhất, vì cách báo cáo có thể bao hàm công việc con và lượt truy cập lặp.

Một lần chạy sau nhanh hơn trước có thể do cache đã được làm nóng bởi chính lần đo đầu. Ghi thứ tự chạy, thử lặp và so các điều kiện tương đương. Không xóa cache production để làm benchmark “công bằng”.

Nếu cùng plan mà thời gian biến động mạnh, nhìn cả I/O contention, CPU, concurrency và hoạt động bảo trì. Chỉ số plan không thay thế dữ liệu tài nguyên theo cùng cửa sổ thời gian.

## 17. Plan không giải thích toàn bộ thời gian chờ

Một query dùng index tốt vẫn có thể đợi transaction khác giữ lock. Một transaction lâu, kể cả ở trạng thái không chủ động chạy query, có thể giữ tài nguyên khiến request khác chờ. Theo dõi activity, wait type/event và quan hệ blocking được engine cung cấp. [PostgreSQL 16: Monitoring Statistics](https://www.postgresql.org/docs/16/monitoring-stats.html).

Lập dòng thời gian từ ứng dụng:

```text
Nhận request
  -> chờ connection pool
  -> gửi SQL
  -> database xử lý/chờ
  -> truyền và đọc kết quả
  -> chuyển đổi dữ liệu
  -> trả phản hồi
```

Nếu DBM cho thời gian xử lý thấp nhưng trace ứng dụng dài, kiểm tra ranh giới span và nơi chờ. Một span driver có thể bao gồm các thành phần khác một metric engine. Đồng thời, một query trả hàng rất lớn có thể chậm ở truyền/đọc kết quả dù đường scan không bất thường.

Đừng tự kill blocker dựa trên một sample. Xác nhận transaction, chủ sở hữu, thời gian giữ và hậu quả rollback trước khi có hành động vận hành. Mục tiêu của đọc plan là giải thích đường xử lý; xử lý transaction là một quyết định khác cần bằng chứng nghiệp vụ.

## 18. Parameter và prepared statement có thể đổi plan

Cùng cấu trúc SQL nhưng giá trị tham số khác có thể cần đường truy cập khác. Với prepared statement, engine còn có cơ chế chọn plan phụ thuộc tham số hoặc dùng plan chung. Trong PostgreSQL, generic và custom plan là những khái niệm cần xem khi tái hiện khác hành vi ứng dụng. [PostgreSQL 16: PREPARE](https://www.postgresql.org/docs/16/sql-prepare.html).

Khi chạy EXPLAIN bằng client quản trị với literal, có thể không tái hiện cùng mode mà ứng dụng dùng. Role, search path, cấu hình phiên, kiểu dữ liệu tham số và thống kê tại lúc thu cũng ảnh hưởng. Ghi chúng vào hồ sơ trước khi nói “query chạy tay nhanh nên database không có vấn đề”.

Dữ liệu đã chuẩn hóa có thể không giữ giá trị tham số cần cho tái hiện. Dùng dữ liệu giả đại diện cho nhóm phân phối thay vì đưa bí mật vào comments hoặc bật thu tham số thật rộng khắp. Nếu cần tính năng thu tham số, đánh giá quyền và chính sách dữ liệu riêng.

Có nhiều plan cho một normalized query không tự là lỗi. Cần so plan với thời gian, số mẫu, parameter class và tài nguyên. Hồi quy xảy ra khi đường xử lý thay đổi làm xấu mục tiêu đã xác định trong điều kiện so sánh phù hợp.

## 19. So sánh plan trong Datadog mà không suy quá dữ liệu

Trong chi tiết query, mở phần plans nếu được thu. Một query có thể có nhiều plan và có thể đi từ plan sang các sample liên quan. Không phải mọi query đều có plan vì loại query, cấu hình hoặc giới hạn thu. [Datadog: Explain plans trong Query Metrics](https://docs.datadoghq.com/database_monitoring/query_metrics/#explain-plans).

Khi thấy plan mới xuất hiện cùng latency tăng, ghi nhận mối liên hệ rồi kiểm chứng: plan mới chạy ở instance nào, trong nhóm tham số nào, sau thay đổi dữ liệu/index/config nào? Một deploy và một plan mới cùng thời điểm chưa chứng minh deploy là nguyên nhân.

Cost hữu ích để so tương đối trong ngữ cảnh optimizer phù hợp. Không so cost PostgreSQL với MySQL, hoặc dùng một tỷ lệ cost giảm làm tỷ lệ latency chắc chắn giảm. Datadog cũng trình bày plan cost như giá trị cần đọc tương đối, không phải thời gian tuyệt đối. [Datadog: Explain plan cost](https://docs.datadoghq.com/database_monitoring/query_samples/#explain-plan-cost).

Lưu query signature, plan identifier nếu có, timestamp và đường link nội bộ phù hợp để người khác dựng lại cuộc điều tra. Khi xuất JSON plan, kiểm tra metadata nhạy cảm trước khi đính kèm báo cáo hoặc gửi ra ngoài phạm vi được phép.

## 20. Xếp giả thuyết theo bằng chứng

| Quan sát | Giả thuyết đầu tiên | Phép kiểm chứng |
| --- | --- | --- |
| Rất nhiều rows bị loại sau scan | Đường lọc chưa chọn lọc | Query/index phù hợp và actual rows |
| Estimate lệch lớn trước join | Thống kê hoặc phân phối dữ liệu | Nhóm tham số, stats, plan trước/sau |
| Inner node chạy quá nhiều loop | Outer input lớn hoặc N+1 trong SQL | Số hàng outer và điều kiện join |
| Sort/hash spill | Dữ liệu trung gian hoặc memory không phù hợp | Temp I/O, row width, concurrency |
| Plan ổn định, wait lock tăng | Transaction blocking | Activity và chuỗi blocker |
| Per-call ổn, số lượt tăng mạnh | Mẫu gọi ứng dụng thay đổi | Trace và số query/request |
| Chạy tay nhanh, ứng dụng chậm | Khác mode/parameter hoặc chờ ngoài SQL | Driver span, pool và chuẩn bị statement |

Mỗi giả thuyết cần nêu điều quan sát nào sẽ làm nó yếu đi. Nếu thêm index giảm số hàng đọc nhưng latency vẫn cao vì lock, kết luận đúng là đường đọc đã cải thiện, vấn đề chờ còn tồn tại. Không gộp mọi thay đổi thành một câu “database đã được tối ưu”.

Đổi một yếu tố chính mỗi lần thử. Khi buộc phải đổi nhiều phần, ghi rõ không thể quy toàn bộ kết quả cho riêng index, thống kê hoặc cấu hình nào.

## 21. Thực hành trên một database lab

Chuẩn bị PostgreSQL 16 hoặc MySQL 8.0 được phép dùng, dữ liệu giả và DBM đã có query metrics. Muốn xem plans cần quyền và cấu hình plans của engine tương ứng. Không tạo tải lớn hay chạy ANALYZE trên database thật chỉ để có ví dụ.

### Bước 1: Chọn workload và tiêu chí

Dùng bảng đơn hàng giả với tenant, status, thời gian tạo và id. Chuẩn bị nhóm tenant nhỏ/lớn cùng tỷ lệ status khác nhau trong giới hạn tài nguyên lab. Ghi số hàng, index hiện có, query và mục tiêu latency/tổng tải.

### Bước 2: Quan sát trong Datadog

Gửi số lượt query có hạn mức, ghi thời điểm. Tìm đúng normalized query và instance. Xác nhận query metrics/sample có gì, thiếu gì; không đòi mỗi lần chạy đều tạo sample.

### Bước 3: Đọc estimated plan trước

Ví dụ PostgreSQL:

```sql
EXPLAIN (FORMAT JSON)
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = 42 AND status = 'pending'
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

Ví dụ MySQL dùng `EXPLAIN FORMAT=JSON` với SELECT tương ứng. Đọc scan, rows, filter, join/sort và limit. Ghi dự đoán về nơi tốn công trước khi đo actual.

### Bước 4: Lấy actual trong phạm vi lab

Với PostgreSQL và một SELECT đã được kiểm tra, có thể dùng `EXPLAIN (ANALYZE, BUFFERS)` sau khi đặt giới hạn thời gian ở session theo kế hoạch lab. Với MySQL, chọn cú pháp EXPLAIN ANALYZE được phiên bản hỗ trợ. Những lệnh này thực thi query, nên giữ số lần và điều kiện dừng rõ ràng.

So estimate với actual, xem rows/loops và dữ liệu bị đọc/loại. Ghi điều gì dự đoán đúng và điều gì chưa có bằng chứng. Không coi một lần chạy actual là đại diện cho mọi workload.

### Bước 5: Thử một thay đổi

Chọn index hoặc một điều chỉnh query có lý do. Chạy lại cùng nhóm tham số và mức tải, kiểm tra tính đúng của kết quả. So cả thời gian, rows/loops, I/O/temp, tổng tải và overhead ghi liên quan.

### Bước 6: Kiểm tra ổn định và kết thúc

Lặp với tenant nhỏ/lớn và cache khác nhau trong điều kiện lab được kiểm soát. Ghi plan cùng kết quả trước/sau, dừng nguồn tải và thu hồi cấu hình thử không còn cần. Thay đổi chỉ được đề xuất triển khai khi có bằng chứng và kế hoạch vận hành phù hợp.

## 22. Bảng bằng chứng trước và sau

| Chỉ số | Trước | Sau | Điều kiện so sánh |
| --- | --- | --- | --- |
| Kết quả query | Tập hàng/thứ tự | Phải đúng hợp đồng | Cùng dữ liệu nghiệp vụ giả |
| Thời gian phản hồi | Nhiều quan sát | Nhiều quan sát | Cùng parameter class và tải |
| Tổng thời gian/lượt gọi | Giá trị nguồn tương ứng | Cùng nguồn | Cùng cửa sổ và instance |
| Rows đọc/phát ra/loops | Theo plan | Theo plan | Estimated hay actual phải rõ |
| Buffers/temp/I/O | Nếu thu được | Nếu thu được | Cache và cấu hình đã ghi |
| Lock/waits | Bối cảnh trước | Bối cảnh sau | Không bỏ qua blocking |
| Chi phí thay đổi | Index/storage/ghi | Mức phát sinh | Có xét workload ghi |

Không yêu cầu mọi chỉ số đều có ở mọi engine. Ghi `không thu được` hoặc `không áp dụng` với lý do, thay vì điền zero. Nếu chỉ có estimated plan, giới hạn kết luận ở cấu trúc/ước lượng và bổ sung đo runtime phù hợp trước khi khẳng định hiệu năng.

Một thay đổi giảm từ 800ms còn 100ms trong lab là kết quả của điều kiện lab ấy. Trước khi nhân rộng, xem dữ liệu production có cùng phân phối, concurrency và ràng buộc triển khai không.

## 23. Những cách đọc sai thường gặp

- **Query chậm nhất luôn là ưu tiên cao nhất:** bỏ qua số lượt và tác động nghiệp vụ.
- **Cost là mili giây:** trộn ước lượng optimizer với thời gian đo.
- **Cộng mọi node time:** đếm lặp phần bao hàm và bỏ qua thực thi song song.
- **Rows nhỏ nghĩa đọc ít:** có thể là output sau khi loại rất nhiều hàng.
- **Index scan chắc chắn nhanh:** có thể scan lượng lớn index hoặc lookup bảng nhiều lần.
- **Seq scan hoặc nested loop luôn xấu:** bỏ qua kích thước đầu vào và độ chọn lọc.
- **Filesort luôn ghi ra đĩa:** chưa kiểm tra cách sort thực tế.
- **Plan sample là bằng chứng cho mọi lần chạy:** bỏ qua sampling, thời điểm và parameter.
- **Rollback khiến EXPLAIN ANALYZE vô hại:** công việc và một số side effect đã có thể xảy ra.
- **Tăng memory hoặc thêm index là lời giải chung:** chưa kiểm tra lock, thống kê, mẫu gọi và chi phí khác.

## 24. Mẫu kết luận một cuộc điều tra

```text
Phạm vi và tác động:
  Engine/version, instance, query signature, thời gian:
  Latency / timeout / tổng tải / người dùng bị ảnh hưởng:

Bằng chứng:
  Query metrics và số lượt:
  Sample/plan, timestamp và estimated hay actual:
  Node đáng chú ý, rows/loops, buffers/temp nếu có:
  Waits, tài nguyên, parameter class và trace ứng dụng:

Giả thuyết:
  Nguyên nhân có bằng chứng mạnh nhất:
  Quan sát còn chưa giải thích:

Thay đổi và kiểm chứng:
  SQL/index/stats/config đã thử:
  Tính đúng, hiệu năng và chi phí trước/sau:
  Giới hạn của phép so sánh:

Đề xuất vận hành:
  Phạm vi triển khai, theo dõi và cách thu hồi:
```

Một cuộc điều tra tốt kết nối được tác động thực tế với lượng công việc trong database, chỉ rõ phần ước lượng và phần đã đo. Explain plan giúp xây và kiểm tra giả thuyết; kết quả nghiệp vụ, runtime, waits và tài nguyên là bằng chứng quyết định thay đổi có giải quyết đúng vấn đề hay không.
