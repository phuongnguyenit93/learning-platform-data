# Hoàn thiện dự án nhỏ với quản lý phiên bản, kiểm thử, tài liệu và đánh giá rủi ro

Viết được chương trình chạy đúng trên máy của mình là một cột mốc. **Hoàn thiện dự án** còn yêu cầu người khác có thể hiểu, chạy, kiểm tra, sửa và tiếp tục phát triển chương trình mà không phải đoán cách nó hoạt động. Một sản phẩm nhỏ nhưng thiếu lịch sử thay đổi, không có kiểm thử, không chỉ rõ dữ liệu được lưu ở đâu và không đánh giá rủi ro có thể trở nên khó sử dụng và khó bảo trì ngay sau khi hoàn thành.

Bài thuộc chương **Thực hành nền tảng** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Chúng ta vận dụng tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và phân tích độ phức tạp; đồng thời liên hệ cách chương trình tương tác với tệp trên hệ điều hành, cách một API hoặc cơ sở dữ liệu có thể mở rộng dự án và trách nhiệm kỹ thuật khi đưa phần mềm cho người khác sử dụng.

Bài thực hành sử dụng một dự án xuyên suốt: **công cụ dòng lệnh quản lý tiến độ học các chủ đề khoa học máy tính**. Mỗi chủ đề có tên và trạng thái hoàn thành. Người dùng có thể thêm chủ đề, đánh dấu đã học, xem danh sách và xem số liệu tổng hợp. Đây là dự án đủ nhỏ để hoàn thành trong một buổi thực hành có hướng dẫn nhưng chứa hầu hết công việc quan trọng của một quy trình phát triển phần mềm thực tế.

Sau bài học, người học có thể:

1. Chuyển yêu cầu thành chức năng, điều kiện chấp nhận và định nghĩa hoàn thành.
2. Thiết kế cấu trúc dữ liệu, hàm xử lý và cơ chế lưu trữ đơn giản có xét đến trường hợp lỗi.
3. Sử dụng Git để lưu lịch sử, tách nhánh, xem thay đổi và tạo mốc phiên bản.
4. Xây dựng kiểm thử đơn vị, kiểm thử thao tác với tệp và kiểm tra kịch bản người dùng.
5. Viết README, tài liệu thiết kế ngắn và lịch sử thay đổi để người khác tiếp quản.
6. Lập danh sách rủi ro, đánh giá mức ưu tiên và gắn biện pháp kiểm soát với bằng chứng kiểm tra.
7. Chuẩn bị phiên bản phát hành nhỏ với phạm vi, giới hạn và cách xác minh rõ ràng.

## 1. Dự án “xong” nghĩa là gì?

Có ba mức thường bị nhầm với nhau:

- **Viết xong mã:** lập trình viên đã triển khai các chức năng dự định.
- **Chạy được một vài lần:** chương trình cho kết quả đúng trên một số dữ liệu thử.
- **Có thể bàn giao:** yêu cầu quan trọng đã được xác nhận, lỗi và rủi ro đã được đánh giá, kiểm thử có thể chạy lại, tài liệu đủ để sử dụng và lịch sử phiên bản có thể truy vết.

Mục tiêu của bài là mức thứ ba, với phạm vi phù hợp một dự án nhỏ. “Có thể bàn giao” không có nghĩa không thể còn lỗi; nó có nghĩa **mức độ hoàn thiện và các giới hạn còn lại được trình bày trung thực**.

### 1.1. Xác định phạm vi trước khi lập trình

Dự án minh họa có bốn lệnh:

| Lệnh | Mục đích | Điều kiện chấp nhận |
| --- | --- | --- |
| add | Thêm tên chủ đề mới | Loại khoảng trắng đầu/cuối; từ chối tên rỗng hoặc trùng; mặc định chưa hoàn thành. |
| done | Đánh dấu chủ đề đã hoàn thành | Chỉ chấp nhận tên đã tồn tại; thao tác lặp vẫn giữ trạng thái hoàn thành. |
| list | Liệt kê chủ đề | Hiển thị tên và trạng thái, thứ tự rõ ràng; danh sách rỗng có thông báo. |
| summary | Tổng hợp tiến độ | Trả đúng số chủ đề hoàn thành và tổng số; xử lý tập rỗng. |

Một số yêu cầu phi chức năng cũng phải được nêu:

- **Không phụ thuộc gói bên ngoài:** sử dụng thư viện chuẩn Python 3.10 trở lên để việc cài đặt đơn giản.
- **Dữ liệu cục bộ:** lưu trong tệp JSON do người dùng chọn qua tham số; không tự ý gửi dữ liệu qua mạng.
- **Không lặng lẽ ghi đè dữ liệu hỏng:** nếu tệp lưu trữ sai cấu trúc, chương trình báo lỗi thay vì tự coi như danh sách mới.
- **Có kiểm thử tự động:** ít nhất bao phủ thao tác thường gặp, đầu vào không hợp lệ và đọc/ghi tệp.
- **Có tài liệu và mốc phiên bản:** người khác biết cách cài, chạy, kiểm thử và nắm thay đổi.
- **Đánh giá rủi ro thực tế:** chỉ rõ dữ liệu có thể mất, giới hạn khi nhiều tiến trình cùng ghi và kế hoạch xử lý.

### 1.2. Chọn việc chưa làm

Để giữ phạm vi rõ ràng, phiên bản đầu tiên **không** hỗ trợ đồng bộ nhiều thiết bị, tài khoản người dùng, chia sẻ tiến độ qua mạng, phân quyền nhiều vai trò hay cộng tác đồng thời. Những nhu cầu này làm phát sinh yêu cầu về mạng, xác thực, cơ sở dữ liệu, xung đột cập nhật và quyền riêng tư.

Việc loại một tính năng khỏi phạm vi là quyết định kỹ thuật hợp lệ nếu được ghi trong tài liệu và không bị trình bày như đã hỗ trợ.

### 1.3. Định nghĩa hoàn thành (Definition of Done)

Một phiên bản chỉ được đánh dấu hoàn thành khi:

1. Bốn lệnh hoạt động theo điều kiện chấp nhận.
2. Kiểm thử tự động chạy được theo hướng dẫn.
3. Người mới có thể tạo môi trường và chạy ví dụ từ README.
4. Dữ liệu đầu vào bất hợp lệ được thông báo rõ, không âm thầm làm mất dữ liệu.
5. Các thay đổi nằm trong lịch sử Git có mô tả; bản phát hành có mốc xác định.
6. Rủi ro chính được đánh giá, gắn cách giảm thiểu và giới hạn được ghi lại.
7. Không đưa dữ liệu cá nhân thực, mật khẩu hoặc tệp dữ liệu của người dùng vào kho mã.

Đây là danh sách kiểm tra có thể kiểm chứng, không phải tuyên bố chung “đã làm kỹ”.

## 2. Chia bài toán thành các thành phần

Tư duy tính toán giúp tách dự án thành các phần có trách nhiệm rõ ràng: **nhận lệnh**, **áp dụng quy tắc**, **đọc/ghi dữ liệu** và **trả kết quả cho người dùng**.

~~~mermaid
flowchart LR
    U["Người dùng nhập lệnh"] --> CLI["Bộ đọc tham số CLI"]
    CLI --> CORE["Hàm nghiệp vụ"]
    CORE --> DATA["Trạng thái trong bộ nhớ: dict"]
    DATA --> STORE["Đọc / ghi JSON"]
    STORE --> FS["Hệ thống tệp"]
    CORE --> RESULT["Thông báo kết quả"]
    RESULT --> U
