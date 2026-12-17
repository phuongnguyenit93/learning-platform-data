# Gọi tiến trình con bằng subprocess, truyền đối số và thu thập kết quả

> **Trọng tâm bài học:** Gọi một chương trình đã được chọn bằng `subprocess`, truyền dữ liệu qua đúng kênh và phân biệt kết quả thành công, lỗi tác vụ, lỗi khởi chạy và hết thời gian. **Nguyên tắc cốt lõi:** Cố định chương trình thực thi, truyền từng đối số riêng với `shell=False`, kiểm tra đầu vào và xác thực đầu ra; một mã thoát thành công không thay thế hợp đồng dữ liệu hay giới hạn tài nguyên.

## Mục tiêu học tập

- Xây dựng lời gọi `subprocess.run()` bằng danh sách đối số, có timeout và cách thu `stdout`/`stderr` phù hợp.
- Phân biệt lỗi khởi chạy, `CalledProcessError` và `TimeoutExpired` để trả thông báo đúng cho người gọi.
- Truyền và kiểm chứng JSON qua `stdin`/`stdout`, thống nhất mã hóa giữa cha và con.
- Áp dụng tập giá trị cho phép, vùng đường dẫn được truy cập và cấu hình `cwd`/`env` cho một tiện ích nội bộ.
- Lựa chọn giữa `run()` và `Popen`, đồng thời nhận diện nguy cơ chặn pipe hoặc giữ quá nhiều đầu ra trong RAM.

Trong một ứng dụng Python, đôi khi tác vụ cần làm đã được cung cấp bởi một chương trình khác: công cụ chuyển đổi tài liệu, chương trình nén tệp, bộ kiểm tra mã hoặc một tiện ích Python chạy độc lập. Thư viện chuẩn `subprocess` cho phép khởi chạy chương trình đó và trao đổi dữ liệu với nó.

Bài học này thuộc phần **Tệp và tích hợp hệ thống** của module **PYTHON_APPLICATION_DEVELOPMENT**. Trọng tâm là cách gọi tiến trình có thể kiểm soát trong công cụ dòng lệnh, tác vụ nền và dịch vụ web: truyền đúng đối số, đọc đúng kết quả, giới hạn thời gian và xử lý dữ liệu đầu vào phòng thủ. Không cần dùng chương trình hệ thống đặc thù để thử các ví dụ cơ bản; chính trình thông dịch Python hiện tại sẽ đóng vai tiến trình con.

## Khi nào nên tạo một tiến trình con?

Ưu tiên gọi hàm hoặc thư viện Python khi chúng đã đáp ứng nhu cầu. Ví dụ, để duyệt thư mục, dùng `pathlib`; để sao chép tệp, dùng `shutil`. Khởi chạy một chương trình ngoài chỉ để thay thế những thao tác này thường làm ứng dụng khó kiểm thử và khó chạy nhất quán giữa các hệ điều hành hơn.

Tiến trình con phù hợp khi:

- Chức năng chỉ có trong một công cụ dòng lệnh đã được chọn cho ứng dụng.
- Một công cụ bên ngoài là giao diện tích hợp chính thức cần sử dụng.
- Cần chạy một tiện ích Python riêng với vòng đời và mã thoát độc lập.

Một lời gọi có bốn phần cần thiết kế rõ:

```mermaid
flowchart TD
    A["Yêu cầu xử lý tệp"] --> B["Kiểm tra đường dẫn và lựa chọn được phép"]
    B --> C{"Đầu vào hợp lệ?"}
    C -->|Không| D["Trả lỗi đầu vào, không tạo tiến trình"]
    C -->|Có| E["Chọn chương trình, đối số, stdin, cwd và env"]
    E --> F["Gọi run với timeout hữu hạn"]
    F -->|Lỗi khởi chạy| G["Báo lỗi cấu hình hoặc quyền"]
    F -->|Hết thời gian| H["Thu hồi con trực tiếp, xử lý tác dụng phụ"]
    F -->|Đã kết thúc| I{"Mã thoát bằng 0?"}
    I -->|Không| J["Xử lý lỗi tác vụ và chẩn đoán"]
    I -->|Có| K["Kiểm tra stdout theo hợp đồng dữ liệu"]
    K --> L["Trả kết quả hợp lệ hoặc lỗi phản hồi"]
```

`stdin` là luồng đầu vào chuẩn; `stdout` là đầu ra chuẩn; `stderr` là luồng thường dùng cho thông báo chẩn đoán. Theo quy ước phổ biến, mã thoát `0` báo thành công, mã khác `0` báo một trạng thái cần xử lý. Tuy nhiên, hợp đồng cụ thể thuộc về từng công cụ. Không suy luận thất bại chỉ vì `stderr` có nội dung: một số chương trình vẫn ghi cảnh báo hoặc tiến độ vào đó khi hoàn thành thành công.

## Bắt đầu với subprocess.run

`subprocess.run()` phù hợp cho phần lớn tác vụ ngắn: khởi chạy chương trình, chờ nó kết thúc và trả về một đối tượng `CompletedProcess`.

```python
import subprocess
import sys

result = subprocess.run(
    [sys.executable, "-c", "print('task complete')"],
    capture_output=True,
    text=True,
    encoding="utf-8",
    timeout=5,
    check=True,
)

print("Ma thoat:", result.returncode)
print("Dau ra:", result.stdout.strip())
print("Chan doan:", result.stderr.strip())
```

Kết quả đầu ra của chương trình con là `task complete` kèm ký tự xuống dòng. `.strip()` ở đây chỉ để hiển thị gọn; không tự ý loại bỏ khoảng trắng khi dữ liệu đầu ra có định dạng cần bảo toàn.

Các tham số chính:

| Thành phần | Vai trò |
| --- | --- |
| `[sys.executable, "-c", "print('task complete')"]` | Chương trình và từng đối số riêng biệt |
| `capture_output=True` | Thu cả `stdout` và `stderr` vào bộ nhớ |
| `text=True` | Làm việc với chuỗi thay vì byte ở các luồng được mở bằng pipe |
| `encoding="utf-8"` | Chọn cách mã hóa/giải mã dữ liệu trao đổi |
| `timeout=5` | Giới hạn thời gian chờ thực thi theo đơn vị giây |
| `check=True` | Phát sinh `CalledProcessError` nếu mã thoát khác `0` |

`CompletedProcess` chứa `args`, `returncode`, `stdout` và `stderr`. Hai thuộc tính đầu ra chỉ có dữ liệu khi luồng tương ứng được thu lại. Nếu không yêu cầu thu hoặc chuyển hướng đầu ra, tiến trình con thường kế thừa các luồng chuẩn của tiến trình cha, nên nội dung có thể hiện trực tiếp trên terminal thay vì nằm trong `result.stdout`.

