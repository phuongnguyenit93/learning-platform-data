# Command injection và giới hạn phép thử không gây tác động phá hoại

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích **OS command injection (CWE-78)**, phân biệt việc chèn cú pháp của shell với **argument/option injection** và những tình huống chỉ truyền dữ liệu bình thường cho tiến trình.
- Xác định **nguồn đầu vào không tin cậy**, các bước biến đổi và **sink thực thi tiến trình** trong Java/Spring, Python hoặc Node.js.
- Đọc và xác minh finding SAST từ **Semgrep, CodeQL**: hiểu đâu là lời gọi nguy hiểm về mặt cấu trúc, đâu là đường dữ liệu thực sự do người dùng kiểm soát.
- Thiết kế phép thử **chỉ dùng dữ liệu giả và tín hiệu vô hại**, có phạm vi, giới hạn số request, vai trò, thời gian, quan sát được và tiêu chí dừng.
- Phân loại kết quả DAST từ **OWASP ZAP** và test thủ công: chứng cứ xác nhận, cảnh báo sai, kết quả chưa thể kết luận và nguy cơ tác động ngoài dự kiến.
- Đề xuất cách sửa an toàn bằng **loại bỏ shell khi có thể, dùng API chuyên biệt, danh sách đối số riêng biệt, kiểm tra đường dẫn và quyền tối thiểu**, rồi đưa test hồi quy vào CI/CD.

## 1. Command injection trong bối cảnh DevSecOps

Trong module **DEVSECOPS_SAST_DAST**, SAST (Static Application Security Testing) kiểm tra mã nguồn và luồng dữ liệu để phát hiện vị trí rủi ro; DAST (Dynamic Application Security Testing) quan sát hành vi ứng dụng đang chạy qua HTTP(S). Với command injection, cần phối hợp hai loại bằng chứng:

1. **SAST:** mã nhận dữ liệu do client chọn, tạo command string hoặc đối số và chuyển tới API gọi tiến trình hay shell.
2. **Review:** xác định dữ liệu có thực sự đi vào **cú pháp lệnh**, có được giới hạn đúng không, luồng thực thi có thể đến sink không và tiến trình mang quyền gì.
3. **DAST / integration test:** trên môi trường được phép, xác minh ứng dụng có tách dữ liệu khỏi cú pháp lệnh và phản hồi phù hợp với đầu vào thử nghiệm vô hại không.

**Command injection** thường xảy ra khi dữ liệu có thể do tác nhân kém tin cậy kiểm soát được ghép vào một chuỗi lệnh mà **shell diễn giải**, khiến một phần dữ liệu trở thành toán tử, chuyển hướng hoặc lời gọi lệnh khác. Tác động có thể từ xử lý sai input đến đọc/ghi dữ liệu, thực thi lệnh tùy ý hoặc làm gián đoạn hệ thống, tùy quyền tiến trình và điều kiện chạy.

**Điểm quan trọng:** Việc mã gọi một chương trình ngoài không tự động chứng minh command injection. Tính nguy hiểm phụ thuộc **shell có được dùng hay không**, đối số của chương trình có bị diễn giải như tùy chọn nguy hiểm không, nguồn dữ liệu và các kiểm soát.

### 1.1. Một luồng dữ liệu có thể có nguy cơ

~~~mermaid
flowchart LR
    A[HTTP query / body / header / upload metadata] --> B[Controller]
    B --> C[Service hoặc helper]
    C --> D{Dữ liệu được xử lý thế nào?}
    D --> E[Ghép chuỗi vào shell command]
    D --> F[Truyền argument vector]
    E --> G[Shell phân tích cú pháp]
    F --> H[Executable nhận từng đối số]
    G --> I[Hành vi của tiến trình]
    H --> I
~~~

Hai nhánh trong sơ đồ **không có cùng rủi ro**. Truyền danh sách đối số trực tiếp thường ngăn các ký tự shell của input bị diễn giải như lệnh thứ hai; tuy nhiên, nếu một argument được chương trình đích hiểu như tùy chọn hoặc đường dẫn nhạy cảm, **argument injection, path traversal hoặc nghiệp vụ không an toàn** vẫn có thể tồn tại.

## 2. Shell, process API và ranh giới cú pháp

### 2.1. Khi nào shell tham gia?

Trên các hệ POSIX, shell như sh/bash có cú pháp gồm dấu nháy, dấu phân tách lệnh, pipeline, chuyển hướng, biến môi trường và command substitution. Trên Windows, cmd.exe và PowerShell có cú pháp riêng. **Không áp dụng một quy tắc escape của POSIX cho mọi shell hay mọi nền tảng**.

Đoạn mã minh họa trong Java/Spring:

~~~java
@GetMapping("/api/preview")
public String preview(@RequestParam String label) throws IOException {
    // CỐ Ý KHÔNG AN TOÀN: chỉ dùng để phân tích trong môi trường học.
    String command = "printf 'PREVIEW:%s\n' " + label;
    Process process = new ProcessBuilder("/bin/sh", "-c", command).start();
    return "preview-started";
}
~~~

Trong ví dụ trên, label do client cung cấp tham gia vào **chuỗi được /bin/sh diễn giải**, chứ không chỉ là một argument dữ liệu độc lập. Một đầu vào chứa cú pháp shell có thể thay đổi cách chương trình chạy. Endpoint ở đây cũng **không chờ hoặc thu thập kết quả tiến trình**, vì chỉ nhằm minh họa vị trí rủi ro; không đưa code này vào ứng dụng thật.

Đối chiếu với một cách gọi không qua shell:

~~~java
String label = request.getParameter("label");
if (label == null || label.length() > 64) {
    throw new IllegalArgumentException("Invalid label length");
}

// POSIX/Linux demo: đường dẫn executable và format do server quyết định.
ProcessBuilder pb = new ProcessBuilder(
        "/usr/bin/printf", "PREVIEW:%s\n", label);
Process process = pb.start();
~~~

Ở đây ProcessBuilder truyền các phần tử như **những đối số tách biệt** trực tiếp cho chương trình printf, không gọi /bin/sh -c. Ký tự đặc biệt trong label không trở thành toán tử shell. Tuy vậy, ví dụ vẫn chưa có xử lý timeout, stream output, mã thoát và quyền hệ thống; chương trình thật cần những phần này hoặc tốt hơn là **không tạo tiến trình để thực hiện việc có thể làm trong Java**.

Trong tình huống ví dụ, phương án đơn giản nhất thực ra là:

~~~java
String preview = "PREVIEW:" + label;
~~~

**Ưu tiên số một: bỏ nhu cầu gọi shell/process** nếu không phải yêu cầu nghiệp vụ. Bỏ sink giúp giảm cả attack surface, chi phí vận hành và phức tạp kiểm thử.

### 2.2. Lưu ý riêng về Java

- **ProcessBuilder("sh", "-c", command)** hoặc **ProcessBuilder("cmd.exe", "/c", command)** có tham số chỉ định shell diễn giải chuỗi, vì vậy cần xem rất kỹ nguồn của command.
- **ProcessBuilder("tool", arg1, arg2)** truyền argument vector trực tiếp. Shell metacharacter trong arg1 không tự tạo command thứ hai, nhưng chương trình tool có thể diễn giải argument như tùy chọn, tên tệp hoặc script.
- **Runtime.getRuntime().exec(String)** của Java **không mặc định gọi shell** như một shell terminal. Không được khẳng định mọi ký tự ;, | hay $() trong chuỗi exec(String) đều được shell diễn giải. Cơ chế tokenization và cách executable nhận argument vẫn cần review.
- Nếu Runtime.exec hoặc ProcessBuilder **gọi chính shell** và truyền -c, /c hoặc -Command, ranh giới diễn giải của shell trở nên quan trọng.
- Việc truyền một chuỗi vào executable thông qua argument vector **chưa bảo đảm an toàn tuyệt đối**: có thể có **option injection** hoặc executable tự gọi shell ở bên trong.

### 2.3. Các runtime khác

| Ngôn ngữ / API | Hình thức thường gặp | Nguy cơ cần phân biệt |
|---|---|---|
| Python subprocess.run(cmd, shell=True) | Chuỗi được shell diễn giải | Cú pháp shell từ dữ liệu không tin cậy |
| Python subprocess.run([exe, arg], shell=False) | Argument vector trực tiếp | Vẫn xét option injection và chức năng của exe |
| Node.js child_process.exec(command) | Chạy command trong shell | Ghép chuỗi input có thể làm đổi cú pháp |
| Node.js child_process.execFile(file, args) | Thường gọi executable với các đối số | Không tự loại trừ option injection hoặc các trường hợp đặc biệt theo cấu hình |
| Java ProcessBuilder("/bin/sh", "-c", cmd) | Shell POSIX diễn giải cmd | Nguy cơ command injection nếu cmd chịu ảnh hưởng input |
| Java ProcessBuilder(exe, arg1, ...) | Truyền argument vector | Rủi ro còn lại phụ thuộc chương trình đích |

Không thể kết luận có lỗ hổng chỉ bằng tên API; phải xác nhận **nguồn dữ liệu, cách kết hợp, shell thực sự được dùng, quyền chạy và tính reachable**.

## 3. Nguồn đầu vào không tin cậy và sink cần rà soát

### 3.1. Những source thường gặp trong ứng dụng web

| Source | Ví dụ | Cần xác minh |
|---|---|---|
| HTTP query/path | @RequestParam, @PathVariable | Client có thể chọn giá trị thực tế hay bị backend map vào allowlist? |
| JSON/form body | @RequestBody, request.getParameter | Field có thể được sửa từ HTTP client độc lập với UI không? |
| Custom header/cookie | X-Task-Name, Cookie | Có thành phần tin cậy nào cấp/ghi đè trường này không? |
| Multipart upload | MultipartFile.getOriginalFilename | Tên file client gửi có đi tới lệnh shell/tool không? |
| Cơ sở dữ liệu | Một trường cấu hình đã lưu | Ai ghi cột đó? Có nguồn gián tiếp từ người dùng không? |
| Webhook/queue | commandOption từ payload tích hợp | Producer có chuyển tiếp dữ liệu ngoài và xác minh gì? |
| Môi trường/config | Biến môi trường hoặc config do job đọc | Ai sửa được, có endpoint admin cho phép cập nhật không? |

**Nguồn gián tiếp** rất quan trọng: một request có thể ghi tên báo cáo vào DB, sau đó worker đọc tên đó và ghép vào lệnh. SAST chạy riêng trên worker có thể thấy nguồn là DB và không nối được tới người dùng ở request trước.

### 3.2. Sink phổ biến và điều kiện nhạy cảm

Trong Java cần rà soát các nơi:

~~~text
ProcessBuilder(...)
ProcessBuilder.command(...)
ProcessBuilder.start()
Runtime.getRuntime().exec(...)
Các wrapper như CommandRunner.run(...), ScriptService.execute(...)
Library gọi executable hoặc shell gián tiếp
~~~

Không phải mọi lời gọi đều cùng mức rủi ro. Nên ghi lại **executable**, argument vector, shell option, working directory, environment, quyền hệ điều hành, timeout, nguồn input và hành vi nếu tiến trình thất bại.

### 3.3. Command injection khác argument injection

**Command injection:** giá trị không tin cậy trở thành **cú pháp lệnh shell**, dẫn tới thao tác khác với lệnh dự kiến.

**Argument/option injection (thường được phân biệt với CWE-88):** dữ liệu được truyền trực tiếp nhưng chương trình đích coi chuỗi do client chọn là **tùy chọn điều khiển** thay vì dữ liệu. Ví dụ một executable nhận tên tệp nhưng cũng chấp nhận các flag có thể làm thay đổi nơi ghi file hoặc chế độ chạy. Không cần shell để xảy ra dạng này.

**Biện pháp:** ưu tiên API không dùng tiến trình; khi phải gọi executable, cố định executable và tập tùy chọn, truyền danh sách đối số, dùng **--** để đánh dấu kết thúc option **nếu chương trình hỗ trợ**, kiểm tra allowlist tên/loại tác vụ và giới hạn quyền/file/network. Không coi việc thêm -- là giải pháp chung cho mọi tool.

## 4. Mô hình rủi ro trước khi chọn phép thử

Một finding về command injection chỉ có ý nghĩa khi mô tả được:

1. **Ai** có thể thay đổi input: anonymous, MEMBER, ADMIN, nhà cung cấp webhook hay user khác tenant?
2. **Ở đâu** input đi vào chương trình: query, body, tên file, bảng DB, message?
3. **Thao tác gì** đọc input: command string, shell option, file path, argument riêng?
4. **Tiến trình chạy với quyền nào**: tài khoản service hạn chế, container hay quyền rộng?
5. **Phép kiểm soát nào** đã có: allowlist, API chuyên biệt, mapping cố định, no-shell, sandbox, quota?
6. **Điều kiện reachability**: endpoint được triển khai, đúng role, nhánh code và feature flag?
7. **Bằng chứng có thể thu mà không gây hại**: log command đã được làm sạch, fake executor, response marker ở sandbox, unit/integration test?

