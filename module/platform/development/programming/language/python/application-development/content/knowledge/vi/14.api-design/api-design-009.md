# Thiết kế webhook, xác minh nguồn gửi và xử lý sự kiện trùng lặp

> **Trọng tâm bài học:** Thiết kế đường đi của webhook từ xác minh nguồn gửi đến lưu inbox và cập nhật nghiệp vụ có thể khôi phục khi giao lại. **Nguyên tắc cốt lõi:** Chỉ xác nhận sau khi lưu nhận bền vững; chữ ký, timestamp, chống trùng và xử lý sai thứ tự là những lớp có trách nhiệm khác nhau.

## Mục tiêu học tập

- Phân biệt Event ID, Delivery ID và Attempt ID để chọn khóa chống trùng đúng phạm vi nguồn và tài khoản.
- Xây dựng bộ xác minh HMAC trên raw body với giới hạn kích thước, cửa sổ thời gian và khóa được cấu hình phía máy chủ.
- Thiết kế giao dịch inbox, cập nhật nghiệp vụ và outbox để xác định chính xác ranh giới idempotency.
- Xử lý retry, sự kiện đến muộn và xung đột cùng Event ID theo hợp đồng đã công bố.
- Kiểm chứng một luồng tiếp nhận cục bộ bằng fixture an toàn, kết quả lưu trữ và checklist vận hành.

## 1. Mô hình giao nhận và những cam kết cần hiểu đúng

Webhook là cơ chế để một hệ thống chủ động gửi yêu cầu HTTP tới hệ thống đã đăng ký khi có sự kiện. Thay vì liên tục hỏi “đơn hàng đã đổi trạng thái chưa?”, ứng dụng nhận thông báo khi điều đó xảy ra.

Trong ứng dụng Python, webhook nối API với cơ sở dữ liệu, worker xử lý nền và các dịch vụ bên ngoài. Một endpoint nhận được JSON chưa phải là một hệ thống webhook đáng tin cậy. Thiết kế cần trả lời được bốn câu hỏi:

- Sự kiện thuộc nguồn và tài khoản nào, có được xác thực đúng không?
- Khi trả thành công, hệ thống đã lưu được những gì?
- Nếu một sự kiện đến nhiều lần hoặc sai thứ tự thì dữ liệu có còn đúng không?
- Nếu một tiến trình dừng giữa chừng thì ai sẽ tiếp tục công việc?

Bài học dùng một tích hợp quản lý đơn hàng giả định. Tất cả ID, khóa và thông điệp trong ví dụ là dữ liệu minh họa. Mã xác minh và fixture chỉ thao tác trong bộ nhớ cục bộ, không gửi HTTP và không dùng thông tin của hệ thống thật.

### 1.1 Webhook khác một lời gọi hàm từ xa

Bên phát sinh sự kiện và bên nhận không cùng một giao dịch cơ sở dữ liệu. Giữa hai hệ thống có mạng, proxy, timeout, hàng đợi và các tiến trình có thể khởi động lại.

Một chuỗi giao nhận bình thường có thể diễn ra như sau:

1. Hệ thống nguồn cập nhật đơn hàng và ghi sự kiện cần phát.
2. Bộ gửi chuyển sự kiện thành một yêu cầu HTTP có chữ ký.
3. Endpoint nhận xác minh yêu cầu rồi lưu sự kiện bền vững.
4. Endpoint trả `202 Accepted`.
5. Worker đọc sự kiện đã lưu và cập nhật dữ liệu nghiệp vụ.

Nếu bước 4 không đến được bên gửi dù bước 3 đã thành công, bên gửi có thể thử lại. Bên nhận phải chấp nhận tình huống này như một phần của giao thức, không coi mọi lần nhận trùng là một lỗi bất thường.

### 1.2 Phân biệt các bảo đảm

| Thuật ngữ | Ý nghĩa thực tế | Hệ quả thiết kế |
|---|---|---|
| At-most-once | Không cố giao lại một thông điệp đã gửi | Có nguy cơ mất sự kiện khi lỗi mạng |
| At-least-once | Có thể giao lại cho tới khi được xác nhận trong giới hạn chính sách | Bên nhận phải xử lý trùng lặp |
| Idempotent | Thực hiện lại cùng một thao tác không tạo thêm tác động nghiệp vụ | Cần xác định khóa và ranh giới tác động |
| Exactly-once | Một cam kết mạnh, chỉ có ý nghĩa khi nêu rõ phạm vi | Không suy ra từ HTTP `2xx`, hàng đợi hay một bảng chống trùng |

Trong thực tế, nhiều tích hợp hướng tới giao nhận at-least-once trong một khoảng lưu giữ và retry hữu hạn. Hết khoảng đó, sự kiện vẫn có thể không đến nơi. Vì vậy, cần cả xử lý trùng lặp lẫn đối soát dữ liệu bị thiếu.

Mục tiêu hợp lý là: **có thể nhận lại một sự kiện nhiều lần nhưng tác động nghiệp vụ đã xác định chỉ được ghi nhận một lần**. Một giao dịch cơ sở dữ liệu có thể bảo vệ cập nhật nội bộ. Nó không tự bao trùm một email, một lệnh tới dịch vụ khác hay bất kỳ tác động bên ngoài nào.

## 2. Thiết kế hợp đồng sự kiện trước khi viết endpoint

Một sự kiện nên mô tả điều đã xảy ra và có danh tính ổn định. Không dùng timestamp hoặc toàn bộ nội dung JSON làm danh tính duy nhất.

```json
{
  "id": "evt_demo_1042",
  "type": "order.fulfilled",
  "schema_version": "1",
  "occurred_at": "2030-01-15T08:00:00Z",
  "subject": {
    "type": "order",
    "id": "ord_demo_81",
    "version": 7
  },
  "data": {
    "order_id": "ord_demo_81",
    "fulfillment_status": "fulfilled"
  }
}
```

Các trường phục vụ các mục đích khác nhau:

- `id`: định danh sự kiện, giữ nguyên qua mọi lần giao lại của cùng sự kiện.
- `type`: giúp định tuyến tới handler và xác định schema phù hợp.
- `schema_version`: phiên bản hợp đồng dữ liệu, không phải số thứ tự giao nhận.
- `occurred_at`: thời điểm nghiệp vụ phát sinh sự kiện, dùng cho hiển thị, điều tra và đối soát.
- `subject.id`: thực thể nghiệp vụ liên quan.
- `subject.version`: phiên bản tăng đơn điệu của thực thể, nếu nguồn cam kết có trường này.
- `data`: dữ liệu tối thiểu người nhận cần. Không đính kèm bí mật hoặc dữ liệu cá nhân không cần thiết.

### 2.1 Ba loại ID không được đánh đồng

| ID | Phạm vi | Có đổi khi retry không? |
|---|---|---|
| Event ID | Một sự kiện nghiệp vụ | Không |
| Delivery ID | Một lần giao tới một subscription | Theo hợp đồng, có thể giữ nguyên qua các attempt |
| Attempt ID | Một lần thử HTTP cụ thể | Có |

Hợp đồng phải nói rõ cách định nghĩa delivery. Đừng dựa vào tên header để đoán. Khóa chống trùng nghiệp vụ thường dựa trên Event ID cùng phạm vi nguồn hoặc tài khoản, không dựa trên Attempt ID.

### 2.2 Cam kết cần công bố

Tài liệu tích hợp nên nêu ít nhất:

- Endpoint, phương thức HTTP, kiểu nội dung và giới hạn kích thước.
- Các loại sự kiện đăng ký được và phiên bản schema hỗ trợ.
- Event ID có duy nhất toàn cục, theo tài khoản hay theo subscription.
- Có hay không bảo đảm thứ tự; cách xử lý sự kiện đến muộn.
- Định dạng chữ ký, dữ liệu được ký, timestamp và chính sách thay khóa.
- Timeout, mã phản hồi được xem là thành công, lịch retry và thời hạn lưu giữ.
- Cơ chế gửi lại theo yêu cầu và cách đối soát nếu sự kiện bị bỏ lỡ.

Không thay đổi ý nghĩa một trường cũ chỉ vì JSON vẫn parse được. Thêm một giá trị enum hoặc một loại sự kiện cũng có thể làm consumer cũ không hiểu. Cần quy tắc tiến hóa schema và cách xử lý dữ liệu chưa hỗ trợ.

## 3. Xác minh nguồn gửi: ký đúng dữ liệu, dùng đúng khóa

### 3.1 HTTPS và chữ ký giải quyết hai việc khác nhau

HTTPS bảo vệ đường truyền và cho bên gửi xác minh máy chủ đích. Một endpoint công khai vẫn cần xác thực rằng yêu cầu được tạo bởi bên có quyền gửi webhook.

Một cách phổ biến là dùng HMAC với khóa bí mật chia sẻ. Bên gửi và bên nhận cùng tính mã xác thực trên thông điệp đã thống nhất rồi so sánh kết quả.

