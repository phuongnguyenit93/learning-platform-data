# Tải tệp theo luồng hoặc multipart với timeout, giới hạn bộ nhớ và hủy phần tải dở khi thất bại

> **Trọng tâm bài học:** Thiết kế đường tải từ nguồn dữ liệu đến kho đối tượng với bộ nhớ có giới hạn, thời gian chờ hữu hạn và trạng thái phiên rõ ràng. **Nguyên tắc cốt lõi:** Chỉ công bố thành công sau xác nhận của kho; lỗi trước hoàn tất phải dẫn đến cleanup có giới hạn, còn mất xác nhận hoàn tất phải được đối soát thay vì suy đoán.

## Mục tiêu học tập

- Phân biệt PUT theo luồng, multipart upload của kho đối tượng và `multipart/form-data`.
- Tính ngân sách bộ nhớ theo kích thước part, hàng đợi và số upload đồng thời.
- Thiết kế bộ đọc kiểm đếm byte thực tế, ghép lần đọc ngắn và phát hiện nguồn vượt hạn mức.
- Áp dụng deadline toàn lần tải cùng timeout từng thao tác và ngân sách cleanup riêng.
- Kiểm chứng các nhánh thành công, hủy, lỗi part và mất xác nhận hoàn tất bằng fixture không kết nối mạng.
- Xác định khi nào được abort và khi nào phải đối soát để tránh tạo trùng hoặc xóa nhầm đối tượng.

Một lệnh CLI gửi tệp báo cáo 2 GiB và một dịch vụ web nhận nhiều tệp đồng thời có cùng vấn đề: không được đưa toàn bộ tệp vào RAM, không được chờ mạng vô hạn và không được để các phần tải dở tích tụ sau lỗi. Giải pháp không chỉ là gọi một hàm `upload`. Cần thiết kế vòng đời của nguồn dữ liệu, yêu cầu mạng và phiên tải lên.

Bài này tập trung vào chiều **từ ứng dụng Python lên kho đối tượng**. “Tải theo luồng” nghĩa là đọc một phần dữ liệu, gửi đi, rồi mới đọc tiếp. “Multipart upload” nghĩa là tạo một phiên, tải các phần được đánh số và hoàn tất phiên để tạo đối tượng. Ví dụ dùng nguồn dữ liệu bình thường và kho giả trong bộ nhớ; không có endpoint, tài khoản hay thao tác với dịch vụ thật.

## 1. Chọn cách tải và xác định cam kết thành công

| Cách làm | Phù hợp khi | Điểm phải kiểm soát |
| --- | --- | --- |
| Một yêu cầu PUT nhận dữ liệu theo luồng | Tệp vừa phải, API hỗ trợ body dạng luồng, muốn luồng xử lý đơn giản | Kích thước body, khả năng phát lại toàn bộ tệp, timeout và trạng thái khi mất phản hồi |
| Multipart upload của kho đối tượng | Tệp lớn, cần thử lại từng phần hoặc giới hạn lượng dữ liệu phải gửi lại | Upload ID, thứ tự phần, giới hạn số phần, hoàn tất và hủy phiên |
| SDK có bộ quản lý truyền tệp | Muốn SDK xử lý ngưỡng chuyển multipart, lịch tải và thử lại | Cấu hình đồng thời, hàng đợi, bộ đệm, retry và hành vi cleanup thực tế của SDK |

Đừng nhầm multipart upload của kho đối tượng với `multipart/form-data` của biểu mẫu HTTP. Trong dịch vụ web có thể có hai chặng: trình duyệt gửi form đến ứng dụng; ứng dụng chuyển dữ liệu lên kho bằng một cơ chế khác. Chặng thứ nhất đọc theo luồng không đảm bảo chặng thứ hai cũng đọc theo luồng.

Trước khi lập trình, chốt bốn điều:

- **Kích thước tối đa ứng dụng chấp nhận:** áp dụng bằng bộ đếm byte thực đọc, không chỉ tin `Content-Length` của đầu vào.
- **Điều kiện xuất bản:** chỉ trả thành công khi kho đã xác nhận PUT hoặc hoàn tất multipart. Nhận một upload ID hay tải xong phần cuối chưa phải là thành công.
- **Chính sách tên đối tượng:** ưu tiên một khóa mới, riêng cho lần tải, thay vì ghi đè khóa dùng chung. Dữ liệu nghiệp vụ chỉ tham chiếu đến khóa đó sau khi xác nhận hoàn tất.
- **Ai sở hữu nguồn dữ liệu:** nếu hàm nhận file object của bên gọi thì thường không tự đóng nó. Bên mở tệp dùng `with` để đóng cả khi có lỗi.

Không phải kho nào cũng nhận body không biết trước độ dài hoặc cùng một cách mã hóa truyền tải HTTP. Nếu phải có độ dài trước, dùng tệp đã xác định kích thước hoặc vùng đệm trên đĩa có hạn ngạch; không đổi sang `read()` toàn bộ chỉ để tính độ dài.

## 2. Giới hạn bộ nhớ là giới hạn cả đường ống

Một vòng lặp an toàn có hình dạng:

```text
nguồn -> đọc tối đa một khối -> gửi/chờ xác nhận -> bỏ khối -> đọc tiếp
```

Sơ đồ sau nối đường đọc có backpressure với vòng đời multipart. Nhánh thành công chỉ xuất hiện sau khi kho xác nhận hoàn tất; nhánh mất xác nhận không quay về tạo phiên mới một cách tự động.

```mermaid
flowchart TD
    A["Kiểm tra hạn mức và tín hiệu hủy"] --> B["Đọc và ghép một part có giới hạn"]
    B --> C{"Có dữ liệu đầu tiên?"}
    C -->|Không| D["Chuyển sang đường PUT tệp rỗng"]
    C -->|Có| E["Tạo phiên và lưu upload ID"]
    E --> F["Gửi part và lưu receipt"]
    F --> G["Giải phóng body rồi đọc part tiếp"]
    G --> H{"Đã gặp EOF?"}
    H -->|Chưa| F
    H -->|Rồi| I["Gửi yêu cầu hoàn tất"]
    I -->|Có xác nhận| J["Công bố thành công"]
    I -->|Mất xác nhận| K["Đánh dấu cần đối soát"]
    F -->|Lỗi hoặc hủy trước hoàn tất| L["Abort với ngân sách riêng"]
    G -->|Quá hạn hoặc vượt hạn mức| L
    L -->|Chưa xác nhận dọn| M["Giữ lỗi gốc và ghi nhận dọn lại"]
```

Đây là sơ đồ các nhánh chính, không thay thế bảng trạng thái đầy đủ: lỗi tạo phiên khi chưa biết upload ID cần đối soát như phần 3; trước mọi lần đọc và mọi thao tác mạng vẫn phải kiểm tra deadline, hạn mức và tín hiệu hủy.

