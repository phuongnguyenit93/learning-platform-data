# Thêm kiểm thử hồi quy phát hiện lại từng lỗi và kiểm tra timeout, cancellation cùng việc dọn dẹp sau thất bại

> **Trọng tâm bài học:** Chuyển lỗi vận hành đã xác định thành hợp đồng hồi quy kiểm tra được cả kết quả, tín hiệu kết thúc và nghĩa vụ đóng phiên. **Nguyên tắc cốt lõi:** Điều khiển điểm quyết định bằng đồng hồ giả và tài nguyên giả, giữ timeout khác cancellation, đồng thời không để lỗi dọn dẹp che mất lỗi chính.

## Mục tiêu học tập

- Lập ánh xạ giữa từng lỗi Q-01–Q-04 và assertion bảo vệ trong tám ca R01–R08.
- Tính deadline và ngân sách còn lại, phân biệt hết hạn trước khi đọc với kết quả đến đúng deadline.
- Phân biệt `TimeoutError`, `CancelledError` và lỗi đọc thông thường bằng kết quả cùng sự kiện kết thúc dự kiến.
- Kiểm chứng tĩnh nghĩa vụ thử đóng phiên đúng một lần và chính sách ưu tiên khi lỗi chính đi kèm lỗi đóng.
- Thiết kế assertion về lần gọi, lần await và thứ tự sự kiện mà không sử dụng thời gian chờ hay tài nguyên thật.
- Phân loại bằng chứng thiết kế với bằng chứng thực thi, tránh suy rộng từ mock sang vòng đời adapter thật.

Một bản sửa sự cố vận hành chưa trở thành kiến thức bền vững nếu lần thay đổi tiếp theo có thể đưa cùng lỗi trở lại mà không ai nhận ra. Kiểm thử hồi quy chuyển kết luận chẩn đoán thành một hợp đồng có thể kiểm tra: đầu vào nào, điểm thất bại nào, kết quả nào được phép và tài nguyên nào phải được trả lại.

Trong phát triển ứng dụng Python, hợp đồng này cần theo hành vi qua cả ba đường kết thúc: thành công, thất bại và bị hủy. Một kiểm thử chỉ nhìn giá trị trả về sẽ bỏ qua trường hợp kết quả đúng nhưng phiên làm việc chưa được đóng; một kiểm thử chỉ thấy ngoại lệ cũng có thể bỏ qua việc tín hiệu hủy đã bị đổi thành lỗi thông thường.

Bài học dùng một ứng dụng quản lý công việc và câu trích dẫn do nhóm phát triển sở hữu. Mọi dữ liệu đều giả lập, mọi tài nguyên đều là mock trong bộ nhớ. Các đoạn mã là **bản thiết kế kiểm thử tĩnh, chưa được thực thi**. Phạm vi chỉ có tám ca cố định bên dưới; không mở kết nối, không khởi động dịch vụ, không tạo tải và không chờ thời gian thật.

## 1. Từ kết luận sự cố đến hợp đồng hồi quy

### 1.1. Không giữ nguyên toàn bộ hoàn cảnh vận hành

Sau khi chẩn đoán một lỗi thông thường, hãy giữ điều kiện nhỏ nhất quyết định hành vi, thay vì giữ toàn bộ cấu hình triển khai. Ví dụ, để kiểm tra ứng dụng từ chối kết quả đến muộn, cần biết deadline và thời điểm kết quả được quan sát; không cần một máy chủ từ xa thật sự phản hồi chậm.

Một bản ghi thiết kế hữu ích gồm:

- **Hành vi sai:** mô tả điều người gọi quan sát được, không chỉ tên dòng mã.
- **Nguyên nhân đã xác định:** nhánh điều khiển hoặc giả định nào sai.
- **Hợp đồng đúng:** giá trị, ngoại lệ, trạng thái và nghĩa vụ dọn dẹp.
- **Điểm điều khiển:** đồng hồ giả hoặc hành vi mock quyết định điều kiện.
- **Bằng chứng dự kiến:** assertion cụ thể nào phân biệt đúng với sai.
- **Giới hạn:** kiểm thử này không chứng minh điều gì.

Các mã lỗi trong bài là mã học tập, không phải hồ sơ sự cố thực tế:

| Mã học tập | Lỗi tính đúng đắn cần ngăn quay lại | Bằng chứng thiết kế |
| --- | --- | --- |
| Q-01 | Cấp lại toàn bộ ngân sách sau bước chuẩn bị hoặc chấp nhận kết quả tại deadline | R01 kiểm tra ngân sách còn lại; R02 và R03 kiểm tra biên hết hạn |
| Q-02 | Biến tín hiệu hủy thành chuỗi rỗng hoặc một lỗi thông thường | R05 giữ nguyên đối tượng `CancelledError` và không ghi thành công |
| Q-03 | Quên đóng phiên khi tác vụ thất bại | R04, R05, R06 kiểm tra đúng một lần gọi đóng |
| Q-04 | Lỗi đóng phiên che mất tín hiệu hủy ban đầu hoặc bị coi là thành công | R07 và R08 kiểm tra chính sách ưu tiên lỗi |

Mỗi lỗi phải dẫn tới một assertion có ý nghĩa. Chỉ thêm tên kiểm thử chứa mã sự cố nhưng không kiểm tra hợp đồng tương ứng thì chưa tạo được hàng rào hồi quy.

### 1.2. Xác định chủ sở hữu và phạm vi ngân sách

Thao tác `read_task_quote` lấy một câu trích dẫn dành cho công việc `task-17`. Nó sở hữu một phiên đọc được cấp riêng cho lời gọi và phải thử đóng phiên đúng một lần sau khi nhận phiên. Nó không lưu thay đổi vào cơ sở dữ liệu, không gửi thông báo và không tạo tác vụ nền.

Quy ước của ví dụ:

1. Ngân sách là **5,0 giây logic**, tính từ trước bước lấy phiên. Đồng hồ bắt đầu ở `100,0`; deadline là `105,0`.
2. Chỉ chấp nhận kết quả khi thời điểm kiểm tra sau `await` **nhỏ hơn** deadline. Bằng deadline đã là hết hạn.
3. Trước khi đọc, truyền phần ngân sách còn lại vào cổng `fetch`, không cấp lại đủ 5 giây.
4. Nếu ngân sách đã hết trước `fetch`, không gọi `fetch`.
5. `TimeoutError`, lỗi đọc thông thường và `CancelledError` phải truyền ra ngoài. Không trả kết quả dự phòng trong ví dụ này.
6. Thành công chỉ được công bố khi đã có kết quả hợp lệ và thao tác đóng phiên không báo lỗi.
7. Nếu đã có lỗi chính, lỗi đóng thông thường được ghi nhận riêng và không thay lỗi chính. Nếu chưa có lỗi chính, lỗi đóng trở thành `QuoteCleanupError`.

