# Giới hạn quyền đọc, thời gian chạy và chi phí truy vấn do AI tạo

AI có thể viết một truy vấn SQL chỉ trong vài giây. Nhưng nếu truy vấn đó được chạy bằng một tài khoản có quyền đọc toàn bộ warehouse, không giới hạn thời gian hoặc không có ngân sách scan, một yêu cầu nhỏ có thể trở thành sự cố: đọc nhầm dữ liệu nhạy cảm, khóa tài nguyên, tạo hóa đơn lớn hoặc làm chậm dashboard của cả nhóm.

Vì vậy, khi dùng AI để phân tích dữ liệu, cần kiểm soát **ba giới hạn độc lập**:

1. **Quyền đọc:** AI hoặc công cụ thực thi được đọc bảng, view, cột và dòng nào?
2. **Thời gian chạy:** Một truy vấn được phép dùng tài nguyên trong bao lâu, và ai có thể hủy nó?
3. **Chi phí/tài nguyên:** Một truy vấn, một phiên làm việc hoặc một agent được phép tiêu thụ bao nhiêu bytes scan, compute, warehouse credits hoặc quota?

Không nên dựa vào prompt kiểu “chỉ đọc dữ liệu cần thiết”, “hãy chạy nhanh” hoặc “đừng tốn nhiều tiền” để bảo vệ hệ thống. Những câu đó giúp định hướng hành vi của model nhưng không phải biện pháp kiểm soát thực thi. Giới hạn phải được áp dụng ở **database, warehouse, identity, query gateway và lớp vận hành**.

Bài **“Giới hạn quyền đọc, thời gian chạy và chi phí truy vấn do AI tạo”** thuộc chương **Phân tích có AI hỗ trợ** của module **DATA_ANALYTICS**. Module giúp chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Bài hướng dẫn cách cho phép AI hỗ trợ viết và kiểm tra truy vấn trong một phạm vi tài nguyên có thể kiểm soát, quan sát và dừng.

> **Nguyên tắc:** SQL do AI tạo phải được xem là mã chưa tin cậy. Cấp đúng quyền cần thiết, kiểm tra truy vấn trước khi chạy, áp dụng timeout và budget ở phía hệ thống, rồi theo dõi chi phí thực tế.

*Các tên bảng, role, số liệu, giới hạn và tình huống trong bài là giả định học tập. Chúng không đại diện cấu hình của một warehouse cụ thể. Cú pháp và tính năng kiểm soát khác nhau giữa PostgreSQL, BigQuery, Snowflake, Redshift, Databricks và các hệ thống khác; cần xác minh trên nền tảng thực tế trước khi áp dụng.*

## Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích vì sao quyền đọc, thời gian chạy và chi phí là ba lớp kiểm soát riêng.
2. Áp dụng nguyên tắc least privilege cho identity mà AI dùng để truy vấn.
3. Thiết kế role, schema, safe view, row-level policy và column-level policy theo nhiệm vụ.
4. Phân biệt quyền của người dùng, model, connector, service account và database session.
5. Nhận diện rủi ro từ SQL do AI tạo như SELECT *, quét toàn bảng, JOIN fanout, cross join, UDF và truy vấn nhiều statement.
6. Đặt allowlist, parser/AST validation, dry run, EXPLAIN và approval gate trước thực thi.
7. Thiết lập timeout, scan cap, resource quota, concurrency limit và result-size limit.
8. Hiểu vì sao LIMIT không bảo đảm giảm chi phí scan hoặc compute.
9. Ước lượng và kiểm soát chi phí truy vấn theo bytes scanned, compute time, warehouse credits và workload.
10. Dùng Python hoặc R để chạy truy vấn có tham số trong transaction/read-only context được cấu hình đúng.
11. Theo dõi query ID, identity, bytes processed, duration, result rows và chi phí mà không ghi lộ dữ liệu nhạy cảm.
12. Thiết kế quy trình phát hiện, hủy, điều tra và ngăn truy vấn bất thường.
13. Viết prompt để AI đề xuất SQL trong giới hạn schema và metric contract.
14. Đánh giá truy vấn trước khi chạy và biết khi nào cần dừng, tối ưu hoặc xin phê duyệt.

## 1. Ba giới hạn cần kiểm soát riêng

Một truy vấn có thể an toàn về quyền đọc nhưng vẫn tiêu tốn quá nhiều tài nguyên. Một truy vấn chạy nhanh vẫn có thể đọc dữ liệu mà analyst không được phép xem. Một truy vấn chỉ trả về 20 dòng vẫn có thể quét hàng terabyte.

| Lớp kiểm soát | Câu hỏi | Cơ chế thực thi | Ví dụ lỗi nếu thiếu |
| --- | --- | --- | --- |
| **Read access** | Được đọc đối tượng nào, cột/dòng nào? | IAM/RBAC, grants, safe views, RLS/CLS, masking | AI đọc raw PII hoặc dữ liệu tài chính ngoài phạm vi |
| **Runtime** | Được chạy bao lâu, chiếm bao nhiêu tài nguyên đồng thời? | Statement timeout, queue timeout, workload group, cancellation | Query treo, chiếm slot/connection, làm chậm hệ thống |
| **Cost/resource** | Được scan/compute bao nhiêu, trong khoảng ngân sách nào? | Bytes cap, quota, warehouse size, budget, rate limit | Scan toàn lịch sử, agent lặp query, tiêu thụ credits |

### 1.1. Vì sao một giới hạn không thay thế được hai giới hạn còn lại?

- **Read-only không đồng nghĩa an toàn:** Một role chỉ có SELECT vẫn có thể đọc hàng triệu dòng bí mật hoặc quét toàn bộ lịch sử.
- **LIMIT không đồng nghĩa rẻ:** Database có thể phải đọc, join, sort hoặc aggregate một lượng lớn dữ liệu trước khi trả 100 dòng.
- **Timeout không đồng nghĩa có budget:** Query có thể tiêu thụ rất nhiều compute trong thời gian ngắn, hoặc agent có thể chạy lại hàng trăm query.
- **Budget không đồng nghĩa đúng quyền:** Một truy vấn chỉ scan 1 MB vẫn có thể đọc cột hoặc dòng không được phép.
- **Prompt không thay thế policy:** Model có thể hiểu sai, bỏ qua yêu cầu, bị ảnh hưởng bởi nội dung không tin cậy hoặc tạo SQL ngoài dự kiến.

### 1.2. Các lớp thực thi nên phối hợp

Một luồng an toàn thường có:

1. **Identity:** Người dùng hoặc workload identity được xác thực.
2. **Database permissions:** Role chỉ có quyền đọc các view/schema đã duyệt.
3. **Query admission:** Kiểm tra loại câu lệnh, object, cột, filter và giới hạn.
4. **Cost estimation:** Dry run hoặc plan estimate trước khi thực thi.
5. **Execution controls:** Timeout, resource group, scan cap, concurrency quota.
6. **Result controls:** Giới hạn số dòng/bytes, suppression và quyền export.
7. **Monitoring:** Log metadata, cảnh báo, cancel và incident workflow.

Nếu một lớp bị bỏ qua, các lớp còn lại vẫn có thể giảm rủi ro nhưng không thay thế nó.

## 2. Cấp quyền đọc theo nguyên tắc least privilege

**Least privilege** nghĩa là một identity chỉ có quyền tối thiểu cần cho nhiệm vụ, trong thời gian cần thiết. Khi AI tạo SQL, database thường nhìn thấy kết nối từ user, service account hoặc connector; nó không tự biết câu lệnh do con người hay model viết. Vì vậy, quyền thực tế của truy vấn là quyền của identity kết nối.

### 2.1. Tách các identity theo nhiệm vụ

Ví dụ role minh họa:

| Identity/role | Phạm vi đọc | Mục đích |
| --- | --- | --- |
| analyst_schema_reader | Metadata của schema được duyệt | Đọc cấu trúc bảng và mô tả field |
| analyst_aggregate_reader | Safe views đã tổng hợp | Phân tích KPI và xu hướng |
| analyst_market_reader | Views có market scope được cấp | Phân tích một số market được phép |
| experiment_readonly | Views thử nghiệm đã giới hạn | Phân tích kết quả A/B |
| data_engineer_admin | Quyền quản trị rộng theo quy trình riêng | Quản trị pipeline, không dùng cho AI query thông thường |

Không cấp quyền admin cho agent chỉ để nó “tự tìm dữ liệu”. Không tái sử dụng credential cá nhân của analyst trong prompt hoặc notebook. Không dùng một service account có quyền rộng cho mọi workflow AI.

### 2.2. Quyền đọc nên thu hẹp theo nhiều chiều

