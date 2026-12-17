# Thiết lập kiểm tra contract tại nguồn và điểm tiếp nhận

Trong chương **Hợp đồng dữ liệu** (*data contracts*) của module **DATA_ENGINEERING**, một contract xác định dữ liệu mà bên tạo (*producer*) cam kết cung cấp và những điều kiện mà bên nhận (*consumer*) có thể dựa vào. Để contract có hiệu lực, cần **kiểm tra ở cả hai đầu**: trước khi dữ liệu rời nguồn và khi dữ liệu đi vào hệ thống tiếp nhận. Chỉ lưu bản đặc tả contract mà không chạy kiểm tra thực tế sẽ không ngăn được sự cố dữ liệu.

Bài học áp dụng cho kiến trúc kho dữ liệu và lakehouse, ingestion theo lô hoặc thời gian thực, các phép biến đổi bằng dbt/Spark, hệ điều phối và công việc DataOps. Ví dụ xuyên suốt là luồng sự kiện tạo đơn hàng từ ứng dụng thanh toán đến các bảng phân tích.

**Kết quả học tập:** người học có thể định nghĩa contract có thể kiểm chứng; triển khai kiểm tra tại producer và ingestion; phân luồng bản ghi hợp lệ/không hợp lệ; phân biệt lỗi dữ liệu với lỗi hạ tầng; lập kiểm thử, giám sát và quy trình thay đổi phiên bản contract.

## 1. Hai điểm kiểm tra bảo vệ những điều gì?

Giả sử ứng dụng `checkout` phát sự kiện `order.created`. Một job streaming đọc sự kiện và ghi vào khu vực *bronze* của lakehouse, sau đó biến đổi thành bảng *silver* dùng để tổng hợp doanh thu.

```mermaid
flowchart LR
    P["Ứng dụng checkout<br/>Producer"] --> G1{"Gate 1<br/>Kiểm tra tại nguồn"}
    G1 -- "Hợp lệ" --> T["Topic / API / file<br/>Vận chuyển"]
    G1 -- "Không hợp lệ" --> E1["Chặn phát hành<br/>và báo lỗi nguồn"]
    T --> R["Điểm tiếp nhận<br/>Consumer / ingestion"]
    R --> RAW["Bronze/raw + metadata<br/>Lưu để truy vết"]
    RAW --> G2{"Gate 2<br/>Kiểm tra tiếp nhận"}
    G2 -- "Hợp lệ" --> S["Silver / trusted<br/>Dữ liệu được công bố"]
    G2 -- "Không hợp lệ" --> Q["Quarantine / DLQ<br/>Theo dõi & xử lý"]
    S --> D["dbt / Spark / BI"]
    Q --> FIX["Sửa nguyên nhân<br/>và replay có kiểm soát"]
```

- **Gate tại nguồn:** chặn bản ghi sai trước khi phát, phát hiện lỗi ở gần nơi có thể sửa nhất và giảm chi phí xử lý về sau. Đây là nơi producer kiểm soát dữ liệu và quy tắc nghiệp vụ.
- **Gate tại điểm tiếp nhận:** bảo vệ consumer khi có producer cũ, triển khai chưa đồng bộ, dữ liệu bị biến đổi trên đường đi, schema chưa được phê duyệt hoặc nguồn ngoài không có khả năng kiểm tra.
- **Khu vực raw:** giữ payload và metadata phục vụ đối chiếu, replay và điều tra theo chính sách bảo mật/lưu trữ; **raw không mặc nhiên là dữ liệu đã đạt contract**.
- **Vùng trusted:** chỉ nhận bản ghi vượt qua các bước kiểm tra đã định nghĩa và có cơ chế xử lý trùng lặp đúng với nghiệp vụ.

Hai gate có thể dùng chung một **phiên bản đặc tả contract** nhưng khác trách nhiệm: producer xác minh trước khi phát; consumer xác minh lại dữ liệu nhận thực tế, tính tương thích với khả năng xử lý của mình và điều kiện vận hành tại đích.

