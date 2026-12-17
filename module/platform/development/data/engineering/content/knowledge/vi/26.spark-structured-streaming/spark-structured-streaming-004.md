# Xử lý event time, watermark và tổng hợp theo cửa sổ

## 1. Mục tiêu và phạm vi

Một giao dịch xảy ra lúc 12:06 có thể đến hệ thống sau giao dịch lúc 12:12. Nếu báo cáo cần doanh thu theo thời điểm giao dịch, chỉ nhóm theo lúc Spark nhận dữ liệu sẽ cho kết quả khác với nhóm theo thời điểm sự kiện.

Trong bài này, bạn sẽ học cách:

- Phân biệt event time, thời điểm đến nguồn và processing time.
- Xác định ranh giới tumbling, sliding và session window.
- Đặt watermark trước phép tổng hợp trên đúng cột thời gian.
- Phân biệt kết quả đang thay đổi với kết quả đã đóng theo chính sách dữ liệu trễ.
- Quan sát watermark, state và dữ liệu bị loại trong một luồng micro-batch.
- Đối chiếu streaming với batch mà không mặc định mọi sự kiện thô đều thuộc kết quả streaming cuối cùng.

Ví dụ dùng **Spark/PySpark 3.5.10, Python 3.10, JDK 17**, theo mô hình PySpark cổ điển. Luồng chính là JSON file source → timestamp → watermark → cửa sổ 10 phút → Parquet append. Đây là **micro-batch**, không phải Continuous Processing.

Toàn bộ fixture và tình huống là **dữ liệu tự tạo để giảng dạy**. Các đoạn mã và assertion chưa được chạy trong quá trình biên soạn. Các giá trị “kỳ vọng” là kết quả suy ra từ hợp đồng và trình tự dữ liệu, không phải log hoặc số đo hiệu năng đã thu thập.

## 2. Ba thời điểm không nên dùng thay thế nhau

| Mốc thời gian | Ý nghĩa | Ví dụ |
|---|---|---|
| Event time | Sự kiện xảy ra lúc nào theo hợp đồng dữ liệu | Giao dịch được xác nhận lúc 12:06 |
| Arrival/ingestion time | Nguồn hoặc nền tảng nhận/công bố dữ liệu lúc nào | Tệp chứa giao dịch được đưa vào nguồn lúc 12:15 |
| Processing time | Engine thực hiện công việc lúc nào | Spark xử lý tệp trong một micro-batch lúc 12:16 |

Event time có thể nhỏ hơn processing time nhiều giờ do thiết bị mất mạng hoặc backfill. Nó cũng có thể sai do đồng hồ thiết bị, parse timestamp hoặc đơn vị epoch.

Một báo cáo “doanh thu của 10 phút từ 12:00 đến trước 12:10” cần nói rõ đang dùng mốc nào. Thêm trigger 10 phút không tự tạo báo cáo 10 phút theo event time.

Ví dụ:

```text
Sự kiện X:
  event_time = 12:06
  được nhận sau một sự kiện có event_time = 12:12

Nếu nhóm theo event_time:
  X thuộc cửa sổ chứa 12:06.

Nếu thay bằng thời gian xử lý hiện tại:
  X có thể thuộc một cửa sổ khác, tùy lúc hệ thống chạy.
```

Trong luồng Data Engineering, nên giữ event time gốc hoặc khả năng truy vết về nguồn. Khi cần ingestion time, lưu nó thành trường riêng với định nghĩa rõ ràng. Không âm thầm ghi đè event time để che độ trễ.

## 3. Cửa sổ theo thời gian là khóa nhóm có ranh giới

Một aggregate theo cửa sổ thường có khóa dạng:

```text
(window.start, window.end, business_key)
```

Ví dụ, tổng tiền theo cửa sổ 10 phút và cửa hàng:

```python
# Biểu thức minh họa; events_ts được tạo trong phần lab.
summary = events_ts.groupBy(
    F.window("event_time", "10 minutes"),
    "store_id"
).agg(
    F.count("*").alias("event_count"),
    F.sum("amount_cents").alias("total_cents")
)
```

`functions.window` tạo một struct có `start` và `end`. Ranh giới trái được tính, ranh giới phải không được tính. Xem [tài liệu functions.window](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.sql/api/pyspark.sql.functions.window.html).

Với cửa sổ 10 phút được căn tại các mốc giờ-phút tròn của lab:

| Event time | Cửa sổ |
|---|---|
| 12:00:00 | [12:00, 12:10) |
| 12:09:59 | [12:00, 12:10) |
| 12:10:00 | [12:10, 12:20) |
| 12:19:59 | [12:10, 12:20) |

Không dùng `between(start, end)` với cả hai đầu bao hàm rồi mặc định cùng ngữ nghĩa; sự kiện ở đúng 12:10 có thể bị đếm sai hoặc đếm hai lần nếu tự ghép điều kiện.

`functions.window` khác với `pyspark.sql.Window` dùng cho các hàm phân tích như row_number hoặc tổng tích lũy trên dòng. Cùng có tên “window”, nhưng không thể hoán đổi hai API.

Một cửa sổ không có sự kiện không mặc định xuất hiện như một dòng tổng bằng 0. Nếu sản phẩm cần mọi khung thời gian có mặt, cần thêm lịch/thang thời gian và quy tắc điền thiếu ở lớp phù hợp.

## 4. Tumbling, sliding và session window

| Kiểu | Cách chia | Một sự kiện có thể thuộc bao nhiêu cửa sổ? |
|---|---|---|
| Tumbling | Cửa sổ độ dài cố định, liền nhau, không chồng | Một |
| Sliding | Cửa sổ độ dài cố định, mở theo bước trượt nhỏ hơn | Có thể nhiều |
| Session | Nhóm theo khoảng cách giữa các sự kiện của cùng khóa | Phụ thuộc phiên và việc hợp nhất |

Tumbling:

```python
F.window("event_time", "10 minutes")
```

Sliding 10 phút, trượt mỗi 5 phút:

```python
F.window("event_time", "10 minutes", "5 minutes")
```

Sự kiện lúc 12:07 thuộc cả [12:00, 12:10) và [12:05, 12:15). Đếm hoặc tổng qua mọi cửa sổ sliding sẽ chứa các đóng góp lặp theo thiết kế; không so tổng đó với tổng nguồn như một đại lượng không trùng.

Session với gap 5 phút:

```python
F.session_window("event_time", "5 minutes")
```

Session window có độ dài động; sự kiện mới có thể kéo dài hoặc nối các phiên khi khoảng thời gian phù hợp. Xem [tài liệu functions.session_window](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.sql/api/pyspark.sql.functions.session_window.html).

Ví dụ độc lập cho một người dùng: sự kiện lúc 12:00 và 12:03 có thể nằm trong một phiên với gap 5 phút, còn sự kiện 12:15 tạo phiên khác. Một sự kiện đến muộn ở giữa có thể làm cấu trúc phiên thay đổi nếu state còn được giữ.

Session streaming có ràng buộc mode và khóa nhóm riêng của phiên bản; không thay `window` bằng `session_window` trong mọi query rồi giữ nguyên cấu hình. Lab chính dùng tumbling để ranh giới và số liệu có thể đối chiếu rõ ràng.

## 5. Watermark trả lời câu hỏi nào?

Khi dữ liệu có thể đến muộn, engine cần một chính sách để quyết định giữ trạng thái cũ bao lâu và khi nào có thể phát kết quả không cập nhật nữa.

`withWatermark("event_time", "10 minutes")` khai báo mức trễ theo event time. Với một nhánh thời gian đơn giản, có thể suy luận mốc ứng viên:

```text
watermark ứng viên
≈ event_time lớn nhất đã quan sát
  - độ trễ cho phép
```

