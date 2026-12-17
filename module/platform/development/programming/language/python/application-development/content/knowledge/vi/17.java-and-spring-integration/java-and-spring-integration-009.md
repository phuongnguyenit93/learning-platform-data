# Kiểm thử hợp đồng Python và Spring với dữ liệu Decimal, múi giờ, null, thay đổi schema và tình huống timeout

> **Trọng tâm bài học:** Biến các cam kết về Decimal, thời điểm, null, schema và timeout thành kiểm thử quan sát được ở cả consumer Python lẫn provider Spring. **Nguyên tắc cốt lõi:** Kiểm tra kiểu và biểu diễn trên đường truyền cùng ý nghĩa sau giải mã; mock phía consumer không thay thế bằng chứng serialization và ánh xạ lỗi phía provider.

## Mục tiêu học tập

- Phân biệt kiểm thử hợp đồng consumer, provider và kiểm thử tích hợp để xác định đúng điều mỗi lớp chứng minh được.
- Thiết kế fixture số tiền, thời điểm và null bảo vệ cả hình dạng JSON lẫn ý nghĩa nghiệp vụ.
- Kiểm chứng consumer Python và JSON do Spring tạo ra theo cùng một phiên bản hợp đồng.
- Phân loại thay đổi schema tương thích hoặc phá vỡ consumer đã phát hành và chọn cách chuyển tiếp phù hợp.
- Mô phỏng timeout bằng đối tượng giả lập, phân biệt ngoại lệ cục bộ với HTTP `504` mà không gọi hệ thống thật.

Một ứng dụng Python có thể đọc JSON do Spring tạo ra mà không gặp lỗi cú pháp nhưng vẫn hiểu sai dữ liệu. `0.10` có thể mất độ chính xác khi đi qua số thực, một thời điểm có thể mất độ lệch múi giờ, còn trường bị bỏ hẳn có thể bị hiểu nhầm là `null`. Vì vậy, hợp đồng tích hợp phải mô tả cả **hình dạng trên đường truyền**, **ý nghĩa dữ liệu** và **cách thất bại**.

Bài này xây dựng một hợp đồng nhỏ cho dịch vụ báo giá, sau đó kiểm thử phía Python tiêu thụ API và phía Spring cung cấp API. Tất cả dữ liệu đều là fixture học tập; lỗi timeout được phát sinh bằng đối tượng giả lập, không gọi hệ thống thật, không tạo tải và không dùng thời gian chờ thực.

## 1. Phân biệt các lớp kiểm thử

| Lớp kiểm thử | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| Đơn vị | Hàm chuyển đổi có giữ đúng ý nghĩa không? | Chuỗi `"0.10"` trở thành `Decimal` có hai chữ số thập phân |
| Hợp đồng phía consumer | Python chấp nhận và từ chối đúng dữ liệu đã cam kết không? | Không chấp nhận `amount` là JSON number |
| Hợp đồng phía provider | Spring thực sự phát ra đúng status, header và JSON không? | Jackson ghi số tiền thành chuỗi và không bỏ trường `note` khi null |
| Tích hợp | Các thành phần và cấu hình triển khai có phối hợp được không? | HTTP client, servlet container, proxy và cơ sở dữ liệu |
| Đầu cuối | Luồng nghiệp vụ hoàn chỉnh có đạt yêu cầu không? | Người dùng xem được báo giá đã tính toán |

Mock ở phía Python chỉ chứng minh consumer xử lý được fixture. Nó **không chứng minh** Spring đang phát ra fixture ấy. Ngược lại, chỉ kiểm tra DTO Java cũng chưa chứng minh Python hiểu được dữ liệu. Muốn kiểm soát ranh giới hai ngôn ngữ, cần kiểm tra cả hai phía theo cùng một hợp đồng.

```mermaid
flowchart TD
    C["Hợp đồng có phiên bản: kiểu, ý nghĩa và lỗi"] --> F["Fixture cố định và các biến thể biên"]
    F --> P["Python: giải mã và MockTransport"]
    F --> S["Spring: MockMvc, Jackson và advice thật"]
    P --> G["Cổng CI đối chiếu cùng phiên bản hợp đồng"]
    S --> G
    G -->|Đạt cả hai phía| R["Cho phép bước kiểm thử tích hợp cô lập"]
    G -->|Sai kiểu hoặc ý nghĩa| B["Chặn phát hành và phân loại thay đổi"]
    B -->|Lỗi triển khai| I["Sửa consumer hoặc provider rồi kiểm thử lại"]
    I --> G
    B -->|Chủ ý đổi hợp đồng| V["Phối hợp phiên bản và giai đoạn chuyển tiếp"]
    V --> C
```

## 2. Hợp đồng mẫu: đọc một báo giá

API học tập:

```http
GET /quotes/q-42
Accept: application/json
```

Phản hồi thành công:

```json
{
  "id": "q-42",
  "amount": "0.10",
  "currency": "USD",
  "observed_at": "2025-01-15T03:00:00Z",
  "note": null
}
```

Quy ước của ví dụ này được chốt rõ, không phải quy tắc chung cho mọi API:

| Thành phần | Cam kết |
| --- | --- |
| HTTP | Thành công là `200`, nội dung `application/json` |
| `id` | Chuỗi có dạng `q-` rồi đến số nguyên dương, không có số 0 đứng đầu |
| `amount` | Chuỗi thập phân không âm, đúng hai chữ số sau dấu chấm; tối đa 12 chữ số phần nguyên; không dấu cộng, dấu phẩy hay dạng số mũ |
| `currency` | Chính xác `USD`; consumer trong bài chỉ hỗ trợ loại tiền này |
| `observed_at` | Thời điểm có offset rõ ràng; consumer nhận `Z` hoặc `±HH:MM` với giờ 00–23, phút 00–59; phần giây lẻ nếu có dài 1–6 chữ số; sau chuẩn hóa UTC phải nằm trong miền năm 1–9999 của `datetime` Python |
| Dạng thời điểm provider xuất | UTC, hậu tố `Z`, độ chính xác không vượt quá microsecond |
| `note` | Bắt buộc có khóa; giá trị là chuỗi hoặc JSON `null`; chuỗi rỗng hợp lệ |
| Trường chưa biết | Consumer bỏ qua để cho phép thêm trường tùy chọn |
| Lỗi phụ thuộc bị quá hạn tại provider | `504`, `application/problem+json`, trường `code` là `DEPENDENCY_TIMEOUT` |
| Python tự hết thời gian chờ | Phát sinh lỗi cục bộ `QuoteTimeout`, không giả tạo báo giá thành công |

Mốc thời gian trong fixture là dữ liệu cố định. Không dùng giờ hiện tại để quyết định kết quả mong đợi.

### Schema mô tả hình dạng

