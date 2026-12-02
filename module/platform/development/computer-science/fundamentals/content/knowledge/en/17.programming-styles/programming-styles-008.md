# Lập trình hướng sự kiện và phản ứng với thay đổi từ môi trường

Một học viên nhấn nút **Nộp bài**; ứng dụng nhận yêu cầu chấm điểm, lưu kết quả, cập nhật tiến độ và thông báo thành công. Một máy chủ nhận kết nối mạng; chương trình đọc dữ liệu khi socket sẵn sàng. Một bộ giám sát phát hiện tệp cấu hình thay đổi; dịch vụ cần tải lại cấu hình hợp lệ mà không gián đoạn các yêu cầu đang xử lý. Các hành vi này có điểm chung: **chương trình phản ứng khi có một sự kiện xảy ra**, thay vì chỉ thực hiện một chuỗi bước cố định từ đầu tới cuối.

**Lập trình hướng sự kiện** (*event-driven programming*) tổ chức điều khiển chương trình quanh những **sự kiện** do người dùng, hệ điều hành, thiết bị, mạng, bộ định thời hoặc các thành phần phần mềm tạo ra. Chương trình đăng ký những **bộ xử lý sự kiện** (*event handlers*), rồi kích hoạt chúng khi sự kiện tương ứng xuất hiện.

Đây là một **phong cách tổ chức luồng điều khiển**, không phải một ngôn ngữ riêng, một thư viện cụ thể hoặc một bảo đảm về xử lý đồng thời. Mô hình hướng sự kiện có thể được hiện thực bằng callback đồng bộ, hàng đợi có worker, event loop bất đồng bộ, hệ thống thông điệp phân tán hoặc sự kết hợp của chúng.

Bài nằm trong chương **Phong cách lập trình** của **COMPUTER_SCIENCE_FUNDAMENTALS**. Phạm vi chương trình học xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp, đồng thời kết nối với hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế. Các ví dụ chính dùng **Python 3.10+** và mã giả khi một khái niệm không phụ thuộc ngôn ngữ.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **sự kiện**, **nguồn phát**, **bộ đăng ký**, **bộ phân phối**, **handler**, **trạng thái** và **tác động phụ**.
2. So sánh luồng điều khiển **tuần tự gọi trực tiếp** với **đảo chiều điều khiển** khi sự kiện quyết định đoạn mã nào chạy.
3. Phân biệt **event**, **command**, **state**, **notification** và **message**; thiết kế payload có phiên bản và định danh rõ ràng.
4. Cài đặt một **event bus đồng bộ** nhỏ, đăng ký/hủy đăng ký handler và quan sát hệ quả của callback.
5. Trình bày vai trò của **event loop**, queue, coroutine, `await`, tác vụ và cơ chế chờ I/O; không nhầm bất đồng bộ với song song CPU.
6. Viết bộ xử lý hướng sự kiện theo nguyên tắc **chuyển trạng thái có kiểm soát**, duy trì bất biến và quản lý lỗi.
7. Phân tích thứ tự sự kiện, xử lý trùng, retry, idempotency, backpressure và mất cập nhật đồng thời.
8. Phân biệt event-driven, reactive programming, event sourcing và giao tiếp message broker.
9. Kiểm thử bằng nguồn sự kiện giả, đồng hồ giả, trạng thái đầu/cuối và điều kiện dừng rõ ràng.
10. Chọn phong cách hướng sự kiện khi phù hợp, đồng thời nhận diện những trường hợp một lời gọi hàm trực tiếp sẽ đơn giản và rõ hơn.

## 2. Sự kiện là gì?

**Sự kiện** (*event*) là thông tin cho biết một điều **đã xảy ra** hoặc một điều kiện mà chương trình quan tâm **đã thay đổi**. Nó thường chứa tên loại sự kiện, dữ liệu liên quan và ngữ cảnh cần thiết để xử lý.

Ví dụ:

- `ButtonClicked`: người dùng nhấn một nút.
- `AssignmentSubmitted`: hệ thống đã chấp nhận một lượt nộp bài.
- `ProgressUpdated`: tiến độ của học viên được cập nhật.
- `SocketReadable`: socket có dữ liệu sẵn sàng đọc.
- `FileModified`: một nguồn theo dõi ghi nhận tệp đã đổi.
- `TimerElapsed`: bộ định thời thông báo đã đến một mốc.

Điểm quan trọng: **tên sự kiện phải tương ứng với một ngữ nghĩa xác định**. `AssignmentSubmitted` không tự đồng nghĩa bài đã được chấm xong; `PaymentRequested` không đồng nghĩa đã thanh toán thành công.

### 2.1. Sự kiện khác lệnh và trạng thái

| Khái niệm | Câu hỏi mô tả | Ví dụ |
| --- | --- | --- |
| **Command (lệnh)** | *Hãy thực hiện điều gì?* | `SubmitAssignment` |
| **Event (sự kiện)** | *Điều gì đã xảy ra?* | `AssignmentSubmitted` |
| **State (trạng thái)** | *Hệ thống hiện ở tình trạng nào?* | `attempt.status = "submitted"` |
| **Query (truy vấn)** | *Hãy trả thông tin gì?* | `GetAttemptStatus` |
| **Notification (thông báo)** | *Ai cần được báo về một sự kiện?* | Email “Bài nộp đã được tiếp nhận” |

Một command có thể bị từ chối vì không đủ quyền hoặc sai quy tắc. Chỉ **sau khi** hệ thống chấp nhận và thực hiện chuyển trạng thái theo hợp đồng mới nên phát một event khẳng định sự thay đổi đã xảy ra. Trong hệ thống phân tán, cần phân biệt **sự kiện nghiệp vụ đã được lưu bền vững** với **thông điệp thông báo đang chờ phát**.

### 2.2. Độ hạt của sự kiện

Một sự kiện có thể:

- **Thấp cấp:** chuột di chuyển thêm một pixel, socket sẵn sàng đọc.
- **Mức ứng dụng:** người dùng nhấn “Nộp bài”.
- **Mức nghiệp vụ:** bài nộp đã được chấp nhận, kết quả chấm đã được công bố.

Sự kiện thấp cấp thường đến rất nhiều; sự kiện nghiệp vụ phải mang **ý nghĩa ổn định và kiểm chứng được**. Không nên đặt tên `CourseCompleted` cho một thao tác chỉ tăng bộ đếm lượt học.

## 3. Điểm khác biệt về luồng điều khiển

Trong chương trình tuần tự đơn giản, người viết tự quyết định thứ tự gọi:

```python
submission = {"learner_id": "sv-01", "score": 85}

def grade(data: dict[str, object]) -> bool:
    return isinstance(data["score"], int) and data["score"] >= 60

passed = grade(submission)
print("Đạt" if passed else "Chưa đạt")
```

Trong ứng dụng giao diện, người viết **đăng ký** hàm, còn hệ thống giao diện gọi hàm đó khi người dùng tác động:

```text
Người lập trình định nghĩa on_submit(event)
            |
            v
Đăng ký on_submit làm handler cho nút "Nộp bài"
            |
            v
Hệ thống GUI/event loop đợi và nhận thao tác người dùng
            |
            v
Dispatcher gọi on_submit(event)
```

Đây là một dạng **đảo chiều điều khiển** (*inversion of control*): framework, hệ điều hành hoặc bộ điều phối quyết định **khi nào** callback được gọi. Handler vẫn phải tuân thủ hợp đồng của môi trường đó.

### 3.1. Cùng nghiệp vụ, hai cách tổ chức

```text
Tuần tự:
  main -> receive -> validate -> grade -> save -> notify

Hướng sự kiện:
  RequestReceived -> handler validate
  SubmissionAccepted -> handler grade
  GradingFinished -> handler update progress
  ProgressUpdated -> handler create notification
```

Mô hình thứ hai cho phép tách trách nhiệm và thêm người tiêu thụ mới mà không sửa mọi bước của chuỗi ban đầu. Tuy nhiên, nó cũng làm **đường đi thực tế của công việc ít tuyến tính hơn**, đòi hỏi ghi log theo định danh, kiểm soát lỗi và hợp đồng rõ giữa các handler.

## 4. Các thành phần của hệ thống hướng sự kiện

**Luồng khái niệm:**

```mermaid
flowchart LR
    UI["Người dùng / socket / timer"] --> P["Event producer"]
    P --> Q["Event queue hoặc kênh truyền"]
    Q --> D["Dispatcher / event loop"]
    D --> H1["Handler A"]
    D --> H2["Handler B"]
    H1 --> S["State / database"]
    H2 --> E["Effect / notification"]
```

Các vai trò:

| Thành phần | Trách nhiệm |
| --- | --- |
| **Nguồn sự kiện (source)** | Quan sát thay đổi từ người dùng, thiết bị, mạng hoặc nghiệp vụ |
| **Producer/publisher** | Tạo và công bố sự kiện theo hợp đồng |
| **Queue/channel** | Có thể đệm sự kiện giữa nơi phát và nơi xử lý |
| **Dispatcher** | Chọn handler phù hợp với loại hoặc chủ đề sự kiện |
| **Handler/subscriber** | Thực hiện logic phản ứng với sự kiện |
| **State store** | Lưu trạng thái đã được xử lý hoặc trạng thái dùng để quyết định |
| **Effect adapter** | Tương tác với database, file, mạng, logger, email |

**Không phải mọi chương trình cần đủ bảy thành phần.** Một callback GUI có thể được gọi đồng bộ trực tiếp mà không có hàng đợi riêng trong mã ứng dụng. Ngược lại, hệ thống phân tán thường cần queue/broker, cơ chế giao nhận và giám sát.

### 4.1. Phát sự kiện không luôn đồng nghĩa xử lý ngay

- **Dispatch đồng bộ:** gọi callback ngay trong lời gọi phát sự kiện; producer có thể phải đợi handler xong.
- **Dispatch bất đồng bộ cùng tiến trình:** sự kiện được đưa vào queue; handler xử lý sau.
- **Dispatch qua mạng:** một thông điệp có thể đến muộn, được giao lại hoặc không tới nếu không có cơ chế độ bền.

Khi thiết kế, phải biết **thời điểm nào được gọi là đã phát thành công**: đã thêm vào queue trong RAM, đã lưu xuống broker, hay đã được bên nhận xử lý xong.

## 5. Vòng đời của một sự kiện

Một vòng đời điển hình:

1. **Phát hiện:** ví dụ bộ điều khiển nhận sự kiện nhấn nút.
2. **Diễn giải:** chuyển dữ liệu thô thành yêu cầu ứng dụng có ngữ nghĩa.
3. **Xác thực:** kiểm tra định dạng, quyền, mã tham chiếu và quy tắc.
4. **Chuyển trạng thái:** nếu hợp lệ, cập nhật trạng thái logic.
5. **Công bố sự kiện kết quả:** ghi nhận sự thay đổi thực sự đã xảy ra.
6. **Phân phối:** gửi đến một hoặc nhiều subscriber.
7. **Phản ứng:** cập nhật giao diện, gửi thông báo hoặc thực hiện một bước khác.
8. **Ghi nhận:** lưu log, metrics, thông tin tương quan và kết quả thất bại.

Các bước **có thể gộp hoặc khác thứ tự** tùy kiến trúc. Chẳng hạn một sự kiện đầu vào `SocketReadable` chỉ báo socket sẵn sàng; handler phải **đọc dữ liệu** mới biết có bản tin nghiệp vụ nào. Một sự kiện `AssignmentSubmitted` đã được xác nhận lại có ngữ nghĩa mạnh hơn.

### 5.1. Chuỗi nhân quả

