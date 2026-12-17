# Kiểm thử dữ liệu trễ, khởi động lại và lỗi trong quá trình ghi

## 1. Kiểm thử streaming cần điều khiển thời gian, tiến độ và điểm lỗi

Một test batch thông thường nhận input hữu hạn rồi so output. Một test streaming còn phải xác định:

```text
event xảy ra lúc nào?
được publish/đọc ở giai đoạn nào?
watermark đã tiến đến đâu?
state nào còn được giữ?
output đã commit chưa?
query lỗi trước hay sau điểm đó?
restart dùng cùng identity hay tạo query mới?
```

Nếu bỏ các yếu tố này, một test có thể pass tình cờ do tốc độ máy, file discovery hoặc cache. Một test chỉ chờ vài giây rồi xem count cũng có thể fail dù logic đúng nhưng watermark chưa đủ tiến.

Bài dùng đồng hồ đo nước M1, sự kiện có event_id, meter_id, event_time và volume_ml. Mục tiêu là tổng hợp số đo theo cửa sổ năm phút với watermark hai phút, kiểm tra restart và đánh giá lỗi ở writer.

Các dữ liệu là fixture học tập, không đo từ hệ thống thật. Code lab dành cho PySpark classic Spark 3.5.7/local mode, chưa được thực thi trên cluster trong quá trình soạn. Không dùng kết quả lab để tuyên bố đã xác minh mọi connector hoặc mọi loại crash.

## 2. Viết hợp đồng cần bảo vệ trước khi viết test

### 2.1. Input, grain và đơn vị

Trong bài:

- Một event_id là một số đo incremental volume đã ghi nhận.
- event_id duy nhất ở fixture; bài không kiểm tra dedup nghiệp vụ bằng fixture chính.
- meter_id=M1, không null.
- volume_ml là số nguyên milliliter, không null và không âm.
- event_time được parse thành timestamp, session timezone UTC.
- Tumbling windows dài năm phút.
- Watermark delay hai phút, đặt trước aggregate trên event_time.
- Append output: chỉ phát aggregate đã đủ điều kiện hoàn tất.
- Khóa kết quả: meter_id, window_start, window_end.
- Kết quả gồm sample_count và volume_ml_total.

Window dùng biên trái gồm, biên phải không gồm:

```text
[10:00,10:05) chứa 10:00:00 đến trước 10:05:00
[10:05,10:10) chứa đúng 10:05:00
```

Vì thế số đo đúng10:05 không thuộc cửa sổ đầu. Một off-by-one về biên có thể cho cùng tổng toàn hệ nhưng sai phân bố theo window.

### 2.2. Hợp đồng late data

Watermark là một giới hạn tiến độ event time để engine quản lý state/output. Nó không phải đồng hồ wall time trừ delay.

Mức delay bảo vệ dữ liệu chưa trễ quá ngưỡng theo semantics của query; dữ liệu trễ hơn không có bảo đảm luôn được giữ hoặc luôn bị loại trong mọi thời điểm/operator. [API withWatermark](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.withWatermark.html).

Test cần phân biệt:

| Tình huống | Assertion phù hợp |
|---|---|
| Out-of-order nhưng còn trong mức bảo vệ | Kết quả có đóng góp của event |
| Dữ liệu ngoài mức bảo vệ, state/window chưa xác nhận cleanup | Ghi nhận behavior, không suy universal drop |
| Window đã finalized/cleanup được chứng minh, event cũ tới sau | Kiểm tra behavior pinned runtime/plan, output và late-drop metrics |
| Không có event mới, chỉ đợi wall time | Không mặc định watermark tự tăng |
| Event timestamp hỏng quá xa tương lai | Kiểm tra quality/control tiến độ, không coi là tiến độ hợp lệ tự nhiên |

Không phát một event “tương lai rất xa” trong nguồn thật chỉ để test pass. Trong fixture, các số đo tiến độ đều là events hợp lệ được khai báo cùng toàn bộ input.

### 2.3. Restart contract

Test restart trong bài giữ nguyên:

```text
source path và các file bất biến
query logic/schema
window/watermark/output mode
checkpoint path
sink path
runtime/config liên quan state
```

Đó là resume, không phải query mới đọc lại từ đầu. Nếu test tạo checkpoint mới mỗi lần, nó không chứng minh state recovery.

Hợp đồng cần bảo vệ:

- Các số đo đã nhận trước restart vẫn góp vào aggregate.
- Không xuất hiện kết quả window trùng hoặc cộng lặp.
- Số đo mới sau restart được xử lý theo tiến độ/state đã có.
- Không coi no-output trước finalization là mất dữ liệu.
- Lỗi khác lỗi có chủ đích phải được báo rõ.

### 2.4. Writer contract

Tùy sink, “ghi xong” có thể gồm nhiều bước. Test phải nêu điểm commit/visibility và kỳ vọng retry.

Ví dụ:

```text
tạo output tạm
→ ghi dữ liệu đầy đủ
→ công bố/commit
→ callback trả thành công
→ query ghi nhận completion
```

Lỗi trước publication khác lỗi sau publication. Một test ném exception trước khi bắt đầu ghi không bao phủ lỗi partial write hoặc lost acknowledgement sau commit.

Không chọn expected output chỉ bằng giả định “query failed nên đích rỗng”.

## 3. Phân chia các tầng test

### 3.1. Test logic hữu hạn

Dùng một input batch nhỏ để kiểm tra:

- Parse timestamp/schema.
- Null/malformed/negative policy.
- Window membership và biên.
- Aggregate arithmetic.
- Projection/output schema.

Tầng này nhanh và giúp tìm lỗi biểu thức. Nó không mô phỏng watermark progression hoặc state recovery của query streaming.

Gọi withWatermark trên DataFrame batch không tạo simulator late-data streaming. Một batch aggregate toàn input thường giữ cả những events mà query streaming có thể loại theo tiến độ.

### 3.2. Test timeline của streaming query

Cần kiểm soát các giai đoạn publish:

```text
P1: input đúng thứ tự ban đầu
P2: input out-of-order còn trong budget
P3: input hợp lệ làm event-time tiến đủ để finalized windows
P4: input cũ sau finalization
P5: input hợp lệ tiếp theo để finalized window khác
```

Sau mỗi giai đoạn, đợi điều kiện hoàn tất phù hợp rồi thu progress/output. Không publish mọi file cùng lúc rồi kỳ vọng engine tự chia theo tên P1/P2.

MaxFilesPerTrigger giới hạn khối lượng file, không tự tạo đúng arrival ordering theo event_time. Khi cần ordering của fixture, chỉ publish giai đoạn tiếp sau khi giai đoạn trước đã được xử lý/quan sát.

### 3.3. Test khôi phục

Thử các ranh giới khác nhau:

| Thời điểm restart | Điều cần kiểm tra |
|---|---|
| Khi window còn mở | State cũ cộng đúng với số đo mới |
| Sau window đã output | Không phát lại aggregate thành duplicate |
| Khi batch chưa hoàn tất | Replay/state/sink cùng xử lý đúng |
| Không có input mới | Không reset tiến độ hoặc tự đọc lại raw |
| Sau một lỗi có chủ đích | Lỗi đúng điểm, restart hoàn tất và output đúng |

Stop graceful và kill/crash không là cùng loại test. Graceful stop kiểm tra resume bình thường; crash test cần failure point và evidence khác.

### 3.4. Test writer độc lập rồi tích hợp

Writer unit/component test có thể gọi một hàm với batch rows hữu hạn và batch identity cố định để kiểm tra:

- Ghi tạm không lộ ra committed reader.
- Retry cùng identity không tạo output thứ hai.
- Cùng identity khác nội dung bị phát hiện.
- Lỗi trước/sau commit tạo đúng trạng thái.
- Cleanup không xóa output đang dùng.