Schema sau mô tả phần thân phản hồi thành công. Kiểm tra nghiệp vụ trong mã vẫn cần thiết, đặc biệt là ngày giờ hợp lệ và ý nghĩa offset.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["id", "amount", "currency", "observed_at", "note"],
  "properties": {
    "id": {
      "type": "string",
      "pattern": "^q-[1-9][0-9]*$"
    },
    "amount": {
      "type": "string",
      "pattern": "^(0|[1-9][0-9]{0,11})\\.[0-9]{2}$"
    },
    "currency": {
      "type": "string",
      "enum": ["USD"]
    },
    "observed_at": {
      "type": "string",
      "format": "date-time",
      "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\\.[0-9]{1,6})?(Z|[+-][0-9]{2}:[0-9]{2})$"
    },
    "note": {"type": ["string", "null"]}
  },
  "additionalProperties": true
}
```

Không mặc định rằng mọi công cụ JSON Schema đều kiểm tra `format`. Cần bật kiểm tra định dạng theo công cụ đang dùng và vẫn có bộ kiểm thử giải mã thời gian. Hợp đồng này không hỗ trợ giây nhuận hoặc offset `-00:00` mang ý nghĩa không biết offset; bộ giải mã phía dưới từ chối chúng. Regex chỉ giới hạn hình dạng, không xác nhận được ngày 30 tháng 2 có tồn tại hay không.

## 3. Decimal: kiểm thử cả giá trị lẫn biểu diễn

JSON không có kiểu decimal riêng. Hai bên phải chọn biểu diễn rõ ràng:

- Python dùng `decimal.Decimal` cho giá trị tính toán.
- Java dùng `BigDecimal` cho giá trị tính toán.
- JSON trong bài dùng **chuỗi** để không đi vòng qua số thực nhị phân.

Không chuyển `float` sang `Decimal` sau khi dữ liệu đã mất chính xác. `Decimal("0.10")` được tạo từ chuỗi là khác về nguồn dữ liệu so với `Decimal(0.1)`. Tương tự, Java nên dựng fixture bằng `new BigDecimal("0.10")`, không bằng hằng `double`.

Phân biệt hai tiêu chí:

1. **Đúng giá trị:** `Decimal("0.10") == Decimal("0.1")` là đúng.
2. **Đúng biểu diễn hợp đồng:** `"0.10"` hợp lệ nhưng `"0.1"` không hợp lệ trong API này.

Vì vậy, chỉ so sánh bằng số chưa đủ. Cần kiểm tra kiểu JSON là chuỗi, hình dạng chính xác và scale sau giải mã. Ở Java, `BigDecimal.equals()` xét cả scale; `compareTo()` xét giá trị số. Chọn phép so sánh theo điều muốn chứng minh, không thay thế kiểm tra dữ liệu trên đường truyền bằng một phép so sánh số.

Bộ ca tối thiểu nên có:

| Dữ liệu | Kết quả | Điều được bảo vệ |
| --- | --- | --- |
| `"0.00"`, `"0.10"` | Nhận | Số 0 và số tiền nhỏ không bị coi là thiếu |
| `"123456789012.34"` | Nhận | Giữ chính xác nhiều chữ số |
| `0.10` dưới dạng JSON number | Từ chối | Không cho phép chuyển kiểu ngầm |
| `"0.1"`, `"1.001"` | Từ chối | Không tự làm tròn hoặc tự bù scale ở consumer |
| `"01.00"`, `"1e2"`, `"1,00"` | Từ chối | Không phụ thuộc locale hay dạng biểu diễn thay thế |
| `"NaN"`, `"Infinity"`, `"-1.00"` | Từ chối | Chỉ nhận miền giá trị nghiệp vụ đã định |
| `"1000000000000.00"` | Từ chối | Không vượt giới hạn phần nguyên |

Nếu nghiệp vụ cần làm tròn, hãy định nghĩa bước làm tròn trước khi tạo DTO và có kiểm thử riêng cho nó. Không âm thầm sửa dữ liệu không hợp đồng ngay tại consumer. Hợp đồng hai chữ số của USD ở đây cũng không nên được áp dụng máy móc cho mọi loại tiền tệ.

## 4. Múi giờ: cùng thời điểm không nhất thiết cùng chuỗi

Hai chuỗi sau biểu diễn cùng một thời điểm:

```text
2025-01-15T03:00:00Z
2025-01-15T10:00:00+07:00
```

Phía Python nên giải mã thành `datetime` có thông tin múi giờ rồi chuẩn hóa về UTC. Không dùng `replace(tzinfo=UTC)` để đổi một thời điểm có offset sang UTC: thao tác đó chỉ thay nhãn múi giờ và có thể làm đổi thời điểm thực tế. Dùng `astimezone(UTC)` sau khi giải mã đúng offset.

Phía Spring có thể dùng `Instant` cho thời điểm tuyệt đối. Nếu nghiệp vụ cần giữ múi giờ địa phương như `Asia/Ho_Chi_Minh` hoặc quy tắc giờ mùa hè của một địa điểm, phải có trường riêng theo hợp đồng. `Instant` và một offset đơn lẻ không lưu toàn bộ quy tắc của vùng múi giờ.

Các ca cần tách riêng:

- Cùng thời điểm, hai offset khác nhau: phải cho kết quả chuẩn hóa bằng nhau.
- Cùng giờ hiển thị nhưng offset khác nhau: là hai thời điểm khác nhau.
- Chuỗi không có offset: từ chối, không suy ra múi giờ máy chạy.
- Ngày không tồn tại, offset sai hoặc quá nhiều chữ số giây lẻ: từ chối.
- Giờ địa phương trùng khi chuyển giờ mùa hè: hai chuỗi có offset khác nhau phải giữ được khác biệt.

Ví dụ `2025-11-02T01:30:00-04:00` và `2025-11-02T01:30:00-05:00` cách nhau một giờ. Nếu chỉ giữ `01:30:00`, thông tin đã không còn đủ để xác định thời điểm. Không cần thay múi giờ của hệ điều hành để kiểm thử điều này.

## 5. Null, thiếu trường và giá trị rỗng là ba trạng thái khác nhau

Với hợp đồng trên:

```json
{"note": null}
```

nghĩa là khóa tồn tại và không có ghi chú. Còn:

```json
{"note": ""}
```

nghĩa là ghi chú là chuỗi rỗng, vẫn hợp lệ. Nếu bỏ hẳn `note`, phản hồi vi phạm hợp đồng vì khóa này bắt buộc.

Tránh viết:

```python
note = payload.get("note")  # Không phân biệt thiếu khóa với null.
amount = payload.get("amount") or "0.00"  # Có thể che mất lỗi dữ liệu.
```

Hãy kiểm tra sự hiện diện trước, rồi mới kiểm tra giá trị. Không dùng tính đúng/sai của giá trị để thay cho kiểm tra kiểu hoặc kiểm tra khóa. Số 0, `False`, chuỗi rỗng, `None` và thiếu khóa không đồng nghĩa.

Ở Spring, cấu hình Jackson bỏ thuộc tính null có thể làm mất khóa `note` dù DTO Java vẫn có thuộc tính ấy. Kiểm thử phải quan sát JSON thực tế. Với thao tác cập nhật từng phần, quy tắc còn có thể là thiếu trường nghĩa là giữ nguyên, còn null nghĩa là xóa; nếu API có hành vi đó thì cần mô hình ba trạng thái và hợp đồng riêng, không dùng trực tiếp quy tắc của phản hồi GET này.

## 6. Sản phẩm mẫu: consumer Python và bộ kiểm thử hoàn toàn giả lập

**Kịch bản đầu-cuối:** Một CLI Python đọc báo giá `q-42` từ API Spring theo hợp đồng ở mục 2. Đầu vào thành công là JSON có `amount: "0.10"`, `currency: "USD"`, `observed_at: "2025-01-15T03:00:00Z"` và `note: null`; các nhánh lỗi dùng bản sao fixture hoặc ngoại lệ giả lập. Luồng đi từ yêu cầu GET qua mock HTTP, kiểm tra status/header, giải mã hợp đồng đến đối tượng `Quote` hoặc lỗi đã phân loại, không phụ thuộc mạng.

Ví dụ dùng Python 3.11 trở lên, `pytest` và `httpx` có sẵn trong môi trường kiểm thử của dự án. Đặt toàn bộ đoạn dưới vào `test_quote_contract.py` để có một sản phẩm kiểm thử độc lập; khi áp dụng thực tế, import consumer thật thay vì duy trì một bản sao của consumer chỉ dành cho test.

Bộ giải mã không phụ thuộc framework web. Nó có thể được dùng từ CLI, dịch vụ WSGI/ASGI hoặc tác vụ nền mà không thay đổi ý nghĩa hợp đồng.

```python
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
import re

