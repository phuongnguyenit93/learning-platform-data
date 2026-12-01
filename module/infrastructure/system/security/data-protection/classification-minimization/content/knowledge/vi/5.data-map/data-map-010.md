# Data lineage

## 1. Data lineage giải quyết vấn đề gì?

Một nền tảng học tập tạo báo cáo “số học viên hoàn thành khóa học theo tháng”. Người phân tích nhìn thấy cột `completed_learners` trong dashboard nhưng không biết nó đến từ bảng nào, có loại trừ tài khoản thử nghiệm không, cách xử lý khi người học hoàn thành nhiều lần ra sao và dữ liệu gốc có chứa email hoặc lịch sử học chi tiết không. Khi cần thay công thức, khắc phục sai số hoặc xử lý yêu cầu xóa dữ liệu cá nhân, đội ngũ phải lần tìm qua mã nguồn, truy vấn SQL, job ETL, hàng đợi và các bản xuất.

**Data lineage** là thông tin mô tả **nguồn gốc, đường biến đổi, sự phụ thuộc và các đích được tạo ra từ dữ liệu** theo thời gian. Lineage giúp trả lời không chỉ “dữ liệu đang ở đâu?” mà cả “giá trị này được tạo từ nguồn nào, qua phép biến đổi gì, bởi job/phiên bản nào, và những tài sản nào phụ thuộc vào nó?”.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, lineage là cầu nối quan trọng giữa **data map, kiểm kê, gắn nhãn nhạy cảm và tối thiểu hóa dữ liệu**. Truy vết chính xác giúp:

- Xác định các tập dữ liệu và bản sao nhận dữ liệu cá nhân hoặc bí mật từ nguồn.
- Lan truyền và đánh giá lại nhãn phân loại sau phép nối, lọc, masking hoặc tổng hợp.
- Chứng minh một báo cáo có thật sự chỉ cần dữ liệu tối thiểu hay vẫn nhận trường thừa.
- Đánh giá tác động khi thay đổi schema, chính sách chia sẻ, retention hay quyền truy cập.
- Xác định nơi phải kiểm tra việc xóa hoặc hạn chế xử lý dữ liệu, gồm analytics, log, bản xuất và môi trường kiểm thử.
- Điều tra sai lệch chỉ số, nguồn dữ liệu không tin cậy và các trường hợp sử dụng ngoài mục đích.

**Kết quả học tập:** sau bài này, người học có thể mô hình hóa lineage ở cấp hệ thống, bảng, cột và khi cần ở cấp bản ghi; thiết kế metadata có bằng chứng; kết hợp lineage với classification, minimization và retention; xây dựng ví dụ truy vết cho pipeline phân tích; nhận biết giới hạn của tự động phát hiện lineage.

## 2. Phân biệt lineage với inventory, data flow và provenance

Các khái niệm liên quan nhưng phục vụ câu hỏi khác nhau:

| Khái niệm | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Data inventory / catalog** | Những tài sản dữ liệu nào tồn tại, ai sở hữu, nhãn và vị trí là gì? | Bảng `enrollments`, topic `learning-events`, dashboard `monthly_completion` |
| **Data map / data flow** | Dữ liệu di chuyển qua những điểm xử lý, nơi lưu hoặc bên nhận nào? | Ứng dụng → API → database → job tổng hợp → BI |
| **Data lineage** | Tập/cột/kết quả này *bắt nguồn từ đâu* và *được tạo như thế nào*, ai phụ thuộc vào nó? | `completed_learners` lấy từ `enrollments.learner_id` và `completed_at`, sau lọc và khử trùng lặp |
| **Data provenance** | Nguồn gốc và bằng chứng lịch sử cụ thể của một đối tượng/kết quả là gì? | Dữ liệu nhập từ batch nào, chạy lúc nào, bằng phiên bản mã nào |
| **Impact analysis** | Nếu nguồn, phép biến đổi hoặc chính sách thay đổi thì đầu ra nào bị ảnh hưởng? | Đổi nghĩa `completed_at` sẽ tác động ba bảng tổng hợp và hai dashboard |

Trong thực tế, provenance thường được xem là phần thông tin nguồn gốc và lịch sử liên quan chặt chẽ với lineage. Không cần ép hai khái niệm thành những hệ thống hoàn toàn tách biệt. **Lineage hữu ích khi quan hệ phụ thuộc và phép biến đổi có thể kiểm chứng**, không chỉ có danh sách tên hệ thống.

### 2.1. Lineage như đồ thị có hướng

Có thể biểu diễn lineage bằng đồ thị:

- **Node:** tập dữ liệu, bảng, cột, tệp, message, job xử lý, phiên bản hoặc sản phẩm dữ liệu.
- **Edge:** quan hệ `reads_from`, `writes_to`, `derived_from` hoặc `depends_on`.
- **Transformation:** phép lọc, nối, chuẩn hóa, masking, ánh xạ, tổng hợp, giải mã, pseudonymization...
- **Metadata:** owner, mục đích, phân loại, phiên bản, thời gian, độ tin cậy và nguồn bằng chứng.

Ví dụ:

```mermaid
flowchart LR
    A[("enrollments<br/>learner_id, course_id, completed_at")]
    B["Job chuẩn hóa và lọc<br/>bỏ bản ghi thử nghiệm"]
    C[("eligible_completions")]
    D["Job nhóm theo tháng<br/>COUNT DISTINCT"]
    E[("monthly_completion_metrics")]
    F["Dashboard hoàn thành"]
    A -->|"đọc các cột nguồn"| B
    B -->|"ghi kết quả"| C
    C --> D
    D --> E
    E --> F
```

Sơ đồ này cho phép trả lời cả hai chiều:

- **Upstream lineage:** từ dashboard lần ngược về phép tính và dữ liệu nguồn.
- **Downstream lineage:** từ cột `completed_at` lần tới các bảng, báo cáo và dịch vụ chịu tác động nếu cột thay đổi.

Không phải mọi cạnh đều là luồng truyền mạng. Một phép biến đổi SQL trong cùng database cũng tạo ra quan hệ lineage. Ngược lại, một service gọi API nhưng không sử dụng dữ liệu trả về cho tài sản nào có thể là data flow cần kiểm soát mà chưa tạo quan hệ dẫn xuất đáng kể.

## 3. Các mức độ chi tiết của lineage

Không có một độ hạt duy nhất phù hợp mọi bài toán. Cần chọn mức thấp nhất đủ phục vụ kiểm soát và câu hỏi cần trả lời.

### 3.1. Cấp hệ thống hoặc pipeline

Biểu diễn hệ thống phát và nhận dữ liệu:

```text
Learning API → Operational DB → Data pipeline → Warehouse → Dashboard
```

Mức này phù hợp để xác định đội phụ trách, ranh giới tin cậy và phụ thuộc lớn, nhưng chưa thể chỉ ra email có bị chép vào warehouse hoặc cột dashboard được tính ra sao.

### 3.2. Cấp dataset, bảng hoặc tệp

Biểu diễn bảng nguồn, bảng trung gian, bảng đích và job:

