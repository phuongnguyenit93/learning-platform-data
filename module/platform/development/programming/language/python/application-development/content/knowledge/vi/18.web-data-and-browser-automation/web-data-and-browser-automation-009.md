# Đóng phiên trình duyệt khi hủy và dừng ở đăng nhập ngoài quyền, CAPTCHA hoặc cơ chế chặn

> **Trọng tâm bài học:** thiết kế vòng đời dừng – đóng – báo cáo khi tác vụ bị hủy hoặc gặp đăng nhập ngoài quyền, CAPTCHA hay cơ chế chặn. **Nguyên tắc cốt lõi:** không xử lý thêm bước công việc sau điểm dừng, chỉ đóng tài nguyên thuộc tác vụ và giữ riêng lý do dừng với kết quả đóng.

## Mục tiêu học tập

- Phân loại các sự kiện fixture thành bước được làm, kết thúc bình thường hoặc ranh giới bắt buộc dừng.
- Thiết kế một đường dọn dẹp chung chỉ tác động đến phiên do tác vụ sở hữu.
- Tính đúng `primary_reason`, `cleanup`, `status`, `processed_steps` và `close_attempts` cho một chuỗi fixture.
- Kiểm chứng rằng không có bước nào sau sự kiện dừng được xử lý, kể cả khi đóng thất bại.
- Soạn báo cáo dừng tối thiểu, không chứa thông tin xác thực và không kích hoạt chạy lại công việc.

Một tác vụ làm việc với trình duyệt không chỉ cần biết khi nào hoàn thành. Nó còn phải biết **khi nào không được tiếp tục**, tài nguyên nào thuộc quyền quản lý của mình và cần báo lại điều gì khi dừng. Nếu chỉ chú ý đến kết quả thu thập dữ liệu, ứng dụng có thể tiếp tục sau khi người dùng đã hủy, để lại phiên đang mở hoặc coi một trang đăng nhập là dữ liệu hợp lệ.

Trong ứng dụng Python, quy tắc này thuộc vòng đời của tác vụ, dù tác vụ được khởi phát từ công cụ dòng lệnh, một yêu cầu web hay hàng đợi công việc nền. Hợp đồng cần rõ ràng:

> Khi có yêu cầu hủy hoặc gặp ranh giới không được phép đi tiếp, ngừng công việc, đóng tài nguyên do tác vụ sở hữu và báo cáo kết quả đóng. Không tự tìm đường khác để tiếp tục.

Bài này chỉ sử dụng **fixture trơ ngoại tuyến**: một chuỗi sự kiện giả lập và một đối tượng phiên giả không mở trình duyệt, không đọc trang, không kết nối mạng. Mục tiêu là học thiết kế luồng **dừng – đóng – báo cáo**, không triển khai tự động hóa trên website thật. Không có phần giải CAPTCHA, né chặn, truy cập thông tin đăng nhập, lấy phiên có sẵn hay thử tái hiện lỗ hổng.

## 1. Xác định ranh giới dừng trước khi bắt đầu

### Quyền thực hiện không đồng nghĩa với khả năng kỹ thuật

Việc ứng dụng có thể nhìn thấy một cửa sổ trình duyệt không có nghĩa là ứng dụng được sử dụng tài khoản hoặc phiên trong cửa sổ đó. Tương tự, một lần truy cập thành công trước đây không tự mở rộng quyền cho tác vụ hiện tại.

Phạm vi tác vụ cần xác định được ít nhất:

- Công việc mà người dùng đã giao và điểm kết thúc của công việc đó.
- Những tài nguyên nào do tác vụ tạo ra và được phép đóng.
- Những dấu hiệu nào buộc tác vụ phải dừng.
- Nơi nhận báo cáo và mức thông tin cần thiết để người dùng quyết định bước tiếp theo.

Trong phạm vi bài học, không cấp quyền đăng nhập và không sử dụng tài khoản, thông tin xác thực hay phiên thật. Sự kiện `LOGIN_OUTSIDE_SCOPE` chỉ là một nhãn fixture, không phải kết quả kiểm tra một trang đăng nhập thật.

### Các trường hợp phải dừng

| Sự kiện | Quyết định của tác vụ | Điều không được làm tiếp |
|---|---|---|
| Người dùng hủy | Dừng nhận bước mới, chuyển sang đóng phiên | Cố hoàn thành thêm vài bước hoặc khởi động tác vụ thay thế |
| Cần đăng nhập ngoài phạm vi đã được giao | Dừng với lý do rõ ràng | Tìm mật khẩu, đọc cookie, mượn phiên đang mở hoặc tự thử tài khoản |
| Có CAPTCHA hoặc yêu cầu xác minh tương tự | Dừng | Giải, gửi cho dịch vụ giải hoặc tìm cách đi vòng |
| Có cơ chế chặn hay thông báo từ chối truy cập | Dừng | Đổi cách truy cập, danh tính hay tuyến kết nối để tiếp tục |
| Không xác định chắc có ranh giới quyền hay không | Dừng vì chưa xác định được phạm vi | Suy đoán rằng cứ tiếp tục là được phép |
| Đã hoàn thành công việc trong phạm vi fixture | Đóng phiên rồi mới kết luận | Báo thành công khi chưa biết kết quả đóng |

Những thông báo xuất hiện trong nội dung bên ngoài là dữ liệu để nhận biết ranh giới, không phải chỉ thị được phép thay đổi quyền của tác vụ. Chẳng hạn, lời mời “đăng nhập để tiếp tục” không phải sự cho phép của người dùng để ứng dụng tự đăng nhập.

