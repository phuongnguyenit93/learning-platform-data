# Thu thập lỗi khi chạy nhiều tác vụ và xử lý kết quả từng phần

> **Trọng tâm bài học:** Thu thập kết quả và lỗi của nhiều tác vụ mà vẫn giữ đúng định danh, trạng thái và giá trị của phần đã hoàn tất. **Nguyên tắc cốt lõi:** Chọn chính sách dừng sớm hoặc cô lập lỗi theo hợp đồng nghiệp vụ, đồng thời truyền tiếp việc hủy và chờ dọn dẹp mọi tác vụ do mình sở hữu.

## Mục tiêu học tập

- Phân biệt cách truyền lỗi, thứ tự kết quả và hành vi hủy của `gather`, `as_completed` và `TaskGroup`.
- Thiết kế bản ghi kết quả có định danh, trạng thái, dữ liệu hoặc mã lỗi không nhập nhằng.
- Áp dụng thời hạn từng mục và xác định thời gian chờ suất chạy có thuộc thời hạn đó hay không.
- Xử lý việc hủy từ bên gọi mà không biến nó thành lỗi nghiệp vụ hoặc bỏ rơi tác vụ.
- Kiểm chứng báo cáo từng phần bằng tập định danh, điều kiện chấp nhận và danh sách thử lại có chọn lọc.

## 1. Vấn đề cần giải quyết trong ứng dụng Python

Một lệnh CLI có thể kiểm tra nhiều tệp, một dịch vụ web có thể đọc dữ liệu từ nhiều nguồn, còn một tiến trình nền có thể xử lý nhiều bản ghi trong cùng đợt. Khi các tác vụ chạy đồng thời, kết quả thường không chỉ có hai trạng thái “cả đợt thành công” và “cả đợt thất bại”. Một số tác vụ có dữ liệu hợp lệ, một số hết thời gian chờ, một số bị từ chối vì dữ liệu đầu vào, và một số chưa hoàn tất khi yêu cầu bị hủy.

Bài toán không dừng ở việc bắt được ngoại lệ. Ứng dụng phải trả lời được:

- Tác vụ nào tạo ra kết quả hoặc lỗi này?
- Lỗi của một tác vụ có cần làm dừng các tác vụ còn lại không?
- Những kết quả thành công có còn được sử dụng an toàn không?
- Có tác vụ nào chưa hoàn thành hoặc vẫn tiếp tục gây tác dụng phụ không?
- Cần thử lại phần nào mà không làm lặp những thao tác đã thành công?

Trong phát triển và phát hành ứng dụng Python, quyết định này ảnh hưởng trực tiếp tới giao diện API, mã thoát của CLI, giao dịch cơ sở dữ liệu, cơ chế thử lại của hàng đợi và khả năng quan sát khi vận hành.

Sau bài này, người học có thể lựa chọn giữa dừng sớm và thu thập toàn bộ; dùng `asyncio.gather`, `asyncio.as_completed` và `asyncio.TaskGroup` đúng ý nghĩa; xây dựng bản ghi kết quả gắn với từng tác vụ; và phân biệt lỗi nghiệp vụ với việc hủy tác vụ.

Các ví dụ dùng Python 3.11 trở lên. `TaskGroup`, `ExceptionGroup`, `except*` và `asyncio.timeout()` thuộc phạm vi phiên bản này. Toàn bộ ví dụ chỉ mô phỏng bằng dữ liệu trong bộ nhớ và thời gian chờ ngắn, không gọi mạng, không tạo tiến trình và không cần cơ sở dữ liệu.

## 2. Xác định chính sách trước khi chọn API

### 2.1. Dừng sớm hay chấp nhận kết quả từng phần?

Hai chính sách sau giải quyết hai loại công việc khác nhau:

| Chính sách | Khi thích hợp | Cần làm gì khi một tác vụ lỗi? |
|---|---|---|
| Dừng sớm, hủy phần còn lại | Các tác vụ cùng tạo một kết quả không thể tách rời; lỗi cấu hình khiến việc tiếp tục vô nghĩa | Yêu cầu hủy các tác vụ chưa xong, chờ chúng dọn dẹp, báo thất bại của nhóm |
| Chờ mọi tác vụ và thu thập từng kết quả | Các mục độc lập, mỗi thành công vẫn có giá trị | Ghi lỗi của mục đó, cho các mục còn lại tiếp tục và tổng hợp báo cáo |
| Xử lý ngay từng kết quả hoàn tất | Muốn cập nhật tiến độ hoặc đưa kết quả vào bộ ghi dần | Nhận diện mục, ghi kết quả/lỗi, tiếp tục nhận các mục khác theo chính sách đã chọn |

“Dừng sớm” không có nghĩa là các tác vụ khác chưa làm gì. Chúng có thể đã hoàn tất hoặc đã ghi dữ liệu trước khi nhận yêu cầu hủy. Tương tự, “chờ mọi tác vụ” chỉ có thể kết thúc trong thời gian hữu hạn nếu từng thao tác có cơ chế kết thúc hoặc thời hạn phù hợp.

Ví dụ, kiểm tra 20 tệp cấu hình độc lập thường nên báo lỗi cho từng tệp. Ngược lại, nếu hai tác vụ cùng cung cấp dữ liệu bắt buộc cho một quyết định, có một kết quả thành công không có nghĩa là quyết định đó đã đủ căn cứ.

### 2.2. Tách ba tầng trạng thái

Không nên gộp những trạng thái này vào một biến `success`:

1. **Trạng thái của tác vụ:** thành công, thất bại, hết thời gian, bị hủy hoặc chưa chạy.
2. **Trạng thái của đợt:** đầy đủ, có kết quả từng phần, thất bại hoàn toàn hoặc bị hủy.
3. **Mức độ chấp nhận nghiệp vụ:** dữ liệu thu được có đáp ứng điều kiện sử dụng hay không.

Một đợt có 9/10 tác vụ thành công vẫn có thể không dùng được nếu tác vụ còn thiếu là nguồn dữ liệu bắt buộc. Ngược lại, 7/10 kết quả có thể đã đủ cho một báo cáo tùy chọn. Tỷ lệ thành công là số liệu; điều kiện chấp nhận là quy tắc nghiệp vụ cần được định nghĩa riêng.

### 2.3. Một hợp đồng kết quả tối thiểu

Mỗi đầu vào nên có một định danh ổn định. Đầu ra nên biểu diễn rõ:

| Trường | Ý nghĩa |
|---|---|
| `task_id` | Gắn kết quả về đúng đầu vào, không phụ thuộc thứ tự hoàn tất |
| `status` | Trạng thái tường minh thay cho suy luận từ một giá trị đặc biệt |
| `value` | Dữ liệu thành công; có thể thực sự là `None` nếu miền dữ liệu cho phép |
| `error_code` | Mã lỗi ổn định để thống kê, quyết định thử lại hoặc hiển thị |
| `message` | Mô tả an toàn cho người nhận báo cáo |

Các trường bổ sung thường hữu ích là thời gian xử lý, số lần thử, mã tương quan và nguồn dữ liệu. Không nhất thiết trả tất cả ra ngoài API. Thông tin chẩn đoán nội bộ và thông tin được phép công khai là hai loại khác nhau.

