# Không truyền input trực tiếp vào shell command

## Mục tiêu

Ứng dụng đôi khi cần gọi một chương trình hệ điều hành để xử lý ảnh, nén tệp, tạo báo cáo, chạy bộ chuyển đổi hoặc thực hiện một tác vụ quản trị. Rủi ro xuất hiện khi dữ liệu do người dùng kiểm soát được ghép vào command string rồi đưa cho shell hoặc trình thông dịch lệnh. Shell có thể phân tích dấu phân cách, phép chuyển hướng, pipeline, biến môi trường và cú pháp điều khiển như một phần của chương trình. Dữ liệu dự định là tên tệp hoặc tham số có thể bị diễn giải thành một lệnh hay thao tác khác.

Biện pháp ưu tiên là không gọi shell nếu có API thư viện hoặc API hệ điều hành thực hiện được công việc. Nếu thật sự cần chạy tiến trình, hãy chọn executable cố định, truyền từng argument qua API không khởi chạy shell, kiểm tra giá trị theo schema và allowlist, giới hạn quyền tiến trình và xử lý output như dữ liệu không tin cậy.

Bỏ shell chỉ loại bỏ một lớp phân tích cú pháp. Chương trình đích vẫn có thể hiểu một argument bắt đầu bằng dấu gạch ngang là option, hiểu đường dẫn theo thư mục hiện tại, đọc biến môi trường hoặc diễn giải nội dung theo một ngôn ngữ riêng. Vì vậy, cần phòng chống cả shell injection lẫn argument injection, path confusion và lạm dụng quyền của tiến trình con.

Sau bài học, người học có thể:

1. Giải thích cách shell injection xảy ra khi dữ liệu được ghép vào command string.
2. Phân biệt shell injection với argument injection và path injection.
3. Ưu tiên API thư viện hoặc API hệ điều hành thay cho shell command.
4. Gọi executable cố định với danh sách argument tách biệt và shell bị tắt.
5. Kiểm soát executable path, option, file path, working directory và environment.
6. Giới hạn quyền, thời gian, tài nguyên và output của tiến trình con.
7. Xử lý stdout, stderr và exit code như dữ liệu không tin cậy.
8. Kiểm thử các trường hợp có khoảng trắng, ký tự đặc biệt, đường dẫn bất thường và option không mong muốn.

## 1. Vì sao ghép input vào shell command nguy hiểm?

### 1.1. Shell phân tích cú pháp trước khi chạy chương trình

Khi ứng dụng chạy một lệnh qua shell, dữ liệu thường trải qua ít nhất hai bước diễn giải:

1. Shell phân tích command string thành executable, arguments, pipeline, redirection, expansion và các cấu trúc điều khiển.
2. Chương trình đích tiếp tục phân tích arguments theo cú pháp riêng của nó.

Một chuỗi mà ứng dụng nghĩ là một tên tệp có thể được shell hiểu là cú pháp. Kết quả có thể làm thay đổi số lượng lệnh được chạy, executable được gọi, nơi output được ghi hoặc dữ liệu được chuyển qua pipeline.

Ví dụ nguy hiểm:

~~~javascript
const command = "image-tool --input " + userFile;
exec(command);
~~~

Nếu userFile chứa khoảng trắng hoặc ký tự có ý nghĩa với shell, ranh giới argument có thể thay đổi. Việc thêm dấu nháy quanh chuỗi cũng không phải giải pháp tổng quát vì cách escape và quote khác nhau giữa POSIX shell, cmd.exe, PowerShell và từng chương trình.

### 1.2. Shell injection có thể tạo thao tác ngoài dự kiến

Khi input được diễn giải như cú pháp, attacker có thể tìm cách khiến tiến trình thực hiện thêm thao tác, thay đổi option, chuyển hướng output hoặc truy cập tài nguyên khác trong phạm vi quyền của tiến trình.

Tác động phụ thuộc vào:

- Quyền của tài khoản chạy ứng dụng.
- Executable được gọi và các chương trình nó có thể gọi tiếp.
- Thư mục làm việc và quyền truy cập filesystem.
- Biến môi trường và PATH.
- Quyền truy cập mạng, secret và credential.
- Nội dung dữ liệu và parser mà chương trình đích sử dụng.
- Cách ứng dụng xử lý output và lỗi.

Nếu tiến trình web chạy với quyền cao, một lỗi command injection có thể ảnh hưởng tới nhiều tài nguyên hơn chức năng ban đầu. Không xem command là an toàn chỉ vì nó gọi một công cụ quen thuộc.

### 1.3. Không chỉ shell mới là ranh giới nguy hiểm

Một input có thể đi qua nhiều parser:

~~~text
HTTP request
    |
    v
Application validation
    |
    v
Process API
    |
    v
Operating system process creation
    |
    v
Optional shell or command interpreter
    |
    v
