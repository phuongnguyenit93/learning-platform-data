# Không phản hồi stdout, stderr hoặc path nội bộ cho client

Bài học thuộc module **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**, trong chương **Output cho shell và hệ điều hành**. Nội dung hướng dẫn thiết kế ranh giới giữa thông tin chẩn đoán của tiến trình hệ điều hành và phản hồi mà ứng dụng gửi cho client. Các luồng stdout, stderr, exit code và đường dẫn nội bộ rất hữu ích khi vận hành, nhưng có thể tiết lộ cấu trúc triển khai, câu lệnh, tham số, tên tài khoản hệ thống, vị trí source code, file tạm, secret hoặc dữ liệu của người dùng. Ứng dụng cần chuyển lỗi kỹ thuật thành mã lỗi và thông báo công khai ổn định, đồng thời giữ chẩn đoán trong kênh nội bộ có kiểm soát truy cập.

Nguyên tắc cốt lõi: **không đưa nguyên văn output của tiến trình, exception hoặc path nội bộ vào response**. Phân loại thông tin theo người nhận, redaction trước khi log, giới hạn kích thước output và gắn request/correlation ID để đội vận hành điều tra mà không tiết lộ internals cho client.

## 1. stdout, stderr và exit code là gì?

Khi ứng dụng khởi chạy một tiến trình con, hệ điều hành thường cung cấp ba kênh tiêu chuẩn:

- **stdout (standard output):** luồng mà chương trình thường dùng để xuất kết quả.
- **stderr (standard error):** luồng thường dùng để xuất cảnh báo, lỗi hoặc chẩn đoán.
- **Exit code/status:** giá trị tiến trình trả về khi kết thúc; thường quy ước 0 là thành công và giá trị khác 0 là thất bại, nhưng ý nghĩa cụ thể phụ thuộc chương trình.

Các luồng này là dữ liệu do tiến trình tạo ra. Nội dung có thể bao gồm thông tin người dùng, câu lệnh đã thực thi, query, đường dẫn file, tên host, biến môi trường, stack trace, phiên bản thư viện, thông tin xác thực hoặc dữ liệu debug.

Không có bảo đảm rằng stderr chỉ chứa lỗi an toàn để hiển thị. Nhiều công cụ ghi thông tin bình thường, cảnh báo hoặc toàn bộ tham số vào stderr. Tương tự, stdout không mặc nhiên là dữ liệu công khai: một công cụ export có thể in record, token hoặc nội dung file ra stdout.

Exit code cũng không phải thông báo phù hợp cho người dùng. Không nên trả nguyên exit code, signal, command line hoặc trạng thái nội bộ nếu client không cần những chi tiết đó để hoàn thành tác vụ.

## 2. Vì sao phản hồi raw output nguy hiểm?

Raw output thường được viết để hỗ trợ developer hoặc operator. Nó giả định người đọc có quyền xem cấu trúc nội bộ của hệ thống. Khi trả output đó qua API hoặc giao diện, ứng dụng mở rộng quyền truy cập tới mọi client có thể gọi endpoint.

Ví dụ lỗi:

~~~js
try {
  const result = await runReportGenerator();
  return response.json({ output: result.stdout });
} catch (error) {
  return response.status(500).json({
    error: error.message,
    stderr: error.stderr,
    path: error.path
  });
}
~~~

Response này có thể làm lộ:

- Đường dẫn như /srv/app/releases/2026-12-12/bin/report-tool.
- Tên user chạy service, thư mục home, mount point hoặc tên container.
- Command line và tham số, bao gồm giá trị nhạy cảm.
- SQL, tên bảng, schema, host database hoặc thông tin kết nối.
- Stack trace, package path, phiên bản runtime và cấu trúc source code.
- Nội dung file, record hoặc dữ liệu do tiến trình đọc được.
- Tên file tạm, thư mục upload hoặc vị trí lưu backup.
- Thông tin của tenant hoặc request khác nếu tiến trình xử lý nhiều tác vụ.

