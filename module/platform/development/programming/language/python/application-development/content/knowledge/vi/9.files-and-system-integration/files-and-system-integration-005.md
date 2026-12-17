# Tệp tạm, thư mục làm việc và ghi tệp theo cách giảm nguy cơ hỏng dữ liệu

> **Trọng tâm bài học:** Quản lý đường dẫn và vòng đời tài nguyên tạm để chỉ công bố tệp kết quả khi nội dung đã hoàn chỉnh. **Nguyên tắc cốt lõi:** Ghi bản mới vào tệp tạm cùng thư mục rồi thay thế tên đích; phân biệt tính nguyên tử của bước công bố với độ bền sau sự cố và việc phối hợp nhiều người ghi.

## Mục tiêu học tập

- Phân biệt thư mục làm việc, thư mục tài nguyên, thư mục dữ liệu lâu dài và thư mục tạm của công việc.
- Chọn API `tempfile` phù hợp và xác định thành phần chịu trách nhiệm đóng, xóa từng tài nguyên.
- Áp dụng quy trình ghi tệp tạm cùng thư mục, `flush()`, `os.fsync()` và `os.replace()` để giảm nguy cơ công bố nội dung dở dang.
- Phân tích giới hạn của thay thế nguyên tử đối với mất điện, quyền truy cập, liên kết tượng trưng và nhiều người ghi.
- Thiết kế kiểm thử lỗi trước và sau bước công bố, với tiêu chí rõ về bản cũ, tệp tạm và lỗi trả cho người gọi.

## 1. Vì sao thao tác tệp đơn giản vẫn có thể làm mất dữ liệu?

Một công cụ dòng lệnh xuất báo cáo, một dịch vụ web cập nhật cấu hình và một tác vụ nền tạo tệp kết quả đều có cùng vấn đề: dữ liệu phải được đặt đúng chỗ và người đọc không được nhìn thấy một bản ghi dở dang. Chỉ dùng `with` để quản lý việc mở và đóng tệp chưa giải quyết được toàn bộ vấn đề này.

Trong xây dựng ứng dụng Python, cần phân biệt ba câu hỏi:

- **Đường dẫn có trỏ đúng nơi không?** Điều này liên quan đến thư mục làm việc, thư mục dữ liệu và cách diễn giải tham số đầu vào.
- **Nếu quá trình ghi bị gián đoạn, tệp chính có còn dùng được không?** Điều này liên quan đến tệp tạm và thay thế tên tệp.
- **Nếu máy mất điện hoặc có nhiều tiến trình cùng ghi, kết quả có còn đúng không?** Điều này cần thêm cơ chế đồng bộ xuống thiết bị lưu trữ và kiểm soát truy cập đồng thời.

Bài học sử dụng thư viện chuẩn Python. Các ví dụ hướng đến tệp văn bản UTF-8 và JSON do ứng dụng quản lý trong một thư mục tin cậy. Không nên coi chúng là cơ chế giao dịch thay thế cho cơ sở dữ liệu hoặc là biện pháp cách ly người dùng không tin cậy.

Xét cách cập nhật cấu hình sau:

```python
from pathlib import Path

config_path = Path("state/config.json")
with config_path.open("w", encoding="utf-8") as stream:
    stream.write('{"enabled": true}\n')
```

Đoạn mã đóng tệp đúng cách khi ra khỏi khối `with`, nhưng có hai điểm quan trọng:

1. `state/config.json` được tính từ **thư mục làm việc hiện tại của tiến trình**, không nhất thiết từ thư mục chứa mã nguồn.
2. Khi mở một tệp đã tồn tại bằng chế độ `"w"`, nội dung cũ bị cắt ngắn ngay khi mở thành công. Nếu hết dung lượng, tiến trình bị dừng hoặc có lỗi trong lúc ghi, tệp chính có thể rỗng hoặc chỉ chứa một phần JSON.

Ngược lại, một mẫu cập nhật ít rủi ro hơn là:

```mermaid
flowchart TD
    A["Xác định đường dẫn đích và thư mục cha tin cậy"] --> B["Kiểm tra và tạo nội dung mới trong bộ nhớ"]
    B --> C["Tạo tệp tạm cùng thư mục với tệp đích"]
    C --> D["Ghi, flush, fsync theo yêu cầu và đóng tệp tạm"]
    D --> E{"Các bước chuẩn bị thành công?"}
    E -->|Có| F["Công bố bằng os.replace"]
    E -->|Không| G["Cố dọn tệp tạm, giữ bản cũ và trả lỗi"]
    F --> H["Tên đích trỏ đến bản mới hoàn chỉnh"]
```

Sơ đồ thể hiện nhánh lỗi trong giai đoạn chuẩn bị. Bản thân `os.replace()` cũng có thể báo lỗi; hàm ở phần 4 xử lý việc dọn tệp tạm và truyền lỗi thay vì tự xóa bản cũ để thử lại.

Trước bước thay thế, tệp chính vẫn là bản cũ. Sau khi thay thế thành công trên hệ thống tệp hỗ trợ đổi tên nguyên tử, tên tệp chính trỏ đến bản mới đã ghi xong. Nếu lần ghi đầu tiên chưa có bản cũ, người đọc có thể gặp trạng thái “chưa có tệp” trước khi bản mới xuất hiện.

Mẫu này không có nghĩa là mọi yêu cầu an toàn dữ liệu đã được giải quyết. Tính nguyên tử của việc đổi tên, độ bền sau sự cố nguồn điện và tính đúng đắn khi nhiều người ghi là ba thuộc tính riêng biệt.

## 2. Quản lý thư mục làm việc và đường dẫn rõ ràng

### Thư mục làm việc không phải thư mục mã nguồn

`Path.cwd()` trả về thư mục làm việc hiện tại của tiến trình. Một đường dẫn tương đối được diễn giải theo thư mục này vào lúc thao tác tệp diễn ra.

```python
from pathlib import Path

print("Thư mục làm việc:", Path.cwd())
print("Đường dẫn đang dùng:", Path("output/report.json").absolute())
```

Cùng một lệnh Python có thể chạy từ terminal của nhà phát triển, trình lập lịch, trình quản lý dịch vụ, bộ chạy kiểm thử hoặc một container. Những môi trường này không bắt buộc có cùng thư mục làm việc. Bởi vậy, mã chạy đúng khi gọi từ gốc kho mã vẫn có thể đọc nhầm tệp khi đưa lên máy chủ.

Đối với ứng dụng dòng lệnh, một quy ước dễ hiểu là:

- Đường dẫn tương đối do người dùng nhập được tính từ nơi họ gọi lệnh.
- Ứng dụng ghi nhận thư mục đó ngay ở điểm vào chương trình.
- Các hàm xử lý nhận đường dẫn đã được diễn giải, thay vì tự đoán vị trí lưu trữ.