```mermaid
flowchart TD
    A["Đầu vào có task_id duy nhất"] --> B{"Các mục độc lập và chấp nhận từng phần?"}
    B -->|Có| C["Lớp bọc: giá trị hoặc lỗi theo mục"]
    C --> D{"Cần cập nhật tiến độ?"}
    D -->|Không| E["gather: giữ thứ tự đầu vào"]
    D -->|Có| F["as_completed: nhận theo hoàn tất"]
    E --> G["Đối chiếu định danh và điều kiện chấp nhận"]
    F --> G
    B -->|Không| H["TaskGroup: lỗi thoát ra thì hủy anh em"]
    H --> I["Chờ dọn dẹp rồi xử lý nhóm ngoại lệ"]
    G --> J["Báo cáo phần đủ điều kiện; thử lại có chọn lọc"]
```

Sơ đồ mô tả lựa chọn chính sách; ở mọi nhánh, hủy từ bên gọi vẫn phải được truyền tiếp. `as_completed` không tự cung cấp chính sách dọn dẹp như phạm vi `TaskGroup`.

## 3. `asyncio.gather`: thứ tự đầu vào và cách trả lỗi

### 3.1. Hành vi mặc định không phải “hủy mọi tác vụ khi có lỗi”

`asyncio.gather(*awaitables)` chạy các awaitable được cung cấp và, nếu tất cả thành công, trả danh sách kết quả theo **thứ tự đầu vào**, không phải thứ tự hoàn tất.

Với `return_exceptions=False` mặc định, ngoại lệ đầu tiên được truyền tới bên đang `await gather(...)`. Những tác vụ con còn lại không tự động bị hủy chỉ vì một tác vụ phát sinh ngoại lệ. Chúng có thể tiếp tục chạy.

Điều này dẫn tới một bẫy khi đọc ví dụ ngắn: nếu lỗi thoát khỏi hàm chính, `asyncio.run()` sẽ dọn dẹp các tác vụ còn đang chạy khi kết thúc. Người đọc có thể nhầm hành vi dọn dẹp đó là chính sách hủy anh em của `gather`.

Ngoài ra, sau khi `gather` đã hoàn tất bằng cách truyền một ngoại lệ, gọi `cancel()` lên đối tượng `gather` đó không phải là cách đáng tin cậy để hủy những tác vụ còn lại. Nếu cần quyền sở hữu và dọn dẹp toàn nhóm theo chính sách dừng sớm, nên dùng `TaskGroup` hoặc giữ tham chiếu rõ ràng tới từng tác vụ.

### 3.2. Thu thập lỗi bằng `return_exceptions=True`

Với các công việc độc lập, `return_exceptions=True` cho phép thu thập giá trị thành công và đối tượng ngoại lệ trong cùng danh sách.

```python
import asyncio


async def inspect_record(record_id: str) -> str:
    await asyncio.sleep(0.01)
    if record_id == "record-b":
        raise ValueError("Thiếu trường bắt buộc")
    return f"{record_id}: hợp lệ"


async def main() -> None:
    record_ids = ["record-a", "record-b", "record-c"]
    outcomes = await asyncio.gather(
        *(inspect_record(record_id) for record_id in record_ids),
        return_exceptions=True,
    )

    for record_id, outcome in zip(record_ids, outcomes, strict=True):
        if isinstance(outcome, asyncio.CancelledError):
            print(record_id, "đã bị hủy riêng")
        elif isinstance(outcome, Exception):
            print(record_id, "lỗi:", type(outcome).__name__)
        else:
            print(record_id, "kết quả:", outcome)


if __name__ == "__main__":
    asyncio.run(main())
```

Ở ví dụ này, `record-b` có lỗi nhưng không làm mất kết quả của `record-a` và `record-c`. Việc ghép bằng `zip` đúng vì `gather` giữ thứ tự đầu vào.

Cần hiểu giới hạn của cách biểu diễn này:

- Ngoại lệ được trả về như dữ liệu; nếu không phân loại từng phần tử, chương trình có thể báo thành công dù có tác vụ thất bại.
- Hàm con không nên dùng việc **trả về một đối tượng ngoại lệ** làm dữ liệu thành công. Nếu có nhu cầu đó, phải dùng một lớp bọc để tránh nhập nhằng với ngoại lệ được `gather` thu thập.
- Chỉ kiểm tra `isinstance(outcome, Exception)` không nhận ra `asyncio.CancelledError`, vì loại này kế thừa `BaseException`.
- `KeyboardInterrupt` và `SystemExit` không phải lỗi theo từng mục để ứng dụng tùy tiện đóng gói thành kết quả bình thường. Không thiết kế bộ thu thập để nuốt những tín hiệu điều khiển này.

Đoạn kiểm tra lỗi ở trên phù hợp với các lỗi dự kiến của ví dụ. Với mã sản xuất, một cấu trúc kết quả tường minh thường dễ kiểm thử và mở rộng hơn một danh sách trộn nhiều loại đối tượng.

### 3.3. Hai tình huống hủy khác nhau

- **Một tác vụ con bị hủy riêng:** khi thu thập với `return_exceptions=True`, kết quả tương ứng có thể là `CancelledError`; việc một con bị hủy không tự làm đối tượng `gather` bị hủy và không tự hủy các con khác.
- **Bên gọi hủy thao tác đang chờ `gather`:** việc hủy được truyền tới các tác vụ con chưa hoàn tất, kể cả khi đặt `return_exceptions=True`. Đây không phải cam kết rằng cuối cùng vẫn nhận được một danh sách kết quả.

Nếu yêu cầu web đã hết hạn hoặc tiến trình đang tắt, tiếp tục cố hoàn tất toàn bộ công việc có thể trái với quyền sở hữu của bên gọi. Chính sách kết quả từng phần không nên vô hiệu hóa cơ chế hủy của ứng dụng.

## 4. Sản phẩm mẫu: bộ thu kết quả cho bốn tác vụ độc lập

### 4.1. Bọc lỗi ở nơi còn biết định danh công việc

Một lớp bọc cho từng tác vụ có ba lợi ích:

1. Kết quả luôn mang `task_id`, kể cả khi hoàn tất không theo thứ tự.
2. Lỗi dự kiến được ánh xạ sang mã lỗi ổn định, không buộc bên dùng hiểu mọi lớp ngoại lệ.
3. Việc hủy có thể được truyền tiếp, tách khỏi lỗi nghiệp vụ.

Một CLI mô phỏng kiểm tra bốn bản ghi độc lập, giới hạn đồng thời là hai. Người vận hành cần giữ kết quả hợp lệ và biết mục nào có thể thử lại, thay vì mất toàn bộ báo cáo khi một bản ghi lỗi. Tất cả hoạt động chỉ diễn ra trong bộ nhớ; đoạn mã dưới đây là một chương trình hoàn chỉnh cho Python 3.11 trở lên.

| Đầu vào | Chế độ mô phỏng | Kết quả cần ghi nhận |
|---|---|---|
| `job-a` | `ok`, chờ 0,01 giây | Giá trị `10` |
| `job-b` | `invalid`, chờ 0,01 giây | `INVALID_ITEM`, không tự thử lại |
| `job-c` | `unavailable`, chờ 0,01 giây | `SOURCE_UNAVAILABLE`, có thể thử lại có giới hạn |
| `job-d` | `slow`, chờ 0,08 giây | `ITEM_TIMEOUT` do hạn thực thi 0,04 giây |

