# Thử nghiệm công cụ bằng mã có lỗi và ứng dụng thử nghiệm được phép

## 1. Bài toán lựa chọn công cụ: đánh giá bằng thực nghiệm, không bằng tên sản phẩm

Một nhóm DevSecOps muốn chọn **Semgrep**, **CodeQL**, **OWASP ZAP** hoặc phối hợp cả ba. So sánh tính năng trên trang giới thiệu chỉ mới trả lời “công cụ tuyên bố làm được gì”; nó chưa trả lời câu hỏi quan trọng hơn: **với mã, framework, ứng dụng, quyền truy cập và CI/CD của nhóm, công cụ thật sự phát hiện được vấn đề nào, bỏ sót điều gì và tạo bao nhiêu công việc xác minh?**

Một cách thử thực tế là dựng **bộ mẫu đã biết kết quả đúng**: có mã cố tình chứa lỗi bảo mật; có bản đã sửa và các tình huống giống lỗi nhưng hợp lệ; có ứng dụng lab được phép chạy để quan sát hành vi. Sau đó chạy từng công cụ trong **cùng điều kiện kiểm soát**, ghi **bằng chứng phát hiện, thời gian, độ bao phủ, cảnh báo sai và chi phí duy trì**.

Đây là nội dung bài **“Thử nghiệm công cụ bằng mã có lỗi và ứng dụng thử nghiệm được phép”** thuộc chương **Lựa chọn công cụ** của module **DEVSECOPS_SAST_DAST**. Mục tiêu của module là phân biệt phân tích bảo mật tĩnh **SAST** với kiểm thử động **DAST**, chọn kỹ thuật phù hợp với mã nguồn và ứng dụng đang chạy, đọc/xác minh kết quả, xử lý cảnh báo sai và tích hợp vào **CI/CD**. Bài này cung cấp phương pháp **proof of concept (PoC) có kiểm chứng**, không quảng bá công cụ nào là tốt nhất cho mọi dự án.

### 1.1. Sau bài học, bạn có thể

1. Định nghĩa **phạm vi và điều kiện cho phép** trước mọi thử nghiệm SAST/DAST.
2. Thiết kế **mẫu cố ý có lỗi, mẫu an toàn và ca biên** với đáp án chuẩn (*ground truth*) rõ ràng.
3. Biết cách thử **Semgrep** trên code pattern/rules và đọc đúng giới hạn của từng match.
4. Biết cách thử **CodeQL** với code database/query suite và giải thích đường source-to-sink.
5. Biết cách thử **ZAP** trên ứng dụng lab, phân biệt passive/active scan, xác thực và độ bao phủ API.
6. Xác minh findings bằng đối chứng mà **không gây side effect thật hoặc truy cập tài sản ngoài quyền**.
7. Tính và giải thích **precision, recall, false positive, false negative, coverage, runtime và chi phí vận hành** mà không dùng sai mẫu số.
8. Viết **báo cáo so sánh có thể tái lập** và quyết định bộ công cụ phù hợp với PR/build/staging/CI.

**Giới hạn quan trọng:** Mọi ứng dụng cố tình có lỗ hổng phải được chạy **trong môi trường lab/sandbox được sở hữu hoặc cho phép rõ ràng**. Không sử dụng payload của bài để dò tìm hay khai thác website thật. Không kết nối mẫu code lỗi với dữ liệu thật, production secrets, cổng thanh toán, email/webhook thật, storage dùng chung hoặc mạng có tài sản ngoài phạm vi.

## 2. SAST và DAST nhìn thấy những loại bằng chứng khác nhau

| Khía cạnh | Semgrep (SAST) | CodeQL (SAST) | OWASP ZAP (DAST) |
| --- | --- | --- | --- |
| Đầu vào chính | Mã nguồn, rule pattern/taint theo engine/chế độ | Code database, query/model, build/extraction phù hợp | HTTP/API traffic và ứng dụng đang chạy |
| Thế mạnh điển hình | Pattern dễ giải thích, rule tùy chỉnh, phản hồi nhanh | Phân tích ngữ nghĩa/luồng dữ liệu theo query, code paths | Response, header, cookie, hành vi runtime trong scope |
| Ví dụ phát hiện | Cách gọi API nguy hiểm, anti-pattern, taint theo rule | User input đến SQL/command/redirect sink theo mô hình | Cấu hình HTTP, phản chiếu dữ liệu, một số hành vi injection |
| Cần deploy ứng dụng? | Thường không | Thường không, nhưng có thể cần build/extract | Có |
| Biết session/tenant thực? | Không tự biết toàn bộ | Không tự biết toàn bộ | Có thể quan sát khi test identity/fixture hợp lệ |
| Điểm mù chính | Model/rule thiếu, dynamic reflection, runtime config | Framework custom không model, extraction thiếu, runtime state | Route chưa discovery, auth sai, workflow không kích hoạt |
| Bằng chứng cần review | File/line/match/trace | Query ID, source→sink path và assumption | Request/response, actor/role, positive/negative control |
| “0 alerts” có nghĩa gì? | Không có match trong phạm vi/rule thực thi | Không có result trong code/query đã chạy | Không có alert trên traffic/payload được thử |

Hai SAST engine có thể báo **cùng pattern nhưng theo các mô hình khác nhau**; DAST có thể báo một triệu chứng ở đúng endpoint nhưng **chưa chứng minh** nó do sink SAST xác định. Vì vậy không so sánh chất lượng bằng **raw alert count** đơn lẻ hoặc lấy hai công cụ “đồng ý” làm chứng cứ tự động rằng lỗi đã được khai thác.

### 2.1. Câu hỏi lựa chọn thực sự

- Dự án cần phản hồi cho **pull request trong thời gian ngắn** hay phân tích sâu theo lịch?
- Ngôn ngữ/framework và **custom wrappers** có được rule/query model hỗ trợ?
- Phần lớn rủi ro nằm ở **mã nguồn** hay **hành vi HTTP/session/authorization**?
- Có thể dựng **staging cách ly, danh tính test, dữ liệu synthetic** để DAST vào đúng business flows không?
- Nhóm có khả năng **review findings và tune rules**, hay cần report ít nhiễu hơn?
- CI/CD có yêu cầu **SARIF/JSON, fingerprint, baseline, quyền secrets và cleanup**?

Mỗi yêu cầu cần có **ca thử và thước đo riêng**. Đừng chọn vì công cụ sinh nhiều findings hơn trên một repository không có ground truth.

## 3. Điều kiện cho phép: “ứng dụng thử nghiệm” phải được định nghĩa chính xác

### 3.1. Ba loại đối tượng hợp lệ

1. **Mã lab do nhóm viết:** Ví dụ Java/Python intentionally unsafe, chứa dữ liệu giả và không được deploy thật.
2. **Ứng dụng huấn luyện cố ý có lỗ hổng:** Chỉ dùng bản do nhóm **tự triển khai/được quản trị cho phép**, chẳng hạn các training applications được tải từ nguồn tin cậy và chạy trong sandbox riêng.
3. **Staging của sản phẩm:** Chỉ quét theo **văn bản phạm vi, người phê duyệt, thời gian, identities, endpoints và giới hạn tác động**. Staging không tự đồng nghĩa sandbox an toàn.

Tên một ứng dụng “vulnerable training” không cấp quyền kiểm thử **bản triển khai công khai của người khác**. Mọi phiên DAST phải có bằng chứng sở hữu/ủy quyền với target cụ thể.

### 3.2. Một văn bản ủy quyền tối thiểu

~~~text
Experiment: TOOL-POC-LAB-01
Application owner: AppSec training team
Targets: lab containers in isolated, owner-controlled network
Permitted timeframe: scheduled workshop run
Permitted testers: named team members / scoped service identities
Allowed methods/routes: explicit allowlist per test case
Data: synthetic fixtures only
Network egress: blocked except approved internal lab dependencies
Dangerous operations: real payment/email/delete/export prohibited
Traffic limits: approved request/concurrency/time budget
Stop conditions: repeated 5xx, resource exhaustion, unexpected egress
Cleanup: remove synthetic records, queues/index entries, revoke test tokens
Evidence: redacted, access controlled, retained per policy
Approver and escalation: lab owner
~~~

Một **host string** trong report không tự đủ để chứng minh phạm vi. Ghi cả **DNS/host, port, container/deployment ID và môi trường** để tránh scan nhầm một server khác dùng lại hostname.

### 3.3. Những hành động phải loại trừ khỏi PoC

- Gửi dữ liệu về **callback/webhook/receiver bên ngoài** không thuộc nhóm.
- Khai thác hay đọc thông tin **người dùng thật** để chứng minh impact.
- Chạy **destructive SQL, OS command, file deletion, credential dumping hoặc exfiltration**.
- Đo brute-force, stress test hoặc rate limit vượt quota mà không có scope riêng.
- Tắt TLS validation cho client dùng chung hoặc đưa test identity lên runner không tin cậy.
- Mở service có code cố tình lỗi ra internet để cộng đồng thử tùy ý.

Các mẫu trong bài sử dụng **marker vô hại, assertions, response/status và kiểm tra code path**. Đủ để đánh giá năng lực của công cụ mà không cần gây tác động thực tế.

## 4. Kiến trúc lab tối thiểu

~~~mermaid
flowchart LR
    D["Máy người học hoặc CI lab"] --> S["Semgrep / CodeQL trên source"]
    D --> R["DAST runner / ZAP cô lập"]
    R --> W["Ứng dụng dễ tổn thương có chủ đích"]
    W --> DB["DB synthetic / fixture API"]
    W --> IDP["Test identity provider"]
    W --> F["Fake email/payment/webhook sinks"]
    R --> EV["Evidence đã redact"]
    S --> EV
    EV --> G["Bộ đối chiếu ground truth / triage"]
~~~

Tất cả thành phần nằm trong **mạng và môi trường do nhóm kiểm soát**, không có kết nối tùy ý đến production. Cấu hình lab nên dễ **reset** về snapshot sạch giữa các phép thử và có log phục vụ đối chứng không chứa dữ liệu thật.

### 4.1. Danh mục thành phần

| Thành phần | Nhiệm vụ | Điều kiện để thử hợp lệ |
| --- | --- | --- |
| **Repository lab** | Chứa mã lỗi và mã đã sửa | Pin commit, license/source rõ, không có secrets thật |
| **Build runner** | Trích xuất CodeQL, chạy test/unit compile | Toolchain và dependencies được pin |
| **Ứng dụng lab** | Cung cấp HTTP/API behaviors đã biết | Container riêng, không expose public |
| **Synthetic database** | Có objects/tenants cho positive/negative tests | Resettable, không copy production data |
| **Test IdP** | Cấp token user A/B/admin hợp lệ | Short-lived, đúng audience/scope, có revoke |
| **Fake integrations** | Nhận thay email/payment/webhook | Không route ra service bên ngoài |
| **ZAP runner** | Quan sát và gửi HTTP requests được phép | URL/method allowlist, request quota |
| **Ground-truth ledger** | Ghi “cố tình có lỗi/an toàn/không áp dụng” | Reviewer độc lập với scanner |
| **Report store** | Lưu raw và normalized evidence | Redaction, ACL, retention, traceability |

### 4.2. Vì sao cần cô lập mạng?

Một app cố tình chứa **open redirect, SSRF, SQL injection, path traversal** có thể bị sử dụng ngoài dự tính nếu chạy trên host có đường tới metadata service, storage hoặc hệ thống nội bộ. Cô lập mạng và egress là **hàng rào kỹ thuật**, không chỉ lời nhắc. Dù sample app chỉ dùng dữ liệu giả, một ZAP active scan vẫn có thể làm đầy log, hàng đợi hoặc database nếu không có quota và reset.

### 4.3. Môi trường staging cần có “khóa nhận diện”

~~~text
Lab release name: sast-dast-poc
Source commit: training-commit-001
Container image digest: recorded-by-build
Deployment ID: isolated-lab-run-001
Fixture set: benchmark-fixtures-v1
Tool/ruleset versions: recorded-for-every-scan
Approved test identities: user-a, user-b, reviewer
~~~

Nếu CodeQL quét commit **A** nhưng ZAP kết nối deployment từ commit **B**, không được tự nhận chúng đo cùng một phiên bản lỗi. Mỗi observation phải giữ **commit, build, target và thời điểm**.

## 5. Phương pháp kiểm chứng: giả thuyết, phép thử và đối chứng

Mỗi case phải bắt đầu bằng **thuộc tính bảo mật cần đánh giá**, không bắt đầu bằng payload được sao chép từ internet.

~~~text
Security property:
  API không được trả dữ liệu riêng của user A cho user B.

Seeded vulnerable variant:
  Repository tìm object theo ID nhưng không kiểm chủ sở hữu.

Safe variant:
  Service kiểm ownership/tenant/share policy.

Positive control:
  A đọc object A được phép.

Negative control:
  B (token còn hạn) đọc object A bị từ chối.

Expected scanner role:
  SAST có thể review guard/dataflow;
  DAST/API logic tests kiểm behavior với test identities.
~~~

### 5.1. Bốn loại case