HMAC xác nhận rằng bên tạo thông điệp biết khóa. Nó không chứng minh một máy vật lý cụ thể đã gửi yêu cầu và không cung cấp tính chống chối bỏ, vì cả hai bên cùng biết khóa. Nếu cần mô hình khóa bất đối xứng, dùng giao thức chữ ký được nhà cung cấp công bố và quản lý khóa công khai tương ứng.

Trong tích hợp thật, ưu tiên thư viện xác minh chính thức nếu có. Không lấy định dạng minh họa ở đây áp dụng cho một nhà cung cấp có giao thức khác.

### 3.2 Một hợp đồng chữ ký minh họa

Giả sử hai hệ thống do đội phát triển kiểm soát cùng quy ước:

```text
X-Webhook-Key-Id: demo-key-1
X-Webhook-Timestamp: 1894694400
X-Webhook-Signature: v1=<64 ký tự hex chữ thường>

signed_bytes = ASCII(timestamp) + b"." + raw_body
signature = HMAC-SHA256(secret, signed_bytes).hexdigest()
```

Trong hợp đồng này:

- Timestamp là thời điểm tạo **lần thử giao hiện tại**, tính bằng giây Unix.
- Mỗi lần retry giữ nguyên Event ID và byte body, nhưng tạo timestamp và chữ ký mới.
- Khóa gắn với cấu hình subscription mà bên nhận đã biết, không lấy từ `data` trong body.
- `Key-Id` chỉ chọn khóa trong tập khóa đã được cấu hình cho subscription đó. Nó không được phép chọn tenant hoặc tải một khóa tùy ý từ mạng.
- Header chữ ký chỉ có đúng một giá trị theo định dạng trên. Nếu hỗ trợ nhiều chữ ký khi luân chuyển khóa, phải định nghĩa một định dạng khác và kiểm thử riêng.

Nếu hệ thống cần dựa vào loại sự kiện, tenant hoặc một định danh trong header để ra quyết định nghiệp vụ, hãy đưa giá trị đó vào phần được ký hoặc đối chiếu với body đã xác minh và cấu hình máy chủ. Đừng tin các header phụ chỉ vì một header chữ ký khác hợp lệ.

### 3.3 Xác minh byte gốc

Điều này không tương đương:

```python
# Không dùng để xác minh chữ ký của raw body.
reencoded = json.dumps(parsed_json).encode("utf-8")
```

Khoảng trắng, thứ tự khóa, escape Unicode và định dạng số đều có thể thay đổi khi parse rồi serialize lại. Chữ ký phải được tính trên đúng byte mà hợp đồng yêu cầu.

Ở tầng WSGI hoặc ASGI, hãy đọc và giữ raw body một lần, áp dụng giới hạn kích thước, xác minh chữ ký rồi mới giải mã JSON. Middleware hoặc reverse proxy không được âm thầm biến đổi body mà chữ ký bao phủ. Nếu giao thức không hỗ trợ nén request, từ chối `Content-Encoding` thay vì tự đoán dữ liệu nào cần ký.

### 3.4 Timestamp không thay thế chống trùng

Một cửa sổ thời gian giới hạn độ cũ của yêu cầu được chấp nhận. Đồng hồ hai bên phải đồng bộ và cần cho phép độ lệch tương lai nhỏ có chủ đích.

Ví dụ chính sách minh họa:

- Chấp nhận timestamp không cũ quá 300 giây.
- Cho phép lệch về tương lai tối đa 30 giây.
- Dùng đồng hồ UTC được hệ điều hành đồng bộ.

Các số này là lựa chọn thiết kế của ví dụ, không phải chuẩn chung. Cửa sổ phù hợp phụ thuộc giao thức và độ trễ thực tế. Một sự kiện phát sinh từ hôm trước vẫn có thể hợp lệ nếu được gửi lại hôm nay với timestamp giao nhận mới. Không dùng `occurred_at` làm timestamp kiểm tra độ mới của yêu cầu HTTP.

Cửa sổ thời gian cũng không ngăn cùng một yêu cầu được nhận nhiều lần bên trong cửa sổ. Việc đó cần kho chống trùng bền vững.

## 4. Bộ xác minh Python độc lập với framework

Đoạn mã dưới đây chỉ dùng thư viện chuẩn để làm rõ thuật toán của **hợp đồng minh họa**. Đây là hàm thuần: không đọc biến môi trường, không mở cổng mạng, không ghi cơ sở dữ liệu. Adapter HTTP chịu trách nhiệm lấy đúng một giá trị cho từng header và ánh xạ lỗi sang phản hồi thích hợp.

```python
from dataclasses import dataclass
import hashlib
import hmac
import re
from collections.abc import Mapping


class VerificationError(ValueError):
    pass


@dataclass(frozen=True)
class VerifiedBody:
    raw_body: bytes
    key_id: str
    sent_at: int


def verify_webhook(
    *,
    raw_body: bytes,
    key_id: str,
    timestamp: str,
    signature: str,
    keys: Mapping[str, bytes],
    now: int,
    max_age: int = 300,
    max_future_skew: int = 30,
    max_body_bytes: int = 262_144,
) -> VerifiedBody:
    # keys đã được giới hạn cho đúng subscription ở phía máy chủ.
    if len(raw_body) > max_body_bytes:
        raise VerificationError("body_too_large")
    if re.fullmatch(r"[0-9]{1,12}", timestamp) is None:
        raise VerificationError("invalid_timestamp")
    if re.fullmatch(r"v1=[0-9a-f]{64}", signature) is None:
        raise VerificationError("invalid_signature_format")

    secret = keys.get(key_id)
    if secret is None:
        raise VerificationError("verification_failed")

    sent_at = int(timestamp)
    if sent_at < now - max_age or sent_at > now + max_future_skew:
        raise VerificationError("timestamp_outside_window")

    signed_bytes = timestamp.encode("ascii") + b"." + raw_body
    expected = hmac.new(secret, signed_bytes, hashlib.sha256).hexdigest()
    received = signature.removeprefix("v1=")
    if not hmac.compare_digest(expected, received):
        raise VerificationError("verification_failed")

    return VerifiedBody(raw_body=raw_body, key_id=key_id, sent_at=sent_at)
```

`hmac.compare_digest` dùng phép so sánh phù hợp cho giá trị xác thực, thay cho toán tử `==`. Việc so sánh đúng không bù được cho lỗi chọn nhầm khóa hoặc ký nhầm dữ liệu.

Một số ràng buộc nằm ngoài hàm:

- Giới hạn body ngay khi đọc stream, không đợi tải hết một request rất lớn mới kiểm tra `len`.
- Giới hạn số lượng và chiều dài header ở máy chủ HTTP hoặc proxy.
- Với hợp đồng này, từ chối thiếu header, header lặp hoặc giá trị đã bị gộp không rõ nghĩa.
- Kiểm tra phương thức, đường dẫn và `Content-Type`; định tuyến tới subscription đang hoạt động.
- Lấy khóa từ secret store hoặc cấu hình triển khai, không hard-code khóa thật trong repo.
- Không trả chi tiết phân biệt “khóa tồn tại” và “khóa không tồn tại” cho client. Mã lỗi nội bộ phục vụ quan sát hệ thống.

## 5. Parse và kiểm tra dữ liệu sau khi xác minh

Chữ ký hợp lệ không đồng nghĩa dữ liệu phù hợp với nghiệp vụ. Nguồn tích hợp có thể gửi loại sự kiện mới, schema mới hoặc dữ liệu không khớp kỳ vọng.

Thứ tự xử lý đề xuất:

```mermaid
flowchart TD
    A["Kiểm tra HTTP và giới hạn tài nguyên"] --> B["Giữ raw body"]
    B --> C{"Chữ ký và timestamp hợp lệ?"}
    C -->|Không| X["Từ chối theo hợp đồng"]
    C -->|Có| D["Parse JSON và kiểm tra schema"]
    D --> E["Gắn nguồn và tài khoản từ cấu hình máy chủ"]
    E --> F["Ghi inbox với khóa duy nhất"]
    F --> G{"Commit thành công?"}
    G -->|Không| Y["Trả lỗi tạm thời, không xác nhận"]
    G -->|Có| H["Trả mã thành công đã thống nhất"]
    H --> I["Worker cập nhật nghiệp vụ trong giao dịch"]
```

Ví dụ dưới đây minh họa phần kiểm tra envelope. Schema của `data` cần được kiểm tra tiếp bởi bộ xác thực theo cặp `(type, schema_version)`.