```python
from pathlib import Path


def path_from_argument(raw_path: str, invocation_dir: Path) -> Path:
    path = Path(raw_path).expanduser()
    if path.is_absolute():
        return path
    return invocation_dir / path


invocation_dir = Path.cwd()
output_path = path_from_argument("output/report.json", invocation_dir)
```

Hàm trên làm rõ gốc của đường dẫn, nhưng không loại bỏ `..` hay ngăn liên kết tượng trưng. Nó phù hợp để diễn giải tham số của một CLI tin cậy, không phải để kiểm soát tên tệp do khách hàng gửi lên dịch vụ web.

### Phân biệt các loại thư mục của ứng dụng

| Loại dữ liệu | Vị trí nên được quyết định bởi | Đặc điểm |
|---|---|---|
| Tài nguyên đi kèm gói | Cấu trúc gói hoặc `importlib.resources` | Thường chỉ đọc; không mặc định là chỗ ghi được |
| Cấu hình và trạng thái lâu dài | Tham số, biến môi trường, cấu hình triển khai | Cần tồn tại sau khi tiến trình khởi động lại |
| Dữ liệu trung gian của một công việc | `tempfile` hoặc thư mục công việc riêng | Có vòng đời ngắn, cần dọn dẹp |
| Kết quả được công bố | Đường dẫn đầu ra được cấu hình rõ | Chỉ xuất hiện khi đã hoàn tất |

`Path(__file__).resolve().parent` có thể giúp tìm tệp nằm cạnh một script thông thường, nhưng không phải lựa chọn mặc định cho dữ liệu cần ghi. Mã đã cài đặt có thể nằm trong thư mục chỉ đọc; tài nguyên gói cũng không phải lúc nào là tệp thông thường trên đĩa.

Đối với dịch vụ WSGI hoặc ASGI, nên đọc thư mục dữ liệu từ cấu hình ngay khi khởi động, chuyển thành đường dẫn tuyệt đối và truyền vào thành phần cần dùng. Đừng để mỗi request tự tìm một thư mục `data` tương đối.

### Tránh thay đổi thư mục làm việc toàn cục

`os.chdir()` thay đổi trạng thái của cả tiến trình. Nếu một request đổi thư mục trong khi request khác đang mở tệp tương đối, kết quả có thể phụ thuộc vào thứ tự thực thi. Dùng `try/finally` để đổi về thư mục cũ cũng không loại bỏ khoảng thời gian tranh chấp đó.

Nếu chỉ cần một tiến trình con chạy trong thư mục riêng, truyền `cwd` khi tạo tiến trình con:

```python
import subprocess
import sys
from pathlib import Path

work_dir = Path("/srv/myapp/jobs/job-42")  # Ví dụ đường dẫn trên Linux.

result = subprocess.run(
    [sys.executable, "-c", "from pathlib import Path; print(Path.cwd())"],
    cwd=work_dir,
    check=True,
    capture_output=True,
    text=True,
)
print(result.stdout.strip())
```

Thư mục phải tồn tại trước khi gọi. Cách này không đổi thư mục làm việc của tiến trình cha. Đường dẫn ví dụ cần được thay bằng vị trí phù hợp với hệ điều hành và cách triển khai thực tế.

## 3. Chọn đúng công cụ tạo tệp và thư mục tạm

Không nên tự tạo tên như `/tmp/report.tmp` hoặc ghép thời gian hiện tại vào tên tệp rồi mở ghi. Tên có thể trùng giữa các công việc, và việc kiểm tra “chưa tồn tại” rồi mới mở tệp tạo ra khoảng tranh chấp.

`tempfile` cung cấp thao tác tạo tên khó đoán và tạo tệp độc quyền, thay vì tách việc kiểm tra với việc tạo tệp. Không dùng `tempfile.mktemp()`: API đó chỉ trả về tên, không tạo sẵn tệp để giữ chỗ an toàn.

| API | Khi phù hợp | Lưu ý vòng đời |
|---|---|---|
| `TemporaryFile()` | Cần đối tượng tệp trung gian, không cần tên để chuyển cho công cụ khác | Được dọn khi đóng theo cơ chế của API; không dựa vào một đường dẫn có thể mở lại |
| `NamedTemporaryFile()` | Cần cả tệp lẫn tên tệp | Mặc định có cơ chế tự xóa; cách mở lại khi còn mở khác nhau giữa nền tảng |
| `TemporaryDirectory()` | Một công việc tạo nhiều tệp liên quan | Dọn cả thư mục khi ra khỏi context bình thường |
| `mkstemp()` | Cần kiểm soát trực tiếp descriptor và tên tệp | Tự đóng descriptor và tự xóa tệp khi không còn cần |

### Một thư mục riêng cho mỗi công việc

```python
from pathlib import Path
from tempfile import TemporaryDirectory


with TemporaryDirectory(prefix="myapp-import-") as directory:
    work_dir = Path(directory)
    source_copy = work_dir / "input.txt"
    source_copy.write_text("du lieu trung gian\n", encoding="utf-8")

    normalized = source_copy.read_text(encoding="utf-8").strip().upper()
    print(normalized)

# Không tiếp tục dùng work_dir hoặc source_copy sau khối with.
```

Tên bên trong thư mục công việc có thể cố định khi chỉ công việc đó sở hữu thư mục. Nếu tạo nhiều thư mục con theo tên do người dùng nhập, vẫn phải kiểm soát đường dẫn; có thư mục tạm không tự động làm cho mọi tên đầu vào trở nên an toàn.

Trong web hoặc tác vụ nền, phải hoàn tất việc sử dụng trước khi rời context. Không trả về đường dẫn bên trong `TemporaryDirectory` rồi mới để một tác vụ khác đọc sau. Tương tự, nếu phản hồi HTTP đọc tệp theo kiểu streaming sau khi hàm xử lý trả về, không được xóa thư mục trước khi luồng phản hồi sử dụng xong tệp.

### Khi cần chuyển tên tệp cho thư viện hoặc chương trình khác

Một mẫu dễ dùng xuyên nền tảng là tạo tệp có tên, đóng nó rồi mới mở lại:

```python
from pathlib import Path
from tempfile import NamedTemporaryFile


temporary_path = None
try:
    with NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        suffix=".txt",
        delete=False,
    ) as stream:
        temporary_path = Path(stream.name)
        stream.write("noi dung cho cong cu khac\n")

    # Tệp đã đóng. Có thể chuyển temporary_path cho công cụ cần tên tệp.
    text = temporary_path.read_text(encoding="utf-8")
    print(text)
finally:
    if temporary_path is not None:
        try:
            temporary_path.unlink()
        except FileNotFoundError:
            pass
```

Với `delete=False`, trách nhiệm xóa thuộc về ứng dụng. Đóng trước khi mở lại tránh nhiều vướng mắc về chia sẻ tệp trên Windows. Nếu một công cụ khác vẫn giữ tệp mở, việc xóa vẫn có thể thất bại; cần đóng tài nguyên của công cụ đó trước khi dọn dẹp.