Sau đó integration test với foreachBatch/connector thật mới kiểm tra phối hợp engine↔sink. Một writer component pass chưa chứng minh state checkpoint hoặc source replay.

Tách tầng giúp lỗi được khoanh vùng; không thay test integration cần thiết bằng nhiều assert sao chép implementation.

## 4. Xây dựng fixture event time và arrival

### 4.1. Toàn bộ bảy số đo

Cùng ngày `2026-04-21`, UTC:

| Giai đoạn publish | event_id | event_time | volume_ml | Ý nghĩa |
|---|---|---|---:|---|
| P1 | W01 | 10:01:00 | 100 | Input ban đầu |
| P1 | W02 | 10:04:00 | 200 | Đẩy max time lên10:04 |
| P2 | W03 | 10:03:00 | 50 | Out-of-order một phút so max P1 |
| P2 | W04 | 10:05:00 | 70 | Đúng boundary cửa sổ |
| P3 | W05 | 10:13:00 | 400 | Tiến độ hợp lệ, không phải dummy row |
| P4 | W06 | 10:02:00 | 999 | Cố ý tới sau khi window cũ đã finalized |
| P5 | W07 | 10:20:00 | 500 | Tiến độ hợp lệ tiếp theo |

Mỗi giai đoạn được publish riêng và query được quan sát xong trước giai đoạn sau.

W03 tới sau W02 theo arrival nhưng event_time nhỏ hơn. W06 không phải duplicate: event_id khác, payload999 khác; mục tiêu test là late handling, không dedup.

### 4.2. Reference batch toàn input

Nếu bỏ arrival/late policy và aggregate toàn bảy events:

| Window | sample_count | volume_ml_total |
|---|---:|---:|
| [10:00,10:05) | 4 | 1.349 |
| [10:05,10:10) | 1 | 70 |
| [10:10,10:15) | 1 | 400 |
| [10:20,10:25) | 1 | 500 |
| Tổng | 7 | 2.319 |

Cửa sổ đầu gồm100+200+50+999. Đây là raw-history reference, không phải expected streaming output sau late cutoff.

Một test streaming so mọi window với bảng batch này mà bỏ late contract sẽ báo sai đối với behavior có chủ đích.

### 4.3. Các điểm tiến độ dự kiến để thiết kế test

Tính candidate max event time trừ delay:

| Sau phase | Max event time của input đã công bố | Candidate max−2 phút |
|---|---|---|
| P1 | 10:04 | 10:02 |
| P2 | 10:05 | 10:03 |
| P3 | 10:13 | 10:11 |
| P4 | Vẫn10:13 | Vẫn10:11 |
| P5 | 10:20 | 10:18 |

Bảng là kế hoạch suy luận. Actual watermark trong progress/operator cần được kiểm tra; watermark được phối hợp và dùng theo batch, không gắn cứng một số batchId với từng dòng bảng.

P3 có margin đủ xa khỏi window end10:05 và10:10. P5 có margin đủ xa khỏi end10:15. Chọn margin giúp test late/restart chính không phụ thuộc tranh luận equality của cleanup predicate.

Biên event-time10:05 được test riêng bằng W04: nó phải vào cửa sổ thứ hai, không phải cửa sổ đầu.

### 4.4. Expected của streaming contract pinned trong bài

Sau P1/P2, các cửa sổ chưa cần phát Append final rows.

Sau P3 và batch cleanup/output thích hợp:

```text
[10:00,10:05): count3, total350
[10:05,10:10): count1, total70
```

Test phải quan sát hai final rows và watermark/state phù hợp trước khi publish W06.

P4 gửi W06 lúc window đầu đã được finalized. Với query/operator Spark3.5.7 được ghim, test kiểm tra nó không sửa output cũ và có evidence late-drop, thay vì chỉ dự đoán từ wall clock.

Sau P5:

```text
[10:10,10:15): count1, total400
```

Window [10:20,10:25) có W07 nhưng chưa đạt điều kiện cuối, nên chưa xuất hiện trong Append output của test.

### 4.5. Các tổng không được trộn

Sau P5, fixture có:

```text
Raw input:              7 events, 2.319 ml
Late event W06:         1 event,    999 ml
Accepted trong contract:6 events, 1.320 ml
Finalized output:       5 events,    820 ml qua3 window rows
Còn mở:                 1 event,    500 ml trong window cuối
```

`2.319 = 999 + 820 + 500`.

Ba aggregate rows không có nghĩa ba input events. Thiếu window500 ở Append output chưa có nghĩa mất500 ml: nó còn mở theo tiến độ đã cho.

Test cần phân biệt raw, accepted, finalized và pending, không chỉ assert SUM(output)=SUM(raw).


## 5. Đồng bộ test bằng điều kiện, không bằng sleep

### 5.1. Một sleep không là processing barrier

```python
publish_data()
time.sleep(2)
assert output_count == expected
```

Code trên phụ thuộc tốc độ máy, scheduling, source discovery, I/O và commit. Nó có thể pass trên máy nhanh và fail trong CI mà không có khác biệt logic.

Thay bằng:

```text
publish input có identity rõ
→ đợi query xử lý phạm vi đó/hoàn tất run hữu hạn
→ đọc progress và sink đã commit
→ assert các bất biến của phase
```

Timeout vẫn cần để test không treo. Timeout là giới hạn chờ của harness, không phải bằng chứng watermark hoặc data semantics.

### 5.2. AvailableNow giúp một phase hữu hạn

Lab dùng một run AvailableNow cho mỗi phase đã publish, cùng checkpoint/sink để resume. Nó xử lý dữ liệu sẵn có rồi kết thúc; engine có thể chạy thêm no-data batch khi watermark tiến và cần áp dụng tiến độ trước termination.