Một mô hình nguy cơ có thể diễn đạt:

> Người dùng đã đăng nhập có thể chọn tham số label. Backend ghép label vào chuỗi gửi cho /bin/sh -c. Nếu đường xử lý đó thực sự chạy ở staging và không có kiểm soát khác, đầu vào có khả năng đổi cú pháp command. Chúng ta sẽ xác minh bằng fixture vô hại trong sandbox, không thực hiện lệnh ghi/xóa hoặc truy cập host ngoài.

Đó là **giả thuyết có thể kiểm tra**. Ngược lại, câu “có ProcessBuilder nên server bị RCE” là kết luận không đủ căn cứ.

## 5. Những cấp độ xác minh không phá hoại

Trong bài học này, **mặc định không thử thực thi thêm lệnh trên hệ thống đang phục vụ người dùng**. Xếp các phương án từ ít tác động tới cao hơn và chọn mức thấp nhất đủ tạo bằng chứng:

| Cấp | Kỹ thuật | Bằng chứng nhận được | Điều kiện |
|---|---|---|---|
| 0 | Đọc source, config, rule SAST và đường dữ liệu | Có thể xác định sink/nguồn và lỗi thiết kế | Không cần gửi request tới ứng dụng |
| 1 | Unit test với **fake executor** ghi lại argument vector | Chứng minh dữ liệu có bị đưa vào shell command string không | Không tạo process thật |
| 2 | Integration test với **stub executable** hoặc service mock | Chứng minh cách truyền đối số/đường chạy | Chạy trong sandbox, log/fixture giả |
| 3 | DAST trên staging được cấp phép với input kiểm tra bình thường | Xác nhận route nhận input, xử lý, validation, quyền | Hạn chế số request và quan sát rõ |
| 4 | Một phép thử marker vô hại trong **lab cô lập** | Có thể xác minh shell đã diễn giải cú pháp bổ sung | Chỉ khi có chấp thuận, cô lập và cơ chế rollback |

**Không phải cứ thấy nghi ngờ là phải tiến tới cấp 4.** Nhiều lỗi có thể xác nhận đủ bằng code review, fake executor và test unit. Việc gửi một chuỗi có cú pháp shell tới endpoint không được cấp phép là không phù hợp dù lệnh đằng sau tưởng chừng vô hại.

### 5.1. Vì sao marker vô hại vẫn cần giới hạn?

Một marker như **SAFE_CI_MARKER_01** chỉ là chuỗi phân biệt kết quả, không chứa dữ liệu bí mật và không yêu cầu thao tác ngoài. Trong lab sở hữu đầy đủ, có thể tạo một **command string giả định** mà shell sẽ in marker vào stdout:

~~~text
Input dữ liệu bình thường:    demo-label
Input marker dùng riêng lab: demo-label; printf SAFE_CI_MARKER_01
~~~

Dấu phân tách và lệnh printf trong ví dụ này chỉ dùng để **thấy sự khác biệt giữa input như dữ liệu và input bị shell diễn giải** trong một chương trình cố ý dễ lỗi, đã dựng riêng để học. Không dùng payload như vậy trên production hoặc staging chia sẻ khi chưa có phép thử được duyệt.

**Các điều cấm trong phép thử không phá hoại:** không đọc file bí mật, không gọi lệnh xóa/ghi/tạo user, không gọi mạng ngoài, không thực hiện callback tới địa chỉ ngoài, không đổi quyền, không chạy tiến trình nền, không dùng vòng lặp tạo tải, không dò tìm hệ thống hoặc quét host ngoài phạm vi. Ngay cả “đọc file” cũng có thể làm lộ dữ liệu không được phép.

**Vắng marker không chứng minh an toàn.** Output có thể bị lọc, log không ghi stdout, sink không chạy, shell khác cú pháp hoặc WAF chặn request. Khi không có bằng chứng tích cực, kết luận phải là *chưa xác minh được* hoặc *không tái hiện trong điều kiện thử*, không tự chuyển thành false positive.

## 6. Thiết kế test với fake executor — ưu tiên đầu tiên

Thay vì gọi shell thật, hãy tách một lớp chạy tiến trình để kiểm tra câu lệnh/đối số mà ứng dụng định sử dụng.

### 6.1. Ví dụ cấu trúc Java

~~~java
interface CommandRunner {
    int run(List<String> argv) throws Exception;
}

final class FakeRunner implements CommandRunner {
    List<String> observed;

    @Override
    public int run(List<String> argv) {
        observed = List.copyOf(argv);
        return 0;
    }
}

final class PreviewService {
    private final CommandRunner runner;

    PreviewService(CommandRunner runner) {
        this.runner = runner;
    }

    void preview(String label) throws Exception {
        if (label == null || label.length() > 64) {
            throw new IllegalArgumentException("Invalid label");
        }
        runner.run(List.of("/usr/bin/printf", "PREVIEW:%s\n", label));
    }
}
~~~

Runner giả **chỉ ghi danh sách đối số**; nó không sinh tiến trình. Bài test có thể dùng một chuỗi chứa các ký tự shell như ;, |, &, $, dấu nháy để chứng minh input vẫn nằm trong **một phần tử argument**, không trở thành một command string gửi tới /bin/sh -c.

### 6.2. Test JUnit 5 cho hành vi mong muốn

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.util.List;
import org.junit.jupiter.api.Test;

class PreviewServiceTest {
    @Test
    void keepsUntrustedLabelAsOneArgument() throws Exception {
        FakeRunner runner = new FakeRunner();
        PreviewService service = new PreviewService(runner);

        String label = "demo; printf SAFE_CI_MARKER_01";
        service.preview(label);

        assertEquals(
                List.of("/usr/bin/printf", "PREVIEW:%s\n", label),
                runner.observed);
    }

    @Test
    void rejectsTooLongInput() {
        FakeRunner runner = new FakeRunner();
        PreviewService service = new PreviewService(runner);

        assertThrows(IllegalArgumentException.class,
                () -> service.preview("X".repeat(65)));
    }
}
~~~

