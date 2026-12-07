# Phát hiện thực thi lệnh hệ điều hành từ dữ liệu đầu vào

## Mục tiêu bài học

Ứng dụng Java và Spring đôi khi cần gọi chương trình ngoài để chẩn đoán kết nối, chuyển đổi tài liệu, nén tệp hoặc khởi chạy tác vụ hệ thống. Nếu mã ứng dụng đưa dữ liệu từ HTTP request, message queue hay nguồn chưa tin cậy vào lời gọi thực thi lệnh mà không kiểm soát đúng cách, kẻ tấn công có thể ảnh hưởng đến lệnh hoặc đối số được thực thi. Đây là một trong những bối cảnh quan trọng cần dùng **SAST (Static Application Security Testing)** để truy vết mã trước khi triển khai.

Bài này thuộc chương **SAST Java và Spring** của module **DEVSECOPS_SAST_DAST**. Trọng tâm là nhận diện đường đi của dữ liệu từ điểm vào đến API thực thi tiến trình, đọc và xác minh kết quả từ **Semgrep** hoặc **CodeQL**, phân biệt cảnh báo thật với cảnh báo sai và đưa kiểm tra vào CI/CD. Khi cần đối chiếu hành vi chạy thực tế, có thể phối hợp kiểm thử DAST với **OWASP ZAP** trên môi trường được phép.

Sau bài học, bạn có thể:

- Nhận biết nguồn dữ liệu không tin cậy trong Spring MVC/REST và các thành phần xử lý bất đồng bộ.
- Phân biệt việc khởi chạy tiến trình với việc yêu cầu một **shell** diễn giải câu lệnh.
- Xác định source, đường truyền dữ liệu và sink trong mẫu command injection.
- Đọc ví dụ rule Semgrep và hiểu vai trò của truy vấn luồng dữ liệu CodeQL.
- Xác minh cảnh báo theo đường chạy, biện pháp bảo vệ và mức ảnh hưởng thực tế.
- Chọn biện pháp khắc phục an toàn hơn: API Java chuyên dụng, executable cố định, danh sách đối số và allowlist.
- Viết kiểm thử hồi quy, theo dõi kết quả quét và xử lý phát hiện trong CI/CD.

## 1. Command injection là gì?

**OS command injection** xảy ra khi dữ liệu không tin cậy có thể làm thay đổi ý nghĩa lệnh mà hệ điều hành hoặc trình thông dịch lệnh thực thi. Trường hợp phổ biến nhất là mã nối chuỗi đầu vào vào một câu lệnh rồi truyền chuỗi đó cho shell như **sh -c**, **bash -c** hoặc **cmd.exe /c**.

Ví dụ, dịch vụ dự định chạy một thao tác tra cứu DNS cho hostname do người dùng chọn. Nếu chương trình xây dựng câu lệnh shell bằng cách ghép trực tiếp chuỗi hostname, những ký tự có ý nghĩa đặc biệt với shell có thể khiến chương trình xử lý thêm thao tác ngoài dự định. Quyền của tiến trình Java lúc đó quyết định tác động tiềm năng: đọc tệp, gọi mạng, truy cập bí mật hay thay đổi dữ liệu.

Không phải mọi lời gọi tiến trình đều là lỗ hổng. Một lệnh cố định do hệ thống quyết định, chạy với quyền giới hạn và không sử dụng đầu vào không tin cậy có mức rủi ro khác với câu lệnh tạo từ tham số HTTP.

**Phân biệt hai lớp vấn đề:**

| Vấn đề | Mô tả | Ví dụ ngữ cảnh |
| --- | --- | --- |
| **Shell command injection** | Dữ liệu trở thành một phần cú pháp mà shell diễn giải | Ghép hostname vào chuỗi truyền cho sh -c |
| **Argument/option injection** | Dữ liệu trở thành đối số của chương trình nhưng bị chương trình hiểu thành tùy chọn hoặc tác vụ không mong muốn | Truyền giá trị bắt đầu bằng dấu trừ cho CLI có nhiều tùy chọn |
| **Lạm dụng chức năng dù không injection** | Mã gọi đúng chương trình nhưng cho phép người dùng kích hoạt thao tác nhạy cảm tùy ý | Endpoint quản trị cho khởi chạy tác vụ ngoài quyền |

Truyền đối số dưới dạng mảng riêng biệt giúp loại bỏ một lớp diễn giải của shell, nhưng **không tự động loại bỏ option injection, lỗi phân quyền hay lạm dụng chức năng**. Điều kiện rủi ro phải được đánh giá theo executable và ngữ cảnh thực thi.

## 2. Tìm đường đi từ đầu vào đến lệnh hệ điều hành

Phân tích SAST theo luồng dữ liệu thường dựa trên ba khái niệm chính:

1. **Source:** nơi dữ liệu có thể do bên ngoài quyết định.
2. **Propagation:** các bước dữ liệu được gán, nối, định dạng hoặc chuyển qua hàm.
3. **Sink:** API hoặc thao tác nhạy cảm sử dụng dữ liệu đó.

### 2.1. Những source thường gặp trong Spring

| Nguồn | Ví dụ | Điều cần nhớ |
| --- | --- | --- |
| Tham số URL | Tham số gắn với **@RequestParam** | Giá trị do client kiểm soát trừ khi đã được giới hạn bằng quy tắc phù hợp |
| Biến trên đường dẫn | **@PathVariable** | URL có thể mang dữ liệu tác động đến lệnh |
| HTTP header hoặc cookie | **@RequestHeader**, HttpServletRequest | Header nội bộ cũng có thể bị giả mạo nếu gateway chưa xác thực |
| JSON/form body | **@RequestBody**, DTO, multipart | Validation trên DTO không mặc nhiên bảo vệ shell |
| Truy cập Servlet API | request.getParameter(), request.getHeader() | Cần theo dõi dữ liệu qua controller và service |
| Message queue, webhook, job | Payload hoặc event từ nguồn ngoài | Không thể mặc định tin cậy chỉ vì chạy ngoài HTTP controller |
| Database, tệp và cache | Giá trị được đọc từ nguồn lưu trữ | Dữ liệu có thể đã bị nhiễm từ yêu cầu trước đó (*second-order injection*) |