Dùng `sys.executable` để gọi đúng trình thông dịch đang chạy ứng dụng, đặc biệt khi có môi trường ảo. Một tên chung như `python` có thể trỏ tới bản Python khác hoặc không có trong `PATH`. Trong môi trường triển khai bất thường, nếu `sys.executable` không xác định được, hãy coi đó là lỗi cấu hình thay vì tự chọn một trình thông dịch khác.

`-c` trong ví dụ nhận một đoạn mã cố định do người viết ứng dụng kiểm soát. Không ghép dữ liệu của người dùng vào đoạn mã này. Với tiện ích thực tế, nên gọi một script hoặc module đã biết và truyền dữ liệu qua đối số hoặc `stdin`.

## Truyền đối số: mỗi phần tử mang một ý nghĩa

Mặc định `shell=False`. Hãy truyền một danh sách, trong đó phần tử đầu là chương trình, các phần tử sau là đối số:

```python
import subprocess
import sys

program = "import sys; print(repr(sys.argv[1:]))"
file_name = "bao cao thang 12.csv"

result = subprocess.run(
    [sys.executable, "-c", program, file_name, "--format", "json"],
    capture_output=True,
    text=True,
    encoding="utf-8",
    check=True,
    timeout=5,
)

print(result.stdout.strip())
# ['bao cao thang 12.csv', '--format', 'json']
```

Tên tệp có khoảng trắng vẫn là **một đối số**. Không thêm dấu nháy bao quanh giá trị đó trong danh sách; các dấu nháy của cú pháp Python đã đủ để tạo chuỗi. Nếu tự thêm ký tự nháy vào nội dung chuỗi, chương trình đích có thể nhận cả chúng như một phần của dữ liệu.

Không ghép các đối số thành một chuỗi lệnh rồi tự tách bằng `.split()`: thao tác đó không bảo toàn tên tệp có khoảng trắng. `shlex.split()` phục vụ những tình huống phân tích cú pháp riêng, không phải bước cần có khi ứng dụng đã nắm từng giá trị đối số.

Khi không dùng shell:

- Ký tự đại diện trong tên tệp không tự mở rộng thành danh sách tệp. Nếu cần, dùng `Path.glob()` rồi truyền các đường dẫn kết quả một cách tường minh.
- Không có xử lý tự động các phép chuyển hướng hoặc nối ống của shell. Dùng các tham số `stdin`, `stdout`, `stderr` hoặc API Python tương ứng.
- Biến môi trường xuất hiện trong một chuỗi đối số không tự được thay bằng giá trị của biến. Đọc giá trị bằng `os.environ` nếu ứng dụng thực sự cần nó.

Việc dùng danh sách với `shell=False` tránh bước diễn giải của shell nhưng **không thay thế kiểm tra đầu vào**. Chương trình đích vẫn diễn giải các đối số theo cú pháp của nó. Một đối số có thể là tùy chọn, đường dẫn đầu ra hoặc một chức năng mà ứng dụng không nên cho phép người gọi lựa chọn.

### Nguyên tắc phòng thủ cho đầu vào

1. **Cố định chương trình được phép chạy.** Không nhận tên hoặc đường dẫn chương trình tùy ý từ một yêu cầu web. Với công cụ ngoài Python, cấu hình đường dẫn thực thi đáng tin cậy hoặc tìm bằng `shutil.which()` trong `PATH` đã được kiểm soát, rồi xác nhận công cụ sẵn có khi triển khai.
2. **Ánh xạ lựa chọn sang tập giá trị cho phép.** Chẳng hạn, ứng dụng chỉ cho phép hai định dạng `json` và `csv`, không chuyển tiếp nguyên một chuỗi “các tùy chọn bổ sung”.
3. **Kiểm tra kiểu, kích thước và phạm vi.** Giới hạn số tệp, độ dài trường văn bản và khoảng số hợp lệ theo nghiệp vụ trước khi tạo tiến trình.
4. **Xác thực đường dẫn theo vùng dữ liệu được phép.** Chuyển đường dẫn về dạng chuẩn, kiểm tra nằm trong thư mục đã định và xác nhận loại tệp. Trong môi trường có bên khác được quyền thay đổi cây thư mục cùng lúc, kiểm tra đường dẫn trước khi chạy chưa loại bỏ được mọi cuộc đua thay đổi tệp; cần thêm ràng buộc quyền truy cập hoặc cơ chế cô lập thích hợp.
5. **Tách tùy chọn và đối số vị trí theo hợp đồng của công cụ.** Nhiều CLI hỗ trợ `--` để kết thúc phần tùy chọn, nhưng không phải tất cả. Chỉ dùng khi tài liệu công cụ xác nhận. Đường dẫn tuyệt đối có thể giúp tránh một số nhầm lẫn về đường dẫn và tùy chọn, nhưng vẫn phải được kiểm tra quyền truy cập.
6. **Không đưa bí mật vào đối số.** Đối số có thể xuất hiện trong thông tin tiến trình hoặc log. Dùng cơ chế nhận bí mật mà công cụ hỗ trợ, hạn chế thông tin được ghi lại và không giả định biến môi trường là nơi lưu bí mật tuyệt đối an toàn.

Với tác vụ thông thường trong ứng dụng, giữ `shell=False`. Nếu một quy trình thật sự phụ thuộc vào shell, cần thiết kế và đánh giá riêng; không bật `shell=True` chỉ để làm một chuỗi lệnh “chạy được”. Trên Windows, tệp batch có quy tắc gọi và phân tích đối số riêng; không coi chúng tương đương một chương trình thực thi nhận danh sách đối số trực tiếp. Bài này dùng trình thông dịch Python, không dùng tệp batch.

## Trao đổi dữ liệu qua stdin và đọc kết quả có cấu trúc

Đối số phù hợp với lựa chọn ngắn như đường dẫn, chế độ xử lý hoặc giới hạn. Dữ liệu văn bản nhiều dòng hoặc một tài liệu JSON thường thuận tiện hơn khi truyền qua `stdin`, nếu chương trình đích hỗ trợ.

Ví dụ dưới đây dùng JSON cho cả đầu vào và đầu ra. Đoạn mã tiến trình con là hằng số; dữ liệu không được chèn vào mã nguồn:

```python
import json
import subprocess
import sys

child_code = """
import json
import sys

data = json.load(sys.stdin)
answer = {"count": len(data["items"])}
json.dump(answer, sys.stdout)
"""

payload = {"items": ["report.csv", "summary.csv"]}

result = subprocess.run(
    [sys.executable, "-c", child_code],
    input=json.dumps(payload),
    capture_output=True,
    text=True,
    encoding="utf-8",
    check=True,
    timeout=5,
)

answer = json.loads(result.stdout)
if (
    not isinstance(answer, dict)
    or type(answer.get("count")) is not int
    or answer["count"] < 0
):
    raise ValueError("Phan hoi khong dung hop dong")

print(answer["count"])  # 2
```