Đây là backpressure: khi kho nhận chậm, ứng dụng cũng đọc chậm lại. Ngược lại, một bộ sinh dữ liệu nhỏ vẫn có thể gây hết RAM nếu tầng sau chuyển nó thành `list`, giữ mọi `Future` hoặc xếp toàn bộ các phần vào hàng đợi không giới hạn.

Với multipart, có thể ước lượng bộ nhớ tăng thêm của một tiến trình:

```text
số upload đang chạy × [số part đang gửi × kích thước part
                       + số part chờ × kích thước part
                       + bộ đệm đọc/copy]
+ bộ nhớ thư viện mạng và ứng dụng
```

Ví dụ minh họa cấu hình: bốn upload, mỗi upload gửi hai part 8 MiB và đợi thêm một part thì riêng dữ liệu part đã có thể chiếm 96 MiB. Đó chưa phải tổng RSS. Nếu có nhiều worker process, còn phải tính trên tất cả process. Các con số này là ngân sách minh họa, không phải giới hạn của nhà cung cấp.

Các nguyên tắc quan trọng:

1. Đặt giới hạn số upload đồng thời trước khi cấp bộ đệm lớn.
2. Bắt đầu bằng gửi tuần tự; chỉ tăng song song khi đã đo được nhu cầu và giới hạn bộ nhớ.
3. Tính cả các bản sao tạm do `bytearray` chuyển sang `bytes`, checksum và SDK tạo ra.
4. Giữ danh sách số phần cùng mã xác nhận, không giữ body của mọi phần.
5. Đặt giới hạn đĩa tạm riêng nếu framework hoặc SDK tự spool ra đĩa.
6. Phân biệt EOF với một lần đọc ngắn. Với nhiều kiểu stream, `read(n)` có thể trả ít hơn `n` dù chưa hết dữ liệu. Cần ghép đủ part hoặc gặp EOF thật, tránh vô tình tạo các part giữa nhỏ hơn quy định của kho.

Kích thước part hợp lệ, số part tối đa và kích thước đối tượng tối đa phải lấy từ tài liệu của kho đang dùng. Không mang kích thước vài byte trong mock dưới đây sang cấu hình thật.

## 3. Timeout, deadline và trạng thái không chắc chắn

### Nhiều đồng hồ khác nhau

- **Connect timeout:** giới hạn giai đoạn thiết lập kết nối theo khả năng thư viện.
- **Read/write timeout:** giới hạn chờ I/O theo ngữ nghĩa thư viện. Read timeout thường không phải thời gian tối đa của toàn bộ response.
- **Deadline của toàn lần tải:** giới hạn cả đọc nguồn, gửi phần, retry, backoff và hoàn tất.
- **Ngân sách cleanup:** dành riêng cho hủy phiên sau lỗi; không dùng phần thời gian đã hết của deadline tải lên.

Dùng `time.monotonic()` để đo khoảng thời gian trong một tiến trình. Trước mỗi thao tác, tính thời gian còn lại rồi chặn timeout của thao tác đó không vượt quá ngân sách còn lại. Retry cũng phải dùng cùng deadline; không khởi động lại đồng hồ từ đầu sau mỗi lần thử.

Kiểm tra deadline ở Python **không ngắt được một lời gọi đồng bộ đang bị treo**. Muốn có thời hạn thực tế, bộ chuyển tiếp SDK/HTTP phải cấu hình timeout của transport, giới hạn retry bên trong SDK và hỗ trợ dừng/đóng request phù hợp. Với nguồn có thể chặn, thao tác đọc nguồn cũng cần timeout riêng. Mẫu mã trong bài dùng `BytesIO`, không mô phỏng những bảo đảm của mạng thật.

### Biết khi nào được hủy

```text
chưa có phiên -> đang tạo -> có upload_id -> đang gửi các part
                                         -> đang hoàn tất -> đã xác nhận
                         lỗi/hủy trước hoàn tất -> yêu cầu abort
                         lỗi trong hoàn tất -> có thể chưa rõ kết quả
```

Khi đã biết upload ID và lỗi xảy ra trước lúc hoàn tất, ứng dụng phải cố gắng hủy phiên. Cleanup không được che mất lỗi gốc. Nếu hủy thất bại thì ghi nhận để đối soát và dọn sau, không báo rằng mọi thứ đã sạch.

Hai khoảng trống cần xử lý riêng:

- Yêu cầu tạo phiên có thể đã đến kho nhưng phản hồi chứa upload ID bị mất. Ứng dụng không có ID để gọi abort trực tiếp. Cần nhật ký thao tác có độ bền phù hợp và chính sách dọn multipart quá hạn của kho nếu có.
- Yêu cầu hoàn tất hoặc PUT có thể đã được kho chấp nhận nhưng phản hồi bị mất. Không mặc định coi đó là “chưa tạo đối tượng”, không tự xóa đối tượng và không tải lại vào khóa dùng chung. Chuyển trạng thái sang cần đối soát: kiểm tra đúng khóa, phiên bản/metadata nhận diện lần tải, kích thước và checksum mà hệ thống đã lưu.

Metadata hoặc một đối tượng tồn tại sẵn cùng tên không đủ để chứng minh nó thuộc lần tải vừa lỗi. Có thể dùng khóa riêng cho từng lần tải và một mã lần tải trong metadata để tránh nhầm lẫn. Mã xác nhận part cũng không mặc nhiên là checksum nội dung của đối tượng cuối.

## 4. Bộ đọc có hạn mức và một đường PUT theo luồng

Bộ đọc dưới đây dùng Python 3.11 trở lên, chỉ nhận nguồn nhị phân đồng bộ trả `bytes`. Nó chặn kích thước trước khi chuyển khối vượt hạn mức sang kho và ghép các lần đọc ngắn. Nếu phải phát hiện tệp lớn hơn hạn mức, nó có thể đọc thêm một byte, nhưng không gửi byte vượt hạn mức đó.

```python
from collections.abc import Callable, Iterator
from io import BytesIO
import math
import time
from typing import BinaryIO


class UploadCancelled(Exception):
    pass


class UploadTooLarge(Exception):
    pass


class TooManyParts(Exception):
    pass


def guard(deadline: float, cancelled: Callable[[], bool]) -> None:
    if cancelled():
        raise UploadCancelled("Lần tải đã bị hủy")
    if time.monotonic() >= deadline:
        raise TimeoutError("Đã hết ngân sách toàn lần tải")


def validate_limits(part_size: int, max_bytes: int) -> None:
    if type(part_size) is not int or part_size <= 0:
        raise ValueError("part_size phải là số nguyên dương")
    if type(max_bytes) is not int or max_bytes < 0:
        raise ValueError("max_bytes phải là số nguyên không âm")


def limited_chunks(
    source: BinaryIO,
    *,
    part_size: int,
    max_bytes: int,
    deadline: float,
    cancelled: Callable[[], bool],
) -> Iterator[bytes]:
    validate_limits(part_size, max_bytes)
    total = 0
    while True:
        buffer = bytearray()
        while len(buffer) < part_size:
            guard(deadline, cancelled)
            requested = min(
                part_size - len(buffer),
                64 * 1024,
                max_bytes - total + 1,
            )
            piece = source.read(requested)
            guard(deadline, cancelled)
            if not isinstance(piece, bytes) or len(piece) > requested:
                raise TypeError("Nguồn phải tuân thủ read(n) nhị phân")
            if not piece:
                break
            total += len(piece)
            if total > max_bytes:
                raise UploadTooLarge("Nguồn vượt giới hạn byte")
            buffer.extend(piece)
            del piece
        if not buffer:
            return
        payload = bytes(buffer)
        del buffer
        yield payload
        del payload
```