```python
import json


class EventFormatError(ValueError):
    pass


def reject_non_json_number(value: str):
    # Không chấp nhận các giá trị ngoài chuẩn JSON như NaN hoặc Infinity.
    raise EventFormatError("invalid_number")


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise EventFormatError("duplicate_json_key")
        result[key] = value
    return result


def parse_envelope(verified: VerifiedBody) -> dict:
    try:
        event = json.loads(
            verified.raw_body.decode("utf-8"),
            object_pairs_hook=unique_object,
            parse_constant=reject_non_json_number,
        )
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise EventFormatError("invalid_json") from exc

    if not isinstance(event, dict):
        raise EventFormatError("object_required")

    limits = {"id": 128, "type": 100, "schema_version": 20}
    for name, limit in limits.items():
        value = event.get(name)
        if not isinstance(value, str) or not value or len(value) > limit:
            raise EventFormatError(f"invalid_{name}")

    if not isinstance(event.get("data"), dict):
        raise EventFormatError("invalid_data")
    return event
```

Trong triển khai thật, cần giới hạn độ sâu và độ phức tạp của dữ liệu theo parser hoặc schema được chọn, không chỉ tổng byte. Kiểm tra `occurred_at`, `subject`, enum và các trường nghiệp vụ ở schema cụ thể. Nếu kiểm tra số nguyên bằng Python, lưu ý `bool` là lớp con của `int`; một trường phiên bản thường không được chấp nhận `true` như số phiên bản `1`.

Quy tắc cho loại sự kiện chưa hỗ trợ cần được quyết định trước. Nếu subscription cố ý bỏ qua loại đó, có thể ghi nhận là ignored rồi xác nhận thành công. Nếu đó là sai cấu hình hoặc schema chưa xử lý được, lưu vào vùng cách ly và cảnh báo. Không âm thầm chuyển một sự kiện lạ thành một cập nhật mặc định.

## 6. Inbox bền vững: ranh giới giữa “đã nhận” và “đã xử lý”

### 6.1 Đừng xác nhận trước khi có nơi khôi phục

Một background task nằm trong bộ nhớ của web process không phải là bảo đảm giao nhận. Nếu process bị dừng sau khi trả `2xx`, sự kiện có thể mất mà bên gửi không thử lại nữa.

Bên nhận nên lưu vào một trong hai nơi trước khi xác nhận:

- Bảng inbox trong cơ sở dữ liệu với giao dịch đã commit.
- Hàng đợi bền vững với xác nhận ghi nhận từ broker theo cấu hình độ bền đã chọn.

Bài học dùng inbox làm nguồn công việc chính. Worker có thể polling bảng này. Nếu muốn dùng thêm broker để đánh thức worker, cần tránh khe hở “đã commit inbox nhưng chưa publish”. Có thể dùng outbox cho thông báo đánh thức, hoặc có bộ quét các bản ghi pending để khôi phục. Khi polling inbox đã là cơ chế chính, một thông báo đánh thức bị mất chỉ làm tăng độ trễ, không làm mất việc.

### 6.2 Chọn khóa chống trùng theo miền nghiệp vụ

Ví dụ khóa:

```text
(provider, source_account_id, consumer_scope, event_id)
```

- `provider` phân biệt các nguồn có thể dùng cùng định dạng ID.
- `source_account_id` là tài khoản nguồn đã xác định từ cấu hình tích hợp.
- `consumer_scope` xác định luồng xử lý nghiệp vụ cần thực hiện đúng một lần.
- `event_id` lấy từ envelope đã xác minh.

Nếu hai endpoint trong đợt chuyển đổi cùng phục vụ một luồng nghiệp vụ, chúng phải dùng chung phạm vi chống trùng. Nếu hai consumer cố ý tạo hai tác động độc lập, chúng cần phạm vi riêng. Dùng subscription ID một cách máy móc có thể khiến việc tạo lại subscription làm chạy lại tác động đã hoàn tất.

Không lấy `source_account_id` từ body rồi coi nó là đã được cấp quyền. Khóa hợp lệ cho tài khoản A không được dùng để cập nhật dữ liệu tài khoản B chỉ vì body ghi B.

### 6.3 Ví dụ lược đồ PostgreSQL

Đây là lược đồ minh họa để diễn đạt ràng buộc, không phải yêu cầu chạy migration trong bài học.

```sql
CREATE TABLE webhook_inbox (
    provider          text NOT NULL,
    source_account_id text NOT NULL,
    consumer_scope    text NOT NULL,
    event_id          text NOT NULL,
    event_type        text NOT NULL,
    schema_version    text NOT NULL,
    body_sha256       text NOT NULL,
    raw_body          bytea NOT NULL,
    state             text NOT NULL DEFAULT 'pending',
    attempts          integer NOT NULL DEFAULT 0,
    received_at       timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    next_attempt_at   timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    processed_at      timestamptz,
    last_error_code   text,
    PRIMARY KEY (provider, source_account_id, consumer_scope, event_id),
    CHECK (state IN ('pending', 'retry', 'processed', 'quarantined')),
    CHECK (attempts >= 0)
);

CREATE INDEX webhook_inbox_ready
ON webhook_inbox (next_attempt_at, received_at)
WHERE state IN ('pending', 'retry');
```

`body_sha256` giúp phát hiện cùng Event ID nhưng nội dung khác nhau theo hợp đồng byte body bất biến của ví dụ. Nó không xác thực nguồn gửi; nhiệm vụ đó thuộc chữ ký.

Nếu nhà cung cấp cho phép serialize lại JSON hoặc bổ sung metadata qua lần gửi lại, hash raw body có thể khác dù cùng sự kiện. Khi đó cần định nghĩa dấu vân tay nội dung nghiệp vụ hoặc quy tắc đối chiếu phù hợp giao thức, thay vì tự chuẩn hóa JSON tùy tiện.

### 6.4 Nhận trùng phải nguyên tử

Mẫu “SELECT xem đã có chưa, nếu chưa thì INSERT” có điều kiện tranh chấp khi hai request đến đồng thời. Ràng buộc duy nhất trong cơ sở dữ liệu phải là lớp bảo vệ cuối cùng.

Luồng tiếp nhận ở mức giả mã:

```text
BEGIN
  INSERT inbox với khóa chống trùng và hash body
    ON CONFLICT DO NOTHING

  nếu vừa thêm được:
      giữ state = pending
  nếu đã có:
      đọc bản ghi cùng khóa
      nếu hash trùng:
          coi là giao lại đã được nhận bền vững
      nếu hash khác:
          ghi nhận xung đột, không ghi đè body gốc
COMMIT

chỉ sau commit thành công mới trả kết quả nhận thành công
```

Với PostgreSQL ở mức cô lập mặc định `READ COMMITTED`, truy vấn đọc sau câu lệnh insert xung đột là một câu lệnh riêng để quan sát bản ghi đã được giao dịch thắng cuộc commit. Với mức cô lập khác hoặc lỗi tuần tự hóa, ứng dụng cần xử lý retry giao dịch. Không giả định mọi hệ quản trị có cùng hành vi.

Nếu cùng khóa nhưng hash khác, không chọn body “mới nhất” để thay thế. Đó là vi phạm hợp đồng hoặc lỗi nguồn cần cách ly và điều tra. Chính sách ví dụ trả `409 Conflict`, giữ bản gốc và tạo cảnh báo. Phải thống nhất cách mã này ảnh hưởng tới retry của bên gửi.

Một bản ghi trùng đang pending vẫn có thể được xác nhận: cam kết lúc này là “công việc đã được nhận bền vững”, không phải “nghiệp vụ đã hoàn thành”. Nếu bản ghi đã bị cách ly, endpoint vẫn không được tự tạo thêm một công việc trùng; cần cơ chế sửa lỗi và reprocess có kiểm soát.

## 7. Worker: chống trùng phải bao trùm tác động nghiệp vụ

### 7.1 Giao dịch cho các cập nhật nội bộ

Một worker có thể xử lý các tác động hoàn toàn nằm trong cùng cơ sở dữ liệu bằng giao dịch ngắn:

```text
BEGIN
  SELECT một inbox tới hạn
    WHERE state IN ('pending', 'retry')
    ORDER BY next_attempt_at, received_at
    FOR UPDATE SKIP LOCKED
    LIMIT 1

  nếu không có: COMMIT và chờ vòng sau
  tăng attempts
  kiểm tra schema và điều kiện nghiệp vụ
  cập nhật đơn hàng trong cùng cơ sở dữ liệu
  thêm outbox cho tác động ngoài, nếu có
  đổi inbox thành processed và ghi processed_at
COMMIT
```

Khóa hàng ngăn hai worker cùng xử lý một inbox tại một thời điểm. Cập nhật nghiệp vụ và trạng thái processed nằm trong cùng giao dịch:

- Dừng trước commit: cả hai thay đổi rollback, inbox vẫn có thể được xử lý lại.
- Dừng sau commit: tác động nội bộ và trạng thái hoàn tất đều đã tồn tại.

Đừng gọi API ngoài trong lúc giữ giao dịch này. Timeout dài gây giữ khóa, và rollback không thể thu hồi một tác động bên ngoài đã xảy ra.