Target program argument parser
    |
    v
File format / template / expression parser
~~~

Mỗi parser có quy tắc riêng. Một giá trị an toàn ở parser này chưa chắc an toàn ở parser kế tiếp. Không dùng một phép escape duy nhất để bảo vệ mọi lớp.

## 2. Phân biệt shell injection và argument injection

### 2.1. Shell injection

Shell injection xảy ra khi ứng dụng đưa dữ liệu không tin cậy vào command string được shell phân tích. Dữ liệu có thể làm thay đổi cấu trúc lệnh, thêm command hoặc thay đổi redirection.

Nguyên nhân thường gặp:

- Dùng API chạy command string có shell.
- Ghép dữ liệu request vào chuỗi lệnh.
- Dùng shell script template có biến chưa kiểm soát.
- Gọi cmd.exe, PowerShell, sh hoặc bash với command text động.
- Dùng Invoke-Expression hoặc cơ chế tương đương để thực thi chuỗi.

### 2.2. Argument injection

Argument injection có thể xảy ra ngay cả khi shell đã tắt. Ứng dụng truyền đúng một argument nhưng chương trình đích diễn giải giá trị đó như option, subcommand hoặc cú pháp riêng.

Ví dụ, một tên tệp bắt đầu bằng dấu gạch ngang có thể bị công cụ hiểu là option. Một giá trị được truyền vào option có thể làm chương trình bật chế độ khác, đọc file khác hoặc ghi output vào vị trí ngoài dự kiến.

Do đó, danh sách argument tách biệt là kiểm soát quan trọng nhưng chưa đủ. Cần biết chương trình đích hiểu từng argument như thế nào.

### 2.3. Path injection và option confusion

Đường dẫn do người dùng gửi có thể chứa thành phần thư mục cha, separator, tên thiết bị đặc biệt hoặc symlink dẫn ra ngoài vùng dự kiến. Ngay cả khi không có shell, chương trình đích có thể mở hoặc ghi file khác với file ứng dụng dự định.

Option confusion xảy ra khi dữ liệu được đặt ở vị trí mà chương trình đích hiểu là cờ hoặc tùy chọn. Dùng dấu kết thúc options như -- có thể giúp với một số chương trình, nhưng không phải mọi chương trình đều hỗ trợ hoặc xử lý giống nhau.

| Loại lỗi | Parser hoặc thành phần diễn giải | Kiểm soát chính |
|---|---|---|
| Shell injection | Shell hoặc command interpreter | Không dùng shell; không ghép command string |
| Argument injection | Argument parser của chương trình đích | Arguments tách biệt, allowlist và kiểm tra option |
| Path injection | Filesystem API hoặc chương trình đích | Resolve/canonicalize path, giới hạn root, kiểm tra symlink |
| Environment injection | Runtime và chương trình con | Environment tối thiểu, không nhận env key/value tùy ý |
| Output injection | Log, terminal, HTML hoặc parser tiếp theo | Giới hạn và encode output theo context |

## 3. Ưu tiên API thay cho gọi lệnh

### 3.1. Dùng thư viện trực tiếp nếu có thể

Trước khi gọi tiến trình, kiểm tra xem chức năng có API trong runtime hoặc thư viện được duy trì hay không.

Ví dụ:

- Dùng thư viện ảnh để resize thay vì gọi công cụ dòng lệnh.
- Dùng API nén để tạo archive thay vì ghép lệnh zip.
- Dùng thư viện filesystem để đọc, ghi, rename hoặc xóa file.
- Dùng API crypto để hash hoặc ký dữ liệu.
- Dùng thư viện PDF hoặc document được duy trì thay vì chạy command tùy tiện.
- Dùng API hệ thống để lấy thông tin tiến trình hoặc metadata.

API chuyên dụng thường cho phép truyền dữ liệu theo kiểu và tham số rõ ràng, giảm số parser phải đi qua. Tuy vậy, thư viện vẫn cần được cập nhật, giới hạn tài nguyên và dùng đúng cách.

### 3.2. Khi nào cần tiến trình con?

Có thể cần gọi executable riêng khi:

- Chỉ công cụ đó hỗ trợ định dạng hoặc thiết bị.
- Có một worker chuyên biệt được vận hành độc lập.
- Tác vụ cần isolation hoặc resource quota riêng.
- Tổ chức đã chuẩn hóa một executable và có contract rõ.
- Một chương trình legacy chưa thể thay bằng API.

Trong các trường hợp này, gọi tiến trình phải là một boundary được thiết kế, không phải tiện ích ghép chuỗi ở bất kỳ controller nào.

### 3.3. Tạo wrapper có contract rõ

Thay vì để mọi module tự gọi process API, tạo một wrapper hoặc service chuyên trách. Wrapper nhận dữ liệu có kiểu, kiểm tra quyền và schema, ánh xạ sang executable cùng argument cố định, áp dụng quota và chuẩn hóa kết quả.

