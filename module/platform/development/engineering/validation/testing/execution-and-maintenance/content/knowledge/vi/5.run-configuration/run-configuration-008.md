# In cấu hình hữu ích mà không làm lộ thông tin bí mật

Khi một test run thất bại, nhóm thường cần biết ứng dụng đã dùng môi trường, browser, timeout, số worker, feature flag và phiên bản cấu hình nào. In cấu hình giúp chẩn đoán nhanh, nhưng in toàn bộ object cấu hình hoặc toàn bộ biến môi trường có thể làm lộ password, token, cookie, private key, thông tin người dùng và endpoint nội bộ.

Trong vận hành kiểm thử, cần thiết kế đầu ra cấu hình như một báo cáo có mục đích: chỉ hiển thị các trường đã được duyệt, giữ đủ thông tin để giải thích điều kiện thực thi và loại bỏ dữ liệu nhạy cảm trước khi ghi log hoặc lưu artifact. Cách làm này đặc biệt quan trọng trong CI/CD, nơi log, trace và báo cáo có thể được chia sẻ rộng hơn phạm vi người có quyền truy cập secret.

## 1. Xác định mục đích trước khi in cấu hình

Không phải mọi giá trị cấu hình đều cần xuất hiện trong log. Trước khi thêm một trường vào báo cáo, hãy xác định câu hỏi mà trường đó giúp trả lời.

Ví dụ, khi điều tra một test chạy khác nhau giữa máy lập trình viên và CI, nhóm có thể cần biết:

- Test run thuộc môi trường QA hay staging?
- Build, commit và revision cấu hình nào được sử dụng?
- Browser, headless mode và phiên bản runtime nào đang chạy?
- Timeout, retry policy và số worker hiệu lực là bao nhiêu?
- Feature flag liên quan tới test đang bật hay tắt?
- Runner có capability hoặc giới hạn tài nguyên nào?
- Có override nào được áp dụng cho lần chạy và ai đã yêu cầu?

Những câu hỏi này thường không cần password, access token, cookie, private key hoặc toàn bộ nội dung file cấu hình. Nếu một trường không giúp giải thích hoặc tái lập kết quả, không nên tự động đưa nó vào log.

## 2. Phân loại dữ liệu trước khi ghi log

Mỗi trường cấu hình nên được phân loại trước khi đưa vào đầu ra. Một cách phân loại thực tế gồm:

| Nhóm | Ví dụ | Cách xử lý khi ghi log |
|---|---|---|
| Công khai trong phạm vi dự án | Tên môi trường `qa`, browser `chromium`, headless mode | Có thể ghi nếu được phép và có ích cho chẩn đoán. |
| Vận hành nội bộ | Host dịch vụ, tên namespace, đường dẫn workspace, device ID | Chỉ ghi khi cần thiết và người đọc log được phép biết. Có thể rút gọn hoặc thay bằng định danh ít nhạy cảm hơn. |
| Bí mật xác thực | Password, token, API key, cookie, private key, connection string có credential | Không ghi giá trị. Không đưa vào báo cáo cấu hình. |
| Dữ liệu cá nhân hoặc dữ liệu kiểm thử nhạy cảm | Email thật, số điện thoại, định danh khách hàng, nội dung request chứa dữ liệu cá nhân | Dùng dữ liệu giả, che/mask hoặc chỉ ghi định danh kiểm thử không thể suy ra danh tính. |
| Dữ liệu có thể tạo điều kiện truy cập | URL có userinfo, query token, signed URL, session ID, authorization header | Loại bỏ hoặc thay bằng nhãn an toàn; không ghi URL nguyên vẹn. |

Không nên coi một giá trị là an toàn chỉ vì tên khóa không chứa từ `password` hay `token`. Ví dụ, một URL có thể chứa credential trong phần userinfo hoặc chữ ký trong query string; một exception message có thể in lại header xác thực. Cần đánh giá cả nội dung và ngữ cảnh sử dụng.

## 3. Ưu tiên allowlist thay vì in toàn bộ rồi tìm cách che

Biện pháp chính là tạo một cấu hình tóm tắt riêng cho log bằng allowlist. Chỉ các trường đã được chọn, có kiểu và miền giá trị được xác định mới được đưa vào báo cáo.

### 3.1. Chọn trường theo nhu cầu chẩn đoán

