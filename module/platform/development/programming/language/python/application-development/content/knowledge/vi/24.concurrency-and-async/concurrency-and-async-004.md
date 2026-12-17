# Đồng bộ tài nguyên dùng chung và tránh race condition

> **Trọng tâm bài học:** Xác định bất biến của trạng thái dùng chung và bảo vệ trọn thao tác logic khi thread, coroutine hoặc process phối hợp. **Nguyên tắc cốt lõi:** Mọi đường đọc–ghi liên quan phải tuân theo cùng giao thức đồng bộ, đúng phạm vi sở hữu dữ liệu; khóa được nhả không có nghĩa trạng thái tự được hoàn tác.

## Mục tiêu học tập

- Phân biệt phạm vi chia sẻ trạng thái giữa thread, coroutine và process để chọn đúng cơ chế đồng bộ.
- Phát biểu bất biến của bộ đếm tiến độ và xác định vùng tới hạn bao trọn bước kiểm tra rồi cập nhật.
- Thiết kế API cập nhật và ảnh chụp dùng cùng một khóa, không làm lộ trạng thái có thể sửa từ bên ngoài.
- Giải thích vai trò của khóa, điều kiện chờ và hàng đợi trong vòng đời công việc hữu hạn.
- Kiểm chứng kết quả cuối, trường hợp hết công việc và đường ngoại lệ hoặc hủy tác vụ bằng các điều kiện nghiệm thu cụ thể.

Ứng dụng Python thường có nhiều luồng hoặc tác vụ cùng cập nhật tiến độ, bộ đếm hay trạng thái công việc. Mỗi phần cập nhật có thể trông đúng khi đọc riêng lẻ nhưng kết quả tổng thể vẫn sai nếu chúng xen kẽ không đúng cách. Đồng bộ hóa giúp xác định ai được đọc hoặc sửa trạng thái, vào lúc nào, và điều kiện nào phải luôn đúng.

Bài học này tập trung vào các ví dụ cục bộ, hữu hạn với bộ đếm và trạng thái trong bộ nhớ. Không cần mạng, cơ sở dữ liệu hay dịch vụ đang chạy. Các ví dụ mã độc lập với nhau, dùng thư viện chuẩn Python và cú pháp Python 3.10 trở lên.

## 1. Bắt đầu từ bất biến của dữ liệu

### Tài nguyên dùng chung là gì?

Một đối tượng là trạng thái dùng chung khi nhiều đơn vị thực thi có thể tiếp cận cùng trạng thái có thể thay đổi đó. Ví dụ:

- Hai thread cùng tăng một bộ đếm tiến độ.
- Hai coroutine cùng đọc rồi cập nhật số tác vụ đã hoàn tất.
- Hai process cùng sửa một giá trị được đặt trong vùng nhớ chia sẻ.

Hai biến có cùng tên trong hai process chưa chắc là dữ liệu dùng chung. Ngược lại, hai tên khác nhau trong cùng process có thể cùng trỏ đến một đối tượng. Điều cần theo dõi là **đối tượng và nơi dữ liệu thực sự được lưu**, không chỉ tên biến.

Trước khi chọn công cụ đồng bộ, hãy phát biểu bất biến: điều kiện phải đúng tại mỗi thời điểm trạng thái được công bố cho phần còn lại của ứng dụng.

Ví dụ với tổng cộng 20 đơn vị công việc:

```text
pending >= 0
completed >= 0
pending + completed == 20
```

Chuyển một đơn vị từ `pending` sang `completed` phải là một thao tác logic duy nhất. Nếu người đọc quan sát được trạng thái sau khi giảm `pending` nhưng trước khi tăng `completed`, họ sẽ thấy tổng không còn bằng 20.

### Race condition và cập nhật bị mất

Race condition xảy ra khi tính đúng đắn phụ thuộc vào thứ tự xen kẽ giữa các đơn vị thực thi mà chương trình chưa kiểm soát. Không phải mọi race condition đều là hai thao tác ghi đè trực tiếp lên cùng một ô nhớ; mẫu “kiểm tra rồi hành động” cũng có thể sai.

Xét ý định tăng bộ đếm từ 0 lên 2 qua hai lần cập nhật. Về mặt logic, một lần tăng gồm đọc, tính giá trị mới và ghi lại. Một thứ tự xen kẽ không được bảo vệ có thể là:

| Bước | Đơn vị A | Đơn vị B | Giá trị chung |
|---|---|---|---:|
| 1 | Đọc 0 | | 0 |
| 2 | | Đọc 0 | 0 |
| 3 | Tính 1 rồi ghi 1 | | 1 |
| 4 | | Tính 1 rồi ghi 1 | 1 |

Cả A lẫn B đều hoàn thành nhưng một lần tăng bị mất. Đây là mô hình giải thích, không phải cam kết rằng mọi bản Python đều lập lịch một biểu thức cụ thể đúng theo bốn bước này.

**Không lấy GIL hoặc việc chạy thử nhiều lần đều đúng làm hợp đồng đồng bộ.** GIL không bảo vệ một bất biến nhiều thao tác của ứng dụng. Chi tiết thực thi còn phụ thuộc trình thông dịch, phiên bản, bản dựng và mã mở rộng. Hãy dùng cơ chế đồng bộ có chủ đích thay vì dựa vào giả định rằng một dòng Python luôn nguyên tử.

### Tính nguyên tử cần đúng ở cấp nghiệp vụ

Nếu quy tắc là “chỉ tăng `completed` khi `pending` còn dương”, khóa phải bao quanh cả kiểm tra lẫn cập nhật. Khóa riêng phép gán sau khi đã kiểm tra bên ngoài không đủ.

Một quyết định thiết kế tốt thường mô tả được bằng câu:

> Mọi lần đọc hoặc sửa cặp bộ đếm tiến độ đều đi qua cùng một đối tượng quản lý và cùng một khóa.

Ranh giới này giúp người bảo trì biết đoạn nào được phép nhìn thấy dữ liệu trung gian.

## 2. Chọn công cụ đúng với mô hình thực thi