Nếu handler thất bại, rollback giao dịch trước. Sau đó, một giao dịch ngắn riêng ghi lại số lần thử, mã lỗi, thời điểm thử tiếp hoặc trạng thái cách ly. Các cập nhật lỗi phải có điều kiện theo trạng thái hiện tại để không ghi đè một bản ghi vừa được worker khác xử lý xong. Không để chính việc ghi log thất bại làm lặp vô hạn một thông điệp mà không ai biết.

Mẫu này phù hợp công việc ngắn trong một cơ sở dữ liệu. Công việc dài thường cần claim có lease, thời hạn và token sở hữu. Khi dùng lease phải xử lý worker cũ tiếp tục chạy sau khi lease hết hạn; chỉ đặt một trường `processing=true` không đủ để giải quyết việc đó.

### 7.2 Tác động bên ngoài cần outbox và idempotency riêng

Giả sử sau khi đơn hàng hoàn tất cần gửi một thông báo qua dịch vụ khác. Thay vì gọi dịch vụ ngay trong giao dịch:

1. Cập nhật đơn hàng và ghi một outbox trong cùng giao dịch với inbox.
2. Dùng khóa duy nhất cho tác động, ví dụ `(event_id, 'notify_fulfillment', recipient_scope)` trong phạm vi nguồn tương ứng.
3. Một publisher đọc outbox và thực hiện yêu cầu ngoài.
4. Khi dịch vụ đích hỗ trợ idempotency key, gửi khóa ổn định cho cùng tác động ở mọi lần retry.
5. Chỉ đánh dấu outbox đã gửi sau khi nhận kết quả theo hợp đồng.

Vẫn tồn tại cửa sổ publisher nhận kết quả thành công nhưng dừng trước khi cập nhật outbox. Khi chạy lại, nó có thể gửi thêm một lần. Idempotency ở dịch vụ đích mới giúp đóng cửa sổ này trong phạm vi mà dịch vụ cam kết.

Nếu đích không hỗ trợ idempotency hoặc tra cứu kết quả theo khóa, không thể hứa tác động ngoài đúng một lần chỉ bằng cơ sở dữ liệu cục bộ. Cần chọn rõ cách chấp nhận trùng, đối soát, hoặc xử lý thủ công trường hợp không biết kết quả. Không đổi khóa idempotency mỗi lần thử.

### 7.3 Chống trùng theo Event ID chưa đủ cho mọi nghiệp vụ

Hai sự kiện có Event ID khác nhau vẫn có thể yêu cầu cùng một tác động nghiệp vụ. Ví dụ, hai loại thông báo cùng nói về một lần hoàn tất đơn hàng.

Vì vậy có hai lớp:

- **Event deduplication:** không chạy lại cùng một sự kiện đã nhận.
- **Business idempotency:** không tạo thêm một tác động đã tồn tại, bằng ràng buộc duy nhất, state machine hoặc khóa nghiệp vụ phù hợp.

Không tự chọn `order_id` làm khóa cho mọi việc. Một đơn hàng có thể có nhiều lần giao hàng, hoàn trả hoặc điều chỉnh hợp lệ. Khóa phải gắn với đúng tác động cần giới hạn.

## 8. Sự kiện đến sai thứ tự và dữ liệu bị thiếu

Chống trùng không tạo ra thứ tự. Sự kiện phiên bản 8 có thể đến trước phiên bản 7, hoặc hai worker có thể xử lý chúng theo thứ tự khác với thứ tự nhận.

Với sự kiện mang ảnh chụp trạng thái đầy đủ và nguồn cam kết `subject.version` tăng đơn điệu, có thể cập nhật có điều kiện:

```sql
UPDATE orders
SET fulfillment_status = :new_status,
    source_version = :incoming_version
WHERE source_account_id = :source_account_id
  AND external_order_id = :order_id
  AND source_version < :incoming_version;
```

Các trường hợp cần phân biệt:

- Phiên bản mới hơn: áp dụng trạng thái mới.
- Phiên bản bằng hoặc cũ hơn: không ghi lùi trạng thái; ghi nhận đã xem xét sự kiện.
- Không tìm thấy thực thể: không kết luận ngay là sự kiện cũ. Có thể cần tạo bản ghi, chờ sự kiện khác hoặc đối soát.
- Bỏ qua một số phiên bản: chỉ an toàn nếu sự kiện là ảnh chụp đủ để thay thế trạng thái hiện tại.

Nếu sự kiện là một delta như “cộng thêm một đơn vị”, việc bỏ qua một phiên bản có thể mất dữ liệu. Khi đó cần kiểm tra chuỗi phiên bản liên tiếp, tạm hoãn để bổ sung phần thiếu, hoặc lấy lại trạng thái chuẩn từ API nguồn.

Không suy thứ tự chỉ từ `occurred_at`: đồng hồ có thể lệch và nhiều sự kiện có thể cùng timestamp. Nếu không có version đáng tin cậy, thiết kế theo state machine nghiệp vụ hoặc dùng API nguồn để lấy trạng thái hiện tại. Webhook khi đó đóng vai trò tín hiệu yêu cầu đồng bộ, không nhất thiết là toàn bộ nguồn sự thật.

## 9. Mã phản hồi và hai vòng retry độc lập

Endpoint nên trả nhanh sau khi đã làm xong xác minh, kiểm tra tối thiểu và lưu nhận bền vững. Giới hạn thời gian cụ thể phải dựa trên timeout do bên gửi công bố.

| Tình huống | Phản hồi minh họa | Xử lý bên trong |
|---|---|---|
| Sự kiện hợp lệ đã lưu bền vững | `202` hoặc mã `2xx` được hợp đồng chấp nhận | Worker tiếp tục xử lý |
| Trùng khóa và cùng nội dung đã lưu | `200` hoặc cùng mã `2xx` đã thống nhất | Không tạo công việc mới |
| Chữ ký hoặc timestamp không hợp lệ | `401` theo hợp đồng | Không lưu như sự kiện đã xác thực |
| JSON hoặc schema không hợp lệ | `400` hoặc `422` theo hợp đồng | Ghi mã lỗi tối thiểu |
| Body vượt giới hạn | `413` | Dừng đọc và từ chối theo cấu hình máy chủ |
| Cùng Event ID nhưng nội dung xung đột | `409` theo chính sách ví dụ | Giữ bản gốc, cảnh báo |
| Không thể lưu nhận do lỗi tạm thời | `503` | Không trả thành công giả |
| Quá tải theo giới hạn tiếp nhận | `429` hoặc `503` theo hợp đồng | Điều tiết tải, có thể kèm `Retry-After` |

Đây là bảng chính sách tham khảo. Một số nhà cung cấp chỉ chấp nhận một tập mã nhất định và có thể retry cả `4xx`. Không suy ra hành vi của họ từ bảng này. Response body nên nhỏ, không chứa dữ liệu nhạy cảm hoặc chi tiết nội bộ.

Có hai vòng retry khác nhau:

1. **Retry giao nhận HTTP:** do bên gửi thực hiện khi chưa được xác nhận.
2. **Retry xử lý nghiệp vụ:** do bên nhận thực hiện sau khi đã lưu inbox và trả thành công.

Không trả lỗi HTTP muộn để yêu cầu bên gửi sửa một handler đã thất bại trong worker. Sau khi chấp nhận sự kiện bền vững, bên nhận chịu trách nhiệm theo dõi, thử lại và cảnh báo trong hệ thống của mình.

Đối với lỗi tạm thời, dùng exponential backoff có giới hạn và jitter, chẳng hạn một khoảng chờ ngẫu nhiên từ `0` đến `min(cap, base × 2^n)`. Giới hạn số lần hoặc tổng tuổi công việc, phân biệt lỗi tạm thời với lỗi dữ liệu không thể tự sửa. Tôn trọng `Retry-After` khi giao thức có hỗ trợ, nhưng vẫn áp dụng giới hạn vận hành.

Sau ngưỡng retry, chuyển công việc sang vùng cách ly hoặc dead-letter queue. Việc gửi lại thủ công phải đi qua cùng pipeline xác minh hoặc cơ chế quản trị đã được cấp quyền, giữ Event ID và không bỏ qua ràng buộc chống trùng. Với sự kiện đã processed, không xóa dấu chống trùng chỉ để buộc tác động chạy lại; một hành động bù hoặc lệnh quản trị cần có danh tính và dấu vết riêng.

## 10. Nếu ứng dụng Python là bên phát webhook

Thiết kế nhận tốt chưa đủ nếu bên phát có thể mất sự kiện trước khi gửi.

### 10.1 Ghi sự kiện cùng giao dịch nghiệp vụ

Dùng transactional outbox:

```text
BEGIN
  cập nhật đơn hàng
  ghi sự kiện vào outbox với Event ID ổn định
COMMIT

publisher nền:
  đọc outbox đã commit
  tạo delivery cho từng subscription phù hợp
  ký từng attempt và gửi HTTP
  cập nhật kết quả, lên lịch retry khi cần
```

