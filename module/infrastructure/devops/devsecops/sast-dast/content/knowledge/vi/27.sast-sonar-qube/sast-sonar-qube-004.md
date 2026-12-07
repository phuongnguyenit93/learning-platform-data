# Phân biệt vulnerability, security hotspot và vấn đề chất lượng mã

## Mục tiêu bài học

Khi một dự án được phân tích bằng **SonarQube**, dashboard có thể xuất hiện các mục gắn với **security**, **reliability**, **maintainability** hoặc một danh sách **Security Hotspots** đang chờ đánh giá. Một nhầm lẫn rất phổ biến là cho rằng **mọi cảnh báo liên quan bảo mật đều là lỗ hổng đã được chứng minh**, hoặc ngược lại, một Security Hotspot chỉ là cảnh báo trang trí nên có thể bỏ qua. Cả hai đều dẫn đến quyết định triage và cổng chất lượng (Quality Gate) thiếu chính xác.

Bài này thuộc chương **SAST với SonarQube** của module **DEVSECOPS_SAST_DAST**. Mục tiêu chung của module là phân biệt **SAST** phân tích mã nguồn với **DAST** kiểm thử ứng dụng đang chạy, lựa chọn kỹ thuật phù hợp, đọc và xác minh kết quả, xử lý cảnh báo sai và đưa kiểm tra bảo mật vào CI/CD cùng các công cụ như **Semgrep, CodeQL, OWASP ZAP**.

Trong bài, ta học cách đọc **tín hiệu của SonarQube** một cách có căn cứ, phân loại đúng **vulnerability**, **security hotspot** và **vấn đề chất lượng mã**, rồi liên kết kết quả với review, sửa lỗi, kiểm thử và Quality Gate. Các tên trường, mức độ nghiêm trọng, UI, quyền và metric có thể khác nhau tùy **SonarQube Server/Cloud, phiên bản và edition**; khi áp dụng thực tế phải đối chiếu với sản phẩm đang triển khai. Ví dụ issue trong bài chỉ là **tình huống minh họa**, không khẳng định một rule ID cụ thể luôn tạo cùng loại issue ở mọi phiên bản.

Sau bài học, bạn có thể:

- Phân biệt **vulnerability** với **security hotspot** mà không coi hotspot mặc nhiên là lỗ hổng.
- Giải thích sự khác nhau giữa **bug/reliability**, **code smell/maintainability** và vấn đề bảo mật.
- Thực hiện **Security Hotspot review** theo ngữ cảnh: source, sink, trust boundary, quyền, cấu hình và cách sử dụng.
- Tách **severity, confidence, khả năng khai thác, mức ảnh hưởng nghiệp vụ, debt và ưu tiên sửa** thành các đánh giá riêng.
- Phân loại **true positive, false positive, risk accepted, needs information** cùng bằng chứng và thẩm quyền.
- Đọc **Quality Gate**, policy trên **new code** và độ phủ thực tế mà không nhầm trạng thái scanner với chất lượng ứng dụng.
- So sánh một finding SonarQube với **Semgrep, CodeQL, ZAP** mà không đánh đồng SAST với DAST.
- Lập báo cáo, sửa/retest và tích hợp quét SonarQube vào CI/CD theo quyền tối thiểu.

## 1. Ba nhóm tín hiệu và ba cách hành động

Điểm xuất phát là **loại câu hỏi mà tool đang đặt ra**, không phải màu đỏ/vàng trên dashboard.

| Nhóm | SonarQube đang gợi ý điều gì? | Cần làm gì? | Không được suy diễn |
| --- | --- | --- | --- |
| **Vulnerability** | Quy tắc phát hiện **điều kiện có thể gây vấn đề bảo mật**, theo mô hình của analyzer | Kiểm tra đường dữ liệu/ngữ cảnh, xác minh, sửa hoặc triage có lý do | “Đã có khai thác thành công trong production” |
| **Security Hotspot** | Mã sử dụng **cấu trúc hoặc cấu hình nhạy cảm về bảo mật** cần người có hiểu biết đánh giá | **Review security-sensitive code**, quyết định có đủ an toàn không; sửa nếu rủi ro | “Mặc nhiên là lỗ hổng” hoặc “mặc nhiên vô hại” |
| **Vấn đề chất lượng mã** | Mã có thể gây **bug, giảm reliability, khó maintain, tăng nợ kỹ thuật** | Sửa theo chất lượng, tác động và gate của dự án | “Không liên quan gì tới bảo mật” hoặc “mọi code smell là vulnerability” |

Ở một số phiên bản, SonarQube hiển thị **software qualities** như **Security, Reliability, Maintainability**, còn các loại issue/classification, severity và metric có cách biểu diễn riêng. **Security Hotspots thường có quy trình review riêng với issues thông thường**. Không nên dựa vào một nhãn UI cố định rồi áp dụng máy móc cho tất cả phiên bản.

### Hình dung luồng triage

~~~mermaid
flowchart TD
    A["SonarQube analysis result"] --> B{"Tín hiệu loại nào?"}
    B -->|Vulnerability| C["Xác minh đường yếu điểm và tác động"]
    B -->|Security Hotspot| D["Review ngữ cảnh bảo mật và control"]
    B -->|Bug / Code Smell| E["Đánh giá reliability, maintainability và ảnh hưởng"]
    C --> F{"Có vấn đề thật?"}
    D --> F
    E --> G["Ưu tiên theo quality policy / business impact"]
    F -->|Có| H["Fix / risk acceptance có quyền + retest"]
    F -->|Không| I["Verdict có evidence, không chỉ ấn nút đóng"]
    F -->|Chưa rõ| J["Needs information + owner + review"]
    H --> K["Quality Gate / issue tracking / CI evidence"]
    I --> K
    J --> K
    G --> K
~~~

**Vulnerability** và **Security Hotspot** khác nhau trước hết ở **ý nghĩa của tín hiệu và luồng xác minh**. Một hotspot được review có thể được kết luận an toàn trong ngữ cảnh cụ thể; một hotspot khác có thể dẫn đến sửa một điểm yếu thực sự. Một vulnerability có thể hóa ra là false positive do model chưa hiểu wrapper/sanitizer, nhưng cần chứng minh chứ không được đổi nhãn cho đẹp dashboard.

## 2. Vì sao một scanner phân tích tĩnh không thể tự biết toàn bộ rủi ro?

**SonarQube** phân tích mã nguồn và các dữ liệu hỗ trợ theo ngôn ngữ, analyzer, ruleset, edition và cấu hình. Những thông tin thường thiếu hoặc chỉ được mô hình hóa một phần:

- Người dùng/role/tenant nào thực sự gọi được endpoint.
- Input đi qua **gateway, WAF, service mesh, reverse proxy** ra sao.
- Runtime configuration, secrets storage, outbound network policy, feature flag nào đang áp dụng.
- Một API nằm trong production path hay chỉ trong bộ thử/ứng dụng nội bộ.
- Data sanitization có **đúng ngữ cảnh sink** hay không.
- Một request thử có thực sự tạo side effect, ghi dữ liệu hay vượt phân quyền.

Ví dụ một lời gọi dùng thuật toán mật mã hoặc API file có thể:

1. Dùng để bảo vệ **token/credential** — đòi kiểm soát nghiêm ngặt.
2. Dùng để tạo **checksum không phục vụ bảo mật** — mối đe dọa khác hẳn.
3. Được bọc trong một tầng đã kiểm tra và cấp quyền — cần xem implementation.

Một rule phát hiện cấu trúc đó rất hữu ích, nhưng **chỉ triage theo tên API** có thể sai. Cũng vì vậy, Security Hotspot là **lời mời review** chứ không mặc nhiên là điểm yếu đã được xác minh.

### SAST khác DAST

| Câu hỏi | SonarQube / Semgrep / CodeQL (SAST) | ZAP / API integration tests (DAST và kiểm thử runtime) |
| --- | --- | --- |
| Có lời gọi API/cấu hình nhạy cảm trong source? | Có thể kiểm tra | Thường không xác định chính xác lời gọi source |
| Dữ liệu có thể đi từ source tới sink theo mô hình? | Có thể, tùy rule/engine | Quan sát request/response, không tự dựng mọi đường code |
| Header/cookie trên đúng gateway/deploy ra sao? | Chỉ có thể gợi ý từ code/config | Quan sát được qua HTTP khi truy cập đúng route |
| USER có thể đọc object của ADMIN/tenant khác? | Có thể gợi ý guard thiếu | Cần role/object fixtures và side-effect assertions |
| Có thể chứng minh không hề có lỗ hổng? | Không | Không |

**“Không có findings” không đồng nghĩa “không có lỗ hổng”**. Độ phủ của parser, rule, source files và các luồng runtime luôn có giới hạn.

## 3. Vulnerability: tín hiệu nghi ngờ một điều kiện nguy hiểm

Trong ngữ cảnh SonarQube, **vulnerability** là issue mà analyzer cho rằng mã có một dạng điểm yếu bảo mật đáng xử lý, ví dụ injection, xử lý dữ liệu nhạy cảm sai hoặc cấu hình yếu, tùy tập rule. Từ **vulnerability** là phân loại của công cụ, **không phải biên bản khai thác thực tế**.

### 3.1. Ví dụ Java/Spring: ghép dữ liệu HTTP vào câu SQL

Mã **không an toàn**:

~~~java
@RestController
class CustomerController {
    private final JdbcTemplate jdbc;

    CustomerController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @GetMapping("/api/customers/search")
    List<Map<String, Object>> search(@RequestParam String name) {
        // Sai: đầu vào bên ngoài trở thành một phần cú pháp SQL.
        String sql = "SELECT id, name FROM customers WHERE name = '" + name + "'";
        return jdbc.queryForList(sql);
    }
}
~~~

