# Reject leading dash: từ chối đối số bắt đầu bằng dấu gạch ngang để hạn chế argument injection

## 1. Vấn đề: tên file có thể bị hiểu thành một tùy chọn lệnh

Trong các công cụ dòng lệnh (CLI), ký tự gạch ngang ASCII `-` ở **đầu một argument** thường đánh dấu **option/flag**, ví dụ `-v`, `-o` hoặc `--help`. Khi ứng dụng chuyển dữ liệu bên ngoài làm đối số cho CLI, một giá trị tưởng là **tên file**, **chuỗi tìm kiếm** hoặc **định danh** có thể bị chương trình đích hiểu như một **chỉ dẫn thay đổi hành vi**.

**Argument injection**, hay cụ thể hơn trong tình huống này là **option injection**, xảy ra khi input không tin cậy đi vào giao diện lập luận của một chương trình theo cách làm thay đổi cấu trúc hoặc ngữ nghĩa các tham số mà ứng dụng không cho phép.

Ví dụ một ứng dụng cần kiểm tra nội dung tệp do server lựa chọn:

~~~text
Ý định của ứng dụng:
  file-tool FILE

Giá trị hợp lệ:
  report.txt

Giá trị cần xem xét:
  -v
  --help
  -o
~~~

Nếu `FILE` được chuyển trực tiếp từ client, chương trình có thể coi các giá trị có `-` đầu chuỗi là **tùy chọn điều khiển**, không phải tên file. Hành vi cụ thể tùy thuộc **parser argv của chính CLI**: có chương trình nhận chúng như flags; có chương trình yêu cầu giá trị cho flag; có chương trình xử lý như file; có chương trình từ chối.

**Reject leading dash** nghĩa là **từ chối một giá trị được dự kiến là đối số dữ liệu thuần nếu ký tự đầu tiên của nó là dấu gạch ngang ASCII `-`**, khi hợp đồng nghiệp vụ không cần những giá trị như vậy. Ví dụ: một dịch vụ yêu cầu tên tệp tải lên không được bắt đầu bằng `-`.

Bài này nằm trong chương **Argument injection** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module nghiên cứu các dạng injection khi dữ liệu không đáng tin bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi, trong SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection. Ở giao diện CLI, câu hỏi trọng tâm là: **một argument đang mang vai trò dữ liệu hay bị chương trình đích nâng thành option?**

> **Reject leading dash là một chính sách validation có ích đối với những trường phù hợp, không phải giải pháp phổ quát cho mọi command injection.** Hãy kết hợp nó với executable cố định, argv tách riêng, option delimiter đúng tài liệu, phân quyền tài nguyên và giới hạn môi trường thực thi.

### Sau bài học, bạn có thể

1. Phân biệt **shell injection**, **argument injection** và **option injection**.
2. Giải thích vì sao `shell=False` không đủ để ngăn một argument bị CLI hiểu là flag.
3. Chọn thời điểm hợp lý để **reject leading dash**, thay vì cấm tùy tiện mọi dữ liệu chứa dấu `-`.
4. Sử dụng dấu `--`, đường dẫn do server quản lý hoặc API thư viện để giảm rủi ro.
5. Viết hàm validation đúng kiểu, đúng thứ tự normalize và không làm sai tên file.
6. Kiểm thử các trường hợp `-x`, `--help`, `-`, chuỗi có khoảng trắng, Unicode, path và option parser nhiều tầng.

## 2. Shell injection và argument injection khác nhau thế nào?

Một câu lệnh có thể đi qua hai bộ phân tích khác nhau:

~~~mermaid
flowchart TD
    A["Nguồn không tin cậy<br/>request, CSV, webhook, AI"] --> B["Input contract + authorization"]
    B --> C["Ứng dụng gọi process"]
    C --> D{"Có sử dụng shell?"}
    D -->|Có| E["Shell parser<br/>quotes, redirects, pipeline"]
    D -->|Không| F["Chương trình đích nhận argv"]
    E --> F
    F --> G["CLI option/argument parser"]
    G --> H["Thao tác file, network, dữ liệu"]
    I["Reject leading dash<br/>khi contract phù hợp"] -. "kiểm soát operand" .-> G
    J["Dấu -- hoặc API thay CLI<br/>theo docs"] -. "giảm rủi ro" .-> G
    K["Sandbox + least privilege"] -. "giới hạn tác động" .-> H
~~~

- **Shell injection**: dữ liệu bị shell diễn giải như cú pháp lệnh, có thể ảnh hưởng command substitution, redirect hoặc các toán tử điều khiển.
- **Argument/option injection**: shell có thể **không tham gia**, nhưng **chương trình đích** diễn giải một token dữ liệu thành option hoặc subcommand không mong muốn.
- **Injection vào parser thứ cấp**: chương trình đích có thể nhận expression, script, URL, config hoặc response file trong một argument; lúc đó cần bảo vệ theo **ngữ pháp của parser thứ cấp**, không chỉ theo quy tắc dấu `-`.

Ví dụ với Python:

~~~python
import subprocess

# Tách arguments và không qua shell.
subprocess.run(
    ["/usr/bin/example-tool", user_filename],
    shell=False,
    check=True,
)
~~~

Đoạn mã trên tránh việc ứng dụng **tự tạo shell command string**. Nhưng nếu `user_filename` bắt đầu bằng `--option`, kết quả phụ thuộc vào parser của `example-tool`. `shell=False` không khiến tất cả arguments trở thành những literal file operands.