```mermaid
sequenceDiagram
    participant U as Học viên
    participant A as API / handler
    participant DB as Cơ sở dữ liệu
    participant B as Event broker
    participant N as Notification worker
    U->>A: SubmitAssignment(command)
    A->>A: Validate
    A->>DB: Lưu lượt nộp và sự kiện outbox
    DB-->>A: Commit thành công
    A-->>U: Đã tiếp nhận
    Note over DB,B: Bộ chuyển outbox phát thông điệp sau commit
    DB-->>B: AssignmentSubmitted(event)
    B-->>N: Giao event
    N->>N: Kiểm tra trùng / tạo thông báo
```

Sơ đồ minh họa **một kiến trúc có outbox**; không phải mọi event bus đều tự có chức năng outbox. Thời điểm người dùng nhận xác nhận, cách retry và cam kết độ bền phải được thiết kế riêng.

## 6. Định dạng một sự kiện có hợp đồng rõ ràng

Một sự kiện có thể được biểu diễn bằng bản ghi bất biến chứa:

- `event_id`: định danh duy nhất **cho lần phát sinh logic**.
- `event_type`: loại sự kiện.
- `occurred_at`: thời điểm sự kiện xảy ra theo nguồn phát.
- `aggregate_id` hoặc `learner_id`: thực thể liên quan.
- `payload`: dữ liệu cần thiết, đúng phiên bản schema.
- `schema_version`: phiên bản định dạng của event.
- `correlation_id`: giúp nối các bước trong một chuỗi thao tác.

Ví dụ theo dạng JSON, **mang tính minh họa**:

```json
{
  "event_id": "evt-1024",
  "event_type": "AssignmentSubmitted",
  "schema_version": 1,
  "occurred_at": "2026-11-29T09:00:00Z",
  "learner_id": "sv-01",
  "assignment_id": "logic-01",
  "correlation_id": "req-503"
}
```

### 6.1. Thời gian sự kiện khác thời gian xử lý

| Dấu mốc | Ý nghĩa |
| --- | --- |
| `occurred_at` | Sự kiện được nguồn phát ghi nhận là xảy ra khi nào |
| `published_at` | Sự kiện được đưa vào kênh phân phối khi nào |
| `received_at` | Một subscriber nhận được khi nào |
| `processed_at` | Handler hoàn tất xử lý khi nào |

Các thời điểm không nhất thiết bằng nhau. Đồng hồ của nhiều máy có thể lệch; timestamp **không tự là thứ tự toàn phần đáng tin cậy** giữa mọi nguồn. Nếu thứ tự quan trọng cho một thực thể, có thể cần **sequence number**, phiên bản hoặc quy tắc sắp xếp riêng.

### 6.2. Payload tối thiểu nhưng đủ nghĩa

Không nên gửi toàn bộ hồ sơ học viên trong một event chỉ để báo bài đã nộp, nhất là khi dữ liệu nhạy cảm và thường thay đổi. Nhưng event quá nghèo thông tin có thể buộc mọi consumer truy vấn liên tục ngược về nguồn.

Thiết kế tốt cân bằng **định danh**, **dữ liệu cần cho nghiệp vụ**, **khả năng tương thích phiên bản** và **quyền truy cập thông tin**.

## 7. Callback và đăng ký sự kiện đồng bộ trong Python

Để quan sát nguyên lý mà không phụ thuộc framework, ta xây một bộ phân phối nhỏ. Mỗi handler nhận một bản ghi `Event`.

```python
from dataclasses import dataclass
from collections.abc import Callable


@dataclass(frozen=True)
class Event:
    kind: str
    learner_id: str
    lesson_id: str


Handler = Callable[[Event], None]


class EventBus:
    def __init__(self) -> None:
        self._handlers: dict[str, list[Handler]] = {}

    def subscribe(self, kind: str, handler: Handler) -> None:
        self._handlers.setdefault(kind, []).append(handler)

    def unsubscribe(self, kind: str, handler: Handler) -> None:
        handlers = self._handlers.get(kind, [])
        handlers.remove(handler)  # ValueError nếu chưa đăng ký.
        if not handlers:
            self._handlers.pop(kind, None)

    def publish(self, event: Event) -> None:
        for handler in tuple(self._handlers.get(event.kind, [])):
            handler(event)
```

### 7.1. Sử dụng và kiểm thử thứ tự handler

```python
bus = EventBus()
observed: list[str] = []


def update_view(event: Event) -> None:
    observed.append(f"view:{event.lesson_id}")


def write_audit(event: Event) -> None:
    observed.append(f"audit:{event.lesson_id}")


bus.subscribe("LessonCompleted", update_view)
bus.subscribe("LessonCompleted", write_audit)
bus.publish(Event("LessonCompleted", "sv-01", "logic-01"))

assert observed == ["view:logic-01", "audit:logic-01"]

bus.unsubscribe("LessonCompleted", update_view)
bus.publish(Event("LessonCompleted", "sv-01", "cs-01"))
assert observed[-1] == "audit:cs-01"
```

**Hợp đồng cụ thể của `EventBus` này:** handler được gọi **đồng bộ**, theo thứ tự đăng ký trong list. Nó không có thread-safety, lưu bền, retry hoặc bảo đảm giao nhận. Nếu một handler ném ngoại lệ, `publish` dừng tại đó và các handler sau có thể chưa chạy. Phải lựa chọn chính sách lỗi trước khi dùng làm hạ tầng thật.

### 7.2. Vì sao tạo `tuple` khi dispatch?

`tuple(self._handlers.get(...))` tạo ảnh chụp **danh sách callback** cho lượt phát hiện tại. Nếu một callback `subscribe` hoặc `unsubscribe` trong khi đang xử lý, vòng lặp dispatch hiện tại không bị thay đổi thứ tự đang duyệt.

Đây chỉ là **ảnh chụp danh sách handler**, không biến trạng thái bên trong từng handler thành bất biến và không bảo vệ việc nhiều luồng đồng thời sửa danh sách.

## 8. Đăng ký và hủy đăng ký là một phần vòng đời

Một callback chỉ nên tiếp tục nhận sự kiện khi đối tượng sở hữu nó còn cần phản ứng. Nếu một màn hình GUI đã đóng nhưng vẫn còn trong danh sách subscriber, mỗi sự kiện mới có thể:

- Gọi vào trạng thái đã hết hạn.
- Giữ đối tượng lớn tồn tại lâu hơn dự kiến do tham chiếu.
- Tạo hành vi cập nhật giao diện lặp lại.
- Gây lỗi nếu handler sử dụng tài nguyên đã đóng.

Ví dụ ngắn:

```python
bus = EventBus()
received: list[str] = []


def on_progress(event: Event) -> None:
    received.append(event.lesson_id)


bus.subscribe("LessonCompleted", on_progress)
bus.publish(Event("LessonCompleted", "sv-01", "cs-01"))
bus.unsubscribe("LessonCompleted", on_progress)
bus.publish(Event("LessonCompleted", "sv-01", "logic-01"))

assert received == ["cs-01"]
```

Trong framework thật có thể có **token đăng ký**, **listener disposer**, **context manager** hoặc cơ chế quản lý vòng đời của UI. Không nên giả định garbage collector tự hủy một listener đang được event bus giữ tham chiếu.

### 8.1. Đăng ký lặp tạo callback lặp

Trong `EventBus` đơn giản ở mục 7, gọi `subscribe` hai lần với cùng handler sẽ khiến handler được gọi **hai lần**. Đây là một lựa chọn triển khai, không phải quy tắc bắt buộc. Một thư viện khác có thể từ chối, ghi đè hoặc gom đăng ký trùng.

Ứng dụng phải xác định **đăng ký trùng có hợp lệ không**, đặc biệt ở màn hình được mở lại nhiều lần hoặc trong quá trình reload.

## 9. Handler phải có trách nhiệm vừa đủ

Một handler nhận event nên làm rõ ba việc:

1. **Đọc/kiểm tra:** sự kiện có hợp lệ, có thuộc người dùng hoặc thực thể đang quản lý không?
2. **Quyết định:** trạng thái có cần thay đổi, tạo command tiếp theo hay bỏ qua event trùng không?
3. **Tác động:** cập nhật trạng thái, gọi adapter, phát sự kiện kết quả hoặc ghi nhận lỗi.

Nếu handler duy nhất vừa xác thực tài khoản, chấm bài, gửi email, ghi DB và tạo báo cáo nặng, ứng dụng sẽ khó thay đổi hoặc xử lý lỗi một phần.

### 9.1. Tách hàm quyết định khỏi hàm có tác động phụ

```python
def next_completed(
    completed: frozenset[str],
    lesson_id: str,
) -> frozenset[str]:
    """Chuyển trạng thái thuần của tập bài đã hoàn thành."""
    return completed | {lesson_id}


before = frozenset({"cs-01"})
after = next_completed(before, "logic-01")
assert before == frozenset({"cs-01"})
assert after == frozenset({"cs-01", "logic-01"})
```

Handler có thể gọi hàm trên để **tính trạng thái mới**, rồi giao cho repository lưu. Phân tách này giúp kiểm thử thuật toán mà không cần kết nối cơ sở dữ liệu.

### 9.2. Tác động phụ phải rõ

Tác động phụ có thể là ghi file, thay đổi đối tượng chia sẻ, gửi HTTP hoặc phát sự kiện mới. Việc handler có `return None` **không có nghĩa nó không làm gì**; ngược lại, chính các tác động phụ thường là mục tiêu của handler.

Một hợp đồng nên ghi: **handler có thể làm gì, xử lý lỗi ra sao, có thể gọi nhiều lần không, và có đòi hỏi thứ tự nào**.

## 10. Thiết kế để tránh sự kiện dây chuyền không kiểm soát

Một handler có thể phát event mới:

```text
AssignmentSubmitted
    -> GradingRequested
    -> GradingFinished
    -> ProgressUpdated
    -> NotificationRequested
```

Đây là cách điều phối hợp lý khi mỗi event có **ngữ nghĩa rõ** và có điều kiện dừng. Tuy nhiên, nếu `ProgressUpdated` lại vô điều kiện làm phát `AssignmentSubmitted`, ứng dụng có thể tạo **vòng sự kiện vô hạn**.

### 10.1. Phân tích đồ thị phản ứng

Gọi mỗi **loại sự kiện** là đỉnh của một đồ thị; có cạnh A → B nếu một handler của A có thể phát B.

```mermaid
flowchart LR
    A["AssignmentSubmitted"] --> B["GradingFinished"]
    B --> C["ProgressUpdated"]
    C --> D["NotificationRequested"]
    D --> E["NotificationSent"]
```

Đồ thị có chu trình **không nhất thiết sai**: ví dụ retry có thể quay lại `NotificationRequested`. Nhưng mọi chu trình cần:

- Điều kiện tiến triển (lần thử giảm, trạng thái đạt đích, phiên bản tăng).
- Giới hạn lượt/timeout hoặc chính sách retry.
- Kiểm tra trùng và khả năng nhận event lặp.
- Metrics để nhận biết số lượng sự kiện tăng bất thường.

### 10.2. Reentrancy và lời gọi lồng nhau

Với bus **đồng bộ**, một handler có thể `publish` event khác ngay trong lúc handler đầu đang chạy. Điều này tạo **lời gọi lồng nhau** (*reentrancy*), không phải queue bất đồng bộ:

```text
publish(A)
  handler(A)
    publish(B)
      handler(B)
    handler(A) tiếp tục
```

