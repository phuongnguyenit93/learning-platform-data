# Command injection surface: bề mặt tấn công của lệnh hệ điều hành

**Command injection surface** là tập hợp những điểm trong ứng dụng mà dữ liệu đầu vào có thể ảnh hưởng đến việc tạo, lựa chọn hoặc thực thi lệnh hệ điều hành. Rủi ro xuất hiện khi ứng dụng ghép dữ liệu không tin cậy vào chuỗi lệnh, truyền dữ liệu qua shell hoặc xây dựng tham số cho chương trình bên ngoài mà không kiểm soát đúng ngữ nghĩa.

Ứng dụng thường gọi chương trình hệ điều hành để xử lý tệp, nén dữ liệu, chuyển đổi ảnh, tạo báo cáo, chạy tác vụ nền, quản lý chứng thư, kiểm tra trạng thái hoặc tích hợp công cụ vận hành. Những chức năng này có thể nằm trong web server, API, worker, dịch vụ nội bộ, công cụ quản trị hoặc pipeline CI/CD. Nếu dữ liệu từ người dùng, đối tác, tệp tải lên, cấu hình hoặc hệ thống khác đi đến lệnh mà không được kiểm soát, kẻ tấn công có thể làm thay đổi hành vi chương trình hoặc khiến tiến trình thực hiện thao tác ngoài dự kiến.

Quản lý bề mặt tấn công cần xác định cả **nguồn dữ liệu** lẫn **điểm gọi lệnh**. Chỉ tìm chuỗi gọi shell trong mã nguồn là chưa đủ nếu không biết dữ liệu nào có thể đi đến đó; chỉ kiểm tra form hoặc API input cũng chưa đủ nếu không lần theo các bước xử lý phía sau. Mục tiêu là lập bản đồ dataflow từ nguồn không tin cậy đến command sink, xác định ranh giới tin cậy, quyền thực thi và tài sản có thể bị tác động.

## Command injection là gì?

Command injection xảy ra khi dữ liệu được đưa vào ngữ cảnh lệnh theo cách khiến hệ thống diễn giải dữ liệu đó như một phần của cú pháp hoặc chỉ thị thực thi. Ứng dụng có thể dự định chạy một chương trình với một tham số, nhưng việc nối chuỗi hoặc chuyển qua shell làm cho dữ liệu có thể thay đổi cách phân tích lệnh.

Ví dụ về một chức năng hợp lệ là tạo bản xem trước của tệp hình ảnh bằng một công cụ chuyển đổi. Ứng dụng cần truyền đường dẫn tệp do hệ thống quản lý cho chương trình chuyển đổi. Nếu đường dẫn hoặc tùy chọn được ghép trực tiếp vào chuỗi lệnh shell, dữ liệu do người dùng kiểm soát có thể tác động đến cách shell phân tích chuỗi đó. Vấn đề cốt lõi là ranh giới giữa dữ liệu và cú pháp lệnh đã bị làm mờ.

Command injection có thể dẫn đến:

- Thực thi chương trình hoặc thao tác ngoài mục đích ban đầu của ứng dụng.
- Đọc, sửa, xóa hoặc mã hóa dữ liệu mà tài khoản tiến trình có quyền truy cập.
- Truy cập secret, token, khóa hoặc cấu hình trong môi trường chạy.
- Gửi request từ máy chủ đến tài nguyên mạng mà ứng dụng được phép truy cập.
- Thay đổi cấu hình, tạo tác vụ nền hoặc làm gián đoạn dịch vụ.
- Mở rộng ảnh hưởng sang các hệ thống khác nếu tiến trình có quyền hoặc thông tin xác thực dùng chung.

Mức độ tác động phụ thuộc vào quyền của tiến trình, môi trường thực thi, khả năng truy cập mạng, cơ chế cô lập và dữ liệu sẵn có. Một lỗi trong tiến trình xử lý ảnh chạy sandbox với quyền tối thiểu có phạm vi tác động khác với lỗi trong worker có quyền quản trị cloud hoặc đọc được secret triển khai.

## Phân biệt command injection và argument injection

Hai khái niệm có liên quan nhưng khác nhau:

- **Command injection:** dữ liệu làm thay đổi cấu trúc hoặc ngữ nghĩa của lệnh được shell hoặc bộ thông dịch lệnh xử lý, có thể khiến lệnh hoặc chuỗi lệnh ngoài dự kiến được thực thi.
- **Argument injection:** dữ liệu vẫn được truyền như một đối số riêng cho chương trình, nhưng chương trình đích diễn giải đối số đó như một tùy chọn hoặc chỉ thị ngoài dự kiến. Trường hợp này có thể xảy ra ngay cả khi ứng dụng không gọi shell.

