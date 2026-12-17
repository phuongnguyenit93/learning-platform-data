# Đánh giá hiệu năng, khối lượng lớn và giới hạn tài nguyên

## 1. Mục tiêu và phạm vi

Kiểm thử hiệu năng pipeline dữ liệu trả lời ba câu hỏi gắn với nhau: dữ liệu có được phục vụ đúng hạn không, hệ thống có xử lý được khối lượng cần thiết không, và nó dùng bao nhiêu tài nguyên để tạo ra kết quả đúng.

Một truy vấn chạy nhanh trên tập nhỏ chưa chứng minh pipeline sẽ hoàn tất đúng hạn khi số partition, độ lệch khóa, số file và số tác vụ đồng thời tăng. Tương tự, tăng tài nguyên có thể giảm thời gian nhưng vẫn không đạt ngân sách hoặc làm quá tải nguồn và đích.

Trong phạm vi DATA_ENGINEERING, đánh giá này bao quát các luồng thu thập, biến đổi và điều phối trên kho dữ liệu hoặc lakehouse. Spark, dbt, hệ nguồn, storage và bộ điều phối cung cấp các điểm đo khác nhau. Kết luận phải gắn với một workload, snapshot, cấu hình và ranh giới thời gian cụ thể.

Sau bài học, người học có thể:

- Chuyển yêu cầu nghiệp vụ thành hợp đồng hiệu năng có thể kiểm tra.
- Phân biệt load test, volume test, stress test, soak test và kiểm tra phục hồi backlog.
- Thiết kế dữ liệu lớn giữ được đặc tính về kích thước dòng, cardinality, skew và layout.
- Đo throughput, latency, hàng đợi, tài nguyên và chi phí bằng đúng đơn vị.
- Tìm giới hạn xử lý mà không bỏ qua tính đúng, dữ liệu chưa xử lý hoặc lỗi của bộ tạo tải.
- So sánh các cấu hình và phương án tối ưu bằng thí nghiệm có thể lặp lại.
- Nêu đúng giới hạn bằng chứng khi chưa thử toàn bộ workload thực tế.

Các bảng kết quả trong bài là **số liệu minh họa giả định**, không phải kết quả benchmark đã chạy. Code là tham chiếu để thực hành trong môi trường riêng; bài không khẳng định đã chạy Spark, SQL hoặc tạo dữ liệu lớn.

## 2. Nhanh ở bước nào và nhanh đối với ai?

Một pipeline có thể có nhiều ranh giới đo:

~~~text
Tác vụ đủ điều kiện chạy
    → chờ scheduler hoặc tài nguyên
    → khởi tạo môi trường
    → đọc và biến đổi
    → ghi candidate
    → kiểm tra dữ liệu
    → commit hoặc publish
    → consumer đọc được kết quả
~~~

Thời gian query là một phần của thời gian từ khi dữ liệu sẵn sàng tới khi consumer dùng được. Nếu query giảm từ 6 xuống 4 phút nhưng phải chờ tài nguyên 20 phút, lợi ích đối với hạn phục vụ có thể rất nhỏ.

Cần ghi ít nhất:

| Metric | Mốc bắt đầu | Mốc kết thúc |
|---|---|---|
| queue_wait | Đủ điều kiện chạy | Bắt đầu thực thi |
| engine_elapsed | Bắt đầu engine xử lý | Engine hoàn tất phần được đo |
| pipeline_elapsed | Đủ điều kiện chạy | Candidate đạt kiểm tra và publish |
| data_freshness | Mốc dữ liệu nghiệp vụ đã cam kết | Consumer có thể đọc phiên bản tương ứng |
| validation_elapsed | Bắt đầu kiểm tra | Có kết quả kiểm tra bắt buộc |

Một stage Spark có thể thực thi song song với những stage hoặc thao tác khác. Tổng task duration không phải wall-clock duration; cộng mọi thời gian task rồi gọi là thời gian pipeline sẽ sai.

Với luồng có nhánh song song, đường găng quyết định thời gian hoàn tất. Các giai đoạn có thể được đo riêng để điều tra, nhưng không cộng chúng nếu khoảng đo chồng lấn.

## 3. Hợp đồng hiệu năng trước khi benchmark

Một yêu cầu như “xử lý nhanh 100 triệu dòng” còn thiếu phạm vi, điều kiện và tiêu chí đúng.

Ví dụ hợp đồng học tập:

~~~yaml
benchmark_id: events-daily-v1
business_day: "2025-10-01"
source_snapshot: events-s100
input_rows: 100000000
input_currency: VND
input_amount_unit: dong
pipeline:
  steps:
    - read_fixed_snapshot
    - validate_schema_and_keys
    - aggregate_by_business_day_and_tenant
    - write_candidate
    - validate_and_publish
measurement:
  start: eligible_for_execution
  end: validated_candidate_published
targets:
  pipeline_elapsed_seconds_max: 900
  correctness: exact
  maximum_worker_vcpu: 32
  maximum_worker_memory_gib: 128
  driver_memory_gib: 8
  maximum_concurrent_runs: 2
  local_spill_disk_limit_gib_per_worker: 40
cache_policy: declared_per_scenario
warmup_policy: declared_and_excluded_from_measurement
~~~

Các giới hạn là lựa chọn của tình huống, không phải khuyến nghị cấu hình cho mọi dự án. driver_memory_gib được khai báo riêng; không tự tính nó là nằm trong 128 GiB của worker.

Cần bổ sung điều kiện triển khai thực tế: loại CPU, storage, network, runtime version, autoscaling, quota nguồn/đích, topology và workload cùng chia sẻ. Cùng số vCPU không chứng minh hai môi trường có năng lực như nhau.

Hợp đồng cũng cần quy định:

- Hạn 900 giây áp dụng cho từng lần chạy, một tỷ lệ lần chạy hay percentile trên cửa sổ dài hơn?
- Có cho phép retry không, và retry có nằm trong thời gian đo không?
- Hai run đồng thời phải cùng đạt hay chỉ tổng throughput phải đạt?
- Kiểm tra dữ liệu nào phải nằm trong thời gian hoàn tất?
- Khi không đạt, hệ thống dừng, xếp hàng hay giới hạn tải theo chính sách nào?

Trong bài, năm lần lặp của một cấu hình chỉ là bằng chứng thí nghiệm trên năm lần đó. Chúng chưa đủ để chứng nhận một SLO p95 vận hành dài hạn.

## 4. Các loại kiểm thử và câu hỏi tương ứng

| Loại | Thay đổi chính | Câu hỏi |
|---|---|---|
| Load test | Tải đại diện cho mức dự kiến | Có đạt mục tiêu ở điều kiện thường và giờ cao điểm không? |
| Volume test | Tổng dữ liệu, lịch sử, số file hoặc partition | Có xử lý được phạm vi lớn cần thiết không? |
| Stress test | Tăng tải tới vượt khả năng duy trì | Giới hạn ở đâu và suy giảm có kiểm soát không? |
| Soak test | Duy trì tải đủ lâu | Có rò rỉ, tích lũy state, file tạm, backlog hoặc chậm dần không? |
| Spike test | Tăng đột ngột rồi giảm | Có hấp thụ hoặc điều tiết đỉnh tải không? |
| Scalability test | Thay đổi dữ liệu hoặc tài nguyên | Thời gian, throughput và chi phí thay đổi thế nào? |
| Capacity test | Tìm mức bền vững trong giới hạn | Có thể nhận bao nhiêu tải mà vẫn đạt hợp đồng? |
| Backlog recovery test | Tạo tồn đọng rồi phục hồi | Có bắt kịp dữ liệu mới trong thời hạn không? |

Một lần chạy volume lớn không tự là soak test: nó có thể kết thúc trước khi lộ rò rỉ theo số lần lặp hoặc thời gian sống của process. Một lần tăng executor cũng chưa chứng minh scale tuyến tính.

Tách từng câu hỏi trước, rồi kết hợp các yếu tố khi cần kiểm tra tương tác. Nếu đồng thời đổi dữ liệu, engine version, cluster và format file, khó xác định nguyên nhân của khác biệt.

## 5. Tình huống xuyên suốt và oracle dữ liệu

Pipeline tổng hợp sự kiện theo ngày nghiệp vụ và tenant. Nguồn đã được chốt snapshot; mỗi event_id duy nhất. Bài không có cập nhật, xóa, deduplicate hoặc tỷ giá.

### 5.1. Đặc tính workload chính

- 100.000.000 sự kiện.
- 10.000 tenant_id có miền từ 0 tới 9.999.
- Tenant 0 chiếm 40% số sự kiện.
- 60% còn lại phân bố gần đều trên 9.999 tenant còn lại.
- Một ngày nghiệp vụ: 2025-10-01, currency VND.
- amount_minor là số nguyên đồng.
- Payload bổ sung có thể rộng; phép tổng hợp chỉ cần các cột được cam kết.
- Output có một dòng mỗi business_day và tenant_id.

Manifest nguồn cam kết đủ 100.000.000 khóa, tổng amount_minor=149.500.000.000 và các kiểm soát nội dung theo fixture. Số byte vật lý được đo khi tạo snapshot, không suy ra chỉ từ số dòng.

### 5.2. Công thức dữ liệu tổng hợp xác định

Với i chạy từ 0 tới N-1:

~~~text
event_id = i
amount_minor = 1000 + 10 × (i mod 100)

nếu i mod 10 < 4:
    tenant_id = 0
ngược lại:
    j = floor(i / 10) × 6 + (i mod 10 - 4)
    tenant_id = 1 + (j mod 9999)
~~~

N của các mức chính là bội của 100. Mỗi chu kỳ amount có 100 giá trị từ 1.000 tới 1.990, trung bình 1.495 đồng:

~~~text
sum_amount = N × 1495
hot_tenant_count = N × 0,4
non_hot_count = N × 0,6
~~~

Với N=100.000.000:

~~~text
row_count = 100.000.000
distinct_event_id_count = 100.000.000
sum_amount = 149.500.000.000
tenant_0_count = 40.000.000
non_hot_count = 60.000.000
output_group_count = 10.000
~~~

Công thức trên có tương quan có chủ đích giữa amount và nhánh tenant. Không mặc định nó đại diện cho mọi phân bố nghiệp vụ; nó giúp tái tạo một workload cụ thể và kiểm tra độ lệch.

### 5.3. Các mức dữ liệu

| Mức | N | Tổng amount kỳ vọng | Mục tiêu |
|---|---:|---:|---|
| Nhỏ | 100.000 | 149.500.000 | Xác minh harness và logic |
| Trung bình | 10.000.000 | 14.950.000.000 | Quan sát plan và điểm chuyển |
| Chính | 100.000.000 | 149.500.000.000 | Đánh giá hợp đồng học tập |
| Mở rộng | 200.000.000 | 299.000.000.000 | Kiểm tra tăng khối lượng |