| Mô hình | Dữ liệu thường được chia sẻ thế nào? | Công cụ thích hợp |
|---|---|---|
| Thread trong một process | Cùng truy cập các đối tượng Python | `threading.Lock`, `RLock`, `Condition`, `Event`, `Semaphore`, `queue.Queue` |
| Coroutine trên một event loop | Cùng truy cập đối tượng, nhường quyền tại các điểm có thể tạm dừng | `asyncio.Lock`, `Condition`, `Event`, `Semaphore`, `asyncio.Queue` |
| Nhiều process | Không tự động chia sẻ đối tượng Python thông thường | Truyền thông điệp bằng công cụ của `multiprocessing`, hoặc vùng nhớ chia sẻ có khóa liên tiến trình |
| Nhiều bản sao ứng dụng | Mỗi process hoặc máy có trạng thái và khóa riêng | Đưa bất biến về nơi lưu trữ chung có cơ chế cập nhật nguyên tử hoặc giao dịch phù hợp |

Ba giới hạn cần nhớ:

1. `asyncio.Lock` không phải khóa an toàn giữa các thread hay process.
2. `threading.Lock` không biến một biến toàn cục thành trạng thái dùng chung giữa các worker process.
3. Một hàng đợi an toàn khi `put()` và `get()` không tự bảo vệ mọi đối tượng mà các bên còn tiếp tục cùng sửa sau khi đưa vào hàng đợi.

Với ứng dụng được chạy bằng nhiều worker WSGI hoặc ASGI, một bộ đếm ở cấp module chỉ là bộ đếm của từng process. Khóa trong process không thể làm nó thành bộ đếm tổng của toàn bộ ứng dụng. Đây là vấn đề phạm vi sở hữu dữ liệu, không phải thiếu thêm một lệnh `with`.


### Sơ đồ quyết định đồng bộ

```mermaid
flowchart TD
    A["Xác định bất biến và các đường đọc–ghi"] --> B["Xác định nơi trạng thái thực sự được lưu"]
    B --> C{"Những bên nào cùng truy cập?"}
    C -->|Thread cùng process| D["Dùng chung một threading.Lock cho nhóm trạng thái"]
    C -->|Coroutine cùng event loop| E["Xác định điểm await và dùng asyncio.Lock khi cần"]
    C -->|Nhiều process| F["Chọn truyền thông điệp hoặc trạng thái chia sẻ có khóa"]
    D --> G["Bao trọn kiểm tra và cập nhật; lấy ảnh chụp nhất quán"]
    E --> G
    F --> G
    G --> H["Thiết kế chờ điều kiện và kết thúc hữu hạn"]
    H --> I["Đối chiếu bất biến, kết quả cuối và trường hợp biên"]
```

Sơ đồ bắt đầu từ dữ liệu, không bắt đầu từ loại khóa. Nếu chuyển sang một bên duy nhất sở hữu trạng thái, hãy quy định thông điệp đầu vào và thời điểm công bố kết quả thay cho việc để mọi bên cùng ghi.

## 3. Dùng `threading.Lock` để bảo vệ bộ đếm

Ví dụ sau có bốn thread, mỗi thread tăng 1.000 lần. Mỗi lần tăng và mỗi lần lấy ảnh chụp trạng thái đều đi qua cùng khóa.

```python
from threading import Lock, Thread


class Counter:
    def __init__(self) -> None:
        self._value = 0
        self._lock = Lock()

    def increment(self) -> None:
        with self._lock:
            self._value += 1

    def snapshot(self) -> int:
        with self._lock:
            return self._value


def add_steps(counter: Counter, steps: int) -> None:
    for _ in range(steps):
        counter.increment()


def main() -> None:
    counter = Counter()
    workers = [
        Thread(target=add_steps, args=(counter, 1_000))
        for _ in range(4)
    ]

    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()

    result = counter.snapshot()
    assert result == 4_000
    print(result)


if __name__ == "__main__":
    main()
```

### Vì sao cách này giữ đúng kết quả?

- `Counter` sở hữu một khóa duy nhất cho `_value`, không tạo khóa mới trong mỗi lần gọi.
- Vùng tới hạn là đoạn đọc và cập nhật `_value` nằm trong `with`.
- Tại một thời điểm, chỉ thread giữ khóa được vào vùng này.
- `with` giải phóng khóa khi rời khối, kể cả khi có ngoại lệ.
- `join()` đợi các thread kết thúc; nó không thay thế khóa bảo vệ những cập nhật diễn ra trước đó.

Khóa chỉ có hiệu lực khi tất cả đường truy cập liên quan cùng tuân thủ. Việc một hàm dùng khóa không bảo vệ được một hàm khác ghi thẳng vào `counter._value` mà bỏ qua khóa đó. Dấu gạch dưới là quy ước đóng gói, không phải hàng rào thực thi.

Ảnh chụp trả về là một số nguyên, vì vậy người gọi không sửa ngược được trạng thái nội bộ qua giá trị đó. Nếu trạng thái là danh sách hoặc từ điển, cần cân nhắc trả bản sao phù hợp. Bản sao nông không tách các đối tượng có thể thay đổi nằm sâu bên trong.

## 4. Sản phẩm mẫu: tiến độ hữu hạn với kiểm tra và cập nhật nguyên tử

**Kịch bản đầu-cuối:** Có 8 đơn vị công việc cục bộ và 2 thread; mỗi thread thử hoàn tất tối đa 5 đơn vị. Mỗi lần nhận được một đơn vị chỉ đổi trạng thái bộ đếm, không gọi mạng hay dịch vụ. Đầu ra cần là ảnh chụp cuối `(0, 8)` và tổng 8 lần thành công, dù phân bố giữa hai thread không cố định.

Bộ đếm đơn thường không đủ mô tả trạng thái ứng dụng. Đối tượng sau quản lý đồng thời số đơn vị chờ và số đơn vị đã hoàn tất. Đoạn mã đầy đủ gồm đối tượng trạng thái, worker, phần chờ kết thúc và kiểm tra đầu ra:

```python
from threading import Lock, Thread


class Progress:
    def __init__(self, total: int) -> None:
        if total < 0:
            raise ValueError("total phải không âm")
        self._pending = total
        self._completed = 0
        self._lock = Lock()

    def complete_one(self) -> bool:
        with self._lock:
            if self._pending == 0:
                return False
            self._pending -= 1
            self._completed += 1
            return True

    def snapshot(self) -> tuple[int, int]:
        with self._lock:
            return self._pending, self._completed


def main() -> None:
    total = 8
    progress = Progress(total)
    successes = [0, 0]

    def worker(index: int) -> None:
        local_successes = 0
        for _ in range(5):
            if progress.complete_one():
                local_successes += 1
        successes[index] = local_successes

    workers = [Thread(target=worker, args=(index,)) for index in range(2)]
    for thread in workers:
        thread.start()
    for thread in workers:
        thread.join()

    pending, completed = progress.snapshot()
    assert (pending, completed) == (0, total)
    assert sum(successes) == total
    print(f"pending={pending}, completed={completed}, successes={sum(successes)}")


if __name__ == "__main__":
    main()
```

Đầu ra mong đợi của kịch bản này:

```text
pending=0, completed=8, successes=8
```

**Phân tích thiết kế:**

1. Một khóa bảo vệ cả hai trường và phép kiểm tra còn việc, nên mỗi lần chuyển giữ nguyên tổng `pending + completed`.
2. Worker đếm thành công bằng biến cục bộ; mỗi worker chỉ ghi một ô kết quả riêng. Luồng chính chỉ đọc các ô sau khi đã `join()`, tránh thêm một bộ đếm tổng bị nhiều bên cùng sửa.
3. `snapshot()` dùng chính khóa của cập nhật và trả tuple số nguyên, nên bên gọi nhận một cặp nhất quán, không có quyền sửa ngược trạng thái nội bộ.
4. Số lần thử cố định và mọi thread được chờ kết thúc trước khi công bố kết quả; không suy đoán hoàn tất bằng thời gian ngủ.

**Nhánh biên:** Lần thử sau khi hết 8 đơn vị trả về `False` và giữ nguyên trạng thái. Với `Progress(0)`, ảnh chụp là `(0, 0)` và mọi lần hoàn tất đều trả `False`; với tổng âm, hàm khởi tạo báo `ValueError` trước khi cho worker dùng đối tượng. Nếu thay tổng trong chương trình chính, phải điều chỉnh số lần thử để đủ bao phủ công việc và thay điều kiện đầu ra tương ứng.

Ở đây, khóa bảo vệ **cặp trạng thái**, không chỉ bảo vệ từng số một. `complete_one()` trả về `False` khi không còn đơn vị nào để chuyển. Không cần kiểm tra `pending` ở bên ngoài rồi mới gọi cập nhật.

Giả sử hai thread cùng gọi khi chỉ còn một đơn vị:

1. Thread thứ nhất giữ khóa, thấy `pending == 1`, thực hiện cả hai cập nhật rồi nhả khóa.
2. Thread thứ hai vào sau, thấy `pending == 0` và không sửa gì.
3. Mọi ảnh chụp hợp lệ vẫn có `pending + completed == total`.

Nếu chỉ viết hai phương thức `decrement_pending()` và `increment_completed()` rồi khóa từng phương thức, một lần gọi `snapshot()` có thể chen vào giữa hai lời gọi. Mỗi phương thức đúng riêng lẻ nhưng giao dịch logic vẫn bị tách đôi.

**Khóa được giải phóng không đồng nghĩa dữ liệu được khôi phục.** Nếu một phép cập nhật nhiều bước có thể phát sinh ngoại lệ sau khi đã sửa một phần trạng thái, cần tính trước kết quả mới, kiểm tra điều kiện rồi mới công bố thay đổi, hoặc thiết kế khôi phục. Ví dụ trên dùng các phép cập nhật số nguyên đơn giản để làm rõ ranh giới đồng bộ, không cung cấp cơ chế giao dịch tổng quát.

## 5. Giảm thời gian giữ khóa và tránh deadlock

### Giữ vùng tới hạn nhỏ nhưng trọn vẹn

Mục tiêu không phải khóa càng nhiều càng tốt. Hãy giữ khóa đủ lâu để bảo vệ bất biến, nhưng tránh giữ khóa trong những công việc không liên quan như định dạng báo cáo, chờ tài nguyên khác hoặc gọi callback không kiểm soát được.

Một mẫu thường dùng là:

```text
giữ khóa
    kiểm tra và cập nhật trạng thái chung
    lấy ảnh chụp cần thiết
nhả khóa
xử lý tiếp trên ảnh chụp độc lập
```

Tuy nhiên, không được chuyển bước tính toán ra ngoài khóa nếu kết quả phụ thuộc vào một trạng thái có thể thay đổi rồi ghi lại mà không kiểm tra lại. “Thu nhỏ vùng khóa” không có nghĩa là tách phần đọc khỏi phần ghi của cùng một cập nhật.

Với bộ đếm có nhiều lần tăng độc lập, có thể để mỗi worker đếm cục bộ rồi cộng một lần khi kết thúc. Cách này giảm tranh chấp, nhưng ảnh chụp giữa chừng sẽ chưa chứa phần chưa được cộng của từng worker. Chỉ dùng nếu yêu cầu về tiến độ chấp nhận độ trễ đó.

### Deadlock là chờ nhau không có đường tiến triển

Một mẫu deadlock điển hình: luồng thứ nhất giữ khóa A và chờ B, trong khi luồng thứ hai giữ B và chờ A. Không cần chạy ví dụ bị treo để nhận diện mẫu này.

Cách phòng tránh:

- Ưu tiên một khóa cho nhóm trạng thái có chung bất biến nếu quy mô cho phép.
- Khi buộc phải có nhiều khóa, quy định một thứ tự lấy khóa thống nhất và áp dụng ở mọi đường gọi.
- Không `join()` một worker khi đang giữ khóa mà worker cần để kết thúc.
- Không chờ hàng đợi có chỗ trống trong khi giữ khóa mà bên nhận cần để rút phần tử.
- Không gọi callback tùy ý trong vùng khóa; callback có thể lấy thêm khóa hoặc gọi ngược vào đối tượng.

Timeout có thể giúp phát hiện không tiến triển và trả quyền điều khiển cho chương trình, nhưng không tự sửa thứ tự khóa sai hay khôi phục trạng thái đã cập nhật một phần.

### Khi nào cần `RLock`?

`threading.Lock` không có tính tái nhập. Nếu cùng một thread giữ khóa rồi đi qua một lời gọi lồng nhau cố lấy lại chính khóa đó, nó không thể đi tiếp như mong muốn.