Ví dụ, image conversion service có thể nhận:

- Asset ID đã được xác minh.
- Format đầu ra thuộc enum được hỗ trợ.
- Chiều rộng và chiều cao trong giới hạn.
- Output location do server tạo.

Nó không nhận raw command, executable path, option string hoặc environment map từ request.

## 4. Gọi executable với arguments tách biệt

### 4.1. Không truyền command string qua shell

Với Node.js, API exec chạy command qua shell. API execFile hoặc spawn có thể gọi executable trực tiếp khi shell bị tắt. Hãy dùng executable path cố định và truyền arguments thành mảng.

Mẫu minh họa:

~~~javascript
import { execFile } from "node:child_process";

const executable = "/usr/local/bin/image-tool";

const args = [
  "--input",
  validatedInputPath,
  "--output",
  serverGeneratedOutputPath,
  "--format",
  allowedFormat
];

execFile(
  executable,
  args,
  {
    shell: false,
    cwd: controlledWorkingDirectory,
    env: minimalEnvironment,
    timeout: 15000,
    maxBuffer: 1024 * 1024
  },
  (error, stdout, stderr) => {
    if (error) {
      handleProcessFailure(error);
      return;
    }

    handleBoundedOutput(stdout, stderr);
  }
);
~~~

Ví dụ cần được điều chỉnh theo thư viện và hệ điều hành thực tế. Điểm quan trọng là executable được chọn bởi ứng dụng, mỗi argument là một phần tử riêng, shell bị tắt, working directory và environment được kiểm soát, đồng thời có timeout và giới hạn buffer.

Không thay executable bằng một giá trị do người dùng gửi. Không nối args thành một chuỗi rồi truyền cho API khác.

### 4.2. Ví dụ Python

Với Python, dùng subprocess với danh sách arguments và shell=False:

~~~python
import subprocess

result = subprocess.run(
    [
        "/usr/local/bin/image-tool",
        "--input",
        validated_input_path,
        "--output",
        server_generated_output_path,
        "--format",
        allowed_format,
    ],
    shell=False,
    cwd=controlled_working_directory,
    env=minimal_environment,
    timeout=15,
    check=True,
    capture_output=True,
    text=True,
)
~~~

Không dùng chuỗi command chứa input động với shell=True. Nếu truyền dữ liệu vào stdin, chỉ làm khi chương trình có contract đọc dữ liệu từ stdin; vẫn phải giới hạn kích thước, timeout và định dạng.

### 4.3. Ví dụ .NET

Trong .NET hiện đại, ProcessStartInfo.ArgumentList cho phép thêm từng argument và tránh tự ghép command line bằng tay:

~~~csharp
var startInfo = new ProcessStartInfo
{
    FileName = "/usr/local/bin/image-tool",
    WorkingDirectory = controlledWorkingDirectory,
    UseShellExecute = false,
    RedirectStandardOutput = true,
    RedirectStandardError = true
};

startInfo.ArgumentList.Add("--input");
startInfo.ArgumentList.Add(validatedInputPath);
startInfo.ArgumentList.Add("--output");
startInfo.ArgumentList.Add(serverGeneratedOutputPath);
startInfo.ArgumentList.Add("--format");
startInfo.ArgumentList.Add(allowedFormat);

using var process = Process.Start(startInfo);
~~~

Cần tiếp tục đọc stdout và stderr, áp dụng timeout, giới hạn output, hủy tiến trình khi quá hạn và kiểm tra exit code. Không tự quote từng argument rồi ghép vào ProcessStartInfo.Arguments nếu API ArgumentList có sẵn.

### 4.4. Hiểu giới hạn của argument array

Argument array loại bỏ bước shell parsing khi API thực sự gọi process trực tiếp. Nhưng chương trình đích vẫn có parser riêng. Nó có thể hiểu argument như option, expression, file pattern, template hoặc script.

Vì vậy:

- Không để input quyết định tên executable.
- Không để input quyết định option hoặc subcommand tùy ý.
- Kiểm tra value theo kiểu và allowlist.
- Dùng option terminator như -- nếu công cụ hỗ trợ và vị trí đó phù hợp.
- Không giả định -- bảo vệ được mọi tool hoặc mọi argument.
- Đọc tài liệu của executable và kiểm thử parser thực tế.

## 5. Kiểm soát executable, option và subcommand

### 5.1. Executable path phải do ứng dụng quyết định

Không nhận tên chương trình hoặc đường dẫn executable từ request. Nếu ứng dụng cần chọn một trong nhiều công cụ, ánh xạ một enum nghiệp vụ sang các đường dẫn cố định đã cấu hình.