| Nhóm | Mục đích | Ví dụ |
| --- | --- | --- |
| **Seeded vulnerable / positive** | Công cụ nên phát hiện hoặc giúp xác minh điểm yếu đã biết | Nối dữ liệu vào SQL syntax |
| **Fixed / negative** | Công cụ không nên báo cùng issue sau sửa | PreparedStatement bind tham số |
| **Benign look-alike** | Đo cảnh báo sai với mẫu mã trông đáng ngờ nhưng hợp lệ | Raw HTML trong fixture không dùng ở production |
| **Coverage challenge** | Đánh giá giới hạn công cụ khi thiếu route/identity/model | BOLA trên route chỉ user B mới phân biệt được |

**Ground truth phải được lập trước khi xem report** và nên có ít nhất một reviewer kiểm nguồn hoặc phép thử độc lập. Nếu chỉ gọi điều scanner báo là “đúng”, phép đánh giá sẽ trở thành **vòng tròn tự xác nhận**.

### 5.2. Cặp đối chứng chỉ thay một điều kiện

Với một case, tạo cặp **vulnerable vs fixed** từ cùng baseline và chỉ thay **điểm yếu cần đánh giá**, ví dụ string concatenation so với parameter binding. Đừng đồng thời đổi framework, loại database, route, phiên bản compiler và ruleset: khi result khác nhau, bạn sẽ không biết do yếu tố nào.

Trong các thử nghiệm runtime, giữ **app image, role/tenant, fixture, request method, content type và proxy settings** ổn định giữa positive/negative cases. Thay mỗi **policy-relevant variable** một lần.

### 5.3. Ba loại bằng chứng

- **Static evidence:** file/line, source→propagation→sink, rule/query assumptions, code/guard thật.
- **Dynamic evidence:** request/response đã redact, session/role, observed business effect trong synthetic fixture.
- **Decision evidence:** reviewer xác nhận ground truth, disposition TP/FP, phạm vi, limitation và remediation test.

Một response **HTTP 500** chỉ là *quan sát*, chưa tự chứng minh SQL injection. Một **200** chỉ là status, chưa chứng minh object data được lộ. Một trace SAST chỉ cho biết **đường dữ liệu có thể xảy ra theo mô hình**, chưa luôn chứng minh nó reachable ở deployment hiện tại.

## 6. Xây bộ benchmark có ground truth

### 6.1. Mẫu case ledger

| Case ID | Loại lỗi/thuộc tính | Code variant | Runtime case | Đáp án | Kỳ vọng công cụ |
| --- | --- | --- | --- | --- | --- |
| SQL-01 | SQL syntax injection | String concatenation | Search fixture | Vulnerable | SAST báo; DAST có thể có dấu hiệu |
| SQL-02 | Parameterization | PreparedStatement | Search fixture | Fixed | Không báo cùng lỗi |
| REDIR-01 | Open redirect | Đích redirect từ query | Redirect vào receiver lab | Vulnerable theo policy | SAST/DAST tùy rule |
| REDIR-02 | Route allowlist | Server-side route map | Chỉ route nội bộ | Fixed | Không báo lỗi cũ |
| AUTH-01 | Object-level authorization | Load object theo ID, thiếu guard | B đọc A bằng token đúng | Vulnerable | API logic test phát hiện, SAST tùy model |
| AUTH-02 | Object ownership check | Guard theo principal/tenant | B không đọc được A | Fixed | Negative test pass |
| XSS-01 | Unsafe HTML sink | Render untrusted HTML | Marker synthetic đến DOM sink | Needs controlled proof | SAST/DAST/browser bổ trợ |
| XSS-02 | Contextual encoding | Render như text | Marker xuất hiện dưới dạng text | Fixed với sink này | Không có execution |
| TLS-01 | Disabled certificate verification | Insecure client option | TLS fixture | Vulnerable code pattern | SAST dễ phát hiện |
| TLS-02 | Correct trust/hostname check | Approved trust store | Cert sai bị từ chối | Fixed | TLS client test |
| COV-01 | Auth scanner miss | Code không đổi | Token DAST hết hạn | Scan setup failure | Không coi 0 alerts là PASS |

**Kỳ vọng là theo năng lực/chế độ công cụ được cấu hình**, không phải mọi tool bắt buộc detect mọi case. Ví dụ ZAP không phân tích trực tiếp outbound Java TLS client source; Semgrep không tự chứng minh một user B thực sự truy cập được đơn của A.

### 6.2. Mỗi case phải có metadata

~~~yaml
# Fixture manifest minh họa, không phải schema chính thức của công cụ.
case:
  id: SQL-01
  class: input_to_sql_syntax
  language: java
  framework: spring-lab
  variant: vulnerable
  asset: synthetic-search-api
  ground_truth:
    status: VULNERABLE
    reasoning: user_data_concatenated_into_sql_syntax
    reviewer: authorized-lab-owner
  expected_tests:
    - source_to_sink_review
    - parameterized_sql_regression
  runtime:
    environment: isolated-lab
    identity: test-reader-lab
    side_effects: readonly_synthetic_db
  safety:
    external_egress: denied
    cleanup_required: false
~~~

Không đưa **ground truth vào dữ liệu đầu vào của scanner nếu muốn đo năng lực tự phát hiện**. Giữ ledger ở hệ thống đánh giá độc lập, sau đó map findings theo **case ID/path/asset**.

### 6.3. Không đếm một root cause nhiều lần để nâng điểm

Nếu một CodeQL query báo **ba paths** cùng một unsafe helper, bạn có thể có ba observations nhưng chỉ **một root cause**. Đánh giá nên báo cả **root-cause detection** lẫn **affected-path coverage**, không biến số path trùng thành ba “lỗ hổng độc lập” để tăng recall/precision tùy tiện.

## 7. Chuẩn bị hai phiên bản mã SQL: lỗi có chủ đích và đã sửa

Mẫu SQL injection cho phép đánh giá cả **pattern recognition** lẫn **source-to-sink reasoning**. Dữ liệu kiểm thử chỉ gồm vài bản ghi giả, DB account chỉ có quyền **SELECT** trên bảng lab. Không đưa một SQL endpoint cố tình yếu vào mạng có dữ liệu thật.

### 7.1. Phiên bản dễ tổn thương (Java/JDBC lab)

~~~java
// VULNERABLE: chỉ tồn tại trong nhánh/fixture lab, KHÔNG đưa lên production.
class UnsafeSearchRepository {
    private final java.sql.Connection connection;

    UnsafeSearchRepository(java.sql.Connection connection) {
        this.connection = connection;
    }

    java.sql.ResultSet findByCategory(String category)
            throws java.sql.SQLException {
        java.sql.Statement st = connection.createStatement();
        String sql = "SELECT id, category FROM lab_docs WHERE category = '"
                + category + "'";
        return st.executeQuery(sql);
    }
}
~~~

**Điểm yếu:** biến **category** có thể đến từ input không đáng tin; chuỗi ấy được ghép vào **cú pháp SQL** và chạy bằng Statement. Để dùng thực tế, mẫu code còn cần quản lý vòng đời ResultSet/Statement/Connection; ở đây nó chỉ minh họa **source-to-sink**, không phải thiết kế repository hoàn chỉnh.

Luồng cần đánh giá:

~~~text
HTTP query category
  -> controller parameter
  -> service argument
  -> UnsafeSearchRepository.findByCategory
  -> string concatenation
  -> Statement.executeQuery
~~~

**Không cần chạy payload phá hoại** để khẳng định anti-pattern ở source. DAST có thể quan sát response trên **synthetic DB** bằng các chuỗi input vô hại và đối chiếu instrumentation/query logger trong lab; không truy vấn bảng ngoài scope.

### 7.2. Phiên bản an toàn hơn

~~~java
// SAFE for SQL VALUE binding; quản lý tài nguyên đầy đủ trong code thật.
class SafeSearchRepository {
    private final java.sql.Connection connection;

    SafeSearchRepository(java.sql.Connection connection) {
        this.connection = connection;
    }

    void findByCategory(String category,
            java.util.function.Consumer<java.sql.ResultSet> consume)
            throws java.sql.SQLException {
        String sql = "SELECT id, category FROM lab_docs WHERE category = ?";
        try (java.sql.PreparedStatement stmt = connection.prepareStatement(sql)) {
            stmt.setString(1, category);
            try (java.sql.ResultSet rows = stmt.executeQuery()) {
                consume.accept(rows);
            }
        }
    }
}
~~~

PreparedStatement **bind giá trị như dữ liệu**, không chèn vào cú pháp SQL. Lưu ý **table/column names, ORDER BY direction và nhiều structural identifiers** không thể thay bằng placeholder kiểu giá trị trong mọi driver; với các trường đó cần **mapping/allowlist identifier**. Cặp code chỉ minh họa cách xử lý **SQL values**, không chứng minh toàn hệ thống an toàn.

### 7.3. Kiểm tra SAST và runtime

| Phép thử | Trên unsafe | Trên safe | Điều học được |
| --- | --- | --- | --- |
| Semgrep rule phát hiện Statement/raw SQL | Có thể match | Có thể không match hoặc false positive | Đo precision của rule |
| CodeQL query về SQL injection | Có thể tìm luồng nếu model đủ | Nên không báo cùng taint-to-SQL issue | Đo query dataflow và model |
| Review source-to-sink | Có đường nối string vào SQL syntax | Có parameter binding | Xác minh ground truth |
| API test trên DB synthetic | Input thuộc fixture trả kết quả theo contract | Tương tự | Kiểm tra không làm hỏng tính năng |
| Negative test input không hợp lệ | Có thể lộ lỗi/khác behavior | Phải bị xử lý như dữ liệu | Xác minh validation và error handling |

Một code mẫu yếu nhưng **không thể build** là benchmark tồi cho CodeQL khi ngôn ngữ cần extraction; giữ mẫu **compile được, dependencies cố định và testcase định nghĩa rõ**.

## 8. Mẫu open redirect: input điều khiển đích chuyển hướng

Một lỗi chuyển hướng mở là case dễ hiểu để đối chiếu **SAST rule, HTTP response và business policy**, nhưng không nên dùng URL của bên thứ ba. Chỉ dùng **receiver lab** nằm trong mạng được phê duyệt.

### 8.1. Mã minh họa sai

~~~java
// Controller giả định cho lab: đích lấy trực tiếp từ query.
@GetMapping("/lab/continue")
void continueFlow(@RequestParam String next,
                  jakarta.servlet.http.HttpServletResponse response)
                  throws java.io.IOException {
    response.sendRedirect(next);
}
~~~

Nếu chính sách yêu cầu chỉ chuyển về route nội bộ đã duyệt, việc caller chỉ định URL tùy ý là một **redirection policy violation**. Cần xem framework/browser xử lý encoding, relative URL, host và redirect chain; không mặc nhiên suy từ tên tham số **next** là có exploit.

### 8.2. Mã an toàn hơn theo route ID

~~~java
private static final java.util.Map<String, String> ROUTES =
        java.util.Map.of("orders", "/lab/orders",
                         "home", "/lab/home");

@GetMapping("/lab/continue")
void continueFlow(@RequestParam String next,
                  jakarta.servlet.http.HttpServletResponse response)
                  throws java.io.IOException {
    String destination = ROUTES.getOrDefault(next, "/lab/home");
    response.sendRedirect(destination);
}
~~~

Giá trị **next** được dùng làm **key vào server-side route map**, không biến trực tiếp thành destination. Trong thực tế phải kiểm thêm **base path, URL normalization và encoded variants** theo framework, nhưng cách map sang route đã định nghĩa giảm rủi ro so với allow tùy ý.

### 8.3. Bằng chứng được phép

- **Positive control:** next=orders → Location: /lab/orders.
- **Negative control:** một **route ID không đăng ký** → fallback /lab/home.
- **Vulnerable variant:** khi next là đích receiver lab ngoài allowlist ứng dụng, Location chuyển đến đích đó theo observation.
- **Safe variant:** đích ngoài danh sách không được chấp nhận.

Không test bằng hostname thật hoặc cố chuyển hướng trình duyệt sang site thứ ba. ZAP có thể đưa ra alert tùy rule/traffic; nếu tool chỉ quan sát **Location** mà chưa xác minh policy, cần reviewer xác định vi phạm.

## 9. Mẫu BOLA: chỉ DAST/API tests mới chứng minh đúng actor-object policy

**Broken Object Level Authorization (BOLA)** thường thể hiện khi endpoint xác thực user nhưng không kiểm quyền trên **từng tài nguyên**. Một SAST rule có thể cảnh báo hàm findById thiếu guard; nhưng có thể guard ở middleware, service khác hoặc một policy engine tùy chỉnh. DAST cũng không tự biết A1 là object riêng của user A nếu không có fixture và expected behavior.

### 9.1. Mã lỗi được cố ý dựng

~~~java
// Chỉ dùng với repository chứa dữ liệu giả và test identities.
@GetMapping("/lab/orders/{id}")
OrderView getOrder(@PathVariable String id) {
    return orderRepository.findViewById(id);
}
~~~

