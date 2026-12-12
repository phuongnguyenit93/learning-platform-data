# Tách argument thay vì nối chuỗi command

Ứng dụng thường cần gọi chương trình hệ điều hành để xử lý ảnh, tạo archive, xuất báo cáo, quét tệp hoặc thực hiện tác vụ vận hành. Nếu xây dựng command bằng cách nối chuỗi chứa dữ liệu người dùng rồi đưa chuỗi đó cho shell, ký tự trong input có thể được shell diễn giải thành toán tử, chuyển hướng, command substitution hoặc một lệnh khác. Đây là command injection.

Trong phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, bài học thuộc chương **Output cho shell và hệ điều hành** và tập trung vào cách truyền lệnh cùng tham số thành các argument tách biệt. Thay vì tạo một chuỗi command hoàn chỉnh, ứng dụng chọn executable cố định và truyền một mảng argument qua API process không bật shell. Cách này giữ dữ liệu ở vai trò argument, nhưng vẫn cần allowlist executable/option, kiểm tra semantics của từng argument, giới hạn quyền và kiểm soát tài nguyên.

## 1. Vì sao nối chuỗi command nguy hiểm?

Shell không chỉ tách command theo khoảng trắng. Nó còn diễn giải cú pháp như:

- Dấu phân cách command và pipeline.
- Chuyển hướng input/output.
- Command substitution và expansion biến.
- Wildcard/globbing và word splitting.
- Quote, escape và nhóm biểu thức.
- Toán tử điều kiện, background và subshell.

Khi input được nối vào một chuỗi shell, dữ liệu có thể trở thành cú pháp. Ví dụ sau là mẫu không an toàn:

~~~js
import { exec } from "node:child_process";

// KHÔNG AN TOÀN: userFile được nối vào command string.
exec("image-tool --resize 640 " + userFile);
~~~

Nếu userFile chứa ký tự có ý nghĩa với shell, shell có thể tách nó thành nhiều token hoặc diễn giải thành cấu trúc khác. Việc loại bỏ một vài ký tự như dấu chấm phẩy không đủ vì shell có nhiều cơ chế cú pháp và cách escape khác nhau.

Command injection có thể xảy ra cả khi input trông như tên file, URL, tên archive hoặc giá trị filter. Dữ liệu không cần chứa một lệnh hoàn chỉnh; chỉ cần làm thay đổi cách shell phân tích command đã được ứng dụng tạo.

## 2. Phân biệt executable, argument và shell syntax

Khi tạo process, cần phân biệt ba khái niệm:

| Thành phần | Ý nghĩa | Ai nên kiểm soát? |
|---|---|---|
| Executable | Chương trình được hệ điều hành khởi chạy, ví dụ một binary đã cài đặt. | Ứng dụng hoặc cấu hình triển khai tin cậy. |
| Argument | Các giá trị được truyền cho chương trình dưới dạng từng phần tử riêng. | Ứng dụng định nghĩa cấu trúc; dữ liệu động được validate theo semantics. |
| Shell syntax | Cú pháp như pipe, redirect, substitution hoặc command chaining. | Không để input không tin cậy tạo ra; thường không cần shell cho tác vụ ứng dụng. |

API process an toàn nhận executable và danh sách argument riêng. Hệ điều hành tạo process với argument vector hoặc cơ chế tương đương; shell không được gọi để diễn giải một command string. Cần dùng đúng API của runtime và kiểm tra tùy chọn shell có bị bật hay không.

Không nhầm “đã tách argument” với “mọi argument đều an toàn”. Chương trình đích có thể có option nguy hiểm, option có thể nhận tên file bắt đầu bằng dấu gạch ngang, hoặc một argument có thể mang cú pháp riêng của chương trình. Tách argument ngăn shell diễn giải metacharacter; validation theo semantics của executable vẫn cần thiết.

## 3. Node.js: dùng spawn hoặc execFile với argument array

Trong Node.js, child_process.exec chạy command thông qua shell. Với dữ liệu động, ưu tiên spawn hoặc execFile và truyền argument bằng array; không bật shell.

~~~js
import { spawn } from "node:child_process";