```text
learning.enrollments
    └── job filter_valid_enrollments
          └── analytics.eligible_completions
                └── job aggregate_monthly
                      └── analytics.monthly_course_completion
```

Mức này hỗ trợ phân tích tác động schema, phát hiện bản sao và xác định retention theo dataset. Tuy nhiên, nếu bảng nguồn có cả `email` và `course_id`, cạnh dataset không chứng minh email thực sự được dùng trong output.

### 3.3. Cấp cột (column-level lineage)

Mô tả đầu vào của từng cột đích. Ví dụ:

| Cột đích | Cột nguồn liên quan | Phép biến đổi | Mức độ trực tiếp |
| --- | --- | --- | --- |
| `course_id` | `enrollments.course_id` | Giữ nguyên sau lọc điều kiện | Trực tiếp |
| `month` | `enrollments.completed_at` | Quy đổi thời điểm thành tháng theo múi giờ báo cáo | Dẫn xuất |
| `completed_learners` | `enrollments.learner_id`, `completed_at`, `status` | Lọc hoàn thành; đếm người học duy nhất theo khóa/tháng | Dẫn xuất/tổng hợp |
| `completion_rate` | `completed_learners`, `started_learners` | Chia tử số cho mẫu số theo quy tắc rõ ràng | Dẫn xuất |

**Cẩn thận:** cột nguồn có thể ảnh hưởng một kết quả mà không được đưa trực tiếp vào giá trị đích. Ví dụ, `is_test_account` chỉ dùng trong điều kiện `WHERE`. Một số hệ thống lineage phân biệt **phụ thuộc giá trị** với **phụ thuộc do điều kiện lọc hoặc join**; nếu công cụ bỏ qua cột điều kiện, phân tích tác động có thể thiếu. Vì vậy, khi cần giải thích kết quả, lưu cả các cột ảnh hưởng phép lọc, nối và khử trùng lặp.

### 3.4. Cấp bản ghi hoặc thực thể

Đôi khi cần biết **bản ghi đích nào được tạo từ bản ghi nguồn nào**, ví dụ đối soát thanh toán, truy vết lỗi hoặc xử lý dữ liệu của một khách hàng.

Một quan hệ có thể được biểu diễn như:

```text
source: enrollment_id=E-102
transformation: completion-validation-v3
target: certificate_id=CERT-81
```

Lineage cấp bản ghi có thể tốn dung lượng và tăng rủi ro privacy vì chính bản đồ trở thành tập dữ liệu định danh. Chỉ thu khi có mục đích rõ ràng; sử dụng ID kỹ thuật, quyền truy cập, hạn lưu giữ và kiểm soát liên kết phù hợp. Với phép tổng hợp hàng triệu bản ghi thành một chỉ số, có thể lưu nguồn dataset, khoảng dữ liệu, phiên bản job và bằng chứng đối soát thay vì tạo vô hạn cạnh cho từng bản ghi.

### 3.5. Cấp lần chạy (run-level lineage)

Để tái hiện một kết quả lịch sử, cần biết **job nào, phiên bản nào, thời điểm nào** đã chạy:

- `job_id`, `run_id`, phiên bản logic hoặc commit tham chiếu.
- Input dataset và partition/snapshot thực sự đọc.
- Output dataset/partition và thời điểm ghi.
- Trạng thái chạy (thành công, lỗi, chạy lại), số bản ghi và các tham số ảnh hưởng phép tính.
- Múi giờ, ngưỡng lọc, phiên bản schema và nguồn cấu hình.

Thiết kế phải phân biệt một **quan hệ thiết kế tĩnh** (“job thường đọc bảng A”) với **sự kiện runtime** (“run 527 thực sự đọc partition tháng 11 và ghi partition báo cáo tháng 11”). Cả hai hữu ích nhưng có mức bằng chứng khác nhau.

## 4. Thiết kế metadata cho một quan hệ lineage

Một quan hệ tối thiểu cần đủ thông tin để truy ngược và kiểm chứng. Mẫu sau chỉ mang tính minh họa:

```yaml
lineage_record:
  edge_id: LINEAGE-017
  source:
    asset_id: operational-enrollments
    fields: [learner_id, course_id, status, completed_at]
  target:
    asset_id: monthly-course-completion
    fields: [course_id, month, completed_learners]
  transform:
    job_id: aggregate-completion
    version: v3
    steps:
      - "filter status = COMPLETED"
      - "derive month from completed_at using report timezone"
      - "count distinct learner_id per course and month"
  owner: learning-analytics
  purpose: report_course_completion
  evidence:
    type: reviewed_sql_and_job_run
    reference: internal-pipeline-run-id
  verification:
    state: verified
    review_trigger: schema_or_policy_change
```

Để sử dụng trong tổ chức, cần bổ sung schema ID và phiên bản, môi trường, phân loại, thời gian ghi nhận, retention, sự kiện chạy và liên kết bằng chứng theo công cụ hiện có. **Không đưa giá trị email, khóa bí mật, token hoặc payload nhạy cảm vào metadata lineage**. Ngay cả tên bảng và quan hệ luồng cũng có thể tiết lộ cấu trúc dữ liệu, nên catalog lineage cần được phân quyền.

### 4.1. Các nhóm metadata nên có

| Nhóm | Thuộc tính đề xuất | Vì sao cần |
| --- | --- | --- |
| Định danh | `asset_id`, `edge_id`, `job_id`, namespace, environment | Tránh nhầm nguồn production với test |
| Phạm vi | Dataset, cột, partition hoặc thực thể | Trả lời đúng cấp chi tiết |
| Quan hệ | Source → target, loại phụ thuộc, phép biến đổi | Giải thích cách tạo kết quả |
| Thời gian/phiên bản | Schema version, code version, run ID, timestamp | Kiểm tra dữ liệu lịch sử |
| Chủ sở hữu | Source owner, transform owner, target owner | Phê duyệt và xử lý sự cố |
| Chính sách | Nhãn, loại dữ liệu, mục đích, người nhận, retention | Áp kiểm soát tại điểm dẫn xuất |
| Chất lượng | Kiểm tra số bản ghi, đối soát, trạng thái xác minh | Phân biệt sơ đồ dự kiến với thực tế |
| Bằng chứng | SQL, pipeline manifest, run metadata, hợp đồng API | Cho phép kiểm chứng độc lập |

### 4.2. Không trộn lẫn quan sát và suy đoán

Một bảng tổng hợp có thể được ghi trong tài liệu thiết kế là phụ thuộc vào `enrollments`; sau đó một job bổ sung nguồn `legacy_completion.csv` mà không cập nhật catalog. Lineage dựa trên thiết kế khi ấy thiếu thực tế.

Nên gắn trạng thái:

- `proposed`: mới được thiết kế.
- `observed`: tìm thấy quan hệ kỹ thuật từ chạy thực tế hoặc cấu hình.
- `verified`: đã đối chiếu nguồn, biến đổi và đích với owner/bằng chứng phù hợp.
- `needs_review`: nguồn, phiên bản hoặc phép biến đổi còn thiếu/chưa nhất quán.
- `retired`: không còn tạo output mới; vẫn phải kiểm tra dữ liệu dẫn xuất tồn dư.