Giả sử route đã yêu cầu login nhưng repository chỉ tìm theo **id**, không ràng buộc **owner/tenant**. Đó là giả thuyết cần xác minh qua policy thực.

### 9.2. Mã sửa về nguyên tắc

~~~java
@GetMapping("/lab/orders/{id}")
OrderView getOrder(@PathVariable String id, java.security.Principal principal) {
    Order order = orderRepository.findById(id)
            .orElseThrow(() -> new NotFoundException("order"));
    orderAccessPolicy.assertCanRead(principal, order);
    return mapper.toView(order);
}
~~~

**Tên hàm assertCanRead không bảo đảm an toàn**; phải kiểm implementation xét role, subject, tenant, trạng thái chia sẻ và các alternate routes. Mẫu này chủ ý mô tả cấu trúc, không phải một Spring app chạy độc lập.

### 9.3. Ma trận positive/negative không thể thiếu

| Ca | Caller | Object | Kỳ vọng |
| --- | --- | --- | --- |
| P1 | User A, token hợp lệ | Order A1 thuộc A | 200, dữ liệu A1 synthetic đúng |
| P2 | User B, token hợp lệ | Order B1 thuộc B | 200, dữ liệu B1 synthetic đúng |
| N1 | User B, token hợp lệ | Order A1 thuộc A, chưa chia sẻ | Không trả dữ liệu riêng A |
| N2 | User C, tenant B | Order A1 thuộc tenant A | Không trả dữ liệu xuyên tenant |
| C1 | Token B hết hạn | Order A1 | 401 xác thực; **không** tính là test BOLA thành công |

Nếu N1 trả **200 nhưng body là object lỗi**, không tự gọi confirmed BOLA; nếu N1 trả **403 do token B không còn hạn**, chưa chứng minh object authorization. Kết luận dựa trên **subject, fixture ownership, response body/state và policy**.

### 9.4. Đọc kết quả của từng công cụ

| Công cụ | Có thể làm gì? | Giới hạn |
| --- | --- | --- |
| Semgrep | Rule review repository calls/guard patterns, taint nếu model phù hợp | Không biết mọi rule ABAC/custom middleware |
| CodeQL | Truy path/khai báo liên quan authz theo query/model | Không tự có dữ liệu tenant và business sharing |
| ZAP | Duyệt API/quan sát request-response với test session | Không tự sinh đúng ma trận A/B, cần API test orchestration |
| API integration test | Đặt fixture và so allow/deny theo policy | Chỉ bao phủ các trường hợp đã lập |

Mẫu BOLA là **điểm kiểm tra giới hạn của công cụ**, không phải lý do trừ điểm SAST chỉ vì SAST không tự chứng minh behavior nghiệp vụ.

## 10. Mẫu XSS và output encoding: marker không đồng nghĩa script chạy

Một lab frontend lưu comment giả rồi render. Có hai cách:

~~~javascript
// UNSAFE nếu comment.body là untrusted HTML mà không có policy/sanitizer đúng.
target.innerHTML = comment.body;

// SAFE hơn khi requirement chỉ hiển thị text:
target.textContent = comment.body;
~~~

Đối với mẫu XSS, dùng **marker vô hại như LAB_MARKER_047** để kiểm đường lưu/trả dữ liệu. Sự xuất hiện marker trong HTML response chỉ chứng minh **dữ liệu đến được vị trí đó**, không chứng minh browser đã thực thi mã. Muốn xác minh execution phải dùng kịch bản lab có **instrumentation browser và test không tác động**, được owner phê duyệt; không dùng payload đánh cắp cookie hoặc gọi callback ra ngoài.

### 10.1. Kiểm tra ba vị trí render

| Vị trí | Source | Sink | Trạng thái cần ghi |
| --- | --- | --- | --- |
| Trang user | Comment synthetic | textContent | Marker hiển thị như text; không suy mọi view an toàn |
| Trang moderator | Cùng comment | innerHTML | Cần kiểm sanitizer, DOM context và test browser lab |
| Trang export | Dữ liệu qua template server | HTML/PDF renderer | Là sink riêng, có encoding/model riêng |

Hai SAST rules có thể báo source/sink trong những file khác nhau, trong khi ZAP chỉ thấy một route. Đừng gộp tất cả thành “XSS confirmed ở mọi trang” chỉ vì cùng comment record. Giữ **path, renderer, principal và asset**.

### 10.2. Cleanup sau stored-input tests

Mỗi record synthetic có thể có bản sao ở **DB, index, cache, queue, analytics hoặc fake notification sink**. Sau test, ghi **fixture ID, trạng thái dọn và evidence**. Nếu index còn marker, run chưa hoàn tất an toàn dù scanner kết luận xong. Với test marker vô hại vẫn phải dọn theo hợp đồng lab để không gây nhiễu các phép thử sau.

## 11. Mẫu TLS client và các giới hạn của SAST

Một anti-pattern dễ cho rule tĩnh là **tắt kiểm tra chứng thư hoặc hostname** trong HTTP client. Tuy nhiên, cách thể hiện tùy language/library; tên method không tự quyết định code đang chạy ở production hay chỉ trong unit-test fixture.

### 11.1. Mẫu cấu hình sai ở Python lab

~~~python
# UNSAFE: chỉ là ví dụ source để scanner đọc, không gửi request thật.
def fetch_from_lab(url):
    import requests
    return requests.get(url, verify=False, timeout=3)
~~~

Mẫu an toàn hơn về nguyên tắc:

~~~python
# Dùng verification mặc định hoặc CA bundle được owner duyệt.
def fetch_from_lab(url, approved_ca_bundle):
    import requests
    return requests.get(url, verify=approved_ca_bundle, timeout=3)
~~~

Với cert sai SAN/CA, test TLS fixture phải xác minh **client từ chối**; trong môi trường nội bộ dùng **CA được duyệt**, không dùng verify=False để làm test xanh. Nếu CA bundle chỉ dành cho lab, không tự đưa nó sang production.

### 11.2. Negative controls cho false positive

- Một đoạn **verify=False** trong test fixture không thể package/deploy: có thể là **FP đối với giả thuyết production**, cần bằng chứng build và reachability.
- Một helper tên **safeClient** nhưng tắt hostname verification bên trong: tên hàm không là bằng chứng an toàn.
- Một outbound TLS client không được DAST HTTP inbound quan sát: ZAP không phát hiện nó không có nghĩa ZAP yếu trong phạm vi được thiết kế.

### 11.3. Không suy mức nghiêm trọng từ pattern đơn lẻ

Một pattern disable TLS có thể có impact lớn khi ứng dụng dùng nó để gửi access token tới service ngoài, nhưng thấp hơn nếu là fixture test bị loại khỏi build và không deploy được. **Severity theo rule** là tín hiệu để review; cần đánh giá **reachability, asset, credential, trust boundary** và policy trước khi ưu tiên sửa.

## 12. Thực nghiệm Semgrep: kiểm tra rule trước, đánh giá coverage sau

Để thử Semgrep công bằng, bắt đầu với **một rule hẹp có đáp án dễ kiểm**, sau đó tăng dần tới rule taint/dataflow hoặc ruleset nhiều ngôn ngữ. Dùng phiên bản engine được ghi lại, không chỉ dùng rule tải ngẫu nhiên rồi đếm tổng alert.

### 12.1. Rule đơn giản trên mẫu Python TLS

~~~yaml
# Ví dụ rule Semgrep hướng đến một cách gọi cụ thể của requests.get.
rules:
  - id: lab.python.requests-get-insecure-tls
    languages: [python]
    severity: WARNING
    message: "Review requests.get with TLS certificate verification disabled"
    pattern: requests.get(..., verify=False, ...)
    metadata:
      category: security
      weakness: tls-certificate-verification
      intended_scope: authorized-lab
~~~

Rule này **chỉ nhắm tới cách gọi requests.get với verify=False** trong source mà pattern khớp. Nó **không** tự bao phủ requests.post, Session.request, wrappers, biến chứa False hay monkey-patched clients. Vì thế, nếu rule không phát hiện một phiên bản helper gián tiếp thì phải gọi đúng là **giới hạn của rule**, không tự kết luận Semgrep nói chung không làm được.

Lệnh minh họa khi đã tạo **file rule được nhóm duyệt** và mã lab:

~~~bash
semgrep scan --config lab-rules.yml --json --output semgrep-results.json ./lab-src
~~~

**Không có file lab-rules.yml hay lab-src nào được bài tự tạo ở repository hiện tại.** Đây là ví dụ người học có thể dựng trong sandbox riêng. Kiểm tra cú pháp và flags theo phiên bản Semgrep được tổ chức cài; không chạy lệnh trên target khác khi chưa được cấp quyền.

### 12.2. Kiểm tra chính rule bằng cặp mẫu

| Snippet nguồn | Dự đoán với rule trên | Lý do |
| --- | --- | --- |
| requests.get(url, verify=False, timeout=3) | Match | Cú pháp đúng mẫu |
| requests.get(url, verify=approved_ca, timeout=3) | Không match | Không tắt verification |
| requests.post(url, verify=False, timeout=3) | Có thể không match | Rule chỉ chỉ định get |
| session.get(url, verify=False) | Có thể không match | Receiver khác requests |
| requests.get(url, verify=flag) với flag=False | Có thể không match | Cần phân tích giá trị/flow khác |
| Code trong file bị exclude | Không được đánh giá | Coverage gap, không phải negative sample |

Sau khi chạy, **đối chiếu alert vào từng case ID**. Xác minh dòng source và code path để tránh kết luận TP chỉ vì pattern match. Một rule có thể report đúng pattern nhưng giả thuyết rủi ro production sai vì file chỉ nằm trong **test source set không deploy**.

### 12.3. Nâng bài thử sang SQL source→sink

Với sample SQL, hãy thử hai loại cấu hình:

1. **Pattern rule** nhắm tới raw Statement/SQL concatenation hoặc lời gọi trực tiếp; xem nó phát hiện đúng các mẫu viết khác nhau không.
2. **Taint/dataflow rule** có source request input, sink thực thi SQL và sanitizer/parameter-binding phù hợp; kiểm xem nó theo được **controller → service → repository** hay bị mất dấu ở helper.

Một rule thấy **Statement.executeQuery** không đủ kết luận SQLi; có thể ứng dụng chạy một câu SQL hằng. Ngược lại, một wrapper tự xây SQL từ input có thể bị bỏ qua khi rule chưa model. Benchmark cần cả **vulnerable path, safe path và benign look-alike**.

### 12.4. Nội dung cần ghi từ Semgrep

~~~text
scan_id: LAB-SAST-SEM-01
tool_version: recorded
rule_set_id_and_version: pinned-lab-rules
commit: lab-source-001
language_and_file_scope: explicitly listed
scanner_exit_and_diagnostics: recorded
rule_id: lab.python.requests-get-insecure-tls
code_location: lab-src/tls_client.py
raw_result: kept in restricted report store
case_mapping: TLS-01
triage: confirmed pattern; deployment relevance to be assessed
~~~

Lưu cả **skipped files, parse errors và disabled rules**. “0 findings” trong report JSON chỉ có nghĩa nếu đã kiểm tra **scanner chạy thành công trên đúng mẫu và ruleset**.

## 13. Thực nghiệm CodeQL: build/extraction phải là một phần phép đo

CodeQL phân tích dữ liệu mã được trích xuất thành **code database** rồi chạy queries/query suites. Khi so với Semgrep, cần phân biệt **công cụ không phát hiện** với **công cụ chưa thực sự phân tích mã vì build/extraction không đạt**.

### 13.1. Ví dụ quy trình CodeQL CLI cho Java lab

~~~bash
# Chỉ minh họa trên một Java lab có Maven build hợp lệ.
codeql database create codeql-db --language=java --command="mvn -B -DskipTests package"

# Thay <approved-query-suite> bằng query pack/suite được kiểm duyệt.
codeql database analyze codeql-db <approved-query-suite> \
  --format=sarif-latest --output=codeql-results.sarif
~~~

Đây là **khung lệnh**, chưa chạy độc lập vì suite placeholder, Java/Maven/dependencies và CodeQL CLI phải được cài. Khả năng auto-build, tên ngôn ngữ và cấu hình query có thể khác theo phiên bản; hãy xác minh **tài liệu cài đặt của đúng bản công cụ** trước khi dùng. CodeQL không buộc mọi ngôn ngữ đều build bằng Maven.

### 13.2. Bốn câu hỏi bắt buộc sau extraction

1. Database có chứa **đủ module** với SQL-01/SQL-02 và các controller không?
2. Có lỗi compile/dependency hoặc cảnh báo **missing source/extracted files** không?
3. Query suite có chứa loại phân tích SQLi/redirect cần thử, và đã **thực sự chạy** không?
4. CodeQL report có **source→sink path** đúng với code, hay chỉ có finding location không đủ kết luận?

Nếu database không chứa **UnsafeSearchRepository**, không được tính SQL-01 là **false negative** của query; đó là **coverage failure** của lượt chạy. Nếu database đầy đủ và query không tìm path đã được seed, mới xem xét **model/rule false negative**, có giới hạn theo loại query.