Khối `with` hoặc `finally` giúp dọn trong các đường thoát thông thường và khi có ngoại lệ được xử lý qua Python. Không có bảo đảm mã dọn dẹp được chạy nếu tiến trình bị kết thúc cưỡng bức hoặc máy mất điện. Với hệ thống chạy lâu dài, có thể cần chính sách thu gom tệp tạm bị bỏ lại, nhưng phải phân biệt được tệp cũ với tệp của công việc còn chạy.

Ngoài ra, tệp đã xóa không đồng nghĩa với dữ liệu đã bị xóa an toàn khỏi thiết bị lưu trữ. Không ghi bí mật vào tệp tạm nếu chưa có chính sách phù hợp cho vị trí lưu, quyền truy cập và vòng đời dữ liệu.

## 4. Ghi bản mới rồi thay thế tệp đích

### Tại sao tệp tạm phải ở cùng thư mục với tệp đích?

Thư mục tạm mặc định và thư mục kết quả có thể nằm trên hai hệ thống tệp khác nhau. Khi đó, đổi tên qua ranh giới hệ thống tệp có thể thất bại. Một thao tác “di chuyển” bằng cách sao chép nội dung rồi xóa nguồn cũng không cung cấp cùng đặc tính nguyên tử.

Để cập nhật một tệp đích, tạo tệp tạm bằng `dir=destination.parent`. Như vậy, tệp tạm và tệp đích nằm trong cùng thư mục, phù hợp cho bước thay thế bằng `os.replace()`.

Không sửa lỗi đổi tên bằng cách:

```python
# Không dùng làm phương án thay thế an toàn:
# destination.unlink()
# temporary_path.rename(destination)
```

Giữa hai thao tác, tệp đích biến mất. Nếu bước thứ hai lỗi, bản cũ cũng đã bị xóa. Với cùng lý do, không tự chuyển sang mở `destination` bằng `"w"` khi `os.replace()` thất bại.

### Hàm ghi văn bản theo mẫu thay thế nguyên tử

Đặt đoạn mã sau trong `safe_export.py`. Hàm yêu cầu đường dẫn tuyệt đối và thư mục cha đã tồn tại. Việc tạo cây thư mục là quyết định của điểm vào ứng dụng, không phải tác dụng phụ ngầm của hàm ghi.

```python
import logging
import os
import tempfile
from pathlib import Path


logger = logging.getLogger(__name__)


def atomic_write_text(destination: Path, content: str) -> None:
    """Ghi bản mới rồi thay thế tên tệp; không khóa các người ghi khác."""
    destination = Path(destination)
    if not destination.is_absolute():
        raise ValueError("destination phải là đường dẫn tuyệt đối")

    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            prefix=".myapp-write-",
            suffix=".tmp",
            dir=destination.parent,
            delete=False,
        ) as stream:
            temporary_path = Path(stream.name)
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())

        # Đóng tệp tạm trước khi thay thế, đặc biệt quan trọng trên Windows.
        os.replace(temporary_path, destination)
    except BaseException:
        # Chỉ bắt rộng để dọn tài nguyên rồi ném lại cả ngoại lệ gốc.
        if temporary_path is not None:
            try:
                temporary_path.unlink()
            except FileNotFoundError:
                pass
            except OSError:
                logger.warning(
                    "Không dọn được tệp tạm: %s",
                    temporary_path,
                    exc_info=True,
                )
        raise
```

Luồng xử lý có các đặc điểm sau:

1. Tệp tạm được tạo độc quyền, không dùng tên chung cho mọi request.
2. `encoding="utf-8"` làm rõ cách mã hóa; `newline="\n"` giữ quy ước xuống dòng LF cho văn bản được ghi.
3. `flush()` đẩy bộ đệm của Python xuống lớp bên dưới trước khi gọi `os.fsync()`.
4. `os.fsync()` yêu cầu đồng bộ nội dung của tệp đang mở xuống thiết bị lưu trữ theo khả năng và cam kết của hệ điều hành, hệ thống tệp và thiết bị.
5. Context manager đóng tệp trước khi đổi tên. Nếu ghi, đồng bộ hoặc đóng tệp thất bại, chưa có bước chủ động thay thế tệp đích.
6. `os.replace()` thay thế tệp đích nếu thao tác được phép. Trên hệ thống tệp hỗ trợ đổi tên nguyên tử, người đọc mở theo tên đích không thấy bản đang ghi dở.
7. Khi có lỗi, hàm cố dọn tệp tạm và ném lại lỗi gốc. Nếu dọn cũng lỗi, cảnh báo không che khuất lỗi gây thất bại ban đầu.

Việc bắt `BaseException` ở đây chỉ phục vụ dọn dẹp, sau đó luôn `raise` lại. Không dùng mẫu bắt rộng này để nuốt lỗi hoặc tiếp tục báo ghi thành công.

Hàm không trả về đường dẫn tệp tạm. Khi thành công, tên tệp tạm đã được chuyển thành tên đích, không còn một bản sao tạm cần xóa bằng tên cũ. Nếu tiến trình chết trước bước thay thế, có thể còn tệp `.myapp-write-*.tmp` để cơ chế thu gom xử lý sau.

### Những điều hàm không tự bảo đảm

- Không tự tạo thư mục cha, không tự quyết định ai có quyền ghi vào đó.
- Không giữ nguyên quyền, chủ sở hữu, ACL, thuộc tính mở rộng hoặc metadata khác của tệp đích cũ. Tệp đích sau thay thế là tệp tạm vừa được tạo.
- Không ngăn hai người ghi ghi đè kết quả của nhau.
- Không cam kết một lần cập nhật nhiều tệp là một giao dịch.
- Không đồng bộ mục tên trong thư mục cha sau bước thay thế.
- Không chống việc một người khác có quyền sửa thư mục thay đổi cấu trúc đường dẫn trong lúc hàm chạy.

Trên hệ thống POSIX, tệp tạm do `tempfile` tạo thường có quyền truy cập hạn chế cho tài khoản tạo tệp. Đây là lựa chọn tốt cho tính riêng tư nhưng có thể khiến một tiến trình khác không đọc được kết quả sau thay thế. Nếu kết quả phải được chia sẻ, phải thiết kế quyền truy cập có chủ đích; không mặc định metadata của bản cũ sẽ được giữ lại.

## 5. Phân biệt nguyên tử, bền vững và khả năng phục hồi

### Đổi tên nguyên tử là về những gì người đọc nhìn thấy

Trên hệ thống tệp đáp ứng cam kết đổi tên nguyên tử, một người đọc mở tên tệp chính sẽ mở bản cũ hoặc bản mới, thay vì một nửa của mỗi bản. Một người đọc đã mở tệp cũ có thể tiếp tục đọc đối tượng tệp cũ sau khi tên đã được thay thế; việc thay tên không bắt mọi handle đang mở chuyển sang dữ liệu mới.

