# Chuẩn hóa lỗi dữ liệu thành thông báo phù hợp cho CLI hoặc HTTP

> **Trọng tâm bài học:** Chuẩn hóa lỗi dữ liệu thành mã, vị trí và thông báo an toàn dùng chung, rồi chuyển thành mã thoát CLI hoặc trạng thái HTTP đúng ngữ cảnh. **Nguyên tắc cốt lõi:** Lớp xác thực quyết định dữ liệu có hợp lệ hay không, còn lớp giao diện quyết định cách trình bày; không biến lỗi hệ thống thành lỗi người dùng và không phản chiếu dữ liệu nhạy cảm.

## Mục tiêu học tập

- Phân loại lỗi cú pháp, lỗi mô hình, xung đột nghiệp vụ và lỗi hệ thống để chọn cách phản hồi phù hợp.
- Thiết kế cấu trúc lỗi có `code`, `path`, `message` và mã tra cứu mà không chứa đầu vào bí mật.
- Ánh xạ cùng một lỗi lõi sang `stderr` và mã thoát CLI hoặc trạng thái và JSON HTTP nhất quán.
- Kiểm chứng các trường hợp thiếu, `null`, sai kiểu, vượt biên và nhiều lỗi độc lập bằng kiểm thử hợp đồng.
- Mở rộng quy tắc xác thực mà vẫn giữ ổn định mã lỗi công khai và chính sách bảo vệ dữ liệu.

Một ứng dụng Python có thể nhận cùng một yêu cầu từ dòng lệnh, API web và tác vụ nền. Ví dụ, yêu cầu tạo công việc đều cần `title` hợp lệ và `priority` nằm trong khoảng cho phép. Tuy nhiên, cách báo lỗi cho người đang dùng terminal khác với cách trả lỗi cho một ứng dụng đang gọi HTTP.

Nếu để từng điểm vào tự diễn giải ngoại lệ, ứng dụng dễ có ba cách hiểu khác nhau về cùng một dữ liệu: CLI chấp nhận chuỗi `"3"`, HTTP từ chối chuỗi đó, còn tác vụ nền ghi toàn bộ đối tượng vào log. Chuẩn hóa lỗi giúp tách **quy tắc dữ liệu dùng chung** khỏi **cách trình bày và điều khiển luồng của từng giao diện**.

Bài này dùng một tình huống nhỏ xuyên suốt: kiểm tra dữ liệu trước khi tạo công việc. Mã minh họa dùng thư viện chuẩn Python, với cú pháp dành cho Python 3.10 trở lên. Các ví dụ chỉ xác thực và trả dữ liệu đã chuẩn hóa, chưa ghi cơ sở dữ liệu hay đưa tác vụ vào hàng đợi.

## 1. Hai hợp đồng cần được thiết kế riêng

Có hai nhóm người sử dụng lỗi:

- Người dùng cần biết trường nào sai, sửa thành gì và có thể thử lại hay không.
- Chương trình gọi cần một cấu trúc ổn định để phân nhánh, đánh dấu ô nhập liệu, quyết định mã thoát hoặc diễn giải phản hồi HTTP.

Thông báo tiếng Việt là phần dành cho con người. Mã lỗi và đường dẫn dữ liệu là phần dành cho chương trình. Không nên buộc chương trình tìm chuỗi `"phải là số nguyên"` trong thông báo để đoán nguyên nhân.

Một lỗi nên đi qua các lớp như sau:

```mermaid
flowchart TD
    A["Bytes hoặc tham số từ bên ngoài"] --> B["Giới hạn kích thước và giải mã JSON"]
    B -->|Đọc được| C["Xác thực cấu trúc, kiểu và quy tắc"]
    B -->|Không đọc được| D["InputProblem: mã lỗi và vị trí an toàn"]
    C -->|Không hợp lệ| D
    C -->|Hợp lệ| E["Mô hình đã chuẩn hóa"]
    D --> F["CLI: stderr và mã thoát"]
    D --> G["HTTP: trạng thái, JSON và mã tra cứu"]
    E --> H["Kết quả thành công theo giao diện"]
```

Lớp xác thực không gọi `print()`, không gọi `sys.exit()` và không tạo đối tượng phản hồi của framework web. Nhờ vậy, một gói Python có thể cung cấp phần lõi cho cả lệnh cài qua entry point lẫn dịch vụ chạy dưới WSGI hoặc ASGI.

## 2. Phân loại trước khi viết thông báo

Không phải mọi ngoại lệ xảy ra khi nhận dữ liệu đều là “dữ liệu không hợp lệ”. Việc phân loại sai sẽ khiến khách hàng sửa mãi một yêu cầu vốn không có lỗi, hoặc khiến lỗi lập trình bị che giấu.

Bảng sau là **chính sách minh họa của ứng dụng**, không phải bảng ánh xạ bắt buộc cho mọi hệ thống:

| Tình huống | Phân loại | Cách xử lý CLI | Cách xử lý HTTP |
|---|---|---|---|
| Tên tùy chọn dòng lệnh không tồn tại | Sai cách gọi lệnh | Hướng dẫn sử dụng, thoát `2` | Không có đối chiếu trực tiếp |
| Thân JSON không phân tích được | Lỗi biểu diễn đầu vào | Báo không đọc được JSON, thoát `2` | `400` |
| JSON hợp lệ nhưng thiếu `title` | Lỗi dữ liệu | Báo trường cần bổ sung, thoát `2` | `422` |
| `priority` là chuỗi thay vì số nguyên | Lỗi dữ liệu | Báo kiểu cần nhập, thoát `2` | `422` |
| `priority` là số nguyên nhưng ngoài `1..5` | Lỗi ràng buộc | Báo khoảng cho phép, thoát `2` | `422` |
| Kiểu nội dung không được endpoint hỗ trợ | Lỗi biểu diễn HTTP | Không áp dụng cho lệnh đọc JSON từ stdin | `415` |
| Dữ liệu vượt giới hạn kích thước của ứng dụng | Lỗi giới hạn đầu vào | Báo giới hạn, thoát `2` | `413` |
| Tạo tên đã tồn tại theo ràng buộc duy nhất | Xung đột nghiệp vụ | Báo xung đột, mã thoát đã công bố | Thường dùng `409` |
| Người gọi không được phép sửa công việc | Lỗi phân quyền | Báo không có quyền | Xử lý theo hợp đồng xác thực và phân quyền, không gắn nhãn lỗi trường |
| Kết nối cơ sở dữ liệu hỏng hoặc có lỗi lập trình | Lỗi hệ thống | Thông báo chung, log nội bộ, thoát `1` | `500` hoặc trạng thái lỗi phụ thuộc phù hợp nếu đã phân loại chắc chắn |

Trong bài, `400` biểu thị JSON hỏng và `422` biểu thị dữ liệu có cú pháp JSON hợp lệ nhưng không đáp ứng mô hình. Một API có thể công bố chính sách dùng `400` cho cả hai. Điều quan trọng là áp dụng nhất quán, ghi rõ hợp đồng và không thay đổi tùy endpoint.

### Thiếu, rỗng và `null` không đồng nghĩa

Với trường `title` bắt buộc:

- `{}`: không gửi trường, mã `required`.
- `{"title": null}`: có trường nhưng sai kiểu, mã `invalid_type`.
- `{"title": "   "}`: chuỗi trở thành rỗng sau khi bỏ khoảng trắng ở hai đầu, mã `too_short`.
- `{"title": "Viết tài liệu"}`: hợp lệ.

Dùng `if not data.get("title")` sẽ gom nhiều tình huống vào một nhánh. Kiểm tra sự hiện diện của khóa trước, rồi kiểm tra kiểu, rồi mới kiểm tra giá trị.

## 3. Hình dạng lỗi dùng chung

Ở phần lõi, một lỗi trường có ba thông tin:

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| `path` | `("items", 2, "quantity")` | Vị trí trong dữ liệu, chỉ số mảng bắt đầu từ `0` |
| `code` | `"out_of_range"` | Mã máy đọc, ổn định giữa các lần thay câu chữ |
| `message` | `"Số lượng phải lớn hơn 0."` | Câu hướng dẫn đã được kiểm soát |