Ưu tiên đường dẫn tuyệt đối tới executable đã cài đặt và kiểm soát quyền ghi. Nếu dùng tên executable qua PATH, kết quả có thể thay đổi theo environment, working directory hoặc PATH bị sửa. Không cho người dùng ghi vào thư mục chứa executable hoặc thư mục được ưu tiên trong PATH.

Trên Windows, cần đánh giá thêm cơ chế tìm executable, extension và thư mục tìm kiếm DLL/dependency. Không dựa vào tên ngắn hoặc current directory nếu có thể dùng đường dẫn đã xác minh.

### 5.2. Option và subcommand phải nằm trong allowlist

Không cho người dùng gửi nguyên option string. Thay vì nhận một trường như extraArgs, thiết kế input có kiểu:

| Input nghiệp vụ | Giá trị cho phép | Argument do ứng dụng tạo |
|---|---|---|
| Output format | png, webp | --format và giá trị tương ứng |
| Quality | Số nguyên trong khoảng đã định nghĩa | --quality và số đã kiểm tra |
| Resize mode | fit, crop | --mode và giá trị tương ứng |
| Metadata policy | strip, preserve-approved | Option cố định theo policy |

Không chấp nhận flag lạ chỉ vì nó có cú pháp hợp lệ. Không cho phép người dùng bật chế độ overwrite, execute, recursive, network hoặc plugin nếu tính năng không cần.

### 5.3. Giá trị bắt đầu bằng dấu gạch ngang

Ngay cả khi truyền một argument riêng, giá trị có thể bị tool hiểu là option. Nếu chương trình hỗ trợ dấu -- để kết thúc danh sách options, đặt nó trước positional arguments theo đúng tài liệu của tool.

Ví dụ khái niệm:

~~~text
file-tool --safe-mode -- input-file-name
~~~

Dấu -- không phải chuẩn chung cho mọi executable. Một số chương trình không hỗ trợ, một số đặt delimiter ở vị trí khác, một số có parser riêng. Nếu không có cơ chế kết thúc options, chỉ nhận identifier hoặc filename do server tạo trong một thư mục kiểm soát thay vì nhận chuỗi tùy ý.

### 5.4. Không cho phép raw extra arguments

Một API nhận danh sách args từ client vẫn có thể tạo argument injection. Client có thể thêm option mà endpoint không dự kiến. Hãy nhận các trường nghiệp vụ riêng, validate từng trường và để server tự dựng mảng argument.

Nếu cần chức năng nâng cao, định nghĩa schema và allowlist cụ thể. Không mở một trường command, flags, args hoặc shellOptions tổng quát cho người dùng.

## 6. Xử lý đường dẫn và file an toàn

### 6.1. Không nối path từ input

Không tạo đường dẫn bằng cách nối thư mục gốc với một chuỗi tùy ý rồi giả định nó nằm trong thư mục gốc. Path separator, thành phần thư mục cha, drive prefix, UNC path hoặc cú pháp thiết bị có thể làm thay đổi vị trí đích.

Quy trình:

1. Nhận asset ID hoặc file ID thay vì raw path nếu có thể.
2. Tra cứu file trong database hoặc storage metadata có authorization.
3. Xác định root directory do server quản lý.
4. Resolve đường dẫn bằng API filesystem phù hợp.
5. Xác nhận đường dẫn kết quả nằm trong root được phép theo quy tắc nền tảng.
6. Kiểm tra symlink/reparse point và quyền truy cập theo threat model.
7. Mở file qua API phù hợp và tránh khoảng thời gian giữa kiểm tra với sử dụng nếu có thể.
8. Không dùng path từ client làm output path trực tiếp.

### 6.2. Canonicalization phải theo filesystem

Path normalization khác nhau giữa POSIX và Windows. Windows có drive letter, UNC path, separator khác nhau, case behavior theo filesystem và một số tên thiết bị đặc biệt. POSIX có symlink và mount point. Không dùng một regex chung để xác nhận path an toàn trên mọi hệ điều hành.

Dùng thư viện path/filesystem của nền tảng, nhưng nhớ rằng resolve path không tự loại bỏ race condition. Nếu attacker có thể thay symlink giữa bước kiểm tra và mở file, kiểm tra chuỗi trước đó có thể không đủ. Ưu tiên file handle, directory-relative APIs hoặc storage abstraction có quyền rõ ràng khi threat model yêu cầu.

### 6.3. Dùng tên lưu trữ do server tạo

Đối với file upload hoặc file tạm:

- Tạo object key ngẫu nhiên hoặc ID nội bộ.
- Lưu tên gốc như metadata riêng nếu cần.
- Không dùng tên gốc làm executable argument nếu không cần.
- Không cho file ghi vào thư mục chứa executable hoặc script.
- Tạo thư mục tạm riêng với quyền tối thiểu.
- Xóa file tạm theo lifecycle và chỉ trong thư mục được kiểm soát.

Một tên tệp hiển thị cho người dùng và một object key lưu trữ là hai khái niệm khác nhau.

