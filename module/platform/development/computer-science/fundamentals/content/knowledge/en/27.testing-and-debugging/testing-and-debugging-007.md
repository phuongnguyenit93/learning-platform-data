# Test double, mock, stub và giới hạn của môi trường giả lập

Một ứng dụng bán hàng có chức năng **đặt đơn**: đọc giá từ danh mục, kiểm tra tồn kho, ghi giao dịch vào cơ sở dữ liệu, gọi cổng thanh toán và gửi email xác nhận. Khi muốn kiểm thử hàm đặt đơn, có nên gửi email thật, trừ tiền thật hoặc kết nối tới cơ sở dữ liệu production trong mỗi lần chạy test? **Không.** Ta cần kiểm soát các phụ thuộc để thử những trường hợp khác nhau mà không tạo tác dụng phụ không mong muốn.

Một cách phổ biến là dùng **test double**: đối tượng, hàm hoặc dịch vụ thay thế một phụ thuộc thật trong phạm vi kiểm thử. Nó có thể cung cấp dữ liệu được sắp đặt, lưu trạng thái trong bộ nhớ, ghi nhận lời gọi hoặc xác minh tương tác. Nhưng nếu test chỉ nói chuyện với những bản giả do chính đội phát triển dựng lên, nó có thể **đạt tất cả kiểm thử trong khi vẫn lỗi khi kết nối hệ thống thật**.

Đây là điểm cân bằng của bài học **“Test double, mock, stub và giới hạn của môi trường giả lập”** trong chương **Kiểm thử và gỡ lỗi** thuộc **COMPUTER_SCIENCE_FUNDAMENTALS**: dùng test double để kiểm soát biến đầu vào và cô lập lỗi, đồng thời hiểu rõ nó **đang mô phỏng điều gì, bỏ qua điều gì và cần loại kiểm chứng bổ sung nào**.

**Sau bài học, bạn có thể:**

- Phân biệt những khái niệm **dummy, stub, fake, spy, mock** và giải thích vì sao cách đặt tên trong framework đôi khi khác nhau.
- Chọn giữa **kiểm thử trạng thái/kết quả (state-based)** và **kiểm thử tương tác (interaction-based)** theo hợp đồng hành vi.
- Thiết kế **seam**, dependency injection và interface để thay phụ thuộc mà không làm mất nghĩa nghiệp vụ.
- Viết kiểm thử có thể chạy lặp lại với clock, nguồn ngẫu nhiên, filesystem, API, database và hàng đợi được kiểm soát.
- Nhận diện **over-mocking**, kiểm thử khẳng định chi tiết triển khai, lời gọi bị stub quá mức và lỗi bị che bởi môi trường giả.
- Giải thích vì sao fake DB, giả lập mạng hoặc HTTP mock không tự bảo đảm đúng transaction, độ trễ, retry, bảo mật hay hợp đồng hệ thống bên ngoài.
- Kết hợp unit test, integration/contract test, end-to-end test và fault-injection để tăng độ tin cậy mà không phụ thuộc hoàn toàn vào một mức kiểm thử.

**Lưu ý:** Những đoạn code là ví dụ giáo dục và được nêu rõ giả định. Có thể chạy một số mẫu Python độc lập, nhưng chúng không phải một hệ thống thanh toán production. Tên “mock” trong thư viện có thể chỉ một đối tượng linh hoạt vừa stub vừa spy; cần phân biệt **vai trò trong phép thử** với **tên class/API**.

## 1. Vì sao cần thay phụ thuộc khi kiểm thử?

Một hàm thuần:

```python
def add_tax(subtotal_minor: int, tax_rate_bps: int) -> int:
    return subtotal_minor + subtotal_minor * tax_rate_bps // 10_000


assert add_tax(10_000, 800) == 10_800
```

chỉ nhận số và trả số, nên rất dễ thử: biết input, tính expected output và so sánh. Nhưng phần mềm thực tế thường có **side effect**:

```python
def checkout(order, payment_gateway, database, email_sender):
    # ... đọc trạng thái, gọi thanh toán, lưu dữ liệu, gửi thông báo ...
    ...
```

Nếu mỗi test phải gọi cổng thanh toán thật, test có thể:

- Tốn phí hoặc thay đổi dữ liệu ngoài ý muốn.
- Phụ thuộc Internet, giới hạn API, khóa bí mật và trạng thái bên thứ ba.
- Chạy chậm, flaky hoặc thất bại khi dịch vụ ngoài mất kết nối.
- Không dễ tạo tình huống “payment đã thành công nhưng response bị mất”.
- Khó chạy đồng thời và lặp lại trên máy developer/CI.

**Test double** cung cấp cách thay một phụ thuộc tại điểm được thiết kế để thay thế, giúp điều khiển đầu vào và quan sát phản ứng của mã đang kiểm thử.

### System Under Test

Gọi **SUT (System Under Test)** là đơn vị hoặc hệ thống đang được kiểm thử. Ở cấp unit, SUT có thể là một hàm/class; ở cấp integration, SUT có thể gồm API cùng DB thật trong test container; ở cấp end-to-end, SUT có thể là toàn bộ ứng dụng triển khai.

```mermaid
flowchart LR
    T["Test"] --> S["SUT: OrderService"]
    S --> P["PaymentGateway dependency"]
    S --> D["Repository dependency"]
    S --> E["EmailSender dependency"]
    P -. "Có thể thay bằng double" .-> DP["Stub/spy/mock/fake"]
    D -. "Có thể thay bằng double" .-> DD["Fake repository"]
    E -. "Có thể thay bằng double" .-> DE["Recording sender"]
```

Điều quan trọng không phải **thay được càng nhiều càng tốt**, mà là **biết test đang kiểm tra boundary nào và giữ phụ thuộc thật nào** để phép thử có ý nghĩa.

## 2. Test double là thuật ngữ bao trùm

Trong điện ảnh, một diễn viên đóng thế xuất hiện thay diễn viên chính ở cảnh nhất định. Trong kiểm thử, **test double** xuất hiện thay một cộng tác viên thật để tạo một trạng thái hoặc quan sát hành vi.

Các thuật ngữ kinh điển thường gồm:

| Loại | Vai trò chính | Câu hỏi mà test có thể trả lời |
| --- | --- | --- |
| **Dummy** | Được truyền vào chỉ để đủ tham số, không được sử dụng trong đường kiểm thử | “Đường này không cần cộng tác viên ấy” |
| **Stub** | Trả về dữ liệu/kết quả đã định khi được gọi | “SUT xử lý thế nào khi phụ thuộc trả X?” |
| **Fake** | Có implementation làm việc được nhưng đơn giản hóa, ví dụ in-memory repository | “SUT có tương tác và cập nhật trạng thái theo mô hình fake không?” |
| **Spy** | Ghi lại lời gọi/tham số để test kiểm tra sau | “SUT đã gửi thông điệp nào?” |
| **Mock** | Được cấu hình expectation về tương tác và kiểm tra chúng | “SUT có tuân thủ giao thức tương tác đã mong đợi không?” |

Đây là **phân loại theo vai trò** để thảo luận. Nhiều thư viện gọi chung mọi đối tượng thay thế là `mock`, và một đối tượng có thể đồng thời **stub kết quả + ghi lại lời gọi + xác minh expectation**.

### Một hiểu lầm quan trọng

“Dùng `unittest.mock.Mock`” không chứng minh test đó là *mockist test* theo nghĩa lý thuyết. Nếu chỉ cấu hình `return_value` và kiểm kết quả SUT, đối tượng đang **đóng vai trò stub**. Nếu assert `assert_called_once_with`, ta đang **kiểm tương tác như spy/mock**.

### Test double không phải mọi dữ liệu giả

Một chuỗi `"user-42"` đặt trong test là **test data**. Một object `FakeUserRepository` thay repository thật mới là **test double**. Một bản sao môi trường production chứa dữ liệu ẩn danh là **test environment**, không tự là mock.

## 3. Dummy: tham số không được sử dụng trong kịch bản

Giả sử một hàm có tham số logger nhưng đường kiểm thử dừng trước khi ghi log:

```python
def validate_quantity(quantity: int, logger) -> bool:
    if quantity <= 0:
        return False
    logger.info("valid quantity")
    return True


class FailIfUsed:
    def info(self, message):
        raise AssertionError("Logger không được sử dụng ở nhánh này")


assert validate_quantity(0, FailIfUsed()) is False
```

`FailIfUsed` là một **dummy có tính canh gác** trong kịch bản này: nó được truyền vào nhưng không được dùng. Nếu SUT thay đổi và chạm logger, test ném lỗi.

### Khi nào dùng?

- API cần tham số mà đường được kiểm thử không quan tâm tới.
- Muốn tránh tạo hạ tầng thật cho một nhánh logic hoàn toàn độc lập.
- Muốn chứng minh nhánh lỗi input **không tạo side effect** ngoài ý muốn.

### Khi nào không nên dùng?

Nếu code thật luôn cần gọi dependency trong đường đó, dùng dummy sẽ làm test lỗi không vì yêu cầu nghiệp vụ mà vì setup sai. Khi dependency được gọi, cần một **stub, fake, spy hoặc mock** phù hợp.

### Đừng tạo dummy nguy hiểm

Một “dummy” trả giá trị mặc định có vẻ hợp lệ dù bị gọi có thể che lỗi. Khi mục đích là chứng minh không sử dụng dependency, một đối tượng **raise-on-use** hoặc strict mock thường rõ nghĩa hơn.

## 4. Stub: điều khiển dữ liệu trả về

**Stub** cung cấp các câu trả lời cố định hoặc theo tình huống để tạo nhánh kiểm thử.

Ví dụ bộ tra tỷ giá:

```python
from decimal import Decimal


class FixedRateProvider:
    def get_rate(self, base: str, quote: str) -> Decimal:
        if (base, quote) != ("USD", "VND"):
            raise ValueError("Unsupported currency pair in this stub")
        return Decimal("25000")


def convert(amount: Decimal, base: str, quote: str, rates) -> Decimal:
    if amount < 0:
        raise ValueError("Amount must be nonnegative")
    return amount * rates.get_rate(base, quote)


assert convert(Decimal("2"), "USD", "VND", FixedRateProvider()) == Decimal("50000")
```

Đoạn test đang chứng minh **công thức chuyển đổi và cách xử lý kết quả rate=25.000** trong SUT. Nó **không chứng minh** dịch vụ tỷ giá thực sẽ trả `Decimal`, hỗ trợ cặp đó hay không, có timeout/schema khác hay không.

### Stub nhiều kịch bản

```python
class RateUnavailable:
    def get_rate(self, base, quote):
        raise ConnectionError("rate provider unavailable")


def convert_or_fallback(amount, base, quote, rates):
    try:
        return convert(amount, base, quote, rates)
    except ConnectionError:
        return None


assert convert_or_fallback(Decimal("2"), "USD", "VND",
                           RateUnavailable()) is None
```

Test này chủ động chọn **nhánh lỗi phụ thuộc** để xem SUT có trả trạng thái như hợp đồng hay không.

### Hạn chế của stub

- Có thể trả dữ liệu **quá đẹp**, thiếu null/field lạ/biên số.
- Có thể luôn trả ngay, che timeout và race.
- Có thể bỏ qua kiểm tra auth, quota, retry, pagination.
- Có thể bị cấu hình dựa trên **giả định sai** về API thật.

Để stub hữu ích, hãy rút kịch bản từ **hợp đồng được kiểm chứng** và có integration/contract tests chống sai lệch.

## 5. Fake: một implementation đơn giản vẫn có hành vi

**Fake** thường là implementation đủ để hoạt động trong test nhưng không có tất cả đặc tính production. Ví dụ repository lưu bản ghi trong bộ nhớ:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Note:
    id: str
    owner_id: str
    text: str


class InMemoryNoteRepository:
    def __init__(self):
        self._notes: dict[str, Note] = {}

    def save(self, note: Note) -> None:
        self._notes[note.id] = note

    def find(self, note_id: str) -> Note | None:
        return self._notes.get(note_id)


def create_note(repo, note_id: str, owner_id: str, text: str) -> Note:
    if not text.strip():
        raise ValueError("Text must not be blank")
    note = Note(note_id, owner_id, text)
    repo.save(note)
    return note


repo = InMemoryNoteRepository()
created = create_note(repo, "n-1", "u-42", "Học về test double")
assert repo.find("n-1") == created
```

### Fake khác stub thế nào?

`FixedRateProvider` ở mục trước trả một giá trị dựng sẵn cho một lời gọi. `InMemoryNoteRepository` ở đây **lưu và đọc lại trạng thái** theo một implementation đơn giản. Fake có thể hỗ trợ nhiều thao tác và giúp test workflow dài hơn.

### Giới hạn nghiêm trọng của fake repository

Repository in-memory này **không** mô phỏng chính xác:

- SQL transaction và rollback.
- Isolation, lock và những race giữa nhiều transaction.
- Unique constraint, foreign key, collation, index.
- Crash/restart và durability.
- Network partition/replication lag.
- Permission/database row-level security.
- Truy vấn và phân trang theo SQL thực.

Hai request đồng thời cùng sửa `_notes` có thể có hành vi khác cơ sở dữ liệu production. Một test với fake xanh **không chứng minh** thao tác ghi đúng dưới concurrency thật.

### Fake có thể là nơi lưu in-memory, nhưng tên không quyết định

Một SQLite database thật chạy trong memory không đồng nghĩa fake database MySQL/PostgreSQL. Nó là **implementation DB khác**, với semantics SQL/isolation/type riêng. Tùy mục tiêu, có thể hữu ích cho test một phần, nhưng không thay được integration test với DB engine production.

## 6. Spy: ghi nhận điều đã được gọi

**Spy** là cộng tác viên hoặc wrapper có khả năng **ghi lại tương tác** để test kiểm tra sau khi SUT chạy. Nó có thể không thực hiện side effect thật.

Ví dụ một cổng gửi thông báo:

```python
class RecordingNotifier:
    def __init__(self):
        self.sent: list[tuple[str, str]] = []

    def send(self, recipient: str, message: str) -> None:
        self.sent.append((recipient, message))


def notify_confirmation(recipient: str, booking_id: str, notifier) -> None:
    if not booking_id:
        raise ValueError("booking_id cannot be empty")
    notifier.send(recipient, f"Đặt lịch {booking_id} đã được xác nhận")


notifier = RecordingNotifier()
notify_confirmation("u-42", "A-7", notifier)
assert notifier.sent == [
    ("u-42", "Đặt lịch A-7 đã được xác nhận")
]
```

Test ở đây kiểm tra **SUT yêu cầu gửi thông báo có nội dung và người nhận như mong đợi**, chứ không chứng minh dịch vụ email/SMS thật đã chuyển thông báo tới thiết bị người dùng.

### Spy không nhất thiết ngăn side effect

Một spy có thể **bọc một implementation thật**, ghi nhận lời gọi rồi chuyển tiếp. Nếu bọc email sender thật trong test, nó có thể vẫn gửi email. Vì vậy tên “spy” **không đủ** để đảm bảo test an toàn; phải hiểu nó có thực thi method gốc hay không.

### Khi nào kiểm lời gọi là hợp lý?

- Phát một domain event với payload đúng sau khi có trạng thái đủ điều kiện.
- Yêu cầu tạo audit event theo hợp đồng.
- Gọi cổng thanh toán đúng **một lần cho một ý định** trong một kịch bản.
- Không gọi phụ thuộc khi input không hợp lệ.

Không nên kiểm mọi lời gọi private helper nếu thay đổi cách tổ chức code không làm thay hợp đồng với bên ngoài.

## 7. Mock: đặt kỳ vọng lên tương tác

Trong phân loại kinh điển, **mock object** được lập trình với các **expectation** về lời gọi và có thể xác minh rằng SUT đã tuân thủ một giao thức tương tác mong muốn.

Ví dụ dùng `unittest.mock` của Python:

```python
from unittest.mock import Mock


def cancel_booking(booking_id: str, repo, audit):
    if not booking_id:
        raise ValueError("booking_id required")
    repo.cancel(booking_id)
    audit.record("booking.cancel_requested", booking_id)


repo = Mock()
audit = Mock()

cancel_booking("A-7", repo, audit)

repo.cancel.assert_called_once_with("A-7")
audit.record.assert_called_once_with("booking.cancel_requested", "A-7")
```

Ở đây `repo` và `audit` là những đối tượng do thư viện tên `Mock` cung cấp, và phép thử kiểm **số lần/các tham số gọi**. Ta chưa biết một repository thật có transaction đúng hay audit pipeline có lưu bền.

### Vai trò của expectation

Expectation có thể kiểm:

- Method nào được gọi.
- Được gọi bao nhiêu lần.
- Tham số/cấu trúc payload nào.
- Thứ tự gọi, nếu thứ tự là **một phần của hợp đồng**.
- Điều kiện “không được gọi” khi bị từ chối.

Ví dụ:

```python
gateway = Mock()
gateway.charge.return_value = {"status": "approved", "id": "P-1"}

result = gateway.charge("O-1", 10_000)

