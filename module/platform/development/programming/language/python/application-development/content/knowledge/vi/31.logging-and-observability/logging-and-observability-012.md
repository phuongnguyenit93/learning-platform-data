# Kiểm chứng trace đầu cuối bằng dữ liệu mẫu: context, retry, lỗi cơ sở dữ liệu và độ trễ từng chặng

> **Trọng tâm bài học:** kiểm chứng trace đầu cuối bằng fixture tổng hợp do mình sở hữu, với quan hệ parent, lỗi DB và mốc thời gian được định trước. **Nguyên tắc cốt lõi:** tách kết luận về cấu trúc, liên tục trace, kết quả nghiệp vụ và độ trễ; một lớp đạt không thay thế bằng chứng cho các lớp còn lại.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt trace hợp lệ về cấu trúc với trace liên tục đúng theo luồng nghiệp vụ.
- Nhận ra vắng context ở đầu vào là tình huống thông thường, nhưng vắng context tại ranh giới cần truyền tiếp có thể làm đứt trace.
- Phân biệt một lần thử, toàn bộ job có retry và kết quả API đã chấp nhận job.
- Chỉ ra lỗi cơ sở dữ liệu định trước nằm ở span nào, và khi nào lỗi phải được phản ánh lên thao tác bao ngoài.
- Tính thời gian xử lý, thời gian đợi, thời gian retry và thời gian hoàn tất luồng mà không cộng trùng.
- Viết điều kiện đạt/không đạt có thể đọc lại và tái lập từ cùng một bộ dữ liệu.

Trong một ứng dụng Python, API có thể trả lời thành công trong khi job nền vẫn đang thử lại hoặc đã thất bại. Một ảnh waterfall trông hợp lý chưa đủ chứng minh trace đúng: job có thể mang nhầm parent, lần thử thứ hai có thể bị ghi đè, hoặc độ trễ bị cộng hai lần.

Bài này xây dựng một **hợp đồng kiểm chứng trace bằng bản ghi tổng hợp trong bộ nhớ**. Hợp đồng mô tả cây nhân quả, kết quả từng thao tác và các khoảng thời gian đã biết. Ta đối chiếu bản ghi với hợp đồng, rồi dùng những biến thể sai có chủ đích để chứng minh bộ kiểm tra phát hiện được lỗi.

Phạm vi phù hợp với quá trình xây dựng, kiểm thử và đóng gói ứng dụng Python có API, cơ sở dữ liệu và tác vụ nền. Các tên `api`, `worker`, `db` dưới đây chỉ là vai trò trong tình huống học tập, không phải dịch vụ đang chạy.

## 1. Bối cảnh và ranh giới của phép kiểm chứng

**Giới hạn quan trọng:** đây là phép kiểm tra mô hình bản ghi, không phải bài xác nhận hệ thống phân tán thật. Các đoạn mã là tài liệu để đọc và đối chiếu, không có yêu cầu thực thi. Không mở HTTP endpoint, không gọi API, không kết nối DB hay broker, không gây lỗi trên hệ thống đang chạy, không đọc telemetry thật và không gửi dữ liệu đến exporter. Không cài SDK hoặc khởi tạo auto-instrumentation.

Mọi ID và thời điểm đều do bài học định nghĩa cục bộ. Chúng không được dùng làm header, không được gắn vào request thật và không thay thế ID do SDK tạo trong ứng dụng. Không thử sửa hoặc giả lập context của người dùng hay dịch vụ khác.

## 2. Mô hình cần hiểu trước khi kiểm tra

### 2.1. Ba lớp kết luận khác nhau

| Lớp | Câu hỏi | Ví dụ kết quả không đạt |
|---|---|---|
| Cấu trúc | ID, quan hệ parent và thời điểm có nhất quán không? | Parent không tồn tại trong bộ fixture đầy đủ; chu trình parent; thời điểm kết thúc nhỏ hơn bắt đầu |
| Ngữ nghĩa | Span có mô tả đúng thao tác, lần thử và kết quả không? | DB thất bại nhưng span DB không mang lỗi; job đã hồi phục nhưng vẫn bị đánh dấu lỗi cuối cùng |
| Hợp đồng đầu cuối | Ranh giới cần nối trace có thực sự nối, và độ trễ có nằm trong ngân sách mẫu không? | Job tự thành trace mới dù hợp đồng yêu cầu kế thừa context; job vượt giới hạn 60 ms |

Không dùng kết quả lớp này thay cho lớp khác. Một job root mới có thể hợp lệ về cấu trúc nhưng không đáp ứng hợp đồng liên tục của tình huống đang xét.