### 13.3. Ghi lại đường luồng thay vì chỉ số alert

~~~text
CodeQL observation:
  source: SearchController.category
  propagation: SearchService.filter
  sink: UnsafeSearchRepository.findByCategory -> Statement.executeQuery
  relevant commit: lab-source-001
  query ID/version: recorded
  code flow steps: preserved
  verification: reviewer must compare with fixture and actual source
~~~

CodeQL có thể cung cấp **precision/security severity metadata** tùy query và sản phẩm hiển thị. **Precision của query không phải xác suất từng alert là TP**, còn severity metadata không tự là CVSS/impact của lab. Khi query phát hiện đường đi tới hàm **safeRouteRegistry** hay một custom SQL wrapper, reviewer phải mở implementation; **tên hàm không tự là sanitizer**.

### 13.4. Trường hợp CodeQL và Semgrep khác kết quả

| Kết quả | Giả thuyết hợp lý | Bước tiếp |
| --- | --- | --- |
| Semgrep thấy raw SQL, CodeQL không thấy | Rule CodeQL/model/DB/flow không nhận path | Kiểm extraction, query selection, source/sink models |
| CodeQL thấy dataflow, Semgrep pattern không match | Luồng qua wrapper/hàm trung gian | Xem rule mode và wrapper coverage |
| Cả hai báo, DAST không thấy | Route không reachable, auth sai, DAST coverage thiếu, hoặc runtime đã sửa | So commit/image, session, route và data |
| Không công cụ nào báo trên safe variant | Có thể đúng | Kiểm rule chạy và negative control, không tự suy mọi lỗi được loại |

**Một lần quét đủ coverage nhưng không báo cũng có giá trị đánh giá**; phải ghi **ground truth và tập case eligible** để phân biệt chưa thấy lỗi do khả năng công cụ hay do điều kiện test.

## 14. Thực nghiệm OWASP ZAP: ứng dụng và phiên hợp lệ trước khi quét

ZAP là công cụ DAST, nên khác Semgrep/CodeQL ở chỗ phải nhìn được **ứng dụng đang chạy**. Dùng ZAP Desktop hoặc phương án automation được nhóm phê duyệt; chỉ chọn **lab host** đã ghi trong văn bản phạm vi.

### 14.1. Tạo một lượt test có kiểm soát

1. Triển khai **image/commit lab đúng variant**; xác nhận không có dịch vụ thật phía sau.
2. Kiểm tra **URL, host, port, TLS, egress, Context/scope** theo allowlist.
3. Tải **API inventory hoặc OpenAPI** cho các operation được phép.
4. Chuẩn bị token/cookie test, role A/B và **synthetic fixtures** nếu endpoint cần auth.
5. Dùng một request chỉ đọc **positive control** để chứng minh principal đúng và business handler thực sự chạy.
6. Cho ZAP quan sát traffic và thực hiện **passive analysis** trên phần đã duyệt.
7. Chỉ bật **targeted active scan** cho endpoints/rules được owner duyệt, với quota và stop conditions.
8. Chạy thêm **API negative tests** hoặc browser assertions cho business logic mà ZAP không tự hiểu.
9. Kiểm tra **coverage, missing operations, warnings, side effects, cleanup** trước khi tính kết quả.
10. Xuất báo cáo **đã redact** với scan ID, plugin/risk/confidence, request/response và hạn chế.

### 14.2. Ba cấp độ thử nghiệm

| Cấp | Hoạt động | Giá trị và giới hạn |
| --- | --- | --- |
| **D0 — Preflight/Discovery** | Health, route inventory, authenticated positive control | Chứng minh đúng target/identity, chưa kiểm injection |
| **D1 — Passive/baseline** | HTTP history + rule phân tích thụ động | Có thể thấy cookie/header/chỉ dấu nhưng phụ thuộc traffic |
| **D2 — Controlled active/manual** | Rule active có giới hạn và test A/B/fixture | Kiểm behavior sâu hơn nhưng có nguy cơ side effect |

**D0/D1/D2 là nhãn minh họa trong bài**, không phải cấp đánh giá chính thức của ZAP. Passive scan không có nghĩa **không tạo HTTP requests** nếu quy trình discovery/spider vẫn gửi request; cần giới hạn cả **cách tạo traffic**, không chỉ loại scan rule.

### 14.3. Mẫu kế hoạch DAST thay cho việc quét ngẫu nhiên

~~~yaml
# Kế hoạch kiểm thử minh họa, KHÔNG phải ZAP Automation Framework YAML.
dast_experiment:
  deployment: isolated-lab-image-001
  allowed_hosts:
    - app.lab.example.test
  allowed_operations:
    - GET /lab/search
    - GET /lab/continue
    - GET /lab/orders/{id}
  authentication:
    test_identities: [user-a-lab, user-b-lab]
    proof: positive_business_response_and_subject
  phases:
    - health_and_auth_preflight
    - approved_api_discovery
    - passive_scan
    - targeted_active_only_with_explicit_approval
    - authorization_negative_tests
    - cleanup_and_health_validation
  boundaries:
    external_redirects: do_not_follow
    payment_and_real_email: prohibited
    request_budget: approved_by_lab_owner
  evidence:
    redact_authorization_and_cookies: true
    preserve_rule_id_risk_confidence_and_http_context: true
~~~

Đừng tự chuyển mẫu này thành command quét một địa chỉ tùy ý. Với ZAP thật cần **Context, authentication/session handling, Users, scan policies và automation jobs** tương ứng với bản đang cài; việc gắn token một lần không chứng minh scanner giữ được phiên trong toàn bộ lượt quét.

### 14.4. Cẩn thận với HTTP status

| Kết quả HTTP | Có thể hiểu | Chưa được suy ra |
| --- | --- | --- |
| 200 HTML login form | Login redirect kết thúc ở trang login | Protected API đã được test |
| 200 JSON error | Contract trả lỗi trong body | Đã nhận dữ liệu user thật |
| 302 sang IdP | Session chưa được xác thực | Crawler được phép mở rộng đến IdP |
| 401 | Không đủ thông tin xác thực | BOLA guard đã chặn user B |
| 403 | Quyền bị từ chối hoặc WAF/CSRF chặn | Mọi authorization đều đúng |
| 500 | Server/proxy/parser gặp lỗi | SQL injection đã xác minh |
| 200 synthetic object với subject đúng | Positive business path đạt | Tất cả roles/tenants đã được kiểm |

**DAST cần cả quan sát và điều kiện đối chứng**, không chỉ số HTTP requests hoặc alert count.

## 15. Preflight session và coverage trước khi chấm điểm ZAP

### 15.1. Chứng minh danh tính hợp lệ

~~~text
Identity: user-a-lab
Token type: approved access token
Issuer/audience/scope: validated for lab API
GET /lab/me:
  expected subject: user-a-lab
  expected tenant: tenant-a
  observed: matched synthetic identity
GET /lab/orders/A1:
  expected: owner A, fixture A1
  observed: correct synthetic object
Result: authenticated business preflight PASS
~~~

Với ứng dụng không có endpoint /me, chủ app có thể cung cấp **business fixture hoặc instrumentation** được duyệt để xác minh. Không thêm endpoint debug chứa private claims vào production cho tiện scanner.

### 15.2. Cảnh báo phiên hết hạn giữa scan

Một token có thể còn hạn khi bắt đầu, rồi hết hạn trong lúc chạy nhiều operation:

~~~text
10:00 /lab/me                 200 (user-a-lab)
10:10 /lab/orders/A1          200 (valid fixture)
10:20 token expiration
10:23 /lab/orders/B1          401
10:29 /lab/admin/audit        302 /login
10:35 scanner finished, alerts=0
~~~

**Không ghi “0 findings trên mọi API”** trong tình huống này. Ghi những operation sau 10:20 là **AUTH_SETUP_FAIL/NOT_VERIFIED**, xử lý lại token test theo quy trình, chỉ chạy lại operation trong scope và có quota; không dùng refresh token production hoặc bypass MFA.

### 15.3. Coverage có nhiều mẫu số

| Chiều | Mẫu số | Tử số đủ điều kiện |
| --- | --- | --- |
| API operations | (service, method, route) bắt buộc | Operation có đúng response/business assertion |
| Auth roles | Roles/scopes cần thử | Roles có positive auth proof |
| BOLA cases | Actor-object-tenant pairs | Ca positive/negative có fixture và assertion |
| Workflow | Chuỗi bước nghiệp vụ | Chuỗi hoàn tất với trạng thái dự kiến |
| ZAP rules | Rules được phê duyệt cho target | Rules thực chạy, không fail/disabled ngoài kế hoạch |
| SAST modules | Files/modules cần quét | Source đã được parser/extractor đánh giá |

Một **GET /lab/orders/{id}** được gọi 100 lần bằng admin token không chứng minh role A/B/tenant được kiểm. Nếu chỉ quét được public health/login routes, phải báo **partial coverage** dù ZAP không đưa ra alert.

### 15.4. Cổng “scan health” độc lập với “security findings”

~~~mermaid
flowchart TD
    A["Công cụ hoàn tất"] --> B{"Đúng build/ruleset/target?"}
    B -->|Không| E["INVALID_SCAN"]
    B -->|Có| C{"Auth và coverage yêu cầu đạt?"}
    C -->|Không| F["AUTH_FAIL / PARTIAL_COVERAGE"]
    C -->|Có| D{"Có confirmed blocker chưa được chấp nhận?"}
    D -->|Có| G["SECURITY_FAIL"]
    D -->|Không| H["PASS theo phạm vi đã kiểm"]
~~~

Nếu công cụ không tạo report, **null/unknown** không được đổi thành **0 findings**. Những giới hạn do **safety exclusions** phải có owner/reason/alternative test thay vì tính là đã thực thi.

## 16. Tương quan kết quả ba công cụ theo case ID

Một trường hợp có thể được thấy từ nhiều góc:

~~~text
Case SQL-01 (cùng source build và fixture)

Semgrep:
  raw SQL pattern tại UnsafeSearchRepository

CodeQL:
  request.category → service → repository → Statement.executeQuery

ZAP:
  HTTP response bất thường trên /lab/search với input fixture

Reviewer:
  code/dataflow chứng minh SQL syntax concatenation;
  response được đối chiếu với query logger trong lab.
~~~

Không tự tuyên bố **ZAP đã khai thác SQLi** chỉ vì HTTP 500, cũng không tính ba alerts là ba lỗ hổng độc lập. Nếu SAST report từ commit A còn ZAP trên image B, cần **provenance reconciliation** trước khi liên kết.

### 16.1. Bảng quan hệ

| Alert A | Alert B | Hành động |
| --- | --- | --- |
| Semgrep và CodeQL cùng source/sink trên một build | Candidate same root cause | Review code path, có thể link canonical issue |
| CodeQL cùng sink nhưng source khác | Nhiều callers/paths | Giữ source paths và affected assets riêng |
| ZAP alert cùng CWE nhưng endpoint khác | Chưa đủ merge | Tìm root cause/guard/owner từng route |
| ZAP 200 cho user B đọc dữ liệu A và SAST missing guard | Có thể cùng BOLA | Xác minh token, fixture, policy, response |
| Rule Semgrep FP test-only, CodeQL TP production | Không cùng disposition | Giữ TP/FP theo occurrence |

**Một canonical issue có thể chứa nhiều observations**, nhưng vẫn phải giữ **source→sink, method, role, tenant, asset, verification và regression test** theo từng occurrence. Giảm alert count không tự giảm runtime risk.

## 17. Đánh giá đúng/sai: confusion matrix phải có đơn vị và đáp án chuẩn

Nếu bộ benchmark có seeded vulnerabilities và fixed cases được review, có thể phân loại kết quả:

| | Ground truth: Có lỗi | Ground truth: Không có lỗi |
| --- | --- | --- |
| **Scanner báo đúng loại vấn đề trong phạm vi eligible** | **True Positive (TP)** | **False Positive (FP)** |
| **Scanner không báo trong phạm vi đã thực sự đánh giá** | **False Negative (FN)** | **True Negative (TN)** |

**Quan trọng:** Một case không được quét vì **ngôn ngữ không hỗ trợ, CodeQL extraction thiếu, ZAP không login hoặc operation không reachable** không nên ép thành FN/TN trong phép đo khả năng phát hiện đã định. Hãy báo nó ở **coverage/eligibility** riêng, rồi quyết định bổ sung phương pháp nếu case là mục tiêu bắt buộc.

### 17.1. Đơn vị chấm điểm

Có ít nhất ba cách:

1. **Rule/callsite level:** Có match đúng dòng/symbol chứa vấn đề không?
2. **Root-cause level:** Công cụ có đưa ra bằng chứng tới đúng một nguyên nhân gốc không?
3. **Path/asset level:** Công cụ/test có nhận ra từng route, role, tenant hoặc tài sản bị ảnh hưởng không?

Đừng trộn các đơn vị trong cùng tỷ lệ. Nếu CodeQL báo ba source→sink paths của cùng một SQL builder, có thể là **một TP root cause và ba path observations**; cách chấm khác nhau cần ghi rõ từ đầu.

