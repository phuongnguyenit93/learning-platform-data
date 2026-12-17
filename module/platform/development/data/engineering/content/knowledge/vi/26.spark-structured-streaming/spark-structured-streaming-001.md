# Thiết kế streaming DataFrame và truy vấn xử lý liên tục theo cơ chế hỗ trợ

## 1. Mục tiêu và phạm vi

Trong một nền tảng dữ liệu, sự kiện mới có thể xuất hiện liên tục: giao dịch, thay đổi từ cơ sở dữ liệu, nhật ký ứng dụng hoặc tệp mới trong vùng ingest. Một luồng xử lý cần biết đã đọc đến đâu, áp dụng cùng quy tắc biến đổi cho dữ liệu mới và ghi kết quả theo hợp đồng của đích.

Structured Streaming cho phép mô tả luồng đó bằng DataFrame và khởi chạy thành một truy vấn có vòng đời riêng. Sau bài này, bạn có thể:

- Tạo streaming DataFrame bằng `readStream` với schema và giới hạn nguồn rõ ràng.
- Giữ phép biến đổi ở dạng kế hoạch DataFrame rồi chạy bằng `writeStream`.
- Chọn output mode, sink, trigger và checkpoint tương thích.
- Phân biệt micro-batch chạy lâu dài, AvailableNow và Continuous Processing.
- Theo dõi, dừng và khởi động lại một truy vấn mà không tự ý đặt lại tiến độ.
- Đối chiếu một fixture có dữ liệu tốt và dữ liệu bị loại bằng các kết quả đã xác định trước.

Ví dụ dùng **Spark/PySpark 3.5.10, Python 3.10, JDK 17**, theo mô hình PySpark cổ điển. Toàn bộ dữ liệu và tình huống trong bài là **tự tạo để giảng dạy**. Các đoạn mã chưa được chạy trong quá trình biên soạn; các bảng kỳ vọng không phải log thực thi hay benchmark.

Luồng chính là file JSON mới xuất hiện → kiểm tra trường → lọc giao dịch hợp lệ → ghi Parquet. Nó không dùng Kafka, không cần table format bổ sung và chưa triển khai window, stream-stream join hay state nghiệp vụ phức tạp.

## 2. Streaming DataFrame là kế hoạch trên nguồn đang tăng

Với batch, một lần đọc thường tạo DataFrame từ phạm vi dữ liệu hiện có. Với streaming, DataFrame mô tả cách xử lý dữ liệu mới của nguồn; nó không phải một list Python tự tăng và cũng không phải ảnh chụp toàn bộ dữ liệu mà bạn có thể thu về bất kỳ lúc nào.

```text
readStream
→ schema và hợp đồng nguồn
→ select / filter / biểu thức
→ writeStream
→ StreamingQuery
```

Ba đối tượng cần tách riêng:

| Đối tượng | Vai trò |
|---|---|
| Streaming DataFrame | Kế hoạch tính toán chứa nguồn streaming |
| DataStreamWriter | Cấu hình cách ghi, output mode, trigger và checkpoint |
| StreamingQuery | Truy vấn đã khởi chạy, có trạng thái hoạt động và tiến độ |

Tạo biến DataFrame chưa khởi chạy việc xử lý nền. `start()` trên writer mới khởi động truy vấn và trả về đối tượng quản lý.

Một chương trình có thể tạo nhiều DataFrame từ cùng một kế hoạch. Điều đó không có nghĩa mọi nhánh đã chạy hoặc đã được ghi vào đích. Mỗi query cần được quản lý theo source, sink và checkpoint riêng của nó.

Thuộc tính `isStreaming` cho biết DataFrame chứa nguồn streaming; nó không cho biết một query đã được start hay còn khỏe mạnh. Xem [tài liệu DataFrame.isStreaming](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.isStreaming.html).

## 3. Chạy liên tục không mặc định là Continuous Processing

Trong Spark 3.5.10, cơ chế thường dùng là **micro-batch**: xử lý dữ liệu mới thành các batch nhỏ liên tiếp. Một query micro-batch có thể chạy lâu dài để nhận dữ liệu mới.