Thông tin này có thể giúp attacker lập bản đồ hệ thống, chọn payload phù hợp với phiên bản thư viện, suy đoán tài khoản hệ điều hành, tìm file nhạy cảm hoặc liên kết lỗi hiện tại với endpoint nội bộ khác. Một path đơn lẻ có thể không phải secret, nhưng nhiều thông báo lỗi kết hợp lại có thể tiết lộ kiến trúc triển khai.

## 3. Phân biệt thông tin công khai và thông tin vận hành

Không phải mọi lỗi đều cần bị che thành một thông báo chung chung. Client cần biết tác vụ có thành công không và có thể làm gì tiếp theo. Operator cần đủ chi tiết để tìm nguyên nhân. Hai mục tiêu này nên dùng hai representation khác nhau.

| Thông tin | Client/API | Log vận hành có kiểm soát |
|---|---|---|
| Mã lỗi ổn định | Có | Có |
| Thông báo ngắn, không nhạy cảm | Có | Có |
| Request/correlation ID | Có thể trả về | Có |
| Exit code hoặc signal | Thường không | Có nếu cần |
| stdout/stderr raw | Không | Chỉ khi cần, có giới hạn và redaction |
| Command line đầy đủ | Không | Hạn chế; loại bỏ secret và tham số nhạy cảm |
| Absolute filesystem path | Không | Chỉ khi cần điều tra, quyền truy cập phù hợp |
| Stack trace | Không | Có thể lưu trong hệ thống lỗi riêng, access-controlled |
| Environment variables | Không | Không dump toàn bộ; chỉ log metadata cần thiết |
| File content hoặc token | Không | Không log raw; dùng hash/metadata khi phù hợp |

Thiết kế response công khai nên dựa trên contract của API. Ví dụ:

~~~json
{
  "error": {
    "code": "DOCUMENT_PROCESSING_FAILED",
    "message": "Không thể xử lý tài liệu. Vui lòng thử lại hoặc liên hệ hỗ trợ.",
    "requestId": "req_01J..."
  }
}
~~~

Client có mã lỗi để hiển thị nội dung phù hợp hoặc quyết định retry. Operator dùng request ID để tìm log nội bộ tương ứng. Response không cần tiết lộ parser, binary, thư mục hoặc stack trace đã gây lỗi.

## 4. Dùng error code ổn định thay cho exception message

Exception message thường được viết cho developer và có thể chứa path, input, SQL, command hoặc chi tiết runtime. Không trả error.message, exception.ToString(), str(exc) hoặc stack trace trực tiếp cho client.

Tạo lớp chuyển lỗi nội bộ thành lỗi nghiệp vụ/công khai:

| Lỗi nội bộ | Mã lỗi công khai | Thông báo phù hợp |
|---|---|---|
| Executable không tồn tại hoặc không khởi chạy được | PROCESS_UNAVAILABLE | Dịch vụ xử lý hiện không khả dụng. |
| Tiến trình trả exit code thất bại | PROCESS_FAILED | Không thể hoàn tất yêu cầu. |
| Tiến trình vượt thời gian | PROCESS_TIMEOUT | Tác vụ mất quá nhiều thời gian. |
| File đầu vào không hợp lệ | INVALID_INPUT_FILE | File không đúng định dạng được hỗ trợ. |
| Output vượt giới hạn | OUTPUT_LIMIT_EXCEEDED | Kết quả vượt giới hạn xử lý. |
| Lỗi hệ thống không dự kiến | INTERNAL_ERROR | Đã xảy ra lỗi. Vui lòng thử lại sau. |

Không nên tạo mã lỗi khác nhau cho mọi exception class nếu điều đó tiết lộ quá nhiều chi tiết hoặc khiến API không ổn định. Mã lỗi nên phản ánh hành động mà client có thể thực hiện, chẳng hạn sửa input, thử lại sau hoặc liên hệ hỗ trợ.

