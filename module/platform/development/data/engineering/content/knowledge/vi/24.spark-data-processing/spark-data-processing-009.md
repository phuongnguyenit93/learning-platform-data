# Tổ chức mã PySpark hoặc ứng dụng Spark có khả năng kiểm thử

Một ứng dụng Spark dễ kiểm thử cho phép trả lời riêng từng câu hỏi: quy tắc biến đổi có đúng không, dữ liệu có đạt điều kiện công bố không, adapter có đọc và ghi đúng không, và gói triển khai có chạy được trên runtime đích không. Nếu tất cả nằm trong một notebook hoặc một hàm vừa tạo SparkSession, đọc bảng, tính toán và ghi đè đầu ra, mỗi thay đổi nhỏ đều buộc người phát triển chạy cả luồng.

Trong Data Engineering, sự phân tách này giúp bảo vệ hợp đồng giữa nguồn, lớp dữ liệu đã làm sạch và mart trong kho dữ liệu hoặc lakehouse. Nó cũng tạo ranh giới rõ để bộ điều phối gọi tác vụ, thu thập thông tin vận hành và quyết định retry.

Bài dùng **PySpark 3.5.6** làm mốc API. Mọi đoạn mã, lệnh chạy và kết quả kỳ vọng bên dưới là **ví dụ giảng dạy chưa được thực thi**; đây không phải báo cáo kiểm thử đã đạt. Dữ liệu S131 được tạo riêng cho bài, không phải dữ liệu kinh doanh thực.

## 1. Mục tiêu và kiến thức cần có

Sau bài này, người học có thể:

- Tách biến đổi DataFrame khỏi đọc/ghi, cấu hình, cổng chất lượng và điểm khởi chạy.
- Truyền SparkSession từ ngoài vào thay vì tạo tài nguyên khi import.
- Viết dữ liệu mẫu có schema tường minh và kết quả kỳ vọng độc lập.
- Kiểm tra đúng giá trị, schema, số lần xuất hiện của hàng, null và số thập phân.
- Chọn mức kiểm thử phù hợp cho logic, adapter và ứng dụng đã đóng gói.
- Thiết kế đường chạy lỗi và retry mà không công bố dữ liệu chưa đạt điều kiện.

Người học cần biết DataFrame, biểu thức cột, phép lọc, groupBy và cơ chế thực thi trì hoãn của Spark. Không cần một cụm phân tán để hiểu hoặc xây dựng các ca kiểm thử nhỏ trong bài.

## 2. Tách trách nhiệm trước khi chọn framework kiểm thử

Một cách tổ chức nhỏ nhưng đủ rõ:

~~~text
orders-project/
├── pyproject.toml
├── run_orders.py
├── src/
│   └── orders_job/
│       ├── __init__.py
│       ├── contracts.py
│       ├── transforms.py
│       ├── gates.py
│       ├── adapters.py
│       ├── pipeline.py
│       └── main.py
└── tests/
    ├── conftest.py
    ├── test_transforms.py
    └── test_pipeline.py
~~~

Đây là cấu trúc gợi ý, không phải yêu cầu mỗi hàm phải có một file. Với tác vụ nhỏ, có thể gộp file nhưng vẫn giữ ranh giới trách nhiệm.

| Thành phần | Trách nhiệm | Điều nên tránh |
|---|---|---|
| contracts | Tên cột, kiểu dữ liệu và hợp đồng đầu vào | Suy schema từ vài hàng mẫu |
| transforms | Nhận DataFrame, tạo DataFrame mới | Đọc đường dẫn, ghi dữ liệu, tạo session |
| gates | Đánh giá điều kiện cần để tiếp tục | Âm thầm bỏ khóa trùng hoặc nuốt lỗi |
| adapters | Làm việc với định dạng, hệ thống lưu trữ, connector | Chôn quy tắc nghiệp vụ trong cấu hình ghi |
| pipeline | Ghép các bước và thứ tự trước/sau của tác dụng phụ | Trở thành một hàm chứa toàn bộ SQL và I/O |
| main | Nhận tham số, tạo tài nguyên do ứng dụng sở hữu, gọi pipeline | Khởi chạy công việc khi module được import |
| tests | Tạo đầu vào và đối chiếu hợp đồng | Gọi lại chính hàm cần kiểm thử để tính expected |

~~~mermaid
flowchart LR
    A[Điểm khởi chạy và cấu hình] --> B[Pipeline]
    B --> C[Adapter đọc]
    C --> D[Hợp đồng và cổng khóa]
    D --> E[Biến đổi DataFrame]
    E --> F[Cổng công bố]
    F --> G[Adapter ghi]
    T[Dữ liệu mẫu và expected độc lập] --> E
~~~