| Phạm vi kiểm tra | Tại nguồn | Tại điểm tiếp nhận |
| --- | --- | --- |
| Schema: tên trường, kiểu, required, null, định dạng | Chặn dữ liệu sai trước khi gửi | Kiểm tra payload thực nhận và phiên bản |
| Quy tắc nghiệp vụ | Xác thực quy tắc mà producer nắm rõ | Xác minh các bất biến quan trọng cho consumer |
| Phiên bản và tương thích | Kiểm tra schema trước khi phát hành | Chỉ nhận phiên bản mà consumer hỗ trợ |
| Độ mới, thứ tự, trùng bản ghi | Gắn event ID, timestamp, correlation ID | Đo độ trễ, phát hiện/reconcile bản ghi lặp |
| Xử lý sai phạm | Không phát hoặc giữ ở lỗi nguồn | Quarantine/DLQ, cảnh báo, không đưa vào trusted |
| Trách nhiệm | Producer owner, nhóm phát triển nguồn | Data platform/consumer owner, nhóm vận hành ingestion |

Một kiểm tra schema **không thay thế** kiểm tra chất lượng dữ liệu: JSON có thể đúng kiểu và đầy đủ trường nhưng chứa `order_id` lặp, thời điểm bất hợp lý hoặc giá trị tổng tiền sai.

## 2. Xây dựng contract đủ rõ để hai đầu cùng thực thi

### 2.1. Các thành phần của contract

| Thành phần | Câu hỏi cần trả lời |
| --- | --- |
| Định danh và version | Đây là dataset/event nào, version nào, nơi lưu đặc tả chuẩn ở đâu? |
| Owner và người dùng | Ai chịu trách nhiệm sửa dữ liệu? Consumer nào phụ thuộc và nhận thông báo? |
| Schema | Trường bắt buộc, kiểu, nullability, format, miền giá trị là gì? |
| Ngữ nghĩa | Đơn vị, múi giờ, ý nghĩa khóa, điều kiện trùng lặp, quy tắc hoàn/hủy là gì? |
| Giao nhận | Batch hay streaming, tần suất, timeout, thời gian chậm tối đa, khóa idempotency? |
| Chất lượng | Tỷ lệ null, khóa duy nhất, tính tham chiếu, ngưỡng cho phép và cửa sổ đo? |
| Bảo mật | Có PII không, masking, truy cập quarantine, thời hạn giữ dữ liệu? |
| Vòng đời | Quy trình thay đổi contract, thời hạn hỗ trợ version cũ, cách xử lý vi phạm? |

Phải ghi rõ liệu một quy tắc là **bắt buộc để nhận từng bản ghi** hay **SLO đo theo lô/cửa sổ thời gian**. Ví dụ `total_amount_vnd > 0` có thể kiểm tra từng sự kiện; tỷ lệ sự kiện đến muộn cần tính trên nhiều sự kiện và theo dõi trong một khoảng thời gian.

### 2.2. Ví dụ contract cho sự kiện đơn hàng

Giả định contract `order.created.v1` chỉ mô tả **đơn hàng mới có tổng tiền dương**, đơn vị đồng Việt Nam, một sự kiện có mã `event_id` để nhận diện bản ghi khi phát lại. Hoàn tiền, hủy đơn và đơn 0 đồng cần contract hoặc quy tắc riêng, không tự gộp vào ví dụ này.

Payload hợp lệ:

```json
{
  "schema_version": 1,
  "event_id": "evt-1001",
  "order_id": "ORD-001",
  "customer_id": "CUS-019",
  "occurred_at": "2026-12-15T09:15:00+07:00",
  "total_amount_vnd": 250000,
  "currency": "VND"
}
```