Ví dụ, ứng dụng gọi một công cụ xử lý tệp bằng API tạo tiến trình an toàn và truyền đường dẫn dưới dạng đối số riêng. Nếu tên tệp bắt đầu bằng ký tự mà chương trình đích hiểu là tùy chọn, chương trình có thể diễn giải nó như một flag thay vì tên tệp. Đây là lý do cần xác thực giá trị theo hợp đồng của chương trình, dùng đường dẫn tuyệt đối hoặc delimiter kết thúc tùy chọn khi công cụ hỗ trợ.

| Khía cạnh | Command injection | Argument injection |
|---|---|---|
| Điểm diễn giải | Shell hoặc command interpreter | Chương trình được gọi |
| Nguyên nhân phổ biến | Ghép dữ liệu vào chuỗi lệnh hoặc gọi shell với dữ liệu không tin cậy | Đối số được truyền đúng ranh giới nhưng mang ý nghĩa tùy chọn ngoài dự kiến |
| Phòng ngừa chính | Tránh shell; truyền executable và arguments riêng biệt | Allowlist đối số, kiểm tra ngữ nghĩa, giới hạn tùy chọn và chuẩn hóa đường dẫn |
| Cần kiểm tra | Cách shell phân tích chuỗi, quoting và metacharacter | Cách chương trình đích diễn giải từng argument |

Không nên cho rằng dùng API không gọi shell đã loại bỏ mọi rủi ro. Cách đó giảm mạnh nguy cơ command injection qua shell, nhưng ứng dụng vẫn phải kiểm soát argument injection, đường dẫn, quyền tệp và hành vi chương trình đích.

## Nguồn dữ liệu có thể đi đến command sink

Command injection surface thường bắt đầu ở dữ liệu đầu vào được xem là vô hại trong một lớp ứng dụng nhưng sau đó được dùng để tạo lệnh.

| Nguồn | Ví dụ dữ liệu | Vì sao cần theo dõi |
|---|---|---|
| Form web | Tên tệp, tên máy chủ, tham số xuất báo cáo, lựa chọn định dạng | Người dùng có thể kiểm soát giá trị gửi lên |
| API | Path/query parameter, JSON field, header, request body | Endpoint có thể chuyển dữ liệu đến worker hoặc dịch vụ khác |
| Tệp tải lên | Tên tệp, metadata, định dạng, đường dẫn lưu | Nội dung và metadata có thể ảnh hưởng đến công cụ xử lý |
| Queue và job | Job name, tham số tác vụ, retry metadata | Dữ liệu có thể đến từ nhiều producer và được xử lý trễ |
| Cấu hình | Biến môi trường, file config, template hoặc tham số triển khai | Cấu hình có thể bị sửa bởi người dùng hoặc pipeline có quyền hạn khác nhau |
| Tích hợp bên thứ ba | Webhook, dữ liệu đồng bộ, tên tài nguyên và URL | Nguồn bên ngoài có thể không tuân theo giả định của ứng dụng |
| Dữ liệu lưu trữ | Tên tệp, bản ghi database, trường nhập từ hệ thống cũ | Dữ liệu đã lưu vẫn có thể không đáng tin khi được dùng trong lệnh sau này |
| Công cụ quản trị | Tham số tìm kiếm, thao tác hỗ trợ, lệnh bảo trì | Giao diện nội bộ không tự động đáng tin hoặc miễn kiểm soát |
| Pipeline CI/CD | Branch name, tag, artifact path, build parameter | Giá trị từ pull request hoặc pipeline trigger có thể đến từ nguồn chưa tin cậy |

Nguồn dữ liệu có thể gián tiếp. Ví dụ, người dùng tải lên tệp; ứng dụng lưu tên tệp vào database; một worker chạy sau đó lấy tên này để tạo lệnh xử lý. Khi rà soát, cần theo dõi dữ liệu qua database, queue, cache và các dịch vụ trung gian thay vì chỉ xem request ban đầu.

## Command sink và các điểm thực thi cần kiểm kê

**Command sink** là vị trí mà dữ liệu được đưa vào API hoặc cơ chế có thể khởi chạy chương trình, shell hay công cụ hệ điều hành. Các điểm cần tìm gồm:

- API tạo tiến trình hoặc gọi chương trình ngoài trong ngôn ngữ lập trình.
- Hàm thực thi shell, command interpreter hoặc script runner.
- Thư viện xử lý tệp gọi công cụ native ở phía dưới.
- Worker, cron job, task scheduler và background service.
- Plugin, extension, hook hoặc script được ứng dụng tải và thực thi.
- Pipeline build, deploy, release và automation runner.
- Công cụ quản trị hoặc trang hỗ trợ có chức năng chạy tác vụ hệ thống.
- Dịch vụ chuyển đổi media, tài liệu, archive, mã nguồn hoặc dữ liệu khoa học.

