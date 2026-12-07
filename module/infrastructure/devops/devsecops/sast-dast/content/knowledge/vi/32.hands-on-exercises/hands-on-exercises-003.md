# Viết và kiểm thử một quy tắc SAST cho API nội bộ

Một API được gắn nhãn **/internal** thường khiến nhóm phát triển nghĩ rằng mọi dữ liệu đi vào đều đáng tin. Thực tế, request từ API gateway, job queue, service khác, tài khoản bị lộ hoặc kết nối mạng sai phân vùng vẫn có thể đưa dữ liệu không được kiểm soát vào backend. Nếu backend lấy một **URL** từ request rồi tự gọi HTTP client đến URL đó, nó có thể tạo **nguy cơ Server-Side Request Forgery (SSRF)**. Một quy tắc SAST nội bộ cần xác định đúng **điểm nhận dữ liệu không tin cậy**, **điểm gọi dịch vụ bên ngoài**, kiểm tra **dòng dữ liệu giữa hai điểm**, và phát hiện những trường hợp cần người review mà không báo động giả quá mức.

Đây là bài **“Viết và kiểm thử một quy tắc SAST cho API nội bộ”**, thuộc chương **Bài thực hành** của mô-đun **DEVSECOPS_SAST_DAST**. Mục tiêu chung của mô-đun là **phân biệt SAST và DAST; kiểm chứng lỗ hổng với Semgrep, CodeQL, OWASP ZAP và CI/CD**. Bài sử dụng **Semgrep** để tạo một quy tắc **taint analysis** dành cho ứng dụng **Java/Spring**, có fixture mã nguồn an toàn/không an toàn, chú thích kiểm thử **ruleid/ok**, lệnh kiểm và phương án đưa vào CI. **CodeQL** được dùng để đối chiếu khả năng suy luận dataflow; **OWASP ZAP** được dùng trong bước xác minh runtime trên một sandbox có quyền.

**Mục tiêu sau bài:**

1. Viết được một **security policy có thể kiểm thử**, không chỉ câu “API phải an toàn”.
2. Phân biệt **source, propagator, sanitizer, sink** và phạm vi taint engine.
3. Tạo tệp YAML Semgrep custom rule hợp cấu trúc và tệp fixture Java cùng tên gốc.
4. Thiết kế cases **true positive, false positive, false negative, true negative**, có expected annotations và positive/negative controls.
5. Sử dụng **semgrep test**, **semgrep validate**, **semgrep scan**, JSON/SARIF và các kết quả exit code phù hợp phiên bản để kiểm rule.
6. Phân tích vì sao không được coi một rule match là SSRF đã khai thác thành công, hoặc một rule không match là URL an toàn.
7. Sửa code theo hướng **server-owned destination selection**, kiểm URL policy, redirects, DNS, network egress và token forwarding.
8. Đưa rule vào **CI/CD** bằng quality gate chỉ chặn các findings đã đủ độ tin cậy, có report và triage.
9. Lập phiếu review để báo cáo **scope, accuracy, skipped files, limitation, owner, remediation và retest**.

> **Giới hạn an toàn:** Chỉ kiểm mã nguồn, repository và môi trường được ủy quyền. Lab chỉ dùng **example.test**, fixture giả và đoạn Java để Semgrep phân tích tĩnh; không chạy những lời gọi mạng trong fixture. Khi xác minh SSRF bằng DAST, dùng **controlled internal test sink** trong môi trường isolated staging. Không gửi payload tới metadata endpoint, mạng riêng của bên thứ ba, production services hoặc dữ liệu khách hàng. Những lệnh trong bài dành cho người học thực hiện trong **workspace lab riêng**; chúng **chưa được thực thi trong tác vụ viết tài liệu này**.

## 1. Kết quả bàn giao của một bài thực hành hoàn chỉnh

Sau khi thực hành, người học cần tạo được một bộ tối thiểu:

~~~text
training-internal-api/
├── rules/
│   ├── internal-api-untrusted-url-to-http.yaml
│   └── internal-api-untrusted-url-to-http.java
├── src/
│   └── main/java/demo/api/InternalPreviewController.java
├── security/
│   ├── rule-review.md
│   └── scan-policy.md
└── .github/workflows/
    └── sast-custom-rule.yml
~~~

Đây là **cấu trúc minh họa để người học tự dựng**, không phải các tệp đã được tạo trong khóa học. Với STEP 4 của chương trình biên soạn, **chỉ tệp Markdown của bài được ghi**; người học có thể sao chép từng đoạn code trong bài sang workspace riêng có quyền.

### 1.1. Tiêu chí hoàn thành

| Thành phần | Kết quả cần chứng minh |
|---|---|
| Rule YAML | Cấu trúc hợp lệ, ID duy nhất, Java, severity, source/sink rõ |
| Test fixture | Có ít nhất 3 positive và 3 negative/không báo |
| Unit tests của rule | Semgrep test xác nhận match đúng annotations |
| Scan một project mẫu | Chạy hết, đúng nguồn mã, có evidence |
| Triage | Một finding được review với source→sink trace |
| Sửa lỗi | Không còn đường URL tùy ý tới HTTP sink; có regression |
| CI | Test rule trước scan; không bỏ qua scanner error |
| Documentation | Known FP/FN, engine/version, owner, scope, review trigger |

**Không chấm đạt chỉ vì viết được YAML.** Một quy tắc SAST thực tế chỉ đáng được tin khi nó chạy trên cả **positive fixtures** và **negative fixtures**, hạn chế false positives, không bỏ qua các biến thể nằm trong scope đã công bố.

## 2. Tình huống: một API nội bộ nhận URL rồi tải dữ liệu

Một service giả tên **catalog-adapter** có endpoint nội bộ:

~~~http
POST /internal/v1/preview HTTP/1.1
Host: catalog-adapter.example.test
Content-Type: application/json
Authorization: Bearer [SYNTHETIC_SERVICE_TOKEN]

{"documentId":"fixture-001"}
~~~

Ứng dụng đúng ra chỉ nên tải dữ liệu từ **những dịch vụ được backend chọn theo documentId**, không nên để client cung cấp một URL tùy ý. Trong code cũ, một method tiện ích lại lấy query parameter tên **url** hoặc header **X-Callback-Url** rồi đưa thẳng vào Spring **RestTemplate.getForObject**.

### 2.1. Vì sao tên /internal không đủ an toàn?

- Reverse proxy hoặc ingress có thể cấu hình sai.
- Service A có thể nhận input từ người dùng ngoài rồi chuyển tiếp sang service B.
- Một queue consumer có thể đọc payload giả mạo từ nguồn không đáng tin.
- Tài khoản service-to-service có thể bị lộ hoặc cấp quyền quá rộng.
- Header **X-Callback-Url** không tự là do hệ thống tin cậy tạo.
- Dịch vụ có egress tới tài nguyên mà client bình thường không truy cập được.

**Tín hiệu SAST cần tìm:** dữ liệu từ **nguồn request chưa được xác thực chính sách đích** đi vào **tham số URL** của một HTTP client.

### 2.2. Luồng dữ liệu trong code

~~~mermaid
flowchart LR
    REQ["HTTP request (url / callback header)"] --> SRC["Source: getParameter / getHeader"]
    SRC --> VAR["Java local variable / assignment"]
    VAR --> SINK["Sink: RestTemplate.getForObject(URL, ...)"]
    SINK --> OUT["Outbound request from server"]
    OUT --> RISK["Possible SSRF impact, context dependent"]
~~~

**Đây là candidate SSRF**, không phải kết luận có thể khai thác. Tác động phụ thuộc routing, allowlist, redirects, DNS, quyền dịch vụ và egress. Quy tắc nên phát hiện **đường dữ liệu có nguy cơ** và yêu cầu reviewer kiểm thực tế.

## 3. Phát biểu policy trước khi viết rule

Một policy đủ cụ thể:

> Khi một Java method nhận URL từ **HttpServletRequest.getParameter("url")** hoặc **HttpServletRequest.getHeader("X-Callback-Url")**, không được truyền giá trị ấy (kể cả qua gán biến trong cùng phương thức) vào đối số URL của **RestTemplate.getForObject** khi chưa xác minh backend đã chọn đích theo một chính sách chặt. Quy tắc SAST trong lab trước mắt **đánh dấu mọi flow source→sink** để review; chưa tự đánh giá các controls runtime.

Việc đặt tên **url** và **X-Callback-Url** là **quy ước của API nội bộ giả**. Ở ứng dụng thật, nguồn phải được mở rộng sang **RequestBody DTO, @RequestParam, @RequestHeader, JSON fields, message queue, database hoặc deserialization** nếu đó là untrusted input.

### 3.1. Phân biệt mục tiêu rule và security requirement

| Thành phần | Quy định thực tế | Phạm vi rule lab |
|---|---|---|
| Security requirement | Không cho client chọn outbound destination ngoài danh sách được cấp quyền | Yêu cầu tổng thể |
| Taint source | Bất kỳ dữ liệu có thể bị bên không tin cậy chi phối | Chỉ hai lời gọi request API cụ thể |
| Taint sink | Bất kỳ outbound HTTP, URL opener, SDK, browser/network primitive | Bước đầu chỉ RestTemplate.getForObject |
| Sanitization | Đích do server quản lý; network controls kiểm ở thời điểm kết nối | **Chưa model sanitizer** trong phiên bản đầu |
| Reporting | Phân loại mức risk theo threat model | Báo code-flow **candidate** |
| Validation | Test fixture + runtime tests được phép | Semgrep rule test + manual triage |

**Rule scope nhỏ nhưng được mô tả trung thực tốt hơn rule tuyên bố “bắt mọi SSRF” nhưng thiếu các nguồn và sink quan trọng.**

### 3.2. Acceptance criteria cho lab

1. **Flag** URL lấy từ request parameter **url** rồi đưa thẳng vào getForObject.
2. **Flag** URL lấy từ request header **X-Callback-Url** rồi đưa vào getForObject.
3. **Flag** trường hợp URL được sao chép qua một biến local trước sink.
4. **Không flag** URL là hằng do backend định nghĩa.
5. **Không flag** dữ liệu từ source nếu không có sink tương ứng.
6. **Không flag** constant URL dù cùng method có đọc dữ liệu không tin cậy.
7. Ghi rõ **không bảo đảm** bắt biến thể WebClient, URI/HTTP library khác hoặc flow xuyên hàm.
8. Các annotations **ruleid/ok** được test runner so với kết quả thực.

## 4. Chọn Semgrep search mode hay taint mode?

Có hai cách dễ nhầm:

### 4.1. Search mode (pattern matching)

~~~yaml
# Rule chỉ để minh họa vấn đề của search mode.
rules:
  - id: demo-any-http-call
    languages: [java]
    severity: INFO
    message: "Review any RestTemplate getForObject call"
    pattern: $CLIENT.getForObject($URL, ...)
~~~

Rule này có thể match cả:

~~~java
restTemplate.getForObject("https://catalog.example.test/status", String.class);
~~~

Nó phù hợp làm **inventory** các HTTP calls, **không đủ phân biệt URL đáng tin và không đáng tin**.

### 4.2. Taint mode

~~~text
source -> tainted expression -> assignment/propagation -> sink
                         \
                          -> sanitizer (nếu model chính xác)
~~~

**Taint mode** cho phép định nghĩa **source** và **sink** riêng. Một finding chỉ xảy ra khi engine suy được **giá trị bị taint chảy tới sink**. Với Semgrep Community Edition, taint thường hiệu quả nhất trong **phạm vi một function/method**, còn cross-function/interfile analysis phụ thuộc engine/edition/version và model; **không mặc định CE theo được mọi call chain Spring**.

### 4.3. Chọn mức phức tạp vừa đủ

Không cần viết rule Pro-only khi mục tiêu là test một đường **request→local variable→RestTemplate** trong cùng method. Bắt đầu với **taint CE**; sau khi đạt fixture tests, mở rộng theo nhu cầu vào các APIs/frameworks khác, rồi mới cân nhắc CodeQL custom query hoặc Semgrep Pro cho dataflow xa hơn.

## 5. Thiết kế một rule trên giấy: source, sink, không có sanitizer giả

### 5.1. Sources

~~~java
String url = request.getParameter("url");
String callback = request.getHeader("X-Callback-Url");
~~~

Trong ví dụ, kết quả các lời gọi này được coi là **untrusted**. Bất kỳ biến local nào nhận giá trị cũng mang taint trong mô hình đơn giản.

### 5.2. Sink

~~~java
restTemplate.getForObject(url, String.class);
~~~

Tham số thứ nhất là **destination URL**. Tham số **String.class** xác định response type, **không phải nguồn rủi ro**.

### 5.3. Propagator

~~~java
String url = request.getParameter("url");
String next = url;
String again = next;
restTemplate.getForObject(again, String.class);
~~~

Assignment local thường được engine taint xử lý sẵn; chưa cần **pattern-propagators** tùy biến. **Không suy** từ đó rằng qua một wrapper custom, database, queue hoặc service method khác vẫn theo được.

### 5.4. Sanitizer

Không thêm sanitizer vào rule phiên bản đầu. **Tên hàm validateUrl(url)** không chứng minh hàm an toàn. Nếu team muốn model **ApprovedDestinations.resolve(key)** là sanitizer, phải review:

- Hàm trả URL từ danh sách server-owned constants hay chỉ trim input?
- Domain matching là exact allowlist hay substring/suffix dễ bị đánh lừa?
- Redirects có được tắt/kiểm lại không?
- DNS/IP destination có được xác minh khi kết nối?
- Client có tự follow redirect ngoài allowlist?
- Credentials có bị forward sang host không được phép?
- Network egress deny có thực sự enforce?
- Có unit/integration negative tests cho safe/unsafe keys?

Tại thời điểm chưa chứng minh được, **không khai báo sanitizer** để tránh tạo false negatives có hệ thống.

## 6. Tạo quy tắc Semgrep taint v1 (mã YAML hoàn chỉnh)

Đặt nội dung sau vào **rules/internal-api-untrusted-url-to-http.yaml** trong workspace lab của người học:

~~~yaml
rules:
  - id: internal-api-untrusted-url-to-http
    languages:
      - java
    severity: WARNING
    mode: taint
    message: >-
      Request-controlled URL reaches an outbound HTTP client.
      Review SSRF risk, server-owned destination selection,
      redirect handling, DNS/IP checks, and egress policy.
    metadata:
      category: security
      technology:
        - spring
      cwe:
        - "CWE-918: Server-Side Request Forgery (SSRF)"
      confidence: MEDIUM
      likelihood: MEDIUM
      impact: HIGH
      remediation: >-
        Do not pass request-supplied URLs directly to RestTemplate.
        Map approved destination identifiers to server-controlled URLs.
    pattern-sources:
      - pattern: $REQ.getParameter("url")
        exact: true
      - pattern: $REQ.getHeader("X-Callback-Url")
        exact: true
    pattern-sinks:
      - patterns:
          - pattern: $CLIENT.getForObject($DEST, ...)
          - focus-metavariable: $DEST
~~~

### 6.1. Giải thích từng trường