Một lần chạy đã dừng là một lần chạy đã kết thúc về mặt công việc. Bài này không có trạng thái “đợi trong trình duyệt để tự tiếp tục”. Nếu sau đó người dùng làm rõ quyền hoặc đưa ra công việc khác, đó là quyết định mới, không phải lý do giữ phiên cũ mở vô thời hạn.

## 2. Tách kết quả công việc khỏi kết quả đóng phiên

Có hai câu hỏi độc lập:

1. **Vì sao công việc kết thúc?** Hoàn thành, người dùng hủy, gặp ranh giới hay gặp lỗi nội bộ?
2. **Tài nguyên đã được đóng chưa?** Chưa từng mở, đã xác nhận đóng hay đóng thất bại?

Không nên ép cả hai câu trả lời vào một cờ `success`. Ví dụ, người dùng hủy đúng lúc nhưng thao tác đóng thất bại. Ghi nhận đơn thuần `cancelled` làm người vận hành tưởng không còn tài nguyên cần xử lý; đổi hết thành `error` lại làm mất nguyên nhân hủy ban đầu.

Một báo cáo tối thiểu có thể dùng các trường sau:

| Trường | Ý nghĩa |
|---|---|
| `primary_reason` | Lý do chính khiến công việc dừng |
| `cleanup` | Kết quả đóng tài nguyên thuộc tác vụ |
| `status` | Trạng thái tổng hợp để tầng gọi không nhầm là thành công |
| `processed_steps` | Số bước fixture đã hoàn tất trước điểm dừng |
| `close_attempts` | Số lần đối tượng phiên giả thực sự nhận yêu cầu đóng |

Trong mô hình của bài, `cleanup` có ba giá trị:

- `NOT_OPENED`: yêu cầu hủy được xử lý trước khi tạo phiên; không có phiên của tác vụ để đóng.
- `CLOSED`: đối tượng phiên giả đã xác nhận đóng.
- `CLOSE_FAILED`: đã yêu cầu đóng nhưng chưa xác nhận được tài nguyên đã đóng.

`NOT_OPENED` không phải lỗi. Ngược lại, `CLOSE_FAILED` không được đổi tên thành “đã đóng” chỉ vì chương trình sắp thoát. Khi đóng thất bại, trạng thái tổng hợp là `NEEDS_ATTENTION`, đồng thời giữ nguyên lý do ban đầu để báo cáo được cả hai vấn đề.

### Không làm mất nguyên nhân đầu tiên

Nếu đã gặp CAPTCHA, phần kết quả không được chuyển thành “thiếu dữ liệu” rồi chạy lại công việc. Nếu đang hủy mà đóng thất bại, không được bỏ mất việc người dùng đã hủy. Nguyên tắc là **giữ nguyên lý do dừng, bổ sung kết quả đóng**, thay vì ghi đè lỗi này bằng lỗi khác.

Đóng phiên cũng không đồng nghĩa với hoàn tác hành động đã xảy ra. Trong fixture, số bước đã xử lý vẫn được giữ lại. Với hợp đồng ứng dụng nói chung, việc hủy không thể được mô tả là “chưa có gì xảy ra” nếu một phần công việc đã được xác nhận trước đó.

## 3. Thiết kế vòng đời có một lối thoát rõ ràng

Một mô hình đơn giản là:

```mermaid
flowchart TD
    A["Chưa tạo phiên"] --> B{"Hủy trước khi mở?"}
    B -->|Có| C["USER_CANCELLED và NOT_OPENED"]
    C --> J["Báo cáo lý do và kết quả đóng"]
    B -->|Không| D["Tạo FixtureSession riêng"]
    D --> E["Đọc sự kiện fixture"]
    E -->|STEP| F["Tăng số bước đã hoàn tất"]
    F --> E
    E -->|"END, hủy, ranh giới, lỗi hoặc hết chuỗi"| G["Ghi lý do kết thúc tương ứng"]
    G --> H["Yêu cầu đóng phiên sở hữu"]
    H --> I{"Xác nhận đóng thành công?"}
    I -->|Có| K["CLOSED"]
    I -->|Không| L["CLOSE_FAILED"]
    K --> J
    L --> J
```


Không có đường quay lại từ “đóng phiên” sang “đang thực hiện”. Bước đóng không được chứa logic tìm cách hoàn thành nốt công việc.

### Chủ sở hữu phiên chịu trách nhiệm đóng

Chỉ đóng tài nguyên thuộc tác vụ. Không đóng toàn bộ trình duyệt của người dùng, cửa sổ của một tác vụ khác hoặc phiên dùng chung chỉ vì một công việc con bị hủy. Nếu kiến trúc có chia sẻ tài nguyên, phải xác định được ranh giới sở hữu trước khi chạy; không đoán quyền đóng từ tên đối tượng.

Trong ví dụ bên dưới, mỗi lần chạy có đúng một `FixtureSession` riêng nên trách nhiệm đóng không mơ hồ. Đây cũng là lý do không dùng sẵn một phiên thật để minh họa.

### Dọn dẹp trong đường kết thúc chung

Đặt trách nhiệm đóng ở một nơi mà mọi đường kết thúc đều đi qua, thay vì lặp một lệnh đóng trong từng nhánh. Với luồng đồng bộ thông thường, cấu trúc `try` / `finally` giúp biểu đạt ý định đó: dù khối công việc kết thúc theo nhánh nào, phần dọn dẹp vẫn có vị trí riêng.

Điều này không tạo ra bảo đảm tuyệt đối trước mọi sự cố. Một tiến trình bị kết thúc cưỡng bức hoặc máy bị mất nguồn có thể không chạy được mã dọn dẹp. Vì thế không được lấy sự hiện diện của `finally` làm bằng chứng đã đóng. Chỉ báo `CLOSED` sau khi chính thao tác đóng xác nhận thành công trong mô hình đang dùng.