`input=` khiến `run()` tạo pipe cho đầu vào, gửi dữ liệu rồi đóng luồng đầu vào để chương trình con biết đã hết dữ liệu. Không truyền đồng thời `input=` và `stdin=`. Khi `text=True`, `input` là chuỗi; ở chế độ nhị phân, `input` phải là byte.

Nếu chương trình đích trả JSON, nên dành `stdout` cho JSON và `stderr` cho chẩn đoán. Một dòng thông báo tiến độ xen vào `stdout` có thể khiến `json.loads()` thất bại. Mã thoát `0` chỉ cho biết chương trình báo thành công, không bảo đảm kết quả đúng schema. Cần xử lý cả lỗi giải mã JSON và dữ liệu sai cấu trúc.

### Chọn nơi nhận đầu ra

| Nhu cầu | Cách chọn |
| --- | --- |
| Đọc kết quả nhỏ và thông báo lỗi riêng | `capture_output=True` |
| Cho người chạy xem trực tiếp | Để mặc định, không capture |
| Lưu đầu ra lớn ra tệp | `stdout=file_object` |
| Bỏ hẳn đầu ra không cần dùng | `stdout=subprocess.DEVNULL` |
| Gộp chẩn đoán vào đầu ra để tạo một nhật ký | `stdout=subprocess.PIPE, stderr=subprocess.STDOUT` |

Không dùng `capture_output=True` cùng với `stdout=` hoặc `stderr=`. `capture_output=True` tương đương việc đặt cả hai luồng thành `PIPE`.

Khi dùng `stderr=subprocess.STDOUT`, `result.stderr` là `None`; dữ liệu chẩn đoán được đưa chung vào `result.stdout`. Tránh cách gộp này nếu cần phân tích `stdout` như JSON hoặc CSV.

Để lưu dữ liệu lớn mà không giữ toàn bộ trong RAM:

```python
from pathlib import Path
import subprocess
import sys

output_path = Path("export.txt")

with output_path.open("wb") as output_file:
    subprocess.run(
        [sys.executable, "-c", "print('first row'); print('second row')"],
        stdin=subprocess.DEVNULL,
        stdout=output_file,
        stderr=subprocess.DEVNULL,
        check=True,
        timeout=5,
    )
```

Đây là đầu ra minh họa, nên ví dụ bỏ `stderr`. Trong ứng dụng thật, thường nên lưu chẩn đoán vào một tệp có giới hạn hoặc đưa tới hệ thống log phù hợp. Mở tệp bằng `wb` làm ghi đè tệp cũ; chọn đường dẫn và chính sách lưu theo chủ đích.

Tham số `encoding` của `subprocess` không chuyển mã dữ liệu khi con ghi thẳng vào một tệp được truyền qua `stdout`. Lúc đó chương trình con quyết định các byte được ghi. Tương tự, đặt `encoding="utf-8"` ở phía cha không tự buộc một công cụ ngoài xuất UTF-8; phải thống nhất mã hóa ở cả hai phía.

## Phân biệt lỗi khởi chạy, lỗi tác vụ và hết thời gian

Ba trường hợp thường gặp cần được xử lý khác nhau:

| Trường hợp | Dấu hiệu | Hướng xử lý |
| --- | --- | --- |
| Không khởi chạy được | `FileNotFoundError`, `PermissionError` hoặc `OSError` khác | Kiểm tra cấu hình chương trình, quyền và `cwd` |
| Chạy được nhưng báo thất bại | `CalledProcessError` khi dùng `check=True` | Đọc mã thoát và chẩn đoán theo hợp đồng CLI |
| Chờ quá thời gian cho phép | `TimeoutExpired` | Báo hết thời gian, xem xét trạng thái đầu ra và tác dụng phụ |

Ví dụ xử lý một tiến trình có thể báo lỗi nghiệp vụ:

```python
import subprocess
import sys

try:
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; print('missing input', file=sys.stderr); sys.exit(2)",
        ],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=5,
    )
except subprocess.TimeoutExpired:
    print("Tac vu vuot qua thoi gian cho phep")
except FileNotFoundError:
    print("Khong tim thay chuong trinh hoac thu muc lam viec")
except PermissionError:
    print("Khong du quyen khoi chay")
except subprocess.CalledProcessError as exc:
    print("Tac vu that bai, ma thoat:", exc.returncode)
    print("Chan doan:", (exc.stderr or "").strip())
else:
    print(result.stdout)
```

Với các luồng đã capture ở chế độ văn bản, `CalledProcessError.stdout` và `.stderr` là chuỗi hoặc `None`. Có thể giữ riêng lỗi hệ thống khác bằng một nhánh `except OSError` sau các nhánh cụ thể nếu ứng dụng có cách xử lý có ý nghĩa. Đừng bắt mọi ngoại lệ rồi trả về chuỗi rỗng, vì người gọi sẽ khó phân biệt “không có dữ liệu” với “không chạy được”.

Nếu chủ động muốn kiểm tra mã thoát, dùng `check=False` và luôn xét `result.returncode` trước khi dùng kết quả. Không dùng đồng thời hai kiểu một cách mơ hồ, ví dụ đặt `check=True` nhưng vẫn kỳ vọng nhận một `CompletedProcess` khi mã thoát khác `0`.

### Hiểu đúng timeout

Khi `subprocess.run()` hết thời gian chờ, nó dừng tiến trình con trực tiếp, chờ thu hồi tiến trình đó rồi phát sinh `TimeoutExpired`. Thời gian tạo tiến trình trên một số nền tảng không thể bị ngắt ngay, nên `timeout` không phải cam kết cứng rằng tổng thời gian của lời gọi không bao giờ vượt quá giá trị đã đặt.

Một số điểm cần lưu ý:

- Tiến trình có thể đã ghi một phần tệp hoặc thực hiện một phần tác vụ trước khi bị dừng. Timeout không hoàn tác các thay đổi đó.
- Việc dừng tiến trình con trực tiếp không bảo đảm mọi tiến trình do nó sinh ra cũng đã dừng. Quản lý cả cây tiến trình cần thiết kế riêng theo hệ điều hành hoặc hạ tầng chạy tác vụ.
- `TimeoutExpired.stdout` và `.stderr`, nếu có dữ liệu đã thu được, là byte ngay cả khi đã yêu cầu chế độ văn bản. Chúng cũng có thể là `None`; đừng mặc định gọi phương thức xử lý chuỗi lên chúng.
- Không tự thử lại tác vụ có tác dụng phụ nếu chưa biết thao tác có an toàn để lặp lại hay không.

Giá trị timeout nên dựa trên dữ liệu thực tế và giới hạn tài nguyên, không chỉ sao chép `5` giây từ các ví dụ.

## Kiểm soát thư mục làm việc và môi trường

Đường dẫn tương đối mà chương trình con sử dụng được tính từ thư mục làm việc của nó. Tham số `cwd=` chọn thư mục đó mà không cần đổi thư mục của cả ứng dụng cha bằng `os.chdir()`.