Đường điều tra:

~~~text
HTTP query parameter: name   (untrusted source)
       |
       v
Java string concatenation   (SQL text construction)
       |
       v
JdbcTemplate.queryForList   (query execution sink)
~~~

Nếu analyzer hỗ trợ rule tương ứng và trích xuất đủ mã, đây là **ví dụ điển hình về điều kiện injection**. Nhưng kết luận triage vẫn cần xem chính xác API overload, tính reachable, input validation, source data và phiên bản deploy.

### 3.2. Mẫu sửa bằng parameter binding

~~~java
@GetMapping("/api/customers/search")
List<Map<String, Object>> search(@RequestParam String name) {
    // SQL template cố định; name được chuyển dưới dạng bind value.
    String sql = "SELECT id, name FROM customers WHERE name = ?";
    return jdbc.queryForList(sql, name);
}
~~~

Điều làm cách sửa tốt hơn không phải chỉ là có ký tự **?**, mà là phương thức **thực sự bind tham số như dữ liệu**, không tự nối vào SQL text. Cần viết unit/integration tests kiểm tra hành vi truy vấn đúng, lỗi có điều kiện và khả năng tìm kiếm hợp lệ sau sửa.

**Hạn chế:** SonarQube có thể phát hiện/không phát hiện ví dụ này tùy rule set, ngôn ngữ, phiên bản analyzer, mô hình thư viện và phạm vi được phân tích. Đừng ghi một **rule ID cụ thể** hoặc cam kết finding sẽ xuất hiện nếu chưa chạy tool thật.

### 3.3. Tại sao không tự gắn “Critical”?

Severity do scanner gán hỗ trợ ưu tiên, nhưng tác động thật còn phụ thuộc:

- Sink có được gọi trong môi trường production không?
- Endpoint có xác thực, phân quyền, giới hạn dữ liệu và rate limiting không?
- Input có thể gây truy vấn ngoài ý định hay chỉ sinh lỗi?
- Tài khoản database có quyền đọc/ghi dữ liệu nào?
- Có hệ thống khác kiểm soát, ví dụ database view, RLS, gateway? Có bằng chứng không?
- Tính nhạy cảm của dữ liệu và mức phơi lộ dịch vụ là gì?

Mã ghép SQL từ input vẫn cần được khắc phục theo nguyên nhân gốc; phân quyền hay WAF **không thay parameterization**. Nhưng việc chấm mức độ ưu tiên và xác minh tác động cần evidence, không dựa vào một số duy nhất.

## 4. Security Hotspot: phải review, không phải tự động xác nhận lỗ hổng

Một **Security Hotspot** đánh dấu đoạn mã **security-sensitive** cần người review quyết định liệu cách sử dụng có an toàn trong bối cảnh hay không. Điểm nhấn là **xem xét có chủ đích**:

1. Đoạn mã/cấu hình nào nhạy cảm?
2. Nó bảo vệ **tài sản gì**, theo **threat model** nào?
3. Input và cấu hình đến từ đâu? Ai có quyền thay đổi?
4. Có biện pháp bảo vệ nào **đúng và đầy đủ** không?
5. Phải sửa, xác minh thêm, hay có thể kết luận an toàn theo bằng chứng?

### 4.1. Ví dụ: sử dụng hàm băm cũ trong hai ngữ cảnh

Giả định một analyzer đánh dấu lời gọi **MessageDigest.getInstance("MD5")** là tình huống nhạy cảm cần review, nhưng **loại issue/rule ID thực tế phụ thuộc phiên bản**.

**Ngữ cảnh A: tạo dấu vân tay để đối chiếu file thử, không phục vụ chống giả mạo**

~~~java
byte[] md5ForLegacyDuplicateCheck(byte[] testArtifact) throws Exception {
    MessageDigest digest = MessageDigest.getInstance("MD5");
    return digest.digest(testArtifact);
}
~~~

Ngữ cảnh này vẫn phải xét tiêu chí nghiệp vụ, va chạm hash và cách tiêu thụ kết quả, nhưng **không tự mặc định** rằng checksum không dùng cho bảo mật có cùng tác động như lưu mật khẩu. Nếu yêu cầu thật sự **chống sửa đổi/đối thủ chủ động tạo va chạm**, MD5 **không phù hợp**.

**Ngữ cảnh B: dùng MD5 không salt để lưu mật khẩu**

~~~java
byte[] hashPasswordUnsafe(String password) throws Exception {
    MessageDigest digest = MessageDigest.getInstance("MD5");
    return digest.digest(password.getBytes(StandardCharsets.UTF_8));
}
~~~

Đây là thiết kế **không an toàn cho lưu mật khẩu**. Không thể kết luận “safe” chỉ vì có một hàm hash: cần password-hashing chuyên dụng như **Argon2id, scrypt, bcrypt hoặc PBKDF2** theo chính sách và thư viện hỗ trợ, với thông số phù hợp, salt và cơ chế quản lý bảo mật liên quan.

Mục đích ví dụ là **phân biệt bối cảnh dùng API**. Nó **không khẳng định** SonarQube sẽ phân loại hai lời gọi MD5 chính xác như hai nhãn hotspot/vulnerability trong mọi phiên bản.

### 4.2. Ví dụ: random cho giao diện hay cho token?

~~~java
// Dùng cho hiệu ứng hiển thị thuần túy:
int bannerIndex = new java.util.Random().nextInt(5);

// KHÔNG dùng dạng này để tạo token reset mật khẩu/session:
String resetTokenUnsafe = Long.toHexString(new java.util.Random().nextLong());
~~~

Nếu người dùng có thể dự đoán token, thiết kế xác thực/khôi phục tài khoản có nguy cơ bị tấn công. Với token bảo mật, cần **CSPRNG**, entropy và vòng đời token phù hợp, ví dụ SecureRandom trong Java cùng cách encode/lưu/expiry/revoke an toàn. Với chỉ số hiệu ứng UI không ảnh hưởng quyền, random thông thường không có cùng mối đe dọa.

Vì thế, khi gặp một cảnh báo **security-sensitive randomness**, reviewer phải tìm **mục đích sử dụng kết quả**, không chỉ tên Random.

### 4.3. Khi nào hotspot cần chuyển thành công việc sửa?

Khi review xác nhận thiếu kiểm soát bảo mật:

- Hành vi nhạy cảm có thể bị user/attacker điều khiển.
- Secrets/credentials được lộ hoặc hard-code không được bảo vệ.
- TLS/certificate validation bị vô hiệu hóa không có ngoại lệ an toàn.
- Token/session bị tạo hoặc kiểm tra bằng cơ chế yếu.
- CORS/gateway cho phép những luồng cross-origin nguy hiểm không phù hợp business policy.
- Một API mở quyền/file/network vượt scope theo cách dữ liệu bên ngoài kiểm soát.

Đừng chỉ đổi trạng thái review thành “đã xem xét”; nếu code nguy hiểm, **tạo issue sửa, người chịu trách nhiệm và bằng chứng retest**.

## 5. Một Security Hotspot được kết luận an toàn như thế nào?

Giả định hotspot liên quan việc sử dụng thuật toán hash. Reviewer cần kiểm tra:

| Câu hỏi | Bằng chứng cần tìm |
| --- | --- |
| Hash được dùng để làm gì? | Caller, biến đầu vào, nơi dùng output |
| Kết quả dùng làm bằng chứng bảo mật không? | Auth/session, signature, integrity, password handling |
| Input có do attacker lựa chọn được không? | Trust boundary và quyền truy cập |
| Có yêu cầu chống collision/preimage không? | Threat model và security policy |
| Có lựa chọn an toàn/hỗ trợ chính sách hơn không? | Library, config, migration plan |
| Review kết luận được lưu ở đâu? | Comment/review status và đường dẫn evidence |

Một kết luận kiểu:

> “Chỉ để đối chiếu nội bộ file test không đối kháng; không dùng để xác thực, ký số hoặc quản lý token. Có code references và tài liệu use case.”

có giá trị hơn nhiều so với:

> “Không nguy hiểm, bỏ qua.”

Ngược lại, nếu kết quả được dùng để xác thực mật khẩu, phải sửa. **Không dùng một bằng chứng ngữ cảnh an toàn cho mọi caller**: một helper có thể được tái sử dụng trong đường bảo mật ở commit sau.

### Không nhầm review hotspot với suppression vô thời hạn

Quy trình review có thể có lựa chọn như **an toàn theo ngữ cảnh, cần sửa, chấp nhận sau đánh giá** tùy sản phẩm và phiên bản. Nhưng dù UI có nhãn gì, tổ chức nên lưu **reviewer, lý do, chứng cứ, phạm vi và điều kiện phải xem lại**.

Nếu một hotspot được đánh giá “safe” cho **checksum không nhạy cảm** rồi helper được dùng thêm để **kiểm tra integrity của bản cập nhật**, review trước đó không còn đủ: phải đánh giá theo trust boundary mới.

## 6. Security Hotspot khác Vulnerability ở điểm nào quan trọng nhất?

| Câu hỏi | Vulnerability | Security Hotspot |
| --- | --- | --- |
| Tool đang khẳng định gì? | Có **dấu hiệu điểm yếu** theo rule | Có **mã nhạy cảm cần đánh giá** |
| Cần review không? | Có, xác minh đúng/sai và tác động | **Có**, review là phần cốt lõi |
| Có phải chắc chắn exploitable? | Không | Không |
| Nếu code thực sự không an toàn? | Fix, kiểm thử và theo policy | Fix, ghi bằng chứng và theo policy |
| Nếu không có nguy cơ theo đúng context? | Có thể false positive/not applicable theo quy trình | Có thể kết luận safe sau review có evidence |
| Nếu thiếu thông tin? | Needs information/triage pending | Chưa hoàn tất security review |
| Gate nên xét gì? | New vulnerability issues, policy severity/status | Số/tỷ lệ hotspots cần review và status review theo phiên bản |