**@Validated**, **@Valid**, ràng buộc độ dài hay kiểu dữ liệu giúp hạn chế đầu vào nhưng không bảo đảm an toàn cho mọi ngữ cảnh. Ví dụ, chuỗi hợp lệ theo định dạng tùy ý vẫn có thể chứa ký tự điều khiển shell nếu dùng trực tiếp trong câu lệnh.

### 2.2. Những sink cần lưu ý trong Java

| Sink/cách gọi | Có tự chạy shell không? | Rủi ro cần kiểm tra |
| --- | --- | --- |
| **Runtime.getRuntime().exec(String)** | **Không mặc định**; Java tách chuỗi thành các token để gọi tiến trình | Input điều khiển chương trình hoặc đối số; có thể nguy hiểm nếu executable là shell hoặc CLI diễn giải tùy chọn |
| **Runtime.getRuntime().exec(String[])** | Không tự chạy shell; mảng chỉ rõ executable/đối số | Input có thể điều khiển tên executable hoặc option; có thể gọi shell một cách tường minh |
| **new ProcessBuilder(...).start()** | Không tự chạy shell; chạy executable được cấu hình | Nếu command là sh/bash/cmd và chứa đầu vào, shell sẽ diễn giải; cũng cần kiểm tra đối số của CLI |
| **ProcessBuilder.command(...)** | Thiết lập hoặc sửa danh sách lệnh trước khi start | Dữ liệu có thể được ghép sau khi tạo builder; phải theo dõi toàn bộ chuỗi thao tác |
| Thư viện wrapper gọi tiến trình ngoài | Tùy thư viện | Có thể ẩn Runtime/ProcessBuilder ở bên trong |

Đây là điểm dễ hiểu sai khi đọc kết quả scanner: **Runtime.exec(String) không tương đương tự động chạy sh -c**. Chỉ thấy dữ liệu nối với chuỗi truyền cho Runtime.exec chưa đủ kết luận shell metacharacter được thực thi. Tuy nhiên, có thể vẫn tồn tại **argument injection**, chọn executable trái phép hoặc rủi ro khác.

### 2.3. Sơ đồ luồng dữ liệu

~~~mermaid
flowchart LR
    A["HTTP request / queue / dữ liệu lưu trữ"] --> B["Controller hoặc message handler"]
    B --> C["Service / helper / String.format / nối chuỗi"]
    C --> D{"Có kiểm soát đúng ngữ cảnh?"}
    D -->|Chưa hoặc không đủ| E["Runtime.exec / ProcessBuilder / wrapper"]
    D -->|Đúng và đầy đủ| F["Đường đi được giới hạn"]
    E --> G{"Có gọi shell hoặc CLI nhạy cảm?"}
    G -->|Có| H["Phát hiện cần triage"]
    G -->|Không rõ| I["Xác minh thực tế API và đối số"]
~~~

Đôi khi source và sink ở các lớp khác nhau: Controller chỉ nhận tham số, Service ghép lệnh, Helper gọi ProcessBuilder. Vì vậy đọc một dòng mã đơn lẻ hiếm khi đủ để xác định rủi ro.

## 3. Ví dụ Spring REST Controller có nguy cơ

Xét một endpoint chẩn đoán DNS trong hệ thống thử nghiệm. Đoạn mã sau **cố ý chứa thiết kế không an toàn để minh họa; không triển khai vào hệ thống thực tế**.

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import java.io.IOException;

@RestController
@RequestMapping("/diagnostics")
class UnsafeDnsController {

    @GetMapping("/lookup")
    String lookup(HttpServletRequest request) throws IOException {
        // SOURCE: tham số do client gửi
        String host = request.getParameter("host");

        // PROPAGATION: nối input vào cú pháp lệnh
        String command = "nslookup " + host;

        // SINK: gọi shell; shell diễn giải nội dung command
        new ProcessBuilder("sh", "-c", command).start();
        return "started";
    }
}
~~~

Trong đoạn mã:

1. **Source:** request.getParameter("host") đưa dữ liệu HTTP vào Java.
2. **Propagation:** toán tử nối chuỗi tạo biến command.
3. **Sink:** new ProcessBuilder("sh", "-c", command).start() chỉ định shell và truyền câu lệnh vào tham số -c.
4. **Biện pháp bảo vệ:** không có kiểm tra hostname, allowlist hoặc giới hạn quyền trước sink.
5. **Tác động:** nếu endpoint truy cập được và lệnh chạy dưới quyền dịch vụ, dữ liệu ngoài có thể ảnh hưởng đến việc shell thực thi.

Ví dụ dữ liệu có dấu phân tách lệnh như một hostname kèm chuỗi **; echo audit-marker** có thể làm shell hiểu thêm một lệnh khác ngoài tra cứu DNS. Đây chỉ là minh họa vô hại để hiểu **ranh giới diễn giải**, không phải lý do để thử payload trên hệ thống không được phép.

Một biến thể dùng Spring binding thay cho Servlet API cũng cần được xem xét:

~~~java
@GetMapping("/lookup2")
String lookup2(@RequestParam String host) throws IOException {
    String command = "nslookup " + host;
    new ProcessBuilder("sh", "-c", command).start();
    return "started";
}
~~~