Một allowlist có thể gồm:

- `run_id`, `build_id`, commit SHA và revision cấu hình đã được phê duyệt.
- Tên môi trường hoặc profile kiểm thử.
- Browser logic, phiên bản browser và chế độ headless.
- Timeout, số worker, retry count và chế độ chạy.
- Feature flag dạng boolean liên quan trực tiếp đến test.
- Phiên bản schema hoặc migration nếu có ảnh hưởng đến kết quả.
- Mã runner hoặc loại runner đã được chuẩn hóa, nếu cần so sánh giữa worker.

Không đưa nguyên object config vào allowlist. Mỗi trường cần có chủ sở hữu, kiểu dữ liệu và giá trị hợp lệ. Các giá trị tự do như URL, command line, đường dẫn home, secret reference hoặc request body cần được xem xét riêng trước khi cho phép ghi.

### 3.2. Ví dụ tạo bản tóm tắt an toàn bằng Python

Giả sử ứng dụng có cấu hình lồng nhau. Thay vì serialize toàn bộ `config`, hãy dựng một object mới chỉ chứa các trường đã được duyệt:

```python
import json
import logging

logger = logging.getLogger(__name__)

ALLOWED_ENVIRONMENTS = {"qa", "staging"}
ALLOWED_BROWSERS = {"chromium", "firefox", "webkit"}


def safe_config_summary(config):
    environment = config["environment"]["name"]
    browser = config["browser"]["name"]
    workers = config["execution"]["parallel_workers"]
    timeout = config["test_run"]["timeout_seconds"]
    headless = config["browser"]["headless"]
    payment_callback_v2 = config["features"]["payment_callback_v2"]
    config_revision = config["metadata"]["config_revision"]

    if environment not in ALLOWED_ENVIRONMENTS:
        raise ValueError("Unsupported environment in run configuration")
    if browser not in ALLOWED_BROWSERS:
        raise ValueError("Unsupported browser in run configuration")
    if type(workers) is not int or workers < 1:
        raise ValueError("parallel_workers must be a positive integer")
    if type(timeout) not in (int, float) or timeout <= 0:
        raise ValueError("timeout_seconds must be a positive number")
    if type(headless) is not bool:
        raise ValueError("headless must be a boolean")
    if type(payment_callback_v2) is not bool:
        raise ValueError("payment_callback_v2 must be a boolean")
    if not isinstance(config_revision, str) or not config_revision:
        raise ValueError("config_revision must be a non-empty string")

    return {
        "environment": environment,
        "browser": browser,
        "headless": headless,
        "parallel_workers": workers,
        "timeout_seconds": timeout,
        "payment_callback_v2": payment_callback_v2,
        "config_revision": config_revision,
    }


summary = safe_config_summary(config)
logger.info(
    "test_run_config=%s",
    json.dumps(summary, sort_keys=True),
)
```

Đoạn mã minh họa cách tạo object mới từ những trường có kiểu và miền giá trị đã biết. Trong code thực tế, cần kiểm tra cả `payment_callback_v2` và `config_revision` theo schema tương ứng. Không thêm trường mới vào summary chỉ để tiện debug mà chưa xem xét khả năng lộ dữ liệu.

### 3.3. Không dùng repr hoặc dump toàn bộ object

Các cách ghi sau có rủi ro cao:

```python
logger.debug("config=%s", config)
logger.debug("config=%r", config)
logger.debug("environment=%s", os.environ)
logger.debug("settings=%s", vars(settings))
```

Các lệnh trên có thể in mọi trường, kể cả trường được thêm vào trong tương lai mà người viết log không biết. Khi schema thay đổi, log có thể bắt đầu chứa secret mà không có thay đổi nào trong đoạn code ghi log.

Hãy gọi hàm tạo summary có allowlist và chỉ log kết quả đã được kiểm tra. Nếu cần điều tra một trường mới, thêm trường đó qua review và kiểm tra tác động trước khi phát hành.

## 4. Redaction là lớp phòng vệ bổ sung

Allowlist giúp giảm dữ liệu đi vào log ngay từ đầu. Redaction là lớp bảo vệ bổ sung cho những đầu ra có cấu trúc phức tạp, chẳng hạn exception, request metadata hoặc snapshot cấu hình đã chọn.

### 4.1. Nhận diện khóa nhạy cảm trong dữ liệu lồng nhau