Điểm dễ sai nhất: **“Security Hotspot không phải lỗ hổng” không có nghĩa là bỏ qua nó.** Hotspot là **tín hiệu yêu cầu triage**, và việc review có thể phát hiện rủi ro nghiêm trọng.

## 7. Vấn đề chất lượng mã: bug, code smell và kỹ thuật nợ

SonarQube không chỉ phục vụ security scanning. Công cụ còn giúp phát hiện vấn đề liên quan **reliability** và **maintainability**.

### 7.1. Bug / Reliability

Ví dụ Java dễ phát sinh NullPointerException:

~~~java
String normalizeEmail(String email) {
    return email.trim().toLowerCase(Locale.ROOT);
}
~~~

Nếu email có thể null, lời gọi **trim()** có thể gây lỗi runtime. Đó trước hết là **vấn đề reliability**; đôi khi một bug ảnh hưởng security (ví dụ làm gián đoạn xác thực hoặc dịch vụ), nhưng **không tự động là lỗ hổng bảo mật**.

Mẫu xử lý có chính sách đầu vào rõ:

~~~java
String normalizeEmail(String email) {
    if (email == null || email.isBlank()) {
        throw new IllegalArgumentException("Email is required");
    }
    return email.trim().toLowerCase(Locale.ROOT);
}
~~~

Ví dụ này chỉ nhằm minh họa **đầu vào phải được xử lý rõ ràng**. Việc chuẩn hóa email thực tế còn có quy tắc miền, Unicode, độ dài và định dạng tùy nghiệp vụ; **không coi lowerCase là validation đầy đủ**.

### 7.2. Code Smell / Maintainability

Ví dụ logic phân quyền lặp:

~~~java
if (role.equals("ADMIN") || role.equals("SUPPORT")) {
    // Cho phép xuất báo cáo ở API A.
}

if (role.equals("ADMIN") || role.equals("SUPPORT")) {
    // Lặp kiểm tra ở API B.
}
~~~

Sự lặp lại làm **khó duy trì chính sách** và dễ tạo bất nhất khi thêm role/scope. Đây có thể được xem là **một vấn đề chất lượng/maintainability** tùy rule, nhưng **chưa đủ căn cứ** để kết luận có privilege escalation: cần biết các operation, đối tượng, điều kiện quyền và side effects.

Thiết kế tốt hơn có thể đưa logic vào service phân quyền với **permission/resource scope** được kiểm thử:

~~~java
authorizationService.requirePermission(
    currentPrincipal,
    "report:export",
    reportScope
);
~~~

Đây là **pseudocode Java ở tầng kiến trúc**: method giả định không có sẵn trong Spring; người triển khai phải xây implementation và viết tests. Chỉ đổi tên helper không làm hệ thống an toàn nếu helper **không kiểm tra chính xác quyền**.

### 7.3. Technical debt không bằng severity của lỗ hổng

Một code smell có thể được công cụ ước lượng **effort sửa** và ảnh hưởng maintainability. **Effort** hoặc **technical debt** không tự nói:

- Lỗi có thể bị khai thác hay không.
- Bao nhiêu dữ liệu bị ảnh hưởng.
- Có đang bị tấn công hay không.
- Có phải chặn phát hành ngay hay không.

**Một dòng code có vulnerability nghiêm trọng có thể sửa nhanh; một refactor lớn để giảm code smell có thể không liên quan security.** Đừng dùng số phút remediation làm tiêu chí duy nhất để xếp hạng rủi ro.

## 8. Quality issue có thể ảnh hưởng bảo mật gián tiếp

Không nên suy “Code Smell = vô hại về security”. Một hệ thống authorization quá phức tạp có thể làm review khó, dẫn tới lỗi phân quyền hoặc regression. Một luồng exception handling tùy tiện có thể làm bỏ qua guard khi gặp dữ liệu lỗi. Nhưng **mối quan hệ gián tiếp** cần được chứng minh qua test/case cụ thể.

| Code-quality observation | Tác động trực tiếp | Rủi ro bảo mật có thể phát sinh | Kiểm tra thêm |
| --- | --- | --- | --- |
| Logic phân quyền trùng lặp | Khó bảo trì | Một route thiếu guard khi sửa policy | Authorization matrix tests |
| Hàm rất lớn, nhiều nhánh | Khó review | Bỏ sót đường kiểm tra input/role | Control-flow tests |
| Exception bị nuốt | Chẩn đoán khó, trạng thái sai | Code đi tiếp sau failure nếu thiết kế sai | Negative/failure tests |
| Input handling lặp | Thông điệp và validation không đồng nhất | Một endpoint thiếu validation | Contract/integration tests |
| Cấu hình lỗi phân tán | Khó xác nhận giá trị cuối | Runtime security drift | DAST/config verification |

Vì vậy có thể ưu tiên một code smell **gần security-critical code** cao hơn một smell tương đương ở UI tĩnh. Nhưng cần ghi lý do, không đổi một “quality issue” thành “confirmed vulnerability” chỉ vì nghi ngờ.

## 9. Severity, priority, confidence và review status không đồng nghĩa

SonarQube có thể trình bày **severity**, **software quality**, **issue type**, **rule metadata** và **review/status**. Tên mức severity đã thay đổi qua các thế hệ sản phẩm: tài liệu cũ có thể nói đến **Blocker/Critical/Major/Minor/Info**, còn các giao diện/mô hình mới có thể có cách phân cấp và nhãn khác. Khi triển khai chính sách, hãy đọc **schema/API/version thực tế**, không hard-code cách phân loại từ một ảnh chụp cũ.

| Khía cạnh | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Loại tín hiệu** | Tool thấy vấn đề gì? | Vulnerability, Security Hotspot, reliability/maintainability issue |
| **Severity/Impact do rule gán** | Vấn đề có thể quan trọng tới mức nào theo analyzer? | Một cảnh báo security impact cao |
| **Confidence/precision** | Rule có thường phát hiện đúng hay không? | Pattern rộng cần review nhiều |
| **Exploitability thực tế** | Có điều kiện cho attacker lợi dụng trong bản deploy không? | Endpoint có được gọi với dữ liệu ngoài? |
| **Business impact** | Mất gì nếu lỗ hổng bị khai thác? | Token, PII, quyền admin, gián đoạn dịch vụ |
| **Review status** | Đã kiểm tra và quyết định chưa? | Hotspot còn chờ review hoặc đã có verdict |
| **Remediation priority** | Khi nào phải xử lý? | Trước release, theo SLA, trong đợt refactor |

Một issue được gắn nhãn nghiêm trọng không nhất thiết có **khả năng khai thác cao**; một vấn đề medium trong luồng thanh toán hoặc reset mật khẩu có thể được ưu tiên trước vì business context. **Đừng hạ severity chỉ để làm Quality Gate xanh** khi chưa có review và phê duyệt.

### Ví dụ so sánh

~~~text
Observation A:
  Type: Vulnerability
  Code: ghép SQL từ request
  Exposure: public authenticated API
  Asset: dữ liệu khách hàng
  Triage: verified issue, fix before release theo policy

Observation B:
  Type: Security Hotspot
  Code: dùng MD5 cho checksum file test không đối kháng
  Triage: review ngữ cảnh và lưu bằng chứng an toàn nếu đúng

Observation C:
  Type: Maintainability
  Code: helper format tên biến thiếu nhất quán
  Triage: refactor theo quality/technical debt policy
~~~

Đây là **ba tình huống giả định**. Không cố so một con số severity của A với số phút debt của C: chúng đo những khía cạnh khác nhau.

## 10. Đọc issue trong SonarQube có hệ thống

Khi mở một issue, tránh kết luận chỉ từ **tên rule**. Một quy trình đọc có thể theo thứ tự:

1. Xác nhận **project/branch/PR**, commit, scanner/analyzer version và analysis time.
2. Xem **issue classification**: vulnerability, security hotspot hay quality issue; kiểm tra model phần mềm hiện dùng.
3. Đọc **rule description**: vì sao rule tồn tại, cách xuất hiện false positive và các ví dụ an toàn.
4. Đọc **primary location**, surrounding code, callsites và dataflow/secondary locations nếu có.
5. Xác định **trust boundary**: dữ liệu vào từ đâu và ai kiểm soát được.
6. Kiểm tra **security controls trước sink**: authorization, parameter binding, encoding, config, sanitizer.
7. Xác nhận **scope**: file có được build/deploy, và role/feature nào truy cập được.
8. Đặt **verdict** kèm evidence, owner và bước tiếp theo.
9. Nếu sửa, thêm regression test và chạy lại đúng revision/deployment.

### Cần lưu ý các hiển thị khác nhau

SonarQube có thể trình bày **taint vulnerabilities**, source/sink trace hoặc những thông tin liên quan chỉ ở các rule/ngôn ngữ/edition được hỗ trợ. Một finding **không có trace** không có nghĩa scanner bị lỗi, và một trace **không tự chứng minh runtime exploit**.

Một rule cấu trúc đơn giản có thể chỉ có file/line; một rule dataflow có thể có nhiều secondary locations. Trước khi kết luận “cảnh báo không đủ bằng chứng”, hãy đánh giá **loại rule đó hứa cung cấp gì**.

## 11. Runbook review một Security Hotspot

Hãy xây dựng playbook nhất quán để hai người review cùng một đoạn code có thể đi tới kết luận tương thích.

### Bước 1 — Xác nhận đúng phạm vi

Kiểm tra repository, branch, commit, analyzer/rule, file và **line hiện tại**. Nếu issue nằm trong thư mục test hoặc code generated, đừng bỏ qua ngay: xác định thư mục ấy có nằm trong artifact phát hành và có được dùng để xử lý dữ liệu thật không.

