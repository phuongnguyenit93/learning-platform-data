# Định dạng text, XML, HTML, JSON và khả năng hỗ trợ của từng công cụ

Trong chương **Báo cáo và CI** thuộc mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, kết quả phân tích tĩnh Java cần được **trình bày, lưu, so sánh và chuyển cho những hệ thống khác**. Một cảnh báo liên quan `NullPointerException`, resource leak hoặc dữ liệu không tin cậy đi đến SQL sink có thể được hiển thị bằng văn bản terminal, ghi thành XML, xuất thành HTML để người đọc xem hoặc đưa vào JSON cho CI tự động xử lý.

Điểm cốt lõi: **định dạng tệp không đồng nghĩa lược đồ dữ liệu hoặc chất lượng phân tích**. Hai công cụ cùng xuất XML chưa chắc một parser đọc được cả hai. Hai công cụ cùng xuất JSON có thể dùng những tên field, mức severity và quy tắc vị trí khác nhau. Một báo cáo HTML đẹp không tự làm đường data-flow khả thi, và một file báo cáo không tồn tại không có nghĩa phần mềm không có lỗi.

Bài học này giải thích cách chọn định dạng theo **mục đích và bên tiêu thụ**, đánh giá khả năng xuất báo cáo của những công cụ Java thường gặp, thiết kế bộ chuẩn hóa findings trong IDE/build/CI và kiểm tra false positive, baseline, suppression, đường dẫn, mã hóa, độ hoàn tất. Những ví dụ đầu ra của công cụ được đánh dấu **minh họa**; cờ và tính năng cụ thể phải được xác minh theo **phiên bản của công cụ và plugin đang dùng**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **console diagnostics**, **report files**, **exit status** và **quality-gate decision**.
2. So sánh ưu/nhược điểm của **plain text, XML, HTML, JSON** theo nhu cầu người đọc và machine processing.
3. Mô tả một finding gồm rule ID, message, severity, location, trace, fingerprint và metadata của một lần phân tích.
4. Giải thích vì sao hai báo cáo cùng là XML/JSON vẫn cần **adapter/schema validation** trước khi gộp.
5. Nhận biết **SARIF** là định dạng JSON chuẩn hóa dành cho báo cáo kết quả phân tích tĩnh, khác JSON tùy biến.
6. Xem xét mức hỗ trợ báo cáo của **javac, Checkstyle, PMD, SpotBugs và Error Prone** mà không tự giả định các cờ CLI giống nhau.
7. Tạo pipeline thu thập và chuẩn hóa findings, đối chiếu baseline, xử lý suppression và áp quality gate.
8. Tránh kết luận sai khi report bị thiếu, scanner timeout, artifact chưa được phân tích hoặc vị trí source khác bytecode.
9. Hiểu các vấn đề an toàn khi parse XML và trình bày HTML từ nội dung không tin cậy.
10. Thực hành một ví dụ Java 11 tạo ra cùng một tập findings ở nhiều định dạng và thiết kế các ca kiểm thử định dạng.

## 2. Một lần phân tích có nhiều đầu ra

| Đầu ra | Công dụng | Không nên suy ra |
|---|---|---|
| **Console text** | Developer đọc ngay trong terminal, IDE hoặc log CI | Văn bản đủ schema để parse máy |
| **XML/JSON report** | Hệ thống parse, lưu và tính thống kê | File hợp lệ đồng nghĩa scan hoàn tất |
| **HTML report** | Người đọc xem bảng, liên kết, chi tiết cảnh báo | HTML là nguồn dữ liệu thích hợp cho gate |
| **Process exit code** | Pipeline biết tool kết thúc thành công/thất bại theo quy ước | Exit code 0 đồng nghĩa 0 findings |
| **Quality gate PASS/FAIL** | Chính sách cho phép hoặc chặn một thay đổi | PASS nghĩa code an toàn tuyệt đối |
| **Trace/proof artifact** | Hỗ trợ xác minh một đường lỗi hoặc tính chất | Một abstract trace đã là runtime exploit |

Ví dụ một scanner có thể tìm được 12 warnings và xuất XML thành công, nhưng trả exit code khác 0 vì policy cấu hình fail-on-violation. Tool khác có thể báo warnings và trả exit code 0 để build vẫn tiếp tục. Điều đó phụ thuộc **tool và flags**, không có một quy luật chung.

### 2.1. Một đường dữ liệu cần báo cáo

~~~text
Source: HttpServletRequest.getParameter("name")
  -> Controller.handle(name)
  -> Service.search(raw)
  -> SQL concatenation
Sink: Statement.executeQuery(sql)
~~~

Một báo cáo có ích nên cho biết rule đang kiểm tra điều gì, điểm nguồn và điểm sử dụng nhạy cảm ở đâu, có những bước truyền nào, liệu đường đi đã được xác minh khả thi chưa và những giới hạn phân tích nào còn tồn tại. **Text/XML/HTML/JSON không tự quyết định độ chính xác của các cạnh CFG, call graph hoặc data-flow.**

## 3. Mô hình finding trước khi chọn định dạng

Một finding logic minh họa:

~~~text
Tool: ExampleAnalyzer
Version: 1.x
Rule: JAVA_NULL_DEREF
Severity: WARNING
Message: Possible null dereference
Location: src/main/java/com/demo/OrderService.java
Line: 42
Column: 18
Symbol: com.demo.OrderService.process
Confidence: POTENTIAL
Fingerprint: tool-specific-fingerprint
Trace: optional
Triage state: OPEN (if managed)
~~~

Các trường thường gặp:

- **Tool và version:** để biết bộ rule và cách tạo output.
- **Rule ID:** danh tính quy tắc, khác thông điệp tự do.
- **Message:** giải thích vấn đề ở vị trí cụ thể.
- **Severity/priority:** mức độ công cụ hoặc tổ chức đánh giá.
- **Confidence:** nếu có, chỉ mức tin cậy, không nhất thiết là severity.
- **Location:** file, line/column, class/method hoặc bytecode offset.
- **Related locations/code flows:** vị trí nguồn, sink, chuỗi truyền dữ liệu.
- **Fingerprint:** dữ liệu nhận diện finding qua các lần quét, độ ổn định tùy công cụ.
- **State:** false positive, open, accepted, suppressed, baseline-matched; có thể do nền tảng quản lý thay vì scanner sinh.

**Không phải mọi tool đều cung cấp mọi field.** Một compiler warning có thể chỉ có file:line:message; một security analyzer có thể đưa nhiều code-flow locations và các nhãn source/sink.

### 3.1. Metadata cấp lần quét

Một báo cáo CI đáng tin còn cần:

~~~text
Scan ID and source commit
Tool and rule configuration versions
Input type: Java source, AST, class files or JAR
JDK version and target bytecode version
Modules and source sets scanned
Excluded and suppressed scopes
Artifact version / digest when available
Execution status: complete, incomplete, failed, skipped
Baseline reference and policy thresholds
~~~

Nếu không có dữ liệu trên, hai lần quét có thể nhìn “giống nhau” nhưng thực ra một lần chỉ kiểm tra module `web`, lần kia kiểm tra cả `web` và `persistence`.

## 4. Plain text: ưu tiên phản hồi nhanh cho con người

Một text report giả định:

~~~text
src/main/java/com/demo/OrderService.java:42:18
  WARNING JAVA_NULL_DEREF: Possible null dereference

src/main/java/com/demo/AccountRepository.java:31:13
  ERROR POSSIBLE_SQL_INJECTION: User input reaches SQL text
~~~

Ưu điểm:

- Dễ đọc trong terminal, pull request và CI console.
- Phù hợp lỗi cục bộ hoặc báo cáo ngắn.
- Không cần renderer bên ngoài.
- Thân thiện với compiler diagnostics và phản hồi tức thời.

Hạn chế:

- Không có chuẩn chung về dấu phân cách, multiline messages, trường severity.
- Regex parser dễ nhầm đường dẫn Windows như `C:\work\src\Order.java` có dấu hai chấm.
- Dấu màu ANSI, log interleaving hoặc truncation có thể làm hỏng parsing.
- Khó mô tả đầy đủ multi-location, multiple traces và method summaries.
- Chỉ có text thường không đủ để so baseline bằng finding fingerprints.

**Khi text là đầu ra duy nhất**, có thể dùng adapter dựa vào format đã được tool tài liệu hóa, nhưng phải xử lý thay đổi version và lỗi parsing. Không nên lấy một regex tùy ý làm nguồn dữ liệu tin cậy cho quality gate bảo mật.

## 5. XML: cấu trúc phân cấp và lược đồ riêng

Ví dụ XML do một analyzer giả định xuất ra:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<analysis tool="ExampleAnalyzer">
  <finding rule="JAVA_NULL_DEREF" severity="warning">
    <location file="src/main/java/com/demo/OrderService.java"
              line="42" column="18"/>
    <message>Possible null dereference</message>
  </finding>
</analysis>
~~~

Ưu điểm:

- Biểu diễn phân cấp các results, files, locations.
- Có các XML parsers chuẩn; có thể dùng XSD nếu có schema.
- Hỗ trợ chuyển đổi XSLT khi có stylesheet tương ứng.
- Nhiều công cụ Java và plugins trong hệ sinh thái build hỗ trợ một hoặc nhiều kiểu báo cáo XML.

