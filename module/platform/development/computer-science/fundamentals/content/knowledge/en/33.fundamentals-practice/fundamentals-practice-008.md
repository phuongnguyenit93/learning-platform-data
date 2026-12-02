# Đọc, lưu, kiểm tra và khôi phục dữ liệu khi chương trình có lỗi

## 1. Bài toán: chương trình chạy đúng nhưng dữ liệu có thể mất

Trong một chương trình đơn giản, dữ liệu thường được giữ trong biến, danh sách hoặc từ điển. Khi chương trình kết thúc, bộ nhớ tiến trình được hệ điều hành thu hồi. Muốn lần chạy sau tiếp tục công việc, ta phải **lưu trạng thái** xuống một nơi bền vững hơn, như tệp tin hoặc cơ sở dữ liệu. Công việc này gọi là **lưu trữ lâu dài** (*persistence*).

Hãy tưởng tượng một ứng dụng nhỏ quản lý danh sách bài tập. Người học đánh dấu bài đã hoàn thành, nhấn “Lưu”, rồi đóng ứng dụng. Lần sau mở lại, họ kỳ vọng danh sách và trạng thái hoàn thành vẫn còn. Điều gì xảy ra nếu:

- Ứng dụng bị tắt khi đang ghi tệp?
- Máy hết dung lượng hoặc mất điện?
- Người dùng tự sửa tệp, tạo JSON sai cú pháp?
- Phiên bản chương trình mới không hiểu định dạng lưu cũ?
- Hai tiến trình cùng cập nhật một tệp?
- Tệp chính hỏng và bản sao dự phòng cũng không đọc được?

Để xử lý, chương trình phải có quy trình **đọc → phân tích → kiểm tra → xử lý → lưu → xác minh**, cùng với khả năng **phát hiện lỗi và khôi phục có kiểm soát**. Nội dung thực hành này thuộc chương **Thực hành nền tảng** của **COMPUTER_SCIENCE_FUNDAMENTALS**, kết nối các khái niệm biểu diễn thông tin, logic điều kiện, thuật toán, cấu trúc dữ liệu, hệ điều hành, tệp, giao dịch và độ phức tạp.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt dữ liệu trong RAM với dữ liệu đã được lưu bền vững và nêu những kiểu lỗi thường gặp.
2. Đọc và ghi dữ liệu có cấu trúc, xử lý ngoại lệ có chọn lọc, không đánh đồng lỗi với tệp rỗng.
3. Xây dựng các **bất biến dữ liệu** để kiểm tra cú pháp, kiểu, miền giá trị và quan hệ giữa các trường.
4. Giải thích ý nghĩa của ghi tệp tạm rồi thay thế nguyên tử, đồng bộ bộ đệm, bản sao dự phòng và phục hồi.
5. Viết một chương trình Python nhỏ có khả năng lưu, xác thực và đọc bản dự phòng khi tệp chính lỗi.
6. Chọn giữa tệp và cơ sở dữ liệu, biết khi nào cần giao dịch và kiểm soát cập nhật đồng thời.

## 2. Phân loại lỗi trước khi xử lý

Không phải mọi lỗi đều nên dẫn đến cùng một cách xử lý. Nếu ứng dụng gặp dữ liệu không hợp lệ mà âm thầm tạo tệp mới, dữ liệu gốc có thể bị ghi đè và mất luôn cơ hội phục hồi.

| Tình huống | Ví dụ | Cách phản ứng nên cân nhắc |
| --- | --- | --- |
| **Không tìm thấy tệp** | Cài ứng dụng lần đầu, chưa từng lưu | Chỉ tạo trạng thái mặc định khi chắc chắn đây là khởi tạo mới |
| **Không có quyền truy cập** | Thư mục chỉ đọc; quyền hệ điều hành bị hạn chế | Báo lỗi, giữ trạng thái đang làm, không tuyên bố đã lưu |
| **Lỗi I/O** | Ổ đĩa lỗi, thiết bị ngắt kết nối | Dừng thao tác ghi và cho phép thử lại an toàn |
| **Dữ liệu không giải mã được** | Tệp không phải UTF-8 như đã quy định | Không thay thế bằng nội dung rỗng; kiểm tra bản dự phòng |
| **Lỗi cú pháp** | Thiếu dấu ngoặc trong JSON | Báo vị trí lỗi và tìm phiên bản hợp lệ |
| **Lỗi cấu trúc/ngữ nghĩa** | Mã bài trùng; điểm âm; <code>next_id</code> không hợp lệ | Từ chối dùng dữ liệu hoặc chuyển sang công cụ sửa được kiểm soát |
| **Không tương thích phiên bản** | Chương trình chỉ hiểu phiên bản 1 nhưng tệp ghi phiên bản 3 | Không cố ép tệp sang kiểu cũ; dùng quy trình nâng cấp |
| **Dữ liệu bị thay đổi ngoài dự kiến** | Nội dung tệp đổi một vài byte | Kiểm tra mã băm nếu có, điều tra và tìm bản hợp lệ |
| **Lỗi đồng thời** | Hai tiến trình cùng lưu từ dữ liệu cũ | Dùng khóa hoặc giao dịch, kiểm tra phiên bản để tránh mất cập nhật |

Ba nguyên tắc nền tảng:

- **Phát hiện sớm:** kiểm tra dữ liệu khi nó đi qua ranh giới từ tệp hoặc hệ thống ngoài vào chương trình.
- **Thất bại có kiểm soát:** thông báo lỗi đủ rõ, không giấu ngoại lệ quan trọng, không ghi đè dữ liệu nghi hỏng.
- **Bảo toàn bằng chứng:** trước khi phục hồi, giữ lại bản tệp lỗi nếu có thể để chẩn đoán hoặc thử cách cứu dữ liệu khác.

## 3. Biểu diễn trạng thái bằng cấu trúc dữ liệu và JSON

Ta dùng ví dụ danh sách bài cần học:

~~~json
{
  "next_id": 4,
  "items": [
    {"id": 1, "title": "Ôn logic Boolean", "done": true},
    {"id": 2, "title": "Thực hành stack", "done": false},
    {"id": 3, "title": "Tìm hiểu mạng máy tính", "done": false}
  ]
}
~~~

