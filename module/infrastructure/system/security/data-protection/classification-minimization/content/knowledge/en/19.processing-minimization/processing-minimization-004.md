# Column selection

## 1. Bối cảnh: xử lý nhiều cột hơn nhu cầu là một dạng thu thập và sao chép thừa

Một nền tảng học trực tuyến lưu bảng `learner_profiles` với email, số điện thoại, ngày sinh, mã định danh, thông tin xác minh và trạng thái tài khoản. Bảng `assessment_results` lưu điểm, khóa học, thời gian hoàn thành và phản hồi của giảng viên. Nhóm phân tích muốn tạo **báo cáo số học viên hoàn thành theo khóa và kỳ**.

Đoạn mã ETL cũ đọc toàn bộ hai bảng, đưa tất cả cột vào bộ nhớ của worker, ghép chúng theo `learner_id`, ghi một file tạm vào data lake và cuối cùng chỉ chọn `course_id`, `period`, `completed_count` để vẽ biểu đồ. Dashboard không hiện email, nhưng email, số điện thoại và tham chiếu giấy tờ đã đi qua worker, file tạm, trace lỗi và storage trung gian.

Hệ thống có thể đạt đúng kết quả kinh doanh nhưng vẫn tạo ra **vùng xử lý dữ liệu rộng hơn mức cần thiết**.

**Column selection (lựa chọn cột)** trong bài toán **processing minimization** là việc thiết kế truy vấn và pipeline sao cho mỗi phép xử lý chỉ truy cập, giữ và chuyển tiếp những thuộc tính thực sự cần cho mục đích đã xác định. Column ở đây có thể là cột SQL, trường trong DataFrame, thuộc tính JSON, field của message/event hoặc trường feature của một job xử lý dữ liệu. Tên gọi “column selection” bắt nguồn từ thao tác chọn trường trong bảng, nhưng nguyên tắc có thể mở rộng sang cấu trúc dữ liệu khác.

Điểm khác biệt so với chỉ **ẩn field trong response** là chọn cột cần diễn ra **càng sớm càng hợp lý trong luồng xử lý**. Khi một pipeline đã tải toàn bộ hồ sơ vào bộ nhớ hoặc chuyển sang một kho khác, việc lọc các cột thừa ở bước cuối không xóa được các lần truy cập và bản sao trước đó.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, bài **Column selection** thuộc chương **Minimization xử lý**, nối hoạt động **kiểm kê – gắn nhãn nhạy cảm – xác định mục đích và phạm vi chia sẻ – giảm dữ liệu trong xử lý – masking – retention/xóa – bảo vệ log, bản sao và dữ liệu kiểm thử**.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **cột trả về**, **cột được phép**, **cột làm đầu vào cho phép tính** và **cột thực sự bị đọc bởi hệ thống xử lý**.
2. Lập **purpose–column contract** cho một truy vấn hoặc pipeline, kể cả cột phụ thuộc vào `WHERE`, `JOIN`, `GROUP BY` và kiểm tra chất lượng.
3. Giải thích ý nghĩa của **projection**, **projection pushdown**, **column pruning**, **predicate pushdown**, và giới hạn phụ thuộc bộ máy SQL/định dạng lưu trữ.
4. Chuyển truy vấn `SELECT *`, ETL “đọc cả bảng” và serializer toàn entity thành phép chọn dữ liệu tối thiểu.
5. Kết hợp lựa chọn cột với **row-level authorization**, **field-level policy**, masking/redaction và dữ liệu tổng hợp.
6. Thiết kế điểm kiểm soát tại SQL, Spring Data JPA/JDBC, Spark/DataFrame, API, event và output artifact.
7. Đánh giá dữ liệu nhạy cảm vẫn có thể bị đọc gián tiếp qua điều kiện lọc, phép join, thuộc tính dẫn xuất hoặc bảng trung gian.
8. Kiểm thử đúng phạm vi cột ở cả source, intermediate, sink, log, cache, backup và dữ liệu kiểm thử.

## 2. Bốn tập cột cần phân biệt

### 2.1. Không phải mọi cột xuất hiện trong một luồng đều có vai trò giống nhau

Giả sử truy vấn nghiệp vụ:

```sql
SELECT course_id, COUNT(*) AS completed_count
FROM assessment_results
WHERE completed = TRUE
  AND term_id = :term_id
GROUP BY course_id;
```

Kết quả chỉ có hai cột: `course_id` và `completed_count`. Nhưng phép tính **cần kiểm tra** `completed` và `term_id`. Tùy cấu trúc dữ liệu và kế hoạch thực thi, engine có thể đọc các cột điều kiện đó, dù không trả chúng ra kết quả.

Để phân tích đúng, nên tách:

| Tập cột | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Output columns** | Cột trong bảng/artifact cuối | `course_id`, `completed_count` |
| **Computation/dependency columns** | Cột cần để lọc, join, group, tính toán, kiểm tra quyền hoặc tính đúng | `completed`, `term_id`, có thể `learner_id` để đếm người duy nhất |
| **Policy-authorized columns** | Cột được phép xử lý cho actor/purpose/action theo nguồn có thẩm quyền | Tập được phê duyệt cho job thống kê |
| **Physically read/materialized columns** | Cột mà runtime thực sự đọc, giải mã, đưa vào bộ nhớ/buffer hoặc chuyển tiếp | Phụ thuộc execution plan và source format |

**Không nên kết luận “chỉ xử lý hai cột” chỉ từ câu `SELECT` trả hai cột.** Đúng hơn phải nói “đầu ra có hai cột”; để xác định xử lý thực tế cần xem truy vấn, phụ thuộc và kế hoạch thực thi.

### 2.2. Mô hình ký hiệu

Với tác vụ `J`, định nghĩa:

- `O(J)`: tập cột đầu ra.
- `D(J)`: tập cột phụ thuộc của phép tính, gồm điều kiện lọc, join, group và cột phục vụ kiểm tra quyền.
- `A(J)`: tập cột được phép xử lý theo purpose/policy.
- `R(J)`: tập cột thực sự đọc/đưa vào các tầng xử lý, nếu có thể quan sát.

Tập cột **cần cho logic** là:

\[
N(J)=O(J)\cup D(J)
\]

Một thiết kế hợp lệ phải có `N(J)` nằm trong phạm vi được phép `A(J)`, hoặc sử dụng **một biến đổi/khả năng được cho phép riêng** không làm lộ giá trị nguồn ra môi trường không được phép. Ngay cả khi `N(J)` nhỏ, `R(J)` có thể rộng hơn do engine, SDK hoặc format. Phải kiểm tra và giảm chênh lệch đó khi mục tiêu bảo vệ yêu cầu.

Không xem các tập này là cơ chế kiểm soát truy cập tự động; chúng là mô hình để review thiết kế.

### 2.3. Ba khía cạnh minimization độc lập

| Khía cạnh | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Thu thập** | Có cần lưu email ngay từ lúc đăng ký khóa học không? | Không yêu cầu ngày sinh nếu không cần |
| **Xử lý** | Job báo cáo có cần đọc và đưa email qua worker không? | Chỉ dùng trạng thái hoàn thành, khóa, kỳ |
| **Truy cập/chia sẻ** | Người nhận được xem cột nào? | Nhà kiểm định chỉ nhận số liệu nhóm |

Một pipeline chỉ xuất hai cột vẫn có thể xử lý thừa ở trung gian; một pipeline xử lý tối thiểu vẫn phải có **authorization** để không cho người lạ gọi truy vấn với scope rộng.

## 3. Purpose–column contract: chọn cột từ mục tiêu công việc

### 3.1. Bắt đầu từ câu hỏi đầu ra

Thay vì “bảng có những cột gì?”, hãy hỏi:

1. Tác vụ tạo ra **kết quả nghiệp vụ** nào?
2. Độ chính xác và độ hạt nào đủ cho kết quả?
3. Cần lọc theo điều kiện nào, join theo khóa nào?
4. Cột nào cần cho **quyền và scope**?
5. Cột nào phải xuất hiện trong output và cột nào chỉ được dùng tạm?
6. Những cột nào hoàn toàn không phục vụ purpose?
7. Ai/systems nào được phép nhìn thấy **giá trị đầu vào tạm**?
8. Bản trung gian, job log, artifact và output sống bao lâu?

Ví dụ “số học viên hoàn thành theo khóa và kỳ” không cần mặc định `email`, `phone`, `birth_date`, `identity_document_ref` hoặc `support_notes`.

### 3.2. Ma trận theo use case

| Use case | Cột đầu ra | Cột phục vụ xử lý | Cột không nên đưa vào job |
| --- | --- | --- | --- |
| Tỷ lệ hoàn thành theo khóa | `course_id`, `period`, `completed_count` | `completed`, `term_id`, khóa khử trùng lặp nếu cần | Email, phone, giấy tờ, payment details |
| Tính điểm trung bình theo lớp | `course_id`, `average_score` | `score`, `finalized`, `term_id`, quyền course | Mật khẩu, ghi chú hỗ trợ, thông tin liên hệ |
| Gửi thông báo lỗi nộp bài | `delivery_status` hoặc event an toàn | `account_ref` bên trong service gửi, `notification_channel` | Raw bài làm, toàn bộ hồ sơ học viên |
| Hỗ trợ tra lỗi thanh toán | `transaction_ref`, `safe_error_code`, `status` | Trạng thái giao dịch, ticket scope | Payment token, secret, toàn request body |
| Xác minh chứng chỉ | `verification_status`, `certificate_ref` | Bằng chứng tối thiểu trong vùng hạn chế | Tài liệu đầy đủ gửi tới mọi caller |
| Dashboard hiệu năng API | Route template, status class, latency histogram | Request duration, status code | Email, user ID, HTTP body |
| Phân tích tỷ lệ rời bỏ khóa | Nhóm theo khóa/kỳ | Tín hiệu phù hợp mục đích đã đánh giá | Mọi hành vi chi tiết hoặc profile không cần |

Mỗi hàng là một **thiết kế cần đánh giá**, không phải mặc nhiên cấp quyền cho mọi actor. Một purpose có thể hợp lệ nhưng một người gọi chưa được ủy quyền thực hiện purpose đó.

### 3.3. Mẫu hợp đồng YAML

```yaml
processing_column_contract:
  id: course-completion-aggregation-v1
  owner: learning-analytics
  purpose_id: compute_course_completion_counts
  source:
    dataset_id: assessment_results
    label: CONFIDENTIAL
    categories: [personal_data, assessment_result]
    schema_version: assessment-results-v4
  actor:
    service: approved-reporting-job
    authorized_scope: assigned_reporting_period_and_courses
  allowed_processing_columns:
    - learner_id
    - course_id
    - term_id
    - completed
    - finalized
  output_columns:
    - course_id
    - period
    - completed_count
  prohibited_columns:
    - email
    - phone
    - identity_document_ref
    - authentication_secret
    - support_notes
  transforms:
    - filter_authorized_scope
    - select_required_columns
    - aggregate_distinct_learners
    - review_small_groups
  destination: approved-summary-store
  output_label_review: required
  retention_policy_ref: derived-report-lifecycle
  change_triggers:
    - source_schema_changed
    - purpose_changed
    - destination_changed
    - query_or_job_changed
```

Ví dụ trên cố ý cho phép `learner_id` ở **vùng xử lý tin cậy** để khử trùng lặp, nhưng **không** cho xuất nó trong bản tổng hợp. Tên nhãn và policy là minh họa; ở dự án thật cần phê duyệt theo luật, hợp đồng và chính sách áp dụng.

