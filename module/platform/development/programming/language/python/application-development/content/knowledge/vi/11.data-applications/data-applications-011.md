# Thực hành xây dựng giao diện Streamlit có gửi công việc, theo dõi trạng thái và kiểm thử lỗi dịch vụ

> **Trọng tâm bài học:** Xây dựng một giao diện Streamlit gửi công việc tới FastAPI, giữ mã công việc qua các lần chạy lại và phân loại được lỗi dịch vụ khi theo dõi kết quả. **Nguyên tắc cốt lõi:** Tách việc tiếp nhận yêu cầu khỏi việc hoàn thành tác vụ; khi chưa biết kết quả POST, giữ nguyên khóa chống gửi trùng và dữ liệu, còn khi GET lỗi thì giữ trạng thái hợp lệ gần nhất thay vì tự kết luận công việc thất bại.

## Mục tiêu học tập

- Thiết kế hợp đồng POST/GET với bốn trạng thái công việc và xác định điều kiện hợp lệ của kết quả.
- Xây dựng giao diện dùng `st.session_state` để tách yêu cầu chưa xác nhận khỏi công việc đã có mã.
- Áp dụng khóa chống gửi trùng cho lần gửi lại sau timeout mà không thay dữ liệu đã chốt.
- Kiểm thử riêng lỗi mạng, lỗi HTTP, lỗi cấu trúc phản hồi và lỗi xử lý công việc bằng đối tượng truyền tải giả.
- Kiểm chứng giới hạn của bản demo một tiến trình và đề xuất cách lưu trữ, phân quyền, phục hồi trước khi phát hành.

Một giao diện dữ liệu không chỉ cần hiển thị kết quả khi mọi thứ hoạt động. Nó còn phải trả lời được ba câu hỏi: yêu cầu đã được nhận chưa, công việc đang ở đâu và người dùng có thể làm gì khi dịch vụ không phản hồi.

Bài thực hành này dùng **Streamlit** để xây dựng giao diện gửi một danh sách số tới API Python. API tạo công việc chạy nền, trả mã công việc ngay, rồi cung cấp trạng thái qua một điểm truy cập riêng. Người học sẽ kiểm thử cả lỗi kết nối, lỗi HTTP, dữ liệu phản hồi sai và lỗi xảy ra bên trong công việc.

Đây là một lát cắt nhỏ nhưng đầy đủ của phát triển ứng dụng Python: quản lý môi trường, phân chia giao diện với dịch vụ, hợp đồng API, tác vụ nền và kiểm thử. Bản demo chạy trên một máy; các giới hạn khi triển khai thật được chỉ rõ ở cuối bài.

## 1. Bài toán và tiêu chí hoàn thành

### Tình huống

Nhóm vận hành cần một màn hình nhập số liệu để tính số phần tử, tổng và trung bình. Phép tính thực tế có thể thay bằng phân tích một tệp lớn hoặc gọi một hệ thống khác, nên không được giữ trình duyệt chờ toàn bộ thời gian xử lý.

Trong bài này:

- Mỗi dòng nhập chứa một số hữu hạn, từ 1 đến 1.000 dòng; trị tuyệt đối mỗi số không quá 1.000.000.
- `POST /jobs` tiếp nhận dữ liệu và trả một bản ghi công việc với HTTP `202`.
- `GET /jobs/{job_id}` đọc tiến độ và kết quả hiện tại.
- Giao diện giữ lại mã công việc qua các lần chạy lại của Streamlit.
- Nút cập nhật chỉ đọc trạng thái, không gửi lại công việc.
- Một chế độ demo cố ý làm công việc thất bại để kiểm thử đường lỗi.

Với đầu vào `10`, `20`, `30`, kết quả thành công phải là `count = 3`, `sum = 60`, `mean = 20`. Đây là dữ liệu mẫu của bài, không phải kết quả đã được chạy xác nhận trong một môi trường triển khai cụ thể.

### Tiêu chí nghiệm thu

| Tình huống | Hành vi cần có |
|---|---|
| Dữ liệu sai | Báo lỗi tại giao diện, chưa gọi API |
| API chấp nhận | Lưu mã công việc, hiển thị trạng thái và tiến độ |
| Nhấn cập nhật | Chỉ gọi GET cho đúng mã đang theo dõi |
| POST hết thời gian chờ | Không kết luận yêu cầu chưa được nhận; giữ nguyên khóa chống gửi trùng |
| GET bị lỗi mạng hoặc HTTP 503 | Giữ trạng thái đã biết; báo không cập nhật được |
| Công việc trả `failed` | Hiển thị lỗi công việc, không coi đó là lỗi kết nối |
| Phản hồi HTTP 200 nhưng sai cấu trúc | Báo lỗi hợp đồng, không hiển thị kết quả giả |
| Công việc kết thúc | Cho phép chủ động bắt đầu một công việc mới |

## 2. Thiết kế luồng trước khi viết giao diện

```mermaid
flowchart TD
    U["Người dùng nhập dữ liệu"] --> V["Streamlit kiểm tra đầu vào"]
    V --> P["Chốt payload và Idempotency-Key trong phiên"]
    P --> A["POST /jobs tới FastAPI"]
    A --> R["Ghi nhận nguyên tử khóa và công việc"]
    R --> J["Trả 202 và mã công việc cho Streamlit"]
    R --> W["Tác vụ nền cập nhật trạng thái và kết quả"]
    J --> G["Nút cập nhật gọi GET theo mã đã lưu"]
    W --> G
    G --> D["Kiểm tra hợp đồng rồi hiển thị trạng thái"]
    G --> E["GET lỗi: giữ trạng thái hợp lệ gần nhất"]
    A --> T["POST timeout: giữ khóa và payload để tra cứu hoặc gửi lại"]
    T --> A
```

Nhánh timeout không tự động chạy lại: người dùng chủ động gửi lại cùng yêu cầu sau khi xem cảnh báo. Nút cập nhật đi theo nhánh GET, không quay lại bước chốt payload hay phát sinh POST mới.

`202 Accepted` chỉ có nghĩa là yêu cầu được tiếp nhận, **không** có nghĩa là phép tính đã thành công. Trạng thái công việc được theo dõi riêng:

```text
queued ──► running ──► succeeded
                   └► failed
```

Hai trạng thái cuối là trạng thái kết thúc. Trong hợp đồng của bài, công việc đã kết thúc không quay về `running`. Phần trăm tiến độ là thông tin do dịch vụ cung cấp, không phải bộ đếm thời gian do giao diện tự đoán.

### Hợp đồng phản hồi

Cả POST và GET trả cùng một cấu trúc:

```json
{
  "id": "00000000-0000-4000-8000-000000000001",
  "status": "queued",
  "progress": 0,
  "result": null,
  "error": null
}
```

- `id`: chuỗi UUID nhận diện công việc.
- `status`: một trong `queued`, `running`, `succeeded`, `failed`.
- `progress`: số nguyên từ 0 đến 100.
- `result`: chỉ có khi thành công, gồm `count`, `sum`, `mean`.
- `error`: chỉ có khi thất bại, gồm mã lỗi công khai `code` và thông báo đã được dịch vụ kiểm soát `message`.

Khi `succeeded`, tiến độ phải là 100. Khi `failed`, tiến độ có thể nhỏ hơn 100, `result` phải là `null`. Không được dùng một trường kết quả cũ để hiển thị như kết quả của lần xử lý mới.

### Vì sao cần khóa chống gửi trùng?

Nếu POST hết thời gian chờ, có ít nhất hai khả năng: dịch vụ chưa nhận được yêu cầu, hoặc đã nhận nhưng phản hồi không về tới giao diện. Tạo khóa mới rồi gửi lại có thể tạo hai công việc.

