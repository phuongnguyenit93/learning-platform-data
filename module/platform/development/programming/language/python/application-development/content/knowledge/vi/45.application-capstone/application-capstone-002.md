# Xác lập hợp đồng CLI, HTTP API, dữ liệu và công việc nền với phiên bản, lỗi cùng idempotency

> **Trọng tâm bài học:** Xác lập cùng một ý nghĩa về đầu vào, kết quả, lỗi và phiên bản cho CLI, HTTP API, dữ liệu cùng công việc nền của Việc Nhỏ. **Nguyên tắc cốt lõi:** Chỉ công bố thành công sau commit, giữ nguyên scope/khóa khi chưa biết kết quả và chống tác động lặp tại ranh giới dữ liệu thay vì dựa vào số lần gọi.

## Mục tiêu học tập

- Chuyển một thao tác nghiệp vụ thành hợp đồng nhất quán qua CLI, HTTP và worker.
- Phân biệt phiên bản gói, hợp đồng công khai, dữ liệu lưu trữ và thông điệp.
- Xây dựng danh mục lỗi mà chương trình khác dùng được, không phải đoán từ câu chữ.
- Định nghĩa phạm vi idempotency, cơ chế chống tranh chấp và cách xử lý kết quả chưa biết.
- Nêu được các tình huống sự cố bằng fixture tĩnh và tiêu chí nghiệm thu định lượng.

## Từ yêu cầu nghiệp vụ đến những lời hứa có thể kiểm tra

Trong đồ án ứng dụng Python, việc một lệnh CLI và một endpoint HTTP đều tạo được công việc chưa chứng minh chúng là hai cửa vào của cùng một hệ thống. Chúng có thể chuẩn hóa tiêu đề khác nhau, trả mã lỗi khác nhau hoặc tạo hai bản ghi khi người dùng thử lại sau một lần mất kết nối. Một worker nền còn có thể xử lý lại thông điệp mà không biết tác động trước đã được lưu.

**Hợp đồng** là tập hợp lời hứa quan sát được: đầu vào được chấp nhận, kết quả, lỗi, tác động dữ liệu, giới hạn và cách tiến hóa. Hợp đồng không phải danh sách hàm nội bộ. Đổi tên một hàm riêng không nhất thiết ảnh hưởng người dùng; đổi tên trường JSON mà một script đang đọc thì có.

Bài này thuộc đồ án của **PYTHON_APPLICATION_DEVELOPMENT**: xây dựng và phát hành ứng dụng Python từ CLI đến dịch vụ web, có môi trường và phụ thuộc, cơ sở dữ liệu, API, tác vụ nền, máy chủ WSGI hoặc ASGI, kiểm thử và đóng gói. Trọng tâm ở đây là chốt ranh giới trước khi chọn framework hoặc triển khai hạ tầng.

Toàn bộ tên, ID, thời gian và dữ liệu dưới đây là **giả lập** cho ứng dụng do nhóm đồ án sở hữu. Các khối CLI, HTTP, JSON và Python chỉ là đặc tả hoặc ví dụ để đọc, không yêu cầu chạy lệnh, gửi yêu cầu mạng, kết nối broker hay thao tác trên dịch vụ thật. Bài không hướng dẫn kiểm tra hệ thống bên ngoài hoặc vượt qua cơ chế xác thực.

## 1. Chọn một lát cắt nghiệp vụ đủ nhỏ nhưng đi xuyên hệ thống

### 1.1. Bối cảnh ứng dụng Việc Nhỏ

Việc Nhỏ quản lý công việc trong một workspace. Thao tác trung tâm là `CreateTask.v1`:

> Trong workspace đã được phép sử dụng, tạo một công việc mở và ghi nhận yêu cầu dựng thẻ công việc nội bộ. Việc dựng thẻ diễn ra ở nền; nó không gửi email, tin nhắn hay dữ liệu tới bên ngoài.

Dữ liệu gốc nằm trong bảng công việc. Thẻ công việc là bản chiếu phục vụ hiển thị. Tạo công việc là đồng bộ; dựng thẻ là bất đồng bộ. Vì vậy, kết quả tạo thành công không có nghĩa thẻ đã sẵn sàng.

Fixture xuyên suốt:

| Thành phần | Giá trị giả lập |
|---|---|
| Workspace | `ws_demo_001` |
| Chủ thể thực hiện | `actor_demo_001` |
| Nghiệp vụ | `CreateTask.v1` |
| Khóa idempotency | `idem_demo_create_001` |
| Tiêu đề sau chuẩn hóa | `Soạn ghi chú tuần` |
| Hạn hoàn thành | `2030-06-15` |
| Thời điểm tạo cố định trong fixture | `2030-06-01T09:00:00Z` |
| Kết quả định danh | `op_demo_001`, `task_demo_001`, `job_demo_001`, `evt_demo_001` |

Các ID kết quả trên là giá trị do bộ sinh ID giả lập cung cấp, không phải quy tắc đặt ID của sản phẩm. Trong triển khai, ID là chuỗi opaque: bên gọi lưu và truyền nguyên vẹn, không phân tích hậu tố để suy ra thứ tự.

Chủ thể và quyền thao tác đến từ ngữ cảnh tin cậy của ứng dụng. Đưa `actor_id` vào JSON không tạo ra quyền. Mọi lần gọi, kể cả phát lại kết quả cũ, đều phải được kiểm tra quyền truy cập workspace. Bài chỉ giả định ngữ cảnh hợp lệ, không đặc tả cơ chế đăng nhập.

### 1.2. Những bất biến cần viết trước endpoint

1. Một lần tạo thành công sinh đúng một công việc với `status = open`, `resource_version = 1`.
2. Cùng giao dịch đó phải có một job dựng thẻ, một sự kiện outbox và một biên nhận idempotency hoàn chỉnh.
3. Cùng phạm vi và cùng khóa, đầu vào chuẩn hóa giống nhau chỉ dẫn đến một kết quả nghiệp vụ được lưu.
4. Cùng phạm vi và cùng khóa nhưng đầu vào chuẩn hóa khác nhau phải bị từ chối; không âm thầm dùng kết quả cũ.
5. Tiêu đề giống nhau **không** có nghĩa là cùng một ý định. Hai khóa khác nhau có thể tạo hai công việc giống tiêu đề.
6. Xử lý lại cùng sự kiện dựng thẻ không tạo thêm thẻ cho cùng công việc và cùng phiên bản tài nguyên.
7. Không giao diện nào công bố thành công trước khi giao dịch dữ liệu chính được xác nhận commit.

Không yêu cầu một bộ đếm toàn cục chính xác qua nhiều cơ sở dữ liệu hay cam kết mọi thông điệp chỉ được giao một lần. Các bảo đảm ở đây dựa trên một cơ sở dữ liệu giao dịch cho dữ liệu gốc, job, outbox, biên nhận và thẻ.

```mermaid
flowchart TD
    CLI["CLI adapter"] --> Service["CreateTask application service"]
    HTTP["HTTP adapter"] --> Service
    Service --> Normalize["Kiểm tra quyền và chuẩn hóa command"]
    Normalize --> Tx["Một giao dịch dữ liệu"]
    Tx --> Task["Task"]
    Tx --> Job["Job"]
    Tx --> Outbox["Outbox event"]
    Tx --> Receipt["Idempotency receipt"]
    Tx --> Commit["Commit thành công"]
    Commit --> Reply["Trả biên nhận qua adapter"]
    Commit --> Dispatcher["Dispatcher đọc outbox đã commit"]
    Outbox -.-> Dispatcher
    Dispatcher --> Queue["Hàng đợi có thể giao lặp"]
    Queue --> Worker["Worker kiểm tra event và lease"]
    Worker --> Effect["Giao dịch: thẻ nội bộ, dấu processed, job succeeded"]
    Effect --> Ack["Acknowledgement sau commit"]
```

WSGI hoặc ASGI là ranh giới phục vụ HTTP, không phải nơi định nghĩa lại nghiệp vụ. Chọn ASGI không tự làm một giao dịch an toàn khi có hai yêu cầu đồng thời; chọn CLI cũng không cho phép bỏ qua cùng quy tắc dữ liệu.

## 2. Một mô hình đầu vào dùng chung cho mọi cửa vào

### 2.1. Bảng hợp đồng `CreateTask.v1`

| Trường | Nguồn | Kiểu và quy tắc của đồ án |
|---|---|---|
| `workspace_id` | Đường dẫn HTTP hoặc `--workspace` | Chuỗi ID opaque, bắt buộc; workspace phải tồn tại và được phép sử dụng |
| `title` | JSON hoặc `--title` | Chuỗi; chuẩn hóa NFC, bỏ ký tự khoảng trắng U+0020 ở hai đầu; dài 1–120 Unicode code point sau chuẩn hóa |
| `due_date` | JSON hoặc `--due-date` | Không truyền hoặc `null` đều thành không có hạn; nếu có phải là chuỗi ngày hợp lệ đúng `YYYY-MM-DD` |
| `idempotency_key` | Header hoặc `--idempotency-key` | Bắt buộc; 8–128 ký tự ASCII thuộc `[A-Za-z0-9_-]`; không có dữ liệu cá nhân |
| `actor_id` | Ngữ cảnh tin cậy | Không lấy từ request body hoặc cờ CLI tự khai |

Quy tắc bổ sung:

- Body HTTP chỉ có `title` và `due_date`; trường lạ là lỗi, không bị bỏ qua âm thầm.
- `title` không nhận số, boolean, mảng hay `null`. Không tự đổi `123` thành `"123"`.
- Tiêu đề không chứa ký tự điều khiển thuộc nhóm Unicode `Cc`, bao gồm xuống dòng và tab, hoặc code point surrogate thuộc nhóm `Cs`. Chuỗi phải biểu diễn được bằng UTF-8 hợp lệ. Quy tắc này áp dụng sau chuẩn hóa.
- `due_date` là ngày lịch, không phải thời điểm. Không tự đổi theo múi giờ. Chuỗi rỗng và chuỗi `"null"` đều không hợp lệ.
- Đồ án không cấm ngày trong quá khứ; thêm ràng buộc đó sau này là thay đổi nghiệp vụ, không phải “sửa nhỏ validation”.
- Không tự đổi hoa/thường hoặc gộp khoảng trắng bên trong tiêu đề theo một quy tắc ngầm. `Ghi chú` và `ghi chú` là hai đầu vào khác nhau.
- JSON có khóa lặp bị từ chối ở tầng giải mã, trước khi tạo command. Không để hai thư viện lựa chọn giá trị đầu hoặc cuối khác nhau.