assert result["status"] == "approved"
gateway.charge.assert_called_once_with("O-1", 10_000)
```

Object này **vừa stub response vừa kiểm call như spy/mock**. Không cần cố phân chia thành các “hộp” tuyệt đối: tên chính xác phải dựa trên điều test **dự đoán và xác minh**.

### Mock có thể chấp nhận quá nhiều hành vi

Trong Python, `Mock()` có thể tạo child mocks khi truy cập thuộc tính chưa khai báo:

```python
service = Mock()
service.nonexistent_method("x")  # Có thể không báo sai ngay.
```

Nếu tên method thật bị đổi hoặc gõ sai, một mock quá linh hoạt có thể tiếp tục khiến test xanh. Dùng **`spec`/`spec_set`/`autospec`** khi phù hợp để tăng khả năng phát hiện lệch interface, nhưng chúng vẫn không thay thế kiểm thử tích hợp với implementation thật.

## 8. Chọn test double theo câu hỏi kiểm thử

Không có bảng quy tắc “unit test phải mock tất cả”. Hãy bắt đầu từ **hành vi cần chứng minh**.

| Mục tiêu | Lựa chọn thường phù hợp | Điều vẫn chưa biết |
| --- | --- | --- |
| Test nhánh trả kết quả khi API trả 404 | Stub trả lỗi 404 theo contract | API thật có trả cùng schema/mã? |
| Test tạo object rồi đọc lại trong bộ nhớ | Fake repository | SQL constraints/transactions thật? |
| Test không gửi email khi input sai | Spy/strict dummy | Môi trường thật có chặn gửi email qua đường khác? |
| Test gửi đúng một yêu cầu thanh toán | Mock/spy tại gateway boundary | Gateway có nhận/commit một lần không? |
| Test logic tính giá/thuế thuần | Không cần double | Chỉ cần kiểm dữ liệu, làm tròn, biên |
| Test migration DB | DB engine thật trong môi trường test | Production data scale/config vẫn khác |
| Test hợp đồng JSON của đối tác | Contract test với provider/verified schema | SLA/network live vẫn khác |
| Test UI đặt hàng từ đầu tới cuối | E2E trên stack gần thực | Mọi tổ hợp lỗi hiếm vẫn chưa được bao phủ |

### Nguyên tắc thực hành

1. Nếu phụ thuộc **rẻ, thuần và deterministic**, hãy dùng implementation thật khi hợp lý.
2. Nếu phụ thuộc có **side effect hoặc không ổn định**, dùng double để tạo test nhanh, an toàn.
3. Nếu hành vi phụ thuộc chứa **rủi ro kỹ thuật quan trọng**, phải có kiểm thử với implementation gần thật ở một tầng khác.
4. Nếu cả bài test lẫn SUT đều dựa vào cùng một giả định sai, test xanh không chứng minh giả định ấy đúng.

### Một cạm bẫy về tên gọi

“Stub API” đôi khi là một HTTP server chạy thật nhưng trả response dựng sẵn. Nó có thể là **stub ở tầng HTTP**, đồng thời là **fake service** ở mức hệ thống. Cách gọi ít quan trọng hơn việc nói rõ:

> “Trong test này, server giả hỗ trợ endpoint X và trả JSON Y, nhưng không mô phỏng giới hạn quota, bất đối xứng mạng hay nghiệp vụ thật của provider.”

## 9. Test dữ liệu đầu ra hay test tương tác?

Hai phong cách phổ biến:

- **State-based testing:** đưa input vào SUT, kiểm tra **result, state, output** bên ngoài có ý nghĩa.
- **Interaction-based testing:** kiểm tra SUT **đã cộng tác với dependency như thế nào**.

### Ví dụ cùng một nghiệp vụ

Giả sử ta cần bảo đảm “tạo một đơn chứa đúng tổng tiền”.

**Kiểm kết quả:**

```python
def calculate_order_total(items):
    return sum(price_minor * quantity for price_minor, quantity in items)


assert calculate_order_total([(2500, 2), (1000, 3)]) == 8000
```

**Kiểm tương tác:**

```python
from unittest.mock import Mock


def persist_order(repo, order_id, amount_minor):
    repo.save(order_id, amount_minor)


repo = Mock()
persist_order(repo, "O-7", 8000)
repo.save.assert_called_once_with("O-7", 8000)
```

Test tính giá chứng minh một **kết quả nghiệp vụ**. Test repository kiểm tra code **yêu cầu lưu** số tiền đó. Nó không chứng minh dữ liệu đã thực sự được lưu nếu DB thật có lỗi.

### Tránh kiểm hai lần đúng một chi tiết triển khai

Nếu test yêu cầu SUT gọi `repo.find()` rồi `repo.save()` theo đúng thứ tự nhưng một bản triển khai tốt hơn dùng một `repo.update_if_version()` nguyên tử, test có thể đỏ dù hợp đồng được giữ và thậm chí tính đúng concurrency đã cải thiện.

**Không kiểm thứ tự gọi nếu thứ tự không phải hợp đồng.** Một số thứ tự lại thật sự quan trọng, chẳng hạn:

- Không charge trước khi biết đơn/ý định hợp lệ.
- Không gửi thông báo hoàn tất trước khi transaction đã commit.
- Không sử dụng token trước khi xác minh.

Khi thứ tự quan trọng, hãy ghi **vì sao quan trọng và ranh giới quan sát**, không đơn giản sao chép cấu trúc method của phiên bản code hiện tại.

## 10. Arrange–Act–Assert và thiết kế phép thử

Một bài test dễ đọc thường tách:

1. **Arrange:** tạo dữ liệu, cấu hình fake/stub/clock, định nghĩa kỳ vọng.
2. **Act:** gọi đúng hành vi SUT muốn kiểm tra.
3. **Assert:** so kết quả, trạng thái và những tương tác có ý nghĩa.

```python
def reserve_seat(seat_id: str, inventory, notifier) -> bool:
    if not inventory.try_reserve(seat_id):
        return False
    notifier.send("seat.reserved", seat_id)
    return True


class SeatStub:
    def __init__(self, available: bool):
        self.available = available

    def try_reserve(self, seat_id: str) -> bool:
        return self.available


class EventSpy:
    def __init__(self):
        self.events = []

    def send(self, name: str, payload: str) -> None:
        self.events.append((name, payload))


# Arrange
inventory = SeatStub(False)
notifier = EventSpy()

# Act
result = reserve_seat("S-1", inventory, notifier)

# Assert
assert result is False
assert notifier.events == []
```

### Test này chứng minh gì?

Với **stub trả False**, SUT trả False và không gửi event. Điều này hữu ích. Nhưng `SeatStub` không lưu chỗ hoặc mô phỏng transaction; không thể lấy test này làm bằng chứng rằng **hai người tranh cùng một chỗ cuối thì không bao giờ bán trùng**.

### Một test nên có lý do thất bại rõ

Nếu test tạo 20 mocks và assert hơn 40 lời gọi, khi nó đỏ có thể rất khó hiểu **hành vi nào sai**. Tách theo các tình huống nghiệp vụ và chỉ xác minh những gì có ý nghĩa sẽ giúp gỡ lỗi nhanh hơn.

## 11. Seam và dependency injection: chỗ để thay phụ thuộc

**Seam** là vị trí mà hành vi có thể được thay thế/điều khiển mà không phải viết lại logic chính. **Dependency injection (DI)** là kỹ thuật cung cấp dependency từ bên ngoài qua constructor, tham số hàm, factory hoặc cơ chế framework thay vì tạo cứng bên trong.

### Thiết kế khó kiểm thử

```python
def register_customer(email: str):
    # Mã giả: hard-code phụ thuộc trực tiếp trong logic.
    import requests
    response = requests.post(
        "https://external.example.invalid/customers",
        json={"email": email},
        timeout=3,
    )
    response.raise_for_status()
    return response.json()["id"]
```

Hàm trên phụ thuộc URL/HTTP client và network, muốn kiểm thử không gọi mạng phải patch đúng nơi hoặc chỉnh thiết kế.

### Tách một port có nghĩa nghiệp vụ

```python
class CustomerRegistrar:
    def __init__(self, customer_gateway):
        self.gateway = customer_gateway

    def register(self, email: str) -> str:
        if "@" not in email:
            raise ValueError("Invalid email")
        return self.gateway.create_customer(email)


class GatewayStub:
    def create_customer(self, email: str) -> str:
        return "customer-007"


service = CustomerRegistrar(GatewayStub())
assert service.register("a@example.invalid") == "customer-007"
```

`CustomerRegistrar` tập trung vào **quy tắc ứng dụng**; adapter thật đảm nhiệm HTTP và error mapping. Test có thể thay adapter dễ dàng.

### Port không nên phản chiếu quá sát một thư viện

Port tốt có thể là:

```text
PaymentGateway.authorize(order_id, amount_minor, idempotency_key)
```

thay vì bắt mọi use case gọi:

```text
HttpClient.post(url, headers, body, timeout)
```

Ở mức domain, không cần biết chi tiết header HTTP. Ngược lại, test adapter HTTP phải kiểm tra **serialization, status/error mapping, authentication, timeouts** với tầng giao tiếp thật hoặc giả có hợp đồng rõ.

### DI không đồng nghĩa mỗi class phải có interface

Với một hàm thuần chỉ cộng số, không cần tạo `CalculatorInterface` chỉ để mock nó. Trừu tượng nên được đặt nơi có **ranh giới thay đổi hoặc tác dụng phụ rõ**, tránh làm mã phức tạp quá mức.

## 12. Patch đúng nơi tham chiếu được sử dụng

Trong nhiều ngôn ngữ/thư viện, monkey patch/mock có thể thay tên ở runtime. Khi đó **nơi patch** quyết định test có thực sự thay dependency mà SUT gọi hay không.

Ví dụ Python giả định trong mã nguồn:

```python
# module a.py
def read_rate():
    return 25_000

# module b.py
from a import read_rate

def quote():
    return 2 * read_rate()
```

Nếu `b.py` đã import tên `read_rate` vào namespace của nó, trong test cần patch **tên mà `b.quote` tra cứu**, ví dụ `b.read_rate`, không luôn chỉ patch `a.read_rate`.

Mã kiểm thử minh họa:

```python
from unittest.mock import patch
import b

with patch("b.read_rate", return_value=26_000) as rate_stub:
    assert b.quote() == 52_000
    rate_stub.assert_called_once_with()
```

### Tại sao patch sai vẫn nguy hiểm?

- Test vô tình gọi network thật.
- Test có thể xanh do cache hoặc môi trường local khác nhau.
- Mock được tạo ra nhưng **không bao giờ được sử dụng**, nên assert không có ý nghĩa.
- Khi refactor import, test bị phụ thuộc implementation details.

### Biện pháp

Ưu tiên **DI rõ ràng** cho các boundary quan trọng. Nếu dùng patch, chỉ rõ lookup location, assert interaction khi có ý nghĩa, và thêm test integration cho adapter. Không patch quá sâu vào thư viện bên thứ ba chỉ để né việc thiết kế port.

## 13. Strict mock, spec và autospec

Mock linh hoạt dễ viết test nhanh nhưng cũng dễ **chấp nhận method không tồn tại** hoặc chữ ký sai.

### Spec giới hạn tên thuộc tính

```python
from unittest.mock import Mock, create_autospec


class PaymentPort:
    def authorize(self, order_id: str, amount_minor: int) -> str:
        raise NotImplementedError


payment = create_autospec(PaymentPort, instance=True, spec_set=True)
payment.authorize.return_value = "AUTH-7"

assert payment.authorize("O-7", 10_000) == "AUTH-7"
payment.authorize.assert_called_once_with("O-7", 10_000)
```

`create_autospec` giúp giới hạn chữ ký lời gọi theo đối tượng spec; `spec_set` hạn chế việc gắn/truy cập thuộc tính không thuộc interface được chỉ định.

### Giới hạn của autospec

Autospec **không biết semantics**:

- `amount_minor=0` có được chấp nhận không?
- Hai lời gọi với cùng key có được trả cùng authorization không?
- Token có hết hạn không?
- Khi timeout thì gateway có thể đã charge không?
- Lỗi HTTP 409 tương ứng với lỗi domain nào?

Test có chữ ký đúng vẫn có thể giả định **hành vi sai** về bên ngoài. Interface shape là một phần của hợp đồng, không phải toàn bộ hợp đồng.

### Khi strict mock làm test giòn

Một thay đổi thêm lời gọi telemetry có thể khiến test fail nếu mock mặc định không cho bất kỳ tương tác khác. Nếu telemetry không thuộc business contract của unit đang kiểm thử, đừng buộc test phải nhận biết mọi chi tiết ấy. Strictness hữu ích khi nó **bảo vệ hợp đồng**, không phải khi nó **đóng băng cấu trúc code**.

## 14. Over-mocking: phép thử triển khai, không thử hành vi

**Over-mocking** xảy ra khi test thay quá nhiều cộng tác viên, kể cả phần logic thật nên được kiểm, và xác minh tỉ mỉ những lời gọi không phải hợp đồng nghiệp vụ.

### Ví dụ mùi thiết kế

```text
Test "đơn hàng được tính tổng đúng" nhưng:

mock PriceCalculator
mock TaxCalculator
mock DiscountCalculator
mock RoundingStrategy
mock OrderEntity
mock Repository

Mỗi mock được cấu hình để trả kết quả đã mong đợi.
Cuối cùng assert repository.save(10000).
```

Test ấy có thể chỉ chứng minh **cấu hình mocks khớp với chính mình**. Nó chưa thực sự thử công thức tính tiền, làm tròn hoặc giới hạn phiếu giảm giá.

### Một quy tắc thực dụng

- **Logic domain thuần:** ưu tiên **object thật** với input đa dạng.
- **Boundary bên ngoài:** thay bằng double để kiểm sự phản ứng của domain.
- **Adapter/serialization/DB integration:** có test riêng với implementation thật hoặc môi trường đủ gần.

### Hai kiểu lỗi đối nghịch

1. **False positive:** test xanh nhưng production sai vì toàn bộ phụ thuộc được lập trình trả kết quả “đẹp”.
2. **False negative/giòn:** test đỏ vì method được gọi khác thứ tự, dù kết quả quan sát đúng theo contract.

Một suite tốt cần giảm cả hai kiểu, thay vì tối đa hóa số lượng assert.

### Cách phản biện một assertion

Với mỗi `assert_called_once_with`, hãy hỏi:

> “Nếu một cách triển khai khác vẫn giữ đúng hành vi bên ngoài mà không thực hiện lời gọi này, test có nên thất bại không?”

Nếu câu trả lời **không**, có thể ta đang test chi tiết triển khai thay vì requirement.

## 15. Stub quá mức và nguy cơ tự xác nhận giả định sai

Một stub do nhóm tự viết thường dựa vào **cách nhóm tin rằng dependency sẽ hoạt động**. Nếu giả định ấy sai, SUT và test có thể đồng thời sai.

### Ví dụ JSON bên ngoài

Stub:

```json
{
  "amount": 1000,
  "currency": "VND",
  "status": "approved"
}
```

Nhưng provider thật có thể trả:

```json
{
  "amount_minor": "1000",
  "currency_code": "VND",
  "state": "AUTHORIZED",
  "provider_txn_id": "TX-7"
}
```

Nếu cả client và test đều được viết theo JSON stub đầu tiên, test xanh nhưng **tích hợp thất bại**.

### Dữ liệu đẹp che tình huống xấu

Một stub trả:

```text
status = SUCCESS
body = well_formed
latency = 0
errors = never
data = sorted
duplicates = none
```

có thể che các tình huống:

- Field tùy chọn vắng mặt hoặc `null`.
- Số quá lớn, encoding khác, thứ tự bản ghi không bảo đảm.
- Pagination/cursor thay đổi.
- Rate limiting, HTTP error hoặc retry-after.
- Duplicate messages, out-of-order delivery.
- Timeout xảy ra **sau khi** side effect phía server đã commit.

### Chiến lược cải thiện

1. Dùng **hợp đồng được phiên bản hóa** và ví dụ lấy từ provider/documentation đáng tin.
2. Viết **contract tests** để so consumer expectation với provider behavior.
3. Tạo stub case cho **biên, lỗi, dữ liệu thiếu, duplicate và timeouts**.
4. Kiểm thử kết nối **thật nhưng an toàn** trên môi trường staging/test account khi thích hợp.
5. Ghi rõ **điều stub không mô phỏng**, không diễn giải pass thành bảo đảm toàn hệ.

Mục tiêu không phải biến stub thành bản sao hoàn hảo của provider, vì điều đó khó và tốn kém; thay vào đó kết hợp các tầng kiểm thử để phát hiện những sai lệch quan trọng.

## 16. Deterministic test: cùng đầu vào, cùng kết quả kỳ vọng

Một phép thử **deterministic** nên cho cùng kết quả trong các điều kiện đã xác định, không phụ thuộc tùy tiện vào thời gian, thứ tự test trước, kết nối mạng hoặc dữ liệu còn sót.

### Nguồn nondeterminism thường gặp

| Nguồn | Lỗi có thể xuất hiện | Cách kiểm soát khi thích hợp |
| --- | --- | --- |
| Thời gian thật | Qua đúng ranh giới ngày/hạn token khiến test lúc pass lúc fail | Inject clock/fake clock |
| Randomness | ID hoặc lựa chọn thay đổi | Inject random source hoặc kiểm bất biến thay vì số cụ thể |
| Network | Latency, timeout, mất gói | Stub protocol/fault-injection trong tầng phù hợp |
| Filesystem | File cũ, permission, separator đường dẫn | Temp directory, isolation/cleanup |
| Database | Dữ liệu test khác nhau, transaction còn sót | Schema/data fixture độc lập |
| Concurrency | Race/scheduling không ổn định | Đồng bộ thử nghiệm, deterministic scheduler khi phù hợp |
| Locale/timezone | Format và ngày giờ thay đổi | Cấu hình environment và explicit timezone |
| Global state | Test chạy sau test khác tạo kết quả khác | Reset state, tránh singleton mutable |

### Test deterministic không đồng nghĩa kiểm đúng tất cả

Một test luôn pass vì đã stub mọi thứ trả kết quả đúng là **deterministic nhưng có thể vô ích**. Cần cả:

- **Repeatability:** chạy lặp lại có kết quả ổn định.
- **Validity:** phép thử thực sự đo/kiểm hành vi mà nó tuyên bố.
- **Representativeness:** giả định/môi trường có phản ánh những đặc tính quan trọng của hệ thật không.

### Đừng chỉ tăng sleep để sửa flaky

Nếu test concurrency lúc pass lúc fail vì worker chưa xử lý xong, `time.sleep(3)` có thể làm test chậm mà **không loại bỏ race**. Dùng sự kiện đồng bộ, trạng thái có điều kiện chờ, deadline rõ hoặc virtual time/scheduler phù hợp.

## 17. Fake clock: kiểm thời gian mà không ngủ thật

Những nghiệp vụ như “không cho hủy đơn sau 24 giờ” phụ thuộc thời gian. Test dùng `datetime.now()` trực tiếp có thể khó tạo chính xác thời điểm ranh giới.

### Cung cấp clock qua interface

```python
from datetime import datetime, timedelta, timezone