~~~

Các hàm nghiệp vụ nên nhận dữ liệu và trả kết quả mới, ít phụ thuộc vào thao tác bàn phím, đường dẫn hoặc hệ thống tệp. Cách tách này giúp kiểm thử nhanh mà không cần tạo tệp thật cho mỗi tình huống.

### 2.1. Mô hình dữ liệu và bất biến

Ta biểu diễn tiến độ bằng một ánh xạ **tên chủ đề → đã hoàn thành hay chưa**:

~~~json
{
  "Cấu trúc dữ liệu": false,
  "Đệ quy": true,
  "Mạng máy tính": false
}
~~~

Với Python, cấu trúc này là **dict[str, bool]**. Một số **bất biến (invariants)** cần được giữ:

- Khóa là chuỗi tên chủ đề đã loại khoảng trắng thừa ở đầu/cuối, có ít nhất một ký tự, dài tối đa 80 ký tự.
- Không có hai mục cùng khóa; trong mô hình này tên chủ đề là định danh.
- Giá trị chỉ là **true** hoặc **false**, không dùng số hay chuỗi để biểu diễn trạng thái.
- Tổng số chủ đề hoàn thành luôn nằm từ 0 đến số chủ đề hiện có.
- Lệnh thất bại không được ghi dữ liệu mới xuống đĩa.

Lựa chọn này đủ đơn giản cho ví dụ, nhưng có hạn chế: hai chủ đề có cùng tên không thể tồn tại, đổi tên không được hỗ trợ, và không phân biệt tiến độ của nhiều người dùng. Khi mở rộng, có thể dùng mã chủ đề ổn định, tách tên hiển thị khỏi ID và chuyển sang bảng cơ sở dữ liệu.

### 2.2. Chi phí tính toán sơ bộ

Với n chủ đề, tra cứu theo khóa trong từ điển băm có **thời gian trung bình kỳ vọng O(1)** nếu hàm băm phân bố hợp lý. Thêm hoặc cập nhật vào bản sao từ điển bằng cách giải nén một từ điển mới tốn **O(n)** do sao chép n phần tử; đây là lựa chọn có chủ ý để hàm không sửa trực tiếp dữ liệu đầu vào. Tổng hợp số hoàn thành duyệt qua n giá trị nên là **O(n)**. Liệt kê danh sách theo thứ tự tên sử dụng sắp xếp với chi phí **O(n log n)**.

Đọc/ghi cả tệp JSON cũng có chi phí tỷ lệ với kích thước dữ liệu. Vì vậy thiết kế này phù hợp dữ liệu học tập nhỏ; khi có hàng triệu bản ghi hoặc nhiều người ghi đồng thời, cần cân nhắc cơ sở dữ liệu, cập nhật theo bản ghi và cơ chế giao dịch.

## 3. Tổ chức thư mục để dễ bàn giao

Một cấu trúc tối thiểu của dự án:

~~~text
cs-progress/
├── .gitignore
├── README.md
├── CHANGELOG.md
├── RISK_REGISTER.md
├── progress.py
└── tests/
    └── test_progress.py
~~~

Các tệp trên là **ví dụ cấu trúc của dự án người học tự tạo**. Bài viết này sẽ trình bày nội dung mẫu để có thể triển khai; không yêu cầu cài đặt hệ thống bên ngoài.

Vai trò từng tệp:

| Tệp | Vai trò |
| --- | --- |
| **progress.py** | Chương trình CLI, logic và thao tác lưu trữ cho phiên bản nhỏ. |
| **tests/test_progress.py** | Kiểm thử có thể chạy lặp lại. |
| **README.md** | Hướng dẫn cài đặt, chạy, kiểm thử, dữ liệu và giới hạn. |
| **CHANGELOG.md** | Những thay đổi quan trọng theo phiên bản. |
| **RISK_REGISTER.md** | Bảng rủi ro, mức ưu tiên, biện pháp giảm thiểu, trách nhiệm. |
| **.gitignore** | Danh sách dữ liệu hoặc tệp sinh ra không nên commit. |

Một tệp .gitignore minh họa:

~~~gitignore
__pycache__/
*.py[cod]
.venv/
progress.json
*.tmp
.coverage
.pytest_cache/
~~~

Không đưa **progress.json** vào Git vì đó là dữ liệu cá nhân của người chạy công cụ, có thể chứa tên chủ đề hoặc thói quen học tập. **.gitignore không tự xóa dữ liệu đã được Git theo dõi**; nếu tệp từng được commit, cần xử lý việc ngừng theo dõi và đánh giá rủi ro lịch sử đã chứa dữ liệu.

## 4. Hiện thực hóa dự án nhỏ có thể kiểm thử

Ví dụ sau sử dụng Python 3.10+ và chỉ thư viện chuẩn. Logic nghiệp vụ được thiết kế để trả **bản sao trạng thái mới**, giúp kiểm thử không phụ thuộc thứ tự chạy. Phần ghi tệp dùng tệp tạm cùng thư mục và thay thế tệp đích sau khi ghi thành công nhằm giảm nguy cơ để lại JSON dang dở nếu lỗi xuất hiện trước bước thay thế.

### 4.1. Mã chương trình progress.py

~~~python
import argparse
import json
import os
import tempfile
from pathlib import Path


def normalize_topic(raw: str) -> str:
    """Chuẩn hóa và kiểm tra tên chủ đề."""
    topic = raw.strip()
    if not topic or len(topic) > 80:
        raise ValueError("Tên chủ đề phải có từ 1 đến 80 ký tự.")
    return topic


def add_topic(progress: dict[str, bool], raw: str) -> dict[str, bool]:
    """Trả một bản sao trạng thái có chủ đề mới."""
    topic = normalize_topic(raw)
    if topic in progress:
        raise ValueError(f"Chủ đề đã tồn tại: {topic}")
    return {**progress, topic: False}


def mark_done(progress: dict[str, bool], raw: str) -> dict[str, bool]:
    """Trả một bản sao trạng thái với chủ đề đã hoàn thành."""
    topic = normalize_topic(raw)
    if topic not in progress:
        raise ValueError(f"Không tìm thấy chủ đề: {topic}")
    return {**progress, topic: True}


def summarize(progress: dict[str, bool]) -> tuple[int, int]:
    """Trả (số chủ đề hoàn thành, tổng số chủ đề)."""
    total = len(progress)
    completed = sum(1 for done in progress.values() if done)
    return completed, total


def load_progress(path: Path) -> dict[str, bool]:
    """Đọc tệp JSON; tệp không tồn tại được xem là trạng thái mới."""
    try:
        with path.open("r", encoding="utf-8") as stream:
            data = json.load(stream)
    except FileNotFoundError:
        return {}

    valid = isinstance(data, dict) and all(
        isinstance(key, str)
        and key == key.strip()
        and 1 <= len(key) <= 80
        and isinstance(value, bool)
        for key, value in data.items()
    )
    if not valid:
        raise ValueError("Tệp dữ liệu không đúng cấu trúc.")
    return data