import httpx
import pytest


class QuoteProtocolError(ValueError):
    pass


class QuoteTimeout(RuntimeError):
    pass


MONEY = re.compile(r"(?:0|[1-9][0-9]{0,11})\.[0-9]{2}")
IDENTIFIER = re.compile(r"q-[1-9][0-9]*")
TIMESTAMP = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T"
    r"[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})"
)


@dataclass(frozen=True)
class Quote:
    id: str
    amount: Decimal
    currency: str
    observed_at: datetime
    note: str | None


def parse_instant(value: object) -> datetime:
    if not isinstance(value, str) or TIMESTAMP.fullmatch(value) is None:
        raise QuoteProtocolError("observed_at has invalid shape")
    if value.endswith("-00:00"):
        raise QuoteProtocolError("observed_at must have a known offset")
    if not value.endswith("Z"):
        hours, minutes = map(int, value[-5:].split(":"))
        if hours > 23 or minutes > 59:
            raise QuoteProtocolError("observed_at has an invalid offset")
    text = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        result = datetime.fromisoformat(text)
    except ValueError as exc:
        raise QuoteProtocolError("observed_at is not a valid instant") from exc
    if result.tzinfo is None or result.utcoffset() is None:
        raise QuoteProtocolError("observed_at must include an offset")
    try:
        return result.astimezone(UTC)
    except (ValueError, OverflowError) as exc:
        raise QuoteProtocolError("observed_at is outside the supported UTC range") from exc


def parse_quote(payload: object) -> Quote:
    if not isinstance(payload, dict):
        raise QuoteProtocolError("quote must be an object")
    required = {"id", "amount", "currency", "observed_at", "note"}
    if not required.issubset(payload):
        raise QuoteProtocolError("quote is missing required fields")

    identifier = payload["id"]
    if not isinstance(identifier, str) or IDENTIFIER.fullmatch(identifier) is None:
        raise QuoteProtocolError("id is invalid")

    raw_amount = payload["amount"]
    if not isinstance(raw_amount, str) or MONEY.fullmatch(raw_amount) is None:
        raise QuoteProtocolError("amount must be a canonical decimal string")
    # The accepted grammar excludes non-finite values and fixes scale at 2.
    amount = Decimal(raw_amount)

    if payload["currency"] != "USD":
        raise QuoteProtocolError("currency is unsupported")
    note = payload["note"]
    if note is not None and not isinstance(note, str):
        raise QuoteProtocolError("note must be a string or null")

    return Quote(
        id=identifier,
        amount=amount,
        currency="USD",
        observed_at=parse_instant(payload["observed_at"]),
        note=note,
    )


def fetch_quote(client: httpx.Client, identifier: str) -> Quote:
    if IDENTIFIER.fullmatch(identifier) is None:
        raise ValueError("invalid quote identifier")
    try:
        response = client.get(
            f"/quotes/{identifier}",
            timeout=httpx.Timeout(2.0, connect=0.5),
        )
    except httpx.TimeoutException as exc:
        raise QuoteTimeout("quote request timed out") from exc

    # HTTP errors must not be disguised as a transport timeout or an empty quote.
    response.raise_for_status()
    if response.status_code != 200:
        raise QuoteProtocolError("unexpected success status")
    media_type = response.headers.get("content-type", "").split(";", 1)[0].lower()
    if media_type != "application/json":
        raise QuoteProtocolError("unexpected content type")
    try:
        payload = response.json()
    except ValueError as exc:
        raise QuoteProtocolError("response is not valid JSON") from exc
    quote = parse_quote(payload)
    if quote.id != identifier:
        raise QuoteProtocolError("response id does not match request")
    return quote


def valid_payload():
    # Return a fresh object so one test cannot contaminate another.
    return {
        "id": "q-42",
        "amount": "0.10",
        "currency": "USD",
        "observed_at": "2025-01-15T03:00:00Z",
        "note": None,
    }


@pytest.mark.parametrize("text", ["0.00", "0.10", "123456789012.34"])
def test_decimal_preserves_value_and_scale(text):
    payload = valid_payload()
    payload["amount"] = text
    quote = parse_quote(payload)
    assert quote.amount == Decimal(text)
    assert quote.amount.as_tuple().exponent == -2
    assert format(quote.amount, "f") == text


@pytest.mark.parametrize("value", [
    0.1, 0, None, True, "0.1", "1.001", "01.00", "1e2", "1,00",
    "NaN", "Infinity", "-1.00", "1000000000000.00",
])
def test_rejects_non_contract_amount(value):
    payload = valid_payload()
    payload["amount"] = value
    with pytest.raises(QuoteProtocolError):
        parse_quote(payload)


@pytest.mark.parametrize("text", [
    "2025-01-15T03:00:00Z",
    "2025-01-15T10:00:00+07:00",
    "2025-01-14T22:00:00-05:00",
])
def test_equivalent_offsets_have_same_instant(text):
    assert parse_instant(text) == datetime(2025, 1, 15, 3, tzinfo=UTC)


def test_microseconds_and_distinct_offsets():
    assert parse_instant("2025-01-15T03:00:00.123456Z").microsecond == 123456
    first = parse_instant("2025-11-02T01:30:00-04:00")
    second = parse_instant("2025-11-02T01:30:00-05:00")
    assert (second - first).total_seconds() == 3600


@pytest.mark.parametrize("text", [
    "2025-01-15T03:00:00", "2025-01-15 03:00:00Z",
    "2025-02-30T03:00:00Z", "2025-01-15T03:00:00+25:00",
    "2025-01-15T03:00:00+07:60", "0001-01-01T00:00:00+01:00",
    "2025-01-15T03:00:00.123456789Z", "2025-01-15T03:00:00-00:00",
    "2025-01-15T03:00:60Z", None,
])
def test_rejects_ambiguous_or_invalid_time(text):
    with pytest.raises(QuoteProtocolError):
        parse_instant(text)


