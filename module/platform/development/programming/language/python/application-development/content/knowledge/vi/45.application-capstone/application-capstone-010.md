# Kiểm chứng adapter API ngoài hoặc lưu trữ đối tượng với quyền tối thiểu, timeout, deadline và retry

> **Trọng tâm bài học:** Đối chiếu adapter đọc đối tượng bằng hợp đồng quyền hữu hạn và ngân sách thời gian chung cho cả thao tác. **Nguyên tắc cốt lõi:** Từ chối quyền phải kết thúc ngay; chỉ lỗi tạm thời đã phân loại mới được thử lại trong cả giới hạn số lần lẫn deadline, không mở rộng quyền để tìm đường thành công.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt quyền đọc một đối tượng với quyền liệt kê, ghi và xóa bằng bộ ba chủ thể, hành động, tài nguyên.
- Phân biệt timeout của một lần thử với deadline của cả thao tác và chỉ ra nơi áp dụng từng giới hạn trong mã.
- Phân loại các kết quả thành kết thúc ngay hoặc được thử lại theo hợp đồng đã định.
- Tính số lần gọi và tổng thời gian, gồm cả khoảng chờ, cho các ca tổng hợp có biên timeout hoặc deadline.
- Lập bản ghi kết quả kỳ vọng tĩnh và nêu rõ điều mô hình trong bộ nhớ chưa chứng minh về hệ thống thật.

Trong đồ án ứng dụng Python, một lệnh CLI, một request web hoặc một tác vụ nền có thể cần đọc dữ liệu từ một hệ thống khác. Adapter là lớp chuyển hợp đồng của hệ thống đó thành giao diện nhỏ mà ứng dụng hiểu. Việc đọc thành công chưa đủ: adapter còn phải đọc đúng tài nguyên được phép, dừng khi hết ngân sách thời gian và không lặp lại lỗi bị từ chối quyền.

Bài này chọn **lưu trữ đối tượng giả lập do nhóm đồ án sở hữu**. Toàn bộ danh tính, tên tài nguyên, dữ liệu và thời gian đều tổng hợp trong bộ nhớ. Đây là bài đọc mã và đối chiếu kết quả tĩnh, không phải hướng dẫn kết nối dịch vụ thật. Không cài gói, chạy mã, chạy kiểm thử, dùng thông tin xác thực, gọi mạng hay thử quyền trên tài nguyên bên ngoài.

Kiến thức cần có là hàm, lớp, `dataclass`, cấu trúc điều khiển và phân lớp ứng dụng Python. Không cần tài khoản cloud hay thư viện HTTP. Các đoạn mã dưới đây tạo thành một ví dụ Python 3.10+ khi đọc theo thứ tự, nhưng bài học không yêu cầu thực thi chúng.

## 1. Đặt adapter ở đúng ranh giới

Giả sử ứng dụng tạo trang tóm tắt từ một báo cáo tổng hợp. Đường đi của một thao tác là:

```mermaid
flowchart TD
    CLI["Lệnh CLI"] --> SERVICE["Dịch vụ đọc báo cáo: deadline và retry"]
    WEB["Endpoint web"] --> SERVICE
    JOB["Tác vụ nền"] --> SERVICE
    SERVICE --> ADAPTER["Adapter lưu trữ: hợp đồng nhỏ, một lần gọi"]
    ADAPTER --> STORE["Kho trong bộ nhớ: quyền, đối tượng, kịch bản độ trễ"]
```

Lớp nghiệp vụ không nên phụ thuộc trực tiếp vào tên exception của từng SDK. Nó cần biết các kết quả như thành công, bị từ chối, không tìm thấy, lỗi tạm thời hoặc hết thời gian. Ngược lại, không được giấu tất cả lỗi dưới một giá trị `None`: điều đó làm mất phân biệt giữa “không có báo cáo” và “không được phép đọc”.

Trong ví dụ, chỉ lớp dịch vụ quyết định retry. Kho giả lập luôn thực hiện đúng một lần gọi mô phỏng. Vì vậy, số lần thử quan sát được cũng là số lần gọi adapter, không có vòng retry ẩn bên trong.

## 2. Viết hợp đồng quyền trước hợp đồng độ tin cậy

Quyền tối thiểu có nghĩa là chỉ cho phép hành động cần thiết trên tài nguyên cần thiết, kèm điều kiện phù hợp. Đây cũng là cách tài liệu IAM mô tả least privilege. Bài học chỉ dùng nguyên tắc đó để thiết kế mô hình, không tạo hay thay đổi chính sách IAM thật. [Nguồn: IAM security best practices](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html).

### Bộ dữ kiện cố định

| Thành phần | Giá trị tổng hợp |
|---|---|
| Chủ thể ứng dụng | `report-reader-demo` |
| Hành động cần có | `GetObject` |
| Đối tượng cần đọc | `mem://capstone/reports/daily.csv` |
| Nội dung khi thành công | `b"rows=3\n"` |
| Đối tượng ngoài phạm vi để đối chiếu tĩnh | `mem://capstone/reports/other.csv` |
| Hành động không cần có | `PutObject`, `DeleteObject`, `ListBucket` |