Đối với SAST, hai trường hợp có **nguồn dữ liệu khác nhau về cú pháp**: trường hợp thứ nhất gọi getParameter, trường hợp thứ hai nhận trực tiếp biến đã được Spring bind từ @RequestParam. Quy tắc chỉ mô hình hóa getParameter có thể **bỏ sót** trường hợp Spring binding nếu không bổ sung nguồn tương ứng.

### Có thể có rủi ro ngay cả khi không gọi shell

~~~java
String host = request.getParameter("host");
new ProcessBuilder("/usr/bin/some-tool", host).start();
~~~

Mảng đối số tách biệt ngăn shell diễn giải ký tự đặc biệt, nhưng nếu **some-tool** có các tùy chọn nguy hiểm và host được phép bắt đầu bằng ký tự điều khiển option, đầu vào vẫn có thể thay đổi hành vi chương trình. Ngoài ra, việc cho phép gọi một công cụ hệ thống từ API công khai có thể tạo rủi ro lạm dụng tài nguyên. Phải hiểu cách chương trình nhận đối số trước khi kết luận đã an toàn.

## 4. Các dấu hiệu cần tìm khi review mã Java

Hãy tìm các lời gọi **Runtime.exec**, **ProcessBuilder**, **ProcessBuilder.command** và lớp helper bọc những API này. Tìm ngược tới các nguồn đầu vào và điều kiện gọi.

| Dấu hiệu | Rủi ro sơ bộ | Câu hỏi xác minh |
| --- | --- | --- |
| new ProcessBuilder("sh", "-c", userValue) | Cao nếu userValue không tin cậy | Có đường từ HTTP/body/queue tới biến đó không? |
| new ProcessBuilder("cmd.exe", "/c", command) | Shell Windows diễn giải chuỗi | command đến từ đâu và có giới hạn không? |
| Runtime.exec(new String[]{"sh", "-c", command}) | Tương tự gọi shell tường minh | Có validation đúng không? Có tránh input lẫn lệnh không? |
| Runtime.exec(commandString) | Không mặc định qua shell | Chương trình thực tế là gì? Có rủi ro chọn executable/option không? |
| ProcessBuilder("/usr/bin/tool", userArg) | Không qua shell | userArg có thể trở thành cờ CLI nguy hiểm hay đường dẫn ngoài phạm vi không? |
| ProcessBuilder trong service/hàm tiện ích | Dễ mất dấu nguồn | Controller nào gọi? Có nhiều đầu vào hoặc nhiều consumer không? |
| Mã gọi shell với chuỗi cố định | Có thể là chính sách không khuyến khích | Có bao giờ chuỗi được sửa theo dữ liệu người dùng không? Quyền chạy ra sao? |

Lời gọi gián tiếp qua Java reflection, plugin, thư viện bên ngoài hoặc mã sinh tự động có thể làm SAST bỏ sót. Không nên coi tìm kiếm theo tên hàm là toàn bộ chương trình đánh giá bảo mật.

## 5. Phát hiện bằng Semgrep: quy tắc cấu trúc và quy tắc luồng dữ liệu

**Semgrep** có thể tìm mẫu cú pháp nguy hiểm và, trong các tính năng/ngôn ngữ được hỗ trợ, phân tích luồng dữ liệu không tin cậy. Nên bắt đầu bằng rule cấu trúc để định vị các lời gọi shell, sau đó dùng taint analysis và review để phân biệt mức rủi ro.

### 5.1. Quy tắc cấu trúc: tìm lời gọi shell tường minh

Ví dụ YAML minh họa:

~~~yaml
rules:
  - id: demo.java.processbuilder-shell-invocation
    languages: [java]
    severity: WARNING
    message: >-
      Phát hiện ProcessBuilder gọi shell bằng tham số -c.
      Kiểm tra nguồn dữ liệu câu lệnh; tránh ghép input không tin cậy
      và ưu tiên API Java hoặc danh sách đối số không qua shell.
    pattern-either:
      - pattern: new ProcessBuilder("sh", "-c", ...)
      - pattern: new ProcessBuilder("bash", "-c", ...)
    metadata:
      category: security
      confidence: MEDIUM
      cwe:
        - "CWE-78: Improper Neutralization of Special Elements used in an OS Command"
~~~

Rule này có thể cảnh báo cả lệnh hoàn toàn cố định vì chỉ kiểm tra **cách gọi ProcessBuilder**. Đây là hành vi có chủ đích của rule: xác định code path cần review. Nó không chứng minh có dữ liệu từ client. Mức severity và confidence là lựa chọn minh họa, cần hiệu chỉnh theo codebase và chính sách nhóm.

Những trường hợp có thể bỏ sót: **Runtime.exec**, executable shell được lưu trong biến, alias/wrapper, cấu hình lệnh thông qua method command(), hoặc cú pháp platform khác. Nên ghi các giới hạn ấy trong tài liệu rule.

### 5.2. Quy tắc taint minh họa source → sink

Ví dụ dưới đây tập trung vào nguồn **Servlet request.getParameter(...)** và sink truyền chuỗi làm câu lệnh cho shell:

~~~yaml
rules:
  - id: demo.java.servlet-param-to-shell
    languages: [java]
    mode: taint
    severity: ERROR
    message: >-
      Dữ liệu từ request.getParameter có thể đi vào câu lệnh shell.
      Kiểm tra đường dữ liệu, xác thực và tính khả thi của lời gọi.
    pattern-sources:
      - pattern: $REQ.getParameter(...)
    pattern-sinks:
      - pattern: new ProcessBuilder("sh", "-c", $COMMAND)
      - pattern: new ProcessBuilder("bash", "-c", $COMMAND)
    metadata:
      category: security
      cwe: ["CWE-78"]
