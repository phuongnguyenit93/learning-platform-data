# Xác minh chất lượng và SLO sau triển khai

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao CI xanh và lệnh triển khai thành công chưa đủ chứng minh một pipeline dữ liệu hoạt động đúng ở production.
2. Thiết kế chuỗi kiểm tra **sau triển khai (post-deployment verification)** cho kho dữ liệu và lakehouse, từ smoke test tới đối soát dữ liệu và kiểm tra theo góc nhìn consumer.
3. Định nghĩa **SLI/SLO** có mẫu số, cửa sổ đo và điều kiện đạt cụ thể cho độ đúng hạn công bố, độ sẵn sàng, độ trễ và chất lượng dữ liệu.
4. Dùng canary, chạy song song hoặc shadow data để phát hiện sai lệch trước khi chuyển consumer sang phiên bản mới.
5. Phân biệt **rollback mã và cấu hình** với **khôi phục dữ liệu đã ghi**; đặt tiêu chí dừng phát hành, xử lý sự cố và theo dõi sau triển khai.
6. Lưu lại bằng chứng của một lần triển khai bằng commit, phiên bản dữ liệu, lần chạy, kết quả kiểm thử và dữ liệu quan sát từ DataOps.

## 1. Vì sao phải xác minh sau khi triển khai?

Trong Data Engineering, một bản phát hành có thể vượt qua unit test, SQL lint và dbt build trên CI nhưng vẫn gây lỗi sau khi triển khai: nguồn production có schema khác fixture, Spark đọc thêm bản ghi đến muộn, quyền truy cập của dashboard bị thu hồi, hoặc một model tăng gấp đôi doanh số do phép JOIN. Hạ tầng báo khỏe và DAG hiện màu xanh không chứng minh chỉ số nghiệp vụ đang đúng.

**Xác minh sau triển khai** là các phép kiểm tra có bằng chứng thực tế trên bản phần mềm, dữ liệu và đường truy cập vừa được phát hành. Nó nhằm trả lời bốn câu hỏi:

1. **Đúng bản phát hành?** Code, cấu hình, dependency và schema đang chạy có khớp phiên bản đã phê duyệt không?
2. **Pipeline hoạt động?** Tác vụ có đọc/ghi được, kết thúc đúng và không tạo tác dụng phụ bất thường không?
3. **Dữ liệu đáng tin cậy?** Đầu ra đúng grain, đầy đủ, không bị trùng, khớp định nghĩa nghiệp vụ và được công bố an toàn không?
4. **Consumer thực sự sử dụng được?** Bảng, metric, báo cáo, API hoặc feature có truy cập được với quyền của consumer và đúng thời hạn đã cam kết không?

Trong chương **CI và triển khai**, kết quả kiểm tra cần trở thành **cổng quyết định phát hành (release gate)** và tín hiệu vận hành. Đối với kho dữ liệu, lakehouse, luồng batch hoặc streaming, việc kiểm tra liên kết với dbt, Spark, hệ thống điều phối, chất lượng dữ liệu, lineage và quan sát DataOps.

Một lần deploy thành công về mặt kỹ thuật mới là **điều kiện cần**. Bản phát hành chỉ có thể được chấp nhận ở mức tương ứng khi các kiểm tra đã định hoàn tất; những SLO đòi hỏi một kỳ dữ liệu mới phải chờ đến chu kỳ thực tế để có bằng chứng, không được suy từ smoke test ngay lập tức.

## 2. Phân biệt kiểm thử CI, kiểm tra sau deploy và SLO

| Lớp kiểm chứng | Thời điểm | Câu hỏi và ví dụ | Giới hạn |
|---|---|---|---|
| **CI trước merge** | Khi thay code | SQL biên dịch được? Unit test, test schema, fixture và chính sách mã nguồn có đạt? | Thường dùng dữ liệu thử; chưa chứng minh tương tác với production |
| **Staging/pre-production** | Trước phát hành | Có tương thích với engine, connector, IAM, schema và cấu hình gần production? | Dữ liệu và tải thực có thể khác |
| **Smoke test sau deploy** | Ngay sau deploy | Đúng image/commit? Service, kết nối, job và quyền cần thiết có hoạt động? | Chưa chắc có dữ liệu mới hoặc đủ chu kỳ xử lý |
| **Data quality / reconciliation** | Khi có output canary hoặc production | Số hàng, khóa, tổng tiền, sự kiện trễ, độ đầy đủ có đúng không? | Cần nguồn đối chiếu độc lập và ngưỡng hợp lý |
| **Consumer synthetic test** | Ngay sau khi công bố và định kỳ | Dashboard role có truy vấn được snapshot hợp lệ với độ trễ cho phép? | Phải chạy ở đường truy cập và quyền tương ứng |
| **SLI/SLO vận hành** | Theo cửa sổ giờ/ngày/tuần | Bao nhiêu phần trăm kỳ công bố đúng hạn, truy vấn khả dụng hoặc sự kiện xử lý đúng độ trễ? | Cần đủ mẫu số và thời gian quan sát; không suy từ một probe |

**SLI (Service Level Indicator)** là giá trị đo thực tế; **SLO (Service Level Objective)** là mục tiêu định lượng của SLI trong một khoảng đo đã thống nhất. **SLA** là thỏa thuận dịch vụ chính thức có thể kèm trách nhiệm và cơ chế xử lý khi vi phạm. Một release gate có thể dùng SLI và ngưỡng kỹ thuật riêng để quyết định rollout, nhưng không phải mọi release gate đều là SLO và cũng không phải mọi SLO có thể kiểm chứng đầy đủ vài phút sau deploy.

## 3. Tình huống xuyên suốt: phát hành model GMV mới

Giả sử hệ thống bán hàng có:

- **PostgreSQL:** bảng orders và order_items, nhận thay đổi qua CDC.
- **Kafka:** sự kiện payment_events, bao gồm trạng thái thanh toán.
- **Lakehouse Bronze → Silver:** Spark thu thập, loại trùng, chuẩn hóa múi giờ và quản lý dữ liệu đến muộn.
- **Gold:** dbt/Spark tạo bảng **gold.daily_paid_order_gmv** theo tenant và ngày.
- **Consumer:** dashboard Tài chính tải dữ liệu vào **09:00 mỗi ngày**, kể cả cuối tuần.

Đội Data Engineering phát hành **v1.4** để sửa logic khử trùng lặp thanh toán và tối ưu xử lý tăng dần. Bản phát hành giả định diễn ra **15/12/2026 lúc 14:00 theo Asia/Ho_Chi_Minh (UTC+07:00)**. Số liệu là ví dụ học tập; thời điểm và SLO sau đây không phải cam kết của hệ thống có thật.

**Định nghĩa nghiệp vụ giả định:** mỗi bản ghi dòng hàng có **amount_vnd** nguyên VND; một đơn đã được xác định thanh toán **SUCCEEDED** mới được tính; GMV của ngày D bằng tổng amount_vnd của các dòng hợp lệ thuộc ngày đặt đơn D. Không xét hoàn tiền, thanh toán một phần hoặc điều chỉnh kế toán. Grain Gold là **(tenant_id, business_date)**, duy nhất một hàng cho một cặp khóa trong một snapshot.

### 3.1. Dữ liệu đối chiếu nhỏ

| order_id | tenant_id | business_date | amount_vnd | final payment_status |
|---|---|---|---:|---|
| A101 | T_A | 2026-12-10 | 200.000 | SUCCEEDED |
| A102 | T_A | 2026-12-10 | 100.000 | SUCCEEDED |
| B201 | T_B | 2026-12-10 | 400.000 | SUCCEEDED |
| B202 | T_B | 2026-12-10 | 50.000 | FAILED |

Với dữ liệu này, output kỳ vọng:

| tenant_id | business_date | gmv_vnd |
|---|---|---:|
| T_A | 2026-12-10 | 300.000 |
| T_B | 2026-12-10 | 400.000 |

**Tổng hợp lệ là 700.000 VND**, không phải 750.000 VND; B202 bị loại. Đây là bộ fixture giúp kiểm chứng logic trước phát hành, không đủ đại diện cho toàn bộ các tình huống production.

### 3.2. Hợp đồng thời gian của sản phẩm dữ liệu

| Điều khoản | Giá trị minh họa | Cách diễn giải |
|---|---|---|
| **Múi giờ** | Asia/Ho_Chi_Minh | Ngày và deadline dùng cùng múi giờ |
| **Kỳ dữ liệu D** | 00:00 đến trước 00:00 ngày D+1 | Ngày nghiệp vụ, phân biệt với timestamp UTC |
| **Cutoff bản đầu** | Dữ liệu nguồn nhận tới **07:30 ngày D+1** | Bản đầu không hứa gồm mọi sự kiện về sau |
| **Deadline công bố** | **08:30 ngày D+1** | Bản đã qua quality gate phải thực sự đọc được trước hoặc đúng thời điểm này |
| **SLO đúng hạn** | Ít nhất **98% ngày** trong **90 ngày lịch lăn**, tính cả cuối tuần | Đo trên kỳ dữ liệu đến hạn |
| **Cửa sổ availability** | 06:00–22:00 hằng ngày | Synthetic query 5 phút/lần bằng role consumer |
| **SLO availability** | Ít nhất **99,9% probe thành công**, timeout 5 giây | Đánh giá khả năng đọc snapshot hợp lệ gần nhất |
| **Sửa dữ liệu đến muộn** | Trong **7 ngày sau D**, có revision và audit | Phải công bố bản điều chỉnh rõ ràng |

Lưu ý: **08:30 ngày 16/12/2026** là thời hạn bản dữ liệu ngày **15/12/2026**. Vì deploy v1.4 vào **14:00 ngày 15/12**, ngay sau deploy chưa thể lấy lần công bố ngày 15/12 làm bằng chứng đạt SLO; chu kỳ đầu tiên sau phát hành chỉ kết thúc vào sáng 16/12. Trong lúc chờ chu kỳ, cần smoke test, truy vấn bản hợp lệ hiện có và so sánh output bóng (shadow).

## 4. Chuỗi xác minh thực tế sau triển khai

~~~mermaid
flowchart TD
    A["CI: code, SQL, schema, contract tests"] --> B["Staging và phê duyệt triển khai"]
    B --> C["Deploy v1.4 theo artifact đã khóa"]
    C --> D{"Smoke test và quyền truy cập đạt?"}
    D -- "Không" --> X["Dừng rollout / khôi phục bản phù hợp"]
    D -- "Có" --> E["Chạy shadow hoặc canary trên snapshot xác định"]
    E --> F{"Chất lượng và đối soát đạt?"}
    F -- "Không" --> X
    F -- "Có" --> G["Công bố qua điểm chuyển mạch an toàn"]
    G --> H["Consumer probe + giám sát pipeline"]
    H --> I{"Chu kỳ thực tế và ngưỡng vận hành đạt?"}
    I -- "Không" --> J["Incident + rollback hoặc sửa tiến"]
    I -- "Có" --> K["Chấp nhận phát hành, tiếp tục giám sát SLO"]
~~~

Phát hành không nhất thiết có một nút chuyển traffic như web service. Với dữ liệu, **điểm chuyển mạch** có thể là đổi view/alias sang phiên bản bảng mới, công bố một table snapshot đã commit, chuyển lịch job, hoặc cấp consumer quyền đọc data product mới. Cần xác định chính xác thời điểm consumer có thể nhìn thấy output để tính SLI.

### 4.1. Cổng 1: xác nhận phiên bản, cấu hình, quyền

Ngay sau deploy, kiểm tra:

1. **Deployment ID, Git commit, image digest hoặc artifact ID** khớp bản đã phê duyệt; không cài dependency ngẫu nhiên trên production.
2. **Database/schema/catalog/namespace/target** đúng môi trường; không ghi nhầm vào staging hoặc bảng đang được consumer sử dụng.
3. **Migration và schema** tương thích: khóa, kiểu số tiền, ngày, partition, cột bắt buộc và hợp đồng đầu ra.
4. **Workload identity** có quyền đọc/ghi đúng tài sản; role dashboard vẫn có quyền SELECT trên đường truy vấn được hỗ trợ.
5. **Scheduler/job** được kích hoạt đúng: lịch, timezone, retry, timeout, dependency, secrets, checkpoint.
6. **Logs, metrics, traces, lineage events** đến được hệ thống quan sát; nếu monitor không hoạt động thì trạng thái release phải là chưa xác minh.

Trong pipeline Spark, kiểm tra phiên bản Spark/JDK/connector, job configuration và đường checkpoint. Trong dbt, lưu manifest, run_results và target/schema đã triển khai; dùng phiên bản model và SQL đã biên dịch để đối chiếu thay đổi.

### 4.2. Cổng 2: smoke test và kiểm tra đường tiêu thụ

Một smoke test tốt là thao tác ít tốn tài nguyên nhưng đi qua **đường thực tế của consumer**:

- Đọc metadata phiên bản bảng Gold đang được công bố, bảo đảm có snapshot cuối cùng đã qua quality gate.
- Gửi truy vấn ngắn bằng **đúng role dashboard** tới endpoint/cổng truy vấn thực; đo latency, quyền và schema trả về.
- Kiểm tra **business_date**, **snapshot_id**, **quality_status**, **published_at**, không chỉ kết quả HTTP 200 của service.
- Với job theo lô, kiểm tra DAG và khả năng kết nối mà **không ghi đè phân vùng production** chỉ để smoke test.
- Với streaming, kiểm tra connector/consumer group và checkpoint còn hợp lệ; nếu gửi sự kiện thử, dùng topic hoặc namespace thử được cô lập và có quy trình loại bỏ dữ liệu thử.

Tình huống thường gặp: Spark job vừa ghi thành công nhưng dashboard query lỗi **permission denied**. Job success vẫn đạt, nhưng **consumer availability** thất bại. Vì thế synthetic test cần chạy dưới quyền consumer thay vì quyền quản trị của pipeline.

### 4.3. Cổng 3: kiểm tra chất lượng đầu ra thực tế

Khi đã có snapshot thử hoặc bản công bố đầu, thực hiện các nhóm kiểm tra:

| Nhóm | Ví dụ điều kiện | Ý nghĩa khi lỗi |
|---|---|---|
| **Schema/contract** | Có đủ tenant_id, business_date, gmv_vnd và kiểu tương thích | Consumer có thể lỗi parse hoặc query |
| **Tính duy nhất** | Không trùng khóa (tenant_id, business_date) trong một snapshot | SUM/JOIN downstream có thể nhân số liệu |
| **Not-null/range** | Khóa không NULL; GMV không âm theo quy tắc ví dụ | Dữ liệu bất thường hoặc sai biến đổi |
| **Độ đầy đủ** | Các phân vùng nguồn/offset đạt cutoff và không thiếu phạm vi bắt buộc | Tổng có thể thấp vì thiếu dữ liệu |
| **Đúng nghiệp vụ** | FAILED không tính; SUCCEEDED chỉ tính một lần theo khóa nghiệp vụ | Lỗi lọc, dedup hoặc JOIN |
| **Đối soát** | Tổng Gold khớp dữ liệu hợp lệ ở nguồn độc lập theo dung sai đã duyệt | Công thức hoặc tập bản ghi sai |
| **Khả năng chạy lại** | Cùng input snapshot, chạy lại không làm tăng GMV | Append trùng, commit hoặc checkpoint sai |
| **Phân quyền** | Tenant A không thấy dữ liệu tenant B; không lộ PII | Vi phạm data contract hoặc bảo mật |

**Kiểm thử độc lập là quan trọng.** Nếu cả output mới và “expected” đều lấy từ cùng một bảng đã sai, phép so sánh có thể vượt qua giả tạo. Dùng nguồn đã xác nhận, fixture đã phê duyệt, phiên bản Gold ổn định, hoặc một truy vấn đối soát được xây độc lập. Nếu logic mới **cố ý sửa sai của phiên bản cũ**, không được yêu cầu bằng nhau tuyệt đối; cần giải thích chênh lệch dự kiến theo tập bản ghi và được owner xác nhận.

## 5. Ví dụ đối soát bằng SQL và dữ liệu bóng

Trước khi chuyển dashboard sang v1.4, chạy logic mới vào **gold_shadow.daily_paid_order_gmv_v14** trên một snapshot đầu vào xác định. Phải ghi **input_snapshot_id**, commit, tham số ngày và phiên bản SQL; không dùng shadow để ghi đè Gold hiện tại.

Ví dụ SQL đối chiếu bộ fixture:

~~~sql
-- Minh họa với SQL engine hỗ trợ VALUES và EXCEPT.
-- Truy vấn này dùng cho fixture cố định, không dùng nguyên xi
-- làm test production có dữ liệu nhiều ngày/tenant hơn.
WITH expected (tenant_id, business_date, gmv_vnd) AS (
    VALUES
        ('T_A', DATE '2026-12-10', 300000),
        ('T_B', DATE '2026-12-10', 400000)
),
actual AS (
    SELECT tenant_id, business_date, gmv_vnd
    FROM gold_shadow.daily_paid_order_gmv_v14
),
missing AS (
    SELECT * FROM expected
    EXCEPT
    SELECT * FROM actual
),
unexpected AS (
    SELECT * FROM actual
    EXCEPT
    SELECT * FROM expected
)
SELECT 'MISSING_OR_DIFFERENT' AS issue, * FROM missing
UNION ALL
SELECT 'UNEXPECTED_OR_DIFFERENT' AS issue, * FROM unexpected;
~~~