Không dùng thông báo chung để che lỗi validation mà client có thể sửa được. Ví dụ, nếu định dạng file không được hỗ trợ, hãy trả lỗi công khai cụ thể ở mức nghiệp vụ. Điều cần tránh là đưa nguyên thông tin kỹ thuật như parser path hoặc stack trace vào response.

## 5. Bắt lỗi tại boundary của tiến trình con

Nơi khởi chạy process là nơi phù hợp để thu thập exit status, stdout, stderr, thời gian chạy và thông tin định danh tác vụ. Tại đây, chuyển lỗi kỹ thuật thành một kết quả nội bộ có cấu trúc; tầng API chỉ nhận mã lỗi công khai và request ID.

Ví dụ Node.js dùng spawn với argument array:

~~~js
import { spawn } from "node:child_process";

function runWorker(inputPath) {
  return new Promise((resolve, reject) => {
    const child = spawn(
      "/usr/local/bin/document-worker",
      ["--input", inputPath],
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

    let stdout = "";
    let stderr = "";

    child.stdout.setEncoding("utf8");
    child.stderr.setEncoding("utf8");

    child.stdout.on("data", chunk => {
      stdout = appendBounded(stdout, chunk, 8192);
    });

    child.stderr.on("data", chunk => {
      stderr = appendBounded(stderr, chunk, 8192);
    });

    child.on("error", error => {
      reject({
        kind: "SPAWN_ERROR",
        cause: error,
        stdout,
        stderr
      });
    });

    child.on("close", (code, signal) => {
      if (code === 0) {
        resolve({ stdout, stderr });
      } else {
        reject({
          kind: "PROCESS_FAILED",
          code,
          signal,
          stdout,
          stderr
        });
      }
    });
  });
}
~~~

Ví dụ chỉ minh họa cách giữ kết quả nội bộ; appendBounded phải được triển khai để giới hạn byte thực tế, không chỉ số ký tự. Trong ứng dụng thật, cần thêm timeout có khả năng dừng process, xử lý backpressure, giới hạn tổng output và quản lý child process khi request bị hủy.

Tầng API không nên serialize object lỗi nội bộ này. Nó chỉ nhận một mã lỗi đã ánh xạ và trả response ổn định. Đồng thời, cần đảm bảo inputPath đã được xác thực và không lấy raw path tùy ý từ client.

## 6. Không dùng shell command string để xử lý output

Một số API nhận một command string rồi gọi shell. Cách này có thể khiến dữ liệu không tin cậy được diễn giải thành cú pháp shell, đồng thời khiến output chứa command line và tham số nhạy cảm.

Ưu tiên API khởi chạy executable trực tiếp với argument array và shell=false (hoặc cơ chế tương đương trong runtime). Không nối input vào chuỗi command để rồi cố sanitize sau đó.

Ví dụ Python:

~~~python
import subprocess

result = subprocess.run(
    ["/usr/bin/file-inspector", "--brief", validated_path],
    shell=False,
    capture_output=True,
    text=True,
    timeout=10,
    check=False,
)
~~~

capture_output=True thu cả stdout và stderr để ứng dụng xử lý nội bộ. text=True chuyển output thành text theo encoding runtime chọn; nếu encoding không chắc chắn, cần cấu hình rõ hoặc xử lý bytes. timeout giới hạn thời gian chờ ở cấp API, nhưng cần kiểm tra cách runtime xử lý process con/cháu trong môi trường triển khai.

Ngay cả khi không dùng shell, output của executable vẫn không đáng tin. Một chương trình có thể in dữ liệu đầu vào đã phản chiếu, nội dung file, đường dẫn hoặc ký tự điều khiển. Không trả stdout/stderr trực tiếp chỉ vì command đã được gọi an toàn.

## 7. Giới hạn stdout và stderr trước khi lưu hoặc xử lý

Một process lỗi có thể tạo output rất lớn, liên tục hoặc không kết thúc. Nếu ứng dụng gom toàn bộ output vào bộ nhớ, nó có thể bị cạn RAM hoặc tạo log quá lớn. Giới hạn cần được áp dụng ngay khi đọc stream.

Các giới hạn nên có:

- Số byte tối đa cho stdout.
- Số byte tối đa cho stderr.
- Tổng byte tối đa của hai stream.
- Thời gian tối đa của process.
- Số process đồng thời và queue depth.
- Kích thước file output được tạo.
- Số dòng hoặc số record được phép xử lý.
- Giới hạn CPU và memory của worker.

Khi vượt ngưỡng, dừng đọc hoặc hủy process theo policy; ghi nhận OUTPUT_LIMIT_EXCEEDED và request ID. Không tiếp tục thu thập output vô hạn chỉ để tạo một log đầy đủ. Nếu cần giữ một phần output để điều tra, lưu prefix/suffix có giới hạn và ghi rõ đã truncate.

Cẩn thận với stdout và stderr riêng biệt: tổng của mỗi stream có thể nằm dưới ngưỡng nhưng cộng lại vượt quota. Cũng cần xử lý backpressure để tiến trình không bị treo do pipe đầy hoặc ứng dụng không đọc stream.

## 8. Không phản hồi absolute path, relative path hoặc path nội bộ

Đường dẫn file có thể tiết lộ cấu trúc triển khai:

- Root thư mục ứng dụng và release directory.
- Tên user hệ điều hành hoặc home directory.
- Tên container, mount point và volume.
- Vị trí file cấu hình, secret, log, backup hoặc temporary file.
- Tên thư mục tenant, customer hoặc project.
- Phiên bản build, package manager và framework.
- Path nội bộ của worker hoặc dịch vụ khác.

Ví dụ response không nên trả:

~~~json
{
  "error": "Cannot open /srv/app/releases/2026-12-12/current/private/uploads/customer-42/report.pdf"
}
~~~

Thay bằng mã lỗi ổn định và request ID:

~~~json
{
  "error": {
    "code": "FILE_PROCESSING_FAILED",
    "message": "Không thể xử lý file đã tải lên.",
    "requestId": "req_01J..."
  }
}
~~~

Nếu người dùng cần biết file nào gặp lỗi, trả tên hiển thị đã làm sạch hoặc file ID do server tạo, không trả absolute path. Tên file gốc cũng là dữ liệu không tin cậy; nó có thể chứa path separator, control character, Unicode gây nhầm lẫn hoặc thông tin cá nhân.

Không trả cả relative path nội bộ như ../../var/tmp/job-123/input.bin. Relative path vẫn có thể tiết lộ layout hoặc gợi ý traversal. Nếu API cần tham chiếu file, dùng opaque identifier và kiểm tra quyền sở hữu ở server.

## 9. Path nội bộ trong exception và log

Exception của filesystem thường chứa path. Ví dụ lỗi ENOENT, EACCES, FileNotFoundException hoặc IOException có thể chứa tên file và thư mục. Không trả nguyên exception message cho client.

Trong log nội bộ, path cũng cần được xử lý theo mục đích:

- Ghi storage key hoặc file ID thay vì absolute path nếu đủ để điều tra.
- Nếu cần path, chỉ ghi trong log có access control và retention phù hợp.
- Redact user home, tenant name hoặc phần path chứa dữ liệu cá nhân.
- Không log nội dung file hoặc secret trong exception context.
- Không gửi path vào analytics, metric label hoặc tracing attribute có thể truy cập rộng.
- Dùng mã lỗi và request ID để liên kết với event khác.

Không dùng một cơ chế redact path bằng regex đơn giản nếu có nhiều hệ điều hành, symlink, separator và Unicode. Tốt hơn là giữ metadata có cấu trúc (storage ID, tenant ID đã giảm nhạy cảm, operation type) ngay từ đầu thay vì chỉ lưu raw path rồi cố xóa sau.

## 10. Phân biệt path do client cung cấp và path do server tạo

Tên file hoặc path từ client không được xem là path thật trên filesystem. Multipart filename, query parameter, JSON field hoặc message có thể chứa dấu phân cách, ký tự điều khiển, path traversal hoặc tên tương tự file hệ thống.

Thiết kế an toàn:

1. Nhận filename như metadata, không dùng trực tiếp làm filesystem path.
2. Tách basename bằng thư viện phù hợp với cả separator theo nền tảng cần hỗ trợ.
3. Kiểm tra độ dài, control characters và Unicode policy.
4. Sinh storage key ngẫu nhiên do server quản lý.
5. Lưu original filename đã làm sạch riêng để hiển thị nếu nghiệp vụ cần.
6. Resolve path từ storage root cố định và kiểm tra containment trước khi mở file.
7. Không trả path thực tế trong lỗi hoặc API response.

Ví dụ minh họa với Python:

~~~python
from pathlib import Path
import secrets

STORAGE_ROOT = Path("/srv/app/private-files").resolve()

def allocate_storage_path():
    key = secrets.token_hex(24)
    candidate = (STORAGE_ROOT / key).resolve()

    if candidate.parent != STORAGE_ROOT:
        raise RuntimeError("STORAGE_PATH_POLICY_VIOLATION")

    return key, candidate
~~~

Ví dụ này sinh tên file do server kiểm soát trong thư mục gốc cố định. Ứng dụng thực tế cần xem xét symlink, quyền thư mục, race condition và thao tác tạo file an toàn (ví dụ tạo độc quyền, không theo symlink). Kiểm tra string prefix của path là không đủ để chứng minh containment.

## 11. Không để stdout/stderr đi vào response qua đường gián tiếp

Rò rỉ không chỉ xảy ra khi code viết rõ response.send(stderr). Có thể xảy ra qua:

- Middleware tự serialize exception.
- Debug mode hoặc development error page bật trong production.
- Reverse proxy trả upstream error body nguyên văn.
- API gateway chuyển tiếp body từ worker/service.
- GraphQL resolver đặt error.message hoặc extensions.exception vào response.
- Job status endpoint trả log tail hoặc process output.
- Download endpoint trả file log hoặc diagnostic bundle cho người dùng.
- WebSocket/SSE gửi event chứa exception object.
- Frontend hiển thị toast trực tiếp từ error.message.
- Monitoring link hoặc support page cho phép client đọc log quá rộng.

Rà soát toàn bộ đường lỗi và trạng thái tác vụ, không chỉ handler khởi chạy process. Đặt một error boundary thống nhất ở API layer; tắt stack trace/debug page công khai trong production; kiểm soát nội dung do gateway và middleware trả về.

Với tác vụ chạy nền, client chỉ nên nhận trạng thái nghiệp vụ như queued, running, completed, failed cùng mã lỗi công khai. Nếu có trang hỗ trợ, quyền xem log chi tiết phải được xác thực và phân quyền riêng.

## 12. Phân loại output và thiết kế DTO

Không dùng cùng một object cho log, API response và UI. Tạo DTO riêng cho từng mục đích.

Ví dụ kết quả nội bộ:

~~~ts
type InternalProcessResult = {
  exitCode: number | null;
  signal: string | null;
  stdoutPreview: string;
  stderrPreview: string;
  durationMs: number;
  executableId: string;
  requestId: string;
};
~~~

DTO công khai:

~~~ts
type PublicTaskResult = {
  status: "completed" | "failed";
  errorCode?: "PROCESS_FAILED" | "PROCESS_TIMEOUT";
  message?: string;
  requestId: string;
};
~~~

Không serialize trực tiếp InternalProcessResult thành response. Dùng mapper rõ ràng:

~~~ts
function toPublicResult(internal, publicRequestId) {
  if (internal.exitCode === 0) {
    return {
      status: "completed",
      requestId: publicRequestId
    };
  }

  return {
    status: "failed",
    errorCode: "PROCESS_FAILED",
    message: "Không thể hoàn tất yêu cầu.",
    requestId: publicRequestId
  };
}
~~~

Trong thực tế, mapper cần xử lý riêng timeout, spawn error, cancellation, validation failure và lỗi hệ thống. Không đưa internal vào response qua spread operator như {...internal, status: "failed"}, vì có thể vô tình thêm field nhạy cảm khi object nội bộ thay đổi.

## 13. Logging an toàn: hữu ích nhưng không lưu tràn lan

Log nội bộ là nơi phù hợp để lưu thông tin chẩn đoán, nhưng không có nghĩa mọi thứ từ process đều phải ghi nguyên văn.

Một event log hữu ích có thể chứa:

- Timestamp và request/correlation ID.
- User/tenant reference đã giảm nhạy cảm.
- Executable ID hoặc worker type, không nhất thiết command line đầy đủ.
- Operation type và file ID/storage key.
- Exit code, signal, duration và timeout state.
- Output size, trạng thái truncated và error category.
- Phiên bản worker/parser và policy version.
- Kết quả validation hoặc scan dưới dạng mã.

Trước khi log stdout/stderr:

1. Xác định stream có thể chứa input, PII, token hoặc secret không.
2. Loại bỏ hoặc redact các trường nhạy cảm theo schema, không chỉ theo pattern.
3. Giới hạn byte và số dòng.
4. Escape control characters và newline để ngăn log injection.
5. Không ghi binary hoặc dữ liệu file raw.
6. Áp dụng retention, encryption at rest và access control.
7. Không đưa log nhạy cảm vào dashboard hoặc support tool có quyền truy cập rộng.

Nếu cần giữ output đầy đủ để điều tra, lưu vào diagnostic artifact riêng, mã hóa, giới hạn thời gian tồn tại và yêu cầu quyền hỗ trợ/incident response. Ghi reference ID của artifact vào log; không public URL truy cập tự do.

## 14. Redaction và encoding log khác nhau thế nào?

Hai bước này giải quyết hai vấn đề khác nhau:

- **Redaction:** loại bỏ hoặc thay thế dữ liệu nhạy cảm, ví dụ token, password, connection string hoặc PII.
- **Log encoding/escaping:** biểu diễn ký tự đặc biệt an toàn để dữ liệu không thể giả mạo thêm dòng log, field hoặc cấu trúc event.

Ví dụ, nếu process in ra tên file có newline, một log text không escape có thể tạo dòng giả trông như event mới. Nếu process in ra token, escape newline không làm token biến mất. Cần cả redaction và encoding theo format log.

Ưu tiên structured logging với field có kiểu và serializer chuẩn. Không nối chuỗi raw từ stderr vào log message. Nếu logger hỗ trợ JSON, đưa dữ liệu vào field riêng và giới hạn kích thước. Tuy vậy, JSON serialization không tự redaction; ứng dụng vẫn phải loại bỏ dữ liệu nhạy cảm trước khi ghi.

## 15. Không tiết lộ thông tin qua status code và timing ngoài ý muốn

Status code cần phản ánh loại lỗi ở mức API, nhưng không nên tạo ra khác biệt không cần thiết giúp attacker dò trạng thái nội bộ. Ví dụ, trả lỗi khác nhau cho file path tồn tại nhưng bị cấm và file path không tồn tại có thể tạo oracle dò filesystem nếu client có thể thử path tùy ý.

Dùng mã lỗi công khai theo nghiệp vụ và kiểm tra quyền trước khi tiết lộ trạng thái tài nguyên. Không trả chi tiết permission denied, mount unavailable hoặc binary missing. Nếu endpoint được phép trả 404 cho tài nguyên không tồn tại, cân nhắc dùng cùng phản hồi cho tài nguyên mà user không có quyền xem theo chính sách chống enumeration.

Timing cũng có thể làm lộ thông tin nếu các nhánh lỗi có độ trễ khác biệt đáng kể. Không phải mọi endpoint cần constant-time behavior, nhưng với token, secret hoặc resource enumeration, cần đánh giá khả năng quan sát timing và thiết kế phản hồi phù hợp.

## 16. Xử lý timeout, cancellation và process crash

Process có thể timeout, bị kill, nhận signal, mất pipe hoặc crash. Những trạng thái này nên được chuyển thành mã lỗi nội bộ và công khai riêng nếu client cần hành động khác nhau.

Ví dụ mapping:

| Sự kiện | Internal category | Public response |
|---|---|---|
| Executable không khởi chạy | SPAWN_FAILED | PROCESS_UNAVAILABLE |
| Exit code khác 0 | NON_ZERO_EXIT | PROCESS_FAILED |
| Vượt deadline | TIMED_OUT | PROCESS_TIMEOUT |
| Request bị hủy | CANCELLED | Trạng thái cancelled nếu API hỗ trợ |
| Output vượt quota | OUTPUT_LIMIT | PROCESS_OUTPUT_LIMIT |
| Worker bị crash | WORKER_CRASHED | PROCESS_FAILED hoặc mã ổn định tương đương |

Không đưa signal name, process ID, path binary hoặc stderr vào response. Log các chi tiết cần thiết với request ID và thời gian. Đảm bảo process bị hủy thật sự và không để child process tiếp tục chạy nền sau khi request kết thúc.

## 17. Thiết kế diagnostic endpoint có kiểm soát

Một số hệ thống cần endpoint cho admin/support tải log hoặc xem tiến độ. Endpoint này có thể cung cấp thông tin sâu hơn nhưng phải có threat model riêng.

Các điều kiện:

- Chỉ role support/admin phù hợp mới truy cập được.
- Authorization được kiểm tra ở server cho từng job và tenant.
- Không cho user tự chọn filesystem path hoặc command.
- Trả diagnostic artifact theo ID ngẫu nhiên, thời hạn ngắn và quyền truy cập có kiểm soát.
- Redact secret và PII trước khi tạo artifact.
- Giới hạn dung lượng, số lần tải và retention.
- Audit ai đã xem hoặc tải diagnostic data.
- Không dùng URL công khai lâu dài hoặc token dễ đoán.

Không dùng một query parameter như debug=true để bật verbose output. Debug access phải được kiểm soát bởi authentication, authorization, môi trường và audit.

## 18. Ví dụ end-to-end: xử lý file mà không lộ path

Luồng minh họa:

~~~text
Client upload
    |
    v
API xác thực + validate file metadata
    |
    v
Server tạo storage key và path nội bộ
    |
    v
Worker xử lý file (stdout/stderr được capture có giới hạn)
    |
    +---- success ----> Lưu kết quả và trạng thái completed
    |
    +---- failure ----> Log chẩn đoán đã redaction
                           |
                           v
                    Mã lỗi công khai + request ID
                           |
                           v
                        Client
~~~

Ví dụ handler:

~~~js
async function processDocumentEndpoint(request, response) {
  const requestId = createRequestId();

  try {
    const input = await validateAndStoreUpload(request.file);
    const result = await runDocumentWorker(input.storageKey);

    if (result.exitCode !== 0) {
      logProcessFailure({
        requestId,
        storageKey: input.storageKey,
        exitCode: result.exitCode,
        stderr: redactAndLimit(result.stderr, 4096)
      });

      return response.status(422).json({
        error: {
          code: "DOCUMENT_PROCESSING_FAILED",
          message: "Không thể xử lý tài liệu.",
          requestId
        }
      });
    }

    return response.json({
      status: "completed",
      documentId: input.documentId,
      requestId
    });
  } catch (error) {
    logInternalFailure({
      requestId,
      category: classifyInternalError(error),
      diagnosticId: storeRestrictedDiagnostic(error)
    });

    return response.status(500).json({
      error: {
        code: "INTERNAL_ERROR",
        message: "Đã xảy ra lỗi. Vui lòng thử lại sau.",
        requestId
      }
    });
  }
}
~~~

Ví dụ cần được điều chỉnh theo framework và quy trình thật. storeRestrictedDiagnostic phải loại bỏ secret, giới hạn kích thước và lưu trong kho có quyền truy cập; không nên lưu nguyên exception nếu nó chứa payload nhạy cảm. Nếu lỗi là validation của client, trả status và mã lỗi phù hợp thay vì luôn trả 500.

## 19. Kiểm thử rò rỉ stdout, stderr và path

Test cần kiểm tra response cuối cùng, không chỉ kiểm tra hàm logger hoặc mapper.

### Test output process

- Process thành công nhưng stdout chứa path, token giả lập hoặc dữ liệu nhạy cảm.
- Process thất bại và stderr chứa stack trace, command line hoặc environment path.
- Output có newline, tab, ANSI escape, control character hoặc chuỗi rất dài.
- Process không kết thúc, spam output hoặc ghi đồng thời vào hai stream.
- Process trả exit code, signal hoặc spawn error khác nhau.
- Process output chứa dữ liệu do người dùng nhập lại.

Kết quả mong đợi: response chỉ chứa mã lỗi công khai, thông báo an toàn và request ID; output không xuất hiện nguyên văn trong response.

### Test path và exception

- File không tồn tại, permission denied và path ngoài storage root.
- Filename có ../, backslash, Unicode khó nhìn, newline hoặc tên rất dài.
- Exception chứa absolute path, home directory, container mount hoặc source path.
- Symlink hoặc race condition làm path resolve ra ngoài root.
- API download trả file ID, không trả storage path.

### Test các đường gián tiếp

- Debug page, middleware và global exception handler.
- Reverse proxy/API gateway upstream error.
- GraphQL errors và WebSocket/SSE events.
- Job status endpoint, support page và diagnostic download.
- Frontend toast/error component.
- Logs, traces, metrics và alert payload.

Dùng marker giả như INTERNAL_PATH_MARKER, STDERR_SECRET_MARKER và STACK_TRACE_MARKER trong test fixture, sau đó assert chúng không xuất hiện trong response công khai. Không dùng secret thật trong test.

## 20. Checklist triển khai

- [ ] Không serialize stdout, stderr, exception message hoặc stack trace trực tiếp vào response.
- [ ] Có mã lỗi công khai ổn định và thông báo theo nghiệp vụ.
- [ ] Response có request/correlation ID để hỗ trợ tra cứu nội bộ.
- [ ] Internal process result và public response dùng DTO riêng.
- [ ] Không trả command line, process ID, signal hoặc environment detail nếu client không cần.
- [ ] Không trả absolute/relative path, source path, temp path hoặc storage root.
- [ ] Client tham chiếu file bằng opaque ID; server kiểm tra quyền sở hữu khi truy cập.
- [ ] stdout/stderr được capture có giới hạn byte, thời gian và concurrency.
- [ ] Process được timeout/cancel thực sự; xử lý child process và backpressure.
- [ ] Process được gọi bằng executable/argument API phù hợp; không ghép raw input thành shell command.
- [ ] Log nội bộ redaction secret/PII và escape control character để chống log injection.
- [ ] Diagnostic artifact có mã định danh, encryption, retention và access control.
- [ ] Debug mode và stack trace công khai bị tắt trong production.
- [ ] Middleware, gateway, GraphQL, WebSocket và job status không chuyển tiếp raw error.
- [ ] Test response với marker giả cho path, stderr, stdout và stack trace.
- [ ] Có monitoring cho timeout, output quota, process failure và lỗi policy.

## 21. Kết luận

stdout, stderr, exception và filesystem path là dữ liệu chẩn đoán nội bộ, không phải nội dung response mặc định. Hãy chuyển lỗi kỹ thuật thành mã lỗi công khai ổn định, trả thông báo ngắn và request ID, còn chi tiết process được lưu trong kênh log/diagnostic có kiểm soát. Giới hạn output, redaction secret/PII, escape log data và không để middleware hoặc gateway chuyển tiếp raw error. Dùng opaque file ID thay cho path, phân quyền diagnostic endpoint và kiểm thử mọi đường phản hồi trực tiếp lẫn gián tiếp.