### 3.4. Cột “chỉ tạm” vẫn là dữ liệu được xử lý

Một cột không xuất hiện ở output nhưng được đọc để xác định người dùng, lọc hoặc join vẫn tạo hoạt động xử lý. Vì vậy:

- Chỉ đọc khi có mục đích/ủy quyền phù hợp.
- Không ghi giá trị tạm ra log.
- Không mang cột đó qua bước tiếp theo nếu không cần.
- Không dùng môi trường phân tích rộng để đọc bí mật rồi xóa về sau.
- Phân loại và quản trị đường đi/retention của nơi trung gian.

Một request “không cho phép nhận `learner_id` trong output” không tự cấm sử dụng khóa này nội bộ nếu cần và được ủy quyền; cần quy tắc riêng cho **quyền xử lý** và **quyền tiết lộ**.

## 4. SQL projection: cách nhìn cơ bản và lỗi SELECT *

### 4.1. Truy vấn chưa tối thiểu

```sql
-- Anti-pattern: đọc mọi cột dù dashboard chỉ cần số lượng.
SELECT *
FROM learner_profiles AS l
JOIN assessment_results AS r
  ON l.learner_id = r.learner_id
WHERE r.completed = TRUE
  AND r.term_id = :term_id;
```

Rủi ro của cách này:

- Nhận cả email, số điện thoại, giấy tờ và field mới trong hồ sơ.
- Tăng độ rộng của các bảng trung gian hoặc dữ liệu truyền giữa thành phần.
- Dễ log/cache/serialize toàn bản ghi.
- Phát sinh phụ thuộc vào schema và serializer ngoài ý muốn.
- Cấp khả năng truy cập dữ liệu rộng hơn mục đích.

`SELECT *` không phải lúc nào cũng đồng nghĩa engine quét mọi byte ở tầng vật lý, nhưng khi output query thực sự là toàn bộ cột, việc đưa dữ liệu vào các tầng tiếp theo rõ ràng trở nên khó kiểm soát hơn.

### 4.2. Chọn đúng cột ở một phép tính

```sql
SELECT r.course_id,
       COUNT(DISTINCT r.learner_id) AS completed_count
FROM assessment_results AS r
WHERE r.term_id = :term_id
  AND r.completed = TRUE
  AND r.finalized = TRUE
  AND r.course_id IN (:authorized_course_ids)
GROUP BY r.course_id;
```

Ở đây `learner_id` vẫn là cột phụ thuộc để đếm **học viên duy nhất**. Nếu nghiệp vụ chỉ cần đếm bản ghi hoàn thành và dữ liệu bảo đảm một hàng/người/khóa/kỳ, `COUNT(*)` có thể đủ; cần thống nhất định nghĩa metric để không đếm nhầm các lần nộp lại.

`authorized_course_ids` phải do server xác minh từ quyền của job và phạm vi báo cáo, không nhận nguyên từ client. Với tập scope rỗng, hệ thống phải từ chối hoặc trả rỗng, **không bỏ điều kiện lọc**.

### 4.3. Không cần join bảng hồ sơ chỉ để lấy số liệu học tập

Nếu `assessment_results` đã có đầy đủ khóa/tiêu chí, job không cần join `learner_profiles`. Loại cả phép join giúp giảm:

- Tài sản nguồn phải truy cập.
- Quyền đọc thêm trên bảng hồ sơ.
- Số cột/khóa di chuyển trong pipeline.
- Nguy cơ tăng số hàng do join không đúng cardinality.

Đây là **tối thiểu hóa cả nguồn và phụ thuộc**, không chỉ sửa phần `SELECT`.

### 4.4. COUNT(*) không giống SELECT *

`COUNT(*)` có nghĩa đếm hàng theo ngữ nghĩa SQL; nó **không yêu cầu trả mọi cột** như `SELECT *`. Engine có thể dùng index hoặc đường thực thi khác tùy kế hoạch. Không nên cấm `COUNT(*)` bằng một rule mù quáng chỉ vì ký tự `*` xuất hiện.

### 4.5. Cột trong WHERE và JOIN là phụ thuộc ngầm

Xét:

```sql
SELECT r.course_id, COUNT(*) AS total
FROM assessment_results AS r
JOIN learner_profiles AS l
  ON l.learner_id = r.learner_id
WHERE l.country_code = :country_code
GROUP BY r.course_id;
```

Query trả chỉ `course_id` và `total` nhưng xử lý `learner_id` và `country_code`; các thuộc tính này có thể liên kết với người học. Việc dùng `country_code` để lọc cũng có thể đưa ra kết quả nhóm rất nhỏ. **Giảm cột đầu ra không tự biến phép tính thành ẩn danh.**

## 5. Projection pushdown và column pruning

### 5.1. Projection là gì?

Trong mô hình quan hệ, **projection** chọn một tập cột từ quan hệ; SQL `SELECT colA, colB` thường biểu thị phép chiếu ở đầu ra. Ở hệ thống xử lý dữ liệu, **column pruning** là tối ưu hóa loại các cột không cần thiết khỏi kế hoạch; **projection pushdown** là đẩy yêu cầu chọn cột tới gần nguồn dữ liệu/reader càng tốt khi engine và connector hỗ trợ.

Ví dụ logic:

```mermaid
flowchart LR
    RAW[("Nguồn: 40 cột")] --> READ["Reader chỉ lấy 4 cột cần"]
    READ --> FILTER["Filter / join đúng scope"]
    FILTER --> AGG["Aggregate"]
    AGG --> OUTPUT[("Output: 2 cột")]
```

Điểm quan trọng là **reader không nhất thiết phải chuyển 40 cột cho worker**. Trong nhiều định dạng dạng cột (columnar) hoặc connector hỗ trợ projection, giảm cột được yêu cầu có thể giảm lượng I/O, bộ nhớ và bề mặt dữ liệu tiếp cận.

### 5.2. Logical projection không bảo đảm physical pushdown

Các yếu tố có thể ảnh hưởng:

| Yếu tố | Tác động |
| --- | --- |
| Parquet/ORC và reader hỗ trợ column pruning | Có thể chỉ đọc phần cột cần, nhưng vẫn đọc metadata và dữ liệu phụ thuộc |
| CSV/JSON dạng dòng | Reader thường phải đọc/parse byte hoặc cấu trúc của bản ghi để tìm cột mong muốn |
| Connector JDBC/warehouse | Có thể đẩy projection vào truy vấn nguồn; cần xem query thực tế |
| View hoặc CTE | Optimizer có thể inline/prune, hoặc materialize tùy engine/kế hoạch |
| UDF opaque hoặc serialization toàn object | Có thể buộc đọc nhiều cột hơn mong đợi |
| Nested fields | Một số reader hỗ trợ nested pruning; không mặc định mọi định dạng đều có |
| SELECT * trong một nhánh trước projection | Có thể làm tăng dữ liệu trung gian nếu engine không loại được |
| Cache/persist ở bước sớm | Có thể lưu schema rộng dù output cuối hẹp |

**Mục tiêu kiểm chứng:** xem SQL gửi tới source, execution plan, số cột đọc ở scan node, số byte scan, schema của intermediate. Không chỉ nhìn dòng code cuối cùng `.select(...)`.

### 5.3. Predicate pushdown không phải projection pushdown

- **Projection pushdown:** chỉ yêu cầu các cột cần.
- **Predicate pushdown:** đẩy điều kiện lọc hàng (`WHERE`) xuống nguồn/reader.

Hai kỹ thuật bổ trợ nhau. Ví dụ chọn `course_id` và `score` nhưng lọc `term_id` có thể yêu cầu reader xử lý cả `term_id`, dù nó không có trong output. Việc predicate được đẩy xuống nguồn có thể làm giảm hàng chuyển qua mạng, nhưng **cột predicate vẫn có thể được đọc ở nguồn**.

### 5.4. Ví dụ execution plan và câu hỏi cần đọc

Một plan dạng minh họa:

```text
Scan assessment_results
  Required columns: course_id, learner_id, term_id, completed, finalized
  Filter: term_id = ... AND completed = true
Aggregate by course_id
  Aggregate: count(distinct learner_id)
Output: course_id, completed_count
```

Các dòng trên không phải output chính xác của một hệ quản trị cụ thể. Khi review plan thật, hãy hỏi:

1. Scan node cần những cột nào?
2. Có scan hoặc join cả bảng hồ sơ ngoài nhu cầu không?
3. Có materialize bảng rộng trước filter/aggregate không?
4. Bản ghi/byte nào truyền giữa các worker?
5. Các phép toán có thể đụng tới cột nhạy cảm trong UDF hoặc partitioning không?
6. Kế hoạch có đổi khi số liệu, index hoặc phiên bản engine đổi không?

Execution plan giúp kiểm chứng hiệu quả, **không tự xác nhận chính sách quyền đã đúng**.

## 6. Đưa column selection đến điểm sớm nhất an toàn

### 6.1. Lọc, chọn cột, rồi biến đổi — nhưng đừng phá phụ thuộc

Một pipeline có thể cần thực hiện các bước:

1. Xác định dataset, owner, mục đích và row scope.
2. Chỉ truy cập nguồn đã được phê duyệt.
3. Chọn những cột cho phép tính và kiểm tra quyền.
4. Lọc hàng theo kỳ, khóa học, trạng thái và tenant.
5. Join/tính toán dùng đúng các khóa cần thiết.
6. Loại các cột tạm ngay sau bước cuối cần chúng.
7. Tổng hợp/masking theo nội dung output.
8. Kiểm tra output/schema rồi mới lưu hoặc chia sẻ.

Thứ tự về mặt vật lý phụ thuộc optimizer. **Không được xóa `term_id` trước khi thực hiện filter cần nó**, hoặc xóa `learner_id` trước khi khử trùng lặp. Mục tiêu là **giảm sự tồn tại và phạm vi truy cập của dữ liệu**, không thay đổi kết quả nghiệp vụ một cách vô tình.

### 6.2. Định nghĩa dependency theo từng bước

| Bước | Cột cần | Cột được giữ sang bước tiếp |
| --- | --- | --- |
| Scope check | `tenant_id`, `course_id`, quyền job | `course_id` và cột tính toán cần |
| Filter kỳ | `term_id` | Không cần giữ `term_id` nếu đã gắn period từ tham số hợp lệ |
| Filter hoàn thành | `completed`, `finalized` | Có thể bỏ hai cột sau filter |
| Khử trùng lặp | `learner_id`, `course_id` | Chỉ cần đến cuối phép distinct |
| Aggregate | `course_id`, khóa người học đã được phép | `course_id`, `completed_count` |
| Output validation | `course_id`, `completed_count`, policy group-size | Bản tổng hợp theo policy |

Đây là một **lý luận dữ liệu**, không phải bản mô tả plan vật lý cho từng engine. Một phép toán có thể phải giữ hash/group key ở bộ nhớ tạm; cần quản trị buffer, spill và artifact nếu chứa cột nhạy cảm.

### 6.3. Materialization và spill

Kể cả không ghi một bảng trung gian ra storage bằng câu lệnh `INSERT`, engine có thể tạo shuffle spill, executor cache, temporary file hoặc checkpoint. Nếu những bước này còn chứa định danh nguồn, chúng là dữ liệu cần bảo vệ.