Không chỉ tìm những hàm có tên chứa execute hoặc command. Một thư viện xử lý PDF, hình ảnh, video, nén tệp, chuyển đổi định dạng hoặc tạo thumbnail có thể gọi tiến trình bên ngoài. Cần hiểu implementation, cấu hình và dữ liệu đầu vào của các thành phần đó.

## Mô hình nguồn đến sink và ranh giới tin cậy

Một bản đồ đơn giản có thể biểu diễn đường đi từ nguồn không tin cậy đến command sink:

~~~mermaid
flowchart LR
    USER[Người dùng / đối tác] --> INPUT[Form / API / upload]
    INPUT --> VALIDATE[Validation và business rules]
    VALIDATE --> QUEUE[Database / queue / job]
    QUEUE --> WORKER[Worker xử lý]
    WORKER --> BUILD[Ghép tham số hoặc command]
    BUILD --> SINK[Process / shell / tool]
    SINK --> RESOURCE[File system / network / secrets]
    POLICY[Allowlist / fixed executable / sandbox] -. kiểm soát .-> BUILD
    IDENTITY[Service identity / least privilege] -. giới hạn quyền .-> SINK
    LOG[Audit / monitoring] -. quan sát .-> WORKER
~~~

Ở mỗi ranh giới, cần trả lời:

1. Ai có thể tạo hoặc sửa dữ liệu đầu vào?
2. Dữ liệu được xác thực và chuẩn hóa ở đâu?
3. Dữ liệu có được lưu hoặc chuyển qua queue trước khi dùng không?
4. Thành phần nào ghép executable, option và argument?
5. Có shell hoặc interpreter tham gia không?
6. Tiến trình chạy bằng danh tính nào và có quyền gì?
7. Tiến trình có thể truy cập tệp, mạng, secret hoặc socket nào?
8. Có log và bằng chứng nào cho thấy lệnh nào đã được chạy với tham số nào?

Validation ở đầu vào không thay thế kiểm soát tại sink. Một giá trị có thể hợp lệ với form nhưng không hợp lệ với command-line option. Tương tự, dữ liệu được lưu trong database không trở thành đáng tin chỉ vì đã qua bước lưu trữ.

## Các mẫu triển khai tạo ra rủi ro

### Ghép dữ liệu vào chuỗi shell

Rủi ro cao xuất hiện khi ứng dụng tạo một chuỗi hoàn chỉnh rồi yêu cầu shell diễn giải chuỗi đó. Nếu dữ liệu động được chèn trực tiếp, ký tự đặc biệt hoặc cấu trúc cú pháp có thể làm thay đổi cách phân tích lệnh. Việc tự thêm dấu nháy hoặc thay thế một vài ký tự thường dễ sai vì quy tắc quoting khác nhau giữa shell, hệ điều hành và encoding.

Hướng xử lý ưu tiên là không gọi shell khi chỉ cần chạy một chương trình với một số đối số. Truyền executable và từng argument riêng bằng API tạo tiến trình của ngôn ngữ. Nếu thực sự cần shell cho một tác vụ được kiểm soát, không ghép dữ liệu không tin cậy vào script; dùng script cố định, dữ liệu qua kênh riêng và allowlist chặt chẽ.

### Dùng dữ liệu làm tên executable

Không để người dùng hoặc dữ liệu từ hệ thống khác chọn tùy ý chương trình sẽ chạy. Tên executable nên là giá trị cố định hoặc được ánh xạ từ một tập lựa chọn được kiểm soát. Tránh tìm chương trình qua PATH có thể bị thay đổi bởi môi trường không tin cậy; ưu tiên đường dẫn executable đáng tin cậy hoặc môi trường thực thi được khóa cấu hình.

### Dùng dữ liệu làm option

Một đối số có thể được chương trình đích diễn giải như option. Không cho phép client cung cấp chuỗi tùy chọn tự do nếu không có nhu cầu rõ ràng. Dùng allowlist enum hoặc cấu trúc dữ liệu riêng, chuyển thành option cố định ở server và kiểm tra giá trị theo tài liệu chương trình. Khi công cụ hỗ trợ, dùng delimiter kết thúc danh sách option trước khi truyền tên tệp.

### Xử lý đường dẫn tệp không an toàn

Đường dẫn do người dùng gửi có thể chứa thành phần điều hướng thư mục, ký tự đặc biệt hoặc tên gây nhầm lẫn với option. Nên dùng ID tài nguyên do server quản lý thay vì nhận đường dẫn tuyệt đối từ client. Server tự ánh xạ ID sang đường dẫn nằm trong thư mục cho phép, chuẩn hóa đường dẫn, kiểm tra symlink và xác minh tài nguyên cuối cùng vẫn nằm trong vùng được phép.

### Dùng script template với biến nội suy