Một cạnh `observed` chưa chắc phản ánh đầy đủ mục đích sử dụng hoặc retention. Các trường đó thường cần xác nhận của chủ sở hữu nghiệp vụ, bảo mật hoặc nhóm dữ liệu.

## 5. Ghi nhận lineage qua các kiểu biến đổi

### 5.1. Sao chép và đồng bộ nguyên trạng

Ví dụ bảng `customers` được đồng bộ tới warehouse bằng Change Data Capture (CDC). Nếu các cột được chuyển nguyên trạng, quan hệ lineage khá trực tiếp:

```text
operational.customers.email
    → cdc.customer_events.email
    → warehouse.customer_snapshot.email
```

Nhãn nhạy cảm và nghĩa vụ bảo vệ không tự biến mất chỉ vì đổi kho lưu trữ. Cần ghi cả các nơi chứa sự kiện trung gian, offset, retry, dead-letter queue, bản snapshot và retention của chúng.

### 5.2. Lọc, ánh xạ và chuẩn hóa

Đối với một phép chuyển dữ liệu:

```sql
SELECT
    enrollment_id,
    course_id,
    completed_at
FROM enrollments
WHERE status = 'COMPLETED'
  AND is_test_account = FALSE;
```

Các cột có mặt trong `SELECT` là đầu vào trực tiếp của output. Nhưng `status` và `is_test_account` cũng tham gia quyết định **bản ghi nào có mặt**, nên là phụ thuộc có ảnh hưởng. Nếu thay đổi ý nghĩa của `is_test_account`, số bản ghi trong tập kết quả có thể đổi dù cột đó không được xuất.

Với phép chuẩn hóa như chuyển định dạng thời gian, cần ghi timezone và quy tắc tính ngày. Hai pipeline cùng dùng `DATE(completed_at)` có thể cho tháng khác nhau nếu timezone khác nhau.

### 5.3. Join nhiều nguồn

Ví dụ:

```sql
SELECT
    e.course_id,
    c.category,
    COUNT(DISTINCT e.learner_id) AS completed_learners
FROM enrollments e
JOIN courses c ON c.course_id = e.course_id
WHERE e.status = 'COMPLETED'
GROUP BY e.course_id, c.category;
```

Output phụ thuộc cả `enrollments` và `courses`. Ngoài giá trị cột đích, loại join và điều kiện join có thể ảnh hưởng số lượng bản ghi. Ghép nguồn cũng có thể **tăng khả năng định danh hoặc suy luận thông tin nhạy cảm**, vì vậy không được kết luận dữ liệu dẫn xuất ít nhạy cảm hơn chỉ vì từng bảng nguồn có nhãn thấp.

### 5.4. Tổng hợp

Một báo cáo chỉ chứa `course_id`, `month`, `count` có thể không cần email của người học. Nhưng muốn kiểm chứng độ riêng tư cần hỏi:

1. Có cột định danh nào thực sự đi vào nơi nhận không?
2. Có thể lọc nhóm đến một hoặc hai người rồi suy luận hành vi không?
3. Có các chỉ số hoặc truy vấn khác giúp trừ số đếm để lộ dữ liệu cá nhân không?
4. Có dữ liệu phụ trợ cho phép ghép nối với kết quả không?
5. Tập gốc còn tồn tại ở đâu và được lưu trong bao lâu?

Lineage giúp giải thích nguồn và phép tổng hợp; **đánh giá rủi ro tái nhận diện vẫn là bước riêng**. Tổng hợp không tự động đồng nghĩa ẩn danh.

### 5.5. Masking, tokenization và pseudonymization

Ví dụ một bảng dùng cho hỗ trợ khách hàng có trường `phone_masked` được tạo từ `customer_phone`. Lineage cần ghi phép masking và nguồn của nó. Quyền truy cập giá trị đã che có thể khác quyền truy cập số điện thoại gốc; tuy nhiên bảng gốc vẫn chứa thông tin liên hệ.

Với tokenization hoặc pseudonymization, lineage cần biết có kho ánh xạ hoặc khả năng liên kết lại, nhưng **không đưa khóa giải mã, khóa ánh xạ hoặc bí mật vào catalog**. Trạng thái dữ liệu đã được xử lý cần được đánh giá theo khả năng khôi phục/nhận diện thực tế.

### 5.6. Mã hóa và giải mã

Mã hóa bảo vệ tính bí mật khi lưu hoặc truyền, nhưng giá trị sau giải mã vẫn có nghĩa và mức nhạy cảm ban đầu. Không tự hạ nhãn phân loại chỉ vì trường được lưu bằng ciphertext. Lineage có thể ghi loại biến đổi và chính sách khóa liên quan, không ghi nguyên khóa.

## 6. Lineage qua batch, event, API và xử lý thời gian thực

### 6.1. Batch ETL/ELT

Với job theo lịch, lineage có thể thu từ metadata orchestrator, câu SQL, bảng đọc/ghi và kết quả run. Cần phân biệt:

- **Định nghĩa job:** có thể đọc những dataset nào?
- **Lần chạy:** thực sự đọc partition nào và tạo output nào?
- **Backfill/replay:** chạy lại dữ liệu lịch sử có cập nhật các bảng phụ thuộc không?
- **Lỗi một phần:** output có thể đã được ghi trước khi job lỗi; đánh dấu run/partition chính xác.

Ví dụ job báo cáo tháng 11 chạy ngày 1/12 và chạy lại ngày 3/12 do sửa quy tắc timezone. Hai lần chạy có thể tạo kết quả khác nhau; để kiểm toán phải biết bản báo cáo nào đến từ run nào.

### 6.2. Event stream và message broker

Trong hệ thống event-driven:

```mermaid
flowchart LR
    API["Learning Service"] -->|"course_completed event"| T[("Topic events")]
    T --> CERT["Certificate Consumer"]
    T --> AGG["Aggregation Consumer"]
    AGG --> M[("Monthly Metrics")]
    CERT --> C[("Certificates")]
    T -.->|"retry / lỗi"| DLQ[("Dead-letter Queue")]
```

Một sự kiện có thể tạo hai sản phẩm dữ liệu với hai mục đích. Lineage cần ghi quan hệ giữa topic, consumer, phép biến đổi và đích. Data inventory phải tính cả retry, DLQ, retention và log nơi payload có thể tồn tại.

Không nên mặc định consumer analytics cần toàn bộ event nếu chỉ sử dụng `course_id` và số đếm. Có thể tách event/sản phẩm dữ liệu theo mục đích và chỉ cung cấp trường cần thiết. Việc thay schema phải có lộ trình tương thích cho consumer thực tế.

### 6.3. API đồng bộ

Một endpoint trả dữ liệu trực tiếp cho người dùng có thể không tạo bảng dẫn xuất, nhưng vẫn cần **data flow** và kiểm soát lộ dữ liệu. Nếu output của API được lưu vào cache, hệ thống downstream, file hoặc browser, những node mới trở thành tài sản có lineage/luồng cần xem xét.