```python
from pathlib import Path
import os
import subprocess
import sys

work_dir = Path("job-data").resolve()
if not work_dir.is_dir():
    raise ValueError("Can chuan bi thu muc job-data truoc khi chay")

env = os.environ.copy()
env["APP_MODE"] = "batch"
env["PYTHONIOENCODING"] = "utf-8"

result = subprocess.run(
    [
        sys.executable,
        "-c",
        "import os; print(os.getcwd()); print(os.environ['APP_MODE'])",
    ],
    cwd=work_dir,
    env=env,
    stdin=subprocess.DEVNULL,
    capture_output=True,
    text=True,
    encoding="utf-8",
    check=True,
    timeout=5,
)
print(result.stdout)
```

Khi truyền `env`, ánh xạ này **thay thế** môi trường được truyền cho tiến trình con, không chỉ bổ sung một vài khóa vào môi trường cũ. Sao chép rồi sửa là lựa chọn thuận tiện khi muốn giữ các biến cần thiết như `PATH` hoặc cấu hình hệ điều hành. Nếu yêu cầu triển khai cần môi trường tối thiểu, hãy xây dựng một danh sách biến cho phép một cách có chủ đích và kiểm thử trên hệ điều hành đích.

Ví dụ giữ môi trường sẵn có không có nghĩa là mọi biến kế thừa đều đáng tin. Trong dịch vụ, cần kiểm soát ai có thể sửa cấu hình môi trường và không truyền các bí mật không cần thiết sang công cụ ngoài.

Ưu tiên đường dẫn tuyệt đối tới chương trình và script trong các tác vụ triển khai. Cách tìm chương trình từ tên tương đối có khác biệt giữa các nền tảng, nhất là khi kết hợp `cwd`, `env` và `PATH`. Việc chạy thành công từ terminal của lập trình viên chưa bảo đảm tác vụ sẽ chạy được từ máy chủ hoặc bộ lập lịch.

## Ví dụ hoàn chỉnh: gọi một tiện ích kiểm tra kích thước tệp

Giả sử ứng dụng có một tiện ích nội bộ chỉ đọc tệp và trả về kích thước bằng JSON. Hai đoạn mã dưới đây minh họa một hợp đồng rõ ràng:

- Chỉ gọi script do ứng dụng kiểm soát.
- Đầu vào là một tệp nằm trong thư mục dữ liệu đã quy định.
- Chỉ cho chọn đơn vị `bytes` hoặc `kib`.
- `stdout` chỉ chứa JSON; lỗi đi ra `stderr` cùng mã thoát khác `0`.
- Kết quả nhỏ, có timeout, và được kiểm tra lại ở phía gọi.

Trong một dự án thực hành, đặt hai tệp `file_info_worker.py` và `app.py` cạnh nhau, cùng thư mục dữ liệu `data`. Đây là ví dụ gọi công cụ độc lập; nếu không có nhu cầu tách tiến trình thì gọi trực tiếp `Path.stat()` sẽ đơn giản hơn.

**Tiện ích `file_info_worker.py`:**

```python
import argparse
import json
from pathlib import Path
import sys


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--unit", choices=("bytes", "kib"), required=True)
    parser.add_argument("file")
    args = parser.parse_args()

    try:
        path = Path(args.file)
        if not path.is_file():
            print("Input must be a regular file", file=sys.stderr)
            return 2
        size_bytes = path.stat().st_size
    except OSError:
        print("Cannot read file metadata", file=sys.stderr)
        return 2

    value = size_bytes if args.unit == "bytes" else size_bytes / 1024
    json.dump({"unit": args.unit, "value": value}, sys.stdout)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

**Phía gọi trong `app.py`:**

```python
import json
import math
from pathlib import Path
import subprocess
import sys


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = (BASE_DIR / "data").resolve()
WORKER = BASE_DIR / "file_info_worker.py"
ALLOWED_UNITS = {"bytes", "kib"}


class FileInfoError(RuntimeError):
    pass


def get_file_info(file_name: str, unit: str = "bytes") -> dict:
    if not isinstance(file_name, str) or not file_name or len(file_name) > 240:
        raise ValueError("Ten tep khong hop le")
    if not isinstance(unit, str) or unit not in ALLOWED_UNITS:
        raise ValueError("Don vi phai la bytes hoac kib")
    if not DATA_DIR.is_dir() or not WORKER.is_file():
        raise FileInfoError("Thieu thu muc du lieu hoac tien ich noi bo")
    if not sys.executable:
        raise FileInfoError("Khong xac dinh duoc trinh thong dich Python")

    try:
        target = (DATA_DIR / file_name).resolve(strict=True)
        target.relative_to(DATA_DIR)
        if not target.is_file():
            raise ValueError("Dau vao phai la tep thong thuong")
    except (OSError, ValueError, RuntimeError) as exc:
        raise ValueError("Tep khong hop le trong vung du lieu cho phep") from exc

    command = [
        sys.executable,
        "-X", "utf8",
        str(WORKER),
        "--unit", unit,
        "--", str(target),
    ]

    try:
        result = subprocess.run(
            command,
            cwd=BASE_DIR,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
            timeout=5,
        )
    except subprocess.TimeoutExpired as exc:
        raise FileInfoError("Tien ich xu ly qua thoi gian cho phep") from exc
    except subprocess.CalledProcessError as exc:
        raise FileInfoError(
            f"Tien ich that bai, ma thoat {exc.returncode}"
        ) from exc
    except (OSError, UnicodeError) as exc:
        raise FileInfoError("Khong chay duoc hoac khong doc duoc phan hoi") from exc

    try:
        answer = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise FileInfoError("Tien ich khong tra ve JSON hop le") from exc

    if not isinstance(answer, dict) or answer.get("unit") != unit:
        raise FileInfoError("Phan hoi sai don vi hoac sai cau truc")
    value = answer.get("value")
    if unit == "bytes":
        valid_value = type(value) is int and value >= 0
    else:
        valid_value = (
            type(value) in (int, float)
            and value >= 0
            and math.isfinite(value)
        )
    if not valid_value:
        raise FileInfoError("Phan hoi sai gia tri kich thuoc")
    return answer


if __name__ == "__main__":
    try:
        print(get_file_info("bao cao.txt", unit="kib"))
    except (ValueError, FileInfoError) as exc:
        print(f"Khong the lay thong tin tep: {exc}", file=sys.stderr)
        raise SystemExit(1)
```

**Chuẩn bị đầu vào và quan sát sản phẩm đầu-cuối:** Trong thư mục chứa hai tệp mã trên, lưu thêm đoạn sau thành `prepare_data.py` rồi chạy bằng trình thông dịch Python của môi trường dự án. Đoạn này tạo tệp mẫu có chính xác 2.048 byte, kể cả khi chạy trên hệ điều hành khác nhau; nó ghi đè tệp mẫu cùng tên nếu đã có.

```python
from pathlib import Path