Không cộng các mức thành một kết quả chung. Mỗi snapshot có manifest, layout và kết quả benchmark riêng.

## 6. Số dòng không đủ mô tả khối lượng

Hai dataset cùng 100 triệu dòng có thể khác nhau rất lớn về chi phí xử lý.

| Chiều workload | Ví dụ ảnh hưởng |
|---|---|
| Kích thước dòng | Chuỗi dài, array và map làm tăng bộ nhớ, serialization và I/O |
| Dữ liệu nén | Cùng số dòng nhưng số byte lưu và giải nén khác nhau |
| Cardinality | Số nhóm lớn làm state của aggregate tăng |
| Skew | Một khóa hoặc partition lớn tạo task kéo dài |
| Số file | Nhiều file nhỏ tăng listing, planning và mở file |
| Số partition | Tăng metadata và có thể tăng số task |
| Join cardinality | Join nhiều-nhiều có thể tăng đầu ra rất mạnh |
| NULL và giá trị lỗi | Thay đổi nhánh xử lý, cast, kiểm tra hoặc quarantine |
| Lịch sử | Window, merge và dữ liệu tồn tại ở đích có thể tăng chi phí |
| Tính thứ tự | Sort hoặc thứ tự tới làm thay đổi khả năng gộp và bộ nhớ |
| Đồng thời | Cạnh tranh CPU, RAM, I/O, pool và lock |

Các đại lượng byte nên ghi rõ:

- Byte trên storage, sau nén.
- Byte đọc thực tế theo engine hoặc storage.
- Byte sau giải nén hoặc biểu diễn trong bộ nhớ.
- Byte shuffle hoặc mạng.
- Byte output.

Không so throughput “GiB/giây” của một phía dùng byte nén với phía kia dùng byte giải nén mà không nêu khác biệt.

Quy ước đơn vị:

~~~text
1 GB = 1.000.000.000 byte
1 GiB = 1.073.741.824 byte
~~~

Nếu snapshot chính đo được 80 GiB trên storage, đó là thuộc tính của snapshot cụ thể. Không mặc định mọi dữ liệu tạo theo công thức N đều có cùng kích thước hoặc tỷ lệ nén đó.

## 7. Thiết kế các biến thể về layout và phân bố

### 7.1. Skew khóa khác skew task

Tenant 0 chứa 40% sự kiện, nhưng điều đó chưa chứng minh 40% toàn bộ chi phí sẽ nằm trong một task. Partial aggregation có thể gộp count và sum cục bộ trước shuffle.

Ngược lại, join, sort, collect_list hoặc một UDF theo nhóm có thể khiến hot key trở thành vấn đề nghiêm trọng hơn. Cần nhìn metric sau shuffle và task duration, không suy ra kết luận chỉ từ histogram đầu vào.

Một bộ biến thể phù hợp:

- Phân bố gần đều.
- Hot key 40% như workload chính.
- Hot key 80% để kiểm tra nhạy cảm.
- Cardinality nhóm tăng từ 10.000 tới hàng triệu.
- Join dimension duy nhất và một fixture riêng có khóa dimension trùng để kiểm tra tính đúng.

Không đưa một lỗi nhân bản do join vào báo cáo “đã tăng throughput” chỉ vì engine xử lý nhiều dòng hơn. Đầu ra tăng ngoài hợp đồng là lỗi dữ liệu.

### 7.2. File lớn, file nhỏ và số partition

Tạo các snapshot logic tương đương nhưng có layout khác, chẳng hạn số file tăng trong khi số record giữ nguyên. Đo thời gian listing, planning, đọc và commit.

Không ép mọi kết quả vào một file chỉ để dễ xem. Một file output có thể tạo điểm nghẽn writer, trong khi quá nhiều file nhỏ lại làm chậm bước đọc sau.

Chọn layout theo cả writer và consumer, giữ bằng chứng số file và phân bố kích thước. “Kích thước file trung bình” có thể che rất nhiều file rất nhỏ cùng vài file rất lớn; nên giữ thêm số lượng, min, median, các percentile phù hợp và max.

### 7.3. Dữ liệu synthetic phải đại diện cho câu hỏi

Một cột payload là cùng chuỗi lặp trên mọi dòng thường nén rất tốt. Nó có thể dùng để kiểm tra schema rộng, nhưng không đại diện tốt cho dữ liệu chuỗi có entropy cao.

Sao chép cùng một file nhiều lần có thể giữ số byte nhưng thay đổi cache, tính duy nhất và phân bố. Dữ liệu synthetic cần khai báo seed, công thức, giới hạn đại diện và các đặc tính đo được sau khi ghi.

Dữ liệu tạo on-the-fly trong cùng job đo cả bộ sinh dữ liệu. Muốn đo đường đọc storage thực tế, hãy tạo snapshot trước, kiểm tra manifest, rồi benchmark pipeline đọc snapshot đó.

## 8. Tạo snapshot tổng hợp bằng Spark để thực hành

Đoạn PySpark sau minh họa một bộ tạo dữ liệu xác định cho Spark 3.5.8. Nó chỉ tạo và xác thực snapshot; thời gian tạo dữ liệu **không thuộc thời gian benchmark pipeline**.

Hàm nhận đường dẫn riêng của môi trường thực hành. Người học chọn N nhỏ trước khi tăng dần. Đoạn này không gọi hàm tự động và không cung cấp một đường dẫn sản xuất mặc định.

~~~python
from pyspark.sql import SparkSession, functions as F


def build_fixture(
    spark: SparkSession,
    output_path: str,
    n: int,
    input_partitions: int,
    payload_blocks: int = 8,
    seed: str = "events-fixture-v1",
) -> dict:
    if n < 100_000 or n % 100 != 0:
        raise ValueError("n must be >= 100000 and divisible by 100")
    if input_partitions < 1:
        raise ValueError("input_partitions must be positive")
    if not 0 <= payload_blocks <= 32:
        raise ValueError("payload_blocks must be in [0, 32]")
    if not output_path:
        raise ValueError("output_path is required")

    base = spark.range(
        start=0,
        end=n,
        step=1,
        numPartitions=input_partitions,
    )

    mod10 = F.pmod(F.col("id"), F.lit(10))
    non_hot_index = (
        F.expr("id DIV 10") * F.lit(6)
        + (mod10 - F.lit(4))
    )
    tenant = F.when(
        mod10 < 4, F.lit(0)
    ).otherwise(
        F.lit(1) + F.pmod(non_hot_index, F.lit(9999))
    ).cast("long")

    payload_parts = [
        F.sha2(
            F.concat(
                F.lit(seed + ":"),
                F.col("id").cast("string"),
                F.lit(":" + str(block)),
            ),
            256,
        )
        for block in range(payload_blocks)
    ]
    payload = (
        F.concat(*payload_parts)
        if payload_parts
        else F.lit("")
    )

    data = base.select(
        F.col("id").alias("event_id"),
        tenant.alias("tenant_id"),
        F.to_date(F.lit("2025-10-01")).alias("business_day"),
        F.lit("VND").alias("currency"),
        (
            F.lit(1000)
            + F.lit(10) * F.pmod(F.col("id"), F.lit(100))
        ).cast("long").alias("amount_minor"),
        payload.alias("payload"),
    )

    # Không ghi đè một snapshot đã có.
    data.write.mode("errorifexists").parquet(output_path)

    stored = spark.read.parquet(output_path)
    metrics = stored.agg(
        F.count("*").alias("rows"),
        F.countDistinct("event_id").alias("distinct_events"),
        F.sum("amount_minor").alias("amount_total"),
        F.sum(
            F.when(F.col("tenant_id") == 0, 1).otherwise(0)
        ).alias("hot_rows"),
        F.min("event_id").alias("min_id"),
        F.max("event_id").alias("max_id"),
    ).first().asDict()

    assert metrics["rows"] == n
    assert metrics["distinct_events"] == n
    assert metrics["amount_total"] == n * 1495
    assert metrics["hot_rows"] == n * 4 // 10
    assert metrics["min_id"] == 0
    assert metrics["max_id"] == n - 1

    return {
        "fixture_version": "events-fixture-v1",
        "seed": seed,
        "path": output_path,
        "rows": n,
        "expected_amount_total": n * 1495,
        "expected_hot_rows": n * 4 // 10,
        "requested_input_partitions": input_partitions,
        "payload_ascii_characters": payload_blocks * 64,
        "metrics": metrics,
    }
~~~

SHA-256 ở đây tạo chuỗi payload tái tạo được, không phải kiểm tra integrity của dataset. Mỗi khối cho 64 ký tự hex ASCII; tám khối cho 512 ký tự. Tỷ lệ nén và kích thước file thực tế vẫn phải đo sau khi ghi.

Số input_partitions là tham số tạo layout ban đầu. Không gọi nó là số worker hoặc số task đồng thời. Số file thực tế cũng cần kiểm kê thay vì chỉ suy ra từ tham số.

Các phép xác thực countDistinct và aggregate có chi phí đáng kể trên N lớn. Chúng là phần xây dựng fixture và có thể làm ấm cache. Sau đó phải áp dụng chính sách cold/warm được khai báo trước khi benchmark, thay vì dùng ngay trạng thái cache đã được bước xác thực làm thay đổi.

Nếu muốn chứng minh manifest chi tiết hơn, có thể kiểm tra payload hoặc digest theo partition. Chỉ count, min, max và tổng không đủ để chứng minh mọi record đều đúng. Bộ tạo cần được kiểm thử logic trên tập nhỏ trước khi dùng làm nguồn benchmark.

## 9. Tính đúng là điều kiện của kết quả hiệu năng

Output kỳ vọng:

~~~sql
SELECT
    business_day,
    tenant_id,
    COUNT(*) AS event_count,
    SUM(amount_minor) AS amount_minor
FROM fixed_source_snapshot
GROUP BY business_day, tenant_id
~~~

Đây là SQL khái niệm. Tên fixed_source_snapshot phải được thay bằng đối tượng đã gắn snapshot; không dùng một view latest có thể đổi giữa các lần chạy.

Các kiểm tra tối thiểu cho workload chính:

1. Output có đúng 10.000 nhóm và duy nhất theo business_day, tenant_id.
2. Mọi nhóm thuộc ngày và miền tenant đã cam kết.
3. Tổng event_count trên output bằng 100.000.000.
4. Tổng amount_minor bằng 149.500.000.000.
5. Nhóm tenant 0 có event_count=40.000.000.
6. Kết quả từng nhóm khớp oracle hoặc một cơ chế đối chứng đã xác định.
7. Candidate hoàn chỉnh được publish; không chỉ có file tạm.
8. Không có dữ liệu của run khác lẫn vào output.