Giới hạn:

- **XML của Checkstyle không giống XML của PMD/SpotBugs/JUnit.**
- Namespace, attributes và tên elements khác nhau.
- Một file well-formed không đảm bảo đúng schema.
- Escape phải đúng cho `&`, `<` và dấu nháy trong attributes.
- XML từ nguồn ngoài cần phòng tránh XXE, entity expansion và các vấn đề parser security.

### 5.1. XML là cú pháp, không phải hợp đồng semantic

Một mẫu Checkstyle-like XML minh họa:

~~~xml
<checkstyle version="example">
  <file name="src/main/java/com/demo/OrderService.java">
    <error line="42" column="18"
           severity="warning"
           message="Example rule violation"
           source="example.MyCheck"/>
  </file>
</checkstyle>
~~~

Trong khi JUnit-style XML thường chứa `testsuite`, `testcase`, `failure` để biểu diễn **kết quả kiểm thử**, không phải findings của static analyzer theo nghĩa chung.

Không được đổi tên file XML phân tích tĩnh thành `junit.xml` và giả định CI sẽ hiểu đúng nội dung. Nếu CI chỉ đọc JUnit reports, một converter cần ánh xạ có chủ đích, đồng thời công bố rằng đây là **findings được trình bày như test results**, không phải các unit tests đã được chạy.

### 5.2. Chuyển XML sang JSON không phục hồi dữ liệu bị bỏ

Nếu XML chỉ có rule, line và message nhưng không chứa source-to-sink trace, bước chuyển định dạng sang JSON không thể tự tái tạo trace chính xác. **Chuyển định dạng không phải phân tích lại chương trình.**

## 6. HTML: báo cáo để review, không phải mặc định cho parser

Một HTML report rút gọn:

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Static Analysis Report</title>
</head>
<body>
  <h1>Static Analysis Report</h1>
  <table>
    <thead>
      <tr><th>Rule</th><th>Location</th><th>Message</th></tr>
    </thead>
    <tbody>
      <tr>
        <td>JAVA_NULL_DEREF</td>
        <td>OrderService.java:42</td>
        <td>Possible null dereference</td>
      </tr>
    </tbody>
  </table>
</body>
</html>
~~~

Ưu điểm:

- Nhóm findings theo rule, severity, file, module.
- Dễ xem trên trình duyệt và đính kèm build artifacts.
- Có thể có source navigation, tables, charts và link tài liệu rule.
- Giúp reviewer không phải đọc XML/JSON thô.

Hạn chế:

- DOM/CSS và cấu trúc HTML thay đổi theo template/plugin.
- Scraping HTML để tạo CI gate dễ vỡ và mất metadata.
- HTML có thể chỉ là **renderer của XML/JSON**, không phải output gốc.
- Nếu biến thông điệp hoặc đường dẫn từ code thành HTML không escape, có thể tạo **HTML/script injection** trong report viewer.
- Một trang trống do renderer lỗi không chứng minh không có findings.

### 6.1. Escaping và nội dung không tin cậy

Giả sử message của scanner chứa đoạn source:

~~~text
Unexpected token: <script>alert("x")</script>
~~~

Nếu trình tạo HTML chèn chuỗi này trực tiếp vào text node, browser có thể diễn giải nó thành markup. Phải escape dữ liệu theo ngữ cảnh: HTML text, attribute, URL, JavaScript hay CSS. Khi render report không tin cậy, nên ưu tiên viewer có chính sách bảo vệ và hạn chế active content.

## 7. JSON: thuận tiện cho tích hợp máy

Ví dụ JSON **không thuộc chuẩn tool cụ thể**:

~~~json
{
  "tool": "ExampleAnalyzer",
  "version": "1.x",
  "findings": [
    {
      "ruleId": "JAVA_NULL_DEREF",
      "level": "warning",
      "message": "Possible null dereference",
      "location": {
        "uri": "src/main/java/com/demo/OrderService.java",
        "line": 42,
        "column": 18
      }
    }
  ]
}
~~~

Ưu điểm:

- Có kiểu object, array, number, boolean, null.
- Dễ parse trong Java, Python, JavaScript và các service pipelines.
- Phù hợp đưa lên REST APIs, dashboards hoặc kho findings.
- Thuận tiện cho machine filtering và baseline matching khi schema rõ.

Giới hạn:

- **Không có schema findings ngầm định cho mọi JSON.**
- Tool A có thể dùng `results`, tool B dùng `issues`, tool C dùng `runs[].results`.
- Severity có thể là string, integer hoặc tool-specific enum.
- Line numbers có thể vắng mặt với bytecode-based tool.
- Không được cắt string JSON bằng regex để phân tích tin cậy.
- Escaping của quotes, backslashes và control characters phải chính xác.

### 7.1. JSON và NDJSON không giống nhau

Một file JSON thông thường có thể chứa **một object** với mảng `findings`. NDJSON/JSON Lines thường ghi **mỗi dòng là một JSON value**, dùng cho streaming, nhưng toàn bộ nhiều dòng độc lập không là một JSON document đơn. Tool phải thực sự hỗ trợ định dạng tương ứng; không được tự coi một file đuôi `.json` là NDJSON.

### 7.2. UTF-8 và giá trị null

Thông điệp tiếng Việt phải được ghi/đọc nhất quán bằng UTF-8. Trong JSON, `null` là giá trị đặc biệt, khác chuỗi `"null"`; số `42` cũng khác chuỗi `"42"`. Một adapter phải kiểm tra type, không ép mọi field thành text rồi hy vọng consumer hiểu.

## 8. SARIF: JSON có lược đồ dành cho phân tích tĩnh

**SARIF (Static Analysis Results Interchange Format)** là tiêu chuẩn trao đổi kết quả phân tích tĩnh dựa trên JSON. SARIF 2.1.0 thường được dùng trong các hệ thống tích hợp mã nguồn, nhưng phải xác minh **producer và consumer thực sự hỗ trợ phiên bản/subset nào**.

Ví dụ cấu trúc SARIF rút gọn, mang tính học thuật:

~~~json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleAnalyzer",
          "rules": [
            {
              "id": "JAVA_NULL_DEREF",
              "shortDescription": {
                "text": "Possible null dereference"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "JAVA_NULL_DEREF",
          "level": "warning",
          "message": {"text": "Possible null dereference"},
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/com/demo/OrderService.java"
                },
                "region": {
                  "startLine": 42,
                  "startColumn": 18
                }
              }
            }
          ]
        }
      ]
    }
  ]
}
~~~

SARIF có cấu trúc quy định cho tool metadata, rules, results, locations và, khi được producer cung cấp, code flows, fixes, fingerprints hoặc suppressions. **Nó không chứng minh finding đúng**, cũng không bảo đảm mọi nền tảng hiển thị đầy đủ mọi trường.

| Khía cạnh | Generic JSON | SARIF |
|---|---|---|
| Schema | Định nghĩa riêng | Theo tiêu chuẩn phiên bản |
| Rules và tool metadata | Tùy tool | Có cấu trúc quy định |
| Code flows | Phải tự thiết kế | Có schema biểu diễn |
| Khả năng trao đổi | Cần adapter giữa các schema | Tốt hơn nếu hai phía tuân chuẩn |
| Chứng minh tính đúng đắn | Không | Cũng không |
| Hỗ trợ nền tảng | Tùy tích hợp | Vẫn cần kiểm tra subset importer |

Chỉ đổi đuôi file thành `.sarif` không biến JSON bất kỳ thành SARIF hợp lệ.
## 9. Ma trận lựa chọn định dạng theo mục tiêu

| Nhu cầu | Định dạng thường hợp lý | Lý do và điều kiện |
|---|---|---|
| Xem lỗi ngay khi sửa file | Text hoặc IDE diagnostics | Phản hồi nhanh, dễ đọc |
| Lưu report để đọc thủ công | HTML | Liên kết, nhóm rule, trình bày tốt |
| Tích hợp CI hiện có chỉ hỗ trợ XML một schema | XML đúng schema consumer | Không chỉ đổi tên file |
| Gửi finding qua REST API | JSON theo schema đã thống nhất | Dễ kiểm tra fields, type, version |
| Nhập vào hệ thống hỗ trợ SARIF | SARIF version được hỗ trợ | Có cấu trúc findings chuẩn hóa |
| Tạo dashboard từ nhiều tools | XML/JSON/SARIF + adapters | Chuẩn hóa trước khi tổng hợp |
| Đối chiếu baseline | JSON/SARIF/structured report có identity | Cần rule ID, location, fingerprint ổn định |
| Lưu chứng cứ source-to-sink | Structured format hỗ trợ multi-location/flow | Tránh mất steps khi xuất report |
| Chỉ gửi log làm bằng chứng | Text + execution metadata | Không thích hợp làm nguồn dữ liệu chính nếu có output cấu trúc |
| Điều tra bug bytecode chỉ có offset | Structured report có class/method/bytecode location | Không tự tạo source line |
| Gửi email/tóm tắt cho nhóm | Text hoặc HTML sinh từ normalized findings | Không làm mất báo cáo gốc |
| Compliance/audit | Report gốc + normalized data + scan metadata | Cần truy vết công cụ/phạm vi/trạng thái |