Giảm cột **trước khi cache/checkpoint/write** khi có thể và vẫn đúng logic. Đối với dữ liệu nhạy cảm, cần bảo vệ vùng temp, encryption, quyền đọc, retention và xử lý khi worker lỗi.

## 7. SQL với CTE, JOIN, subquery và view

### 7.1. Anti-pattern: CTE rộng, projection ở cuối

```sql
-- Có nguy cơ đọc hoặc đưa quá nhiều dữ liệu vào trung gian.
WITH joined_all AS (
    SELECT *
    FROM learner_profiles AS l
    JOIN assessment_results AS r
      ON l.learner_id = r.learner_id
)
SELECT course_id, COUNT(*) AS total
FROM joined_all
WHERE completed = TRUE
GROUP BY course_id;
```

Ngoài `SELECT *`, truy vấn có tên cột trùng giữa bảng, thiếu scope và có nguy cơ đếm trùng. Một số optimizer có thể pruning tốt, nhưng **việc dựa vào khả năng tự sửa của optimizer không thay review purpose/authorization**.

### 7.2. CTE có hợp đồng cột rõ

```sql
WITH scoped_results AS (
    SELECT r.course_id,
           r.learner_id
    FROM assessment_results AS r
    WHERE r.tenant_id = :verified_tenant_id
      AND r.term_id = :approved_term_id
      AND r.course_id IN (:server_authorized_course_ids)
      AND r.completed = TRUE
      AND r.finalized = TRUE
)
SELECT course_id,
       COUNT(DISTINCT learner_id) AS completed_count
FROM scoped_results
GROUP BY course_id;
```

CTE chỉ giữ `course_id` và `learner_id` ở đầu ra logic của bước lọc; điều kiện vẫn sử dụng `tenant_id`, `term_id`, `completed` và `finalized` tại source. Truy vấn không cần bảng `learner_profiles`. **Có thể tối ưu tiếp** bằng cách làm rõ key duy nhất và điều kiện lọc nhưng phải giữ kết quả đúng.

### 7.3. JOIN cần kiểm soát cả dữ liệu và số hàng

Khi phải join:

```sql
SELECT r.course_id,
       r.learner_id,
       c.course_category
FROM assessment_results AS r
JOIN courses AS c
  ON c.tenant_id = r.tenant_id
 AND c.course_id = r.course_id
WHERE r.tenant_id = :verified_tenant_id
  AND c.course_id IN (:server_authorized_course_ids)
  AND r.term_id = :approved_term_id;
```

Cột `tenant_id` và khóa join tham gia xử lý, dù không trả ra ngoài. Cần xác minh uniqueness và tenant isolation để tránh nhân bản hàng hoặc join nhầm dữ liệu giữa tenant.

### 7.4. SQL view không tự là ranh giới an ninh

Một view chỉ expose một số cột có thể hỗ trợ minimization:

```sql
CREATE VIEW course_completion_source AS
SELECT tenant_id,
       course_id,
       learner_id,
       term_id,
       completed,
       finalized
FROM assessment_results;
```

Ví dụ trên mới giới hạn schema logic, **chưa bảo đảm người dùng view không truy cập được mọi tenant**. Phải cấu hình DB privileges/RLS hoặc điều kiện scope phù hợp. Cũng cần xét ai có quyền SELECT trực tiếp bảng nền, view có security semantics gì trên hệ quản trị đang dùng và các đặc điểm về invoker/definer.

### 7.5. Query planner không thay threat model

Engine tối ưu `SELECT *` thành ít cột trong một số hoàn cảnh là cải tiến hiệu năng, nhưng:

- Quyền DB được cấp quá rộng vẫn có thể bị lạm dụng bằng query khác.
- Log SQL raw hoặc UDF có thể chạm tới cột không cần.
- View và nested query có thể hoạt động khác khi optimizer thay đổi.
- Worker có thể tạo bảng tạm toàn dữ liệu trước khi trả kết quả.

Để minimization bền vững cần **contract, kiểm soát quyền, phép chọn cột rõ ràng và test**, không chỉ dựa vào “optimizer sẽ làm đúng”.

## 8. Tương tác với row-level authorization, labels và masking

### 8.1. Đừng chọn ít cột nhưng chọn sai bản ghi

Một query chỉ xuất `learner_id` và `score` vẫn có thể vi phạm nếu giảng viên A lấy điểm lớp B. Row scope và column scope là hai quyết định phải kiểm tra **cùng lúc**.

```text
Processing permission =
  authorized actor + valid purpose + permitted action
  + authorized rows + authorized source/columns
  + destination + context/obligations
```

Đây là mô hình khái niệm; không phải một biểu thức boolean đủ thay tất cả kiểm soát.

### 8.2. Phân loại cột trước khi cho xử lý

| Cột | Category/nhãn tham khảo | Luồng báo cáo số hoàn thành có cần? |
| --- | --- | --- |
| `tenant_id` | business_scope | Cần kiểm soát phạm vi |
| `course_id` | course_metadata | Cần |
| `term_id` | course_metadata | Cần lọc kỳ |
| `learner_id` | pseudonymous_identifier / personal_data nếu liên kết được | Chỉ cần nếu metric đòi hỏi người duy nhất |
| `completed` | learner_assessment | Cần cho điều kiện |
| `email` | personal_data | Không |
| `phone` | personal_data | Không |
| `identity_document_ref` | sensitive_verification_ref | Không |
| `authentication_secret` | authentication_data | Không |
| `support_notes` | potentially_sensitive_free_text | Không |

Không coi mã học viên là dữ liệu vô danh chỉ vì không chứa tên; nó có thể liên kết với hồ sơ thật.

### 8.3. Masking là phép biến đổi, không phải giấy phép xử lý mọi cột

Nếu báo cáo chỉ cần `completed_count`, không cần đọc `email` rồi mask. **Không đọc email** thường tốt hơn đọc rồi thay bằng dấu sao. Nếu nghiệp vụ thực sự cần so khớp/khử trùng lặp bằng thuộc tính định danh, phải xét liệu dùng khóa khác hoặc phép toán trong vùng hạn chế có đáp ứng được không.

Masking ở UI sau khi ETL đã copy dữ liệu không giải quyết phần dữ liệu đã xử lý trước đó.

### 8.4. Derived fields cũng có thể nhạy cảm

Một cột `eligible_for_support` được suy ra từ tình trạng tài chính hoặc một boolean `verified_sensitive_document` có thể tiết lộ thông tin mà người nhận không được phép biết. **Chỉ chọn một cột dẫn xuất** không mặc nhiên làm giảm rủi ro đến mức có thể công khai. Cần gắn nhãn dựa trên ý nghĩa, độ hạt và khả năng suy luận.

## 9. Java/Spring Boot: projection tại repository

### 9.1. Anti-pattern: load toàn entity rồi mới lấy vài field

```java
// Ví dụ KHÔNG nên mặc định làm với bảng chứa dữ liệu nhạy cảm.
List<LearnerEntity> learners = learnerRepository.findAll();
List<String> codes = learners.stream()
        .map(LearnerEntity::getLearnerCode)
        .toList();
```

Ví dụ này tạo cơ hội để entity có email, phone, document references hoặc trường mới đi vào persistence context, bộ nhớ ứng dụng, debug/tracing hoặc logic mapping, dù output chỉ có mã học viên. `findAll()` còn dễ vượt row scope/tenant nếu không được ràng buộc quyền.

### 9.2. DTO projection bằng Spring Data JPA

```java
package com.example.learning.reporting;

public record CourseCompletionInput(
        String courseId,
        String learnerId,
        boolean completed
) {}
```

```java
package com.example.learning.reporting;

import java.util.List;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

public interface CompletionProjectionRepository
        extends Repository<AssessmentResultEntity, Long> {

    @Query("""
        select new com.example.learning.reporting.CourseCompletionInput(
            r.courseId,
            r.learnerId,
            r.completed
        )
        from AssessmentResultEntity r
        where r.tenantId = :tenantId
          and r.termId = :termId
          and r.courseId in :courseIds
          and r.finalized = true
        """)
    List<CourseCompletionInput> fetchForApprovedScope(
            @Param("tenantId") String verifiedTenantId,
            @Param("termId") String approvedTermId,
            @Param("courseIds") List<String> serverAuthorizedCourseIds);
}
```

**Lưu ý thực tế:** ví dụ chỉ là thành phần của ứng dụng, cần entity mapping, package, dependencies và service authorization. Không gọi với `serverAuthorizedCourseIds` do client tự gửi mà chưa kiểm tra. Nếu job chỉ cần aggregate, thường nên **aggregate ngay trong SQL** thay vì chuyển từng `learnerId` tới application.

### 9.3. Aggregate ngay trong DB khi phù hợp

Một repository projection aggregate có thể trả:

```java
package com.example.learning.reporting;

public record CourseCompletionSummary(
        String courseId,
        long completedCount
) {}
```

```java
@Query("""
    select new com.example.learning.reporting.CourseCompletionSummary(
        r.courseId,
        count(distinct r.learnerId)
    )
    from AssessmentResultEntity r
    where r.tenantId = :tenantId
      and r.termId = :termId
      and r.courseId in :courseIds
      and r.completed = true
      and r.finalized = true
    group by r.courseId
    """)
List<CourseCompletionSummary> countForAuthorizedScope(
        @Param("tenantId") String tenantId,
        @Param("termId") String termId,
        @Param("courseIds") List<String> courseIds);
```

Đoạn mã này là **fragment đặt trong interface repository phù hợp**, không phải file Java độc lập. `count(distinct r.learnerId)` trả `long` theo kiểu JPQL phù hợp với constructor; kết quả cần được kiểm tra về **ngữ nghĩa người học duy nhất**, nhóm nhỏ và quyền hiển thị. Bản ghi cá nhân được đọc/xử lý trong DB theo quyền, nhưng không cần đi tới Java worker.

### 9.4. Hạn chế “N+1” và overfetch trong ORM

Một entity có quan hệ eager fetch hoặc interceptor tự load hồ sơ liên quan có thể gây đọc thêm cột/bảng dù query mục tiêu nhỏ. DTO projection giảm nguy cơ nhưng cần xem SQL thật và query plan của ORM, nhất là khi có nested property hoặc mapping phức tạp.

**Kiểm thử bằng query được phát sinh**, không chỉ dựa vào tên method hay kiểu response. Không nên bật log tham số SQL chứa PII trong production để chứng minh query; dùng dữ liệu thử, truy vấn mẫu được làm sạch và công cụ phù hợp.

## 10. JDBC/SQL trực tiếp: rõ hợp đồng từ câu truy vấn

Khi dùng Spring JDBC, truy vấn rõ field cho phép và ánh xạ sang DTO:

```java
package com.example.learning.reporting;

import java.util.List;
import java.util.Map;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;

public final class CompletionJdbcRepository {
    private final NamedParameterJdbcTemplate jdbc;

    public CompletionJdbcRepository(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<CourseCompletionSummary> summarize(
            String verifiedTenantId,
            String approvedTermId,
            List<String> serverAuthorizedCourseIds) {
        if (serverAuthorizedCourseIds.isEmpty()) {
            return List.of();
        }

        String sql = """
                SELECT course_id,
                       COUNT(DISTINCT learner_id) AS completed_count
                FROM assessment_results
                WHERE tenant_id = :tenantId
                  AND term_id = :termId
                  AND course_id IN (:courseIds)
                  AND completed = TRUE
                  AND finalized = TRUE
                GROUP BY course_id
                """;

        return jdbc.query(
                sql,
                Map.of(
                        "tenantId", verifiedTenantId,
                        "termId", approvedTermId,
                        "courseIds", serverAuthorizedCourseIds
                ),
                (rs, rowNum) -> new CourseCompletionSummary(
                        rs.getString("course_id"),
                        rs.getLong("completed_count")
                )
        );
    }
}
```