Một ngoại lệ của toàn yêu cầu có mã như `INVALID_DATA` hoặc `INVALID_JSON`, cùng danh sách lỗi trường nếu có. Với JSON hỏng, chưa có cây dữ liệu đáng tin cậy để chỉ ra một trường, nên danh sách lỗi trường có thể rỗng.

Đường dẫn rỗng `()` nghĩa là lỗi của đối tượng gốc. Không dùng chuỗi `"items.2.quantity"` làm dạng lưu nội bộ vì dấu chấm có thể xuất hiện trong tên khóa. Danh sách thành phần giữ được sự khác nhau giữa chỉ số `2` và tên khóa `"2"`.

Trong ví dụ, thông báo được viết bằng tiếng Việt ngay trong bộ xác thực để mã dễ theo dõi. Với ứng dụng đa ngôn ngữ, nên lưu `message_key` và các tham số an toàn, sau đó chọn ngôn ngữ ở lớp trình bày. Không dùng toàn bộ đầu vào bị từ chối làm tham số thông báo.

## 4. Phần lõi: giải mã, xác thực và tạo lỗi có cấu trúc

Quy tắc dữ liệu của ví dụ:

- Đối tượng gốc phải là JSON object.
- Chỉ chấp nhận hai trường `title` và `priority`.
- `title` là chuỗi bắt buộc, bỏ khoảng trắng hai đầu, dài từ `1` đến `120` ký tự theo cách đếm `len()` của Python.
- `priority` là số nguyên từ `1` đến `5`, mặc định là `3` nếu không gửi.
- Không tự đổi chuỗi `"3"` thành số `3`. Không coi `true` là số nguyên hợp lệ.
- Giới hạn dữ liệu đầu vào là `65 536` byte.
- Không chấp nhận khóa JSON trùng nhau hoặc hằng số ngoài JSON như `NaN`.

Lưu ý: `len()` đếm phần tử Unicode của chuỗi Python, không phải số byte và cũng không phải lúc nào là số ký tự người dùng cảm nhận trên màn hình. Nếu sản phẩm cần giới hạn theo ký tự hiển thị, đó là một quy tắc khác cần được thiết kế riêng.

Dưới đây là nội dung minh họa cho `input_contract.py`:

```python
from dataclasses import dataclass
import json

MAX_INPUT_BYTES = 65_536


@dataclass(frozen=True)
class Issue:
    path: tuple[str | int, ...]
    code: str
    message: str


@dataclass(frozen=True)
class CreateTask:
    title: str
    priority: int


class InputProblem(Exception):
    def __init__(self, code: str, issues: tuple[Issue, ...] = ()):
        self.code = code
        self.issues = issues
        # Chuỗi ngoại lệ chỉ chứa mã, không chứa dữ liệu người dùng.
        super().__init__(code)


PUBLIC_MESSAGES = {
    "INVALID_JSON": "Không đọc được dữ liệu JSON hợp lệ.",
    "INVALID_DATA": "Dữ liệu chưa đáp ứng yêu cầu.",
    "INPUT_TOO_LARGE": "Dữ liệu vượt giới hạn 65 536 byte.",
    "UNSUPPORTED_MEDIA_TYPE": "Yêu cầu phải dùng application/json.",
    "INTERNAL_ERROR": "Không thể xử lý yêu cầu lúc này.",
}


def _reject_non_json_constant(value: str) -> None:
    # json.loads mặc định có thể nhận một số hằng số ngoài JSON.
    raise ValueError("non_json_constant")


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_json_key")
        result[key] = value
    return result


def parse_json_bytes(raw: bytes) -> object:
    if len(raw) > MAX_INPUT_BYTES:
        raise InputProblem("INPUT_TOO_LARGE")

    try:
        text = raw.decode("utf-8")
        return json.loads(
            text,
            parse_constant=_reject_non_json_constant,
            object_pairs_hook=_unique_object,
        )
    except (ValueError, RecursionError):
        # ValueError bao gồm lỗi giải mã Unicode, JSONDecodeError
        # và các ValueError chủ động phát sinh từ hai hook phía trên.
        # Không trả str(exc), đoạn JSON gốc hay stack trace ra ngoài.
        raise InputProblem("INVALID_JSON") from None


def validate_create_task(data: object) -> CreateTask:
    if not isinstance(data, dict):
        raise InputProblem(
            "INVALID_DATA",
            (Issue((), "invalid_type", "Dữ liệu gốc phải là một đối tượng JSON."),),
        )

    issues: list[Issue] = []

    if any(key not in {"title", "priority"} for key in data):
        # Không phản chiếu tên khóa lạ do người gọi cung cấp.
        issues.append(
            Issue(
                (),
                "unknown_field",
                "Chỉ hỗ trợ các trường title và priority.",
            )
        )

    title = data.get("title")
    if "title" not in data:
        issues.append(Issue(("title",), "required", "Cần cung cấp tiêu đề."))
    elif not isinstance(title, str):
        issues.append(
            Issue(("title",), "invalid_type", "Tiêu đề phải là chuỗi văn bản.")
        )
    elif not title.strip():
        issues.append(
            Issue(("title",), "too_short", "Tiêu đề không được để trống.")
        )
    elif len(title.strip()) > 120:
        issues.append(
            Issue(("title",), "too_long", "Tiêu đề được dài tối đa 120 ký tự.")
        )

    priority = data.get("priority", 3)
    if type(priority) is not int:
        # bool là lớp con của int trong Python; kiểm tra này loại True/False.
        issues.append(
            Issue(("priority",), "invalid_type", "Mức ưu tiên phải là số nguyên.")
        )
    elif not 1 <= priority <= 5:
        issues.append(
            Issue(("priority",), "out_of_range", "Mức ưu tiên phải từ 1 đến 5.")
        )

    if issues:
        raise InputProblem("INVALID_DATA", tuple(issues))

    # Chỉ xây dựng mô hình sau khi toàn bộ kiểm tra đã thành công.
    assert isinstance(title, str)
    assert type(priority) is int
    return CreateTask(title=title.strip(), priority=priority)


def public_error(problem: InputProblem, request_id: str) -> dict[str, object]:
    return {
        "error": {
            "code": problem.code,
            "message": PUBLIC_MESSAGES[problem.code],
            "issues": [
                {
                    "path": list(issue.path),
                    "code": issue.code,
                    "message": issue.message,
                }
                for issue in problem.issues
            ],
            "request_id": request_id,
        }
    }
```

### Những lựa chọn quan trọng trong phần lõi

**Thu thập các lỗi độc lập, không sinh lỗi dây chuyền.** Nếu `title` là số, chỉ báo sai kiểu cho `title`; không tiếp tục gọi `strip()` rồi báo thêm độ dài. Trong khi đó, lỗi ở `priority` vẫn được thu thập để người dùng sửa cả hai trường trong một lần.

**Phân tích JSON không đồng nghĩa với xác thực mô hình.** `[]`, `null` hoặc `42` đều là các giá trị JSON có thể phân tích được, nhưng không phải đối tượng mà thao tác này yêu cầu.

**Chính sách chuyển kiểu phải rõ ràng.** Với hợp đồng nghiêm ngặt này, `3` hợp lệ còn `3.0`, `"3"` và `true` không hợp lệ cho `priority`. Nếu CLI có tùy chọn `--priority 3`, lớp đọc tùy chọn được quyền chuyển văn bản dòng lệnh thành số trước khi gọi bộ xác thực. Không vì CLI cần chuyển kiểu mà âm thầm nới lỏng dữ liệu JSON của API.

**Xử lý JSON trùng khóa là lựa chọn chủ động.** Nếu nhận `{"priority": 1, "priority": 5}`, không nên để các lớp khác nhau tự chọn giá trị khác nhau. Ví dụ từ chối toàn bộ JSON đó. Hook được áp dụng cả cho các object lồng nhau.

**Thông báo và mã lỗi không chứa dữ liệu bí mật.** Bộ phân tích có thể biết một vị trí lỗi cú pháp cụ thể; ví dụ vẫn chọn thông báo ngắn để tránh vô tình đưa mẩu dữ liệu nhạy cảm ra ngoài. Ứng dụng đọc tệp cấu hình có thể bổ sung dòng và cột dạng số nếu đó là thông tin phù hợp và đã được kiểm soát.

## 5. Trình bày cho CLI: stderr, mã thoát và chế độ JSON