`mem://` là nhãn nội bộ, không phải URL dịch vụ. Chuỗi chủ thể là định danh mô phỏng, không phải token, mật khẩu hay khóa truy cập.

Hợp đồng cho phép đúng một bộ ba:

```text
(report-reader-demo, GetObject, mem://capstone/reports/daily.csv)
```

Mọi bộ ba khác đều bị từ chối. Không có wildcard; không có danh tính dự phòng; không thử đổi tài nguyên khi bị từ chối. Ca âm sử dụng đúng các hằng đã biết trong bảng, không sinh tên tài nguyên hoặc tìm kiếm tài nguyên khác.

Tài liệu S3 phân biệt hành động, tài nguyên, chủ thể, điều kiện và hiệu lực cho phép/từ chối; quyền cấp đối tượng cũng khác quyền cấp bucket. Vì vậy, đọc được một đối tượng không chứng minh có quyền liệt kê bucket, và cũng không cần cấp quyền liệt kê để mô hình này đọc khóa đã biết. [Nguồn: Policies and permissions in Amazon S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-policy-language-overview.html).

**Giới hạn quan trọng:** tập bộ ba trong ví dụ là cơ chế quyền của kho giả lập. Nó không mô phỏng đầy đủ hợp nhất nhiều chính sách, explicit deny, điều kiện mã hóa, quyền khóa mã hóa hay quyền liên tài khoản của nhà cung cấp. Không lấy kết quả của mô hình làm bằng chứng IAM triển khai thực tế đã đúng.

## 3. Phân biệt timeout, deadline và số lần thử

### Timeout cho một lần thử

