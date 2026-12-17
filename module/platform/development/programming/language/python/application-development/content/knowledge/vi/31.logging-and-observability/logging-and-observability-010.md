# Mô phỏng collector không khả dụng để kiểm tra hàng đợi exporter giới hạn và ứng dụng vẫn phục vụ

> **Trọng tâm bài học:** Đối chiếu một hàng đợi telemetry hai chỗ và exporter giả luôn báo thất bại để kiểm chứng kết quả nghiệp vụ vô hại vẫn được trả về. **Nguyên tắc cốt lõi:** Tách export khỏi đường nghiệp vụ, công bố chính sách bỏ sự kiện và hạch toán từng lý do mất thay vì coi hàng đợi rỗng là bằng chứng giao thành công.

## Mục tiêu học tập

- Phân biệt đường xử lý nghiệp vụ với đường xuất dữ liệu quan sát bằng cách chỉ ra nơi exporter được gọi.
- Đối chiếu nhánh hàng đợi đầy với bộ đếm `dropped_full` và kết quả nghiệp vụ không đổi.
- Giải thích vòng đời một sự kiện khi exporter báo thất bại và chính sách không thêm lại vào hàng đợi.
- Kiểm chứng độc lập giá trị nghiệp vụ trước và sau một lần export lỗi bằng các khẳng định giá trị cụ thể.
- Phân biệt sự kiện đã vào hàng đợi, đã được thử xuất và đã được backend lưu giữ qua bảng kế toán.

Một ứng dụng Python có thể tính đúng kết quả nhưng vẫn mất khả năng phục vụ nếu đường ghi log phải chờ hệ thống thu thập dữ liệu. Bài học này đặt ra một hợp đồng nhỏ hơn và có thể kiểm tra rõ ràng: **telemetry được phép mất theo chính sách công bố trước; thao tác nghiệp vụ vô hại không được chờ exporter**.

Ta không làm collector thật ngừng hoạt động. Trạng thái “collector không khả dụng” chỉ được biểu diễn bằng một exporter giả nằm trong cùng tiến trình, luôn trả về kết quả thất bại đã định trước. Hàng đợi có đúng hai chỗ, dữ liệu là sự kiện tổng hợp cố định, và “phục vụ” nghĩa là một hàm Python trả về kết quả. Không có HTTP server, kết nối mạng, thăm dò endpoint hay phát tải vào dịch vụ.

## 1. Bối cảnh và giới hạn của minh họa

Kiến thức nền: hàm và lớp Python, `dataclass`, ngoại lệ, `assert`, thao tác hàng đợi FIFO. Mã minh họa dùng thư viện chuẩn với mốc tham chiếu Python 3.12; không cần cài SDK hoặc collector. Đây là mã để đọc và phân tích trạng thái, không phải báo cáo đã thực thi hoặc đo hiệu năng.

Phạm vi an toàn được giữ xuyên suốt bài: không thay đổi cấu hình hạ tầng, không dừng tiến trình bên ngoài, không gửi dữ liệu ra mạng, không tạo tải dịch vụ và không tái hiện sự cố bằng thao tác với collector thật.

## 2. Hợp đồng suy giảm có kiểm soát

### 2.1. Tách điều gì khỏi điều gì?

Trong bài, đường nghiệp vụ trả về một đáp án cố định và phát một sự kiện `core_ok`. Exporter không tham gia tính đáp án. Quan hệ mong muốn là:

```text
Lời gọi nghiệp vụ tổng hợp
    |
    +--> tạo kết quả {status: 200, value: 42}
    |
    +--> thử đưa core_ok vào hàng đợi tối đa 2 phần tử
             | còn chỗ: giữ lại
             | đầy: bỏ sự kiện mới và tăng bộ đếm
    |
    +--> trả kết quả, không gọi exporter

Bước xử lý telemetry được gọi riêng
    |
    +--> lấy tối đa 1 sự kiện
    +--> exporter giả trả FAILURE ngay
    +--> đếm thất bại, bỏ sự kiện đã lấy
```

Số `200` chỉ là trường dữ liệu của ví dụ, không phải mã phản hồi HTTP được một máy chủ thật phát ra. Việc gọi bước telemetry riêng cho phép đọc trình tự chính xác mà không phải thêm luồng, đồng hồ hay lịch chạy nền.

Sơ đồ dưới nhấn mạnh hai đường gọi riêng biệt; không có cạnh từ bước trả kết quả nghiệp vụ sang exporter:

```mermaid
flowchart TD
    A["Lời gọi nghiệp vụ tổng hợp"] --> B["Tạo đáp án cố định"]
    B --> C["Thử nhận core_ok, tối đa 2 chỗ"]
    C --> D{"Còn chỗ trong hàng đợi?"}
    D -->|Có| E["Nhận sự kiện"]
    D -->|Không| F["Bỏ sự kiện mới, tăng dropped_full"]
    E --> G["Trả status 200, value 42"]
    F --> G
    H["Bước telemetry được gọi riêng"] --> I{"Có sự kiện chờ?"}
    I -->|Có| J["Lấy một sự kiện và thử xuất"]
    J --> K["Fake exporter báo FAILURE"]
    K --> L["Tăng export_failed, bỏ sự kiện đã lấy"]
    I -->|Không| M["Trả False, không thử xuất"]
```