~~~

Ý nghĩa: engine cố tìm dữ liệu do getParameter trả về đi qua các bước gán/nối chuỗi đến đối số command truyền cho shell. Rule dùng mẫu source khá rộng: **mọi lời gọi getParameter** có dạng phù hợp có thể được xem là nguồn, không chỉ HttpServletRequest. Trong dự án thật cần ràng buộc kiểu và bổ sung source/sink chính xác để giảm cảnh báo sai và bỏ sót.

**Giới hạn quan trọng:** rule này **chưa mô hình hóa tham số gắn @RequestParam, @PathVariable, @RequestBody**, nhiều đường propagation và wrapper riêng của ứng dụng. Cũng chưa mô hình hóa sanitize hợp lệ. Vì vậy nó là một ví dụ học tập để đọc cấu trúc rule, không phải bộ kiểm soát command injection hoàn chỉnh. Cần chạy kiểm thử rule và đối chiếu phiên bản Semgrep đang sử dụng trước khi dùng làm cổng chặn CI.

### 5.3. Phân biệt mẫu khớp và lỗ hổng

| Mã nguồn | Rule cấu trúc | Rule taint mẫu | Diễn giải |
| --- | --- | --- | --- |
| ProcessBuilder("sh", "-c", "echo ready") | Có | Không, nếu không có source không tin cậy | Lệnh cố định; review chính sách vẫn có ích |
| ProcessBuilder("sh", "-c", "nslookup " + request.getParameter("host")) | Có | Có thể có | Source tới shell sink, ưu tiên xác minh |
| ProcessBuilder("sh", "-c", "nslookup " + host) với @RequestParam | Có | Có thể không | Taint rule mẫu chưa mô hình hóa Spring binding |
| ProcessBuilder("/usr/bin/nslookup", host) | Không | Không với sink mẫu | Chưa chắc an toàn; vẫn phải kiểm tra argument/option injection |
| Runtime.exec(new String[]{"sh", "-c", command}) | Không | Không với rule đã viết | Điểm mù cần rule bổ sung |

Mục tiêu là **hiểu logic phát hiện**, không lấy kết quả của hai rule minh họa làm chuẩn tuyệt đối cho mọi dự án.

## 6. Phát hiện bằng CodeQL: phân tích đường đi và ngữ cảnh

**CodeQL** sử dụng database được trích xuất từ mã nguồn cùng các thư viện và truy vấn QL để tìm các điều kiện rủi ro. Với chủ đề này, người làm SAST nên dùng các truy vấn bảo mật Java liên quan đến **command injection** có trong bộ truy vấn phù hợp với phiên bản CodeQL của dự án, sau đó xem đường dữ liệu mà công cụ cung cấp.

Quy trình điển hình:

1. Xác minh repository, commit, module Java và cách tạo database CodeQL (chế độ trích xuất/build tùy ngôn ngữ và phiên bản).
2. Chọn bộ truy vấn bảo mật Java có phạm vi phù hợp; xác nhận truy vấn thực sự được chạy.
3. Xem **source**, các bước **dataflow**, **sink** và vị trí mã trong SARIF/báo cáo.
4. Đối chiếu framework Spring đang dùng: tham số controller, DTO, HTTP client, service, queue handler.
5. Kiểm tra liệu đường dataflow có khả thi trong cấu hình runtime, biện pháp xác thực/ủy quyền có liên quan và input có thể tác động tới câu lệnh hay không.
6. Thêm bằng chứng hoặc test để xác minh; không kết luận chỉ từ nhãn severity.

Một đường dataflow đi từ **@RequestParam** tới **ProcessBuilder** sẽ có giá trị khác với phát hiện đơn thuần rằng lớp có gọi ProcessBuilder. Tuy vậy, đường dữ liệu SAST vẫn là **mô hình của code**, có thể thiếu kiến thức về cấu hình runtime, validation ngoài luồng hoặc wrapper đặc thù. Phải đọc báo cáo và source, không coi công cụ đã chứng minh mọi điều kiện khai thác.

### SAST có thể bỏ sót những gì?

- Tham số từ framework mới hoặc annotation do dự án tự định nghĩa mà rule chưa mô hình hóa.
- Source đi qua lớp wrapper, mapper, DTO hoặc hàng đợi mà engine không theo được.
- Tên executable/lệnh được lấy từ cấu hình runtime hoặc plugin.
- Code được tải động hoặc source không được build/trích xuất vào database.
- Lỗi phụ thuộc shell, OS, environment variable hoặc cấu hình deployment.

Khi phát hiện quan trọng nhưng SAST không cung cấp đủ bằng chứng, bổ sung **code review, kiểm thử đơn vị, kiểm thử tích hợp có kiểm soát** và DAST tại môi trường được phép. Đó là cách kết hợp kiểm thử tĩnh và động phù hợp mục tiêu DevSecOps.

## 7. Cách triage một cảnh báo command injection

Giả sử báo cáo có các trường:

~~~text
Tool      : Semgrep / CodeQL
Rule      : java-command-injection (minh họa)
File      : src/main/java/example/DiagnosticsService.java
Source    : input từ request
Sink      : ProcessBuilder ... start()
Severity  : High (giá trị minh họa)
Commit    : abc123
~~~

Hãy xác minh từng giả định trước khi chọn trạng thái:

| Bước | Cần làm | Câu hỏi quyết định |
| --- | --- | --- |
| **1. Xác nhận bản quét** | Kiểm tra commit, nhánh, module, phiên bản rule và build | Finding có thuộc mã hiện hành không? |
| **2. Xác nhận source** | Tìm controller, binding hoặc nguồn dữ liệu trước đó | Client/đối tác có thể quyết định dữ liệu không? |
| **3. Xác nhận propagation** | Lần qua service, helper, StringBuilder, String.format | Dữ liệu có giữ nguyên hoặc làm thay đổi câu lệnh không? |
| **4. Xác nhận sink** | Xem Runtime.exec, ProcessBuilder, shell/CLI thực tế | Shell có được gọi tường minh không? |
| **5. Xem biện pháp bảo vệ** | Kiểm tra allowlist, mô hình đối số, chính sách quyền | Biện pháp có bảo vệ đúng loại sink và mọi đường đi không? |
| **6. Đánh giá khả năng tiếp cận** | Xem mapping endpoint, authz, mạng, đường chạy | Kẻ tấn công có điều kiện nào để tiếp cận? |
| **7. Đánh giá tác động** | Xem user chạy process, container, secret, filesystem, network | Nếu điều khiển lệnh/đối số thì hậu quả thực tế là gì? |
| **8. Tái kiểm tra** | Sửa mã, bổ sung test và chạy lại đúng rule | Nguyên nhân gốc đã mất hay chỉ làm scanner im lặng? |

**Mức ưu tiên** nên xét khả năng khai thác, endpoint có công khai không, yêu cầu xác thực, đặc quyền tiến trình, bí mật truy cập được và tác động kinh doanh. Độ nghiêm trọng do công cụ báo chỉ là điểm bắt đầu.

### Tình huống triage: ba kết luận khác nhau

**Tình huống A — Có rủi ro thật:** Spring nhận tham số công khai, nối vào chuỗi đưa cho sh -c, không có giới hạn hợp lệ. Đây là trường hợp cần sửa khẩn theo mức độ phơi lộ và đặc quyền tiến trình.

**Tình huống B — Khớp mẫu nhưng không chứng minh injection:** ProcessBuilder chỉ chạy sh -c với câu lệnh cố định ở một job nội bộ. Rule cấu trúc báo đúng lời gọi shell, nhưng chưa có đường dữ liệu không tin cậy. Có thể hạ ưu tiên, thay API để giảm rủi ro hoặc ghi nhận chính xác đây là phát hiện theo chính sách sử dụng shell, không phải command injection đã xác nhận.

**Tình huống C — Chưa rõ:** Một wrapper nhận chuỗi từ database rồi gọi CLI nhưng chưa biết ai ghi dữ liệu vào database. Trạng thái phù hợp là **Needs information**, tiếp tục truy vết khả năng đầu vào đã bị nhiễm từ quy trình trước đó.

**False positive** cần lý do và bằng chứng cụ thể theo định nghĩa của rule. Với một rule chỉ phát hiện có shell invocation, lời gọi shell cố định vẫn là **match đúng** dù chưa có lỗ hổng injection. Không gắn nhãn false positive chỉ để tránh xử lý; nếu rule có tên “command injection” nhưng điều kiện quá rộng, nên điều chỉnh mục tiêu và thông điệp của rule.

## 8. Cách sửa tốt nhất: tránh gọi lệnh hệ điều hành

Nếu mục tiêu là thao tác mà Java hoặc thư viện đáng tin cậy đã hỗ trợ, hãy dùng API tương ứng. Điều này loại bỏ lớp diễn giải lệnh và thường dễ kiểm thử hơn.

| Nhu cầu | Thay thế nên cân nhắc |
| --- | --- |
| Tra cứu DNS | **java.net.InetAddress**, DNS client library phù hợp |
| Tạo, đọc, liệt kê tệp | **java.nio.file.Files** và **Path** |
| Nén/giải nén ZIP | **java.util.zip** hoặc thư viện ZIP phù hợp |
| Gửi HTTP request | **java.net.http.HttpClient** hoặc HTTP client đã được quản lý |
| Xử lý ảnh/tài liệu | Thư viện được đánh giá an toàn thay vì gọi CLI qua shell |
| Chạy tác vụ ứng dụng | Service API, job queue hoặc thư viện thay cho lệnh hệ điều hành |

### Sửa ví dụ DNS bằng API Java

Thay vì nhận một hostname bất kỳ và ghép vào lệnh, ví dụ sau chỉ chấp nhận hostname từ một tập **được phê duyệt** và tra cứu bằng API Java. Đây vẫn là chức năng cần xác thực, phân quyền và giới hạn tần suất phù hợp.

~~~java
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.util.Arrays;
import java.util.List;
import java.util.Set;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
class SafeDnsController {
    private static final Set<String> APPROVED_HOSTS = Set.of(
        "staging-api.internal.example",
        "staging-worker.internal.example"
    );

    @GetMapping("/diagnostics/dns")
    ResponseEntity<List<String>> lookup(@RequestParam String host)
            throws UnknownHostException {
        if (!APPROVED_HOSTS.contains(host)) {
            return ResponseEntity.badRequest().build();
        }

        List<String> addresses = Arrays.stream(InetAddress.getAllByName(host))
            .map(InetAddress::getHostAddress)
            .toList(); // Java 16+

        return ResponseEntity.ok(addresses);
    }
}
~~~

**Giải thích:** không có Runtime.exec hoặc ProcessBuilder; tên host chỉ được lấy từ allowlist và dùng trong API DNS của Java. Danh sách hostname trong ví dụ là giả định. Trong hệ thống thực, nên giới hạn quyền truy cập endpoint quản trị, timeout/caching/rate limit, tính nhạy cảm của kết quả DNS và điều kiện vận hành. Ngay cả khi không có command injection, cho phép DNS lookup tùy ý có thể gây rủi ro **SSRF/DNS probing** hoặc lộ thông tin nếu không kiểm soát.