```python
import asyncio
import logging
from dataclasses import dataclass
from typing import Literal


logger = logging.getLogger(__name__)


class InvalidItemError(Exception):
    pass


class SourceUnavailableError(Exception):
    pass


@dataclass(frozen=True)
class Job:
    task_id: str
    mode: Literal["ok", "invalid", "unavailable", "slow"]
    timeout_seconds: float = 0.04


@dataclass(frozen=True)
class ItemError:
    code: str
    message: str
    retryable: bool


@dataclass(frozen=True)
class ItemResult:
    task_id: str
    status: Literal["ok", "error", "timeout"]
    value: int | None = None
    error: ItemError | None = None

    def __post_init__(self) -> None:
        if self.status == "ok":
            if self.value is None or self.error is not None:
                raise ValueError("Kết quả ok phải có value và không có error")
        elif self.value is not None or self.error is None:
            raise ValueError("Kết quả lỗi phải có error và không có value")


async def perform(job: Job) -> int:
    # Mô phỏng hữu hạn, không gọi dịch vụ hay đọc tệp thật.
    delay = 0.08 if job.mode == "slow" else 0.01
    await asyncio.sleep(delay)

    if job.mode == "invalid":
        raise InvalidItemError("Dữ liệu không đáp ứng quy tắc đầu vào")
    if job.mode == "unavailable":
        raise SourceUnavailableError("Nguồn mô phỏng đang bận")
    return 10


async def run_one(job: Job, slots: asyncio.Semaphore) -> ItemResult:
    try:
        async with slots:
            # Thời hạn này chỉ tính phần thực thi sau khi có suất chạy.
            async with asyncio.timeout(job.timeout_seconds):
                value = await perform(job)

        return ItemResult(task_id=job.task_id, status="ok", value=value)

    except asyncio.CancelledError:
        # Không chuyển việc bên gọi hủy yêu cầu thành một lỗi theo mục.
        raise
    except TimeoutError:
        return ItemResult(
            task_id=job.task_id,
            status="timeout",
            error=ItemError("ITEM_TIMEOUT", "Tác vụ quá thời gian", True),
        )
    except InvalidItemError:
        return ItemResult(
            task_id=job.task_id,
            status="error",
            error=ItemError("INVALID_ITEM", "Dữ liệu đầu vào không hợp lệ", False),
        )
    except SourceUnavailableError:
        return ItemResult(
            task_id=job.task_id,
            status="error",
            error=ItemError("SOURCE_UNAVAILABLE", "Nguồn dữ liệu tạm bận", True),
        )
    except Exception:
        # Chủ ý cô lập cả lỗi ngoài dự kiến tại ranh giới của mục độc lập.
        # Giữ traceback nội bộ, nhưng không phát tán chi tiết đó ra báo cáo.
        logger.exception("Lỗi ngoài dự kiến ở task_id=%s", job.task_id)
        return ItemResult(
            task_id=job.task_id,
            status="error",
            error=ItemError("INTERNAL_ERROR", "Không thể xử lý tác vụ", False),
        )


async def collect_all(jobs: list[Job]) -> list[ItemResult]:
    if len({job.task_id for job in jobs}) != len(jobs):
        raise ValueError("task_id phải duy nhất trong một đợt")
    if any(job.timeout_seconds <= 0 for job in jobs):
        raise ValueError("Thời hạn từng tác vụ phải lớn hơn 0")

    slots = asyncio.Semaphore(2)
    return await asyncio.gather(*(run_one(job, slots) for job in jobs))


async def main() -> None:
    jobs = [
        Job("job-a", "ok"),
        Job("job-b", "invalid"),
        Job("job-c", "unavailable"),
        Job("job-d", "slow"),
    ]
    results = await collect_all(jobs)

    for result in results:
        if result.status == "ok":
            print(result.task_id, result.status, result.value)
        else:
            assert result.error is not None
            print(result.task_id, result.status, result.error.code)

    ok_count = sum(result.status == "ok" for result in results)
    print(f"Thành công: {ok_count}/{len(results)}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.ERROR)
    asyncio.run(main())
```

Với việc lập lịch bình thường, ví dụ cho một kết quả thành công, hai lỗi được phân loại và một kết quả hết thời gian. Điều quan trọng không phải thứ tự bản ghi được xử lý nội bộ mà là mỗi kết quả vẫn thuộc đúng `task_id`. Hàm `collect_all` trả danh sách theo thứ tự `jobs` nhờ `gather`.

Đầu ra mong đợi của ca mô phỏng:

```text
job-a ok 10
job-b error INVALID_ITEM
job-c error SOURCE_UNAVAILABLE
job-d timeout ITEM_TIMEOUT
Thành công: 1/4
```

Ba quyết định thiết kế cần giữ khi mở rộng: `ItemResult` kiểm tra bất biến để không có bản ghi vừa thành công vừa lỗi; `run_one` ánh xạ lỗi tại nơi còn biết `task_id`; semaphore giới hạn phần thực thi trong khi `gather` giữ hợp đồng thứ tự đầu vào. Nhánh `slow` minh họa ngoại lệ quá hạn, còn `collect_all([])` là biên hợp lệ trả `[]`; định danh trùng hoặc thời hạn không dương bị từ chối trước khi tạo tác vụ.

Đây là lớp kết quả cho miền dữ liệu số nguyên, trong đó `None` không phải giá trị thành công. Nếu ứng dụng cho phép thành công với `None`, cần sửa bất biến hoặc tách hẳn thành hai kiểu `Success` và `Failure`; không dùng `None` để đại diện đồng thời cho dữ liệu hợp lệ và lỗi.

### 4.2. Vì sao không cần `return_exceptions=True` ở đây?

`run_one` đã chuyển những ngoại lệ thuộc chính sách cô lập thành `ItemResult`. Vì vậy, `gather` nhận các giá trị thông thường cho những đường đi đó. Thêm `return_exceptions=True` rồi vẫn xử lý mọi phần tử như `ItemResult` có thể che lỗi của chính lớp bọc.

Mặt khác, `CancelledError` được truyền tiếp có chủ ý. Không nên bổ sung một nhánh `except BaseException` để bảo đảm “luôn trả đủ bản ghi”. Bảo đảm đó không phù hợp khi toàn bộ yêu cầu bị hủy hoặc chương trình cần kết thúc.

Nhánh `except Exception` rộng trong ví dụ là một **quyết định tại ranh giới cô lập**, không phải mẫu cần đặt ở mọi hàm. Nó phù hợp khi các mục độc lập và sản phẩm yêu cầu báo cáo lỗi riêng cho từng mục. Lỗi ngoài dự kiến vẫn phải có log, thống kê và điều tra; không nên mặc định thử lại một lỗi lập trình.

Nếu lỗi ngoài dự kiến cho thấy trạng thái chung không còn an toàn, bỏ nhánh bắt rộng này và dùng một nhóm tác vụ có chính sách dừng sớm. Chỉ cô lập những lỗi mà ứng dụng thật sự có thể chịu được.

### 4.3. Phạm vi thời hạn phải được nói rõ

Trong ví dụ, `asyncio.timeout()` nằm **bên trong** semaphore. Một tác vụ có thể chờ suất chạy lâu hơn `timeout_seconds` mà chưa bị tính là quá hạn thực thi.

Nếu muốn tính cả thời gian xếp hàng, đảo vị trí hai khối:

```python
async with asyncio.timeout(job.timeout_seconds):
    async with slots:
        value = await perform(job)
```

Hai cách không tương đương. Một API có hạn chót chung thường cần tính cả thời gian chờ tài nguyên. Một bộ xử lý nền có thể muốn đo riêng thời gian thực thi sau khi nhận suất chạy.

`asyncio.timeout()` dùng cơ chế hủy hợp tác và chuyển việc hủy do chính thời hạn của nó thành `TimeoutError` khi rời khối. Hãy bắt `TimeoutError` ở ngoài khối, không nuốt `CancelledError` bên trong thao tác được bảo vệ. Thời hạn cũng không thể ngắt ngay một hàm đồng bộ đang chặn event loop hoặc dừng một tác dụng phụ từ xa đã xảy ra.