**Không có thứ tự chất lượng cố định kiểu HTML hơn XML hơn text.** Một report HTML chi tiết có thể hữu ích hơn JSON nghèo dữ liệu để người review, nhưng JSON có schema rõ thường tốt hơn cho máy tính. Chọn theo **consumer, properties, mức chi tiết và sự hỗ trợ thực của reporter**.

## 10. Công cụ Java hỗ trợ những định dạng nào?

Các công cụ liên quan có kiến trúc khác nhau: trình biên dịch, AST linter, static bug finder dựa trên bytecode hoặc analyzer tích hợp compiler. Vì thế **khả năng xuất report không thể suy ra chỉ từ tên công cụ**.

Bảng sau mô tả **những hướng đầu ra thường gặp**, không cam kết mọi ô là tính năng trực tiếp ở mọi phiên bản:

| Công cụ / họ tích hợp | Nguồn phân tích thường gặp | Kênh báo cáo cần xem | Cẩn trọng |
|---|---|---|---|
| **javac / `-Xlint`** | Java source và compiler semantic phases | Diagnostic text/stdout-stderr hoặc compiler APIs | Không mặc định có native XML/HTML/JSON/SARIF CLI exporter |
| **Checkstyle** | Java source, cấu trúc/code conventions | Plain/XML reporters; thêm lựa chọn tùy phiên bản và wrappers | HTML có thể do build plugin hoặc chuyển đổi từ XML |
| **PMD** | Source-based rule analysis; khả năng thay đổi theo ngôn ngữ/phiên bản | Reporters text/XML/HTML/JSON và các định dạng khác tùy phiên bản | Kiểm tra renderer names và schema của đúng bản PMD |
| **SpotBugs** | Java bytecode/class hierarchy | Text/console, XML, HTML và các tích hợp build; những định dạng khác tùy plugin/version | Cần class files/JAR, không đồng nhất mọi reporter với core CLI |
| **Error Prone** | `javac` AST, types và compiler integration | Compiler diagnostics, build/IDE integrations | Nếu cần JSON/XML/SARIF, kiểm tra giải pháp export/conversion được tích hợp |
| **Nền tảng tổng hợp** | Kết quả từ nhiều scanners | Web UI, API, structured reports tùy sản phẩm | UI không bảo đảm export native có cùng schema |
| **Security/taint analyzers** | Source, bytecode hoặc hybrid | Text/XML/JSON/SARIF tùy sản phẩm | Không mặc định trace, fingerprints và suppressions được export đủ |

Một tool có thể hỗ trợ HTML qua **Gradle/Maven plugin** dù bản command-line gốc không có cùng cờ HTML. Ngược lại, một plugin có thể chỉ hỗ trợ XML trong khi CLI engine cung cấp thêm định dạng khác.

### 10.1. Quy trình xác minh thay vì đoán cờ

1. Ghi chính xác **tool name, version và plugin version**.
2. Phân biệt **engine**, **CLI wrapper**, **Maven/Gradle plugin** và **dashboard**.
3. Xem tài liệu reporter/output của đúng version; chạy help nếu được phép.
4. Xác minh những output thực sự được tạo trong lần chạy local/CI.
5. Mở một finding mẫu, kiểm tra rule ID, location, message, trace và encoding.
6. Xem reporter có tạo file khi **0 findings** không.
7. Kiểm tra exit behavior khi có violations, parse failure, compilation failure hoặc timeout.
8. Chỉ sau đó mới tạo mapping sang CI consumer.

Bài học không dùng một lệnh “`--format json`” chung cho tất cả tools vì **các lệnh và tên formatter không thống nhất**.

## 11. `javac` và compiler diagnostics

`javac` thực hiện kiểm tra ngữ nghĩa Java và có các nhóm cảnh báo thông qua `-Xlint`. Ví dụ:

~~~java
import java.util.ArrayList;
import java.util.List;

final class RawTypeDemo {
    static List rawList() {
        List values = new ArrayList();
        values.add("value");
        return values;
    }
}
~~~

Một lệnh minh họa hợp lệ với JDK hỗ trợ tùy chọn:

~~~bash
javac -Xlint:rawtypes -Xlint:unchecked RawTypeDemo.java
~~~

Dạng diagnostic thường dễ đọc như:

~~~text
RawTypeDemo.java:5: warning: [rawtypes] found raw type: List
...
~~~

Dòng trên **chỉ minh họa cách trình bày**, không bảo đảm nguyên văn mọi JDK. Compiler có thể in nhiều diagnostics và phụ thuộc cấu trúc source.

### 11.1. Đừng nhầm console compiler với report structured

Những lựa chọn có thể cân nhắc:

- Lưu console diagnostics làm build log để developer tra cứu;
- Tích hợp compiler APIs trong một công cụ viết riêng, chẳng hạn `javax.tools.JavaCompiler` / diagnostic listener ở môi trường phù hợp;
- Dùng adapter được kiểm thử để xuất định dạng cấu trúc;
- Dùng plugin của build system có hỗ trợ chuẩn hóa diagnostics.

**Không được khẳng định `javac -Xlint` tự tạo JSON hoặc SARIF chỉ vì CI muốn upload SARIF.** Nếu dùng converter, cần ghi tool tạo finding và công cụ chuyển đổi, tránh mất rule ID và locations.

### 11.2. Compiler errors khác static-analysis findings

Nếu `javac` báo lỗi cú pháp/type, compilation có thể thất bại, nên các bước bytecode scan trên class mới không có input đầy đủ. Báo cáo phải ghi:

~~~text
Compiler: FAILED
Source-based rules: COMPLETED (if independently executed)
Bytecode analysis: BLOCKED_MISSING_INPUT
Overall: INCOMPLETE
~~~

Không ghi một file findings rỗng rồi cho CI PASS như thể toàn bộ chương trình đã được phân tích.

## 12. Checkstyle: source rules và output qua reporter

Checkstyle thường được sử dụng để kiểm tra quy tắc cấu trúc/conventions của mã Java. Một workflow có thể có:

~~~text
Java source
    -> Checkstyle checks
    -> plain/XML report (theo cấu hình)
    -> build plugin hoặc CI report collector
    -> HTML rendering hoặc gate
~~~

Một số định dạng/cờ có thể thay đổi theo phiên bản. Ví dụ các lựa chọn plain và XML là những kênh phổ biến, nhưng **không suy ra** mọi bản Checkstyle hay Gradle/Maven plugin có cùng output path, cùng schema hoặc cùng hỗ trợ SARIF/HTML trực tiếp.

### 12.1. Ý tưởng Gradle

Trong một Gradle project có plugin Checkstyle phù hợp:

~~~kotlin
plugins {
    java
    checkstyle
}
~~~

Plugin có thể tạo những tasks như `checkstyleMain` và `checkstyleTest` theo source sets và cấu hình. Report configuration, tên output, HTML availability, task dependencies phải được tra đúng **Gradle/Checkstyle versions**.

Không nên tự viết một file `checkstyle.xml` rồi coi đó là kết quả scanner; parser CI cần đọc **output thật từ task**, không phải rule configuration XML.

### 12.2. XML rule configuration khác XML report

Một dự án có thể có:

- **Config XML:** quy định bật checks nào.
- **Report XML:** chứa warnings/results sau khi chạy.
- **Maven/Gradle plugin XML:** mô tả cấu hình plugin.

Cả ba đều XML nhưng **vai trò khác nhau**, không được đưa config file vào report importer.

## 13. PMD: nhiều reporters, cần cố định version và ruleset

PMD có kiến trúc source analysis với các rulesets và renderers. Tùy phiên bản, CLI và plugin có thể cung cấp nhiều định dạng như text, XML, HTML, JSON hoặc các chuẩn khác. Nhưng **không có nghĩa mọi bản hoặc mọi integration hỗ trợ đầy đủ các lựa chọn giống nhau**.

Một quy trình nguyên tắc:

~~~text
Project sources
  -> PMD ruleset for the selected version
  -> specific renderer/output file
  -> schema-aware adapter or direct CI importer
  -> normalized findings
~~~

Khi nâng phiên bản PMD, cần kiểm tra:

- Tên rule/category và mức priority có đổi?
- Default rulesets hoặc ngôn ngữ Java support có đổi?
- Renderer names và JSON/XML schema có đổi?
- Số dòng, vị trí và fingerprint output có khác?
- Plugin Maven/Gradle đang dùng có tương thích version engine?
- Finding cũ trong baseline có còn match chính xác?

Không dùng một flag từ ví dụ PMD phiên bản khác rồi mặc định đúng với phiên bản hiện tại.

### 13.1. Không suy ra severity từ priority theo cách tùy tiện

Một tool dùng priority 1–5 không tự tương đương `error/warning/note` của công cụ khác. Phải tạo **mapping công khai** theo chính sách:

~~~text
PMD priority -> organization normalized severity
Mapping version: policy-2026-x
Justification: documented thresholds
~~~

Nếu mapping sai, quality gate có thể chặn lỗi style nhẹ nhưng bỏ qua finding bảo mật nghiêm trọng, dù hai report đều là JSON hợp lệ.

## 14. SpotBugs: đầu vào bytecode và các báo cáo

SpotBugs thường phân tích compiled JVM bytecode. Vì thế khi CI dùng SpotBugs trên code `main`, các class files tương ứng phải có từ bước compile; nếu quét JAR đóng gói, phải xác minh JAR là đúng artifact.

