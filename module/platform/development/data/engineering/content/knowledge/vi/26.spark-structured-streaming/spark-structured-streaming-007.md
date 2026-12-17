# Sử dụng foreachBatch cùng cơ chế ghi có thể tái chạy

## 1. Mục tiêu và phạm vi

Một micro-batch có thể đã ghi thành công ở hệ thống đích nhưng ứng dụng lỗi trước khi Structured Streaming ghi nhận hoàn tất. Khi khởi động lại, cùng batch có thể được gọi lại. Nếu callback chỉ append dữ liệu, đích có thể nhận thêm một bản sao.

Bài này giúp bạn:

- Hiểu hợp đồng của callback `foreachBatch(batch_df, batch_id)`.
- Phân biệt tái chạy một batch với bản sao nghiệp vụ trong nguồn.
- Thiết kế định danh ghi ổn định và cơ chế chống áp dụng lặp ở đích.
- Dùng Delta Lake để minh họa một lần ghi có thể tái chạy.
- Mô phỏng lỗi sau commit, tiếp tục từ checkpoint và đối chiếu dữ liệu.
- Đánh giá các phương án MERGE, ledger giao dịch, nhiều sink và ghi qua API.

Ví dụ dùng **PySpark 3.5.10, Delta Lake 3.3.2, Python 3.10, JDK 17**, theo mô hình PySpark cổ điển và micro-batch. Delta Lake 3.3.x tương thích dòng Spark 3.5.x theo [bảng tương thích Delta Lake](https://docs.delta.io/releases/). Phiên bản Delta 3.3.2 được công bố trong [release tương ứng](https://github.com/delta-io/delta/releases/tag/v3.3.2).

Mọi fixture và tình huống trong bài là **tự tạo để giảng dạy**. Các đoạn mã chưa được thực thi trong quá trình biên soạn. Lỗi được chèn chỉ nằm trong ví dụ lab riêng, không phải hướng dẫn gây lỗi trên luồng sản xuất.

Lab chính có một source JSON file, một bảng Delta đích và một checkpoint riêng. Không có giao dịch nghiệp vụ thật, không gọi API ngoài, không sửa bảng đang được sử dụng.

## 2. foreachBatch nhận kết quả nào?

`foreachBatch` đăng ký một hàm xử lý đầu ra của từng micro-batch. Hàm nhận:

| Tham số | Ý nghĩa |
|---|---|
| `batch_df` | DataFrame hữu hạn chứa các dòng đầu ra của micro-batch |
| `batch_id` | Số định danh batch trong tiến độ của query |

API này chỉ dùng với micro-batch, không dùng với Continuous Processing. Với cùng batch id, tính đồng nhất của kết quả phụ thuộc các phép toán trong query có tính xác định. Xem [API DataStreamWriter.foreachBatch](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.DataStreamWriter.foreachBatch.html).

```python
# Mẫu cấu trúc, không phải callback ghi hoàn chỉnh.
def handle_batch(batch_df, batch_id):
    # batch_df là DataFrame của một micro-batch.
    # Mọi action đọc/ghi ở đây phải có ý nghĩa khi hàm được gọi lại.
    pass

# query = (
#     streaming_df.writeStream
#     .outputMode("append")
#     .option("checkpointLocation", checkpoint_uri)
#     .foreachBatch(handle_batch)
#     .start()
# )
```

Callback chạy trong chương trình driver để tổ chức công việc. Các phép DataFrame như join, groupBy hoặc writer bên trong vẫn có thể chạy phân tán trên executor. Không cần `collect()` để “lấy được dữ liệu của batch”.

`batch_df` là **đầu ra** của query trong mode đã chọn, không mặc định là mọi dòng thô mới từ source. Nếu trước callback có aggregate Update, nó có thể chứa các giá trị aggregate hiện tại đã thay đổi; nếu là Complete, nó có thể là toàn bộ bảng kết quả được phát ở batch đó.

Tên `foreachBatch` không tự chỉ định đích. Bạn phải viết logic lưu, commit và phản ứng khi lỗi.

## 3. Khoảng hở giữa commit đích và commit tiến độ

Một vòng xử lý có thể được hình dung:

```mermaid
sequenceDiagram
    participant S as Structured Streaming
    participant C as Callback
    participant T as Hệ thống đích
    S->>C: batch B và batch_id
    C->>T: Ghi dữ liệu của B
    T-->>C: Commit thành công
    Note over C,S: Ứng dụng lỗi trước khi batch được ghi nhận hoàn tất
    S->>C: Chạy lại batch B
    C->>T: Gửi lại cùng định danh ghi
    T-->>C: Nhận diện đã áp dụng, không nhân đôi
```

Bảo đảm mặc định của `foreachBatch` là at-least-once cho phần ghi tùy chỉnh; muốn tránh hiệu ứng lặp phải có cơ chế ở triển khai đích. Xem [hướng dẫn foreachBatch của Spark](https://spark.apache.org/docs/3.5.10/structured-streaming-programming-guide.html#foreachbatch).

| Thời điểm lỗi | Điều có thể đã xảy ra ở đích | Điều cần khi chạy lại |
|---|---|---|
| Trước khi ghi | Chưa có thay đổi | Thực hiện ghi |
| Đang ghi trước commit nguyên tử | Thay đổi chưa được công bố, hoặc có phần dở tùy đích | Rollback/khôi phục đúng hợp đồng |
| Sau commit đích, trước callback hoàn tất | Dữ liệu đã có | Nhận diện lần ghi lặp |
| Sau callback, trước commit tiến độ streaming | Dữ liệu đã có nhưng batch có thể bị gọi lại | Cùng cơ chế nhận diện lặp |
| Sau commit tiến độ | Batch đã hoàn tất theo query | Tiếp tục batch mới |

Checkpoint lưu tiến độ query, không tự tham gia mọi transaction của cơ sở dữ liệu hoặc API bạn gọi. “Có checkpoint” chưa phải lời giải cho khoảng hở sau commit đích.

Cũng không thể khắc phục bằng cách luôn ghi nhận “đã xử lý” trước khi ghi dữ liệu: nếu lỗi ở giữa, lần sau có thể bỏ qua dữ liệu chưa được ghi.

## 4. Tính lũy đẳng là thuộc tính của hiệu ứng ghi

Một phép ghi có thể tái chạy an toàn khi áp dụng lại cùng yêu cầu hợp lệ không tạo thêm hiệu ứng ngoài ý định.

```text
apply(request K) một lần
và
apply(request K) nhiều lần
→ cùng trạng thái đích theo hợp đồng
```

Ví dụ:

| Phép ghi | Tái chạy đơn thuần có an toàn không? |
|---|---|
| Append cùng ba giao dịch lần nữa | Có thể nhân đôi |
| Cộng thêm 4.500 vào số dư lần nữa | Có thể cộng hai lần |
| Đặt giá trị hiện tại thành 4.500 với cùng phiên bản | Có thể an toàn nếu cơ chế phiên bản đúng |
| Insert theo event_id có unique constraint và quy tắc xung đột rõ | Có thể an toàn theo khóa sự kiện |
| Ghi transaction đã được định danh, đích nhận diện đã commit | Có thể an toàn theo transaction |
| Gửi email/webhook lần nữa | Có thể tạo tác động lặp nếu đích không hỗ trợ |

“Tái chạy được” không có nghĩa bỏ qua mọi lỗi. Nếu gặp schema sai hoặc payload khác cho cùng định danh ghi, cần phát hiện xung đột, không báo thành công giả.

Cần phân biệt ít nhất ba phạm vi:

1. **Trùng lần thực thi:** cùng một batch được callback gọi lại.
2. **Trùng sự kiện:** nguồn chứa cùng event_id ở hai batch khác nhau.
3. **Thay đổi nghiệp vụ:** cùng order_id có nhiều phiên bản hợp lệ theo thời gian.

Một giao thức chống ghi lặp theo batch không tự giải quyết hai phạm vi còn lại.

## 5. Định danh batch cần namespace bền vững

`batch_id` không phải số duy nhất trên toàn tổ chức. Hai query khác nhau có thể đều có batch 0. Một checkpoint mới cũng có thể bắt đầu lại chuỗi batch id.

Định danh ghi thường cần:

```text
(namespace ổn định của pipeline/checkpoint epoch,
 batch_id,
 đích hoặc phạm vi ghi cần thiết)
```

Trong lab, namespace được gọi là `APP_ID`, giữ nguyên qua các lần restart cùng checkpoint. Đích là một bảng riêng nên phạm vi đích nằm ở transaction log của bảng đó.

| Giá trị làm namespace | Đánh giá |
|---|---|
| Tên cấu hình ổn định, duy nhất cho epoch của luồng | Có thể phù hợp |
| Query id bền qua restart từ cùng checkpoint | Có thể phù hợp nếu quản lý được vòng đời |
| Run id mới ở mỗi lần start | Không phù hợp để nhận diện cùng batch qua restart |
| UUID sinh trong mỗi callback | Mỗi lần retry trông như yêu cầu mới |
| Tên “orders” dùng chung cho nhiều query | Có thể gây va chạm |
| Timestamp hiện tại của driver | Thay đổi giữa các lần gọi |

Nếu reset checkpoint mà giữ namespace cũ, batch id có thể va với lịch sử đã ghi, làm dữ liệu mới bị bỏ qua. Nếu đổi namespace mỗi lần restart bình thường, lần retry có thể bị coi là transaction mới và ghi trùng.

Một namespace mới khi chủ động tạo epoch mới cũng không tự làm nguồn cũ trở thành dữ liệu chưa có ở đích. Cần thêm kế hoạch replay/backfill: ghi đích mới, thay phạm vi hay upsert theo khóa nghiệp vụ.

## 6. Tính xác định: cùng định danh phải có cùng ý nghĩa

Định danh ghi ổn định phải đi cùng nội dung và logic ổn định.

Các nguồn làm kết quả retry khác:

- UUID hoặc số ngẫu nhiên mới sinh trong callback.
- Thời gian hiện tại dùng như dữ kiện nghiệp vụ.
- Lookup một bảng tham chiếu đã thay đổi giữa hai lần chạy.
- Gọi API làm giàu dữ liệu có phản hồi khác theo thời điểm.
- Chọn một dòng bất kỳ khi có nhiều bản ghi đồng hạng mà không có quy tắc.
- Thay phiên bản logic trong lúc còn batch chưa được xác nhận.

Ví dụ, cùng transaction K nhưng lần đầu có tỷ giá A, lần retry có tỷ giá B, rồi đích bỏ qua retry theo K. Khi đó tính lũy đẳng của transaction không chứng minh dữ liệu đúng theo phiên bản logic mới.

Giải pháp có thể là dùng snapshot/phiên bản dữ liệu tham chiếu, lưu quyết định làm giàu vào vùng bền vững, hoặc gắn phiên bản nghiệp vụ vào hợp đồng tái xử lý. Không giải quyết bằng cách đổi định danh mỗi lần kết quả khác mà không đánh giá dữ liệu đã commit.

Lab chỉ dùng các trường nguyên của nguồn và metadata ổn định `APP_ID`, `batch_id`. Không có enrichment thay đổi theo thời gian.

## 7. Cơ chế giao dịch Delta được dùng trong lab

Delta hỗ trợ các tùy chọn batch writer `txnAppId` và `txnVersion` để nhận diện lần ghi đã áp dụng. Trong lab:

```text
txnAppId  = APP_ID cố định của epoch
txnVersion = batch_id của query
```

Phiên bản giao dịch phải tăng theo thứ tự. Khi gặp lại định danh đã áp dụng, đích bỏ qua việc ghi lặp. Đây là cơ chế của Delta, không phải tùy chọn chung có cùng bảo đảm ở mọi writer. Xem [idempotent table writes trong foreachBatch](https://docs.delta.io/delta-streaming/#idempotent-table-writes-in-foreachbatch).

Không gửi batch phiên bản cao trước rồi kỳ vọng tùy ý gửi ngược các phiên bản thấp hơn. Giao thức theo dõi tiến độ giao dịch tăng dần, không phải một tập mã request vô thứ tự mà bạn tự hoán đổi được.

Transaction metadata cần được giữ phù hợp với thời gian replay. Thuộc tính `delta.setTransactionRetentionDuration` liên quan việc hết hạn transaction identifier; không giả định dữ liệu chống ghi lặp luôn tồn tại vô hạn bất kể cấu hình bảo trì. Xem [Delta table properties](https://docs.delta.io/table-properties/).

Lab có một query và một bảng đích mới. Không có writer khác chia sẻ APP_ID để ghi vào bảng đó.

## 8. Fixture và các giá trị kỳ vọng

Dữ liệu tự tạo gồm ba đợt công bố. Mỗi đợt được đưa vào nguồn sau khi đợt trước đã được kiểm tra.

| Đợt | event_id | customer_id | amount_cents | Vai trò |
|---|---|---|---:|---|
| A | e001 | c1 | 1.000 | Giao dịch mới |
| A | e002 | c2 | 1.500 | Giao dịch mới |
| A | e003 | c1 | 2.000 | Giao dịch mới |
| B | e004 | c3 | 2.500 | Giao dịch mới |
| B | e005 | c2 | 3.000 | Giao dịch mới |
| C | e002 | c2 | 1.500 | Bản sao nghiệp vụ ở một tệp mới |

Mọi record có event timestamp hợp lệ trong ngày 2025-01-01 UTC. Luồng chính không deduplicate theo event_id.

Các mốc cần đối chiếu:

| Mốc | Số dòng đích | Số event_id phân biệt | Tổng tiền |
|---|---:|---:|---:|
| A đã commit ở Delta nhưng callback bị chèn lỗi | 3 | 3 | 4.500 |
| Chạy lại A từ cùng checkpoint và định danh giao dịch | 3 | 3 | 4.500 |
| Sau B | 5 | 5 | 10.000 |
| Sau C theo chính sách append sự kiện nguồn | 6 | 5 | 11.500 |

A được gọi lại không làm số dòng tăng từ 3 lên 6. C là dữ liệu mới theo tiến độ nguồn nên được thêm vào đích; transaction dedup theo batch không bỏ bản sao e002 ở đợt C.

Nếu sản phẩm yêu cầu mỗi event_id duy nhất, kết quả sau C phải được xử lý bằng một hợp đồng khác. Bài cố ý giữ trường hợp này để không nhầm “retry không trùng” với “nguồn không có bản sao”.

## 9. Chuẩn bị phiên Delta trước khi khởi tạo Spark

Môi trường thực hành cần các package tương thích. Trong một môi trường Python riêng, người học có thể chuẩn bị:

```powershell
python -m pip install pyspark==3.5.10 delta-spark==3.3.2
```

Đây là lệnh hướng dẫn, không phải thao tác đã chạy trong quá trình viết bài. Nếu nền tảng đã cung cấp Spark/Delta, dùng môi trường và cấu hình được quản trị hỗ trợ; không cài chồng package tùy ý lên cluster.

Khởi tạo từ một tiến trình chưa có SparkSession. Các cấu hình extension/catalog và thư viện cần có trước khi phiên khởi chạy:

```python
from pathlib import Path
import json

from delta import configure_spark_with_delta_pip
from pyspark.sql import SparkSession, functions as F
from pyspark.sql.types import (
    StructType, StructField, StringType, LongType
)
from pyspark import StorageLevel

builder = (
    SparkSession.builder
    .master("local[4]")  # Chỉ cho lab trên một máy.
    .appName("foreachbatch-replayable-write")
    .config(
        "spark.sql.extensions",
        "io.delta.sql.DeltaSparkSessionExtension"
    )
    .config(
        "spark.sql.catalog.spark_catalog",
        "org.apache.spark.sql.delta.catalog.DeltaCatalog"
    )
    .config("spark.sql.session.timeZone", "UTC")
    .config("spark.sql.shuffle.partitions", "4")
)

spark = configure_spark_with_delta_pip(builder).getOrCreate()
```

Hàm cấu hình package được mô tả trong [hướng dẫn khởi tạo Delta Lake](https://docs.delta.io/quick-start/). Nếu môi trường chặn tải dependency hoặc không có Java phù hợp, xử lý lỗi môi trường trước; không đổi sink thành Parquet rồi giữ nguyên tuyên bố về transaction Delta.

Lab dùng filesystem local vì mọi vai trò chạy trên một máy. Cluster nhiều máy cần URI storage dùng chung và connector phù hợp cho input, checkpoint và bảng Delta.

## 10. Tạo đường dẫn, namespace và dữ liệu nguồn

Chọn gốc mới chưa tồn tại cho một lab độc lập:

```python
lab_root = Path("./foreachbatch_replay_lab_01").resolve()
lab_root.mkdir(parents=True, exist_ok=False)

input_dir = lab_root / "input"
staging_dir = lab_root / "staging"
target_dir = lab_root / "orders_delta"
checkpoint_dir = lab_root / "checkpoints" / "orders_v1"
fault_marker = lab_root / "injected_after_commit.json"

input_dir.mkdir()
staging_dir.mkdir()
checkpoint_dir.parent.mkdir()

input_uri = input_dir.as_uri()
target_uri = target_dir.as_uri()
checkpoint_uri = checkpoint_dir.as_uri()

# Định danh cấu hình của epoch lab, giữ nguyên khi retry/restart.
APP_ID = "orders-lab-01-checkpoint-epoch-1"
FAULT_TAG = "LAB_FAILURE_AFTER_DELTA_COMMIT"
```

Không tạo input, output và checkpoint lồng trong nhau. Không start hai query đồng thời dùng cùng checkpoint hoặc cùng APP_ID vào đích này.

Nếu tự chạy lại từ đầu ở một gốc lab mới, dùng APP_ID mới tương ứng với epoch mới. Nếu chỉ **tiếp tục sau lỗi** ở gốc hiện tại, giữ nguyên APP_ID và checkpoint.

Tạo fixture:

```python
def event(event_id, customer_id, minute, amount_cents):
    return {
        "event_id": event_id,
        "customer_id": customer_id,
        "event_ts": f"2025-01-01T00:{minute:02d}:00Z",
        "amount_cents": amount_cents
    }

phases = {
    "A": [
        event("e001", "c1", 0, 1000),
        event("e002", "c2", 1, 1500),
        event("e003", "c1", 2, 2000)
    ],
    "B": [
        event("e004", "c3", 3, 2500),
        event("e005", "c2", 4, 3000)
    ],
    "C": [
        event("e002", "c2", 1, 1500)
    ]
}

def publish_phase(phase_name):
    file_name = f"phase_{phase_name}.json"
    staging_file = staging_dir / (file_name + ".pending")
    destination = input_dir / file_name

    if staging_file.exists() or destination.exists():
        raise FileExistsError(file_name)

    content = "".join(
        json.dumps(row, ensure_ascii=False) + "\n"
        for row in phases[phase_name]
    )
    staging_file.write_text(content, encoding="utf-8")
    staging_file.rename(destination)

publish_phase("A")
```

Chỉ công bố A ở bước này. Ghi tệp hoàn chỉnh ở staging rồi chuyển vào nguồn giúp reader local không thấy tệp đang ghi dở. Với object storage, dùng cơ chế công bố của nền tảng; không giả định rename có cùng tính chất.

Tệp đã công bố được giữ bất biến. B và C chưa có trong source nên không thể vô tình xử lý trước khi đối chiếu retry A.

## 11. Đọc stream với phép biến đổi xác định

```python
input_schema = StructType([
    StructField("event_id", StringType(), True),
    StructField("customer_id", StringType(), True),
    StructField("event_ts", StringType(), True),
    StructField("amount_cents", LongType(), True)
])

def build_stream():
    return (
        spark.readStream
        .schema(input_schema)
        .option("mode", "FAILFAST")
        .option("maxFilesPerTrigger", 1)
        .json(input_uri)
        .select(
            "event_id",
            "customer_id",
            F.to_timestamp(
                "event_ts", "yyyy-MM-dd'T'HH:mm:ssX"
            ).alias("event_time"),
            "amount_cents"
        )
    )
```

Fixture đều hợp lệ. Trong triển khai thật, cần quy tắc kiểm tra trường, parser và dữ liệu bị từ chối. Đừng im lặng bỏ dòng sai trong callback chỉ để batch được đánh dấu thành công nếu hợp đồng yêu cầu dừng hoặc cách ly.

`maxFilesPerTrigger=1` giới hạn số tệp mỗi trigger của file source, không quy định batch id cụ thể hoặc một task duy nhất. Luồng này không có aggregate hay state nghiệp vụ; nó vẫn cần checkpoint tiến độ.

Không dùng rate source cho thí nghiệm retry có số liệu hữu hạn nếu mục tiêu là suy ra chính xác cùng tập giao dịch. Source file bất biến cùng checkpoint giúp phạm vi replay dễ đối chiếu.

## 12. Callback ghi bằng định danh giao dịch rồi chèn lỗi

Tách writer lõi để dùng lại trong callback và giải thích phạm vi hiệu ứng:

```python
def write_delta_once(batch_df, batch_id):
    rows_to_write = (
        batch_df
        .withColumn("_pipeline_id", F.lit(APP_ID))
        .withColumn(
            "_source_batch_id",
            F.lit(int(batch_id)).cast("long")
        )
    )

    (
        rows_to_write.write
        .format("delta")
        .mode("append")
        .option("txnAppId", APP_ID)
        .option("txnVersion", int(batch_id))
        .save(target_uri)
    )

def replayable_callback(batch_df, batch_id):
    cached = batch_df.persist(StorageLevel.MEMORY_AND_DISK)
    try:
        # Lab stateless: batch không có dòng không cần ghi dữ liệu.
        if cached.isEmpty():
            return

        write_delta_once(cached, batch_id)

        # Chỉ điều khiển một lần chèn lỗi trong gốc lab độc lập.
        if not fault_marker.exists():
            with fault_marker.open("x", encoding="utf-8") as handle:
                json.dump(
                    {
                        "app_id": APP_ID,
                        "batch_id": int(batch_id),
                        "tag": FAULT_TAG
                    },
                    handle
                )
            raise RuntimeError(FAULT_TAG)
    finally:
        cached.unpersist()
```

Trình tự cố ý là:

1. Ghi Delta với định danh giao dịch.
2. Writer trả về sau lần ghi thành công.
3. Ghi marker điều khiển lỗi của lab.
4. Ném lỗi để callback không hoàn tất.

Marker **không phải ledger commit** của hệ thống đích. Nếu marker không có, không được kết luận chưa có transaction Delta. Nó chỉ cho lab biết đã chèn lỗi một lần để lần chạy sau không cố tình ném lại lỗi đó.

`persist` giúp các action `isEmpty` và writer có thể tái sử dụng phần tính toán. Nó không làm dữ liệu bền vững qua driver crash và không thay transaction chống trùng.

Batch đầu vào có thể lớn; cache dùng bộ nhớ/đĩa executor, không phải list Python ở driver. Cần ngân sách tài nguyên thực tế. Với một action đơn giản, có thể không cần cache; bài dùng nó để làm rõ vòng đời khi callback có nhiều action.

`finally` bỏ cache dù ghi hoặc bước chèn lỗi thất bại. Không bắt exception rồi chỉ `print` và `return`: callback trả bình thường có thể khiến streaming tiến tiếp dù ghi đích chưa thành công.

## 13. Start query và xác nhận lỗi có chủ ý

```python
def start_lab_query():
    return (
        build_stream()
        .writeStream
        .outputMode("append")
        .option("checkpointLocation", checkpoint_uri)
        .queryName("orders_foreachbatch_v1")
        .foreachBatch(replayable_callback)
        .trigger(availableNow=True)
        .start()
    )

query_failed = start_lab_query()
first_query_id = query_failed.id

caught_error = None
try:
    finished = query_failed.awaitTermination(60)
    if not finished:
        raise TimeoutError("Query chưa kết thúc trong thời gian lab")
except Exception as exc:
    caught_error = str(exc)
finally:
    if query_failed.isActive:
        query_failed.stop()

if caught_error is None or FAULT_TAG not in caught_error:
    raise AssertionError(
        "Chưa thấy đúng lỗi chèn sau commit; "
        "không tiếp tục như thể thí nghiệm đã thành công"
    )

if not fault_marker.exists():
    raise AssertionError("Thiếu marker của lỗi lab")
```

Không coi mọi exception là kết quả đúng của thí nghiệm. Lỗi Java, dependency, parser, storage hoặc timeout cần được điều tra riêng. Chỉ tiếp tục khi thấy đúng FAULT_TAG sau writer và marker tương ứng.

60 giây là khoảng chờ minh họa cho fixture rất nhỏ, không phải SLA. Nếu hết thời gian, không xóa checkpoint hoặc đánh dấu nguồn đã xong.

AvailableNow xử lý phần nguồn sẵn có rồi dừng khi thành công; ở bước này query kết thúc vì lỗi có chủ ý. Đợt A vẫn cần được query xác nhận hoàn tất ở lần tiếp tục.

## 14. Kiểm tra đích ngay sau lỗi

Delta có thể đã có dữ liệu dù query kết thúc lỗi. Đọc bảng bằng format Delta để dùng tập tệp thuộc transaction log, không đọc trực tiếp mọi tệp Parquet trong thư mục bảng.

```python
def target_control():
    return (
        spark.read.format("delta").load(target_uri)
        .agg(
            F.count("*").alias("n"),
            F.countDistinct("event_id").alias("distinct_ids"),
            F.sum("amount_cents").alias("total_cents")
        )
        .first()
        .asDict()
    )

assert target_control() == {
    "n": 3,
    "distinct_ids": 3,
    "total_cents": 4_500
}

fault_info = json.loads(
    fault_marker.read_text(encoding="utf-8")
)
assert fault_info["app_id"] == APP_ID

failed_batch_id = int(fault_info["batch_id"])

first_target = spark.read.format("delta").load(target_uri)

batch_ids_present = {
    row["_source_batch_id"]
    for row in (
        first_target
        .select("_source_batch_id")
        .distinct()
        .limit(2)
        .collect()
    )
}

assert batch_ids_present == {failed_batch_id}
```

Chỉ một dòng aggregate và một tập batch id có trần được đưa về Python. Không thu toàn bộ bảng để kiểm tra bằng list.

Kết quả mong đợi này cho thấy đúng khoảng hở đang được khảo sát: dữ liệu đích đã commit, còn query chưa hoàn tất batch tương ứng. Nó không chứng minh mọi lỗi đều xảy ra sau commit.

Không xóa dữ liệu đích để “dọn bản ghi lỗi”, vì dữ liệu này là phần commit thành công mà cơ chế tái chạy cần nhận diện. Không xóa checkpoint để ép luồng đi từ đầu.

Có thể xem history của bảng để hỗ trợ điều tra, nhưng đừng dùng riêng số phiên bản bảng làm số batch streaming. Một bảng có thể có các transaction metadata hoặc thao tác quản trị khác ngoài append dữ liệu.

## 15. Chạy lại cùng checkpoint, APP_ID và callback

Lần tiếp tục vẫn dùng hàm `start_lab_query`. Marker đã tồn tại nên callback không chèn lỗi lần nữa; writer vẫn nhận cùng transaction identity khi batch A được gọi lại.

```python
def wait_success(query, timeout_seconds=60):
    try:
        finished = query.awaitTermination(timeout_seconds)
        if not finished:
            raise TimeoutError(
                "Query chưa kết thúc; xem progress và log"
            )
    finally:
        if query.isActive:
            query.stop()

    failure = query.exception()
    if failure is not None:
        raise RuntimeError(str(failure))

query_recovered = start_lab_query()
wait_success(query_recovered)

assert query_recovered.id == first_query_id

assert target_control() == {
    "n": 3,
    "distinct_ids": 3,
    "total_cents": 4_500
}
```

Các điều kiện cần giữ:

| Thành phần | Khi khởi động lại bình thường |
|---|---|
| Checkpoint | Giữ nguyên |
| APP_ID | Giữ nguyên |
| Source và phạm vi input | Giữ nguyên hợp đồng |
| Bảng đích | Giữ nguyên |
| Logic biến đổi | Không đổi ý nghĩa của batch chưa commit |
| batch_id của batch được gọi lại | Do checkpoint/query quản lý |

Nếu đổi APP_ID thành một UUID mới ở bước này, đích có thể coi cùng batch là một yêu cầu mới và append ba dòng lần nữa. Đó không phải cách sửa lỗi retry.

Nếu sau lần tiếp tục bảng có sáu dòng và tổng 9.000, cần xem đúng writer có dùng hai tùy chọn giao dịch không, APP_ID có đổi không, checkpoint có bị thay không và có writer khác chạm vào đích không. Không chỉ chạy `dropDuplicates` cuối cùng rồi tuyên bố cơ chế ghi đã đúng.

Một cơ chế tái chạy tốt bảo vệ **hiệu ứng ghi** ở ranh giới commit. Dọn trùng sau khi đã ghi không cung cấp cùng đặc điểm cho người đọc đang truy cập trong khoảng giữa.

## 16. Đợt B: batch mới vẫn được ghi

Chỉ công bố B sau khi A đã được query xác nhận thành công:

```python
publish_phase("B")

query_b = start_lab_query()
wait_success(query_b)

assert target_control() == {
    "n": 5,
    "distinct_ids": 5,
    "total_cents": 10_000
}
```

B là batch mới theo tiến độ nguồn, có phiên bản giao dịch mới. Cơ chế chống retry A không được làm mất dữ liệu B.

Đối chiếu theo business key:

```python
customer_report = (
    spark.read.format("delta").load(target_uri)
    .groupBy("customer_id")
    .agg(
        F.count("*").alias("n"),
        F.sum("amount_cents").alias("total_cents")
    )
)

expected_customers_after_b = {
    "c1": (2, 3_000),
    "c2": (2, 4_500),
    "c3": (1, 2_500)
}

customer_rows = customer_report.limit(4).collect()
assert len(customer_rows) == 3

actual_customers_after_b = {
    row["customer_id"]: (row["n"], row["total_cents"])
    for row in customer_rows
}
assert actual_customers_after_b == expected_customers_after_b
```

Fixture có ba khách hàng nên báo cáo này có giới hạn rõ. Trong nguồn thật, dùng đối chiếu phân tán khi số nhóm lớn.

Không assertion B luôn là batch id 1 trong mọi trường hợp. Query có thể có batch rỗng hoặc lịch sử trước đó; điều quan trọng là tiến độ và transaction version của query được quản lý nhất quán.

## 17. Đợt C: chống retry không phải chống trùng sự kiện

```python
publish_phase("C")

query_c = start_lab_query()
wait_success(query_c)

assert target_control() == {
    "n": 6,
    "distinct_ids": 5,
    "total_cents": 11_500
}

event_id_profile = (
    spark.read.format("delta").load(target_uri)
    .groupBy("event_id")
    .agg(F.count("*").alias("copies"))
)

duplicate_preview = (
    event_id_profile
    .filter(F.col("copies") > 1)
    .limit(2)
    .collect()
)

assert len(duplicate_preview) == 1
assert duplicate_preview[0]["event_id"] == "e002"
assert duplicate_preview[0]["copies"] == 2
```

Kết quả này **đúng với hợp đồng lab**: mỗi dòng nguồn mới được append, còn retry cùng batch không được append thêm.

Nếu sản phẩm muốn mỗi event_id chỉ có một dòng, có thể cần deduplication streaming, cơ chế khóa ở đích hoặc MERGE theo event_id với chính sách xung đột. Phải nói rõ:

- Hai dòng có cùng event_id và payload khác nhau là lỗi hay một sửa đổi hợp lệ?
- Deduplication áp dụng trong một batch hay toàn lịch sử?
- Có khoảng thời gian giữ dấu đã gặp không?
- Có nhiều writer cùng ghi không?
- Khi replay từ checkpoint mới, khóa nghiệp vụ có tiếp tục bảo vệ không?

`dropDuplicates(["event_id"])` trên riêng `batch_df` chỉ so các dòng trong batch ấy. Nó không tự tra toàn bộ lịch sử đích. Nếu có các payload khác nhau cho cùng khóa, việc chọn một dòng tùy ý có thể làm mất thông tin.

Một phép MERGE cũng cần kiểm tra source có nhiều dòng khớp cùng khóa đích không. Không coi MERGE là câu lệnh tự xác định grain và bản ghi thắng cho mọi dữ liệu. Xem [ngữ nghĩa MERGE trong Delta Lake](https://docs.delta.io/delta-update/#operation-semantics).

## 18. Khi nào nên dùng MERGE thay cơ chế append transaction?

Hai cơ chế giải các câu hỏi khác nhau:

| Cơ chế | Phạm vi chính | Điều chưa tự giải quyết |
|---|---|---|
| Transaction identity theo batch | Cùng lần ghi được gọi lại | Event trùng ở batch khác |
| Insert/upsert theo event_id | Tính duy nhất hoặc cập nhật theo sự kiện | Xung đột payload, thứ tự phiên bản |
| Upsert theo order_id và version | Trạng thái mới nhất của đơn hàng | Sửa đổi cũ đến sau, nhiều dòng source |
| Ledger và DML trong một transaction đích | Gắn ghi dữ liệu với dấu đã xử lý | Chuẩn bị staging, concurrency, retention |

Một mẫu MERGE dạng **tham khảo**, chưa phải phần thực thi của lab:

```python
# Giả định source đã có đúng một dòng cho mỗi event_id,
# target đã đúng grain, và hợp đồng giữ bản đầu tiên là hợp lệ.
#
# from delta.tables import DeltaTable
#
# target = DeltaTable.forPath(spark, target_uri)
# (
#     target.alias("t")
#     .merge(
#         unique_source.alias("s"),
#         "t.event_id = s.event_id"
#     )
#     .whenNotMatchedInsertAll()
#     .execute()
# )
```

Mẫu này không cập nhật dòng đã có. Nếu cùng event_id mà amount thay đổi, nó sẽ giữ bản cũ; đó chỉ là lựa chọn đúng khi hợp đồng nói như vậy.

Với cập nhật trạng thái, cần phiên bản hoặc thứ tự nguồn đủ tin cậy để không làm dữ liệu lùi. Ví dụ, chỉ thay trạng thái khi `source_version` mới hơn; nếu cùng version mà nội dung khác, phải xử lý xung đột theo hợp đồng.

Một phép cập nhật dạng `t.total = t.total + s.delta` có thể cộng lặp khi MERGE được chạy lại, dù câu lệnh là transaction nguyên tử. Tính nguyên tử và tính lũy đẳng là hai thuộc tính khác nhau. Cần ledger/định danh giao dịch hoặc cách biểu diễn giá trị thay thế đúng ý nghĩa.

Nếu đầu ra upstream là aggregate Update, `s.total` có thể là giá trị hiện tại, không phải khoản delta cần cộng. Sink phải nhận diện đúng khóa aggregate và ngữ nghĩa update.

Không ghép nhiều MERGE vào nhiều bảng rồi coi toàn callback là một transaction nguyên tử. Mỗi câu lệnh/bảng có ranh giới commit riêng theo khả năng hệ thống.

## 19. Ledger giao dịch ở cơ sở dữ liệu quan hệ

Với một đích không hỗ trợ tùy chọn Delta, có thể dùng bảng ghi nhận batch cùng dữ liệu trong một transaction của chính cơ sở dữ liệu.

Mô hình ledger:

```text
PRIMARY KEY:
  (pipeline_epoch, sink_name, batch_id)

Các trường tham khảo:
  phiên bản hợp đồng
  định danh dữ liệu nguồn
  thời điểm commit
  số dòng hoặc thông tin kiểm soát phù hợp
```

Chìa khóa là **tính nguyên tử giữa hiệu ứng dữ liệu và dấu đã áp dụng**.

Pseudocode bên dưới mô tả ý tưởng, không phải SQL chạy nguyên trạng trên mọi hệ quản trị:

```text
BEGIN TRANSACTION trong hệ thống đích

  Thử chiếm khóa ledger của (epoch, sink, batch)
  theo cơ chế unique constraint và transaction phù hợp.

  Nếu khóa đã được commit:
      Xác nhận hợp đồng/payload tương thích.
      Không áp dụng dữ liệu lần nữa.

  Nếu khóa là mới:
      Áp dụng dữ liệu từ staging đã hoàn chỉnh.
      Ghi dấu batch hoàn tất trong cùng transaction.

COMMIT

Nếu lỗi trước commit:
  ROLLBACK phần hiệu ứng và dấu ledger của transaction đó.
```

Không triển khai bằng “SELECT chưa có → ghi dữ liệu → INSERT marker” ở ba thao tác không nguyên tử. Hai tiến trình có thể cùng thấy chưa có, hoặc dữ liệu đã commit nhưng marker chưa được ghi.

Nếu Spark dùng JDBC để ghi nhiều partition, mỗi kết nối có thể có transaction riêng. Một lệnh batch write không tự tạo một transaction toàn cục gắn với ledger của callback.

Một cách tổ chức là:

1. Ghi dữ liệu vào staging theo attempt có nhận diện và phạm vi rõ.
2. Xác nhận staging của batch hoàn chỉnh, không còn ghi dở.
3. Gọi một thủ tục đích để áp dụng staging và ledger trong transaction.
4. Chỉ trả callback thành công khi biết commit đã hoàn tất.
5. Dọn staging theo chính sách sau khi không còn cần để khôi phục.

Nếu staging được ghi lại, cần khóa record hoặc source locator ổn định để không nhân bản trong staging. Dùng event_id làm khóa chỉ đúng khi hợp đồng đảm bảo event_id thực sự duy nhất; dữ liệu có bản sao hợp lệ hoặc nhiều phiên bản cần grain khác.

Attempt id có thể khác giữa các lần chuẩn bị staging, nhưng logical commit id của batch phải ổn định. Không dùng attempt id mới để vô hiệu hóa việc nhận diện batch đã áp dụng.

## 20. Không dùng dấu thư mục hoặc biến Python làm ledger bền vững

Các phản ví dụ:

```python
# KHÔNG dùng làm cơ chế commit sản xuất:
#
# processed_batches = set()
# def callback(df, batch_id):
#     if batch_id in processed_batches:
#         return
#     df.write.mode("append").parquet(target_uri)
#     processed_batches.add(batch_id)
#
# def callback_with_marker(df, batch_id):
#     if marker_exists(batch_id):
#         return
#     df.write.mode("append").parquet(target_uri)
#     create_marker(batch_id)
```

Set trong Python mất khi driver khởi động lại. Marker rời dữ liệu có khoảng hở:

| Thứ tự | Lỗi ở giữa gây ra gì? |
|---|---|
| Marker trước, dữ liệu sau | Có thể bỏ dữ liệu chưa ghi |
| Dữ liệu trước, marker sau | Có thể ghi lặp dữ liệu đã commit |
| Chỉ kiểm tra thư mục tồn tại | Thư mục có thể thuộc ghi dở hoặc có nội dung khác |
| Ghi đè đường dẫn batch mỗi lần | Phụ thuộc commit/overwrite của storage và người đọc đồng thời |

Đường dẫn có tên batch id là một thành phần định danh, chưa tự là giao thức publish nguyên tử. Không mặc định `overwrite` an toàn cho mọi object storage hoặc mọi reader.

Marker `injected_after_commit.json` trong lab chỉ quyết định có ném lỗi cố ý nữa hay không. Dù marker bị mất, định danh giao dịch của bảng mới là nơi cần quyết định dữ liệu đã áp dụng. Không chuyển vai trò của marker lab thành bảo đảm ghi dữ liệu.

Nếu chỉ cần ghi streaming trực tiếp vào một sink đã có giao thức commit phù hợp, native `writeStream.format(...)` có thể đơn giản hơn việc tự bọc batch writer bằng `foreachBatch`. Chỉ dùng callback khi có nhu cầu cụ thể như xử lý batch bổ sung, MERGE hoặc tích hợp đích.

## 21. Giữ xử lý phân tán trong callback

`foreachBatch` cho phép dùng API batch trên từng phần dữ liệu hữu hạn. Điều đó không có nghĩa micro-batch luôn đủ nhỏ để đưa về driver.

```python
# PHẢN VÍ DỤ, không chạy với batch lớn:
#
# def write_rows(batch_df, batch_id):
#     rows = batch_df.collect()
#     for row in rows:
#         send_to_service(row)
```

Mẫu này tạo list của toàn bộ batch tại driver, giới hạn thông lượng bằng vòng lặp một tiến trình và vẫn chưa giải quyết retry.

Các hướng phù hợp hơn tùy đích:

| Nhu cầu | Cách đánh giá |
|---|---|
| Ghi bảng hỗ trợ Spark connector | Dùng writer phân tán và giao thức commit của connector |
| Ghi Delta append có nhận diện retry | Tùy chọn giao dịch của batch writer như lab |
| Upsert theo khóa nghiệp vụ | MERGE có quy tắc grain, version và xung đột |
| Ghi JDBC khối lượng lớn | Staging và commit ở đích, kiểm soát kết nối |
| Gọi dịch vụ ngoài | Idempotency key, batch có giới hạn, quota toàn cụm và retry |
| Báo cáo vài chỉ số | Tổng hợp trong Spark rồi chỉ thu kết quả nhỏ |

Nếu dùng `foreachPartition` bên trong callback để gọi dịch vụ, vẫn có retry ở cấp task. Idempotency key chỉ theo `batch_id` có thể chưa đủ nếu một batch được gửi thành nhiều request; đích cần phân biệt thao tác nào trong batch đã áp dụng.

Một request id có thể bao gồm pipeline epoch và khóa record/nguồn ổn định. Với nhiều dòng cùng event_id hợp lệ, không dùng event_id đơn lẻ làm khóa mà vô tình bỏ dữ liệu.

Giữ batch và request hữu hạn, tạo client ở nơi thực thi thích hợp, đặt timeout, giới hạn concurrency toàn cụm và biết tác động bên ngoài có thể đã xảy ra dù client không nhận phản hồi. Một timeout không chứng minh đích chưa commit.

Không gửi email, thanh toán hoặc webhook thật trong bài lab. Các tác động đó cần hợp đồng idempotency của dịch vụ tương ứng, không được bảo vệ chỉ bởi transaction Delta của một bảng khác.

## 22. Cache, batch rỗng và callback sau phép stateful

### Cache hỗ trợ hiệu năng, không cung cấp tính bền vững

Nhiều action trên cùng batch có thể làm tính toán lại. Khi cần tái sử dụng, persist và unpersist trong `finally`:

```python
# Mẫu cấu trúc, không start thêm query trong lab.
def process_with_multiple_actions(batch_df, batch_id):
    cached = batch_df.persist(StorageLevel.MEMORY_AND_DISK)
    try:
        # Các kiểm tra/ghi thực sự cần thiết dùng cached.
        # Mỗi thao tác vẫn cần cơ chế commit đúng.
        pass
    finally:
        cached.unpersist()
```

Cache mất khi tài nguyên hoặc tiến trình mất. Nó không thay nguồn replay được, checkpoint hoặc ledger. Cùng kết quả trong một lần gọi nhờ cache chưa chứng minh cùng kết quả qua một driver restart.

Không thêm cache cho mọi callback chỉ vì có foreachBatch. Nếu writer chỉ thực hiện một action, lợi ích có thể không bù chi phí. Đo và gắn cache với các lần tái sử dụng cụ thể.

### Batch rỗng vẫn là một trường hợp hợp đồng

Callback có thể nhận DataFrame không có dòng đầu ra dù query có tiến độ cần xử lý. Lab stateless bỏ qua ghi khi `isEmpty()` trả true.

Nếu dùng ledger hoặc watermark/state, cần nói rõ “batch rỗng” nghĩa là:

- Không có dòng nguồn.
- Có nguồn nhưng bị filter hết.
- Có nguồn nhưng aggregate chưa phát output.
- Có bước dọn state mà không phát dòng cho sink.

Các trường hợp này không nhất thiết đồng nghĩa. Không dùng một `return` để che lỗi chưa ghi, hoặc coi một aggregate không phát output là mất dữ liệu.

### Không thay writer bằng lấy mẫu rồi kết thúc callback stateful

Với query có state upstream, cần bảo đảm xử lý phần đầu ra và tiến độ của toán tử đúng yêu cầu engine. Một action như `show(20)`, `head(1)` hoặc một nhánh `return` sớm chỉ xem một phần dữ liệu không thể được coi như đã hoàn thành toàn bộ hiệu ứng ghi.

Trong lab, writer tiêu thụ DataFrame không rỗng; không có toán tử stateful trước callback. Khi chuyển ví dụ sang aggregate, deduplication hoặc stream-stream join:

1. Kiểm tra yêu cầu tiêu thụ toàn batch và giới hạn hỗ trợ của nền tảng.
2. Chọn mode đúng ý nghĩa các dòng callback nhận.
3. Thực hiện action ghi đầy đủ theo giao thức đích.
4. Không dùng mẫu debug để thay thế action xử lý.
5. Đối chiếu state, progress và đích sau retry.

Không gọi thêm một `count()` đắt tiền chỉ như nghi thức. Mỗi action cần phục vụ một điều kiện đúng hoặc một phép đo có mục đích.

## 23. Nhiều sink: tái chạy từng đích khác transaction toàn cục

Giả sử callback ghi bảng chi tiết A và bảng báo cáo B:

```text
ghi A → commit
ghi B → lỗi
callback không hoàn tất
query khởi động lại → callback được gọi lại
```

Nếu A và B đều có cơ chế idempotent đúng, lần chạy sau có thể:

- Nhận diện A đã áp dụng batch và không ghi lặp.
- Ghi B đang thiếu.
- Chỉ trả callback thành công sau khi cả hai đích đã xong.

Tuy nhiên, trong khoảng lỗi, người đọc có thể thấy A mới còn B cũ. Có thể tái chạy không đồng nghĩa có một transaction nguyên tử xuyên hai bảng hoặc hai hệ thống.

Một mẫu cấu trúc với Delta, **không thực thi thêm trong lab chính**:

```python
# Các URI đích và namespace dưới đây phải được quản lý riêng.
#
# def write_one_target(df, batch_id, path, app_id):
#     (
#         df.write.format("delta")
#         .mode("append")
#         .option("txnAppId", app_id)
#         .option("txnVersion", int(batch_id))
#         .save(path)
#     )
#
# def write_two_targets(batch_df, batch_id):
#     cached = batch_df.persist(StorageLevel.MEMORY_AND_DISK)
#     try:
#         write_one_target(
#             cached, batch_id, detail_uri, detail_app_id
#         )
#         report = cached.groupBy("customer_id").agg(
#             F.sum("amount_cents").alias("batch_total_cents")
#         )
#         write_one_target(
#             report, batch_id, report_uri, report_app_id
#         )
#     finally:
#         cached.unpersist()
```

Báo cáo trong mẫu là tổng **của batch**, không phải tổng khách hàng toàn lịch sử. Nếu lưu các tổng batch để cộng về sau, cần giữ định danh batch và chống ghi lặp theo đúng grain. Nếu đích muốn tổng hiện tại, cần cách cập nhật khác.

Khi cần người đọc chỉ nhìn thấy dữ liệu đồng bộ, cân nhắc:

| Phương án | Đặc điểm |
|---|---|
| Một đích bền vững chuẩn rồi suy dẫn các sản phẩm khác | Giảm số hiệu ứng trong callback nguồn |
| Bảng trạng thái publish theo batch/phiên bản | Người đọc cần tôn trọng ranh giới công bố |
| Giao dịch đa bảng được nền tảng hỗ trợ | Kiểm tra rõ phạm vi và phiên bản |
| Transactional outbox ở hệ thống đích | Tách commit nghiệp vụ khỏi gửi tác động ngoài |
| Hai query độc lập | Có tiến độ/checkpoint độc lập và chấp nhận độ lệch theo hợp đồng |

Không chỉ ghi một “done marker” sau A/B rồi tự cho rằng mọi reader sẽ nhất quán. Reader phải được thiết kế để dùng marker/phiên bản và mọi bước publish phải có ngữ nghĩa khôi phục.

Nếu các đích cần mức song song hay độ trễ khác nhau, hai query hoặc các tầng suy dẫn có thể dễ vận hành hơn callback tuần tự. Đổi thiết kế cũng đồng nghĩa phải xem lại phạm vi retry và các bất biến của sản phẩm.

## 24. Xử lý lỗi: trả bình thường chỉ khi hiệu ứng đã được bảo đảm

Một callback được xem là hoàn tất khi trả về bình thường. Vì vậy, mẫu sau có thể làm mất dữ liệu:

```python
# PHẢN VÍ DỤ:
#
# def unsafe_callback(batch_df, batch_id):
#     try:
#         write_to_target(batch_df)
#     except Exception as exc:
#         print(exc)
#         return
```

Nếu đích chưa commit nhưng callback trả bình thường, query có thể tiến qua batch đó. Log lỗi không thay thế hiệu ứng ghi.

Phản ứng phù hợp theo loại lỗi:

| Loại lỗi | Cách tiếp cận |
|---|---|
| Tạm thời ở mạng/storage | Retry có giới hạn và cùng idempotency key, hoặc để query lỗi để điều phối phục hồi |
| Kết quả commit chưa rõ do mất phản hồi | Truy vấn/gửi lại theo giao thức idempotent của đích |
| Dữ liệu vi phạm hợp đồng | Dừng hoặc cách ly theo quy tắc được định nghĩa |
| Schema/logic không tương thích | Sửa và đánh giá batch đang dở, không đổi identity để né |
| Một sink đã commit, sink khác lỗi | Giữ định danh từng sink và xử lý phần thiếu |
| Lỗi không nằm trong dự kiến lab | Dừng thí nghiệm, giữ checkpoint và bằng chứng |

Không retry vô hạn trong callback, vì query có thể treo, giữ tài nguyên và che trạng thái lỗi với hệ thống điều phối. Nếu có retry cục bộ, dùng backoff hữu hạn, timeout và phân loại lỗi phù hợp; giữ logical write identity.

Khi tiếp tục sau lỗi, driver hoặc job runner cần được cấu hình để restart có kiểm soát. Đừng giả định mọi exception callback tự được Spark xử lý lại ngay trong cùng query. Task retry và query restart là hai mức khác nhau.

Trong lab, exception sau commit được đưa ra và query kết thúc. Người học chủ động start lại từ checkpoint để khảo sát tình huống. Không dùng mã chèn lỗi này trong sản xuất.

## 25. Checkpoint reset, backfill và retention

Checkpoint, namespace ghi và dữ liệu đích tạo thành một hợp đồng vòng đời.

| Tình huống | Điều cần giữ hoặc quyết định |
|---|---|
| Restart sau lỗi bình thường | Giữ checkpoint, APP_ID và logic tương thích |
| Tạo checkpoint mới cho nguồn cũ | Xác định replay, đích và namespace mới |
| Backfill lịch sử | Xác định phạm vi, version, upsert/thay thế và đối chiếu |
| Clone query sang môi trường mới | Không làm va identity với đích chung ngoài ý định |
| Xóa/bảo trì transaction metadata | Thời gian replay còn được bảo vệ không? |
| Thay phiên bản logic khi có batch dở | Nội dung cùng batch id có còn cùng ý nghĩa không? |

Đổi APP_ID khi reset checkpoint giúp tránh việc batch 0 mới bị bỏ qua do va batch 0 cũ. Nhưng nếu toàn bộ sự kiện nguồn được replay vào cùng bảng append, chúng vẫn có thể tạo bản sao nghiệp vụ dưới các transaction mới.

Vì vậy, một quy trình reset cần đi kèm một trong các quyết định hợp lệ:

- Tạo bảng đích/phiên bản mới để đối chiếu rồi công bố.
- Upsert theo khóa và version nghiệp vụ đã xác định.
- Thay phạm vi dữ liệu theo transaction/cơ chế bảng hỗ trợ.
- Chấp nhận replay thành dữ liệu mới khi đó là ý định sản phẩm.

Không xóa checkpoint, đổi APP_ID và tiếp tục ghi chung đích như thao tác sửa lỗi mặc định.

Nếu ledger chỉ giữ 7 ngày còn quy trình khôi phục có thể replay dữ liệu 30 ngày, khoảng ngày cũ có thể không còn được bảo vệ theo batch. Định cỡ retention theo khoảng dừng, retry, backfill và điều tra thực tế.

Tính lũy đẳng cũng không thay tính sẵn có của nguồn. Nếu dữ liệu gốc bị mất trước khi batch ghi xong, một định danh batch không thể tự tái tạo các dòng cần ghi.

## 26. Theo dõi hiệu ứng ở đích cùng tiến độ query

Các chỉ số query giúp biết batch đang xử lý ra sao, nhưng không đủ để kết luận mọi hiệu ứng ngoài query đã hoàn tất.

Nên gắn thông tin quan sát với:

| Thông tin | Vai trò |
|---|---|
| Pipeline epoch/APP_ID | Namespace ổn định |
| Query id và run id | Phân biệt query logic với lần chạy |
| Batch id | Nối callback với tiến độ |
| Sink/table | Biết hiệu ứng thuộc đích nào |
| Phiên bản logic và schema | Giải thích cùng batch có nội dung gì |
| Transaction/commit id của đích nếu có | Nối bằng chứng commit thực tế |
| Trạng thái callback | Bắt đầu, ghi đích xong, lỗi hoặc trả thành công |
| Chỉ số dữ liệu nhỏ có mục đích | Count, tổng, số vi phạm hoặc phạm vi source |

Dòng log “write started” không chứng minh đã commit. Dòng log “write succeeded” cũng cần phân biệt với “streaming batch completed” vì khoảng hở sau commit vẫn tồn tại.

Metadata `_pipeline_id` và `_source_batch_id` ở lab giúp truy vết, không tự áp constraint. Chống ghi lặp ở đây do transaction identity được writer truyền cho Delta.

Có thể tạo báo cáo phân tán theo batch:

```python
batch_report = (
    spark.read.format("delta").load(target_uri)
    .groupBy("_pipeline_id", "_source_batch_id")
    .agg(
        F.count("*").alias("n"),
        F.sum("amount_cents").alias("total_cents")
    )
)

batch_report.orderBy("_source_batch_id").show(
    20, truncate=False
)
```

Không cộng số dòng của mọi lần callback bắt đầu trong log để gọi là số dữ liệu duy nhất. Cùng batch có thể xuất hiện nhiều lần. Cũng không cộng mọi transaction attempt mà không biết attempt nào commit.

Nếu callback thực hiện nhiều action, metric tốc độ nguồn có thể chịu ảnh hưởng của tính toán lại. Đối chiếu source, batch output và target bằng cùng grain trước khi kết luận “đã xử lý gấp đôi sự kiện”.

## 27. Quy trình thực hành của bài

1. Chuẩn bị môi trường PySpark/Delta tương thích trong phiên riêng.
2. Tạo gốc lab mới, APP_ID cố định và các đường dẫn tách biệt.
3. Công bố chỉ đợt A.
4. Start query với callback có lỗi chèn sau Delta commit.
5. Xác nhận đúng FAULT_TAG; không coi lỗi môi trường là thành công.
6. Đọc Delta và kiểm tra 3 dòng, 4.500 cent, batch id từ marker.
7. Start lại cùng checkpoint và APP_ID; kiểm tra vẫn 3 dòng, 4.500 cent.
8. Công bố B; kiểm tra 5 dòng, 10.000 cent.
9. Công bố C; kiểm tra 6 dòng, 11.500 cent, chỉ 5 event_id phân biệt.
10. Ghi kết luận riêng cho retry idempotency và bản sao nghiệp vụ.

Bảng kết quả để người học tự điền:

| Điều kiện | Kỳ vọng | Quan sát |
|---|---|---|
| Lỗi lần đầu | Đúng tag chèn sau commit | Chưa chạy |
| Delta sau lỗi | 3 dòng, 4.500 cent | Chưa chạy |
| Sau recovery A | Không tăng dòng/tiền | Chưa chạy |
| Sau B | 5 dòng, 10.000 cent | Chưa chạy |
| Sau C | 6 dòng, 5 id phân biệt, 11.500 cent | Chưa chạy |
| Query của lab sau mỗi đợt | Đã kết thúc hoặc được dừng đúng đối tượng | Chưa chạy |

Chỉ điền kết quả thực sự quan sát. Không giả định một batch id cố định, thời gian xử lý hoặc số tệp Delta cố định.

Nếu chương trình đã chạy xong và muốn thực hành từ đầu, tạo gốc lab mới với APP_ID của epoch mới. Nếu đang khảo sát recovery, dùng gốc hiện tại và chạy phần recovery, không chạy lại phần tạo thư mục hoặc công bố A.

Marker là cơ chế đơn giản của thí nghiệm một driver, một lần chèn lỗi. Nó không mô phỏng mọi kiểu process crash, sự cố mạng hoặc transaction conflict. Giá trị của lab là kiểm tra một khoảng hở cụ thể và hiểu cơ chế bảo vệ cần có.

## 28. Bài tập

Làm phần đề trước rồi xem phần tự đối chiếu.

### Bài 1 — Khoảng hở commit

Callback ghi xong 1.000 dòng vào đích, rồi driver lỗi trước khi batch được query xác nhận.

- Batch có thể được gọi lại không?
- Checkpoint có tự xóa 1.000 dòng đã commit không?
- Đích cần khả năng gì để lần chạy lại không tạo 2.000 dòng?

### Bài 2 — Chọn định danh

Một query restart bình thường từ cùng checkpoint. So sánh:

- `batch_id` đơn lẻ.
- `(APP_ID ổn định, batch_id)`.
- `(run_id mới, batch_id)`.
- UUID sinh mỗi callback.

Phương án nào thể hiện đúng cùng batch qua restart? Vì sao các phương án khác có thể va hoặc ghi trùng?

### Bài 3 — Đếm fixture

- Sau A commit nhưng callback lỗi, đích có bao nhiêu dòng và tổng bao nhiêu?
- Sau recovery A, kết quả phải thay đổi thế nào?
- Sau B và C, nêu count, distinct event_id và tổng.
- Vì sao e002 ở C vẫn được ghi trong lab?

### Bài 4 — Marker sai vị trí

Một thiết kế dùng marker trong storage:

1. Ghi marker “done”.
2. Append dữ liệu.
3. Callback trả về.

Thiết kế khác đảo bước 1 và 2.

- Mỗi thiết kế có nguy cơ gì nếu lỗi ở giữa?
- Tại sao marker của lab không được dùng làm ledger commit?

### Bài 5 — Cộng delta bằng MERGE

Một callback chạy:

```text
Khi khóa đã có:
  target.total = target.total + source.delta
```

- Câu lệnh nguyên tử có tự idempotent không?
- Cùng batch chạy lại sẽ gây tác động gì?
- Nêu một cách bảo vệ phù hợp với hợp đồng delta.

### Bài 6 — Reset checkpoint

Người vận hành tạo checkpoint mới, batch id bắt đầu lại, nhưng giữ APP_ID cũ vào cùng bảng Delta.

- Vì sao dữ liệu mới có thể bị bỏ qua?
- Chỉ đổi APP_ID đã giải quyết mọi trùng sự kiện khi replay nguồn cũ chưa?
- Cần kế hoạch đích gì khi backfill?

### Bài 7 — Hai sink

A commit thành công, B lỗi. Callback không hoàn tất.

- Lần chạy lại cần làm gì tại A và B?
- Dù cả hai sink idempotent, có bảo đảm người đọc chưa từng thấy A mới/B cũ không?
- Nêu một thiết kế nếu cần ranh giới công bố chung.

### Bài 8 — Nuốt lỗi

Callback bắt mọi exception từ writer, in log và return.

- Query có thể ghi nhận batch hoàn tất không?
- Vì sao đây là nguy cơ mất dữ liệu?
- Nên xử lý thế nào với lỗi chưa có hiệu ứng ghi được bảo đảm?

### Bài 9 — Kết quả không xác định

Callback lookup giá từ API ngoài. Lần đầu giá 100 và đã commit; retry cùng identity lookup được giá 120.

- Đích bỏ qua retry có chứng minh giá 120 đã được áp dụng không?
- Vì sao đổi UUID ở retry chưa phải giải pháp?
- Nên cố định dữ kiện hoặc version theo cách nào?

### Bài 10 — Phạm vi của deduplication

Source có cùng event_id ở hai micro-batch khác nhau. Mỗi batch đã gọi `dropDuplicates(["event_id"])`.

- Có chắc đích chỉ có một event_id đó không?
- Khóa event_id có nhiều payload khác nhau cần quyết định gì?
- Transaction identity theo batch đang bảo vệ loại bản sao nào?

## 29. Tự đối chiếu

**Bài 1.** Có thể được gọi lại. Checkpoint không tự rollback transaction của đích. Cần định danh ghi ổn định cùng cơ chế áp dụng lặp không tạo thêm dữ liệu, chẳng hạn transaction identity mà đích hỗ trợ hoặc ledger và DML nguyên tử.

**Bài 2.** Cặp APP_ID ổn định và batch_id phù hợp với epoch được quản lý. Batch id đơn lẻ có thể trùng giữa query/epoch. Run id hoặc UUID mới làm cùng batch retry trông như yêu cầu mới và có thể ghi trùng.

**Bài 3.** Sau lỗi A: 3 dòng, 3 id phân biệt, 4.500 cent. Recovery A không tăng dữ liệu. Sau B: 5 dòng, 5 id, 10.000. Sau C: 6 dòng, 5 id, 11.500. C là dữ liệu mới theo tiến độ nguồn; lab không dedup theo event_id toàn lịch sử.

**Bài 4.** Marker trước dữ liệu có thể làm lần chạy sau bỏ qua dữ liệu chưa ghi; marker sau dữ liệu có thể làm ghi lại dữ liệu đã commit. Marker lab chỉ ngăn chèn lại lỗi cố ý. Transaction log Delta mới là cơ chế nhận diện hiệu ứng ghi đã áp dụng.

**Bài 5.** Không. Nguyên tử bảo vệ một lần thực thi, còn retry có thể cộng delta thêm lần nữa. Có thể ghi ledger của batch cùng thay đổi số liệu trong transaction đích, hoặc dùng giao thức transaction identity đúng phạm vi. Không đổi delta thành giá trị tuyệt đối nếu không có cơ sở nghiệp vụ.

**Bài 6.** Phiên bản batch mới có thể va lịch sử cùng APP_ID và bị coi là đã áp dụng. APP_ID mới tránh va identity nhưng replay nguồn cũ vẫn có thể tạo bản sao nghiệp vụ. Cần bảng/phiên bản mới, upsert theo grain/version hoặc thay phạm vi có kiểm soát và đối chiếu.

**Bài 7.** A cần nhận diện batch đã có, B thực hiện phần còn thiếu. Tái chạy không chứng minh có transaction chung; người đọc có thể từng thấy hai trạng thái lệch nhau. Có thể dùng một tầng bền vững chuẩn rồi suy dẫn, cơ chế publish theo phiên bản mà reader tôn trọng, hoặc khả năng giao dịch đa đích thực sự được nền tảng hỗ trợ.

**Bài 8.** Callback trả bình thường có thể cho query tiến qua batch dù đích thiếu dữ liệu. Log lỗi không hoàn tất hiệu ứng. Đưa lỗi ra, giữ checkpoint và phục hồi theo giao thức; chỉ trả thành công khi phần ghi đã được bảo đảm hoặc đã được cách ly đúng hợp đồng.

**Bài 9.** Không; transaction đầu tiên có thể đã giữ giá 100 và retry bị bỏ. UUID mới có thể ghi thêm một phiên bản không được quản lý hoặc nhân đôi dữ liệu. Cần snapshot/version giá, lưu dữ kiện làm giàu hoặc quy trình sửa đổi nghiệp vụ có khóa và thứ tự rõ.

**Bài 10.** Không, dedup trong mỗi batch không so lịch sử các batch khác. Nếu payload khác, cần quy tắc giữ bản đầu, bản mới theo version hoặc báo xung đột; không chọn tùy ý. Transaction identity theo batch bảo vệ lần thực thi lại cùng batch, không tự dedup sự kiện toàn lịch sử.

## 30. Các điều kiện của một callback có thể tái chạy

Một thiết kế đáng tin cậy cần giải thích được:

- Batch nào được gọi lại và định danh của nó ổn định trong phạm vi nào.
- Cùng định danh có cùng dữ liệu/logic hoặc cùng quyết định đã lưu hay không.
- Hiệu ứng ở đích và dấu đã áp dụng được commit theo giao thức nào.
- Lỗi sau commit, mất phản hồi và lỗi trước commit được xử lý thế nào.
- Bản sao nguồn, phiên bản nghiệp vụ và retry được phân biệt bằng khóa nào.
- Nhiều sink có thể lệch nhau ra sao và người đọc dùng ranh giới công bố nào.
- Checkpoint, transaction metadata, retention và backfill được quản lý cùng nhau thế nào.

`foreachBatch` mở đường dùng các phép xử lý batch trong một luồng streaming. Khả năng tái chạy đến từ hợp đồng dữ liệu và cơ chế commit của đích, được kiểm chứng ở những thời điểm lỗi quan trọng.