data_dir = Path(__file__).resolve().parent / "data"
data_dir.mkdir(exist_ok=True)
(data_dir / "bao cao.txt").write_bytes(b"A" * 2048)
```

Sau đó chạy `app.py` bằng cùng trình thông dịch. `app.py` xác thực tên tệp, khởi chạy `file_info_worker.py`, thu JSON và in kết quả hoàn chỉnh:

```text
{'unit': 'kib', 'value': 2.0}
```

Nếu gọi `get_file_info("bao cao.txt", unit="bytes")`, kết quả là `{'unit': 'bytes', 'value': 2048}`. Giá trị dựa trên số byte thực tế trong tệp, không phải số ký tự. Một KiB bằng 1.024 byte.

**Phân tích thiết kế:**

1. **Ràng buộc chương trình và đối số:** `sys.executable` cùng đường dẫn `WORKER` cố định giúp ứng dụng không chọn nhầm Python hoặc tiện ích. `unit` được kiểm tra trước khi tạo tiến trình; tên tệp có khoảng trắng vẫn là một phần tử của danh sách.
2. **Tách dữ liệu khỏi chẩn đoán:** Con dành `stdout` cho JSON, còn cha chỉ chấp nhận đúng đơn vị và kiểu số hợp lệ. Vì thế, mã thoát `0` nhưng JSON hỏng hoặc thiếu `unit` vẫn là lỗi, không phải kết quả kích thước.
3. **Giữ đường dẫn độc lập với terminal:** `BASE_DIR`, `WORKER` và `DATA_DIR` được xác định từ vị trí `app.py`; `cwd` chỉ đặt bối cảnh chạy của con, không đổi thư mục của toàn ứng dụng cha.
4. **Đặt giới hạn và phân loại thất bại:** Timeout hữu hạn ngăn một tác vụ chiếm worker vô thời hạn trong tình huống thông thường; lỗi đầu vào dùng `ValueError`, còn lỗi tích hợp dùng `FileInfoError` để lớp CLI hoặc web ánh xạ thông báo đúng.

**Trường hợp biên và ngoại lệ:**

- Với tệp rỗng tồn tại trong `data`, `unit="bytes"` phải trả `value=0`; không dùng kiểm tra kiểu `if not value` vì sẽ từ chối kết quả hợp lệ này.
- Với đơn vị `mb`, phía cha phát sinh `ValueError` trước khi chạy con. Với tên tệp không tồn tại, cha cũng báo lỗi đầu vào, không trả kích thước `0`.
- Nếu tệp biến mất sau bước kiểm tra của cha, tiện ích có thể thoát bằng mã `2`; phía cha chuyển `CalledProcessError` thành `FileInfoError`. Kiểm tra đường dẫn không bảo đảm tệp không bị thay đổi trong khi tác vụ chạy.

Ở đây `argparse` của tiện ích hỗ trợ `--`, nên phía gọi dùng nó để kết thúc phần tùy chọn trước đường dẫn. Việc kiểm tra `relative_to(DATA_DIR)` chỉ dùng để xác nhận đường dẫn đã chuẩn hóa nằm trong vùng cho phép; phương thức này không di chuyển hoặc mở tệp. Các tệp ứng dụng, script và vùng dữ liệu cần có quyền truy cập phù hợp để bên không đáng tin không thể thay đổi chúng trong lúc tác vụ chạy.

Thông báo `stderr` từ một tiện ích thật có thể chứa đường dẫn hoặc dữ liệu riêng tư. Ví dụ không chuyển nguyên văn chúng ra giao diện người dùng. Trong sản phẩm, có thể lưu chẩn đoán đã lọc và giới hạn độ dài vào log nội bộ, gắn với mã tác vụ; không ghi toàn bộ đối số hoặc môi trường một cách mặc định.

## Khi cần Popen thay vì run

`run()` chờ đến khi tác vụ kết thúc. Khi cần giữ đối tượng tiến trình để tương tác hoặc quan sát vòng đời trong lúc nó chạy, dùng `subprocess.Popen`. Đổi sang `Popen` cũng đồng nghĩa ứng dụng phải tự chịu trách nhiệm thu hồi tiến trình và quản lý luồng dữ liệu.

Mẫu cơ bản cho dữ liệu nhỏ là dùng `communicate()`:

```python
import subprocess
import sys

proc = subprocess.Popen(
    [sys.executable, "-c", "import sys; print(sys.stdin.read().upper())"],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    encoding="utf-8",
)

try:
    stdout, stderr = proc.communicate(input="monthly report", timeout=5)
except subprocess.TimeoutExpired:
    proc.kill()
    # Thu het du lieu con lai va cho tien trinh ket thuc sau khi dung.
    stdout, stderr = proc.communicate()
    raise

if proc.returncode != 0:
    raise RuntimeError(f"Tac vu that bai: {proc.returncode}")