Một phần contract có thể được biểu diễn bằng **JSON Schema Draft 2020-12**:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "order.created.v1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version",
    "event_id",
    "order_id",
    "customer_id",
    "occurred_at",
    "total_amount_vnd",
    "currency"
  ],
  "properties": {
    "schema_version": { "const": 1 },
    "event_id": { "type": "string", "minLength": 1 },
    "order_id": { "type": "string", "minLength": 1 },
    "customer_id": { "type": "string", "minLength": 1 },
    "occurred_at": { "type": "string", "format": "date-time" },
    "total_amount_vnd": { "type": "integer", "minimum": 1 },
    "currency": { "const": "VND" }
  }
}
```

Đặc tả trên kiểm tra cấu trúc và những ràng buộc cục bộ. Cần viết thêm quy tắc ngoài schema cho các yếu tố như:

- `event_id` lặp do retry có thể là **cùng một sự kiện phát lại**, cần idempotency; `event_id` trùng nhưng nội dung khác phải được xử lý như xung đột dữ liệu.
- Một `order_id` không được tạo thành hai đơn khác nhau theo quy tắc nghiệp vụ; ràng buộc này cần dữ liệu lịch sử/trạng thái, không kiểm tra được chỉ bằng một payload độc lập.
- `occurred_at` phải nằm trong khoảng thời gian hợp lý so với thời điểm ghi nhận; độ trễ cho phép phụ thuộc thiết kế replay và dữ liệu đến muộn.
- `total_amount_vnd` là **giá trị nguyên theo đơn vị VND**, không tự hiểu là xu hoặc số thập phân; việc đối chiếu tổng tiền cần cùng cách làm tròn và quy tắc giá trị.
- PII, định danh nội bộ và quyền truy cập phải được phân loại riêng trong catalog/contract nghiệp vụ.

**Lưu ý tương thích:** `additionalProperties: false` có chủ ý ngăn trường mới ngoài danh sách. Nếu producer thêm trường tùy chọn, consumer kiểm tra nghiêm theo bản này sẽ từ chối. Chính sách cho phép trường mở rộng hoặc phát hành phiên bản mới phải được thống nhất và thử với consumer thực tế. Trường `format: "date-time"` chỉ được thực thi khi thư viện validation bật hỗ trợ kiểm tra định dạng phù hợp.

## 3. Gate 1 — Kiểm tra ngay tại nguồn

### 3.1. Đặt kiểm tra ở đâu?

Với producer phát Kafka, HTTP hoặc file batch, đặt gate **sau khi tạo payload nghiệp vụ và trước khi gửi/commit xuất dữ liệu**. Một quy trình điển hình:

1. Lấy bản contract đã được duyệt bằng mã định danh/version cố định; không để mỗi service tự diễn giải một bản khác.
2. Chuẩn hóa dữ liệu **theo quy tắc đã công bố**: ví dụ múi giờ RFC 3339 và đơn vị VND, không tự động sửa mất dữ liệu.
3. Chạy kiểm tra schema, quy tắc nghiệp vụ mà producer có thể xác minh và kiểm tra quyền đưa trường vào payload.
4. Khi hợp lệ, phát payload kèm `schema_version`/schema ID, `event_id` và metadata phục vụ truy vết.
5. Khi không hợp lệ, không phát bản ghi vào luồng chính; trả lỗi có mã phân loại, ghi metric và báo owner nguồn. Không log nguyên payload có thông tin nhạy cảm.

Ví dụ Python minh họa cách tái sử dụng JSON Schema đã duyệt:

```python
from jsonschema import Draft202012Validator, FormatChecker

class ContractViolation(Exception):
    pass

def publish_checked(event: dict, contract: dict, send):
    validator = Draft202012Validator(
        contract,
        format_checker=FormatChecker()
    )
    errors = list(validator.iter_errors(event))

    if errors:
        # Chỉ báo số lỗi; tránh ghi payload/PII vào log.
        raise ContractViolation(
            f"order.created.v1: {len(errors)} schema errors"
        )

    # Chèn thêm business validation khi cần.
    # send phải xử lý retry/idempotency theo cơ chế của producer.
    send(event)