Phần đệm đang ghép có kích thước không quá `part_size`. Khi chuyển sang `bytes`, có một bản sao tạm; vì vậy không khẳng định “RAM chỉ bằng kích thước part”. Sau `yield`, phía nhận phải giải phóng khối trước khi xin khối tiếp theo nếu muốn giữ ngân sách nhỏ nhất.

Một bộ chuyển tiếp PUT dạng luồng có thể tiêu thụ `limited_chunks(...)` trực tiếp. Hợp đồng của bộ chuyển tiếp phải nêu rõ: nhận iterator thay vì nối các phần, cách cung cấp độ dài, timeout từng thao tác, cách dừng request khi iterator báo lỗi và cách báo kết quả không chắc chắn. Không gán generator này vào một tham số SDK chưa kiểm tra, vì một số API cần file object có `seek`, có `read` hoặc cần biết độ dài trước.

Để quan sát đường đọc mà không gửi mạng:

```python
def consume_stream_mock(chunks: Iterator[bytes]) -> int:
    """Chỉ đếm byte, không giữ toàn bộ nội dung và không tạo đối tượng thật."""
    total = 0
    while True:
        try:
            chunk = next(chunks)
        except StopIteration:
            return total
        total += len(chunk)
        del chunk


with BytesIO(b"bao-cao-hang-ngay") as source:
    chunks = limited_chunks(
        source,
        part_size=8,       # Chỉ là kích thước minh họa của mock.
        max_bytes=40,
        deadline=time.monotonic() + 2.0,
        cancelled=lambda: False,
    )
    try:
        assert consume_stream_mock(chunks) == 17
    finally:
        chunks.close()
```

Mock này chỉ minh họa việc tiêu thụ từng khối. Nó không phải bằng chứng rằng một HTTP client cụ thể truyền theo luồng, cũng không thực hiện rollback khi PUT thất bại. Để retry PUT thật, phải mở lại hoặc tua nguồn về đúng vị trí ban đầu; một generator đã tiêu thụ không tự phát lại được.

## 5. Multipart tuần tự: quản lý phiên và cleanup có giới hạn

Ví dụ tiếp theo dùng lại các định nghĩa ở trên. `MockStore` chỉ giữ metadata về kích thước và mã xác nhận part, không giữ body và không kết nối ra ngoài. Các phương thức `create`, `upload_part`, `complete`, `abort` là **giao diện minh họa**, không phải tên API bảo đảm có trong mọi SDK.

Mỗi lời gọi nhận `op_seconds`, tức ngân sách tối đa mà bộ chuyển tiếp thật phải thực thi ở tầng transport. Mock chỉ kiểm tra ngân sách dương vì không có I/O thật. Trong sản phẩm, không được chỉ nhận tham số rồi bỏ qua nó như mock.

```python
from dataclasses import dataclass


class CompletionUncertain(Exception):
    """Không biết kho đã hoàn tất hay chưa."""


@dataclass(frozen=True)
class Receipt:
    number: int
    token: str
    size: int


class MockStore:
    def __init__(
        self,
        *,
        fail_part: int | None = None,
        fail_abort: bool = False,
        uncertain_complete: bool = False,
    ):
        self.fail_part = fail_part
        self.fail_abort = fail_abort
        self.uncertain_complete = uncertain_complete
        self.active = False
        self.completed = False
        self.abort_calls = 0
        self.parts: list[Receipt] = []

    @staticmethod
    def check_budget(op_seconds: float) -> None:
        if not math.isfinite(op_seconds) or op_seconds <= 0:
            raise TimeoutError("Không còn ngân sách thao tác")

    def create(self, *, op_seconds: float) -> str:
        self.check_budget(op_seconds)
        if self.active or self.completed:
            raise RuntimeError("Mock chỉ dành cho một lần tải")
        self.active = True
        return "mock-upload-1"

    def upload_part(
        self, upload_id: str, number: int, body: bytes, *, op_seconds: float
    ) -> Receipt:
        self.check_budget(op_seconds)
        if not self.active or upload_id != "mock-upload-1":
            raise RuntimeError("Phiên mock không hợp lệ")
        if number != len(self.parts) + 1:
            raise RuntimeError("Sai thứ tự part")
        if number == self.fail_part:
            raise OSError("Lỗi tải part mô phỏng")
        receipt = Receipt(number, f"mock-token-{number}", len(body))
        self.parts.append(receipt)
        return receipt

    def complete(
        self, upload_id: str, receipts: list[Receipt], *, op_seconds: float
    ) -> str:
        self.check_budget(op_seconds)
        if not self.active or upload_id != "mock-upload-1":
            raise RuntimeError("Phiên mock không hợp lệ")
        if not receipts or receipts != self.parts:
            raise RuntimeError("Danh sách xác nhận không khớp")
        # Mô phỏng kho đã commit nhưng phản hồi có thể bị mất.
        self.completed = True
        self.active = False
        if self.uncertain_complete:
            raise CompletionUncertain("Mất xác nhận hoàn tất mô phỏng")
        return "mock-object-1"

    def abort(self, upload_id: str, *, op_seconds: float) -> None:
        self.check_budget(op_seconds)
        self.abort_calls += 1
        if upload_id != "mock-upload-1":
            raise RuntimeError("Sai phiên mock")
        if self.fail_abort:
            raise OSError("Lỗi hủy phiên mô phỏng")
        self.active = False
        self.parts.clear()


def positive_seconds(name: str, value: float) -> None:
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} phải hữu hạn và dương")


def operation_budget(
    deadline: float,
    per_operation: float,
    cancelled: Callable[[], bool],
) -> float:
    guard(deadline, cancelled)
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("Đã hết ngân sách thao tác")
    return min(per_operation, remaining)


def upload_multipart(
    source: BinaryIO,
    store: MockStore,
    *,
    part_size: int = 8,
    max_bytes: int = 40,
    max_parts: int = 8,
    total_seconds: float = 2.0,
    per_operation: float = 0.5,
    cleanup_seconds: float = 0.5,
    cancelled: Callable[[], bool] = lambda: False,
) -> str:
    validate_limits(part_size, max_bytes)
    if type(max_parts) is not int or max_parts <= 0:
        raise ValueError("max_parts phải là số nguyên dương")
    for name, value in (
        ("total_seconds", total_seconds),
        ("per_operation", per_operation),
        ("cleanup_seconds", cleanup_seconds),
    ):
        positive_seconds(name, value)

    deadline = time.monotonic() + total_seconds
    chunks = limited_chunks(
        source,
        part_size=part_size,
        max_bytes=max_bytes,
        deadline=deadline,
        cancelled=cancelled,
    )
    upload_id: str | None = None
    create_started = False
    complete_started = False
    receipts: list[Receipt] = []
    try:
        try:
            body = next(chunks)
        except StopIteration:
            # Không tạo multipart rỗng. Đường PUT xử lý tệp rỗng riêng.
            raise ValueError("Tệp rỗng: dùng đường PUT được cấu hình cho tệp rỗng")

        budget = operation_budget(deadline, per_operation, cancelled)
        create_started = True
        upload_id = store.create(op_seconds=budget)
        number = 1
        while True:
            if number > max_parts:
                raise TooManyParts("Vượt số part cho phép")
            budget = operation_budget(deadline, per_operation, cancelled)
            receipt = store.upload_part(
                upload_id, number, body, op_seconds=budget
            )
            receipts.append(receipt)
            del body             # Không giữ body cũ khi đọc part tiếp theo.
            try:
                body = next(chunks)
            except StopIteration:
                break
            number += 1

        budget = operation_budget(deadline, per_operation, cancelled)
        complete_started = True
        return store.complete(upload_id, receipts, op_seconds=budget)
    except BaseException as original:
        # Bắt BaseException chỉ để dọn tài nguyên rồi ném lại, không nuốt hủy.
        if complete_started:
            original.add_note(
                "Kết quả hoàn tất có thể chưa rõ; cần đối soát, không tự abort."
            )
        elif upload_id is not None:
            try:
                # Ngân sách dọn riêng; không bỏ dọn chỉ vì token đã bị hủy.
                store.abort(upload_id, op_seconds=cleanup_seconds)
            except BaseException as cleanup_error:
                original.add_note(
                    "Hủy phiên chưa được xác nhận; cần dọn lại. Loại lỗi: "
                    + type(cleanup_error).__name__
                )
        elif create_started:
            original.add_note(
                "Tạo phiên chưa được xác nhận và chưa có upload_id để hủy."
            )
        raise
    finally:
        # Giải phóng trạng thái generator, không đóng nguồn của bên gọi.
        chunks.close()
```