CLI có hai luồng với hai mục đích:

- `stdout` dành cho kết quả thành công để có thể đưa vào pipeline.
- `stderr` dành cho chẩn đoán lỗi. Không ghi thêm câu “Đang xử lý…” vào `stdout` khi đầu ra cần được chương trình khác đọc như JSON.

Ví dụ sau đọc JSON UTF-8 từ `stdin`. Đây là cách giữ cùng hợp đồng dữ liệu với HTTP mà không phải đưa dữ liệu nhạy cảm lên danh sách đối số dòng lệnh. Trong thực tế vẫn cần chú ý lịch sử shell nếu người dùng tự gõ dữ liệu trực tiếp trong một lệnh `printf`.

Nội dung minh họa cho `cli.py`:

```python
import argparse
from dataclasses import asdict
import json
import logging
import sys
from uuid import uuid4

from input_contract import (
    MAX_INPUT_BYTES,
    InputProblem,
    parse_json_bytes,
    public_error,
    validate_create_task,
)

logger = logging.getLogger(__name__)
# Chưa cấu hình nơi lưu log nội bộ: không tự đưa traceback ra stderr.
logger.addHandler(logging.NullHandler())
logger.propagate = False


def emit_cli_error(problem: InputProblem, request_id: str, mode: str) -> None:
    payload = public_error(problem, request_id)
    if mode == "json":
        print(json.dumps(payload, ensure_ascii=False), file=sys.stderr)
        return

    error = payload["error"]
    print(f"{error['code']}: {error['message']}", file=sys.stderr)
    for issue in problem.issues:
        # Biểu diễn đường dẫn bằng JSON để không in trực tiếp ký tự điều khiển.
        path = json.dumps(list(issue.path), ensure_ascii=True)
        label = path if issue.path else "<dữ liệu gốc>"
        print(f"  {label}: {issue.message}", file=sys.stderr)
    print(f"Mã tra cứu: {request_id}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Kiểm tra dữ liệu tạo công việc từ JSON qua stdin."
    )
    parser.add_argument("--error-format", choices=("text", "json"), default="text")
    args = parser.parse_args(argv)
    request_id = uuid4().hex

    try:
        # Đọc dư một byte để phát hiện vượt ngưỡng mà không đọc hết đầu vào lớn.
        raw = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
        command = validate_create_task(parse_json_bytes(raw))
    except InputProblem as problem:
        emit_cli_error(problem, request_id, args.error_format)
        return 2
    except Exception:
        # Chỉ bắt rộng tại biên ứng dụng để có thông báo cuối cùng an toàn.
        # Không chuyển mọi ngoại lệ thành INVALID_DATA.
        logger.exception("cli_unexpected_failure request_id=%s", request_id)
        emit_cli_error(InputProblem("INTERNAL_ERROR"), request_id, args.error_format)
        return 1

    print(json.dumps({"valid": True, "data": asdict(command)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Hai lời gọi minh họa trong shell hỗ trợ cú pháp dưới đây:

```sh
printf '%s' '{"title":"   ","priority":"high"}' | python cli.py
printf '%s' '{"title":"   ","priority":"high"}' | python cli.py --error-format json
```

Dạng văn bản có thể hiển thị như sau; mã tra cứu được sinh mới cho mỗi lần chạy:

```text
INVALID_DATA: Dữ liệu chưa đáp ứng yêu cầu.
  ["title"]: Tiêu đề không được để trống.
  ["priority"]: Mức ưu tiên phải là số nguyên.
Mã tra cứu: <mã được sinh cho lần chạy>
```

Trong cả hai chế độ lỗi dữ liệu, `stdout` rỗng và mã thoát là `2`. Khi thành công, mã thoát là `0`, đầu ra chứa đối tượng đã bỏ khoảng trắng ở hai đầu `title` và đã điền mặc định `priority` nếu cần.

Chế độ JSON ở đây áp dụng cho lỗi trong quá trình đọc và xác thực đầu vào. Lỗi cú pháp gọi lệnh như `--error-format yaml` vẫn do `argparse` trình bày theo cơ chế mặc định của nó, với mã thoát `2`. Nếu công cụ cam kết **mọi lỗi CLI** đều có JSON, cần thiết kế thêm lớp xử lý lỗi phân tích đối số, kể cả cách chọn định dạng khi chính tùy chọn định dạng bị sai. Không nên quảng bá cam kết đó khi mới xử lý lỗi dữ liệu.

### Khi có nhiều dòng dữ liệu

Lệnh nhập hàng loạt cần phân biệt ba chính sách:

1. Từ chối cả lô nếu có bất kỳ dòng sai.
2. Nhận các dòng hợp lệ và báo riêng những dòng bị từ chối.
3. Chạy xác thực trước, chỉ ghi khi toàn bộ lô đã hợp lệ.

Không chọn chính sách bằng cách bỏ qua ngoại lệ trong vòng lặp. Báo số bản ghi thành công, thất bại và mã thoát theo hợp đồng. Nếu dùng tệp CSV, vị trí lỗi nên có dòng nguồn và tên cột; đừng nhầm chỉ số phần tử JSON bắt đầu từ `0` với số dòng người dùng thấy trong trình soạn thảo.

## 6. Trình bày cho HTTP: trạng thái và nội dung phải khớp

Một API không nên trả HTTP `200` cho lỗi xác thực rồi yêu cầu khách hàng kiểm tra trường `success: false`. Các thành phần trung gian, thư viện gọi API và hệ thống giám sát đều cần trạng thái HTTP phản ánh đúng kết quả.

Dưới đây là lớp chuyển đổi minh họa cho endpoint `POST /tasks/validate`. Hàm không phụ thuộc WSGI hay ASGI: lớp tích hợp web truyền `body` dạng byte và giá trị `Content-Type`, sau đó dùng bộ ba trả về để xây dựng phản hồi.

Nội dung minh họa cho `http_adapter.py`:

```python
from dataclasses import asdict
import json
import logging
from uuid import uuid4

from input_contract import (
    InputProblem,
    parse_json_bytes,
    public_error,
    validate_create_task,
)

logger = logging.getLogger(__name__)
# Chưa cấu hình nơi lưu log nội bộ: không tự đưa traceback ra stderr.
logger.addHandler(logging.NullHandler())
logger.propagate = False

HTTP_STATUS_BY_CODE = {
    "INVALID_JSON": 400,
    "INVALID_DATA": 422,
    "INPUT_TOO_LARGE": 413,
    "UNSUPPORTED_MEDIA_TYPE": 415,
    "INTERNAL_ERROR": 500,
}


def json_response(
    status: int,
    payload: dict[str, object],
    request_id: str,
) -> tuple[int, list[tuple[str, str]], bytes]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = [
        ("Content-Type", "application/json"),
        ("Content-Length", str(len(body))),
        ("Cache-Control", "no-store"),
        ("X-Request-ID", request_id),
    ]
    return status, headers, body


def handle_validate_request(
    body: bytes,
    content_type: str,
) -> tuple[int, list[tuple[str, str]], bytes]:
    request_id = uuid4().hex
    try:
        media_type = content_type.partition(";")[0].strip().lower()
        if media_type != "application/json":
            raise InputProblem("UNSUPPORTED_MEDIA_TYPE")

        command = validate_create_task(parse_json_bytes(body))
    except InputProblem as problem:
        return json_response(
            HTTP_STATUS_BY_CODE[problem.code],
            public_error(problem, request_id),
            request_id,
        )
    except Exception:
        logger.exception("http_unexpected_failure request_id=%s", request_id)
        return json_response(
            500,
            public_error(InputProblem("INTERNAL_ERROR"), request_id),
            request_id,
        )

    return json_response(
        200,
        {"valid": True, "data": asdict(command)},
        request_id,
    )