function resizeImage(inputPath, outputPath) {
  const child = spawn(
    "/usr/local/bin/image-tool",
    [
      "--resize",
      "640",
      "--input",
      inputPath,
      "--output",
      outputPath
    ],
    {
      shell: false,
      cwd: "/srv/app/work",
      env: {
        PATH: "/usr/bin:/bin",
        LANG: "C.UTF-8"
      },
      stdio: ["ignore", "pipe", "pipe"]
    }
  );

  return child;
}
~~~

Trong ví dụ, executable là đường dẫn cố định do deployment quản lý; mỗi option và value là một phần tử riêng; shell bị tắt; working directory và environment được kiểm soát. inputPath và outputPath vẫn phải là đường dẫn do server resolve trong vùng được phép, không lấy raw path từ client.

Nếu không cần stream output, execFile có thể phù hợp hơn vì nó chạy executable với argument array và không cần shell theo mặc định:

~~~js
import { execFile } from "node:child_process";
import { promisify } from "node:util";

const execFileAsync = promisify(execFile);

async function inspectDocument(storagePath) {
  const result = await execFileAsync(
    "/usr/local/bin/document-inspector",
    ["--format", "json", "--", storagePath],
    {
      shell: false,
      cwd: "/srv/app/work",
      timeout: 10_000,
      maxBuffer: 1_000_000,
      windowsHide: true,
      env: {
        PATH: "/usr/bin:/bin",
        LANG: "C.UTF-8"
      }
    }
  );

  return result.stdout;
}
~~~

Tùy chọn -- chỉ có ý nghĩa nếu executable hỗ trợ quy ước đó; nó thường báo cho chương trình rằng các argument tiếp theo là operand, không phải option. Không phải mọi chương trình đều hỗ trợ --. Phải kiểm tra tài liệu và behavior của executable cụ thể. Nếu không hỗ trợ, hãy dùng đường dẫn tuyệt đối đã resolve, tên file do server tạo hoặc API khác để tránh option injection.

### 3.1. Vì sao exec vẫn cần được review?

exec nhận một command string và thường chạy qua shell. Không truyền input không tin cậy vào chuỗi đó, kể cả khi đã quote thủ công. Nếu tác vụ cần pipe hoặc redirect, ưu tiên kết nối stream giữa các process bằng API runtime, hoặc dùng file tạm có quyền phù hợp. Chỉ dùng shell khi thực sự cần một script cố định đã được review và không nội suy dữ liệu không tin cậy vào source.

## 4. Python: subprocess với list argument

Trong Python, subprocess.run với danh sách argument và shell=False giữ từng giá trị thành một argument riêng:

~~~python
import subprocess

def inspect_file(storage_path):
    result = subprocess.run(
        [
            "/usr/local/bin/document-inspector",
            "--format",
            "json",
            "--",
            storage_path,
        ],
        shell=False,
        cwd="/srv/app/work",
        env={
            "PATH": "/usr/bin:/bin",
            "LANG": "C.UTF-8",
        },
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )
    return result.stdout
~~~

Ví dụ dùng executable cố định, list argument, working directory, environment giới hạn, stdin không nhận dữ liệu tùy ý, timeout và check=True. Nếu chương trình cần stdin, truyền nội dung đã giới hạn qua input hoặc pipe; không tạo command string từ nội dung đó.

Không chuyển list argument thành một chuỗi rồi gọi shell=True. Việc dùng shlex.quote hoặc một hàm escape tương tự chỉ phù hợp cho một shell cụ thể và một ngữ cảnh cụ thể; nó không thay thế argument array và không giải quyết option injection ở chương trình đích.

## 5. Java: ProcessBuilder với List<String>

Trong Java, ProcessBuilder nhận executable và từng argument dưới dạng danh sách:

~~~java
import java.io.IOException;
import java.util.List;
import java.util.Map;

public final class DocumentInspector {
    public static Process start(String storagePath) throws IOException {
        List<String> command = List.of(
            "/usr/local/bin/document-inspector",
            "--format",
            "json",
            "--",
            storagePath
        );

        ProcessBuilder builder = new ProcessBuilder(command);
        builder.directory(new java.io.File("/srv/app/work"));
        Map<String, String> environment = builder.environment();
        environment.clear();
        environment.put("PATH", "/usr/bin:/bin");
        environment.put("LANG", "C.UTF-8");
        builder.redirectInput(ProcessBuilder.Redirect.DISCARD);

        return builder.start();
    }
}
~~~