class FixedClock:
    def __init__(self, now: datetime):
        if now.tzinfo is None:
            raise ValueError("Require timezone-aware datetime")
        self._now = now

    def now(self) -> datetime:
        return self._now

    def advance(self, delta: timedelta) -> None:
        self._now += delta


def can_cancel(start_at: datetime, clock, window: timedelta) -> bool:
    if start_at.tzinfo is None:
        raise ValueError("start_at must be timezone-aware")
    return clock.now() <= start_at - window


start = datetime(2026, 12, 10, 9, tzinfo=timezone.utc)
clock = FixedClock(start - timedelta(hours=24))
assert can_cancel(start, clock, timedelta(hours=24))

clock.advance(timedelta(microseconds=1))
assert not can_cancel(start, clock, timedelta(hours=24))
```

Test chạy gần như tức thì nhưng kiểm được **chính xác ranh giới**, không chờ 24 giờ.

### “Fake clock” có thể che sai lầm gì?

Clock giả ở trên chỉ có một thời gian tường minh tăng theo `advance`. Nó không mô phỏng:

- OS điều chỉnh wall-clock tiến/lùi.
- Leap second hoặc cách biểu diễn thời gian khác.
- Timezone rule thay đổi hoặc local time mơ hồ.
- Chênh lệch clock giữa nhiều node.
- Sự khác biệt **wall-clock** và **monotonic clock**.

Nếu nghiệp vụ liên quan deadline phân tán, cần test thêm với **clock skew/uncertainty và message delay**; việc tất cả service dùng chung fake clock có thể quá lý tưởng.

### Wall-clock và monotonic không nên lẫn

- **Wall-clock** dùng cho timestamp lịch, thời điểm sự kiện, quy tắc “trước 09:00 UTC”.
- **Monotonic** dùng đo thời gian đã trôi qua trong cùng môi trường hỗ trợ.

Không lấy raw monotonic timestamp từ máy A gửi sang máy B rồi so trực tiếp nếu không có protocol đồng bộ. Fake clock nên làm rõ **loại thời gian** mà SUT đang tiêu thụ.

## 18. Kiểm thử nguồn ngẫu nhiên mà không kiểm implementation chi tiết

Nhiều chức năng tạo mã ngẫu nhiên, chọn mẫu hoặc backoff jitter. Cách test khác nhau tùy mục tiêu.

### Thuật toán deterministic dùng nguồn ngẫu nhiên có thể inject

```python
class SequenceRandom:
    def __init__(self, values):
        self.values = iter(values)

    def randint(self, low: int, high: int) -> int:
        value = next(self.values)
        if not low <= value <= high:
            raise ValueError("Test value out of range")
        return value


def choose_delay_ms(rng, max_delay_ms: int) -> int:
    return rng.randint(0, max_delay_ms)


assert choose_delay_ms(SequenceRandom([37]), 100) == 37
```

Test này kiểm phép tính/lời gọi **trên một giá trị nguồn ngẫu nhiên đã đặt**.

### Đừng thay cryptographic randomness bằng PRNG yếu trong production

Khi sinh session IDs, CSRF tokens, reset tokens hoặc private keys, nguồn ngẫu nhiên phải có đặc tính mật mã phù hợp. Để test logic sử dụng token, có thể inject nguồn test trong phạm vi tách biệt; nhưng cần test/kiểm tra adapter production có dùng **CSPRNG** đúng.

### Test bất biến thay vì đóng băng mọi byte

Với một hàm sinh ID ngẫu nhiên, có thể kiểm:

- Định dạng hợp lệ.
- Độ dài/miền giá trị.
- Không trùng trong một bộ mẫu ở mức kiểm tra smoke, **không chứng minh xác suất không trùng tuyệt đối**.
- Sử dụng API sinh ngẫu nhiên an toàn ở tầng adapter.

Không cần assert một ID production luôn bằng `"ABC123"`; điều đó biến randomness thành hành vi giả tạo.

## 19. Filesystem fake, temporary directory và giới hạn quyền OS

Một chương trình xuất báo cáo ra file có thể được test bằng:

1. **Fake filesystem** lưu file trong cấu trúc dữ liệu.
2. **Temporary directory thật** trên filesystem của môi trường test.
3. **Integration test** trên OS/container/config tương tự production.

Mỗi lựa chọn phát hiện lỗi khác nhau.

### Ví dụ dùng filesystem thật nhưng cô lập

```python
from pathlib import Path
from tempfile import TemporaryDirectory


def write_report(folder: Path, name: str, content: str) -> Path:
    if not name.endswith(".txt") or Path(name).name != name:
        raise ValueError("Invalid report filename")
    output = folder / name
    output.write_text(content, encoding="utf-8")
    return output


with TemporaryDirectory() as directory:
    root = Path(directory)
    path = write_report(root, "summary.txt", "Tổng kết")
    assert path.read_text(encoding="utf-8") == "Tổng kết"
```

Test này dùng **filesystem thật trong thư mục tạm**, nên kiểm được encoding/basic I/O thực, không cần fake. Nhưng nó chưa kiểm đầy đủ:

- Khác biệt Windows/Linux về path, case-sensitivity.
- Quyền trên thư mục và symlink attacks.
- Disk full/permission revoked giữa lúc ghi.
- Ghi atomic/`fsync` và durability sau crash.
- Concurrent readers/writers và file locking.

### Chú ý path traversal

Ví dụ kiểm `Path(name).name==name` là mô hình đơn giản để chặn tên chứa path segment, **không phải một bộ bảo vệ file path hoàn chỉnh** trong mọi platform/threat model. Một hệ lưu file từ input không tin cậy còn cần canonicalization, ràng buộc root, symlink handling, quyền và sandbox phù hợp.

### Fake filesystem và in-memory stream

`io.StringIO` hoặc `io.BytesIO` hữu ích để kiểm logic serialize/parse, nhưng không mô phỏng permission, flush/durability hay encoding ở ranh giới OS nếu code phụ thuộc chúng. Hãy test **phần logic thuần bằng stream**, và phần tích hợp filesystem bằng một lớp kiểm thử riêng.

## 20. Fixture, setup/teardown và cô lập trạng thái

**Test fixture** là dữ liệu, dependency và môi trường chuẩn bị cho một trường hợp kiểm thử. Fixtures giúp test ngắn hơn nhưng cũng có thể làm test **phụ thuộc ngầm**.

### Ví dụ fixture rõ

```python
def make_order(order_id="O-1", status="PENDING", amount_minor=10_000):
    return {
        "id": order_id,
        "status": status,
        "amount_minor": amount_minor,
    }


order = make_order(status="PAID")
assert order["status"] == "PAID"
```

Một factory nhỏ nêu **những field có ý nghĩa**, tránh phải tạo 50 field không liên quan trong mỗi test.

### Test isolation

Nếu test A thêm bản ghi vào fake repository global và test B dựa trên số lượng record ban đầu, kết quả sẽ phụ thuộc **thứ tự chạy**. Mỗi test nên có fixture riêng hoặc reset state theo hợp đồng. Với DB thật, có thể sử dụng transaction rollback, schema/database per test hoặc cleanup có kiểm soát.

### Một lựa chọn cần thận trọng

Rollback mỗi test rất nhanh nhưng không kiểm được **commit thật**, trigger sau commit hoặc message được phát sau commit. Do đó vẫn cần một số integration tests **cho transaction hoàn tất thật**, với dữ liệu được tạo và dọn trong phạm vi test.

### Shared fake tạo ra phụ thuộc ẩn

```text
Test A -> FakeRepository thêm user:42
Test B -> FakeRepository giả định user:42 tồn tại
```

Test B có thể pass khi chạy cả suite nhưng fail khi chạy một mình. Một phép kiểm tra tốt: chạy test **độc lập, đảo thứ tự, chạy song song khi được hỗ trợ** và xem có rò rỉ state không.

### Cleanup không được hủy dữ liệu ngoài phạm vi

Fixtures tạo email, file, queue hay DB test phải có **namespace/ID riêng** và quy tắc cleanup không thể xóa nhầm dữ liệu thật. Không để test có đường kết nối tới tài nguyên production chỉ vì một biến môi trường mặc định.

## 21. Fake database không chứng minh tính đúng transaction

Giả sử một hệ thống chuyển 100 đơn vị tiền từ tài khoản A sang B. Một fake repository có thể giảm `balance_A` rồi tăng `balance_B` bằng hai phép gán trong một dictionary. Unit test kiểm tổng tiền vẫn đúng trong chạy tuần tự.

Nhưng cơ sở dữ liệu thật còn có:

- Transaction atomicity và rollback.
- Isolation và truy cập cạnh tranh.
- Unique/foreign-key constraints.
- Locking, deadlock và retry transaction.
- Durability và crash recovery.
- Replication/consistency theo cấu hình.

### Ví dụ race mất cập nhật

Số dư tồn kho `stock=1`, hai request đồng thời:

```mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Database
    participant B as Request B
    A->>DB: SELECT stock => 1
    B->>DB: SELECT stock => 1
    A->>DB: UPDATE stock = 0
    B->>DB: UPDATE stock = 0
    Note over A,B: Hai request đều có thể báo đã bán 1 sản phẩm
```

Một fake chạy tuần tự không tái tạo interleaving này. Test logic `if stock > 0` đúng **không chứng minh** hệ thống không bán quá số lượng.

### Bảo vệ bất biến ở điểm commit

Ví dụ một dạng conditional update:

```sql
UPDATE inventory
SET available = available - 1
WHERE sku = :sku
  AND available >= 1;
```

Ứng dụng phải kiểm **affected row count** và transaction boundary đúng. Nếu update thành công ở một DB còn order record được ghi ở hệ khác, vẫn cần giao thức phối hợp/đối soát riêng.

### Các test cần có với DB thật

| Test | Vì sao fake khó thay thế |
| --- | --- |
| Unique key tranh chấp | Ràng buộc DB và hành vi transaction thực |
| Rollback khi một lệnh giữa chuỗi lỗi | Isolation/atomicity |
| Foreign key constraint | Fake có thể không implement |
| Deadlock và retry | Phụ thuộc engine/isolation/workload |
| Migration schema | SQL dialect, dữ liệu cũ và index |
| Concurrency giữ tồn kho | Lock/conditional update/commit behavior |
| Phân quyền theo row | DB role và RLS/session context |

Test fake vẫn rất hữu ích cho **logic nghiệp vụ**. Giải pháp không phải bỏ fake, mà là **không gán cho nó bảo đảm của một DB thật**.

## 22. In-memory SQLite không đồng nhất PostgreSQL, MySQL hay storage production

Một test dùng SQLite in-memory có thể chạy SQL thật nên mạnh hơn dictionary fake ở một số khía cạnh. Nhưng **không được suy rằng nó mô phỏng chính xác engine production**.

Các điểm có thể khác:

- Kiểu dữ liệu và ép kiểu ngầm.
- Collation, so sánh chuỗi và Unicode.
- Transaction isolation và locking.
- Cú pháp SQL, JSON operators, generated columns.
- Trigger, stored procedure, index behavior.
- Unique constraints với `NULL` và các semantics engine-specific.
- Pagination và query planner ở dữ liệu lớn.
- Concurrent connections, connection pool và timeout.

### Ví dụ logic phụ thuộc collation

Một tìm kiếm username có thể phân biệt `"Alice"` với `"alice"` ở một cấu hình nhưng không ở cấu hình khác. Nếu yêu cầu nói “username không phân biệt hoa/thường”, phải kiểm trên **DB collation/schema thực** hoặc chuẩn hóa rõ, thay vì tin một fake dictionary dùng key string mặc định.

### Dữ liệu nhỏ che lỗi hiệu năng

Một fake/in-memory DB với 10 dòng không phát hiện được query thiếu index gây quét 50 triệu hàng ở production. Integration/performance tests cần **kích thước và phân phối dữ liệu có ý nghĩa** để đánh giá SLO.

### Tách mục tiêu test

- **Unit:** tính đúng chính sách và transformation.
- **DB integration:** truy vấn và transaction trên engine thật.
- **Migration:** chuyển đổi schema/dữ liệu theo phiên bản.
- **Performance:** workload, dataset, concurrency và môi trường đo.

Mỗi tầng kiểm các tính chất khác nhau, không phải chỉ lặp lại cùng một assert.

## 23. HTTP stub và wire-level integration

Một HTTP stub server cho phép SUT gửi request thật qua network stack cục bộ nhưng nhận response dựng sẵn. Nó có ích hơn method stub khi cần kiểm:

- URL/path/query parameters.
- Headers và content type.
- JSON serialization/deserialization.
- HTTP status codes.
- Timeout và một số tình huống connection error.

### Ví dụ hợp đồng JSON

Client mong:

```http
GET /v1/customers/C-7
Accept: application/json
```

Server trả:

```json
{
  "customer_id": "C-7",
  "status": "active",
  "contact": {
    "email": "user@example.invalid"
  }
}
```

Một method stub chỉ trả dictionary có thể không bắt được lỗi dùng sai HTTP verb, sai header hoặc parser sai charset. HTTP stub server có thể phát hiện một số lỗi **trên dây**.

### Nhưng vẫn chưa phải provider thật

Stub server có thể không có:

- Hành vi token hết hạn và refresh.
- Rate-limit/throttling đúng.
- Chính sách idempotency và commit.
- Redirect, TLS certificate, DNS, proxy.
- Network topology và latency tương quan.
- Version rollout, backward compatibility trên môi trường live.

### Không tự viết response mà thiếu nguồn

Nếu đội tự đặt JSON response của provider theo suy đoán, client và stub cùng giả định sai. Nên dùng schema/hợp đồng chính thức được phiên bản hóa, ví dụ từ OpenAPI hoặc mẫu response đã được xác nhận, rồi có kiểm thử **provider verification**.

### Một nguyên tắc phân tầng

Stub HTTP kiểm **consumer serialization/error paths** rất tốt. Staging/sandbox provider kiểm **tương tác với hợp đồng bên ngoài** ở mức tốt hơn. End-to-end production-like test kiểm **hành vi xuyên dịch vụ**, nhưng vẫn không mô phỏng mọi sự cố production.

## 24. Contract testing: chống lệch giữa consumer và provider

**Contract test** kiểm rằng hai bên của một ranh giới giao tiếp cùng tuân thủ các kỳ vọng đã thống nhất về cấu trúc và semantics.

### Hai hướng tiếp cận thường gặp

1. **Schema/provider contract:** provider công bố OpenAPI/JSON Schema/AsyncAPI hay hợp đồng tương tự; client và provider được kiểm tương thích với schema và ví dụ.
2. **Consumer-driven contract:** consumer ghi các tương tác mà nó cần; provider được kiểm chứng rằng nó đáp ứng những kỳ vọng đã được phê duyệt.

### Ví dụ hợp đồng đặt lịch

```yaml
operation: GetAppointment
request:
  method: GET
  path_template: /v1/appointments/{appointment_id}
response_success:
  status: 200
  content_type: application/json
  required_fields:
    appointment_id: string
    status: enum[CONFIRMED, CANCELLED, COMPLETED]
    start_at: string # RFC3339-style timestamp per agreed contract
errors:
  not_found: 404
  unauthorized: 401
  forbidden: 403
```

Đây là **schema minh họa**, không phải một file OpenAPI hợp lệ. Test production cần một định dạng/validator cụ thể và quy tắc rõ hơn về nullable fields, timezone, error body, pagination, token và state transitions.

### Hợp đồng gồm hành vi, không chỉ hình dạng JSON

Hai API có thể trả cùng schema nhưng khác semantics:

- Provider A trả HTTP 200 sau **commit**.
- Provider B trả HTTP 200 sau khi **xếp queue**.

Consumer giả định response đồng nghĩa thanh toán đã hoàn tất sẽ gặp lỗi dù JSON trùng khớp. Vì vậy cần **semantic contract**, ví dụ idempotency, ordering, retry, timeout, rate limiting, consistency và trạng thái nghiệp vụ.

### Contract test không thay resilience test

Provider có thể thỏa schema mà vẫn ngắt kết nối giữa request. Hệ thống cần kiểm fault cases riêng. Ngược lại, một simulation trả 503 đúng lúc không chứng minh provider sẽ thực sự trả 503 trong hoàn cảnh đó hoặc support `Retry-After`.

### Quản lý phiên bản

Khi provider thay endpoint, cần kiểm:

- Consumer nào còn dùng field cũ.
- Field mới optional hay required.
- Enum có thêm giá trị mà consumer cũ chưa xử lý không.
- Error code/semantics có đổi không.
- Một khoảng chạy song song phiên bản có cần thiết không.

Vì vậy contract suite nên chạy trong CI của **cả hai bên** ở phạm vi phù hợp, không chỉ test với stub đứng yên hàng năm.

## 25. Asynchronous code và AsyncMock

Trong chương trình bất đồng bộ, method là coroutine và cần `await`. Dùng một mock đồng bộ sai cách có thể làm test khác đáng kể runtime thực.

### Ví dụ Python

```python
import asyncio
from unittest.mock import AsyncMock