`threading.RLock` cho phép thread đang sở hữu lấy lại khóa; số lần giải phóng phải tương ứng với số lần lấy. Công cụ này phù hợp khi cấu trúc lời gọi thực sự cần tái nhập. Nó không giải quyết chu trình giữa hai khóa khác nhau và không nên dùng để che giấu ranh giới trách nhiệm khó hiểu. Một lựa chọn khác là tách rõ phương thức công khai có khóa và hàm nội bộ chỉ được gọi khi đã giữ khóa.

## 6. Chờ điều kiện bằng `Condition`, không đoán bằng `sleep`

Khóa trả lời câu hỏi “ai được truy cập trạng thái lúc này?”. `Condition` bổ sung câu hỏi “khi nào trạng thái đã thỏa điều kiện để tiếp tục?”.

Ví dụ dưới đây là một thành phần trạng thái độc lập. Một bên gọi `complete_one()`, một bên khác có thể gọi `wait_until_done()` với thời gian chờ hữu hạn.

```python
from threading import Condition


class CompletionState:
    def __init__(self, total: int) -> None:
        if total < 0:
            raise ValueError("total phải không âm")
        self._total = total
        self._completed = 0
        self._condition = Condition()

    def complete_one(self) -> bool:
        with self._condition:
            if self._completed == self._total:
                return False
            self._completed += 1
            self._condition.notify_all()
            return True

    def wait_until_done(self, timeout: float) -> bool:
        with self._condition:
            return self._condition.wait_for(
                lambda: self._completed == self._total,
                timeout=timeout,
            )
```

Điểm quan trọng:

- Trạng thái dùng trong điều kiện và các cập nhật của nó cùng được bảo vệ bởi khóa của `Condition`.
- `wait_for()` kiểm tra biểu thức điều kiện; khi cần chờ, nó nhả khóa và lấy lại khóa trước khi tiếp tục kiểm tra.
- Thông báo không phải bằng chứng rằng điều kiện hiện đã đúng. Một bên khác có thể thay đổi trạng thái trước khi bên chờ lấy lại được khóa.
- `notify_all()` không nhả khóa ngay; bên chờ chỉ tiếp tục được sau khi khóa khả dụng.
- Kết quả `False` khi hết thời gian nghĩa là chưa quan sát được điều kiện đúng trong thời gian cho phép, không khẳng định rằng có race condition.

Không thay cơ chế này bằng “ngủ 0,1 giây rồi chắc là worker đã xong”. Thời gian chạy thay đổi theo máy và lịch thực thi. Với một công việc hữu hạn, `join()` hoặc primitive chờ đúng điều kiện mới thể hiện được ý định.

Một số công cụ khác có vai trò khác nhau:

| Công cụ | Vai trò | Không thay thế được điều gì? |
|---|---|---|
| `Event` | Phát tín hiệu trạng thái bật/tắt như “đã sẵn sàng” | Không đếm số lần có tín hiệu; không tự bảo vệ dữ liệu đi kèm |
| `Semaphore` | Giới hạn số bên cùng vào một vùng sử dụng | Nếu giới hạn lớn hơn 1, không tạo độc quyền cho một cập nhật bộ đếm |
| `BoundedSemaphore` | Như semaphore nhưng phát hiện giải phóng vượt mức khởi tạo | Không xác minh bất biến nghiệp vụ của dữ liệu |
| `Condition` | Chờ một biểu thức điều kiện trên trạng thái chung | Không bỏ được việc kiểm tra lại điều kiện khi được đánh thức |

## 7. Giảm chia sẻ trạng thái bằng hàng đợi

Đôi khi giải pháp dễ hiểu nhất là không để nhiều worker cùng sửa dữ liệu phức tạp. Có thể gửi thông điệp về một bên sở hữu trạng thái, hoặc dùng hàng đợi để phân phối các đơn vị công việc độc lập.

Ví dụ hữu hạn sau có hai thread nhận tổng cộng tám dấu công việc. Mỗi dấu chỉ làm tăng bộ đếm đã xử lý. Hàng đợi giới hạn kích thước để minh họa rằng bên gửi phải chờ khi chưa có chỗ.

```python
from queue import Queue
from threading import Lock, Thread


def main() -> None:
    work: Queue[int | None] = Queue(maxsize=4)
    processed = 0
    processed_lock = Lock()

    def worker() -> None:
        nonlocal processed
        while True:
            item = work.get()
            try:
                if item is None:
                    return
                with processed_lock:
                    processed += 1
            finally:
                work.task_done()

    workers = [Thread(target=worker) for _ in range(2)]
    for thread in workers:
        thread.start()

    for item in range(8):
        work.put(item)
    for _ in workers:
        work.put(None)

    work.join()
    for thread in workers:
        thread.join()

    assert processed == 8
    print(processed)


if __name__ == "__main__":
    main()
```

`None` là tín hiệu dừng, không phải một trong tám dấu công việc. Có một tín hiệu cho mỗi worker. Mỗi lần `get()` thành công được ghép với đúng một `task_done()`, kể cả khi phần tử đó là tín hiệu dừng.

Hai loại `join()` có ý nghĩa khác nhau:

- `work.join()` chờ bộ đếm công việc chưa được xác nhận của hàng đợi về 0.
- `thread.join()` chờ thread kết thúc.

`task_done()` chỉ xác nhận đã xử lý xong trách nhiệm đối với phần tử theo giao thức của chương trình; nó không tự chứng nhận thành công nghiệp vụ. Nếu thay phần tăng bộ đếm bằng xử lý có thể thất bại, cần quy định cách ghi nhận lỗi, tiếp tục lấy phần tử hoặc dừng có phối hợp. Một worker chết mà để lại phần tử chưa được nhận có thể khiến `join()` chờ mãi.

Không dùng `empty()` hoặc `qsize()` để quyết định chắc chắn lần lấy tiếp theo sẽ không chặn. Kết quả quan sát có thể không còn đúng khi thread khác vừa thao tác. Dùng chính giao thức `get()`, timeout hoặc tín hiệu kết thúc thích hợp.

Trong ví dụ này, hàng đợi bảo vệ việc phân phối phần tử; khóa riêng vẫn bảo vệ `processed`. Một thiết kế khác là gửi kết quả về một thread tổng hợp duy nhất. Khi chỉ thread tổng hợp được sửa tổng, số đường ghi cần đồng bộ giảm đi rõ rệt.