Kết quả **0 hàng** nghĩa là hai tập hàng, với các cột trong truy vấn, khớp nhau về giá trị và sự hiện diện theo phép so sánh tập hợp. **EXCEPT loại trùng theo ngữ nghĩa tập hợp**, nên vẫn phải chạy test **khóa duy nhất** riêng để phát hiện hàng duplicate.

Với production, đừng so sánh mọi hàng với hai giá trị fixture. Hãy đối soát theo ngày, tenant, nguồn và version trong phạm vi kiểm tra. Một phép kiểm tra độc lập cấp nguồn có thể tính:

~~~sql
-- SQL minh họa: silver đã khử trùng lặp, trạng thái thanh toán
-- là trạng thái cuối đã xác nhận và cùng phạm vi snapshot với Gold.
SELECT
    tenant_id,
    business_date,
    SUM(amount_vnd) AS source_expected_gmv_vnd
FROM silver.validated_paid_order_items
WHERE business_date = DATE '2026-12-10'
  AND payment_status = 'SUCCEEDED'
GROUP BY tenant_id, business_date;
~~~

So sánh kết quả đó với Gold theo cùng snapshot/cutoff. Nếu dùng chung logic lỗi ở Silver, cần bổ sung đối soát từ nguồn giao dịch hoặc bộ kết quả độc lập để tránh cả hai phía cùng sai.

### 5.1. So sánh canary hoặc shadow

Có ba chiến lược:

| Chiến lược | Cách làm | Điểm cần kiểm soát |
|---|---|---|
| **Shadow run** | Chạy bản mới trên cùng đầu vào nhưng ghi output riêng, chưa cho consumer đọc | Cô lập đích ghi; biết trước bản cũ có lỗi cần sửa |
| **Canary theo phạm vi** | Chuyển một số tenant/phân vùng/job có kiểm soát sang logic mới | Tránh khác biệt phân phối giữa canary và phần còn lại |
| **Blue/green data publication** | Giữ bảng/view v1 và v2; sau khi kiểm tra mới đổi alias/view/contract endpoint | Kiểm soát quyền, cache, tương thích schema và atomic switch |

Với sửa logic khử trùng lặp, nên kiểm **số lượng order_id duy nhất**, số sự kiện bị loại, số tiền chênh lệch theo tenant và dấu vết sự kiện dẫn tới chênh lệch. Một biến động có thể là **sửa đúng lỗi cũ**, nên ngưỡng chênh lệch chỉ là tín hiệu điều tra, không tự động chứng minh bản mới sai.

**Ví dụ ngưỡng phát hành giả định:** không chấp nhận NULL ở khóa, không có trùng khóa Gold, tất cả critical data tests PASS và mọi chênh lệch GMV lớn hơn **0,1%** phải được giải thích/phê duyệt trước khi chuyển consumer. Nếu expected GMV của tenant T_A là **300.000 VND** nhưng canary ra **320.000 VND**, chênh **20.000 VND**, tương đương **6,67%**; phải dừng chuyển traffic cho tới khi xác định nguyên nhân hoặc có phê duyệt sửa số liệu có căn cứ. Ngưỡng 0,1% là ví dụ, không phải tiêu chuẩn chung.

## 6. Đo SLI/SLO trên dữ liệu đã triển khai

### 6.1. SLI đúng hạn công bố (batch)

Định nghĩa cho mỗi ngày kinh doanh đủ điều kiện D:

**OnTime(D) = 1** nếu có ít nhất một snapshot cho D đạt quality gate, đã commit và **consumer thực sự đọc được** trước hoặc đúng **08:30 D+1**; nếu không, **OnTime(D) = 0**.

Với N ngày đã đến hạn trong cửa sổ 90 ngày lăn:

**SLI đúng hạn (%) = 100 × SUM(OnTime(D)) / N**.

Nếu đủ 90 ngày và có:

- **89 ngày đạt / 90 ngày = 98,89%**: đạt SLO 98%.
- **88 ngày đạt / 90 ngày = 97,78%**: không đạt SLO.

Mẫu số phải lấy từ **lịch ngày phải công bố**, kể cả ngày lỗi, ngày không chạy hoặc ngày không có bản mới. Không được chỉ đếm các lần job có log thành công. Ngày chưa đến hạn không đưa vào mẫu số. Ngoại lệ bảo trì, nếu có, cần được quy định trước và thể hiện riêng; không xóa khỏi số liệu chỉ để tăng tỷ lệ.

Một ví dụ SQL tính SLI dựa vào lịch dự kiến và log công bố:

~~~sql
-- Cú pháp PostgreSQL minh họa.
-- ops.expected_publish_schedule có: dataset_name, business_date,
-- deadline_at (TIMESTAMPTZ) cho mỗi ngày đủ điều kiện.
-- ops.publication_log có: dataset_name, business_date,
-- visible_at, quality_status và visibility_verified.
WITH per_day AS (
    SELECT
        s.business_date,
        s.deadline_at,
        (
            SELECT MIN(p.visible_at)
            FROM ops.publication_log AS p
            WHERE p.dataset_name = s.dataset_name
              AND p.business_date = s.business_date
              AND p.quality_status = 'PASS'
              AND p.visibility_verified = TRUE
        ) AS first_valid_visible_at
    FROM ops.expected_publish_schedule AS s
    WHERE s.dataset_name = 'gold.daily_paid_order_gmv'
      AND s.business_date >= DATE '2026-09-17'
      AND s.business_date < DATE '2026-12-16'
      AND s.deadline_at <= TIMESTAMPTZ '2026-12-16 09:00:00+07:00'
)
SELECT
    COUNT(*) AS eligible_days,
    SUM(CASE
        WHEN first_valid_visible_at <= deadline_at THEN 1
        ELSE 0
    END) AS on_time_days,
    ROUND(
        100.0 * SUM(CASE
            WHEN first_valid_visible_at <= deadline_at THEN 1
            ELSE 0
        END) / NULLIF(COUNT(*), 0),
        2
    ) AS on_time_percent