async def get_username(api, user_id: str) -> str:
    profile = await api.fetch_profile(user_id)
    return profile["username"]


async def test_async():
    api = AsyncMock()
    api.fetch_profile.return_value = {"username": "lan"}

    username = await get_username(api, "u-42")

    assert username == "lan"
    api.fetch_profile.assert_awaited_once_with("u-42")


asyncio.run(test_async())
```

### Gọi coroutine chưa chắc đã thực thi nó

Một hàm async có thể được **gọi để tạo coroutine object** nhưng không `await`, và side effect mong muốn không xảy ra. Vì vậy một test cần kiểm **awaited**, không chỉ `called`, khi đó là contract.

### Những thứ AsyncMock chưa mô phỏng

- Scheduler thực và race giữa tasks.
- Cancellation khi timeout.
- Backpressure và bounded queue.
- Deadlock hoặc starvation khi nhiều task cùng chờ.
- Lỗi ở connection pool, event loop và I/O.
- Side effect hoàn tất sau khi client timeout.

### Kiểm cancellation theo hợp đồng

Nếu SUT nhận `asyncio.CancelledError`, test phải xác định cleanup và trạng thái còn lại theo contract. Không mặc định cancellation sẽ **rollback mọi tác động bên ngoài**; một HTTP request đã gửi có thể đã được server thực hiện.

## 26. Mạng giả lập: timeout, packet loss và câu trả lời không rõ

Một stub trả lỗi `TimeoutError` giúp thử nhánh xử lý timeout. Nhưng trong hệ phân tán, timeout thường chỉ có nghĩa là **caller chưa nhận kết quả trước deadline**.

### Ba kịch bản không phân biệt được từ phía client

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    Note over C,S: Trường hợp 1: Request không tới server
    C-xS: Request bị mất
    Note left of C: Timeout
    Note over C,S: Trường hợp 2: Server nhận nhưng thất bại trước commit
    C->>S: Request
    Note right of S: Reject/rollback, response mất
    Note left of C: Timeout
    Note over C,S: Trường hợp 3: Server đã commit, response mất
    C->>S: Request
    Note right of S: COMMIT thành công
    S--xC: Response bị mất
    Note left of C: Timeout
```

Một test stub kiểu:

```python
class PaymentTimeoutStub:
    def charge(self, order_id: str, amount_minor: int):
        raise TimeoutError("no response")
```

**không xác định** được server thật đã charge hay chưa. Nếu code bắt timeout rồi phát **charge lần hai với key mới**, khách hàng có thể bị trừ tiền hai lần.

### Thử hành vi đúng khi không biết kết quả

Một requirement hợp lý có thể là:

> Khi charge timeout hoặc connection bị ngắt sau khi request đã gửi, ứng dụng phải giữ trạng thái kết quả **UNKNOWN/RECONCILING** và tái sử dụng idempotency key để tra/đối soát thay vì mặc định giao dịch thất bại.

Test stub có thể kiểm state transition **PENDING→RECONCILING**. Một integration test với provider sandbox/contract cần kiểm thêm semantics **idempotency, retry và lookup**.

### Các trường hợp cần fault injection

- Connect timeout trước khi gửi bytes.
- Read timeout khi server đang xử lý.
- Response body bị cắt hoặc không hợp schema.
- HTTP 429/503 và backoff.
- DNS/TLS/connection reset theo phạm vi test.
- Server trả thành công nhưng message downstream đến muộn.
- Retry xảy ra cùng lúc với request gốc.

Không nên làm các fault injection này trên tài nguyên không được cấp phép hoặc môi trường production ngoài kế hoạch kiểm thử được duyệt.

## 27. Fake message queue có thể che duplicate và out-of-order delivery

Một fake queue đơn giản:

```python
from collections import deque


class FakeQueue:
    def __init__(self):
        self.pending = deque()

    def publish(self, event):
        self.pending.append(event)

    def consume_one(self):
        return self.pending.popleft() if self.pending else None
```

Mô hình này FIFO và không tự lặp lại event; rất tiện để test handler trong bộ nhớ. Nhưng broker thực có thể có:

- At-least-once delivery và **duplicate**.
- Consumer crash sau xử lý nhưng trước ACK.
- Rebalance/partition và thứ tự giới hạn theo partition.
- Retention, dead-letter queue và retry policy.
- Backpressure và delayed processing.
- Transaction boundaries giữa DB và message broker.

### Một test fake xanh vẫn có thể che lỗi

```python
def apply_payment_event(balance_by_order, event):
    balance_by_order[event["order_id"]] += event["amount_minor"]


balances = {"O-7": 0}
event = {"event_id": "E-1", "order_id": "O-7", "amount_minor": 1000}
apply_payment_event(balances, event)
assert balances["O-7"] == 1000
```

Nếu broker gửi lại `E-1`, phép cộng thực hiện **hai lần**. Để phát hiện, test cần chủ động lặp event và xác định expected behavior theo nghiệp vụ.

### Dedup theo transaction/identity phù hợp

Một giải pháp có thể lưu **event ID đã xử lý cùng thay đổi dữ liệu trong transaction**, rồi bỏ qua ID lặp. Nhưng phạm vi ID, retention, side effects ngoài DB và exactly-once semantics vẫn phải được đặc tả.

### Out-of-order version

```text
Event v8: account.status = SUSPENDED
Event v7: account.status = ACTIVE
```

Nếu consumer áp state snapshot v7 sau v8, state có thể quay lui. Fake queue luôn FIFO sẽ không thử tình huống này khi dữ liệu đi qua nhiều partition, retry hoặc các đường xử lý song song.

### Kết hợp hai tầng

1. **Unit/handler:** dùng fake queue và dữ liệu duplicate/out-of-order được inject.
2. **Broker integration:** chạy consumer thật với broker test có cấu hình, partition/ACK/retry phù hợp để xác minh contract.

## 28. Test đồng thời: interleaving mới là điều nguy hiểm

Trong lập trình đồng thời, một kết quả có thể phụ thuộc **thứ tự thực thi những bước nhỏ**. Chạy test hai lần liên tiếp và thấy xanh không chứng minh mọi interleaving đều đúng.

### Ví dụ hai worker rút tồn kho

```text
available = 1

Worker A: read available => 1
Worker B: read available => 1
Worker A: approve order A
Worker B: approve order B
Worker A: update available => 0
Worker B: update available => 0

Đã xác nhận 2 order trong khi tồn kho chỉ 1.
```

Một fake repository chạy trong single-threaded event loop theo thứ tự không tranh chấp có thể luôn pass. Cần kiểm **bất biến**:

\[
\forall s:\ \mathrm{confirmed}(s)\le\mathrm{capacity}(s).
\]

### Deterministic interleaving

Test có thể dùng barrier/controlled scheduler để buộc hai tác vụ **cùng đọc** trước khi một tác vụ ghi, sau đó quan sát kết quả. Cách này giúp tái hiện race thay vì hy vọng hệ điều hành tự tạo đúng lịch thực thi.

### Property-based và stress test

- **Property tests:** sinh nhiều trạng thái/số lượng thao tác, assert invariants.
- **Stress tests:** tăng concurrency và chạy nhiều lần để tìm race.
- **Schedule exploration/model checking:** trong phạm vi mô hình nhỏ, duyệt những thứ tự xảy ra có thể, tìm phản ví dụ.

Không phương pháp nào tự chứng minh hệ phân tán vô hạn trạng thái hoàn toàn đúng chỉ sau vài vòng chạy. Cần nối test với **failure model và bất biến được định nghĩa**.

### Không thay locking bằng mock expectation

Một test assert `lock.acquire()` được gọi không chứng minh **lock thực sự bảo vệ critical section dưới concurrency**. Cần test tại nơi sở hữu dữ liệu/transaction và kiểm postconditions.

## 29. Mô phỏng lỗi có kiểm soát (*fault injection*)

**Fault injection** tạo tình huống bất lợi có chủ đích để kiểm tra hệ thống xử lý. Đây là một phần quan trọng khi muốn vượt giới hạn của stub “luôn trả thành công”.

### Các tầng có thể inject

| Tầng | Lỗi minh họa | Yêu cầu liên quan |
| --- | --- | --- |
| Hàm thuần | Input null, số âm, số rất lớn | Validation và invariant |
| Adapter HTTP | 429, 500, timeout, malformed JSON | Retry/fallback/error mapping |
| Database | Transaction rollback, connection lost, deadlock | Atomicity và recovery |
| Broker | Message lặp, delay, out-of-order | Idempotency/ordering |
| Filesystem | Permission denied, disk full | Không báo lưu thành công giả |
| Time | Clock jump, token hết hạn, DST boundary | Deadline/session |
| Runtime | Process pause/crash/restart | Lease/state persistence |
| Network | Partition, latency, asymmetric loss | Availability/consistency |

### Test case chỉ có ý nghĩa khi có oracle

“Kill database trong lúc xử lý” là hành động inject, **chưa phải test case đầy đủ**. Cần xác định:

- Khi nào inject?
- SUT đang ở trạng thái nào?
- Kết quả được phép: retry, fail, unknown, rollback?
- Dữ liệu đã commit được bảo vệ ra sao?
- Có mất hoặc lặp side effect không?
- Recovery diễn ra trong thời gian bao lâu?

### Blast radius và môi trường

Fault injection có thể gây mất dữ liệu test hoặc khiến dependency dùng chung không sẵn sàng. Chạy trong môi trường **được cấp phép, cô lập và có phương án cleanup/restore**. Với production chaos engineering, cần quy trình phê duyệt và giới hạn blast radius riêng.

## 30. Mức độ “giống thật” không chỉ là một con số

Không thể đánh giá môi trường giả lập chỉ bằng câu “giống production 90%”. Nó có thể giống ở một khía cạnh và khác rất nhiều ở khía cạnh khác.

### Ma trận fidelity

| Chiều giống thật | Fake đơn giản | Test environment nâng cao |
| --- | --- | --- |
| Interface/method signature | Có thể giống | Contract/version verified |
| Data shape/types | Dữ liệu dựng sẵn | Bộ dữ liệu theo schema và biên |
| Business semantics | Có thể thiếu | Có test với provider/engine thật |
| Timing/latency | Thường 0 | Có phân phối độ trễ/fault injection |
| Concurrency/isolation | Thường tuần tự | DB/broker/worker thật và race tests |
| Security/auth | Có thể bypass | Token/role/policy đúng cấu hình test |
| Durability/restart | In-memory | Có restart/crash/restore |
| Capacity/performance | Dữ liệu nhỏ | Dataset/workload có ý nghĩa |
| Failure modes | Một vài lỗi được inject | Mở rộng theo failure model |

Một môi trường test có DB production-like nhưng data rất nhỏ **chưa đáng tin về hiệu năng**. Một HTTP mock có JSON đúng nhưng không mô phỏng quota/latency **chưa đáng tin về resilience**.

### Định nghĩa giới hạn trong tài liệu test

Ví dụ:

> “Unit suite sử dụng fake repository, fixed clock và fake notification sender. Nó kiểm logic tính tiền, state transitions và quyết định gửi sự kiện; không kiểm SQL transaction, provider payment semantics, network failures hoặc thời gian gửi email thật. Những thuộc tính ấy được kiểm ở DB integration/contract/E2E suites tương ứng.”

Một tuyên bố minh bạch như vậy giúp người đọc hiểu **test xanh thực sự chứng minh điều gì**.

## 31. Unit, component, integration, contract và end-to-end test

Không có một loại test nào bao phủ toàn bộ rủi ro. Một chiến lược thực tế thường kết hợp nhiều mức kiểm thử với **mục tiêu và giả định riêng**.

| Loại | Boundary điển hình | Giá trị chính | Giới hạn |
| --- | --- | --- | --- |
| **Unit** | Hàm/class/domain logic, dependency double | Nhanh, định vị lỗi, nhiều trường hợp biên | Không chứng minh tích hợp thật |
| **Component/service** | Một service/API, có thể với DB test | Kiểm wiring, handler, serialization, policy | Chưa có hệ ngoài thật |
| **Integration** | Hai hoặc nhiều thành phần thật | Kiểm protocol, SQL, transaction, config | Chi phí và độ ổn định cao hơn |
| **Contract** | Giao diện consumer–provider | Phát hiện lệch schema/semantics đã mô tả | Không bảo đảm mọi tình huống runtime |
| **End-to-end** | Luồng xuyên giao diện tới backend/phụ thuộc | Kiểm khả năng hoạt động của hành trình người dùng | Chậm, khó cô lập lỗi, ít bao phủ tổ hợp |
| **Performance/resilience** | Workload/failure model xác định | Kiểm SLO, recovery, tail latency | Phụ thuộc môi trường, dữ liệu và tải |

### Test pyramid là heuristic, không phải luật đếm test

Ý tưởng thường gặp: nhiều unit tests nhanh ở đáy, số lượng integration vừa phải, E2E ít hơn vì chậm/dễ giòn. Tỷ lệ lý tưởng **phụ thuộc kiến trúc và rủi ro**.

Một ứng dụng chỉ là phép tính toán thuần có thể cần rất nhiều unit/property tests. Một ứng dụng có business logic nhỏ nhưng phụ thuộc SQL, queue và giao thức bên ngoài cần đầu tư **integration/contract tests** tương xứng.

### Sơ đồ bổ sung bằng chứng

```mermaid
flowchart TD
    U["Unit tests với stub/fake/spy"] --> Q["Logic và phản ứng ở boundary"]
    I["Integration DB/API/broker thật"] --> R["Protocol, transaction, cấu hình"]
    C["Contract tests"] --> S["Consumer/provider agreement"]
    E["E2E tests"] --> T["Hành trình người dùng xuyên stack"]
    F["Fault/performance tests"] --> V["SLO và resilience dưới điều kiện đo"]
    Q --> A["Đánh giá mức tin cậy theo yêu cầu"]
    R --> A
    S --> A
    T --> A
    V --> A
```

Điều cần tìm là **đường dẫn từ yêu cầu → một hoặc nhiều bằng chứng kiểm thử**, không phải “đạt 100% số lượng test”.

## 32. Quyết định ở đâu dùng double, ở đâu dùng thực

Xét một dịch vụ `OrderService` có:

- Logic tính giá và giảm giá.
- Repository ghi đơn.
- Cổng thanh toán.
- Email sender.
- Clock cấp thời hạn.

Một cấu hình hợp lý cho các lớp kiểm thử:

| Thành phần | Unit tests | Integration/contract | E2E |
| --- | --- | --- | --- |
| Pricing rules | Implementation thật | Một vài end-to-end assertions nếu cần | Số tiền thực hiển thị đúng |
| Clock | Fixed/fake clock | Test timezone/time abstraction | Deadline thật trong scenario |
| Repository | Fake hoặc spy | DB engine thật, transaction, migration | Ghi đơn xuyên API |
| Payment port | Stub lỗi/thành công | Provider sandbox/contract, idempotency | Quy trình thanh toán an toàn |
| Email port | Recording spy | Email test sink/provider test account | Chỉ kiểm hành trình thông báo quan trọng |
| HTTP/API | Trực tiếp handler/service | Route/auth/serialization thật | Client-to-API flow |

### Không phải mọi unit test đều cần mock

Nếu `OrderService` tạo object domain không có side effect, dùng object thật thường đơn giản hơn. Tạo mock cho `Money`, `Price` hoặc `OrderLine` có thể biến code thành chuỗi các kỳ vọng không kiểm toán học thật.

### Không phải mọi integration test cần môi trường khổng lồ

Thử SQL transaction với database container cô lập có thể nhanh và đáng tin hơn việc giả lập toàn bộ DB semantics bằng hàng nghìn dòng fake. Nhưng không cần khởi động UI/browser cho một kiểm thử foreign key.

### “Test real” phải an toàn

Kết nối thật không có nghĩa kết nối tới **production**. Dùng tài khoản/khóa test, dữ liệu giả hoặc ẩn danh hợp lệ, giới hạn side effect, quota và chi phí. Không để test thanh toán vô tình chuyển tiền thật.

## 33. Gỡ lỗi test thất bại: phân biệt lỗi SUT, double và môi trường

Một test thất bại có thể do nhiều nguyên nhân:

1. SUT vi phạm yêu cầu.
2. Test expectation sai hoặc đã lỗi thời.
3. Stub/fake không còn phản ánh hợp đồng.
4. Môi trường test cấu hình sai.
5. Race/nondeterminism hoặc state từ test khác.
6. Phụ thuộc thật thay đổi schema hoặc hành vi.

### Quy trình chẩn đoán