Các tổng toàn cục chưa chứng minh đúng từng nhóm. Hai tenant có thể bị tráo amount nhưng tổng vẫn giữ nguyên. Fixture nhỏ có thể có bảng kỳ vọng tính trực tiếp; fixture lớn có thể dùng oracle độc lập, kiểm tra theo phân đoạn xác định và các bằng chứng bổ sung phù hợp.

### 9.1. Không để tối ưu hóa loại bỏ công việc cần đo

Spark có cơ chế thực thi lười. Chỉ xây DataFrame hoặc gọi explain không chạy toàn bộ pipeline.

Một lệnh count trên projection chưa chắc buộc engine tính mọi cột như writer thực tế. Nếu benchmark cần đo phép biến đổi và ghi output, hãy thực thi đúng action ghi, cùng schema và format cần phục vụ.

Tương tự, thay một output đầy đủ bằng việc ghi vài dòng metric có thể làm benchmark nhanh lên nhưng không còn đo cùng công việc.

### 9.2. Thời gian validation phải được khai báo

Có thể có hai metric song song:

~~~text
transform_and_write_elapsed
pipeline_elapsed_including_required_validation_and_publish
~~~

Oracle thí nghiệm độc lập rất nặng có thể nằm ngoài thời gian phục vụ nếu đó không phải bước production. Khi đó phải nói rõ phần kiểm tra bắt buộc trong hợp đồng đã nằm ở đâu và không dùng thời gian engine riêng để tuyên bố đạt hạn publish.

### 9.3. Lỗi hoặc timeout không được biến mất khỏi mẫu

Một cấu hình chạy 10 lần, có hai lần timeout, không được báo “p95 tốt” chỉ trên tám lần thành công mà không ghi hai timeout.

Giữ riêng:

- Số lần dự kiến.
- Số lần bắt đầu.
- Số lần hoàn thành hợp lệ.
- Số lần sai dữ liệu.
- Số lần lỗi, hủy hoặc timeout.
- Các quan sát bị kiểm duyệt do giới hạn thời gian.

Một lần timeout ở 900 giây không có duration hoàn tất bằng 900 giây; chỉ biết nó chưa hoàn tất trước mốc đó theo test. Báo trạng thái và giới hạn quan sát thay vì bịa thời gian hoàn tất.

## 10. Throughput, latency, hàng đợi và đơn vị đo

### 10.1. Throughput theo record và byte

~~~text
record_throughput = record_hợp_lệ_hoàn_tất / thời_gian_đo
byte_throughput = byte_theo_định_nghĩa_đã_chọn / thời_gian_đo
~~~

Nếu 100.000.000 record hoàn tất trong 720 giây:

~~~text
100.000.000 / 720 ≈ 138.888,89 record/giây
~~~

Nếu cùng snapshot có 80 GiB byte lưu trữ và ranh giới đo là toàn pipeline:

~~~text
80 / 720 ≈ 0,1111 GiB/giây
~~~

Đó là tốc độ tương đương theo byte đầu vào trên toàn thời gian pipeline, không phải băng thông đọc disk tại từng giây. Không dùng nó để khẳng định storage chỉ chạy được 0,1111 GiB/giây.

Retry có thể đọc cùng record nhiều lần. Phân biệt throughput logic của record hoàn tất với tổng record hoặc byte vật lý đã xử lý, nếu không một hệ retry nhiều có thể trông như throughput cao.

### 10.2. Đo hàng đợi

Nếu job đủ điều kiện lúc 01:00:00, bắt đầu lúc 01:02:00 và publish lúc 01:12:00:

~~~text
queue_wait = 120 giây
execution_to_publish = 600 giây
pipeline_elapsed = 720 giây
~~~

Nếu mục tiêu là 900 giây từ đủ điều kiện tới publish, queue wait phải nằm trong kết quả. Không loại bỏ nó chỉ vì khó tối ưu trong engine.

### 10.3. Latency cho luồng liên tục

Nên tách:

- Latency từ lúc nguồn xác nhận record tới lúc đích commit.
- Latency từ event time tới lúc consumer thấy, có xét clock và dữ liệu đến muộn.
- Thời gian một micro-batch.
- Độ trễ backlog hoặc vị trí log chưa xử lý.

Event time do client gửi có thể sai hoặc chậm; không dùng nó như đồng hồ đo transport latency mà không xét hợp đồng.

Batch duration ngắn không chứng minh backlog thấp nếu batch chỉ xử lý một phần nhỏ dữ liệu đang chờ.

### 10.4. Little’s Law dùng đúng phạm vi

Trong hệ ổn định, với cùng ranh giới và đơn vị:

~~~text
L = λ × W
~~~

L là số đơn vị trung bình trong hệ, λ là throughput trung bình và W là thời gian trung bình trong hệ.

Ví dụ λ=2.000 record/giây và W=5 giây thì L=10.000 record trung bình, theo các giả định ổn định. Đây không phải quy tắc chọn 10.000 thread; record có thể nằm trong batch, queue hoặc state.

Không áp công thức máy móc vào cửa sổ đang tăng backlog mạnh, trộn request với record hoặc dùng p95 thay cho W trung bình.

## 11. Thiết kế phép đo có thể so sánh

### 11.1. Chốt các biến ngoài mục tiêu thay đổi

Ghi lại:

- Snapshot và manifest dữ liệu.
- File format, compression, layout, số file và partition.
- Code revision, dependency và engine version.
- Query plan trước và sau khi thực thi nếu engine hỗ trợ.
- CPU, RAM, local disk, network và storage class.
- Số executor, core mỗi executor, driver và autoscaling.
- Quota, concurrency, workload chia sẻ.
- Chính sách cache, warm-up, retry và timeout.
- Ranh giới đo và bộ đo tài nguyên.

Nếu thay đổi chỉ một tham số nhưng cluster được cấp loại máy khác, khác biệt không còn do một tham số đó đơn độc.

### 11.2. Warm-up và cold/warm cache

Warm-up có thể bao gồm khởi tạo JVM, JIT, nạp thư viện, thiết lập kết nối và khởi động executor. Cache có thể nằm ở engine, hệ điều hành, database hoặc storage.

Không gọi lần chạy đầu là “cold” chỉ vì chưa gọi cache trong code. File có thể đã được đọc bởi bước kiểm tra fixture hoặc một job khác.

Các kịch bản nên được đặt tên theo trạng thái thực sự kiểm soát được:

- Fresh application, không chủ động persist trong engine.
- Reused application, không persist dữ liệu.
- Dữ liệu được persist theo một chính sách đã khai báo.
- Trạng thái cache storage chưa được kiểm soát.

Không cần cố xóa cache toàn hệ thống để có một nhãn “cold” không chính xác. Giữ phạm vi thí nghiệm và ghi hạn chế.

### 11.3. Lặp lại và thứ tự A/B

Đầu tiên chạy baseline nhỏ để kiểm tra harness. Sau warm-up đã quy định, chạy nhiều lần đo và giữ toàn bộ kết quả.

Với hai phương án A và B:

- Dùng cùng snapshot và chính sách cache.
- Xen kẽ hoặc ngẫu nhiên hóa thứ tự theo kế hoạch để giảm ảnh hưởng trôi tải.
- Ghi lại workload chia sẻ và thay đổi autoscaling.
- Báo duration từng run và thống kê phù hợp.
- Chỉ loại một run khi có tiêu chí loại đã định và giữ lý do.

Không bỏ lần chậm nhất chỉ vì nó làm trung bình xấu đi. Một outlier có thể là tác động quan trọng của GC, scaling, metadata hoặc tranh chấp tài nguyên.

### 11.4. Percentile không được cộng hoặc lấy trung bình tùy ý

p95 của các task không phải p95 end-to-end. Trung bình p95 của hai khoảng đo cũng không phải p95 của toàn bộ mẫu.

Nếu cần percentile gộp, dùng dữ liệu quan sát đủ hoặc histogram có ngữ nghĩa gộp tương thích. Với phân bố thời gian của các run, giữ duration toàn pipeline cho từng run.

Năm lần lặp chỉ cung cấp một mô tả nhỏ. Báo median, min, max cùng năm số gốc thường hữu ích hơn việc gọi giá trị lớn nhất là bằng chứng chắc chắn cho SLO p95.

## 12. Tài nguyên: giới hạn cấu hình và tiêu thụ thực tế

| Tài nguyên | Nên quan sát | Cách diễn giải cần tránh |
|---|---|---|
| CPU | CPU time, utilization theo core, throttling, run queue | CPU thấp luôn nghĩa là dư tài nguyên |
| RAM | Heap, off-heap, process/container, GC, peak và OOM | Heap thấp nghĩa là không thể bị container kill |
| Disk | Dung lượng tạm, read/write, latency, spill | Spill khác 0 luôn là lỗi |
| Network | Byte, retransmit, latency, shuffle, request | Tổng byte lớn nghĩa là cần tăng CPU |
| Driver | Heap, GC, planning, metadata, result size | Executor rảnh nghĩa là driver khỏe |
| Nguồn/đích | Quota, connection pool, lock, rate limit, queue | Tăng executor luôn tăng throughput |
| Bộ điều phối | Queue, slot, task launch, retry | Engine nhanh nghĩa là pipeline đúng hạn |

### 12.1. Allocated khác consumed

Nếu một cấu hình giữ cố định 32 vCPU trong 720 giây:

~~~text
allocated_vcpu_hours = 32 × 720 / 3600 = 6,4 vCPU-giờ
~~~

Đây là lượng tài nguyên cấp phát theo mô hình đó, không phải CPU time đã thực sự tiêu thụ. Nếu engine active chỉ 600 giây hoặc tài nguyên chỉ được cấp một phần thời gian, phải tính trên khoảng cấp phát thực.

Với autoscaling:

~~~text
allocated_vcpu_hours = Σ(vCPU_k × duration_k_seconds) / 3600
~~~

Tương tự cho GiB-giờ bộ nhớ. Không lấy số executor tối đa nhân toàn duration nếu thực tế cluster thay đổi mà không nêu đó là một ước lượng trần.

### 12.2. Mẫu đo có thể bỏ sót đỉnh

RSS hoặc dung lượng disk được lấy mẫu mỗi 30 giây có thể bỏ sót một đỉnh 5 giây. Báo khoảng lấy mẫu và các peak do runtime/container ghi nhận nếu có.

Không cộng peak RAM của từng executor ở các thời điểm khác nhau rồi gọi đó là peak tổng đồng thời. Muốn peak tổng, cộng các giá trị ở cùng thời điểm với độ phân giải đã biết.

Nếu worker có giới hạn 40 GiB spill disk, một test thấy đỉnh đo được 38 GiB chưa chứng minh có khoảng dự phòng an toàn: còn sai số lấy mẫu, file khác và biến động workload.