FROM per_day;
~~~

**Điều kiện dữ liệu log:** bản ghi **visible_at** phải phản ánh thời điểm đã được xác nhận có thể truy vấn, không phải thời điểm job gọi lệnh publish. Trường hợp không có bản hợp lệ, truy vấn con trả NULL và ngày đó tính 0; không loại ngày thất bại khỏi mẫu số. Khoảng ngày trong SQL chỉ là cửa sổ minh họa; hệ thống thật nên tạo khoảng lăn động và dùng timezone thống nhất.

### 6.2. SLI mức sẵn sàng (availability)

Định nghĩa một **probe thành công**: dùng đúng quyền của dashboard, truy vấn snapshot hợp lệ gần nhất trên endpoint thực tế, trả dữ liệu đúng schema trong **không quá 5 giây**. Cần lưu timestamp, endpoint, consumer role, snapshot ID, độ trễ và kết quả.

**SLI khả dụng (%) = 100 × số probe thành công / số probe được lên lịch và đủ điều kiện**.

Ví dụ giám sát từ **06:00 đến trước 22:00** có 16 giờ/ngày. Probe 5 phút/lần tương ứng **192 lần/ngày**. Trong 90 ngày đủ điều kiện không có lỗ hổng giám sát, tổng số probe lên lịch là **17.280**:

| Kết quả trong 90 ngày | SLI khả dụng | So với 99,9% |
|---|---:|---|
| 17.263 thành công; 17 thất bại | Khoảng **99,9016%** | **Đạt** |
| 17.262 thành công; 18 thất bại | Khoảng **99,8958%** | **Không đạt** |

**Availability và freshness là hai chỉ số độc lập.** Nếu dashboard vẫn xem được snapshot ngày cũ trong lúc bản ngày mới trễ hạn, probe khả dụng có thể PASS nhưng OnTime(D) vẫn FAIL.

Không tự động đánh dấu probe bị mất do monitor hỏng là PASS. Phải có quy tắc xử lý **monitoring gap/unknown**, truy xuất log bổ sung và báo cáo khoảng không đo được. Một tỷ lệ trên mẫu số đã âm thầm loại bỏ toàn bộ probe lỗi không phải bằng chứng đáng tin cậy.

### 6.3. SLI độ trễ của streaming

Một pipeline thanh toán gần thời gian thực có thể có hợp đồng riêng, ví dụ:

**Ít nhất 99% sự kiện hợp lệ đã được connector nhận phải xuất hiện trong output có thể truy vấn trong vòng 120 giây, đo trên cửa sổ 24 giờ lăn.**

Khi đo, xác định:

- Mốc bắt đầu: **ingest_received_at** được ghi ở connector đáng tin cậy, khác với **event_time** do nguồn phát.
- Mốc kết thúc: thời điểm sự kiện đã được ghi/commit và **consumer đọc được** ở sink.
- Mẫu số: **tất cả sự kiện hợp lệ đã nhận** trong cửa sổ; sự kiện chưa xuất hiện khi hết hạn được tính không đạt, không âm thầm loại.
- Khi không có sự kiện, latency SLI có thể **N/A**; cần heartbeat, connector health, backlog và synthetic signal để giám sát riêng.
- Sự kiện đến muộn, bị bỏ do dữ liệu không hợp lệ hoặc bị loại trùng phải có quy tắc đếm rõ, cùng event ID và trạng thái xử lý.

Với Spark Structured Streaming, nhìn **micro-batch duration** hoặc trạng thái job RUNNING không đủ để kết luận SLO này đạt. Cần kiểm tra cả **end-to-end visibility latency**, checkpoint, watermark, backlog, dedup và sink commit.

### 6.4. Chất lượng dữ liệu là gate hay SLO?

**Critical data quality gate** có thể yêu cầu **100% kiểm thử bắt buộc PASS trước khi công bố**: khóa không NULL, grain duy nhất, schema tương thích, đối soát không sai ngoài dung sai và không vi phạm phạm vi dữ liệu. Nếu gate FAIL, bản output bị giữ lại; việc này không biến một lần phát hành muộn thành đạt SLO.

Tổ chức cũng có thể định nghĩa **SLO chất lượng** trên tập kết quả đã công bố, ví dụ tỷ lệ snapshot không cần sửa do lỗi pipeline hoặc tỷ lệ bản ghi hợp lệ. Khi làm vậy, cần xác định đơn vị đo (snapshot hay record), nguồn sự thật, cửa sổ đo, cách xử lý dữ liệu đến muộn và giới hạn của phép đo. **Test PASS không đồng nghĩa “100% dữ liệu thực chắc chắn đúng”**; test chỉ chứng minh những điều kiện cụ thể đã được kiểm tra.

## 7. Đặt các cổng quyết định sau deploy

Một triển khai dữ liệu thường có ít nhất ba thời điểm quyết định:

| Giai đoạn | Có thể xác minh | Điều kiện chuyển tiếp |
|---|---|---|
| **Ngay sau deploy** | Artifact, schema, quyền, scheduler, probe đọc snapshot hiện tại, trạng thái giám sát | Không có lỗi critical hoặc sai target; bằng chứng smoke test được ghi |
| **Trước khi chuyển consumer** | Shadow/canary trên input xác định, dữ liệu đối soát, quality gate, khả năng khôi phục | Không có sai lệch chưa giải thích, output version có thể chuyển an toàn |
| **Sau chu kỳ sản xuất đầu tiên** | Bản dữ liệu mới thực sự xuất hiện, deadline, probe consumer, run metadata, lineage, cảnh báo | Chu kỳ đầu đáp ứng hợp đồng; nếu không, xử lý incident và đánh giá rollback |