Không cập nhật đơn hàng rồi gửi webhook ngay như hai thao tác độc lập và hy vọng cả hai cùng thành công. Nếu process dừng ở giữa, phía nguồn có thể đã thay đổi dữ liệu mà không còn dấu vết phải phát sự kiện.

Nên tách bản ghi event bất biến khỏi trạng thái delivery theo subscription. Một subscriber bị lỗi không được chặn tất cả subscriber khác. Mỗi delivery có lịch thử lại, lần thử, phản hồi rút gọn và thời hạn riêng.

### 10.2 Quản lý đích gửi và tài nguyên

URL callback là cấu hình nhạy cảm về vận hành. Chỉ cho tài khoản có quyền tạo hoặc thay đổi subscription. Với URL do khách hàng khai báo, áp dụng chính sách đích gửi rõ ràng: HTTPS, xác thực chứng chỉ, cấm đích nội bộ hoặc đặc biệt không được phép, kiểm tra địa chỉ sau phân giải và khi kết nối, kiểm soát redirect và mạng egress. Không đi theo redirect mặc định sang một đích chưa được kiểm tra.

Nếu có bước xác nhận quyền sở hữu endpoint bằng challenge, giới hạn nội dung và lưu lượng của bước này. Việc endpoint trả challenge đúng không làm mất yêu cầu kiểm soát đích gửi.

Đặt timeout kết nối và tổng thời gian request, giới hạn kết nối đồng thời, kích thước response được đọc và tổng số lần thử. Không để một endpoint chậm chiếm hết worker gửi. Không đưa khóa bí mật vào URL hoặc query string vì chúng dễ lọt vào log.

### 10.3 Quy tắc retry phía gửi

- Tạo Event ID một lần và giữ nguyên suốt vòng đời sự kiện.
- Theo hợp đồng của bài, lưu byte body để giao lại không thay đổi nội dung.
- Tạo timestamp, chữ ký và Attempt ID mới cho từng lần gửi.
- Xác định rõ mã thành công; không coi redirect là xác nhận giao nhận.
- Lỗi kết nối, timeout hoặc mã tạm thời được retry theo chính sách.
- Phản hồi cho biết subscription không còn hợp lệ có thể yêu cầu tạm ngừng và thông báo chủ tích hợp, thay vì retry vô hạn.

Nếu một API nguồn cung cấp tính năng gửi lại lịch sử, phải xác định đó là gửi lại cùng sự kiện hay phát sinh sự kiện mới. Tính năng quản trị không nên vô tình đổi Event ID và làm bên nhận chạy lại tác động.

## 11. Sản phẩm mẫu: từ fixture đến inbox và cập nhật đơn hàng

**Bối cảnh và đầu vào:** Receiver nhận sự kiện `evt_demo_1042` của tài khoản `acct_demo_1`, cập nhật đơn hàng `ord_demo_81` từ `pending` sang `fulfilled`. Nguồn giữ nguyên byte body qua retry, tạo timestamp mới cho mỗi attempt và không yêu cầu tác động ngoài trong ca này. Kịch bản có hai lần giao hợp lệ cách nhau 10 giây nhưng chỉ được có một lần áp dụng nghiệp vụ.

**Sản phẩm:** Một chương trình Python 3.10+ cục bộ. Đặt nguyên khối Python định nghĩa bộ xác minh ở mục 4, khối parser ở mục 5, rồi hai khối Python ở mục này vào cùng một tệp theo đúng thứ tự; không cần thư viện bên ngoài. SQLite dùng bên dưới cần hỗ trợ `ON CONFLICT DO NOTHING`, có từ SQLite 3.24.0. Không mở endpoint, không gửi HTTP và không dùng khóa thật.

Khối thứ nhất tạo fixture trong bộ nhớ. Khóa này cố ý mang tên demo, không dùng trong môi trường thật. `NOW` được truyền tường minh để kết quả không phụ thuộc thời điểm chạy.

```python
DEMO_SECRET = b"demo-only-not-a-production-secret"
NOW = 1_894_694_400
BODY = (
    b'{"id":"evt_demo_1042","type":"order.fulfilled",'
    b'"schema_version":"1","data":{"order_id":"ord_demo_81",'
    b'"fulfillment_status":"fulfilled"}}'
)


def sign_fixture(body: bytes, timestamp: str) -> str:
    message = timestamp.encode("ascii") + b"." + body
    digest = hmac.new(DEMO_SECRET, message, hashlib.sha256).hexdigest()
    return "v1=" + digest


headers = {
    "key_id": "demo-key-1",
    "timestamp": str(NOW),
    "signature": sign_fixture(BODY, str(NOW)),
}
verified = verify_webhook(
    raw_body=BODY,
    keys={"demo-key-1": DEMO_SECRET},
    now=NOW,
    **headers,
)
event = parse_envelope(verified)
assert event["id"] == "evt_demo_1042"

# Lần giao tiếp theo của cùng sự kiện: body và Event ID không đổi.
retry_headers = {
    "key_id": "demo-key-1",
    "timestamp": str(NOW + 10),
    "signature": sign_fixture(BODY, str(NOW + 10)),
}
retried = verify_webhook(
    raw_body=BODY,
    keys={"demo-key-1": DEMO_SECRET},
    now=NOW + 10,
    **retry_headers,
)
assert parse_envelope(retried)["id"] == event["id"]
assert hashlib.sha256(retried.raw_body).digest() == (
    hashlib.sha256(verified.raw_body).digest()
)
```

Hai lần xác minh đều thành công là điều mong đợi. Chúng cùng đi tới **một khóa inbox**, không phải hai tác động nghiệp vụ. Hàm xác minh không tự lưu dấu đã nhận và không tuyên bố chống trùng.

Khi kiểm thử handler HTTP bằng client cục bộ của framework, gửi `BODY` dưới dạng raw bytes. Nếu dùng tham số `json=event`, thư viện có thể serialize lại và chữ ký không còn tương ứng. Không gửi fixture tới endpoint thật.

### Ma trận kiểm thử phòng vệ

| Nhóm | Fixture hoặc điều kiện kiểm thử cục bộ | Điều cần xác nhận |
|---|---|---|
| Hợp đồng chữ ký | Byte body cố định, khóa demo, timestamp cố định | Kết quả xác minh ổn định |
| Header | Fixture thiếu header, header lặp, phiên bản chữ ký chưa hỗ trợ | Từ chối theo chính sách, không đưa vào inbox hợp lệ |
| Dữ liệu xác thực không hợp lệ | Chuỗi chữ ký cố định không khớp và key ID demo không tồn tại | Thất bại xác minh, response không tiết lộ khóa |
| Biên thời gian | Các giá trị fixture ngay tại và ngoài hai ranh giới cho phép | Không sai lệch phép so sánh biên |
| Giới hạn đầu vào | Body tới hạn và vượt hạn bằng dữ liệu vô hại | Không đọc không giới hạn, không nhận quá hạn |
| Schema | Object hợp lệ, mảng JSON, trường bắt buộc bị thiếu, type chưa hỗ trợ | Không cập nhật nghiệp vụ khi chưa kiểm tra đủ |
| Nhận trùng | Hai lời gọi với cùng khóa và cùng body | Một inbox, một tác động |
| Tranh chấp | Hai giao dịch thử nhận cùng fixture đồng thời | Unique constraint giữ được một bản ghi |
| Cùng ID khác nội dung | Hai object demo được khai báo tường minh | Không ghi đè bản gốc, ghi nhận xung đột |
| Lưu trữ lỗi | Stub repository báo không commit được | Endpoint không trả `2xx` |
| Dừng worker | Mô phỏng rollback trước commit và đọc lại sau commit | Không có trạng thái “đã xử lý” mà mất cập nhật nội bộ |
| Sai thứ tự | Fixture version 8 rồi version 7 | Không lùi trạng thái; phân biệt trường hợp thiếu thực thể |
| Tác động ngoài | Stub dịch vụ đích nhận lại cùng khóa idempotency | Kiểm tra đúng hợp đồng của đích, không tự suy bảo đảm |

Các trường hợp cơ sở dữ liệu cần kiểm thử tích hợp với hệ quản trị sử dụng thật trong môi trường kiểm thử tách biệt. Một dictionary Python hoặc SQLite trong bộ nhớ không chứng minh được hành vi khóa và mức cô lập của PostgreSQL. Ma trận này là hướng dẫn xây bộ kiểm thử, không phải tuyên bố các kiểm thử đã được thực thi.

### Nối tiếp thành một luồng đầu-cuối

Khối thứ hai tiếp tục ngay sau fixture. Nó nhận cả lần giao đầu và retry, xác minh và kiểm tra schema trước khi ghi inbox, rồi chạy worker hai lần. SQLite `:memory:` chỉ minh họa giao dịch và ràng buộc duy nhất trong một tiến trình; dữ liệu mất khi đóng kết nối, nên **không dùng làm nơi lưu nhận của endpoint thật**. Mã này không chứng minh độ bền sau khi process dừng hoặc hành vi đồng thời của PostgreSQL.