Giao diện vì vậy tạo một `Idempotency-Key` trước lần gửi đầu tiên và giữ cùng khóa, cùng dữ liệu cho mọi lần gửi lại của **một yêu cầu logic**. API phải thực hiện hợp đồng này:

- Cùng khóa, cùng dữ liệu: trả lại công việc cũ.
- Cùng khóa, khác dữ liệu: trả HTTP `409 Conflict`.
- Chỉ yêu cầu mới do người dùng chủ động bắt đầu mới có khóa mới.

Chỉ thêm một header ở phía giao diện là chưa đủ. Chính dịch vụ phải lưu và kiểm tra khóa một cách nguyên tử. Phần API bên dưới thực hiện điều đó trong bộ nhớ để minh họa.

## 3. Chuẩn bị môi trường và API thực hành

### 3.1. Cấu trúc và phụ thuộc

Tạo một thư mục thực hành với các tệp sau. Các đoạn mã trong bài là nội dung để người học lưu thành tệp trong thư mục đó.

```text
job-ui-lab/
├── api.py
├── service_client.py
├── app.py
└── tests/
    └── test_service_client.py
```

Dùng Python 3.10 trở lên và một môi trường ảo riêng:

```bash
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell, dùng thay cho dòng kích hoạt phía trên:
# .\.venv\Scripts\Activate.ps1

python -m pip install streamlit fastapi uvicorn requests pytest
```

Chọn interpreter của `.venv` trong trình soạn thảo. Sau khi cài đặt và chạy kiểm thử thành công trên máy thực hành, ghi nhận phiên bản phụ thuộc theo quy trình khóa phụ thuộc của dự án. Không coi một lệnh cài gói không chốt phiên bản là bản dựng tái lập cho môi trường sản xuất.

### 3.2. API minh họa: `api.py`

API chỉ cho phép một yêu cầu chứa tối đa 1.000 số và giới hạn độ lớn từng số. Ngoài kiểm tra ở giao diện, dịch vụ vẫn phải kiểm tra lại vì người gọi có thể bỏ qua giao diện.

```python
from copy import deepcopy
from math import isfinite
from threading import Lock
from typing import Annotated
from uuid import uuid4
import logging
import time

from fastapi import BackgroundTasks, FastAPI, Header, HTTPException
from pydantic import BaseModel


app = FastAPI()
logger = logging.getLogger(__name__)
lock = Lock()
jobs: dict[str, dict] = {}
# Khóa -> (dấu vân tay dữ liệu, mã công việc)
request_keys: dict[str, tuple[tuple, str]] = {}


class JobRequest(BaseModel):
    numbers: list[float]
    simulate_failure: bool = False


def update_job(job_id: str, **changes) -> None:
    with lock:
        jobs[job_id].update(changes)


def run_job(job_id: str, numbers: list[float], fail: bool) -> None:
    try:
        update_job(job_id, status="running")
        total = 0.0
        for index, number in enumerate(numbers, start=1):
            # Chỉ để người học quan sát được trạng thái đang chạy.
            time.sleep(0.03)
            if fail and index > len(numbers) // 2:
                raise RuntimeError("Intentional demo failure")
            total += number
            update_job(
                job_id,
                progress=min(99, int(index * 100 / len(numbers))),
            )
        update_job(
            job_id,
            status="succeeded",
            progress=100,
            result={
                "count": len(numbers),
                "sum": total,
                "mean": total / len(numbers),
            },
            error=None,
        )
    except Exception:
        # Chi tiết kỹ thuật chỉ nằm trong nhật ký của dịch vụ.
        logger.exception("Job failed: %s", job_id)
        update_job(
            job_id,
            status="failed",
            result=None,
            error={
                "code": "DEMO_TASK_FAILED",
                "message": "Không thể hoàn tất công việc minh họa.",
            },
        )


@app.post("/jobs", status_code=202)
def create_job(
    data: JobRequest,
    background: BackgroundTasks,
    idempotency_key: Annotated[str | None, Header()] = None,
):
    if not idempotency_key or not 16 <= len(idempotency_key) <= 128:
        raise HTTPException(422, "Idempotency-Key không hợp lệ")
    if not 1 <= len(data.numbers) <= 1000:
        raise HTTPException(422, "Cần từ 1 đến 1000 số")
    if any(not isfinite(x) or abs(x) > 1_000_000 for x in data.numbers):
        raise HTTPException(422, "Giá trị số ngoài phạm vi cho phép")

    fingerprint = (tuple(data.numbers), data.simulate_failure)
    with lock:
        previous = request_keys.get(idempotency_key)
        if previous is not None:
            old_fingerprint, job_id = previous
            if old_fingerprint != fingerprint:
                raise HTTPException(409, "Khóa đã được dùng cho dữ liệu khác")
            return deepcopy(jobs[job_id])

        job_id = str(uuid4())
        record = {
            "id": job_id,
            "status": "queued",
            "progress": 0,
            "result": None,
            "error": None,
        }
        jobs[job_id] = record
        request_keys[idempotency_key] = (fingerprint, job_id)
        response = deepcopy(record)

    background.add_task(
        run_job, job_id, list(data.numbers), data.simulate_failure
    )
    return response


@app.get("/jobs/{job_id}")
def get_job(job_id: str):
    with lock:
        if job_id not in jobs:
            raise HTTPException(404, "Không tìm thấy công việc")
        return deepcopy(jobs[job_id])
```

`Lock` bảo vệ việc kiểm tra khóa và tạo bản ghi khi nhiều luồng cùng truy cập. `deepcopy` giúp phản hồi là một ảnh chụp nhất quán thay vì tham chiếu tới từ điển đang được luồng nền sửa.

Ở đây, `BackgroundTasks` chạy sau khi gửi phản hồi nhưng **vẫn thuộc tiến trình dịch vụ**. Nó không phải hàng đợi bền vững, không bảo đảm sống sót khi máy chủ dừng, và không thích hợp để chạy tải tính toán CPU nặng trong sản xuất. Trong bài, thời gian chờ chỉ mô phỏng thao tác I/O. Chạy API demo bằng **một worker**:

```bash
python -m uvicorn api:app --host 127.0.0.1 --port 8000
```

Không thêm `--workers` vào lệnh demo: mỗi tiến trình sẽ có một từ điển `jobs` riêng, dẫn tới POST và GET có thể nhìn thấy dữ liệu khác nhau. Có thể mở `http://127.0.0.1:8000/docs` để quan sát hợp đồng API.

## 4. Tách lớp gọi dịch vụ khỏi Streamlit

Không rải `requests.post()` và xử lý JSON trong mọi nút bấm. Một lớp chuyển tiếp nhỏ giúp đặt thời gian chờ thống nhất, kiểm tra phản hồi một lần và kiểm thử lỗi mà không cần chạy trình duyệt.

Lưu thành `service_client.py`:

```python
from dataclasses import dataclass
from math import isfinite
from uuid import UUID
import re

import requests


STATES = {"queued", "running", "succeeded", "failed"}


class ServiceError(Exception):
    def __init__(
        self,
        kind: str,
        public_message: str,
        *,
        retryable: bool = False,
        status_code: int | None = None,
    ):
        super().__init__(public_message)
        self.kind = kind
        self.public_message = public_message
        self.retryable = retryable
        self.status_code = status_code


@dataclass(frozen=True)
class Job:
    id: str
    status: str
    progress: int
    result: dict | None
    error_code: str | None


def decode_job(data) -> Job:
    try:
        if not isinstance(data, dict):
            raise ValueError
        job_id = data["id"]
        if not isinstance(job_id, str):
            raise ValueError
        UUID(job_id)
        state = data["status"]
        if not isinstance(state, str) or state not in STATES:
            raise ValueError
        progress = data["progress"]
        if type(progress) is not int or not 0 <= progress <= 100:
            raise ValueError
        result, error = data["result"], data["error"]
        error_code = None

        if state == "succeeded":
            if progress != 100 or error is not None:
                raise ValueError
            if not isinstance(result, dict):
                raise ValueError
            count = result["count"]
            if type(count) is not int or not 1 <= count <= 1000:
                raise ValueError
            for field in ("sum", "mean"):
                value = result[field]
                if type(value) not in (int, float) or not isfinite(value):
                    raise ValueError
        elif state == "failed":
            if result is not None or not isinstance(error, dict):
                raise ValueError
            error_code = error["code"]
            if not isinstance(error_code, str):
                raise ValueError
            if not re.fullmatch(r"[A-Z0-9_]{1,64}", error_code):
                raise ValueError
            if not isinstance(error["message"], str):
                raise ValueError
        elif result is not None or error is not None:
            raise ValueError

        return Job(job_id, state, progress, result, error_code)
    except (KeyError, TypeError, ValueError, OverflowError):
        raise ServiceError(
            "protocol", "Dịch vụ trả dữ liệu không đúng hợp đồng."
        ) from None


class JobService:
    def __init__(self, base_url: str, transport=requests):
        self.base_url = base_url.rstrip("/")
        self.transport = transport

    def _request(self, method: str, path: str, **kwargs) -> Job:
        try:
            response = self.transport.request(
                method,
                self.base_url + path,
                timeout=(2, 5),
                allow_redirects=False,
                **kwargs,
            )
        except requests.Timeout:
            raise ServiceError(
                "timeout",
                "Hết thời gian chờ phản hồi. Chưa xác định được kết quả yêu cầu.",
                retryable=True,
            ) from None
        except requests.RequestException:
            raise ServiceError(
                "network", "Không kết nối được dịch vụ.", retryable=True
            ) from None

        code = response.status_code
        if not 200 <= code < 300:
            messages = {
                401: "Dịch vụ yêu cầu xác thực.",
                403: "Không có quyền thực hiện yêu cầu này.",
                404: "Không tìm thấy công việc hoặc điểm truy cập dịch vụ.",
                409: "Khóa gửi đã được dùng cho dữ liệu khác.",
                422: "Dịch vụ từ chối dữ liệu đầu vào.",
                429: "Dịch vụ đang giới hạn tần suất. Hãy chờ trước khi thử lại.",
                503: "Dịch vụ tạm thời không sẵn sàng.",
            }
            raise ServiceError(
                "http",
                messages.get(code, f"Không hoàn tất yêu cầu, HTTP {code}."),
                status_code=code,
                retryable=code in {408, 429, 500, 502, 503, 504},
            )
        try:
            data = response.json()
        except ValueError:
            raise ServiceError(
                "protocol", "Dịch vụ không trả về JSON hợp lệ."
            ) from None
        return decode_job(data)

    def submit(self, payload: dict, request_key: str) -> Job:
        return self._request(
            "POST",
            "/jobs",
            json=payload,
            headers={"Idempotency-Key": request_key},
        )

    def get(self, job_id: str) -> Job:
        # Chỉ dùng mã hợp lệ, không ghép một đường dẫn tùy ý vào URL.
        canonical_id = str(UUID(job_id))
        job = self._request("GET", f"/jobs/{canonical_id}")
        if UUID(job.id) != UUID(canonical_id):
            raise ServiceError(
                "protocol", "Mã công việc trong phản hồi không khớp yêu cầu."
            )
        return job
```

Thời gian chờ `(2, 5)` là thời gian chờ kết nối và thời gian chờ đọc của Requests, **không phải** giới hạn tổng thời gian từ đầu tới cuối hay thời gian chạy công việc. Việc xử lý nền có thể lâu hơn nhiều mà giao diện vẫn chỉ thực hiện các HTTP request ngắn.

Lớp này không hiển thị nội dung thô của `response.text`, trang HTML lỗi hay traceback lên màn hình. Nó cũng không tự động thử POST lần nữa. Quyết định thử lại phải đi cùng hợp đồng chống gửi trùng, không chỉ dựa vào việc gặp một ngoại lệ.

Phân biệt ba nhóm kết quả:

| Nhóm | Ví dụ | Ý nghĩa |
|---|---|---|
| Lỗi truyền tải | Timeout, không kết nối được | Chưa đọc được phản hồi HTTP đáng tin cậy |
| Lỗi HTTP/hợp đồng | 503, 403, JSON sai | Không có bản cập nhật trạng thái hợp lệ |
| Công việc thất bại | GET 200 với `status = failed` | Dịch vụ đã trả được trạng thái hợp lệ; tác vụ nghiệp vụ không thành công |

## 5. Xây dựng giao diện `app.py`

Streamlit chạy lại kịch bản khi người dùng tương tác. Biến cục bộ thông thường không đủ để giữ mã công việc. Dùng `st.session_state` cho trạng thái của **phiên người dùng**, không đặt một biến `current_job` toàn cục dùng chung cho tất cả người dùng.

Trong phiên có hai trạng thái khác nhau:

- `pending`: đã chốt dữ liệu và khóa gửi nhưng chưa nhận được phản hồi hợp lệ xác định công việc.
- `job`: đã nhận được bản ghi công việc từ dịch vụ.

Không cho sửa dữ liệu rồi dùng lại khóa của `pending`. Nếu kết quả POST chưa rõ, nút gửi lại dùng đúng bản dữ liệu đã chốt, không lấy dữ liệu mới từ ô nhập.