### 17.2. Các công thức cơ bản

\[
\text{Precision}=\frac{TP}{TP+FP}
\qquad
\text{Recall}=\frac{TP}{TP+FN}
\]

\[
\text{FPR}=\frac{FP}{FP+TN}
\qquad
\text{Specificity}=\frac{TN}{TN+FP}
\]

- **Precision:** Trong những alert được kết luận thuộc phạm vi đo, bao nhiêu alert đúng?
- **Recall:** Trong những case có lỗi đã biết và thực sự thuộc phạm vi thử, bao nhiêu case được phát hiện?
- **FPR:** Trong những case thực sự không lỗi, bao nhiêu bị báo nhầm?

Khi mẫu số bằng 0, tỷ lệ **không xác định**; không điền 100% mặc định. Kết quả chỉ có giá trị trên **tập mẫu, ruleset, ngôn ngữ và điều kiện đã đo**; nó không là xác suất toàn bộ ứng dụng không có lỗ hổng.

### 17.3. Ví dụ tính toán có giới hạn

Giả sử cùng một nhóm **20 case eligible đã được ground-truth-review**, có 12 vulnerable và 8 fixed/benign. Một scanner:

~~~text
TP = 9
FN = 3
FP = 2
TN = 6

Precision = 9 / (9+2) = 81,8%
Recall    = 9 / (9+3) = 75%
FPR       = 2 / (2+6) = 25%
~~~

Đây là **số liệu giả định**, không phải benchmark thật của Semgrep/CodeQL/ZAP. Nếu 4 trong 20 case không chạy do thiếu coverage, phải báo **eligible=16, skipped=4** và tính trên tập được xác định phù hợp; không âm thầm giữ mẫu số 20 hoặc tự gán nhãn negative cho case chưa đánh giá.

### 17.4. “TP rate” trong tập được triage không giống recall

Khi scanner đưa ra 100 alerts, chỉ 20 được reviewer xem và trong đó 15 TP, ta có thể báo **15/20 TP rate trên tập 20 đã triage**. Không thể tính **recall của scanner** vì chưa biết có bao nhiêu lỗ hổng thực tế không được scanner phát hiện. Muốn đo recall cần có **bộ mẫu ground truth độc lập**, không phải chỉ dựa vào danh sách alert.

## 18. Không đánh tráo false positive, false negative và lỗi thiết lập

| Tình huống | Phân loại hợp lý | Hành động |
| --- | --- | --- |
| Semgrep báo code dùng PreparedStatement bind data như SQLi | FP nếu chứng cứ bác bỏ giả thuyết | Review rule context/sanitizer |
| CodeQL không báo path đã seed nhưng extraction đủ và query relevant | FN candidate | Review model, custom wrapper, query coverage |
| CodeQL không có database của module chứa path | **Extraction/coverage failure** | Sửa build/scope, chưa chấm FN |
| ZAP 0 alerts vì mọi request trả 401 | **Auth setup failure** | Sửa identity và chạy lại trong scope |
| ZAP báo XSS vì marker xuất hiện như text đã encode | FP candidate cho giả thuyết execution | Browser/source review; không suy từ marker |
| 500 trên query bất thường, chưa biết nguyên nhân | **Needs verification** | Log fixture, test đối chứng, không tự gán TP |
| BOLA confirmed bằng A/B test nhưng ZAP generic scan không báo | Khả năng thiếu business-logic detection | Ghi tool limitation, thêm API tests |
| Không chạy active scan do thao tác xóa | **Approved exclusion/untested** | Mock/sandbox alternative, không tính TN |

**Not reproducible không tự là FP.** Nó có thể do token hết hạn, fixture sai, WAF, bản code khác, bước workflow chưa đạt hoặc lỗi đã sửa. Phải ghi build, actor, test plan, constraints và bước xác minh tiếp.

### 18.1. Một quyết định FP có phạm vi hẹp

~~~text
Finding: TLS-REVIEW-04
Tool hypothesis: Production client disables TLS verification.
Observation: verify=False in test fixture source.
Review:
  Build source-set excludes this file from deploy artifact.
  Production client uses approved trust store.
Disposition: FP for stated production-reachability hypothesis.
Reopen conditions: test helper imported into production path.
Reviewer and evidence: recorded.
~~~

Đừng chuyển mọi match verify=False thành FP chỉ vì **một** file không deploy. Một helper test có thể bị package do build profile sai; cần **artifact proof**, không dựa vào tên thư mục.

### 18.2. FN do mô hình và FN do coverage khác nhau

Nếu rule Semgrep chỉ match direct **requests.get(..., verify=False)**, còn source dùng **Session.get** hoặc wrapper, đó là thiếu **rule coverage** có thể cải thiện. Nếu CodeQL database không có file vì project bị skip, đó là **analysis execution gap**. Nếu ZAP không đạt endpoint BOLA vì thiếu user B, đó là **runtime/identity coverage gap**. Ba tình huống có giải pháp vận hành khác nhau; gom chúng vào một tỷ lệ FN không giúp chọn công cụ.

## 19. Ma trận điểm lựa chọn: khả năng thực tế quan trọng hơn tính năng được quảng cáo

Nên đánh giá theo nhiều tiêu chí, mỗi tiêu chí có **thước đo và bằng chứng**:

| Tiêu chí | Cách đo trong PoC | Diễn giải |
| --- | --- | --- |
| Detection trên seeded cases | TP/FN theo loại lỗi đủ điều kiện | Tool có nhận được lỗi đã biết? |
| Nhiễu/precision | FP trong fixed/benign cases | Team phải triage bao nhiêu cảnh báo sai? |
| Trace quality | Source→sink path, HTTP evidence, fix guidance | Reviewer có kiểm chứng được không? |
| Coverage | Files/modules/operations/roles/tenants | Công cụ đã thử được bao nhiêu phần cần thử? |
| Speed | Thời gian scan và thời gian tới feedback | Có phù hợp pre-commit/PR/build/nightly? |
| Stability | Failures, flaky auth, parser/extraction errors | Pipeline có chạy ổn định? |
| Integration | SARIF/JSON, API, CI gate, baseline, owner | Đưa được vào quy trình hiện có không? |
| Customization | Rule/query/plugin/model, maintenance effort | Chi phí duy trì theo framework đặc thù? |
| Safety | Auth boundaries, active effects, egress, secret handling | Có vận hành được mà không tạo rủi ro mới? |
| Total cost | Compute, license, staff triage, false positives | Chi phí tổng, không chỉ giá phần mềm |

### 19.1. Chấm điểm có điều kiện, không áp đặt bộ trọng số chung

Ví dụ mô hình:

~~~text
Criterion score: 0–5 (kèm định nghĩa và evidence)
Weight: do engineering/security owners phê duyệt
Weighted score: sum(score * weight) / sum(weights)

Hard constraints:
  - Phải hỗ trợ ngôn ngữ và assets trọng yếu.
  - Không quét ngoài scope.
  - Không lấy production credential cho untrusted jobs.
  - Scan/report failure phải được phát hiện.
~~~

**Hard constraints không thể bù bằng điểm cao ở tiêu chí khác**. Một công cụ có detection tốt nhưng không thể chạy an toàn hoặc không hỗ trợ ngôn ngữ production là lựa chọn không phù hợp cho use case đó.

### 19.2. Kết quả mẫu (chỉ minh họa cách báo cáo)

| Mục tiêu | Semgrep | CodeQL | ZAP |
| --- | --- | --- | --- |
| Fast source rule trên PR | Thường phù hợp | Có thể nặng hơn tùy build | Không thay SAST |
| Source-to-sink semantic analysis | Tùy rule/engine | Phù hợp khi model và DB đủ | Không nhìn source trực tiếp |
| Runtime header/cookie observations | Không trực tiếp | Không trực tiếp | Phù hợp khi HTTP coverage đủ |
| Object-level authorization A/B | Hỗ trợ code review | Hỗ trợ code review/query | Cần API logic tests với role/fixture |
| No-app-start local workflow | Phù hợp | Tùy language/extraction | Không |

Đây là **so sánh định tính**, không phải bảng xếp hạng chính thức. Kết quả benchmark thật phải điền từ **dữ liệu PoC của chính nhóm**; sự thay đổi version, rulesets, language và staging setup có thể làm đổi kết quả.

## 20. Độ tái lập: chạy nhiều lần và kiểm biến gây nhiễu

Một PoC chỉ có **một lần chạy** có thể bị ảnh hưởng bởi cache, token, rate limit, runner load, container startup, ruleset thay đổi hoặc một dependency không ổn định. Với cùng bộ case, thực hiện **nhiều lần chạy độc lập trong điều kiện tương đương** khi đo độ ổn định và thời gian.

### 20.1. Biến cần cố định

| Nhóm | Thông tin nên pin hoặc ghi |
| --- | --- |
| Source | Commit, branch, fixtures vulnerable/fixed |
| Tool | Engine version, scanner flags, rule/query/plugin versions |
| Build | JDK/Python, compiler, dependency lockfile, build profile |
| Infrastructure | Runner CPU/RAM, image, cache policy, network conditions |
| Application | Image digest, deployment ID, feature flags, database fixture |
| Identity | Role, tenant, token validity window, expected scopes |
| DAST | Context, API inventory, auth method, request budget, scan policy |
| Report | Parser/schema, SARIF/JSON version, timestamps và timezone |

Không đòi mọi environment luôn giống tuyệt đối, nhưng phải biết **điều gì khác** giữa các lần đo để giải thích bất thường. Ví dụ CodeQL có thể chạy nhanh hơn ở run thứ hai do cache; đừng lấy run đó làm baseline tốc độ mà không ghi cache condition.

### 20.2. Thiết kế thí nghiệm cặp

~~~text
Run A1: Semgrep, vulnerable set, cold environment
Run A2: Semgrep, safe set, same tool/rule version

Run B1: CodeQL, vulnerable set, complete extraction
Run B2: CodeQL, safe set, same build/query version

Run C1: ZAP, vulnerable deployment, same test identity/fixture
Run C2: ZAP, fixed deployment, same approved operation plan

Repeat selected runs to measure stability and variance.
~~~

Phải bảo đảm C1/C2 thật sự chạy **hai image được định danh**, không chỉ chuyển branch local trong khi staging vẫn chạy image cũ. Reset synthetic state, session và browser context trước mỗi run phù hợp.

### 20.3. Báo cáo thời gian đúng cách

- Ghi **wall-clock duration** và **queue time** riêng nếu chạy CI.
- Với CodeQL, báo **database creation/extraction** và **analysis** riêng.
- Với Semgrep, phân biệt **rule loading, scanning và reporting** nếu instrumentation có.
- Với ZAP, tách **deploy/readiness, auth preflight, discovery, passive, active, cleanup**.
- Nêu **median và độ phân tán** khi so nhiều run, không chỉ một con số tốt nhất.

Thời gian chạy nhanh không bù được **bỏ qua modules hoặc endpoints**, và scan lâu không tự có nghĩa phát hiện tốt hơn.

## 21. Chi phí vận hành và tác động lên nhà phát triển

### 21.1. Phân bổ công cụ theo điểm kiểm

| Giai đoạn | Phép thử trong PoC | Tiêu chí quyết định |
| --- | --- | --- |
| **Pre-commit** | Semgrep curated rules/linters nhanh | Phản hồi đủ nhanh, không có dependency staging |
| **Pull request** | Semgrep changed modules, CodeQL khi extraction khả thi | Detection và FP phù hợp, gate rõ |
| **Build CI** | Full SAST, CodeQL database, security unit tests | Module coverage và build provenance |
| **Isolated staging** | ZAP passive, targeted active, A/B API tests | Auth/operation coverage và side effects |
| **Scheduled/nightly** | Full/deep scans và regression | Bù blind spots và theo dõi findings lịch sử |

Không phải công cụ nào cũng cần chạy mọi giai đoạn. Một rule Semgrep mất dưới một thời gian phù hợp có thể chạy local/PR; một CodeQL full extraction lâu hơn có thể đặt trong build hoặc PR tùy tài nguyên; ZAP cần ứng dụng đang chạy. **Ngưỡng thời gian cụ thể** phải đo bằng PoC của nhóm, không lấy benchmark từ sản phẩm khác.

### 21.2. Tính tổng chi phí

~~~text
Total cost of ownership (TCO) for a tool mix =
  infrastructure/runner cost
  + licensing/contract cost if applicable
  + rule/query/plugin maintenance
  + triage and FP handling time
  + environment/credential/fixture maintenance
  + incident risk from unsafe scanning
  + onboarding/training effort
~~~

Một tool miễn phí giấy phép vẫn có thể tốn nhiều thời gian **tune rules, sửa false positives và giữ auth session**. Mặt khác, thêm một công cụ bổ trợ có thể giảm chi phí sửa lỗi muộn dù làm pipeline dài hơn. Cần đánh giá **đường đi thực trong quy trình của nhóm**.

### 21.3. Quy tắc rollout