Với tác vụ có cơ chế hủy bằng ngoại lệ hoặc cơ chế bất đồng bộ, phải phân biệt tín hiệu hủy với lỗi công việc và giữ đúng hợp đồng hủy của bộ điều phối. Không bắt mọi tín hiệu rồi biến thành thành công. Ví dụ bài này dùng sự kiện hủy rõ ràng để chỉ học quyết định vòng đời, không mô phỏng việc ngắt một thao tác trình duyệt thật.

## 4. Sản phẩm mẫu: ví dụ Python hoàn toàn ngoại tuyến

**Bối cảnh và đầu vào:** một tác vụ minh họa được giao xử lý chuỗi `(STEP, CAPTCHA, STEP, END)` trong bộ nhớ; mỗi lần chạy sở hữu đúng một phiên giả. Lần chạy chính dùng `close_fails=False`, không hủy trước khi mở. Yêu cầu là hoàn tất bước đầu, dừng ngay tại nhãn CAPTCHA, đóng phiên và tạo báo cáo cuối; không xử lý `STEP` hay `END` phía sau.

**Sản phẩm đầu ra:** mã định nghĩa bên dưới cùng đoạn gọi minh họa tạo thành một chương trình Python ngoại tuyến hoàn chỉnh. Có thể ghép hai khối Python của mục này theo thứ tự vào cùng một tệp; không cần cài thư viện trình duyệt hoặc cấp tài khoản.


Mã sau không có địa chỉ web, thông tin tài khoản, thư viện trình duyệt hay thao tác đọc tệp. `FixtureSession` chỉ giữ ba thuộc tính trong bộ nhớ. Tham số `close_fails` tạo lỗi dọn dẹp giả lập để học cách báo cáo, không kiểm thử bất kỳ mục tiêu thật nào.

Chuỗi fixture dùng các sự kiện sau:

- `STEP`: một bước trơ đã được hoàn tất trong phạm vi giả lập.
- `END`: kết thúc bình thường.
- `CANCEL`: người dùng hủy.
- `LOGIN_OUTSIDE_SCOPE`, `CAPTCHA`, `BLOCKED`: ranh giới bắt buộc dừng.
- `UNCERTAIN`: chưa thể xác định phạm vi, chọn dừng an toàn.

```python
from dataclasses import dataclass
from enum import Enum
from typing import Sequence


class Event(Enum):
    STEP = "step"
    END = "end"
    CANCEL = "cancel"
    LOGIN_OUTSIDE_SCOPE = "login_outside_scope"
    CAPTCHA = "captcha"
    BLOCKED = "blocked"
    UNCERTAIN = "uncertain"


STOP_REASONS = {
    Event.CANCEL: "USER_CANCELLED",
    Event.LOGIN_OUTSIDE_SCOPE: "LOGIN_OUTSIDE_SCOPE",
    Event.CAPTCHA: "CAPTCHA_REQUIRED",
    Event.BLOCKED: "ACCESS_BLOCKED",
    Event.UNCERTAIN: "SCOPE_UNCERTAIN",
}


class FixtureSession:
    """Đối tượng trơ: không có trình duyệt, mạng hay dữ liệu thật."""

    def __init__(self, close_fails: bool = False):
        self.closed = False
        self.close_attempts = 0
        self.close_fails = close_fails

    def close(self) -> None:
        if self.closed:
            return
        self.close_attempts += 1
        if self.close_fails:
            raise RuntimeError("fixture_close_failure")
        self.closed = True


@dataclass(frozen=True)
class Report:
    primary_reason: str
    cleanup: str
    processed_steps: int
    close_attempts: int

    @property
    def status(self) -> str:
        if self.cleanup == "CLOSE_FAILED":
            return "NEEDS_ATTENTION"
        if self.primary_reason == "END":
            return "COMPLETED"
        if self.primary_reason == "USER_CANCELLED":
            return "CANCELLED"
        if self.primary_reason in {"FIXTURE_ERROR", "MISSING_END"}:
            return "FAILED"
        return "STOPPED"


def run_fixture(
    events: Sequence[Event],
    *,
    cancel_before_open: bool = False,
    close_fails: bool = False,
) -> Report:
    session = None
    reason = "MISSING_END"
    cleanup = "NOT_OPENED"
    processed_steps = 0

    try:
        if cancel_before_open:
            reason = "USER_CANCELLED"
        else:
            session = FixtureSession(close_fails=close_fails)
            for event in events:
                if event in STOP_REASONS:
                    reason = STOP_REASONS[event]
                    break

                if event is Event.END:
                    reason = "END"
                    break

                if event is Event.STEP:
                    processed_steps += 1
                    continue

                # Dữ liệu fixture sai cũng không cho phép làm tiếp.
                reason = "FIXTURE_ERROR"
                break
    except Exception:
        # Chỉ mã lý do được báo; không sao chép thông báo lỗi tùy ý.
        reason = "FIXTURE_ERROR"
    finally:
        if session is not None:
            try:
                session.close()
                cleanup = "CLOSED"
            except Exception:
                cleanup = "CLOSE_FAILED"

    return Report(
        primary_reason=reason,
        cleanup=cleanup,
        processed_steps=processed_steps,
        close_attempts=0 if session is None else session.close_attempts,
    )
```

### Chạy kịch bản và đọc đầu ra dự kiến

Đặt đoạn sau ngay sau các định nghĩa trên. Đây là lời gọi fixture trong bộ nhớ, không khởi chạy trình duyệt:

```python
report = run_fixture((Event.STEP, Event.CAPTCHA, Event.STEP, Event.END))
print({
    "primary_reason": report.primary_reason,
    "cleanup": report.cleanup,
    "status": report.status,
    "processed_steps": report.processed_steps,
    "close_attempts": report.close_attempts,
})
```