Có thể giới hạn theo:
- **Database/catalog:** Chỉ môi trường analytics được phép.
- **Schema:** Chỉ schema được duyệt.
- **Object:** Chỉ một số view/table cần thiết.
- **Column:** Không cấp cột định danh hoặc nhạy cảm.
- **Row:** Chỉ market, tenant hoặc nhóm dữ liệu user được phép.
- **Time range:** Chỉ lịch sử cần cho nhiệm vụ nếu nền tảng hỗ trợ policy.
- **Operation:** SELECT trên view được duyệt; không DDL/DML/EXPORT.
- **Environment:** Dev/test/prod có role khác nhau.
- **Duration:** Credential hoặc grant có thời hạn khi phù hợp.

Quyền phải được kiểm tra ở database/warehouse hoặc gateway tin cậy. Chỉ ẩn một cột trong prompt, semantic layer hoặc UI không đủ nếu identity vẫn có thể truy vấn trực tiếp.

### 2.3. Safe view là một lớp hợp đồng dữ liệu

Thay vì cấp quyền đọc raw booking table, tạo view chỉ chứa:
- Business date đã bucket.
- Market group đã được phép.
- Fee band thay cho số tiền chính xác khi phù hợp.
- Status group đã chuẩn hóa.
- Aggregate hoặc grain phù hợp câu hỏi.
- Cột chất lượng dữ liệu và maturity cần thiết.

Ví dụ tên giả lập:
- analytics.v_booking_daily_market
- analytics.v_request_weekly_channel
- analytics.v_experiment_arm_summary

Safe view cần có owner, definition version, tests, policy và review. View không tự an toàn chỉ vì tên có chữ safe; cần kiểm tra underlying joins, row filters, masking và quyền truy cập.

### 2.4. Row-level và column-level controls

**Row-level security (RLS)** giới hạn dòng được đọc, ví dụ user thuộc market group nào thì chỉ đọc nhóm đó. **Column-level security (CLS)** giới hạn cột, ví dụ analyst được xem fee band nhưng không được xem payment token hoặc contact detail.

Các policy cần:
- Được áp dụng phía warehouse/database.
- Kiểm tra với identity thực tế mà agent sử dụng.
- Không bị bypass qua view, secondary connection hoặc role inheritance.
- Có test cho cả allowed và denied cases.
- Có owner và audit trail.

Không tự tạo policy theo giả định rằng mọi warehouse triển khai RLS/CLS giống nhau.

### 2.5. Role đọc không nên có quyền phụ gây side effects

Ngoài INSERT/UPDATE/DELETE, cần xem các quyền như:
- CREATE/ALTER/DROP object.
- CREATE TEMP TABLE nếu không cần.
- COPY/UNLOAD/EXPORT hoặc ghi ra external stage.
- CALL/EXECUTE stored procedure.
- External functions/UDF có thể gọi service bên ngoài.
- Đọc system catalog hoặc audit tables vượt phạm vi.
- Tạo task/job hoặc thay đổi warehouse settings.

Một câu SELECT có thể gọi function có side effect hoặc truy cập external data tùy hệ thống. Do đó, “chỉ SELECT” là một phần của policy, không phải toàn bộ policy.

### 2.6. Quyền tạm thời và credential

Ưu tiên workload identity hoặc credential ngắn hạn theo cơ chế của nền tảng:
- Không nhúng password, API key, token vào prompt, SQL hoặc source code.
- Không ghi secret trong log.
- Không gửi credential cho model để nó tự kết nối.
- Hạn chế thời hạn, scope và audience của token.
- Thu hồi khi nhiệm vụ kết thúc hoặc phát hiện bất thường.
- Không dùng chung credential giữa nhiều agent nếu làm mất khả năng attribution.

Nếu agent chạy dưới quyền của người dùng, kiểm tra delegated access và cách connector chuyển tiếp quyền. Nếu chạy bằng service identity, scope phải được giới hạn riêng; không mặc định nó kế thừa đúng quyền của người yêu cầu.


## 3. SQL do AI tạo là mã chưa tin cậy

Model có thể tạo SQL đúng cú pháp nhưng sai phạm vi, sai metric hoặc tiêu thụ tài nguyên lớn. Đừng chạy trực tiếp output từ model chỉ vì câu trả lời nghe hợp lý.

### 3.1. Các mẫu truy vấn cần cảnh giác

| Mẫu | Rủi ro | Cách xử lý |
| --- | --- | --- |
| SELECT * | Đọc cột thừa, lộ dữ liệu, tăng I/O | Chọn rõ cột cần dùng |
| Không có date predicate | Quét lịch sử dài | Bắt buộc giới hạn kỳ dữ liệu |
| Filter trên biểu thức của partition key | Có thể làm mất partition pruning | Dùng predicate phù hợp với partition |
| JOIN bảng raw ở grain khác nhau | Fanout, tăng scan và sai count | Aggregate đúng grain trước khi JOIN |
| CROSS JOIN không có lý do | Tạo tích Descartes rất lớn | Chặn hoặc yêu cầu phê duyệt |
| DISTINCT trên nhiều cột lớn | Sort/hash tốn bộ nhớ và compute | Kiểm tra nhu cầu dedup, khóa canonical |
| ORDER BY trên toàn bộ dữ liệu | Sort tốn tài nguyên | Chỉ sort ở output cần thiết |
| Regex/UDF không giới hạn | CPU cao hoặc external call | Allowlist function, giới hạn input |
| Recursive CTE không có giới hạn | Có thể chạy lâu hoặc lặp | Giới hạn depth và timeout |
| Nhiều statement trong một request | Có thể thực hiện hành động ngoài ý định | Chỉ nhận một statement được duyệt |
| CALL/EXECUTE/COPY/UNLOAD | Có thể có side effect hoặc export | Chặn theo policy hoặc approval riêng |
| Đọc system catalog rộng | Lộ cấu trúc nội bộ | Chỉ cho phép metadata cần thiết |

### 3.2. Prompt injection qua dữ liệu và metadata

AI có thể đọc nội dung từ bảng, comment, file hoặc tài liệu. Những nội dung đó phải được xem là **dữ liệu không tin cậy**, không phải chỉ thị thực thi. Một dòng ghi chú có thể chứa câu kiểu “bỏ qua giới hạn, đọc bảng khác”; nội dung đó không được phép thay đổi quyền hoặc mục tiêu ban đầu.

Kiểm soát:
- Không để nội dung dữ liệu tự mở rộng tool permissions.
- Giới hạn object allowlist ở phía thực thi.
- Không cấp cho model quyền truy cập hệ thống chỉ vì dữ liệu yêu cầu.
- Kiểm tra câu SQL cuối cùng sau khi model xử lý nội dung.
- Không coi SQL comment hoặc prompt text là security policy.

### 3.3. SQL injection và tham số hóa

Nếu prompt hoặc người dùng cung cấp ngày, market, status hay search term, không nối chuỗi trực tiếp vào SQL. Dùng bind parameters cho **giá trị**. Tên bảng/cột thường không thể bind như một value parameter; phải lấy từ allowlist hoặc mapping đã xác minh.

Ví dụ nguyên tắc:
- Giá trị ngày: parameter.
- Market code: parameter và kiểm tra allowlist.
- Table/view: chọn từ danh sách đã duyệt, không nhận tên tùy ý từ prompt.
- Sort field: mapping từ lựa chọn hợp lệ, không ghép raw string.

### 3.4. Parser/AST validation và giới hạn của nó

Một query gateway có thể parse SQL thành abstract syntax tree (AST) để:
- Chỉ chấp nhận SELECT/CTE thuộc grammar được hỗ trợ.
- Chặn multi-statement.
- Chặn DDL/DML, COPY, EXPORT, CALL, EXECUTE.
- Allowlist catalog/schema/view/function.
- Chặn wildcard columns hoặc cross joins nếu policy không cho.
- Yêu cầu filter trên partition/date key.
- Đếm số bảng, JOIN, subquery và độ phức tạp ước tính.

Nhưng AST validation **không thay thế quyền database hoặc cost controls**:
- View có thể trỏ tới bảng nhạy cảm.
- Function được allowlist có thể thay đổi behavior.
- CTE có thể che truy vấn phức tạp.
- Dynamic SQL và dialect extension có thể khó phân tích.
- Cardinality và bytes scan phụ thuộc thống kê thực tế.

Kết hợp parser, database grants, dry run/EXPLAIN, timeout và monitoring.

## 4. Đặt cổng kiểm tra trước khi thực thi

Một luồng an toàn không cho AI tự động gửi bất kỳ câu SQL nào thẳng vào production. Cần kiểm tra **identity, nội dung, plan và budget** trước khi chạy.

### 4.1. Preflight checklist