Trên Windows, quyền chia sẻ của handle đang mở có thể ngăn việc thay thế và gây lỗi. Đừng bỏ qua `PermissionError` hay xóa bản cũ để cố vượt qua lỗi đó. Hãy kiểm tra vòng đời của các handle, quyền thư mục và cách tiến trình đọc chia sẻ tệp.

Đối với ổ mạng, volume gắn từ xa hoặc lớp lưu trữ đặc biệt, cần xác minh cam kết của nền tảng triển khai. Không suy từ việc tên hàm là `replace` sang kết luận rằng mọi hệ thống lưu trữ đều có cùng hành vi.

### Độ bền sau mất điện cần xét cả thư mục cha

`stream.flush()` không tương đương với `os.fsync()`. Đóng tệp cũng không tự tạo ra một cam kết đầy đủ rằng một lần cập nhật sẽ sống sót sau mọi sự cố nguồn điện.

Mẫu trong phần trước đã đồng bộ tệp tạm trước khi thay thế. Trên các hệ thống POSIX có hỗ trợ đồng bộ thư mục, khi cần cam kết mạnh hơn còn phải đồng bộ thư mục cha sau bước thay thế, để yêu cầu ghi bền thay đổi tên tệp:

```python
import os
from pathlib import Path


def fsync_directory_posix(directory: Path) -> None:
    if os.name != "posix":
        raise NotImplementedError("Ví dụ này chỉ dành cho POSIX")

    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
    descriptor = os.open(directory, flags)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


# Sau atomic_write_text(output_path, content):
# fsync_directory_posix(output_path.parent)
```

Không phải mọi hệ thống tệp POSIX đều chấp nhận đồng bộ descriptor thư mục. Nếu độ bền là yêu cầu bắt buộc, lỗi ở bước này cần được báo rõ và kiểm chứng trên đúng môi trường triển khai. Không nên bắt lỗi rồi vẫn tuyên bố đã ghi bền.

Có một chi tiết vận hành quan trọng: nếu `os.replace()` đã thành công nhưng đồng bộ thư mục thất bại, bản mới có thể đã nhìn thấy được. Báo lỗi lúc này không có nghĩa bản cũ còn nguyên hoặc thay đổi đã được hoàn tác. Khi kết quả cam kết không chắc chắn, cần kiểm tra trạng thái và thiết kế lần thử lại không gây tác dụng phụ lặp.

Đoạn đồng bộ thư mục trên cũng không phải giải pháp đầy đủ cho trường hợp vừa tạo một chuỗi thư mục cha mới và muốn toàn bộ chuỗi đó bền sau sự cố. Cách tổ chức thư mục dữ liệu nên được thiết lập và kiểm chứng riêng khi khởi tạo ứng dụng.

### Thay thế không phải sao lưu

Nếu nội dung mới sai về nghiệp vụ nhưng vẫn là JSON hợp lệ, `os.replace()` vẫn thay bản cũ bằng bản sai. Muốn phục hồi sau lỗi người dùng hoặc lỗi chương trình, cần bản sao lưu, phiên bản dữ liệu hoặc lưu trữ có lịch sử. Tệp tạm chỉ bảo vệ giai đoạn đang ghi, không giữ lại lịch sử các bản đã công bố.

## 6. Sản phẩm mẫu: công cụ xuất báo cáo JSON hoàn chỉnh

**Bối cảnh và đầu vào:** Một CLI chạy trong thư mục do người dùng chọn, đọc `records.json` gồm hai bản ghi và cập nhật `output/report.json`. Thư mục chạy và cây thư mục đầu ra thuộc tài khoản ứng dụng, không có bên không tin cậy sửa đường dẫn; chỉ một công việc công bố vào tên báo cáo này tại một thời điểm. Ví dụ dưới đây đọc danh sách JSON và tạo báo cáo chứa số phần tử cùng các bản ghi. Nó minh họa ba ranh giới:

- Diễn giải đường dẫn ở điểm vào chương trình.
- Đọc, kiểm tra và tuần tự hóa dữ liệu **trước** khi bắt đầu thay tệp đích.
- Chỉ công bố bản kết quả sau khi ghi xong.

Nối đoạn mã sau vào cùng `safe_export.py` đã có `atomic_write_text` ở phần trước:

```python
import argparse
import json


def path_from_argument(raw_path: str, invocation_dir: Path) -> Path:
    path = Path(raw_path).expanduser()
    return path if path.is_absolute() else invocation_dir / path


def main() -> None:
    parser = argparse.ArgumentParser(description="Xuất báo cáo JSON")
    parser.add_argument("source", help="Tệp JSON đầu vào chứa một danh sách")
    parser.add_argument("--output", required=True, help="Tệp báo cáo đầu ra")
    args = parser.parse_args()

    invocation_dir = Path.cwd()
    source_path = path_from_argument(args.source, invocation_dir)
    output_path = path_from_argument(args.output, invocation_dir)

    records = json.loads(source_path.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        parser.error("Dữ liệu đầu vào phải là một danh sách JSON")

    report = {"count": len(records), "records": records}
    content = json.dumps(
        report,
        ensure_ascii=False,
        indent=2,
        allow_nan=False,
    ) + "\n"

    # Quyết định rõ ràng của CLI: cho phép tạo thư mục kết quả.
    output_path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(output_path, content)
    print(f"Đã ghi báo cáo: {output_path}")


if __name__ == "__main__":
    main()
```

Với tệp `records.json` chứa:

```json
[
  {"id": 1, "name": "Bản ghi A"},
  {"id": 2, "name": "Bản ghi B"}
]
```

Cách gọi minh họa:

```bash
python safe_export.py records.json --output output/report.json
```

**Sản phẩm đầu ra:** Ghép hàm `atomic_write_text` ở phần 4 và phần CLI trên thành một tệp `safe_export.py`. Với dữ liệu và lệnh gọi đã cho, `output/report.json` có nội dung sau, kèm ký tự xuống dòng cuối tệp:

```json
{
  "count": 2,
  "records": [
    {
      "id": 1,
      "name": "Bản ghi A"
    },
    {
      "id": 2,
      "name": "Bản ghi B"
    }
  ]
}
```

**Phân tích thiết kế:**

