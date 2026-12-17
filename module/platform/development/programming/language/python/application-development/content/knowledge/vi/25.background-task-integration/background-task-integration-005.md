# Kiểm chứng idempotency, retry và thời hạn xử lý với công việc giao trùng hoặc thất bại từng phần

> **Trọng tâm bài học:** Kiểm chứng kết quả nghiệp vụ, số lượt thử và thời hạn bằng các chuỗi giao trùng, lỗi trước/sau commit và đồng hồ giả. **Nguyên tắc cốt lõi:** Giữ danh tính thao tác ổn định, chốt dữ liệu cùng dấu vết hoàn tất, và không suy ra “chưa làm gì” chỉ từ một lỗi mất xác nhận.

## Mục tiêu học tập

- Phân biệt mã thao tác, mã lần giao và số lần thử để xác định đúng phạm vi chống trùng.
- Thiết kế ma trận lỗi trước/sau commit và kiểm tra các bất biến của điểm, outbox và nơi nhận.
- Tính lịch retry có backoff, giới hạn lượt thử và deadline không được đặt lại.
- Viết kiểm thử xác định cho giao trùng, xung đột nội dung và ranh giới thời gian bằng đồng hồ giả.
- Chỉ ra giới hạn của mô hình tuần tự so với giao dịch, tranh chấp khóa và phục hồi thực tế.

Một tác vụ nền không chỉ cần chạy thành công ở đường đi bình thường. Nó còn phải giữ đúng dữ liệu khi hàng đợi giao lại cùng một công việc, tiến trình dừng sau khi đã ghi dữ liệu, hoặc một lần thử mới bắt đầu quá sát thời hạn.

Trong bài này, ta dùng một ứng dụng Python giả lập việc cộng **điểm luyện tập**. Mỗi yêu cầu có mã thao tác riêng; kết quả được ghi vào kho cục bộ và một bản tin outbox để một nơi nhận giả lập có thể cập nhật bản sao. Mọi thứ chạy trong bộ nhớ, không có broker, cơ sở dữ liệu thật, HTTP, email hay dịch vụ bên ngoài. Đồng hồ và lỗi đều do kiểm thử điều khiển.

Mục tiêu không phải chứng minh một thư viện hàng đợi cụ thể đáng tin cậy. Mục tiêu là xác định các bất biến của ứng dụng, tạo đúng vị trí thất bại và kiểm tra rằng các bất biến vẫn giữ được.

## 1. Chuyển yêu cầu mơ hồ thành hợp đồng có thể kiểm thử

### Giao lại không đồng nghĩa với một yêu cầu mới

Giả sử yêu cầu “cộng 7 điểm” có mã thao tác **practice:42**. Một lần giao bị mất xác nhận nên cùng yêu cầu xuất hiện lần nữa.

- Đúng: hai lần giao cùng mã và cùng nội dung dẫn đến tổng cộng 7 điểm.
- Sai: hai lần giao dẫn đến 14 điểm.
- Cũng sai: mọi yêu cầu “cộng 7 điểm” đều bị coi là trùng nhau. Hai thao tác khác mã có thể đều hợp lệ.

**Idempotency** là tính chất áp dụng lại cùng một thao tác hợp lệ không làm thay đổi thêm kết quả nghiệp vụ đã được chốt. Nó không bắt buộc mọi lần gọi đều có cùng log, thời gian chạy hay số lần truy cập kho dữ liệu.

Phải phân biệt ít nhất ba đơn vị:

| Đơn vị | Ý nghĩa | Dùng để làm gì |
|---|---|---|
| Mã thao tác nghiệp vụ | Một ý định của người gọi, ổn định qua các lần gửi lại | Chống áp dụng kết quả hai lần |
| Mã bản tin/lần giao | Một bản tin hoặc một lần chuyển giao của hạ tầng | Điều tra đường đi của bản tin |
| Số lần thử | Số lượt xử lý thực sự đã được nhận để thực hiện | Giới hạn retry và theo dõi lỗi |

Không tạo mã thao tác mới trong mỗi lần retry. Ngược lại, một yêu cầu nghiệp vụ mới phải có mã mới, dù nội dung giống yêu cầu cũ.

### Các bất biến của ví dụ

Ta chọn hợp đồng sau trước khi viết kiểm thử:

1. Mỗi mã thao tác chỉ được cộng điểm nhiều nhất một lần vào kho nghiệp vụ.
2. Cùng mã nhưng khác nội dung bất biến là xung đột, không phải một retry hợp lệ.
3. Điểm, dấu vết hoàn tất và bản tin outbox được chốt cùng một giao dịch cục bộ.
4. Lỗi trước commit không để lại điểm hoặc outbox nửa vời.
5. Lỗi sau commit nhưng trước khi xác nhận không được làm mất kết quả đã chốt.
6. Mỗi lần thử được nhận xử lý chỉ tăng bộ đếm một lần; lần gọi đến quá sớm không tiêu hao lượt thử.
7. Không bắt đầu lượt mới khi đồng hồ đã đến thời hạn; trước commit cũng phải kiểm tra lại thời hạn.
8. Retry dừng khi hết lượt thử hoặc không còn thời gian cho thời điểm thử kế tiếp theo chính sách.
9. Outbox chưa được đánh dấu gửi xong có thể được chuyển lại; nơi nhận phải tự chống trùng theo mã sự kiện.

Các bất biến 1–5 nói về tính đúng đắn của kết quả. Các bất biến 6–8 nói về chính sách thực thi. Bất biến 9 giải quyết ranh giới giữa hai hệ thống. Không thể thay tất cả bằng một khẳng định chung chung rằng “queue hỗ trợ exactly once”.

### Chọn ngữ nghĩa thời hạn rõ ràng

“Timeout 5 giây” có thể nói về nhiều thứ:

- Thời gian chờ trong hàng đợi.
- Thời gian chạy của một lần thử.
- Tổng thời gian từ khi tiếp nhận yêu cầu đến khi hoàn tất.
- Thời điểm cuối được phép bắt đầu tác vụ.
- Thời điểm cuối được phép chốt thay đổi nghiệp vụ.

Trong mô hình này, deadline là **mốc tuyệt đối theo đồng hồ giả**, dùng chung qua mọi lần giao và retry. Tại thời điểm bằng deadline, không được bắt đầu hoặc commit. Hoàn tất ở mốc 4 với deadline 5 là hợp lệ; chạm mốc 5 thì không.