Ví dụ không triển khai authorization service. Caller **phải xác minh** tenant, kỳ và course scope trước khi gọi; các biến không được lấy thẳng từ request rồi coi là đáng tin. `IN (:courseIds)` được hỗ trợ theo cơ chế binding collection của `NamedParameterJdbcTemplate`, với tập rỗng xử lý riêng để không tạo SQL sai hoặc vô tình bỏ scope.

Nếu job cần bổ sung cột vào kết quả, thay đổi phải qua review purpose-column contract và test trước khi thêm vào `SELECT`.

## 11. Spark/DataFrame: select sớm, filter đúng và kiểm tra plan

### 11.1. Ví dụ PySpark dùng để diễn giải luồng

```python
from pyspark.sql import functions as F

source = spark.read.parquet("approved://assessment-results")

scoped = source.where(
    (F.col("tenant_id") == verified_tenant_id)
    & (F.col("term_id") == approved_term_id)
    & (F.col("course_id").isin(server_authorized_course_ids))
    & (F.col("completed") == True)
    & (F.col("finalized") == True)
)

minimal = scoped.select("course_id", "learner_id")

summary = (
    minimal.groupBy("course_id")
    .agg(F.countDistinct("learner_id").alias("completed_count"))
)

approved_output = summary.select("course_id", "completed_count")
```

Đây là **ví dụ cú pháp** cho Spark SQL DataFrame và các biến scope được tính bên ngoài bởi hệ thống đáng tin; đường `approved://` là placeholder khái niệm, không phải connector thực tế. Khi chạy Spark thật, cần cấu hình nguồn, security, partitioning, quyền job, schema, kế hoạch thực thi và sink.

### 11.2. `select` không nói hết cột đã đọc

Đoạn `minimal = scoped.select(...)` chỉ giữ hai cột trong schema output của DataFrame đó. Nhưng `where` đã sử dụng `tenant_id`, `term_id`, `completed` và `finalized`; Spark có thể đọc những cột này tại source để lọc. Có thể dùng `explain(...)` và metrics thực thi để xem pruning và pushdown, không giả định mọi connector đều hỗ trợ.

### 11.3. Tránh cache toàn nguồn

Anti-pattern:

```python
# Không nên cache bảng rộng nếu job chỉ cần hai cột sau lọc.
source = spark.read.parquet("approved://assessment-results").cache()
summary = source.filter(...).select("course_id", "learner_id")
```

Ví dụ với `...` chỉ mô tả anti-pattern, không phải Python chạy độc lập. Cache source rộng có thể lưu cả những field nhạy cảm không cần thiết; nếu phải cache, cân nhắc cache DataFrame đã lọc và chọn cột **đúng mục đích, quyền và kế hoạch**. Cũng cần bảo vệ shuffle spill, checkpoint, temporary tables và vùng executor.

### 11.4. Nested fields và schema evolution

Một cột `profile` dạng struct có `email`, `phone`, `locale`. Nếu chỉ cần `locale`, nên chọn thuộc tính cụ thể và kiểm chứng reader có nested pruning:

```python
locale_only = profiles.select(F.col("profile.locale").alias("locale"))
```

Với JSON row-based, việc parse có thể cần đọc toàn blob; “select nested field” không có nghĩa engine không nhìn thấy các byte khác. Schema evolution cũng có thể thêm field nhạy cảm vào struct; kiểm soát phép xuất thành JSON hoặc `struct(*)` để tránh gửi cả object.

## 12. Định dạng dữ liệu ảnh hưởng minimization vật lý

### 12.1. Columnar so với row-based

| Nguồn | Lợi ích hoặc giới hạn của column selection |
| --- | --- |
| **Parquet/ORC** | Tổ chức dữ liệu theo cột, thường hỗ trợ đọc chọn cột khi engine/connector tương thích |
| **CSV** | Reader thường đọc các dòng và parse delimiter; output vẫn có thể chỉ chứa cột cần |
| **JSON/NDJSON** | Có thể phải parse object/dòng chứa nhiều field trước khi chọn |
| **Relational DB** | Query optimizer/index/engine quyết định plan; SQL projection giúp thể hiện ý định |
| **Document DB** | Projection có thể giới hạn field trả về; chi tiết truy cập vật lý tùy engine/index |
| **API upstream** | Nếu upstream chỉ hỗ trợ trả full object, downstream select không ngăn transfer thừa |
| **Message broker** | Message đã chứa full payload trước khi consumer chọn field; phải giảm tại producer/schema |
| **Object file** | Đọc cả file để trích một vùng có thể cần quyền với nội dung gốc; cân nhắc tiền xử lý an toàn |

**Đừng đồng nhất tối ưu I/O với chính sách riêng tư.** Một engine đọc ít byte hơn là lợi ích, nhưng nếu worker vẫn có quyền hỏi mọi cột thì cần hạn quyền; nếu reader buộc parse raw JSON, cần bảo vệ vùng parse hoặc thay data contract phía nguồn.

### 12.2. Định dạng cột không tự tạo quyền

Parquet có thể lưu email ở column chunk riêng, nhưng người có quyền đọc object gốc có thể vẫn lấy cột đó nếu không có cơ chế authorization ở catalog/engine hoặc vùng storage. Column pruning giảm xử lý cho **query này**, không ngăn một query khác truy xuất dữ liệu bị cấm.

### 12.3. Bản export không nên sao chép toàn tệp nguồn

Nếu mục tiêu là báo cáo 3 cột, không nên copy file CSV 80 cột vào kho chia sẻ rồi bảo bên nhận chỉ mở 3 cột đầu. Hãy tạo **artifact dẫn xuất mới** với schema tối thiểu, nhãn, purpose, người nhận và retention được quản lý.

## 13. Mô hình policy và công cụ kiểm soát cột

### 13.1. Quyết định dựa trên purpose, subject và action

Một số điều kiện:

- Actor/job có được xử lý dataset không?
- Row scope có bao gồm bản ghi đó không?
- Purpose yêu cầu những field nào?
- Field category và label có cấm xử lý ở môi trường/job này không?
- Cột chỉ được dùng tạm hay được truyền tới downstream?
- Cần approval hoặc masking/aggregation cho output không?

**Cấm output** và **cấm read/processing** là hai quyền khác nhau. Một service xác minh có thể được phép đọc giấy tờ trong vùng bảo vệ để trả `VERIFIED`, nhưng caller không được nhận bản scan hoặc metadata nội bộ.

### 13.2. Ma trận quyền minh họa

| Vai trò/job | Đọc để tính | Trả/sao chép ra ngoài | Điều kiện |
| --- | --- | --- | --- |
| Học viên xem tiến độ | Các field hồ sơ của chính mình cần cho màn hình | Chỉ DTO self-service | Xác thực, ownership |
| Giảng viên xem điểm | Kết quả lớp được phân công | Mã hiển thị, điểm, trạng thái | Course assignment và hành động |
| Job báo cáo tổng hợp | Khóa học, kỳ, trạng thái, khóa đếm duy nhất | Chỉ aggregate | Approved scope, kiểm tra nhóm nhỏ |
| Bộ phận xác minh | Tài liệu cần kiểm tra trong vùng chuyên trách | Trạng thái xác minh hoặc hồ sơ tối thiểu được duyệt | Purpose/recipient/retention |
| SRE debug | Mã lỗi, request ref, trạng thái xử lý | Event metadata an toàn | Ticket scope và audit |
| Nhà kiểm định bên ngoài | Theo hợp đồng dữ liệu cụ thể | Bản xuất được phê duyệt và giảm dữ liệu | Người nhận xác minh, kênh, hạn |

Không dùng role `ADMIN` như ngoại lệ mặc định để mọi job đọc toàn bộ cột. Job có quyền quá rộng có thể xử lý thừa dù kết quả cuối đã được giảm field.

### 13.3. Dynamic column selection phải là allowlist phía server

Một API cho phép chọn cột:

```text
POST /api/reports/query
{
  "purpose": "completion_summary",
  "requestedColumns": ["course_id", "completed_count", "email"]
}
```

Server cần kiểm tra purpose của caller và giao danh sách cột được yêu cầu với policy và schema contract. Không ghép tên cột trực tiếp từ request thành SQL; **query parameters không tham số hóa tên identifier SQL**, nên tên cột phải được chọn từ một registry/allowlist đáng tin, với mapping rõ đến biểu thức server đã kiểm soát.

### 13.4. Pseudocode chọn cột

```text
function planProcessing(actor, source, purpose, requestedAction):
    if not authorized(actor, source, requestedAction, purpose):
        return DENY

    contract = loadApprovedPurposeColumnContract(source, purpose)
    if contract missing or source.schemaVersion unsupported:
        return REQUIRE_REVIEW

    permitted = policy.allowedProcessingColumns(actor, source, purpose)
    dependencies = plan.requiredColumnsFor(
        contract.outputColumns,
        contract.filters,
        contract.joins,
        contract.aggregations,
        contract.qualityChecks,
        contract.rowAuthorization
    )

    if not dependencies subsetOf permitted:
        return DENY_OR_APPROVED_SPECIALIZED_WORKFLOW

    query = buildFromAllowlistedExpressions(
        rows=verifiedRowScope(actor, source),
        columns=dependencies,
        transformations=contract.transforms
    )

    outputContract = contract.authorizedOutputFor(
        actor, requestedAction
    )
    return EXECUTE_WITH_CHECKS(query, outputContract)
```

Đây là khung tư duy, không thể tự suy dependency của mọi UDF bằng vài dòng mã. Cần schema registry, plan analyzer, review và kiểm thử thực tế. Nếu không xác minh được cột bị truy cập gián tiếp, không mở quyền rộng theo mặc định.

## 14. Data quality và tính đúng của phép chọn cột

### 14.1. Giảm cột không được làm sai kết quả

Ví dụ một báo cáo hoàn thành khóa học phải quyết định:

- Người học hoàn thành theo bản ghi mới nhất hay bất kỳ lần nộp nào?
- Có bao nhiêu lần ghi lại do retry?
- Cần loại học viên bị hủy đăng ký không?
- Một người đăng ký nhiều khóa được tính thế nào?
- Status nào là `FINALIZED` và kết quả nào có hiệu lực?

Nếu bỏ `finalized` hoặc khóa khử trùng lặp để “giảm cột”, báo cáo có thể sai. Minimization đúng là **giữ đủ cột cho logic có căn cứ**, không cắt ngẫu nhiên.

### 14.2. Field kỹ thuật cũng cần xem xét

`tenant_id`, `term_id`, `record_version`, `event_time` và `source_system` có thể cần để đảm bảo integrity hoặc phân quyền. Chúng không nhất thiết phải xuất sang người nhận, nhưng có thể cần trong phép tính tin cậy.