Nếu đường phát event tạo chu trình dài, ngăn xếp lời gọi có thể tăng rất nhanh và cuối cùng gây lỗi độ sâu. Dùng queue có thể thay đổi cách xếp lịch nhưng **không tự dập tắt vòng phát event** nếu nghiệp vụ vẫn tạo B từ A rồi A từ B.

## 11. Event loop: chờ và phân phối công việc

**Event loop** là cơ chế liên tục:

1. Chờ sự kiện, dữ liệu sẵn sàng hoặc tác vụ đã đến hạn.
2. Chọn callback/coroutine phù hợp.
3. Cho mã ứng dụng chạy đến điểm hoàn tất hoặc nhường quyền.
4. Quay lại kiểm tra các sự kiện/tác vụ khác.

```text
              +---------------------------+
              | Đợi I/O, timer, callback   |
              +-------------+-------------+
                            |
                            v
              +---------------------------+
              | Chọn tác vụ sẵn sàng       |
              +-------------+-------------+
                            |
                            v
              +---------------------------+
              | Chạy handler/coroutine     |
              +-------------+-------------+
                            |
                            +----> Hoàn tất / đặt lịch tiếp
                            |
                            +----> Chờ I/O / nhường quyền
                            |
                            +----> Quay lại vòng lặp
```

Một event loop có thể dùng các cơ chế hệ điều hành như **I/O readiness notification**, completion ports, timer và hàng đợi callback; chi tiết tùy runtime. Mục tiêu thường là **không chặn toàn bộ luồng xử lý chỉ vì một thao tác I/O chưa có kết quả**.

### 11.1. Event loop không tự chạy song song trên nhiều CPU

Một event loop đơn luồng có thể quản lý nhiều kết nối nhờ **xen kẽ công việc khi chúng chờ I/O**. Đây là **concurrency** ở mức điều phối, không tự là **parallelism** thực thi hai đoạn mã Python CPU-bound đồng thời trên hai lõi.

Nếu một handler chạy vòng tính toán nặng **không nhường quyền**, các callback khác có thể bị chậm:

```python
# Phác thảo về hành vi cần tránh trong handler của event loop:
#
# async def on_request():
#     while costly_condition():
#         calculate_cpu_heavy_chunk()
#     # Không có await hoặc cơ chế đưa việc nặng ra ngoài.
```

Việc có từ khóa `async` **không** khiến một vòng tính toán CPU tự động nhường quyền. Cần thiết kế chia nhỏ tác vụ, worker thread/process hoặc kiến trúc xử lý ngoài event loop khi phù hợp.

### 11.2. Khác nhau giữa chờ đồng bộ và chờ bất đồng bộ

| Cơ chế | Ý nghĩa |
| --- | --- |
| Gọi hàm đồng bộ | Người gọi chờ lời gọi hoàn tất trước khi tiếp tục |
| Chờ I/O chặn luồng | Luồng đang chạy không thể làm việc khác trong thời gian chờ |
| `await` một coroutine/future | Coroutine hiện tại tạm nhường quyền cho event loop, cho phép lập lịch tác vụ khác |
| Thread/process worker | Công việc có thể chạy trong đơn vị thực thi khác theo cơ chế của runtime/hệ điều hành |
| Message broker | Kết nối các tiến trình/dịch vụ qua kênh thông điệp, có hợp đồng giao nhận riêng |

`await` không đồng nghĩa đã có **luồng mới**. Nếu một thư viện được gọi trong coroutine thực hiện I/O blocking thông thường mà không tích hợp với event loop, nó vẫn có thể chặn luồng.

## 12. Hàng đợi sự kiện và producer–consumer

Một queue cho phép producer và consumer hoạt động **không nhất thiết cùng thời điểm**. Producer có thể tạo sự kiện nhanh, consumer lấy từng sự kiện khi sẵn sàng.

```mermaid
flowchart LR
    P1["UI / API"] --> Q["Queue hữu hạn"]
    P2["Timer"] --> Q
    Q --> W1["Consumer A"]
    Q --> W2["Consumer B"]
    W1 --> ST["State store"]
    W2 --> ST
```

**FIFO tại queue** chỉ nói về thứ tự **lấy ra theo hợp đồng queue**, không đủ cam kết thứ tự **hoàn tất** khi hai consumer xử lý song song. Hơn nữa, các thông điệp được đưa từ nhiều producer có thể có thứ tự được chấp nhận khác thời điểm phát sinh ở nguồn.

### 12.1. Từ queue đến mô hình xử lý

Một queue có các thao tác quen thuộc:

- `put(event)`: đưa event vào.
- `get()`: lấy event cần xử lý.
- `task_done()` / ACK: báo đã xử lý theo hợp đồng cụ thể.
- `join()` hoặc cơ chế tương tự: chờ các nhiệm vụ đã được chấp nhận hoàn tất.

Không phải mọi thư viện queue đều cung cấp đủ thao tác trên, và **ACK ở một queue trong RAM** khác với ACK của một broker có lưu bền.

### 12.2. Dung lượng và chính sách đầy

Nếu queue tối đa chứa C sự kiện và consumer chậm hơn producer, queue có thể đầy. Một số lựa chọn:

| Chính sách | Phản ứng khi đầy | Tình huống phù hợp |
| --- | --- | --- |
| Chờ/backpressure | Producer đợi có chỗ | Sự kiện cần xử lý đủ, hệ thống có thể hạn chế đầu vào |
| Từ chối | Trả lỗi hoặc mã trạng thái quá tải | API có thể yêu cầu người gọi thử lại |
| Bỏ sự kiện mới | Giữ các sự kiện cũ | Một số hệ thống lấy mẫu, khi có thống kê số bị bỏ |
| Bỏ sự kiện cũ | Giữ dữ liệu gần nhất | Telemetry hoặc ảnh xem nhanh chấp nhận mất mẫu |
| Mở rộng lưu trữ | Tăng bộ đệm hoặc dùng lưu bền | Chỉ phù hợp nếu có giới hạn tài nguyên rõ |

**Không được mặc định một thao tác drop hợp lệ cho mọi nghiệp vụ.** Bỏ sự kiện click di chuyển chuột có thể chấp nhận; bỏ sự kiện thanh toán hoặc ghi nhận điểm đã được hệ thống chấp nhận có thể gây sai lệch nghiêm trọng.

## 13. Python `asyncio`: event loop và queue bất đồng bộ

Python có thư viện `asyncio` giúp tổ chức coroutine, timer và I/O bất đồng bộ. Ví dụ sau dùng `asyncio.Queue(maxsize=2)` và một consumer. Nó **không gửi mạng**, nhằm tập trung vào cơ chế đợi và điều phối.

```python
import asyncio
from dataclasses import dataclass


@dataclass(frozen=True)
class LessonEvent:
    lesson_id: str


STOP = object()


async def consumer(
    queue: asyncio.Queue[object],
    processed: list[str],
) -> None:
    while True:
        item = await queue.get()
        try:
            if item is STOP:
                return
            assert isinstance(item, LessonEvent)
            processed.append(item.lesson_id)
        finally:
            queue.task_done()


async def producer(queue: asyncio.Queue[object]) -> None:
    for lesson in ("cs-01", "logic-01", "db-01"):
        await queue.put(LessonEvent(lesson))
    await queue.put(STOP)


async def run_demo() -> list[str]:
    queue: asyncio.Queue[object] = asyncio.Queue(maxsize=2)
    processed: list[str] = []

    task = asyncio.create_task(consumer(queue, processed))
    await producer(queue)
    await queue.join()
    await task
    return processed


assert asyncio.run(run_demo()) == [
    "cs-01", "logic-01", "db-01"
]
```

### 13.1. Giải thích luồng chạy

1. `producer` gọi `await queue.put(...)`. Nếu queue đầy, coroutine chờ đến khi consumer tạo chỗ trống.
2. `consumer` chờ bằng `await queue.get()`; khi có event thì xử lý.
3. `task_done()` đánh dấu một phần tử đã lấy là đã hoàn tất theo cơ chế đếm của queue.
4. Event sentinel `STOP` thông báo đã hết công việc trong ví dụ.
5. `queue.join()` chờ đến khi mọi phần tử đã put được báo `task_done()`; `await task` chờ consumer kết thúc.

Ví dụ giả định việc xử lý `append` không thất bại. Trong ứng dụng thật, **gọi `task_done()` trong `finally` không tự chứng minh công việc nghiệp vụ đã thành công**: nếu handler bị hủy hoặc lỗi giữa chừng, phải định nghĩa chính sách retry và cách ghi nhận trạng thái thật.

### 13.2. Không dùng `asyncio.run` trong một event loop đang chạy

`asyncio.run(...)` thường là **điểm vào ở tầng cao nhất** của một script Python. Nếu môi trường như notebook, ứng dụng GUI hoặc server đã có event loop chạy, cần tích hợp với vòng lặp hiện có theo API của môi trường, **không gọi lồng `asyncio.run` tùy tiện**.

### 13.3. Không nhầm `asyncio.Queue` với `queue.Queue`

- `asyncio.Queue` phục vụ coroutine trong event loop, **không mặc nhiên thread-safe**.
- `queue.Queue` phục vụ phối hợp các thread, dùng cơ chế đồng bộ luồng.
- Queue trong broker phân tán có quy tắc lưu bền, phân vùng, ACK và retry khác.

Chọn theo **mô hình thực thi và hợp đồng giao nhận**, không chỉ tên lớp.

## 14. Lập trình hướng sự kiện trong giao diện người dùng

Ứng dụng GUI hoặc web không thể đoán khi nào người dùng nhấn nút, nhập ký tự, kéo chuột hay đóng cửa sổ. Chương trình định nghĩa callback, đăng ký với framework và cập nhật giao diện khi sự kiện đến.

Ví dụ JavaScript cho một trang web:

```javascript
const button = document.querySelector("#submit-button");
const status = document.querySelector("#status");

if (button && status) {
  function onClick() {
    status.textContent = "Đã nhận yêu cầu";
  }

  button.addEventListener("click", onClick);

  // Khi không còn sở hữu màn hình, gọi:
  // button.removeEventListener("click", onClick);
}
```

Đây là ví dụ **chạy trong môi trường trình duyệt có DOM** và có phần tử tương ứng. Nó không phải chương trình Python hay JavaScript server thuần. Callback này chỉ đổi hiển thị, **chưa gửi bài lên server**.

### 14.1. Tách ý định người dùng khỏi kết quả nghiệp vụ

Khi người dùng nhấn **Nộp bài**, hệ thống nên phân biệt:

```text
Click nút -> Command "submit attempt"
          -> Xác thực và ghi nhận
          -> Event "attempt accepted"
          -> Cập nhật UI theo kết quả xác nhận
```

Nếu UI hiển thị “Đã nộp thành công” **ngay khi vừa click** dù yêu cầu mạng chưa được server chấp nhận, đó có thể là **thông báo thành công giả**. Một UI có thể tối ưu theo hướng cập nhật lạc quan (*optimistic UI*), nhưng phải có cơ chế **hoàn tác/khôi phục và báo lỗi** khi server từ chối.

### 14.2. Không xử lý nặng trong callback giao diện

Một callback chạy lâu trên luồng chính có thể khiến giao diện **đứng hình**. Các giải pháp tùy môi trường:

- Dùng API bất đồng bộ cho thao tác mạng/đĩa.
- Chuyển tính toán CPU nặng sang worker phù hợp.
- Cập nhật UI theo trạng thái **đang xử lý / thành công / thất bại**.
- Hủy đăng ký và hủy tác vụ khi màn hình không còn cần kết quả.