Đó là kiểm tra hợp tác tại các điểm kiểm soát, không phải bảo đảm hệ điều hành sẽ dừng công việc đúng một thời điểm cứng. Một lời gọi bên ngoài đã được chấp nhận có thể vẫn hoàn tất dù tiến trình phía gọi đã timeout. Khi kết quả bên ngoài chưa rõ, cần tra cứu hoặc đối soát bằng cùng mã thao tác, không mặc định rằng timeout có nghĩa “chưa xảy ra gì”.

### Luồng quyết định cần kiểm chứng

```mermaid
flowchart TD
    A["Nhận mã thao tác và nội dung"] --> B{"Fingerprint khớp bản ghi?"}
    B -- Không --> C["KeyConflict, không retry"]
    B -- "Có hoặc chưa có bản ghi" --> D{"Đã ở trạng thái cuối?"}
    D -- Có --> E["Trả trạng thái đã lưu"]
    D -- Không --> F{"Còn hạn và đến lịch?"}
    F -- "Quá hạn" --> G["expired"]
    F -- "Chưa đến lịch" --> H["waiting, không tăng lượt"]
    F -- "Hợp lệ" --> I["Nhận lượt và tiến đồng hồ giả"]
    I --> J{"Vẫn trước deadline?"}
    J -- Không --> G
    J -- Có --> K{"Lỗi trước commit?"}
    K -- Có --> L["Xét giới hạn lượt và lịch retry"]
    K -- Không --> M["Commit điểm, outbox và done"]
    M --> N["Trả done hoặc mô phỏng LostAck"]
    L -- "Còn lượt và lịch hợp lệ" --> O["retry và available_at"]
    L -- "Hết lượt hoặc thiếu thời gian" --> P["exhausted hoặc deadline_blocked"]
```

## 2. Thiết kế điểm quan sát và ma trận lỗi

Đừng chỉ kiểm tra giá trị trả về. Một worker có thể trả lỗi sau khi đã commit thành công, hoặc trả thành công trước khi dữ liệu thực sự bền vững.

Với mỗi ca, quan sát:

- Trạng thái thao tác và số lần thử được nhận.
- Tổng điểm và tập mã đã áp dụng.
- Nội dung, số lượng bản tin outbox.
- Thời điểm được phép thử tiếp.
- Tổng điểm, số mã sự kiện và số lần gọi ở nơi nhận giả lập.

Ma trận tối thiểu:

| Tình huống | Cách tạo có kiểm soát | Kỳ vọng chính |
|---|---|---|
| Giao trùng sau thành công | Gọi lại cùng yêu cầu | Điểm và outbox không tăng thêm |
| Cùng mã, khác nội dung | Đổi số điểm nhưng giữ mã | Báo xung đột, giữ nguyên kết quả cũ |
| Lỗi trước commit | Ném lỗi tại ranh giới trước commit | Không có thay đổi nghiệp vụ; lên lịch retry |
| Giao lại trước lịch retry | Không cho đồng hồ tiến | Không xử lý và không tăng lượt thử |
| Mất xác nhận sau commit | Ném lỗi ngay sau commit | Kết quả còn nguyên; giao lại chỉ đọc kết quả |
| Lỗi tạm thời liên tiếp | Tiêm lỗi ở mọi lượt hợp lệ | Dừng đúng giới hạn lượt thử |
| Hết thời hạn trước khi bắt đầu | Đặt đồng hồ bằng deadline | Không nhận lượt xử lý nào |
| Hết thời hạn trong lúc làm | Cho công việc tiêu thụ thời gian giả | Không commit tại/sau deadline |
| Lịch retry không còn nằm trong hạn | Đặt deadline sát thời điểm hiện tại | Dừng vì thiếu ngân sách thời gian |
| Nơi nhận đã áp dụng nhưng mất xác nhận | Gây lỗi giữa nhận và đánh dấu outbox | Gửi lại nhưng chỉ áp dụng sự kiện một lần |

Các lỗi mô phỏng ở đây là ngoại lệ thông thường và chuyển động của đồng hồ giả. Không cần dừng tiến trình thật, chờ bằng sleep hay tạo tác dụng phụ bên ngoài để kiểm tra các hợp đồng này.

## 3. Sản phẩm mẫu: mô hình Python chạy hoàn toàn trong bộ nhớ

Đoạn mã dưới đây có thể đặt trong **offline_model.py** của một dự án thực hành riêng dùng Python 3.10 trở lên. Sản phẩm gồm mô hình này và bộ kiểm thử ở mục 4, với kịch bản đầu-cuối bên dưới để đối chiếu đầu ra. Bài viết chỉ cung cấp mã mẫu, không yêu cầu triển khai một worker hay chạy hàng đợi thật.

Mô hình cố ý **tuần tự, một tiến trình**. Khối commit được xem là nguyên tử: lỗi chỉ được tiêm trước hoặc sau khối đó. Các phép gán Python trong khối không biến nó thành giao dịch thật và không chứng minh an toàn khi nhiều worker chạy đồng thời.