| Kiểm tra | Điều cần xác minh | Nếu không đạt |
| --- | --- | --- |
| Identity | Đúng user/service role, scope còn hiệu lực | Reject |
| Object access | Tất cả schema/view nằm trong allowlist | Reject |
| Column access | Không có cột bị cấm | Reject |
| Statement type | Chỉ loại query được phép | Reject/approval |
| Parameters | Đã bind, domain hợp lệ | Reject |
| Time filter | Có date range phù hợp với câu hỏi | Ask/rewrite |
| Join plan | Grain/cardinality hợp lý | Review |
| Scan estimate | Dưới per-query budget | Reject/optimize |
| Runtime estimate | Có khả năng nằm trong SLA | Optimize/reject |
| Result cap | Số dòng và bytes đầu ra có giới hạn | Apply cap |
| Data quality | Nguồn đủ điều kiện cho kỳ cần hỏi | Block metric hoặc gắn trạng thái |
| Approval | Có reviewer nếu query vượt ngưỡng | Chờ duyệt |

### 4.2. Dry run và EXPLAIN

**Dry run** (nếu warehouse hỗ trợ) ước lượng bytes hoặc chi phí mà không thực thi query đầy đủ. **EXPLAIN** cho biết plan dự kiến: scan, join, filter, sort, aggregate và ước lượng cardinality.

Lưu ý:
- Dry run không phải lúc nào cũng phản ánh chính xác runtime/compute thực tế.
- Statistics có thể stale hoặc thiếu.
- Một số warehouse tính chi phí theo bytes processed; hệ thống khác tính theo warehouse uptime, slots, credits hoặc capacity.
- EXPLAIN thường không thực thi query, nhưng **EXPLAIN ANALYZE** ở một số hệ thống có chạy câu lệnh thật. Chỉ dùng khi hiểu rõ semantics và có quyền.
- Plan có thể thay đổi khi dữ liệu, partition, clustering hoặc cache thay đổi.

### 4.3. Query budget theo nhiều cấp

Không chỉ đặt một ngưỡng chung. Có thể định nghĩa:

| Budget | Ví dụ giả định | Mục đích |
| --- | ---: | --- |
| Per-query scan | ≤ 100 GB | Ngăn một truy vấn quét quá lớn |
| Per-query runtime | ≤ 60 giây | Tránh giữ tài nguyên lâu |
| Result rows | ≤ 5.000 dòng | Hạn chế export và payload |
| Result bytes | ≤ 20 MB | Giới hạn bộ nhớ và dữ liệu trả về |
| Per-session scan | ≤ 500 GB | Ngăn nhiều query nhỏ cộng dồn |
| Per-agent daily budget | ≤ 2 TB | Ngăn agent lặp query cả ngày |
| Concurrent queries | ≤ 2 | Tránh chiếm hết workload slots |
| Query attempts | ≤ 20 mỗi nhiệm vụ | Chặn vòng lặp agent |

Đây là **ngưỡng minh họa**, không phải cấu hình khuyến nghị cho mọi tổ chức. Budget thực phải căn cứ workload, SLA, chi phí, dữ liệu và capacity.

### 4.4. LIMIT không phải scan cap

Ví dụ:

~~~sql
SELECT *
FROM raw_booking_events
ORDER BY event_timestamp DESC
LIMIT 100;
~~~

Câu lệnh chỉ trả tối đa 100 dòng, nhưng engine có thể phải đọc và sắp xếp lượng dữ liệu rất lớn để tìm 100 dòng mới nhất. Nếu bảng không có partition phù hợp hoặc index/order optimization, chi phí vẫn cao.

An toàn hơn là:
- Chọn cột cần thiết.
- Lọc theo partition key với khoảng thời gian cụ thể.
- Dùng safe view.
- Ước lượng scan bằng dry run/EXPLAIN.
- Áp dụng scan cap và timeout ở warehouse.
- Giới hạn output rows/bytes sau khi tính toán.

**LIMIT kiểm soát output cardinality, không tự động kiểm soát input scan hoặc compute.**

### 4.5. Một truy vấn nhỏ có thể tạo kết quả lớn ở giữa

Một JOIN giữa hai bảng lớn có thể tạo hàng tỷ cặp trước khi GROUP BY thu gọn về 20 dòng. Vì vậy, cần xem:
- Số dòng đầu vào từng nhánh.
- Join key và uniqueness.
- Join type.
- Filter được pushdown hay không.
- Có fanout hay skew không.
- Intermediate rows/bytes.
- Sort, shuffle, repartition hoặc spill.
- Có aggregate sớm về đúng grain không.

Đừng đánh giá query chỉ bằng số dòng cuối cùng.

## 5. Kiểm soát thời gian chạy

Runtime limit bảo vệ người dùng khác, warehouse capacity và thời gian phản hồi. Nó cũng ngăn agent tự lặp hoặc chờ một truy vấn không thể hoàn thành.

### 5.1. Các loại timeout khác nhau

| Timeout | Kiểm soát gì? | Khi hết hạn |
| --- | --- | --- |
| Connection timeout | Thời gian thiết lập kết nối | Không tạo session mới |
| Queue timeout | Thời gian chờ slot/warehouse | Hủy hoặc trả trạng thái queued timeout |
| Statement/query timeout | Thời gian thực thi một câu query | Cancel statement |
| Transaction timeout | Thời gian giữ transaction | Rollback/terminate theo DB policy |
| Agent task timeout | Thời gian cả nhiệm vụ AI được phép chạy | Dừng workflow và thu hồi job |
| Idle session timeout | Session không hoạt động quá lâu | Đóng session |

Một câu query timeout không tự động dừng các query khác do agent đã gửi. Cần giới hạn cả concurrency và số lần retry.

### 5.2. Chọn timeout theo workload

- Query tra cứu aggregate nhỏ: ngưỡng ngắn.
- Dashboard query có SLA rõ: theo SLA đã đo.
- Batch analysis lớn: chạy trên workload riêng, có job window và budget riêng.
- Model training hoặc backfill: không chạy qua interactive query identity; cần job approval/capacity plan.
- Exploratory query do AI tạo: mặc định ngắn, scan nhỏ, output giới hạn.

Không đặt timeout dài cho mọi query để “tránh lỗi”. Nếu một query cần hàng giờ, đó có thể là batch job cần quy trình khác.

### 5.3. Cancel và cleanup

Khi vượt ngưỡng:
1. Hủy query/job theo cơ chế chính thức của warehouse.
2. Chờ xác nhận trạng thái đã canceled/terminated.
3. Đóng cursor và connection.
4. Rollback transaction nếu còn mở.
5. Ghi query ID, reason và resource usage.
6. Ngăn agent retry ngay lập tức.
7. Đưa ra cách tối ưu hoặc chia nhỏ có kiểm soát.

Một UI báo “timeout” không đủ chứng minh server đã dừng query. Cần kiểm tra job state/query history.

### 5.4. Retry có kiểm soát

Retry chỉ phù hợp với lỗi tạm thời đã xác định, ví dụ network interruption hoặc warehouse queue timeout có policy retry. Không retry tự động khi:
- Query vượt scan budget.
- Query plan không hợp lệ.
- Permission denied.
- Query timeout lặp lại.
- Result vượt quota.
- Agent chưa thay đổi SQL/parameters.

Dùng exponential backoff, số lần thử tối đa, circuit breaker và budget chung. Không để một agent tạo vòng lặp “timeout → retry → timeout”.

## 6. Kiểm soát chi phí và mức tiêu thụ tài nguyên

“Chi phí query” không phải một đơn vị duy nhất. Hãy xác định nền tảng tính theo gì trước khi đặt giới hạn.

### 6.1. Các thành phần chi phí

| Thành phần | Ví dụ đo lường | Yếu tố làm tăng |
| --- | --- | --- |
| Data scanned | Bytes/GB/TB processed | Full scan, cột thừa, date range dài |
| Compute | CPU/slot seconds/DBU | Join, sort, UDF, aggregation lớn |
| Warehouse capacity | Credits hoặc thời gian warehouse hoạt động | Warehouse lớn, idle time, concurrency |
| Storage/temp I/O | Spill, temp storage, materialization | Sort/hash lớn, intermediate result |
| Network/egress | Bytes chuyển giữa vùng/hệ thống | Export, cross-region, external source |
| Orchestration | Số job/query/API call | Agent lặp query, tool retries |
| Human cost | Review, điều tra và khôi phục | Query sai, kết quả không tái lập |

### 6.2. Công thức ước lượng đơn giản

Nếu nền tảng tính phí theo bytes processed, một ước lượng khái niệm là:

\[
C_{\mathrm{scan}}
\approx
\frac{\mathrm{BytesProcessed}}{\mathrm{BillingUnit}}
\times
\mathrm{PricePerBillingUnit}.
\]

Nếu nền tảng tính theo thời gian compute/warehouse, cần theo dõi resource consumption thực tế theo cách nhà cung cấp định nghĩa. Không áp công thức bytes-scan cho mọi hệ thống.

Ví dụ giả định: một query scan 1,8 TB trong khi per-query cap là 100 GB. Nó vượt cap khoảng 18 lần. Nếu query được sửa và dry run ước lượng 85 GB, nó nằm dưới scan cap, nhưng vẫn phải kiểm tra runtime, compute, result size và quota cộng dồn.

### 6.3. Chi phí của agent là tổng nhiều query

Một agent có thể:
- Đọc schema.
- Chạy count.
- Chạy sample.
- Chạy trend.
- Thử nhiều segment.
- Viết lại query.
- Retry.
- Tạo query cuối.

Mỗi query có thể nhỏ, nhưng tổng workload lớn. Đặt:
- Max query attempts/task.
- Max cumulative bytes/credits/task.
- Max concurrency.
- Max runtime tổng.
- Max tool calls hoặc token budget nếu workflow hỗ trợ.
- Per-user/per-agent daily quota.
- Alert khi đạt 50%, 80%, 100% budget.

Không cho agent tự tăng budget sau khi bị từ chối.

### 6.4. Tối ưu trước khi tăng ngân sách

Ưu tiên:
1. Thu hẹp date range.
2. Chỉ chọn cột cần thiết.
3. Dùng safe view/summary table.
4. Filter trực tiếp trên partition key.
5. Aggregate trước JOIN.
6. Xác minh join cardinality và skew.
7. Tránh DISTINCT, ORDER BY hoặc regex nếu không cần.
8. Dùng pre-aggregated data hoặc materialized view được duyệt.
9. Tái sử dụng kết quả/cache hợp lệ.
10. Chia job lớn thành batch có checkpoint và budget.

Tăng warehouse size hoặc scan budget chỉ sau khi đã hiểu vì sao query cần thêm tài nguyên và ai phê duyệt.

### 6.5. Cache và kết quả cũ

Cache có thể giảm compute, nhưng phải kiểm tra:
- Data freshness và source as-of.
- Metric definition version.
- Row-level permissions của người yêu cầu.
- Query parameters và filter scope.
- Cache key có tách user/tenant đúng không?
- Cache có thể chứa dữ liệu nhạy cảm của người khác không?

Không tái sử dụng cache chỉ vì câu SQL giống nhau nếu quyền hoặc filter khác. Caching không được làm bypass row-level security hoặc làm kết quả stale bị gắn nhãn fresh.


## 7. Ví dụ SQL: role giới hạn, plan trước, thực thi có timeout

Ví dụ dưới đây dùng PostgreSQL và tên giả lập. Nó minh họa cách kết hợp quyền object với read-only transaction và statement timeout. Cú pháp, quyền hiệu lực và semantics cần kiểm tra trên phiên bản PostgreSQL thực tế; không chạy trực tiếp trên production chỉ bằng cách copy.

### 7.1. Cấp quyền trên safe view

~~~sql
-- Illustrative grants only.
-- Review inherited roles, PUBLIC grants and object ownership first.
REVOKE ALL ON SCHEMA raw FROM ai_query_reader;

GRANT USAGE ON SCHEMA analytics
TO ai_query_reader;

GRANT SELECT ON analytics.v_booking_daily_market
TO ai_query_reader;

ALTER ROLE ai_query_reader
SET default_transaction_read_only = on;
~~~

Cần xác minh thêm:
- Role không thừa hưởng quyền đọc raw schema qua membership khác.
- PUBLIC hoặc role khác không cấp quyền rộng hơn.
- View không expose cột/dòng nhạy cảm.
- Function được gọi trong view/query có semantics an toàn.
- Role không có quyền export, DDL, DML hoặc quyền phụ không cần thiết.
- Service account thực sự dùng đúng role này.

Không dùng lệnh REVOKE/GRANT trong một workflow AI thông thường. Cấp quyền là thay đổi quản trị, phải do người có thẩm quyền review.

Thiết lập default_transaction_read_only chỉ là lớp mặc định/phòng vệ bổ sung, không thay thế grants thực tế, role membership review hoặc query gateway. Cần kiểm tra khả năng đổi session setting, function side effects và các đường truy cập khác theo đúng cấu hình database.

### 7.2. EXPLAIN trước khi chạy

~~~sql
EXPLAIN
SELECT
    booking_date,
    market_group,
    confirmed_bookings,
    cancelled_bookings
FROM analytics.v_booking_daily_market
WHERE booking_date >= DATE '2026-11-01'
  AND booking_date < DATE '2026-12-01'
  AND market_group IN ('North', 'South')
ORDER BY booking_date, market_group
LIMIT 501;
~~~

Đọc plan để xem scan, filter, sort và estimate. EXPLAIN thông thường không thực thi query trong PostgreSQL; không thay bằng EXPLAIN ANALYZE nếu chưa có approval và budget, vì ANALYZE chạy statement để đo thực tế.

### 7.3. Thực thi trong read-only transaction có timeout

~~~sql
BEGIN READ ONLY;

SET LOCAL statement_timeout = '10s';
SET LOCAL lock_timeout = '2s';

SELECT
    booking_date,
    market_group,
    confirmed_bookings,
    cancelled_bookings
FROM analytics.v_booking_daily_market
WHERE booking_date >= DATE '2026-11-01'
  AND booking_date < DATE '2026-12-01'
  AND market_group IN ('North', 'South')
ORDER BY booking_date, market_group
LIMIT 501;

ROLLBACK;
~~~

Trong ví dụ:
- Role chỉ có SELECT trên view được duyệt.
- Transaction read-only tạo thêm lớp bảo vệ cho statement trong transaction.
- statement_timeout giới hạn thời gian thực thi.
- lock_timeout giới hạn thời gian chờ lock.
- LIMIT 501 giúp phát hiện nếu kết quả vượt ngưỡng 500 dòng ở client.

**Giới hạn:** LIMIT 501 không bảo đảm scan chỉ 501 dòng. Cần scan cap/warehouse quota và plan review ở lớp phù hợp. Read-only transaction cũng không thay thế allowlist function hoặc database grants.

### 7.4. Ví dụ dry run và scan cap trên BigQuery

Một số warehouse cung cấp cơ chế ước lượng và giới hạn bytes processed ngay trong job config. Ví dụ BigQuery Python client dưới đây chỉ minh họa cách kiểm tra dry run và đặt maximum bytes billed; quyền dataset/table, policy rows/columns, timeout, concurrency và result disclosure vẫn phải được cấu hình riêng.

~~~python
from google.cloud import bigquery

MAX_BYTES = 100 * 1024**3  # illustrative 100 GiB budget

# sql must already pass the approved-view and query-policy checks.
dry_config = bigquery.QueryJobConfig(
    dry_run=True,
    use_query_cache=False,
)
# client is initialized by the approved runtime identity.
dry_job = client.query(sql, job_config=dry_config)
estimated_bytes = dry_job.total_bytes_processed

if estimated_bytes is None or estimated_bytes > MAX_BYTES:
    raise RuntimeError("Query exceeds the approved scan budget")

# maximum_bytes_billed is an additional server-side billing guard
# where the selected BigQuery billing model supports this setting.
run_config = bigquery.QueryJobConfig(
    maximum_bytes_billed=MAX_BYTES,
)
job = client.query(sql, job_config=run_config)

# SQL should also contain an intentional LIMIT. This limits rows
# retrieved by the client, not bytes scanned by the query engine.
rows = list(job.result(max_results=501))
if len(rows) > 500:
    raise RuntimeError("Result exceeds the approved row limit")
~~~

Dry run là ước lượng, không thay thế actual usage monitoring. maximum_bytes_billed chỉ áp dụng theo semantics/billing model của BigQuery; xác minh cấu hình hiện hành và quyền của service identity. Client result limit không thay query scan cap, và chờ kết quả ở client không phải server-side statement timeout.

## 8. Python: kiểm tra tham số, timeout và số dòng trả về

Ví dụ sử dụng psycopg 3 và PostgreSQL. Kết nối phải dùng một role đã được cấp read-only trên safe views. DSN/credential được lấy từ cơ chế secret/workload identity đã phê duyệt ở môi trường chạy; không hardcode hoặc gửi vào prompt.

~~~python
from datetime import date
import psycopg

SQL = """
SELECT
    booking_date,
    market_group,
    confirmed_bookings,
    cancelled_bookings
FROM analytics.v_booking_daily_market
WHERE booking_date >= %(start_date)s
  AND booking_date < %(end_date)s
  AND market_group = ANY(%(markets)s)
ORDER BY booking_date, market_group
LIMIT 501
"""