Ở cấp API, cần ghi:

- Các trường phản hồi được lấy từ đâu và có biến đổi như masking/projection không?
- Các trường nào chỉ tham gia điều kiện phân quyền hoặc lọc bản ghi?
- Có response cache, access log, tracing hoặc export không?
- Client hoặc bên nhận có quyền sử dụng dữ liệu cho mục đích nào?

Lineage thường dễ được tự động hóa trong SQL hơn ở logic Java, JavaScript hoặc các hàm tùy ý. Với mã nghiệp vụ phức tạp, có thể cần khai báo metadata, instrument ở runtime hoặc rà soát thủ công có bằng chứng.

### 6.4. Job ML và dữ liệu kiểm thử

Dataset huấn luyện, tập đánh giá và bảng đặc trưng cũng là sản phẩm dẫn xuất. Cần ghi nguồn, phiên bản tập dữ liệu, phép trích xuất/tính feature và bên nhận; các mô hình có thể ghi nhớ hoặc suy luận thông tin về dữ liệu huấn luyện trong một số điều kiện.

Đối với dữ liệu kiểm thử, ưu tiên dữ liệu tổng hợp giả lập. Khi buộc phải tạo bản trích từ production, lineage giúp xác định trường nào đã được rút gọn hoặc xử lý bảo vệ, bản trích đang ở đâu và thời hạn phải loại bỏ. **Dữ liệu đã giả danh không mặc nhiên được coi là vô danh**.

## 7. Mối liên hệ giữa lineage và phân loại dữ liệu

### 7.1. Lan truyền nhãn (label propagation)

Nhãn ở nguồn chỉ hữu ích nếu việc phân loại và kiểm soát tiếp tục được đánh giá ở dữ liệu dẫn xuất. Một chính sách tổ chức có thể định nghĩa:

1. **Sao chép nguyên trạng:** bản sao mang nhãn/loại dữ liệu và nghĩa vụ tương ứng.
2. **Ghép dữ liệu:** kiểm tra rủi ro mới; nhãn đích có thể cần mức cao hơn các thành phần ban đầu.
3. **Masking/pseudonymization:** không tự động hạ nhãn; cần kiểm tra khả năng liên kết hoặc khôi phục.
4. **Tổng hợp:** xem xét khả năng suy luận nhóm nhỏ, truy vấn phân rã và dữ liệu bổ trợ trước khi đánh giá lại.
5. **Hạ mức phân loại:** yêu cầu bằng chứng, chính sách và người có thẩm quyền phê duyệt; không cho job tiêu thụ dữ liệu tự hạ nhãn tùy tiện.

Một tổ chức có thể dùng các mức `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` và các tag bổ sung `personal_data`, `credential`, `payment`, `regulated`. Đây chỉ là taxonomy minh họa: cách phân loại thực tế phụ thuộc chính sách và nghĩa vụ áp dụng.

### 7.2. Ví dụ propagation

| Nguồn → phép biến đổi → đích | Nhãn nguồn minh họa | Đánh giá tại đích |
| --- | --- | --- |
| `customers.email` → copy → `warehouse.customers.email` | `CONFIDENTIAL` | Tiếp tục bảo vệ cùng mức và mục đích |
| `customers.phone` → masking → `support.phone_masked` | `CONFIDENTIAL` | Đánh giá mức độ che và khả năng liên kết; không tự mặc định `PUBLIC` |
| `transactions` + `profiles` → join → `customer_risk_profile` | Có dữ liệu cá nhân, có thể có trường nhạy cảm | Đánh giá rủi ro suy luận, quyền truy cập và mức bảo vệ mới |
| `enrollments` → aggregate → `course_counts` | Có định danh người học | Đánh giá nguy cơ nhóm nhỏ trước khi hạ mức |
| `verification_document` → lấy kết quả xác minh → `eligibility_status` | `RESTRICTED` | Xem kết quả tối thiểu có đủ và có thể nhận diện lại hay không; đánh giá retention riêng |

Trong mọi trường hợp, lineage mô tả **quan hệ và bằng chứng**; bản thân nó không phải bộ máy quyết định nhãn cuối cùng. Nhãn được quy định bởi chính sách và đánh giá dữ liệu thực tế.

### 7.3. Lineage và kiểm soát truy cập

Lineage có thể cung cấp cho quản trị dữ liệu biết đích nào mang dữ liệu cá nhân hoặc bí mật, từ đó rà soát quyền theo vai trò, thuộc tính và mục đích. Ví dụ, nếu dashboard được tạo từ dữ liệu xác minh danh tính, chủ sở hữu phải chứng minh phép biến đổi có loại bỏ thông tin không cần thiết và rủi ro suy luận phù hợp trước khi cấp quyền rộng.

Việc một người có quyền xem bảng nguồn không có nghĩa họ được phép tải mọi bảng đích, và ngược lại. **Quyền truy cập phải được đánh giá tại từng tài sản và thao tác**, kết hợp nhãn, mục đích, danh tính và bối cảnh.

## 8. Lineage hỗ trợ minimization như thế nào?

Data minimization yêu cầu chỉ thu, dùng, chia sẻ và lưu lượng dữ liệu đủ cho mục đích. Lineage giúp biến yêu cầu đó thành câu hỏi có thể kiểm tra:

- Cột `phone_number` có thực sự được dùng để tính dashboard, hay chỉ được sao chép trong một bước `SELECT *`?
- Những consumer nào còn nhận `identity_document`, dù chỉ một consumer xác minh cần nó?
- Có bảng trung gian nào giữ dữ liệu thô lâu sau khi job chỉ cần kết quả tổng hợp?
- Có thể rút gọn dữ liệu tại nguồn để downstream chỉ nhận `count`, `eligibility_status` hoặc mã tham chiếu?
- Bản sao nào được tạo bởi pipeline mới và có chính sách retention riêng không?

### 8.1. “Cần cho phép tính” và “cần chuyển cho bên nhận” là hai việc khác nhau

Muốn đếm **số người hoàn thành duy nhất**, job có thể cần `learner_id` tại vùng xử lý đủ quyền để loại trùng. Nhưng dashboard chỉ cần `course_id`, `month` và `completed_learners`. Lineage phải thể hiện điểm chuyển đổi để người rà soát biết định danh dừng lại ở đâu.

```mermaid
flowchart LR
    RAW[("Dữ liệu tiến độ có learner_id")]
    PROC["Khử trùng lặp trong vùng tin cậy"]
    AGG[("Chỉ số theo khóa/tháng")]
    BI["Dashboard"]
    RAW -->|"learner_id, course_id, trạng thái"| PROC
    PROC -->|"course_id, month, count"| AGG
    AGG -->|"chỉ số đã đánh giá"| BI
```

Một “edge” lineage có thể nói output phụ thuộc `learner_id`, nhưng **không đồng nghĩa cột này có mặt trong output**. Khi rà soát privacy, cần phân biệt **phụ thuộc tính toán** với **dữ liệu thô thực sự được chuyển/lưu tại đích**.

