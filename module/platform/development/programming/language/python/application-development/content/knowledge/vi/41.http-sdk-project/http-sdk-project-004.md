# Bổ sung xác thực, retry theo hợp đồng và log đã che token, header cùng dữ liệu nhạy cảm

> **Trọng tâm bài học:** Thiết kế một SDK đọc danh mục có xác thực tập trung, retry hữu hạn theo hợp đồng và log chỉ chứa metadata đã được cho phép. **Nguyên tắc cốt lõi:** Dừng ngay khi bị từ chối xác thực; chỉ lặp lại lỗi tạm thời được duyệt cho thao tác đọc và loại token, header cùng payload khỏi biên log ngay từ đầu.

## Mục tiêu học tập

- Phân biệt lỗi cấu hình cục bộ, phản hồi từ chối quyền và lỗi tạm thời dựa trên hợp đồng của Catalog Mẫu.
- Xác định vị trí gắn xác thực thống nhất mà không trộn vào phương thức nghiệp vụ hoặc tự thay marker khi bị từ chối.
- Tính số lần gửi, backoff và ngân sách đợi cho một chuỗi phản hồi giả cụ thể.
- Thiết kế allowlist kiểm tra cả tên trường lẫn miền giá trị, không đưa request/response thô vào logger.
- Đối chiếu thủ công luồng thành công và luồng dừng của SDK bằng fixture trong bộ nhớ, không gọi dịch vụ thật.

## Bối cảnh và ranh giới thiết kế

Một SDK HTTP có thể nhận đúng dữ liệu nhưng vẫn gây rắc rối cho ứng dụng sử dụng nó: gọi lại khi bị từ chối quyền, kéo dài thời gian chờ không giới hạn hoặc ghi nguyên header xác thực vào log. Trong dự án SDK HTTP của module phát triển ứng dụng Python, ba việc này phải được thiết kế cùng nhau. Xác thực quyết định yêu cầu nào được gửi; hợp đồng retry quyết định lúc nào được lặp lại; chính sách log quyết định thông tin nào được rời khỏi luồng xử lý.

Bài dùng **Python 3.12, thư viện chuẩn và transport giả lập trong bộ nhớ**. Danh mục văn phòng phẩm “Catalog Mẫu” là dịch vụ hư cấu do nhóm phát triển sở hữu. Mọi phản hồi là dữ liệu tĩnh; mọi thông tin xác thực đều là marker giả. Không có địa chỉ máy chủ, kết nối mạng, đọc kho bí mật, đăng nhập hay cấp token thật. Các đoạn mã và kết quả bên dưới phục vụ đọc và đối chiếu thiết kế, chưa được thực thi trong bài.

SDK chỉ có thao tác `list_catalog`, tương ứng `GET /catalog` trong mô hình. Không có thao tác ghi, đổi tài khoản, tự làm mới token hoặc tự tăng quyền. Một ứng dụng CLI, dịch vụ web hay tác vụ nền đều có thể dùng cùng tầng SDK; ứng dụng gọi SDK vẫn chịu trách nhiệm về cấu hình, vòng đời client và cách trình bày lỗi cho người dùng.

## 1. Chốt hợp đồng trước khi bổ sung retry

### Hợp đồng xác thực của Catalog Mẫu

| Tình huống | Hành vi được phép |
| --- | --- |
| Chưa có marker cấu hình hợp lệ của bài | Báo `AuthConfigError` trước khi gọi transport |
| Có marker `FAKE_CATALOG_READER_ONLY` | Tạo header `Authorization: Bearer FAKE_CATALOG_READER_ONLY` trong bộ nhớ |
| Phản hồi `401` hoặc `403` | Báo `AuthDenied`, kết thúc lần gọi ngay, không retry |
| Phản hồi từ chối có cả `Retry-After` | Vẫn kết thúc vì quyết định xác thực có ưu tiên cao hơn retry |
| Ứng dụng muốn thay cấu hình | Đó là quyết định riêng của bên gọi, không phải nhánh tự động trong SDK này |

`401` biểu thị thiếu thông tin xác thực hợp lệ; `403` biểu thị máy chủ hiểu nhưng từ chối yêu cầu. Không thể kết luận mọi `403` đều chỉ do thiếu scope. Quy tắc **dừng trên cả hai mã** là chính sách của SDK đang thiết kế. [RFC 9110, mục 15.5.2 và 15.5.4](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.2).

