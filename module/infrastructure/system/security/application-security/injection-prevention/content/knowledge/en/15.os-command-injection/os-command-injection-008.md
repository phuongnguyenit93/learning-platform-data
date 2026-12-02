# Environment tối thiểu: giảm bề mặt OS command injection khi chạy tiến trình con

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích **process environment** là gì, cách tiến trình con nhận biến môi trường và vì sao môi trường kế thừa có thể làm sai hành vi của lệnh dù chương trình không dùng shell.
2. Phân biệt **OS command injection qua shell**, **argument/option injection**, **PATH hijacking** và **environment-based process manipulation**; nhận diện điểm giao nhau nhưng không đánh đồng cơ chế.
3. Xây dựng **environment tối thiểu theo allowlist** cho từng loại tác vụ, không sao chép toàn bộ môi trường của web server sang công cụ bên ngoài.
4. Kết hợp executable path tuyệt đối, argv tách biệt, thư mục làm việc đáng tin, biến môi trường tối thiểu, quyền tiến trình thấp và giới hạn tài nguyên.
5. Áp dụng các nguyên tắc bằng Python `subprocess.run` và Java `ProcessBuilder`, đồng thời hiểu khác biệt quan trọng giữa Linux/macOS và Windows.
6. Thiết kế kiểm thử xác nhận tiến trình không nhìn thấy biến bí mật, không đổi hành vi theo `PATH`/`HOME`/runtime options bị chèn và không chạy ngoài phạm vi quyền.

## 1. Environment tối thiểu là gì?

Một chương trình thường có thể đọc **environment variables** của tiến trình mà nó đang chạy. Trong hệ điều hành phổ biến, tiến trình cha cung cấp một tập giá trị tên–giá trị cho tiến trình con khi tạo process. Ví dụ:

```text
PATH=/usr/bin:/bin
LANG=C
HOME=/srv/app
TMPDIR=/srv/app/tmp
HTTP_PROXY=http://proxy.internal.example.test:8080
APP_DATABASE_URL=...
SERVICE_TOKEN=...
```

Các giá trị này **không nhất thiết là tham số lệnh**, nhưng chương trình được gọi có thể sử dụng chúng để quyết định tìm executable, nạp thư viện/module, đọc file cấu hình, chọn nơi ghi file tạm, cấu hình proxy hoặc lấy credential.

**Environment tối thiểu** nghĩa là trước khi chạy một công cụ bên ngoài, ứng dụng **tự xây tập biến cần thiết theo nguyên tắc cho phép rõ ràng (allowlist)**, dùng giá trị từ cấu hình đáng tin, thay vì mặc định chuyển toàn bộ môi trường đang có của service sang tiến trình con.

Mục tiêu không phải “mọi process đều phải có đúng ba biến” hay “xóa tất cả biến thì luôn an toàn”. Mục tiêu là:

- **Ít khả năng bị điều khiển hơn:** bỏ biến có thể làm đổi đường thực thi, plugin, loader hoặc cách phân giải tên.
- **Ít bí mật bị lộ hơn:** không truyền access token, database password, cloud credential hoặc secret vốn chỉ cần cho process cha.
- **Hành vi dễ dự đoán hơn:** runtime, locale, thư mục tạm và nơi đọc cấu hình được thiết lập chủ động.
- **Dễ kiểm tra quyền hơn:** mỗi helper chỉ nhận điều kiện và quyền cần cho chức năng của nó.

Đây là một lớp phòng vệ thuộc phạm vi *OS command injection prevention*. Nó **không** thay thế API tránh shell, kiểm tra tham số, phân quyền tài nguyên hay sandboxing.

## 2. Vì sao environment là một phần của trust boundary?

Giả sử backend nhận yêu cầu xuất báo cáo, rồi gọi chương trình nén file. Nhìn bề ngoài, luồng chỉ có tên file và các tham số:

```mermaid
flowchart TD
    U["HTTP request / job / file"] --> V["Validation và authorization"]
    V --> P["Process launcher"]
    E["Environment của web server"] --> P
    P --> C["CLI helper"]
    C --> D["Filesystem / network / output"]
```

Nếu `Process launcher` kế thừa toàn bộ môi trường, helper còn nhận những dữ liệu **không xuất hiện trong argv**. Ví dụ:

- `PATH` có thể ảnh hưởng tới chương trình được tìm theo tên và công cụ con mà helper tự gọi.
- `HOME`, `XDG_CONFIG_HOME` hoặc `APPDATA` có thể khiến helper đọc file cấu hình của một tài khoản khác.
- `PYTHONPATH`, `NODE_OPTIONS`, `JAVA_TOOL_OPTIONS` hoặc biến loader có thể thay đổi hành vi của runtime tương ứng.
- `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` có thể đổi đường đi của kết nối mạng ở công cụ có hỗ trợ proxy.
- `TMPDIR`, `TEMP`, `TMP` có thể đổi vị trí ghi file tạm.
- `GIT_...`, `SSH_...`, `KUBECONFIG` hoặc các biến cloud-specific có thể kích hoạt cấu hình, helper hoặc credential trong công cụ tương ứng.
- `APP_DATABASE_URL` hay `SERVICE_TOKEN` có thể lộ cho tiến trình con **dù helper không cần chúng**.

Không phải mọi công cụ đều hiểu tất cả những biến trên. Một số biến chỉ có hiệu lực ở một phiên bản runtime, trên một nền tảng hoặc trong điều kiện cụ thể. **Audit phải dựa vào executable thực tế và các chương trình con mà nó có thể gọi**, không gán mọi biến môi trường là nguy hiểm trong mọi trường hợp.

### Bốn đường tấn công khác nhau