### 8.2. Phát hiện sao chép quá mức

Một mẫu ETL dễ tạo dư thừa:

```sql
CREATE TABLE analytics.enrollments_copy AS
SELECT * FROM operational.enrollments;
```

Nếu mục đích downstream chỉ cần báo cáo hoàn thành theo khóa, bảng copy có thể chứa email, địa chỉ hoặc dữ liệu tiến độ chi tiết không cần thiết. Thay vì đưa nguyên bảng sang analytics, có thể tạo projection hoặc kết quả tổng hợp tại vùng nguồn.

Ví dụ đơn giản hóa:

```sql
SELECT
    course_id,
    DATE_TRUNC('month', completed_at) AS report_month,
    COUNT(DISTINCT learner_id) AS completed_learners
FROM operational.enrollments
WHERE status = 'COMPLETED'
GROUP BY course_id, DATE_TRUNC('month', completed_at);
```

`DATE_TRUNC` và cú pháp có thể khác nhau theo hệ quản trị cơ sở dữ liệu; hệ thống còn phải quy định múi giờ báo cáo, trạng thái hoàn thành và cách tính mẫu số nếu muốn tỷ lệ hoàn thành. Query chỉ minh họa phép rút gọn dữ liệu. **Kết quả tổng hợp vẫn cần đánh giá nguy cơ suy luận từ nhóm nhỏ**.

### 8.3. Không dùng lineage để biện minh cho giữ mọi dữ liệu

Tự động thu lineage cấp từng bản ghi quá chi tiết có thể phát sinh một tập dữ liệu cá nhân mới. Cần tối thiểu hóa **chính metadata lineage**:

- Chỉ lưu định danh kỹ thuật nếu đủ truy vết; tránh lưu payload và thông tin xác thực.
- Giới hạn độ hạt theo nhu cầu: cấp dataset/cột cho impact analysis; cấp bản ghi cho nghiệp vụ có căn cứ.
- Có phân quyền catalog, log truy cập và thời hạn lưu giữ phù hợp.
- Xem xét rủi ro ghép nối khi nhiều ID nguồn/đích có thể tiết lộ hành vi của cá nhân.

## 9. Lineage, retention và xóa dữ liệu

Một yêu cầu xóa dữ liệu hợp lệ không chỉ tác động database gốc. Lineage hỗ trợ tìm các **bảng dẫn xuất, chỉ mục, bản xuất và sản phẩm dữ liệu phụ thuộc**, nhưng phải kết hợp với data inventory, bản đồ luồng, metadata backup và hệ thống bên thứ ba.

### 9.1. Phân tích ảnh hưởng hai chiều

Giả sử `users.email` cần được xử lý theo yêu cầu hợp lệ. Từ lineage có thể tìm:

```text
users.email
 ├─ notification_queue.recipient_email
 ├─ support_search.email_index
 ├─ analytics.user_snapshot.email
 └─ marketing_export.email   (nếu có)
```

Danh sách này **chỉ là ví dụ**, không phải bằng chứng hệ thống nào cũng có các bản sao đó. Các nơi như log, file tải xuống, provider email hoặc backup có thể không được công cụ lineage SQL phát hiện; phải dùng inventory, data flow và thông tin vận hành để hoàn thiện.

### 9.2. Xử lý dữ liệu dẫn xuất theo loại

| Loại đích | Câu hỏi khi xóa/hết retention | Hành động cần đánh giá |
| --- | --- | --- |
| Bản sao nguyên trạng chứa ID/PII | Còn dữ liệu cần xử lý không? | Xóa/cập nhật theo yêu cầu hợp lệ và quy trình áp dụng |
| Chỉ mục/cache | Còn khóa hoặc giá trị cũ không? | Vô hiệu hóa, xóa key, làm mới index |
| Bảng tổng hợp | Kết quả còn khả năng nhận diện hoặc bị suy luận từ nhóm nhỏ không? | Đánh giá lại; có thể cần tính lại hoặc điều chỉnh nếu chính sách yêu cầu |
| Báo cáo/CSV xuất | Ai sở hữu bản sao, thời hạn và nơi lưu? | Thu hồi, xóa/giảm dữ liệu và lưu bằng chứng xử lý phù hợp |
| Event/queue/DLQ | Payload và thời hạn tồn tại? | Hết hạn, xử lý tồn đọng, kiểm tra quyền |
| Backup | Dữ liệu còn trong bản phục hồi không? | Quản lý vòng đời backup và cơ chế xử lý sau phục hồi |
| Dữ liệu thử nghiệm | Có mang dữ liệu production không? | Xóa hoặc thay bằng dữ liệu tổng hợp phù hợp |

**Không phải mọi bảng tổng hợp đều cần xóa một hàng khi nguồn bị xóa**; quyết định phụ thuộc khả năng nhận diện, mục đích, căn cứ và nghĩa vụ cụ thể. Không nên xem tổng hợp mặc nhiên vô danh, cũng không suy đoán mọi chỉ số đều chứa dữ liệu cá nhân. Lineage cung cấp cơ sở để đánh giá đúng.

### 9.3. Quy trình truy vết xóa

```mermaid
flowchart TD
    REQ["Yêu cầu xóa / hết retention"] --> CHECK["Xác minh phạm vi và căn cứ"]
    CHECK --> SOURCE["Xác định nguồn và định danh dữ liệu"]
    SOURCE --> GRAPH["Truy vấn lineage downstream"]
    GRAPH --> INV["Bổ sung inventory, flow, backup, bên nhận"]
    INV --> REVIEW{"Phải xử lý tại từng nơi?"}
    REVIEW -->|"Có"| APPLY["Xóa, hạn chế hoặc tính lại theo chính sách"]
    REVIEW -->|"Có ngoại lệ hợp lệ"| EXC["Giới hạn sử dụng, ghi nhận căn cứ và hạn"]
    APPLY --> VERIFY["Kiểm chứng và lưu trạng thái xử lý"]
    EXC --> VERIFY
```

Đối với backup, không được tuyên bố đã xóa hoàn toàn nếu bản còn tồn tại và có thể phục hồi. Cần quy trình quản lý thời hạn backup, hạn chế truy cập và xử lý dữ liệu hết hạn khi khôi phục. Data lineage cũng phải được cập nhật khi luồng bị ngừng hoặc một dataset mới được tạo từ bản sao lịch sử.

### 9.4. Lineage khi có thay đổi chính sách

Nếu tập dữ liệu nguồn được gắn nhãn `RESTRICTED` hoặc được bổ sung tag `personal_data` sau đánh giá, truy vấn downstream giúp liệt kê những đầu ra có thể bị ảnh hưởng. Tuy vậy, không nên tự động gán nhãn cao nhất cho mọi bảng tổng hợp mà không xem phép biến đổi; cần chính sách đánh giá tương xứng và bằng chứng.

Khi retention của nguồn ngắn hơn trước, kiểm tra xem các bản copy downstream có còn giữ dữ liệu thô quá hạn hay không. Cập nhật policy ở database nguồn **không tự động thay đổi** thời hạn của warehouse, log, queue hoặc provider.

