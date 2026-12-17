# Khôi phục, nâng cấp và kiểm tra thay đổi không tương thích với checkpoint

## 1. Mục tiêu và phạm vi

Một truy vấn Structured Streaming có thể chạy nhiều tháng và tích lũy tiến độ nguồn, trạng thái tổng hợp cùng thông tin commit ở đích. Khi sửa mã hoặc nâng runtime, câu hỏi không chỉ là “ứng dụng có start được không” mà còn là “tiến độ và dữ liệu cũ có tiếp tục mang đúng ý nghĩa không”.

Bài này giúp bạn:

- Phân biệt recovery, replay, backfill, upgrade và rollback.
- Nhận diện thay đổi tác động đến source, sink, state và ngữ nghĩa dữ liệu.
- Lập kế hoạch kiểm tra trước khi tái sử dụng checkpoint.
- Thực hành tiếp tục một query cùng hợp đồng và replay một phiên bản logic mới ra đích riêng.
- Xác định điều kiện chuyển luồng và quay lại khi có sự cố.
- Tránh mất hoặc trùng dữ liệu do xóa checkpoint, đổi sink hoặc khôi phục riêng một phần trạng thái.

Ví dụ mã dùng **Spark/PySpark 3.5.10, Python 3.10 và JDK 17**, mô hình PySpark cổ điển, micro-batch, JSON file source và Parquet sink. Không cần dịch vụ ngoài hoặc table format bổ sung.

Toàn bộ fixture và tình huống trong bài là **dữ liệu tự tạo để giảng dạy**. Mã, assertion và ma trận thử nghiệm chưa được thực thi trong quá trình biên soạn. Lab cùng phiên bản kiểm tra cách tiếp tục tiến độ và replay logic; nó không phải chứng nhận tương thích giữa hai bản Spark bất kỳ.

## 2. Năm thao tác có mục tiêu khác nhau

| Thao tác | Mục tiêu | Câu hỏi trung tâm |
|---|---|---|
| Recovery | Tiếp tục công việc đã chạy | Có thể dùng lại tiến độ/state cũ theo cùng hợp đồng không? |
| Replay | Đọc lại một phạm vi nguồn | Dữ liệu nào được đọc lại và ghi đích nào? |
| Backfill | Bổ sung hoặc tính lại lịch sử | Phạm vi, quy tắc và cách hợp nhất với dữ liệu hiện có là gì? |
| Upgrade | Thay runtime, connector hoặc dependency | Phiên bản mới có đọc và tiếp tục đúng trạng thái cũ không? |
| Rollback | Quay về một phương án đã biết | Mã cũ còn đọc được checkpoint/đích đã bị bản mới thay đổi không? |

Restart là một thao tác khởi động lại tiến trình/query, chưa nói nó thuộc mục tiêu nào. Restart cùng checkpoint khác với start bằng checkpoint mới trên cùng nguồn.

Ví dụ:

```text
Query A đã xử lý nguồn đến phạm vi X.

Tiếp tục:
  Giữ tiến độ và xử lý phần mới sau X.

Replay:
  Chủ động đọc lại một phạm vi có thể bao gồm trước X.

Nâng runtime:
  Thay engine nhưng muốn giữ ý nghĩa tiến độ/state.

Đổi quy tắc lịch sử:
  Có thể phải tạo sản phẩm mới từ replay,
  thay vì chỉ tiếp tục trên phần nguồn chưa xử lý.
```

Không dùng một lệnh “xóa checkpoint rồi restart” cho tất cả mục tiêu này. Nó bỏ đi một phần cơ sở xác định đã xử lý đến đâu, trong khi dữ liệu đích có thể vẫn còn.

## 3. Checkpoint là một phần của hợp đồng khôi phục

Checkpoint có thể chứa thông tin tiến độ nguồn, batch, commit và trạng thái phục vụ các phép toán giữ lịch sử. Nội dung cụ thể phụ thuộc query, source, sink, provider và phiên bản.

Một bố cục minh họa có thể gồm:

```text
checkpoint/
  metadata
  offsets/
  commits/
  sources/
  state/        # Khi query có phép toán stateful tương ứng.
```

Đây là ví dụ để hiểu vai trò, không phải API ổn định để tự chỉnh file. Không giả định mọi checkpoint đều có đủ các thư mục này hoặc có cùng nội dung giữa các phiên bản.

Phải đặt checkpoint cạnh các thành phần còn lại trong mô hình:

```mermaid
flowchart LR
    R[Nguồn còn khả năng replay] --> Q[Kế hoạch query]
    C[Checkpoint tiến độ và state] --> Q
    Q --> S[Commit của sink]
    S --> D[Sản phẩm dữ liệu]
    V[Runtime, connector và logic] --> Q
```

Bản sao checkpoint không tự là bản sao dữ liệu nguồn. Nó cũng không tự là backup của bảng đích, transaction log, khóa idempotency hay các tác động ngoài như gửi API.

Một query stateless vẫn cần tiến độ để tiếp tục đúng. Một query stateful còn cần schema và ý nghĩa của state tương thích với kế hoạch đang phục hồi.

Đừng đọc hoặc sửa thủ công offset/commit/state để “đồng bộ số batch” nếu không có một quy trình sửa chữa được nền tảng hỗ trợ cho trường hợp cụ thể.

## 4. Ba lớp tương thích cần đánh giá riêng

| Lớp | Ví dụ thay đổi | Rủi ro |
|---|---|---|
| Biểu diễn và thực thi | Runtime, connector, state format, thư viện | Không đọc được hoặc không tiếp tục đúng trạng thái |
| Hợp đồng query | Số source, khóa aggregate, sink, output schema | Tiến độ/state cũ không còn khớp kế hoạch |
| Ngữ nghĩa sản phẩm | Filter, parse, múi giờ, lookup, quy tắc làm tròn | Query chạy nhưng dữ liệu mang ý nghĩa khác |

Một thay đổi có cùng output schema vẫn có thể làm báo cáo sai ý định. Ví dụ, đổi công thức từ tiền trước thuế sang tiền sau thuế nhưng vẫn giữ một cột long tên `amount_cents`.

Ngược lại, ứng dụng có thể bị từ chối ngay do schema state đổi. Lỗi khởi động giúp phát hiện một số trường hợp, nhưng không phải mọi thay đổi sai nghĩa đều gây exception.

Có bốn kết quả phân loại hữu ích:

- **Tiếp tục có điều kiện:** có cơ sở hỗ trợ và cần kiểm chứng đúng phạm vi.
- **Tạo epoch/đích mới:** logic hoặc hợp đồng cần tái dựng.
- **Chưa đủ bằng chứng:** thiếu thông tin phiên bản, state hoặc connector.
- **Không triển khai:** kế hoạch hiện tại vi phạm điều kiện đã biết.