Trong bộ nhớ Python, dữ liệu này có thể là một <code>dict</code> chứa một số nguyên và một <code>list</code> các <code>dict</code>. Khi lưu, chương trình **tuần tự hóa** (*serialize*) sang JSON và mã hóa chuỗi thành byte UTF-8. Khi đọc, chương trình thực hiện chuỗi thao tác ngược:

~~~mermaid
flowchart LR
    A["Đối tượng Python"] --> B["JSON serialization"]
    B --> C["Mã hóa UTF-8"]
    C --> D["Byte trong tệp"]
    D --> E["Giải mã UTF-8"]
    E --> F["JSON parsing"]
    F --> G["Kiểm tra cấu trúc / bất biến"]
    G --> H["Dữ liệu được phép sử dụng"]
~~~

Không nên nhầm các bước:

- **Tệp tồn tại:** chỉ chứng minh có đường dẫn hoặc đối tượng tệp.
- **Tệp đọc được:** chỉ chứng minh hệ điều hành trả về byte.
- **Tệp parse được:** chỉ chứng minh cú pháp JSON hợp lệ.
- **Dữ liệu hợp lệ:** còn phải đúng kiểu, giá trị và quan hệ nghiệp vụ.
- **Dữ liệu đáng tin:** có thể cần kiểm tra nguồn, quyền, tính toàn vẹn hoặc chữ ký.

Ví dụ <code>{"next_id": -2, "items": []}</code> là JSON đúng cú pháp nhưng sai quy tắc cấp mã. Một đoạn JSON chứa đối tượng bài học trùng <code>id</code> cũng không phù hợp dù có thể đọc bình thường.

### 3.1. Tự xác định bất biến dữ liệu

Đối với cấu trúc trên, ta đặt các quy tắc:

1. Đối tượng gốc có đúng hai trường <code>next_id</code> và <code>items</code>.
2. <code>next_id</code> là số nguyên dương, lớn hơn mọi <code>id</code> hiện có.
3. <code>items</code> là danh sách; mỗi phần tử có đúng các trường <code>id</code>, <code>title</code> và <code>done</code>.
4. <code>id</code> là số nguyên dương và **không trùng** trong danh sách.
5. <code>title</code> là chuỗi có nội dung, dài tối đa 200 ký tự.
6. <code>done</code> là giá trị Boolean thực sự (<code>true/false</code>).

Một thuật toán kiểm tra sẽ trả về **đạt** hoặc **không đạt** cùng lý do. Dùng tập hợp (*set*) để phát hiện <code>id</code> trùng giúp chi phí trung bình theo số mục gần <code>O(n)</code> thay vì so sánh mọi cặp mục <code>O(n²)</code>.

### 3.2. Ghi số phiên bản định dạng

Khi ứng dụng phát triển, định dạng lưu có thể thay đổi. Vì vậy, thay vì lưu trực tiếp đối tượng trên, ta có thể thêm một **phong bì dữ liệu** (*envelope*):

~~~json
{
  "format_version": 1,
  "payload": {
    "next_id": 4,
    "items": [
      {"id": 1, "title": "Ôn logic Boolean", "done": true},
      {"id": 2, "title": "Thực hành stack", "done": false},
      {"id": 3, "title": "Tìm hiểu mạng máy tính", "done": false}
    ]
  },
  "sha256": "giá trị mã băm SHA-256 64 ký tự hex được chương trình tính"
}
~~~

Đây là **minh họa cấu trúc**: chuỗi giải thích trong trường <code>sha256</code> không phải mã băm thật nên ví dụ này chưa vượt qua bước kiểm tra checksum. Đoạn mã ở phần sau sẽ tự tính giá trị hợp lệ.

Trường <code>format_version</code> cho phép xác định quy tắc đọc thích hợp. Nếu gặp phiên bản không hỗ trợ, chương trình cần dừng hoặc chuyển qua một **hàm di chuyển dữ liệu (migration)** đã được kiểm thử. Không nên tự bỏ trường lạ rồi giả định nội dung tương thích.

## 4. Vì sao ghi trực tiếp có thể làm hỏng tệp?

Giả sử chương trình thực hiện:

~~~python
# Phản ví dụ: mở "w" thường làm cắt ngắn nội dung cũ ngay lúc mở.
with open("lessons.json", "w", encoding="utf-8") as output:
    output.write(large_json_text)
~~~

Nếu tiến trình kết thúc bất ngờ sau khi tệp đã bị cắt ngắn nhưng chưa ghi xong, ta có thể chỉ còn **một phần JSON**. Chương trình lần sau sẽ không đọc được, trong khi bản cũ đã bị phá hủy.

Một cách tốt hơn cho **một tệp độc lập** là:

1. Tạo tệp tạm **cùng thư mục/hệ thống tệp** với tệp đích.
2. Ghi toàn bộ byte mới vào tệp tạm.
3. Gọi <code>flush()</code> và <code>os.fsync()</code> để yêu cầu đẩy dữ liệu tệp xuống tầng lưu trữ phù hợp.
4. Dùng <code>os.replace()</code> để thay tên tệp đích bằng tệp tạm.
5. Dọn tệp tạm khi có lỗi; nếu cần độ bền cao sau mất điện, xem xét thêm việc đồng bộ thư mục hoặc khả năng giao dịch của hệ lưu trữ.

~~~mermaid
flowchart TD
    A["Tạo dữ liệu mới trong RAM"] --> B["Kiểm tra bất biến"]
    B --> C["Tạo tệp tạm cùng thư mục"]
    C --> D["Ghi đủ byte; flush/fsync"]
    D --> E["Thay thế tệp đích bằng os.replace"]
    E --> F["Kết thúc lưu / kiểm tra lỗi"]
~~~

Phương pháp này thường được gọi là **atomic replace**. Trong điều kiện hệ thống tệp hỗ trợ và tệp tạm nằm cùng hệ thống tệp với tệp đích, thao tác đổi tên có tính nguyên tử ở mức quan sát tên tệp: chương trình đọc thường thấy **phiên bản cũ hoặc mới**, thay vì một phiên bản được viết dở.

**Phải phân biệt hai thuộc tính:**

- **Atomicity (tính nguyên tử):** người đọc không nhìn thấy nửa thao tác thay thế trong điều kiện được bảo đảm.
- **Durability (tính bền vững):** sau khi chương trình báo thành công, dữ liệu có tồn tại được qua mất điện hoặc lỗi hệ thống không?