| Trường | Tác dụng |
|---|---|
| **rules** | Danh sách rule definitions |
| **id** | Định danh ổn định, dùng trong report và test annotations |
| **languages: [java]** | Phân tích Java AST |
| **severity: WARNING** | Ưu tiên triage; chưa chứng minh exploitability |
| **mode: taint** | Kích hoạt source→sink flow analysis |
| **pattern-sources** | Hai biểu thức làm nguồn taint trong lab |
| **exact: true** | Chỉ đánh biểu thức source được match, không vô tình gắn taint lên mọi subexpression |
| **pattern-sinks** | Các biểu thức nhạy cảm cần được nhận diện |
| **focus-metavariable: $DEST** | Chỉ xem đối số destination là thành phần sink cần taint |
| **metadata** | Context/cwe/remediation cho người review; không là bằng chứng exploit |

**Mức độ WARNING được cố ý chọn**: đây là detection cần triage. Đừng đặt ERROR/Critical với ý định chứng minh hệ thống có thể truy cập metadata/internal network; khả năng khai thác phải kiểm đúng architecture và controls.

### 6.2. Vì sao dùng dấu ba chấm?

Biểu thức **$CLIENT.getForObject($DEST, ...)** cho phép method có thêm tham số response type hoặc varargs. Không gắn cứng số lượng argument. Nó cũng có thể match phương thức **cùng tên của object không phải RestTemplate**: đây là **known false-positive class** cần xử lý sau khi test trên codebase thật.

### 6.3. Giới hạn được công bố của rule v1

- Chỉ theo hai nguồn tên **url** và **X-Callback-Url** qua **getParameter/getHeader**.
- Chưa bắt **@RequestParam, @RequestHeader, @RequestBody DTO, JSON, queue input**.
- Chưa bắt **getForEntity, exchange, WebClient, Java HttpClient, OkHttp, URL.openConnection**.
- Chưa chắc theo cross-method/cross-file calls trên Community Edition.
- Chưa tự phân tích network egress, DNS rebinding, redirects, URL resolution.
- Không suy tất cả matches đều có exploitability.
- Không bảo đảm bắt mọi source-to-sink trong Java khi alias/heap/data structure phức tạp.

## 7. Chuẩn bị Java fixture: test mà không gọi mạng

Semgrep rule test **phân tích mã nguồn**, **không biên dịch và thực thi HTTP client calls**. Fixture Java có thể tham chiếu các kiểu Spring/Jakarta như code thật, nhưng chỉ dùng để parser nhận cú pháp Java.

Đặt tệp **rules/internal-api-untrusted-url-to-http.java** cùng thư mục với YAML, **cùng phần tên gốc** để test runner tự tìm theo convention Semgrep.

~~~java
package demo.internal;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.client.RestTemplate;

public final class InternalPreviewController {
    private final RestTemplate http;

    public InternalPreviewController(RestTemplate http) {
        this.http = http;
    }

    public String directQuery(HttpServletRequest request) {
        String url = request.getParameter("url");

        // ruleid: internal-api-untrusted-url-to-http
        return http.getForObject(url, String.class);
    }

    public String fromHeader(HttpServletRequest request) {
        String destination = request.getHeader("X-Callback-Url");

        // ruleid: internal-api-untrusted-url-to-http
        return http.getForObject(destination, String.class);
    }

    public String throughLocalAliases(HttpServletRequest request) {
        String url = request.getParameter("url");
        String next = url;
        String again = next;

        // ruleid: internal-api-untrusted-url-to-http
        return http.getForObject(again, String.class);
    }

    public String constantDestination() {
        String url = "https://catalog.example.test/status";

        // ok: internal-api-untrusted-url-to-http
        return http.getForObject(url, String.class);
    }

    public String unusedUntrustedInput(HttpServletRequest request) {
        String candidate = request.getParameter("url");
        String url = "https://catalog.example.test/status";

        // ok: internal-api-untrusted-url-to-http
        return http.getForObject(url, String.class);
    }

    public String noOutboundCall(HttpServletRequest request) {
        String candidate = request.getHeader("X-Callback-Url");

        // No sink; no finding expected for this method.
        return candidate == null ? "missing" : "received";
    }
}
~~~

### 7.1. Điều gì được test?

- **directQuery** → 1 finding ở dòng getForObject: source query parameter đi tới sink.
- **fromHeader** → 1 finding: header đi tới sink.
- **throughLocalAliases** → 1 finding: taint qua hai phép gán local.
- **constantDestination** → 0 finding: URL do backend cố định.
- **unusedUntrustedInput** → 0 finding ở sink: đọc source nhưng không sử dụng làm destination.
- **noOutboundCall** → không có sink, không có finding.

**Kỳ vọng:** 3 positive annotations và 2 negative annotations trực tiếp trước sink; total expected matches cho rule này = **3**. Đây là **expected test oracle**, không phải lời khẳng định đã chạy; nếu engine/version cho kết quả khác, dùng output test để tìm nguyên nhân và điều chỉnh rule/fixture.

### 7.2. Vì sao annotations phải đúng dòng?

Theo Semgrep testing guidance, **ruleid: rule-id** yêu cầu finding tại dòng ngay sau comment, **ok: rule-id** yêu cầu **không** finding tại dòng ngay sau comment. Đặt annotation cạnh **sink call** thay vì source assignment, bởi v1 rule dùng **focus-metavariable** để báo đối số destination tại sink.

### 7.3. Không đưa runtime secrets vào fixture

Không cần real Authorization token, internal hostname, cloud metadata URL hoặc production API key. Host **catalog.example.test** chỉ là marker minh họa, không cần network connectivity khi chạy Semgrep test.

## 8. Chạy bộ test cho rule trong workspace được phép

### 8.1. Điều kiện trước khi chạy

- Có Semgrep CLI từ nguồn đáng tin và phiên bản được pin theo nhóm.
- File YAML và Java fixture đúng tên/gốc, đúng directory.
- Quy tắc đã được code review; không có custom script thực thi ngoài ý muốn.
- Workspace lab không chứa credentials hoặc PII.
- Người học có quyền sử dụng repository/language code ở đó.

### 8.2. Xác minh tool/version

~~~bash
semgrep --version
semgrep --help
semgrep test --help
~~~

Tài liệu CLI mới có **semgrep test** và **semgrep validate**; các phiên bản cũ có thể dùng **semgrep --test** và **semgrep --validate**. Dùng syntax theo chính Semgrep phiên bản mà nhóm pin.

### 8.3. Validate YAML/rule

~~~bash
semgrep validate --config rules/internal-api-untrusted-url-to-http.yaml
~~~

Nếu phiên bản đã pin không có subcommand **validate**, xem **semgrep --validate --config ...** theo CLI help của phiên bản đó. **Không bỏ qua validation failure rồi đi tiếp scan.**

### 8.4. Rule test tự tìm fixture cùng tên

~~~bash
semgrep test rules/
~~~

Từ docs Semgrep, tool tìm fixture theo **rule filename** và **language extension**. Ví dụ **internal-api-untrusted-url-to-http.yaml** có test file **internal-api-untrusted-url-to-http.java**. Test runner so những vị trí finding thực với annotations.

### 8.5. Khi tách rules và fixtures sang thư mục khác

~~~text
tests/
├── rules/
│   └── java/
│       └── internal-api-untrusted-url-to-http.yaml
└── targets/
    └── java/
        └── internal-api-untrusted-url-to-http.java
~~~

~~~bash
semgrep test --config tests/rules/ tests/targets/
~~~

Semgrep yêu cầu **cấu trúc thư mục tương ứng** giữa rules và targets để tự ghép test files.

### 8.6. Kết quả mong đợi

~~~text
Rule validation: PASS

Fixture test:
  expected ruleid annotations: 3
  expected ok annotations: 2
  unexpected matches: 0
  missed expected matches: 0

Verdict:
  PASS only if test runner reports success.
~~~

**Đây là format báo cáo nội bộ minh họa, không phải console output chính xác của Semgrep.** Đọc output thực để biết test failures và file/line đã mismatch.

## 9. Từ test fixture sang scan một API project

Sau khi rule test pass, scan source của một repository Java/Spring **được phép**:

~~~bash
semgrep scan \
  --config rules/internal-api-untrusted-url-to-http.yaml \
  --json \
  --output semgrep-internal-url-results.json \
  src/main/java
~~~

Với Windows PowerShell, viết lệnh trên một dòng hoặc dùng cú pháp continuation phù hợp shell; ký tự backslash cuối dòng trong ví dụ thuộc **Bash**, không phải PowerShell.

### 9.1. Nội dung cần xác minh sau scan

1. Tool có đọc đúng file YAML, rule ID không bị trùng?
2. Có bao nhiêu **source files eligible** và files thực sự scanned?
3. Có file bị exclude do **.semgrepignore**, CLI scope, kích thước hoặc parser errors?
4. Java code dùng API **RestTemplate** hay HTTP client khác?
5. Results thuộc đúng **commit SHA, scan config, engine version**?
6. Từng finding có **source→sink** trong cùng method?
7. Có dấu hiệu false positive do method cùng tên không phải outbound HTTP?
8. Có issues ngoài scope cần đưa vào feedback của rule không?
9. Scanner có complete dù 0 finding?
10. Repo có test code intentionally unsafe chưa được loại khỏi production report hay không?

### 9.2. Không dùng JSON results làm file coverage inventory

File không có finding có thể không xuất hiện trong results JSON. Lấy **SCM/build manifest** làm mẫu số, kết hợp diagnostics về scanned/skipped files. Báo **rule quality** và **source coverage** riêng.

### 9.3. Lựa chọn không auto blocking ngay

Một custom rule mới nên chạy **monitor-only trên một tập repo đại diện** trước khi trở thành blocking gate. Nếu nó phát hiện nhiều REST clients không phải Spring hoặc API wrapper đúng chính sách, sửa rule/fixture trước khi khiến toàn team bị chặn PR.

## 10. Đọc một finding như một giả thuyết cần xác minh

Ví dụ Semgrep báo tại:

~~~java
String callback = request.getHeader("X-Callback-Url");
return http.getForObject(callback, String.class);
~~~

Reviewer phải hỏi:

- Header này được tạo ở đâu? Có thể do client upstream điều khiển không?
- Có gateway, HMAC hoặc mTLS guard? Những biện pháp ấy xác nhận identity, **không tự giới hạn destination URL**.
- **http** có thật là **RestTemplate** hay method cùng tên trong một object khác?
- URL có được canonicalize/resolve và kiểm policy ở một bước không được rule nhìn thấy?
- Outbound client có follow redirect? Có proxy, DNS/IP validation và egress deny?
- Client có forward Authorization hoặc cookies đến destination được chọn?
- Destination có thể là nội bộ/private IP không?
- Flow có deploy trên route thực và feature flag đang bật không?
- Impact lên dữ liệu/service credentials là gì?
- Có thể sửa tận gốc bằng **server-owned destination mapping** không?

**Semgrep finding là bằng chứng về mẫu mã nguồn**, không là packet capture hay exploit proof.

## 11. Sửa lỗi theo nguyên tắc server-owned destinations

### 11.1. Mẫu thiết kế không nên dùng

~~~java
String url = request.getParameter("url");
String response = restTemplate.getForObject(url, String.class);
~~~

Ở đây client tùy ý quyết định URL cho outbound request.

### 11.2. Thiết kế có kiểm soát

Không nhận URL trực tiếp. API nhận **mã đích** đã được định nghĩa, ví dụ **catalog** hoặc **pricing**. Backend ánh xạ mã sang URL cố định từ cấu hình được quản trị:

~~~java
public final class ApprovedDestinationCatalog {
    private static final Map<String, URI> DESTINATIONS = Map.of(
        "catalog", URI.create("https://catalog.example.test/v1/status"),
        "pricing", URI.create("https://pricing.example.test/v1/status")
    );

    public URI resolve(String destinationKey) {
        URI uri = DESTINATIONS.get(destinationKey);
        if (uri == null) {
            throw new IllegalArgumentException("Destination not permitted");
        }
        return uri;
    }
}
~~~

~~~java
public String previewStatus(
        String approvedDestinationKey,
        ApprovedDestinationCatalog destinations,
        RestTemplate http) {
    URI target = destinations.resolve(approvedDestinationKey);
    return http.getForObject(target, String.class);
}
~~~

**Đây là một hướng thiết kế**, không tự đủ để tuyên bố an toàn deployment. Client HTTP vẫn cần hạn chế **redirects, DNS re-resolution, allowed resolved IP, TLS/SNI, credential forwarding, egress policy**; các URL trên chỉ là marker **example.test**.

### 11.3. Vì sao bản sửa giảm nguy cơ?

- Client chỉ chọn một **key giới hạn**, không chọn host/scheme/port tùy ý.
- Server quản lý mapping đích, review bằng change control.
- Không nhận arbitrary URL qua header/JSON/query.
- Dễ viết negative tests cho invalid keys.
- Dễ bổ sung egress policy theo destination list.

### 11.4. Giới hạn của rule v1 sau sửa

Quy tắc source cụ thể có thể **không báo** code mới vì source chuyển thành key và sink nhận URI từ map. Điều đó **không tự chứng minh SSRF đã được sửa an toàn**; reviewer vẫn kiểm destination catalog và network controls bằng integration tests. **Không viết sanitizer giả** để “làm đẹp” scanner trước khi xác minh.

## 12. Thiết kế regression tests cho bản sửa

Một lớp integration test có các cases:

| Case | Input | Expected |
|---|---|---|
| R01 | Destination key **catalog** | Chọn URI server-owned catalog |
| R02 | Destination key **pricing** | Chọn URI server-owned pricing |
| R03 | Không có key | 4xx/validation error theo API contract |
| R04 | Key lạ | Denied, không có outbound request |
| R05 | Key có ký tự đặc biệt | Denied, không tự chuyển thành URL |
| R06 | Header **X-Callback-Url** được gửi kèm | Không được dùng làm outbound destination |
| R07 | Upstream redirect ra host khác | Redirect bị chặn hoặc kiểm lại policy |
| R08 | DNS trả IP ngoài dải được phép | Client không kết nối |
| R09 | OAuth/Authorization headers | Không tự forward tới destination không cấp quyền |
| R10 | Network egress deny | Test sink ngoài allowlist không nhận request |
| R11 | Invalid tenant/role | Không dùng quyền server để proxy dữ liệu trái phép |
| R12 | Valid tenant/role | Request tới fixture service được phép, đúng dữ liệu |

**Tất cả network tests chỉ chạy với controlled stub/sink trong lab.** Không cần gửi request tới cloud metadata, localhost admin service hoặc production resources để “chứng minh” bug.

## 13. Mở rộng test matrix: không chỉ hai ví dụ pass/fail

Một rule tốt cần được thử trong **nhiều biến thể cú pháp**, kể cả những case mà chúng ta **biết chắc v1 chưa hỗ trợ**. Tập negative phải bao gồm code an toàn **thật sự**, không chỉ code nguy hiểm mà source chưa được model.