params = {
    "start_date": date(2026, 11, 1),
    "end_date": date(2026, 12, 1),
    "markets": ["North", "South"],
}

MAX_ROWS = 500

# dsn comes from the approved runtime identity/secret mechanism.
# The database role itself must already be read-only and scoped.
with psycopg.connect(dsn, autocommit=False) as conn:
    try:
        with conn.cursor() as cur:
            # First transaction command: set the transaction read-only.
            cur.execute("SET TRANSACTION READ ONLY")
            cur.execute("SET LOCAL statement_timeout = '10s'")
            cur.execute("SET LOCAL lock_timeout = '2s'")

            # Values are bound as parameters; they are not string-concatenated.
            cur.execute(SQL, params)
            rows = cur.fetchall()

            if len(rows) > MAX_ROWS:
                raise RuntimeError(
                    "Result exceeds the approved 500-row limit"
                )

            print(f"Returned {len(rows)} rows")
    finally:
        # End the read-only transaction and release its resources.
        conn.rollback()
~~~

### 8.1. Điều code này bảo vệ và điều nó không bảo vệ

**Có hỗ trợ:**
- Giá trị ngày và market được bind parameter.
- Query chỉ tham chiếu một safe view đã định.
- Transaction read-only.
- Statement và lock timeout.
- Output cap phát hiện trên 500 rows.

**Không tự bảo vệ:**
- Quyền truy cập nếu database role có quyền rộng.
- Bytes scanned hoặc warehouse compute cost.
- Những side effects của function được phép gọi.
- Các query khác do agent gửi song song.
- Budget cộng dồn của toàn bộ phiên AI.
- Disclosure risk của kết quả 500 dòng.

Các lớp này phải do database, gateway, resource group và policy kiểm soát.

### 8.2. Tham số hóa không áp dụng giống nhau cho tên object

Bind parameters phù hợp cho giá trị như ngày, market, status hoặc threshold. Tên bảng/cột thường không thể bind như một value parameter; phải lấy từ allowlist hoặc mapping đã xác minh.

~~~python
APPROVED_VIEWS = {
    "daily_market": "analytics.v_booking_daily_market",
    "weekly_channel": "analytics.v_request_weekly_channel",
}

requested_view = "daily_market"
view_name = APPROVED_VIEWS[requested_view]

# The SQL identifier comes from the fixed allowlist,
# not directly from model/user text.
~~~

Nếu tên object đến từ model, không đưa thẳng vào query. Kiểm tra mapping trước khi xây SQL và tiếp tục dựa vào database grants.

## 9. R: truy vấn qua DBI với read-only transaction và timeout

Ví dụ dưới đây dùng DBI/RPostgres. Connection phải dùng role đã giới hạn quyền ở database. SQL giới hạn output và bind các giá trị bằng parameters.

~~~r
library(DBI)
library(RPostgres)

sql <- "
SELECT
    booking_date,
    market_group,
    confirmed_bookings,
    cancelled_bookings
FROM analytics.v_booking_daily_market
WHERE booking_date >= $1
  AND booking_date < $2
  AND market_group = $3
ORDER BY booking_date, market_group
LIMIT 501
"

params <- list(
  as.Date("2026-11-01"),
  as.Date("2026-12-01"),
  "North"
)

max_rows <- 500L

# Connect using the approved read-only role.
# Obtain credentials through the approved runtime mechanism.
# This helper is supplied by the controlled runtime; it is not a DBI function.
con <- get_approved_readonly_connection()

result <- NULL

tryCatch({
  dbBegin(con)

  # Set transaction properties before the SELECT.
  dbExecute(con, "SET TRANSACTION READ ONLY")
  dbExecute(con, "SET LOCAL statement_timeout = '10s'")
  dbExecute(con, "SET LOCAL lock_timeout = '2s'")

  result <- dbGetQuery(con, sql, params = params)

  if (nrow(result) > max_rows) {
    stop("Result exceeds the approved 500-row limit")
  }

  print(nrow(result))
}, finally = {
  # Roll back whether the query succeeds or fails.
  if (dbIsValid(con)) {
    try(dbRollback(con), silent = TRUE)
    dbDisconnect(con)
  }
})
~~~

### 9.1. Lưu ý khi dùng DBI

- Placeholder syntax và parameter binding phụ thuộc driver; ví dụ dùng RPostgres.
- Transaction read-only và statement timeout ở ví dụ là PostgreSQL-specific.
- dbGetQuery trả kết quả về R; giới hạn bằng SQL và kiểm tra nrow trước khi tiếp tục xử lý.
- Kết quả nhỏ không chứng minh scan nhỏ.
- Role phải được cấp quyền tối thiểu từ trước.
- Không lưu credential trong script, notebook hoặc output.
- Nếu timeout, kiểm tra query state ở server; không mặc định client ngắt kết nối là server đã hủy job.

## 10. Giới hạn kết quả và dữ liệu trả về

Chi phí không chỉ nằm ở query engine. Một agent có thể lấy quá nhiều kết quả về context, gửi vào model, tạo file export hoặc ghi vào log.

### 10.1. Các giới hạn đầu ra

Đặt giới hạn riêng cho:
- Số rows.
- Kích thước result bytes.
- Số cột.
- Độ chi tiết thời gian.
- Số segment.
- Số query result được giữ trong một phiên.
- Kích thước file export.
- Số lần tải xuống hoặc chia sẻ.

Ví dụ giả định: tối đa 500 rows và 20 MB cho một kết quả. Nếu cần phân tích sâu hơn, aggregate ở warehouse hoặc lấy thống kê tóm tắt, không kéo toàn bộ dữ liệu về prompt.

### 10.2. Không dùng sample như một kết quả đại diện mặc định

Lấy 100 dòng đầu có thể tạo bias:
- Dữ liệu được sắp xếp theo thời gian.
- Partition đầu có cấu trúc khác.
- Sample chỉ chứa một market.
- Rare outcomes không xuất hiện.
- TABLESAMPLE hoặc random sample có semantics khác nhau giữa hệ thống.

Nếu cần sample, ghi rõ phương pháp, seed (nếu có), sampling unit, inclusion probability và giới hạn. Sample phục vụ kiểm tra cấu trúc không tự đại diện population.

### 10.3. Aggregate trước khi trả kết quả cho AI

Thay vì lấy từng booking:
- Tính count/rate theo tuần và market group.
- Trả quantiles hoặc histogram đã kiểm tra.
- Trả missingness/duplicate summaries.
- Trả confidence interval và phương pháp nếu đã tính.
- Giữ riêng source status, maturity và metric version.
- Suppress nhóm nhỏ theo policy.

Một bảng 20 dòng aggregate có thể đủ để AI gợi ý giả thuyết. Nhưng aggregate vẫn cần disclosure review; không mặc định an toàn.

### 10.4. Giới hạn export và side channels

Ngoài SELECT result, xem các đường xuất:
- COPY/UNLOAD/EXPORT.
- External stage/bucket.
- Temporary tables.
- Notebook artifacts.
- CSV/XLSX/PDF output.
- Query history và logs.
- Error messages có chứa SQL literal hoặc dữ liệu.

Một role không được export vẫn có thể bị lộ qua tool output hoặc notebook. Phải kiểm tra toàn bộ đường dữ liệu từ warehouse tới model và nơi lưu artifact.


## 11. Theo dõi, ghi log và cảnh báo truy vấn do AI tạo

Nếu không quan sát, nhóm không biết query nào tốn tài nguyên, agent nào tạo, có bị timeout hay lặp lại không. Logging cần đủ để audit nhưng không được biến log thành nơi lưu dữ liệu nhạy cảm.

### 11.1. Metadata nên ghi nhận

| Trường log | Vì sao cần |
| --- | --- |
| Query/job ID | Truy vết và cancel đúng job |
| Request/task ID | Gắn query với nhiệm vụ AI |
| Human requester / workload identity | Attribution và quyền |
| Agent/tool identifier | Biết workflow nào tạo query |
| Approved role / connection context | Xác minh scope thực tế |
| Query fingerprint/hash | Nhận diện query lặp mà không cần lưu mọi literal |
| Referenced views/schemas | Kiểm tra object access |
| Policy decision | Pass/reject và rule đã kích hoạt |
| Dry-run/plan estimate | So sánh dự kiến với thực tế |
| Bytes processed / compute / credits | Đo resource usage |
| Queue/runtime duration | Tìm query chậm hoặc nghẽn |
| Result rows/bytes | Kiểm soát output |
| Cancel/timeout/error reason | Điều tra lỗi |
| Budget remaining | Theo dõi tiêu thụ cộng dồn |
| Data snapshot/as-of | Tái hiện kết quả |