NFC giúp thống nhất một số cách biểu diễn Unicode tương đương. Python cung cấp `unicodedata.normalize`; đây không phải thao tác bỏ dấu hay hợp nhất mọi chuỗi nhìn giống nhau. [Tài liệu Python về Unicode normalization](https://docs.python.org/3.12/library/unicodedata.html#unicodedata.normalize).

Giới hạn 120 code point không đồng nghĩa 120 ký tự người dùng nhìn thấy. Nhóm phải công bố đúng đơn vị; nếu muốn đếm cụm ký tự hiển thị thì cần một hợp đồng mới rõ ràng hơn.

### 2.2. Thứ tự xử lý phải cố định

```text
giới hạn kích thước và giải mã
  -> nhận diện hợp đồng/giao diện
  -> lấy ngữ cảnh và kiểm tra quyền
  -> kiểm tra kiểu, trường và chuẩn hóa
  -> xây command nghiệp vụ
  -> tính fingerprint
  -> giải quyết idempotency và giao dịch
  -> ánh xạ kết quả hoặc lỗi ra giao diện
```

Giới hạn body do đồ án chọn là 16 KiB cho endpoint tạo; body lớn hơn trả `413`. JSON hỏng, khóa JSON lặp hoặc khóa idempotency sai định dạng thuộc `INVALID_REQUEST`. JSON hợp lệ nhưng tiêu đề hoặc ngày sai thuộc `VALIDATION_FAILED`.

Chuẩn hóa phải xảy ra trước fingerprint. Nếu một adapter băm chuỗi gốc còn adapter kia băm chuỗi đã chuẩn hóa, cùng một ý định có thể trở thành xung đột giả.

### 2.3. Ví dụ Python thuần cho phần chuẩn hóa và fingerprint

Đoạn dưới chỉ mô tả logic trong bộ nhớ, không có I/O hoặc lời gọi ở cấp module. `workspace_id` đã được adapter kiểm tra theo bộ nhận diện ID và ngữ cảnh của ứng dụng. Lỗi `ValueError` ở đây là ký hiệu ngắn gọn để minh họa; application service thực tế cần chuyển thành DTO lỗi ở mục 5, không đưa nguyên exception ra ngoài. Snippet không thay thế bộ giải mã JSON có kiểm tra khóa lặp hoặc lớp kiểm tra khóa idempotency.

```python
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
import json
import re
import unicodedata


@dataclass(frozen=True)
class CreateTask:
    workspace_id: str
    title: str
    due_date: date | None


def normalize_body(workspace_id: str, body: object) -> CreateTask:
    if not isinstance(body, dict):
        raise ValueError("VALIDATION_FAILED: body")
    if set(body) - {"title", "due_date"}:
        raise ValueError("VALIDATION_FAILED: unknown_field")

    if "title" not in body:
        raise ValueError("VALIDATION_FAILED: title_required")
    raw_title = body["title"]
    if not isinstance(raw_title, str):
        raise ValueError("VALIDATION_FAILED: title_type")
    title = unicodedata.normalize("NFC", raw_title).strip(" ")
    if not 1 <= len(title) <= 120:
        raise ValueError("VALIDATION_FAILED: title_length")
    if any(unicodedata.category(ch) in {"Cc", "Cs"} for ch in title):
        raise ValueError("VALIDATION_FAILED: title_character")

    raw_due = body.get("due_date")
    due = None
    if raw_due is not None:
        if not isinstance(raw_due, str):
            raise ValueError("VALIDATION_FAILED: due_date")
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", raw_due) is None:
            raise ValueError("VALIDATION_FAILED: due_date_format")
        try:
            due = date.fromisoformat(raw_due)
        except ValueError as exc:
            raise ValueError("VALIDATION_FAILED: due_date_value") from exc

    return CreateTask(workspace_id, title, due)


def fingerprint_v1(command: CreateTask) -> str:
    envelope = {
        "operation": "CreateTask.v1",
        "workspace_id": command.workspace_id,
        "input": {
            "title": command.title,
            "due_date": (
                command.due_date.isoformat()
                if command.due_date is not None else None
            ),
        },
    }
    canonical = json.dumps(
        envelope,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return sha256(canonical).hexdigest()
```

`sort_keys`, `separators` và `ensure_ascii` là các tham số được Python công bố cho `json.dumps`. Đồ án tự chọn tổ hợp trên để tạo byte ổn định cho mô hình chỉ gồm object, chuỗi và `null`; không tuyên bố đây là thuật toán canonical JSON tổng quát cho mọi ngôn ngữ hoặc mọi kiểu số. [Tài liệu Python về JSON encoder](https://docs.python.org/3.12/library/json.html#json.dumps).

Fingerprint không chứa request ID, thời điểm nhận hay số lần thử. Những giá trị đó thay đổi giữa các lần gửi nhưng không thay đổi ý định tạo công việc. Thuật toán chuẩn hóa và tên `CreateTask.v1` phải được giữ ổn định khi còn phục vụ biên nhận v1.

## 3. Hợp đồng CLI dành cho cả người và script

### 3.1. Cú pháp và tính xác định

Đây là dòng lệnh minh họa tĩnh, không phải yêu cầu thực thi:

```text
taskbox --contract-version 1 --json task create \
  --workspace ws_demo_001 \
  --title "Soạn ghi chú tuần" \
  --due-date 2030-06-15 \
  --idempotency-key idem_demo_create_001
```

Các lựa chọn của đồ án:

- `--contract-version 1` chọn hợp đồng; khác với `--version` xem phiên bản gói đã cài.
- `--json` là chế độ cho máy. Không có cờ này, CLI được phép trình bày dạng dễ đọc cho người.
- Tham số toàn cục đứng trước subcommand như ví dụ. Không hứa hỗ trợ mọi cách đảo vị trí cờ.
- Không nhận viết tắt tùy chọn dài. Một cờ gần giống không được tự hiểu thành cờ khác.
- Không hỏi tương tác khi thiếu đầu vào trong chế độ JSON. Không tự sinh khóa idempotency mới trong mỗi lần thử lại.
- Không phụ thuộc màu, độ rộng terminal, locale hoặc giờ máy để thay đổi cấu trúc JSON.

`argparse` hỗ trợ khai báo đối số, tạo trợ giúp và xử lý lỗi cú pháp; nó cũng có tùy chọn `allow_abbrev`. Tuy nhiên, chọn thư viện không tự thiết lập hợp đồng stdout, stderr hay mã thoát của dự án. [Tài liệu chính thức argparse](https://docs.python.org/3/library/argparse.html).

Nếu dùng `argparse`, nhóm phải chủ động chuẩn hóa nhánh lỗi parser trong `--json`; không giả định thông báo mặc định đã là JSON. `--help` và `--version` là ngoại lệ thông tin: trả văn bản và mã thoát 0, không gọi nghiệp vụ.

### 3.2. stdout, stderr và mã thoát

Trong chế độ JSON:

| Tình huống | stdout | stderr | Mã thoát |
|---|---|---|---:|
| Tạo mới hoặc phát lại thành công | Đúng một JSON object kết thúc bằng newline | Rỗng | 0 |
| Sai cú pháp lệnh, thiếu cờ bắt buộc | Rỗng | Một JSON lỗi `CLI_USAGE` | 2 |
| Đầu vào nghiệp vụ không hợp lệ | Rỗng | Một JSON lỗi `VALIDATION_FAILED` | 3 |
| Không tìm thấy tài nguyên trong phạm vi hợp lệ | Rỗng | Một JSON lỗi `NOT_FOUND` | 4 |
| Tái dùng khóa cho nội dung khác | Rỗng | Một JSON lỗi `IDEMPOTENCY_CONFLICT` | 5 |
| Bận, tạm thời chưa dùng được hoặc chưa biết kết quả | Rỗng | Một JSON lỗi tương ứng | 6 |
| Lỗi không dự kiến | Rỗng | Một JSON lỗi `INTERNAL_ERROR` | 1 |

Đây là quy ước của đồ án, không phải bộ mã thoát chuẩn chung cho mọi CLI. Log chẩn đoán phải đi kênh ghi log riêng; không chen vào JSON stdout hoặc làm stderr có nhiều dòng khiến script không phân tích được. Trong chế độ cho người, có thể diễn giải lỗi tự nhiên nhưng mã thoát vẫn giữ nguyên.

Kết quả thành công dùng chung với HTTP:

```json
{
  "contract_version": 1,
  "operation_id": "op_demo_001",
  "task": {
    "id": "task_demo_001",
    "workspace_id": "ws_demo_001",
    "title": "Soạn ghi chú tuần",
    "due_date": "2030-06-15",
    "status": "open",
    "resource_version": 1,
    "created_at": "2030-06-01T09:00:00Z"
  },
  "job": {
    "id": "job_demo_001",
    "state": "queued"
  }
}
```

JSON trên được trình bày nhiều dòng để đọc; CLI thật phải phát một dòng trong chế độ JSON. Đó là **biên nhận tại thời điểm tạo**, không phải lời khẳng định job vẫn còn queued khi đọc lại sau này. Phát lại không cập nhật trường `job.state` trong biên nhận. Muốn biết hiện trạng phải đọc tài nguyên job.

Đọc hiện trạng trong đặc tả CLI dùng `taskbox --contract-version 1 --json job get --workspace ws_demo_001 --id job_demo_001`; đây cũng chỉ là cú pháp tĩnh. Lệnh đọc không cần khóa idempotency và không tạo job mới.

## 4. Hợp đồng HTTP không chỉ là một URL

### 4.1. Endpoint và dữ liệu dây truyền

| Phương thức và đường dẫn | Kết quả bình thường | Ý nghĩa |
|---|---|---|
| `POST /api/v1/workspaces/{workspace_id}/tasks` | `201 Created` | Công việc và yêu cầu xử lý nền đã được commit |
| `GET /api/v1/workspaces/{workspace_id}/tasks/{task_id}` | `200 OK` | Trạng thái hiện tại của công việc |
| `GET /api/v1/workspaces/{workspace_id}/jobs/{job_id}` | `200 OK` | Trạng thái hiện tại của job |

Ví dụ thông điệp sau là fixture, không gắn máy chủ thật:

```http
POST /api/v1/workspaces/ws_demo_001/tasks HTTP/1.1
Content-Type: application/json
Accept: application/json, application/problem+json
Idempotency-Key: idem_demo_create_001

{"title":"Soạn ghi chú tuần","due_date":"2030-06-15"}
```

Body thành công là biên nhận tại mục 3; các header quan trọng:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/v1/workspaces/ws_demo_001/tasks/task_demo_001
Cache-Control: no-store
X-Request-ID: req_demo_001
X-Idempotent-Replay: false
```

`Idempotency-Key` và `X-Idempotent-Replay` ở đây là quy ước được công bố của ứng dụng. Không giả định một proxy hoặc framework bất kỳ tự lưu biên nhận hay tự chống trùng vì thấy các header đó.

Theo ngữ nghĩa HTTP, `POST` không mặc nhiên idempotent. Bảo đảm tạo không trùng trong bài là tính chất được ứng dụng bổ sung. `201` phù hợp khi tài nguyên đã được tạo; không dùng `202` chỉ vì còn một bước phụ ở nền. Nếu toàn bộ việc tạo chỉ được xếp hàng và chưa tạo tài nguyên, đó là một thiết kế `202` khác, cần hợp đồng theo dõi khác. [RFC 9110 về phương thức và status](https://www.rfc-editor.org/rfc/rfc9110.html).

### 4.2. Phát lại và trạng thái quan sát được

Với cùng phạm vi, khóa và fingerprint đã hoàn tất:

- Trả lại status `201`, `Location` và biên nhận gốc; không tạo tài nguyên thứ hai.
- Đổi `X-Idempotent-Replay` thành `true`.
- `X-Request-ID` là ID của lần gọi hiện tại, không nhất thiết bằng lần đầu.
- Không yêu cầu mọi byte header phải giống; `Date`, request ID và thông tin truyền tải có thể thay đổi.
- Trạng thái công việc hoặc job có thể đã khác ở endpoint đọc. Biên nhận là ảnh chụp lịch sử bất biến.

API dùng UTF-8. `Content-Type` không được hỗ trợ trả `415`; `Accept` loại trừ cả hai kiểu phản hồi công bố trả `406`. Những lỗi trước application service không tạo task hoặc biên nhận. Đối với phản hồi mà ứng dụng kiểm soát, lỗi có media type `application/problem+json`. Không hứa mọi lỗi từ reverse proxy hoặc máy chủ WSGI/ASGI cũng có cùng body; adapter phía gọi phải xử lý được lỗi truyền tải hoặc phản hồi không phân tích được.

## 5. Lỗi là một phần của API công khai

### 5.1. Tách mã ổn định khỏi câu chữ

Mô hình lỗi nội bộ tối thiểu gồm:

```text
code: mã máy đọc ổn định
message: thông điệp cho người
retryable: có được phép tự thử lại theo chính sách hay không
fields: danh sách {path, code} nếu lỗi gắn với trường
request_id: mã liên hệ lần gọi hiện tại
```

Không dùng `str(exception)` làm mã lỗi. Không để tên bảng, câu SQL, đường dẫn máy, stack trace hoặc dữ liệu nội bộ đi vào `message`. Cùng `code` có thể được dịch câu chữ mà không buộc script sửa theo.

| Mã lỗi của đồ án | HTTP | CLI JSON | Chính sách thử lại |
|---|---:|---:|---|
| `CLI_USAGE` | Không áp dụng | 2 | Sửa cú pháp trước |
| `INVALID_REQUEST` | 400 | 2 nếu lỗi đầu vào ở CLI | Sửa cấu trúc hoặc khóa trước |
| `VALIDATION_FAILED` | 422 | 3 | Sửa dữ liệu trước |
| `NOT_FOUND` | 404 | 4 | Không tự tạo lại bằng khóa mới |
| `IDEMPOTENCY_CONFLICT` | 409 | 5 | So sánh lại ý định; không tự đổi khóa |
| `OPERATION_BUSY` | 409 | 6 | Có thể thử lại cùng khóa và cùng nội dung |
| `TEMPORARILY_UNAVAILABLE` | 503 | 6 | Thử lại có giới hạn, giữ nguyên khóa |
| `OUTCOME_UNKNOWN` | Không có phản hồi HTTP đáng tin | 6 ở CLI có tầng truyền tải | Không biết đã commit hay chưa; giải quyết bằng cùng khóa |
| `INTERNAL_ERROR` | 500 | 1 | Không tự lặp vô hạn; lưu request ID để xử lý |

Mã thoát CLI không thay HTTP status; cả hai cùng ánh xạ từ ý nghĩa lỗi. `413`, `415`, `406` ở biên HTTP không có đối ứng bắt buộc ở CLI. Các mã và quy tắc retry trong bảng là quyết định thiết kế của Việc Nhỏ.

`retryable = false` không chứng minh dữ liệu chưa từng được lưu. Nó chỉ ngăn cơ chế tự động thử lại của client. Một lần mất kết nối có thể xảy ra sau commit. Khi chưa biết kết quả, giữ nguyên ý định và khóa; tuyệt đối không suy ra “không có phản hồi nghĩa là chưa tạo”.

### 5.2. Problem Details cho HTTP

Ví dụ lỗi validation:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req_demo_002

{
  "type": "urn:viec-nho:problem:validation-failed",
  "title": "Dữ liệu công việc không hợp lệ",
  "status": 422,
  "detail": "Kiểm tra các trường được chỉ ra.",
  "instance": "urn:viec-nho:request:req_demo_002",
  "code": "VALIDATION_FAILED",
  "contract_version": 1,
  "retryable": false,
  "fields": [{"path": "/title", "code": "required"}]
}
```

RFC 9457 quy định cấu trúc Problem Details và cho phép trường mở rộng. Trong ví dụ, `code`, `contract_version`, `retryable`, `fields` là phần mở rộng của đồ án, không phải trường bắt buộc do RFC đặt ra. `status` trong body phải khớp status HTTP mà ứng dụng phát. Client phân nhánh theo `type` hoặc `code`, không phân tích `title` hay `detail`. [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html).

Tương ứng trên stderr CLI:

```json
{"contract_version":1,"error":{"code":"VALIDATION_FAILED","message":"Kiểm tra các trường được chỉ ra.","retryable":false,"fields":[{"path":"/title","code":"required"}],"request_id":"req_demo_002"}}
```

`fields` được sắp theo `path`, rồi `code`, để snapshot kiểm thử không chập chờn. Lỗi thiếu trường và trường sai kiểu có mã con khác nhau. Với lỗi không gắn trường, dùng mảng rỗng thay vì bỏ tùy hứng. ID request dùng để tra log, không dùng để chống trùng nghiệp vụ.

## 6. Hợp đồng dữ liệu: những gì phải đúng ngay cả khi bỏ qua adapter

### 6.1. Mô hình lưu trữ logic

Không trả thẳng bản ghi ORM làm response. Ví dụ, thêm cột nội bộ không được vô tình làm API lộ thêm trường. Mô hình tối thiểu:

| Thực thể | Trường chính | Ràng buộc trọng yếu |
|---|---|---|
| `tasks` | `workspace_id`, `id`, `title`, `due_date`, `status`, `resource_version`, `created_at` | Khóa `(workspace_id, id)`; trạng thái thuộc tập cho phép; version dương; title không null |
| `jobs` | `workspace_id`, `id`, `task_id`, `state`, `attempts`, `lease_token`, `next_attempt_at`, `error_code` | Một job dựng thẻ cho `(workspace_id, task_id, resource_version, job_type)`; tham chiếu đúng task |
| `outbox_events` | `event_id`, `job_id`, `message_version`, `payload`, `published_at` | `event_id` duy nhất; job tồn tại |
| `idempotency_receipts` | Scope, khóa, fingerprint, result snapshot, HTTP status, location | Unique trên toàn bộ scope và khóa; cột thuộc khóa đều không null |
| `processed_events` | `consumer_name`, `event_id` | Unique trên cặp này |
| `task_cards` | `workspace_id`, `task_id`, `resource_version`, `content` | Unique trên ba cột định danh bản chiếu |

`jobs` còn lưu phiên bản tài nguyên mục tiêu; giá trị này không được suy từ version hiện tại của task khi thử lại. Khóa ngoại và ràng buộc workspace ngăn một job thuộc workspace này tham chiếu công việc của workspace khác.

Database constraints là lớp bảo vệ độc lập với validation ứng dụng. PostgreSQL cung cấp `NOT NULL`, `CHECK`, `UNIQUE`, khóa chính và khóa ngoại; cần chọn đúng loại thay vì chỉ kiểm tra bằng câu truy vấn trước khi ghi. [PostgreSQL về constraints](https://www.postgresql.org/docs/current/ddl-constraints.html).

Không đặt unique trên tiêu đề để thay thế idempotency. Unique title sẽ từ chối cả hai yêu cầu hợp lệ có ý định khác nhau, đồng thời vẫn không diễn tả được việc phát lại một response.

### 6.2. Thời gian và trạng thái

- `created_at`, thời điểm sự kiện và lịch thử lại là thời điểm có múi giờ; định dạng công khai của đồ án là UTC với hậu tố `Z`.
- `due_date` là kiểu ngày, không gắn UTC vào ngày lịch.
- Thời điểm được tạo bằng clock của service hoặc database theo một lựa chọn thống nhất, không lấy từ đồng hồ do client tự khai.
- Fixture dùng clock cố định; không thay ngày tháng bằng “hôm nay” trong kết quả kỳ vọng.
- `resource_version` là số phiên bản của bản ghi task. Nó không phải phiên bản API hay số migration.

Nếu mở rộng thêm thao tác sửa task, nhóm cần chốt điều kiện cập nhật theo version để tránh ghi đè thay đổi của người khác. Đó là bài toán optimistic concurrency, khác với chống tạo trùng do gửi lại cùng ý định. Một khóa idempotency không tự giải quyết mọi xung đột chỉnh sửa.

## 7. Thiết kế idempotency như một giao thức nghiệp vụ

### 7.1. Định nghĩa chính xác “cùng một yêu cầu”

Phạm vi của khóa trong đồ án là:

```text
(workspace_id, actor_id, operation_name_and_major_version, idempotency_key)
```

Với thao tác đang xét, `operation_name_and_major_version = CreateTask.v1`. Một người dùng qua CLI và HTTP trong cùng ngữ cảnh actor/workspace phải gặp cùng scope. Không thêm tên adapter vào scope, vì điều đó khiến chuyển từ CLI sang HTTP có thể tạo trùng.

Fingerprint mô tả **nội dung chuẩn hóa**; scope cùng khóa mô tả **ý định đã đặt tên**. Cần cả hai:

| Scope và khóa | Fingerprint | Kết quả |
|---|---|---|
| Chưa tồn tại | Bất kỳ đầu vào hợp lệ | Có thể bắt đầu tạo |
| Đã hoàn tất | Giống | Phát lại biên nhận |
| Đã hoàn tất | Khác | `IDEMPOTENCY_CONFLICT` |
| Đang bị giao dịch khác giữ | Chưa thể kết luận | Chờ có giới hạn hoặc `OPERATION_BUSY` |

Băm toàn bộ HTTP request là sai ở đây: thứ tự header, khoảng trắng JSON hoặc request ID không mang ý nghĩa tạo công việc. Chỉ băm title cũng sai: thay `due_date` mà vẫn coi là cùng nội dung sẽ che lỗi phía gọi.

### 7.2. Giải quyết cạnh tranh bằng giao dịch và unique constraint

Thuật toán thiết kế, không phải mã SQL để chạy:

```text
1. Kiểm tra đầu vào, quyền và tạo fingerprint chuẩn hóa.
2. Bắt đầu giao dịch.
3. Thử chiếm scope + khóa bằng thao tác insert có unique constraint.
4. Nếu chiếm được:
   - tạo task, job và outbox event;
   - tạo result snapshot, lưu status 201 và Location vào receipt;
   - commit tất cả trong một giao dịch;
   - sau commit mới công bố thành công.
5. Nếu khóa đã được giao dịch khác commit:
   - đọc receipt theo đúng scope;
   - fingerprint giống: trả snapshot đã lưu;
   - fingerprint khác: trả IDEMPOTENCY_CONFLICT.
6. Nếu chờ khóa quá giới hạn:
   - rollback giao dịch hiện tại;
   - trả OPERATION_BUSY, cho thử lại với cùng khóa.
```

Không triển khai theo kiểu “SELECT không thấy rồi INSERT bình thường” mà thiếu ràng buộc duy nhất. Hai tiến trình có thể cùng thấy chưa tồn tại. Xử lý nhánh tranh chấp phải theo hành vi của database và mức cô lập đã chọn. Với PostgreSQL `READ COMMITTED`, sau thao tác insert có xử lý xung đột, cần một câu đọc tiếp theo để quan sát bản ghi đã commit; không giả định snapshot của câu lệnh cũ đã chứa hàng đó. Khi transaction đã lỗi, phải rollback thích hợp trước khi tiếp tục truy vấn. [PostgreSQL về READ COMMITTED và ON CONFLICT](https://www.postgresql.org/docs/17/transaction-iso.html#XACT-READ-COMMITTED).

Receipt tạm chiếm chỗ ở bước 3 **chưa được commit riêng**. Nó chỉ trở thành bản ghi công khai cùng kết quả hoàn chỉnh. Nếu process chết trước commit, cả task, job, outbox và receipt bị rollback. Nhờ vậy không cần dọn một receipt `in_progress` đã commit nhưng không có task trong mô hình tối thiểu này.

Tính nguyên tử của giao dịch là cơ sở cho cách ghép các thay đổi trên, không phải một lời hứa do framework web tạo ra. [PostgreSQL về transactions](https://www.postgresql.org/docs/17/tutorial-transactions.html).

Không gọi broker trong giao dịch tạo task để thay cho outbox. Database commit và publish sang broker không mặc nhiên là một giao dịch nguyên tử chung. Chỉ đổi thứ tự hai lệnh không loại bỏ được khe hở sự cố.

### 7.3. Thời hạn giữ và phạm vi bảo đảm

Đồ án v1 chọn giữ receipt đến hết vòng đời workspace, cùng chính sách sao lưu và phục hồi với task. Không có TTL tự xóa khóa sau vài giờ. Receipt chỉ giữ dữ liệu tối thiểu cần thiết, không ghi thông tin bí mật vào khóa.

Lựa chọn này làm lời hứa dễ hiểu: còn workspace và lịch sử dữ liệu được bảo toàn thì cùng scope/khóa không tự trở thành ý định mới. Nếu sản phẩm cần TTL, phải công bố rõ cửa sổ bảo đảm, cách ứng xử với khóa cũ và rủi ro tạo trùng sau khi hết hạn; không thay chính sách lưu giữ âm thầm.

Đổi actor hoặc workspace tạo scope khác. Bởi vậy client phải giữ cả ngữ cảnh cùng khóa khi xử lý kết quả chưa biết. Trong đợt chuyển major version, không tự đổi một lần thử lại từ `CreateTask.v1` sang `CreateTask.v2`; cần giải quyết ý định v1 trước. Idempotency có phạm vi, không phải khử trùng toàn cầu vĩnh viễn cho mọi đường đi của hệ thống.

### 7.4. Những gì được và không được lưu làm biên nhận

- Lưu snapshot thành công sau khi đã dựng được kết quả hợp lệ, trong cùng giao dịch nghiệp vụ.
- Validation thất bại trước giao dịch không chiếm khóa. Người dùng có thể sửa dữ liệu rồi gửi lại khóa chưa được sử dụng thành công.
- Xung đột khóa không thay thế receipt gốc.
- Lỗi tạm thời trước commit rollback mọi thay đổi của lần thử đó; không lưu một lỗi hạ tầng như kết quả nghiệp vụ vĩnh viễn.
- Không cache lỗi mất quyền để phát lại sau này thay cho kiểm tra quyền hiện tại.

Nếu kết nối đến database mất ở ranh giới commit, service có thể chưa biết commit đã xảy ra hay chưa. Lần gọi sau phải tra hoặc tranh chấp cùng scope/khóa trong database, không dựa vào bộ nhớ của process cũ. Không tạo khóa mới để “thoát kẹt”.

## 8. Hợp đồng công việc nền và xử lý lặp

### 8.1. Phân biệt bốn định danh

| ID | Vòng đời | Có dùng để chống trùng không? |
|---|---|---|
| `operation_id` | Một thao tác tạo thành công | Liên hệ task, job và biên nhận |
| `job_id` | Một công việc nền logic | Nhận diện trạng thái job qua nhiều lần thử |
| `event_id` | Một sự kiện outbox logic | Có, theo từng consumer |
| ID lần giao hoặc lần chạy | Mỗi lần chuyển phát/thực thi | Không thay thế event ID ổn định |

Request ID thay đổi ở mỗi lần gọi; event ID không được tạo lại khi dispatcher publish lại cùng hàng outbox. Số lần gọi hàm worker không phải số ý định nghiệp vụ.

### 8.2. Thông điệp có phiên bản và dữ liệu đủ dùng

```json
{
  "message_type": "task.card.build",
  "message_version": 1,
  "event_id": "evt_demo_001",
  "operation_id": "op_demo_001",
  "job_id": "job_demo_001",
  "workspace_id": "ws_demo_001",
  "emitted_at": "2030-06-01T09:00:00Z",
  "task": {
    "id": "task_demo_001",
    "resource_version": 1,
    "title": "Soạn ghi chú tuần",
    "due_date": "2030-06-15",
    "status": "open",
    "created_at": "2030-06-01T09:00:00Z"
  }
}
```

Thông điệp mang snapshot v1 cần để dựng thẻ; worker không âm thầm lấy title hiện tại rồi coi đó là phiên bản 1. Consumer kiểm tra envelope, kiểu thông điệp, phiên bản, workspace, job và đích tài nguyên nhất quán với dữ liệu đã lưu. Không chấp nhận tùy ý tên hàm hoặc mã thực thi trong payload.

Đồ án thiết kế cho khả năng thông điệp bị giao lặp. Tài liệu Celery cũng nhấn mạnh task nên idempotent và phân biệt thời điểm acknowledgement; chỉ bật một tùy chọn acknowledgement không đủ tạo bảo đảm xử lý đúng một lần. Bài này không phụ thuộc việc dùng Celery hay một hàng đợi cụ thể. [Celery task semantics](https://docs.celeryq.dev/en/stable/userguide/tasks.html).

### 8.3. Outbox và worker có hai lớp chống trùng khác nhau

**Dispatcher:** đọc hàng outbox chưa đánh dấu publish, gửi cùng event ID, rồi mới ghi `published_at`. Chết sau publish nhưng trước khi đánh dấu có thể làm publish lặp. Không đánh dấu publish trước khi gửi vì có thể làm mất thông điệp.

**Worker dựng thẻ:** nếu job đã succeeded và dấu processed tương ứng tồn tại, chỉ acknowledgement, không nhận một lượt chạy mới. Với job chưa hoàn tất, sau khi xác thực cấu trúc thông điệp và nhận quyền chạy job, dùng một giao dịch để:

1. Kiểm tra quyền sở hữu lượt chạy bằng lease token hiện tại.
2. Thử ghi `(consumer_name = task-card-v1, event_id)` vào `processed_events`.
3. Nếu đã có dấu hoàn tất, kết thúc như một lần xử lý lặp thành công, không ghi thêm thẻ.
4. Nếu chưa có, ghi thẻ theo `(workspace_id, task_id, resource_version)` và chuyển job sang `succeeded`.
5. Commit dấu đã xử lý, thẻ và trạng thái thành công cùng nhau; chỉ sau đó acknowledgement thông điệp.

Nếu transaction rollback, dấu đã xử lý cũng phải rollback. Đánh dấu xong trước rồi mới tạo thẻ ở giao dịch khác sẽ có nguy cơ mất công việc. Nếu effect nằm ở một hệ thống bên ngoài không cùng transaction, thiết kế trên không còn đủ; cần hợp đồng idempotency ở phía đích hoặc cơ chế bù riêng. Đồ án chủ động giới hạn effect vào thẻ nội bộ cùng database.

### 8.4. State machine và chính sách retry

```text
queued -> running -> succeeded
             |
             +-> retry_wait -> running
             |
             +-> failed
```

- `queued`: đã có job và outbox được commit, chưa có lượt xử lý hoàn tất.
- `running`: một worker có lease có thời hạn; `attempts` tăng khi nhận lượt chạy thực sự, không tăng vì mọi bản sao thông điệp.
- `retry_wait`: lỗi tạm thời; có `next_attempt_at`.
- `succeeded`: thẻ và dấu xử lý đã được commit.
- `failed`: lỗi vĩnh viễn hoặc hết số lần thử; lưu mã lỗi đã làm sạch.

Lease hết hạn cho phép lượt mới nhận việc. Mỗi lần nhận tăng `lease_token`; worker cũ phải kiểm tra token trước khi commit effect. Token cũ không được phép ghi thành công sau khi đã bị thay thế. Việc kiểm tra và ghi effect phải nằm trong cùng ranh giới khóa/giao dịch, không kiểm tra một lần ở đầu rồi ghi tự do sau đó.

Chính sách đồ án: tối đa 4 lần chạy thực sự, lần đầu ngay khi có thể; khoảng chờ sau ba lỗi tạm thời lần lượt là 5, 30, 120 giây, có jitter khi triển khai. Fixture dùng jitter bằng 0 để kết quả xác định. Đây là khoảng chờ tối thiểu theo lịch, không phải cam kết job hoàn tất đúng một thời điểm bất chấp tải.

Thông điệp sai schema hoặc `message_version` chưa hỗ trợ không được thử lại vô hạn. Nếu xác định được job hợp lệ mà worker này không xử lý được phiên bản, ghi `failed` với `UNSUPPORTED_MESSAGE_VERSION`; nếu envelope hỏng đến mức không xác định được job, đưa vào vùng cách ly nội bộ và không cập nhật một job đoán mò. Việc phục hồi thủ công phải phân biệt xử lý lại cùng job với tạo một ý định mới.

### 8.5. Response đọc job là hiện trạng, không phải biên nhận gốc

```json
{
  "contract_version": 1,
  "job": {
    "id": "job_demo_001",
    "state": "succeeded",
    "attempts": 2,
    "next_attempt_at": null,
    "error": null
  }
}
```

Fixture này mô tả một lần tạm lỗi và một lần thành công. Không mâu thuẫn với biên nhận tạo ban đầu có `state = queued`. Client không được thử tạo lại task chỉ vì job dựng thẻ thất bại; task đã tồn tại. Vận hành xử lý lỗi của job là luồng riêng.

## 9. Lập bản đồ phiên bản để thay đổi không làm gãy người dùng

| Loại phiên bản | Ví dụ | Câu hỏi nó trả lời |
|---|---|---|
| Gói Python | Bản phát hành ứng dụng do nhóm đặt | Đang cài artifact nào? |
| Hợp đồng công khai | `/api/v1`, CLI `--contract-version 1` | Bên gọi đang dựa vào lời hứa nào? |
| Nghiệp vụ/fingerprint | `CreateTask.v1` | Cùng khóa được so sánh theo ý nghĩa nào? |
| Thông điệp | `task.card.build`, `message_version = 1` | Consumer hiểu payload nào? |
| Schema lưu trữ | Mã migration nội bộ | Database có cấu trúc nào? |
| Bản ghi tài nguyên | `resource_version = 1` | Đây là lần sửa thứ mấy của task? |

Không bắt mọi con số tăng cùng nhau. Thêm index không đòi `/api/v2`; đổi ý nghĩa `due_date` từ ngày lịch sang timestamp thì không thể che bằng một patch release.

### 9.1. Bảng đánh giá tương thích

| Thay đổi dự kiến | Đánh giá theo hợp đồng bài này |
|---|---|
| Thêm trường tùy chọn trong response | Có thể tương thích nếu client được yêu cầu bỏ qua trường response chưa biết |
| Thêm trường đầu vào tùy chọn | Server mới có thể nhận; client mới không gửi cho server cũ nếu chưa xác nhận khả năng |
| Thêm trường đầu vào bắt buộc | Phá vỡ client v1 |
| Đổi `null` thành chuỗi rỗng cho ngày | Phá vỡ ý nghĩa và fingerprint |
| Đổi mã lỗi hoặc mã thoát đã công bố | Phá vỡ script và nhánh xử lý lỗi |
| Thêm giá trị enum job state | Có thể phá client chỉ hiểu tập đóng; phải thiết kế nhánh trạng thái chưa biết hoặc tăng major |
| Đổi thứ tự log dễ đọc | Không nhất thiết phá vỡ, nếu log đó chưa được hứa làm giao diện máy |
| Đổi thuật toán chuẩn hóa title v1 | Nguy cơ xung đột với receipt cũ; không làm âm thầm |

Request được kiểm tra chặt, response được đọc có khả năng mở rộng là hai chính sách khác nhau. “Bỏ qua trường mới” không có nghĩa chấp nhận enum lạ như thành công. Với trạng thái chưa biết, client nên hiển thị chưa xác định và ngừng suy diễn tác động.

### 9.2. Thứ tự nâng cấp producer và consumer

Một kế hoạch mở rộng có thể là:

1. Migration bổ sung cột mới có thể cùng tồn tại với dữ liệu cũ, chưa xóa cột mà bản ứng dụng cũ còn đọc.
2. Consumer mới đọc được message v1 và v2; kiểm tra bằng fixture của cả hai.
3. Producer mới bắt đầu phát v2 sau khi khả năng đọc đã có.
4. Giữ đường giải quyết biên nhận và ý định đang dở của v1.
5. Chỉ ngừng v1 sau điều kiện ngừng hỗ trợ đã công bố và sau khi xử lý hàng đợi, lịch retry, receipt cần duy trì.

Rollback ứng dụng không đồng nghĩa rollback dữ liệu đã được ghi. Nếu producer đã phát v2 rồi quay lại worker chỉ hiểu v1, các thông điệp tồn đọng vẫn cần nơi xử lý. Kế hoạch phát hành phải ghi rõ ma trận tương thích thay vì chỉ ghi “có thể quay lại image trước”.

## 10. Chứng minh hợp đồng bằng fixture tĩnh

Phần này là bài thiết kế kiểm thử trên giấy hoặc bằng fixture trong bộ kiểm thử riêng của đồ án. Không cần gửi HTTP thật, chạy worker thật hay kết nối database thật để trả lời. Mỗi ca bắt đầu từ trạng thái rỗng, trừ khi mô tả nói rõ tiếp nối.

### 10.1. Ma trận đối chiếu xuyên giao diện

| Ca | Đầu vào hoặc tình huống | Kết quả kỳ vọng |
|---|---|---|
| A | Tạo hợp lệ lần đầu bằng fixture chính | HTTP 201 hoặc CLI 0; 1 task, 1 job, 1 outbox, 1 receipt |
| B | Gửi lại A, cùng scope/khóa/nội dung | Cùng operation/task/job ID, cùng snapshot; số bản ghi không tăng |
| C | Như A nhưng JSON đảo thứ tự trường | Giống B |
| D | Sau A, cùng khóa nhưng đổi hạn thành `2030-06-16` | `IDEMPOTENCY_CONFLICT`; task cũ không đổi |
| E | Hai lời gọi đồng thời cùng scope/khóa/nội dung | Cuối cùng chỉ 1 bộ dữ liệu; bên chờ phát lại hoặc nhận `OPERATION_BUSY` rồi phát lại |
| F | Hai khóa khác nhau, cùng title và ngày | 2 task, 2 job, 2 outbox, 2 receipt |
| G | Lần đầu bỏ `due_date`, lần sau truyền `null`, cùng khóa | Cùng fingerprint và một task |
| H | Title chỉ có U+0020 | `VALIDATION_FAILED`; không có task/job/outbox/receipt |
| I | `due_date = "2030-02-30"` | Lỗi ngày lịch, không phải tự chuyển sang tháng sau |
| J | Cùng khóa và title chỉ khác biểu diễn NFC/NFD tương đương | Cùng kết quả sau chuẩn hóa NFC |
| K | JSON có hai khóa `title` | `INVALID_REQUEST`, chưa tạo command |
| L | CLI có cờ không tồn tại | CLI 2; stdout rỗng; stderr là một JSON lỗi |
| M | Tạo bằng CLI rồi gửi lại bằng HTTP, cùng actor/workspace/khóa | Cùng receipt; không coi adapter là scope mới |
| N | Worker nhận hai bản sao cùng `event_id` hợp lệ | Tối đa một thẻ cho target version; một dấu processed của consumer |
| O | Đọc job sau khi thành công rồi phát lại lệnh tạo | Job hiện trạng là succeeded, receipt vẫn queued như lúc tạo |

Ở ca J, bộ fixture phải ghi rõ hai chuỗi bằng escape Unicode hoặc byte xác định; không chỉ dùng hai dòng nhìn giống nhau rồi tuyên bố đã kiểm thử Unicode. Với fingerprint, so sánh quan hệ bằng/khác và chuỗi canonical kỳ vọng; không bịa một giá trị SHA-256 chưa tính.

### 10.2. Các điểm sự cố và hậu quả dữ liệu

| Điểm sự cố trong mô hình | Dữ liệu sau phục hồi | Cách giải quyết đúng |
|---|---|---|
| Sau chiếm khóa nhưng trước commit tạo task | Không có bộ dữ liệu đã commit của lần đó | Gửi lại cùng khóa có thể bắt đầu lại |
| Sau commit nhưng trước khi trả response | Đã có task/job/outbox/receipt | Cùng khóa lấy lại receipt, không tạo mới |
| Broker chưa nhận được sự kiện outbox | Outbox vẫn chưa đánh dấu publish | Dispatcher còn cơ sở để gửi lại |
| Publish xong nhưng chưa ghi `published_at` | Có thể xuất hiện hai lần giao cùng event | Consumer chống trùng bằng event ID |
| Worker ghi thẻ nhưng transaction chưa commit | Thẻ và dấu processed đều chưa bền vững | Rollback rồi thử lại cùng job/event |
| Worker commit thẻ nhưng chưa acknowledgement | Thẻ và dấu processed đã có | Lần giao lại bỏ qua effect, không thêm thẻ |
| Worker cũ chạy tiếp sau khi lease bị thay | Lease token không còn hợp lệ | Không được commit effect bằng token cũ |

Đây là lập luận cho mô hình giao dịch đã công bố, không phải tuyên bố đã gây sự cố hay đo trên hệ thống thật. Khi đồ án đi vào triển khai, cần biến các tình huống thành kiểm thử cô lập trên môi trường do nhóm sở hữu và được cho phép; không suy từ fixture sang bảo đảm vận hành chưa được kiểm chứng.

### 10.3. Phân lớp kiểm thử cần thiết

- **Schema và normalization:** biên độ dài, kiểu dữ liệu, null, ngày không hợp lệ, trường lạ, Unicode, khóa JSON lặp ở decoder.
- **Application service:** cùng command qua hai adapter có cùng effect và cùng DTO; lỗi validation không tạo dữ liệu.
- **Adapter CLI:** mã thoát, số dòng, phân chia stdout/stderr và ngoại lệ help/version.
- **Adapter HTTP:** method/path, status, header, media type, body thành công và Problem Details.
- **Repository/transaction:** unique constraint, cạnh tranh thật giữa giao dịch, rollback nguyên tử. Mock đơn lẻ không chứng minh được lớp này.
- **Worker:** duplicate event, retry hết lượt, lease hết hạn, phiên bản thông điệp chưa hỗ trợ, commit trước acknowledgement.
- **Tương thích:** bản consumer mới đọc fixture cũ và bản client v1 vẫn xử lý response được cho phép mở rộng.

Snapshot chỉ hữu ích khi kiểm tra cùng ngữ nghĩa. Không xóa đại trà timestamp hoặc ID khỏi snapshot đến mức không còn phát hiện hai task khác nhau; hãy dùng clock và bộ sinh ID giả lập để có giá trị xác định.

## 11. Sản phẩm mẫu: hồ sơ hợp đồng đầu-cuối của một ý định tạo

### 11.1. Kịch bản và sản phẩm đầu ra

Bắt đầu với workspace giả lập `ws_demo_001` chưa có dữ liệu của ý định này, actor tin cậy `actor_demo_001` có quyền, clock và bộ sinh ID đúng fixture mục 1. CLI tạo công việc với hai dấu cách U+0020 ở hai đầu title. CLI không nhận được biên nhận do mất kết nối sau commit; cùng actor gửi lại qua HTTP với title đã bỏ hai dấu cách. Worker sau đó nhận hai bản sao của cùng sự kiện. Giả định lượt xử lý đầu tiên thành công, không có lỗi tạm thời, nên `attempts = 1`.

Sản phẩm là **một hồ sơ JSON tĩnh hoàn chỉnh của hợp đồng**, dùng cùng hàm chuẩn hóa thuần ở mục 2.3 và envelope đầy đủ tại mục 8.2. Đây là dữ liệu mẫu để đọc và đối chiếu, không phải một bài kiểm thử đã chạy hay yêu cầu gửi đi. Các số đếm dưới đây chỉ xét dữ liệu của ý định này; scope không chứa tên giao diện.

```json
{
  "scenario_id": "create_task_contract_v1",
  "trusted_context": {
    "workspace_id": "ws_demo_001",
    "actor_id": "actor_demo_001"
  },
  "cli_argv": [
    "taskbox", "--contract-version", "1", "--json", "task", "create",
    "--workspace", "ws_demo_001",
    "--title", "  Soạn ghi chú tuần  ",
    "--due-date", "2030-06-15",
    "--idempotency-key", "idem_demo_create_001"
  ],
  "http_replay": {
    "method": "POST",
    "path": "/api/v1/workspaces/ws_demo_001/tasks",
    "headers": {
      "Content-Type": "application/json",
      "Accept": "application/json, application/problem+json",
      "Idempotency-Key": "idem_demo_create_001"
    },
    "body": {
      "title": "Soạn ghi chú tuần",
      "due_date": "2030-06-15"
    }
  },
  "normalized_input": {
    "title": "Soạn ghi chú tuần",
    "due_date": "2030-06-15"
  },
  "scope_and_key": [
    "ws_demo_001", "actor_demo_001", "CreateTask.v1", "idem_demo_create_001"
  ],
  "committed_receipt": {
    "contract_version": 1,
    "operation_id": "op_demo_001",
    "task": {
      "id": "task_demo_001",
      "workspace_id": "ws_demo_001",
      "title": "Soạn ghi chú tuần",
      "due_date": "2030-06-15",
      "status": "open",
      "resource_version": 1,
      "created_at": "2030-06-01T09:00:00Z"
    },
    "job": {
      "id": "job_demo_001",
      "state": "queued"
    }
  },
  "http_replay_result": {
    "status": 201,
    "content_type": "application/json",
    "location": "/api/v1/workspaces/ws_demo_001/tasks/task_demo_001",
    "idempotent_replay": true,
    "body_equals_committed_receipt": true
  },
  "counts_after_creation_and_replay": {
    "tasks": 1,
    "jobs": 1,
    "outbox_events": 1,
    "idempotency_receipts": 1,
    "task_cards": 0,
    "processed_events": 0
  },
  "worker_input": {
    "consumer_name": "task-card-v1",
    "event_id": "evt_demo_001",
    "message_version": 1,
    "deliveries": 2
  },
  "final_projection": {
    "workspace_id": "ws_demo_001",
    "task_id": "task_demo_001",
    "resource_version": 1,
    "content": "Soạn ghi chú tuần | Hạn: 2030-06-15"
  },
  "final_processed_marker": {
    "consumer_name": "task-card-v1",
    "event_id": "evt_demo_001"
  },
  "final_job": {
    "id": "job_demo_001",
    "state": "succeeded",
    "attempts": 1,
    "next_attempt_at": null,
    "error": null
  },
  "counts_after_both_deliveries": {
    "tasks": 1,
    "jobs": 1,
    "outbox_events": 1,
    "idempotency_receipts": 1,
    "task_cards": 1,
    "processed_events": 1
  },
  "receipt_job_state_after_worker": "queued"
}
```

`worker_input` chỉ ghi nhận tình huống giao lại; payload được giao là nguyên thông điệp mục 8.2, không phải envelope rút gọn thay thế. `http_replay_result` là mô hình kỳ vọng: `idempotent_replay` biểu diễn header `X-Idempotent-Replay: true`, còn body phải chính là `committed_receipt`. Định dạng nội dung thẻ với dấu `|` là lựa chọn hiển thị của riêng sản phẩm mẫu. Hàng outbox vẫn tồn tại sau publish; số đếm 1 không có nghĩa nó còn chờ gửi. Biên nhận lịch sử vẫn `queued` trong khi hiện trạng job là `succeeded`.

### 11.2. Phân tích lựa chọn thiết kế và nhánh ngoại lệ

1. **Một command, hai cách biểu diễn:** bỏ U+0020 ở rìa trước fingerprint làm đầu vào CLI và HTTP trong hồ sơ tương đương. Không băm `argv`, header hoặc tên adapter vì chúng không thuộc nội dung nghiệp vụ.
2. **Một giao dịch tạo, một biên nhận bất biến:** task, job, outbox và receipt được commit cùng nhau. HTTP phát lại snapshot gốc khi CLI mất kết nối, nhờ đó không cần đoán lần đầu đã tạo hay chưa.
3. **Chống trùng ở nơi ghi effect:** worker dùng event ID ổn định và unique key của thẻ; thẻ, dấu processed và job thành công nằm trong cùng giao dịch. Bản sao thông điệp thứ hai không nhận lượt chạy mới, nên không tăng `attempts` hoặc thêm thẻ.
4. **Tách lịch sử khỏi hiện trạng:** receipt giúp bên gọi khôi phục kết quả tạo; endpoint job giúp đọc tiến độ mới nhất. Trộn hai mục đích sẽ làm replay thay đổi theo thời điểm và không còn là biên nhận gốc.

Nhánh ngoại lệ độc lập: sau khi đã lưu receipt trên, bên gọi giữ nguyên scope/khóa nhưng sửa `due_date` thành `2030-06-16`. Fingerprint khác, vì vậy HTTP trả `409` với `code = IDEMPOTENCY_CONFLICT`, `retryable = false`, `fields = []`; CLI tương ứng thoát 5. Không thay task, không thay receipt và không thêm job/outbox. Nếu chỉ thay thứ tự trường JSON, fingerprint không đổi và vẫn phát lại thành công. Nếu lỗi xảy ra trước commit thay vì sau commit, không có bộ dữ liệu bền vững của lần đó; cùng khóa mới có thể bắt đầu tạo lại theo mục 7.2.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| CLI tạo được nhưng HTTP trả xung đột cho cùng title có khoảng trắng rìa | Hai adapter chuẩn hóa hoặc tính hash khác nhau; ý định tương đương có fingerprint khác | Sai: hash chuỗi CLI gốc → Đúng: dùng chung `normalize_body`, sau đó `fingerprint_v1` trên command |
| Script đọc stdout thất bại dù lệnh tạo đã thành công | Log hoặc nhiều dòng JSON chen vào kênh máy đọc | Sai: in “Đã tạo” trước JSON → Đúng: một JSON object trên một dòng ở stdout, log đi kênh riêng; lỗi đi stderr theo mục 3 |
| Mất response thì client tự sinh khóa mới | Nhầm lỗi truyền tải với xác nhận chưa commit; có thể tạo hai task | Sai: đổi khóa mỗi retry → Đúng: giữ scope/khóa/nội dung, giải quyết receipt; nếu đã sửa ý định thì xử lý xung đột rõ ràng |
| Hai tiến trình đều thấy chưa có khóa rồi cùng tạo | Chỉ `SELECT` trước `INSERT`, không có unique constraint; kiểm tra trong process không khóa được tiến trình khác | Sai: kiểm tra rồi ghi tự do → Đúng: unique toàn scope/khóa và transaction bao trọn task/job/outbox/receipt, xử lý nhánh tranh chấp |
| Lần giao worker sau bỏ qua job nhưng không có thẻ | Dấu processed được commit trước effect; sự cố làm mất phần ghi thẻ | Sai: đánh dấu xong ở giao dịch riêng → Đúng: commit thẻ, dấu processed và job succeeded cùng nhau, rồi mới acknowledgement |
| Script dừng phân loại được lỗi sau khi đổi ngôn ngữ thông báo | Client phân nhánh theo `message` hoặc `detail`, không theo mã công khai | Sai: so sánh câu “Dữ liệu sai” → Đúng: so `code`, giữ mã ổn định và ánh xạ HTTP/CLI từ cùng DTO |
| Receipt trả `succeeded` sau khi worker chạy xong | Adapter dựng lại response từ hiện trạng thay vì snapshot; replay không còn tái hiện kết quả tạo | Sai: cập nhật job trong receipt → Đúng: giữ receipt queued, đọc hiện trạng từ endpoint/lệnh get job |

## Bài thực hành

Sáu bài dưới đi từ biểu diễn đầu vào, xử lý biên, tranh chấp và giao lặp đến thiết kế tiến hóa, tổng hợp lỗi. Mỗi bài độc lập: dùng fixture gốc và chỉ thêm trạng thái được nêu trong chính đề bài.

Dùng đúng fixture Việc Nhỏ của bài, không thêm hệ thống bên ngoài:

1. Với title `Soạn ghi chú tuần`, actor/workspace/khóa gốc nhưng **không có hạn hoàn thành**, viết hai ví dụ đầu vào tĩnh, một CLI và một HTTP. Đầu ra gồm command chuẩn hóa, bốn thành phần scope/khóa và kết luận hai fingerprint bằng hay khác nhau.
2. Giả sử lần đầu đã commit fixture gốc nhưng phía gọi không nhận response. Lần hai dùng cùng khóa nhưng người dùng sửa title thành `Soạn ghi chú tháng`. Đầu ra gồm kết quả, mã lỗi, HTTP/CLI và số task/job/receipt sau lần hai; nêu vì sao không được trả thành công cũ.
3. Hai yêu cầu hợp lệ cùng scope/khóa/nội dung gốc đi vào lúc chưa có receipt commit; giả định chủ sở hữu cuối cùng commit thành công. Vẽ timeline có chỗ chiếm unique key, nhánh chờ có giới hạn, commit và đọc lại; ghi số task cuối cùng.
4. Dispatcher đã publish hai bản sao `evt_demo_001`; worker đầu commit thẻ và dấu processed rồi chưa acknowledgement, job đã succeeded. Đầu ra là tác động của worker sau, số hàng `task_cards`/`processed_events` và kết luận có tăng `attempts` không.
5. Nhóm muốn đổi `due_date` từ ngày tùy chọn thành timestamp bắt buộc mà vẫn giữ `/api/v1`. Đầu ra là bảng các lớp hợp đồng bị ảnh hưởng và kế hoạch chuyển đổi tối thiểu ba bước, có xử lý receipt v1 và message đang chờ.
6. Bốn ca độc lập: thiếu title; khóa là `bad!`; đã có receipt gốc rồi đổi ngày thành `2030-06-16`; database tạm thời chưa dùng được **trước commit**. Lập bảng mã lỗi, HTTP, CLI, chính sách retry và tác động dữ liệu kỳ vọng cho từng ca.

Không cần tính giá trị hash, chạy mã hay thực hiện yêu cầu mạng. Bài làm phải phân biệt trạng thái đã commit với trạng thái chỉ tồn tại trong process.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. Không truyền `--due-date` ở CLI; HTTP có thể bỏ `due_date` hoặc truyền `null`. Ví dụ CLI tĩnh: `taskbox --contract-version 1 --json task create --workspace ws_demo_001 --title "Soạn ghi chú tuần" --idempotency-key idem_demo_create_001`. HTTP tĩnh: `POST /api/v1/workspaces/ws_demo_001/tasks`, header `Content-Type: application/json`, `Idempotency-Key: idem_demo_create_001`, body `{"title":"Soạn ghi chú tuần","due_date":null}`. Command đều có workspace `ws_demo_001`, title `Soạn ghi chú tuần`, `due_date = None`, nên fingerprint bằng nhau. Scope gồm workspace, actor tin cậy, `CreateTask.v1`, khóa. Không đưa tên CLI/HTTP vào scope.
2. Title chuẩn hóa thực sự thay đổi, nên trả `IDEMPOTENCY_CONFLICT`, HTTP 409, CLI 5; vẫn một task, một job và một receipt gốc. Trả thành công cũ sẽ khiến người dùng tưởng title mới đã được ghi. Muốn tạo một ý định khác phải được xác định chủ động, không do bộ retry tự đổi khóa.
3. Timeline hợp lệ: A insert chiếm unique key → B insert cùng key phải chờ → A tạo bộ dữ liệu và commit → B đọc receipt bằng câu lệnh mới và phát lại. Nếu B hết giới hạn chờ trước commit, B rollback và trả `OPERATION_BUSY`, rồi lần thử sau cùng khóa đọc receipt. Chỉ một giao dịch chiếm được unique key. Cuối cùng có một task, không phải hai task rồi xóa bớt.
4. Worker sau nhận ra event đã xử lý và chỉ acknowledgement. Có một thẻ cho task/version và một dấu processed cho consumer/event; không tăng `attempts` vì không nhận lượt chạy thực sự mới. Số lần giao có thể lớn hơn một, không đồng nghĩa số effect lớn hơn một.
5. Bảng ảnh hưởng phải có: CLI parser/JSON đầu vào (kiểu và tính bắt buộc); nghiệp vụ/fingerprint (ý nghĩa ngày và so sánh receipt); dữ liệu (kiểu cột và migration); message/consumer (payload và phiên bản); response/client (cách đọc giá trị). Một kế hoạch: (1) bổ sung lưu trữ cùng consumer đọc được v1/v2, chưa xóa đường cũ; (2) công bố major contract mới hoặc trường mới có giai đoạn chuyển đổi rõ ràng, producer chỉ phát v2 khi consumer đã hỗ trợ; (3) giữ cách giải quyết receipt và ý định v1, xử lý message/retry v1 tồn đọng rồi mới dừng v1 theo điều kiện đã công bố. Không tự đổi một retry v1 thành v2 vì sẽ đổi scope.
6. Bảng kỳ vọng dưới đây phân biệt ca chưa tạo dữ liệu với ca đang có receipt, vì cùng một mã “không retry” không suy ra cùng trạng thái lưu trữ.

| Ca | Mã | HTTP / CLI | Retry và dữ liệu |
|---|---|---|---|
| Thiếu title | `VALIDATION_FAILED` | 422 / 3 | Sửa dữ liệu; không tạo task/job/outbox/receipt |
| Khóa `bad!` | `INVALID_REQUEST` | 400 / 2 | Sửa định dạng; không tạo task/job/outbox/receipt |
| Đổi ngày sau receipt gốc | `IDEMPOTENCY_CONFLICT` | 409 / 5 | Không tự đổi khóa; giữ nguyên bộ dữ liệu gốc |
| Database tạm chưa dùng được trước commit | `TEMPORARILY_UNAVAILABLE` | 503 / 6 | Có thể retry có giới hạn cùng khóa/nội dung; lần thử chưa có bộ dữ liệu commit |

Chỉ ca cuối thuộc chính sách tự retry trong bốn ca này. Lỗi chưa biết kết quả ngay ranh giới commit là tình huống khác, không được suy từ ca “trước commit”.

</details>

## Câu hỏi tự kiểm tra

1. `POST` của HTTP có mặc nhiên idempotent không? Header `Idempotency-Key` có tự tạo bảo đảm dữ liệu không?
2. Vì sao `request_id` không thể thay thế `event_id` hoặc khóa idempotency?
3. Client thấy `retryable = false` có được kết luận chưa có dữ liệu nào commit không? Vì sao?
4. `resource_version = 1` khác `message_version = 1` ở điều gì, dù cùng mang số 1?
5. Vì sao outbox không được đánh dấu publish trước khi gửi và worker không acknowledgement trước commit effect?
6. Thêm trường response tùy chọn và thêm trường request bắt buộc khác nhau thế nào về tương thích với client v1?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Ngữ nghĩa `POST` không tự hứa idempotency; header chỉ là đầu vào của giao thức do ứng dụng công bố. Scope, fingerprint, unique constraint, giao dịch và receipt mới thực hiện bảo đảm của bài.
2. Request ID nhận diện một lần gọi nên có thể thay đổi khi retry. Khóa idempotency nhận diện ý định trong scope, còn event ID nhận diện sự kiện logic qua các lần giao; thay chúng bằng request ID sẽ mất khả năng nhận ra lặp.
3. Không. Cờ này hướng dẫn chính sách tự retry, không mô tả toàn bộ lịch sử commit. Ví dụ lỗi xung đột có `retryable = false` nhưng receipt gốc và task đã tồn tại.
4. Resource version nhận diện lần sửa của task, message version nhận diện cấu trúc/ngữ nghĩa payload mà consumer đọc. Chúng có thể thay đổi độc lập, nên không suy loại phiên bản từ con số.
5. Đánh dấu hoặc acknowledgement quá sớm có thể làm mất căn cứ gửi lại khi process dừng trước effect. Thứ tự gửi rồi đánh dấu, commit rồi acknowledgement cho phép giao lặp; consumer phải chống effect lặp theo hợp đồng đã chốt.
6. Trường response tùy chọn có thể tương thích khi client bỏ qua trường chưa biết. Trường request bắt buộc khiến client cũ không cung cấp được dữ liệu, nên phá hợp đồng v1; không thể che bằng việc chỉ tăng phiên bản gói.

</details>

## Checklist trước khi xuất bản

- [ ] Bảng `CreateTask.v1` ghi rõ kiểu, NFC, U+0020, đơn vị độ dài, null, ngày lịch và cách từ chối trường lạ/khóa JSON lặp.
- [ ] CLI và HTTP của fixture gốc tạo cùng command, scope/khóa và fingerprint sau chuẩn hóa.
- [ ] CLI JSON có đúng một object một dòng ở kênh quy định, mã thoát đúng và không lẫn log; help/version được ghi là ngoại lệ.
- [ ] Hợp đồng HTTP ghi đủ method/path, status 201, Location, media type, hành vi replay và phân biệt 201 với 202.
- [ ] Danh mục lỗi ánh xạ mã ổn định sang HTTP/CLI, có chính sách retry và không công khai stack trace hoặc SQL.
- [ ] Mô hình dữ liệu có unique toàn scope/khóa, thẻ theo task/version và dấu processed theo consumer/event; ràng buộc workspace được nêu rõ.
- [ ] Ranh giới giao dịch bao trọn task/job/outbox/receipt; chỉ trả thành công sau commit và không dùng broker thay outbox.
- [ ] Hồ sơ mất response giữ nguyên khóa/nội dung để giải quyết receipt; nhánh đổi nội dung trả conflict mà không sửa kết quả cũ.
- [ ] Hợp đồng worker giữ event ID ổn định, kiểm tra lease token khi commit và ghi effect/dấu processed/job trong cùng giao dịch.
- [ ] Chính sách tối đa 4 lượt, retry_wait, lỗi vĩnh viễn và phiên bản message chưa hỗ trợ đều có kết quả được xác định.
- [ ] Ma trận phiên bản phân biệt gói/API/nghiệp vụ/message/schema/resource và có đường xử lý receipt, message cũ khi nâng cấp hoặc rollback.
- [ ] Fixture tĩnh có clock/ID xác định, số đếm kỳ vọng, nhánh biên và phân biệt queued trong receipt với hiện trạng job; không ghi chúng là kết quả đã chạy thật.

## 12. Điều kiện hoàn tất lát cắt hợp đồng của đồ án

Trước khi coi phần thiết kế này sẵn sàng cho xây dựng và phát hành, nhóm cần trình bày được một bộ hợp đồng nhất quán:

- Mục đích nghiệp vụ, bất biến và ranh giới commit.
- Bảng đầu vào chuẩn hóa, response và lỗi cho CLI/HTTP.
- Mô hình dữ liệu cùng unique constraint, khóa ngoại và chính sách giữ receipt.
- Scope khóa, fingerprint, hành vi khi cạnh tranh và khi kết quả chưa biết.
- Envelope thông điệp, state machine job, retry và chống effect lặp.
- Bản đồ phiên bản và thứ tự nâng cấp có xét dữ liệu, thông điệp cũ.
- Fixture tĩnh với ID/clock xác định, kèm tiêu chí số lượng bản ghi và tác động.

Một bản OpenAPI đẹp nhưng không giải thích được “commit xong rồi mất response thì sao” là chưa đủ. Một worker chạy nhanh nhưng có thể tạo hai thẻ sau lần giao lại cũng chưa đúng hợp đồng. Giá trị của lát cắt này nằm ở việc người dùng CLI, client HTTP, database và worker đều chia sẻ cùng một định nghĩa về **ý định, kết quả, lỗi và khả năng lặp lại an toàn**.

## Tài liệu tham khảo

1. [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): Tra ngữ nghĩa phương thức, tính idempotent, status 201/202 và header Location để đối chiếu hợp đồng HTTP.
2. [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): Tra các trường Problem Details, media type và cơ chế mở rộng cho mã lỗi công khai.
3. [PostgreSQL 17 — Transactions](https://www.postgresql.org/docs/17/tutorial-transactions.html): Tra tính nguyên tử và commit/rollback, làm cơ sở cho ranh giới task/job/outbox/receipt.
4. [PostgreSQL 17 — Constraints](https://www.postgresql.org/docs/17/ddl-constraints.html): Tra NOT NULL, CHECK, UNIQUE, khóa chính và khóa ngoại cho các bất biến dữ liệu của đồ án.
5. [Celery — Tasks](https://docs.celeryq.dev/en/stable/userguide/tasks.html): Tra idempotent task, acknowledgement và retry; không suy rằng một tùy chọn hàng đợi bảo đảm toàn bộ effect đúng một lần.