| Loại rủi ro | Điểm dữ liệu trở thành điều khiển | Ví dụ khái niệm | Biện pháp chủ đạo |
| --- | --- | --- | --- |
| **Shell command injection** | Input được ghép vào chuỗi lệnh rồi shell diễn giải | `shell=True` với command string từ request | Không dùng shell; dùng argv và API trực tiếp |
| **Argument/option injection** | Một “giá trị” bị CLI hiểu thành cờ lựa chọn | Tên file bắt đầu bằng `-` | Dùng `--` nếu tool hỗ trợ, giới hạn operand, hiểu cú pháp công cụ |
| **Executable/PATH hijacking** | Process chọn nhầm executable từ nơi không đáng tin | Gọi `tool` qua `PATH` bị thay đổi | Đường dẫn executable tuyệt đối và kiểm soát file binary |
| **Environment manipulation** | CLI/runtime/loader diễn giải env var có tác dụng đặc biệt | Runtime nạp module từ đường dẫn môi trường | Environment allowlist, cấu hình đáng tin, sandbox |

Sử dụng `subprocess.run(["tool", "arg"], shell=False)` giúp tách argv khỏi shell, **nhưng không tự loại bỏ rủi ro PATH, option, environment hoặc quyền truy cập tài nguyên**. Đó là lý do bài học tập trung vào môi trường chạy tiến trình con.

## 3. Nguyên tắc xây environment theo allowlist

Một thiết kế tốt bắt đầu từ **hợp đồng của tác vụ**: helper nào được phép chạy, cần những biến nào, lấy giá trị từ đâu và tại sao. Từ đó tạo **environment mới** thay vì `os.environ.copy()` rồi hy vọng đã xóa hết những tên nguy hiểm.

Quy trình đề xuất:

1. **Ưu tiên bỏ process bên ngoài** nếu thư viện ngôn ngữ đã cung cấp chức năng tương đương và đáp ứng yêu cầu; ví dụ tính SHA-256 bằng thư viện chuẩn thường tốt hơn gọi CLI chỉ để hash file.
2. Nếu bắt buộc chạy CLI, xác định executable đáng tin và **đường dẫn tuyệt đối** từ deployment; kiểm tra quyền ghi của file binary và thư mục cha.
3. Tách **danh sách argv** khỏi dữ liệu đầu vào; không tạo shell command string. Xác minh tool có hỗ trợ dấu `--` kết thúc option hay không.
4. Liệt kê các biến môi trường thực sự cần: có thể chỉ là locale và home/temp directory cố định, hoặc thêm một số biến của runtime cụ thể.
5. Đặt giá trị từ **cấu hình đáng tin**, không copy nguyên chuỗi từ HTTP header, request body, file người dùng hay cấu hình tenant không được kiểm soát.
6. Loại khỏi child environment mọi secret và biến điều khiển không cần cho tác vụ; nếu cần secret, chọn một cơ chế truyền bí mật với phạm vi tối thiểu và thời gian tồn tại ngắn.
7. Chỉ định `cwd`/working directory đáng tin, stdin/stdout/stderr, timeout, giới hạn tài nguyên và tài khoản chạy có quyền tối thiểu.
8. Kiểm thử thực tế trên môi trường triển khai; **biến tối thiểu phụ thuộc executable, hệ điều hành, locale, loader và runtime**.

```text
Web process environment                  Child environment
----------------------------------       --------------------------------
PATH=...                                LANG=C
DATABASE_URL=...                        LC_ALL=C
SERVICE_TOKEN=...                       HOME=/nonexistent
AWS_SECRET_ACCESS_KEY=...               (chỉ thêm biến thật sự cần)
PYTHONPATH=...
HTTP_PROXY=...
...                                    => Không kế thừa các biến bên trái
```

Trong mẫu này, biến `HOME=/nonexistent` là một **giá trị sentinel minh họa cho helper không cần đọc cấu hình người dùng** trên Linux. Một số công cụ cần thư mục home thực sự, hoặc tự viết file vào `HOME`; khi đó cấp một thư mục riêng thuộc quyền helper, có quyền file phù hợp và làm sạch vòng đời.

## 4. Những nhóm biến cần cân nhắc khi kiểm toán