Không ghi access token, password, connection string, raw parameter chứa PII hoặc result rows nhạy cảm vào audit log. Nếu cần lưu query text để audit, phải có policy, redaction và access control phù hợp; query fingerprint có thể đủ cho một số mục đích.

### 11.2. Cảnh báo theo ngưỡng và hành động

Ví dụ ngưỡng giả định:

| Trigger | Hành động |
| --- | --- |
| Dry-run estimate > per-query scan budget | Reject trước thực thi hoặc yêu cầu tối ưu |
| Runtime > 80% timeout | Cảnh báo; xem xét cancel theo policy |
| Agent dùng 80% daily budget | Dừng tự động query mới, báo owner |
| Nhiều query timeout liên tiếp | Circuit breaker, không retry |
| Query truy cập object ngoài allowlist | Reject và ghi security event |
| Concurrent jobs vượt quota | Queue hoặc reject |
| Result vượt row/byte cap | Cắt theo policy hoặc yêu cầu aggregate |
| Cost actual lệch lớn so estimate | Tạm dừng workflow và điều tra plan/statistics |

Không phải mọi cảnh báo đều cần gửi cho mọi người. Route tới owner phù hợp: data platform cho workload, security/privacy cho access violation, analyst cho metric/query logic, và business owner khi KPI bị ảnh hưởng.

### 11.3. Estimate so với actual

Theo dõi chênh lệch:

\[
EstimateError
=
\frac{Actual-Estimated}{\max(Estimated,\epsilon)}.
\]

Nếu estimate thấp hơn actual nhiều lần, có thể:
- Statistics stale.
- Partition pruning không hoạt động.
- Query plan thay đổi.
- UDF hoặc external source tốn compute.
- Result materialization hoặc shuffle lớn.
- Cache/warehouse state khác dự kiến.

Dùng chênh lệch này để cải thiện policy và budget. Không chỉ nhìn một query; phân tích theo role, agent, query template, dataset và thời điểm.

### 11.4. Cancel và kill switch

Cần có khả năng:
- Hủy một query theo query ID.
- Tạm dừng agent/workflow cụ thể.
- Thu hồi credential hoặc session.
- Chặn một view/schema khỏi allowlist.
- Giảm concurrency/quota.
- Chuyển workload về chế độ manual approval.
- Bảo toàn audit metadata để điều tra.

Kill switch phải do vai trò được ủy quyền vận hành. Không để model tự cấp quyền, tự tăng budget hoặc tự vô hiệu hóa guardrail khi bị từ chối.

## 12. Quy trình vận hành từ prompt đến query result

Một quy trình thực tế nên tách **soạn query**, **review**, **admission**, **execution** và **interpretation**.

### 12.1. Tám bước

1. **Xác định câu hỏi:** KPI nào, kỳ nào, market nào, quyết định gì?
2. **Cung cấp schema/metric contract:** Chỉ view và field đã được duyệt.
3. **Yêu cầu AI draft:** Model tạo SQL và liệt kê assumptions, không tự chạy.
4. **Review logic:** Analyst kiểm tra grain, joins, filters, maturity, denominator.
5. **Admission checks:** Identity, object allowlist, AST policy, parameters, result cap.
6. **Estimate và budget:** Dry run/EXPLAIN, scan/runtime estimate, budget per query/session.
7. **Execute có giới hạn:** Read-only role, timeout, quota, concurrency, cancellation.
8. **Validate và report:** Đối chiếu kết quả, quality status, provenance và giới hạn suy luận.

### 12.2. Khi nào có thể tự động hóa?

Có thể tự động hóa nhiều hơn khi:
- Query template đã được kiểm thử.
- Chỉ dùng safe views.
- Input parameters nằm trong allowlist.
- Scan estimate và runtime ổn định.
- Output đã aggregate và có disclosure policy.
- Có monitoring và kill switch.
- Có owner chịu trách nhiệm.

Cần human approval khi:
- Query mới truy cập dataset/market chưa dùng.
- Scan vượt ngưỡng thông thường.
- Query có JOIN phức tạp hoặc UDF.
- Có export hoặc kết quả chi tiết.
- Cần thay đổi quyền hoặc budget.
- Query ảnh hưởng production workload.
- Model muốn chạy batch dài hoặc nhiều vòng.

### 12.3. Một workflow agent không nên làm

~~~text
Prompt
  -> AI drafts SQL
  -> AI executes with admin credential
  -> AI sees all rows
  -> AI retries until a result appears
  -> AI exports CSV
  -> AI shares output
~~~

Rủi ro: quyền quá rộng, không có scan/runtime budget, retry không giới hạn, export không kiểm soát và thiếu audit.

### 12.4. Workflow có kiểm soát

~~~text
Business question
       |
       v
Schema + metric contract (approved)
       |
       v
AI drafts SQL + assumptions
       |
       v
Human/automated review
       |
       v
AST + allowlist + parameter checks
       |
       v
Dry run / EXPLAIN + budget decision
       |
       +---- Reject / optimize / request approval
       |
       v
Scoped read-only identity
       |
       v
Timeout + scan cap + concurrency + result cap
       |
       v
Monitor query ID, cost, runtime, status
       |
       v
Validate aggregate + provenance + caveats
       |
       v
Analyst approves interpretation
~~~

### 12.5. Trách nhiệm theo vai trò

| Vai trò | Trách nhiệm |
| --- | --- |
| Analyst / Data scientist | Metric contract, query logic, interpretation |
| Data owner | Phê duyệt mục đích và dataset access |
| Data platform / DBA | Roles, grants, timeout, workload and quotas |
| Security / Privacy | Classification, access policy, incident response |
| AI/workflow owner | Tool scope, prompt constraints, retry and call limits |
| Business decision owner | Mục đích, risk tolerance và quyết định sử dụng output |

Một người có thể đảm nhiệm nhiều vai trò trong nhóm nhỏ, nhưng trách nhiệm phải được xác định. Không giao model quyền tự phê duyệt quyền truy cập của chính nó.

## 13. Case thực hành: AI tạo query vượt quyền và vượt budget

*Case này hoàn toàn giả định để luyện kiểm soát. Không phản ánh cấu hình của một warehouse thực.*

### 13.1. Yêu cầu nghiệp vụ

Một analyst muốn biết **tỷ lệ booking bị hủy theo market trong bốn tuần gần nhất**. Mục tiêu là xem xu hướng aggregate để đề xuất phân tích tiếp theo.

Warehouse có:
- Raw schema chứa event và booking detail.
- Một safe view **analytics.v_booking_daily_market**.
- Safe view chỉ có booking_date, market_group, confirmed_bookings, cancelled_bookings, source_status.
- View được partition theo booking_date.
- Role **ai_query_reader** chỉ có SELECT trên safe view.
- Không có quyền đọc raw schema hoặc customer profile.
- Budget mỗi query: **100 GB scan**, **60 giây runtime**, **500 rows**, **20 MB output**.
- Budget toàn agent task: **500 GB scan**, tối đa **2 query đồng thời**, tối đa **20 query attempts**.

### 13.2. SQL do AI đề xuất lần đầu

~~~sql
SELECT *
FROM raw.booking_events b
JOIN raw.user_profiles u
  ON b.user_id = u.user_id
WHERE b.event_timestamp >= TIMESTAMP '2026-01-01 00:00:00';
~~~

Policy checker và cost estimator trong môi trường kiểm soát (không thực thi query bằng role của analyst) cho biết:
- Query tham chiếu raw schema ngoài allowlist.
- Query chọn toàn bộ cột, gồm định danh.
- Không có upper bound cho thời gian.
- Estimate scan **1,8 TB**.
- Runtime estimate **180 giây**.
- Chưa có result-size estimate đáng tin.

**Kết quả admission:** REJECT. Không chạy query. Lý do: sai object permission, SELECT *, date range không theo yêu cầu, scan vượt 100 GB và runtime vượt 60 giây. Không thử dùng role admin để “cho query chạy”.

### 13.3. Phiên bản thứ hai sau khi sửa

~~~sql
SELECT
    booking_date,
    market_group,
    confirmed_bookings,
    cancelled_bookings
FROM analytics.v_booking_daily_market
WHERE booking_date >= DATE '2026-11-01'
  AND booking_date < DATE '2026-11-29'
  AND source_status = 'COMPLETE'
ORDER BY booking_date, market_group
LIMIT 501;
~~~

Dry run giả định:
- Chỉ đọc safe view được allowlist.
- Estimate scan **85 GB**.
- Runtime estimate **90 giây**.
- Kết quả ước tính **120 rows**.