Sau các cổng này, tiếp tục theo dõi **cửa sổ SLO dài hơn**; một chu kỳ đạt không đồng nghĩa SLO 90 ngày đã đạt. Hệ thống nên có trạng thái phát hành như **DEPLOYED → SMOKE_VERIFIED → DATA_VERIFIED → FIRST_CYCLE_VERIFIED → MONITORED**, hoặc một cơ chế trạng thái tương đương để không báo “đã xác minh toàn bộ” quá sớm.

### 7.1. Tiêu chí dừng, rollback và sửa tiến

Ví dụ điều kiện **dừng rollout ngay**:

1. Consumer probe không đọc được snapshot hợp lệ sau chuyển đổi, có lỗi phân quyền hoặc schema phá vỡ hợp đồng.
2. Một critical test như grain, tính đúng đắn thanh toán hoặc kiểm soát tenant bị lỗi.
3. Canary có chênh lệch metric vượt ngưỡng chưa được giải thích/phê duyệt.
4. Job mới làm hỏng checkpoint, ghi trùng hoặc tạo phân vùng rỗng ở nơi đang phục vụ.
5. Quan sát bị mất ở điểm quan trọng khiến không thể biết consumer có được bảo vệ hay không.

**Rollback** có thể là trả lịch job về code cũ, chuyển lại alias/view tới snapshot Gold ổn định hoặc khôi phục cấu hình. Nhưng:

- **Rollback mã không xóa được dữ liệu đã ghi sai**. Cần xác định phạm vi partition, snapshot, correction và cache phải sửa.
- **Backfill, migration phá schema hoặc thay đổi chính sách dữ liệu** có thể không đảo ngược đơn giản; phải lập kế hoạch **forward fix**, phục hồi từ phiên bản bảng hoặc dữ liệu nguồn hợp lệ.
- **Streaming checkpoint/offset** phải được xử lý cẩn thận: không tự ý xóa checkpoint production để chạy lại, vì có thể đọc trùng, mất dữ liệu hoặc tạo tác dụng phụ.
- Nếu có consumer đã đọc bản sai, phải lưu mức độ ảnh hưởng và thông báo theo quy trình sự cố; đổi lại alias không thu hồi được dữ liệu đã xuất hoặc cache đã lưu.

Chọn rollback hay sửa tiến dựa trên **khả năng khôi phục nhất quán, mức độ ảnh hưởng và bằng chứng đầu vào**. Không chạy lại pipeline với quyền rộng hoặc overwrite production một cách vội vàng khi chưa xác định snapshot cần giữ.

## 8. Ví dụ một quy trình kiểm tra có thể đưa vào CD

Phần dưới đây là **pseudocode tổng quát** cho một bước CD; nó diễn tả thứ tự và điều kiện, không phải lệnh sẵn chạy của Airflow, GitHub Actions hay công cụ cloud cụ thể:

~~~text
release = deploy(artifact_digest, git_sha, target="prod")
assert release.actual_digest == artifact_digest
assert release.actual_target == "prod"

smoke = check_connections_and_schema(release)
consumer = synthetic_query(role="finance_dashboard_reader")
if not smoke.pass or not consumer.pass:
    stop_rollout_and_restore_read_path()
    open_incident(reason="smoke_or_consumer_failed")

candidate = run_shadow_model(
    input_snapshot_id=approved_input_snapshot,
    output_namespace="gold_shadow"
)
quality = run_critical_quality_tests(candidate)
comparison = reconcile_with_approved_reference(candidate)
if not quality.pass or not comparison.approved:
    keep_current_gold_version()
    open_incident(reason="data_quality_or_reconciliation_failed")

published = publish_validated_snapshot(candidate)
assert consumer_can_read_version(published.version)
record_deployment_and_publication_evidence(release, published)

monitor_next_scheduled_cycle()
evaluate_timeline_and_slo_from_independent_metrics()
~~~

Trong triển khai thật, một bước mở incident thường dừng luồng release. **Không tiếp tục các lệnh công bố sau nhánh lỗi**; pseudocode diễn tả quyết định, còn flow controller phải thực thi fail/stop rõ ràng.

Một mẫu ngắn cho **dbt** ở staging hoặc namespace shadow:

~~~bash
# Chạy với profile/target và credential riêng đã cấu hình.
# dbt build tự chạy mô hình, seed và data tests thuộc selection.
dbt debug --target staging
dbt build --target staging --select +daily_paid_order_gmv
~~~

Trong dbt, selector phải khớp tên model thực tế và test của dự án; ví dụ ở đây chỉ minh họa. Có thể chạy cùng tập test ở một namespace shadow production được kiểm soát, sau đó dùng một công đoạn phát hành riêng để chuyển consumer. **Không dùng quyền của job dbt để thay thế consumer synthetic test**.

### 8.1. Metadata cần ghi cho một lần xác minh

| Loại bằng chứng | Trường nên lưu |
|---|---|
| **Release** | deployment_id, git_sha, artifact/image digest, dbt manifest/compiled SQL version, người phê duyệt, thời điểm |
| **Môi trường** | target, catalog/schema, phiên bản Spark/dbt/connector, policy/contract version |
| **Input** | source snapshot ID, Kafka topic-partition-offset, watermark/cutoff, data contract và khoảng ngày |
| **Pipeline** | DAG/job ID, run_id, trạng thái, số bản ghi, checkpoint, thời gian bắt đầu/kết thúc |
| **Output** | table version/snapshot ID, business_date, revision, quality_status, published_at, visible_at |
| **Kiểm chứng** | test IDs, kết quả, ngưỡng, chênh lệch đã phê duyệt, truy vấn/probe latency, release decision |
| **Sự cố** | incident ID, ảnh hưởng downstream, biện pháp phục hồi, thời gian xác nhận đã ổn định |