Việc dùng **InetAddress** loại bỏ đường tới shell, nhưng không chứng minh mọi khía cạnh bảo mật của chức năng đã được xử lý. Vẫn cần review quyền, đầu vào, môi trường và quyền truy cập dữ liệu.

## 9. Nếu bắt buộc phải gọi chương trình ngoài

Trong một số hệ thống cần gọi công cụ CLI do nhà cung cấp hỗ trợ. Khi đó, ưu tiên thiết kế theo các nguyên tắc sau:

1. **Cố định đường dẫn executable** được cài đặt và kiểm soát; không để client quyết định tên chương trình.
2. **Không gọi shell** trừ khi có yêu cầu kỹ thuật bắt buộc đã được đánh giá.
3. **Truyền riêng từng đối số** bằng ProcessBuilder(List<String>) hoặc varargs; không ghép thành chuỗi shell.
4. **Giới hạn dữ liệu bằng allowlist theo nghiệp vụ** (ví dụ tập hostname được phép, enum thao tác), không dựa hoàn toàn vào escaping.
5. **Hiểu option của CLI**: dữ liệu trông như cờ có thể thay đổi hành vi; dùng dấu **--** chấm dứt option khi chương trình hỗ trợ hoặc ràng buộc input chặt hơn.
6. **Chạy với quyền tối thiểu**: user hệ điều hành, container, filesystem, network và môi trường không có secret thừa.
7. **Thiết lập timeout và thu hồi tiến trình**; không tạo process vô hạn.
8. **Xử lý stdout/stderr an toàn**: tránh deadlock do pipe đầy, không log bí mật hoặc phản hồi nhạy cảm.
9. **Giới hạn đồng thời và tài nguyên** để tránh một API tạo hàng loạt tiến trình làm kiệt sức hệ thống.
10. **Không coi validation chung là sanitizer cho shell**: các quy tắc escaping khác nhau giữa sh, bash, cmd.exe, PowerShell và từng CLI.

### Ví dụ ProcessBuilder dùng danh sách đối số đã kiểm soát

Ví dụ sau giả định ứng dụng chạy trên hệ điều hành có chương trình tại **/usr/bin/nslookup** và đã kiểm tra đường dẫn này trong môi trường. Đoạn mã không phải giải pháp cho mọi OS hoặc mọi CLI.

~~~java
import java.io.IOException;
import java.util.Set;
import java.util.concurrent.TimeUnit;

final class ApprovedDnsProcess {
    private static final Set<String> HOSTS = Set.of(
        "staging-api.internal.example",
        "staging-worker.internal.example"
    );

    static int lookup(String host) throws IOException, InterruptedException {
        if (!HOSTS.contains(host)) {
            throw new IllegalArgumentException("Host is not approved");
        }

        Process process = new ProcessBuilder("/usr/bin/nslookup", host)
            .redirectOutput(ProcessBuilder.Redirect.DISCARD)
            .redirectError(ProcessBuilder.Redirect.DISCARD)
            .start();

        if (!process.waitFor(3, TimeUnit.SECONDS)) {
            process.destroyForcibly();
            process.waitFor();
            throw new IllegalStateException("Diagnostic timeout");
        }
        return process.exitValue();
    }
}
~~~

Ở đây executable cố định; host lấy từ allowlist; tham số được truyền riêng, **không qua sh -c**; stdout/stderr được loại bỏ để tránh pipe bị đầy và có timeout. **ProcessBuilder.Redirect.DISCARD** cần Java 9 trở lên. Trong ứng dụng thật, vẫn cần giới hạn số process đồng thời, quyền hệ điều hành, xử lý khi kill không hoàn tất, kiểm soát thông tin đầu ra và test đúng runtime.

**Không thay các kiểm soát trên bằng cách chỉ “lọc ký tự ;”**. Một CLI có thể nguy hiểm thông qua tùy chọn, encoding, dấu xuống dòng hoặc cách giải mã dữ liệu, dù không có dấu chấm phẩy. Hãy dùng allowlist có ý nghĩa nghiệp vụ và tránh shell.

## 10. Viết kiểm thử hồi quy trước khi đóng finding

Một bản sửa đúng phải chứng minh cả **hành vi hợp lệ vẫn hoạt động** và **dữ liệu trái phép không đi tới sink nguy hiểm**.

### 10.1. Unit test cho chính sách đầu vào

Có thể tách điều kiện cho phép hostname thành một hàm đơn giản để kiểm thử độc lập, không cần gọi chương trình hệ điều hành:

~~~java
import java.util.Set;

final class HostPolicy {
    private static final Set<String> ALLOWED = Set.of(
        "staging-api.internal.example",
        "staging-worker.internal.example"
    );

    static String requireApproved(String host) {
        if (!ALLOWED.contains(host)) {
            throw new IllegalArgumentException("Unapproved host");
        }
        return host;
    }
}
~~~

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class HostPolicyTest {
    @Test
    void acceptsConfiguredHost() {
        assertEquals(
            "staging-api.internal.example",
            HostPolicy.requireApproved("staging-api.internal.example")
        );
    }

    @Test
    void rejectsUnapprovedValues() {
        assertThrows(IllegalArgumentException.class,
            () -> HostPolicy.requireApproved("other.example"));
        assertThrows(IllegalArgumentException.class,
            () -> HostPolicy.requireApproved("staging-api.internal.example; echo test"));
    }
}
~~~

Các test minh họa **không thực thi payload**; chỉ xác minh chính sách không cho phép input ngoài danh sách. Nếu ứng dụng bắt buộc gọi process, bổ sung test qua interface có thể mock để xác minh **argv**, đường executable, timeout và việc không có shell; test integration trên môi trường cô lập với quyền giới hạn.

### 10.2. Kiểm thử SAST và kiểm thử hành vi