Watermark thực tế được phối hợp giữa partition và batch, nên phải quan sát progress; không suy ra nó lập tức bằng công thức trong mọi thời điểm. Xem [tài liệu DataFrame.withWatermark](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.sql/api/pyspark.sql.DataFrame.withWatermark.html).

Ví dụ tính toán:

| Event time lớn nhất đã quan sát | Delay | Mốc ứng viên |
|---|---|---|
| 12:12 | 10 phút | 12:02 |
| 12:31 | 10 phút | 12:21 |
| 12:55 | 10 phút | 12:45 |

Các mốc này không lấy từ đồng hồ hiện tại của máy. Nếu nguồn im lặng sau 12:12, chờ 30 phút thật không tự biến max event time thành 12:42.

Watermark cũng không phải:

- Lệnh sắp xếp dữ liệu theo timestamp.
- Bộ sửa đồng hồ sai hoặc parser sai.
- Cơ chế loại bản sao theo event id.
- Đảm bảo nhận mọi sự kiện có thể xuất hiện trong tương lai.
- Cam kết kết quả xuất hiện sau đúng một khoảng thời gian thực.

Nếu một cửa hàng không có sự kiện mới nhưng cửa hàng khác trong cùng nhánh có timestamp rất xa phía trước, tiến độ event time của nhánh có thể ảnh hưởng cửa sổ của cửa hàng chậm. Watermark không mặc định là một đồng hồ độc lập cho từng business key.

## 6. Sự kiện đến muộn và sự kiện bị loại không đồng nghĩa

Cần phân biệt:

| Thuật ngữ | Ý nghĩa trong bài |
|---|---|
| Đến không đúng thứ tự | Timestamp nhỏ hơn một số sự kiện đã đến trước |
| Đến muộn theo độ trễ | Cách xa tiến độ event time đang xét |
| Bị toán tử loại do watermark | Không được đưa vào trạng thái/kết quả vì ranh giới xử lý đã qua |
| Không hợp lệ | Sai schema hoặc vi phạm hợp đồng dữ liệu trước bước thời gian |

