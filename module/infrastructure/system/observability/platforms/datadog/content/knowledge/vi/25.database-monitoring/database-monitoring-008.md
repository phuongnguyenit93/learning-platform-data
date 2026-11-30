# Theo dõi thay đổi plan và hiệu năng sau triển khai

Một bản phát hành có thể giữ nguyên SQL nhưng đổi kiểu tham số, số lượt gọi, kích thước batch hoặc transaction. Một migration có thể thêm index, thay thống kê hoặc tạo giai đoạn chờ lock. Vì vậy, theo dõi sau triển khai cần kết nối ba việc: thay đổi nào thực sự xảy ra, database đã xử lý workload theo plan nào và kết quả vận hành thay đổi ra sao.

Bài học thuộc chương **Cơ sở dữ liệu**, sử dụng Datadog Database Monitoring (DBM), APM và dữ liệu triển khai để phát hiện hồi quy, so sánh plan và đưa ra quyết định tiếp tục hay dừng rollout. Các bảng số liệu, mã thay đổi và nhãn plan trong bài là ví dụ tự dựng. Không có thao tác triển khai, migration hoặc SQL nào được thực thi trong bài học.

## 1. Định nghĩa thành công trước khi phát hành

“Không có lỗi mới” chưa đủ để kết luận bản phát hành tốt. Một query có thể chậm dần nhưng chưa vượt timeout; một index giúp đọc nhanh hơn nhưng làm ghi chậm hoặc tăng dung lượng đáng kể.

Trước thay đổi, ghi mục tiêu cụ thể:

| Mục tiêu | Bằng chứng cần quan sát | Phần đi kèm |
| --- | --- | --- |
| Giảm latency một endpoint | Latency đầu cuối và nhóm query liên quan | Lỗi, timeout và số request |
| Giảm tải database | Query total time, số lượt và tài nguyên | Workload tương đương |
| Thêm index phục vụ query | Plan và lượng công việc thay đổi | Chi phí ghi, storage, build |
| Đổi ORM/driver | SQL phát sinh, số query/request và kiểu gọi | Pool, transaction, prepared statement |
| Di chuyển workload | Instance/role thực sự xử lý | Replica lag, failover và kết quả nghiệp vụ |

Xác định điều kiện dừng cùng khoảng quan sát phù hợp. Với tác vụ chạy mỗi ngày, vài phút sau deploy không đủ chứng minh hiệu năng ổn định. Với API lượng lớn, có thể lấy bằng chứng sớm nhưng vẫn cần theo dõi chu kỳ tải và công việc nền.

## 2. Tách các loại thay đổi trong cùng một lần phát hành

Một release thường bao gồm nhiều thao tác nhưng chúng không có cùng thời điểm tác động:

- Ứng dụng bắt đầu phục vụ bằng version mới.
- Migration bắt đầu/kết thúc, index build bắt đầu/kết thúc hoặc trở nên dùng được.
- Cấu hình connection pool, timeout, transaction hoặc feature flag thay đổi.
- Database engine, tài nguyên, replica hay topology được cập nhật.
- Collector/instrumentation thay đổi làm độ bao phủ dữ liệu khác trước.

Ghi từng mốc có ý nghĩa. “Deploy lúc 10:00” có thể chỉ là pipeline bắt đầu; pod mới thực sự nhận traffic lúc 10:06, còn migration hoàn tất 10:12. Nếu chỉ đặt một đường dọc ở 10:00, quan hệ với plan rất dễ bị đọc sai.

Phân biệt tác động **trong lúc chuyển đổi** và **sau khi ổn định**. Lock do DDL hoặc cache lạnh có thể tạo đỉnh ngắn; một đường scan mới kém phù hợp có thể duy trì sau đó. Hai tình huống cần cách xử lý và tiêu chí nghiệm thu khác nhau.

## 3. Chuẩn bị đường quan sát trước thay đổi

DBM cần có dữ liệu của đúng instance và tính năng query metrics/plans đã được cấu hình. APM cần nhận đúng `service`, `env`, `version` của ứng dụng nếu muốn so phiên bản. Mốc triển khai cần tới được nơi nhóm vận hành dùng để điều tra.

Kiểm tra một query bình thường trước release: tìm thấy metrics, mở được samples/plans nếu tính năng đó thuộc phạm vi, xác nhận tag và định danh. Một collector lỗi đúng lúc deploy sẽ khiến “không thấy regression” trở thành kết luận thiếu cơ sở.