| Cột | Khi có thể cần | Khi có thể bỏ |
| --- | --- | --- |
| `tenant_id` | Kiểm tra multi-tenant isolation | Sau khi đã phân vùng output được phép đúng mức |
| `event_time` | Chọn bản mới nhất hoặc gắn kỳ | Sau window/dedup nếu output dùng period đã được xác minh |
| `record_version` | Chọn trạng thái có hiệu lực | Sau khi xử lý version/lineage |
| `source_system` | Loại dữ liệu trùng, kiểm tra chất lượng | Sau khi đã đối chiếu nguồn |
| `learner_id` | COUNT DISTINCT hoặc khử trùng lặp | Trước khi xuất summary |

### 14.3. Bản tổng hợp có thể gây suy luận

Chỉ xuất `completed_count` theo lớp không bảo đảm an toàn khi lớp có một người. Cũng có thể ghép hai kỳ thống kê để suy ra sự thay đổi cá nhân. Cần **disclosure control** cho nhóm nhỏ, scope truy vấn và khả năng kết hợp báo cáo. Không chỉ dựa vào số lượng cột ít hơn.

## 15. Processing minimization với event và data products

### 15.1. Consumer chỉ cần một phần event

Một event `learner_updated` chứa toàn bộ hồ sơ có thể tới notification service, analytics, search, queue và DLQ dù mỗi consumer chỉ cần vài trường. Consumer-side `select` xảy ra **sau khi full payload đã phát tán**.

Nên thiết kế **event theo nhu cầu nghiệp vụ**:

```json
{
  "eventType": "assessment_finalized",
  "schemaVersion": 2,
  "assessmentRef": "A-718",
  "courseRef": "C-07",
  "outcome": "FINALIZED"
}
```

Một dịch vụ gửi thông báo có thể dùng reference gọi một API có quyền để gửi message, thay vì đưa email và toàn bộ profile vào mọi message.

### 15.2. Producer-side minimization

Khi event bus phải chuyển một payload, hãy giảm field tại producer và định nghĩa schema/owner rõ:

- Event type phục vụ mục đích nào?
- Consumer nào được phép nhận?
- Trường nào cần để consumer thực hiện hành động?
- Schema version mới có mang dữ liệu nhạy cảm ngoài hợp đồng không?
- Key, headers, metadata có chứa email, session ID hoặc token không?
- Retry, DLQ, archive và message logs giữ payload bao lâu?

Kết quả là giảm **phạm vi truyền dữ liệu**, không chỉ giảm field tại từng consumer.

### 15.3. Data products và feature pipelines

Một data product cho dashboard nên công bố schema đúng purpose, không tạo bảng “golden full profile” rồi cấp truy cập chung. Một pipeline ML chỉ nên sử dụng feature có mục đích, căn cứ và kiểm soát phù hợp; label hoặc target có thể là thuộc tính nhạy cảm và feature dẫn xuất có thể tái nhận diện.

Không mặc định cứ chuyển dữ liệu sang embedding/feature vector thì dữ liệu không còn riêng tư. Kiểm tra data lineage, nguồn, khả năng suy luận, nơi nhận và retention cho cả feature store và model inputs.

## 16. Quyền của worker, bảng tạm và các “điểm mù” trong xử lý

### 16.1. Chọn cột nhưng service account có quyền quá rộng

Giả sử job dùng service account có quyền `SELECT` trên tất cả bảng hồ sơ, nhưng code hiện tại chỉ truy vấn một số cột. Điều này **đã giảm lượng dữ liệu được dùng trong lần chạy hiện tại**, nhưng service account vẫn có khả năng đọc nhiều dữ liệu hơn nhu cầu nếu code bị sửa, truy vấn bị lạm dụng hoặc tài khoản bị chiếm.

Vì vậy, column selection nên đi với:

- Quyền đọc bảng/view/dataset đúng công việc.
- Column-level grants hoặc các view giảm cột, nếu hệ quản trị hỗ trợ phù hợp.
- Tenant/row-level policy ở nguồn hoặc một lớp enforcement tương đương.
- Truy cập theo thời hạn hoặc job identity được quản lý.
- Audit việc truy vấn source nhạy cảm và thay đổi quyền.

**Không coi allowlist trong code là hàng rào duy nhất** khi runtime identity vẫn được phép đọc mọi cột.

### 16.2. Bảng tạm cũng là dữ liệu thật

Các thao tác có thể sinh dữ liệu trung gian:

- `CREATE TEMP TABLE AS SELECT ...`.
- `cache()`, `persist()` hoặc checkpoint ở Spark.
- Shuffle spill trên disk của worker.
- Parquet/CSV tạm trong bucket.
- Snapshot pipeline, artifact phục vụ retry.
- Query result cache, notebook output, BI extract.
- Debug dump và crash/core dump.

Nếu bảng tạm chứa `learner_id`, nó vẫn có thể là dữ liệu cá nhân hoặc tham chiếu liên kết được. Nếu một phép tổng hợp đã kết thúc, không nên giữ bảng tạm gồm dữ liệu từng học viên lâu hơn mục đích.

### 16.3. Gắn ranh giới quyền theo từng stage

```mermaid
flowchart TD
    RAW[("Source: hồ sơ và kết quả<br/>có nhiều cột nhạy cảm")]
    SCOPE["Stage 1: authorized rows + required columns"]
    TEMP[("Stage 2: khóa tạm để dedup<br/>vùng xử lý hạn chế")]
    AGG["Stage 3: aggregate + quality check"]
    OUTPUT[("Stage 4: summary đã đánh giá nhãn")]
    SHARE["Stage 5: recipient-specific delivery"]
    RAW --> SCOPE --> TEMP --> AGG --> OUTPUT --> SHARE
    TEMP -.-> RET["Xóa/expire temp, spill, cache"]
    OUTPUT -.-> POLICY["Retention và quyền của output"]
```

Ranh giới quan trọng: không gửi dữ liệu tạm ở **Stage 2** sang một warehouse BI hoặc service phân phối chỉ cần output **Stage 4**. Phân tách worker thực hiện phép tính và worker giao kết quả khi giúp thu hẹp quyền.

### 16.4. Kết quả quét cột cần đối chiếu thực tế

Một SQL view có danh sách cột nhỏ không bảo đảm bảng tạm do ETL tạo cũng hẹp. Một DataFrame `select(...)` không chứng minh Spark spill không bao giờ chứa dữ liệu khác trước bước đó. Cần xác định **đường dữ liệu nào có thật trong runtime**, nhất là khi có retry, failure path và backup.

## 17. API, dashboard và export: cột đã xử lý phải phù hợp đích

### 17.1. Đừng để dashboard quyết định mọi column policy

Một dashboard chỉ hiển thị 3 cột, nhưng BI connector có thể truy cập bảng nguồn 50 cột và chức năng “Export underlying data” xuất toàn bộ. Giao diện hiển thị hẹp không đồng nghĩa pipeline xử lý hẹp.

Thiết kế nên:

1. Tạo data product/view phục vụ dashboard với schema tối thiểu.
2. Giới hạn quyền của connector theo purpose.
3. Không mở chức năng export raw data cho nhóm chỉ cần visualization.
4. Kiểm tra filters, drill-down, tooltips, autocomplete và cache.
5. Đánh giá label của output, nhóm nhỏ và đối tượng có thể suy ra.

### 17.2. REST/GraphQL không phải ranh giới phép tính

API có thể trả:

```json
{
  "courseId": "C-07",
  "period": "2026-Q4",
  "completedCount": 138
}
```

Đây là contract đầu ra tốt cho một use case thống kê, **nhưng vẫn phải xem dữ liệu backend đã đọc**. Nếu backend gọi `findAll()` để tải hàng nghìn entity có PII rồi tự đếm trong Java, processing minimization chưa đạt.

GraphQL selection set cho client chọn ít field cũng không tự giảm dữ liệu tại database nếu resolver overfetch hoặc DataLoader cache full entity. Query planner, service/repository projection và field resolver authorization cần được đánh giá riêng.

### 17.3. Export field selection khác quyền export

Giả sử một giảng viên được xem `score`, `submission_status` và mã học viên cho lớp mình. Điều này không tự cấp quyền `EXPORT_BULK` để xuất mọi lớp. Một export phải xét đồng thời:

- Row/course/tenant scope.
- Tập field/output schema.
- Hành động `READ_ONLINE` so với `EXPORT_SELECTED/BULK`.
- Mục đích và người nhận.
- Tính cần thiết của bản tải cục bộ.
- Nhãn của artifact, link, TTL, audit và khả năng xử lý bản sao.

Nên áp **schema validation sau serialization** để phát hiện trường bị công cụ xuất thêm, như sheet ẩn trong XLSX, metadata của PDF hoặc nested data trong JSON.

### 17.4. Nguyên tắc “đừng xuất cả nguồn rồi bảo bên nhận tự lọc”

Gửi file CSV gồm email, phone và điểm cho đối tác rồi hướng dẫn “chỉ dùng cột `course_id`” không phải minimization. Tạo bản output chỉ chứa các trường được phép **trước khi dữ liệu rời vùng tin cậy**.

## 18. Logs, traces, SQL diagnostics và dữ liệu bị nhân bản

### 18.1. Mã xử lý đúng nhưng log sai

Một query chỉ chọn `course_id`, `learner_id` để aggregate, nhưng middleware ghi toàn bộ request hoặc dump rows lúc lỗi. Khi đó các giá trị dùng tạm vẫn đi vào hệ thống log, thường có quyền, retention và vendor khác nguồn.

Không làm:

```java
// Không làm với kết quả chứa dữ liệu cá nhân hoặc định danh có thể liên kết.
log.debug("records={} request={}", rawAssessmentRows, requestDto);
```

Gợi ý tốt hơn:

```java
log.info(
    "event=completion_job_finished reportType={} termRef={} rowCount={} outcome={}",
    "course_completion",
    safeTermRef,
    outputRowCount,
    "SUCCESS"
);
```

`safeTermRef` phải là tham chiếu đã kiểm tra và không chứa thông tin nhạy cảm. Log vẫn cần classification, quyền và retention theo mục đích.

### 18.2. Bind parameters và query plans

SQL diagnostics có thể ghi:

- Raw SQL kèm giá trị tham số nhạy cảm.
- Values trong filter như email, account ID, số giấy tờ.
- Query samples hoặc input rows.
- Lỗi parse/serialization chứa document.

Không bật `show SQL parameters` hoặc trace full bind values ở production theo mặc định. Có thể theo dõi query template, duration, số hàng, bytes scanned, schema/column names và mã lỗi an toàn. Tên cột nhạy cảm cũng có thể là metadata cần quản trị nếu cho biết thuộc tính bí mật tồn tại.

### 18.3. Correlation đúng mục đích

Trong một số tình huống điều tra, cần gắn job ID, trace ID hoặc request ID để truy vết. Những mã này **không phải credential**, cũng không nên chứa email hoặc số hồ sơ trong chính chuỗi. Quyền truy cập vào log liên kết từ các mã đó vẫn cần quản trị, vì chúng có thể dẫn tới thông tin cá nhân trong hệ thống khác.

### 18.4. Telemetry minimization của job

Một event job có thể là:

```json
{
  "eventType": "report_job_completed",
  "jobRef": "JOB-018",
  "sourceSchemaRef": "assessment-results-v4",
  "purposeRef": "compute_course_completion_counts",
  "selectedColumnCount": 5,
  "outputColumnCount": 3,
  "outputRows": 12,
  "result": "SUCCESS"
}
```