| Nhóm | Biến thường gặp | Rủi ro khi được kế thừa không cần thiết |
| --- | --- | --- |
| Tìm executable | `PATH`, `PATHEXT`, `COMSPEC` | Chọn chương trình/command processor khác với ý định |
| Dynamic loader | `LD_PRELOAD`, `LD_LIBRARY_PATH`, các biến `DYLD_*` | Thay đổi cách nạp thư viện trên môi trường hỗ trợ |
| Runtime Python | `PYTHONPATH`, `PYTHONHOME`, `PYTHONSTARTUP` | Thay đổi module, cấu hình interpreter hoặc khởi động |
| Runtime Node.js | `NODE_OPTIONS`, `NODE_PATH` | Thay đổi flags hoặc cách nạp module |
| Runtime Java | `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, `CLASSPATH` | Thay đổi JVM options/classpath theo cách launch cụ thể |
| Shell và script | `BASH_ENV`, `ENV`, `CDPATH`, `IFS` | Ảnh hưởng khởi động shell hoặc xử lý lệnh trong một số shell/ngữ cảnh |
| Home/config | `HOME`, `XDG_CONFIG_HOME`, `USERPROFILE`, `APPDATA` | Đọc cấu hình, plugin hoặc trạng thái không mong muốn |
| Temporary files | `TMPDIR`, `TMP`, `TEMP` | Chọn vị trí file tạm không đáng tin hoặc dùng chung |
| Network | `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY`, `NO_PROXY` | Thay đổi định tuyến/proxy cho công cụ có hỗ trợ |
| Tool-specific | `GIT_CONFIG_*`, `GIT_SSH_COMMAND`, `GIT_EXEC_PATH`, `SSH_AUTH_SOCK` | Thay đổi hành vi Git/SSH và đường gọi helper |
| Cloud/cluster | `AWS_*`, `GOOGLE_APPLICATION_CREDENTIALS`, `KUBECONFIG` | Truyền credential hoặc chọn tài khoản/cluster |
| Bí mật của service | `DATABASE_URL`, `SERVICE_TOKEN`, `API_KEY`, `PGPASSWORD` | Lộ secret cho chương trình con, log hoặc lỗi |

**Giới hạn quan trọng:** Các biến liên quan dynamic loader có thể bị hệ điều hành bỏ qua trong *secure-execution mode* và cách xử lý khác nhau theo nền tảng. Trên Windows, tìm DLL và executable có các quy tắc riêng; xóa `PATH` không phải cách bảo đảm tuyệt đối không còn DLL hijacking. Với ứng dụng vận hành thật, phải kiểm tra tài liệu runtime/OS và audit đường load của binary.

Không nên viết code lọc bằng một danh sách đen như “xóa `LD_PRELOAD` và `PYTHONPATH` là đủ”. Danh sách tên đặc biệt rất rộng, thay đổi theo tool, có thể đến từ cấu hình riêng của sản phẩm. **Allowlist theo nhu cầu** dễ kiểm soát hơn blacklist.

## 5. PATH và lựa chọn executable đáng tin

Một lời gọi như sau có hai vấn đề riêng:

```python
# CẦN RÀ SOÁT: tên chương trình chưa định danh bằng đường dẫn tuyệt đối,
# env của process cha được kế thừa nếu không truyền env.
subprocess.run(["tar", "-cf", output_archive, input_name], check=True)
```

Thứ nhất, Python thường yêu cầu hệ điều hành tìm executable `tar` bằng cơ chế tìm kiếm phụ thuộc nền tảng; trên POSIX, biến `PATH` có thể tham gia quyết định đó. Thứ hai, bản thân công cụ có thể hiểu environment khác và cấu hình phụ thuộc `HOME`.

Hướng xử lý:

```python
# Ví dụ trên Linux; đường dẫn phải được xác minh ở deployment thật.
TAR_EXECUTABLE = "/usr/bin/tar"

child_env = {
    "LANG": "C",
    "LC_ALL": "C",
    "HOME": "/nonexistent",
}

completed = subprocess.run(
    [TAR_EXECUTABLE, "--version"],
    shell=False,
    env=child_env,
    stdin=subprocess.DEVNULL,
    capture_output=True,
    text=True,
    timeout=5,
    check=True,
)
```

Ví dụ gọi `--version` chỉ để minh họa launcher; không phải tác vụ nghiệp vụ và không phải phép kiểm tra bảo mật đủ đầy.

Đường dẫn tuyệt đối giúp giảm phụ thuộc tìm kiếm executable, nhưng vẫn phải kiểm tra:

- File executable và các thư mục cha không cho user không tin cậy ghi đè.
- Công cụ có thể tự khởi chạy chương trình con theo tên hay đọc plugin/config từ thư mục khác không?
- Dynamic loader sẽ tìm thư viện nào? Có thư mục ghi được trong đường tìm kiếm không?
- File binary và version có được quản lý qua package/deployment đã kiểm soát không?
- Nếu file executable bị thay giữa thời điểm xác minh và thực thi (*TOCTOU*), quy trình deploy/permission có giảm nguy cơ không?

Đừng suy ra rằng `/usr/bin/tool` luôn tồn tại trên mọi máy hoặc image. Một đường dẫn absolute phải là **cấu hình triển khai đã kiểm chứng**, không phải dữ liệu người dùng tự chọn.

## 6. Python: ví dụ chạy CLI với environment tối thiểu

Một API cần tính SHA-256 của file đã được upload. Giải pháp đầu tiên nên là `hashlib` của Python để không phát sinh process. Nếu hệ thống có yêu cầu bắt buộc dùng CLI tương thích GNU coreutils, có thể dùng cách sau để minh họa **tách argv + môi trường tối thiểu** trên Linux:

```python
import re
import subprocess
from pathlib import Path

UPLOAD_ROOT = Path("/srv/app/uploads").resolve(strict=True)
SHA256SUM = "/usr/bin/sha256sum"  # Xác minh qua cấu hình/deployment.

def sha256_for_upload(storage_key: str) -> str:
    # Storage key do service cấp phát; không nhận raw filesystem path từ client.
    if not isinstance(storage_key, str):
        raise ValueError("storage_key sai kiểu")
    if not re.fullmatch(r"[0-9a-f]{32}", storage_key):
        raise ValueError("storage_key sai định dạng")

    input_file = (UPLOAD_ROOT / storage_key).resolve(strict=True)
    if input_file.parent != UPLOAD_ROOT or not input_file.is_file():
        raise PermissionError("File ngoài phạm vi cho phép")

    # Mọi giá trị ở đây thuộc cấu hình service, không lấy từ request.
    child_env = {
        "LANG": "C",
        "LC_ALL": "C",
        "HOME": "/nonexistent",
    }

    result = subprocess.run(
        [SHA256SUM, "--", str(input_file)],
        shell=False,
        env=child_env,
        cwd=str(UPLOAD_ROOT),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )
    return result.stdout.split(maxsplit=1)[0]