## 8. Đồng bộ trong `asyncio`

### Một thread không có nghĩa là không có race condition

Trên một event loop thông thường, các coroutine không đồng thời chạy mã Python trên chính thread của loop. Nhưng một thao tác logic có thể bị chia cắt tại điểm `await` có khả năng tạm dừng:

```text
A đọc giá trị hiện tại
A await và nhường quyền
B đọc, tính và công bố giá trị mới
A tiếp tục với giá trị đã đọc trước đó
```

Nếu không có điểm nhường quyền trong một đoạn mã đồng bộ ngắn, coroutine khác trên cùng loop không tự chen vào giữa đoạn đó. Không phải mọi lần tăng biến trong mã async đều cần khóa. Cần xem toàn bộ thao tác logic, các hàm được gọi và các điểm có thể tạm dừng, thay vì thêm khóa theo thói quen.

### `asyncio.Lock` bảo vệ một cập nhật có điểm nhường quyền

Ví dụ dưới đây cố ý đặt một lần nhường quyền cục bộ vào bước tính giá trị kế tiếp để nhìn rõ ranh giới đồng bộ. Không có I/O hay tác vụ bên ngoài.

```python
import asyncio


async def calculate_next(value: int) -> int:
    await asyncio.sleep(0)
    return value + 1


class AsyncCounter:
    def __init__(self) -> None:
        self._value = 0
        self._lock = asyncio.Lock()

    async def increment(self) -> None:
        async with self._lock:
            self._value = await calculate_next(self._value)

    async def snapshot(self) -> int:
        async with self._lock:
            return self._value


async def add_steps(counter: AsyncCounter, steps: int) -> None:
    for _ in range(steps):
        await counter.increment()


async def main() -> None:
    counter = AsyncCounter()
    await asyncio.gather(
        add_steps(counter, 3),
        add_steps(counter, 3),
    )
    result = await counter.snapshot()
    assert result == 6
    print(result)


if __name__ == "__main__":
    asyncio.run(main())
```

`async with` chờ khóa mà không chặn thread của event loop. Khi coroutine A nhường quyền trong `calculate_next()`, coroutine B có thể chạy nhưng phải đợi cùng khóa trước khi thay đổi bộ đếm. Vùng cập nhật vẫn có một chủ sở hữu.

Lần `sleep(0)` ở đây chỉ là điểm nhường quyền, không phải cách bảo đảm kết quả hay một độ trễ thực tế. Với phép tăng số nguyên cục bộ thật sự, nên bỏ bước tính bất đồng bộ nhân tạo này và giữ phần cập nhật ngắn, không `await`. Không nên giữ khóa suốt một thao tác chờ dài chỉ vì ví dụ có thể làm vậy. Nếu cần tính toán bên ngoài khóa, phải thiết kế kiểm tra lại trạng thái hoặc phiên bản trước khi công bố kết quả.

### Không chặn event loop bằng khóa của thread

Không dùng `threading.Lock` làm khóa coroutine cho một vùng có `await`. Nếu coroutine đang giữ khóa nhường quyền rồi coroutine khác trên cùng thread thực hiện lấy khóa theo kiểu chặn, thread có thể bị chặn trong khi coroutine giữ khóa cần chính thread ấy để tiếp tục.

`threading.RLock` cũng không thay thế được `asyncio.Lock`: quyền tái nhập gắn với thread, không phải danh tính coroutine. Hai coroutine cùng loop thường ở cùng thread, nên mô hình sở hữu đó không tạo độc quyền giữa chúng như mong muốn.

Nếu trạng thái được tiếp cận từ cả thread nền lẫn event loop, cần thiết kế đường chuyển giao rõ ràng về bên sở hữu trạng thái hoặc một lớp đồng bộ dành riêng cho ranh giới này. Chỉ bọc phía async bằng `asyncio.Lock` không bảo vệ được phía thread.

### Hủy tác vụ và trạng thái trung gian

`async with` giúp giải phóng khóa khi tác vụ thoát bằng ngoại lệ hoặc bị hủy trong vùng khóa. Nó không hoàn tác những gì đã sửa trước đó.

Trong `AsyncCounter`, giá trị mới chỉ được gán sau khi `calculate_next()` trả về. Nếu tác vụ bị hủy tại điểm chờ trước khi phép gán diễn ra thì lần cập nhật ấy chưa được công bố. Với trạng thái phức tạp hơn, hãy xác định:

- Có phần nào đã được sửa trước một `await` không?
- Nếu bị hủy ở đó, bất biến nào có thể bị bỏ dở?
- Phần dọn dẹp có tự cần chờ hoặc lấy thêm khóa không?
- Bên gọi có phân biệt được “chưa thực hiện” và “đã thực hiện nhưng chưa nhận kết quả” không?

Tránh nuốt tín hiệu hủy chỉ để giữ vòng lặp chạy. Cần hoàn tất dọn dẹp phù hợp rồi cho cơ chế điều phối biết tác vụ đã dừng.

## 9. Khóa liên tiến trình và giới hạn của biến toàn cục

Khi dùng nhiều process, trước tiên phải có trạng thái thực sự được chia sẻ. Một biến số nguyên toàn cục thông thường không phải bộ đếm chung mà mọi process tự cập nhật được.

Ví dụ sau dùng `multiprocessing.Value` cho một số nguyên chia sẻ và lấy khóa của chính giá trị đó để bảo vệ cả phép tăng. Hai process, mỗi process tăng 500 lần.

```python
import multiprocessing as mp


def add_steps(shared_counter, steps: int) -> None:
    for _ in range(steps):
        with shared_counter.get_lock():
            shared_counter.value += 1


def main() -> None:
    context = mp.get_context("spawn")
    counter = context.Value("i", 0)
    workers = [
        context.Process(target=add_steps, args=(counter, 500))
        for _ in range(2)
    ]

    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()

    if any(worker.exitcode != 0 for worker in workers):
        raise RuntimeError("Có worker không kết thúc thành công")

    with counter.get_lock():
        result = counter.value
    assert result == 1_000
    print(result)


if __name__ == "__main__":
    main()
```

Lưu ý:

- Ví dụ này được tổ chức dưới dạng tệp script với hàm worker ở cấp module và có nhánh `if __name__ == "__main__"` để phù hợp với phương thức khởi tạo `spawn`.
- Wrapper của `Value` đồng bộ các truy cập riêng lẻ, nhưng phép đọc–sửa–ghi như `value += 1` vẫn cần được bao trọn bằng khóa.
- `context.Value("i", 0)` mặc định có khóa tái nhập; điều đó cho phép truy cập thuộc tính đồng bộ trong khối đang giữ khóa của nó.
- Kiểu `"i"` là số nguyên C có phạm vi hữu hạn, không phải số nguyên Python không giới hạn. Tổng nhỏ trong ví dụ nằm trong phạm vi đó.
- Kiểm tra mã thoát để không nhầm việc process bị lỗi với lỗi đồng bộ dữ liệu.

Một đối tượng proxy qua `multiprocessing.Manager` cũng không làm cả chuỗi “đọc rồi ghi” tự nhiên thành giao dịch nguyên tử. Cần khóa hoặc một thao tác được thiết kế nguyên tử ở bên sở hữu trạng thái. Với nhiều loại cập nhật, gửi thông điệp về một process tổng hợp thường dễ kiểm chứng hơn để mọi process sửa chung nhiều trường.

## 10. Kiểm chứng thiết kế đồng bộ

Kiểm thử đồng thời nên bắt đầu từ bất biến và vòng đời worker, không chỉ nhìn một lần in kết quả.

### Những điều cần kiểm tra

| Tình huống hữu hạn | Điều cần đúng |
|---|---|
| Bốn thread cùng tăng 1.000 lần | Tổng cuối cùng bằng 4.000 sau khi tất cả kết thúc thành công |
| Hai bên cùng chuyển đơn vị khi `pending` chỉ còn 1 | Chỉ một bên thành công, hai bộ đếm không âm và tổng không đổi |
| Đọc ảnh chụp khi còn cập nhật | Mỗi ảnh chụp giữ đúng quan hệ giữa các trường |
| Hàng đợi tám phần tử, hai tín hiệu dừng | Tám phần tử được ghi nhận, mọi worker kết thúc, không bỏ sót xác nhận |
| Tác vụ dừng ở một điểm chờ được xác định | Khóa được nhả và trạng thái còn thỏa bất biến đã công bố |
| Worker process kết thúc lỗi | Bên điều phối báo lỗi, không công bố tổng thiếu như kết quả hợp lệ |

Không cần một khối lượng công việc lớn để kiểm tra những thuộc tính này. Những ca nhỏ, số lượng biết trước và giao thức kết thúc rõ ràng thường giúp phân tích dễ hơn.

Khi cần phối hợp thời điểm giữa các worker trong kiểm thử, dùng tín hiệu hoặc hàng rào có chủ đích, đồng thời tránh để một bên chờ tín hiệu khi vẫn giữ khóa mà bên còn lại cần. Đừng dùng thời gian ngủ ngẫu nhiên làm bằng chứng rằng một thứ tự chắc chắn đã xảy ra. Việc nhiều lần chạy đều thành công vẫn không chứng minh đã xét hết mọi cách xen kẽ.

### Dấu hiệu cần xem lại thiết kế

- Có nhiều nơi sửa trực tiếp cùng một biến hoặc cùng một nhóm trường.
- Mỗi hàm tự tạo một khóa mới thay vì dùng khóa chung của trạng thái.
- Phần kiểm tra điều kiện ở ngoài khóa, phần sửa ở trong khóa.
- Một API trả tham chiếu có thể sửa vào dữ liệu nội bộ mà không còn được bảo vệ.
- Đổi từ một worker sang nhiều process nhưng vẫn coi biến toàn cục là số tổng.
- Giữ khóa trong khi chờ một worker khác, hoặc lẫn khóa thread với khóa coroutine.
- Có đường ngoại lệ hoặc hủy tác vụ để lại trạng thái mới cập nhật một nửa.

Đo đạc hiệu năng chỉ có ý nghĩa sau khi giao thức truy cập đã đúng. Nếu một khóa trở thành điểm nghẽn, hãy cân nhắc giảm chia sẻ, tổng hợp cục bộ, phân vùng dữ liệu hoặc chuyển sang một bên sở hữu trạng thái. Thêm nhiều khóa nhỏ mà không viết lại bất biến thường làm hệ thống khó hiểu hơn trước.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Tạo `Lock()` mới bên trong mỗi lần tăng | Mỗi bên giữ khóa khác nhau nên không có độc quyền trên cùng dữ liệu | Tạo một khóa khi khởi tạo đối tượng; dùng lại trong mọi phương thức đọc–ghi liên quan. |
| Kiểm tra `pending > 0` bên ngoài khóa rồi chỉ khóa phép giảm | Trạng thái có thể đổi giữa kiểm tra và cập nhật, làm nhận thừa đơn vị | Đưa cả kiểm tra và chuyển `pending` sang `completed` vào một vùng khóa như `complete_one()`. |
| Khóa từng trường riêng, hoặc trả thẳng một danh sách nội bộ | Người đọc thấy cặp giá trị ở hai thời điểm, hoặc sửa dữ liệu sau khi khóa đã nhả | Dùng cùng khóa cho nhóm trường có chung bất biến; trả ảnh chụp độc lập với mức sao chép phù hợp. |
| Dùng `threading.Lock` trong coroutine rồi `await` khi đang giữ khóa | Một coroutine khác có thể chặn thread của loop lúc lấy khóa, khiến bên giữ khóa không tiếp tục được | Dùng `asyncio.Lock` cho cùng event loop; nếu có thread nền, thiết kế đường chuyển giao trạng thái riêng. |
| Cho rằng `with` nhả khóa thì đã hoàn tác mọi thay đổi | Ngoại lệ hoặc hủy có thể để dữ liệu ở trạng thái cập nhật một phần | Tính và kiểm tra trước khi công bố, tránh điểm chờ giữa các cập nhật liên quan; định nghĩa khôi phục khi thật sự cần. |
| Chờ `join()` hoặc gọi callback tùy ý trong khi giữ khóa | Worker hoặc callback có thể cần cùng khóa hoặc lấy khóa theo thứ tự ngược, dẫn đến không tiến triển | Lấy ảnh chụp rồi nhả khóa trước khi chờ; thống nhất thứ tự lấy nhiều khóa và không gọi mã ngoài quyền kiểm soát trong vùng tới hạn. |
| Dùng biến toàn cục có thread lock làm tổng cho nhiều process | Mỗi process có bản dữ liệu và khóa riêng, nên tổng không đại diện toàn ứng dụng | Chuyển quyền ghi về một process tổng hợp hoặc dùng trạng thái thực sự chia sẻ với đồng bộ liên tiến trình. |