```

Đối với dữ liệu `{"title":"   ","priority":"high"}`, trạng thái là `422` và nội dung có dạng:

```json
{
  "error": {
    "code": "INVALID_DATA",
    "message": "Dữ liệu chưa đáp ứng yêu cầu.",
    "issues": [
      {
        "path": ["title"],
        "code": "too_short",
        "message": "Tiêu đề không được để trống."
      },
      {
        "path": ["priority"],
        "code": "invalid_type",
        "message": "Mức ưu tiên phải là số nguyên."
      }
    ],
    "request_id": "<mã được sinh cho yêu cầu>"
  }
}
```

Đây là một **hợp đồng JSON riêng của ví dụ**, dùng `application/json`. Nếu tổ chức chọn một chuẩn định dạng lỗi khác, hãy chuyển đổi tại lớp HTTP và dùng đúng kiểu nội dung của chuẩn đó. Không chỉ đổi `Content-Type` rồi coi cấu trúc bất kỳ là đã tuân thủ chuẩn.

### Những việc lớp HTTP thực tế còn phải đảm nhiệm

- Giới hạn kích thước **trong khi đọc request**, không chỉ sau khi đã đưa toàn bộ body vào bộ nhớ. Hàm minh họa kiểm tra lại kích thước nhưng không thể bảo vệ bước đọc đã xảy ra trước khi gọi nó.
- Với request nén, kiểm soát cả dữ liệu sau giải nén. Không tin riêng `Content-Length` để quyết định lượng tài nguyên được dùng.
- Bắt lỗi đọc request tại lớp web nếu việc đọc phát sinh lỗi trước khi vào hàm xử lý. Trả đúng loại lỗi thay vì mặc định là dữ liệu mô hình sai.
- Áp dụng hợp đồng này cho lỗi xác thực ở query, path và header nếu endpoint sử dụng chúng. Gắn thêm nguồn như `body`, `query` hoặc `path` để tránh nhầm hai trường cùng tên.
- Dùng cùng một handler cho lỗi xác thực phát sinh sớm trong framework. Nếu framework từ chối yêu cầu trước khi chạy hàm nghiệp vụ, một `try/except` bên trong endpoint sẽ không bắt được lỗi đó.
- Để cơ chế chuẩn của framework xử lý việc đóng kết nối, hủy tác vụ và phản hồi đã được gửi. Không cố phát lại một JSON lỗi khi response đã bắt đầu streaming.

Ví dụ chấp nhận media type `application/json` kể cả khi có tham số theo sau, nhưng vẫn chỉ giải mã nội dung bằng UTF-8. Việc hỗ trợ loại media có hậu tố `+json`, charset khác hoặc định dạng khác phải được bổ sung như một chính sách có chủ ý, không suy đoán tùy yêu cầu.

## 7. Chuyển đổi lỗi từ thư viện xác thực và cơ sở dữ liệu

Trong ứng dụng thực tế, lỗi có thể xuất phát từ thư viện mô hình thay vì bộ xác thực tự viết. Không trả nguyên cấu trúc nội bộ của thư viện chỉ vì nó đã là một dictionary.

Một lớp chuyển đổi nên làm ba việc:

1. Đọc danh sách lỗi qua API có tài liệu của thư viện và phiên bản đang dùng.
2. Ánh xạ mã thư viện sang mã công khai của ứng dụng.
3. Chỉ giữ vị trí, thông báo an toàn và những tham số đã được cho phép.

Ví dụ về ý tưởng ánh xạ, không phải API của một thư viện cụ thể:

| Ý nghĩa lỗi phía thư viện | Mã công khai | Thông báo theo ngữ cảnh |
|---|---|---|
| Thiếu trường | `required` | Cần cung cấp tiêu đề |
| Kiểu số nguyên không hợp lệ | `invalid_type` | Mức ưu tiên phải là số nguyên |
| Giá trị nhỏ hơn hoặc lớn hơn giới hạn | `out_of_range` | Mức ưu tiên phải từ 1 đến 5 |
| Trường không được phép xuất hiện | `unknown_field` | Có trường không được hỗ trợ |

Giữ mã thư viện để chẩn đoán nội bộ nếu cần, nhưng không làm nó trở thành hợp đồng với khách hàng một cách vô tình. Khi nâng phiên bản phụ thuộc, kiểm thử lớp ánh xạ vì tên loại lỗi, cấu trúc vị trí và mức độ tự chuyển kiểu có thể thay đổi.

Nếu một lỗi thư viện chưa có ánh xạ, có thể dùng mã dự phòng đã công bố như `invalid_value` **khi đã chắc đó là lỗi xác thực đầu vào**. Không dùng nhánh dự phòng này cho ngoại lệ tùy ý từ mọi thư viện.

### Ràng buộc cơ sở dữ liệu

Kiểm tra “tên này đã tồn tại chưa” trước khi ghi không thay thế ràng buộc duy nhất trong cơ sở dữ liệu. Hai yêu cầu đồng thời vẫn có thể vượt qua lần kiểm tra trước.

Khi lớp lưu trữ nhận lỗi vi phạm ràng buộc:

- Chỉ chuyển một ràng buộc đã biết sang lỗi nghiệp vụ tương ứng, chẳng hạn `TASK_NAME_CONFLICT`.
- Thực hiện rollback giao dịch theo cơ chế của tầng lưu trữ trước khi tiếp tục sử dụng phiên làm việc.
- Không trả câu SQL, tên bảng nội bộ, thông tin kết nối hoặc thông báo driver ra CLI và HTTP.
- Không chuyển toàn bộ lỗi cơ sở dữ liệu thành `409`. Mất kết nối không có nghĩa người dùng đã chọn tên trùng.

Nếu quy tắc phụ thuộc vào trạng thái hiện có, lỗi có thể là xung đột nghiệp vụ thay vì lỗi hình dạng dữ liệu. Tách hai loại giúp khách hàng biết nên sửa trường, tải lại trạng thái hay thử lại sau.

## 8. Thông báo có thể sửa được, không chỉ có thể đọc được

Thông báo tốt thường trả lời được ba câu hỏi:

- Sai ở đâu?
- Quy tắc nào chưa được đáp ứng?
- Bước sửa cụ thể là gì?

| Cách viết ít hữu ích | Cách viết phù hợp hơn |
|---|---|
| `Validation failed` | `Mức ưu tiên phải là số nguyên từ 1 đến 5.` |
| `Invalid value: <toàn bộ dữ liệu>` | `Tiêu đề không được để trống.` |
| `Database integrity error` | `Tên này đã được sử dụng. Chọn tên khác.` nếu đã xác định đúng xung đột |
| `Something went wrong` cho mọi trường hợp | Thông báo theo quy tắc cho lỗi dữ liệu; thông báo chung kèm mã tra cứu cho lỗi hệ thống |

Không khuyên “thử lại” cho lỗi thiếu trường vì gửi lại nguyên yêu cầu không giải quyết được vấn đề. Cũng không hứa rằng sửa một trường là chắc chắn thành công nếu các kiểm tra nghiệp vụ khác chỉ diễn ra ở bước sau.

Mã công khai nên ổn định: sửa `"Tiêu đề phải có nội dung"` thành `"Tiêu đề không được để trống"` không buộc khách hàng đổi logic. Đổi `too_short` thành `invalid_type` cho cùng một tình huống lại có thể là thay đổi hành vi của hợp đồng.

## 9. Bảo vệ dữ liệu và khả năng vận hành

### Không phản chiếu đầu vào một cách tự động

Đầu vào có thể chứa mật khẩu, token, địa chỉ cá nhân, ký tự xuống dòng hoặc chuỗi điều khiển terminal. Không đưa giá trị bị từ chối vào thông báo chỉ để lỗi “chi tiết hơn”. Đối với trường nhạy cảm, ngay cả một phần bị cắt ngắn cũng có thể là thông tin không nên công bố.

Trong ví dụ:

- Thông báo lỗi là câu cố định do ứng dụng kiểm soát.
- Tên trường chưa biết không được phản chiếu.
- Đường dẫn CLI được mã hóa thay vì nối thẳng tên khóa vào terminal.
- Phản hồi HTTP được tạo bằng bộ mã hóa JSON, không ghép chuỗi thủ công.

JSON encoding không thay thế việc hiển thị an toàn trên giao diện web. Ứng dụng khách vẫn phải hiển thị thông báo như văn bản, không chèn nó thành HTML tin cậy.

### Tách thông báo công khai khỏi log

Với lỗi dữ liệu dự kiến, thường không cần ghi stack trace cho từng yêu cầu. Có thể ghi mã lỗi cấp yêu cầu, số lỗi trường, endpoint và mã tra cứu. Tránh dùng giá trị dữ liệu hoặc toàn bộ body làm nhãn metric.

Với lỗi hệ thống, log cần đủ ngữ cảnh để điều tra. Các ví dụ cố ý dùng `NullHandler` và không truyền log lên logger cha để khi chưa cấu hình, traceback không tự xuất hiện trên stderr của CLI. Cấu hình này chưa lưu chẩn đoán: trước khi triển khai phải thay handler mặc định bằng nơi lưu log nội bộ phù hợp. `logger.exception()` tạo bản ghi có traceback; tùy ngoại lệ, chính chuỗi ngoại lệ vẫn có thể chứa dữ liệu nhạy cảm. Cần cấu hình lọc, che dữ liệu và quyền truy cập log, không bật debug công khai.

Một bản ghi nội bộ có thể mang hình dạng:

```text
request_id=<id> event=input_rejected code=INVALID_DATA issue_count=2
```

Mã tra cứu không phải bí mật và cũng không phải thông tin xác thực. Ví dụ tự sinh mã để tránh phản chiếu một header tùy ý. Nếu nhận mã tương quan từ phía khách hàng, cần kiểm tra độ dài, ký tự cho phép và cách nối với mã do hệ thống tin cậy sinh ra.

### Giới hạn số lỗi và độ sâu

Một biểu mẫu nhỏ có thể báo hết lỗi độc lập. Với danh sách hàng chục nghìn phần tử, không nên tạo một phản hồi chứa hàng chục nghìn lỗi.

Có thể công bố chính sách như:

- Tối đa một số lượng lỗi nhất định trong mỗi phản hồi.
- Thêm `truncated: true` khi còn lỗi chưa liệt kê.
- Giới hạn số phần tử, độ sâu và kích thước chuỗi trước các phép kiểm tra đắt tiền.
- Chỉ báo lỗi cấp đối tượng khi không thể tiếp tục xác thực các trường con một cách an toàn.

Bộ xác thực công việc trong bài chỉ có hai trường đã biết và một lỗi chung cho trường lạ, nên không cần cắt danh sách lỗi. Khi mở rộng sang cấu trúc lồng nhau, phải bổ sung chính sách giới hạn; không coi giới hạn kích thước byte là cách duy nhất để kiểm soát tài nguyên.

## 10. Kiểm thử hợp đồng, không chỉ kiểm thử một câu thông báo

Các lớp nên được kiểm thử độc lập rồi kiểm tra lại điểm tích hợp:

| Ca kiểm thử | Điều cần khẳng định |
|---|---|
| Thiếu `title` | `INVALID_DATA`, đường dẫn `title`, mã `required` |
| `title` là `null` | `invalid_type`, không bị coi là thiếu trường |
| `title` toàn khoảng trắng | `too_short` |
| Tiêu đề đúng 120 và 121 ký tự | Một ca hợp lệ, một ca `too_long` |
| Không gửi `priority` | Mô hình nhận mặc định `3` |
| `priority` là `true`, `3.0`, `"3"` | Đều sai kiểu theo hợp đồng nghiêm ngặt |
| `priority` là `0`, `6` | `out_of_range` |
| Cả hai trường sai | Trả hai lỗi độc lập, không phát sinh lỗi dây chuyền |
| Đối tượng gốc là danh sách | Lỗi ở đường dẫn rỗng |
| Có trường ngoài mô hình | `unknown_field`, không phản chiếu tên hay giá trị lạ |
| JSON hỏng, UTF-8 hỏng, khóa JSON trùng | `INVALID_JSON` |
| Dữ liệu vượt 65 536 byte | `INPUT_TOO_LARGE` |
| Lỗi dữ liệu qua CLI | `stdout` rỗng, `stderr` đúng định dạng, thoát `2` |
| Lỗi dữ liệu qua HTTP | Trạng thái `422`, JSON đúng cấu trúc, có mã tra cứu |
| Ngoại lệ hệ thống đã mô phỏng | CLI thoát `1` hoặc HTTP `500`, không lộ chi tiết nội bộ |

Một số kiểm thử minh họa có thể đặt trong `test_input_contract.py` ở dự án thực hành:

```python
import json
import unittest