```python
from dataclasses import dataclass, field


class KeyConflict(Exception):
    """Cùng mã thao tác nhưng nội dung bất biến khác nhau."""


class TransientFailure(Exception):
    """Lỗi tạm thời được tạo bởi fixture."""


class LostAck(Exception):
    """Kết quả đã được chốt nhưng phía gọi không thấy xác nhận."""


@dataclass
class FakeClock:
    now: int = 0

    def advance(self, ticks: int) -> None:
        if ticks < 0:
            raise ValueError("clock cannot move backwards")
        self.now += ticks


@dataclass(frozen=True)
class Job:
    operation_id: str
    points: int
    deadline: int
    max_attempts: int = 3

    def fingerprint(self) -> tuple[int, int, int]:
        # Trong hợp đồng của ví dụ, cả ba trường đều bất biến.
        return (self.points, self.deadline, self.max_attempts)


@dataclass
class Record:
    fingerprint: tuple[int, int, int]
    state: str = "ready"
    attempts: int = 0
    available_at: int = 0


@dataclass(frozen=True)
class Event:
    event_id: str
    points: int


@dataclass
class MemoryDB:
    records: dict[str, Record] = field(default_factory=dict)
    total_points: int = 0
    applied: set[str] = field(default_factory=set)
    outbox: dict[str, Event] = field(default_factory=dict)
    sent: set[str] = field(default_factory=set)


TERMINAL = {"done", "expired", "deadline_blocked", "exhausted"}


def handle(
    db: MemoryDB,
    clock: FakeClock,
    job: Job,
    *,
    fault: str | None = None,
    work_ticks: int = 0,
) -> str:
    if (
        not job.operation_id
        or job.points <= 0
        or job.deadline < 0
        or job.max_attempts < 1
        or work_ticks < 0
    ):
        raise ValueError("invalid fixture")
    if fault not in {None, "before_commit", "after_commit"}:
        raise ValueError("unknown fault")

    record = db.records.get(job.operation_id)
    if record is None:
        record = Record(job.fingerprint(), available_at=clock.now)
        db.records[job.operation_id] = record
    elif record.fingerprint != job.fingerprint():
        raise KeyConflict(job.operation_id)

    # Kết quả đã chốt không bị đổi thành expired do giao lại muộn.
    if record.state in TERMINAL:
        return record.state

    if clock.now >= job.deadline:
        record.state = "expired"
        return record.state

    if clock.now < record.available_at:
        return "waiting"

    record.attempts += 1

    # Chỉ mô phỏng thời gian tính toán, không thực sự chờ.
    clock.advance(work_ticks)
    if clock.now >= job.deadline:
        record.state = "expired"
        return record.state

    try:
        if fault == "before_commit":
            raise TransientFailure("fixture failure before commit")
    except TransientFailure:
        if record.attempts >= job.max_attempts:
            record.state = "exhausted"
            return record.state

        delay = min(8, 2 ** (record.attempts - 1))
        next_at = clock.now + delay
        if next_at >= job.deadline:
            record.state = "deadline_blocked"
        else:
            record.state = "retry"
            record.available_at = next_at
        return record.state

    event = Event(
        event_id=f"practice-points:v1:{job.operation_id}",
        points=job.points,
    )

    # BEGIN COMMIT GIẢ LẬP:
    # Trong hệ thống thật, bốn thay đổi này phải cùng một transaction.
    db.total_points += job.points
    db.applied.add(job.operation_id)
    db.outbox[event.event_id] = event
    record.state = "done"
    # END COMMIT GIẢ LẬP

    if fault == "after_commit":
        raise LostAck("fixture failure after commit")
    return record.state


@dataclass
class MemorySink:
    received: dict[str, int] = field(default_factory=dict)
    total_points: int = 0
    calls: int = 0

    def accept(self, event: Event) -> str:
        self.calls += 1
        if event.event_id in self.received:
            if self.received[event.event_id] != event.points:
                raise KeyConflict(event.event_id)
            return "duplicate"

        # Đây cũng là một commit nguyên tử giả định ở phía nhận.
        self.received[event.event_id] = event.points
        self.total_points += event.points
        return "applied"


def relay_stub(
    db: MemoryDB,
    sink: MemorySink,
    event_id: str,
    *,
    lose_ack: bool = False,
) -> str:
    # Chỉ gọi một đối tượng trong bộ nhớ, không gửi qua mạng.
    if event_id in db.sent:
        return "already_marked"

    event = db.outbox[event_id]
    sink.accept(event)
    if lose_ack:
        raise LostAck("fixture failure after sink accepted")
    db.sent.add(event_id)
    return "sent"
```

### Kịch bản đầu-cuối và đầu ra mong đợi

Đầu vào là `db = MemoryDB()`, `sink = MemorySink()`, `clock = FakeClock(now=0)`, cùng `job = Job("practice:42", points=7, deadline=20, max_attempts=3)`. Đặt `event_id = "practice-points:v1:practice:42"`; mọi lần gọi dưới đây đều là lời gọi trong bộ nhớ.

| Bước | Thao tác với mô hình | Kết quả cần đối chiếu |
|---|---|---|
| 1 | `handle(db, clock, job, fault="before_commit")` tại mốc 0 | `retry`, attempts = 1, available_at = 1; điểm = 0, outbox rỗng |
| 2 | `clock.advance(1)`; `handle(db, clock, job, fault="after_commit")` | Ném `LostAck` nhưng record là `done`, attempts = 2; điểm = 7, một sự kiện outbox |
| 3 | `relay_stub(db, sink, event_id, lose_ack=True)` | Ném `LostAck`; nơi nhận có 7 điểm, calls = 1, bên gửi chưa đánh dấu |
| 4 | Chuyển lại cùng sự kiện bằng `relay_stub(db, sink, event_id)` | `sent`; nơi nhận vẫn 7 điểm, calls = 2; mã sự kiện nằm trong `db.sent` |
| 5 | Tiến đồng hồ thêm 20 đơn vị; giao lại cùng `Job` tại mốc 21 | Trả `done`, không tăng attempts, điểm hoặc outbox dù đã qua deadline |

Đầu ra cuối là **điểm cục bộ = 7, điểm nơi nhận = 7, attempts = 2, một thao tác đã áp dụng, một sự kiện outbox và một mã đã đánh dấu gửi**. Nhánh ngoại lệ ở bước 2 và 3 chứng minh cần đọc trạng thái đã chốt thay vì coi mọi ngoại lệ là rollback. Deadline của ví dụ giới hạn commit nghiệp vụ cục bộ, không tự hủy việc chuyển tiếp outbox đã chốt.

### Vì sao mô hình lưu trạng thái như vậy?

**Fingerprint được kiểm tra trước trạng thái cuối.** Nếu chỉ thấy trạng thái done rồi trả thành công, một yêu cầu dùng nhầm mã với số điểm khác có thể bị che giấu. Trong ứng dụng thật, fingerprint nên được tạo từ dữ liệu nghiệp vụ đã chuẩn hóa; không dựa vào thứ tự khóa ngẫu nhiên của biểu diễn dữ liệu. Cần xác định rõ phiên bản schema và phạm vi mã, chẳng hạn tài khoản + loại thao tác + mã yêu cầu.

**Lượt thử được tính khi nhận xử lý.** Một lần gọi trả waiting hoặc một lần giao lại thao tác done không tiêu hao lượt thử. Chính sách ở đây tính lượt đầu tiên trong max_attempts, không phải “lượt đầu cộng thêm max_attempts lần retry”.

**Chỉ lỗi tạm thời được retry.** Đầu vào không hợp lệ và xung đột mã không đi qua nhánh retry. Không dùng một khối bắt mọi Exception rồi mặc định thử lại; lỗi lập trình và vi phạm dữ liệu không trở thành tạm thời chỉ vì chúng xảy ra trong worker.

**expired khác deadline_blocked.** expired nghĩa là đã chạm mốc thời hạn tại một điểm kiểm tra. deadline_blocked nghĩa là chưa hết hạn nhưng lịch retry tiếp theo theo chính sách không còn nằm trước deadline. Cả hai là trạng thái cuối trong hợp đồng này. Không tự reset chúng chỉ vì nhận lại bản tin.