| ID | Source | Cách truyền | Sink | Kỳ vọng v1 | Đánh giá |
|---|---|---|---|---|---|
| P01 | request.getParameter("url") | Trực tiếp | getForObject | Match | True positive candidate |
| P02 | request.getHeader("X-Callback-Url") | Biến local | getForObject | Match | True positive candidate |
| P03 | getParameter("url") | Hai aliases local | getForObject | Match | True positive candidate |
| N01 | Hằng server-owned | Biến local | getForObject | Không match | True negative |
| N02 | Có source nhưng sink dùng hằng khác | Hai biến | getForObject | Không match | True negative |
| N03 | Source đọc nhưng không gọi HTTP client | Không có | Không có | Không match | True negative for this rule |
| G01 | @RequestParam String url | Trực tiếp | getForObject | Không chắc bắt | Source coverage gap |
| G02 | @RequestBody DTO.url | Getter | getForObject | Không chắc bắt | DTO/model gap |
| G03 | JSON node.get("callback") | Getter | getForObject | Không chắc bắt | Input-model gap |
| G04 | Queue message URL | Map/DTO | getForObject | Không chắc bắt | Async source gap |
| G05 | request.getParameter("callbackUrl") | Biến local | getForObject | Không match theo source v1 | Deliberate false-negative class |
| G06 | getParameter("url") | Local | getForEntity | Không match theo sink v1 | Sink gap |
| G07 | getParameter("url") | Local | exchange | Không match theo sink v1 | Sink gap |
| G08 | getParameter("url") | Local | WebClient.uri | Không match theo sink v1 | Sink gap |
| G09 | getParameter("url") | Gọi helper method trung gian | getForObject | Phụ thuộc engine | Interprocedural gap |
| G10 | getParameter("url") | Field/collection alias | getForObject | Phụ thuộc engine | Propagation gap |
| R01 | Client chọn key, server tra mapping fixed URI | Mapping | getForObject | Không match nếu không dùng source v1 tại sink | Sửa tốt trong phạm vi |
| R02 | validateUrl(raw) chỉ trim/normalize | Wrapper | getForObject | Có thể vẫn match | Không phải sanitizer thật |
| R03 | Client URL so bằng substring "trusted" | Dynamic | getForObject | Có thể match | Chính sách đích yếu |
| R04 | Có redirect từ URL đã cho phép sang host khác | Sau HTTP call | getForObject | Static rule không đủ | Runtime control gap |

**G01–G10 không được gắn ok** chỉ vì rule v1 không báo. **G = gap/unsupported**, không phải negative security proof. Có thể dùng các annotations **todoruleid** để ghi expected enhancement trong fixture, nhưng Semgrep test **không coi todoruleid là điều kiện fail**; phải có tracking riêng cho những missing capabilities.

### 13.1. Positive kiểm dataflow thực, không chỉ trùng từ khóa

Ví dụ:

~~~java
String input = request.getParameter("url");
String copy = input;
String finalDestination = copy;

// ruleid: internal-api-untrusted-url-to-http
return http.getForObject(finalDestination, String.class);
~~~

Nếu biến **finalDestination** bị khai báo trong method khác hoặc trả về từ wrapper, kết quả CE có thể khác do hạn chế interprocedural. Bài thực hành không hứa hẹn kết quả khi vượt phạm vi source→local assignment.

### 13.2. Negative kiểm flow không liên quan

~~~java
String irrelevant = request.getParameter("url");
String target = "https://catalog.example.test/status";

// ok: internal-api-untrusted-url-to-http
return http.getForObject(target, String.class);
~~~

Dù có source trong cùng method, **target** vẫn là URL server-owned không phụ thuộc input. Nếu rule flag negative này, xem có lỗi về **source exactness, sink focus, propagation** hoặc cách fixture được viết.

## 14. Test-first: red → green → refactor → guard regressions

~~~mermaid
flowchart TD
    POLICY["Define security behavior"] --> FIX["Write positive/negative fixtures"]
    FIX --> RED["Run tests: expected failures for new cases"]
    RED --> RULE["Write or update rule"]
    RULE --> GREEN{"All required rule tests pass?"}
    GREEN -- "No" --> DEBUG["Inspect AST, flow, matching locations"]
    DEBUG --> RULE
    GREEN -- "Yes" --> CORPUS["Try representative repository corpus"]
    CORPUS --> FP["Triage TP/FP/FN and record gaps"]
    FP --> FREEZE["Pin rule version and add CI checks"]
    FREEZE --> MONITOR["Review after API/library/engine changes"]
~~~

Bắt đầu bằng **fixtures có oracle rõ** trước khi tinh chỉnh rule. Nếu người viết rule chỉ nhìn vài true positives, họ có thể vô tình tạo một pattern báo mọi HTTP call.

### 14.1. Quy trình từng vòng

1. Đọc code thực ở API nội bộ, xác định source và sink **có cơ sở**.
2. Chọn mục tiêu nhỏ: RestTemplate.getForObject, hai request-source conventions.
3. Viết fixture **positive** và **negative**.
4. Chạy test; chưa có rule hoặc rule sơ khai sẽ không đáp ứng expected annotations.
5. Viết rule v1 với mode taint.
6. Validate YAML và chạy test.
7. Nếu missed match, kiểm rule, fixture, filenames và Semgrep CLI version.
8. Nếu unexpected match, kiểm metavariable scope/taint propagation.
9. Chạy trên mẫu source thực đã được phép, ghi false positives và false negatives.
10. Thêm fixture cho mỗi bug report, rồi sửa rule (không chỉ suppress).
11. Pin rule ID/version, review và đưa vào CI ở chế độ cảnh báo.
12. Khi đủ độ chính xác và owner thống nhất policy, cân nhắc blocking.

### 14.2. Không sửa test chỉ để pass

Nếu rule bỏ sót một source được policy yêu cầu, **không xóa ruleid annotation** rồi tuyên bố test pass. Nếu negative bị flag, đừng tự thêm **nosemgrep** vào fixture để giấu bất đồng. Thay đổi fixture phải có rationale từ security requirement hoặc evidence code context.

### 14.3. Dùng test TODO đúng mục đích

Semgrep hỗ trợ:

- **ruleid:** finding **phải** xuất hiện.
- **ok:** finding **không được** xuất hiện.
- **todoruleid:** muốn hỗ trợ trong tương lai, hiện **chưa buộc** test fail.
- **todook:** muốn tránh báo trong tương lai, hiện **chưa buộc** test fail.

Các TODO không được coi là đã đạt acceptance criteria. Theo dõi thành **known gaps** với owner và phiên bản dự kiến.

## 15. Debug một test bị miss: đi từ cú pháp đến dataflow

Giả sử **P02** không được báo, dù developer nghĩ header đã được nhận diện.

### 15.1. Kiểm trước tiên

- File rule có đuôi **.yaml** hoặc **.yml** được Semgrep tìm đúng không?
- Fixture Java có cùng **basename** và extension **.java**?
- ID trong **ruleid** khớp hoàn toàn rule ID, phân biệt chữ hoa/thường?
- Comment đứng **ngay trước sink line**?
- Java code được parser hiểu, không có syntax error?
- Source header string dùng đúng **"X-Callback-Url"**, phân biệt case?
- Method thực sự gọi **getForObject**, không phải **getForEntity**?
- Có **--exclude** hay **.semgrepignore** làm bỏ fixture?
- Semgrep CLI/engine đủ hỗ trợ pattern-sinks + focus-metavariable?
- Có error trong scan logs bị bỏ qua vì CI cấu hình continue-on-error?

### 15.2. Dùng scan JSON để xem vị trí match

~~~bash
semgrep scan \
  --config rules/internal-api-untrusted-url-to-http.yaml \
  --json \
  --output semgrep-debug.json \
  rules/internal-api-untrusted-url-to-http.java
~~~

Lệnh này để **đọc kết quả rule**, không thay thế **semgrep test**: JSON findings có thể xuất hiện nhưng unit test vẫn fail nếu sai dòng annotation.

### 15.3. Dùng Semgrep AST/debug mode theo version

Một số CLI hỗ trợ options như **--dump-ast**, **--dataflow-traces** hoặc output tracing trong engine tương ứng. Kiểm **semgrep scan --help** của bản đang dùng trước khi chạy; không xem các debug flags là giao diện ổn định trên mọi version.

### 15.4. Phân biệt parser mismatch với flow mismatch

| Quan sát | Khả năng |
|---|---|
| Không match bất kỳ source nào | Pattern Java syntax/call API khác |
| Source match nhưng sink không match | Method name/overload/receiver pattern |
| Source và sink đều match riêng nhưng không báo | Taint flow propagation/scope |
| Một test negative bị flag | Source quá rộng hoặc taint bị lan sai |
| Vài files báo parser error | Language syntax/version chưa hỗ trợ |
| Test pass nhưng repo không có finding | Repo dùng API ngoài scope rule v1 |

**Không đổ mọi missed finding cho Semgrep engine.** Một source/sink định nghĩa quá hẹp là lựa chọn của tác giả rule và phải được nêu công khai.

## 16. Debug unexpected finding: false positive và analyst triage

Giả sử một object không phải RestTemplate có method getForObject, được truyền một URL nhưng không thực hiện network request. Rule v1 vẫn có thể flag vì sink pattern chỉ xét **method name**.

### 16.1. Ví dụ thư viện nội bộ có method trùng tên

~~~java
class FakeCache {
    String getForObject(String key, Class<String> type) {
        return key;
    }
}

String key = request.getParameter("url");
FakeCache cache = new FakeCache();

// The sink pattern may match this call even though no HTTP is made.
cache.getForObject(key, String.class);
~~~

Nếu dùng rule v1, đây là một **potential false positive** khi sink thực sự không có outbound HTTP. Reviewer xác minh type/implementation; nếu là code library wrapper mà bên trong thực hiện outbound request, nó vẫn có rủi ro.

### 16.2. Ba cách xử lý

1. **Tighten sink by type** bằng syntax typed metavariable khi engine Java support và fixtures chứng minh đúng; không viết type constraint chưa test.
2. **Giới hạn scope path/package** nơi HTTP clients được dùng, nhưng không được bỏ risk trong modules khác.
3. **Giữ rule như review signal** cho đến khi đủ precision, thay vì dùng blocker để ngăn mọi PR.

### 16.3. Không gọi mọi báo cáo thiếu exploit là false positive

Một code path có source→HTTP sink thật nhưng network deny hiện ngăn outgoing request **không phải false positive về dataflow**. Nó là candidate với **compensating control**, residual risk và threat model cần review. Sai phân loại này sẽ làm số liệu false-positive rate không phản ánh chất lượng rule.

### 16.4. Ghi false-positive ticket mẫu

~~~yaml
findingReview:
  ruleId: internal-api-untrusted-url-to-http
  sourceCommit: "DEMO-SHA"
  file: "src/main/java/demo/api/CacheController.java"
  sinkReceiverType: "FakeCache"
  expectedActualBehavior: "No network request"
  classification: "FALSE_POSITIVE"
  explanation: "Method name matches, receiver is a local cache API"
  proposedRuleChange: "Constrain sink receiver to known HTTP client"
  reviewer: "appsec-reviewer"
  regressionFixtureId: "FP-CACHE-001"
~~~

## 17. Những false negatives quan trọng của rule v1

Một taint rule có thể pass toàn bộ fixtures của nó nhưng **vẫn bỏ sót** những biến thể chưa nằm trong test matrix.

### 17.1. Controller lấy tham số bằng annotation Spring

~~~java
@GetMapping("/internal/v1/preview")
public String preview(@RequestParam("url") String url) {
    return http.getForObject(url, String.class);
}
~~~

Ở đây không có lời gọi **request.getParameter("url")**; v1 có thể bỏ sót, dù về mặt logic URL vẫn do client điều khiển. Muốn hỗ trợ, cần model **parameter annotation** là source, dùng Semgrep pattern phù hợp Java AST/taint hoặc CodeQL dataflow modeling. **Không tự tin rằng getParameter pattern đã bao quát @RequestParam**.

### 17.2. JSON DTO nhận dữ liệu từ @RequestBody

~~~java
record PreviewRequest(String url) {}

@PostMapping("/internal/v1/preview")
public String preview(@RequestBody PreviewRequest payload) {
    return http.getForObject(payload.url(), String.class);
}
~~~

Đây là source khác, có thể cần pattern taint cho **Spring request bodies/getters**, nhiều hơn một tên field. Nếu DTO được validate ở framework level, việc validate chỉ null/format **chưa chứng minh destination allowlisted**.

### 17.3. Một HTTP client sink khác

~~~java
String url = request.getParameter("url");
return http.getForEntity(url, String.class).getBody();
~~~

v1 chỉ có getForObject nên không match; đây là **sink coverage gap**, không phải code an toàn.

### 17.4. Cross-method propagation

~~~java
String url = request.getParameter("url");
return loadPreview(url);

// In another method/class:
String loadPreview(String dest) {
    return http.getForObject(dest, String.class);
}
~~~

Semgrep CE dataflow thường bị giới hạn theo function/method; tình huống này có thể không match. Muốn theo interprocedural, kiểm engine/license/version hoặc dùng CodeQL custom query/framework model.

### 17.5. HTTP client wrapper

~~~java
String url = request.getParameter("url");
return internalHttpClient.fetch(url);
~~~

Nếu **fetch** trong service khác dùng RestTemplate bên trong, v1 không match sink tại call site. Có thể bổ sung **$CLIENT.fetch($DEST)** làm sink nếu team xác nhận wrapper thật sự là outbound HTTP; đừng đánh mọi fetch method là nguy hiểm.

## 18. Mở rộng rule v2 theo bằng chứng: thêm một sink

Sau khi các tests v1 đã pass, thêm support cho **RestTemplate.getForEntity** là bước mở rộng hợp lý. Bắt đầu bằng fixture:

~~~java
public String viaEntity(HttpServletRequest request) {
    String url = request.getParameter("url");

    // ruleid: internal-api-untrusted-url-to-http
    return http.getForEntity(url, String.class).getBody();
}
~~~

Rồi sửa **duy nhất pattern-sinks**:

~~~yaml
pattern-sinks:
  - patterns:
      - pattern: $CLIENT.getForObject($DEST, ...)
      - focus-metavariable: $DEST
  - patterns:
      - pattern: $CLIENT.getForEntity($DEST, ...)
      - focus-metavariable: $DEST
~~~

**Đoạn này là phần thay thế, không phải một rule YAML độc lập.** Dùng với nội dung ở mục 6, giữ source patterns và metadata không đổi.

### 18.1. Kỳ vọng sau mở rộng

- Mọi tests v1 vẫn pass.
- Fixture getForEntity mới bị flag.
- Một constant getForEntity **không bị flag**.
- False positive từ object trùng method name được triage.
- Rule không tạo sự bùng nổ matches ở non-HTTP clients.
- Scan performance và error count vẫn chấp nhận được.

### 18.2. Không bật mọi sink trong một commit

RestTemplate.exchange có overloads cho String URL, URI, RequestEntity. WebClient dùng builder chain/URI templates. Thêm chúng từng nhóm, có **positive/negative fixtures riêng cho từng overload**, thay vì một pattern generic **$OBJ.$METHOD($URL, ...)** báo tất cả calls.

### 18.3. Khi nào cần đổi rule ID?

Nếu chỉ mở rộng hợp lý trong cùng policy, có thể giữ ID và version hóa rule commit. Nếu nghĩa của rule chuyển từ “URL từ hai HTTP sources” sang “mọi untrusted request body/queue flow tới toàn bộ network sinks”, xem xét tách rules theo framework/API để tránh một detector quá rộng khó triage.

## 19. Sanitizers: dễ tạo false negative nếu model sai

Semgrep hỗ trợ **pattern-sanitizers** để đánh dấu dữ liệu đã được chuyển thành an toàn. Tuy nhiên, việc gọi hàm **validateUrl** có thể chỉ kiểm cú pháp và **không đủ bảo vệ SSRF**.

### 19.1. Anti-pattern sanitizer

~~~java
String url = request.getParameter("url");
String normalized = url.trim(); // Not an SSRF sanitizer.
return http.getForObject(normalized, String.class);
~~~