## 7. Kiểm soát environment, working directory và file descriptor

### 7.1. Environment tối thiểu

Tiến trình con thường kế thừa environment từ ứng dụng. Environment có thể chứa PATH, HOME, TEMP, locale, proxy, token, credential hoặc biến ảnh hưởng hành vi tool.

Không chuyển toàn bộ environment nếu executable chỉ cần một số biến. Tạo environment tối thiểu với giá trị do server kiểm soát. Không nhận tên biến hoặc giá trị environment tùy ý từ request. Không đưa secret vào command line vì command line có thể xuất hiện trong process listing hoặc diagnostic.

Nếu executable cần credential, dùng cơ chế secret injection phù hợp với runtime và hệ điều hành, giới hạn quyền và thời gian sống. Tránh ghi secret vào log hoặc error message.

### 7.2. Working directory cố định

Không dùng working directory do người dùng chọn. Một chương trình có thể đọc file tương đối, ghi output hoặc tìm config/plugin từ current directory. Đặt cwd vào thư mục tạm riêng của job hoặc thư mục được quản lý với quyền phù hợp.

Không để người dùng ghi file vào cwd hoặc các thư mục mà executable tìm kiếm config, plugin hay dependency.

### 7.3. Standard input, output và error

Redirect stdin/stdout/stderr khi cần để không kế thừa terminal hoặc handle không dự kiến. Không đưa dữ liệu tùy ý vào stdin nếu chương trình có thể diễn giải nó như script, expression hoặc command language.

Giới hạn lượng dữ liệu gửi vào stdin và lượng output đọc về. Nếu output quá lớn, dừng hoặc cắt theo policy và đánh dấu job lỗi; không buffer vô hạn trong bộ nhớ.

## 8. Giới hạn quyền và tài nguyên của tiến trình con

### 8.1. Least privilege

Chạy process bằng identity có quyền tối thiểu cần cho tác vụ. Không chạy web application hoặc tool xử lý file bằng tài khoản administrator/root chỉ vì cần truy cập một thư mục.

Tách tác vụ xử lý file khỏi tiến trình web khi phù hợp. Worker chỉ nên đọc input cụ thể, ghi output vào vùng riêng và không truy cập secret hoặc dữ liệu tenant khác. Dùng filesystem permission, container, sandbox hoặc OS isolation phù hợp với nền tảng.

### 8.2. Timeout và hủy tiến trình

Mỗi tác vụ cần deadline. Nếu quá hạn:

- Hủy tiến trình con.
- Hủy hoặc terminate process tree/job object theo nền tảng nếu chương trình có thể sinh child process.
- Dọn file tạm an toàn.
- Đánh dấu job timeout.
- Không giữ request thread vô hạn.
- Ghi nhận request ID và thời gian, không log dữ liệu nhạy cảm.

Trên POSIX, chỉ gửi tín hiệu cho PID cha có thể không dừng toàn bộ process tree. Có thể cần process group hoặc cơ chế quản lý job. Trên Windows, cân nhắc Job Object để quản lý tiến trình con theo nhóm. Dùng API và policy của runtime để đảm bảo timeout có hiệu lực thực tế.

### 8.3. Resource limits

Giới hạn CPU, memory, file size, số file mở, process count, network access và thời gian tùy tác vụ. Công cụ xử lý file có thể bị input crafted khiến tiêu tốn tài nguyên dù không có shell injection.

Nếu không cần network, chặn egress cho worker. Nếu không cần ghi ngoài output directory, giới hạn filesystem access. Nếu không cần tạo process khác, dùng sandbox hoặc policy để ngăn.

### 8.4. Không dùng privilege escalation

Không gọi sudo, runas hoặc cơ chế elevation dựa trên dữ liệu request. Nếu một tác vụ cần quyền đặc biệt, tách thành service hẹp có API và authorization rõ, không cho caller truyền command tùy ý tới service đó.

## 9. Hệ điều hành và command interpreter khác nhau

### 9.1. POSIX shell

sh, bash và các shell tương tự có quy tắc quote, expansion, command substitution, globbing, pipeline và redirection riêng. Không dùng shell escape thủ công như một biện pháp tổng quát. Một cách quote đúng trong một shell hoặc context có thể sai trong shell khác.

Ưu tiên gọi executable trực tiếp qua exec-style API. Nếu buộc phải chạy script, script phải cố định, được review và không ghép input vào command text. Truyền dữ liệu qua argument hoặc stdin theo schema rõ và xử lý ở script như dữ liệu.

### 9.2. Windows command interpreter

cmd.exe và PowerShell có parser khác nhau. Dấu quote, caret, percent expansion, variable expansion, pipeline và escape không giống POSIX shell. Việc quote đúng một lần ở application layer chưa chắc tạo đúng argument khi đi qua nhiều lớp như cmd.exe, PowerShell, batch file và executable.

