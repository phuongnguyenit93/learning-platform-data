# Xây dựng lakehouse có lịch sử bảng và quản lý schema thay đổi

## 1. Mục tiêu của dự án

Trong chương **Thực hành tổng hợp** của DATA_ENGINEERING, bạn sẽ xây một lakehouse nhỏ cho dữ liệu đơn hàng. Dự án kết nối thu thập dữ liệu, lưu trữ có giao dịch, biến đổi bằng Spark, kiểm tra chất lượng, quản lý thay đổi schema và vận hành theo tư duy DataOps.

Kết quả không chỉ là một bảng truy vấn được. Bạn phải chứng minh được:

- Dữ liệu đến từ đâu, thuộc lô nào và đã qua phiên bản hợp đồng nào.
- Một lô chạy lại không tạo đơn hàng trùng hoặc làm trạng thái mới quay về trạng thái cũ.
- Có thể đọc đúng một snapshot trước khi schema thay đổi.
- Một cột mới được đưa vào có kiểm soát, còn dữ liệu sai kiểu bị cách ly.
- Người tiêu thụ nhận được một đầu ra đã kiểm tra, thay vì thấy kết quả nửa chừng.

**Phạm vi bắt buộc:** xử lý theo lô, dữ liệu giả lập, Spark và bảng Delta Lake trên thư mục thực hành riêng. Không cần tài khoản cloud, dịch vụ trả phí hoặc dữ liệu cá nhân. Việc chạy streaming, kết nối catalog dùng chung và triển khai dbt là phần mở rộng, không phải điều kiện hoàn thành bài.

## 2. Hiểu đúng ba loại “lịch sử”

| Cơ chế | Nó trả lời câu hỏi nào? | Không thay thế được gì? |
|---|---|---|
| Lịch sử giao dịch của bảng | Ai hoặc thao tác nào đã tạo phiên bản bảng? | Không mặc nhiên lưu toàn bộ nội dung sự kiện nghiệp vụ |
| Time travel tới snapshot | Bảng trông như thế nào tại một phiên bản đã commit? | Không phải chính sách sao lưu dài hạn |
| Lịch sử nghiệp vụ, ví dụ SCD Type 2 | Thuộc tính có hiệu lực ở giai đoạn nghiệp vụ nào? | Không tự sinh ra chỉ vì bảng có transaction log |

Dự án sử dụng bảng Silver lưu **trạng thái mới nhất của mỗi đơn hàng**, không triển khai SCD Type 2. Bronze giữ các sự kiện gốc để hỗ trợ điều tra và tái xử lý. Nếu cần truy vấn “đơn hàng có trạng thái gì tại thời điểm nghiệp vụ T”, phải bổ sung mô hình hiệu lực nghiệp vụ; đọc snapshot lúc nạp dữ liệu không luôn cho câu trả lời đó.

Một bảng Delta gồm dữ liệu và transaction log. Snapshot được xác định bởi các commit của **chính bảng đó**. Phiên bản 5 của Bronze không tương ứng với phiên bản 5 của Silver. Một giao dịch trên Silver cũng không tự tạo giao dịch nguyên tử bao trùm cả Bronze, Silver và Gold.

## 3. Kiến trúc cần xây

```mermaid
flowchart LR
    A[Sự kiện JSON giả lập] --> B[Bronze: envelope bất biến]
    B --> C[Gate hợp đồng và chất lượng]
    C -->|Hợp lệ| D[Silver: một dòng mỗi đơn]
    C -->|Không hợp lệ| Q[Quarantine: lỗi và payload gốc]
    D --> E[Gold: doanh thu đơn đã thanh toán]
    B -. phiên bản nguồn .-> M[Manifest và nhật ký chạy]
    D -. phiên bản đầu ra .-> M
    E -. chỉ công bố sau kiểm tra .-> M
```

### 3.1. Vai trò của từng lớp

- **Bronze:** lưu chuỗi JSON gốc cùng `event_id`, `batch_id`, `schema_version`, `ingested_at`. Chưa ép kiểu các trường nghiệp vụ. Payload không hợp lệ vẫn có thể được tiếp nhận để điều tra.
- **Silver:** dữ liệu đã kiểm tra và chuẩn hóa; khóa nghiệp vụ là `order_id`. `order_seq` quyết định sự kiện nào mới hơn.
- **Quarantine:** một dòng cho mỗi sự kiện bị từ chối, có nguyên nhân cụ thể và phiên bản Bronze dùng để xử lý. Không biến lỗi thành số 0 hoặc tự xóa dòng lỗi.
- **Gold:** tổng số đơn và tổng tiền của các đơn có trạng thái `PAID`, theo tiền tệ. Đây là tổng giá trị đơn đang ở trạng thái đã thanh toán, không phải sổ cái kế toán hay tổng dòng tiền giao dịch.
- **Manifest:** ghi lô chạy, hợp đồng, phiên bản nguồn, phiên bản đầu ra, số lượng hợp lệ/bị loại và trạng thái công bố.

Trong môi trường lớn có thể dùng object storage, catalog và một công cụ điều phối. Chúng không thay đổi yêu cầu cốt lõi: định danh nguồn, gate schema, commit nguyên tử theo bảng và công bố đầu ra có kiểm soát.

## 4. Tình huống và hợp đồng dữ liệu