Nếu phải xử lý một mapping có nhiều cấp, có thể dùng bộ lọc đệ quy để che các khóa nhạy cảm đã biết:

```python
SENSITIVE_KEY_PARTS = (
    "password",
    "passwd",
    "token",
    "secret",
    "authorization",
    "cookie",
    "api_key",
    "private_key",
    "credential",
)


def is_sensitive_key(key):
    normalized = str(key).lower().replace("-", "_")
    return any(part in normalized for part in SENSITIVE_KEY_PARTS)


def redact_mapping(value):
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            if is_sensitive_key(key):
                result[key] = "[REDACTED]"
            else:
                result[key] = redact_mapping(item)
        return result

    if isinstance(value, list):
        return [redact_mapping(item) for item in value]

    if isinstance(value, tuple):
        return tuple(redact_mapping(item) for item in value)

    return value
```

Ví dụ sử dụng:

```python
safe_view = redact_mapping(config_for_diagnostics)
logger.info("diagnostic_config=%s", json.dumps(safe_view, sort_keys=True))
```

Đây chỉ là lớp phòng vệ bổ sung. Nó không thể bảo đảm che hết mọi bí mật vì secret có thể nằm trong trường tên chung như `value`, trong chuỗi tự do, URL, exception hoặc nội dung đã mã hóa. Vì vậy, không dùng redaction đệ quy làm lý do để in toàn bộ cấu hình.

### 4.2. Xử lý URL, header và chuỗi tự do

URL có thể chứa username/password trong userinfo, token trong query string hoặc chữ ký trong fragment. Khi cần ghi nhận endpoint, ưu tiên log tên dịch vụ hoặc host đã được duyệt. Nếu cần giữ thông tin URL để chẩn đoán, hãy parse và chỉ lấy các thành phần cho phép; không ghi nguyên URL.

Ví dụ lấy scheme và hostname từ một URL đã được kiểm tra:

```python
from urllib.parse import urlsplit


def safe_url_origin(url):
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        return "[URL REDACTED]"
    return f"{parts.scheme}://{parts.hostname}"
```

Hostname nội bộ cũng có thể là thông tin nhạy cảm. Chỉ ghi origin nếu chính sách log cho phép; nếu không, dùng tên định danh dịch vụ như `payment-provider-sandbox`.

Đối với HTTP header, không log toàn bộ dictionary. Chỉ cho phép một số header phục vụ correlation như `traceparent` hoặc `x-request-id` nếu chúng không chứa thông tin xác thực và được chính sách phê duyệt. Luôn loại `Authorization`, `Cookie`, `Set-Cookie` và các header credential tương tự.

### 4.3. Redaction không thay thế kiểm soát nguồn dữ liệu

Một chuỗi bí mật có thể xuất hiện trong thông báo lỗi, stack trace, SQL statement, command line hoặc nội dung response. Không có một biểu thức chính quy nào nhận diện hoàn hảo tất cả secret. Đầu ra an toàn cần được kiểm soát ở nơi tạo dữ liệu, nơi serialize và nơi lưu trữ.

Nếu dùng secret wrapper hoặc kiểu dữ liệu chuyên biệt, hãy giữ secret trong wrapper và dùng serializer được thiết kế để trả về giá trị che. Tránh gọi hàm lấy giá trị thật chỉ để log hoặc debug. Cũng không nên hash secret yếu hoặc có không gian giá trị nhỏ để đưa vào log; hash có thể bị dò ngược bằng thử đoán.

## 5. Những vị trí dễ làm lộ cấu hình và secret

Secret không chỉ bị lộ qua câu lệnh `print(config)`. Cần kiểm tra toàn bộ đường đi của dữ liệu trong quá trình thực thi.