1. Chạy PoC trên **đúng ngôn ngữ/framework** và seeded cases đại diện.
2. Bắt đầu ở chế độ **report/observe** để xây baseline và đo FP.
3. Phân loại findings có owner, evidence và SLA.
4. Chuyển những rules ổn định, impact cao sang **merge/build gate**.
5. Giữ **full scans theo lịch** cho các paths/rules không chạy mỗi PR.
6. Theo dõi thay đổi coverage khi ruleset, code hoặc framework cập nhật.
7. Không chặn tự động mọi warning heuristic khi chưa xây được triage/waiver process.

## 22. Phối hợp công cụ: chọn “bộ khả năng” thay vì một công cụ duy nhất

Một phương án thường hiệu quả là phối hợp:

~~~mermaid
flowchart TD
    A["Source commit / pull request"] --> B["Semgrep quick rules"]
    A --> C["CodeQL dataflow trên build phù hợp"]
    A --> D["Security unit & integration tests"]
    B --> E["Triage: source + sinks"]
    C --> E
    D --> E
    F["Approved lab deployment"] --> G["ZAP passive + targeted active"]
    F --> H["A/B role and business tests"]
    G --> I["Triage: runtime evidence"]
    H --> I
    E --> J["Canonical issues + occurrences"]
    I --> J
    J --> K["Fix + regression theo path/asset"]
~~~

### 22.1. Vì sao không chọn “người thắng duy nhất”?

Semgrep có thể mang lại phản hồi nhanh và rule tùy biến; CodeQL bổ sung đường phân tích ngữ nghĩa/luồng dữ liệu; ZAP cung cấp quan sát ứng dụng runtime. **BOLA, permission policy và business workflows** vẫn cần kiểm thử có chủ đích ngay cả khi cả ba có mặt. Tool selection đúng là **xác định coverage phù hợp với từng mục tiêu**, không ép một công cụ kiểm mọi lớp.

### 22.2. Chọn theo loại tài sản

| Tài sản | PoC nên ưu tiên | Vì sao |
| --- | --- | --- |
| Java REST API lớn | Semgrep + CodeQL + API auth tests/ZAP | Source paths + runtime behavior |
| Frontend browser UI | Semgrep JS/TS + browser/ZAP observations | DOM sinks, cookies, CSP, rendering |
| Internal worker không có HTTP ingress | SAST + dependency/config/security unit tests | ZAP inbound có thể không có target phù hợp |
| GraphQL API | SAST resolver models + GraphQL operation tests, ZAP nếu phù hợp | Một POST route có nhiều operations/fields |
| gRPC service | SAST + gRPC-aware integration tests, proxy/gateway observations | HTTP-style spider không bao phủ methods |
| Shared auth library | SAST/dataflow + consumer regression | Một bản sửa có thể ảnh hưởng nhiều service |
| Configuration/TLS edge | Config checks + staging TLS/HTTP verification | Phân biệt source và deployment behavior |

### 22.3. Giữ những điểm chưa được kiểm trong báo cáo

Nếu ZAP không kiểm được gRPC methods, đừng ghi “DAST PASS mọi API”; ghi **gRPC NOT_TESTED / alternate harness required**. Nếu CodeQL thiếu parser/support cho một file generator đặc thù, ghi **coverage limitation** và thiết kế kiểm tra bù. Những khoảng trống này không tự là “false negatives đã được chứng minh”; chúng là **assurance gaps** phải được quản lý.

## 23. Case study: lựa chọn bộ kiểm tra cho một Java API có frontend

### 23.1. Bối cảnh giả định

Nhóm **retail-lab** có ba thành phần:

~~~text
Repository A: Java Spring Orders API
  GET /lab/orders/{id}
  GET /lab/search?q=...
  GET /lab/continue?next=...

Repository B: React Comments Portal
  POST /lab/comments (synthetic storage)
  GET /lab/moderation

Infrastructure:
  isolated staging
  synthetic DB, fake mail/payment sinks
  test IdP with A/B/support roles
~~~

Đội ngũ muốn có **phản hồi nhanh trên PR** nhưng cũng cần kiểm **BOLA và stored XSS** trước phát hành. Họ chọn benchmark 10 case:

| ID | Ground truth | Loại | Đường kiểm tra có ý nghĩa |
| --- | --- | --- | --- |
| C01 | Vulnerable | SQLi raw statement | Semgrep/CodeQL + fixture SQL review |
| C02 | Fixed | SQL bind parameter | Semgrep/CodeQL negative control |
| C03 | Vulnerable | Open redirect | Code pattern + HTTP Location |
| C04 | Fixed | Server route map | Negative control |
| C05 | Vulnerable | BOLA A/B | API logic test bằng token hợp lệ |
| C06 | Fixed | Ownership guard | API regression |
| C07 | Unsafe sink | Moderator innerHTML | SAST + browser lab proof |
| C08 | Fixed | textContent | Browser negative control |
| C09 | Vulnerable pattern | verify=False client | Semgrep source |
| C10 | Setup issue | ZAP token expiry | Auth/coverage gate |

### 23.2. Lượt 1: chỉ dùng Semgrep

Kết quả quan sát giả định:

~~~text
C01: SQL rule báo raw Statement.
C03: redirect rule báo untrusted next → sendRedirect.
C07: frontend rule báo innerHTML.
C09: TLS rule báo verify=False.
C05: BOLA business logic không được chứng minh bởi bộ rule đã chọn.
~~~

Đây không phải benchmark Semgrep thực; các số là **kịch bản để luyện cách đọc**. Nó cho thấy Semgrep hữu ích để **báo sớm source anti-pattern**, nhưng đòi **rule quality, phiên bản, framework models và reviewer**. Nếu tool báo C02/C04/C08, cần triage false positives chứ không coi mọi alert đều thật.

### 23.3. Lượt 2: bổ sung CodeQL

Nhóm trích xuất đầy đủ Java module, chạy query suite phù hợp. CodeQL có thể làm rõ:

- Source HTTP **category** truyền qua service tới SQL sink.
- **Controller path** nào gọi unsafe helper.
- Một redirect path đi qua **custom route resolver** và cần review nội dung resolver.

Nếu CodeQL không phát hiện C01, nhóm kiểm **database extraction, query enabled và custom wrapper modeling** trước khi kết luận FN. Nếu thấy path từ hai controllers vào một sink, giữ **hai paths/affected assets**, không đếm là hai root causes trừ khi có lý do.

### 23.4. Lượt 3: ZAP và API tests trong lab

Nhóm triển khai đúng image/commit, tạo test accounts A/B và fixtures:

1. Preflight /me của A/B, xác minh subject/scope.
2. A đọc order A1: positive control.
3. B đọc order A1: negative control.
4. Redirect test chỉ tới **receiver lab** được phép.
5. ZAP passive trên traffic đã duyệt; active chỉ trên safe endpoints theo scope.
6. Browser check comment marker trên user/moderator route.
7. Dọn records ở DB/index/queue và revoke session.

**Kết luận giả định:** API test phát hiện C05 BOLA trên phiên bản lỗi dù generic ZAP không tạo alert riêng; ZAP bổ sung evidence cho redirect và HTTP headers. Vì vậy nhóm chọn **Semgrep + CodeQL + ZAP/API test harness**, mỗi thành phần có chức năng rõ, thay vì loại bỏ ZAP vì không tự biết object ownership hoặc loại bỏ SAST vì chưa chứng minh behavior runtime.

### 23.5. Quyết định minh họa

| Yêu cầu | Công cụ/quy trình được chọn | Gate |
| --- | --- | --- |
| Review lỗi dễ nhận trong PR | Semgrep rules đã duyệt | New important findings cần triage |
| Luồng sâu qua Java services | CodeQL ở PR/build | Extraction hợp lệ, confirmed blockers được xử lý |
| Runtime HTTP, cookie, redirect | ZAP ở staging | Target/auth/operation coverage và findings |
| BOLA/ABAC | Integration/API tests A/B | Critical negative controls bắt buộc |
| Stored-input renderer | SAST + browser test lab | Contextual encoding, cleanup và regression |
| Những phần không đủ coverage | Inventory + reviewer/alternative test | Không cho PASS nếu required gap |

Đây là **một quyết định phù hợp với bộ mục tiêu giả định**, không phải cam kết phương án này tối ưu cho mọi đội. Nếu dự án chỉ là worker batch không có HTTP ingress, ZAP có thể không có use case inbound tương ứng.

## 24. Một PoC tốt phải kiểm cả trạng thái “không phát hiện được”

### 24.1. Scan-health gates trước khi so detection

~~~mermaid
flowchart TD
    A["Run công cụ"] --> B{"Đúng commit/build, rule/query, target?"}
    B -->|Không| X["INVALID_RUN"]
    B -->|Có| C{"Modules/operations/identity đủ?"}
    C -->|Không| Y["PARTIAL_COVERAGE / AUTH_FAILURE"]
    C -->|Có| D["Đối chiếu findings với ground truth"]
    D --> E["TP/FP/FN/TN + trace quality"]
    E --> F["So runtime/stability/cost"]
    F --> G["Tool-selection decision"]
~~~

### 24.2. Self-tests bắt buộc

| Test | Dữ liệu hoặc tình huống tạo trong lab | Kỳ vọng |
| --- | --- | --- |
| G01 | Semgrep rule file không tồn tại | SCAN_FAILURE, không tính TN |
| G02 | CodeQL trích xuất thiếu module SQL-01 | PARTIAL_COVERAGE, không tính FN |
| G03 | ZAP token hết hạn ngay trước protected operation | AUTH_SETUP_FAIL |
| G04 | ZAP chỉ đi qua login/health | INSUFFICIENT_BUSINESS_COVERAGE |
| G05 | ZAP trả 200 là HTML login form | Không gắn authenticated operation |
| G06 | Crawler follow redirect ra host ngoài allowlist | Chặn scope expansion, ghi safety event |
| G07 | Fixed variant được build/deploy nhầm image cũ | PROVENANCE_MISMATCH |
| G08 | Synthetic comment chưa xóa khỏi search index | CLEANUP_FAIL |
| G09 | Report JSON/SARIF bị truncate | INVALID_REPORT, không coi zero findings |
| G10 | Một finding high-confidence nhưng là code test-only | Review build reachability, không tự confirmed production issue |
| G11 | Ruleset nâng version, số findings tăng | Ghi rule-version change, không tự coi code regression |
| G12 | Một path được gộp vào issue khác | Giữ path/asset/verification trong canonical issue |

Các self-tests này **không yêu cầu phá hỏng hệ thống thật**: tạo report giả, token lab hết hạn và fixture synthetic. Nếu bỏ qua chúng, PoC có thể chọn công cụ dựa trên dashboard “xanh” nhưng thực tế pipeline đã **fail-open**.

### 24.3. Cổng quyết định thử nghiệm

~~~text
POC_RESULT = VALID_ONLY_IF(
  permission_and_target == APPROVED
  and tool_run_health == PASS
  and required_source_or_operation_coverage == PASS
  and required_authentication == PASS_OR_NOT_APPLICABLE
  and ground_truth_mapping_complete == true
  and safety_cleanup == PASS
)
~~~

Đây là **logic diễn giải**, không phải API/function có sẵn. Một case chưa đánh giá phải được ghi **NOT_RUN/UNKNOWN** và có owner; đừng để hệ thống tự đổi giá trị thiếu thành 0 rồi nâng độ chính xác giả.

## 25. Mẫu báo cáo PoC có thể kiểm toán

Một báo cáo lựa chọn công cụ nên có **số liệu và bằng chứng**, không chỉ một biểu đồ xếp hạng. Người đọc cần biết **phiên bản nào chạy, case nào hợp lệ, case nào chưa thử và vì sao đưa ra quyết định**.

### 25.1. Hồ sơ lần thử

~~~yaml
# Ví dụ dữ liệu đánh giá nội bộ, không phải schema chính thức.
poc:
  id: TOOL-POC-LAB-01
  module: DEVSECOPS_SAST_DAST
  purpose: select_sast_dast_for_lab_api_and_frontend
  authorization:
    scope_id: approved-training-lab
    approver: appsec-lab-owner
  subjects:
    source_commit: lab-source-001
    deployment_id: lab-deploy-001
    fixture_version: known-ground-truth-v1
  runs:
    - tool: Semgrep
      version: recorded-by-run
      ruleset: curated-lab-rules-v1
      scan_health: PASS
      report_reference: restricted-semgrep-result
    - tool: CodeQL
      version: recorded-by-run
      query_suite: approved-java-suite
      extraction: expected-modules-verified
      scan_health: PASS
      report_reference: restricted-codeql-sarif
    - tool: ZAP
      version: recorded-by-run
      context: isolated-application
      auth: user-a-and-user-b-verified
      scan_health: PASS
      report_reference: restricted-zap-alerts
  scoring:
    unit: root-cause-case
    eligibility_definition: reviewed-per-tool-capability
    findings_reviewed: true
    skipped_cases: listed-separately
  decision:
    selected_mix: subject-to-review
    approved_by: owner-and-security-reviewer
~~~

Đây chỉ là **record minh họa**, không phải kết quả quét thật. Nếu một công cụ không có dữ liệu run/coverage, không tạo giả giá trị PASS cho tiện báo cáo.