### Bước 2 — Phát biểu giả thuyết rủi ro

Ví dụ:

> “Mã có sử dụng hàm băm không phù hợp cho một mục đích bảo mật. Nếu output quyết định xác thực hoặc tính toàn vẹn đối kháng, có nguy cơ bỏ qua cơ chế bảo vệ.”

Đặt giả thuyết theo **mục đích của API và đối thủ**; không chỉ chép “Review this security hotspot” làm kết luận.

### Bước 3 — Tìm tất cả caller và nơi dùng kết quả

Một helper hash có thể phục vụ:

- So trùng file fixture.
- Cache key.
- Soát checksum.
- Xác minh nội dung được ký.
- Lưu mật khẩu, reset token hoặc session identifier.

Chỉ cần **một caller bảo mật nhạy cảm** là kết luận “toàn helper an toàn” phải được xem lại.

### Bước 4 — Đối chiếu biện pháp bảo vệ

Với crypto: dùng thuật toán/tham số đúng mục tiêu? Với TLS: certificate validation có giữ nguyên trong production? Với CORS: origin/cookie/credentials và route cuối? Với file/network: path và đích ra có được kiểm soát sau redirect không?

### Bước 5 — Ghi verdict theo bằng chứng

| Tình trạng | Kết luận đúng |
| --- | --- |
| Code an toàn theo threat model đã xác minh | Review là an toàn, lưu reasoning và scope |
| Có cấu hình/đường data nguy hiểm | Tạo/fix security issue, thêm tests |
| Còn thiếu thông tin runtime/caller | Giữ pending/needs review, phân owner |
| Phát hiện là false alarm của analyzer | Triage theo cơ chế false positive phù hợp, có evidence |
| Lỗ hổng thật nhưng chưa thể sửa ngay | Quy trình risk acceptance có phê duyệt và hạn, không giả “safe” |

Tên **workflow status** thực tế có thể khác tùy version/edition; bảng mô tả **quyết định vận hành**, không phải danh sách enum SonarQube bắt buộc.

### Bước 6 — Theo dõi thay đổi sau review

Review hotspot không có nghĩa an toàn **vĩnh viễn**: cấu hình, framework, caller và vị trí dữ liệu có thể đổi. Nên có cơ chế review lại khi:

- Tài sản/mục đích bảo mật của đoạn mã thay đổi.
- Thêm caller mới hoặc API chuyển sang public.
- Thay threat model, cryptographic policy hoặc dependency.
- Tool/ruleset được nâng cấp, cung cấp evidence mới.

### Mẫu phiếu review

~~~yaml
hotspot_review:
  observation_id: "SONAR-DEMO-HS-014"
  project: "demo-customer-api"
  source_revision: "example-commit-014"
  rule_version: "reviewed-rulepack-example"
  sensitive_operation: "digest generation"
  intended_use: "non-security duplicate check for synthetic fixtures"
  possible_attack_surface: "none in release build, to be verified"
  caller_reviewed:
    - "test-only fixture importer"
  verdict: "safe-in-reviewed-context"
  reviewer: "assigned-appsec-reviewer"
  evidence_ref: "restricted://review/hs-014"
  revisit_condition: "if digest is used for password, token or integrity"
~~~

**Đây là schema báo cáo nội bộ minh họa, không phải định dạng native của SonarQube.** Dữ liệu giả định và trạng thái safe-in-reviewed-context là nhãn diễn đạt trong bài. Khi nhập vào SonarQube, phải dùng review statuses/API phù hợp phiên bản, cùng quyền người đánh giá.

## 12. Triage vulnerability: không chỉ chấp nhận severity từ analyzer

Vulnerability cần điều tra ở cấp **root cause**.

### Tình huống: có SAST finding về SQL concatenation

Một phiếu triage tối thiểu nên ghi:

~~~text
Tool                : SonarQube / analyzer version của CI
Issue classification: Vulnerability
Rule               : SQL query construction (mô tả minh họa)
Repository/commit  : demo-customer-api / example-commit-22
Primary location   : CustomerController.java, query construction
Untrusted source    : @RequestParam name
Sink                : JdbcTemplate.queryForList(sql)
Control to verify   : Parameter binding; wrapper; route authorization
Scope               : Approved staging fixture / not production testing
Verdict             : Needs verification / confirmed after code review
Next action         : Parameterized query + regression test
~~~

Nếu reviewer xác nhận request input ghép trực tiếp vào câu SQL rồi được thực thi, **có cơ sở mạnh cho một điểm yếu thực**. Không nhất thiết phải thực hiện khai thác nguy hiểm để quyết định sửa một mẫu code rõ ràng thiếu parameter binding.

### Lỗ hổng khác với bất kỳ HTTP 500 nào

Nếu dùng DAST trên staging thấy server trả HTTP 500 sau một input lạ, điều đó **chưa chứng minh SQL injection**. Có thể là lỗi validation, network hoặc JSON parser. Để xác nhận tương quan, cần đối chiếu **operation đúng, bản deploy đúng, role/fixture đúng và bằng chứng nguyên nhân**.

### False positive và accepted risk

**False positive** là analyzer cảnh báo nhưng điều kiện bảo mật được mô tả **không áp dụng** trong ngữ cảnh đã xác minh. **Accepted risk** nghĩa là vấn đề thật tồn tại nhưng một chủ thể có thẩm quyền chấp nhận theo điều kiện. Đừng dùng false positive để che vấn đề chưa sửa.

## 13. Quality issue: sửa sao cho giữ behavior và security contract

Khi refactor một code smell ở đoạn security-critical, **không chỉ cần compiler pass**. Phải giữ:

- Authentication vẫn hoạt động và token/session được kiểm tra đúng.
- Authorization vẫn kiểm tra role/permission/object/tenant.
- Validation và output encoding không bị xóa/đổi vị trí.
- Audit logs vẫn đủ nhưng không lộ secrets.
- Error handling không làm lộ stack trace hoặc tạo fail-open.
- Các operation denied không tạo side effect trước khi trả lỗi.

### Refactor authorization có thể gây regression

**Trước**:

~~~java
void exportForAdmin(Principal principal, Report report) {
    if (!principal.hasRole("ADMIN")) {
        throw new AccessDeniedException("Not permitted");
    }
    reportExporter.export(report);
}
~~~

**Sau (KHÔNG AN TOÀN)**:

~~~java
void exportForAdmin(Principal principal, Report report) {
    // Sai: refactor giữ tên method nhưng bỏ kiểm tra role.
    reportExporter.export(report);
}
~~~

**Sau đúng ý tưởng**: đưa kiểm tra vào **service/authorization policy** được test và luôn thực thi trước side effect:

~~~java
void exportForAdmin(Principal principal, Report report) {
    authorizationService.require(
        principal,
        "report:export",
        report.getScope()
    );
    reportExporter.export(report);
}
~~~

Các API như **Principal.hasRole**, **authorizationService.require** là **pseudocode minh họa**, không phải chữ ký phương thức có sẵn của Java Principal hay Spring Security. Khi hiện thực bằng Spring, cần dùng authorities, method security, kiểm tra scope và integration tests phù hợp.

### Test tối thiểu sau refactor

~~~text
USER không có report:export:
  request → denied
  side effect → không tạo export/job

ADMIN được cấp report:export đúng scope:
  request → allowed
  side effect → đúng fixture

ADMIN ngoài tenant/scope:
  request → denied
  side effect → không tạo export/job
~~~

Một code smell được sửa tốt phải **giảm nợ kỹ thuật mà không làm yếu bảo mật**. SonarQube và unit tests có thể bổ sung kiểm thử quyền, nhưng không tự đảm bảo toàn bộ business authorization matrix.

## 14. Quality Profile quyết định những quy tắc nào được áp dụng

Trong SonarQube, **Quality Profile** xác định tập rule/analyzer áp dụng cho ngôn ngữ/dự án theo cấu hình. Vì vậy:

- Hai dự án có mã giống nhau nhưng **profile khác** có thể cho findings khác.
- Một nâng cấp phiên bản SonarQube hoặc thay profile có thể làm **số issue tăng/giảm dù source không đổi**.
- Một profile thiếu rule quan trọng có thể tạo **false negative ở cấp quy trình quét**.
- Việc kích hoạt rule nhiều không tự tạo precision tốt; phải đo noise và coverage.

### Hồ sơ cấu hình cần theo dõi

| Nội dung | Vì sao quan trọng |
| --- | --- |
| Project key và branch/PR | Xác định chính xác phạm vi phân tích |
| Quality Profile áp dụng cho từng language | Biết những rule nào bắt buộc |
| Analyzer/tool version | Giải thích chênh lệch sau upgrade |
| Rules được tắt/bật và reasons | Tránh tắt một rule nhạy cảm mà không review |
| Exclusions và source/test paths | Tránh bỏ sót code thực tế |
| Baseline/New Code definition | Phân biệt issue mới với nợ lịch sử |
| Build/coverage/source revision | Đối chiếu đúng artifact và mức độ hoàn tất |

Một profile tùy chỉnh phải được quản lý **có owner, review, versioning và test**, không chỉ sửa trên UI rồi để developer đoán vì sao gate đổi.

## 15. New Code: tập trung không tạo thêm nợ mới, không quên rủi ro cũ

Nhiều nhóm dùng chính sách **Clean as You Code**: yêu cầu code mới/đã thay đổi phải đạt chuẩn, đồng thời quản lý nợ tồn đọng bằng backlog. SonarQube hỗ trợ khái niệm **New Code** theo các cách cấu hình khác nhau, ví dụ reference branch hoặc một mốc phù hợp dự án.

### Vì sao cần New Code?