### Đọc các quyết định trong mã

- Đọc part đầu trước khi tạo phiên để phát hiện nguồn rỗng hoặc một số lỗi đầu vào mà chưa cần cleanup từ xa.
- Mỗi part chỉ gửi một lần trong mẫu này. Không có retry ẩn và không có hàng đợi song song. Khi thêm retry, giữ nguyên body bất biến của part hiện tại cho tới khi có xác nhận và không đọc part tiếp theo trong lúc đó.
- Danh sách `Receipt` có bộ nhớ tỷ lệ với số part, đã bị chặn bởi `max_parts`. Body có bộ nhớ tỷ lệ với kích thước part, không với kích thước tệp.
- Hạn mức byte được kiểm tra trước khi gửi khối vượt giới hạn. Các part trước đó có thể đã được gửi, vì vậy vẫn phải abort phiên.
- `BaseException` cho phép đường cleanup chạy cả với `KeyboardInterrupt` trong CLI. Sau đó luôn `raise` lại lỗi gốc. `add_note()` ghi nhận lỗi dọn mà không đổi loại lỗi ban đầu.
- Một khi đã bắt đầu `complete`, mẫu này coi mọi ngoại lệ là kết quả cần đối soát. Đây là lựa chọn bảo thủ. Bộ chuyển tiếp thật chỉ được đi theo nhánh abort sau hoàn tất nếu có tín hiệu đáng tin rằng yêu cầu chắc chắn bị từ chối và phiên vẫn còn mở.
- Nếu `complete` trả xác nhận thành công, hàm trả về ngay. Không kiểm tra lại deadline sau đó rồi biến một lần tải đã được xác nhận thành lỗi chỉ vì đồng hồ vừa vượt ngưỡng.

Không có cấu trúc `try/finally` nào cứu được một process bị dừng cưỡng bức hoặc mất máy. Vì vậy cleanup trong code luôn đi cùng cơ chế dọn phiên dở ở kho và trạng thái tác vụ bền vững ở ứng dụng.

## 6. Sản phẩm mẫu: bộ tải multipart và fixture đầu-cuối

Các ví dụ sau ghép với mã ở trên. Chúng kiểm tra nhánh điều khiển, không đo hiệu năng mạng hay RSS. Mỗi ca dùng một kho giả riêng; không dùng tệp bí mật, URL thật hoặc thông tin xác thực.

**Kịch bản:** Một CLI chuyển báo cáo nhị phân thông thường sang kho giả. Đầu vào thành công là `b"abcdefghijklmnopqrst"` dài 20 byte; cấu hình mock dùng `part_size=8`, `max_bytes=40`, `max_parts=8`, deadline 2 giây, mỗi thao tác tối đa 0,5 giây và cleanup có ngân sách riêng 0,5 giây. Các kích thước này chỉ phục vụ quan sát thuật toán, không phải cấu hình multipart của nhà cung cấp thật.

**Sản phẩm hoàn chỉnh:** Ghép hai khối Python ở phần 4 theo thứ tự, tiếp đến khối định nghĩa ở phần 5 và các fixture trong phần 6 vào một tệp `upload_demo.py`, dùng Python 3.11 trở lên. Các khối chỉ dùng thư viện chuẩn và không cần tài khoản hay kho thật. Khi chạy cục bộ, tệp không in nội dung; toàn bộ `assert` phải qua, ca thành công trả `mock-object-1` và ba receipt có kích thước `[8, 8, 4]`. Các ca lỗi bên dưới xác minh trạng thái kho và lỗi trả về, thay vì chỉ kiểm tra hàm có ném ngoại lệ hay không.

Ba quyết định thiết kế cần kiểm tra cùng sản phẩm:

1. **Gửi tuần tự, bỏ body trước lần đọc kế tiếp:** kho chậm sẽ giữ nguồn chậm theo, tránh tích lũy hàng đợi; chỉ giữ metadata của các part đã xác nhận.
2. **Tách ngân sách cleanup khỏi deadline tải:** khi lỗi mạng hoặc token hủy chấm dứt đường tải, vẫn còn một cơ hội dọn phiên có thời hạn mà không che lỗi gốc.
3. **Phân biệt lỗi part và mất xác nhận hoàn tất:** lỗi part dẫn đến abort, nhưng ca kho đã commit rồi mất phản hồi dẫn đến đối soát. Nhờ vậy ứng dụng không báo thất bại chắc chắn rồi tạo một đối tượng trùng.