print(stdout.strip())
```

Khác `run()`, `communicate(timeout=5)` không tự dừng tiến trình khi hết hạn; vì vậy nhánh ngoại lệ phải chủ động dừng và thu hồi. Các thao tác quản lý cây tiến trình vẫn cần được thiết kế riêng nếu chương trình con tạo thêm tiến trình khác.

Không dùng `proc.wait()` trước khi đọc các pipe có thể đầy: tiến trình con có thể bị chặn vì không ghi thêm được, trong khi cha lại chờ nó kết thúc. Cũng không đọc hết một luồng rồi mới đọc luồng còn lại nếu cả hai đều có thể sinh nhiều dữ liệu. `communicate()` xử lý việc trao đổi các pipe, nhưng vẫn giữ dữ liệu thu được trong bộ nhớ. Nó không giải quyết bài toán đầu ra không giới hạn.

Nếu cần theo dõi đầu ra liên tục hoặc tác vụ sinh nhiều dữ liệu, phải thiết kế đọc các luồng đồng thời, chuyển hướng ra tệp hoặc dùng kiến trúc tác vụ phù hợp. Chỉ cắt chuỗi sau khi `capture_output` hoàn tất không giới hạn được mức dùng RAM trong lúc tiến trình chạy.

## Đưa lời gọi tiến trình vào ứng dụng thực tế

Trong một lệnh CLI, chờ đồng bộ bằng `run()` thường dễ hiểu. Trong máy chủ web, cần thêm các giới hạn ở cấp ứng dụng:

- Không gọi `subprocess.run()` trực tiếp trong một hàm xử lý bất đồng bộ rồi kỳ vọng event loop vẫn phục vụ bình thường. Dùng cơ chế chuyển tác vụ chặn sang worker, API tiến trình bất đồng bộ như `asyncio.create_subprocess_exec`, hoặc hàng đợi tác vụ tùy kiến trúc.
- Giới hạn số tiến trình được chạy đồng thời. Timeout riêng từng lời gọi không ngăn được việc quá nhiều yêu cầu cùng tạo tiến trình.
- Cố định quyền tài khoản thực thi và vùng tệp được truy cập. Tiến trình con không tự trở thành môi trường cô lập chỉ vì nó là tiến trình khác.
- Xác nhận công cụ và phiên bản cần thiết có trong môi trường triển khai, không chỉ trên máy phát triển.
- Phân biệt lỗi cấu hình, lỗi dữ liệu đầu vào và lỗi công cụ trong giao diện cũng như log.

Để kiểm thử phần tích hợp, nên kiểm tra cả dữ liệu truyền vào `subprocess.run` và các nhánh kết quả: thành công, mã thoát khác `0`, timeout, thiếu chương trình, JSON sai hợp đồng. Có thể thay thế lời gọi tiến trình bằng mock trong kiểm thử đơn vị, nhưng vẫn cần một kiểm thử tích hợp với công cụ thực để phát hiện sai đường dẫn, mã hóa hoặc khác biệt môi trường. Các kiểm thử đó không nên phụ thuộc mạng hoặc dịch vụ bên ngoài nếu bài toán chỉ xử lý tệp nội bộ.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Ghép tên `bao cao thang 12.csv` vào chuỗi rồi gọi `.split()` | Khoảng trắng bị coi là dấu tách; chương trình con nhận nhiều đối số thay vì một tên tệp | Tạo danh sách từ các giá trị đã có, chẳng hạn `[sys.executable, str(WORKER), file_name]`; không thêm dấu nháy vào nội dung `file_name` |
| Bật `shell=True` để xử lý tên tệp có khoảng trắng | Đưa thêm một lớp diễn giải không cần thiết, làm hợp đồng đối số khó kiểm soát hơn | Giữ `shell=False` và danh sách đối số; kiểm tra lựa chọn theo tập cho phép và chỉ dùng `--` khi CLI hỗ trợ |
| Dùng `check=False` rồi đọc ngay `result.stdout` như dữ liệu thành công | Mã thoát khác `0` không tự phát sinh lỗi, nên ứng dụng có thể nhận đầu ra thiếu hoặc sai | Dùng `check=True` và bắt `CalledProcessError`, hoặc xét `returncode` tường minh trước khi phân tích dữ liệu |
| Coi mọi nội dung `stderr` là thất bại, hoặc gộp nó vào JSON | Công cụ có thể ghi cảnh báo khi vẫn thành công; gộp luồng có thể làm JSON mất hợp lệ | Xét mã thoát theo hợp đồng công cụ, giữ `stderr` riêng và để `stdout` chỉ chứa dữ liệu có cấu trúc |
| Bắt timeout rồi tiếp tục như đã nhận một `CompletedProcess` | `run()` phát sinh `TimeoutExpired`; tác vụ có thể chưa hoàn tất và đã để lại đầu ra dở | Trả trạng thái hết thời gian riêng, kiểm tra tác dụng phụ trước khi thử lại; với `Popen.communicate`, dừng con và gọi `communicate()` lần nữa để thu hồi |
| Truyền `env={"APP_MODE": "batch"}` nhưng tưởng chỉ thêm một biến | `env` thay thế môi trường con; công cụ có thể mất cấu hình cần thiết | Dùng `os.environ.copy()` rồi sửa nếu muốn kế thừa, hoặc định nghĩa môi trường tối thiểu và kiểm thử rõ trên hệ điều hành đích |
| Gọi `wait()` trước khi đọc hai pipe, hoặc capture đầu ra không giới hạn | Pipe đầy có thể gây chờ lẫn nhau; capture tích lũy có thể làm cạn RAM | Với dữ liệu nhỏ dùng `communicate()`; với đầu ra lớn chuyển hướng ra tệp hoặc thiết kế đọc đồng thời cùng giới hạn tài nguyên |
| Chỉ kiểm tra mã thoát `0` rồi tin mọi JSON nhận được | JSON có thể thiếu trường, sai đơn vị hoặc có giá trị không hợp lệ; kết quả bị dùng sai nghiệp vụ | Bắt `JSONDecodeError`, kiểm tra cấu trúc, đơn vị, kiểu số và miền giá trị trước khi trả dữ liệu; phân biệt số `0` hợp lệ với thiếu dữ liệu |

## Bài thực hành

Các bài độc lập dưới đây dùng Python trong môi trường dự án. Khi bài sử dụng `get_file_info`, lấy đúng hai tệp `app.py` và `file_info_worker.py` ở phần ví dụ hoàn chỉnh; mỗi bài chuẩn bị dữ liệu riêng, không phụ thuộc kết quả bài trước. Không sửa bản tiện ích dùng trong sản phẩm khi mô phỏng lỗi.

### Bài 1. Bảo toàn đối số có khoảng trắng

**Đầu vào:** Đoạn mã con cố định `import sys; print(repr(sys.argv[1:]))` và ba đối số theo thứ tự `bao cao thang 12.csv`, `--format`, `json`.

**Yêu cầu:** Viết lời gọi `run()` bằng `sys.executable`, có timeout 5 giây, thu riêng hai luồng ở chế độ UTF-8 và kiểm tra mã thoát. In `stdout` sau khi bỏ duy nhất ký tự xuống dòng cuối để quan sát.

**Đầu ra cần đạt:** Danh sách `['bao cao thang 12.csv', '--format', 'json']`, mã thoát `0`, `stderr` rỗng. Không tự bọc tên tệp bằng ký tự nháy trong dữ liệu truyền đi.

### Bài 2. Từ chối lựa chọn ngoài hợp đồng

**Đầu vào:** Thư mục `data` và hai tệp mã của ví dụ hoàn chỉnh đã có; `data/bao cao.txt` chứa 2.048 byte. Hai lời gọi cần xét là `get_file_info("bao cao.txt", "bytes")` và `get_file_info("bao cao.txt", "mb")`.

**Yêu cầu:** Viết kiểm thử cho mỗi lời gọi, có thể dùng mock cho `subprocess.run` để đếm số lần gọi. Với trường hợp `bytes`, mock trả `stdout='{"unit":"bytes","value":2048}'`, `returncode=0` và `stderr=""`.

**Đầu ra cần đạt:** Trường hợp hợp lệ nhận đúng kích thước và gọi `run()` một lần. Trường hợp `mb` phát sinh `ValueError` với số lần gọi `run()` bằng `0`; không âm thầm đổi `mb` thành `kib`.

### Bài 3. Phân biệt tệp rỗng và tệp không tồn tại

**Đầu vào:** Cặp mã của ví dụ hoàn chỉnh, thư mục `data` chỉ chứa tệp `empty.txt` có 0 byte; tên `missing.txt` không tồn tại.

**Yêu cầu:** Gọi `get_file_info` với đơn vị `bytes` cho từng tên và chuyển kết quả thành hai dòng thông báo. Không dùng một chuỗi rỗng hay một giá trị số chung để đại diện cả thành công lẫn lỗi.

**Đầu ra cần đạt:** `empty.txt: 0 bytes` và `missing.txt: loi dau vao`. Giải thích vì sao `value=0` không phải dấu hiệu lỗi và vì sao kiểm tra của cha vẫn không bảo đảm tệp còn tồn tại khi con đọc.

### Bài 4. Xử lý một tác vụ hết thời gian

**Đầu vào:** Chương trình con cố định `import time; time.sleep(2); print('done')`. Đây là mô phỏng không ghi tệp; dùng `run()` với timeout `0.5` giây và capture hai luồng.

**Yêu cầu:** Viết nhánh xử lý timeout tách khỏi lỗi mã thoát. Không thay đổi chương trình con để in sớm hơn và không tự chạy lại nó.

**Đầu ra cần đạt:** Thông báo `Tac vu vuot qua thoi gian cho phep`, không có kết quả thành công `done`. Nêu rõ khác biệt về trách nhiệm dừng/thu hồi nếu thay `run()` bằng `Popen.communicate()`.

### Bài 5. Nghiệm thu hợp đồng đầu ra

**Đầu vào:** Gọi `get_file_info("bao cao.txt", "kib")` với các đường dẫn hợp lệ; mock tiến trình thành công để lần lượt trả bốn chuỗi `stdout`: `{"unit":"kib","value":2.0}`, `{"value":2.0}`, `{"unit":"kib","value":-1}` và `not-json`. Mỗi lần đều có mã thoát `0`.

**Yêu cầu:** Viết bảng kết quả hoặc kiểm thử cho cả bốn ca, thêm một ca `subprocess.run` phát sinh `CalledProcessError` có mã thoát `2`. Xác định kết quả được trả hay loại ngoại lệ phía gọi phải đưa ra; không chuyển nguyên chẩn đoán nội bộ ra giao diện.

**Đầu ra cần đạt:** Chỉ ca đầu trả `{'unit': 'kib', 'value': 2.0}`. Bốn ca còn lại đều thành `FileInfoError`, nhưng lý do lần lượt là sai cấu trúc/đơn vị, giá trị không hợp lệ, JSON không hợp lệ và công cụ báo thất bại.

## Đáp án gợi ý

<details>
<summary>Xem đáp án 5 bài thực hành</summary>

1. Truyền từng đối số dưới dạng một phần tử riêng:

   ```python
   import subprocess
   import sys

   result = subprocess.run(
       [sys.executable, "-c", "import sys; print(repr(sys.argv[1:]))",
        "bao cao thang 12.csv", "--format", "json"],
       capture_output=True,
       text=True,
       encoding="utf-8",
       check=True,
       timeout=5,
   )
   print(result.stdout.removesuffix("\n"))
   ```

   `stdout` chứa đúng danh sách trong đề kèm một ký tự xuống dòng, `returncode=0` và `stderr=""`. Danh sách đối số bảo toàn khoảng trắng bên trong chuỗi; `removesuffix` chỉ bỏ hậu tố xuống dòng, không xóa khoảng trắng dữ liệu. Phương thức này có từ Python 3.9; với bản cũ hơn có thể kiểm tra `endswith("\n")` rồi cắt một ký tự cuối.

2. Với mỗi ca, tạo một mock riêng hoặc đặt lại lịch sử gọi. Mock `app.subprocess.run` trả `subprocess.CompletedProcess(args=[], returncode=0, stdout='{"unit":"bytes","value":2048}', stderr="")`. Ca `bytes` phải nhận `{"unit": "bytes", "value": 2048}` và `call_count=1`. Ca `mb` phải bắt `ValueError` và xác nhận `call_count=0`, vì kiểm tra `ALLOWED_UNITS` diễn ra trước lời gọi tiến trình; không cần và không được dùng công cụ ngoài để kiểm tra một lựa chọn đã biết là không hợp lệ.

3. Có thể đặt vòng lặp và phân biệt lỗi đầu vào như sau:

   ```python
   from app import get_file_info

   for name in ("empty.txt", "missing.txt"):
       try:
           answer = get_file_info(name, "bytes")
       except ValueError:
           print(f"{name}: loi dau vao")
       else:
           print(f"{name}: {answer['value']} bytes")
   ```

   Hai dòng kết quả khớp đề vì số byte không âm bao gồm `0`, còn tên không tồn tại thất bại trong `resolve(strict=True)`. Nếu tệp mất sau khi cha kiểm tra, con vẫn có thể báo lỗi; không coi bước xác thực trước chạy là một khóa bảo vệ cây thư mục.

4. Lời gọi tối thiểu cho nhánh hết thời gian:

   ```python
   import subprocess
   import sys

   try:
       result = subprocess.run(
           [sys.executable, "-c", "import time; time.sleep(2); print('done')"],
           capture_output=True,
           text=True,
           encoding="utf-8",
           check=True,
           timeout=0.5,
       )
   except subprocess.TimeoutExpired:
       print("Tac vu vuot qua thoi gian cho phep")
   except subprocess.CalledProcessError as exc:
       print(f"Tac vu that bai, ma thoat: {exc.returncode}")
   else:
       print(result.stdout)
   ```

   Trong mô phỏng này, con đang ngủ khi timeout xảy ra nên không tới nhánh in `done`; `run()` dừng và chờ thu hồi con trực tiếp trước khi phát sinh lỗi. Với `Popen.communicate()`, ứng dụng phải tự `kill()` rồi `communicate()` lại như mẫu trong bài; không chỉ bắt lỗi và bỏ đối tượng tiến trình.

5. Bảng kỳ vọng dưới đây là tiêu chí cho các assertion; mock phải đặt tại nơi hàm được dùng (`app.subprocess.run`). Mỗi ca bắt đầu với dữ liệu đường dẫn hợp lệ để không dừng sớm ở lỗi đầu vào.

   | Ca | Kết quả phía gọi | Giải thích |
   | --- | --- | --- |
   | Đúng `unit="kib"`, `value=2.0` | Trả dictionary có hai trường đó | Đáp ứng cả cấu trúc, đơn vị và miền giá trị |
   | Thiếu `unit` | `FileInfoError`: sai đơn vị hoặc cấu trúc | Không thể xác nhận đơn vị bằng giả định ngầm |
   | `value=-1` | `FileInfoError`: sai giá trị kích thước | Kích thước không được âm dù JSON hợp lệ |
   | Chuỗi `not-json` | `FileInfoError`: JSON không hợp lệ | `json.loads` phát sinh `JSONDecodeError`, đã được chuyển thành lỗi tích hợp |
   | `CalledProcessError` mã `2` | `FileInfoError`: công cụ thất bại, mã `2` | Lỗi mã thoát phải được xử lý trước bước phân tích JSON |

   Mock mã thoát khác `0` nên dùng `side_effect=subprocess.CalledProcessError(2, ["worker"], stderr="Input must be a regular file")`, không chỉ trả `CompletedProcess(returncode=2)`: mock không tự thực thi hành vi của `check=True`.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tên tệp chứa khoảng trắng không cần thêm ký tự nháy khi đã nằm trong một phần tử của danh sách đối số? `shell=False` có làm mất nhu cầu kiểm tra đối số không?
2. Một công cụ thoát bằng mã `0` nhưng ghi một cảnh báo ra `stderr`. Có nên coi tác vụ thất bại chỉ từ cảnh báo đó không? Điều gì thay đổi khi dùng `check=True` và công cụ thoát khác `0`?
3. `timeout` của `run()` có hoàn tác tệp đã ghi hoặc chắc chắn dừng toàn bộ cây tiến trình không? Nó khác timeout của `Popen.communicate()` ở điểm nào?
4. Vì sao `env={"APP_MODE": "batch"}` khác với sao chép `os.environ` rồi thêm khóa? `cwd` của con có thay đổi thư mục hiện tại của cha không?
5. Đặt `encoding="utf-8"` ở cha có bắt công cụ con xuất UTF-8 hay chuyển mã đầu ra đang ghi trực tiếp vào tệp không?
6. Vì sao `communicate()` phù hợp hơn `wait()` rồi mới đọc pipe, nhưng vẫn không phải giải pháp cho đầu ra lớn không giới hạn?

<details>
<summary>Xem đáp án 6 câu hỏi tự kiểm tra</summary>

1. Biên của từng phần tử danh sách đã xác định biên đối số; thêm dấu nháy có thể làm dấu nháy trở thành dữ liệu thật. `shell=False` bỏ bước diễn giải shell chứ không ngăn công cụ đích diễn giải lựa chọn của chính nó, nên vẫn phải cố định chương trình và kiểm tra đối số.
2. Không. Cần đọc quy ước của công cụ: cảnh báo có thể đi cùng thành công. `check=True` phát sinh `CalledProcessError` khi mã thoát khác `0`, cho phép ứng dụng phân loại lỗi tác vụ và đọc chẩn đoán đã capture.
3. Không có hoàn tác và không bảo đảm dừng các tiến trình hậu duệ. `run()` dừng, chờ thu hồi con trực tiếp khi timeout; `Popen.communicate()` chỉ phát sinh lỗi timeout, để ứng dụng chịu trách nhiệm dừng và thu hồi. Thời gian tạo tiến trình cũng khiến timeout không phải hạn chót cứng cho toàn bộ lời gọi.
4. Ánh xạ `env` được truyền thay thế môi trường con, nên ví dụ chỉ có một khóa có thể làm mất các biến cần thiết. Sao chép rồi sửa giữ các biến cũ theo chủ đích; vẫn cần tránh truyền bí mật không liên quan. `cwd` chỉ đặt thư mục làm việc của con, không đổi thư mục của cha.
5. Không. Tham số này xác định cách cha mã hóa/giải mã các luồng văn bản qua pipe; con cần được cấu hình để xuất cùng mã hóa. Nếu chuyển `stdout` thẳng tới tệp, con ghi các byte theo cơ chế của nó, không qua bước chuyển mã của cha.
6. `wait()` có thể đợi con kết thúc trong khi con đợi pipe được đọc, gây chờ lẫn nhau. `communicate()` phục vụ các pipe để tránh mẫu chờ đó, nhưng giữ dữ liệu thu được trong bộ nhớ; đầu ra lớn cần chuyển hướng tệp hoặc cơ chế đọc đồng thời có giới hạn phù hợp.

</details>

## Checklist trước khi xuất bản

- [ ] Chương trình hoặc script thực thi được cố định và có sẵn trong môi trường triển khai; `sys.executable` được kiểm tra khi dùng.
- [ ] Mỗi đối số là một phần tử riêng; trường hợp tên tệp có khoảng trắng được kiểm thử và không bật shell để chữa lỗi truyền đối số.
- [ ] Lựa chọn như đơn vị hoặc định dạng bị giới hạn theo tập cho phép; đầu vào sai bị từ chối trước khi tạo tiến trình.
- [ ] Đường dẫn nằm trong vùng dữ liệu đã định, đúng loại tệp; quyền truy cập phù hợp và giới hạn của kiểm tra trước chạy được ghi nhận.
- [ ] Timeout hữu hạn và số tiến trình đồng thời có giới hạn phù hợp với ứng dụng; chính sách với tác dụng phụ hoặc thử lại được xác định.
- [ ] Phân biệt được lỗi khởi chạy, lỗi mã thoát và timeout; không biến lỗi thành kết quả kích thước `0` hay dữ liệu rỗng.
- [ ] `stdout`/`stderr` được tách theo hợp đồng, mã hóa thống nhất và JSON được kiểm tra cấu trúc, kiểu, đơn vị cùng miền giá trị.
- [ ] Cách thu đầu ra phù hợp với kích thước dự kiến; không dùng `wait()` trước khi đọc các pipe có thể đầy hoặc capture dữ liệu không giới hạn.
- [ ] `cwd` và `env` được chọn có chủ đích, không phụ thuộc terminal của lập trình viên và không chuyển bí mật không cần thiết cho con.
- [ ] Kiểm thử bao phủ thành công, tệp rỗng, tệp thiếu, đầu vào bị từ chối, mã thoát khác `0`, timeout và phản hồi sai hợp đồng; log không lộ dữ liệu riêng tư.

## Ghi nhớ

Dữ liệu đi qua kênh đã định, chương trình thực thi là cố định, thời gian chờ hữu hạn, mã thoát được kiểm tra và đầu ra được xác thực trước khi dùng. Đây là nền tảng để đưa một công cụ dòng lệnh vào ứng dụng Python mà không biến mỗi lời gọi thành một giả định khó kiểm soát. Tách tiến trình không tự tạo môi trường cô lập; trong máy chủ web vẫn phải kiểm soát quyền, tài nguyên và cách xử lý tác vụ chặn.

## Tài liệu tham khảo

- [Python: subprocess — Subprocess management](https://docs.python.org/3/library/subprocess.html)
  Tra cứu `run`, `Popen`, `CompletedProcess`, các ngoại lệ, xử lý pipe, timeout và lưu ý về an toàn khi gọi chương trình ngoài.
- [Python: sys — System-specific parameters and functions](https://docs.python.org/3/library/sys.html)
  Tra cứu `sys.executable`, `sys.argv` và các luồng chuẩn để chọn trình thông dịch, nhận đối số và phân kênh dữ liệu.
- [Python: argparse — Parser for command-line options, arguments and subcommands](https://docs.python.org/3/library/argparse.html)
  Tra cứu `choices`, đối số vị trí và quy tắc `--` được tiện ích trong ví dụ dùng để phân tách tùy chọn.
- [Python: asyncio — Subprocesses](https://docs.python.org/3/library/asyncio-subprocess.html)
  Tra cứu `create_subprocess_exec` và cách tương tác với tiến trình con khi ứng dụng dùng event loop thay vì gọi chặn trực tiếp.