**Trạng thái hoàn tất được giữ lại khi giao muộn.** Một thao tác đã commit trong hạn vẫn hoàn tất khi bản sao của bản tin đến sau hạn. Không “hủy ngược” kết quả đúng chỉ vì kiểm tra deadline trước khi đọc dấu vết hoàn tất.

**Outbox không tự tạo ra exactly-once ở nơi nhận.** Mã sự kiện ổn định giúp nơi nhận chống trùng. Nếu nơi nhận không hỗ trợ điều đó, khoảng trống giữa “đã nhận” và “đã ghi nhận xác nhận” vẫn có thể tạo tác dụng phụ lặp.

## 4. Viết kiểm thử xác định bằng pytest

Tệp kiểm thử dưới đây dùng trực tiếp các thành phần của mô hình. Không có sleep, kết nối mạng, scheduler hoặc tiến trình nền. Mỗi ca tự tạo dữ liệu mới để không phụ thuộc thứ tự chạy.

```python
import pytest

from offline_model import (
    Event,
    FakeClock,
    Job,
    KeyConflict,
    LostAck,
    MemoryDB,
    MemorySink,
    handle,
    relay_stub,
)


def assert_local_effect(db, points, operation_ids):
    assert db.total_points == points
    assert db.applied == set(operation_ids)
    assert len(db.outbox) == len(operation_ids)


def test_duplicate_delivery_changes_business_data_once():
    db, clock = MemoryDB(), FakeClock()
    job = Job("practice:42", points=7, deadline=20)

    assert handle(db, clock, job) == "done"
    for _ in range(3):
        assert handle(db, clock, job) == "done"

    assert_local_effect(db, 7, {"practice:42"})
    assert db.records[job.operation_id].attempts == 1


def test_distinct_operations_with_same_points_are_not_duplicates():
    db, clock = MemoryDB(), FakeClock()

    assert handle(db, clock, Job("first", 7, 20)) == "done"
    assert handle(db, clock, Job("second", 7, 20)) == "done"

    assert_local_effect(db, 14, {"first", "second"})


def test_same_key_with_changed_payload_is_rejected():
    db, clock = MemoryDB(), FakeClock()
    assert handle(db, clock, Job("same-key", 7, 20)) == "done"

    with pytest.raises(KeyConflict):
        handle(db, clock, Job("same-key", 9, 20))

    assert_local_effect(db, 7, {"same-key"})


def test_transient_failure_rolls_back_then_retries_when_due():
    db, clock = MemoryDB(), FakeClock()
    job = Job("temporary", 7, 20)

    assert handle(db, clock, job, fault="before_commit") == "retry"
    assert_local_effect(db, 0, set())
    assert db.records[job.operation_id].attempts == 1
    assert db.records[job.operation_id].available_at == 1

    # Chưa đến lịch: không làm lại và không tiêu hao lượt thử.
    assert handle(db, clock, job) == "waiting"
    assert db.records[job.operation_id].attempts == 1

    clock.advance(1)
    assert handle(db, clock, job) == "done"
    assert_local_effect(db, 7, {"temporary"})
    assert db.records[job.operation_id].attempts == 2


def test_lost_ack_after_commit_does_not_duplicate_effect():
    db, clock = MemoryDB(), FakeClock()
    job = Job("ack-lost", 7, 20)

    with pytest.raises(LostAck):
        handle(db, clock, job, fault="after_commit")

    # Phía gọi thấy lỗi, nhưng commit nghiệp vụ đã thành công.
    assert_local_effect(db, 7, {"ack-lost"})
    assert db.records[job.operation_id].state == "done"
    assert handle(db, clock, job) == "done"
    assert db.records[job.operation_id].attempts == 1
    assert_local_effect(db, 7, {"ack-lost"})


def test_retry_stops_after_total_attempt_limit():
    db, clock = MemoryDB(), FakeClock()
    job = Job("always-fails", 7, 30, max_attempts=2)

    assert handle(db, clock, job, fault="before_commit") == "retry"
    clock.advance(1)
    assert handle(db, clock, job, fault="before_commit") == "exhausted"

    assert handle(db, clock, job) == "exhausted"
    assert db.records[job.operation_id].attempts == 2
    assert_local_effect(db, 0, set())


def test_no_attempt_starts_at_deadline():
    db, clock = MemoryDB(), FakeClock(now=5)
    job = Job("too-late", 7, deadline=5)

    assert handle(db, clock, job) == "expired"
    assert db.records[job.operation_id].attempts == 0
    assert_local_effect(db, 0, set())


@pytest.mark.parametrize(
    ("work_ticks", "expected", "points"),
    [(4, "done", 7), (5, "expired", 0), (6, "expired", 0)],
)
def test_commit_boundary(work_ticks, expected, points):
    db, clock = MemoryDB(), FakeClock()
    job = Job("work-boundary", 7, deadline=5)

    assert handle(
        db, clock, job, work_ticks=work_ticks
    ) == expected
    assert db.total_points == points
    assert db.records[job.operation_id].attempts == 1
    assert len(db.outbox) == (1 if expected == "done" else 0)


def test_retry_is_not_scheduled_at_deadline():
    db, clock = MemoryDB(), FakeClock(now=4)
    job = Job("no-retry-budget", 7, deadline=5)

    assert handle(
        db, clock, job, fault="before_commit"
    ) == "deadline_blocked"
    assert clock.now == 4
    assert handle(db, clock, job) == "deadline_blocked"
    assert db.records[job.operation_id].attempts == 1
    assert_local_effect(db, 0, set())


def test_late_duplicate_preserves_completed_result():
    db, clock = MemoryDB(), FakeClock()
    job = Job("completed-in-time", 7, deadline=5)

    assert handle(db, clock, job) == "done"
    clock.advance(8)
    assert handle(db, clock, job) == "done"
    assert db.records[job.operation_id].attempts == 1
    assert_local_effect(db, 7, {"completed-in-time"})


def test_outbox_replay_after_sink_accepted_is_safe():
    db, clock, sink = MemoryDB(), FakeClock(), MemorySink()
    job = Job("partial", 7, deadline=20)
    assert handle(db, clock, job) == "done"
    event_id = f"practice-points:v1:{job.operation_id}"

    # Commit cục bộ xong nhưng phía nhận chưa có dữ liệu.
    assert_local_effect(db, 7, {"partial"})
    assert sink.total_points == 0
    assert db.sent == set()

    with pytest.raises(LostAck):
        relay_stub(db, sink, event_id, lose_ack=True)

    # Phía nhận đã áp dụng, phía gửi chưa biết.
    assert sink.total_points == 7
    assert sink.calls == 1
    assert db.sent == set()

    assert relay_stub(db, sink, event_id) == "sent"
    assert relay_stub(db, sink, event_id) == "already_marked"
    assert sink.calls == 2
    assert sink.total_points == 7
    assert sink.received == {event_id: 7}
    assert db.sent == {event_id}
    assert_local_effect(db, 7, {"partial"})


def test_sink_rejects_reused_event_id_with_changed_payload():
    sink = MemorySink()
    assert sink.accept(Event("event:1", 7)) == "applied"

    with pytest.raises(KeyConflict):
        sink.accept(Event("event:1", 9))

    assert sink.total_points == 7
    assert sink.received == {"event:1": 7}


def test_invalid_fixture_is_not_retried():
    db, clock = MemoryDB(), FakeClock()

    with pytest.raises(ValueError):
        handle(db, clock, Job("invalid", 0, deadline=20))

    assert db.records == {}
    assert_local_effect(db, 0, set())
```

