# Phân biệt xử lý có trạng thái và không trạng thái

Một phép kiểm tra nhiệt độ vượt ngưỡng có thể quyết định ngay từ một sự kiện. Muốn tính nhiệt độ trung bình trong năm phút, chương trình phải nhớ những sự kiện đã nhận hoặc một phần tổng hợp của chúng. Hai bài toán cùng đọc một stream nhưng có yêu cầu lưu giữ, phục hồi và mở rộng khác nhau.

Trong kỹ thuật dữ liệu, phân biệt xử lý không trạng thái và có trạng thái giúp chọn operator, khóa phân vùng, cơ chế dọn dữ liệu và checkpoint phù hợp. Nó cũng giúp nhận diện những pipeline trông đơn giản ở mã nhưng đang giữ lịch sử trong cache, database hoặc biến toàn cục không được quản lý.

Sau bài học, bạn có thể:

- Phân loại phép biến đổi theo sự phụ thuộc vào lịch sử.
- Xác định state tối thiểu cho aggregation, dedup, join và phát hiện mẫu.
- Thiết kế keyed state và cửa sổ với giới hạn rõ ràng.
- Phân biệt watermark, TTL và thời gian xử lý.
- Giải thích checkpoint, replay và tác động của việc đổi schema state.
- Ước lượng tài nguyên và kiểm thử tính đúng khi restart hoặc đổi số worker.

## 1. Định nghĩa theo đầu vào cần thiết để tính kết quả

### Xử lý không trạng thái

Một phép xử lý không trạng thái, *stateless*, không cần nhớ các sự kiện trước để tính kết quả của sự kiện hiện tại theo hợp đồng của operator.

Có thể mô tả:

```text
output = f(event, fixed_configuration)
```

Ví dụ:

- Parse một thông điệp thành các trường có kiểu.
- Chọn một số cột hoặc đổi đơn vị theo công thức cố định.
- Kiểm tra các ràng buộc nội tại của một hàng.
- Gắn cờ nhiệt độ vượt một ngưỡng đã phiên bản hóa.
- Lọc một hàng theo điều kiện chỉ phụ thuộc hàng đó.

Các biến cục bộ tạo ra trong lúc xử lý một event không làm operator trở thành stateful. Parser có buffer, runtime có bộ nhớ và network có hàng đợi, nhưng chúng không nhất thiết là lịch sử nghiệp vụ cần giữ giữa các event.

### Xử lý có trạng thái

Một phép xử lý có trạng thái, *stateful*, cần thông tin được giữ qua nhiều event hoặc cần timer/thời gian để quyết định kết quả.

```text
(new_state, outputs) = g(previous_state, event)
```

Timer hoặc watermark cũng có thể kích hoạt:

```text
(new_state, outputs) = h(previous_state, time_progress)
```

Ví dụ:

- Đếm số event từ trước tới nay theo thiết bị.
- Tính tổng, trung bình hoặc top-N trong cửa sổ.
- Nhận diện event ID đã từng thấy để khử bản sao.
- Ghép hai stream mà sự kiện hai bên không đến cùng lúc.
- Gom session hoặc phát hiện một chuỗi hành vi.

Flink mô tả stateful operator là những phép cần nhớ thông tin qua nhiều event và cung cấp cơ chế managed state để hỗ trợ phục hồi, phân phối lại. Khái niệm này giúp phân biệt state nghiệp vụ với một biến tạm của hàm. [Apache Flink: Stateful Stream Processing](https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/stateful-stream-processing/)

## 2. Phạm vi phân loại là operator, không chỉ toàn ứng dụng

Một pipeline thường có cả hai loại:

```text
Đọc nguồn
    → parse/validate            không trạng thái theo từng event
    → chuẩn hóa đơn vị          không trạng thái với quy tắc cố định
    → dedup theo event_id       có trạng thái
    → trung bình theo cửa sổ    có trạng thái
    → ghi sink                 cần xét giao thức commit riêng
```

Một bước map có thể stateless, nhưng ứng dụng vẫn có checkpoint nguồn và sink vẫn có state. Do đó “transform không trạng thái” không có nghĩa cả hệ thống không cần dữ liệu bền vững.

Ngược lại, tạo một class có dictionary không tự làm state được engine quản lý. Nếu dictionary không được checkpoint, mất khi worker chết hoặc không được chuyển khi đổi partition, nó chỉ là state tự quản với các trách nhiệm chưa được giải quyết.

### Không trạng thái không đồng nghĩa tính xác định

Một hàm không nhớ lịch sử stream nhưng gọi API lấy tỷ giá hiện tại hoặc đọc giờ hệ thống có thể trả kết quả khác khi replay. Nó có thể không có managed event state trong operator, nhưng phụ thuộc trạng thái bên ngoài thay đổi.

Nếu cần dựng lại cùng kết quả, phải giữ/version hóa dữ liệu tra cứu và cấu hình. Tính không trạng thái và tính xác định là hai thuộc tính khác nhau.

### Tra cứu bảng tĩnh và join hai stream

Tra cứu một bảng tham chiếu bất biến không cần giữ lịch sử các event đã đi qua để tìm cặp tương lai. Tuy vậy, bảng tham chiếu vẫn cần bộ nhớ hoặc I/O, và version của nó ảnh hưởng kết quả.

Join hai stream thường cần giữ dữ liệu chưa ghép từ cả hai bên, vì cặp phù hợp có thể đến sau. Đây là state của stream, với bài toán thời hạn chờ và dọn dữ liệu.

Tên “join” không đủ để kết luận cách quản lý state. Cần xem loại input, điều kiện thời gian và cách engine triển khai.

## 3. Tình huống xuyên suốt: luồng nhiệt độ thiết bị

Ví dụ học tập dùng các sự kiện nhiệt độ nguyên theo °C. Mỗi event ID là duy nhất trong nguồn logic và phải giữ nguyên payload khi được phát lại. Đây là dữ liệu minh họa, không phải ngưỡng vận hành cho thiết bị thực.