Tránh cập nhật một view đã bị hủy chỉ vì phản hồi mạng đến muộn; nên kiểm soát **vòng đời màn hình** hoặc **phiên bản yêu cầu**.

## 15. Bộ định thời và sự kiện thời gian

Ngoài thao tác người dùng, thời gian cũng có thể tạo sự kiện:

- Sau 500 ms không gõ phím, bắt đầu tìm kiếm.
- Mỗi 30 giây gửi heartbeat.
- Khi deadline đến, đánh dấu nhiệm vụ quá hạn.
- Sau một khoảng chờ, thử lại yêu cầu mạng.

Tuy nhiên, timer trong ứng dụng không phải đồng hồ tuyệt đối chính xác: handler có thể chạy **trễ** vì event loop bận, máy đang ngủ hoặc hệ thống bị quá tải. Thiết kế phải phân biệt **thời điểm muốn chạy** và **thời điểm thực sự được xử lý**.

### 15.1. Debounce: chờ khoảng yên lặng

**Debounce** thường gom nhiều thay đổi liên tiếp thành một lần phản ứng sau khi **không có thay đổi mới trong một khoảng thời gian**.

Ví dụ người dùng gõ tìm kiếm:

```text
t=0 ms:   "l"
t=100 ms: "lo"
t=220 ms: "log"
t=300 ms: "logi"
t=390 ms: "logic"

Debounce trailing 300 ms:
Nếu không gõ thêm, chỉ tìm kiếm "logic"
vào khoảng t=690 ms (có thể trễ do lịch chạy).
```

Mỗi input mới **hủy/đổi lịch** timer trước đó. Đây là cách giảm số request, không phải một bảo đảm rằng mọi phiên bản chuỗi nhập đều được xử lý.

### 15.2. Throttle: giới hạn tần suất

**Throttle** giới hạn số lần phản ứng trong một khoảng thời gian, ví dụ cập nhật vị trí cuộn nhiều nhất một lần mỗi 100 ms. Tùy cấu hình:

- **Leading:** xử lý ngay sự kiện đầu trong một cửa sổ.
- **Trailing:** xử lý sự kiện cuối còn chờ khi cửa sổ kết thúc.
- Hoặc kết hợp hai kiểu.

Các thư viện có ngữ nghĩa leading/trailing và cách xử lý ranh giới khác nhau; cần đọc hợp đồng API cụ thể, không suy từ chữ “throttle”.

### 15.3. So sánh

| Kỹ thuật | Mục đích | Ví dụ |
| --- | --- | --- |
| Debounce | Đợi luồng thay đổi yên lặng rồi xử lý | Ô tìm kiếm khi ngừng gõ |
| Throttle | Giới hạn tần suất xử lý khi thay đổi liên tục | Cập nhật vị trí cuộn |
| Buffer | Gom nhiều sự kiện thành lô theo số lượng/thời gian | Ghi log theo lô |
| Sampling | Lấy mẫu theo quy tắc, có thể bỏ qua dữ liệu | Dashboard số liệu gần thời gian thực |

**Không dùng debounce/throttle để âm thầm loại bỏ sự kiện bắt buộc xử lý đầy đủ**, như các bản ghi giao dịch đã được chấp nhận.

## 16. Phản ứng với thay đổi cần mô hình trạng thái

Một giao diện hoặc dịch vụ không chỉ có “đã nhận sự kiện”; nó có **trạng thái trước và sau**. Ví dụ một lần nộp bài có thể chuyển:

```text
DRAFT -> SUBMITTED -> GRADING -> GRADED
                        |
                        +-------> FAILED
```

Không phải mọi chuyển đổi đều hợp lệ. Một event `GradingFinished` trước khi có `AssignmentSubmitted` có thể là **lỗi thứ tự**, **sự kiện đến muộn** hoặc **sự kiện dành cho phiên bản khác**.

### 16.1. Hàm chuyển trạng thái thuần

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Attempt:
    status: str
    score: int | None = None


def transition(attempt: Attempt, event: str) -> Attempt:
    if attempt.status == "draft" and event == "submit":
        return Attempt("submitted")
    if attempt.status == "submitted" and event == "start_grading":
        return Attempt("grading")
    if attempt.status == "grading" and event == "grade_passed":
        return Attempt("graded", score=100)
    raise ValueError("Chuyển trạng thái không hợp lệ")


initial = Attempt("draft")
submitted = transition(initial, "submit")
grading = transition(submitted, "start_grading")
finished = transition(grading, "grade_passed")

assert initial.status == "draft"
assert finished == Attempt("graded", 100)
```

Ví dụ tối giản dùng event dạng chuỗi; trong hệ thống thật, nên dùng kiểu sự kiện có payload, như `GradingFinished(score=87)`, và xác thực điểm. Điều quan trọng là **trạng thái mới được xác định bởi trạng thái cũ và event**, không phải chỉ bởi event.

### 16.2. Những bất biến nghiệp vụ

| Bất biến | Tác dụng |
| --- | --- |
| Điểm chỉ tồn tại khi bài đã chấm theo hợp đồng | Tránh hiển thị điểm từ bản ghi chưa hoàn tất |
| Không chấm trước khi nộp | Chặn event sai trình tự |
| Một lần nộp không chuyển ngược tùy tiện từ graded về draft | Giữ ý nghĩa lịch sử |
| Mã bài của event phải thuộc khóa học | Chặn event ngoài miền hợp lệ |
| Version cập nhật theo quy tắc đã định | Phát hiện xung đột/lệch thứ tự |

Khi viết handler, hãy định nghĩa **tiền điều kiện** của event, **hậu điều kiện** của trạng thái mới và **đường lỗi**. Nếu chỉ `if event.kind == ...` rồi thay nhiều biến toàn cục, rất khó chứng minh các bất biến này luôn đúng.

## 17. Thứ tự sự kiện: có nhiều loại thứ tự

Một chương trình có thể phân biệt:

1. **Thứ tự xảy ra ở nguồn:** event A được tạo trước B.
2. **Thứ tự công bố:** producer A/B đưa vào queue lúc nào.
3. **Thứ tự được lấy:** worker nhận cái nào trước.
4. **Thứ tự xử lý hoàn tất:** handler nào kết thúc trước.
5. **Thứ tự cập nhật trạng thái bền vững:** transaction nào commit trước.

Với nhiều worker, các thứ tự này **không nhất thiết trùng nhau**.

### 17.1. Ví dụ sự kiện tiến độ đảo thứ tự

```text
E1 = StartedLesson(version=3)
E2 = CompletedLesson(version=4)

Network có thể giao E2 trước E1.
Nếu handler áp dụng trực tiếp "event cuối nhận thắng",
trạng thái completed có thể bị ghi lùi về started.
```

Cách xử lý phụ thuộc nghiệp vụ:

- Dùng **version/sequence** để chỉ nhận cập nhật mới hơn.
- Phân vùng theo `learner_id` để giữ thứ tự mong muốn trong một dòng.
- Dùng phép chuyển trạng thái **đơn điệu**, không cho quay về trạng thái thấp hơn.
- Giữ tạm sự kiện thiếu tiền nhiệm hoặc yêu cầu đồng bộ lại.
- Từ chối sự kiện sai thứ tự và ghi nhận để xử lý.

### 17.2. Không lấy timestamp làm giải pháp duy nhất

Hai máy có thể lệch đồng hồ, timestamp có độ phân giải hạn chế, và sự kiện đến từ các nguồn khác nhau có thể không có một thứ tự toàn cục có ý nghĩa. Với luồng nghiệp vụ yêu cầu đúng thứ tự, **version hoặc sequence theo thực thể** thường trực tiếp hơn timestamp đơn thuần.

### 17.3. Thứ tự theo partition

Một message broker có thể giữ thứ tự **trong từng partition**, nhưng không hứa thứ tự toàn cục giữa mọi partition. Nếu các event của một học viên phải xử lý tuần tự, có thể chọn khóa phân vùng theo `learner_id`, **nếu broker và cách cấu hình thực sự bảo đảm thứ tự đó**. Điều này còn ảnh hưởng phân phối tải và các sự kiện liên quan nhiều thực thể.

## 18. Giao nhận sự kiện, trùng lặp và idempotency

Trong hệ thống phân tán, producer, broker và consumer có thể lỗi hoặc mất kết nối. Một consumer xử lý thành công nhưng **chưa kịp ACK** có thể nhận lại cùng một thông điệp.

### 18.1. Ba thuật ngữ thường gặp

| Thuật ngữ | Ý nghĩa cấp giao nhận | Cảnh báo |
| --- | --- | --- |
| **At-most-once** | Có thể mất event nhưng không tự giao lại quá một lần theo chính sách | Không phù hợp nếu mọi event phải được xử lý |
| **At-least-once** | Event được thử giao lại cho đến điều kiện xác nhận, nên có thể trùng | Consumer cần xử lý idempotent và chính sách lỗi |
| **Exactly-once** | Một bảo đảm được định nghĩa trong phạm vi cụ thể của hệ thống | Không tự áp dụng cho email, DB và mọi hiệu ứng bên ngoài |

Các hệ thống có thuật ngữ “exactly-once” khác nhau về **phạm vi** (chẳng hạn thao tác trên log và trạng thái nội bộ trong transaction). Không nên suy ra “một thông báo gửi ra ngoài chỉ đến đúng một lần” từ cấu hình broker.

### 18.2. Idempotency là gì?

Một phép cập nhật `f` được gọi là **idempotent về trạng thái** nếu áp dụng lặp không làm thay đổi kết quả sau lần đầu:

```text
f(f(S,e),e) = f(S,e)
```

Ví dụ `completed ∪ {lesson_id}` là phép thêm vào tập: thêm cùng bài hai lần vẫn giữ một phần tử. Ngược lại, `counter += 1` **không idempotent** nếu áp dụng lại sẽ tăng lần nữa.

### 18.3. Chống xử lý trùng bằng event ID

Một cách là lưu định danh những event đã áp dụng:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class ProgressEvent:
    event_id: str
    lesson_id: str


def apply_once(
    completed: frozenset[str],
    processed_ids: frozenset[str],
    event: ProgressEvent,
) -> tuple[frozenset[str], frozenset[str]]:
    if event.event_id in processed_ids:
        return completed, processed_ids

    return (
        completed | {event.lesson_id},
        processed_ids | {event.event_id},
    )


event = ProgressEvent("evt-01", "logic-01")
first = apply_once(frozenset(), frozenset(), event)
second = apply_once(*first, event)

assert second == first
assert first[0] == frozenset({"logic-01"})
```

Ở mức mô hình đơn luồng, hai tập bất biến diễn đạt quy tắc xử lý trùng. Trong DB thật, **ghi kết quả và ghi event ID đã xử lý phải nguyên tử theo phạm vi giao dịch**; nếu ghi tiến độ thành công nhưng chưa lưu ID, retry vẫn có thể áp dụng lại tác động. Với số event lớn, cũng phải có chiến lược lưu/truy hồi ID, thời gian lưu và định nghĩa trùng theo phạm vi phù hợp.

### 18.4. Phân biệt trùng sự kiện và trùng ý nghĩa

Hai event có **event_id khác nhau** nhưng cùng báo hoàn thành một bài có thể đại diện hai thao tác người dùng khác nhau. Nếu nghiệp vụ chỉ cần “đã hoàn thành hay chưa”, phép hợp tập loại trùng về trạng thái. Nếu cần đếm **số lượt nộp**, không được gom chúng chỉ vì `lesson_id` giống nhau.

## 19. Lỗi handler, retry và dead-letter

Handler có thể lỗi vì:

- **Sai dữ liệu:** thiếu trường bắt buộc, phiên bản schema chưa hỗ trợ.
- **Sai nghiệp vụ:** yêu cầu vượt quyền hoặc chuyển trạng thái không hợp lệ.
- **Lỗi hạ tầng tạm thời:** timeout mạng, kết nối DB bị gián đoạn.
- **Lỗi lập trình:** truy cập sai thuộc tính, giả định không đúng.

Không nên áp dụng một chính sách retry giống nhau cho tất cả. Một event sai schema vĩnh viễn không trở thành hợp lệ chỉ nhờ thử lại 10.000 lần.

### 19.1. Quy trình xử lý một lỗi

```text
Nhận event
  -> Xác thực
  -> Xử lý
  -> Thành công: commit/ACK
  -> Thất bại:
       +-- Lỗi có thể phục hồi: retry có giới hạn / backoff
       +-- Lỗi không thể phục hồi: ghi nhận / cách ly / dead-letter
       +-- Lỗi chưa rõ: báo động, điều tra, tránh xác nhận thành công giả
```

**Dead-letter queue (DLQ)** là nơi chứa thông điệp không thể xử lý theo chính sách hiện tại để phân tích hoặc xử lý thủ công. DLQ **không tự sửa lỗi**; cần theo dõi độ dài, nguyên nhân, cách phát lại an toàn và quyền truy cập dữ liệu.

### 19.2. Backoff không bảo đảm không quá tải

Thử lại liên tục ngay lập tức có thể làm dịch vụ đang lỗi bị quá tải hơn. Có thể dùng **exponential backoff**, giới hạn số lần thử, giới hạn thời gian và **jitter** để tránh các client đồng loạt thử lại.

Song phải kiểm tra **idempotency** của thao tác: lỗi timeout có thể xảy ra **sau khi server đã thực hiện yêu cầu**, nên retry không được tự biến một giao dịch thành hai.

### 19.3. Khi một subscriber thất bại, subscriber khác thế nào?

Với event bus đồng bộ ở mục 7, ngoại lệ khiến `publish` dừng nên subscriber phía sau có thể **không được gọi**. Một bus khác có thể cách ly lỗi từng subscriber và tiếp tục gọi các handler còn lại. Hai cách có ngữ nghĩa khác nhau:

- **Fail-fast:** đơn giản, tránh giả vờ mọi bước thành công, nhưng có thể bỏ qua handler phía sau.
- **Independent delivery:** handler lỗi được ghi nhận độc lập, nhưng phải quản lý retry, trạng thái đã hoàn tất và khả năng trùng.

Đừng thay bằng `try: handler(...); except Exception: pass` rồi bỏ qua lỗi: điều này che giấu dữ liệu thất bại và làm giám sát hệ thống không chính xác.

## 20. Backpressure, độ trễ và tải hệ thống

Cho producer tạo trung bình `λ` event/giây, consumer xử lý trung bình `μ` event/giây trong một mô hình đơn giản.

- Nếu `λ > μ` kéo dài, backlog sẽ có xu hướng **tăng** nếu không giới hạn đầu vào, thêm khả năng xử lý hoặc bỏ bớt event.
- Nếu `λ < μ` ở trung bình, các **đợt tăng vọt ngắn** vẫn có thể làm đầy hàng hữu hạn.
- Có nhiều worker, khóa chia sẻ, I/O và thời gian xử lý không đồng đều thì mô hình phải xét thêm những yếu tố đó.

### 20.1. Tại sao queue lớn không chữa quá tải?

Queue lớn chỉ cho phép tích lũy thêm công việc. Nếu tốc độ đến luôn vượt khả năng xử lý, backlog cuối cùng vẫn vượt giới hạn hoặc làm **thời gian chờ tăng không chấp nhận được**.

```text
Độ trễ toàn bộ ≈ Thời gian chờ trong queue
                + Thời gian xử lý
                + Thời gian I/O/commit/ACK liên quan
```

Đây là phép phân rã khái niệm, không phải công thức đo chính xác cho mọi pipeline song song. Hệ thống phải đo cả **độ dài hàng**, **thời gian từ lúc phát đến lúc xử lý**, **số event bị từ chối/bỏ**, **tỷ lệ lỗi và retry**.

### 20.2. Cần giới hạn cả tác vụ chờ

Một queue có `maxsize=100` nhưng producer tạo hàng trăm nghìn coroutine đang chờ `put` vẫn có thể dùng nhiều bộ nhớ vì **tác vụ chờ nằm ngoài 100 ô của queue**. Phải giới hạn cả số producer đồng thời, các request đang mở và số tác vụ chưa được đưa vào hàng nếu cần bảo đảm tài nguyên.

### 20.3. Những sự kiện có thể gộp, những sự kiện phải giữ

Đối với sự kiện cập nhật vị trí chuột, có thể chỉ cần **vị trí mới nhất**. Đối với sự kiện ghi nhận giao dịch, mỗi sự kiện được chấp nhận có thể là **nghĩa vụ phải xử lý**. Chính sách gộp, throttle hoặc drop phải xuất phát từ **ngữ nghĩa dữ liệu**, không phải mục tiêu giảm CPU đơn thuần.

## 21. Reactive programming và lập trình hướng sự kiện

**Reactive programming** (*lập trình phản ứng*) thường nhấn mạnh mô hình **dòng giá trị thay đổi theo thời gian** (*streams/observables*) và khả năng **biến đổi, kết hợp, lọc** những dòng đó bằng các phép toán khai báo.

**Event-driven programming** nhấn mạnh việc hành vi chương trình được **kích hoạt bởi sự kiện**. Hai phong cách có nhiều vùng giao nhau nhưng không đồng nhất:

- Một callback xử lý click là ví dụ event-driven, dù không có một thư viện reactive nào.
- Một luồng cảm biến được lọc, gộp cửa sổ và ánh xạ thành tín hiệu cảnh báo có tính reactive.
- Một ứng dụng có thể dùng **reactive streams** để hiện thực các handler trong hệ thống event-driven.

### 21.1. Sơ đồ dòng biến đổi

```mermaid
flowchart LR
    I["Input changes"] --> D["Debounce 300 ms"]
    D --> F["Filter: query không rỗng"]
    F --> Q["Async search"]
    Q --> R["Render results"]
```

Nếu người dùng nhập rất nhanh, toán tử debounce giảm số lượt truy vấn. Nếu người dùng đổi từ khóa trước khi truy vấn cũ xong, hệ thống còn phải quyết định:

- **Hủy truy vấn cũ** nếu có thể.
- **Bỏ qua kết quả cũ** dựa trên request ID/sequence.
- Hoặc **hiển thị kết quả từng truy vấn** nếu nghiệp vụ cho phép.

Một chuỗi operator đẹp **không tự ngăn phản hồi mạng đến không đúng thứ tự**.

### 21.2. Push và pull

| Mô hình | Cách nhận dữ liệu | Ví dụ |
| --- | --- | --- |
| **Pull** | Người tiêu thụ chủ động yêu cầu phần tử tiếp theo | `for item in iterable` |
| **Push** | Nguồn phát đẩy event cho người tiêu thụ | Callback GUI |
| **Backpressured stream** | Nguồn và đích có cơ chế điều tiết | Stream API với yêu cầu số phần tử, queue giới hạn |

Không phải mọi thư viện reactive đều cung cấp cùng mức backpressure, retry hoặc ordering. Khi chọn framework, cần dựa trên **hợp đồng runtime thực tế**, không chỉ tên “Observable” hoặc “Stream”.

### 21.3. Giá trị phản ứng khác sự kiện lịch sử

Giá trị “điểm hiện tại của học viên” là **state**; một sự kiện “điểm vừa được cập nhật” là **thông tin về thay đổi**. Một hệ reactive có thể tự tính lại giao diện khi state đổi; một event log có thể giữ lịch sử các lần đổi.

Nếu chỉ có **giá trị hiện tại**, không suy được đầy đủ chuỗi thao tác tạo ra nó. Ngược lại, nếu chỉ có **event log**, muốn hiển thị state nhanh cần xây dựng phép chiếu trạng thái (*projection*).

## 22. Event-driven khác event sourcing và CQRS

Các thuật ngữ thường xuất hiện cùng nhau nhưng giải quyết những vấn đề khác nhau:

| Khái niệm | Mục tiêu chính | Không tự bảo đảm |
| --- | --- | --- |
| **Event-driven programming** | Điều khiển hành vi theo sự kiện | Lưu mọi event bền vững |
| **Event-driven architecture** | Phối hợp các thành phần/dịch vụ bằng sự kiện hoặc thông điệp | Xử lý chính xác một lần toàn hệ thống |
| **Event sourcing** | Lưu chuỗi sự kiện làm nguồn sự thật để dựng lại trạng thái | Mọi consumer đều thấy state mới tức thì |
| **CQRS** | Tách mô hình/đường xử lý **command** và **query** | Bắt buộc phải dùng event sourcing hoặc broker |

### 22.1. Event sourcing: dựng trạng thái bằng cách phát lại

Một ví dụ tiến độ học viên:

```text
S0 = {}
E1 = LessonCompleted("cs-01")
S1 = apply(S0,E1) = {"cs-01"}
E2 = LessonCompleted("logic-01")
S2 = apply(S1,E2) = {"cs-01","logic-01"}
```

Hàm chuyển trạng thái:

```python
from collections.abc import Iterable


def replay_completed(
    events: Iterable[str],
) -> frozenset[str]:
    completed: frozenset[str] = frozenset()
    for lesson_id in events:
        completed = completed | {lesson_id}
    return completed


assert replay_completed([
    "cs-01", "logic-01", "cs-01"
]) == frozenset({"cs-01", "logic-01"})
```

Ví dụ dùng tập nên **không lưu số lần hoàn thành**; nếu nghiệp vụ cần số lần làm bài, điểm và thời điểm, event phải mô tả những thông tin đó, và state phải có cấu trúc đủ biểu diễn chúng.

### 22.2. Snapshot trong event sourcing

Phát lại hàng triệu event có thể tốn thời gian. Một hệ thống có thể lưu một **snapshot đã kiểm chứng ở phiên bản n**, rồi chỉ phát lại những event sau n.

Để an toàn cần bảo đảm snapshot **khớp phiên bản log**, không bỏ sót hoặc lặp sự kiện sai; cũng phải quản lý thay đổi schema của những event cũ.

### 22.3. CQRS không bắt buộc phản hồi tức thời

Trong mô hình command/query tách biệt, một lệnh được chấp nhận có thể cập nhật **write model** trước, sau đó event cập nhật **read model**. Nếu read model xử lý bất đồng bộ, kết quả truy vấn có thể **tạm thời chưa phản ánh lệnh vừa thực hiện**.

Điều này gọi là **eventual consistency** trong phạm vi cụ thể. UI phải biết khi nào được nói “đã lưu”, khi nào cần hiển thị “đang đồng bộ”, và có cần **read-your-writes** theo người dùng hay không.

## 23. Môi trường nào phát sinh sự kiện?

Phong cách hướng sự kiện xuất hiện từ giao diện cá nhân tới hạ tầng của hệ điều hành và cơ sở dữ liệu.

### 23.1. Hệ điều hành

Các nguồn có thể gồm:

- Tín hiệu tiến trình yêu cầu dừng hoặc tải lại cấu hình.
- Sự kiện hoàn tất hoặc sẵn sàng I/O.
- Thay đổi trạng thái thiết bị.
- Sự kiện filesystem watcher cho biết tệp/thư mục có thay đổi.