### Đọc kết quả theo dòng thời gian

Ca lỗi trước commit có diễn tiến:

| Mốc đồng hồ | Sự kiện | Trạng thái | Lượt thử | Tổng điểm |
|---:|---|---|---:|---:|
| 0 | Nhận xử lý, lỗi trước commit | retry, lịch tiếp là 1 | 1 | 0 |
| 0 | Giao lại quá sớm | waiting, record vẫn retry | 1 | 0 |
| 1 | Nhận xử lý lần nữa và commit | done | 2 | 7 |

Ca outbox bị mất xác nhận có diễn tiến khác:

1. Kho cục bộ đã có 7 điểm và một sự kiện chưa đánh dấu gửi.
2. Nơi nhận áp dụng sự kiện, nhưng fixture tạo LostAck trước bước đánh dấu.
3. Sự kiện được chuyển lại với **cùng event_id**.
4. Nơi nhận ghi nhận một lần gọi nữa nhưng không cộng thêm điểm.
5. Phía gửi đánh dấu sự kiện đã gửi xong.

Số lần gọi ở nơi nhận là 2 trong khi số lần áp dụng nghiệp vụ là 1. Nếu chỉ kiểm tra số lần gọi, kiểm thử có thể báo sai rằng hệ thống không idempotent. Nếu chỉ kiểm tra kết quả trả về, nó lại có thể bỏ qua việc điểm bị cộng hai lần.

Các ca trên là mã kiểm thử minh họa, không phải một báo cáo rằng chúng đã được chạy trong một môi trường cụ thể.

## 5. Từ mô hình tuần tự đến ranh giới giao dịch thật

Bộ nhớ giả lập giúp kiểm chứng quyết định nghiệp vụ, nhưng không thay thế kiểm thử tích hợp cho khóa, ràng buộc duy nhất và phục hồi sau khi tiến trình dừng.

### Tránh kiểm tra rồi mới ghi mà không có ràng buộc

Cách làm sau có race condition:

```text
worker A: chưa có operation_id
worker B: chưa có operation_id
worker A: cộng điểm
worker B: cộng điểm
```

Kiểm tra tồn tại ở tầng Python không đủ. Ở kho dữ liệu thật, cần một ràng buộc duy nhất cho khóa thao tác trong đúng phạm vi, cùng cơ chế giao dịch hoặc cập nhật có điều kiện bảo vệ thay đổi nghiệp vụ.

Với thao tác ngắn chỉ sửa một cơ sở dữ liệu, ranh giới thường là:

1. Bắt đầu transaction và tạo hoặc khóa bản ghi thao tác theo khóa duy nhất.
2. Đối chiếu fingerprint, đọc trạng thái cuối nếu đã có.
3. Kiểm tra deadline tại điểm được quy định trong hợp đồng.
4. Áp dụng thay đổi nghiệp vụ.
5. Chèn bản tin outbox có mã sự kiện duy nhất.
6. Đánh dấu thao tác hoàn tất và lưu kết quả cần trả lại.
7. Commit rồi mới xác nhận hoàn tất ở ranh giới với bên giao việc.

Nếu transaction rollback, các thay đổi nghiệp vụ và outbox phải cùng biến mất. Việc ghi lại lịch sử lỗi hoặc số lần thử có thể cần một transaction ngắn riêng; hãy quy định rõ điều này thay vì trông chờ bộ đếm trong RAM còn sau khi worker dừng.

Không giữ một transaction khóa hàng lâu trong lúc chờ HTTP hay làm công việc tính toán dài. Khi cần tách bước nhận quyền xử lý khỏi bước commit, thiết kế phải bổ sung lease, trạng thái đang xử lý và điều kiện kiểm tra quyền sở hữu lúc ghi kết quả.

### Lease không thay thế idempotency

Lease là quyền xử lý tạm thời. Worker cũ có thể vẫn chạy sau khi lease hết hạn và worker mới đã nhận việc. Vì vậy:

- Lease cần có hạn, có cơ chế phục hồi công việc bị bỏ dở.
- Mỗi lần nhận quyền có thể cấp một phiên bản tăng dần, thường gọi là fencing token.
- Commit phải kiểm tra token hoặc phiên bản đang hợp lệ, không chỉ kiểm tra tên worker.
- Một worker mất lease không được ghi đè kết quả mới hơn.
- Thay đổi nghiệp vụ và đánh dấu hoàn tất vẫn cần cùng ranh giới nguyên tử phù hợp.

Khi một bản sao gặp trạng thái đang xử lý, không đơn giản xác nhận rồi bỏ mặc mọi khả năng phục hồi. Hợp đồng phải bảo đảm công việc gốc hoặc cơ chế khôi phục vẫn có trách nhiệm hoàn tất. Chi tiết xác nhận, giao lại và thời gian giữ quyền tùy hạ tầng được chọn.

Các tình huống đồng thời này **chưa được chứng minh** bởi MemoryDB. Một kiểm thử tích hợp riêng nên điều khiển hai phiên giao dịch bằng điểm đồng bộ, cho chúng tranh cùng khóa, rồi xác nhận đúng một thay đổi nghiệp vụ. Một ca khác cho worker cũ quay lại sau khi lease đã được cấp lại và kiểm tra rằng commit cũ bị từ chối. Không dùng thời gian sleep ngẫu nhiên để hy vọng race sẽ xảy ra.

### Outbox giải quyết một phía của thất bại từng phần

Outbox đặt thay đổi nghiệp vụ và ý định phát sự kiện trong cùng cơ sở dữ liệu. Nó tránh tình trạng đã commit nghiệp vụ nhưng không còn dấu vết nào để tiếp tục bước thông báo.