## Bài thực hành

Các bài chỉ dùng số lượng nhỏ, trạng thái trong bộ nhớ và giao thức kết thúc hữu hạn. Viết lời giải và điều kiện kiểm tra; không cần dịch vụ bên ngoài hay thử tạo tải.

### Bài 1: Ảnh chụp tiến độ

Dùng `Progress(total=20)` và ba thread. Mỗi thread gọi `complete_one()` đúng 10 lần rồi kết thúc. Đếm riêng số lần trả về `True` của từng thread và chỉ tổng hợp các số cục bộ sau khi đã `join()` tất cả.

Yêu cầu đầu ra: tổng số lần thành công là 20, ảnh chụp cuối là `(0, 20)`, mỗi số đếm cục bộ nằm trong khoảng 0 đến 10. Không đưa phần kiểm tra `_pending` ra ngoài `complete_one()`. Giải thích vì sao không thể dự đoán chính xác mỗi thread thành công bao nhiêu lần chỉ từ các dữ kiện này.

### Bài 2: Tách tính toán khỏi công bố

Với `AsyncCounter`, giả sử việc tính một thay đổi không phụ thuộc giá trị hiện tại mà luôn trả về độ tăng bằng 1. Thiết kế lại để tính độ tăng trước, sau đó mới giữ khóa và cộng vào giá trị hiện tại.

Yêu cầu đầu ra: đoạn mã phương thức tính độ tăng và phương thức `increment()`; điều kiện kiểm tra cho hai coroutine, mỗi coroutine ba lần cập nhật, phải cho tổng cuối bằng 6 sau khi cả hai kết thúc. Không dùng mạng, tệp hay tác vụ vô hạn. Giải thích vì sao tính “độ tăng độc lập” ở ngoài khóa khác với tính “giá trị tổng mới từ ảnh chụp cũ” ở ngoài khóa.

### Bài 3: Điều kiện chờ và trường hợp hết việc

Xét hai đối tượng độc lập `CompletionState(total=0)` và `CompletionState(total=2)`. Với đối tượng thứ nhất, gọi `wait_until_done(timeout=0.0)` rồi `complete_one()`. Với đối tượng thứ hai, gọi `wait_until_done(timeout=0.0)` trước mọi cập nhật, gọi `complete_one()` ba lần, rồi chờ lại với cùng timeout. Các lời gọi trong bài này diễn ra lần lượt, không có worker khác.

Yêu cầu đầu ra: bảng giá trị trả về theo thứ tự cho từng đối tượng; giải thích tại sao không cần `sleep` và tại sao lần hoàn tất thừa không làm vượt tổng.

### Bài 4: Chọn phạm vi sở hữu

Một ứng dụng có hai worker process. Mỗi process có một `Counter` như ví dụ thread. Process A hoàn tất 3 đơn vị, process B hoàn tất 5 đơn vị. Người dùng cần số hoàn tất của toàn ứng dụng bằng 8 sau khi cả hai kết thúc.

Hãy giải thích vì sao thêm thread lock không đáp ứng yêu cầu, rồi đề xuất một trong hai thiết kế: một process tổng hợp nhận thông điệp, hoặc trạng thái chia sẻ có cập nhật nguyên tử phù hợp. Đầu ra là mô tả quyền đọc, quyền ghi, nội dung cập nhật và giao thức kết thúc; chỉ rõ khi nào được công bố tổng 8 và khi nào phải báo kết quả chưa hoàn chỉnh. Không cần triển khai dịch vụ.

### Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

1. **Bài 1:** Chuẩn bị ba ô kết quả riêng; mỗi worker tăng biến cục bộ khi `complete_one()` trả `True`, rồi ghi vào ô của mình. Sau ba lần `join()`, kiểm tra `sum(results) == 20` và `progress.snapshot() == (0, 20)`; từng ô phải từ 0 đến 10. Có 30 lần thử nhưng khóa chỉ cho 20 lần chuyển thành công, không chia đều cơ hội thực thi cho ba thread. Tổng hợp sau khi kết thúc tránh thêm một bộ đếm dùng chung không cần thiết.
2. **Bài 2:** Phương thức sau thay `increment()` trong lớp; giữ nguyên khóa và `snapshot()` của `AsyncCounter`:

   ```python
   async def calculate_delta() -> int:
       await asyncio.sleep(0)
       return 1


   async def increment(self) -> None:
       delta = await calculate_delta()
       async with self._lock:
           self._value += delta
   ```

   Hàm `calculate_delta()` ở cấp module, `increment()` là phương thức lớp. Sau `await asyncio.gather(add_steps(counter, 3), add_steps(counter, 3))`, kiểm tra `await counter.snapshot() == 6`. Độ tăng bằng 1 vẫn đúng dù trạng thái đã đổi trong lúc tính; phép cộng dùng giá trị hiện tại trong khóa. Trái lại, một tổng mới tính từ giá trị cũ có thể làm mất cập nhật nếu công bố mà không kiểm tra lại. Nếu bị hủy khi đang tính delta thì lần tăng đó chưa được công bố và điều kiện “cả hai kết thúc đủ ba lần” không còn thỏa.