Đường đi khái niệm:

~~~mermaid
flowchart TD
    A["Source .java"] --> B["javac / compile"]
    B --> C[".class / JAR"]
    C --> D["SpotBugs analysis"]
    D --> E["Text/XML/HTML or plugin reporter"]
    E --> F["CI collector and gate"]
~~~

Text, XML và HTML là những cách trình bày thường gặp trong hệ sinh thái SpotBugs; reporter, output filenames và định dạng bổ sung tùy phiên bản/CLI/plugin.

### 14.1. XML SpotBugs có cấu trúc riêng

Một báo cáo SpotBugs có thể biểu diễn bug pattern, class/method/source line, rank/priority và nhiều annotations tùy nội dung. Nó **không phải Checkstyle XML**. Một adapter cần hiểu định danh lỗi như bug pattern/type và các source locations đặc trưng, không tự ánh xạ thẳng sang Checkstyle `<error>` mà không xem metadata.

### 14.2. Vị trí bytecode và source line

Nếu compiled classes không có đầy đủ debug line metadata hoặc source đã di chuyển, tool có thể cho class/method/bytecode-level location thay vì dòng source mà người đọc mong đợi. **Không tự tạo line number** từ một instruction offset bằng phép tính đoán.

### 14.3. Đọc báo cáo SpotBugs sau compile failure

Nếu `compileJava` thất bại, kiểm tra liệu SpotBugs task:

- Đã bị skip vì thiếu output mới?
- Có quét output cũ còn sót?
- Có fail do classpath?
- Có thực sự tạo report cho commit đang xét?

Một XML tồn tại từ lần CI trước không đủ để xác nhận job mới đã quét thành công.

## 15. Error Prone: checker trong `javac`, report phụ thuộc tích hợp

Error Prone hoạt động bằng cách tích hợp với quá trình biên dịch Java và sử dụng thông tin AST/symbol/type ở những giai đoạn thích hợp. Một cảnh báo có thể xuất hiện như một compiler diagnostic và liên kết tới vị trí source.

Đừng mặc định Error Prone tự cung cấp mọi reporter XML, HTML, JSON/SARIF như một tool post-compilation. Nếu hệ thống cần structured report, có thể cần:

- Tích hợp của build plugin;
- Compiler diagnostic capture phù hợp;
- Converter hoặc exporter do hệ sinh thái hỗ trợ;
- Cơ chế nhập kết quả chuyên biệt của dashboard.

**Khi dùng converter, phải bảo toàn** rule identity, severity, location và thông điệp. Nếu converter bỏ thông tin hoặc sai path, chất lượng triage giảm dù checker phân tích chính xác.

### 15.1. Compiler-integrated không đồng nghĩa chỉ có text vĩnh viễn

Một API hoặc plugin có thể truyền diagnostics dưới dạng đối tượng có cấu trúc thay vì một chuỗi log. Nhưng **có đối tượng nội bộ không đồng nghĩa CLI có cờ xuất JSON công khai**. Khi thiết kế CI, nên phân biệt khả năng của engine với giao diện reporter thực tế.

## 16. Ma trận kiểm tra khả năng hỗ trợ từng công cụ

Khi chọn tool, tạo ma trận **sau khi quan sát phiên bản thực**:

| Kiểm tra | javac | Checkstyle | PMD | SpotBugs | Error Prone |
|---|---|---|---|---|---|
| Source hoặc bytecode? | Compiler source | Source | Source | Bytecode | Compiler source/types |
| Console diagnostics | Có | Tùy CLI/plugin | Tùy CLI/plugin | Tùy CLI/plugin | Có qua compiler |
| Structured report | Cần kiểm tra adapter/API | Reporter hoặc plugin | Renderer hoặc plugin | Reporter hoặc plugin | Phụ thuộc exporter/integration |
| XML | Không mặc định native | Phổ biến | Phổ biến | Phổ biến | Không mặc định native |
| HTML | Không mặc định native | Có thể từ plugin/transform | Phụ thuộc renderer/version | Phụ thuộc reporter/plugin | Không mặc định native |
| JSON | Không mặc định native | Phải kiểm tra version/integration | Phải kiểm tra renderer/version | Phải kiểm tra version/integration | Phải kiểm tra exporter |
| SARIF | Không mặc định native | Kiểm tra bản/adapter | Kiểm tra bản/adapter | Kiểm tra bản/adapter | Kiểm tra exporter |
| Đòi classes mới của target | Đang tạo | Thường không | Thường không | Có | Đang compile |
| Lưu source line | Compiler diagnostic | AST source | AST source | Phụ thuộc bytecode metadata | Compiler diagnostic |
| Trạng thái 0 findings | Cần phân biệt compile success | Kiểm tra reporter | Kiểm tra renderer | Kiểm tra task | Kiểm tra compiler diagnostics |

Các dòng “phổ biến” mô tả **hướng tích hợp thường gặp**, không là cam kết cho mọi phiên bản. Nếu một importer yêu cầu SARIF và công cụ không có native SARIF, cần cân nhắc adapter có hỗ trợ chính thức và kiểm thử schema, không tự tạo JSON “gần giống”.

## 17. Báo cáo của Gradle và Maven: engine khác plugin

Một plugin build có thể:

1. Gọi analyzer engine;
2. Chọn input source set/classpath;
3. Tạo report theo một hoặc vài định dạng;
4. Đặt đường dẫn output;
5. Chuyển findings sang severity/exit policy;
6. Đính report vào lifecycle `check`, `verify` hoặc task tương đương.

Nhưng điều này thay đổi theo plugin/version.

### 17.1. Gradle theo ý tưởng

~~~text
compileJava
    -> spotbugsMain
source tree
    -> checkstyleMain
source tree
    -> pmdMain

reports from all tasks
    -> collect and normalize
    -> qualityGate
~~~

Các tên `spotbugsMain`, `checkstyleMain`, `pmdMain` chỉ có nếu plugins được áp dụng và tạo task tương ứng. Một pipeline không nên chỉ kiểm tra “file `report.xml` đã tồn tại” rồi coi task thành công, bởi file ấy có thể là **artifact cũ**.

### 17.2. Maven theo lifecycle

Trong Maven, những goals của Checkstyle/PMD/SpotBugs có thể được bind vào các phases khác nhau. Task nào đọc compiled classes phải chạy **sau** compilation tương ứng; task đọc source có thể chạy sớm hơn nếu generated inputs và symbols sẵn sàng.

Một Maven site/reporting plugin có thể tạo **HTML** từ dữ liệu/report engine. Điều đó **không chứng minh CLI scanner gốc có HTML renderer**. Cần phân biệt ai thực sự tạo HTML và ai tạo XML/JSON gốc.

### 17.3. Tên đường dẫn report không phải hợp đồng ổn định

Một plugin có thể ghi output dưới `build/reports/...`, một plugin khác dưới `target/site/...` hoặc thư mục tùy cấu hình. Không nên đoán path trong CI, mà nên lấy **configured output path/task artifact** của bản đang dùng.

## 18. Không được gộp file XML/JSON bằng nối văn bản

Giả sử Checkstyle tạo XML A và SpotBugs tạo XML B. Nối:

~~~text
<checkstyle>...</checkstyle>
<BugCollection>...</BugCollection>
~~~

không còn là **một XML document có root duy nhất**. Dù bọc thêm một root chung, consumer mong đợi Checkstyle XML vẫn không hiểu SpotBugs nodes.

Tương tự, nối hai JSON objects:

~~~text
{"findings":[...]}
{"findings":[...]}
~~~

không tạo một JSON document thông thường. Ngay cả khi gộp mảng, việc khác schema, severity hay location vẫn tồn tại.

### 18.1. Bộ chuẩn hóa nhiều công cụ

Một kiến trúc khái niệm:

~~~mermaid
flowchart TD
    A["Checkstyle XML"] --> X["Checkstyle schema adapter"]
    B["PMD JSON/XML"] --> Y["PMD schema adapter"]
    C["SpotBugs XML"] --> Z["SpotBugs schema adapter"]
    D["Compiler diagnostics"] --> W["Compiler adapter"]
    X --> N["Normalized finding model"]
    Y --> N
    Z --> N
    W --> N
    N --> V["Validate and deduplicate"]
    V --> E["Baseline + suppression + quality gate"]
    V --> H["HTML / JSON / SARIF output"]
~~~

Cần tách ba bước:

1. **Parse:** đọc đúng syntax và schema của tool.
2. **Normalize:** chuyển tên trường, severity, paths, rule identities theo một hợp đồng nội bộ.
3. **Policy:** quyết định thông báo, baseline, suppression và chặn build; không trộn policy vào parser.

Một adapter tốt phải giữ **provenance**: finding gốc thuộc tool nào, version nào và ID gốc nào. Khi mất thông tin (chẳng hạn trace không được reporter xuất), cần thể hiện **không có dữ liệu** chứ không tự dựng đường giả.
## 19. Chuẩn hóa severity, rule ID và vị trí

Một normalized finding model cần **tránh đánh đồng những trường có ý nghĩa khác nhau**.