Nếu một monorepo có nhiều issue cũ, chặn mọi PR vì toàn bộ tồn đọng có thể dẫn tới tắt rule. Gate dựa trên **new code** giúp developer chịu trách nhiệm về phần thay đổi, trong khi đội vẫn có kế hoạch xử lý **overall codebase**.

| Phạm vi | Mục tiêu | Không nên làm |
| --- | --- | --- |
| **New Code** | Không tạo thêm issues/coverage gaps theo policy mới | Gọi toàn hệ thống an toàn vì PR xanh |
| **Overall Code** | Theo dõi nợ bảo mật, reliability/maintainability tồn đọng | Cho phép issue critical tồn tại vô thời hạn |
| **Security Hotspot review** | Review đúng các đoạn nhạy cảm mới/được đổi theo gate và backlog | Chỉ đo số lượng hotspot mà không review |

**New Code không phải luôn đồng nghĩa “scanner chỉ đọc file diff”**. Hệ thống có thể phân tích phạm vi rộng nhưng hiển thị/gate dựa vào những issue liên quan new code. Đừng cắt source/sink path liên hàm chỉ vì source ở file cũ.

### Định nghĩa New Code có thể thay đổi kết quả

Ví dụ cùng commit nhưng đổi **reference branch** hoặc ngày bắt đầu new code, các issue được phân loại mới/cũ có thể khác. Cần review thay đổi cấu hình này, lưu decision và không âm thầm **rebaseline** để xóa blockers.

## 16. Quality Gate: đừng gộp mọi nhóm thành một con số

**Quality Gate** là tập điều kiện mà dự án cần đáp ứng, chẳng hạn chất lượng trên new code, issue counts/ratings, coverage, duplication và trạng thái review hotspots, tùy khả năng phiên bản và chính sách. Các điều kiện mặc định có thể thay đổi theo sản phẩm/version, nên **không mặc định một threshold là chuẩn của mọi tổ chức**.

### Một policy minh họa cho nhóm DevSecOps

| Điều kiện | Ý nghĩa | Tình huống xử lý |
| --- | --- | --- |
| **New high-risk vulnerability** | Không đưa điểm yếu vượt ngưỡng vào bản mới | Fix hoặc review/exception hợp lệ |
| **Security Hotspots reviewed** | Mã mới nhạy cảm phải được review theo policy | Owner review từng hotspot; ghi evidence |
| **Reliability issues** | Không gây bug mới ảnh hưởng hành vi quan trọng | Sửa hoặc phân tích tác động |
| **Maintainability limits** | Không tạo thêm nợ kỹ thuật vượt ngân sách | Refactor có tests |
| **New-code test coverage** | Có đủ kiểm thử theo phạm vi | Bổ sung tests thực chất, không chỉ tăng số |
| **Duplications** | Hạn chế copy logic gây bảo trì khó | Refactor an toàn, không xóa guard |
| **Scanner completeness** | Kết quả đáng tin cậy và đúng revision | Không lấy thiếu report làm clean |

Đây là **khung policy do đội tự thiết kế**, không phải tất cả điều kiện đều là metric có sẵn trong mọi edition hoặc có thể cấu hình trực tiếp y như tên ở bảng. Một số tiêu chí (như **scanner completeness**) cần kiểm soát bổ sung ở tầng CI/orchestrator ngoài Quality Gate của SonarQube.

### Một cổng chất lượng cần ba phần

~~~mermaid
flowchart LR
    A["Sonar scanner + build/coverage input"] --> B["Analysis processing / Quality Gate"]
    C["Security Hotspot review + issue triage"] --> B
    D["CI completeness + revision + report delivery"] --> E["CI release decision"]
    B --> E
    E --> F["Pass / Block / Manual review"]
~~~

**Quality Gate xanh chỉ có ý nghĩa khi analysis hợp lệ và điều kiện policy đúng**. Nếu scanner không upload, server không xử lý, token sai hoặc file bị exclude, dashboard có thể vẫn hiện kết quả cũ; CI phải kiểm tra **run/revision tương ứng và trạng thái xử lý mới nhất**.

## 17. Điểm khác biệt giữa “hotspots chưa review” và “vulnerabilities chưa sửa”

Giả định dự án có:

~~~text
New code:
  0 vulnerabilities được scanner phân loại
  4 security hotspots cần review
  2 maintainability issues

Analysis:
  completed trên các modules đã khai báo

Review:
  0/4 hotspots đã được đánh giá
~~~

Không thể kết luận **“không có vấn đề bảo mật”** chỉ từ con số 0 vulnerabilities. Bốn hotspots cần được review để xem có liên quan secret handling, cryptography, CORS, logging hay các điểm nhạy cảm khác.

### Một kết luận đúng

> “Chưa có vulnerability mới theo rule suite đã chạy. Còn bốn security hotspots chưa review. Cần review trước khi đóng điều kiện kiểm soát này; SonarQube chưa tự xác minh chúng là an toàn hoặc nguy hiểm.”

### Một kết luận sai

> “Vulnerability = 0 nên security gate đạt; bốn hotspots không tính.”

Đội phải định nghĩa rõ **điều kiện review hotspots** theo new code/overall backlog và phiên bản SonarQube. Một dự án có thể yêu cầu **tất cả hotspots mới được review** trước release nhạy cảm, trong khi các hotspots lịch sử được xử lý theo SLA riêng. Không nên tự gộp **hotspot chưa review** vào **verified vulnerability count** vì đó là hai đơn vị khác nhau.

## 18. Status issue và status review không phải lịch sử sự thật duy nhất

Người vận hành có thể gặp các trạng thái issue kiểu **open/confirmed/fixed/accepted/false positive** hoặc các lựa chọn review hotspots khác nhau, tùy phiên bản. Không nên đào tạo bằng cách học thuộc một danh sách enum cố định; thay vào đó, cần thống nhất **ý nghĩa nghiệp vụ**:

| Kết luận nghiệp vụ | Điều cần có | Những gì không nên làm |
| --- | --- | --- |
| **Confirmed vulnerability** | Source/sink và điều kiện rủi ro đã kiểm chứng | Chỉ dựa vào severity |
| **False positive** | Lý do rule không áp dụng, bằng chứng đầy đủ | Gắn FP khi thiếu thời gian review |
| **Security hotspot safe** | Threat model, callers và controls đã review | Đóng hotspot chỉ vì “tool báo nhiều quá” |
| **Needs information** | Câu hỏi còn thiếu, owner và bước xác minh | Để pending vô hạn |
| **Accepted risk** | Chủ thể có quyền phê duyệt, phạm vi, lý do, hạn | Gọi Accepted là Fixed hoặc Safe |
| **Verified fixed** | Commit sửa, test và kết quả quét trên bản mới | Đóng vì finding biến mất do tắt rule |

### Accepted risk không biến code thành an toàn

Một issue đã được chấp nhận rủi ro vẫn là **rủi ro đang được quản lý**. Quyết định cần có:

- Ai chấp nhận, có đúng thẩm quyền?
- Những tài sản, route, phiên bản và môi trường nào được bao phủ?
- Biện pháp bù trừ nào đã kiểm chứng?
- Hạn hiệu lực và điều kiện review lại?
- Lịch sửa hoặc làm giảm nguy cơ?

Đối với hotspot, một review có thể kết luận **ngữ cảnh an toàn**; đó **không giống** một vấn đề thật được chấp nhận chưa sửa. Cần phân biệt ngay cả khi UI dùng từ ngữ tương tự.

## 19. Khi nào issue được xem là false positive?

Một analyzer tĩnh có thể không hiểu:

1. Một **wrapper** nội bộ luôn dùng parameter binding.
2. Một **constant hoặc enum mapping** ngăn input điều khiển sink.
3. Một **validation/authorization** nằm ở tầng khác, trước sink.
4. Code đã được loại khỏi build nhưng vẫn hiện trong source được quét.
5. Một method trùng tên API nguy hiểm nhưng có semantics khác.

### Ví dụ false positive cần kiểm tra implementation

~~~java
List<User> findByName(String name) {
    return safeQuery.execute(
        "SELECT id, name FROM users WHERE name = ?",
        List.of(name)
    );
}
~~~

Nếu **safeQuery.execute** được thực hiện bằng parameter binding đúng và không nối đối số dữ liệu vào SQL string, một cảnh báo injection từ rule quá rộng có thể là false positive. Nhưng tên **safeQuery** không bảo đảm gì; phải:

- Kiểm tra **implementation** helper.
- Kiểm tra overload và cách truyền SQL/arguments.
- Test input biên trên database fixture.
- Xác nhận query thực thi theo **parameter binding**, không ghép chuỗi ngầm.
- Tạo negative fixture cho rule nếu cần.

### Không phải false positive

~~~java
String sql = "SELECT * FROM users WHERE name='" + name + "'";
return jdbc.queryForList(sql);
~~~

Lập luận **“đã bật WAF nên có thể đánh dấu false positive”** không làm điều kiện injection trong mã biến mất. WAF có thể là biện pháp bù trừ, nhưng không thay thế sửa mã bằng parameter binding đúng.

### False negative cũng cần theo dõi

Nếu SonarQube không báo một đoạn mã dễ thấy có rủi ro, khả năng gồm:

- Rule không được bật trong Quality Profile.
- Ngôn ngữ/framework/phiên bản không được analyzer hỗ trợ.
- Source file bị exclude hoặc nằm ngoài scan root.
- Dataflow bị ngắt ở wrapper/library chưa được mô hình hóa.
- Issue bị đánh dấu sai, baseline hoặc branch config bị thay đổi.
- Scanner/process chưa chạy hoàn tất.

Đó là lý do nên có **tập mã mẫu dương/âm**, kết hợp các công cụ và review đúng bề mặt.

## 20. Quét đủ hay chưa: lỗi scanner không phải “0 findings”