Nó không biến hai hệ thống thành một transaction duy nhất:

| Ranh giới thất bại | Trạng thái hợp lệ cần phục hồi |
|---|---|
| Trước commit cục bộ | Chưa có nghiệp vụ và chưa có sự kiện |
| Sau commit, trước lần chuyển đầu | Đã có nghiệp vụ, còn sự kiện chờ |
| Nơi nhận áp dụng, chưa ghi nhận xác nhận | Có thể chuyển lại cùng sự kiện |
| Đã đánh dấu chuyển xong | Không cần chuyển lại theo luồng bình thường |

Nơi nhận phải chống trùng trong cùng ranh giới nguyên tử với thay đổi của chính nó. Nếu nơi nhận chỉ hỗ trợ tác dụng phụ không có idempotency key và cũng không thể tra cứu kết quả, cần nêu giới hạn đó. Không ghi “exactly once” để che một cửa sổ kết quả chưa xác định.

## 6. Kiểm chứng chính sách retry và ngân sách thời gian

### Backoff phải là dữ liệu kiểm thử được

Mô hình dùng:

```text
delay(attempt) = min(8, 2 ** (attempt - 1))
```

Nếu các lượt thử liên tiếp thất bại và không tiêu thụ thời gian xử lý, các độ trễ là 1, 2, 4 rồi tối đa 8 đơn vị. Với ba lượt thử tổng cộng, chỉ có hai lần chờ retry: 1 và 2. Một lần lỗi cuối không được tạo thêm lịch thử thứ tư.

Trong hệ thống thật thường thêm jitter để nhiều worker không thức dậy cùng lúc. Để kiểm thử được:

- Tách hàm tính delay khỏi thao tác đặt lịch.
- Truyền nguồn ngẫu nhiên có thể điều khiển hoặc một hàm jitter giả.
- Kiểm tra khoảng giá trị, giới hạn trần và deadline sau khi đã áp dụng jitter.
- Giữ một deadline gốc, không đặt lại “thêm 5 giây từ bây giờ” cho mỗi retry.

Mô hình hiện tại chỉ kiểm tra rằng thời điểm bắt đầu lần sau còn trước deadline. Với công việc có thời lượng tối thiểu hoặc chi phí cleanup, điều kiện phải mạnh hơn: lịch thử tiếp cộng thời lượng cần thiết và phần dự phòng phải nằm trong ngân sách còn lại. Không nên chờ retry khi đã biết lượt tiếp theo không thể hữu ích.

### Phân biệt lỗi tạm thời, lỗi vĩnh viễn và kết quả chưa rõ

| Loại | Ví dụ ở mức ứng dụng | Chính sách cần kiểm tra |
|---|---|---|
| Tạm thời | Kho dữ liệu tạm thời không phục vụ được | Retry có backoff, giới hạn lượt và deadline |
| Vĩnh viễn | Dữ liệu sai định dạng, xung đột mã thao tác | Không retry cùng đầu vào một cách vô hạn |
| Chưa rõ kết quả | Mất kết nối sau khi phía nhận có thể đã commit | Tra cứu hoặc retry an toàn bằng cùng khóa |

Một ngoại lệ timeout không tự phân loại được tác vụ thành “chưa làm”. Vị trí lỗi so với commit mới quyết định dữ liệu đã đổi hay chưa. Đó là lý do cần cả ca before_commit lẫn after_commit.

### Đồng hồ trong kiểm thử và triển khai

Đồng hồ giả dùng đơn vị trừu tượng và chỉ tiến khi fixture yêu cầu. Nhờ vậy ca sát deadline có kết quả ổn định và không làm kiểm thử kéo dài.

Khi triển khai:

- Dùng đồng hồ đơn điệu để đo thời lượng trong cùng tiến trình.
- Khi deadline cần lưu và truyền giữa máy, dùng biểu diễn thời gian tuyệt đối có múi giờ thống nhất, cùng chính sách sai lệch đồng hồ phù hợp.
- Không gửi giá trị đồng hồ đơn điệu của một tiến trình cho máy khác rồi so sánh trực tiếp.
- Giới hạn timeout từng lời gọi theo ngân sách còn lại và phần thời gian cần cho commit/cleanup.
- Ghi nhận sự khác nhau giữa thời điểm yêu cầu hủy và thời điểm công việc thực sự dừng.

Ngay cả kiểm tra ngay trước commit cũng không phải chứng minh commit sẽ hoàn tất trước deadline dưới mọi điều kiện. Hệ thống cần ghi rõ deadline ràng buộc bước nào và mức bảo đảm nào thực sự thực hiện được.

## 7. Mở rộng kiểm chứng mà không làm kiểm thử mất kiểm soát

Sau các ca ví dụ, có thể kiểm tra nhiều chuỗi sự kiện hữu hạn. Mỗi chuỗi vẫn phải có điểm dừng, dữ liệu nhỏ và nguồn ngẫu nhiên tái lập được.

Ví dụ một tập lệnh cho mỗi ca có thể gồm tối đa sáu bước:

```text
giao yêu cầu
giao lại trước lịch retry
tiến đồng hồ một đơn vị
giao yêu cầu với lỗi trước commit
giao yêu cầu không lỗi
đọc lại trạng thái
```

Sau **mỗi bước**, không chỉ ở cuối, đối chiếu các bất biến:

- Tổng điểm bằng tổng điểm của các thao tác đã commit đúng một lần.
- Số sự kiện outbox bằng số thao tác đã commit trong mô hình này.
- Số lượt thử không vượt max_attempts.
- Trạng thái cuối không quay về ready hoặc retry do một bản tin giao lại.
- Một lỗi trước commit không làm xuất hiện điểm hoặc sự kiện của thao tác đó.

Nếu dùng kiểm thử dựa trên thuộc tính hoặc máy trạng thái, hãy giữ một mô hình tham chiếu đơn giản hơn mã được kiểm tra. Không chép nguyên thuật toán xử lý vào hàm tính “kết quả mong đợi”, vì hai bản sao có thể mắc cùng một lỗi.

Các ca bổ sung đáng có trước khi kết nối hệ thống thật gồm:

- Thay đổi từng trường thuộc fingerprint trong khi giữ nguyên mã.
- Retry ở ngay trước, đúng và ngay sau thời điểm available_at.
- Sự kiện trùng nhưng nội dung khác ở phía nhận.
- Tiến trình khởi động lại với trạng thái bền vững, không dựa vào cache RAM.
- Bản tin có phiên bản schema cũ và cách từ chối hoặc chuyển đổi có chủ đích.
- Hết thời gian giữ bản ghi chống trùng rồi xuất hiện bản tin giao lại rất muộn.