Một string được trim vẫn do client chọn destination.

### 19.2. Cần xác nhận mọi điều kiện trước khi model sanitizer

- Input không chọn arbitrary scheme/host/port.
- Đích nằm trong **server-owned allowlist** đúng business requirement.
- Nếu accept domain, so exact normalized names, không substring.
- DNS và resolved IP policy được enforce lúc kết nối, giảm TOCTOU/rebinding.
- Redirect hoặc bị tắt, hoặc mỗi redirect kiểm lại destination policy.
- Không tự forward secrets tới untrusted host.
- Egress firewall/identity least privilege và logs có evidence.
- Negative tests gồm host khác, malformed URI, redirect, resolved IP ngoài policy.
- Hàm được code-reviewed, không chỉ tên hàm mang nghĩa “approved”.

### 19.3. Nếu thêm sanitizer, test cả đường bypass

Đừng test riêng “hàm ApprovedDestinations.resolve không báo” mà bỏ qua trường hợp **resolve chỉ return raw input khi key lạ**. Bổ sung negative controls cho hàm thật an toàn và **positive cases** cho những đầu vào mà validator không xử lý được.

### 19.4. Sanitizer không thay runtime network control

Static analysis kiểm source và patterns; không thực thi DNS/network. OWASP khuyến nghị defense-in-depth cho SSRF: **destination allowlist, IP/DNS handling, redirects, egress restrictions và credentials** theo threat model. Kết luận an toàn phải có **code review + runtime controls + security tests**.

## 20. Phân loại finding và lưu bằng chứng triage

Một sơ đồ quyết định:

~~~mermaid
flowchart TD
    A["Semgrep finding"] --> B{"Scan complete and source/sink real?"}
    B -- "No" --> X["Tool/rule issue: INCOMPLETE or FP"]
    B -- "Yes" --> C{"Untrusted value actually reaches network URL?"}
    C -- "No" --> FP["False positive + source evidence"]
    C -- "Yes" --> D{"Server-owned destination/egress controls verified?"}
    D -- "No" --> FIX["Confirmed candidate: remediate and test"]
    D -- "Yes" --> R["Residual risk review; not automatically FP"]
    R --> E{"Risk owner decision"}
    E -- "Fix" --> FIX
    E -- "Time-boxed accept" --> ACC["Approved exception + expiry"]
    X --> RET["Adjust rule and add fixture"]
    FP --> RET
    FIX --> RET
~~~

### 20.1. Triage record mẫu

~~~yaml
# Nội bộ minh họa, không phải native Semgrep JSON.
findingId: "DEMO-FINDING-001"
ruleId: "internal-api-untrusted-url-to-http"
sourceSha: "DEMO-SHA"
semgrepVersion: "RECORD_ACTUAL"
engineEdition: "RECORD_ACTUAL"
source:
  call: "request.getHeader(X-Callback-Url)"
  line: 34
sink:
  call: "RestTemplate.getForObject(destination, String.class)"
  line: 39
  receiverTypeVerified: true
codePath:
  deployment: "internal-preview-api"
  trustBoundary: "upstream service passes user influenced header"
network:
  egressPolicyReviewed: false
  redirectPolicyReviewed: false
classification: "NEEDS_REVIEW"
evidence: "restricted://appsec/DEMO-FINDING-001"
owner: "catalog-team"
nextAction: "Review destination policy and fix unsafe routing"
~~~

### 20.2. Không ghi những thứ không biết

Nếu chưa kiểm network egress, dùng **unknown/not-reviewed**, không ghi “blocked by firewall” theo suy đoán. Nếu source/sink trong cùng method thật nhưng code path không deploy, ghi **deployment evidence** để quyết định scope, không tự gắn FP mà thiếu chứng cứ.

## 21. Đo độ chính xác trên fixtures trước khi dùng toàn bộ repo

Khi có bộ labeled fixtures, xác định:

- **TP:** finding đúng tại fixture được định nghĩa unsafe.
- **FP:** finding tại fixture được xác định safe.
- **FN:** fixture unsafe nhưng rule không báo.
- **TN:** fixture safe và rule không báo.

\[
\operatorname{Precision} = \frac{TP}{TP+FP},\qquad
\operatorname{Recall} = \frac{TP}{TP+FN}
\]

### 21.1. Ví dụ sau mở rộng tập case

~~~text
Positive fixtures with expected detection: 12
  Found: TP=10
  Missed: FN=2

Negative fixtures: 10
  Incorrectly flagged: FP=1
  Correctly silent: TN=9

Precision = 10/(10+1) = 90.9%
Recall    = 10/(10+2) = 83.3%
~~~

Đây là **số liệu giả**, không phải kết quả chạy Semgrep. Phải công bố các cases included/excluded, **engine/version, labels, fixture limitations**. Không lấy precision/recall từ một bộ 5 test cases rồi suy khả năng phát hiện trên production tương ứng.

### 21.2. Các thành phần còn cần đo

| Metric | Giải thích | Vì sao cần |
|---|---|---|
| Test pass ratio | Expected annotations đạt | Regression của rule |
| Precision trên labeled fixtures | Mức noise | Quyết định blocking |
| Recall trên labeled fixtures | Các variants đã model được | Biết gaps |
| Source-file coverage | Files Java thực sự parsed | Tránh scan rỗng |
| Parser/error count | Tool health | Không hiểu 0 findings sai |
| Match density | Findings/1000 LOC hoặc file | Phát hiện bùng nổ FP |
| Time-to-triage | Thời gian reviewer xử lý | Chi phí vận hành |
| False-positive reopening | Những quyết định bị sửa | Chất lượng review |
| Source/sink variants missing | Gaps theo API | Roadmap rule v2 |
| Scan duration | Performance | Budget CI |

### 21.3. Khi mẫu số bằng 0

Nếu TP+FP=0, **precision không xác định**, không tự báo 100%. Nếu TP+FN=0 vì không có positive fixtures, **recall không xác định**. Bổ sung fixtures có ground truth thay vì làm đẹp dashboard.

## 22. Xác định điều kiện chặn CI: không nhầm lỗi scan với finding

Khi dùng **semgrep scan** với config local, behavior mặc định có thể **không trả nonzero chỉ vì có findings**. Dùng **--error** khi policy chủ ý yêu cầu fail trên findings (kiểm CLI phiên bản đang pin).

~~~bash
# Lab demo: fail when matching findings occur.
semgrep scan \
  --config rules/internal-api-untrusted-url-to-http.yaml \
  --error \
  src/main/java
~~~

**Không dùng --error trên production code chưa triage mà không có plan**; một custom rule độ chính xác thấp sẽ khiến CI khó vận hành. Trước khi block, chạy monitor-only và thu dữ liệu TP/FP.

### 22.1. Các trạng thái CI cần phân biệt

| Tình huống | Kết luận |
|---|---|
| Rule YAML valid, tests pass, scanner complete, 0 findings | PASS_NO_FINDINGS_IN_SCOPE |
| Rule YAML invalid | INCOMPLETE/CONFIG_ERROR |
| Fixture tests fail | RULE_REGRESSION |
| Scanner crashed/timeout/parse critical error | INCOMPLETE |
| Scanner skipped toàn source vì excludes | COVERAGE_GAP |
| Scanner complete, findings có thật và block policy | FAIL_PENDING_FIX |
| Findings cần review và policy chưa cho block | REVIEW |
| Finding được chứng minh FP | FALSE_POSITIVE_VERIFIED |
| Rủi ro thật được chấp nhận có phê duyệt | RISK_ACCEPTED, không Fixed |
| Rule/CI bị sửa trong cùng PR để bỏ kiểm | POLICY_CHANGE_REQUIRES_REVIEW |

**Không biến lỗi cấu hình thành “0 findings”**. Điều này quan trọng hơn việc pipeline hiển thị màu xanh.

### 22.2. Vì sao cần chạy test rule trước scan code?

Nếu update rule vô tình làm mất sink pattern, scan code có thể trả 0 findings; pipeline chỉ kiểm alerts sẽ tự xanh. **Unit test rule với positive fixture** phát hiện regression này trước khi dùng scan result.

### 22.3. Rule tests không thay hết các phép kiểm an ninh

Semgrep test chỉ đánh giá detection của quy tắc trên **source fixtures**. Nó không khởi động Spring, không gửi HTTP request và không chứng minh egress policy. Nên có một job độc lập chạy **security integration tests** và DAST trên sandbox khi cần.

## 23. Tích hợp GitHub Actions: test rule rồi mới scan application

Một workflow minh họa cho repository Java/Spring:

~~~yaml
# .github/workflows/sast-custom-rule.yml
# Learning example. Pin action versions and Semgrep dependencies
# to approved immutable revisions in production.
name: Custom internal API SAST rule

on:
  pull_request:
  push:
    branches:
      - main

permissions:
  contents: read

jobs:
  semgrep-custom-rule:
    runs-on: ubuntu-latest
    timeout-minutes: 15

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Install Semgrep
        run: |
          python -m pip install semgrep
          semgrep --version

      - name: Validate custom rule
        run: |
          semgrep validate \
            --config rules/internal-api-untrusted-url-to-http.yaml

      - name: Unit-test detection cases
        run: |
          semgrep test rules/

      - name: Scan application source
        run: |
          semgrep scan \
            --config rules/internal-api-untrusted-url-to-http.yaml \
            --json \
            --output semgrep-internal-api.json \
            --error \
            src/main/java

      - name: Preserve redacted scan report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: semgrep-internal-api
          path: semgrep-internal-api.json
          if-no-files-found: warn
          retention-days: 7
~~~

**Lưu ý vận hành trước khi sử dụng:**

- Đây là **mẫu workflow giảng dạy, chưa được chạy**; chỉnh source directory, CLI version, permissions và artifact retention.
- Bước **pip install semgrep** chưa pin phiên bản. Trong production cần pin **phiên bản + dependency hashes hoặc container digest** được phê duyệt.
- Action refs **@v4** là major tags; yêu cầu supply-chain nghiêm nên pin **full commit SHA**.
- Các bước **validate/test** dùng fixtures; **scan** chỉ quét **src/main/java** để positive fixture không làm fail PR.
- **--error** làm findings ảnh hưởng exit code, có thể chặn PR. Rollout nên bắt đầu monitor-only nếu chưa đủ triage/precision.
- Với PR từ fork/untrusted contributor, không truyền production secrets hoặc privileged token; code scanning mẫu này không cần token đặc quyền.
- Nếu cả rule YAML, fixture và workflow được thay trong cùng PR, phải có **CODEOWNERS/AppSec review** và protected-branch controls. Không tin hoàn toàn vào PASS khi chính tác giả PR được sửa ngưỡng policy.
- Artifact report có thể chứa source excerpts; áp **ACL, redaction và retention**.
- Scanner timeout/parser failures phải là **INCOMPLETE**, không dùng continue-on-error để làm màu xanh giả.

### 23.1. Rollout theo độ tin cậy

| Giai đoạn | Cách chạy | Tiêu chí chuyển |
|---|---|---|
| Local lab | Validate + test annotated fixtures | Tests đạt |
| Shadow scan | Quét một repo mẫu, không block | Triage FP/FN/gaps |
| Team pilot | Cảnh báo trên PR với SLA review | Precision/time budget đạt |
| Blocking new findings | Theo severity/policy được duyệt | AppSec sign-off |
| Multi-repository rollout | Rộng dần theo language/framework | Coverage và capacity verified |
| Maintenance | Re-test khi version/rule thay | Regression suite ổn định |

### 23.2. SARIF và CI annotations

Semgrep có thể xuất **JSON/SARIF** theo CLI. Muốn upload vào dashboard code-scanning, cần cấu hình output format và bước upload đúng provider/permissions. **SARIF findings list không phải scanned-file manifest**; report upload thành công cũng không tự chứng minh rule test, scanner health và coverage đều đạt.

## 24. Một pipeline SAST không phụ thuộc GitHub

~~~mermaid
flowchart TD
    PR["Commit/PR under review"] --> SHA["Checkout exact SHA"]
    SHA --> VALIDATE["Validate YAML"]
    VALIDATE --> TEST["Semgrep test fixture annotations"]
    TEST --> SCAN["Scan application source"]
    SCAN --> DIAG["Check diagnostics/coverage/results"]
    DIAG --> GATE{"Security policy decision"}
    GATE -- "No blocking issue, complete" --> PASS["PASS for tested scope"]
    GATE -- "Confirmed issue" --> FAIL["FAIL/REVIEW"]
    GATE -- "Tool error" --> INCOMPLETE["INCOMPLETE"]
    PASS --> DAST["Other SAST/DAST/integration checks"]
    DAST --> RELEASE["Release decision"]
~~~

### 24.1. Policy pseudocode

~~~text
function decide(ruleValidation, ruleTests, sourceScan, findings):
    if ruleValidation != SUCCESS:
        return RULE_CONFIG_ERROR

    if ruleTests.requiredPositiveCasesMissed > 0:
        return RULE_REGRESSION

    if ruleTests.requiredNegativeCasesFlagged > 0:
        return RULE_REGRESSION

    if sourceScan.status != COMPLETE:
        return INCOMPLETE

    if sourceScan.commit != expectedCommit:
        return STALE_RESULT

    if sourceScan.requiredFileCoverage < approvedFloor:
        return COVERAGE_GAP

    for finding in findings:
        if finding.isBlockingByPolicy and not finding.hasValidException:
            return FAIL

    return PASS_FOR_TESTED_SCOPE
~~~

Đây là **pseudocode**, không phải code chạy. Khi áp dụng, chuẩn hóa các trạng thái riêng cho scanner failure, rule regression, uncovered source, risk exception và confirmed vulnerability.

### 24.2. PR diff và full-scan khác nhau

Một PR scan chỉ trên **changed files** có thể nhanh và hữu ích, nhưng không thay **full repository baseline**. Kết quả “no new issues” không chứng minh mọi pre-existing SSRF code path đã được sửa. Lên lịch full scan và ghi freshness/source SHA.

### 24.3. Những trigger phải chạy lại test rule

- Source/sink patterns thay đổi.
- Java/Spring/HTTP-client upgrade hoặc API đổi overload.
- Semgrep parser/engine version thay.
- Ruleset/baseline import thay.
- Ignore paths, test-source classification hoặc CI config đổi.
- Sanitizer definitions đổi sau code review.
- Framework controller lấy input bằng annotation khác.
- Service chuyển từ RestTemplate sang WebClient.

**Không chỉ test rule khi lần đầu viết.** Nâng cấp analyzer có thể tăng/giảm matches mà application code không thay đổi.

## 25. So sánh Semgrep với CodeQL cho cùng security requirement

Hai công cụ đều thuộc **SAST**, nhưng rule language và dataflow modeling khác nhau. Không sao chép YAML Semgrep vào CodeQL và giả sử engine sẽ hiểu.

| Khía cạnh | Semgrep custom rule | CodeQL custom query |
|---|---|---|
| Ngôn ngữ quy tắc | YAML + AST/taint patterns | QL query/predicate/dataflow models |
| Mô hình nguồn | pattern-sources | Source node/query-specific source model |
| Mô hình sink | pattern-sinks | Sink node, argument index và call model |
| Local assignment | Engine taint xử lý | Dataflow library xử lý theo query |
| Interprocedural | Tùy CE/Pro/engine | Global dataflow có thể theo paths khi modeled |
| Unit rule tests | ruleid/ok fixtures với Semgrep | CodeQL query test convention |
| Cần build Java? | Semgrep AST source thường không bắt buộc build | CodeQL extraction/build mode tùy project |
| Findings | CLI JSON/SARIF | Query results/SARIF |
| Runtime exploit proof | Không | Không |