**Cần hiểu đúng test:** Nó chứng minh code truyền argument vector theo thiết kế của PreviewService, **không chứng minh hệ điều hành, executable, framework hoặc API khác hoàn toàn an toàn**. Nếu một đường khác gọi /bin/sh -c hoặc subprocess shell=True, vẫn phải kiểm tra riêng.

Trong quy trình thật, các class và import phải được tổ chức theo dự án Java, còn test chạy trong môi trường CI đã cấu hình JUnit. Ví dụ dùng API Java hỗ trợ List.of, List.copyOf và String.repeat theo phiên bản Java tương ứng.

## 7. Kết hợp Semgrep và CodeQL để khoanh vùng

### 7.1. Semgrep: tìm dạng gọi shell rõ ràng

Một rule cú pháp minh họa:

~~~yaml
rules:
  - id: java-shell-command-string-review
    languages: [java]
    severity: WARNING
    message: >-
      Phát hiện ProcessBuilder gọi shell với command string.
      Hãy truy nguồn dữ liệu của $CMD và xem có thể bỏ shell không.
    pattern-either:
      - pattern: new ProcessBuilder("sh", "-c", $CMD)
      - pattern: new ProcessBuilder("/bin/sh", "-c", $CMD)
      - pattern: new ProcessBuilder("bash", "-c", $CMD)
~~~

Rule này cố ý chỉ bao phủ **ba dạng tạo ProcessBuilder cụ thể**. Nó không khẳng định $CMD là dữ liệu không tin cậy, không nhận mọi cú pháp gọi process và có thể bỏ sót:

- Executable và flag được gán qua biến hoặc config.
- CommandRunner wrapper, overload constructor và lời gọi Runtime.exec.
- Lệnh chạy qua thư viện hoặc service khác.
- Tên shell của Windows hoặc các shell POSIX khác.
- Shell đã được tạo trước rồi gọi ProcessBuilder.command(...) sau đó.

**Giá trị của rule:** đưa vị trí đáng review vào pull request. Không coi mọi finding là lỗ hổng đã khai thác được; một command string cố định cũng có thể khớp. Đối với rule thực tế phải tạo fixture dương/âm và chạy test bằng phiên bản Semgrep đang dùng.

### 7.2. Source-to-sink: khi nào cần taint/data flow?

Giả sử:

~~~java
@PostMapping("/api/preview")
String preview(@RequestBody PreviewRequest request) {
    return previewService.runPreview(request.label());
}

// Ở service khác:
String runPreview(String label) {
    return shellWrapper.run("printf 'PREVIEW:%s\n' " + label);
}
~~~

Rule cú pháp chỉ biết có lời gọi shell có thể không thấy **nguồn từ @RequestBody** đi qua nhiều hàm. Phân tích taint cần mô hình:

| Thành phần | Ví dụ | Kiểm tra |
|---|---|---|
| Source | Request body field label | Client có thể chọn label không? |
| Propagation | Controller → service → wrapper | Engine có theo được qua record/method không? |
| Sink | Wrapper gọi shell -c | Giá trị đi vào command string hay chỉ argument dữ liệu? |
| Guard | Allowlist/map cố định | Guard có thực sự chặn ký tự/cấu trúc không cho phép? |
| Runtime | Endpoint staging, role, feature flag | Đường code có được gọi trong môi trường cần đánh giá? |

Semgrep có **taint mode** để mô hình source, sink và propagation phù hợp, còn CodeQL có thư viện truy vấn data flow/taint tracking cho Java và các ngôn ngữ khác tùy bộ công cụ. Khả năng theo luồng liên hàm/liên file, framework, dữ liệu được lưu và wrapper tùy engine, bản quyền/chế độ, phiên bản, rule hoặc query cụ thể. **Không tự tuyên bố mọi đường được bao phủ**.

Đặc biệt phải phân biệt **sanitizer theo ngữ cảnh**: một hàm chỉ xóa dấu ; không ngăn mọi cú pháp shell; một hàm chỉ trim() không bảo vệ command injection; một allowlist các task được server định nghĩa có thể mạnh hơn việc escape chuỗi nhưng vẫn cần kiểm chứng.

### 7.3. Đọc finding không bị đánh lừa bởi tên API

| Finding | Điều nó có thể chứng minh | Cần xác minh |
|---|---|---|
| Gọi ProcessBuilder("/bin/sh","-c",x) | Mã đưa x cho shell | x có nguồn user và có bị kiểm soát không? |
| Runtime.exec(String) có dữ liệu request | Có lời gọi process với chuỗi input | Có shell không, tokenization và option semantics ra sao? |
| ProcessBuilder(exe, arg) với argument vector | Có truyền input làm đối số | Chương trình exe có hiểu arg như flag hoặc script không? |
| Taint từ request tới helper run() | Có đường theo mô hình công cụ | Helper làm gì, dữ liệu có đến shell ở runtime không? |
| Không tìm thấy shell ở repo | Không có finding theo rule đã chạy | Có thư viện, native code, wrapper hoặc module chưa scan không? |

**False positive** phải được xác định theo mục tiêu của rule: một rule “mọi chỗ dùng sh -c cần review” báo đúng ngay cả command cố định; nhưng nếu báo “untrusted input có thể thay đổi shell syntax”, cần thêm bằng chứng nguồn và khả năng ảnh hưởng.

## 8. DAST bằng ZAP và kiểm chứng với đầu vào vô hại

### 8.1. Vai trò của OWASP ZAP

ZAP có thể giúp quan sát HTTP request/response, trạng thái đăng nhập, redirect, cookie, body và phản hồi của endpoint mục tiêu. Nhưng:

- Một HTTP 200/500 không chứng minh shell đã thực thi dữ liệu tùy ý.
- Một request bị WAF chặn không chứng minh logic backend an toàn.
- Một response không chứa marker không bác bỏ lỗ hổng khi stdout không được trả về.
- Một rule active scan có thể sinh nhiều request/payload, vì vậy **không bật tùy tiện trên chức năng gọi command/process**.

Với bài học này, **ưu tiên kiểm thử qua fake executor và môi trường lab tự kiểm soát**, dùng ZAP để quan sát luồng HTTP và xác thực, không dùng ZAP như một công cụ bắn payload hàng loạt để “chắc chắn có injection”.

### 8.2. Xây ma trận thử nghiệm không phá hoại

