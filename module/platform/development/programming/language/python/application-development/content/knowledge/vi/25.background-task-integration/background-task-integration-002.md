# Kết nối producer, broker, Celery worker và kho kết quả qua adapter ứng dụng

> **Trọng tâm bài học:** Nối producer, broker, worker và kho kết quả qua một adapter có hợp đồng dữ liệu, tên task và cấu hình nhất quán. **Nguyên tắc cốt lõi:** Tách tiếp nhận khỏi hoàn thành, đồng thời không suy ra thành công, thất bại hay quyền đọc chỉ từ một task ID.

## Mục tiêu học tập

- Phân biệt trách nhiệm của producer, broker, worker và result backend trên đường gửi và đường quan sát.
- Thiết kế cổng `ReportJobs` để nghiệp vụ không phụ thuộc đối tượng Celery.
- Đối chiếu tên task, payload JSON, queue và backend giữa các vai trò.
- Kiểm chứng ánh xạ trạng thái, dữ liệu biên và hợp đồng gọi bằng mock không phát thông điệp.
- Phân loại lỗi xử lý, lỗi quan sát và nguy cơ chạy lặp để chọn cách phản hồi phù hợp.

Một dịch vụ Python có thể tiếp nhận yêu cầu rất nhanh nhưng cần nhiều thời gian để tổng hợp báo cáo, chuyển đổi tài liệu hoặc tính toán theo lô. Đưa công việc đó sang Celery không chỉ là thay một lời gọi hàm bằng `.delay()`. Ứng dụng cần có hợp đồng dữ liệu, điểm gửi tác vụ, nơi thực thi, cách quan sát kết quả và cách xử lý những khoảng thời gian mà các thành phần chưa đồng thuận về trạng thái công việc.

Bài này xây dựng ranh giới tích hợp tác vụ nền cho ứng dụng Python: phần nghiệp vụ làm việc qua một cổng ứng dụng, còn adapter Celery phụ trách gửi thông điệp và đọc kho kết quả. Ví dụ xuyên suốt là tổng hợp một danh sách số tiền giả lập thành báo cáo nhỏ. Phạm vi gồm wiring ứng dụng, cấu hình, đăng ký task, kết quả và kiểm thử bằng đối tượng giả. Không có gửi thư, gọi dịch vụ thật, thông tin đăng nhập hay hướng dẫn chạy worker trong bài.

## 1. Bốn thành phần và hai đường đi khác nhau

### Producer: phía yêu cầu làm việc

Producer là tiến trình phát sinh yêu cầu chạy task. Nó có thể là dịch vụ web WSGI/ASGI, công cụ dòng lệnh hoặc một tác vụ định kỳ. Producer có trách nhiệm:

- Xác thực và kiểm tra quyền của người yêu cầu nếu có người dùng.
- Kiểm tra dữ liệu đầu vào và chuẩn hóa thành hợp đồng thông điệp.
- Gửi yêu cầu qua adapter, nhận mã để theo dõi.
- Trả lời theo nghĩa “đã tiếp nhận yêu cầu”, không giả vờ công việc đã hoàn thành.

Producer không cần nhập hàm xử lý của worker để gọi trực tiếp. Biết tên task và phiên bản hợp đồng là đủ khi dùng `send_task()`.

### Broker: đường vận chuyển yêu cầu

Broker giữ và chuyển thông điệp đến hàng đợi mà worker tiêu thụ. Trong một hệ thống thực tế, broker và worker là những thành phần có vòng đời độc lập với tiến trình web. Broker không phải nơi lưu kết quả nghiệp vụ của báo cáo.

Một thông điệp task chứa những thông tin như tên task, mã task, đối số và các thuộc tính vận chuyển. Có mã task ở phía producer không có nghĩa worker đã bắt đầu chạy, và càng không có nghĩa báo cáo đã thành công.

### Celery worker: nơi thực thi

Worker nạp Celery application, đăng ký các task mà nó hiểu, kết nối broker và nhận công việc từ các hàng đợi được cấu hình. Khi nhận thông điệp, worker tra cứu task bằng **tên đăng ký**, giải mã dữ liệu rồi gọi mã xử lý.

Worker phải có các phụ thuộc mà task cần. Một request context của Flask, một dependency đã mở trong request FastAPI hoặc một session cơ sở dữ liệu của tiến trình web không tự xuất hiện trong worker.

### Kho kết quả: đường quan sát

Result backend lưu trạng thái và kết quả task theo chính sách của backend. Phía ứng dụng có thể dùng mã task để hỏi lại backend qua adapter.

Broker và result backend có thể cùng dùng một loại công nghệ nhưng vẫn có **vai trò khác nhau**. Cấu hình được broker không tự cấu hình được backend; worker ghi được kết quả cũng chưa bảo đảm producer đang đọc đúng backend đó.

```mermaid
flowchart LR
    U["Web hoặc CLI"] -->|"Tạo yêu cầu"| P["Cổng ReportJobs"]
    P -->|"submit"| A["Celery adapter"]
    A -->|"Tên task và JSON"| B["Broker và queue"]
    B --> W["Celery worker"]
    W --> F["Hàm nghiệp vụ Python"]
    F -->|"Kết quả qua worker"| R["Result backend"]
    A -->|"inspect theo task ID"| R
    R -->|"Trạng thái hoặc kết quả"| A
    A -->|"JobSnapshot"| P
    P -->|"Phản hồi an toàn"| U
```

Có thể đối chiếu bốn nhóm cấu hình sau trước khi nghĩ đến lỗi trong nghiệp vụ:

| Hợp đồng kết nối | Producer cần gì? | Worker cần gì? |
| --- | --- | --- |
| Broker và môi trường | Đúng broker, namespace hoặc virtual host được phép dùng | Cùng vùng thông điệp cần tiêu thụ |
| Routing | Gửi task đến đúng queue | Thực sự tiêu thụ queue đó |
| Task | Tên và cấu trúc thông điệp đúng phiên bản | Có đăng ký chính xác tên task đó |
| Kết quả | Đọc đúng backend và không dùng sai môi trường | Ghi vào backend tương ứng, không bỏ qua kết quả |

Hai bên không chia sẻ cùng một đối tượng Celery trong bộ nhớ. Chúng thường tạo hai đối tượng ở hai tiến trình, từ cùng quy ước cấu hình và hợp đồng task.

## 2. Vì sao đặt Celery sau adapter ứng dụng?

Nếu route HTTP gọi trực tiếp `.delay()`, lấy `.id`, rồi kiểm tra các hằng trạng thái Celery ở nhiều nơi, chi tiết hàng đợi sẽ lan vào toàn bộ ứng dụng. Khi muốn đổi task name, thay cách lưu kết quả hoặc kiểm thử mà không có broker, mọi nơi đó đều phải thay đổi.

Ta đặt một cổng nhỏ ở tầng ứng dụng:

```text
Use case / route
      |
      v
ReportJobs: submit(request), inspect(task_id)
      ^
      |
CeleryReportJobs
      |
      v
Celery client + AsyncResult
```

Cổng này dùng kiểu dữ liệu của ứng dụng, không trả `AsyncResult`, không ném đối tượng exception của worker cho giao diện và không yêu cầu người gọi biết queue nào cần dùng. Đây là adapter ở ranh giới hạ tầng, không phải một lớp chỉ đổi tên `.delay()` thành `submit()` rồi trả nguyên đối tượng Celery.