def save_progress(path: Path, progress: dict[str, bool]) -> None:
    """Ghi ra tệp tạm rồi thay thế tệp đích."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=".progress-",
            suffix=".tmp",
            delete=False,
        ) as stream:
            json.dump(
                progress, stream,
                ensure_ascii=False, indent=2, sort_keys=True,
            )
            stream.write("\n")
            temporary_path = Path(stream.name)

        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Theo dõi tiến độ học khoa học máy tính."
    )
    parser.add_argument(
        "--file", type=Path, default=Path("progress.json"),
        help="Đường dẫn tệp JSON (mặc định: progress.json).",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    sub.add_parser("summary")
    sub.add_parser("add").add_argument("topic")
    sub.add_parser("done").add_argument("topic")
    args = parser.parse_args(argv)

    try:
        progress = load_progress(args.file)

        if args.command == "add":
            progress = add_topic(progress, args.topic)
            save_progress(args.file, progress)
            print(f"Đã thêm: {normalize_topic(args.topic)}")

        elif args.command == "done":
            progress = mark_done(progress, args.topic)
            save_progress(args.file, progress)
            print(f"Đã hoàn thành: {normalize_topic(args.topic)}")

        elif args.command == "list":
            if not progress:
                print("Chưa có chủ đề nào.")
            for topic, completed in sorted(progress.items()):
                status = "Xong" if completed else "Chưa xong"
                print(f"[{status}] {topic}")

        elif args.command == "summary":
            completed, total = summarize(progress)
            print(f"Đã hoàn thành {completed}/{total} chủ đề.")

        return 0

    except (ValueError, OSError) as exc:
        parser.exit(2, f"Lỗi: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
~~~

### 4.2. Chạy thử luồng chính

Tại thư mục chứa progress.py:

~~~bash
python progress.py add "Mảng"
python progress.py add "Đệ quy"
python progress.py done "Mảng"
python progress.py list
python progress.py summary
~~~

Kết quả mong đợi ở danh sách:

~~~text
[Xong] Mảng
[Chưa xong] Đệ quy
~~~

Kết quả tổng hợp mong đợi:

~~~text
Đã hoàn thành 1/2 chủ đề.
~~~

Nếu muốn chọn tệp riêng cho buổi thực hành, đặt tham số **--file trước tên lệnh**:

~~~bash
python progress.py --file exercise-progress.json add "Đồ thị"
python progress.py --file exercise-progress.json summary
~~~

Dữ liệu mặc định được đọc từ progress.json trong **thư mục hiện tại**. Nếu tệp chưa tồn tại, chương trình bắt đầu bằng trạng thái rỗng. Tệp được tạo khi thực hiện thao tác thay đổi dữ liệu; hai lệnh list và summary không buộc tạo tệp.

### 4.3. Vì sao thiết kế này tốt hơn một bản thử tùy tiện?

- **Tách logic:** có thể kiểm thử add_topic, mark_done và summarize mà không cần mô phỏng terminal.
- **Kiểm tra dữ liệu:** tên rỗng, tên quá dài, chủ đề trùng hoặc tệp JSON sai cấu trúc không được lặng lẽ chấp nhận.
- **Không sửa trực tiếp trạng thái đầu vào:** hàm trả từ điển mới, làm quan hệ đầu vào–đầu ra dễ lý luận.
- **Thao tác tệp có kiểm soát:** thay thế sau khi tệp tạm được ghi xong giúp giảm nguy cơ JSON chỉ ghi được một nửa do lỗi trước khi thay thế.
- **Trạng thái và cách lưu dễ hiểu:** người học có thể mở JSON để xem cách biểu diễn booleans, khóa và giá trị.

Cần nêu rõ **giới hạn**: os.replace không biến quá trình đọc–sửa–ghi thành giao dịch có khóa. Hai tiến trình cùng đọc một tệp rồi cùng ghi có thể làm mất cập nhật của nhau. Cách ghi này cũng chưa đảm bảo độ bền trước mọi trường hợp mất điện vì chưa đồng bộ dữ liệu xuống thiết bị lưu trữ; quyền truy cập tệp, bản sao lưu và xử lý dữ liệu nhạy cảm chưa được thiết kế cho môi trường nhiều người dùng. Đây là công cụ cục bộ phục vụ học tập.

## 5. Kiểm thử: biến yêu cầu thành bằng chứng

Kiểm thử nên xuất phát từ **điều kiện chấp nhận** đã viết trước, không chỉ nhằm chứng minh những dòng mã hiện tại có thể chạy qua. Ta cần kiểm tra kết quả đúng, trạng thái lỗi, dữ liệu biên và việc thao tác với tệp không bị mất dữ liệu.

### 5.1. Bảng kiểm thử bám theo yêu cầu

| ID | Chức năng | Tình huống | Kết quả mong đợi |
| --- | --- | --- | --- |
| T01 | add | Thêm chủ đề mới | Có khóa mới với trạng thái false. |
| T02 | add | Nhập tên chỉ có khoảng trắng | Báo lỗi, không lưu. |
| T03 | add | Nhập tên trùng | Báo lỗi, không thay đổi dữ liệu cũ. |
| T04 | done | Tên tồn tại | Đổi sang true. |
| T05 | done | Tên không tồn tại | Báo lỗi, không thêm mới. |
| T06 | summary | Danh sách rỗng | Trả 0/0, không chia cho 0. |
| T07 | summary | Hai chủ đề, một hoàn thành | Trả 1/2. |
| T08 | persistence | Lưu rồi đọc tệp có Unicode | Khôi phục đúng nội dung. |
| T09 | persistence | Tệp JSON hợp lệ cú pháp nhưng sai schema | Báo lỗi, không coi là dữ liệu rỗng. |
| T10 | persistence | Tệp không tồn tại | Bắt đầu với trạng thái rỗng. |
| T11 | CLI | add rồi done rồi list | Thấy đúng dữ liệu và thông báo. |
| T12 | CLI | Tham số lệnh không hợp lệ | Kết thúc với mã lỗi và hướng dẫn. |

Bảng này còn là **ma trận truy vết yêu cầu–kiểm thử**: mỗi yêu cầu có một hoặc nhiều cách xác nhận. Trường hợp biên không phải chỉ là dữ liệu “kỳ lạ”; đó thường là nơi lỗi thật xuất hiện.

### 5.2. Kiểm thử tự động bằng unittest

Tạo tệp tests/test_progress.py:

~~~python
import tempfile
import unittest
from pathlib import Path

from progress import (
    add_topic,
    load_progress,
    mark_done,
    save_progress,
    summarize,
)


class ProgressTests(unittest.TestCase):
    def test_add_topic_keeps_original(self):
        original = {"Mảng": False}
        updated = add_topic(original, " Đệ quy ")
        self.assertEqual(
            updated, {"Mảng": False, "Đệ quy": False}
        )
        self.assertEqual(original, {"Mảng": False})

    def test_reject_empty_or_duplicate(self):
        with self.assertRaises(ValueError):
            add_topic({}, "   ")
        with self.assertRaises(ValueError):
            add_topic({"Mảng": False}, "Mảng")

    def test_mark_done_and_missing_topic(self):
        original = {"Mảng": False}
        updated = mark_done(original, "Mảng")
        self.assertEqual(updated, {"Mảng": True})
        self.assertEqual(original, {"Mảng": False})
        with self.assertRaises(ValueError):
            mark_done(original, "Đồ thị")

    def test_summary(self):
        self.assertEqual(summarize({}), (0, 0))
        self.assertEqual(
            summarize({"Mảng": True, "Đệ quy": False}), (1, 2)
        )

    def test_round_trip_with_unicode(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "progress.json"
            self.assertEqual(load_progress(path), {})
            expected = {"Mạng máy tính": True, "Đệ quy": False}
            save_progress(path, expected)
            self.assertEqual(load_progress(path), expected)

    def test_reject_invalid_stored_data(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "progress.json"
            path.write_text(
                '{"Mảng": "yes"}', encoding="utf-8"
            )
            with self.assertRaises(ValueError):
                load_progress(path)

    def test_reject_broken_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "progress.json"
            path.write_text('{"Mảng":', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_progress(path)


if __name__ == "__main__":
    unittest.main()
~~~

Chạy trong thư mục gốc dự án:

~~~bash
python -m unittest discover -s tests -v
~~~

Các kiểm thử trên là **mã minh họa cần được chạy và xác nhận trong dự án người học**, không phải lời khẳng định rằng chúng đã được thực thi trong môi trường của bài viết.

Kiểm thử test_round_trip_with_unicode sử dụng thư mục tạm để không ảnh hưởng dữ liệu thật. Các kiểm thử lỗi giúp chứng minh công cụ **không âm thầm biến dữ liệu hỏng thành dữ liệu rỗng**, điều có thể dẫn đến ghi đè và mất tiến độ.

### 5.3. Kiểm thử thủ công và kiểm thử tích hợp

Hàm nghiệp vụ đúng chưa đảm bảo kết nối giữa bộ đọc tham số, đường dẫn và thao tác tệp hoạt động như mong muốn. Kiểm thử thủ công một luồng hoàn chỉnh:

1. Chọn một đường dẫn thử nghiệm mới, chưa có tệp dữ liệu.
2. Chạy list và kiểm tra thông báo danh sách rỗng.
3. Thêm hai chủ đề có dấu tiếng Việt; chạy summary.
4. Đánh dấu một chủ đề hoàn thành; khởi động lại chương trình và chạy list.
5. Thử thêm tên trùng và kiểm tra tệp không bị thay đổi.
6. Tạo một tệp JSON sai cấu trúc ở vị trí thử nghiệm; chạy lệnh và xác nhận chương trình báo lỗi.
7. Kiểm tra mã thoát: thành công là 0, lỗi đã xử lý là khác 0.

Không thực hành các trường hợp ghi sai dữ liệu trên tệp tiến độ thật của người học. Dùng tệp hoặc thư mục thử nghiệm riêng.

### 5.4. Coverage và giới hạn

**Code coverage** cho biết phần mã nào đã được thực thi trong tập kiểm thử, nhưng **coverage cao không tự chứng minh kiểm thử tốt**. Ví dụ, một kiểm thử gọi add_topic với tên hợp lệ có thể đi qua phần lớn dòng mã mà không phát hiện lỗi trùng tên. Nên ưu tiên kiểm thử các **bất biến, điều kiện biên, nhánh lỗi và hành vi quan sát được**.

Nếu dự án dùng công cụ đo coverage hoặc CI trong tương lai, hãy ghi phiên bản và lệnh chạy. Không cần thêm công cụ vào dự án nhỏ chỉ để tạo một con số phần trăm cho đẹp.

## 6. Quản lý phiên bản bằng Git

Git ghi nhận lịch sử thay đổi của **mã và tài liệu**, hỗ trợ so sánh, xem lại, cộng tác và quay về một phiên bản đã biết. Git không thay thế cơ chế sao lưu dữ liệu người dùng hoặc xác minh chương trình chạy đúng.

### 6.1. Quy trình làm việc từ đầu đến phiên bản đầu tiên

Một quy trình minh họa khi tự tạo dự án:

~~~bash
git init
git add README.md .gitignore
git commit -m "docs: define project scope and usage"
git branch -M main

git switch -c feature/progress-cli
git add progress.py tests/test_progress.py
git commit -m "feat: add progress tracking CLI and tests"

git diff --check
python -m unittest discover -s tests -v
git status
~~~

Các lệnh giả định người học đã chuẩn bị những tệp tương ứng và cấu hình tên/email Git. **Nên chạy kiểm thử và xem thay đổi trước khi commit**; những lệnh kiểm tra trên cũng có thể dùng để xác nhận lại sau commit. Lệnh git diff --check kiểm tra phần chưa commit; để kiểm tra giữa các commit hoặc nhánh cần chọn đúng phạm vi diff.

Khi bổ sung tài liệu và rà soát:

~~~bash
git add README.md CHANGELOG.md RISK_REGISTER.md
git commit -m "docs: add release notes and risk assessment"
git log --oneline --decorate -5
git diff main...feature/progress-cli
~~~

Nếu đã kiểm tra và chấp nhận toàn bộ thay đổi, có thể hợp nhất nhánh trong kho học tập của mình:

~~~bash
git switch main
git merge --ff-only feature/progress-cli
git tag -a v0.1.0 -m "First usable local CLI release"
git status
~~~

Lựa chọn --ff-only chỉ hợp nhất khi có thể tiến tới trực tiếp không cần tạo merge commit; nếu lịch sử đã phân nhánh, lệnh sẽ từ chối và cần chủ dự án xem lại phương án hợp nhất. Không nên xóa lịch sử hoặc ép cập nhật nhánh chia sẻ mà chưa đánh giá ảnh hưởng.

### 6.2. Commit và tag có giá trị gì?

Một commit nên biểu diễn **một nhóm thay đổi có ý nghĩa** với thông điệp ngắn giúp người khác hiểu mục đích. Ví dụ:

- **feat: reject duplicate topics**
- **test: cover malformed progress file**
- **docs: clarify single-process limitation**
- **fix: preserve original data after invalid command**

Không nhất thiết mỗi dòng mã là một commit; cũng không nên gom mọi sửa đổi không liên quan vào một commit khó xem lại. Trước khi commit, đọc git diff, xác nhận chỉ thêm tệp liên quan và kiểm tra không có bí mật, dữ liệu thật hoặc tệp sinh tự động.

Một nhãn phiên bản như **v0.1.0** phải trỏ đến **trạng thái mã cụ thể**. Tag giúp người kiểm thử và người dùng nói chính xác họ đang đánh giá bản nào.

Git chỉ cho phép tìm lại **mã**, còn khả năng khôi phục ứng dụng phụ thuộc vào định dạng dữ liệu, cấu hình, thư viện và cách chuyển đổi dữ liệu. Nếu bản mới thay đổi schema JSON, quay lại mã cũ có thể không đọc được dữ liệu mới. Khi mở rộng dự án, cần chính sách migration và phương án rollback phù hợp.


## 7. Tài liệu là một phần của sản phẩm

README không cần dài, nhưng người chưa biết dự án phải tìm được câu trả lời: *Dự án làm gì? Cần gì để chạy? Cài và sử dụng thế nào? Kiểm thử thế nào? Dữ liệu nằm ở đâu? Giới hạn và rủi ro chính là gì?*

### 7.1. Mẫu README.md

~~~markdown
# CS Progress CLI

Công cụ dòng lệnh đơn giản để theo dõi các chủ đề khoa học máy tính
đã học. Dữ liệu lưu cục bộ trong JSON; không sử dụng dịch vụ mạng.

## Yêu cầu
- Python 3.10 hoặc mới hơn.
- Không cần thư viện ngoài.

## Chạy
python progress.py add "Mảng"
python progress.py done "Mảng"
python progress.py list
python progress.py summary

Có thể chọn tệp khác:
python progress.py --file demo.json add "Đệ quy"

## Kiểm thử
python -m unittest discover -s tests -v

## Dữ liệu
Mặc định lưu tại ./progress.json, tính từ thư mục chạy lệnh.
Người dùng tự bảo vệ và sao lưu tệp khi cần.

## Giới hạn
- Chỉ dành cho một tiến trình ghi tại một thời điểm.
- Không có tài khoản, đồng bộ mạng hoặc phân quyền nhiều người.
- Thay tệp bằng os.replace giảm nguy cơ ghi dang dở nhưng
  không đảm bảo chống mọi sự cố mất điện.
~~~

README nên khớp **chính xác** tên lệnh, tham số và hành vi thực tế của mã. Khi đổi cách chạy hoặc đổi vị trí lưu dữ liệu, phải cập nhật tài liệu trong cùng thay đổi. Một README đẹp nhưng chứa lệnh lỗi thời làm giảm khả năng bàn giao.

### 7.2. Lịch sử thay đổi CHANGELOG.md

~~~markdown
# Changelog

## [0.1.0] - YYYY-MM-DD
### Added
- Thêm chủ đề, đánh dấu hoàn thành, liệt kê, tổng hợp.
- Lưu và đọc tệp JSON UTF-8.
- Kiểm thử nghiệp vụ và kiểm thử đọc/ghi tệp.

### Known limitations
- Chưa hỗ trợ nhiều tiến trình ghi đồng thời.
- Chưa hỗ trợ đồng bộ hoặc khôi phục bản sao lưu tự động.
~~~

Ngày trong mẫu cần thay bằng ngày phát hành **thực tế**, không đặt ngày giả định làm bằng chứng đã phát hành. Mục “Known limitations” rất quan trọng: giới hạn đã biết là thông tin để người dùng quyết định có sử dụng hay không.

### 7.3. Nhật ký quyết định thiết kế ngắn

Với dự án nhỏ, một mục trong README có thể đủ để ghi **vì sao chọn JSON thay vì cơ sở dữ liệu**:

> *Quyết định:* phiên bản 0.1 dùng JSON vì dữ liệu nhỏ, một người dùng và dễ xem trực tiếp. *Đánh đổi:* toàn bộ tệp được đọc/ghi mỗi lần cập nhật; cập nhật đồng thời có thể mất dữ liệu. *Điều kiện xem xét lại:* khi cần nhiều tiến trình, đồng bộ mạng hoặc truy vấn theo nhiều tiêu chí.

Một quyết định rõ ràng giúp người bảo trì hiểu **giả định** của thiết kế, thay vì xóa những “điểm bất thường” có chủ ý rồi vô tình tạo lỗi mới.

### 7.4. Tài liệu hướng dẫn khác với tài liệu kỹ thuật

**Tài liệu sử dụng** giải thích cho người dùng phải làm gì, ví dụ các lệnh CLI, vị trí dữ liệu và cách nhận trợ giúp. **Tài liệu kỹ thuật** giải thích cấu trúc hệ thống, bất biến, giới hạn, định dạng dữ liệu, phương án xử lý lỗi và lý do lựa chọn giải pháp.

Ở dự án nhỏ, cả hai có thể cùng nằm trong README, nhưng cần tách phần dễ tìm. Khi dự án lớn lên, có thể chuyển thiết kế và hướng dẫn đóng góp sang tài liệu riêng. Mục đích là hỗ trợ bảo trì; số lượng tệp tài liệu không phải thước đo chất lượng.

## 8. Đánh giá rủi ro trước khi bàn giao

Rủi ro là khả năng xảy ra sự kiện làm ảnh hưởng mục tiêu: dữ liệu mất, chương trình sai, người dùng hiểu nhầm, thông tin bị lộ hoặc không thể bảo trì. Với dự án nhỏ, không cần mô hình quản trị phức tạp nhưng cần **phương pháp nhất quán** và hành động cụ thể.

### 8.1. Xác định phạm vi rủi ro

Tài sản và kết quả cần bảo vệ ở dự án này gồm:

- Dữ liệu tiến độ đúng và còn truy cập được.
- Hành vi của bốn lệnh phù hợp yêu cầu.
- Khả năng tái tạo môi trường và chạy lại kiểm thử.
- Tính riêng tư của thông tin học tập cục bộ.
- Lịch sử thay đổi giúp phát hiện và sửa lỗi.

Một khung đánh giá đơn giản có thể dùng:

- **Khả năng xảy ra (L):** 1 = hiếm trong cách dùng dự kiến; 2 = có thể; 3 = dễ xảy ra.
- **Mức ảnh hưởng (I):** 1 = nhỏ, phục hồi đơn giản; 2 = gián đoạn hoặc mất công khôi phục; 3 = mất dữ liệu quan trọng hoặc tác động đáng kể.
- **Ưu tiên sơ bộ:** \(R=L\times I\), từ 1 đến 9.

Thang này là **công cụ xếp thứ tự thảo luận**, không phải xác suất thực hoặc dự đoán định lượng. Đánh giá phải dựa trên bối cảnh sử dụng và được cập nhật khi xuất hiện bằng chứng mới. Một rủi ro ảnh hưởng nghiêm trọng vẫn cần xem xét dù khả năng xảy ra bị đánh giá thấp.

### 8.2. Bảng rủi ro cho phiên bản đầu tiên

| ID | Sự kiện rủi ro và nguyên nhân | L | I | R | Biện pháp và bằng chứng cần có |
| --- | --- | ---: | ---: | ---: | --- |
| R01 | Dữ liệu JSON hỏng do ghi dang dở hoặc sửa tay sai. | 2 | 3 | 6 | Ghi tệp tạm và thay thế; từ chối schema sai; test đọc/ghi và dữ liệu hỏng. |
| R02 | Hai tiến trình ghi đồng thời làm mất cập nhật. | 2 | 3 | 6 | Ghi rõ giới hạn một tiến trình; khi mở rộng dùng khóa/giao dịch; kiểm thử concurrency trước khi hỗ trợ. |
| R03 | Người dùng nhập tên rỗng, trùng hoặc sai định dạng. | 3 | 1 | 3 | Kiểm tra bất biến; test tên rỗng, trùng, dài và giá trị không hợp lệ. |
| R04 | Người dùng vô tình commit dữ liệu tiến độ hoặc bí mật. | 2 | 2 | 4 | .gitignore, review danh sách tệp trước commit, hướng dẫn dữ liệu thử. |
| R05 | README sai tham số hoặc dùng lệnh cũ. | 2 | 2 | 4 | Kiểm tra hướng dẫn từ thư mục sạch với Python tương thích. |
| R06 | Chương trình vượt test đơn vị nhưng CLI không chạy đúng. | 2 | 2 | 4 | Chạy thử luồng đầy đủ, kiểm tra mã thoát và dữ liệu sau khởi động lại. |
| R07 | Mất tệp do xóa nhầm, lỗi ổ đĩa hoặc không có bản sao lưu. | 2 | 3 | 6 | Nêu đường dẫn dữ liệu, hướng dẫn sao lưu, xem xét cơ chế backup nếu dùng thật. |
| R08 | Phiên bản mới đổi định dạng dữ liệu khiến bản cũ không đọc được. | 2 | 2 | 4 | Ghi version schema khi mở rộng, thử migration/rollback với dữ liệu sao chép. |
| R09 | Quyền đọc/ghi tệp quá rộng ở máy dùng chung. | 2 | 2 | 4 | Xác định môi trường dùng cá nhân; đánh giá quyền tệp trước khi lưu dữ liệu nhạy cảm. |

Các con số L/I trong bảng là **minh họa** cho dự án thực hành, không phải kết quả đo rủi ro. Khi triển khai trên hệ thống thực, phải đánh giá lại với người phụ trách, dữ liệu và môi trường cụ thể.

### 8.3. Từ rủi ro tới hành động có thể kiểm chứng

Một bảng rủi ro hữu ích phải có thêm **người sở hữu**, **trạng thái** và **tiêu chí hoàn tất** cho các rủi ro ưu tiên. Ví dụ:

| Rủi ro | Người phụ trách | Hành động phiên bản 0.1 | Bằng chứng chấp nhận | Rủi ro còn lại |
| --- | --- | --- | --- | --- |
| R01 | Người viết chức năng lưu | Kiểm tra JSON, ghi tệp tạm. | T08–T10 và kiểm tra lỗi ghi khi có thể. | Mất điện hoặc lỗi thiết bị vẫn có thể làm mất dữ liệu. |
| R02 | Người duyệt thiết kế | Ghi rõ giới hạn một tiến trình. | README nêu giới hạn; không quảng bá cộng tác đồng thời. | Chưa có khóa hoặc giao dịch. |
| R04 | Người quản lý kho mã | Review tệp được stage và .gitignore. | Danh sách tệp commit không chứa dữ liệu thật. | Bí mật từng commit trước đó cần xử lý riêng. |
| R05 | Người kiểm thử | Chạy theo README từ đầu. | Các lệnh README khớp và sinh kết quả mong đợi. | Khác biệt giữa các môi trường cần theo dõi. |

Rủi ro **không nhất thiết được loại bỏ hết** để phát hành bản đầu tiên, nhưng phải được nêu rõ, không tuyên bố đã xử lý khi chưa có bằng chứng. Khi còn rủi ro lớn không phù hợp mục đích sử dụng, cần hạn chế phạm vi hoặc hoãn phát hành.

### 8.4. Phân biệt rủi ro phát triển, rủi ro vận hành và tác động người dùng

- **Rủi ro phát triển:** thay đổi làm hỏng hàm cũ, sai định dạng, phụ thuộc phiên bản Python khác dự kiến.
- **Rủi ro vận hành:** thiếu quyền ghi, hết dung lượng, hai tiến trình cùng sửa dữ liệu, tệp bị mất hoặc hỏng.
- **Rủi ro đối với người dùng:** mất tiến độ, tưởng dữ liệu được sao lưu, tiết lộ nội dung học tập cho người khác trên máy dùng chung.

Ba nhóm có thể liên quan đến nhau. Ví dụ, thiếu tài liệu về vị trí lưu dữ liệu là lỗi chất lượng tài liệu nhưng có thể làm người dùng mất dữ liệu khi chuyển máy.

## 9. Kết nối với các kiến thức nền tảng khoa học máy tính

Dù chương trình chỉ vài trăm dòng, dự án giúp quan sát nhiều lớp kiến thức quan trọng.

| Kiến thức nền tảng | Xuất hiện ở đâu | Câu hỏi mở rộng |
| --- | --- | --- |
| **Tư duy tính toán** | Phân rã thành CLI, hàm nghiệp vụ và lưu trữ. | Có thể thay cách lưu mà giữ logic không? |
| **Biểu diễn thông tin** | JSON biểu diễn chuỗi và boolean; UTF-8 giữ tiếng Việt. | Cần schema và mã hóa dữ liệu nào khi trao đổi qua mạng? |
| **Logic và bất biến** | Tên không rỗng, chủ đề không trùng, trạng thái boolean. | Làm sao chứng minh các hàm luôn giữ bất biến? |
| **Thuật toán và cấu trúc dữ liệu** | Từ điển để tra cứu, danh sách sắp xếp để hiển thị. | Chi phí cập nhật/sắp xếp khi n lớn là gì? |
| **Độ phức tạp** | Sao chép dict O(n), duyệt tổng hợp O(n), sắp xếp O(n log n). | Khi nào đọc/ghi toàn bộ tệp không còn phù hợp? |
| **Hệ điều hành** | Đường dẫn, quyền tệp, tệp tạm, thay thế tệp, lỗi I/O. | Điều gì xảy ra khi không có quyền hoặc ổ đĩa hết chỗ? |
| **Cơ sở dữ liệu** | JSON là lưu trữ đơn giản, chưa có giao dịch và khóa. | Chuyển sang SQLite giúp giải quyết nhu cầu nào? |
| **Mạng** | Chưa có đồng bộ; không có xung đột từ yêu cầu mạng. | Nếu có API, làm sao xác thực, xử lý retry và cập nhật đồng thời? |
| **Kiểm thử và trách nhiệm nghề nghiệp** | Bằng chứng hành vi, tài liệu giới hạn và rủi ro còn lại. | Có thể nói gì về tính đúng mà không vượt bằng chứng? |

### 9.1. Nếu mở rộng sang cơ sở dữ liệu

Với SQLite, có thể mô hình hóa mỗi chủ đề là một hàng với khóa duy nhất, trạng thái và ràng buộc dữ liệu. Giao dịch có thể giải quyết một số vấn đề nhất quán mà tệp JSON không giải quyết được trong mẫu hiện tại. Tuy nhiên, phải học cách quản lý kết nối, giao dịch, lỗi khóa, migration và sao lưu phù hợp; không nên khẳng định chỉ chuyển sang SQLite là có an toàn tuyệt đối.

### 9.2. Nếu mở rộng qua mạng

Khi thêm dịch vụ API, phát sinh nhu cầu xác thực người dùng, phân quyền, bảo vệ kết nối, giới hạn request, xử lý retry, trạng thái đồng thời và dữ liệu nhạy cảm trong log. Ví dụ, một request done được gửi lại sau timeout có thể cần xử lý **idempotent**: lặp thao tác đánh dấu hoàn thành không gây trạng thái sai. Ngược lại, lệnh thêm chủ đề có thể gây lỗi trùng và cần thiết kế rõ xử lý retry.

Dự án hiện tại thể hiện nguyên lý “xây đúng phần cần thiết, nêu rõ giới hạn và có lộ trình mở rộng”.

## 10. Chuẩn bị phát hành và bàn giao

Một bản phát hành nhỏ nên có **đầu ra xác định**, **bằng chứng kiểm tra** và **người nhận biết cách sử dụng**. Quy trình có thể được trình bày như sau:

~~~mermaid
flowchart TD
    A["Yêu cầu và tiêu chí chấp nhận"] --> B["Thiết kế và hiện thực"]
    B --> C["Kiểm thử đơn vị"]
    C --> D["Kiểm thử tích hợp và theo README"]
    D --> E{"Có lỗi chặn phát hành?"}
    E -- "Có" --> B
    E -- "Không" --> F["Review thay đổi và rủi ro"]
    F --> G{"Giới hạn và rủi ro được chấp nhận?"}
    G -- "Chưa" --> B
    G -- "Có" --> H["Gắn tag phiên bản"]
    H --> I["Bàn giao README, changelog và giới hạn"]
~~~

Đây là thứ tự công việc, không thay thế quy trình phê duyệt của tổ chức. Với bài thực hành cá nhân, người học có thể tự review theo checklist; với dự án nhóm, cần xác định ai kiểm tra và ai chấp nhận rủi ro còn lại.

### 10.1. Checklist phát hành phiên bản 0.1

- [ ] Bốn lệnh theo yêu cầu hoạt động; thao tác lỗi có thông báo và mã thoát phù hợp.
- [ ] Có kiểm thử cho logic, dữ liệu biên, tệp đúng/sai và luồng CLI.
- [ ] Đã chạy lại kiểm thử theo hướng dẫn từ trạng thái làm việc sạch.
- [ ] Đã thử README từng lệnh, bao gồm tên tiếng Việt và tham số --file.
- [ ] Các giới hạn một tiến trình, dữ liệu cục bộ và việc chưa tự sao lưu đã được ghi rõ.
- [ ] Tệp dữ liệu người dùng, mật khẩu, token và kết quả sinh tạm không có trong commit.
- [ ] Các rủi ro ưu tiên được rà soát, có biện pháp hoặc giới hạn sử dụng rõ.
- [ ] Lịch sử Git và tag chỉ tới đúng mã nguồn dự định bàn giao.
- [ ] Có cách phát hiện phiên bản chương trình và nhận báo lỗi khi người dùng gặp sự cố.
- [ ] Nếu có thay đổi định dạng lưu trữ, đã kiểm tra cách đọc dữ liệu cũ và rollback.

### 10.2. Mẫu báo cáo bàn giao ngắn

~~~text
Dự án: CS Progress CLI
Phiên bản dự kiến: v0.1.0
Phạm vi: thêm / đánh dấu hoàn thành / liệt kê / tổng hợp chủ đề
Môi trường: Python 3.10+; lưu JSON cục bộ
Kiểm thử: thực thi theo "python -m unittest discover -s tests -v"
Bằng chứng cần đính kèm: output kiểm thử, review thay đổi Git
Giới hạn: chưa hỗ trợ ghi đồng thời, backup tự động, đồng bộ mạng
Rủi ro còn lại: mất dữ liệu do hỏng ổ đĩa hoặc cập nhật đồng thời
Tài liệu bàn giao: README, CHANGELOG, RISK_REGISTER
Điều kiện phát hành: tất cả mục chặn phát hành được xác minh
~~~

Mẫu trên **không phải báo cáo đã chạy thành công**. Sau khi người học thực hiện, cần điền ngày chạy, phiên bản môi trường, số kiểm thử qua/trượt thực tế và người chịu trách nhiệm. Không ghi “PASS” khi chỉ mới viết testcase mà chưa chạy.

## 11. Tình huống: sửa lỗi trong khi giữ lịch sử rõ ràng

Giả sử sau bản đầu tiên, người dùng phát hiện nhập tên có khoảng trắng đầu/cuối rồi nhập cùng tên đã bỏ khoảng trắng có thể tạo hai chủ đề riêng biệt trong một phiên bản cũ. Đây là lỗi liên quan **chuẩn hóa đầu vào** và tính nhất quán dữ liệu.

Quy trình sửa có trách nhiệm:

1. **Tái hiện lỗi** bằng dữ liệu thử và ghi đầu vào, đầu ra thực tế.
2. **Viết test thất bại** mô tả hành vi mong muốn: sau khi chuẩn hóa, tên trùng phải bị từ chối.
3. **Tìm nguyên nhân:** các luồng thêm chủ đề có áp dụng cùng quy tắc chuẩn hóa trước khi kiểm tra trùng không?
4. **Sửa ở hàm chung** xử lý tên, tránh đặt các bước chuẩn hóa khác nhau ở nhiều điểm.
5. **Chạy kiểm thử cũ và mới**, kiểm tra dữ liệu đã lưu không bị ghi đè ngoài dự kiến.
6. **Review diff**, ghi commit giải thích ý nghĩa thay đổi, cập nhật changelog nếu phát hành bản sửa.
7. **Kiểm tra dữ liệu cũ:** nếu tệp từng chứa hai khóa chỉ khác khoảng trắng, cần chính sách hợp nhất hoặc thông báo rõ thay vì xóa một khóa ngầm định.

Trong mã minh họa ở mục 4, hàm normalize_topic đã được dùng tại nơi thêm và hoàn thành. Kịch bản này mô tả **lỗi có thể có trong phiên bản trước hoặc trong một cách hiện thực chưa chuẩn hóa nhất quán**, không phải tuyên bố mã hiện tại chắc chắn mắc lỗi.

Bài học quan trọng: một lỗi nhỏ có thể liên quan đến **quy ước biểu diễn dữ liệu**, **điều kiện kiểm thử** và **khả năng tương thích với dữ liệu cũ**, không chỉ sửa một dòng điều kiện.

## 12. Đánh giá kết quả một cách trung thực

Sau khi hoàn tất bài, không nên đánh giá chất lượng chỉ bằng “có bao nhiêu dòng mã” hoặc “có bao nhiêu test”. Hãy đối chiếu **yêu cầu – bằng chứng – giới hạn**.

| Khía cạnh | Bằng chứng phù hợp | Giới hạn phải nói rõ |
| --- | --- | --- |
| Chức năng | Kịch bản add/done/list/summary, test đầu vào sai. | Chưa có các tính năng ngoài phạm vi. |
| Tính đúng | Kết quả kiểm thử đơn vị và dữ liệu biên. | Kiểm thử chỉ bao phủ tập trường hợp đã chọn. |
| Tính bền vững dữ liệu | Test đọc/ghi, kiểm tra tệp JSON sai, sử dụng tệp tạm. | Chưa xử lý tốt nhiều tiến trình, mất điện và lỗi thiết bị. |
| Tính dễ dùng | Người khác chạy lại các ví dụ trong README. | Chưa đo trải nghiệm với nhiều người dùng thực. |
| Khả năng bảo trì | Hàm có trách nhiệm rõ, diff Git, changelog, quyết định thiết kế. | Chưa có đánh giá bảo trì dài hạn. |
| Quản trị rủi ro | Bảng rủi ro có ưu tiên và hành động. | Điểm rủi ro là ước lượng định tính; cần cập nhật khi thay đổi bối cảnh. |

Ví dụ về cách viết kết luận phù hợp sau khi **thực sự kiểm tra**:

> “Bốn chức năng CLI đã được kiểm tra với dữ liệu thường gặp và một số trường hợp biên; kết quả được ghi trong báo cáo kiểm thử. Dự án phù hợp sử dụng cục bộ với một tiến trình ghi và dữ liệu nhỏ. Chưa có bằng chứng về khả năng chịu tải, xử lý cập nhật đồng thời hoặc phục hồi sau mất điện; các khả năng này nằm ngoài phạm vi phiên bản đầu.”

Câu trên chỉ nên dùng khi người học **đã có bằng chứng**. Nếu chưa chạy kiểm thử, phải ghi “đã xây dựng kịch bản, đang chờ thực thi” thay vì “đã kiểm tra”.

## 13. Bài tập củng cố và gợi ý đáp án

**Bài 1.** Hãy bổ sung lệnh remove xóa một chủ đề. Những việc gì cần làm ngoài việc viết hàm xóa?

**Gợi ý:** Cập nhật điều kiện chấp nhận (xóa tên có/không có, xác nhận hay không), kiểm thử chức năng và lưu tệp, help CLI, README, rủi ro xóa nhầm và changelog. Quyết định rõ có hỗ trợ hoàn tác hoặc bản sao lưu hay không.

**Bài 2.** Hai tiến trình cùng chạy: A đọc danh sách có “Mảng”, B cũng đọc danh sách đó. A thêm “Đệ quy” rồi lưu; B thêm “Đồ thị” vào bản cũ rồi lưu. Điều gì có thể xảy ra?

**Đáp án:** Lần ghi sau có thể thay thế dữ liệu của lần ghi trước, khiến mất một thay đổi dù tệp JSON cuối cùng vẫn hợp lệ. Đây là **lost update** do chuỗi đọc–sửa–ghi thiếu đồng bộ. Thay tệp tạm không tự giải quyết tranh chấp đồng thời; cần khóa, phiên bản lạc quan, cơ sở dữ liệu có giao dịch hoặc giới hạn một tiến trình.

**Bài 3.** Vì sao không nên chỉ dùng một test duy nhất: thêm chủ đề rồi xem nó có xuất hiện hay không?

**Đáp án:** Không bao phủ tên rỗng, trùng, dữ liệu hỏng, khởi động lại, trạng thái hoàn thành, tổng hợp rỗng và lỗi I/O. Một test “luồng vui vẻ” chưa chứng minh các bất biến và cách xử lý lỗi.

**Bài 4.** Nếu tất cả test đều qua nhưng README hướng dẫn tham số sai so với giao diện CLI hiện tại, có thể bàn giao chưa?

**Đáp án:** Chưa đạt định nghĩa hoàn thành đã đặt ra. Người mới không chạy được theo hướng dẫn, cần cập nhật README và kiểm tra lại các lệnh thực tế.

**Bài 5.** Người dùng yêu cầu đồng bộ tiến độ giữa hai thiết bị. Có nên chỉ thêm một hàm gửi tệp qua HTTP rồi gọi dự án hoàn thiện không?

**Đáp án:** Không. Cần thiết kế định danh người dùng, xác thực, kết nối bảo mật, đồng bộ phiên bản, xung đột cập nhật, lưu trữ phía máy chủ, quyền riêng tư, retry, dữ liệu thiếu và kiểm thử tích hợp. Đây là thay đổi phạm vi với rủi ro mới.

**Bài 6.** Tạo tag v0.1.0 tự chứng minh phiên bản đã vượt mọi kiểm thử không?

**Đáp án:** Không. Tag chỉ đánh dấu một trạng thái lịch sử. Bằng chứng kiểm thử cần được chạy, lưu hoặc báo cáo riêng; việc tạo tag nên diễn ra sau các kiểm tra và quyết định chấp nhận phù hợp.

**Bài 7.** Vì sao nên tách add_topic khỏi thao tác đọc/ghi tệp?

**Đáp án:** Hàm nghiệp vụ trở nên dễ hiểu và kiểm thử với dữ liệu trong bộ nhớ; có thể đổi từ JSON sang cơ sở dữ liệu mà không cần đổi toàn bộ logic, miễn hợp đồng dữ liệu được giữ phù hợp.

**Bài 8.** Nếu đánh giá rủi ro R02 là mức 6 và đã ghi “chỉ một tiến trình”, liệu rủi ro còn lại bằng 0?

**Đáp án:** Không. Viết giới hạn trong README giúp người dùng biết cách dùng dự kiến nhưng không kỹ thuật ngăn họ chạy đồng thời. Cần kiểm soát kỹ thuật nếu triển khai nơi người dùng có thể truy cập cùng lúc.

## 14. Bài thực hành cuối: tự hoàn thiện và đánh giá chéo

Người học có thể thực hiện bài theo ba vòng nhỏ.

**Vòng 1 – Có chức năng:** chuẩn bị progress.py, chạy thử bốn lệnh, xác nhận cấu trúc JSON và điều kiện biên.

**Vòng 2 – Có bằng chứng:** viết tests/test_progress.py, chạy kiểm thử, sửa lỗi phát hiện, ghi các bước chạy trong README và commit phần mã với mô tả rõ ràng.

**Vòng 3 – Có thể bàn giao:** viết changelog, lập bảng rủi ro, thực hiện checklist phát hành, gắn phiên bản và nhờ một người khác đọc README để chạy lại mà không cần giải thích miệng.

Khi đánh giá chéo, người xem xét nên hỏi: “Tôi có biết phải chạy lệnh nào không?”, “Dữ liệu được lưu và bảo vệ ra sao?”, “Nếu nhập sai hoặc tệp hỏng, chương trình xử lý thế nào?”, “Test nào chứng minh yêu cầu chính?”, “Giới hạn nào còn tồn tại?” và “Tôi biết chính xác phiên bản đang kiểm tra là bản nào không?”.

### Rubric tham khảo

| Tiêu chí | Trọng số | Minh chứng cần xem |
| --- | ---: | --- |
| Đáp ứng yêu cầu và xử lý lỗi | 30% | Chạy bốn lệnh, kiểm tra bất biến và đầu vào biên. |
| Kiểm thử có ý nghĩa | 25% | Test tự động cho logic, persistence và kịch bản CLI; kết quả chạy. |
| Quản lý phiên bản | 15% | Commit rõ, diff sạch, tag khớp bản bàn giao. |
| Tài liệu sử dụng và thiết kế | 15% | README chạy được, giới hạn rõ, changelog có nội dung. |
| Đánh giá rủi ro | 15% | Bảng rủi ro cụ thể, ưu tiên, bằng chứng và rủi ro còn lại. |

Rubric là gợi ý chấm bài thực hành, có thể điều chỉnh theo mục tiêu lớp học. Không nên chấm chỉ dựa trên số commit hoặc số test mà bỏ qua tính đúng và khả năng giải thích.

## 15. Checklist cá nhân trước khi nộp dự án

- [ ] Tôi giải thích được mục đích, dữ liệu đầu vào, đầu ra và giới hạn của dự án.
- [ ] Tôi chỉ ra được cấu trúc dữ liệu chính, bất biến và chi phí thuật toán cơ bản.
- [ ] Tôi có thể chạy các thao tác thường gặp và trường hợp lỗi mà không làm hỏng dữ liệu thật.
- [ ] Tôi đã chạy lại kiểm thử, ghi kết quả thực tế và sửa các lỗi cản trở bàn giao.
- [ ] Tôi kiểm tra README trên cách cài đặt, phiên bản Python và lệnh thực tế.
- [ ] Tôi đã xem diff Git và không đưa dữ liệu người dùng hoặc tệp thừa vào commit.
- [ ] Các thay đổi quan trọng có commit và bản phát hành có tag xác định.
- [ ] Changelog phản ánh đúng những gì phiên bản thực sự hỗ trợ.
- [ ] Rủi ro còn lại được mô tả trung thực, có người chịu trách nhiệm và hành động phù hợp.
- [ ] Tôi có thể chỉ cho người khác cách kiểm tra và báo lỗi của phiên bản này.
- [ ] Tôi phân biệt rõ tính năng đã kiểm chứng, giới hạn đã biết và dự định phát triển tương lai.

**Ghi nhớ:** Hoàn thiện một dự án khoa học máy tính không dừng ở việc chương trình tạo đúng đầu ra. **Quản lý phiên bản** giúp biết thay đổi nào đã xảy ra; **kiểm thử** cung cấp bằng chứng cho hành vi đã kiểm tra; **tài liệu** giúp người khác sử dụng và bảo trì; **đánh giá rủi ro** giúp lựa chọn phạm vi và bảo vệ người dùng có trách nhiệm. Kết hợp cả bốn, một dự án nhỏ trở thành một sản phẩm có thể kiểm chứng và bàn giao.
