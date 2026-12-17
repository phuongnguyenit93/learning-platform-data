# Làm việc với quyền truy cập, đường dẫn không tồn tại và lỗi hệ thống tệp

> **Trọng tâm bài học:** Phân loại lỗi đường dẫn, quyền truy cập, tài nguyên lưu trữ và nội dung để ứng dụng phản hồi đúng nguyên nhân. **Nguyên tắc cốt lõi:** Thực hiện thao tác trong khối `try` hẹp, xử lý ngoại lệ theo hợp đồng và chỉ công bố thành công sau khi thao tác cần thiết đã hoàn tất; không tự nâng quyền hay nuốt lỗi để tiếp tục.

## Mục tiêu học tập

- Phân biệt `FileNotFoundError`, `PermissionError`, lỗi sai loại đường dẫn và các mã `errno` liên quan đến lưu trữ.
- Thiết kế chính sách riêng cho đầu vào bắt buộc, tệp tùy chọn, tạo mới và ghi thay thế.
- Áp dụng `try`/`except` đúng thứ tự mà không dựa vào `exists()` hoặc `os.access()` để bảo đảm thao tác sau đó.
- Giải thích giới hạn của tệp tạm và `os.replace()` về tính nguyên tử, độ bền và mất cập nhật.
- Kiểm chứng các nhánh thất bại bằng thư mục tạm và mock, đồng thời giữ nguyên dữ liệu cũ và nguyên nhân lỗi.

Trong một ứng dụng Python, thao tác với tệp không chỉ là đọc hoặc ghi chuỗi. Tệp cấu hình có thể chưa được triển khai, thư mục đầu ra có thể thuộc tài khoản khác, ổ đĩa có thể đầy giữa lúc ghi, hoặc tiến trình khác có thể thay đổi đường dẫn ngay sau khi ứng dụng kiểm tra nó. Các tình huống này xuất hiện ở cả công cụ dòng lệnh, tác vụ nền và dịch vụ web.

Mục tiêu của bài là phân biệt nguyên nhân, chọn phản ứng phù hợp và giữ được dữ liệu cùng thông tin chẩn đoán. Các ví dụ dùng thư viện chuẩn Python, với cú pháp Python 3.10 trở lên. Chúng không yêu cầu chạy ứng dụng bằng quyền quản trị.

## 1. Một thao tác tệp phụ thuộc vào những gì?

Xét câu lệnh:

```python
from pathlib import Path

text = Path("data/settings.txt").read_text(encoding="utf-8")
```

Để lệnh thành công, không chỉ tệp cuối cùng phải tồn tại. Ứng dụng còn cần:

- Diễn giải đường dẫn từ đúng thư mục làm việc hiện tại.
- Đi qua được từng thư mục cha trong đường dẫn.
- Gặp đúng loại đối tượng: một tệp có thể đọc, không phải thư mục ở vị trí cần tệp.
- Có quyền truy cập theo tài khoản đang chạy tiến trình và chính sách của hệ điều hành.
- Đọc thành công từ hệ thống lưu trữ, rồi giải mã dữ liệu theo UTF-8.

Bốn nhóm nguyên nhân cần tách riêng là:

| Nhóm | Ví dụ | Hướng xử lý chính |
| --- | --- | --- |
| Đường dẫn hoặc cấu hình | Đường dẫn tương đối trỏ sai chỗ; thiếu thư mục cha | Sửa đường dẫn, hợp đồng đầu vào hoặc bước chuẩn bị |
| Quyền và chính sách | Tài khoản dịch vụ không được ghi; volume chỉ đọc | Sửa phân quyền hoặc cấu hình triển khai đúng phạm vi |
| Tài nguyên và lưu trữ | Hết dung lượng, quá hạn ngạch, lỗi I/O | Giảm áp lực tài nguyên, khôi phục lưu trữ, báo vận hành |
| Nội dung | Tệp tồn tại nhưng không phải UTF-8 hoặc JSON hợp lệ | Báo lỗi dữ liệu; không chẩn đoán thành lỗi quyền |

Chỉ phản hồi “không đọc được tệp” sẽ che mất sự khác biệt giữa bốn nhóm này. Ngược lại, đưa toàn bộ lỗi nội bộ ra phản hồi API cũng không phù hợp. Ứng dụng cần thông báo vừa đủ cho người dùng và giữ chi tiết kỹ thuật ở nơi có quyền xem phù hợp.

## 2. Làm rõ ý nghĩa của đường dẫn trước khi xử lý lỗi

### Đường dẫn tương đối phụ thuộc vào nơi tiến trình được khởi chạy

`Path("data/input.txt")` được diễn giải từ thư mục làm việc hiện tại, không tự động từ thư mục chứa mã nguồn. IDE, shell, trình chạy kiểm thử và trình quản lý dịch vụ có thể đặt thư mục làm việc khác nhau.

```python
from pathlib import Path

print("Thư mục làm việc:", Path.cwd())

configured_root = Path("~/my-python-app").expanduser()
input_path = configured_root / "data" / "input.txt"
```

`expanduser()` xử lý ký hiệu `~`; `Path()` không tự mở rộng biến môi trường như `$HOME`. Nếu ứng dụng cho phép biến môi trường trong cấu hình đường dẫn, phải quy định và triển khai riêng thay vì mặc nhiên mong đợi shell xử lý.

Trong ứng dụng triển khai thực tế, thường nên nhận đường dẫn dữ liệu từ cấu hình và yêu cầu rõ đó là đường dẫn tuyệt đối hay tương đối theo một thư mục gốc xác định. Không dùng thư mục chứa mã nguồn làm nơi ghi dữ liệu chỉ vì nó dễ tìm: thư mục cài đặt gói hoặc mã ứng dụng có thể chỉ đọc.

### Chuẩn hóa đường dẫn không tạo ra đối tượng còn thiếu

```python
from pathlib import Path

candidate = Path("data") / "input.txt"

# Yêu cầu đường dẫn hiện có và phân giải liên kết tượng trưng.
resolved = candidate.resolve(strict=True)
```

`resolve(strict=True)` có thể thất bại nếu đường dẫn không tồn tại hoặc không thể được phân giải. `resolve(strict=False)` cho phép phần chưa tồn tại nhưng không vì thế tạo thư mục, cấp quyền hay bảo đảm thao tác tiếp theo thành công. Việc phân giải cũng có thể gặp các lỗi hệ thống tệp khác.

Nếu không cần phân giải đường dẫn để thực hiện nghiệp vụ, không nhất thiết phải gọi `resolve()` trước mọi lần đọc. Thêm một bước kiểm tra cũng có nghĩa là thêm một thao tác có thể thất bại.

### “Không tồn tại” có thể nằm ở bất kỳ thành phần nào

Với `reports/2026/summary.txt`, lỗi có thể là thiếu `reports`, thiếu `2026`, thiếu tệp cuối, hoặc một liên kết tượng trưng trong đường dẫn trỏ đến đích không còn tồn tại.

Các câu hỏi sau khác nhau:

- Đích mà đường dẫn trỏ tới có tồn tại không?
- Bản thân mục liên kết tượng trưng có tồn tại không?
- Đối tượng có phải loại mà thao tác yêu cầu không?
- Tiến trình có thực hiện được thao tác ngay lúc này không?

`stat()` thông thường theo liên kết tượng trưng; `lstat()` lấy thông tin về chính liên kết ở thành phần cuối. Các hàm kiểm tra như `exists()` hoặc `is_file()` có ích cho giao diện và chẩn đoán, nhưng không nên là căn cứ duy nhất để kết luận nguyên nhân thất bại. Cách chúng phản ánh một số lỗi truy cập còn phụ thuộc hàm và phiên bản Python. Thao tác thực tế cùng ngoại lệ trả về mới là căn cứ để xử lý.