@pytest.mark.parametrize("note", [None, "", "fixture"])
def test_note_accepts_null_and_strings(note):
    payload = valid_payload()
    payload["note"] = note
    assert parse_quote(payload).note == note


def test_missing_note_is_not_null():
    payload = valid_payload()
    del payload["note"]
    with pytest.raises(QuoteProtocolError):
        parse_quote(payload)


@pytest.mark.parametrize("note", [0, False, [], {}])
def test_note_does_not_coerce_other_types(note):
    payload = valid_payload()
    payload["note"] = note
    with pytest.raises(QuoteProtocolError):
        parse_quote(payload)


def test_additive_optional_field_is_compatible():
    payload = valid_payload()
    payload["display_label"] = "sample"
    assert parse_quote(payload).amount == Decimal("0.10")


def test_rename_is_breaking():
    payload = valid_payload()
    payload["total"] = payload.pop("amount")
    with pytest.raises(QuoteProtocolError):
        parse_quote(payload)


def test_unknown_currency_is_not_silently_treated_as_usd():
    payload = valid_payload()
    payload["currency"] = "EUR"
    with pytest.raises(QuoteProtocolError):
        parse_quote(payload)


def test_http_success_without_network():
    def handler(request):
        assert request.method == "GET"
        assert request.url.path == "/quotes/q-42"
        return httpx.Response(200, json=valid_payload())

    with httpx.Client(
        transport=httpx.MockTransport(handler),
        base_url="https://spring.example.invalid",
    ) as client:
        assert fetch_quote(client, "q-42").amount == Decimal("0.10")


@pytest.mark.parametrize("failure_type", [
    httpx.ConnectTimeout, httpx.ReadTimeout,
    httpx.WriteTimeout, httpx.PoolTimeout,
])
def test_simulated_transport_timeout(failure_type):
    calls = []

    def handler(request):
        calls.append(request)
        raise failure_type("simulated timeout", request=request)

    with httpx.Client(
        transport=httpx.MockTransport(handler),
        base_url="https://spring.example.invalid",
    ) as client:
        with pytest.raises(QuoteTimeout) as captured:
            fetch_quote(client, "q-42")
    assert isinstance(captured.value.__cause__, failure_type)
    assert len(calls) == 1  # This consumer has no automatic retry policy.


def test_gateway_timeout_is_an_http_response_not_a_local_timeout():
    def handler(request):
        return httpx.Response(
            504,
            headers={"content-type": "application/problem+json"},
            json={"code": "DEPENDENCY_TIMEOUT"},
        )

    with httpx.Client(
        transport=httpx.MockTransport(handler),
        base_url="https://spring.example.invalid",
    ) as client:
        with pytest.raises(httpx.HTTPStatusError) as captured:
            fetch_quote(client, "q-42")
    assert captured.value.response.status_code == 504
```

Trong môi trường học tập đã có hai thư viện, lệnh chạy là:

```bash
python -m pytest -q test_quote_contract.py
```

**Đầu ra mong đợi và tiêu chí nghiệm thu của sản phẩm:**

| Nhánh đầu vào | Đầu ra phải quan sát được |
| --- | --- |
| GET `q-42` nhận fixture hợp lệ | `Quote` có `id == "q-42"`, `amount == Decimal("0.10")`, exponent `-2`, `currency == "USD"`, thời điểm `2025-01-15 03:00:00` ở UTC và `note is None` |
| Đổi số tiền thành JSON number hoặc bỏ `note` | `QuoteProtocolError`, không tạo đối tượng báo giá |
| Thêm `display_label` | Vẫn tạo cùng báo giá vì trường tùy chọn chưa biết được bỏ qua |
| Mock phát sinh `ReadTimeout` | `QuoteTimeout` với nguyên nhân `ReadTimeout`, chỉ một lần gọi |
| Mock trả HTTP `504` | `httpx.HTTPStatusError` giữ phản hồi `504`, không bị đổi thành `QuoteTimeout` |

Khi chạy lệnh, toàn bộ kiểm thử trong tệp phải qua; không dùng một số lượng test cố định làm hợp đồng vì `parametrize` có thể được bổ sung ca mới.

**Phân tích thiết kế:**

1. Tách `parse_quote` khỏi `fetch_quote` giúp kiểm tra ý nghĩa dữ liệu độc lập với HTTP; cùng bộ giải mã dùng lại được từ CLI, web hoặc tác vụ nền.
2. Kiểm tra chuỗi tiền trước khi tạo `Decimal` giữ nguyên biểu diễn hai chữ số và từ chối làm tròn ngầm; so sánh giá trị đơn thuần sẽ bỏ sót lỗi scale.
3. Chuẩn hóa timestamp bằng `astimezone(UTC)` giúp so sánh thời điểm thay vì so chuỗi; giới hạn phút offset được kiểm tra riêng để không vô tình nhận dạng chuẩn hóa dễ dãi của thư viện.
4. Tạo fixture mới cho mỗi test và tiêm `MockTransport` làm kết quả lặp lại được, không chia sẻ đối tượng có thể bị sửa và không cần DNS, cổng mạng hoặc thời gian chờ thật.

**Nhánh biên:** `0001-01-01T00:00:00+01:00` có hình dạng hợp lệ nhưng khi quy về UTC nằm ngoài miền `datetime` Python. Consumer chuyển lỗi tràn miền thành `QuoteProtocolError` có nguyên nhân, thay vì để rò rỉ lỗi kỹ thuật hoặc tự sửa thời điểm. Tương tự, `+07:60` bị từ chối chứ không được chuyển ngầm thành `+08:00`.

Địa chỉ `.invalid` chỉ là tên minh họa; `MockTransport` xử lý mọi yêu cầu ngay trong tiến trình, không thực hiện DNS hoặc HTTP thật. Việc bắt `PoolTimeout` ở đây chỉ kiểm tra nhánh xử lý ngoại lệ của consumer, không chứng minh pool thật đã cạn hoặc thư viện thật đã thực thi deadline.

Có thể bổ sung ca phản hồi không phải JSON, sai `Content-Type`, sai mã thành công và sai `id` để phủ các nhánh bảo vệ còn lại của `fetch_quote`. Hãy trả các phản hồi đó bằng cùng mock transport, không cần dựng dịch vụ thật.

## 7. Phía Spring: kiểm tra JSON thật do cấu hình ứng dụng tạo ra

Phía provider phải kiểm tra controller, bộ chuyển DTO, Jackson và cơ chế ánh xạ lỗi đang dùng trong ứng dụng. Không chỉ gọi `BigDecimal.toString()` trong test rồi kết luận endpoint đúng.

Một DTO phản hồi có thể được khai báo theo hướng sau trong dự án dùng Java record và Jackson:

```java
import com.fasterxml.jackson.annotation.JsonFormat;
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.databind.annotation.JsonSerialize;
import com.fasterxml.jackson.databind.ser.std.ToStringSerializer;
import java.math.BigDecimal;
import java.time.Instant;