Template script, lệnh trong YAML hoặc cấu hình CI có thể nội suy biến từ pull request, branch, tag hoặc job parameter. Nếu biến đi vào script shell, dữ liệu có thể trở thành cú pháp. Dùng task/step parameter có kiểu, quoting theo nền tảng và cơ chế tách dữ liệu khỏi script; giới hạn quyền của runner và không cấp secret cho job xử lý đầu vào chưa tin cậy.

### Tin rằng dữ liệu đã được escape là an toàn ở mọi nơi

Escape phụ thuộc ngữ cảnh. Cách escape hợp lệ cho một shell không nhất thiết an toàn cho shell khác hoặc cho parser option của chương trình đích. Thay đổi encoding, nhiều lớp giải mã hoặc việc nối chuỗi sau bước escape có thể làm mất hiệu lực bảo vệ. Thiết kế tốt nhất là giữ dữ liệu và cấu trúc lệnh tách biệt, thay vì dựa vào escaping thủ công.

## Ví dụ code: tránh shell và truyền đối số riêng

Ví dụ dưới đây minh họa sự khác biệt giữa cách gọi rủi ro và cách gọi an toàn hơn. Các đường dẫn là dữ liệu giả lập; không dùng ví dụ để chạy lệnh trên hệ thống ngoài phạm vi.

### Python

Không nên ghép dữ liệu vào chuỗi rồi bật shell:

~~~python
# Không an toàn: dữ liệu được ghép vào chuỗi lệnh shell
import subprocess

filename = request.args["file"]
subprocess.run("image-tool " + filename, shell=True)
~~~

Ưu tiên truyền executable và argument riêng, đồng thời tự ánh xạ tên tài nguyên:

~~~python
import subprocess
from pathlib import Path

ALLOWED_FILES = {
    "preview-1": Path("/srv/app/uploads/preview-1.png"),
    "preview-2": Path("/srv/app/uploads/preview-2.png"),
}

def create_preview(file_id: str) -> None:
    source = ALLOWED_FILES.get(file_id)
    if source is None:
        raise ValueError("Unknown file")

    subprocess.run(
        ["/usr/bin/image-tool", "--input", str(source), "--output", "/srv/app/previews/result.png"],
        shell=False,
        check=True,
        timeout=10,
        cwd="/srv/app",
        env={"PATH": "/usr/bin:/bin"},
    )
~~~

Truyền danh sách argument riêng giúp không để shell phân tích chuỗi do người dùng tạo. Allowlist ID giúp người dùng không chọn đường dẫn tùy ý. Cần tiếp tục kiểm soát executable, option, timeout, thư mục làm việc, môi trường và quyền truy cập tệp.

### Node.js

Tránh dùng shell thông qua exec với chuỗi động:

~~~javascript
// Không an toàn: exec chuyển chuỗi qua shell
const { exec } = require("node:child_process");
exec("report-tool " + userProvidedName);
~~~

Sử dụng spawn với executable cố định và mảng đối số:

~~~javascript
const { spawn } = require("node:child_process");

const formats = new Map([
  ["pdf", "pdf"],
  ["csv", "csv"]
]);

function exportReport(format) {
  const selected = formats.get(format);
  if (!selected) throw new Error("Unsupported format");

  const child = spawn(
    "/usr/local/bin/report-tool",
    ["--format", selected, "--output", "/srv/app/exports/report.out"],
    {
      shell: false,
      cwd: "/srv/app",
      timeout: 10000,
      env: { PATH: "/usr/local/bin:/usr/bin:/bin" }
    }
  );

  child.on("error", handleProcessError);
}
~~~

Không bật tùy chọn shell cho dữ liệu động. Dùng danh sách giá trị hợp lệ thay vì nối chuỗi tùy ý. Trong thực tế cần xử lý exit code, stdout/stderr, timeout và hủy tiến trình; không ghi dữ liệu nhạy cảm vào log.

### Java

Với Java, dùng ProcessBuilder và truyền từng argument riêng:

~~~java
import java.util.List;

String format = requestedFormat;
if (!List.of("pdf", "csv").contains(format)) {
    throw new IllegalArgumentException("Unsupported format");
}

ProcessBuilder builder = new ProcessBuilder(
    "/usr/local/bin/report-tool",
    "--format", format,
    "--output", "/srv/app/exports/report.out"
);
builder.directory(new java.io.File("/srv/app"));
builder.redirectErrorStream(true);
Process process = builder.start();
~~~

ProcessBuilder không tự gọi shell khi truyền executable và arguments như trên. Tuy nhiên, vẫn cần allowlist giá trị, kiểm soát option, timeout, quyền tiến trình và xử lý output. Nếu ứng dụng chủ động gọi shell hoặc interpreter, rủi ro command injection vẫn tồn tại.

## Phòng ngừa theo thứ tự ưu tiên

### 1. Tránh gọi shell nếu không cần

Ưu tiên API tạo tiến trình nhận executable và argument riêng. Không xây dựng một chuỗi lệnh từ dữ liệu động. Nếu thư viện có API trực tiếp cho tác vụ (ví dụ đọc ảnh, nén tệp hoặc tạo archive), cân nhắc dùng API đó thay vì gọi chương trình ngoài.