## 3. Nhận diện ngoại lệ và mã lỗi

Các ngoại lệ hệ thống tệp phổ biến đều thuộc họ `OSError`:

```text
OSError
├── FileNotFoundError
├── PermissionError
├── FileExistsError
├── IsADirectoryError
└── NotADirectoryError
```

Đây là một phần cây ngoại lệ, không phải danh sách đầy đủ. Mỗi lớp trên là lớp con trực tiếp của `OSError`; `PermissionError` không bao gồm mọi loại lỗi khi truy cập lưu trữ.

| Ngoại lệ hoặc mã lỗi thường gặp | Ý nghĩa điển hình | Lưu ý |
| --- | --- | --- |
| `FileNotFoundError`, `ENOENT` | Không tìm thấy một thành phần cần thiết | Không chỉ có nghĩa thiếu tệp cuối |
| `NotADirectoryError`, `ENOTDIR` | Một thành phần cần là thư mục lại không phải thư mục | Ví dụ `data` là tệp nhưng đường dẫn là `data/input.txt` |
| `IsADirectoryError`, `EISDIR` | Dùng thư mục như tệp trong thao tác không hỗ trợ | Kiểm tra lại loại đối tượng và đường dẫn |
| `PermissionError`, `EACCES` hoặc `EPERM` | Bị từ chối truy cập hoặc thao tác không được phép | Có thể do quyền thư mục cha, ACL hoặc chính sách khác |
| `FileExistsError`, `EEXIST` | Đã có đối tượng ở nơi yêu cầu tạo mới | Thường là nhánh nghiệp vụ khi dùng chế độ `x` |
| `OSError`, `EROFS` | Hệ thống tệp chỉ đọc | Tăng quyền ghi của tệp thường không giải quyết được |
| `OSError`, `ENOSPC` | Hết không gian lưu trữ | Có thể xảy ra lúc ghi hoặc khi đóng tệp |
| `OSError`, `EDQUOT` | Vượt hạn ngạch lưu trữ | Không đồng nghĩa toàn bộ ổ đĩa đã đầy |
| `OSError`, `EMFILE` hoặc `ENFILE` | Cạn khả năng mở tệp ở phạm vi tiến trình hoặc hệ thống | Kiểm tra rò rỉ descriptor và mức đồng thời |
| `OSError`, `EIO` | Lỗi vào/ra ở tầng lưu trữ | Không nên coi là lỗi nhập liệu thông thường |
| `OSError`, `EXDEV` | Thao tác rename/replace vượt ranh giới hệ thống tệp | Cần thiết kế cách chuyển dữ liệu khác |
| `OSError`, `ELOOP` | Quá nhiều lần theo liên kết tượng trưng | Có thể có vòng liên kết |
| `OSError`, `ENAMETOOLONG` | Tên hoặc đường dẫn vượt giới hạn được hỗ trợ | Không chỉ kiểm tra độ dài tên tệp cuối |

Đây là ánh xạ thường gặp, không phải hợp đồng giống hệt trên mọi hệ điều hành và hệ thống tệp. Trên Windows, lỗi khóa/chia sẻ tệp hoặc lỗi gốc của hệ điều hành có thể cần xem thêm `winerror`.

Dùng hằng trong mô-đun `errno` thay vì số tự viết hoặc so sánh chuỗi thông báo:

```python
import errno
from pathlib import Path

try:
    Path("output/report.txt").write_text("Báo cáo\n", encoding="utf-8")
except OSError as exc:
    if exc.errno == errno.ENOSPC:
        print("Không đủ dung lượng để ghi báo cáo.")
    elif exc.errno == errno.EROFS:
        print("Nơi lưu báo cáo đang ở chế độ chỉ đọc.")
    else:
        raise
```

Không xử lý bằng `if "Permission denied" in str(exc)`: nội dung thông báo có thể khác theo nền tảng hoặc ngôn ngữ hệ thống.

Các thuộc tính hữu ích gồm `errno`, `strerror`, `filename`, và ở một số thao tác có hai đường dẫn, `filename2`. Không phải ngoại lệ nào cũng có đủ giá trị. Với lỗi do mã kiểm thử tự tạo, `errno` cũng có thể là `None`.

## 4. Thực hiện thao tác rồi xử lý lỗi, thay vì tin vào kiểm tra trước

Mẫu sau có khoảng trống giữa kiểm tra và sử dụng:

```python
from pathlib import Path

path = Path("input.txt")
if path.exists():
    text = path.read_text(encoding="utf-8")
```

Sau `exists()`, một tiến trình khác vẫn có thể xóa hoặc thay thế tệp. Đây là lỗi tranh chấp thời điểm kiểm tra và sử dụng, thường gọi là TOCTOU. Ngoài ra, tồn tại không đồng nghĩa có quyền đọc.

Mẫu phù hợp hơn cho thao tác đọc là:

```python
from pathlib import Path

path = Path("input.txt")

try:
    text = path.read_text(encoding="utf-8")
except FileNotFoundError:
    print("Không tìm thấy tệp đầu vào.")
except PermissionError:
    print("Tài khoản chạy ứng dụng không có quyền đọc tệp.")
```

Đây là nguyên tắc “thử thao tác, xử lý ngoại lệ nếu thất bại”, không phải lý do bỏ toàn bộ xác thực đầu vào. Vẫn cần kiểm tra một tên tệp do người dùng cung cấp có được phép dùng hay không; chỉ không coi một lần kiểm tra trạng thái tệp là sự bảo đảm cho thao tác tiếp theo.

`os.access()` cũng không thay thế việc bắt lỗi ở `open()`. Trạng thái có thể đổi; danh tính dùng để kiểm tra trên một số hệ thống có thể khác danh tính hiệu lực khi truy cập; và chính sách thực tế có thể phức tạp hơn vài bit quyền.

Sơ đồ dưới đây tách thao tác thực tế khỏi quyết định phục hồi. Xác thực hợp đồng đường dẫn không phải là một lần kiểm tra tồn tại để bảo đảm cho lần mở sau.

```mermaid
flowchart TD
    A["Nhận đầu vào và chính sách tệp"] --> B["Xác thực tên và vùng dữ liệu được phép"]
    B --> C["Thử đọc tệp với UTF-8"]
    C -->|Thành công| D["Chuyển nội dung cho nghiệp vụ"]
    C -->|FileNotFoundError| E{"Mọi trường hợp thiếu đều được phép?"}
    E -->|Có| F["Dùng giá trị mặc định đã quy định"]
    E -->|Không| G["Dừng và báo thiếu đầu vào bắt buộc"]
    C -->|PermissionError| H["Báo lỗi quyền của tài khoản chạy"]
    C -->|UnicodeError| I["Báo lỗi nội dung hoặc mã hóa"]
    C -->|OSError khác| J["Ghi nhận errno và giữ nguyên nguyên nhân"]
    H --> K["Trả thất bại, không tự nâng quyền"]
    J --> K
```

## 5. Sản phẩm mẫu: CLI đọc tệp bắt buộc và chính sách tệp tùy chọn

**Bối cảnh và đầu vào:** Công cụ hỗ trợ vận hành cần hiển thị một tệp thông báo UTF-8 do người dùng chỉ định. Trong thư mục làm việc của ví dụ, `fixtures/welcome.txt` có hai dòng `Xin chào` và `Tác vụ 17`, mỗi dòng kết thúc bằng ký tự xuống dòng. Đường dẫn do người dùng truyền là đầu vào bắt buộc, nên thiếu tệp phải thất bại thay vì in một thông báo mặc định. Công cụ chỉ đọc, không sửa tệp đầu vào.