```

Ở đây `contract` là nội dung JSON Schema bên trên được nạp từ artifact được quản lý; `send` là hàm phát có sẵn của ứng dụng, không giả định SDK cụ thể. Chương trình thực tế còn cần kiểm tra business rule, xác định lỗi nào có thể retry, và có kiểm thử cho trường hợp schema validator không hỗ trợ `format` do thiếu dependency.

Với hệ thống dùng **schema registry**, nên kiểm tra khả năng đăng ký schema/version và chính sách tương thích trong CI hoặc trước triển khai, rồi kiểm tra payload ở runtime. **Đăng ký schema thành công không đồng nghĩa mọi payload được sinh ra đều hợp lệ.**

### 3.2. Kiểm tra khi phát file batch

Với file từ nguồn bên ngoài, không thể chặn từng bản ghi tại ứng dụng nguồn. Nếu sở hữu quá trình xuất file, kiểm tra trước khi công bố manifest/file hoàn tất:

- Schema file: tên cột, kiểu, thứ tự nếu giao diện phụ thuộc thứ tự, delimiter/encoding và định dạng ngày.
- Tính đầy đủ: số dòng, khóa bắt buộc, null, miền giá trị, kiểm tra tổng (*control totals*) nếu có.
- Tính nguyên vẹn: checksum, kích thước, tên phiên bản, dấu thời gian và trạng thái “upload complete”.
- Tính nguyên tử: chỉ công bố file/manifest sau khi ghi xong; consumer không đọc file đang upload.
- Tính an toàn: phân quyền và mã hóa phù hợp, tránh để dữ liệu nhạy cảm trong thông báo lỗi.

Nếu producer không kiểm soát được, điểm nhận bắt buộc có gate mạnh hơn để ngăn chuyển thẳng vào vùng trusted.

## 4. Gate 2 — Kiểm tra tại điểm tiếp nhận

### 4.1. Chuỗi xử lý khuyến nghị

Ở ingestion, phân biệt ba nhóm lỗi vì mỗi nhóm cần xử lý khác nhau:

| Nhóm lỗi | Ví dụ | Hành động điển hình |
| --- | --- | --- |
| Vi phạm contract chắc chắn | Thiếu `order_id`, `total_amount_vnd = -1`, version không được hỗ trợ | Ghi quarantine bền vững, gắn reason code, cảnh báo nguồn; tránh retry vô hạn |
| Lỗi hạ tầng tạm thời | Registry tạm mất kết nối, object storage timeout | Retry có giới hạn/backoff; không xác nhận xử lý khi dữ liệu chưa được lưu an toàn |
| Chưa thể kết luận | Tham chiếu khách hàng chưa đồng bộ, sự kiện đến muộn hợp lệ | Đưa vào hàng đợi chờ đối soát có TTL/chính sách, không vội coi là sai vĩnh viễn |

Trình tự kiểm tra cụ thể:

1. **Xác minh nguồn gửi:** authentication/authorization, topic hoặc đường dẫn, schema ID/version, encoding và checksum nếu có.
2. **Lưu bằng chứng cần thiết:** raw payload cùng `source_system`, `ingested_at`, partition/offset hoặc file ID, contract version và correlation ID trong kho có kiểm soát.
3. **Parse và schema validation:** xác minh kiểu, trường bắt buộc, giá trị, định dạng và khả năng đọc version. Với schema registry, lấy schema chính xác ứng với ID của payload.
4. **Semantic validation:** đơn vị, cột khóa, miền giá trị, quan hệ tham chiếu, timestamp; những kiểm tra cần dữ liệu khác được thực hiện sau khi có dữ liệu cần thiết.
5. **Deduplication/idempotency:** dùng `event_id` hoặc business key đã định nghĩa; không tạo bản ghi trusted mới mỗi lần replay.
6. **Phân tuyến:** hợp lệ vào trusted; vi phạm không khắc phục tức thì vào quarantine có mã lỗi và đủ metadata; lỗi tạm thời vào retry.
7. **Xác nhận xử lý:** chỉ commit offset/ack/checkpoint theo thiết kế bảo đảm dữ liệu đã được ghi bền vững vào nhánh phù hợp. Phải xét khả năng retry gây ghi trùng nếu sink không idempotent.

Consumer phải **kiểm tra nội dung thực nhận**, kể cả khi producer tuyên bố đã chạy validation. Với streaming, kiểm tra theo từng message hoặc microbatch; với batch, kiểm tra schema trước và đánh giá cả row-level lẫn aggregate-level trước khi publish sang tầng tiêu thụ.

### 4.2. Ví dụ kiểm tra cơ bản với Spark

Giả sử bảng raw `bronze.order_events` có cột `payload` kiểu chuỗi JSON; job Spark đọc từ bảng đó và phân loại bản ghi trước khi ghi vào silver.

```python
from pyspark.sql import functions as F
from pyspark.sql.types import (
    StructType, StructField, StringType, IntegerType, LongType
)