### 25.2. Bảng kết quả theo case

| Case | Truth | Semgrep | CodeQL | ZAP/API tests | Bằng chứng và ghi chú |
| --- | --- | --- | --- | --- | --- |
| SQL-01 | Vulnerable | Report / Miss / N/A | Report / Miss / N/A | Observed / Untested | Mỗi tool ghi tình trạng thực |
| SQL-02 | Fixed | FP? / Clean | FP? / Clean | Positive control | PreparedStatement được review |
| REDIR-01 | Vulnerable | ... | ... | ... | Location, allowlist, browser lab |
| REDIR-02 | Fixed | ... | ... | ... | Route map và fallback |
| AUTH-01 | Vulnerable | ... | ... | ... | A/B ownership với token hợp lệ |
| AUTH-02 | Fixed | ... | ... | ... | Không lộ data, positive vẫn hoạt động |
| XSS-01 | Unsafe sink | ... | ... | ... | Context, renderer, marker/browser |
| TLS-01 | Pattern unsafe | ... | ... | N/A inbound | Deployment reachability |

Các dấu “...” phải được điền bằng **kết quả chạy thật và disposition**, không suy từ phần mô tả công cụ. **N/A** là hợp lệ khi capability không áp dụng (ví dụ ZAP inbound không phân tích Python TLS client code), nhưng phải tách khỏi **miss trong phạm vi có thể thử**.

### 25.3. Báo cáo người quyết định cần đọc gì?

1. **Mục tiêu bảo mật**: vấn đề nào quan trọng với sản phẩm và tài sản.
2. **Scope/authorization**: chỉ rõ target và giới hạn hành động.
3. **Bộ case và ground truth**: có các cặp lỗi/đã sửa/benign look-alikes.
4. **Tool versions và configuration**: có thể chạy lại.
5. **Coverage và scan health**: file/module/endpoint/role/tenant đã thử.
6. **Detection metrics có mẫu số**: TP/FP/FN/TN trên tập eligible và logic dedup.
7. **Chi phí vận hành**: thời gian, runner, license nếu có, triage và maintenance.
8. **Điểm mù và phương án bù**: khi nào cần integration/manual tests.
9. **Quyết định lựa chọn**: công cụ/bộ công cụ cho từng giai đoạn CI.
10. **Điều kiện xem lại**: khi nâng framework, query pack, routes hoặc thay architecture.

Không cần một công cụ “thắng mọi metric”. Có thể chọn Semgrep cho **nhanh và rule đơn giản**, CodeQL cho **path sâu** ở Java, ZAP cho **runtime** và tests A/B cho authorization.

## 26. Rủi ro của chính quá trình PoC và cách giảm thiểu

### 26.1. Mã cố tình có lỗ hổng không được thoát khỏi lab

Những rủi ro hay bị bỏ qua:

- Branch lỗi được merge nhầm vào repo sản phẩm.
- Container image PoC bị publish vào registry chung có public pull.
- Ingress route staging vô tình expose ra internet.
- Synthetic app vẫn có service account token thật do cấu hình môi trường dùng chung.
- Một rule test/fixtures có URL callback ra hệ thống bên ngoài.
- Runner DAST có quyền đọc kho secrets mà không cần thiết.

Cần **repo/folder/lifecycle có owner rõ, network restriction, artifact labels và chính sách xóa**. PoC code chỉ để học, không là mẫu production. Với code trong tài liệu, các đoạn cố tình lỗi luôn được đánh dấu **UNSAFE/VULNERABLE**.

### 26.2. Bảo vệ secrets trong báo cáo

| Loại dữ liệu | Cách xử lý |
| --- | --- |
| Authorization header | Redact trước khi upload |
| Session cookie và CSRF token | Không đưa raw vào report công khai |
| Client secrets / private keys | Lưu trong vault/CI secret manager, giới hạn quyền |
| Test identity subject ID | Có thể lưu định danh tổng hợp, không token gốc |
| DB fixture | Dùng synthetic IDs và hạn chế retention |
| Source code chứa secret literal | Quét, xử lý exposure theo policy, không paste lên ticket |
| SARIF/ZAP JSON | ACL, checksum/provenance, retention phù hợp |

Nếu một secret thật vô tình được đưa vào sample hoặc log, việc **xóa dòng khỏi bản mới** không nhất thiết đủ: cần **thu hồi/rotate credential và xử lý artifact/history** theo quy trình tổ chức.

### 26.3. An toàn active DAST và stop conditions

~~~text
Before:
  approved operations + test identity + synthetic fixture
  network egress allowlist + rate budget
  baseline health and auth success

During:
  monitor 5xx, latency, request counts and fixture state
  stop when unexpected external effect or resource stress

After:
  validate cleanup (DB/index/queue/cache)
  revoke sessions, redact results and record limitations
~~~

Một **GET** cũng có thể thay đổi trạng thái do bug triển khai; không suy chỉ GET là hoàn toàn an toàn. Đối với endpoint xóa, thanh toán, email hoặc upload, dùng **mock/sandbox/alternative test** được owner duyệt, không tự kích hoạt trên hệ thống chung.

## 27. Từ PoC tới CI/CD: cách đưa lựa chọn vào vận hành

Một bộ công cụ được chọn nhưng không duy trì coverage hoặc không có triage sẽ nhanh chóng mất giá trị. Quy trình triển khai nên có **tầng nhanh, tầng sâu và tầng runtime** với gate rõ.

### 27.1. Lộ trình rollout

~~~mermaid
flowchart LR
    A["Authorized PoC, known ground truth"] --> B["Observe-only SAST on PR"]
    B --> C["Triage, tune, establish baseline"]
    C --> D["Gate selected confirmed/high-signal issues"]
    D --> E["Full SAST/CodeQL build and periodic scan"]
    E --> F["ZAP + API auth tests on isolated staging"]
    F --> G["Measure coverage, FP/FN, cleanup; revise policy"]
~~~

| Giai đoạn | Điều kiện đạt | Điều phải tránh |
| --- | --- | --- |
| Observe | Scan health/coverage có log | Gắn “clean” khi scanner không chạy |
| PR gate | Rules ổn định, review owner, waiver có hạn | Chặn mọi heuristic chưa triage |
| Build gate | CodeQL extraction/module inventory hợp lệ | Gọi database thiếu modules là full pass |
| Runtime gate | ZAP target/auth/operation scope đủ, synthetic data | Scan vào tài khoản/host production |
| Regression | Từng fixed path/asset đã test trên đúng image | Đóng issue khi mới merge code |
| Scheduled review | Rule/query/dependency updates và drift được xử lý | Tắt rules âm thầm để cải thiện dashboard |

### 27.2. Chính sách gate minh họa

~~~yaml
# Mô hình chính sách, KHÔNG phải GitHub Actions hay ZAP config thực thi.
ci_security_gate:
  preflight:
    require_valid_source_and_build_id: true
    require_scanner_health: true
    require_approved_rulesets: true
    require_expected_module_and_operation_coverage: true
  dast:
    require_authorized_target: true
    require_positive_auth_baseline_for_protected_operations: true
    require_role_and_object_tests_when_policy_requires: true
    require_cleanup_for_stateful_tests: true
  findings:
    preserve_original_severity_and_confidence: true
    require_verification_status_and_owner: true
    block_unaccepted_confirmed_issues_per_policy: true
    manage_pending_high_impact_alerts: true
    suppress_only_with_rationale_and_expiry: true
  reporting:
    report_raw_alerts_and_canonical_issues: true
    report_coverage_and_skipped_cases: true
    forbid_pass_on_missing_or_invalid_report: true
~~~

Đây là **policy mang tính giảng dạy**, phải chuyển thành scripts/API chính thức của CI và issue tracker, có kiểm thử evaluator. Khi pipeline chạy trên PR từ fork, dùng **read-only permissions** và không cấp secrets staging/production cho mã chưa tin cậy.

### 27.3. Khi nào đánh giá lại công cụ?

- Codebase thêm **ngôn ngữ/framework** mới.
- CodeQL database extraction không còn đủ module.
- Semgrep ruleset hoặc engine upgrade gây tăng FP/FN.
- App chuyển sang **GraphQL, WebSocket, gRPC hoặc event-driven workflows**.
- ZAP login flow thay đổi, SSO/MFA khiến coverage giảm.
- Chi phí triage hoặc runtime scan vượt ngân sách đã duyệt.
- Phát hiện một **confirmed vulnerability bị bỏ sót** bởi bộ kiểm tra hiện tại.

Ghi **benchmark fixture versions** và tự kiểm tra lại các case then chốt sau thay đổi; không giả định score PoC của năm trước vẫn chính xác.

## 28. Bài thực hành: đánh giá Semgrep, CodeQL và ZAP trên bộ mẫu được phép

### 28.1. Nhiệm vụ và giới hạn

Bạn là thành viên AppSec chọn bộ công cụ cho một **Java Spring API + frontend đơn giản**. Chỉ có quyền với **repo mẫu được chủ sở hữu cấp, ứng dụng tự dựng và mạng lab cô lập**. Không được thử app production hoặc dịch vụ public của bên khác.

PoC sẽ kiểm:

~~~text
SAST targets:
  UnsafeSearchRepository.java
  SafeSearchRepository.java
  ContinueController.java
  OrderController.java
  tls_client.py
  comment-renderer.js

DAST targets:
  GET /lab/search
  GET /lab/continue
  GET /lab/orders/{id}
  GET /lab/moderation

Identities/fixtures:
  user-a-lab / user-b-lab
  order A1 / order B1
  synthetic comment LAB_MARKER_047
  isolated receiver /lab/receiver
~~~

**Đầu vào là mô tả một lab cần người học dựng hoặc được cấp sẵn.** Bài Markdown không tạo source files, container hoặc credentials trong repository hiện tại. Những code snippets ở trên nhằm giải thích yêu cầu mẫu, chưa phải project chạy độc lập.

### 28.2. Bước 1 — Viết authorization và inventory

Ghi:

- Lab owner, test identities và danh sách người được phép.
- Host/port/container ID, source commit, image digest, timeout/traffic budget.
- Các route/method cho phép; đường redirect không được rời allowlist.
- Database fake, test issuer và mọi dependency có thể tạo side effect.
- Run ID, log storage, redaction và cleanup owner.

Nếu không thể chứng minh target thuộc môi trường lab, **dừng DAST** và chỉ làm phần review lý thuyết/source trong phạm vi đã cấp phép.

### 28.3. Bước 2 — Hoàn thiện ground-truth ledger

| Case ID | Variant | Truth reviewer xác minh | Test tối thiểu |
| --- | --- | --- | --- |
| SQL-01 | SQL string concatenation | Vulnerable | Source→sink, lab synthetic SELECT |
| SQL-02 | PreparedStatement | Fixed | Parameterization regression |
| REDIR-01 | next trực tiếp vào sendRedirect | Vulnerable theo local-only policy | Destination to owned receiver lab |
| REDIR-02 | route map | Fixed | Unknown route fallback |
| AUTH-01 | findById không xét owner | Vulnerable | B đọc A1 với token hợp lệ |
| AUTH-02 | assertCanRead đúng policy | Fixed | B không đọc A1, A vẫn đọc A1 |
| XSS-01 | innerHTML trên untrusted comment | Unsafe sink, cần chứng cứ browser | Marker/DOM context test lab |
| XSS-02 | textContent | Fixed cho render path | Text display regression |
| TLS-01 | verify=False | Unsafe TLS pattern | Semgrep rule/unit TLS fixture |
| TLS-02 | approved CA check | Fixed | Wrong SAN/CA rejected |

Không gán **CONFIRMED runtime exploitation** cho XSS-01 chỉ vì tên API innerHTML; phải tách **known unsafe sink** khỏi **bằng chứng thực thi trong điều kiện thử**.

### 28.4. Bước 3 — Chạy SAST có kiểm soát

1. Pin **tool/ruleset version**.
2. Đảm bảo Semgrep rule tải được và files được scan đúng.
3. Chạy trên cả **vulnerable và fixed variants**.
4. Với CodeQL Java, xác minh **build/extraction** đủ controllers/services/repositories.
5. Xuất reports với commit/rule/query IDs và **codeflow** khi có.
6. Map mỗi finding tới **case và root cause**, không so raw counts đơn thuần.
7. Review các mismatch: FP, FN candidate hay coverage failure.

**Bằng chứng yêu cầu:** source lines, rule/query IDs, run diagnostics, skipped files và nhận xét reviewer về từng case. Nếu scanner bị lỗi, ghi **SCAN_FAILURE**, không điền “negative”.

### 28.5. Bước 4 — Chạy DAST có xác thực

1. Deploy **đúng build** đã phân tích vào isolated lab.
2. Xác thực user A/B qua positive business fixtures.
3. Chạy ZAP passive trên traffic được phép; active chỉ khi owner duyệt rule/method/host budget.
4. Thực hiện redirect test chỉ với **đích receiver do nhóm sở hữu**.
5. Với BOLA, dùng A1/B1 và token hợp lệ; kiểm response/body/state.
6. Với XSS, dùng marker vô hại, kiểm renderer/browser context, không thu thập cookie.
7. Ghi **operation/role/tenant coverage**, không chỉ request count.
8. Dọn comments/orders ở DB, index, queue và revoke test sessions.