### Tệp bắt buộc: thất bại rõ ràng, không giả vờ thành công

Lưu toàn bộ chương trình dưới đây thành `read_utf8.py`. Đây là sản phẩm CLI hoàn chỉnh đọc tệp UTF-8, dùng mã thoát khác 0 khi thất bại và giới hạn khối `try` vào thao tác đọc.

```python
import argparse
import errno
import sys
from pathlib import Path


def load_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Đọc tệp văn bản UTF-8")
    parser.add_argument("input", type=Path)
    args = parser.parse_args()

    try:
        text = load_text(args.input)
    except FileNotFoundError:
        print("Không tìm thấy tệp hoặc thư mục cha.", file=sys.stderr)
        return 2
    except NotADirectoryError:
        print("Một thành phần của đường dẫn không phải thư mục.", file=sys.stderr)
        return 2
    except IsADirectoryError:
        print("Đầu vào là thư mục; cần một tệp văn bản.", file=sys.stderr)
        return 2
    except PermissionError:
        print("Không có quyền đọc đầu vào.", file=sys.stderr)
        return 3
    except UnicodeError:
        print("Nội dung đầu vào không giải mã được theo UTF-8.", file=sys.stderr)
        return 4
    except OSError as exc:
        if exc.errno == errno.EIO:
            print("Thiết bị lưu trữ gặp lỗi khi đọc.", file=sys.stderr)
        else:
            print("Không thể đọc đầu vào do lỗi hệ thống tệp.", file=sys.stderr)
        return 5

    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

Các mã thoát 2, 3, 4, 5 ở đây là quy ước của ứng dụng minh họa, không phải mã `errno`. Thứ tự `except` quan trọng: nếu đặt `except OSError` trước, các nhánh ngoại lệ hệ thống tệp cụ thể phía sau sẽ không được chọn.

**Chạy và nghiệm thu đầu-cuối:** Từ thư mục chứa `read_utf8.py` và thư mục `fixtures`, chạy:

```bash
python read_utf8.py fixtures/welcome.txt
```

Đầu ra chuẩn phải đúng hai dòng sau và mã thoát là `0`; tệp gốc không đổi:

```text
Xin chào
Tác vụ 17
```

**Nhánh ngoại lệ và biên:** Giả sử `missing/welcome.txt` không tồn tại trong thư mục làm việc, lệnh `python read_utf8.py missing/welcome.txt` không in nội dung ra stdout, in `Không tìm thấy tệp hoặc thư mục cha.` ra stderr và trả mã `2`. Với tệp rỗng nhưng đọc được, stdout rỗng và mã thoát vẫn là `0`: rỗng không có nghĩa là thất bại. Nếu đọc tệp bị từ chối quyền, chương trình trả mã `3`; kiểm tra nhánh này dưới đúng danh tính ứng dụng hoặc bằng mock, không thay quyền của dữ liệu thật chỉ để thử.

**Ba quyết định thiết kế:**

1. Đầu vào chỉ định tường minh luôn bắt buộc, nên người gọi không nhầm một giá trị mặc định với nội dung đã đọc thành công. Đường dẫn tương đối được giải thích theo thư mục làm việc đã nêu.
2. `load_text()` chỉ đọc và để ngoại lệ truyền ra; `main()` chịu trách nhiệm thông báo và mã thoát. Ranh giới đó cho phép dùng lại hàm trong worker mà không buộc worker phải in thông báo CLI.
3. Lỗi cụ thể được bắt trước `OSError`, lỗi giải mã có mã riêng, thông báo đi stderr và nội dung đi stdout. Nhờ vậy chương trình khác có thể kiểm tra mã thoát và xử lý nội dung mà không phải phân tích câu thông báo lỗi.

Lỗi đầu ra khi `print()` ghi vào thiết bị khác không thuộc khối xử lý đọc trong ví dụ. Không nên gom mọi hoạt động của chương trình vào một `try` rồi gán cùng một nguyên nhân cho tất cả thất bại.

Nếu cần phân tích JSON sau khi đọc, hãy phân biệt lỗi đọc/giải mã với lỗi phân tích JSON và lỗi thiếu trường bắt buộc. Một tệp JSON sai cấu trúc không được “sửa” bằng cách tăng quyền truy cập.

### Tệp tùy chọn: chỉ dùng mặc định cho điều kiện đã chấp nhận

```python
from pathlib import Path


def load_optional_notice(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return ""
```

Chính sách của hàm này là: nếu đường dẫn không tìm thấy thì ứng dụng không có thông báo bổ sung. Nó không nuốt `PermissionError`, lỗi thiết bị hoặc lỗi giải mã.

Tuy vậy, `FileNotFoundError` cũng có thể do thiếu thư mục cha hoặc liên kết bị đứt. Chỉ dùng chính sách trên nếu mọi trường hợp “không tìm thấy” tại đường dẫn tùy chọn đều được chấp nhận. Không áp dụng nó cho tệp người dùng đã chỉ định tường minh, tệp chứng thực hay cấu hình bắt buộc. Đối với đường dẫn chỉ định tường minh, việc âm thầm dùng mặc định thường làm ứng dụng chạy sai mà khó phát hiện.

## 6. Tạo thư mục và tạo tệp mà không ghi đè ngoài ý muốn

### Tạo cây thư mục là quyết định nghiệp vụ

```python
from pathlib import Path

output_dir = Path("var") / "reports"
output_dir.mkdir(parents=True, exist_ok=True)
```

- `parents=True` cho phép tạo các thư mục cha còn thiếu.
- `exist_ok=True` chấp nhận thư mục đã có; không có nghĩa bỏ qua mọi lỗi.
- Nếu vị trí cần là thư mục đang bị chiếm bởi một tệp, hoặc tài khoản không có quyền tạo, thao tác vẫn thất bại.
- Thư mục tồn tại sau `mkdir()` vẫn có thể bị đổi trước lần ghi tiếp theo. Lần ghi cũng cần xử lý lỗi.

Chỉ tự tạo thư mục do ứng dụng sở hữu hoặc được cấu hình rõ là đầu ra. Không tự tạo một cây đường dẫn bất kỳ để che lỗi gõ sai ở đầu vào. Trong môi trường triển khai, thư mục mount bắt buộc bị thiếu có thể là lỗi cấu hình cần dừng, không phải tín hiệu để ghi vào một thư mục cục bộ thay thế.

### Dùng chế độ `x` khi yêu cầu là “chỉ tạo mới”

```python
from pathlib import Path


def create_text_exclusive(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        stream.write(content)
```

Chế độ `x` yêu cầu tạo mới và phát sinh `FileExistsError` nếu tên đích đã tồn tại. Nó tránh mẫu nguy hiểm kiểm tra `not path.exists()` rồi gọi `path.write_text(content, encoding="utf-8")`, vốn có thể ghi đè khi có tranh chấp giữa hai tiến trình.

Hàm này không cam kết giao dịch toàn bộ nội dung: nếu hết dung lượng giữa lúc ghi, một tệp mới nhưng chưa hoàn chỉnh có thể còn lại. Không xóa tệp sau thất bại một cách tùy tiện nếu hệ thống cho phép tác nhân khác thay thế đường dẫn đó. Với nội dung cần xuất hiện đầy đủ hoặc không xuất hiện, cần chiến lược tệp tạm và công bố kết quả phù hợp hơn.

Chế độ `w` có ý nghĩa khác: mở thành công một tệp đã có sẽ cắt nội dung cũ trước khi ghi. Vì vậy không dùng `write_text()` như một phép thử “xem có quyền ghi hay không” trên tệp cần bảo toàn.

### Quyền của đối tượng mới không chỉ do tham số `mode`

Trên hệ thống POSIX, quyền tạo mới chịu ảnh hưởng của `umask`, có thể chịu thêm ACL mặc định và chính sách hệ thống. Tham số `mode` của `mkdir()` không phải công cụ sửa quyền của thư mục đã có; với `parents=True`, quyền các thư mục cha được tạo cũng cần được hiểu riêng, không mặc nhiên giống tham số cho thư mục cuối.

Ưu tiên đặt chủ sở hữu, nhóm và quyền ở bước chuẩn bị triển khai. Không thêm `chmod(0o777)` vào nhánh bắt lỗi để “bảo đảm chạy được”. Cách đó mở quyền quá rộng và vẫn không xử lý được volume chỉ đọc, hạn ngạch hoặc chính sách bảo mật khác.

## 7. Ghi thay thế bằng tệp tạm: giữ bản cũ nếu chưa công bố được bản mới

Khi cập nhật một tệp báo cáo đã có, ghi trực tiếp có thể làm mất bản cũ nếu tiến trình lỗi giữa chừng. Một mẫu phổ biến là ghi xong tệp tạm trong cùng thư mục, đóng nó, rồi dùng `os.replace()`.

```python
import logging
import os
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)


def replace_text(destination: Path, content: str) -> None:
    temporary: Path | None = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=destination.parent,
            prefix=".report-",
            suffix=".tmp",
            delete=False,
        ) as stream:
            temporary = Path(stream.name)
            stream.write(content)

        # Tệp tạm đã đóng trước khi thay thế, quan trọng cả trên Windows.
        os.replace(temporary, destination)
        temporary = None
    finally:
        if temporary is not None:
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass
            except OSError:
                # Không để lỗi dọn dẹp che mất lỗi ghi/thay thế ban đầu.
                logger.warning("Không dọn được tệp báo cáo tạm.", exc_info=True)