```mermaid
flowchart TD
    A["Test fail"] --> B["Tái hiện độc lập và thu bằng chứng"]
    B --> C{"Failure deterministic?"}
    C -- "Không" --> D["Điều tra thời gian, state, concurrency, network"]
    C -- "Có" --> E["So actual vs expected & requirement"]
    D --> E
    E --> F{"Mismatch tại boundary nào?"}
    F --> G["SUT logic"]
    F --> H["Double/test expectation"]
    F --> I["Adapter/environment/contract"]
    G --> J["Sửa đúng nguồn; viết regression test"]
    H --> J
    I --> J
```

### Ghi thông tin hữu ích khi test fail

Thay vì:

```text
AssertionError: Expected true, got false
```

hãy cung cấp:

```text
Scenario: cancel booking after deadline
now: 2026-12-01T12:00:00Z
start_at: 2026-12-02T09:00:00Z
policy_window: 24h
expected: DENY
actual: ALLOW
resource_status: CONFIRMED
```

Với dữ liệu nhạy cảm, không in token/cookie/PII nguyên văn vào thông báo lỗi CI. Sử dụng ID tham chiếu và redaction phù hợp.

### Khi mock expectation đỏ sau refactor

Hỏi:

- Có thay đổi **hành vi quan sát** không?
- Call order/number có phải một phần contract?
- Có thể chuyển assertion sang **state/output** để test bền hơn không?

Đừng sửa SUT cho khớp một expectation không cần thiết chỉ để làm test xanh; cũng đừng xóa expectation bảo vệ nghiệp vụ quan trọng.

## 34. Flaky tests và sự ổn định của test suite

**Flaky test** lúc pass lúc fail dù không có thay đổi code đáng kể; có thể do concurrency, thời gian, tài nguyên, environment hoặc dữ liệu bên ngoài.

### Những mùi thường gặp

- Test chỉ pass khi chạy toàn suite hoặc chỉ pass khi chạy một mình.
- Test dùng `sleep(1)` để “đợi event xong”.
- Kiểm chính xác timestamp hiện tại với tolerance rất nhỏ mà không kiểm soát clock.
- Gọi API thật không có sandbox hoặc rate-limit.
- Chia sẻ DB/queue/files mà không namespace theo test.
- Test order được chạy ngẫu nhiên rồi lỗi chỉ ở một thứ tự.

### Không chữa flaky bằng cách retry vô điều kiện

CI tự retry có thể giảm báo động giả nhưng cũng **che race hoặc bug production**. Có thể dùng retry như tín hiệu tạm thời để thu bằng chứng, song phải theo dõi flaky rate và ưu tiên sửa nguyên nhân.

### Thiết kế chờ điều kiện

Với hệ bất đồng bộ, thay `sleep` tùy ý bằng:

```text
deadline = now_monotonic + 5s
poll trạng thái đến khi:
    - đạt điều kiện thành công; hoặc
    - deadline hết hạn; hoặc
    - nhận lỗi xác định.
```

Poll phải có interval, timeout và cleanup hợp lý. Nếu fake clock/virtual scheduler được dùng, test có thể chủ động advance để kiểm timeout mà không chờ thật.

### Có thể cần giữ vài test môi trường thật

Không nên biến toàn bộ suite thành unit tests với time/network double chỉ để tránh flaky. Những lỗi integration cần được phát hiện, do đó phải **cô lập môi trường, kiểm soát dữ liệu và quan sát tốt hơn**, không bỏ hẳn tích hợp.

## 35. Coverage, mutation testing và câu hỏi “test có thật sự bắt lỗi?”

**Code coverage** đo phần mã được thực thi trong một tập test, ví dụ line/branch coverage. Nó là một tín hiệu nhưng không chứng minh test có assertion đúng.

### 100% coverage vẫn có thể không bảo vệ nghiệp vụ

Ví dụ:

```python
def apply_discount(price_minor: int, discount_percent: int) -> int:
    return price_minor - price_minor * discount_percent // 100


def test_discount_weak():
    apply_discount(10_000, 20)  # Dòng chạy, nhưng không assert gì.
```

Một test có thể chạy toàn bộ function nhưng không kiểm expected result. Tốt hơn:

```python
def test_discount_observable():
    assert apply_discount(10_000, 20) == 8_000
    assert apply_discount(0, 20) == 0
```

Đương nhiên cần input validation/rule về discount range theo đặc tả thực.

### Mutation testing

**Mutation testing** tạo những thay đổi nhỏ có hệ thống lên mã (ví dụ đổi `>` thành `>=`, bỏ điều kiện) rồi chạy test để xem suite có phát hiện thay đổi sai hay không.

Ví dụ nếu thay:

```text
if amount > 0:
```

thành:

```text
if amount >= 0:
```

mà test vẫn pass, có thể còn thiếu boundary case `amount=0`.

### Mutation score có giới hạn

Một mutation có thể **tương đương về semantics** trong phạm vi chương trình, hoặc tool không tạo mutation có ý nghĩa. Mutation score cao không chứng minh không còn bug, và rất dễ bị đánh lừa nếu mock đã làm mất logic thật của SUT.

### Hỏi về chất lượng assertion

- Assertion có kiểm một **hậu quả đúng/sai theo requirement** không?
- Nếu SUT thực hiện sai, test có thất bại không?
- Nếu refactor nhưng giữ contract, test có nên tiếp tục pass không?
- Nếu double có hành vi sai so với thật, test nào sẽ phát hiện?

Đây là những câu hỏi quan trọng hơn việc chỉ đếm “đã có bao nhiêu test”.

## 36. Mock và bảo mật: xác thực giả có thể che lỗi phân quyền

Trong kiểm thử API, người lập trình đôi khi mock middleware authentication để mọi request đều có `current_user`. Điều đó giúp tập trung vào logic bên trong, nhưng nếu chỉ có test như vậy, ta có thể **bỏ sót lỗi ranh giới bảo mật**.

### Một tình huống nguy hiểm

```python
# Mã minh họa: endpoint chưa đầy đủ.
def get_document(document_id, repo, current_user):
    return repo.find(document_id)


class FakeRepo:
    def find(self, document_id):
        return {"id": document_id, "tenant_id": "tenant-B", "secret": "x"}


assert get_document("DOC-7", FakeRepo(), {"id": "u42"})["id"] == "DOC-7"
```

Test xanh vì mock principal có mặt và repository trả document. Nhưng SUT **không hề kiểm owner/tenant/permission**, nên user A có thể xem dữ liệu tenant B. Cấp một user giả hợp lệ không kiểm được authorization.

### Các tầng test cần bổ sung

| Tầng | Trường hợp |
| --- | --- |
| Policy unit | Allow/Deny theo principal, action, resource, tenant |
| API integration | Request không token, token sai audience, thiếu permission |
| DB integration | Tenant filter/RLS và DB context thật |
| End-to-end | User A không thể xem dữ liệu B qua UI, API, export |
| Audit | Từ chối và thao tác nhạy cảm được ghi đúng mà không lộ secret |

### Test double có thể tạo đường “bypass”

Một fake IdP trả `is_admin=True` cho mọi user để tiện test có thể làm mất những tình huống quan trọng. Thay vào đó xây **security fixtures có danh tính/roles/tenants rõ**, tạo cả user được phép và bị từ chối, và kiểm parser/token validation thật ở một tầng thích hợp.

### “Mock authorization” khác “kiểm authorization”

Nếu test viết:

```python
authz = Mock()
authz.is_allowed.return_value = True
```

thì chỉ đang kiểm **SUT phản ứng khi được cho phép**. Nó không chứng minh `is_allowed` tính đúng. Cần test riêng cho policy engine và cách PEP thực thi quyết định.

### Test secret handling

Không chỉ kiểm response thành công. Cần bảo đảm log/trace/error không chứa mật khẩu, session cookie, refresh token hoặc thông tin nhạy cảm vượt mục đích. Việc mock logger để assert `logger.info` được gọi không thay được kiểm rằng **log thật đã redact dữ liệu đầu vào**.

## 37. Performance và giới hạn của phụ thuộc trả lời tức thì

Một mock thường trả response gần như tức thời. Nó có thể giúp test logic rất nhanh nhưng không mô phỏng **queueing, network round trips, connection pool, cache miss, DB scan hoặc giới hạn tài nguyên**.

### Ví dụ số học

Một request thật phải:

1. Gọi inventory API 80 ms.
2. Gọi payment API 150 ms.
3. Lưu DB 40 ms.

Nếu ba chặng chạy tuần tự và bỏ qua overhead, latency xấp xỉ:

\[
T_{\mathrm{serial}}\approx80+150+40=270\ \mathrm{ms}.
\]

Trong unit test với cả ba mocks trả tức thì, request có thể dưới 1 ms, nhưng **số đo ấy không chứng minh** mục tiêu p95 dưới 100 ms trong môi trường thật.

### Fan-out và tail latency

Nếu một request cần 20 shard song song, thời gian hoàn tất thường phụ thuộc shard chậm nhất:

\[
T_{\mathrm{fanout}}\approx\max(T_1,\ldots,T_{20})+T_{\mathrm{merge}}.
\]

Một fake trả tất cả shard sau chính xác 10 ms không thể phản ánh phân phối tail latency, correlation do resource chung, timeout và retry.

### Thử tải trên engine và dataset phù hợp

Để kiểm yêu cầu như:

> “Ở 1.000 request/s, p95 API dưới 200 ms, error rate dưới 0,1%.”

phải xác định **workload, dataset, caching, hardware/config, test duration và điểm đo**. Benchmark một method với fake database 10 dòng không đủ.

### Simulated latency vẫn chưa giống thật hoàn toàn

Thêm `sleep(100ms)` vào stub tạo một delay đều, nhưng mạng thật có **phân phối độ trễ, mối tương quan, đứt kết nối, retry và queueing**. Có thể mô phỏng phân phối theo dữ liệu đo, nhưng mọi simulation vẫn cần nêu assumptions và kiểm nghiệm với số liệu thật.

### Test hiệu năng không nên cấp quyền làm hại môi trường thật

Load test có thể tạo chi phí và rủi ro availability; dùng hệ được cấp phép, tải được kiểm soát và có rollback/stop conditions. Tránh sử dụng production bên ngoài phạm vi phê duyệt.

## 38. Một test suite có thể bỏ sót cả một nhóm lỗi

Nếu mỗi test chỉ yêu cầu `status=SUCCESS`, ta có thể bỏ qua:

- Tính đúng dữ liệu sau khi thành công.
- Không có side effect khi bị từ chối.
- Không xảy ra duplicate khi retry.
- Phân quyền từng object.
- Độ bền sau crash/restart.
- Kết quả khi input và dữ liệu biên.
- Lỗi khi dependency đổi schema.
- Giới hạn thời gian và tài nguyên.

### Ma trận điều kiện cần xem xét

| Khía cạnh | Happy path | Negative/boundary | Race/failure |
| --- | --- | --- | --- |
| Validation | Input hợp lệ | Thiếu/null/sai kiểu | Input thay đổi cạnh tranh |
| Authorization | User có quyền | User khác tenant/không quyền | Role thu hồi khi thao tác |
| DB | Commit success | Unique/foreign-key fail | Deadlock, crash trước/sau commit |
| Network | HTTP 200 | 400/401/403/429/500 | Timeout, reset, response lost |
| Broker | Một event | Invalid/duplicate | Out-of-order/rebalance |
| Clock | Trong thời hạn | Đúng ranh giới | Clock skew/jump/restart |
| UI | Tác vụ hoàn tất | Validation errors | Mất mạng, reload, thao tác lặp |

Không cần nhân mọi tổ hợp của ma trận thành hàng triệu test. Cần **risk-based selection**, kỹ thuật partition/equivalence class, boundary value, pairwise khi phù hợp, và một số test kết hợp rủi ro cao.

### Dùng bất biến làm trọng tâm

Ví dụ với đơn hàng:

\[
\mathrm{confirmedOrders}(sku)\le\mathrm{availableInventory}(sku)
\]

trong mô hình bán hàng không overbooking theo đơn vị được cấp, hoặc:

\[
\mathrm{chargeCount}(idempotencyKey)\le1
\]

theo định nghĩa một ý định giao dịch nếu hệ thanh toán cam kết semantics ấy.

Những bất biến giúp test phản ánh **điều không được sai**, thay vì chỉ xác minh chuỗi lời gọi.

## 39. Thiết kế test có khả năng phát hiện sai lệch giữa double và thực

Một chiến lược có thể theo chu trình:

1. **Định nghĩa hợp đồng:** interface, data types, errors, timing/ordering và các invariant cần quan sát.
2. **Dùng double cho phép thử logic:** tạo các scenario có kiểm soát, cả thành công và thất bại.
3. **Xác minh adapter thật:** test serialization, SQL, auth, exception mapping và transaction.
4. **Đối chiếu consumer/provider contract:** hạn chế việc cả client và stub cùng hiểu sai.
5. **Thử tương tác xuyên hệ thống:** E2E và resilience trong môi trường an toàn.
6. **Quan sát production theo quyền:** telemetry, error reports và dữ liệu hợp lệ để cập nhật các trường hợp test.

### Contract parity tests

Nếu fake repository và real repository cùng được kỳ vọng tuân một số operation:

```text
save(note)
find(note_id)
delete(note_id)
```

có thể dùng **cùng một bộ contract tests** chạy trên cả fake và adapter thật để phát hiện lệch hành vi trên những điều kiện trong scope. Tuy nhiên **cùng test pass không làm fake có đủ concurrency/isolation của DB** nếu contract suite chưa kiểm những trường hợp ấy.

### Không thử mô phỏng mọi byte của production

Mục tiêu không phải viết một database giả hoàn chỉnh. Nếu test bắt đầu phải mô phỏng MVCC, lock manager, WAL và query planner, chi phí/cơ hội sai của simulation có thể vượt lợi ích. Thường nên **dùng DB thật trong integration test** cho những đặc tính đó.

### Luôn ghi rõ giới hạn phạm vi kết luận

Một báo cáo kiểm thử tốt nói:

> “Đã kiểm 25 kịch bản logic xử lý timeout với gateway stub; 8 contract cases với provider sandbox; 5 DB concurrency scenarios với engine thật. Chưa kiểm network partition xuyên vùng và tải peak production.”

Điều này đáng tin hơn:

> “Tất cả mock tests pass, hệ thống chắc chắn an toàn.”

## 40. Case study 1: thanh toán timeout sau khi đã commit

### Bối cảnh

Một dịch vụ `CheckoutService` tạo lệnh thanh toán qua bên cung cấp. Người dùng bấm thanh toán, mạng giữa client và gateway bị gián đoạn. Hệ thống có nguy cơ **gọi lại charge với một khóa giao dịch khác**, tạo double charge.

### Yêu cầu nghiệp vụ

> Một ý định thanh toán có idempotency key ổn định. Nếu kết quả lần gọi trước chưa xác định, hệ thống phải giữ trạng thái cần đối soát, không mặc định thất bại và không tự tạo một giao dịch độc lập mới.

### Một port đơn giản

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class PaymentResult:
    status: str  # APPROVED, DECLINED, UNKNOWN
    provider_id: str | None = None


class CheckoutService:
    def __init__(self, gateway, result_store):
        self.gateway = gateway
        self.results = result_store

    def pay(self, order_id: str, amount_minor: int, key: str) -> PaymentResult:
        previous = self.results.find(key)
        if previous is not None:
            return previous

        try:
            result = self.gateway.charge(order_id, amount_minor, key)
        except TimeoutError:
            result = PaymentResult("UNKNOWN")

        self.results.save(key, result)
        return result


class InMemoryPaymentStore:
    def __init__(self):
        self.items = {}

    def find(self, key):
        return self.items.get(key)

    def save(self, key, result):
        self.items[key] = result


class AlwaysTimeoutGateway:
    def charge(self, order_id, amount_minor, key):
        raise TimeoutError()


store = InMemoryPaymentStore()
service = CheckoutService(AlwaysTimeoutGateway(), store)
first = service.pay("O-1", 5000, "KEY-1")
second = service.pay("O-1", 5000, "KEY-1")
assert first.status == "UNKNOWN"
assert second == first
```

### Test trên chứng minh gì?

Với một fake store **tuần tự** và gateway luôn timeout, lần gọi hai cùng key thấy record trước và trả `UNKNOWN`. Điều này hữu ích để thử state handling.

### Những gì nó chưa chứng minh

**Quan trọng:** Mẫu trên **không phải production-safe idempotency implementation**:

- Hai request đồng thời có thể cùng thấy `find(key)=None` rồi cùng charge.
- Store in-memory không bền khi process restart.
- Một timeout không nói gateway đã commit hay chưa.
- Gateway thật có semantics idempotency, tra cứu giao dịch và trả kết quả khác.
- Một key bị dùng lại với payload khác phải được xử lý theo hợp đồng.
- Có thể cần transaction/unique constraint và trạng thái `IN_PROGRESS` để tránh race.

### Các tầng test cần thêm

| Tầng | Scenario | Kỳ vọng |
| --- | --- | --- |
| Unit với stub | Charge timeout | Kết quả UNKNOWN/RECONCILING |
| Unit với spy | Cùng key gọi tuần tự | Không gọi gateway lần hai trong scope mô hình |
| DB integration | Hai request cùng key đồng thời | Không tạo hai side effect theo protocol |
| Provider contract | Key reuse và lookup | Đúng semantics provider thực |
| Failure injection | Commit rồi mất response | Không double charge khi retry |
| E2E | Người dùng reload sau timeout | Trạng thái hiển thị trung thực |

### Bài học

Double trả `TimeoutError` rất tốt để kiểm **SUT không tuyên bố thất bại chắc chắn**. Nhưng không được coi nó là bằng chứng hệ thống thanh toán đã đạt exactly-once toàn bộ chuỗi.

## 41. Case study 2: đặt vé cuối cùng và fake database

### Bối cảnh

Một website bán vé chỉ còn một chỗ. Unit test sử dụng `InMemorySeatRepository`, lần đầu `reserve("S-1")` trả True, lần sau False. Tất cả test đều xanh.

### Rủi ro khi triển khai

Trong production, hai request đi qua hai application nodes và cùng chạy:

```text
SELECT available FROM seats WHERE id='S-1';
-- cả hai trả available=1