```

**Giải thích từng rào chắn:**

- `SHA256SUM` là executable absolute do ứng dụng kiểm soát; không tìm một tên binary do client gửi qua `PATH`.
- `["...", "--", str(input_file)]` là **argv**; dấu `--` có ngữ nghĩa kết thúc phần option ở công cụ hỗ trợ, tránh tên file bị hiểu thành flag.
- `shell=False` ngăn shell diễn giải các ký tự điều khiển trong dữ liệu ở bước tạo process; đây là hành vi mặc định của `subprocess.run` nhưng được ghi rõ cho mục đích đào tạo.
- `env=child_env` **thay thế** môi trường kế thừa bằng tập allowlisted của child theo API `subprocess`; không dùng `os.environ.copy()`.
- `cwd` do server chọn, không trỏ vào thư mục có thể bị user điều khiển.
- `stdin=DEVNULL` giúp helper không đọc nhầm dữ liệu từ stdin của service; `timeout` giúp giới hạn thời gian chạy.
- `capture_output` chỉ phù hợp khi đầu ra đã biết nhỏ và công cụ đáng tin. Với CLI có output không giới hạn, cần cơ chế streaming/giới hạn dung lượng khác.
- `check=True` biến exit code khác 0 thành lỗi để service xử lý nhất quán; không trả nguyên stderr/stack trace cho client.

**Giới hạn của ví dụ:** thao tác `resolve()` rồi `is_file()` không loại bỏ mọi trường hợp đổi symlink hoặc file giữa lúc kiểm tra và lúc process mở file. Nếu file dưới upload root có thể bị attacker thay đổi đồng thời, cần bảo vệ quyền filesystem, đường mở file an toàn theo file descriptor hoặc một cơ chế sandbox/storage phù hợp. Một chuỗi `storage_key` đúng định dạng cũng **không chứng minh quyền đọc file**; kiểm tra owner/tenant và trạng thái upload trước khi thực hiện. Các kiểm soát trên không phải một sandbox hoàn chỉnh.

Khi công cụ yêu cầu `HOME` hoặc `TMPDIR`, cấp thư mục riêng được tạo bởi provisioning, chỉ writable cho service/helper, ví dụ `/srv/app/work/helper-17` với quyền phù hợp; không biến đường dẫn đó thành input có thể tự khai từ client.

## 7. Java: ProcessBuilder và môi trường chủ động

`ProcessBuilder` cho phép truyền executable cùng từng argv và quản lý environment riêng. Khác với việc ghép câu lệnh cho shell, `ProcessBuilder.command(List<String>)` chỉ định các phần tử command/argument; **không** có nghĩa có thể trao mọi argument chưa kiểm tra cho CLI.

Ví dụ Java 17+ trên Linux, chỉ minh họa chạy và kiểm tra exit code:

```java
import java.io.File;
import java.io.IOException;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;