```

Hàm giả định thư mục đích đã được chuẩn bị theo chính sách của ứng dụng. Nếu không có thư mục hoặc không có quyền, nó để ngoại lệ truyền ra cho tầng gọi quyết định thông báo, ghi log hay dừng tác vụ.

Các giới hạn phải hiểu trước khi áp dụng:

- Tệp tạm nằm cùng thư mục nhằm tránh thay thế qua hai hệ thống tệp khác nhau. Không mặc định dùng thư mục tạm hệ thống rồi kỳ vọng mọi phép replace đều thành công.
- Khi thành công trên hệ thống hỗ trợ, thay thế tên là thao tác nguyên tử: người mở đích thấy bản cũ hoặc bản mới, không phải bản đang ghi dở theo cách ghi trực tiếp. Điều này không biến cả quy trình ứng dụng thành giao dịch.
- `os.replace()` có chủ đích thay thế đích đã có. Không dùng hàm này khi yêu cầu nghiệp vụ là cấm ghi đè.
- Hai tiến trình vẫn có thể ghi đè kết quả của nhau; thao tác nguyên tử không giải quyết mất cập nhật. Cần cơ chế điều phối nếu yêu cầu chỉ có một bên được cập nhật.
- Việc đóng tệp không bảo đảm dữ liệu bền vững trước mất điện. Yêu cầu độ bền có thể cần `flush()`, `os.fsync()` và đồng bộ metadata thư mục theo nền tảng; đó là yêu cầu khác với tính nguyên tử.
- Tệp mới thay thế có metadata và quyền của tệp tạm, không tự kế thừa mọi quyền, ACL hoặc thuộc tính của bản cũ. Các tệp tạm thường được tạo với quyền hạn chế. Nếu bên đọc khác tài khoản cần truy cập, phải thiết kế quyền phù hợp, không nới quyền toàn cục.
- Nếu tiến trình bị kết thúc đột ngột, khối `finally` có thể không chạy và tệp tạm có thể còn lại. Cơ chế dọn dẹp sau đó chỉ nên xử lý đúng các tệp tạm do ứng dụng quản lý.
- Trên Windows và một số hệ thống lưu trữ, tệp đang được mở với chế độ chia sẻ không phù hợp có thể khiến thay thế thất bại. Không quy mọi lỗi dạng này thành thiếu bit quyền ghi.

Không tự động đổi từ `os.replace()` sang sao chép và xóa khi gặp `EXDEV` mà vẫn quảng bá cùng một bảo đảm. Sao chép rồi xóa có thể để lại trạng thái một phần và cần hợp đồng lỗi riêng.

## 8. Chẩn đoán quyền truy cập theo đúng thao tác

### Trên hệ thống POSIX

Ba quyền cơ bản của thư mục có nghĩa khác với quyền của tệp:

| Quyền trên thư mục | Ý nghĩa chính |
| --- | --- |
| `r` | Đọc danh sách tên trong thư mục |
| `x` | Tìm kiếm/đi qua thư mục để truy cập một mục theo tên |
| `w` | Thay đổi các mục tên, thường cần kết hợp với `x` |

Hệ quả thực tế:

- Đọc một tệp đã biết tên cần quyền đi qua các thư mục cha và quyền đọc tệp. Không nhất thiết cần quyền liệt kê mọi thư mục cha.
- Tạo tệp mới cần quyền ghi và đi qua thư mục chứa nó.
- Ghi đè nội dung một tệp đã có bằng cách mở tệp khác với thay thế tên tệp bằng rename. Hai thao tác có yêu cầu quyền khác nhau.
- Xóa tệp phụ thuộc chủ yếu vào quyền trên thư mục chứa mục tên đó, không chỉ quyền ghi của tệp. Sticky bit và các chính sách bổ sung có thể hạn chế việc xóa hoặc đổi tên.

Một tệp có quyền đọc rộng vẫn có thể không đọc được nếu thư mục cha không cho đi qua. Ngược lại, tệp không cho ghi nội dung vẫn có thể bị xóa bởi tài khoản có đủ quyền đối với thư mục chứa, nếu không có hạn chế khác.

Khi được phép chẩn đoán trên Linux/macOS, các lệnh đọc thông tin sau giúp xác định tài khoản và quyền cơ bản:

```bash
id
pwd
umask
ls -ld /srv /srv/myapp /srv/myapp/data
ls -l /srv/myapp/data/settings.txt
```

Các đường dẫn trên chỉ là ví dụ. Phải kiểm tra trong đúng môi trường và danh tính mà ứng dụng thực sự chạy. Việc tài khoản đăng nhập đọc được không chứng minh tài khoản dịch vụ, worker nền hoặc tiến trình trong container cũng đọc được.

Các bit hiển thị bởi `ls` không diễn tả toàn bộ quyết định truy cập. ACL, SELinux/AppArmor, cờ bất biến, mount chỉ đọc, ánh xạ UID/GID trong container và cấu hình volume có thể thay đổi kết quả. Kiểm tra quyền với tài khoản quản trị cũng có thể che mất lỗi mà tài khoản ứng dụng sẽ gặp.

### Trên Windows

Quyền truy cập chủ yếu do danh tính tài khoản và ACL quyết định. Thuộc tính chỉ đọc, quyền thư mục cha, tệp đang mở bởi chương trình khác và chế độ chia sẻ khi mở cũng cần xem xét. Không suy rằng `chmod()` trên Windows có đầy đủ ngữ nghĩa owner/group/other của POSIX.

Khi lỗi chỉ xuất hiện lúc thay thế hoặc xóa tệp, kiểm tra xem ứng dụng có tự giữ handle chưa đóng hay không trước khi tăng quyền. Dùng `with` và đóng tệp trước bước đổi tên là sửa nguyên nhân, trong khi chạy bằng quyền quản trị có thể không giải quyết khóa chia sẻ.

## 9. Chọn chính sách phục hồi, không thử lại mọi lỗi

| Tình huống | Phản ứng hợp lý thường gặp |
| --- | --- |
| Thiếu đầu vào bắt buộc | Dừng thao tác, báo đường dẫn/cấu hình cần kiểm tra |
| Thiếu tệp tùy chọn | Dùng mặc định nếu hợp đồng đã cho phép |
| Thiếu thư mục đầu ra do ứng dụng quản lý | Tạo thư mục rồi thực hiện ghi, vẫn bắt lỗi ghi |
| Đã có tệp khi tạo độc quyền | Báo xung đột hoặc sinh tên mới theo chính sách |
| Bị từ chối quyền hoặc volume chỉ đọc | Giữ nguyên dữ liệu, báo lỗi triển khai/quyền; không tự nâng đặc quyền |
| Hết dung lượng hoặc vượt hạn ngạch | Dừng ghi, báo vận hành, không xóa dữ liệu ngoài phạm vi sở hữu |
| Khóa/chia sẻ tệp tạm thời đã xác định | Có thể thử lại hữu hạn với khoảng chờ và thời hạn |
| Hỏng cấu trúc đường dẫn | Sửa đầu vào, không lặp lại cùng thao tác vô hạn |
| Lỗi thiết bị hoặc lưu trữ mạng | Báo đúng nguyên nhân, phục hồi theo đặc tính hệ thống và hợp đồng tác vụ |

Chỉ retry khi có lý do tin rằng điều kiện có thể tự thay đổi. Retry ngay lập tức một `PermissionError` cố định sẽ tạo tải và làm log nhiễu; retry liên tục khi đầy đĩa có thể làm hệ thống tệ hơn.

Khi có retry, cần xác định:

1. Lỗi cụ thể nào được retry, dựa vào lớp ngoại lệ và mã lỗi trên nền tảng đang dùng.
2. Số lần tối đa và tổng thời gian chờ phù hợp với CLI, HTTP request hoặc tác vụ nền.
3. Thao tác có an toàn khi lặp lại không. Một lần ghi thất bại có thể đã ghi một phần.
4. Tệp tạm hay kết quả trung gian được quản lý thế nào.
5. Khi hết thời hạn, tầng gọi nhận được lỗi gì và có được phép chạy lại cả tác vụ không.

Không coi mọi `PermissionError` là khóa tạm thời trên Windows. Cùng lớp ngoại lệ có thể biểu diễn lỗi quyền cố định; cần chẩn đoán mã lỗi gốc và ngữ cảnh.

## 10. Đặt ranh giới xử lý lỗi và ghi log có ích

Hàm xử lý tệp cấp thấp thường nên để `OSError` truyền ra, trừ khi nó có chính sách phục hồi rõ ràng. Tầng CLI, API hoặc worker quyết định cách chuyển thành kết quả mà người gọi hiểu được.

Nếu cần một ngoại lệ nghiệp vụ, dùng cú pháp nối nguyên nhân như `raise ReportStorageError("Không thể tải báo cáo đã lưu.") from exc`:

```python
from pathlib import Path