Bằng chứng phải có thể truy xuất nhưng không chứa token, mật khẩu hoặc PII gốc trong log. Kết hợp **lineage** giúp nối từ job và nguồn đã thay đổi tới những metric, dashboard, feature hay API chịu ảnh hưởng.

## 9. Các tình huống thường gặp sau phát hành

### 9.1. Job chạy thành công nhưng bảng Gold thiếu dữ liệu

Giả sử CDC phía PostgreSQL bị trễ, job chỉ đọc một phần phân vùng rồi công bố. Job orchestration báo success, nhưng **input cutoff/offset**, số bản ghi và phép đối soát nguồn–đích chỉ ra Gold thiếu đơn. Bản công bố phải bị chặn nếu không đạt completeness gate; nếu đã công bố, cần tạo revision sửa và điều tra consumer bị ảnh hưởng.

### 9.2. Dashboard vẫn hiện bảng cũ

Sau deploy, bảng Gold mới đã có nhưng semantic layer/cache của BI vẫn trỏ snapshot cũ. Probe đọc trực tiếp Gold có thể PASS, còn probe từ **đường dashboard thực** lại thấy **data_as_of** cũ. Cần kiểm tra thời điểm làm mới semantic layer, quyền, cache key và alias. Nếu ngày D không đọc được đúng hạn, **SLI đúng hạn** có thể FAIL dù bảng vật lý đã được ghi trước 08:30.

### 9.3. Số liệu đột ngột giảm sau sửa logic dedup

Giảm GMV có thể là lỗi mới hoặc kết quả sửa đúng các giao dịch đã bị tính trùng trước đó. So sánh **order_id, payment_event_id, bản ghi bị loại và giá trị từng tenant** giữa hai phiên bản. Phân loại chênh lệch được giải thích và chưa giải thích; người sở hữu metric phê duyệt điều chỉnh trước khi công bố. Không dùng ngưỡng phần trăm như bằng chứng duy nhất để rollback.

### 9.4. Streaming có tiến trình nhưng độ trễ tăng

Spark job còn RUNNING và checkpoint được cập nhật, song backlog Kafka tăng khiến sự kiện tới Gold chậm hơn 120 giây. Monitor phải đối chiếu **ingest_received_at → visible_at**, số sự kiện đủ điều kiện và độ sâu backlog. Chỉ nhìn CPU, trạng thái job hoặc micro-batch duration không đo trực tiếp được cam kết end-to-end.

### 9.5. Chạy bù làm nhân đôi kết quả

Job phát hành mới bị retry sau khi sink đã commit nhưng trước khi ghi success log. Nếu xử lý không idempotent, cùng phân vùng có thể bị append lần hai. Phải dùng khóa dữ liệu, commit/transaction phù hợp, kiểm thử chạy lại và kiểm chứng output version. Khi xảy ra lỗi, ưu tiên phục hồi từ snapshot đã xác minh và đối soát thay vì xóa checkpoint một cách mù quáng.

## 10. Vận hành sau deploy: cảnh báo, burn rate và trách nhiệm

Để SLO có giá trị, cần có người nhận và hành động khi tín hiệu xấu:

1. **Khi triển khai:** on-call theo dõi smoke test, lỗi pipeline, quyền truy cập và số liệu canary; người có thẩm quyền quyết định dừng.
2. **Trước hạn batch:** cảnh báo sớm nếu nguồn chậm, quality gate fail hoặc chưa sẵn sàng công bố, để có thời gian khắc phục trước 08:30.
3. **Tại hạn 08:30:** monitor độc lập kiểm tra có snapshot hợp lệ cho D hay chưa; thiếu thì ghi **missed deadline** ngay, không đợi job tự báo.
4. **Trong cửa sổ availability:** synthetic query đo endpoint bằng quyền của consumer, nêu rõ trạng thái dữ liệu được đọc.
5. **Sau khôi phục:** đánh giá lại phân vùng/consumer bị ảnh hưởng, chạy kiểm thử âm tính, lưu incident và sự khác biệt trước/sau bản sửa.

### 10.1. Error budget được tính ra sao?

Với SLO đúng hạn **98% trong 90 ngày**, tối đa có thể trễ **1 ngày** và vẫn đạt vì:

- 89/90 = **98,89%**;
- 88/90 = **97,78%**, dưới 98%.

Với SLO availability **99,9%** và đúng **17.280 probe đủ điều kiện**, tối đa **17 probe thất bại** vẫn đạt. Ngân sách này không phải quyền được cố ý làm hỏng hệ thống; nó là công cụ quản trị rủi ro phát hành và xác định khi nào nên ưu tiên độ ổn định hơn thay đổi mới.

**Burn rate** so sánh tốc độ tiêu hao error budget thực tế với tốc độ tương ứng nếu phân bổ đều trong cửa sổ SLO. Cảnh báo burn rate thường dùng nhiều cửa sổ ngắn/dài để phát hiện suy giảm mạnh mà hạn chế báo động giả. Với SLI batch chỉ có một điểm mỗi ngày, không nên áp cơ học ngưỡng burn rate theo phút như một HTTP service có hàng nghìn request mỗi giây.

### 10.2. Tách nguyên nhân và trách nhiệm

| Lỗi sau deploy | Nơi cần điều tra | Nhóm/người phối hợp |
|---|---|---|
| Không có dữ liệu từ nguồn | CDC connector, topic, offset, network, upstream schema | Source owner và ingest/on-call |
| Biến đổi sai | dbt SQL, Spark code, JOIN, dedup, schema evolution | Data Engineering và owner metric |
| Công bố muộn | DAG schedule, queue, quality gate, commit, catalog | Pipeline/on-call và hạ tầng |
| Consumer đọc lỗi | IAM, semantic layer, catalog, network, BI cache | Platform, BI/consumer owner |
| Dashboard hiển thị sai | Metric definition, snapshot version, timezone, filter | BI owner, data product owner |