### 2. Cố định executable và cấu trúc lệnh

Executable, option, thư mục làm việc và biến môi trường nên do ứng dụng kiểm soát. Người dùng chỉ cung cấp dữ liệu nghiệp vụ nằm trong tập giá trị được phép. Không nhận một trường “command” hoặc “arguments” tự do từ API trừ khi đó là sản phẩm quản trị thực thi lệnh được thiết kế riêng với kiểm soát mạnh.

### 3. Allowlist dữ liệu và xác thực ngữ nghĩa

Kiểm tra theo kiểu dữ liệu và mục đích: enum cho định dạng, số trong khoảng hợp lệ, ID tài nguyên thay cho đường dẫn, tên đối tượng theo quy tắc rõ ràng. Từ chối giá trị không hợp lệ thay vì cố làm sạch bằng cách xóa một số ký tự. Validation phải được thực hiện lại ở trust boundary và gần command sink.

### 4. Tách dữ liệu khỏi option

Truyền từng argument riêng và tránh cho người dùng kiểm soát option. Nếu chương trình đích có delimiter kết thúc option, sử dụng đúng theo tài liệu. Chuẩn hóa đường dẫn, kiểm tra thư mục gốc cho phép và xử lý symlink để tránh truy cập ngoài phạm vi.

### 5. Giới hạn quyền tiến trình

Chạy tiến trình bằng tài khoản dịch vụ ít quyền nhất. Không dùng root hoặc administrator cho worker xử lý dữ liệu người dùng nếu không có yêu cầu bắt buộc. Giới hạn quyền đọc/ghi thư mục, secret, socket, thiết bị và tài nguyên cloud; tách quyền của tiến trình xử lý khỏi quyền triển khai.

### 6. Cô lập tiến trình và giới hạn tài nguyên

Khi phù hợp, dùng container, sandbox, seccomp, AppArmor, SELinux, Windows Job Objects hoặc cơ chế cô lập của nền tảng. Giới hạn CPU, memory, thời gian chạy, số tiến trình, kích thước tệp và network egress. Cô lập không thay thế việc loại bỏ command injection nhưng giảm phạm vi ảnh hưởng nếu có lỗi.

### 7. Kiểm soát môi trường thực thi

Đặt PATH và biến môi trường cần thiết một cách rõ ràng; tránh kế thừa môi trường không kiểm soát. Dùng đường dẫn executable đáng tin cậy, thư mục làm việc cố định và quyền ghi hạn chế trên các thư mục chứa chương trình. Không để dữ liệu không tin cậy quyết định script, interpreter hoặc thư viện được nạp.

### 8. Theo dõi và xử lý an toàn

Ghi nhận operation, resource ID, executable đã cấu hình, kết quả, thời gian chạy và principal khởi tạo. Tránh log toàn bộ command line nếu argument có thể chứa secret hoặc dữ liệu nhạy cảm. Khi lỗi, trả thông báo tổng quát cho client và lưu chi tiết đã được làm sạch ở log nội bộ. Có cảnh báo khi tiến trình chạy quá lâu, tạo quá nhiều tiến trình hoặc truy cập tài nguyên ngoài hành vi dự kiến.

## Kiểm kê command injection surface

Một inventory hữu ích cần nối nguồn dữ liệu với sink và quyền của tiến trình.

| Trường | Nội dung cần ghi |
|---|---|
| Sink ID | Định danh điểm gọi chương trình |
| Ứng dụng / service | Thành phần chứa command sink |
| Source | Form, API, file, queue, config, webhook hoặc pipeline |
| Dataflow | Đường đi qua middleware, database, worker và transformation |
| Executable | Chương trình được gọi và đường dẫn tin cậy |
| Invocation API | API process, shell, script runner hoặc thư viện bao bọc |
| Shell involvement | Có shell/interpreter hay không; loại và lý do sử dụng |
| Arguments | Cấu trúc option và dữ liệu động được truyền vào |
| Validation | Allowlist, schema, range, path validation và điểm thực hiện |
| Principal | Tài khoản hoặc workload identity chạy tiến trình |
| Permissions | Quyền file, network, secret, cloud và process |
| Isolation | Container, sandbox, OS policy và resource limits |
| Environment | PATH, working directory và biến môi trường được cấp |
| Output handling | Cách xử lý stdout, stderr, exit code và file sinh ra |
| Owner | Nhóm nghiệp vụ và kỹ thuật chịu trách nhiệm |
| Evidence | Mã nguồn, cấu hình, test, log và ngày xác minh |