| Trường chuẩn hóa | Nguồn từ tool | Cách xử lý đề xuất |
|---|---|---|
| `toolId` | Checkstyle, PMD, SpotBugs, compiler... | Giữ tên tool gốc và version |
| `ruleId` | ID/type của rule | Giữ raw ID, tránh trùng ID giữa tools |
| `normalizedSeverity` | Warning/error/priority/rank | Mapping theo policy có version |
| `rawSeverity` | Mức gốc | Giữ nguyên để audit |
| `message` | Text từ reporter | Không đánh giá policy chỉ từ message |
| `primaryLocation` | Source/bytecode position | Chuẩn hóa path/URI và giới hạn precision |
| `relatedLocations` | Source/sink/interprocedural trace | Giữ thứ tự và vai trò nếu có |
| `fingerprint` | Identity có sẵn hoặc được tính | Lưu cả nguồn và thuật toán |
| `confidence` | Potential/verified nếu có | Không tự giả định “verified” |
| `provenance` | Scan ID, rule set và tool version | Bắt buộc cho báo cáo đáng tin |

### 19.1. Không gộp severity và confidence

Một tool có thể báo **severity cao, confidence trung bình**: hậu quả nếu lỗi xảy ra rất lớn, nhưng đường còn là may-flow. Một tool khác dùng rank thấp cho một lỗi được chứng minh nhưng tác động nhỏ.

Nếu adapter lấy chữ `"warning"` và tùy ý chuyển thành `LOW` trong mọi trường hợp, policy bảo mật có thể bị sai. Nên có bảng mapping rõ ràng, kèm **raw values** để reviewer kiểm tra.

### 19.2. Rule namespace phải phân biệt tool

Hai tools có thể cùng dùng ID như `"NULL_DEREF"` nhưng định nghĩa và điều kiện báo khác nhau. Một khóa nội bộ có thể gồm:

~~~text
toolId + toolRuleId + primaryLocation + findingIdentity
~~~

Không dùng chỉ `ruleId` làm unique key khi tổng hợp findings từ nhiều tools.

## 20. Vị trí source, bytecode và đường dẫn file

**Location normalization** là nơi report integrations dễ phát sinh lỗi.

Một warning có thể được ghi bằng:

~~~text
src/main/java/com/acme/OrderService.java:42
C:\agent\work\project\src\main\java\com\acme\OrderService.java:42
file:///workspace/project/src/main/java/com/acme/OrderService.java
com.acme.OrderService.process() @ bytecode offset 17
~~~

Chúng có thể đại diện cùng vị trí logic hoặc không, tùy artifact và compiler. Bộ chuẩn hóa cần:

1. Xác định **repository root/workspace root** cho mỗi scan.
2. Chuẩn hóa separators/URI theo một quy ước, không xóa ý nghĩa drive/path.
3. Cân nhắc case sensitivity giữa Windows và Linux.
4. Giữ start/end lines và columns nếu có; không tự tạo số cột.
5. Nếu có offset bytecode mà không có debug info, giữ **bytecode location** riêng.
6. Không xem một path bên ngoài repository là path nội bộ nếu chưa xác minh.
7. Chống path traversal khi dùng report path để mở file từ server.
8. Đối chiếu artifact đúng **commit** và đúng JAR/source mapping.

### 20.1. Line numbers khác giữa các frontend

Một AST source rule có thể báo tại token của phép gọi; một bytecode rule có thể báo line chứa instruction dereference. Hai công cụ có thể chỉ cùng vấn đề nhưng line khác nhau vài dòng. Điều này **không tự là false positive**.

Ngược lại, một line được tự suy ra sai trong adapter có thể khiến developer sửa nhầm chỗ. Nếu không có source mapping đáng tin, báo **class/method/offset** và thông báo hạn chế.

### 20.2. Multi-location là dữ liệu quan trọng

Một warning taint có thể có:

~~~text
Source location: HTTP request parser
Call location: Controller -> Service
Propagation location: DTO field assignment
Sink location: Statement.executeQuery(String)
~~~

Nếu adapter chỉ lưu một dòng tại sink, report vẫn có thể hữu ích để định vị nhưng **mất chứng cứ luồng dữ liệu**, khiến triage false positives khó hơn. Một schema nội bộ nên cho phép **mảng locations và ordered trace steps**, kể cả khi một tool chỉ cung cấp primary location.

## 21. Baseline, fingerprints và trạng thái finding

Sau khi normalize, CI thường cần trả lời: finding hiện tại là **mới**, đã tồn tại, đã biến mất hay đã được suppress?

Một mô hình giả định:

~~~text
Current visible findings = normalized findings - applicable suppressions
New = current visible findings not matched to baseline
Existing = current visible findings matched to baseline
Missing baseline entries = baseline entries not matched now
~~~

**Thứ tự suppression, baseline và severity filtering tùy nền tảng.** Một tool có thể không xuất findings bị suppress ngay từ đầu. Không thể suy ra tổng findings raw khi reporter không cung cấp.

### 21.1. Fingerprint không chỉ là file và line

Nếu warning ở dòng 42 chuyển xuống dòng 62 do thêm comment, finding logic có thể không đổi. Nhưng baseline chỉ dùng `file+line` sẽ coi nó là mới. Ngược lại, dùng một hash quá thô có thể nhầm hai findings khác nhau.

Để báo cáo tin cậy, nên lưu:

- Algorithm/version fingerprint;
- Raw rule ID và tool version;
- Path sau normalization;
- Symbol hoặc code context nếu có;
- Kết quả matching cùng độ tin cậy;
- Những trường hợp không thể match.

### 21.2. Baseline không phải chấp thuận rủi ro

Một finding đã có trong baseline **chưa chắc** là false positive, đã được phê duyệt chấp nhận rủi ro hoặc đã được sửa. Baseline là mốc **so sánh thời gian**.

Tương tự, suppression làm giảm hiển thị hoặc ảnh hưởng gate nhưng **không sửa code**. Nếu cảnh báo SQL injection thật được suppress, nguy cơ vẫn còn.

## 22. Quality gate và báo cáo tính hoàn tất

Một quality gate có thể kiểm tra:

- Findings mới ở severity nhất định;
- Tổng tồn đọng hoặc xu hướng nợ kỹ thuật;
- Suppressions và policy exceptions;
- Risk acceptances còn/hết hạn;
- Rule/tool failures;
- Bắt buộc scanner hoàn thành trên modules đã định.

### 22.1. Không có report khác với report rỗng

| Tình huống | Cách diễn giải |
|---|---|
| Scan COMPLETE, 0 findings trong report hợp lệ | Không có findings theo ruleset/scope hiện tại |
| Tool chưa được gọi | NOT_RUN; không có kết luận về findings |
| Tool timeout khi ghi report | PARTIAL/UNKNOWN tùy tool |
| Report không parse được | REPORT_INVALID/FAILED; không coi 0 |
| Report có 0 findings nhưng module bị exclude | Chỉ kết luận cho scope còn lại |
| Có report cũ từ build trước | STALE_INPUT/OUTPUT; phải xác minh |
| Analyzer và importer không tương thích schema | IMPORT_FAILED; không thể tính gate từ report đó |
| Report source có findings, bytecode scan fail | Có phần kết quả, tổng hợp phải ghi incomplete |

Một pipeline thiết kế tốt phải **fail closed** hoặc đưa ra trạng thái không xác định phù hợp chính sách khi một phần bắt buộc không hoàn tất, không tự chuyển missing report thành empty findings list.

### 22.2. Exit code và severity phải có hợp đồng

Không phải mọi process exit code khác 0 đều là lỗi chạy scanner. Một số CLI cố tình trả nonzero khi gặp violations; một số còn có codes khác nhau cho lỗi config và internal failure. Cần phân biệt:

~~~text
TOOL_COMPLETED_WITH_FINDINGS
TOOL_COMPLETED_NO_FINDINGS
TOOL_FAILED_CONFIGURATION
TOOL_FAILED_INTERNAL
TOOL_TIMEOUT_OR_PARTIAL
TOOL_NOT_RUN_MISSING_INPUT
~~~

Nếu wrapper dùng `continue-on-error` để giữ pipeline tiếp tục thu thập các báo cáo khác, vẫn phải **lưu trạng thái thất bại của task** và cho gate đánh giá riêng. Không coi việc process wrapper trả 0 là chứng cứ underlying tool thành công.

## 23. Bảo mật khi nhận và xuất các báo cáo

Report thường chứa:

- Source snippets do developer hoặc bên ngoài tạo;
- Path của workspace và tên người dùng/máy build;
- Tên dependency, package và cấu trúc hệ thống;
- Trace có dữ liệu nhạy cảm nếu tool log giá trị runtime/secret;
- URLs, error messages hoặc metadata nhập từ bên ngoài.

**Không mặc định report là dữ liệu tin cậy chỉ vì nó được sinh bởi scanner.** Code được phân tích có thể chứa chuỗi do người khác kiểm soát và được đưa vào output.

### 23.1. XML parsing: chống XXE

Nếu pipeline nhận XML từ một artifact không hoàn toàn tin cậy, cần cấu hình parser:

- Tắt xử lý external entities và external DTD;
- Hạn chế resource access;
- Bật các lựa chọn secure processing phù hợp;
- Giới hạn kích thước file và độ sâu cấu trúc;
- Không tự resolve file/network URLs từ nội dung XML.