-- cả hai đều xác nhận bán
UPDATE seats SET available=0 WHERE id='S-1';
```

Fake tuần tự che race vì nó cập nhật trạng thái ngay trong một process.

### Functional requirement cần bảo vệ

> Với mỗi seat có capacity=1, không được có hơn một đơn đã xác nhận giữ seat đó trong các trạng thái commit hợp lệ, kể cả khi nhiều request tới đồng thời.

### Test tương tác không đủ

Một test:

```python
from unittest.mock import Mock

repository = Mock()
repository.reserve.return_value = True
assert repository.reserve("S-1")
repository.reserve.assert_called_once_with("S-1")
```

chỉ chứng minh **mock được cấu hình trả True và đã được gọi**. Nó không test gì về overselling.

### Test phù hợp hơn

1. **Unit:** xác minh logic trạng thái sau khi repository báo success/failure.
2. **DB integration:** chạy hai transaction cạnh tranh trên engine thật, assert `confirmedCount≤capacity`.
3. **Fault test:** worker crash giữa reserve và publish event; kiểm state/compensation.
4. **API integration:** test idempotency key, status code và rejection.
5. **Performance:** tải peak không làm mất invariant dù có error/retry.

### Thiết kế kiểm thử cạnh tranh

```text
Arrange:
    DB thật có seat S-1, capacity=1.
    Tạo hai client được phép mua.

Act:
    Dùng barrier phát hai request gần đồng thời.

Assert:
    Số order CONFIRMED giữ S-1 <= 1.
    Quyết định trả cho từng client phù hợp DB commit.
    Không tạo double charge/duplicate notification do retry.
```

Barrier giúp tăng khả năng tái hiện race, nhưng **không chứng minh đã duyệt mọi interleaving**. Với mức rủi ro cao, kết hợp transaction design review, stress testing và fault injection.

### Bài học

Fake repository hữu ích để thử **luồng ứng dụng**, nhưng không thể thay **database concurrency semantics** trong một bất biến về giao dịch.

## 42. Case study 3: mock authentication che lỗi phân quyền theo tenant

### Bối cảnh

Một hệ SaaS chứa tài liệu của tenant A và tenant B. Trong unit tests, middleware authentication luôn trả:

```json
{
  "user_id": "u-42",
  "authenticated": true,
  "role": "admin"
}
```

Các test chỉ kiểm API trả `200` khi role là admin. Nhưng role admin **không có phạm vi tenant**, còn repository tìm document bằng ID toàn cục.

### Production bug

User ở tenant A biết hoặc nhận được document ID của tenant B. API vẫn thấy `is_admin=True` và trả nội dung B.

### Vì sao mock không phát hiện?

Mock chỉ tạo **principal được phép theo giả định của test**. Test chưa đặt câu hỏi đúng:

\[
\operatorname{Allow}(subject,action,resource,tenant,context)?
\]

### Test policy với nhiều trường hợp

| Principal | Resource | Action | Expected |
| --- | --- | --- | --- |
| User A, role viewer ở A | Document A được chia sẻ | read | ALLOW |
| User A, role viewer ở A | Document B | read | DENY |
| Admin A | Document B | delete | DENY nếu không có ủy quyền ngoài tenant |
| User A bị vô hiệu hóa | Document A | read | DENY |
| User A có read | Document A | delete | DENY |

### Test API thực

Chạy request qua **authentication middleware và authorization layer thật** trong môi trường test, sử dụng token/test IdP được cấu hình đúng, và kiểm:

- Issuer/audience/lifetime của token.
- Tenant membership từ nguồn đáng tin.
- Resource-level permissions.
- Repository query không trả dữ liệu tenant B.
- Search/export/cache cũng tuân thủ cùng scope.

Nếu môi trường test bypass auth hoàn toàn, phải có một suite **security integration** riêng. Không phát biểu “đã test authentication” khi đã mock phần xác thực rồi chỉ kiểm business logic.

### Test side effects và audit

Với request bị DENY:

```text
Expected:
  response không chứa document content
  không có update/delete ngoài quyền
  audit ghi actor/action/resource/outcome theo chính sách
  không ghi token/session secret vào log
```

### Bài học

Mock identity giúp kiểm logic business trong một số unit. Nó **không thay** test auth/token validation và object-level authorization ở ranh giới thực.

## 43. Case study 4: nền tảng học tập và đồng bộ tiến độ offline

### Bối cảnh

Một nền tảng học tập cho phép học viên hoàn thành bài offline, sau đó gửi sự kiện tiến độ lên server. Worker tổng hợp tiến độ từ queue.

Trong test, queue giả gửi đúng mỗi event một lần, đúng thứ tự. Học viên chuyển thiết bị hoặc mất mạng có thể khiến:

- Event được gửi lại.
- Event phiên bản cũ đến sau.
- Hai thiết bị cùng ghi tiến độ.
- Clock của điện thoại khác clock server.
- Worker crash sau commit nhưng trước ACK.

### Một fake đơn giản

```python
class SimpleProgressConsumer:
    def __init__(self):
        self.completed_count = 0

    def on_event(self, event):
        if event["type"] == "LESSON_COMPLETED":
            self.completed_count += 1


consumer = SimpleProgressConsumer()
consumer.on_event({"type": "LESSON_COMPLETED", "event_id": "E-7"})
assert consumer.completed_count == 1
```

Test xanh nhưng nếu `E-7` đến lần hai thì `completed_count=2`. Nếu chỉ đếm số bài hoàn thành duy nhất, đây là lỗi nghiệp vụ.

### Xác định semantics trước khi chọn double

> “Với mỗi cặp learner–lesson, trạng thái completed có thể chuyển false→true theo quy tắc khóa học; nhận lại cùng event ID không làm tăng số bài hoàn thành hoặc tạo điểm thưởng trùng.”

Yêu cầu này khác “nhận được event là tăng counter”.

### Bộ test đề xuất

1. **Unit:** cùng event ID được xử lý hai lần không lặp kết quả.
2. **Unit:** hai version khác thứ tự; kiểm rule merge/version.
3. **Contract:** event schema gồm `event_id`, `learner_id`, `lesson_id`, `version/epoch` và ngữ nghĩa cụ thể.
4. **Broker integration:** consumer crash/retry/ACK để kiểm delivery semantics trong broker được chọn.
5. **DB integration:** dedup record và update tiến độ thực hiện nguyên tử theo policy.
6. **E2E:** hoàn thành offline ở điện thoại, đồng bộ lại, tiếp tục ở laptop; hiển thị trạng thái phù hợp.

### Mô hình dữ liệu minh họa

```json
{
  "event_id": "E-7",
  "learner_id": "U-42",
  "lesson_id": "L-11",
  "device_epoch": "boot-3",
  "client_sequence": 127,
  "completed": true
}
```

Mẫu trên chưa phải giao thức giải quyết mọi conflict. Các định danh thiết bị/sequence cần được xác thực và có phạm vi duy nhất; timestamp thiết bị không tự cho biết thứ tự nhân quả xuyên hai thiết bị.

### Môi trường giả lập có thể quá lý tưởng

Nếu fake queue luôn FIFO, fake clock dùng chung một nguồn và fake DB không có transaction race, cả ba yếu tố khó nhất của offline sync bị bỏ qua. Cần **cố ý đưa vào duplicate, delay, out-of-order, concurrent updates và restart** để test gần hành vi thực hơn.

### Bài học

Một test double phải phục vụ **một giả định được nêu rõ**, không nên ngầm thay thế toàn bộ bất định của mạng và trạng thái phân tán.

## 44. Những ngộ nhận thường gặp

### “Mock, stub, fake và spy hoàn toàn là từ đồng nghĩa”

Không theo cách phân loại khái niệm kinh điển. **Stub** trả câu trả lời, **fake** có implementation đơn giản, **spy** ghi tương tác, **mock** đặt/xác minh expectation. Tuy vậy các framework có thể gọi tất cả là `Mock` và một đối tượng có thể đảm nhiệm nhiều vai trò.

### “Test double là một framework bắt buộc”

Không. Một class Python 10 dòng lưu `sent_messages` có thể là spy; dictionary-backed repository có thể là fake. Không nhất thiết cài thư viện nếu một implementation nhỏ, rõ ràng phù hợp.

### “Dùng object tên Mock thì test đang mock tương tác”

Không nhất thiết. Nếu chỉ đặt `return_value`, object có thể đang được dùng như **stub**. Mục tiêu của assertion mới quyết định vai trò.

### “Test có nhiều mock thì tự động tốt hơn”

Không. Quá nhiều mock có thể khiến **logic cần kiểm cũng bị giả lập**, test chỉ xác nhận cấu hình do người viết tự đặt.

### “Mọi dependency trong unit test đều phải mock”

Không. Hàm thuần, value object và domain logic rẻ/deterministic nên được kiểm với implementation thật khi hợp lý.

### “Mock test xanh chứng minh code gọi dịch vụ thật đúng”

Không. Mock có thể không bắt lỗi URL, header, TLS, schema, auth, transaction, rate limit hoặc network.

### “Stub có status=200 tức là provider thật sẽ trả 200”

Không. Stub chỉ cung cấp response theo giả định đã cấu hình. Contract/provider tests cần kiểm giả định ấy.

### “Fake DB có save/find thì tương đương database production”

Không. Nó thường thiếu transaction, rollback, isolation, index, constraint, durability và concurrent semantics.

### “SQLite in-memory luôn tương đương PostgreSQL”

Không. SQL dialect, locking, type, collation và engine semantics có thể khác.

### “Dùng fake repository có thể kiểm không overbooking trong mọi trường hợp”

Không. Test tuần tự chưa kiểm race giữa hai request/transaction. Phải kiểm bất biến với DB/giao thức commit thật.

### “Kiểm repo.save được gọi nghĩa là dữ liệu đã được ghi bền”

Không. Lời gọi có thể thất bại, rollback, bị mất khi crash hoặc chưa được commit.

### “Spy chỉ quan sát, không thể có side effect”

Không mặc định. Một spy wrapper có thể gọi tiếp implementation thật. Phải kiểm cách nó được cấu hình.

### “Mock chỉ kiểm được method được gọi, không kiểm được tham số”

Không. Mock/spy thường ghi tham số, số lần, thứ tự và lời gọi không mong muốn; chỉ nên assert điều thuộc hợp đồng.

### “Assert mọi lời gọi nội bộ làm test vững hơn”

Không. Test có thể **giòn** khi refactor hợp lệ, khiến đội ngại cải thiện kiến trúc.

### “Chỉ cần patch class tại file khai báo”

Không luôn đúng. Trong Python cần patch **tên mà SUT tra cứu** tại runtime, ví dụ namespace đã `from ... import ...`.

### “Mock() tự phát hiện mọi method gõ sai”

Không. Một `Mock` linh hoạt có thể tạo child mock khi truy cập thuộc tính lạ; spec/autospec giúp giới hạn interface nhưng không kiểm semantics.

### “Autospec là contract test của provider”

Không. Autospec kiểm một phần chữ ký/attributes, chưa kiểm response schema/side effects/timeout/version của provider thật.

### “Mọi thứ test được bằng dummy”

Không. Dummy phù hợp khi dependency không được dùng. Nếu SUT cần kết quả hay ghi tương tác, dummy có thể là setup sai.

### “Test deterministic là test đúng”

Không. Một test trả đúng kết quả đã hard-code trong stub có thể lặp lại hoàn hảo nhưng không phát hiện sai nghiệp vụ.

### “Tăng sleep đủ dài sẽ sửa flaky”

Không. Sleep dài có thể làm giảm xác suất lỗi, tăng thời gian chạy và che race, không giải quyết nguồn đồng bộ.

### “CI retry pass lần hai thì test không có bug”

Không. Pass sau retry là tín hiệu flaky hoặc phụ thuộc môi trường; cần điều tra, không xem đó là bằng chứng bảo đảm.

### “Fake clock mô phỏng đầy đủ thời gian thực”

Không. Nó thường không mô phỏng wall-clock jump, drift, timezone, leap seconds hay clock skew giữa nhiều node.

### “Monotonic timestamp trên hai server có thể so trực tiếp”

Không mặc định. Monotonic clocks giữa host thường không có epoch chung; deadline xuyên host cần giao thức rõ.

### “Fixed random seed chứng minh security random an toàn”

Không. Seed chỉ giúp deterministic test; nguồn ID/token production phải dùng **CSPRNG** khi cần bảo mật.

### “Fake filesystem giống thật đủ để đảm bảo atomic write”

Không. Permission, crash, flush/fsync, locking và path semantics thuộc OS/storage thực.

### “Test chạy trên temp directory nghĩa là mọi vấn đề bảo mật file đã được kiểm”

Không. Còn path traversal, symlink, race, quyền và điều kiện platform-specific.

### “Rollback DB sau mỗi test cũng kiểm được hiệu ứng sau commit”

Không. Nếu không commit thật, trigger, event publication hoặc workflow sau commit có thể không được chạy như production.

### “Một HTTP stub server kiểm được mọi hành vi mạng”

Không. Nó có thể kiểm HTTP serialization nhưng không tự mô phỏng DNS, TLS, proxy, network partition và latency thực.

### “Contract test chỉ cần JSON shape trùng nhau”

Không. Semantics như thời điểm commit, retry, idempotency, version và error states cũng quan trọng.

### “Nếu provider sandbox pass thì production chắc chắn giống hệt”

Không. Sandbox có thể khác config, tải, quota, dữ liệu hoặc edge cases; cần nêu phạm vi bảo đảm và quan sát thực tế.

### “Async function được gọi tức là đã await và chạy xong”

Không. Trong Python, gọi coroutine có thể chỉ tạo coroutine object. Dùng `assert_awaited...` khi kiểm interaction async.

### “Cancellation/timeout chắc chắn hủy side effect đã gửi”

Không. Server có thể đã commit; cần trạng thái UNKNOWN/reconciliation/idempotency theo hợp đồng.

### “Queue luôn FIFO trong mọi trường hợp”

Không. Broker có thể bảo đảm thứ tự trong phạm vi partition/producer nhất định nhưng delivery/retry/multiple consumers tạo các tình huống khác.

### “At-least-once delivery nghĩa là không có duplicate”

Ngược lại: at-least-once có thể giao **cùng event nhiều lần**. Consumer cần idempotency hoặc semantics xử lý trùng phù hợp.

### “Chạy concurrency test một lần là chứng minh không có race”

Không. Chỉ thử một hoặc vài lịch thực thi; cần kết hợp invariants, controlled interleavings, stress/model checking và thiết kế đồng bộ đúng.

### “Gọi lock.acquire là đủ chứng minh không mất cập nhật”

Không. Phải biết lock có bao phủ đúng critical section, những process khác có dùng chung khóa không, và DB commit thực có giữ invariant không.

### “Mock auth trả admin giúp chứng minh API an toàn”

Không. Nó chỉ tạo principal giả. Phải kiểm cả **authentication thật, authorization theo resource/tenant và enforcement**.

### “100% coverage nghĩa là mọi bug đều bị bắt”

Không. Mã có thể được chạy mà không có assertion; mutation tests và kiểm bất biến có thể cho thấy thiếu test quan trọng.

### “Mutation score cao chứng minh hệ thống hoàn toàn đúng”

Không. Phạm vi mutation, equivalent mutants, dữ liệu/môi trường và integrations đều có giới hạn.

### “p95 dưới 100 ms với mocks là p95 production”

Không. Mocks loại bỏ network, queue, DB, CPU contention và tail latency.

### “Simulated delay=100 ms giống hệt mạng thật”

Không. Mạng thật có jitter, loss, queueing, correlation và bất đối xứng.

### “Chỉ cần E2E, khỏi cần unit test”

Không. E2E thường chậm và khó định vị nguyên nhân, không thuận tiện để bao phủ nhiều trường hợp logic biên; các mức test bổ trợ nhau.

### “Chỉ cần unit test, khỏi cần integration”

Không. Interface shape, SQL semantics, configuration, auth và external contracts phải được kiểm ở boundary thật.

### “Test nhiều hơn luôn cho tin cậy hơn”

Không nếu các test đều lặp lại một giả định sai hoặc chỉ assert method calls. Độ tin cậy cần **bằng chứng ở đúng tầng**.

### “Một test suite pass cho phép khẳng định mọi lỗi đã biến mất”

Không. Test là bằng chứng trong **phạm vi kịch bản, dữ liệu, môi trường và giả định** đã xác định. Điều quan trọng là biết chính xác phạm vi ấy.

## 45. Bài tập thực hành

Hãy tự làm trước khi đọc đáp án. Khi trả lời, luôn nêu **SUT là gì, dependency nào đang thay thế, assertion nào là bằng chứng và điều gì test chưa thể kết luận**.

**Bài 1 — Khái niệm.** Test double là gì? Phân biệt nó với test data và test environment.

**Bài 2 — Dummy.** Một hàm nhận `logger` nhưng nhánh validation trả ngay trước khi log. Nên dùng loại double nào để chứng minh logger không được chạm?

**Bài 3 — Stub.** Một service tính phí vận chuyển cần API trả giá 30.000 đồng. Loại double nào phù hợp để điều khiển response và kiểm công thức tổng tiền?

**Bài 4 — Fake.** Một repository lưu user vào dictionary và hỗ trợ `save/find/delete`. Đó gần với loại nào? Nêu hai tính chất DB thật mà nó thiếu.

**Bài 5 — Spy.** Muốn biết SUT đã yêu cầu gửi email tới đúng người với nội dung đúng, nhưng không gửi email thật. Nên dùng cấu trúc gì?

**Bài 6 — Mock.** Muốn test xác minh `audit.record("order.cancel", "O-1")` được gọi đúng một lần. Đang kiểm state hay interaction?

**Bài 7 — Tên thư viện.** Dùng Python `Mock()` chỉ cấu hình `return_value=5`, không assert lời gọi. Vì sao có thể gọi vai trò của nó là stub?

**Bài 8 — Lựa chọn đúng.** Hàm `add_tax` chỉ tính từ hai số nguyên. Có cần tạo mock cho phép nhân/chia không? Giải thích.

**Bài 9 — State vs interaction.** Test nào bền hơn khi refactor từ `repo.find()+repo.save()` sang một conditional update: assert calls cũ hay assert trạng thái đúng? Khi nào thứ tự calls vẫn đáng kiểm?

**Bài 10 — AAA.** Viết Arrange–Act–Assert cho trường hợp không có hàng trong kho: hàm reserve trả False và không phát event.

**Bài 11 — Dependency injection.** Vì sao `CheckoutService(payment_gateway)` dễ test hơn `CheckoutService` tự tạo HTTP client và gọi URL cố định?

**Bài 12 — Port design.** So sánh `PaymentPort.charge(order_id, amount)` và truyền raw `HttpClient` vào mọi use case. Port nào có thể giảm phụ thuộc chi tiết HTTP ở domain?

**Bài 13 — Patch location.** Trong Python, `b.py` dùng `from a import read_rate`. Khi test `b.quote()`, thường patch `a.read_rate` hay `b.read_rate`? Vì sao?

**Bài 14 — Mock permissive.** Một mock cho phép gọi `nonexistent_method()` mà không lỗi. Giải pháp nào có thể kiểm interface shape chặt hơn?

**Bài 15 — Over-mocking.** Test tính thuế nhưng mock toàn bộ `TaxCalculator` trả sẵn số tiền mong đợi. Test đã kiểm công thức thuế thật chưa?

**Bài 16 — Stub drift.** JSON của stub có `status` nhưng provider đổi thành `state`. Những test nào nên giúp phát hiện sai lệch?

**Bài 17 — Determinism.** Một test đôi lúc fail vì so `datetime.now()` với deadline chính xác ở ranh giới. Cách kiểm soát nào phù hợp?

**Bài 18 — Fake clock.** Fake clock cố định có đủ để chứng minh deadline xuyên hai server với clock skew không? Tại sao?

**Bài 19 — Randomness.** Có được dùng PRNG seed cố định cho session token production vì test cần deterministic không? Phương án đúng?

**Bài 20 — Filesystem.** Test dùng `StringIO` để viết báo cáo CSV. Nó có chứng minh đường dẫn, permission, encoding filesystem và fsync đúng không?

**Bài 21 — Fixture.** Test B chỉ pass sau khi test A chạy vì A tạo một user global. Đây là lỗi gì? Cách xử lý?

**Bài 22 — Fake DB.** Hai request cùng đọc stock=1 rồi đều xác nhận bán. Vì sao fake chạy tuần tự thường bỏ sót? Nêu bất biến test cần kiểm.

**Bài 23 — DB integration.** Vì sao SQLite in-memory không tự thay thế PostgreSQL production cho test transaction isolation và collation?

**Bài 24 — HTTP stub.** Method stub trả dictionary đúng nhưng request thật sai Content-Type. Test ở tầng nào có thể phát hiện tốt hơn?

**Bài 25 — Contract semantics.** Hai provider cùng trả HTTP 200 + JSON `success=true`. Một provider trả trước commit, một sau commit. Vì sao schema contract thôi chưa đủ?

**Bài 26 — Async.** `AsyncMock` được gọi nhưng coroutine không `await`. Phép assert nào giúp kiểm SUT thật sự await dependency?

**Bài 27 — Network timeout.** Client timeout sau khi gửi charge. Có thể khẳng định gateway chưa trừ tiền không? Thiết kế retry nên làm gì?

**Bài 28 — Queue duplicate.** Consumer cộng 100 điểm mỗi lần nhận event `E-7`. Nếu broker giao hai lần, kết quả ra sao? Nêu một cách tránh tác dụng phụ lặp.

**Bài 29 — Out-of-order.** Consumer nhận state snapshot version 8 trước version 7, rồi áp version 7 cuối. Lỗi gì có thể xảy ra?

**Bài 30 — Concurrency.** Test mock assert `lock.acquire()` được gọi một lần. Có đủ chứng minh không bán quá một vé cuối không? Bổ sung test nào?

**Bài 31 — Fault injection.** Test dừng database trong lúc tạo order. Nêu tối thiểu bốn điều phải xác định để bài thử có oracle rõ.

**Bài 32 — Fidelity.** Một môi trường test dùng DB engine thật nhưng chỉ có 10 dòng dữ liệu. Nó có đủ để chứng minh p99 truy vấn ở 10 triệu dòng không? Vì sao?

**Bài 33 — Test pyramid.** Một hệ gồm nhiều rules thuần và một provider thanh toán ngoài. Nên phân bố các loại test ra sao theo rủi ro thay vì chỉ đếm số lượng?

**Bài 34 — Flaky.** Một test dùng `time.sleep(1)` rồi assert event trong queue; đôi lúc fail trên CI. Nêu cách cải thiện.

**Bài 35 — Coverage.** Một test chỉ gọi hàm nhưng không assert gì, làm line coverage tăng. Điều này chứng minh điều gì và không chứng minh điều gì?

**Bài 36 — Mutation.** Nếu đổi điều kiện `amount > 0` thành `amount >= 0` mà test vẫn xanh, case nào có thể đang thiếu?

**Bài 37 — Auth mock.** Middleware test luôn trả admin thuộc tenant A; API trả document tenant B. Cần test điều gì ngoài việc token hợp lệ?

**Bài 38 — Performance.** Unit test với payment mock trả trong 0 ms có p95=1 ms. Có thể lấy đó làm p95 của API production không?

**Bài 39 — Case study.** Với một service đặt hàng, hãy đề xuất một test dùng stub, một dùng spy, một với DB thật và một contract/provider test. Ghi mỗi test bảo đảm gì.

**Bài 40 — Tổng hợp.** Thiết kế chiến lược kiểm thử cho nền tảng học tập offline: fake clock, fake queue, repository, version, dữ liệu duplicate/out-of-order, bảo mật tenant, tích hợp với broker/DB và E2E đa thiết bị. Nêu giới hạn của ít nhất ba double và cách bổ sung bằng chứng.

## 46. Đáp án và giải thích

### Bài 1 — Test double, test data và environment

**Test double** là cộng tác viên/phụ thuộc được thay trong phạm vi test, chẳng hạn `FakeRepository`. **Test data** là input như `{"quantity": 2}`. **Test environment** là bối cảnh thực thi gồm OS, DB container, network, config, fixtures và các dịch vụ. Một test environment có thể chứa test doubles nhưng không đồng nghĩa tất cả môi trường là double.

### Bài 2 — Dummy

Dùng **dummy**, tốt nhất một object **raise-on-use**, để nhánh validation vẫn chạy mà bất kỳ lời gọi logger không mong đợi nào đều làm test fail. Như vậy test chứng minh không có side effect logging trong nhánh đang xét.

### Bài 3 — Stub

Dùng **shipping-rate stub** trả 30.000 đồng cho scenario đã chọn. SUT thực hiện phép tính thật rồi assert tổng tiền. Stub không chứng minh dịch vụ vận chuyển production có cùng response hoặc SLA; cần kiểm adapter/contract riêng.

### Bài 4 — Fake

Đó là **fake repository** vì có implementation stateful với save/find/delete. Nó có thể thiếu **SQL transaction/rollback, concurrent isolation, durability, constraints và database permissions**. Không dùng chỉ fake để chứng minh bất biến về cạnh tranh.

### Bài 5 — Spy

Dùng **recording notifier/spy** lưu các cặp `(recipient, message)`. SUT gọi `send`; test assert danh sách lời gọi và payload. Spy không gửi thật nên test chưa chứng minh deliverability qua email provider.

### Bài 6 — Interaction

Đây là **interaction-based test**. Nó kiểm `audit.record` được gọi **đúng một lần với hai đối số**, không tự chứng minh event đã được lưu bền trong audit store. Cần kiểm integration nếu durability là requirement.

### Bài 7 — Mock class đóng vai stub

Tên class là `Mock` nhưng test chỉ **điều khiển câu trả lời** bằng `return_value=5`. Theo mục đích, nó đang là stub. Nếu test thêm `assert_called_once_with` thì đồng thời có vai trò spy/mock interaction.

### Bài 8 — Hàm thuần

Không cần. Hãy test **implementation thật** của công thức với input bình thường và biên như 0, số lớn, làm tròn. Mock phép toán khiến chính điều cần kiểm bị thay thế, dễ tạo test vô ích.

### Bài 9 — State và refactor

**Assert trạng thái/kết quả đúng** thường bền hơn khi implementation đổi nhưng semantics giữ nguyên. Test call order chỉ đáng giữ khi thứ tự là **hợp đồng hoặc bất biến an toàn**, chẳng hạn “không publish success trước commit”.

### Bài 10 — Arrange–Act–Assert

```python
class OutOfStock:
    def try_reserve(self, seat_id):
        return False