Không suy “hết dữ liệu sẵn có” thành watermark vô cực. Window cuối của fixture vẫn mở vì event time chỉ tới10:20. [AvailableNow và tiến độ watermark](https://spark.apache.org/docs/3.5.7/structured-streaming-programming-guide.html#triggers).

Cách này làm các phase dễ đọc và đồng thời kiểm tra resume. Nó không tự thay test query chạy liên tục dưới tải.

### 5.3. processAllAvailable có phạm vi và có thể chờ lâu

Với query đang chạy, processAllAvailable là API phục vụ test, chờ dữ liệu available được xử lý/commit theo điều kiện source. Nếu dữ liệu liên tục tới, lời gọi có thể block lâu hoặc không kết thúc. [API processAllAvailable](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.StreamingQuery.processAllAvailable.html).

Nó không tự tạo event-time progress khi nguồn đứng yên. Không dùng nó như lệnh “đóng mọi window”.

Nếu dùng harness này, publish dữ liệu hữu hạn, giữ source visibility đồng bộ theo connector và có kế hoạch timeout/stop ở tầng phù hợp.

### 5.4. Đọc progress không chỉ dòng cuối

LastProgress có thể thuộc no-data batch, với numInputRows=0, nhưng lại là bước cleanup/commit quan trọng. Một failed batch có thể chưa có progress thành công tương ứng.

Giữ recentProgress hoặc listener/log theo query/run/batch để hiểu timeline. Không cộng mọi snapshot metric như chúng là delta độc lập.

RecentProgress là lịch sử hữu hạn trong memory/query handle, không là kho bằng chứng durable lâu dài. Nếu test cần audit, harness lưu artifacts trong phạm vi được quản lý của môi trường test.

## 6. Lab A: lateness và restart trên query stateful

### 6.1. Query và sink

Lab dùng:

```text
File JSON mới, bất biến
→ parse timestamp
→ watermark2 phút
→ groupBy meter_id/window5 phút
→ count và sum(volume_ml)
→ Append Parquet
→ checkpoint ổn định qua các run
```

Dữ liệu không có null/invalid/duplicate. Test validation policy là trường hợp khác, không che W06 bằng filter.

Output được đọc sau query hoàn tất bằng batch reader. Không gọi collect trực tiếp trên streaming DataFrame.

### 6.2. Code hoàn chỉnh

Môi trường: PySpark classic Spark3.5.7, Java/Python tương thích, local process riêng. Không cần Kafka hoặc service ngoài.

```python
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from pyspark.sql import SparkSession, functions as F
from pyspark.sql.types import (
    StructType, StructField, StringType, LongType,
)

spark = (
    SparkSession.builder
    .master("local[2]")
    .appName("lesson-test-lateness-restart")
    .config("spark.sql.shuffle.partitions", "4")
    .config("spark.sql.session.timeZone", "UTC")
    .getOrCreate()
)

schema = StructType([
    StructField("event_id", StringType(), True),
    StructField("meter_id", StringType(), True),
    StructField("event_time", StringType(), True),
    StructField("volume_ml", LongType(), True),
])

phases = {
    "p1": [
        ("W01", "M1", "2026-04-21T10:01:00Z", 100),
        ("W02", "M1", "2026-04-21T10:04:00Z", 200),
    ],
    "p2": [
        ("W03", "M1", "2026-04-21T10:03:00Z", 50),
        ("W04", "M1", "2026-04-21T10:05:00Z", 70),
    ],
    "p3": [
        ("W05", "M1", "2026-04-21T10:13:00Z", 400),
    ],
    "p4": [
        ("W06", "M1", "2026-04-21T10:02:00Z", 999),
    ],
    "p5": [
        ("W07", "M1", "2026-04-21T10:20:00Z", 500),
    ],
}


def parse_progress_time(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


with tempfile.TemporaryDirectory(prefix="late-restart-lab-") as root_dir:
    root = Path(root_dir)
    input_dir = root / "input"
    publish_dir = root / "publish"
    output_dir = root / "output"
    checkpoint_dir = root / "checkpoint"
    input_dir.mkdir()
    publish_dir.mkdir()

    observations = []

    def publish_phase(name):
        records = [
            {
                "event_id": event_id,
                "meter_id": meter_id,
                "event_time": event_time,
                "volume_ml": volume_ml,
            }
            for event_id, meter_id, event_time, volume_ml
            in phases[name]
        ]

        staged = publish_dir / f"{name}.tmp"
        destination = input_dir / f"{name}.json"
        assert not destination.exists()

        staged.write_text(
            "\n".join(json.dumps(row) for row in records) + "\n",
            encoding="utf-8",
        )
        # Local same-filesystem lab: publish file đã ghi xong.
        staged.replace(destination)

    def run_available(label):
        events = (
            spark.readStream
            .schema(schema)
            .option("maxFilesPerTrigger", 1)
            .json(input_dir.as_uri())
            .withColumn("event_time", F.to_timestamp("event_time"))
        )

        totals = (
            events.withWatermark("event_time", "2 minutes")
            .groupBy(
                F.window("event_time", "5 minutes"),
                F.col("meter_id"),
            )
            .agg(
                F.count("*").alias("sample_count"),
                F.sum("volume_ml").alias("volume_ml_total"),
            )
        )

        query = (
            totals.writeStream
            .format("parquet")
            .outputMode("append")
            .option("path", output_dir.as_uri())
            .option("checkpointLocation", checkpoint_dir.as_uri())
            .trigger(availableNow=True)
            .start()
        )

        try:
            if not query.awaitTermination(60):
                raise TimeoutError(f"Phase {label} did not finish")
            observation = {
                "label": label,
                "query_id": str(query.id),
                "run_id": str(query.runId),
                "progress": list(query.recentProgress),
            }
            observations.append(observation)
            return observation
        finally:
            if query.isActive:
                query.stop()

    def read_finalized():
        batch = spark.read.parquet(output_dir.as_uri())
        normalized = batch.select(
            "meter_id",
            F.date_format("window.start", "HH:mm").alias("start"),
            F.date_format("window.end", "HH:mm").alias("end"),
            "sample_count",
            "volume_ml_total",
        )
        return sorted(
            (
                row["meter_id"],
                row["start"],
                row["end"],
                row["sample_count"],
                row["volume_ml_total"],
            )
            for row in normalized.collect()
        )

    publish_phase("p1")
    p1 = run_available("p1")

    # Restart khi các window còn mở, giữ state của100+200.
    publish_phase("p2")
    p2 = run_available("p2")
    assert p1["query_id"] == p2["query_id"]
    assert p1["run_id"] != p2["run_id"]

    publish_phase("p3")
    p3 = run_available("p3")

    expected_before_late = [
        ("M1", "10:00", "10:05", 3, 350),
        ("M1", "10:05", "10:10", 1, 70),
    ]
    assert read_finalized() == expected_before_late

    # Precondition: quan sát tiến độ, không chỉ suy từ max input.
    p3_watermarks = [
        parse_progress_time(progress["eventTime"]["watermark"])
        for progress in p3["progress"]
        if "watermark" in progress.get("eventTime", {})
    ]
    assert p3_watermarks
    assert max(p3_watermarks) >= datetime(
        2026, 4, 21, 10, 11, tzinfo=timezone.utc
    )

    # Restart không input mới không được reset/phát trùng output.
    run_available("resume-no-new-input")
    assert read_finalized() == expected_before_late

    # Chỉ publish old event sau khi đã có final output và watermark.
    publish_phase("p4")
    p4 = run_available("p4-late-after-finalization")
    assert read_finalized() == expected_before_late

    dropped_metrics = [
        int(operator["numRowsDroppedByWatermark"])
        for progress in p4["progress"]
        for operator in progress.get("stateOperators", [])
        if "numRowsDroppedByWatermark" in operator
    ]
    assert dropped_metrics, "Late-drop metric was not observed"
    assert sum(dropped_metrics) >= 1

    publish_phase("p5")
    run_available("p5")

    final_rows = read_finalized()
    assert final_rows == [
        ("M1", "10:00", "10:05", 3, 350),
        ("M1", "10:05", "10:10", 1, 70),
        ("M1", "10:10", "10:15", 1, 400),
    ]
    assert sum(row[3] for row in final_rows) == 5
    assert sum(row[4] for row in final_rows) == 820

    # W07 có thật trong input nhưng window10:20-10:25 chưa final.
    assert not any(row[1] == "10:20" for row in final_rows)

    print("Finalized rows:", final_rows)
    for observation in observations:
        print(
            observation["label"],
            observation["query_id"],
            observation["run_id"],
            [
                (
                    progress["batchId"],
                    progress["numInputRows"],
                    progress.get("eventTime", {}).get("watermark"),
                )
                for progress in observation["progress"]
            ],
        )

    # Mọi query đã hoàn tất/stop trước cleanup thư mục tạm.
    # Không dùng lại output/checkpoint sau scope này.
```

Bài cung cấp code/kỳ vọng để tự chạy, chưa thực thi chương trình trên một installation cụ thể. Timeout60 giây là giới hạn harness local; không phải latency SLA và không chứng minh một lỗi semantics khi máy chưa hoàn tất.

### 6.3. Vì sao test này mạnh hơn một count cuối?

- W03 nằm sau restart nhưng vẫn cộng với W01/W02 đã vào state trước đó.
- W04 kiểm tra ranh giới window đúng10:05.
- Hai finalized rows và watermark được quan sát trước khi W06 tới.
- W06 là event mới, không bị dedup/filter có chủ đích.
- Output cũ không đổi, late-drop metric có evidence.
- Resume không input không tạo aggregate trùng.
- W05 được finalized sau P5, nhưng W07 chưa được ép final.
- Khóa rows và count/sum đều được kiểm tra, không chỉ tổng toàn hệ.

Query id giữ qua resume, còn runId đổi theo lần start; hai thông tin giúp phân biệt lifecycle. [Query identity](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.StreamingQuery.id.html), [run identity](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.StreamingQuery.runId.html).

### 6.4. Vì sao không assert dropped metric đúng bằng1 trong mọi runtime?

Fixture chỉ có một late event, nhưng metric cần được hiểu theo operator/partition/attempt và scope. Một số kế hoạch aggregate có thể tính metric ở representation khác input rows; runtime khác cũng có thể thay schema/behavior.

Lab yêu cầu quan sát metric và giá trị dương cho query pinned, kết hợp output/phase evidence. Nó không biến tên metric thành một API business audit cho mọi cấu trúc.

Nếu metric không hiện, không sửa thành0 và báo pass. Ghi thiếu observability hoặc xác nhận lại plan/operator/version.

Late filtering/cleanup của aggregate có predicate theo state/window được engine suy ra. [Stateful operators Spark3.5.7](https://github.com/apache/spark/blob/v3.5.7/sql/core/src/main/scala/org/apache/spark/sql/execution/streaming/statefulOperators.scala).

### 6.5. Những giới hạn lab giữ nguyên

Lab restart sau AvailableNow termination là resume bình thường, không kill driver giữa state commit. Nó chưa thử state store corrupt, source file mất hoặc disk outage.

Input có một meter, vài windows, chưa có skew/concurrency hoặc duplicate event. Không gọi nó là test performance/state capacity.

Cùng schema/path/config được giữ. Một query đổi grouping key hoặc watermark contract cần test migration riêng; xóa checkpoint để làm assertion pass sẽ vô hiệu mục tiêu recovery.

### 6.6. Biến thể boundary cần test riêng

Thử event_time:

```text
10:04:59.999999
10:05:00.000000
10:05:00.000001
```

để xác nhận window membership theo độ phân giải/runtime thực.

Khác với boundary của window, boundary late filtering có thể liên quan window end và watermark operator. Không suy một event có event_time đúng W phải có cùng behavior ở mọi aggregation/join/dedup.

Với test portability, nêu version/plan và tránh equality ở kịch bản cleanup chính; nếu cần kiểm thử equality thật, tạo case riêng với expected dựa trên contract/implementation đã ghim.

## 7. Kiểm thử lỗi trong quá trình ghi

### 7.1. Định nghĩa ba điểm lỗi

| Điểm | Trạng thái có thể quan sát | Kỳ vọng retry |
|---|---|---|
| Trước ghi dữ liệu | Chưa có output | Ghi đủ một lần |
| Sau ghi tạm, trước publication | Có artifact tạm nhưng committed reader không thấy | Hoàn tất/ghi lại mà không lộ partial result |
| Sau publication, trước callback return | Output đã có, query có thể failed | Nhận ra output đã commit, không tạo effect thứ hai |

Một lỗi được ném trước mọi lệnh write chỉ bao phủ hàng đầu. Chèn exception sau commit là case khác, ngay cả khi log đều ghi query failed.

### 7.2. Partial write phải được kiểm thử theo connector thật

Với JDBC writer phân tán, một số task/connection có thể commit trong khi task khác lỗi. Transaction mở ở driver không tự bao trùm mọi connection.

Với object storage/file writer, reader cần phân biệt staged files và committed output theo protocol. Rename/local directory test không chứng minh object storage publication atomic.

Với Kafka sink, duplicate records có thể xuất hiện theo connector semantics. Key/version và consumer effect cần được đối soát.

Không tự giả định một sink rollback toàn batch chỉ vì callback ném exception. Đọc dữ liệu đích sau failure và xác định transaction/commit identity thực.

### 7.3. foreachBatch cần tiêu thụ đầy đủ và không nuốt lỗi

Callback nhận output DataFrame/batch_id trong micro-batch. API yêu cầu người dùng suy luận protocol ghi và determinism/idempotency của mình. [API foreachBatch](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.DataStreamWriter.foreachBatch.html).

Với stateful query, cần consume đầy đủ output theo yêu cầu thực thi của query; không chỉ show/limit một phần rồi trả thành công trong khi phần còn lại chưa được chạy.

Nếu chỉ ghi log lỗi rồi return:

```python
def write_batch(batch_df, batch_id):
    try:
        write_to_sink(batch_df)
    except Exception:
        log_error()
        return
```

engine có thể coi callback thành công dù output chưa được hoàn tất. Test cần kiểm tra exception được propagate đúng khi transaction chưa đáp ứng contract.

Các handler lỗi phải phân biệt lỗi có chủ đích của test với lỗi môi trường/logic khác. Không catch Exception rồi gọi mọi failure là pass.

### 7.4. Batch identity và output key cần được tách

Một sink có thể dùng generation/batch_id làm commit identity, còn result key là meter_id/window_start/window_end.

Retry cùng batch cần cùng nội dung deterministic. Query mới có checkpoint khác có thể có batch0 khác. RunId thay mỗi restart không nên tự trở thành namespace mới khiến retry không nhận ra commit.

Nếu cần correction window do backfill, phải có version/generation/output contract riêng. Một idempotent append batch writer không tự sửa aggregate đã publish trong generation trước.

Không dùng stateful late test để suy mọi replay raw history phải cho cùng aggregate: late acceptance đã làm expected khác raw batch reference.


## 8. Lab B: writer idempotent qua lỗi trước và sau publication

### 8.1. Tách mục tiêu khỏi Lab A

Lab B dùng ba aggregate records cuối của fixture dưới dạng input hữu hạn đã xác định:

| meter_id | window_start | window_end | sample_count | volume_ml_total |
|---|---|---|---:|---:|
| M1 | 10:00 | 10:05 | 3 | 350 |
| M1 | 10:05 | 10:10 | 1 | 70 |
| M1 | 10:10 | 10:15 | 1 | 400 |

Nó không tính lại event-time aggregate. Mục tiêu là kiểm tra **writer publication và callback replay**, độc lập với state/watermark ở Lab A.

Không cộng hai lab thành tuyên bố đã test lỗi sau publication của chính stateful window query. Muốn có coverage đó, áp dụng cùng failure point vào query/sink tích hợp thực và kiểm tra state/output tương ứng.

Writer local của lab có protocol đơn giản:

```text
identity = (pipeline_generation, batch_id)
payload = canonical JSON của các output rows nhỏ

nếu final file đã có:
    cùng nội dung → retry an toàn, không tạo file mới
    khác nội dung → conflict
nếu chưa có:
    ghi file tạm ngoài vùng committed
    đóng/flush file theo code
    publish bằng os.replace trên cùng local filesystem
```

Committed reader chỉ đọc JSON trong committed directory. Nó không quét staging và không coi file tạm là dữ liệu đã giao.

### 8.2. Giả định của protocol local

- Một writer có quyền ghi identity đó, không có hai query đồng thời.
- Staging và committed nằm cùng filesystem local.
- Generation/batch identity giữ ổn định khi retry.
- Nội dung batch deterministic và được canonicalize cùng quy tắc.
- File đã công bố không bị hệ ngoài chỉnh/xóa.
- Test chủ yếu dùng exception process-level, không chứng minh power-loss durability.
- Dataset chỉ ba rows, nên collect về driver được giới hạn.
- Không dùng pattern này như connector object-storage production.

Kiểm tra exists rồi publish không phải compare-and-swap transaction chống nhiều writer. Bài dựa vào giả định một writer; khi cần concurrency thật, chọn cơ chế commit/unique constraint phù hợp.

Flush/fsync một file không tự chứng minh mọi metadata directory/storage layer đã durable qua power failure. Coverage phải theo storage protocol và fault test cần thiết.

### 8.3. Code hoàn chỉnh

Chạy trong process PySpark classic riêng. Code có SparkSession của chính lab; không phụ thuộc biến từ Lab A.

```python
import json
import os
import tempfile
import uuid
from pathlib import Path

from pyspark.errors import StreamingQueryException
from pyspark.sql import SparkSession
from pyspark.sql.types import (
    StructType, StructField, StringType, LongType,
)

spark = (
    SparkSession.builder
    .master("local[2]")
    .appName("lesson-test-writer-failure")
    .config("spark.sql.shuffle.partitions", "4")
    .getOrCreate()
)

result_schema = StructType([
    StructField("meter_id", StringType(), True),
    StructField("window_start", StringType(), True),
    StructField("window_end", StringType(), True),
    StructField("sample_count", LongType(), True),
    StructField("volume_ml_total", LongType(), True),
])

expected = [
    ("M1", "10:00", "10:05", 3, 350),
    ("M1", "10:05", "10:10", 1, 70),
    ("M1", "10:10", "10:15", 1, 400),
]
marker = "INJECTED_WRITER_FAILURE"


def canonicalize(records):
    values = sorted(tuple(record) for record in records)
    keys = [(row[0], row[1], row[2]) for row in values]
    if len(keys) != len(set(keys)):
        raise ValueError("Duplicate output window key in batch")
    for meter, start, end, count, total in values:
        if (
            meter != "M1"
            or not start
            or not end
            or not isinstance(count, int)
            or not isinstance(total, int)
            or count <= 0
            or total < 0
        ):
            raise ValueError("Invalid lab output record")
    return values


def encode(records):
    return (
        json.dumps(
            canonicalize(records),
            ensure_ascii=False,
            separators=(",", ":"),
        ) + "\n"
    ).encode("utf-8")


def publish_batch(root, generation, batch_id, records, fail_point=None):
    if not generation.replace("-", "").isalnum():
        raise ValueError("Generation must be a safe lab identifier")

    staging = root / "staging"
    committed = root / "committed"
    staging.mkdir(exist_ok=True)
    committed.mkdir(exist_ok=True)

    payload = encode(records)
    target = committed / f"{generation}-{int(batch_id):020d}.json"

    if target.exists():
        if target.read_bytes() != payload:
            raise ValueError("Same commit identity has different content")
        return "already_committed"

    temporary = staging / f"{uuid.uuid4().hex}.tmp"
    try:
        with temporary.open("wb") as handle:
            if fail_point == "during_write":
                handle.write(payload[: max(1, len(payload) // 2)])
                handle.flush()
                raise RuntimeError(marker + ":during_write")

            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())

        if fail_point == "before_publish":
            raise RuntimeError(marker + ":before_publish")

        # Chỉ trong giả định one writer và cùng local filesystem.
        os.replace(temporary, target)

        if fail_point == "after_publish":
            raise RuntimeError(marker + ":after_publish")

        return "committed"

    finally:
        # Cleanup tệp tạm do lời gọi này sở hữu, nếu nó còn tồn tại.
        # Đây là exception cleanup, không chứng minh crash không để orphan.
        if temporary.exists():
            temporary.unlink()


def read_committed(root):
    committed = root / "committed"
    if not committed.exists():
        return []
    records = []
    for path in sorted(committed.glob("*.json")):
        records.extend(json.loads(path.read_text(encoding="utf-8")))
    return sorted(tuple(record) for record in records)


with tempfile.TemporaryDirectory(prefix="writer-fault-lab-") as root_dir:
    root = Path(root_dir)

    # Component tests: mỗi điểm lỗi dùng vùng riêng.
    for fail_point in ("during_write", "before_publish", "after_publish"):
        case_root = root / fail_point
        case_root.mkdir()

        try:
            publish_batch(
                case_root, "component-g1", 7, expected,
                fail_point=fail_point,
            )
        except RuntimeError as error:
            assert marker in str(error)
            assert fail_point in str(error)
        else:
            raise AssertionError("Failure point was not reached")

        if fail_point == "after_publish":
            assert read_committed(case_root) == expected
        else:
            assert read_committed(case_root) == []

        # Retry cùng identity và nội dung phải hội tụ về một output.
        publish_batch(case_root, "component-g1", 7, expected)
        assert read_committed(case_root) == expected
        assert len(list((case_root / "committed").glob("*.json"))) == 1

        # Nội dung khác cùng identity không được coi là retry hợp lệ.
        conflicting = expected[:-1] + [
            ("M1", "10:10", "10:15", 1, 401)
        ]
        try:
            publish_batch(case_root, "component-g1", 7, conflicting)
        except ValueError as error:
            assert "different content" in str(error)
        else:
            raise AssertionError("Expected commit-identity conflict")
        assert read_committed(case_root) == expected

    # Integration test: stateless stream + foreachBatch + replay.
    integration_root = root / "integration"
    input_dir = integration_root / "input"
    checkpoint_dir = integration_root / "checkpoint"
    sink_root = integration_root / "sink"
    input_dir.mkdir(parents=True)
    sink_root.mkdir()

    records = [
        dict(zip(
            [
                "meter_id", "window_start", "window_end",
                "sample_count", "volume_ml_total",
            ],
            row,
        ))
        for row in expected
    ]
    (input_dir / "result-input.json").write_text(
        "\n".join(json.dumps(row) for row in records) + "\n",
        encoding="utf-8",
    )

    fault = {"armed": True}

    def write_batch(batch_df, batch_id):
        # Full consumption: fixture chỉ3 rows trong input hữu hạn.
        rows = [
            (
                row["meter_id"],
                row["window_start"],
                row["window_end"],
                row["sample_count"],
                row["volume_ml_total"],
            )
            for row in batch_df.collect()
        ]
        if not rows:
            return

        point = "after_publish" if fault["armed"] else None
        if fault["armed"]:
            fault["armed"] = False

        publish_batch(
            sink_root, "integration-g1", batch_id, rows,
            fail_point=point,
        )

    def start_query():
        stream = (
            spark.readStream
            .schema(result_schema)
            .json(input_dir.as_uri())
        )
        return (
            stream.writeStream
            .outputMode("append")
            .foreachBatch(write_batch)
            .option("checkpointLocation", checkpoint_dir.as_uri())
            .trigger(availableNow=True)
            .start()
        )

    def finish(query):
        try:
            if not query.awaitTermination(60):
                raise TimeoutError("Integration query did not finish")
        finally:
            if query.isActive:
                query.stop()

    failed_query = start_query()
    saw_expected_failure = False
    try:
        finish(failed_query)
    except StreamingQueryException as error:
        if marker + ":after_publish" not in str(error):
            raise
        saw_expected_failure = True

    assert saw_expected_failure
    assert read_committed(sink_root) == expected

    resumed_query = start_query()
    finish(resumed_query)

    assert read_committed(sink_root) == expected
    assert len(list((sink_root / "committed").glob("*.json"))) == 1
    print("Writer component and replay checks passed")

    # Query và các file handles đã đóng trước cleanup root lab.
```

Code được cung cấp để tự chạy, chưa được thực thi trên installation cụ thể khi soạn. Không catch lỗi khác marker rồi gán là injected failure pass.

### 8.4. Bằng chứng sau từng failure point

| Case | Committed output ngay sau lỗi | Sau retry |
|---|---|---|
| during_write | Rỗng | Một file đầy đủ, ba rows đúng |
| before_publish | Rỗng | Một file đầy đủ, ba rows đúng |
| after_publish | Đã có ba rows đúng | Vẫn một file, không duplicate |
| cùng identity khác payload | Giữ output cũ, báo conflict | Không tự thay dữ liệu |

Trong code finally dọn file tạm khi có exception. Nếu process bị kill, finally có thể không chạy; test crash/orphan cần được bổ sung. Committed reader vẫn phải không đọc staging.

Case after_publish minh họa trạng thái:

```text
sink đã nhìn thấy output
nhưng
streaming query có thể bị đánh dấu failed
```

Đó là lý do retry không thể chỉ append output lần nữa mà không commit identity hoặc protocol khác.

### 8.5. Vì sao chỉ có một file không đủ chứng minh correctness?

Một file có thể chứa sai window/total, chỉ có một phần rows hoặc bị overwrite nội dung khác. Lab kiểm tra bytes canonical theo identity và bộ rows cuối.

Một file cũng có thể được ghi đè khi hai writers cạnh tranh. Lab không test/constrain concurrency bằng transaction; nó công bố one-writer assumption.

Một file per batch còn có thể tạo nhiều file nhỏ trong workload thật. Test reliability không thay test throughput/layout. Nếu đổi writer để compact/partition output, phải giữ atomic visibility/idempotency và kiểm tra lại.

### 8.6. Hướng mở rộng cho sink thực

Với database/table transaction:

```text
staging hoặc row writes có identity
→ validate batch
→ atomic merge/commit + ledger trong phạm vi sink
→ publish version cho reader
```

Với log sink, có thể cần key/version/idempotency ở consumer. Với nhiều sink, mỗi bên cần retry protocol và còn phải đối soát trường hợp một bên commit một bên lỗi.

Không port os.replace sang object storage rồi mặc định có cùng semantics. Dùng khả năng của connector/table format được hỗ trợ và test đúng crash boundary.

Nếu test sink thật, lưu transaction IDs, batch/generation, source range, expected business keys và actual rows. Đừng chỉ kiểm tra log “write succeeded”.

## 9. Kết hợp lateness, restart và write failure thành một ma trận

### 9.1. Những trường hợp cần tách

| Case | Input/control | Assertion chính | Lỗi dễ kết luận sai |
|---|---|---|---|
| Out-of-order còn trong budget | W03 sau W02 | Window350 gồm W03 | Coi mọi event_time cũ hơn max là bị loại |
| Window boundary | W04 đúng10:05 | Vào [10:05,10:10) | Dùng cả hai biên đóng |
| Restart window mở | P1 rồi resume P2 | State cũ không mất/lặp | Tạo checkpoint mới nên không test recovery |
| No-input resume | Sau P3 không file mới | Output không đổi | Mong idle làm mọi window đóng |
| Beyond finalized state | W06 sau evidence P3 | Output cũ không đổi, metric phù hợp | Suy behavior chỉ từ sleep |
| Stop sau output | Resume cùng sink/checkpoint | Không duplicate final rows | Chỉ count file, không so keys/values |
| Failure trước publication | Writer point rõ | Không partial visible output | Query failed nên mọi tệp đều không quan trọng |
| Failure sau publication | Commit rồi exception | Retry không tạo output khác | Append lại vì chưa thấy engine completion |
| Identity conflict | Cùng batch khác payload | Báo lỗi, giữ output cũ | Overwrite để test pass |
| Checkpoint/logic migration | Generation có kế hoạch | Replay/cutover theo contract | Xóa checkpoint là một dạng restart bình thường |

Một test có thể bao phủ nhiều ô, nhưng report phải chỉ ra đã tạo/quan sát điều kiện gì. Không dùng một happy path dài để tuyên bố toàn ma trận.

### 9.2. Kết hợp stateful query với sink thật

Lab A kiểm tra stateful/window/restart bình thường trên file sink. Lab B kiểm tra writer exception/replay qua query stateless.

Để kiểm tra stateful query và sink transaction thực cùng nhau, có thể thiết kế một integration scenario:

```text
P1/P2 tạo window state
→ P3 tiến watermark, phát finalized aggregate
→ sink commit aggregate/ledger
→ tạo lỗi sau commit trước callback success
→ restart cùng checkpoint/generation
→ đọc lại state/progress và sink
→ assert một finalized row/key với đúng count/total
→ P4 late event không sửa aggregate đã final
```

Trong callback, consume đầy đủ output. Nếu write nhiều action, persist/unpersist có thể tránh recomputation nhưng không tạo transaction.

Các điểm lỗi nằm giữa state commit, sink commit và query completion cần được xác nhận theo connector/engine version. Không giả định ordering nội bộ giống một sơ đồ khái niệm mà không có evidence.

### 9.3. Đo safety và khả năng tiến triển

Hai nhóm assert:

- **Dữ liệu an toàn:** không thiếu/lặp ngoài late contract, không partial output, không payload conflict bị che.
- **Query tiến triển:** sau restart hợp lệ có thể hoàn tất input, không retry vô hạn lỗi vĩnh viễn, backlog/latency được quan sát.

Một writer từ chối mọi batch có thể không ghi sai nhưng không đáp ứng pipeline. Một query luôn chạy nhưng nuốt lỗi ghi cũng không đáp ứng correctness.

Tách expected injected failure khỏi unexpected failure. Sau test cần chứng minh hệ hội tụ về output đúng, không chỉ chứng minh nó biết ném exception.

### 9.4. Chọn phạm vi fault injection an toàn

Chỉ tạo faults trong lab/staging có dữ liệu và target được phép. Có owner của input/output/checkpoint và quy trình cleanup/rollback.

Không xóa checkpoint hoặc kill process tùy tiện trong môi trường dùng chung. Một query khác có thể cùng SparkSession; stop/clearCache/global cleanup cần đúng phạm vi.

Với failure test production-like, thống nhất phạm vi services/resources, thời gian và recovery plan. Mục tiêu bài không đòi hỏi thực hiện thao tác phá môi trường thực; code chỉ dùng artifact tạm thuộc lab.

## 10. Đọc failure report và giữ evidence cần thiết

### 10.1. Tối thiểu một report có thể tái hiện

```text
Test case và mục tiêu:
Runtime/connector/state store versions:
Schema/query/code revision:
Input events + phase publish:
Window/watermark/output mode:
Source/output/checkpoint identity:
Generation/batch/run identity:
Fault point và cách xác nhận đã tới:
Progress trước/sau và watermark scope:
Sink committed view:
Expected/actual rows theo keys:
State/drop/retry metrics theo định nghĩa:
Timeout/exception đúng marker hay bất ngờ:
Coverage và phần chưa kiểm tra:
Cleanup/lifecycle:
```

Không cần log payload nhạy cảm không phục vụ test. Dùng dữ liệu tổng hợp và identity đủ đối soát; với staging thực, tuân thủ quyền/retention artifact phù hợp.

### 10.2. Khi expected và actual khác

Điều tra theo thứ tự dễ phân biệt:

1. Input phase có thực sự publish hoàn tất và chỉ một lần không?
2. Query có đúng source/checkpoint/sink đang xét không?
3. Timestamp parse/timezone/window boundary đúng không?
4. Watermark đã tiến/dùng cho cleanup chưa?
5. State có được resume hay query mới không?
6. Sink có commit/partial output/retry khác kỳ vọng không?
7. Metric đang ở grain raw rows, aggregate rows hay attempts?
8. Có lỗi không tương thích version/config hoặc unexpected exception không?

Đừng sửa expected để theo actual trước khi xác định nguyên nhân. Đừng thêm sleep dài hơn như phương án duy nhất nếu precondition chưa được chứng minh.

### 10.3. Metric không thay thế data oracle

Oracle là quy tắc xác định expected output của test:

```text
accepted IDs theo phase/late contract
→ window membership
→ count/sum theo key
→ rows đã final/pending
→ sink commit/retry invariants
```

UI metric có thể corroborate late-drop/state cleanup, nhưng tên metric/counters không tự định nghĩa sản phẩm dữ liệu.

Nếu output key/value sai nhưng numRowsDroppedByWatermark trông đúng, test vẫn fail. Nếu output đúng nhưng một metric không quan sát được, không tự phát biểu đã xác minh cơ chế chi tiết đó; báo coverage thiếu.

### 10.4. Test không nên phụ thuộc ID và thứ tự tùy ý

Không hardcode:

- Batch IDs liên tục không có no-data batches.
- Part-file names.
- Thứ tự collect chưa sort theo key.
- Plan expression/node IDs.
- Task count/partition IDs ngoài contract test.
- Thời gian xử lý cố định của máy.

Có thể giữ các IDs để trace, nhưng expected business rows nên dựa key/window/value. Khi chính batch identity là đối tượng test writer, namespace/generation và nội dung tương ứng phải được điều khiển.

### 10.5. Kết quả pass có phạm vi

Một kết luận phù hợp:

> Trên query/window/Spark3.5.7 đã ghim, fixture xác nhận out-of-order còn trong budget được tính, state sống qua resume, late event sau finalization không sửa output và writer local hội tụ về một publication sau exception ở các điểm đã tạo. Chưa kiểm tra crash storage, Kafka retention hoặc writer JDBC phân tán.

Không gộp “local exception test” thành “chịu mọi lỗi”. Không gọi stop/start bình thường là đã kiểm chứng kill-driver/state-commit crash.

Khi source, sink, state store, runtime hoặc logic thay đổi, xem lại phần nào evidence còn áp dụng và chọn test cần chạy lại.


## 11. Mở rộng test mà vẫn giữ mục tiêu rõ

### 11.1. Dữ liệu trễ không chỉ có một kiểu phân bố

Sau fixture chức năng, workload đại diện có thể cần:

| Phân bố | Điều cần quan sát |
|---|---|
| Phần lớn đúng giờ, một ít trễ vừa | Completeness trong budget và chi phí state |
| Burst nhiều old events sau nguồn phục hồi | Late-drop/accepted behavior theo tiến độ |
| Một producer clock lệch tương lai | Watermark tiến bất thường và quality policy |
| Nguồn idle lâu | Window pending/output latency |
| Backlog lớn nhưng event_time còn cũ | Phân biệt processing lag với event-time progress |
| Nhiều keys/windows | State cardinality, skew và checkpoint cost |
| Duplicate events có timestamp khác | Dedup contract riêng với horizon cụ thể |

Không tạo một dataset ngẫu nhiên mà không lưu seed/input rồi mong tái hiện lỗi watermark. Với test lateness, thứ tự phát/phase và progress quan sát thường quan trọng hơn chỉ seed.

Không chọn delay theo số test vừa pass. Chọn contract từ yêu cầu dữ liệu và evidence lateness, rồi test các tình huống bảo vệ và ngoài phạm vi.

### 11.2. Restart cần xét downtime và source retention

Một query có thể restart đúng checkpoint nhưng source records cần replay đã mất. Local files của lab còn nguyên không đại diện Kafka/file-retention production.

Test riêng cho các điều kiện:

```text
source còn đủ data
source thiếu range cần đọc
checkpoint còn/không còn
sink ledger/output còn/không còn
logic/schema/config tương thích/không tương thích
```

Kỳ vọng không luôn là query “tự chạy tiếp”. Một missing-range case có thể cần fail rõ và kích hoạt recovery/reconciliation theo policy. Bỏ qua missing data rồi query success không tự là pass.

Không thử xóa source/checkpoint thật để tạo case. Dùng nguồn test có identity và phạm vi được phép, giữ bản tham chiếu để đối soát.

### 11.3. Schema, state và output version

Nếu thay aggregate từ SUM sang MAX, đổi window size hoặc grouping keys rồi resume checkpoint cũ, expected không còn chỉ là kết quả của cùng test trước.

Migration test cần:

- Runtime/connector support và state schema compatibility.
- Phạm vi replay/backfill còn khả dụng.
- Output/generation version mới khi cần.
- Quy tắc chấp nhận dữ liệu cũ/mới và cutover.
- Reconciliation trước publication.
- Kế hoạch quay lại hoặc giữ phiên bản cũ.

Đổi rate limit/trigger có thể là thay đổi vận hành khác với đổi state schema. Không dùng một quy tắc “mọi thay đổi đều xóa checkpoint” hoặc “checkpoint luôn dùng lại được”.

### 11.4. Ngoài lateness còn phải giữ input validity

Null timestamp, malformed string, negative volume hoặc duplicate event_id cần test theo policy riêng.

Ví dụ nếu row null timestamp bị aggregate loại hoặc không vào window, test cần kiểm tra validation/quarantine metrics và dữ liệu raw. Không coi nó là late-drop chỉ vì cuối cùng không thấy trong output.

Nếu quy tắc là reject invalid, lỗi phải có nguồn gốc/identity để điều tra. Nếu quy tắc là quarantine, việc đưa vào vùng đó cần reliability/retry contract riêng.

Đừng trộn invalid fixture vào kịch bản watermark chính rồi không biết chênh lệch do parse, validation hay lateness.

### 11.5. Test throughput sau khi correctness đã có oracle

Workload lớn dùng cùng contract nhưng cần resource metrics:

```text
rows/bytes và distribution theo batch/key
input/processed rate theo định nghĩa
state rows/bytes/commit latency
batch duration và missed trigger intervals
sink transaction/write/commit latency
retry/restart time và catch-up rate
source retention margin
end-to-end freshness theo boundary đã chọn
```

Một average nhanh không chứng minh tail trong burst late-data. Một test scale chỉ tăng số dòng giống nhau trên một key có thể kiểm tra skew, nhưng không đại diện cardinality nhiều keys; nêu mục tiêu.

Giữ correctness checks đủ mạnh ở quy mô phù hợp; dùng phương pháp phân tán thay collect dữ liệu lớn. Không bỏ data oracle chỉ vì benchmark chạy lâu.

## 12. Bài tập tự làm

Bài1–6 dùng fixture W01–W07 và hai lab. Bài7–8 có tình huống riêng. Các biến thể độc lập.

### Bài1 — Tính window reference

1. W04 đúng10:05 thuộc window nào?
2. Nếu aggregate cả bảy raw events, window[10:00,10:05) có count/sum bao nhiêu?
3. Tổng raw volume của bảy events là bao nhiêu?
4. Vì sao bảng batch toàn input không tự là oracle của query streaming có late cutoff?

### Bài2 — Phân biệt accepted, final và pending

Sau toàn timeline P1–P5 đúng contract:

1. Event nào cố ý tới sau finalization?
2. Finalized output có bao nhiêu window rows, đại diện bao nhiêu events và bao nhiêu ml?
3. Event/window nào còn mở?
4. Viết phương trình cân đối raw volume với late/final/pending.
5. Có nên assert SUM(finalized)=SUM(raw) không?

### Bài3 — Watermark và đồng bộ test

1. Candidate watermark sau P1/P2/P3/P5 là gì?
2. Vì sao cần đọc progress/output sau P3 trước publish W06?
3. Sleep hai phút có tự làm watermark tăng hai phút không?
4. AvailableNow kết thúc có đóng window[10:20,10:25) không?
5. Vì sao không hardcode P3 phải là batch_id2?

### Bài4 — Restart khi window còn mở

P1 đã được xử lý, query kết thúc; P2 được publish rồi resume.

1. Window đầu phải có count/sum bao nhiêu sau khi cuối cùng finalized?
2. Nếu state P1 bị mất nhưng test tạo checkpoint mới và đọc lại toàn file P1/P2, nó có thể vẫn cho đúng kết quả không?
3. Vì sao test đó chưa chứng minh resume?
4. Query id và runId hỗ trợ evidence thế nào?
5. No-input resume sau P3 phải giữ output ra sao?

### Bài5 — Writer failure points

Với Lab B:

1. Sau during_write/before_publish, committed reader cần thấy gì?
2. Sau after_publish, query có thể failed trong khi committed reader thấy gì?
3. Retry cùng identity/nội dung phải tạo tổng bao nhiêu file/rows?
4. Cùng identity nhưng total400 đổi401 cần làm gì?
5. Vì sao file tạm còn sau process kill không nhất thiết là duplicate committed output?

### Bài6 — Coverage của hai lab

1. Lab A đã test graceful resume hay kill driver giữa state commit?
2. Lab B integration query có stateful aggregate không?
3. Có thể kết luận đã test lỗi sink sau commit của chính window query chỉ từ hai lab không?
4. Guard/limit chỉ đọc một phần batch có phù hợp để port tùy ý sang stateful foreachBatch không?
5. Nêu một scenario tích hợp cần bổ sung cho stateful query + sink thật.

### Bài7 — Một test pass tình cờ

Một test publish cùng lúc tất cả files, sleep3 giây, catch mọi Exception như expected, rồi chỉ assert SUM(output)=820. Nó không giữ progress/checkpoint identity. Trên máy dev test pass.

Nêu ít nhất bốn vấn đề. Viết lại các precondition/assert cần có để chứng minh W06 bị late handling theo kịch bản đã định, thay vì chỉ do file ordering/filter.

### Bài8 — Partial write và nguồn bị mất

Một callback JDBC có10 tasks. Có8 tasks đã commit,2 tasks lỗi. Callback catch lỗi rồi return. Query được báo success; sau đó checkpoint bị xóa và query start latest để “phục hồi”.

1. Vì sao success không đủ chứng minh sink đầy đủ?
2. Transaction mở ở driver có tự rollback8 task commits không?
3. Catch/return có thể làm gì với engine completion?
4. Xóa checkpoint/start latest có sửa được partial output không?
5. Nêu dữ liệu/evidence cần để recovery và hai hướng protocol sink nên đánh giá.

## 13. Hướng dẫn tự đối chiếu

### Bài1

W04 thuộc `[10:05,10:10)` vì window phải không gồm biên phải10:05 của window đầu.

Window đầu theo raw reference chứa W01,W02,W03,W06: count4, total `100+200+50+999=1.349 ml`.

Tổng raw `1.349+70+400+500=2.319 ml`.

Batch reference không xét arrival/watermark cleanup. Streaming contract chủ động đưa W06 tới sau khi window cũ đã final; nó có expected accepted/final khác toàn raw history.

### Bài2

W06 là old event được publish sau evidence finalization, volume999 ml.

Final output ba window rows:

```text
10:00–10:05: count3,total350
10:05–10:10: count1,total70
10:10–10:15: count1,total400
```

Chúng đại diện năm events, total820 ml. W07 volume500 ở[10:20,10:25) còn mở.

```text
Raw2.319 = late999 + finalized820 + pending500
Accepted1.320 = finalized820 + pending500
```

Không assert final=raw trong trạng thái này. Test đó sẽ gộp dữ liệu ngoài late contract và dữ liệu chưa final vào cùng một expected sai.

### Bài3

Candidate lần lượt:

```text
P1:10:02
P2:10:03
P3:10:11
P5:10:18
```

Đây là suy luận từ max−delay, không thay actual progress/operator use.

Đọc P3 output/watermark chứng minh precondition trước W06. Nếu W06 được đọc trước khi watermark/cleanup đủ, expected behavior có thể khác mục tiêu case.

Wall sleep không tạo event-time mới. AvailableNow không đẩy watermark tới vô cực, nên W07 window vẫn mở.

No-data batches, retry và runtime scheduling có thể làm batch IDs khác phase numbering. Giữ phase→progress mapping làm evidence, không coi tên phase là batch ID.

### Bài4

Window đầu cuối phải count3,total350, gồm W01/W02 trước restart và W03 sau restart.

Nếu checkpoint mới đọc lại toàn input, kết quả số học vẫn có thể đúng mà không dùng state cũ. Vì thế đúng output chưa đủ chứng minh resume; cần cùng checkpoint/query identity, source progress và lifecycle phù hợp.

Query id giữ qua resume, runId đổi theo start giúp xác định case có phải cùng query đã khôi phục hay không, kết hợp paths/config chứ không chỉ nhìn một ID.

No-input resume sau P3 giữ đúng hai finalized rows, không thêm duplicate và không reset output.

### Bài5

During_write/before_publish: committed reader rỗng. Artifact staging nếu có không được coi là published data.

After_publish: query có thể failed, committed reader đã thấy ba rows đúng. Failure ở engine completion không đảo publication đã có.

Retry cùng identity/payload hội tụ về một committed file với ba rows. Nội dung khác phải báo conflict, không overwrite cũ để test pass.

File tạm sau crash có thể là orphan cần cleanup theo ownership/retention. Nếu committed reader loại staging, nó không tự là duplicate business output. Tuy nhiên crash/recovery/cleanup vẫn cần test riêng.

### Bài6

Lab A dùng AvailableNow termination và resume bình thường, không kill driver giữa state commit.

Lab B integration là stream stateless đọc ba result records, kiểm tra callback replay/publication; nó không chứa window aggregate.

Hai lab chưa chứng minh toàn bộ stateful engine↔sink interaction ở failure point sau commit. Cần scenario P1/P2 state, P3 final output, sink commit rồi lỗi, restart cùng state/checkpoint/generation, assert một window/key đúng và late P4 đúng contract.

Không port partial limit/show sang stateful foreachBatch rồi return khi chưa consume đầy đủ. Điều đó có thể làm execution/state behavior không đáp ứng contract.

### Bài7

Các vấn đề gồm:

- Publish mọi file cùng lúc không điều khiển arrival phases.
- Sleep3 giây không processing/watermark/commit barrier.
- Catch mọi exception làm unexpected failure thành false pass.
- Chỉ SUM có thể che sai key/count/window hoặc missing/duplicate bù nhau.
- Không có precondition window final trước W06.
- Không giữ checkpoint identity nên chưa chứng minh resume.
- Không giữ progress/metric nên chưa xác minh cơ chế.
- Output chưa final có thể làm assertion pass/fail theo timing.

Cách sửa: publish P1,run/quan sát; publish P2,run; publish P3,đợi hoàn tất rồi assert hai final rows350/70 và watermark đủ; chỉ sau đó publish W06. Assert output không đổi và late-drop evidence phù hợp version/plan. Catch đúng injected marker nếu có; mọi lỗi khác phải fail. Giữ paths/query/run/progress và bộ rows chuẩn hóa theo key.

### Bài8

Sink có thể chỉ có8/10 phần dữ liệu dù query được báo thành công. Driver transaction không mặc định bao trùm JDBC task connections đã commit riêng.

Catch/return có thể khiến engine ghi nhận callback thành công và tiến độ tiếp tục dù writer chưa đầy đủ. Xóa checkpoint rồi latest có thể bỏ input cần bù, mất state và không sửa tự động partial rows.

Recovery cần source range/raw events còn replay, batch/generation, task/sink transaction IDs, keys đã ghi/chưa ghi, checkpoint progress và business expected output.

Các hướng protocol gồm staging+atomic merge/ledger tại database; row/event-key idempotent writes cùng transaction thích hợp; connector có commit protocol hỗ trợ. Chọn theo sink thật và test partial commits/retry, không chỉ thêm try/except.

## 14. Chốt bằng bất biến dữ liệu và coverage lỗi

Một bộ test streaming có giá trị khi trả lời được:

```text
Input nào đã được publish ở mỗi phase?
Window/late contract nào quyết định expected?
Precondition watermark/state nào đã được quan sát?
Restart có dùng đúng tiến độ/state cũ không?
Output nào chỉ staged, output nào đã committed?
Retry có hội tụ về cùng keys/values không?
Lỗi nào đã được tạo và lỗi nào chưa được thử?
Query/sink có tiếp tục hoàn tất được sau recovery không?
```

Với fixture đồng hồ nước, kết quả đã chốt820 ml, pending500 ml và late999 ml đều có vị trí rõ trong phép đối soát. Writer test còn chứng minh một publication không bị nhân đôi khi callback lỗi sau commit trong phạm vi local đã nêu. Những bằng chứng đó giúp phân biệt một query chạy được với một pipeline đã được kiểm thử đúng về thời gian, khôi phục và ghi dữ liệu.