Một SonarQube analysis thường gồm **scanner phía CI**, gửi dữ liệu phân tích lên **SonarQube Server/Cloud**, server **xử lý background task**, sau đó mới cập nhật issues/metrics/Quality Gate. Tùy công cụ tích hợp và phiên bản, không phải mọi bước hoàn tất ngay khi lệnh scanner trả exit 0.

### Ba điều phải xác minh

1. **Scanner đã chạy đủ?** Source root, language, build context, exclusions và test/coverage reports.
2. **Server đã xử lý đúng analysis?** Đúng project/branch/revision, background task hoàn tất hoặc có trạng thái xử lý đáng tin cậy.
3. **Quality Gate verdict tương ứng run mới?** Không lấy trạng thái xanh từ lần phân tích trước.

| Lỗi | Kết luận đúng | Kết luận sai |
| --- | --- | --- |
| Token phân tích bị từ chối | AUTH/UPLOAD_FAILURE | “Không tìm thấy vấn đề” |
| Host SonarQube không kết nối được | UNREACHABLE | “Project xanh” |
| Source không được trích xuất đủ | INCOMPLETE_SCOPE | “0 vulnerabilities” |
| Server processing task thất bại | ANALYSIS_PROCESSING_FAILED | “Không có issue mới” |
| Report coverage không được import | COVERAGE_DATA_MISSING | “Coverage = 0 nên team lười test” |
| Scanner exit 0 nhưng gate chưa trả kết quả | PENDING_GATE/UNKNOWN | “Gate PASS” |
| Analysis xong nhưng có verified issue | COMPLETED_WITH_FINDINGS | “Scanner lỗi” |

**Scanner success** và **Quality Gate PASS** là hai việc khác nhau. Tool có thể chạy thành công và phát hiện vấn đề chặn release. Ngược lại, scanner không chạy được thì chưa có đủ evidence để đưa ra verdict bảo mật.

### Ví dụ status manifest nội bộ

~~~yaml
sonarqube_analysis:
  schema_version: "example-v1"
  run_id: "ci-demo-sonar-041"
  project_key: "demo-customer-api"
  source_revision: "example-commit-41"
  scanner_version: "pinned-version"
  server_or_cloud: "approved-instance"
  quality_profile: "reviewed-profile-revision"
  event: "pull-request"

  execution:
    scanner_status: "completed"
    upload_status: "completed"
    processing_status: "completed"
    quality_gate_status: "needs-review"

  scope:
    expected_modules: ["customer-api", "shared-auth"]
    analyzed_modules: ["customer-api", "shared-auth"]
    exclusions_reviewed: true

  observations:
    new_vulnerabilities: 0
    new_security_hotspots_pending_review: 2
    new_maintainability_issues: 3

  decision:
    status: "REVIEW_REQUIRED"
    reason: "Two new security hotspots have not been reviewed"
    owner: "application-security"
~~~

**Đây là schema minh họa của đội DevSecOps, không phải output native của SonarQube**. Các giá trị trạng thái chỉ diễn đạt ý tưởng. Những metrics cụ thể cần lấy từ API/report của phiên bản đang dùng và kiểm tra permission.

## 21. Chạy SonarQube trong CI/CD: ví dụ có kiểm soát

Một tích hợp có thể dùng **SonarScanner CLI**, Maven/Gradle scanner hoặc plugin CI tùy hệ thống. Cần chọn scanner phù hợp build và edition thay vì một lệnh chung cho mọi dự án.

### 21.1. Ví dụ với SonarScanner CLI

~~~bash
# Cấu hình SONAR_HOST_URL và SONAR_TOKEN bằng secret store của CI.
# Tránh echo token ra log hoặc ghi vào repository.

sonar-scanner \
  -Dsonar.projectKey=demo-customer-api \
  -Dsonar.sources=src/main \
  -Dsonar.tests=src/test \
  -Dsonar.qualitygate.wait=true
~~~

Đây là **lệnh minh họa**; giả định SonarScanner đã cài đặt và SONAR_HOST_URL/SONAR_TOKEN được cấp phù hợp. Các thuộc tính, options và cơ chế truyền token hỗ trợ có thể khác giữa **scanner/version và build integration**; kiểm tra hướng dẫn phiên bản đang dùng. Với Java, phân tích có thể cần **bytecode/binaries** hoặc cách scanner build-tool tự cung cấp; chỉ chỉ định **sonar.sources** không bảo đảm mọi Java semantic rule hoạt động. Không dùng demo này để đánh giá độ phủ thực tế nếu chưa cấu hình build.

### 21.2. Đợi Quality Gate không thay việc kiểm chứng completeness

Thuộc tính **sonar.qualitygate.wait=true** (khi scanner đang dùng hỗ trợ) có thể làm bước CI **đợi verdict Quality Gate sau xử lý trên server**. Nhưng cần phân biệt:

- Scanner gửi analysis thành công hay chưa.
- Background processing task có hoàn tất không.
- Gate status thuộc đúng project/branch/revision không.
- Rule/profile và scope có đủ bắt buộc không.
- PR policy có yêu cầu security hotspot review được xác nhận không.

Nếu phải đợi quá lâu hoặc SonarQube server không kết nối được, CI cần ghi **timeout/unreachable**, không coi điều kiện bị skip là green.

### 21.3. Ví dụ workflow GitHub Actions ở mức khung

~~~yaml
name: sonar-quality-review

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  analyze:
    runs-on: ubuntu-latest
    timeout-minutes: 35
    steps:
      - uses: actions/checkout@v4
      - name: Build and test
        run: ./ci/build-and-test.sh
      - name: SonarQube analysis
        run: ./ci/security/run-sonar-analysis.sh
      - name: Verify processing, completeness and gate
        if: always()
        run: ./ci/security/verify-sonar-gate.sh
~~~

**Đây là workflow skeleton**, không thể chạy nếu chưa có scripts, scanner, build tools, thông tin server và secrets do dự án triển khai. Trên production, nên cân nhắc **pin actions theo reviewed SHA/digest**, bảo vệ file workflow, cấp quyền tối thiểu và không thực thi build PR chưa tin cậy trong runner có token đặc quyền hoặc quyền mạng nội bộ không cần thiết.

### 21.4. Hợp đồng của bước verify-sonar-gate.sh

~~~text
INPUT:
  - CI run ID, project key, PR/branch, source revision
  - Expected source paths/languages and quality profile
  - Scanner report/task identifier when available
  - Project Quality Gate policy

CHECKS:
  - Scanner completed and uploaded an analysis
  - SonarQube processing task completed for THIS run
  - Gate verdict corresponds to expected revision/branch
  - Required languages/modules/source scope is sufficient
  - New issues and hotspots reflect reviewed policy

OUTPUT:
  - PASS / BLOCK / REVIEW_REQUIRED / INCOMPLETE
  - Rule/profile version, scope, relevant issue summaries
  - A restricted reference to raw evidence
~~~

Không dựa vào một file report rỗng hoặc **tên branch trùng nhau** để suy rằng kết quả là mới nhất. Lưu bản phân tích và các ID nguồn bằng chứng theo quyền được phép.

## 22. Khác nhau giữa Issue lifecycle và Security Hotspot review lifecycle

Hai hàng công việc có bản chất khác:

~~~mermaid
flowchart TD
    A["SonarQube observation"] --> B{"Loại tín hiệu"}
    B -->|Vulnerability / issue| C["Review root cause, xác định FP / TP / accept"]
    B -->|Security Hotspot| D["Review security-sensitive context"]
    B -->|Bug / Code Smell| E["Đánh giá tác động reliability/maintainability"]
    C --> F["Fix + unit/integration test + rescan"]
    D --> G{"Safe trong ngữ cảnh đã review?"}
    G -->|Có| H["Lưu giải thích, đánh dấu review hợp lệ"]
    G -->|Không| F
    G -->|Chưa rõ| I["Needs information, owner"]
    E --> J["Refactor / test / tracking debt"]
    F --> K["Gate và issue history"]
    H --> K
    I --> K
    J --> K
~~~

**Review hotspot** không chỉ là click một nút; cần đánh giá **security context**. **Đóng quality issue** cũng không tự chứng minh lỗ hổng đã được sửa nếu root cause nằm ở phân quyền/kiến trúc hoặc một phần runtime ngoài scanner.

### Khi cần đối chiếu với commit mới

Một issue có thể biến mất khỏi UI vì:

- Code đã sửa thật.
- File được xóa khỏi scope hoặc module không còn build.
- Rule bị tắt trong Quality Profile.
- Base branch/New Code definition thay đổi.
- Analyzer được nâng cấp và location/fingerprint khác.
- Lỗi scanner hoặc dữ liệu xử lý không đầy đủ.

Chỉ ghi **verified fixed** khi xác minh được **nguyên nhân gốc đã được khắc phục**, có regression tests và phân tích trên đúng phiên bản. **“Không còn nhìn thấy issue” không đủ bằng chứng.**

## 23. Ghép evidence SonarQube với CodeQL, Semgrep và ZAP

Mỗi công cụ có thế mạnh, nhưng không nên tạo **một issue duy nhất** chỉ vì chúng có cùng CWE.

### Tình huống tổng hợp

| Công cụ | Observation giả định | Phạm vi chứng minh |
| --- | --- | --- |
| **SonarQube** | Vulnerability báo SQL concatenation tại repository layer | Dấu hiệu code theo analyzer |
| **Semgrep** | Pattern báo một câu SQL tạo bằng nối chuỗi | Cấu trúc code được match theo rule |
| **CodeQL** | Taint path từ controller parameter tới SQL sink | Đường dữ liệu tĩnh theo model |
| **ZAP** | Response khác kỳ vọng trên API staging khi dùng fixture an toàn | Hành vi HTTP thực trong phạm vi kiểm thử |