Không ghi secret, token hoặc dữ liệu người dùng nguyên văn vào inventory. Với hệ thống lớn, có thể phân loại sink theo mức độ tiếp xúc: dữ liệu trực tiếp từ Internet, dữ liệu từ người dùng đã xác thực, dữ liệu đối tác, dữ liệu nội bộ và dữ liệu chỉ do pipeline tin cậy tạo.

## Quy trình khám phá và đánh giá có kiểm soát

### 1. Xác định phạm vi

Liệt kê ứng dụng, service, repository, worker, pipeline, môi trường và chủ sở hữu nằm trong phạm vi. Xác định nguồn dữ liệu được phép dùng để kiểm tra, tài khoản thử nghiệm, dữ liệu giả lập và điều kiện vận hành. Không thử chạy lệnh trên hệ thống không thuộc phạm vi hoặc dùng tài khoản có quyền cao ngoài phê duyệt.

### 2. Tìm command sink

Rà soát mã nguồn và cấu hình để tìm API tạo tiến trình, shell invocation, script runner, thư viện gọi công cụ ngoài và tác vụ nền. Xem cả dependency và wrapper nội bộ; xác minh thư viện có thực sự tạo tiến trình hay chỉ thao tác trong bộ nhớ.

### 3. Lần theo nguồn dữ liệu

Với mỗi sink, xác định mọi tham số có thể thay đổi executable, option, argument, đường dẫn, working directory hoặc environment. Theo dõi dữ liệu từ request, upload, database, queue, cấu hình và pipeline đến điểm gọi. Ghi rõ các bước validation và nơi dữ liệu được biến đổi.

### 4. Xác định ranh giới tin cậy

Phân loại nguồn dữ liệu, người có quyền tạo/sửa, service trung gian và thành phần chạy lệnh. Xác định dữ liệu nào được coi là không tin cậy, dữ liệu nào chỉ được xác minh một phần và dữ liệu nào do hệ thống kiểm soát. Không nâng mức tin cậy chỉ vì dữ liệu đã đi qua database hoặc message queue.

### 5. Đánh giá cách gọi chương trình

Xác định có shell hay không, executable có cố định không, argument có được truyền riêng không, option có bị người dùng điều khiển không và chương trình đích diễn giải dữ liệu ra sao. Kiểm tra parser, quoting, encoding và sự khác biệt giữa môi trường Linux, macOS và Windows nếu ứng dụng đa nền tảng.

### 6. Đánh giá quyền và cô lập

Ghi danh tính tiến trình, quyền tệp, secret, network egress, working directory, PATH, container/sandbox và resource limit. Xác định hậu quả nếu tiến trình thực thi hành động ngoài dự kiến. Ưu tiên những sink có nguồn Internet hoặc đối tác và chạy với quyền cao.

### 7. Xác minh bằng kiểm thử an toàn

Dùng môi trường thử nghiệm và dữ liệu giả lập. Kiểm tra input sai định dạng, giá trị ngoài allowlist, tên tệp đặc biệt, argument không được phép, giới hạn thời gian và quyền truy cập. Không dùng payload phá hoại, không đọc dữ liệu thật, không tạo kết nối ra ngoài hoặc thực thi lệnh ngoài kế hoạch. Quan sát rằng ứng dụng từ chối dữ liệu không hợp lệ và chỉ gọi executable/arguments đã được xác định.

### 8. Ghi nhận, ưu tiên và theo dõi khắc phục

Ghi sink, source, dataflow, executable, principal, quyền, kiểm soát, bằng chứng, mức tác động và owner. Sau khi sửa, xác minh lại đường đi dữ liệu và cách gọi tiến trình; cập nhật inventory khi thay đổi API, thư viện, worker, pipeline hoặc quyền thực thi.

## Ví dụ: chức năng tạo thumbnail

Một ứng dụng cho phép người dùng tải ảnh lên và tạo thumbnail. API nhận file, lưu vào kho upload, tạo job trong queue và worker xử lý ảnh bằng công cụ chuyển đổi.

Luồng cần kiểm kê:

1. Client gửi tệp và metadata đến API upload.
2. API kiểm tra kích thước, loại nội dung, quyền người dùng và tạo resource ID do server quản lý.
3. Tệp được lưu trong thư mục upload riêng, không dùng trực tiếp tên đường dẫn do client cung cấp.
4. Queue chỉ chứa resource ID và các lựa chọn đã được allowlist.
5. Worker ánh xạ resource ID đến đường dẫn nằm trong thư mục được phép.
6. Worker gọi executable cố định bằng API process không dùng shell, với arguments được tạo từ cấu hình.
7. Tiến trình chạy bằng user riêng, giới hạn thời gian, CPU, memory và quyền mạng.
8. Kết quả được ghi vào thư mục output riêng; API chỉ trả resource ID hoặc URL tải đã kiểm tra quyền.