from input_contract import (
    InputProblem,
    parse_json_bytes,
    public_error,
    validate_create_task,
)
from http_adapter import handle_validate_request


class InputContractTests(unittest.TestCase):
    def test_collects_independent_field_errors(self):
        with self.assertRaises(InputProblem) as captured:
            validate_create_task({"title": " ", "priority": "high"})

        problem = captured.exception
        self.assertEqual(problem.code, "INVALID_DATA")
        self.assertEqual(
            {(issue.path, issue.code) for issue in problem.issues},
            {
                (("title",), "too_short"),
                (("priority",), "invalid_type"),
            },
        )

    def test_boolean_is_not_a_priority(self):
        with self.assertRaises(InputProblem) as captured:
            validate_create_task({"title": "Đọc tài liệu", "priority": True})
        self.assertEqual(captured.exception.issues[0].code, "invalid_type")

    def test_normalizes_and_applies_default(self):
        command = validate_create_task({"title": "  Đọc tài liệu  "})
        self.assertEqual(command.title, "Đọc tài liệu")
        self.assertEqual(command.priority, 3)

    def test_parse_error_does_not_echo_input(self):
        with self.assertRaises(InputProblem) as captured:
            parse_json_bytes(b'{"secret":"DO_NOT_ECHO",')
        encoded = json.dumps(public_error(captured.exception, "test-id"))
        self.assertNotIn("DO_NOT_ECHO", encoded)
        self.assertEqual(captured.exception.code, "INVALID_JSON")

    def test_rejects_duplicate_keys(self):
        with self.assertRaises(InputProblem) as captured:
            parse_json_bytes(b'{"title":"a","title":"b"}')
        self.assertEqual(captured.exception.code, "INVALID_JSON")

    def test_http_maps_model_error_to_422(self):
        status, headers, body = handle_validate_request(
            b'{"title":"ok","priority":9}',
            "application/json",
        )
        payload = json.loads(body)
        self.assertEqual(status, 422)
        self.assertEqual(dict(headers)["Content-Type"], "application/json")
        self.assertEqual(payload["error"]["code"], "INVALID_DATA")
        self.assertEqual(payload["error"]["issues"][0]["path"], ["priority"])
        self.assertTrue(payload["error"]["request_id"])


if __name__ == "__main__":
    unittest.main()
```

Không so sánh toàn bộ JSON như một chuỗi nếu hợp đồng không quy định thứ tự khóa. Không cố định giá trị mã tra cứu ngẫu nhiên trong snapshot. Có thể kiểm tra trường tồn tại, có dạng phù hợp và giống nhau giữa header với body.

Với CLI, bổ sung kiểm thử tích hợp bằng cách chạy tiến trình con, truyền `input` và thu riêng `stdout`, `stderr`, `returncode`. Với HTTP, bổ sung kiểm thử bằng client của framework để chắc rằng handler toàn cục cũng bao phủ lỗi phát sinh trước endpoint. Các đoạn kiểm thử trong bài là mã để người học triển khai và chạy trong dự án, không phải kết quả thực thi được ghi sẵn.

## Sản phẩm mẫu: kiểm chứng một hợp đồng qua CLI và HTTP

Nhóm phát hành công cụ kiểm tra công việc dùng JSON từ `stdin` và endpoint `POST /tasks/validate`. Ba đầu vào cần nghiệm thu là tiêu đề có khoảng trắng, hai trường cùng sai và JSON chưa hoàn tất. Sản phẩm gồm `input_contract.py`, `cli.py`, `http_adapter.py` ở các mục 4–6 cùng chương trình kiểm chứng dưới đây. Chép đúng nội dung ba tệp đó vào cùng một thư mục, lưu đoạn sau thành `demo_contract.py`, rồi chạy `python demo_contract.py` bằng Python 3.10 trở lên trong thư mục này.

```python
import json
import subprocess
import sys

from http_adapter import handle_validate_request


cases = (
    ("hop_le", '{"title":"  Viết tài liệu  "}', 200, None),
    ("sai_truong", '{"title":"   ","priority":"high"}', 422, "INVALID_DATA"),
    ("json_hong", '{"title":', 400, "INVALID_JSON"),
)