public final class SafeCliRunner {
    public static void validateHashTool(File uploadedFile)
            throws IOException, InterruptedException {
        // uploadedFile phải được xác minh quyền và phạm vi từ trước.
        ProcessBuilder pb = new ProcessBuilder(
            List.of("/usr/bin/sha256sum", "--", uploadedFile.getAbsolutePath())
        );
        pb.directory(new File("/srv/app/uploads"));

        Map<String, String> env = pb.environment();
        env.clear();
        env.put("LANG", "C");
        env.put("LC_ALL", "C");
        env.put("HOME", "/nonexistent");

        pb.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        pb.redirectError(ProcessBuilder.Redirect.DISCARD);
        Process p = pb.start();
        p.getOutputStream().close(); // Gửi EOF, không truyền stdin của service.

        if (!p.waitFor(10, TimeUnit.SECONDS)) {
            p.destroyForcibly();
            throw new IOException("CLI timeout");
        }
        if (p.exitValue() != 0) {
            throw new IOException("CLI failed");
        }
    }
}
```

Ví dụ cố ý bỏ kết quả digest vì trọng tâm là **launcher/environment**. Trong sản phẩm thật, nếu cần digest, phải đọc stdout bằng cơ chế có giới hạn và xử lý stderr phù hợp; `Redirect.DISCARD` khiến ứng dụng không nhận kết quả.

Các điểm cần lưu ý:

1. `pb.environment().clear()` xóa các biến theo cấu hình ProcessBuilder và sau đó chỉ thêm những biến cần thiết.
2. Việc cấu hình child environment diễn ra **trước** `start()`, không phải xóa biến khỏi process cha sau khi đã tạo child.
3. Không dùng `new ProcessBuilder("sh", "-c", userInput)` hoặc `cmd.exe /c` chỉ vì dễ ghép lệnh; điều đó lại cho shell diễn giải string.
4. Dấu `--` không phải quy tắc phổ quát của mọi CLI; phải đọc help/documentation của executable.
5. Trên Windows, `ProcessBuilder` và runtime có những quy tắc riêng về environment, executable search và command-line quoting; **không được sao chép nguyên môi trường Linux tối thiểu** rồi kết luận sẽ chạy đúng hoặc đủ an toàn.

Việc mã Java gọi một process bằng cách này cũng **không thay authorization** đối với tài nguyên nó xử lý.

## 8. Windows và POSIX khác nhau ở những điểm nào?

Trên Linux/Unix, biến `PATH` liên quan tới tìm executable; các công cụ cũng có thể dùng `HOME`, locale và thư mục tạm. Trên Windows, quá trình tạo process, đường tìm executable, DLL loading, biến `SystemRoot`, `TEMP`, `TMP`, `USERPROFILE` và xử lý `cmd.exe` có đặc tính riêng.

| Khía cạnh | Linux/POSIX | Windows |
| --- | --- | --- |
| Đường dẫn executable | Ví dụ `/usr/bin/tool` | Ví dụ đường dẫn absolute tới file `.exe` đã triển khai |
| Shell | `/bin/sh`, bash, zsh... | `cmd.exe`, PowerShell... |
| Tìm kiếm lệnh | `PATH` và quy tắc launcher/tool | Search path và cách xử lý executable/file extension khác nhau |
| Biến nền tảng thường cần | Có thể có `LANG`/`LC_ALL`, `HOME`, `TMPDIR` | Một số công cụ cần `SystemRoot`, `TEMP`/`TMP`, cấu hình runtime |
| Plugin/loader | Các biến loader, runtime và dynamic library lookup | Quy tắc DLL search cùng các biến/cấu hình đặc thù |
| Script/batch | Shell scripts cần interpreter | `.bat`/`.cmd` có thể kéo theo xử lý qua command processor |

Trên Windows, cần đặc biệt thận trọng với file batch/command script: ngay cả khi API gọi process được truyền một danh sách argument, cách hệ điều hành hoặc launcher thực thi `.bat`/`.cmd` có thể dẫn đến phân tích cú pháp bởi command processor. Nếu không cần shell, **ưu tiên executable `.exe` đáng tin** và API chuyên dụng, không chuyển input vào lệnh `cmd /c`.

Nếu helper cần `SystemRoot` hoặc một thư mục tạm, hãy lấy giá trị từ **cấu hình triển khai tin cậy**, xác nhận đường dẫn và quyền truy cập, thay vì dùng toàn bộ `os.environ` như một cách “bảo toàn tương thích”. Xây tập biến tối thiểu **theo từng hệ điều hành và executable**, có kiểm thử tích hợp ở nền tảng thật.

Không cố sửa mọi khác biệt bằng cách “đặt PATH rỗng”. Điều đó có thể khiến tool không chạy, nhưng không loại bỏ các cơ chế tìm kiếm thư viện/config hoặc rủi ro từ một executable được chọn sai trước đó.

## 9. Không để secret của service trôi xuống child process

Một backend có thể chạy với nhiều credential: mật khẩu cơ sở dữ liệu, khóa truy cập cloud, token API, thông tin service account và đường dẫn tới socket xác thực. Nếu process con kế thừa toàn bộ environment, **mọi code chạy trong child** có thể đọc các biến đó, kể cả plugin, script phụ trợ hoặc binary có lỗ hổng.

Vì thế:

- **Không dùng environment của web server làm mặc định** cho helper không đáng tin hoặc helper bên thứ ba.
- Chỉ chuyển credential khi tác vụ **thực sự cần** và đã thiết kế quyền tối thiểu. Nếu có thể, dùng broker/service riêng với credential ngắn hạn, không dùng credential quyền rộng của web server.
- Tránh log environment đầy đủ vào stdout/stderr, dump chẩn đoán hoặc hệ thống theo dõi lỗi.
- Đừng xem environment là nơi bí mật tuyệt đối. Tùy OS/quyền, thông tin có thể xuất hiện qua công cụ debug, dump, API introspection hoặc process metadata.
- Bảo vệ đường đi của credential ở mọi tầng: user permission, filesystem, container/pod runtime, secret store, CI/CD và logging.

**Ví dụ:** CLI tạo thumbnail cho ảnh không cần `DATABASE_URL` hay `PAYMENT_API_KEY`. Nếu vẫn nhận được những biến đó do kế thừa, đây là **rò rỉ quyền và thông tin không cần thiết**, dù hiện tại chưa có bằng chứng command injection.

## 10. HOME, TMPDIR, working directory và configuration files

Nhiều tiện ích không chỉ đọc argv. Chúng còn tìm config file, plugin, template hoặc file tạm theo `HOME`, `XDG_CONFIG_HOME`, `TMPDIR` hoặc working directory.

Ví dụ, một tool được gọi bằng absolute path và argv an toàn nhưng tự đọc:

```text
~/.toolrc
./tool-config.yaml
$TMPDIR/tool-work-...
```

Nếu những nơi này writable bởi user không tin cậy, helper có thể tiếp nhận cấu hình hoặc dữ liệu không dự kiến. Với tool có hook/plugin, nguy cơ còn nghiêm trọng hơn.

Các nguyên tắc:

1. **CWD cố định và đáng tin:** không đặt working directory bằng input raw như `request["workspace"]`.
2. **Thư mục tạm riêng:** do service tạo/cấp phát, quyền hạn chế, không dùng tên file có thể đoán mà không có cơ chế tạo an toàn.
3. **HOME tách biệt:** nếu helper cần config, cấp một home riêng chỉ chứa cấu hình tối thiểu và không cho user viết.
4. **Không tin config trong workspace của người dùng:** một số tool tự đọc config gần file đang xử lý; cần tắt hoặc giới hạn tính năng đó, hoặc sandbox helper.
5. **Không dựa chỉ vào path normalization:** symlink, hard link, đổi file đồng thời và mount có thể khiến đường đi đổi sau kiểm tra.
6. **Không cho helper tự ghi khắp hệ thống:** dùng runtime identity ít quyền, thư mục output được chỉ định rõ và kiểm soát input/output.

Environment allowlist chỉ giới hạn **biến**, không tự bảo vệ filesystem. Một tool nạp plugin trong thư mục được ghi bởi attacker vẫn có rủi ro dù mọi env var đều là giá trị cố định.

## 11. Hệ thống triển khai: container, Kubernetes, systemd và CI

Environment tối thiểu cần được đặt đúng **hai lớp**:

**Lớp A — môi trường của chính ứng dụng:** web service chỉ nhận secret và biến cần để vận hành. Trong container/Kubernetes, tránh `envFrom` toàn bộ config/secret chung nếu service không cần. Với systemd, xác định rõ `Environment`, `EnvironmentFile` và các thiết lập sandbox/identity phù hợp. Pipeline CI/CD không nên chuyển secret của bước build sang các job hoặc helper không cần.

**Lớp B — môi trường của process con:** ngay cả khi web service chỉ có những biến thực sự cần cho chính nó, helper có thể **không cần** các biến đó. Vì vậy launcher vẫn phải tạo tập `env` **riêng cho helper**.

Một web service có thể buộc phải giữ `DATABASE_URL` để đọc dữ liệu và `PAYMENT_API_KEY` để gọi đối tác, nhưng một CLI tạo bản xem trước không cần cả hai. Không thể thay cách ly ở lớp B chỉ bằng việc “đã giảm env của container”.

Cấu hình môi trường không tự cô lập:

- **User/UID/GID và filesystem ACL:** helper có thể đọc file nhờ quyền OS dù không có secret trong environment.
- **Network policy:** helper có thể gửi dữ liệu ra ngoài nếu có network access; biến proxy không phải firewall.
- **Container/namespace/seccomp/AppArmor/SELinux:** có thể giới hạn khả năng OS theo chính sách và nền tảng; không phải mọi container mặc định đều sandbox đủ mạnh.
- **CPU/memory/time/output limits:** tránh helper treo hoặc tiêu thụ tài nguyên ngoài dự kiến.
- **Quản lý binary:** phiên bản, hash, ownership và thư mục plugin phải đáng tin.

Defense in depth nghĩa là mỗi lớp có một nhiệm vụ rõ ràng, không dựa vào một biến môi trường “an toàn” để thay mọi chính sách OS.

## 12. Những điều environment tối thiểu KHÔNG tự giải quyết

Giảm environment là một lớp quan trọng nhưng vẫn có các loại lỗi độc lập:

### 12.1. Shell injection

```python
# KHÔNG AN TOÀN: environment tối thiểu không sửa được shell command string.
cmd = "sha256sum " + request_json["filename"]
subprocess.run(cmd, shell=True, env={"LANG": "C"})
```

Dù environment chỉ có `LANG`, shell vẫn diễn giải nội dung của `cmd`. Hãy bỏ shell và chuyển argv tách biệt, kiểm tra filename và quyền.

### 12.2. Option injection

```python
# CHƯA ĐỦ: vẫn phải hiểu cú pháp của CLI và xử lý operand.
subprocess.run(
    ["/usr/bin/example-tool", user_supplied_filename],
    shell=False,
    env={"LANG": "C"},
)
```

Nếu tên file bắt đầu bằng `-`, một CLI có thể hiểu nó là option. Với tool hỗ trợ `--`, đặt `--` trước operand; nếu không hỗ trợ, áp quy tắc tên file/chỉ định đường dẫn hoặc dùng API khác. Đừng mặc định mọi CLI chấp nhận `--`.

### 12.3. Path traversal và object authorization

```text
Tên file được bind/đưa trong argv đúng cách
  ≠ đường dẫn nằm trong vùng cho phép
  ≠ người gọi có quyền đọc file đó.