Timeout giới hạn một khoảng chờ cụ thể. Với thư viện HTTP thật, tên gọi cần được đọc đúng: chẳng hạn HTTPX có connect, read, write và pool timeout; read timeout là giới hạn chờ một phần dữ liệu, không tự mang nghĩa deadline toàn bộ phản hồi. [Nguồn: HTTPX timeouts](https://www.python-httpx.org/advanced/timeouts/).

Trong mô hình này, `ATTEMPT_MS = 180` là **trần thời gian mô phỏng của cả một lần gọi**, không phải cấu hình HTTPX hoặc SDK. Adapter giả lập chủ động cắt độ trễ tại trần này. Không suy ra rằng truyền một tham số timeout cho thư viện bất kỳ sẽ có cùng tác dụng.

### Deadline cho cả thao tác

Deadline là mốc cuối cùng của toàn bộ thao tác, bao gồm lần đầu, thời gian chờ và các lần thử lại:

```text
deadline = thời_điểm_bắt_đầu + 600 ms
remaining = deadline - thời_điểm_hiện_tại
attempt_timeout = min(180 ms, remaining)
```

Deadline chỉ được tính **một lần**, không đặt lại sau lỗi. Trước mỗi lần gọi và trước mỗi khoảng chờ đều phải xét phần thời gian còn lại. Quy ước của bài: kết quả đến đúng mốc deadline cũng không được nhận là thành công.

Đồng hồ mô phỏng chỉ tiến bằng số nguyên mili giây. Khi giải thích thiết kế ứng dụng thật, đồng hồ đo khoảng thời gian nên là loại monotonic; tài liệu Python nêu `time.monotonic()` không lùi và không bị thay đổi đồng hồ hệ thống tác động. Bài này không gọi đồng hồ thật. [Nguồn: Python time.monotonic](https://docs.python.org/3/library/time.html#time.monotonic).

### Retry có trần

Các hằng số được giữ nhỏ và cố định:

| Ràng buộc | Giá trị |
|---|---:|
| Ngân sách cả thao tác | 600 ms mô phỏng |
| Trần mỗi lần thử | 180 ms mô phỏng |
| Tổng số lần thử tối đa, kể cả lần đầu | 3 |
| Khoảng chờ sau lỗi lần 1 | 30 ms |
| Khoảng chờ sau lỗi lần 2 | 60 ms |

Nếu mọi lần đều dùng hết 180 ms thì `3 × 180 + 30 + 60 = 630 ms`, vượt ngân sách 600 ms. Do đó không thể chỉ đếm số lần thử. Sau hai lần hết timeout và hai khoảng chờ, đồng hồ đã ở `450 ms`; lần thứ ba chỉ được nhận `150 ms`.

AWS Builders' Library giải thích retry có thể khuếch đại tải, cần giới hạn và backoff; lỗi hoặc timeout của thao tác có tác dụng phụ không chứng minh thao tác chưa xảy ra. Ví dụ này chỉ đọc dữ liệu tổng hợp, không tự mở rộng retry sang ghi dữ liệu. Khoảng chờ cố định giúp đối chiếu bằng tay; đây không phải chính sách jitter dành cho nhiều client thật. [Nguồn: Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/).

## 4. Quyết định kết thúc hay thử lại

| Kết quả trong mô hình | Quyết định | Lý do theo hợp đồng của bài |
|---|---|---|
| `ok` | Trả dữ liệu nếu chưa chạm deadline | Hoàn tất thao tác |
| `denied` | Kết thúc ngay | Chờ thêm không tạo ra quyền |
| `not_found` | Kết thúc ngay | Đối tượng không tồn tại trong bộ dữ kiện này |
| `invalid` | Kết thúc ngay | Dữ kiện hoặc yêu cầu không hợp lệ |
| `transient` | Có thể retry | Kịch bản xác định rõ đây là lỗi tạm thời |
| `timeout` | Có thể retry | Chỉ với thao tác đọc, còn lần thử và ngân sách |
| `deadline_budget` | Kết thúc | Đã hết hạn hoặc không đủ ngân sách cho khoảng chờ bắt buộc |
| `retry_exhausted` | Kết thúc | Đã dùng đủ ba lần thử |

`deadline_budget` có thể xuất hiện khi đồng hồ chưa đến 600 ms: nếu khoảng chờ tối thiểu trước lần sau không thể nằm trong phần ngân sách còn lại, thao tác kết thúc sớm thay vì chờ vô ích.

Trong một hợp đồng API khác, adapter có thể ánh xạ lỗi xác thực/phân quyền thành `denied`, hoặc một phản hồi giới hạn tốc độ thành `transient`. Nhưng việc ánh xạ phải được xác định trước theo tài liệu của API, không suy luận “mọi lỗi đều retry” hoặc “mọi lỗi máy chủ đều tạm thời”. Bài này không có cơ chế tự đổi thông tin xác thực hay tự tăng quyền sau lỗi từ chối.

Một trường `retry_after_ms` tổng hợp biểu thị khoảng chờ tối thiểu được yêu cầu cho lỗi tạm thời. Khoảng chờ thực tế là:

```text
wait = max(backoff của lần hiện tại, retry_after_ms)
```

Không rút ngắn yêu cầu chờ để ép một lần thử vào deadline. Nếu không đủ ngân sách, dừng. Không diễn giải `retry_after_ms` của lỗi `denied` vì kết quả đó vốn không được retry.

## 5. Sản phẩm mẫu: mô hình Python thuần bộ nhớ

Các đoạn dưới chỉ là nội dung minh họa để đọc, không phải lệnh cần thực thi. Không có import thư viện mạng, đọc biến môi trường, truy cập tệp, sleep thật hay địa chỉ đích bên ngoài.

**Kịch bản đầu-cuối:** Dịch vụ tóm tắt cần đọc đúng `KEY` dưới danh tính `APP`, hành động `READ`. Kho mới có nội dung `b"rows=3\n"`, đồng hồ bắt đầu ở 0; kịch bản gồm `Step(40, "transient")` rồi `Step(20, "ok")`. Dịch vụ dùng ngân sách 600 ms, tối đa ba lần gọi, mỗi lần không quá 180 ms. Lần đầu kết thúc sau 40 ms, chờ 30 ms rồi lần sau trả dữ liệu sau 20 ms, tổng cộng 90 ms.

**Sản phẩm đầu ra hoàn chỉnh** gồm ba khối mã liên tiếp bên dưới, bảng đối chiếu ở mục 6 và bản ghi ở mục 7. Với kịch bản trên, giá trị trả về kỳ vọng là `Report(kind="ok", attempts=2, elapsed_ms=90, data=b"rows=3\n")`, còn `store.calls=2`. Đây là suy luận tĩnh, không phải kết quả đã thực thi.

Bốn lựa chọn thiết kế cần bảo vệ khi nghiệm thu:

1. **Tập quyền hữu hạn, so khớp chính xác:** Chỉ bộ ba nghiệp vụ đã nêu được phép; thành công không cần đi kèm quyền liệt kê hay sửa dữ liệu.
2. **Đồng hồ và kịch bản trong bộ nhớ:** Các mốc thời gian tính lại được bằng tay, không phụ thuộc mạng hoặc chờ thật; vì thế bằng chứng cũng chỉ giới hạn ở mô hình.
3. **Một chủ sở hữu retry:** Dịch vụ quản lý deadline và tổng số lần gọi, adapter không retry ẩn; nhờ đó trần ba lần không bị nhân lên qua nhiều lớp.
4. **Kết quả có kiểu riêng:** `Reply` mô tả một lần gọi, còn `Report` mô tả cả thao tác; phân biệt lỗi kết thúc với lỗi tạm thời và không mang dữ liệu ở nhánh thất bại.

**Nhánh ngoại lệ:** Nếu thay riêng kịch bản bằng `Step(10, "denied")` rồi `Step(20, "ok")`, kết quả kỳ vọng là `Report(kind="denied", attempts=1, elapsed_ms=10, data=b"")`. Bước thành công còn lại không được dùng, không đổi chủ thể hoặc khóa để tiếp tục. Biên hết ngân sách cũng phải được đối chiếu độc lập qua B1 và B2 ở mục 6.

### Kiểu dữ liệu và đồng hồ ảo

```python
from collections import deque
from dataclasses import dataclass

APP = "report-reader-demo"
READ = "GetObject"
KEY = "mem://capstone/reports/daily.csv"
OTHER = "mem://capstone/reports/other.csv"

TOTAL_MS = 600
ATTEMPT_MS = 180
MAX_ATTEMPTS = 3
BACKOFF_MS = (30, 60)


@dataclass
class VirtualClock:
    now_ms: int = 0

    def advance(self, duration_ms: int) -> None:
        if duration_ms < 0:
            raise ValueError("negative virtual duration")
        self.now_ms += duration_ms


@dataclass(frozen=True)
class Step:
    latency_ms: int
    kind: str
    retry_after_ms: int = 0

    def __post_init__(self) -> None:
        if self.latency_ms < 0 or self.retry_after_ms < 0:
            raise ValueError("negative fixture value")
        if self.kind not in {"ok", "transient", "denied", "invalid"}:
            raise ValueError("unknown fixture outcome")


@dataclass(frozen=True)
class Reply:
    kind: str
    data: bytes = b""
    retry_after_ms: int = 0


@dataclass(frozen=True)
class Report:
    kind: str
    attempts: int
    elapsed_ms: int
    data: bytes = b""
```

`Step` mô tả một kết quả đã định trước, không phải kết quả quan sát từ mạng. Các lỗi `ValueError` là lỗi bộ dữ kiện minh họa; lớp điều phối không bắt chúng để retry. Nhờ đó, một cấu hình sai không bị che thành “dịch vụ chập chờn”.

### Kho giả lập thực hiện đúng một lần gọi

```python
class MemoryStore:
    def __init__(
        self,
        clock: VirtualClock,
        steps: tuple[Step, ...],
        present: bool = True,
    ) -> None:
        self.clock = clock
        self.calls = 0
        self._allowed = frozenset({(APP, READ, KEY)})
        self._objects = {KEY: b"rows=3\n"} if present else {}
        self._steps = deque(steps)

    def call(
        self,
        principal: str,
        action: str,
        key: str,
        timeout_ms: int,
    ) -> Reply:
        if not 0 < timeout_ms <= ATTEMPT_MS:
            raise ValueError("invalid simulated timeout")
        self.calls += 1

        # Từ chối trước khi đọc dữ liệu hay tiêu thụ kịch bản.
        if (principal, action, key) not in self._allowed:
            return Reply("denied")
        if key not in self._objects:
            return Reply("not_found")
        if not self._steps:
            raise ValueError("fixture exhausted")

        step = self._steps.popleft()
        if step.latency_ms >= timeout_ms:
            self.clock.advance(timeout_ms)
            return Reply("timeout")

        self.clock.advance(step.latency_ms)
        if step.kind == "ok":
            return Reply("ok", data=self._objects[key])
        return Reply(step.kind, retry_after_ms=step.retry_after_ms)
```

Điểm cần đọc kỹ:

- Bộ ba quyền phải khớp hoàn toàn trước khi kho tìm dữ liệu. Ca bị từ chối không nhận nội dung đối tượng.
- `calls` đếm số lần đi vào adapter, kể cả lần bị từ chối; nó không phải số request mạng vì không có request mạng.
- Từ chối bởi tập quyền và không tìm thấy được mô hình hóa với độ trễ bằng 0. Đây là đơn giản hóa dữ kiện, không phải đặc điểm của dịch vụ thật.
- Kịch bản có độ trễ bằng hoặc lớn hơn timeout trở thành `timeout`; không trả nội dung thành công sau khi đã chạm trần.
- Kịch bản `denied` ở bước sau mô phỏng việc lớp lưu trữ vẫn có thể từ chối dù kiểm tra bộ ba tại chỗ đã khớp. Kết quả đó cũng là lỗi kết thúc, không được retry.
- Việc cắt thời gian nằm trong chính `MemoryStore`. Một vòng lặp ở ngoài không thể tự ngắt một lời gọi đồng bộ thật đang chặn nếu thư viện bên dưới không hỗ trợ giới hạn tương ứng.

### Điều phối deadline và retry

```python
def read_report(
    store: MemoryStore,
    principal: str = APP,
    action: str = READ,
    key: str = KEY,
) -> Report:
    clock = store.clock
    started_ms = clock.now_ms
    deadline_ms = started_ms + TOTAL_MS
    attempts = 0

    def finish(kind: str, data: bytes = b"") -> Report:
        return Report(kind, attempts, clock.now_ms - started_ms, data)

    while attempts < MAX_ATTEMPTS:
        remaining_ms = deadline_ms - clock.now_ms
        if remaining_ms <= 0:
            return finish("deadline_budget")

        attempts += 1
        reply = store.call(
            principal,
            action,
            key,
            timeout_ms=min(ATTEMPT_MS, remaining_ms),
        )

        # Không nhận thành công tại hoặc sau deadline.
        if clock.now_ms >= deadline_ms:
            return finish("deadline_budget")
        if reply.kind == "ok":
            return finish("ok", reply.data)
        if reply.kind not in {"transient", "timeout"}:
            return finish(reply.kind)
        if attempts == MAX_ATTEMPTS:
            return finish("retry_exhausted")

        wait_ms = max(
            BACKOFF_MS[attempts - 1],
            reply.retry_after_ms,
        )
        remaining_ms = deadline_ms - clock.now_ms
        if wait_ms >= remaining_ms:
            return finish("deadline_budget")
        clock.advance(wait_ms)

    raise RuntimeError("unreachable with fixed attempt limits")
```

Các bất biến có thể kiểm tra bằng đọc mã:

1. `deadline_ms` không nằm trong vòng lặp nên không được gia hạn sau mỗi lỗi.
2. Mỗi vòng chỉ có một lời gọi adapter; tổng số lời gọi không vượt quá 3 cho một thao tác.
3. Timeout truyền xuống không vượt 180 ms hoặc phần ngân sách còn lại.
4. Chỉ `transient` và `timeout` đi đến nhánh tính khoảng chờ.
5. `denied` kết thúc trước nhánh backoff; không có lần thử lại, đổi chủ thể hoặc đổi khóa.
6. Không chờ sau lần thử cuối; không chờ nếu khoảng chờ chiếm hết ngân sách còn lại.
7. Mọi kết quả thất bại đều có `data=b""`.

## 6. Bảng kết quả kỳ vọng tĩnh

Mỗi dòng dưới là một ca độc lập: đồng hồ mới ở 0, kho mới, `calls=0`, không kế thừa thời gian hay bước kịch bản từ dòng khác. Trừ khi ghi khác, chủ thể là `APP`, hành động là `READ`, khóa là `KEY`, và đối tượng tồn tại.

Ký hiệu `20/ok` nghĩa là `Step(20, "ok")`; `20/transient/100` có thêm `retry_after_ms=100`. `∅` là tuple bước rỗng. Bảng là kết quả suy luận từ mã, **không phải nhật ký đã chạy kiểm thử**.

| Ca | Dữ kiện khác mặc định; các bước | Kết quả | Số lần gọi | Thời gian ảo |
|---|---|---|---:|---:|
| A1 | `20/ok` | `ok`, dữ liệu `b"rows=3\n"` | 1 | 20 ms |
| D1 | `action="PutObject"`; `∅` | `denied`, không dữ liệu | 1 | 0 ms |
| D2 | `action="DeleteObject"`; `∅` | `denied`, không dữ liệu | 1 | 0 ms |
| D3 | `action="ListBucket"`, `key="mem://capstone"`; `∅` | `denied`, không dữ liệu | 1 | 0 ms |
| D4 | `key=OTHER`; `∅` | `denied`, không dữ liệu | 1 | 0 ms |
| D5 | `principal=""`; `∅` | `denied`, không dữ liệu | 1 | 0 ms |
| D6 | `10/denied`, rồi `20/ok` | `denied`; bước thứ hai không dùng | 1 | 10 ms |
| E1 | `present=False`; `∅` | `not_found` | 1 | 0 ms |
| E2 | `10/invalid`, rồi `20/ok` | `invalid`; bước thứ hai không dùng | 1 | 10 ms |
| R1 | `40/transient`, `20/ok` | `ok` | 2 | 90 ms |
| R2 | `999/ok`, `20/ok` | `ok`; lần đầu thành `timeout` | 2 | 230 ms |
| R3 | Ba bước `50/transient` | `retry_exhausted` | 3 | 240 ms |
| R4 | `20/transient/100`, `20/ok` | `ok`, tôn trọng chờ 100 ms | 2 | 140 ms |
| B1 | Ba bước `999/ok` | `deadline_budget`, không dữ liệu | 3 | 600 ms |
| B2 | `20/transient/580`, rồi `20/ok` | `deadline_budget`; không chờ, không gọi lần hai | 1 | 20 ms |

### Đối chiếu từng bước hai ca quan trọng

**D6: từ chối không trở thành lỗi tạm thời.** Bộ ba mặc định khớp quyền; kho trả `denied` sau 10 ms. Điều phối xét deadline, thấy chưa hết hạn, rồi nhận ra `denied` không thuộc tập được retry. Nó trả ngay, dù bộ dữ kiện còn một bước thành công. Thêm bước thành công vào kịch bản không phải lý do để bỏ qua từ chối.

**B1: deadline thắng số lần thử.** Diễn biến thời gian là:

```text
Lần 1: 0   -> 180  timeout; chờ 30  -> 210
Lần 2: 210 -> 390  timeout; chờ 60  -> 450
Lần 3: 450 -> 600  timeout với trần còn lại 150
Kết quả: deadline_budget; không có lần 4
```

Ca B2 khác B1: sau 20 ms, còn 580 ms nhưng phải chờ ít nhất 580 ms. Chờ như vậy sẽ không để lại thời gian cho lần thử mới, nên kết thúc tại 20 ms. Đây là dừng sớm theo ngân sách, không phải cố tình bỏ qua yêu cầu chờ.

## 7. Bằng chứng phù hợp cho đồ án

Một hồ sơ kiểm chứng nhỏ nên ghi lại hợp đồng, đầu vào tổng hợp, kết quả kỳ vọng và giới hạn của bằng chứng. Với bài này, chỉ cần lập hồ sơ bằng đọc mã và tính thời gian; không tạo bằng chứng thực thi giả.

Có thể dùng cấu trúc bản ghi tổng hợp như sau để thảo luận:

```text
case_id=D6
operation=read_report
resource_alias=daily_report_demo
outcome=denied
attempts=1
elapsed_ms=10
retry_count=0
remaining_script_steps=1
```

Đây là ví dụ định dạng, không phải log phát sinh từ một lần chạy. Trong một hệ thống thật, không nên đưa thông tin xác thực, nội dung báo cáo hoặc địa chỉ có chữ ký vào log. Tên tài nguyên trong bản ghi người dùng thấy cũng có thể cần thay bằng bí danh.

Các kết luận được phép rút ra từ bài:

- Thiết kế mô hình có nhánh cho phép và nhánh từ chối rõ ràng.
- Các đường retry đã được mô tả với giới hạn số lần và thời gian.
- Có ca đối chiếu lỗi kết thúc, lỗi tạm thời và yêu cầu chờ tối thiểu.

Các kết luận **chưa được chứng minh**:

- Chính sách quyền của một dịch vụ thật đã có hiệu lực như mong muốn.
- SDK thật không tự retry, không theo chuyển hướng hoặc không có độ trễ ngoài vùng timeout.
- Việc hủy thao tác thật luôn giải phóng kết nối, worker và tài nguyên đúng hạn.
- Hiệu năng, hành vi đồng thời hoặc độ bền của hệ thống triển khai đã đạt yêu cầu.

Bài không cung cấp quy trình để xác minh những điều trên bằng truy cập dịch vụ thật. Không thay kho giả lập bằng đích bên ngoài trong phạm vi bài học này.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa khi rà soát tĩnh |
|---|---|---|
| Dùng quyền mọi đối tượng hoặc thêm `ListBucket` chỉ để đọc `KEY` đã biết. | Nhầm nhu cầu tìm khóa với nhu cầu đọc; tập quyền rộng hơn yêu cầu nghiệp vụ. | Đối chiếu đúng bộ ba `(APP, READ, KEY)`; giữ D1–D5 là các ca từ chối, không thay bằng thao tác khám phá tài nguyên. |
| Cho `denied`, `not_found`, `invalid` vào nhánh retry. | Gộp mọi thất bại thành tạm thời; lời gọi thừa không tạo ra quyền hay sửa yêu cầu sai và có thể làm hết bộ dữ kiện. | Chỉ cho `transient`, `timeout` vào nhánh chờ; D6 và E2 phải kết thúc sau một lần dù còn bước thành công. |
| Đặt lại `deadline_ms` sau mỗi lỗi hoặc chỉ kiểm tra `attempts < 3`. | Giới hạn số lần bị nhầm với giới hạn thời gian; tổng trần là 630 ms, vượt 600 ms. | Tính deadline một lần ngoài vòng lặp; tính lại phần còn lại trước lời gọi, dùng trần 150 ms ở lần thứ ba của B1. |
| Xem timeout đọc của HTTPX là deadline toàn bộ thao tác. | Timeout từng giai đoạn không tự bao gồm toàn bộ phản hồi, backoff và các lần thử lại. | Ghi rõ nghĩa timeout theo tài liệu thư viện; trong bài chỉ dùng trần mô phỏng `min(180, remaining_ms)`, không suy ra cấu hình SDK thật. |
| Bỏ khoảng chờ khỏi phép tính hoặc rút ngắn `retry_after_ms` cho vừa deadline. | Sổ thời gian thiếu một khoản hoặc vi phạm chờ tối thiểu; kết quả báo thành công không còn đúng hợp đồng. | Cộng cả backoff; lấy `max(backoff, retry_after_ms)`. Nếu chờ chiếm hết phần còn lại như B2 thì dừng, không chờ và không gọi thêm. |
| Nhận `ok` khi độ trễ bằng timeout, hoặc khi đồng hồ chạm deadline. | Dùng điều kiện biên không nhất quán; cùng dữ kiện có thể bị báo vừa thành công vừa hết hạn. | Giữ `latency_ms >= timeout_ms` là `timeout` và mốc `now_ms >= deadline_ms` là `deadline_budget`; giải thích B1 theo quy ước này. |
| Đổi tên bảng kỳ vọng thành log đã chạy hoặc kết luận chính sách cloud thật đã đúng. | Nhầm suy luận từ mô hình với bằng chứng triển khai; hồ sơ nghiệm thu khẳng định vượt dữ liệu có sẵn. | Gắn nhãn “kỳ vọng tĩnh”, nêu giả định từng ca độc lập và liệt kê các giới hạn tại mục 7; không tạo bằng chứng thực thi giả. |

## Bài thực hành

Chỉ dùng các hằng và dữ kiện tổng hợp đã nêu; không thực thi mã hoặc gửi yêu cầu ra ngoài.

Mỗi bài là một tình huống độc lập với kho và đồng hồ mới ở 0; mặc định dùng `(APP, READ, KEY)` và đối tượng tồn tại.

1. **Tính ca phục hồi:** Cho hai bước `Step(100, "transient")` và `Step(40, "ok")`. Hãy viết kết quả, số lần gọi, dữ liệu trả về và biểu thức tính thời gian cuối cùng.
2. **Đối chiếu ca bị từ chối:** Dùng `principal=""` và một bước `Step(20, "ok")`. Hãy ghi kết quả, số lần gọi, thời gian, dữ liệu và số bước kịch bản còn lại; chỉ ra thứ tự kiểm tra khiến báo cáo không được đọc.
3. **Giải biên thời gian:** Cho ba bước `Step(180, "ok")`. Hãy lập ba dòng diễn biến gồm mốc bắt đầu, timeout truyền xuống, mốc kết thúc và khoảng chờ nếu có; kết luận kết quả cuối cùng theo quy ước biên của bài.
4. **Rà soát thiết kế sai:** Có đề xuất coi mọi kết quả trừ `ok` là được retry. Không sửa mã; từ các ca độc lập của bảng mục 6, hãy liệt kê mã ca bị đưa sai vào nhánh retry và nêu vì sao không được thêm bước kịch bản để che lỗi.
5. **Thiết kế hồ sơ yêu cầu hữu hạn:** Có đề xuất đọc thêm báo cáo tổng hợp `OTHER`, nhưng chủ thể và mục đích chưa được xác nhận. Hãy viết các thông tin còn thiếu cần xác nhận, tiêu chí chấp nhận cho ca được phép và ca bị từ chối trong mô hình, cùng quyết định tạm thời về tập quyền. Không sửa tập quyền hoặc thực hiện truy cập.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Hai lần gọi, `100 + 30 + 40 = 170 ms`, kết quả `ok`, dữ liệu `b"rows=3\n"`. Lỗi đầu là `transient`, nên được chờ 30 ms và thử lại; lần thứ hai hoàn tất trước deadline và trần mỗi lần.
2. Bộ ba quyền không khớp, nên trả `denied` trước khi lấy bước kịch bản. Chỉ một lần gọi, thời gian 0 ms, dữ liệu rỗng, bước vẫn còn.
3. Lần 1 bắt đầu 0, trần 180, kết thúc 180, chờ 30 đến 210 ms. Lần 2 bắt đầu 210, trần 180, kết thúc 390, chờ 60 đến 450 ms. Lần 3 bắt đầu 450, trần 150, kết thúc 600 ms, không chờ nữa. Độ trễ bằng timeout đã là timeout; lần cuối chạm deadline nên kết quả `deadline_budget`, ba lần gọi và dữ liệu rỗng, không phải `retry_exhausted` hay `ok`.
4. D1–D6 (`denied`), E1 (`not_found`), E2 (`invalid`) sẽ đi sai vào nhánh retry. Với một số ca, điều này còn làm hết bộ dữ kiện vì ca âm cố ý không cung cấp bước tiếp theo. Đó là dấu hiệu vi phạm thiết kế, không phải lý do thêm bước để hợp thức hóa retry; các lỗi này không nằm trong tập tạm thời của hợp đồng.
5. Cần xác nhận chính xác danh tính nào đọc báo cáo nào, mục đích nghiệp vụ, hành động nào thực sự cần và giới hạn truy cập tương ứng. Tiêu chí đề xuất: **Given** bộ ba đọc đã được phê duyệt trong mô hình và bước `20/ok`, **When** đối chiếu ca độc lập, **Then** kỳ vọng dữ liệu, một lần gọi, 20 ms; **Given** bộ ba chưa được cho phép, **Then** kỳ vọng `denied`, một lần gọi, 0 ms, dữ liệu rỗng và không tiêu thụ bước. Hiện giữ nguyên tập quyền, nên `OTHER` vẫn bị từ chối như D4. Chỉ mô tả tập quyền hữu hạn phù hợp sau khi yêu cầu được xác nhận, không tự cấp thêm ghi, xóa, liệt kê hay tài nguyên ngoài yêu cầu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao dịch vụ điều phối và adapter không nên cùng sở hữu vòng retry trong thiết kế này?
2. Quyền `GetObject` trên khóa đã biết có chứng minh hoặc đòi hỏi quyền `ListBucket` không? Vì sao?
3. Read timeout của HTTPX giới hạn điều gì, và vì sao không thay thế deadline của cả thao tác?
4. Khi đo khoảng thời gian, đồng hồ monotonic khác đồng hồ hệ thống có thể điều chỉnh ở điểm nào quan trọng?
5. Nếu kết quả `denied` mang `retry_after_ms=100`, trường này có làm kết quả được retry không? Vì sao?
6. Bảng kết quả kỳ vọng tĩnh và bằng chứng thực thi khác nhau thế nào? Hãy nêu hai kết luận về hệ thống thật mà bảng chưa chứng minh.

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Nếu mỗi lớp có vòng retry riêng thì số lần gọi thực tế có thể bị nhân lên, khiến trần ba lần của dịch vụ không còn phản ánh tổng số lần gọi. Một chủ sở hữu giúp tính deadline, backoff và số lần gọi trên cùng hợp đồng.
2. Không. Hai hành động có phạm vi quyền khác nhau; đọc đúng khóa đã biết không cần khám phá danh sách và cũng không chứng minh được phép liệt kê. Mô hình chỉ cấp đúng bộ ba đọc cần thiết.
3. Read timeout của HTTPX giới hạn thời gian chờ nhận một phần dữ liệu. Toàn bộ thao tác còn có các giai đoạn khác, nhiều phần dữ liệu, nhiều lần thử và khoảng chờ, nên cần phân biệt với deadline chung.
4. Đồng hồ monotonic không lùi và không bị cập nhật đồng hồ hệ thống làm đổi mốc. Dùng chênh lệch các giá trị của nó phù hợp hơn để tính ngân sách thời gian; bài chỉ dùng đồng hồ ảo với số nguyên mili giây.
5. Không. Phân loại `denied` làm thao tác kết thúc trước nhánh tính khoảng chờ; gợi ý chờ không cấp quyền và không thay đổi tập kết quả được retry.
6. Bảng là suy luận từ hợp đồng và mã, không phải quan sát một lần chạy. Nó chưa chứng minh chính sách quyền dịch vụ thật có hiệu lực đúng, SDK thật không retry ẩn, hoặc việc hủy lời gọi thật giải phóng tài nguyên đúng hạn. Hồ sơ phải ghi rõ ranh giới này.

</details>

## Checklist nghiệm thu

- [ ] Xác định đúng bộ ba `(APP, READ, KEY)` được phép; không có wildcard, danh tính dự phòng hay quyền ghi, xóa, liệt kê được thêm ngầm.
- [ ] Đối chiếu A1 có đúng dữ liệu `b"rows=3\n"`, một lần gọi và 20 ms; mỗi ca bắt đầu từ kho và đồng hồ độc lập.
- [ ] Đối chiếu D1–D6 đều `denied`, một lần gọi, dữ liệu rỗng và không retry; bước chưa dùng không bị tiêu thụ sau từ chối.
- [ ] Xác nhận `not_found` và `invalid` kết thúc ngay; lỗi bộ dữ kiện `ValueError` không bị bắt để retry.
- [ ] Chỉ có một nơi điều phối retry; số lần gọi tối đa là 3, tính cả lần đầu và không có khoảng chờ sau lần cuối.
- [ ] Deadline được tính đúng một lần; trần mỗi lần không vượt 180 ms hoặc ngân sách còn lại.
- [ ] Tính cả backoff và chờ tối thiểu; R4 đạt 140 ms, còn B2 dừng ở 20 ms mà không chờ hoặc gọi lần hai.
- [ ] Đối chiếu biên B1 với trần lần cuối 150 ms và kết quả `deadline_budget` ở 600 ms; không nhận thành công tại mốc giới hạn.
- [ ] Bản ghi nêu kết quả, số lần gọi và thời gian, gắn nhãn kỳ vọng tĩnh; không chứa thông tin xác thực, dữ liệu nhạy cảm hoặc địa chỉ có chữ ký.
- [ ] Hồ sơ nêu rõ chưa chứng minh chính sách, hành vi SDK và hủy thao tác của hệ thống thật; toàn bộ hoạt động chỉ là đọc mã và tính tay, không cài đặt, thực thi hay truy cập ngoài mô hình.

## Kết luận

Một adapter đáng tin cậy không chỉ trả dữ liệu ở ca thuận lợi. Nó còn giữ nguyên ranh giới quyền khi bị từ chối và giới hạn thời gian, số lần thử khi gặp lỗi tạm thời. Trong đồ án này, mô hình thuần bộ nhớ cho phép giải thích chính xác các quyết định đó mà không cần thông tin xác thực hay tác động tới hệ thống bên ngoài. Hãy phân biệt rõ kết quả kỳ vọng tĩnh với bằng chứng thực thi, và phân biệt việc mô hình đúng với việc một dịch vụ thật đã được kiểm chứng.

## Tài liệu tham khảo

1. [AWS IAM — Security best practices, Apply least-privilege permissions](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html): Tra cứu nguyên tắc chỉ cấp hành động cần thiết trên tài nguyên cần thiết và điều kiện tương ứng; dùng làm nền cho hợp đồng quyền hữu hạn, không phải yêu cầu thao tác IAM thật.
2. [Amazon S3 — Policies and permissions](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-policy-language-overview.html): Tra cứu các thành phần hành động, tài nguyên, chủ thể, hiệu lực và điều kiện; phân biệt phạm vi bucket với đối tượng.
3. [HTTPX — Timeouts](https://www.python-httpx.org/advanced/timeouts/): Tra cứu ý nghĩa connect, read, write và pool timeout để tránh nhầm timeout giai đoạn với deadline toàn thao tác; bài không cấu hình hay gọi HTTPX.
4. [Python — time.monotonic](https://docs.python.org/3/library/time.html#time.monotonic): Tra cứu đặc tính không lùi và không chịu cập nhật đồng hồ hệ thống, cùng việc dùng chênh lệch thời gian để đo khoảng thời gian.
5. [AWS Builders' Library — Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/): Tra cứu vì sao retry làm tăng tải, cần giới hạn và backoff, cùng rủi ro lặp tác dụng phụ. Lịch chờ cố định trong bài chỉ phục vụ suy luận tĩnh cho một thao tác đọc tổng hợp.