Một hệ thống bán hàng phát sự kiện chứa **toàn bộ trạng thái sau thay đổi** của đơn hàng. Đây không phải bản vá chỉ có vài cột. Chưa có sự kiện xóa trong bài này.

### 4.1. Hợp đồng phiên bản 1

| Trường JSON | Kiểu/điều kiện | Ý nghĩa |
|---|---|---|
| `order_id` | Chuỗi không rỗng | Khóa đơn hàng |
| `order_seq` | Số nguyên dương | Số thứ tự thay đổi tăng theo từng đơn |
| `customer_id` | Chuỗi không rỗng | Khách hàng giả lập |
| `amount_minor` | Số nguyên không âm | Số tiền VND, không dùng số thực |
| `currency` | Chuỗi `VND` | Bài này chỉ dùng một tiền tệ |
| `status` | `PENDING`, `PAID`, `CANCELLED` | Trạng thái hiện tại |
| `updated_at` | ISO 8601 có múi giờ | Thời điểm thay đổi tại nguồn |

Mỗi envelope có `event_id` duy nhất. Một `event_id` đã tồn tại chỉ được chạy lại với cùng payload và cùng `schema_version`. Một cặp `order_id, order_seq` phải đại diện cho một thay đổi duy nhất tại nguồn. Không dùng `ingested_at` làm thứ tự nghiệp vụ, vì sự kiện có thể đến muộn.

### 4.2. Hợp đồng phiên bản 2

Phiên bản 2 giữ nguyên các trường cũ, thêm `shipping_country`: chuỗi hai chữ cái in hoa hoặc `null`; trường này có thể vắng mặt. Cột mới được phép nullable để dữ liệu lịch sử vẫn hợp lệ.

Phân biệt ba việc:

1. Producer công bố hợp đồng phiên bản 2.
2. Nhóm dữ liệu duyệt hợp đồng và thêm cột vào Silver.
3. Pipeline xử lý các sự kiện phiên bản 2.

Không coi bước 1 là tự động cho phép bước 2. Trong bài, schema được sửa bằng DDL rõ ràng; không bật cơ chế tự động nhập mọi cột lạ vào bảng.

### 4.3. Các lô đầu vào

Mọi ngày giờ dưới đây dùng UTC. Các mã khách hàng đều là dữ liệu giả lập.

| Lô | Sự kiện | Đơn | Seq | Số tiền | Trạng thái | Quốc gia |
|---|---|---|---:|---:|---|---|
| B001, v1 | E001 | O101 | 1 | 100000 | PAID | Chưa có cột |
| B001, v1 | E002 | O102 | 1 | 200000 | PAID | Chưa có cột |
| B001, v1 | E003 | O103 | 1 | 150000 | PENDING | Chưa có cột |
| B002, v2 | E004 | O101 | 2 | 120000 | PAID | VN |
| B002, v2 | E005 | O104 | 1 | 50000 | PAID | VN |
| B002, v2 | E006 | O102 | 2 | 200000 | CANCELLED | VN |
| B002, v2 | E007 | O103 | 3 | 150000 | PENDING | VN |
| B003, v2 | E008 | O103 | 2 | 160000 | PENDING | VN |
| B004, v2 | E009 | O105 | 1 | Chuỗi “không rõ” | PAID | VN |

B003 đến sau B002 dù `order_seq` thấp hơn trạng thái hiện tại của O103. B004 là dữ liệu sai kiểu, không phải yêu cầu đổi cột tiền thành chuỗi.

## 5. Quy tắc thiết kế trước khi viết mã

### 5.1. Bốn bất biến

1. Bronze không sửa payload của một `event_id` đã được ghi.
2. Silver có nhiều nhất một dòng cho mỗi `order_id`.
3. Silver chỉ cập nhật khi `source.order_seq > target.order_seq`.
4. Không có dữ liệu sai kiểu hoặc hợp đồng chưa duyệt đi vào Silver.

Điều kiện MERGE phải so sánh thứ tự nghiệp vụ. Chỉ nối theo `order_id` rồi cập nhật vô điều kiện sẽ cho phép sự kiện đến muộn ghi đè trạng thái mới.

### 5.2. Ma trận thay đổi schema

| Thay đổi được đề nghị | Cách xử lý trong dự án |
|---|---|
| Thêm cột nullable đã được duyệt | DDL thêm cột; kiểm tra reader cũ và mới |
| Thêm trường JSON chưa được duyệt | Cách ly với mã lỗi; không tự thêm cột |
| Tiền từ số nguyên thành chuỗi mô tả | Từ chối dữ liệu sai kiểu; liên hệ chủ hợp đồng |
| Đổi đơn vị tiền | Tạo hợp đồng mới có đơn vị rõ ràng; không chỉ đổi tên cột |
| Đổi tên cột đang được dùng | Duy trì cột/view tương thích trong thời gian chuyển tiếp |
| Xóa cột hoặc đổi kiểu không tương thích | Migration riêng, đối chiếu consumer và kế hoạch quay lui |

Khả năng rename/drop/type widening phụ thuộc định dạng bảng, tính năng và phiên bản runtime. Không lấy việc một lệnh được chấp nhận làm bằng chứng rằng tất cả reader hiện tại đều đọc được kết quả. Ví dụ dưới đây chỉ dùng thêm cột nullable, không dựa vào các tính năng migration nâng cao.