## 10. Khai thác lineage để phân tích tác động

Một quy trình thay đổi schema có thể dùng lineage theo các bước:

1. Xác định cột nguồn thay đổi, loại thay đổi và thời điểm dự kiến.
2. Truy vấn **downstream** để tìm job, bảng, API, báo cáo hoặc sản phẩm dữ liệu phụ thuộc.
3. Kiểm tra loại phụ thuộc: đọc trực tiếp, chỉ dùng để lọc, join, tổng hợp hoặc kiểm soát.
4. Thông báo owner liên quan; thay đổi mapping và version khi cần.
5. Chạy kiểm tra kết quả trên dữ liệu thử nghiệm thích hợp; đối soát số lượng và chất lượng.
6. Cập nhật metadata, nhãn, mục đích, retention và bằng chứng sau phát hành.

Ví dụ: thay `completed_at` từ UTC timestamp sang local date. Các bảng được nhóm theo tháng có thể thay đổi kết quả ở ranh giới ngày/tháng. Một dashboard không có cột `completed_at` vẫn chịu tác động thông qua phép biến đổi dẫn xuất. Lineage cấp cột và metadata timezone giúp nhận diện vấn đề trước khi đổi schema.

### 10.1. Ảnh hưởng của việc thay đổi dữ liệu nguồn

Nếu phát hiện dữ liệu đầu vào không chính xác, lineage có thể giúp xác định partition output phải tính lại. Tuy nhiên, không được mặc định mọi phiên bản job cũ có thể chạy lại: cần biết phiên bản code, schema, tham số và snapshot nguồn. Nếu những điều này không còn, phải mô tả rõ giới hạn khả năng tái lập.

### 10.2. Ảnh hưởng của thay đổi mục đích

Nếu nhóm sản phẩm muốn dùng dữ liệu tiến độ học để phát triển một chức năng marketing mới, lineage giúp liệt kê nguồn và người nhận liên quan. Nhưng **quan hệ nguồn–đích không phải sự cho phép dùng lại dữ liệu**. Mục đích mới phải được đánh giá về căn cứ xử lý, phạm vi cần thiết, quyền truy cập, minh bạch và retention theo quy định áp dụng.

## 11. Xây dựng lineage trong thực tế

### 11.1. Bắt đầu từ câu hỏi ưu tiên

Đừng cố lập bản đồ chi tiết toàn bộ hệ thống cùng lúc. Chọn một luồng có giá trị:

- Chỉ số quan trọng thường bị tranh cãi nguồn hoặc công thức.
- Một tài sản chứa dữ liệu cá nhân nhạy cảm đang có nhiều consumer.
- Pipeline xuất hoặc chia sẻ dữ liệu ra vùng khác.
- Luồng cần thực hiện yêu cầu xóa/retention xuyên nhiều hệ thống.
- Bảng có nhiều thay đổi schema và phụ thuộc khó nhận diện.

Xác định **đầu vào–đầu ra–phép biến đổi–owner–bằng chứng** cho luồng đó trước rồi mở rộng qua downstream/upstream có liên quan.

### 11.2. Thu thập lineage bằng nhiều cách

| Phương pháp | Thu được gì | Giới hạn cần biết |
| --- | --- | --- |
| Phân tích SQL, view definition | Quan hệ bảng/cột, phép lọc, join, aggregate | SQL động, UDF phức tạp hoặc mã ngoài SQL khó phân tích |
| Metadata job/orchestrator | Job chạy khi nào, đọc/ghi dataset nào, trạng thái run | Không tự giải thích mục đích hoặc biến đổi chi tiết |
| Schema registry/event contract | Schema event, producer và consumer dự kiến | Consumer runtime, DLQ, bản sao thực tế có thể khác |
| Instrumentation ứng dụng | Luồng API, sự kiện và output được tạo | Phụ thuộc mức độ gắn metadata vào mã |
| Audit/query logs đã giới hạn dữ liệu | Những truy vấn/đường đọc được quan sát | Không đủ giải thích logic toàn bộ; log cũng cần privacy |
| Phỏng vấn/đối chiếu với owner | Mục đích, policy, nghiệp vụ và ngoại lệ | Có thể sai lệch nếu không đối chứng với hệ thống chạy |
| Rà soát mã và cấu hình | Quy tắc xử lý, masking, retention, đường lỗi | Cần cập nhật khi code thay đổi |

Một công cụ tự động có thể tìm được mũi tên kỹ thuật nhưng **không tự biết mục đích xử lý và căn cứ giữ dữ liệu**. Cần phối hợp với product owner, data owner, kỹ thuật, bảo mật và nhóm phụ trách privacy.

### 11.3. Lưu lineage ở nơi có thể truy vấn

Với đồ thị lineage, các thao tác thường gặp:

- `upstream(asset_id)`: tìm tất cả nguồn có thể ảnh hưởng một tài sản.
- `downstream(asset_id)`: tìm mọi tài sản phụ thuộc.
- `impact(column_id)`: tìm đích có phụ thuộc trực tiếp hoặc qua điều kiện.
- `paths(source, target)`: giải thích đường biến đổi giữa hai tài sản.
- `consumers_with_tag("personal_data")`: tìm consumer cần rà soát quyền và mục đích.
- `outputs_by_run(run_id)`: xác định bản nào được tạo từ lần chạy cụ thể.

Khi triển khai, truy vấn đồ thị cần có **chống vòng lặp, giới hạn độ sâu và phân quyền**. Một pipeline có thể có vòng lặp cập nhật hoặc quan hệ chạy lại; việc giả định mọi lineage là DAG đơn giản có thể làm thiếu các mối quan hệ thực tế. Định danh, môi trường và phiên bản phải đủ rõ để không trộn các dataset cùng tên.

### 11.4. Data contract và thay đổi có kiểm soát

Lineage được duy trì tốt khi gắn với vòng đời phát triển:

1. Producer khai báo schema và mục đích của dữ liệu đầu ra.
2. Consumer khai báo trường thực sự dùng và output tạo ra.
3. CI hoặc quy trình review kiểm tra thay đổi schema tác động đến consumer.
4. Lần chạy phát metadata thực tế về input/output.
5. Data owner rà soát nhãn, quyền và retention khi xuất hiện cạnh hoặc bên nhận mới.
6. Luồng ngừng hoạt động được đánh dấu, sau đó kiểm tra dữ liệu tồn dư.

Đừng ghi nhận “đã kiểm chứng” chỉ vì bảng có tên tồn tại. Cần bằng chứng về **quan hệ phụ thuộc và phép biến đổi**.

## 12. Tình huống thực hành: truy vết chỉ số hoàn thành khóa học

### 12.1. Đề bài

Nền tảng học tập lưu:

- `learners`: `learner_id`, `email`, `display_name`.
- `enrollments`: `enrollment_id`, `learner_id`, `course_id`, `status`, `completed_at`, `is_test_account`.
- `courses`: `course_id`, `course_title`, `category`.
- `monthly_course_metrics`: `course_id`, `month`, `completed_learners`, `started_learners`.