Đây cũng là lý do **chỉ kiểm tra xem code có dùng `shell=True` hay không là chưa đủ** khi review một endpoint chạy công cụ ngoài.

## 3. Dấu gạch ngang ở vị trí nào mới có ý nghĩa?

Chính sách “reject leading dash” xét **ký tự đầu tiên của một giá trị mà ứng dụng muốn dùng làm operand**.

| Giá trị | Bắt đầu bằng ASCII `-`? | Nên xử lý thế nào? |
| --- | --- | --- |
| `report.txt` | Không | Có thể hợp lệ nếu đúng schema và quyền |
| `-report.txt` | Có | Từ chối nếu filename policy không cho dấu gạch ngang đầu |
| `--help` | Có | Từ chối nếu trường là tên file hoặc mã dữ liệu thuần |
| `-` | Có | Từ chối hoặc có quy tắc đặc biệt; nhiều CLI dùng `-` cho stdin/stdout |
| `report-2026.txt` | Không | Dấu gạch ngang ở giữa thường không liên quan chính sách này |
| `report - draft.txt` | Không | Không phải “leading dash”, vẫn cần chính sách tên file/đường dẫn |
| ` -report.txt` | Ký tự đầu là khoảng trắng | Có thể thành leading dash **sau khi trim**; phải xác định chuẩn hóa |
| `−report.txt` | Không — ký tự đầu là Unicode minus khác ASCII hyphen-minus | Có thể cần chính sách Unicode nếu downstream normalize |
| `/srv/uploads/-report.txt` | Không bắt đầu bằng `-` ở **toàn đường dẫn** | Có thể là file path hợp lệ; đánh giá operand theo CLI và path policy |

**Hai điều dễ nhầm:**

1. Chuỗi chứa dấu `-` **ở giữa** không tự trở thành option. Ví dụ mã đơn `ORD-2026` có thể hoàn toàn hợp lệ.
2. Một đường dẫn tuyệt đối bắt đầu bằng `/` trên POSIX, nhưng tên file cơ sở (*basename*) có thể bắt đầu bằng `-`. Quy tắc validation tên file và cách CLI diễn giải toàn bộ path là hai điều cần kiểm tra riêng.

Một CLI có thể cho phép filename bắt đầu bằng `-` nếu nó được truyền ở vị trí được bảo vệ bởi `--` hoặc dưới dạng đường dẫn phù hợp. Vì thế, **reject leading dash là lựa chọn của input contract**, không phải yêu cầu bắt buộc cho mọi ứng dụng.

## 4. Vì sao CLI có thể hiểu một operand là option?

Hầu hết chương trình dòng lệnh nhận một mảng arguments (*argv*) và dùng logic riêng để hiểu ý nghĩa từng token.

Ví dụ mô hình:

~~~text
argv[0] = "/usr/bin/tool"
argv[1] = "--output"
argv[2] = "/srv/jobs/result.txt"
argv[3] = "input.txt"
~~~

`--output` được lập trình viên cố ý chỉ định để điều khiển công cụ. `input.txt` là một operand dữ liệu. Nhưng nếu người gửi có quyền quyết định `argv[3]` và truyền `--another-mode`, parser có thể coi nó là một option khác, tùy cách parser hoạt động.

Một số biến thể thường gặp:

- **Short option** bắt đầu bằng một dấu `-`, ví dụ `-v`.
- **Long option** bắt đầu bằng `--`, ví dụ `--verbose`.
- **Option gộp** như `-abc` có thể được tách thành nhiều cờ.
- **Option nhận giá trị** như `-o FILE` hoặc `--output=FILE` có thể thay đổi nơi ghi.
- **Giá trị đơn `-`** có thể mang nghĩa stdin hoặc stdout ở nhiều utility.
- **Response file** hoặc tiền tố khác (ví dụ `@file`) có thể kích hoạt cách đọc arguments bổ sung.
- **Subcommand** làm xuất hiện một parser cấp hai có cách hiểu `--`/option riêng.

Điều này cho thấy một argument **không mang ý nghĩa an toàn chỉ vì nó được truyền bằng array**; cần biết cả **hợp đồng của program**.

## 5. Khi nào nên áp dụng Reject leading dash?

Chính sách này thích hợp khi **nghiệp vụ không có lý do để chấp nhận tên/giá trị bắt đầu bằng ASCII `-`**.

Ví dụ:

- Tên file hiển thị do người dùng nhập phải thuộc một định dạng tên đơn giản và không có `-` đầu.
- Mã export/import nội bộ chỉ dùng chữ, số, gạch dưới và dấu gạch nối không ở đầu.
- Một CLI cũ chỉ hỗ trợ nhận operand theo cách có thể hiểu tên bắt đầu `-` là option, và không có API an toàn hơn.
- Một service phải xử lý một filename legacy không cho dấu gạch ngang ở đầu theo contract đã công bố.

Một thiết kế hợp lý cần **thông báo lỗi rõ ràng**, không im lặng xóa dấu `-` làm thay đổi dữ liệu.

Ví dụ input filename:

~~~text
Được phép theo một chính sách minh họa:
  payroll-2026.csv
  report_final.txt

Không được phép theo chính sách đó:
  -payroll.csv
  --help
  -
~~~

Chính sách có thể khác nếu người dùng đang xử lý **mã nguồn, tài liệu kỹ thuật, chuỗi tìm kiếm hoặc tên file POSIX hợp lệ**. Đối với text tự do, việc chặn mọi giá trị có `-` đầu có thể gây false positive; lúc ấy nên bảo vệ bằng **argv và `--` theo CLI**, hoặc xử lý bằng thư viện thay vì đặt giới hạn dữ liệu tùy tiện.