Nguyên tắc bảo vệ ứng dụng trước lỗi quan sát phù hợp với định hướng xử lý lỗi của OpenTelemetry: lỗi nội bộ lúc chạy không nên trở thành ngoại lệ không được xử lý làm hỏng ứng dụng. Tuy vậy, mã dưới đây là mô hình tự viết, không phải triển khai OpenTelemetry. [OpenTelemetry: xử lý lỗi](https://opentelemetry.io/docs/specs/otel/error-handling/#basic-error-handling-principles).

### 2.2. Chốt chính sách trước khi xem kết quả

| Quyết định | Giá trị trong minh họa | Ý nghĩa |
|---|---|---|
| Sức chứa chờ xuất | 2 sự kiện | Cố ý rất nhỏ để thấy biên đầy bằng vài thao tác |
| Kích thước một lần lấy | 1 sự kiện | Không tích lũy thêm danh sách batch |
| Khi đầy | Bỏ sự kiện mới | Giữ thứ tự của các sự kiện đã nhận |
| Khi export thất bại | Bỏ sự kiện đã lấy, tăng `export_failed` | Không giả vờ rằng dữ liệu đã giao thành công |
| Số lần thử lại | 0 | Không có vòng lặp retry hoặc hàng đợi phụ |
| Dữ liệu | Tên sự kiện cố định `core_ok` | Không giữ request, token, thông tin người dùng |
| Lịch xử lý | Các bước gọi hàm hữu hạn được viết sẵn | Không tạo tải, không có vòng lặp vô hạn |
| Kết quả exporter | Luôn `FAILURE` | Trạng thái lỗi không phụ thuộc mạng hay thời gian |

Đây là chính sách dành cho telemetry vận hành có thể mất, không phải chính sách cho giao dịch tài chính, thông điệp nghiệp vụ bắt buộc giao hay nhật ký kiểm toán bắt buộc lưu. Nếu yêu cầu nghiệp vụ không cho phép mất dữ liệu, cần thiết kế lưu trữ bền vững và hợp đồng phục vụ riêng; không thể chỉ đổi tên hàng đợi trong ví dụ này.

## 3. Hiểu đúng các API và giới hạn tài nguyên

Với `queue.Queue`, `maxsize` dương giới hạn số phần tử chờ; `maxsize=0` không tạo hàng đợi sức chứa bằng không. `put_nowait()` báo `Full` khi không nhận được phần tử; `get_nowait()` báo `Empty` khi không có phần tử. Các phép đọc `qsize()`, `empty()`, `full()` không phải điều kiện đồng bộ tin cậy khi có cạnh tranh. Vì vậy, mã bắt ngoại lệ ngay quanh thao tác thay vì kiểm tra rồi mới đưa vào. [Python 3.12: Queue](https://docs.python.org/3.12/library/queue.html#queue.Queue).

“Không chờ chỗ trống” không đồng nghĩa “không tốn thời gian” hoặc “đáp ứng thời gian thực”. Việc tạo đối tượng, xử lý ngoại lệ và khóa nội bộ vẫn có chi phí. Bài chỉ loại bỏ việc đường nghiệp vụ đợi exporter hoặc đợi hàng đợi có chỗ, không đưa ra cam kết mili giây.

Cần phân biệt ba ngân sách:

1. **Ngân sách phần tử chờ:** số sự kiện đang nằm trong hàng đợi.
2. **Ngân sách đang xử lý:** sự kiện đã lấy ra nhưng exporter chưa hoàn tất.
3. **Ngân sách dữ liệu:** kích thước từng sự kiện, dữ liệu tạm và bộ đệm khác.

Giới hạn hai phần tử không phải giới hạn chính xác RAM của toàn tiến trình. Nếu một phần tử giữ cả request body lớn, hàng đợi nhỏ vẫn có thể giữ nhiều dữ liệu. Ví dụ chỉ tạo sự kiện có tên cố định, không giữ lịch sử kết quả export, và không lưu bản sao payload vào danh sách chẩn đoán. Các bộ đếm là số tổng hợp, không phải kho lưu sự kiện.

## 4. Sản phẩm mẫu: mô hình Python tự chứa, không có I/O bên ngoài

Kịch bản đầu-cuối dùng một `Telemetry` mới, sức chứa hai sự kiện, `Application` trả cố định `{"status": 200, "value": 42}` và fake exporter luôn trả `FAILURE`. Đầu vào là ba lời gọi nghiệp vụ, một bước lấy sự kiện, lời gọi nghiệp vụ thứ tư rồi ba bước lấy còn lại. Sản phẩm là chương trình tự chứa dưới đây cùng bảng trạng thái và từ điển đầu ra kỳ vọng ở mục 5; chỉ đọc để đối chiếu, không cần thực thi. Nhánh biên đầy được chạm ở lời gọi thứ ba, còn nhánh rỗng xuất hiện ở lần lấy cuối.

Mã sau cố ý không dùng `logging` hoặc SDK để làm lộ rõ chính sách. `FakeExporter.export()` không có địa chỉ đích và không thực hiện I/O. Tên lớp và kết quả thất bại là hợp đồng của ví dụ, không phải API của một thư viện xuất dữ liệu thực tế.

```python
from dataclasses import dataclass
from enum import Enum
from queue import Empty, Full, Queue


class ExportResult(Enum):
    FAILURE = "failure"


@dataclass(frozen=True, slots=True)
class Event:
    name: str = "core_ok"


@dataclass(slots=True)
class Counters:
    core_ok: int = 0
    produced: int = 0
    admitted: int = 0
    dropped_full: int = 0
    export_attempts: int = 0
    export_failed: int = 0
    peak_depth: int = 0


class FakeExporter:
    def export(self, event: Event) -> ExportResult:
        # Ket qua co dinh; khong socket, file, sleep hay collector that.
        return ExportResult.FAILURE


class Telemetry:
    def __init__(self) -> None:
        self.pending: Queue[Event] = Queue(maxsize=2)
        self.counters = Counters()
        self.exporter = FakeExporter()

    def record_core_ok(self) -> bool:
        self.counters.produced += 1
        try:
            self.pending.put_nowait(Event())
        except Full:
            self.counters.dropped_full += 1
            return False

        self.counters.admitted += 1
        # Chi la so do trong mo hinh don luong, khong dieu khien enqueue.
        self.counters.peak_depth = max(
            self.counters.peak_depth, self.pending.qsize()
        )
        return True

    def drain_one(self) -> bool:
        try:
            event = self.pending.get_nowait()
        except Empty:
            return False

        try:
            self.counters.export_attempts += 1
            result = self.exporter.export(event)
            if result is ExportResult.FAILURE:
                self.counters.export_failed += 1
        finally:
            # Hoan tat viec xu ly cuc bo, KHONG phai xac nhan giao du lieu.
            self.pending.task_done()
        return True


class Application:
    def __init__(self, telemetry: Telemetry) -> None:
        self.telemetry = telemetry

    def respond(self) -> dict[str, int]:
        response = {"status": 200, "value": 42}
        self.telemetry.counters.core_ok += 1
        # Chu y bo qua bool: mat telemetry khong doi ket qua nghiep vu.
        self.telemetry.record_core_ok()
        return response


def scenario() -> dict[str, int]:
    telemetry = Telemetry()
    app = Application(telemetry)
    counters = telemetry.counters
    expected_response = {"status": 200, "value": 42}

    # Ba loi goi ham tong hop: chi hai su kien duoc nhan.
    for _ in range(3):
        response = app.respond()
        assert response == expected_response
    assert counters.core_ok == 3
    assert counters.produced == 3
    assert counters.admitted == 2
    assert counters.dropped_full == 1
    assert telemetry.pending.qsize() == 2
    assert counters.export_attempts == 0

    # That bai da dinh truoc, khong tao su co ben ngoai tien trinh.
    processed = telemetry.drain_one()
    assert processed is True
    assert counters.export_attempts == 1
    assert counters.export_failed == 1
    assert telemetry.pending.qsize() == 1

    # Ham nghiep vu van tra dap an sau khi exporter da bao that bai.
    response = app.respond()
    assert response == expected_response
    assert counters.core_ok == 4
    assert counters.admitted == 3
    assert telemetry.pending.qsize() == 2

    # Chi con hai su kien; moi su kien chi duoc thu dung mot lan.
    processed = telemetry.drain_one()
    assert processed is True
    processed = telemetry.drain_one()
    assert processed is True
    processed = telemetry.drain_one()
    assert processed is False

    depth = telemetry.pending.qsize()
    assert depth == 0
    assert counters.peak_depth == 2
    assert counters.export_attempts == 3
    assert counters.export_failed == 3
    assert counters.dropped_full == 1
    assert counters.produced == counters.admitted + counters.dropped_full
    assert counters.admitted == depth + counters.export_failed

    return {
        "core_ok": counters.core_ok,
        "produced": counters.produced,
        "admitted": counters.admitted,
        "dropped_full": counters.dropped_full,
        "export_attempts": counters.export_attempts,
        "export_failed": counters.export_failed,
        "queue_depth": depth,
        "peak_depth": counters.peak_depth,
    }


if __name__ == "__main__":
    print(scenario())
```

### Những lựa chọn cần đọc kỹ

- `Application.respond()` không gọi `drain_one()` và không gọi exporter. Việc hàng đợi đầy chỉ làm `record_core_ok()` trả `False`; hàm nghiệp vụ vẫn trả đáp án.
- Exporter giả trả kết quả lỗi, không ném ngoại lệ. Điều này đủ để mô hình hóa nhánh báo thất bại đã chọn, không bao phủ mọi cách exporter thật có thể hỏng.
- `drain_one()` trả `True` khi đã xử lý một phần tử, **không có nghĩa đã export thành công**. Khi hàng đợi rỗng, nó trả `False` và không tăng số lần thử.
- `task_done()` thuộc vòng đời xử lý cục bộ của hàng đợi. Gọi nó sau một lần export thất bại là đúng với chính sách “đã xử lý bằng cách bỏ”, nhưng không phải biên nhận từ collector. [Python 3.12: theo dõi tác vụ Queue](https://docs.python.org/3.12/library/queue.html#queue.Queue.task_done).
- `finally` bảo đảm kết thúc kế toán tác vụ khi đã lấy được phần tử. Nó không nuốt ngoại lệ, không đặt timeout và không làm một exporter tùy ý trở nên an toàn.
- Các phép `assert` trình bày tiêu chí của minh họa. Python có thể bỏ chúng khi tối ưu hóa; vì vậy mã tách lời gọi tạo tác dụng khỏi câu khẳng định. Không dùng `assert` làm kiểm tra bắt buộc đối với dữ liệu nghiệp vụ thật. [Python: câu lệnh assert](https://docs.python.org/3.12/reference/simple_stmts.html#the-assert-statement).

Các khẳng định chỉ có giá trị đối chiếu khi được giữ lại, không bị chế độ tối ưu hóa loại bỏ. Không có kết quả đo thời gian hoặc kết quả thực thi được khẳng định trong bài.

## 5. Tự đối chiếu bằng bảng trạng thái

Trước khi xem bảng, hãy trả lời: sau ba lần gọi nghiệp vụ và trước khi export, đã có bao nhiêu sự kiện được thử xuất? Sau lần export lỗi đầu tiên, một lần gọi nghiệp vụ nữa có đủ chỗ ghi sự kiện hay không?

Bảng dưới là kết quả kỳ vọng suy ra từ trình tự mã, không phải nhật ký từ một phiên chạy:

| Điểm dừng | `core_ok` | `produced` | `admitted` | `dropped_full` | Độ sâu chờ | `export_attempts` | `export_failed` |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ban đầu | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Sau ba lần gọi nghiệp vụ | 3 | 3 | 2 | 1 | 2 | 0 | 0 |
| Sau một lần lấy và export lỗi | 3 | 3 | 2 | 1 | 1 | 1 | 1 |
| Sau lần gọi nghiệp vụ thứ tư | 4 | 4 | 3 | 1 | 2 | 1 | 1 |
| Sau lần lấy thứ hai | 4 | 4 | 3 | 1 | 1 | 2 | 2 |
| Sau lần lấy thứ ba | 4 | 4 | 3 | 1 | 0 | 3 | 3 |
| Thử lấy khi rỗng | 4 | 4 | 3 | 1 | 0 | 3 | 3 |

Kết quả trả về kỳ vọng của `scenario()`:

```text
{'core_ok': 4, 'produced': 4, 'admitted': 3, 'dropped_full': 1, 'export_attempts': 3, 'export_failed': 3, 'queue_depth': 0, 'peak_depth': 2}
```

Các bằng chứng trả lời hai câu hỏi:

1. Trước lần lấy đầu tiên, `export_attempts=0`. Thao tác nghiệp vụ không ngầm xuất dữ liệu.
2. Lần lấy đầu tiên giải phóng một chỗ mặc dù export thất bại. Sự kiện của lời gọi nghiệp vụ thứ tư được nhận, và giá trị nghiệp vụ vẫn là `42`.

Không cần chờ hàng đợi tăng lớn để quan sát biên đầy. Hai chỗ và ba sự kiện ban đầu đã cho một lần bỏ do đầy một cách xác định.

### Hai phương trình kiểm tra kế toán

Tại các điểm dừng không còn thao tác đang xử lý:

```text
produced = admitted + dropped_full
admitted = queue_depth + export_failed
```

Phương trình thứ hai chỉ đúng trong tình huống này vì mọi export đều thất bại, không có retry và không có thành công. Với mô hình tổng quát, phải tính thêm phần tử đang xử lý và phần tử đã export thành công. Không được dùng `export_attempts` như số sự kiện riêng biệt đã giao: khi có retry, một sự kiện có thể tương ứng nhiều lần thử.

Ở trạng thái cuối: 4 sự kiện được tạo, 1 bị từ chối ngay vì đầy, 3 được nhận rồi bỏ sau kết quả lỗi. Tổng mất là 4, không phải chỉ 1. `queue_depth=0` ở đây không nói rằng pipeline khỏe; nó chỉ nói không còn sự kiện chờ trong mô hình.

## 6. Tiêu chí đạt và những kết luận không được suy diễn

| Tiêu chí cần chứng minh | Bằng chứng trong trình tự | Điều chưa chứng minh |
|---|---|---|
| Không vượt sức chứa chờ | Độ sâu trong bảng chỉ là 0, 1, 2 | Tổng RAM của ứng dụng bị giới hạn ở một số byte cụ thể |
| Đầy không làm mất đáp án nghiệp vụ | Cả ba lần gọi đầu trả cùng kết quả; một sự kiện bị bỏ | Mọi lỗi khi tạo hoặc định dạng log đều đã được xử lý |
| Lỗi export không trở thành lỗi nghiệp vụ | Lần gọi thứ tư sau `export_failed=1` vẫn trả đúng | Máy chủ WSGI/ASGI thật giữ nguyên độ trễ hoặc thông lượng |
| Không retry ngoài ngân sách | Ba sự kiện được nhận, đúng ba lần thử xuất | Một SDK hoặc exporter khác cũng có cùng chính sách |
| Không nhầm rỗng với giao thành công | Hàng đợi về 0 nhưng thất bại bằng 3 | Dữ liệu đã xuất hiện trong backend quan sát |
| Không chạm dịch vụ ngoài | Chỉ có hàm, số đếm và Queue trong bộ nhớ | Cấu hình mạng hoặc collector thực tế đã được kiểm tra |

Mô hình chứng minh tính độc lập của các nhánh theo trình tự đã định, không chứng minh tính sống dưới mọi lịch xen kẽ. Không có producer và consumer chạy đồng thời; vì vậy `qsize()` được dùng để đối chiếu trạng thái sau thao tác. Khi thêm đồng thời, không dùng số đọc này để quyết định thao tác tiếp theo và cần cơ chế đồng bộ cho các bộ đếm tổng hợp.

Một ca kiểm tra không đạt không được “sửa” bằng cách bỏ qua giá trị nghiệp vụ sai hoặc chỉ in câu “ứng dụng vẫn sống”. Bằng chứng phải bao gồm cả kết quả nghiệp vụ và số đếm telemetry, vì mỗi phía có thể đúng trong khi phía kia sai.

## 7. Liên hệ với ứng dụng Python và thư viện quan sát

### 7.1. Khi ứng dụng dùng logging

Python có cặp `QueueHandler` và `QueueListener` để chuyển việc xử lý handler sang luồng riêng. Trong Python 3.12, `QueueHandler.enqueue()` dùng `put_nowait()`; lỗi khi enqueue, chẳng hạn hàng đợi đầy, đi qua `handleError()`. Vì thế, chỉ thêm `QueueHandler` không tự tạo bộ đếm mất dữ liệu hoặc chính sách suy giảm đúng yêu cầu của dự án. [Python 3.12: QueueHandler](https://docs.python.org/3.12/library/logging.handlers.html#queuehandler).

Liên hệ cần rút ra là **tách đường chờ**, không phải chép tên lớp. Nếu vừa dùng hàng đợi vừa giữ một handler xuất đồng bộ trên đường nghiệp vụ, ranh giới bảo vệ vẫn có thể bị phá vỡ. Nếu mọi lỗi của pipeline lại được ghi vào chính pipeline đang đầy, chẩn đoán cũng có thể tạo thêm công việc. Đối với thiết kế riêng, ưu tiên bộ đếm lý do nhỏ, hữu hạn và một đường chẩn đoán không tự gọi lại nó.

### 7.2. Khi ứng dụng dùng OpenTelemetry

Đặc tả Logs SDK phân biệt giới hạn hàng đợi, kích thước batch và thời gian export; khi đạt giới hạn hàng đợi, log bị bỏ. Đặc tả cũng yêu cầu tránh chờ export vô hạn, với ngoại lệ được nêu riêng cho đầu ra đồng bộ không hỗ trợ deadline; retry phụ thuộc exporter và giao thức. Không nên coi một timeout ở lớp xử lý là bằng chứng mọi I/O bên dưới đều đã bị hủy. [OpenTelemetry: Logs SDK](https://opentelemetry.io/docs/specs/otel/logs/sdk/#batching-processor).

Các giá trị `2`, `1` và `0 lần retry` trong bài là lựa chọn của mô hình, không phải mặc định của SDK. Bài không dùng biến môi trường, tên tham số khởi tạo hoặc lớp exporter riêng của gói Python. Khi dự án tích hợp SDK, phải đối chiếu tài liệu chính thức và phiên bản gói đã khóa trước khi chọn cấu hình; không suy từ đặc tả sang một chữ ký hàm cụ thể.

### 7.3. Ranh giới phát hành

Trong ứng dụng CLI, nhu cầu kết thúc nhanh và nhu cầu giữ log cuối tiến trình có thể mâu thuẫn. Trong dịch vụ web, đường xử lý request cần tách khỏi export. Với tác vụ nền, thành công nghiệp vụ phải dựa vào kết quả tác vụ, không dựa vào việc log đã được đưa vào queue. Những ngữ cảnh này cùng dùng được tư duy ngân sách, nhưng có vòng đời khác nhau.

Trước khi phát hành một thiết kế thực tế, cần quyết định bằng tài liệu:

- Telemetry nào được phép mất và telemetry nào không được phép mất.
- Sức chứa hàng đợi, kích thước bản ghi và số phần tử đang xử lý được hạch toán ở đâu.
- Ai chịu trách nhiệm retry, số lần thử tối đa, tuổi dữ liệu tối đa và ngân sách chờ.
- Đường lỗi của exporter được cô lập như thế nào, không bắt ngoại lệ nghiệp vụ một cách bao trùm.
- Shutdown có ngân sách kết thúc rõ ràng ra sao và phần còn lại được báo cáo thế nào.
- Dấu hiệu suy giảm được nhìn thấy ở đâu nếu chính đường quan sát chính đang không giao được dữ liệu.

Đây là các câu hỏi thiết kế, không phải hướng dẫn gây lỗi hoặc tạo tải trên hệ thống đang phục vụ. Không thay fake exporter bằng địa chỉ mạng lỗi để mở rộng bài học này.

## Lỗi thường gặp và cách sửa

**Dùng hàng đợi không giới hạn để tránh mất log.** Điều này chỉ đẩy rủi ro sang giữ dữ liệu vô hạn theo thời gian. Cần một chính sách mất có giải trình hoặc một kiến trúc lưu trữ phù hợp, không phải lời hứa giữ mọi thứ bằng RAM. **Cách sửa:** Trong mô hình này dùng `Queue(maxsize=2)`, bắt `Full` tại `put_nowait()` và tăng `dropped_full`; không dùng `maxsize=0` để diễn đạt giới hạn hai chỗ.

**Nhầm “không block khi đầy” với “exporter không block”.** Hai ranh giới khác nhau. Ví dụ không đặt exporter trên đường nghiệp vụ; một hàng đợi giới hạn đứng trước lời gọi export đồng bộ trong cùng hàm vẫn không bảo vệ phần chờ sau đó. **Cách sửa:** Giữ `respond()` chỉ tạo đáp án và thử enqueue; gọi `drain_one()` riêng, đối chiếu `export_attempts == 0` trước bước drain đầu tiên.

**Thêm lại ngay sự kiện lỗi vào cùng hàng đợi.** Nếu không có ngân sách rõ, một sự kiện có thể bị thử mãi và che khuất dữ liệu mới. Mô hình bỏ sau một lần thất bại để vòng đời kết thúc rõ ràng. **Cách sửa:** Sau `FAILURE`, chỉ tăng `export_failed` và hoàn tất tác vụ cục bộ, không gọi enqueue lại; tại trạng thái cuối phải có `export_attempts == admitted`.

**Chỉ nhìn số phần tử chờ.** Hàng đợi rỗng có thể vì mọi phần tử đã bị bỏ sau lỗi. Cần đọc đồng thời lý do mất và kết quả nghiệp vụ. **Cách sửa:** Đặt cạnh `queue_depth` các số `dropped_full`, `export_failed` và khẳng định đáp án nghiệp vụ; trong kịch bản mẫu, độ sâu bằng 0 vẫn đi cùng tổng mất bằng 4.

**Ghi mọi dữ kiện vào nhãn metric.** Request ID, nội dung lỗi tùy ý hoặc payload không phải lựa chọn tốt cho tập nhãn nhỏ, ổn định: chúng làm tập nhãn tăng không kiểm soát và có thể giữ dữ liệu nhạy cảm. Các tên bộ đếm của bài là minh họa cục bộ, không phải tên metric tiêu chuẩn của SDK. **Cách sửa:** Chỉ giữ sự kiện cố định `core_ok` và các bộ đếm lý do hữu hạn đã khai báo; không đưa payload hoặc định danh người dùng vào fixture.

**Gọi `join()` như thể đó là xác nhận backend đã lưu dữ liệu.** Kết thúc xử lý cục bộ và giao dữ liệu thành công là hai điều khác nhau. Trong chính sách này, xử lý bằng cách bỏ cũng đã kết thúc một tác vụ. **Cách sửa:** Diễn giải `task_done()` là hoàn tất kế toán cục bộ; dùng kết quả `FAILURE` để ghi thất bại, không gán trạng thái “đã giao” từ việc hàng đợi hoàn tất.

**Suy ra cam kết sản xuất từ bốn lời gọi hàm.** Ca nhỏ chứng minh nhánh kiểm soát đã chọn; nó không phải đo tải, thử mạng, kiểm tra đồng thời hoặc chứng nhận tính sẵn sàng của hệ thống thật. **Cách sửa:** Ghi kết luận là đối chiếu mô hình đơn luồng, không có I/O; không thêm cam kết độ trễ hay thay fake bằng endpoint lỗi để mở rộng minh họa.

## Bài thực hành

Các bài độc lập dưới đây chỉ yêu cầu đọc mã, tính trạng thái hoặc viết tiêu chí trên giấy. Mỗi bài bắt đầu bằng `Telemetry` và `Application` mới, vẫn giữ sức chứa hai chỗ, fake exporter thất bại cố định và không có I/O; không chạy bài học, thêm producer hay tác động collector thật.

1. **Kế toán cơ bản:** Gọi `respond()` đúng hai lần, chưa gọi `drain_one()`. Viết hai đáp án nghiệp vụ và bộ giá trị `core_ok`, `produced`, `admitted`, `dropped_full`, `queue_depth`, `export_attempts`, `export_failed`, `peak_depth`; kiểm tra hai phương trình kế toán ở điểm dừng này.
2. **Biên rỗng và hoàn tất một phần tử:** Theo thứ tự, gọi `drain_one()` hai lần khi chưa có sự kiện, gọi `respond()` một lần rồi gọi `drain_one()` một lần. Lập bảng ba giá trị trả về của drain, số lần thử xuất và độ sâu sau từng drain; nêu đáp án nghiệp vụ và tổng `export_failed` cuối cùng.
3. **So sánh hai lịch hữu hạn:** Lịch A gọi `respond()` ba lần rồi drain hai lần. Lịch B xen kẽ đúng ba cặp `respond()` rồi drain. Tính trạng thái cuối của từng lịch cho `core_ok`, `produced`, `admitted`, `dropped_full`, `queue_depth`, `export_attempts`, `export_failed`, `peak_depth`. Giải thích vì sao số nghiệp vụ thành công giống nhau nhưng số sự kiện được nhận khác nhau, không suy diễn kết quả thành một phép đo hiệu năng.
4. **Thiết kế tiêu chí nghiệm thu:** Một bản báo cáo giả định ghi `produced=4`, `admitted=3`, `dropped_full=1`, `export_failed=2`, `queue_depth=0`, không có phần tử đang xử lý, không retry và mọi lần xuất đều thất bại. Chỉ ra phương trình bị vi phạm; đưa ra hai khả năng sửa một trường số để báo cáo nhất quán, không tự chọn khả năng nào là quan sát thật. Viết thêm bốn điều kiện nghiệm thu bao gồm đáp án nghiệp vụ, giới hạn hàng đợi, đường gọi exporter và hạch toán mất dữ liệu.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Cả hai đáp án là `{"status": 200, "value": 42}`. Theo thứ tự trường trong đề, các giá trị là `(2, 2, 2, 0, 2, 0, 0, 2)`. Cả hai sự kiện đều vừa hàng đợi; `2 = 2 + 0` và `2 = 2 + 0` lần lượt kiểm tra tạo/nhận và nhận/chờ. Chưa drain nên không có lần thử xuất hoặc thất bại export.
2. Bảng drain theo thứ tự là `False / 0 / 0`, `False / 0 / 0`, `True / 1 / 0`, với ba cột là kết quả drain, số lần thử xuất lũy kế, độ sâu sau drain. Hai lần đầu gặp `Empty` nên không gọi exporter. Lời gọi nghiệp vụ ở giữa trả `{"status": 200, "value": 42}` và tạo một sự kiện; lần drain cuối lấy nó, ghi một thất bại rồi bỏ, do đó `export_failed=1`.
3. Theo thứ tự trường bài 1, lịch A kết thúc ở `(3, 3, 2, 1, 0, 2, 2, 2)`; lịch B ở `(3, 3, 3, 0, 0, 3, 3, 1)`. Lịch A đầy trước lần gọi thứ ba nên bỏ một sự kiện mới, lịch B giải phóng chỗ sau mỗi lời gọi. Ba đáp án nghiệp vụ của mỗi lịch vẫn giống đáp án cố định vì không phụ thuộc việc nhận telemetry. Khác biệt là trạng thái kế toán theo lịch đã cho, không phải tốc độ xử lý.
4. Phương trình tạo đúng (`4 = 3 + 1`) nhưng phương trình nhận sai (`3` không bằng `0 + 2`). Có thể sửa `queue_depth` thành `1` nếu giữ số thất bại, hoặc sửa `export_failed` thành `3` nếu giữ độ sâu bằng 0; cần bằng chứng để chọn, không sửa số chỉ để báo cáo đẹp. Bốn điều kiện nghiệm thu có thể là: (a) mỗi lời gọi nghiệp vụ dự kiến đều trả đúng đáp án cố định; (b) độ sâu ở mọi điểm dừng được xét nằm trong `0..2`, có một nhánh đầy được đối chiếu riêng; (c) `export_attempts` chỉ đổi khi gọi drain có phần tử, không đổi trong `respond()`; (d) ở các điểm dừng không có phần tử đang xử lý, hai phương trình kế toán khớp và báo cáo tách mất do đầy với mất sau export. Số đếm telemetry tự nó không chứng minh giá trị nghiệp vụ đúng.

</details>

## Câu hỏi tự kiểm tra

Không cần thực thi mã hay thay đổi môi trường để làm các câu sau.

1. Tại sao lời gọi nghiệp vụ thứ ba vẫn trả đúng nhưng không làm tăng `admitted`?
2. Sự kiện lấy ra trong lần `drain_one()` đầu tiên đang ở đâu sau khi fake exporter trả `FAILURE`?
3. Nếu bỏ lời gọi nghiệp vụ thứ tư và giữ các bước còn lại, kết quả kỳ vọng của ba lần gọi `drain_one()` cuối sẽ thay đổi ra sao?
4. Nếu chỉ đổi chính sách sang retry mà giữ nguyên công thức `admitted = queue_depth + export_failed`, vấn đề kế toán nào xuất hiện?
5. Vì sao không thể tuyên bố “đáp ứng dưới 10 ms” từ các `assert` trong ví dụ?

### Gợi ý tự đối chiếu

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Hàng đợi đã chứa hai sự kiện. Nhánh `Full` tăng `dropped_full` rồi trả lại cho hàm nghiệp vụ; kết quả nghiệp vụ không phụ thuộc giá trị trả về đó.
2. Nó không còn trong hàng đợi và không được lưu lại trong exporter giả. Nó đã bị bỏ theo chính sách, được tính vào `export_failed`.
3. Sau lần lấy đầu tiên chỉ còn một sự kiện. Ba lần lấy cuối lần lượt trả `True`, `False`, `False`; tổng lần thử export bằng 2, số nghiệp vụ thành công bằng 3, số bỏ do đầy vẫn bằng 1.
4. Phải tách thất bại của một lần thử khỏi sự kiện bị bỏ cuối cùng, đồng thời tính phần tử chờ retry hoặc đang xử lý. Nếu không, cùng một sự kiện dễ bị đếm nhiều lần.
5. Không có phép đo thời gian, lịch chạy đồng thời hoặc máy chủ thật trong mô hình. `assert` kiểm tra giá trị và số đếm, không đặt cận thời gian thực thi.

</details>

## Checklist trước khi xuất bản

- [ ] Xác nhận fixture chỉ dùng sự kiện tổng hợp cố định, fake exporter trong tiến trình và không có địa chỉ mạng, socket hoặc collector thật.
- [ ] Đối chiếu `Queue(maxsize=2)` và xác nhận nhánh `Full` bỏ sự kiện mới, tăng `dropped_full`, không đợi chỗ trống.
- [ ] Kiểm tra `respond()` không gọi exporter hoặc drain và vẫn trả đúng từ điển khi enqueue bị từ chối.
- [ ] Có khẳng định giá trị nghiệp vụ cả trước lẫn sau một kết quả export thất bại đã định trước.
- [ ] Đối chiếu mọi điểm dừng của kịch bản để độ sâu không vượt hai và `peak_depth` cuối bằng hai.
- [ ] Xác nhận mỗi sự kiện được nhận chỉ được thử xuất một lần, không có retry, hàng đợi phụ hoặc lịch sử payload.
- [ ] Kiểm tra nhánh drain khi rỗng trả `False` và không tăng `export_attempts` hoặc `export_failed`.
- [ ] Phân biệt `task_done()` với xác nhận giao dữ liệu; ở trạng thái cuối báo cáo rõ ba lần export lỗi và một lần bỏ do đầy.
- [ ] Đối chiếu hai phương trình kế toán tại các điểm dừng không có phần tử đang xử lý, không áp dụng máy móc cho mô hình có retry hoặc thành công.
- [ ] Giữ lời gọi có tác dụng bên ngoài câu `assert` và ghi rõ khẳng định có thể bị bỏ khi Python tối ưu hóa.
- [ ] Kết luận chỉ nói về mô hình đơn luồng hữu hạn; không tuyên bố đã chạy thử, đo độ trễ, phát tải hoặc chứng minh tính sẵn sàng của hệ thống thật.

## Kết luận

Một thiết kế quan sát có khả năng suy giảm không cố giữ mọi sự kiện bằng mọi giá. Nó chốt giới hạn tài nguyên, công bố chính sách bỏ, tách export khỏi kết quả nghiệp vụ và giữ được bằng chứng về dữ liệu đã mất. Trong minh họa này, hàng đợi chỉ có hai chỗ, exporter giả luôn báo lỗi, cả bốn lời gọi nghiệp vụ tổng hợp vẫn có đáp án đúng, còn mọi sự kiện bị mất đều được hạch toán rõ ràng. Kết luận dừng ở mô hình trong tiến trình; không có collector hoặc dịch vụ thật nào được tác động hay kiểm tra.

## Tài liệu tham khảo

- [Python 3.12: queue — hàng đợi đồng bộ](https://docs.python.org/3.12/library/queue.html): Tra cứu `maxsize`, `put_nowait()`, `get_nowait()`, ngoại lệ `Full`/`Empty` và ý nghĩa kế toán của `task_done()`.
- [Python 3.12: QueueHandler](https://docs.python.org/3.12/library/logging.handlers.html#queuehandler): Đối chiếu cơ chế enqueue và xử lý lỗi khi chuyển logging qua hàng đợi; không suy rằng có sẵn bộ đếm mất dữ liệu của mô hình.
- [OpenTelemetry: Error handling](https://opentelemetry.io/docs/specs/otel/error-handling/#basic-error-handling-principles): Tra cứu nguyên tắc cô lập lỗi nội bộ của telemetry khỏi ứng dụng được quan sát.
- [OpenTelemetry: Logs SDK — Batching processor](https://opentelemetry.io/docs/specs/otel/logs/sdk/#batching-processor): Phân biệt giới hạn hàng đợi, batch và ngân sách export khi đối chiếu mô hình với đặc tả SDK.
- [Python 3.12: câu lệnh assert](https://docs.python.org/3.12/reference/simple_stmts.html#the-assert-statement): Tra cứu tác động của tối ưu hóa lên khẳng định để không đặt tác dụng cần thiết trong `assert`.