Ranh giới đó cũng có giới hạn: adapter không tạo ra bảo đảm “chạy đúng một lần”, không biến backend thành cơ sở dữ liệu nghiệp vụ và không thực hiện kiểm tra quyền thay cho tầng ứng dụng.

## 3. Chốt hợp đồng trước khi nối các thành phần

Ví dụ sử dụng task có tên ổn định:

```text
learning.reports.summarize.v1
```

Dữ liệu vào và ra đều là giá trị JSON nhỏ:

```json
{
  "report_id": "rp-demo-01",
  "amounts": [120000, 80000, 50000]
}
```

```json
{
  "report_id": "rp-demo-01",
  "count": 3,
  "total": 250000
}
```

Các số tiền giả lập dùng đơn vị đồng, biểu diễn bằng số nguyên. Không dùng số thực nhị phân để cộng tiền. Trong ví dụ, một yêu cầu có từ 1 đến 100 phần tử; mỗi phần tử từ 0 đến 1.000.000.000 đồng. Giới hạn này làm thông điệp nhỏ, phép tính hữu hạn và kiểm thử dễ dự đoán.

Phân biệt hai loại mã:

- `report_id` định danh báo cáo theo nghiệp vụ. Ví dụ này chỉ mang nhãn giả lập, không truy cập cơ sở dữ liệu.
- `task_id` định danh một lần gửi task trong Celery. Gửi lại cùng báo cáo có thể tạo task ID mới và có thể thực thi lại công việc.

Trong ứng dụng có nhiều người dùng, cần lưu quan hệ giữa người sở hữu, báo cáo và task ID trong kho dữ liệu của ứng dụng. Không coi việc biết task ID là đủ quyền đọc báo cáo.

### Kiểu dữ liệu và cổng ứng dụng

Các đoạn mã dưới đây minh họa những module trong cùng package `reports`. Chúng dùng cú pháp Python 3.10 trở lên. Đây là mã đọc và kiểm thử cô lập, không phải một bộ lệnh triển khai hay một ví dụ gửi task thật.

```python
# reports/core.py
from dataclasses import dataclass
from typing import Protocol

TASK_NAME = "learning.reports.summarize.v1"
QUEUE_NAME = "learning.reports"


@dataclass(frozen=True)
class SummaryRequest:
    report_id: str
    amounts: tuple[int, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.report_id, str):
            raise ValueError("report_id must be a string")
        if not 1 <= len(self.report_id) <= 64:
            raise ValueError("report_id length must be between 1 and 64")
        if not isinstance(self.amounts, tuple):
            raise ValueError("amounts must be a tuple")
        if not 1 <= len(self.amounts) <= 100:
            raise ValueError("amounts must contain 1 to 100 items")
        if any(type(value) is not int for value in self.amounts):
            raise ValueError("amounts must contain integers, not booleans")
        if any(not 0 <= value <= 1_000_000_000 for value in self.amounts):
            raise ValueError("amount is out of range")

    def to_payload(self) -> dict:
        return {
            "report_id": self.report_id,
            "amounts": list(self.amounts),
        }

    @classmethod
    def from_payload(cls, payload: dict) -> "SummaryRequest":
        if not isinstance(payload, dict):
            raise ValueError("payload must be an object")
        if set(payload) != {"report_id", "amounts"}:
            raise ValueError("unexpected payload fields")
        if not isinstance(payload["amounts"], list):
            raise ValueError("amounts must be a list in JSON")
        return cls(
            report_id=payload["report_id"],
            amounts=tuple(payload["amounts"]),
        )


def summarize(request: SummaryRequest) -> dict:
    return {
        "report_id": request.report_id,
        "count": len(request.amounts),
        "total": sum(request.amounts),
    }


@dataclass(frozen=True)
class JobTicket:
    task_id: str


@dataclass(frozen=True)
class JobSnapshot:
    task_id: str
    status: str
    output: dict | None = None
    error_code: str | None = None


class ReportJobs(Protocol):
    def submit(self, request: SummaryRequest) -> JobTicket:
        ...

    def inspect(self, task_id: str) -> JobSnapshot:
        ...
```

Tầng lõi không nhập `celery`. Hàm `summarize()` là phép tính thuần, không biết nó được gọi từ CLI, HTTP hay worker. `SummaryRequest` kiểm tra dữ liệu ở cả hai phía: producer kiểm tra trước khi gửi, worker kiểm tra lại khi nhận thông điệp.

Kiểm tra ở worker vẫn cần dù producer đã kiểm tra. Hai tiến trình có thể đang dùng hai bản phát hành khác nhau, hoặc có producer khác gửi vào cùng broker. Type hint không thay thế kiểm tra dữ liệu lúc chạy.

Ở hệ thống có dữ liệu lớn, thông điệp thường chỉ mang ID và phiên bản dữ liệu, còn worker truy vấn bản ghi qua repository của nó. Không gửi session cơ sở dữ liệu, ORM object, request object hay toàn bộ tệp lớn qua JSON. Khi chọn gửi ID thay cho ảnh chụp dữ liệu, phải quyết định rõ worker cần đọc phiên bản nào nếu bản ghi thay đổi sau thời điểm gửi.

## 4. Tạo Celery application tại điểm lắp ghép

Một factory gom cấu hình tích hợp vào một nơi. Không tạo Celery client mới cho từng request và không dựa vào một “current app” ngầm định ở mọi module.

```python
# reports/celery_setup.py
from dataclasses import dataclass

from celery import Celery

from reports.core import QUEUE_NAME, TASK_NAME


@dataclass(frozen=True)
class TaskSettings:
    broker_url: str
    result_backend: str


def create_celery(settings: TaskSettings) -> Celery:
    celery_app = Celery("learning_reports")
    celery_app.conf.update(
        broker_url=settings.broker_url,
        result_backend=settings.result_backend,
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        result_accept_content=["json"],
        task_default_queue=QUEUE_NAME,
        task_routes={TASK_NAME: {"queue": QUEUE_NAME}},
        task_ignore_result=False,
        task_track_started=True,
        result_expires=3600,
        task_always_eager=False,
        enable_utc=True,
        timezone="UTC",
    )
    return celery_app


# Chỉ là cấu hình tổng hợp cho bối cảnh trong một tiến trình.
# Không dùng để kết nối producer và worker ở hai tiến trình khác nhau.
LOCAL_MODEL_SETTINGS = TaskSettings(
    broker_url="memory://",
    result_backend="cache+memory://",
)
```

`memory://` và `cache+memory://` không chứa thông tin đăng nhập, cũng không chỉ đến dịch vụ bên ngoài. Chúng **không tạo một broker và kho kết quả dùng chung giữa nhiều tiến trình**. Cấu hình này chỉ minh họa hình dạng cấu hình. Các kiểm thử cuối bài thay client bằng mock, không phát thông điệp vào cả transport bộ nhớ này.

Khi lắp ghép một triển khai thực tế, mỗi vai trò cần được cấp cấu hình môi trường phù hợp từ cơ chế quản lý cấu hình của hệ thống. Không sao chép địa chỉ chứa bí mật vào bài học, log hoặc kho mã. Các giá trị phải đồng thuận về môi trường, vùng thông điệp, queue và backend, nhưng không nhất thiết có quyền truy cập giống nhau.