Một filesystem watcher có thể gửi **nhiều thông báo cho một thao tác của người dùng**, gộp thay đổi hoặc bỏ sót thông báo khi quá tải tùy hệ điều hành/API. Vì vậy, nếu một ứng dụng cần **bảo đảm nội dung hiện tại**, watcher thường chỉ nên là **tín hiệu để đọc/đồng bộ lại** thay vì nguồn sự thật duy nhất.

### 23.2. Mạng và socket

Một event `SocketReadable` có thể chỉ có nghĩa “có thể đọc một phần dữ liệu”. Một thông điệp ứng dụng có thể:

- Bị chia thành nhiều lần đọc.
- Đến cùng lúc với phần của thông điệp khác.
- Chứa dữ liệu chưa đủ để parse hoàn chỉnh.

Handler phải duy trì **bộ đệm và trạng thái parser**, không mặc định “một event đọc được là một thông điệp hoàn chỉnh”. Đây là sự khác nhau giữa **ranh giới I/O** và **ranh giới bản tin ứng dụng**.

### 23.3. Cơ sở dữ liệu

Cơ sở dữ liệu có thể tham gia pipeline sự kiện bằng:

- Event được ứng dụng tạo khi một giao dịch nghiệp vụ thành công.
- **Outbox** ghi cùng transaction với dữ liệu nghiệp vụ, rồi chuyển event ra broker.
- **Change Data Capture (CDC)** quan sát thay đổi dữ liệu từ log DB theo cơ chế cụ thể.

CDC cho biết **dữ liệu thay đổi**, nhưng việc diễn giải một lần UPDATE thành “đơn hàng đã thanh toán” cần hiểu **ngữ nghĩa nghiệp vụ**. Một thay đổi row cấp thấp không luôn tương đương một domain event rõ nghĩa.

### 23.4. Thiết bị, bộ đo và hệ thống thời gian thực

Luồng cảm biến, vị trí, âm thanh, video hoặc telemetry thường có tần suất cao. Tại đây, các quyết định **độ trễ**, **bỏ mẫu**, **buffer giới hạn**, **đồng bộ thời gian** và **ưu tiên** có thể quan trọng hơn việc xử lý mỗi event thành một tác vụ DB.

Không có một chính sách xử lý chung phù hợp từ một nút bấm cho tới một luồng hàng triệu mẫu mỗi giây.

## 24. Atomicity giữa cập nhật trạng thái và phát sự kiện

Giả sử một handler thực hiện:

```text
1. Lưu tiến độ đã hoàn thành vào DB.
2. Publish ProgressUpdated vào message broker.
```

Nếu bước 1 thành công nhưng bước 2 thất bại, **dữ liệu đã đổi nhưng consumer khác không được thông báo**. Nếu phát event trước khi commit và sau đó transaction bị rollback, consumer có thể phản ứng với một thay đổi **chưa từng trở thành sự thật bền vững**.

### 24.1. Transactional outbox

Một cách xử lý là ghi **dữ liệu nghiệp vụ và một bản ghi outbox** trong **cùng transaction DB**:

```sql
BEGIN;

UPDATE course_progress
SET completed_payload = :new_payload,
    version = version + 1
WHERE learner_id = :learner_id
  AND version = :expected_version;

-- Trong ứng dụng phải xác nhận UPDATE thành công
-- đúng một bản ghi trước khi tạo event tương ứng.
INSERT INTO event_outbox (
    event_id, event_type, aggregate_id, payload
) VALUES (
    :event_id, 'ProgressUpdated', :learner_id, :event_payload
);

COMMIT;
```

Đây là **mẫu SQL khái niệm**, không phải mã tự chạy đầy đủ: cần lược đồ, ràng buộc, xác nhận số hàng cập nhật và cơ chế transaction theo DB đang dùng. Một **outbox relay** đọc bản ghi chưa gửi và publish tới broker; sau khi broker xác nhận, relay đánh dấu đã giao theo hợp đồng.

### 24.2. Outbox không tự ngăn trùng

Relay có thể publish thành công rồi chết **trước khi ghi nhận đã publish**. Khi chạy lại, nó phát cùng event lần nữa. Vì vậy consumer vẫn nên xử lý **idempotency** và lưu dấu xử lý trùng thích hợp.

### 24.3. Không phải mọi side effect cùng nằm trong DB transaction

Gửi email, gọi API thanh toán, ghi file hoặc cập nhật một dịch vụ khác thường không nằm trong cùng transaction DB. Muốn phối hợp phải xác định **ranh giới nhất quán**, cách retry và bù trừ. Không thể chỉ dựa vào `try/except` để biến nhiều hệ thống độc lập thành một giao dịch nguyên tử.

## 25. Bảo mật và dữ liệu không tin cậy trong event

Event đến từ browser, thiết bị, network hoặc broker không nên được mặc định là đáng tin cậy. Một handler cần bảo vệ:

- **Xác thực nguồn:** ai có quyền phát loại event này?
- **Phân quyền thực thể:** người dùng có quyền sửa tiến độ của học viên đó không?
- **Định dạng và miền giá trị:** mã bài có hợp lệ, timestamp/schema có đúng không?
- **Giới hạn kích thước:** payload quá lớn có thể làm cạn bộ nhớ.
- **Dữ liệu nhạy cảm:** event log, DLQ, tracing có thể lưu thông tin cá nhân.
- **Chống phát lại:** một event cũ có thể được gửi lại với ý đồ xấu hoặc do retry hợp lệ.

### 25.1. Event không mang toàn bộ quyền của người gửi

Nếu một service tin rằng `ProgressUpdated(learner_id="sv-02")` luôn hợp lệ chỉ vì event có trường `learner_id`, một đối tượng không được phân quyền có thể tác động đến trạng thái của người khác. Cần xác định **trust boundary** và bằng chứng ủy quyền/nguồn phát theo kiến trúc.

### 25.2. Không đưa bí mật vào payload nếu không cần thiết

Token truy cập, mật khẩu, khóa riêng và dữ liệu học viên nhạy cảm không nên được phát rộng rãi chỉ để một handler biết “đã thay đổi”. Dùng **định danh và payload tối thiểu**, cơ chế kiểm soát truy cập broker/queue, mã hóa và thời hạn lưu phù hợp.

### 25.3. Kiểm tra dữ liệu ở biên

Ví dụ:

```python
def parse_event(raw: object) -> Event:
    if not isinstance(raw, dict):
        raise ValueError("Event phải là object")
    needed = ("kind", "learner_id", "lesson_id")
    if not all(
        key in raw and isinstance(raw[key], str) and raw[key]
        for key in needed
    ):
        raise ValueError("Thiếu trường chuỗi bắt buộc")
    return Event(
        kind=raw["kind"],
        learner_id=raw["learner_id"],
        lesson_id=raw["lesson_id"],
    )


assert parse_event({
    "kind": "LessonCompleted",
    "learner_id": "sv-01",
    "lesson_id": "cs-01",
}) == Event("LessonCompleted", "sv-01", "cs-01")
```

Hàm minh họa kiểm tra **hình dạng dữ liệu**. Trong ứng dụng thật còn cần giới hạn độ dài, schema version, quyền phát, quan hệ giữa học viên và khóa học. **Type hints của Python không tự xác thực JSON không tin cậy.**

## 26. Độ phức tạp và chi phí của event handler

Chi phí không thể chỉ tính từ “có event bus” hay “dùng `async`”. Cần đếm các thao tác thực sự.

### 26.1. Dispatch đồng bộ

Với bus `EventBus` ở mục 7:

- Tra cứu `dict` theo `kind` thường có chi phí trung bình `O(1)` theo mô hình bảng băm.
- Tạo tuple từ h handler đã đăng ký tốn `O(h)` thời gian và bộ nhớ tạm.
- Gọi tuần tự h handler tốn ít nhất `Ω(h)` nếu từng handler phải được gọi.
- Tổng thời gian là `O(h + Σ cost(handler_i))` với giả định truy cập dict trung bình hằng số.

Nếu một handler gửi truy vấn DB mất hàng chục mili giây, phần I/O có thể chi phối tổng thời gian hơn chi phí tìm callback.

### 26.2. Queue và bộ nhớ

Queue có C ô lưu **C tham chiếu tới event** có bộ nhớ container `O(C)`, nhưng đối tượng payload có thể lớn hơn nhiều. Nếu queue không giới hạn và không kịp tiêu thụ, bộ nhớ tăng theo **số event đang chờ**.

Số subscriber cũng ảnh hưởng: một event fan-out tới h subscriber có thể tạo **h tác vụ** hoặc **h thông điệp**. Tăng h làm tăng tổng công việc, dù producer chỉ phát một event.

### 26.3. Bảng chi phí điển hình

| Thao tác | Chi phí khái niệm | Chú ý |
| --- | --- | --- |
| Dispatch một event tới h callback đồng bộ | `O(h)` cộng chi phí callback | Handler chậm có thể chặn producer |
| Thêm vào queue có chỗ | Thường `O(1)` | Có thể kèm đồng bộ hoặc serialize |
| Lấy từ queue | Thường `O(1)` | Không tính chờ có event |
| Phát qua mạng | Phụ thuộc kích thước payload, giao thức và độ trễ | Có thể thất bại hoặc retry |
| Xử lý e sự kiện độc lập, mỗi cái `O(1)` | `O(e)` | Giả định không phát sinh thêm và không I/O lớn |
| Phát lại e event từ log | Ít nhất `Ω(e)` lần áp dụng | Có thể giảm thời gian bằng snapshot |

Không nên dùng `O(1)` để mô tả **thời gian chờ I/O** chỉ vì thao tác queue không dời mảng dữ liệu.

## 27. Quan sát hệ thống hướng sự kiện

Trong chương trình đồng bộ, stack trace có thể cho thấy tuyến lời gọi tương đối trực tiếp. Trong hệ thống event-driven bất đồng bộ, một yêu cầu có thể đi qua nhiều queue, retry và worker. Để gỡ lỗi, cần đủ dữ liệu quan sát.

### 27.1. Các trường log hữu ích

```json
{
  "event_id": "evt-1024",
  "correlation_id": "req-503",
  "handler": "ProgressProjection",
  "attempt": 2,
  "outcome": "processed",
  "processing_ms": 14
}
```

Không nên log nguyên payload nhạy cảm nếu chỉ cần event ID, loại, thời điểm và trạng thái. Log cũng cần **giới hạn dung lượng và thời gian lưu**.

### 27.2. Metrics quan trọng

- **Input rate:** số event được nhận mỗi giây.
- **Processing rate:** số event xử lý hoàn tất mỗi giây.
- **Lag/backlog:** số và tuổi các event chờ.
- **Error rate:** tỷ lệ lỗi, số lần retry và số đưa vào DLQ.
- **Handler latency:** thời gian xử lý, kể cả phân vị cao.
- **Drop/reject rate:** số event bị từ chối hoặc bỏ theo chính sách.

Nếu producer phát 1.000 event/s và consumer xử lý 900 event/s liên tục, chỉ nhìn “handler trung bình chạy nhanh” có thể che giấu backlog đang tăng.

### 27.3. Correlation ID khác event ID

Một yêu cầu người dùng có thể sinh **nhiều event** với các `event_id` khác nhau nhưng chia sẻ **correlation_id**. Không nên dùng correlation ID làm khóa chống trùng của từng event, vì như vậy có thể loại nhầm các event khác nhau của cùng một quy trình.

## 28. Kiểm thử một chương trình hướng sự kiện

Kiểm thử cần quan tâm không chỉ “handler đã chạy” mà còn **trạng thái sau event**, **đường lỗi**, **thứ tự**, **bộ đếm tác động phụ** và **hủy đăng ký**.