<code>os.replace()</code> và <code>fsync</code> cải thiện độ an toàn nhưng không tạo bảo đảm tuyệt đối trên mọi hệ điều hành, hệ thống tệp, thiết bị lưu trữ hoặc ổ mạng. Đặc biệt, việc ghi tệp và cập nhật mục thư mục có thể đòi các cơ chế đồng bộ khác nhau. Nếu ứng dụng yêu cầu tính bền vững mạnh, phải kiểm chứng cam kết của nền tảng hoặc dùng cơ sở dữ liệu có giao dịch.

## 5. Chương trình mẫu Python: đọc, kiểm tra, lưu và fallback

Đoạn mã dưới đây được thiết kế cho **một ứng dụng nhỏ chạy một tiến trình**, dùng Python 3.10+ và thư viện chuẩn. Tệp chính là <code>lessons.json</code>, bản dự phòng là <code>lessons.json.bak</code>. Mã minh họa đầy đủ các thao tác chính; không giả định có hệ thống nhiều người ghi đồng thời.

### 5.1. Kiểm tra trạng thái và mã hóa

~~~python
from __future__ import annotations

import hashlib
import hmac
import json
import math
import os
import tempfile
from pathlib import Path
from typing import Any

STORE = Path("lessons.json")
FORMAT_VERSION = 1
MAX_FILE_BYTES = 2_000_000


def empty_state() -> dict[str, Any]:
    return {"next_id": 1, "items": []}


def validate_state(state: Any) -> None:
    """Ném ValueError nếu trạng thái vi phạm bất biến."""
    if type(state) is not dict or set(state) != {"next_id", "items"}:
        raise ValueError("Cấu trúc trạng thái không hợp lệ")

    next_id, items = state["next_id"], state["items"]
    if type(next_id) is not int or next_id < 1:
        raise ValueError("next_id phải là số nguyên dương")
    if type(items) is not list:
        raise ValueError("items phải là danh sách")

    seen_ids: set[int] = set()
    for index, item in enumerate(items):
        if type(item) is not dict or set(item) != {"id", "title", "done"}:
            raise ValueError(f"Mục {index}: sai cấu trúc")
        item_id = item["id"]
        title = item["title"]
        done = item["done"]
        if type(item_id) is not int or item_id < 1:
            raise ValueError(f"Mục {index}: id phải là số nguyên dương")
        if item_id in seen_ids:
            raise ValueError(f"ID trùng: {item_id}")
        seen_ids.add(item_id)
        if type(title) is not str or not 1 <= len(title.strip()) <= 200:
            raise ValueError(f"Mục {index}: tiêu đề không hợp lệ")
        if type(done) is not bool:
            raise ValueError(f"Mục {index}: done phải là Boolean")

    if seen_ids and next_id <= max(seen_ids):
        raise ValueError("next_id phải lớn hơn mọi id đang có")


def canonical_payload_bytes(payload: dict[str, Any]) -> bytes:
    # Chuẩn hóa thứ tự khóa và dấu phân cách để tạo checksum ổn định.
    return json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def encode_store(state: dict[str, Any]) -> bytes:
    validate_state(state)
    digest = hashlib.sha256(canonical_payload_bytes(state)).hexdigest()
    envelope = {
        "format_version": FORMAT_VERSION,
        "payload": state,
        "sha256": digest,
    }
    return (
        json.dumps(envelope, ensure_ascii=False, indent=2, allow_nan=False)
        + "\n"
    ).encode("utf-8")


def decode_store(raw: bytes) -> dict[str, Any]:
    if len(raw) > MAX_FILE_BYTES:
        raise ValueError("Tệp vượt kích thước giới hạn")
    try:
        envelope = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Tệp không phải JSON UTF-8 hợp lệ") from exc

    if type(envelope) is not dict or set(envelope) != {
        "format_version", "payload", "sha256"
    }:
        raise ValueError("Sai định dạng phong bì dữ liệu")
    if type(envelope["format_version"]) is not int:
        raise ValueError("Phiên bản định dạng phải là số nguyên")
    if envelope["format_version"] != FORMAT_VERSION:
        raise ValueError("Phiên bản tệp chưa được hỗ trợ")

    state = envelope["payload"]
    validate_state(state)
    stored_digest = envelope["sha256"]
    if type(stored_digest) is not str:
        raise ValueError("Checksum sai kiểu")

    expected_digest = hashlib.sha256(canonical_payload_bytes(state)).hexdigest()
    if not hmac.compare_digest(stored_digest, expected_digest):
        raise ValueError("Checksum không khớp")
    return state
~~~

**Giải thích các lựa chọn:**

- Dùng <code>type(x) is int</code> để không nhận nhầm <code>True</code>/<code>False</code> là mã số vì <code>bool</code> kế thừa <code>int</code> trong Python.
- Dùng <code>set</code> để kiểm tra ID trùng. Với cấu trúc hiện tại, thời gian kiểm tra chủ yếu gần <code>O(n)</code>, còn bộ nhớ bổ sung là <code>O(n)</code>.
- Giới hạn dung lượng tệp trước khi parse để giảm rủi ro sử dụng tài nguyên quá mức. Đây chưa phải hệ thống giới hạn tài nguyên hoàn chỉnh cho mọi dữ liệu đầu vào.
- Mã băm **SHA-256** ở đây dùng để phát hiện dữ liệu thay đổi không khớp với checksum đã lưu. Nếu ai đó có thể sửa cả <code>payload</code> và checksum, họ vẫn tạo được một tệp “hợp lệ”. SHA-256 đơn lẻ **không xác thực danh tính người ghi**; muốn chống giả mạo cần cơ chế như MAC có khóa bí mật, chữ ký số hoặc kiểm soát quyền.
- Dữ liệu vượt qua <code>validate_state</code> và checksum vẫn có thể sai về ý nghĩa thực tế, chẳng hạn một tiêu đề do người nhập viết sai kiến thức.

### 5.2. Ghi tệp tạm và thay thế

~~~python
def backup_path(path: Path) -> Path:
    return path.with_name(path.name + ".bak")