Nhánh biên của sản phẩm gồm tệp vượt hạn mức một byte, token hủy sau part đầu, abort thất bại và mất phản hồi hoàn tất. Từng fixture sau nêu rõ kết quả mong đợi để tự kiểm chứng đầu-cuối.

### Ca thành công

```python
store = MockStore()
with BytesIO(b"abcdefghijklmnopqrst") as source:  # 20 byte thông thường
    result = upload_multipart(source, store)

assert result == "mock-object-1"
assert [p.size for p in store.parts] == [8, 8, 4]
assert store.completed and not store.active
assert store.abort_calls == 0
```

Ba part theo thứ tự, part cuối ngắn hơn; không có cleanup sau thành công.

### Lỗi part thứ hai và lỗi cleanup

```python
store = MockStore(fail_part=2)
with BytesIO(b"abcdefghijklmnopqrst") as source:
    try:
        upload_multipart(source, store)
    except OSError:
        pass
    else:
        raise AssertionError("Phải giữ lỗi tải part")
assert store.abort_calls == 1
assert not store.active and not store.completed

store = MockStore(fail_part=2, fail_abort=True)
with BytesIO(b"abcdefghijklmnopqrst") as source:
    try:
        upload_multipart(source, store)
    except OSError as error:
        assert str(error) == "Lỗi tải part mô phỏng"
        assert any("Hủy phiên chưa" in note for note in error.__notes__)
    else:
        raise AssertionError("Không được đổi thất bại thành thành công")
assert store.abort_calls == 1
assert store.active  # Cần dọn tiếp, không được báo đã sạch.
```

### Vượt hạn mức và yêu cầu hủy

```python
store = MockStore()
with BytesIO(b"abcdefghijklmnopq") as source:  # 17 byte, giới hạn 16
    try:
        upload_multipart(source, store, max_bytes=16)
    except UploadTooLarge:
        pass
    else:
        raise AssertionError("Phải từ chối nguồn quá lớn")
assert store.abort_calls == 1 and not store.completed

store = MockStore()
with BytesIO(b"abcdefghijklmnopqrst") as source:
    try:
        upload_multipart(
            source,
            store,
            # Hủy ở điểm kiểm tra kế tiếp sau khi part đầu đã được nhận.
            cancelled=lambda: len(store.parts) >= 1,
        )
    except UploadCancelled:
        pass
    else:
        raise AssertionError("Phải giữ trạng thái hủy")
assert store.abort_calls == 1 and not store.active
```

Tệp đúng bằng hạn mức vẫn cần đọc tiếp để xác nhận EOF. Nếu có thêm byte, hàm báo quá lớn và hủy phiên. Khi hủy, bộ đệm không tiếp tục được đọc chỉ để “cho xong tệp”.

### Mất phản hồi hoàn tất

```python
store = MockStore(uncertain_complete=True)
with BytesIO(b"abcdefghijklmnopqrst") as source:
    try:
        upload_multipart(source, store)
    except CompletionUncertain as error:
        assert any("đối soát" in note for note in error.__notes__)
    else:
        raise AssertionError("Không được giả định đã nhận xác nhận")
assert store.completed       # Mock biết đã commit; bên gọi không có xác nhận.
assert store.abort_calls == 0
```

Trong dịch vụ thật, giao diện người dùng nên hiển thị “đang kiểm tra kết quả” cho ca cuối, thay vì khẳng định đã thất bại rồi tạo một lần tải trùng.

Các ca nên bổ sung khi làm bài tập: nguồn rỗng không tạo phiên; nguồn trả các đoạn ngắn; vượt `max_parts`; token hủy ngay từ đầu; timeout trước lúc bắt đầu hoàn tất; tạo phiên mất phản hồi. Để kiểm thử deadline ổn định, có thể truyền một đồng hồ giả vào `guard` và `operation_budget` thay vì dựa vào `sleep` và thời gian chạy của máy.

## 7. Đưa vào CLI, tác vụ nền và dịch vụ WSGI/ASGI

### CLI và tác vụ nền

Mở tệp bằng `with open(path, "rb")`. Lấy kích thước trước giúp từ chối sớm và chọn part size, nhưng vẫn giữ bộ đếm thực đọc. Nếu tệp có thể bị sửa trong lúc tải, cần làm việc trên một bản chụp hoặc nguồn bất biến; kích thước đọc trước không phải cam kết rằng nội dung không đổi.

Với job nền, lưu mã tác vụ, khóa đích riêng, upload ID khi đã biết, tiến độ xác nhận part và trạng thái vòng đời. Chỉ ghi trạng thái hoàn tất nghiệp vụ sau khi đã xác nhận với kho. Nếu cập nhật cơ sở dữ liệu thất bại sau khi kho đã hoàn tất, xử lý như ca cần đối soát; không xóa đối tượng đã tạo theo một phản xạ cleanup chung.

Không retry toàn bộ job một cách mù quáng. Dùng mã thao tác riêng, kiểm tra trạng thái cũ và xác định rõ job được phép tiếp tục phiên hay phải hủy rồi bắt đầu phiên mới. Nếu hỗ trợ tiếp tục, phải bảo đảm nguồn vẫn cùng nội dung, số phần và mã xác nhận thuộc đúng phiên.

### Chặng nhận tệp HTTP

Giới hạn body ở proxy, framework và lớp đọc của ứng dụng phải phối hợp. Giới hạn ở proxy không thay thế giới hạn thực đọc khi các tác vụ nội bộ cũng gọi hàm tải. Không lấy tên tệp từ khách làm đường dẫn đĩa hoặc khóa ghi đè tùy ý; ứng dụng tạo khóa đích và kiểm tra quyền trên phạm vi kho được cấp.

Quyết định rõ khi khách ngắt kết nối:

- Nếu lần tải gắn với request, truyền tín hiệu hủy xuống tầng đọc và tầng tải, rồi cleanup phiên đã biết.
- Nếu đã chấp nhận tác vụ nền độc lập, trả mã job và tiếp tục theo chính sách đã công bố. Không vừa tiếp tục ở nền vừa báo chắc chắn rằng tải đã bị hủy.

### Không chặn event loop

Một hàm đồng bộ như `upload_multipart()` không được gọi trực tiếp trong đường xử lý ASGI bất đồng bộ nếu có I/O chặn. Dùng client bất đồng bộ tương thích hoặc một nhóm worker/thread được giới hạn. Đưa vào thread không làm thao tác đang chạy tự biến mất khi coroutine bị hủy; thread vẫn có thể tiếp tục gửi dữ liệu. Cần tín hiệu hủy hợp tác, thời hạn ở transport và theo dõi kết quả của công việc đó.