| Loại kiểm thử | Mục đích | Bằng chứng mong đợi |
| --- | --- | --- |
| Rule test Semgrep | Quy tắc khớp mẫu nguy hiểm và không khớp mẫu hợp lệ | Positive, negative và boundary case |
| Chạy CodeQL/Semgrep trên commit đã sửa | Xác minh đường dữ liệu tới sink nguy hiểm đã bị loại bỏ | Report tương ứng commit mới, không còn cùng nguyên nhân gốc |
| Unit test | Xác minh allowlist và xử lý dữ liệu ngoài phạm vi | Test pass, không sinh process không mong muốn |
| Integration test có kiểm soát | Xác minh controller/service trả kết quả đúng, xử lý timeout/quyền | Log đã khử bí mật, môi trường và tài khoản thử |
| DAST/ZAP trên staging được phép | Kiểm tra endpoint thực thi và sự khác biệt runtime | Bằng chứng hành vi, phạm vi và kết quả tái kiểm tra |

Nếu scanner ngừng báo chỉ vì đã đổi tên phương thức hoặc bỏ qua đường dẫn tệp, **chưa chắc nguyên nhân gốc được sửa**. Phải xem lại đường từ input đến API nguy hiểm.

## 11. Đưa quy tắc vào CI/CD và theo dõi kết quả

Nên phát hiện sớm qua pull request và quét toàn bộ theo lịch hoặc sau merge.

~~~mermaid
flowchart LR
    A["Pull request Java/Spring"] --> B["Semgrep: pattern và taint"]
    A --> C["CodeQL: phân tích database và dataflow"]
    B --> D["Gộp finding theo nguyên nhân"]
    C --> D
    D --> E["Dev/AppSec xác minh source → sink"]
    E --> F{"Lỗ hổng hợp lệ?"}
    F -->|Có| G["Sửa, test, review"]
    G --> A
    F -->|Không / thiếu dữ liệu| H["Ghi lý do, bằng chứng, chủ sở hữu"]
    H --> I["Theo dõi ngoại lệ và độ phủ"]
~~~

| Thời điểm | Công việc | Nhóm chịu trách nhiệm |
| --- | --- | --- |
| Khi mở/cập nhật PR | Chạy rule Java/Spring, báo phát hiện mới ở mã được thay đổi | Dev, Platform CI |
| Sau merge hoặc theo lịch | Quét toàn module, kiểm tra bỏ sót build và đường dữ liệu liên tệp | Platform, AppSec |
| Sau triage High/Critical | Ưu tiên bản sửa, test hồi quy và xác nhận phù hợp policy | Dev, AppSec |
| Khi thay framework/tool | Rà source/sink model, rule set và test của rule | AppSec, chủ nhóm Java |
| Trước phát hành | Xem finding đã xác nhận, ngoại lệ có hạn và độ phủ kiểm tra | Chủ phát hành, chủ sở hữu rủi ro |

Đầu ra tối thiểu cho một finding nên có: **tool, phiên bản rule, rule ID, repository/commit, đường dẫn source và sink, severity ban đầu, bằng chứng, owner, quyết định triage và cách tái kiểm tra**. Không lưu nguyên access token, cookie hoặc thông tin bí mật vào báo cáo CI/ticket.

### Chặn hay chỉ cảnh báo?

Một chính sách có thể **chặn PR khi xuất hiện phát hiện mới đã xác minh có đường dữ liệu không tin cậy tới shell sink**, đồng thời cho phép cảnh báo mẫu shell cố định ở mức review. Chính sách cần nêu cụ thể mức độ, điều kiện xác minh, phạm vi code và quy trình ngoại lệ. Không có ngưỡng chung cho mọi tổ chức.

Không nên coi tình trạng job SAST thất bại do lỗi tạo database, thiếu quyền, parse error hay timeout là “pass bảo mật”. Báo rõ **scan incomplete** và phần code chưa được phân tích.

## 12. Phối hợp SAST với kiểm thử DAST an toàn

Semgrep và CodeQL có thể tìm luồng source → shell sink trước khi có ứng dụng chạy. ZAP kiểm tra hành vi HTTP của ứng dụng ở môi trường đã triển khai. Tuy nhiên, **DAST không tự động nhận biết nội bộ chương trình đã gọi shell hay chưa**; một endpoint trả 200 OK không chứng minh an toàn.

Khi cần kiểm chứng bằng thử nghiệm động:

- Chỉ sử dụng môi trường staging/test cô lập và hệ thống mà tổ chức có quyền kiểm thử.
- Dùng dữ liệu thử không gây tác động, tài khoản ít quyền, ngân sách request và giới hạn đồng thời.
- Tránh kích hoạt lệnh phá hủy, lệnh ghi dữ liệu thật hoặc tương tác với hệ thống của bên thứ ba ngoài phạm vi.
- Kiểm tra dấu hiệu bị chặn đầu vào thông qua kiểm thử hành vi an toàn; đối chiếu log đã ẩn dữ liệu nhạy cảm và review source.
- Không dựa vào một lần active scan không có finding để kết luận command injection đã được khắc phục.
- Nếu có dấu hiệu ảnh hưởng dữ liệu hoặc hệ thống, dừng kiểm thử và chuyển đúng quy trình ứng cứu.

DAST giúp xác minh đường chạy và mức phơi lộ, trong khi SAST giúp tìm nguyên nhân trong mã. Hai kỹ thuật bổ sung cho nhau khi được khoanh vùng và ghi nhận độ phủ rõ ràng.