Tất cả thời gian bên dưới thuộc ngày 01/12/2026 và dùng UTC:

| Thứ tự nhận | Event ID | Thiết bị | Event time | temperature_c |
|---:|---|---|---|---:|
| 1 | e1 | A | 10:01 | 20 |
| 2 | e2 | B | 10:02 | 30 |
| 3 | e3 | A | 10:04 | 24 |
| 4 | e4 | A | 10:06 | 22 |
| 5 | e5 | A | 10:03 | 26 |
| 6 | e3 | A | 10:04 | 24 |

e5 đến sau e4 dù event time sớm hơn. Hàng cuối là bản sao giống hệt của e3, không phải một phép đo mới.

Ba yêu cầu:

1. Gắn cờ `is_hot = temperature_c >= 25` cho từng event.
2. Khử bản sao theo event ID, báo xung đột nếu cùng ID khác payload.
3. Tính `sum`, `count`, `average` theo thiết bị và cửa sổ năm phút dạng `[start, end)`.

Trong nhánh chuẩn, mọi event hợp lệ đến trước khi cửa sổ tương ứng bị đóng. Chưa áp dụng một chính sách loại late event tự động chỉ từ bảng thứ tự nhận.

Kết quả đúng sau dedup:

| Thiết bị | Cửa sổ UTC | Tổng nhiệt độ | Số phép đo | Trung bình |
|---|---|---:|---:|---:|
| A | [10:00, 10:05) | 70 | 3 | 70/3, khoảng 23,3333 |
| B | [10:00, 10:05) | 30 | 1 | 30 |
| A | [10:05, 10:10) | 22 | 1 | 22 |

Các phép đo của A ở cửa sổ đầu là 20, 24 và 26. Nếu không khử e3 lặp, tổng thành 94, count thành 4 và average thành 23,5. Dữ liệu vẫn có kiểu hợp lệ nhưng kết quả sai theo hợp đồng.

## 4. State tối thiểu khác với giữ toàn bộ lịch sử

Muốn tính trung bình, không cần lưu mọi nhiệt độ nếu chỉ cần kết quả tổng hợp. Có thể giữ:

```text
state[(device_id, window_start)] = (sum, count)
average = sum / count
```

Việc giữ average đơn lẻ không đủ để kết hợp chính xác các phần có số hàng khác nhau. Cần sum/count hoặc average cùng trọng số thích hợp.

Với fixture:

```text
Sau e1:
    A, 10:00 → sum=20, count=1

Sau e3:
    A, 10:00 → sum=44, count=2

Sau e4:
    A, 10:05 → sum=22, count=1

Sau e5:
    A, 10:00 → sum=70, count=3
```

Dedup cần state khác:

```text
seen[event_id] = payload_identity
```

Một set ID đủ để biết đã thấy, nhưng nếu hợp đồng cần phát hiện cùng ID khác payload, phải giữ thêm thông tin có thể đối chiếu. Có thể lưu payload chuẩn hóa hoặc fingerprint phù hợp, cùng quy tắc xử lý xung đột.

| Bài toán | State thường cần |
|---|---|
| Tổng/đếm theo khóa | Bộ tích lũy cho từng khóa |
| Trung bình theo cửa sổ | Sum/count theo khóa–cửa sổ |
| Top-N | Các ứng viên và thông tin cập nhật cần thiết |
| Dedup | Danh tính event đã thấy trong phạm vi bảo đảm |
| Stream-stream join | Các hàng/chỉ mục chưa hết khả năng ghép |
| Session | Session đang mở, thời điểm liên quan và tổng hợp |
| Phát hiện chuỗi | Tiến độ mẫu, event cần giữ và timer |

Không có công thức duy nhất cho mọi stateful operator. Chọn cấu trúc theo câu hỏi phải trả lời, yêu cầu sửa/xóa và chính sách dữ liệu muộn.

## 5. Khóa quyết định state thuộc về ai

Nếu tính trung bình theo thiết bị, mọi event của cùng `device_id` cần được xử lý cùng state logic. Engine có thể hash-partition dữ liệu để phân phối các khóa tới worker.

```text
A → worker 1 → state của A
B → worker 2 → state của B
C → worker 1 → state của C
```

Worker 1 có nhiều khóa nhưng state của A và C không được trộn. Khi đổi số worker, hệ thống phải chuyển/khôi phục state theo quy tắc phân vùng mới.

Một lỗi thường gặp là để mỗi worker giữ `totals[device_id]` riêng mà không bảo đảm mọi event của cùng thiết bị được định tuyến nhất quán. Kết quả có thể bị tách thành nhiều tổng không hoàn chỉnh.

### Keyed state và operator state

Keyed state gắn với khóa dữ liệu, như tổng của từng thiết bị. Một số state khác gắn với operator hoặc phần input, chẳng hạn tiến độ nguồn, buffer/chỉ mục hoặc thông tin điều phối. Engine có API và quy tắc phân phối lại riêng.

Không chuyển một state toàn cục thành keyed state chỉ bằng cách thêm một key cố định cho mọi event. Làm vậy có thể dồn toàn bộ công việc về một điểm và tạo bottleneck.

### Khóa nóng và dữ liệu lệch

Nếu một thiết bị sinh 80% event, tăng số worker không tự chia nhỏ state/công việc của khóa đó. Cần xem có thể tổng hợp một phần rồi hợp nhất mà vẫn bảo toàn phép tính không.

Sum/count có thể kết hợp bằng cộng. Trung bình của các trung bình không trọng số thường sai. Các bài toán phụ thuộc chuỗi hoặc toàn bộ thứ tự không dễ chia bằng salting tùy ý.

Phân vùng là một quyết định ngữ nghĩa và hiệu năng, không chỉ là nút tăng parallelism.