```python
import sqlite3


class EventConflictError(ValueError):
    pass


SCOPE = ("demo-provider", "acct_demo_1", "fulfillment-v1")
KEYS = {"demo-key-1": DEMO_SECRET}
db = sqlite3.connect(":memory:")
db.row_factory = sqlite3.Row
db.executescript("""
CREATE TABLE inbox (
    provider TEXT NOT NULL,
    source_account_id TEXT NOT NULL,
    consumer_scope TEXT NOT NULL,
    event_id TEXT NOT NULL,
    body_sha256 TEXT NOT NULL,
    raw_body BLOB NOT NULL,
    order_id TEXT NOT NULL,
    fulfillment_status TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'pending'
        CHECK (state IN ('pending', 'processed')),
    PRIMARY KEY (provider, source_account_id, consumer_scope, event_id)
);
CREATE TABLE orders (
    source_account_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    fulfillment_status TEXT NOT NULL,
    applied_events INTEGER NOT NULL DEFAULT 0 CHECK (applied_events >= 0),
    PRIMARY KEY (source_account_id, order_id)
);
""")
with db:
    db.execute(
        "INSERT INTO orders VALUES (?, ?, ?, ?)",
        ("acct_demo_1", "ord_demo_81", "pending", 0),
    )


def validate_order_event(event: dict) -> tuple[str, str]:
    if event["type"] != "order.fulfilled" or event["schema_version"] != "1":
        raise EventFormatError("unsupported_event_schema")
    data = event["data"]
    order_id = data.get("order_id")
    if not isinstance(order_id, str) or not order_id or len(order_id) > 128:
        raise EventFormatError("invalid_order_id")
    if data.get("fulfillment_status") != "fulfilled":
        raise EventFormatError("invalid_fulfillment_status")
    return order_id, "fulfilled"


def receive_order(
    raw_body: bytes, *, headers: dict[str, str], now: int
) -> tuple[int, str]:
    verified_body = verify_webhook(
        raw_body=raw_body, keys=KEYS, now=now, **headers
    )
    order_event = parse_envelope(verified_body)
    order_id, status = validate_order_event(order_event)
    key = (*SCOPE, order_event["id"])
    digest = hashlib.sha256(raw_body).hexdigest()

    with db:
        result = db.execute(
            """INSERT INTO inbox (
                provider, source_account_id, consumer_scope, event_id,
                body_sha256, raw_body, order_id, fulfillment_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (
                provider, source_account_id, consumer_scope, event_id
            ) DO NOTHING""",
            (*key, digest, raw_body, order_id, status),
        )
        inserted = result.rowcount == 1
        if not inserted:
            saved = db.execute(
                """SELECT body_sha256 FROM inbox
                WHERE provider = ? AND source_account_id = ?
                  AND consumer_scope = ? AND event_id = ?""",
                key,
            ).fetchone()
            if saved is None or saved["body_sha256"] != digest:
                raise EventConflictError("event_content_conflict")

    # Ra khỏi with thành công mới trả kết quả: commit lỗi sẽ không tới đây.
    return (202, "accepted") if inserted else (200, "duplicate")


def work_once() -> bool:
    # Chỉ một worker cục bộ; không dùng mẫu SELECT này cho nhiều worker thật.
    with db:
        item = db.execute(
            "SELECT * FROM inbox WHERE state = 'pending' ORDER BY event_id LIMIT 1"
        ).fetchone()
        if item is None:
            return False
        changed = db.execute(
            """UPDATE orders
            SET fulfillment_status = ?, applied_events = applied_events + 1
            WHERE source_account_id = ? AND order_id = ?""",
            (
                item["fulfillment_status"],
                item["source_account_id"],
                item["order_id"],
            ),
        )
        if changed.rowcount != 1:
            raise ValueError("order_missing_requires_reconciliation")
        db.execute(
            """UPDATE inbox SET state = 'processed'
            WHERE provider = ? AND source_account_id = ?
              AND consumer_scope = ? AND event_id = ?""",
            tuple(item[name] for name in (
                "provider", "source_account_id", "consumer_scope", "event_id"
            )),
        )
    return True


first = receive_order(BODY, headers=headers, now=NOW)
again = receive_order(BODY, headers=retry_headers, now=NOW + 10)
processed_first = work_once()
processed_second = work_once()
assert processed_first is True
assert processed_second is False
assert db.execute("SELECT COUNT(*) FROM inbox").fetchone()[0] == 1
order = db.execute(
    """SELECT fulfillment_status, applied_events FROM orders
    WHERE source_account_id = ? AND order_id = ?""",
    ("acct_demo_1", "ord_demo_81"),
).fetchone()
assert tuple(order) == ("fulfilled", 1)

print(first, again)
print(tuple(order))
print(tuple(db.execute(
    "SELECT state, COUNT(*) FROM inbox GROUP BY state"
).fetchone()))
db.close()
```

Đầu ra kỳ vọng khi người học chạy chương trình đã ghép đầy đủ:

```text
(202, 'accepted') (200, 'duplicate')
('fulfilled', 1)
('processed', 1)
```

### Phân tích thiết kế và trường hợp biên

1. **Xác minh trước khi lưu:** `receive_order` gọi bộ xác minh rồi parser và schema riêng; chữ ký hợp lệ không thay cho kiểm tra loại sự kiện, phiên bản và dữ liệu đơn hàng. Khóa và tài khoản thuộc cấu hình cố định, không do body lựa chọn.
2. **Chống trùng bằng ràng buộc:** Khóa inbox gồm đủ bốn thành phần phạm vi. Retry có timestamp mới nhưng vẫn đối chiếu cùng Event ID và hash; không dùng timestamp hay Attempt ID làm khóa chống trùng.
3. **Tách tiếp nhận khỏi xử lý:** Hai lần giao xảy ra khi inbox vẫn pending. Lần thứ hai được xác nhận mà không thêm công việc; worker mới chịu trách nhiệm thực hiện tác động đã nhận.
4. **Giao dịch bao trùm tác động nội bộ:** Tăng `applied_events` và chuyển inbox sang processed cùng commit. Lần gọi worker thứ hai không có việc; nếu đơn hàng không tồn tại, ngoại lệ làm rollback và inbox còn pending để đối soát, không đánh dấu hoàn tất giả.

Nhánh biên đã thể hiện bằng đầu vào thông thường là retry khi công việc còn pending: trả `200` nhưng `applied_events` vẫn bằng `1` sau xử lý. Với lỗi lưu nhận, hàm không trả tuple thành công khi commit thất bại; adapter HTTP thật phải ánh xạ lỗi tạm thời sang `503` theo hợp đồng, không lộ thông báo nội bộ. Xung đột nội dung được biểu diễn bằng `EventConflictError`, ánh xạ `409` và giữ bản gốc. Không cần tạo request bất thường hoặc gửi fixture tới hệ thống bên ngoài để học các quy tắc này.

Đây là ca tối giản cho **một loại sự kiện, một tài khoản và tác động nội bộ**, không phải receiver dùng cho production. Khi triển khai, thay SQLite trong bộ nhớ bằng kho bền vững, dùng giao dịch và cơ chế claim phù hợp ở mục 6–7, bổ sung kiểm soát HTTP ở mục 4 và quy tắc phiên bản ở mục 8 khi hợp đồng có version. Thông báo ra dịch vụ khác phải đi qua outbox như mục 7.2; không thêm lời gọi mạng vào giao dịch của ví dụ.

## 12. Triển khai và vận hành

### 12.1 Phân tách web process và worker

Trong triển khai WSGI hoặc ASGI, web process làm phần tiếp nhận ngắn; worker xử lý nền làm nghiệp vụ. Dùng chung thư viện schema và quy tắc định danh, nhưng không phụ thuộc vào biến toàn cục hoặc bộ nhớ riêng của một web process để chống trùng.

Chọn concurrency theo khả năng cơ sở dữ liệu và downstream. Endpoint có thể vẫn nhận nhanh trong khi hàng đợi tăng dài; vì vậy chỉ đo độ trễ HTTP là chưa đủ. Khi triển khai phiên bản mới, giữ tương thích với các sự kiện đã lưu nhưng chưa xử lý. Không xóa handler cũ trước khi xử lý hết hoặc chuyển đổi các bản ghi đang chờ.

### 12.2 Luân chuyển và thu hồi khóa

Một kế hoạch luân chuyển thông thường:

1. Cấp khóa mới cho đúng subscription và lưu bằng cơ chế quản lý bí mật.
2. Cho receiver chấp nhận cả khóa cũ và mới trong khoảng chuyển tiếp.
3. Chuyển sender sang ký bằng khóa mới.
4. Quan sát không còn attempt hợp lệ dùng khóa cũ theo khoảng thời gian đã định.
5. Thu hồi khóa cũ, xóa quyền sử dụng và kiểm tra cảnh báo liên quan.