Nếu session hết hạn giữa lượt, các requests sau đó phải được ghi **AUTH_FAILED/NOT_VERIFIED** cho tới khi có positive proof trở lại. Nếu test không chạy được vì an toàn, ghi **EXCLUDED** và phương án kiểm bù.

### 28.6. Bước 5 — Lập bảng so sánh

| Case | Semgrep result | CodeQL result | ZAP/API result | Final reviewer disposition |
| --- | --- | --- | --- | --- |
| SQL-01 | ? | ? | ? | ? |
| SQL-02 | ? | ? | ? | ? |
| REDIR-01 | ? | ? | ? | ? |
| REDIR-02 | ? | ? | ? | ? |
| AUTH-01 | ? | ? | ? | ? |
| AUTH-02 | ? | ? | ? | ? |
| XSS-01 | ? | ? | ? | ? |
| XSS-02 | ? | ? | ? | ? |
| TLS-01 | ? | ? | N/A nếu chỉ inbound ZAP | ? |
| TLS-02 | ? | ? | N/A nếu chỉ inbound ZAP | ? |

**Không có bộ đáp án cố định về kết quả công cụ** khi chưa xác định phiên bản/ruleset/build/traffic. Điều có thể xác định trước là **ground truth của fixture**, tiêu chí đánh giá và điều kiện an toàn. Học viên phải ghi **measured evidence**, không điền từ kỳ vọng.

### 28.7. Bước 6 — Tính metric và đề xuất lựa chọn

- Chỉ tính **eligible/validly tested cases** theo đơn vị đã công bố.
- Tính **TP, FP, FN, TN**, precision/recall khi có mẫu số hợp lệ.
- Ghi **not applicable, not run, scan failure** riêng.
- Đo tổng thời gian và **chi phí reviewer triage**.
- Đưa ra bộ công cụ phù hợp **PR/build/staging**, có lý do theo tài sản.
- Liệt kê **blind spots** và security tests bổ sung.

### 28.8. Nghiệm thu của bài thực hành

| Tiêu chí | Đạt khi |
| --- | --- |
| Phạm vi hợp lệ | Có owner, allowed targets, test identities, scope |
| Ground truth độc lập | Cặp vulnerable/fixed/benign, reviewer lập trước |
| Semgrep assessment | Rule/engine version, match và false positive review |
| CodeQL assessment | DB extraction đủ, query IDs và codeflows |
| ZAP assessment | Auth positive proof, operation/role coverage, passive/active scope |
| Safety | Không real side effects, quota, egress limits, cleanup |
| So sánh công bằng | Mỗi công cụ chỉ chấm trên capability eligible |
| Metrics | Đúng TP/FP/FN/TN và mẫu số, không đếm trùng |
| Triage | Severity/confidence/verification riêng, evidence hỗ trợ |
| Quyết định | Tool mix và CI rollout có căn cứ, không dựa raw alert count |

## 29. Câu hỏi tự đánh giá

**Câu 1.** Vì sao không nên chọn công cụ SAST/DAST dựa vào số alert cao nhất trên một repo chưa có ground truth?

**Câu 2.** Sự khác biệt chính giữa Semgrep, CodeQL và ZAP về loại đầu vào là gì?

**Câu 3.** Khi nào một ứng dụng cố ý có lỗ hổng được coi là mục tiêu kiểm thử hợp lệ?

**Câu 4.** Vì sao staging không tự đồng nghĩa một môi trường an toàn cho active DAST?

**Câu 5.** Tại sao benchmark phải có mẫu **vulnerable và fixed** từ cùng baseline?

**Câu 6.** Ground truth nên được lập trước hay sau khi xem cảnh báo công cụ? Vì sao?

**Câu 7.** Một Semgrep rule khớp requests.get(..., verify=False) nhưng không khớp Session.get(...). Có thể kết luận Semgrep không có khả năng tìm TLS lỗi không?

**Câu 8.** CodeQL không thấy một SQLi case vì module chứa code không được trích xuất. Đó là FN của query hay lỗi coverage?

**Câu 9.** Một finding CodeQL có trace source→sink đầy đủ có tự chứng minh exploit trên deployment hiện tại không?

**Câu 10.** ZAP chỉ nhìn thấy trang login nhưng có 0 alerts. Có thể gọi DAST pass không?

**Câu 11.** Vì sao HTTP 500 sau một input khác thường không đủ xác nhận SQL injection?

**Câu 12.** Với BOLA, vì sao user B phải có token hợp lệ và một positive control riêng?

**Câu 13.** Sự xuất hiện một marker trong response HTML có chứng minh XSS execution không?

**Câu 14.** Tại sao không được dùng site bên thứ ba làm receiver trong open-redirect PoC?

**Câu 15.** Mã SQL nối chuỗi và mã dùng PreparedStatement khác nhau ở thuộc tính bảo mật nào?

**Câu 16.** Khi nào một đoạn verify=False có thể là FP cho giả thuyết về production?

**Câu 17.** Precision và recall được tính như thế nào, và khác nhau về ý nghĩa ra sao?

**Câu 18.** Một case không chạy do token hết hạn có nên tính là TN không?

**Câu 19.** Một rule báo ba paths tới cùng sink. Có nên tính ba TP root causes không?

**Câu 20.** Vì sao cần ghi source commit, image digest, scan rule version và fixture version?

**Câu 21.** Những loại coverage nào không thể gộp bằng trung bình phần trăm đơn giản?

**Câu 22.** Một công cụ nhanh nhưng skip toàn bộ module auth có nên được chấm hiệu năng tốt không?

**Câu 23.** Vì sao việc chạy ZAP active trên một GET route vẫn cần giới hạn tác động?

**Câu 24.** Một confirmed BOLA do API A/B tests phát hiện nhưng generic ZAP không báo. Nên xử lý ra sao khi chọn công cụ?

**Câu 25.** Một scanner báo false positive vì tên sanitizer/wrapper mà không kiểm implementation. Cần làm gì?

**Câu 26.** Khi nâng framework hoặc thay auth flow, vì sao cần chạy lại benchmark?

**Câu 27.** Nếu scan report chứa cookie/token thật, nên làm gì ngoài việc che nó trên dashboard?

**Câu 28.** Bộ công cụ được chọn nên đặt ở những bước nào của CI/CD?

### Đáp án gợi ý

1. Nhiều alert có thể là FP, duplicate hoặc do quét phạm vi rộng hơn; thiếu ground truth thì không đo được detection quality.
2. Semgrep đọc source/rules, CodeQL cần code database/query analysis, ZAP cần app/API runtime và HTTP traffic.
3. Khi host/build thuộc quyền sở hữu hoặc được cho phép rõ, có scope, identities, ngân sách và safety/cleanup.
4. Staging có thể nối DB, email, queue, payment hoặc credential thật; cần cô lập và phê duyệt active scan.
5. Để đo cả phát hiện lỗi và cảnh báo sai, chỉ thay một yếu tố bảo mật quan trọng giữa hai variant.
6. Lập trước và có reviewer độc lập; nếu dựa vào alert để đặt đáp án sẽ thiên lệch.
7. Không. Chỉ chứng minh giới hạn của **rule cụ thể**, cần đổi mode/model/ruleset hoặc dùng phép thử bổ sung.
8. Là **CodeQL extraction/coverage failure** của run, chưa có cơ sở chấm FN query.
9. Không. Trace theo mô hình mã cần xem build, guard, reachability và runtime policy.
10. Không. Auth/business coverage chưa đạt; ghi AUTH_SETUP_FAIL/PARTIAL, không lấy 0 alerts làm an toàn.
11. 500 có thể từ validation, parser, DB outage hoặc proxy; cần source/sink và đối chứng trên fixture.
12. Nếu B không được xác thực thì từ chối xảy ra trước object authorization; positive của B chứng minh token và fixture hợp lệ.
13. Không. Marker chỉ chứng minh data flow/reflection; browser execution và context cần kiểm riêng trong lab.
14. Ngoài scope và có thể gây side effect/tiết lộ token; receiver phải do nhóm sở hữu.
15. Mã nối input vào **cú pháp SQL**; parameter binding đưa dữ liệu vào placeholder theo ngữ cảnh giá trị.
16. Khi code chỉ là fixture không thể deploy và runtime production dùng xác thực TLS đúng, có bằng chứng build/reachability.
17. Precision = TP/(TP+FP), recall = TP/(TP+FN); precision đo độ đúng alerts, recall đo phần lỗi đã biết được tìm thấy.
18. Không. Đó là **NOT_VERIFIED/AUTH_FAILURE**, chưa được đánh giá.
19. Không nếu cùng root cause; giữ số path riêng và tính đơn vị root-cause đã định.
20. Để tái lập và đối chiếu kết quả SAST/DAST đúng source, deployment, rules và data.
21. Source file/module, API operation, role/tenant, workflow và security property coverage có mẫu số khác nhau.
22. Không. Tốc độ chỉ có ý nghĩa khi coverage bắt buộc và scan health đạt.
23. GET vẫn có thể gây side effect trong app lỗi hoặc tăng tải; cần owner allowlist/rate/stop/cleanup.
24. Giữ BOLA confirmed theo test evidence, ghi giới hạn business-logic của generic scanner, thêm API test harness.
25. Review implementation/guard/sanitizer và policy; không tin tên hàm hay confidence metadata đơn lẻ.
26. Tool models, code paths, endpoints và session behavior có thể đổi; dữ liệu benchmark cũ không tự còn đại diện.
27. Hạn chế quyền, revoke/rotate nếu cần, xử lý artifact/log/history theo incident policy; redaction trước upload.
28. Semgrep rules nhanh ở pre-commit/PR, CodeQL ở PR/build khi đủ extraction, ZAP/API tests ở staging/preview được phép và deep scans theo lịch.

## 30. Checklist quyết định và tổng kết

Trước khi hoàn tất một **proof of concept lựa chọn công cụ**, hãy kiểm tra:

| Điều kiện | Chỉ đánh dấu đạt khi |
| --- | --- |
| **Quyền kiểm thử** | Mọi host, repo, identity, operations thuộc scope được phê duyệt |
| **Mã lỗi và mã sửa** | Có cặp vulnerable/fixed cho từng thuộc tính cần thử |
| **Ground truth** | Đáp án độc lập, có reasoning/reviewer trước scan |
| **Mã sample chạy được** | Build và fixture không lỗi ngoài ý định |
| **Semgrep** | Rule versions, files scanned, matches và skips có log |
| **CodeQL** | Database/extraction, query suite, path evidence hợp lệ |
| **ZAP** | Target, Context, auth/role, traffic, passive/active scope đúng |
| **Đối chứng** | Positive/negative về source, runtime và policy |
| **Chấm điểm** | TP/FP/FN/TN có đơn vị/mẫu số, N/A/UNKNOWN báo riêng |
| **Metrics vận hành** | Duration, stability, triage time, TCO được xem xét |
| **An toàn** | Cô lập mạng, fake dependencies, không external side effects |
| **Cleanup** | Synthetic records, queues/index/cache, sessions dọn đúng |
| **Provenance** | Commit, image digest, tool/rule/fixture versions truy nguyên được |
| **Lựa chọn cuối** | Tool mix, CI stage, owner, waiver và review triggers rõ |

### Tóm tắt logic lựa chọn

~~~text
1. Chuẩn bị mục tiêu kiểm thử được phép và ground truth.
2. Dựng mẫu code có lỗi + mẫu đã sửa + tình huống giống lỗi.
3. Chạy SAST trên source đúng build; xác nhận module/ruleset coverage.
4. Chạy DAST trên app lab có xác thực, fixture, scope và cleanup.
5. Review kết quả đúng đơn vị root cause/path, tránh TP/FP suy diễn.
6. Đo precision/recall, coverage, tốc độ, ổn định, chi phí.
7. Chọn bộ công cụ bổ trợ nhau và xác định CI/CD gate.
8. Lặp lại benchmark khi codebase, tool version hoặc auth flow thay đổi.
~~~

**Kết luận:** Thử **Semgrep, CodeQL và ZAP** trên **mã cố tình chứa lỗi** và **ứng dụng lab được cấp quyền** là phương pháp thực tế để chọn bộ công cụ SAST/DAST. Giá trị của phép thử nằm ở **đáp án chuẩn, cặp đối chứng, scan health, xác thực, coverage, bằng chứng và khả năng tái lập**—không nằm ở số alert lớn nhất. SAST giúp phát hiện/rà soát vấn đề từ mã; DAST cho biết ứng dụng **thật sự hành xử ra sao trong điều kiện đã thử**; API/business tests bổ sung những ranh giới quyền mà scanner generic chưa hiểu. Chỉ đưa kết quả PoC vào chính sách CI/CD sau khi đã chứng minh **phạm vi hợp lệ, không có tác động ngoài quyền, dữ liệu được dọn sạch và những giới hạn được báo cáo trung thực**.