Ý nghĩa của một số lựa chọn:

- `task_routes` nằm ở phía gửi để đưa đúng tên task vào queue đã định. Worker vẫn phải tiêu thụ queue đó; khai báo route không tự thay đổi các queue mà một worker đang nghe.
- `task_track_started=True` cho phép ghi trạng thái `STARTED` khi kết hợp với backend và cấu hình phù hợp. Đây là khả năng quan sát, không phải cam kết sẽ thấy mọi chuyển trạng thái khi polling.
- `task_ignore_result=False` phù hợp với bài vì ứng dụng cần đọc kết quả. Một task có thể ghi đè lựa chọn này, nên cấu hình chung chưa đủ nếu decorator của task lại bỏ qua kết quả.
- `result_expires=3600` đặt chính sách thời hạn kết quả theo giây. Việc hết hạn và dọn dữ liệu cụ thể phụ thuộc backend. Không dùng giá trị này làm thời hạn lưu trữ nghiệp vụ.
- `task_always_eager=False` giữ mô hình gửi bất đồng bộ. Bật eager sẽ đổi đường thực thi cho các API áp dụng chế độ đó và không chứng minh broker hoặc worker hoạt động đúng. Đặc biệt, `send_task()` không thực thi task tại chỗ theo chế độ eager.

Ứng dụng nên xác nhận cấu hình bắt buộc khi khởi động, thay vì chờ đến request đầu tiên mới phát hiện thiếu backend. Tuy nhiên, khởi tạo đối tượng cấu hình thành công chưa chứng minh broker hoặc backend đang truy cập được.

## 5. Adapter gửi task và đọc kết quả

Adapter dưới đây nhận client và hàm tạo result handle qua constructor. Nhờ đó, kiểm thử không cần broker hoặc worker. Trong wiring thật, client là Celery application từ factory, còn hàm tạo handle là `celery.result.AsyncResult`.

```python
# reports/celery_adapter.py
from reports.core import (
    JobSnapshot,
    JobTicket,
    SummaryRequest,
    TASK_NAME,
)


class ResultContractError(RuntimeError):
    pass


def validate_output(value: object) -> dict:
    if not isinstance(value, dict):
        raise ResultContractError("result must be an object")
    if set(value) != {"report_id", "count", "total"}:
        raise ResultContractError("unexpected result fields")
    if not isinstance(value["report_id"], str):
        raise ResultContractError("invalid report_id")
    if not 1 <= len(value["report_id"]) <= 64:
        raise ResultContractError("invalid report_id length")
    if type(value["count"]) is not int or not 1 <= value["count"] <= 100:
        raise ResultContractError("invalid count")
    if type(value["total"]) is not int:
        raise ResultContractError("invalid total type")
    if not 0 <= value["total"] <= value["count"] * 1_000_000_000:
        raise ResultContractError("invalid total range")
    return dict(value)


class CeleryReportJobs:
    def __init__(self, celery_app, result_factory):
        self._app = celery_app
        self._result_factory = result_factory

    def submit(self, request: SummaryRequest) -> JobTicket:
        handle = self._app.send_task(
            TASK_NAME,
            kwargs={"payload": request.to_payload()},
        )
        return JobTicket(task_id=handle.id)

    def inspect(self, task_id: str) -> JobSnapshot:
        handle = self._result_factory(task_id, app=self._app)
        state = handle.state

        if state == "SUCCESS":
            return JobSnapshot(
                task_id=task_id,
                status="succeeded",
                output=validate_output(handle.result),
            )

        if state == "FAILURE":
            return JobSnapshot(
                task_id=task_id,
                status="failed",
                error_code="REPORT_TASK_FAILED",
            )

        status_by_state = {
            "PENDING": "unknown_or_pending",
            "RECEIVED": "queued_or_received",
            "STARTED": "running",
            "RETRY": "retrying",
            "REVOKED": "revoked",
        }
        return JobSnapshot(
            task_id=task_id,
            status=status_by_state.get(state, "unknown"),
        )
```

### Tại sao dùng tên task thay vì nhập hàm task?

`send_task(TASK_NAME, kwargs=...)` giữ producer độc lập với module thực thi. Producer không vô tình nhập toàn bộ thư viện xử lý nặng hoặc mã khởi tạo worker. Đổi lại, lỗi gõ sai tên task thường không được phát hiện bằng việc nhập module ở producer. Cần kiểm tra hợp đồng đăng ký và phối hợp phát hành giữa hai phía.

`.delay()` hoặc `.apply_async()` trên đối tượng task vẫn là lựa chọn hợp lệ nếu dự án chủ ý dùng chung package task. Dù dùng cách nào, route và use case nên làm việc qua cổng ứng dụng, thay vì nhận đối tượng Celery xuyên suốt.

### Tại sao truyền `app=self._app` khi tạo `AsyncResult`?

Mã task không chứa địa chỉ backend. `AsyncResult` phải biết application nào cung cấp cấu hình để đọc kết quả. Nếu phụ thuộc vào application mặc định, một kiểm thử hoặc một module khác có thể thay đổi ngữ cảnh mặc định, dẫn đến đọc nhầm backend. Ràng buộc result handle với cùng Celery application làm phụ thuộc này rõ ràng.

Một lựa chọn tương đương là dùng phương thức `celery_app.AsyncResult(task_id)` của đúng instance. Trong ví dụ, truyền factory làm điểm giả lập kiểm thử thuận tiện hơn.

### Tại sao không gọi `.get()` trong adapter đọc trạng thái?

`.get()` có thể chờ đến khi có kết quả hoặc hết timeout. Nếu gọi trong route để chờ toàn bộ công việc dài, ứng dụng lại giữ request, connection và tài nguyên mà ban đầu nó muốn giải phóng. Adapter này chỉ lấy ảnh chụp trạng thái và chỉ đọc `result` ở trạng thái thành công.

Đọc `state` vẫn là một thao tác I/O khi dùng backend bên ngoài; nó không miễn phí và vẫn có thể lỗi hoặc chậm. Trong ứng dụng ASGI, tránh đặt thao tác I/O đồng bộ có thể chặn lâu trực tiếp trong luồng sự kiện. Chọn ranh giới thực thi đồng bộ hoặc cơ chế chuyển sang thread phù hợp với framework.

Không dùng việc một task đang chạy gọi `.get()` để chờ task con như một cách ghép workflow thông thường. Cách đó có thể giữ kín các slot worker và gây bế tắc; workflow nhiều bước cần được thiết kế bằng cơ chế phù hợp thay vì biến worker thành nơi chờ đồng bộ.

### Lỗi hạ tầng khác lỗi task

Mã minh họa không gom ngoại lệ của transport và backend vào một `except Exception` rộng. Vì thế, khi client không gửi được hoặc không đọc được backend, lời gọi adapter có thể ném lỗi hạ tầng. Trong ứng dụng hoàn chỉnh, bổ sung cơ chế dịch **những loại lỗi đã xác định** thành lỗi tầng ứng dụng như `BackgroundServiceUnavailable` và đặt timeout hữu hạn theo client, transport, backend đang dùng.