public record QuoteDto(
    String id,
    @JsonSerialize(using = ToStringSerializer.class) BigDecimal amount,
    String currency,
    @JsonProperty("observed_at")
    @JsonFormat(shape = JsonFormat.Shape.STRING) Instant observedAt,
    @JsonInclude(JsonInclude.Include.ALWAYS) String note
) {}
```

Annotation của `amount` giúp xuất chuỗi nhưng **không tự bảo đảm** đúng hai chữ số, giới hạn giá trị hoặc không dùng số mũ. Bộ chuyển sang DTO vẫn phải tạo giá trị trong miền và có scale 2. Khi cần xác nhận không phải làm tròn, có thể dùng `setScale(2, RoundingMode.UNNECESSARY)` ở bước chuyển đổi thích hợp; không dùng nó để che giấu một chính sách làm tròn chưa được xác định. `Instant` hỗ trợ độ chính xác cao hơn microsecond, vì vậy ứng dụng cũng phải kiểm soát độ chính xác trước khi xuất theo hợp đồng này.

### Kiểm thử provider bằng MockMvc

Đoạn kiểm thử dưới đây dành cho **một ứng dụng Spring Boot hiện có**, không phải toàn bộ mã khởi tạo dự án. Các kiểu miền được giả định rõ:

- `QuoteService` là cổng ứng dụng có phương thức `QuoteDto findById(String id)`.
- Controller thật xử lý `GET /quotes/{id}` bằng cách gọi cổng đó và trả DTO.
- Advice thật ánh xạ `QuoteDependencyTimeout` thành `504`, kiểu nội dung `application/problem+json`, thân lỗi có `code: DEPENDENCY_TIMEOUT`.
- `QuoteDependencyTimeout` là ngoại lệ nghiệp vụ của ứng dụng; không chứa dữ liệu nhạy cảm trong phản hồi.

Test thay cổng nghiệp vụ bằng fixture trong bộ nhớ; vẫn dùng controller, advice và Jackson thật của ứng dụng. Nếu dự án có nhiều bean cùng kiểu hoặc cơ chế chọn bean riêng, thay đúng bean mà controller đang sử dụng thay vì cho rằng `@Primary` luôn ghi đè mọi qualifier.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
@Import(QuoteContractTest.Fixtures.class)
class QuoteContractTest {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;

    @TestConfiguration(proxyBeanMethods = false)
    static class Fixtures {
        @Bean
        @Primary
        QuoteService contractQuoteService() {
            return id -> {
                if (id.equals("q-504")) {
                    throw new QuoteDependencyTimeout("simulated dependency timeout");
                }
                String money = id.equals("q-99") ? "123456789012.34" : "0.10";
                return new QuoteDto(
                    id, new BigDecimal(money), "USD",
                    Instant.parse("2025-01-15T03:00:00Z"), null
                );
            };
        }
    }

    @Test
    void decimal_time_and_null_match_the_wire_contract() throws Exception {
        var result = mvc.perform(get("/quotes/q-42")
                .accept(MediaType.APPLICATION_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
            .andReturn();

        JsonNode body = mapper.readTree(result.getResponse().getContentAsString());
        assertEquals("q-42", body.path("id").textValue());
        assertTrue(body.path("amount").isTextual());
        assertEquals("0.10", body.path("amount").textValue());
        assertEquals("USD", body.path("currency").textValue());
        assertTrue(body.path("observed_at").isTextual());
        assertEquals("2025-01-15T03:00:00Z", body.path("observed_at").textValue());
        assertEquals(Instant.parse("2025-01-15T03:00:00Z"),
            Instant.parse(body.path("observed_at").textValue()));
        assertTrue(body.has("note"));
        assertTrue(body.get("note").isNull());
    }

    @Test
    void large_decimal_is_not_converted_to_double() throws Exception {
        var result = mvc.perform(get("/quotes/q-99"))
            .andExpect(status().isOk())
            .andReturn();
        JsonNode body = mapper.readTree(result.getResponse().getContentAsString());
        assertTrue(body.path("amount").isTextual());
        assertEquals("123456789012.34", body.path("amount").textValue());
    }

    @Test
    void simulated_dependency_timeout_has_a_stable_error_contract() throws Exception {
        mvc.perform(get("/quotes/q-504"))
            .andExpect(status().isGatewayTimeout())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.parseMediaType("application/problem+json")))
            .andExpect(jsonPath("$.code").value("DEPENDENCY_TIMEOUT"));
    }
}
```

Dùng profile kiểm thử cô lập để quá trình khởi động `@SpringBootTest` không kết nối cơ sở dữ liệu, hàng đợi hoặc dịch vụ thật. Nếu ứng dụng có xác thực, cung cấp danh tính kiểm thử theo cấu hình bảo mật của dự án; không tắt bảo mật trong mã sản xuất để làm test đi qua. Với dự án không phù hợp tải toàn bộ context, có thể dùng MVC slice nhưng phải nạp đúng controller, advice và cấu hình Jackson đang quyết định hợp đồng.

MockMvc không mở cổng mạng thật. Ngoại lệ trong fixture kiểm tra ánh xạ lỗi của provider, không kiểm tra thuật toán phát hiện timeout trong HTTP client của Spring. Nếu bước chuyển từ mô hình nghiệp vụ sang DTO nằm bên trong `QuoteService`, fixture trả DTO sẽ bỏ qua bước đó; bổ sung kiểm thử trực tiếp bộ chuyển thật cho scale, miền giá trị và độ chính xác thời gian.

## 8. Thay đổi schema: đánh giá theo từng consumer, không theo cảm giác

Một thay đổi có vẻ nhỏ trên Java có thể phá consumer Python. Tính tương thích phụ thuộc vào yêu cầu của consumer đã phát hành, không chỉ phụ thuộc việc JSON vẫn parse được.

| Thay đổi provider | Với consumer trong bài | Lý do |
| --- | --- | --- |
| Thêm trường tùy chọn `display_label` | Tương thích | Consumer bỏ qua trường chưa biết |
| Đổi thứ tự khóa hoặc khoảng trắng | Tương thích | So sánh cấu trúc, không so chuỗi JSON nguyên văn |
| Đổi `amount` từ chuỗi sang number | Không tương thích | Vi phạm kiểu và có nguy cơ mất chính xác |
| Đổi `amount` thành `total` | Không tương thích | Mất khóa bắt buộc |
| Bỏ `note` khi null | Không tương thích | Khóa bắt buộc không còn tồn tại |
| Tăng tiền lên ba chữ số thập phân | Không tương thích | Consumer từ chối scale mới |
| Xuất giờ không có offset | Không tương thích | Không xác định được thời điểm tuyệt đối |
| Chuyển UTC `Z` sang `+07:00` | Consumer đọc được, nhưng lệch cam kết provider hiện tại | Consumer nhận nhiều dạng hơn dạng chuẩn provider được phép xuất |
| Thêm giá trị `EUR` vào loại tiền | Không tương thích với luồng consumer này | Consumer chỉ có hành vi cho USD |
| Thêm trường bắt buộc vào request | Có thể phá client cũ | Client cũ không gửi trường mới dù schema response không đổi |