Không coi “engine chấp nhận” là đồng nghĩa “báo cáo lịch sử đã được tính lại”.

## 5. Nhận diện thay đổi source và sink

Trong Spark 3.5.10, đổi số hoặc loại nguồn và đổi tập nguồn đang theo dõi không phải thao tác tùy ý trên checkpoint cũ; đổi sink cũng có giới hạn theo từng trường hợp. Đường dẫn output của file sink không được thay như một cách chuyển đích nhưng giữ nguyên checkpoint. Xem [ngữ nghĩa khôi phục sau thay đổi query](https://spark.apache.org/docs/3.5.10/structured-streaming-programming-guide.html#recovery-semantics-after-changes-in-a-streaming-query).

Các tình huống tự tạo để thảo luận:

| Đề xuất | Quyết định thiết kế cần có |
|---|---|
| Đọc thư mục giao dịch khác bằng checkpoint cũ | Xác định query/source mới và phạm vi replay |
| Thêm một stream hoàn tiền vào query | Không coi tiến độ một source cũ là tiến độ đầy đủ của hai source |
| Đổi `output/orders_v1` sang `output/orders_v2` | Với file sink, tạo checkpoint mới cho đích mới theo kế hoạch |
| Giảm số tệp lấy mỗi trigger | Kiểm tra tùy chọn source và tác động batch size |
| Chuyển sink sang cơ sở dữ liệu | Thiết kế commit, retry và dữ liệu lịch sử của đích mới |

Đích mới không tự có dữ liệu quá khứ đã được query cũ đi qua. Nếu muốn nó chứa lịch sử, cần replay/backfill, không chỉ thay URI.

Với Kafka, `startingOffsets` dùng khi tạo query mới; khi resume từ checkpoint, tiến độ khôi phục là cơ sở tiếp tục. Thay `startingOffsets` không phải nút reset query cũ. Xem [hướng dẫn Kafka cho Structured Streaming](https://spark.apache.org/docs/3.5.10/structured-streaming-kafka-integration.html).

Nếu offset đã hết retention hoặc tệp nguồn bị mất, checkpoint không tạo lại nội dung đó. Cần kiểm tra khả năng đọc phạm vi cần phục hồi trước khi quyết định cắt luồng.

## 6. Thay đổi state cần xem cả schema lẫn ý nghĩa

State thường gắn với khóa và giá trị mà toán tử duy trì qua batch. Trong Spark 3.5.10, không nên thay số/kiểu khóa aggregate, cột deduplication hoặc schema/join type của stream-stream join rồi kỳ vọng state cũ tự được chuyển đổi.

Các ví dụ kế hoạch **không thực thi trên checkpoint đang dùng**:

```python
# Thiết kế cũ:
# df.groupBy("store_id").agg(F.sum("amount_cents"))

# Thay đổi grain của state:
# df.groupBy("store_id", "currency").agg(F.sum("amount_cents"))

# Thêm loại aggregate có trạng thái khác:
# df.groupBy("store_id").agg(
#     F.sum("amount_cents"),
#     F.countDistinct("event_id")
# )
```

Một state trước đây có một tổng cho mỗi store không tự biết chia tổng đó sang từng currency. Có thể không có đủ thông tin lịch sử trong state để thực hiện phép chuyển đổi dù bạn biết schema mới.

Các cấu hình gắn với khôi phục như số partition state, provider và chính sách nhiều watermark cũng cần được quản lý. Không đổi `spark.sql.shuffle.partitions` của query stateful như một chỉnh sửa hiệu năng vô hại trong cùng checkpoint.

Chuyển snapshot checkpointing sang changelog checkpointing trong **cùng RocksDB provider** là một tính năng khác với chuyển provider. Một cơ chế chuyển đổi được tài liệu phiên bản hỗ trợ không cho phép suy ra mọi loại state migration đều hợp lệ.

Với window, thay độ dài cửa sổ hoặc quy tắc căn mốc còn làm thay nghĩa khóa thời gian. Ngay cả khi kiểu dữ liệu vẫn là timestamp, kết quả quá khứ không tự được phân nhóm lại.

## 7. Tạo bảng hợp đồng và diff trước khi chạy

Không cần đợi query lỗi mới phát hiện đổi source hay grain. Một manifest do ứng dụng quản lý giúp review thay đổi có chủ đích.

Ví dụ minh họa, không đọc trực tiếp file nội bộ checkpoint:

```python
old_contract = {
    "pipeline_epoch": "store-revenue-v1",
    "source_kind": "file-json",
    "source_identity": "orders-input",
    "sink_kind": "parquet",
    "sink_identity": "accepted-output-v1",
    "output_mode": "append",
    "business_rule": "paid-positive",
    "output_columns": [
        ("event_id", "string"),
        ("store_id", "string"),
        ("event_time", "timestamp"),
        ("amount_cents", "bigint")
    ],
    "stateful": False,
    "state_contract": None
}

new_contract = {
    **old_contract,
    "pipeline_epoch": "store-revenue-v2",
    "sink_identity": "accepted-output-v2",
    "business_rule": "paid-at-least-1500"
}

changes = {
    key: {
        "old": old_contract.get(key),
        "new": new_contract.get(key)
    }
    for key in old_contract.keys() | new_contract.keys()
    if old_contract.get(key) != new_contract.get(key)
}
```

Đây là mô hình ứng dụng, không phải định dạng checkpoint Spark hoặc bộ kiểm tra tương thích chính thức.

Manifest hữu ích còn có exact runtime artifact, Python/JDK, connector, phiên bản mã và cấu hình có ảnh hưởng. Tên URI logic cần được ánh xạ tới resource thật trong môi trường.

Một bộ guard ứng dụng có thể từ chối thay đổi các trường không được phê duyệt trước `start()`. Guard giúp giảm sai sót vận hành nhưng không chứng minh một runtime mới đọc được state cũ hoặc giữ nguyên mọi hành vi SQL.

## 8. Fixture cho recovery và phiên bản logic mới

Dùng một source gồm ba đợt, mỗi tệp được công bố hoàn chỉnh rồi giữ bất biến. Ngày event time là 2025-01-01 UTC.

| Đợt | event_id | store_id | amount_cents | status |
|---|---|---|---:|---|
| A | e101 | s1 | 1.000 | paid |
| A | e102 | s2 | 2.000 | paid |
| A | e103 | s3 | 500 | cancelled |
| B | e104 | s1 | 1.500 | paid |
| B | e105 | s2 | 0 | paid |
| B | e106 | s3 | 2.500 | paid |
| C | e107 | s1 | 700 | paid |
| C | e108 | s2 | 1.800 | paid |

Số tiền là cent giả lập. Hai phiên bản sản phẩm được định nghĩa rõ:

- **v1:** nhận status paid và amount_cents lớn hơn hoặc bằng 1.
- **v2:** nhận status paid và amount_cents lớn hơn hoặc bằng 1.500.

Cùng schema không có nghĩa cùng tập dữ liệu. Các kỳ vọng:

| Mốc | v1: số dòng/tổng | v2: số dòng/tổng |
|---|---|---|
| Chỉ A | 2 / 3.000 | 1 / 2.000 nếu tính theo v2 |
| A và B | 4 / 7.000 | 3 / 6.000 |
| A, B và C | 6 / 9.500 | 4 / 7.800 |

Trong lab, v2 chỉ được tạo sau khi v1 đã xử lý A/B. Nó replay toàn bộ A/B bằng checkpoint mới và đích mới, không sửa logic của query v1 tại chỗ.

Bài thực hành gồm:

1. v1 xử lý A rồi kết thúc AvailableNow.
2. v1 restart cùng checkpoint để xử lý B.
3. v2 dùng logic mới, checkpoint mới và đích riêng để đọc lại A/B.
4. Công bố C, cho cả hai query xử lý lần lượt.
5. Đối chiếu với các phép biến đổi batch tương ứng.

Đây là recovery sau một điểm dừng có kiểm soát. Nó chưa mô phỏng process crash trong batch, lỗi giữa sink commit và progress commit hoặc khôi phục stateful sau nâng runtime.

## 9. Chuẩn bị phiên và đường dẫn riêng của lab

Tạo một gốc lab mới chưa tồn tại:

```python
from pathlib import Path
import json

from pyspark.sql import SparkSession, functions as F
from pyspark.sql.types import (
    StructType, StructField, StringType, LongType
)

spark = (
    SparkSession.builder
    .master("local[4]")  # Chỉ dành cho lab một máy.
    .appName("checkpoint-recovery-and-migration")
    .config("spark.sql.session.timeZone", "UTC")
    .config("spark.sql.shuffle.partitions", "4")
    .getOrCreate()
)

lab_root = Path("./checkpoint_migration_lab_01").resolve()
lab_root.mkdir(parents=True, exist_ok=False)

input_dir = lab_root / "input"
staging_dir = lab_root / "staging"
v1_output_dir = lab_root / "output_v1"
v2_output_dir = lab_root / "output_v2"
v1_checkpoint_dir = lab_root / "checkpoints" / "v1"
v2_checkpoint_dir = lab_root / "checkpoints" / "v2"

input_dir.mkdir()
staging_dir.mkdir()
v1_checkpoint_dir.parent.mkdir()

input_uri = input_dir.as_uri()
v1_output_uri = v1_output_dir.as_uri()
v2_output_uri = v2_output_dir.as_uri()
v1_checkpoint_uri = v1_checkpoint_dir.as_uri()
v2_checkpoint_uri = v2_checkpoint_dir.as_uri()
```

Input, output và checkpoint tách biệt. Không tạo v2 bằng cách copy checkpoint v1 rồi chỉ thay output URI.

Trong cụm nhiều máy, phải dùng storage dùng chung và connector được hỗ trợ. URI local trong ví dụ chỉ phù hợp cho phiên local.

Nếu môi trường đã có SparkSession, dùng phiên đó và kiểm tra runtime/config thực tế. Thay package Python trong khi JVM cũ vẫn đang chạy không tự nâng được toàn bộ runtime.

Tạo fixture:

```python
def event(event_id, store_id, minute, amount_cents, status):
    return {
        "event_id": event_id,
        "store_id": store_id,
        "event_ts": f"2025-01-01T00:{minute:02d}:00Z",
        "amount_cents": amount_cents,
        "status": status
    }

phases = {
    "A": [
        event("e101", "s1", 0, 1000, "paid"),
        event("e102", "s2", 1, 2000, "paid"),
        event("e103", "s3", 2, 500, "cancelled")
    ],
    "B": [
        event("e104", "s1", 3, 1500, "paid"),
        event("e105", "s2", 4, 0, "paid"),
        event("e106", "s3", 5, 2500, "paid")
    ],
    "C": [
        event("e107", "s1", 6, 700, "paid"),
        event("e108", "s2", 7, 1800, "paid")
    ]
}

def publish_phase(phase_name):
    name = f"phase_{phase_name}.json"
    temporary_file = staging_dir / (name + ".pending")
    destination = input_dir / name

    if temporary_file.exists() or destination.exists():
        raise FileExistsError(name)

    content = "".join(
        json.dumps(row, ensure_ascii=False) + "\n"
        for row in phases[phase_name]
    )
    temporary_file.write_text(content, encoding="utf-8")
    temporary_file.rename(destination)
```

Chỉ gọi publish theo đúng các bước tiếp theo. Không đưa cả ba tệp vào nguồn trước khi khảo sát recovery.

Hàm ghi hoàn chỉnh ở staging rồi chuyển vào input, dành cho cùng filesystem local. Hệ thống thật cần cơ chế công bố tương ứng với storage; không sửa tệp đã được source theo dõi.

## 10. Tách logic sản phẩm khỏi cấu hình checkpoint

```python
input_schema = StructType([
    StructField("event_id", StringType(), True),
    StructField("store_id", StringType(), True),
    StructField("event_ts", StringType(), True),
    StructField("amount_cents", LongType(), True),
    StructField("status", StringType(), True)
])

def accepted_projection(df, minimum_cents):
    return (
        df
        .filter(
            (F.col("status") == "paid")
            & F.col("amount_cents").isNotNull()
            & (F.col("amount_cents") >= minimum_cents)
        )
        .select(
            "event_id",
            "store_id",
            F.to_timestamp(
                "event_ts", "yyyy-MM-dd'T'HH:mm:ssX"
            ).alias("event_time"),
            "amount_cents"
        )
    )

def read_source_stream(max_files_per_trigger=1):
    return (
        spark.readStream
        .schema(input_schema)
        .option("mode", "FAILFAST")
        .option("maxFilesPerTrigger", max_files_per_trigger)
        .json(input_uri)
    )

def start_v1(max_files_per_trigger=1):
    rows = accepted_projection(
        read_source_stream(max_files_per_trigger),
        minimum_cents=1
    )
    return (
        rows.writeStream
        .format("parquet")
        .outputMode("append")
        .option("path", v1_output_uri)
        .option("checkpointLocation", v1_checkpoint_uri)
        .queryName("accepted_events_v1")
        .trigger(availableNow=True)
        .start()
    )

def start_v2():
    rows = accepted_projection(
        read_source_stream(),
        minimum_cents=1500
    )
    return (
        rows.writeStream
        .format("parquet")
        .outputMode("append")
        .option("path", v2_output_uri)
        .option("checkpointLocation", v2_checkpoint_uri)
        .queryName("accepted_events_v2")
        .trigger(availableNow=True)
        .start()
    )
```

Fixture đều có timestamp hợp lệ. Với nguồn thật, bổ sung hợp đồng parser, null, timezone và dữ liệu bị từ chối; đây không phải một hệ thống chất lượng hoàn chỉnh.

Hàm v1 cố định đích và checkpoint, tránh vô tình đổi một URI khi tiếp tục. Hàm v2 có danh tính riêng. Dùng chung source để replay là có chủ đích vì dữ liệu lab bất biến và hữu hạn.

Không chạy hai instance của v1 cùng checkpoint. Có thể thiết kế hai query đọc cùng source với checkpoint/đích riêng, nhưng cần biết chi phí và khả năng connector. Lab chạy tuần tự để dễ quan sát.

## 11. Recovery v1 sau một lần dừng có kiểm soát

Hàm chờ phải phân biệt thành công, timeout và exception:

```python
def finish_query(query, timeout_seconds=60):
    try:
        done = query.awaitTermination(timeout_seconds)
        if not done:
            raise TimeoutError(
                "Query chưa hoàn tất; xem progress và log"
            )
    finally:
        if query.isActive:
            query.stop()

    failure = query.exception()
    if failure is not None:
        raise RuntimeError(str(failure))

def result_control(path):
    return (
        spark.read.parquet(path)
        .agg(
            F.count("*").alias("n"),
            F.countDistinct("event_id").alias("distinct_ids"),
            F.sum("amount_cents").alias("cents")
        )
        .first()
        .asDict()
    )
```

`awaitTermination(timeout)` giới hạn thời gian chờ, không tự dừng query khi hết timeout. Lỗi query có thể được đưa ra khi chờ; phần `finally` dừng query thuộc lab nếu nó còn active. Xem [API awaitTermination](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.StreamingQuery.awaitTermination.html) và [API exception](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.StreamingQuery.exception.html).

Chạy A:

```python
publish_phase("A")

query_v1_a = start_v1()
v1_id = query_v1_a.id
v1_first_run_id = query_v1_a.runId

finish_query(query_v1_a)

assert result_control(v1_output_uri) == {
    "n": 2, "distinct_ids": 2, "cents": 3_000
}
```

Công bố B rồi tiếp tục:

```python
publish_phase("B")

query_v1_b = start_v1()
finish_query(query_v1_b)

assert query_v1_b.id == v1_id
assert query_v1_b.runId != v1_first_run_id

assert result_control(v1_output_uri) == {
    "n": 4, "distinct_ids": 4, "cents": 7_000
}
```

Query id được giữ khi restart từ cùng checkpoint; run id thay theo lần chạy. Xem [StreamingQuery.id](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.StreamingQuery.id.html) và [StreamingQuery.runId](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.StreamingQuery.runId.html).

A không được append lại chỉ vì còn tệp ở nguồn. Dữ liệu B mới làm output tăng từ hai lên bốn dòng. Không dự đoán batch id cố định hoặc số tệp Parquet cố định.

Có thể start v1 lần nữa khi chưa thêm dữ liệu để kiểm tra không làm tăng kết quả; đó là kiểm tra tiến độ ở nguồn hữu hạn, không thay cho thử lỗi trong batch.

## 12. Replay v2 bằng checkpoint và đích mới

Ở thời điểm này, source đã có A/B. Chưa công bố C.

```python
query_v2_ab = start_v2()
finish_query(query_v2_ab)

assert query_v2_ab.id != v1_id

assert result_control(v2_output_uri) == {
    "n": 3, "distinct_ids": 3, "cents": 6_000
}
```

v2 nhận e102, e104 và e106. e101 có 1.000 cent nên không thuộc hợp đồng mới, mặc dù đã được v1 ghi.

Nếu chỉ sửa filter của v1 rồi tiếp tục checkpoint cũ, engine không tự đọc lại A để loại e101 khỏi đích. Kết quả cũ vẫn còn. Thay đổi được thực thi từ tiến độ sau đó không tương đương tính lại toàn bộ sản phẩm theo v2.

Không copy file output của v2 vào thư mục v1 như một thao tác publish tạm. Bài chỉ tạo hai sản phẩm riêng để đối chiếu. Chuyển người đọc cần một quy trình công bố có ranh giới dữ liệu rõ.

Đổi checkpoint của v2 là có chủ đích để đọc lại phạm vi nguồn. Nó không phải cách chữa query v1; v1 vẫn có thể tiếp tục từ tiến độ cũ.

## 13. Xử lý dữ liệu mới cho cả hai phiên bản

Sau khi cả hai query đã kết thúc thành công, công bố C:

```python
publish_phase("C")

query_v1_c = start_v1()
finish_query(query_v1_c)

query_v2_c = start_v2()
finish_query(query_v2_c)

assert result_control(v1_output_uri) == {
    "n": 6, "distinct_ids": 6, "cents": 9_500
}

assert result_control(v2_output_uri) == {
    "n": 4, "distinct_ids": 4, "cents": 7_800
}
```

v1 nhận e107 và e108, tăng 2.500 cent. v2 chỉ nhận e108, tăng 1.800 cent.

Một phép đổi filter tại chỗ sau A/B sẽ có thể để lại lịch sử v1 7.000, rồi chỉ thêm e108 1.800, thành **5 dòng, 8.800 cent**. Đó là sản phẩm có ranh giới đổi quy tắc, không phải v2 toàn lịch sử 4 dòng, 7.800 cent.

Nếu ý định nghiệp vụ chính là đổi quy tắc từ một thời điểm trở đi, có thể chấp nhận lịch sử nhiều phiên bản, nhưng phải lưu/ghi rõ mốc và phiên bản. Nếu ý định là “toàn bộ bảng tuân v2”, cần replay hoặc cập nhật lịch sử có kiểm chứng.

Không gọi trường hợp cùng schema nhưng tổng khác là lỗi checkpoint một cách máy móc. Trong fixture, đây là chênh lệch được mong đợi do hai hợp đồng sản phẩm khác nhau.

## 14. Đối chiếu với batch theo từng phiên bản logic

Đọc snapshot nguồn sau khi công bố đủ A/B/C:

```python
raw_snapshot = (
    spark.read
    .schema(input_schema)
    .option("mode", "FAILFAST")
    .json(input_uri)
)

expected_v1 = accepted_projection(raw_snapshot, 1)
expected_v2 = accepted_projection(raw_snapshot, 1500)

columns = [
    "event_id", "store_id", "event_time", "amount_cents"
]

actual_v1 = spark.read.parquet(v1_output_uri).select(*columns)
actual_v2 = spark.read.parquet(v2_output_uri).select(*columns)

def assert_same_rows(left, right):
    left = left.select(*columns)
    right = right.select(*columns)

    assert left.schema.simpleString() == right.schema.simpleString()
    assert left.exceptAll(right).limit(1).count() == 0
    assert right.exceptAll(left).limit(1).count() == 0

assert_same_rows(actual_v1, expected_v1)
assert_same_rows(actual_v2, expected_v2)
```

`exceptAll` giữ ngữ nghĩa bản sao; chọn cùng thứ tự cột trước khi đối chiếu. Đây là kiểm chứng chi tiết phù hợp cho fixture nhỏ, không phải phép đo hiệu năng.

Trên dữ liệu lớn, đối chiếu có thể tốn shuffle. Cần chọn chiến lược theo snapshot, partition và bất biến của sản phẩm. Count và sum hữu ích nhưng không chứng minh mọi trường giống nhau; một lỗi có thể giữ tổng nhưng đổi event_id.

Lab có các điều kiện thuận lợi: stateless, source bất biến, cùng runtime, không watermark và không có dữ liệu trùng. Khi dùng stateful hoặc dữ liệu trễ, so batch toàn nguồn phải tính đến chính sách loại dữ liệu và cửa sổ chưa hoàn tất.

## 15. Phân loại thay đổi v1 → v2 trước khi cutover

Dùng ma trận thay đổi thay vì chỉ so mã nguồn:

| Thành phần | v1 | v2 giả lập | Phân loại | Cách xử lý |
|---|---|---|---|---|
| Số source | 1 file source | 1 file source | Giữ nguyên | Có thể tiếp tục nếu mọi thành phần khác tương thích |
| Filter | paid và amount ≥ 1 | paid và amount ≥ 1.500 | Thay ngữ nghĩa | Replay/đích mới hoặc migration được phê duyệt |
| Output schema | 4 cột | 4 cột | Giữ hình dạng | Không đủ để kết luận giữ ngữ nghĩa |
| Sink URI | v1 | v2 | Đổi đích | Checkpoint/epoch mới |
| Checkpoint | v1 | v2 | Đổi danh tính | Replay A/B có chủ ý |
| Grouping/state | Không state | Không state | Không đổi | Dễ đối chiếu hơn lab stateful |
| Trigger | AvailableNow | AvailableNow | Giữ cơ chế | Không đảm bảo replay cùng batch id |
| Runtime | Spark 3.5.10 | Spark 3.5.10 | Không đổi trong lab | Bản nâng thật cần kiểm thử riêng |

Một thay đổi filter có thể thuộc nhóm “allowed” về mặt kế hoạch của Spark trong một số query, nhưng ngữ nghĩa lịch sử vẫn phải do sản phẩm quyết định. Không dùng nhãn allowed trong tài liệu engine để bỏ qua diff nghiệp vụ.

Nếu v2 thay đổi schema output, kiểm tra sink có chấp nhận schema mới và reader downstream có tương thích không. Với stateful v2, cần thêm kiểm tra state schema, grouping keys, watermark và output mode; lab không mô phỏng các thay đổi này bằng cách sửa checkpoint v1.

Một guard trước start:

```python
ALLOWED_IN_PLACE_CHANGES = {
    "trigger_rate",
    "source_admission_limit"
}

def require_new_epoch_for(changed_fields):
    forbidden = set(changed_fields) - ALLOWED_IN_PLACE_CHANGES
    if forbidden:
        raise RuntimeError(
            "Thay đổi cần epoch/checkpoint mới: "
            + ", ".join(sorted(forbidden))
        )

require_new_epoch_for(["business_rule", "sink_identity"])
```

Guard này là ví dụ ứng dụng và chỉ kiểm tra danh sách trường đã biết. Nó không thay thế tài liệu tương thích Spark hoặc kiểm thử dữ liệu.

## 16. Kiểm tra runtime và artifact mà không sửa query

Trước nâng runtime, ghi nhận:

- Phiên bản Spark, Scala, Python và JDK.
- Phiên bản connector/source/sink.
- Cấu hình state provider, shuffle partitions, watermark policy.
- Schema output và schema state nếu có.
- Commit/source offset gần nhất.
- Bản sao cấu hình deploy và mã query.
- Cửa sổ replay có thể đọc từ nguồn.

```python
runtime_snapshot = {
    "spark_version": spark.version,
    "python_version": __import__("sys").version.split()[0],
    "timezone": spark.conf.get("spark.sql.session.timeZone"),
    "shuffle_partitions": spark.conf.get(
        "spark.sql.shuffle.partitions"
    )
}

for key, value in sorted(runtime_snapshot.items()):
    print(key, value)
```

Thông tin in từ phiên hiện tại không chứng minh phiên sẽ được dùng khi job restart trên cluster. Deployment artifact, image/container và Spark UI Environment cần được kiểm tra trong môi trường chạy.

Không nâng package bằng cách thay file trên driver đang chạy. Tạo image/venv/cluster configuration mới và chạy test trong môi trường tách biệt.

Một phiên bản runtime mới có thể đọc source và xử lý query stateless nhưng vẫn thay đổi hành vi parser, timezone, cast, compression hoặc connector. Chọn các invariant dữ liệu và golden snapshot để phát hiện những khác biệt đó.

Không dùng `explain()` làm chứng minh hai runtime cho cùng kết quả. Nó giúp so kế hoạch, không thay kiểm tra dữ liệu và semantics. Xem [API DataFrame.explain](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.explain.html).

## 17. Thử nghiệm upgrade với checkpoint bản sao

Có thể dùng checkpoint clone cho mục đích đọc/khởi động thử nếu nền tảng, storage và chính sách tổ chức cho phép, nhưng phải hiểu clone không phải một checkpoint độc lập có thể vừa được hai query ghi.

Một cách an toàn hơn cho query stateless lab:

1. Giữ bản gốc v1 không chạy đồng thời với thử nghiệm ghi vào cùng output.
2. Tạo input snapshot bất biến A/B.
3. Tạo checkpoint thử nghiệm và output thử nghiệm mới.
4. Chạy runtime ứng viên từ đầu snapshot.
5. Đối chiếu với golden v1 hoặc kết quả batch.
6. Chỉ sau khi đánh giá mới quyết định cutover.

Không copy checkpoint đang được query ghi rồi để hai query dùng chung source offsets hoặc sink cùng lúc. Hai query có thể cạnh tranh commit và tạo kết quả khó giải thích.

Với query stateful, checkpoint clone có thể chứa state provider và metadata phụ thuộc runtime. Thử nghiệm cần dùng tổ hợp version đã được hỗ trợ; nếu state schema không tương thích, coi đó là tín hiệu tạo epoch/replay mới, không cố chỉnh file.

Một bộ test hữu ích:

| Test | Mục tiêu |
|---|---|
| Start không có input mới | Kiểm tra query đọc checkpoint và giữ trạng thái |
| Một batch input mới | Kiểm tra tiến độ tiếp tục một lần |
| Restart giữa các batch | Kiểm tra checkpoint/commit |
| State lớn hơn mẫu | Kiểm tra provider, memory và state recovery |
| Source retention ngắn | Kiểm tra lỗi khi offset/tệp đã mất |
| Sink commit thất bại | Kiểm tra retry và idempotency |
| Thay schema đầu ra | Kiểm tra reader downstream |
| Thay cấu hình shuffle/state | Kiểm tra điều kiện không tương thích |

Lab chạy query stateless từ output rỗng để dễ hiểu. Không dùng kết quả lab để tuyên bố stateful upgrade đã an toàn.

## 18. Mô hình canary và shadow

Khi cần nâng cấp một query đang phục vụ người dùng, có thể chạy phiên bản mới theo một trong các mô hình:

| Mô hình | Cách hoạt động | Rủi ro cần quản lý |
|---|---|---|
| Shadow replay | Đọc snapshot/copy source, ghi đích thử nghiệm | Chi phí đọc/ghi, khác biệt độ trễ |
| Canary partition | Chỉ xử lý một phạm vi khóa/partition | Phạm vi đại diện, không để hai writer cùng sở hữu |
| Dual write | v1 và v2 cùng nhận nguồn | Commit, bản sao và khác biệt sản phẩm |
| Stop-and-replay | Dừng v1, replay phạm vi chưa chắc, rồi khởi chạy v2 | Phạm vi offset và thời gian dừng |
| New epoch at boundary | v2 bắt đầu sau mốc công bố rõ | Hai sản phẩm lịch sử cần giải thích |

Không chạy v1 và v2 cùng checkpoint. Nếu cùng đọc một source và ghi cùng sản phẩm, cần cơ chế ownership/commit mà nền tảng hỗ trợ; hai query độc lập không tự phân chia event.

Shadow có thể dùng input snapshot để không tác động source tiến độ. Với Kafka, điều này có thể đòi hỏi offset/topic/copy được quản lý; `startingOffsets` chỉ áp dụng khi tạo query mới và không thay tiến độ checkpoint cũ.

Canary theo partition có thể bỏ sót lỗi ở khóa không được chọn. Một canary cần tiêu chí đại diện, khoảng thời gian đủ và khả năng dừng quay lại.

## 19. Cutover và rollback cần ranh giới công bố

Cutover không chỉ là đổi DNS/URI. Cần định nghĩa:

- v1 xử lý tới source offset/file/snapshot nào.
- Bản ghi nào thuộc phiên v1 và bản ghi nào thuộc phiên v2.
- Đích nào người đọc sử dụng trong từng khoảng.
- Cách xử lý dữ liệu đến trong thời gian chuyển.
- Ai sở hữu checkpoint và sink sau cutover.
- Điều kiện hoàn tác và dữ liệu đã ghi không thể xóa ngay.

Một bảng chuyển đổi tự tạo:

| Giai đoạn | Query sở hữu nguồn | Đích đọc chính | Kiểm tra |
|---|---|---|---|
| Trước cutover | v1 | output_v1 | Progress, freshness, invariants |
| Shadow | v1 + v2 trên input snapshot | output_v1 | output_v2 chỉ để so |
| Cutover | v2 từ mốc đã xác định | output_v2 | Không còn v1 ghi vào phạm vi mới |
| Sau cutover | v2 | output_v2 | Theo dõi lỗi và đối chiếu |
| Rollback | Một query đã được phê duyệt | Đích theo kế hoạch rollback | Không chạy hai writer tranh chấp |

Nếu v2 đã ghi dữ liệu khác grain vào cùng bảng, rollback v1 không đơn giản là khởi động v1 từ checkpoint cũ. Cần xác định các dòng v2 đã công bố, loại bỏ hay giữ chúng trong phiên bản sản phẩm nào.

Đừng xóa output_v2 hoặc checkpoint v2 ngay khi rollback. Giữ artifact và log để điều tra; việc dọn dữ liệu cần theo retention và snapshot/transaction của đích.

Nếu cutover dựa trên thời gian event, dữ liệu đến muộn có thể thuộc phạm vi v1 dù wall-clock đã sau mốc. Nếu dựa trên source offset, cần chắc source offset là thứ tự/cutoff phù hợp với nghiệp vụ.

## 20. Phát hiện state/schema không tương thích

Một số failure xuất hiện ở start khi state schema không khớp. State schema checker của Spark so sánh schema đã lưu với schema hiện tại và có thể ném lỗi không tương thích. Xem [mã StateSchemaCompatibilityChecker của Spark 3.5.10](https://github.com/apache/spark/blob/v3.5.10/sql/core/src/main/scala/org/apache/spark/sql/execution/streaming/state/StateSchemaCompatibilityChecker.scala).

Khi gặp lỗi:

1. Giữ nguyên checkpoint và log lỗi.
2. Ghi lại query plan/schema trước và sau.
3. Phân loại thay đổi source, state, sink hay runtime.
4. Xác định có thể phục hồi cùng checkpoint theo tài liệu hay phải tạo epoch mới.
5. Nếu replay, cố định nguồn/snapshot và đích mới.
6. Đối chiếu với golden output trước khi công bố.

Không “sửa” bằng cách xóa schema file trong state store. File đó là bằng chứng và một phần hợp đồng provider.

Không đổi schema state chỉ bằng cast để làm lỗi biến mất. Nếu khóa hoặc giá trị có ý nghĩa khác, cast có thể tạo dữ liệu sai mà không báo lỗi.

Một query stateless có thể không có state schema để checker phát hiện. Điều đó không làm các thay đổi filter, timezone, sink hoặc source trở thành tương thích ngữ nghĩa.

## 21. Tạo bảng golden và bất biến

Bất biến nên được tính theo phiên bản sản phẩm:

```python
def control(path):
    return (
        spark.read.parquet(path)
        .agg(
            F.count("*").alias("n"),
            F.countDistinct("event_id").alias("distinct_ids"),
            F.sum("amount_cents").alias("cents")
        )
        .first()
        .asDict()
    )

assert control(v1_output_uri) == {
    "n": 6, "distinct_ids": 6, "cents": 9_500
}

assert control(v2_output_uri) == {
    "n": 4, "distinct_ids": 4, "cents": 7_800
}
```

Các số này chỉ đúng với fixture và thời điểm đã công bố C. Trong hệ thống thật, thêm:

- Số dòng theo partition/ngày/tenant.
- Phân bố null và miền giá trị.
- Tổng theo business key quan trọng.
- Số bản ghi bị loại và lý do.
- Số offset/file đã xử lý.
- Số lượng output đã công bố và batch/transaction tương ứng.

Golden snapshot cần version theo logic và schema. Không so v2 với golden v1 rồi gọi mọi khác biệt là regression; một số khác biệt là mục tiêu thay đổi.

So sánh theo khóa và version thay vì thứ tự vật lý của file. Với duplicate hợp lệ, chọn phép so sánh giữ cardinality phù hợp.

Nếu query có timestamp hiện tại, random hoặc lookup thay đổi, hãy đóng băng chúng trong test. Nếu không, cùng input có thể cho output khác và làm kiểm tra recovery không có kết luận.

## 22. Khôi phục sau process crash và sau lỗi ứng dụng

Một job có thể dừng vì:

- Driver crash.
- Executor failure.
- Lỗi source/connector.
- Lỗi sink hoặc timeout.
- Out-of-memory.
- Người vận hành stop query.
- Container/node bị thu hồi.

`StreamingQuery.exception()` giúp xem lỗi query đã kết thúc; progress gần đây giúp hiểu batch cuối, nhưng không phải transaction log hoàn chỉnh của mọi sink. Giữ log và checkpoint cho điều tra. Xem [StreamingQuery.exception](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.StreamingQuery.exception.html) và [recentProgress](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.StreamingQuery.recentProgress.html).

Quy trình phục hồi:

1. Dừng các instance còn chạy tranh chấp checkpoint.
2. Xác định run id/query id và lỗi cuối.
3. Kiểm tra nguồn còn dữ liệu ở phạm vi checkpoint chưa.
4. Kiểm tra sink đã commit batch/transaction nào.
5. Không xóa checkpoint vội.
6. Khởi động lại cùng hợp đồng nếu được hỗ trợ.
7. Đọc progress và đối chiếu đầu ra.
8. Nếu cần thay đổi, tạo replay/epoch mới theo kế hoạch.

Nếu sink ngoài có at-least-once, phải điều tra commit lặp theo idempotency key. Nếu sink file hỗ trợ exactly-once theo cơ chế Spark, vẫn cần giữ checkpoint và đường dẫn ổn định.

Một query có thể chạy lại nhưng output vẫn sai nếu logic trong callback có side effect không lũy đẳng. Recovery engine và recovery nghiệp vụ là hai lớp cần kiểm tra.

Không dùng thời gian driver restart làm mốc event time hoặc cutoff dữ liệu. Nếu cần cắt phạm vi, dùng offset/snapshot/transaction rõ ràng.

## 23. Nâng runtime theo giai đoạn

Một kế hoạch nâng phiên bản nên có các bước:

| Giai đoạn | Nội dung |
|---|---|
| Inventory | Ghi version, connector, config, checkpoint, sink, source retention |
| Compatibility review | Đọc migration guide và tài liệu connector |
| Replay test | Chạy input snapshot với runtime ứng viên, output riêng |
| Recovery test | Restart từ checkpoint thử nghiệm nếu hỗ trợ |
| Fault test | Kiểm tra lỗi giữa batch, sink commit, state load |
| Canary/shadow | So với sản phẩm v1 trong phạm vi kiểm soát |
| Cutover | Ranh giới nguồn/đích và ownership rõ |
| Observation | Theo dõi progress, state, output và lỗi |
| Rollback | Cách quay lại và giữ dữ liệu đã ghi |

Spark migration guide cho Structured Streaming có các điểm thay đổi phiên bản cụ thể, chẳng hạn Trigger.Once deprecate từ 3.4 và yêu cầu tương thích stateful operator trong các chuyển đổi. Xem [Structured Streaming migration guide](https://spark.apache.org/docs/3.5.10/ss-migration-guide.html).

Không nâng runtime cùng lúc với đổi logic, source, sink và schema rồi kỳ vọng dễ phân tích nếu lỗi. Có thể cần một ma trận thử kết hợp khi thay đổi bắt buộc đồng thời, nhưng mỗi thay đổi nên có kiểm thử riêng trước.

RocksDB changelog checkpointing có hướng chuyển đổi được tài liệu giữa snapshot/changelog trong phiên bản hỗ trợ, nhưng đây là một tính năng cụ thể của state provider, không phải giấy phép đổi provider hoặc query state schema tùy ý. Xem [tài liệu state store Spark](https://spark.apache.org/docs/3.5.10/structured-streaming-programming-guide.html#state-store).

## 24. Cách ghi chú kết luận tương thích

Một kết luận vận hành nên có dạng cụ thể:

```text
Query:
  accepted_events_v1

Checkpoint:
  URI/epoch, snapshot tại thời điểm kiểm tra

Runtime:
  Spark/Python/JDK/connector

Thay đổi:
  Spark patch version; không đổi source/state/sink/logic

Test:
  - Start từ checkpoint thử nghiệm
  - Restart sau một batch
  - Đối chiếu golden snapshot
  - Kiểm tra sink commit và progress

Kết quả:
  PASS/FAIL theo từng điều kiện

Giới hạn:
  Chưa kiểm tra state lớn, lỗi giữa commit sink,
  dữ liệu source hết retention hoặc rollback đa sink

Quyết định:
  Cho phép tiếp tục / tạo epoch mới / cần thử thêm
```

Không viết “checkpoint tương thích” như một thuộc tính tuyệt đối không có runtime, source, sink và thay đổi cụ thể. Một kết quả PASS cho query stateless file source không chuyển thành PASS cho stateful Kafka join.

Giữ log lỗi, manifest, golden result và bản sao cấu hình theo retention phù hợp. Khi có sự cố sau cutover, các artifact này giúp phân biệt lỗi code, runtime, source hay dữ liệu.

## 25. Bài tập

Làm phần đề trước rồi xem phần tự đối chiếu.

### Bài 1 — Recovery hay replay?

Một query v1 đã xử lý A/B và checkpoint lưu tiến độ. Bạn muốn chạy quy tắc lọc mới trên toàn A/B.

- Có nên sửa filter trong code rồi restart cùng checkpoint không?
- Cách nào phù hợp để tính lại toàn lịch sử?
- Đích và checkpoint mới có vai trò gì?

### Bài 2 — Thay đổi source

Query cũ đọc `input/orders`. Người vận hành đổi sang `input/refunds` nhưng giữ checkpoint cũ.

- Những lớp nào có thể không tương thích?
- Vì sao query có thể lỗi hoặc cho ngữ nghĩa khó xác định?
- Thiết kế lại thế nào nếu muốn một sản phẩm refunds mới?

### Bài 3 — Thay state key

Query cũ aggregate theo `store_id`, query mới theo `store_id, currency`.

- Vì sao state cũ không thể tự chia tổng chính xác?
- Có thể tiếp tục cùng checkpoint không?
- Kế hoạch replay nào cần có?

### Bài 4 — Đổi sink

Query cũ ghi file sink ở A. Bạn muốn đổi sang Kafka nhưng giữ checkpoint.

- Có phải mọi đổi sink đều bị cấm?
- Cần đọc tài liệu tương thích nào?
- Vì sao đích mới không tự có lịch sử đã ghi ở file sink?

### Bài 5 — Tách runtime và logic

Một bản nâng Spark và một thay đổi filter được phát hành cùng lúc. Query restart được nhưng tổng giảm 10%.

- Có thể kết luận runtime làm sai không?
- Thiết kế thử nghiệm nào giúp tách hai nguyên nhân?
- Golden snapshot cần version ra sao?

### Bài 6 — Reset checkpoint để giảm state

State store quá lớn. Người vận hành xóa checkpoint và start lại cùng output.

- Những loại trùng hoặc mất dữ liệu nào có thể xảy ra?
- Hành động nào cần trước khi reset?
- Khi nào tạo epoch/đích mới là phù hợp?

### Bài 7 — State provider

Một query stateful dùng provider mặc định. Người vận hành muốn bật RocksDB và giữ checkpoint.

- Vì sao đây là thay đổi provider cần kiểm tra?
- Cấu hình RocksDB changelog checkpointing khác gì đổi provider?
- Điều kiện nào cần kiểm tra trước khi triển khai?

### Bài 8 — Cutover

v1 xử lý dữ liệu đến thời điểm T. v2 replay toàn lịch sử A/B rồi bắt đầu đọc dữ liệu mới.

- Làm sao tránh v2 xử lý trùng phần sau T?
- Cần ghi lại ranh giới nguồn nào?
- Người đọc chuyển từ v1 sang v2 theo phiên bản/công bố nào?

### Bài 9 — Dữ liệu quá retention

Kafka hoặc file nguồn không còn dữ liệu từ offset mà checkpoint cần.

- Checkpoint có tự tái tạo dữ liệu không?
- Có thể start từ latest rồi coi là recovery không?
- Cần quy trình backfill hoặc đánh dấu mất dữ liệu thế nào?

### Bài 10 — Đánh giá kết luận PASS

Một query stateless file source chạy PASS trên snapshot 10.000 dòng sau nâng runtime.

- Vì sao chưa đủ để tuyên bố stateful query Kafka production an toàn?
- Nêu ba thử nghiệm cần thêm.
- Artifact nào cần lưu để tái tạo kết luận?

## 26. Tự đối chiếu

**Bài 1.** Không sửa filter rồi restart cùng checkpoint nếu mục tiêu là tính lại A/B; checkpoint sẽ tiếp tục sau phạm vi cũ. Tạo query/epoch và đích mới, replay snapshot A/B, đối chiếu rồi công bố phiên bản mới.

**Bài 2.** Source identity, schema, offset và ngữ nghĩa dữ liệu thay đổi. Checkpoint cũ gắn với source orders không phải tiến độ refunds. Tạo query/epoch mới, checkpoint và đích riêng, định nghĩa replay/backfill refunds.

**Bài 3.** Tổng theo store không chứa phân rã currency, nên không thể chia chính xác state cũ. Không tiếp tục cùng checkpoint như một thay đổi state schema tùy ý. Replay từ nguồn bền vững với checkpoint/đích mới.

**Bài 4.** Tương thích sink phụ thuộc tổ hợp cụ thể; tài liệu Spark nêu một số đổi sink được phép, một số không. Cần kiểm tra recovery semantics và connector. Kafka không tự có dữ liệu lịch sử file; phải replay hoặc cung cấp backfill.

**Bài 5.** Chưa thể kết luận. Chạy runtime mới với logic v1 trên snapshot, logic v2 với runtime cũ hoặc replay output riêng để cô lập. Golden snapshot phải gắn với version runtime, logic và fixture.

**Bài 6.** Có thể trùng dữ liệu đã ghi, bỏ qua do sink/identity, hoặc mất khoảng offset không còn source. Trước reset, dừng query, kiểm tra commit/offset, lưu checkpoint/log, xác định replay và đích; tạo epoch/đích mới khi cần tách lịch sử.

**Bài 7.** Provider đổi cách đọc/ghi state và cần kiểm tra tương thích. Changelog checkpointing là cơ chế checkpoint cụ thể của RocksDB có hướng chuyển được trong phiên bản hỗ trợ, không phải thay provider tùy ý. Kiểm tra version, state schema, load/restart, memory và fault recovery.

**Bài 8.** Cần lưu source offset/snapshot T, để v2 replay A/B kết thúc tại ranh giới và bắt đầu từ phần sau T đúng contract; hoặc công bố v2 toàn lịch sử rồi không append phần trùng. Người đọc dùng phiên bản/manifest/cutover marker mà hệ thống hỗ trợ.

**Bài 9.** Checkpoint không tạo lại dữ liệu đã mất. Start từ latest bỏ qua phần thiếu và không phải recovery đầy đủ. Cần backfill từ bản sao nguồn hoặc đánh dấu phạm vi mất dữ liệu, đối chiếu tác động và quyết định sản phẩm.

**Bài 10.** Query stateless nhỏ không bao phủ state schema, Kafka offsets, connector, retention, load và lỗi commit. Cần thử restart stateful, source/sink failure, version/connector compatibility, dữ liệu lớn và replay. Lưu manifest runtime, mã, config, checkpoint thử, golden input/output, progress và log.

## 27. Checklist trước khi tiếp tục cùng checkpoint

- Source identity, số source và tham số đọc có giữ nguyên hoặc được tài liệu cho phép không?
- Sink URI, output mode, schema và giao thức commit có giữ nguyên không?
- Query stateful có cùng khóa, aggregate, dedup key, join và state schema không?
- Watermark, timezone, trigger và chính sách nhiều watermark có thay đổi ngữ nghĩa không?
- Runtime/connector/provider có trong ma trận tương thích đã kiểm tra không?
- Checkpoint và nguồn còn đọc được phạm vi offset cần thiết không?
- Bản sao sink/transaction đã được kiểm tra trước restart chưa?
- Nếu thay đổi ngữ nghĩa, đã tạo epoch/replay/đích mới và golden comparison chưa?
- Cutover, rollback, retention và ownership đã được ghi rõ chưa?
- Không có query khác đang dùng cùng checkpoint hoặc cùng sink ngoài ý định chưa?

Khôi phục đáng tin cậy không chỉ là start được query. Nó là việc giữ đúng quan hệ giữa tiến độ nguồn, state, kế hoạch, runtime, sink và sản phẩm dữ liệu qua sự cố và thay đổi có kiểm soát.