### 5.1. Không lẫn validation với escaping

- **Validation (reject)**: từ chối một giá trị không thuộc tập giá trị ứng dụng chấp nhận.
- **Escaping/encoding**: biểu diễn giá trị trong một ngữ cảnh cú pháp mà không thay đổi vai trò dữ liệu.
- **Binding/API structure**: truyền giá trị riêng khỏi cấu trúc điều khiển khi API hỗ trợ.
- **Authorization**: xác định caller có quyền truy cập tài nguyên nào.

Reject leading dash là **validation**. Nó **không thay thế** cách truyền argv, option delimiter, quyền file, sandbox hoặc parser-safe API.

## 6. Python: viết validator tránh sửa dữ liệu

Giả sử API upload cho người dùng đặt một **display filename** trong chính sách hạn chế, và dữ liệu này cũng được hiển thị ở hệ thống quản trị. Hàm sau minh họa cách từ chối ASCII leading dash ở field filename.

~~~python
def validate_upload_basename(value: object) -> str:
    if type(value) is not str:
        raise ValueError("Filename must be a string")

    # Không tự trim: tên đã được nhập phải đúng contract.
    if not (1 <= len(value) <= 128):
        raise ValueError("Invalid filename length")

    # Bước này áp dụng cho basename, không nhận full path từ client.
    if value in {".", ".."}:
        raise ValueError("Reserved filename")

    # Tránh cả separator POSIX lẫn Windows.
    if "/" in value or "\\" in value or "\x00" in value:
        raise ValueError("Expected a basename, not a path")

    if value.startswith("-"):
        raise ValueError("Filename may not start with '-'")

    # Ví dụ sản phẩm này không nhận whitespace đầu/cuối.
    if value != value.strip():
        raise ValueError("Leading/trailing whitespace is not allowed")

    return value
~~~

**Điểm quan trọng:**