Không dùng `additionalProperties: false` chỉ để bắt mọi thay đổi nếu chiến lược mong muốn là mở rộng cộng thêm. Ngược lại, bỏ qua trường lạ không có nghĩa là chấp nhận trường bắt buộc bị mất hoặc giá trị mới có ý nghĩa nghiệp vụ chưa được xử lý.

Một quy trình nâng cấp an toàn cho đổi tên trường:

1. Giữ `amount` cũ, thêm `total` mới với cùng ngữ nghĩa đã công bố.
2. Kiểm thử provider với hợp đồng consumer cũ và consumer mới.
3. Phát hành consumer có thể đọc trường mới theo quy tắc rõ ràng. Nếu nhận cả hai mà giá trị khác nhau, coi đó là lỗi thay vì chọn tùy tiện.
4. Theo dõi việc dùng phiên bản cũ theo cơ chế quan sát đã cho phép.
5. Chỉ bỏ trường cũ khi hết giai đoạn hỗ trợ, hoặc cung cấp phiên bản API mới.

Không tự động cập nhật toàn bộ expected fixture mỗi lần provider thay đổi. Một test đỏ phải dẫn tới quyết định: đây là lỗi triển khai hay thay đổi hợp đồng cần phối hợp phát hành?

## 9. Timeout: kiểm thử kết quả, không bắt test phải chờ

Cần phân biệt các tình huống:

| Tình huống | Consumer quan sát | Điều nên kiểm thử |
| --- | --- | --- |
| Chưa kết nối được trong hạn | Ngoại lệ kết nối quá hạn | Chuyển thành lỗi cục bộ đúng loại |
| Chờ đọc dữ liệu quá hạn | Ngoại lệ đọc quá hạn | Không trả fixture thành công hoặc dữ liệu nửa chừng |
| Chờ lấy kết nối trong pool | Ngoại lệ pool quá hạn | Phân loại được; không nhầm với phản hồi HTTP |
| Provider trả `504` | Một phản hồi HTTP hợp lệ có mã lỗi | Nhánh xử lý status và schema lỗi |
| Provider trả `200` nhưng JSON sai | Lỗi hợp đồng | Không gọi đây là timeout và không retry theo chính sách timeout |

Trong ví dụ, `httpx.Timeout(2.0, connect=0.5)` cấu hình thời gian chờ theo từng loại thao tác. Không nên diễn giải nó thành hạn tổng cộng 2 giây cho mọi công việc và mọi lần retry. Nếu nghiệp vụ cần deadline đầu cuối, hãy thiết kế ngân sách thời gian riêng và kiểm thử với đồng hồ giả lập hoặc thành phần điều phối có thể tiêm vào.

Không dùng `sleep()` dài để “chắc chắn” gây timeout trong bài kiểm thử hợp đồng. Hãy để mock transport phát sinh đúng lớp ngoại lệ và kiểm tra:

- Ngoại lệ nghiệp vụ được đưa ra đúng loại, giữ nguyên nguyên nhân phục vụ chẩn đoán.
- Không tạo báo giá mặc định hoặc thay số tiền bằng 0 để che lỗi.
- Không có vòng lặp retry vô hạn; ví dụ này cam kết chỉ một lần gọi.
- Tác vụ nền không ghi trạng thái thành công khi chưa có kết quả hợp lệ.
- Nếu có retry, số lần, điều kiện, khoảng chờ và tổng ngân sách đều được quy định và kiểm tra bằng scheduler giả lập.

GET báo giá thường không tạo thay đổi nghiệp vụ, nhưng vẫn phải cân nhắc tải và deadline nếu retry. Với yêu cầu ghi dữ liệu, timeout **không chứng minh** server chưa thực hiện thao tác. Cần hợp đồng idempotency hoặc cơ chế tra cứu kết quả riêng trước khi cho phép retry, không suy rộng từ ví dụ GET này.

Trong ứng dụng ASGI hoặc tác vụ nền bất đồng bộ, phân biệt timeout của thư viện HTTP với tín hiệu hủy của tác vụ. Không bắt mọi ngoại lệ chỉ để chuyển tất cả thành `QuoteTimeout`; việc đó có thể nuốt lỗi lập trình và phá cơ chế hủy.

## 10. Đưa hợp đồng vào quy trình phát triển và phát hành

Một vòng kiểm tra hợp lý cho ứng dụng Python tích hợp Spring:

1. Chốt schema, các quy tắc ngữ nghĩa và tập fixture nhỏ có tên dễ hiểu.
2. Consumer chạy kiểm thử giải mã và mock HTTP trong mỗi thay đổi mã.
3. Provider chạy kiểm thử controller/serialization/advice với dữ liệu trong bộ nhớ.
4. Cùng một phiên bản hợp đồng phải được kiểm tra ở hai phía. Có thể chia sẻ artifact schema/fixture có phiên bản hoặc dùng cơ chế consumer-driven contract phù hợp với dự án.
5. Kiểm tra provider mới với hợp đồng của các consumer còn được hỗ trợ, không chỉ với nhánh mới nhất của consumer.
6. Sau lớp hợp đồng, mới chạy kiểm thử tích hợp cô lập để kiểm chứng cấu hình client, timeout thực, proxy và cách lưu dữ liệu.
7. Chặn phát hành khi có thay đổi phá hợp đồng chưa được phối hợp. Không bỏ qua test chỉ vì API trả mã `200`.

Tập fixture nhỏ nên bao gồm: số tiền 0, số tiền lớn, offset tương đương, offset khác thời điểm, null, thiếu khóa, trường mới tùy chọn và lỗi timeout giả lập. Tránh nhân mọi trường hợp thành tích Descartes khổng lồ; thêm vài ca phối hợp quan trọng, chẳng hạn số tiền lớn đi cùng note null và timestamp có microsecond.