Ghi baseline về độ đầy đủ: query nào không có plan, workload nào ngoài phạm vi, nguồn nào có sampling hoặc đến trễ. Không bắt đầu thu sau khi sự cố xảy ra rồi kỳ vọng tự dựng lại mọi plan đã dùng trước đó.

Giữ thông tin version của Agent, integration và tracer khi chúng cũng được nâng cấp. Một khác biệt về normalization, metric hoặc sampling có thể làm số liệu quan sát thay đổi mà không tương ứng một thay đổi thực thi.

## 4. Lập hồ sơ thay đổi có thể tra lại

Ví dụ hồ sơ minh họa, có thể ghi trong hệ thống quản lý thay đổi của nhóm:

```yaml
change_id: release-orders-2026-11-29-b
service: orders-api
env: staging
old_version: 2026.11.28.2
new_version: 2026.11.29.1
application_rollout_started_at: '2026-11-29T03:00:00Z'
first_new_version_traffic_at: '2026-11-29T03:05:00Z'
migration:
  name: add_orders_lookup_index
  started_at: '2026-11-29T02:50:00Z'
  completed_at: '2026-11-29T02:58:00Z'
database_scope:
  instance: staging-orders-primary
  database: orders
expected_queries:
  - query_signature_recorded_from_dbm
```

Đây là schema ghi chép tự thiết kế, không phải payload API Datadog. Thay bằng định danh thật trong môi trường và không đưa credential, dữ liệu khách hàng hoặc SQL chứa bí mật vào ghi chú thay đổi.

Một hồ sơ hữu ích còn ghi owner, phạm vi rollout, feature flag, điều kiện dừng và đường thu hồi. Ghi giờ tuyệt đối kèm múi giờ. Các mốc “trước mười phút” dễ mất nghĩa khi nhiều người mở lại cuộc điều tra vào ngày khác.

## 5. Hiểu các định danh cần nối với nhau

| Định danh | Đại diện cho | Không được suy ra tự động |
| --- | --- | --- |
| App version | Bản ứng dụng phát request | Version của schema/database |
| Database instance | Tài nguyên DB thực sự được thu | Mọi node cùng cluster là một |
| Query signature | Nhóm SQL được chuẩn hóa | Cùng tham số và cùng số hàng |
| Plan quan sát được | Cấu trúc plan được thu trong ngữ cảnh | Mọi lần query đều dùng plan ấy |
| Migration/change ID | Một thay đổi được quản lý | Thời điểm tác động trùng pipeline start |