3. **Bài 3:** Với tổng 0, kết quả lần lượt là `True, False`: điều kiện đã đúng và không còn việc để hoàn tất. Với tổng 2, kết quả là `False` ở lần chờ đầu, `True, True, False` ở ba lần cập nhật, rồi `True` khi chờ lại. Timeout 0 chỉ kiểm tra điều kiện hiện tại mà không đợi; ở đây không có cập nhật đồng thời nên không cần đoán lịch bằng `sleep`. Kiểm tra giới hạn nằm trong khóa của condition nên lần cập nhật thừa không đổi dữ liệu.
4. **Bài 4:** Mỗi process có vùng trạng thái riêng; thread lock không hợp nhất được chúng. Có thể chọn một process tổng hợp duy nhất được sửa tổng, hai worker chỉ gửi thông điệp kết quả bất biến `(worker_id, completed)` với số 3 và 5, rồi tín hiệu kết thúc. Bên tổng hợp ghi nhận mỗi worker đúng một lần, báo lỗi nếu thiếu hoặc trùng kết quả, và công bố 8 chỉ sau khi nhận đủ hai kết quả hợp lệ cùng xác nhận kết thúc thành công của hai process. Nếu worker kết thúc lỗi hoặc thiếu kết quả, báo chưa hoàn chỉnh thay vì công bố tổng thiếu như kết quả đúng. Cách này thay đổi nơi sở hữu dữ liệu, không chỉ thay khóa quanh biến không được chia sẻ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao GIL không phải hợp đồng bảo vệ bất biến `pending + completed == total`?
2. `thread.join()` thay thế được khóa cập nhật dùng chung không? Nó xác nhận điều gì?
3. Khi nào một đoạn mã trên cùng event loop có thể cần `asyncio.Lock`, dù chỉ chạy trên một thread?
4. Điều gì vẫn có thể sai sau khi `async with` đã giải phóng khóa do tác vụ bị hủy?
5. Vì sao nhận thông báo từ `Condition` vẫn phải kiểm tra lại biểu thức điều kiện?
6. Hàng đợi an toàn giữa các thread có tự bảo vệ một đối tượng có thể sửa mà hai bên cùng giữ tham chiếu không?

### Đáp án gợi ý cho câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án câu hỏi 1–6</summary>

1. **GIL không đủ:** Bất biến liên quan nhiều thao tác; không có cam kết rằng toàn bộ phép kiểm tra và hai cập nhật của ứng dụng là một bước nguyên tử. Cần giao thức khóa nhất quán thay vì dựa vào chi tiết trình thông dịch.
2. **Không thay thế được:** `join()` chờ thread kết thúc, không tuần tự hóa các lần cập nhật đã xen kẽ trong lúc thread hoạt động. Với công việc có thể lỗi, còn cần cách chuyển kết quả hoặc lỗi về bên điều phối.
3. **Khi thao tác logic có thể tạm dừng:** Nếu đọc trạng thái rồi `await` có thể nhường quyền trước khi công bố kết quả, coroutine khác có thể sửa trạng thái đó. Khóa cần bao trọn bất biến, hoặc đổi thiết kế để phần cập nhật không phải dựa vào ảnh chụp cũ.
4. **Trạng thái dở dang:** Khóa được nhả nhưng những thay đổi trước điểm hủy không tự quay về giá trị cũ. Phải thiết kế ranh giới công bố và dọn dẹp sao cho bất biến vẫn đúng.
5. **Thông báo không thay cho điều kiện:** Bên khác có thể thay đổi trạng thái trước khi bên chờ lấy lại khóa. `wait_for()` kiểm tra lại điều kiện dưới cùng khóa thay vì coi một thông báo là quyền chắc chắn được tiếp tục.
6. **Không:** Hàng đợi đồng bộ giao thức đưa vào và lấy ra, không tự khóa mọi thao tác lên nội dung sau đó. Chuyển quyền sở hữu rõ ràng, dùng thông điệp bất biến hoặc sao chép phù hợp để tránh hai bên cùng sửa.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ đối tượng trạng thái nằm trong thread, event loop hay vùng chia sẻ liên tiến trình nào.
- [ ] Phát biểu bất biến cụ thể và liệt kê được mọi đường đọc–ghi cần tuân thủ.
- [ ] Tạo một khóa dùng chung đúng phạm vi, không tạo khóa mới cho mỗi lần gọi.
- [ ] Đặt kiểm tra điều kiện và toàn bộ cập nhật liên quan trong cùng vùng tới hạn.
- [ ] Cho phương thức ảnh chụp dùng cùng giao thức và không lộ tham chiếu có thể sửa trái phép trạng thái nội bộ.
- [ ] Không chờ worker hoặc callback chưa kiểm soát trong khi giữ khóa mà chúng có thể cần; nhiều khóa phải có thứ tự lấy thống nhất.
- [ ] Dùng primitive đúng mô hình thực thi; không chặn event loop bằng khóa thread quanh đoạn có `await`.
- [ ] Xác định kết quả khi hết việc, tổng bằng 0, đầu vào âm, ngoại lệ và hủy tại điểm chờ.
- [ ] Với hàng đợi, ghép mỗi `get()` thành công với đúng một `task_done()` và có tín hiệu kết thúc cho từng worker.
- [ ] Đối chiếu tổng cuối sau khi mọi worker kết thúc thành công; không dùng `sleep` hoặc một lần chạy đúng làm bằng chứng đồng bộ.

## Kết luận

Đồng bộ hóa đáng tin cậy bắt đầu từ ba câu hỏi: **trạng thái nằm ở đâu, ai được sửa nó, và bất biến nào phải được giữ nguyên?** Sau đó mới chọn khóa, điều kiện chờ hay hàng đợi phù hợp với thread, coroutine hoặc process.

Bảo vệ toàn bộ thao tác logic, thống nhất mọi đường đọc–ghi, giữ vùng tới hạn ngắn nhưng đầy đủ và thiết kế rõ đường kết thúc hoặc hủy. Khi có thể, giảm số bên cùng sửa dữ liệu thay vì chỉ bổ sung thêm khóa.

## Tài liệu tham khảo

- [Python — threading](https://docs.python.org/3/library/threading.html): Tra cứu `Lock`, `RLock`, `Condition`, `wait_for()` và vòng đời thread.
- [Python — asyncio synchronization primitives](https://docs.python.org/3/library/asyncio-sync.html): Đối chiếu phạm vi sử dụng và hành vi của khóa, điều kiện chờ dành cho coroutine.
- [Python — queue](https://docs.python.org/3/library/queue.html): Tra cứu giao thức `put()`, `get()`, `task_done()`, `join()` và giới hạn của phép quan sát kích thước hàng đợi.
- [Python — multiprocessing](https://docs.python.org/3/library/multiprocessing.html): Tra cứu bộ nhớ chia sẻ, `Value`, khóa liên tiến trình và cách khởi tạo process bằng `spawn`.