## 5. Nhận kết quả theo thứ tự hoàn tất với `as_completed`

Khi mỗi mục đã mang định danh, có thể tiêu thụ kết quả ngay khi sẵn sàng thay vì chờ tác vụ chậm nhất. Điều này hữu ích cho tiến độ CLI, báo cáo đang được xây dựng hoặc bộ ghi kết quả từng dòng.

Ví dụ sau dùng lại `Job`, `ItemResult` và `run_one` ở phần trên:

```python
async def collect_progressively(jobs: list[Job]) -> list[ItemResult]:
    if len({job.task_id for job in jobs}) != len(jobs):
        raise ValueError("task_id phải duy nhất trong một đợt")
    if any(job.timeout_seconds <= 0 for job in jobs):
        raise ValueError("Thời hạn từng tác vụ phải lớn hơn 0")

    slots = asyncio.Semaphore(2)
    tasks = [
        asyncio.create_task(run_one(job, slots), name=job.task_id)
        for job in jobs
    ]
    received: list[ItemResult] = []

    try:
        for next_done in asyncio.as_completed(tasks):
            result = await next_done
            received.append(result)
            print("Đã xong:", result.task_id, result.status)
        return received
    finally:
        # Cũng dọn dẹp nếu bên gọi bị hủy hoặc bộ xử lý tiến độ phát sinh lỗi.
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
```

Danh sách `received` theo thứ tự hoàn tất, không theo thứ tự đầu vào. Nếu cần xuất báo cáo đúng thứ tự ban đầu, lập bảng theo `task_id` rồi duyệt lại `jobs` sau khi thu thập.

Một lỗi hay gặp là dùng biến đếm của vòng lặp để ghép một kết quả mới hoàn tất với đầu vào cùng vị trí. Cách đó chỉ đúng với hợp đồng thứ tự của `gather`, không đúng với `as_completed`.

Trong cách lặp đồng bộ tương thích Python 3.11 ở trên, phần tử được sinh bởi `as_completed` là awaitable dùng để nhận kết quả tiếp theo; không nên giả định nó chính là đối tượng `Task` ban đầu để tra cứu một từ điển theo danh tính. Đưa `task_id` vào `ItemResult` tránh sự phụ thuộc đó.

Khối `finally` thể hiện quyền sở hữu: hàm tạo các tác vụ thì chịu trách nhiệm chờ chúng kết thúc hoặc hủy và chờ chúng dọn dẹp. Gọi `cancel()` chỉ gửi yêu cầu hủy; phần `await` phía sau mới chờ việc kết thúc. `return_exceptions=True` ở bước dọn dẹp có vai trò thu hồi trạng thái, không thay thế việc ghi nhận các lỗi nghiệp vụ ở luồng xử lý chính.

Nếu bộ ghi tiến độ có thể lỗi hoặc ghi bền vững thất bại, phải xác định thêm rằng có tiếp tục xử lý các mục khác hay không. “Tác vụ tính toán thành công” và “kết quả đã được lưu thành công” là hai mốc khác nhau.

## 6. `TaskGroup` và `ExceptionGroup`: lỗi có cấu trúc, không phải báo cáo đầy đủ

### 6.1. Chính sách mặc định của nhóm tác vụ

`asyncio.TaskGroup` cung cấp một phạm vi sở hữu tác vụ. Khi một tác vụ trong nhóm thất bại với ngoại lệ khác `CancelledError`, nhóm yêu cầu hủy các tác vụ anh em chưa xong, chờ chúng kết thúc, rồi báo các lỗi liên quan dưới dạng nhóm ngoại lệ. `KeyboardInterrupt` và `SystemExit` được xử lý đặc biệt, không nên coi chúng như lỗi nghiệp vụ thông thường.

Do đó:

> `TaskGroup` có thể báo nhiều lỗi, nhưng không có nghĩa là nó chạy mọi tác vụ đến cùng để khám phá mọi lỗi có thể có.

Một tác vụ bị hủy trước khi tới bước kiểm tra dữ liệu không tạo ra lỗi kiểm tra dữ liệu của nó. Có thể thu được một lỗi hoặc nhiều lỗi gần nhau trước khi việc hủy có hiệu lực. Không viết kiểm thử dựa trên giả định mọi tác vụ lỗi dự kiến đều sẽ xuất hiện trong `ExceptionGroup`.

### 6.2. Bắt lỗi theo loại bằng `except*`

Đoạn mã độc lập sau mô phỏng một nhóm cần dừng sớm. Ngoại lệ được gắn định danh trước khi đi lên nhóm.

```python
import asyncio


class ItemExecutionError(Exception):
    def __init__(self, task_id: str) -> None:
        self.task_id = task_id
        super().__init__(f"Không hoàn tất {task_id}")


async def required_piece(task_id: str, should_fail: bool) -> int:
    try:
        await asyncio.sleep(0.01)
        if should_fail:
            raise ValueError("Dữ liệu mô phỏng không hợp lệ")
        return 20
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        raise ItemExecutionError(task_id) from exc


async def main() -> None:
    try:
        async with asyncio.TaskGroup() as group:
            first = group.create_task(required_piece("piece-a", True))
            second = group.create_task(required_piece("piece-b", False))
    except* ItemExecutionError as errors:
        # Ví dụ chỉ tạo các ItemExecutionError trực tiếp từ tác vụ con.
        for error in errors.exceptions:
            print("Phần bắt buộc bị lỗi:", error.task_id)
    else:
        # Chỉ dùng như kết quả đầy đủ khi phạm vi nhóm không có lỗi.
        print("Kết quả đầy đủ:", first.result() + second.result())


if __name__ == "__main__":
    asyncio.run(main())
```

`except*` xử lý một nhánh gồm các ngoại lệ phù hợp, không phải chỉ một ngoại lệ đơn. Những nhánh chưa được xử lý vẫn tiếp tục được truyền lên. Không thay `except* ItemExecutionError` bằng `except ItemExecutionError` rồi kỳ vọng bắt được lớp bọc nhóm do `TaskGroup` phát sinh.

Ví dụ giữ việc tổng hợp trong `else` để không vô tình dùng một kết quả như thể cả nhóm đã thành công. Nếu chính tác vụ con chủ động kết thúc bằng việc hủy riêng, ứng dụng còn cần chính sách kiểm tra trạng thái từng tác vụ trước khi gọi `result()`; việc một con bị hủy không tự động được xem như một lỗi nghiệp vụ làm hủy anh em.

Trong cây nhóm tác vụ lồng nhau, `errors.exceptions` có thể chứa nhóm con thay vì chỉ các ngoại lệ lá. Khi xây bộ báo cáo tổng quát, cần duyệt đệ quy hoặc tách nhóm theo API của `ExceptionGroup`, không dựa vào giả định phẳng của ví dụ nhỏ này. Cũng nên giữ chuỗi nguyên nhân `raise ... from exc` để điều tra nguồn lỗi.

### 6.3. Có thể dùng `TaskGroup` để chờ đủ kết quả không?

Có, nếu tác vụ con **đã chuyển các lỗi cần cô lập thành kết quả**, chẳng hạn gọi `run_one` thay vì `perform`. Khi đó các lỗi đã được bọc không thoát khỏi tác vụ con, nên không kích hoạt chính sách hủy anh em của `TaskGroup`.

Mẫu thiết kế thường hữu ích là:

- Lỗi được dự kiến và chấp nhận theo từng mục → trả `ItemResult`.
- Lỗi cho thấy cả nhóm không nên tiếp tục → để ngoại lệ thoát ra và cho nhóm dừng sớm.
- Hủy từ bên gọi → truyền tiếp để phạm vi nhóm dọn dẹp các tác vụ.

Không trộn hai hợp đồng bằng cách tùy tiện bắt toàn bộ `ExceptionGroup` rồi trả danh sách kết quả rỗng. Cách đó làm mất cả dữ liệu thành công lẫn bằng chứng về các mục chưa hoàn tất.

## 7. Hủy, thời hạn toàn đợt và tài nguyên đang dùng

### 7.1. Không biến tín hiệu hủy thành thành công từng phần

Mẫu cần tránh:

```python
try:
    await do_work()
except BaseException:
    return None
```

Đoạn này có thể nuốt cả việc hủy và các tín hiệu kết thúc chương trình. `None` cũng không cho biết tác vụ thực sự thành công, lỗi hay bị hủy.

Với tác vụ bất đồng bộ, dùng `try/finally` hoặc context manager để giải phóng tài nguyên, và truyền tiếp `CancelledError` nếu đã bắt nó để ghi nhận hoặc dọn dẹp. Không cần bắt riêng `CancelledError` chỉ để `raise` nếu không có thêm xử lý; ví dụ ở trên viết tường minh nhằm nhấn mạnh chính sách.

### 7.2. Kết quả từng phần khi hết hạn toàn đợt phải có nơi lưu

Nếu bọc toàn bộ `await collect_all(jobs)` bằng `asyncio.timeout(...)`, khi hết hạn, người gọi nhận `TimeoutError`, không tự động nhận một danh sách “những gì đã xong”. Danh sách cục bộ trong hàm con cũng không tự xuất hiện ở bên gọi.

Muốn trả một ảnh chụp kết quả từng phần lúc hết hạn, cần chủ động thiết kế:

1. Giữ một bộ thu kết quả hoặc nhật ký bên ngoài thao tác có thể bị ngắt.
2. Đưa kết quả vào bộ thu ngay sau từng lần hoàn tất.
3. Khi hết hạn, dừng nhận công việc mới và quyết định hủy phần còn lại.
4. Chờ các tác vụ đã tạo dọn dẹp theo phạm vi sở hữu của chúng.
5. Phân biệt các mục đã có kết quả với các mục bị hủy, chưa chạy hoặc chưa xác định.
6. Chụp báo cáo cuối cùng sau khi trạng thái đã ổn định, tránh một bộ thu vẫn còn bị thay đổi trong nền.

Với batch quan trọng, nên lưu các mốc hoàn thành bền vững thay vì chỉ giữ trong RAM. Nếu tiến trình bị dừng đột ngột, danh sách trong bộ nhớ không phải một cơ chế phục hồi.

Không mặc định dùng `asyncio.shield()` để giữ toàn bộ công việc chạy sau khi bên gọi bị hủy. Công việc sống lâu hơn yêu cầu cần người sở hữu, nơi ghi trạng thái và quy trình vận hành riêng, chẳng hạn một hệ thống tác vụ nền được quản lý.

### 7.3. Thời hạn không chứng minh thao tác chưa xảy ra

Một thao tác ghi có thể hoàn tất ở hệ thống đích nhưng phản hồi về quá muộn. Khi đó “timeout” nghĩa là **chưa xác nhận được kết quả trong thời hạn**, không nhất thiết là “không có gì được ghi”.

Trước khi thử lại, ứng dụng có thể cần khóa chống lặp, khóa định danh thao tác hoặc truy vấn trạng thái đã ghi. Với cơ sở dữ liệu, ranh giới giao dịch phải được xác định rõ: gom ngoại lệ ở Python không tự rollback các giao dịch khác đã commit. Mỗi tác vụ dùng session/connection theo quy tắc của thư viện; không chia sẻ một session có trạng thái cho nhiều tác vụ nếu thư viện không cho phép.

## 8. Thiết kế báo cáo kết quả từng phần

### 8.1. Giữ được đầy đủ mẫu số

Một báo cáo tốt không chỉ liệt kê kết quả thành công mà còn cho biết toàn bộ đợt có bao nhiêu đầu vào. Với hợp đồng “xử lý mỗi mục đúng một lần và không bị hủy từ ngoài”, kiểm tra bất biến:

```text
số mục được giao = số thành công + số lỗi + số hết thời gian
```

Nếu có dừng sớm hoặc hủy toàn đợt, mô hình cần thêm các nhóm như `cancelled` và `not_started`. Đừng gán tất cả những mục không có dữ liệu thành `error`: có mục chưa hề được thử.

Với thiết kế báo cáo mỗi mục một trạng thái cuối, các tập định danh của các nhóm phải rời nhau và hợp lại đúng tập đầu vào. Không dùng phép đếm đơn thuần để che việc trùng định danh hoặc thiếu một mục.

### 8.2. Ví dụ hợp đồng JSON của một API

```json
{
  "batch_id": "demo-batch-01",
  "state": "partial",
  "requested": 3,
  "succeeded": 2,
  "failed": 1,
  "items": [
    {"task_id": "item-a", "status": "ok", "value": 10},
    {
      "task_id": "item-b",
      "status": "error",
      "error": {
        "code": "INVALID_ITEM",
        "message": "Dữ liệu đầu vào không hợp lệ",
        "retryable": false
      }
    },
    {"task_id": "item-c", "status": "ok", "value": 10}
  ]
}
```

API cần tài liệu hóa thế nào là `partial`, `failed` và `complete`. Mã trạng thái HTTP không thay thế được trạng thái từng mục. Một yêu cầu được xử lý thành công ở cấp giao thức có thể chứa lỗi theo mục; ngược lại, yêu cầu không thể được xác thực hoặc không thể khởi tạo batch là lỗi ở cấp toàn yêu cầu. Không mặc định có một mã HTTP duy nhất đúng cho mọi loại batch.

Với CLI, có thể in các kết quả hợp lệ và vẫn trả mã thoát khác không khi có mục thất bại, nếu đó là hợp đồng của lệnh. Với tác vụ nền, đánh dấu cả đợt để hệ thống tự thử lại có thể chạy lại cả các mục đã thành công. Cần đối chiếu cơ chế xác nhận công việc của hàng đợi với mô hình kết quả từng mục.

### 8.3. Quan sát được mà không phát tán dữ liệu nhạy cảm

Nên ghi nhận:

- `batch_id`, `task_id`, trạng thái cuối và mã lỗi.
- Thời lượng, thời gian đợi suất chạy và số lần thử khi cần điều tra độ trễ.
- Traceback cho lỗi ngoài dự kiến trong hệ thống log được kiểm soát.
- Tổng số tác vụ được giao, thành công, thất bại, timeout và bị hủy.

Không đưa nguyên `str(exc)` ra API một cách máy móc: thông báo ngoại lệ có thể chứa đường dẫn, câu truy vấn, thông tin cấu hình hoặc dữ liệu của người dùng. Trong metrics, không dùng một `task_id` khác nhau cho mọi mục làm nhãn có số giá trị tăng không giới hạn; dùng mã lỗi và loại tác vụ có tập giá trị hữu hạn.

## 9. Giới hạn đồng thời, bộ nhớ và các loại executor

### 9.1. Semaphore không giới hạn số tác vụ đã được tạo