## 6. Chuẩn bị môi trường thực hành

Dùng một Spark session đã cấu hình đọc/ghi Delta Lake, bao gồm thư viện Python `delta-spark` và thành phần JVM tương thích với Spark. Ghi lại phiên bản Spark, Delta Lake và cấu hình catalog trong báo cáo. Việc chỉ cài thư viện Python không bảo đảm Spark đã có phần mở rộng Delta ở JVM.

Các đoạn Python sau chạy lần lượt trong cùng notebook hoặc chương trình. Đây là mã cho dữ liệu rất nhỏ; không chạy trên thư mục dữ liệu thật.

```python
from pathlib import Path
from datetime import datetime, timezone
import json
import re

from delta.tables import DeltaTable
from pyspark.sql import functions as F, types as T, Window

# spark là SparkSession đã được cấu hình cho Delta Lake.
spark.conf.set("spark.sql.session.timeZone", "UTC")

root = str(Path("./lakehouse-capstone-run-001").resolve())
paths = {name: f"{root}/{name}" for name in
         ["bronze", "silver", "quarantine", "gold"]}

# Chọn tên run mới nếu thư mục đã tồn tại. Không xóa để "reset".
if Path(root).exists():
    raise RuntimeError("Thư mục thực hành đã tồn tại; hãy chọn run mới.")

bronze_schema = T.StructType([
    T.StructField("event_id", T.StringType(), False),
    T.StructField("batch_id", T.StringType(), False),
    T.StructField("schema_version", T.IntegerType(), False),
    T.StructField("payload_json", T.StringType(), False),
    T.StructField("ingested_at", T.TimestampType(), False),
])

silver_v1_schema = T.StructType([
    T.StructField("order_id", T.StringType(), False),
    T.StructField("order_seq", T.LongType(), False),
    T.StructField("customer_id", T.StringType(), False),
    T.StructField("amount_minor", T.LongType(), False),
    T.StructField("currency", T.StringType(), False),
    T.StructField("status", T.StringType(), False),
    T.StructField("updated_at", T.TimestampType(), False),
    T.StructField("event_id", T.StringType(), False),
    T.StructField("bronze_version", T.LongType(), False),
    T.StructField("contract_version", T.IntegerType(), False),
])
parsed_schema = T.StructType(silver_v1_schema.fields + [
    T.StructField("shipping_country", T.StringType(), True)
])
quarantine_schema = T.StructType([
    T.StructField("event_id", T.StringType(), False),
    T.StructField("batch_id", T.StringType(), False),
    T.StructField("payload_json", T.StringType(), False),
    T.StructField("reason", T.StringType(), False),
    T.StructField("bronze_version", T.LongType(), False),
])

for name, schema in [
    ("bronze", bronze_schema),
    ("silver", silver_v1_schema),
    ("quarantine", quarantine_schema),
]:
    (spark.createDataFrame([], schema).write.format("delta")
         .mode("errorifexists").save(paths[name]))

def latest_version(name):
    return int(DeltaTable.forPath(spark, paths[name])
               .history(1).select("version").first()["version"])

def snapshot(name, version=None):
    reader = spark.read.format("delta")
    if version is not None:
        reader = reader.option("versionAsOf", int(version))
    return reader.load(paths[name])
```

`root` là đường dẫn cục bộ cho Spark chạy trên cùng máy. Với cluster nhiều máy, dùng một kho dùng chung và URI phù hợp, không dùng đường dẫn ổ đĩa riêng của driver.

Các ràng buộc `nullable=False` trong schema DataFrame hỗ trợ tạo dữ liệu đúng trong lab, nhưng không thay cho toàn bộ kiểm tra hợp đồng hay quyền ghi của hệ thống thật.

## 7. Tạo dữ liệu và tiếp nhận Bronze

### 7.1. Dữ liệu có thể tái lập

```python
def order(oid, seq, customer, amount, status, updated, country=None, v2=False):
    payload = {
        "order_id": oid, "order_seq": seq, "customer_id": customer,
        "amount_minor": amount, "currency": "VND", "status": status,
        "updated_at": updated,
    }
    if v2:
        payload["shipping_country"] = country
    return payload

b001 = [
    ("E001", order("O101", 1, "C01", 100000, "PAID",
                   "2026-01-01T08:00:00Z")),
    ("E002", order("O102", 1, "C02", 200000, "PAID",
                   "2026-01-01T08:05:00Z")),
    ("E003", order("O103", 1, "C03", 150000, "PENDING",
                   "2026-01-01T08:10:00Z")),
]
b002 = [
    ("E004", order("O101", 2, "C01", 120000, "PAID",
                   "2026-01-02T08:00:00Z", "VN", True)),
    ("E005", order("O104", 1, "C04", 50000, "PAID",
                   "2026-01-02T08:01:00Z", "VN", True)),
    ("E006", order("O102", 2, "C02", 200000, "CANCELLED",
                   "2026-01-02T08:02:00Z", "VN", True)),
    ("E007", order("O103", 3, "C03", 150000, "PENDING",
                   "2026-01-02T08:03:00Z", "VN", True)),
]
b003 = [
    ("E008", order("O103", 2, "C03", 160000, "PENDING",
                   "2026-01-01T20:00:00Z", "VN", True)),
]
b004 = [
    ("E009", order("O105", 1, "C05", "không rõ", "PAID",
                   "2026-01-03T08:00:00Z", "VN", True)),
]
```