def atomic_write(path: Path, content: bytes) -> None:
    """Ghi tệp tạm ở cùng thư mục, rồi thay thế đích."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp_path, path)
    finally:
        # Sau replace thành công, đường dẫn tạm không còn tồn tại.
        tmp_path.unlink(missing_ok=True)


def read_verified(path: Path) -> dict[str, Any]:
    """Đọc và xác thực một tệp; không sửa tệp khi đọc thất bại."""
    with path.open("rb") as stream:
        raw = stream.read(MAX_FILE_BYTES + 1)
    return decode_store(raw)


def save_state(path: Path, state: dict[str, Any]) -> None:
    """Bảo toàn bản trước nếu hợp lệ, rồi ghi bản mới."""
    content = encode_store(state)  # Không ghi gì nếu dữ liệu mới sai.
    backup = backup_path(path)

    if path.exists():
        # Không ghi đè primary bị lỗi và không thay backup tốt bằng dữ liệu hỏng.
        read_verified(path)
        old_content = path.read_bytes()
        atomic_write(backup, old_content)
    elif backup.exists():
        # Có backup nhưng thiếu primary: cần xem xét tình trạng trước khi ghi.
        raise RuntimeError("Thiếu tệp chính nhưng có bản dự phòng")

    atomic_write(path, content)


def load_state(path: Path) -> tuple[dict[str, Any], str]:
    """Ưu tiên primary; dùng backup hợp lệ khi primary lỗi."""
    backup = backup_path(path)

    if not path.exists() and not backup.exists():
        return empty_state(), "NEW"  # Chỉ phù hợp nếu thực sự là lần đầu.

    errors: list[str] = []
    for candidate in (path, backup):
        try:
            return read_verified(candidate), str(candidate)
        except (OSError, ValueError) as exc:
            errors.append(f"{candidate}: {type(exc).__name__}: {exc}")

    raise RuntimeError(
        "Không có bản dữ liệu hợp lệ. "
        "Giữ nguyên các tệp để điều tra: " + " | ".join(errors)
    )


if __name__ == "__main__":
    state, source = load_state(STORE)
    print("Nguồn dữ liệu:", source)

    # Minh họa thêm một mục mới và lưu.
    state["items"].append({
        "id": state["next_id"],
        "title": "Ôn thuật toán tìm kiếm",
        "done": False,
    })
    state["next_id"] += 1

    # Nếu đang đọc từ backup, cần phục hồi có kiểm soát trước khi lưu.
    if source not in ("NEW", str(STORE)):
        print("Đã đọc bản dự phòng; dừng trước khi ghi tệp chính.")
    else:
        save_state(STORE, state)
        print("Đã lưu. Kiểm tra lại:", read_verified(STORE))
~~~

### 5.3. Điểm cần hiểu khi chạy ví dụ

**Lần đầu chạy:** chưa có cả hai tệp; chương trình tạo trạng thái trong RAM, thêm mục mới và lưu <code>lessons.json</code>.

**Lần sau chạy:** đọc tệp đã lưu và kiểm tra. Trước khi thay thế tệp chính, chương trình lưu **bản chính cũ đã được kiểm tra hợp lệ** sang <code>lessons.json.bak</code>. Như vậy, nếu bản mới có sự cố, có thể còn một phiên bản trước để khôi phục.

**Tệp chính bị hỏng:** <code>load_state</code> cố đọc bản dự phòng. Nếu backup hợp lệ, chương trình vẫn có thể hiển thị dữ liệu từ đó; ví dụ **chủ động không lưu tiếp** để không ghi đè sự cố khi người dùng chưa kiểm tra.

**Cả hai tệp hỏng:** hàm ném <code>RuntimeError</code>, giữ nguyên cả hai tệp. Đây là tình huống phải thông báo rõ và có thể cần người hỗ trợ. Không thay hai tệp bằng trạng thái rỗng.

**Giới hạn cần biết:** đoạn mã dành cho một tiến trình ghi, không có khóa liên tiến trình, không đảm bảo giao dịch nguyên tử trên **cả hai tệp** primary/backup, và không bảo đảm tính bền vững tuyệt đối qua sự cố nguồn điện trên mọi hệ thống tệp. Khi cần nhiều người ghi, nên dùng cơ sở dữ liệu hoặc thiết kế đồng bộ chuyên dụng.

### 5.4. Khôi phục chủ động từ bản dự phòng

**Đọc fallback** chỉ giúp lấy dữ liệu từ bản dự phòng trong bộ nhớ; nó chưa sửa tệp chính. Nếu đã đánh giá bản dự phòng hợp lệ và chấp nhận mất các cập nhật sau thời điểm tạo backup, có thể triển khai thao tác phục hồi riêng:

~~~python
import shutil
import uuid


def restore_from_backup(path: Path) -> Path | None:
    """
    Phục hồi chỉ khi người vận hành/người dùng đã xác nhận.
    Trả lại đường dẫn lưu bản primary cũ, nếu có.
    """
    backup = backup_path(path)
    read_verified(backup)  # Nếu backup sai, dừng trước khi đụng primary.
    recovered_content = backup.read_bytes()

    damaged_copy = None
    if path.exists():
        damaged_copy = path.with_name(
            f"{path.name}.before-restore.{uuid.uuid4().hex}"
        )
        shutil.copy2(path, damaged_copy)  # Lưu dấu vết tệp trước phục hồi.

    atomic_write(path, recovered_content)
    read_verified(path)  # Xác minh nội dung vừa phục hồi.
    return damaged_copy


# Chỉ gọi khi đã kiểm tra nguồn khôi phục và chấp nhận phiên bản backup:
# old_file = restore_from_backup(STORE)
~~~

Lưu ý, trong kịch bản thực tế cần xác nhận **backup là phiên bản mong muốn**, người thực hiện có quyền phục hồi và dữ liệu bị mất giữa bản sao với bản mới có thể chấp nhận. <code>shutil.copy2</code> lưu bản tệp cũ nhưng thao tác sao chép này không phải giao dịch nguyên tử. Bản phục hồi cũng cần được kiểm tra lại sau ghi.

## 6. Xử lý ngoại lệ đúng mức và tránh mất dữ liệu

Python có nhiều loại ngoại lệ khác nhau. Ví dụ:

- <code>FileNotFoundError</code>: không có đường dẫn tệp cần đọc.
- <code>PermissionError</code>: hệ điều hành từ chối quyền truy cập.
- <code>OSError</code>: lỗi I/O hoặc hệ thống khác.
- <code>UnicodeDecodeError</code>: byte không giải mã đúng theo encoding yêu cầu.
- <code>json.JSONDecodeError</code>: nội dung không phải JSON hợp lệ.
- <code>ValueError</code>: nội dung không vượt qua kiểm tra nghiệp vụ do chương trình đặt ra.

Không nên viết:

~~~python
# Phản ví dụ: dữ liệu hỏng bị đối xử như chưa từng có dữ liệu.
try:
    state = read_verified(STORE)
except Exception:
    state = empty_state()
    save_state(STORE, state)
~~~

Vấn đề là <code>except Exception</code> quá rộng và khiến lỗi có thể gây mất dữ liệu bị nuốt mất. Ngoài ra, việc lưu ngay sau lỗi có thể ghi đè tệp cũ hoặc phá bản dự phòng hợp lệ.

Một thiết kế tốt hơn nên:

1. Phân biệt **khởi tạo mới** và **mất tệp bất thường** bằng ngữ cảnh vận hành.
2. Chỉ bắt các ngoại lệ mà nhánh xử lý có thể giải quyết có ý nghĩa.
3. Báo lỗi cho người dùng bằng thông tin dễ hiểu, đồng thời lưu thông tin kỹ thuật phù hợp vào log.
4. Không tuyên bố đã lưu thành công khi hàm ghi gặp ngoại lệ.
5. Cho phép người dùng thử lại, chọn bản khôi phục hoặc xuất dữ liệu đang còn trong RAM khi phù hợp.

### 6.1. Không che nguyên nhân gốc

~~~python
try:
    state, source = load_state(STORE)
except RuntimeError as exc:
    print("Không thể mở dữ liệu an toàn.")
    print("Chi tiết chẩn đoán:", exc)
    # Dừng hoặc chuyển sang giao diện khôi phục, tránh tự ghi đè.
~~~

Đối với ứng dụng có người dùng thực, chi tiết lỗi trong log có thể chứa tên tệp, định danh hoặc đường dẫn nhạy cảm; cần giới hạn và loại bỏ thông tin không cần thiết trước khi hiển thị công khai.

## 7. Kịch bản lỗi theo thời điểm ghi

Giả sử tệp chính đang chứa phiên bản **A**, chuẩn bị ghi phiên bản **B**. Bảng sau xem xét từng điểm mà tiến trình có thể dừng:

| Thời điểm xảy ra lỗi | Điều thường còn lại | Cách xử lý |
| --- | --- | --- |
| Trước khi tạo tệp tạm | Tệp chính A nguyên trạng | Đọc A, sửa nguyên nhân lỗi và thử lại |
| Đang ghi tệp tạm | A vẫn tồn tại; tệp tạm có thể chưa hoàn chỉnh | Giữ A, dọn tệp tạm khi an toàn |
| Sau khi tệp tạm được ghi, trước replace | A còn; tệp tạm có thể chứa B | Có thể chọn thao tác thay thế lại sau khi xác minh |
| Sau khi replace thành công | Thường thấy B ở đường dẫn chính | Đọc lại và xác thực B; khi cần xét khả năng mất điện phải kiểm tra bảo đảm hệ thống tệp |
| Đang tạo/cập nhật bản backup | Backup có thể là phiên bản cũ hoặc mới theo thời điểm thay thế | Chỉ tin bản vượt qua kiểm tra; không tự xóa tệp nghi hỏng |
| Backup hợp lệ nhưng primary hỏng | Còn bản dữ liệu trước đó | Cho xem bản backup, giải thích mất mát có thể xảy ra và phục hồi có xác nhận |
| Cả primary và backup không hợp lệ | Không còn nguồn phục hồi đáng tin trong hai tệp | Dừng ghi, tìm snapshot hoặc nguồn độc lập khác |

Sự cố **mất điện** khác với việc chỉ dừng tiến trình. Các dữ liệu còn trong bộ đệm của hệ điều hành hoặc thiết bị có thể chưa được lưu bền vững. Vì vậy, để kiểm chứng khả năng chịu mất điện, phải hiểu hành vi hệ thống tệp và công nghệ lưu trữ cụ thể.

### 7.1. Tính chất cần đảm bảo

Đối với ứng dụng nhỏ, ta có thể đặt:

- **Safety:** không dùng dữ liệu chưa kiểm tra; không xuất bản nội dung ghi dở như phiên bản hợp lệ.
- **Recoverability:** nếu có bản sao hợp lệ, ứng dụng có đường khôi phục rõ ràng.
- **No silent data loss:** không tự bỏ dữ liệu cũ mà không cảnh báo.
- **Idempotency khi phù hợp:** thử lại một yêu cầu không tạo ra kết quả bị lặp không mong muốn.

Ví dụ: người dùng bấm “Thêm bài học” và mạng bị ngắt trước khi nhận phản hồi. Nếu chương trình gửi lại yêu cầu mà không có mã định danh thao tác, máy chủ có thể tạo hai bài giống nhau. Một **idempotency key** hoặc quy tắc kiểm tra trùng theo nghiệp vụ giúp xử lý việc thử lại.

## 8. Kiểm tra toàn vẹn: checksum, phiên bản và bản sao

### 8.1. Checksum trả lời câu hỏi gì?

Một mã băm như SHA-256 biến dữ liệu byte thành giá trị cố định 256 bit. Nếu byte thay đổi, mã băm thường thay đổi, nên có thể phát hiện nhiều dạng hỏng dữ liệu. Nhưng mã băm lưu cùng tệp **không bảo vệ trước kẻ có thể sửa cả dữ liệu lẫn mã băm**.

| Cơ chế | Tác dụng chính | Giới hạn |
| --- | --- | --- |
| Kiểm tra JSON | Phát hiện dữ liệu không đúng cú pháp | Không phát hiện lỗi ngữ nghĩa |
| Kiểm tra schema/bất biến | Ngăn dùng trạng thái sai kiểu hoặc sai quy tắc | Không chứng minh dữ kiện thực tế đúng |
| Checksum/mã băm | Phát hiện dữ liệu không khớp mã băm đi kèm | Không xác thực tác giả nếu mã băm cũng sửa được |
| HMAC/chữ ký số | Xác thực tính toàn vẹn có gắn với khóa thích hợp | Cần quản trị khóa và thiết kế giao thức |
| Backup/snapshot | Có một phiên bản khác để phục hồi | Có thể cũ, lỗi hoặc không cập nhật đủ thường xuyên |
| Giao dịch cơ sở dữ liệu | Nhóm thay đổi có tính nhất quán/nguyên tử theo thiết kế DB | Vẫn cần cấu hình độ bền, backup và kiểm soát ứng dụng |

Không nên coi **checksum** và **backup** là một: checksum giúp **phát hiện**, backup giúp **phục hồi**. Cả hai cần được kiểm tra định kỳ.

### 8.2. Bản sao tốt phải độc lập đủ mức

Nếu primary và backup nằm cùng ổ đĩa, lỗi hỏng thiết bị có thể làm mất cả hai. Nếu backup bị ghi đè sau mỗi thao tác và thao tác đó mang dữ liệu sai hợp lệ về cú pháp, ta có thể mất các phiên bản tốt trước đó.

Tùy mức độ quan trọng, có thể cần:

- Nhiều phiên bản backup theo thời gian thay vì chỉ một tệp <code>.bak</code>.
- Bản sao ở ổ đĩa hoặc nơi lưu trữ độc lập, với quyền truy cập được giới hạn.
- Kiểm tra checksum, tính toàn vẹn và khả năng khôi phục định kỳ.
- Theo dõi **RPO** (*Recovery Point Objective*: có thể chấp nhận mất tối đa bao nhiêu dữ liệu theo thời gian) và **RTO** (*Recovery Time Objective*: cần khôi phục trong bao lâu).

Ví dụ, nếu sao lưu một lần mỗi ngày, một sự cố ngay trước lần sao lưu tiếp theo có thể khiến dữ liệu phát sinh trong gần một ngày không còn trong bản sao. Muốn RPO thấp hơn, tần suất sao lưu hoặc cơ chế nhật ký phải tương ứng.

## 9. Khi nhiều tiến trình cùng ghi: khóa, phiên bản và giao dịch

Mã ví dụ chỉ phù hợp khi **một tiến trình** được phép ghi. Nếu A và B cùng đọc phiên bản 5 rồi lần lượt lưu dữ liệu mới, cập nhật của người ghi trước có thể biến mất:

~~~mermaid
sequenceDiagram
    participant A as Tiến trình A
    participant F as Tệp / trạng thái
    participant B as Tiến trình B
    A->>F: Đọc phiên bản 5
    B->>F: Đọc phiên bản 5
    A->>F: Ghi thay đổi A (phiên bản 6)
    B->>F: Ghi thay đổi B từ bản 5
    Note over F: Thay đổi A có thể bị mất
~~~

Đây là lỗi **lost update**. Tính nguyên tử của mỗi lần thay tệp không tự giải quyết xung đột giữa hai người ghi.

Hai cách tiếp cận thường gặp:

1. **Khóa (locking):** chỉ cho một tiến trình thực hiện đoạn đọc–sửa–ghi tại một thời điểm; khóa phải có phạm vi và cách xử lý lỗi rõ ràng.
2. **Kiểm tra phiên bản (optimistic concurrency control):** mỗi bản dữ liệu có <code>revision</code>; khi ghi, chỉ chấp nhận nếu phiên bản hiện tại vẫn bằng phiên bản đã đọc, nếu không phải tải lại và hòa giải thay đổi.

Phép kiểm tra phiên bản và việc ghi phải được thực hiện **nguyên tử**; kiểm tra trước rồi ghi sau bằng hai thao tác không có khóa vẫn để lọt lỗi đua.

### 9.1. Cơ sở dữ liệu có giao dịch

Khi dữ liệu cần nhiều bảng, nhiều người truy cập hoặc nhiều thao tác phải thành công/thất bại cùng nhau, cơ sở dữ liệu thường phù hợp hơn tệp JSON đơn lẻ.

Các tính chất **ACID**:

| Tính chất | Ý nghĩa thực hành |
| --- | --- |
| **Atomicity** | Một giao dịch có nhiều thay đổi thì hoặc được chấp nhận đồng bộ, hoặc không chấp nhận phần dở dang |
| **Consistency** | Giao dịch chuyển dữ liệu giữa các trạng thái thỏa các ràng buộc đã đặc tả |
| **Isolation** | Các giao dịch đồng thời có mức cách ly được quy định |
| **Durability** | Giao dịch đã xác nhận được lưu bền vững theo cam kết cấu hình của hệ thống |

Ví dụ với <code>sqlite3</code> trong Python, một giao dịch có thể cập nhật danh sách và ghi sự kiện lịch sử cùng lúc:

~~~python
import sqlite3

connection = sqlite3.connect("learning.db")
try:
    with connection:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS tasks "
            "(id INTEGER PRIMARY KEY, title TEXT NOT NULL, done INTEGER NOT NULL)"
        )
        connection.execute(
            "CREATE TABLE IF NOT EXISTS audit "
            "(id INTEGER PRIMARY KEY, message TEXT NOT NULL)"
        )

    with connection:
        connection.execute(
            "INSERT INTO tasks (title, done) VALUES (?, ?)",
            ("Ôn cấu trúc dữ liệu", 0),
        )
        connection.execute(
            "INSERT INTO audit (message) VALUES (?)",
            ("Đã thêm một bài cần học",),
        )
finally:
    connection.close()
~~~

Đoạn SQL dùng tham số <code>?</code> thay vì ghép chuỗi từ dữ liệu người dùng. Với khối <code>with connection</code>, sqlite3 xác nhận giao dịch khi hoàn tất thành công và rollback khi có lỗi, theo cơ chế quản lý giao dịch của kết nối. Trong hệ thống thực tế cần hiểu chế độ giao dịch, ràng buộc dữ liệu, cấu hình journaling và yêu cầu về backup. Không nên giả định rằng chuyển sang SQLite đồng nghĩa ứng dụng không thể mất dữ liệu trong bất kỳ sự cố nào.

## 10. Thiết kế quy trình đọc–sửa–lưu như máy trạng thái

Một giao diện quản lý dữ liệu có thể có các trạng thái sau:

~~~mermaid
stateDiagram-v2
    [*] --> LOADING
    LOADING --> READY: Primary hợp lệ
    LOADING --> RECOVERY_AVAILABLE: Chỉ backup hợp lệ
    LOADING --> NEW_DOCUMENT: Chưa có dữ liệu lần đầu
    LOADING --> ERROR: Không có dữ liệu hợp lệ
    NEW_DOCUMENT --> DIRTY: Người dùng nhập
    READY --> DIRTY: Người dùng thay đổi
    DIRTY --> SAVING: Yêu cầu lưu
    SAVING --> READY: Ghi và xác minh thành công
    SAVING --> SAVE_FAILED: Lỗi I/O hoặc kiểm tra
    SAVE_FAILED --> DIRTY: Sửa lỗi / thử lại
    RECOVERY_AVAILABLE --> READY: Xác nhận và phục hồi
    RECOVERY_AVAILABLE --> ERROR: Từ chối / phục hồi thất bại
    ERROR --> [*]
~~~

Trạng thái **DIRTY** nghĩa là dữ liệu trong RAM đã khác phiên bản lưu cuối. Nếu ghi thất bại, ứng dụng phải tiếp tục cảnh báo “Có thay đổi chưa lưu”; không nên chuyển sang **READY** chỉ vì đã gọi hàm lưu.

Nếu người dùng đóng ứng dụng khi DIRTY hoặc SAVE_FAILED, giao diện cần thông báo nguy cơ mất thay đổi. Khi lỗi đọc nghiêm trọng, chế độ **chỉ đọc** để kiểm tra dữ liệu còn lại thường an toàn hơn việc cho phép ghi ngay.

## 11. Kiểm thử lỗi có chủ đích

Chỉ thử trường hợp lưu thành công chưa đủ. Nên tự tạo các tình huống lỗi **trên bản dữ liệu thử nghiệm**, không thực hiện trực tiếp trên tài liệu quan trọng.

### 11.1. Bảng kiểm thử

| Ca | Dữ liệu / thao tác | Kết quả kỳ vọng |
| --- | --- | --- |
| T01 | Cả primary và backup chưa tồn tại trong lần khởi tạo mới | Tạo trạng thái mặc định trong RAM |
| T02 | Primary hợp lệ, checksum đúng | Đọc đúng dữ liệu và nguồn |
| T03 | Primary bị cắt giữa JSON, backup hợp lệ | Phát hiện lỗi, đọc backup và thông báo nguồn |
| T04 | JSON parse được nhưng có ID trùng | Không chấp nhận dữ liệu |
| T05 | <code>done</code> là chuỗi <code>"false"</code> | Báo sai kiểu dữ liệu |
| T06 | <code>next_id</code> không lớn hơn ID tối đa | Báo vi phạm bất biến |
| T07 | Sửa payload nhưng giữ checksum cũ | Báo checksum không khớp |
| T08 | <code>format_version</code> không hỗ trợ | Từ chối hoặc chuyển công cụ migration đã kiểm thử |
| T09 | Primary và backup đều không hợp lệ | Dừng, không tự tạo lại tệp và không xóa bản gốc |
| T10 | Thiếu quyền ghi vào thư mục | Không báo lưu thành công; giữ dữ liệu chưa lưu |
| T11 | Gián đoạn khi đang ghi tệp tạm | Tệp chính cũ vẫn đọc được trong điều kiện giả định |
| T12 | Hai tiến trình cùng đọc và ghi | Kiểm tra xung đột; xác định cần khóa hoặc giao dịch |
| T13 | Backup hợp lệ nhưng cũ hơn bản gần nhất | Thông báo khả năng mất các cập nhật sau thời điểm backup |

### 11.2. Thử thay đổi dữ liệu để phát hiện lỗi

Sau khi lưu một tệp hợp lệ, hãy tạo **bản sao thử nghiệm** rồi lần lượt thay:

- Đổi <code>"done": false</code> thành <code>"done": "false"</code>.
- Đặt hai mục có cùng <code>"id": 2</code>.
- Đổi <code>"next_id"</code> thành 0.
- Xóa dấu ngoặc đóng cuối JSON.
- Thay một tiêu đề mà không cập nhật checksum.

Mỗi thay đổi nên kích hoạt tầng kiểm tra tương ứng. Phân biệt kết quả: **lỗi cú pháp**, **lỗi schema/bất biến** và **lỗi checksum**. Không nên thiết kế test chỉ kiểm tra mọi trường hợp đều ném cùng một lỗi chung.

### 11.3. Giả lập mất điện một cách có trách nhiệm

Có thể kiểm thử gián đoạn tiến trình bằng cách chèn điểm dừng hoặc ném ngoại lệ **trước và sau thao tác ghi tệp tạm, trước replace**. Với mất điện thực sự, nên dùng môi trường thử nghiệm tách biệt và công cụ chuyên dụng; không cần ngắt nguồn máy thật chỉ để kiểm tra bài tập.

Một kiểm thử tốt cần xác nhận cả **hậu điều kiện**: tệp chính đọc được, backup có tồn tại khi kỳ vọng, không có thao tác xóa dữ liệu ngoài phạm vi, và giao diện không hiển thị thông báo “Đã lưu” khi thực tế chưa lưu.

## 12. Chọn giải pháp theo mức độ quan trọng

| Bối cảnh | Giải pháp phù hợp để bắt đầu | Khi nào nên nâng cấp? |
| --- | --- | --- |
| Bài tập Python cá nhân, dữ liệu nhỏ | JSON + validation + atomic replace | Có nhiều người ghi, cần tìm kiếm hoặc dữ liệu trở nên quan trọng |
| Công cụ desktop lưu cài đặt | Tệp cấu hình có phiên bản, ghi an toàn và backup | Cài đặt liên quan nhiều cấu trúc cần giao dịch |
| Ứng dụng học tập nhiều người dùng | DB có giao dịch, ràng buộc, backup và phân quyền | Cần mở rộng quy mô, phân vùng, sao chép hoặc tính sẵn sàng cao |
| Nhật ký sự kiện lớn, ghi nối tiếp | Append-only log có quy tắc khôi phục record lỗi | Cần chỉ mục, truy vấn, dọn/compact dữ liệu |
| Dữ liệu có yêu cầu tuân thủ cao | Quy trình giao dịch, phân quyền, backup có kiểm chứng và diễn tập khôi phục | Tùy RPO/RTO, pháp lý, tính nhất quán và yêu cầu vận hành |

Lựa chọn phụ thuộc vào **quy mô**, **giá trị dữ liệu**, **tần suất ghi**, **số người cùng ghi**, **mức mất mát cho phép**, và **khả năng khôi phục được yêu cầu**. Không có một kỹ thuật nào thích hợp cho mọi ứng dụng.

## 13. Bài tập thực hành

### Bài 1: Tìm lỗi trong mã

Xét đoạn mã:

~~~python
def load_items():
    try:
        with open("items.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []
~~~

**Yêu cầu:** Nêu ít nhất bốn rủi ro của đoạn mã và đề xuất cách sửa theo từng bước. Hãy chú ý sự khác nhau giữa tệp chưa tồn tại, JSON hỏng, dữ liệu sai cấu trúc và thiếu quyền đọc.

**Định hướng:** Cần giới hạn nhánh ngoại lệ; chỉ trả về trạng thái ban đầu khi có bằng chứng là lần khởi tạo mới; kiểm tra schema/bất biến; ưu tiên phục hồi từ bản sao hợp lệ và giữ dữ liệu lỗi để điều tra.

### Bài 2: Tính độ phức tạp validator

Giả sử có \(n\) bài học. Cách A kiểm tra ID trùng bằng hai vòng lặp so từng cặp; cách B duyệt một lần và thêm ID vào tập <code>set</code>.

**Yêu cầu:** Ước lượng thời gian và bộ nhớ hai cách trong trường hợp trung bình, giải thích vì sao với dữ liệu lớn nên ưu tiên cách B.

**Gợi ý:** Cách A thường có thời gian \(O(n^2)\), bộ nhớ phụ \(O(1)\); cách B trung bình \(O(n)\) thời gian và \(O(n)\) bộ nhớ phụ, giả định phép tra cứu tập hợp trung bình hằng số.

### Bài 3: Thiết kế kế hoạch phục hồi

Một ứng dụng có 20.000 bản ghi. Mỗi giờ có hàng trăm cập nhật. Mỗi tối tạo một backup, hệ thống phải hoạt động lại trong hai giờ sau sự cố và người vận hành chỉ chấp nhận mất tối đa 15 phút dữ liệu.

**Yêu cầu:** Xác định RPO/RTO; giải thích vì sao backup hằng ngày chưa đủ đáp ứng RPO 15 phút; đề xuất hướng kết hợp giao dịch, nhật ký hoặc backup/snapshot thường xuyên và diễn tập khôi phục.

### Bài 4: Đường đi của dữ liệu hỏng

Tệp chính có checksum sai, backup có JSON hợp lệ nhưng chứa ID trùng. Hãy mô tả chương trình nên làm gì từ lúc khởi động tới lúc thông báo cho người dùng; chỉ rõ những việc **không được tự ý thực hiện**.

**Gợi ý:** Không bản nào qua xác thực; giữ nguyên tệp, ghi chi tiết lỗi có kiểm soát, dừng ghi và chuyển sang phục hồi từ nguồn khác hoặc công cụ sửa có giám sát.

### Bài 5: Chống mất cập nhật

Hai người cùng mở danh sách bài học khi <code>revision = 7</code>. Người thứ nhất sửa tiêu đề, người thứ hai đổi trạng thái hoàn thành, rồi cả hai cùng lưu.

**Yêu cầu:** Vẽ trình tự gây lỗi lost update và đề xuất quy tắc kiểm tra phiên bản. Cho biết phép kiểm tra phiên bản phải diễn ra **cùng thao tác cập nhật nguyên tử** vì sao.

## 14. Tự đánh giá và tổng kết

Trước khi xem chương trình lưu dữ liệu là hoàn chỉnh, hãy tự trả lời:

1. Tôi có phân biệt được “chưa có dữ liệu” với “dữ liệu bị hỏng” không?
2. Mọi dữ liệu đọc vào đã được kiểm tra cú pháp, kiểu, miền giá trị và bất biến chưa?
3. Thao tác ghi có tránh cắt ngắn tệp chính trước khi có bản mới đầy đủ không?
4. Tôi có bản dự phòng hợp lệ và có thể biết phiên bản nào sẽ được khôi phục không?
5. Khi ghi thất bại, chương trình có giữ thay đổi trong RAM và thông báo chính xác không?
6. Nếu nhiều tiến trình ghi, tôi đã có cách phòng lost update chưa?
7. Đã thử đọc lại dữ liệu vừa lưu và diễn tập khôi phục trên dữ liệu thử nghiệm chưa?

**Kết luận:** Đọc và lưu dữ liệu là một phần của **thiết kế thuật toán và hệ thống**, không chỉ là hai thao tác gọi hàm. Ta cần xác định bất biến, lỗi có thể xảy ra, trạng thái phục hồi, ranh giới tin cậy và cam kết của hệ điều hành/hệ thống tệp. Chương trình đáng tin hơn khi **phát hiện dữ liệu sai, ghi hạn chế rủi ro, bảo tồn bản hợp lệ và thông báo rõ khi không thể bảo đảm an toàn**.

### Tài liệu tham khảo

- [Python – json: JSON encoder and decoder](https://docs.python.org/3/library/json.html): parse/serialize JSON, kiểu dữ liệu và ngoại lệ.
- [Python – os.replace](https://docs.python.org/3/library/os.html#os.replace): thao tác thay thế đường dẫn tệp.
- [Python – tempfile](https://docs.python.org/3/library/tempfile.html): tạo tệp tạm an toàn hơn và quản lý tên tệp tạm.
- [Python – os.fsync](https://docs.python.org/3/library/os.html#os.fsync): yêu cầu đồng bộ bộ đệm tệp.
- [Python – sqlite3](https://docs.python.org/3/library/sqlite3.html): giao tiếp với SQLite và quản lý giao dịch.
- [SQLite – Atomic Commit in SQLite](https://www.sqlite.org/atomiccommit.html): giải thích cách SQLite xử lý tính nguyên tử và sự cố ghi.