| Vị trí | Nguy cơ | Cách kiểm soát |
|---|---|---|
| Log ứng dụng và test framework | Debug log hoặc exception in lại object cấu hình. | Dùng logger có allowlist; kiểm soát mức log; lọc exception trước khi ghi. |
| Stdout/stderr của CI | Lệnh shell in biến môi trường hoặc bật trace lệnh. | Không dump environment; tắt shell tracing tại vùng xử lý secret; dùng secret masking của CI như lớp bổ sung. |
| HTTP request/response log | Authorization, cookie, query token hoặc payload nhạy cảm bị ghi lại. | Chỉ log header allowlist; mask trường dữ liệu; bỏ query và body nếu không cần. |
| Screenshot và video | Token, email, dữ liệu khách hàng hoặc thông tin cấu hình xuất hiện trên giao diện. | Dùng dữ liệu giả; che vùng nhạy cảm; giới hạn quyền truy cập và thời hạn lưu. |
| Browser trace/HAR | Có thể chứa request header, cookie, URL và response body. | Cấu hình thu thập an toàn, sanitize trước khi upload và giới hạn quyền đọc. |
| Crash dump và diagnostic bundle | Có thể chứa nội dung bộ nhớ, biến môi trường và secret. | Chỉ bật khi cần; giới hạn quyền, thời hạn và quy trình chia sẻ. |
| Artifact và báo cáo test | File cấu hình, file `.env`, log hoặc dump được upload tự động. | Dùng allowlist artifact; loại file secret; rà soát trước khi publish. |
| Command line và process list | Credential truyền qua argument có thể xuất hiện trong process listing hoặc log lệnh. | Dùng secret binding, stdin hoặc file tạm với quyền hạn chế theo khả năng công cụ; tránh secret trong argument. |
| Issue, chat và ticket defect | Người báo lỗi dán log hoặc config nguyên bản. | Cung cấp mẫu báo cáo đã redact và hướng dẫn không đính kèm secret. |

Secret masking của CI không phải bảo đảm tuyệt đối. Nền tảng có thể không che được secret đã biến đổi, encode, cắt ngắn hoặc xuất hiện trong một định dạng không nhận diện. Cần ngăn secret đi vào log từ đầu.

## 6. Ghi log có cấu trúc và truy vết nguồn cấu hình

Một báo cáo cấu hình hữu ích nên cho biết giá trị nào được sử dụng và nguồn nào cung cấp giá trị đó, mà không cần ghi nội dung bí mật.

### 6.1. Ghi định danh và revision thay vì nội dung file

Các thông tin thường hữu ích:

- Run ID, build ID và commit SHA.
- Environment profile và revision cấu hình.
- Browser/runtime version và runner image.
- Tên suite, selector và số lượng test được chọn.
- Danh sách override được phê duyệt, gồm tên khóa, nguồn và lý do.
- Kết quả validate schema và thời điểm tạo snapshot.

Không nhất thiết phải ghi đường dẫn tuyệt đối tới file cấu hình vì nó có thể chứa username hoặc cấu trúc thư mục nội bộ. Có thể ghi tên profile, revision hoặc định danh record. Secret reference cũng có thể tiết lộ tên dự án, môi trường hoặc chức năng; chỉ ghi nếu chính sách cho phép và thực sự cần thiết.

### 6.2. Tách cấu hình hiệu lực khỏi secret resolution

Snapshot chẩn đoán nên lưu các giá trị không nhạy cảm và trạng thái resolve của secret. Ví dụ:

```json
{
  "run_id": "RUN-2026-12-11-014",
  "environment": "qa",
  "config_revision": "qa-profile-rev-18",
  "browser": "chromium",
  "headless": true,
  "parallel_workers": 4,
  "timeout_seconds": 20,
  "payment_callback_v2": true,
  "payment_provider_credential": "configured"
}
```

Trường `payment_provider_credential` chỉ cho biết credential đã được cấu hình. Không đưa token, secret reference nhạy cảm, giá trị hash hay một phần token vào snapshot để thay thế.

### 6.3. Phân biệt cấu hình dự kiến và cấu hình hiệu lực

Khi điều tra, đôi khi cần biết một giá trị có bị ghi đè hay không. Có thể ghi:

```text
parallel_workers: value=4 source=runner-capability
timeout_seconds: value=20 source=shared-config
environment: value=qa source=pipeline-profile
payment_provider_credential: state=configured source=secret-provider
```

Không ghi giá trị bí mật hoặc đường dẫn secret. Với override, lưu mã yêu cầu, nguồn và phạm vi áp dụng. Điều này giúp phát hiện một lần chạy dùng giá trị khác mặc định mà không làm lộ dữ liệu xác thực.

## 7. Ví dụ thiết kế logger an toàn

Một hàm log cấu hình nên nhận summary đã được tạo và xác thực, thay vì nhận object cấu hình gốc. Cách tách này giúp giảm khả năng một người gọi hàm log vô tình truyền toàn bộ cấu hình.