### Bước xác minh correlation

1. Các findings có cùng **repository/source revision** hoặc mapping deploy → commit được xác minh không?
2. Chúng chỉ ra cùng **root cause/sink** hay chỉ cùng CWE?
3. ZAP đã truy cập **đúng endpoint, method, principal và fixture** chưa?
4. Có biện pháp kiểm soát nào nằm ngoài mô hình SAST, ví dụ parameter binding wrapper?
5. DAST có hoàn tất/quét đúng operation và không mất auth không?
6. Có side effect hoặc bằng chứng hành vi thực sự, hay chỉ một marker/HTTP 500?

**CodeQL có thể cung cấp đường code**, SonarQube/Semgrep có thể chỉ ra các cấu trúc cần review, còn ZAP cung cấp HTTP observations. Nhưng không được tự tạo một câu chuyện khai thác kết hợp khi các bằng chứng chưa cùng revision/route.

### DAST âm tính không phủ định SAST dương tính

Nếu ZAP không báo vấn đề, khả năng gồm:

- Không crawler tới endpoint bị ảnh hưởng.
- Chưa đăng nhập đúng role/tenant.
- Chưa dùng input/fixture đi đúng nhánh.
- Active scan bị giới hạn hoặc không được phép chạy.
- Staging chạy artifact khác source của SAST.
- Rule DAST không phù hợp loại điểm yếu.

Vì vậy **“ZAP không báo” không đủ để đổi một vulnerability SonarQube thành false positive**. Phải xem source condition và test thực.

## 24. Bảo vệ dữ liệu và bí mật của pipeline SonarQube

Việc dùng scanner không làm hệ thống tự an toàn. CI/CD có quyền đọc source và có thể gửi metadata/đoạn mã đến server; cần kiểm soát:

- **SonarQube Server/Cloud instance** được tổ chức cho phép sử dụng cho source code tương ứng.
- **Analysis token** có scope/permission tối thiểu, lưu qua secret manager, không commit vào repository.
- Không in token trong command line/log hoặc artifact; giữ TLS validation đúng.
- PR không tin cậy không được chạy build scripts với secret đặc quyền.
- Quality Profile/Gate/issue triage có phân quyền chỉnh sửa rõ và audit trail.
- Artifact chứa source snippets, path nội bộ, issue data phải có access control và retention.
- Scanner container/actions phải được review và ghim version/digest phù hợp.
- Không tự bật network rộng/proxy bypass khi scanner không kết nối được.

### Ví dụ lỗi vận hành

~~~text
Sai:
  sonar-scanner -Dsonar.token=real-token-placed-in-log
  Đăng raw logs lên issue công khai.

Đúng theo nguyên tắc:
  Secret lấy từ CI secret store theo job scope.
  Tránh ghi token trong arguments/logs được lưu.
  Chỉ owner có quyền xem analysis report cần thiết.
~~~

Chuỗi **real-token-placed-in-log** chỉ là placeholder minh họa, không phải credential. Khi xử lý sự cố, lưu **exit status, task ID, error class** và phần log đã redacted thay vì xuất toàn bộ secrets.

## 25. Tình huống thực hành 1 — Ba issue, ba phản ứng khác nhau

Giả định một ứng dụng Spring có ba observations từ SonarQube:

| ID | Nhóm tín hiệu | Đoạn mã/ngữ cảnh |
| --- | --- | --- |
| A-01 | Vulnerability | SQL text ghép trực tiếp tham số HTTP rồi gọi query execution |
| A-02 | Security Hotspot | Hàm băm MD5 được dùng trong module xử lý checksum file |
| A-03 | Code Smell/Maintainability | Logic kiểm tra quyền bị lặp giữa hai controller |

### Yêu cầu

1. A-01 có cần chờ ZAP xác nhận exploit thành công mới sửa không?
2. A-02 có thể chuyển trạng thái “safe” ngay vì nằm trong module tên **checksum** không?
3. A-03 có phải vertical privilege escalation đã được chứng minh không?
4. Sau khi sửa A-03 bằng helper chung, nên có test gì?
5. Nếu A-01 và A-02 có cùng nhãn severity trên dashboard, có thể ưu tiên bằng cách chỉ so nhãn đó không?

### Đáp án tham khảo

**1.** Không. Nếu code review xác minh đầu vào bên ngoài ghép trực tiếp vào SQL text không parameter binding, có đủ lý do sửa nguyên nhân gốc và thêm regression test. ZAP có thể bổ sung runtime evidence nhưng **không phải điều kiện bắt buộc để ngăn một mẫu code rõ ràng không an toàn**.

**2.** Không. Cần kiểm tra tất cả callers và nơi dùng checksum, dữ liệu đối kháng hay không, kết quả có dùng cho integrity/authentication không và policy mật mã hiện hành. Tên module **không chứng minh tính an toàn**.

**3.** Chưa. Code bị lặp là dấu hiệu maintainability. Cần kiểm thử ma trận role/operation/object và side effects để xác minh có thực sự sai phân quyền hay không.

**4.** Test USER bị từ chối, ADMIN đúng scope được phép, ADMIN sai tenant/scope bị từ chối, và thao tác bị cấm **không tạo side effect**.

**5.** Không. Phải xem **loại tín hiệu, trạng thái review, độ chắc của bằng chứng, business impact và release policy**.

## 26. Tình huống thực hành 2 — Review một Security Hotspot có điều kiện

Một thư viện nội bộ định nghĩa:

~~~java
final class DigestSupport {
    byte[] hash(byte[] input) throws Exception {
        return MessageDigest.getInstance("MD5").digest(input);
    }
}
~~~

Hai nhóm cùng dùng thư viện:

- **Nhóm QA:** so khớp fixture file test không cần bảo vệ khỏi attacker tạo collision.
- **Nhóm Identity:** dùng output hàm hash để lưu dữ liệu xác thực mật khẩu.

### Câu hỏi

1. Có thể review “safe” cho toàn class không?
2. Việc dùng của QA và Identity có mức nguy cơ giống nhau không?
3. Nếu cần sửa phần Identity, nên chọn biện pháp gì?
4. Nếu QA tiếp tục dùng một helper tương tự, cần giới hạn/tài liệu nào?
5. Vì sao không nhất thiết dùng cùng một status review cho hai caller?

### Đáp án tham khảo

**1.** Không. Cùng một API có **hai mục đích**; review phải bao phủ tất cả callers hoặc tách trách nhiệm để không áp một kết luận an toàn quá rộng.

**2.** Không. QA dùng trong bối cảnh không đối kháng có thể là vấn đề khác; Identity lưu mật khẩu bằng MD5 đơn giản là thiết kế yếu và cần sửa.

**3.** Dùng **password-hashing chuyên dụng** như Argon2id/scrypt/bcrypt/PBKDF2 theo chính sách, có salt và tham số phù hợp. Nếu hệ thống đang có dữ liệu cũ, cần migration/rehash strategy, test tương thích và không làm lộ mật khẩu.

**4.** Hạn chế API chỉ dùng mục đích không bảo mật nếu thực sự cần, tránh tên hàm **hashPassword**, ghi threat model, thêm test và review khi thêm caller hoặc đổi use case.

**5.** Vì kết luận review phụ thuộc **consumer, tài sản, giả định đầu vào và mục tiêu bảo mật**, không chỉ class hay thuật toán.

## 27. Tình huống thực hành 3 — Quality Gate báo xanh nhưng review chưa xong

Một pipeline có:

~~~text
PR #demo-217
Source revision             : example-commit-217
Sonar scanner upload        : successful
Sonar processing             : successful
New vulnerability count     : 0
New security hotspots       : 3
Hotspots reviewed            : 0
New bug count                : 0
New code coverage            : đạt điều kiện dự án

Quality Gate (cấu hình hiện tại):
  Không có điều kiện bắt buộc review hotspots mới.
Result:
  PASS
~~~

### Câu hỏi

1. **PASS** có phải là trạng thái kỹ thuật hợp lệ của gate đã cấu hình không?
2. **PASS** có chứng minh ba hotspots an toàn không?
3. Đội muốn bắt buộc review hotspots mới nên thay đổi gì?
4. Có nên tự sửa từng hotspot thành vulnerability để gate chặn không?
5. Nếu SonarQube edition/version không hỗ trợ điều kiện mong muốn thì làm gì?

### Đáp án tham khảo

**1.** Có thể. Nếu gate hiện tại **không yêu cầu** review hotspots, nó có thể PASS đúng theo **các điều kiện đã cấu hình**. Đó là sự thật về policy, **không phải sự thật về mọi rủi ro**.

**2.** Không. Ba hotspots vẫn **chưa review**; không có evidence chúng an toàn hay nguy hiểm.

**3.** Thống nhất requirement, owner, thời hạn và ngưỡng review; thêm điều kiện phù hợp trong Quality Gate nếu sản phẩm hỗ trợ hoặc một **bước CI kiểm tra review status** riêng. Test quy trình với hotspot giả.

**4.** Không. Đó là sai lệch taxonomy. Một hotspot chưa review không phải vulnerability đã xác minh; cần **gate theo trạng thái review**, không giả nhãn khác.

**5.** Dùng **policy evaluator/automation bên ngoài** với API/report được phép và version-specific implementation, hoặc yêu cầu manual approval trong protected branch/release workflow. Không tự nhận mọi tính năng có sẵn trên mọi bản SonarQube.

### Bài tập thiết kế rule gate

Tạo bảng:

~~~text
Event | SonarQube issue group | Required check
Expected scope | Gate condition | Owner
If incomplete | Exception authority | Retest proof
~~~

Trong bảng, **Quality Gate metric** phải được phân biệt với **CI completeness signal** và **review approval**.

## 28. Tình huống thực hành 4 — Một finding biến mất sau khi upgrade