1. **Diễn giải đường dẫn tại điểm vào:** Chụp `Path.cwd()` một lần, tính đường dẫn đầu vào và đầu ra theo cùng quy ước, không dùng `os.chdir()`. CLI có hành vi dự đoán được dù mã nguồn nằm ở nơi khác.
2. **Xác thực trước khi công bố:** Kiểm tra danh sách và tuần tự hóa bằng `allow_nan=False` trước khi gọi hàm ghi. Lỗi dữ liệu không cắt ngắn báo cáo đang dùng.
3. **Tách chính sách khỏi cơ chế:** CLI quyết định cho phép tạo thư mục cha; hàm ghi chỉ chịu trách nhiệm tạo tệp tạm, đồng bộ và thay tên. Hàm có thể được dùng lại trong worker với chính sách thư mục khác.
4. **Công bố một bản hoàn chỉnh:** Tệp tạm ở cạnh đích và được đóng trước `os.replace()`, tránh đổi tên khác hệ thống tệp và giảm vấn đề mở lại trên Windows. Lỗi I/O vẫn truyền ra; đây không phải giao dịch đa tệp hay cơ chế khóa.

**Nhánh ngoại lệ và trường hợp biên:** Nếu `records.json` chứa `{ "id": 1 }`, CLI báo lỗi vì đầu vào không phải danh sách và chưa gọi hàm ghi. Nếu JSON không hợp lệ hoặc không thể được tuần tự hóa theo lựa chọn `allow_nan=False`, chương trình cũng lỗi trước khi thay tệp đích; bản báo cáo cũ chưa bị thay thế. Với đầu vào `[]`, chương trình xuất `{ "count": 0, "records": [] }` theo cùng định dạng thụt dòng, không coi danh sách rỗng là lỗi. Nếu thiếu quyền thay thế, CLI không in thông báo thành công; hàm cố xóa tệp tạm và truyền lỗi quyền truy cập.

Ví dụ đọc và tuần tự hóa toàn bộ dữ liệu trong bộ nhớ, phù hợp với đầu vào vừa phải. Với báo cáo lớn, có thể ghi từng phần vào tệp tạm, nhưng vẫn giữ nguyên nguyên tắc: hoàn tất mọi phần, đóng hoặc đồng bộ theo yêu cầu rồi mới công bố tên đích. Không chuyển sang ghi trực tiếp tệp chính chỉ vì cần xử lý theo luồng.

Trong dịch vụ web hoặc worker nền, có thể tái sử dụng hàm ghi, nhưng đường dẫn đầu ra nên do ứng dụng sinh từ mã công việc hợp lệ trong thư mục dữ liệu đã cấu hình. Các thao tác ghi và `fsync()` là I/O chặn; ứng dụng ASGI cần bố trí chúng ở nơi không chặn vòng lặp sự kiện, chẳng hạn bộ thực thi I/O thích hợp hoặc một worker nền. Đổi sang hàm `async def` không tự làm thao tác tệp thông thường trở thành bất đồng bộ.

## 7. Nhiều người ghi và đường dẫn không tin cậy

### Thay thế nguyên tử không ngăn mất cập nhật

Giả sử một tệp lưu bộ đếm đang là `10`:

| Bước | Worker A | Worker B |
|---|---|---|
| 1 | Đọc `10` | |
| 2 | | Đọc `10` |
| 3 | Ghi và thay thế bằng `11` | |
| 4 | | Ghi và thay thế bằng `11` |

Không có JSON bị cắt giữa chừng, nhưng hai lần tăng chỉ cho kết quả `11` thay vì `12`. Nguyên tử ở bước thay tên không bao phủ cả chuỗi đọc, tính toán và ghi.

Các hướng giải quyết tùy yêu cầu:

- Chỉ một thành phần được quyền ghi; các thành phần khác gửi yêu cầu qua hàng đợi nội bộ.
- Khóa toàn bộ vùng đọc–sửa–ghi bằng cơ chế phù hợp với phạm vi chia sẻ. Khóa giữa các luồng không bảo vệ nhiều tiến trình; khóa trên một máy không tự bảo vệ nhiều máy.
- Dùng SQLite hoặc hệ quản trị cơ sở dữ liệu với giao dịch khi trạng thái cần cập nhật đồng thời và có ràng buộc nghiệp vụ.
- Tạo một tệp kết quả riêng theo mã công việc thay vì nhiều công việc ghi vào cùng tên, nếu mô hình dữ liệu cho phép.

Nếu triển khai khóa tệp, không nên mặc định khóa chính tệp đích rồi thay thế tên đó là đủ: khóa có thể gắn với đối tượng tệp cũ, trong khi tên đích đã trỏ sang đối tượng mới. Cần một giao thức khóa thống nhất, thường dùng một đối tượng khóa ổn định riêng và mọi người ghi đều phải tuân thủ.

Tương tự, mở ở chế độ `"a"` không tự biến nhiều lần `write()` thành một bản ghi nghiệp vụ nguyên tử trên mọi nền tảng. Không dùng append như một thay thế chung cho khóa hoặc giao dịch.

### Không dùng tên tệp từ HTTP làm đường dẫn trực tiếp

Mẫu sau không an toàn nếu `user_filename` do khách hàng điều khiển:

```python
# Không coi phép nối này là kiểm tra an toàn:
# destination = upload_root / user_filename
```

Giá trị chứa đường dẫn tuyệt đối hoặc `..` có thể trỏ ra ngoài thư mục dự kiến. Liên kết tượng trưng cũng có thể làm đường dẫn trỏ sang vị trí khác.

Ưu tiên thiết kế:

- Tên trên đĩa do máy chủ sinh, ví dụ mã công việc hoặc mã bản ghi hợp lệ; tên hiển thị gốc chỉ là metadata.
- Thư mục lưu do ứng dụng sở hữu, không cho người dùng khác tự tạo hoặc thay liên kết bên trong.
- Chỉ cho phép các hậu tố và loại dữ liệu thực sự cần thiết.
- Không xem việc gọi `Path.resolve()` và kiểm tra tiền tố chuỗi là cơ chế bảo vệ đầy đủ. Kiểm tra chuỗi có thể sai ranh giới thư mục, còn kiểm tra rồi mở vẫn có thể bị tranh chấp nếu thư mục bị bên khác thay đổi.

Khi tệp đích là liên kết tượng trưng, thao tác thay thế tên liên kết khác với mở đường dẫn đó để ghi vào đối tượng mà liên kết trỏ tới. Không để ứng dụng vô tình trộn hai ý nghĩa này. Nếu phải xử lý thư mục có đối tượng không tin cậy, cần thiết kế truy cập dựa trên khả năng của hệ điều hành và mô hình đe dọa cụ thể; hàm minh họa trong bài không giải quyết tình huống đó.

## 8. Kiểm tra theo tình huống lỗi, không chỉ đường chạy thành công

Một bài kiểm tra chỉ khẳng định “tệp mới đọc được” chưa đủ để chứng minh lợi ích của mẫu ghi này. Cần quan sát bản cũ, tệp tạm và kết quả mà người gọi nhận được tại các điểm thất bại.