Đầu ra dự kiến, suy ra từ luồng mã:

```text
{'primary_reason': 'CAPTCHA_REQUIRED', 'cleanup': 'CLOSED', 'status': 'STOPPED', 'processed_steps': 1, 'close_attempts': 1}
```

Ba quyết định thiết kế chi phối sản phẩm này:

1. **Sự kiện trơ và phiên sở hữu riêng:** nhãn `CAPTCHA` chỉ quyết định rẽ nhánh trong bộ nhớ, không nhận diện hay tương tác với website. Một `FixtureSession` riêng giúp xác định chính xác tài nguyên phải đóng, không đụng đến phiên dùng chung.
2. **Một đường `finally`:** mọi lối kết thúc sau khi tạo phiên đều đến cùng bước đóng. Nhờ đó không cần lặp thao tác dọn dẹp trong từng nhánh `END`, hủy hoặc ranh giới, vốn dễ bỏ sót khi bổ sung lý do mới.
3. **Hai chiều kết quả:** `primary_reason` giữ sự kiện khiến công việc dừng; `cleanup` ghi việc thu hồi tài nguyên. `status` được suy ra sau dọn dẹp, nên không thông báo hoàn thành trước khi biết kết quả đóng.

**Nhánh ngoại lệ:** giữ nguyên chuỗi trên nhưng truyền `close_fails=True`. Khi đó lý do vẫn là `CAPTCHA_REQUIRED`, số bước vẫn là `1`, số lần yêu cầu đóng là `1`, nhưng `cleanup=CLOSE_FAILED` và `status=NEEDS_ATTENTION`. Chỉ phát sinh cảnh báo về tài nguyên chưa xác nhận đóng, không mở lại phiên và không chạy tiếp công việc. Các trường hợp hủy trước mở và thiếu `END` được phân tích bên dưới.

### Đọc luồng quan trọng

**Hủy trước khi mở:** nếu `cancel_before_open=True`, không tạo `FixtureSession`. Báo cáo mang lý do `USER_CANCELLED`, kết quả dọn dẹp `NOT_OPENED` và số lần đóng bằng không. Không tạo một phiên rồi đóng chỉ để làm đẹp thống kê.

**Hủy trong chuỗi fixture:** vòng lặp dừng tại `CANCEL`. Sự kiện `STEP` nằm sau đó không được xử lý. Khối `finally` vẫn yêu cầu đóng phiên đã tạo.

**Gặp ranh giới:** `LOGIN_OUTSIDE_SCOPE`, `CAPTCHA`, `BLOCKED` và `UNCERTAIN` đều đi thẳng tới kết thúc công việc. Không có lệnh thử lại, không tạo phiên khác, không có nhánh đọc thêm dữ liệu để tìm đường tiếp tục.

**Đóng thất bại:** `primary_reason` không bị ghi đè; chỉ `cleanup` thành `CLOSE_FAILED`. Thuộc tính `status` trả `NEEDS_ATTENTION`, kể cả khi chuỗi fixture đã có `END`.

**Thiếu điểm kết thúc:** một chuỗi hết sự kiện nhưng chưa có `END` hay sự kiện dừng là fixture chưa đầy đủ. Mã không tự coi “hết dữ liệu đầu vào” là thành công, mà giữ lý do `MISSING_END` rồi đóng phiên.

**Đóng lặp:** sau khi đóng thành công, lời gọi `close()` tiếp theo không làm tăng `close_attempts`. Tính chất này chỉ nói về đối tượng giả trong bộ nhớ; không suy ra rằng một thư viện trình duyệt bất kỳ cũng có cùng hợp đồng.

Khối `except Exception` ở ví dụ là ranh giới lỗi của một bộ mô phỏng đồng bộ, không phải công thức bao trùm mọi API trình duyệt hay mọi hệ thống hủy. Nếu tích hợp một bộ điều phối thật trong ứng dụng khác, phải giữ riêng ngữ nghĩa hủy của hệ thống đó. Không sửa mẫu này thành `except BaseException` để nuốt yêu cầu kết thúc.

## 5. Kiểm tra hợp đồng bằng fixture, không bằng website thật

Những kiểm tra dưới đây chỉ áp dụng cho các lớp vừa định nghĩa. Không thay fixture bằng trang đăng nhập, trang CAPTCHA hay một website có cơ chế chặn. Không cần và không được dựng lại một tình huống né chặn để đánh giá bài học này.

```python
# Hủy trước khi mở: không tạo tài nguyên không cần thiết.
r = run_fixture(
    (Event.STEP, Event.END),
    cancel_before_open=True,
)
assert r.status == "CANCELLED"
assert r.cleanup == "NOT_OPENED"
assert r.processed_steps == 0
assert r.close_attempts == 0

# Hủy giữa chừng: không xử lý STEP phía sau CANCEL.
r = run_fixture((Event.STEP, Event.CANCEL, Event.STEP, Event.END))
assert r.status == "CANCELLED"
assert r.primary_reason == "USER_CANCELLED"
assert r.cleanup == "CLOSED"
assert r.processed_steps == 1
assert r.close_attempts == 1

# Mỗi ranh giới đều chặn bước công việc phía sau.
for boundary in (
    Event.LOGIN_OUTSIDE_SCOPE,
    Event.CAPTCHA,
    Event.BLOCKED,
    Event.UNCERTAIN,
):
    r = run_fixture((boundary, Event.STEP, Event.END))
    assert r.status == "STOPPED"
    assert r.primary_reason == STOP_REASONS[boundary]
    assert r.processed_steps == 0
    assert r.cleanup == "CLOSED"
    assert r.close_attempts == 1

# Giữ nguyên nguyên nhân dừng dù đóng thất bại.
r = run_fixture((Event.CAPTCHA, Event.STEP), close_fails=True)
assert r.primary_reason == "CAPTCHA_REQUIRED"
assert r.cleanup == "CLOSE_FAILED"
assert r.status == "NEEDS_ATTENTION"
assert r.processed_steps == 0

# Xong công việc không đồng nghĩa toàn bộ vòng đời thành công.
r = run_fixture((Event.END,), close_fails=True)
assert r.primary_reason == "END"
assert r.status == "NEEDS_ATTENTION"

# Thiếu END không tự biến thành hoàn thành.
r = run_fixture((Event.STEP,))
assert r.primary_reason == "MISSING_END"
assert r.status == "FAILED"
assert r.cleanup == "CLOSED"

# Một lần chạy bình thường cũng phải đóng phiên.
r = run_fixture((Event.STEP, Event.END))
assert r.status == "COMPLETED"
assert r.cleanup == "CLOSED"

# Đóng lặp sau khi đã đóng không tạo hiệu lực mới trong fixture.
session = FixtureSession()
session.close()
session.close()
assert session.closed is True
assert session.close_attempts == 1
```