Ngay cả số lượng output và ID có thể tiết lộ thông tin trong ngữ cảnh nhóm nhỏ; cần xem quyền người nhận telemetry. Không phải lúc nào audit chỉ đếm cột cũng đủ cho điều tra: security audit có thể cần actor, action, source và thời điểm, nhưng **không cần sao chép mọi giá trị cột**.

## 19. Data lineage ở cấp cột và kiểm soát phép biến đổi

### 19.1. Ghi quan hệ nguồn – cột phụ thuộc – output

Một output `completed_count` có thể phụ thuộc:

```text
assessment_results.course_id  ──────────────┐
assessment_results.term_id    ── filter ────┤
assessment_results.completed  ── filter ────┤
assessment_results.finalized  ── filter ────┤
assessment_results.learner_id ── distinct ──┤
                                            v
                              course_completion_summary
                              course_id, period, completed_count
```

Không phải mọi cột phụ thuộc đều **xuất hiện trực tiếp** trong công thức trả giá trị, nhưng nó có thể quyết định tập hàng đóng góp vào output. Lineage chỉ ghi `completed_count <- learner_id` mà bỏ `completed`, `term_id` và `finalized` sẽ thiếu thông tin khi đánh giá ảnh hưởng.

### 19.2. Metadata nên ghi

```yaml
column_lineage:
  job_id: JOB-018
  purpose_id: compute_course_completion_counts
  source_ref: assessment-results-v4
  output_ref: course-completion-summary-v2
  dependencies:
    - source_column: assessment_results.course_id
      role: group_key
    - source_column: assessment_results.learner_id
      role: distinct_key
    - source_column: assessment_results.term_id
      role: filter
    - source_column: assessment_results.completed
      role: filter
    - source_column: assessment_results.finalized
      role: filter
  output_columns:
    - course_id
    - period
    - completed_count
  transformations:
    - authorized_filter
    - distinct_aggregation
  source_label: CONFIDENTIAL
  output_label: REVIEW_REQUIRED
  owner: learning-analytics
  policy_ref: course-completion-aggregation-v1
```

Đây là schema định hướng. Không lưu giá trị thật của cột nhạy cảm trong metadata lineage; cần kiểm soát quyền vì chính metadata có thể tiết lộ cấu trúc dữ liệu và đường đi.

### 19.3. Nhãn không đơn giản bằng “max mọi nguồn” trong mọi trường hợp

Với bản copy nguyên trạng, nghĩa vụ bảo vệ nguồn cần tiếp tục có hiệu lực. Với output tổng hợp đã được kiểm chứng, có thể đề xuất nhãn khác, **nhưng phải dựa trên nội dung dẫn xuất, khả năng suy luận, người nhận và chính sách**. Không tự đánh dấu `PUBLIC` chỉ vì output không có `learner_id`.

### 19.4. Thay đổi cột làm thay đổi lineage và policy

Nếu developer thêm `email` vào query “để debug”, đó là thay đổi data flow, dù output cuối vẫn giữ nguyên. Review cần kiểm tra:

- Ai/cái gì sẽ được phép đọc email?
- Email có đi qua cache, UDF, serialize, log hoặc temporary artifact không?
- Có phương án ít dữ liệu hơn để debug không?
- Cần cập nhật privacy/security impact assessment hay hợp đồng với vendor không?
- Các test nào phải đổi?

Không coi “không thay đổi API response” là dấu hiệu thay đổi vô hại.

## 20. Retention và xóa của intermediate và bản dẫn xuất

### 20.1. Những nơi phải tính tới

| Nơi tồn tại | Có thể chứa gì? | Cần kiểm tra |
| --- | --- | --- |
| Database source | Toàn bộ cột nghiệp vụ | Quyền theo bảng/cột/record, retention nguồn |
| Engine memory | Các cột đã đọc, keys xử lý | Quyền workload, crash dump và cách cô lập |
| Temp/spill files | Dữ liệu trung gian, có thể có ID | Mã hóa, quyền, thời hạn dọn dẹp |
| Spark/ETL cache | DataFrame schema rộng | Cache sau projection, TTL, giải phóng |
| Data lake stage | Partition, Parquet/CSV tạm | Label, ACL, lifecycle |
| Job logs/traces | Query text, field names, input values nếu log sai | Sanitize, retention, export controls |
| Analytics output | Các cột dẫn xuất đã được duyệt | Nhãn và disclosure control |
| Backup/snapshot | Bản sao cả nguồn và artifact | Restore/reconcile, xóa theo policy |
| Test/dev clone | Có thể là bản sao production | Dùng synthetic, scope/hạn riêng nếu buộc dùng thật |
| Partner export | Bản đã gửi tới bên nhận | Hợp đồng, purpose, hạn và xử lý hậu kỳ |

### 20.2. Column selection giúp giảm khó khăn xóa

Nếu pipeline **chưa bao giờ** tạo bản sao cột `identity_document_ref` tại lake, sẽ không phải tìm/xóa bản sao đó khi xử lý vòng đời. Nhưng các cột đã được dùng tạm (như `learner_id`) vẫn cần quy trình dọn file tạm, log và bản copy nếu có.

### 20.3. Hết hạn của source và output có thể khác

Bản tổng hợp theo quý có thể giữ trong thời gian khác so với bảng điểm từng người. Không suy ra retention của output chỉ từ nhãn nguồn, cũng không coi output ít cột là có thể giữ mãi. Cần purpose, mốc kết thúc, căn cứ và trách nhiệm review.

### 20.4. Khi có yêu cầu xóa hợp lệ

1. Xác định đối tượng nguồn, field và version liên quan.
2. Sử dụng column lineage tìm output/artifact phụ thuộc.
3. Đánh giá liệu output còn liên kết cá nhân, có chứa dữ liệu nhạy cảm hoặc là aggregate đủ xa để xử lý theo chính sách khác.
4. Kiểm tra cache, temp, index, export, backup và đối tác.
5. Xử lý các bản trong phạm vi kiểm soát, theo nghĩa vụ/ngoại lệ hiện hành.
6. Kiểm chứng kết quả và ghi rõ những nơi còn hạn xử lý hoặc chưa thể xác minh.

Không khẳng định “xóa mọi dấu vết” chỉ vì câu `DELETE` đã thành công ở bảng nguồn; cũng không tự xóa dữ liệu audit có nghĩa vụ giữ mà chưa đánh giá.

## 21. Case study đầy đủ: báo cáo hoàn thành và điểm trung bình theo khóa

### 21.1. Yêu cầu nghiệp vụ

Ban học vụ cần dashboard nội bộ gồm:

- `course_id`.
- `period`.
- `completed_learner_count`.
- `average_final_score`.

Một nhà kiểm định bên ngoài chỉ cần `course_id`, `period` và `completed_learner_count` theo phạm vi đã phê duyệt. Không có nhu cầu nhận danh sách học viên, email, điện thoại, hồ sơ xác minh hoặc ghi chú hỗ trợ.

### 21.2. Inventory nguồn

| Nguồn | Cột | Phân loại và nhu cầu |
| --- | --- | --- |
| `learner_profiles` | `learner_id`, `email`, `phone`, `birth_date`, `identity_document_ref` | PII và tài liệu cần bảo vệ; không cần cho phép tính |
| `assessment_results` | `tenant_id`, `course_id`, `learner_id`, `term_id`, `score`, `completed`, `finalized`, `attempt_id` | Cần một số cột để lọc/đếm/điểm |
| `courses` | `course_id`, `course_title`, `course_category` | Có thể cần nếu dashboard phải phân nhóm thêm |
| `support_tickets` | `ticket_id`, `learner_id`, `notes` | Không liên quan purpose báo cáo này |

Giảm số **nguồn được chạm tới** có thể quan trọng hơn tối ưu phần `SELECT` của một join không cần.

### 21.3. Anti-pattern ban đầu

```sql
-- Truy vấn minh họa không nên dùng làm báo cáo cuối.
SELECT *
FROM learner_profiles AS l
JOIN assessment_results AS r
  ON l.learner_id = r.learner_id
JOIN support_tickets AS t
  ON t.learner_id = l.learner_id;
```

Truy vấn này không chỉ xử lý PII và free text không cần, mà còn có thể **nhân số hàng** do một học viên có nhiều ticket và nhiều lần nộp. Việc sau đó gom `COUNT(*)` sẽ tạo báo cáo sai.

### 21.4. Thiết kế chọn cột và chuẩn hóa một lần chấm

Nếu bảng `assessment_results` lưu nhiều attempt, cần định nghĩa attempt nào được xem là kết quả cuối. Ví dụ có cờ `is_effective_result` do quy trình chấm đã bảo đảm một hàng/khóa/kỳ/học viên. Một phép tính chỉ cần source kết quả đã được chuẩn hóa:

```sql
WITH effective_results AS (
    SELECT r.course_id,
           r.learner_id,
           r.score,
           r.completed
    FROM assessment_results AS r
    WHERE r.tenant_id = :verified_tenant_id
      AND r.term_id = :approved_term_id
      AND r.course_id IN (:authorized_course_ids)
      AND r.finalized = TRUE
      AND r.is_effective_result = TRUE
)
SELECT course_id,
       COUNT(DISTINCT CASE
           WHEN completed = TRUE THEN learner_id
       END) AS completed_learner_count,
       AVG(score) AS average_final_score
FROM effective_results
GROUP BY course_id;
```

**Giả định được tuyên bố rõ:** `is_effective_result` đã được kiểm chứng chỉ chọn kết quả có hiệu lực; `score` chỉ có ở bản ghi đã chấm và tính trung bình theo định nghĩa đã duyệt; `AVG(score)` bỏ qua `NULL` theo SQL, điều này có thể phù hợp hoặc không tùy quy định nghiệp vụ. Nếu không có cờ/khóa như vậy, phải thiết kế phép chọn phiên bản phù hợp thay vì tự thêm một điều kiện không tồn tại.

### 21.5. Kiểm tra trường phụ thuộc

| Thành phần truy vấn | Cột được dùng | Có ở output? |
| --- | --- | --- |
| Quyền tenant/course | `tenant_id`, `course_id` | Chỉ course ID |
| Kỳ báo cáo | `term_id` | Period có thể lấy từ tham số đã duyệt |
| Chọn kết quả có hiệu lực | `finalized`, `is_effective_result` | Không |
| Đếm người hoàn thành | `completed`, `learner_id` | Chỉ số đếm |
| Tính trung bình | `score` | Chỉ giá trị trung bình |

Không có `email`, `phone`, `identity_document_ref` hay `support_notes` trong dependency của use case này.

### 21.6. Tách output nội bộ và output bên ngoài

Dashboard nội bộ có thể dùng:

```json
{
  "courseId": "C-07",
  "period": "2026-Q4",
  "completedLearnerCount": 138,
  "averageFinalScore": 87.6
}
```

Nhà kiểm định chỉ cần:

```json
{
  "courseId": "C-07",
  "period": "2026-Q4",
  "completedLearnerCount": 138
}
```

Các giá trị là **số liệu giả lập**. Không dùng chung một file “full report” rồi bảo bên nhận chỉ xem ba cột đầu. Mỗi output có schema, quyền, người nhận, purpose, label và retention riêng.

### 21.7. Đường dữ liệu đã giảm

```mermaid
flowchart LR
    R[("assessment_results: nhiều cột")]
    S["Approved scope + filter + selected dependencies"]
    A["Aggregate distinct learners / score"]
    C["Validate counts, small groups, labels"]
    I[("Internal summary")]
    E[("External summary: chỉ 3 cột")]
    G["Authorized delivery"]
    R --> S --> A --> C
    C --> I
    C --> E --> G
```