```python
import json
import logging

logger = logging.getLogger("test-run")


def log_config_summary(summary):
    allowed_fields = {
        "run_id",
        "environment",
        "config_revision",
        "browser",
        "headless",
        "parallel_workers",
        "timeout_seconds",
        "payment_callback_v2",
        "payment_provider_credential",
    }

    unexpected = set(summary) - allowed_fields
    if unexpected:
        raise ValueError(
            "Unexpected fields in config summary: "
            + ", ".join(sorted(unexpected))
        )

    logger.info(
        "test_run_config=%s",
        json.dumps(summary, sort_keys=True),
    )
```

Trong triển khai thực tế, cần kiểm tra kiểu và miền giá trị của từng trường trong `summary`, đồng thời kiểm soát nguồn tạo summary. Việc kiểm tra tên khóa giúp ngăn trường ngoài allowlist lọt vào, nhưng không phát hiện một secret bị đặt nhầm vào trường có tên hợp lệ. Do đó, schema và miền giá trị của trường cũng phải được kiểm tra.

Không nên thêm tham số `include_secrets=True` hoặc chế độ “dump đầy đủ khi debug” vào logger dùng chung. Nếu cần điều tra sâu, hãy dùng công cụ truy cập có kiểm soát tới nguồn secret hoặc môi trường chạy, không đưa secret vào log.

## 8. Kiểm thử cơ chế chống rò rỉ

Quy tắc logging an toàn cần được kiểm thử như một phần của test suite. Chỉ review bằng mắt không đủ, vì trường mới hoặc một nhánh exception có thể làm secret lọt vào log sau này.

### 8.1. Dùng canary secret giả

Trong test, tạo một giá trị giả có dấu hiệu nhận diện rõ, ví dụ `CANARY_SECRET_DO_NOT_LOG_7F3A`. Không dùng credential thật. Đưa giá trị này vào các trường có tên nhạy cảm và một số trường lồng nhau, sau đó gọi serializer/logger.

Kiểm tra:

- Canary không xuất hiện trong log, stdout hoặc snapshot.
- Khóa nhạy cảm được bỏ qua hoặc thay bằng `[REDACTED]`.
- Các trường không nhạy cảm cần cho chẩn đoán vẫn xuất hiện.
- URL có userinfo/query token không xuất hiện nguyên vẹn.
- Exception và thông báo lỗi không làm lộ canary.

### 8.2. Ví dụ kiểm tra output của hàm redaction

```python
def test_redaction_hides_nested_secret_values():
    canary = "CANARY_SECRET_DO_NOT_LOG_7F3A"
    source = {
        "environment": {"name": "qa"},
        "services": {
            "payment": {
                "api_token": canary,
                "timeout_seconds": 20,
            }
        },
    }

    result = redact_mapping(source)
    rendered = json.dumps(result)

    assert canary not in rendered
    assert result["environment"]["name"] == "qa"
    assert result["services"]["payment"]["api_token"] == "[REDACTED]"
    assert result["services"]["payment"]["timeout_seconds"] == 20
```

Đây là test cho bộ lọc đệ quy minh họa. Cần có thêm test cho allowlist summary, logger thực tế, URL, header, exception, CI output và artifact. Kiểm tra đầu ra cuối cùng ở nơi log được serialize hoặc upload, không chỉ kiểm tra object trung gian.

### 8.3. Kiểm tra hồi quy khi schema thay đổi

Khi thêm trường cấu hình, yêu cầu review phải trả lời:

- Trường có thể chứa secret hoặc dữ liệu cá nhân không?
- Trường có được phép xuất hiện trong log không?
- Có cần validator, redaction rule hoặc test canary mới không?
- Artifact, trace và report có thu thập trường này tự động không?
- Người đọc log có cần quyền đặc biệt để xem giá trị không?

Có thể thêm kiểm tra tĩnh để phát hiện các đoạn code serialize toàn bộ `config`, `os.environ`, settings object hoặc request headers. Kiểm tra tĩnh là tín hiệu hỗ trợ review; cần đánh giá ngữ cảnh vì một số đoạn serialize có thể nằm trong code xử lý nội bộ không ghi log.

## 9. Quyền truy cập, lưu giữ và chia sẻ log