Với client async, cleanup có thể cần được bảo vệ khỏi tín hiệu hủy đã phát ra, nhưng phải có timeout riêng. Chỉ bảo vệ đoạn dọn ngắn và có giới hạn, không bảo vệ toàn bộ upload khỏi hủy. Với multipart song song, dừng việc tạo part mới, hủy/chờ các request đang chạy trong ngân sách cho phép, rồi mới thực hiện quy trình abort theo hợp đồng của kho. Nếu request tải part còn chạy, không mặc định một lệnh abort vừa trả về đã xử lý mọi cuộc đua.

## 8. Retry, vận hành và tiêu chí chấp nhận

### Retry có chọn lọc

Chỉ retry lỗi tạm thời mà SDK hoặc hợp đồng API cho phép. Lỗi quyền, cấu hình, dữ liệu đầu vào quá lớn hoặc tín hiệu hủy không phải lý do retry. Khi retry một part, dùng đúng upload ID, số part và cùng dãy byte; cập nhật mã xác nhận từ lần được kho xác nhận, không thêm hai mục cho cùng một số part.

Giới hạn số lần thử và thời gian backoff; backoff có thể có jitter để nhiều worker không cùng gửi lại. Tính cả retry mặc định của SDK vào ngân sách, tránh một vòng retry của ứng dụng bao ngoài nhiều vòng retry ngầm. Nếu nguồn không thể phát lại, đừng retry một phần body đã bị tiêu thụ như thể nó còn nguyên.

### Cleanup hai lớp

- **Trong tiến trình:** best-effort abort khi biết phiên và chưa bắt đầu hoàn tất; giữ nguyên lỗi gốc, ghi nhận kết quả dọn.
- **Ngoài tiến trình:** tác vụ đối soát và chính sách dọn multipart quá hạn, nếu nhà cung cấp hỗ trợ. Tuổi dọn phải dài hơn thời gian upload hợp lệ tối đa để không hủy nhầm phiên đang hoạt động.

Giới hạn quyền truy cập cho phần việc cần làm, bao gồm quyền abort nếu thiết kế cần. Nếu quyền tải được cấp nhưng quyền hủy bị thiếu, hệ thống có thể liên tục tạo phần dở mà không dọn được.

### Quan sát mà không lộ dữ liệu

Nên có log theo mã tác vụ với giai đoạn đang chạy, số part, tổng byte đã được xác nhận, loại timeout, số lần thử, kết quả abort và trạng thái cần đối soát. Phân biệt byte đã đọc với byte đã được kho xác nhận; chúng không luôn bằng nhau. Theo dõi số phiên dở, tỷ lệ cleanup lỗi, thời gian tải và bộ nhớ theo mức đồng thời thực tế.

Không ghi body, thông tin xác thực hoặc URL ký sẵn vào log. Upload ID và khóa đối tượng cũng nên chỉ xuất hiện trong nơi có kiểm soát truy cập nếu chúng tiết lộ thông tin nội bộ.

Một triển khai đạt yêu cầu khi có thể trả lời rõ:

- Tệp lớn hơn RAM vẫn đi qua đường đọc có giới hạn, kể cả khi kho chậm không?
- Tổng bộ nhớ có bị chặn khi nhiều request và nhiều process cùng chạy không?
- Deadline có bao gồm retry, đọc nguồn và hoàn tất; transport có thật sự thực thi timeout không?
- Lỗi trước hoàn tất có gọi abort với ngân sách riêng, đồng thời giữ nguyên lỗi gốc không?
- Mất phản hồi tạo phiên hoặc hoàn tất có được biểu diễn là cần đối soát thay vì suy đoán thành công/thất bại không?
- Process chết có để lại một đường dọn phiên dở và khôi phục trạng thái nghiệp vụ không?

Cốt lõi là ba cam kết độc lập: **đọc có giới hạn, chờ có thời hạn, và quản lý vòng đời có trạng thái**. Chỉ có cả ba thì một ứng dụng Python mới tải tệp ổn định từ CLI, worker nền đến dịch vụ web.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Dùng `source.read()` không truyền kích thước, hoặc `list(chunks)` trước khi tải | Nguồn được đọc hết trước khi kho nhận; RAM tăng theo kích thước tệp, mất backpressure | Đọc có `read(n)`, giới hạn hàng đợi và đồng thời; gửi rồi giải phóng từng body trước lần đọc tiếp |
| Coi mọi lần `read(n)` ngắn là EOF, gửi ngay một part giữa quá nhỏ | Stream được phép trả ít byte hơn yêu cầu; multipart thật có thể từ chối hoặc tạo bố cục part ngoài dự kiến | Ghép các lần đọc tới đủ `part_size` hoặc nhận `b""`; kiểm thử nguồn chỉ trả tối đa vài byte mỗi lần |
| Chỉ đặt connect timeout, hoặc đặt lại deadline ở mỗi retry | Kết nối đã mở vẫn có thể chờ I/O lâu; retry lặp lại làm tổng thời gian vượt cam kết | Dùng một deadline monotonic cho cả lần tải, truyền ngân sách còn lại vào transport và chặn số lần thử lẫn backoff |
| Gọi abort bằng token đã hủy hoặc ném lỗi abort đè lỗi upload | Cleanup bị bỏ qua ngay lập tức, hoặc người vận hành mất nguyên nhân gốc và tưởng phiên đã sạch | Dành timeout cleanup riêng, bắt lỗi dọn để thêm ghi chú rồi ném lại lỗi gốc; lưu yêu cầu dọn lại nếu chưa xác nhận |
| Timeout ở complete rồi báo chắc chắn thất bại, tự upload lại vào khóa chung | Kho có thể đã commit; tải lại hay xóa bù có thể tạo trùng hoặc đụng dữ liệu hợp lệ | Lưu trạng thái cần đối soát và định danh lần tải; kiểm tra khóa riêng, kích thước, checksum và metadata trước quyết định tiếp theo |
| Retry part bằng cách đọc tiếp từ nguồn thay vì phát lại body cũ | Nguồn đã tiến vị trí nên cùng số part nhận nội dung khác; receipt cuối không còn mô tả dữ liệu dự định gửi | Giữ body bất biến của part đang thử, dùng cùng phiên và số part, thay receipt tương ứng sau xác nhận; chỉ đọc tiếp khi đã thành công |
| Gọi SDK đồng bộ trong event loop rồi cho rằng hủy coroutine đã dừng mạng | I/O chặn toàn bộ event loop; thread được tách ra cũng có thể tiếp tục gửi sau khi coroutine bị hủy | Dùng client async phù hợp hoặc nhóm thread có giới hạn, phối hợp token hủy và timeout transport; chờ các request part dừng trước quy trình abort |

## Bài thực hành