Pipeline không join `learner_profiles` và `support_tickets`; `learner_id` được dùng trong vùng tính toán nhưng không đi tới bản xuất. Nếu dashboard thêm drill-down theo cá nhân, đó là **use case mới cần contract và quyền riêng**.

### 21.8. Những điều còn phải làm ngoài query

1. Phê duyệt phạm vi khóa và kỳ.
2. Review semantic của “hoàn thành” và điểm trung bình.
3. Kiểm tra source labels, owner và cột phụ thuộc.
4. Quan sát execution plan để xem column pruning.
5. Kiểm tra các bảng tạm/cache, log và kết quả ETL thực.
6. Đánh giá nhóm nhỏ và khả năng suy luận trong output.
7. Áp quyền cho dashboard và bản xuất đối tác.
8. Gắn label/lineage/retention cho hai artifact đầu ra.
9. Test sửa schema, quyền và ngữ cảnh job.

### 21.9. Những lỗi dễ gặp khi triển khai

- Nhầm `COUNT(*)` với số người duy nhất dù có nhiều attempt.
- Chỉ chọn `course_id` và `score` mà quên kiểm tra trạng thái cuối cùng.
- Tạo full user entity trong bộ nhớ chỉ để truy cập `learner_id`.
- Join bảng hồ sơ để lấy `email` dù không dùng.
- Sau khi aggregate lại ghi intermediate chứa learner ID ra warehouse rộng.
- Chưa lọc tenant trước khi chạy job.
- Cho dashboard export raw rows dù giao diện chỉ thấy biểu đồ.
- Hạ label bản tổng hợp thành PUBLIC khi có nhóm chỉ một người.
- Giữ file tạm lâu hoặc phục hồi từ backup với quyền cũ.

## 22. Khi hệ thống không thể pushdown column selection

### 22.1. Dữ liệu JSON có cấu trúc rộng

Một upstream API chỉ trả `full_learner_record` không hỗ trợ `fields` hoặc view giảm cột. Dù consumer chỉ giữ ba trường sau parse, **toàn payload đã đi qua mạng và bộ nhớ ở consumer**.

Các hướng xử lý:

1. Đề xuất upstream phát triển endpoint/DTO theo purpose.
2. Đặt một service trung gian **được ủy quyền** làm phép giảm dữ liệu gần nguồn hơn; kiểm tra chi phí/rủi ro của service trung gian.
3. Nếu không thay upstream được, quản trị consumer như vùng xử lý dữ liệu nguồn đầy đủ: quyền, log, cache, egress, retention và review.
4. Ghi rõ giới hạn trong data map/risks, không báo cáo sai rằng physical minimization đã hoàn thành.

### 22.2. Dữ liệu batch bắt buộc phải đọc full file

Một số định dạng file yêu cầu quét/parse nguyên nội dung để lấy một trường. Có thể:

- Chuyển sang định dạng có projection tốt khi phù hợp.
- Tách data products theo purpose ngay tại bước tạo.
- Phân vùng dữ liệu và bảo vệ vùng xử lý/temporary storage.
- Loại các cột thừa ngay sau parse; không đưa chúng ra sink.
- Giảm số file/partition/bản ghi được truy cập và mức logging.

**Chọn cột ít ở output vẫn hữu ích** dù physical read không thể tránh hoàn toàn, nhưng cần mô tả chính xác rủi ro còn lại.

### 22.3. Tối thiểu hóa nhưng vẫn phải an toàn khi lỗi

Khi schema bị đổi hoặc connector không hỗ trợ projection, ứng dụng không nên âm thầm quay về `SELECT *` như fallback. Có thể fail, yêu cầu review hoặc chuyển sang đường xử lý có kiểm soát hơn. Cần tránh job “tự phục hồi” bằng cách đọc mọi field rồi lọc sau trong vùng có quyền quá rộng.

## 23. Testing: chứng minh query và pipeline thực sự chọn đúng cột

### 23.1. Test hợp đồng cột

| Test | Mục đích | Kết quả kỳ vọng |
| --- | --- | --- |
| SQL/DAO trả về DTO tối thiểu | Ngăn overfetch | Không có email, phone, secret, notes |
| Job với purpose thống kê | Kiểm soát dependency | Chỉ cột group/filter/dedup/score cần |
| Source thêm field `sensitiveComment` | Chống schema drift | Field mới không tự vào job/output |
| Đổi course/tenant ID | Row-level authorization | Không xử lý/đưa dữ liệu tenant khác ra output |
| User tự chọn `email` qua request | Dynamic field allowlist | Reject/omit theo contract, không ghép SQL thô |
| CTE/Join có bảng hồ sơ thừa | Phát hiện nguồn không cần | Query hoặc plan không join bảng đó |
| Đọc Parquet theo phép chiếu | Projection pushdown | Scan node chỉ yêu cầu cột phù hợp, khi connector hỗ trợ |
| CSV/JSON input rộng | Nhận diện giới hạn | Báo cáo rằng parse có thể chạm raw payload; bảo vệ vùng đọc |
| Cache DataFrame trước projection | Kiểm soát intermediate | Không materialize dữ liệu thừa ngoài policy |
| Spark spill/checkpoint | Bảo vệ scratch | Temp ACL, encryption/retention và dọn dẹp phù hợp |
| Truy vấn aggregate nhóm nhỏ | Disclosure/inference | Review/suppress theo policy trước phát hành |
| Nested field mới trong JSON | Kiểm soát serializer | Output vẫn theo allowlist |
| Query lỗi có raw parameter | Telemetry minimization | Log chỉ mã lỗi/template, không lộ giá trị |
| Export CSV/XLSX | Kiểm tra artifact | Chỉ cột được phép, không hidden sheets/metadata dư |
| Worker job async bị đổi quyền | Revalidation | Job bị chặn/review khi cần |
| Backup restore artifact cũ | Vòng đời và quyền | Không tái phát hành dữ liệu đã thu hồi |
| Dữ liệu test | Tránh bản sao không cần | Dùng synthetic fixtures, không import full production |

### 23.2. Negative assertions với dữ liệu canary

Tạo dữ liệu giả lập có field canary:

```json
{
  "learner_id": "L-101",
  "course_id": "C-07",
  "completed": true,
  "email": "canary-do-not-export@example.test",
  "identity_document_ref": "CANARY-ID-DO-NOT-PROPAGATE",
  "support_notes": "CANARY-PRIVATE-NOTE"
}
```

Kiểm thử end-to-end khẳng định các chuỗi canary **không xuất hiện** trong:

- Output API/report.
- File tạm do job tạo nếu purpose không cần.
- Event/queue/DLQ mới.
- Logs/traces/debug dumps.
- BI export, preview, search index.
- Artifact cho bên ngoài và bản ghi của telemetry backend thử nghiệm.

Một kiểm thử không thấy canary trong response **không đủ** để khẳng định canary chưa từng được đọc bởi source engine. Kết hợp kiểm tra query/plan, flow và instrumentation.

### 23.3. Positive assertions: giữ đúng kết quả

Tránh tối thiểu hóa phá chức năng:

- Giảng viên vẫn thấy đúng điểm của khóa được phân công.
- Báo cáo vẫn đếm đúng người duy nhất, không đếm attempt trùng.
- Kỳ báo cáo, điều kiện `finalized`, tenant scope vẫn có hiệu lực.
- Công cụ phân tích vẫn tính được chỉ số chất lượng dữ liệu đã phê duyệt.
- Security audit vẫn xác định actor/action/outcome đủ điều tra.
- Nhóm nhỏ được xử lý theo quy tắc tiết lộ đã phê duyệt.

**Negative test + positive test + kiểm tra plan/runtime** là bộ ba cần thiết: không rò dữ liệu, không làm sai nghiệp vụ, và dữ liệu trung gian thực sự được giảm.

### 23.4. CI guardrails

Một số kiểm soát khả thi:

1. Lint hoặc review `SELECT *` trong các truy vấn liên quan dữ liệu nhạy cảm; không chặn `COUNT(*)` một cách sai.
2. Contract test kiểm tra danh sách cột output và cột dependency so với registry.
3. Test DTO không serialize entity hoặc nested field ngoài allowlist.
4. Đối chiếu query plan/snapshot phù hợp đối với các job quan trọng, chú ý plan thay đổi theo DB version/data distribution.
5. Test schema evolution khi thêm field nhạy cảm.
6. Kiểm tra SQL parameter logging/HTTP body logging trong môi trường thử có canary.
7. Review thay đổi quyền và danh sách service account.
8. Cảnh báo khi output schema chứa trường mới hoặc job đọc thêm dataset ngoài inventory.

Các guardrail cần có owner xử lý ngoại lệ; không phải cứ một plan có thêm cột là luôn vi phạm, vì cột phục vụ filter/authorization có thể là cần thiết.

## 24. Theo dõi hiệu quả và chất lượng xử lý

### 24.1. Metrics gợi ý

| Chỉ số | Ý nghĩa | Hạn chế |
| --- | --- | --- |
| Số cột nguồn được yêu cầu bởi job | Mức độ chọn cột | Không đủ để biết cột có nhạy cảm không |
| Tỷ lệ cột được phép thực sự dùng | Phát hiện cột thừa | Contract cần cập nhật khi purpose đổi |
| Bytes scanned/bytes transferred | Tác động I/O và egress | Tùy storage/format/compression |
| Dung lượng temp/cache trung gian | Nguy cơ bản sao và chi phí | Ít byte không chứng minh không có secret |
| Số dataset tham gia pipeline | Bề mặt truy cập nguồn | Một dataset cũng có thể rất nhạy cảm |
| Cột có category nhạy cảm ở intermediate | Chất lượng minimization | Cần quan sát hoặc audit thực tế |
| Số thay đổi schema chưa review | Rủi ro drift | Phải kiểm tra mapping/serializer |
| Số truy vấn `SELECT *` trong vùng nhạy cảm | Anti-pattern cần review | Một số truy vấn vận hành hợp lệ có scope khác |
| Tỷ lệ job có lineage/owner/purpose | Khả năng truy vết | Metadata tồn tại không bảo đảm thực thi |
| Output rows/groups đã được disclosure-review | Rủi ro suy luận | Review phải kiểm chứng chất lượng |
| Tỷ lệ artifact hết hạn được xử lý | Lifecycle | Cần tính backup/exports liên quan |

### 24.2. Không tối ưu sai mục tiêu

Một mục tiêu “giảm 50% số cột” có thể khiến developer bỏ `tenant_id` hoặc `finalized`, làm query mất quyền hoặc đếm sai. Một query chỉ đọc một cột `authentication_secret` vẫn cực kỳ nhạy cảm. Cần đo:

1. **Sự cần thiết** của từng cột.
2. **Mức nhạy cảm** và môi trường nơi cột được xử lý.
3. **Độ đúng** của phép tính.
4. **Hiệu quả** I/O/memory và khả năng giới hạn bản sao.
5. **Mức thực thi** policy, retention và quyền truy cập.

### 24.3. Review khi source và job thay đổi

Các trigger nên có:

- Thêm/sửa/xóa cột ở bảng hoặc schema event.
- Đổi định nghĩa metric, điều kiện lọc hoặc khóa khử trùng lặp.
- Đổi người nhận, purpose hoặc phạm vi hợp đồng.
- Chuyển từ SQL DB sang data lake, format hoặc connector khác.
- Thêm JOIN/UDF, debug logging, cache/checkpoint hoặc export.
- Cập nhật engine/optimizer làm physical plan đổi.
- Phát hiện label hoặc data category mới.
- Có yêu cầu xóa/đổi retention hoặc sự cố dữ liệu.

## 25. Ứng phó khi pipeline đã xử lý cột thừa

### 25.1. Tình huống: PII lọt vào data lake tạm

Một ETL job đọc `SELECT *` từ `learner_profiles` và `assessment_results`, lưu bảng wide vào data lake; sau đó chỉ dùng các cột điểm để tính thống kê. Một BI role có thể đọc bảng tạm.

Quy trình xử lý:

1. **Contain:** giới hạn quyền đọc bảng wide và dừng phát sinh thêm dữ liệu không cần.
2. **Identify:** xác định job/version, bảng nguồn, cột nhạy cảm, bucket/partition, người và service có quyền.
3. **Trace:** kiểm tra data lineage, log, export, cache, query history, snapshots, backup và các job downstream.
4. **Assess:** tách khả năng truy cập khỏi lượt truy cập đã quan sát; đánh giá hậu quả và nghĩa vụ áp dụng.
5. **Correct:** thay SELECT *, loại JOIN không cần, định nghĩa projection tại source, dùng view/role quyền hẹp.
6. **Remediate copies:** xử lý bảng tạm, file, index và bản sao có thể xác định theo policy.
7. **Verify:** chạy lại với canary, query plan, ACL, output schema và kiểm thử access.
8. **Prevent:** thêm contract/CI guardrail và review khi schema thay đổi.

Không kết luận “không có sự cố vì dashboard không hiển thị email”; điều cần đánh giá là **dữ liệu đã được xử lý và ai có thể tiếp cận**.

### 25.2. Tình huống: query chỉ 2 cột nhưng vẫn lộ qua UDF

Một UDF nhận toàn object chứa dữ liệu cá nhân rồi trả hai giá trị đã tính. Khi lỗi, UDF serialize input vào exception message. Dù output schema hẹp, log có raw object.

Biện pháp:

- Thay tham số UDF bằng các thuộc tính tối thiểu, không full record.
- Không đưa dữ liệu nguồn vào error text.
- Kiểm tra field/schema của UDF input và nơi lưu stdout/stderr.
- Giới hạn temp/cache/quyền của worker.
- Rà soát log đã phát sinh và sửa regression tests.

### 25.3. Tình huống: nâng nhãn sau khi phát hành báo cáo

Một số nguồn được gắn lại `RESTRICTED` sau khi phát hiện có dữ liệu nhạy cảm hoặc điều kiện hợp đồng mới. Không tự kết luận mọi bản tổng hợp phải xóa ngay; phải xem **output thực tế**, lineage, khả năng suy luận, người nhận và nghĩa vụ. Có thể cần tạm hạn chế phân phối trong khi đánh giá lại, thu hồi link không còn phù hợp và xử lý bản sao theo phạm vi có thể kiểm soát.

## 26. Bài tập vận dụng

Một nhóm phát triển có hệ thống báo cáo cho nền tảng học tập. Nguồn `assessment_results` gồm 28 cột: `tenant_id`, `course_id`, `learner_id`, `term_id`, `score`, `completed`, `finalized`, `attempt_id`, `event_time`, `email`, `phone`, `identity_document_ref`, `support_notes` và các trường khác. Nhà kiểm định chỉ cần số người hoàn thành theo khóa/kỳ. Nhóm ETL hiện đọc Parquet vào Spark, dùng `select("*")`, join hồ sơ học viên, cache, tính count và xuất CSV.

### 26.1. Yêu cầu thực hành

1. Viết mục đích cụ thể và định nghĩa `completed_learner_count`, gồm cách xử lý nhiều attempt của một người.
2. Lập bảng **output columns**, **dependency columns**, **authorized columns** và những cột không được mang sang job.
3. Phân loại các field `learner_id`, `email`, `score`, `identity_document_ref` và `support_notes` theo taxonomy minh họa.
4. Viết SQL projection để đếm học viên hoàn thành theo khóa, lọc tenant/kỳ/course đúng quyền.
5. Giải thích vì sao query cần đọc một số cột trong `WHERE` dù chúng không xuất hiện ở `SELECT`.
6. Xác định có cần join `learner_profiles` hay không; nếu cần, nêu đúng cột và lý do.
7. Viết luồng Spark DataFrame dùng `select` theo scope, aggregate và kiểm tra plan.
8. So sánh tác động khi nguồn là Parquet với khi nguồn là CSV/JSON về **physical column pruning**.
9. Giải thích vì sao `COUNT(*)` không có cùng ngữ nghĩa với `SELECT *`.
10. Thiết kế hạn quyền service account để job không được phép đọc `authentication_secret`.
11. Nêu cách kiểm tra intermediate/cached DataFrame và spill không giữ PII ngoài purpose.
12. Đề xuất output schema khác nhau cho dashboard nội bộ và đối tác ngoài.
13. Đánh giá rủi ro tái nhận diện của nhóm chỉ có một học viên.
14. Thiết kế test canary chứng minh email và giấy tờ không đi vào output/log/cache ngoài phạm vi.
15. Xây column lineage bao gồm cả cột dùng ở filter, join và dedup.
16. Đề xuất lifecycle cho artifact, temp files, retry, log và backup của job.
17. Mô tả quy trình khi phát hiện một tháng qua job đã lưu full user profile ở data lake tạm.
18. Đưa ra ba KPI phản ánh cả **quyền riêng tư, tính đúng và hiệu năng**.
19. Xác định hai trường hợp cắt bớt cột có thể làm kết quả sai hoặc mất kiểm soát quyền.
20. Đề xuất quy trình review khi bảng nguồn thêm trường `private_assessment_note`.

### 26.2. Gợi ý đối chiếu

Một giải pháp tốt có thể:

- Không join bảng hồ sơ nếu không cần.
- Lọc tenant/course/kỳ theo quyền đáng tin.
- Chỉ đọc cột dùng ở phép lọc, khóa distinct và chỉ số.
- Chỉ cho `learner_id` tồn tại trong vùng tính toán được phê duyệt, không đưa vào bản báo cáo ngoài.
- Kiểm tra plan cho Parquet nhưng không tuyên bố CSV/JSON không đọc các byte thừa nếu reader phải parse.
- Đánh giá output nhóm nhỏ, role của recipient và thời hạn lưu.
- Kiểm tra bản sao/cache/log/backup thay vì chỉ nhìn CSV cuối.

Hai ví dụ **cắt sai cột**: bỏ `tenant_id` khỏi kiểm soát scope có thể khiến job đọc chéo tenant; bỏ `learner_id` khi phải đếm người duy nhất có thể dẫn tới đếm số attempt thay vì số học viên. Nếu quyền tenant được thực thi bằng một cơ chế tương đương đáng tin thì thiết kế có thể khác; điều quan trọng là bảo toàn kiểm soát và ngữ nghĩa.

## 27. Checklist triển khai Column selection

- [ ] Đã xác định owner, purpose và phạm vi của từng job/query.
- [ ] Có inventory nguồn, cột, category/label, source schema version và bên nhận.
- [ ] Đã phân biệt cột output, cột phụ thuộc, cột được phép và cột thực đọc.
- [ ] Đã đánh giá `WHERE`, `JOIN`, `GROUP BY`, window, dedup, UDF và row authorization.
- [ ] Không dùng `SELECT *` cho job nhạy cảm chỉ để “tiện phát triển”.
- [ ] Không join dataset khác nếu mục tiêu không đòi hỏi.
- [ ] Dùng projection hoặc aggregate tại nguồn khi phù hợp.
- [ ] Có kiểm tra query plan/scan columns/bytes read đối với engine hỗ trợ.
- [ ] Không mặc định mọi định dạng/connector đều hỗ trợ projection pushdown.
- [ ] Có row/tenant/course scope tính từ quyền đáng tin.
- [ ] Service account có quyền tối thiểu với source/columns theo khả năng hệ thống.
- [ ] Có purpose–column contract và default deny cho field/schema mới.
- [ ] Dynamic column selection được kiểm tra bằng allowlist phía server.
- [ ] DTO/serializer/GraphQL/event không làm phát tán field thừa ra downstream.
- [ ] Không dùng masking khi có thể **không truy cập cột** ngay từ đầu.
- [ ] Các cột tạm dùng cho distinct/join không được giữ lâu hơn mục đích.
- [ ] Đã kiểm tra temp table, DataFrame cache, spill, checkpoint và job retry.
- [ ] UDF không nhận full record hoặc serialize dữ liệu nhạy cảm khi lỗi ngoài nhu cầu.
- [ ] SQL parameter logging, trace, metrics và job log không ghi input thừa.
- [ ] Output được gắn nhãn dựa trên nội dung, purpose, người nhận và rủi ro suy luận.
- [ ] BI/dashboard/export không để người xem tổng hợp tải raw data ngoài quyền.
- [ ] Có column lineage cho output và cột phụ thuộc vào filter/join.
- [ ] Đã xác định retention/xóa cho source, intermediate, artifact, log, backup và test.
- [ ] Có negative tests chống lộ field và positive tests bảo đảm kết quả đúng.
- [ ] Có regression test khi schema, query, engine, connector hoặc policy thay đổi.
- [ ] Có quy trình xử lý khi PII đã được sao chép quá mức sang data lake hoặc log.

## 28. Ghi nhớ

**Column selection là giảm dữ liệu ngay trong phép xử lý, không chỉ xóa cột ở kết quả cuối.** Cần hiểu cả những cột phụ thuộc được dùng để lọc, join, khử trùng lặp, tính toán và kiểm tra quyền. Một query trả hai cột có thể vẫn đọc nhiều cột; một pipeline chọn ít cột có thể vẫn có service account quá rộng hoặc bản sao tạm chứa PII. Vì vậy phải đồng thời xem **logic truy vấn, runtime thực tế, policy và data lineage**.

Trong `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, quy trình thực hành là **định nghĩa purpose → kiểm kê, gắn nhãn và xác minh nguồn → liệt kê output/dependency columns → giảm source và phép join → push projection/filter khi có thể → bảo vệ các intermediate → đánh giá nhãn output và nhóm nhỏ → giới hạn người nhận, export, retention/xóa → kiểm thử và giám sát**.

Một thiết kế tốt không đơn giản có ít cột nhất; nó có **đúng các cột cần để hoàn thành chức năng hợp lệ, không làm sai kết quả, không cấp quyền rộng hơn và không phát tán giá trị thừa**.

**Tài liệu tham khảo định hướng:** khái niệm relational projection, query optimization, predicate/projection pushdown và query execution plan trong hệ quản trị dữ liệu; tài liệu Spring Data JPA/JDBC về DTO projection, repository query; tài liệu Apache Spark SQL/DataFrame về column pruning và execution plan; OWASP API Security Top 10 về rủi ro Broken Object Level Authorization/Broken Object Property Level Authorization; OWASP Authorization và Logging Cheat Sheets; NIST Privacy Framework và NIST SP 800-53 về minimization, quyền truy cập và audit. Các câu SQL, Java, PySpark và cấu hình trong bài là **ví dụ học tập**; triển khai thật phải kiểm chứng schema, phiên bản engine, hiệu lực bảo mật và chính sách/nghĩa vụ áp dụng.