| Thành phần | Rủi ro cần xem xét | Kiểm soát |
|---|---|---|
| Upload API | Tên tệp hoặc metadata ảnh hưởng đến xử lý sau này | Resource ID do server tạo, giới hạn kích thước và xác minh loại tệp |
| Database / queue | Dữ liệu không tin cậy được giữ lại và dùng về sau | Schema, allowlist, phân quyền producer/consumer và trace nguồn |
| Worker | Dữ liệu đi vào command sink | Executable cố định, argument riêng, không shell và kiểm tra ngữ nghĩa |
| File system | Đường dẫn thoát khỏi thư mục upload/output | Chuẩn hóa đường dẫn, kiểm tra root, xử lý symlink và quyền tối thiểu |
| Process | Lỗi xử lý có thể tác động tài nguyên máy chủ | User riêng, sandbox, timeout, giới hạn tài nguyên và egress |
| Logging | Tên tệp hoặc command line có thể chứa dữ liệu nhạy cảm | Log metadata cần thiết, che giá trị và giới hạn quyền truy cập |

Ví dụ này cho thấy kiểm soát cần có ở nhiều lớp. Allowlist loại ảnh ở API không đủ nếu worker vẫn nhận đường dẫn tùy ý; dùng process API không gọi shell không đủ nếu người dùng vẫn kiểm soát option hoặc executable.

## Ưu tiên rủi ro command injection

Không phải mọi command sink đều có mức rủi ro như nhau. Có thể ưu tiên theo các yếu tố:

- **Nguồn dữ liệu:** Internet, đối tác, người dùng đã xác thực, quản trị viên hay pipeline nội bộ.
- **Mức kiểm soát dữ liệu:** người dùng kiểm soát toàn bộ giá trị hay chỉ chọn một ID trong allowlist.
- **Cách gọi:** shell với chuỗi động, script template, process API với argument riêng hay API thư viện trực tiếp.
- **Quyền tiến trình:** root/administrator, service account rộng quyền hay user bị giới hạn.
- **Tài nguyên có thể truy cập:** secret, database, file hệ thống, socket, cloud metadata hoặc mạng nội bộ.
- **Cô lập:** sandbox, container, syscall policy, filesystem và network restriction.
- **Khả năng quan sát:** log, audit, alert và khả năng truy vết principal cùng tác vụ.
- **Mức quan trọng nghiệp vụ:** tác vụ có thể ảnh hưởng đến phát hành, dữ liệu khách hàng hoặc tính sẵn sàng không.

| Mức ưu tiên | Dấu hiệu gợi ý | Hành động |
|---|---|---|
| Khẩn cấp | Dữ liệu không tin cậy đi vào shell; tiến trình có quyền cao hoặc truy cập secret/tài nguyên trọng yếu | Giới hạn hoặc tắt đường thực thi theo quy trình ứng phó; xác minh và khắc phục ngay |
| Cao | Command sink nhận dữ liệu người dùng/đối tác, executable hoặc option chưa được kiểm soát | Ưu tiên bỏ shell, cố định executable, allowlist và giảm quyền tiến trình |
| Trung bình | Sink dùng process API nhưng validation, path, option hoặc giới hạn tài nguyên chưa đầy đủ | Bổ sung kiểm soát, kiểm thử và review theo thời hạn |
| Thấp | Executable cố định, argument được kiểm soát, nguồn tin cậy, quyền tối thiểu và có cô lập | Duy trì giám sát và rà soát theo chu kỳ |

Đây là khung phân loại tham khảo. Tổ chức cần điều chỉnh theo kiến trúc, khả năng tác động và chính sách chấp nhận rủi ro.

## Kiểm thử và xác minh sau khắc phục

Kiểm thử command injection cần có phạm vi cụ thể, môi trường được phê duyệt và dữ liệu không gây tác động. Các bước xác minh có thể gồm:

- Kiểm tra source-to-sink: giá trị từ nguồn không tin cậy có thể đến executable, option hoặc argument nào.
- Xác minh ứng dụng không truyền chuỗi động qua shell khi không cần thiết.
- Xác minh executable cố định và argument được truyền riêng.
- Kiểm tra giá trị ngoài allowlist bị từ chối trước khi tạo tiến trình.
- Kiểm tra tên tệp, đường dẫn và option theo quy tắc của chương trình đích.
- Xác minh tiến trình chạy bằng user ít quyền và không truy cập được tài nguyên ngoài phạm vi.
- Kiểm tra timeout, hủy tiến trình, giới hạn output và xử lý exit code.
- Kiểm tra log không làm lộ secret, token hoặc dữ liệu nhạy cảm.
- Đối chiếu cấu hình thực tế với mã nguồn và IaC để tránh chỉ sửa một môi trường.

Không cần thực thi lệnh tùy ý để chứng minh mọi lỗi. Có thể dùng test double, mock process runner, executable giả trong môi trường kiểm thử hoặc assertion kiểm tra danh sách argument và cấu hình shell. Với đánh giá runtime, chỉ dùng phép thử an toàn đã được phê duyệt và dừng nếu có tác động ngoài dự kiến.