Không tạo một chuỗi duy nhất rồi truyền qua cmd.exe, PowerShell hoặc sh. Nếu phải chạy trên Windows, chọn executable và argument theo đúng môi trường triển khai; không giả định quoting/escaping của Unix shell áp dụng cho Windows command interpreter. ProcessBuilder tách các argument ở API, nhưng chương trình con và runtime trên nền tảng vẫn có quy tắc xử lý command line riêng; kiểm thử trên hệ điều hành thực tế.

## 6. Tách argument không ngăn option injection

Giả sử ứng dụng gọi công cụ với một file do người dùng chọn. Dù không dùng shell, tên file bắt đầu bằng dấu gạch ngang có thể bị chương trình đích hiểu là option. Một argument riêng biệt vẫn có thể mang ý nghĩa option theo parser của executable.

Các biện pháp:

- Dùng storage key do server tạo thay cho tên file client.
- Resolve file vào một thư mục làm việc riêng và truyền đường dẫn đã kiểm tra.
- Dùng -- nếu chương trình hỗ trợ để kết thúc phần option.
- Dùng API hoặc thư viện thay cho process ngoài nếu có thể.
- Không cho client chọn tên option, executable hoặc subcommand.
- Với giá trị enum, map logical key sang literal cố định.
- Với số, parse thành kiểu số, kiểm tra range rồi serialize theo format mong đợi.
- Với path, kiểm tra containment và symlink theo bài học path input.

Không chỉ kiểm tra ký tự lạ. Một chuỗi như --config hoặc --output có thể không chứa ký tự shell nguy hiểm nhưng vẫn làm thay đổi behavior của chương trình. Policy phải dựa vào vai trò argument.

## 7. Allowlist executable, subcommand và option

Executable phải được chọn từ cấu hình tin cậy, không lấy từ request:

~~~js
const TOOLS = Object.freeze({
  imageResize: "/usr/local/bin/image-tool",
  documentScan: "/usr/local/bin/document-inspector"
});

const FORMAT_OPTIONS = Object.freeze({
  png: "--format=png",
  jpeg: "--format=jpeg",
  webp: "--format=webp"
});

function resolveImageFormat(formatKey) {
  const option = FORMAT_OPTIONS[formatKey];
  if (!option) {
    throw new TypeError("Định dạng ảnh không được hỗ trợ");
  }
  return option;
}
~~~

Ở đây formatKey là khóa logic từ API; option được ánh xạ sang literal do ứng dụng quản lý. Không cho client gửi chuỗi option tùy ý hoặc tên executable. Nếu một công cụ có nhiều subcommand, ánh xạ từng use case sang subcommand cố định thay vì ghép tên lệnh từ input.

Dùng đường dẫn tuyệt đối cho executable khi có thể. Nếu dùng PATH, bảo đảm PATH không chứa thư mục có thể bị người dùng hoặc process không tin cậy ghi. Tránh thư mục làm việc hiện tại mơ hồ; một executable có tên giống lệnh hệ thống có thể bị thay thế nếu lookup path không được kiểm soát.

## 8. Path, working directory và file descriptor

Tách argument không giải quyết path traversal. Nếu một argument là path, ứng dụng phải:

1. Nhận object ID hoặc storage key do server quản lý thay vì raw path client.
2. Lấy path từ metadata tin cậy.
3. Resolve dưới root được cấu hình.
4. Kiểm tra containment và symlink/reparse point theo hệ điều hành.
5. Chỉ cấp process quyền đọc/ghi những file cần thiết.

Working directory cũng ảnh hưởng cách chương trình tìm file tương đối, config, plugin và output. Đặt cwd cố định, riêng cho job và không cho client chọn. Dùng file descriptor/handle hoặc thư viện có API nhận stream nếu phù hợp, tránh tạo đường dẫn tạm có thể bị process khác thay thế.

Không chạy công cụ trong thư mục upload có quyền ghi chung nếu chương trình có thể tự đọc config, plugin hoặc file thực thi từ thư mục đó. Tách input, workspace và output; đặt permission tối thiểu và cleanup file tạm theo storage key do server tạo.

## 9. Environment, stdin và process inheritance