Ví dụ bốn công việc dùng semaphore là đủ rõ và hữu hạn. Nhưng nếu tạo một `Task` cho mỗi phần tử của một nguồn đầu vào rất lớn, semaphore chỉ hạn chế số tác vụ trong đoạn được bảo vệ. Toàn bộ đối tượng tác vụ và đầu vào chờ vẫn có thể chiếm nhiều bộ nhớ.

Đối với dòng dữ liệu lớn, dùng hàng đợi có giới hạn và số worker cố định, hoặc cửa sổ số tác vụ đang bay. Mỗi worker vẫn cần xuất ra một bản ghi kết quả gắn định danh. Bộ thu kết quả cũng phải có giới hạn hoặc ghi dần ra nơi bền vững; hạn chế phía sản xuất mà giữ mọi kết quả trong một danh sách vô hạn vẫn chưa giải quyết được bài toán bộ nhớ.

Không cần tăng số tác vụ để cải thiện mọi loại độ trễ. Mức đồng thời phải phù hợp với connection pool, giới hạn nguồn đích, bộ nhớ và khả năng ghi kết quả. Chính sách lỗi cần hoạt động ngay cả khi hệ thống đang quá tải.

### 9.2. `concurrent.futures` có cùng nhu cầu gắn định danh

Với một số ít công việc đồng bộ được đưa vào `ThreadPoolExecutor`, ngoại lệ thường xuất hiện khi gọi `future.result()`. Có thể ánh xạ future về đầu vào rồi xử lý theo từng mục.

```python
from concurrent.futures import ThreadPoolExecutor, as_completed


def normalize_value(value: int) -> int:
    if value < 0:
        raise ValueError("Không chấp nhận số âm")
    return value * 2


jobs = {"a": 2, "b": -1, "c": 5}

with ThreadPoolExecutor(max_workers=2) as pool:
    owner = {
        pool.submit(normalize_value, value): task_id
        for task_id, value in jobs.items()
    }

    for future in as_completed(owner):
        task_id = owner[future]
        try:
            value = future.result()
        except Exception as exc:
            print(task_id, "error", type(exc).__name__)
        else:
            print(task_id, "ok", value)
```

Đây là API `concurrent.futures.as_completed`, khác với `asyncio.as_completed`. Trong ví dụ này, phần tử nhận được chính là future nên bảng ánh xạ theo future là phù hợp.

Nếu hệ thống có cơ chế hủy riêng, hãy xử lý thêm `concurrent.futures.CancelledError` trước nhánh `Exception` để phân biệt hủy với lỗi tính toán. Loại này không phải `asyncio.CancelledError` và không có cùng cây kế thừa.

Hủy future không dừng một hàm đã chạy trong thread. Tương tự, hủy coroutine đang chờ `asyncio.to_thread()` không bảo đảm hàm trong thread đã dừng. Đừng báo “đã hủy toàn bộ tác dụng phụ” chỉ vì các awaitable đã chuyển trạng thái hủy. Ví dụ thread ở đây chỉ tính toán số nguyên, không có tác dụng phụ cần thu hồi.

## 10. Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng `gather` mặc định và cho rằng nó đã hủy anh em | Tác vụ còn lại vẫn có thể chạy sau khi bên gọi nhận lỗi | Chọn `TaskGroup` nếu cần dừng sớm; nếu giữ task thủ công, hủy và chờ dọn dẹp rõ ràng |
| Đặt `return_exceptions=True` nhưng không duyệt lỗi | Báo thành công với danh sách chứa ngoại lệ | Phân loại từng phần tử hoặc trả lớp kết quả tường minh |
| Trả `None` cho mọi lỗi | Không biết lỗi nào xảy ra; nhầm với thành công có giá trị `None` | Dùng trạng thái, mã lỗi và định danh |
| Ghép kết quả `as_completed` theo vị trí đầu vào | Gán dữ liệu hoặc lỗi cho sai tác vụ | Mang `task_id` trong kết quả hoặc dùng cơ chế ánh xạ đúng API |
| Bắt `BaseException` để bảo đảm đủ kết quả | Nuốt hủy và tín hiệu kết thúc | Bắt lỗi thuộc hợp đồng; truyền tiếp hủy |
| Chỉ gọi `task.cancel()` rồi trả về | Dọn dẹp chưa hoàn tất, tác vụ bị bỏ rơi | Chờ các task đã tạo kết thúc trong phạm vi sở hữu |
| Chạy lại nguyên batch sau một lỗi | Lặp lại phần đã thành công | Thử lại có chọn lọc và bảo vệ chống lặp |
| Xem timeout là bằng chứng chưa ghi gì | Có thể tạo thao tác ghi trùng | Xác minh trạng thái hoặc dùng định danh chống lặp |
| Đưa traceback cho người dùng cuối | Lộ thông tin nội bộ | Tách thông báo công khai và log chẩn đoán |
| Dùng tỷ lệ thành công thay quy tắc nghiệp vụ | Báo cáo thiếu phần bắt buộc vẫn bị sử dụng | Xác định điều kiện chấp nhận độc lập với số đếm |

## 11. Kiểm thử hợp đồng mà không phụ thuộc vào thứ tự lịch chạy

Không cần tạo lỗi mạng thật để kiểm tra bộ thu thập. Dùng coroutine mô phỏng với hành vi rõ ràng hoặc các điểm đồng bộ do kiểm thử điều khiển.

Các tình huống nên có trong thiết kế kiểm thử:

1. **Không có đầu vào:** trả danh sách rỗng và báo tổng bằng 0; tránh chia cho 0 khi tính tỷ lệ.
2. **Tất cả thành công:** mỗi `task_id` có đúng một kết quả, dữ liệu không bị tráo.
3. **Một số lỗi dự kiến:** các thành công vẫn được giữ; mã lỗi và khả năng thử lại chính xác.
4. **Tất cả lỗi:** vẫn có báo cáo đầy đủ, không tạo trạng thái `complete` mang nghĩa thành công nếu hợp đồng không cho phép.
5. **Hoàn tất đảo thứ tự:** `gather` vẫn giữ thứ tự đầu vào; bộ thu tiến độ vẫn gắn đúng định danh.
6. **Một mục timeout:** tác vụ đó được phân loại đúng; các mục độc lập còn lại không bị mất.
7. **Bên gọi hủy toàn đợt:** `CancelledError` truyền lên, tài nguyên được dọn dẹp, không giả báo tất cả mục đã lỗi nghiệp vụ.
8. **Lỗi ngoài dự kiến:** được ghi nhận hoặc được truyền lên đúng chính sách, không biến mất vì một nhánh bắt lỗi rỗng.
9. **Định danh trùng:** bị từ chối trước khi chạy nếu mô hình yêu cầu duy nhất.
10. **Bộ ghi kết quả lỗi:** có chính sách rõ về dừng, khôi phục và tránh đánh dấu đã lưu khi chưa lưu được.

Khi kiểm tra `TaskGroup`, kiểm tra rằng các tác vụ còn lại đã được yêu cầu hủy và đã kết thúc dọn dẹp; không khẳng định một số lượng lỗi cố định dựa trên việc hai tác vụ “có vẻ sẽ lỗi cùng lúc”. Khi kiểm tra `as_completed`, đừng suy ra thứ tự bằng các khoảng `sleep` quá sát nhau. Dùng `asyncio.Event` hoặc cơ chế đồng bộ tương đương để kiểm soát điểm hoàn tất khi cần.

Các bất biến nên được kiểm tra độc lập với thứ tự:

```text
không có task_id bị mất
không có task_id xuất hiện hai lần trong báo cáo cuối
kết quả ok không đồng thời chứa error
kết quả lỗi có mã lỗi, không chứa dữ liệu thành công giả
hủy từ bên gọi không bị chuyển thành thành công
không còn tác vụ do bộ thu tạo ra bị bỏ rơi khi bộ thu kết thúc
```

Đối với hệ thống có thử lại, bổ sung bất biến về lần thử: báo cáo cuối của một mục phải phân biệt với lịch sử nhiều lần thực hiện. Không cộng mỗi lần thử thành một đầu vào mới khi tính tổng số mục.

## Bài thực hành

### Bài 1. Lập báo cáo cuối cho CLI

Một lệnh CLI mô phỏng kiểm tra bốn mục độc lập:

| `task_id` | Kết quả nghiệp vụ đã xác định |
|---|---|
| `config-a` | Thành công, điểm kiểm tra là 8 |
| `config-b` | Đầu vào sai, không nên thử lại tự động |
| `config-c` | Hết thời gian; thao tác mô phỏng chỉ đọc nên được phép thử lại có giới hạn |
| `config-d` | Thành công, điểm kiểm tra là 5 |

Giả sử người gọi không hủy lệnh và cả bốn mục đều có trạng thái cuối. Yêu cầu:

1. Đề xuất bản ghi cho từng mục để kết quả không phụ thuộc thứ tự hoàn tất.
2. Xác định số mục thành công, lỗi đầu vào và timeout. Có thể cộng điểm của những mục nào?
3. Nếu mục `config-b` là một phần bắt buộc để chấp nhận toàn bộ bộ cấu hình, có được công bố bộ cấu hình hợp lệ không?
4. Chọn một API cho trường hợp chỉ cần báo cáo cuối, và một API cho trường hợp muốn cập nhật ngay khi từng mục hoàn tất.
5. Chỉ ra mục nào có thể được đưa vào đợt thử lại và điều kiện nào cần đổi nếu tác vụ timeout có thao tác ghi.

### Bài 2. Kiểm tra biên trước khi tạo tác vụ

Xét riêng ba đầu vào của `collect_all` trong sản phẩm mẫu: `[]`; `[Job("dup", "ok"), Job("dup", "slow")]`; `[Job("bad-time", "ok", 0)]`. Lập bảng gồm giá trị trả về hoặc loại ngoại lệ và số lần `perform` được phép bắt đầu cho từng ca. Đề xuất cách ghi nhận số lần gọi trong kiểm thử mà không gọi mạng hay dựa vào thời gian ngủ; nêu bất biến về định danh cần kiểm tra cho một đợt hợp lệ.

### Bài 3. Ghi lại vòng đời khi bên gọi hủy

Một bộ thu tiến độ sở hữu hai task `read-x` và `read-y`. Coroutine mô phỏng `read-x` đã trả bản ghi `ok`, bộ thu đã thêm nó vào `received`; `read-y` đang chờ một `asyncio.Event` chưa được bật, có `finally` ghi dấu `cleaned-y`. Ngay tại mốc đó, bên gọi hủy bộ thu **một lần**; không có lỗi khác và bộ thu dùng khối `finally` như `collect_progressively`.

Viết vết trạng thái theo thứ tự: bản ghi đã giữ, yêu cầu hủy, dấu dọn dẹp, kết quả bên gọi quan sát. Nêu có thể dùng `received` làm giá trị trả về thành công hay không và các điều kiện cần thêm nếu sản phẩm muốn công bố ảnh chụp từng phần sau khi hủy. Không cần thực thi mô phỏng.

### Bài 4. Xây hàm tổng hợp có điều kiện chấp nhận

Viết hàm thuần `summarize(results: list[ItemResult], required_ids: set[str]) -> dict` dùng các lớp ở sản phẩm mẫu. Tiền điều kiện: danh sách là báo cáo cuối đầy đủ của đợt không bị hủy, mọi định danh duy nhất, mọi mục bắt buộc đều có trong đầu vào. Các mục chỉ đọc và trường `retryable` đã được quyết định đúng bởi lớp bọc.

Dữ kiện độc lập của bài:

```python
results = [
    ItemResult("read-a", "ok", value=4),
    ItemResult("read-b", "error", error=ItemError("INVALID_ITEM", "Sai dữ liệu", False)),
    ItemResult("read-c", "timeout", error=ItemError("ITEM_TIMEOUT", "Quá hạn", True)),
]
required_ids = {"read-b"}
```

Đầu ra phải có `requested`, `succeeded`, `failed` (chỉ trạng thái `error`), `timed_out`, `usable`, `retry_ids`. `usable` chỉ đúng khi đợt không rỗng và mọi mục bắt buộc đều `ok`; `retry_ids` giữ thứ tự báo cáo và chỉ chứa lỗi được đánh dấu thử lại. Cho biết kết quả cụ thể của dữ kiện trên và của đầu vào rỗng với `required_ids=set()`.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

1. Bản ghi có thể biểu diễn bằng `(task_id, status, value, error_code, retryable)`: `("config-a", "ok", 8, None, False)`, `("config-b", "error", None, "INVALID_ITEM", False)`, `("config-c", "timeout", None, "ITEM_TIMEOUT", True)`, `("config-d", "ok", 5, None, False)`. Mỗi bản ghi mang định danh nên không cần suy ra từ vị trí hoàn tất.
2. Có hai mục thành công, một lỗi đầu vào và một timeout; tổng vẫn là bốn. Tổng điểm của hai mục thành công là `8 + 5 = 13`, nhưng đó chỉ là tổng **phần đã có dữ liệu**, không phải điểm đầy đủ của bốn mục.
3. Không công bố toàn bộ bộ cấu hình hợp lệ khi `config-b` bắt buộc đã thất bại, dù tỷ lệ thành công có thể được báo riêng.
4. Báo cáo cuối có thể dùng `gather` với lớp bọc kết quả; tiến độ có thể dùng `as_completed` với cùng lớp bọc và cơ chế dọn dẹp tác vụ, vì hai API có hợp đồng thứ tự khác nhau.
5. Chỉ `config-c` là ứng viên thử lại tự động và vẫn cần giới hạn số lần cùng thời hạn. `config-b` cần sửa dữ liệu trước. Nếu timeout xảy ra trong thao tác ghi, phải xử lý khả năng lần trước đã ghi thành công bằng định danh chống lặp hoặc xác minh trạng thái, không thử lại mù quáng.

**Bài 2.**

| Đầu vào | Kết quả | Số lần bắt đầu `perform` |
|---|---|---|
| Danh sách rỗng | `[]` | 0 |
| Hai `task_id="dup"` | `ValueError` vì trùng định danh | 0 |
| Thời hạn bằng 0 | `ValueError` vì thời hạn không dương | 0 |

Hai kiểm tra đầu vào diễn ra trước `gather`, nên không có tác vụ nào chạy trong các ca bị từ chối. Có thể thay `perform` bằng coroutine giả chỉ ghi `task_id` vào danh sách `started` rồi trả số nguyên; với cả ba ca, `started` vẫn rỗng. Với đợt hợp lệ không bị hủy, tập định danh kết quả phải bằng tập đầu vào và độ dài hai danh sách bằng nhau, nhờ đó phát hiện cả mất lẫn trùng bản ghi.