1. **Lập ngân sách bộ nhớ.** Một tiến trình có nền bộ nhớ 40 MiB và giới hạn 96 MiB. Theo mô hình quy hoạch của bài tập, mỗi upload có hai part đang gửi, một part chờ, mỗi part 8 MiB, cộng 8 MiB bộ đệm/copy riêng. Bỏ qua phần tăng thêm khác trong phép tính này. Với ba upload đồng thời, tính tổng ngân sách; giữ nguyên cấu hình mỗi upload và tìm số upload đồng thời lớn nhất không vượt 96 MiB. Đầu ra là công thức, hai kết quả số và một lưu ý khi đem cấu hình đi đo thực tế.
2. **Ghép lần đọc ngắn và chặn byte vượt hạn mức.** Viết một nguồn nhị phân bọc `BytesIO`, mỗi `read(n)` trả tối đa ba byte. Dùng một `MockStore` mới cho mỗi ca, `part_size=8`, `max_bytes=16`, `max_parts=8`, ngân sách thời gian như mặc định. Kiểm tra ba đầu vào độc lập: `b"abcdefghijklmnop"`, `b"abcdefghijklmnopq"` và `b""`. Đầu ra là fixture cùng bảng gồm số byte đã gửi, kết quả/loại lỗi, `completed` và `abort_calls`; không được gửi byte thứ 17.
3. **Giới hạn số part và lỗi dọn.** Dùng đầu vào `b"abcdefghijklmnopqrst"`, `part_size=8`, `max_bytes=40`, `max_parts=2` và kho `MockStore(fail_abort=True)`. Viết fixture chứng minh hàm không gửi part thứ ba, không gọi complete, lỗi chính vẫn là `TooManyParts` và lỗi abort chỉ được ghi chú. Đầu ra gồm các assertion về receipt, trạng thái kho, số lần abort và một bản ghi tác vụ giả chỉ chứa định danh giả, trạng thái cần dọn lại, loại lỗi chính, loại lỗi cleanup, không chứa body.
4. **Thiết kế đối soát sau mất phản hồi.** Một job giả `job-demo-07` tải 20 byte thông thường vào khóa riêng `demo/job-demo-07`, lưu định danh lần tải trong metadata và checksum mong đợi. Kho có thể đã hoàn tất nhưng ứng dụng nhận timeout ở complete, trong khi cập nhật trạng thái nghiệp vụ chưa thực hiện. Không gọi mạng thật. Viết bảng quyết định cho ba kết quả quan sát từ adapter giả: đối tượng khớp toàn bộ bằng chứng, đối tượng tồn tại nhưng sai định danh, hoặc đối tượng chưa thấy trong lần kiểm tra đầu. Đầu ra phải nêu trạng thái job, hành động tiếp theo và điều kiện được công bố thành công cho từng dòng; bao gồm trường hợp kho đã xác nhận nhưng ghi cơ sở dữ liệu vẫn thất bại.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Mỗi upload cần `(2 + 1) × 8 + 8 = 32 MiB` theo giả định đề. Ba upload cần `40 + 3 × 32 = 136 MiB`, vượt hạn mức 40 MiB. Số upload lớn nhất là `floor((96 - 40) / 32) = 1`; khi đó ngân sách là 72 MiB, còn hai upload cần 104 MiB. Đây là mô hình quy hoạch, không phải bằng chứng về RSS: phải đo thêm bộ nhớ transport, cấp phát tạm và đỉnh sử dụng ở tải chậm, rồi dự phòng dung lượng.
2. Nguồn đọc ngắn có thể được cài đặt như sau; ghép với các định nghĩa sản phẩm mẫu để viết fixture cho từng ca:

   ```python
   class ShortReader(BytesIO):
       def read(self, n: int = -1) -> bytes:
           if n < 0:
               raise AssertionError("Không được đọc không giới hạn")
           return super().read(min(n, 3))
   ```

   | Đầu vào | Byte đã gửi trước kết quả | Kết quả | `completed` | `abort_calls` |
   | --- | --- | --- | --- | --- |
   | 16 byte | 16, thành hai part 8 byte | `mock-object-1` | `True` | 0 |
   | 17 byte | 16, không gửi byte vượt hạn mức | `UploadTooLarge` | `False` | 1 |
   | Rỗng | 0, chưa tạo phiên | `ValueError` | `False` | 0 |

   Ở ca vượt hạn mức, abort thành công xóa `store.parts`, nên không thể dùng danh sách sau cleanup để suy ra số byte từng gửi. Dùng subclass mock ghi lại kích thước mỗi lời gọi `upload_part` vào danh sách số nguyên riêng, không giữ body. Lần đọc ngắn được ghép lại nên không sinh các part giữa 3 byte. Ca rỗng bị từ chối trước create vì mẫu dành tệp rỗng cho đường PUT riêng.
3. Hai receipt trước lỗi có kích thước `[8, 8]`. Hàm đọc được body cuối 4 byte nhưng kiểm tra `number > max_parts` chặn nó trước `upload_part`; vì vậy chưa từng gọi complete. Các assertion cốt lõi có thể viết như sau:

   ```python
   store = MockStore(fail_abort=True)
   with BytesIO(b"abcdefghijklmnopqrst") as source:
       try:
           upload_multipart(source, store, max_parts=2)
       except TooManyParts as error:
           assert any("OSError" in note for note in error.__notes__)
       else:
           raise AssertionError("Phải giữ lỗi giới hạn số part")
   assert [part.size for part in store.parts] == [8, 8]
   assert store.abort_calls == 1
   assert store.active and not store.completed
   ```

   Bản ghi giả phù hợp là `{"job_id": "job-demo-03", "state": "cleanup_pending", "primary_error": "TooManyParts", "cleanup_error": "OSError"}`. Không báo đã sạch vì abort đã lỗi; lưu trạng thái này cho bộ dọn ngoài tiến trình. Việc giữ loại lỗi gốc giúp phân biệt giới hạn cấu hình với lỗi truyền mạng.
4. Bảng quyết định nên giữ trạng thái không chắc chắn cho tới khi đủ bằng chứng, không dùng việc “có một đối tượng cùng tên” làm xác nhận:

   | Quan sát từ adapter giả | Trạng thái job và hành động tiếp theo | Điều kiện công bố thành công |
   | --- | --- | --- |
   | Đúng khóa riêng, định danh lần tải, kích thước và checksum | Chuyển sang xác nhận lưu trữ; cập nhật tham chiếu nghiệp vụ có thể thử lại an toàn | Chỉ khi cập nhật nghiệp vụ đã được xác nhận; nếu ghi DB lỗi, giữ `publication_pending`, đối soát/thử lại ghi DB, không tải lại tệp |
   | Tồn tại nhưng sai định danh | Giữ `reconcile_conflict`, chặn xuất bản và yêu cầu kiểm tra xung đột | Chưa đủ điều kiện; không xóa hay ghi đè đối tượng quan sát được |
   | Chưa thấy ở lần kiểm tra đầu | Giữ `reconcile_pending`, kiểm tra lại có giới hạn theo hợp đồng kho và xem trạng thái phiên | Chưa đủ điều kiện; một quan sát âm tính chưa chứng minh complete thất bại, không tự tạo job trùng |

   Mọi lần chuyển trạng thái dùng cùng `job-demo-07` và thao tác cập nhật nghiệp vụ có tính lặp an toàn. Nếu hết ngân sách đối soát vẫn chưa xác định kết quả, giữ tác vụ để xử lý tiếp thay vì đổi sang thành công hoặc thất bại chắc chắn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nhận form theo luồng tại web framework chưa chứng minh ứng dụng tải lên kho theo luồng?