1. Kiểm tra kiểu nghiêm ngặt, không chấp nhận object/array/null và không ép `str(value)` tùy ý.
2. Hạn chế kích thước trước khi xử lý.
3. Không cho client gửi đường dẫn có `/` hoặc `\` nếu API chỉ nhận basename.
4. Dùng `value.startswith("-")` để kiểm tra đúng **ký tự ASCII ở đầu**, không vô tình từ chối `report-2026.txt`.
5. Không gọi `lstrip("-")` để “sửa” tên; làm vậy có thể khiến hai tên khác nhau **trùng nhau**, sai chữ ký/hash hoặc dẫn tới ghi đè.
6. Phân biệt tên hiển thị với **đường dẫn lưu trữ thật**: validator này không phải authorization và không đảm bảo an toàn lưu file.

Test hành vi:

~~~python
import pytest

@pytest.mark.parametrize("name", [
    "-report.csv",
    "--help",
    "-",
    "-o",
])
def test_reject_leading_dash(name):
    with pytest.raises(ValueError):
        validate_upload_basename(name)

@pytest.mark.parametrize("name", [
    "report-2026.csv",
    "draft_01.txt",
    "Nguyen-Van-A.txt",
])
def test_accept_normal_basename(name):
    assert validate_upload_basename(name) == name

def test_reject_embedded_path():
    with pytest.raises(ValueError):
        validate_upload_basename("../report.csv")
~~~

Các test này chỉ chứng minh **contract của hàm**. Để chống option injection thực tế còn phải kiểm tra **CLI, vị trí argument, separator và binary version** được sử dụng ở production.

## 7. Thứ tự normalize và validate quyết định kết quả

Một trường `" -report.csv"` bắt đầu bằng khoảng trắng, không bắt đầu bằng `-`. Nếu hệ thống **trim** trước khi dùng với CLI, giá trị cuối trở thành `"-report.csv"` và có thể đi vào parser như option.

Có hai chiến lược hợp lý, nhưng phải **nhất quán**:

**Chiến lược A — Không tự đổi tên:** bắt buộc client gửi tên không có whitespace đầu/cuối; từ chối nếu sai. Hàm ở mục 6 minh họa cách này.

**Chiến lược B — Chuẩn hóa có chủ đích:** nếu sản phẩm cần trim, thực hiện trim **một lần trước khi validate**, kiểm tra leading dash trên giá trị **sẽ thực sự được lưu/dùng**, rồi dùng đúng giá trị đó ở sink.

~~~python
def normalize_and_validate_label(raw: object) -> str:
    if type(raw) is not str:
        raise ValueError("Expected text")

    normalized = raw.strip()

    if not (1 <= len(normalized) <= 64):
        raise ValueError("Invalid length")

    if normalized.startswith("-"):
        raise ValueError("Leading dash is not allowed")

    return normalized
~~~

**Không được** validate input cũ rồi để một tầng khác tiếp tục decode/trim/normalize và dùng giá trị đã thay đổi. Đặc biệt, Unicode normalization, URL decoding hoặc tách token ở một lớp adapter có thể làm dữ liệu cuối khác dữ liệu được kiểm tra.

### 7.1. Unicode minus khác ASCII hyphen-minus

Chuỗi có ký tự `−` (Unicode minus) hoặc `－` (fullwidth hyphen-minus) không bắt đầu bằng ký tự ASCII `-` theo `startswith("-")`. Trong nhiều CLI thông thường, các ký tự đó **không được coi là ASCII option prefix**. Tuy vậy, nếu ứng dụng hoặc một thư viện thực hiện compatibility normalization như NFKC trước khi truyền argument, một số ký tự tương tự có thể chuyển thành `-`.

Vì thế:

- Xác định **biểu diễn cuối cùng** mà CLI nhận.
- Normalize trước khi kiểm tra nếu contract của ứng dụng yêu cầu normalize.
- Không suy ra mọi ký tự nhìn giống dấu trừ đều là option prefix của mọi CLI.
- Nếu nghiệp vụ cần ASCII slug, dùng **allowlist định dạng** thay vì một denylist Unicode bất tận.
- Test Unicode và encoding trên đúng runtime/OS.

### 7.2. Đừng tự động bỏ dấu gạch ngang

~~~python
# KHÔNG nên sửa dữ liệu theo cách âm thầm:
safe_name = user_name.lstrip("-")
~~~

Hai tên `"-invoice.csv"` và `"invoice.csv"` có thể biến thành một tên, gây **collision**, mất tính toàn vẹn, sai cache key hoặc ghi đè. Cách đúng là từ chối theo contract và trả thông báo để người dùng chọn tên khác, hoặc dùng một **tên lưu trữ riêng do server sinh**.

## 8. Dấu --: bảo vệ operand theo cú pháp của CLI

Nhiều chương trình trên hệ Unix hỗ trợ **end-of-options delimiter** `--`. Các arguments **sau** dấu đó được xử lý như operands thay vì options theo contract của utility.

Ví dụ với **GNU grep** trên Linux:

~~~text
grep -F -- PATTERN FILE
~~~

Trong mẫu này:

- `-F` là flag được server chủ đích chỉ định: tìm kiếm chuỗi literal thay vì regular expression.
- `--` yêu cầu GNU grep dừng phân tích options ở những vị trí tiếp theo.
- `PATTERN` và `FILE` là operands; nếu PATTERN bắt đầu `-`, nó không tự biến thành grep option.

Ví dụ Python:

~~~python
from pathlib import Path
import subprocess

GREP_BIN = "/usr/bin/grep"  # Đường dẫn do deployment kiểm soát.

def search_fixed_string(term: str, server_file_path: Path):
    if type(term) is not str or not (1 <= len(term) <= 100):
        raise ValueError("Invalid term")

    completed = subprocess.run(
        [GREP_BIN, "-F", "--", term, str(server_file_path)],
        shell=False,
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )

    if completed.returncode == 1:
        return []  # grep: không có dòng khớp.
    if completed.returncode != 0:
        raise RuntimeError("Search tool failed")

    # Ví dụ đơn giản: production cần cap lượng stdout.
    return completed.stdout.splitlines()
~~~

Ở đây **không cần từ chối term bắt đầu bằng dấu `-`** nếu sản phẩm muốn hỗ trợ chuỗi tìm kiếm đó và GNU grep được gọi đúng contract. Đồng thời, `server_file_path` phải được lấy từ tài nguyên đã xác minh quyền. Đây là minh họa vì sao **reject leading dash không nên trở thành quy tắc cấm mọi dấu gạch ngang**.

**Cảnh báo:**

- Không phải mọi CLI đều hỗ trợ `--`.
- Một số CLI có nhiều tầng parser cho **subcommand**; `--` đặt sai vị trí có thể không có ý nghĩa dự kiến.
- Nếu argument trước `--` đã được ghép từ input, delimiter đến sau không sửa lỗi đó.
- Một số utility gán ý nghĩa đặc biệt cho operand `-` hoặc nhận expression/script ở vị trí khác, dù đã kết thúc option parsing.
- Khi thay đổi công cụ, version hoặc OS, phải kiểm tra lại hành vi `--` theo tài liệu và test thực tế.

## 9. Đường dẫn tuyệt đối, ./ và tên bắt đầu bằng dấu gạch ngang

Trên hệ POSIX, nếu utility nhận file path, một tên tương đối như `-report.txt` có thể bị option parser hiểu sai. Một đường dẫn có tiền tố rõ ràng như `./-report.txt` thường không bắt đầu bằng dấu `-` và được nhiều utility coi là path operand.

Tuy nhiên:

1. `./` **không thay thế kiểm tra quyền hoặc giới hạn đường dẫn**.
2. Tiền tố `./` chỉ có nghĩa theo **working directory hiện tại**; nếu cwd không tin cậy, file có thể khác dự kiến.
3. Trên Windows, quy tắc path/executable/parser khác POSIX.
4. Một số CLI có cú pháp riêng cho file operand, không theo quy tắc thông thường.
5. Một path tuyệt đối `/srv/uploads/-report.txt` có thể phù hợp với parser option kiểu POSIX dù basename chứa `-`; vẫn phải kiểm soát quyền và nội dung file.
6. Dùng phép nối path thủ công hoặc thêm prefix để “chữa” dữ liệu của client có thể che khuất lỗi path traversal.

**Lựa chọn tốt hơn cho ứng dụng web:** cho client gửi **asset ID**, server tra cứu file thuộc tenant/owner, lấy đường dẫn lưu trữ đã quản lý và truyền qua argv theo hợp đồng CLI. Khi cần cấm leading dash trong **display filename**, đó là chính sách của tên hiển thị, không nhất thiết là yêu cầu của đường dẫn lưu trữ.

## 10. Không nên chỉ dựa vào dấu gạch ngang

Reject leading dash giúp ngăn một số input trở thành **option token**, nhưng không giải quyết tất cả đường injection.

| Lỗi còn lại | Ví dụ tình huống | Phòng vệ cần có |
| --- | --- | --- |
| **Shell injection** | Ghép tên đã validate vào `sh -c` | Không dùng shell; argv/API trực tiếp |
| **Subcommand injection** | Client chọn `operation` như tên subcommand | Enum/mapping server-controlled |
| **Response-file parsing** | CLI dùng tiền tố `@` để đọc một file arguments | Không cho input điều khiển response files |
| **Expression injection** | Một operand là query, template hoặc script | Parser-safe API, AST hoặc cú pháp cố định |
| **Option value misuse** | Giá trị sau một flag được dùng làm path đích | Kiểm soát mục đích và quyền path |
| **Path traversal** | Filename chứa `../` | Asset authorization, path/handle-safe APIs |
| **Binary hijack** | Tên executable được tìm qua PATH có thể ghi | Fixed executable, quyền thư mục tin cậy |
| **Resource exhaustion** | Input lớn khiến CLI chạy quá lâu | Timeout, output cap, quota, rate limits |
| **Authorization bypass** | Đúng file syntax nhưng thuộc tenant khác | Kiểm tra quyền trên object |
| **Output injection** | CLI trả text chứa HTML hoặc chỉ dẫn AI | Output encoding và kiểm tra sink kế tiếp |

Một input `"report.txt"` **không bắt đầu bằng `-`** nhưng vẫn có thể tham chiếu tới file không được phép. Một input `"--help"` có thể bị từ chối theo filename policy nhưng ứng dụng vẫn nguy hiểm nếu nó cho phép client thay đổi executable.

**An toàn phải được đánh giá từ chuỗi thao tác thực tế**, không từ một regex đơn lẻ.

## 11. Quyết định nơi áp dụng kiểm tra leading dash

Chỉ nên kiểm tra ở những trường **có ý nghĩa như một operand data**, không dùng một hàm toàn cục cho mọi text.

Ví dụ API báo cáo:

~~~json
{
  "report_id": "rpt_123",
  "output_name": "report-2026.pdf",
  "format": "pdf"
}
~~~

Một thiết kế tốt:

- `report_id` được validate theo ID schema, rồi xác minh tenant/owner; không nhận raw path từ client.
- `output_name` là tên hiển thị có chính sách cụ thể: có thể cấm leading dash, slash, NUL và whitespace đầu/cuối.
- `format` là enum với các giá trị hữu hạn.
- CLI được gọi bằng binary cố định và flags do server tạo; client không được gửi `argv` hoặc `command`.
- Output path thật là đường dẫn **server-generated** trong storage được phân quyền.
- Nếu chỉ có nhu cầu tạo PDF, ưu tiên PDF library thay cho shell/CLI khi đáp ứng yêu cầu.

Một chính sách chỉ cấm leading dash mà vẫn cho `output_name` là đường dẫn tuyệt đối, tên thiết bị đặc biệt hoặc tên chứa separator sẽ không phù hợp cho API này. Kiểm tra `-` phải nằm trong **validation theo kiểu dữ liệu**, không tách khỏi ngữ cảnh.

## 12. Node.js: validation riêng và execFile không shell

Trong Node.js, `exec` nhận command string để chạy qua shell; `execFile` và `spawn` thường thực thi chương trình trực tiếp khi không bật `shell`.

Ví dụ validator cho basename:

~~~javascript
function validateBasename(value) {
  if (typeof value !== "string" ||
      value.length < 1 ||
      value.length > 128) {
    throw new Error("Invalid filename");
  }

  if (value === "." || value === ".." ||
      value.includes("/") || value.includes("\\") ||
      value.includes("\u0000")) {
    throw new Error("Expected a basename");
  }

  if (value.startsWith("-")) {
    throw new Error("Leading dash is not allowed");
  }

  if (value.trim() !== value) {
    throw new Error("Whitespace at ends is not allowed");
  }

  return value;
}
~~~

Nếu đã có **server-selected absolute path** cho file và CLI hỗ trợ `--`, có thể gọi trực tiếp:

~~~javascript
const { execFile } = require("node:child_process");

function inspectFile(serverPath, onDone) {
  execFile(
    "/usr/bin/file",
    ["--", serverPath],
    {
      shell: false,
      timeout: 5000,
      maxBuffer: 128 * 1024,
    },
    onDone
  );
}
~~~

Ví dụ này giả định **GNU/Unix file utility** với hợp đồng options tương ứng trên hệ triển khai; phải xác minh `--` ở version thực tế. Nếu chỉ cần biết MIME type, cân nhắc thư viện parser đã thẩm định và không cho kết quả của `file` quyết định quyền/loại nội dung một cách tuyệt đối.

`maxBuffer` giới hạn dữ liệu được thu qua API callback; còn phải xem exit status, resource limits, cách xử lý stderr và dữ liệu không tin cậy từ file. Trên Windows, batch script `.cmd/.bat` có thể kích hoạt command processor theo cơ chế khác; không suy ra mọi tình huống `shell:false` đều giống Linux.

### 12.1. Không tự tạo option từ input

~~~javascript
// KHÔNG AN TOÀN VỀ CẤU TRÚC: caller tự chọn option.
const args = [req.body.option, serverPath];

// NÊN: chọn feature từ enum, còn argv là literal của server.
const SUPPORTED_MODES = {
  brief: ["--brief"],
  detailed: ["--details"],
};
const modeArgs = SUPPORTED_MODES[req.body.mode];
if (!modeArgs) throw new Error("Unsupported mode");
const args = [...modeArgs, "--", serverPath];
~~~

Đây là **mẫu cấu trúc giả định**: chỉ dùng khi công cụ thật hỗ trợ `--brief`, `--details` và `--` đúng như tài liệu. Việc từ chối leading dash trong `serverPath` không bảo vệ một field `option` mà client đã được phép điều khiển trực tiếp.

## 13. Java ProcessBuilder và Go os/exec

**Java**:

~~~java
import java.util.List;

public final class SafeOperand {
    public static String requireBasename(String name) {
        if (name == null || name.isEmpty() || name.length() > 128) {
            throw new IllegalArgumentException("Invalid filename");
        }
        if (name.startsWith("-") || name.equals(".") || name.equals("..")
                || name.contains("/") || name.contains("\\")) {
            throw new IllegalArgumentException("Invalid basename");
        }
        return name;
    }

    public static Process startKnownTool(String serverSelectedPath)
            throws java.io.IOException {
        return new ProcessBuilder(List.of(
            "/usr/bin/file", "--", serverSelectedPath
        )).start();
    }
}
~~~

**Go**:

~~~go
package example

import (
    "context"
    "errors"
    "os/exec"
    "strings"
)

func RequireBasename(name string) (string, error) {
    if name == "" || len(name) > 128 ||
        name == "." || name == ".." ||
        strings.HasPrefix(name, "-") ||
        strings.ContainsAny(name, "/\\") {
        return "", errors.New("invalid basename")
    }
    return name, nil
}

func Inspect(ctx context.Context, serverPath string) error {
    cmd := exec.CommandContext(
        ctx, "/usr/bin/file", "--", serverPath,
    )
    return cmd.Run()
}
~~~

Các ví dụ nhấn mạnh:

- Validation áp dụng cho **giá trị đúng kiểu và đúng contract**, không phải mọi string.
- Program path và argv structure do server kiểm soát.
- Dấu `--` chỉ dùng vì utility minh họa hỗ trợ; đọc tài liệu thực tế trước khi áp dụng.
- `ProcessBuilder` và `exec.CommandContext` không tự xác minh quyền đối với `serverSelectedPath`.
- Code rút gọn chưa triển khai timeout, process output handling, quota hoặc sandbox; production phải bổ sung.
- Trong Java, `List.of` yêu cầu runtime Java phù hợp; trong Go, `len(name)` đo số byte UTF-8, nên cần kiểm tra đúng đơn vị byte/ký tự theo contract nếu cho phép Unicode.

Điều quan trọng không phải chọn một ngôn ngữ cụ thể, mà là **không trao cho input quyền quyết định option của chương trình đích**.

## 14. Case study: dịch vụ chuyển đổi file qua CLI

Một hệ thống nhận file từ nhiều tenant. Khi người dùng yêu cầu tạo bản xem trước, backend gọi một công cụ chuyển đổi file.

### 14.1. Thiết kế chưa an toàn

~~~python
# Không an toàn: đầu vào client dùng trực tiếp làm filename.
display_name = request_data["filename"]

subprocess.run(
    ["/opt/tools/converter", display_name],
    shell=False,
    check=True,
)
~~~

Dù không có shell, chương trình đích có thể diễn giải `display_name` như option nếu nó bắt đầu bằng `-`. Ngoài ra, client có thể chọn đường dẫn không được phép hoặc nội dung tệp gây lỗi parser.

### 14.2. Bản sửa tại input boundary

Nếu contract yêu cầu basename đơn giản:

~~~python
display_name = validate_upload_basename(
    request_data["filename"]
)
~~~

Điều này làm các giá trị `"--help"` hoặc `"-o"` bị từ chối từ đầu và giúp sản phẩm có chính sách tên rõ ràng.

**Nhưng vẫn chưa đủ để triển khai:** ứng dụng không nên dựa vào `display_name` để mở file. Một file thật phải được định danh bằng asset ID và được tra cứu theo quyền:

~~~python
def convert_authorized_asset(actor, asset_id, storage, runner):
    # Hai interface dưới là mã nghiệp vụ giả định.
    asset = storage.find_authorized_asset(actor, asset_id)

    input_path = asset.server_managed_path
    output_path = storage.new_private_output_path(actor)

    return runner.convert(
        input_path=input_path,
        output_path=output_path,
    )
~~~

`runner.convert` nên dùng API library hoặc direct process với binary cố định, option allowlist, đường dẫn nội bộ và policy tài nguyên. Không để `display_name` trở thành command, cwd hoặc output path của hệ điều hành.

### 14.3. Ràng buộc thực tế của converter

Nếu công cụ không hỗ trợ `--`, có thể cân nhắc:

- Truyền **đường dẫn tuyệt đối do server quản lý** và xác minh parser hiểu nó như path.
- Sử dụng API thư viện thay công cụ đó.
- Viết adapter sử dụng giao diện stdin/file descriptor nếu utility hỗ trợ.
- Không cho client truyền raw filename hay flag.
- Chạy trong sandbox với filesystem ít quyền.

**Không tự sửa tên không hợp lệ bằng `lstrip("-")`**, vì điều đó làm mất ý nghĩa tên, có thể tạo collision và khiến audit khó đối chiếu.

## 15. Kiểm thử Reject leading dash: cả chính sách và hành vi thật

Một test tốt phải phân biệt:

- **Unit test validation**: giá trị không hợp lệ bị từ chối trước khi đến utility.
- **Unit test invocation**: executable, argv và `shell` options giữ nguyên cấu trúc do server quyết định.
- **Integration test**: dùng đúng utility/version/OS trong môi trường cô lập để xác nhận không có flag ngoài dự kiến.
- **Authorization test**: cùng filename nhưng asset thuộc tenant khác không bị truy cập.
- **Resource test**: utility không chạy vô hạn, không tràn stdout/stderr và không dùng quyền quá rộng.

### 15.1. Test ma trận

| Input hoặc điều kiện | Đánh giá mong đợi |
| --- | --- |
| `-x` | Bị từ chối nếu trường operand có policy reject leading dash |
| `--help` | Bị từ chối theo cùng policy |
| `-` | Bị từ chối trừ khi contract có ngữ nghĩa stdin/stdout được thiết kế rõ |
| `name-2026.txt` | Không bị từ chối **chỉ vì** có dấu `-` ở giữa |
| `" -x"` | Không được qua validation rồi trim sau; xử lý nhất quán |
| `"－x"` fullwidth | Kiểm tra normalize/encoding trước khi quyết định |
| `"../file.txt"` | Bị từ chối ở field basename; không chỉ kiểm leading dash |
| `"dir/-file.txt"` | Bị từ chối nếu input chỉ được phép là basename |
| Filename có dấu cách, Unicode | Chỉ bị từ chối nếu contract tương ứng quy định |
| Tên rỗng / null / object | Bị từ chối theo schema |
| `--` ở vị trí option delimiter | Được dùng chỉ khi utility hỗ trợ đúng |
| CLI không hỗ trợ `--` | Không được dựa vào delimiter giả |
| CLI có subcommand | Đặt kiểm soát đúng parser/subcommand cụ thể |
| Input có prefix khác `@` | Không nhầm reject leading dash với chặn response-file semantics |
| Program path từ client | Bị từ chối; server chọn binary |
| Raw flags từ client | Bị từ chối/cho phép có giới hạn bằng enum |
| Asset ID tenant khác | Không được mở dù filename hợp lệ |
| Utility bị treo / output lớn | Timeout, output cap và cleanup hoạt động |

### 15.2. Mock test việc truyền argv

Giả sử handler đã xác minh quyền file và chọn path nội bộ:

~~~python
import subprocess

def call_inspector(server_path: str):
    return subprocess.run(
        ["/usr/bin/file", "--", server_path],
        shell=False,
        check=True,
        timeout=5,
    )
~~~

Test:

~~~python
from unittest.mock import patch

def test_inspector_has_fixed_argv():
    path = "/srv/uploads/-report.txt"

    with patch("subprocess.run") as mocked:
        call_inspector(path)

    args, kwargs = mocked.call_args
    assert args[0] == ["/usr/bin/file", "--", path]
    assert kwargs["shell"] is False
    assert kwargs["timeout"] == 5
~~~

Test này không gọi lệnh thật; nó chứng minh **hàm Python đang tạo đúng argv**. Để bảo đảm utility hiểu `--` và path operand, cần test tích hợp trên **đúng binary và version** được triển khai.

### 15.3. Test nên quan sát nhiều hơn exit code

Một CLI có thể trả exit code 0 dù đã thực hiện một hành động khác ý định. Vì vậy test tích hợp cần đối chiếu:

1. **Executable thực sự được chạy** có đúng đường dẫn được pin hay không.
2. **argv** có giữ một data operand ở đúng vị trí không.
3. **Chương trình có kích hoạt option ngoài allowlist** hay không.
4. **File input/output** có đúng asset và tenant đã được authorize không.
5. **stdout/stderr** có bị giới hạn, không lộ dữ liệu nhạy cảm hoặc HTML không được encode không.
6. **Timeout, quota và sandbox** có chặn tiến trình vượt giới hạn không.

Trong test an toàn, dùng dữ liệu giả, đường dẫn vô hại và process sandbox; không cần sử dụng lệnh phá hoại để chứng minh chính sách.

## 16. Các lỗi dễ mắc khi triển khai

**“Từ chối mọi dấu gạch ngang ở bất kỳ vị trí nào.”** Quá rộng. `report-2026.txt` không phải một option chỉ vì chứa `-` ở giữa. Chỉ định nghĩa policy đúng cho field và ngữ cảnh.

**“Bắt đầu bằng whitespace thì an toàn.”** Có thể sai nếu một tầng khác trim trước khi gọi CLI. Luôn validate trên **biểu diễn cuối cùng** được sử dụng.

**“Cứ có `--` là an toàn tuyệt đối.”** Không. Utility có thể không hỗ trợ, đặt sai vị trí, có parser con hoặc có cú pháp đặc biệt cho operands.

**“`shell=False` loại bỏ option injection.”** Không. Nó tránh shell parser mặc định, nhưng chương trình đích vẫn parse argv.

**“Đã cấm leading dash nên có thể cho client chọn binary.”** Không. Việc chọn chương trình, flags và subcommands là một ranh giới quyền riêng.

**“Dùng path tuyệt đối thì khỏi kiểm tra tenant.”** Sai. Path là cấu trúc tài nguyên, không chứng minh quyền của actor.

**“Xóa dấu `-` ở đầu là cách an toàn hơn từ chối.”** Dễ tạo collision, thay đổi dữ liệu và mâu thuẫn giữa database với filesystem. Tốt hơn là thông báo lỗi hoặc tạo tên lưu trữ do server quyết định.

**“Unicode dash nào cũng tương đương ASCII hyphen-minus.”** Không. CLI thường xét bytes/ký tự cụ thể; normalize và encoding phải được hiểu rõ. Khi hợp đồng chỉ cho ASCII slug, dùng allowlist rõ ràng.

**“Tên đã nằm trong database nên đáng tin.”** Dữ liệu có thể đến từ file import hoặc client trong quá khứ. Khi được dùng làm argv ở sink mới, phải áp lại policy và quyền phù hợp.

**“Đã kiểm tra một CLI thì mọi CLI khác giống nhau.”** Không. Mỗi chương trình có parser riêng; version, hệ điều hành và subcommand có thể thay đổi ngữ nghĩa argument.

## 17. Checklist code review

1. Trường nào từ request, file, webhook, DB hoặc AI đi thành **CLI operand**?
2. Trường đó là **data**, filename, path, option, command hay expression của một parser khác?
3. Contract có thực sự cần cấm ASCII leading dash không? Có làm hỏng dữ liệu hợp lệ không?
4. Nếu cấm, đã dùng kiểm tra chính xác như `startswith("-")` trên **giá trị cuối cùng** chưa?
5. Có normalize/decode/trim ở tầng sau validation không? Có kiểm thử Unicode và separator không?
6. Có từ chối input sai thay vì tự `lstrip("-")` hay đổi dữ liệu không?
7. Có tránh shell command string; dùng binary cố định và argv array không?
8. Chương trình đích hỗ trợ `--` không, và delimiter có ở đúng parser/vị trí không?
9. Nếu CLI không hỗ trợ `--`, có adapter/path API hoặc thư viện thay thế không?
10. Flags, subcommand, expression, response file hoặc config có nguồn nào bị user kiểm soát không?
11. Filename có chỉ là **basename**? Asset/path thực có đến từ server và được authorize theo tenant không?
12. `PATH`, cwd, env, executable version, symlink và filesystem permissions có được kiểm soát không?
13. Có timeout, output cap, sandbox, least privilege và concurrency limit không?
14. Unit test validation/invocation và integration test CLI thật có kiểm tra cả positive/negative cases không?
15. Output/log từ công cụ được xử lý như dữ liệu không tin cậy ở sink HTML, SQL, AI tiếp theo chưa?

## 18. Bài tập vận dụng

### Bài 1 — Reject leading dash đúng ngữ cảnh

Một API chỉ cho phép upload tên file đơn giản. Người dùng gửi `-annual.csv`, `annual-2026.csv`, `--help` và `" -annual.csv"`.

**Yêu cầu:** thiết kế policy chấp nhận/từ chối nhất quán, không xóa ký tự làm đổi tên. Giải thích vị trí của trim và Unicode normalization trước validation.

### Bài 2 — Vì sao argv chưa đủ?

Code:

~~~python
subprocess.run(["/opt/tools/validator", user_filename], shell=False)
~~~

**Câu hỏi:** tại sao đây chưa phải thiết kế an toàn hoàn chỉnh? Nêu sự khác nhau giữa shell injection và parser option injection; đề xuất cách kiểm tra filename, binary, quyền file và option delimiter theo docs.

### Bài 3 — Dấu -- và dữ liệu hợp lệ

Một công cụ tìm text trên Linux dùng GNU grep, cần cho phép người dùng tìm chuỗi bắt đầu bằng `-`.

**Yêu cầu:** giải thích vì sao cấu trúc `grep -F -- PATTERN FILE` phù hợp hơn việc từ chối mọi pattern có `-`. Khi nào vẫn cần cấm leading dash đối với filename?

### Bài 4 — Tên file và đường dẫn thật

Hệ thống lưu `display_name` do người dùng nhập, nhưng file thật nằm trong storage đa tenant.

**Yêu cầu:** thiết kế API chỉ nhận `asset_id` khi xử lý file, kiểm tra quyền actor rồi truyền server-selected path cho CLI. Nêu cách không để display name biến thành tùy chọn hay đường dẫn tùy ý.

### Bài 5 — Parser thứ cấp

Một CLI nhận một argument không bắt đầu bằng dấu `-` nhưng nội dung argument là **biểu thức template** được chương trình đánh giá.

**Câu hỏi:** reject leading dash có giải quyết nguy cơ không? Cần phân biệt những interpreter/sink nào và đặt validation/binding ở đâu?

## 19. Tổng kết

**Reject leading dash** là quy tắc đơn giản nhưng có ích để giảm **argument/option injection** khi một trường dữ liệu (như basename hoặc mã nội bộ) **không cần và không được phép bắt đầu bằng ASCII `-`**. Nó ngăn các giá trị như `--help` hoặc `-o` đi qua API như một operand “bình thường” theo một contract đã xác định.

Đây là **một lớp validation**, không thay thế cấu trúc lời gọi tiến trình. Phòng thủ đáng tin cậy cần **không dùng shell khi không cần, chọn executable cố định, truyền argv tách riêng, dùng `--` theo đúng tài liệu CLI, kiểm soát option/subcommand, chọn file từ asset được authorize, kiểm soát PATH/cwd/env và chạy với least privilege, timeout, sandbox**. Với những ứng dụng cần giữ tên hoặc text bắt đầu bằng `-`, hãy dùng cơ chế truyền dữ liệu an toàn thay vì chặn nhầm.

Nguyên tắc xuyên suốt module phòng chống injection vẫn giữ nguyên: **dữ liệu không tin cậy không được trở thành cú pháp điều khiển**. Ở CLI đó có thể là một option, ở SQL là query fragment, ở LDAP/XPath là biểu thức lọc, ở HTML/template là markup hoặc script, và ở AI agent là chỉ dẫn cho tool. Mỗi sink cần cơ chế tách biệt dữ liệu/cú pháp và kiểm tra quyền tương ứng.