Không biến lỗi đọc backend thành trạng thái `failed` của báo cáo: chưa đọc được kết quả khác với worker đã xác nhận thất bại. Tương tự, lỗi `ResultContractError` chỉ ra hợp đồng kết quả không đúng; nó không chứng minh phép tính của worker thất bại. Giao diện cần được bảo vệ khỏi traceback, địa chỉ dịch vụ và chi tiết nội bộ trong cả hai trường hợp.

## 6. Worker đăng ký task, nhưng nghiệp vụ vẫn là hàm Python

Task wrapper là cầu nối từ thông điệp sang nghiệp vụ. Wrapper không cần chứa toàn bộ thuật toán tổng hợp báo cáo.

```python
# reports/tasks.py
from reports.core import SummaryRequest, TASK_NAME, summarize


def register_tasks(celery_app):
    @celery_app.task(name=TASK_NAME, ignore_result=False)
    def summarize_task(payload: dict) -> dict:
        request = SummaryRequest.from_payload(payload)
        return summarize(request)

    return summarize_task
```

Các điểm quan trọng trong đoạn ngắn này:

1. Tên decorator khớp tuyệt đối tên producer gửi, bao gồm phần `.v1`.
2. Chữ ký nhận đối số `payload` khớp `kwargs={"payload": ...}` trong adapter.
3. Worker xác thực lại dữ liệu sau giải mã, trước khi gọi nghiệp vụ.
4. Giá trị trả về gồm đúng dữ liệu JSON mà adapter hiểu.
5. Task không lấy request hoặc session của tiến trình producer làm đầu vào.

Trong dự án dùng tự động khám phá task hoặc cấu hình import module, phải chắc rằng cơ chế đó thực sự nạp module task khi worker khởi động. Có file chứa decorator trong repository chưa có nghĩa worker đã đăng ký task. Ví dụ này đăng ký tường minh qua `register_tasks()` tại điểm lắp ghép nên không cần dựa vào quy ước khám phá tên file.

### Lắp ghép cho hai vai trò

```python
# reports/bootstrap.py
from celery.result import AsyncResult

from reports.celery_adapter import CeleryReportJobs
from reports.celery_setup import TaskSettings, create_celery
from reports.tasks import register_tasks


def build_producer(settings: TaskSettings) -> CeleryReportJobs:
    celery_app = create_celery(settings)
    return CeleryReportJobs(celery_app, result_factory=AsyncResult)


def build_worker(settings: TaskSettings):
    celery_app = create_celery(settings)
    register_tasks(celery_app)
    return celery_app
```

Mỗi tiến trình gọi factory tương ứng một lần tại lúc khởi tạo. `build_worker()` trả application đã có task để tiến trình worker sử dụng; hàm này **không tự khởi chạy worker**. `build_producer()` tạo adapter cho ứng dụng web hoặc CLI; nó không tự gửi task.

Một deployment cần chỉ ra đúng Celery application cho worker và đúng tập queue mà worker tiêu thụ. Bài này không đưa lệnh khởi chạy vì cấu hình mẫu là bộ nhớ trong một tiến trình, không phải một triển khai đa tiến trình có broker dùng chung.

Đối với dự án có ORM hoặc API client, tạo tài nguyên theo vòng đời phù hợp ở phía worker. Mỗi lần task chạy cần có ranh giới mở/đóng session hoặc transaction rõ ràng. Không dùng chung connection được tạo ở tiến trình cha một cách tùy tiện khi mô hình worker sử dụng các tiến trình con. Cấu hình nghiệp vụ có thể chung nguồn nhưng tài nguyên đang mở là đối tượng cục bộ của tiến trình.

## 7. Đường đi của một yêu cầu từ ứng dụng

Một use case tiếp nhận yêu cầu có thể được mô tả mà không phụ thuộc framework:

```text
1. Xác thực người gọi và quyền tạo báo cáo.
2. Tạo SummaryRequest từ dữ liệu đã chuẩn hóa.
3. Gọi ReportJobs.submit(request).
4. Lưu quan hệ report_id, task_id và chủ sở hữu theo thiết kế ứng dụng.
5. Trả phản hồi tiếp nhận với mã theo dõi, không trả tổng tiền như đã xong.
```

Nếu là HTTP, phản hồi tiếp nhận thường dùng `202 Accepted` cùng địa chỉ tra cứu trạng thái. Mã `202` không phải biên nhận thành công của phép tính. Ứng dụng chỉ nên phát phản hồi đó sau khi bước gửi đã hoàn tất theo chính sách publish của nó. Không gửi thành công thì không tạo một câu trả lời giả rằng task chắc chắn đã được xếp hàng.

Khi người dùng hỏi lại trạng thái:

```text
1. Tra công việc trong kho dữ liệu của ứng dụng.
2. Kiểm tra quyền đọc công việc đó.
3. Lấy task_id đã lưu, gọi ReportJobs.inspect(task_id).
4. Trả trạng thái ứng dụng và kết quả an toàn nếu có.
```

Không chuyển nguyên tham số task ID tùy ý từ URL sang backend rồi trả mọi kết quả tìm thấy. Kho kết quả không thay thế ranh giới phân quyền của ứng dụng. Cũng không trả nguyên `handle.result` khi task lỗi, vì đó có thể là đối tượng ngoại lệ chứa thông tin nội bộ.

### Khoảng trống giữa cơ sở dữ liệu và broker

Bước “lưu bản ghi” và bước “gửi task” thường không nằm trong cùng một transaction nguyên tử. Ví dụ:

- Gửi trước, worker chạy rất nhanh nhưng bản ghi báo cáo chưa được commit nên worker không thấy dữ liệu.
- Commit trước, tiến trình dừng trước khi publish nên báo cáo đã tồn tại nhưng chưa có task.
- Broker đã nhận, producer chưa nhận được phản hồi do mất kết nối; gửi lại có thể tạo công việc trùng.

Đổi thứ tự hai thao tác chỉ thay loại khoảng trống, không xóa được khoảng trống. Khi yêu cầu độ tin cậy cao hơn, dùng một thiết kế như transactional outbox: ghi ý định gửi cùng transaction nghiệp vụ, sau đó một thành phần riêng phát thông điệp và ghi nhận tiến trình phát. Outbox vẫn cần chống trùng khi phát lại; không tự tạo bảo đảm exactly-once.

Ví dụ hiện tại không có cơ sở dữ liệu và không triển khai outbox. Điều quan trọng là không che giấu khoảng trống đó sau một phương thức adapter có tên nghe như nguyên tử.

## 8. Đọc trạng thái đúng nghĩa

| Trạng thái Celery | Cách biểu diễn trong ví dụ | Điều có thể kết luận |
| --- | --- | --- |
| `PENDING` | `unknown_or_pending` | Backend chưa có trạng thái khác cho mã này; chưa đủ chứng minh task đang nằm trong queue |
| `RECEIVED` | `queued_or_received` | Đây là một trạng thái có thể gặp trong luồng trạng thái/sự kiện; không phải backend nào cũng trả nó khi polling |
| `STARTED` | `running` | Worker đã ghi nhận bắt đầu, nếu tính năng theo dõi và backend hỗ trợ |
| `RETRY` | `retrying` | Task được đánh dấu thử lại, không đồng nghĩa đã thành công |
| `SUCCESS` | `succeeded` | Task kết thúc thành công; vẫn kiểm tra hợp đồng dữ liệu trước khi đưa ra ngoài |
| `FAILURE` | `failed` | Task kết thúc thất bại; không để exception nội bộ trở thành phản hồi người dùng |
| `REVOKED` | `revoked` | Task được ghi nhận bị thu hồi; không suy ra mọi tác dụng phụ trước đó đã được hoàn tác |