### 28.1. Unit test handler tách khỏi event bus

Với hàm thuần `next_completed` đã định nghĩa ở mục 9:

```python
def test_transition() -> None:
    before = frozenset({"cs-01"})
    after = next_completed(before, "logic-01")

    assert before == frozenset({"cs-01"})
    assert after == frozenset({"cs-01", "logic-01"})
    assert next_completed(after, "logic-01") == after


test_transition()
```

Phép thử xác nhận **không sửa trạng thái cũ** và tính idempotent của phép thêm mã bài vào tập. Nó không kiểm tra lưu bền hay event ACK.

### 28.2. Kiểm thử event bus và unsubscribe

```python
def test_event_bus() -> None:
    bus = EventBus()
    calls: list[str] = []

    def handler(event: Event) -> None:
        calls.append(event.lesson_id)

    bus.subscribe("LessonCompleted", handler)
    bus.publish(Event("LessonCompleted", "sv-01", "cs-01"))
    bus.unsubscribe("LessonCompleted", handler)
    bus.publish(Event("LessonCompleted", "sv-01", "logic-01"))

    assert calls == ["cs-01"]


test_event_bus()
```

### 28.3. Kiểm thử handler lỗi

```python
def test_fail_fast_dispatch() -> None:
    bus = EventBus()
    called: list[str] = []

    def broken(_event: Event) -> None:
        raise RuntimeError("Lỗi thử nghiệm")

    def later(_event: Event) -> None:
        called.append("later")

    bus.subscribe("X", broken)
    bus.subscribe("X", later)

    try:
        bus.publish(Event("X", "sv-01", "cs-01"))
    except RuntimeError:
        pass
    else:
        raise AssertionError("Handler lỗi phải làm publish thất bại")

    assert called == []  # Bus đồng bộ này dừng tại handler lỗi.


test_fail_fast_dispatch()
```

Đây là **đặc tả của bus đã viết**, không phải luật chung của mọi thư viện sự kiện.

### 28.4. Kiểm thử thời gian bằng đồng hồ giả

Một thiết kế debounce/throttle phụ thuộc timer. Thay vì dựa hoàn toàn vào `sleep` thật (dễ chậm và không ổn định), có thể:

1. Truyền nguồn thời gian/timer qua giao diện.
2. Lập lịch các event ở mốc thời gian mô phỏng.
3. Chủ động đẩy thời gian giả qua mốc timeout.
4. Kiểm tra số lần callback và thứ tự kết quả.

Đối với hiệu năng và tích hợp với event loop thật, vẫn cần **integration test** trên runtime tương ứng. Đồng hồ giả giúp kiểm thử logic thời gian, không chứng minh scheduler OS luôn gọi callback đúng thời điểm.

### 28.5. Ma trận ca thử

| Tình huống | Điều cần kiểm tra |
| --- | --- |
| Không có subscriber | Publish không làm phát sinh side effect ngoài hợp đồng |
| Nhiều subscriber | Thứ tự, số lượt gọi theo chính sách dispatch |
| Subscriber được hủy đăng ký | Không còn nhận event mới |
| Subscriber lỗi | Chính sách fail-fast hoặc cách ly được áp dụng đúng |
| Event trùng `event_id` | Không tạo tác động trùng ngoài ý muốn |
| Event ngược thứ tự | Phát hiện version cũ hoặc áp dụng chính sách phù hợp |
| Queue đầy | Chờ/từ chối/bỏ theo đúng lựa chọn nghiệp vụ |
| Consumer dừng giữa chừng | Không ACK thành công giả; có cơ chế phục hồi |
| Timer hủy/đổi lịch | Không gọi callback đã hết hiệu lực |
| Payload thiếu/không hợp lệ | Từ chối trước khi thay đổi trạng thái |
| DB commit thành công, publish thất bại | Outbox/retry theo hợp đồng |

## 29. Quy trình thiết kế một luồng sự kiện đáng tin cậy

Khi nhận yêu cầu “cập nhật khi có sự kiện”, đừng bắt đầu bằng lựa chọn framework. Hãy làm rõ:

1. **Nguồn thay đổi:** người dùng, timer, OS, network, DB hay dịch vụ khác?
2. **Loại thông điệp:** command yêu cầu làm, event đã xảy ra hay thông báo trạng thái?
3. **Ranh giới sự thật:** khi nào thay đổi được coi là thành công và đã được lưu?
4. **Payload:** dữ liệu tối thiểu, ID, schema version và correlation ID nào cần thiết?
5. **Cách dispatch:** đồng bộ, queue nội bộ, coroutine hay broker?
6. **Ai xử lý:** có bao nhiêu subscriber, mỗi người có trách nhiệm nào?
7. **Bất biến trạng thái:** event được phép áp dụng ở trạng thái nào?
8. **Thứ tự:** cần ordering toàn cục, theo học viên hay không yêu cầu?
9. **Delivery:** có thể mất, giao lại hay phát trùng không?
10. **Tác động phụ:** DB, mạng, email cần transaction hoặc idempotency nào?
11. **Tải:** dung lượng queue, backpressure, retry và DLQ ra sao?
12. **Dừng:** handler/consumer hủy hoặc shutdown như thế nào?
13. **Bảo mật:** ai có quyền phát/đọc, payload có thông tin nhạy cảm không?
14. **Kiểm thử:** có fake clock, fake subscriber, mô hình trạng thái và test xung đột không?
15. **Quan sát:** event_id, correlation_id, lag, lỗi và số bị bỏ được ghi nhận thế nào?

### 29.1. Bảng tóm tắt lựa chọn

| Nếu bài toán cần... | Giải pháp thường cân nhắc |
| --- | --- |
| Phản ứng click UI | Callback với vòng đời listener rõ |
| Nhiều kết nối mạng chờ I/O | Event loop, I/O bất đồng bộ |
| Chuyển công việc trong một tiến trình đa luồng | Queue có cơ chế thread-safe |
| Xử lý nhiều coroutine cùng event loop | `asyncio.Queue` hoặc primitive thích hợp |
| Giữ N mẫu gần nhất | Ring buffer hoặc deque giới hạn với chính sách drop rõ |
| Xử lý sự kiện phải bền qua restart | Queue/broker/log có bảo đảm lưu bền phù hợp |
| Đồng bộ DB và thông báo nghiệp vụ | Transactional outbox hoặc cơ chế tương đương |
| Dựng lại state từ lịch sử | Event sourcing với snapshot/version hợp lệ |
| Biến đổi dòng sự kiện khai báo | Reactive operators/streams |
| Tính giá trị thuần từ đầu vào | Hàm trực tiếp, không nhất thiết cần event bus |

## 30. Bài tập thực hành có đáp án

### Bài 1 — Phân biệt command và event

**Đề:** Một học viên nhấn nút gửi bài, server kiểm tra rồi từ chối vì đã quá hạn. Trong ba tên `SubmitAssignment`, `AssignmentSubmitted` và `SubmissionRejected`, tên nào phù hợp cho yêu cầu, tên nào phù hợp với kết quả?

**Đáp án:** `SubmitAssignment` là **command** yêu cầu xử lý. Nếu server từ chối, **không** được phát `AssignmentSubmitted` để khẳng định nộp thành công; có thể phát `SubmissionRejected` hoặc trả kết quả lỗi theo hợp đồng. Loại event chỉ phản ánh **điều đã thật sự xảy ra**.

### Bài 2 — Thành phần hệ thống

**Đề:** Một dịch vụ nhận event từ socket, đưa vào hàng đợi rồi worker chấm bài. Hãy xác định nguồn event, queue, consumer và state store.

**Đáp án:** Socket/adapter mạng là **nguồn nhận dữ liệu**; sau bước parse và xác thực, thành phần phát sự kiện là **producer**; hàng đợi đóng vai trò **queue**; worker chấm bài là **consumer/handler**; DB lưu lượt nộp/điểm là **state store**. Một thông báo socket có dữ liệu sẵn sàng **chưa tự là event nghiệp vụ đã chấp nhận**.

### Bài 3 — Callback đồng bộ

**Đề:** Bus ở mục 7 có hai handler A rồi B cho cùng loại event. A ném `ValueError`; B có chạy không?

**Đáp án:** Với `EventBus.publish` đã viết, **không**. Hàm phát gọi handler tuần tự và không bắt ngoại lệ; `ValueError` thoát khỏi `publish` trước khi B được gọi. Một event bus khác có thể có chính sách cách ly lỗi nên không được tổng quát hóa kết quả này cho mọi thư viện.

### Bài 4 — Đăng ký trùng

**Đề:** Cùng một callback được gọi `bus.subscribe("X", callback)` hai lần, sau đó phát một event X. Callback chạy mấy lần?

**Đáp án:** **Hai lần** với lớp `EventBus` đơn giản vì danh sách lưu cả hai lần đăng ký. Nếu muốn hành vi duy nhất, cần thay hợp đồng hoặc dùng cơ chế chống đăng ký trùng. Không tự giả định mọi event bus đều deduplicate.

### Bài 5 — Hủy đăng ký và tài nguyên

**Đề:** Một màn hình GUI đóng nhưng callback của nó vẫn nằm trong event bus toàn cục. Nêu hai vấn đề có thể xảy ra.

**Đáp án:** Callback có thể **cập nhật view đã đóng** và gây lỗi; event bus vẫn giữ tham chiếu đến callback/đối tượng nên làm **giữ sống tài nguyên không cần thiết**. Hãy hủy đăng ký tại vòng đời đóng màn hình và hủy các tác vụ không còn giá trị.

### Bài 6 — Async không tự là song song

**Đề:** Một handler được khai báo `async def` nhưng bên trong chạy vòng tính toán nặng không có `await`. Các coroutine khác có chắc được phục vụ kịp thời không?

**Đáp án:** **Không.** Coroutine không nhường quyền trong khi chạy đoạn CPU-bound; nó có thể chặn event loop. Cần chia nhỏ công việc, đưa việc CPU nặng sang worker phù hợp hoặc thiết kế lịch thực thi khác.

### Bài 7 — Queue đầy

**Đề:** Một ứng dụng dùng `asyncio.Queue(maxsize=10)`. Producer vẫn tạo 100.000 tác vụ cùng chờ `queue.put`. Queue có giới hạn 10 có chắc ứng dụng không tốn thêm bộ nhớ đáng kể không?

**Đáp án:** **Không.** Queue lưu tối đa 10 phần tử đang chờ tiêu thụ, nhưng các **coroutine/task đang chờ put** cũng cần tài nguyên. Phải giới hạn producer đồng thời hoặc số công việc đang chờ ở toàn pipeline.

### Bài 8 — Thứ tự hoàn thành

**Đề:** A rồi B được lấy khỏi queue FIFO bởi hai worker, A mất 10 giây, B mất 1 giây. Điều gì được bảo đảm và điều gì không?

**Đáp án:** Theo giả định, **thứ tự lấy** là A rồi B. **Thứ tự hoàn thành không được FIFO bảo đảm**; B có thể xong trước A. Nếu nghiệp vụ cần trạng thái cập nhật theo thứ tự, cần cơ chế phân vùng/tuần tự hóa/version hoặc thiết kế chuyển trạng thái phù hợp.

### Bài 9 — Debounce

**Đề:** Người dùng gõ ở t=0, 100, 250 và 400 ms. Debounce trailing 300 ms, không gõ thêm. Khi nào có thể xử lý chuỗi cuối?

**Đáp án:** Dự kiến vào **t=700 ms** (400+300), nếu timer được chạy theo lịch. Các lần gõ trước bị thay lịch. Thời điểm handler thực tế có thể trễ vì event loop bận.