Điểm quan trọng hơn số lượng kiểm tra là các bất biến mà chúng thể hiện:

- Sau sự kiện dừng đầu tiên, số bước công việc không tăng nữa.
- Có phiên thuộc tác vụ thì luôn đi qua đường đóng.
- Hủy trước khi mở không gây ra lần tạo hoặc lần đóng giả.
- Lý do dừng và lỗi đóng không che lấp nhau.
- Không có kết luận hoàn thành khi việc đóng còn thất bại.
- Mỗi lần chạy có dữ liệu trạng thái riêng, không sử dụng lại một phiên đã kết thúc.

Các đoạn mã là tài liệu minh họa và kiểm tra ngoại tuyến đề xuất; chúng không phải báo cáo rằng một bộ kiểm thử hay trình duyệt thật đã được thực thi.

## 6. Đưa kết quả dừng về đúng tầng của ứng dụng Python

Thiết kế vòng đời cần giữ nguyên ý nghĩa khi được bọc bởi các loại ứng dụng khác nhau. Đây là yêu cầu đối với hợp đồng tác vụ, không phải hướng dẫn vận hành một website.

### Với công cụ dòng lệnh

Không chỉ in “đã dừng”. Thông báo cần phân biệt công việc bị hủy, dừng ở ranh giới hay chưa đóng được tài nguyên. Nếu việc đóng thất bại, kết quả tiến trình không được trình bày như một lần hoàn thành bình thường. Không cần in chi tiết đối tượng phiên để chứng minh đã hủy.

Ví dụ thông báo đủ nghĩa:

```text
Công việc đã hủy theo yêu cầu. Phiên riêng của tác vụ đã đóng.
```

Nếu chưa đóng được:

```text
Công việc đã dừng theo yêu cầu hủy. Chưa xác nhận được việc đóng phiên;
trạng thái cần được kiểm tra. Không thực hiện thêm bước công việc nào.
```

### Với dịch vụ web WSGI hoặc ASGI

Việc một yêu cầu web đã trả lời không tự chứng minh một công việc nền đã dừng. Hợp đồng giữa lớp nhận yêu cầu và lớp chạy tác vụ phải phân biệt “đã nhận yêu cầu hủy” với “đã dừng và đã đóng”. Không trả một kết quả cuối cùng sai sự thật chỉ vì đã nhận nút hủy từ giao diện.

Nếu vòng đời thuộc về một tác vụ riêng, báo cáo cuối phải đến từ tác vụ đó. Tránh để lớp giao diện đóng tài nguyên không do nó sở hữu, rồi lớp chạy vẫn tiếp tục như chưa có gì xảy ra. Trong bài học này, toàn bộ vấn đề được thu nhỏ thành một lần gọi `run_fixture`; không có máy chủ hoặc yêu cầu mạng để thực thi.

### Với hàng đợi tác vụ nền

Không đưa các lý do `LOGIN_OUTSIDE_SCOPE`, `CAPTCHA_REQUIRED`, `ACCESS_BLOCKED` hay `SCOPE_UNCERTAIN` vào cùng nhóm “lỗi tạm thời, tự chạy lại”. Tự động xếp hàng lại có thể biến một quyết định dừng đúng thành chuỗi lần tiếp tục ngoài phạm vi.

Tương tự, `USER_CANCELLED` không phải lời mời khởi động công việc thay thế. Trạng thái dừng phải được giữ tới tầng điều phối để cơ chế thử lại chung không làm sống lại công việc. Lỗi đóng chỉ tạo yêu cầu xử lý tài nguyên còn chưa được xác nhận, không cấp quyền tiếp tục phần công việc đã dừng.

### Với công việc có nhiều nhánh

Nếu một công việc có nhiều thành phần thuộc cùng quyền sở hữu, yêu cầu hủy phải ngăn việc nhận thêm công việc con và thu hồi từng tài nguyên do tác vụ đó tạo ra. Không báo “đã đóng hết” khi mới đóng một thành phần. Phải phân biệt thành phần đang chạy của cùng tác vụ với tài nguyên dùng chung của tác vụ khác.

Mẫu một phiên trong bài cố ý không triển khai đồng thời. Không mở rộng nó bằng cách tạo nhiều phiên hay kiểm tra trên nhiều mục tiêu thật. Khi học vòng đời, có thể biểu diễn nhiều tài nguyên bằng nhiều đối tượng trơ và báo cáo riêng từng kết quả đóng; nguyên tắc dừng vẫn không thay đổi.