`PENDING` dễ bị hiểu nhầm nhất. Nó cũng có thể xuất hiện khi task ID không tồn tại, kết quả đã hết hạn, phía đọc dùng nhầm backend hoặc kết quả bị bỏ qua. Vì vậy ứng dụng cần biết công việc nào đã được nó tiếp nhận từ kho dữ liệu riêng. Không trả “đang chạy” vô thời hạn chỉ vì backend chưa có dữ liệu.

Trạng thái có thể thay đổi giữa hai lần polling và người dùng có thể không quan sát được mọi bước trung gian. Khoảng polling, giới hạn tần suất và thời hạn chờ phải phù hợp với chi phí backend. Khi công việc quá hạn theo chính sách ứng dụng, ghi nhận trạng thái như “cần kiểm tra” hoặc “không còn kết quả” dựa trên bằng chứng của ứng dụng; đừng tự đổi `PENDING` thành `FAILURE` mà không có căn cứ.

Nếu kết quả là một tệp lớn hoặc một bản ghi nghiệp vụ quan trọng, task nên ghi nó vào kho bền vững phù hợp và trả tham chiếu nhỏ. Result backend lúc đó phục vụ theo dõi thực thi, còn cơ sở dữ liệu hoặc kho tệp quyết định dữ liệu nghiệp vụ được lưu bao lâu và ai được phép đọc. Việc xóa kết quả task không nên xóa nhầm báo cáo đã cam kết lưu giữ.

## 9. Giao nhận, thử lại và tác dụng phụ

Phép cộng trong bài là thuần và cho cùng một kết quả với cùng một đầu vào. Đó là một ví dụ dễ kiểm soát. Các task thực tế như ghi cơ sở dữ liệu, tạo hóa đơn hoặc chuyển tệp có tác dụng phụ nên khó hơn nhiều.

Ba cơ chế thường bị gộp nhầm:

- **Publish retry:** producer thử gửi lại khi gặp lỗi vận chuyển.
- **Task retry:** worker chủ động đánh dấu cần thực thi lại sau một lỗi xử lý có thể phục hồi.
- **Redelivery:** broker có thể giao lại thông điệp theo cơ chế xác nhận và điều kiện lỗi của transport, worker.

Không coi một trong ba cơ chế này là bảo đảm công việc chỉ chạy một lần. Thời điểm xác nhận, các tùy chọn worker và transport làm thay đổi hành vi khi tiến trình chết. Chỉ bật một tùy chọn xác nhận muộn không đủ để có chống mất dữ liệu lẫn chống trùng trong mọi tình huống.

Với tác dụng phụ, cần thiết kế idempotency ở nơi tác dụng phụ được ghi nhận. Ví dụ một thao tác hoàn tất báo cáo có thể dùng khóa nghiệp vụ được bảo vệ bằng ràng buộc duy nhất hoặc cập nhật có điều kiện trong transaction. Cờ “đã xử lý” ghi rời khỏi tác dụng phụ vẫn có thể để lại khoảng trống. Mã task Celery do người gọi tự đặt cũng không phải cơ chế khử trùng tự động khi publish cùng mã nhiều lần.

Chỉ thử lại những lỗi được phân loại là tạm thời, với số lần và thời gian chờ hữu hạn. Dữ liệu không đúng hợp đồng phải được sửa hoặc từ chối, không thử lại mãi. Nếu cần retry một task có tác dụng phụ, chứng minh trước rằng lần chạy lặp không làm nhân đôi kết quả nghiệp vụ.

## 10. Kiểm thử ranh giới mà không phát thông điệp

Kiểm thử đầu tiên không cần tạo Celery application. Dùng mock cho client gửi và factory đọc kết quả, sau đó kiểm tra những gì adapter yêu cầu chúng thực hiện. Các đoạn dưới đây chỉ là mã minh họa; bài không yêu cầu thực thi chúng.

```python
# tests/test_celery_adapter.py
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from reports.celery_adapter import CeleryReportJobs, ResultContractError
from reports.core import SummaryRequest, TASK_NAME


class CeleryReportJobsTests(unittest.TestCase):
    def setUp(self):
        self.client = Mock(spec=["send_task"])
        self.result_factory = Mock()
        self.jobs = CeleryReportJobs(self.client, self.result_factory)

    def test_submit_uses_stable_name_and_json_payload(self):
        self.client.send_task.return_value = SimpleNamespace(id="job-demo-01")
        request = SummaryRequest("rp-demo-01", (120000, 80000, 50000))

        ticket = self.jobs.submit(request)

        self.assertEqual(ticket.task_id, "job-demo-01")
        self.client.send_task.assert_called_once_with(
            TASK_NAME,
            kwargs={
                "payload": {
                    "report_id": "rp-demo-01",
                    "amounts": [120000, 80000, 50000],
                }
            },
        )
        self.result_factory.assert_not_called()

    def test_success_reads_from_explicit_application(self):
        self.result_factory.return_value = SimpleNamespace(
            state="SUCCESS",
            result={"report_id": "rp-demo-01", "count": 3, "total": 250000},
        )

        snapshot = self.jobs.inspect("job-demo-01")

        self.result_factory.assert_called_once_with(
            "job-demo-01", app=self.client
        )
        self.assertEqual(snapshot.status, "succeeded")
        self.assertEqual(snapshot.output["total"], 250000)
        self.client.send_task.assert_not_called()

    def test_pending_is_not_reported_as_running(self):
        self.result_factory.return_value = SimpleNamespace(state="PENDING")

        snapshot = self.jobs.inspect("job-demo-01")

        self.assertEqual(snapshot.status, "unknown_or_pending")
        self.assertIsNone(snapshot.output)

    def test_failure_does_not_expose_exception(self):
        self.result_factory.return_value = SimpleNamespace(
            state="FAILURE",
            result=RuntimeError("synthetic internal detail"),
        )

        snapshot = self.jobs.inspect("job-demo-01")

        self.assertEqual(snapshot.status, "failed")
        self.assertEqual(snapshot.error_code, "REPORT_TASK_FAILED")
        self.assertIsNone(snapshot.output)

    def test_bad_result_is_a_contract_error(self):
        self.result_factory.return_value = SimpleNamespace(
            state="SUCCESS",
            result={"report_id": "rp-demo-01", "count": 3, "total": "250000"},
        )

        with self.assertRaises(ResultContractError):
            self.jobs.inspect("job-demo-01")
```

Những kiểm thử này chứng minh adapter sử dụng đúng hợp đồng gọi client và ánh xạ dữ liệu đúng theo các tình huống giả lập. Chúng **không chứng minh** message đã được serialize đúng bởi Celery, broker có kết nối được hay worker đã đăng ký task.

Có thể kiểm tra phần nghiệp vụ thuần riêng biệt:

```python
# tests/test_report_core.py
import unittest

from reports.core import SummaryRequest, summarize


class ReportCoreTests(unittest.TestCase):
    def test_summary_of_synthetic_amounts(self):
        request = SummaryRequest("rp-demo-01", (120000, 80000, 50000))
        self.assertEqual(
            summarize(request),
            {"report_id": "rp-demo-01", "count": 3, "total": 250000},
        )

    def test_boolean_is_not_an_amount(self):
        with self.assertRaises(ValueError):
            SummaryRequest("rp-demo-01", (True,))

    def test_payload_round_trip(self):
        original = SummaryRequest("rp-demo-01", (120000, 80000, 50000))
        decoded = SummaryRequest.from_payload(original.to_payload())
        self.assertEqual(decoded, original)
```

Một phép kiểm tra cục bộ khác là xác nhận wrapper đăng ký đúng tên và gọi đúng nghiệp vụ mà không dựng worker:

```python
# tests/test_task_registration.py
import unittest
from unittest.mock import Mock

from reports.core import TASK_NAME
from reports.tasks import register_tasks


class TaskRegistrationTests(unittest.TestCase):
    def test_wrapper_contract_without_celery_runtime(self):
        fake_app = Mock(spec=["task"])
        # Decorator giả trả nguyên hàm Python, không tạo hay gửi Celery task.
        fake_app.task.return_value = lambda function: function

        wrapper = register_tasks(fake_app)
        output = wrapper({
            "report_id": "rp-demo-01",
            "amounts": [120000, 80000, 50000],
        })

        fake_app.task.assert_called_once_with(
            name=TASK_NAME, ignore_result=False
        )
        self.assertEqual(output["count"], 3)
        self.assertEqual(output["total"], 250000)
```

Decorator giả không mô phỏng cơ chế registry, serialization hoặc cơ chế xử lý lỗi của Celery. Do đó đây là kiểm thử hợp đồng wrapper, không phải kiểm thử worker thật. Khi một dự án có môi trường tích hợp riêng được cấp phép, cần một lớp kiểm thử khác cho broker, routing, đăng ký task và backend. Không dùng thành công của mock, eager mode hoặc memory transport trong một tiến trình để tuyên bố hệ thống phân tán đã được kiểm chứng.

## Sản phẩm mẫu: mô phỏng đầu-cuối một báo cáo

Bối cảnh là yêu cầu `rp-demo-01` với ba khoản 120.000, 80.000 và 50.000 đồng. Sản phẩm gồm các module `reports.core`, `reports.celery_adapter`, `reports.tasks` đã định nghĩa ở trên và đoạn ghép dưới đây. Đầu ra cần thể hiện đủ tiếp nhận, chưa có kết quả, xử lý wrapper và đọc được tổng 250.000 đồng. Đây là **mô phỏng ranh giới bằng Python và mock**, không phải tích hợp Celery thật: không tạo Celery application, không kết nối broker/backend, không khởi động worker.

```python
# demo_local.py — chỉ ghép các thành phần giả trong cùng tiến trình.
from types import SimpleNamespace
from unittest.mock import Mock

from reports.celery_adapter import CeleryReportJobs
from reports.core import SummaryRequest, TASK_NAME
from reports.tasks import register_tasks


def demonstrate_adapter_path() -> dict:
    client = Mock(spec=["send_task"])
    client.send_task.return_value = SimpleNamespace(id="job-demo-01")
    result_factory = Mock(return_value=SimpleNamespace(state="PENDING"))
    jobs = CeleryReportJobs(client, result_factory)

    request = SummaryRequest.from_payload({
        "report_id": "rp-demo-01",
        "amounts": [120000, 80000, 50000],
    })
    ticket = jobs.submit(request)
    before = jobs.inspect(ticket.task_id)

    fake_app = Mock(spec=["task"])
    fake_app.task.return_value = lambda function: function
    wrapper = register_tasks(fake_app)
    sent = client.send_task.call_args
    assert sent.args == (TASK_NAME,)
    output = wrapper(**sent.kwargs["kwargs"])
    result_factory.return_value = SimpleNamespace(state="SUCCESS", result=output)
    after = jobs.inspect(ticket.task_id)

    # Nhánh biên: bool không phải số tiền, nên không gửi thêm lần nào.
    try:
        invalid = SummaryRequest("rp-invalid", (True,))
        jobs.submit(invalid)
    except ValueError:
        rejected = "ValueError"
    else:
        raise AssertionError("boolean amount must be rejected")

    client.send_task.assert_called_once_with(
        TASK_NAME, kwargs={"payload": request.to_payload()}
    )
    result_factory.assert_called_with(ticket.task_id, app=client)
    return {
        "task_id": ticket.task_id,
        "before": before.status,
        "after": after.status,
        "output": after.output,
        "invalid_input": rejected,
    }


if __name__ == "__main__":
    print(demonstrate_adapter_path())
```

Giá trị trả về mong đợi, trình bày dưới dạng JSON:

```json
{
  "task_id": "job-demo-01",
  "before": "unknown_or_pending",
  "after": "succeeded",
  "output": {"report_id": "rp-demo-01", "count": 3, "total": 250000},
  "invalid_input": "ValueError"
}
```

Ba quyết định thiết kế cần đối chiếu:

1. **Giữ nguyên hợp đồng gửi:** lấy payload từ lời gọi đã được mock ghi nhận rồi chuyển vào wrapper, nhờ đó kiểm tra cả tên task lẫn cấu trúc `kwargs`, không dựng một đầu vào khác để che lỗi adapter.
2. **Tách đường quan sát:** thay trạng thái của result factory sau bước xử lý; `before` không được ghi là “đang chạy” khi chỉ có `PENDING`, còn kết quả cuối vẫn qua `validate_output()`.
3. **Tiêm mọi điểm I/O:** client, decorator và result factory đều giả; phép cộng và xác thực là mã nghiệp vụ thật. Vì vậy kết quả này chỉ chứng minh sự khớp nhau của các ranh giới mã, không chứng minh routing, serialization hay kết nối mạng.

Nhánh ngoại lệ từ chối `(True,)` ngay tại producer và xác nhận chỉ có một lần gửi giả hợp lệ. Nếu worker nhận payload sai từ một producer khác, `from_payload()` trong wrapper vẫn từ chối; adapter chỉ được trả `failed` khi backend thực sự ghi `FAILURE`, không khi một lần đọc backend bị lỗi.

## Lỗi thường gặp và cách sửa