Ngân sách này quyết định **việc chấp nhận kết quả**, không cam kết toàn bộ lời gọi, gồm dọn dẹp, sẽ kết thúc chính xác trong 5 giây. Thời hạn chờ I/O và chính sách đóng tài nguyên thực tế thuộc hợp đồng của adapter, không được chứng minh bằng mock.

Luồng dưới đây chỉ mô tả phạm vi factory đã trả phiên và `close()` đồng bộ của ví dụ. Hộp quyết định cuối áp dụng chính sách lỗi, không khẳng định đóng tài nguyên thật thành công.

```mermaid
flowchart TD
    A["Tính deadline một lần từ đồng hồ giả"] --> B["Nhận quyền sở hữu phiên giả"]
    B --> C{"Ngân sách còn lại lớn hơn 0?"}
    C -->|Không, bỏ qua fetch| D["Giữ lỗi chính TimeoutError"]
    C -->|Có| E["Await fetch với ngân sách còn lại"]
    E -->|Trả câu| F{"Thời điểm nhận nhỏ hơn deadline?"}
    F -->|Có| G["Giữ kết quả hợp lệ tạm thời"]
    F -->|Không| D
    E -->|Ném ngoại lệ| H["Giữ lỗi chính và phân loại kết thúc"]
    D --> I["Thử close đúng một lần"]
    G --> I
    H --> I
    I --> J{"Close báo lỗi thông thường?"}
    J -->|Không| K["Trả câu hoặc ném lại lỗi chính"]
    J -->|Có| L["Ghi cleanup.failed"]
    L --> M{"Đã có lỗi chính?"}
    M -->|Có| N["Ném lại lỗi chính, không đổi kết thúc"]
    M -->|Không| O["Ném QuoteCleanupError, kết thúc cleanup_error"]
```

## 2. Phân biệt timeout, cancellation và cleanup

### 2.1. Timeout không đồng nghĩa với cancellation từ bên ngoài