```python
from datetime import datetime, timezone
from math import isfinite
from uuid import uuid4
import os

import streamlit as st

from service_client import JobService, ServiceError


st.set_page_config(page_title="Theo dõi công việc dữ liệu")
st.title("Theo dõi công việc dữ liệu")
st.caption("Mỗi dòng một số. Bản demo giới hạn tối đa 1.000 số.")

for name in ("pending", "job", "notice", "last_checked"):
    if name not in st.session_state:
        st.session_state[name] = None

# URL do người vận hành cấu hình, không lấy từ trường nhập tùy ý.
client = JobService(os.environ.get("JOB_API_URL", "http://127.0.0.1:8000"))


def parse_numbers(text: str) -> list[float]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not 1 <= len(lines) <= 1000:
        raise ValueError("Cần từ 1 đến 1.000 dòng có dữ liệu.")
    try:
        numbers = [float(line) for line in lines]
    except ValueError:
        raise ValueError(
            "Mỗi dòng phải là một số; dùng dấu chấm cho phần thập phân."
        ) from None
    if any(not isfinite(x) or abs(x) > 1_000_000 for x in numbers):
        raise ValueError(
            "Chỉ nhận số hữu hạn có trị tuyệt đối không quá 1.000.000."
        )
    return numbers


def send_pending() -> None:
    pending = st.session_state["pending"]
    if pending is None:
        return
    try:
        job = client.submit(pending["payload"], pending["key"])
    except ServiceError as error:
        # Không xóa pending: timeout không chứng minh POST chưa được nhận.
        st.session_state["notice"] = error.public_message
    else:
        st.session_state["job"] = job
        st.session_state["pending"] = None
        st.session_state["notice"] = None
        st.session_state["last_checked"] = datetime.now(timezone.utc).isoformat(
            timespec="seconds"
        )


busy = (
    st.session_state["pending"] is not None
    or st.session_state["job"] is not None
)
with st.form("new_job"):
    text = st.text_area(
        "Dữ liệu", value="10\n20\n30", disabled=busy, height=150
    )
    simulate_failure = st.checkbox(
        "Mô phỏng lỗi tác vụ, chỉ dùng trong bài thực hành", disabled=busy
    )
    submitted = st.form_submit_button("Gửi công việc", disabled=busy)

if submitted:
    try:
        numbers = parse_numbers(text)
    except ValueError as error:
        st.error(str(error))
    else:
        st.session_state["pending"] = {
            "key": uuid4().hex,
            "payload": {
                "numbers": numbers,
                "simulate_failure": simulate_failure,
            },
        }
        with st.spinner("Đang gửi yêu cầu..."):
            send_pending()
        st.rerun()

notice = st.session_state["notice"]
if notice:
    st.warning(notice)

pending = st.session_state["pending"]
if pending is not None:
    st.info(
        "Chưa nhận được bản ghi công việc hợp lệ. "
        "Giữ nguyên dữ liệu và khóa khi gửi lại; không mở phiên mới để gửi lặp."
    )
    st.write("Khóa yêu cầu để tra cứu:")
    st.code(pending["key"], language=None)
    if st.button("Gửi lại cùng yêu cầu"):
        with st.spinner("Đang gửi lại với cùng khóa..."):
            send_pending()
        st.rerun()

job = st.session_state["job"]
if job is not None:
    labels = {
        "queued": "Đang chờ",
        "running": "Đang xử lý",
        "succeeded": "Thành công",
        "failed": "Thất bại",
    }
    st.write("Mã công việc:")
    st.code(job.id, language=None)
    st.write("Trạng thái đã biết:", labels[job.status])
    st.progress(job.progress / 100)
    st.caption(f"Phản hồi hợp lệ gần nhất, UTC: {st.session_state['last_checked']}")

    if job.status in {"queued", "running"}:
        if st.button("Cập nhật trạng thái"):
            try:
                with st.spinner("Đang đọc trạng thái..."):
                    updated = client.get(job.id)
            except ServiceError as error:
                # Giữ nguyên job và mốc thời gian hợp lệ cũ.
                st.session_state["notice"] = (
                    "Chưa cập nhật được trạng thái. " + error.public_message
                )
            else:
                st.session_state["job"] = updated
                st.session_state["notice"] = None
                st.session_state["last_checked"] = datetime.now(
                    timezone.utc
                ).isoformat(timespec="seconds")
            st.rerun()
    elif job.status == "succeeded":
        st.success("Công việc đã hoàn tất.")
        st.json(job.result)
    else:
        st.error(f"Công việc thất bại. Mã lỗi: {job.error_code}")

    if job.status in {"succeeded", "failed"}:
        if st.button("Bắt đầu công việc mới"):
            st.session_state["job"] = None
            st.session_state["notice"] = None
            st.session_state["last_checked"] = None
            st.rerun()
```

### Các quyết định quan trọng trong giao diện

**Khóa biểu mẫu khi đã gửi.** Một thay đổi trên ô nhập không được âm thầm biến thành yêu cầu mới trong lúc người dùng chỉ định xem trạng thái. Biểu mẫu còn giúp gom nhiều thay đổi đầu vào vào một lần gửi.

**Giữ dữ liệu cũ khi GET lỗi.** Không đổi `running` thành `failed` vì API bị ngắt kết nối. Dịch vụ có thể vẫn đang xử lý bình thường. Nhãn “trạng thái đã biết” và thời điểm phản hồi hợp lệ gần nhất giúp tránh biến thông tin cũ thành lời khẳng định về hiện tại.

**Không tự lặp vô hạn.** Bản cơ sở dùng nút cập nhật thủ công để luồng điều khiển dễ kiểm thử. Không đặt `while True` cùng `sleep()` ở đầu kịch bản Streamlit: cách đó giữ một lượt chạy quá lâu và làm giao diện khó điều khiển. Nếu bổ sung tự cập nhật, dùng cơ chế chạy theo chu kỳ được phiên bản Streamlit đang dùng hỗ trợ, chỉ làm mới khi chưa kết thúc, dừng khi rời trang, và giới hạn tần suất.

**Không tự gửi lại mọi lỗi.** HTTP 401/403 cần sửa xác thực hoặc quyền; 409 cần điều tra khóa và dữ liệu; 422 cần sửa đầu vào. Nút gửi lại minh họa việc giữ khóa chứ không phải khuyến nghị bấm liên tục. Với 429, chờ theo hướng dẫn dịch vụ; bản sản xuất cần xử lý `Retry-After` nếu có.

**Trạng thái phiên không phải lưu trữ bền vững.** `st.session_state` giữ dữ liệu qua các lần chạy lại trong phiên Streamlit, không bảo đảm giữ khi trình duyệt tạo phiên mới, kết nối bị thay thế hay máy chủ khởi động lại. Bản demo cố ý không cung cấp nút xóa một yêu cầu chưa xác định kết quả. Khi bị kẹt bởi một lỗi vĩnh viễn, tra cứu khóa với dịch vụ trước khi bỏ phiên, thay vì gửi yêu cầu mới một cách mù quáng.

## 6. Kiểm thử lỗi dịch vụ mà không phụ thuộc mạng

Kiểm thử chỉ đường thành công dễ bỏ sót lỗi nguy hiểm nhất: người dùng gửi trùng vì không biết POST trước đã thành công hay chưa. Các kiểm thử dưới đây đưa một đối tượng truyền tải giả vào `JobService` để điều khiển từng phản hồi.

Lưu thành `tests/test_service_client.py`:

```python
from copy import deepcopy

import pytest
import requests

from service_client import JobService, ServiceError


JOB_ID = "00000000-0000-4000-8000-000000000001"
PAYLOAD = {"numbers": [10, 20, 30], "simulate_failure": False}


def job_data(status="queued"):
    return {
        "id": JOB_ID,
        "status": status,
        "progress": 100 if status == "succeeded" else 0,
        "result": (
            {"count": 3, "sum": 60, "mean": 20}
            if status == "succeeded" else None
        ),
        "error": (
            {"code": "DEMO_TASK_FAILED", "message": "Lỗi minh họa"}
            if status == "failed" else None
        ),
    }


class FakeResponse:
    def __init__(self, status_code, body=None, bad_json=False):
        self.status_code = status_code
        self.body = body
        self.bad_json = bad_json

    def json(self):
        if self.bad_json:
            raise ValueError("HTML instead of JSON")
        return deepcopy(self.body)


class FakeTransport:
    def __init__(self, events):
        self.events = list(events)
        self.calls = []

    def request(self, method, url, **kwargs):
        self.calls.append((method, url, deepcopy(kwargs)))
        event = self.events.pop(0)
        if isinstance(event, Exception):
            raise event
        return event


def test_submit_has_key_and_bounded_http_wait():
    transport = FakeTransport([FakeResponse(202, job_data())])
    client = JobService("http://api.test", transport)

    job = client.submit(PAYLOAD, "request-key-0001")

    assert job.id == JOB_ID
    assert job.status == "queued"
    method, url, options = transport.calls[0]
    assert (method, url) == ("POST", "http://api.test/jobs")
    assert options["headers"]["Idempotency-Key"] == "request-key-0001"
    assert options["timeout"] == (2, 5)
    assert options["allow_redirects"] is False


def test_retry_after_timeout_keeps_key_and_payload():
    transport = FakeTransport([
        requests.Timeout(),
        FakeResponse(202, job_data()),
    ])
    client = JobService("http://api.test", transport)
    key = "request-key-0001"

    with pytest.raises(ServiceError) as caught:
        client.submit(PAYLOAD, key)
    assert caught.value.kind == "timeout"
    assert len(transport.calls) == 1  # Không tự retry trong lớp gọi API.

    client.submit(PAYLOAD, key)
    first, second = [call[2] for call in transport.calls]
    assert first["headers"] == second["headers"]
    assert first["json"] == second["json"] == PAYLOAD


@pytest.mark.parametrize("error, kind", [
    (requests.Timeout(), "timeout"),
    (requests.ConnectionError(), "network"),
])
def test_transport_failure_is_not_job_failure(error, kind):
    client = JobService("http://api.test", FakeTransport([error]))
    with pytest.raises(ServiceError) as caught:
        client.get(JOB_ID)
    assert caught.value.kind == kind
    assert caught.value.retryable is True


@pytest.mark.parametrize("code, retryable", [
    (401, False), (403, False), (404, False), (409, False),
    (422, False), (429, True), (503, True),
])
def test_http_errors_are_classified_without_reading_error_json(code, retryable):
    transport = FakeTransport([FakeResponse(code, bad_json=True)])
    client = JobService("http://api.test", transport)
    with pytest.raises(ServiceError) as caught:
        client.get(JOB_ID)
    assert caught.value.kind == "http"
    assert caught.value.status_code == code
    assert caught.value.retryable is retryable
    assert "HTML" not in caught.value.public_message


def test_success_http_with_non_json_is_protocol_error():
    client = JobService(
        "http://api.test", FakeTransport([FakeResponse(200, bad_json=True)])
    )
    with pytest.raises(ServiceError) as caught:
        client.get(JOB_ID)
    assert caught.value.kind == "protocol"


@pytest.mark.parametrize("change", [
    {"status": "unknown"},
    {"progress": 101},
    {"progress": True},
    {"status": "succeeded", "progress": 100, "result": None},
    {"status": "failed", "error": None},
])
def test_invalid_job_shape_is_rejected(change):
    body = job_data()
    body.update(change)
    client = JobService("http://api.test", FakeTransport([FakeResponse(200, body)]))
    with pytest.raises(ServiceError) as caught:
        client.get(JOB_ID)
    assert caught.value.kind == "protocol"


def test_business_failure_is_a_valid_job_response():
    client = JobService(
        "http://api.test", FakeTransport([FakeResponse(200, job_data("failed"))])
    )
    job = client.get(JOB_ID)
    assert job.status == "failed"
    assert job.error_code == "DEMO_TASK_FAILED"
    assert job.result is None


def test_get_rejects_another_job_id():
    body = job_data()
    body["id"] = "00000000-0000-4000-8000-000000000002"
    client = JobService("http://api.test", FakeTransport([FakeResponse(200, body)]))
    with pytest.raises(ServiceError) as caught:
        client.get(JOB_ID)
    assert caught.value.kind == "protocol"


def test_success_result_is_available():
    client = JobService(
        "http://api.test", FakeTransport([FakeResponse(200, job_data("succeeded"))])
    )
    assert client.get(JOB_ID).result == {"count": 3, "sum": 60, "mean": 20}
```

Chạy từ thư mục gốc bài thực hành:

```bash
python -m pytest -q
```

Các kiểm thử giả lập chứng minh cách lớp gọi dịch vụ xử lý những đầu vào đã định nghĩa. Chúng **không** chứng minh API thật đã chống gửi trùng, tác vụ nền chạy đúng hay phiên Streamlit luôn giữ được dữ liệu. Vì vậy cần phần kiểm tra tích hợp tiếp theo.

## 7. Sản phẩm mẫu: giao diện thống kê và kiểm tra tích hợp

Sản phẩm đầu-cuối gồm `api.py`, `service_client.py`, `app.py` và `tests/test_service_client.py` ở các mục 3–6, không cần thêm một đoạn xử lý ẩn nào. Nhóm vận hành nhập ba dòng `10`, `20`, `30`; biểu mẫu gửi `{"numbers": [10, 20, 30], "simulate_failure": false}` với khóa do phiên tạo. API trả mã công việc, giao diện lưu mã rồi dùng GET để đọc tới trạng thái kết thúc. Chọn một yêu cầu thành công, phần kết quả cuối cùng phải hiển thị:

```json
{"count": 3, "sum": 60.0, "mean": 20.0}
```

Các giá trị số nguyên tương đương như `60` và `20` cũng có cùng ý nghĩa theo hợp đồng số ở đây. Không giả định mã UUID cố định hay buộc phải thấy `running` nếu công việc hoàn tất rất nhanh.

Ba điểm thiết kế giúp sản phẩm kiểm chứng được:

1. **Tách lớp HTTP khỏi giao diện:** cùng `JobService` được dùng trong ứng dụng thật và kiểm thử với `FakeTransport`, nên có thể tái hiện timeout hoặc JSON hỏng mà không phải phá mạng.
2. **Tách `pending` khỏi `job`:** trước khi nhận mã hợp lệ, giao diện bảo toàn khóa và payload; sau khi có mã, thao tác theo dõi chỉ đọc công việc đó. Hai giai đoạn này không bị nhập nhằng thành một nút gửi lại chung.
3. **Phân biệt trạng thái nghiệp vụ và độ mới dữ liệu:** GET lỗi chỉ thay cảnh báo; `job` và `last_checked` không đổi. Vì vậy dữ liệu cũ không bị trình bày như kết quả mới hay tự đổi thành `failed`.

**Nhánh ngoại lệ:** bật `simulate_failure` cho cùng ba số nhưng bằng một yêu cầu mới có khóa mới. GET hợp lệ trả `failed`, `result = null`, mã `DEMO_TASK_FAILED`; màn hình không được giữ tổng và trung bình của lần thành công trước. Nếu API không truy cập được thay vì trả bản ghi này, màn hình phải báo chưa cập nhật được chứ không bịa ra trạng thái `failed`. Các bước dưới đây nghiệm thu cả hai nhánh.

Giữ API chạy ở terminal thứ nhất. Mở terminal thứ hai, kích hoạt cùng môi trường ảo và chạy:

```bash
python -m streamlit run app.py --server.address 127.0.0.1
```

Mở địa chỉ mà Streamlit in ra. API được gọi từ **tiến trình Streamlit**, không trực tiếp từ JavaScript trong trình duyệt. Do đó bản demo này không cần thêm CORS chỉ để Streamlit gọi API. Nếu tách hai ứng dụng vào container khác nhau, `127.0.0.1` trong container Streamlit không trỏ tới container API; phải đặt `JOB_API_URL` thành địa chỉ nội bộ phù hợp.

### 7.1. Đường thành công và đường lỗi công việc

1. Gửi ba dòng `10`, `20`, `30`, không bật mô phỏng lỗi.
2. Ghi lại mã công việc. Nhấn “Cập nhật trạng thái” tới khi thấy kết quả.
3. Đối chiếu `count = 3`, `sum = 60`, `mean = 20`.
4. Chọn “Bắt đầu công việc mới”, bật mô phỏng lỗi và gửi lại.
5. Sau cập nhật, phải thấy `failed` với mã `DEMO_TASK_FAILED`, không có kết quả thành công của lần trước.

Với ba dòng, tác vụ có thể hoàn tất trước lần cập nhật đầu tiên. Đó không phải lỗi. Dùng nhiều dòng hơn, vẫn trong giới hạn, nếu muốn quan sát `running`; không yêu cầu mọi lần chạy đều nhìn thấy tất cả trạng thái trung gian.

### 7.2. Chứng minh hợp đồng chống gửi trùng ở API thật