Dùng dữ liệu học tập, không sao chép payload thật có tên khách hàng, token hoặc thông tin thanh toán vào kho mã. Khi test thất bại, báo đường dẫn trường, kiểu kỳ vọng và loại lỗi; không cần ghi toàn bộ phản hồi thật vào log.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Chỉ so sánh số tiền sau khi ép kiểu; test vẫn qua với `0.1` hoặc `"0.1"` | So sánh số bỏ qua kiểu JSON và scale, che thay đổi serializer | Sai: ép mọi giá trị qua `float`. Đúng: kiểm tra chuỗi bằng `MONEY.fullmatch`, rồi kiểm tra `Decimal` có exponent `-2`; provider kiểm tra `isTextual()` và `"0.10"` |
| Dùng `replace(tzinfo=UTC)` với `10:00+07:00` | Thay nhãn thay vì đổi múi giờ làm sai thời điểm bảy giờ | Giải mã offset rồi dùng `astimezone(UTC)`; test phải thu được `03:00Z` và giữ khác biệt của hai offset khi giờ địa phương trùng nhau |
| Chỉ dựa vào regex hoặc `format` để nhận timestamp | Regex vẫn nhận ngày không tồn tại; một số công cụ không bật kiểm tra `format`, còn bộ giải mã có thể chuẩn hóa offset phút sai | Kiểm tra hình dạng, miền giờ/phút offset và ngày bằng bộ giải mã; test ngày 30/2, `+07:60` và chuyển UTC vượt miền đều phải gây `QuoteProtocolError` |
| Dùng `payload.get("note")` hoặc bật bỏ null toàn cục rồi coi thiếu khóa như null | Làm mất sự khác nhau giữa khóa bắt buộc có null và khóa không tồn tại | Consumer kiểm tra `required.issubset(payload)` trước; provider giữ `note` bằng cấu hình phù hợp rồi assert cả `has("note")` lẫn `isNull()` |
| Cập nhật expected fixture ngay khi đổi `amount` thành `total` | Cả test lẫn mã cùng đổi nên không còn bảo vệ consumer cũ | Giữ bộ hợp đồng phiên bản cũ trong cổng phát hành; thêm trường mới trước, kiểm tra hai trường nhất quán và chỉ bỏ trường cũ sau giai đoạn hỗ trợ |
| Dùng `sleep()` hoặc bắt mọi ngoại lệ thành timeout | Test chậm, dễ chập chờn và trộn lỗi HTTP, lỗi dữ liệu hoặc tín hiệu hủy với lỗi truyền tải | Mock đúng `httpx.ReadTimeout`; bắt `TimeoutException` có chọn lọc, kiểm tra riêng HTTP `504`, giữ nguyên nguyên nhân và assert số lần gọi bằng 1 |
| Chỉ cho Python đọc fixture rồi tuyên bố Spring đạt hợp đồng | Fixture có thể không giống JSON do Jackson hoặc advice thật tạo ra | Thêm MockMvc dùng controller/advice/Jackson thật với cổng nghiệp vụ giả lập; kiểm tra status, media type, kiểu JSON và trường null trên phản hồi thực của tầng MVC |

## Bài thực hành

Chỉ chỉnh fixture và mã kiểm thử trong môi trường cô lập, không gọi dịch vụ bên ngoài. Mỗi bài dùng một bản sao mới của JSON thành công ở mục 2, không kế thừa thay đổi của bài trước.

1. **Kiểu và scale của tiền:** Cho ba biến thể `amount` là `"0.10"`, `0.1` và `"0.1"`. Viết test cho từng biến thể, xuất bảng nhận/từ chối; với ca nhận phải có assertion kiểu `Decimal`, giá trị và exponent, không chỉ so sánh số sau ép kiểu.
2. **So sánh thời điểm và giới hạn offset:** Cho `2025-01-15T03:00:00Z`, `2025-01-15T10:00:00+07:00`, `2025-01-15T10:00:00+08:00` và `2025-01-15T10:00:00+07:60`. Viết assertion về thời điểm UTC và chênh lệch giây của ba ca đầu; ca cuối phải có kết quả lỗi cụ thể.
3. **Ba trạng thái note:** Tạo ba phản hồi lần lượt có `note: null`, `note: ""` và không có khóa `note`. Viết ba test độc lập, nêu rõ giá trị `Quote.note` hoặc lớp lỗi mong đợi; không dùng chung một assertion dựa vào tính đúng/sai của giá trị.
4. **Tiến hóa schema:** Ở biến thể A, thêm `display_label: "sample"`; ở biến thể B, chỉ đổi `amount` thành `total`, giữ nguyên giá trị `"0.10"`. Lập bảng tương thích với consumer hiện tại, viết hai test nhận/từ chối và đề xuất ba bước phát hành để chuyển dần sang tên mới mà consumer cũ vẫn đọc được.
5. **Hai loại quá hạn:** Dùng mock cho GET `q-42` ở hai ca độc lập: phát sinh `httpx.ReadTimeout`; trả `504`, `application/problem+json`, `{"code": "DEPENDENCY_TIMEOUT"}`. Viết test lớp lỗi, nguyên nhân hoặc status có thể truy cập, số lần gọi đúng một và không sinh báo giá mặc định.
6. **Chẩn đoán provider:** Trong cấu hình kiểm thử cô lập của ứng dụng Spring giả định ở mục 7, lần lượt thử bỏ khóa `note` khi null và xuất `amount` dưới dạng JSON number. Nộp ma trận mỗi biến đổi với assertion MockMvc/JsonNode phải đỏ, cách sửa tương ứng và một lần kiểm tra lại hợp đồng cũ sau khi sửa. Không thay expected fixture để hợp thức hóa hai biến đổi.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. `"0.10"` được nhận: `isinstance(quote.amount, Decimal)`, bằng `Decimal("0.10")` và exponent `-2`. `0.1` và `"0.1"` đều gây `QuoteProtocolError`: ca thứ nhất sai kiểu JSON, ca thứ hai sai hình dạng hai chữ số thập phân. Dựng `Decimal` từ số thực sau đó không khôi phục được hợp đồng kiểu chuỗi ban đầu.
2. Hai mốc đầu đều thành `03:00Z`, chênh lệch 0 giây. Mốc thứ ba thành `02:00Z`, sớm hơn mốc đầu 3.600 giây vì offset tăng một giờ trong khi giờ địa phương giữ nguyên. `+07:60` phải gây `QuoteProtocolError` vì phút offset vượt 59, không tự chuẩn hóa sang `+08:00`.
3. Với null, kiểm tra `quote.note is None`; với chuỗi rỗng, kiểm tra `quote.note == ""` và kiểu chuỗi; với khóa bị bỏ, dùng `pytest.raises(QuoteProtocolError)`. Hai ca đầu giữ nguyên hai ý nghĩa hợp lệ khác nhau, ca cuối vi phạm sự hiện diện bắt buộc của khóa.
4. A tương thích vì consumer bỏ qua trường tùy chọn lạ; B bị từ chối do thiếu `amount`. Ba bước chuyển tiếp: provider giữ `amount` và thêm `total` nhất quán; phát hành consumer mới theo quy tắc ưu tiên/xung đột rõ ràng và kiểm tra cả hai phiên bản; chỉ loại bỏ `amount` sau khi ngừng hỗ trợ consumer cũ hoặc đưa sang API phiên bản mới. Không chỉ đổi fixture cũ vì cần bảo vệ bản consumer còn hoạt động.
5. Ca ngoại lệ phải bắt `QuoteTimeout`, kiểm tra `isinstance(error.__cause__, httpx.ReadTimeout)` và bộ đếm gọi là 1. Ca HTTP phải bắt `httpx.HTTPStatusError`, kiểm tra `error.response.status_code == 504`, media type và `error.response.json()["code"] == "DEPENDENCY_TIMEOUT"`; bộ đếm cũng là 1. Cả hai đều kết thúc bằng lỗi, không trả `Quote`: một bên chưa có phản hồi HTTP để xử lý, bên còn lại đã nhận phản hồi lỗi.
6. Khi bỏ null, `body.has("note")` phải đỏ; kiểm tra này phân biệt khóa thiếu với JSON null trước khi đọc `isNull()`. Khi xuất số tiền thành number, `body.path("amount").isTextual()` phải đỏ. Sửa inclusion cho `note` và serializer/mapper tiền để tạo chuỗi scale 2, rồi chạy lại cả hai assertion cùng các ca tiền lớn và lỗi `504` của hợp đồng cũ. Khôi phục test xanh bằng sửa triển khai, không bằng sửa cam kết đã có.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `Decimal("0.10") == Decimal("0.1")` không đủ để chứng minh phản hồi đúng hợp đồng?
2. Vì sao `Instant` hoặc một offset đơn lẻ không thay thế được tên vùng múi giờ khi nghiệp vụ cần lịch theo giờ địa phương?
3. `required: ["note"]` và kiểu cho phép `null` trong JSON Schema có mâu thuẫn không? `additionalProperties: true` có làm mất yêu cầu đó không?
4. Cùng một thay đổi từ `Z` sang `+07:00` có thể được consumer đọc thành công nhưng vẫn làm provider vi phạm hợp đồng như thế nào?
5. Test phát sinh `PoolTimeout` bằng mock chứng minh điều gì, và vì sao không chứng minh cấu hình deadline thật đã đúng?
6. Khi provider mới chỉ vượt qua hợp đồng của consumer nhánh mới nhất, tại sao chưa đủ căn cứ để phát hành? Cần giữ thêm bằng chứng nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Phép so sánh kiểm tra giá trị số, không chứng minh JSON ban đầu là chuỗi hay có đúng hai chữ số thập phân. Cần kiểm tra kiểu và hình dạng trên đường truyền, rồi mới kiểm tra `Decimal` và scale.
2. `Instant` lưu một thời điểm tuyệt đối, còn offset chỉ mô tả độ lệch ở thời điểm đó; chúng không chứa quy tắc chuyển giờ của vùng cho các ngày khác. Nếu cần lịch địa phương hoặc giữ ngữ cảnh vùng, hợp đồng phải có tên vùng và quy tắc xử lý giờ trùng/giờ không tồn tại phù hợp.
3. Không mâu thuẫn: `required` quyết định khóa phải tồn tại; kiểu quyết định giá trị của khóa được là chuỗi hoặc null. `additionalProperties: true` chỉ cho phép khóa ngoài danh sách, không bỏ nghĩa vụ có các khóa bắt buộc.
4. Consumer trong bài nhận nhiều dạng offset và chuẩn hóa chúng thành cùng thời điểm. Provider lại cam kết dạng xuất hẹp hơn là UTC hậu tố `Z`; kiểm thử provider vì vậy phải giữ cả yêu cầu biểu diễn, không chỉ so sánh thời điểm.
5. Mock chứng minh consumer chuyển đúng loại ngoại lệ thành `QuoteTimeout`, giữ nguyên nguyên nhân và không retry ngoài chính sách. Nó không dùng pool hoặc bộ đếm thời gian thật nên không chứng minh thư viện đã phát hiện quá hạn; điều đó thuộc kiểm thử tích hợp cô lập riêng.
6. Consumer đang triển khai có thể vẫn yêu cầu trường hoặc kiểu cũ. Cần kết quả kiểm thử provider mới với từng phiên bản hợp đồng consumer còn được hỗ trợ, cùng quyết định tương thích hoặc kế hoạch chuyển tiếp; nhánh mới nhất không đại diện cho toàn bộ tập đó.