Theo mô hình OpenTelemetry, span có tối đa một parent; span con dùng cùng trace ID với parent; khi không có span trong context, span mới là root. Các trạng thái gồm `Unset`, `Ok`, `Error`; thành công không bắt buộc được ghi thành `Ok`. Bài dùng chuỗi `UNSET` và `ERROR` trong schema cục bộ, không gọi API của SDK. [Tham chiếu Tracing API](https://opentelemetry.io/docs/specs/otel/trace/api/).

### 2.2. Có context không đồng nghĩa có đầy đủ bản ghi

Truyền context là truyền thông tin tương quan, không phải truyền toàn bộ span. Trong Python, tài liệu OpenTelemetry minh họa thao tác inject ở bên gửi và extract ở bên nhận. Bài này chỉ mô hình hóa **kết quả mong đợi** của ranh giới đó bằng các record, không tạo carrier hay tự viết bộ phân tích header. [Tài liệu propagation Python](https://opentelemetry.io/docs/languages/python/propagation/).

Ngoài thực tế, không tìm thấy parent trong dữ liệu đã thu thập còn có thể do sampling hoặc phạm vi thu thập không đầy đủ. Vì vậy, quy tắc “parent phải có mặt” dưới đây **chỉ áp dụng cho fixture đóng, đầy đủ và không sampling**. Không lấy quy tắc này để kết luận mọi trace thiếu span trong một giao diện quan sát đều bị lỗi truyền context.

Về định dạng, bài biểu diễn trace ID bằng 32 chữ số hex thường và span ID bằng 16 chữ số hex thường, không toàn số 0. Đây là biểu diễn tương ứng với ID 16 byte và 8 byte trong W3C Trace Context Level 1, Recommendation ngày 06-02-2020. Hàm kiểm tra ID trong bài không phải bộ kiểm tra tuân thủ toàn bộ `traceparent`. [Đặc tả W3C, mục 3.2.2](https://www.w3.org/TR/2020/REC-trace-context-1-20200206/#traceparent-header-field-values).

### 2.3. Chọn một hợp đồng async cụ thể

Trong tình huống này, hợp đồng quy định `job` tiếp nối cùng trace, lấy `enqueue` làm parent. Đây là lựa chọn của fixture cho một job đơn, không phải tuyên bố mọi hệ thống hàng đợi đều phải như vậy. Một thiết kế khác có thể khởi tạo trace mới và dùng span link để giữ quan hệ nhân quả; khi đó phải thay hợp đồng và kiểm tra link, không ép nó qua bộ kiểm tra parent của bài. [Mô hình trace và span links](https://opentelemetry.io/docs/specs/otel/trace/data-model/).

Quan hệ parent-child ở đây là quan hệ nhân quả, không phải lời khẳng định mọi span con đều kết thúc trước parent. Job nền được phép chạy sau khi span gửi và span API đã kết thúc. Chỉ các thao tác được fixture khai báo là chạy đồng bộ bên trong job/attempt mới phải nằm trong khoảng của thao tác bao ngoài.

Sơ đồ sau mô tả **cây parent của ca A**, không phải trục thời gian. `backoff` cùng cấp với hai attempt vì cả ba đều thuộc job; DB của mỗi lần thử nằm dưới đúng attempt của nó.

```mermaid
flowchart TD
    api["api: root, đầu vào không có context"] --> validation["validation: 2–7 ms"]
    api --> lookup["db_lookup: 8–20 ms"]
    api --> enqueue["enqueue: 22–25 ms"]
    enqueue --> job["job: 50–110 ms"]
    job --> a1["attempt_1: lỗi đã định trước"]
    a1 --> db1["db_1: LabDatabaseBusy"]
    job --> wait["backoff: 70–80 ms"]
    job --> a2["attempt_2: thành công"]
    a2 --> db2["db_2: 85–100 ms"]
```

## 3. Sản phẩm mẫu: tình huống và dữ liệu chuẩn

Sản phẩm hoàn chỉnh của case study là bộ fixture, các hàm kiểm tra và bảng kết luận A–D ở mục 3–7. Ghép các khối Python từ mục 4 đến mục 7 theo thứ tự tạo thành ví dụ thuần thư viện chuẩn Python 3.11; trong bài chỉ đọc và đối chiếu, không thực thi. Đầu vào là 10 record có lịch xác định dưới đây; đầu ra là danh sách chẩn đoán kỳ vọng, các giá trị độ trễ và kết luận riêng cho từng ca, không có dịch vụ hoặc exporter bên ngoài.

Ứng dụng nhận một yêu cầu tạo báo cáo:

1. API kiểm tra dữ liệu, đọc metadata bằng một thao tác DB giả định và chấp nhận job.
2. Bản ghi `enqueue` biểu diễn bước bàn giao job. Không có hàng đợi thật.
3. Job bắt đầu tại mốc 50 ms.
4. Lần thử thứ nhất gặp lỗi DB định trước `LabDatabaseBusy`.
5. Job đợi 10 ms theo lịch mẫu rồi thử lại đúng một lần.
6. Lần thứ hai thành công; job hoàn tất tại mốc 110 ms.

`LabDatabaseBusy` và `LabDatabaseUnavailable` là **nhãn lỗi của bài**, không phải tên exception hay mã lỗi của PostgreSQL, SQLite hoặc một driver cụ thể. Không suy ra chính sách retry DB thật từ hai nhãn này. Trong một ứng dụng thật, retry thao tác ghi còn cần thiết kế tính lặp an toàn và ranh giới giao dịch; trace đúng không chứng minh dữ liệu không bị ghi trùng.

### 3.1. Các mốc đã định trước

Tất cả thời điểm là số nguyên, đơn vị **ms tương đối so với mốc 0 của cùng fixture**. Không có đồng hồ máy, `sleep`, jitter hoặc số ngẫu nhiên.

| Khóa record | Parent mong đợi | Vai trò | Bắt đầu | Kết thúc | Thời lượng | Kết quả |
|---|---|---|---:|---:|---:|---|
| `api` | Không có | SERVER | 0 | 40 | 40 | `UNSET` |
| `validation` | `api` | INTERNAL | 2 | 7 | 5 | `UNSET` |
| `db_lookup` | `api` | CLIENT | 8 | 20 | 12 | `UNSET` |
| `enqueue` | `api` | PRODUCER | 22 | 25 | 3 | `UNSET` |
| `job` | `enqueue` | CONSUMER | 50 | 110 | 60 | `UNSET` |
| `attempt_1` | `job` | INTERNAL | 50 | 70 | 20 | `ERROR`, `LabDatabaseBusy` |
| `db_1` | `attempt_1` | CLIENT | 55 | 65 | 10 | `ERROR`, `LabDatabaseBusy` |
| `backoff` | `job` | INTERNAL | 70 | 80 | 10 | `UNSET` |
| `attempt_2` | `job` | INTERNAL | 80 | 110 | 30 | `UNSET` |
| `db_2` | `attempt_2` | CLIENT | 85 | 100 | 15 | `UNSET` |

Trace chuẩn có đúng 10 record và một root. Root API không có context từ trước là tình huống đầu vào thông thường. Job thì có context được tiếp nối theo hợp đồng.

### 3.2. Retry có giới hạn, không ghi đè lịch sử

`MAX_ATTEMPTS = 2` nghĩa là **tối đa hai lần thực hiện tổng cộng**, gồm một lần đầu và tối đa một lần thử lại. Không phải hai lần thử lại sau lần đầu. Lịch của fixture có đúng hai attempt, đánh số 1 và 2, mỗi attempt có span ID riêng; không có attempt 3 và không có backoff sau attempt cuối.

Span `job` mô tả kết quả toàn bộ lần xử lý có retry. `attempt_1` và `db_1` mô tả những thao tác riêng đã thất bại. Vì attempt 2 thành công, `job` không mang lỗi cuối cùng. Khuyến nghị ghi lỗi OpenTelemetry phân biệt lỗi đã được xử lý/retry với kết quả cuối của thao tác bao ngoài; instrumentation để trạng thái unset khi thao tác kết thúc không lỗi. [Recording errors](https://opentelemetry.io/docs/specs/semconv/general/recording-errors/).

Ở đây retry do **job** điều phối, hai thao tác DB thuộc hai attempt khác nhau. Không coi `db_1` và `db_2` là hai record của cùng một span. Nếu driver tự retry bên trong một lần gọi DB, ranh giới span DB có thể bao trùm toàn bộ lần gọi và các retry nội bộ; cần theo quy ước instrumentation đang dùng. [Thời lượng database client span](https://opentelemetry.io/docs/specs/semconv/db/database-spans/#database-client-span-duration).

### 3.3. Các quyết định thiết kế và nhánh biên

1. **Fixture đóng với kỳ vọng độc lập:** khai báo trước record, parent và kết quả để phát hiện thiếu record hoặc sai parent. Không suy ra điều đúng từ chính bản ghi đang được kiểm tra; nếu làm vậy, một cây sai vẫn có thể tự xác nhận là đúng.
2. **Tách attempt khỏi job:** giữ span riêng cho mỗi lần thử để bảo toàn lỗi lần đầu mà không gán lỗi đã hồi phục cho kết quả cuối. Giới hạn hai attempt cũng làm cho ca hết retry có kết luận dứt khoát.
3. **Dùng một trục thời gian xác định:** mọi chặng có mốc biết trước để đối chiếu phép tính mà không phụ thuộc đồng hồ máy hoặc thời gian chờ thực. Tách `handoff_wait` và `workflow` tránh cộng trùng đoạn API còn chạy khi job đang chờ.
4. **Tách các lớp kiểm tra:** cấu trúc được kiểm trước ngữ nghĩa, rồi mới xét liên tục và độ trễ. Một fixture chủ đích chứa lỗi DB vẫn đạt kiểm chứng nếu mã lỗi xuất hiện đúng nơi hợp đồng quy định.

Nhánh biên ở ca B mô hình hóa job thiếu context thông thường: tạo root mới, không bịa parent để che đứt trace. Ca C dùng nhãn DB lỗi cuối định trước và dừng ở hai attempt; ca D chỉ đổi mốc thời gian để giữ nguyên kết quả nghiệp vụ nhưng làm lộ vi phạm ngân sách. Bốn ca độc lập, không phải bốn giai đoạn cộng dồn của một lần xử lý.

## 4. Schema và fixture Python thuần bộ nhớ

Các khối mã từ mục này đến mục 7 thuộc cùng một ví dụ, đọc theo thứ tự. Ví dụ dùng cú pháp Python 3.11 và thư viện chuẩn. `@dataclass(frozen=True)` tạo record không cho phép gán lại field theo cách thông thường; `replace()` tạo record thay thế cho từng biến thể. Đây không phải cơ chế bảo mật hay lớp bất biến tuyệt đối. [Tài liệu `dataclasses` của Python 3.11](https://docs.python.org/3.11/library/dataclasses.html).

`key` là khóa nhận diện record trong bài kiểm tra, không phải tên span có cardinality động của một ứng dụng triển khai thật. `error_type`, `context_state`, `attempt` là field của schema bài học, không phải tuyên bố về tên attribute tiêu chuẩn. Schema này không phải payload OTLP.

```python
from dataclasses import dataclass, replace
import re


@dataclass(frozen=True)
class SpanRecord:
    key: str
    trace_id: str
    span_id: str
    parent_id: str | None
    start_ms: int
    end_ms: int
    kind: str = "INTERNAL"
    status: str = "UNSET"
    attempt: int | None = None
    error_type: str | None = None
    context_state: str = "local"

    @property
    def duration_ms(self) -> int:
        return self.end_ms - self.start_ms


TRACE_A = "a" * 32
TRACE_B = "b" * 32
KEYS = (
    "api", "validation", "db_lookup", "enqueue", "job",
    "attempt_1", "db_1", "backoff", "attempt_2", "db_2",
)
IDS = {key: f"{index:016x}" for index, key in enumerate(KEYS, 1)}
MAX_ATTEMPTS = 2


def record(key, parent, start, end, **fields):
    return SpanRecord(
        key=key,
        trace_id=TRACE_A,
        span_id=IDS[key],
        parent_id=IDS[parent] if parent is not None else None,
        start_ms=start,
        end_ms=end,
        **fields,
    )


BASE = (
    record("api", None, 0, 40, kind="SERVER", context_state="absent"),
    record("validation", "api", 2, 7),
    record("db_lookup", "api", 8, 20, kind="CLIENT"),
    record("enqueue", "api", 22, 25, kind="PRODUCER"),
    record("job", "enqueue", 50, 110,
           kind="CONSUMER", context_state="present"),
    record("attempt_1", "job", 50, 70, attempt=1,
           status="ERROR", error_type="LabDatabaseBusy"),
    record("db_1", "attempt_1", 55, 65, kind="CLIENT",
           status="ERROR", error_type="LabDatabaseBusy"),
    record("backoff", "job", 70, 80),
    record("attempt_2", "job", 80, 110, attempt=2),
    record("db_2", "attempt_2", 85, 100, kind="CLIENT"),
)
```

ID được cố định để đáp án có thể đọc bằng mắt. Không dùng cách đánh số trên làm bộ sinh ID production. Dữ liệu không chứa tên khách hàng, tham số SQL, bí mật, địa chỉ máy chủ hoặc thông tin xác thực.

## 5. Kiểm tra cấu trúc và hợp đồng ngữ nghĩa

### 5.1. Cấu trúc của một bộ bản ghi đầy đủ

Hàm dưới đây kiểm tra các record đúng kiểu schema của bài. Nó không phải bộ giải mã dữ liệu tùy ý từ mạng. Có thể có nhiều trace trong cùng bộ dữ liệu, nhưng mỗi trace phải có đúng một root trong fixture đóng. Parent được tra bằng cặp `(trace_id, span_id)`, không ghép theo thời gian gần nhau hay tên job.

```python
def valid_id(value: str, width: int) -> bool:
    return (
        re.fullmatch(rf"[0-9a-f]{{{width}}}", value) is not None
        and int(value, 16) != 0
    )


def check_structure(rows):
    errors = []
    identities = [(s.trace_id, s.span_id) for s in rows]
    if len(identities) != len(set(identities)):
        errors.append("DUPLICATE_ID")
    if len({s.key for s in rows}) != len(rows):
        errors.append("DUPLICATE_KEY")

    by_id = {(s.trace_id, s.span_id): s for s in rows}
    for s in rows:
        if not valid_id(s.trace_id, 32) or not valid_id(s.span_id, 16):
            errors.append(f"INVALID_ID:{s.key}")
        if s.parent_id is not None and not valid_id(s.parent_id, 16):
            errors.append(f"INVALID_PARENT_ID:{s.key}")
        if s.start_ms < 0 or s.end_ms < s.start_ms:
            errors.append(f"INVALID_TIME:{s.key}")
        if s.kind not in {"SERVER", "CLIENT", "INTERNAL", "PRODUCER", "CONSUMER"}:
            errors.append(f"INVALID_KIND:{s.key}")
        if s.status not in {"UNSET", "OK", "ERROR"}:
            errors.append(f"INVALID_STATUS:{s.key}")
        if s.parent_id is not None and (s.trace_id, s.parent_id) not in by_id:
            errors.append(f"ORPHAN:{s.key}")

    for trace_id in {s.trace_id for s in rows}:
        roots = [s for s in rows if s.trace_id == trace_id and s.parent_id is None]
        if len(roots) != 1:
            errors.append(f"ROOT_COUNT:{trace_id}")

    for s in rows:
        seen = set()
        current = (s.trace_id, s.span_id)
        while current in by_id:
            if current in seen:
                errors.append(f"CYCLE:{s.key}")
                break
            seen.add(current)
            node = by_id[current]
            if node.parent_id is None:
                break
            current = (node.trace_id, node.parent_id)

    return sorted(set(errors))
```

Vì chỉ lookup parent trong cùng trace, trường hợp tham chiếu đến ID chỉ tồn tại ở trace khác cũng không được coi là parent hợp lệ. Không “sửa” trường hợp này bằng cách tìm đại một span ID trùng ở bộ dữ liệu khác.

### 5.2. Ngữ nghĩa riêng của tình huống

Hàm tiếp theo so với kỳ vọng độc lập: tập record bắt buộc, parent, vai trò, trace ID, tình trạng context và kết quả từng thao tác. Không dùng chính kết quả đang kiểm tra để tự suy ra “kết quả mong đợi”.

```python
PARENTS = {
    "api": None,
    "validation": "api",
    "db_lookup": "api",
    "enqueue": "api",
    "job": "enqueue",
    "attempt_1": "job",
    "db_1": "attempt_1",
    "backoff": "job",
    "attempt_2": "job",
    "db_2": "attempt_2",
}
KINDS = {
    "api": "SERVER", "db_lookup": "CLIENT", "enqueue": "PRODUCER",
    "job": "CONSUMER", "db_1": "CLIENT", "db_2": "CLIENT",
}
JOB_KEYS = {"job", "attempt_1", "db_1", "backoff", "attempt_2", "db_2"}


def check_semantics(rows, *, missing_context=False, final_db_error=False):
    errors = check_structure(rows)
    if errors:
        return errors
    by_key = {s.key: s for s in rows}
    if set(by_key) != set(KEYS):
        return ["RECORD_SET"]

    for key, s in by_key.items():
        parent_key = PARENTS[key]
        if key == "job" and missing_context:
            parent_key = None
        expected_parent = by_key[parent_key].span_id if parent_key else None
        if s.parent_id != expected_parent:
            errors.append(f"PARENT:{key}")

        expected_trace = TRACE_B if missing_context and key in JOB_KEYS else TRACE_A
        if s.trace_id != expected_trace:
            errors.append(f"TRACE:{key}")
        if s.kind != KINDS.get(key, "INTERNAL"):
            errors.append(f"KIND:{key}")

        expected_context = "local"
        if key == "api":
            expected_context = "absent"
        elif key == "job":
            expected_context = "absent" if missing_context else "present"
        if s.context_state != expected_context:
            errors.append(f"CONTEXT:{key}")

        expected_attempt = {"attempt_1": 1, "attempt_2": 2}.get(key)
        if s.attempt != expected_attempt:
            errors.append(f"ATTEMPT_NUMBER:{key}")

        expected_error = None
        if key in {"attempt_1", "db_1"}:
            expected_error = "LabDatabaseBusy"
        if final_db_error and key in {"job", "attempt_2", "db_2"}:
            expected_error = "LabDatabaseUnavailable"
        expected_status = "ERROR" if expected_error else "UNSET"
        if s.status != expected_status or s.error_type != expected_error:
            errors.append(f"OUTCOME:{key}")

    numbers = sorted(s.attempt for s in rows if s.attempt is not None)
    if numbers != list(range(1, MAX_ATTEMPTS + 1)):
        errors.append("RETRY_BOUND")

    # Chỉ kiểm tra bao chứa với các thao tác đồng bộ đã khai báo.
    synchronous_pairs = (
        ("validation", "api"), ("db_lookup", "api"), ("enqueue", "api"),
        ("attempt_1", "job"), ("backoff", "job"), ("attempt_2", "job"),
        ("db_1", "attempt_1"), ("db_2", "attempt_2"),
    )
    for child_key, parent_key in synchronous_pairs:
        child, parent = by_key[child_key], by_key[parent_key]
        if not (parent.start_ms <= child.start_ms <= child.end_ms <= parent.end_ms):
            errors.append(f"CONTAINMENT:{child_key}")

    a1, wait, a2 = (by_key[k] for k in ("attempt_1", "backoff", "attempt_2"))
    job = by_key["job"]
    if not (
        job.start_ms == a1.start_ms
        and a1.end_ms == wait.start_ms
        and wait.end_ms == a2.start_ms
        and a2.end_ms == job.end_ms
    ):
        errors.append("RETRY_TIMELINE")
    if by_key["validation"].end_ms > by_key["db_lookup"].start_ms:
        errors.append("API_ORDER")
    if by_key["db_lookup"].end_ms > by_key["enqueue"].start_ms:
        errors.append("API_ORDER")
    if by_key["enqueue"].end_ms > job.start_ms:
        errors.append("HANDOFF_ORDER")
    return sorted(set(errors))


def check_continuity(rows):
    by_key = {s.key: s for s in rows}
    enqueue, job = by_key["enqueue"], by_key["job"]
    errors = []
    if job.trace_id != enqueue.trace_id:
        errors.append("TRACE_BREAK")
    if job.parent_id != enqueue.span_id:
        errors.append("HANDOFF_PARENT")
    return errors
```

`check_continuity()` chỉ dùng khi cấu trúc và tập record đã được xác nhận. Trong hệ thống dùng link hoặc nhiều message trong một batch, bộ kiểm tra này không phù hợp nếu chưa đổi hợp đồng.

## 6. Độ trễ: đo đúng chặng trước khi so ngân sách

### 6.1. Các con số cần phân biệt

Với dữ liệu chuẩn:

- API trả lời sau `40 - 0 = 40 ms`.
- Thao tác DB của API mất `20 - 8 = 12 ms`.
- Khoảng chờ bàn giao mẫu là `50 - 25 = 25 ms`, tính từ kết thúc `enqueue` đến bắt đầu `job`.
- Job xử lý trong `110 - 50 = 60 ms`.
- Hai attempt lần lượt mất `20 ms` và `30 ms`; backoff mất `10 ms`.
- Hai thao tác DB bên trong job mất `10 ms` và `15 ms`.
- Từ lúc yêu cầu bắt đầu đến khi công việc hoàn tất là `110 - 0 = 110 ms`.

**Không cộng `40 + 25 + 60 = 125 ms` làm thời gian đầu cuối.** Khoảng `25..40` đã nằm trong cả thời gian API và thời gian chờ bàn giao. Cũng không cộng `job + attempt + DB`: đây là các khoảng lồng nhau.

Trong fixture tuần tự này, `20 + 10 + 30 = 60 ms` là phép phân rã job hợp lệ. Nhưng `10 + 15 = 25 ms` chỉ là tổng thời lượng DB; nó không phải toàn bộ job và không chứng minh DB là nút thắt. Nếu các span chạy song song, tổng thời lượng các span con còn có thể lớn hơn thời lượng thao tác bao ngoài.

`25 ms` được gọi là **khoảng chờ bàn giao mẫu**, không phải bằng chứng broker thật mất đúng 25 ms. Các record đều dùng một trục thời gian nhân tạo; với dữ liệu nhiều máy, phải cân nhắc đồng hồ và ranh giới đo trước khi trừ hai timestamp khác nguồn.

### 6.2. Hàm tính và ngân sách cố định

Các giới hạn sau chỉ là giá trị đáp án của bài, không phải SLO hoặc ngưỡng production. So sánh dùng `>` nên giá trị đúng bằng giới hạn vẫn đạt.

```python
LIMITS_MS = {
    "api": 40,
    "db_lookup": 12,
    "handoff_wait": 25,
    "job": 60,
    "db_1": 10,
    "backoff": 10,
    "db_2": 15,
    "workflow": 110,
}


def latency_values(rows):
    by_key = {s.key: s for s in rows}
    values = {
        key: by_key[key].duration_ms
        for key in ("api", "db_lookup", "job", "db_1", "backoff", "db_2")
    }
    values["handoff_wait"] = by_key["job"].start_ms - by_key["enqueue"].end_ms
    values["workflow"] = by_key["job"].end_ms - by_key["api"].start_ms
    return values


def check_latency(rows):
    values = latency_values(rows)
    return sorted(
        f"LATENCY:{name}:{value}>{LIMITS_MS[name]}"
        for name, value in values.items()
        if value > LIMITS_MS[name]
    )
```

Độ trễ âm hoặc thứ tự bàn giao sai phải bị chặn ở kiểm tra cấu trúc/ngữ nghĩa trước khi dùng báo cáo độ trễ. Bản thân hàm so ngân sách không làm nhiệm vụ thay thế hai lớp kiểm tra đó. Nếu context đã đứt, các timestamp mẫu vẫn có thể được dùng để học phép tính, nhưng không được dùng kết quả ấy làm bằng chứng trace đã nối đúng.

## 7. Bốn ca đối chiếu độc lập

Các biến thể được tạo từ `BASE`, không sửa trực tiếp `BASE`, không cộng kết quả giữa các ca. Những câu `assert` dưới đây là kỳ vọng minh họa; bài không tuyên bố đã thực thi chúng.

### Ca A: Thiếu context ở đầu vào API, nhưng luồng nội bộ nối đúng

Không có context từ trước tại `api`, vì vậy API là root mới. Từ API đến job, mọi quan hệ đều theo hợp đồng.

```python
assert check_structure(BASE) == []
assert check_semantics(BASE) == []
assert check_continuity(BASE) == []
assert check_latency(BASE) == []
assert latency_values(BASE) == {
    "api": 40,
    "db_lookup": 12,
    "job": 60,
    "db_1": 10,
    "backoff": 10,
    "db_2": 15,
    "handoff_wait": 25,
    "workflow": 110,
}
```

Kết luận đúng: trace liên tục theo mô hình đã chọn; retry hồi phục; job thành công. Kết luận quá mức: DB thật hoạt động tốt, exporter không rơi span hoặc độ trễ dịch vụ thật đạt 110 ms. Fixture không đo những điều đó.

### Ca B: Job không nhận được context

Đây là mô hình một đầu vào job thông thường không mang context, không phải header sai được chế tạo hoặc dữ liệu gửi đến hệ thống thật. Theo hợp đồng xử lý thiếu context của fixture, job tạo root mới ở `TRACE_B`, các thao tác bên trong job tiếp nối root mới này. Không mượn ID của API để che mất sự thiếu hụt.

```python
MISSING = tuple(
    replace(
        s,
        trace_id=TRACE_B,
        parent_id=None if s.key == "job" else s.parent_id,
        context_state="absent" if s.key == "job" else s.context_state,
    ) if s.key in JOB_KEYS else s
    for s in BASE
)

assert check_structure(MISSING) == []
assert check_semantics(MISSING, missing_context=True) == []
assert check_continuity(MISSING) == ["TRACE_BREAK", "HANDOFF_PARENT"]
```

Hai kết luận phải được ghi riêng:

1. **Xử lý đầu vào thiếu context: đạt.** Bộ record biểu diễn hai trace có root rõ ràng, không có parent mồ côi và không làm job thất bại chỉ vì thiếu thông tin tương quan.
2. **Liên tục từ API đến job: không đạt.** Tình huống này không thỏa hợp đồng yêu cầu tiếp nối context.

Không ghép hai trace theo tên span, timestamp gần nhau hoặc một nhãn job rồi báo “trace đã đúng”. Một khóa nghiệp vụ mẫu có thể giúp đối chiếu các record được phép xem, nhưng không thay thế quan hệ parent/link của tracing.

### Ca C: Lỗi DB ở lần cuối, hết ngân sách retry

Ca này giữ nguyên mọi thời điểm. Lần thử thứ hai nay kết thúc với nhãn lỗi đã định trước `LabDatabaseUnavailable`. Không gọi DB, không ngắt kết nối, không tạo deadlock và không dùng dữ liệu làm hỏng trạng thái thật.

```python
FINAL_ERROR_KEYS = {"job", "attempt_2", "db_2"}
FAILED = tuple(
    replace(s, status="ERROR", error_type="LabDatabaseUnavailable")
    if s.key in FINAL_ERROR_KEYS else s
    for s in BASE
)

assert check_structure(FAILED) == []
assert check_semantics(FAILED, final_db_error=True) == []
assert check_continuity(FAILED) == []
assert check_latency(FAILED) == []
```

Kết luận đúng: phép kiểm chứng ca lỗi đạt, nhưng nghiệp vụ job thất bại. Lỗi cuối được phản ánh ở `db_2`, `attempt_2`, `job`; không có attempt thứ ba. `api` vẫn `UNSET`, vì nó đã hoàn tất trách nhiệm chấp nhận job trước khi job thất bại. Đây không phải API đồng bộ chờ kết quả xử lý.

Việc `check_latency()` vẫn đạt không phủ nhận lỗi DB. Đạt ngân sách thời gian và thành công nghiệp vụ là hai điều kiện độc lập. Tương tự, có `ERROR` trong trace không tự động làm bài kiểm thử thất bại nếu đó là điều mà ca kiểm thử yêu cầu phải quan sát được.

### Ca D: Kết quả thành công nhưng chặng DB thứ hai chậm hơn

Chỉ thay đổi ba thời điểm kết thúc để vẫn giữ quan hệ bao chứa và lịch retry hợp lệ. `db_2` kết thúc tại 105 ms, `attempt_2` và `job` kết thúc tại 115 ms.

```python
SLOW_ENDS = {"db_2": 105, "attempt_2": 115, "job": 115}
SLOW = tuple(
    replace(s, end_ms=SLOW_ENDS[s.key]) if s.key in SLOW_ENDS else s
    for s in BASE
)

assert check_semantics(SLOW) == []
assert check_continuity(SLOW) == []
assert check_latency(SLOW) == [
    "LATENCY:db_2:20>15",
    "LATENCY:job:65>60",
    "LATENCY:workflow:115>110",
]
```

Ca này không thay đổi status, số attempt hoặc khoảng backoff. Kết luận đúng: thành công nghiệp vụ, liên tục trace, nhưng không đạt ba ngân sách thời gian. Các mốc được thay đổi có chủ đích cho thấy phần tăng 5 ms nằm ở thao tác DB thứ hai và kéo dài các khoảng bao ngoài tương ứng. Đây là quan hệ đã biết trong fixture, không phải suy luận nguyên nhân tuyệt đối chỉ từ một trace ngoài thực tế.

## 8. Chứng minh bộ kiểm tra không chỉ “luôn trả về đạt”

Một bộ fixture tự chứa có thể mắc lỗi đối xứng: dữ liệu và kiểm tra cùng dùng một giả định sai. Cần có các biến thể âm độc lập, kèm mã lỗi dự kiến. Không sửa bảng kỳ vọng để làm cho biến thể sai được thông qua.

Ví dụ đổi parent của DB thứ hai thành API vẫn tạo cây hợp lệ, nhưng sai nghiệp vụ:

```python
WRONG_PARENT = tuple(
    replace(s, parent_id=IDS["api"]) if s.key == "db_2" else s
    for s in BASE
)

assert check_structure(WRONG_PARENT) == []
assert "PARENT:db_2" in check_semantics(WRONG_PARENT)
```

Các bài sửa dữ liệu bằng tay tiếp theo chỉ cần đối chiếu, không cần chạy:

| Thay đổi độc lập trên bản sao | Lớp phải phát hiện | Kỳ vọng tối thiểu |
|---|---|---|
| Xóa `db_1` khỏi tuple | Ngữ nghĩa | `RECORD_SET`; thiếu span DB dự kiến, không báo ca đầy đủ |
| Đổi `db_2.parent_id` thành `"f" * 16`, ID không có trong fixture | Cấu trúc | `ORPHAN:db_2` |
| Đổi `job.parent_id` thành ID của `attempt_1` | Cấu trúc | Có chẩn đoán `CYCLE`, không lặp vô hạn trong bộ kiểm tra |
| Đổi `attempt_2.attempt` thành `3` | Ngữ nghĩa | `ATTEMPT_NUMBER:attempt_2` và `RETRY_BOUND` |
| Đổi status của `db_1` thành `UNSET` nhưng giữ nhãn lỗi | Ngữ nghĩa | `OUTCOME:db_1` |
| Trong ca thành công, đặt `job` thành `ERROR` với nhãn lỗi lần đầu | Ngữ nghĩa | `OUTCOME:job`; không kéo lỗi đã hồi phục lên kết quả cuối |
| Đổi `db_2.end_ms` thành `84`, trong khi bắt đầu là `85` | Cấu trúc | `INVALID_TIME:db_2` |
| Nhân đôi nguyên record `db_2` | Cấu trúc | `DUPLICATE_ID` và `DUPLICATE_KEY` |

Đây không phải dữ liệu tấn công hoặc dò tìm hệ thống. Chúng là những thay đổi nhỏ trên record sở hữu hoàn toàn trong phạm vi bài học để kiểm tra tính nhạy của điều kiện đối chiếu.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Báo API thiếu context là lỗi trace ngay khi nó trở thành root | Nhầm đầu vào mới với ranh giới bắt buộc truyền tiếp; loại nhầm ca A hợp lệ | Đối chiếu `context_state` theo hợp đồng: API `absent` và parent `None` là đúng; chỉ ca B không đạt liên tục API–job |
| Thấy ca B qua `check_structure()` rồi ghi “đầu cuối đạt” | Hai trace riêng vẫn hợp lệ cấu trúc; job đã mất quan hệ với `enqueue` | Sau khi xác nhận tập record, đối chiếu `check_continuity()`; ca B phải có cả `TRACE_BREAK` và `HANDOFF_PARENT` |
| Ghi đè `attempt_1` bằng kết quả thành công lần hai | Mất lịch sử lỗi và không chứng minh được số lần thực hiện | Giữ `attempt_1`/`attempt_2` cùng hai span DB riêng; kiểm số attempt đúng `[1, 2]`, không tạo attempt 3 |
| Gán `job=ERROR` ở ca A hoặc `api=ERROR` ở ca C | Nhầm lỗi từng thao tác với trách nhiệm của thao tác bao ngoài; báo sai lỗi đã hồi phục hoặc API async đã hoàn tất | Ca A giữ lỗi ở `attempt_1` và `db_1`; ca C phản ánh lỗi cuối ở `db_2`, `attempt_2`, `job`, không đổi API |
| Cộng `40 + 25 + 60 = 125 ms` hoặc cộng thêm DB vào job | Cộng chồng khoảng thời gian lồng nhau; làm sai kết luận độ trễ | Lấy workflow từ hai mốc `110 - 0 = 110 ms`; chỉ phân rã job bằng các khoảng không chồng: `20 + 10 + 30 = 60 ms` |
| Bắt job phải kết thúc trước `enqueue` vì là span con | Nhầm cây nhân quả với bao chứa thời gian; loại sai luồng nền hợp lệ | Chỉ kiểm bao chứa các cặp đồng bộ trong `synchronous_pairs`; với bàn giao async kiểm parent và thứ tự `enqueue.end_ms <= job.start_ms` |
| Gọi hàm tính độ trễ ngay trên bộ record thiếu `db_1` | Bỏ qua bước xác nhận dữ liệu, dễ gặp thiếu khóa hoặc đưa ra báo cáo không đầy đủ | Kiểm cấu trúc rồi ngữ nghĩa trước; nếu nhận `RECORD_SET` thì dừng kết luận độ trễ cho fixture đó |
| Kết luận exporter hoặc DB thật đã được kiểm chứng khi các assert kỳ vọng đều đúng | Mở rộng bằng chứng vượt khỏi record tổng hợp; không có đo lường hạ tầng nào trong bài | Viết rõ “đối chiếu mô hình fixture”; không thực thi lesson, không gửi header, không bật exporter và không gây lỗi thật |

## Bài thực hành

### Đề bài

Dùng duy nhất các bảng và record trong bài, không bổ sung dịch vụ ngoài:

1. **Cây nhân quả:** dùng bảng 10 record và quy tắc thiếu context của ca B. Vẽ cây của ca A và hai cây của ca B, ghi tên root và tập record thuộc từng trace. Đánh dấu ranh giới API–job bằng mũi tên nhân quả, không vẽ job nằm trong khoảng thời gian API.
2. **Bảng kết luận:** dùng riêng các kỳ vọng A–D ở mục 7, lập bảng bốn hàng với bốn cột kết quả: cấu trúc/ngữ nghĩa của ca, liên tục trace, ngân sách thời gian, kết quả nghiệp vụ job. Ở ca D, ghi rõ tên ba ngân sách vi phạm; không suy kết quả nghiệp vụ từ status của API.
3. **Phân rã thời gian:** dùng ca A với job `50–110`, DB thứ nhất `55–65`, DB thứ hai `85–100` và backoff `70–80` (đơn vị ms). Tính phần thời gian job không nằm trong hai thao tác DB và phần còn lại sau khi trừ backoff. Giải thích vì sao không gọi toàn bộ phần đó là “Python chạy chậm”.
4. **Hết retry:** dùng ca C, `MAX_ATTEMPTS=2`, nhãn lỗi cuối `LabDatabaseUnavailable` và API kết thúc ở mốc 40 ms. Ghi số lần thử, số lần thử lại, các record phải mang lỗi cuối và vì sao không sửa status API thành `ERROR` chỉ để mọi span có cùng màu.
5. **Đối chiếu âm:** chọn hai biến thể độc lập ở mục 8 thuộc hai lớp kiểm tra khác nhau. Với mỗi bản sao từ `BASE`, nêu record/field nào đổi, mã chẩn đoán tối thiểu, điều kiện nào vẫn có thể đạt và vì sao không cần gây lỗi thật để chứng minh điều đó.
6. **Báo cáo nghiệm thu mô hình:** dùng bảng kết luận A–D và một biến thể âm tùy chọn ở mục 8, viết kết luận tối đa sáu dòng. Nêu bằng chứng về context, retry, lỗi và thời gian; phân biệt điều đã chứng minh bằng fixture và điều chưa được kiểm chứng ở hạ tầng thật. Không tuyên bố đã thực thi các đoạn mã.

Không tính percentile hoặc tỷ lệ lỗi production từ bốn ca mẫu. Đây là các kịch bản chọn trước, không phải tập mẫu lưu lượng đại diện.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

### Bài 1. Cây và ranh giới

Ca A có root `api` trong `TRACE_A`; `api` có các con `validation`, `db_lookup`, `enqueue`. `enqueue` có con `job`; `job` có các con `attempt_1`, `backoff`, `attempt_2`; mỗi attempt có DB tương ứng là `db_1` và `db_2`. Đây là đủ 10 record. Mũi tên `enqueue → job` biểu diễn bàn giao nhân quả, không yêu cầu job kết thúc trước API.

Ca B giữ `api`, `validation`, `db_lookup`, `enqueue` ở `TRACE_A` với root `api`; sáu record còn lại thuộc `TRACE_B` với root `job`, giữ nguyên cây phía dưới job. Không có cạnh parent nối hai trace. Vì thế cả hai cây hợp lệ nhưng không đáp ứng liên tục API–job; thêm cạnh bằng suy đoán sẽ che mất chính tình huống cần nhận diện.

### Bài 2. Bốn kết luận độc lập

| Ca | Cấu trúc/ngữ nghĩa theo ca | Liên tục theo hợp đồng A | Ngân sách mẫu | Kết quả job |
|---|---|---|---|---|
| A | Đạt | Đạt | Đạt | Thành công sau 2 attempt |
| B | Đạt với `missing_context=True` | Không đạt | Không dùng để chứng minh liên tục; các mốc vẫn bằng A | Thành công nhưng trace đứt |
| C | Đạt với `final_db_error=True` | Đạt | Đạt | Thất bại sau 2 attempt |
| D | Đạt | Đạt | Không đạt ở DB lần 2, job và workflow | Thành công |

Ca B có các giá trị độ trễ bằng ca A nên các phép so ngân sách vẫn đạt về số học, nhưng không được dùng chúng để khẳng định liên tục. Ca D lần lượt vượt ngân sách `db_2: 20 > 15`, `job: 65 > 60`, `workflow: 115 > 110` (ms). Bảng tách kết quả vì lỗi nghiệp vụ, lỗi tương quan và độ trễ không phải cùng một đại lượng.

### Bài 3. Thời gian ngoài DB

Ở ca A, phần job không nằm trong hai span DB bằng `60 - 10 - 15 = 35 ms`. Trong đó có `10 ms` backoff và `25 ms` còn lại trong các attempt ngoài DB. Phép tính hợp lệ vì fixture xác định các khoảng DB không chồng nhau. Không có dữ liệu để phân loại 25 ms đó thành CPU, chuẩn bị dữ liệu, lập lịch hay nguyên nhân cụ thể nào khác.

### Bài 4. Lỗi cuối và trách nhiệm API

Ở ca C có hai lần thực hiện, một lần thử lại; nhãn lỗi cuối là `LabDatabaseUnavailable`. Trace vẫn nối đúng, và API đã chấp nhận job thành công trước đó. Nếu cần mô tả kết quả job cho người dùng, phải dựa vào kết quả job, không suy ra từ việc API đã trả lời.

Ba record mang lỗi cuối là `db_2`, `attempt_2`, `job`. `attempt_1` và `db_1` vẫn giữ `LabDatabaseBusy`; không phát sinh attempt thứ ba. API vẫn `UNSET` vì nó không chờ kết quả job và đã hoàn tất trách nhiệm ở mốc 40 ms.

### Bài 5. Hai biến thể âm

- Trên bản sao thứ nhất, đổi `db_2.parent_id` thành `IDS["api"]`: cấu trúc vẫn đạt vì parent tồn tại trong cùng trace, nhưng ngữ nghĩa có `PARENT:db_2` do DB phải thuộc `attempt_2`. Đây là ví dụ cấu trúc không đủ để xác nhận nghiệp vụ.
- Trên bản sao thứ hai, đổi `db_2.end_ms` thành `84`: cấu trúc có `INVALID_TIME:db_2` vì bắt đầu ở `85`. ID và quan hệ API–job vẫn không đổi, nhưng phải dừng kiểm chứng ca đầy đủ tại lớp cấu trúc, không dùng phần liên tục còn nguyên để bỏ qua thời gian âm.

Hai bản sao đều chỉ thay record cục bộ và không cộng dồn. Chúng kiểm tra điều kiện chẩn đoán bằng dữ liệu đã biết, không đòi hỏi kết nối hay làm hỏng cơ sở dữ liệu.

### Bài 6. Mẫu kết luận tối đa sáu dòng

1. Đối chiếu tĩnh fixture A cho thấy cây liên tục, retry một lần rồi job thành công và các mốc nằm trong ngân sách mẫu.
2. B xử lý đầu vào job thiếu context bằng root mới: cấu trúc hợp lệ nhưng không đạt liên tục API–job.
3. C giữ hai attempt, ghi lỗi cuối đúng ở DB, attempt và job; API đã chấp nhận job không bị đổi lỗi ngược.
4. D giữ kết quả thành công nhưng vượt ba ngân sách `db_2`, `job`, `workflow`.
5. Biến thể sai parent DB vẫn hợp lệ cấu trúc nhưng phải có `PARENT:db_2`, chứng minh kỳ vọng không chỉ gồm ca đạt.
6. Đây là kết luận từ dữ liệu/điều kiện đã định trước, chưa chạy mã, chưa xác minh instrumentation, DB, broker hay exporter thật.

</details>

### Rubric riêng cho bài này: 100 điểm

| Tiêu chí | Điểm tối đa | Dấu hiệu đáp ứng đầy đủ |
|---|---:|---|
| Context và nhân quả | 25 | Phân biệt root API bình thường với job thiếu context; nhận ra ca B có hai trace hợp lệ nhưng không liên tục |
| Retry có giới hạn | 15 | Hai attempt, một retry, ID riêng; giữ lịch sử attempt lỗi; không phát sinh lần thứ ba |
| Kết quả DB và job | 20 | Tách lỗi từng attempt khỏi kết quả job; phản ánh lỗi cuối ở ca C; không gán lỗi ngược cho API async |
| Độ trễ và phép tính | 20 | Tính đúng 40/25/60/110 ms; tránh cộng trùng; xác định ba vi phạm của ca D |
| Biến thể âm | 10 | Chọn hai lỗi độc lập, chỉ ra mã chẩn đoán và lớp kiểm tra thích hợp |
| Phạm vi bằng chứng | 10 | Chỉ dùng dữ liệu tổng hợp; không tuyên bố đã đo hay xác nhận hệ thống, DB, broker hoặc exporter thật |

Đạt mục tiêu bài khi từ 80 điểm và không có kết luận “fixture đạt nên hệ thống thật đã được xác minh”. Nếu sai quan hệ context hoặc phép cộng thời gian, quay lại cây nhân quả và bảng mốc trước khi chỉnh mã kiểm tra.

## Câu hỏi tự kiểm tra

1. Vì sao cùng là thiếu context nhưng root API ở ca A được chấp nhận, còn ca B không đạt liên tục API–job?
2. Parent không có mặt trong fixture đóng có khác parent không thấy trong dữ liệu production bị sampling không?
3. Vì sao `UNSET` có thể biểu diễn thao tác thành công, và lỗi của `attempt_1` không buộc `job` mang `ERROR` ở ca A?
4. Một span con có bắt buộc kết thúc trước parent không? Trong bài, điều kiện bao chứa áp dụng cho những quan hệ nào?
5. Nếu mọi giá trị độ trễ bằng đúng giới hạn, kết quả ngân sách là gì? Vì sao kết quả đó không chứng minh nghiệp vụ thành công?
6. Khi chuyển sang thiết kế job mở trace mới và dùng span link, có thể giữ nguyên `check_continuity()` làm tiêu chí nghiệm thu không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. API không được yêu cầu có context từ trước, nên root mới là hợp lệ. Hợp đồng lại yêu cầu job tiếp nối `enqueue`; thiếu context ở job khiến nó tạo trace riêng và vi phạm liên tục, dù cách xử lý thiếu context vẫn đúng.
2. Có khác. Fixture của bài khai báo đầy đủ, không sampling nên parent vắng mặt là lỗi cấu trúc; dữ liệu production có thể thiếu parent vì sampling hoặc giới hạn thu thập. Không được kết luận lỗi propagation chỉ từ sự vắng mặt trong giao diện.
3. `UNSET` là trạng thái chưa gán kết quả lỗi và thường được giữ khi thao tác hoàn tất không lỗi; thành công không bắt buộc gán `OK`. Ca A giữ lỗi ở lần thử thất bại nhưng job đã hồi phục sau lần hai, nên kết quả cuối của job không phải lỗi.
4. Không bắt buộc với mọi quan hệ nhân quả: job async có thể kết thúc sau `enqueue` và API. Bao chứa chỉ áp dụng cho các cặp đồng bộ đã khai báo, như DB trong attempt, attempt/backoff trong job và các thao tác API nội bộ trong API.
5. Đạt vì điều kiện vi phạm dùng `>` chứ không dùng `>=`. Ca C vẫn đạt ngân sách dù job thất bại; thời gian chỉ mô tả độ dài thao tác, không quyết định kết quả nghiệp vụ.
6. Không. Hàm hiện kiểm cùng trace và parent trực tiếp của job là `enqueue`; thiết kế dùng link có hợp đồng khác. Phải xác định và đối chiếu span link theo mô hình mới, không sửa dữ liệu cho vừa bộ kiểm tra parent cũ.

</details>

## Checklist trước khi xuất bản

- [ ] Mọi dữ liệu dùng để đối chiếu là record tổng hợp cục bộ do bài sở hữu, không đọc telemetry hoặc thông tin nhạy cảm thật.
- [ ] `BASE` có đúng 10 record, một root và ID không trùng; quan hệ parent khớp bảng kỳ vọng độc lập.
- [ ] API thiếu context là root hợp lệ; ca B có hai trace với root riêng và báo cả hai chẩn đoán đứt liên tục.
- [ ] Hai attempt có số 1 và 2, span ID riêng, một backoff và không có attempt thứ ba.
- [ ] Ca A giữ lỗi lần đầu, nhưng không gán lỗi đã hồi phục cho job; ca C phản ánh lỗi cuối ở đúng ba record.
- [ ] Chỉ kiểm bao chứa ở các cặp đồng bộ; không buộc job async nằm trong khoảng thời gian API hoặc `enqueue`.
- [ ] Thứ tự kiểm tra chặn dữ liệu thiếu/sai cấu trúc trước khi diễn giải độ trễ hoặc kết luận ca đầy đủ.
- [ ] Phép tính workflow dùng mốc `110 - 0`, không cộng trùng API, khoảng chờ và các span lồng nhau.
- [ ] Ca D chỉ đổi ba mốc kết thúc đã nêu, tạo đúng ba vi phạm thời gian mà không thay status hoặc số attempt.
- [ ] Có biến thể âm thuộc ít nhất hai lớp kiểm tra, kèm chẩn đoán kỳ vọng; không đổi kỳ vọng để hợp thức hóa bản sai.
- [ ] Kết luận phân biệt cấu trúc/ngữ nghĩa, liên tục, ngân sách và kết quả job; không suy percentile hoặc tỷ lệ lỗi production từ bốn ca.
- [ ] Chỉ đọc/đối chiếu lesson, không mở endpoint, không cài SDK, không gửi context/header, không kết nối DB/broker và không có hiệu ứng exporter.

## Kết luận

Kiểm chứng trace đầu cuối bắt đầu bằng một hợp đồng rõ ràng: record nào phải có, parent nào phải nối, lỗi nào được mong đợi và thời gian được tính giữa hai mốc nào. Với dữ liệu mẫu xác định, ta có thể chứng minh bộ kiểm tra phân biệt được mất context, retry hồi phục, lỗi DB cuối cùng và vượt ngân sách từng chặng. Kết quả đó là nền tảng cho kiểm thử ứng dụng Python, không thay thế bằng chứng về instrumentation và đường đi telemetry trong môi trường triển khai.

## Tài liệu tham khảo

- [OpenTelemetry Specification — Tracing API](https://opentelemetry.io/docs/specs/otel/trace/api/): tra cứu parent, tạo root, span context và trạng thái span để phân biệt mô hình chuẩn với field cục bộ của fixture.
- [OpenTelemetry Python — Context propagation](https://opentelemetry.io/docs/languages/python/propagation/): tra cứu vai trò inject/extract và truyền context qua ranh giới; bài chỉ đối chiếu kết quả mô hình, không thao tác carrier thật.
- [OpenTelemetry Semantic Conventions — Recording errors](https://opentelemetry.io/docs/specs/semconv/general/recording-errors/): tra cứu cách phản ánh lỗi thao tác và lỗi được xử lý hoặc retry, tránh đánh đồng lỗi attempt với kết quả job.
- [OpenTelemetry Semantic Conventions — Database spans](https://opentelemetry.io/docs/specs/semconv/db/database-spans/): tra cứu phạm vi database client span và thời lượng khi có retry bên trong lời gọi DB.
- [W3C — Trace Context Level 1, Recommendation 2020](https://www.w3.org/TR/2020/REC-trace-context-1-20200206/): tra cứu kích thước và ràng buộc trace ID/span ID; hàm trong bài không phải bộ kiểm tra toàn bộ header.
- [Python 3.11 — dataclasses](https://docs.python.org/3.11/library/dataclasses.html): tra cứu `frozen=True` và `replace()` để mô tả record và các bản sao biến thể độc lập trong cùng bộ nhớ.