```

Cần xác thực quyền trên tài nguyên thực, giới hạn thư mục, chống symlink race và bảo đảm file/output thuộc phạm vi tenant/user được phép.

### 12.4. Công cụ có tính năng chủ động

Một số CLI có thể đọc URL, chạy hook, tải plugin, thực thi script theo file cấu hình hoặc tạo request mạng chỉ từ một tham số “dữ liệu”. Dù argv đã tách và environment tối thiểu, **ngữ nghĩa công cụ vẫn có thể dẫn tới hành động nguy hiểm**. Với tool phức tạp, tắt tính năng không cần, chọn format allowlist, dùng sandbox và hạn chế network.

### 12.5. Data-to-code ở sink khác

Một kết quả CLI được render vào HTML vẫn cần output encoding chống XSS; string được ghép vào SQL/LDAP/XPath vẫn cần parameterization/builder đúng loại; prompt gửi cho LLM cần tách tài liệu không tin cậy khỏi chỉ dẫn và kiểm soát quyền tool. Environment tối thiểu chỉ giải quyết **một trust boundary của quá trình thực thi OS**.

## 13. Ma trận anti-pattern và cách sửa

| Anti-pattern | Vì sao có vấn đề | Cách sửa |
| --- | --- | --- |
| `subprocess.run(command, shell=True)` với command từ request | Shell diễn giải input thành cú pháp lệnh | Dùng thư viện hoặc argv + `shell=False` |
| `["tool", ...]` không có absolute executable | Phụ thuộc cơ chế tìm kiếm executable | Đường dẫn absolute do deployment quản lý |
| `env=os.environ.copy()` cho mọi child | Kế thừa secrets/config/behavior ngoài nhu cầu | Tạo env mới từ allowlist |
| Chỉ `del env["LD_PRELOAD"]` | Blacklist không bao quát mọi tool/runtime | Allowlist theo hợp đồng helper |
| Cho client gửi `PATH`, `HOME`, `TMPDIR` | Client đổi đường tìm lệnh/config/temp | Dùng config server cố định, thư mục quyền hạn chế |
| Cho user chọn `cwd` tùy ý | Tool đọc config hoặc file từ thư mục không tin cậy | CWD đáng tin, kiểm soát path và quyền |
| Tin `shell=False` loại bỏ option injection | CLI vẫn phân tích argv | Kiểm tra option, dùng `--` khi được hỗ trợ |
| Helper chạy bằng service account quản trị | Tác động lớn nếu helper có lỗ hổng | Runtime role riêng, least privilege, sandbox |
| In toàn bộ environment vào log debug | Rò rỉ token và secret | Log operation ID, status, thời gian; redact |
| Dùng môi trường Linux y nguyên trên Windows | Biến/launcher/loader có yêu cầu khác | Environment profile theo OS và driver/tool |
| Không có timeout/output limits | Lỗi tài nguyên, treo worker | Timeout, giám sát process, giới hạn tài nguyên |
| Dùng env “tối thiểu” nhưng CWD chứa plugin người dùng | Vẫn nạp code/config ngoài ý định | Disable plugin, trusted cwd, sandbox |

## 14. Checklist code review cho process launcher

Trong mỗi PR tạo tiến trình con, nên trả lời:

1. **Có thể dùng API thư viện thay CLI không?** Nếu có, tại sao vẫn cần process riêng?
2. **Executable nào được chạy?** Đường dẫn absolute, owner và version được kiểm chứng chưa?
3. **Có dùng shell không?** Nếu có, vì sao bắt buộc và dữ liệu không tin cậy bị loại khỏi shell text như thế nào?
4. **Argument nào do client tác động?** Đã parse, giới hạn, áp allowlist và xử lý option injection chưa?
5. **Ai quyết định environment?** Có khởi tạo env allowlist riêng, hay vô tình copy toàn bộ process cha?
6. **Các biến nào thật sự cần?** Có tài liệu giải thích mục đích của từng biến không?
7. **Child có nhìn thấy secret không?** Token, DB URL, cloud secret, socket auth, file credential có bị lan truyền không?
8. **CWD, HOME, TMPDIR và config** có nằm trong thư mục đáng tin, quyền filesystem phù hợp không?
9. **Tài khoản OS, filesystem và network** của child có theo nguyên tắc quyền tối thiểu không?
10. **Timeout, output limit và cleanup** có hoạt động khi tool trả lỗi, treo hoặc bị hủy không?
11. **Windows/macOS/Linux** có được kiểm thử đúng môi trường triển khai không?
12. **Authorization nghiệp vụ** có được kiểm tra trước khi tiến trình đọc/ghi file hoặc gọi mạng không?
13. **Log** có tránh ghi secrets, dữ liệu đầu vào nhạy cảm và stderr không lọc không?
14. **Các tool con/plugin** mà executable có thể gọi có được tính vào threat model chưa?

Một launcher tốt thường được đóng gói thành một component chuyên dụng theo tác vụ, thay vì để từng controller tự gọi `exec()` hoặc `ProcessBuilder` với cấu hình riêng. Có thể cung cấp API kiểu `renderPreview(validatedFileId)` thay vì API quá rộng `runCommand(program, args, env)` cho phần khác của ứng dụng.

## 15. Bộ kiểm thử: chứng minh environment không bị kế thừa ngoài ý định

Chạy kiểm thử trong môi trường được phép, với binary/test helper không nguy hiểm. Không đưa secret production vào fixture. Có thể viết một **helper thử nghiệm** in danh sách tên biến (không in giá trị nhạy cảm) để xác nhận child chỉ nhận đúng allowlist; không chạy test kiểu này trên môi trường có dữ liệu bí mật.

| Ca thử | Dữ liệu/hành vi | Điều mong đợi |
| --- | --- | --- |
| Baseline | Gọi helper bằng input hợp lệ | Chạy thành công với env tối thiểu |
| Parent có token giả | Gán `TEST_FAKE_SECRET=marker` ở parent | Child không nhận biến đó |
| PATH bị thay | Parent dùng `PATH` trỏ tới thư mục thử nghiệm | Child vẫn chạy absolute executable đã chọn |
| Runtime options bất thường | Parent có `PYTHONPATH`/`NODE_OPTIONS`/`JAVA_TOOL_OPTIONS` dùng trong test | Child không kế thừa nếu không cần |
| Home config | Parent `HOME` trỏ tới home có config giả | Helper dùng home do server quyết định |
| Temp directory | Parent `TMPDIR` là thư mục thử nghiệm | Helper dùng thư mục tạm đã kiểm soát nếu cần |
| Proxy không mong muốn | Parent có `HTTP_PROXY` giả | Công cụ không nhận proxy nếu tác vụ không cần |
| File bắt đầu bằng dấu gạch | Operand tên `-report.txt` | Tool không hiểu nhầm là option |
| Ký tự giống shell | Input chứa dấu nháy, khoảng trắng, dấu chấm phẩy | Không bị shell diễn giải thành lệnh mới |
| Tool phụ thuộc env | Helper thật cần một biến được xác nhận | Chỉ bổ sung đúng biến đó vào allowlist |
| Binary không tồn tại | Absolute executable path sai | Thất bại kiểm soát, không fallback sang binary khác |
| Secret của app | Parent có `DATABASE_URL` giả | Không nằm trong child env, log hoặc lỗi |
| CWD không tin cậy | Workspace có config/plugin thử nghiệm | Helper không tự đọc/nạp ngoài policy |
| Timeout | Helper thử nghiệm chạy quá lâu | Bị dừng đúng thời hạn; cleanup phù hợp |
| Output quá lớn | Helper xuất lượng dữ liệu bất thường | Không làm cạn RAM/log; có giới hạn |
| Quyền file khác tenant | User A yêu cầu xử lý file của B | Từ chối trước khi chạy helper |
| Windows runtime | Bản Windows dùng executable `.exe` đã cấu hình | Env tối thiểu vẫn hoạt động và không gọi shell ngoài ý định |
| Network access | Helper thử dùng tài nguyên mạng không được phép | Bị chặn bởi network policy/sandbox |
| Reuse worker | Nhiều request A/B trên cùng web worker | Không rò secret/đường dẫn/ngữ cảnh qua process launch |

### Ví dụ kiểm tra allowlist bằng test helper

Mục tiêu của test là so sánh **tên biến môi trường** mà tiến trình con thấy với allowlist mong đợi. Trong test thực tế, có thể cung cấp một executable nhỏ chỉ có nhiệm vụ ghi tên các biến và exit, chạy bằng launcher đang kiểm tra. Không cần in giá trị token hoặc secret.

```text
Parent giả lập:
  APP_DATABASE_URL=fake-value
  TEST_FAKE_SECRET=marker
  PYTHONPATH=/untrusted/test