| Ca | Input/đường thử | Kỳ vọng | Bằng chứng nên lưu |
|---|---|---|---|
| A — giá trị bình thường | label=demo123 | App xử lý theo hợp đồng | Request/response và log fixture |
| B — input rỗng | label rỗng | Validation rõ ràng, không tạo tiến trình nếu không hợp lệ | Status, error schema |
| C — quá dài | Chuỗi dài hơn giới hạn đã công bố | Từ chối hợp lệ, không gây tải kéo dài | Unit assertion và status |
| D — ký tự đặc biệt | Chuỗi chứa ;, &, \| như **dữ liệu** | Không đổi cấu trúc lệnh trong fake executor | Danh sách argv đã ghi lại |
| E — marker vô hại | Marker chỉ dùng trong sandbox cô lập | Không được diễn giải thành command phụ trong bản đã sửa | Kết quả fixture và vệt process đã kiểm soát |
| F — vai trò không hợp lệ | ANON gọi API cần quyền | Không tới sink nếu không có quyền | Auth response, route và role |
| G — lỗi tiến trình giả | Runner mock trả nonzero | App xử lý lỗi có giới hạn, không lộ secret | Response đã che nhạy cảm |

**Dấu \| trong ô D là dữ liệu mẫu**, không phải yêu cầu gửi pipeline command tới một ứng dụng thật. Kiểm tra **có hướng dẫn và xác nhận trước**; một số hệ thống chống abuse có thể coi input này là đáng nghi, vì vậy cần dùng fixture/endpoint test dành riêng.

### 8.3. Nếu thật sự cần lab minh họa cú pháp shell

Chỉ thực hiện trên **máy/ứng dụng thử nghiệm cô lập do nhóm sở hữu**, được cấp phép cố ý chạy chương trình dễ lỗi và có thể khôi phục. Đảm bảo:

- Không chứa secret, thông tin thật, mount thư mục quan trọng hoặc credential sử dụng bên ngoài.
- Không có egress mạng ngoài; tiến trình chạy quyền tối thiểu, giới hạn CPU/RAM/time/process.
- Có stdout test để nhận biết marker và cơ chế tự dừng/khởi tạo lại.
- Giới hạn một vài input đã review, không fuzzing/active scan hàng loạt.
- Không thử các lệnh ghi/xóa, đọc tệp thật, network callback, vòng lặp hoặc chèn lệnh nền.

**Chỉ kết luận xác nhận injection** khi thấy bằng chứng ứng dụng đã diễn giải dữ liệu thành thao tác ngoài ý định trong môi trường thử và đã loại trừ nhầm lẫn do echo input, log, cache hoặc fixture. Nếu marker xuất hiện đơn thuần vì app **in lại input** thì chưa chứng minh đã thực thi command.

### 8.4. Test mù (blind) và giới hạn đạo đức

Một số command injection không trả stdout qua HTTP. Không nên tự chuyển ngay sang các kỹ thuật dựa trên làm chậm có chủ đích, kết nối tới host bên ngoài hoặc thao tác hệ thống để lấy bằng chứng. Những phép thử này có thể gây tăng tải, ảnh hưởng dịch vụ hoặc vượt phạm vi.

Thay vào đó:

1. Xem vệt SAST, luồng dữ liệu và điều kiện tới sink.
2. Dùng fake/stub executor có log được làm sạch để chứng minh argument/command string.
3. Đặt tracing hoặc test hook **được chủ hệ thống phê duyệt** ở môi trường cô lập.
4. Nếu chưa có điều kiện xác nhận runtime, ghi **UNCONFIRMED** hoặc **NEEDS_REVIEW** với lý do và owner.

Không bao giờ coi việc không thấy hiệu ứng trên HTTP là chứng cứ “không có lỗ hổng” khi chưa quan sát được tiến trình đích.

## 9. Chuẩn bị phạm vi và tiêu chí dừng

### 9.1. Hợp đồng kiểm thử trước khi gửi request

Một kế hoạch kiểm thử nên có:

| Mục | Ví dụ |
|---|---|
| Mục tiêu | Chứng minh input label không thay đổi shell syntax |
| Môi trường | Local lab hoặc staging riêng có fixture |
| Owner chấp thuận | Team phụ trách service và bảo mật |
| Origin | https://preview-staging.example.test |
| Endpoint/method | POST /api/preview ở bản dành cho test |
| Vai trò | TEST_MEMBER |
| Dữ liệu | Nhãn giả, marker không nhạy cảm |
| Số request tối đa | Một lượng nhỏ đã duyệt, ví dụ không quá 10 ca |
| Rate/concurrency | Đơn luồng, tốc độ thấp |
| Không được làm | Ghi/xóa tệp, gửi mạng ngoài, tải cao, truy cập tài liệu thực |
| Điều kiện dừng | Lỗi không dự kiến, 429/5xx lặp lại, mất phiên, owner yêu cầu |
| Bằng chứng | Request/response, fake argv, version, checksum fixture |

Không dùng danh sách trên như giấy phép tự động quét mọi host. **Sự cho phép phải gắn với hệ thống thực tế, phạm vi và mức tác động**, không chỉ với nội dung “lệnh an toàn”.

### 9.2. Bảo vệ tình trạng phiên và tài khoản

Khi API yêu cầu đăng nhập, trước phép thử hãy xác minh tài khoản qua một endpoint danh tính read-only phù hợp. Trong lượt test dài, token có thể hết hạn:

- **401 hoặc chuyển tới /login**: xác minh phiên trước khi kết luận endpoint đã kiểm thử.
- **403**: có thể do role, CSRF, policy hoặc WAF; không tiếp tục retry để vượt hạn chế.
- **200 HTML**: có thể là trang đăng nhập sau redirect, không phải response API.
- **429 hoặc 5xx**: giảm tốc/dừng theo ngân sách, không coi là bằng chứng command injection.

ZAP cần context/allowlist chính xác, chỉ số logged-in/logged-out tin cậy và session management đúng tài khoản. Không quét IdP ngoài phạm vi chỉ vì luồng login có redirect.

### 9.3. Timeout/retry phù hợp

Ngay cả một marker vô hại cũng không nên được thử bằng cách lặp request đến khi có response bất thường. Đặt timeout hợp lý theo baseline và có deadline toàn test. Không retry request có tác dụng phụ nếu chưa biết nó đã được server thực hiện chưa.

Nếu 429/503 trả Retry-After vượt cửa sổ kiểm thử còn lại, dừng và ghi **BLOCKED_THROTTLED**. Nếu app mất xác thực và không thể phục hồi trong phạm vi đã duyệt, ghi **BLOCKED_AUTH**. Nếu log không thu được, ghi **INCONCLUSIVE_EVIDENCE** thay vì suy diễn.