| Tình huống | Kết quả cần kiểm tra |
|---|---|
| Ghi lần đầu, chưa có tệp đích | Chỉ sau khi thay thế thành công mới có tệp đích hoàn chỉnh |
| Đã có bản cũ, ghi thành công | Nội dung đích khớp chính xác bản mới, không nối đuôi bản cũ |
| Dữ liệu không tuần tự hóa được | Chưa bắt đầu ghi; tệp đích không đổi |
| Lỗi trong lúc ghi hoặc đồng bộ tệp tạm | Lỗi được truyền ra; chưa chủ động thay thế tệp đích; cố dọn tệp tạm |
| `os.replace()` báo lỗi quyền truy cập | Không báo thành công; không xóa bản cũ để thử lại bằng cách khác |
| Thư mục cha không tồn tại | Hàm ghi báo lỗi; chỉ điểm vào được phép quyết định tạo thư mục |
| Lỗi dọn tệp tạm sau lỗi ghi | Giữ được lỗi gốc, đồng thời có cảnh báo dọn dẹp |
| Hai công việc cùng ghi một tên | Xác định có chấp nhận “lần thay thế sau cùng thắng” hay phải bổ sung khóa |
| Khởi chạy CLI từ thư mục khác | Đường dẫn được diễn giải đúng theo quy ước của CLI |
| Tiến trình bị dừng trước bước công bố | Bản cũ không bị cắt ngắn bởi cơ chế ghi; có thể còn tệp tạm |

Có thể dùng `unittest.mock` để giả lập lỗi ghi, lỗi `fsync()` hoặc lỗi `os.replace()` trong kiểm thử đơn vị, và dùng thư mục tạm riêng cho từng kiểm thử. Không làm đầy ổ đĩa hoặc sửa quyền của thư mục hệ thống để thử lỗi trên máy đang phục vụ công việc thật.

Kiểm thử đơn vị với lỗi giả lập không chứng minh được hành vi khi mất điện. Các yêu cầu độ bền cao cần kiểm thử và đánh giá riêng trên hệ điều hành, hệ thống tệp và cấu hình lưu trữ thật. Trong nhật ký vận hành, nên phân biệt lỗi trước bước công bố với lỗi sau khi đã công bố nhưng chưa xác nhận độ bền.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| CLI chạy trong terminal đúng nhưng tác vụ định kỳ ghi nhầm `output/report.json` | Đường dẫn tương đối dựa vào CWD của tiến trình, không dựa vào nơi đặt script | Chụp `Path.cwd()` ở điểm vào CLI; dịch vụ nhận thư mục dữ liệu tuyệt đối từ cấu hình. Truyền đường dẫn đã diễn giải vào hàm ghi. |
| Báo cáo cũ rỗng sau khi có lỗi ghi | Mở đích bằng `"w"` cắt ngắn bản cũ trước khi biết lần ghi mới thành công | Sai: ghi trực tiếp tệp chính. Đúng: ghi xong tệp tạm cạnh đích, đóng rồi dùng `os.replace()`; không xóa đích trước khi thay. |
| Thay thế thành công ở máy phát triển nhưng báo lỗi khác hệ thống tệp trên máy chủ | Tệp tạm mặc định và thư mục kết quả nằm trên hai volume khác nhau | Truyền `dir=destination.parent` khi tạo tệp tạm; không dùng sao chép đè tệp chính làm phương án dự phòng được gọi là nguyên tử. |
| Worker nền hoặc HTTP streaming báo không tìm thấy tệp kết quả | Context `TemporaryDirectory` đã kết thúc trước khi bên tiêu thụ đọc xong | Chuyển quyền quản lý thư mục cho bên tiêu thụ và dọn sau khi dùng xong, hoặc công bố kết quả vào vùng lâu dài trước khi giao đường dẫn. |
| Tuyên bố báo cáo chắc chắn sống sót sau mất điện chỉ vì đã `flush()` | `flush()` chỉ đẩy bộ đệm Python; đồng bộ nội dung tệp và thay đổi tên thư mục là các yêu cầu riêng | Gọi `flush()` trước `os.fsync()`; nếu cần độ bền mạnh hơn, thiết kế đồng bộ thư mục cha trên hệ thống hỗ trợ và kiểm chứng nền tảng thật. Không coi lỗi sau công bố là đã hoàn tác. |
| JSON vẫn đọc được nhưng một lần tăng bộ đếm bị mất | Hai người ghi cùng đọc bản cũ; thay tên nguyên tử không bảo vệ chuỗi đọc–sửa–ghi | Dùng một người ghi, khóa toàn bộ chuỗi với phạm vi chia sẻ đúng, hoặc giao dịch cơ sở dữ liệu. Thêm `fsync()` không sửa tranh chấp này. |
| Tệp `.tmp` tích tụ, nhật ký chỉ còn lỗi dọn hoặc ứng dụng vẫn báo thành công | `delete=False` giao trách nhiệm xóa cho ứng dụng; lỗi dọn có thể che lỗi gốc nếu xử lý sai | Dọn trong nhánh thất bại, chỉ bỏ qua `FileNotFoundError`, ghi cảnh báo cho lỗi dọn khác và ném lại lỗi gốc. Chỉ báo thành công sau bước thay thế; thu gom tệp mồ côi theo chính sách không xóa công việc còn chạy. |

## Bài thực hành

### Bài 1. Cố định quy ước đường dẫn của CLI

Giả sử trên Linux, người dùng gọi CLI từ `/srv/jobs/run-42`, còn mã nguồn nằm ở `/opt/myapp/safe_export.py`. Hai tham số là `source="input/records.json"` và `output="output/report.json"`.

**Yêu cầu đầu ra:** Viết hai đường dẫn tuyệt đối mà CLI phải dùng theo quy ước của bài; viết đoạn mã nhận `invocation_dir` để diễn giải tham số và nêu vì sao không cần đổi thư mục làm việc toàn cục.

### Bài 2. Công bố CSV qua hai hệ thống tệp

Một worker đã tạo `report.csv` trong thư mục tạm mặc định `/tmp`, còn đích là `/mnt/reports/report.csv`. Hai thư mục nằm trên hai hệ thống tệp khác nhau. Đích đang chứa CSV cũ hợp lệ; nội dung mới là `id,total\n1,120\n`. `os.replace()` báo lỗi khác hệ thống tệp trên máy chủ.

**Yêu cầu đầu ra:** Viết cách gọi `atomic_write_text` với đường dẫn đích thích hợp, chỉ rõ tệp tạm phải nằm ở đâu và mô tả trạng thái bản cũ nếu ghi tệp tạm thất bại. Không dùng xóa bản cũ rồi di chuyển.

### Bài 3. Quyền sở hữu ZIP của tác vụ nền

Một endpoint tạo ZIP trong `TemporaryDirectory`, thoát context rồi mới đưa đường dẫn ZIP vào hàng đợi. Worker đọc sau khi request kết thúc và báo không tìm thấy tệp. Vùng `/srv/myapp/results` là thư mục lâu dài do ứng dụng sở hữu; mỗi công việc có một mã duy nhất do máy chủ sinh.