Expected child variable names:
  HOME
  LANG
  LC_ALL

Unexpected child variable names:
  APP_DATABASE_URL
  TEST_FAKE_SECRET
  PYTHONPATH
```

Nếu helper cần biến đặc thù như `SystemRoot` trên Windows, danh sách mong đợi phải được cập nhật **có lý do và kiểm thử theo platform**. Kiểm thử loại này phát hiện regression khi developer vô tình thay `env=allowlist` thành `env=os.environ.copy()`.

## 16. Bài tập tình huống: dịch vụ nén báo cáo

Một backend nhận yêu cầu xuất file báo cáo và gọi trình nén bên ngoài:

```python
# KHÔNG AN TOÀN: ví dụ minh họa vấn đề cần sửa.
name = request_json["name"]
archive = request_json["archive"]
command = "tar -czf " + archive + " " + name
subprocess.run(command, shell=True, check=True)
```

Trong deployment, backend đang có `DATABASE_URL`, `SERVICE_TOKEN`, `HOME`, `PATH` và các biến dùng cho hệ thống báo cáo. Thư mục xử lý file là vùng có dữ liệu upload. Developer đề xuất sửa thành:

```python
# CÓ TIẾN BỘ nhưng CHƯA ĐỦ:
subprocess.run(["tar", "-czf", archive, name], shell=False, check=True)
```

**Câu hỏi:** Đề xuất trên giải quyết được điểm nào? Còn những rủi ro nào? Hãy mô tả thiết kế cần đạt.

**Gợi ý lời giải:**

1. Danh sách argv và `shell=False` giảm nguy cơ **shell injection**, vì không còn truyền chuỗi tổng hợp cho shell parse. Đây là bước tiến quan trọng.
2. Tên executable `tar` vẫn cần được xác định bằng **đường dẫn absolute đáng tin** hoặc cơ chế lựa chọn executable được kiểm soát; không tin PATH của web server.
3. Nếu không truyền `env`, child thường kế thừa toàn bộ environment của parent, bao gồm **credential không liên quan**. Cần dùng child environment allowlist riêng (chỉ các biến tool thật sự cần).
4. `archive` và `name` vẫn có thể là option, đường dẫn ngoài phạm vi, tên file symlink hoặc file của tenant khác. Phải dùng storage key/ID đã được phân quyền, kiểm tra path an toàn và cú pháp option mà phiên bản tool hỗ trợ. Với GNU tar, cân nhắc `--` trước các operand theo đúng vị trí trong câu lệnh.
5. CWD phải do service kiểm soát; output archive phải ghi vào thư mục dành riêng, không cho client chọn đích filesystem tùy ý hoặc ghi đè file hệ thống.
6. Hạn chế user/role OS, quyền file, network, CPU/memory và kích thước/loại file. Một archive tạo từ symlink hoặc nội dung upload không tin cậy còn có rủi ro dữ liệu và resource riêng.
7. Không log `SERVICE_TOKEN`, environment, command line chứa bí mật hoặc stderr chưa được kiểm soát. Trả mã lỗi ổn định và ghi audit event theo request/tenant đã xác minh.
8. Kiểm thử parent có fake secret, PATH bị đổi, filename có dấu cách/dấu gạch đầu, output ngoài vùng cho phép, file khác tenant, timeout, tar không có trên máy và hành vi ở Windows nếu sản phẩm hỗ trợ.

Mô hình đề xuất ở mức kiến trúc:

```text
HTTP request
  -> validate kiểu và giới hạn request
  -> authenticate principal
  -> authorize quyền xuất report + ownership của file
  -> tra server-owned input/output storage paths
  -> chọn absolute CLI executable đã kiểm chứng
  -> argv tách biệt, có chặn option đúng theo CLI
  -> environment allowlist, CWD/temp riêng, stdin/output có giới hạn
  -> chạy bằng OS identity ít quyền, timeout và sandbox khi cần
  -> kiểm tra exit code, file output và audit event
  -> trả download token/URL đúng quyền