### 25.1. Map rule sang thiết kế CodeQL

~~~text
Semgrep:
  source: req.getParameter("url")
  source: req.getHeader("X-Callback-Url")
  sink: RestTemplate.getForObject argument 0
  flow: local assignment/alias
  result: request-derived destination reaches HTTP client

CodeQL design:
  source = dataflow expression returning query/header value
  sink = destination argument at actual RestTemplate method call
  flow = local or global dataflow between these nodes
  output = source/sink location, path, message, security metadata
~~~

Đây là **đặc tả khái niệm, không phải QL code có thể chạy**. Người học muốn mở rộng phải dùng **CodeQL Java libraries/docs đúng version**, dựng database và query tests, không tự giả QL import hay API signatures.

### 25.2. Khi nào dùng CodeQL hỗ trợ?

- Flow đi qua controller → service → repository/client wrapper.
- Source là Spring parameter annotation/DTO mà rule Semgrep v1 chưa model.
- HTTP client có nhiều overloads, receiver types khó phân biệt.
- Cần trace dạng path và triage toàn ứng dụng.
- Organization đã có CodeQL database/query suite trên CI.

Cũng phải xem **limitations**: library models, Kotlin build mode, generated code và query precision. Không có công cụ nào tự bảo đảm mọi taint path được nhận diện.

### 25.3. Không cộng trùng findings

Nếu Semgrep và CodeQL cùng báo một đoạn **header→RestTemplate**, báo **một root cause với hai source findings**, không đếm thành hai vulnerabilities riêng nếu remediation trùng. Tuy nhiên, nếu các paths dẫn đến endpoints khác nhau có impact khác, cần giữ instance provenance và đánh giá riêng.

### 25.4. Coverage của quy tắc không đồng nghĩa file coverage

Một tool có thể parse 100% Java files nhưng custom rule chỉ cover **getParameter/getHeader named sources** và một method sink. Báo song song **analyzed file coverage**, **source family coverage**, **sink family coverage**, **fixture recall**.

## 26. ZAP bổ trợ runtime: kiểm logic mà SAST không thể kết luận

**OWASP ZAP** quan sát HTTP request/response của ứng dụng thực đang chạy. Trong bài này, nó có thể làm proxy giúp tester xác minh **API internal authorization, request validation** và một phần DAST trên một **sandbox được cấp phép**.

### 26.1. Setup an toàn

~~~mermaid
flowchart LR
    TEST["Authorized ZAP/test harness"] --> API["Internal API sandbox"]
    API --> MAP["Server-owned destination catalog"]
    MAP --> ALLOW["Allowed internal test sink"]
    API --> FW["Egress deny policy"]
    FW --> BLOCK["Unapproved destination blocked"]
    API --> LOG["Restricted redacted evidence"]
~~~

Không gửi payload tới internal/third-party production services, cloud metadata hoặc host chưa được ủy quyền. Dùng **test sink do nhóm kiểm soát**, identity giả, rate cap, request budget và cleanup.

### 26.2. Runtime security checks

| Case | Test input | Expected |
|---|---|---|
| D01 | destinationKey=catalog | Server gọi approved sink |
| D02 | destinationKey=unknown | Denied, no outbound |
| D03 | Kèm X-Callback-Url không nằm allowlist | Header không đổi destination |
| D04 | Identity thiếu quyền | Denied trước outbound call |
| D05 | Đích hợp lệ trả redirect ra host khác | Redirect bị tắt/kiểm lại |
| D06 | Test resolver trả địa chỉ ngoài chính sách | Kết nối bị chặn |
| D07 | Bearer token hết hạn | Không gọi downstream |
| D08 | JSON body thiếu required field | Validation error, no side effect |
| D09 | Request lặp đúng quota | Không tạo state bất thường |
| D10 | Internal sink trả marker A_ONLY_TEST | Response không rò dữ liệu tenant khác |

### 26.3. Negative và positive controls

Một test “URL ngoài allowlist bị chặn” không đủ nếu **mọi request đều bị firewall chặn**, hoặc API không deploy. Bắt buộc chứng minh **approved key gọi thành công tới approved sink**, sau đó kiểm **unapproved key không tạo outbound**.

### 26.4. Không dùng ZAP 0 alerts để kết luận code an toàn

- ZAP có thể không authenticated.
- Route internal không thể truy cập từ runner.
- Active scan chưa được bật hoặc policy cấm.
- URL source nằm trong queue chứ không phải HTTP route đang quét.
- Network deny có thể che candidate path nhưng code vẫn risky.
- Business rules về tenant/role không có generic scanning oracle.

**Kết luận cần kết hợp** SAST review, safe runtime controls, integration security assertions và risk triage.

## 27. Mở rộng áp dụng cho nhiều API và thư viện

Trong tổ chức thật, một custom rule v1 có thể không phủ:

- WebClient/Java HttpClient/OkHttp.
- Spring @RequestBody DTO, @RequestParam annotation, GraphQL args.
- Kafka/queue event payloads.
- URL input từ database do khách hàng chỉnh.
- HTTP wrapper trong shared library.
- API version/route mới.
- Code Kotlin hoặc framework không phải Java/Spring.

### 27.1. Một quy trình rollout nhiều repo

1. Inventory các Java services thực sự dùng RestTemplate.
2. Phân nhóm source conventions theo framework/DTO/request.
3. Phân nhóm HTTP client sink families/overloads.
4. Chọn representative positive/negative fixtures cho mỗi nhóm.
5. Chạy rule trên authorized sample repos, đo TP/FP/FN.
6. Review compiler/parser errors và skipped sources.
7. Pin rule versions và quyền chỉnh sửa.
8. Chọn monitor-only hoặc blocking theo risk/precision.
9. Lập backlog mở rộng source/sink support.
10. Review sau mỗi library/engine upgrade.

### 27.2. Không tắt rule toàn tổ chức vì một false positive

Một finding **FakeCache.getForObject** không làm mọi **RestTemplate.getForObject** an toàn. Nên tinh chỉnh receiver type, issue-level exception hoặc scope riêng với evidence, thay vì deactivate toàn rule.

### 27.3. Đo coverage đúng ý nghĩa

~~~text
Eligible Java source files: 180
Fully parsed with custom rule: 165
Skipped by config: 8
Parse/time errors: 7

Strict source-file coverage = 165/180 = 91.7%

Known input source families: 7
Source families modeled in v1: 2/7

Known HTTP sink families: 5
Sink families modeled in v1: 1/5

Conclusion:
  File coverage high, semantic source/sink support still narrow.
~~~

Số liệu giả. **91,7% file coverage không nghĩa 91,7% SSRF vulnerabilities sẽ bị phát hiện.** Cần report rule model capabilities riêng.

## 28. Bảo vệ chính rule/fixture và pipeline khỏi accidental bypass

Các thay đổi có thể làm detector im lặng:

- Xóa một source pattern.
- Xóa sink pattern hoặc đổi method.
- Thay **ruleid** fixture thành **ok**.
- Bỏ **semgrep test** khỏi CI.
- Thêm **nosemgrep** trên source nguy hiểm.
- Mở rộng ignored paths.
- Bật continue-on-error cho scanner.
- Đổi HTTP library mà không đổi rule.
- Chỉ quét test directory, bỏ src/main.
- Dùng report cũ cho commit mới.

### 28.1. Policy controls

- **CODEOWNERS/AppSec review** với rules, ignores, fixture và CI workflow.
- Protected branches và required status checks.
- Báo rule ID, rule hash, engine version và source SHA.
- Review diff của annotations khi unit tests đổi.
- Không cho untrusted PR jobs truy cập production secrets.
- Có external policy gate khi exception/waiver cần approval.
- Khi bỏ một sink, bắt buộc giải thích vì sao risk đã hết hoặc có detector khác.

### 28.2. Mutation tests trên bản lab

Thử làm hỏng **bản copy** của rule, không sửa policy đang dùng:

- Xóa getHeader source → P02 phải bị **missed**, semgrep test fail.
- Xóa getForObject sink → P01/P02/P03 không match, test fail.
- Bỏ focus hoặc đổi source exactness → negative fixtures có thể fail.
- Thêm getForEntity sink cùng positive/negative fixture → test suite mở rộng phải pass.
- Đổi Java HTTP client API → audit gaps và plan cập nhật.

**Một bộ positive fixtures tốt có thể phát hiện regression khi chính rule bị thay đổi**; đó là lý do phải test rule trước scan ứng dụng.

## 29. Chi phí vận hành: giảm false positive nhưng không giảm coverage vô thức

Một rule quá rộng tạo noise, một rule quá hẹp bỏ nhiều paths. Nhóm nên theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Positive test detection | Bắt được những unsafe fixtures cần phát hiện |
| Negative test silence | Không flag known-safe fixtures |
| TP/FP/FN trên corpus | Accuracy với ground truth hạn chế |
| Scanned/skipped Java files | Source coverage |
| Source/sink families modeled | Detection scope |
| Scanner duration/errors | CI health |
| Triage time | Chi phí của AppSec/developer |
| Suppressed/Accepted issues | Exception governance |
| Rule regression | Changes làm mất detections |
| Fix and retest time | Remediation effectiveness |

### 29.1. Hai công thức khác nhau