Thời gian giữ khóa chống trùng phải bao phủ cửa sổ giao lại, replay và đối soát mà hệ thống cho phép. Xóa bản ghi quá sớm có thể biến một bản sao cũ thành “thao tác mới”. Nếu dữ liệu chống trùng được dọn theo chính sách, kiểm thử cần có ca ở ranh giới đó.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Sinh `operation_id` mới sau mỗi lỗi | Đổi danh tính thao tác khiến bản sao được cộng điểm như yêu cầu mới | Giữ mã và fingerprint qua retry; ca giao trùng phải giữ tổng 7 thay vì 14 |
| Bắt mọi `Exception` rồi retry | Đánh đồng lỗi dữ liệu, lỗi lập trình và lỗi tạm thời; xung đột có thể bị thử vô ích đến hết hạn | Chỉ retry lỗi được phân loại tạm thời; kiểm tra `KeyConflict` không làm đổi điểm và không thêm lượt thử |
| Đặt lại deadline sau mỗi retry hoặc dùng `now > deadline` | Ngân sách kéo dài ngoài hợp đồng, hoặc commit được chấp nhận đúng mốc bị cấm | Giữ deadline gốc trong fingerprint; từ chối khi `now >= deadline`, kiểm tra cả trước nhận lượt và trước commit |
| Ghi điểm rồi mới ghi riêng trạng thái hoàn tất / outbox | Lỗi giữa các bước để lại dữ liệu nửa vời, lần giao sau có thể cộng lại | Chốt điểm, dấu vết hoàn tất và outbox cùng transaction; trong mô hình chỉ tiêm lỗi trước/sau khối commit giả lập |
| Tạo `event_id` mới khi chuyển lại hoặc chỉ assert số lần gọi | Nơi nhận coi bản sao là sự kiện mới; chỉ đếm calls lại dễ kết luận sai về idempotency | Giữ event ID ổn định, chống trùng ở nơi nhận; ca mất xác nhận phải có calls = 2 nhưng điểm = 7 và một mã nhận |

## Bài thực hành

Mỗi bài dùng dữ liệu mới, đồng hồ giả và số bước hữu hạn; không cần dịch vụ bên ngoài. Các giá trị thời gian dưới đây dùng cùng đơn vị trừu tượng của mô hình, `work_ticks=0` nếu không ghi khác.

1. **Phân biệt yêu cầu mới và giao trùng.** Tại mốc 0, tạo hai `Job` có mã `practice:A` và `practice:B`, mỗi việc 7 điểm, deadline 20. Giao theo thứ tự A, A, B, A. Viết kiểm thử đối chiếu tổng điểm, tập mã đã áp dụng, số sự kiện outbox và attempts của từng việc.
2. **Tính retry và lượt bị giao quá sớm.** Dùng `Job("retry:3", 7, deadline=20, max_attempts=3)` tại mốc 0. Mọi lượt hợp lệ đều gặp `before_commit`; chèn một lần giao lại ngay tại mốc 0 sau lỗi đầu. Lập bảng mốc, giá trị trả về, attempts, available_at của các lần giao; kết thúc ngay khi có trạng thái cuối và nêu điểm/outbox cuối.
3. **Phục hồi thất bại từng phần.** Dùng `Job("relay:1", 4, deadline=10)` với kho và nơi nhận rỗng tại mốc 0. Commit việc, chuyển sự kiện với `lose_ack=True`, rồi chuyển lại hai lần không lỗi. Viết các assertion sau từng bước cho điểm hai phía, calls, `received`, `sent`; phân biệt lần áp dụng với lần gọi.
4. **Chừa ngân sách cho retry.** Trong bản mô hình riêng, thay điều kiện chọn lịch để mỗi lượt retry có thêm 2 đơn vị xử lý dự kiến và yêu cầu kết thúc trước deadline. Dùng `Job("budget", 7, deadline=5, max_attempts=3)`; xét ba ca độc lập bắt đầu tại mốc 1, 2, 3, đều lỗi `before_commit` ở lượt đầu. Viết điều kiện mới, bảng trạng thái/available_at và kiểm thử ranh giới khi `next_at + 2 == deadline`. Không bỏ kiểm tra deadline trước commit vì 2 chỉ là thời lượng dự kiến.

<details>
<summary>Đáp án gợi ý bài thực hành</summary>

1. Bốn lần giao đều trả `done`; tổng 14, `applied = {"practice:A", "practice:B"}`, outbox có hai sự kiện và attempts mỗi việc bằng 1. Hai mã khác nhau là hai ý định hợp lệ; ba lần giao A chỉ áp dụng một lần. Assertion cốt lõi có thể viết sau bốn lời gọi:

   ```python
   assert db.total_points == 14
   assert db.applied == {"practice:A", "practice:B"}
   assert set(db.outbox) == {
       "practice-points:v1:practice:A",
       "practice-points:v1:practice:B",
   }
   assert db.records["practice:A"].attempts == 1
   assert db.records["practice:B"].attempts == 1
   ```

2. Lịch dưới đây dùng delay 1 rồi 2; lượt đầu đã được tính trong giới hạn 3. Lần giao chưa đến lịch không tăng attempts.

   | Mốc giao | Kết quả | attempts | available_at lưu trong record |
   |---:|---|---:|---:|
   | 0 | `retry` | 1 | 1 |
   | 0 | `waiting` | 1 | 1 |
   | 1 | `retry` | 2 | 3 |
   | 3 | `exhausted` | 3 | 3 |

   Điểm cuối bằng 0, không có outbox vì chưa commit. Khi exhausted, available_at vẫn là giá trị cũ, không phải lịch cho lượt thứ tư.

3. Sau `handle`, điểm cục bộ 4, outbox một sự kiện, sink có 0 điểm/calls = 0, `received` và `sent` rỗng. Đặt `event_id = "practice-points:v1:relay:1"`. Bắt `LostAck` ở lần chuyển đầu rồi assert sink có 4 điểm, calls = 1, `received == {event_id: 4}`, `db.sent == set()`. Lần chuyển lại thứ nhất trả `sent`: điểm hai phía vẫn 4, calls = 2, `db.sent == {event_id}`. Lần thứ hai trả `already_marked`, calls vẫn 2 và mọi tập mã không đổi. Điểm không tăng vì nơi nhận kiểm tra cùng event ID; lần cuối không gọi nơi nhận vì đã đánh dấu.