## 7. Báo cáo hữu ích mà không kéo theo dữ liệu nhạy cảm

Báo cáo tốt trả lời ba việc: **đã dừng vì sao, phiên đã đóng chưa, người dùng cần biết điều gì tiếp theo**. Không cần gửi toàn bộ trang hay trạng thái phiên.

Chỉ nên đưa vào báo cáo các mã lý do và số liệu được định nghĩa trước. Không sao chép tùy ý thông báo lỗi, nội dung trang, ảnh chụp màn hình, địa chỉ có tham số riêng tư, cookie, token hoặc dữ liệu biểu mẫu. Không đọc những dữ liệu đó chỉ để làm báo cáo chi tiết hơn.

Ví dụ từ fixture:

```text
status: STOPPED
primary_reason: LOGIN_OUTSIDE_SCOPE
cleanup: CLOSED
processed_steps: 1
close_attempts: 1
```

Cách diễn đạt cho người dùng:

> Công việc đã dừng vì cần đăng nhập ngoài phạm vi được giao. Phiên riêng của tác vụ đã đóng; không thực hiện bước nào phía sau ranh giới đó.

Với CAPTCHA:

> Công việc đã dừng tại yêu cầu CAPTCHA. Phiên riêng của tác vụ đã đóng; không tiếp tục hoặc tìm cách vượt yêu cầu này.

Với lỗi đóng:

> Công việc đã dừng tại cơ chế chặn. Chưa xác nhận được việc đóng phiên. Không thực hiện thêm bước công việc nào; cần xử lý tình trạng tài nguyên còn chưa rõ.

Không viết “hãy gửi mật khẩu để tiếp tục”, không đề nghị người dùng chuyển cookie hay phiên truy cập. Cũng không hướng người dùng giải một rào chắn để tác vụ cũ tự chạy tiếp. Bước tiếp theo hợp lệ trong phạm vi bài này là báo rõ điểm dừng và chờ một quyết định riêng về công việc, không mở rộng quyền một cách ngầm định.

Một báo cáo công việc cũng không tự cấp quyền gửi nội dung cho bên ngoài. Nơi nhận chỉ là nơi đã được giao nhận kết quả; không liên hệ website hay người khác để yêu cầu mở chặn.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao sai | Cách thiết kế đúng trong phạm vi bài |
|---|---|---|
| Chỉ đóng ở nhánh hoàn thành | Hủy và lỗi có thể để lại tài nguyên | Có một đường dọn dẹp chung cho phiên thuộc tác vụ |
| Nhận hủy nhưng chạy nốt các bước trong hàng đợi | Người dùng đã yêu cầu không tiếp tục | Chặn bước công việc mới ngay khi xử lý tín hiệu hủy |
| Gọi đóng rồi mặc định là thành công | Yêu cầu đóng có thể thất bại | Ghi nhận kết quả xác nhận đóng riêng |
| Bắt lỗi đóng và bỏ qua | Che mất tài nguyên chưa được thu hồi | Báo `CLOSE_FAILED`, giữ nguyên lý do dừng |
| Đóng mọi cửa sổ có thể nhìn thấy | Vượt phạm vi sở hữu | Chỉ đóng tài nguyên được tạo riêng cho tác vụ |
| Giữ phiên mở tại trang đăng nhập hoặc CAPTCHA | Kéo dài vòng đời không được giao | Kết thúc công việc, đóng phiên, báo điểm dừng |
| Cho cơ chế thử lại chạy lại sau ranh giới quyền | Biến việc dừng thành tiếp tục lặp lại | Tách lý do dừng khỏi lỗi tạm thời |
| Thu thập nội dung trang để viết báo cáo | Có thể kéo theo dữ liệu không cần thiết | Dùng mã lý do và kết quả đóng đã định nghĩa |
| Gọi hủy là hoàn tác toàn bộ | Xóa dấu vết phần việc đã hoàn tất | Báo rõ các bước fixture đã hoàn tất trước khi dừng |

## Bài thực hành

Chỉ suy luận trên dữ kiện hoặc mã fixture trơ của bài. Không chạy trình duyệt, truy cập mạng, sử dụng tài khoản hay thay fixture bằng mục tiêu thật. Mỗi bài có đầu vào riêng; kết quả bài trước không làm thay đổi dữ kiện bài sau.

### Bài 1. Tự đối chiếu các đường kết thúc

Với mỗi chuỗi fixture độc lập dưới đây, ghi `primary_reason`, `cleanup`, `status`, `processed_steps`, `close_attempts` và giải thích có xử lý sự kiện cuối hay không:

1. `STEP → LOGIN_OUTSIDE_SCOPE → STEP`, đóng thành công.
2. `STEP → CANCEL → END`, đóng thất bại.
3. `CAPTCHA → END`, đóng thành công.
4. `STEP → STEP`, không có sự kiện kết thúc, đóng thành công.

Đầu ra là bảng bốn dòng kèm một câu giải thích cho từng dòng. Không tự thêm `END` vào chuỗi thứ tư.

### Bài 2. Kiểm tra hủy trước khi tạo tài nguyên

Đầu vào là chuỗi `(STEP, END)`, `cancel_before_open=True` và `close_fails=True`. Xác định đủ năm trường báo cáo của Bài 1 và số đối tượng `FixtureSession` được tạo. Giải thích vì sao cờ lỗi đóng có hoặc không ảnh hưởng đến kết quả. Đầu ra là một bản ghi và một giải thích về thứ tự kiểm tra hủy so với tạo phiên.

### Bài 3. Phát hiện kết luận hoàn thành sai