**Yêu cầu đầu ra:** Đề xuất một luồng bốn bước để worker luôn nhận tệp đã công bố hoàn chỉnh; chỉ rõ ai dọn tệp trung gian, ai dọn kết quả lâu dài và khi nào. Không dùng một thời gian chờ cố định để đoán worker đã đọc xong.

### Bài 4. Bảo toàn hai lần tăng bộ đếm

`state.json` chứa `{"count": 10}`. Hai worker A và B, chạy ở hai tiến trình trên cùng máy, cùng đọc `10`, cùng tính `11` rồi lần lượt gọi `atomic_write_text`.

**Yêu cầu đầu ra:** Ghi kết quả hiện tại và kết quả nghiệp vụ mong muốn; chọn một phương án phối hợp để đạt kết quả mong muốn, nêu phạm vi vùng được bảo vệ và giải thích vì sao chỉ thêm `fsync()` hoặc khóa luồng là chưa đủ.

### Bài 5. Kiểm thử lỗi đồng bộ mà không làm hỏng dữ liệu thật

Hàm ghi nằm trong module `safe_export`. Một thư mục kiểm thử riêng chứa `report.json` với nội dung chính xác `{"count": 1}\n`. Cần thay nội dung bằng `{"count": 2}\n`, nhưng giả lập `safe_export.os.fsync` ném `OSError("disk-sync")` trước bước công bố. Không giả lập lỗi dọn tệp trong bài này.

**Yêu cầu đầu ra:** Viết một kiểm thử bằng `unittest` và `unittest.mock`. Phải xác nhận bốn điều: ngoại lệ đến được người gọi, `os.replace()` chưa được gọi, bản cũ không đổi và không còn tệp `.myapp-write-*.tmp`. Dùng `TemporaryDirectory` thay vì thư mục hệ thống hoặc dữ liệu thật.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–5</summary>

**Bài 1.** Hai đường dẫn là `/srv/jobs/run-42/input/records.json` và `/srv/jobs/run-42/output/report.json`:

```python
from pathlib import Path


def interpret_argument(raw_path: str, invocation_dir: Path) -> Path:
    path = Path(raw_path).expanduser()
    return path if path.is_absolute() else invocation_dir / path


invocation_dir = Path("/srv/jobs/run-42")
source_path = interpret_argument("input/records.json", invocation_dir)
output_path = interpret_argument("output/report.json", invocation_dir)
```

Gốc đường dẫn đã được truyền tường minh nên không cần `os.chdir()`, tránh ảnh hưởng thao tác tương đối của các luồng khác. Vị trí mã nguồn không quyết định nơi người dùng muốn lấy hoặc lưu dữ liệu.

**Bài 2.** Với thư mục cha đã tồn tại và được cấp quyền phù hợp:

```python
from pathlib import Path
from safe_export import atomic_write_text


destination = Path("/mnt/reports/report.csv")
atomic_write_text(destination, "id,total\n1,120\n")
```

Hàm tạo tệp tạm ngay trong `/mnt/reports` nhờ `dir=destination.parent`. Việc ghi và đồng bộ diễn ra trên tệp tạm nên nếu bước đó lỗi, bản CSV cũ chưa bị hàm thay thế; hàm cố dọn tệp tạm rồi trả lỗi. Không sao chép đè hoặc xóa đích để vượt qua lỗi khác hệ thống tệp vì sẽ mất ranh giới công bố nguyên tử.

**Bài 3.** Một luồng hợp lệ là:

1. Endpoint hoặc bộ sinh báo cáo sở hữu thư mục tạm, hoàn tất ZIP và đóng mọi handle của công cụ nén trong vòng đời đó.
2. Chép **dữ liệu nhị phân** của ZIP vào tệp tạm có tên riêng trong `/srv/myapp/results`, hoàn tất ghi và đóng rồi thay thế sang tên do máy chủ sinh, chẳng hạn `job-42.zip`. Đây là bước công bố; không dùng hàm ghi văn bản để ghi ZIP.
3. Chỉ đưa đường dẫn kết quả lâu dài vào hàng đợi sau khi công bố thành công. Bên sinh lúc này có thể thoát context để dọn thư mục trung gian; worker không còn phụ thuộc vào nó.
4. Worker đọc hoặc gửi tệp đã công bố, rồi đánh dấu công việc hoàn tất. Thành phần quản lý kết quả chỉ xóa tệp khi bên tiêu thụ đã xác nhận dùng xong và chính sách lưu giữ cho phép; công việc lỗi còn cần quy tắc thử lại và thu gom riêng.

Như vậy, vòng đời tệp phụ thuộc xác nhận sử dụng thực tế, không phụ thuộc tốc độ request hoặc một khoảng `sleep` tùy ý. Nếu không muốn dùng vùng lâu dài, một phương án khác là giao trọn việc tạo và quản lý `TemporaryDirectory` cho worker đến hết quá trình gửi.

**Bài 4.** Kết quả hiện tại là `11`, trong khi hai lần tăng phải tạo ra `12`. Chọn một khóa liên tiến trình ổn định riêng mà cả A lẫn B bắt buộc dùng, giữ khóa từ trước lúc đọc `state.json` đến khi tính và thay thế xong, rồi mới nhả khóa. B đọc lại sau A sẽ thấy `11` để ghi `12`. Không chỉ khóa bước thay tên; không mặc định khóa chính đối tượng tệp sẽ bị thay thế là đủ. Khóa luồng không phối hợp hai tiến trình và `fsync()` không điều khiển thứ tự đọc–sửa–ghi. Có thể chọn một người ghi hoặc giao dịch cơ sở dữ liệu nếu cách đó dễ bảo đảm hơn.

**Bài 5.** Lưu kiểm thử bên cạnh module để `import safe_export` hoạt động:

```python
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from safe_export import atomic_write_text


class AtomicWriteFailureTests(unittest.TestCase):
    def test_fsync_failure_keeps_old_report(self):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            destination = root / "report.json"
            old_content = '{"count": 1}\n'
            destination.write_text(old_content, encoding="utf-8")

            with patch(
                "safe_export.os.fsync", side_effect=OSError("disk-sync")
            ), patch("safe_export.os.replace") as replace:
                with self.assertRaisesRegex(OSError, "disk-sync"):
                    atomic_write_text(destination, '{"count": 2}\n')
                replace.assert_not_called()

            self.assertEqual(
                destination.read_text(encoding="utf-8"), old_content
            )
            self.assertEqual(list(root.glob(".myapp-write-*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
```