Một sự kiện đến sau nhưng còn trong phạm vi được giữ vẫn được cộng. Với delay đã chọn, dữ liệu trễ ít hơn mức đó được bảo vệ bởi cam kết nhận dữ liệu của watermark; ngoài mức đó có thể vẫn được xử lý, không nên coi là quy tắc loại tuyệt đối. Xem [ngữ nghĩa watermark cho aggregate](https://spark.apache.org/docs/3.5.10/structured-streaming-programming-guide.html#semantic-guarantees-of-aggregation-with-watermarking).

Trong aggregate cửa sổ, ranh giới cửa sổ và trạng thái đã đóng rất quan trọng. Không thay toàn bộ cơ chế bằng một filter Python kiểu:

```python
# PHẢN VÍ DỤ, không tương đương watermark của window aggregate:
# df.filter(F.col("event_time") >= current_watermark)
```

Một sự kiện có thể nằm trong một cửa sổ còn được giữ dù timestamp của nó nhỏ hơn mốc đang nhìn. Với sliding window, cùng một sự kiện còn có thể đóng góp vào các cửa sổ có trạng thái khác nhau. Hãy xem toán tử, cửa sổ và watermark thực tế.

Lab sẽ tạo sự kiện rất cũ **sau khi đã xác nhận cửa sổ đích được phát và đóng**. Điều này rõ hơn việc gọi mọi record trễ hơn 10 phút là chắc chắn bị bỏ.

## 7. Watermark, output mode và vòng đời state

Aggregate streaming phải giữ giá trị trung gian qua nhiều batch. Ví dụ khóa state có thể là cửa sổ và store_id, với giá trị count và sum.

```mermaid
flowchart LR
    S[Dữ liệu timestamp hợp lệ] --> W[withWatermark]
    W --> G[Nhóm theo cửa sổ và cửa hàng]
    G --> A[State cửa sổ đang mở]
    A --> U[Cập nhật khi dữ liệu đến]
    U --> A
    A --> F[Cửa sổ đủ điều kiện hoàn tất]
    F --> O[Phát kết quả append]
    F --> E[Loại state đã kết thúc]
```

| Output mode | Cách nhìn kết quả aggregate | Hệ quả thiết kế |
|---|---|---|
| Append | Phát kết quả cửa sổ đã hoàn tất theo chính sách | Có độ trễ chờ tiến độ event time |
| Update | Phát các dòng aggregate được cập nhật | Sink cần hiểu thay đổi theo khóa |
| Complete | Phát toàn bộ bảng aggregate được duy trì | Không chọn để kỳ vọng dọn mọi state cũ |

Ý nghĩa output mode được mô tả trong [API DataStreamWriter.outputMode](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.DataStreamWriter.outputMode.html).

Điều kiện quan trọng cho dọn state aggregate là watermark đặt trước aggregate, trên cùng cột event time dùng trong khóa thời gian, và mode phù hợp. Complete cần giữ toàn bộ bảng aggregate theo ngữ nghĩa của nó; chỉ gọi `withWatermark` không có nghĩa lịch sử sẽ được bỏ. Xem [điều kiện dọn trạng thái aggregate](https://spark.apache.org/docs/3.5.10/structured-streaming-programming-guide.html#conditions-for-watermarking-to-clean-aggregation-state).

Lab chọn Append và Parquet file sink, lưu kết quả cửa sổ đã đóng. Không dùng Update với file sink rồi kỳ vọng nó tự upsert vào các tệp cũ.

## 8. Fixture theo năm đợt đến có kiểm soát

Fixture gồm bảy giao dịch của một cửa hàng `s1`, số tiền tính bằng cent giả lập. Ngày sự kiện là **2025-01-01 UTC**. Đợt đến là thứ tự công bố vào nguồn, không phải thứ tự timestamp.

| Đợt | event_id | Event time | amount_cents | Vai trò trong thí nghiệm |
|---|---|---|---:|---|
| A | e001 | 12:01 | 100 | Cửa sổ [12:00, 12:10) |
| A | e002 | 12:04 | 200 | Cùng cửa sổ đầu |
| A | e003 | 12:12 | 400 | Đẩy max event time đến 12:12 |
| B | e004 | 12:06 | 300 | Đến sau 12:12, còn trong độ trễ được giữ |
| C | e005 | 12:31 | 500 | Đẩy tiến độ đủ để đóng hai cửa sổ đầu |
| D | e006 | 12:08 | 700 | Chỉ đến sau khi đã xác nhận cửa sổ đầu đóng |
| E | e007 | 12:55 | 800 | Đẩy tiến độ để đóng cửa sổ chứa e005 |

Các kỳ vọng trong thí nghiệm Append:

| Sau bước | Kỳ vọng cần kiểm tra |
|---|---|
| A | Max event time 12:12; cửa sổ đầu chưa đủ điều kiện đóng |
| B | Cửa sổ đầu có count 3, total 600 trong trạng thái đang giữ |
| C, sau cập nhật watermark | Phát [12:00,12:10): 3 dòng, 600; [12:10,12:20): 1 dòng, 400 |
| D | Không sửa lại cửa sổ đầu đã đóng |
| E, sau cập nhật watermark | Phát thêm [12:30,12:40): 1 dòng, 500 |
| Hết E | [12:50,13:00) chứa 800 vẫn chưa đóng |

Không có sự kiện ở [12:20,12:30), nên không mặc định có dòng tổng 0 cho cửa sổ đó.

Tổng nguồn là `100 + 200 + 400 + 300 + 500 + 700 + 800 = 3.000`. Sau thí nghiệm, ba nhóm cần phân biệt:

- Các sự kiện đã thuộc cửa sổ đóng: 5 dòng, 1.500 cent.
- e006 đến khi cửa sổ đích đã đóng: 1 dòng, 700 cent.
- e007 còn trong cửa sổ chưa đóng: 1 dòng, 800 cent.

Không thể đối chiếu “tổng Parquet phải bằng 3.000” nếu sink chỉ chứa các cửa sổ đã đóng của chính sách này.

## 9. Tạo phiên lab và vùng lưu trữ riêng

Mã dưới đây chỉ dành cho phiên local. Tạo thư mục gốc **mới, chưa tồn tại** cho một lần lab độc lập. Nếu môi trường đã có `spark`, dùng phiên được cung cấp và chỉ thay cấu hình trong phạm vi bạn kiểm soát.

```python
from pathlib import Path
from datetime import datetime, timezone
import json

from pyspark.sql import SparkSession, functions as F
from pyspark.sql.types import (
    StructType, StructField, StringType, LongType
)

spark = (
    SparkSession.builder
    .master("local[4]")  # Chỉ cho lab trên một máy.
    .appName("event-time-window-watermark")
    .config("spark.sql.session.timeZone", "UTC")
    .config("spark.sql.shuffle.partitions", "4")
    .config("spark.sql.ansi.enabled", "false")
    .getOrCreate()
)

lab_root = Path("./event_time_lab_run_01").resolve()
lab_root.mkdir(parents=True, exist_ok=False)

input_dir = lab_root / "input"
staging_dir = lab_root / "staging"
output_dir = lab_root / "closed_windows_parquet"
checkpoint_dir = lab_root / "checkpoints" / "window_10m_v1"

input_dir.mkdir()
staging_dir.mkdir()
checkpoint_dir.parent.mkdir()

input_uri = input_dir.as_uri()
output_uri = output_dir.as_uri()
checkpoint_uri = checkpoint_dir.as_uri()
```

Đặt UTC làm rõ cách parse và hiển thị thời gian của fixture. ANSI được tắt trong lab để bước parse kiểu dùng dưới đây có thể kiểm tra giá trị null khi timestamp không hợp lệ. Không coi đây là chính sách parser bắt buộc cho mọi pipeline.

Không đặt output hoặc checkpoint dưới thư mục input. Không xóa checkpoint để “làm mới kết quả” sau một đợt.

Trong cụm nhiều máy, đường dẫn cần là URI lưu trữ dùng chung mà các thành phần truy cập được. `Path.as_uri()` ở đây chỉ diễn tả đường dẫn local, không biến ổ cứng driver thành storage phân tán.

Tạo các đợt dữ liệu:

```python
def event(event_id, minute, amount_cents):
    return {
        "event_id": event_id,
        "store_id": "s1",
        "event_ts": f"2025-01-01T12:{minute:02d}:00Z",
        "amount_cents": amount_cents
    }

phases = {
    "A": [
        event("e001", 1, 100),
        event("e002", 4, 200),
        event("e003", 12, 400)
    ],
    "B": [event("e004", 6, 300)],
    "C": [event("e005", 31, 500)],
    "D": [event("e006", 8, 700)],
    "E": [event("e007", 55, 800)]
}

def publish_phase(phase_name):
    name = f"phase_{phase_name}.json"
    destination = input_dir / name
    staging_file = staging_dir / (name + ".pending")

    if destination.exists() or staging_file.exists():
        raise FileExistsError(name)

    text = "".join(
        json.dumps(row, ensure_ascii=False) + "\n"
        for row in phases[phase_name]
    )
    staging_file.write_text(text, encoding="utf-8")
    staging_file.rename(destination)
```

Hàm ghi tệp hoàn chỉnh ở staging rồi chuyển vào input trên cùng filesystem local. Không ghi dần hoặc sửa tệp đã công bố. Với object storage, dùng cơ chế công bố phù hợp của hệ thống, không giả định rename có cùng tính chất như local.

**Chưa gọi publish cho cả năm đợt cùng lúc.** Nếu tất cả đã ở source trước khi query chạy, thứ tự xử lý và ranh giới batch có thể khác thí nghiệm cần kiểm tra.

## 10. Parse, kiểm tra thời gian rồi đặt watermark

```python
input_schema = StructType([
    StructField("event_id", StringType(), True),
    StructField("store_id", StringType(), True),
    StructField("event_ts", StringType(), True),
    StructField("amount_cents", LongType(), True)
])

def normalize_events(df):
    parsed = df.withColumn(
        "event_time",
        F.to_timestamp("event_ts", "yyyy-MM-dd'T'HH:mm:ssX")
    )

    return (
        parsed
        .filter(
            F.col("event_id").isNotNull()
            & F.col("store_id").isNotNull()
            & F.col("event_time").isNotNull()
            & F.col("amount_cents").isNotNull()
            & (F.col("amount_cents") > 0)
        )
        .select(
            "event_id", "store_id", "event_time", "amount_cents"
        )
    )

def read_events_stream():
    raw = (
        spark.readStream
        .schema(input_schema)
        .option("mode", "FAILFAST")
        .option("maxFilesPerTrigger", 1)
        .json(input_uri)
    )
    return normalize_events(raw)

events_ts = read_events_stream()
assert events_ts.isStreaming

watermarked = events_ts.withWatermark(
    "event_time", "10 minutes"
)

window_totals = (
    watermarked
    .groupBy(
        F.window("event_time", "10 minutes"),
        "store_id"
    )
    .agg(
        F.count("*").alias("event_count"),
        F.sum("amount_cents").alias("total_cents")
    )
)

closed_window_output = window_totals.select(
    "store_id",
    F.col("window.start").alias("window_start"),
    F.col("window.end").alias("window_end"),
    "event_count",
    "total_cents"
)
```

Vị trí `withWatermark` trước aggregate và cột `event_time` dùng nhất quán là phần cốt lõi. Không đặt watermark lên `ingestion_time` trong khi group theo window của `event_time` rồi kỳ vọng cùng hành vi.

`maxFilesPerTrigger=1` chỉ giới hạn số tệp được lấy vào một trigger của nguồn file. Nó không sắp xếp event time trong tệp và không bảo đảm mỗi tệp chỉ có một task.

Mọi fixture của bài đều qua bước kiểm tra dữ liệu. Trong luồng thật, nên lưu hoặc đếm dữ liệu không hợp lệ theo hợp đồng; filter null không phải một hệ thống cách ly đã hoàn thiện.

Không dùng `events_ts.collect()`, `show()` hoặc batch writer để chạy luồng. Dùng `writeStream`; đọc snapshot đích sau các bước hoàn thành để đối chiếu.

## 11. Khởi chạy từng đợt bằng AvailableNow

AvailableNow cho phép xử lý phần dữ liệu sẵn có rồi tự kết thúc, có thể qua nhiều micro-batch. Xem [API trigger](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.DataStreamWriter.trigger.html).

Trong Spark 3.5.10, AvailableNow có bước không có dữ liệu mới khi cần áp dụng tiến độ watermark của batch cuối trước lúc kết thúc. Đây là lý do chọn nó cho thí nghiệm; không dùng một lệnh sleep để giả định state đã được dọn.

```python
def start_phase_query():
    source = read_events_stream()

    totals = (
        source
        .withWatermark("event_time", "10 minutes")
        .groupBy(
            F.window("event_time", "10 minutes"),
            "store_id"
        )
        .agg(
            F.count("*").alias("event_count"),
            F.sum("amount_cents").alias("total_cents")
        )
        .select(
            "store_id",
            F.col("window.start").alias("window_start"),
            F.col("window.end").alias("window_end"),
            "event_count",
            "total_cents"
        )
    )

    return (
        totals.writeStream
        .format("parquet")
        .outputMode("append")
        .option("path", output_uri)
        .option("checkpointLocation", checkpoint_uri)
        .queryName("window_10m_v1")
        .trigger(availableNow=True)
        .start()
    )

def finish_phase(query, timeout_seconds=60):
    try:
        done = query.awaitTermination(timeout_seconds)
        if not done:
            raise TimeoutError(
                "Query chưa kết thúc; kiểm tra progress và log"
            )
    finally:
        if query.isActive:
            query.stop()

    failure = query.exception()
    if failure is not None:
        raise RuntimeError(str(failure))

    return list(query.recentProgress)
```

Hàm có timeout cho fixture nhỏ và dừng đúng query của nó nếu chưa hoàn thành. Nó không báo thành công khi bị timeout.

Mỗi đợt tiếp tục cùng logic, nguồn, output và checkpoint. Chỉ start đợt mới khi query trước đã kết thúc. Không có hai query đồng thời dùng checkpoint này.

Không đổi `spark.sql.shuffle.partitions`, schema state, khóa nhóm, độ dài window hoặc chính sách watermark giữa các bước lab. Nếu muốn một thiết kế khác, tạo lab độc lập với checkpoint và đầu ra riêng.

## 12. Quan sát watermark trước khi đi tiếp

Bản ghi progress có thể thể hiện watermark khác với max event time đang được quan sát trong cùng batch. Hàm dưới đây lấy các watermark đã được báo cáo trong lịch sử gần của **đợt vừa chạy**, không đoán từ thời gian đồng hồ.

```python
def parse_progress_time(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))

def observed_watermarks(progress_rows):
    values = []
    for progress in progress_rows:
        value = progress.get("eventTime", {}).get("watermark")
        if value is not None:
            values.append(parse_progress_time(value))
    return values

def require_watermark_at_least(progress_rows, iso_time):
    expected = parse_progress_time(iso_time)
    values = observed_watermarks(progress_rows)
    if not values or max(values) < expected:
        raise RuntimeError(
            "Chưa quan sát watermark đủ xa; "
            "không công bố đợt kế tiếp. Xem progress và cấu hình."
        )

def print_time_progress(progress_rows):
    for progress in progress_rows:
        print({
            "batch_id": progress.get("batchId"),
            "input_rows": progress.get("numInputRows"),
            "event_time": progress.get("eventTime"),
            "state": progress.get("stateOperators", [])
        })
```

Trong lab chỉ có vài batch nên `recentProgress` thuận tiện. Trong vận hành dài hạn, lưu metric vào hệ thống quan sát thích hợp; lịch sử gần của query không phải sổ kiểm toán vĩnh viễn.

Không assertion một batch id cụ thể hoặc số no-data batch cố định. Phải kiểm tra điều kiện có ý nghĩa với thí nghiệm: watermark đủ xa và kết quả cửa sổ đã đóng có mặt.

## 13. Đợt A và B: dữ liệu đến muộn còn được cộng

Chạy từng đợt, giữ nguyên checkpoint:

```python
phase_progress = {}

publish_phase("A")
query_a = start_phase_query()
phase_progress["A"] = finish_phase(query_a)
print_time_progress(phase_progress["A"])

publish_phase("B")
query_b = start_phase_query()
phase_progress["B"] = finish_phase(query_b)
print_time_progress(phase_progress["B"])
```

Sau A, max event time của dữ liệu là 12:12 và mốc ứng viên là 12:02. Cửa sổ đầu kết thúc 12:10, nên chưa được xem là hoàn tất theo mốc đó.

e004 đến ở đợt B với event time 12:06. Nó trễ 6 phút so với max 12:12 đã thấy, nhỏ hơn delay 10 phút, và cửa sổ đầu vẫn mở. Kết quả logic của cửa sổ đầu trở thành:

```text
event_count = 3
total_cents = 100 + 200 + 300 = 600
```

Con số này được suy ra từ fixture và sẽ kiểm tra qua đầu ra khi cửa sổ đóng. Progress không tự cung cấp toàn bộ giá trị state theo từng business key để bạn xem như một bảng kết quả.

Trong Append mode, chưa thấy dòng cửa sổ đầu ở sink sau A/B không phải lỗi. Đầu ra được trì hoãn vì kết quả còn được phép thay đổi khi dữ liệu đến muộn.

Không cố đọc Parquet trước khi có kết quả và coi lỗi không suy ra schema là lỗi xử lý sự kiện. Ở giai đoạn chưa có dòng output, có thể chưa có tệp dữ liệu để đọc thành một snapshot.

## 14. Đợt C: tiến độ mới làm cửa sổ cũ hoàn tất

```python
publish_phase("C")
query_c = start_phase_query()
phase_progress["C"] = finish_phase(query_c)
print_time_progress(phase_progress["C"])

require_watermark_at_least(
    phase_progress["C"],
    "2025-01-01T12:21:00Z"
)
```

e005 có event time 12:31, nên mốc ứng viên lên 12:21. Sau khi tiến độ được áp dụng, các cửa sổ kết thúc 12:10 và 12:20 đủ điều kiện được đóng. Cửa sổ chứa e005 kết thúc 12:40 nên vẫn được giữ.

Với window aggregate của Spark 3.5.10, việc xét cửa sổ cũ gắn với thời điểm kết thúc cửa sổ. Mã nguồn cũng phân biệt bộ lọc dữ liệu muộn và việc loại state trong Append mode. Xem [WatermarkSupport và StateStoreSaveExec](https://github.com/apache/spark/blob/v3.5.10/sql/core/src/main/scala/org/apache/spark/sql/execution/streaming/statefulOperators.scala).

Đọc một báo cáo nhỏ của lab:

```python
def read_closed_report():
    snapshot = spark.read.parquet(output_uri)
    rows = (
        snapshot
        .select(
            "store_id",
            F.date_format(
                "window_start", "yyyy-MM-dd HH:mm:ss"
            ).alias("start_text"),
            F.date_format(
                "window_end", "yyyy-MM-dd HH:mm:ss"
            ).alias("end_text"),
            "event_count",
            "total_cents"
        )
        .limit(21)
        .collect()
    )

    if len(rows) > 20:
        raise ValueError("Vượt phạm vi báo cáo fixture")

    result = {}
    for row in rows:
        key = (
            row["store_id"],
            row["start_text"],
            row["end_text"]
        )
        if key in result:
            raise AssertionError(
                "Có nhiều dòng cho cùng khóa cửa sổ trong sink lab"
            )
        result[key] = (
            row["event_count"], row["total_cents"]
        )
    return result

expected_after_c = {
    (
        "s1",
        "2025-01-01 12:00:00",
        "2025-01-01 12:10:00"
    ): (3, 600),
    (
        "s1",
        "2025-01-01 12:10:00",
        "2025-01-01 12:20:00"
    ): (1, 400)
}

assert read_closed_report() == expected_after_c
```

Hàm chỉ dành cho fixture vài cửa sổ, với schema hẹp và trần 20 dòng. Trên bảng lớn, giữ đối chiếu phân tán thay vì thu mọi cửa sổ về driver.

Bước kiểm tra watermark và snapshot phải PASS trước khi công bố D. Nếu chưa thấy đủ tiến độ hoặc kết quả, dừng thí nghiệm để điều tra; đừng tiếp tục rồi vẫn gọi D là sự kiện đến sau khi đóng cửa sổ.

## 15. Đợt D: sự kiện đến sau khi cửa sổ đích đã đóng

```python
publish_phase("D")
query_d = start_phase_query()
phase_progress["D"] = finish_phase(query_d)
print_time_progress(phase_progress["D"])

assert read_closed_report() == expected_after_c
```

e006 có event time 12:08, thuộc [12:00,12:10). Nhưng trước khi công bố D, thí nghiệm đã xác nhận watermark ít nhất 12:21 và dòng kết quả của cửa sổ đó đã được phát.

Query Append này không quay lại sửa dòng 600 thành 1.300. Dữ liệu e006 vẫn ở nguồn thô để truy vết, còn phép aggregate không đưa nó vào cửa sổ đã đóng.

Điều thí nghiệm chứng minh có phạm vi rõ ràng: **một sự kiện của cửa sổ đã đóng được công bố ở một đợt sau**. Nó không chứng minh mọi sự kiện trễ hơn 10 phút trong mọi ranh giới batch đều chắc chắn bị loại.

Nếu e006 ở cùng đợt với e005 hoặc được công bố trước khi tiến độ áp dụng, tình huống có thể khác. Đó là lý do không dùng tên file hoặc timestamp để tự suy ra thứ tự batch.

Một batch không có dòng nguồn mới vẫn có thể làm công việc dọn state hoặc áp dụng watermark đã tiến. Nó không tự tạo max event time mới từ đồng hồ thực. Xem [cơ chế micro-batch và no-data batch của Spark 3.5.10](https://github.com/apache/spark/blob/v3.5.10/sql/core/src/main/scala/org/apache/spark/sql/execution/streaming/MicroBatchExecution.scala).

Nếu sản phẩm cần nhận e006 vào báo cáo cuối cùng bằng mọi giá, cần thay hợp đồng: mức trễ dài hơn, đầu ra có cơ chế điều chỉnh, hoặc một luồng backfill/reconciliation. Không ghi trực tiếp vào tệp aggregate cũ để “sửa nhanh”.

## 16. Đợt E và cửa sổ cuối chưa thể đóng

```python
publish_phase("E")
query_e = start_phase_query()
phase_progress["E"] = finish_phase(query_e)
print_time_progress(phase_progress["E"])

require_watermark_at_least(
    phase_progress["E"],
    "2025-01-01T12:45:00Z"
)

expected_after_e = dict(expected_after_c)
expected_after_e[
    (
        "s1",
        "2025-01-01 12:30:00",
        "2025-01-01 12:40:00"
    )
] = (1, 500)

assert read_closed_report() == expected_after_e
```

e007 lúc 12:55 đẩy mốc ứng viên đến 12:45. Cửa sổ [12:30,12:40) chứa e005 được phát. Cửa sổ [12:50,13:00) chứa e007 vẫn có end 13:00 lớn hơn watermark, nên chưa được phát vào sink Append.

Bảng đầu ra sau E:

| Cửa sổ | store_id | event_count | total_cents |
|---|---|---:|---:|
| [12:00,12:10) | s1 | 3 | 600 |
| [12:10,12:20) | s1 | 1 | 400 |
| [12:30,12:40) | s1 | 1 | 500 |

AvailableNow đã kết thúc nhưng không có nghĩa mọi cửa sổ được ép hoàn tất. Query đã xử lý phần dữ liệu sẵn có; những cửa sổ chưa có tiến độ đủ xa vẫn thuộc state để có thể tiếp tục.

Không thêm một giao dịch giả ở thời điểm rất xa chỉ để “flush” mọi cửa sổ trong pipeline thật. Bản ghi đó có thể làm watermark nhảy và loại các giao dịch hợp lệ đến sau. Nếu nghiệp vụ có tín hiệu hoàn tất nguồn hoặc cần báo cáo batch hữu hạn, thiết kế ranh giới kết thúc và cách công bố riêng.

Chờ thêm một giờ mà không có event time mới không thay đổi kết luận của fixture. Đây là một trong những điểm dễ nhầm nhất giữa event time và processing time.

## 17. Đối chiếu với batch trên cùng dữ liệu thô

Sau E, đọc toàn bộ bảy record nguồn bằng batch. Không đặt `withWatermark` lên batch rồi kỳ vọng nó tái tạo lịch sử đến và việc loại muộn của streaming.

```python
raw_batch = (
    spark.read
    .schema(input_schema)
    .option("mode", "FAILFAST")
    .json(input_uri)
)

events_batch = normalize_events(raw_batch)

raw_control = events_batch.agg(
    F.count("*").alias("n"),
    F.sum("amount_cents").alias("cents")
).first()

assert raw_control["n"] == 7
assert raw_control["cents"] == 3_000

all_batch_windows = (
    events_batch
    .groupBy(
        F.window("event_time", "10 minutes"),
        "store_id"
    )
    .agg(
        F.count("*").alias("event_count"),
        F.sum("amount_cents").alias("total_cents")
    )
)

all_batch_windows.orderBy("window").show(
    truncate=False
)
```

Kết quả batch kỳ vọng:

| Cửa sổ | Count | Tổng |
|---|---:|---:|
| [12:00,12:10) | 4 | 1.300 |
| [12:10,12:20) | 1 | 400 |
| [12:30,12:40) | 1 | 500 |
| [12:50,13:00) | 1 | 800 |

Batch không có chính sách loại e006 do đến sau đóng state. Nó cũng trả cả cửa sổ cuối vì đây là aggregate trên một tập hữu hạn.

Với fixture, có thể đối chiếu phép chia nhóm:

```text
Tổng nguồn:                     3.000
  = đã phát theo cửa sổ đóng:   1.500
  + đến sau khi cửa sổ đóng:      700
  + còn ở cửa sổ đang mở:         800

Số record nguồn:                    7
  = record trong kết quả đóng:      5
  + record quá muộn của lab:        1
  + record trong cửa sổ đang mở:    1
```

Đây là phân loại bằng dữ kiện fixture, không phải công thức cộng mọi metric state của Spark. `event_count` trong aggregate đếm sự kiện; số dòng trong sink đếm **nhóm cửa sổ**. Sink có 3 dòng không có nghĩa chỉ xử lý 3 sự kiện.

Nếu muốn kiểm chứng streaming qua batch cho một phạm vi dữ liệu thực, cần xác định đúng chính sách nhận dữ liệu, cutoff, tập sự kiện đã được tính và trạng thái hoàn tất. Không coi tổng batch toàn nguồn khác tổng streaming là bằng chứng duy nhất của lỗi engine.

## 18. Đọc metric state và watermark mà không đếm nhầm

`recentProgress` cung cấp các tiến độ gần đây của query, không phải toàn bộ lịch sử vô hạn. Xem [API StreamingQuery.recentProgress](https://spark.apache.org/docs/3.5.10/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.StreamingQuery.recentProgress.html).

Có thể trích metric state cho thí nghiệm:

```python
for phase_name, progress_rows in phase_progress.items():
    for progress in progress_rows:
        for state in progress.get("stateOperators", []):
            print({
                "phase": phase_name,
                "batch_id": progress.get("batchId"),
                "watermark": progress.get(
                    "eventTime", {}
                ).get("watermark"),
                "state_rows": state.get("numRowsTotal"),
                "updated": state.get("numRowsUpdated"),
                "removed": state.get("numRowsRemoved"),
                "dropped_by_watermark": state.get(
                    "numRowsDroppedByWatermark"
                ),
                "memory_bytes": state.get("memoryUsedBytes")
            })
```

| Chỉ số | Cách diễn giải phù hợp |
|---|---|
| `numInputRows` | Dòng từ source trong tiến độ đang xét |
| `eventTime.max` | Thời gian lớn nhất được báo cáo cho phần xử lý tương ứng |
| `eventTime.watermark` | Watermark được báo cáo ở tiến độ đó |
| `numRowsTotal` của state | Số dòng trạng thái tại thời điểm báo cáo |
| `numRowsUpdated` | Cập nhật của toán tử state trong batch, không mặc định số sự kiện nguồn |
| `numRowsRemoved` | Trạng thái đã loại, không phải bản ghi bị mất |
| `numRowsDroppedByWatermark` | Số dòng bị toán tử loại theo watermark ở vị trí đo |
| `memoryUsedBytes` | Chỉ số bộ nhớ state được provider/toán tử báo cáo |

Không mặc định `numRowsDroppedByWatermark = số event_id bị loại` trong mọi query. Partial aggregate, sliding expansion hoặc chuỗi toán tử có thể làm đơn vị dòng ở vị trí đo khác với record nguồn. Trong lab D chỉ có một sự kiện ở một tumbling window nên dễ liên hệ, nhưng không cần assertion metric phải bằng một số cố định để chứng minh đầu ra.

Một state row có thể chứa một tổng hợp của nhiều sự kiện. Ngược lại, sliding window có thể tạo nhiều state key cho một sự kiện. Khi vận hành, gắn metric với operator id/tên và kế hoạch của đúng query.

Chỉ nhìn `lastProgress` sau đợt E có thể không thấy dấu vết loại e006 ở D. Cần lưu progress liên quan theo thời gian và có nguồn thô hoặc sổ đối chiếu nghiệp vụ thích hợp.

## 19. Chọn delay theo hợp đồng dữ liệu và chi phí state

Delay lớn hơn có thể giữ thêm cơ hội nhận dữ liệu muộn, nhưng cũng giữ state lâu hơn và làm kết quả Append hoàn tất chậm hơn theo tiến độ event time.

Không chọn delay chỉ vì “hệ thống thường xử lý trong 5 giây”. Độ trễ vận chuyển dữ liệu và độ trễ xử lý là hai phần khác nhau.

Các dữ kiện nên thu thập:

| Dữ kiện | Cách dùng |
|---|---|
| Phân bố khoảng cách giữa event time và lúc nguồn công bố | Hiểu độ trễ đến dữ liệu |
| Mức đảo thứ tự giữa các partition/nguồn | Hiểu sự chênh lệch tiến độ |
| Tỷ lệ timestamp sai hoặc lệch tương lai | Tránh watermark bị đẩy bởi lỗi |
| Số khóa và số cửa sổ đang mở | Ước lượng state |
| Yêu cầu báo cáo sơ bộ/chốt | Chọn mode và chiến lược công bố |
| Khả năng backfill | Quyết định xử lý dữ liệu quá muộn |

Ví dụ chính sách tự tạo:

```text
Sản phẩm:
  Báo cáo cửa sổ 10 phút theo cửa hàng.

Mục tiêu:
  Nhận dữ liệu đảo thứ tự trong phạm vi 10 phút event time.

Kết quả:
  Bản chốt streaming theo watermark.
  Dữ liệu tới sau chính sách được lưu nguồn thô
  và xem xét trong luồng đối soát riêng.

Theo dõi:
  Phân bố thời gian đến, timestamp không hợp lệ,
  watermark, state, cửa sổ chốt và điều chỉnh đối soát.
```

Đây là lựa chọn nghiệp vụ minh họa, không phải ngưỡng chuẩn cho giao dịch thật. Nếu dùng cho tài chính hoặc một sản phẩm cần tính đủ lịch sử, phải có hợp đồng đối soát và công bố phù hợp với yêu cầu của tổ chức.

Không lấy p99 độ trễ rồi tuyên bố 100% dữ liệu được bảo toàn. Một phân vị mô tả phân bố đã quan sát, không phải giới hạn tuyệt đối của tương lai.

### Ước lượng state từ khóa và cửa sổ còn mở

Một mô hình để định cỡ:

```text
số nhóm state
≈ số business key hoạt động
  × số cửa sổ còn cần giữ mỗi key

byte state
≈ số nhóm state
  × kích thước khóa và giá trị aggregate
  + chi phí provider và quản lý
```

Đây là ước lượng, không phải công thức RAM chính xác. Sliding window có thể tăng số nhóm vì một sự kiện đóng góp vào nhiều cửa sổ. Session có độ dài động và có thể hợp nhất, nên không dùng cùng một số cửa sổ cố định cho mọi key.

Ví dụ giả lập: một triệu business key, trung bình sáu cửa sổ còn mở mỗi key tạo cỡ sáu triệu nhóm state. Dù mỗi nhóm chỉ giữ count và sum, chi phí khóa, cấu trúc lưu trữ và checkpoint vẫn cần đo.

Watermark giúp tạo điều kiện loại state theo thời gian. Nó không giới hạn tổng số business key có thể xuất hiện trong phần thời gian còn hoạt động, cũng không làm một giá trị `collect_list` khổng lồ trở thành nhỏ.

## 20. Timestamp sai có thể đẩy watermark quá xa

Giả sử nguồn đang ở khoảng 12:00–12:30 nhưng một record lỗi mang năm 2099. Nếu record đó đi vào nhánh theo dõi event time, nó có thể ảnh hưởng tiến độ và làm các cửa sổ hợp lệ cũ bị xem là quá hạn.

Nguyên nhân thường cần kiểm tra:

- Dùng epoch millisecond như second hoặc ngược lại.
- Timestamp không có offset nhưng được hiểu sai múi giờ.
- Thiết bị dùng đồng hồ không được đồng bộ.
- Lấy nhầm ngày xử lý làm ngày sự kiện.
- Parser hoặc mapping đổi sai trường.
- Một job backfill trộn phạm vi tương lai không mong đợi vào nguồn.

Lớp kiểm tra trước watermark nên có chính sách timestamp hợp lệ theo nguồn. Có thể đối chiếu với thời điểm thu nhận đáng tin cậy do nền tảng lưu, cùng mức lệch cho phép được quy định.

Không đưa quy tắc “event time phải gần thời gian máy chạy” vào mọi nguồn, vì backfill dữ liệu lịch sử có thể hoàn toàn hợp lệ. Cần phân biệt luồng trực tiếp, replay và backfill.

Watermark đã tiến không tự lùi vì một record cũ hơn đến sau. Sửa nguồn không đồng nghĩa mọi state đã loại được phục hồi trong cùng tiến độ cũ. Khi sự cố đã tác động kết quả, cần xác định phạm vi ảnh hưởng và kế hoạch tái xử lý từ nguồn bền vững.

Với fixture, tất cả sự kiện ở một ngày UTC cố định và được công bố theo thứ tự đợt. Không dùng đồng hồ hiện tại để loại chúng chỉ vì ngày sự kiện khác ngày thực hành.

## 21. Múi giờ và cửa sổ độ dài cố định

Trong lab, chuỗi `...Z` chỉ UTC và phiên Spark hiển thị UTC. Điều này tránh việc 12:10 bị hiểu thành giờ địa phương ở một môi trường khác.

Với nguồn thật:

1. Xác định timestamp nguồn biểu diễn thời điểm tuyệt đối hay giờ địa phương chưa có múi giờ.
2. Parse theo định dạng và offset thực tế.
3. Chọn chuẩn lưu trữ và chuẩn hiển thị rõ ràng.
4. Chỉ biến đổi sang ngày kinh doanh địa phương khi hợp đồng yêu cầu.

Cửa sổ `1 day` của `functions.window` là khoảng thời lượng cố định, không tự là “ngày kinh doanh theo mọi múi giờ”. Đối với vùng có đổi giờ mùa hè hoặc ngày bắt đầu theo ca, cần đánh giá quy tắc lịch riêng.

Tham số `startTime` của `window` là độ lệch căn cửa sổ. Ví dụ cửa sổ 1 giờ lệch 15 phút tạo các mốc như 12:15–13:15 trong hệ quy chiếu thời gian tương ứng:

```python
# Minh họa biểu thức, không thay cửa sổ của query lab đang có checkpoint.
offset_window = F.window(
    "event_time",
    "1 hour",
    startTime="15 minutes"
)
```

Không sửa offset trong cùng checkpoint rồi mặc định kết quả lịch sử giữ cùng khóa cửa sổ. Ranh giới thay đổi là thay đổi ý nghĩa nhóm.

Với sự kiện ở đúng ranh giới, luôn kiểm tra nguyên tắc [start, end). Một sự kiện tại 12:10 không thuộc [12:00,12:10) dù có thể đến sau khi cửa sổ trước đã đóng.

## 22. Kết quả sơ bộ, bản chốt và điều chỉnh là các sản phẩm khác nhau

Trong nhiều hệ thống, người dùng muốn vừa xem số liệu gần thời gian thực vừa có báo cáo cuối cùng đủ chính xác.

| Sản phẩm | Ví dụ | Điều cần làm rõ |
|---|---|---|
| Sơ bộ | Tổng đang thay đổi theo cửa sổ | Có thể được cập nhật thêm khi dữ liệu tới |
| Chốt theo watermark | Tổng được phát Append sau khi cửa sổ đóng | Đã chốt theo chính sách trễ, không phải biết mọi tương lai |
| Đối soát lịch sử | Tính lại từ nguồn thô theo phạm vi xác định | Có thể chứa điều chỉnh do sự kiện quá muộn |

Nếu dùng Update mode để xuất tổng đang chạy, một dòng `total_cents=300` thường biểu diễn **giá trị aggregate hiện tại của khóa**, không mặc định là khoản cộng thêm 300.

Ví dụ độc lập:

```text
Lần cập nhật 1: window X, total = 100
Lần cập nhật 2: window X, total = 300

Nếu sink cộng 100 + 300:
  báo sai thành 400.

Nếu hợp đồng là giá trị hiện tại:
  phải phản ánh total mới là 300 theo khóa X.
```

Cần thiết kế sink upsert hoặc phiên bản hóa theo khóa như `(store_id, window_start, window_end)`, cùng quy tắc retry và tính xác định. Không ghi mọi dòng Update bằng append vào bảng phục vụ rồi cộng tất cả như delta nếu không có hợp đồng delta.

Parquet Append của lab chỉ nhận kết quả đóng nên không cần mô phỏng upsert. Nếu yêu cầu có điều chỉnh sau đóng, chọn mô hình bảng/transaction phù hợp; không tự sửa trực tiếp một tệp Parquet đã được query commit.

Một bản chốt theo watermark là một thỏa thuận về thời gian nhận dữ liệu. Nó không thay thế sổ sự kiện thô và quy trình đối soát nếu nghiệp vụ yêu cầu nhận các điều chỉnh muộn hơn.

## 23. Checkpoint, thay đổi thiết kế và tái xử lý

State tổng hợp có schema và cách phân vùng gắn với query. Trong lab, mọi đợt dùng cùng watermark 10 phút, window 10 phút, store_id và kiểu aggregate.

Không thay các thành phần sau một cách tùy ý trong query đang tiếp tục:

- Cột event time hoặc quy tắc parse làm thay đổi ý nghĩa thời gian.
- Khóa nhóm, loại window, độ dài hoặc bước trượt.
- Schema và loại trạng thái aggregate.
- Số shuffle partition hoặc provider state có ảnh hưởng tương thích.
- Nguồn, sink hoặc cơ chế công bố.

Thay đổi được hỗ trợ đến mức nào phụ thuộc Spark và thiết kế query; cần đánh giá compatibility trước migration. Bài không yêu cầu chỉnh hoặc xóa nội dung checkpoint.

Nếu tăng delay sau khi e006 đã bị loại, state cửa sổ đầu không tự trở lại và e006 không tự được đọc lại từ nguồn cũ. Cần một kế hoạch backfill, không chỉ sửa chuỗi `"10 minutes"`.

Một kế hoạch tái xử lý cần xác định:

| Thành phần | Quyết định |
|---|---|
| Phạm vi | Khoảng event time, nguồn và snapshot nào? |
| Quy tắc | Dùng logic/phiên bản và chính sách nhận muộn nào? |
| Đích | Tạo phiên bản mới, thay phân vùng hay upsert có kiểm soát? |
| Chống trùng | Phân biệt nguồn đọc lại với sự kiện mới như thế nào? |
| Công bố | Người đọc dùng kết quả nào và từ thời điểm nào? |
| Đối chiếu | Count, tổng, khóa và chênh lệch nghiệp vụ ra sao? |

Không append toàn bộ kết quả batch tính lại vào cùng bảng aggregate cũ rồi giữ cả hai như những dòng không trùng. Điều đó có thể nhân đôi cửa sổ và tổng.

Nếu dùng nhiều nguồn trong một query, mỗi nhánh có thể tiến khác nhau và có chính sách watermark tổng hợp riêng. Không ngoại suy công thức một nguồn của lab thành kết luận rằng mọi nhánh luôn dùng max timestamp nhanh nhất. Khi thiết kế join/union đa nguồn, cần xem chính sách và state của đúng toán tử.

## 24. Chẩn đoán các tình huống thường gặp

| Hiện tượng | Giả thuyết cần kiểm tra | Hướng điều tra |
|---|---|---|
| Source đã đọc nhưng chưa có aggregate ở sink Append | Cửa sổ chưa đóng | Window end và watermark, không chỉ numInputRows |
| Chờ lâu nhưng watermark không tăng | Không có event time mới hoặc nhánh chậm | Max event time, source và chính sách đa nguồn |
| Nhiều sự kiện bị bỏ sau một timestamp xa tương lai | Dữ liệu thời gian sai đẩy tiến độ | Kiểm tra raw timestamp và parse trước watermark |
| State tăng dù có withWatermark | Sai vị trí/cột, Complete mode hoặc số khóa tăng | Kế hoạch, output mode và cardinality |
| Tổng sliding lớn hơn tổng nguồn | Một sự kiện thuộc nhiều cửa sổ | Kiểm tra grain của phép đối chiếu |
| Batch và streaming khác nhau | Dữ liệu quá muộn, cửa sổ mở, trùng hoặc logic khác | Tách tập được tính theo chính sách |
| e006 vẫn được tính trong một thí nghiệm khác | Thứ tự đợt hoặc watermark chưa qua cửa sổ | Xem progress và thời điểm công bố, không chỉ event time |
| Tổng tăng hai lần khi dùng Update | Sink coi snapshot aggregate là delta | Thiết kế khóa và upsert |
| Không có dòng cho một khoảng thời gian rỗng | Window chỉ được tạo từ sự kiện | Cần lịch và quy tắc điền 0 riêng |
| Query lỗi sau đổi khóa/cửa sổ | State/checkpoint không tương thích | Đánh giá migration và nguồn replay |

Một query có thể vừa có dữ liệu không hợp lệ vừa có dữ liệu hợp lệ nhưng quá muộn. Số dòng parser loại, số dòng filter nghiệp vụ loại và số dòng watermark loại không phải một nhóm duy nhất.

Không cố suy ra event_id cụ thể từ metric aggregate nếu toán tử không lưu thông tin đó. Để điều tra dữ liệu bị bỏ, cần nguồn thô, metadata đến và phạm vi tiến độ đủ chi tiết.

Không lấy trạng thái active của query làm chỉ số độ đúng. Query vẫn chạy có thể tạo kết quả trễ, giữ quá nhiều state hoặc phát số sơ bộ khác kỳ vọng người dùng.

## 25. Bài tập

Làm phần đề trước rồi xem phần tự đối chiếu.

### Bài 1 — Ranh giới tumbling window

Dùng cửa sổ 10 phút căn như lab. Xác định cửa sổ của các sự kiện lúc:

- 12:09:59.
- 12:10:00.
- 12:19:59.
- 12:20:00.

Có được dùng cả hai đầu bao hàm khi tự mô tả cửa sổ không?

### Bài 2 — Mốc watermark

Max event time đã quan sát là 14:37, delay 15 phút.

- Mốc watermark ứng viên là bao nhiêu?
- Có thể khẳng định watermark của batch đang chạy đã bằng mốc đó ngay không?
- Nếu không có sự kiện mới trong 30 phút thật, mốc có tự tăng 30 phút không?

### Bài 3 — Đến muộn trong fixture

Trong thí nghiệm của bài:

- e004 có event time nhỏ hơn e003 nhưng vì sao vẫn được cộng?
- Cửa sổ đầu có count và tổng bao nhiêu trước D?
- Sau khi D đến đúng trình tự đã kiểm tra, vì sao không sửa tổng thành 1.300?

### Bài 4 — Kết quả Append cuối thí nghiệm

Sau E, source có 7 dòng và tổng 3.000 cent.

- Sink Append có bao nhiêu dòng aggregate?
- Tổng `event_count` và `total_cents` trong sink là bao nhiêu?
- Hai khoản nào giải thích phần chênh so với nguồn?
- AvailableNow kết thúc có làm cửa sổ chứa e007 tự chốt không?

### Bài 5 — Sliding window

Một sự kiện lúc 12:07 có amount 100. Dùng window 10 phút, slide 5 phút.

- Nó thuộc những cửa sổ nào quanh thời điểm này?
- Nếu cộng tổng tiền của cả hai cửa sổ, thu được bao nhiêu?
- Kết quả đó có phải engine đếm trùng sai không?

### Bài 6 — Sai cột và sai vị trí watermark

Đánh giá các ý tưởng:

```python
# Chỉ đọc để phân tích, không chạy như query đã hoàn thiện:
# a = df.withWatermark("ingest_time", "10 minutes") \
#       .groupBy(F.window("event_time", "10 minutes")).count()
#
# b = df.groupBy(F.window("event_time", "10 minutes")).count()
#     # Sau đó mới cố thêm watermark vào kết quả.
```

Vì sao hai cách này không diễn đạt đúng watermark event time cho aggregate của bài? Cách đặt đúng là gì?

### Bài 7 — Timestamp lỗi và state

Nguồn thường ở năm 2025 nhưng một record sai mang timestamp năm 2099.

- Vì sao record này đáng lo trước bước watermark?
- Đổi nó về timestamp đúng sau khi query đã tiến có tự khôi phục mọi cửa sổ bị ảnh hưởng không?
- Cần giữ dữ liệu và thông tin gì để sửa sản phẩm?

### Bài 8 — Update và sink

Một khóa cửa sổ được phát total 500, rồi total 800 trong Update mode.

- Nếu sink cộng cả hai dòng thành 1.300, điều gì sai?
- Nếu hợp đồng là giá trị hiện tại, số nào cần hiển thị?
- Sink cần nhận diện khóa bằng những trường nào trong bài?

### Bài 9 — Chọn chính sách

Một nguồn có 99% sự kiện đến trong 3 phút nhưng thỉnh thoảng mất mạng 6 giờ. Báo cáo sơ bộ cần nhanh, còn báo cáo đối soát cần tính đủ dữ liệu.

- Chọn delay 3 phút có bảo đảm nhận 100% nguồn không?
- Có nhất thiết giữ toàn bộ state streaming 6 giờ cho mọi nhu cầu không?
- Đề xuất cách tách sản phẩm mà vẫn truy vết được điều chỉnh.

## 26. Tự đối chiếu

**Bài 1.** Lần lượt là [12:00,12:10), [12:10,12:20), [12:10,12:20), [12:20,12:30). Đầu trái bao hàm, đầu phải loại trừ; không dùng hai đầu cùng bao hàm nếu muốn cùng ngữ nghĩa.

**Bài 2.** Mốc ứng viên là 14:22. Cần xem progress và cách watermark được áp dụng qua batch, không khẳng định lập tức. Không có event time mới thì chờ đồng hồ thực không tự đẩy max event time lên.

**Bài 3.** e004 chỉ trễ 6 phút so với 12:12 và cửa sổ vẫn được giữ. Cửa sổ đầu có 3 sự kiện, tổng 600. D được công bố sau khi xác nhận watermark ít nhất 12:21 cùng kết quả đóng; query không cập nhật lại cửa sổ đã phát và loại state.

**Bài 4.** Sink có 3 dòng aggregate, tổng event_count bằng 5 và tổng tiền 1.500. Chênh gồm e006 quá muộn của thí nghiệm, 700, và e007 còn trong cửa sổ mở, 800. AvailableNow xử lý phần nguồn sẵn có, không tự đẩy watermark đến vô hạn để chốt cửa sổ cuối.

**Bài 5.** Sự kiện thuộc [12:00,12:10) và [12:05,12:15). Cộng hai tổng cho đóng góp 200. Đây là ngữ nghĩa chồng lấp được yêu cầu, không phải lỗi. Grain đối chiếu phải tính đến việc một sự kiện đóng góp nhiều cửa sổ.

**Bài 6.** Watermark cần đặt trên cùng cột event time dùng trong nhóm thời gian và trước aggregate. Cách đúng trong bài là `df.withWatermark("event_time", "10 minutes").groupBy(F.window("event_time", "10 minutes"), "store_id").agg(...)`. Cần mode/sink tương thích để kết quả và vòng đời state đúng mục tiêu.

**Bài 7.** Timestamp tương lai có thể kéo tiến độ quá xa và ảnh hưởng dữ liệu hợp lệ tới sau. Sửa record sau đó không tự lùi watermark hoặc tái tạo state đã loại. Cần nguồn thô, quy tắc parse, phiên bản logic, phạm vi tiến độ và kế hoạch backfill/công bố kết quả được đối chiếu.

**Bài 8.** Hai dòng là hai giá trị aggregate hiện tại theo thời gian, không mặc định là hai delta độc lập. Giá trị mới cần là 800. Khóa nhận diện gồm store_id, window_start và window_end, cùng cơ chế idempotency/phiên bản phù hợp với sink.

**Bài 9.** Không, một phân vị 99% không phải giới hạn 100%. Có thể tách báo cáo sơ bộ hoặc chốt theo chính sách streaming khỏi đối soát lịch sử dựa trên nguồn bền vững. Việc giữ state 6 giờ hay dùng cơ chế điều chỉnh phụ thuộc hợp đồng, chi phí và khả năng đích; phải ghi rõ điều kiện nhận muộn và truy vết phiên bản kết quả.

## 27. Tiêu chí hoàn thành một thiết kế cửa sổ

Một thiết kế có thể giải thích được cần làm rõ:

- Event time lấy từ trường nào, parse ra sao và kiểm tra đồng hồ sai ở đâu.
- Cửa sổ có ranh giới, độ dài, bước trượt, múi giờ và khóa nhóm nào.
- Delay watermark biểu diễn thỏa thuận dữ liệu trễ nào.
- Kết quả là sơ bộ, chốt theo chính sách hay kết quả đối soát lịch sử.
- State được giữ và dọn theo điều kiện nào; trường hợp nguồn im lặng được hiểu ra sao.
- Dữ liệu không hợp lệ, quá muộn và cửa sổ chưa đóng được phân biệt bằng bằng chứng nào.
- Thay đổi chính sách hoặc backfill dùng kế hoạch ghi đích và checkpoint nào.

Watermark giúp cân bằng dữ liệu đến muộn với việc hoàn tất kết quả và quản lý trạng thái. Giá trị của nó nằm ở một hợp đồng có thể quan sát và đối chiếu, cùng ranh giới rõ giữa sự kiện đã tính, sự kiện ngoài chính sách và kết quả vẫn đang mở.