Tài liệu [Testing PySpark của Spark 3.5.6](https://spark.apache.org/docs/3.5.6/api/python/getting_started/testing_pyspark.html) minh họa việc đặt biến đổi trong hàm nhận và trả DataFrame, đồng thời dùng các tiện ích kiểm thử với pytest hoặc unittest. Cấu trúc trong bài mở rộng ý tưởng đó bằng cách tách cả cổng chất lượng và I/O.

## 3. Tình huống S131: từ đơn hàng đến mart theo ngày

Một snapshot đầu vào chứa bảy hàng, mỗi hàng dự kiến tương ứng một đơn hàng. Các số tiền dùng đơn vị giả định **training_amount_unit**, không được hiểu là doanh thu kế toán hay một loại tiền tệ.

| order_id | customer_id | order_date | status gốc | gross_amount | discount_amount |
|---|---|---|---|---:|---:|
| O1701 | C01 | 2026-11-01 | completed | 120.00 | 20.00 |
| O1702 | C02 | 2026-11-01 | CANCELLED | 80.00 | 0.00 |
| O1703 | null | 2026-11-02 | COMPLETED | 60.00 | 5.00 |
| O1704 | C04 | 2026-11-02 | OPEN | 40.00 | 0.00 |
| O1705 | C05 | 2026-11-02 | COMPLETED | 30.00 | 35.00 |
| O1706 | C06 | 2026-11-03 | COMPLETED | null | 0.00 |
| O1707 | C07 | 2026-11-03 | UNKNOWN | 50.00 | 0.00 |

Hợp đồng của bài:

1. Chuẩn hóa khoảng trắng ở hai đầu order_id; status được trim và chuyển thành chữ hoa.
2. order_id và order_date bắt buộc có giá trị; order_id sau trim không được rỗng.
3. status chỉ nhận COMPLETED, CANCELLED hoặc OPEN.
4. Hai số tiền không được null, không âm; discount_amount không vượt gross_amount.
5. customer_id được phép null. Không thay null bằng một mã khách giả.
6. Khóa order_id không rỗng phải duy nhất trong toàn snapshot sau chuẩn hóa. Trùng khóa làm thất bại batch, kể cả khi một trong hai hàng có lỗi khác.
7. Hàng hợp lệ có net_amount = gross_amount - discount_amount. Chỉ các hàng COMPLETED được đưa vào mart theo ngày.
8. Hàng không hợp lệ giữ lại một mã lý do theo thứ tự ưu tiên được viết trong hàm phân loại. Một mã đầu tiên không có nghĩa là hàng chỉ có một lỗi.
9. Cổng công bố có hai chính sách: cho phép tiếp tục với tập hợp lệ, hoặc dừng khi có bất kỳ hàng bị từ chối nào. Chính sách phải được truyền tường minh.

Bài giả định đầu vào đã là dữ liệu có kiểu, tương đương một lớp sau ingest. Lỗi phân tích chuỗi ngày, bản ghi CSV hỏng hoặc JSON sai cấu trúc thuộc hợp đồng của adapter ingest và cần những ca riêng.

Các kết quả để tự đối chiếu, được tính trực tiếp từ bảng:

- Tập hợp lệ: O1701, O1702, O1703, O1704; tổng gross = 300.00, discount = 25.00, net = 275.00.
- Tập bị từ chối: O1705 vì discount vượt gross; O1706 vì thiếu gross; O1707 vì status không hợp lệ.
- Mart: ngày 2026-11-01 có 1 đơn COMPLETED, tổng net 100.00; ngày 2026-11-02 có 1 đơn COMPLETED, tổng net 55.00. Tổng hai ngày là 155.00.

Không cộng net của CANCELLED hoặc OPEN vào mart, dù các hàng đó vẫn hợp lệ về cấu trúc và miền giá trị.

## 4. Hợp đồng schema và biến đổi không chứa I/O

### 4.1. Schema tường minh

~~~python
# src/orders_job/contracts.py
from pyspark.sql.types import (
    StructType, StructField, StringType, DateType, DecimalType,
)

RAW_SCHEMA = StructType([
    StructField("order_id", StringType(), True),
    StructField("customer_id", StringType(), True),
    StructField("order_date", DateType(), True),
    StructField("status", StringType(), True),
    StructField("gross_amount", DecimalType(12, 2), True),
    StructField("discount_amount", DecimalType(12, 2), True),
])


def require_input_schema(df):
    actual = [(f.name, f.dataType) for f in df.schema.fields]
    required = [(f.name, f.dataType) for f in RAW_SCHEMA.fields]
    if actual != required:
        raise ValueError("INVALID_INPUT_SCHEMA")
~~~

Ở đây, hợp đồng kiểm tra đúng thứ tự cột và đúng đối tượng kiểu, bao gồm precision/scale của Decimal. Nó chủ ý chưa ràng buộc metadata hoặc nullable. Tất cả field đầu vào được đặt nullable=True để biểu diễn cả dữ liệu lỗi; quy tắc “bắt buộc có giá trị” được kiểm tra trên hàng, không suy ra từ cờ schema.

Một hàng có gross_amount=None phải vào nhánh từ chối. Nếu ngay từ đầu fixture cấm null, ca này không còn kiểm tra được chính sách chất lượng dữ liệu.

### 4.2. Hàm biến đổi nhận DataFrame

~~~python
# src/orders_job/transforms.py
from pyspark.sql import functions as F

RAW_COLUMNS = [
    "order_id", "customer_id", "order_date", "status",
    "gross_amount", "discount_amount",
]


def normalize_orders(df):
    return (
        df.withColumn("order_id", F.trim(F.col("order_id")))
          .withColumn("status", F.upper(F.trim(F.col("status"))))
    )


def classify_orders(df):
    reason = (
        F.when(
            F.col("order_id").isNull() | (F.col("order_id") == ""),
            F.lit("MISSING_ORDER_ID"),
        )
        .when(F.col("order_date").isNull(), F.lit("MISSING_ORDER_DATE"))
        .when(
            F.col("status").isNull()
            | (~F.col("status").isin("COMPLETED", "CANCELLED", "OPEN")),
            F.lit("INVALID_STATUS"),
        )
        .when(F.col("gross_amount").isNull(), F.lit("MISSING_GROSS"))
        .when(F.col("discount_amount").isNull(), F.lit("MISSING_DISCOUNT"))
        .when(F.col("gross_amount") < 0, F.lit("NEGATIVE_GROSS"))
        .when(F.col("discount_amount") < 0, F.lit("NEGATIVE_DISCOUNT"))
        .when(
            F.col("discount_amount") > F.col("gross_amount"),
            F.lit("DISCOUNT_GT_GROSS"),
        )
        .otherwise(F.lit(None).cast("string"))
    )
    return df.withColumn("reject_reason", reason)


def accepted_facts(classified):
    return (
        classified.filter(F.col("reject_reason").isNull())
        .select(*RAW_COLUMNS)
        .withColumn(
            "net_amount",
            (F.col("gross_amount") - F.col("discount_amount"))
            .cast("decimal(12,2)"),
        )
    )


def rejected_orders(classified):
    return classified.filter(F.col("reject_reason").isNotNull())


def completed_daily(facts):
    return (
        facts.filter(F.col("status") == "COMPLETED")
        .groupBy("order_date")
        .agg(
            F.count(F.lit(1)).alias("order_count"),
            F.sum("net_amount").cast("decimal(18,2)").alias("completed_net"),
        )
        .select("order_date", "order_count", "completed_net")
    )
~~~

Các hàm này mô tả kế hoạch xử lý, không tự đọc bảng hoặc ghi đường dẫn. Chúng không phải hàm thuần theo nghĩa toán học tuyệt đối: việc thực thi còn phụ thuộc Spark và các cấu hình như ANSI, múi giờ. Tuy nhiên, với cùng đầu vào và cấu hình đã kiểm soát, chúng có bề mặt kiểm thử rõ ràng.

Chuỗi when kiểm tra null trước khi so sánh số. Trong Spark SQL, điều kiện chứa null có thể cho kết quả unknown; không thể tùy tiện coi phép so sánh với null giống phép so sánh với số 0. Việc lọc bằng reject_reason.isNull() cũng giúp không vô tình làm mất hàng lỗi vì một biểu thức boolean ba trạng thái.

Không thêm count(), collect(), show() hoặc ghi bảng vào các hàm trên chỉ để “xem dữ liệu”. Nếu cần thống kê vận hành, đặt action tại tầng điều phối hoặc cổng kiểm tra có tên và mục đích cụ thể.

## 5. Cổng chất lượng là nơi được phép kích hoạt action

Kiểm tra schema không cần quét dữ liệu. Kiểm tra khóa duy nhất phải quan sát các hàng và do đó cần một action.

~~~python
# src/orders_job/gates.py
from pyspark.sql import functions as F


def require_unique_order_ids(normalized):
    nonempty = normalized.filter(
        F.col("order_id").isNotNull() & (F.col("order_id") != "")
    )
    duplicates = (
        nonempty.groupBy("order_id").count()
        .filter(F.col("count") > 1)
    )
    if duplicates.limit(1).count() > 0:
        raise ValueError("DUPLICATE_ORDER_ID")


def require_no_rejected_rows(rejected):
    if rejected.limit(1).count() > 0:
        raise ValueError("REJECTED_ROWS")
~~~

limit(1) giới hạn số hàng cần trả về cho kết luận “có hay không”, nhưng không bảo đảm phép groupBy trước đó chỉ xử lý một hàng. Không dùng độ nhỏ của kết quả để suy ra toàn bộ job rẻ.

Cổng khóa phải chạy trên dữ liệu đã chuẩn hóa và trước khi tách tập hợp lệ. Nếu chỉ kiểm tra khóa trong tập hợp lệ, một khóa có hai phiên bản mà một phiên bản lỗi có thể thoát khỏi chính sách đã định.

Tránh dropDuplicates("order_id") như một cách làm cho kiểm thử “xanh”. Với hai phiên bản khác nội dung, cần một chính sách chọn bản ghi có thứ tự quyết định rõ ràng, chẳng hạn event_version rồi một khóa phân xử duy nhất. S131 chọn thất bại batch nên không cần bịa ra chính sách chọn phiên bản.

## 6. Tách adapter khỏi pipeline

### 6.1. Adapter chỉ xử lý ranh giới dữ liệu

~~~python
# src/orders_job/adapters.py
def read_orders_parquet(spark, input_path):
    return spark.read.parquet(input_path)


def publish_parquet(products, output_root):
    root = output_root.rstrip("/")
    products.facts.write.mode("errorifexists").parquet(root + "/facts")
    products.rejected.write.mode("errorifexists").parquet(root + "/rejected")
    products.daily.write.mode("errorifexists").parquet(root + "/daily")
~~~

Ví dụ ghi cả ba tập để hàng bị từ chối vẫn có đầu ra đối chiếu. errorifexists giúp ca thực hành không vô tình ghi đè đầu ra đã có. **Ba lần ghi này không tạo thành một giao dịch nguyên tử**: nếu lần thứ hai thất bại, facts có thể đã tồn tại. Vì vậy adapter này phù hợp để minh họa trong namespace thử nghiệm riêng; thiết kế công bố dùng thật được bàn ở mục 11.

Không đọc trực tiếp qua spark.read tại mọi hàm. Với adapter riêng, kiểm thử logic có thể dùng DataFrame trong bộ nhớ; kiểm thử tích hợp mới đánh giá định dạng và cách truy cập hệ thống lưu trữ.

### 6.2. Pipeline nhận session và các adapter qua tham số

~~~python
# src/orders_job/pipeline.py
from dataclasses import dataclass
from pyspark.sql import DataFrame

from .contracts import require_input_schema
from .transforms import (
    normalize_orders, classify_orders, accepted_facts,
    rejected_orders, completed_daily,
)
from .gates import require_unique_order_ids, require_no_rejected_rows
from .adapters import read_orders_parquet, publish_parquet


@dataclass(frozen=True)
class RunConfig:
    input_path: str
    output_root: str
    fail_on_reject: bool = True

    def validate(self):
        if not self.input_path.strip() or not self.output_root.strip():
            raise ValueError("EMPTY_PATH")


@dataclass(frozen=True)
class Products:
    facts: DataFrame
    rejected: DataFrame
    daily: DataFrame


def run_job(
    spark,
    config,
    *,
    read_source=read_orders_parquet,
    publish=publish_parquet,
):
    config.validate()
    raw = read_source(spark, config.input_path)
    require_input_schema(raw)

    normalized = normalize_orders(raw)
    require_unique_order_ids(normalized)

    classified = classify_orders(normalized)
    facts = accepted_facts(classified)
    rejected = rejected_orders(classified)
    daily = completed_daily(facts)

    if config.fail_on_reject:
        require_no_rejected_rows(rejected)

    products = Products(facts=facts, rejected=rejected, daily=daily)
    publish(products, config.output_root)
    return products
~~~

Pipeline quyết định thứ tự: kiểm tra cấu hình, đọc, kiểm tra hợp đồng, kiểm tra khóa, xây đầu ra, kiểm tra chính sách từ chối rồi mới gọi publish. Không bắt exception rồi trả về thành công. Lỗi đọc, lỗi cổng hoặc lỗi ghi phải truyền lên để bộ điều phối nhận đúng trạng thái.

RunConfig chỉ kiểm tra đường dẫn không rỗng; đây chưa phải kiểm tra quyền truy cập hoặc đường dẫn chồng lấn. Adapter dùng thật phải giới hạn namespace, chuẩn hóa URI theo hệ thống lưu trữ và bảo đảm vùng đầu ra không ghi vào snapshot nguồn.

Các tham số read_source và publish là điểm thay thế ở ranh giới I/O. Không cần mock từng phương thức filter, withColumn hoặc groupBy: làm vậy chỉ xác nhận chuỗi lời gọi do chính implementation tạo ra, trong khi SQL semantics và phép tính không được thực thi.

### 6.3. Ai tạo SparkSession thì người đó quản lý vòng đời

~~~python
# src/orders_job/main.py
import argparse
from pyspark.sql import SparkSession

from .pipeline import RunConfig, run_job


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--allow-rejects", action="store_true")
    args = parser.parse_args(argv)

    config = RunConfig(
        input_path=args.input,
        output_root=args.output,
        fail_on_reject=not args.allow_rejects,
    )
    config.validate()

    spark = SparkSession.builder.appName("orders-job").getOrCreate()
    try:
        run_job(spark, config)
    finally:
        spark.stop()


if __name__ == "__main__":
    main()
~~~

~~~python
# run_orders.py
from orders_job.main import main

if __name__ == "__main__":
    main()
~~~

Mẫu main dành cho tiến trình job riêng, nơi ứng dụng sở hữu SparkContext. Không đặt master("local[*]") trong mã thư viện; môi trường submit quyết định cluster manager và tài nguyên.

Trong notebook hoặc runtime cấp sẵn session, gọi run_job(spark, config) với session được cấp. run_job không gọi stop(). Không dùng main như hàm tiện ích trong một notebook rồi vô tình dừng session đang được người khác sử dụng. getOrCreate có thể dùng lại session đang có; tên hàm “create” không tự chứng minh quyền sở hữu.

Các lỗi tổ chức thường gặp:

| Mẫu mã | Hệ quả | Cách sửa |
|---|---|---|
| Tạo SparkSession ở cấp module | Import test cũng khởi tạo Spark | Tạo tại entrypoint hoặc fixture |
| Đọc bảng ở cấp module | Thu thập test phụ thuộc mạng và quyền truy cập | Đọc qua adapter khi chạy pipeline |
| Dùng biến spark toàn cục | Khó thay runtime và khó quản lý vòng đời | Truyền session vào adapter/pipeline |
| Gắn đường dẫn production trong hàm | Test có thể chạm dữ liệu thật | Nhận cấu hình đã xác định namespace |
| Gọi current_date hoặc lấy giờ hệ thống trong logic | Expected thay đổi theo ngày chạy | Truyền ngày xử lý hoặc thời điểm cố định |
| Bắt mọi exception rồi log “done” | Bộ điều phối thấy thành công giả | Truyền lỗi hoặc chuyển thành lỗi miền có nguyên nhân |

## 7. Đặt tên mức kiểm thử theo ranh giới thực sự được kiểm tra

Tên gọi unit hay component có thể khác nhau giữa các nhóm. Điều cần thống nhất là tài nguyên nào đang được dùng và kết luận nào được phép rút ra.

| Mức trong bài | Ví dụ | Tài nguyên | Điều chưa chứng minh |
|---|---|---|---|
| Unit Python | Kiểm tra cấu hình rỗng | Không cần Spark | SQL semantics |
| Kiểm thử biến đổi DataFrame | Phân loại S131 và tính net | Spark local thật, dữ liệu nhỏ | Connector và cluster đích |
| Component pipeline | Khóa trùng chặn publish | Spark local, thay adapter I/O | Tính đúng của adapter thật |
| Integration cục bộ | Ghi Parquet rồi đọc lại | Spark local, thư mục tạm | Object store, catalog hoặc JDBC thật |
| Integration môi trường đích | Đọc/ghi bảng qua connector đã chọn | Runtime và dịch vụ thử nghiệm thật | Toàn bộ luồng triển khai |
| End-to-end | Submit artifact, đọc snapshot, công bố, kiểm tra trạng thái | Bộ điều phối và hạ tầng thử nghiệm | Mọi kích thước tải hoặc mọi lỗi vận hành |

Một test có Spark local vẫn khởi động JVM và thực thi kế hoạch Spark. Không nên mô tả nó như unit test Python không có phụ thuộc. Ngược lại, test local rất hữu ích để bắt lỗi biểu thức và phép tổng hợp trước khi phải chờ một cluster.

## 8. Fixture: nhỏ, tường minh, có chủ đích

Fixture Spark dùng cho **một tiến trình pytest riêng**, không dùng để chiếm quyền dừng session trong notebook. Ví dụ chia sẻ một session giữa các test để giảm chi phí khởi động; test không được tự ý đổi cấu hình toàn cục hoặc tạo view có tên chung mà không dọn dẹp.

~~~python
# tests/conftest.py
from datetime import date
from decimal import Decimal

import pytest
from pyspark.sql import SparkSession
from pyspark.sql.types import (
    StructType, StructField, DateType, LongType, DecimalType,
)

from orders_job.contracts import RAW_SCHEMA


@pytest.fixture(scope="session")
def spark(tmp_path_factory):
    warehouse_uri = tmp_path_factory.mktemp("warehouse").as_uri()
    session = (
        SparkSession.builder.master("local[2]")
        .appName("orders-tests")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.ansi.enabled", "true")
        .config("spark.sql.shuffle.partitions", "2")
        .config("spark.sql.warehouse.dir", warehouse_uri)
        .getOrCreate()
    )
    try:
        yield session
    finally:
        session.stop()


@pytest.fixture
def sample_orders(spark):
    D = Decimal
    rows = [
        ("O1701", "C01", date(2026, 11, 1), "completed", D("120.00"), D("20.00")),
        ("O1702", "C02", date(2026, 11, 1), "CANCELLED", D("80.00"), D("0.00")),
        ("O1703", None, date(2026, 11, 2), "COMPLETED", D("60.00"), D("5.00")),
        ("O1704", "C04", date(2026, 11, 2), "OPEN", D("40.00"), D("0.00")),
        ("O1705", "C05", date(2026, 11, 2), "COMPLETED", D("30.00"), D("35.00")),
        ("O1706", "C06", date(2026, 11, 3), "COMPLETED", None, D("0.00")),
        ("O1707", "C07", date(2026, 11, 3), "UNKNOWN", D("50.00"), D("0.00")),
    ]
    return spark.createDataFrame(rows, RAW_SCHEMA)


@pytest.fixture
def expected_daily(spark):
    schema = StructType([
        StructField("order_date", DateType(), True),
        StructField("order_count", LongType(), True),
        StructField("completed_net", DecimalType(18, 2), True),
    ])
    rows = [
        (date(2026, 11, 1), 1, Decimal("100.00")),
        (date(2026, 11, 2), 1, Decimal("55.00")),
    ]
    return spark.createDataFrame(rows, schema)
~~~

pytest cấp fixture cho test qua tên tham số, đồng thời hỗ trợ các phạm vi vòng đời và teardown. Xem [hướng dẫn fixture của pytest](https://docs.pytest.org/en/stable/how-to/fixtures.html). Các phiên bản công cụ kiểm thử phải được cố định trong môi trường dự án; URL stable là tài liệu tham khảo, không phải một phiên bản dependency đã khóa.

Hai hàng expected_daily được viết từ quy tắc của đề. Không tạo expected bằng completed_daily(sample_orders), không dùng cùng một SQL copy từ production để tính expected. Một implementation sai không được trở thành trọng tài cho chính nó.

Chỉ dùng vài hàng có khả năng phân biệt hành vi: status chữ thường, khách hàng null, đơn hủy, đơn đang mở, discount sai, thiếu gross và status ngoài miền. Một nghìn hàng cùng loại thường cung cấp ít thông tin hơn bảy hàng được chọn đúng mục đích.

## 9. So sánh DataFrame theo hợp đồng, không theo cảm giác

### 9.1. Kiểm tra tập hợp lệ và mã từ chối

~~~python
# tests/test_transforms.py
from datetime import date
from decimal import Decimal

from pyspark.sql.types import (
    StructType, StructField, StringType, DecimalType,
)
from pyspark.testing.utils import assertDataFrameEqual

from orders_job.contracts import RAW_SCHEMA
from orders_job.transforms import (
    normalize_orders, classify_orders, accepted_facts,
    rejected_orders, completed_daily,
)


def assert_column_types(actual, expected):
    # Chính sách của các test này: kiểm tra tên, thứ tự, kiểu;
    # không xem nullable và metadata là hợp đồng đầu ra.
    assert [
        (f.name, f.dataType) for f in actual.schema.fields
    ] == [
        (f.name, f.dataType) for f in expected.schema.fields
    ]


def test_facts_and_rejection_reasons(spark, sample_orders):
    D = Decimal
    classified = classify_orders(normalize_orders(sample_orders))
    actual_facts = accepted_facts(classified)
    fact_schema = StructType(
        list(RAW_SCHEMA.fields)
        + [StructField("net_amount", DecimalType(12, 2), True)]
    )
    expected_facts = spark.createDataFrame([
        ("O1701", "C01", date(2026, 11, 1), "COMPLETED",
         D("120.00"), D("20.00"), D("100.00")),
        ("O1702", "C02", date(2026, 11, 1), "CANCELLED",
         D("80.00"), D("0.00"), D("80.00")),
        ("O1703", None, date(2026, 11, 2), "COMPLETED",
         D("60.00"), D("5.00"), D("55.00")),
        ("O1704", "C04", date(2026, 11, 2), "OPEN",
         D("40.00"), D("0.00"), D("40.00")),
    ], fact_schema)

    assert_column_types(actual_facts, expected_facts)
    assertDataFrameEqual(
        actual_facts, expected_facts,
        checkRowOrder=False, rtol=0, atol=0,
    )

    reason_schema = StructType([
        StructField("order_id", StringType(), True),
        StructField("reject_reason", StringType(), True),
    ])
    expected_reasons = spark.createDataFrame([
        ("O1705", "DISCOUNT_GT_GROSS"),
        ("O1706", "MISSING_GROSS"),
        ("O1707", "INVALID_STATUS"),
    ], reason_schema)
    actual_reasons = rejected_orders(classified).select(
        "order_id", "reject_reason"
    )
    assert_column_types(actual_reasons, expected_reasons)
    assertDataFrameEqual(
        actual_reasons, expected_reasons,
        checkRowOrder=False, rtol=0, atol=0,
    )


def test_completed_daily(sample_orders, expected_daily):
    classified = classify_orders(normalize_orders(sample_orders))
    actual = completed_daily(accepted_facts(classified))
    assert_column_types(actual, expected_daily)
    assertDataFrameEqual(
        actual, expected_daily,
        checkRowOrder=False, rtol=0, atol=0,
    )


def test_empty_snapshot_has_empty_typed_outputs(spark, expected_daily):
    empty = spark.createDataFrame([], RAW_SCHEMA)
    classified = classify_orders(normalize_orders(empty))
    actual = completed_daily(accepted_facts(classified))
    expected = spark.createDataFrame([], expected_daily.schema)
    assert_column_types(actual, expected)
    assertDataFrameEqual(
        actual, expected,
        checkRowOrder=False, rtol=0, atol=0,
    )
~~~

Test thứ nhất kiểm tra toàn bộ bốn hàng fact, bao gồm customer_id null và status đã chuẩn hóa. Nó bắt được cả lỗi phép trừ, lỗi giữ hàng và lỗi đưa thêm hàng. Test mart phát hiện việc cộng nhầm CANCELLED hoặc OPEN; chỉ kiểm tra tổng số hàng sẽ không phát hiện được những lỗi đó.

Schema expected của fact tái sử dụng hợp đồng đầu vào đã công bố rồi khai báo thêm net_amount; các giá trị expected vẫn được liệt kê độc lập. Nếu hợp đồng đầu vào thay đổi, thay đổi fixture và kiểm thử phải được xét như một thay đổi hợp đồng, không tự sinh expected từ output thực tế.

### 9.2. Thứ tự hàng, thứ tự cột và hàng trùng là ba vấn đề khác nhau

DataFrame không có thứ tự hàng ổn định nếu không có yêu cầu sắp xếp rõ ràng. Trong Spark 3.5.6, assertDataFrameEqual có checkRowOrder=False mặc định; rtol mặc định là 1e-5 và atol là 1e-8 cho so sánh float. Khi expected là danh sách Row thay vì DataFrame, helper không kiểm tra schema theo cùng cách. Bài truyền các tham số rõ ràng và dùng expected DataFrame. Xem [API assertDataFrameEqual 3.5.6](https://spark.apache.org/docs/3.5.6/api/python/reference/api/pyspark.testing.assertDataFrameEqual.html).

Chính sách phù hợp cho S131:

| Thuộc tính | Chính sách |
|---|---|
| Thứ tự hàng | Không thuộc hợp đồng |
| Tên và thứ tự cột | Thuộc hợp đồng của hàm |
| Kiểu Decimal và precision/scale | Thuộc hợp đồng |
| Số lần xuất hiện của mỗi hàng | Phải giữ đúng |
| Null của customer_id | Hợp lệ và phải giữ nguyên |
| Cờ nullable và metadata | Chưa thuộc hợp đồng của các test minh họa |

Không dùng set(actual.collect()) để bỏ qua thứ tự. set cũng xóa số lần xuất hiện: một hàng và hai hàng giống nhau có thể bị coi như nhau. Với dữ liệu nhỏ, helper so sánh DataFrame giữ được số lượng hàng; khóa duy nhất vẫn là một điều kiện riêng cần kiểm tra.

Nếu yêu cầu nghiệp vụ có xếp hạng, hãy định nghĩa toàn bộ khóa sắp xếp, kể cả quy tắc phân xử khi bằng điểm. Sau đó sắp xếp hai phía theo cùng khóa và dùng checkRowOrder=True. Sắp xếp chỉ theo một cột có giá trị trùng chưa tạo thứ tự tổng xác định.

Một lựa chọn so sánh chính xác khác, cho các kiểu dữ liệu được exceptAll hỗ trợ, là kiểm tra cả hai chiều sau khi đã chuẩn hóa tên, thứ tự và kiểu cột:

~~~python
# Phác thảo một assertion thay thế cho dữ liệu có so sánh chính xác.
columns = expected.columns
left = actual.select(*columns)
right = expected.select(*columns)

# Trước đoạn này phải kiểm tra actual không thiếu/thừa cột
# và schema phù hợp, vì exceptAll ghép cột theo vị trí.
assert left.exceptAll(right).limit(1).count() == 0
assert right.exceptAll(left).limit(1).count() == 0
~~~

exceptAll giữ thông tin số lần xuất hiện; kiểm tra một chiều là chưa đủ. Cách này không tự tạo chính sách sai số cho float và không thay thế kiểm tra schema.

### 9.3. Decimal, nullability và những giới hạn của helper

Dùng Decimal("120.00") cùng schema DecimalType thay vì float 120.0 khi bài toán yêu cầu phép tính thập phân chính xác. Precision/scale của đầu ra cũng cần được kiểm tra; hai giá trị hiển thị giống nhau không chứng minh hai hợp đồng kiểu giống nhau.

Trong mã nguồn Spark 3.5.6, assertSchemaEqual bỏ qua nullable. Việc so kiểu bên trong helper cũng không kiểm tra đầy đủ mọi tham số kiểu, chẳng hạn precision/scale của Decimal, hay metadata. Vì vậy các test trên bổ sung so sánh f.dataType tường minh. Không suy rằng tên assertSchemaEqual đồng nghĩa kiểm tra schema chặt tuyệt đối. Xem [mã nguồn tiện ích kiểm thử 3.5.6](https://spark.apache.org/docs/3.5.6/api/python/_modules/pyspark/testing/utils.html).

Nếu nullable và metadata thực sự là hợp đồng cần bảo vệ, có thể đối chiếu cấu trúc schema đầy đủ:

~~~python
assert actual.schema.jsonValue() == expected.schema.jsonValue()
~~~

Khi dùng cách chặt này, phải khai báo expected đúng hợp đồng; không lấy actual.schema làm expected. Ví dụ count tạo cột có thuộc tính nullable khác với một cột nullable=True do createDataFrame mặc định. Khác biệt ấy chỉ nên làm test thất bại khi nhóm đã quyết định coi nó là điều kiện cần bảo vệ.

Với float, chọn tolerance từ yêu cầu miền dữ liệu và giải thích vì sao mức sai số đó chấp nhận được. Không tăng tolerance chỉ để làm test đạt. NaN, vô cực và null cần chính sách và ca kiểm tra riêng; chúng không phải các tên khác của cùng một giá trị thiếu.

### 9.4. Phải tiêu thụ đúng đầu ra cần kiểm tra

Chỉ gọi completed_daily(facts) rồi kiểm tra isinstance(result, DataFrame) chưa chứng minh phép tính đã chạy. Kiểm tra schema cũng có thể chỉ phân tích kế hoạch mà chưa xử lý các hàng.

count() không phải phép kiểm tra nội dung thay thế cho collect(). Bộ tối ưu có thể bỏ qua những biểu thức cột không cần để đếm hàng. Muốn kiểm tra net_amount, cần đọc và đối chiếu chính giá trị net_amount. assertDataFrameEqual trên batch DataFrame sẽ thu kết quả về driver trong phiên bản đang dùng, vì vậy chỉ áp dụng cho fixture nhỏ.

cache() hoặc persist() riêng lẻ chưa làm dữ liệu được tính ngay. Nếu test muốn xác minh lỗi khi thực thi, đặt action tiêu thụ biểu thức liên quan trong phạm vi bắt lỗi. Một số lỗi schema xuất hiện sớm khi phân tích; lỗi từ xử lý hàng có thể chỉ xuất hiện khi action chạy.

## 10. Kiểm thử thứ tự tác dụng phụ và vòng đọc–ghi

### 10.1. Khóa trùng và chính sách từ chối phải chặn publish

~~~python
# tests/test_pipeline.py
import pytest
from pyspark.sql import functions as F
from pyspark.testing.utils import assertDataFrameEqual

from orders_job.pipeline import RunConfig, run_job


def test_duplicate_key_prevents_publish(spark, sample_orders):
    duplicate_input = sample_orders.unionByName(
        sample_orders.filter(F.col("order_id") == "O1701")
    )
    calls = []

    def read_fixture(session, path):
        return duplicate_input

    def record_publish(products, root):
        calls.append(root)

    config = RunConfig(
        input_path="fixture://S131-duplicate",
        output_root="fixture://unused-output",
        fail_on_reject=False,
    )
    with pytest.raises(ValueError, match="^DUPLICATE_ORDER_ID$"):
        run_job(
            spark, config,
            read_source=read_fixture,
            publish=record_publish,
        )
    assert calls == []


def test_reject_gate_prevents_publish(spark, sample_orders):
    calls = []
    config = RunConfig(
        input_path="fixture://S131",
        output_root="fixture://unused-output",
        fail_on_reject=True,
    )
    with pytest.raises(ValueError, match="^REJECTED_ROWS$"):
        run_job(
            spark, config,
            read_source=lambda session, path: sample_orders,
            publish=lambda products, root: calls.append(root),
        )
    assert calls == []
~~~

Các URI fixture:// chỉ là nhãn được adapter giả nhận; không phải connector Spark. Ở đây, Spark thực thi cổng dữ liệu thật, còn publisher được thay bằng bộ ghi nhận lời gọi. Assertion “không gọi publish” bảo vệ một kết quả nghiệp vụ quan trọng: dữ liệu chưa đạt điều kiện không được đưa vào bước công bố.

Hai ca này không chứng minh publisher thật không tạo file dở dang khi chính nó thất bại. Đó là câu hỏi khác cần kiểm thử lỗi của adapter và cơ chế commit.

### 10.2. Integration cục bộ bằng thư mục tạm riêng cho từng test

~~~python
# Nối tiếp tests/test_pipeline.py
def test_parquet_round_trip(
    spark, sample_orders, expected_daily, tmp_path
):
    input_uri = (tmp_path / "input").as_uri()
    output_uri = (tmp_path / "run-output").as_uri()
    sample_orders.write.mode("errorifexists").parquet(input_uri)

    config = RunConfig(
        input_path=input_uri,
        output_root=output_uri,
        fail_on_reject=False,
    )
    run_job(spark, config)

    actual_daily = spark.read.parquet(output_uri + "/daily")
    assert [
        (f.name, f.dataType) for f in actual_daily.schema.fields
    ] == [
        (f.name, f.dataType) for f in expected_daily.schema.fields
    ]
    assertDataFrameEqual(
        actual_daily, expected_daily,
        checkRowOrder=False, rtol=0, atol=0,
    )

    actual_rejected = spark.read.parquet(output_uri + "/rejected")
    assert sorted(
        (row.order_id, row.reject_reason)
        for row in actual_rejected.select(
            "order_id", "reject_reason"
        ).collect()
    ) == [
        ("O1705", "DISCOUNT_GT_GROSS"),
        ("O1706", "MISSING_GROSS"),
        ("O1707", "INVALID_STATUS"),
    ]
~~~

tmp_path tạo namespace riêng cho test, tránh hai ca ghi vào cùng /tmp/output hoặc cùng một bảng dùng chung. as_uri() giúp biểu diễn đường dẫn local thành URI, kể cả đường dẫn trên Windows. Cấu hình local filesystem, JVM và Spark vẫn phải được chuẩn bị phù hợp trên máy chạy kiểm thử.

Test này xác minh adapter Parquet trong môi trường local và việc pipeline ghép đúng các bước. Nó không kiểm tra quyền object store, catalog, khóa bảng, giao dịch lakehouse hoặc connector JDBC.

Không khẳng định “idempotent” vì hai lần đọc cho cùng kết quả. Với adapter minh họa, lần chạy lại vào cùng output_root sẽ gặp đầu ra đã tồn tại; đó là hành vi fail-fast, chưa phải cơ chế retry hoàn chỉnh.

## 11. Làm cho hành vi thất bại và retry có thể kiểm chứng

### 11.1. Phân biệt kết quả tính toán với trạng thái công bố

Tách biến đổi khỏi I/O là điều kiện để kiểm thử, nhưng chưa đủ để bảo đảm an toàn công bố. Một pipeline có ba đầu ra cần định nghĩa khi nào người đọc được phép nhìn thấy chúng.

Một thiết kế có thể dùng các bước:

1. Xác định snapshot nguồn bất biến cùng phiên bản logic và tham số xử lý.
2. Ghi các đầu ra vào vùng staging riêng cho một lần thử.
3. Đọc lại hoặc kiểm tra các điều kiện cần: schema, số lượng, khóa, tổng kiểm soát.
4. Công bố một manifest hoặc thay đổi con trỏ snapshot bằng cơ chế commit được hệ thống đích hỗ trợ.
5. Ghi nhận batch đã được áp dụng; chỉ sau đó báo thành công cho bộ điều phối.

Đây là mô hình thiết kế, không phải lời khẳng định rằng mọi object store hay mọi catalog đều có cùng cơ chế commit. Giao dịch của một bảng cũng không tự động bảo đảm tính nguyên tử cho ba bảng. Cần chọn phương án theo hệ thống lưu trữ và quy ước của người tiêu thụ.

| Điểm lỗi cần mô phỏng | Trạng thái mong muốn | Điều cần đối chiếu |
|---|---|---|
| Schema hoặc khóa không hợp lệ | Không gọi publisher | Không có output được công bố |
| Có reject khi chính sách yêu cầu dừng | Batch thất bại | Mã lỗi rõ, không có trạng thái thành công |
| Ghi staging được một phần rồi lỗi | Không công bố snapshot | Người đọc vẫn thấy snapshot trước |
| Commit thành công nhưng client mất phản hồi | Retry nhận ra batch đã áp dụng | Không nhân đôi bản ghi |
| Hai lần thử cùng một batch chạy đồng thời | Chỉ một kết quả logic được công bố theo chính sách | Không có hai trạng thái mâu thuẫn |

Với fail_on_reject=True, code minh họa dừng trước publish nên tập rejected chưa được ghi qua adapter trên. Nếu vận hành cần xem hàng lỗi sau khi job thất bại, thiết kế một đầu ra chẩn đoán riêng có chính sách lưu trữ và quyền truy cập rõ ràng. Việc ghi chẩn đoán không đồng nghĩa công bố mart thành công.

### 11.2. Idempotence phải có định nghĩa theo miền

Một định nghĩa kiểm tra được là: chạy lại cùng batch logic với cùng snapshot nguồn, phiên bản biến đổi và tham số không làm thay đổi kết quả nghiệp vụ đã công bố hoặc tạo thêm bản ghi ngoài dự kiến.

batch_id nên nhận diện công việc logic; attempt_id nhận diện từng lần thử. Nếu dùng timestamp ngẫu nhiên làm khóa duy nhất cho mỗi retry rồi append mọi lần, hệ thống thường không nhận ra rằng cùng dữ liệu đã được áp dụng.

Các chiến lược có thể gồm thay thế một partition được quản lý, MERGE theo khóa và phiên bản, hoặc công bố snapshot mới qua một con trỏ. Mỗi chiến lược cần ca kiểm thử riêng về chạy lại, chạy đồng thời và lỗi giữa chừng. Không chọn overwrite toàn bộ bảng như một cách mặc định để “đạt idempotence”.

Đầu vào cũng phải ổn định. Với thực thi trì hoãn, action kiểm tra và action ghi có thể đọc lại nguồn. Nếu nguồn thay đổi giữa hai lần đọc, dữ liệu đã qua gate có thể khác dữ liệu được ghi. Dùng snapshot hoặc manifest nguồn bất biến; cache không phải một giao thức giao dịch và có thể phải tính lại khi dữ liệu cache mất.

### 11.3. Giữ tác dụng phụ ngoài UDF và phép biến đổi phân tán

Không gửi email, gọi API thanh toán hay cập nhật cơ sở dữ liệu trong UDF/map chỉ vì “mỗi hàng cần một lần gọi”. Task có thể được thử lại và một DataFrame có thể được tính lại bởi nhiều action, khiến tác dụng phụ lặp.

Nếu bắt buộc xuất sự kiện hoặc gọi dịch vụ ngoài, tạo một ranh giới xuất có khóa idempotency, chính sách retry và điều kiện xác nhận rõ. Kiểm thử nó như một adapter có tác dụng phụ, thay vì giả định phép biến đổi DataFrame tự cung cấp bảo đảm “đúng một lần”.

## 12. Tính xác định, dependency và gói triển khai

### 12.1. Kiểm soát nguồn gây kết quả thay đổi

| Nguồn thay đổi | Cách kiểm soát |
|---|---|
| Ngày hoặc giờ hiện tại | Truyền processing_date/as_of_time cố định qua cấu hình |
| Múi giờ và cách phân tích timestamp | Cố định session timezone; thêm ca tại ranh giới ngày nếu có timestamp |
| Hàm ngẫu nhiên | Dùng dữ liệu dựng sẵn; seed khi phù hợp và không phụ thuộc thứ tự partition |
| Snapshot nguồn di động | Đọc phiên bản snapshot/manifest xác định |
| dropDuplicates hoặc chọn hàng “đầu tiên” | Đặt chính sách khóa và thứ tự phân xử đầy đủ |
| View, bảng tạm và cache dùng chung | Đặt tên riêng và dọn đúng tài nguyên do test sở hữu |
| Cấu hình SQL bị test trước thay đổi | Khôi phục cấu hình hoặc tách nhóm test sang tiến trình riêng |
| Dữ liệu từ hệ thống ngoài | Có dataset thử nghiệm và namespace tách biệt |

S131 dùng DateType nên không kiểm tra chuyển đổi timestamp sang ngày theo múi giờ. Nếu ứng dụng bổ sung timestamp nguồn, hãy thêm ca ở hai phía ranh giới ngày và xác định rõ “ngày nghiệp vụ” theo múi giờ nào.

Không ép mọi test đều tạo SparkContext mới để đạt cô lập. Có thể chia sẻ session cho nhóm test không sửa cấu hình; những ca cần thay đổi cấu hình nền hoặc dependency nên chạy ở tiến trình khác. Khi chạy kiểm thử song song, cả thư mục warehouse, tên bảng và namespace dịch vụ ngoài đều cần được cô lập theo worker.

### 12.2. Kiểm thử mã đã đóng gói

Chạy test trực tiếp từ src chưa chứng minh executor sẽ import được package khi submit. Cần kiểm tra artifact thực sự chứa package và tài nguyên cần thiết.

Ví dụ metadata tối thiểu để minh họa cách cài package cho test:

~~~toml
# pyproject.toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "orders-job-training"
version = "0.1.0"
requires-python = ">=3.10"

[project.optional-dependencies]
test = ["pyspark==3.5.6", "pytest==8.3.5"]

[tool.setuptools.packages.find]
where = ["src"]
~~~

Các số phiên bản trong ví dụ phục vụ môi trường học tập cố định, không phải khuyến nghị phiên bản mới nhất. Dự án cần khóa dependency bắc cầu và dependency build bằng công cụ đang dùng, đồng thời chuẩn bị Python, Java và Spark tương thích với runtime đã chọn. Môi trường CI phải lưu lại các phiên bản thực tế; với runtime do nhà cung cấp quản lý, kiểm tra cả bản dựng và connector đi kèm.

Các lệnh dưới đây chỉ minh họa, **chưa được chạy trong bài**:

~~~text
python -m pip install -e ".[test]"
python -m pytest tests/test_transforms.py tests/test_pipeline.py
~~~

Khi triển khai mã Python bằng spark-submit, Spark 3.5.6 hỗ trợ phân phối .py, .zip hoặc .egg qua --py-files. Với ứng dụng JVM, tài liệu hướng dẫn đóng gói dependency của ứng dụng và để Spark/Hadoop ở phạm vi provided. Xem [Submitting Applications 3.5.6](https://spark.apache.org/docs/3.5.6/submitting-applications.html).

Ví dụ lệnh submit có cấu trúc:

~~~text
spark-submit --py-files dist/orders_job.zip run_orders.py --input <snapshot-uri> --output <staging-uri> --allow-rejects
~~~

orders_job.zip cần có orders_job/ ở gốc bên trong archive, không chỉ có src/orders_job/. Cách tạo artifact và chọn master/deploy mode thuộc pipeline build, triển khai của môi trường. --allow-rejects là lựa chọn chính sách chất lượng tường minh cho dữ liệu minh họa; khi bỏ cờ, S131 phải thất bại vì có ba hàng bị từ chối.

Đừng giả định zip mã nguồn sẽ tự cài dependency native hoặc giải quyết môi trường Python trên executor. Cần kiểm thử import trên executor, tải đúng thư viện và truy cập tài nguyên đi kèm bằng cơ chế triển khai được môi trường hỗ trợ.

Đối với Scala hoặc Java Spark, cùng một nguyên tắc vẫn áp dụng: biến đổi nhận Dataset/DataFrame và cấu hình qua tham số, SparkSession được tạo ngoài thư viện, adapter đọc/ghi tách riêng, và test thực thi dữ liệu mẫu bằng runtime thật. Không buộc mã nghiệp vụ phụ thuộc vào main chỉ để có session.

## 13. Đưa kiểm thử vào CI theo loại bằng chứng

Một luồng CI phù hợp có thể gồm:

1. **Kiểm tra cấu trúc và import:** xác minh package cài được, cấu hình hợp lệ và việc import không khởi chạy công việc ngoài ý muốn.
2. **Kiểm thử biến đổi và component local:** chạy fixture nhỏ, kiểm tra expected cụ thể, đường chạy lỗi và thứ tự gọi publisher.
3. **Integration local:** ghi/đọc định dạng cần dùng trong thư mục tạm, xác minh hợp đồng sau round trip.
4. **Integration runtime đích:** dùng artifact đã build với connector, catalog và hệ thống lưu trữ thử nghiệm thật.
5. **End-to-end trước phát hành theo chính sách dự án:** submit qua bộ điều phối, kiểm tra trạng thái, khả năng retry và cơ chế công bố.

Không bắt buộc mọi thay đổi chú thích phải khởi động một cluster. Ngược lại, thay connector, chế độ ghi hoặc dependency phân phối không thể chỉ dựa vào test DataFrame local.

Mỗi lần chạy nên lưu những thông tin đủ để tái hiện: phiên bản artifact, snapshot nguồn, tham số đã loại bỏ bí mật, cấu hình Spark liên quan, mã lỗi, báo cáo assertion và log ứng dụng. Không ghi toàn bộ hàng nhạy cảm vào log để tiện debug. Có thể dùng bộ dữ liệu tối thiểu đã được phép chia sẻ để tái hiện lỗi.

Một số chỉ số vận hành có quan hệ trực tiếp với các hợp đồng đã kiểm thử: số hàng nguồn, số fact, số reject theo mã, số khóa trùng và snapshot đầu ra. Với S131 và chính sách cho phép reject, điều kiện đối chiếu là 7 = 4 + 3; đây là số hàng, không phải phép cân bằng tiền cho toàn bộ nguồn có dữ liệu lỗi.

Phân biệt ba loại kết quả:

- Test đúng logic: dữ liệu mẫu cho đầu ra đúng.
- Test đúng tích hợp: adapter và runtime được chọn đọc/ghi theo hợp đồng.
- Quan sát vận hành: batch cụ thể đã chạy với số liệu và trạng thái nào.

Một nhóm assertion local đạt không chứng minh job đã được triển khai hoặc toàn bộ dữ liệu production đã sạch. Nếu test chập chờn, tìm nguồn không xác định, tài nguyên dùng chung hoặc phụ thuộc ngoài; không mặc định retry test nhiều lần rồi coi là đã giải quyết.

Với Structured Streaming, có thể tái sử dụng các test biến đổi không trạng thái trên batch DataFrame nhỏ. Nhưng watermark, trạng thái, dữ liệu đến muộn, checkpoint, restart và bảo đảm của sink cần kịch bản streaming riêng. Không đưa trực tiếp một streaming DataFrame chưa kết thúc vào assertion batch rồi coi đó là kiểm thử đầy đủ của luồng thời gian thực.

## 14. Bài tập thực hành

Các bài tập dưới đây là những ca độc lập. Không gộp dữ liệu thêm của ca này vào kết quả kỳ vọng của ca khác.

### Bài 1 — Kiểm tra chuẩn hóa và khóa

Tạo thêm hai ca:

- Thay order_id của O1701 bằng chuỗi có một khoảng trắng ở mỗi đầu, giữ nguyên bảy hàng.
- Giữ S131 và thêm một hàng sao chép O1701 với order_id có khoảng trắng ở hai đầu.

Hãy xác định hành vi mong muốn của facts và của cổng khóa. Viết assertion để phát hiện trường hợp cổng chạy trước chuẩn hóa.

### Bài 2 — Kiểm tra biên số tiền

Tạo một dataset độc lập gồm hai đơn COMPLETED ngày 2026-11-04:

| order_id | customer_id | gross_amount | discount_amount |
|---|---|---:|---:|
| B01 | C10 | 0.00 | 0.00 |
| B02 | C11 | 25.00 | 25.00 |

Tính số hàng fact, số hàng mart, order_count và completed_net. Sau đó tạo ca riêng có discount_amount = -1.00 để kiểm tra mã từ chối.

### Bài 3 — Bảo vệ schema

Tạo một DataFrame có các giá trị giống S131 nhưng đổi gross_amount sang DoubleType. Thiết kế test xác nhận lỗi xảy ra trước publish. Giải thích vì sao “giá trị nhìn giống nhau” chưa đáp ứng hợp đồng.

### Bài 4 — Expected không độc lập

Một người viết:

~~~python
expected = completed_daily(accepted_facts(classify_orders(
    normalize_orders(sample_orders)
)))
actual = completed_daily(accepted_facts(classify_orders(
    normalize_orders(sample_orders)
)))
assertDataFrameEqual(actual, expected)
~~~

Chỉ ra vì sao test này yếu. Đề xuất expected nhỏ nhất vẫn phát hiện được việc cộng cả đơn CANCELLED và OPEN.

### Bài 5 — Kiểm tra lỗi công bố

Giả sử publisher ghi xong facts rồi phát sinh lỗi trước rejected. Thiết kế kịch bản kiểm thử cơ chế staging và commit mới:

- Ai vẫn đọc được snapshot cũ?
- Dấu hiệu nào chứng minh snapshot mới chưa được công bố?
- Retry cùng batch logic xử lý staging còn lại thế nào?
- Nếu commit đã thành công nhưng mất phản hồi, kiểm tra gì để tránh ghi lặp?

Không dùng chính adapter Parquet ba lần ghi của bài để tuyên bố đã đạt giao dịch nguyên tử.

## 15. Đáp án và hướng tự đối chiếu

### Bài 1

Ca thay thế: normalize_orders đưa khóa về O1701; facts và mart giữ các kết quả S131 ban đầu. Có thể đối chiếu toàn bộ fact expected, thay vì chỉ đếm hàng.

Ca thêm bản sao: sau trim có hai hàng cùng order_id=O1701 nên require_unique_order_ids phải phát sinh DUPLICATE_ORDER_ID và publisher không được gọi. Nếu cổng kiểm tra chuỗi trước trim, hai giá trị có thể bị coi là hai khóa khác nhau; test phải bắt được sai thứ tự đó.

### Bài 2

Cả B01 và B02 hợp lệ vì điều kiện cho phép số tiền bằng 0 và discount bằng gross. Có 2 fact; net của mỗi hàng đều là 0.00. Mart có 1 hàng cho ngày 2026-11-04, order_count=2 và completed_net=0.00.

Trong ca độc lập có discount=-1.00, hàng nhận NEGATIVE_DISCOUNT nếu các trường khác đều hợp lệ. Với fail_on_reject=True, pipeline dừng trước publish. Không lấy gross - discount để hợp thức hóa khoản discount âm.

### Bài 3

require_input_schema phải phát sinh INVALID_INPUT_SCHEMA vì DoubleType khác DecimalType(12,2). Publisher giả ghi nhận không có lời gọi. Cách kiểm tra này bảo vệ cả biểu diễn và quy tắc tính toán, không chỉ hình thức hiển thị của giá trị.

Không giải quyết test bằng cách tự cast mọi đầu vào sang Decimal ở tầng pipeline mà không có hợp đồng ingest. Nếu muốn cho phép chuyển đổi, cần định nghĩa cách xử lý mất precision, làm tròn, parse sai và tràn trước khi sửa test.

### Bài 4

Hai phía chạy cùng implementation nên cùng sai vẫn có thể bằng nhau. Expected cần được liệt kê độc lập:

| order_date | order_count | completed_net |
|---|---:|---:|
| 2026-11-01 | 1 | 100.00 |
| 2026-11-02 | 1 | 55.00 |

Nếu cộng mọi trạng thái hợp lệ, kết quả sai sẽ là 180.00 cho ngày đầu và 95.00 cho ngày thứ hai, với order_count=2 mỗi ngày. Hai hàng expected trên bắt được cả lỗi số tiền lẫn số đơn.

### Bài 5

Trước commit, người đọc chỉ theo manifest hoặc con trỏ snapshot đã công bố nên tiếp tục thấy snapshot cũ. Test cần quan sát chính cơ chế khám phá snapshot, không chỉ kiểm tra thư mục mới có file.

Sau lỗi staging, batch vẫn chưa được đánh dấu công bố; retry dùng cùng nhận diện batch logic, dọn hoặc thay thế đúng staging do lần thử sở hữu theo chính sách đã chọn. Không xóa vùng đầu ra của batch khác.

Nếu commit đã thành công, retry phải nhận ra bản ghi batch/snapshot đã áp dụng và xác minh kết quả thay vì append lại. Ca kiểm thử phải đối chiếu số lần xuất hiện của bản ghi, trạng thái manifest và snapshot mà người đọc nhìn thấy. Cách cài đặt cụ thể phụ thuộc bảo đảm commit của hệ thống đích; test local thuần DataFrame không trả lời được phần này.

## 16. Tự kiểm tra trước khi đưa ứng dụng vào bộ điều phối

- Import package có chỉ định nghĩa hàm/lớp, không tạo session hoặc chạy I/O?
- Biến đổi có nhận DataFrame, cấu hình và thời điểm cần thiết qua tham số?
- Session có chủ sở hữu rõ ràng, không bị thư viện tự dừng?
- Fixture có schema tường minh, hàng biên và expected tính độc lập?
- Assertion có kiểm tra giá trị cần thiết, schema và số lần xuất hiện?
- Test đã kích hoạt thực thi phần đầu ra liên quan, thay vì chỉ kiểm tra kế hoạch?
- Cổng chất lượng có chặn publish và truyền lỗi lên bộ điều phối?
- Test đọc/ghi có đường dẫn hoặc bảng riêng, không dùng tài nguyên chung ngoài ý muốn?
- Cơ chế retry đã có định nghĩa idempotence và ca lỗi giữa chừng?
- Artifact cùng connector đã được thử trên runtime đích theo phạm vi thay đổi?

Một ứng dụng nhỏ không cần nhiều tầng trừu tượng. Nó cần những ranh giới đủ rõ để mỗi test có thể nói chính xác: đầu vào nào, điều kiện nào được kiểm tra, kết quả nào phải thấy và tác dụng phụ nào được phép xảy ra.