class ReportStorageError(RuntimeError):
    pass


def read_report(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ReportStorageError("Không thể tải báo cáo đã lưu.") from exc
```

Ví dụ này chuyển mọi lỗi hệ thống tệp của thao tác đọc thành một lỗi dịch vụ lưu báo cáo. Nếu tầng gọi cần phân biệt “báo cáo chưa có” với “kho lưu trữ hỏng”, hãy giữ `FileNotFoundError` thành nhánh riêng hoặc dùng các ngoại lệ nghiệp vụ riêng. `UnicodeError` không bị chuyển đổi ở đây vì nó là lỗi nội dung.

Log nên chỉ ra thao tác thất bại và nguồn lực liên quan, không chỉ `str(exc)`:

```python
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def read_job_input(job_id: str, path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        logger.error(
            "Đọc đầu vào tác vụ thất bại: job_id=%s errno=%s winerror=%s",
            job_id,
            exc.errno,
            getattr(exc, "winerror", None),
            exc_info=True,
        )
        raise
```

Một stack trace có thể chứa đường dẫn, tên tài khoản hoặc thông tin nhạy cảm. Chỉ ghi chi tiết đó vào log được kiểm soát truy cập, có chính sách che dữ liệu khi cần. Không ghi nội dung tệp, khóa bí mật hoặc đường dẫn người dùng vào log công khai. Nếu log cả đường dẫn, cân nhắc dùng định danh tương đối trong kho được phép thay vì toàn bộ cấu trúc máy chủ.

Trong API web:

- Không trả nguyên stack trace hay đường dẫn tuyệt đối cho khách hàng.
- Không tự động ánh xạ `PermissionError` thành HTTP 403. Nó có thể là lỗi phân quyền của tài khoản dịch vụ trên ổ đĩa, không phải việc người gọi bị cấm truy cập tài nguyên nghiệp vụ.
- Không tự động ánh xạ mọi `FileNotFoundError` thành HTTP 404. Thiếu tệp cấu hình máy chủ là lỗi nội bộ, không phải tài nguyên người dùng không tồn tại.
- Chỉ báo thao tác thành công khi kết quả cần thiết thực sự được lưu theo hợp đồng. Không bắt lỗi ghi rồi vẫn trả thông báo “đã xuất báo cáo”.

Với tác vụ nền, lỗi nên giữ được mã tác vụ và trạng thái thất bại để hệ thống điều phối không đánh dấu hoàn tất nhầm. Chọn một tầng chịu trách nhiệm ghi lỗi đầy đủ để tránh cùng stack trace bị ghi lặp ở mọi tầng.

## 11. Không nhầm xử lý lỗi với bảo vệ đường dẫn không tin cậy

Nếu dịch vụ nhận tên tệp từ bên ngoài, việc bắt `PermissionError` không bảo đảm người dùng chỉ truy cập được vùng dữ liệu cho phép. Một đường dẫn có `..`, đường dẫn tuyệt đối hoặc liên kết tượng trưng có thể dẫn ra ngoài thư mục dự kiến.

Các nguyên tắc thiết kế:

- Ưu tiên nhận mã tài nguyên rồi ánh xạ sang đường dẫn do máy chủ quản lý, thay vì nhận một đường dẫn hệ thống tệp tùy ý.
- Xác định rõ thư mục gốc được phép và chính sách với liên kết tượng trưng.
- Không kiểm tra bằng tiền tố chuỗi như `str(path).startswith(str(root))`: hai thư mục khác nhau có thể có cùng tiền tố tên.
- So sánh đường dẫn đã phân giải có thể phát hiện nhiều trường hợp vượt gốc, nhưng vẫn không tự loại bỏ tranh chấp khi tác nhân khác có thể thay đổi liên kết/thư mục giữa kiểm tra và mở.
- Dùng thư mục dữ liệu có quyền hạn chế và cơ chế truy cập an toàn phù hợp nền tảng khi cần chống tác nhân có thể sửa hệ thống tệp đồng thời.
- Không trả lời người ngoài rằng một đường dẫn nhạy cảm tồn tại hay không chỉ để giải thích lỗi chi tiết hơn.

Đối với tệp tạm, dùng `tempfile` thay vì tự ghép một tên cố định trong thư mục dùng chung. Một tên “khó đoán” tự tạo không thay thế việc tạo tệp độc quyền an toàn.

## 12. Kiểm thử các nhánh thất bại mà không làm hỏng môi trường

Kiểm thử chỉ với trường hợp đọc/ghi thành công sẽ bỏ sót nhiều lỗi chỉ xuất hiện sau triển khai. Dùng thư mục tạm để tách dữ liệu kiểm thử khỏi dữ liệu thật.

Ví dụ sau giả sử các hàm `load_text()` và `create_text_exclusive()` ở trên được đặt trong mô-đun `file_ops.py`:

```python
import errno
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from file_ops import create_text_exclusive, load_text


class FileOperationTests(unittest.TestCase):
    def test_read_utf8(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "input.txt"
            source.write_text("Xin chào\n", encoding="utf-8")
            self.assertEqual(load_text(source), "Xin chào\n")

    def test_missing_required_file_is_not_ignored(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing.txt"
            with self.assertRaises(FileNotFoundError):
                load_text(missing)

    def test_exclusive_create_preserves_existing_content(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "report.txt"
            target.write_text("Bản cũ", encoding="utf-8")

            with self.assertRaises(FileExistsError):
                create_text_exclusive(target, "Bản mới")

            self.assertEqual(target.read_text(encoding="utf-8"), "Bản cũ")

    def test_permission_error_is_not_hidden(self):
        denied = PermissionError(errno.EACCES, "denied", "input.txt")
        with patch.object(Path, "read_text", side_effect=denied):
            with self.assertRaises(PermissionError):
                load_text(Path("input.txt"))


if __name__ == "__main__":
    unittest.main()
```

Mock ở kiểm thử cuối xác nhận hàm không nuốt lỗi quyền; nó không chứng minh ACL hoặc quyền thật của môi trường được cấu hình đúng. Cần thêm kiểm thử tích hợp dưới đúng tài khoản chạy ứng dụng.

Ma trận kiểm thử nên bao phủ các tình huống sau theo nền tảng hỗ trợ:

| Tình huống | Điều cần xác nhận |
| --- | --- |
| Thiếu tệp cuối hoặc thiếu thư mục cha | Ứng dụng không giả thành công; thông báo đúng chính sách |
| Một thành phần cha là tệp | Không tự tạo/xóa để chữa sai cấu trúc đường dẫn |
| Đầu vào là thư mục | Từ chối đúng loại đầu vào; không phụ thuộc chuỗi lỗi cố định |
| Thiếu quyền đọc/ghi | Phân loại và báo lỗi theo tài khoản thực thi |
| Đích đã tồn tại | Chế độ tạo mới không làm thay đổi nội dung cũ |
| Lỗi giữa lúc ghi hoặc lúc đóng | Không công bố thành công; xử lý trạng thái một phần |
| Thay thế tệp thất bại | Bản cũ không bị chủ động xóa; tệp tạm được dọn theo chính sách |
| Dọn tệp tạm cũng thất bại | Không làm mất nguyên nhân lỗi chính |
| Không đủ dung lượng hoặc vượt hạn ngạch | Phản hồi đúng, không cần làm đầy ổ đĩa thật trong unit test |
| Liên kết tượng trưng và lưu trữ mạng | Hành vi đúng với hợp đồng của môi trường thực tế |

Không tạo kiểm thử “hết dung lượng” bằng cách ghi đầy ổ đĩa máy dùng chung. Có thể mô phỏng `OSError(errno.ENOSPC, "No space left on device")` tại điểm ghi để kiểm tra nhánh xử lý, sau đó dùng môi trường tích hợp cô lập nếu cần kiểm tra hành vi thật. Tương tự, `chmod(0)` không phải cách kiểm thử quyền đáng tin cậy trên mọi máy: tài khoản đặc quyền, Windows hoặc ACL có thể làm kết quả khác dự kiến.

## 13. Áp dụng vào ba kiểu ứng dụng Python

### Công cụ dòng lệnh xuất báo cáo

Người dùng truyền một đầu vào bắt buộc và một thư mục đầu ra. Công cụ nên dừng với mã thoát khác 0 khi thiếu đầu vào, giải thích xung đột khi chế độ tạo mới gặp đích đã có và không in “thành công” khi ghi lỗi. Chỉ tạo thư mục đầu ra nếu đó là hành vi được mô tả cho người dùng.

Nếu công cụ hỗ trợ tùy chọn ghi đè, hãy phân biệt rõ nó với mặc định không ghi đè. Không để nhánh xử lý `FileExistsError` tự chuyển sang chế độ `w` mà không có quyết định của người dùng hoặc hợp đồng đã công bố.

### Worker xử lý tệp nền

Worker nhận mã tác vụ, tìm tệp đầu vào và tạo kết quả. Đường dẫn tạm, đường dẫn kết quả và tài khoản chạy worker cần nhất quán. Worker phải phân biệt đầu vào chưa được cung cấp với đầu vào bị mất do lỗi hệ thống; việc retry hay đánh dấu thất bại tùy hợp đồng hàng đợi và bước cung cấp dữ liệu.

Nếu có nhiều worker, tạo tệp độc quyền hoặc thay thế nguyên tử chỉ giải quyết một phần vấn đề. Cần thêm cách xác định quyền sở hữu tác vụ và tránh công bố nhầm kết quả của lần chạy khác. Không dùng `exists()` làm khóa phân tán.

### Dịch vụ web lưu tệp tải lên

Dịch vụ ánh xạ mã tài nguyên sang kho lưu trữ do máy chủ kiểm soát, giới hạn quyền tài khoản dịch vụ và không cho đường dẫn người dùng thoát khỏi vùng cho phép. Tệp cấu hình thiếu hoặc volume chỉ đọc là lỗi triển khai cần theo dõi nội bộ, không nên được trình bày như lỗi quyền của khách hàng.

Nếu có cơ sở dữ liệu lưu metadata của tệp, thay thế nguyên tử một tệp không đồng thời commit giao dịch cơ sở dữ liệu. Cần thiết kế thứ tự công bố và cơ chế khôi phục để tránh bản ghi chỉ tới tệp chưa hoàn tất hoặc tệp mồ côi sau thất bại.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Chỉ đọc sau khi `exists()` hoặc `os.access()` trả về đúng | Kiểm tra không giữ nguyên trạng thái; lần mở sau vẫn có thể thất bại do TOCTOU | Gọi thao tác đọc trong `try`, bắt ngoại lệ tại thao tác; chỉ dùng kiểm tra trước cho gợi ý giao diện |
| Bắt `OSError` trước `FileNotFoundError` rồi dùng cùng một thông báo | Lớp cha bắt cả lớp con, khiến nhánh thiếu tệp hoặc thiếu quyền không bao giờ được chọn | Đặt các `except` cụ thể trước và để `except OSError as exc` cuối cùng để phân loại `errno` còn lại |
| Bắt mọi lỗi khi đọc tệp tùy chọn rồi trả chuỗi rỗng | Lỗi quyền hoặc lỗi thiết bị bị biến thành dữ liệu hợp lệ, khiến lỗi triển khai bị che giấu | Chỉ bắt `FileNotFoundError` nếu hợp đồng cho phép mọi trường hợp không tìm thấy; để lỗi khác truyền ra |
| Gọi `write_text()` để thử quyền hoặc tự đổi `x` thành `w` sau xung đột | Chế độ ghi có thể cắt mất bản cũ; yêu cầu không ghi đè bị phá vỡ | Dùng `open("x", encoding="utf-8")` cho tạo mới, hoặc tệp tạm cùng thư mục và `os.replace()` khi được phép thay thế |
| Thêm `chmod(0o777)` hoặc yêu cầu chạy quản trị ngay khi gặp lỗi | Nới quyền vượt nhu cầu, vẫn không giải quyết mount chỉ đọc, quota hoặc khóa chia sẻ | Xác định danh tính tiến trình, quyền đi qua thư mục cha, ACL và trạng thái volume; sửa cấu hình triển khai với quyền tối thiểu cần thiết |
| Retry mọi `OSError` đến khi ghi được | Lỗi cấu hình cố định không tự hết; ghi một phần có thể lặp tác dụng phụ và làm log quá tải | Chỉ retry mã lỗi tạm thời đã xác định, có giới hạn số lần/thời gian và chứng minh thao tác lặp lại an toàn |
| Trong `finally`, để lỗi `unlink()` thay thế lỗi `os.replace()` ban đầu | Người vận hành thấy lỗi dọn dẹp thay vì nguyên nhân khiến công bố báo cáo thất bại | Bắt lỗi dọn tệp tạm riêng, ghi cảnh báo vào log hạn chế truy cập và để ngoại lệ ghi/thay thế gốc truyền ra |

## Bài thực hành

1. **Phân loại lỗi ở biên ứng dụng.** Một CLI có đầu vào bắt buộc và không tự retry. Bốn lần gọi độc lập lần lượt nhận `FileNotFoundError(errno.ENOENT, "missing", "in.txt")`, `NotADirectoryError(errno.ENOTDIR, "not directory", "data/in.txt")`, `OSError(errno.EROFS, "read only", "out.txt")` khi ghi và `UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid byte")` khi đọc. Lập bảng bốn dòng: nhóm nguyên nhân, phản hồi cụ thể và vì sao thử lại ngay không giải quyết được. Không chẩn đoán bằng chuỗi thông báo tiếng Anh.
2. **Xử lý tệp tùy chọn nhưng không nuốt lỗi.** Viết `load_optional_label(path: Path) -> str` trả nội dung UTF-8 nguyên vẹn; chỉ khi không tìm thấy thì trả `"Chưa đặt nhãn"`. Hợp đồng chấp nhận cả thiếu tệp cuối lẫn thiếu thư mục cha. Đầu vào kiểm chứng độc lập là nội dung `"Kho A\n"`, `FileNotFoundError`, `PermissionError` và `UnicodeDecodeError`. Nêu kết quả hoặc ngoại lệ mong đợi cho cả bốn trường hợp; không thêm `exists()`.
3. **Kiểm chứng thất bại khi công bố.** Giả sử hàm `replace_text()` ở mục 7 nằm trong `file_ops.py`. Trong `TemporaryDirectory()`, tạo `report.txt` có nội dung `"Bản cũ"`. Viết một kiểm thử `unittest` mô phỏng `file_ops.os.replace` ném chính đối tượng `OSError(errno.ENOSPC, "full")`. Sau khi gọi với `"Bản mới"`, phải kiểm chứng cùng đối tượng lỗi truyền ra, nội dung cũ còn nguyên và không còn tệp khớp `.report-*.tmp`. Không làm đầy ổ đĩa thật.
4. **Thiết kế tác vụ xuất báo cáo có hợp đồng rõ ràng.** Tác vụ một tiến trình đọc đầu vào UTF-8 bắt buộc `/srv/job/in/orders.txt` và được phép thay thế `/srv/job/out/daily.txt`. Hai đường dẫn do cấu hình tin cậy cung cấp, thư mục đầu ra do ứng dụng sở hữu trên cùng hệ thống tệp và được phép tự tạo; không retry. Dữ liệu vào là `"đơn A\n\nđơn B\n"`; đích hiện có chứa `"Số dòng không rỗng: 9\n"`. Đầu ra mới cần là `"Số dòng không rỗng: 2\n"`. Viết trình tự xử lý và bảng nghiệm thu năm ca độc lập: thành công, thiếu đầu vào, `mkdir()` bị từ chối quyền, `os.replace()` lỗi `ENOSPC`, và lỗi `ENOSPC` kèm lỗi dọn tạm `EACCES`. Bảng phải nêu mã thoát theo quy ước mục 5, trạng thái bản cũ và thông tin cần ghi log; chỉ ca thành công mới được thông báo đã xuất.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Bảng phân loại không phụ thuộc vào ngôn ngữ thông báo của hệ điều hành:

   | Tình huống | Nhóm và phản hồi | Vì sao không retry ngay |
   | --- | --- | --- |
   | `FileNotFoundError` | Đường dẫn/cấu hình: báo thiếu đầu vào bắt buộc hoặc thư mục cha | Cần cung cấp lại đầu vào hoặc sửa cấu hình, không phải mặc định tự xuất hiện |
   | `NotADirectoryError` | Sai cấu trúc đường dẫn: một thành phần cha là tệp | Lặp cùng đường dẫn không biến tệp thành thư mục; không tự xóa nó |
   | `EROFS` khi ghi | Kho lưu trữ chỉ đọc: báo lỗi cấu hình volume | Nới quyền tệp hoặc lặp thao tác không đổi trạng thái mount |
   | `UnicodeDecodeError` | Nội dung/mã hóa: báo đầu vào không phải UTF-8 hợp lệ | Cần sửa dữ liệu hoặc hợp đồng mã hóa, không phải tăng quyền đọc |

2. Chỉ điều kiện thiếu đã được hợp đồng cho phép mới chuyển thành mặc định:

   ```python
   from pathlib import Path


   def load_optional_label(path: Path) -> str:
       try:
           return path.read_text(encoding="utf-8")
       except FileNotFoundError:
           return "Chưa đặt nhãn"
   ```

   Với nội dung hợp lệ, kết quả là `"Kho A\n"`, không tự bỏ ký tự xuống dòng. `FileNotFoundError` cho `"Chưa đặt nhãn"`. `PermissionError` và `UnicodeDecodeError` truyền ra nguyên trạng, vì không có quyền và nội dung sai không có nghĩa là chưa đặt nhãn.

3. Kiểm thử dưới đây kiểm tra hành vi của hàm, không khẳng định môi trường thật đã có quyền đúng:

   ```python
   import errno
   import tempfile
   import unittest
   from pathlib import Path
   from unittest.mock import patch

   from file_ops import replace_text


   class PublishFailureTests(unittest.TestCase):
       def test_replace_failure_preserves_old_report(self):
           with tempfile.TemporaryDirectory() as directory:
               root = Path(directory)
               target = root / "report.txt"
               target.write_text("Bản cũ", encoding="utf-8")
               failure = OSError(errno.ENOSPC, "full")

               with patch("file_ops.os.replace", side_effect=failure):
                   with self.assertRaises(OSError) as caught:
                       replace_text(target, "Bản mới")

               self.assertIs(caught.exception, failure)
               self.assertEqual(target.read_text(encoding="utf-8"), "Bản cũ")
               self.assertEqual(list(root.glob(".report-*.tmp")), [])


   if __name__ == "__main__":
       unittest.main()
   ```

   Mock chặn đúng bước công bố nên không đụng đến bản cũ. Khối `finally` của hàm phải dọn tệp tạm nhưng không thay đối tượng lỗi gốc, vì đó là thông tin chẩn đoán chính.

4. Trình tự là đọc và giải mã đầu vào → đếm dòng có `line.strip()` khác rỗng → tạo thư mục đầu ra theo hợp đồng → dựng toàn bộ nội dung → ghi và đóng tệp tạm cùng thư mục → `os.replace()` → thông báo thành công. Tách ranh giới lỗi đọc, tạo thư mục và công bố để log biết thao tác nào thất bại. Không xóa bản cũ trước `replace` và không coi đây là cam kết bền vững sau mất điện.

   | Ca độc lập | Mã thoát và thông báo | Bản cũ | Log hạn chế truy cập |
   | --- | --- | --- | --- |
   | Thành công | `0`, thông báo đã xuất sau khi `replace` trả về | Thay bằng `Số dòng không rỗng: 2` kèm xuống dòng | Định danh tác vụ và trạng thái thành công; không cần log nội dung đầu vào |
   | Thiếu đầu vào | `2`, báo thiếu đầu vào; không thông báo đã xuất | Giữ nguyên, chưa bắt đầu ghi đầu ra | Thao tác đọc, định danh nguồn và `ENOENT` |
   | `mkdir()` bị từ chối quyền | `3`, báo lỗi quyền tạo thư mục | Giữ nguyên | Thao tác tạo thư mục, định danh đích và `EACCES` hoặc mã thực tế |
   | `replace()` lỗi `ENOSPC` | `5`, báo lỗi lưu trữ | Giữ nguyên trong mô phỏng lỗi trước thay thế; dọn tệp tạm | Thao tác công bố và `ENOSPC`, giữ nguyên nguyên nhân |
   | `ENOSPC` kèm dọn tạm lỗi `EACCES` | `5` do lỗi công bố; cảnh báo dọn tạm không thay lỗi chính | Giữ nguyên trong ca mô phỏng; tệp tạm có thể còn lại | Lỗi chính `ENOSPC` và cảnh báo riêng `EACCES` cho cơ chế dọn đúng phạm vi sở hữu |

   Hai ca `ENOSPC` mô phỏng `replace` thất bại trước khi thay tên, không chứng minh mọi lỗi của lưu trữ mạng đều cho biết chắc trạng thái cuối. Khi gặp kết quả không xác định trên hệ thống thật, cần đối soát trước khi chạy lại. Các ca là độc lập; riêng `mkdir()` có thể bị từ chối ngay cả với thư mục đã có nếu không thể đi qua đường dẫn cha. `EROFS` hay lỗi hệ thống khác sẽ theo mã `5`, không bị gộp vào lỗi quyền `3` chỉ vì cùng liên quan đến ghi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `path.exists()` trả về đúng không bảo đảm `path.read_text()` thành công ngay sau đó?
2. `FileNotFoundError` có luôn chứng minh rằng chỉ thiếu thành phần cuối của đường dẫn không?
3. Quyền `x` trên thư mục POSIX khác quyền `r` như thế nào khi đọc một tệp đã biết tên?
4. Vì sao `except OSError` không xử lý được mọi lỗi đọc văn bản, và vì sao thứ tự các nhánh `except` quan trọng?
5. `os.replace()` thành công có bảo đảm dữ liệu sống sót sau mất điện và không bị tiến trình khác ghi đè không?
6. Vì sao `PermissionError` trong dịch vụ lưu tệp không nhất thiết tương ứng HTTP 403 cho người gọi API?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Đối tượng có thể bị xóa, thay thế hoặc đổi quyền giữa hai lời gọi. Ngoài TOCTOU, tồn tại không chứng minh có quyền đọc hoặc dữ liệu giải mã được; phải bắt lỗi tại thao tác thực tế.
2. Không. Thiếu bất kỳ thư mục cha cần thiết nào hoặc liên kết tượng trưng trỏ tới đích không còn tồn tại cũng có thể gây lỗi này, nên chính sách mặc định phải xét toàn bộ ý nghĩa “không tìm thấy”.
3. `x` cho phép tìm kiếm/đi qua thư mục để truy cập mục theo tên; `r` cho phép đọc danh sách tên. Đọc tệp đã biết tên cần quyền đi qua các thư mục cha và quyền đọc tệp, không nhất thiết cần liệt kê tất cả thư mục cha.
4. Lỗi giải mã như `UnicodeDecodeError` thuộc `UnicodeError`, không phải `OSError`. Trong họ `OSError`, nhánh lớp cha đặt trước sẽ bắt cả lớp con, nên phải đặt các lỗi cụ thể trước để giữ đúng chính sách phản hồi.
5. Không. Thay thế tên nguyên tử khác độ bền lưu trữ và khác điều phối nhiều bên ghi; độ bền cần thiết kế đồng bộ phù hợp nền tảng, còn mất cập nhật cần cơ chế phối hợp riêng.
6. Đó có thể là tài khoản dịch vụ không có quyền ghi kho lưu trữ, tức lỗi cấu hình nội bộ. HTTP 403 nói về quyền của người gọi đối với tài nguyên nghiệp vụ; phải ánh xạ theo ngữ cảnh, không theo lớp ngoại lệ hệ thống tệp đơn thuần.

</details>

## Checklist trước khi xuất bản

- [ ] Quy định rõ gốc của đường dẫn tương đối; kiểm tra dưới thư mục làm việc và danh tính triển khai thực tế.
- [ ] Phân loại tệp bắt buộc và tùy chọn; chỉ dùng mặc định cho những trường hợp thiếu được hợp đồng chấp nhận.
- [ ] Bắt lỗi tại thao tác đọc/ghi, đặt lớp ngoại lệ cụ thể trước `OSError` và không dựa vào chuỗi thông báo hệ điều hành.
- [ ] Kiểm thử thiếu thư mục cha, thành phần cha là tệp, đầu vào là thư mục và lỗi giải mã UTF-8.
- [ ] Xác nhận chính sách tạo mới hay thay thế; kiểm thử rằng xung đột tạo mới không làm đổi bản cũ.
- [ ] Với ghi thay thế, đóng tệp tạm cùng thư mục trước `os.replace()` và chỉ báo thành công sau khi công bố xong.
- [ ] Mô phỏng lỗi ghi/công bố và lỗi dọn tạm; xác nhận lỗi chính không bị che, không làm đầy ổ đĩa thật.
- [ ] Xác minh quyền theo tài khoản ứng dụng và volume; không tự nâng đặc quyền hoặc mở quyền toàn cục khi bắt lỗi.
- [ ] Kiểm tra log có thao tác, định danh tác vụ và mã lỗi cần thiết, nhưng không lộ nội dung bí mật hay đường dẫn nội bộ cho khách API.
- [ ] Ghi rõ có hay không retry, điều kiện và giới hạn; không quảng bá thay thế nguyên tử như giao dịch nhiều tệp hoặc cam kết bền vững sau mất điện.

## Kết luận

Xử lý lỗi hệ thống tệp tốt bắt đầu từ hợp đồng rõ ràng: tệp nào bắt buộc, thư mục nào được tự tạo, khi nào cho phép ghi đè và tài khoản nào có quyền thực hiện. Sau đó, thực hiện thao tác trong phạm vi `try` hẹp, bắt ngoại lệ cụ thể trước `OSError`, giữ nguyên nguyên nhân và chỉ phục hồi khi có chính sách thực sự.

Ba điều không nên đánh đồng là: tồn tại với truy cập được, truy cập được với đúng nội dung, và ghi xong ở cấp chương trình với dữ liệu đã bền vững trên lưu trữ. Phân biệt được chúng giúp ứng dụng Python không chỉ chạy ở máy phát triển mà còn thất bại có kiểm soát khi triển khai.

## Tài liệu tham khảo

- [Python — Built-in Exceptions: OS exceptions](https://docs.python.org/3/library/exceptions.html#os-exceptions): Tra cứu quan hệ kế thừa, thuộc tính của `OSError` và các lớp lỗi hệ thống tệp cụ thể.
- [Python — pathlib](https://docs.python.org/3/library/pathlib.html): Tra cứu thao tác đọc/ghi, `resolve()`, `stat()`, `mkdir()` và các lưu ý phụ thuộc phiên bản của hàm kiểm tra đường dẫn.
- [Python — os](https://docs.python.org/3/library/os.html): Tra cứu hợp đồng của `os.replace()`, cảnh báo khi dùng `os.access()` và giới hạn phụ thuộc nền tảng.
- [Python — tempfile](https://docs.python.org/3/library/tempfile.html): Tra cứu tạo tệp/thư mục tạm, `NamedTemporaryFile` và cách quản lý vòng đời tệp tạm.
- [Python — unittest.mock](https://docs.python.org/3/library/unittest.mock.html): Tra cứu `patch`, `side_effect` và nguyên tắc patch tại nơi đối tượng được sử dụng để kiểm thử các nhánh lỗi an toàn.