## 13. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Cho rằng Runtime.exec(String) tự chạy shell | Kết luận sai đường khai thác | Xác minh executable, cách Java tách token và việc có gọi shell tường minh |
| Cho rằng ProcessBuilder với argv luôn an toàn | Bỏ sót option injection hoặc lạm dụng CLI | Kiểm tra tài liệu của executable, allowlist và quyền process |
| Chỉ quét tên hàm exec | Bỏ sót ProcessBuilder, wrapper và luồng liên lớp | Kết hợp pattern, dataflow, review và kiểm thử |
| Chỉ mô hình hóa getParameter làm source | Bỏ sót @RequestParam/@RequestBody và queue | Bổ sung source của Spring và ứng dụng theo framework |
| Tin rằng @Valid hoặc escaping chung đã đủ | Đầu vào vẫn ảnh hưởng cú pháp lệnh | Loại bỏ shell, allowlist nghiệp vụ, đối số tách biệt |
| Suppress finding chỉ vì endpoint có xác thực | Giấu đường khai thác qua tài khoản bị chiếm/đặc quyền thấp | Đánh giá authz, phân quyền và mức ảnh hưởng thực tế |
| Chỉ xóa cảnh báo SAST, không kiểm thử hành vi | Lỗi còn ở wrapper hoặc đường chạy khác | Bổ sung test hồi quy và tái kiểm tra toàn luồng |
| Bỏ qua quyền process/container | Đánh giá thiếu tác động | Kiểm tra user, filesystem, network và quyền tiếp cận secret |

## 14. Bài tập phân tích và lời giải

Cho ba đoạn mã Java giả định:

~~~java
// A: Đầu vào request được ghép vào câu lệnh shell.
void a(String hostFromRequest) throws IOException {
    new ProcessBuilder("sh", "-c", "nslookup " + hostFromRequest).start();
}

// B: Không gọi shell, nhưng nhận đối số chưa được kiểm soát.
void b(String userArg) throws IOException {
    new ProcessBuilder("/usr/bin/some-tool", userArg).start();
}

// C: Chỉ gọi chương trình với danh sách đối số cố định.
void c() throws IOException {
    new ProcessBuilder("/usr/bin/id", "-u").start();
}
~~~

**Câu hỏi:**

1. Đoạn nào có dấu hiệu shell command injection rõ nhất?
2. Đoạn nào vẫn cần phân tích option injection, dù không qua shell?
3. Đoạn nào không có đầu vào không tin cậy trong ví dụ nhưng vẫn có thể bị rule cấu trúc báo?
4. Bạn cần thêm bằng chứng nào trước khi xác nhận mức rủi ro và đóng ticket?
5. Hãy đề xuất một cách sửa cho đoạn A nếu mục tiêu thực tế là tra cứu DNS.

**Lời giải tham khảo:**

| Mẫu | Đánh giá | Hướng xử lý |
| --- | --- | --- |
| **A** | Có đường vào dữ liệu chưa tin cậy → chuỗi shell; nguy cơ command injection rõ | Thay bằng InetAddress hoặc thư viện DNS phù hợp; hạn chế host, quyền và tần suất |
| **B** | Không có diễn giải shell nhưng vẫn có rủi ro tùy chọn CLI hoặc chức năng ngoài ý muốn | Đọc đặc tả CLI, xác định allowlist, sử dụng kết thúc option nếu hỗ trợ và kiểm soát executable |
| **C** | Không có input bên ngoài trong đoạn mã; chưa thấy injection theo luồng dữ liệu | Có thể vẫn review chính sách gọi process, quyền và tác động vận hành |

Để kết luận, cần biết **nguồn của hostFromRequest/userArg**, endpoint có truy cập được không, chương trình chạy dưới quyền nào, giá trị nào được cho phép, quá trình build/deploy có dùng đúng mã đang xét không và phép kiểm thử đã tái hiện trên phạm vi được phê duyệt chưa.

## 15. Checklist trước khi đóng phát hiện

- [ ] Đã kiểm tra đúng commit, module Java/Spring, đường source và sink.
- [ ] Đã phân biệt gọi tiến trình trực tiếp với gọi shell tường minh.
- [ ] Đã xét cả command injection, argument/option injection và lạm dụng chức năng.
- [ ] Đã xác nhận khả năng đầu vào tác động đến câu lệnh trong đường chạy thực tế.
- [ ] Đã kiểm tra validation/allowlist, quyền endpoint và quyền process.
- [ ] Nếu sửa, đã ưu tiên API Java chuyên dụng; nếu cần CLI, dùng executable cố định và danh sách đối số.
- [ ] Có timeout, giới hạn tài nguyên, xử lý kết quả và log an toàn khi gọi tiến trình.
- [ ] Có test positive/negative, kiểm thử hồi quy và kết quả SAST trên commit đã sửa.
- [ ] Finding còn mở, false positive hoặc ngoại lệ được ghi bằng chứng, chủ sở hữu và hạn rà soát.
- [ ] Không đánh dấu kết quả hoàn tất khi scanner chưa phân tích đủ mã hoặc bị lỗi.

## Ghi nhớ

Để phát hiện rủi ro thực thi lệnh hệ điều hành trong Java/Spring, hãy lần theo **dữ liệu đầu vào → biến đổi → API tạo tiến trình**, kiểm tra xem chương trình có gọi **shell** hay không và đầu vào có thể làm đổi lệnh/đối số đến mức nào. Semgrep giúp phát hiện mẫu nguy hiểm và một số luồng dữ liệu theo cấu hình; CodeQL giúp phân tích nguồn–đích trên database mã. Cách sửa tốt nhất thường là bỏ nhu cầu gọi lệnh hệ điều hành, dùng API Java phù hợp. Nếu không tránh được CLI, cần danh sách đối số tách biệt, allowlist, executable cố định và quyền tối thiểu. Luôn xác minh kết quả SAST cùng mã thực, kiểm thử hồi quy và độ phủ CI/CD.