Một process con có thể thừa hưởng environment, working directory, file descriptor, handle và quyền của process cha. Những dữ liệu này có thể ảnh hưởng behavior hoặc làm lộ bí mật:

- PATH quyết định nơi tìm executable phụ hoặc command con.
- HOME, TMPDIR và biến cấu hình có thể khiến tool đọc config hoặc ghi file ở vị trí ngoài dự kiến.
- Proxy variables có thể định tuyến traffic qua proxy ngoài policy.
- Token, cloud credential và database secret trong environment có thể bị process con đọc.
- stdin có thể chứa dữ liệu nhạy cảm hoặc dữ liệu lớn.
- stdout/stderr có thể chứa nội dung file, token hoặc thông tin nội bộ.

Chỉ truyền environment variables cần thiết; không kế thừa toàn bộ môi trường nếu tool không cần. Dùng thư mục tạm riêng, giới hạn quyền và không đưa secret vào argument vì argument có thể xuất hiện trong process listing hoặc telemetry. Nếu tool cần credential, dùng cơ chế cấp quyền tối thiểu và có vòng đời ngắn phù hợp.

Không nối input vào stdin của một shell interpreter như một cách né shell injection. Dữ liệu đưa vào stdin vẫn có thể là script hoặc query language mà chương trình đích diễn giải. Hãy xác định stdin là dữ liệu hay ngôn ngữ lệnh; nếu là dữ liệu, dùng format có cấu trúc, parser strict và giới hạn kích thước.

## 10. Timeout, output limit và kiểm soát tài nguyên

Một command không bị injection vẫn có thể gây cạn tài nguyên hoặc treo worker. Đặt ngân sách:

- Timeout tổng và cancellation khi request/job bị hủy.
- Giới hạn số process đồng thời theo tenant hoặc loại tác vụ.
- Giới hạn CPU, memory, file size, disk usage và số file tạo ra.
- Giới hạn stdout/stderr và số byte đọc từ pipe.
- Giới hạn số child process và process tree; khi timeout, kết thúc cả nhóm process liên quan nếu runtime hỗ trợ.
- Dùng quota và queue cho tác vụ nặng; không tạo process mới không giới hạn theo số item trong request.
- Đặt rate limit và audit cho các tác vụ có chi phí cao.

Với Node.js execFile, maxBuffer giới hạn lượng output được buffer trước khi API báo lỗi; với spawn streaming, ứng dụng phải tự đếm byte và dừng đọc/terminate theo policy. Trong Python, capture_output có thể giữ toàn bộ output trong memory; với output lớn, đọc stream theo từng phần và giới hạn tổng byte. Không giả định timeout luôn kết thúc mọi process con do executable tạo.

## 11. Kiểm soát quyền và cô lập process

Chương trình được gọi thường chạy với quyền của ứng dụng. Nếu ứng dụng có quyền đọc nhiều thư mục hoặc truy cập secret, một lỗi trong tool có thể tác động toàn bộ quyền đó. Giảm blast radius:

- Chạy worker/tool bằng service account riêng, quyền tối thiểu.
- Không chạy dưới quyền administrator/root nếu không cần.
- Giới hạn filesystem access vào input/output directory của job.
- Dùng container, sandbox hoặc OS isolation phù hợp cho parser xử lý file không tin cậy.
- Tắt network egress nếu tool không cần mạng.
- Không mount secret hoặc socket nhạy cảm vào sandbox.
- Giới hạn syscall/capability theo nền tảng nếu hạ tầng hỗ trợ.
- Tách job của tenant khác nhau và không dùng workspace chung có quyền ghi.

Argument array bảo vệ ranh giới shell parsing, không biến executable dễ bị khai thác thành chương trình an toàn. Một file độc hại vẫn có thể khai thác parser của image/document tool; cần cập nhật tool, sandbox, giới hạn tài nguyên và quét nội dung theo threat model.

## 12. Khi thực sự cần shell hoặc pipeline

Một số tác vụ cần pipeline hoặc shell feature. Trước hết hãy xem có thể nối stdout của process A vào stdin process B bằng stream API, ghi file tạm an toàn hoặc dùng thư viện trực tiếp không. Nếu bắt buộc dùng shell:

- Script hoặc command template phải cố định, được review và version control.
- Không nối dữ liệu không tin cậy vào source script.
- Truyền dữ liệu qua stdin hoặc file dữ liệu có format rõ, không coi dữ liệu là script.
- Dùng executable và interpreter cố định, đường dẫn tuyệt đối và environment tối thiểu.
- Validate mọi tham số theo allowlist và semantics.
- Tách quyền, giới hạn tài nguyên, timeout và output.
- Test trên đúng shell và hệ điều hành production.

Không dùng shell quoting thủ công như lớp bảo vệ chung. Cách escape của POSIX sh khác PowerShell và cmd.exe; ngay trong một shell, quoting cũng phụ thuộc context như command, argument, redirection hoặc nested script. Nếu một tính năng cần tạo script động, xem lại kiến trúc để thay bằng API có cấu trúc.

## 13. Không để output của process trở thành dữ liệu tin cậy

stdout và stderr có thể chứa tên file, nội dung tài liệu, đường dẫn, lỗi parser hoặc dữ liệu do input tác động. Khi hiển thị hoặc ghi log:

- Xem output là dữ liệu không tin cậy.
- Giới hạn số byte và số dòng.
- Redact token, path nội bộ và dữ liệu cá nhân.
- Dùng structured logging, escape CR/LF và control character.
- Khi hiển thị HTML, dùng textContent hoặc template auto-escaping.
- Khi trả JSON, dùng JSON serializer.
- Không nối output vào SQL, shell command hoặc response header.
- Không phản chiếu stderr nguyên văn cho client; map sang mã lỗi ổn định.

Exit code chỉ là một tín hiệu; cần kiểm tra theo hợp đồng của tool. Một số chương trình dùng mã khác 0 cho warning hoặc partial result; một số chương trình có thể trả 0 dù output không hợp lệ. Kiểm tra cả exit status, output schema, file artifact và trạng thái job.

## 14. Ví dụ pipeline an toàn không cần shell

Nếu cần chạy một công cụ đọc file rồi chuyển output sang một công cụ khác, có thể nối stream giữa hai process thay vì tạo chuỗi có pipe:

~~~js
import { spawn } from "node:child_process";

function convertDocument(inputPath, outputPath) {
  const reader = spawn(
    "/usr/local/bin/document-export",
    ["--format", "text", "--input", inputPath],
    { shell: false, stdio: ["ignore", "pipe", "pipe"] }
  );

  const writer = spawn(
    "/usr/local/bin/text-normalizer",
    ["--output", outputPath],
    { shell: false, stdio: ["pipe", "ignore", "pipe"] }
  );

  reader.stdout.pipe(writer.stdin);

  return { reader, writer };
}
~~~

Đây là sơ đồ ý tưởng; triển khai đầy đủ cần xử lý error event, exit code của cả hai process, pipe close, backpressure, timeout, output path containment và cleanup khi một process thất bại. Cần giới hạn tổng bytes qua pipe. Không để writer chạy tiếp khi reader lỗi hoặc ngược lại; trạng thái job chỉ thành công khi cả hai process kết thúc theo hợp đồng.

## 15. Kiểm thử command construction và process boundary

Kiểm thử cần chứng minh dữ liệu được truyền như một argument duy nhất, không thay đổi executable hoặc option, và process chạy trong giới hạn đã định:

| Nhóm | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| Argument separation | Giá trị có khoảng trắng, quote, dấu chấm phẩy, pipe, redirect hoặc dollar sign | Mỗi giá trị vẫn là một argument; không có shell interpretation. |
| Executable selection | Input cố chọn executable hoặc subcommand khác | Bị từ chối; executable lấy từ cấu hình cố định. |
| Option injection | Filename bắt đầu bằng dấu gạch ngang hoặc giống option | Được xử lý như operand theo API tool hoặc bị từ chối. |
| Allowlist | Enum/format/operation ngoài danh sách | Bị từ chối trước khi tạo process. |
| Path handling | Absolute path, traversal, symlink và path ngoài workspace | Không đọc/ghi ngoài vùng được phép. |
| Shell flag | Kiểm tra cấu hình child process | shell=false hoặc API không dùng shell được xác nhận. |
| Environment | Biến môi trường không cần thiết và secret | Không bị kế thừa ngoài allowlist. |
| Working directory | cwd sai hoặc thư mục có thể bị người dùng ghi | Job chạy trong workspace riêng do server quản lý. |
| Timeout | Tool treo hoặc tạo child process | Hết hạn và process tree bị dừng theo policy. |
| Output flood | stdout/stderr vượt giới hạn | Output bị giới hạn; worker không tăng memory vô hạn. |
| Exit behavior | Exit code lỗi, partial output hoặc artifact thiếu | Job không được đánh dấu thành công sai. |
| OS differences | Windows và Unix-like runtime | Argument semantics và path policy được test trên môi trường triển khai. |
| Logging | Output chứa CR/LF, token hoặc path nội bộ | Log giữ cấu trúc, redact secret và không lộ dữ liệu. |