Khi tích hợp gặp vấn đề, xác định nó nằm ở đường gửi, đường chạy hay đường đọc trước. Có thể dùng bảng sau để định hướng kiểm tra cấu hình và dữ liệu quan sát đã có, không cần phát thêm công việc thật để thử vận may.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Bằng chứng cần đối chiếu | Cách sửa cụ thể |
| --- | --- | --- | --- |
| Producer có task ID nhưng không thấy thực thi | Sai queue hoặc worker không tiêu thụ; công việc không tiến triển dù đã có mã | Tên task, queue được route tới, queue worker được cấu hình tiêu thụ | Sửa route và tập queue worker tiêu thụ cho khớp trong cấu hình; không dùng task ID làm bằng chứng đã chạy |
| Worker báo task chưa đăng ký | Sai tên hoặc module đăng ký chưa được nạp; worker không tìm được hàm xử lý | Tên trong thông điệp so với registry tại lúc khởi tạo worker | Dùng chung `TASK_NAME`, gọi `register_tasks()` ở bootstrap của worker; kiểm tra hợp đồng decorator bằng mock |
| Task nhận đối số không đúng | Đổi hợp đồng không đồng bộ hoặc nhầm `args`/`kwargs`; wrapper không nhận được payload hợp lệ | Chữ ký wrapper và payload phiên bản producer tạo ra | Giữ `kwargs={"payload": request.to_payload()}` khớp chữ ký; xác thực lại bằng `from_payload()` và dùng tên phiên bản mới khi đổi không tương thích |
| Worker thành công nhưng phía đọc luôn `PENDING` | Khác backend, bỏ qua kết quả, hết hạn hoặc sai task ID; giao diện có thể chờ vô hạn | Cấu hình backend ở hai phía, task ID đã lưu, chính sách lưu kết quả | Truyền đúng `app` cho result handle, đồng nhất backend, giữ kết quả khi cần; dùng bản ghi ứng dụng để nhận diện công việc và chính sách quá hạn |
| Có `SUCCESS` nhưng giao diện không hiển thị | Kết quả sai schema hoặc người gọi thiếu quyền; trả thẳng dữ liệu có thể làm lộ thông tin | Lỗi hợp đồng, dữ liệu kết quả an toàn, liên kết chủ sở hữu | Giữ `validate_output()` và kiểm tra chủ sở hữu; sửa producer/worker theo schema đã chốt, không bỏ kiểm tra quyền để làm mất lỗi |
| Request HTTP bị chậm | Chờ `.get()`, publish chậm hoặc backend đọc chậm; tài nguyên request bị giữ lâu | Ranh giới I/O và thời gian từng bước, không chỉ tổng thời gian request | Bỏ chờ kết quả task trong route, trả tiếp nhận rồi tra cứu riêng; đặt timeout I/O và chuyển I/O đồng bộ khỏi event loop khi cần |
| Báo cáo bị xử lý lặp | Gửi lại, retry hoặc redelivery; tác dụng phụ có thể bị nhân đôi | Khóa nghiệp vụ, log các lần gửi và các lần task chạy, trạng thái transaction | Dùng khóa nghiệp vụ và ràng buộc duy nhất hoặc cập nhật có điều kiện cùng transaction với tác dụng phụ; không chỉ tái sử dụng task ID |

Log nên liên kết ít nhất task name, task ID, report ID, vai trò tiến trình và kết quả từng bước. Những mã này có thể dùng để nối đường đi của một công việc. Không ghi toàn bộ payload nếu nó có thể chứa dữ liệu riêng tư; không ghi URL kết nối có thông tin đăng nhập hoặc traceback ra phản hồi người dùng.

Cần phân biệt rõ các mốc “đã tạo mã”, “publish hoàn tất theo client”, “worker bắt đầu”, “worker kết thúc” và “người đọc lấy được kết quả”. Không gộp tất cả thành một nhãn “đã gửi thành công”. Khi đổi cấu trúc payload không tương thích, giữ worker hiểu phiên bản cũ trong giai đoạn chuyển tiếp hoặc chuyển sang tên task phiên bản mới với chiến lược xử lý công việc cũ còn trong queue.

## Bài thực hành

Chỉ viết hoặc suy luận trên dữ liệu tổng hợp và mock; không phát task, tạo kết nối hoặc khởi động worker. Bốn bài độc lập được xếp từ kiểm tra hợp đồng đến thiết kế tích hợp.

1. **Hợp đồng cơ bản:** Payload là `{"report_id": "rp-basic-02", "amounts": [0, 15, 25]}`. Viết các giá trị mong đợi của `from_payload()`, `to_payload()` và `summarize()`; nêu kiểu của `amounts` ở hai phía và đơn vị của `total`.
2. **Dữ liệu biên:** Với cùng `report_id="rp-boundary"`, xét riêng bốn danh sách `[]`, `[True]`, `[1000000001]` và danh sách đúng 100 số `1000000000`. Lập bảng nhận/từ chối, lý do và kết quả `count`, `total` nếu hợp lệ. Viết một khẳng định kiểm thử cho danh sách rỗng; không gộp các trường hợp thành một yêu cầu.
3. **Quan sát qua mock:** Tạo adapter với client giả và result factory giả cho `job-retry-03`. Lần đầu factory trả `RETRY`; lần sau trả `SUCCESS` với `{"report_id": "rp-retry-03", "count": 1, "total": "10"}`. Viết kiểm thử chứng minh lần đầu không có output, lần sau bị từ chối vì sai hợp đồng, và không có lời gọi gửi task nào.
4. **Rà soát cấu hình:** Producer giả lập route task `learning.reports.summarize.v1` vào queue `learning.reports`; worker cũng đăng ký tên đó nhưng chỉ tiêu thụ `learning.archive`. Worker ghi vào backend mang nhãn `sandbox-A`, còn API đọc nhãn `sandbox-B`. Các nhãn chỉ là dữ kiện trên giấy, không phải địa chỉ kết nối. Xuất bảng hiệu chỉnh cho tên task, queue, backend và phạm vi kiểm thử; chỉ ra hai lỗi độc lập, thứ tự đối chiếu và vì sao sửa một lỗi chưa đủ chứng minh kết quả đã đọc được.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. `from_payload()` tạo `SummaryRequest("rp-basic-02", (0, 15, 25))`; `to_payload()` trả lại payload ban đầu với list JSON. `summarize()` trả `{"report_id": "rp-basic-02", "count": 3, "total": 40}`. Nội bộ dùng tuple để giữ yêu cầu bất biến; payload dùng list tương thích JSON. `total` là số nguyên, đơn vị đồng.
2. Bảng đối chiếu:

   | Dữ liệu `amounts` | Kết luận | Lý do hoặc đầu ra |
   | --- | --- | --- |
   | `[]` | Từ chối | Cần ít nhất 1 phần tử |
   | `[True]` | Từ chối | `type(True)` là `bool`, không phải `int` đúng hợp đồng |
   | `[1000000001]` | Từ chối | Vượt trần 1.000.000.000 đồng/phần tử |
   | 100 số `1000000000` | Nhận | `count=100`, `total=100000000000`, đều nằm đúng biên cho phép |

   Trong một phương thức của `unittest.TestCase`, có thể viết:

   ```python
   with self.assertRaises(ValueError):
       SummaryRequest.from_payload({"report_id": "rp-boundary", "amounts": []})
   ```

   Kiểm tra qua `from_payload()` bao phủ cả chuyển list JSON thành tuple và quy tắc độ dài.
3. Một phương thức kiểm thử dùng lại các import của mục kiểm thử adapter:

   ```python
   def test_retry_then_invalid_success(self):
       client = Mock(spec=["send_task"])
       factory = Mock(side_effect=[
           SimpleNamespace(state="RETRY"),
           SimpleNamespace(state="SUCCESS", result={
               "report_id": "rp-retry-03", "count": 1, "total": "10"
           }),
       ])
       jobs = CeleryReportJobs(client, factory)
       snapshot = jobs.inspect("job-retry-03")
       self.assertEqual(snapshot.status, "retrying")
       self.assertIsNone(snapshot.output)
       with self.assertRaises(ResultContractError):
           jobs.inspect("job-retry-03")
       client.send_task.assert_not_called()
   ```

   `RETRY` không phải kết quả cuối; `SUCCESS` cũng không cho phép bỏ kiểm tra schema. Chuỗi `"10"` phải bị từ chối thay vì âm thầm đổi sang số.