### 7.2. Ghi bất biến theo event_id

```python
def ingest(batch_id, schema_version, events):
    ids = [eid for eid, _ in events]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("Lô phải có event_id duy nhất và không rỗng.")

    now = datetime.now(timezone.utc)
    rows = [(eid, batch_id, schema_version,
             json.dumps(payload, ensure_ascii=False, sort_keys=True,
                        separators=(",", ":")), now)
            for eid, payload in events]
    incoming = spark.createDataFrame(rows, bronze_schema)
    existing = snapshot("bronze")

    conflict = (
        incoming.alias("s").join(existing.alias("t"), "event_id")
        .filter(
            (F.col("s.schema_version") != F.col("t.schema_version")) |
            (F.col("s.payload_json") != F.col("t.payload_json"))
        )
    )
    if conflict.limit(1).count():
        raise ValueError("EVENT_ID_CONFLICT: cùng ID nhưng nội dung khác.")

    (DeltaTable.forPath(spark, paths["bronze"]).alias("t")
        .merge(incoming.alias("s"), "t.event_id = s.event_id")
        .whenNotMatchedInsertAll()
        .execute())
    return ids
```

Chuỗi JSON được chuẩn hóa cách sắp xếp khóa để việc so sánh payload của lab không bị ảnh hưởng bởi thứ tự khóa. `batch_id` và `ingested_at` của lần nhận đầu tiên được giữ nguyên khi chạy lại.

Đây là minh họa **một writer có điều phối**. Check xung đột rồi MERGE không phải một giao dịch kiểm tra-ghi chung; nếu nhiều writer có thể đồng thời đưa cùng ID với payload khác, cần phân vùng ownership hoặc cơ chế tuần tự hóa theo khóa, cùng kiểm tra sau commit. Không tuyên bố đạt ràng buộc duy nhất chỉ nhờ phép MERGE.

## 8. Gate hợp đồng, cách ly và cập nhật Silver

### 8.1. Kiểm tra kiểu trước khi ép kiểu

Không dùng `cast(...)` rồi `fillna(0)` cho trường tiền: điều đó biến lỗi thành một số tiền có vẻ hợp lệ.

Lab đọc vài envelope về driver để minh họa rõ quy tắc. Với dữ liệu lớn, chuyển logic sang biến đổi phân tán hoặc bộ kiểm tra schema, tránh đưa cả lô về driver. Giữ nguyên ý nghĩa lỗi và quy tắc từ chối.

```python
required = {
    "order_id", "order_seq", "customer_id", "amount_minor",
    "currency", "status", "updated_at",
}

def validate_payload(envelope, bronze_version):
    d = json.loads(envelope["payload_json"])
    version = envelope["schema_version"]
    if not isinstance(d, dict):
        raise ValueError("PAYLOAD_NOT_OBJECT")
    if version not in (1, 2):
        raise ValueError("UNKNOWN_CONTRACT")
    allowed = required | ({"shipping_country"} if version == 2 else set())
    if required - set(d):
        raise ValueError("MISSING_REQUIRED_FIELD")
    if set(d) - allowed:
        raise ValueError("UNAPPROVED_FIELD")
    for field in ("order_id", "customer_id"):
        if not isinstance(d[field], str) or not d[field].strip():
            raise ValueError(f"INVALID_{field.upper()}")
    for field in ("order_seq", "amount_minor"):
        # bool cũng là subclass của int trong Python: phải loại rõ ràng.
        value = d[field]
        if type(value) is not int:
            raise ValueError(f"TYPE_{field.upper()}")
        if value < (1 if field == "order_seq" else 0):
            raise ValueError(f"RANGE_{field.upper()}")
        if value > 9223372036854775807:
            raise ValueError(f"OVERFLOW_{field.upper()}")
    if d["currency"] != "VND":
        raise ValueError("UNSUPPORTED_CURRENCY")
    if d["status"] not in ("PENDING", "PAID", "CANCELLED"):
        raise ValueError("INVALID_STATUS")
    if not isinstance(d["updated_at"], str):
        raise ValueError("TYPE_UPDATED_AT")
    try:
        updated = datetime.fromisoformat(d["updated_at"].replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("INVALID_UPDATED_AT")
    if updated.tzinfo is None:
        raise ValueError("MISSING_TIMEZONE")
    country = d.get("shipping_country")
    if country is not None and (
        not isinstance(country, str) or re.fullmatch("[A-Z]{2}", country) is None
    ):
        raise ValueError("INVALID_SHIPPING_COUNTRY")
    return (
        d["order_id"], d["order_seq"], d["customer_id"], d["amount_minor"],
        d["currency"], d["status"], updated.astimezone(timezone.utc),
        envelope["event_id"], bronze_version, version, country,
    )
```

Không coi chuỗi hai chữ cái là chứng nhận địa chỉ hợp lệ. Nó chỉ là quy tắc định dạng của hợp đồng học tập. Hệ thống thật có thể cần danh mục quốc gia được quản lý và kiểm tra quan hệ tham chiếu.

### 8.2. Xử lý một tập sự kiện đã tiếp nhận