## 6. Cửa sổ giới hạn câu hỏi, nhưng cần điều kiện kết thúc

Cửa sổ event time phân nhóm theo thời điểm sự kiện xảy ra, không theo lúc worker tình cờ nhận nó.

Trong ví dụ:

```text
[10:00, 10:05): nhận timestamp >= 10:00 và < 10:05
[10:05, 10:10): nhận timestamp >= 10:05 và < 10:10
```

Event lúc đúng 10:05 thuộc cửa sổ thứ hai. e5 lúc 10:03 vẫn thuộc cửa sổ đầu dù đến sau e4.

Cửa sổ processing time lại dựa vào đồng hồ xử lý. Khi replay vào một thời điểm khác, event có thể rơi vào nhóm khác nếu hợp đồng không cố định các yếu tố đó.

### Có window chưa chắc state sẽ tự được xóa

Để bỏ state của một cửa sổ, hệ thống cần biết sẽ không tiếp tục cập nhật nó theo chính sách đang dùng. Chỉ khai báo độ dài năm phút không trả lời được có chấp nhận event đến muộn hai giờ hay không.

Các lựa chọn gồm:

- Chờ watermark/progress phù hợp rồi đóng.
- Giữ và phát bản sửa khi event muộn tới.
- Loại/chuyển riêng event ngoài giới hạn đã khai báo.
- Kết hợp output gần thời gian thực với backfill đối soát sau.

Mỗi lựa chọn ảnh hưởng độ trễ output, độ đầy đủ và tài nguyên. Không chọn cleanup chỉ để giảm RAM mà không xác định dữ liệu nào có thể bị loại khỏi kết quả.

## 7. Mô hình Python để nhìn thấy state thay đổi

Đoạn mã sau dùng Python 3.10 trở lên, minh họa một tiến trình tuần tự. Nó không phải triển khai streaming production: chưa có partition, storage bền vững, checkpoint, concurrency hoặc commit sink.

```python
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from fractions import Fraction


WINDOW_SIZE = timedelta(minutes=5)


@dataclass(frozen=True)
class SensorEvent:
    event_id: str
    device_id: str
    event_time: datetime
    temperature_c: int


@dataclass
class Aggregate:
    total: int = 0
    count: int = 0


def validate(event):
    if type(event.event_id) is not str or not event.event_id:
        raise ValueError("INVALID_EVENT_ID")
    if type(event.device_id) is not str or not event.device_id:
        raise ValueError("INVALID_DEVICE_ID")
    if not isinstance(event.event_time, datetime):
        raise ValueError("EVENT_TIME_MUST_BE_DATETIME")
    if (
        event.event_time.tzinfo is None
        or event.event_time.utcoffset() is None
    ):
        raise ValueError("TIMEZONE_REQUIRED")
    if type(event.temperature_c) is not int:
        raise ValueError("TEMPERATURE_MUST_BE_INTEGER")


def classify(event):
    # Không đọc lịch sử event trước.
    validate(event)
    return {
        "event_id": event.event_id,
        "device_id": event.device_id,
        "is_hot": event.temperature_c >= 25,
    }


def window_start(event_time):
    utc = event_time.astimezone(timezone.utc)
    return utc.replace(
        minute=(utc.minute // 5) * 5,
        second=0,
        microsecond=0,
    )


def signature(event):
    return (
        event.device_id,
        event.event_time.astimezone(timezone.utc),
        event.temperature_c,
    )


def render(key, aggregate):
    device_id, start = key
    return {
        "device_id": device_id,
        "window_start": start.isoformat(),
        "window_end": (start + WINDOW_SIZE).isoformat(),
        "sum": aggregate.total,
        "count": aggregate.count,
        "average": Fraction(aggregate.total, aggregate.count),
    }


class WindowProcessor:
    def __init__(self):
        self.seen = {}
        self.windows = {}
        self.watermark = None

    def process(self, event):
        validate(event)
        payload = signature(event)

        if event.event_id in self.seen:
            if self.seen[event.event_id] != payload:
                raise ValueError("EVENT_ID_PAYLOAD_CONFLICT")
            return "DUPLICATE"

        start = window_start(event.event_time)
        end = start + WINDOW_SIZE

        # Chính sách riêng của mô hình: cửa sổ đã đóng không mở lại.
        if self.watermark is not None and end <= self.watermark:
            return "LATE_FOR_CLOSED_WINDOW"

        key = (event.device_id, start)
        aggregate = self.windows.setdefault(key, Aggregate())
        aggregate.total += event.temperature_c
        aggregate.count += 1
        self.seen[event.event_id] = payload
        return "UPDATED"

    def current_results(self):
        return [
            render(key, self.windows[key])
            for key in sorted(self.windows)
        ]

    def advance_watermark(self, new_watermark):
        if (
            not isinstance(new_watermark, datetime)
            or new_watermark.tzinfo is None
            or new_watermark.utcoffset() is None
        ):
            raise ValueError("WATERMARK_MUST_BE_AWARE_DATETIME")

        value = new_watermark.astimezone(timezone.utc)
        if self.watermark is not None and value < self.watermark:
            raise ValueError("WATERMARK_CANNOT_MOVE_BACKWARD")
        self.watermark = value

        closed_keys = [
            key for key in self.windows
            if key[1] + WINDOW_SIZE <= value
        ]
        finalized = [
            render(key, self.windows[key])
            for key in sorted(closed_keys)
        ]
        for key in closed_keys:
            del self.windows[key]

        return finalized


def utc_time(hour, minute):
    return datetime(
        2026, 12, 1, hour, minute, tzinfo=timezone.utc
    )


events = [
    SensorEvent("e1", "A", utc_time(10, 1), 20),
    SensorEvent("e2", "B", utc_time(10, 2), 30),
    SensorEvent("e3", "A", utc_time(10, 4), 24),
    SensorEvent("e4", "A", utc_time(10, 6), 22),
    SensorEvent("e5", "A", utc_time(10, 3), 26),
    SensorEvent("e3", "A", utc_time(10, 4), 24),
]

processor = WindowProcessor()
for event in events:
    print(classify(event), processor.process(event))

print("Current:", processor.current_results())
print(
    "Finalized:",
    processor.advance_watermark(utc_time(10, 5)),
)
print("Remaining:", processor.current_results())
```