## 10. Phòng vệ ưu tiên: bỏ shell, tách argument, giảm quyền

### 10.1. Thứ tự lựa chọn

1. **Bỏ gọi OS command nếu có thư viện/API cùng chức năng.** Ví dụ tạo preview chuỗi bằng Java thay cho printf; dùng thư viện ZIP thay cho ghép lệnh shell để giải nén.
2. **Nếu bắt buộc gọi executable:** cố định đường dẫn executable và argument điều khiển, dùng ProcessBuilder với danh sách đối số riêng, không đi qua shell.
3. **Map input vào allowlist nghiệp vụ.** Ví dụ client chọn taskId thuộc tập EXPORT_PDF/EXPORT_CSV, server tự dựng argument tương ứng; không nhận tùy ý command line.
4. **Kiểm tra đầu vào đúng ngữ cảnh:** độ dài, enum, ký tự, đường dẫn, ID tài nguyên, quyền theo object/tenant và ranh giới filesystem.
5. **Bảo vệ executable:** quyền tiến trình tối thiểu, thư mục làm việc riêng, environment được kiểm soát, timeout, giới hạn output, CPU/RAM, network và xử lý lỗi.
6. **Test hồi quy:** dùng fake executor và integration sandbox để chứng minh dữ liệu không bị chuyển thành cú pháp shell.

**Escape/quote không nên là biện pháp ưu tiên.** Các shell khác nhau có quy tắc khác nhau; lỗi khi ghép nhiều lớp quote/encoding khiến phương án dễ sai. Nếu yêu cầu nghiệp vụ thật sự cần shell, phải xem đây là thiết kế nhạy cảm và chỉ dùng script/tác vụ cố định với đối số được kiểm soát chặt, không ghép chuỗi tùy ý từ user.

### 10.2. ProcessBuilder đúng cách không có nghĩa được bỏ validation

Ví dụ minh họa xử lý một tham số tìm kiếm qua grep trên hệ POSIX/Linux:

~~~java
String term = request.getParameter("term");
if (term == null || term.length() > 80) {
    throw new IllegalArgumentException("Invalid term");
}

Path fixedFile = Path.of("/srv/app/fixtures/demo.txt");

// grep, -F và -- là các giá trị do server chọn.
ProcessBuilder pb = new ProcessBuilder(
        "/usr/bin/grep", "-F", "--", term, fixedFile.toString());
Process process = pb.start();
~~~

Trong minh họa này:

- **Không có sh -c**; term là một argument riêng.
- **-F** yêu cầu grep xử lý term như chuỗi cố định thay vì regex.
- **--** là dấu kết thúc option **khi grep hỗ trợ**; nó giúp term không bị coi là flag.
- fixedFile được server chọn; user không thể tùy ý đổi đường dẫn trong snippet.

Ví dụ này **chưa hoàn thiện production**: cần giới hạn thời gian, xử lý stdout/stderr tránh deadlock, kiểm tra exit code, quyền truy cập tệp, độ dài output và environment. Nếu nghiệp vụ chỉ cần tìm text, có thể dùng API Java trực tiếp để loại bỏ phụ thuộc executable.

### 10.3. Phòng thủ nhiều lớp

| Lớp | Kiểm soát | Vai trò |
|---|---|---|
| Thiết kế | Không gọi shell từ request | Loại nguồn rủi ro chính |
| Xử lý input | Allowlist task/argument, parse đúng kiểu | Thu hẹp giá trị người dùng có thể điều khiển |
| Thực thi | Argument vector, executable fixed, option terminator nếu hỗ trợ | Tránh shell interpretation và option injection |
| Quyền | Non-root, không có secret/volume nhạy cảm | Giảm tác động nếu vẫn có lỗi |
| Runtime | Timeout, quota CPU/RAM, process limit, egress control | Giảm rủi ro mất tài nguyên và thực thi ngoài ý định |
| Quan sát | Log an toàn, telemetry, alert theo hành vi | Hỗ trợ phát hiện và điều tra |
| Kiểm thử | SAST source-to-sink, fake executor, DAST trong scope | Phát hiện hồi quy và chứng minh giới hạn |

Container hoặc sandbox **không sửa lỗi command injection**; chúng là lớp giảm tác động khi lỗi vẫn xảy ra. Cần kiểm soát quyền của tiến trình và filesystem thật, không mặc định container chạy quyền thấp hoặc không có egress.

## 11. Triage kết quả: xác nhận, false positive và chưa đủ bằng chứng

### 11.1. Ma trận phân loại

| Quan sát | Diễn giải hợp lý | Việc tiếp theo |
|---|---|---|
| SAST thấy ProcessBuilder("sh","-c",cmd) | Có sink shell cần review | Lần nguồn của cmd và guard; chưa kết luận injection |
| cmd là literal cố định, chỉ do server định nghĩa | Có thể FP đối với rule user-controlled injection | Lưu bằng chứng, kiểm tra đường config và builder |
| Input HTTP được nối trực tiếp vào command string | Có đường source-to-shell đáng lo ngại | Review scope và xác minh bằng fixture/mock, sửa thiết kế |
| Fake executor thấy input là một phần tử argv | Không thấy shell interpolation tại đường test đó | Kiểm tra option semantics và đường code khác |
| Marker chỉ xuất hiện trong HTML do app echo input | Không chứng minh shell thực thi marker | Tách nguồn output và kết quả runner |
| Lab cô lập ghi nhận tiến trình thực thi command ngoài dự kiến | Bằng chứng mạnh cho injection trong lab | Đối chiếu nguồn/phiên bản/impact, sửa và test lại |
| DAST gặp 403/429/timeout | Có thể lỗi quyền, quota hoặc mạng | Không mặc định là injection hay an toàn |
| Không thấy marker, thiếu log process | Chưa đủ bằng chứng để kết luận | Giữ INCONCLUSIVE, bổ sung test hook/fake executor |

### 11.2. False positive khác “không tái hiện được”

Một rule tìm **mọi lời gọi sh -c** có thể báo đúng ngay cả khi command cố định; nếu tổ chức yêu cầu review các lời gọi đó, đây không phải false positive của **rule chính sách**. Nhưng nếu finding khẳng định user có thể đổi cú pháp shell, phải chứng minh source và luồng dữ liệu.

**Không tái hiện được** có thể do:

- Client không đủ quyền gọi endpoint.
- Request bị WAF/proxy chặn trước khi tới backend.
- Input bị chuẩn hóa, nhưng đường khác vẫn có thể mang dữ liệu không tin cậy.
- Một nhánh chỉ chạy khi feature flag hoặc dữ liệu trạng thái đáp ứng điều kiện.
- Output của shell không được chuyển ra HTTP nên marker không quan sát được.
- Scanner tự theo redirect login và đọc nhầm response.

Chỉ đóng false positive khi có **bằng chứng phủ định đúng điều rule khẳng định**, không phải chỉ vì một payload không tạo hiệu ứng ở staging.

### 11.3. Một mẫu báo cáo kiểm chứng

~~~yaml
finding_id: SAST-CMD-EXAMPLE-01
module: DEVSECOPS_SAST_DAST
source_revision: "<COMMIT_SHA>"
environment: isolated-lab
rule_id: java-shell-command-string-review
entry_point: "POST /api/preview"
actor: TEST_MEMBER
source:
  field: "label"
  controlled_by: "test HTTP client"
sink:
  api: "ProcessBuilder(\"/bin/sh\", \"-c\", command)"
  role: "isolated low-privilege process"
evidence:
  source_review: "Input appended to command string"
  fake_executor: "Captured command string without executing"
  runtime: "Only approved inert fixture; no external systems"
classification: "REQUIRES_FIX"
recommended_fix: "Remove shell; use server-owned operation and argv"
limits: "Evidence does not establish production exploitability"
owner: "team-preview"
~~~

Đây là **ví dụ hồ sơ**, không phải báo cáo thật. Trong báo cáo thực tế cần ghi đường mã, commit, vai trò, bằng chứng request/response đã che secret, điều kiện quyền và các điểm chưa xác minh. Không lưu thông tin đăng nhập, stdout chứa dữ liệu nhạy cảm hoặc command line có credential trong CI artifact.

## 12. Đưa xác minh command injection vào CI/CD

### 12.1. Các lớp kiểm tra đề xuất

~~~mermaid
flowchart TD
    A[Pull request] --> B[SAST Semgrep / CodeQL]
    B --> C[Review source-to-shell và phép kiểm soát]
    C --> D[Unit test với fake executor]
    D --> E[Integration test trên sandbox cô lập]
    E --> F[Deploy staging có dữ liệu giả]
    F --> G[DAST hạn chế theo scope, role, rate]
    G --> H[Triage finding và so coverage]
    H --> I[Gate release theo chính sách]
~~~

Trong pipeline thực tế, nên tách **quy tắc phát hiện cấu trúc có shell** khỏi **quy tắc tìm đường taint từ HTTP tới shell**. Cả hai có thể hữu ích nhưng có tiêu chí thành công và false positive khác nhau.

### 12.2. Fixture dương và âm cho quy tắc

| Ca | Mã/hành vi | Kỳ vọng |
|---|---|---|
| Dương về cú pháp | ProcessBuilder("/bin/sh", "-c", command) | Rule shell review báo |
| Dương về dữ liệu | request field ghép vào command string | Taint rule phù hợp báo nếu mô hình theo được |
| Âm theo rule shell | ProcessBuilder("/usr/bin/printf", "%s", label) | Rule chỉ tìm sh -c không báo |
| Âm theo nguồn user | sh -c với command literal cố định | Có thể báo theo rule chính sách; rule injection nguồn user cần phân biệt |
| Wrapper qua helper | user input → service → shell wrapper | Kiểm tra giới hạn phân tích liên hàm |
| Option injection | User input ở argument riêng nhưng được tool hiểu là flag | Rule chỉ tìm shell có thể bỏ sót; cần kiểm thử riêng |

**Chạy lại fixture khi cập nhật rule**, không chỉ dựa vào việc YAML được chấp nhận. Dùng một tập dữ liệu có nhãn để đo precision/recall trong phạm vi được thử; không suy kết quả trên fixture là độ chính xác toàn repo.

### 12.3. Điều kiện gate phải phản ánh bằng chứng

Với một thay đổi mới có đường input HTTP ghép vào shell command mà không có kiểm soát phù hợp, nhóm có thể đặt chính sách chặn merge sau khi đã xác minh rule và phạm vi. Với một finding chưa rõ source hoặc thuộc mã cũ, cần quy trình triage, baseline và owner; không tự động tắt toàn bộ rule để “làm xanh CI”.

DAST chỉ nên chạy với **request và environment được duyệt**, rate thấp, timeout hợp lý và không gửi payload gây tác động. Nếu test không tới endpoint do mất xác thực hoặc bị 429, ghi **BLOCKED_AUTH/BLOCKED_THROTTLED**, không coi đó là PASS.

### 12.4. Đừng biến DAST thành thử tải hoặc khai thác ngoài phạm vi

Một số kỹ thuật chứng minh command injection có thể gây ra request chậm, tiến trình CPU cao hoặc gọi mạng ngoài. Những kỹ thuật này **không thuộc phép thử không phá hoại mặc định** trong bài. DAST có mục tiêu bảo mật cần ranh giới rõ; load testing, kiểm thử chịu lỗi và red-team có quy trình cấp phép riêng. Không tăng concurrency hoặc thử lặp vô hạn để ép xuất hiện dấu hiệu.

## 13. Bài thực hành: đánh giá endpoint tạo bản xem trước

**Bối cảnh:** Một ứng dụng Spring trong lab riêng có POST /api/preview nhận trường label. Lab không chứa dữ liệu thật, tiến trình có quyền hạn thấp, egress mạng bị chặn. Nhóm chỉ được thử các chuỗi vô hại hoặc fake executor; không được ghi/xóa file, gọi bên ngoài hoặc tăng tải.

### Nhiệm vụ A — Đọc đoạn mã dễ lỗi

~~~java
@PostMapping("/api/preview")
public void preview(@RequestBody PreviewRequest request)
        throws IOException {
    String command =
            "printf 'PREVIEW:%s\n' " + request.label();
    new ProcessBuilder("/bin/sh", "-c", command).start();
}
~~~

Hãy chỉ ra **source**, các phép biến đổi, **sink**, vai trò của -c và vì sao đây là **ứng viên command injection**. Phân biệt điều mã nguồn thể hiện với điều cần xác nhận ở runtime.

### Nhiệm vụ B — Viết bản sửa loại bỏ shell

Đề xuất phương án:

- Ưu tiên dựng chuỗi preview trực tiếp trong Java.
- Nếu phải dùng executable trong lab, dùng danh sách đối số cố định, tách label thành một argument riêng.
- Thêm giới hạn chiều dài, allowlist theo nghiệp vụ nếu phù hợp, deadline, quyền tiến trình và kiểm soát output.
- Đánh giá còn nguy cơ option injection hoặc xử lý đường dẫn không.

### Nhiệm vụ C — Thiết kế test an toàn

Xây tối thiểu năm ca:

1. Nhãn hợp lệ như demo123.
2. Nhãn rỗng.
3. Nhãn vượt giới hạn chiều dài.
4. Nhãn chứa dấu ký tự shell được kiểm tra **chỉ như dữ liệu** trong fake executor.
5. Ca kiểm thử bằng marker vô hại **chỉ trong lab được cấp phép**, nếu thật sự cần chứng minh diễn giải cú pháp.

Với mỗi ca, ghi **mục tiêu, input, bước quan sát, kỳ vọng, quyền thử và điều kiện dừng**. Không dùng dữ liệu production hoặc payload tạo tác động ngoài.

### Nhiệm vụ D — Đọc các kết quả không rõ ràng

| Quan sát trong lab | Bạn được kết luận gì? |
|---|---|
| 200 và response echo lại label | ? |
| 403 từ gateway | ? |
| 500 và không có command log | ? |
| Fake executor ghi ["printf", "%s", label] | ? |
| Marker xuất hiện trong log từ **tiến trình test** ngoài phần input echo | ? |

### Nhiệm vụ E — Viết kế hoạch SAST/DAST/CI

Cho biết rule Semgrep nào giúp tìm shell invocation, CodeQL/taint cần nối source/sink nào, fake executor cần assert điều gì và khi nào phải dừng DAST. Nêu các ca bị chặn bởi mất phiên hoặc timeout sẽ xuất hiện thế nào trong báo cáo coverage.

### Gợi ý đáp án

1. **A:** Source là request.label(); chuỗi command được ghép qua phép +, sink là ProcessBuilder chạy /bin/sh -c. Shell có thể diễn giải cú pháp do input đóng góp; cần xác minh endpoint thực sự gọi sink và tác nhân có thể gửi input theo chính sách.
2. **B:** Nếu chỉ tạo preview, dùng xử lý chuỗi Java là tốt nhất. Nếu cần tool, cố định executable, dùng argument vector tách label; validate và giảm quyền, kiểm soát timeout/output.
3. **C:** Ưu tiên fake executor, input giả và số ca nhỏ. Chỉ dùng marker lab khi có phê duyệt, cô lập và log được ý nghĩa; không chuyển sang lệnh ghi/xóa hoặc kết nối ngoài.
4. **D:** Echo không chứng minh thực thi; 403 chỉ cho thấy lớp chặn ở bối cảnh test; 500 không chỉ ra nguyên nhân; argv tách riêng là bằng chứng về đường gọi thử; marker từ tiến trình ngoài input echo có thể là bằng chứng mạnh hơn nhưng vẫn cần đối chiếu setup và phiên bản.
5. **E:** Rule cú pháp và taint có mục tiêu khác nhau; test ở CI cần khẳng định sink không nhận shell command từ input, giữ kết quả blocked/inconclusive riêng với passed, kiểm chứng role và phạm vi.

**Tiêu chí đạt:** Bài làm phân biệt shell injection với argument injection, tránh tuyên bố ProcessBuilder/Runtime.exec luôn dùng shell, có kế hoạch thử nghiệm không phá hoại với stop criteria, và có bằng chứng kiểm chứng đủ rõ để triage.

## 14. Checklist trước khi đóng finding command injection

- [ ] Đã xác định đúng source, người kiểm soát, role và đường dữ liệu tới sink.
- [ ] Đã phân biệt **shell command string** với **argument vector** và chương trình đích.
- [ ] Đã kiểm tra các wrapper, thư viện trung gian, đường runtime và feature flag.
- [ ] Đã xem allowlist/validation/sanitizer **theo đúng ngữ cảnh shell hoặc tool**.
- [ ] Không đánh đồng string escaping, trim(), độ dài hoặc blacklist một ký tự với an toàn toàn diện.
- [ ] Ưu tiên bỏ shell, chọn API chuyên biệt hoặc argv tách biệt và executable cố định.
- [ ] Đã xét option injection, path traversal, quyền filesystem, environment và egress.
- [ ] Có fake/stub executor hoặc unit test với dữ liệu vô hại trước DAST.
- [ ] Nếu cần test runtime, đã có môi trường cô lập, chủ sở hữu đồng ý và phạm vi rõ.
- [ ] Không sử dụng payload ghi/xóa file, truy cập bí mật, callback ngoài, vòng lặp tải hoặc tiến trình nền.
- [ ] Đã giới hạn request, concurrency, thời gian, timeout, retry và tiêu chí dừng.
- [ ] Đã kiểm tra session, role, response thực từ backend và loại trừ redirect/login/WAF.
- [ ] Đã phân biệt marker được echo với bằng chứng tiến trình thực sự chạy thao tác ngoài dự kiến.
- [ ] Những ca không đủ bằng chứng được ghi INCONCLUSIVE/BLOCKED, không tự đóng false positive.
- [ ] Bản sửa và test hồi quy có commit, phiên bản rule và dữ liệu fixture rõ ràng.
- [ ] Báo cáo đã che token, secret, dữ liệu cá nhân và output nhạy cảm.

## Tổng kết

**Command injection** là lỗi đưa dữ liệu không tin cậy vào nơi hệ thống **diễn giải cú pháp lệnh**, thường gặp khi ghép request input vào chuỗi chuyển tới shell. **Gọi process không mặc nhiên đồng nghĩa gọi shell**: cần phân biệt shell command string với argument vector và xem cả option injection. Trong DevSecOps, Semgrep/CodeQL giúp tìm đường source-to-sink, fake executor và integration test cô lập giúp xác minh không gây tác động, còn ZAP giúp quan sát HTTP ở môi trường được cấp phép. Không nên dùng các phép thử ghi/xóa, đọc bí mật, kết nối mạng ngoài hoặc tạo tải để tìm bằng chứng nếu mục tiêu là **kiểm thử không phá hoại**. Kết luận chỉ đáng tin khi có giả thuyết rõ, quyền thử được xác nhận, kiểm soát tác động, dữ liệu giả, bằng chứng tách biệt với input echo và test hồi quy được đưa vào CI/CD.