4. Bảng hiệu chỉnh:

   | Ranh giới | Cấu hình hoặc tiêu chí đúng | Phạm vi kết luận |
   | --- | --- | --- |
   | Tên task | Giữ cả hai phía là `learning.reports.summarize.v1` | Không có lỗi tên trong dữ kiện |
   | Queue | Worker tiêu thụ `learning.reports`, khớp route producer | Sửa lỗi đường gửi/nhận |
   | Backend | API đọc `sandbox-A`, khớp nơi worker ghi, với chính sách lưu kết quả phù hợp | Sửa lỗi đường quan sát |
   | Kiểm thử | Mock kiểm tra tên và kwargs, wrapper giả kiểm tra đầu ra; không phát task | Chỉ xác minh hợp đồng mã và cấu hình trên giấy, chưa xác minh mạng hay registry thật |

   Đối chiếu đường gửi trước để tìm queue lệch, rồi đường quan sát để tìm backend lệch. Đây là hai lỗi độc lập: đúng queue không làm API đọc đúng backend; đúng backend cũng không khiến worker tự tiêu thụ queue còn sai. Không dùng một lần mock thành công để tuyên bố triển khai phân tán đã hoạt động.

</details>

## Câu hỏi tự kiểm tra

1. Producer dùng tên `learning.reports.summarize.v1`, nhưng worker đăng ký `learning.report.summarize.v1`. Thành phần nào phát hiện khác biệt và adapter trả về task ID có chứng minh worker hiểu task không?
2. Với dữ liệu `rp-demo-01` và ba số tiền 120.000, 80.000, 50.000 đồng, kết quả mong đợi là gì và vì sao `total` không dùng số thực?
3. Một người gọi đưa task ID không được ứng dụng ghi nhận. Backend trả `PENDING`. Ứng dụng có được kết luận công việc đang đợi chạy không? Cần kiểm tra điều gì trước khi trả thông tin cho người gọi?
4. Hai tiến trình cùng cấu hình `memory://` và `cache+memory://`. Chúng có vì thế chia sẻ được queue và kết quả không?
5. Worker đã ghi `SUCCESS`, nhưng backend tạm thời không truy cập được khi API đọc lại. Có nên trả `REPORT_TASK_FAILED` không?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Worker tra registry khi xử lý thông điệp và không tìm được tên producer yêu cầu. Task ID chỉ định danh lần gửi, không chứng minh worker có đăng ký task; cần đối chiếu chính xác tên và bước nạp module.
2. Kết quả là `{"report_id": "rp-demo-01", "count": 3, "total": 250000}`. `total` là số nguyên theo đơn vị đồng để không đưa sai số biểu diễn số thực nhị phân vào phép cộng tiền giả lập.
3. Không. `PENDING` có nhiều cách giải thích. Trước hết phải xác định công việc có thuộc ứng dụng và người gọi có quyền đọc hay không, sau đó mới diễn giải trạng thái quan sát được; backend không thay kho dữ liệu phân quyền.
4. Không. Bộ nhớ ở hai tiến trình là hai vùng riêng, không phải dịch vụ trung gian dùng chung. Hai URL giống nhau chỉ mô tả cùng loại transport/backend, không tạo vùng bộ nhớ dùng chung.
5. Không. Đó là lỗi quan sát hạ tầng, không phải bằng chứng task thất bại. Cần phản hồi lỗi dịch vụ theo hợp đồng ứng dụng và cho phép tra cứu lại theo chính sách phù hợp, không ghi đè kết quả nghiệp vụ thành thất bại.

</details>

## Checklist trước khi xuất bản

- [ ] Tên task producer gửi khớp tên wrapper đăng ký, kể cả phiên bản `.v1`.
- [ ] Payload chỉ có `report_id` và `amounts`; worker xác thực lại cấu trúc và dữ liệu sau giải mã.
- [ ] Dữ liệu rỗng, bool và số tiền vượt trần bị từ chối; biên 100 phần tử được tính đúng.
- [ ] Route producer và tập queue worker tiêu thụ được đối chiếu rõ; không coi route là lệnh cấu hình worker.
- [ ] Result handle gắn đúng Celery application; backend và chính sách giữ kết quả phù hợp giữa hai vai trò.
- [ ] `PENDING`, lỗi đọc backend và `FAILURE` được phân biệt, không gộp thành “đang chạy” hoặc “thất bại”.
- [ ] Tầng ứng dụng kiểm tra chủ sở hữu trước khi tra kết quả; chỉ trả dữ liệu đúng schema và mã lỗi an toàn.
- [ ] Route không chờ task bằng `.get()`; điểm I/O đồng bộ có chính sách timeout và không chặn event loop ngoài dự kiến.
- [ ] Nguy cơ publish retry, task retry và redelivery được ghi nhận; tác dụng phụ có thiết kế chống trùng ở nơi ghi dữ liệu.
- [ ] Ví dụ và kiểm thử chỉ dùng mock, dữ liệu tổng hợp; không có thông tin đăng nhập, phát task thật hoặc tuyên bố mock đã kiểm chứng hệ thống phân tán.

## Kết luận

Tích hợp Celery qua adapter giữ cho ứng dụng Python có một ranh giới rõ: nghiệp vụ tạo yêu cầu và hiểu kết quả, adapter nói chuyện với Celery, broker chuyển thông điệp, worker thực thi, backend phục vụ quan sát. Sự liên thông đòi hỏi đồng thuận về tên task, hợp đồng JSON, routing, môi trường và kho kết quả, không chỉ cùng dùng một thư viện.

Thiết kế đáng tin cậy còn phải phân biệt tiếp nhận với hoàn thành, `PENDING` với một công việc thực sự đang đợi, lỗi quan sát với lỗi xử lý và retry với chống trùng. Các kiểm thử mock trong bài xác minh ranh giới mà không gây tác dụng phụ; chúng là một lớp kiểm chứng có phạm vi rõ ràng, không thay thế kiểm thử tích hợp có kiểm soát của một triển khai thực tế.

## Tài liệu tham khảo

- [Celery — Calling Tasks](https://docs.celeryq.dev/en/stable/userguide/calling.html): Tra cách gọi bằng tên task, `args`/`kwargs`, serializer và xử lý lỗi gửi thông điệp.
- [Celery — Configuration and defaults](https://docs.celeryq.dev/en/stable/userguide/configuration.html): Tra `broker_url`, `result_backend`, routing, theo dõi trạng thái và thời hạn kết quả.
- [Celery — celery.result](https://docs.celeryq.dev/en/stable/reference/celery.result.html): Tra `AsyncResult`, trạng thái, thuộc tính kết quả và hành vi chờ của `get()`.
- [Python — unittest.mock](https://docs.python.org/3/library/unittest.mock.html): Tra `Mock`, `spec`, `side_effect` và các khẳng định lời gọi để kiểm thử adapter không có dịch vụ ngoài.