Trong unit test, có thể thay process runner bằng fake để kiểm tra executable, argument array, cwd, env và timeout. Integration test cần chạy một helper vô hại trong sandbox để xác minh argument boundary và output handling. Không dùng payload phá hoại hoặc thử command injection trên máy production.

## 16. Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Nối input vào command string | Shell có thể diễn giải input thành cú pháp. | Dùng executable cố định và argument array. |
| Dùng exec với input động | Command được chuyển qua shell. | Dùng spawn/execFile hoặc API tương đương với shell tắt. |
| Quote thủ công rồi gọi shell | Escape phụ thuộc shell/context và dễ sai. | Tránh shell; nếu bắt buộc, script cố định và input qua kênh dữ liệu. |
| Nghĩ argument array giải quyết mọi rủi ro | Chương trình vẫn có thể hiểu argument như option hoặc expression. | Allowlist và validate theo semantics của executable. |
| Cho client chọn executable hoặc option | Có thể chạy tool khác hoặc bật chức năng nguy hiểm. | Mapping logical key sang literal cố định. |
| Không dùng -- khi tool hỗ trợ | Operand bắt đầu bằng dấu gạch ngang có thể bị hiểu là option. | Dùng delimiter theo tài liệu; nếu không hỗ trợ, tạo tên server-side. |
| Dùng PATH/cwd không kiểm soát | Có thể gọi nhầm binary hoặc đọc config/plugin không mong muốn. | Executable path và cwd cố định, quyền thư mục chặt. |
| Kế thừa toàn bộ environment | Process con có thể nhận secret hoặc cấu hình không mong muốn. | Environment allowlist tối thiểu. |
| Không timeout/output limit | Tool có thể treo hoặc làm cạn memory/disk. | Đặt quota, timeout, concurrency và giới hạn stream. |
| Hiển thị stderr nguyên văn | Rò rỉ path, secret hoặc dữ liệu nội bộ. | Map lỗi và encode output theo sink. |

## 17. Checklist thiết kế và review

1. Có thể dùng thư viện/API thay cho process ngoài không?
2. Executable có cố định hoặc được chọn từ allowlist do server quản lý không?
3. Mỗi argument có được truyền riêng qua array/List thay vì nối command string không?
4. Shell có bị tắt rõ ràng và không có input nào được diễn giải thành script không?
5. Option, subcommand, format và operation có được ánh xạ từ enum/allowlist không?
6. Argument path có dùng storage key hoặc path đã resolve/containment check không?
7. Có xử lý option injection và delimiter -- theo behavior thật của executable không?
8. cwd, PATH và environment có tối thiểu, cố định và không chứa secret không cần thiết không?
9. stdin, stdout và stderr có giới hạn, timeout, cancellation và cleanup không?
10. Process chạy với quyền tối thiểu, workspace riêng và network/filesystem access phù hợp không?
11. Exit code, output schema và artifact có được xác minh trước khi đánh dấu job thành công không?
12. Logging và UI có xử lý process output như dữ liệu không tin cậy không?
13. Unit/integration test có xác minh argument boundary trên hệ điều hành triển khai không?

Tách argument là biện pháp cốt lõi để ngăn shell diễn giải dữ liệu như cú pháp. Chọn executable cố định, truyền từng argument qua API process không bật shell, ánh xạ option bằng allowlist và kiểm tra path/giá trị theo semantics của chương trình. Sau đó giới hạn environment, quyền, thời gian và output của process. Nếu một tác vụ thực sự cần shell, giữ script cố định và truyền dữ liệu qua kênh dữ liệu riêng; không nội suy input vào command source.