Ở Python 3.12, `asyncio.timeout()` dùng cancellation bên trong rồi chuyển thành `TimeoutError` khi rời context manager; việc bắt lỗi timeout đó đặt bên ngoài context. Cơ chế này có từ Python 3.11. Timeout là cơ chế hợp tác với event loop, không phải cách cưỡng bức dừng mọi đoạn mã đang chạy. [Tài liệu chính thức về timeout](https://docs.python.org/3.12/library/asyncio-task.html#timeouts).

Trong bài, `fetch(..., timeout_s=...)` là một **cổng phụ thuộc**, chưa phải một timer. Mock có thể báo `TimeoutError` để kiểm tra phản ứng của tầng ứng dụng, nhưng điều đó không chứng minh timer của adapter hoạt động. Việc tính `deadline` cũng không tự ngắt được một `await`; nó chỉ giúp tính ngân sách và từ chối kết quả muộn sau khi quyền điều khiển quay lại.

`asyncio.CancelledError` kế thừa `BaseException`, không phải `Exception`, từ Python 3.8. Khi bắt để dọn dẹp hoặc bổ sung dấu vết, thông thường phải ném lại. [Tài liệu chính thức về ngoại lệ asyncio](https://docs.python.org/3.12/library/asyncio-exceptions.html#asyncio.CancelledError).

Ứng dụng vì thế không nên đồng nhất ba kết thúc sau:

| Kết thúc | Ý nghĩa trong hợp đồng bài học | Kết quả quan sát |
| --- | --- | --- |
| Timeout | Ngân sách hết hoặc cổng đọc báo hết thời gian | `TimeoutError`, kết thúc `timeout` |
| Cancellation | Người gọi không còn yêu cầu tiếp tục thao tác | Cùng đối tượng `CancelledError`, kết thúc `cancelled` |
| Lỗi đọc | Cổng đọc báo lỗi tính đúng đắn thông thường | Cùng ngoại lệ ban đầu, kết thúc `error` |

### 2.2. Dọn dẹp là nghĩa vụ có thể thất bại

`finally` vẫn được thực hiện khi rời `try` do ngoại lệ. Tuy nhiên, một ngoại lệ mới trong `finally` có thể trở thành ngoại lệ truyền ra ngoài; `return` trong `finally` còn có thể làm mất ngoại lệ đang chờ. Do đó cần thiết kế rõ chính sách lỗi khi đóng phiên. [Quy tắc ngôn ngữ cho `finally`](https://docs.python.org/3.12/reference/compound_stmts.html#finally-clause).

Phân biệt ba khẳng định:

- **Đã thử đóng:** phương thức `close()` được gọi đúng một lần.
- **Lệnh đóng không báo lỗi:** lời gọi mock `close()` trả về bình thường.
- **Tài nguyên thật đã được giải phóng:** cần bằng chứng từ adapter hoặc tài nguyên tương ứng, ngoài phạm vi bài.

Không dùng assertion về mock để suy ra socket, phiên cơ sở dữ liệu hay transaction thật đã biến mất. Trong bài, dấu vết `session.closed` chỉ biểu thị lời gọi `close()` đã trả về không lỗi theo hợp đồng của phiên giả.

Nếu đối tượng được mượn từ bên ngoài, hợp đồng có thể yêu cầu trả lại chứ không đóng. Nếu có ghi dữ liệu, còn phải định nghĩa rollback, commit và khả năng thử lại độc lập. Không suy ra các nghĩa vụ đó từ ví dụ chỉ đọc này.

## 3. Ma trận tám ca hữu hạn

Mỗi ca dùng một fixture mới. Không chia sẻ đồng hồ, mock hay danh sách sự kiện giữa các ca. Các con số dưới đây là **giây logic**, không phải thời gian chờ thật.

| Ca | Điều kiện được điều khiển | Kết quả dự kiến | Nghĩa vụ với phiên |
| --- | --- | --- | --- |
| R01 | Lấy phiên làm đồng hồ từ 100 lên 101; đọc trả câu ở 102 | Trả đúng câu; `fetch` nhận `timeout_s=4.0`; kết thúc `ok` | Đóng một lần, không lỗi |
| R02 | Lấy phiên làm đồng hồ từ 100 lên đúng 105 | `TimeoutError`; không gọi `fetch`; kết thúc `timeout` | Đóng một lần, không lỗi |
| R03 | Lấy phiên không đổi giờ; đọc trả câu tại đúng 105 | `TimeoutError`; không chấp nhận câu đến hạn; kết thúc `timeout` | Đóng một lần, không lỗi |
| R04 | Mock đọc ném một `TimeoutError` định sẵn | Giữ nguyên ngoại lệ; kết thúc `timeout` | Đóng một lần, không lỗi |
| R05 | Mock đọc ném một `CancelledError` định sẵn | Giữ nguyên tín hiệu hủy; kết thúc `cancelled` | Đóng một lần, không lỗi |
| R06 | Mock đọc ném một `ValueError` định sẵn | Giữ nguyên lỗi đọc; kết thúc `error` | Đóng một lần, không lỗi |
| R07 | Đọc thành công; mock đóng ném `OSError` | `QuoteCleanupError` có nguyên nhân là lỗi đóng; kết thúc `cleanup_error` | Đã thử đóng một lần; không ghi `session.closed` |
| R08 | Đọc bị hủy; mock đóng cũng ném `OSError` | Vẫn truyền đúng `CancelledError`; ghi thêm lỗi dọn dẹp; kết thúc `cancelled` | Đã thử đóng một lần; không ghi `session.closed` |

R02 và R03 không trùng nhau. R02 bảo vệ quyết định **không bắt đầu một lần đọc đã hết ngân sách**; R03 bảo vệ quyết định **không chấp nhận kết quả muộn**. R04 lại kiểm tra phản ứng khi chính cổng phụ thuộc báo timeout, không phải phép so sánh đồng hồ.

R04 đến R08 không cần tăng đồng hồ giả. Ngoại lệ được chèn trực tiếp vào điểm `await` để cô lập nhánh điều khiển. Vì vậy không diễn giải các ca này thành phép đo thời gian hoặc bằng chứng về lịch thực thi của event loop.

## 4. Sản phẩm mẫu: hợp đồng đọc trích dẫn đầu-cuối

**Kịch bản:** Một lớp ứng dụng do nhóm sở hữu đọc câu trích dẫn cho `task-17`. Đầu vào cố định là `FakeClock(100.0)`, ngân sách `5.0`, một `QuoteSession` giả và bộ ghi sự kiện trong bộ nhớ. Sản phẩm gồm mã ứng dụng ở mục 4, fixture cùng tám ca ở mục 5 và hợp đồng đầu ra dự kiến trong ma trận R01–R08. Các khối mã nối tiếp nhau, không phải các chương trình cần chạy riêng.

**Đầu ra đầu-cuối dự kiến của R01:** Factory trả phiên tại `101.0`; `fetch` nhận `task-17` và `timeout_s=4.0`, trả `Bắt đầu từ một việc nhỏ.` tại `102.0`; `close()` được gọi một lần. Sau đó danh sách sự kiện phải đúng `[('session.closed', 'ok'), ('quote.finished', 'ok')]` và người gọi nhận nguyên câu trích dẫn. Đây là tiêu chí chấp nhận của thiết kế, không phải đầu ra đã quan sát qua thực thi.

**Nhánh biên và ngoại lệ:** R03 có câu trả về tại `105.0` nhưng vẫn phải ném `TimeoutError`; R08 có cả `CancelledError` khi đọc và `OSError` khi đóng nhưng phải giữ tín hiệu hủy ban đầu. Cả hai nhánh vẫn thử đóng phiên đúng một lần, cho thấy đầu ra cần bao gồm nghĩa vụ tài nguyên chứ không chỉ giá trị câu trả về.

Ba lựa chọn thiết kế xuyên suốt là **tiêm đồng hồ** để kiểm soát biên mà không chờ thật, **tiêm cổng phiên có giao diện rõ** để kiểm tra cả call và await, và **tách lỗi chính khỏi lỗi đóng** để chọn đúng kết thúc. Phân tích chi tiết từng lựa chọn nằm ngay sau mã ứng dụng và các ca tương ứng.

### 4.1. Tiêm đồng hồ, không sửa thời gian toàn cục

Deadline dựa trên khoảng thời gian nên dùng nguồn monotonic. `time.monotonic()` không lùi và không bị thay đổi bởi cập nhật đồng hồ hệ thống; chỉ hiệu giữa các lần đọc có ý nghĩa. [Tài liệu `time.monotonic`](https://docs.python.org/3.12/library/time.html#time.monotonic).

Ví dụ tiêm một callable `now`. Đồng hồ giả chỉ đổi khi ca kiểm thử yêu cầu, nên không phụ thuộc tốc độ máy. **Đổi đồng hồ giả này không đổi đồng hồ của event loop** và không tự kích hoạt `asyncio.timeout()`. Không trộn một deadline từ đồng hồ giả với API nhận deadline tuyệt đối của event loop.

Các khối Python sau được đọc theo thứ tự như một bản thảo chung. Không có lệnh chạy hay kết quả thực thi kèm theo.

```python
import asyncio
from collections.abc import Callable


class QuoteCleanupError(RuntimeError):
    pass


class QuoteSession:
    """Cổng minh họa; không có kết nối hoặc triển khai I/O ở đây."""

    async def fetch(self, task_id: str, *, timeout_s: float) -> str:
        raise NotImplementedError

    def close(self) -> None:
        raise NotImplementedError


class FakeClock:
    def __init__(self, value: float = 100.0):
        self.value = value

    def __call__(self) -> float:
        return self.value

    def advance(self, seconds: float) -> None:
        if seconds < 0:
            raise ValueError("fake clock cannot go backwards")
        self.value += seconds
```

Trong mô hình này, factory `open_session` và phương thức `close` đều đồng bộ, tức thời, chỉ thao tác trên đối tượng giả trong bộ nhớ. Factory trả quyền sở hữu một phiên riêng. Đây **không phải** gợi ý đặt kết nối cơ sở dữ liệu đồng bộ vào event loop. Adapter thực có vòng đời khác phải có hợp đồng và kiểm thử riêng.

### 4.2. Giữ kết quả và lỗi độc lập với việc đóng phiên

```python
async def read_task_quote(
    task_id: str,
    *,
    open_session: Callable[[], QuoteSession],
    now: Callable[[], float],
    budget_s: float,
    events: list[tuple[str, str]],
) -> str:
    if budget_s <= 0:
        raise ValueError("budget_s must be positive")

    deadline = now() + budget_s
    session = open_session()
    primary: BaseException | None = None
    outcome = "error"

    try:
        remaining = deadline - now()
        if remaining <= 0:
            raise TimeoutError("quote budget exhausted before fetch")

        quote = await session.fetch(task_id, timeout_s=remaining)

        if now() >= deadline:
            raise TimeoutError("quote arrived at or after deadline")
        outcome = "ok"

    except asyncio.CancelledError as exc:
        primary = exc
        outcome = "cancelled"
        raise
    except TimeoutError as exc:
        primary = exc
        outcome = "timeout"
        raise
    except Exception as exc:
        primary = exc
        outcome = "error"
        raise
    finally:
        try:
            session.close()
        except Exception as cleanup_error:
            events.append(("cleanup.failed", type(cleanup_error).__name__))
            if primary is None:
                events.append(("quote.finished", "cleanup_error"))
                raise QuoteCleanupError("quote session cleanup failed") from cleanup_error
        else:
            events.append(("session.closed", "ok"))

        events.append(("quote.finished", outcome))

    return quote
```

Các quyết định quan trọng:

- `deadline` được tính một lần. Thời gian logic tiêu thụ trong bước lấy phiên làm giảm ngân sách truyền xuống `fetch`.
- Hai phép kiểm tra biên nằm ở hai phía của `await`. Chúng bảo vệ hai nghĩa vụ khác nhau trong R02 và R03.
- Nhánh cancellation chỉ bổ sung trạng thái và ném lại; không đổi thành kết quả thành công, không cấp một lần đọc mới.
- `primary` giữ lỗi chính, kể cả `CancelledError`. Khi đóng phiên báo lỗi thông thường, chính sách ưu tiên không phải đoán từ thứ tự ngoại lệ.
- Không có `return` trong `finally`. Thành công chỉ đến sau khi nhánh dọn dẹp đã hoàn tất không lỗi.
- Khi đóng báo lỗi mà trước đó không có lỗi chính, có đúng một sự kiện kết thúc `cleanup_error`; không có sự kiện kết thúc `ok`.

Giới hạn có chủ đích: tám ca giả định factory đã trả được phiên; chưa bao phủ lỗi hoặc việc cấp phát dở dang bên trong factory. `budget_s` là số hữu hạn dương theo đầu vào đã chọn. Danh sách sự kiện là bộ ghi nhận trong bộ nhớ, không tự báo lỗi. Không có cleanup bất đồng bộ, hủy lặp, thread hay tiến trình con trong mô hình. Không được dùng kết luận của ví dụ để bảo đảm những trường hợp này.

Với cleanup cần `await`, phải thiết kế riêng quyền sở hữu, ngân sách dọn dẹp và xử lý hủy trong lúc dọn dẹp. Không tự coi `shield` hoặc một timeout mới là lời giải chung. Bản thiết kế này cố tình giữ `close()` đồng bộ để chứng minh đúng hợp đồng nhỏ đã nêu, không giả vờ giải quyết toàn bộ vòng đời tài nguyên bất đồng bộ.

## 5. Bản thiết kế kiểm thử với mock có ràng buộc

### 5.1. Fixture cục bộ cho mỗi ca

`create_autospec` với `spec_set=True` giúp mock bám giao diện đã khai báo. Phương thức bất đồng bộ được tạo thành `AsyncMock`; assertion về lần gọi và về lần `await` là hai việc khác nhau. `side_effect` cho phép quy định kết quả hoặc ngoại lệ tại điểm phụ thuộc. [Tài liệu chính thức về mock và AsyncMock](https://docs.python.org/3.12/library/unittest.mock.html#unittest.mock.AsyncMock).

Dưới đây dùng `IsolatedAsyncioTestCase`, lớp hỗ trợ phương thức kiểm thử coroutine của thư viện chuẩn. Đây chỉ là cách biểu diễn các ca; không có runner được gọi trong bài. [Tài liệu `IsolatedAsyncioTestCase`](https://docs.python.org/3.12/library/unittest.html#unittest.IsolatedAsyncioTestCase).

```python
from unittest import IsolatedAsyncioTestCase
from unittest.mock import Mock, create_autospec

TASK_ID = "task-17"
QUOTE = "Bắt đầu từ một việc nhỏ."


class QuoteRegressionDesign(IsolatedAsyncioTestCase):
    def setUp(self):
        self.clock = FakeClock(100.0)
        self.session = create_autospec(
            QuoteSession, instance=True, spec_set=True
        )
        self.session.fetch.return_value = QUOTE
        self.session.close.return_value = None
        self.open_session = Mock(return_value=self.session)
        self.events = []

    async def invoke(self):
        return await read_task_quote(
            TASK_ID,
            open_session=self.open_session,
            now=self.clock,
            budget_s=5.0,
            events=self.events,
        )

    def assert_contract(self, *, remaining, expected_events):
        self.open_session.assert_called_once_with()
        self.session.close.assert_called_once_with()
        if remaining is None:
            self.session.fetch.assert_not_called()
            self.session.fetch.assert_not_awaited()
        else:
            self.session.fetch.assert_called_once_with(
                TASK_ID, timeout_s=remaining
            )
            self.session.fetch.assert_awaited_once_with(
                TASK_ID, timeout_s=remaining
            )
        self.assertEqual(self.events, expected_events)
```

Helper kiểm tra chính xác danh sách sự kiện, không chỉ tìm một dòng có chữ `timeout`. Nhờ vậy một sự kiện thành công thừa hoặc hai sự kiện kết thúc cũng không phù hợp hợp đồng. Helper còn kiểm tra cả số lần gọi lẫn số lần `await`, tránh bỏ sót một lần tạo coroutine nhưng không chờ nó.

### 5.2. R01 đến R03: thành công, hết hạn trước đọc, kết quả tại deadline

Các phương thức dưới đây thuộc lớp `QuoteRegressionDesign` ở trên, giữ nguyên thụt lề trong lớp.

```python
    async def test_r01_success_uses_remaining_budget(self):
        def open_after_one_second():
            self.clock.advance(1.0)
            return self.session

        async def fetch_quote(task_id, *, timeout_s):
            self.clock.advance(1.0)
            return QUOTE

        self.open_session.side_effect = open_after_one_second
        self.session.fetch.side_effect = fetch_quote

        result = await self.invoke()

        self.assertEqual(result, QUOTE)
        self.assertEqual(self.clock(), 102.0)
        self.assert_contract(
            remaining=4.0,
            expected_events=[
                ("session.closed", "ok"),
                ("quote.finished", "ok"),
            ],
        )

    async def test_r02_no_fetch_when_budget_is_already_spent(self):
        def open_at_deadline():
            self.clock.advance(5.0)
            return self.session

        self.open_session.side_effect = open_at_deadline

        with self.assertRaises(TimeoutError):
            await self.invoke()

        self.assertEqual(self.clock(), 105.0)
        self.assert_contract(
            remaining=None,
            expected_events=[
                ("session.closed", "ok"),
                ("quote.finished", "timeout"),
            ],
        )

    async def test_r03_result_at_deadline_is_not_accepted(self):
        async def fetch_at_deadline(task_id, *, timeout_s):
            self.clock.advance(5.0)
            return QUOTE

        self.session.fetch.side_effect = fetch_at_deadline

        with self.assertRaises(TimeoutError):
            await self.invoke()

        self.assertEqual(self.clock(), 105.0)
        self.assert_contract(
            remaining=5.0,
            expected_events=[
                ("session.closed", "ok"),
                ("quote.finished", "timeout"),
            ],
        )
```

Đây là kiểm tra số học và nhánh ứng dụng, không phải mô phỏng độ trễ hệ điều hành. Các mốc 100, 101, 102 và 105 được chọn cố định, không lấy từ ngày giờ hiện tại. Ca R03 kiểm tra đúng dấu `>=`; nếu chỉ dùng `>`, kết quả ở biên sẽ bị chấp nhận sai.

### 5.3. R04 đến R06: ngoại lệ đúng và vẫn thử đóng phiên

```python
    async def test_r04_adapter_timeout_is_preserved(self):
        original = TimeoutError("mock read budget expired")
        self.session.fetch.side_effect = original

        with self.assertRaises(TimeoutError) as caught:
            await self.invoke()

        self.assertIs(caught.exception, original)
        self.assert_contract(
            remaining=5.0,
            expected_events=[
                ("session.closed", "ok"),
                ("quote.finished", "timeout"),
            ],
        )

    async def test_r05_cancellation_is_preserved(self):
        original = asyncio.CancelledError("mock caller cancelled")
        self.session.fetch.side_effect = original

        with self.assertRaises(asyncio.CancelledError) as caught:
            await self.invoke()

        self.assertIs(caught.exception, original)
        self.assert_contract(
            remaining=5.0,
            expected_events=[
                ("session.closed", "ok"),
                ("quote.finished", "cancelled"),
            ],
        )

    async def test_r06_read_error_is_preserved(self):
        original = ValueError("mock quote representation invalid")
        self.session.fetch.side_effect = original

        with self.assertRaises(ValueError) as caught:
            await self.invoke()

        self.assertIs(caught.exception, original)
        self.assert_contract(
            remaining=5.0,
            expected_events=[
                ("session.closed", "ok"),
                ("quote.finished", "error"),
            ],
        )
```

`assertIs` ở đây kiểm tra chính sách cụ thể của ứng dụng mẫu: truyền nguyên đối tượng lỗi. Một ứng dụng có hợp đồng bao lỗi khác phải kiểm tra kiểu lỗi miền và chuỗi nguyên nhân đã thống nhất, không sao chép assertion này máy móc.

R05 chỉ chứng minh cách tầng ứng dụng xử lý `CancelledError` được chèn tại `await fetch`. Nó không chứng minh `Task.cancel()` được giao đúng lúc, tác vụ con đã dừng hay event loop không còn công việc. Không có tác vụ con nào được tạo trong ví dụ này.

### 5.4. R07 và R08: lỗi dọn dẹp không làm sai kết thúc

```python
    async def test_r07_cleanup_error_after_read_is_not_success(self):
        cleanup = OSError("mock close failed")
        self.session.close.side_effect = cleanup

        with self.assertRaises(QuoteCleanupError) as caught:
            await self.invoke()

        self.assertIs(caught.exception.__cause__, cleanup)
        self.assert_contract(
            remaining=5.0,
            expected_events=[
                ("cleanup.failed", "OSError"),
                ("quote.finished", "cleanup_error"),
            ],
        )

    async def test_r08_cleanup_error_does_not_replace_cancellation(self):
        original = asyncio.CancelledError("mock caller cancelled")
        cleanup = OSError("mock close failed")
        self.session.fetch.side_effect = original
        self.session.close.side_effect = cleanup

        with self.assertRaises(asyncio.CancelledError) as caught:
            await self.invoke()

        self.assertIs(caught.exception, original)
        self.assert_contract(
            remaining=5.0,
            expected_events=[
                ("cleanup.failed", "OSError"),
                ("quote.finished", "cancelled"),
            ],
        )
```

R07 ngăn trả về câu trích dẫn như thể mọi việc đều thành công khi đóng phiên báo lỗi. R08 ngăn chiều ngược lại: một lỗi dọn dẹp không được biến tín hiệu hủy thành `OSError`. Cả hai đều bảo vệ nghĩa vụ thử đóng đúng một lần và giữ thông tin rằng lần đóng đó chưa thành công.

Việc chỉ ghi loại lỗi đóng là đủ cho fixture tổng hợp này. Trong ứng dụng, cần quy ước dữ liệu quan sát phù hợp: mã thao tác, trạng thái kết thúc và loại lỗi; không đưa nội dung công việc, thông tin kết nối hoặc toàn bộ câu trích dẫn vào assertion log khi chúng không cần thiết.

## 6. Bằng chứng dự kiến và cách đọc kết quả đúng mức

### 6.1. Chưa thực thi không được gọi là đã đạt

Tài liệu này cung cấp mã và tiêu chí mong đợi, **không cung cấp báo cáo chạy kiểm thử**. Các bảng và sự kiện minh họa không phải đầu ra đã thu được. Hồ sơ hiện tại nên ghi rõ:

```text
Phạm vi: read_task_quote, tám ca R01–R08 cố định
Dữ liệu: task-17, một câu trích dẫn tổng hợp
Đồng hồ: FakeClock bắt đầu 100.0, ngân sách logic 5.0 giây
Tài nguyên: autospec mock QuoteSession, không có I/O
Bằng chứng hiện có: thiết kế ca và assertion trong tài liệu
Bằng chứng chưa có: kết quả thực thi và xác nhận adapter thật
Trạng thái chuyên môn: bản thiết kế, chưa xác nhận PASS/FAIL
```

Khi đọc một báo cáo kiểm thử trong quy trình phát triển của dự án, đối chiếu nó với đúng phiên bản mã, môi trường Python, cấu hình phụ thuộc và fixture. Một dòng “đã sửa” hoặc một danh sách tên ca không thay được bằng chứng assertion. Trong phạm vi bài học này không tiến hành bước thực thi đó.

### 6.2. Đối chiếu tĩnh với những thay đổi sai có thể xảy ra

Bảng sau là lập luận trên mã và assertion, không phải kết quả sửa mã rồi thử chạy:

| Thay đổi sai giả định | Assertion dự kiến phát hiện | Lý do |
| --- | --- | --- |
| Luôn truyền `timeout_s=5.0` | R01 yêu cầu `timeout_s=4.0` | Một giây logic đã tiêu thụ khi lấy phiên |
| Bỏ kiểm tra trước `fetch` | R02 yêu cầu không gọi và không await `fetch` | Deadline đã đến trước lúc đọc |
| Đổi kiểm tra sau đọc từ `>=` thành `>` | R03 yêu cầu `TimeoutError` tại 105.0 | Kết quả tại deadline không được chấp nhận |
| Bắt hủy rồi trả chuỗi rỗng | R05 yêu cầu chính đối tượng `CancelledError` | Người gọi phải quan sát được việc hủy |
| Chỉ đóng trên đường thành công | R04, R05, R06 yêu cầu `close()` một lần | Các đường thất bại vẫn có quyền sở hữu phiên |
| Để lỗi đóng thay luôn lỗi chính | R08 yêu cầu giữ `CancelledError` | Lỗi dọn dẹp có bằng chứng riêng nhưng không đổi kết thúc chính |
| Bỏ qua lỗi đóng rồi trả kết quả | R07 yêu cầu `QuoteCleanupError` và không có kết thúc `ok` | Cleanup thất bại không phải hoàn tất thành công |

Một ca có thể che chắn nhiều lỗi, nhưng hồ sơ vẫn cần chỉ rõ assertion nào bảo vệ hành vi nào. Độ bao phủ dòng cao không tự chứng minh có kiểm tra cancellation hoặc nghĩa vụ đóng phiên.

### 6.3. Không làm kiểm thử mất ý nghĩa để nó trông ổn định

Những cách nới lỏng dễ che hồi quy:

- Bắt `BaseException` rồi chỉ kiểm tra “có ngoại lệ”, khiến cancellation và lỗi đọc không còn phân biệt.
- Chỉ kiểm tra `close.called`, bỏ qua việc gọi nhiều lần hoặc không đóng đúng phiên đã nhận.
- Chỉ kiểm tra có sự kiện `timeout`, không phát hiện một sự kiện `ok` thừa.
- Dùng `sleep` để chờ vừa đủ lâu hoặc dựa vào tải máy thay vì điều khiển điểm quyết định.
- Mock chính `read_task_quote`, khiến phần cần bảo vệ không được kiểm tra.
- Mặc định mock trả về gì cũng được, làm dữ liệu sai vẫn lọt qua assertion.

Bản thiết kế dùng dữ liệu trả về xác định, mock bám giao diện và danh sách sự kiện chính xác để tránh những chỗ mơ hồ này. Nó không tuyên bố bao phủ mọi trạng thái của hệ thống.

## 7. Đưa hợp đồng vào quy trình phát triển ứng dụng

Trong một dự án Python có CLI, API hoặc worker nền, giữ logic nghiệp vụ và hợp đồng vòng đời ở lớp có thể tiêm phụ thuộc. Lớp tích hợp giao diện chỉ nên chuyển kết quả theo chính sách của dự án; không tự biến hủy thành thành công để dễ hiển thị.

Đối với bản sửa liên quan bài học này, phần mô tả thay đổi nên nối được bốn thứ:

1. **Lỗi tính đúng đắn đã sửa:** ví dụ “kết quả tại deadline bị chấp nhận”.
2. **Hợp đồng được chốt:** tại deadline là hết hạn, không bắt đầu lại ngân sách.
3. **Ca bảo vệ:** R03 và assertion ngoại lệ cùng trạng thái kết thúc.
4. **Giới hạn bằng chứng:** đây là kiểm tra quyết định ứng dụng bằng fake clock; chưa xác nhận timer của adapter.

Phân biệt các lớp bằng chứng trong tài liệu dự án:

| Lớp | Điều có thể kết luận | Điều không được suy ra |
| --- | --- | --- |
| Thiết kế tĩnh trong bài | Các ca và assertion đã biểu diễn hợp đồng dự kiến | Kiểm thử đã chạy thành công |
| Kiểm thử đơn vị với fake/mock, nếu dự án xác nhận riêng | Logic phản ứng đúng với đầu vào phụ thuộc đã quy định | Timer, driver và tài nguyên thật có cùng vòng đời |
| Bằng chứng adapter được dự án quản lý riêng | Hành vi trong phạm vi adapter và cấu hình được ghi nhận | Mọi cấu hình triển khai đều có bảo đảm giống nhau |

Bài học không triển khai lớp adapter hoặc thực hiện phép kiểm tra trên dịch vụ đang hoạt động. Khi đóng gói ứng dụng, hồ sơ phát hành phải giữ sự phân biệt này; không đổi nhãn “bản thiết kế” thành “đã xác minh” chỉ vì mã ví dụ đã được chép vào kho mã.

Quản lý môi trường và phụ thuộc cũng ảnh hưởng cách hiểu kết quả. Các ví dụ viện dẫn API Python 3.12 và chỉ dùng thư viện chuẩn; môi trường dự án có phiên bản khác phải đối chiếu tài liệu đúng phiên bản. Không cần thêm một plugin kiểm thử bất đồng bộ chỉ để biểu diễn các ca minh họa ở đây.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể trong thiết kế này |
| --- | --- | --- |
| Luôn truyền đủ `timeout_s=5.0` sau khi lấy phiên | Tính lại ngân sách ở mỗi bước làm mất phần thời gian đã tiêu thụ; R01 không còn bảo vệ deadline chung | Tính `deadline` một lần trước factory; truyền `deadline - now()` và đối chiếu R01 phải nhận `4.0` |
| Chỉ từ chối khi `now() > deadline` | Bỏ sót dấu bằng khiến kết quả tại `105.0` được nhận dù hợp đồng đã hết hạn | Dùng `now() >= deadline` sau await; giữ assertion `TimeoutError` cùng kết thúc `timeout` của R03 |
| Bắt hủy rồi trả chuỗi rỗng như kết quả bình thường | Trộn cancellation với dữ liệu rỗng khiến người gọi tưởng yêu cầu vẫn hoàn tất | Bắt riêng `asyncio.CancelledError`, đặt kết thúc `cancelled`, rồi dùng `raise`; R05 kiểm tra cùng đối tượng lỗi |
| Chỉ đóng khi đọc thành công | Đặt `close()` sau đường trả kết quả bỏ sót các đường ngoại lệ, vi phạm quyền sở hữu phiên | Đặt lần thử đóng trong `finally`; R04–R06 đều phải xác nhận `close()` đúng một lần |
| Để lỗi đóng thay lỗi chính hoặc dùng `return` trong `finally` | Thứ tự thoát khối có thể làm mất cancellation hay biến thất bại thành thành công | Giữ `primary`, không `return` trong `finally`; R08 giữ lỗi hủy, còn R07 tạo `QuoteCleanupError` khi chưa có lỗi chính |
| Chỉ kiểm tra `fetch.called` hoặc `close.called` | Có gọi không có nghĩa đã await; giá trị boolean cũng không phát hiện gọi lặp | Với `fetch`, kiểm tra cả `assert_called_once_with` và `assert_awaited_once_with`; với `close`, dùng `assert_called_once_with` |
| Mock chính `read_task_quote` rồi coi kết quả đẹp là bằng chứng hồi quy | Logic tính deadline và xử lý lỗi không còn nằm trên đường được kiểm tra | Giữ hàm ứng dụng làm đối tượng cần đọc; chỉ giả lập đồng hồ, factory và `QuoteSession`, rồi đối chiếu chính xác danh sách sự kiện |

## Bài thực hành

Các bài độc lập sau chỉ yêu cầu lập bảng, viết assertion dự kiến hoặc đọc luồng điều khiển từ tám ca cố định. Mỗi bài dùng fixture mới; không chạy mã, không thêm ca thực thi, timer hay tài nguyên thật. Thứ tự đi từ số học ngân sách đến biên, lỗi kép và tổng hợp giới hạn bằng chứng.

1. **Ngân sách R01.** Cho đồng hồ bắt đầu `100.0`, factory tăng `1.0`, mock đọc tăng tiếp `1.0`, ngân sách `5.0`. Lập bảng ba thời điểm, tính deadline và giá trị `timeout_s` truyền xuống. Đầu ra cần có câu trả về cùng danh sách hai sự kiện theo đúng thứ tự.
2. **Quyền sở hữu ở R02.** Cho factory trả phiên tại đúng `105.0`; chưa có lần đọc nào. Lập hợp đồng dự kiến gồm kiểu ngoại lệ, số lần gọi và await `fetch`, số lần gọi `close` cùng danh sách sự kiện. Giải thích vì sao hết ngân sách không cho phép bỏ đóng phiên.
3. **Biên kết quả R03.** Cho factory không tăng giờ, mock đọc trả câu tại `105.0`. Viết tối thiểu hai assertion quan trọng ngoài kiểm tra đồng hồ, kèm đối số `timeout_s` và danh sách sự kiện chính xác. Chỉ ra assertion nào phát hiện việc đổi `>=` thành `>` mà không sửa hay chạy mã.
4. **Hai lỗi ở R08.** Cho `fetch` ném đối tượng `original = asyncio.CancelledError('mock caller cancelled')` và `close` ném `OSError('mock close failed')`. Ghi đối tượng lỗi phải truyền ra, số lần thử đóng, hai sự kiện dự kiến và một sự kiện không được xuất hiện. Giải thích vì sao trả câu dự phòng làm sai hợp đồng.
5. **Tổng hợp hồ sơ từ R01–R08.** Chỉ có bản thiết kế trong bài, không có báo cáo chạy. Viết một bản ghi chấp nhận ngắn gồm: đối tượng và phạm vi tám ca; loại bằng chứng đang có; một kết luận chưa được phép về timer thật; một kết luận chưa được phép về tài nguyên thật. Thêm một dòng ánh xạ Q-04 với các ca và nghĩa vụ chúng bảo vệ.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **R01:** Ba mốc là bắt đầu `100.0`, nhận phiên `101.0`, nhận câu `102.0`; deadline cố định `105.0`. Ngân sách lúc gọi `fetch` là `105.0 - 101.0 = 4.0`. Câu trả về là `Bắt đầu từ một việc nhỏ.`; sự kiện dự kiến là `[('session.closed', 'ok'), ('quote.finished', 'ok')]`. Không truyền `5.0` vì một giây logic đã tiêu thụ trước bước đọc.
2. **R02:** Dự kiến có `TimeoutError`; `fetch` không được gọi và không được await, `close()` được gọi một lần. Có thể biểu diễn nghĩa vụ bằng `fetch.assert_not_called()`, `fetch.assert_not_awaited()` và `close.assert_called_once_with()`. Sự kiện là `[('session.closed', 'ok'), ('quote.finished', 'timeout')]`. Factory đã trả phiên cho thao tác sở hữu; hết ngân sách chỉ ngăn bắt đầu đọc chứ không xóa nghĩa vụ đóng phiên.
3. **R03:** Cần `assertRaises(TimeoutError)` và kiểm tra danh sách sự kiện bằng `[('session.closed', 'ok'), ('quote.finished', 'timeout')]`, không có kết thúc `ok`. `fetch` được gọi và await đúng một lần với `TASK_ID`, `timeout_s=5.0`; `close()` đúng một lần. Nếu đổi thành `>`, giá trị `105.0` sẽ không bị từ chối nên assertion ngoại lệ và assertion kết thúc `timeout` dự kiến đều phân biệt được sai khác đó. Đây là đối chiếu tĩnh, không phải kết quả đã thử thay đổi mã.
4. **R08:** Lỗi truyền ra phải là chính `original`, kiểm tra bằng `assertIs(caught.exception, original)`. Đã thử `close()` một lần; sự kiện là `[('cleanup.failed', 'OSError'), ('quote.finished', 'cancelled')]`. Không được có `('session.closed', 'ok')` hoặc `('quote.finished', 'ok')`, vì đóng đã báo lỗi và yêu cầu đọc đã bị hủy. Trả câu dự phòng làm người gọi hiểu nhầm thao tác vẫn hoàn tất sau yêu cầu hủy.
5. **Hồ sơ tổng hợp:** Đối tượng là `read_task_quote`, tám ca R01–R08 với `task-17`, `FakeClock(100.0)` và phiên mock trong bộ nhớ. Bằng chứng hiện có là thiết kế ca và assertion, chưa có kết quả thực thi nên không ghi PASS/FAIL của bộ kiểm thử. Chưa được kết luận timer của adapter ngắt I/O đúng hạn; chưa được kết luận kết nối hoặc transaction thật được giải phóng, vì ví dụ không có những tài nguyên đó. Q-04 nối với R07 để ngăn coi lỗi đóng là thành công và R08 để ngăn lỗi đóng che tín hiệu hủy; cả hai giữ nghĩa vụ thử đóng một lần.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chọn nguồn monotonic cho ngân sách thay vì lấy giờ lịch? Tăng `FakeClock` có làm timer của event loop hết hạn không?
2. Vì sao một nhánh `except Exception` không thay thế được nhánh xử lý `CancelledError` ở Python 3.12?
3. Với `AsyncMock`, một lần gọi có đủ chứng minh đã có một lần await không? Cần kiểm tra hai mặt này để ngăn sai lệch nào?
4. Hợp đồng phân biệt `TimeoutError` do cổng `fetch` báo với kết quả đến muộn như thế nào về điểm quyết định? Chúng có cùng chứng minh timer thật không?
5. Vì sao mock đúng giao diện vẫn chưa đủ nếu thay luôn `read_task_quote` bằng mock?
6. Vì sao so sánh toàn bộ danh sách sự kiện tốt hơn chỉ kiểm tra có xuất hiện một sự kiện `timeout`?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Nguồn monotonic phù hợp hiệu thời gian vì không bị điều chỉnh giờ hệ thống làm lùi. Tăng `FakeClock` chỉ thay dữ kiện cho `now()` của ứng dụng; nó không thay đồng hồ event loop và không kích hoạt `asyncio.timeout()`.
2. `CancelledError` kế thừa `BaseException`, không thuộc `Exception`. Nhánh bắt riêng cho phép đặt trạng thái `cancelled` rồi ném lại đúng tín hiệu; không cần mở rộng thành bắt mọi `BaseException` chỉ để gom các kết thúc khác nhau.
3. Không. Một lần gọi hàm bất đồng bộ có thể tạo coroutine nhưng chưa await nó. Assertion call kiểm tra giao diện và số lần tạo lời gọi; assertion await kiểm tra việc chờ cùng đối số, tránh bỏ lọt lời gọi thừa hoặc không được chờ.
4. Ở R04, lỗi đến từ `await fetch`; ở R03, ứng dụng có kết quả rồi tự so sánh `now() >= deadline` để từ chối. Cả hai dự kiến kết thúc `timeout`, nhưng ca dùng mock và đồng hồ giả chỉ mô tả phản ứng ứng dụng, không xác nhận timer adapter thật.
5. Giao diện đúng chỉ ràng buộc cách gọi đối tượng giả. Khi chính hàm cần bảo vệ bị thay, các nhánh tính ngân sách, ném lại lỗi và dọn dẹp đều không còn được đối chiếu; kết quả mock không chứng minh các nhánh ấy đúng.
6. Một phép kiểm tra tồn tại vẫn có thể chấp nhận danh sách chứa cả `timeout` lẫn `ok`, hoặc nhiều sự kiện kết thúc. So sánh danh sách chính xác kiểm tra đồng thời số lượng, giá trị và thứ tự, nên bảo vệ được hợp đồng một lần kết thúc sau lần thử đóng.

</details>

## Checklist trước khi xuất bản

- [ ] Hồ sơ ánh xạ đủ Q-01–Q-04 với ca R01–R08 và assertion cụ thể, không chỉ liệt kê tên ca.
- [ ] R01 giữ deadline `105.0`, truyền `timeout_s=4.0` sau khi nhận phiên ở `101.0`.
- [ ] R02 yêu cầu cả không gọi lẫn không await `fetch` khi ngân sách đã hết.
- [ ] R03 từ chối kết quả tại đúng `105.0` bằng hợp đồng `>=`, không nhận nhầm kết thúc `ok`.
- [ ] R04–R06 phân biệt timeout, cancellation và lỗi đọc; mỗi ca yêu cầu đúng đối tượng ngoại lệ ban đầu.
- [ ] Cả tám ca yêu cầu thử đóng đúng phiên được cấp đúng một lần, kể cả đường lỗi và hủy.
- [ ] R07 yêu cầu `QuoteCleanupError` với `__cause__` đúng và không có sự kiện `session.closed`.
- [ ] R08 giữ `CancelledError`, ghi `cleanup.failed/OSError` và không đổi kết thúc thành thành công hay lỗi đóng.
- [ ] Mỗi ca có fixture mới, dùng fake clock/mock trong bộ nhớ; không có `sleep`, I/O thật hay tài nguyên dùng chung giữa ca.
- [ ] Assertion sự kiện đối chiếu toàn bộ danh sách; assertion `fetch` kiểm tra cả call và await với đối số chính xác.
- [ ] Hồ sơ ghi rõ chưa thực thi, không gắn nhãn kiểm thử PASS/FAIL hoặc suy ra tài nguyên thật đã được giải phóng.
- [ ] Tài liệu giữ rõ giới hạn factory đã trả phiên, cleanup đồng bộ và ngân sách hữu hạn dương; không tuyên bố bao phủ hủy lặp hoặc cleanup bất đồng bộ.

## Ghi nhớ

Kiểm thử hồi quy tốt không chỉ ghi nhớ “lần này có lỗi gì”, mà đóng đinh hành vi đúng tại điểm lỗi có thể trở lại. Với timeout, cancellation và cleanup, cần kiểm tra đồng thời kết quả, tín hiệu kết thúc và nghĩa vụ sở hữu tài nguyên; luôn nói rõ đâu là bằng chứng thiết kế, đâu mới là bằng chứng đã được xác minh.

## Tài liệu tham khảo

- [Python 3.12: Timeouts](https://docs.python.org/3.12/library/asyncio-task.html#timeouts): ranh giới của `asyncio.timeout` và việc chuyển lỗi khi rời context.
- [Python 3.12: asyncio exceptions](https://docs.python.org/3.12/library/asyncio-exceptions.html): kiểu lỗi timeout và cancellation.
- [Python 3.12: finally clause](https://docs.python.org/3.12/reference/compound_stmts.html#finally-clause): thứ tự rời khối và tương tác giữa lỗi chính với lỗi dọn dẹp.
- [Python 3.12: time.monotonic](https://docs.python.org/3.12/library/time.html#time.monotonic): nguồn thời gian cho khoảng chờ.
- [Python 3.12: unittest.mock](https://docs.python.org/3.12/library/unittest.mock.html): autospec, AsyncMock và assertion về await.
- [Python 3.12: IsolatedAsyncioTestCase](https://docs.python.org/3.12/library/unittest.html#unittest.IsolatedAsyncioTestCase): biểu diễn ca kiểm thử coroutine bằng thư viện chuẩn.