Kỳ vọng:

- Năm lần đầu trả `UPDATED`, lần cuối trả `DUPLICATE`.
- `current_results` trước đóng có ba nhóm như bảng phần 3.
- Khi watermark được đưa tới 10:05, hai nhóm của cửa sổ [10:00, 10:05) được trả là finalized và xóa khỏi `windows`.
- State của A trong [10:05, 10:10) vẫn còn.
- `seen` vẫn có năm event ID vì ví dụ chưa có cleanup dedup.

`Fraction` giữ tỷ số chính xác của phép trung bình để đối chiếu; việc format số thập phân phục vụ hiển thị là bước riêng.

Ở đây watermark do chương trình thử chủ động đưa vào. Mã không tự suy watermark từ thời gian hiện tại hoặc từ event lớn nhất. Điều kiện `end <= watermark` là chính sách cụ thể của mô hình minh họa, không khẳng định mọi engine/API đóng state bằng đúng điều kiện đó.

Sau khi đóng cửa sổ đầu, nếu một event mới e6 của A có event time 10:02 tới, nó bị trả `LATE_FOR_CLOSED_WINDOW`. Ứng dụng thử cần đếm/lưu event muộn theo chính sách; không biến nó thành một hàng đã được tính vào trung bình.

Mô hình giữ toàn bộ `seen` là có chủ đích để phơi bày một điểm: **dọn window state không tự dọn mọi loại state trong pipeline**.

## 8. Watermark và TTL giải quyết hai câu hỏi khác nhau

### Watermark

Watermark mô tả tiến độ event time theo hợp đồng của engine/nguồn. Nó hỗ trợ quyết định lúc nào có thể hoàn tất một phần kết quả hoặc dọn state có liên quan đến thời gian sự kiện.

Nó không phải bằng chứng vật lý rằng không còn event cũ trên mạng. Có thể vẫn nhận dữ liệu có event time trước watermark; hệ thống xử lý theo chính sách late data.

Nếu một input hoặc partition chậm/ngừng, watermark tổng hợp có thể tiến chậm hoặc đứng lại. Khi đó state có thể tiếp tục được giữ dù đồng hồ thực đã đi qua nhiều giờ.