Tránh tạo chuỗi động cho cmd.exe /c, powershell -Command hoặc Invoke-Expression. Nếu cần PowerShell, ưu tiên script cố định đã được kiểm soát, truyền dữ liệu qua parameter hoặc input có cấu trúc theo contract, giới hạn execution policy và quyền. Không cho người dùng cung cấp script text.

### 9.3. Batch file và script wrapper

Một số API trên Windows xử lý file .bat hoặc .cmd qua command interpreter. Đừng giả định shell:false có nghĩa mọi loại file được gọi đều tránh shell. Kiểm tra behavior của runtime và loại executable.

Nếu có thể, gọi executable native trực tiếp. Nếu phải dùng wrapper script, nội dung script cố định, đường dẫn đã xác minh và tham số được truyền theo cách được tài liệu hóa. Không tạo script tạm từ input người dùng rồi thực thi.

### 9.4. Không tự quote command line

Trên Windows, process creation có thể nhận một command-line string mà runtime và chương trình đích diễn giải theo quy tắc riêng. ArgumentList giúp runtime tạo command line phù hợp hơn và giảm lỗi quote thủ công, nhưng chương trình đích vẫn có thể có parser riêng.

Trên POSIX, execve-style APIs truyền executable và argv riêng, không cần shell nếu gọi trực tiếp. Hãy dùng abstraction phù hợp với hệ điều hành và kiểm thử chính executable thật.

## 10. Không để dữ liệu quyết định command language

Một số chương trình nhận nội dung đầu vào không chỉ là filename mà còn là expression, template, filter, query hoặc script. Truyền dữ liệu qua argument array không ngăn chương trình đích diễn giải nó như ngôn ngữ riêng.

Ví dụ rủi ro:

- Công cụ tìm kiếm nhận regex do người dùng cung cấp.
- Bộ chuyển đổi tài liệu nhận template expression.
- Công cụ ảnh nhận filter string.
- SQL client hoặc database CLI nhận query text.
- Shell script nhận một argument rồi đưa tiếp vào eval.
- Công cụ archive nhận danh sách file pattern hoặc extraction path.

Biện pháp:

- Dùng API có kiểu thay cho expression string.
- Nếu phải nhận expression, dùng grammar giới hạn và parser chuyên biệt.
- Không dùng eval hoặc cơ chế tương đương.
- Allowlist operation và option.
- Giới hạn độ dài, độ sâu và độ phức tạp.
- Kiểm tra đường dẫn và quyền trên từng tài nguyên.
- Không chuyển argument chưa kiểm tra sang một shell hoặc interpreter khác.

Đừng dừng đánh giá tại process API. Theo dõi dữ liệu tới parser cuối cùng.

## 11. Xử lý stdout, stderr và exit code

### 11.1. Output của tiến trình cũng là dữ liệu không tin cậy

Chương trình con có thể in dữ liệu lấy từ input, tên file, lỗi parser hoặc nội dung từ dịch vụ ngoài. Không hiển thị stdout/stderr trực tiếp trong HTML, terminal log hoặc dashboard mà không encode theo context.

Nếu output được đưa vào HTML, dùng text rendering hoặc output encoding. Nếu đưa vào log, loại bỏ hoặc encode control character và giới hạn độ dài để tránh log forging. Nếu đưa vào JSON, dùng JSON serializer.

### 11.2. Không trả lỗi thô cho client

stderr có thể chứa:

- Đường dẫn nội bộ.
- Username hoặc hostname.
- Command line và argument.
- Thông tin phiên bản.
- Nội dung file hoặc dữ liệu nhạy cảm.
- Stack trace hoặc chi tiết cấu hình.

Trả lỗi nghiệp vụ ngắn, có request ID. Giữ diagnostic cần thiết trong log có kiểm soát quyền và redaction. Không trả command string hoặc raw stderr qua API.

### 11.3. Kiểm tra exit code và output contract

Không chỉ kiểm tra process có chạy xong hay không. Xác nhận:

- Exit code có nằm trong trạng thái thành công được tài liệu hóa không.
- Output file có tồn tại trong thư mục đích không.
- File output có đúng định dạng và giới hạn không.
- Kích thước output có hợp lý không.
- Nội dung có thể được parse lại bằng thư viện phù hợp không.
- Không có file ngoài dự kiến được tạo.
- Job có hoàn thành trong deadline không.

Không coi output là đáng tin chỉ vì executable trả exit code 0. Kiểm tra nội dung output theo contract và quét hoặc xử lý tiếp nếu cần.

## 12. Logging và audit cho process invocation

Log có cấu trúc nên ghi metadata đủ để điều tra:

- Request ID hoặc job ID.
- Tên tác vụ nghiệp vụ, không nhất thiết ghi raw command.
- Executable ID đã cấu hình.
- Phiên bản tool.
- Caller/service identity và tenant.
- Loại output được yêu cầu.
- Thời gian, exit code, timeout hay cancellation.
- Kích thước input/output và kết quả validation.

Không log:

- Raw command string có dữ liệu người dùng.
- Secret, token hoặc environment nhạy cảm.
- Toàn bộ stdout/stderr không giới hạn.
- Nội dung file hoặc payload riêng tư nếu không cần.
- Đường dẫn nhạy cảm có thể tiết lộ topology hoặc user data.

Nếu cần ghi argument để audit, chuyển sang các field nghiệp vụ đã chuẩn hóa, redacted và giới hạn độ dài. Không nối input tùy ý vào một dòng log vì control character có thể tạo log injection.

## 13. Ví dụ tổng hợp: tạo thumbnail từ ảnh upload

Một endpoint nhận ảnh và yêu cầu tạo thumbnail. Thiết kế an toàn:

1. Xác thực user và quyền upload vào resource/tenant.
2. Giới hạn request size và số file.
3. Lưu upload vào quarantine với object key do server tạo.
4. Xác minh file signature, decode bằng image library và giới hạn pixel/frame.
5. Nếu library có API resize phù hợp, ưu tiên API đó.
6. Nếu phải gọi executable, chọn đường dẫn tuyệt đối đã cấu hình; không lấy executable từ request.
7. Tạo input path và output path trong thư mục job riêng do server quản lý.
8. Chọn format từ enum được hỗ trợ.
9. Gọi process API với argument array, shell=false và environment tối thiểu.
10. Áp dụng timeout, output buffer limit, CPU/memory quota và cancellation.
11. Xác nhận exit code, file output, format và kích thước.
12. Re-encode hoặc parse output theo policy trước khi publish.
13. Di chuyển output sang object storage và gắn owner/tenant metadata.
14. Xóa file tạm theo đúng root và ghi audit event không chứa payload.

Không truyền filename gốc, raw URL, option string hoặc command từ client. Không cho process có quyền đọc mọi file hoặc truy cập network nếu chỉ cần chuyển đổi một ảnh.

## 14. Kiểm thử và tiêu chí chấp nhận

### 14.1. Kiểm thử shell và argument boundary

| Trường hợp | Kết quả mong đợi |
|---|---|
| Input có khoảng trắng | Vẫn là một argument hoặc bị từ chối theo schema |
| Input có quote hoặc shell metacharacter | Không thay đổi cấu trúc process invocation |
| Input có newline hoặc control character | Bị từ chối hoặc xử lý theo contract |
| Value bắt đầu bằng dấu gạch ngang | Không bị hiểu là option ngoài ý muốn |
| Executable path từ client | Không được chấp nhận |
| Option/subcommand không nằm allowlist | Bị từ chối |
| Raw extraArgs | Không được hỗ trợ |
| shell bị tắt | Không có command interpreter trung gian ngoài ý muốn |
| Windows batch/script path | Đã xác minh behavior thực tế; không giả định shell:false là đủ |
| POSIX direct execution | argv được truyền tách biệt và không qua shell |

### 14.2. Kiểm thử path và environment

- Đường dẫn chứa thành phần thư mục cha.
- Đường dẫn tuyệt đối, UNC, drive path hoặc separator khác nền tảng.
- Symlink hoặc reparse point trỏ ra ngoài root.
- File không tồn tại, file bị thay giữa validate và open.
- Working directory có file config hoặc executable giả.
- PATH hoặc environment bị thay đổi.
- Output path trùng input hoặc trỏ ra ngoài job directory.
- Process cố đọc file hoặc truy cập network ngoài quyền.

Kết quả phải bảo đảm process chỉ thao tác trên resource đã được xác minh và phạm vi được phép.

### 14.3. Kiểm thử tài nguyên và output

- Process vượt timeout.
- Process tạo child process.
- stdout/stderr rất lớn.
- Output có control character hoặc nội dung nhạy cảm.
- Exit code báo lỗi.
- Exit code thành công nhưng output thiếu hoặc sai định dạng.
- File output vượt kích thước hoặc pixel limit.
- Worker bị hủy hoặc ứng dụng restart giữa job.
- Temp file được dọn đúng root mà không xóa nhầm file khác.

### 14.4. Tiêu chí chấp nhận

Có thể phát hành khi:

- API thư viện được ưu tiên và lý do gọi process đã được xác định.
- Không có input không tin cậy được ghép vào command string.
- Executable và working directory do server kiểm soát.
- Arguments được truyền tách biệt; shell bị tắt khi API hỗ trợ direct execution.
- Option, subcommand, format và các giá trị động có allowlist/schema.
- Path được resolve và giới hạn trong vùng được phép.
- Environment tối thiểu và không chứa secret không cần thiết.
- Process chạy với least privilege, timeout và resource limits.
- Process tree được quản lý khi timeout/cancel.
- stdout/stderr được giới hạn, redacted và encode theo context.
- Exit code và output file được kiểm tra theo contract.
- Có integration test qua runtime và hệ điều hành thực tế.