Trong tài liệu tương tác `/docs`, gọi POST hai lần với **cùng một header** và **cùng một thân yêu cầu**:

```text
Idempotency-Key: lab-request-00000001
```

```json
{"numbers": [10, 20, 30], "simulate_failure": false}
```

Hai phản hồi phải chứa cùng `id`; trạng thái có thể khác nhau vì công việc đã tiến triển. Giữ khóa đó nhưng đổi số `30` thành `40`: phải nhận HTTP `409`, không tạo một công việc mới cho khóa cũ. Muốn tạo công việc độc lập, dùng khóa khác.

### 7.3. Ma trận kiểm tra lỗi

| Cách tạo tình huống trong môi trường thực hành | Kết quả cần quan sát |
|---|---|
| Nhập `abc`, `NaN`, `inf` hoặc quá 1.000 dòng | Hiện lỗi nhập liệu; không chuyển sang màn hình theo dõi |
| Tắt API trước khi gửi | Hiện không kết nối được; giữ khóa yêu cầu chưa xác nhận |
| Khởi động lại API rồi chọn gửi lại cùng yêu cầu | Nhận một mã công việc; không đổi khóa ở giao diện |
| Tắt API khi đang theo dõi rồi chọn cập nhật | Còn mã và trạng thái cũ, có cảnh báo cập nhật thất bại |
| Khởi động lại API đã chứa công việc rồi GET mã cũ | API demo trả 404 do mất bộ nhớ; không biến thành lỗi xử lý `failed` |
| Mô phỏng 503, JSON sai trong kiểm thử giả lập | Phân loại lỗi HTTP hoặc hợp đồng đúng, không đổ nội dung thô ra màn hình |
| POST timeout trong kiểm thử giả lập rồi gửi lại | Không tự tạo khóa mới, không tự retry ngoài kiểm soát |

Phân biệt hai tình huống khởi động lại: nếu API chưa hề nhận yêu cầu thì gửi lại có thể tạo công việc đầu tiên; nếu API đã nhận rồi mất bộ nhớ, khóa chống trùng cũng đã mất. **Bản demo không bảo đảm chống trùng xuyên lần khởi động lại.** Muốn kiểm thử tình huống “dịch vụ đã nhận POST nhưng phản hồi bị mất” một cách đầy đủ, cần kiểm thử tích hợp có cơ chế chèn lỗi sau bước ghi nhận yêu cầu và kho lưu bền vững. Chỉ dừng API trước khi gửi không chứng minh được tình huống đó.

Không kiểm thử quá tải, cắt kết nối hay chèn lỗi lên dịch vụ của người khác. Dùng API thực hành hoặc môi trường thử nghiệm được phép.

## 8. Từ bản thực hành tới ứng dụng triển khai được

### Những giới hạn phải xử lý trước khi phát hành

| Giới hạn của bản demo | Hướng hoàn thiện |
|---|---|
| Công việc và khóa gửi nằm trong RAM | Lưu vào cơ sở dữ liệu dùng chung; đặt ràng buộc duy nhất cho khóa theo người dùng/phạm vi |
| Ghi nhận rồi mới thêm tác vụ nền có khoảng hở khi tiến trình dừng | Dùng cơ chế ghi nhận và chuyển việc đáng tin cậy, chẳng hạn transactional outbox kết hợp hàng đợi |
| Không có hàng đợi bền vững hay phục hồi việc đang chạy | Tách worker, có quy tắc nhận việc, thử lại và phục hồi sau sự cố |
| Số công việc lưu và nhận chưa được giới hạn | Giới hạn hàng đợi, hạn mức theo người dùng, thời gian lưu và dọn dẹp |
| Chưa xác thực, chưa phân quyền | Ràng buộc chủ sở hữu cho cả tạo và đọc công việc; UUID không thay thế quyền truy cập |
| Mất phiên thì mất ngữ cảnh trên giao diện | Lưu lịch sử theo tài khoản; cho nhập mã để tiếp tục theo dõi sau khi kiểm tra quyền |
| Cập nhật thủ công | Thêm chu kỳ hữu hạn, giãn khoảng chờ khi lỗi, và dừng ở trạng thái kết thúc |
| Chưa có giới hạn thời gian chạy tác vụ | Đặt thời hạn, trạng thái hết hạn rõ ràng và cơ chế hủy được worker hỗ trợ |

Một worker có thể nhận lại cùng thông điệp khi hàng đợi thử lại. Vì vậy tính chống trùng không dừng ở POST: tác vụ có tác động bên ngoài cũng cần an toàn khi thực thi lặp. Không hứa “chạy đúng một lần” chỉ vì giao diện đã khóa nút gửi.

Khi phát hành, chạy FastAPI bằng máy chủ **ASGI** phù hợp, cấu hình TLS và cổng mạng qua hạ tầng triển khai; Streamlit là một dịch vụ giao diện riêng. Không đưa token vào mã nguồn, tham số URL hay nhật ký hiển thị cho người dùng. URL dịch vụ nên do người vận hành kiểm soát để tránh biến máy chủ giao diện thành nơi gọi tới địa chỉ tùy ý.

Nhật ký cần đủ để nối một yêu cầu với công việc, chẳng hạn mã truy vết, mã công việc và trạng thái. Không ghi toàn bộ dữ liệu nhập hoặc thông tin xác thực chỉ để tiện gỡ lỗi. Các lỗi nội bộ được đối chiếu qua nhật ký có quyền truy cập, không qua traceback trên màn hình người dùng.

Trước khi coi bài hoàn thành, người học phải giải thích được: vì sao POST timeout chưa thể kết luận thất bại, vì sao GET 503 không làm công việc đổi thành `failed`, và vì sao `st.session_state` cùng một từ điển trong API chưa đủ cho hệ thống nhiều người dùng hoặc nhiều tiến trình. Đó là ranh giới giữa một màn hình chạy được và một giao diện dữ liệu đáng tin cậy.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Tạo `uuid4()` mới mỗi lần POST timeout | Timeout không chứng minh API chưa nhận dữ liệu; khóa mới có thể tạo thêm công việc | Lưu khóa và payload trong `pending` trước POST; gửi lại đúng hai giá trị đó. Kiểm thử hai lần gọi có cùng header và JSON |
| GET trả 503 thì gán `job.status = "failed"` | Nhầm lỗi đọc dịch vụ với kết quả tác vụ; người dùng tưởng công việc đã dừng | Chỉ cập nhật `notice`; giữ `job` và `last_checked`. Chỉ nhận `failed` từ bản ghi qua kiểm tra hợp đồng |
| Lưu mã bằng biến cục bộ, hoặc dùng biến toàn cục cho mọi phiên | Biến cục bộ được khởi tạo lại khi rerun; trạng thái toàn cục có thể lẫn công việc của nhiều người | Dùng `st.session_state` cho phiên; lưu lịch sử bền vững theo tài khoản nếu cần khôi phục sau mất phiên |
| HTTP 200 là lập tức đọc `data["result"]["mean"]` | 200 có thể chứa trạng thái đang chạy, JSON sai hoặc công việc thất bại; dễ phát sinh ngoại lệ hay hiện kết quả cũ | Chạy `decode_job` trước, phân nhánh theo `status`, chỉ hiển thị `result` của `succeeded` và từ chối phản hồi mâu thuẫn |
| Thêm nhiều Uvicorn worker nhưng vẫn dùng từ điển RAM | Mỗi tiến trình có bản ghi và khóa riêng; POST thành công nhưng GET có thể 404, khóa không còn chống trùng toàn dịch vụ | Demo dùng một worker; trước khi tăng tiến trình, chuyển bản ghi và khóa sang kho chung có ràng buộc duy nhất và thao tác tạo nguyên tử |
| Đặt `while True` gọi GET hoặc tự retry POST liên tục | Giữ một lượt chạy giao diện, dồn tải khi dịch vụ lỗi và có nguy cơ gửi lặp | Demo dùng nút GET thủ công; nếu tự cập nhật thì có lịch hữu hạn, giãn khoảng chờ khi lỗi, dừng ở trạng thái kết thúc và tuyệt đối không tạo POST trong vòng theo dõi |