event_schema = StructType([
    StructField("schema_version", IntegerType(), True),
    StructField("event_id", StringType(), True),
    StructField("order_id", StringType(), True),
    StructField("customer_id", StringType(), True),
    StructField("occurred_at", StringType(), True),
    StructField("total_amount_vnd", LongType(), True),
    StructField("currency", StringType(), True)
])

raw = spark.table("bronze.order_events")
parsed = raw.withColumn(
    "event", F.from_json(F.col("payload"), event_schema)
)

basic_valid = (
    F.col("event").isNotNull()
    & (F.col("event.schema_version") == 1)
    & (F.length(F.trim(F.col("event.event_id"))) > 0)
    & (F.length(F.trim(F.col("event.order_id"))) > 0)
    & (F.length(F.trim(F.col("event.customer_id"))) > 0)
    & (F.length(F.trim(F.col("event.occurred_at"))) > 0)
    & (F.col("event.total_amount_vnd") > 0)
    & (F.col("event.currency") == "VND")
)

checked = parsed.withColumn(
    "valid_basic",
    F.coalesce(basic_valid, F.lit(False))
)

accepted_candidates = checked.filter(F.col("valid_basic"))
rejected_candidates = checked.filter(~F.col("valid_basic"))
```

Đây là **bộ lọc sơ bộ**, không phải triển khai đầy đủ JSON Schema: `from_json` có thể bỏ qua trường không khai báo, không xác minh toàn bộ cú pháp RFC 3339, không phát hiện `event_id` trùng giữa các dòng và không đối chiếu business key. Cần chạy validator tương ứng với đặc tả đã duyệt và các phép kiểm tra đa bản ghi trước khi ghi vào trusted. `accepted_candidates` và `rejected_candidates` phải được ghi bằng sink thích hợp, với merge/idempotency hoặc checkpoint đúng cho batch/stream; ví dụ không giả định tất cả engine hỗ trợ cùng ngữ nghĩa ghi.

Trong **dbt**, có thể bổ sung *model contract* và data tests trên các model sau ingestion để bảo vệ cấu trúc bảng cung cấp downstream. Tùy adapter/version, cấu hình `contract.enforced: true` và các `data_tests` có thể kiểm tra kiểu/khóa/giá trị tại tầng biến đổi. Chúng **không thay thế gate kiểm tra payload trước khi dữ liệu được tiếp nhận**. Cần phân biệt kiểm tra `source`, `staging` và `mart` khi thiết kế điểm chạy.

### 4.3. Chứng cứ và dữ liệu quarantine

Bảng quarantine tối thiểu nên có `event_id`, nguồn, thời điểm nhận, contract ID/version, mã lỗi (ví dụ `MISSING_REQUIRED_FIELD`, `UNSUPPORTED_SCHEMA_VERSION`, `SEMANTIC_VIOLATION`), tham chiếu payload raw, trạng thái xử lý và số lần replay. Lưu thời điểm phát sự kiện nếu có để phân biệt độ trễ và lỗi thứ tự.

Không sao chép tùy tiện payload có PII vào log, alert hoặc dashboard; phân quyền và retention của quarantine có thể cần chặt như raw. Cần cơ chế xử lý tận gốc: giao lỗi về producer owner, sửa lỗi, kiểm tra lại dữ liệu đã cách ly, rồi phát lại an toàn theo khóa idempotency. Quarantine không được trở thành nơi lưu vô hạn mà không ai xử lý.

## 5. Kiểm thử contract giữa hai đội

**Test contract tại nguồn** chứng minh producer phát đúng đặc tả; **consumer contract test** chứng minh consumer thực sự đọc được từng trường và version mà ứng dụng cần. Cả hai nên chạy trong CI trước khi hợp nhất và trong môi trường thử nghiệm có thể quan sát.

| Loại kiểm thử | Dữ liệu thử / thay đổi | Kỳ vọng |
| --- | --- | --- |
| Happy path | Event hợp lệ theo `v1` | Source phát thành công, ingestion nhận và công bố một bản ghi |
| Required/type | Thiếu `order_id`, `total_amount_vnd` là chuỗi | Producer chặn; nếu cố gửi trực tiếp, consumer quarantine |
| Business rule | Số tiền `-50000` hoặc currency khác `VND` | Bị từ chối theo contract được công bố |
| Format | Timestamp không đúng định dạng thời điểm | Bộ validator định dạng nhận diện sai phạm |
| Duplicate/replay | Gửi lại chính `event_id` đã nhận | Không nhân đôi sự kiện hiệu lực trong trusted |
| Xung đột | Cùng `event_id` nhưng payload khác | Phát hiện xung đột, không âm thầm ghi đè |
| Version | Producer gửi version mới, consumer chưa hỗ trợ | Gate chặn/quarantine và thông báo tương thích |
| Đứt kết nối | Registry/storage timeout khi đang nhận | Retry có giới hạn; không làm mất bản ghi hoặc xác nhận sai |
| Batch | File thiếu cột, lệch schema, upload dở | Không công bố file/bảng trusted; ghi sự cố và có thể replay |
| Sau biến đổi | Event hợp lệ nhưng `JOIN` làm mất đơn | Data tests/đối soát tại silver/mart phát hiện |

Ví dụ một bản ghi vi phạm contract:

```json
{
  "schema_version": 1,
  "event_id": "evt-1002",
  "order_id": "ORD-002",
  "customer_id": "CUS-020",
  "occurred_at": "2026-12-15T09:20:00+07:00",
  "total_amount_vnd": -50000,
  "currency": "VND"
}
```

Bản ghi trên **sai ở cả hai gate** vì `total_amount_vnd` phải ≥ 1. Nếu producer có gate hoạt động, nó không nên phát bản ghi này. Nếu bản ghi lọt qua (ví dụ producer cũ hoặc nguồn bên ngoài), consumer phải không đưa vào trusted, đồng thời ghi nhận lý do. Sửa bằng cách tự động lấy giá trị tuyệt đối là **sửa nghĩa nghiệp vụ không được phép** nếu chưa có quy tắc và phê duyệt rõ.

Cần chạy các kiểm thử bằng dữ liệu có cả null, kiểu sai, trường bổ sung, ký tự Unicode, trùng ID, thời gian trễ, nhiều version và kích thước payload biên. Trong stream, nên thử cả restart, replay, out-of-order và bản ghi đến trong lúc nâng cấp producer/consumer.

## 6. Thay đổi contract mà không làm ngắt luồng dữ liệu

Thay đổi contract là thay đổi thỏa thuận giữa nhiều thành phần. Một quy trình an toàn:

1. **Đề xuất thay đổi:** lập diff trên schema và ngữ nghĩa; ghi rõ trường thêm/bớt/đổi kiểu/đổi đơn vị, thời điểm dự kiến và consumer liên quan từ lineage.
2. **Đánh giá tương thích thực tế:** thử parser của những consumer đang chạy, logic business và downstream; phân biệt consumer mới có đọc được dữ liệu cũ, consumer cũ có đọc được dữ liệu mới. Không dựa vào tên chính sách `BACKWARD`/`FORWARD` mà không hiểu chiều kiểm tra của registry đang dùng.
3. **Thử trước khi triển khai:** chạy producer tests, consumer tests, kiểm thử dữ liệu đang tồn tại, kiểm thử mixed-version và kiểm tra độ trễ/quarantine.
4. **Triển khai theo giai đoạn:** ưu tiên thay đổi mở rộng tương thích (thêm trường tùy chọn được hỗ trợ) hoặc phát contract `v2` song song; chỉ ngừng `v1` sau khi consumer được chuyển và xác nhận.
5. **Theo dõi, công bố và đóng phiên bản:** quan sát lỗi, mức tiêu thụ version cũ, chất lượng dữ liệu; đưa ngày kết thúc hỗ trợ vào runbook.

Ví dụ cần đổi `total_amount_vnd` từ số nguyên VND sang số thập phân loại tiền khác. Không được đổi ngữ nghĩa ngay trên tên cũ mà giữ version `v1`: hãy tạo trường hoặc event version mới có đơn vị được nêu rõ, triển khai chuyển đổi kiểm chứng được và không để consumer cũ đọc nhầm.

Sơ đồ thời gian chuyển phiên bản:

```text
Giai đoạn 1: producer v1  ───────→ consumer v1
Giai đoạn 2: producer v1 + v2 ────→ consumer v1 + v2 (đo song song)
Giai đoạn 3: producer v2  ───────→ consumer v2 (đã xác nhận)
Giai đoạn 4: ngừng v1 sau thời hạn hỗ trợ, lưu phương án replay phù hợp
```

Ở kiến trúc Kafka/CDC/streaming, kiểm tra đồng bộ cả message schema, chiến lược reader/writer, schema registry, checkpoint/state store và khả năng replay. Với file batch hoặc lakehouse table, cần xem partition, định dạng file, schema evolution và những job chạy lại dữ liệu lịch sử. Thay đổi tương thích ở một chỗ không bảo đảm tương thích ở tất cả chỗ còn lại.

## 7. Giám sát, ngưỡng và phản ứng khi vi phạm

Mọi gate phải xuất tín hiệu quan sát để biết chất lượng nguồn và tình trạng tiếp nhận:

| Metric/nhật ký | Ý nghĩa | Người thường xử lý |
| --- | --- | --- |
| `producer_validation_failures_total` | Số bản ghi bị chặn theo reason code/version | Producer owner |
| `ingestion_received_total` và `ingestion_rejected_total` | Mẫu số và số bị loại ở consumer; tính tỷ lệ theo cửa sổ | Ingestion owner |
| `unknown_schema_version_total` | Producer/consumer triển khai lệch version | Hai bên + contract owner |
| `quarantine_backlog`, `quarantine_oldest_age` | Khối lượng/chậm trễ xử lý lỗi dữ liệu | DataOps/on-call |
| `event_delay_seconds` | Chênh giữa lúc phát và lúc nhận, theo phân vị phù hợp | Producer + ingestion |
| `duplicate_event_total`, `conflicting_event_total` | Replay hợp lệ khác với trùng ID có nội dung xung đột | Consumer + producer |
| Kiểm thử silver/mart | Tính duy nhất, tính đầy đủ, metric, quan hệ tham chiếu | Data quality owner |

Một công thức dễ kiểm tra:

```text
rejection_rate = rejected_records / received_records
```

Ví dụ trong một cửa sổ nhận 10.000 bản ghi và quarantine 12 bản ghi vi phạm contract, `rejection_rate = 12 / 10.000 = 0,12%`. Có thể đặt mức cảnh báo minh họa `> 0,10%`, nhưng ngưỡng thực tế phải dựa trên contract, yêu cầu nghiệp vụ, lưu lượng và thời gian quan sát; dữ liệu tài chính quan trọng có thể cần ngừng công bố ngay khi xuất hiện lỗi nhất định. Phải định nghĩa rõ mẫu số có bao gồm retry/trùng lặp hay không để metric không gây hiểu nhầm.

Một runbook tối thiểu cần trả lời: ai nhận cảnh báo, xem lỗi ở đâu, có được tiếp tục nhận dữ liệu mới không, khi nào cách ly cả batch/topic, cách kiểm tra dữ liệu đã công bố, ai phê duyệt replay và khi nào khôi phục luồng bình thường. Không xử lý lỗi dữ liệu vĩnh viễn bằng retry vô hạn; cũng không bỏ qua lỗi hạ tầng chỉ để dashboard trông “xanh”.

## 8. Bài tập thực hành: hai gate cho `order.created`

Một nhóm có producer `checkout` và job tiếp nhận Spark. Contract `v1` dùng các trường ở mục 2, số tiền bắt buộc là số nguyên VND dương. Ban đầu producer phát 3 sự kiện trong cùng một lô kiểm thử:

| Event | `event_id` | `total_amount_vnd` | `currency` | `schema_version` | Ghi chú |
| --- | --- | ---: | --- | ---: | --- |
| A | `evt-2001` | 150000 | VND | 1 | Các trường còn lại hợp lệ |
| B | `evt-2002` | -10000 | VND | 1 | Các trường còn lại hợp lệ |
| C | `evt-2003` | 300000 | VND | 2 | Các trường còn lại hợp lệ; consumer chỉ hỗ trợ v1 |

**Yêu cầu:**

1. Với gate tại nguồn hỗ trợ đúng `v1`, cho biết sự kiện nào được phát, sự kiện nào bị chặn và lý do.
2. Giả sử B và C được gửi thẳng vào topic vì một producer cũ bỏ qua validation; consumer cần phân tuyến và lưu bằng chứng thế nào?
3. Nếu A được replay hai lần với cùng payload, cần làm gì để trusted chỉ phản ánh một sự kiện hiệu lực?
4. Đề xuất ít nhất ba metric, một cảnh báo và một kịch bản kiểm thử mixed-version để triển khai `v2` an toàn.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- A hợp lệ và được phát. B vi phạm `minimum: 1`. C có `schema_version = 2` trong khi gate của producer đang cấu hình contract `v1`, nên phải bị chặn hoặc đi qua luồng triển khai `v2` được phê duyệt, không được gắn nhãn `v1`.
- Consumer kiểm tra lại: A vào nhánh ứng viên trusted, B vào quarantine với `CONTRACT_VALUE_OUT_OF_RANGE`, C vào quarantine với `UNSUPPORTED_SCHEMA_VERSION`. Lưu source, thời điểm nhận, version, reason code và raw reference, không đẩy PII vào alert.
- Với A bị replay, kiểm tra `event_id` và nội dung để bảo đảm ghi một lần về mặt **hiệu lực nghiệp vụ**; commit offset/checkpoint và sink phải có khả năng xử lý lại an toàn. Nếu cùng ID nhưng payload khác, coi là xung đột.
- Ví dụ metric: tỷ lệ rejected, số unknown version, quarantine backlog/tuổi bản ghi lâu nhất, duplicate event, độ trễ nhận. Kiểm thử `v1 + v2` bằng consumer đã hỗ trợ cả hai trước khi chuyển producer, sau đó theo dõi consumer cũ còn sử dụng `v1` hay không.

</details>

## 9. Danh sách kiểm tra trước khi cho luồng chạy chính thức

- [ ] Có contract được quản lý phiên bản, định nghĩa schema, ngữ nghĩa, owner, consumer, SLA và bảo mật.
- [ ] Gate producer kiểm tra payload thật trước khi phát và có hành vi rõ ràng khi lỗi.
- [ ] Gate ingestion xác minh schema/version và quy tắc dữ liệu, kể cả khi producer đã kiểm tra.
- [ ] Raw và quarantine có metadata đủ để truy vết, phân quyền, retention và replay an toàn.
- [ ] Tách bản ghi sai vĩnh viễn với lỗi tạm thời; chính sách retry, ack/checkpoint và dedup được thử.
- [ ] CI có producer/consumer contract tests, kiểm thử nâng version và trường hợp lỗi.
- [ ] Có metric, ngưỡng, owner, runbook và tiêu chí dừng công bố dữ liệu trusted.
- [ ] Các phép kiểm tra chất lượng downstream trong dbt/Spark được duy trì để phát hiện sai lệch sau biến đổi.

**Nguyên tắc cốt lõi:** contract có hiệu lực khi được thực thi liên tục ở nơi dữ liệu được tạo **và** nơi dữ liệu được nhận. Gate tại nguồn giúp sửa lỗi sớm; gate tiếp nhận bảo vệ hệ thống tiêu thụ; kiểm thử chất lượng tại các tầng biến đổi bảo vệ ý nghĩa dữ liệu sau xử lý.