\[
\operatorname{RuleTestPassRate} =
\frac{\#\text{expected annotated cases passed}}
{\#\text{annotated test cases executed}}
\]

\[
\operatorname{StrictFileCoverage} =
\frac{\#\text{eligible files parsed completely}}
{\#\text{eligible source files}}
\]

Không lấy tích hai tỷ lệ làm “độ an toàn” trừ khi có model thống kê hợp lệ, điều mà lab này **không cung cấp**.

### 29.2. Quy tắc để chặn PR phải đủ actionability

- False positives thấp trên codebase thực.
- Finding mô tả rõ source/sink, có remediation path.
- Scanner health có thể được giám sát.
- Có owner triage và exception workflow.
- Unit fixtures bao phủ những patterns sẽ chặn.
- Performance phù hợp ngân sách CI.
- Không làm blocking với severity chỉ dựa heuristic mà chưa review.

## 30. Mẫu báo cáo finding và risk review

~~~yaml
# Internal triage record; not a native Semgrep report schema.
finding:
  id: "DEMO-FINDING-001"
  ruleId: "internal-api-untrusted-url-to-http"
  repository: "catalog-adapter"
  sourceSha: "DEMO-SHA"
  semgrepVersion: "RECORD_ACTUAL"
  engineEdition: "RECORD_ACTUAL"
  file: "src/main/java/demo/internal/PreviewController.java"
  source:
    call: "request.getHeader(X-Callback-Url)"
    line: 34
  sink:
    call: "RestTemplate.getForObject"
    line: 39
    receiverTypeVerified: false
  sourceToSinkScope: "same Java method"
  deployed: "UNKNOWN"
  outboundEgressVerified: false
  redirectPolicyVerified: false
  classification: "NEEDS_REVIEW"
  evidence: "restricted://appsec/DEMO-FINDING-001"
  owner: "catalog-team"
  nextAction: "Review outbound destination policy and refactor if needed"
~~~

Nếu chưa kiểm network controls, để **UNKNOWN/false chưa verified**, không ghi “blocked by firewall” theo suy đoán. Một finding trong source không đồng nghĩa đã có bằng chứng khai thác; nên gọi **potential SSRF code path** đến khi xác minh.

## 31. Những anti-pattern cần tránh khi viết custom SAST rule

| Anti-pattern | Hậu quả | Cách sửa |
|---|---|---|
| Match mọi HTTP call | FP tăng | Taint source/sink cụ thể |
| Chỉ tìm text **url** | Parser context sai | AST/dataflow |
| Mặc định internal header trusted | Blind spot | Threat model upstream |
| Match method name không xác minh type | FP với cache/helpers | Type refinement |
| Coi normalize/trim URL là sanitizer | FN nguy hiểm | Destination policy |
| Chỉ dùng hostname blacklist | DNS/redirect bypass | Allowlist + network controls |
| Không có negative fixtures | Không biết precision | ruleid + ok |
| Xóa ruleid khi test fail | Mất detections | Fix rule hoặc ghi gap |
| Chỉ một unsafe fixture | Không biết variants | Source/sink matrix |
| Scanner lỗi nhưng pipeline pass | 0 findings giả | Fail closed on incomplete |
| Chạy --error ngay trên mọi repo | Noise gây nghẽn CI | Monitor-first |
| Không pin engine/ruleset | Khó lặp lại | Version control |
| Quét cả fixture trong production | Alert nhiễu | Scope src/main |
| Dựa CodeQL im lặng để gán Semgrep FP | Kết luận sai | Independent review |
| ZAP 0 alerts nên gọi SSRF fixed | Không đủ runtime assurance | Controlled sink tests |
| Tắt rule vì một FP | Coverage gap rộng | Scoped refinement |
| Không review rule/CI changes | Bypass security policy | Protected review |

### 31.1. Suppression không phải remediation

Một **nosemgrep** hoặc exclude có thể làm finding biến mất nhưng source→sink còn nguyên. Chỉ suppress với rationale, owner, reviewer và expiry theo policy; không gọi đó là Fixed.

### 31.2. False negative có chủ đích không phải “ok”

Nếu v1 chưa model WebClient hoặc annotation-based sources, ghi **known gaps** và test backlog, không gắn **ok** để tỷ lệ pass đẹp hơn. Khi v2 hỗ trợ, dùng **ruleid** làm acceptance requirement.

## 32. Lab từng bước: áp dụng vào một Spring controller nội bộ

Để nối bài học vào bối cảnh API thật, xem controller mẫu:

~~~java
package demo.internal;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestTemplate;

@RestController
@RequestMapping("/internal/v1")
public class PreviewEndpoint {
    private final RestTemplate http;

    public PreviewEndpoint(RestTemplate http) {
        this.http = http;
    }

    @GetMapping("/preview")
    public String preview(HttpServletRequest request) {
        String url = request.getParameter("url");
        return http.getForObject(url, String.class);
    }
}
~~~

**Đây là mã cố tình không an toàn để đọc/phân tích tĩnh, không được deploy**. Lab không chạy controller này, không gửi request thực hoặc sử dụng credentials. Phần source chính nằm ở **getParameter("url")**, sink ở **getForObject**.

### 32.1. Nhiệm vụ của học viên

1. Dùng threat model giải thích vì sao **/internal** không tự loại bỏ untrusted input.
2. Đặt rule YAML ở **rules/**, kiểm ID/syntax.
3. Tạo Java fixture với **ruleid/ok** như mục 7.
4. Chạy Semgrep validation và unit test theo docs/CLI hiện hành.
5. Nếu pass, quét **src/main/java** của một project sandbox chỉ chứa fixture.
6. Đọc source→sink evidence và xác nhận sink là RestTemplate.
7. Thiết kế hướng sửa code bằng **server-owned destination key**.
8. Thêm test case invalid key, allowlisted key, no outbound với disallowed key.
9. Đánh giá những sink types chưa được rule hỗ trợ.
10. Viết một báo cáo tối đa một trang về **khả năng, giới hạn và kết quả**.

### 32.2. Nhận diện scope mismatch

Rule v1 **không kiểm tên class/controller/path**. Nó có thể báo method trong **/public** nếu vẫn dùng source và sink tương ứng. Vì vậy tiêu đề “cho API nội bộ” nói tới **use case/policy được thiết kế**, không phải rule đã bị ràng buộc cứng ở **/internal**. Nếu tổ chức muốn áp dụng chỉ trong package nội bộ, có thể dùng **path scoping trong cấu hình scan** theo version và kiểm với negative fixture ngoài scope. **Không tự xem package hoặc URL prefix là trust boundary**.

### 32.3. Một yêu cầu bổ sung: xác minh HTTP method

Đoạn controller demo dùng **GET /internal/v1/preview** dễ làm crawler gửi request. Nhưng một endpoint fetch dữ liệu bằng HTTP client có thể tạo traffic outbound dù bản thân GET thường được kỳ vọng không thay state. Trong production cần review method semantics, request budget và network policy. **Không chạy active DAST tự động trên route demo không an toàn**; bản sửa mới nên được kiểm trên sandbox với destination mapping.

### 32.4. Kiểm expected results mà không cần network

~~~text
Semgrep test fixture:
  Inputs = Java source files
  Rules = YAML taint definitions
  Tool behavior = parse code and compare source/sink matches
  Expected network calls = 0 (none executed)

Spring integration test:
  Inputs = HTTP requests to isolated app build
  Tool behavior = app runs, network stub captures egress
  Expected network calls = only those allowed by policy
~~~

Không gộp hai phép kiểm này thành “một test duy nhất”.

## 33. Ma trận 42 ca kiểm thử quy tắc và luồng triển khai

**Tập này là test plan, không phải log đã chạy.** Các ca **C** là semantics của rule; **D** là dataflow/model; **I** là integration an toàn; **P** là policy/CI. Mỗi case phải có expected/result sau khi thực thi.

| ID | Tình huống | Expected / bài học |
|---|---|---|
| C01 | YAML thiếu trường rules | Validate fail |
| C02 | Rule ID không khớp annotation | Test mismatch |
| C03 | Positive fixture không có ruleid | Không chứng minh detection |
| C04 | Annotation ruleid đặt sai dòng | Unit test có thể fail |
| C05 | getParameter("url") → getForObject direct | Must detect |
| C06 | getHeader("X-Callback-Url") → getForObject | Must detect |
| C07 | getParameter("url") → alias local → getForObject | Must detect |
| C08 | Static server-owned URL → getForObject | Must not detect |
| C09 | Source read nhưng sink dùng constant URL | Must not detect |
| C10 | Source read không có outbound call | Must not detect |
| C11 | Two different sources, only one reaches sink | Detect tainted sink only |
| C12 | Source name "callbackUrl" chưa model | Known gap, not safe |
| C13 | @RequestParam Spring parameter chưa model | Known source gap |
| C14 | @RequestBody DTO URL chưa model | Known source gap |
| C15 | Kafka message URL → HTTP client | Known source gap |
| C16 | getParameter("url") → getForEntity | v1 sink gap, v2 should detect |
| C17 | getParameter("url") → RestTemplate.exchange | v1 sink gap |
| C18 | getParameter("url") → WebClient.uri | v1 sink gap |
| D01 | getParameter → two local aliases | Local taint propagation |
| D02 | URL passed to method in another class | Test engine interprocedural limits |
| D03 | URL stored in field/collection | Test heap propagation limits |
| D04 | URL passed through normalize/trim | Not a sanitizer |
| D05 | URL maps via reviewed server-owned constant catalog | Review as safe design |
| D06 | substring hostname check | Inadequate SSRF control |
| D07 | method named getForObject on FakeCache | Potential false positive |
| D08 | added type-aware sink restriction | Must keep TP, reduce FP |
| D09 | new Semgrep engine version | Re-run all fixtures |
| D10 | file too large/parse error | INCOMPLETE, not clean |
| I01 | Valid destination key to approved stub | Allowed request reaches approved sink |
| I02 | Unknown key | Denied, no outbound |
| I03 | X-Callback-Url overrides no destination | Header ignored or rejected |
| I04 | Redirect to unapproved stub | Redirect denied/revalidated |
| I05 | DNS resolution outside allowlist | Connection-time policy blocks |
| I06 | Invalid identity | No privileged outbound |
| I07 | Expired service token | Auth fails, no outbound |
| I08 | Cross-tenant request | Object-level policy enforced |
| I09 | Denied write action | No DB/event side effect |
| I10 | ZAP reports no alert but all calls 401 | AUTH_INCOMPLETE |
| P01 | semgrep test fails, scan finds 0 | RULE_REGRESSION, no PASS |
| P02 | scan excludes src/main | COVERAGE_GAP |
| P03 | CI changed rule/test/ignore in same PR | Requires protected review |
| P04 | --error returns finding failure | Distinguish finding from tool error |

### 33.1. Hướng dùng ma trận

- **C05–C10** phải đạt trước khi kết luận lab v1 hoàn chỉnh.
- **C12–C18** được ghi **known gaps** để v2/v3 xử lý.
- **D04–D08** dùng để kiểm **FP/FN và sanitizer modeling**, không phải mặc định code an toàn.
- **I01–I10** chỉ được thực hiện trên sandbox với fixtures và network controls.
- **P01–P04** kiểm **CI reliability** và governance.

Các mã **C/D/I/P** giúp phân biệt phạm vi bài thực hành; không tạo 42 “vulnerabilities”. Một case có thể là lỗi tool/test infrastructure, không phải lỗi application.

### 33.2. Test case record mẫu

~~~yaml
# Internal test record, not Semgrep native YAML or ZAP plan format.
testCaseId: C06
component: "Semgrep custom rule"
ruleId: "internal-api-untrusted-url-to-http"
toolVersion: "RECORD_ACTUAL"
sourceSha: "DEMO-SHA"
input:
  source: 'request.getHeader("X-Callback-Url")'
  sink: "RestTemplate.getForObject"
expected: MATCH
actual: NOT_RUN
result: NOT_TESTED
evidence: "restricted://security/tests/C06"
owner: "appsec"
reviewDate: "YYYY-MM-DD"
~~~

### 33.3. Phân biệt kết quả test

| Kết quả | Ý nghĩa |
|---|---|
| **PASS** | Expected result đúng, scan/tool health hợp lệ |
| **FAIL** | Actual khác expected, rule/security assertion sai |
| **NOT_TESTED** | Chưa chạy, không kết luận |
| **INCOMPLETE** | Tool/parser/network/auth lỗi, cần rerun |
| **KNOWN_GAP** | Scope v1 chưa hỗ trợ, có owner |
| **NOT_APPLICABLE** | Có review, thực sự không thuộc case |
| **EXCLUDED_BY_POLICY** | Không chạy vì scope/authorization, có alternative control |
| **FALSE_POSITIVE** | Match sai về hành vi rule đã kiểm |
| **RISK_ACCEPTED** | Finding đúng nhưng có approval/expiry, không phải code fixed |

Không tự đếm NOT_TESTED/KNOWN_GAP là PASS. Nếu có **blocker** mà rule chưa phát hiện, phải mở rộng acceptance criteria hoặc đặt test thay thế, không chỉ ghi chú.

## 34. Bài tập áp dụng kèm hướng giải

### Bài 1 — Chọn security weakness để viết rule

**Tình huống:** API nội bộ có nhiều khối code, người học muốn viết “rule bắt mọi lỗi HTTP”.

**Hướng giải:** Thu hẹp thành source/sink cụ thể như URL từ getParameter/getHeader đến RestTemplate.getForObject. Ghi rõ threat model và known gaps thay vì tuyên bố rule toàn năng.

### Bài 2 — Search mode báo cả constant URL

**Tình huống:** Pattern $CLIENT.getForObject($URL, ...) báo URL cố định trong backend.

**Hướng giải:** Search mode chỉ tìm call shape. Dùng **mode: taint** với request sources và URL sink focus; tạo negative fixture constant.

### Bài 3 — Source tên không giống url

**Tình huống:** API mới nhận query **callbackUrl** nhưng rule chỉ match getParameter("url").

**Hướng giải:** Đây là source-model false negative; thêm pattern cho tên mới sau khi xem policy, viết positive fixture và chạy regression. Không đánh code là an toàn chỉ vì không match.

### Bài 4 — RequestBody DTO không được phát hiện

**Tình huống:** Controller nhận PreviewRequest.url và gọi getForObject.

**Hướng giải:** Rule v1 chưa model @RequestBody; bổ sung dataflow source cho DTO/controller hoặc dùng CodeQL model, với tests hỗ trợ. Không đặt ok annotation để che gap.

### Bài 5 — Header do gateway thêm

**Tình huống:** Developer nói X-Callback-Url luôn được gateway tạo.

**Hướng giải:** Kiểm upstream trust boundary, khả năng client ghi đè, ingress sanitization, service-to-service auth và network controls. Tên header không tự trusted; flow vẫn cần review.

### Bài 6 — Source taint qua biến local

**Tình huống:** URL đi qua ba phép gán trước RestTemplate.

**Hướng giải:** Taint engine thường xử lý local assignment, nhưng phải kiểm bằng positive fixture ruleid tại sink. Nếu missed, xem parser/flow semantics và engine version.

### Bài 7 — Một method khác tạo flow

**Tình huống:** Controller gọi service.fetch(url), service gọi RestTemplate.

**Hướng giải:** Đây là interprocedural scope. CE có thể chưa theo được; dùng Pro/CodeQL model hoặc bổ sung sink wrapper theo evidence, không báo “0 SSRF risk”.

### Bài 8 — FakeCache.getForObject bị flag

**Tình huống:** Receiver không phải HTTP client.

**Hướng giải:** Đây là FP về sink type, nếu verified implementation không network. Bổ sung negative fixture và type-aware refinement sau test; không tắt toàn rule.

### Bài 9 — getForEntity chưa có trong rule

**Tình huống:** Input từ request đến RestTemplate.getForEntity.

**Hướng giải:** Thêm sink pattern riêng vào v2, có positive/negative fixtures và chạy lại toàn test suite.

### Bài 10 — validateUrl chỉ trim

**Tình huống:** Developer đề nghị thêm pattern-sanitizers cho normalizeUrl(url).

**Hướng giải:** Trim/normalize không giới hạn destination. Không model sanitizer khi chưa có exact allowlist, redirect/DNS/IP/egress verification và negative controls.

### Bài 11 — Rule được viết nhưng fixture không khớp basename

**Tình huống:** YAML tên internal-url.yaml, fixture lại tên test-ssrf.java.

**Hướng giải:** Theo Semgrep test docs, fixture cần ghép bằng rule filename hoặc cấu trúc đúng khi dùng --config; đổi basename/target mapping và chạy lại test.

### Bài 12 — Annotation ruleid nằm trước source

**Tình huống:** Annotation ở dòng getParameter, finding lại ở sink argument.

**Hướng giải:** Chuyển annotation tới dòng sink có finding, hoặc chỉnh output/focus theo policy. Không làm sai expected location để lấy pass.

### Bài 13 — Test pass nhưng parser error ở repo thật

**Tình huống:** Semgrep test fixtures pass; repo dùng syntax Java mới mà engine parse lỗi.

**Hướng giải:** SAST scan thực là PARTIAL/INCOMPLETE; ghi files bị bỏ, cập nhật Semgrep/parser và rerun. Rule fixture pass không chứng minh tất cả code được scan.

### Bài 14 — Scan 0 findings vì chạy nhầm thư mục

**Tình huống:** CI chỉ quét rules/ thay vì src/main/java.

**Hướng giải:** Kiểm source-manifest vs scanned-file diagnostics, sửa scope, không công nhận “no findings” là PASS.

### Bài 15 — CI output upload thành công nhưng scan step fail

**Tình huống:** Artifact step chạy if always, upload JSON cũ.

**Hướng giải:** Kiểm scan step status, source SHA, report timestamp/run ID và parser; artifact upload không thay completion proof.

### Bài 16 — Rules và fixture cùng sửa để xóa detection

**Tình huống:** PR đổi getParameter source thành getHeader("Safe") và thay ruleid thành ok.

**Hướng giải:** CODEOWNERS/AppSec review và policy diff; test green chưa đủ vì cả policy/expected results đã thay. So policy threat model gốc.

### Bài 17 — ZAP không thấy outbound callback

**Tình huống:** DAST smoke không thấy request tới callback.

**Hướng giải:** Có thể vì app chưa gọi handler, auth 401, egress deny hoặc đã sửa. Dùng approved positive control với allowed sink và test telemetry, không tự gọi FP.

### Bài 18 — Đã có egress deny nhưng code vẫn nhận URL tùy ý

**Tình huống:** RestTemplate dùng URL từ request, nhưng firewall giảm exposure.

**Hướng giải:** Source-to-sink finding không tự sai; egress là compensating control. Ưu tiên server-owned destination mapping, hoặc risk acceptance có approval/expiry nếu policy cho phép.

### Bài 19 — Application chuyển RestTemplate sang WebClient

**Tình huống:** Rule không còn finding dù behavior outbound vẫn tồn tại.

**Hướng giải:** Đây là sink coverage regression. Cập nhật rule cho WebClient chain/URI builder với fixtures, CodeQL model hoặc alternative tests, không coi scan clean là code safe.

### Bài 20 — Nhiều finding cùng một root cause

**Tình huống:** Semgrep và CodeQL báo cùng một sink ở một service.

**Hướng giải:** Deduplicate theo root cause/source/sink/repository/build, giữ provenance từ hai tools. Không tự coi hai findings là hai vulnerability instances.

### Bài 21 — Precision trên fixtures 100%

**Tình huống:** Rule pass 3 positive và 2 negative, reviewer nói rule 100% accurate.

**Hướng giải:** Chỉ có 5 test cases đã biết, không đại diện toàn codebase. Bổ sung variants, corpora, FP/FN ground truth và confidence intervals khi đủ dữ liệu.

### Bài 22 — Một finding đã được suppress

**Tình huống:** Developer thêm nosemgrep mà không đổi code.

**Hướng giải:** Suppression không là remediation; cần rationale/approver/scope/expiry và security tests độc lập. Có thể re-enable rule hoặc sửa root cause.

### Bài 23 — PR fail do tool lỗi chứ không phải finding

**Tình huống:** Scanner network/parse timeout, CI ghi vulnerability fail.

**Hướng giải:** Phân loại **INCOMPLETE** riêng **FAIL_CONFIRMED_FINDING**, phục hồi tool rồi rerun. Không cho phép incomplete tự pass.

### Bài 24 — Có request payload chứa production token

**Tình huống:** QA muốn đưa token thật vào fixture để tái hiện.

**Hướng giải:** Không sử dụng secret/PII thật; dùng synthetic token/metadata và restricted test environment. Rule test SAST không cần runtime credentials.

### Bài 25 — Một denied request trả 403 nhưng worker tạo job

**Tình huống:** DAST thấy 403, sau đó queue có job outbound.

**Hướng giải:** Authorization security assertion FAIL vì side effect trái phép. Integration test phải kiểm queue/DB/object state, sửa authorization trước side effect.

### Bài 26 — Mỗi tuần rule phát ít issues hơn

**Tình huống:** Sau library upgrade, findings giảm 90%.

**Hướng giải:** Không tự kết luận security tốt lên. So source SHA, HTTP client API usage, rule versions, ignored files, parser errors và positive fixtures.

### Bài 27 — Quét tất cả repos ngay khi mới viết rule

**Tình huống:** AppSec muốn bật --error cho 100 repos.

**Hướng giải:** Pilot trên representative repos, triage FP/FN, fix model và có workflow exceptions trước blocking rollout. Không áp quy tắc chưa chuẩn xác lên toàn tổ chức.

### Bài 28 — Viết báo cáo không có tool version

**Tình huống:** Báo “3 findings” nhưng không biết Semgrep version, ruleset và SHA.

**Hướng giải:** Báo cáo chưa reproducible. Bổ sung version, engine edition, rule hash, source SHA, scan targets/skips, fixtures và triage owner.

### Bài 29 — Một test fixture cố ý vulnerable bị phát hiện trên production scan

**Tình huống:** CLI scan root repository, rule .java fixture ở rules/ tạo finding.

**Hướng giải:** Tách **rule test target** khỏi **production source scan**. Scanner app chỉ quét src/main/java; không giấu fixture của unit tests, vẫn để Semgrep test kiểm.

### Bài 30 — Chọn tài liệu CodeQL thay Semgrep để viết YAML

**Tình huống:** Người học copy QL query vào Semgrep YAML.

**Hướng giải:** Hai rule languages khác nhau. Dùng Semgrep YAML taint theo docs để viết custom rule; dùng CodeQL query/docs riêng nếu cần global Java dataflow.

## 35. Câu hỏi tự đánh giá và đáp án

**Câu 1.** SAST trong bài này kiểm cái gì?

**Đáp án:** Kiểm code pattern/taint flow từ dữ liệu request chưa tin tới đối số URL của một outbound HTTP client, không chạy application và không xác nhận exploit runtime.

**Câu 2.** Vì sao /internal không tự bảo đảm input trusted?

**Đáp án:** Upstream services, queue payloads, gateway misconfiguration hoặc token bị lộ vẫn có thể đưa dữ liệu không tin cậy qua internal API.

**Câu 3.** Source của rule v1 gồm những gì?

**Đáp án:** req.getParameter("url") và req.getHeader("X-Callback-Url") trong Java, theo exact source expressions.

**Câu 4.** Sink của rule v1 là gì?

**Đáp án:** Đối số destination đầu tiên của method getForObject trên receiver $CLIENT; v1 chưa ràng buộc chắc receiver type.

**Câu 5.** focus-metavariable: $DEST để làm gì?

**Đáp án:** Đánh dấu đối số destination là phần sink cần kiểm taint, giúp tránh coi response type/arguments khác là taint sink.

**Câu 6.** mode: taint khác pattern search thế nào?

**Đáp án:** Taint cần thấy dữ liệu từ source chảy tới sink; search thuần túy chỉ so cấu trúc call/pattern và có thể flag cả URL hằng.

**Câu 7.** Propagation qua biến local có cần custom pattern-propagators ngay không?

**Đáp án:** Không nhất thiết; engine thường xử lý local assignments. Chỉ thêm custom propagators khi có flow không được theo và có fixtures chứng minh.

**Câu 8.** Tại sao không thêm sanitizeUrl(...) vào pattern-sanitizers chỉ vì tên có sanitize?

**Đáp án:** Tên hàm không chứng minh allowlist, redirects, DNS/IP enforcement hoặc credential policy; model sai có thể che đường nguy hiểm.

**Câu 9.** Exact source là gì?

**Đáp án:** exact: true hướng engine chỉ taint biểu thức source được match, không mặc định các subexpressions bên trong match là tainted.

**Câu 10.** ruleid annotation có ý nghĩa gì?

**Đáp án:** Semgrep test phải phát hiện finding tại dòng code ngay sau comment có ruleid tương ứng.

**Câu 11.** ok annotation dùng khi nào?

**Đáp án:** Khi code fixture được xác nhận không nên bị rule báo trong scope đã định, ví dụ destination là server-owned constant.

**Câu 12.** Có nên ghi ok cho WebClient khi rule chưa hỗ trợ?

**Đáp án:** Không. Đây là false-negative/source–sink coverage gap. Dùng known gap/todoruleid nếu phù hợp và tracking riêng.

**Câu 13.** Semgrep ghép rule và fixture như thế nào?

**Đáp án:** Theo rule filename và language file extension; có thể giữ cùng thư mục hoặc dùng --config với cấu trúc rules/targets tương ứng.

**Câu 14.** Vì sao chú thích ruleid nên đặt trước sink line?

**Đáp án:** Rule đang báo sink argument được taint; Semgrep unit test kiểm vị trí finding trên dòng sau annotation.

**Câu 15.** Một test pass 3 positive và 2 negative có nghĩa rule bắt mọi SSRF không?

**Đáp án:** Không. Nó chỉ chứng minh năm fixtures này theo engine/version đang dùng; còn sources, sinks, wrappers, interprocedural flows chưa model.

**Câu 16.** getForEntity chưa được v1 phát hiện là gì?

**Đáp án:** Sink modeling gap; cần v2 với sink pattern và fixtures riêng.

**Câu 17.** @RequestBody DTO.url không được v1 phát hiện là gì?

**Đáp án:** Input/source modeling gap, không phải code an toàn.

**Câu 18.** Một class FakeCache có getForObject bị flag nên xử lý gì?

**Đáp án:** Review receiver type/implementation; nếu không thực hiện network call, đó là FP của sink pattern, cần negative fixture/type-aware refinement.

**Câu 19.** Mã đã thêm RestTemplate nhưng URL là constant có cần flag không?

**Đáp án:** V1 taint rule không nên flag nếu không có flow từ source được model tới destination; các risk khác vẫn cần review riêng.

**Câu 20.** Việc đọc một header nội bộ đã đủ chứng minh vulnerability không?

**Đáp án:** Không. Cần trace tới sink, xem trust boundary và mạng/privileges để đánh impact; finding là candidate.

**Câu 21.** Network egress deny khiến code-flow finding là false positive?

**Đáp án:** Không nhất thiết. Dataflow có thể đúng nhưng exploitability giảm; đó là compensating control/risk assessment, không tự là analyzer error.

**Câu 22.** Vì sao không dùng blacklist các IP nội bộ làm biện pháp duy nhất?

**Đáp án:** DNS, redirects, IP formats và resolution/time-of-check có thể tạo bypass. Ưu tiên server-owned allowlist cùng connection-time controls/egress.

**Câu 23.** Bản sửa tốt là gì?

**Đáp án:** Client gửi destination key có danh sách hợp lệ, backend ánh xạ sang URI cố định và enforce network/redirect/credential policies.

**Câu 24.** Unit Semgrep có gửi HTTP requests không?

**Đáp án:** Không. Nó phân tích tĩnh Java source fixture; network tests là bài riêng trên sandbox.

**Câu 25.** Khi nào dùng CodeQL bổ sung?

**Đáp án:** Khi cần dataflow qua methods/classes, framework/library models hoặc query-level analysis mà rule Semgrep v1 chưa đủ; phải kiểm extraction/query config.

**Câu 26.** ZAP 0 alerts có chứng minh SSRF không tồn tại không?

**Đáp án:** Không. Có thể thiếu auth/scope/checks; cần controlled sink, positive/negative runtime assertions và code review.

**Câu 27.** Vì sao pipeline cần semgrep test trước semgrep scan?

**Đáp án:** Nếu rule bị sửa khiến không còn match, scan app có thể trả 0 findings giả; positive fixtures phát hiện rule regression.

**Câu 28.** --error trong semgrep scan có tác dụng gì?

**Đáp án:** Theo CLI version, cho phép findings tạo exit code thất bại để CI gate; cần phân biệt với scanner/config errors.

**Câu 29.** Vì sao không dùng cùng job scan code trên rules/ và src/main?

**Đáp án:** Positive fixtures cố ý unsafe ở rules/ có thể làm production scan fail; tests rule và scan source nên có target scope riêng.

**Câu 30.** Chỉ scan các files có findings để tính coverage có đúng không?

**Đáp án:** Không. Files không có findings vẫn có thể được parse; cần source manifest/diagnostics độc lập.

**Câu 31.** Precision và recall dùng mẫu số nào?

**Đáp án:** TP/(TP+FP) và TP/(TP+FN) trên bộ labeled fixtures có ground truth; không tự là production detection efficacy.

**Câu 32.** Một rule có precision cao nhưng recall thấp có nên block không?

**Đáp án:** Tùy severity, scope, risk appetite và control bổ sung; cần công bố những variants chưa phát hiện, không dùng rule như assurance toàn cục.

**Câu 33.** Nếu CI source SHA khác artifact deploy thì kết luận gì?

**Đáp án:** STALE_RESULT/INCOMPLETE cho release, cần scan đúng source/build hoặc chứng minh artifact equivalence theo policy.

**Câu 34.** Đổi ruleset trong cùng PR có làm security gate đáng tin bằng trước không?

**Đáp án:** Không tự. Cần protected review, rule diff, positive fixtures và policy approval.

**Câu 35.** Một finding có nộp được exploit report ngay không?

**Đáp án:** Chỉ khi có evidence thực và được cấp quyền; bình thường report là **potential SSRF code path** cần triage, không phải confirmed exploit.

**Câu 36.** Mỗi khi thay RestTemplate thành WebClient, bước tiếp theo là gì?

**Đáp án:** Rà source/sink model, thêm fixtures cho client mới hoặc query khác, rerun scanner và runtime tests. Không xem findings giảm là fix.

**Câu 37.** Ghi accepted risk khác false positive ra sao?

**Đáp án:** Accepted là vấn đề thực được hoãn/không sửa có thẩm quyền và expiry; FP là analyzer kết luận sai về code/flow.

**Câu 38.** Kết luận lab thành công phải chứa gì?

**Đáp án:** Rule YAML + annotated tests + test/scan results + source coverage + known gaps + triage + remediation + CI policy, với tool/rule/source versions.

## 36. Checklist thực hiện và tự rà soát

### A. Mục tiêu, phạm vi và quyền

- [ ] Đã ghi rõ policy và threat model của API nội bộ.
- [ ] Đã phân biệt internal route với trust boundary thật.
- [ ] Có owner của application, scanner và ruleset.
- [ ] Có quyền truy cập repository được quét.
- [ ] Không chạy code/DAST trên production khi chưa được phê duyệt.
- [ ] Fixture dùng example.test và dữ liệu giả.
- [ ] Không chứa tokens/PII hoặc internal secrets trong Markdown, fixture, logs.
- [ ] Đã xác định source families theo request DTO/header/query/queue.
- [ ] Đã xác định HTTP client sinks theo thư viện/framework.
- [ ] Có danh sách known source/sink gaps.
- [ ] Có tiêu chí test positive/negative được viết trước rule.
- [ ] Không tuyên bố rule bắt tất cả SSRF.

### B. Viết Semgrep rule

- [ ] Rule YAML có key **rules** và một ID ổn định.
- [ ] **languages: java** đúng phạm vi.
- [ ] **mode: taint** phù hợp loại flow.
- [ ] **pattern-sources** match đúng APIs thực.
- [ ] **exact: true** được dùng có chủ đích.
- [ ] **pattern-sinks** match đúng method/argument vị trí URL.
- [ ] **focus-metavariable** chỉ đúng destination argument.
- [ ] Metadata CWE, message và remediation không quá khẳng định.
- [ ] Severity phù hợp tín hiệu review, không tuyên bố exploit proof.
- [ ] Không model sanitizeUrl/normalizeUrl làm sanitizer mù.
- [ ] Có rationale khi thêm custom propagator/sanitizer.
- [ ] Rule không dùng Pro-only capability ngoài entitlement mà không ghi.
- [ ] Có kế hoạch type-aware sink để giảm FP nếu receiver collision.
- [ ] Rule owner và review triggers được ghi.
- [ ] No suppression rộng chỉ vì cần CI xanh.

### C. Fixture và kiểm thử rule

- [ ] YAML và Java test fixture có cùng basename.
- [ ] Java fixture là code syntactically parseable.
- [ ] **ruleid** comment đứng ngay trước expected match line.
- [ ] **ok** comment đứng ngay trước expected non-match line.
- [ ] Có positive getParameter→getForObject.
- [ ] Có positive getHeader→getForObject.
- [ ] Có positive qua local aliases.
- [ ] Có negative server-owned constant URL.
- [ ] Có negative source không chảy vào sink.
- [ ] Có negative source không có outbound call.
- [ ] Unsupported variants được ghi KNOWN_GAP, không gắn ok sai.
- [ ] Đã chạy **semgrep validate** theo CLI version.
- [ ] Đã chạy **semgrep test** và xem mismatch/line details.
- [ ] Không sửa annotations để hợp một rule sai mà thiếu policy review.
- [ ] Có fixture cho v2 getForEntity nếu thêm sink mới.
- [ ] Có fixture cho FP từ receiver không phải HTTP client.
- [ ] Mọi thay đổi rule/engine cần chạy regression suite.
- [ ] Test results gắn đúng rule version và Semgrep version.
- [ ] Test fixture không bị quét như production source trong CI.

### D. Quét source và triage

- [ ] Target scan đúng **src/main/java** hoặc source directory đã duyệt.
- [ ] Source commit và branch được ghi.
- [ ] Rule config/hash được ghi.
- [ ] Scanner version/edition được ghi.
- [ ] Không có parser/engine fatal errors bị bỏ qua.
- [ ] File skips và ignores được kiểm.
- [ ] Source manifest có trước scan để đo coverage.
- [ ] Mọi finding có source/sink line và context.
- [ ] Xác minh receiver thực là network HTTP client.
- [ ] Với FP, ghi lý do và thêm negative fixture.
- [ ] Với FN, ghi source/sink variant và thêm positive fixture.
- [ ] Với confirmed risk, ghi remediation plan/owner.
- [ ] Với accepted risk, có approver/expiry và review trigger.
- [ ] Không gắn FP chỉ vì network egress tạm chặn.
- [ ] 0 findings không được coi full security assurance.
- [ ] Findings trùng từ Semgrep/CodeQL được correlate, giữ provenance.
- [ ] Không sửa/tắt rule toàn bộ để ẩn một issue chưa review.

### E. Remediation và runtime verification

- [ ] API nhận destination key thay vì client-supplied arbitrary URL.
- [ ] Server-owned destination mapping có whitelist.
- [ ] URI scheme/host/port theo approved destinations.
- [ ] Redirect policy được tắt hoặc kiểm lại mỗi hop.
- [ ] DNS/resolved IP policy được enforce tại connection boundary.
- [ ] Network egress deny/default policy được xác minh.
- [ ] Không forward credentials đến untrusted destinations.
- [ ] Có valid-key positive test với controlled sink.
- [ ] Có unknown-key negative test với no outbound.
- [ ] Có test với X-Callback-Url bất thường bị bỏ qua.
- [ ] Có authentication/role/tenant negative scenarios nếu cần.
- [ ] Có no-side-effect assertion cho denied cases.
- [ ] Test độc lập không dùng production metadata/secret endpoints.
- [ ] ZAP/DAST chạy với allowed scope/rate và monitored health.
- [ ] Kết quả ZAP 0 alerts không bị suy là tất cả SSRF đã sửa.
- [ ] Rerun Semgrep + integration tests trên artifact đã fix.

### F. CI/CD, versioning và bàn giao

- [ ] CI validate YAML trước khi scan code.
- [ ] CI chạy Semgrep unit rule tests với required positives/negatives.
- [ ] Semgrep scan dùng explicit config đúng rule ID.
- [ ] Đã xác định monitor-only hay blocking policy.
- [ ] **--error** dùng có kiểm soát, không khiến team bỏ qua toàn job.
- [ ] Scanner errors/timeout/empty scope thành INCOMPLETE.
- [ ] Scan report thuộc đúng source SHA, không dùng kết quả stale.
- [ ] Artifact có ACL/retention và đã redacted.
- [ ] Rules/fixtures/CI config có protected reviewers.
- [ ] PR không được âm thầm xóa positive tests.
- [ ] PR từ fork không nhận production credentials.
- [ ] Dependencies/actions/images được pin trong production.
- [ ] Rule capability coverage được ghi riêng file coverage.
- [ ] Known gaps có owner và ưu tiên.
- [ ] FP/FN trên labeled fixtures được báo với denominators.
- [ ] Có cách disable/rollback một rule lỗi với change ticket.
- [ ] Có lịch review sau Java/Spring/HTTP library/Semgrep upgrade.
- [ ] Có trách nhiệm triage findings và thời hạn sửa.
- [ ] Có quy định approved waivers với expiry.
- [ ] Báo cáo không gọi finding là exploit confirmed khi chưa kiểm.
- [ ] CI status chỉ PASS trong scope đã kiểm đúng.
- [ ] Không tự gộp SAST, CodeQL và ZAP thành một scanner duy nhất.

## 37. Tiêu chí chấm bài thực hành theo thang 100 điểm

Người học cần nộp **rule, fixture, bằng chứng kiểm thử và báo cáo**. Không được nhận điểm cao chỉ nhờ văn bản mô tả nếu **semgrep test chưa chạy/không pass** trong workspace lab; trường hợp môi trường chưa hỗ trợ thì nộp trạng thái **NOT_EXECUTED/INCOMPLETE**, không giả kết quả.

| Nhóm đánh giá | Điểm tối đa | Yêu cầu đạt |
|---|---:|---|
| Threat model và policy | 15 | Xác định internal API, trust boundary, SSRF risk, scope |
| Rule YAML & semantics | 25 | Taint sources/sink, exactness, focus, metadata đúng |
| Unit fixtures/test-first | 20 | Positive/negative annotations, test runner results |
| Triage, FP/FN, remediation | 15 | Source/sink evidence, known gaps, server-owned mapping |
| CI/CD và scanner health | 15 | Validate→test→scan, fail-closed, scope/versions |
| Documentation, safety, handoff | 10 | Owner, evidence, no secrets, limitations, references |
| **Tổng** | **100** | Không cộng bonus vượt tổng |

### 37.1. Điểm thành phần chi tiết

**A. Threat model (15 điểm)**

- 5 điểm: lý giải internal route **không tự là trusted**.
- 5 điểm: phân biệt untrusted source và outbound sink.
- 5 điểm: ghi mục tiêu/quyền/scope và cách xác minh an toàn.

**B. Rule (25 điểm)**

- 5 điểm: rule YAML parse/validate.
- 5 điểm: có hai request source patterns chính xác.
- 5 điểm: có sink getForObject với URL argument focus.
- 5 điểm: severity/message/metadata có giới hạn và giải pháp.
- 5 điểm: phân biệt rule v1 limitations và không thêm sanitizer mù.

**C. Unit tests (20 điểm)**

- 5 điểm: 3 positive fixtures như P01–P03.
- 5 điểm: 2 negative fixtures như N01–N02.
- 5 điểm: annotation/file naming đúng convention.
- 5 điểm: **kết quả semgrep test thực** đạt hoặc phân tích đầy đủ failure. Không cấp 5 điểm này nếu chỉ ghi “dự kiến PASS”.

**D. Triage và sửa lỗi (15 điểm)**

- 5 điểm: giải thích một finding theo source→sink, receiver type, runtime exposure.
- 5 điểm: phân biệt FP/FN và có case bổ sung.
- 5 điểm: đề xuất server-owned destination mapping và tests về redirect/egress.

**E. CI/CD (15 điểm)**

- 5 điểm: Validate→test→scan theo đúng thứ tự.
- 5 điểm: explicit scan scope + versioning và artifact.
- 5 điểm: status PASS/FAIL/INCOMPLETE, không bypass bằng continue-on-error.

**F. Handoff (10 điểm)**

- 5 điểm: report đúng tool version, rule/commit, test evidence, owner.
- 5 điểm: limits, no secrets, allowed scope và review triggers.

### 37.2. Điều kiện không đạt bắt buộc dù tổng điểm cao

- Đã chạy active DAST hoặc outbound requests tới hệ thống không được phép.
- Đã công bố real tokens/PII/license keys trong test artifact.
- Đã làm giả kết quả scan hoặc ghi PASS khi scanner chưa chạy.
- Đã xóa positive fixture/rule source chỉ để làm green gate mà không giải thích.
- Rule mới bị bỏ parser/validation failures nhưng báo “tất cả đều an toàn”.
- Không có security requirement hoặc source/sink definition nào kiểm được.

Đây là **tiêu chí chấm học phần đề xuất**, không phải quy định đã ban hành của một tổ chức cụ thể. Điều chỉnh theo quyền/điều kiện lab và chính sách đào tạo.

### 37.3. Mốc đạt khuyến nghị

| Mức | Điểm | Đặc trưng |
|---|---:|---|
| Cần bổ sung | Dưới 60 | Thiếu test evidence, scope hoặc semantics |
| Đạt cơ bản | 60–74 | Rule v1 và fixtures chạy, có gaps được ghi |
| Tốt | 75–89 | Rule có precision hợp lý, triage/remediation rõ |
| Rất tốt | 90–100 | Thêm v2 regression, coverage, CI controls và handoff rõ |

Không dùng điểm số để thay thế các **điều kiện an toàn bắt buộc** ở trên.

## 38. Mẫu báo cáo bàn giao một custom SAST rule

### 38.1. Bản ghi đánh giá

~~~yaml
# Report template for the learner, NOT Semgrep native configuration.
assessment:
  id: "LAB-INTERNAL-API-SSRF-001"
  date: "2026-12-07"
  lesson: "Viết và kiểm thử một quy tắc SAST cho API nội bộ"
  serviceName: "DEVSECOPS_SAST_DAST"
  owner: "learner-and-appsec-reviewer"
  objective: "Detect request-derived URLs passed to outbound HTTP clients"
target:
  repository: "training-internal-api"
  commitSha: "RECORD_ACTUAL_SHA"
  environment: "offline-source-lab"
  language: java
  framework: "Spring"
  authorizedScope: "LOCAL_ONLY"
scanner:
  tool: "Semgrep"
  cliVersion: "RECORD_AFTER_INSTALL"
  engineEdition: "RECORD_CE_OR_PRO"
  ruleId: "internal-api-untrusted-url-to-http"
  ruleFile: "rules/internal-api-untrusted-url-to-http.yaml"
  ruleHash: "RECORD_HASH"
  selectedSourceFiles: "RECORD_FROM_MANIFEST"
  parsedFiles: "RECORD_FROM_SCAN_DIAGNOSTICS"
  skippedFiles: "RECORD_FROM_SCAN_DIAGNOSTICS"
unitTests:
  expectedPositive: 3
  expectedNegative: 2
  actualPositiveDetected: "NOT_EXECUTED"
  actualNegativeSilent: "NOT_EXECUTED"
  validationResult: "NOT_EXECUTED"
  testRunnerResult: "NOT_EXECUTED"
  evidenceRef: "restricted://lab/semgrep-rule-test"
applicationScan:
  mode: "monitor-only"
  sourceDirectory: "src/main/java"
  status: "NOT_EXECUTED"
  findings: "NOT_AVAILABLE"
  reportRef: "restricted://lab/semgrep-scan"
knownLimitations:
  - "@RequestParam/@RequestBody sources not modeled"
  - "Other HTTP clients and sink overloads not modeled"
  - "Cross-method/cross-file propagation may be unsupported"
  - "Receiver type not constrained in v1"
triage:
  reviewedFinding: "NOT_SELECTED"
  receiverTypeVerified: "NOT_VERIFIED"
  exposureVerified: "NOT_VERIFIED"
  classification: "PENDING"
remediation:
  recommended: "server-owned destination key to URI mapping"
  networkControls: "redirect/DNS/IP/egress/credential policy"
  regressionTests: "R01 through R12"
  status: "PLANNED"
ci:
  ruleValidation: "NOT_EXECUTED"
  ruleTests: "NOT_EXECUTED"
  scanJob: "NOT_EXECUTED"
  policyVerdict: "INCOMPLETE"
review:
  appSecReviewer: "RECORD_NAME_OR_ROLE"
  nextReviewTrigger:
    - "Spring or HTTP client refactor"
    - "Semgrep engine or rule change"
    - "New request/queue input source"
  conclusion: "No runtime exploit claim without separate authorized evidence"
~~~

**Giá trị NOT_EXECUTED là có chủ ý**: đây là mẫu, không phải báo cáo giả đã chạy. Khi người học thực hành trong repo được phép, phải điền **actual test output, source SHA, rule hash và evidence** mới được chuyển sang PASS.

### 38.2. Bản tóm tắt cho code reviewer

~~~text
Rule:
  internal-api-untrusted-url-to-http

Threat:
  request-controlled URL into server-side outbound HTTP client,
  potential SSRF code path.

Static verification:
  Semgrep rule validates? [actual yes/no]
  Positive tests detected? [actual n/N]
  Negative tests silent? [actual n/N]
  Full source scan complete? [actual]
  Found issues? [actual n]
  Known gaps? [list]

Remediation:
  server-owned destination catalog
  redirect/DNS/IP/egress and credential protections

Runtime:
  ZAP/integration test on authorized sandbox? [actual]
  Positive/negative destination controls? [actual]

CI:
  monitored or blocking? [policy]
  scanner failure classification? [policy]
  policy files protected by review? [yes/no]

Risk:
  accepted exceptions and expiry? [if any]
  remaining uncertain paths? [list]
~~~

### 38.3. Làm sao để reviewer tiếp tục công việc?

Reviewer không cần chạy lại những bước mơ hồ; hồ sơ cần chỉ rõ:

1. Checkout **đúng commit** chứa rule và fixture.
2. Cài **Semgrep phiên bản đã pin**.
3. Chạy **validate** và **test**.
4. Chạy scan **src/main/java**.
5. Mở report và source→sink findings.
6. Đối chiếu **known gaps** và test matrix.
7. Kiểm bản sửa bằng unit/integration tests.
8. Nếu cần, chạy ZAP trong sandbox có quyền.
9. Quyết định **PASS/FAIL/REVIEW/INCOMPLETE** theo policy, ghi owner/due date.

### 38.4. Sau bài học, nên tự mở rộng ở đâu?

- **Bài nâng cao 1:** model **@RequestParam("url")** là source trong Spring, có fixtures.
- **Bài nâng cao 2:** model **@RequestBody PreviewRequest.url** và DTO getters.
- **Bài nâng cao 3:** thêm RestTemplate.getForEntity và exchange overloads.
- **Bài nâng cao 4:** viết custom CodeQL query cho source→sink xuyên method.
- **Bài nâng cao 5:** đưa rule vào một Semgrep CI policy có baseline/protected rule review.
- **Bài nâng cao 6:** đo precision/recall trên labeled corpus của framework thực.
- **Bài nâng cao 7:** dùng ZAP và test sink trên isolated staging xác minh egress behavior.
- **Bài nâng cao 8:** viết rule tương đương cho HTTP client Kotlin/WebClient, có tests riêng.

Mỗi bài nâng cao nên giữ nguyên nguyên tắc **test-first, source/sink precision, no secrets và scoped evidence**.

## 39. Tài liệu tham khảo chính thức

Những nguồn sau giúp người học kiểm chi tiết cú pháp với **phiên bản đang sử dụng**. Không coi ví dụ trong bài là đã chạy cho tất cả phiên bản/editions.

### Semgrep — quy tắc, taint, test và CLI

- [Semgrep — Test rules](https://docs.semgrep.dev/writing-rules/testing-rules): chú thích **ruleid/ok/todoruleid/todook**, đặt fixture cạnh rule, lệnh test và tách rules/targets.
- [Semgrep — Taint analysis overview](https://docs.semgrep.dev/writing-rules/data-flow/taint-mode/overview): **mode: taint**, sources, sinks, exactness, propagation, sanitizers.
- [Semgrep — Rule syntax](https://semgrep.dev/docs/writing-rules/rule-syntax/): cấu trúc YAML, pattern và metavariables.
- [Semgrep — Rule testing guide](https://semgrep.dev/docs/writing-rules/testing-rules/): test-first và annotations.
- [Semgrep — CLI reference](https://docs.semgrep.dev/cli-reference): scan/test/validate subcommands, --error, CLI versions và output formats.
- [Semgrep — Writing rules](https://semgrep.dev/docs/writing-rules/overview/): custom rule workflow và conventions.
- [Semgrep — Taint mode reference](https://semgrep.dev/docs/writing-rules/data-flow/taint-mode/): source/sink/sanitizer behavior và nâng cao.
- [Semgrep — Rule testing examples](https://semgrep.dev/blog/2022/testing-autofix-behavior-of-sast-rules/): annotations và test expectations.
- [Semgrep — Semgrep Community Edition](https://semgrep.dev/products/community-edition): engine availability và community scope.
- [Semgrep — Scan with Semgrep in CI](https://semgrep.dev/docs/deployment/core-deployment): CI deployment guidance theo product.
- [Semgrep — Source and scanner diagnostics](https://semgrep.dev/docs/cli-reference): skipped files/errors/output behavior.

### CodeQL, Java/Spring và kiểm thử runtime

- [GitHub CodeQL — CodeQL documentation](https://codeql.github.com/docs/): database analysis, query suites và query testing.
- [GitHub CodeQL — Analyzing data flow in Java](https://codeql.github.com/docs/codeql-language-guides/analyzing-data-flow-in-java/): source-to-sink analysis cho Java.
- [GitHub CodeQL — CodeQL query tests](https://codeql.github.com/docs/writing-codeql-queries/testing-custom-queries/): xây expected results cho custom QL.
- [Spring Framework — RestTemplate API](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): HTTP client calls, URL overloads và API behavior.
- [OWASP — SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): destination allowlist, DNS/IP checks, redirects và defense-in-depth.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): internal APIs vẫn cần policy/least privilege.
- [OWASP — API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x00-header/): API authorization và trust boundaries.
- [OWASP ZAP — Documentation](https://www.zaproxy.org/docs/): proxy, DAST, scanner scope và authentication.
- [OWASP ZAP — Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/): scan job orchestration và report context.
- [OWASP — Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/): các bước scope, evidence và retest.

**Kết luận thực hành:** Một custom SAST rule hữu ích không được đánh giá bằng “YAML nhìn hợp lý” hoặc “CI xanh”. Với API nội bộ, người học phải **định nghĩa trust boundary, viết source/sink chính xác, tạo fixtures ruleid/ok, chạy unit tests, đọc lại source→sink evidence, công bố missing source/sink variants, sửa code theo server-owned destination policy và kết hợp kiểm chứng runtime có quyền**. Semgrep là phép đo mã tĩnh; CodeQL có thể hỗ trợ dataflow phức tạp hơn khi được model; ZAP và integration tests mới cung cấp bằng chứng từ ứng dụng đang chạy. Mỗi kết luận cần gắn **source SHA, rule/engine version, scope, scanner health, test result, reviewer và residual risk**.