for name, text, expected_status, expected_code in cases:
    raw = text.encode("utf-8")
    command = subprocess.run(
        [sys.executable, "cli.py", "--error-format", "json"],
        input=raw,
        capture_output=True,
        check=False,
    )
    status, headers, body = handle_validate_request(raw, "application/json")
    web = json.loads(body)
    assert status == expected_status
    assert int(dict(headers)["Content-Length"]) == len(body)

    if expected_code is None:
        assert command.returncode == 0 and command.stderr == b""
        assert json.loads(command.stdout) == web
        result = {"data": web["data"]}
    else:
        assert command.returncode == 2 and command.stdout == b""
        terminal_error = json.loads(command.stderr)["error"]
        web_error = web["error"]
        assert terminal_error["code"] == web_error["code"] == expected_code
        assert terminal_error["issues"] == web_error["issues"]
        assert terminal_error["request_id"] and web_error["request_id"]
        assert dict(headers)["X-Request-ID"] == web_error["request_id"]
        result = {
            "code": web_error["code"],
            "issue_codes": [issue["code"] for issue in web_error["issues"]],
        }

    print(json.dumps(
        {"case": name, "http": status, "exit": command.returncode, **result},
        ensure_ascii=False,
    ))
```

Đầu ra kỳ vọng khi các kiểm tra đều đạt, không phải biên bản đã chạy sẵn:

```json
{"case": "hop_le", "http": 200, "exit": 0, "data": {"title": "Viết tài liệu", "priority": 3}}
{"case": "sai_truong", "http": 422, "exit": 2, "code": "INVALID_DATA", "issue_codes": ["too_short", "invalid_type"]}
{"case": "json_hong", "http": 400, "exit": 2, "code": "INVALID_JSON", "issue_codes": []}
```

Ba dòng trên là ba tài liệu JSON độc lập theo từng dòng, không phải một mảng JSON. Lời gọi HTTP trong chương trình là kiểm tra lớp chuyển đổi, chưa phải yêu cầu qua máy chủ mạng; cần client kiểm thử của framework khi tích hợp WSGI hoặc ASGI.

Phân tích thiết kế:

1. **Một lõi, hai lớp chuyển đổi:** So sánh mã và danh sách lỗi chứng minh CLI và HTTP dùng cùng quy tắc; không so sánh nguyên chuỗi thông báo hay thứ tự khóa JSON.
2. **Đúng kênh và đúng trạng thái:** Nhánh thất bại yêu cầu `stdout` rỗng, CLI thoát `2` và HTTP không phải `200`. Nhánh thành công trả mô hình đã chuẩn hóa, chưa tạo bản ghi nên endpoint xác thực dùng `200`, không hứa đã tạo tài nguyên.
3. **Mã tra cứu theo từng lần gọi:** CLI và HTTP là hai lần xử lý độc lập nên không buộc mã tra cứu bằng nhau. Chỉ kiểm tra mã trong header HTTP khớp với body của chính phản hồi đó.
4. **Biên cú pháp khác biên mô hình:** JSON chưa hoàn tất đi vào `INVALID_JSON`, `400`, không có lỗi trường. JSON đọc được nhưng hai trường sai đi vào `INVALID_DATA`, `422`, thu thập hai lỗi độc lập.

Nếu `demo_contract.py` không tìm thấy `cli.py`, hoặc một khẳng định thất bại, đó là lỗi thiết lập hay kiểm chứng sản phẩm, không phải lỗi dữ liệu cần gán `422`. Kiểm tra thư mục chạy, ba tệp đầu vào và hợp đồng từng lớp trước khi phát hành.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| `except Exception` ở lớp lõi luôn đổi thành `INVALID_DATA` | Lỗi lập trình hoặc mất kết nối bị đổ cho người gọi; sửa dữ liệu không giải quyết được | Chỉ chuyển ngoại lệ đã nhận diện sang `InputProblem`; ở biên ứng dụng, ngoại lệ bất ngờ đi vào `INTERNAL_ERROR`, CLI `1` hoặc HTTP `500` |
| Trả `str(exc)`, body đầu vào hoặc thông báo driver trong phản hồi | Ngoại lệ có thể chứa token, câu SQL hay ký tự điều khiển | Dùng danh mục thông báo cố định và mã tra cứu; lọc dữ liệu trong log nội bộ, kiểm thử với chuỗi bí mật đánh dấu |
| Dùng `isinstance(priority, int)` hoặc `int(priority)` cho mọi đầu vào | `True` có thể lọt qua, chuỗi bị tự chuyển kiểu trái hợp đồng nghiêm ngặt | Với JSON của bài, kiểm tra `type(priority) is int` rồi mới kiểm tra `1 <= priority <= 5`; chuyển kiểu đối số CLI ở lớp đọc đối số nếu đã công bố |
| In lỗi JSON vào `stdout`, hoặc thêm dòng tiến độ trước kết quả | Pipeline không phân tích được JSON; người gọi không tách được kết quả khỏi chẩn đoán | Thành công chỉ ghi kết quả vào `stdout`; lỗi ghi `stderr` và trả mã thoát đã công bố, kiểm thử ba giá trị riêng |
| Trả HTTP `200` cùng `success: false` cho mọi lỗi | Thư viện gọi và giám sát nhìn thấy thành công giả | Dùng bảng ánh xạ thống nhất: JSON hỏng `400`, mô hình sai `422`, quá lớn `413`; kiểm tra cả status lẫn body |
| Dùng `if not data.get("title")` để bắt mọi lỗi tiêu đề | Thiếu, `null`, sai kiểu và chuỗi trắng bị gộp; mã máy đọc không còn chính xác | Kiểm tra khóa tồn tại → kiểu `str` → nội dung sau `strip()` → độ dài, dừng chuỗi kiểm tra của trường khi gặp lỗi |
| Trả thẳng cấu trúc lỗi của thư viện xác thực và chỉ bắt lỗi bên trong endpoint | Nâng phụ thuộc có thể đổi hợp đồng; lỗi trước endpoint vẫn có hình dạng khác | Viết lớp ánh xạ mã, chỉ giữ dữ liệu an toàn và đăng ký handler toàn cục của framework; thêm kiểm thử hồi quy cho lỗi phát sinh sớm |

## Bài thực hành

Các bài độc lập về dữ kiện; bài 4 là một nhánh mở rộng riêng, không mặc định đưa `due_date` vào kết quả các bài 1–3.

### Bài 1. Lập bảng phản hồi cho dữ liệu cụ thể

Cho bốn body UTF-8: `{"title":`, `{}`, `{"title":"Gửi báo cáo","priority":6}` và `{"title":"  Gửi báo cáo  "}`. CLI chạy với `--error-format json`; HTTP nhận `application/json`.

Lập bảng cho từng body gồm mã lỗi cấp yêu cầu hoặc dữ liệu thành công, cặp `path`/`code` của lỗi trường nếu có, mã thoát CLI, luồng CLI được ghi và trạng thái HTTP. Không cần điền mã tra cứu ngẫu nhiên.

### Bài 2. Kiểm thử không làm lộ dữ liệu

Đầu vào là JSON `{"title":12,"priority":true,"api_token":"SECRET_FOR_TEST"}`. Viết một kiểm thử đơn vị dùng `parse_json_bytes`, `validate_create_task` và `public_error` với mã tra cứu cố định `"test-safe"`.

Yêu cầu đầu ra: khẳng định đúng ba lỗi độc lập với các cặp `path`/`code`, không có lỗi độ dài phát sinh dây chuyền, không có `SECRET_FOR_TEST` hay tên trường lạ `api_token` trong JSON lỗi. Thông báo vẫn phải chỉ dẫn được quy tắc của `title` và `priority`.

### Bài 3. Kiểm chứng biên HTTP và lỗi nội bộ

Dùng riêng `handle_validate_request` để kiểm tra bốn ca: body `b'{'` với `text/plain`; cùng body với `application/json`; body `b'{"title":"x"}'` với `application/json; charset=utf-8`; và body hợp lệ này với `application/json` nhưng hàm `http_adapter.validate_create_task` được mô phỏng phát sinh `RuntimeError("SQL_SECRET")`.

Viết kiểm thử cho status, mã lỗi hoặc dữ liệu thành công, `Content-Length` tính bằng byte và mã tra cứu ở header/body của lỗi. Với ca cuối, khẳng định body không chứa `SQL_SECRET` hay traceback. Có thể dùng `unittest.mock.patch` tại tên hàm được lớp HTTP nhập vào; không cần làm hỏng cơ sở dữ liệu thật.

### Bài 4. Thêm hạn hoàn thành mà không phá vỡ hợp đồng

Mở rộng dữ liệu công việc với trường tùy chọn `due_date`:

- Không gửi trường: không có hạn hoàn thành.
- Gửi `null`: cũng được hiểu là không có hạn hoàn thành.
- Nếu là chuỗi, chỉ chấp nhận dạng `YYYY-MM-DD` và ngày lịch phải tồn tại.
- Không tự chọn múi giờ hoặc chuyển ngày thành thời điểm.
- Ngày không hợp lệ dùng đường dẫn `("due_date",)` và mã `invalid_format`.
- Kiểu không phải chuỗi hoặc `null` dùng mã `invalid_type`.
- CLI và HTTP tiếp tục dùng cùng bộ xác thực, không tự thêm hai bộ quy tắc riêng.

Yêu cầu thực hành:

1. Bổ sung quy tắc mà không thay đổi mã của các lỗi `title` và `priority` đã công bố.
2. Báo đồng thời lỗi ngày và lỗi mức ưu tiên nếu chúng độc lập.
3. Thêm kiểm thử cho `2024-02-29`, `2023-02-29`, `2024-2-9`, chuỗi rỗng, `null` và trường bị thiếu.
4. Kiểm tra đầu ra lỗi không chứa nguyên giá trị ngày bị từ chối.
5. Xác định cách biểu diễn ngày hợp lệ trong JSON thành công trước khi thay đổi mô hình nội bộ.

Đầu vào bổ sung để nghiệm thu nhiều lỗi là `{"title":"Đọc tài liệu","priority":0,"due_date":"2023-02-29"}`. Đầu ra phải có hai lỗi với đường dẫn riêng cho `priority` và `due_date`. Nộp mô hình mở rộng, phần xác thực ngày, điều chỉnh tập trường được phép và các kiểm thử; giữ nguyên hai lớp chuyển đổi hoặc chỉ đổi phần tuần tự hóa nếu thật sự cần.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1.** Bảng kết quả:

| Body theo thứ tự đề | Kết quả lõi | Lỗi trường | CLI | HTTP |
|---|---|---|---|---|
| JSON chưa hoàn tất | `INVALID_JSON` | Danh sách rỗng | `stderr`, thoát `2` | `400` |
| `{}` | `INVALID_DATA` | `["title"]` / `required` | `stderr`, thoát `2` | `422` |
| `priority` bằng `6` | `INVALID_DATA` | `["priority"]` / `out_of_range` | `stderr`, thoát `2` | `422` |
| Tiêu đề có khoảng trắng, thiếu `priority` | `{"title":"Gửi báo cáo","priority":3}` | Không có | JSON thành công trên `stdout`, thoát `0` | `200` |

Ba ca lỗi có `stdout` rỗng; ca thành công không ghi `stderr`. Phân tích cú pháp diễn ra trước xác thực mô hình nên ca đầu không có đường dẫn trường đáng tin cậy. Ca cuối được bỏ khoảng trắng và điền mặc định thay vì bị coi là thiếu mức ưu tiên.

**Bài 2.** Một kiểm thử phù hợp, bổ sung vào dự án thực hành:

```python
import json
import unittest

from input_contract import (
    InputProblem, parse_json_bytes, public_error, validate_create_task,
)


class SafeErrorTests(unittest.TestCase):
    def test_rejected_fields_are_not_echoed(self):
        raw = b'{"title":12,"priority":true,"api_token":"SECRET_FOR_TEST"}'
        with self.assertRaises(InputProblem) as caught:
            validate_create_task(parse_json_bytes(raw))
        problem = caught.exception
        self.assertEqual(problem.code, "INVALID_DATA")
        self.assertEqual(len(problem.issues), 3)
        self.assertEqual(
            {(issue.path, issue.code) for issue in problem.issues},
            {
                ((), "unknown_field"),
                (("title",), "invalid_type"),
                (("priority",), "invalid_type"),
            },
        )
        payload = public_error(problem, "test-safe")
        encoded = json.dumps(payload, ensure_ascii=False)
        self.assertNotIn("SECRET_FOR_TEST", encoded)
        self.assertNotIn("api_token", encoded)
        self.assertEqual(payload["error"]["request_id"], "test-safe")
        self.assertTrue(all(issue.message for issue in problem.issues))
```

Chỉ lỗi cấp gốc được dùng cho trường lạ nên không phản chiếu khóa không tin cậy; kiểm tra kiểu của `title` dừng trước `strip()`. Boolean sai kiểu đối với `priority`, không được đổi thành `1`.

**Bài 3.** Bốn kết quả theo thứ tự là `415 / UNSUPPORTED_MEDIA_TYPE`, `400 / INVALID_JSON`, `200 / {"valid":true,"data":{"title":"x","priority":3}}` và `500 / INTERNAL_ERROR`. Ca đầu bị từ chối media type trước khi đọc JSON nên không trả `400`. Tham số `charset=utf-8` không làm thay đổi media type của ca thứ ba.

Trong kiểm thử ca cuối, dùng:

```python
from unittest.mock import patch

with patch(
    "http_adapter.validate_create_task",
    side_effect=RuntimeError("SQL_SECRET"),
):
    status, headers, body = handle_validate_request(
        b'{"title":"x"}', "application/json"
    )
```

Với mỗi phản hồi, kiểm tra `int(dict(headers)["Content-Length"]) == len(body)` và `Content-Type` là `application/json`. Với ca lỗi, giải mã body rồi so `dict(headers)["X-Request-ID"]` với `payload["error"]["request_id"]`, kiểm tra `issues` rỗng ở các ca này, đồng thời kiểm tra không có `SQL_SECRET` và `Traceback`. Vá tên ở `http_adapter` vì đó là nơi hàm được tra cứu khi chạy; lỗi nội bộ không được đổi thành lỗi mô hình.

**Bài 4.** Gợi ý để tự đối chiếu:

- Kiểm tra dạng chữ trước bằng quy tắc số chữ số cố định, sau đó dùng công cụ phân tích ngày để kiểm tra tính tồn tại. Chỉ một biểu thức chính quy không thể xác minh số ngày của từng tháng.
- `2024-02-29` hợp lệ, `2023-02-29` không hợp lệ và `2024-2-9` không đúng định dạng đã công bố.
- Không giả định hàm phân tích ngày bất kỳ chỉ nhận đúng một định dạng. Bao bọc nó bằng chính sách đầu vào của ứng dụng.
- Có thể dùng chuỗi ISO đã xác minh trong mô hình ví dụ để tiếp tục tuần tự hóa bằng JSON đơn giản. Nếu chuyển sang đối tượng `date`, cần lớp tuần tự hóa có chủ ý; `json.dumps()` mặc định không tự biết cách mã hóa đối tượng đó.
- Cập nhật tập trường được phép để `due_date` không bị báo đồng thời là trường lạ.
- Ngày hợp lệ về lịch chưa chắc hợp lệ về nghiệp vụ. Nếu sau này thêm “không được là ngày quá khứ”, phải xác định ngày tham chiếu và múi giờ trước khi viết quy tắc.

Một phần xác thực ngày có thể đặt sau các kiểm tra trường độc lập và trước `if issues:`. Bổ sung `due_date: str | None = None` vào `CreateTask`, thêm `due_date` vào tập trường cho phép và truyền biến `due_date` khi tạo mô hình:

```python
from datetime import date
import re

due_date = data.get("due_date")
if due_date is not None:
    if not isinstance(due_date, str):
        issues.append(Issue(
            ("due_date",), "invalid_type", "Hạn hoàn thành phải là chuỗi ngày."
        ))
    elif re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", due_date) is None:
        issues.append(Issue(
            ("due_date",), "invalid_format", "Hạn hoàn thành phải có dạng YYYY-MM-DD."
        ))
    else:
        try:
            date.fromisoformat(due_date)
        except ValueError:
            issues.append(Issue(
                ("due_date",), "invalid_format", "Hạn hoàn thành phải là ngày tồn tại."
            ))
```

Giữ chuỗi đã xác minh trong mô hình giúp `asdict()` rồi `json.dumps()` tiếp tục hoạt động; không gửi hoặc gửi `null` đều cho `due_date=None`, được mã hóa thành JSON `null`. Nhánh này công bố luôn khóa `due_date` trong dữ liệu thành công, nên phải đánh giá tương thích với khách hàng kiểm tra schema nghiêm ngặt trước khi phát hành. Ca ngày nhuận `2024-02-29` hợp lệ; `2023-02-29`, `2024-2-9` và chuỗi rỗng trả `invalid_format`; số nguyên trả `invalid_type`. Ca bổ sung phải trả đồng thời `priority/out_of_range` và `due_date/invalid_format`, vì không có nhánh nào được thoát sớm toàn bộ bộ xác thực khi mới phát hiện lỗi mức ưu tiên.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao khách hàng nên phân nhánh theo `code` thay vì tìm một cụm từ trong `message`?
2. Vì sao đường dẫn `("items", 2)` khác `("items", "2")`, và đường dẫn rỗng biểu thị điều gì?
3. Một tên công việc đã tồn tại trong cơ sở dữ liệu khác lỗi độ dài tiêu đề ở điểm nào khi quyết định dùng `409` hay `422`?
4. Vì sao một `try/except` nằm trong endpoint có thể không chuẩn hóa được mọi lỗi xác thực của framework?
5. Điều gì xảy ra nếu khách hàng tự động gửi lại nguyên yêu cầu thiếu trường bắt buộc? Khi nào lời khuyên “thử lại” là không phù hợp?
6. Vì sao có mã tra cứu vẫn không cho phép ghi toàn bộ body hoặc traceback vào phản hồi công khai?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. `code` là hợp đồng máy đọc ổn định; `message` có thể thay đổi câu chữ hoặc ngôn ngữ mà không đổi nguyên nhân. So khớp thông báo khiến thay đổi hiển thị làm hỏng logic khách hàng.
2. Số `2` là chỉ số mảng bắt đầu từ `0`, còn chuỗi `"2"` là tên khóa object. Đường dẫn rỗng chỉ đối tượng gốc, chẳng hạn gốc là danh sách thay vì object; lưu thành phần riêng tránh mất thông tin kiểu và dấu phân cách.
3. Lỗi độ dài xác định được từ chính dữ liệu và mô hình; tên trùng phụ thuộc trạng thái hiện có và ràng buộc duy nhất. Theo chính sách bài, lỗi mô hình dùng `422`, xung đột đã nhận diện dùng `409`; mất kết nối cơ sở dữ liệu không được coi là tên trùng.
4. Framework có thể xác thực path, query hoặc body trước khi gọi endpoint, nên mã bên trong chưa được thực thi. Handler toàn cục và kiểm thử bằng client framework mới kiểm chứng được đường đi này.
5. Dữ liệu không thay đổi thì lỗi thiếu trường vẫn còn, việc gửi lại chỉ tốn tài nguyên. Cần chỉ dẫn bổ sung trường; chỉ khuyên thử lại khi nguyên nhân thật sự có thể tạm thời và chính sách thao tác cho phép thử lại an toàn.
6. Mã tra cứu chỉ nối một phản hồi với bản ghi nội bộ, không làm sạch hay cấp quyền xem dữ liệu. Phản hồi vẫn cần thông báo đã kiểm soát; log cần lọc bí mật và kiểm soát quyền truy cập vì ngoại lệ có thể chứa đầu vào nhạy cảm.

</details>

## Checklist trước khi xuất bản

- [ ] Công bố rõ danh mục mã lỗi, kiểu `path`, thông báo và mã tra cứu trong hợp đồng công khai.
- [ ] Kiểm thử phân biệt thiếu trường, `null`, chuỗi rỗng và sai kiểu; không sinh lỗi dây chuyền cho một trường.
- [ ] Kiểm thử `true`, `3.0`, `"3"`, `0`, `6` theo đúng chính sách nghiêm ngặt của `priority`.
- [ ] Cùng một JSON qua CLI và HTTP cho cùng mã lỗi và danh sách lỗi trường, không yêu cầu mã tra cứu của hai lần gọi bằng nhau.
- [ ] CLI thành công ghi JSON vào `stdout` và thoát `0`; lỗi dữ liệu giữ `stdout` rỗng, ghi `stderr`, thoát `2`; lỗi hệ thống thoát `1`.
- [ ] HTTP phân biệt JSON hỏng, mô hình sai, media type không hỗ trợ, quá lớn và lỗi nội bộ; status khớp body.
- [ ] Phản hồi HTTP có `Content-Length` đúng số byte và `X-Request-ID` khớp mã tra cứu trong body lỗi.
- [ ] Từ chối JSON trùng khóa, hằng số ngoài JSON và dữ liệu vượt giới hạn; lớp web giới hạn ngay trong quá trình đọc request.
- [ ] Kiểm thử với chuỗi bí mật đánh dấu để xác nhận thông báo công khai không lộ giá trị, khóa lạ, SQL hoặc traceback.
- [ ] Cấu hình log nội bộ có lọc dữ liệu, quyền truy cập và mã tương quan; không để `NullHandler` là nơi lưu chẩn đoán duy nhất khi triển khai.
- [ ] Kiểm thử handler framework cho lỗi trước endpoint và kiểm thử hồi quy lớp ánh xạ khi nâng thư viện xác thực.
- [ ] Khi mở rộng trường như `due_date`, xác định đầu ra JSON, cập nhật tập trường được phép và đánh giá tương thích trước phát hành.

## 11. Từ ví dụ nhỏ đến ứng dụng được phát hành

Khi đóng gói và phát hành một ứng dụng Python có cả CLI và dịch vụ web, phần lõi xác thực nên là một thành phần được hai giao diện cùng nhập vào. Hợp đồng lỗi cũng cần được quản lý như một phần giao diện công khai của gói:

- Giữ danh mục mã lỗi ngắn, có ý nghĩa và có nơi công bố.
- Chỉ phụ thuộc thông báo để hiển thị, không dùng nó làm điều kiện điều khiển chương trình.
- Tách lỗi giải mã, lỗi mô hình, lỗi nghiệp vụ, phân quyền và lỗi hệ thống.
- Quy định cách bỏ qua hoặc từ chối trường lạ; không vô tình đưa mọi trường đầu vào vào mô hình ghi cơ sở dữ liệu.
- Kiểm thử hồi quy khi đổi thư viện xác thực hoặc nâng phiên bản framework.
- Thêm trường lỗi mới theo cách khách hàng có thể bỏ qua trường không nhận biết; vẫn đánh giá tương thích nếu có khách hàng kiểm tra schema nghiêm ngặt.
- Không công bố `traceback`, giá trị bí mật hoặc chi tiết lưu trữ chỉ để làm phản hồi “đầy đủ” hơn.

Kết quả cần đạt là: cùng một dữ liệu sai được hiểu theo cùng một quy tắc, nhưng được trình bày đúng với nơi sử dụng. Người ở terminal nhận câu hướng dẫn rõ và mã thoát đúng; chương trình gọi HTTP nhận trạng thái, cấu trúc lỗi ổn định và mã tra cứu; người vận hành giữ đủ thông tin nội bộ để điều tra mà không làm lộ dữ liệu qua phản hồi công khai.

## Tài liệu tham khảo

- [Python: json](https://docs.python.org/3/library/json.html) — Tra cứu `loads`, `JSONDecodeError`, `parse_constant`, `object_pairs_hook` và cách thư viện xử lý số đặc biệt, khóa lặp, mã hóa JSON.
- [Python: argparse](https://docs.python.org/3/library/argparse.html) — Tra cứu lỗi phân tích đối số, `ArgumentParser.error()` và cách CLI trình bày lỗi cách gọi lệnh.
- [Python: sys](https://docs.python.org/3/library/sys.html) — Tra cứu `stdin`, `stdout`, `stderr`, lớp luồng nhị phân và ý nghĩa của `sys.exit()` khi thiết kế mã thoát CLI.
- [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html) — Tra cứu ý nghĩa các trạng thái `400`, `409`, `413`, `415`, `422`, `500` để phân biệt lỗi biểu diễn, xung đột, dữ liệu và hệ thống.