Khoảng chồng lấn phải xét các attempt đang truyền và cơ chế ký lại khi retry. Nếu dùng nhà cung cấp khác, tuân thủ quy trình thay khóa của họ. Khi nghi khóa bị lộ, ưu tiên thu hồi theo quy trình sự cố, không giữ khóa chỉ để tránh gián đoạn. Tuyệt đối không ghi secret hoặc toàn bộ header xác thực vào log.

### 12.3 Log và chỉ số cần theo dõi

Log có cấu trúc nên chứa mã tương quan như provider, phạm vi tài khoản đã được nội bộ hóa, Event ID, Attempt ID nếu có, trạng thái tiếp nhận, thời gian xử lý và mã lỗi rút gọn. Không ghi mặc định raw body, thông tin cá nhân, khóa hay chữ ký. Với request chưa xác thực, dữ liệu từ request phải được coi là không đáng tin cậy và được giới hạn khi ghi log.

Các chỉ số hữu ích:

- Tỷ lệ xác minh thất bại và lỗi định dạng, tách theo nhóm nguyên nhân.
- Độ trễ xác nhận HTTP và tỷ lệ không thể lưu nhận.
- Số lần giao trùng, số xung đột nội dung trên cùng Event ID.
- Số inbox pending, tuổi bản ghi chưa xử lý lâu nhất và độ trễ từ nhận tới xử lý.
- Số lần retry nghiệp vụ, số bản ghi cách ly và outbox chưa gửi.
- Tỷ lệ thay đổi bất thường theo nguồn hoặc subscription đã được xác định.

Không đặt Event ID hoặc ID khách hàng có số lượng rất lớn làm nhãn metric. Dùng log hoặc trace để tra từng sự kiện; metric cần số lượng nhãn có giới hạn.

### 12.4 Lưu giữ và đối soát

Dấu chống trùng cần tồn tại ít nhất qua thời hạn retry tự động, thời gian gửi lại thủ công và khoảng dự phòng đã thống nhất. Xóa quá sớm có thể khiến một sự kiện cũ được coi như mới.

Thời hạn lưu dấu chống trùng không nhất thiết bằng thời hạn giữ raw body. Có thể xóa payload nhạy cảm sớm hơn nhưng giữ khóa, hash và trạng thái tối thiểu theo chính sách. Nếu chỉ giữ hash, hãy nhớ hash của dữ liệu dễ đoán không tự biến dữ liệu đó thành vô danh.

Định kỳ đối soát với trạng thái chuẩn của nguồn hoặc API lịch sử được cấp quyền. Webhook có thể bị bỏ lỡ sau khi hết retry, subscription có thể bị tạm ngừng và người vận hành có thể cấu hình sai. Đối soát nên phát hiện khoảng thiếu, đưa công việc sửa vào luồng idempotent và có dấu vết, không chỉnh trực tiếp dữ liệu cho “khớp tạm”.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Parse rồi serialize lại body để tính chữ ký | Byte ký thay đổi dù JSON có cùng ý nghĩa, khiến yêu cầu hợp lệ bị từ chối | Giữ raw bytes từ adapter HTTP; xác minh đúng byte theo hợp đồng trước khi parse |
| Dùng Attempt ID hoặc timestamp làm khóa chống trùng | Mỗi retry có giá trị mới nên bị coi là sự kiện mới, lặp tác động | Dùng khóa `(provider, source_account_id, consumer_scope, event_id)` với phạm vi xác định phía máy chủ |
| Kiểm tra tồn tại bằng SELECT rồi INSERT không có unique constraint | Hai request đồng thời đều thấy chưa có và cùng tạo công việc | Đặt ràng buộc duy nhất trong DB; insert có xử lý xung đột rồi đọc và đối chiếu hash |
| Trả `2xx` rồi mới đưa vào background task trong bộ nhớ | Web process dừng làm mất công việc dù nguồn đã ngừng retry | Commit inbox hoặc nhận xác nhận ghi bền vững từ broker trước khi trả thành công |
| Cập nhật đơn hàng và đánh dấu processed bằng hai giao dịch | Dừng ở giữa để lại tác động không có dấu hoàn tất hoặc ngược lại | Đặt cả hai thay đổi vào cùng giao dịch; kiểm tra rollback không để lại nửa tác động |
| Dùng timestamp của attempt để quyết định trạng thái đơn hàng mới nhất | Retry mới có thể chứa sự kiện nghiệp vụ cũ, gây lùi trạng thái | Dùng version tăng đơn điệu theo nguồn; với delta bị thiếu, tạm hoãn hoặc đối soát thay vì bỏ qua |
| Đổi khóa idempotency khi retry tác động ngoài hoặc xóa dấu chống trùng quá sớm | Mất khả năng nhận diện tác động cũ trong cửa sổ gửi lại | Giữ khóa ổn định theo tác động và đặt thời hạn lưu dấu bao phủ cả retry, gửi lại thủ công cùng khoảng dự phòng |

## Bài thực hành

Bảy bài dưới đây độc lập, tăng dần từ lựa chọn kết quả nhận trùng tới phục hồi và chính sách vận hành. Dùng nhà cung cấp giả định `demo-provider`, tài khoản `acct_demo_1` và consumer scope `fulfillment-v1`; không gửi HTTP tới hệ thống thật. Nguồn cam kết Event ID duy nhất trong mỗi tài khoản, body bất biến qua retry, timestamp mới cho mỗi attempt và version tăng dần cho ảnh chụp trạng thái đầy đủ. Endpoint chỉ xác nhận sau khi ghi inbox; thông báo ngoài đi qua outbox.

1. **Giao lại bình thường.** Đầu vào: `evt_demo_1042` đã lưu pending và trả `202`; nguồn không nhận được phản hồi rồi gửi lại cùng body với chữ ký và timestamp mới hợp lệ. Đầu ra: ghi mã phản hồi cho retry, số inbox cho khóa này và số công việc mới được tạo.
2. **Hai request đồng thời.** Đầu vào: inbox chưa có `evt_demo_1043`; hai giao dịch tiếp nhận cùng phạm vi, Event ID và body hợp lệ ở PostgreSQL `READ COMMITTED`. Đầu ra: mô tả thao tác insert, thời điểm đọc bản ghi thắng cuộc và bất biến về số bản ghi sau khi hai giao dịch kết thúc.
3. **Worker dừng trước commit.** Đầu vào: `evt_demo_1044` đang pending, đơn hàng version 6; worker đổi đơn hàng sang version 7 rồi dừng trước commit của giao dịch chứa cả cập nhật và trạng thái inbox. Đầu ra: trạng thái hai bản ghi sau rollback và cách worker kế tiếp tiếp tục.
4. **Ảnh chụp đến muộn.** Đầu vào: đơn hàng đã áp dụng ảnh chụp version 8; một sự kiện khác mang ảnh chụp đầy đủ version 7 tới. Đầu ra: phiên bản cuối cùng, trạng thái xử lý inbox và lý do không áp dụng quy tắc này tùy tiện cho sự kiện delta.
5. **Xung đột danh tính.** Đầu vào: kho kiểm thử đã có `evt_demo_1045` với hash `H_A`; một bản ghi mẫu do đối tác cung cấp có cùng khóa nhưng hash `H_B`, khác `H_A`. Không tạo hay gửi yêu cầu để gây xung đột. Đầu ra: quyết định giữ body nào, mã phản hồi theo chính sách của bài và hành động quan sát/cách ly.
6. **Kết quả gửi outbox chưa chắc chắn.** Đầu vào: publisher đã nhận thành công từ dịch vụ đích rồi dừng trước khi đánh dấu outbox đã gửi; đích hỗ trợ idempotency key cho cùng tác động trong cửa sổ retry đã thống nhất. Đầu ra: khóa cho lần thử lại, trạng thái outbox khi chưa xác nhận được và phương án nếu đích không có cam kết này.
7. **Lưu giữ ngắn hơn hợp đồng.** Đầu vào: dấu chống trùng bị xóa sau 7 ngày nhưng nguồn cho gửi lại thủ công trong 30 ngày; ngày thứ 10 một sự kiện cũ được giao lại hợp lệ. Đầu ra: chỉ ra khoảng không được bảo vệ, chính sách lưu giữ cần sửa và biện pháp đánh giá tác động trước khi coi sự kiện là mới.

<details>
<summary>Đáp án gợi ý cho 7 bài thực hành</summary>