Trong Java, những API như `DocumentBuilderFactory` và `SAXParserFactory` có các cơ chế cấu hình bảo mật; **cấu hình chính xác còn tùy parser/JDK và cần kiểm thử**. Không nên lấy một tùy chọn duy nhất rồi khẳng định đã chặn mọi kiểu XML abuse.

### 23.2. HTML: escape output và hạn chế active content

Một message chứa ký tự `<`, `&` hoặc đoạn JavaScript phải được xử lý theo **ngữ cảnh HTML** trước khi hiển thị. Một report viewer có thể cần CSP, sandbox/iframe và chính sách hyperlink. Không nên biến path hoặc message trong finding thành HTML thực thi.

### 23.3. JSON: parser, schema và kiểm soát kích thước

Không dùng `eval` hoặc tự ghép JavaScript code từ JSON report. Parse bằng JSON parser đúng chuẩn, kiểm tra schema/field types và đặt giới hạn tài nguyên cho files quá lớn. Nếu message chứa source snippet, vẫn phải escape khi đưa vào HTML.

### 23.4. Đường dẫn source và file access

Nếu UI cho phép mở file dựa trên `location.uri`, phải kiểm tra path thuộc **workspace được phép** và áp policy truy cập. Một path `../../secret` trong file report không được dùng nguyên xi để đọc file trên server. URI normalization và authorization là phần khác nhau, đều cần.

### 23.5. Privacy và secrets

Nếu analyzer ghi giá trị hằng, snippets hoặc environment details, có thể vô tình đưa secret vào report. Cần chính sách giữ báo cáo, quyền truy cập, redaction và tránh upload nhầm artifacts ra bên ngoài. Redaction có thể giảm dữ liệu chứng cứ, nên cần ghi phần đã bị ẩn khi triage.

## 24. Ví dụ Java 11: xuất cùng một finding dưới bốn định dạng

Ví dụ `FindingFormatDemo.java` dưới đây là **trình tạo báo cáo giáo dục**, không phải một static analyzer. Nó không phân tích Java source hay bytecode; dữ liệu finding được tạo sẵn để minh họa **serialization/escaping**.

Một đối tượng finding với thông điệp chứa `<`, `&` và dấu nháy được xuất thành **text, XML, HTML, JSON**. Ví dụ dùng Java chuẩn, không phụ thuộc thư viện ngoài.

~~~java
public final class FindingFormatDemo {
    static final class Finding {
        final String rule;
        final String severity;
        final String file;
        final int line;
        final String message;

        Finding(String rule, String severity, String file,
                int line, String message) {
            this.rule = rule;
            this.severity = severity;
            this.file = file;
            this.line = line;
            this.message = message;
        }
    }

    static String escapeJson(String value) {
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < value.length(); i++) {
            char ch = value.charAt(i);
            switch (ch) {
                case '"':
                    out.append("\\\"");
                    break;
                case '\\':
                    out.append("\\\\");
                    break;
                case '\n':
                    out.append("\\n");
                    break;
                case '\r':
                    out.append("\\r");
                    break;
                case '\t':
                    out.append("\\t");
                    break;
                default:
                    if (ch < 0x20) {
                        String hex = Integer.toHexString(ch);
                        out.append("\\u");
                        for (int j = hex.length(); j < 4; j++) {
                            out.append('0');
                        }
                        out.append(hex);
                    } else {
                        out.append(ch);
                    }
            }
        }
        return out.toString();
    }

    static String escapeXml(String value) {
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < value.length(); i++) {
            char ch = value.charAt(i);
            switch (ch) {
                case '&':
                    out.append("&amp;");
                    break;
                case '<':
                    out.append("&lt;");
                    break;
                case '>':
                    out.append("&gt;");
                    break;
                case '"':
                    out.append("&quot;");
                    break;
                case '\'':
                    out.append("&apos;");
                    break;
                default:
                    if (ch < 0x20 && ch != '\n'
                            && ch != '\r' && ch != '\t') {
                        out.append('?');
                    } else {
                        out.append(ch);
                    }
            }
        }
        return out.toString();
    }

    static String toText(Finding f) {
        String cleanMessage = f.message
            .replace("\r", "\\r")
            .replace("\n", "\\n");
        return f.file + ":" + f.line
            + " [" + f.severity + "] "
            + f.rule + ": " + cleanMessage;
    }

    static String toXml(Finding f) {
        return "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
            + "<finding rule=\"" + escapeXml(f.rule)
            + "\" severity=\"" + escapeXml(f.severity)
            + "\" file=\"" + escapeXml(f.file)
            + "\" line=\"" + f.line + "\">"
            + "<message>" + escapeXml(f.message)
            + "</message></finding>";
    }

    static String toHtml(Finding f) {
        return "<!doctype html><html lang=\"vi\"><head>"
            + "<meta charset=\"utf-8\"><title>Finding</title>"
            + "</head><body><table><tr>"
            + "<th>Rule</th><th>Location</th><th>Message</th>"
            + "</tr><tr><td>" + escapeXml(f.rule)
            + "</td><td>" + escapeXml(f.file)
            + ":" + f.line + "</td><td>"
            + escapeXml(f.message)
            + "</td></tr></table></body></html>";
    }

    static String toJson(Finding f) {
        return "{\"ruleId\":\"" + escapeJson(f.rule)
            + "\",\"severity\":\"" + escapeJson(f.severity)
            + "\",\"file\":\"" + escapeJson(f.file)
            + "\",\"line\":" + f.line
            + ",\"message\":\"" + escapeJson(f.message)
            + "\"}";
    }

    public static void main(String[] args) {
        Finding f = new Finding(
            "POSSIBLE_SQL_INJECTION",
            "warning",
            "src/main/java/com/demo/Repository.java",
            31,
            "Input <name> & \"query\" reaches SQL");

        System.out.println("=== TEXT ===");
        System.out.println(toText(f));

        System.out.println("=== XML ===");
        System.out.println(toXml(f));

        System.out.println("=== HTML ===");
        System.out.println(toHtml(f));

        System.out.println("=== JSON ===");
        System.out.println(toJson(f));
    }
}
~~~

Chạy bằng JDK 11+:

~~~bash
javac FindingFormatDemo.java
java FindingFormatDemo
~~~

### 24.1. Những điều quan sát

- **Text** giữ nguyên thông điệp và path cho người đọc.
- **XML** mã hóa `<` thành `&lt;`, `&` thành `&amp;` và dấu nháy trong attributes.
- **HTML** cũng escape nội dung để message hiển thị như text, không thành markup.
- **JSON** escape dấu nháy kép thành `\"` và chứa `line` dưới dạng số.
- Các output có thể biểu diễn cùng một finding về mặt thông tin, nhưng **không có cùng schema**.
- Đây là JSON/XML **tùy biến**, không phải Checkstyle XML, SpotBugs XML hoặc SARIF.

### 24.2. Giới hạn cần nói rõ

Ví dụ là mã giáo dục cho dữ liệu đơn giản. Trong hệ thống production, nên dùng JSON/XML serialization libraries đã kiểm thử, thay vì xây strings thủ công. Các yêu cầu phức tạp như Unicode surrogate validation, XML 1.0 legal character repertoire, streaming, namespaces, schema validation, escaping cho nhiều HTML contexts và giới hạn tài nguyên cần triển khai đầy đủ.

**Viết được XML hợp lệ không tạo ra trình phân tích tĩnh.** Finding này được dựng bằng tay; bộ phát hiện lỗi thực cần AST/bytecode, CFG, data-flow, rules và logic tương ứng.
## 25. Case study: một pipeline Java dùng nhiều công cụ

Giả sử một dự án có ba module:

~~~text
web/
service/
persistence/
~~~

Mục tiêu là:

- Dùng Checkstyle để kiểm tra conventions của source.
- Dùng PMD để phát hiện những patterns source liên quan đến API/code quality.
- Dùng SpotBugs sau biên dịch để kiểm tra một số bug patterns ở JVM bytecode.
- Dùng compiler diagnostics và, nếu có, checker tích hợp `javac`.
- Xuất findings vào dashboard CI với khả năng xác định **new vs existing** và lưu HTML report để người đọc.

### 25.1. Sơ đồ đầu vào và đầu ra

~~~mermaid
flowchart TD
    S["Source tree + generated sources"] --> C["Checkstyle reporter"]
    S --> P["PMD reporter"]
    S --> J["javac + diagnostics"]
    J --> B["Compiled .class / JAR"]
    B --> F["SpotBugs reporter"]
    C --> X["XML/source report"]
    P --> Y["XML/JSON/source report"]
    F --> Z["XML/HTML/bytecode report"]
    J --> W["Compiler text/diagnostics"]
    X --> N["Schema adapters"]
    Y --> N
    Z --> N
    W --> N
    N --> V["Validate + normalize + provenance"]
    V --> H["HTML summary for humans"]
    V --> Q["Baseline + policy gate"]
    Q --> A["CI PASS / FAIL / INCOMPLETE"]
~~~

Đây là **kiến trúc mục tiêu**, không phải một Gradle/Maven plugin cụ thể đã tự động tạo các bước này. Việc gắn task dependencies, output paths và reporters phải được làm theo phiên bản tool đang dùng.

### 25.2. Dữ kiện bắt buộc của từng scan