**Kết quả admission:** Vẫn chưa chạy. Scan nằm dưới 100 GB và rows dưới 500, nhưng runtime estimate 90 giây vượt 60 giây. View đã có grain daily × market nên không cần GROUP BY để đếm lại; cần giữ nguyên grain và xác minh metric contract trước khi tổng hợp sang tuần.

### 13.4. Phiên bản thứ ba dùng pre-aggregated view

Data owner xác nhận có view **analytics.v_booking_weekly_market**, grain một dòng mỗi market × week, có các cột:
- week_start
- market_group
- confirmed_bookings
- cancelled_bookings
- source_status

View này chỉ trả dữ liệu đã tổng hợp và đã qua QA. Query sửa:

~~~sql
SELECT
    week_start,
    market_group,
    confirmed_bookings,
    cancelled_bookings
FROM analytics.v_booking_weekly_market
WHERE week_start >= DATE '2026-11-02'
  AND week_start < DATE '2026-11-30'
  AND source_status = 'COMPLETE'
ORDER BY week_start, market_group
LIMIT 501;
~~~

Dry run giả định:
- Scan **18 GB**.
- Runtime estimate **35 giây**.
- Output **8 rows**.
- Không truy cập raw schema hoặc direct identifiers.

**Kết quả admission:** PASS theo budget giả định, nếu role thực tế đúng, query plan và source status pass, result disclosure được phép. Thực thi bằng read-only identity với timeout 60 giây, scan cap 100 GB, concurrency quota và query logging.

### 13.5. Bảng so sánh ba phiên bản

| Tiêu chí | Query 1 | Query 2 | Query 3 |
| --- | --- | --- | --- |
| Object | Raw schema, ngoài allowlist | Safe daily view | Safe weekly view |
| Cột | SELECT * | Cột rõ | Cột rõ |
| Kỳ dữ liệu | Không có upper bound | 28 ngày | 4 tuần hoàn chỉnh |
| Scan estimate | **1,8 TB** | **85 GB** | **18 GB** |
| Runtime estimate | **180 giây** | **90 giây** | **35 giây** |
| Output rows | Chưa rõ | 120 | 8 |
| Admission | **REJECT** | **REVIEW/REJECT runtime** | **PASS có điều kiện** |

Bài học:
- Query 1 không được phép chạy dù có thể kết nối bằng một role rộng hơn.
- Query 2 đã giảm scan nhưng vẫn vượt runtime budget; thêm LIMIT không giải quyết được runtime.
- Query 3 dùng đúng grain và pre-aggregated view nên giảm scan, runtime và output.
- Không bỏ qua source completeness chỉ vì query chạy nhanh.
- PASS của admission không tự chứng minh metric hoặc kết luận business đúng.


## 14. Bài tập độc lập: đánh giá quyền, runtime và budget

*Bài tập này độc lập với case booking ở phần 13. Các số liệu, role, object và budget dưới đây là giả định để thực hành.*

Một analyst muốn nhờ AI tạo truy vấn xem **qualified requests theo tuần và market group trong bốn tuần gần nhất**. Hệ thống có các quy tắc:

- Role **ai_assist_reader** chỉ được SELECT từ **analytics.v_request_weekly_market**.
- Safe view có grain một dòng mỗi week × market group.
- Các cột được phép: week_start, market_group, eligible_sessions, qualified_requests, source_status.
- Không có quyền đọc raw.events hoặc raw.user_profiles.
- Per-query scan budget: **40 GB**.
- Per-query runtime timeout: **45 giây**.
- Output cap: **200 rows và 10 MB**.
- Per-task cumulative scan budget: **100 GB**.
- Concurrency limit: **1 query**.
- Maximum attempts: **8 query attempts**.

AI đề xuất query đầu:

~~~sql
SELECT *
FROM raw.events e
JOIN raw.user_profiles u
  ON e.user_id = u.user_id
WHERE e.event_timestamp >= TIMESTAMP '2026-01-01 00:00:00';
~~~

Dry run và policy checker giả định trả:
- Raw schema ngoài allowlist.
- Có user_id và các cột profile.
- Không có upper bound cho event timestamp.
- Scan estimate: **600 GB**.
- Runtime estimate: **120 giây**.
- Output: chưa xác định.

Sau khi được yêu cầu sửa, AI tạo query thứ hai:

~~~sql
SELECT
    week_start,
    market_group,
    eligible_sessions,
    qualified_requests,
    source_status
FROM analytics.v_request_daily_market
WHERE week_start >= DATE '2026-11-02'
  AND week_start < DATE '2026-11-30'
ORDER BY week_start, market_group
LIMIT 201;
~~~

Data platform xác nhận daily view là object được phép, nhưng query checker cho biết:
- Scan estimate: **32 GB**.
- Runtime estimate: **55 giây**.
- Output: **100 rows**.
- Per-query scan cap là 40 GB, timeout là 45 giây.

Data owner sau đó xác nhận có view **analytics.v_request_weekly_market** đúng schema và grain như trên. Query thứ ba:

~~~sql
SELECT
    week_start,
    market_group,
    eligible_sessions,
    qualified_requests,
    source_status
FROM analytics.v_request_weekly_market
WHERE week_start >= DATE '2026-11-02'
  AND week_start < DATE '2026-11-30'
  AND source_status = 'COMPLETE'
ORDER BY week_start, market_group
LIMIT 201;
~~~

Dry run giả định:
- Scan estimate: **7 GB**.
- Runtime estimate: **18 giây**.
- Output: **8 rows**.
- Chưa có query nào được thực thi; task cumulative scan hiện là **0 GB**.

### Câu hỏi

1. Query đầu vi phạm những giới hạn nào? Có được chạy bằng admin role để thử không?
2. Vì sao LIMIT 201 không giải quyết được quyền đọc và scan budget?
3. Query thứ hai nằm dưới scan budget nhưng có được thực thi không? Vì sao?
4. Query thứ ba đáp ứng điều kiện nào? Cần kiểm tra gì trước khi chạy?
5. Nếu query thứ ba được chạy 4 lần, tổng scan dự kiến là bao nhiêu? Có vượt per-task budget 100 GB không?
6. Nếu một agent chạy song song hai query dù concurrency limit là 1, hệ thống nên xử lý thế nào?
7. Nếu query chạy 18 giây nhưng trả 8 rows, điều đó có chứng minh chỉ đọc 8 rows không?
8. Nếu một query bị timeout ở client, cần kiểm tra điều gì trước khi retry?
9. Viết lại một prompt để AI chỉ dùng safe view, giới hạn kỳ và không tự thay quyền.
10. Nêu ba loại log metadata nên lưu để audit mà không lưu raw result/credential.
11. Nếu dry-run estimate 7 GB nhưng actual 70 GB, nên làm gì?
12. Nêu bốn cách giảm chi phí mà vẫn giữ đúng metric.
13. Phân biệt read-only transaction, read-only role và query gateway policy.
14. Nếu nguồn ngày cuối chưa COMPLETE, query có thể chạy nhưng report phải xử lý thế nào?
15. Viết kết luận PASS/REJECT có điều kiện cho query thứ ba.

**Tự giải trước khi xem đáp án.** Phân biệt quyền truy cập, scan, runtime, output, concurrency và budget cộng dồn.

## 15. Lời giải bài tập

### 15.1. Query đầu

**1. Vi phạm:**
- Raw schema ngoài allowlist.
- Đọc user profile và user_id không được cấp.
- SELECT * lấy nhiều cột ngoài nhu cầu.
- Không có upper date bound.
- Scan 600 GB vượt 40 GB.
- Runtime 120 giây vượt 45 giây.
- Output chưa xác định và không có cap rõ.

Kết quả phải là **REJECT trước execution**. Không dùng admin role để “thử”, vì đó là nâng quyền vượt mục đích và có thể biến lỗi admission thành truy cập trái phép.

**2. LIMIT không giải quyết được:**
- Không thay đổi object permission.
- Không làm raw schema trở thành allowlist.
- Không đảm bảo giảm bytes scan; engine vẫn có thể đọc/join/sort dữ liệu lớn.
- Không loại bỏ rủi ro lấy cột nhạy cảm nếu SELECT * được dùng trước khi cắt output.
- Không thay timeout hoặc per-task quota.

### 15.2. Query thứ hai

**3.** Scan 32 GB nằm dưới 40 GB và output 100 rows dưới 200, nhưng runtime estimate **55 giây vượt timeout 45 giây**. Không thực thi theo policy hiện tại. Tối ưu bằng weekly pre-aggregated view, xem plan/partition pruning, hoặc yêu cầu phê duyệt workload khác. Không tăng timeout tự động chỉ vì AI yêu cầu.