1. Xác minh attempt mới, đối chiếu khóa và hash rồi trả `200` theo chính sách ví dụ. Vẫn một inbox và không có công việc mới, vì pending đã là cam kết nhận bền vững, không cần chờ nghiệp vụ hoàn tất.
2. Dùng unique constraint và `INSERT` với `ON CONFLICT DO NOTHING`. Giao dịch còn lại đọc bản ghi cùng khóa bằng câu lệnh riêng sau insert; khi giao dịch thắng đã commit, nó đối chiếu được hash. Chỉ một bản ghi tồn tại nhờ ràng buộc DB, không nhờ kiểm tra ở bộ nhớ.
3. Cả cập nhật đơn hàng và trạng thái inbox rollback: đơn hàng vẫn version 6, inbox vẫn pending. Worker kế tiếp nhận lại và xử lý trong một giao dịch mới, vì chưa có tác động nội bộ nào được commit.
4. Giữ version 8, ghi nhận inbox của version 7 đã được xem xét và hoàn tất theo chính sách sự kiện cũ. Quy tắc dựa trên ảnh chụp đầy đủ; delta có thể chứa một thay đổi chưa áp dụng nên cần xét chuỗi phiên bản hoặc đối soát.
5. Giữ body gốc `H_A`, trả `409` theo hợp đồng ví dụ, ghi cảnh báo xung đột có giới hạn và đưa thông tin chẩn đoán vào luồng cách ly có kiểm soát. Không ghi đè vì cùng Event ID phải biểu diễn cùng nội dung trong hợp đồng này; hash không thay cho xác minh nguồn.
6. Retry với **cùng khóa idempotency theo tác động**; outbox chưa được đánh dấu đã gửi cho tới khi có kết quả theo hợp đồng. Đích có thể nhận diện tác động đã làm trong cửa sổ cam kết. Nếu không có idempotency hoặc API tra cứu kết quả, cần đối soát hay xử lý thủ công tình trạng không chắc chắn, không hứa đúng một lần.
7. Sau khi xóa ở mốc 7 ngày đến hết thời hạn gửi lại 30 ngày có khoảng 23 ngày không còn dấu nhận diện theo chính sách cũ; lần giao ngày 10 nằm trong khoảng đó. Giữ dấu tối thiểu qua toàn bộ cửa sổ gửi lại cộng dự phòng đã thống nhất, không nhất thiết giữ raw body lâu như vậy. Đánh giá ràng buộc nghiệp vụ và đối soát các tác động cũ trước khi tiếp nhận như mới, vì timestamp mới không phục hồi dấu chống trùng đã xóa.

</details>

## Câu hỏi tự kiểm tra

1. HTTPS và HMAC bảo vệ những khía cạnh nào khác nhau? HMAC có chứng minh được bên nào trong hai bên giữ khóa đã tạo thông điệp không?
2. Vì sao timestamp của attempt và `occurred_at` của sự kiện không thể dùng thay nhau?
3. Event deduplication khác business idempotency như thế nào khi hai Event ID khác nhau cùng mô tả một tác động?
4. Khi nào có thể bỏ qua một loại sự kiện chưa hỗ trợ và vẫn xác nhận thành công?
5. Vì sao thêm thông báo đánh thức qua broker sau khi commit inbox chưa đủ để bảo đảm worker sẽ chạy?
6. Vì sao không nên dùng Event ID làm nhãn metric, dù ID đó hữu ích khi điều tra một sự kiện?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. HTTPS bảo vệ kết nối và cho sender xác minh máy chủ đích; HMAC kiểm tra thông điệp được tạo bởi bên biết khóa chia sẻ và không bị đổi trong phạm vi được ký. HMAC không phân biệt được hai bên cùng giữ khóa, nên không cung cấp tính chống chối bỏ.
2. Timestamp của attempt kiểm soát độ mới của lần giao HTTP; `occurred_at` mô tả thời điểm nghiệp vụ. Một sự kiện cũ được gửi lại hợp lệ hôm nay phải có thể qua kiểm tra thời gian của attempt theo hợp đồng, không bị loại chỉ vì phát sinh từ hôm trước.
3. Deduplication chặn xử lý lại cùng danh tính sự kiện; business idempotency chặn tạo lại đúng tác động nghiệp vụ. Hai Event ID khác nhau không xung đột khóa inbox nên vẫn cần ràng buộc nghiệp vụ riêng, chọn theo tác động chứ không chỉ theo đơn hàng.
4. Khi hợp đồng subscription chủ động không xử lý loại đó, đã kiểm tra nguồn và ghi nhận quyết định ignored đủ để theo dõi. Nếu là loại đáng lẽ phải xử lý hoặc schema chưa tương thích, cần cách ly và cảnh báo; không biến dữ liệu lạ thành cập nhật mặc định.
5. Process có thể dừng sau commit nhưng trước publish. Polling/quét inbox pending hoặc outbox ghi cùng giao dịch giúp khôi phục; nếu polling là cơ chế chính thì mất tín hiệu chỉ làm chậm xử lý chứ không mất việc.
6. Mỗi sự kiện tạo một giá trị mới nên số chuỗi metric tăng không giới hạn, tốn tài nguyên và khó tổng hợp. Dùng metric theo trạng thái/nhóm nguồn có số lượng giới hạn và dùng log hoặc trace để tra Event ID cụ thể.

</details>

## Checklist trước khi xuất bản

- [ ] Hợp đồng ghi rõ Event ID, phạm vi duy nhất, schema, retry, thời hạn gửi lại và tập mã thành công.
- [ ] Adapter giới hạn body/header khi đọc, chỉ nhận phương thức và kiểu nội dung đã thống nhất, không biến đổi raw body.
- [ ] Bộ xác minh dùng khóa thuộc subscription phía máy chủ, so sánh bằng `compare_digest` và kiểm tra cửa sổ thời gian.
- [ ] Fixture hợp lệ và retry có timestamp mới đều qua xác minh nhưng đi tới cùng khóa inbox.
- [ ] Schema đã xác minh loại sự kiện, phiên bản, dữ liệu nghiệp vụ và ràng buộc tài khoản trước khi cập nhật.
- [ ] Kho bền vững có unique constraint đúng phạm vi; hai request đồng thời không tạo hai inbox cùng khóa.
- [ ] Endpoint chỉ trả thành công sau commit; lỗi lưu nhận tạm thời không bị chuyển thành `2xx`.
- [ ] Giao dịch worker bao trùm cập nhật nội bộ và processed; rollback không để lại thay đổi một nửa.
- [ ] Sự kiện cũ, khoảng thiếu phiên bản và cùng ID khác nội dung có chính sách riêng, không ghi lùi hoặc ghi đè im lặng.
- [ ] Tác động ngoài qua outbox, giữ khóa idempotency ổn định và có cách đối soát kết quả chưa chắc chắn.
- [ ] Thời hạn dấu chống trùng bao phủ retry lẫn gửi lại thủ công; log không chứa secret, chữ ký hay raw body mặc định.
- [ ] Có cảnh báo tuổi inbox pending, retry quá ngưỡng, vùng cách ly và lịch đối soát; luân chuyển khóa có bước thu hồi rõ ràng.

## 13. Những nguyên tắc cần giữ lại

Một webhook đáng tin cậy là một đường đi có ranh giới rõ ràng:

```text
Nguồn nghiệp vụ → outbox → delivery có chữ ký
    → endpoint giới hạn tài nguyên và xác minh raw body
    → inbox bền vững với khóa duy nhất
    → giao dịch cập nhật nghiệp vụ
    → outbox tác động ngoài và đối soát
```

Chữ ký giải quyết tính xác thực và toàn vẹn trong phạm vi khóa. Timestamp giới hạn độ cũ của yêu cầu. Inbox giải quyết nhận trùng và khôi phục công việc. Giao dịch bảo vệ các thay đổi nội bộ. Outbox nối tác động ngoài với retry có kiểm soát. Phiên bản thực thể và đối soát giải quyết phần mà chống trùng không thể thay thế: sai thứ tự và sự kiện bị thiếu.

Đừng để một lớp phải gánh trách nhiệm của lớp khác. Trả `2xx` chỉ sau khi có cơ sở khôi phục, giữ danh tính sự kiện ổn định và xác định chính xác tác động nghiệp vụ nào cần idempotent là nền tảng để phát hành và vận hành tích hợp webhook trong ứng dụng Python.

## Tài liệu tham khảo

- [Python: hmac — Keyed-Hashing for Message Authentication](https://docs.python.org/3/library/hmac.html)
  Tra cách tạo HMAC và sử dụng `compare_digest` khi xác minh chữ ký.
- [PostgreSQL: INSERT](https://www.postgresql.org/docs/current/sql-insert.html)
  Tra `ON CONFLICT` và quan hệ với unique constraint cho thao tác tiếp nhận trùng nguyên tử; đối chiếu thêm phiên bản PostgreSQL đang triển khai.
- [Stripe: Receive Stripe events in your webhook endpoint](https://docs.stripe.com/webhooks)
  Tra giao thức xác minh, raw body và hành vi giao nhận của một nhà cung cấp thực tế; không lấy định dạng HMAC minh họa trong bài thay cho giao thức Stripe.
- [GitHub: Best practices for using webhooks](https://docs.github.com/en/webhooks/using-webhooks/best-practices-for-using-webhooks)
  Tra quản lý secret, HTTPS, kiểm tra loại sự kiện và vận hành giao lại theo hợp đồng GitHub.