```python
def process_events(event_ids, approved_contract):
    bronze_version = latest_version("bronze")
    source = snapshot("bronze", bronze_version).filter(
        F.col("event_id").isin(event_ids)
    )
    envelopes = [r.asDict() for r in source.collect()]  # Chỉ dùng cho lab.
    target_columns = snapshot("silver").columns

    # Hợp đồng chưa duyệt là blocker cấp lô, không âm thầm bỏ trường.
    if any(r["schema_version"] > approved_contract for r in envelopes):
        raise RuntimeError("CONTRACT_NOT_APPROVED")
    if any(r["schema_version"] == 2 for r in envelopes):
        if "shipping_country" not in target_columns:
            raise RuntimeError("TARGET_SCHEMA_NOT_MIGRATED")

    good, bad = [], []
    for r in envelopes:
        try:
            good.append(validate_payload(r, bronze_version))
        except (ValueError, TypeError) as exc:
            bad.append((r["event_id"], r["batch_id"], r["payload_json"],
                        str(exc), bronze_version))

    if bad:
        rejected = spark.createDataFrame(bad, quarantine_schema)
        (DeltaTable.forPath(spark, paths["quarantine"]).alias("t")
            .merge(rejected.alias("s"), "t.event_id = s.event_id")
            .whenNotMatchedInsertAll().execute())

    if good:
        candidates = spark.createDataFrame(good, parsed_schema)
        duplicate_seq = (candidates.groupBy("order_id", "order_seq")
                         .count().filter("count > 1"))
        if duplicate_seq.limit(1).count():
            raise RuntimeError("AMBIGUOUS_SOURCE_ORDER_SEQUENCE")

        # Một thay đổi phải có một ID; cùng seq khác ID là xung đột.
        seq_conflict = (
            candidates.alias("s").join(snapshot("silver").alias("t"), "order_id")
            .filter((F.col("s.order_seq") == F.col("t.order_seq")) &
                    (F.col("s.event_id") != F.col("t.event_id")))
        )
        if seq_conflict.limit(1).count():
            raise RuntimeError("CURRENT_ORDER_SEQUENCE_CONFLICT")

        # Mỗi khóa chỉ còn một dòng nguồn trước MERGE.
        window = Window.partitionBy("order_id").orderBy(F.desc("order_seq"))
        newest = (candidates.withColumn("_rn", F.row_number().over(window))
                  .filter("_rn = 1").drop("_rn")
                  .select(*target_columns))
        updates = {c: f"s.{c}" for c in target_columns}
        (DeltaTable.forPath(spark, paths["silver"]).alias("t")
            .merge(newest.alias("s"), "t.order_id = s.order_id")
            .whenMatchedUpdate(
                condition="s.order_seq > t.order_seq", set=updates)
            .whenNotMatchedInsert(values=updates)
            .execute())
    return {
        "bronze_version": bronze_version,
        "silver_version": latest_version("silver"),
        "valid_events": len(good),
        "rejected_events": len(bad),
    }
```

Điểm giới hạn có chủ ý: code phát hiện xung đột seq trong lô và với **trạng thái hiện tại**. Nó chưa kiểm tra một seq cũ có bị producer phát lại dưới ID khác và nội dung khác với lịch sử hay không. Bản triển khai đầy đủ cần thêm kiểm tra tính duy nhất `order_id, order_seq` trên sổ sự kiện hợp lệ, không chỉ trên Silver hiện tại. E008 trong đề là một thay đổi cũ chưa từng nhận trước đó, không phải bản sửa nội dung của E003.

`valid_events` không phải số dòng Silver được cập nhật: một sự kiện hợp lệ nhưng đến muộn có thể không thay đổi bảng. Tách riêng số sự kiện tiếp nhận, số bị loại, số đến muộn, số insert và số update khi xây phần quan sát vận hành.

## 9. Chạy v1, duyệt v2 và kiểm tra lịch sử

### 9.1. Trạng thái ban đầu

```python
ids1 = ingest("B001", 1, b001)
run1 = process_events(ids1, approved_contract=1)
v_before_change = run1["silver_version"]

assert snapshot("silver").count() == 3
assert (snapshot("silver").filter("status = 'PAID'")
        .agg(F.sum("amount_minor")).first()[0]) == 300000
assert "shipping_country" not in snapshot("silver").columns

DeltaTable.forPath(spark, paths["silver"]).history().select(
    "version", "timestamp", "operation"
).show(truncate=False)
```

Lưu `v_before_change` vào manifest hoặc báo cáo. Không giả định nó luôn là 1: tạo bảng, migration và các lần ghi khác đều có thể ảnh hưởng số phiên bản.

### 9.2. Chứng minh gate trước migration

```python
ids2 = ingest("B002", 2, b002)
try:
    process_events(ids2, approved_contract=1)
    raise AssertionError("Lẽ ra phải bị chặn bởi hợp đồng.")
except RuntimeError as exc:
    assert str(exc) == "CONTRACT_NOT_APPROVED"

assert latest_version("silver") == v_before_change
```

B002 đã nằm trong Bronze, nhưng chưa có quyền đi vào Silver. Trong manifest, lô ở trạng thái `BLOCKED_SCHEMA`, không phải thành công chỉ vì tiếp nhận xong.

### 9.3. Thực hiện migration được duyệt

Trước khi chạy DDL, người thực hiện cần có bản thay đổi hợp đồng: chủ sở hữu, ý nghĩa cột, nullable, consumer bị ảnh hưởng và cách quay lui. Trong lab, việc bạn xác nhận các điều này là bước phê duyệt.