Dashboard sản phẩm hiển thị tỷ lệ hoàn thành theo khóa và tháng. Dịch vụ cấp chứng chỉ dùng danh tính người học và trạng thái hoàn thành; dịch vụ analytics chỉ cần chỉ số nhóm. Một job ETL đã từng sao chép nguyên bảng `learners` sang warehouse, nhưng hiện không ai chứng minh được bảng đó còn cần.

### 12.2. Bước 1 — Vẽ upstream và downstream

```mermaid
flowchart LR
    L[("learners")]
    E[("enrollments")]
    C[("courses")]
    P["Job chọn dữ liệu hoàn thành"]
    A[("monthly_course_metrics")]
    D["Dashboard"]
    CERT["Dịch vụ cấp chứng chỉ"]
    W[("warehouse.learners_copy<br/>cần rà soát")]
    E --> P
    C --> P
    P --> A
    A --> D
    E --> CERT
    L --> CERT
    L -.->|"đường copy cần xác minh"| W
```

Đường nét đứt thể hiện **luồng cần điều tra**, không coi như kết luận rằng mọi bảng `learners` đều phải chuyển sang warehouse.

### 12.3. Bước 2 — Xác định lineage cấp cột

| Output | Input và quan hệ | Kiểm tra |
| --- | --- | --- |
| `monthly_course_metrics.course_id` | `enrollments.course_id` | Có giữ mã khóa đúng? |
| `monthly_course_metrics.month` | `enrollments.completed_at` và quy tắc timezone | Tháng theo UTC hay múi giờ sản phẩm? |
| `monthly_course_metrics.completed_learners` | `learner_id`, `status`, `is_test_account`, `completed_at` | Đếm distinct, lọc test và trạng thái đúng? |
| `monthly_course_metrics.started_learners` | Tập đăng ký hợp lệ cùng phạm vi khóa/tháng | Định nghĩa “bắt đầu” có nhất quán với tử số? |
| `completion_rate` ở dashboard | `completed_learners` / `started_learners` | Xử lý mẫu số 0, thời điểm chốt dữ liệu |
| `certificate.learner_id` | `enrollments.learner_id` kết hợp `learners` | Có quyền xác minh danh tính và cấp chứng chỉ? |

Điểm đáng chú ý: dashboard có thể phụ thuộc gián tiếp vào `learner_id` để đếm người học duy nhất, nhưng **không cần chứa email**. Dịch vụ cấp chứng chỉ có nhu cầu khác và phải được kiểm soát theo chính sách riêng.

### 12.4. Bước 3 — Đề xuất dữ liệu tối thiểu theo consumer

| Consumer | Dữ liệu phù hợp với mục đích | Dữ liệu cần tránh truyền mặc định |
| --- | --- | --- |
| Dashboard | `course_id`, `month`, `completed_learners`, `started_learners` | Email, số điện thoại, nội dung bài làm |
| Dịch vụ chứng chỉ | `learner_id`, `course_id`, bằng chứng hoàn thành cần thiết | Toàn bộ lịch sử học hoặc địa chỉ cá nhân nếu không cần |
| Dịch vụ gửi thư | Địa chỉ nhận và nội dung thư cần gửi | Bảng tiến độ đầy đủ, giấy tờ |
| Log ETL | `job_id`, `run_id`, số bản ghi, mã lỗi an toàn | Payload từng học viên, bí mật truy cập |
| Test environment | Dữ liệu tổng hợp giả lập cho các trường hợp cần thử | Bản sao production không có đánh giá và kiểm soát |

### 12.5. Bước 4 — Điều tra warehouse copy

Để xác định có thể loại `warehouse.learners_copy`:

1. Xác định tất cả job, dashboard, notebook và người dùng có quyền đọc bảng.
2. Kiểm tra lịch sử sử dụng phù hợp chính sách và hợp đồng dữ liệu hiện tại.
3. Phân loại trường, xác định mục đích, owner, retention và downstream phát sinh.
4. Nếu có consumer hợp lệ, thiết kế thay thế ít dữ liệu hơn và kiểm chứng đầu ra.
5. Khi ngừng luồng copy, xử lý bản chính, bản xuất, snapshot và backup theo quy trình tương ứng.
6. Cập nhật lineage và lưu bằng chứng rằng consumer đã chuyển sang nguồn mới.

Tránh xóa đột ngột khi chưa phân tích tác động; cũng không giữ một bản copy chứa PII vô thời hạn chỉ vì “đề phòng”.

### 12.6. Bước 5 — Mô phỏng yêu cầu thay đổi

**Tình huống A:** thay quy tắc hoàn thành khóa từ `status='COMPLETED'` sang điều kiện bổ sung. Dùng downstream lineage để xác định dashboard, chứng chỉ và báo cáo nào bị ảnh hưởng, rồi đối soát output theo phiên bản.

**Tình huống B:** người học yêu cầu xử lý dữ liệu cá nhân theo căn cứ áp dụng. Dùng lineage cùng inventory để tìm bảng nhận định danh, bảng copy và chỉ mục, xác minh có dữ liệu trong queue/log/backup/provider; phân biệt bản ghi cá nhân và kết quả tổng hợp đã đánh giá rủi ro.

**Tình huống C:** analytics cần thêm email để gửi chiến dịch mới. Đây là **mục đích và bên nhận mới**; không phải hệ quả mặc nhiên từ việc có upstream lineage. Cần đánh giá căn cứ, dữ liệu cần thiết, quyền truy cập và phạm vi chia sẻ trước khi tạo luồng mới.

## 13. Kiểm chứng chất lượng lineage

Một bộ lineage nhiều node nhưng thiếu phép biến đổi, owner hoặc phiên bản có thể gây tự tin sai. Một số chỉ số hữu ích:

| Chỉ số | Đánh giá điều gì |
| --- | --- |
| Tỷ lệ dataset quan trọng có owner và upstream/downstream | Mức bao phủ của bản đồ |
| Tỷ lệ cột nhạy cảm có lineage tới điểm sử dụng | Khả năng truy nguồn và phát hiện bản sao |
| Tỷ lệ edge có transform, bằng chứng và trạng thái xác minh | Chất lượng quan hệ |
| Tỷ lệ run quan trọng gắn input/output version | Khả năng tái lập và đối soát |
| Số consumer dùng dữ liệu thô vượt mục đích | Cơ hội minimization |
| Thời gian tìm đích bị ảnh hưởng khi đổi cột | Hiệu quả phân tích tác động |
| Số bản sao hết hạn/không có retention | Lỗ hổng vòng đời |
| Tỷ lệ thay đổi schema có cập nhật lineage | Khả năng duy trì bản đồ |

**Kiểm tra kỹ thuật có thể làm:** chọn mẫu một dashboard, đối chiếu SQL/job thực tế với đường upstream; chọn một trường nhạy cảm và lần theo các nơi đích; thay một schema trong môi trường thử nghiệm để xem hệ thống phát hiện các consumer phụ thuộc; kiểm tra lineage của run thành công và run thất bại; đối chiếu số lượng bản ghi ở từng bước.