### 12.3. Resource limit test cần kết quả dữ liệu

Tạo ma trận giảm memory, CPU hoặc disk trong phạm vi thử nghiệm. Kiểm tra:

- Thời gian và throughput thay đổi thế nào?
- Có spill, GC, throttling hoặc OOM không?
- Lỗi có được kết thúc và nhận diện rõ không?
- Candidate dở dang có bị chặn không?
- Retry có làm tăng tải hoặc tích lũy file tạm không?
- Sau khi trả tài nguyên, pipeline có tiếp tục hoặc chạy lại an toàn không?

Một cấu hình nhỏ hơn có thể chậm hơn nhưng vẫn hợp lệ. Một cấu hình nhanh hơn nhờ bỏ validation hoặc bỏ record không phải tối ưu đạt yêu cầu.

## 13. Đọc bằng chứng Spark trước khi đổi cấu hình

Spark UI và event log giúp đi từ “job chậm” tới stage, task và tài nguyên liên quan. Nên giữ job/run identifier cùng code revision, snapshot và cấu hình hiệu lực.

Các nhóm quan sát:

- Thời gian submit, scheduler delay và execution.
- Số task, phân bố task duration, task thất bại và retry.
- Input/output record và byte.
- Shuffle read/write, fetch wait và spill.
- GC time và các metric bộ nhớ có ngữ nghĩa đã xác định.
- Phân bố tải giữa executor.
- Driver planning, listing file và commit output.