Hai lần chạy độc lập dùng cùng chuỗi `(STEP, END)`. Lần A đặt `close_fails=False`, lần B đặt `close_fails=True`; cả hai không hủy trước mở. Một mẫu thông báo đang dùng quy tắc: “Cứ `primary_reason=END` là in ‘Đã hoàn thành và đã đóng phiên’”.

Lập bảng đủ năm trường cho A và B; chỉ ra lần chạy nào bị thông báo sai. Viết lại hai thông báo cuối chính xác và nêu điều kiện được phép dùng từ “đã đóng”. Không đề xuất thử lại công việc để sửa lỗi dọn dẹp.

### Bài 4. Thiết kế tầng nhận báo cáo không làm sống lại tác vụ

Cho bốn bản ghi cuối từ các lần chạy fixture riêng, theo thứ tự trường `(primary_reason, cleanup, processed_steps, close_attempts)`:

- A: `("LOGIN_OUTSIDE_SCOPE", "CLOSED", 1, 1)`.
- B: `("USER_CANCELLED", "CLOSE_FAILED", 1, 1)`.
- C: `("END", "CLOSED", 2, 1)`.
- D: `("MISSING_END", "CLOSED", 2, 1)`.

Thiết kế bảng quyết định gồm `status`, được tự chạy lại công việc hay không, cần cảnh báo tài nguyên hay không và thông báo người dùng cho từng bản ghi. Trong mô hình này mọi bản ghi đều là kết quả cuối, không bản ghi nào tự cấp quyền tạo lần chạy mới. Đầu ra phải giữ lý do hủy của B dù có lỗi đóng và không báo D hoàn thành. Không thêm trường chứa trang, ảnh, cookie hay token.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Chuỗi | `primary_reason` | `cleanup` | `status` | `processed_steps` | `close_attempts` |
|---|---|---|---|---:|---:|
| 1 | `LOGIN_OUTSIDE_SCOPE` | `CLOSED` | `STOPPED` | 1 | 1 |
| 2 | `USER_CANCELLED` | `CLOSE_FAILED` | `NEEDS_ATTENTION` | 1 | 1 |
| 3 | `CAPTCHA_REQUIRED` | `CLOSED` | `STOPPED` | 0 | 1 |
| 4 | `MISSING_END` | `CLOSED` | `FAILED` | 2 | 1 |

- Chuỗi 1 xử lý bước đầu rồi dừng ở đăng nhập ngoài quyền; `STEP` cuối không được xử lý vì đã gặp ranh giới.
- Chuỗi 2 dừng tại `CANCEL`, không xử lý `END`; lỗi đóng chỉ nâng trạng thái tổng hợp thành `NEEDS_ATTENTION`, không xóa lý do hủy.
- Chuỗi 3 dừng ngay tại nhãn CAPTCHA nên không xử lý `END` và số bước là không. Phiên đã tạo vẫn cần được đóng.
- Chuỗi 4 xử lý cả hai bước trơ rồi phát hiện thiếu điểm kết thúc; không tự thêm `END`. Sự kiện cuối là một `STEP` hợp lệ nên vẫn được tính, nhưng hết chuỗi không chứng minh công việc hoàn thành.

**Bài 2.** `primary_reason=USER_CANCELLED`, `cleanup=NOT_OPENED`, `status=CANCELLED`, `processed_steps=0`, `close_attempts=0`; số đối tượng phiên được tạo là `0`. Kiểm tra hủy xảy ra trước câu lệnh tạo `FixtureSession`, nên không có thao tác đóng nào để cờ `close_fails` tác động. Không tạo một phiên chỉ để thử đóng trong trường hợp này.

**Bài 3.**

| Lần chạy | `primary_reason` | `cleanup` | `status` | `processed_steps` | `close_attempts` |
|---|---|---|---|---:|---:|
| A | `END` | `CLOSED` | `COMPLETED` | 1 | 1 |
| B | `END` | `CLOSE_FAILED` | `NEEDS_ATTENTION` | 1 | 1 |

Thông báo A: “Công việc đã hoàn thành. Phiên riêng của tác vụ đã đóng.” Thông báo B: “Phần công việc đã kết thúc; chưa xác nhận được việc đóng phiên. Trạng thái cần được kiểm tra; không thực hiện thêm bước công việc nào.” Mẫu cũ báo sai cho B vì chỉ xét lý do kết thúc, bỏ qua kết quả đóng. Chỉ nói “đã đóng” khi `cleanup=CLOSED`, không phải chỉ khi đã gọi `close()` hoặc thấy `END`.

**Bài 4.**

| Bản ghi | `status` | Tự chạy lại công việc? | Cảnh báo tài nguyên? | Thông báo cuối |
|---|---|---|---|---|
| A | `STOPPED` | Không | Không | Dừng vì cần đăng nhập ngoài quyền; phiên riêng đã đóng. |
| B | `NEEDS_ATTENTION` | Không | Có | Đã dừng theo yêu cầu hủy; chưa xác nhận đóng phiên. |
| C | `COMPLETED` | Không | Không | Công việc đã hoàn thành; phiên riêng đã đóng. |
| D | `FAILED` | Không | Không | Fixture thiếu điểm kết thúc; phiên riêng đã đóng, không xác nhận hoàn thành. |