```python
spark.sql(
    f"ALTER TABLE delta.`{paths['silver']}` "
    "ADD COLUMNS (shipping_country STRING)"
)
v_after_schema = latest_version("silver")

# Các dòng cũ không tự có giá trị quốc gia.
assert (snapshot("silver", v_after_schema)
        .filter(F.col("shipping_country").isNotNull()).count()) == 0

run2 = process_events(ids2, approved_contract=2)
v_after_change = run2["silver_version"]
current = snapshot("silver", v_after_change)

assert current.count() == 4
assert (current.filter("order_id = 'O101'")
        .select("amount_minor").first()[0]) == 120000
assert (current.filter("order_id = 'O102'")
        .select("status").first()[0]) == "CANCELLED"
assert (current.filter("status = 'PAID'")
        .agg(F.sum("amount_minor")).first()[0]) == 170000
```

Sự kiện v2 có đầy đủ trạng thái, nên O101, O102 và O103 nhận quốc gia từ các sự kiện tương ứng. Đây không phải thao tác tự suy đoán hoặc tự backfill quốc gia cho mọi dòng cũ.

### 9.4. Time travel phải dùng phiên bản đã ghi nhận

```python
old = snapshot("silver", v_before_change)
new = snapshot("silver", v_after_change)

assert old.count() == 3
assert "shipping_country" not in old.columns
assert (old.filter("order_id = 'O101'")
        .select("amount_minor").first()[0]) == 100000

assert "shipping_country" in new.columns
assert (new.filter("order_id = 'O101'")
        .select("amount_minor").first()[0]) == 120000
```

Snapshot cũ có schema cũ. Nếu một truy vấn tham chiếu `shipping_country` khi đọc phiên bản trước migration, lỗi “không có cột” là hợp lý. Để so sánh hai snapshot, chủ động chuẩn hóa cột, ví dụ thêm `NULL AS shipping_country` cho phía cũ; không sửa snapshot cũ để làm phép so sánh.

Dùng version cho bằng chứng tái lập vì nó xác định commit cụ thể. Nếu dùng timestamp, phải làm rõ múi giờ và cách ánh xạ thời điểm sang commit; không coi timestamp nghiệp vụ trong từng dòng là timestamp commit của bảng.

## 10. Thử lỗi, chạy lại và xây Gold

### 10.1. Sự kiện đến muộn không làm lùi trạng thái

```python
before_late = snapshot("silver").orderBy("order_id").collect()
ids3 = ingest("B003", 2, b003)
run3 = process_events(ids3, approved_contract=2)
after_late = snapshot("silver").orderBy("order_id").collect()

assert before_late == after_late
assert (snapshot("silver").filter("order_id = 'O103'")
        .select("order_seq").first()[0]) == 3
```

Không yêu cầu số phiên bản bảng phải giữ nguyên sau một lệnh MERGE không thay đổi nội dung. Một thao tác không làm đổi dòng vẫn có thể để lại commit hoặc thông tin vận hành tùy thực thi. Kiểm tra idempotency bằng **trạng thái dữ liệu**, không bằng giả định “không có version mới”.

### 10.2. Sai kiểu bị cách ly, không thành đơn hàng mới

```python
ids4 = ingest("B004", 2, b004)
run4 = process_events(ids4, approved_contract=2)

assert run4["valid_events"] == 0
assert run4["rejected_events"] == 1
assert snapshot("silver").filter("order_id = 'O105'").count() == 0
assert snapshot("quarantine").count() == 1
assert (snapshot("quarantine").select("reason").first()[0]
        == "TYPE_AMOUNT_MINOR")
```

Bài thực hành cho phép tiếp tục với phần hợp lệ và đánh dấu lô có dòng bị loại. Sản phẩm tài chính hoặc báo cáo yêu cầu đầy đủ có thể phải chặn công bố cả lô khi chỉ một dòng sai. Chính sách công bố phải tách biệt với việc lưu dòng lỗi.

### 10.3. Chạy lại cùng đầu vào

```python
before_replay = snapshot("silver").orderBy("order_id").collect()
ingest("B002", 2, b002)
process_events(ids2, approved_contract=2)
ingest("B004", 2, b004)
process_events(ids4, approved_contract=2)

assert snapshot("bronze").count() == 9
assert snapshot("quarantine").count() == 1
assert snapshot("silver").orderBy("order_id").collect() == before_replay
```

Replay B002 không được ghi đè những thay đổi mới hơn nếu sau này có seq cao hơn. Replay B004 cũng không được sinh thêm bản sao trong quarantine.

### 10.4. Gold đọc một snapshot Silver cố định

```python
def build_gold(silver_version):
    source = snapshot("silver", silver_version)
    gold = (
        source.filter(F.col("status") == "PAID")
        .groupBy("currency")
        .agg(F.count("*").alias("paid_order_count"),
             F.sum("amount_minor").alias("paid_amount_minor"))
        .withColumn("silver_version", F.lit(silver_version).cast("long"))
    )
    # Gold là bảng đầu ra nhỏ, được tính lại toàn bộ trong lab.
    gold.write.format("delta").mode("overwrite").save(paths["gold"])
    return latest_version("gold")

published_silver_version = latest_version("silver")
published_gold_version = build_gold(published_silver_version)
g = snapshot("gold", published_gold_version).first()

assert g["currency"] == "VND"
assert g["paid_order_count"] == 2
assert g["paid_amount_minor"] == 170000
assert g["silver_version"] == published_silver_version
```