Không nên tự động quy mọi lần lỗi SLO cho người thay đổi code mới nhất. **Deployment ID, lineage, run metadata và thời điểm thay đổi** giúp khoanh vùng; chỉ điều tra bằng bằng chứng mới kết luận nguyên nhân.

## 11. Quy trình chuẩn để nhóm áp dụng

Một nhóm vận hành dữ liệu có thể đưa các bước sau vào checklist phát hành:

1. **Trước deploy:** chốt phiên bản artifact và data contract; kiểm tra CI, schema compatibility, kiểm thử dữ liệu trên staging, trạng thái nguồn và kế hoạch rollback/forward fix.
2. **Trong deploy:** ghi deployment ID, time, target; áp dụng migration có kiểm soát; xác nhận quyền và trạng thái scheduler.
3. **Ngay sau deploy:** smoke test endpoint/job; synthetic query bằng consumer role; kiểm tra dữ liệu bản đang phục vụ và khả năng quan sát.
4. **Trước chuyển phiên bản:** chạy shadow/canary trên snapshot xác định; đối soát với nguồn độc lập và điều kiện chất lượng; chặn xuất bản nếu critical gate thất bại.
5. **Sau công bố:** xác minh consumer đọc được phiên bản mới; ghi publication/version và kết quả probe.
6. **Sau chu kỳ đầy đủ đầu tiên:** xác minh độ đúng hạn, tính đầy đủ, chất lượng, độ trễ và ảnh hưởng downstream. Nếu bất thường, thực thi incident/rollback hoặc forward fix với bằng chứng.
7. **Theo dõi tiếp:** tính SLI/SLO trong cửa sổ chính thức; đánh giá error budget, cập nhật runbook và tiêu chí release cho lần sau.

Đầu ra bàn giao là **một quyết định có bằng chứng**, chẳng hạn “v1.4 đã qua smoke và shadow, consumer đã đọc được snapshot X; chu kỳ công bố ngày 15/12 được xác minh lúc 08:17 ngày 16/12”, thay vì chỉ ghi “deploy thành công”.

## 12. Bài thực hành tự kiểm tra

**Dữ kiện.** Pipeline GMV và hợp đồng thời gian dùng đúng giả định ở mục 3. Sau khi deploy v1.4 vào **14:00 ngày 15/12/2026**, đội có dữ liệu sau:

- Smoke test lúc 14:05 PASS; dashboard role đọc được snapshot hợp lệ gần nhất trong 2 giây.
- Shadow run trên fixture ngày 10/12 trả **T_A = 320.000 VND**, **T_B = 400.000 VND**; reference độc lập cho T_A là 300.000 VND.
- Trong 90 ngày lịch đã kết thúc gần nhất có **88 ngày** đạt hạn công bố, hai ngày trễ.
- Trong 90 ngày, khoảng 06:00–22:00 có đủ **17.280 probe** được lên lịch và ghi nhận, trong đó **17.263 probe thành công**.
- Sau khi sửa candidate, bản ngày 15/12 được công bố hợp lệ, consumer đọc được lúc **08:42 ngày 16/12/2026**.

**Yêu cầu:**

1. Ngay lúc 14:05 ngày 15/12, có thể kết luận v1.4 đã đạt cam kết đúng hạn của **ngày 15/12** chưa? Vì sao?
2. Tính chênh lệch của canary cho T_A và đề xuất quyết định chuyển consumer khi chênh lệch chưa được giải thích.
3. Tính SLI đúng hạn 90 ngày và SLI khả dụng 90 ngày; cho biết SLO nào đạt.
4. Lần công bố lúc 08:42 ngày 16/12 trễ bao nhiêu phút? Có thể sửa ngược log để lần này thành đúng hạn không?
5. Nếu dashboard đã đọc dữ liệu sai trước khi rollback code, ngoài đổi lại bản SQL/job cũ cần làm gì?

### Gợi ý tự đối chiếu

1. **Chưa.** Lúc 14:05, kỳ ngày 15/12 còn chưa kết thúc và deadline là 08:30 ngày 16/12. Smoke test chỉ chứng minh đường đọc và bản hiện tại; vẫn cần chất lượng, tính đúng hạn của chu kỳ sau.
2. T_A lệch **20.000 VND**, bằng khoảng **6,67%** so với 300.000 VND. Chưa được giải thích/phê duyệt thì **giữ bản hiện hành và dừng chuyển consumer**, điều tra nguồn chênh và chạy lại shadow.
3. SLI đúng hạn = **88/90 × 100% = 97,78%**, **không đạt** 98%. SLI khả dụng = **17.263/17.280 × 100% ≈ 99,9016%**, **đạt** 99,9%. Hai SLO độc lập.
4. **Trễ 12 phút** so với 08:30. Phải giữ thời điểm công bố thực, ghi missed deadline và thông báo ảnh hưởng; không sửa lịch sử log để đổi kết quả đo.
5. Cần kiểm tra snapshot/partition đã ghi, cache và báo cáo đã xuất; phục hồi hoặc công bố revision dữ liệu đúng, đối soát, thông báo consumer bị ảnh hưởng, lưu audit/incident và test lại quyền, schema, metric trước khi đóng sự cố.

## Ghi nhớ

**CI PASS và job SUCCESS không chứng minh dữ liệu đã đúng và sẵn sàng cho consumer.** Sau triển khai, hãy kiểm tra bản phát hành, đường truy cập thật, chất lượng đầu ra, đối soát độc lập và tác động downstream. Tách **release gate tức thời** khỏi **SLI/SLO cần quan sát theo chu kỳ**; dùng snapshot/version, canary, lineage và audit để giải thích kết quả. Với pipeline batch, streaming và lakehouse, quyết định giữ hay khôi phục bản phát hành phải dựa trên **độ đúng hạn, khả dụng, chất lượng và bằng chứng truy vết**, đồng thời phân biệt rõ việc rollback code với sửa dữ liệu đã công bố.