4. Sau khi tính `next_at = clock.now + delay`, thay điều kiện chặn bằng `next_at + 2 >= job.deadline`; nếu đúng thì đặt `deadline_blocked`, nếu sai mới lưu lịch retry. Cả ba ca có attempts = 1, điểm = 0 và outbox rỗng vì lỗi trước commit.

   | Mốc đầu | next_at dự kiến | next_at + 2 | Trạng thái | available_at lưu |
   |---:|---:|---:|---|---:|
   | 1 | 2 | 4 | `retry` | 2 |
   | 2 | 3 | 5 | `deadline_blocked` | 2 |
   | 3 | 4 | 6 | `deadline_blocked` | 3 |

   Ca bằng deadline phải bị chặn: hợp đồng không cho commit tại mốc 5. Ở hai ca bị chặn, available_at là mốc khởi tạo record chứ không phải lịch retry mới; kiểm thử thêm việc giao lại vẫn trả trạng thái cuối và không tăng attempts.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã lần giao không luôn thay được mã thao tác nghiệp vụ làm khóa chống trùng?
2. Vì sao `LostAck` sau commit không được xử lý giống `TransientFailure` trước commit?
3. Yêu cầu đã hoàn tất ở mốc 0 với deadline 5, bản sao đến ở mốc 9. Phải trả `done` hay `expired`, và cần kiểm tra gì trước trạng thái cuối?
4. Điều gì xảy ra nếu mỗi lần chuyển lại outbox tạo một `event_id` mới dù `operation_id` không đổi?
5. Một lần gọi trả `waiting` có được tính là một lượt thử không? Vì sao cần kiểm tra attempts thay vì chỉ kiểm tra điểm?
6. Bộ kiểm thử MemoryDB chưa chứng minh những gì khi chuyển sang nhiều worker và cơ sở dữ liệu thật?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Một thao tác có thể được người gọi gửi lại bằng bản tin mới, mang mã lần giao mới. Khóa nghiệp vụ ổn định mới liên kết các bản sao đó; dùng khóa hạ tầng có thể bỏ sót trùng hoặc sai phạm vi ý định.
2. Trước commit chưa có tác dụng nghiệp vụ nên có thể lên lịch retry theo chính sách. Sau commit đã có kết quả; phải đọc kết quả hoặc giao lại an toàn cùng khóa, không cộng lại hay xóa trạng thái chỉ vì phía gọi thấy lỗi.
3. Trả `done` vì kết quả đã commit hợp lệ trong hạn, không bị hủy ngược bởi bản sao đến muộn. Vẫn đối chiếu fingerprint trước: cùng mã nhưng khác nội dung phải báo `KeyConflict` thay vì che giấu bằng trạng thái done.
4. Nơi nhận thấy mỗi bản sao là sự kiện mới và có thể cộng điểm lần nữa. Khóa thao tác ở nơi gửi không bảo vệ được nơi nhận nếu danh tính sự kiện thay đổi qua các lần chuyển.
5. Không. Đây là lần giao chưa được nhận xử lý; tăng attempts sẽ làm cạn giới hạn mà chưa thực hiện công việc. Điểm vẫn có thể đúng bằng 0 trong cả thiết kế đúng lẫn thiết kế đếm sai nên phải assert riêng bộ đếm.
6. Chưa chứng minh tính nguyên tử và độ bền của transaction thật, ràng buộc duy nhất khi tranh chấp, khóa giữa các phiên, phục hồi sau crash, lease/fencing hay hành vi xác nhận của hạ tầng giao việc. Mô hình một tiến trình chỉ xác minh quyết định tuần tự theo các giả định đã nêu.

</details>

## Checklist trước khi xuất bản

- [ ] Xác định phạm vi operation ID và các trường fingerprint; cùng mã khác nội dung bị từ chối mà không đổi điểm.
- [ ] Kiểm tra giao trùng chỉ tạo một thay đổi nghiệp vụ và một sự kiện, còn hai mã khác nhau được áp dụng riêng.
- [ ] Đối chiếu cả trạng thái, attempts, available_at, điểm, outbox và nơi nhận ở từng ranh giới lỗi.
- [ ] Tách ca lỗi trước commit không có tác dụng nghiệp vụ với ca mất xác nhận sau commit vẫn giữ kết quả.
- [ ] Kiểm tra lần giao trước lịch không tăng attempts và lượt cuối không sinh lịch vượt max_attempts.
- [ ] Bao phủ trước, đúng và sau deadline; bản sao muộn của thao tác done không bị đổi thành expired.
- [ ] Chuyển lại cùng event ID sau mất xác nhận; assert calls có thể tăng nhưng điểm và số mã nhận không tăng.
- [ ] Dùng fixture mới, đồng hồ giả và chuỗi hữu hạn; không sleep, gọi mạng hoặc phát việc thật trong các ca minh họa.
- [ ] Ghi rõ giả định commit nguyên tử tuần tự và phần giao dịch, cạnh tranh, phục hồi cần được kiểm chứng riêng.

## Kết luận

Một bộ kiểm chứng tốt không chỉ hỏi “tác vụ có chạy lại được không”, mà hỏi **lần trước đã chốt điều gì, lần sau được phép làm gì, và còn bao nhiêu thời gian**.

Hãy giữ mã thao tác ổn định, gắn dấu vết hoàn tất với thay đổi nghiệp vụ, coi lỗi sau commit khác lỗi trước commit, và thử các ranh giới thời gian bằng đồng hồ giả. Sau đó dùng kiểm thử tích hợp có điều khiển để xác minh phần mà mô hình trong bộ nhớ không thể chứng minh: giao dịch, cạnh tranh và phục hồi của hạ tầng thật.

## Tài liệu tham khảo

- [pytest — Parametrizing test functions](https://docs.pytest.org/en/stable/how-to/parametrize.html): Tra cách đưa các bộ dữ liệu ranh giới vào cùng kiểm thử, như các mốc trước, đúng và sau deadline.
- [PostgreSQL — Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html): Tra tính tất cả-hoặc-không và ranh giới commit/rollback để phân biệt giao dịch thật với khối commit giả lập.
- [PostgreSQL — Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html): Tra ràng buộc duy nhất theo một hoặc nhiều cột để bảo vệ khóa thao tác trước tranh chấp.
- [Celery — Tasks](https://docs.celeryq.dev/en/stable/userguide/tasks.html): Tra idempotency, retry và thời điểm xác nhận bản tin; dùng để đối chiếu ngữ nghĩa của hạ tầng, không coi mô hình trong bài là cấu hình Celery triển khai sẵn.