Không cộng tổng theo `shipping_country` rồi vô tình so sánh với một báo cáo cũ chưa có quốc gia. Nếu mở rộng chiều phân tích, phải quy định ý nghĩa của nhóm `NULL` và chiến lược backfill.

## 11. Điều phối, chất lượng và lineage

### 11.1. DAG đề xuất

```text
nhận_manifest
  -> ingest_bronze
  -> kiểm_tra_hợp_đồng
  -> validate_và_quarantine
  -> merge_silver
  -> kiểm_tra_silver
  -> build_gold_từ_silver_version
  -> kiểm_tra_gold
  -> công_bố_manifest
```

Không cần triển khai một scheduler để hoàn thành lab, nhưng phải mô tả retry:

- Ingest lỗi trước commit: chạy lại cùng ID và payload.
- Bronze đã commit, Silver lỗi: đọc lại các event ID của lô từ Bronze, không tạo ID ngẫu nhiên mới.
- Silver đã commit, Gold lỗi: dùng đúng phiên bản Silver đã ghi nhận, rồi xây lại Gold.
- Schema chưa duyệt: dừng ở gate; không retry vô hạn và không bật tự động thay schema để né lỗi.
- Xung đột `event_id` hoặc `order_seq`: dừng để điều tra; không chọn ngẫu nhiên một dòng.

Lab dùng list Python làm đầu vào để minh họa. Khi đưa vào vận hành, lưu manifest bền vững trước khi nhận dữ liệu; không phụ thuộc vào biến còn nằm trong bộ nhớ notebook.

### 11.2. Manifest tối thiểu

| Trường | Nội dung cần ghi |
|---|---|
| `run_id`, `batch_id` | Định danh lần chạy và lô nguồn |
| `contract_version`, `code_version` | Hợp đồng được duyệt và phiên bản mã |
| `bronze_version` | Snapshot chứa các sự kiện đã đọc |
| `silver_version`, `gold_version` | Snapshot đầu ra đã kiểm tra |
| `received_events`, `valid_events`, `rejected_events` | Đếm sự kiện theo từng giai đoạn |
| `quality_status`, `publish_status` | Kết quả kiểm tra và quyết định công bố |
| `started_at`, `finished_at`, `error_code` | Dấu vết vận hành |

Đường dẫn hoặc tên bảng cũng phải đi cùng version; version đơn lẻ không định danh được một snapshot.

Một cách công bố là cập nhật “con trỏ phiên bản đã duyệt” trong manifest. Consumer chỉ đọc các version được chỉ định. Nếu consumer luôn đọc bảng mới nhất bất chấp manifest, cơ chế đó không bảo vệ được consumer trước đầu ra chưa kiểm tra. Với yêu cầu chặt hơn, dùng bảng staging/candidate rồi phát hành qua lớp truy cập được kiểm soát.

### 11.3. Bộ kiểm tra bắt buộc

- **Uniqueness:** `count(*) = count(distinct order_id)` trên Silver.
- **Not null và miền giá trị:** khóa, tiền tệ, seq và trạng thái hợp lệ; không coi schema nullable là bộ kiểm tra duy nhất.
- **Reconciliation:** sau toàn bộ đề, Bronze có 9 event ID; 1 bị cách ly; 8 hợp lệ, trong đó 1 đến muộn và không thay đổi Silver. Silver chỉ có 4 đơn vì nhiều sự kiện thuộc cùng đơn.
- **Freshness:** ghi độ trễ từ nhận sự kiện đến công bố. Một event cũ đến muộn không đồng nghĩa hệ thống vừa ngừng xử lý.
- **Snapshot:** phiên bản trước migration có 3 đơn, tổng PAID 300000; sau B002 có 4 đơn, tổng PAID 170000.
- **Replay:** số lượng Bronze/Quarantine và toàn bộ nội dung Silver không đổi khi chạy lại.
- **Consumer contract:** reader v1 chỉ chọn danh sách cột v1 vẫn hoạt động; reader v2 đọc được cột quốc gia ở snapshot mới.

Nếu dùng dbt cho lớp tiêu thụ, chọn adapter hỗ trợ nền tảng của bạn và khai báo các test khóa, null, accepted values cùng kiểm tra tổng hợp. Không giả định mọi adapter dbt đều hỗ trợ trực tiếp cùng một Delta catalog.

## 12. Retention, phục hồi và thay đổi không tương thích

### 12.1. Time travel không có thời hạn vô tận

Đọc một snapshot cần cả thông tin log cần thiết và các file dữ liệu mà snapshot đó tham chiếu. History còn hiện tên commit không bảo đảm mọi file của snapshot vẫn còn.

Chính sách retention phải được thiết kế theo:

- Cửa sổ cần đọc lại hoặc quay lui.
- Thời lượng tối đa của reader và tác vụ streaming đang chạy.
- Độ trễ đến muộn và thời hạn tái xử lý được cam kết.
- Dung lượng lưu trữ, yêu cầu lưu giữ và quyền xóa dữ liệu.