~~~yaml
scan_manifest:
  commit: "<actual-commit>"
  jdk: "<actual-jdk>"
  modules_scanned:
    - web
    - service
    - persistence
  scanners:
    - name: Checkstyle
      version: "<actual-version>"
      input: "source"
      output_kind: "xml"
      status: "COMPLETED"
    - name: PMD
      version: "<actual-version>"
      input: "source"
      output_kind: "json-or-xml-as-configured"
      status: "COMPLETED"
    - name: SpotBugs
      version: "<actual-version>"
      input: "class-files"
      output_kind: "xml"
      status: "COMPLETED"
  output:
    normalized_schema_version: "example-v1"
    summary_html: "<actual-path>"
  quality_gate:
    status: "PENDING"
~~~

Đây là **manifest minh họa**, không phải schema có sẵn của các tools. Các giá trị `COMPLETED` chỉ được ghi khi tool đã chạy thành công trên đúng input. Nếu compilation fail, SpotBugs job không được tự đánh dấu COMPLETE.

### 25.3. Luồng xử lý finding sau khi parse

Giả sử:

~~~text
Checkstyle findings: 12
PMD findings: 7
SpotBugs findings: 4
Compiler warnings: 3
Raw report items before deduplication: 26
~~~

Tổng `12+7+4+3=26` chỉ là **số item từ bốn đầu ra**, không nhất thiết là 26 lỗi khác nhau:

- Một bug có thể được cả PMD và SpotBugs báo với rule khác.
- Hai findings cùng line có thể là **hai vấn đề thật khác nhau**.
- Một compiler warning ở source mới và một SpotBugs warning ở bytecode cũ không thể đối chiếu khi artifact provenance không khớp.
- Một issue có thể có nhiều trace/location khác nhau, không tự gộp chỉ vì cùng sink.

**Deduplication là lựa chọn policy và matching được kiểm thử**, không chỉ thao tác loại bản ghi cùng path+line. Nên giữ raw results để có thể audit sau khi chuẩn hóa.

### 25.4. Tại sao quality gate không nên parse HTML?

HTML có thể ẩn một số findings sau pagination, dùng localization cho severity labels hoặc đổi DOM khi nâng plugin. Parser HTML có thể hiểu sai hoặc mất số liệu.

Một thiết kế tốt ưu tiên **machine-readable report** làm nguồn tính gate, rồi render HTML như một **view**. Nếu chỉ có HTML reporter, cần ghi limitation và kiểm thử adapter kỹ hơn.

## 26. Kiểm thử adapter và hệ thống báo cáo

Một parser chạy được với file happy-path chưa đủ. Bộ test nên gồm:

| Test | Đầu vào | Kỳ vọng |
|---|---|---|
| XML well-formed đúng schema | Một finding có rule/location | Parse đúng fields |
| XML well-formed sai schema | XML của công cụ khác | Reject rõ ràng hoặc chọn adapter đúng |
| JSON sai type | `"line": "abc"` | Không coi là line hợp lệ |
| Message có dấu `&` và `<` | XML/HTML generated report | Escape đúng, không mất dữ liệu |
| Message có dấu nháy, backslash, newline | JSON report | Parse lại được giá trị gốc |
| Path Windows có dấu `:` và `\` | Text/structured output | Không cắt nhầm drive letter |
| Missing source location | Bytecode finding | Giữ class/method/offset; không bịa dòng |
| Multi-location taint | Source→field→sink | Bảo toàn thứ tự các steps |
| Empty but valid report | Tool COMPLETED và 0 results | Kết luận 0 findings trong scope |
| Missing report | Tool NOT_RUN/FAILED | Không coi 0 |
| Truncated XML/JSON | Parser error | CI nhận IMPORT_FAILED |
| Report quá lớn | Hàng trăm nghìn findings | Giới hạn tài nguyên/stream phù hợp |
| Tool upgrade đổi schema | Golden files bản cũ/mới | Báo adapter version mismatch hoặc migration |
| Two tools share same rule ID | Rule ID trùng nhưng tool khác | Không gộp nhầm |
| Baseline fingerprint shifted | Code chuyển line | Xử lý match đúng hoặc cần review |
| Scanner partial/timeout | Có một phần findings | Hiển thị PARTIAL, không PASS âm thầm |
| Suspicious HTML/script content | Message chứa markup | Renderer escape; không chạy script |
| XML external entity | DTD/entities ngoài | Parser từ chối theo chính sách |

### 26.1. Golden files và schema versions

Một **golden file** là report mẫu của một tool/version dùng để kiểm thử adapter. Khi nâng tool:

1. Tạo golden file từ một project fixture cố định.
2. So với output cũ và schema expectations.
3. Xem fields nào đổi tên, type, severity hoặc vị trí.
4. Chạy lại tests cho 0, 1 và nhiều findings.
5. Kiểm tra exporter có bỏ metadata quan trọng không.
6. Cập nhật adapter/mapping có version và audit lý do.
7. Recompute baseline nếu cần theo quy trình có review, không âm thầm xóa vấn đề.

Không nên chỉ kiểm tra JSON parse không lỗi; một field `severity` đổi từ `"high"` sang `"critical"` vẫn là JSON hợp lệ nhưng có thể làm quality gate sai nếu adapter bỏ qua giá trị mới.

## 27. Bài tập thực hành

### Bài 1 — Text hay JSON?

Một nhóm chỉ cần đọc ba warnings ngay sau khi chạy `javac` trên máy local. Một nhóm khác cần tổng hợp findings từ 20 modules và so baseline qua mỗi PR.

**Hỏi:** Định dạng nào phù hợp hơn với mỗi mục tiêu? Vì sao?

### Bài 2 — XML nhưng không cùng schema

Checkstyle và SpotBugs đều tạo XML reports. Một developer nối nội dung hai file rồi đưa cho parser Checkstyle.

**Hỏi:** Vì sao cách này sai về cả XML syntax và ngữ nghĩa?

### Bài 3 — HTML có thể dùng tính gate không?

Một dự án chỉ lưu báo cáo HTML của PMD, rồi dùng CSS selector để đếm các hàng bảng.

**Hỏi:** Những thay đổi nào có thể làm quality gate đếm sai? Nên chọn nguồn nào khi có lựa chọn?

### Bài 4 — JSON hợp lệ nhưng sai schema

~~~json
{"ruleId":"A", "line":"forty-two", "severity":123}
~~~

**Hỏi:** Tại sao JSON parse được mà bộ chuẩn hóa vẫn phải từ chối hoặc báo lỗi dữ liệu?

### Bài 5 — SARIF khác generic JSON

Một developer thêm trường `"version":"2.1.0"` vào JSON của scanner rồi đổi đuôi thành `.sarif`.

**Hỏi:** Điều đó đủ để importer SARIF hiểu chưa? Cần xác minh những gì?

### Bài 6 — Compiler warnings

Team cần đưa cảnh báo `javac -Xlint:unchecked` lên dashboard JSON.

**Hỏi:** Có nên mặc định `javac` có cờ native JSON không? Những phương án tích hợp nào hợp lý?

### Bài 7 — Reporter của engine và plugin

Gradle plugin có khả năng sinh HTML, còn CLI analyzer gốc chỉ được tài liệu hóa xuất XML trong phiên bản sử dụng.

**Hỏi:** Có được quảng bá CLI có HTML formatter không? Ai thực sự tạo HTML?

### Bài 8 — SpotBugs khi compilation fail

`compileJava` thất bại, nhưng file `spotbugs.xml` từ build trước vẫn còn trong workspace.

**Hỏi:** Có thể upload file ấy như kết quả mới không? Cần kiểm tra điều gì?

### Bài 9 — Severity mapping

PMD dùng một thang priority khác với `error/warning/note` của compiler.

**Hỏi:** Vì sao không gộp bằng một phép so sánh chuỗi đơn giản? Nên giữ thông tin nào?

### Bài 10 — Trace nhiều vị trí

Security scanner báo luồng dữ liệu qua Controller, Service, Repository và JDBC. Adapter chỉ lưu sink line.

**Hỏi:** Dữ liệu nào bị mất? Điều này ảnh hưởng phân tích false positives ra sao?

### Bài 11 — Windows path

Một text finding có vị trí `C:\build\project\App.java:42:5`. Parser chia theo dấu hai chấm.

**Hỏi:** Nó có thể đọc sai phần nào? Thiết kế thay thế nào an toàn hơn?

### Bài 12 — XML an toàn

Pipeline nhận XML report được upload từ nhiều đối tác.

**Hỏi:** Vì sao phải xem báo cáo là dữ liệu không tin cậy? Cần biện pháp nào để ngăn XXE?

### Bài 13 — HTML injection

Một message trong report chứa chuỗi `<script>alert("x")</script>`.

**Hỏi:** Reporter HTML cần xử lý ra sao để chỉ hiển thị nguyên văn?

### Bài 14 — Không có report

CI pipeline chạy source scanner nhưng bytecode scanner bị timeout. Hệ thống ghi `0 bytecode findings` và `PASS`.

**Hỏi:** Trạng thái nào chính xác hơn? Số 0 có ý nghĩa gì ở đây?

### Bài 15 — Baseline bị đổi line

Một finding được xác nhận vẫn tồn tại, nhưng line chuyển từ 50 xuống 70 do thêm comment.

**Hỏi:** Nếu dùng fingerprint chỉ gồm path+line, chuyện gì xảy ra? Có thể cải thiện bằng gì?

### Bài 16 — Hai findings ở cùng dòng

PMD và SpotBugs cùng báo ở dòng 42 nhưng một rule về resource leak, một rule về nullness.

**Hỏi:** Có được deduplicate tự động thành một finding không?

### Bài 17 — Chọn định dạng cho ba nhu cầu

Hệ thống cần (a) đọc nhanh trong terminal, (b) dashboard dashboard riêng nhận JSON, (c) upload lên nền tảng chỉ chấp nhận SARIF.

**Hỏi:** Chọn đầu ra và bước chuyển đổi thích hợp cho từng nhu cầu.

### Bài 18 — Build PASS, analysis incomplete

Compiler và Checkstyle hoàn tất, PMD report không parse được, SpotBugs bị skip.

**Hỏi:** Báo cáo aggregate nên ghi gì? Có thể tuyên bố toàn bộ static analysis sạch không?

### Bài 19 — Giữ bằng chứng

Một exporter chuyển XML nguồn sang JSON nội bộ nhưng không biết trường `confidence`, còn source tool cũng không xuất field đó.

**Hỏi:** Có nên tự gán `confidence=HIGH` để dashboard dễ tính không?

### Bài 20 — Kiểm thử định dạng

Hãy đề xuất ít nhất sáu test cases cho reporter Java tự viết, gồm escaping, line numbers, missing locations, invalid inputs và tool metadata.

## 28. Gợi ý đáp án

**Bài 1.** Terminal text phù hợp phản hồi nhanh. Report JSON/XML/SARIF có schema phù hợp sẽ tốt hơn cho thống kê, matching và automation nhiều modules; cần giữ console log riêng cho chẩn đoán.

**Bài 2.** Nối hai XML documents có thể tạo nhiều root, không well-formed. Bọc chung root vẫn không làm Checkstyle parser hiểu SpotBugs schema. Cần hai adapters rồi normalize.

**Bài 3.** Template, CSS classes, pagination, localization và các hàng ẩn đều có thể thay đổi. Nên tính gate từ machine-readable report chính thức, dùng HTML làm view.

**Bài 4.** `line` lẽ ra là số nguyên dương nhưng đang là text; `severity` không theo enum mapping mong đợi. Syntax JSON hợp lệ không bảo đảm schema/semantics đúng.

**Bài 5.** Chưa. Cần tài liệu có cấu trúc `runs/tool/results` và các trường đúng schema SARIF; phải kiểm thử importer/version/subset thực tế.

**Bài 6.** Không. Có thể dùng compiler diagnostics trong log, compiler APIs/diagnostic capture hoặc converter đáng tin, với version và rule IDs được kiểm tra.

**Bài 7.** Không. Plugin có thể render HTML từ XML hoặc dữ liệu engine; phải ghi rõ plugin là producer HTML, không tự nhận đó là tính năng native CLI.

**Bài 8.** Không. Phải đối chiếu artifact provenance, compile status và scan job thực chạy. Stale report không đại diện commit mới.

**Bài 9.** Severity/priority scales có ngữ nghĩa khác nhau. Cần mapping có version theo policy và giữ rawSeverity, toolId, ruleId để audit.

**Bài 10.** Mất ordered data-flow/code-flow steps, nguồn/đích phụ, call sites và heap propagation. Reviewer khó kiểm tra đường có khả thi không, dễ đánh giá sai false positives.

**Bài 11.** Dấu hai chấm trong drive `C:` có thể bị coi là delimiter. Nên ưu tiên structured location/URI; nếu text-only phải dùng parser theo grammar format và OS phù hợp.

**Bài 12.** Report chứa dữ liệu do code/người khác chi phối. Dùng XML parser an toàn với external entities/DTD disabled, giới hạn tài nguyên và schema validation phù hợp.

**Bài 13.** Escape ký tự theo HTML text context, không chèn trực tiếp raw message; viewer có thể dùng CSP/sandbox và chính sách nội dung an toàn.

**Bài 14.** Nên là `PARTIAL/UNKNOWN` hoặc `BYTECODE_SCAN_TIMEOUT`; 0 chỉ là không có finding được ghi, không chứng minh không có issue.

**Bài 15.** Fingerprint đổi và finding cũ có thể bị coi là mới. Dùng rule + symbol/AST context, tool fingerprint và cơ chế matching có review.

**Bài 16.** Không. Cùng dòng không có nghĩa cùng property. Phải xét rule semantics, code location, trace và tool provenance.

**Bài 17.** (a) Text; (b) JSON theo schema dashboard hoặc adapter sang nó; (c) SARIF đúng version từ native reporter hoặc converter có schema validation.

**Bài 18.** Ghi PMD `IMPORT_FAILED`, SpotBugs `SKIPPED`, overall `INCOMPLETE` và lưu những findings còn thu được. Không được nói toàn bộ static analysis sạch.

**Bài 19.** Không. Để null/unknown và ghi giới hạn từ source reporter; tự gán HIGH có thể đánh lừa triage và gate.

**Bài 20.** Ví dụ: (1) path Unicode; (2) JSON quotes/backslash/newline; (3) XML ampersand/angle brackets; (4) HTML injection payload chỉ hiển thị text; (5) line âm/0 bị từ chối theo schema; (6) missing location được biểu diễn rõ, không bịa số; (7) unknown severity bị phát hiện; (8) tool/version metadata đầy đủ; (9) multi-location flow giữ thứ tự; (10) file lớn không vượt limits.

## 29. Checklist thiết kế báo cáo CI đáng tin

1. **Tool/version:** xác định engine, CLI và plugin nào phát report?
2. **Input kind:** phân tích source/AST, compiler semantics hay JVM bytecode?
3. **Tệp thật:** output path và artifact đang quét đã đúng commit chưa?
4. **Format:** text, XML, HTML, JSON, SARIF; schema và schema version nào?
5. **Reporter support:** native hay do wrapper/plugin/converter tạo?
6. **Validity:** parse được chưa, schema fields đúng type chưa?
7. **Provenance:** tool, version, rule ID và raw finding identity có được giữ?
8. **Locations:** file URI, line, column, bytecode offset và path normalization?
9. **Multi-location:** source-to-sink flow có được bảo toàn?
10. **Severity:** mapping theo policy có ghi phiên bản và giữ raw values?
11. **Fingerprint:** matching baseline có xử lý refactor/dời dòng hợp lý?
12. **Suppression:** suppressed findings có được ghi đúng phạm vi và audit?
13. **Completeness:** scanner status COMPLETE/FAILED/SKIPPED/TIMEOUT/PARTIAL?
14. **Missing reports:** importer có phân biệt missing với valid empty không?
15. **Security:** XML XXE, HTML injection, JSON schema, resource limits, path traversal?
16. **Privacy:** report có chứa source snippets, paths hoặc secrets cần bảo vệ?
17. **Test coverage:** golden files, tool upgrades, error cases đã được kiểm thử?
18. **Quality gate:** PASS nghĩa đạt policy nào, không phải proof cho mọi property?
19. **Human access:** có HTML/text view mà không làm mất report máy không?
20. **Retention:** reports gốc, normalized data và scan metadata có thể truy vết khi điều tra không?

## 30. Tổng kết

- **Text** phù hợp phản hồi nhanh, dễ đọc, nhưng kém ổn định cho parser tự động.
- **XML** thể hiện dữ liệu phân cấp và có parser/schema, song XML của các tool khác nhau **không tự tương thích**.
- **HTML** tiện đọc và review, nhưng không phải nguồn tính gate tốt nếu có dữ liệu cấu trúc; phải escape nội dung để tránh injection.
- **JSON** hữu ích cho APIs và automation, nhưng thiếu schema chung cho static-analysis findings nếu không dùng một tiêu chuẩn/contract cụ thể.
- **SARIF** là một cấu trúc JSON chuẩn hóa cho trao đổi kết quả phân tích tĩnh; cần kiểm tra đúng version và mức hỗ trợ của producer/consumer.
- **javac, Checkstyle, PMD, SpotBugs, Error Prone** có mục đích, frontend và hệ sinh thái reporter khác nhau; phải phân biệt **tool gốc với build plugin/converter**.
- **Chuẩn hóa** cần giữ tool provenance, rule IDs, severity gốc, locations, multi-location traces và trạng thái hoàn tất; không tự tạo dữ liệu mà reporter không cung cấp.
- **0 findings trong report hợp lệ** khác **scanner không chạy, timeout, report thiếu hoặc import fail**.
- **Quality gate PASS** là quyết định chính sách; nó không tự chứng minh các lỗi tiềm tàng không tồn tại.
- Khi triển khai vào **IDE, build và CI**, nên dùng report cấu trúc để tự động xử lý, đồng thời giữ bản gốc và một view dễ đọc để hỗ trợ triage false positives/false negatives.

**Câu hỏi quan trọng nhất khi chọn định dạng báo cáo là: “Ai sẽ đọc kết quả này, những trường dữ liệu nào cần được bảo toàn, và chúng ta có thực sự kiểm chứng được lược đồ cùng khả năng xuất/nhập của đúng phiên bản công cụ đang dùng hay chưa?”**