### Bài 10 — Debounce hay throttle?

**Đề:** (a) Tìm kiếm khi người dùng ngừng gõ; (b) cập nhật chỉ báo vị trí cuộn tối đa 10 lần/giây. Chọn kỹ thuật nào?

**Đáp án:** (a) **Debounce trailing**, chờ khoảng yên lặng. (b) **Throttle**, giới hạn tần suất; cần quyết định có xử lý leading/trailing không. Cả hai không phù hợp để âm thầm bỏ các giao dịch bắt buộc xử lý.

### Bài 11 — Phát event quá sớm

**Đề:** Handler gửi `ProgressUpdated` tới broker, rồi giao dịch DB cập nhật tiến độ thất bại và rollback. Rủi ro là gì?

**Đáp án:** Consumer có thể phản ứng với một thay đổi **chưa tồn tại trong trạng thái DB được commit**, dẫn đến thông báo thành công giả hoặc projection sai. Có thể ghi dữ liệu và outbox trong cùng transaction, rồi phát event sau commit theo một cơ chế tin cậy.

### Bài 12 — Outbox và giao lại

**Đề:** Relay phát một event thành công nhưng chết trước khi đánh dấu outbox đã phát. Khi khởi động lại điều gì xảy ra?

**Đáp án:** Relay **có thể phát lại cùng event**. Outbox giải quyết khoảng cách giữa commit dữ liệu và lưu ý định phát, nhưng không tự cung cấp xử lý một lần tuyệt đối. Consumer cần **idempotency**, thường qua event ID và ghi nhận đã xử lý theo transaction phù hợp.

### Bài 13 — Tính idempotent của phép thêm tập

**Đề:** Với `C={"cs-01"}`, event hoàn thành `"logic-01"` đến ba lần. Nếu handler cập nhật bằng phép hợp tập, trạng thái cuối là gì?

**Đáp án:** `{"cs-01","logic-01"}`. Phép hợp cùng phần tử nhiều lần không đổi tập sau lần đầu. Nhưng nếu handler đồng thời **gửi email mỗi lần nhận**, toàn bộ handler **không idempotent về tác động bên ngoài** dù phần tập là idempotent.

### Bài 14 — Bộ đếm không idempotent

**Đề:** Handler cập nhật `attempt_count += 1` mỗi khi nhận event `AttemptSubmitted`. Nếu broker giao lại cùng `event_id`, điều gì sai?

**Đáp án:** Bộ đếm tăng **hai lần cho một sự kiện logic**. Cần nhận diện event đã xử lý và chỉ cập nhật một lần trong phạm vi transaction. Không được dựa vào việc event mang cùng `lesson_id` để gom tất cả: hai lượt nộp **khác event_id** vẫn có thể là hai lượt thật.

### Bài 15 — Chuyển trạng thái không hợp lệ

**Đề:** Một event `GradingFinished` được xử lý khi trạng thái bài vẫn `draft`. Có nên vô điều kiện đặt trạng thái thành `graded` không?

**Đáp án:** Không, nếu hợp đồng yêu cầu bài phải được nộp và bắt đầu chấm trước đó. Handler cần từ chối, giữ chờ, đồng bộ lại hoặc xử lý theo quy tắc ordering đã công bố. Không nên tự bỏ qua bất biến trạng thái.

### Bài 16 — Version và sự kiện đảo thứ tự

**Đề:** State hiện có `version=8`, event tới có `version=7`. Nếu event này chỉ mang trạng thái cũ, nên xử lý thế nào?

**Đáp án:** Theo hợp đồng version đơn điệu, có thể **bỏ qua hoặc ghi nhận event cũ**, không ghi đè state phiên bản 8 bằng 7. Nhưng nếu event là một phép nghiệp vụ khác không thể bỏ qua, cần một cơ chế sắp thứ tự/áp dụng riêng; không có quy tắc chung “bỏ mọi event có timestamp cũ”.

### Bài 17 — Event sourcing và trạng thái cuối

**Đề:** Cho log `["cs-01","logic-01","cs-01"]` và phép cập nhật `C' = C ∪ {lesson_id}` từ tập rỗng. Tập hoàn thành cuối là gì? Có thể suy số lần học từng bài từ tập này không?

**Đáp án:** `{"cs-01","logic-01"}`. Tập cuối không giữ số lần xuất hiện; để biết hai lần có `"cs-01"`, cần truy vấn **log gốc** hoặc phép chiếu trạng thái có lưu bộ đếm.

### Bài 18 — Event-driven khác event sourcing

**Đề:** Ứng dụng có callback khi nhấn nút, cập nhật màn hình nhưng không lưu log. Nó có phải event-driven không? Có phải event sourcing không?

**Đáp án:** **Có** về event-driven vì hành vi được kích hoạt bởi click. **Không** về event sourcing vì không dùng **nhật ký sự kiện làm nguồn sự thật** để dựng lại trạng thái.

### Bài 19 — Xử lý lỗi lâu dài

**Đề:** Một event có schema không hợp lệ được retry vô hạn mỗi 10 ms. Rủi ro và cách xử lý?

**Đáp án:** Retry không sửa được lỗi schema; nó tạo backlog, tải CPU/mạng, log và có thể chặn event hợp lệ. Cần phân loại lỗi **không thể phục hồi**, ghi nhận/cách ly vào DLQ theo chính sách, alert và công cụ xử lý lại sau khi schema/handler được sửa.

### Bài 20 — Tính toán độ phức tạp

**Đề:** Bus đồng bộ tạo tuple từ h subscriber rồi gọi từng callback; mỗi callback mất `O(1)` CPU. Độ phức tạp dispatch một event?

**Đáp án:** `Θ(h)` thời gian và `O(h)` bộ nhớ tạm cho tuple snapshot. Nếu có e event độc lập, chi phí tổng có thể `Θ(eh)` khi mọi event đều đi đến h handler; nếu callback gọi I/O hoặc phát thêm event, phải tính các chi phí khác.

### Bài 21 — Chọn công cụ

**Đề:** Một chương trình chỉ cần tính `max(scores)` cho một list đã có trong bộ nhớ. Có nên tạo event bus, subscriber và message broker để giải không?

**Đáp án:** Thông thường **không**. Đây là phép tính tuần tự/thuần đơn giản; một hàm trực tiếp rõ ràng và ít chi phí hơn. Chỉ đưa event-driven vào nếu yêu cầu của hệ thống thực sự là **tự cập nhật khi nguồn dữ liệu thay đổi** hoặc cần phối hợp bất đồng bộ.

### Bài 22 — Thiết kế kiểm thử

**Đề:** Một handler gửi thông báo dựa trên thời gian hệ thống và event `ProgressUpdated`. Làm cách nào kiểm thử không phụ thuộc đồng hồ thật và không gửi email thật?

**Đáp án:** Truyền **clock giả** trả thời điểm cố định và **notifier giả** lưu các lần gọi vào danh sách. Phát event có ID/payload đã định rồi kiểm tra trạng thái, số lần notifier gọi, nội dung, retry và xử lý trùng. Kiểm thử này không thay thế kiểm thử tích hợp với dịch vụ email thật.

## 31. Những sai lầm phổ biến

| Sai lầm | Hệ quả | Hướng xử lý |
| --- | --- | --- |
| Đổi tên command thành event mà không kiểm tra trạng thái | Khẳng định nghiệp vụ chưa xảy ra | Phân biệt yêu cầu và sự kiện đã thành công |
| Coi callback là luôn bất đồng bộ | Hiểu sai thời điểm và chuỗi lỗi | Đọc hợp đồng dispatch |
| Coi `async` là song song CPU | Handler nặng làm nghẽn event loop | Worker/chia việc đúng môi trường |
| Không hủy listener | Gọi vào màn hình cũ, giữ tài nguyên | Quản lý vòng đời subscribe/unsubscribe |
| Publish vô điều kiện từ mọi handler | Tạo chu trình sự kiện vô hạn | Xác định tiến triển, điều kiện dừng |
| Suy FIFO đồng nghĩa FIFO hoàn thành | Sai thứ tự trạng thái khi nhiều worker | Phân vùng, version, tuần tự hóa |
| Không chống event trùng | Tăng bộ đếm/gửi thông báo lặp | Idempotency theo event ID |
| Trả thành công trước khi commit nhưng không có chính sách rõ | Người dùng thấy trạng thái giả | Phân biệt accepted, persisted, processed |
| Emit event trước commit | Consumer phản ứng với thay đổi rollback | Outbox hoặc cơ chế tin cậy tương đương |
| Giả định outbox loại hết trùng | Relay có thể phát lại | Consumer xử lý trùng |
| Bắt mọi ngoại lệ rồi bỏ qua | Giấu lỗi, mất sự kiện | Chính sách retry/DLQ/alert |
| Retry vô hạn với lỗi dữ liệu | Tạo backlog độc hại | Phân loại lỗi, giới hạn retry |
| Queue lớn giải quyết mọi quá tải | Độ trễ và bộ nhớ tiếp tục tăng | Backpressure và kiểm soát tốc độ |
| Dùng timestamp làm thứ tự tuyệt đối | Lỗi đồng hồ, đảo thứ tự | Version/sequence theo thực thể |
| Hiểu event-driven là event sourcing | Thiết kế lưu trữ sai mục tiêu | Phân biệt kiến trúc phản ứng và log nguồn sự thật |
| Event payload chứa quá nhiều thông tin cá nhân | Mở rộng bề mặt rò rỉ dữ liệu | Payload tối thiểu, kiểm soát truy cập |
| Chỉ kiểm thử đường thành công | Lỗi khi retry, hủy, đảo thứ tự | Thử cả lỗi, trùng, quá tải, shutdown |
| Dùng event bus cho mọi phép tính nhỏ | Tăng độ phức tạp không cần thiết | Dùng hàm trực tiếp khi phù hợp |

## 32. Tổng kết

**Lập trình hướng sự kiện** là phong cách tổ chức chương trình để **phản ứng với những thay đổi từ môi trường và từ các thành phần phần mềm**. Một hệ thống có thể bao gồm nguồn event, dispatcher/event loop, queue, callback, handler, trạng thái và adapter tạo tác động bên ngoài. Việc một đoạn mã chạy **khi sự kiện xuất hiện** khác với việc ta gọi trực tiếp nó theo một thứ tự tuần tự cố định.

Để xây dựng chương trình đúng, cần phân biệt **command, event và state**, xác định **điều kiện hợp lệ của chuyển trạng thái**, quản lý **vòng đời subscription** và không nhầm **đã phát/đã nhận** với **đã xử lý/đã commit**. Với xử lý bất đồng bộ hoặc phân tán, phải làm rõ **thứ tự, khả năng giao lại, idempotency, retry, backpressure, khả năng lưu bền và việc hủy công việc**. Event bus, generics hay `asyncio` không tự cung cấp những bảo đảm nghiệp vụ đó.

Trong nền tảng học tập, GUI click, API nộp bài, chấm điểm, cập nhật tiến độ và gửi thông báo có thể tạo thành một **pipeline hướng sự kiện** rõ trách nhiệm. Tuy nhiên, những phép tính đơn giản như xác định đạt/chưa đạt vẫn nên là **hàm thuần hoặc hàm gọi trực tiếp** nếu không cần điều phối sự kiện. Khi đặt event-driven đúng chỗ và giữ hợp đồng rõ ràng, người học có thể mở rộng cùng nguyên tắc sang **hệ điều hành, I/O mạng, cơ sở dữ liệu, giám sát và các hệ thống xử lý dữ liệu thời gian thực**.