```

Khi có thư viện nén dữ liệu phù hợp, an toàn và đã được kiểm chứng, có thể tránh hẳn việc spawn tiến trình. Nếu vẫn dùng CLI, môi trường tối thiểu giúp giảm rủi ro **thừa bí mật và thừa khả năng điều khiển process**, nhưng quyết định bảo mật cuối cùng còn phụ thuộc argv, quyền tài nguyên và khả năng của tool.

## Ghi nhớ

**Environment tối thiểu là nguyên tắc chỉ cho tiến trình con thấy những biến môi trường nó thực sự cần**, theo giá trị từ cấu hình đáng tin. Khi phòng chống OS command injection, cần đồng thời **tránh shell**, dùng **argv** thay cho command string, chọn **executable absolute**, kiểm tra **option/operand**, kiểm soát **PATH, HOME, TMPDIR, runtime/loader variables**, không kế thừa secrets, và chạy helper với **quyền OS, filesystem, network, tài nguyên tối thiểu**. `env=allowlist` hoặc `ProcessBuilder.environment().clear()` không tự chữa lỗi shell injection, option injection, path traversal hay truy cập chéo tenant. Đánh giá theo từng executable và hệ điều hành, rồi kiểm thử đường chạy thực tế từ HTTP tới process và tài nguyên để chứng minh ranh giới tin cậy được giữ nguyên.