class RecordingEvents:
    def __init__(self):
        self.events = []

    def send(self, name, payload):
        self.events.append((name, payload))


def reserve(seat_id, stock, events):
    if not stock.try_reserve(seat_id):
        return False
    events.send("seat.reserved", seat_id)
    return True


# Arrange
stock = OutOfStock()
events = RecordingEvents()
# Act
result = reserve("S-1", stock, events)
# Assert
assert result is False
assert events.events == []
```

Điều đã chứng minh: **với stock stub trả False**, code không gửi event. Chưa chứng minh stock thật có concurrency correctness.

### Bài 11 — Dependency injection

Injection cho phép test **truyền gateway stub/mock** thay vì gọi URL ngoài. Nó cũng tách **business rules** khỏi adapter HTTP, giúp kiểm lỗi và trạng thái mà không phụ thuộc mạng. Adapter thật vẫn phải có tests riêng.

### Bài 12 — Port ở mức domain

`PaymentPort.charge` hoặc `authorize` mô tả **ý nghĩa nghiệp vụ**, nên domain không phải biết header, URL, JSON và retry HTTP. Raw `HttpClient` có thể cần thiết trong adapter, nhưng truyền xuyên mọi use case làm test phụ thuộc nhiều chi tiết giao thức.

### Bài 13 — Patch namespace

Thông thường patch **`b.read_rate`** vì `b.quote` tra tên đã import trong namespace `b`. Patch `a.read_rate` sau khi `b` import có thể không thay tham chiếu mà SUT tra cứu. Phải kiểm cách mã thật import/lookup.

### Bài 14 — Spec/autospec

Dùng `spec`, `spec_set` hoặc `create_autospec` theo API của thư viện để hạn chế method/attributes sai và kiểm chữ ký. Nhưng điều ấy **không xác minh** business semantics của implementation thật.

### Bài 15 — Over-mocking

**Chưa.** Nếu `TaxCalculator` bị stub trả số đã biết, test chỉ kiểm SUT sử dụng số ấy hoặc gọi đúng method. Cần test công thức thuế thật với dữ liệu biên và làm tròn, rồi test integration nơi cần.

### Bài 16 — Contract drift

**Consumer/provider contract tests** và **adapter integration** nên phát hiện `status` không còn tồn tại hoặc semantics thay đổi. Stub cần được cập nhật dựa trên hợp đồng đã xác minh, không chỉ sửa test để xanh.

### Bài 17 — Fixed clock

Inject **fake/fixed clock** với thời điểm rõ ràng; advance qua ranh giới bằng một đơn vị nhỏ và assert trước/đúng/sau hạn. Không dùng `sleep` cho test một ngày trôi qua. Phải nêu timezone/clock type.

### Bài 18 — Clock skew

**Không.** Fake clock dùng chung một giá trị có thể che sai lệch giữa A và B. Khi test deadline phân tán, tạo **clock riêng cho mỗi node** với offset/drift được kiểm soát và message delay; integration/fault test thêm theo protocol.

### Bài 19 — Randomness mật mã

**Không.** Seed cố định phù hợp **nguồn giả cho test logic**, không được thay CSPRNG trong production session token. Phải có adapter production dùng nguồn ngẫu nhiên mật mã an toàn, kiểm việc dùng đúng API và có secret lifecycle phù hợp.

### Bài 20 — StringIO

**Không.** `StringIO` kiểm việc ghi/đọc ký tự trong bộ nhớ, không kiểm permission, path resolution, filesystem encoding boundary, atomicity hoặc fsync/durability. Cần temp directory/filesystem integration và những bài thử OS/storage thích hợp.

### Bài 21 — Fixture không cô lập

Đây là **test order dependency/shared mutable state**. Mỗi test phải tự tạo dữ liệu cần thiết, có cleanup/reset state hoặc DB fixture riêng. Kiểm thử bằng cách chạy từng test độc lập, đảo thứ tự hoặc song song khi được phép.

### Bài 22 — Race trên tồn kho

Fake chạy tuần tự không tái hiện **hai request đọc cùng một stock trước khi ghi**. Cần kiểm:

\[
\mathrm{confirmed}(seat)\le\mathrm{capacity}(seat)
\]

ở DB commit boundary với hai giao dịch cạnh tranh, kết hợp conditional update/transaction semantics phù hợp. Unit test chỉ logic riêng không đủ.

### Bài 23 — Database engine khác nhau

SQLite và PostgreSQL có thể khác **SQL dialect, collation, type affinity, locking và isolation**. Do đó phải có ít nhất một tầng integration dùng **engine/config production-like** cho thuộc tính quan trọng. SQLite vẫn hữu ích trong những test có scope rõ.

### Bài 24 — HTTP boundary

Một **HTTP integration test với stub server** hoặc contract test có thể xác minh method, URL, Content-Type và JSON serialization. Method stub trả dictionary không kiểm được lớp giao thức HTTP.

### Bài 25 — Semantics commit

JSON schema giống nhau không nói `success=true` là **accepted, queued hay committed**. Consumer cần hợp đồng về **thời điểm có hiệu lực, idempotency, retry/lookup và event ordering**, và có provider verification theo đúng semantics.

### Bài 26 — Async await

Dùng:

```python
api.fetch_profile.assert_awaited_once_with("u-42")
```

với `AsyncMock` phù hợp. `assert_called_once_with` có thể chỉ nói coroutine được tạo/gọi, chưa đủ chứng minh được await.

### Bài 27 — Timeout không rõ kết quả

**Không.** Server có thể đã charge và response mất. Dùng **idempotency key ổn định**, trạng thái UNKNOWN/RECONCILING, lookup đối soát và provider contract phù hợp. Không tự phát lại charge với key mới rồi coi là an toàn.

### Bài 28 — Duplicate event

Nếu không có dedup, cộng hai lần thành **200 điểm**. Có thể lưu event ID đã xử lý và business update **cùng transaction** để thao tác lặp không đổi kết quả lần nữa. Cần xét retention, ID uniqueness và side effect ngoài DB.

### Bài 29 — Version bị quay lui

State snapshot v7 đến sau v8 có thể **ghi đè phiên bản mới bằng dữ liệu cũ**. Consumer cần version/order policy và cập nhật nguyên tử, không chỉ tin arrival order.

### Bài 30 — Lock mock

**Không.** Việc gọi `lock.acquire` chưa chứng minh lock bảo vệ đúng dữ liệu ở mọi node và interleaving. Cần **DB integration/concurrency test** với hai request tranh chấp một vé, assert không quá một order confirmed và không double charge.

### Bài 31 — Fault injection oracle

Ít nhất cần:

1. **Thời điểm** DB bị dừng (trước, trong hay sau commit).
2. **Trạng thái ban đầu** và dữ liệu cần bảo vệ.
3. **Kết quả được phép** (rollback, success, unknown).
4. **Bất biến sau recovery** (không mất đơn đã xác nhận, không duplicate).
5. **Giới hạn recovery** và cách đo.
6. **Cleanup/khôi phục** test environment.

Nếu không có oracle, thao tác kill DB chỉ là gây lỗi, chưa phải một kiểm thử có thể kết luận.

### Bài 32 — Fidelity và dữ liệu

**Không đủ.** Engine giống thật nhưng 10 dòng không phản ánh query planner, index selectivity, data skew, cache misses và I/O ở 10 triệu dòng. Cần workload/dataset gần điều kiện thực để đo p99, đồng thời vẫn giữ unit/integration tests cho logic.

### Bài 33 — Phân bổ theo rủi ro

Viết nhiều **unit/property tests** cho rules thuần và boundary cases; dùng stubs cho API failures của payment port; có **contract/provider sandbox tests** cho idempotency/status; **DB integration** cho transaction/concurrency; một số E2E kiểm checkout thực. Tỷ lệ cụ thể phụ thuộc chi phí/rủi ro, không nên ép một con số test pyramid cố định.

### Bài 34 — Flaky sleep

Đợi **điều kiện được quan sát** với deadline rõ, dùng synchronization signal hoặc test hook đáng tin, hay fake scheduler khi kiểm logic timeout. Cô lập queue data, có cleanup và ghi trạng thái khi fail. Không dùng retry/sleep dài làm phương án cuối cùng che race.

### Bài 35 — Coverage

Nó chỉ chứng minh **dòng code đã được thực thi** trong bài test. Không chứng minh công thức, output hoặc postcondition đúng vì test không có assertion. Cần kiểm kết quả và negative/boundary cases.

### Bài 36 — Mutation

Có thể thiếu trường hợp `amount=0`. Nếu requirement cần từ chối zero, test tại ranh giới đó phải làm mutant `>=` fail. Cần cân nhắc mutation tương đương khi zero không có ý nghĩa hoặc code khác đã chặn.

### Bài 37 — Auth và tenant

Cần kiểm **object-level authorization**: role admin trong tenant A không tự có quyền tài liệu B. Test token validation, tenant membership, policy PEP và query scoping trong integration; thêm list/export/negative cases. Mock admin không chứng minh security.

### Bài 38 — Mock latency

**Không.** Con số đo một unit test với mock không gồm network, DB, queue, contention và tail latency. p95 production cần được đo trên **workload/dataset/môi trường/điểm đo** tương ứng với yêu cầu.

### Bài 39 — Bốn tầng cho order

Ví dụ:

- **Stub:** gateway trả `DECLINED` → SUT giữ order unpaid, không phát sự kiện success.
- **Spy:** ghi các yêu cầu gửi notification → chỉ phát sau khi order đạt trạng thái phù hợp.
- **DB thật:** hai request có cùng idempotency key đồng thời → không tạo hai order/charge instruction trong transaction boundary đã định.
- **Provider contract:** xác minh error schemas, callback/order status và semantics key reuse của gateway sandbox/contract thật.

Mỗi tầng cho một loại bằng chứng khác nhau; không thể lấy test stub thay cho transaction/provider semantics.

### Bài 40 — Chiến lược nền tảng học tập offline

Một lời giải:

1. **Unit với fake clock:** kiểm hết hạn khóa học, deadline đồng bộ và ranh giới thời gian. Giới hạn: không mô phỏng drift/UTC giữa thiết bị.
2. **Unit với fake queue:** đẩy event duplicate/out-of-order do test chủ động chọn, kiểm dedup và merge/version policy. Giới hạn: không mô phỏng broker ACK, partition và consumer crash.
3. **Unit với fake repository:** kiểm state transitions `NOT_STARTED→IN_PROGRESS→COMPLETED`. Giới hạn: không mô phỏng DB transaction/isolation/durability.
4. **Security policy tests:** user ngoài tenant/khóa học không được xem hoặc ghi tiến độ; test principal từ nguồn đáng tin và quyền bị thu hồi.
5. **DB integration:** lưu dedup record + tiến độ có transaction/unique constraint; kiểm concurrency.
6. **Broker integration:** thử redelivery, ACK sau xử lý, rebalancing/restart theo broker thực.
7. **Contract tests:** schema event gồm ID, learner, lesson, version/epoch và semantics rõ.
8. **E2E đa thiết bị:** hoàn thành offline, reconnect, xung đột hai thiết bị và hiển thị cuối cùng theo hợp đồng, với môi trường có mạng gián đoạn.

Khi báo cáo, ghi rõ **test nào dùng double nào, giả định nào chưa kiểm và bằng chứng bổ sung nằm ở tầng nào**.

**Tổng kết bài tập:** Test double giúp tạo kịch bản nhanh và có kiểm soát, nhưng **mọi phép kết luận đều có phạm vi**. Cần đối chiếu expectation với requirement, xác minh boundary thật và chủ động thử những điều mà double đơn giản thường loại bỏ: concurrency, lỗi mạng, trạng thái không chắc chắn, quyền và dữ liệu thật.

## 47. Checklist chọn test double và bảo vệ độ tin cậy của phép thử

Một test tốt không phải là test sử dụng nhiều mock nhất, mà là test có **mục tiêu đúng, oracle rõ và giả định minh bạch**.

### A. Câu hỏi trước khi tạo double

1. **SUT là gì?** Hàm, class, API, service hay toàn hệ thống?
2. **Yêu cầu nào đang được kiểm?** Có functional/quality requirement hoặc invariant rõ không?
3. **Dependency có tác dụng phụ không?** Network, DB, email, payment, filesystem?
4. **Dependency có deterministic/rẻ không?** Nếu có, vì sao không dùng implementation thật?
5. **Test cần điều khiển output hay quan sát interaction?** Chọn stub/fake/spy/mock theo nhiệm vụ.
6. **Có cần fake stateful không?** Nếu chỉ cần một response, stub có thể đơn giản hơn.
7. **Dummy có chắc không được gọi?** Có nên dùng raise-on-use?
8. **Mock có bị quá linh hoạt không?** Spec/autospec có cần thiết?
9. **Có đang mock logic domain cần kiểm không?** Nếu có, test có thể rỗng về nội dung.
10. **Assertion kiểm contract hay implementation?** Refactor hợp lệ có làm test đỏ không?

### B. Kiến trúc và dependency injection

11. **Có seam rõ ở boundary có side effect không?**
12. **Port có mô tả nghiệp vụ thay vì phụ thuộc raw HTTP không?**
13. **Có tạo class/interface dư thừa cho những hàm thuần không?**
14. **Patch có đúng nơi SUT lookup tên không?**
15. **Có nguy cơ test gọi mạng/thanh toán thật do patch sai không?**
16. **Không có secret production trong test fixture và CI chứ?**
17. **Double có thể thực hiện side effect thật khi là spy wrapper không?**
18. **Lời gọi/async await có được kiểm đúng kiểu không?**

### C. Tính đúng của stub/fake

19. **Response stub lấy từ hợp đồng được xác minh hay suy đoán?**
20. **Có test dữ liệu thiếu, null, sai kiểu, số lớn, unknown enum không?**
21. **Có test các error codes thực tế và body lỗi không?**
22. **Fake stateful có reset giữa tests không?**
23. **Có chạy contract tests chung cho fake và real adapter khi phù hợp không?**
24. **Có ghi những semantics fake không mô phỏng không?**
25. **Có unit test không cần fake để kiểm công thức/invariant thật không?**

### D. Mạng, thời gian, concurrency và dữ liệu

26. **Timeout có được xử lý là UNKNOWN khi kết quả chưa rõ không?**
27. **Có kịch bản response lost sau commit không?**
28. **Retry có dùng idempotency key và budget theo contract không?**
29. **Fake queue có được thử duplicate/out-of-order không?**
30. **Có test consumer crash sau DB commit trước ACK không?**
31. **Fake clock đã kiểm ranh giới thời gian chưa?**
32. **Có phân biệt wall-clock và monotonic deadline không?**
33. **Clock skew giữa node có nằm trong failure model không?**
34. **DB tests có engine/transaction/isolation thật ở tầng cần thiết không?**
35. **Có race test hai writer đọc cùng state không?**
36. **Các invariant được assert trên trạng thái sau commit không?**
37. **Có thử rollback, deadlock hoặc network partition theo risk không?**
38. **Filesystem tests có quyền, path, durability/cleanup theo scope không?**

### E. Bảo mật, hiệu năng và vận hành

39. **Mock authentication có che kiểm token/audience/expiry không?**
40. **Authorization theo subject/action/resource/tenant có test deny không?**
41. **Có test log không lộ token/password/dữ liệu nhạy cảm không?**
42. **Performance test có dùng workload và dataset đủ đại diện không?**
43. **Có phân biệt unit mock latency với end-to-end latency không?**
44. **Có test xử lý dependency outage và recovery không?**
45. **Có đo flaky rate và điều tra thay vì chỉ retry CI không?**
46. **Có test quan sát/telemetry đủ để chẩn đoán khi production lỗi không?**

### F. Báo cáo và quy trình phát triển

47. **Mỗi test có tên scenario và expected behavior rõ không?**
48. **Có Arrange–Act–Assert hoặc cách cấu trúc tương đương dễ đọc không?**
49. **Có test positive, negative, boundary và failure theo rủi ro không?**
50. **Có traceability từ requirement đến unit/integration/contract/E2E tests không?**
51. **Khi provider thay contract, CI có phát hiện drift không?**
52. **Khi refactor, test có giữ hợp đồng thay vì đóng băng method internals không?**
53. **Có ghi giới hạn simulation và những đặc tính chưa kiểm không?**
54. **Có đủ test với implementation thật cho các boundary quan trọng không?**
55. **Có plan tăng fidelity khi phát hiện production incident hoặc giả định sai không?**
56. **Test report có tránh kết luận quá mức từ một suite pass không?**

### Bảng chọn nhanh

| Câu hỏi kiểm thử | Dụng cụ phù hợp | Bằng chứng cần bổ sung |
| --- | --- | --- |
| Khi price provider trả X, domain tính gì? | Stub + domain thật | Provider contract và data edge cases |
| Có gửi notification cho đúng user không? | Recording spy | Email/SMS adapter integration |
| Có gọi gateway đúng một lần trong path này không? | Mock/spy | Idempotency và concurrent/provider test |
| Có lưu rồi đọc lại object trong workflow unit không? | Fake repository | DB transaction/migration tests |
| Có giữ đúng unique constraint khi tranh chấp không? | DB integration thật | Failure/stress scenarios |
| Có xử lý token thiếu hoặc sai audience không? | API auth integration | Security policy review/E2E |
| Có đáp ứng p95 dưới peak workload không? | Load test trên stack phù hợp | Monitoring và dữ liệu production |
| Có xử lý clock deadline đúng tại biên không? | Fixed/fake clock | Skew/timezone/cross-host tests |
| Có tránh duplicate khi broker redeliver không? | Fake queue tạo duplicate | Broker + DB integration |
| Có đọc CSV/file thật đúng không? | Temp directory thật | OS/permission/durability tests |

### Mẫu ghi phạm vi một bài kiểm thử

```text
Test ID:
Requirement / invariant:
SUT:
Dependency thay thế:
Loại double và hành vi được cấu hình:
Input / initial state:
Act / trigger:
Expected output / state / interaction:
Những lỗi/điều kiện đã được inject:
Phạm vi kết luận:
Điều chưa mô phỏng:
Integration/contract/E2E test bù đắp:
```

Mẫu này không bắt buộc mọi unit test phải điền thành tài liệu dài. Với những test **đặc biệt quan trọng hoặc dễ hiểu sai phạm vi**, ghi rõ assumptions giúp review và gỡ lỗi hiệu quả.

## 48. Từ vựng, sơ đồ tổng kết và nguyên tắc cuối bài

### Bảng thuật ngữ

| Thuật ngữ | Ý nghĩa ngắn |
| --- | --- |
| **SUT (System Under Test)** | Đơn vị/hệ thống đang được kiểm thử |
| **Collaborator/dependency** | Thành phần mà SUT gọi hoặc phụ thuộc |
| **Test double** | Thành phần thay một dependency trong phạm vi test |
| **Dummy** | Đối tượng chỉ để đủ tham số, không được dùng trong scenario |
| **Stub** | Phụ thuộc trả kết quả/câu trả lời đã định |
| **Fake** | Implementation đơn giản nhưng có hành vi hữu dụng, như in-memory repository |
| **Spy** | Ghi nhận lời gọi và dữ liệu tương tác để kiểm sau |
| **Mock** | Đối tượng mang kỳ vọng về tương tác và cách xác minh |
| **State-based test** | Kiểm kết quả/trạng thái quan sát được |
| **Interaction-based test** | Kiểm lời gọi, đối số, thứ tự/số lần khi là contract |
| **Seam** | Điểm thay thế/điều khiển hành vi phục vụ kiểm thử |
| **Dependency injection** | Cung cấp dependency từ bên ngoài thay vì hard-code |
| **Port/adapter** | Giao diện nghiệp vụ và implementation kết nối hạ tầng |
| **Monkey patch / patch** | Thay tên/thuộc tính tại runtime trong phạm vi kiểm thử |
| **Spec/autospec** | Công cụ hạn chế shape/chữ ký của mock trong thư viện phù hợp |
| **Fixture** | Dữ liệu và môi trường setup/teardown cho test |
| **Deterministic test** | Phép thử có kết quả ổn định theo điều kiện đã xác định |
| **Flaky test** | Test thất bại/thành công không ổn định vì nguyên nhân ngoài thay đổi mã |
| **Fake clock / virtual time** | Nguồn thời gian kiểm soát được trong test |
| **Contract test** | Kiểm sự tương thích consumer/provider theo hợp đồng |
| **Unit / integration / E2E** | Kiểm logic nhỏ / tương tác thực / luồng xuyên toàn hệ |
| **Test oracle** | Cơ sở xác định đúng/sai cho kết quả kiểm thử |
| **Fault injection** | Chủ động tạo lỗi/điều kiện bất lợi để kiểm hệ thống |
| **Idempotency** | Cùng một ý định/operation lặp lại không tạo tác động ngoài ý muốn theo hợp đồng |
| **TOCTOU / race condition** | Điều kiện đổi giữa check/use / kết quả phụ thuộc thứ tự chạy |
| **Transaction isolation** | Mức các giao dịch đồng thời nhìn thấy/ảnh hưởng lẫn nhau |
| **At-least-once delivery** | Message được giao ít nhất một lần dưới giả định protocol, có thể bị lặp |
| **Out-of-order delivery** | Message/event tới hoặc được áp không theo thứ tự kỳ vọng |
| **Fidelity** | Mức môi trường test phản ánh các đặc tính cụ thể của hệ thật |
| **Coverage** | Phần code/branch hoặc tập yêu cầu được test chạy/chạm tới theo cách đo |
| **Mutation testing** | Thay đổi nhỏ vào mã để xem suite có phát hiện sai khác không |
| **False positive test result** | Test pass dù sản phẩm không thỏa điều cần kiểm |
| **False negative/brittle test** | Test fail vì chi tiết không thuộc hợp đồng hoặc điều kiện test sai |
| **Regression test** | Test bảo vệ hành vi đã xác định trước nguy cơ lỗi quay lại |

### Sơ đồ kết nối toàn bài

```mermaid
flowchart TD
    R["Requirement / invariant"] --> S["Chọn SUT và boundary"]
    S --> D{"Dependency cần thay?"}
    D -- "Thuần/rẻ/deterministic" --> REAL["Dùng implementation thật"]
    D -- "Side effect/bên ngoài/khó điều khiển" --> DOUBLE["Dùng dummy/stub/fake/spy/mock"]
    REAL --> UNIT["Unit / component evidence"]
    DOUBLE --> UNIT
    UNIT --> L["Ghi phạm vi và giả định"]
    L --> INT["Integration DB / HTTP / broker"]
    INT --> CON["Contract/provider verification"]
    CON --> E2E["E2E + performance + fault injection"]
    E2E --> V["Đánh giá yêu cầu trong điều kiện thật"]
    V --> F["Phản hồi và cập nhật tests / doubles"]
    F --> R