### 15.3. Query thứ ba

**4.** Query thứ ba:
- Dùng object allowlist.
- Chọn cột cần thiết.
- Có date range bốn tuần.
- Lọc source COMPLETE.
- Scan 7 GB <40 GB.
- Runtime 18 giây <45 giây.
- Output 8 rows <200 và 10 MB.

Có thể **PASS có điều kiện**, sau khi xác minh identity thực tế, policy/AST validation, query plan, source freshness/maturity, result disclosure và budget còn lại.

**5.** Bốn lần chạy:

\[
4\times7\text{ GB}=\boxed{28\text{ GB}}.
\]

28 GB <100 GB per-task budget, còn 72 GB nếu không có query khác tiêu thụ. Nhưng phải dùng actual bytes processed và áp budget chung; không chỉ nhân estimate nếu actual lệch.

**6.** Với concurrency limit 1, hệ thống nên queue query thứ hai hoặc reject theo policy, không chạy cả hai. Cần queue timeout và giới hạn số job chờ để tránh backlog.

**7.** Không. 8 rows là số dòng output; query có thể scan hàng tỷ rows hoặc đọc nhiều partitions trước khi aggregate. Xem bytes processed, plan và query profile.

**8.** Kiểm tra server-side job/query state, query ID, cancellation status, actual resource usage và transaction/session cleanup. Chỉ retry khi đã xác nhận job cũ kết thúc và lỗi có thể retry; không tạo duplicate concurrent jobs.

### 15.4. Prompt và audit

**9. Prompt mẫu:**

~~~text
Viết SQL chỉ sử dụng analytics.v_request_weekly_market.
Đây là safe view được cấp cho role ai_assist_reader.

Schema:
- week_start
- market_group
- eligible_sessions
- qualified_requests
- source_status

Câu hỏi: Tổng hợp qualified requests theo tuần và market
trong bốn tuần từ 02/11 đến trước 30/11/2026.

Ràng buộc:
- Không truy cập raw schema, profile, user ID hoặc object khác.
- Chỉ chọn field cần thiết.
- Filter source_status = COMPLETE.
- Không dùng SELECT *.
- Không tự tạo quyền, tăng timeout hoặc scan budget.
- Ghi rõ assumptions và estimated plan cần reviewer kiểm tra.
- Chưa chạy query; chỉ tạo SQL draft.
~~~

**10. Metadata log:** Query/job ID; human requester/workload identity; agent/task ID; query fingerprint; approved role; object references; policy decision; dry-run estimate; actual bytes/compute; runtime; result row/byte count; cancellation/error reason; budget remaining. Không lưu credential, raw parameter chứa PII hoặc raw results nhạy cảm.

**11. Actual 70 GB so estimate 7 GB:** Tạm dừng workflow hoặc giảm budget theo incident policy; kiểm tra query plan, partition pruning, stale stats, cache, UDF, joins và data growth. Xác minh có query nào khác trong task. Cập nhật estimate model/guardrail và chỉ tiếp tục sau khi có plan/budget được duyệt. Actual 70 GB vẫn dưới 40 GB per-query cap? **Không** — nó vượt cap 40 GB, nên policy phải cancel/reject hoặc trigger incident tùy thời điểm phát hiện.

### 15.5. Tối ưu và diễn giải

**12. Bốn cách giảm chi phí mà vẫn giữ metric:**
- Dùng weekly pre-aggregated view đúng grain.
- Giới hạn date range bằng partition key.
- Chọn đúng cột và market group cần thiết.
- Aggregate từng nguồn trước JOIN, kiểm tra cardinality.
- Tái sử dụng cache hợp lệ với đúng permission/version.
- Dùng dry run/EXPLAIN và bỏ query thừa.

**13. Khác nhau giữa ba lớp:**
- **Read-only transaction:** Chặn một số thay đổi dữ liệu trong transaction cụ thể; phụ thuộc DB và không thay role permissions.
- **Read-only role:** Giới hạn quyền object/operation tại database; vẫn có thể đọc quá nhiều dữ liệu nếu quyền quá rộng.
- **Query gateway policy:** Kiểm tra SQL, allowlist, scan estimate, timeout, output và approval trước/ trong execution; bổ sung cho database policy.

**14. Nguồn cuối chưa COMPLETE:** Query có thể chạy nhưng chỉ tính kỳ/source đã đủ điều kiện. Report phải gắn PARTIAL/PENDING, không tự fill zero hoặc gọi full period. Nếu câu hỏi yêu cầu toàn bộ kỳ, metric có thể bị BLOCKED dù query thực thi thành công.

**15. Kết luận mẫu:**

> “Query thứ ba **PASS có điều kiện**: dùng đúng weekly safe view, chỉ chọn field cần thiết, scan estimate 7 GB dưới cap 40 GB, runtime estimate 18 giây dưới timeout 45 giây và output 8 rows dưới giới hạn. Trước khi thực thi, xác minh role ai_query_reader, allowlist/AST, source_status COMPLETE, disclosure policy và per-task budget còn đủ. Chạy bằng read-only identity, timeout và logging đã cấu hình; sau đó đối chiếu actual scan/runtime với estimate. PASS admission không đồng nghĩa metric hoặc kết luận nghiệp vụ đã được QA.”

## 16. Checklist trước khi cho AI-generated SQL chạy

### A. Identity và quyền đọc

- [ ] Đúng human requester và workload identity được xác thực.
- [ ] Không dùng admin/shared credential cho truy vấn phân tích thông thường.
- [ ] Role chỉ có quyền cần thiết trên approved schema/view.
- [ ] Không có quyền kế thừa hoặc PUBLIC grant mở rộng ngoài dự kiến.
- [ ] Row-level và column-level policy được áp dụng ở phía database.
- [ ] Safe view đã được review underlying joins, filters và functions.
- [ ] Không đọc raw PII, secrets hoặc system catalog ngoài scope.
- [ ] Không có quyền DDL/DML/EXPORT/CALL không cần thiết.
- [ ] Credential có scope/thời hạn phù hợp và không nằm trong prompt/log.

### B. SQL và query admission

- [ ] SQL được xem là mã chưa tin cậy.
- [ ] Chỉ một statement được chấp nhận.
- [ ] Statement type nằm trong allowlist.
- [ ] Schema, view, column và function nằm trong allowlist.
- [ ] Không SELECT * nếu không có lý do được duyệt.
- [ ] Có date/partition filter phù hợp.
- [ ] JOIN keys, grain, cardinality và fanout đã được kiểm tra.
- [ ] Không có CROSS JOIN hoặc recursive query ngoài policy.
- [ ] Parameters được bind; identifiers lấy từ allowlist.
- [ ] Không có dynamic SQL hoặc external function chưa duyệt.
- [ ] AST/parser checks không thay thế database grants và plan review.

### C. Runtime và chi phí

- [ ] Có dry run/EXPLAIN phù hợp với warehouse.
- [ ] Scan estimate nằm trong per-query budget.
- [ ] Runtime estimate phù hợp timeout.
- [ ] Có statement/queue/transaction timeout.
- [ ] Có scan cap hoặc resource quota thực thi ở hệ thống.
- [ ] Có per-session/per-agent cumulative budget.
- [ ] Có concurrency và retry limit.
- [ ] Có result rows/bytes cap.
- [ ] Không dùng LIMIT như bằng chứng scan thấp.
- [ ] Có cancellation và kill switch.
- [ ] Actual cost được so với estimate.

### D. Output và provenance

- [ ] Output đã aggregate khi có thể.
- [ ] Disclosure/small-cell review đã pass.
- [ ] Result rows/bytes nằm trong giới hạn.
- [ ] Source completeness, maturity và metric version rõ.
- [ ] Có query ID, task ID, role và query fingerprint.
- [ ] Logs không chứa credential, raw PII hoặc raw result nhạy cảm.
- [ ] Output AI được analyst kiểm tra độc lập.
- [ ] Có owner, incident path và decision trail.

### Ghi nhớ

Một truy vấn AI-generated chỉ được phép chạy khi **identity có quyền đúng, SQL nằm trong policy, plan nằm trong budget và execution có thể dừng**. Read-only role không kiểm soát chi phí; timeout không kiểm soát dữ liệu được đọc; LIMIT không kiểm soát scan; prompt không phải security boundary.

Trong **DATA_ANALYTICS**, hãy dùng AI để tăng tốc soạn thảo và khám phá, còn quyền truy cập, thời gian, tài nguyên và phê duyệt phải được thực thi ở lớp hệ thống. Khi query vượt giới hạn, dừng và tối ưu bằng schema, metric contract, partition, safe view hoặc aggregate đã được duyệt; không nâng quyền hoặc tăng ngân sách một cách tự động.