</details>

## Checklist trước khi xuất bản

- [ ] Consumer và provider cùng tham chiếu một phiên bản hợp đồng, liệt kê được các phiên bản consumer cũ còn phải hỗ trợ.
- [ ] Ca `"0.00"`, `"0.10"`, số tiền lớn đều được nhận đúng scale; JSON number, số mũ, giá trị âm và quá giới hạn đều bị từ chối.
- [ ] Hai offset cùng thời điểm cho UTC bằng nhau, hai giờ địa phương trùng nhưng offset khác nhau vẫn giữ đúng chênh lệch.
- [ ] Timestamp thiếu offset, ngày sai, phút offset vượt 59, độ chính xác quá 6 chữ số và chuyển UTC tràn miền đều có kiểm thử từ chối.
- [ ] `note: null`, `note: ""` và thiếu `note` có test riêng ở consumer; provider chứng minh khóa null vẫn tồn tại trên JSON.
- [ ] Thêm trường tùy chọn vẫn được nhận; đổi tên khóa bắt buộc, đổi kiểu tiền và thêm loại tiền chưa hỗ trợ bị phát hiện.
- [ ] MockMvc quan sát status, media type, kiểu tiền, timestamp chuẩn và schema lỗi bằng controller/advice/Jackson thật trong context cô lập.
- [ ] Timeout cục bộ và HTTP `504` có assertion lớp lỗi khác nhau, giữ thông tin chẩn đoán cần thiết và chỉ gọi một lần theo chính sách mẫu.
- [ ] Mọi fixture là dữ liệu học tập mới cho từng test; mock không gọi mạng, không dùng `sleep()` để gây quá hạn và không truy cập DB/hàng đợi thật khi khởi động test.
- [ ] CI chặn thay đổi phá hợp đồng chưa có kế hoạch chuyển tiếp; expected fixture không bị cập nhật hàng loạt để che lỗi và log không chứa payload nhạy cảm.

## Ghi nhớ

Điểm cốt lõi: kiểm thử hợp đồng bảo vệ **cách hai ứng dụng hiểu dữ liệu và lỗi**, không chỉ bảo vệ việc gửi và nhận được một tài liệu JSON. Decimal, múi giờ, null, tiến hóa schema và timeout đều phải được diễn đạt thành quy tắc cụ thể, quan sát được và kiểm thử lặp lại bằng dữ liệu giả lập ổn định.

## Tài liệu tham khảo

- [Python: decimal](https://docs.python.org/3/library/decimal.html) — Tra cách tạo `Decimal` từ chuỗi, so sánh giá trị, biểu diễn và exponent để kiểm tra scale.
- [Python: datetime](https://docs.python.org/3/library/datetime.html) — Tra `fromisoformat`, đối tượng aware/naive, `astimezone` và giới hạn biểu diễn thời điểm của Python.
- [HTTPX: Transports](https://www.python-httpx.org/advanced/transports/) — Tra `MockTransport` và cách tiêm phản hồi hoặc ngoại lệ trong tiến trình thay vì gọi dịch vụ thật.
- [HTTPX: Timeouts](https://www.python-httpx.org/advanced/timeouts/) — Tra các loại connect/read/write/pool timeout và phạm vi cấu hình, tránh diễn giải thành deadline tổng đầu-cuối.
- [Spring Framework: MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html) — Tra kiểm thử tầng MVC qua hạ tầng Spring mà không mở HTTP server thật, cùng các kiểm tra phản hồi.
- [JSON Schema: Draft 2020-12](https://json-schema.org/draft/2020-12) — Tra đặc tả các ràng buộc schema và vai trò của `format`; đối chiếu sự hiện diện, kiểu giá trị và trường bổ sung.