Không chạy các phép kiểm chứng này trên dữ liệu nhạy cảm thực tế nếu không có mục đích và quyền phù hợp. Có thể kiểm thử cấu trúc bằng dữ liệu tổng hợp và rà soát metadata đã kiểm soát.

### 13.1. Những lỗi phổ biến

| Sai lầm | Tác động | Cách xử lý |
| --- | --- | --- |
| Chỉ lưu pipeline-level lineage | Không biết cột nhạy cảm có đến output hay không | Bổ sung column lineage ở các luồng rủi ro |
| Chỉ ghi cột trong `SELECT` | Bỏ sót ảnh hưởng qua `WHERE`/`JOIN` | Ghi phụ thuộc điều kiện và phép lọc |
| Coi dự kiến thiết kế là runtime thực tế | Bỏ sót đường backfill, lỗi và consumer mới | Đối chiếu với run metadata và owner |
| Không ghi phiên bản phép tính | Không giải thích sai số giữa các kỳ | Lưu job version, tham số và snapshot |
| Nhầm lineage với quyền sử dụng dữ liệu | Dùng nguồn cho mục đích mới không được đánh giá | Kiểm soát mục đích và quyền riêng biệt |
| Hạ nhãn tự động sau masking hoặc aggregate | Có thể mất bảo vệ khi vẫn tái nhận diện được | Đánh giá rủi ro và phê duyệt theo policy |
| Thu lineage cấp bản ghi vô hạn | Bản đồ lineage trở thành kho dữ liệu nhạy cảm mới | Tối thiểu metadata, phân quyền, retention |
| Xóa nguồn rồi coi downstream đã xóa | Bản copy, index, export và backup còn tồn tại | Kết hợp lineage với inventory, flow và quy trình xóa |
| Bỏ qua môi trường test và DLQ | Dữ liệu thô tồn tại ngoài pipeline chính | Kiểm kê đường lỗi, test, cache và backup |
| Không rà soát cạnh `retired` | Dữ liệu cũ tồn tại không rõ lý do | Xác minh retention và xử lý dữ liệu tồn dư |

## 14. Bài tập tự thực hành

Một dịch vụ hỗ trợ khách hàng có các bảng `tickets`, `customers`, `ticket_messages` và một dashboard `support_resolution_report`. Báo cáo hiện tại tính thời gian xử lý trung bình theo đội hỗ trợ. Một data pipeline sao chép cả email, số điện thoại và nội dung tin nhắn vào kho báo cáo để “phân tích sau”. Kho dữ liệu có bản export CSV và snapshot phục vụ test.

Hãy hoàn thành:

1. Vẽ lineage cấp dataset từ ba bảng nguồn tới báo cáo, có node job/transform.
2. Liệt kê column lineage tối thiểu để tính thời gian xử lý theo đội: thời điểm tạo/đóng ticket, đội phụ trách và điều kiện loại các phiếu không hợp lệ.
3. Phân biệt các trường cần để lọc/nhóm với các trường thực sự phải xuất trong báo cáo.
4. Xác định đích nào đang nhận PII vượt mục đích, có thể cắt trường ở điểm nào và cần bằng chứng gì từ consumer.
5. Giả sử đổi định nghĩa “thời gian đóng ticket”; tìm các bảng/dashboard bị ảnh hưởng theo chiều downstream.
6. Thiết kế cách truy dấu khi một hồ sơ khách hàng phải được xóa/hạn chế xử lý, gồm bản sao BI, CSV, log, test và backup.
7. Đề xuất metadata `run_id`, `job_version`, `schema_version`, `purpose`, `classification` và `retention_policy` cho một cạnh quan trọng.

**Hướng đối chiếu:** báo cáo thời gian xử lý trung bình có thể tính từ dữ liệu thời gian, nhóm hỗ trợ và trạng thái cần thiết; thông thường không cần bản sao email, số điện thoại hay toàn bộ nội dung chat ở kho báo cáo. Tuy nhiên, nếu mục tiêu phân tích chuyển sang phân loại nội dung khiếu nại thì đó là luồng và mục đích mới cần đánh giá độc lập. Phương án xóa cần dựa vào quan hệ lineage có thật, không giả định mọi bản tổng hợp đều chứa định danh hoặc mọi bản sao được xóa cùng lúc.

### Checklist hoàn thiện lineage

- [ ] Đã xác định mục đích truy vết và phạm vi tài sản.
- [ ] Mỗi node/edge có định danh, owner và môi trường rõ ràng.
- [ ] Có upstream, downstream và loại quan hệ phụ thuộc.
- [ ] Có biến đổi, phụ thuộc điều kiện lọc/join và mức chi tiết phù hợp.
- [ ] Có schema, phiên bản code/run và bằng chứng đối chiếu.
- [ ] Phân biệt lineage dự kiến với lineage thực sự quan sát.
- [ ] Cột nhạy cảm và các phép biến đổi ảnh hưởng nhãn được xác định.
- [ ] Các consumer có mục đích, quyền và dữ liệu nhận tương ứng.
- [ ] Đã phát hiện khả năng giảm trường, giảm bản sao và giới hạn retention.
- [ ] Các đường log, event, retry/DLQ, backup, export và test được kiểm kê bổ sung.
- [ ] Có quy trình impact analysis, xóa dữ liệu và rà soát thay đổi.
- [ ] Metadata lineage không chứa payload nhạy cảm không cần thiết và có quyền truy cập phù hợp.

## 15. Ghi nhớ

**Data lineage mô tả nguồn gốc, phép biến đổi và quan hệ phụ thuộc của dữ liệu dẫn xuất.** Cần đọc bản đồ lineage theo cả hai chiều: truy ngược để giải thích một kết quả và truy xuôi để biết nguồn hoặc chính sách thay đổi sẽ ảnh hưởng những đích nào. Data lineage chỉ có giá trị quản trị khi nguồn, biến đổi, phiên bản, owner và bằng chứng đủ chính xác để kiểm tra.

Trong `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, lineage giúp nối **kiểm kê → data map → phân loại → xác định mục đích → giới hạn thu thập/chia sẻ → masking → retention/xóa → kiểm soát log, bản sao và dữ liệu kiểm thử**. Nó cho biết cần đánh giá ở đâu và tác động của một thay đổi lan đến đâu; chính sách truy cập, nghĩa vụ privacy và quyết định xóa vẫn phải được thực thi bởi các hệ thống và người có trách nhiệm.

**Tài liệu tham khảo định hướng:** thực hành quản trị metadata và data lineage trong hệ thống dữ liệu; NIST Privacy Framework về quản trị rủi ro quyền riêng tư; các nguyên tắc data minimization, purpose limitation và storage limitation phù hợp với phạm vi pháp lý; OWASP Logging Cheat Sheet cho kiểm soát dữ liệu trong log. Mẫu schema và chính sách trong bài là minh họa, cần được điều chỉnh theo kiến trúc và yêu cầu áp dụng của tổ chức.