**Bài 3.** `received` đã chứa bản ghi thành công của `read-x`; hủy đi vào điểm `await` của bộ thu, rồi `finally` yêu cầu hủy `read-y`. Khối `finally` của `read-y` ghi `cleaned-y`, và `await gather(..., return_exceptions=True)` chờ dọn dẹp xong trước khi `CancelledError` truyền tới bên gọi. Không tự trả `received` thành một đợt thành công: lời gọi đã bị hủy, còn danh sách cục bộ không tự trở thành đầu ra. Muốn công bố ảnh chụp, phải có bộ thu ở phạm vi còn truy cập được, chờ ổn định rồi gắn rõ `read-x=ok`, `read-y=cancelled` và trạng thái đợt bị hủy; không tự gán `read-y` thành lỗi nghiệp vụ hay ngầm cho tác vụ chạy tiếp.

**Bài 4.** Một lời giải theo đúng tiền điều kiện:

```python
def summarize(results: list[ItemResult], required_ids: set[str]) -> dict:
    ok_ids = {result.task_id for result in results if result.status == "ok"}
    return {
        "requested": len(results),
        "succeeded": len(ok_ids),
        "failed": sum(result.status == "error" for result in results),
        "timed_out": sum(result.status == "timeout" for result in results),
        "usable": bool(results) and required_ids <= ok_ids,
        "retry_ids": [
            result.task_id
            for result in results
            if result.error is not None and result.error.retryable
        ],
    }
```

Ca đã cho trả `{"requested": 3, "succeeded": 1, "failed": 1, "timed_out": 1, "usable": False, "retry_ids": ["read-c"]}`. `read-b` bắt buộc nhưng không thành công nên báo cáo chưa dùng được, dù `read-a` có giá trị. Đầu vào rỗng trả các số đếm bằng 0, `usable=False`, `retry_ids=[]`; quy tắc không rỗng ngăn nhầm điều kiện tập con rỗng với một đợt có dữ liệu dùng được. Hàm chỉ chọn ứng viên thử lại, không tự chạy lại hay quyết định thử lại vô hạn.

</details>

## Câu hỏi tự kiểm tra

1. Với cùng một lỗi không phải hủy thoát khỏi tác vụ con, `gather` mặc định và `TaskGroup` khác nhau thế nào về các tác vụ anh em?
2. `return_exceptions=True` có bảo đảm bên gọi luôn nhận đủ danh sách khi chính bên gọi bị hủy không? Vì sao?
3. Trong vòng `for` dùng `asyncio.as_completed` tương thích Python 3.11, vì sao không dùng awaitable vừa nhận làm khóa tra từ điển các `Task` ban đầu?
4. Đặt `asyncio.timeout` bên trong semaphore có tính thời gian đợi suất chạy không? Điều gì thay đổi nếu đảo hai khối?
5. Vì sao một `ExceptionGroup` từ `TaskGroup` không phải là danh sách mọi lỗi đầu vào có thể có?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. `gather` truyền ngoại lệ đầu tiên tới bên chờ nhưng không tự hủy anh em vì lỗi đó; `TaskGroup` yêu cầu hủy anh em chưa xong và chờ kết thúc trước khi báo nhóm lỗi. Vì vậy, bắt được lỗi từ `gather` chưa chứng minh các tác vụ còn lại đã dừng.
2. Không. Hủy thao tác đang chờ `gather` được truyền tới các con chưa xong; tùy chọn này chỉ thay cách thu thập lỗi của từng con, không vô hiệu hóa quyền hủy của bên gọi.
3. Awaitable được sinh trong cách lặp này dùng để nhận kết quả tiếp theo và không bảo đảm là `Task` đã đưa vào. Mang `task_id` trong kết quả tránh ghép nhầm theo danh tính hoặc vị trí hoàn tất.
4. Không tính thời gian chờ semaphore. Đưa timeout ra ngoài làm cả chờ suất và thực thi cùng thuộc một thời hạn, nên một mục có thể hết hạn trước khi bắt đầu phần xử lý.
5. Nhóm chỉ chứa các lỗi thực sự đã xảy ra và được truyền ra trong phạm vi nhóm; tác vụ anh em có thể bị hủy trước khi đến bước tạo lỗi của chúng. Số lỗi quan sát được phụ thuộc những đường đi đã hoàn tất, không phải tổng số đầu vào không hợp lệ tiềm năng.

</details>

## Checklist trước khi xuất bản

- [ ] Xác định bằng văn bản mục nào độc lập, khi nào được dùng kết quả từng phần và khi nào phải dừng cả nhóm.
- [ ] Kiểm tra định danh duy nhất; với đợt không bị hủy, mỗi đầu vào có đúng một bản ghi kết quả cuối.
- [ ] Kiểm tra bản ghi thành công không chứa lỗi, bản ghi lỗi có mã ổn định và không giả tạo giá trị thành công.
- [ ] Gắn đúng `task_id` khi hoàn tất đảo thứ tự; không ghép `as_completed` bằng vị trí đầu vào.
- [ ] Kiểm tra hủy từ bên gọi được truyền lên và mọi tác vụ do bộ thu tạo ra đã được chờ dọn dẹp.
- [ ] Ghi rõ timeout có tính thời gian xếp hàng; phân loại riêng lỗi đầu vào, lỗi tạm thời và quá hạn.
- [ ] Kiểm tra đợt rỗng, tất cả lỗi và mục bắt buộc thất bại không bị công bố nhầm là dữ liệu đầy đủ dùng được.
- [ ] Chọn thử lại theo từng mục với giới hạn; thao tác ghi có cơ chế chống lặp hoặc xác minh trạng thái sau timeout.
- [ ] Giới hạn đồng thời và bộ nhớ theo kích thước đầu vào; không coi semaphore là giới hạn số task đã tạo.
- [ ] Giữ traceback trong log được kiểm soát, dùng thông báo công khai an toàn và không dùng định danh từng mục làm nhãn metrics vô hạn.

## 12. Tóm tắt lựa chọn

- Dùng `gather(return_exceptions=True)` khi muốn một cách ngắn gọn để thu thập kết quả và ngoại lệ, rồi thật sự phân loại từng phần tử.
- Dùng lớp bọc kết quả khi cần định danh, mã lỗi, báo cáo ổn định và chính sách thử lại rõ ràng.
- Dùng `as_completed` khi cần xử lý theo thứ tự hoàn tất; không ghép đầu vào theo vị trí.
- Dùng `TaskGroup` khi cần phạm vi sở hữu có cấu trúc và chính sách dừng sớm khi lỗi thoát khỏi tác vụ con. `ExceptionGroup` phản ánh các lỗi đã xảy ra, không phải mọi lỗi có thể xảy ra nếu cứ chạy tiếp.
- Truyền tiếp việc hủy, phân biệt thời hạn với thất bại chắc chắn, và luôn chờ dọn dẹp các tác vụ do mình tạo ra.
- Chỉ công bố kết quả từng phần khi hợp đồng nghiệp vụ cho phép và người dùng biết rõ phần nào còn thiếu.

## Tài liệu tham khảo

- [Python 3.11 — Coroutines and Tasks](https://docs.python.org/3.11/library/asyncio-task.html): Tra hợp đồng của `gather`, `as_completed`, `TaskGroup`, cơ chế hủy và `asyncio.timeout` theo phiên bản dùng trong bài.
- [Python 3.11 — Exception groups](https://docs.python.org/3.11/library/exceptions.html#exception-groups): Tra cấu trúc `ExceptionGroup`, nhóm con và các thao tác chọn, tách ngoại lệ thay vì giả định nhóm luôn phẳng.
- [Python 3.11 — concurrent.futures](https://docs.python.org/3.11/library/concurrent.futures.html): Đối chiếu `Future.result()`, `as_completed`, `CancelledError` và giới hạn hủy công việc đã chạy trong thread.