Cách biểu diễn `Authorization: Bearer <giá trị>` dựa trên cơ chế bearer trong [RFC 6750, mục 2.1](https://www.rfc-editor.org/rfc/rfc6750.html#section-2.1). Marker trong bài không phải access token và phép so sánh marker không phải cơ chế kiểm chứng token cho hệ thống thật. Với tích hợp thật đã được phê duyệt, giá trị do cơ chế cấu hình bí mật của ứng dụng cung cấp; SDK không tìm hoặc thu thập thông tin xác thực. Bearer phải được bảo vệ khi lưu trữ và truyền tải; việc giấu khỏi log không thay thế bảo vệ đường truyền. [RFC 6750, mục 5](https://www.rfc-editor.org/rfc/rfc6750.html#section-5).

### Hợp đồng retry riêng của bài

HTTP phân biệt phương thức an toàn và tính lũy đẳng. Việc một thao tác có thể lặp lại về ngữ nghĩa không tự quyết định chính sách retry của SDK. Bài chỉ cho retry thao tác đọc `list_catalog` đã được xác nhận không tạo thay đổi nghiệp vụ. [RFC 9110, mục 9.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2).

| Thành phần | Quy ước của Catalog Mẫu |
| --- | --- |
| Thao tác được retry | Duy nhất `list_catalog`, `GET /catalog` |
| Lỗi transport được retry | Duy nhất `ReadTimeout` giả lập của bài |
| Trạng thái phản hồi được retry | `429`, `502`, `503`, `504` |
| Thành công | Duy nhất `200`, với tuple tên mặt hàng đúng schema đơn giản |
| Lỗi khác | Dừng; gồm `400`, `401`, `403`, `404`, `500`, redirect và schema không hợp lệ |
| Số lần gửi tối đa | 3 lần, bao gồm lần đầu, tức nhiều nhất 2 retry |
| Backoff khi không có chỉ dẫn | 250 ms trước lần 2; 500 ms trước lần 3 |
| Đợi tối đa mỗi retry | 2.000 ms |
| Tổng ngân sách đợi | 3.000 ms trong một lần gọi `list_catalog` |

Danh sách mã tạm thời trên là quyết định của dịch vụ hư cấu, không phải mặc định áp dụng cho mọi API. Ví dụ, `500` không được retry trong bài dù một số dịch vụ khác có thể quy định khác. Không dùng `except Exception` để biến mọi lỗi thành lỗi tạm thời.

`429` có thể kèm `Retry-After`. [RFC 6585, mục 4](https://www.rfc-editor.org/rfc/rfc6585.html#section-4). Trường này có thể biểu diễn số giây hoặc HTTP-date. [RFC 9110, mục 10.2.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3). Fixture của bài cố ý chỉ chấp nhận chuỗi chính xác `"0"`, `"1"`, `"2"`; dạng ngày, số lớn hơn và giá trị khác đều khiến SDK **dừng**, không đoán và không tự đợi ngắn hơn chỉ dẫn. Nếu thiếu trường, dùng backoff mặc định. Nếu có giá trị được hỗ trợ:

```text
delay_ms = max(backoff_ms, Retry-After tính theo ms)
chỉ retry khi:
  còn lượt gửi
  và delay_ms <= 2.000
  và tổng đợi trước đó + delay_ms <= 3.000
```

Đây là tập con chủ động của định dạng HTTP, không phải parser `Retry-After` tổng quát. Thời gian đợi là **thời gian ảo** trong ví dụ. Ngân sách 3.000 ms không phải deadline đầu-cuối: nó không bao gồm thời gian xử lý một yêu cầu. Tầng transport thật, nếu được phát triển riêng, còn cần timeout và deadline phù hợp hợp đồng.

## 2. Phân tách ba biên trách nhiệm

```mermaid
flowchart TD
    A["Ứng dụng gọi list_catalog"] --> B["Kiểm tra cấu hình và dựng header trong bộ nhớ"]
    B -->|"Cấu hình hợp lệ"| C["Điều phối lần gửi có giới hạn"]
    B -->|"Cấu hình sai"| X["Dừng với thông điệp lỗi cố định"]
    C --> D["FakeTransport lấy kết quả tĩnh"]
    D --> E["Phân loại phản hồi hoặc ReadTimeout"]
    E -->|"401 hoặc 403"| X
    E -->|"200 đúng schema"| R["Trả tuple mặt hàng cho ứng dụng"]
    E -->|"Lỗi khác hoặc sai schema"| X
    E -->|"Lỗi tạm thời được cho phép"| F["Kiểm tra lượt gửi và ngân sách đợi"]
    F -->|"Còn lượt và đủ ngân sách"| G["FakeClock ghi khoảng đợi ảo"]
    F -->|"Không được phép đợi thêm"| X
    G --> C
    C -.-> L["SafeLog chỉ nhận sự kiện và số đã kiểm tra"]
    E -.-> L
    F -.-> L
```

- **Auth** không ghi token, không tự thay marker khi gặp lỗi.
- **Transport** không có retry nội bộ. Nếu cả SDK và transport cùng lặp, số lần gửi có thể vượt dự kiến.
- **Điều phối** là nơi duy nhất quyết định retry. Lỗi xác thực được xét trước lỗi tạm thời.
- **Log** không nhận đối tượng chứa header hoặc dữ liệu danh mục. Chính sách không phụ thuộc vào việc người gọi có nhớ xóa từng trường hay không.

## 3. Dữ liệu và log an toàn trong bộ nhớ

Các khối Python trong mục 3 đến 5 là những phần nối tiếp của cùng một ví dụ. Không cần cài thư viện HTTP. `Request` và `Reply` chỉ mô hình hóa giao diện, không thực hiện HTTP.

```python
from dataclasses import dataclass, field
from enum import Enum

FAKE_READER = "FAKE_CATALOG_READER_ONLY"
MAX_ATTEMPTS = 3
MAX_DELAY_MS = 2_000
MAX_WAIT_MS = 3_000
BACKOFF_MS = (250, 500)
RETRY_STATUSES = frozenset({429, 502, 503, 504})


class AuthConfigError(Exception):
    pass


class AuthDenied(Exception):
    pass


class CatalogUnavailable(Exception):
    pass


class ContractError(Exception):
    pass


class ReadTimeout(Exception):
    """Chỉ là lỗi tạm thời giả lập trong bộ nhớ."""


@dataclass(frozen=True)
class Credential:
    value: str = field(repr=False)

    def authorization(self) -> str:
        # Chỉ nhận marker giả của fixture, không nhận credential thật.
        if type(self.value) is not str or self.value != FAKE_READER:
            raise AuthConfigError("fake_credential_required")
        return "Bearer " + self.value


@dataclass(frozen=True)
class Request:
    method: str
    route: str
    headers: dict[str, str] = field(repr=False)


@dataclass(frozen=True)
class Reply:
    status: int
    # Fixture dùng tên header chữ thường, đã chuẩn hóa.
    headers: dict[str, str] = field(default_factory=dict, repr=False)
    items: tuple[str, ...] | None = field(default=None, repr=False)


class Event(Enum):
    CONFIG_REJECTED = "config_rejected"
    ATTEMPT = "attempt"
    SUCCESS = "success"
    AUTH_DENIED = "auth_denied"
    HTTP_REJECTED = "http_rejected"
    SCHEMA_REJECTED = "schema_rejected"
    READ_TIMEOUT = "read_timeout"
    RETRY_SCHEDULED = "retry_scheduled"
    RETRY_STOPPED = "retry_stopped"


class SafeLog:
    def __init__(self) -> None:
        self.rows: list[dict[str, str | int]] = []

    def emit(
        self,
        event: Event,
        attempt: int,
        *,
        status: int | None = None,
        delay_ms: int | None = None,
    ) -> None:
        # Kiểm tra cả giá trị, không chỉ tên trường.
        if type(event) is not Event:
            raise ValueError("invalid_log_event")
        if type(attempt) is not int or not 0 <= attempt <= MAX_ATTEMPTS:
            raise ValueError("invalid_log_attempt")
        if status is not None:
            if type(status) is not int or not 100 <= status <= 599:
                raise ValueError("invalid_log_status")
        if delay_ms is not None:
            if type(delay_ms) is not int or not 0 <= delay_ms <= MAX_DELAY_MS:
                raise ValueError("invalid_log_delay")
        row: dict[str, str | int] = {
            "event": event.value,
            "operation": "list_catalog",
            "attempt": attempt,
        }
        if status is not None:
            row["status"] = status
        if delay_ms is not None:
            row["delay_ms"] = delay_ms
        self.rows.append(row)
```

`SafeLog` không có tham số nhận header, URL, dữ liệu danh mục, thông điệp từ máy chủ hoặc ngoại lệ. `operation` là hằng do SDK đặt, không phải một chuỗi bên ngoài tùy ý. Số trạng thái và số mili giây chỉ được đưa vào log sau kiểm tra. Cách này giữ thông tin vận hành cần thiết mà không sao chép dữ liệu nhạy cảm sang kênh quan sát.

`field(repr=False)` loại trường khỏi biểu diễn `repr` do dataclass sinh ra. Nó giúp giảm vô tình hiển thị giá trị, nhưng không mã hóa, không xóa dữ liệu và không ngăn truy cập trực tiếp hoặc chuyển đối tượng thành dict. Không đưa `Request`, `Reply` hay `Credential` nguyên vẹn vào logger. [Tài liệu `dataclasses.field`, Python 3.12](https://docs.python.org/3.12/library/dataclasses.html#dataclasses.field).

## 4. Transport và đồng hồ giả: mọi kết quả đều được định trước

```python
class FakeTransport:
    def __init__(self, steps: tuple[Reply | ReadTimeout, ...]) -> None:
        self._steps = iter(steps)
        self.calls = 0

    def send(self, request: Request) -> Reply:
        if request.method != "GET" or request.route != "/catalog":
            raise ContractError("fixture_read_only")
        expected = {"Authorization": "Bearer " + FAKE_READER}
        if request.headers != expected:
            raise ContractError("fixture_auth_shape_invalid")
        self.calls += 1
        try:
            step = next(self._steps)
        except StopIteration:
            raise ContractError("fixture_exhausted") from None
        if isinstance(step, ReadTimeout):
            raise step
        return step


class FakeClock:
    def __init__(self) -> None:
        self.waits_ms: list[int] = []

    @property
    def elapsed_ms(self) -> int:
        return sum(self.waits_ms)

    def wait(self, delay_ms: int) -> None:
        # Không time.sleep, không chờ thực tế.
        self.waits_ms.append(delay_ms)


def retry_delay_ms(reply: Reply | None, attempt: int) -> int | None:
    # Chỉ được gọi sau khi xác nhận attempt < MAX_ATTEMPTS.
    base = BACKOFF_MS[attempt - 1]
    if reply is None:
        return base  # ReadTimeout giả lập, không có phản hồi.
    raw = reply.headers.get("retry-after")
    if raw is None:
        return base
    if type(raw) is not str or raw not in {"0", "1", "2"}:
        return None  # Dừng thay vì đoán hoặc rút ngắn thời gian.
    return max(base, int(raw) * 1_000)
```

`FakeTransport` chỉ kiểm tra hình dạng request giả. Kết quả xác thực thành công hay bị từ chối là `Reply` đã xếp sẵn, không được suy ra từ việc marker qua kiểm tra cục bộ. Không có socket, session HTTP hoặc cơ chế đọc cấu hình ngoài bộ nhớ.

Đối với ví dụ này, header phản hồi được nhập bằng khóa chữ thường, chẳng hạn `"retry-after"`. Đây là quy ước của fixture, không phải yêu cầu đối với cách máy chủ thật viết hoa tên trường. Một adapter HTTP riêng phải xử lý tên trường không phân biệt hoa thường và không làm mất thông tin cần cho hợp đồng. [RFC 9110, mục 5.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-5.1).

## 5. Vòng điều phối: dừng sớm, retry có ngân sách

```python
class CatalogClient:
    def __init__(
        self,
        transport: FakeTransport,
        credential: Credential,
        log: SafeLog,
    ) -> None:
        self._transport = transport
        self._credential = credential
        self._log = log
        self.last_clock: FakeClock | None = None

    def list_catalog(self) -> tuple[str, ...]:
        # Mỗi lần gọi có ngân sách đợi riêng.
        clock = FakeClock()
        self.last_clock = clock
        try:
            authorization = self._credential.authorization()
        except AuthConfigError:
            self._log.emit(Event.CONFIG_REJECTED, 0)
            raise AuthConfigError("fake_credential_required") from None

        request = Request("GET", "/catalog", {"Authorization": authorization})
        for attempt in range(1, MAX_ATTEMPTS + 1):
            self._log.emit(Event.ATTEMPT, attempt)
            reply: Reply | None = None
            status: int | None = None
            try:
                reply = self._transport.send(request)
            except ReadTimeout:
                self._log.emit(Event.READ_TIMEOUT, attempt)
                # Không dùng str(exception), repr(exception) hoặc traceback.

            if reply is not None:
                status = reply.status
                if type(status) is not int or not 100 <= status <= 599:
                    raise ContractError("invalid_fixture_status")
                if status in {401, 403}:
                    self._log.emit(Event.AUTH_DENIED, attempt, status=status)
                    raise AuthDenied("catalog_access_denied") from None
                if status == 200:
                    items = reply.items
                    if type(items) is not tuple or not all(
                        type(item) is str for item in items
                    ):
                        self._log.emit(Event.SCHEMA_REJECTED, attempt, status=status)
                        raise ContractError("catalog_schema_invalid")
                    self._log.emit(Event.SUCCESS, attempt, status=status)
                    return items
                if status not in RETRY_STATUSES:
                    self._log.emit(Event.HTTP_REJECTED, attempt, status=status)
                    raise ContractError("catalog_response_rejected")

            # Đến đây chỉ còn ReadTimeout hoặc trạng thái tạm thời đã cho phép.
            if attempt == MAX_ATTEMPTS:
                self._log.emit(Event.RETRY_STOPPED, attempt, status=status)
                raise CatalogUnavailable("retry_attempts_exhausted") from None
            delay_ms = retry_delay_ms(reply, attempt)
            if (
                delay_ms is None
                or delay_ms > MAX_DELAY_MS
                or clock.elapsed_ms + delay_ms > MAX_WAIT_MS
            ):
                self._log.emit(Event.RETRY_STOPPED, attempt, status=status)
                raise CatalogUnavailable("retry_wait_not_permitted") from None
            self._log.emit(
                Event.RETRY_SCHEDULED,
                attempt,
                status=status,
                delay_ms=delay_ms,
            )
            clock.wait(delay_ms)

        raise AssertionError("unreachable_retry_state")
```

Những điểm cần đọc kỹ:

1. `attempt=0` chỉ dùng khi lỗi cấu hình chưa gửi request. Lần gửi đầu là `attempt=1`, không phải retry thứ nhất.
2. Cả `401` lẫn `403` thoát trước vùng lập lịch retry. Header yêu cầu đợi không thay đổi quyết định này; không có nhánh làm mới token.
3. `ReadTimeout` được bắt riêng. Lỗi fixture, lỗi lập trình hay ngoại lệ ngoài hợp đồng đều dừng, không bị gom vào một vòng retry chung.
4. Đối với kết quả tạm thời ở lần 3, SDK báo hết lượt ngay. Không tính thêm backoff hoặc ghi thêm một lần đợi sau lượt cuối.
5. Lỗi schema sau `200` không phải lý do gửi lại. Không ghi nội dung không hợp lệ vào thông điệp lỗi.
6. Ngoại lệ công khai do SDK tạo dùng chuỗi hằng; không đính kèm response. `from None` hạn chế hiển thị ngữ cảnh ngoại lệ trong traceback mặc định, không phải công cụ xóa dữ liệu khỏi bộ nhớ.

`last_clock` và các danh sách trong ví dụ chỉ để quan sát thủ công. Client này không được thiết kế cho gọi đồng thời: lần gọi sau sẽ thay `last_clock`. Khi tích hợp vào ứng dụng có nhiều tác vụ, trạng thái theo từng lần gọi phải tách riêng; không biến biến quan sát của fixture thành trạng thái dùng chung trong client sản xuất.

## 6. Che dữ liệu bằng cách không đưa dữ liệu đó vào log

Với bài này, “đã che” nghĩa là **loại hoàn toàn các nhóm dữ liệu nhạy cảm trước biên log**, thay vì lưu nguyên văn rồi thay vài ký tự bằng dấu sao.

| Nguồn dữ liệu | Chính sách trong bài | Thông tin thay thế được phép |
| --- | --- | --- |
| Token/marker và header xác thực | Không ghi cả giá trị lẫn hậu tố | `config_rejected` hoặc `auth_denied` |
| Mọi request/response header, kể cả cookie | Không ghi dict header hoặc đối tượng bao chứa | Mã trạng thái đã kiểm tra |
| URL, query, đường dẫn có định danh | Không ghi chuỗi thô | `operation="list_catalog"` cố định |
| Tên mặt hàng, payload, thông tin cá nhân giả | Không ghi nội dung | `success` hoặc `schema_rejected` |
| Nội dung lỗi máy chủ, exception thô | Không nội suy và không ghi stack chứa dữ liệu thô | Mã sự kiện cố định |
| Chỉ dẫn đợi | Không ghi giá trị header thô | `delay_ms` đã parse và kiểm tra giới hạn |

Một denylist chỉ bỏ khóa `Authorization` sẽ bỏ sót cookie, header tự đặt, query hoặc bí mật nằm trong thông điệp lỗi. Một allowlist chỉ xét **tên** khóa cũng chưa đủ: nếu nhận `operation` tùy ý, người gọi vẫn có thể vô tình truyền dữ liệu vào đó. `SafeLog` vì thế tự đặt operation và chỉ nhận enum, số có giới hạn.

Khi nối với `logging` của Python, ứng dụng có thể chuyển từng bản ghi an toàn qua thông điệp hằng và một trường riêng, ví dụ `logger.info("catalog_sdk_event", extra={"sdk_event": row})`. `extra` bổ sung thuộc tính vào `LogRecord`, không tự che dữ liệu; `exc_info` bổ sung thông tin ngoại lệ. Không dùng `logger.exception()` hay `exc_info=True` cho lỗi thô trong luồng này. Cấu hình formatter và nơi nhận log thuộc về ứng dụng, không đặt cấu hình root logger trong thư viện SDK. [Tài liệu `logging`, Python 3.12](https://docs.python.org/3.12/library/logging.html#logging.Logger.debug).

Chính sách SDK không tự bảo vệ log riêng của framework, APM hoặc transport khác. Không bật chế độ dump request/response thô trong các tầng đó; kiểm tra riêng chính sách thu thập body, header và biến cục bộ. Trong bài không kết nối hay cấu hình những hệ thống này.

## 7. Sản phẩm mẫu: SDK đọc Catalog Mẫu đầu-cuối trong bộ nhớ

**Bối cảnh và đầu vào:** Ứng dụng cần lấy hai mặt hàng mẫu của danh mục hư cấu do nhóm sở hữu. Credential duy nhất là marker `FAKE_CATALOG_READER_ONLY`; transport nhận sẵn hai phản hồi: `503` với `retry-after="1"`, sau đó `200` với tuple `("Sổ tay mẫu", "Bút mẫu")`. Đầu ra cần bàn giao là tuple mặt hàng cho ứng dụng và chuỗi log metadata không có header hay payload.

**Sản phẩm hoàn chỉnh:** Ghép các khối Python ở mục 3, 4, 5 theo đúng thứ tự vào cùng một file rồi đặt khối dưới đây ở cuối file đó để có ví dụ đầy đủ dùng thư viện chuẩn. Khối gọi chỉ làm việc với đối tượng trong bộ nhớ; bài không thực thi mã, không chạy kiểm thử và không kết nối mạng. Các kết quả ghi bên dưới đều là dự đoán khi đọc luồng:

```python
safe_log = SafeLog()
fake_transport = FakeTransport((
    Reply(503, headers={"retry-after": "1"}),
    Reply(200, items=("Sổ tay mẫu", "Bút mẫu")),
))
client = CatalogClient(fake_transport, Credential(FAKE_READER), safe_log)
items = client.list_catalog()
# Khi đọc luồng list_catalog bằng tay:
# - items mong đợi: ("Sổ tay mẫu", "Bút mẫu")
# - fake_transport.calls mong đợi: 2
# - client.last_clock.waits_ms mong đợi: [1000]
# Đây là dự đoán theo mã nguồn, không phải kết quả thực thi.
```

Chuỗi bản ghi mong đợi, cũng được suy ra bằng tay:

```text
{"event": "attempt", "operation": "list_catalog", "attempt": 1}
{"event": "retry_scheduled", "operation": "list_catalog", "attempt": 1, "status": 503, "delay_ms": 1000}
{"event": "attempt", "operation": "list_catalog", "attempt": 2}
{"event": "success", "operation": "list_catalog", "attempt": 2, "status": 200}
```

**Phân tích ba lựa chọn thiết kế:**

1. Credential dựng header một lần trước vòng gửi để cấu hình sai kết thúc trước transport; xác thực cục bộ đúng hình dạng vẫn không thay thế quyết định cấp quyền của phản hồi giả.
2. Chỉ điều phối SDK quản lý retry, còn transport và đồng hồ chỉ làm một việc. Nhờ đó ca này có đúng hai lần gửi, một lần đợi 1.000 ms, không bị nhân số lần gửi bởi các tầng retry lồng nhau.
3. Tuple mặt hàng đi về bên gọi, còn logger chỉ nhận enum và số đã kiểm tra. Có thể giải thích vì sao lần đầu chậm mà không sao chép credential, header hay tên mặt hàng vào log.

**Nhánh ngoại lệ:** Nếu thay phản hồi thứ hai bằng `403` có `retry-after="1"`, kết quả trở thành `AuthDenied`, vẫn chỉ gửi hai lần và đợi `[1000]`. Chuỗi log kết thúc bằng `auth_denied` ở lượt 2 thay vì `success`; không thêm khoảng đợi hay tiêu thụ phản hồi tiếp theo. Nếu ngay phản hồi đầu đã từ chối thì chỉ gửi một lần, không đợi.

Đọc độc lập từng hàng sau; mỗi hàng bắt đầu bằng một client, transport và log mới. `200 hợp lệ` nghĩa là `Reply(200, items=("Sổ tay mẫu",))`. Các kết quả liệt kê là tiêu chí đối chiếu thiết kế, không phải báo cáo kiểm thử đã chạy.

| Cấu hình hoặc chuỗi kết quả giả | Số lần gửi | Danh sách đợi ảo (ms) | Kết thúc dự kiến |
| --- | ---: | --- | --- |
| `Credential("")` | 0 | `[]` | `AuthConfigError`, sự kiện cấu hình ở lượt 0 |
| `401`, rồi `200 hợp lệ` | 1 | `[]` | `AuthDenied`, không đọc kết quả thứ hai |
| `403` kèm `retry-after="1"`, rồi `200 hợp lệ` | 1 | `[]` | `AuthDenied`, không đợi |
| `429` kèm `retry-after="2"`, rồi `200 hợp lệ` | 2 | `[2000]` | Thành công |
| `ReadTimeout()`, rồi `200 hợp lệ` | 2 | `[250]` | Thành công, không ghi thông điệp ngoại lệ |
| `502`, `504`, `503`, rồi `200 hợp lệ` | 3 | `[250, 500]` | `CatalogUnavailable`, không đọc kết quả thứ tư |
| `503` kèm `retry-after="2"`, lặp lại cùng phản hồi | 2 | `[2000]` | Lượt đợi tiếp làm tổng thành 4.000 ms nên dừng |
| `503` kèm `retry-after="5"`, rồi `200 hợp lệ` | 1 | `[]` | Dừng, không cắt chỉ dẫn xuống 2 giây |
| `503` kèm `retry-after="tomorrow"` hoặc HTTP-date | 1 | `[]` | Dừng vì fixture không hỗ trợ dạng đó |
| `500`, rồi `200 hợp lệ` | 1 | `[]` | `ContractError`, mã này không nằm trong hợp đồng retry |
| `Reply(200, items=None)` | 1 | `[]` | `ContractError` vì schema sai, không retry |

Đối chiếu thêm tính riêng tư bằng marker tĩnh: đặt `"FAKE_PRIVATE_NOTE"` trong một header phản hồi và `"FAKE_PRIVATE_TITLE"` trong tuple mặt hàng của ca thành công. Duyệt những trường mà `SafeLog.emit` tạo ra: không có đường dữ liệu nào đưa hai marker đó, `FAKE_READER`, `Authorization`, `headers` hay `items` vào log. Việc dữ liệu được trả cho ứng dụng là đúng chức năng; nó không cho phép SDK sao chép dữ liệu vào log. Không dùng bí mật thật để làm bài đối chiếu.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Gặp `403` kèm `Retry-After` vẫn lập lịch gửi lại | Ưu tiên chỉ dẫn đợi hơn quyết định xác thực, làm tiếp tục gửi yêu cầu đã bị từ chối | Xét `401`/`403` trước nhánh retry và kết thúc bằng `AuthDenied`; không đổi marker hay tự tăng quyền |
| Dùng `except Exception` để retry mọi lỗi | Lỗi schema, lỗi fixture hoặc lỗi lập trình bị coi là lỗi tạm thời, che mất nguyên nhân | Chỉ bắt `ReadTimeout`; chỉ duyệt `429`, `502`, `503`, `504` cho `list_catalog`, các lỗi còn lại dừng |
| Hiểu `MAX_ATTEMPTS=3` là ba retry sau lần đầu | Đếm sai một lượt, có thể gửi bốn lần và vượt hợp đồng | Đếm lần đầu là lượt 1; sau lượt 3 báo hết lượt ngay, không ghi thêm khoảng đợi |
| Cắt `Retry-After="5"` xuống 2 giây hoặc chỉ giới hạn từng lần đợi | Gửi lại sớm hơn chỉ dẫn hoặc bỏ qua tổng ngân sách đợi | Dừng trên giá trị không hỗ trợ; với giá trị hợp lệ dùng `max` cùng backoff và kiểm tra cả tổng 3.000 ms trước khi đợi |
| Ghi dict header rồi chỉ xóa khóa `Authorization` | Cookie, header tự đặt hoặc dữ liệu nằm trong các trường khác vẫn có thể lọt log | Không truyền dict thô qua biên log; giữ enum và các trường số có miền giá trị được kiểm tra |
| Cho phép `operation` là chuỗi tùy ý hoặc log exception thô | Allowlist tên khóa không ngăn dữ liệu nhạy cảm nằm trong giá trị | Đặt `operation="list_catalog"` bằng hằng; dùng mã lỗi cố định, không nội suy response/exception |
| Cho rằng `repr=False` hoặc `from None` đã xóa bí mật | Chúng chỉ thay đổi cách hiển thị nhất định; dữ liệu vẫn có trong đối tượng | Không log toàn bộ đối tượng; kiểm tra ranh giới dữ liệu trước logger thay vì dựa vào biểu diễn của đối tượng |

## Bài thực hành

Mỗi bài độc lập, chỉ đọc và lập bảng trên dữ liệu giả trong bộ nhớ. Không thực thi mã, chạy kiểm thử hay gọi dịch vụ. `200 hợp lệ` có nghĩa như trong sản phẩm mẫu.

1. **Cơ bản, tính backoff:** Với chuỗi `503` kèm `retry-after="0"`, rồi `200 hợp lệ`, hãy ghi số lần gửi, danh sách đợi ảo và kết quả cuối. Giải thích vì sao khoảng đợi không phải 0 ms.
2. **Ngoại lệ xác thực:** Với chuỗi `503` không header, `401`, `200 hợp lệ`, hãy ghi số lần gửi, danh sách đợi và ngoại lệ cuối. Nêu rõ có được tiêu thụ kết quả thứ ba hay không và vì sao.
3. **Ranh giới log:** Một người đề nghị thêm `headers: dict` vào `SafeLog.emit`, rồi chỉ xóa khóa `Authorization`. Header giả còn có `Cookie: FAKE_PRIVATE_NOTE`; response chứa tên `FAKE_PRIVATE_TITLE`. Hãy chỉ ra ít nhất hai đường rò dữ liệu nếu ghi đối tượng thô và mô tả giao diện log thay thế giữ nguyên allowlist hiện tại.
4. **Thiết kế tổng hợp:** Có đề nghị dùng cùng vòng retry cho một thao tác tạo mặt hàng, không có hợp đồng mới nào được phê duyệt. Viết quyết định thiết kế gồm: chấp nhận hay từ chối; ba ranh giới trong SDK hiện tại ngăn việc mở rộng đó; các thông tin hợp đồng còn thiếu để đánh giá trong công việc riêng. Không viết hay thực hiện thao tác ghi và không thay đổi phạm vi bài.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Gửi 2 lần, đợi `[250]`, trả tuple của `200 hợp lệ`. Khoảng đợi là 250 ms do `max(250, 0)`; hợp đồng vẫn giữ backoff tối thiểu dù chỉ dẫn không đòi đợi thêm.
2. Gửi 2 lần, đợi `[250]`, kết thúc `AuthDenied`; kết quả thứ ba không được tiêu thụ. Lỗi tạm thời trước đó không biến lỗi xác thực sau đó thành lỗi có thể retry.
3. Cookie chứa marker có thể lọt qua vì không có tên `Authorization`; log response hoặc exception thô cũng có thể mang tên mặt hàng hay dữ liệu khác. Giữ `SafeLog` chỉ nhận enum và số đã kiểm tra, operation là hằng, không thêm cổng nhận dict thô. Muốn có thông tin mới phải xác định trường an toàn và miền giá trị trước, vì chỉ bỏ một tên khóa không giới hạn được các đường dữ liệu còn lại.
4. Từ chối dùng chung vòng retry trong phạm vi hiện tại: `CatalogClient` chỉ công khai `list_catalog`; `FakeTransport` chỉ nhận `GET /catalog`; danh sách lỗi và ngân sách chỉ được duyệt cho thao tác đọc này. Bài không cấp chính sách retry cho thao tác ghi. Một đánh giá riêng còn thiếu hợp đồng tác dụng phụ, khả năng lặp lại an toàn khi chưa biết kết quả lần gửi trước và chính sách lỗi/deadline do dịch vụ phê duyệt. Vì thiếu các bảo đảm đó, không mở rộng bằng cách gắn cờ tùy ý để bỏ qua ranh giới hiện có.

</details>

## Câu hỏi tự kiểm tra

1. Có thể kết luận mọi phản hồi `403` đều do thiếu scope không? Chính sách SDK trong bài là gì?
2. Tính an toàn hoặc lũy đẳng của phương thức có tự cho phép SDK retry mọi lỗi HTTP không?
3. Vì sao `field(repr=False)` không đủ làm chính sách bảo vệ log?
4. Tổng ngân sách đợi 3.000 ms có bảo đảm lời gọi kết thúc trong 3 giây không?
5. Khóa `retry-after` chữ thường trong fixture có nghĩa máy chủ thật phải dùng đúng cách viết đó không?
6. Nếu transport cũng retry nội bộ, điều gì xảy ra với giới hạn ba lần gửi mà SDK đang công bố?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. `403` cho biết máy chủ hiểu nhưng từ chối yêu cầu, không chỉ rõ mọi nguyên nhân đều là scope. SDK dừng ngay trên cả `401` và `403`, không retry hay tự thay cấu hình để tiếp tục.
2. Không. Những thuộc tính đó mô tả ngữ nghĩa phương thức; quyền retry còn phụ thuộc hợp đồng lỗi, số lần gửi và ngân sách. Bài chỉ cho phép tập lỗi tạm thời đã liệt kê của `list_catalog`.
3. Nó chỉ bỏ trường khỏi `repr` do dataclass sinh ra, không ngăn truy cập trực tiếp, chuyển thành dict hay log dữ liệu bằng đường khác. Chính sách phải loại dữ liệu trước biên log.
4. Không. Đây chỉ là tổng thời gian đợi giữa các lượt, không gồm thời gian thực hiện từng yêu cầu. Transport thật cần timeout và deadline đầu-cuối riêng theo hợp đồng.
5. Không. Tên trường HTTP không phân biệt hoa thường; chữ thường chỉ là quy ước đầu vào tĩnh của fixture. Adapter riêng phải chuẩn hóa đúng thay vì áp đặt quy ước fixture lên dịch vụ thật.
6. Mỗi lần gọi `send` có thể phát sinh nhiều lần gửi thật, nên ba lượt của SDK không còn bảo đảm tối đa ba lần gửi. Giữ một tầng quyết định retry hoặc phải có hợp đồng phối hợp khác, không âm thầm bật cả hai.

</details>

## Checklist trước khi xuất bản

- [ ] Đường vào nghiệp vụ chỉ có `list_catalog`; fixture chỉ chấp nhận `GET /catalog` của danh mục hư cấu.
- [ ] Tất cả credential và dữ liệu riêng tư dùng marker giả trong bộ nhớ; không có địa chỉ máy chủ, kết nối mạng hay truy cập kho bí mật.
- [ ] Cấu hình sai kết thúc trước transport với `calls=0` và sự kiện ở `attempt=0` khi đối chiếu luồng.
- [ ] Cả `401` và `403`, kể cả khi kèm `Retry-After`, đều kết thúc ngay mà không thêm retry hay khoảng đợi.
- [ ] Chỉ `ReadTimeout` và `429`, `502`, `503`, `504` của thao tác đọc đi vào nhánh retry; lỗi schema và mã khác dừng.
- [ ] Đếm tối đa 3 lần gửi gồm lần đầu; sau lượt cuối không tính hay ghi thêm backoff.
- [ ] Khoảng đợi từng lượt không quá 2.000 ms, tổng không quá 3.000 ms; giá trị `Retry-After` ngoài tập hỗ trợ dẫn đến dừng, không bị cắt ngắn.
- [ ] Log chỉ gồm `event`, `operation`, `attempt` và `status`/`delay_ms` khi có; tên sự kiện, operation và miền số đều bị giới hạn.
- [ ] Không có đường đưa credential, header, payload, thông điệp máy chủ hoặc exception thô vào log; formatter không được coi là công cụ che dữ liệu tự động.
- [ ] Luồng thành công, từ chối quyền và hết ngân sách có bảng kết quả dự kiến riêng; ghi rõ đây là đối chiếu thủ công, không tuyên bố đã thực thi hoặc kiểm thử.
- [ ] Phân biệt ngân sách đợi với deadline; ghi rõ client có `last_clock` chỉ để quan sát và không hỗ trợ gọi đồng thời như một client sản xuất.

## Kết luận

Thứ tự quyết định làm nên tính dự đoán được của SDK: kiểm tra cấu hình trước khi gửi; dừng ngay khi bị từ chối xác thực; chỉ retry lỗi tạm thời đã được chấp thuận của thao tác đọc; kiểm tra cả lượt gửi lẫn ngân sách đợi; cuối cùng chỉ ghi metadata có miền giá trị hẹp. Dữ liệu chẩn đoán hữu ích không cần chứa token, header hay payload. Toàn bộ thiết kế có thể được đọc, lập bảng và phản biện trên fixture trong bộ nhớ trước khi cân nhắc một adapter mạng riêng.

## Tài liệu tham khảo

- [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): Tra cứu ngữ nghĩa phương thức an toàn/lũy đẳng, tên trường HTTP, `Retry-After` và phản hồi `401`/`403` ở các mục 9.2, 5.1, 10.2.3, 15.5.2 và 15.5.4.
- [RFC 6585, mục 4: 429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585.html#section-4): Tra cứu ý nghĩa phản hồi `429` và việc phản hồi có thể kèm `Retry-After`; chính sách retry cụ thể vẫn do hợp đồng dịch vụ quyết định.
- [RFC 6750: OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Tra cứu cách biểu diễn bearer ở mục 2.1 và yêu cầu bảo vệ bearer ở mục 5; marker trong bài chỉ mô hình hóa hình dạng header, không phải triển khai OAuth.
- [Python 3.12: dataclasses.field](https://docs.python.org/3.12/library/dataclasses.html#dataclasses.field): Tra cứu tác dụng của `repr=False` đối với biểu diễn dataclass, để không nhầm nó với cơ chế bảo vệ bí mật.
- [Python 3.12: logging.Logger.debug](https://docs.python.org/3.12/library/logging.html#logging.Logger.debug): Tra cứu ý nghĩa `extra` và `exc_info` khi chuyển metadata đã an toàn vào hệ thống log của ứng dụng.