Trong Query Metrics, dùng `query_signature` khi cần lọc một normalized query thay vì dựa vào query text có thể bị cắt ngắn. Plan được DBM thu và chuẩn hóa có thể xuất hiện thành nhiều biến thể cho cùng query. [Datadog: Exploring Query Metrics](https://docs.datadoghq.com/database_monitoring/query_metrics/).

Nếu SQL mới đổi cấu trúc, nó có thể thành signature mới. Khi đó cần lập cặp query cũ/mới theo cùng mục đích nghiệp vụ, không chỉ tiếp tục xem signature cũ rồi kết luận tải đã giảm. Trường hợp query bị bỏ hoặc tách thành nhiều query cũng cần cộng đúng công việc nghiệp vụ, tránh để một query “biến mất” khỏi bảng che sự gia tăng nơi khác.

## 6. Version trong APM không tự gắn vào mọi dữ liệu DBM

Unified Service Tagging và Deployment Tracking giúp xem hành vi ứng dụng theo `version`. Dùng chúng để xác nhận bản nào đang nhận traffic, tỷ lệ request và lỗi của từng bản. [Datadog: Deployment Tracking](https://docs.datadoghq.com/tracing/services/deployment_tracking/).

DBM đọc thống kê ở database; một metric query tổng hợp có thể chứa lời gọi từ cả version cũ và mới. Không mặc định thêm `version:new` vào bộ lọc DBM sẽ tách chính xác hai tập request nếu tag/correlation đó chưa được thu trên nguồn tương ứng.

Kết nối DBM và APM cần tổ hợp engine, driver và tracer được hỗ trợ, cùng cấu hình propagation phù hợp. Xác nhận bằng một trace thực tế nối tới dữ liệu database. SQL comment propagation cũng có ảnh hưởng về metadata và quyền xem ở database. [Datadog: Correlate Database Monitoring and Traces](https://docs.datadoghq.com/database_monitoring/connect_dbm_and_apm/).

Nếu chưa có correlation theo version, vẫn có thể theo dõi DBM ở cấp instance/query và dùng timeline hoặc test được kiểm soát để thu hẹp. Ghi hạn chế ấy; không gán mọi thay đổi của một database dùng chung cho bản ứng dụng mới.

## 7. Chọn baseline đại diện

Baseline cần bao gồm cửa sổ đủ dữ liệu trước thay đổi và một hoặc nhiều giai đoạn có workload tương đương. Lưu cả giá trị đo và bối cảnh:

- Lượng request, loại endpoint, số query/request và concurrency.
- Phân bố tham số hoặc nhóm dữ liệu như tenant nhỏ/lớn.
- Vai trò primary/replica, tài nguyên và workload nền.
- Plan quan sát được, query metrics, waits và tài nguyên.
- Tình trạng cache, thống kê, index và connection pool khi có bằng chứng.

Không chọn một khoảng rất yên tĩnh làm baseline rồi so với giờ cao điểm sau deploy. So cùng giờ/ngày có ích với workload tuần hoàn nhưng vẫn cần kiểm tra holiday, batch hoặc tăng trưởng dữ liệu.

Với metric percentile, xác nhận dữ liệu có hỗ trợ phép tính đó và thuộc nguồn nào. Không lấy trung bình p95 của các cửa sổ để gọi là p95 chung. Nếu chỉ có average query latency, ghi đúng là average và dùng nguồn khác cho phần đuôi khi cần.

## 8. Dựng một timeline nối dữ liệu

```mermaid
flowchart LR
    A[Baseline trước thay đổi] --> B[Migration hoặc đổi cấu hình]
    B --> C[Version mới nhận traffic]
    C --> D[Canary và giai đoạn chuyển đổi]
    D --> E[Tải ổn định sau rollout]
    E --> F[Kiểm tra chu kỳ tải tiếp theo]
```

Trên cùng mốc thời gian, đọc latency/lỗi ứng dụng, query requests/total time, plan samples, waits, CPU/I/O và các sự kiện thay đổi. Dữ liệu cloud có thể đến muộn; dữ liệu được vẽ vào quá khứ không chứng minh người trực đã thấy nó ngay lúc sự cố xảy ra.

Ghi hai mốc khi cần: “plan lần đầu được quan sát” và “thời điểm sample liên quan”. Đây là bằng chứng quan sát, không phải bằng chứng plan chưa từng được dùng trước đó. Khoảng thiếu sampling hoặc collector ngừng thu có thể che lịch sử.

Chia timeline thành các pha để phân tích, nhưng không tùy tiện bỏ qua pha chuyển đổi. Một rollout chỉ chậm mười phút vẫn có thể tạo ảnh hưởng nghiệp vụ đáng kể, ngay cả khi trạng thái cuối cùng tốt.

## 9. Theo dõi cùng lúc tải mỗi lượt và tổng tải

Ví dụ một query trước/sau:

| Giai đoạn | Số lượt/phút | Average/lượt | Tổng thời gian ước tính/phút |
| --- | --- | --- | --- |
| Trước | 1.000 | 40ms | 40 giây |
| Sau | 3.000 | 45ms | 135 giây |

Số liệu là minh họa, tổng được nhân để diễn giải. Tải tăng chủ yếu có thể do lượng gọi. Plan không đổi cũng không loại trừ regression: một ORM mới có thể tạo N+1 hoặc retry nhiều hơn.

Ví dụ khác: số lượt ổn định, thời gian mỗi lượt tăng gấp nhiều lần và waits không giải thích được. Khi ấy so plan và lượng hàng xử lý có ưu tiên cao hơn. Nếu cùng plan nhưng dữ liệu đầu vào tăng lớn, cần xem parameter class và số rows trước khi kết luận engine đổi đường thực thi.

Đối chiếu tổng thời gian với số request nghiệp vụ và tài nguyên database. Tổng thời gian các query đồng thời có thể vượt thời gian đồng hồ của cửa sổ; nó không phải số giây CPU và cũng không thể dùng trực tiếp như tỷ lệ sử dụng CPU.

## 10. Đừng để thay đổi tỷ trọng dữ liệu làm lệch kết luận

Giả sử nhóm query có hai loại dữ liệu. Đây là số liệu giả định:

| Nhóm | Trước: thời gian/lượt | Sau: thời gian/lượt |
| --- | --- | --- |
| Tenant nhỏ | 40ms | 35ms |
| Tenant lớn | 400ms | 350ms |

Mỗi nhóm đều nhanh hơn. Nhưng nếu trước có 95% lượt thuộc tenant nhỏ, average chung là 58ms; sau chia đều 50/50, average chung thành 192,5ms. Average chung tăng dù từng nhóm đã cải thiện.

Ngược lại, average chung có thể giảm vì traffic chuyển sang nhóm dễ, trong khi nhóm lớn hồi quy. Theo dõi theo nhóm workload có ý nghĩa và có số lượng giá trị hữu hạn. Không đưa tenant ID thật vào metric tag chỉ để giải bài toán này; có thể dùng lớp kích thước hoặc phân tích có kiểm soát bằng traces/logs tùy dữ liệu được phép.

Normalized query gom các giá trị tham số, nên plan và duration trong cùng nhóm cần được đọc cùng phân phối. Nếu tham số đã bị che, ghi rõ không có khả năng phân nhóm đó và thiết kế bài thử bằng dữ liệu giả đại diện.

## 11. Xác nhận có thay đổi plan gì

Trong chi tiết query của DBM, mở phần plans và các sample liên quan nếu được thu. So cây thao tác, index dùng, thứ tự join, điều kiện filter, sort/aggregate và estimate rows. Dùng JSON plan hoặc thông tin chi tiết để ghi thay đổi cấu trúc, thay vì chỉ chụp một con số cost.

Ví dụ ghi nhận:

```text
P1: Index Scan theo tenant -> Nested Loop lookup ít hàng
P2: Scan phạm vi lớn -> Hash Join -> Sort
```

`P1` và `P2` chỉ là nhãn trong bài, không phải tên field bắt buộc của Datadog. Nhận diện thực tế bằng thông tin plan mà sản phẩm cung cấp và lưu cùng query/instance/time.

Không tự phân loại P2 xấu chỉ vì có scan hoặc hash join. Với lượng dữ liệu phù hợp, P2 có thể tốt hơn. Cần xem runtime, số hàng, I/O, bộ nhớ và loại tham số. Nếu chỉ có estimated plan, không suy actual rows hay thời gian từng node từ các field estimate.

Một query có thể có nhiều plan; Datadog cung cấp đường xem plan và sample liên quan, nhưng không phải mọi query đều có plan. [Datadog: Explain plans](https://docs.datadoghq.com/database_monitoring/query_metrics/#explain-plans).

## 12. Cost thay đổi khác hiệu năng thay đổi

Cost là thước đo optimizer dùng để so lựa chọn trong ngữ cảnh engine, không phải mili giây. Cost giảm chưa chứng minh người dùng nhận phản hồi nhanh hơn; cost tăng cũng có thể đi cùng xử lý nhiều công việc hợp lệ hơn.

Khi so cost, giữ cùng engine, ngữ cảnh cấu hình và query/nhóm dữ liệu phù hợp. Không so tuyệt đối cost giữa PostgreSQL và MySQL hoặc giữa hai server có cost model khác rồi xếp thứ hạng hiệu năng. [Datadog: Explain plan cost](https://docs.datadoghq.com/database_monitoring/query_samples/#explain-plan-cost).

Bằng chứng hồi quy nên kết hợp: đường plan thay đổi, metric runtime/latency xấu đi, workload tương đương và cơ chế giải thích hợp lý. Nếu mới có hai tín hiệu xuất hiện cùng thời điểm, báo đó là tương quan cần xác minh.

Plan không đổi nhưng runtime tăng vẫn cần điều tra: cache, lock, I/O contention, CPU, số hàng do tham số hoặc độ dài transaction đều có thể thay đổi mà không tạo một cây plan khác trong dữ liệu đang thấy.

## 13. Liệt kê các thay đổi có thể ảnh hưởng optimizer

Sau deploy, kiểm tra những yếu tố có liên hệ thực tế:

| Nhóm thay đổi | Ví dụ | Bằng chứng nên lấy |
| --- | --- | --- |
| SQL | Điều kiện, join, LIMIT, projection khác | Query cũ/mới và kết quả đúng |
| Driver/ORM | Kiểu bind, prepared statement, batch | Phiên bản, mode và trace |
| Index/schema | Index thêm/xóa, kiểu dữ liệu khác | Migration, trạng thái đối tượng |
| Thống kê/dữ liệu | Nạp batch lớn, phân phối đổi | Mốc dữ liệu và stats |
| Cấu hình/engine | Nâng phiên bản, memory/cost setting | Giá trị hiệu lực trước/sau |
| Topology | Đổi replica, failover, tài nguyên | Instance và role thực sự xử lý |

Trong PostgreSQL, prepared statement có thể dùng generic hoặc custom plan. Việc chạy tay bằng literal có thể khác hành vi ứng dụng dùng bind. Tái hiện cùng mode và kiểu tham số khi phép thử yêu cầu. [PostgreSQL 16: PREPARE](https://www.postgresql.org/docs/16/sql-prepare.html).

Planner dùng thống kê gần đúng; thay đổi phân phối dữ liệu hoặc tương quan cột có thể làm estimate kém. Xem bằng chứng và phạm vi bảo trì phù hợp trước khi chạy ANALYZE hoặc thay statistics target. [PostgreSQL 16: Statistics Used by the Planner](https://www.postgresql.org/docs/16/planner-stats.html).

## 14. Canary trên database chung có giới hạn

So bản cũ và mới cùng lúc có thể giảm ảnh hưởng của thay đổi tải theo thời gian. Nhưng nếu chúng cùng dùng một database, chúng còn chia sẻ CPU, I/O, cache, lock và index. Bản mới làm database quá tải có thể khiến bản cũ cũng chậm, làm chênh lệch giữa hai bản trông nhỏ.

Migration thay index hoặc thống kê có thể tác động cả hai bản ngay cả khi chỉ một phần ứng dụng nhận code mới. Nhóm cũ khi đó không phải đối chứng hoàn toàn không bị tác động. Cần ghi mốc migration riêng và không gán mọi khác biệt cho version.

Theo dõi tỷ lệ traffic **thực tế** của từng bản, không chỉ tỷ lệ mong muốn trong cấu hình rollout. Sticky routing, tenant selection và endpoint mix có thể tạo các nhóm không tương đương. Không suy 5% pod mới có nghĩa đúng 5% query database thuộc bản mới.

Một môi trường replay hoặc database clone có thể hỗ trợ kiểm chứng, nhưng phải xét độ tương đồng dữ liệu, cache và tài nguyên. Dữ liệu giả quá nhỏ có thể che đúng vấn đề plan xuất hiện ở production.

## 15. Tình huống: bản mới chậm, nhưng plan mới chưa chắc là nguyên nhân

Giả sử theo dõi `orders-api` sau rollout:

| Quan sát | Điều đã biết | Điều chưa được chứng minh |
| --- | --- | --- |
| Version B có endpoint chậm hơn | Tác động theo trace có version | Bị chậm ở SQL hay ngoài SQL |
| DBM thấy thêm plan P2 | Có sample với cấu trúc khác | P2 thuộc B trong mọi lần gọi |
| Số query/request tăng | B gọi database nhiều hơn trong mẫu | Tỷ lệ này áp dụng mọi endpoint |
| Wait lock tăng sau migration | Có giai đoạn tranh chấp | Plan là nguyên nhân của lock |

Hành động điều tra tiếp theo là chọn trace đại diện của B, nối SQL nếu correlation có, xác định query tăng lượt và kiểm tra lock theo timeline. Có thể tồn tại đồng thời ba việc: một plan phù hợp cho nhóm tham số khác, một lỗi N+1 ở B và một đỉnh lock trong DDL.

Không dùng việc “rollback B làm latency giảm” làm bằng chứng duy nhất P2 xấu. Rollback cũng giảm lượng query và concurrency. Để quy nguyên nhân cho plan, cần phép thử hoặc bằng chứng bổ sung giữ các yếu tố quan trọng tương đương.

Kết luận có thể dừng ở mức chính xác: “B tăng số query/request và có bằng chứng góp phần quá tải; chưa đủ dữ liệu khẳng định P2 gây hồi quy.” Kết luận có giới hạn vẫn hữu ích để quyết định dừng rollout và thiết kế bước kiểm chứng.

## 16. Thiết kế dashboard cho giai đoạn sau deploy

Một dashboard tập trung có thể gồm bốn nhóm dữ liệu:

1. **Tác động ứng dụng:** request, lỗi, timeout, latency và kết quả nghiệp vụ theo version khi nguồn hỗ trợ.
2. **Công việc database:** query requests, average latency, total time và rows theo query/instance.
3. **Giải thích:** plan/sample, waits, blocking, CPU/I/O, kết nối và dữ liệu tạm khi có.
4. **Thay đổi:** mốc rollout, migration, cấu hình, feature flag, engine và collector.

Ghi nguồn và đơn vị, giữ bộ lọc nhất quán. Nếu APM theo version nhưng DBM là tổng instance, chú thích rõ hai tập khác nhau. Không đặt hai đường cùng trục rồi giả định đã được nối theo request.

Chọn cửa sổ tuyệt đối để so baseline, pha chuyển đổi và pha ổn định. Lưu link/view để người khác mở lại đúng phạm vi. Theo dõi cả việc dữ liệu mới vẫn tới; một đường phẳng do collector dừng không phải cải thiện hiệu năng.

Không nhét mọi query vào một dashboard khó đọc. Chuẩn bị nhóm query trọng yếu và khả năng chuyển vào DBM để điều tra phần còn lại; giữ số chiều group phù hợp số lượng tài nguyên.

## 17. Monitor tác động và monitor plan phục vụ hai vai trò

Cảnh báo về lỗi, timeout, latency và backlog trả lời hệ thống có đang vi phạm mục tiêu vận hành. Cảnh báo plan/cost giúp phát hiện một thay đổi cần xem xét, có thể xuất hiện trước hoặc không đi kèm tác động người dùng.

Datadog có DBM monitor trên Query Samples hoặc Explain Plans, gồm ví dụ theo dõi thay đổi explain-plan cost với một giai đoạn lịch sử. Có thể điều chỉnh nhóm và thời gian theo mục đích. Đây là dữ liệu được thu, cần đọc cùng phạm vi sampling. [Datadog: Database Monitoring Monitor](https://docs.datadoghq.com/monitors/types/database_monitoring/).

Một thiết kế minh họa:

| Tín hiệu | Vai trò | Điều kiện diễn giải |
| --- | --- | --- |
| Lỗi/timeout tăng | Quyết định dừng nhanh theo tiêu chí | Đủ traffic hoặc quy tắc riêng cho tải thấp |
| Query per-call latency tăng | Khoanh nhóm hồi quy | Cùng workload và số mẫu phù hợp |
| Tổng query time tăng | Phát hiện tải mới | Đọc cùng số lượt và request nghiệp vụ |
| Plan cost lệch baseline | Mở điều tra plan | So cùng query/instance, không quy đổi thành latency |
| Thiếu dữ liệu quan sát | Báo chưa đủ khả năng đánh giá | Không tự chuyển thành kết quả tốt |

Giữ ngưỡng tương ứng hành động. Một plan khác với cost hơi lệch không cần cùng mức thông báo như API mất khả năng phục vụ. Xác định người xử lý, phạm vi nhóm và runbook để tránh mỗi sample tạo một công việc không rõ trách nhiệm.

## 18. Chọn phép so sánh và xử lý dữ liệu thiếu

Nếu so với giờ/ngày/tuần trước, xác nhận giai đoạn tham chiếu có cùng pattern tải. Một đường cost trung bình chung theo host có thể thay đổi vì mix query khác; khi mục tiêu là một query, nhóm/phạm vi phải phản ánh query ấy.

Với tỷ lệ phần trăm thay đổi, baseline gần zero dễ tạo tỷ lệ rất lớn hoặc không xác định. Cân nhắc mức thay đổi tuyệt đối, lượng dữ liệu tối thiểu và ý nghĩa nghiệp vụ. Không tự thay baseline thiếu bằng một hằng số để biểu đồ luôn có giá trị.

Dữ liệu metric cloud có thể cần evaluation delay phù hợp đường thu thập; plan samples và application metrics cũng có đặc tính thời gian riêng. Cửa sổ lớn hơn không tự bảo đảm dữ liệu đã tới đủ. Đối chiếu cấu hình engine đánh giá và lịch sử monitor trong phép thử.

Preview trên lịch sử hữu ích kiểm tra query/ngưỡng, nhưng biểu đồ được bổ sung sau đó có thể khác dữ liệu mà monitor đã thấy lúc chạy. Cần quan sát thử theo thời gian thực khi thiết kế điều kiện rollout; test thông báo chỉ xác nhận tuyến gửi, không chứng minh logic phát hiện đúng.

## 19. Quyết định tiếp tục, dừng hoặc thu hồi

Một khung ra quyết định cần chuẩn bị trước:

```text
Tiếp tục:
  Tác động trong giới hạn, dữ liệu đủ cho giai đoạn hiện tại,
  không có hồi quy chưa giải thích vượt tiêu chí.

Giữ mức rollout và điều tra:
  Có dấu hiệu bất thường hoặc chưa đủ dữ liệu,
  chưa có điều kiện yêu cầu dừng khẩn.

Dừng/thu hồi theo kế hoạch:
  Lỗi, latency, tải hoặc tính đúng vi phạm tiêu chí đã thống nhất.
```

Những câu trên là logic hoạch định, không phải chính sách tự động phổ quát. Với hệ thống cụ thể, điền ngưỡng, thời gian, phạm vi, owner và khả năng hành động. “Chưa có plan mới” không thay thế kiểm tra lỗi và tính đúng; “plan cost tăng” cũng không tự buộc rollback nếu chưa có tiêu chí tương ứng.

Nếu dữ liệu quan trọng bị mất, không coi không có alert là phép cho qua rollout. Giữ mức theo quy trình đã chuẩn bị hoặc dùng nguồn thay thế đã được kiểm chứng. Thời gian trôi qua không tự biến dữ liệu thiếu thành đủ bằng chứng.

Sau quyết định, ghi lý do và mốc thực hiện. Theo dõi lại kết quả vì việc dừng rollout hoặc rollback không bảo đảm database lập tức trở về trạng thái cũ.

## 20. Rollback ứng dụng khác rollback database

Ứng dụng cũ có thể chạy với schema mới nếu thiết kế tương thích cho phép; cũng có trường hợp không tương thích. Một index còn tồn tại, dữ liệu đã backfill hoặc migration phá vỡ hợp đồng không tự được hoàn tác khi đổi image ứng dụng.

Trước release, xem tính tương thích và kế hoạch từng phần: có thể tắt feature flag không, bản cũ đọc/ghi được dữ liệu mới không, thao tác nào chỉ nên sửa tiến thay vì đảo ngược. Không tự drop index hoặc đảo migration để “khôi phục plan” khi chưa xét workload khác và dữ liệu đã thay đổi.

DDL cũng có chi phí và lock. Trong PostgreSQL, cách build index thường và `CONCURRENTLY` có đặc tính, giới hạn và tình huống thất bại khác nhau; không xem concurrent là không ảnh hưởng. [PostgreSQL 16: CREATE INDEX](https://www.postgresql.org/docs/16/sql-createindex.html).

Rollback có thể để lại cache, kết nối, transaction đang chạy hoặc tác động tải một thời gian. Giữ bằng chứng plan/runtime trước và sau rollback, xác nhận tình trạng thực tế thay vì chỉ nhìn pipeline báo thành công.

## 21. Thực hành theo dõi một thay đổi trong lab

Chuẩn bị một database thử, workload giả có nhóm dữ liệu đại diện và hai bản ứng dụng hoặc hai cấu hình query. Có DBM metrics; nếu thử plan cần cấu hình/permission plans hoạt động trước. Không thực hiện migration hay tạo tải thử trên production.

### Bước 1: Ghi baseline

Ghi query/signature, instance, số lượt, latency, tổng thời gian và plan quan sát được. Chuẩn bị đủ số mẫu cho nhóm nhỏ/lớn. Ghi nguồn dữ liệu còn thiếu và giới hạn của baseline.

### Bước 2: Chọn đúng một thay đổi chính

Ví dụ đổi SQL theo một giả thuyết, thêm một index trong lab hoặc thay cách batch. Ghi change ID và mốc có hiệu lực. Nếu bài thử đồng thời đổi schema và code, giữ hai mốc riêng và thừa nhận khó quy kết riêng từng phần.

### Bước 3: Chạy pha chuyển đổi

Giữ hạn mức số request và tài nguyên. Nếu dùng hai bản, ghi tỷ lệ traffic thực sự, query/request và mức tải database chung. Quan sát lỗi/timeout, waits và sự xuất hiện plan mới.

### Bước 4: So sau khi ổn định

So cùng parameter class, cửa sổ và nguồn. Đọc plan cấu trúc, cost và runtime như các loại bằng chứng khác nhau. Nếu cần actual execution, chỉ dùng lệnh được hiểu rõ trên dữ liệu lab; EXPLAIN ANALYZE thực thi query.

### Bước 5: Thử điều kiện dừng và đường thu hồi

Dùng tình huống được kiểm soát để xác nhận quyết định và runbook. Không cần gửi thông báo thật tới nhóm vận hành; dùng phạm vi thử đã chuẩn bị. Xác nhận logic monitor bằng dữ liệu, không chỉ test notification.

### Bước 6: Hoàn tất bằng báo cáo

Ghi tác động, plan, độ chắc chắn, giới hạn và quyết định. Dừng nguồn tải, thu hồi cấu hình thử không cần và kiểm tra không còn tác vụ nền ngoài kế hoạch. Nếu chưa đủ mẫu, kết quả là chưa đủ bằng chứng, không phải tự động thành công hay thất bại.

## 22. Mẫu bảng so sánh một lần triển khai

| Nội dung | Baseline | Pha chuyển đổi | Sau ổn định |
| --- | --- | --- | --- |
| Version và traffic thực | Bản cũ | Cũ/mới và tỷ trọng | Bản đang phục vụ |
| Query nghiệp vụ | Signature/cặp query | Query mới xuất hiện | Phạm vi đầy đủ |
| Số lượt và query/request | Giá trị đo | Giá trị đo | Giá trị đo |
| Runtime/latency và lỗi | Cùng nguồn | Cùng nguồn | Cùng nguồn |
| Plan quan sát | Cấu trúc và sample | Biến thể mới nếu có | Plan còn xuất hiện |
| Waits/tài nguyên | Bối cảnh tải | Lock/build/cache | Nút thắt còn lại |
| Dữ liệu thiếu | Giới hạn đã biết | Mất thu nếu có | Khoảng chưa nghiệm thu |
| Tính đúng/chi phí | Hợp đồng trước | Vi phạm nếu có | Kết quả và chi phí mới |

Để trống có chú thích hoặc ghi không áp dụng khi nguồn không cung cấp. Không điền zero cho plan/sample không được thu. Bảng này lưu bằng chứng theo từng pha, tránh để trung bình cả giờ che giai đoạn migration lỗi hoặc chỉ lấy vài phút đẹp nhất sau rollout.

## 23. Những bẫy làm sai đánh giá sau deploy

- **Một mốc deploy đại diện mọi thay đổi:** bỏ qua lúc migration và traffic có hiệu lực.
- **Plan mới đồng nghĩa regression:** chưa kiểm tra workload và runtime.
- **Plan không đổi nghĩa không có regression:** bỏ qua số lượt, lock và chờ ngoài SQL.
- **Cost giảm được coi là latency giảm:** nhầm thước đo optimizer với thời gian.
- **Version ứng dụng có sẵn trên mọi metric DBM:** chưa xác nhận tag/correlation.
- **Canary là đối chứng độc lập:** cả hai bản có thể cùng chịu tác động database chung.
- **Số sample được dùng làm số execution:** bỏ qua cơ chế lấy mẫu và độ bao phủ.
- **Không còn signature cũ được coi là tối ưu:** query có thể đổi cấu trúc hoặc tách sang nơi khác.
- **Rollback code tự khôi phục schema/plan:** không xét tương thích và trạng thái database.
- **Không alert được xem là đủ nghiệm thu:** dữ liệu thiếu hoặc cửa sổ chưa có workload cần kiểm tra.

## 24. Ghi kết luận theo mức bằng chứng

```text
Thay đổi:
  App version, migration/config, scope và các mốc có hiệu lực:

Tác động:
  Latency/lỗi/tải/tính đúng, đối tượng và thời gian ảnh hưởng:

Bằng chứng database:
  Query signature hoặc cặp query cũ/mới:
  Instance, plan/sample, cấu trúc và cost:
  Runtime, số lượt, waits và tài nguyên:

Khả năng so sánh:
  Parameter/workload, rollout share, cache và dữ liệu thiếu:
  Canary có dùng chung tài nguyên với bản cũ không:

Kết luận:
  Điều đã xác nhận, tương quan và điều chưa đủ dữ liệu:
  Quyết định tiếp tục/giữ/dừng, owner và lý do:

Theo dõi tiếp:
  Cửa sổ tải cần kiểm tra, ngưỡng và kế hoạch thu hồi:
```

Theo dõi sau triển khai đạt yêu cầu khi nối được thay đổi thực tế với tác động quan sát, phân biệt plan ước lượng với runtime và ghi rõ điều kiện so sánh. Quyết định vận hành cần dựa trên tính đúng và hiệu năng của workload, cùng khả năng thu hồi đã chuẩn bị; plan là một phần bằng chứng để giải thích quyết định ấy.