Các engine có cách tổng hợp watermark, trigger và cleanup khác nhau. Khi dùng Spark, cần kiểm tra điều kiện watermark cùng operator/output mode thực tế, thay vì suy từ độ dài window rằng state đã được thu hồi. [Spark Structured Streaming: Window operations and watermarking](https://spark.apache.org/docs/latest/streaming/apis-on-dataframes-and-datasets.html)

### TTL

TTL quy định thời hạn state có hiệu lực hoặc được dọn theo một loại đồng hồ và chính sách cập nhật. Cần hỏi:

- Dựa trên processing time hay event time?
- Được làm mới khi ghi, khi đọc hay khi có hoạt động nào?
- State hết hạn có còn được trả khi đọc không?
- Cleanup vật lý xảy ra ngay hay dần về sau?
- Khôi phục sau lỗi xử lý thời gian hết hạn như thế nào?

Ví dụ tài liệu Flink về keyed-state TTL mô tả TTL dựa trên processing time cùng các lựa chọn visibility/cleanup. Không đồng nhất TTL đó với watermark event time. [Apache Flink: State Time-To-Live](https://nightlies.apache.org/flink/flink-docs-stable/docs/dev/datastream/fault-tolerance/state/#state-time-to-live-ttl)

### Cleanup thay đổi bảo đảm dữ liệu

Nếu xóa event ID khỏi dedup sau một giờ, một bản sao phát lại sau hai ngày có thể được xem là event mới. Cửa sổ bảo đảm chống lặp phải khớp với khả năng replay và chính sách xử lý muộn.

Nếu xóa state “tổng từ trước tới nay” sau 30 phút không hoạt động, lần event tiếp theo sẽ bắt đầu từ state rỗng. Kết quả không còn là tổng toàn lịch sử, mà là một định nghĩa có thời hạn hoặc phiên mới.

Không thêm TTL ngắn chỉ để hết lỗi bộ nhớ rồi giữ nguyên mô tả chỉ số. Hãy xác định rõ state nào được phép quên và tác động tới đầu ra.

### Final output có thể cần sửa hoặc backfill

Có ba hướng sau khi cửa sổ bị đóng:

1. Loại/chuyển event muộn ra kênh riêng.
2. Cho phép sửa kết quả đã phát bằng upsert/retraction có danh tính.
3. Dựng lại/backfill một phạm vi từ dữ liệu raw và công bố phiên bản mới.

Mỗi hướng cần sink và downstream tương thích. Nếu liên tục append các bản trung bình mới rồi người đọc sum tất cả bản, kết quả sẽ sai.

## 9. State của join và session không chỉ là sum/count

### Join hai stream

Giả sử ghép sự kiện yêu cầu với phản hồi theo request ID, chấp nhận phản hồi trong 10 phút sau yêu cầu. Khi yêu cầu tới trước, phải giữ thông tin chờ phản hồi. Nếu phản hồi tới trước do lệch thứ tự, cũng cần chính sách giữ phía đó.

State có thể gồm:

```text
requests_by_id
responses_by_id
event-time bounds
timers / expiration information
matched or emitted-result metadata
```

Một điều kiện thời gian hữu hạn và tiến độ watermark phù hợp giúp xác định lúc một hàng không còn khả năng có match hợp lệ. Không có giới hạn thời gian, hệ thống có thể phải giữ ngày càng nhiều hàng chưa ghép.

Outer join còn cần quyết định khi nào được phát kết quả “không có match”. Chưa thấy phản hồi ở thời điểm hiện tại không đồng nghĩa nó sẽ không đến trong khoảng cho phép.

Nếu một request có nhiều response hợp lệ, join có thể tạo nhiều hàng. Tính số dòng output cần dựa trên cardinality và hợp đồng, không mặc định một–một.

### Session

Session thường gom các event liên tiếp theo một khoảng không hoạt động. Một event đến muộn có thể kéo dài hoặc nối hai session trước đó, nên state có thể cần giữ ranh giới và tổng hợp đủ để sửa.

Xóa session ngay khi đồng hồ xử lý vừa đi qua khoảng nghỉ có thể sai nếu session được định nghĩa bằng event time và còn chấp nhận dữ liệu muộn.

### Dedup cũng là stateful

Một phép `dropDuplicates` trông giống thao tác trên một hàng không có aggregate, nhưng nó cần biết những identity đã thấy. Số key dedup có thể tăng theo tốc độ event mới, không chỉ số thiết bị.

Cùng ID nhưng payload khác là xung đột, không phải bản sao có thể bỏ qua. Hợp đồng dedup phải nêu danh tính event, phạm vi và chính sách xung đột.

## 10. State phụ thuộc vào output contract

Trung bình của A ở cửa sổ đầu thay đổi trong lúc input tới:

```text
Sau e1: 20/1 = 20
Sau e3: 44/2 = 22
Sau e5: 70/3 ≈ 23,3333
```

Đó là các phiên bản của cùng một kết quả, không phải ba phép đo trung bình độc lập cần cộng lại.

Có thể chọn:

| Hợp đồng output | Ý nghĩa | Sink cần hỗ trợ |
|---|---|---|
| Phát cập nhật | Kết quả mới nhất cho khóa–cửa sổ | Upsert/version hoặc changelog phù hợp |
| Chỉ phát khi hoàn tất | Một kết quả theo chính sách đóng | Chấp nhận độ trễ chờ và quy tắc late data |
| Phát thay đổi/retraction | Mô tả cách sửa kết quả cũ | Consumer hiểu loại thay đổi |
| Snapshot toàn kết quả hiện hành | Mỗi lần là một tập thay thế | Cơ chế thay thế/publication phù hợp |

Các tên output mode cụ thể tùy engine; không đổi mode mà giữ nguyên sink semantics nếu chúng không tương thích.

Đối với lakehouse hoặc kho dữ liệu, định danh kết quả có thể là `(device_id, window_start, window_end, metric_version)`. Thêm version khi thay logic giúp đối chiếu các thế hệ sản phẩm dữ liệu; nó không phải lý do tạo bản sao mới cho mỗi retry.

Một query dbt đọc bảng kết quả cần biết đang có hàng mới nhất, lịch sử update hay changelog. Không dùng cùng phép `SUM` cho cả ba dạng mà không xử lý phiên bản.

## 11. Checkpoint phải khớp state và tiến độ nguồn

Sau ba quan sát đầu của fixture, state hợp lệ gồm:

```text
window A [10:00,10:05): sum=44, count=2
window B [10:00,10:05): sum=30, count=1
seen: e1, e2, e3
input progress: đã xử lý ba quan sát đầu
```

Một điểm phục hồi cần gắn những phần này với nhau, cùng timer/watermark và metadata cần thiết theo engine.

Nếu khôi phục input progress sau ba quan sát nhưng state rỗng, e1/e2/e3 không được đọc lại và kết quả thiếu. Nếu aggregate state cũ nhưng dedup state mới hơn, replay có thể bị dedup bỏ dù tác dụng tương ứng chưa có trong aggregate.

Managed checkpoint không chỉ là ghi một số offset ra file. Nó phải biểu diễn một trạng thái nhất quán của xử lý phân tán, rồi dùng nguồn replay được để tiếp tục.

Tài liệu Flink mô tả checkpoint gắn vị trí input với state của operator để phục hồi bằng replay. Điều đó không bao trùm một dictionary hoặc database ngoài nếu chúng không tham gia cơ chế đã thiết kế. [Apache Flink: State persistence](https://nightlies.apache.org/flink/flink-docs-stable/docs/concepts/stateful-stream-processing/#state-persistence)

### State được quản lý và biến tự giữ

Một global dictionary trong Python UDF có thể:

- Được tạo riêng trên nhiều worker.
- Mất khi tiến trình bị restart.
- Không đồng bộ với checkpoint của engine.
- Không chuyển đúng khi đổi partition.
- Bị thực thi lại khi task retry.

Nó vẫn là lịch sử mà logic phụ thuộc, nhưng chưa có các bảo đảm của managed state. Muốn dùng state tự quản, phải tự thiết kế partitioning, transaction, phục hồi và consistency.

### Checkpoint không tự bảo đảm sink bên ngoài

Engine có thể khôi phục state đúng nhưng ghi output lặp nếu sink đã commit trước crash và không xử lý retry an toàn. Cần commit protocol hoặc sink lũy đẳng phù hợp.

Tương tự, một side effect như gọi API trong hàm state có thể chạy lại khi replay. Bảo đảm nội bộ của state store không tự biến API thành một phần của transaction.

## 12. Ước lượng kích thước và chi phí state

State không chỉ có chi phí bộ nhớ khi xử lý. Nó còn tạo I/O đọc/ghi, chi phí checkpoint, khôi phục và chuyển dữ liệu khi rescale.

Một ước lượng đơn giản cho aggregation:

```text
Dung lượng logic
    ≈ số nhóm khóa–cửa sổ đang giữ
      × số byte logic mỗi entry
```

Giả sử có 100.000 khóa và tại thời điểm xét mỗi khóa giữ ba window entry, mỗi entry 64 byte logic:

```text
100.000 × 3 × 64 = 19.200.000 byte
                    ≈ 18,31 MiB
```

Đây không phải dự báo RAM thực tế. Còn key serialization, index, object, timer, metadata, storage backend, cache và bản sao/checkpoint. Một dictionary Python có overhead khác mảng hoặc state backend trên đĩa.

Số ba cửa sổ đang giữ là giả định của phép tính. Nếu watermark đứng lại hoặc cleanup không hoạt động, số window entry có thể tăng hơn mức đó.

### Dedup có thể lớn hơn aggregate

Giả sử mỗi giây có 20.000 ID mới, cần giữ một giờ và mỗi entry logic 48 byte:

```text
Số entry ≈ 20.000 × 3.600 = 72.000.000

Dung lượng logic ≈ 72.000.000 × 48
                = 3.456.000.000 byte
                ≈ 3,22 GiB
```

Chưa cộng overhead và giả sử tốc độ/cleanup ổn định. Một aggregation chỉ có 100.000 thiết bị vẫn có thể đi cùng hàng chục triệu event ID trong dedup.

Nếu cần giữ payload hoặc nhiều thuộc tính để phát hiện xung đột, entry còn lớn hơn. Không dùng số thiết bị làm ước lượng cho mọi loại state.

### Backend trên đĩa vẫn có giới hạn

Đưa state ra đĩa có thể giảm áp lực heap, nhưng phải tính độ trễ truy cập, write amplification, cache, dung lượng, compaction và tốc độ khôi phục. Nó không loại bỏ nhu cầu cleanup hoặc thay đổi miền bảo đảm.

Tăng số worker có thể giúp phân phối nhiều khóa, nhưng một key nóng, một state toàn cục hoặc checkpoint storage chậm vẫn có thể là giới hạn.

### Checkpoint và thời gian phục hồi

Checkpoint thường xuyên hơn có thể giảm đoạn input cần replay nhưng tạo overhead. State lớn hoặc storage chậm có thể làm checkpoint kéo dài, thất bại hoặc khiến điểm phục hồi gần nhất ngày càng cũ.

Nếu tốc độ input ổn định 20.000 event/giây và checkpoint thành công gần nhất đã cách 120 giây, khoảng input cần xét để replay có thể khoảng 2,4 triệu event, chưa tính các chi tiết in-flight và protocol engine.

Không lấy riêng “checkpoint interval=30 giây” rồi khẳng định luôn chỉ replay tối đa 30 giây dữ liệu. Cần biết checkpoint gần nhất thực sự đã hoàn tất lúc nào.

## 13. Thay đổi parallelism, khóa và schema state

Stateless transform thuần túy thường dễ phân phối lại hơn vì không có lịch sử nghiệp vụ nội bộ phải chuyển. Tuy nhiên, vẫn cần quản lý input progress, kết quả sink và tác vụ đang chạy.

Stateful operator khi rescale cần:

1. Xác định phần state thuộc khóa/partition nào.
2. Giữ được điểm nguồn và state nhất quán.
3. Phân phối state tới worker mới.
4. Khôi phục timer/watermark hoặc metadata liên quan.
5. Tiếp tục mà không bỏ hoặc cộng lặp ngoài hợp đồng.

Không chỉ copy một file state bất kỳ tới worker mới rồi đổi số task.

### Đổi key là đổi cách tổ chức lịch sử

Chuyển từ `device_id` sang `(site_id, device_id)` có thể làm state cũ không còn đủ thông tin để phân chia. Cần biết site của dữ liệu lịch sử và cách chuyển nhóm, hoặc dựng generation mới từ raw data.

Thay key có thể đúng với schema input nhưng không tương thích với checkpoint state hiện có. Cần đánh giá riêng.

### Schema input và schema state khác nhau

Thêm một cột không dùng tới input có thể không đổi sum/count state. Ngược lại, đổi accumulator từ `count` sang `sum/count`, đổi kiểu key hoặc thay logic session có thể đòi migration state dù input vẫn có cùng cột.

Không xóa checkpoint để ép job khởi động lại mà chưa xác định state nền, điểm bắt đầu nguồn và output sẽ được xử lý thế nào. Hành động đó có thể tạo thiếu hoặc trùng dữ liệu.

Giữ phiên bản logic, cấu trúc state, cấu hình window/TTL và metadata triển khai. Khả năng khôi phục phụ thuộc quy tắc engine/API và serializer cụ thể; không coi mọi thay đổi code đều có thể resume từ checkpoint cũ.

### Dựng lại độc lập

Khi cần thay logic không tương thích, một cách là dựng state/output mới từ input có thể replay, đối chiếu rồi chuyển publication. Hai thế hệ không nên cùng ghi đè một output mà không có kế hoạch ownership.

Nếu raw data không còn đủ lịch sử, không hứa khôi phục một chỉ số “từ trước tới nay” chính xác chỉ bằng cách tạo state rỗng ở thời điểm hiện tại.

## 14. Những cách phân loại hoặc triển khai dễ sai

| Nhận định/cách làm | Vấn đề | Cách nhìn đúng hơn |
|---|---|---|
| “Có biến Python nên stateful” | Biến tạm không nhất thiết mang lịch sử giữa event | Xét phụ thuộc của kết quả vào dữ liệu đã qua |
| “Map là luôn stateless” | UDF có thể đọc/ghi state hoặc gọi nguồn ngoài thay đổi | Xét logic thực tế và ranh giới operator |
| “Dedup không có aggregate nên stateless” | Phải nhớ identity đã thấy | Xác định state và cửa sổ bảo đảm chống lặp |
| “Đã có window nên RAM hữu hạn” | Cleanup có thể chưa có hoặc watermark bị đứng | Theo dõi state và điều kiện thu hồi |
| “Thêm TTL chỉ là tối ưu hiệu năng” | Xóa state có thể đổi ý nghĩa kết quả | Gắn TTL với hợp đồng dữ liệu |
| “Checkpoint có rồi nên global dict được bảo vệ” | State tự giữ có thể ngoài cơ chế engine | Dùng managed state hoặc tự thiết kế giao thức phù hợp |
| “Tăng worker chia được mọi key nóng” | Một key logic vẫn có điểm điều phối/state | Phân tích khả năng chia và hợp nhất đúng |
| “Trung bình các trung bình là đủ” | Sai khi số lượng từng nhóm khác nhau | Kết hợp sum/count hoặc trọng số |
| “Replay chỉ cần offset” | Stateful cần state và timer phù hợp với offset | Khôi phục một điểm nhất quán |
| “State ở database ngoài thì operator không cần quan tâm” | Phụ thuộc lịch sử vẫn tồn tại trong hệ thống | Định nghĩa transaction, version và phục hồi của state ngoài |

Có state không phải dấu hiệu thiết kế xấu. Những câu hỏi về tổng hợp, tương quan hoặc lịch sử vốn cần state. Mục tiêu là giữ đúng lượng thông tin cần thiết, với vòng đời và khả năng phục hồi rõ.

Cũng không nên thêm state để giải một yêu cầu vốn chỉ cần từng event. Giữ nguyên toàn bộ input chỉ để gắn một cờ cố định làm tăng chi phí mà không tạo giá trị cho phép tính đó.

## 15. Quan sát và kiểm thử stateful pipeline

Theo dõi riêng từng loại state thay vì chỉ tổng RAM của tiến trình:

- Số key/entry và tốc độ tăng.
- Số window/session đang mở.
- Số event ID trong dedup và số bản sao/xung đột.
- Kích thước state logic, memory/disk và I/O backend.
- Watermark, số late event và số state được thu hồi.
- Timer đang chờ và độ trễ kích hoạt.
- Thời lượng/thất bại checkpoint, tuổi checkpoint thành công gần nhất.
- Thời gian khôi phục/rescale và input phải replay.
- Backlog, key nóng và phân bố tải giữa worker.

Một watermark không tiến có thể giải thích state tăng, nhưng cần tìm nguyên nhân nguồn/partition/idleness theo engine. Không giảm TTL tùy tiện trước khi biết việc cleanup đó sẽ bỏ thông tin gì.

### Bộ thử có ý nghĩa

| Thử nghiệm | Kỳ vọng |
|---|---|
| Fixture chuẩn | Ba nhóm cửa sổ đúng như phần 3 |
| Đảo thứ tự nhận trong phạm vi vẫn chấp nhận | Window theo event time và kết quả cuối không đổi |
| e3 phát lại giống hệt | Không tăng sum/count trong pipeline có dedup |
| Cùng e3 nhưng nhiệt độ khác | Báo xung đột |
| Event đúng 10:05 | Thuộc [10:05,10:10) |
| Event mới tới sau khi cửa sổ đã đóng | Đi đúng nhánh late data của hợp đồng |
| Dừng sau checkpoint rồi replay | State/kết quả tương đương một lần chạy chuẩn |
| Khôi phục state và progress lệch mốc | Phải phát hiện hoặc không công nhận kết quả đúng |
| Đổi số worker | State vẫn gắn đúng khóa, không mất/trộn nhóm |
| Một key sinh phần lớn event | Quan sát bottleneck và tác động lên lag/checkpoint |
| Watermark đứng lại | State không được mặc định đã dọn theo đồng hồ thực |
| TTL hết rồi replay event cũ | Hành vi phù hợp cửa sổ bảo đảm đã khai báo |

“Đảo thứ tự không đổi kết quả” chỉ đúng với phép tổng hợp không phụ thuộc thứ tự và cùng chính sách accepted input. Nếu đảo làm event bị coi là quá muộn, hoặc bài toán là phát hiện chuỗi, kết quả có thể thay đổi theo hợp đồng.

### Đối chiếu state và output

Với fixture có dedup, năm event ID duy nhất đóng góp vào ba nhóm; tổng count của các nhóm là 5. Tổng nhiệt độ là `20+30+24+22+26=122`.

Những kiểm tra tổng này hữu ích nhưng chưa đủ. So từng `device_id`, cửa sổ, sum và count để phát hiện gán nhầm thiết bị hoặc sai biên thời gian.

Nếu output phát nhiều phiên bản, kiểm tra trạng thái mới nhất hoặc áp dụng changelog đúng trước khi so. Không cộng mọi phiên bản update thành một tập kết quả cuối.

### Lưu dấu vết để phục hồi

Liên kết lần chạy với source range, checkpoint/generation, logic version, window/TTL policy và commit output. Giữ raw data hoặc đường replay đủ để sửa/backfill các khoảng bị lỗi.

Trong vận hành DataOps, thông tin này cho phép phân biệt lỗi input, cleanup quá sớm, khôi phục state sai và lỗi publication ở đích. Một dashboard chỉ báo “job running” không cho biết state còn đúng hay không.

## 16. Bài tập thực hành

### Bài 1 — Phân loại theo phụ thuộc dữ liệu

Phân loại các phép sau và giải thích state cần thiết nếu có:

1. Gắn cờ `temperature_c >= 25`.
2. Đếm mọi event theo thiết bị từ lúc bắt đầu dataset.
3. Bỏ event ID đã từng thấy trong một giờ.
4. Tra cứu tên thiết bị trong một bảng tham chiếu bất biến.
5. Ghép hai stream request/response có giới hạn 10 phút.
6. Một UDF dùng global dictionary để nhớ nhiệt độ trước.

Nêu ranh giới giữa state logic và state được engine quản lý.

### Bài 2 — Tính state trên fixture

Dùng sáu quan sát ở phần 3. Tính sum/count/average của từng nhóm sau dedup, rồi tính lại nếu bỏ dedup.

Giải thích vì sao e5 không thuộc cửa sổ 10:05 chỉ vì được nhận sau e4, và vì sao không thể dùng riêng average của các chunk để hợp nhất đúng nếu thiếu trọng số.

### Bài 3 — Dọn state và event muộn

Sau khi xử lý fixture chuẩn, mô hình Python advance watermark tới 10:05. Sau đó nhận event mới e6 của A, event time 10:02, nhiệt độ 28.

Nêu window state nào đã được xóa, state nào còn, e6 đi nhánh nào và vì sao dedup state vẫn có thể tăng dài hạn trong mã minh họa. Thiết kế một chính sách xử lý e6 khác mà vẫn nói rõ tác động output.

### Bài 4 — Checkpoint lệch mốc

Sau ba quan sát đầu, checkpoint đúng có A sum44/count2, B sum30/count1, seen e1/e2/e3 và tiến độ đã qua ba quan sát.

Một lần phục hồi chỉ giữ input progress nhưng xóa state. Lần khác khôi phục aggregate cũ nhưng seen mới hơn. Phân tích lỗi có thể xảy ra và những phần cần được khôi phục nhất quán.

### Bài 5 — Ước lượng state

Có 100.000 khóa, mỗi khóa giữ ba window entry, mỗi entry logic 64 byte. Dedup nhận 20.000 ID mới mỗi giây, giữ một giờ, mỗi ID logic 48 byte.

Tính hai dung lượng logic. Vì sao chưa thể dùng chúng làm số RAM cần cấp, và điều gì xảy ra với giả định ba window nếu watermark không tiến?

### Bài 6 — Thay key và tăng worker

Một pipeline tổng hợp theo device_id muốn chuyển sang `(site_id, device_id)` và tăng số worker. State cũ không có site_id, dữ liệu raw chỉ còn một phần.

Hãy nêu vấn đề migration, thông tin cần tìm và giới hạn của việc dựng lại chính xác. Vì sao chỉ đổi cấu hình partition rồi dùng checkpoint cũ có thể sai?

## 17. Gợi ý tự đối chiếu

### Bài 1

1 là stateless theo từng event với ngưỡng cố định. 2 cần tổng theo khóa và không có giới hạn lịch sử tự nhiên. 3 cần danh tính event cùng chính sách thời gian/cleanup. 4 không cần lịch sử event stream cho phép tra cứu, nhưng có phụ thuộc vào version và tài nguyên bảng tham chiếu.

5 cần giữ dữ liệu chưa ghép, ranh giới thời gian và thông tin/timer cần thiết. 6 có phụ thuộc lịch sử nên stateful về logic, nhưng global dictionary chưa mặc nhiên được checkpoint hoặc chuyển cùng partition.

Phân loại theo chức năng không chứng minh state được quản lý an toàn.

### Bài 2

Sau dedup:

- A [10:00,10:05): sum70, count3, average70/3.
- B [10:00,10:05): sum30, count1, average30.
- A [10:05,10:10): sum22, count1, average22.

Không dedup, A ở cửa sổ đầu có sum94/count4, average23,5. Hai nhóm còn lại không đổi.

e5 có event time 10:03 nên thuộc cửa sổ đầu. Trung bình các phần cần được kết hợp theo count, chẳng hạn `(sum1+sum2)/(count1+count2)`, không lấy trung bình hai average khi count khác nhau.

### Bài 3

Hai window của A/B tại [10:00,10:05) được finalized và xóa khỏi `windows`. Window A [10:05,10:10) còn. e6 trả `LATE_FOR_CLOSED_WINDOW` theo chính sách minh họa.

`seen` vẫn giữ năm ID vì không có cleanup; mã chưa giải quyết giới hạn dedup dài hạn. Có thể chuyển e6 sang kênh late và backfill, hoặc cho phép sửa kết quả cũ với upsert/version. Nếu chọn sửa, nhóm A cửa sổ đầu sẽ có sum98/count4, average24,5; cần công bố như phiên bản sửa, không append rồi cộng lặp mọi phiên bản.

Đó là chính sách khác với baseline của mã, phải được khai báo và kiểm thử riêng.

### Bài 4

Progress đã đi qua ba quan sát nhưng state rỗng làm phần đóng góp e1/e2/e3 không được tái tạo khi chỉ tiếp tục từ quan sát thứ tư. B có thể biến mất khỏi kết quả.

Aggregate cũ và seen mới hơn có thể khiến replay bị đánh dấu bản sao trong khi tác dụng chưa có ở aggregate. Cần khôi phục input progress, mọi state liên quan, timer/watermark và metadata tương thích tại một điểm nhất quán, rồi replay phần sau điểm đó.

Sink cũng cần cơ chế commit/retry phù hợp; state nội bộ đúng chưa đủ chứng minh output không lặp.

### Bài 5

Window aggregation có 19.200.000 byte logic, khoảng 18,31 MiB. Dedup có 72 triệu ID, tổng 3.456.000.000 byte logic, khoảng 3,22 GiB.

Cần thêm overhead key/index/object/backend, timer, cache, checkpoint và khả năng khôi phục. Nếu watermark không tiến, số window giữ có thể tăng quá ba, làm giả định ban đầu không còn đúng.

Dedup có thể là phần state chiếm ưu thế dù aggregation theo thiết bị khá nhỏ.

### Bài 6

Thay key cần biết site của lịch sử và cách phân chia/hợp nhất state cũ. Tăng worker cần protocol phân phối lại state cùng tiến độ nguồn; không chỉ đổi số task.

Nếu state và raw còn lại không đủ để gắn site hoặc tái dựng mọi đóng góp, không thể hứa kết quả toàn lịch sử chính xác chỉ bằng một restart. Cần tìm nguồn đối chứng/lịch sử, định nghĩa phạm vi mới có căn cứ hoặc thực hiện migration được chứng minh.

Schema input mới, schema state và logic partition đều phải được xem xét. Checkpoint cũ không tự chứa thông tin chưa từng được lưu.