2. Connect timeout, read timeout và deadline toàn lần tải khác nhau ở phạm vi nào?
3. Khi kho nhận chậm, backpressure đúng phải ảnh hưởng thế nào đến nguồn và hàng đợi?
4. Tại sao retry một part phải giữ nguyên upload ID, số part và dãy byte, nhưng cập nhật receipt sau xác nhận?
5. Vì sao ETag hoặc token xác nhận part không mặc nhiên là checksum nội dung đối tượng cuối?
6. Vì sao vẫn cần cleanup ngoài tiến trình dù mã đã có `finally` và abort có timeout riêng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Hai chặng có bộ đệm và thư viện riêng. Framework có thể đọc từng khối nhưng mã chuyển tiếp lại gọi `read()` toàn bộ hoặc SDK xếp hàng không giới hạn; phải kiểm tra xuyên suốt từ nguồn đến transport.
2. Connect timeout giới hạn thiết lập kết nối theo thư viện; read timeout giới hạn chờ đọc/I/O theo ngữ nghĩa transport, không nhất thiết giới hạn toàn response. Deadline bao cả đọc nguồn, gửi, retry, backoff và complete; các timeout thao tác phải nằm trong ngân sách còn lại.
3. Khi đầu ra chậm, ứng dụng phải tạm ngừng lấy dữ liệu mới sau khi đạt số part đang xử lý và hàng đợi cho phép. Nếu nguồn vẫn bị đọc tới EOF trong lúc kho chậm, bộ nhớ hoặc đĩa tạm đang gánh một hàng đợi chưa được kiểm soát.
4. Ba thông tin đầu giữ ý nghĩa “thử lại cùng một phần của cùng lần tải”, tránh thay nội dung ở một vị trí. Receipt phải phản ánh đúng lần được kho xác nhận và mỗi số part chỉ xuất hiện một lần trong danh sách complete; lưu receipt cũ có thể khiến yêu cầu hoàn tất không khớp.
5. Ý nghĩa token và ETag tùy nhà cung cấp, thuật toán checksum và chế độ tải. Chúng có thể chỉ là định danh xác nhận, không phải hàm băm toàn bộ nội dung; muốn xác minh tính toàn vẹn phải dùng cơ chế checksum được kho công bố và so đúng phạm vi.
6. Dừng cưỡng bức process, mất máy hoặc mất phản hồi create có thể bỏ qua cleanup trong mã hoặc khiến ứng dụng không biết upload ID. Chính sách dọn phiên quá hạn và tác vụ đối soát bền vững xử lý các khoảng trống này; chúng không thay thế cleanup tức thời khi tiến trình còn hoạt động.

</details>

## Checklist trước khi xuất bản

- [ ] Đường đọc luôn truyền kích thước hữu hạn, ghép lần đọc ngắn và kiểm đếm byte thực tế trước khi gửi khối vượt hạn mức.
- [ ] Fixture xác minh riêng nguồn rỗng, nguồn đúng hạn mức, vượt một byte và vượt số part; không gửi body vượt giới hạn.
- [ ] Kích thước part, số part và kích thước đối tượng đã đối chiếu với hợp đồng kho thật, không dùng giá trị vài byte của mock cho sản phẩm.
- [ ] Giới hạn upload đồng thời, số part đang gửi, hàng đợi và đĩa tạm đã được đặt; đo đỉnh RSS với kho chậm và đủ số process triển khai.
- [ ] Deadline dùng đồng hồ monotonic và bao gồm đọc nguồn, retry, backoff, complete; transport và nguồn có thể chặn có thời hạn thực thi riêng.
- [ ] Abort trước complete có ngân sách độc lập với token hủy và deadline tải; lỗi dọn không thay loại lỗi gốc và tạo trạng thái cần dọn lại.
- [ ] Mất phản hồi create hoặc complete có trạng thái đối soát, định danh lần tải và khóa đích riêng; không tự xóa hay tải lại vào khóa chung.
- [ ] Retry giữ nguyên byte của part, có giới hạn số lần và thời gian; đã tính cả retry bên trong SDK và khả năng phát lại nguồn.
- [ ] Tín hiệu hủy truyền tới tầng thực thi; trong ASGI không có I/O đồng bộ chặn event loop và không bỏ mặc thread/request part đang chạy.
- [ ] Có quyền abort cần thiết, chính sách dọn phiên quá hạn và cơ chế khôi phục tác vụ sau khi process chết; tuổi dọn không cắt ngang upload hợp lệ.
- [ ] Log phân biệt byte đã đọc với byte đã xác nhận, ghi kết quả cleanup/đối soát nhưng không ghi body, thông tin xác thực hoặc URL ký sẵn.
- [ ] Thành công nghiệp vụ chỉ được công bố sau xác nhận kho và cập nhật trạng thái nghiệp vụ; ghi DB lỗi sau commit không dẫn tới xóa đối tượng hay tải lại mù quáng.

## Tài liệu tham khảo

- [Python: thư viện `io`](https://docs.python.org/3/library/io.html) — Tra cứu hợp đồng luồng nhị phân, `read(size)`, đọc ngắn và vòng đời file object để thiết kế bộ đọc có giới hạn.
- [Python: `time.monotonic()`](https://docs.python.org/3/library/time.html#time.monotonic) — Tra cứu đồng hồ không lùi do chỉnh giờ hệ thống, phù hợp đo deadline trong một tiến trình.
- [Amazon S3: Multipart upload overview](https://docs.aws.amazon.com/AmazonS3/latest/userguide/mpuoverview.html) — Tra cứu vòng đời create/upload/complete/abort, danh sách part và lưu ý khi hủy phiên; các chi tiết này phải đối chiếu lại nếu dùng nhà cung cấp khác.
- [Boto3: File transfer configuration](https://boto3.amazonaws.com/v1/documentation/api/latest/guide/s3.html) — Tra cứu cấu hình ngưỡng multipart, kích thước khối và mức đồng thời của bộ quản lý truyền tệp S3 trước khi thay mock bằng SDK thật.