Các thao tác dọn file cũ như VACUUM có thể làm mất khả năng đọc snapshot cũ khi file liên quan bị xóa. Không tắt kiểm tra an toàn retention để làm bài; không chạy dọn file với retention bằng 0. Bài này **không yêu cầu chạy VACUUM**.

Lập chính sách sao lưu riêng, bao gồm dữ liệu, log và metadata cần thiết. Sao chép riêng vài file Parquet đang thấy trong thư mục không tạo thành một bản sao lưu lakehouse có thể phục hồi đáng tin cậy.

### 12.2. Diễn tập phục hồi an toàn

Thay vì ghi đè Silver hiện tại để “thử rollback”:

1. Chọn `v_before_change` đã lưu trong manifest.
2. Đọc snapshot và ghi sang một bảng phục hồi mới trong sandbox.
3. Đối chiếu số dòng, schema, tổng tiền và truy vấn mẫu.
4. Xác minh consumer cũ dùng được đầu ra đó.
5. Ghi biên bản phục hồi, thời gian thực hiện và giới hạn retention.

Khôi phục nội dung từ một snapshot cũ không có nghĩa lịch sử commit bị tua ngược hoặc bị xóa. Nếu dùng thao tác RESTORE trong nền tảng hỗ trợ, hiểu rõ đó là một thay đổi mới của bảng, có thể tác động đến các consumer gia tăng. Không áp dụng trực tiếp lên bảng thật trong bài thực hành.

### 12.3. Nếu producer muốn đổi amount_minor thành chuỗi

Không đổi cả cột Silver thành chuỗi để “nhận được mọi thứ”. Yêu cầu chủ dữ liệu xác định:

- Đây là lỗi nguồn hay một mô hình tiền mới?
- Chuỗi có phải biểu diễn số, có dấu phân cách và đơn vị gì?
- Có giá trị không thể chuyển đổi hay không?
- Consumer nào dùng phép tính số học?
- Có cần tạo trường mới và giai đoạn song song không?

Nếu chấp thuận hợp đồng mới, migration phải có kiểm thử chuyển đổi, kiểm tra tràn số, thống kê dòng không chuyển được và kế hoạch quay lui. `overwriteSchema` hoặc tự merge schema không thay thế việc thống nhất ý nghĩa nghiệp vụ.

## 13. Bài nộp

Nộp một bộ kết quả có thể tái lập gồm:

1. Sơ đồ Bronze–Silver–Gold, khóa từng bảng và các bất biến.
2. Mã tạo dữ liệu, ingest, gate, MERGE và kiểm tra của lab.
3. Hợp đồng v1/v2 cùng bản ghi phê duyệt cột mới.
4. Bảng manifest ghi rõ version của từng bảng; không chỉ chụp ảnh “chạy thành công”.
5. Bằng chứng snapshot trước/sau, late event, bad type và replay.
6. Runbook xử lý lô bị chặn, lỗi sau commit Silver và tình huống hết cửa sổ time travel.
7. Danh sách giới hạn: một writer, dữ liệu nhỏ đọc về driver, chưa có CDC delete và chưa kiểm tra toàn bộ lịch sử seq.

### Tự đối chiếu kết quả

| Mốc | Bronze | Silver | Quarantine | Tổng PAID |
|---|---:|---:|---:|---:|
| Sau B001 | 3 | 3 | 0 | 300000 VND |
| B002 đã ingest, chưa duyệt | 7 | 3 | 0 | 300000 VND |
| Sau duyệt và xử lý B002 | 7 | 4 | 0 | 170000 VND |
| Sau B003 đến muộn | 8 | 4 | 0 | 170000 VND |
| Sau B004 sai kiểu | 9 | 4 | 1 | 170000 VND |
| Sau replay B002 và B004 | 9 | 4 | 1 | 170000 VND |

Chỉ tính đạt khi mọi mốc có bằng chứng kiểm tra. Không lấy số lượng commit cụ thể làm đáp án; số commit có thể khác theo cách tạo bảng và thực thi.

## 14. Câu hỏi phản biện

1. Vì sao Bronze lưu payload dưới dạng chuỗi thay vì ép ngay schema Silver?
2. Nếu E008 được áp dụng vô điều kiện, bất biến nào bị phá vỡ dù tổng PAID có thể không đổi?
3. Vì sao ba lần ghi thành công vào Bronze, Silver và Gold chưa tạo thành một giao dịch chung?
4. Snapshot trước migration có dùng được cho truy vấn chọn cột mới không? Cần lớp tương thích nào?
5. Nếu chỉ thấy commit trong history nhưng không đọc được dữ liệu, bạn sẽ kiểm tra điều gì?
6. Muốn biến Silver thành SCD Type 2, cần thêm khóa, khoảng hiệu lực và chính sách sự kiện đến muộn nào?
7. Nếu hai writer cùng nhận một event ID với payload khác nhau, đoạn kiểm tra trước MERGE còn thiếu bảo đảm gì?

**Kết luận:** giá trị của lakehouse không nằm ở việc đặt file trên một kho lưu trữ, mà ở khả năng biến dữ liệu thành các trạng thái có kiểm soát. Lịch sử bảng giúp tái lập trạng thái kỹ thuật; hợp đồng schema giữ ý nghĩa dữ liệu; kiểm tra, lineage và quy trình công bố giúp các trạng thái đó trở thành đầu ra đáng tin cậy.