## 15. Sai lầm thường gặp

- **Ghép input vào command string:** shell có thể diễn giải dữ liệu như cú pháp.
- **Chỉ thêm dấu nháy quanh input:** quote khác nhau giữa shell và có thể bị phá vỡ ở parser tiếp theo.
- **Dùng shell escape thủ công:** dễ sai context và không bảo vệ argument parser của tool.
- **Nghĩ argument array giải quyết mọi vấn đề:** chương trình đích vẫn có thể hiểu input như option hoặc expression.
- **Cho client chọn executable:** có thể biến endpoint thành cơ chế chạy chương trình tùy ý.
- **Cho client gửi raw args:** mở đường option injection và thay đổi hành vi tool.
- **Quên option terminator:** filename bắt đầu bằng dấu gạch ngang có thể bị hiểu là option.
- **Tin dấu -- luôn hoạt động:** không phải mọi chương trình đều hỗ trợ hoặc dùng giống nhau.
- **Dùng PATH không kiểm soát:** có thể chạy executable khác với dự định.
- **Dùng cwd do client chọn:** tool có thể đọc config hoặc ghi file ở vị trí ngoài ý muốn.
- **Nối path từ request:** có thể tạo path traversal hoặc thoát khỏi root.
- **Chỉ kiểm tra path trước khi mở:** symlink hoặc race có thể làm thay đổi đích.
- **Kế thừa toàn bộ environment:** process có thể nhận secret hoặc cấu hình không cần.
- **Chạy bằng quyền administrator/root:** tăng tác động khi tool hoặc input có lỗi.
- **Không quản lý process tree:** child process có thể tiếp tục chạy sau timeout.
- **Buffer output vô hạn:** stdout/stderr có thể gây cạn bộ nhớ.
- **Trả stderr cho client:** có thể lộ đường dẫn, command, secret hoặc cấu hình.
- **Tin exit code 0:** output vẫn cần xác minh theo contract.
- **Bỏ qua parser bên trong tool:** argument có thể là template, regex, filter hoặc script.
- **Chỉ test unit:** cần test qua process runtime, proxy, OS và tool thật.

## 16. Checklist review

Trước khi triển khai chức năng gọi tiến trình hệ điều hành, hãy xác nhận:

- [ ] Đã kiểm tra khả năng dùng thư viện/API thay cho executable.
- [ ] Có lý do nghiệp vụ và owner cho process invocation.
- [ ] Không ghép dữ liệu không tin cậy vào shell command string.
- [ ] Không dùng shell interpreter hoặc eval với command text động.
- [ ] Executable path là hằng số hoặc allowlist do server quản lý.
- [ ] Arguments được truyền thành từng phần tử, không ghép thành chuỗi.
- [ ] Không nhận raw extraArgs, executable, option hoặc subcommand từ client.
- [ ] Giá trị argument được validate theo kiểu, độ dài và allowlist.
- [ ] Đã xử lý option injection, bao gồm giá trị bắt đầu bằng dấu gạch ngang.
- [ ] Đã xác minh tool có hỗ trợ option terminator nếu dùng.
- [ ] Input file được tham chiếu bằng asset ID hoặc path đã xác minh.
- [ ] Path được canonicalize theo nền tảng và giới hạn trong root được phép.
- [ ] Symlink/reparse point và race condition được xem xét.
- [ ] Working directory và temporary directory do server quản lý.
- [ ] Environment tối thiểu; PATH và dependency search không bị client kiểm soát.
- [ ] Secret không nằm trong command line hoặc log.
- [ ] Process chạy với least privilege và quyền filesystem/network tối thiểu.
- [ ] Có timeout, resource limits, cancellation và process-tree management.
- [ ] stdin, stdout và stderr được redirect/giới hạn theo contract.
- [ ] Output được validate, redacted và encode theo context.
- [ ] Exit code, file output và định dạng kết quả được xác minh.
- [ ] Có test trên hệ điều hành và runtime thực tế, gồm Windows/POSIX nếu sản phẩm hỗ trợ cả hai.

Dữ liệu không tin cậy phải luôn được giữ ở dạng dữ liệu khi ứng dụng gọi tiến trình. Ưu tiên API chuyên dụng; nếu phải chạy executable, chọn chương trình cố định, truyền arguments tách biệt, tắt shell, kiểm tra option và path, giới hạn environment cùng quyền tiến trình, rồi xác minh output. Cách này xử lý cả shell injection lẫn argument injection và giảm nguy cơ một tác vụ tiện ích trở thành đường thực thi lệnh hoặc truy cập tài nguyên ngoài phạm vi dự kiến.