## Bài thực hành

Các bài độc lập dưới đây dùng hợp đồng và thành phần của bản mẫu; bắt đầu từ bộ dữ liệu riêng ghi trong từng đề, không nối trạng thái giữa các bài. Không cần triển khai hệ thống sản xuất để giải các bài thiết kế mở rộng.

### Bài 1. Kiểm tra đầu vào trước khi gọi dịch vụ

Dùng quy tắc của `parse_numbers` cho sáu chuỗi: `"10\n20\n30"`, `"\n"`, `"2.5\n-2.5"`, `"NaN"`, `"1000001"`, `"3,5"`. Dòng trống được bỏ qua như trong mã mẫu. Với mỗi chuỗi, ghi danh sách số hoặc lỗi dự kiến; với chuỗi hợp lệ, tính thêm `count`, `sum`, `mean`. Đầu ra là bảng sáu dòng và số lần gọi POST nếu thử gửi từng chuỗi đúng một lần trong các phiên độc lập, không có lỗi mạng.

### Bài 2. Tách chuyển trạng thái để bảo vệ dữ liệu cũ

Trạng thái đầu vào là công việc `running`, `progress = 40`, `result = null`, `last_checked = "2030-01-01T10:00:00Z"`. Xét độc lập hai sự kiện: GET lỗi HTTP 503; GET hợp lệ cho đúng mã công việc, trả `succeeded`, tiến độ 100 và kết quả của ba số `10`, `20`, `30` tại `"2030-01-01T10:00:10Z"`. Viết hàm thuần hoặc bảng chuyển trạng thái nhận trạng thái cũ và sự kiện, xuất `job`, `notice`, `last_checked`. Thêm ít nhất hai kiểm tra khẳng định rằng chỉ sự kiện thứ hai thay được công việc và mốc thời gian hợp lệ.

### Bài 3. Chứng minh chống trùng ở API

Dùng API demo một tiến trình. Mỗi ca bắt đầu với cả `jobs` và `request_keys` rỗng, không xóa kho khi tác vụ còn chạy. Payload A là `{"numbers": [10, 20, 30], "simulate_failure": false}`; B chỉ đổi số cuối thành `40`. Khóa K là `lab-request-00000001`. Thiết kế ba ca: hai POST tuần tự K/A; POST K/A rồi K/B; hai POST K/A đồng thời trong cùng tiến trình. Đầu ra là bảng mã HTTP, quan hệ giữa các `id`, số bản ghi công việc, số khóa và giải thích đoạn mã giữ tính nguyên tử. Không yêu cầu trạng thái trả về phải giống nhau giữa hai lần đọc.

### Bài 4. Khôi phục theo dõi mà không bỏ qua phân quyền

Thiết kế phần mở rộng cho dịch vụ có hai bản ghi: mã `00000000-0000-4000-8000-000000000001` thuộc Alice; mã `00000000-0000-4000-8000-000000000002` thuộc Bob. Alice đã được dịch vụ xác thực; trong kiểm thử được phép giả lập danh tính đã xác thực, không tin một trường `user_id` do trình duyệt tự gửi. Chính sách bài tập dùng 403 cho mã có thật nhưng khác chủ. Thiết kế luồng nhập mã rồi tiếp tục theo dõi, với bốn đầu vào: `abc`, mã của Alice, mã của Bob và mã đúng định dạng kết thúc bằng `0003` chưa tồn tại. Đầu ra là bảng hành vi giao diện/API cho bốn trường hợp và thứ tự kiểm tra ở phía dịch vụ. Ghi rõ phần nào chưa có trong bản demo gốc.

### Bài 5. Thiết kế tự cập nhật có giới hạn

Thiết kế bộ lập lịch GET với đồng hồ giả, không dùng vòng `while True` trong ứng dụng Streamlit. Lần đọc đầu tại giây 0; sau thành công nhưng chưa kết thúc chờ 2 giây. Sau lỗi tạm thời 503 liên tiếp, chờ 4 rồi 8 giây và chặn mức chờ ở 8 giây. Hết 120 giây kể từ lúc bắt đầu theo dõi hoặc gặp trạng thái kết thúc thì dừng tự cập nhật; nút đọc thủ công vẫn còn. Chuỗi phản hồi riêng của ca chính là `running`, 503, 503, `succeeded`. Đầu ra gồm các mốc gọi GET dự kiến, quy tắc giữ trạng thái khi lỗi, và ba tiêu chí kiểm thử cho dừng sau `succeeded`, sau `failed`, khi hết hạn; khẳng định số POST phát sinh từ bộ lập lịch.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.**

| Chuỗi đầu vào | Kết quả kiểm tra | Kết quả thống kê nếu hợp lệ |
|---|---|---|
| `"10\n20\n30"` | `[10.0, 20.0, 30.0]` | `count=3`, `sum=60`, `mean=20` |
| `"\n"` | Lỗi không có dòng dữ liệu | Không gửi |
| `"2.5\n-2.5"` | `[2.5, -2.5]` | `count=2`, `sum=0`, `mean=0` |
| `"NaN"` | Lỗi số không hữu hạn | Không gửi |
| `"1000001"` | Lỗi vượt trị tuyệt đối 1.000.000 | Không gửi |
| `"3,5"` | Lỗi chuyển số, quy tắc yêu cầu dấu chấm thập phân | Không gửi |

Chỉ có **2 POST**. Chuyển được bằng `float()` chưa đủ: `NaN` vẫn phải bị loại bởi `isfinite`, còn giới hạn độ lớn được kiểm tra riêng.

**Bài 2.** Với sự kiện lỗi, trả công việc cũ, mốc `10:00:00Z` cũ và cảnh báo chưa cập nhật được. Với phản hồi hợp lệ, trả công việc `succeeded`, kết quả `{"count": 3, "sum": 60, "mean": 20}`, mốc `10:00:10Z` và xóa cảnh báo. Hàm không gọi HTTP hay đọc giờ hệ thống; sự kiện thành công mang sẵn thời điểm, nên kiểm thử được xác định. Hai nhóm khẳng định tối thiểu: lỗi giữ nguyên cả `job` lẫn `last_checked`; thành công thay cả hai, đặt `notice = None`. Kiểm tra hợp đồng và đối chiếu mã diễn ra trước khi tạo sự kiện thành công; 503 không phải một trạng thái công việc mới.

**Bài 3.**

| Ca độc lập | Mã HTTP | Mã công việc | Số công việc / khóa sau ca |
|---|---|---|---|
| K/A rồi K/A | 202, 202 | Giống nhau | 1 / 1 |
| K/A rồi K/B | 202, 409 | Chỉ A tạo mã; B không tạo mã mới | 1 / 1 |
| Hai K/A đồng thời | 202, 202 | Giống nhau | 1 / 1 |

`with lock` bao trọn đọc khóa cũ, so dấu vân tay và ghi cả hai từ điển, nên hai luồng không cùng vượt qua bước kiểm tra chưa có khóa. Chỉ luồng tạo bản ghi thêm tác vụ nền. Trạng thái và tiến độ có thể khác nhau giữa các phản hồi vì tác vụ đã tiến triển. Kết quả trên chỉ áp dụng trong một tiến trình còn sống; nhiều tiến trình hoặc khởi động lại cần kho chung bền vững.