Spark có tài liệu về event log và executor metrics; có thể cấu hình mức ghi nhận phù hợp để giữ bằng chứng sau khi application kết thúc. [Spark 3.5.8 — Monitoring and Instrumentation](https://spark.apache.org/docs/3.5.8/monitoring.html).

Không gọi một metric như peak execution memory là RSS tổng của process nếu tài liệu không định nghĩa như vậy. Tên metric giống nhau ở dashboard khác nhau có thể không cùng ý nghĩa.

### 13.1. Phân biệt các hình dạng chậm

| Dấu hiệu | Giả thuyết cần kiểm chứng |
|---|---|
| Một vài task dài hơn nhiều, phần lớn executor chờ | Skew, partition lớn hoặc tác vụ bất thường |
| Nhiều task ngắn, scheduler delay lớn | Quá nhiều task nhỏ hoặc giới hạn lập lịch |
| GC cao, spill lớn, task kéo dài | Working set lớn hoặc memory pressure |
| CPU thấp, fetch wait cao | Đường shuffle hoặc dependency chậm |
| Executor rảnh lâu trước stage đầu | Listing, planning, cấp phát hoặc driver |
| Ghi output chậm, đích throttling | Quota hoặc writer concurrency vượt năng lực đích |
| Throughput không tăng khi thêm core | Bottleneck khác CPU hoặc phần không song song |

Đây là giả thuyết, không phải kết luận tự động. Cần kiểm tra plan, log và metric thời gian tương ứng.

### 13.2. AQE và số partition

Spark SQL có Adaptive Query Execution để điều chỉnh một số quyết định theo thống kê runtime, gồm gộp partition sau shuffle, thay đổi một số chiến lược join và xử lý một số trường hợp skew join. Cấu hình hiệu lực và plan cuối cần được ghi trong benchmark. [Spark 3.5.8 — Performance Tuning](https://spark.apache.org/docs/3.5.8/sql-performance-tuning.html).

Không mặc định bật AQE sẽ giải quyết mọi hot key, mọi UDF theo nhóm hoặc mọi lỗi join cardinality. Đánh giá bằng workload thực tế và output đúng.

Khi thử số shuffle partition:

1. Giữ snapshot và phần cấu hình khác cố định.
2. Ghi số partition ban đầu và số thực tế sau tối ưu.
3. Đo overhead task nhỏ, partition lớn, spill và tail duration.
4. So sánh end-to-end, không chỉ stage được cải thiện.
5. Kiểm tra layout output và ảnh hưởng downstream.

Tăng partition có thể giảm working set mỗi task nhưng tăng overhead và số file. Giảm partition có thể giảm overhead nhưng tăng memory pressure. Không có một con số cố định phù hợp cho mọi kích thước và cluster.

### 13.3. Broadcast, salting và tối ưu theo giả thuyết

Broadcast cần xét kích thước sau biểu diễn trong memory, số bản sao và giới hạn driver/executor. Một file dimension nhỏ sau nén chưa chứng minh broadcast an toàn.

Salting hot key có thể phân tán một số phép join hoặc aggregate, nhưng phải tái tổng hợp đúng và không nhân bản dữ liệu ngoài hợp đồng. Với count/sum có partial aggregation hiệu quả, salting thêm có thể làm tăng shuffle không cần thiết.

Mỗi thay đổi nên có một giả thuyết cụ thể, metric dự kiến thay đổi và kiểm tra đúng. Không thử nhiều cấu hình cùng lúc rồi chỉ giữ kết quả nhanh nhất mà không giải thích.

### 13.4. Giới hạn driver và consumer

Tránh collect dữ liệu lớn về driver chỉ để tạo báo cáo benchmark. Có thể aggregate metric phân tán rồi lấy một lượng nhỏ kết quả.

Một output chỉ có 10.000 nhóm trong fixture có thể vừa driver, nhưng không dùng kết luận đó cho biến thể hàng triệu nhóm hoặc payload array lớn. Kiểm tra giới hạn result size và cách consumer nhận dữ liệu.

## 14. Đánh giá SQL và dbt trên warehouse

Với SQL, cần phân biệt kế hoạch ước lượng và việc thực thi thật.

Ví dụ PostgreSQL 16 trên bảng thực hành đã được tạo:

~~~sql
EXPLAIN (
    ANALYZE,
    BUFFERS,
    TIMING OFF,
    FORMAT JSON
)
SELECT
    business_day,
    tenant_id,
    COUNT(*) AS event_count,
    SUM(amount_minor) AS amount_minor
FROM benchmark_events
WHERE business_day = DATE '2025-10-01'
GROUP BY business_day, tenant_id;
~~~

benchmark_events là bảng của môi trường thực hành, không phải tên đối tượng có sẵn trong bài. Đoạn query không tạo fixture hoặc chạy benchmark tự động.

EXPLAIN ANALYZE thực thi query; các lệnh ghi có thể tạo side effect. Nó cũng thêm profiling overhead và không bao gồm toàn bộ chi phí truyền output tới client như một lần phục vụ thông thường. Vì vậy cần tách đo plan khỏi đo end-to-end. [PostgreSQL 16 — Using EXPLAIN](https://www.postgresql.org/docs/16/using-explain.html), [PostgreSQL 16 — EXPLAIN](https://www.postgresql.org/docs/16/sql-explain.html).

### 14.1. Những điểm cần kiểm tra ở plan

- Ước lượng số dòng so với số quan sát được.
- Predicate có được đẩy xuống và partition có được loại đúng không?
- Join có đúng cardinality và thứ tự không?
- Có sort/hash spill hoặc temporary I/O không?
- Có đọc nhiều dữ liệu hơn scope cam kết không?
- Số lượt loop có làm tổng công việc tăng mạnh không?
- Statistics, index và layout có cùng trạng thái khi so sánh không?

Không đọc cost ước lượng như số giây. Một query trên bảng nhỏ có thể chọn plan khác trên bảng lớn; không ngoại suy tuyến tính từ vài nghìn dòng.

### 14.2. Trong dự án dbt

dbt tạo và điều phối các thao tác trên engine đích; hiệu năng còn phụ thuộc SQL đã compile, materialization, warehouse size, concurrency và trạng thái dữ liệu.

Tách các kịch bản:

- Full refresh.
- Incremental với lượng dữ liệu mới cố định.
- Incremental khi bảng lịch sử tăng.
- Merge với tỷ lệ update/insert và phạm vi scan được xác định.
- Chạy nhiều model đồng thời.
- Chạy các data test bắt buộc cùng build.

Một incremental model nhanh với đích trống chưa chứng minh nó nhanh khi phải quét bảng lịch sử lớn để merge. Một full refresh nhanh không chứng minh incremental không bị lỗi trùng hoặc bỏ cập nhật.

Giữ query identifier, compiled SQL, trạng thái adapter và tài nguyên warehouse cùng kết quả run. So sánh cùng materialization và cùng nghĩa vụ kiểm tra; nếu đổi materialization, cần báo đó là một thay đổi công việc và kiểm tra tương thích với consumer.

### 14.3. Tranh chấp và quota ở nguồn/đích

Tăng số thread có thể tăng request tới nguồn, connection tới database hoặc writer tới storage. Theo dõi wait, lock, throttling và queue ở dependency.

Nếu nguồn giới hạn 100 request/giây, tăng worker tới mức gửi 500 request/giây có thể chỉ tạo retry và làm chậm hơn. Capacity của pipeline chịu giới hạn bởi các thành phần liên quan, không chỉ engine biến đổi.

## 15. Concurrency, arrival rate và bộ tạo tải

### 15.1. Phân biệt đồng thời và tốc độ tới

Một workload có 10 job đồng thời khác workload khởi động 10 job mỗi phút. Trong mô hình đóng, client thường chờ một lần hoàn thành rồi mới bắt đầu lần kế. Khi hệ chậm, lượng công việc được gửi có thể tự giảm.

Nếu mục tiêu là kiểm tra một arrival rate độc lập với response time, cần mô hình tạo tải tương ứng. Tài liệu k6 phân biệt mô hình mở và đóng, đồng thời giải thích vấn đề coordinated omission khi tải tự giảm theo thời gian phản hồi. [Grafana k6 — Open and closed models](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/open-vs-closed/).

Đối với pipeline, “đơn vị tới” có thể là file, record, batch hoặc workflow. Không trộn chúng khi báo arrival rate.

### 15.2. Đo cả tải dự kiến và tải thực phát

Bộ tạo tải có thể hết CPU, connection hoặc số worker trước hệ được kiểm tra.

Ví dụ:

~~~text
Lịch dự kiến: 2.000 record/giây
Thực phát: 1.200 record/giây
Đích hoàn tất: 1.190 record/giây
~~~

Không kết luận hệ đích đạt 2.000 record/giây. Cần báo sự thiếu hụt của generator và dữ liệu chưa được gửi.

Các công cụ như k6 có metric dropped_iterations để ghi các iteration không được bắt đầu theo kế hoạch trong những điều kiện cụ thể. Cần đọc cùng cấu hình executor và mức sử dụng generator để xác định nguyên nhân. [Grafana k6 — Dropped iterations](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/dropped-iterations/).

Dropped iteration của công cụ tạo tải không tự có nghĩa record nghiệp vụ đã bị mất ở pipeline; nó có thể chưa từng được gửi.

### 15.3. Đồng thời giữa các run

Trong hợp đồng học tập, giới hạn 32 vCPU và 128 GiB worker được hiểu là **mỗi run**. Hai run đồng thời có thể yêu cầu tối đa 64 vCPU và 256 GiB worker, cộng driver của từng run. Nếu quota tổng chỉ cho 32 vCPU thì hai run phải chia sẻ hoặc xếp hàng; đó là một kịch bản khác cần ghi rõ.

Thử các mức:

| Kịch bản | Mục tiêu |
|---|---|
| Một run độc lập | Baseline engine và toàn pipeline |
| Hai run cùng scope tài nguyên | Kiểm tra hợp đồng concurrency |
| Run chính cùng backfill | Quan sát noisy neighbor và ưu tiên |
| Nhiều run vượt quota | Kiểm tra admission control và queue |
| Đích bị giới hạn throughput | Kiểm tra backpressure và retry traffic |

Giữ mỗi run ở namespace/candidate riêng. Không để các run benchmark ghi đè nhau rồi chỉ đo run kết thúc trước.

### 15.4. Backpressure và queue hữu hạn

Nếu nguồn tới nhanh hơn khả năng xử lý, hệ phải có chính sách: giảm tốc đọc, xếp hàng có giới hạn, từ chối có tín hiệu rõ hoặc mở rộng trong quota.

Không gọi queue tăng đều là throughput bền vững. Cần theo dõi tốc độ tới, tốc độ hoàn tất và độ dốc backlog trong cùng cửa sổ đo.

Khi queue đầy, kiểm tra cách biểu đạt từ chối hoặc tạm dừng. Một hệ có latency thấp vì âm thầm bỏ phần lớn dữ liệu không đạt hợp đồng.

## 16. Tìm capacity và đánh giá scaling

### 16.1. Capacity là mức bền vững dưới các ràng buộc

Một định nghĩa hữu ích:

~~~text
Capacity quan sát được:
mức tải lớn nhất đã thử mà
  kết quả dữ liệu đúng,
  latency hoặc deadline đạt,
  lỗi trong ngân sách,
  backlog không tăng ngoài hợp đồng,
  tài nguyên và chi phí trong giới hạn,
trong thời lượng và workload đã khai báo.
~~~

Không gọi một đỉnh throughput kéo dài 10 giây là capacity bền vững của cả ngày.

Tăng tải theo bậc, giữ đủ lâu để quan sát ổn định, rồi kiểm tra sau khi giảm tải hệ có trở lại baseline không. Xung quanh điểm chuyển có thể thu nhỏ bước để xác định rõ hơn giới hạn.

### 16.2. Phân biệt tăng dữ liệu với tăng tài nguyên

Với cùng dữ liệu, speedup khi đổi từ p1 sang p2 tài nguyên:

~~~text
speedup = elapsed_p1 / elapsed_p2
parallel_efficiency = speedup / (p2 / p1)
~~~

Ví dụ giả định cùng workload:

~~~text
16 vCPU: 900 giây
32 vCPU: 600 giây

speedup = 900 / 600 = 1,5
parallel_efficiency = 1,5 / 2 = 75%
~~~

Allocated vCPU-giờ, nếu tài nguyên giữ cố định toàn khoảng đo:

~~~text
16 × 900 / 3600 = 4 vCPU-giờ
32 × 600 / 3600 ≈ 5,333 vCPU-giờ
~~~

Phương án 32 vCPU nhanh hơn nhưng dùng nhiều vCPU-giờ hơn trong mô hình này. Quyết định phụ thuộc deadline và ngân sách; không tự gọi nó tiết kiệm hơn.

### 16.3. Scale dữ liệu có thể đổi plan và bottleneck

Nếu N tăng gấp đôi, duration không nhất thiết tăng gấp đôi:

- Cache không còn đủ.
- Join strategy đổi.
- Spill bắt đầu.
- Metadata hoặc file count tăng.
- Đích bão hòa.
- Một hot partition vượt giới hạn.
- Autoscaling có độ trễ hoặc quota.

Nên vẽ duration, throughput, resource và error theo N hoặc arrival rate. Một đường đẹp trên ba điểm vẫn không cho phép ngoại suy không giới hạn.

Giới hạn có thể là một bề mặt theo nhiều biến: N, row width, cardinality, skew và concurrency. Báo rõ chiều nào đã thử.

### 16.4. Dự phòng capacity

Nếu mức cao nhất đạt được là 2.000 record/giây ở workload hiện tại, chưa nên suy ra 2.000 là mức cam kết an toàn cho mọi thời điểm. Cần xét biến động, growth, failover, bảo trì, chia sẻ tài nguyên và độ không chắc chắn.

Tỷ lệ dự phòng phải xuất phát từ yêu cầu của sản phẩm và bằng chứng; không áp một con số mặc định cho mọi pipeline. Dự phòng CPU không thay thế dự phòng disk hoặc retention nguồn.

## 17. Ví dụ so sánh hai phương án bằng số liệu giả định

Giữ cùng workload 100 triệu sự kiện, cùng snapshot, hợp đồng kiểm tra và cache policy. Mỗi run giả định giữ 32 vCPU worker trong toàn khoảng đo; tài nguyên driver được báo riêng trong hồ sơ thí nghiệm.

| Lần đo | Baseline A, giây | Candidate B, giây |
|---:|---:|---:|
| 1 | 720 | 590 |
| 2 | 735 | 610 |
| 3 | 710 | 600 |
| 4 | 760 | 605 |
| 5 | 725 | 595 |

Giả định cả mười run đều đúng dữ liệu và không vi phạm tài nguyên đã kiểm tra.

| Metric mô tả | A | B |
|---|---:|---:|
| Min, giây | 710 | 590 |
| Median, giây | 725 | 600 |
| Max, giây | 760 | 610 |
| Mean, giây | 730 | 600 |
| Throughput theo median, record/giây | 137.931,03 | 166.666,67 |
| Allocated vCPU-giờ theo median | 6,4444 | 5,3333 |

So sánh theo median:

~~~text
speedup = 725 / 600 ≈ 1,2083 lần
giảm thời gian = (725 - 600) / 725 ≈ 17,24%
tăng throughput = (166.666,67 / 137.931,03) - 1 ≈ 20,83%
~~~

Hai tỷ lệ phần trăm khác nhau vì mẫu số khác. Không nói giảm thời gian 20,83%.

Với cùng tài nguyên cố định, allocated vCPU-giờ giảm tương ứng thời gian. Đây chưa là chi phí tiền thực tế: còn giá máy, driver, memory, storage, request, I/O, network và mô hình tính phí.

Kết luận có phạm vi: B nhanh hơn theo median trong năm cặp quan sát giả định này; cả năm duration của B nhỏ hơn 900 giây. Chưa có bằng chứng cho p95 vận hành dài hạn, concurrency hai run, workload khác hoặc cache chưa thử.

Một phương án có median tốt hơn nhưng một số run sai dữ liệu không được xếp là phương án đạt. Không bù lỗi dữ liệu bằng throughput.

## 18. Mã Python tổng hợp kết quả benchmark

Đoạn Python 3.11 sau dùng thư viện chuẩn và dữ liệu giả định ở phần trước. Nó không chạy pipeline và không đo tài nguyên máy hiện tại. Mục đích là minh họa cách không làm biến mất các run thất bại hoặc dữ liệu còn thiếu khi tổng hợp.

Các trường correctness_ok và resource_ok phải đến từ kiểm tra có bằng chứng. Không tự điền True chỉ vì không có exception.

~~~python
from __future__ import annotations

from dataclasses import dataclass
from statistics import mean, median
from typing import Literal


Status = Literal["COMPLETED", "ERROR", "TIMEOUT", "CANCELLED"]


@dataclass(frozen=True)
class Run:
    run_id: str
    status: Status
    elapsed_seconds: float | None
    correctness_ok: bool | None
    resource_ok: bool | None
    reserved_vcpu: float
    allocated_seconds: float
    input_rows: int


def summarize(
    runs: list[Run],
    planned_runs: int,
    deadline_seconds: float,
) -> dict:
    if planned_runs < 1 or deadline_seconds <= 0:
        raise ValueError("Invalid benchmark contract")
    if len({run.run_id for run in runs}) != len(runs):
        raise ValueError("Duplicate run_id")

    allowed_statuses = {
        "COMPLETED", "ERROR", "TIMEOUT", "CANCELLED"
    }
    for run in runs:
        if run.status not in allowed_statuses:
            raise ValueError("Invalid status")
        if run.reserved_vcpu < 0 or run.allocated_seconds < 0:
            raise ValueError("Invalid allocation")
        if run.input_rows < 0:
            raise ValueError("Invalid input count")
        if run.status == "COMPLETED":
            if (
                run.elapsed_seconds is None
                or run.elapsed_seconds <= 0
            ):
                raise ValueError("Completed run needs valid duration")

    completed = [r for r in runs if r.status == "COMPLETED"]
    durations = [r.elapsed_seconds for r in completed]
    duration_stats = None
    if durations:
        duration_stats = {
            "count": len(durations),
            "min_seconds": min(durations),
            "median_seconds": median(durations),
            "mean_seconds": mean(durations),
            "max_seconds": max(durations),
        }

    # Chỉ gọi throughput của một run là hợp lệ về dữ liệu
    # khi correctness đã được xác nhận.
    correct_completed = [
        r for r in completed if r.correctness_ok is True
    ]
    throughputs = [
        r.input_rows / r.elapsed_seconds
        for r in correct_completed
    ]

    known_failure = (
        any(r.status != "COMPLETED" for r in runs)
        or any(r.correctness_ok is False for r in runs)
        or any(r.resource_ok is False for r in runs)
        or any(
            r.elapsed_seconds > deadline_seconds
            for r in completed
        )
    )
    incomplete_evidence = (
        len(runs) != planned_runs
        or any(r.correctness_ok is None for r in runs)
        or any(r.resource_ok is None for r in runs)
    )

    if known_failure:
        observed_gate = "FAIL"
    elif incomplete_evidence:
        observed_gate = "UNKNOWN"
    else:
        observed_gate = "PASS"

    return {
        "planned_runs": planned_runs,
        "recorded_runs": len(runs),
        "status_counts": {
            status: sum(r.status == status for r in runs)
            for status in sorted(allowed_statuses)
        },
        "correctness_failures": sum(
            r.correctness_ok is False for r in runs
        ),
        "resource_failures": sum(
            r.resource_ok is False for r in runs
        ),
        "runs_with_unknown_evidence": sum(
            r.correctness_ok is None or r.resource_ok is None
            for r in runs
        ),
        "deadline_violations_among_completed": sum(
            r.elapsed_seconds > deadline_seconds
            for r in completed
        ),
        # Gồm mọi run COMPLETED, kể cả run sai dữ liệu.
        "duration_stats_completed": duration_stats,
        "median_logical_rows_per_second_correct_runs": (
            median(throughputs) if throughputs else None
        ),
        # Bao gồm allocation của cả run lỗi/timeout nếu có.
        "total_allocated_vcpu_hours_recorded": sum(
            r.reserved_vcpu * r.allocated_seconds / 3600
            for r in runs
        ),
        "observed_run_gate": observed_gate,
        "long_term_slo_certified": False,
    }


def make_example(prefix: str, seconds: list[int]) -> list[Run]:
    return [
        Run(
            run_id=f"{prefix}-{index}",
            status="COMPLETED",
            elapsed_seconds=float(duration),
            correctness_ok=True,
            resource_ok=True,
            reserved_vcpu=32,
            allocated_seconds=float(duration),
            input_rows=100_000_000,
        )
        for index, duration in enumerate(seconds, start=1)
    ]


def demo() -> None:
    baseline = make_example("A", [720, 735, 710, 760, 725])
    candidate = make_example("B", [590, 610, 600, 605, 595])

    a = summarize(baseline, planned_runs=5, deadline_seconds=900)
    b = summarize(candidate, planned_runs=5, deadline_seconds=900)

    assert a["observed_run_gate"] == "PASS"
    assert b["observed_run_gate"] == "PASS"
    assert a["duration_stats_completed"]["median_seconds"] == 725
    assert b["duration_stats_completed"]["median_seconds"] == 600

    # Không gán duration hoàn tất giả cho một run timeout.
    with_timeout = candidate + [
        Run(
            run_id="B-timeout",
            status="TIMEOUT",
            elapsed_seconds=None,
            correctness_ok=None,
            resource_ok=None,
            reserved_vcpu=32,
            allocated_seconds=900,
            input_rows=100_000_000,
        )
    ]
    timeout_summary = summarize(
        with_timeout, planned_runs=6, deadline_seconds=900
    )
    assert timeout_summary["observed_run_gate"] == "FAIL"
    assert timeout_summary["status_counts"]["TIMEOUT"] == 1
    assert timeout_summary["duration_stats_completed"]["count"] == 5

    unknown_run = Run(
        run_id="unknown-resource",
        status="COMPLETED",
        elapsed_seconds=600,
        correctness_ok=True,
        resource_ok=None,
        reserved_vcpu=32,
        allocated_seconds=600,
        input_rows=100_000_000,
    )
    unknown_summary = summarize(
        [unknown_run], planned_runs=1, deadline_seconds=900
    )
    assert unknown_summary["observed_run_gate"] == "UNKNOWN"

    print(a)
    print(b)
    print(timeout_summary)
    print(unknown_summary)


if __name__ == "__main__":
    demo()
~~~

Các assertion là kết quả kỳ vọng khi người học thực hành, không phải báo cáo đã thực thi.

### 18.1. Ngữ nghĩa của gate trong ví dụ

observed_run_gate áp dụng cho tập run được ghi và hợp đồng đơn giản “mọi run dự kiến hoàn tất trong 900 giây, đúng dữ liệu, đúng tài nguyên”.

Nó không:

- Chứng nhận SLO dài hạn.
- Tính khoảng tin cậy.
- Suy ra thiếu tài nguyên khi chỉ có duration cao.
- Tự xác minh dữ liệu hoặc metric tài nguyên.
- Thay thế việc kiểm tra số lần đo, workload và cache policy tương thích.

Trong mô hình allocation của code, reserved_vcpu cố định suốt allocated_seconds. Nếu autoscaling, cần đưa tích phân tài nguyên thực vào hồ sơ thay vì ép thành một giá trị cố định không đúng.

Metric tổng vCPU-giờ gồm cả run timeout, nhưng throughput chỉ báo cho những run hoàn tất và đã xác nhận đúng dữ liệu. Hai phạm vi được ghi rõ; không chia tổng record thành công cho thời gian chỉ của các run nhanh rồi gọi là hiệu quả toàn chiến dịch.

### 18.2. Đo thời gian thực bằng đồng hồ đơn điệu

Trong harness thực tế, có thể dùng time.perf_counter để đo khoảng thời gian cục bộ. Điểm bắt đầu và kết thúc vẫn phải theo hợp đồng; nếu hàm gọi chỉ submit job rồi trả ngay, duration đó là thời gian submit.

Đối với job từ xa:

1. Ghi thời điểm đủ điều kiện hoặc nhận yêu cầu.
2. Submit với run_id và snapshot cố định.
3. Theo dõi trạng thái tới khi candidate được kiểm tra và publish.
4. Xử lý timeout, lỗi và hủy như các kết quả riêng.
5. Lấy metric engine, scheduler và tài nguyên theo cùng run_id.

Không dùng thời gian của câu lệnh submit để đại diện cho toàn job bất đồng bộ.

## 19. Khối lượng lớn, soak và giới hạn không phải CPU

### 19.1. Lịch sử ở đích

Một pipeline merge có thể nhanh với 1 triệu dòng mới nhưng chậm dần khi bảng đích tăng từ 10 triệu lên 10 tỷ dòng.

Ma trận cần giữ riêng:

- Số dòng mới mỗi run.
- Kích thước lịch sử.
- Phân vùng và khả năng pruning.
- Tỷ lệ cập nhật so với insert.
- Số file và trạng thái compaction.
- Metadata hoặc index liên quan.
- Thời gian maintenance có nằm trong lịch phục vụ không.

Nếu benchmark bỏ qua compaction cần thiết, cần báo rõ chi phí đó được chuyển sang đâu. Không làm output có quá nhiều file rồi chỉ đo thời gian ghi ban đầu.

### 19.2. Số object và metadata

Một dataset có cùng số byte nhưng số file tăng gấp 100 có thể thay đổi planning và commit đáng kể. Một catalog chứa rất nhiều partition có thể tạo giới hạn trước khi CPU xử lý dữ liệu bão hòa.

Thử riêng:

- File nhỏ nhiều.
- Partition rỗng hoặc phân bố không đều.
- Số bảng/model lớn.
- Manifest lớn.
- Schema nhiều cột.
- Thao tác listing và thống kê.

Không gọi một bài test đọc một file lớn là bằng chứng xử lý tốt hàng triệu object nhỏ.

### 19.3. Soak test và xu hướng theo thời gian

Soak test nên đủ dài cho cơ chế cần quan sát: vòng đời executor, refresh token, rollover log, maintenance, retention hoặc cửa sổ state.

Theo dõi xu hướng:

- Heap/RSS sau mỗi chu kỳ và mức nền sau GC.
- Số connection, file descriptor, thread.
- Local disk và file tạm.
- State store, checkpoint hoặc metadata.
- Latency theo thời gian và backlog.
- Throughput nguồn/đích, retry và throttling.
- Chi phí tích lũy.

Không gọi RAM tăng là rò rỉ chỉ từ một đồ thị ngắn. Cache, state hợp lệ hoặc workload tăng cũng có thể làm RAM tăng. Cần so theo cùng tải và vòng đời đối tượng; ngược lại, một test kết thúc trước khi tài nguyên cạn chưa chứng minh không có rò rỉ.

### 19.4. State lớn trong streaming

Tải không chỉ là record/giây. State phụ thuộc cardinality khóa, cửa sổ, watermark, dữ liệu đến muộn và thời gian giữ trạng thái.

Một luồng 10.000 record/giây trên 100 khóa khác với cùng tốc độ trên hàng triệu khóa mới mỗi giờ. Thử phân bố late event và mức tăng state cần thiết, đo checkpoint, restore và thời gian restart.

Không giảm retention hoặc watermark chỉ để state nhỏ hơn mà bỏ qua thay đổi ý nghĩa nghiệp vụ. Mọi thay đổi như vậy cần kiểm tra kết quả được phép loại và dữ liệu đến muộn.

## 20. Tải đỉnh, gián đoạn và xử lý backlog

Một pipeline vừa đủ xử lý tải bình thường có thể không bắt kịp sau outage.

Ví dụ độc lập với workload batch:

- Nguồn tới đều 10.000 record/giây.
- Pipeline dừng xử lý trong 10 phút.
- Backlog mới là 6.000.000 record.
- Khi phục hồi, năng lực xử lý duy trì là 15.000 record/giây.
- Nguồn vẫn tiếp tục tạo 10.000 record/giây.

Trong mô hình ổn định:

~~~text
backlog = 10.000 × 600 = 6.000.000
net_drain_rate = 15.000 - 10.000 = 5.000 record/giây
drain_time = 6.000.000 / 5.000 = 1.200 giây = 20 phút
~~~

Từ lúc gián đoạn bắt đầu tới khi bắt kịp là 30 phút theo các giả định, chưa tính độ trễ khởi động hoặc biến động.

Nếu năng lực phục hồi chỉ bằng tốc độ tới, backlog không giảm trong mô hình này. Nếu thấp hơn, backlog tiếp tục tăng.

### 20.1. Thí nghiệm phục hồi cần đo gì?

1. Tải nguồn trước gián đoạn.
2. Lượng dữ liệu thực sự được giữ lại và có thể replay.
3. Thời gian pipeline dừng.
4. Thời gian cấp lại tài nguyên.
5. Throughput xử lý và throughput logic hoàn tất sau phục hồi.
6. Độ dốc backlog.
7. Thời gian trở về ngưỡng latency mục tiêu.
8. Tính đúng sau replay và idempotency.
9. Retention còn lại của nguồn.
10. Tài nguyên và quota trong giai đoạn rút backlog.

Không chỉ đo “job đã chạy trở lại”. Cần chứng minh đã xử lý đủ dữ liệu bị chậm và dữ liệu mới trong thời hạn.

### 20.2. Hạ tải và hồi phục

Stress test có thể làm queue, disk hoặc connection tích lũy. Sau khi giảm tải, cần quan sát hệ có tự trở lại trạng thái ổn định không, hay còn retry storm và backlog kéo dài.

Nếu mỗi request timeout kích hoạt nhiều retry, tải thực lên dependency có thể lớn hơn tải nghiệp vụ. Giữ cả số thao tác logic và số attempt vật lý để hiểu khuếch đại tải.

Một thí nghiệm vượt giới hạn phải có điểm dừng theo quota, disk, lỗi hoặc thời gian đã chốt. Mục tiêu là xác định hành vi suy giảm và phục hồi, không chỉ tìm cách làm hệ thống dừng.

## 21. Quy trình thực hiện một chiến dịch benchmark

### Bước 1: xác định quyết định cần đưa ra

Ví dụ:

- Có đủ năng lực cho dữ liệu tăng gấp đôi không?
- Có thể giảm memory mà vẫn đạt hạn không?
- Có thể chạy backfill cùng luồng hằng ngày không?
- Phương án tối ưu có cải thiện end-to-end trong ngân sách không?

Một benchmark tốt phục vụ một quyết định cụ thể, không chỉ tạo một con số nhanh.

### Bước 2: chốt hợp đồng và ma trận

Chọn workload, biến độc lập, metric, tiêu chí đúng, điều kiện PASS/FAIL và giới hạn tài nguyên. Ưu tiên các tình huống rủi ro cao và đại diện cho mục tiêu.

Không cần chạy mọi tổ hợp của mọi biến. Có thể dùng baseline để tìm vùng nhạy cảm rồi mở rộng quanh vùng đó, với quyết định được ghi lại.

### Bước 3: chuẩn bị fixture và harness

Tạo dữ liệu trước, xác thực manifest, kiểm tra generator không phải bottleneck và liên kết các metric với run_id.

Chạy một smoke test nhỏ để phát hiện query sai, output path sai hoặc bộ đo chỉ đo submit. Smoke test chỉ xác minh cơ chế, chưa xác nhận performance trên dữ liệu lớn.

### Bước 4: chạy baseline và phép đo chính

Áp dụng warm-up/cache policy, giữ thứ tự chạy theo kế hoạch và ghi toàn bộ kết quả. Không đổi cấu hình giữa run mà không gắn một experiment revision mới.

### Bước 5: phân tích bottleneck

Dùng timeline và metric để tạo giả thuyết. Xác nhận chỗ nào nằm trên đường găng và tài nguyên nào đang giới hạn.

Không tối ưu một stage chiếm 5% thời gian rồi kỳ vọng pipeline nhanh gấp đôi. Tác động bị giới hạn bởi phần công việc có thể thay đổi.

### Bước 6: thay đổi và đối chiếu

Giữ đúng phạm vi công việc. Kiểm tra output trước khi dùng duration để so sánh. Báo cả giá trị tuyệt đối, tỷ lệ và tài nguyên.

### Bước 7: kiểm tra điều kiện chưa được bao phủ

Một phương án tốt ở một run cần được đánh giá thêm nếu quyết định yêu cầu concurrency, skew, lịch sử hoặc cache state chưa thử. Không lặp vô hạn các phép đo đã đạt nếu không có câu hỏi mới.

### Bước 8: báo cáo và giữ artifact

Giữ manifest, cấu hình, plan, event log, metric và dữ liệu kết quả cần thiết. Dọn namespace thí nghiệm theo danh tính run và thời hạn lưu trữ, sau khi không còn attempt đang dùng.

## 22. Báo cáo, quyết định và các giới hạn bằng chứng

Một mẫu báo cáo cho số liệu giả định A/B:

~~~yaml
benchmark_id: events-daily-v1
evidence_type: illustrative_not_executed
workload:
  snapshot: events-s100
  input_rows: 100000000
  hot_tenant_fraction: 0.4
  expected_amount_minor: 149500000000
  amount_unit: dong
  currency: VND
measurement:
  start: eligible_for_execution
  end: validated_candidate_published
  measured_repetitions_per_variant: 5
  cache_policy: same_declared_policy_for_A_and_B
allocation_model:
  worker_vcpu_per_run: 32
  worker_vcpu_reserved_for_entire_measured_interval: true
results:
  baseline_A:
    durations_seconds: [720, 735, 710, 760, 725]
    median_seconds: 725
  candidate_B:
    durations_seconds: [590, 610, 600, 605, 595]
    median_seconds: 600
  median_time_reduction_percent: 17.2414
  median_throughput_increase_percent: 20.8333
  all_illustrative_runs_correct: true
scope_of_conclusion:
  observed_single_run_comparison: favorable_to_B
  long_term_p95_slo: not_certified
  two_concurrent_runs: not_demonstrated
  other_data_distributions: not_demonstrated
~~~

Báo cáo thực phải thay các nhãn giả định bằng bằng chứng đã đo, mô tả cache cụ thể, runtime, tài nguyên hiệu lực và vị trí artifact. Không điền tên snapshot hoặc số lượng vào báo cáo rồi coi đó là proof snapshot đã tồn tại.

### 22.1. Trạng thái đánh giá

| Trạng thái | Ý nghĩa |
|---|---|
| PASS trong phạm vi | Có đủ bằng chứng cho các điều kiện bắt buộc đã chọn |
| FAIL | Có điều kiện bắt buộc đã đo và không đạt |
| UNKNOWN hoặc INCONCLUSIVE | Thiếu metric, không đạt tải dự kiến hoặc phạm vi chưa được thực hiện |
| ERROR | Harness hoặc phép đo không hoàn thành hợp lệ |

Một kết quả duration tốt với resource metric thiếu chưa chứng minh đạt giới hạn RAM hoặc disk. Nếu giới hạn đó là bắt buộc, kết luận tổng thể cần thể hiện khoảng trống.

### 22.2. Quyết định thực tế

Có thể chấp nhận B cho thử nghiệm tiếp nếu nó đúng và nhanh hơn trong phạm vi đã đo, đồng thời vẫn giữ giới hạn “chưa chứng minh concurrency”. Nếu quyết định triển khai yêu cầu concurrency hai run, phần đó còn là nghĩa vụ cần hoàn thành.

Đừng mở rộng kết luận từ “100 triệu record của snapshot này trên cấu hình này” sang “mọi pipeline 100 triệu record đều chạy dưới 10 phút”.

### 22.3. Chi phí và hiệu quả

Một mô hình chi phí tổng có thể gồm:

~~~text
compute + memory + storage + I/O/request + network
+ chi phí dịch vụ quản lý liên quan
~~~

Dùng giá và đơn vị tính phí thực tế tại thời điểm quyết định. Không lấy vCPU-giờ như một số tiền hoặc bỏ qua tài nguyên bị tính phí khi job đang queue nếu nền tảng vẫn giữ cluster.

Chi phí trên một triệu record đúng và được publish có thể giúp so sánh. Mẫu số phải là công việc nghiệp vụ hợp lệ, không phải record bị đọc lại do retry hoặc dữ liệu sai.

## 23. Runbook khi benchmark không đạt

### Bước 1: xác nhận phép đo hợp lệ

Kiểm tra ranh giới thời gian, snapshot, số record thực xử lý, cấu hình hiệu lực và tải thực do generator phát ra.

Nếu bộ tạo tải chỉ phát 60% mức yêu cầu, chưa thể kết luận hệ đạt mức tải đầy đủ. Nếu timer chỉ đo submit, cần sửa phép đo trước khi phân tích performance.

### Bước 2: kiểm tra tính đúng

Nếu output sai, phân loại trước:

- Thiếu hoặc thừa record.
- Khóa trùng.
- Tổng đúng nhưng từng nhóm sai.
- Sai ngày, timezone hoặc scope.
- Candidate dở dang được publish.
- Validation hoặc thao tác bắt buộc bị bỏ khỏi đường chạy.

Kết quả sai không được dùng làm phương án tối ưu đạt yêu cầu. Có thể giữ duration để điều tra, nhưng phải gắn trạng thái dữ liệu sai.

### Bước 3: tách queue, engine và publish

Một run chậm có thể do:

~~~text
queue tăng
hoặc
planning/listing tăng
hoặc
compute/shuffle tăng
hoặc
write/commit tăng
hoặc
validation tăng
~~~

So timeline thay vì chỉ nhìn tổng. Xác định phần nào tăng so với baseline và có nằm trên đường găng không.

### Bước 4: tạo giả thuyết từ metric

| Quan sát | Kiểm tra tiếp |
|---|---|
| Queue tăng khi có backfill | Quota, priority, slot và admission control |
| Driver bận, executor ít việc | File count, planning, metadata, collect và commit |
| Một task kéo dài | Phân bố partition, skew, retry và dữ liệu của task |
| CPU cao, disk/mạng chưa bão hòa | Tính toán, serialization, UDF và vectorization |
| CPU thấp, disk latency cao | Scan, spill, storage và cạnh tranh I/O |
| RSS tới giới hạn nhưng heap còn thấp | Off-heap, Python process, native buffer, container limit |
| Throughput đi ngang, đích throttling | Writer concurrency, quota và backpressure |
| Đầu ra tăng bất thường | Join cardinality, duplicate và retry không idempotent |
| Nhiều task ngắn | Partition/file nhỏ và overhead lập lịch |
| Soak chậm dần | State, cache, connection, disk, maintenance và workload drift |

Không đổi nhiều tham số ngay khi thấy một metric cao. Chọn phép thử đủ để bác bỏ hoặc củng cố giả thuyết.

### Bước 5: thay đổi có phạm vi và đo lại

Ví dụ:

- Giảm dữ liệu scan bằng predicate đúng.
- Sửa join không đúng cardinality.
- Điều chỉnh partition theo metric.
- Giảm overhead file nhỏ bằng layout phù hợp.
- Thay UDF bằng biểu thức engine nếu giữ đúng ngữ nghĩa.
- Thay chính sách concurrency để bảo vệ đích.
- Cấp thêm tài nguyên khi bằng chứng cho thấy tài nguyên đó là giới hạn.

Không loại bỏ dữ liệu hoặc giảm mức kiểm tra chỉ để thời gian xuống dưới ngưỡng mà không thay hợp đồng được chấp thuận.

### Bước 6: xác minh tác động ngoài stage đã tối ưu

Một thay đổi có thể:

- Giảm compute nhưng tăng chi phí đọc downstream.
- Giảm số file nhưng làm writer thành điểm nghẽn.
- Tăng throughput nhưng tăng p99 hoặc queue.
- Giảm memory nhưng tăng spill vượt disk.
- Đạt single-run nhưng không đạt concurrency.
- Đạt warm run nhưng không đạt fresh application.

Kết quả cuối phải theo hợp đồng end-to-end, không chỉ một metric cục bộ.

## 24. Bài tập thực hành

Các bài 1–8 dùng workload và số liệu giả định của bài. Các biến thể sau đó là độc lập, không cộng vào dữ liệu chính.

1. Với N=100.000.000, tính tổng amount, số record tenant 0 và số record không thuộc tenant 0.
2. Một run mất 120 giây chờ và 600 giây từ bắt đầu thực thi tới publish. Tính pipeline_elapsed và throughput logic trên toàn khoảng.
3. Snapshot có 80 GiB byte lưu trữ và run trên hoàn tất trong 720 giây. Tính throughput tương đương theo byte. Vì sao không gọi đó là băng thông disk tức thời?
4. Từ năm duration A và B, tính median, phần trăm giảm thời gian và tăng throughput theo median.
5. Nếu 32 vCPU được giữ cố định trong 720 giây, tính allocated vCPU-giờ. Đây có phải CPU time đã tiêu thụ không?
6. Baseline có tenant 0 chứa 40% record. Tại sao chưa đủ kết luận một task xử lý 40% toàn bộ chi phí?
7. Hai cấu hình đều có count và tổng amount đúng. Một cấu hình tráo amount giữa hai tenant. Kiểm tra nào còn cần?
8. Candidate B có năm run thành công như bảng, sau đó thêm một run timeout ở 900 giây. Có được xóa timeout và tiếp tục nói toàn bộ sáu run đạt không?

Các bài sau dùng dữ kiện riêng:

9. Bộ tạo tải dự kiến 2.000 record/giây, thực gửi 1.200; đích hoàn tất 1.190. Có bằng chứng đích đạt 2.000 không? Cần báo các metric nào?
10. Hai run dùng tối đa 32 vCPU worker và 128 GiB worker mỗi run, cùng driver 8 GiB mỗi run. Tính nhu cầu tối đa tổng cộng nếu tất cả cùng được cấp đầy đủ; không cộng driver vào worker limit.
11. Cùng workload chạy 900 giây trên 16 vCPU và 600 giây trên 32 vCPU. Tính speedup, parallel efficiency và allocated vCPU-giờ cho mỗi phương án.
12. Ba stage có p95 lần lượt 10, 20 và 30 giây. Có suy ra p95 end-to-end=60 giây không? Cần dữ liệu nào?
13. Một job chỉ gọi explain trên DataFrame rồi dừng timer. Nó đã đo toàn bộ pipeline Spark chưa? Thay action nào phù hợp khi mục tiêu là ghi và publish dữ liệu?
14. Tải đến 10.000 record/giây, outage 10 phút, năng lực phục hồi 15.000 record/giây. Tính backlog và thời gian rút backlog khi dữ liệu mới vẫn tới.
15. Một soak test lấy mẫu RAM mỗi 30 giây và thấy peak 120 GiB dưới limit 128 GiB. Có đủ chứng minh không bao giờ vượt limit không?
16. Một snapshot giữ nguyên số record nhưng số file tăng gấp 100. Thiết kế các metric để phân biệt overhead metadata với compute.
17. Một model incremental nhanh khi đích rỗng. Thiết kế ma trận để kiểm tra tác động của lịch sử lớn và tỷ lệ update.
18. Viết một kết luận ngắn cho A/B, nêu rõ điều đã được minh họa và ít nhất ba điều chưa được chứng minh.

Bài mở rộng: thiết kế một benchmark cho pipeline của bạn gồm workload, cache policy, oracle, giới hạn tài nguyên, concurrency, điều kiện dừng và artifact cần giữ. Chọn một giả thuyết tối ưu duy nhất để kiểm tra trước.

## 25. Hướng tự đối chiếu bài tập

### Bài 1–5: công thức cơ bản

1. Tổng amount=149.500.000.000 đồng; tenant 0 có 40.000.000 record; phần còn lại 60.000.000 record.
2. pipeline_elapsed=720 giây. Throughput=100.000.000/720≈138.888,89 record/giây.
3. 80/720≈0,1111 GiB/giây. Đây là byte đầu vào trên toàn thời gian pipeline, gồm chờ và các bước không đọc disk; không phải phép đo tức thời của thiết bị.
4. Median A=725, B=600 giây. Giảm thời gian≈17,24%; tăng throughput≈20,83%. Không đổi mẫu số của hai tỷ lệ.
5. 32×720/3600=6,4 vCPU-giờ cấp phát theo mô hình. CPU time tiêu thụ cần metric thực, không suy ra từ allocation.

### Bài 6–10: grain, lỗi và tải thực

6. Partial aggregation có thể giảm dữ liệu hot key trước shuffle. Cần quan sát số byte/record sau các bước, phân bố task và critical path; phép join hoặc xử lý theo nhóm khác có thể tạo hành vi khác.
7. Cần đối chiếu kết quả từng tenant hoặc cơ chế oracle đủ sâu. Count và tổng toàn cục chỉ bảo vệ một số bất biến.
8. Không. Phải giữ một timeout và trạng thái sáu run. Duration hoàn tất chưa biết cho run đó; nó không phải một run hoàn tất 900 giây. Theo gate “mọi run hoàn tất đúng hạn”, tập sáu run không đạt.
9. Không. Báo tải dự kiến, thực phát, được chấp nhận, hoàn tất, lỗi, queue và năng lực generator. Cần giải thích khoảng thiếu 800 record/giây chưa phát trước khi suy ra capacity đích.
10. Tổng worker tối đa 64 vCPU và 256 GiB; driver tổng 16 GiB. Chưa có dữ kiện số vCPU driver nên không suy ra tổng vCPU cả hệ thống.

### Bài 11–15: scaling và giới hạn đo

11. Speedup=1,5; parallel efficiency=75%. 16 vCPU dùng 4 vCPU-giờ; 32 vCPU dùng khoảng 5,333 vCPU-giờ theo khoảng cấp phát giả định. Nhanh hơn không đồng nghĩa ít tài nguyên cấp phát hơn.
12. Không. Cần latency end-to-end từng đơn vị công việc hoặc dữ liệu có thể tái dựng phân bố chung đúng ranh giới. Cộng percentile của các stage không tạo percentile tổng.
13. Chưa. explain mô tả plan; nó không thực thi toàn bộ công việc dữ liệu. Cần chạy action thực của pipeline, chẳng hạn ghi candidate với schema/format yêu cầu, chờ hoàn tất validation và publish theo hợp đồng.
14. Backlog=6.000.000 record; tốc độ rút ròng=5.000 record/giây; thời gian rút=1.200 giây, tức 20 phút sau phục hồi theo mô hình ổn định. Tổng từ đầu outage tới bắt kịp là 30 phút nếu bỏ qua overhead khác.
15. Chưa. Mẫu thưa có thể bỏ đỉnh ngắn, còn metric có thể không bao gồm mọi bộ nhớ thuộc container. Cần biết ngữ nghĩa, độ phân giải, peak runtime/container, OOM và khoảng dự phòng theo workload.

### Bài 16–18: thiết kế và diễn giải

16. Giữ dữ liệu logic tương đương, đo file count, phân bố file size, listing/planning time, thời gian tới stage đầu, CPU driver, input bytes, task count và execution duration. So sánh các khoảng đo để tìm phần tăng.
17. Giữ lượng dữ liệu mới cố định, tăng kích thước lịch sử; thử các tỷ lệ insert/update, phạm vi partition và trạng thái layout/index. Đo scan, plan, lock, write/merge và end-to-end; luôn kiểm tra tính đúng sau cập nhật.
18. Ví dụ: “Trong năm lần đo giả định trên cùng snapshot và chính sách đo, B có median 600 giây so với 725 giây của A, giảm 17,24%, với giả định các kiểm tra dữ liệu và tài nguyên đều đạt. Chưa chứng nhận p95 dài hạn, hai run đồng thời hoặc các phân bố dữ liệu/cache khác.”

## 26. Mẫu thiết kế benchmark cho một sản phẩm dữ liệu

~~~text
Quyết định:
  Cần chọn cấu hình, xác định capacity hay kiểm tra tăng trưởng?

Workload:
  Snapshot, scope, số record, byte và thời gian nghiệp vụ là gì?
  Row width, cardinality, skew, file và partition được mô tả ra sao?
  Synthetic khác workload thực ở những điểm nào?

Công việc bắt buộc:
  Đọc, transform, join, write, validate và publish gồm những gì?
  Đích đã có bao nhiêu lịch sử?

Oracle:
  Khóa, count, tổng và kết quả chi tiết kỳ vọng là gì?
  Kiểm tra nào nằm trong thời gian phục vụ?

Ranh giới đo:
  Bắt đầu và kết thúc ở đâu?
  Queue, startup, retry và truyền tới consumer có được tính không?

Tài nguyên:
  CPU, RAM, driver, disk, network và quota nguồn/đích là gì?
  Giới hạn là mỗi run hay tổng nhiều run?
  Allocation thay đổi theo thời gian được tính thế nào?

Kịch bản:
  N, concurrency, arrival rate, skew và cache state nào cần thử?
  Có soak, spike và phục hồi backlog không?

Phương pháp:
  Warm-up, thứ tự A/B và số lần lặp là gì?
  Tiêu chí loại run và xử lý timeout được định trước thế nào?
  Generator có phát đủ tải không?

Kết luận:
  Điều kiện nào PASS, FAIL, UNKNOWN hoặc ERROR?
  Quyết định nào được hỗ trợ?
  Điều gì chưa được chứng minh?

Artifact:
  Manifest, code, config, plan, event log và metric lưu ở đâu?
  Mỗi artifact liên kết với run_id và snapshot bằng cách nào?
~~~

Mẫu giúp tránh hai kết luận thường gặp: chỉ báo số giây mà không biết công việc đã làm, hoặc chỉ báo cấu hình lớn mà không biết tài nguyên đó có được sử dụng hiệu quả hay không.

## 27. Ghi nhớ và tài liệu tham khảo

Đánh giá hiệu năng cần **workload đúng, ranh giới đo rõ, kết quả dữ liệu đúng và tài nguyên được quan sát**. Một số throughput cao không có ý nghĩa nếu generator không phát đủ tải, record bị bỏ hoặc candidate chưa được publish.

Trong tình huống học tập, cùng 100 triệu sự kiện có thể tạo chi phí khác nhau khi đổi skew, cardinality, layout, lịch sử hoặc concurrency. Năm số duration A/B cho thấy cách so sánh, không phải một benchmark đã thực thi hoặc chứng nhận năng lực dài hạn.

Các tài liệu kỹ thuật tham khảo:

- [Spark 3.5.8 — Performance Tuning](https://spark.apache.org/docs/3.5.8/sql-performance-tuning.html): các cơ chế tối ưu SQL và AQE.
- [Spark 3.5.8 — Monitoring and Instrumentation](https://spark.apache.org/docs/3.5.8/monitoring.html): metric và event log.
- [PostgreSQL 16 — Using EXPLAIN](https://www.postgresql.org/docs/16/using-explain.html): cách đọc plan và giới hạn phép đo.
- [PostgreSQL 16 — EXPLAIN](https://www.postgresql.org/docs/16/sql-explain.html): các tùy chọn và hành vi thực thi.
- [Grafana k6 — Open and closed models](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/open-vs-closed/): mô hình tạo tải.
- [Grafana k6 — Dropped iterations](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/dropped-iterations/): nhận biết công việc không được phát theo kế hoạch.

Các threshold, snapshot, ma trận và chính sách trong bài là thiết kế học tập. Khi áp dụng thực tế, chúng cần được gắn với mục tiêu phục vụ, hạn tài nguyên và đặc tính dữ liệu của sản phẩm cụ thể.