```

### Năm nguyên tắc cốt lõi

1. **Chọn double theo câu hỏi cần kiểm, không theo tên class.** Stub trả lời, fake có hành vi, spy ghi gọi, mock kiểm expectation; một implementation có thể đóng nhiều vai trò.
2. **Kiểm domain logic thật khi có thể.** Đừng mock chính thuật toán/công thức mà test được tạo để xác minh.
3. **Giữ test độc lập và có oracle rõ.** Fake clock, dữ liệu fixture và dependency injection tạo phép thử deterministic, nhưng deterministic không đồng nghĩa test đúng.
4. **Nêu ranh giới của môi trường giả.** Fake DB không thay transaction isolation, HTTP stub không thay provider thật, fake queue không thay broker delivery, mock auth không thay kiểm phân quyền.
5. **Dùng nhiều tầng bằng chứng để tăng tin cậy.** Unit, integration, contract, E2E, concurrency, performance và fault-injection bổ trợ nhau; kết luận phải gắn với phạm vi đã đo.

### Kết luận cuối bài

Test double là công cụ mạnh trong **kiểm thử và gỡ lỗi** vì nó cho phép biến những tình huống khó tạo thành đầu vào có thể kiểm soát và giúp định vị lỗi nhanh. Nhưng mọi bản thay thế đều bỏ bớt đặc tính của hệ thật: latency, lỗi mạng, schema bên ngoài, quyền, transaction, đồng thời, crash hay trạng thái phân tán.

Một bộ test đáng tin không tự hỏi “mock đã được gọi đúng chưa?” rồi dừng lại. Nó phải hỏi thêm **“hành vi nghiệp vụ nào đã được chứng minh, giả định nào do chính ta tạo ra và test ở tầng nào sẽ phát hiện giả định sai?”**. Chính việc đặt câu hỏi ấy giúp kết nối kiến thức về thuật toán, cấu trúc dữ liệu, hệ điều hành, mạng, cơ sở dữ liệu và lập trình thành một quy trình phát triển có khả năng kiểm chứng.

Hãy sử dụng test double để **kiểm soát kịch bản**, sử dụng implementation thật để **xác minh các ranh giới quan trọng**, và trình bày kết quả kiểm thử cùng **giới hạn của môi trường giả lập**. Đó là nền tảng để một suite xanh mang lại **sự tự tin có căn cứ**, thay vì chỉ là cảm giác an toàn.