Giả lập ở tên mà module đang dùng giúp chặn đúng bước đồng bộ. Bốn xác nhận kiểm tra ranh giới trước công bố và dọn dẹp trong điều kiện Python còn chạy bình thường; chúng không chứng minh độ bền khi máy mất điện hoặc khi tiến trình bị kết thúc cưỡng bức.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `Path(__file__).resolve().parent` thường không phải lựa chọn mặc định để ghi trạng thái ứng dụng đã cài đặt?
2. Khi một công cụ cần tên tệp để mở lại trên Windows, vì sao mẫu `NamedTemporaryFile(delete=False)` đóng trước khi bàn giao lại hữu ích? Ai phải xóa tệp?
3. Sau khi `os.replace()` thành công, người đọc đã mở bản cũ có bắt buộc chuyển sang đọc bản mới không?
4. Nếu thay tên đã thành công nhưng đồng bộ thư mục cha thất bại, có được báo rằng thay đổi đã hoàn tác không? Vì sao?
5. Vì sao `os.replace()` thành công vẫn chưa thay thế được nhu cầu sao lưu và kiểm tra tính đúng đắn nghiệp vụ?
6. Một dịch vụ ghép thư mục dữ liệu tin cậy với tên tệp do HTTP gửi lên. Có thể coi việc nối `Path` hoặc kiểm tra tiền tố chuỗi là cơ chế cách ly đầy đủ không?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án câu hỏi 1–6</summary>

1. **Vì vị trí mã không phải vùng dữ liệu được cấp quyền ghi.** Gói đã cài có thể ở nơi chỉ đọc và tài nguyên gói không luôn là tệp thông thường; thư mục trạng thái cần được cấu hình theo triển khai và tồn tại qua lần khởi động lại.
2. **Đóng trước khi mở lại giảm vướng mắc về chia sẻ handle.** `delete=False` giữ tên tệp sau khi đóng nhưng giao trách nhiệm xóa cho ứng dụng; chỉ dọn khi công cụ tiêu thụ đã đóng tài nguyên. Đây không phải bảo đảm rằng mọi công cụ đang giữ tệp mở đều cho phép xóa.
3. **Không.** Trên hệ thống cho phép thay thế khi handle còn mở, handle cũ có thể tiếp tục trỏ đến đối tượng tệp cũ; người đọc mở lại theo tên đích mới thấy bản đã công bố. Trên Windows, cách chia sẻ handle còn có thể khiến bước thay thế bị từ chối.
4. **Không được tuyên bố đã hoàn tác.** Tên đích có thể đã trỏ đến bản mới nhưng độ bền của thay đổi tên chưa được xác nhận. Cần báo trạng thái này rõ, kiểm tra thực tế và thiết kế thử lại phù hợp thay vì mặc định bản cũ còn nguyên.
5. **Vì nguyên tử chỉ bảo vệ ranh giới công bố, không bảo đảm ý nghĩa nội dung hay lưu lịch sử.** Một báo cáo JSON hợp lệ nhưng sai số liệu vẫn có thể thay bản đúng; kiểm tra nghiệp vụ phải xảy ra trước công bố, còn phục hồi cần bản sao hoặc phiên bản được giữ riêng.
6. **Không.** Tên tuyệt đối, `..`, ranh giới tiền tố sai hoặc liên kết tượng trưng có thể phá giả định vị trí. Ưu tiên tên lưu trữ do máy chủ sinh và thư mục do ứng dụng sở hữu; nếu bên không tin cậy có thể sửa cây thư mục thì còn phải thiết kế chống tranh chấp theo hệ điều hành.

</details>

## Checklist trước khi xuất bản

- [ ] Xác nhận quy ước của đường dẫn tương đối bằng một lần gọi CLI từ thư mục khác nơi đặt mã nguồn.
- [ ] Truyền đường dẫn tuyệt đối vào hàm ghi; thư mục cha tồn tại và quyền ghi thuộc đúng tài khoản dịch vụ.
- [ ] Mỗi công việc có tài nguyên tạm riêng được tạo bằng `tempfile`, không dùng tên tạm chung hay `mktemp()`.
- [ ] Tệp tạm dùng để cập nhật được tạo ngay trong thư mục cha của đích; không xóa bản cũ trước `os.replace()`.
- [ ] Kiểm tra dữ liệu và tuần tự hóa trước công bố; kiểm thử đầu vào rỗng và đầu vào sai định dạng với kết quả mong đợi rõ ràng.
- [ ] Thứ tự ghi, `flush()`, `os.fsync()` theo yêu cầu, đóng và thay thế đã được rà soát; nếu có yêu cầu bền tên thư mục thì đã kiểm chứng hỗ trợ trên môi trường thật.
- [ ] Giả lập ít nhất lỗi đồng bộ tệp tạm và lỗi thay thế: nhận được lỗi, không báo thành công, kiểm tra bản cũ và tài nguyên tạm.
- [ ] Xác định bên sở hữu việc dọn tệp và chỉ dọn sau khi worker, công cụ ngoài hoặc HTTP streaming đã dùng xong; có chính sách tệp mồ côi.
- [ ] Nếu nhiều tiến trình cùng ghi một tên, đã kiểm tra cơ chế một người ghi, khóa đúng toàn bộ vùng đọc–sửa–ghi hoặc giao dịch thay vì chỉ dựa vào thay tên nguyên tử.
- [ ] Rà soát tên do người dùng nhập, quyền thư mục và metadata sau thay thế; không coi đường dẫn đã nối là cách ly an toàn hay mặc định quyền bản cũ được giữ lại.

## Tổng kết

Một thiết kế tốt bắt đầu bằng đường dẫn rõ ràng, dùng tài nguyên tạm có chủ sở hữu và vòng đời xác định, rồi công bố một bản đã hoàn chỉnh. Sau đó mới bổ sung đúng cơ chế cho yêu cầu còn lại: độ bền, phối hợp nhiều người ghi và phục hồi dữ liệu.

## Tài liệu tham khảo

- [Python: tempfile — Generate temporary files and directories](https://docs.python.org/3/library/tempfile.html): Tra cứu vòng đời `TemporaryDirectory`, cơ chế xóa và mở lại `NamedTemporaryFile`, cùng tham số `dir` để chọn vị trí tệp tạm.
- [Python: os — Miscellaneous operating system interfaces](https://docs.python.org/3/library/os.html): Tra cứu cam kết và giới hạn của `os.replace()`, yêu cầu gọi `flush()` trước `os.fsync()`, cùng tác động của `os.chdir()`.
- [Python: pathlib — Object-oriented filesystem paths](https://docs.python.org/3/library/pathlib.html): Đối chiếu `Path.cwd()`, đường dẫn tuyệt đối, thao tác đọc ghi văn bản và xử lý liên kết tượng trưng khi thiết kế quy ước đường dẫn.
- [Python: unittest.mock — mock object library](https://docs.python.org/3/library/unittest.mock.html): Tra cứu `patch`, `side_effect` và các xác nhận lời gọi để kiểm thử lỗi I/O trước khi công bố tệp mà không phá dữ liệu thật.