## Duy trì inventory khi hệ thống thay đổi

Command injection surface có thể thay đổi khi nhóm thêm một thư viện, công cụ, worker, chức năng upload, job nền hoặc pipeline. Cần cập nhật inventory khi:

- Thêm hoặc thay API gọi tiến trình hay thư viện có thể gọi chương trình ngoài.
- Thêm nguồn input mới hoặc thay schema/validation.
- Thay executable, option, script, working directory hoặc biến môi trường.
- Thay quyền service account, container image, sandbox hoặc network egress.
- Thêm tác vụ xử lý tệp, archive, media, report hoặc dữ liệu do đối tác cung cấp.
- Thay pipeline trigger, runner hoặc cách truyền tham số build.
- Phát hiện command sink mới, dữ liệu không tin cậy đi vào sink hoặc log chứa command/secret.

Có thể đưa kiểm tra command sink vào code review, SAST, dependency review và pipeline. Quy tắc phát hiện tự động có thể tìm các API process/shell và theo dõi taint, nhưng kết quả cần được xác minh theo dataflow thực tế. Không coi mọi lệnh gọi tiến trình là lỗ hổng; cần phân tích nguồn dữ liệu, cách truyền tham số, quyền và mục đích.

Các chỉ số hữu ích gồm số command sink đã kiểm kê, tỷ lệ sink không dùng shell, tỷ lệ sink có owner, số sink nhận dữ liệu bên ngoài, số tiến trình chạy với quyền cao, tỷ lệ sink có timeout/sandbox và thời gian xử lý phát hiện chưa có owner.

## Những nhầm lẫn thường gặp

- **Chỉ có shell=True mới có rủi ro.** Không dùng shell giảm command injection qua shell nhưng argument injection, path abuse và lỗi quyền vẫn có thể xảy ra.
- **Escape một số ký tự là đủ.** Quy tắc escaping phụ thuộc shell, nền tảng và ngữ cảnh; tách executable/arguments là lựa chọn tốt hơn.
- **Dữ liệu từ database là đáng tin.** Dữ liệu có thể bắt nguồn từ người dùng hoặc đối tác và vẫn không tin cậy khi đến command sink.
- **Chỉ web request mới là nguồn nguy hiểm.** Queue, webhook, file, config, job parameter và pipeline cũng có thể đưa dữ liệu đến lệnh.
- **Chạy trong container loại bỏ command injection.** Container giảm phạm vi tác động nếu cấu hình tốt nhưng không sửa lỗi xây dựng lệnh.
- **Process API không gọi shell là đủ.** Chương trình đích vẫn có thể hiểu đối số như option hoặc đường dẫn đặc biệt.
- **Tiến trình chạy dưới service account là an toàn.** Service account có thể có quyền rộng; cần áp dụng least privilege và tách nhiệm vụ.
- **Lệnh nội bộ không cần inventory.** API nội bộ và công cụ quản trị vẫn có thể nhận dữ liệu không tin cậy hoặc bị lạm dụng khi tài khoản bị chiếm.
- **Không thấy lệnh lạ trong log nghĩa là không có rủi ro.** Logging có thể thiếu, không ghi tham số hoặc không bao phủ mọi worker và môi trường.

## Tự kiểm tra

1. Command injection khác argument injection ở điểm diễn giải nào?
2. Vì sao cần lần theo cả nguồn dữ liệu lẫn command sink khi kiểm kê bề mặt tấn công?
3. Vì sao truyền executable và arguments riêng biệt an toàn hơn ghép chuỗi lệnh shell?
4. Dùng process API không gọi shell còn cần kiểm soát những rủi ro nào?
5. Những quyền và tài nguyên nào cần xem xét khi đánh giá tác động của command sink?
6. Vì sao dữ liệu đi qua database hoặc queue vẫn có thể không đáng tin?
7. Những thay đổi nào trong ứng dụng hoặc pipeline cần kích hoạt cập nhật command injection inventory?

## Kết luận

Command injection surface gồm các nguồn dữ liệu có thể ảnh hưởng đến việc tạo hoặc thực thi lệnh hệ điều hành và các command sink tiếp nhận dữ liệu đó. Kiểm kê hiệu quả cần lần theo dataflow qua API, file, database, queue, worker và pipeline; xác định shell, executable, option, argument, quyền tiến trình và tài nguyên có thể truy cập. Ưu tiên tránh shell, cố định executable, truyền đối số riêng, allowlist dữ liệu, giới hạn quyền và cô lập tiến trình. Khi các sink được ghi nhận, kiểm thử trong phạm vi và cập nhật cùng thay đổi hệ thống, tổ chức có thể giảm nguy cơ thực thi ngoài ý muốn và giới hạn tác động nếu một điểm xử lý bị khai thác.