**Continuous Processing** là chế độ thực thi riêng, còn thử nghiệm trong phiên bản này, hỗ trợ ít loại phép toán và source/sink hơn, với ngữ nghĩa at-least-once. Không dùng từ “liên tục” trong yêu cầu nghiệp vụ để tự suy ra phải chọn trigger continuous. Xem [tổng quan và Continuous Processing](https://spark.apache.org/docs/3.5.10/structured-streaming-programming-guide.html#continuous-processing).

| Nhu cầu | Lựa chọn cần đánh giá |
|---|---|
| Nhận dữ liệu mới lâu dài, phép xử lý được hỗ trợ trong micro-batch | Micro-batch với trigger phù hợp |
| Chạy định kỳ, xử lý phần đang sẵn có rồi tự kết thúc | AvailableNow với source hỗ trợ |
| Độ trễ rất thấp, phép biến đổi và connector thuộc phạm vi continuous | Continuous Processing sau khi kiểm chứng hỗ trợ |
| Chỉ xử lý một snapshot cố định không cần tiến độ streaming | Batch có thể đơn giản hơn |

Không chọn engine chỉ từ một con số độ trễ quảng bá. Thời gian nguồn phát dữ liệu, đọc, xử lý, commit sink và khả năng người tiêu thụ nhìn thấy kết quả đều góp phần vào độ trễ thực tế.

Luồng file → Parquet trong bài chạy **micro-batch**. Không đổi nó sang `.trigger(continuous=...)` vì source file và file sink này không thuộc tổ hợp continuous được dùng ở đây.

## 4. Thiết kế hợp đồng trước khi viết mã

Một thiết kế streaming cần trả lời đủ các câu hỏi song song:

| Thành phần | Câu hỏi |
|---|---|
| Source | Dữ liệu mới được nhận diện bằng gì? Có replay được không? |
| Schema | Các trường, kiểu, null và phiên bản định dạng là gì? |
| Biến đổi | Logic có được hỗ trợ trên streaming plan không? Có cần trạng thái lịch sử không? |
| Chất lượng | Dòng nào được chấp nhận, bị loại, cách ly hoặc làm query thất bại? |
| Sink | Đích hỗ trợ output mode nào và cơ chế ghi lặp ra sao? |
| Trigger | Chạy lâu dài, theo nhịp hay xử lý phần sẵn có rồi dừng? |
| Checkpoint | Lưu ở đâu, thuộc query nào, có bền vững không? |
| Vận hành | Theo dõi lỗi, backlog, khởi động lại và đối chiếu kết quả bằng gì? |

Với bài này, hợp đồng tự tạo là:

- Mỗi tệp đầu vào là JSON Lines: một đối tượng JSON mỗi dòng.
- Tệp được đưa vào thư mục nguồn sau khi đã ghi hoàn chỉnh; không sửa tệp đã công bố.
- Chấp nhận dòng có mã sự kiện và khách hàng không rỗng, timestamp hợp lệ, trạng thái `paid`, số tiền nguyên dương.
- Số tiền dùng đơn vị `amount_cents`, không đổi sang số thực để cộng.
- Ghi mỗi dòng được chấp nhận ra Parquet, append, không có tổng hợp lịch sử.
- Không có cam kết loại bản sao nghiệp vụ theo `event_id`.
- Một checkpoint dành riêng cho luồng đó, giữ cùng nguồn và đích khi tiếp tục.

Bài chỉ ghi nhánh được chấp nhận. Trong hệ thống thật, nếu cần lưu dữ liệu bị loại, phải thiết kế thêm đầu ra chất lượng và cơ chế vận hành của nó; không coi lọc bỏ là quy trình cách ly đã hoàn chỉnh.

## 5. Fixture có thể tính kết quả bằng tay

Ba tệp dữ liệu nhỏ được công bố theo hai đợt. Đợt đầu gồm `batch_001.json` và `batch_002.json`; sau khi query AvailableNow kết thúc mới công bố `batch_003.json`.

| Tệp | event_id | customer_id | amount_cents | status | Kết quả theo hợp đồng |
|---|---|---|---:|---|---|
| 001 | e001 | c1 | 1.000 | paid | Chấp nhận |
| 001 | e002 | c2 | 2.000 | paid | Chấp nhận |
| 001 | e003 | c3 | -50 | paid | Loại: tiền không dương |
| 001 | e004 | c4 | 3.000 | cancelled | Loại: trạng thái |
| 002 | e005 | c1 | 1.500 | paid | Chấp nhận |
| 002 | e006 | c2 | null | paid | Loại: thiếu tiền |
| 002 | e007 | c3 | 2.500 | paid | Chấp nhận |
| 002 | e008 | c4 | 0 | paid | Loại: tiền không dương |
| 003 | e009 | c2 | 500 | paid | Chấp nhận |
| 003 | e010 | c4 | 3.500 | paid | Chấp nhận |

Mọi dòng có timestamp hợp lệ trong ngày 2025-01-01 theo UTC. Thời điểm này là thời gian sự kiện của fixture, không phải ngày chạy lab.

Kỳ vọng:

| Phạm vi | Dòng nguồn | Dòng chấp nhận | Dòng bị loại | Tổng tiền chấp nhận |
|---|---:|---:|---:|---:|
| Đợt đầu: tệp 001 và 002 | 8 | 4 | 4 | 7.000 |
| Riêng tệp 003 | 2 | 2 | 0 | 4.000 |
| Sau cả hai đợt | 10 | 6 | 4 | 11.000 |

Tập mã đầu ra cuối cùng phải là `e001, e002, e005, e007, e009, e010`, mỗi mã xuất hiện một lần trong fixture không có bản sao nguồn.

Không gán thứ tự đến chính xác giữa tệp 001 và 002 từ tên tệp. Kết quả đối chiếu không phụ thuộc tệp nào được xử lý trước.

## 6. Chuẩn bị môi trường và đường dẫn lab riêng

Phần tạo tệp dưới đây chỉ dành cho phiên local một máy. Chọn thư mục gốc **mới, chưa tồn tại** khi bắt đầu một lab độc lập. Không xóa checkpoint để chạy lại cùng đầu ra.

```python
from pathlib import Path
import json

from pyspark.sql import SparkSession, functions as F
from pyspark.sql.types import (
    StructType, StructField, StringType, LongType
)

spark = (
    SparkSession.builder
    .master("local[4]")  # Chỉ cho thực hành trên một máy.
    .appName("streaming-dataframe-design")
    .config("spark.sql.session.timeZone", "UTC")
    .config("spark.sql.shuffle.partitions", "4")
    .config("spark.sql.ansi.enabled", "false")
    .getOrCreate()
)

lab_root = Path("./structured_streaming_lab_run_01").resolve()
lab_root.mkdir(parents=True, exist_ok=False)

input_dir = lab_root / "input"
staging_dir = lab_root / "staging"
output_dir = lab_root / "accepted_parquet"
checkpoint_dir = lab_root / "checkpoints" / "accepted_v1"

input_dir.mkdir()
staging_dir.mkdir()
checkpoint_dir.parent.mkdir()

input_uri = input_dir.as_uri()
output_uri = output_dir.as_uri()
checkpoint_uri = checkpoint_dir.as_uri()
```

Múi giờ được đặt rõ để cách hiển thị timestamp nhất quán. ANSI được tắt trong lab để phép parse timestamp không hợp lệ theo cách dùng bên dưới có thể được kiểm tra bằng null; đây không phải khuyến nghị thay chính sách lỗi của mọi pipeline.

Không tạo `output_dir` bằng tay và không đặt input, output, checkpoint lồng trong nhau. Nếu đầu ra bị đặt dưới thư mục source mà reader khám phá, hệ thống có thể đọc nhầm dữ liệu do chính nó ghi.

Trong cụm nhiều máy, thay bằng URI lưu trữ dùng chung mà source, sink và checkpoint hỗ trợ. `Path.as_uri()` ở đây chỉ tạo URI của đường dẫn local, không biến nó thành storage phân tán.

## 7. Công bố tệp hoàn chỉnh vào nguồn

Tạo ba bộ record nhưng chỉ công bố hai tệp đầu ở bước này:

```python
def event(event_id, customer_id, minute, amount_cents, status):
    return {
        "event_id": event_id,
        "customer_id": customer_id,
        "event_ts": f"2025-01-01T00:{minute:02d}:00Z",
        "amount_cents": amount_cents,
        "status": status
    }

batch_001 = [
    event("e001", "c1", 0, 1000, "paid"),
    event("e002", "c2", 1, 2000, "paid"),
    event("e003", "c3", 2, -50, "paid"),
    event("e004", "c4", 3, 3000, "cancelled")
]

batch_002 = [
    event("e005", "c1", 4, 1500, "paid"),
    event("e006", "c2", 5, None, "paid"),
    event("e007", "c3", 6, 2500, "paid"),
    event("e008", "c4", 7, 0, "paid")
]

batch_003 = [
    event("e009", "c2", 8, 500, "paid"),
    event("e010", "c4", 9, 3500, "paid")
]

def publish_local_json_file(name, records):
    destination = input_dir / name
    staging_file = staging_dir / (name + ".pending")
    if destination.exists() or staging_file.exists():
        raise FileExistsError(name)

    content = "".join(
        json.dumps(row, ensure_ascii=False) + "\n"
        for row in records
    )
    staging_file.write_text(content, encoding="utf-8")
    staging_file.rename(destination)

publish_local_json_file("batch_001.json", batch_001)
publish_local_json_file("batch_002.json", batch_002)
```

File được ghi và đóng ở staging trước khi chuyển vào input. Cách này minh họa công bố hoàn chỉnh trên cùng filesystem local trong lab một producer. Không ghi dần vào tệp mà streaming reader đang theo dõi.

Trong hệ thống thật, cần cơ chế công bố tương ứng với connector/storage; không giả định mọi object store có rename nguyên tử giống filesystem local. Giữ tệp bất biến sau công bố, dùng tên mới cho dữ liệu mới và có quy tắc xử lý bản ghi trùng.

## 8. Đọc file stream với schema tường minh

Schema là hợp đồng của luồng, không chỉ giúp Spark đoán kiểu ở một thời điểm:

```python
input_schema = StructType([
    StructField("event_id", StringType(), True),
    StructField("customer_id", StringType(), True),
    StructField("event_ts", StringType(), True),
    StructField("amount_cents", LongType(), True),
    StructField("status", StringType(), True)
])

def read_raw_stream():
    return (
        spark.readStream
        .schema(input_schema)
        .option("mode", "FAILFAST")
        .option("maxFilesPerTrigger", 1)
        .json(input_uri)
    )

raw_stream = read_raw_stream()

assert raw_stream.isStreaming
raw_stream.printSchema()
```

Reader JSON streaming trả về DataFrame và nhận schema cùng các tùy chọn nguồn. Xem [tài liệu DataStreamReader.json](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.DataStreamReader.json.html).

Các quyết định trong ví dụ:

- `event_ts` ban đầu là chuỗi để quy tắc parse timestamp hiện rõ ở bước biến đổi.
- Trường đều cho phép null ở schema, sau đó kiểm tra null theo hợp đồng nghiệp vụ.
- `FAILFAST` làm lỗi parse JSON hoặc chuyển kiểu thuộc phạm vi parser không bị âm thầm coi như dữ liệu tốt.
- `maxFilesPerTrigger = 1` giới hạn số tệp được đưa vào mỗi trigger của nguồn file trong lab.

`FAILFAST` không tự kiểm tra “paid”, số tiền dương hay mã không rỗng. Parser và kiểm tra nghiệp vụ là hai lớp khác nhau.

Một tệp có thể rất lớn; giới hạn một tệp không phải giới hạn một dòng, một task hay một MiB. Với source khác, các tùy chọn giới hạn có tên và ngữ nghĩa khác. Không truyền `maxFilesPerTrigger` vào Kafka rồi kỳ vọng giới hạn offset.

Không sửa cấu trúc hoặc xóa tệp nguồn đã được theo dõi để làm thử nghiệm “đọc lại”. Tạo một lab độc lập với đường dẫn mới nếu muốn bắt đầu từ đầu.

## 9. Viết phép biến đổi có thể dùng cho cả batch và streaming

Tách logic biến đổi thành hàm nhận DataFrame. Hàm không thu dữ liệu về driver, không ghi đích và không chứa vòng lặp trên từng sự kiện.

```python
def apply_quality_rules(df):
    parsed = df.withColumn(
        "event_time",
        F.to_timestamp(
            "event_ts",
            "yyyy-MM-dd'T'HH:mm:ssX"
        )
    )

    accepted_condition = (
        F.col("event_id").isNotNull()
        & (F.length(F.trim("event_id")) > 0)
        & F.col("customer_id").isNotNull()
        & (F.length(F.trim("customer_id")) > 0)
        & F.col("event_time").isNotNull()
        & (F.col("status") == F.lit("paid"))
        & F.col("amount_cents").isNotNull()
        & (F.col("amount_cents") > 0)
    )

    return parsed.withColumn(
        "_accepted",
        F.coalesce(accepted_condition, F.lit(False))
    )

def select_accepted(df):
    return (
        apply_quality_rules(df)
        .filter(F.col("_accepted"))
        .select(
            "event_id",
            "customer_id",
            "event_time",
            "amount_cents",
            F.to_date("event_time").alias("event_date")
        )
    )

accepted_stream = select_accepted(raw_stream)
assert accepted_stream.isStreaming
accepted_stream.printSchema()
```

`_accepted` là boolean không null nhờ `coalesce`. Điều này giúp định nghĩa nhánh bị loại một cách rõ ràng khi dùng cùng logic trên batch để đối chiếu.

Bài kiểm tra mã không rỗng nhưng giữ nguyên chuỗi mã trong đầu ra. Nếu nghiệp vụ muốn trim hoặc chuẩn hóa mã, cần đưa quy tắc đó thành bước biến đổi có chủ ý, thay vì để kiểm tra và dữ liệu ghi có nghĩa khác nhau.

Các phép biến đổi ở đây không cần giữ lịch sử giữa các batch: mỗi dòng được quyết định từ các trường của chính nó. Đây là luồng **stateless về logic nghiệp vụ**. Hệ thống vẫn cần lưu tiến độ source/sink để khôi phục.

### Những gì không nên làm trực tiếp trên streaming DataFrame

```python
# PHẢN VÍ DỤ: không chạy như cách xem toàn bộ stream.
# raw_stream.collect()
# raw_stream.show()
# raw_stream.count()
# raw_stream.write.parquet(output_uri)
```

Một nguồn có thể tiếp tục tăng nên các action batch “tính xong toàn bộ rồi trả về” không phải cách khởi chạy stream. Dùng `writeStream` và đối tượng query; để xem mẫu có thể dùng sink debug phù hợp hoặc đọc snapshot đầu ra đã ghi.

`df.groupBy(...).count()` là phép biến đổi tạo aggregate DataFrame, khác với `df.count()` trả một số nguyên. Aggregate streaming có thêm yêu cầu về state, output mode và giới hạn dữ liệu; không thêm vào ví dụ stateless rồi giữ nguyên mọi cấu hình.

## 10. Ghép source, phép toán, output mode và sink

Output mode diễn tả phần kết quả được phát ở mỗi lần xử lý, không phải chính sách ghi đè đường dẫn của batch writer.

| Output mode | Ý nghĩa khái quát |
|---|---|
| Append | Phát các dòng mới của kết quả |
| Update | Phát các dòng kết quả đã thay đổi |
| Complete | Phát toàn bộ bảng kết quả đang được duy trì |

Không phải mọi query hoặc sink đều hỗ trợ cả ba mode. Xem [tài liệu DataStreamWriter.outputMode](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.DataStreamWriter.outputMode.html).

Với bài này, mỗi sự kiện hợp lệ tạo một dòng mới, không cập nhật một tổng lịch sử. Chọn file sink Parquet với **append**.

```mermaid
flowchart LR
    J[Tệp JSON hoàn chỉnh] --> R[readStream có schema]
    R --> V[Parse và kiểm tra trường]
    V --> A[Dòng được chấp nhận]
    A --> W[writeStream append Parquet]
    W --> O[Đầu ra dữ liệu]
    R -. tiến độ .-> C[Checkpoint riêng]
    W -. commit và khôi phục .-> C
```

Những thay đổi cần thiết kế lại:

| Thay đổi yêu cầu | Vì sao cần xem lại |
|---|---|
| Tổng doanh thu đang chạy theo khách hàng | Dòng kết quả có thể thay đổi; cần state và sink phù hợp |
| Tổng theo cửa sổ event time | Cần quy tắc dữ liệu trễ và thời điểm hoàn tất kết quả |
| Ghi cơ sở dữ liệu bằng hàm tùy chỉnh | Cần idempotency, retry và commit của đích |
| Ghi nhiều sink | Không tự có một transaction chung cho tất cả đích |
| Chọn continuous trigger | Toàn bộ source, phép toán và sink phải được hỗ trợ |

Không hiểu “append” là “Spark đã loại mọi event_id trùng”. Append chỉ nói cách phát kết quả của query; deduplication nghiệp vụ là yêu cầu riêng.

## 11. Trigger quyết định cách query nhận công việc

| Cách cấu hình | Cơ chế cần hiểu |
|---|---|
| Không đặt trigger | Micro-batch chạy khi có thể, sau batch trước |
| `processingTime="5 seconds"` | Micro-batch theo khoảng xử lý |
| `availableNow=True` | Xử lý phần dữ liệu sẵn có theo cơ chế source hỗ trợ rồi tự dừng |
| `continuous="1 second"` | Continuous Processing với khoảng checkpoint, nếu query được hỗ trợ |

Chỉ chọn một kiểu trigger trong cấu hình. `availableNow` có thể chạy nhiều batch; không có nghĩa “một batch chứa tất cả”. Xem [tài liệu DataStreamWriter.trigger](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.DataStreamWriter.trigger.html).

AvailableNow phù hợp cho lab vì tự kết thúc sau phạm vi đang sẵn có. Với file source và `maxFilesPerTrigger=1`, hai tệp đầu có thể được xử lý qua nhiều micro-batch.

Không dùng AvailableNow với một nguồn sinh vô hạn rồi suy ra nó sẽ “đọc hết mọi dữ liệu có thể sinh”. Khả năng hỗ trợ và ranh giới phần sẵn có phụ thuộc source.

Khoảng `processingTime` không phải deadline của một batch. Nếu batch mất 12 giây nhưng cấu hình 5 giây, query không tự nhân các batch của chính nó thành nhiều xử lý song song để bảo đảm mỗi batch xong trong 5 giây. Cần đánh giá throughput và backlog.

Khoảng `continuous` lại là khoảng checkpoint của chế độ đó, không đồng nghĩa khoảng chia micro-batch. Hai tham số có đơn vị thời gian giống nhau nhưng ý nghĩa khác nhau.

## 12. Khởi chạy query AvailableNow với checkpoint riêng

Đóng gói phần start để lần tiếp tục dùng lại đúng cấu hình nguồn-đích:

```python
def start_available_now():
    stream = select_accepted(read_raw_stream())

    return (
        stream.writeStream
        .format("parquet")
        .outputMode("append")
        .option("path", output_uri)
        .option("checkpointLocation", checkpoint_uri)
        .queryName("accepted_events_v1")
        .trigger(availableNow=True)
        .start()
    )
```

`start()` trả về `StreamingQuery`; nó không chờ mọi dữ liệu được xử lý xong. Xem [tài liệu DataStreamWriter.start](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.DataStreamWriter.start.html).

Hàm chờ có timeout cho lab:

```python
def wait_for_lab_query(query, timeout_seconds=60):
    try:
        completed = query.awaitTermination(timeout_seconds)
        if not completed:
            raise TimeoutError(
                "Query chưa hoàn tất trong thời gian lab; "
                "cần xem tiến độ và log"
            )
    finally:
        if query.isActive:
            query.stop()

    failure = query.exception()
    if failure is not None:
        raise RuntimeError(str(failure))

query_first = start_available_now()
first_query_id = query_first.id
first_run_id = query_first.runId

wait_for_lab_query(query_first)
assert not query_first.isActive
```

Nếu query lỗi trong khi chờ, exception cần được đưa ra và điều tra. Nếu timeout, hàm dừng query do chính nó quản lý, không tự coi đầu ra dở dang là thành công.

60 giây là giới hạn chờ minh họa cho fixture nhỏ, không phải SLA. Nếu môi trường khởi động chậm, có thể điều chỉnh sau khi xem log; không lặp vô hạn hoặc bỏ qua lỗi chỉ để chương trình đi tới các assertion.

Một query đang chạy cần ứng dụng driver còn sống. Việc gán biến Python rồi để tiến trình kết thúc không phải triển khai streaming lâu dài.

## 13. Đọc snapshot đầu ra sau đợt đầu

Sau khi `query_first` kết thúc thành công, đọc đầu ra bằng **batch DataFrame** để đối chiếu một snapshot hữu hạn:

```python
first_output = spark.read.parquet(output_uri)
assert not first_output.isStreaming

first_control = first_output.agg(
    F.count("*").alias("row_count"),
    F.sum("amount_cents").alias("total_cents"),
    F.countDistinct("event_id").alias("distinct_event_ids")
).first()

assert first_control["row_count"] == 4
assert first_control["total_cents"] == 7_000
assert first_control["distinct_event_ids"] == 4

first_ids = {
    row["event_id"]
    for row in first_output.select("event_id").limit(5).collect()
}

assert first_ids == {"e001", "e002", "e005", "e007"}
```

Tập id được thu chỉ dành cho fixture có đúng bốn dòng đã đối chiếu. Trên dữ liệu thật, không dùng list/set toàn bảng ở driver để xác minh streaming.

Số tiền kỳ vọng là `1.000 + 2.000 + 1.500 + 2.500 = 7.000`. Bốn dòng không đạt hợp đồng vẫn nằm trong nguồn JSON lab nhưng không có trong sink chấp nhận.

Đây là đọc snapshot của **kết quả đã ghi**. Nó không phải action `collect` trực tiếp trên DataFrame có source streaming.

Không dựa vào thứ tự dòng hoặc tên tệp Parquet để xác định thứ tự sự kiện. Một hệ thống phân tán không mặc định cung cấp thứ tự toàn cục chỉ vì mã sự kiện tăng dần.

## 14. Tiếp tục từ cùng checkpoint khi có tệp mới

Chỉ sau khi đợt đầu đã kết thúc thành công mới công bố tệp thứ ba:

```python
publish_local_json_file("batch_003.json", batch_003)

query_second = start_available_now()
second_query_id = query_second.id
second_run_id = query_second.runId

wait_for_lab_query(query_second)

assert second_query_id == first_query_id
assert second_run_id != first_run_id
```

Query id được giữ khi tiếp tục từ checkpoint của cùng query; run id thay đổi theo lần khởi chạy. Xem [tài liệu StreamingQuery.id](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.StreamingQuery.id.html).

Đọc lại đầu ra để có snapshot mới:

```python
final_output = spark.read.parquet(output_uri)

final_control = final_output.agg(
    F.count("*").alias("row_count"),
    F.sum("amount_cents").alias("total_cents"),
    F.countDistinct("event_id").alias("distinct_event_ids")
).first()

assert final_control["row_count"] == 6
assert final_control["total_cents"] == 11_000
assert final_control["distinct_event_ids"] == 6

final_ids = {
    row["event_id"]
    for row in final_output.select("event_id").limit(7).collect()
}

assert final_ids == {
    "e001", "e002", "e005", "e007", "e009", "e010"
}
```

Tệp 003 thêm `500 + 3.500 = 4.000`, nên tổng tăng từ 7.000 lên 11.000 và số dòng từ 4 lên 6. Hai tệp cũ vẫn còn ở source để phục vụ hợp đồng replay/khôi phục, nhưng không được chủ động đọc lại như dữ liệu mới của query đang tiếp tục.

Không thay checkpoint trong bước này. Checkpoint mới là một danh tính xử lý mới, không phải nút “refresh”. Nó không tự bảo đảm sink cũ nhận phần dữ liệu theo đúng ý định.

Cũng không chỉ thay `queryName` để tạo một luồng độc lập rồi dùng lại checkpoint đang thuộc query khác. Tên hiển thị và tiến độ khôi phục là hai khía cạnh riêng.

## 15. Kiểm tra quy tắc chất lượng trên một snapshot batch

Để kiểm tra cả dòng được chấp nhận và bị loại, dùng cùng hàm logic trên một snapshot hữu hạn sau khi đã công bố cả ba tệp:

```python
all_raw_batch = (
    spark.read
    .schema(input_schema)
    .option("mode", "FAILFAST")
    .json(input_uri)
)

all_checked_batch = apply_quality_rules(all_raw_batch)
assert not all_checked_batch.isStreaming

quality_counts = {
    row["_accepted"]: row["count"]
    for row in all_checked_batch.groupBy("_accepted").count().collect()
}

assert quality_counts == {False: 4, True: 6}

rejected_ids = {
    row["event_id"]
    for row in (
        all_checked_batch
        .filter(~F.col("_accepted"))
        .select("event_id")
        .limit(5)
        .collect()
    )
}

assert rejected_ids == {"e003", "e004", "e006", "e008"}
```

Các đối tượng batch và streaming dùng cùng biểu thức nên có thể đối chiếu quy tắc mà không gọi action batch trực tiếp trên streaming DataFrame.

Bốn dòng bị loại có các nguyên nhân khác nhau. Nếu sản phẩm cần biết lý do, thiết kế một cột mã lỗi hoặc một tập các lỗi có thể xảy ra. Cần nói rõ khi một dòng vi phạm nhiều điều kiện thì giữ lỗi đầu tiên hay toàn bộ lỗi.

Một thiết kế có nhánh accepted và rejected có thể cần hai query hoặc một cơ chế ghi micro-batch có kiểm soát. Khi có nhiều sink:

- Mỗi query độc lập cần checkpoint riêng.
- Không tự có transaction nguyên tử giữa hai sink.
- Việc đọc lại source và điều phối retry cần được tính đến.
- Một sink thành công còn sink khác lỗi không được coi là “đã hoàn tất mọi đầu ra”.

Bài không start thêm query rejected để giữ luồng thực hành tập trung vào cơ chế DataFrame và vòng đời của một query.

## 16. Checkpoint là trạng thái vận hành, không phải cache tạm

Checkpoint giúp query tiếp tục dựa trên tiến độ đã ghi nhận; với query stateful, còn có trạng thái phục vụ phép toán giữa các batch. Sink cũng có thể có metadata commit riêng cần được giữ đúng.

Một mô hình để suy luận:

```text
dữ liệu nguồn có thể đọc lại
+ thông tin tiến độ và trạng thái
+ cơ chế commit của sink
→ cơ sở để khôi phục có ngữ nghĩa
```

Không rút gọn thành “có folder checkpoint nên mọi thao tác ngoài hệ thống đều exactly once”. Khả năng replay của source, tính xác định của logic và giao thức ghi của sink cùng quyết định kết quả.

Các quy tắc áp dụng cho lab và vận hành:

| Quy tắc | Lý do |
|---|---|
| Một checkpoint thuộc một query logic | Tránh hai tiến trình tranh chấp tiến độ |
| Checkpoint bền vững và truy cập được khi khởi động lại | Mất checkpoint làm mất cơ sở tiếp tục |
| Không sửa thủ công file offset/commit/state | Có thể phá tính nhất quán khôi phục |
| Giữ nguồn, sink và hợp đồng tương thích | Tiến độ cũ gắn với kế hoạch và đích cũ |
| Không dùng checkpoint của một sink cho sink khác | Batch đã xử lý chưa đồng nghĩa đích mới đã có dữ liệu |
| Có quy trình migration khi đổi logic | Dữ liệu quá khứ không tự được tính lại |

Không phải mọi thay đổi query đều tương thích với checkpoint cũ. Đặc biệt, thay source, loại phép stateful, schema state hoặc cơ chế sink cần đánh giá khôi phục riêng.

Nếu đổi điều kiện từ `amount_cents > 0` thành `amount_cents >= 0`, dòng e008 đã bị loại trong đợt cũ không tự xuất hiện lại chỉ vì bạn tiếp tục query từ tiến độ đã qua. Muốn tái xử lý lịch sử phải có kế hoạch backfill và cách công bố/ghi đích tránh trùng.

Không dùng thao tác xóa checkpoint làm cách sửa mọi lỗi. Trước hết xác định lỗi source, schema, sink, hạ tầng hay tương thích kế hoạch; giữ bằng chứng phục vụ khôi phục.

## 17. Hiểu giới hạn của cam kết xử lý

Cần tách ba lớp:

| Lớp | Ví dụ câu hỏi |
|---|---|
| Tiến độ xử lý của engine | Một batch nguồn đã được ghi nhận/commit chưa? |
| Bản sao nghiệp vụ trong source | Cùng `event_id` có xuất hiện trong hai tệp mới không? |
| Tác động ở hệ thống đích | Retry có làm gửi API hoặc ghi giao dịch lần nữa không? |

Fixture không có event_id trùng và file sink được dùng theo cơ chế streaming của nó. Việc đợt hai chỉ thêm hai dòng là kỳ vọng của luồng đã nêu, không phải bằng chứng mọi connector đều có cùng bảo đảm.

Nếu producer gửi e001 lần nữa trong một tệp mới, query stateless hiện tại vẫn coi đó là một dòng đầu vào mới hợp lệ. Checkpoint theo dõi tiến độ nguồn không tự suy ra hai sự kiện có cùng ý nghĩa nghiệp vụ.

Để loại trùng, cần định nghĩa:

- Khóa sự kiện nào xác định bản sao?
- Phạm vi thời gian cần giữ để nhận diện trùng?
- Có chấp nhận dữ liệu đến muộn đến mức nào?
- Giữ state ở đâu và khi nào được loại bỏ?
- Sink có hỗ trợ upsert hoặc idempotency thích hợp không?

Không thêm `dropDuplicates` một cách cơ học rồi bỏ qua state có thể tăng dài hạn. Đây là thay đổi thuật toán và hợp đồng, không chỉ một bước “làm sạch”.

Nếu tự ghi qua `foreachBatch`, hàm nhận một batch DataFrame cùng batch id. Đây là API dựa trên micro-batch; dùng batch id không tự tạo transaction hoặc bảng chống trùng ở đích. Xem [tài liệu DataStreamWriter.foreachBatch](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.DataStreamWriter.foreachBatch.html).

Phản ví dụ:

```python
# KHUNG Ý TƯỞNG, không chạy như giải pháp đã hoàn thiện:
#
# def send_batch(batch_df, batch_id):
#     for row in batch_df.collect():
#         call_external_api(row)
#
# accepted_stream.writeStream.foreachBatch(send_batch).start()
```

Mẫu này vừa thu toàn bộ batch về driver, vừa không có hợp đồng chống ghi lặp cho retry. Nên dùng connector/writer phù hợp, xử lý phân tán và thiết kế commit/idempotency theo đích.

## 18. Theo dõi query đang chạy và đọc progress đúng nghĩa

Đối tượng `StreamingQuery` cung cấp trạng thái và thông tin quản lý. Xem [API StreamingQuery](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.StreamingQuery.html).

```python
print({
    "id": query_second.id,
    "run_id": query_second.runId,
    "is_active": query_second.isActive,
    "status": query_second.status
})

progress = query_second.lastProgress

if progress is None:
    print("Chưa có bản ghi progress để hiển thị")
else:
    print({
        "batch_id": progress.get("batchId"),
        "num_input_rows": progress.get("numInputRows"),
        "input_rows_per_second": progress.get(
            "inputRowsPerSecond"
        ),
        "processed_rows_per_second": progress.get(
            "processedRowsPerSecond"
        ),
        "duration_ms": progress.get("durationMs"),
        "sources": progress.get("sources"),
        "sink": progress.get("sink")
    })
```

`lastProgress` là thông tin progress gần nhất, có thể chưa có giá trị khi query chưa tạo được progress. Xem [tài liệu StreamingQuery.lastProgress](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.StreamingQuery.lastProgress.html).

Các cách đọc cần thận trọng:

- `numInputRows` là đầu vào của tiến độ đang xem, không phải số dòng accepted đã ghi.
- `lastProgress` không phải tổng tích lũy của mọi batch.
- Một progress không có dòng mới không chứng minh query lỗi.
- `isActive=True` không chứng minh dữ liệu đã đủ mới so với SLA.
- Tốc độ xử lý lớn hơn tốc độ nhận trong một điểm đo chưa chứng minh backlog toàn hệ thống đã hết.

Trong fixture đợt đầu, tám dòng nguồn chỉ tạo bốn dòng sink. Không lấy `numInputRows` làm số lượng giao dịch hợp lệ.

`recentProgress` chỉ giữ lịch sử gần đây theo chính sách engine. Không dùng nó làm sổ kiểm toán vĩnh viễn của mọi dữ liệu. DataOps cần thu thập metric/log bên ngoài và đối chiếu sản phẩm dữ liệu theo phạm vi.

## 19. Chuyển sang micro-batch chạy lâu dài

Sau khi đã hoàn tất hai đợt AvailableNow, có thể tiếp tục cùng logic, nguồn, sink và checkpoint bằng processing-time trigger. Chỉ chạy đoạn này khi không còn query nào đang dùng checkpoint đó.

```python
# Đoạn tùy chọn, dùng sau khi query_second đã kết thúc.
query_live = (
    select_accepted(read_raw_stream())
    .writeStream
    .format("parquet")
    .outputMode("append")
    .option("path", output_uri)
    .option("checkpointLocation", checkpoint_uri)
    .queryName("accepted_events_v1")
    .trigger(processingTime="5 seconds")
    .start()
)

try:
    # Đợi tối đa 15 giây cho mục đích quan sát trong lab.
    ended = query_live.awaitTermination(15)
    if not ended:
        print("Query vẫn hoạt động; lab sẽ dừng query này")
finally:
    if query_live.isActive:
        query_live.stop()
```

Nếu không có tệp mới, không kỳ vọng thêm sáu dòng cũ vào đầu ra. Nếu cần tự thử tệp mới, dùng tên mới và mã sự kiện mới, đồng thời tính lại các kỳ vọng; không ghi đè ba tệp fixture đã công bố.

`awaitTermination(timeout)` chờ tới khi query kết thúc hoặc hết thời gian và có thể đưa exception nếu query lỗi. Nó không phải lệnh “chạy query đúng từng ấy giây rồi tự dừng”. Xem [tài liệu awaitTermination](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.StreamingQuery.awaitTermination.html).

`stop()` là thao tác dừng query đã được gọi. Xem [tài liệu StreamingQuery.stop](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.StreamingQuery.stop.html).

Trong triển khai lâu dài, tiến trình phải có cơ chế giữ sống, nhận tín hiệu dừng, báo lỗi và khởi động lại có kiểm soát. Không dừng mọi query của phiên dùng chung bằng một vòng lặp chỉ để kết thúc query của bài.

Việc dừng không xóa nguồn, sink hoặc checkpoint. Có thể tiếp tục từ checkpoint theo hợp đồng tương thích; vẫn cần xác nhận batch nào đã commit nếu điều tra sự cố.

## 20. Khi nào mới cân nhắc Continuous Processing?

Continuous Processing không phải cách tăng tốc tự động cho query micro-batch. Trong phiên bản bài dùng, chỉ một phạm vi hẹp của phép chiếu/lọc và connector được hỗ trợ; aggregation không thuộc phạm vi đó. `foreachBatch` cũng gắn với micro-batch, nên không dùng cho continuous.

Một câu hỏi thiết kế phù hợp là:

```text
source có hỗ trợ
AND sink có hỗ trợ
AND mọi phép biến đổi có hỗ trợ
AND ngữ nghĩa khôi phục phù hợp
AND tài nguyên đáp ứng mô hình thực thi
→ mới đánh giá continuous
```

Không chỉ kiểm tra `filter` ở giữa rồi bỏ qua source file và file sink ở hai đầu.

Ví dụ cấu hình mang tính minh họa dưới đây dùng rate source để sinh dữ liệu và console để debug. Đây là luồng độc lập, **không chạy cùng checkpoint của file → Parquet**:

```python
# MẪU THAM KHẢO cho chế độ continuous thử nghiệm.
# Chỉ start khi đã kiểm tra hỗ trợ của phiên bản và môi trường.
#
# continuous_input = (
#     spark.readStream
#     .format("rate")
#     .option("rowsPerSecond", 5)
#     .option("numPartitions", 1)
#     .load()
# )
#
# continuous_result = (
#     continuous_input
#     .filter(F.col("value") % 2 == 0)
#     .select("timestamp", "value")
# )
#
# continuous_query = (
#     continuous_result.writeStream
#     .format("console")
#     .outputMode("append")
#     .option("checkpointLocation", continuous_checkpoint_uri)
#     .trigger(continuous="1 second")
#     .start()
# )
```

`continuous_checkpoint_uri` trong mẫu là đường dẫn dành riêng cho query tham khảo, cần được định nghĩa trước nếu tự thử. Mẫu được để dưới dạng chú thích để không vô tình start một query vô hạn từ việc sao chép phần lab chính.

Rate và console là công cụ quan sát, không chứng minh ngữ nghĩa của source/sink sản xuất. Nếu tự chạy, cần quản lý đối tượng query và dừng đúng query; đừng để tiến trình nền tiếp tục phát dữ liệu ngoài thời gian lab.

Khoảng “1 second” ở continuous là khoảng ghi tiến độ, không biến stream thành các micro-batch một giây. Ngữ nghĩa at-least-once có thể yêu cầu xử lý bản sao theo hợp đồng đích.

Với yêu cầu lưu dữ liệu vào lakehouse, tổng hợp cửa sổ hoặc xử lý state, hãy kiểm tra connector và tính năng đang dùng thay vì mặc định mẫu continuous này áp dụng được.

## 21. Phân biệt event time, processing time và độ mới dữ liệu

Trong fixture, `event_ts` diễn tả thời điểm sự kiện xảy ra. Khi parse thành `event_time`, ta giữ một thuộc tính của dữ liệu.

**Processing time** là thời điểm hệ thống xử lý sự kiện. Chạy lại lab vào một ngày khác không làm event time của fixture biến thành ngày chạy.

| Mốc | Ví dụ câu hỏi |
|---|---|
| Event time | Giao dịch xảy ra lúc nào theo dữ liệu nguồn? |
| Thời điểm nguồn công bố | Tệp/message sẵn sàng để consumer nhận lúc nào? |
| Thời điểm xử lý | Batch bắt đầu và kết thúc lúc nào? |
| Thời điểm sink hiển thị | Người tiêu thụ đọc được kết quả khi nào? |

Một trigger 5 giây không có nghĩa mọi sự kiện xuất hiện ở sink trong 5 giây kể từ event time. Tệp có thể đến trễ nhiều giờ; backlog hoặc commit cũng có thể kéo dài.

Luồng chính chỉ lọc từng dòng và tạo `event_date`, nên không cần watermark chỉ để parse timestamp hoặc ghi cột ngày.

Watermark là một phần thiết kế xử lý event time và state, không phải bộ lọc mặc định giúp mọi stream “đúng thời gian”. Thêm watermark không tự sắp xếp lại toàn bộ sự kiện, không đổi múi giờ và không xóa mọi bản sao.

Nếu yêu cầu đổi thành “doanh thu theo cửa sổ 10 phút”:

- Cần xác định cửa sổ dựa trên event time nào.
- Cần quy tắc dữ liệu đến muộn và thời điểm kết quả được xem là hoàn tất.
- Cần output mode và sink thích hợp với việc kết quả có thể thay đổi.
- Cần ngân sách state, số khóa, thời gian giữ và cách khôi phục.
- Cần kiểm tra giới hạn hỗ trợ của engine/phiên bản.

Đó là thay đổi yêu cầu và thuật toán. Không thay dòng `select` bằng `groupBy` rồi mặc định toàn bộ cấu hình Parquet append hiện tại vẫn đúng.

## 22. Nhận diện lỗi theo lớp thay vì đặt lại checkpoint

| Hiện tượng | Điều cần kiểm tra | Cách phản ứng có mục tiêu |
|---|---|---|
| Tạo DataFrame nhưng không có đầu ra | Query đã `start` chưa? Có source mới không? | Kiểm tra writer và vòng đời query |
| Query active nhưng không có dòng mới | Nguồn rỗng, giới hạn source, backlog hay sink? | Đọc status, progress, log và dữ liệu nguồn |
| Query lỗi ngay khi start | Phép toán/output mode/sink có tương thích không? | Sửa kế hoạch theo phạm vi hỗ trợ |
| Query lỗi khi đọc tệp mới | JSON, schema hoặc kiểu dữ liệu sai? | Điều tra tệp và hợp đồng parser |
| Query lỗi khi commit | Quyền, storage, connector hoặc tài nguyên đích? | Giữ checkpoint, xử lý nguyên nhân đích |
| Restart không nhận tệp cũ như mới | Tiến độ đã ghi nhận tệp đó? | Phân biệt tiếp tục với replay/backfill |
| Có event_id trùng ở sink | Source có bản sao nghiệp vụ hoặc writer retry không? | Kiểm tra khóa, source và cơ chế sink |
| Đổi logic nhưng quá khứ không đổi | Query đã đi qua phạm vi đó? | Thiết kế backfill/migration rõ ràng |
| Nhiều query trong phiên | Query nào sở hữu checkpoint và đích? | Dừng đúng query, không xóa toàn phiên |

Một lỗi do parser không được sửa bằng cách đổi checkpoint. Một lỗi quyền ghi cũng không hết bằng cách đổi tên query. Mỗi thao tác cần gắn với giả thuyết cụ thể.

Với source file, có thể đọc riêng một tệp nghi ngờ bằng batch để kiểm tra sau khi xác định phạm vi. Không sửa/xóa tệp đang thuộc nguồn chỉ để làm query tiếp tục mà chưa có hợp đồng xử lý lỗi.

Trong sản xuất, cần có nguồn thô hoặc cơ chế lưu giữ phục vụ điều tra và tái xử lý. Nếu dữ liệu nguồn bị mất trước khi query có thể phục hồi, checkpoint không tự tạo lại nội dung đã biến mất.

Không nhầm `query.isActive=False` với “thành công”. AvailableNow kết thúc bình thường, người dùng dừng, driver chết và query lỗi đều cần phân biệt qua vòng đời, exception và đối chiếu đích.

## 23. Định cỡ và quan sát luồng đầu tiên

Thiết kế ban đầu nên chọn mức tải dễ hiểu trước khi tối ưu chi tiết. Với file source, giới hạn số tệp giúp chia công việc, nhưng byte và số dòng mỗi tệp vẫn có thể lệch.

Một ví dụ suy luận tự tạo:

```text
Trigger mong muốn: 5 giây
Thời gian xử lý thực tế mỗi batch: 12 giây
Dữ liệu mới tiếp tục đến trong lúc xử lý
→ cần xem khả năng tích lũy backlog;
  đặt interval nhỏ hơn không tự tăng throughput.
```

Các chỉ số cần theo dõi cho luồng Data Engineering:

| Nhóm | Câu hỏi cần trả lời |
|---|---|
| Sức khỏe query | Có đang chạy, lỗi, restart lặp hoặc bị timeout không? |
| Tiến độ nguồn | Đã xử lý tới phạm vi/offset nào? Có dữ liệu chờ không? |
| Độ mới sản phẩm | Kết quả ở sink trễ so với event time hoặc thời điểm công bố bao lâu? |
| Chất lượng | Bao nhiêu dòng được chấp nhận, loại, thiếu trường hoặc vi phạm miền? |
| Tài nguyên | Task chậm, shuffle, GC, spill hoặc đích ghi nghẽn ở đâu? |
| Lưu trữ | Tệp đầu ra, checkpoint và metadata có tăng bất thường không? |
| Tính đúng | Số dòng, khóa, tổng và quy tắc quan trọng có được bảo toàn không? |

Không diễn giải mọi metric là có cùng ý nghĩa với mọi source. Rate source sinh số để thử; file source theo dõi tệp; Kafka theo dõi offset của partition. Dữ liệu quan sát cần được đặt trong hợp đồng của connector.

Một query stateless có thể vẫn có task kéo dài vì tệp lớn, UDF nặng hoặc sink chậm. Một query stateful còn có thêm chi phí giữ và cập nhật trạng thái. Phải tìm đúng tầng trước khi tăng số executor.

Các lần ghi micro-batch có thể tạo nhiều tệp nhỏ ở sink. Đây là vấn đề vòng đời lưu trữ cần theo dõi và bảo trì bằng cơ chế phù hợp, không phải lý do để dồn mọi batch thành một task hoặc thu về Python driver.

## 24. Biên bản thực hành của bài

Người học có thể dùng trình tự sau, không cần chạy ví dụ continuous tham khảo:

1. Tạo thư mục gốc lab mới và phiên local.
2. Tạo ba bộ record; công bố chỉ tệp 001 và 002.
3. Định nghĩa schema, reader, quy tắc chất lượng và chọn cột.
4. Kiểm tra `isStreaming` và schema, không gọi action batch trên stream.
5. Start AvailableNow với Parquet append và checkpoint riêng.
6. Chờ thành công, đọc snapshot đầu ra và đối chiếu 4 dòng, 7.000 cent.
7. Công bố tệp 003, start lại cùng query logic và checkpoint.
8. Đối chiếu 6 dòng, 11.000 cent, id query giữ nguyên và run id đổi.
9. Đọc snapshot nguồn bằng batch để kiểm tra 6 accepted và 4 rejected.
10. Nếu muốn, quan sát processing-time query trong thời gian giới hạn rồi dừng đúng query.

Bảng ghi nhận kết quả:

| Mục | Kỳ vọng | Kết quả tự ghi |
|---|---|---|
| Đợt đầu | 4 dòng sink, 7.000 cent | Chưa chạy |
| Đợt hai tích lũy | 6 dòng sink, 11.000 cent | Chưa chạy |
| ID đầu ra cuối | e001, e002, e005, e007, e009, e010 | Chưa chạy |
| Dòng bị loại | e003, e004, e006, e008 | Chưa chạy |
| Query id qua restart | Giữ nguyên từ checkpoint | Chưa chạy |
| Run id qua restart | Thay đổi | Chưa chạy |
| Query lab sau kết thúc | Không còn query do lab khởi chạy đang hoạt động | Chưa chạy |

Chỉ thay “chưa chạy” bằng kết quả thực sự quan sát. Không ghi một giá trị batch id, thời gian hoặc file count cố định khi bài chưa chạy và những đại lượng đó còn phụ thuộc execution.

Để bắt đầu lại một lab độc lập, chọn `structured_streaming_lab_run_02` hoặc một tên gốc mới chưa có. Để thực hành **tiếp tục**, giữ đúng gốc đang có và không chạy lại phần tạo nguồn cũ. Hai mục đích này khác nhau.

Không xóa các thư mục bằng một script rộng chỉ để dọn bài. Khi muốn dọn lab sau khi đã dừng query, người học cần xác nhận đúng đường dẫn lab độc lập theo chính sách môi trường.

## 25. Bài tập

Làm phần đề trước rồi xem phần tự đối chiếu.

### Bài 1 — Phân biệt đối tượng và vòng đời

Một chương trình đã tạo `raw_stream = spark.readStream.schema(...).json(...)` và `accepted_stream = select_accepted(raw_stream)`, sau đó kết thúc tiến trình.

- Dữ liệu đã được xử lý và ghi chưa?
- Đối tượng nào cần được tạo để query bắt đầu?
- `accepted_stream.isStreaming=True` có chứng minh query đang chạy không?

### Bài 2 — Tính fixture

Dùng đúng bảng 10 sự kiện của bài.

- Sau hai tệp đầu, mã nào được ghi và tổng tiền là bao nhiêu?
- Sau tệp thứ ba, số dòng và tổng tiền tích lũy là bao nhiêu?
- Vì sao dòng e006 không được coi là amount bằng 0 rồi chấp nhận?

### Bài 3 — Trigger và thời gian chờ

Một query đặt `processingTime="5 seconds"`, nhưng batch mất 12 giây.

- Có bảo đảm batch kế tiếp bắt đầu theo lịch và chạy chồng lên batch hiện tại không?
- Gọi `awaitTermination(15)` có tự dừng query sau 15 giây không?
- Trong lab, phần nào thực sự dừng query nếu nó còn active?

### Bài 4 — Chọn cơ chế chạy

Đánh giá ba yêu cầu:

1. File JSON → lọc dòng → Parquet, chạy định kỳ rồi dừng sau phần sẵn có.
2. Query có aggregate theo cửa sổ và cần nhận dữ liệu lâu dài.
3. Rate source → select/filter đơn giản → console, dùng để xem Continuous Processing.

Với từng yêu cầu, nêu cơ chế cần đánh giá và điều kiện hỗ trợ cần kiểm tra. Có thể chỉ đổi mọi query sang `continuous` không?

### Bài 5 — Checkpoint và backfill

Sau khi đợt đầu đã xử lý, người viết mã đổi quy tắc `amount_cents > 0` thành `amount_cents >= 0` rồi tiếp tục cùng checkpoint.

- e008 có tự được đọc lại chỉ vì quy tắc đổi không?
- Xóa checkpoint rồi ghi cùng đích cũ có phải kế hoạch backfill hoàn chỉnh không?
- Cần xác định những gì để tái xử lý lịch sử?

### Bài 6 — Dữ liệu trùng nghiệp vụ

Producer gửi thêm một tệp mới có bản sao e001 với cùng nội dung. Query vẫn chỉ select/filter như bài.

- Checkpoint có tự loại bản sao theo event_id không?
- Cần thêm hợp đồng gì nếu sản phẩm yêu cầu mỗi sự kiện chỉ xuất hiện một lần?
- Vì sao thêm deduplication có thể làm thay đổi nhu cầu state?

### Bài 7 — Đọc progress

Trong một progress, `numInputRows = 4`. Sau khi xử lý, sink chỉ tăng hai dòng.

- Có chắc đã mất dữ liệu do engine không?
- `lastProgress` có phải tổng mọi batch từ đầu query không?
- Cần đối chiếu những gì để giải thích?

### Bài 8 — Quản lý nhiều sink

Một query accepted đã có checkpoint A. Người viết mã dùng checkpoint A để start thêm một query ghi rejected sang đích khác.

- Cách dùng checkpoint này có hợp lệ như một thiết kế hai sink không?
- Hai query độc lập có tự commit nguyên tử cùng nhau không?
- Nếu một sink thành công còn sink kia lỗi, báo cáo vận hành cần thể hiện điều gì?

### Bài 9 — Event time và watermark

Query chỉ parse timestamp, lọc amount dương và ghi từng sự kiện ra Parquet.

- Có cần watermark chỉ để tạo `event_date` không?
- Trigger 5 giây có bảo đảm độ trễ từ event time dưới 5 giây không?
- Nếu thêm tổng hợp cửa sổ, cần bổ sung những quyết định nào?

## 26. Tự đối chiếu

**Bài 1.** Chưa có query được start nên chưa có cơ sở nói dữ liệu đã được xử lý và ghi. Cần cấu hình `writeStream`, gọi `start()`, giữ và quản lý `StreamingQuery`. `isStreaming` chỉ nói kế hoạch có nguồn streaming, không phản ánh trạng thái thực thi.

**Bài 2.** Đợt đầu ghi e001, e002, e005, e007, tổng 7.000 cent. Sau tệp 003 có 6 dòng và 11.000 cent. e006 thiếu tiền; hợp đồng yêu cầu tiền hiện diện và dương. Ngay cả đổi null thành 0 thì 0 vẫn không dương, nhưng tự thay null cũng làm thay đổi dữ liệu và cần quy tắc riêng.

**Bài 3.** Không. Interval không phải cách chạy chồng các batch để đáp ứng deadline. Timeout của `awaitTermination` chỉ giới hạn chờ; nhánh `finally` gọi `stop()` trên query còn active mới dừng query trong lab.

**Bài 4.** Yêu cầu 1 phù hợp để đánh giá micro-batch AvailableNow với file source và Parquet append. Yêu cầu 2 cần micro-batch cùng thiết kế event time/state/output mode/sink phù hợp, không thuộc mẫu continuous chỉ select/filter. Yêu cầu 3 là ví dụ debug có thể đánh giá phạm vi continuous thử nghiệm của phiên bản. Không đổi mọi query sang continuous chỉ bằng một dòng trigger.

**Bài 5.** Không tự đọc lại e008 khi tiến độ đã qua tệp chứa nó. Xóa checkpoint không quyết định cách xử lý dữ liệu đã có ở sink và có thể phá cơ sở tiếp tục. Cần phạm vi nguồn/snapshot, quy tắc mới, đích phiên bản hoặc cách thay thế/upsert, đối chiếu trước/sau và quy trình công bố tránh trùng.

**Bài 6.** Không. Tệp mới là dữ liệu nguồn mới dù có cùng event_id. Cần định nghĩa khóa bản sao, thời gian giữ nhận diện trùng, dữ liệu trễ và cơ chế sink. Lưu dấu các khóa đã gặp giữa các batch cần state hoặc cơ chế idempotency ngoài query, có chi phí và chính sách vòng đời.

**Bài 7.** Chưa chắc mất dữ liệu. Có thể hai dòng bị lọc theo hợp đồng. `lastProgress` chỉ là tiến độ gần nhất, không phải tổng đầu đời. Đối chiếu dữ liệu nguồn của phạm vi đó, quy tắc accepted/rejected, progress và kết quả đã commit của sink.

**Bài 8.** Không dùng chung checkpoint cho hai query logic và đích khác nhau. Hai query độc lập không tự có transaction chung. Cần báo trạng thái từng sink, phần đã commit/chưa commit và kế hoạch khôi phục tương ứng; không báo thành công toàn bộ chỉ vì một nhánh đã xong.

**Bài 9.** Không cần watermark chỉ để parse hoặc tạo cột ngày trong phép biến đổi stateless. Trigger không bảo đảm độ trễ từ event time vì còn thời gian đến nguồn, backlog, xử lý và sink. Aggregate cửa sổ cần quy tắc cửa sổ, watermark/dữ liệu trễ, state, thời điểm kết quả hoàn tất và mode/sink tương thích.

## 27. Những quyết định cần rõ ở một query đầu tiên

Trước khi đưa một luồng vào vận hành, hãy giải thích được:

- **Kế hoạch nào đang chạy?** DataFrame đã start thành query hay mới chỉ được định nghĩa?
- **Dữ liệu mới là gì?** Source nhận diện, giữ và replay dữ liệu ra sao?
- **Kết quả nào được phát?** Quy tắc chất lượng, output mode và sink có khớp không?
- **Query chạy theo cơ chế nào?** Micro-batch lâu dài, AvailableNow hay continuous đã xác nhận hỗ trợ?
- **Tiếp tục dựa vào đâu?** Checkpoint, metadata sink và hợp đồng tương thích được quản lý thế nào?
- **Thành công được chứng minh bằng gì?** Vòng đời query, tiến độ và đối chiếu sản phẩm dữ liệu cần được xem cùng nhau.

Một streaming DataFrame là điểm bắt đầu của kế hoạch. Một luồng Data Engineering hoàn chỉnh còn cần nguồn có hợp đồng, phép toán được hỗ trợ, đích ghi có ngữ nghĩa rõ và vòng đời query có thể quan sát, dừng và khôi phục.