Trước nâng cấp analyzer:

~~~text
Source revision       : example-commit-300
Quality Profile       : org-java-security-v1
Scanner/analyzer      : release-A
Vulnerability issues  : 4
Security Hotspots     : 5
Excluded files        : src/generated/**
~~~

Sau nâng cấp:

~~~text
Source revision       : example-commit-300 (không đổi)
Quality Profile       : org-java-security-v2
Scanner/analyzer      : release-B
Vulnerability issues  : 2
Security Hotspots     : 6
Excluded files        : src/generated/**, src/main/java/demo/legacy/**
~~~

### Câu hỏi

1. Có thể kết luận hai vulnerabilities đã được sửa không?
2. Những yếu tố nào làm kết quả đổi khi code không đổi?
3. Có nên chấp nhận thêm exclusion mà không review không?
4. Cần evidence nào trước khi nói rule mới tốt hơn?

### Đáp án tham khảo

**1.** Không. Code không đổi; số issues giảm có thể do **rule/profile/exclusion/fingerprint** hoặc model. Không gọi verified fixed.

**2.** Thay analyzer/rule semantics, profile bật/tắt rule, thay phạm vi exclude, cách phân loại issue, dedup/fingerprint.

**3.** Không. Exclude thêm module nguồn có thể làm **mất coverage** và che findings.

**4.** So cùng source revision và scope, diff rules, mẫu dương/âm, severity/type changes, kết quả review độc lập và độ phủ/tốc độ phân tích. Ghi lý do thay đổi.

## 29. Đọc kết quả SonarQube thành một phiếu triage dùng được

Một báo cáo chỉ liệt kê “5 vulnerabilities, 12 hotspots, 40 smells” chưa trả lời **ai làm gì tiếp**. Một phiếu mẫu:

~~~yaml
triage_record:
  observation: "SQ-DEMO-033"
  project: "customer-platform"
  branch: "main"
  source_revision: "example-commit-33"
  sonar_product: "approved-server-or-cloud"
  scanner_version: "pinned-version"
  analyzer_profile: "reviewed-profile-revision"

  classification: "vulnerability"
  rule_summary: "Potential dynamic SQL construction"
  source_location: "CustomerController.java:48"
  evidence:
    external_input: "@RequestParam name"
    sensitive_api: "JdbcTemplate.queryForList"
    dataflow_reviewed: true
    authentication_context: "route-level review required"
    runtime_test_status: "not-run"
  verdict: "needs-information"
  owner: "customer-api-team"
  next_action: "Review data binding and add regression test"
  risk_acceptance: null
  follow_up: "Recheck on fixed source revision"
~~~

Các key trên là **schema nội bộ minh họa**, không phải API issue type SonarQube. Trường **dataflow_reviewed: true** chỉ nên ghi sau khi reviewer thực sự nhìn thấy thông tin đường đi hoặc đối chiếu mã, **không phải vì rule có tên dataflow**.

### Một bản triage đạt yêu cầu cần

1. **Issue identity** và rule ID, source revision, product/analyzer profile.
2. **Loại signal đúng**: vulnerability, hotspot hay quality.
3. **Source location/caller** và ảnh hưởng phù hợp.
4. **Evidence và limitations**, không chỉ severity label.
5. **Verdict** và reviewer/owner.
6. **Next action**: fix, review, regression, triage hoặc risk decision.
7. **Retest evidence** trên commit/deployment mới.

Nếu chuyển hotspot sang công việc sửa, vẫn giữ link tới **hotspot review**, không xóa provenance rồi dựng lại issue mới chỉ để làm đẹp thống kê.

## 30. Những lỗi hiểu sai thường gặp

| Hiểu sai | Vì sao sai | Cách sửa |
| --- | --- | --- |
| “Security Hotspot = vulnerability” | Hotspot là mã nhạy cảm cần review | Triển khai review theo ngữ cảnh |
| “Hotspot không phải vulnerability nên bỏ qua” | Bỏ cơ hội phát hiện rủi ro thật | Owner/review SLA và evidence |
| “Vulnerability = exploit đã xảy ra” | SAST không quan sát production attack | Tách finding và runtime proof |
| “Issue không có trace nên không đáng tin” | Không phải rule nào cũng là dataflow | Xem loại rule và evidence phù hợp |
| “Code Smell = security bug” | Maintainability khác exploit | Kiểm thử guard/policy nếu nghi ngờ |
| “Code Smell hoàn toàn không liên quan security” | Có thể làm logic auth khó review | Đánh giá ảnh hưởng vào security-critical path |
| “Security rating cao là đã được bảo vệ toàn diện” | Rating/metric chỉ xét rule/scope có sẵn | Thêm test, threat model và DAST |
| “0 vulnerabilities nên khỏi review hotspots” | Hai loại signal khác nhau | Review hotspots theo policy |
| “Severity = business priority” | Tác động phụ thuộc phơi lộ và tài sản | Triage theo risk context |
| “Debt estimate = mức độ nguy hiểm” | Effort sửa không phải exploitability | Phân biệt cost, severity, impact |
| “Một hotspot safe nghĩa mọi caller safe” | Context/caller khác nhau | Review caller và điều kiện dùng |
| “False positive = accepted risk” | FP là phát hiện sai; risk accepted là vấn đề thật | Quy trình và trạng thái riêng |
| “Rule bị tắt, issue biến mất là fixed” | Có thể mất detection coverage | Giữ profile/exclusions/version history |
| “New Code xanh nên whole codebase an toàn” | Nợ lịch sử và runtime risks còn tồn tại | Overall backlog và deep checks |
| “Quality Gate PASS = scanner đã chạy đủ” | Gate có thể dùng dữ liệu cũ hoặc scope thiếu | CI kiểm tra run/revision/completeness |
| “Chỉ thêm sonar.sources đủ để phân tích Java” | Có thể cần bytecode/build context | Dùng scanner/build integration phù hợp |
| “Không có ZAP alert thì SonarQube FP” | DAST có thể thiếu auth/coverage | Kiểm tra từng evidence |
| “Một HTTP 500 nghĩa SQL injection” | Chưa có proof cơ chế | Triage request/response và code |
| “Đẩy token scanner vào CLI logs cho tiện” | Rò credential | Dùng CI secrets, redact logs |
| “Hotspot đã review là safe vĩnh viễn” | Code/callers/threat model đổi | Re-review theo điều kiện |

## 31. Checklist vận hành

**Phân loại tín hiệu**

- [ ] Phân biệt vulnerability, hotspot, bug/reliability và smell/maintainability.
- [ ] Không gán tất cả findings security-related là confirmed exploitable.
- [ ] Hotspots mới có owner và quy trình review với evidence.
- [ ] False positive khác accepted risk, và cả hai khác safe hotspot review.
- [ ] Severity, confidence, business impact và repair effort được đánh giá riêng.
- [ ] Không suy CWE/rule title là kết luận runtime.

**Review và remediation**

- [ ] Review đúng source revision/branch/project/quality profile.
- [ ] Có source/sink hoặc API/operation/role context phù hợp rule.
- [ ] Kiểm tra caller, framework wrapper và control thực sự.
- [ ] Một hotspot được kết luận safe phải có lý do, phạm vi và điều kiện re-review.
- [ ] Vulnerability thực được sửa nguyên nhân gốc, không chỉ tắt rule.
- [ ] Code smell gần authorization/validation có regression tests trước/sau refactor.
- [ ] Không đóng issue chỉ vì nó biến mất sau update ruleset hoặc exclusion.

**Quality Gate và CI/CD**

- [ ] Quality Profile và Quality Gate có owner, review, version tracking.
- [ ] Policy New Code và overall backlog không bị đánh đồng.
- [ ] Security hotspot review policy được kiểm tra riêng nếu cần.
- [ ] Analysis source scope, language, build context và exclusions đầy đủ.
- [ ] CI xác nhận đúng run/revision, server processing và gate verdict.
- [ ] Scanner lỗi, mất kết nối, timeout hoặc thiếu report không tự PASS.
- [ ] Không tiết lộ token/source nhạy cảm trong CI logs/artifacts.
- [ ] Runner của PR không tin cậy không có credential quyền cao.
- [ ] Có quy trình retest trên đúng commit/deploy với scope đã phê duyệt.

**Đối chiếu SAST/DAST**

- [ ] Không dùng ZAP âm tính tự động bác bỏ SAST dương tính.
- [ ] Không dùng source trace tự nhận là khai thác runtime.
- [ ] Khi đối chiếu, so cùng API/operation/role/tenant và source→deploy mapping.
- [ ] Có synthetic fixtures, rate/side-effect limits và staging đã duyệt.
- [ ] Bằng chứng raw có redaction, RBAC, retention và reviewer.

## Ghi nhớ

**Vulnerability** trong SonarQube là **tín hiệu điểm yếu bảo mật cần xác minh và xử lý theo rủi ro**; **Security Hotspot** là **mã nhạy cảm cần con người đánh giá theo ngữ cảnh**, có thể an toàn hoặc cần sửa; còn **bug/code smell** chủ yếu phản ánh **reliability và maintainability** nhưng đôi khi ảnh hưởng gián tiếp tới security-critical logic. Đừng nhầm **severity với exploitability**, **technical debt với rủi ro**, **hotspot đã xem với hotspot an toàn**, hoặc **Quality Gate xanh với toàn bộ hệ thống đã an toàn**. Khi vận hành SonarQube trong DevSecOps, hãy kiểm tra **Quality Profile, New Code, phạm vi analysis, trạng thái review và bằng chứng sửa**, rồi phối hợp **Semgrep/CodeQL** cho phân tích tĩnh và **ZAP/API tests** cho xác minh hành vi chạy, với CI/CD không nuốt lỗi scanner.