**Bài 4.** `abc` bị giao diện từ chối trước HTTP; nếu gọi thẳng API thì dịch vụ cũng phải từ chối định dạng, chẳng hạn 422. Mã Alice trả 200 và được lưu làm mã theo dõi sau khi kiểm tra phản hồi. Mã Bob trả 403 theo chính sách đề, không trả tiến độ/kết quả và không thay công việc đang xem. Mã kết thúc `0003` trả 404; giao diện báo không tìm thấy thay vì tạo công việc. Phía dịch vụ xác thực danh tính, kiểm tra định dạng, tra bản ghi, kiểm tra chủ sở hữu rồi mới trả dữ liệu; cả lần đọc tiếp theo cũng phải kiểm tra quyền. Bản demo gốc chưa có xác thực, trường chủ sở hữu hay màn hình nhập mã, vì thế chỉ thêm ô UUID vào giao diện chưa hoàn thành yêu cầu an toàn này.

**Bài 5.** Các GET của ca chính ở giây **0, 2, 6, 14**: sau `running` chờ 2; sau 503 thứ nhất chờ 4; sau 503 thứ hai chờ 8; sau `succeeded` không còn lịch. Khi lỗi, giữ bản ghi và mốc cập nhật hợp lệ, chỉ đổi cảnh báo và thời điểm thử lại. Bộ lập lịch phát sinh **0 POST**. Kiểm thử bằng đồng hồ giả: sau `succeeded` không có GET tự động kế tiếp; thay kết quả cuối bằng `failed` cũng dừng; nếu luôn chưa kết thúc, mọi mốc tự động phải nhỏ hơn 120 và ở mốc hết hạn hủy lịch, vẫn cho thao tác thủ công. Kiểm tra hết hạn trước khi gọi GET và không xếp lịch mới từ 120 trở đi. Khi tích hợp Streamlit, chọn cơ chế chạy theo chu kỳ được phiên bản cài đặt hỗ trợ, bảo đảm một phiên không tạo nhiều lịch chồng nhau.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nhận HTTP 202 chưa đủ để hiển thị kết quả thành công?
2. `st.session_state` giải quyết điều gì mà biến cục bộ không giải quyết được, và nó không bảo đảm điều gì khi mất phiên?
3. `timeout=(2, 5)` có đặt giới hạn 5 giây cho toàn bộ tác vụ nền không? Vì sao?
4. GET 200 chứa `status = failed` khác GET 503 ở điểm quyết định nào đối với giao diện?
5. Vì sao UUID khó đoán vẫn không thay thế được phân quyền đọc công việc?
6. `Lock` của demo có bảo vệ khóa chống gửi trùng giữa nhiều tiến trình hoặc qua lần khởi động lại không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **202 chỉ xác nhận tiếp nhận.** Công việc có thể đang chờ, đang chạy hoặc thất bại sau đó; chỉ bản ghi hợp lệ có `succeeded`, tiến độ 100 và kết quả đúng cấu trúc mới đủ để hiển thị thành công.
2. **Nó giữ dữ liệu qua rerun trong cùng phiên.** Biến cục bộ được tạo lại khi kịch bản chạy lại. Tuy nhiên trạng thái phiên không phải lịch sử bền vững: phiên mới hoặc máy chủ dừng có thể làm mất mã đang theo dõi.
3. **Không.** Hai giá trị lần lượt là thời gian chờ kết nối và chờ đọc HTTP của Requests, không phải tổng thời gian chạy nền, cũng không phải một thời hạn tổng đầu-cuối. POST trả mã trước khi tác vụ hoàn tất.
4. **Một bên là trạng thái nghiệp vụ đã biết, bên kia là thất bại đọc trạng thái.** Bản ghi `failed` hợp lệ cho phép hiển thị lỗi công việc và dừng theo dõi tự động; 503 giữ nguyên trạng thái trước đó vì chưa có bản cập nhật đáng tin cậy.
5. **Mã nhận diện không chứng minh quyền sở hữu.** Mã có thể bị lộ qua lịch sử, chia sẻ hoặc nhật ký; dịch vụ vẫn phải xác thực người gọi và kiểm tra quyền trên từng công việc trước khi trả dữ liệu.
6. **Không.** `Lock` chỉ phối hợp các luồng cùng dùng đối tượng trong một tiến trình; mỗi tiến trình có bộ nhớ riêng và RAM mất khi khởi động lại. Cần kho dùng chung bền vững, khóa duy nhất đúng phạm vi và thao tác tạo nguyên tử để mở rộng bảo đảm đó.

</details>

## Checklist trước khi xuất bản

- [ ] Thư mục thực hành có đủ ba tệp ứng dụng và tệp kiểm thử; ghi nhận interpreter cùng phiên bản phụ thuộc đã dùng để tái lập.
- [ ] API demo chạy một worker trên địa chỉ nội bộ; không nhầm RAM và `BackgroundTasks` với kho bền vững hay hàng đợi phục hồi được.
- [ ] Giao diện và API đều từ chối danh sách rỗng, quá 1.000 số, số không hữu hạn và trị tuyệt đối vượt 1.000.000.
- [ ] Gửi `10`, `20`, `30` cho đúng kết quả `count=3`, `sum=60`, `mean=20`; không buộc phải quan sát mọi trạng thái trung gian.
- [ ] POST timeout giữ nguyên khóa cùng payload; thử cùng khóa/cùng dữ liệu chỉ tạo một bản ghi trong vòng đời API demo.
- [ ] Cùng khóa/khác dữ liệu trả 409 và không tạo công việc thứ hai; thử đồng thời vẫn kiểm tra cả số bản ghi lẫn mã trả về.
- [ ] Mỗi lần nhấn cập nhật chỉ gọi GET đúng mã; lỗi mạng hoặc 503 không đổi `job` và `last_checked` hợp lệ gần nhất.
- [ ] JSON hỏng, trạng thái lạ, tiến độ sai kiểu và mã phản hồi không khớp đều bị coi là lỗi hợp đồng, không hiện kết quả giả.
- [ ] Nhánh mô phỏng lỗi hiển thị `DEMO_TASK_FAILED`, không còn kết quả thành công cũ và không đưa traceback/HTML lỗi lên màn hình.
- [ ] Trước khi mở dịch vụ cho người khác, có kế hoạch xác thực, kiểm tra chủ sở hữu, kho chung và phục hồi; bản demo chưa đạt các bảo đảm này nên không được quảng bá như hệ thống sản xuất.

## Tài liệu tham khảo

- [Streamlit Documentation](https://docs.streamlit.io/) — Tra phần Session State, Forms, mô hình rerun và công cụ kiểm thử giao diện để quản lý phiên, sự kiện và giới hạn tự cập nhật theo phiên bản cài đặt.
- [FastAPI Documentation](https://fastapi.tiangolo.com/) — Tra Background Tasks, kiểm tra dữ liệu đầu vào, Header và Testing để phân biệt tác vụ trong tiến trình với hàng đợi riêng và kiểm thử hợp đồng API.
- [Requests Documentation](https://requests.readthedocs.io/) — Tra Timeouts, Errors and Exceptions cùng JSON response content để xử lý đúng lỗi truyền tải, thời gian chờ và dữ liệu phản hồi.
- [pytest Documentation](https://docs.pytest.org/) — Tra parametrization, fixtures và kiểm tra ngoại lệ để tổ chức các ca lỗi độc lập, có thể tái lập.