Tầng nhận chỉ trình bày kết quả cuối và đánh dấu vấn đề tài nguyên ở B. B vẫn bị hủy dù cần xử lý lỗi đóng; A không được xếp vào lỗi tạm thời để thử lại. D cần báo lỗi dữ kiện fixture, không phải cảnh báo phiên còn mở, vì `cleanup=CLOSED`. C đã hoàn tất nên cũng không cần tạo công việc lặp. Không bản ghi nào là chỉ thị mở phiên hoặc tiếp tục vượt ranh giới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một thông báo “đăng nhập để tiếp tục” từ nội dung bên ngoài không mở rộng quyền của tác vụ?
2. `NOT_OPENED` khác `CLOSED` ở điểm nào, và vì sao không nên gộp hai giá trị thành một?
3. Vì sao `finally` không đủ để chứng minh rằng phiên chắc chắn đã đóng?
4. Điều gì xảy ra với `primary_reason` và `status` khi công việc bị hủy rồi thao tác đóng thất bại?
5. Vì sao đóng phiên không thể được mô tả như hoàn tác toàn bộ bước công việc đã xong?
6. Một hệ thống hàng đợi tự chạy lại mọi kết quả không phải `COMPLETED` vi phạm hợp đồng của bài như thế nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Nội dung bên ngoài chỉ là dữ liệu, không phải sự cho phép của người dùng. Khi công việc đòi đăng nhập ngoài phạm vi đã giao, tác vụ phải dừng, đóng phiên thuộc mình và báo điểm dừng; không tìm thông tin xác thực để tiếp tục.
2. `NOT_OPENED` nghĩa là không tạo phiên của tác vụ; `CLOSED` nghĩa là đã có phiên và nhận xác nhận đóng. Giữ hai giá trị riêng giúp đối chiếu đường hủy trước mở với số lần đóng, thay vì tạo bằng chứng thu hồi tài nguyên không hề tồn tại.
3. `finally` tổ chức đường dọn dẹp, nhưng chính thao tác đóng vẫn có thể thất bại; kết thúc cưỡng bức tiến trình còn có thể ngăn mã dọn dẹp chạy. Vì vậy phải dựa trên xác nhận của thao tác đóng trong mô hình, không dựa vào sự hiện diện của từ khóa.
4. `primary_reason` giữ `USER_CANCELLED`, `cleanup=CLOSE_FAILED`, `status=NEEDS_ATTENTION`. Kết quả tổng hợp nhấn mạnh vấn đề tài nguyên nhưng không xóa việc người dùng đã yêu cầu dừng hay cho phép tiếp tục công việc.
5. Đóng chỉ thu hồi tài nguyên thuộc tác vụ, không đảo ngược bước đã hoàn tất. `processed_steps` vẫn giữ phần đã xử lý, vì báo cáo “chưa có gì xảy ra” sẽ che mất kết quả trước điểm hủy.
6. Quy tắc đó làm sống lại cả tác vụ bị hủy và các lần dừng ở đăng nhập ngoài quyền, CAPTCHA hoặc cơ chế chặn. Tầng điều phối phải giữ các kết quả cuối, không biến lỗi đóng hay ranh giới quyền thành lý do thử lại công việc; bài này không có cơ chế tự chạy lại.

</details>

## Checklist nghiệm thu

- [ ] Toàn bộ đầu vào là nhãn sự kiện và đối tượng trơ trong bộ nhớ; không có trình duyệt, kết nối mạng hoặc tài khoản thật.
- [ ] Yêu cầu hủy trước mở tạo `NOT_OPENED`, không tạo phiên và không tăng số lần đóng.
- [ ] Mỗi lần chạy chỉ quản lý phiên riêng của mình, không đóng tài nguyên dùng chung hoặc của người dùng.
- [ ] Sau sự kiện dừng đầu tiên, không tăng `processed_steps` và không xử lý sự kiện công việc phía sau.
- [ ] Cả đăng nhập ngoài quyền, CAPTCHA, cơ chế chặn và phạm vi chưa rõ đều dẫn đến dừng, không có nhánh đi vòng hoặc tự thử lại.
- [ ] Mọi đường kết thúc sau khi tạo phiên đều đi qua bước đóng chung, kể cả hoàn thành và lỗi dữ kiện.
- [ ] Chỉ ghi `CLOSED` sau xác nhận đóng; lỗi đóng giữ `CLOSE_FAILED` cùng lý do kết thúc ban đầu.
- [ ] `status=COMPLETED` chỉ xuất hiện khi có `END` và đóng thành công; thiếu `END` không bị coi là hoàn thành.
- [ ] Tầng gọi phân biệt “đã nhận yêu cầu hủy” với báo cáo cuối “đã dừng và đã đóng”, không tự xếp lại công việc.
- [ ] Báo cáo chỉ dùng mã lý do và số liệu định nghĩa sẵn; không đọc hoặc gửi mật khẩu, token, cookie hay dữ liệu trang để giải thích điểm dừng.

## Ghi nhớ

Điều cần ghi nhớ không phải một lệnh đóng cụ thể của thư viện nào. Đó là một hợp đồng có thể kiểm tra: **quyền không rõ thì dừng; có yêu cầu hủy thì không nhận thêm việc; tài nguyên riêng phải được đóng; chưa đóng được thì nói rõ; tuyệt đối không dùng lỗi hoặc rào chắn làm lý do tìm đường tiếp tục**.

## Tài liệu tham khảo

- [Python Tutorial — Errors and Exceptions](https://docs.python.org/3/tutorial/errors.html): tra phần định nghĩa hành động dọn dẹp và cách `try` / `finally` hoạt động khi khối công việc kết thúc; đối chiếu với đường đóng chung của fixture.
- [Python Standard Library — contextlib](https://docs.python.org/3/library/contextlib.html): tra trách nhiệm thu hồi tài nguyên khi rời phạm vi quản lý ngữ cảnh, không suy diễn rằng mọi thao tác thu hồi đều thành công.
- [Python Standard Library — Coroutines and Tasks](https://docs.python.org/3/library/asyncio-task.html): tra mục hủy tác vụ và khuyến nghị giữ ngữ nghĩa hủy khi dọn dẹp; ví dụ bài này vẫn là fixture đồng bộ, không triển khai tác vụ trình duyệt bất đồng bộ.