Ngay cả log đã redact vẫn có thể chứa thông tin nội bộ như tên host, topology dịch vụ, đường dẫn workspace hoặc định danh người dùng thử nghiệm. Vì vậy, cần kiểm soát log theo phân loại dữ liệu và mục đích sử dụng.

- Chỉ cấp quyền đọc log và artifact cho nhóm cần chẩn đoán.
- Thiết lập thời hạn lưu phù hợp với chính sách kiểm thử và điều tra defect.
- Dùng nơi lưu trữ được quản lý, có kiểm soát truy cập và audit khi cần.
- Rà soát file trước khi đính kèm vào ticket, chat hoặc báo cáo bên ngoài nhóm.
- Không sao chép log production hoặc dữ liệu khách hàng thật vào môi trường kiểm thử nếu chưa có phê duyệt và biện pháp bảo vệ phù hợp.
- Nếu phát hiện secret trong log đã upload, xử lý như sự cố lộ credential: hạn chế truy cập, thu hồi/xoay vòng secret và đánh giá các bản sao liên quan theo quy trình của tổ chức.

Không coi việc log đã hết thời hạn lưu là bằng chứng secret không còn bị lộ; artifact có thể đã được tải xuống hoặc sao chép sang hệ thống khác.

## 10. Checklist trước khi bật log cấu hình

Trước khi đưa báo cáo cấu hình vào local test hoặc CI/CD, hãy xác nhận:

- [ ] Đã xác định câu hỏi chẩn đoán mà mỗi trường log cần trả lời.
- [ ] Có allowlist riêng cho cấu hình summary; không serialize object cấu hình gốc.
- [ ] Trường được phép log có kiểu, miền giá trị và owner rõ ràng.
- [ ] Password, token, API key, cookie, private key và credential không được ghi.
- [ ] URL, header, exception, command line và chuỗi tự do đã được xem xét.
- [ ] Secret reference và dữ liệu vận hành nội bộ chỉ được ghi khi chính sách cho phép.
- [ ] Snapshot ghi revision/nguồn cấu hình cần thiết và không chứa secret.
- [ ] Redaction được dùng như lớp bổ sung, không thay thế allowlist.
- [ ] Log, trace, HAR, screenshot, crash dump và CI artifacts có quy tắc bảo vệ riêng.
- [ ] Có test canary xác minh secret giả không xuất hiện trong đầu ra.
- [ ] Có kiểm tra khi schema hoặc logger thay đổi.
- [ ] Quyền đọc, thời hạn lưu và quy trình chia sẻ log đã được xác định.

Nếu chưa xác định được một trường có an toàn để ghi hay không, hãy loại trường đó khỏi summary cho tới khi có quyết định rõ ràng. Khi cần chẩn đoán sâu, ưu tiên truy cập nguồn cấu hình hoặc secret qua công cụ được phân quyền thay vì mở rộng log thành bản dump toàn bộ.

## 11. Duy trì an toàn khi vận hành test suite

Logging thay đổi theo thời gian cùng với schema, framework, plugin và pipeline. Một plugin mới có thể tự ghi request header; một chế độ trace có thể lưu cookie; một exception mới có thể đưa URL đầy đủ vào message. Vì vậy, cần rà soát đầu ra thực tế sau khi nâng cấp công cụ hoặc bật chế độ debug.

Định kỳ kiểm tra các log và artifact mẫu từ local, runner CI, browser automation và dịch vụ tích hợp. Xác nhận chính sách redact vẫn hoạt động, canary test vẫn chạy và các trường mới chưa bị đưa vào output ngoài allowlist. Theo dõi cả stdout/stderr, file log, báo cáo HTML, trace, HAR và diagnostic bundle.

Khi có sự cố rò rỉ, lưu bằng chứng theo quy trình ứng phó nhưng không tiếp tục phát tán giá trị nhạy cảm. Thu hồi hoặc xoay vòng credential bị ảnh hưởng, giới hạn truy cập các bản log liên quan và cập nhật test chống rò rỉ để ngăn lỗi lặp lại.

Một báo cáo cấu hình tốt cho biết đủ thông tin để tái lập và phân tích test run: môi trường, phiên bản, browser, timeout, worker, feature flag và revision. Khi chỉ những trường cần thiết được phép xuất hiện, nhóm vẫn có thể chẩn đoán lỗi mà giảm đáng kể nguy cơ lộ secret qua log và artifact.
